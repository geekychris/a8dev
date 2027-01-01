"""Reader for ld65 ``--dbgfile`` debug info: source lines <-> addresses.

Only what the debugger needs: files, segments, spans, lines, symbols, scopes
and C symbols (auto locals carry an offset from the cc65 software stack
pointer). Format reference: cc65 doc/ld65.sgml, "Debug information".
"""
from __future__ import annotations

import bisect
import posixpath
import re
from dataclasses import dataclass, field
from pathlib import Path

LINE_ASM, LINE_C = 0, 1

# the shared 6502 core, vendored with git subtree (sdk/project.mk builds it into a8sdk.lib
# with objects in build/obj/sdk/ like the SDK's own)
SDK_CORE_DIRS = ("sdk/vendor/retro-cores/6502/src", "sdk/vendor/retro-cores/6502/include")
SUPPORTED_MAJOR = 2


class DbgError(ValueError):
    """The file is not an ld65 debug file this reader understands."""

_KV = re.compile(r'(\w+)=("(?:[^"\\]|\\.)*"|[^,]*)')


def _num(s: str) -> int:
    return int(s, 0)


def _nums(s: str) -> list[int]:
    return [_num(x) for x in s.split("+") if x != ""]


def _kv(rest: str) -> dict:
    out = {}
    for k, v in _KV.findall(rest):
        out[k] = v[1:-1] if v.startswith('"') else v
    return out


@dataclass
class CSym:
    name: str
    scope: int
    sc: str
    offs: int | None
    sym: int


@dataclass
class DbgFile:
    files: dict = field(default_factory=dict)      # id -> name
    mods: dict = field(default_factory=dict)       # id -> {"name": object path, "files": [file ids]}
    segs: dict = field(default_factory=dict)       # id -> (name, start, size)
    spans: dict = field(default_factory=dict)      # id -> (abs_start, size)
    lines: list = field(default_factory=list)      # dicts file,line,type,spans
    syms: dict = field(default_factory=dict)       # name -> address (labels)
    scopes: dict = field(default_factory=dict)     # id -> dict
    csyms: list = field(default_factory=list)

    def __post_init__(self):
        self._built = False

    # ------------------------------------------------------------ loading
    @classmethod
    def load(cls, path) -> "DbgFile":
        return cls.parse(Path(path).read_text(errors="replace"))

    @classmethod
    def parse(cls, text: str) -> "DbgFile":
        d = cls()
        seg_raw, span_raw, line_raw = {}, {}, []
        version = None
        for raw in text.splitlines():
            if "\t" not in raw:
                continue
            kind, rest = raw.split("\t", 1)
            f = _kv(rest)
            try:
                if kind == "version":
                    version = _num(f["major"])
                    if version != SUPPORTED_MAJOR:
                        raise DbgError(f"unsupported debug info version {version}.{f.get('minor', '?')} "
                                       f"(this reader handles {SUPPORTED_MAJOR}.x)")
                elif kind == "file":
                    d.files[_num(f["id"])] = f["name"]
                elif kind == "mod":
                    d.mods[_num(f["id"])] = {"name": f.get("name", ""),
                                             "files": [int(x) for x in f["file"].split("+")] if "file" in f else []}
                elif kind == "seg":
                    seg_raw[_num(f["id"])] = (f["name"], _num(f["start"]), _num(f.get("size", "0")))
                elif kind == "span":
                    span_raw[_num(f["id"])] = (_num(f["seg"]), _num(f["start"]), _num(f["size"]))
                elif kind == "line":
                    line_raw.append(f)
                elif kind == "sym":
                    if f.get("type", "lab") in ("lab", "equ") and "val" in f:
                        d.syms[f["name"]] = _num(f["val"])
                elif kind == "scope":
                    d.scopes[_num(f["id"])] = {
                        "name": f.get("name", ""), "parent": _num(f["parent"]) if "parent" in f else None,
                        "size": _num(f.get("size", "0")),
                        "spans": _nums(f["span"]) if "span" in f else []}
                elif kind == "csym":
                    d.csyms.append(CSym(f["name"], _num(f.get("scope", "0")), f.get("sc", ""),
                                        _num(f["offs"]) if "offs" in f else None,
                                        _num(f.get("sym", "-1"))))
            except DbgError:
                raise
            except (KeyError, ValueError):
                continue                      # tolerate unknown/odd records
        if version is None:
            raise DbgError("not an ld65 debug file (no version record)")
        d.segs = seg_raw
        for sid, (seg, start, size) in span_raw.items():
            if seg in seg_raw:
                d.spans[sid] = (seg_raw[seg][1] + start, size)
        for f in line_raw:
            try:
                d.lines.append({"file": _num(f["file"]), "line": _num(f["line"]),
                                "type": _num(f.get("type", "0")),
                                "spans": _nums(f["span"]) if "span" in f else []})
            except (KeyError, ValueError):
                continue
        d._build()
        return d

    def _build(self):
        ents = []   # (start, end, file, line, type)
        self._by_line: dict = {}
        for ln in self.lines:
            for sp in ln["spans"]:
                if sp not in self.spans:
                    continue
                s, n = self.spans[sp]
                ents.append((s, s + n, ln["file"], ln["line"], ln["type"]))
                self._by_line.setdefault((self.files.get(ln["file"], ""), ln["line"]), []).append(s)
        # cc65 line types: 0 = assembler (the generated .s), 1 = external (the C source,
        # via .dbg line), 2 = macro. A C line covering the address beats any asm line.
        ents.sort(key=lambda e: (e[0], e[1] - e[0]))
        self._ents = ents
        self._starts = [e[0] for e in ents]
        self._scope_spans = sorted(
            (self.spans[sp][0], self.spans[sp][0] + self.spans[sp][1], sid)
            for sid, sc in self.scopes.items() for sp in sc["spans"] if sp in self.spans)
        self._built = True

    # ------------------------------------------------------------ queries
    def addr_to_line(self, addr: int):
        """(file, line, type) of the narrowest line span containing addr, else None."""
        best = None
        i = bisect.bisect_right(self._starts, addr)
        for e in self._ents[:i]:
            if e[0] <= addr < e[1]:
                if best is None or (e[4] != 1, e[1] - e[0]) < (best[4] != 1, best[1] - best[0]):
                    best = e
        if best is None:
            return None
        return (self.files.get(best[2], ""), best[3], best[4])

    def line_to_addrs(self, file: str, line: int) -> list[int]:
        """Start addresses of every span of file:line, sorted; first = breakpoint address."""
        key = self._match_file(file)
        return sorted(set(self._by_line.get((key, int(line)), []))) if key is not None else []

    def _match_file(self, file: str):
        """The .dbg file name `file` denotes: exact, then normalised, then a path-suffix match,
        then a basename match only when it is unambiguous. None if it is not in the .dbg."""
        names = sorted({n for n, _ in self._by_line})
        if file in names:
            return file
        want = posixpath.normpath(file.replace("\\", "/"))
        for n in names:
            if posixpath.normpath(n) == want:
                return n
        stripped = want.lstrip("./") if want.startswith("../") else want
        for n in names:
            nn = posixpath.normpath(n)
            if nn.endswith("/" + stripped) or stripped.endswith("/" + nn.lstrip("./")):
                return n
        same = [n for n in names if posixpath.basename(n) == posixpath.basename(want)]
        return same[0] if len(same) == 1 else None

    def module_of(self, name: str):
        """Object path of the module that lists file `name`, or None."""
        for mod in self.mods.values():
            if any(self.files.get(i) == name for i in mod["files"]):
                return mod["name"]
        return None

    def source_candidates(self, name: str, project_dir, repo_root) -> list:
        """Ordered places a dbgfile source name may live. cc65 records names as given on the
        compile command line (project.mk compiles with cwd = the project dir, so SDK sources
        are '../../sdk/src/x.c') and the object path per module (build/obj/sdk/x.c.o)."""
        project_dir, repo_root = Path(project_dir), Path(repo_root)
        cands: list = []
        n = name.replace("\\", "/")
        if posixpath.isabs(n):
            cands.append(Path(n))                      # e.g. a system header; containment is the caller's
        else:
            cands.append(project_dir / n)
            stripped = posixpath.normpath(n)
            while stripped.startswith("../"):
                stripped = stripped[3:]
            cands.append(repo_root / stripped)
            cands += [project_dir / "src" / stripped, repo_root / "sdk" / stripped]
        base = posixpath.basename(n)
        obj = self.module_of(name)
        if obj and base:
            o = posixpath.normpath(obj.replace("\\", "/"))
            parts = o.split("/")
            if "sdk" in parts:                         # build/obj/sdk/spr.c.o -> sdk/src|include/spr.c
                cands += [repo_root / "sdk" / "src" / base, repo_root / "sdk" / "include" / base]
                cands += [repo_root / d / base for d in SDK_CORE_DIRS]   # or the vendored 6502 core
        cands += [repo_root / "sdk" / "src" / base, repo_root / "sdk" / "include" / base] if base else []
        cands += [repo_root / d / base for d in SDK_CORE_DIRS] if base else []
        return cands

    def source_files(self) -> list[str]:
        c = {self.files.get(ln["file"], "") for ln in self.lines if ln["type"] == 1}
        return sorted({n for n, _ in self._by_line}, key=lambda n: (n not in c, n.startswith((".", "/")), n))

    def function_at(self, addr: int):
        """Name of the narrowest named scope containing addr, or None."""
        best = None
        for s, e, sid in self._scope_spans:
            if s <= addr < e and self.scopes[sid]["name"]:
                if best is None or e - s < best[1]:
                    best = (self.scopes[sid]["name"], e - s)
        return best[0] if best else None

    def locals_at(self, addr: int) -> list[CSym]:
        """Auto (software-stack) locals of the scope containing addr."""
        out = []
        for s, e, sid in self._scope_spans:
            if s <= addr < e:
                out += [c for c in self.csyms if c.scope == sid and c.sc == "auto" and c.offs is not None]
        return out

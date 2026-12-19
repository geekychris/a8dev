"""Whole-memory 6502 disassembler: classification, xrefs, annotations, ca65 export.

    img = Image.from_project("dbtest")        # or from_xex / from_atr / from_dump / from_memory
    an = analyze(img, Annotations.for_image(img), coverage)
    an.range(0x0801, 0x0900)                  # items with labels, comments, xref counts
    an.xrefs(0x0840)                          # who jumps/branches/reads/writes it
    src, cfg = export_ca65(an)                # assembles (ca65 + ld65) to the same bytes

Classification precedence, per byte: manual regions > emulator coverage (executed PCs)
> static recursive descent > data. See docs/DISASSEMBLER.md.
"""
from __future__ import annotations

import base64
import bisect
import hashlib
import json
import os
import re
import tempfile
import threading
from pathlib import Path

from . import atarisyms, xex as xexmod
from .cpu6502 import OFFICIAL, OPCODES, SIZE, operand_info
from .symbols import Symbols

VERSION = 1
PROJECT_RE = re.compile(r"^[A-Za-z0-9_-]+$")
LABEL_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]*$")
CODE_SEGMENTS = {"STARTUP", "LOWCODE", "CODE", "ONCE", "SYSCHK"}
REGION_TYPES = ("code", "byte", "word", "addr", "text")
RESERVED = {m.lower() for m, _ in OPCODES} | {"a", "x", "y", "s", "z"}
MAX_FILE = 2 * 1024 * 1024
FILE_EXTS = {".xex", ".atr", ".bin", ".dmp", ".dump", ".raw", ".mem"}

_ROOT: Path | None = None


def repo_root() -> Path:
    global _ROOT
    if _ROOT is None:
        from .emu import repo_root as rr
        _ROOT = rr()
    return _ROOT


class DisasmError(ValueError):
    pass


def hx(a: int, digits: int = 4) -> str:
    return "$%0*X" % (digits, a)


def parse_addr(v, symbols: Symbols | None = None) -> int:
    if isinstance(v, int):
        return v & 0xFFFF
    s = str(v).strip()
    if s.startswith("$"):
        return int(s[1:], 16) & 0xFFFF
    if s.lower().startswith("0x"):
        return int(s, 16) & 0xFFFF
    if s.isdigit():
        return int(s) & 0xFFFF
    if re.fullmatch(r"[0-9A-Fa-f]{4}", s):
        return int(s, 16)
    if symbols is not None:
        v = symbols.lookup(s)
        if v is not None:
            return v & 0xFFFF
    raise DisasmError(f"bad address or unknown symbol: {v!r}")


# ------------------------------------------------------------------ images
class Image:
    """A 64 KB memory picture and which bytes of it came from the file.

    An XEX file may have several loadable segments that overlap in memory (the system-check segment at
    $2E00 is loaded first and overwritten by the program), so an Image is built from *one* segment
    (``segment=``; default the one containing RUNAD, else the biggest) and ``segments`` lists them all."""

    def __init__(self, mem: bytes, known: bytes, load: int, end: int, kind: str, name: str,
                 symbols: Symbols | None = None, project: str | None = None, entry: str | None = None,
                 source: str = "", xex: "xexmod.Xex | None" = None, segment: int | None = None):
        self.mem = bytes(mem)
        self.known = bytes(known)
        self.load, self.end = load, end            # [load, end) of the segment's bytes
        self.kind, self.name, self.project, self.entry = kind, name, project, entry
        self.symbols = symbols or Symbols()
        self.source = source
        self.xex = xex
        self.segment = segment
        self.sha1 = hashlib.sha1(self.mem[load:end] if kind != "memory" else self.mem).hexdigest()
        self.run = xex.runad if xex else None
        self.inits = xex.initads if xex else []
        self.segments = list(self.symbols.segments)

    # -- constructors
    @classmethod
    def from_xex(cls, data: bytes, name: str = "xex", segment: int | None = None, **kw) -> "Image":
        try:
            x = xexmod.parse(data)
        except xexmod.XexError as ex:
            raise DisasmError(str(ex)) from None
        segs = x.loadable()
        if not segs:
            raise DisasmError("the file has no loadable segments")
        if segment is None:
            run = x.runad
            segment = next((i for i, s in enumerate(segs) if run is not None and s.start <= run <= s.end),
                           max(range(len(segs)), key=lambda i: len(segs[i].data)))
        if not 0 <= int(segment) < len(segs):
            raise DisasmError(f"segment {segment} out of range (the file has {len(segs)} loadable segments)")
        s = segs[int(segment)]
        mem = bytearray(0x10000)
        known = bytearray(0x10000)
        mem[s.start:s.start + len(s.data)] = s.data
        known[s.start:s.start + len(s.data)] = b"\x01" * len(s.data)
        return cls(mem, known, s.start, s.start + len(s.data), kw.pop("kind", "xex"), name, xex=x,
                   segment=int(segment), **kw)

    @classmethod
    def from_atr(cls, path, entry=None, segment=None) -> "Image":
        """A file from an arcade disk (tools/a8dev atr.make_disk): entry = title (case-insensitive) or index."""
        from . import atr
        p = _checked_file(path)
        try:
            ents = atr.read_directory(p)
        except (atr.AtrError, OSError) as ex:
            raise DisasmError(str(ex)) from None
        if not ents:
            raise DisasmError("empty disk directory")
        if entry in (None, ""):
            if len(ents) != 1:
                raise DisasmError("choose an entry= (" + ", ".join(e["title"] for e in ents) + ")")
            e = ents[0]
        else:
            e = next((x for x in ents if str(x["index"]) == str(entry) or x["title"].lower() == str(entry).lower()),
                     None)
            if e is None:
                raise DisasmError(f"no entry {entry!r} on the disk")
        return cls.from_xex(e["data"], name=e["title"], segment=segment, kind="atr", entry=e["title"],
                            source=str(p))

    @classmethod
    def from_dump(cls, path, load=None) -> "Image":
        p = _checked_file(path)
        data = p.read_bytes()
        if load is None:
            raise DisasmError("a raw dump needs a load address (load=$XXXX)")
        load = parse_addr(load)
        if load + len(data) > 0x10000:
            raise DisasmError(f"dump of {len(data)} bytes at ${load:04X} runs past $FFFF")
        if not data:
            raise DisasmError("empty dump")
        mem = bytearray(0x10000)
        known = bytearray(0x10000)
        mem[load:load + len(data)] = data
        known[load:load + len(data)] = b"\x01" * len(data)
        return cls(mem, known, load, load + len(data), "dump", p.name, source=str(p))

    @classmethod
    def from_memory(cls, data: bytes, name: str = "memory", symbols: Symbols | None = None,
                    project: str | None = None) -> "Image":
        if len(data) != 0x10000:
            raise DisasmError(f"memory image must be 65536 bytes, got {len(data)}")
        return cls(data, b"\x01" * 0x10000, 0, 0x10000, "memory", name, symbols=symbols, project=project)

    @classmethod
    def from_project(cls, name: str, root: Path | None = None, segment: int | None = None) -> "Image":
        if not PROJECT_RE.match(name or ""):
            raise DisasmError(f"bad project name {name!r}")
        d = (root or repo_root()) / "projects" / name
        if not (d / "Makefile").exists():
            raise DisasmError(f"no project {name!r}")
        prg = d / "build" / f"{name}.xex"
        if not prg.exists():
            raise DisasmError(f"project {name!r} is not built ({prg.relative_to(d.parent.parent)} missing)")
        syms = Symbols.load(prg)
        img = cls.from_xex(prg.read_bytes(), name=name, kind="project", symbols=syms, project=name,
                           source=str(prg), segment=segment)
        img.root = root or repo_root()
        return img

    def code_segment_at(self, addr: int) -> bool | None:
        """True/False if a linker segment covers addr, None when there is no segment info."""
        if not self.segments:
            return None
        for s in self.segments:
            if s["size"] and s["start"] <= addr <= s["end"]:
                return s["name"] in CODE_SEGMENTS
        return None

    def to_dict(self) -> dict:
        return {"kind": self.kind, "name": self.name, "project": self.project, "entry": self.entry,
                "load": self.load, "end": self.end, "sha1": self.sha1, "run": self.run, "inits": self.inits,
                "source": self.source, "segment": self.segment,
                "segments": [x.to_dict() for x in self.xex.loadable()] if self.xex else []}


def _main_segment(x) -> int:
    segs = x.loadable()
    run = x.runad
    return next((i for i, s in enumerate(segs) if run is not None and s.start <= run <= s.end),
                max(range(len(segs)), key=lambda i: len(segs[i].data)))


def _checked_file(path) -> Path:
    p = Path(path).expanduser()
    if p.suffix.lower() not in FILE_EXTS:
        raise DisasmError(f"unsupported file type {p.suffix!r} (use {', '.join(sorted(FILE_EXTS))})")
    if not p.is_file():
        raise DisasmError(f"no such file: {p}")
    if p.stat().st_size > MAX_FILE:
        raise DisasmError(f"{p.name} is larger than {MAX_FILE // 1024} KiB")
    return p


# ------------------------------------------------------------------ annotations
_LOCK = threading.RLock()


def _key(a: int) -> str:
    return "$%04X" % a


def _empty_doc() -> dict:
    return {"version": VERSION, "image_sha1": "", "labels": {}, "comments": {}, "regions": [], "entries": []}


class Annotations:
    """projects/<p>/disasm.json (or a standalone store): labels, comments, regions, entries."""

    def __init__(self, path: Path | None, sha1: str = ""):
        self.path = path
        self.sha1 = sha1
        self.doc = _empty_doc()
        self.warnings: list[str] = []
        self.read_only = False
        self._stamp = (0, 0)
        self.reload()

    @classmethod
    def for_image(cls, img: Image, root: Path | None = None) -> "Annotations":
        if img.project:
            if not PROJECT_RE.match(img.project):
                raise DisasmError(f"bad project name {img.project!r}")
            path = (root or getattr(img, "root", None) or repo_root()) / "projects" / img.project / "disasm.json"
            if img.xex is not None and img.segment not in (None, _main_segment(img.xex)):
                path = path.with_name(f"disasm-seg{img.segment}.json")
        else:
            tag = img.sha1[:16] + (("-" + re.sub(r"[^A-Za-z0-9_]", "_", img.entry)) if img.entry else "")
            path = (root or repo_root()) / "build" / "disasm-standalone" / f"{tag}.json"
        return cls(path, img.sha1)

    def stamp(self):
        try:
            st = self.path.stat()
            return (st.st_mtime_ns, st.st_size)
        except OSError:
            return (0, 0)

    def reload(self):
        self.warnings = []
        self.read_only = False
        self.doc = _empty_doc()
        self._stamp = self.stamp()
        if not self.path or not self.path.exists():
            return
        try:
            raw = json.loads(self.path.read_text())
            if not isinstance(raw, dict):
                raise ValueError("top level is not an object")
        except (OSError, ValueError) as ex:
            self.warnings.append(f"{self.path.name}: unreadable ({ex}); annotations ignored, file left alone")
            self.read_only = True
            return
        ver = raw.get("version", 1)
        if not isinstance(ver, int) or ver > VERSION:
            self.warnings.append(f"{self.path.name}: version {ver} is newer than {VERSION}; read-only")
            self.read_only = True
        doc = dict(raw)
        for k, default in _empty_doc().items():
            doc.setdefault(k, default)
        if not isinstance(doc["labels"], dict) or not isinstance(doc["comments"], dict) \
                or not isinstance(doc["regions"], list) or not isinstance(doc["entries"], list):
            self.warnings.append(f"{self.path.name}: malformed; read-only")
            self.read_only = True
            return
        self.doc = doc
        if self.sha1 and doc.get("image_sha1") and doc["image_sha1"] != self.sha1:
            self.warnings.append("annotations were made against a different build (image_sha1 differs); "
                                 "addresses may have moved")

    # -- reading helpers
    def labels(self) -> dict[int, str]:
        out = {}
        for k, v in self.doc["labels"].items():
            try:
                out[parse_addr(k)] = str(v)
            except DisasmError:
                self.warnings.append(f"bad label address {k!r}")
        return out

    def comments(self) -> dict[int, dict]:
        out = {}
        for k, v in self.doc["comments"].items():
            try:
                out[parse_addr(k)] = v if isinstance(v, dict) else {"inline": str(v)}
            except DisasmError:
                self.warnings.append(f"bad comment address {k!r}")
        return out

    def regions(self) -> list[dict]:
        out = []
        for r in self.doc["regions"]:
            try:
                s, e = parse_addr(r["start"]), parse_addr(r["end"]) if r["end"] != "$10000" else 0x10000
                if r.get("type") in REGION_TYPES and s < e:
                    out.append({"start": s, "end": e, "type": r["type"], "note": r.get("note", "")})
                    continue
            except (KeyError, TypeError, DisasmError):
                pass
            self.warnings.append(f"ignored bad region {r!r}")
        return out

    def entries(self) -> list[int]:
        out = []
        for v in self.doc["entries"]:
            try:
                out.append(parse_addr(v))
            except DisasmError:
                self.warnings.append(f"bad entry {v!r}")
        return out

    # -- writing
    def update(self, fn):
        """Read-modify-write under a lock; the file is replaced atomically."""
        with _LOCK:
            self.reload()
            if self.read_only:
                raise DisasmError("; ".join(self.warnings) or "annotations are read-only")
            if self.path is None:
                raise DisasmError("no annotation file for this image")
            fn(self.doc)
            if not self.doc.get("image_sha1"):
                self.doc["image_sha1"] = self.sha1
            self.doc["version"] = VERSION
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(prefix=".disasm-", suffix=".tmp", dir=str(self.path.parent))
            try:
                with os.fdopen(fd, "w") as f:
                    json.dump(self.doc, f, indent=2, sort_keys=True)
                    f.write("\n")
                os.replace(tmp, self.path)
            except BaseException:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
                raise
            self.reload()


def annotate(img: Image, ann: Annotations, addr: int, label=None, comment=None, inline=None,
             type=None, length: int = 1, symbols: Symbols | None = None) -> dict:
    """Edit one address. label/comment/inline: text sets, "" removes, None leaves alone.
    type: code|byte|word|addr|text sets a region of `length` bytes at addr; "clear" removes regions
    covering addr."""
    k = _key(addr)
    if label not in (None, ""):
        if not LABEL_RE.match(label):
            raise DisasmError(f"bad label {label!r}: letters, digits, _ and . only, not starting with a digit")
        for ek, ev in ann.doc["labels"].items():
            if ev == label and ek != k:
                raise DisasmError(f"label {label!r} is already used at {ek}")
    if type not in (None, "clear") + REGION_TYPES:
        raise DisasmError(f"bad type {type!r}: one of {', '.join(REGION_TYPES)} or clear")
    length = int(length)
    if type in REGION_TYPES and not 1 <= length <= 0x10000 - addr:
        raise DisasmError("bad length")

    def edit(doc):
        if label is not None:
            if label == "":
                doc["labels"].pop(k, None)
            else:
                doc["labels"][k] = label
        c = dict(doc["comments"].get(k) or {})
        if comment is not None:
            if comment == "":
                c.pop("before", None)
            else:
                c["before"] = comment if isinstance(comment, list) else str(comment).split("\n")
        if inline is not None:
            if inline == "":
                c.pop("inline", None)
            else:
                c["inline"] = str(inline)
        if c:
            doc["comments"][k] = c
        else:
            doc["comments"].pop(k, None)
        if type == "clear":
            doc["regions"] = [r for r in doc["regions"] if not (_r(r, 0) <= addr < _r(r, 1))]
        elif type:
            end = addr + length
            doc["regions"] = [r for r in doc["regions"] if not (_r(r, 0) < end and addr < _r(r, 1))]
            doc["regions"].append({"start": _key(addr), "end": "$10000" if end == 0x10000 else _key(end),
                                   "type": type})
            doc["regions"].sort(key=lambda r: _r(r, 0))
    ann.update(edit)
    return {"addr": addr, "hex": _key(addr), "labels": ann.doc["labels"].get(k),
            "comment": ann.doc["comments"].get(k), "regions": ann.doc["regions"],
            "file": str(ann.path), "warnings": ann.warnings}


def _r(region, which):
    v = region["start" if which == 0 else "end"]
    return 0x10000 if v == "$10000" else parse_addr(v)


# ------------------------------------------------------------------ coverage
class Coverage:
    """Executed PCs (exact) and sampled control-flow edges from an emulator session."""

    def __init__(self, pcs=(), edges=(), version: int = 0):
        self.pcs = set(int(p) for p in pcs)
        self.edges = set((int(a), int(b)) for a, b in edges)
        self.version = version

    def __bool__(self):
        return bool(self.pcs or self.edges)

    def to_json(self, sha1: str = "") -> dict:
        return {"version": 1, "image_sha1": sha1, "pcs": sorted(self.pcs),
                "edges": [list(e) for e in sorted(self.edges)]}

    @classmethod
    def from_json(cls, d: dict, version: int = 0) -> "Coverage":
        return cls(d.get("pcs", ()), d.get("edges", ()), version)

    def merge(self, other: "Coverage") -> "Coverage":
        self.pcs |= other.pcs
        self.edges |= other.edges
        self.version += 1
        return self


def coverage_path(img: Image, root: Path | None = None) -> Path | None:
    if not img.project:
        return None
    return (root or getattr(img, "root", None) or repo_root()) / "projects" / img.project / "build" / "disasm.cov.json"


def load_coverage(img: Image) -> Coverage:
    p = coverage_path(img)
    if p and p.exists():
        try:
            st = p.stat()
            return Coverage.from_json(json.loads(p.read_text()), st.st_mtime_ns)
        except (OSError, ValueError):
            pass
    return Coverage()


def save_coverage(img: Image, cov: Coverage, merge: bool = True) -> Path:
    p = coverage_path(img)
    if p is None:
        raise DisasmError("coverage is stored per project; this image has none")
    with _LOCK:
        if merge:
            cov = load_coverage(img).merge(cov)
        p.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=".cov-", dir=str(p.parent))
        with os.fdopen(fd, "w") as f:
            json.dump(cov.to_json(img.sha1), f)
        os.replace(tmp, p)
    return p


# ------------------------------------------------------------------ analysis
TEXT_OK = set(range(0x20, 0x7B)) - {0x5C}        # ASCII-compatible ATASCII; ca65's default charmap is identity


def _is_text(b: int) -> bool:
    return b in TEXT_OK


class Item(dict):
    """One listing line: code instruction or data directive (a plain dict, JSON-ready)."""


class Analysis:
    def __init__(self, image: Image, ann: Annotations | None, cov: Coverage | None):
        self.image = image
        self.ann = ann
        self.cov = cov or Coverage()
        self.warnings: list[str] = list(ann.warnings) if ann else []
        self.items: list[Item] = []
        self.starts: list[int] = []
        self.xref_index: dict[int, list[dict]] = {}
        self.classification = "static+trace" if self.cov else "static"
        self.ann_labels = ann.labels() if ann else {}
        self.ann_comments = ann.comments() if ann else {}
        self.regions = ann.regions() if ann else []
        self.entries = ann.entries() if ann else []
        self.auto_labels: dict[int, str] = {}
        self._labels: dict[int, list[str]] = {}
        self._run()

    # -- naming
    def names_at(self, addr: int) -> list[str]:
        """All names at an address, best first: annotation > ld65 label > auto."""
        out = []
        if addr in self.ann_labels:
            out.append(self.ann_labels[addr])
        for n in self._ld65.get(addr, ()):
            if n not in out:
                out.append(n)
        if addr in self.auto_labels and not out:
            out.append(self.auto_labels[addr])
        return out

    def _by_addr(self):
        by: dict[int, list[str]] = {}
        syms = self.image.symbols
        # prefer public names (C symbols) over cc65 locals (L0012, @loop)
        for n, a in sorted(syms.addr.items(), key=lambda kv: (kv[1], re.fullmatch(r"L[0-9A-F]{4}", kv[0]) is not None,
                                                              "@" in kv[0], kv[0])):
            by.setdefault(a, []).append(n)
        return by

    def item_index(self, addr: int) -> int:
        """Index of the item containing addr, -1 if none."""
        i = bisect.bisect_right(self.starts, addr) - 1
        if i >= 0 and addr < self.items[i]["addr"] + self.items[i]["size"]:
            return i
        return -1

    def ref_text(self, target: int, zp: bool = False, access: str = "R") -> str:
        """How an operand names its target address in the listing."""
        i = self.item_index(target)
        if i >= 0:
            it = self.items[i]
            names = self.names_at(it["addr"])
            if target == it["addr"] and names:
                return names[0]
            if names:
                return "%s+%d" % (names[0], target - it["addr"])
        b = atarisyms.name_of(target, access)
        if b:
            return b
        return hx(target, 2 if zp else 4)

    # -- the work
    def _run(self):
        img = self.image
        self._ld65 = self._by_addr()
        mem, known = img.mem, img.known
        lo, hi = img.load, img.end
        self.src: dict[int, str] = {}              # code start -> source
        owner = bytearray(0x10000)                   # 0 free, 1 code start, 2 code cont, 3 manual data
        osrc: dict[int, str] = {}                    # code start -> 'manual'|'trace'|'static'
        manual_data: list[dict] = []

        def decode(a):
            if a >= 0x10000 or not known[a]:
                return None
            n = SIZE[OPCODES[mem[a]][1]]
            if a + n > 0x10000 or not all(known[a:a + n]):
                return None
            if any(owner[a:a + n]):
                return None
            return n

        def claim(a, source):
            n = decode(a)
            if n is None:
                return None
            owner[a] = 1
            for j in range(1, n):
                owner[a + j] = 2
            osrc[a] = source
            return n

        # 1. manual regions
        for r in self.regions:
            s, e = max(r["start"], lo), min(r["end"], hi)
            if r["type"] == "code":
                a = s
                while a < e:
                    n = decode(a)
                    if n is None or a + n > e:
                        break
                    claim(a, "manual")
                    a += n
                # undecodable tail of a code region becomes manual bytes
                for b in range(a, e):
                    if not owner[b]:
                        owner[b] = 3
                manual_data.append({"start": a, "end": e, "type": "byte"}) if a < e else None
            else:
                for b in range(s, e):
                    if not owner[b]:
                        owner[b] = 3
                manual_data.append({"start": s, "end": e, "type": r["type"]})
        # 2. coverage
        for pc in sorted(self.cov.pcs):
            if lo <= pc < hi and not owner[pc]:
                claim(pc, "trace")
        # 3. static recursive descent
        work = []
        roots = set(self.entries)
        if img.run is not None:
            roots.add(img.run)
        roots |= set(img.inits)
        if not roots and img.kind in ("xex", "atr", "project") and img.load:
            roots.add(img.load)
        for n, a in img.symbols.addr.items():
            if img.code_segment_at(a) and not (n.startswith("__") and n.endswith("__")):
                roots.add(a)
        if img.kind in ("memory", "dump"):
            for va in (0x0200, 0x0222, 0x0224, 0xFFFA, 0xFFFC, 0xFFFE):     # DLI, VBI vectors, hardware vectors
                if known[va] and known[va + 1]:
                    roots.add(mem[va] | mem[va + 1] << 8)
        work = sorted(r for r in roots if lo <= r < hi)

        def descend(a0):
            stack = [a0]
            while stack:
                a = stack.pop()
                while True:
                    if a >= hi or not known[a]:
                        break
                    seg = img.code_segment_at(a)
                    if seg is False:
                        break
                    if owner[a] == 1:
                        break                    # already code (any source)
                    op = mem[a]
                    if op not in OFFICIAL:
                        break
                    n = claim(a, "static")
                    if n is None:
                        break
                    kind, target, _ = operand_info(op, a, mem[a:a + n])
                    if kind in ("jsr", "jmp", "branch") and target is not None \
                            and lo <= target < hi and owner[target] != 1:
                        stack.append(target)
                    m = OPCODES[op][0]
                    if m in ("RTS", "RTI", "JMP", "BRK"):
                        break
                    a += n

        for r in work:
            descend(r)
        # also follow control flow out of covered code (jumps into code never executed)
        for a in sorted(osrc):
            if osrc[a] == "trace":
                op = mem[a]
                n = SIZE[OPCODES[op][1]]
                kind, target, _ = operand_info(op, a, mem[a:a + n])
                if op in OFFICIAL and kind in ("jsr", "jmp", "branch") and target is not None \
                        and lo <= target < hi and owner[target] != 1:
                    descend(target)
        self.owner, self.osrc = owner, osrc

        # 4. static xrefs from code, then names for targets
        xr: list[tuple[int, int, str]] = []        # (target, from, kind)
        code_targets: set[int] = set()
        for a in sorted(osrc):
            op = mem[a]
            n = SIZE[OPCODES[op][1]]
            kind, target, acc = operand_info(op, a, mem[a:a + n])
            if kind is None:
                continue
            if kind == "mem":
                k = {"R": "read", "W": "write", "M": "rmw"}.get(acc, "read")
            else:
                k = kind
            xr.append((target, a, k))
            if lo <= target < hi:
                code_targets.add(target)
        for r in self.regions:
            if r["type"] == "addr":
                for a in range(r["start"], r["end"] - 1, 2):
                    if lo <= a and a + 1 < hi:
                        t = mem[a] | mem[a + 1] << 8
                        xr.append((t, a, "ref"))
                        if lo <= t < hi:
                            code_targets.add(t)
        self._xr_static = xr
        self._code_targets = code_targets

        # 5. items
        split_at = set(code_targets) | set(self.ann_labels) | set(self.ann_comments)
        split_at |= {a for a in self._ld65 if lo <= a < hi}
        for r in self.regions:
            split_at |= {r["start"], r["end"]}
        items: list[Item] = []
        a = lo
        mdata = sorted(manual_data, key=lambda r: r["start"])
        while a < hi:
            if owner[a] == 1:
                items.append(self._code_item(a, osrc[a]))
                a += items[-1]["size"]
                continue
            # a data run up to the next code start, label, xref target or region boundary
            region = next((r for r in mdata if r["start"] <= a < r["end"]), None)
            b = a + 1
            while b < hi and owner[b] != 1 and b not in split_at:
                b += 1
            items.extend(self._data_items(a, b, region))
            a = b
        # unknown / missing bytes (memory outside the segment) are not items for xex/atr/dump images
        self.items = items
        self.starts = [it["addr"] for it in items]
        # 6. xref index: static, then dynamic
        self._build_xrefs(xr)
        # 7. auto labels for anything referenced inside the image that has no name
        for t in sorted(code_targets):
            i = self.item_index(t)
            if i < 0:
                continue
            base = self.items[i]["addr"]
            if not self.names_at(base):
                self.auto_labels[base] = "L_%04X" % base
        self._finish_items()
        if self.cov.pcs and not any(s == "trace" for s in osrc.values()) and lo < hi:
            self.warnings.append("coverage was captured but touches nothing in this image")

    def _code_item(self, a, source) -> Item:
        mem = self.image.mem
        op = mem[a]
        m, mode = OPCODES[op]
        n = SIZE[mode]
        return Item(addr=a, size=n, kind="code", source=source, op=op, mnemonic=m, mode=mode,
                    official=op in OFFICIAL)

    def _data_items(self, a, b, region) -> list[Item]:
        mem = self.image.mem
        out = []
        typ = region["type"] if region else None
        if typ in ("code", None):
            typ = None
        src = "manual" if region else "data"
        if typ == "text" or typ is None:
            i = a
            while i < b:
                j = i
                while j < b and _is_text(mem[j]) and (typ == "text" or j - i < 40):
                    j += 1
                if j - i >= 4 and (typ == "text" or any(0x41 <= mem[k] <= 0x5A for k in range(i, j))):
                    out.append(Item(addr=i, size=j - i, kind="text", source=src))
                    i = j
                    continue
                if typ == "text" and j > i:      # short manual text still typed as text
                    out.append(Item(addr=i, size=j - i, kind="text", source=src))
                    i = j
                    continue
                # plain bytes up to the next text run start
                k = i
                end = min(b, i + 8)
                while k < end:
                    k += 1
                    if k < b and _is_text(mem[k]) and self._text_run_at(k, b):
                        break
                out.append(Item(addr=i, size=k - i, kind="byte", source=src))
                i = k
            return out
        step = 2 if typ in ("word", "addr") else 8
        i = a
        while i < b:
            n = min(step, b - i)
            kind = typ if n == 2 and typ in ("word", "addr") else "byte"
            out.append(Item(addr=i, size=n, kind=kind, source=src))
            i += n
        return out

    def _text_run_at(self, k, b):
        mem = self.image.mem
        j = k
        while j < b and _is_text(mem[j]):
            j += 1
        return j - k >= 4 and any(0x41 <= mem[x] <= 0x5A for x in range(k, j))

    def _build_xrefs(self, static):
        idx: dict[int, list[dict]] = {}
        seen = set()
        for target, frm, kind in static:
            seen.add((frm, target, kind))
            idx.setdefault(target, []).append({"from": frm, "kind": kind, "source": "static"})
        mem = self.image.mem
        for f, t in sorted(self.cov.edges):
            op = mem[f]
            m = OPCODES[op][0]
            n = SIZE[OPCODES[op][1]]
            if m == "JSR":
                kind = "dyn-call"
                dup = (f, t, "jsr") in seen
            elif m in ("JMP",) or OPCODES[op][1] == "rel":
                kind = "dyn-jump"
                dup = (f, t, "jmp") in seen or (f, t, "branch") in seen
            else:
                continue                            # RTS/RTI/BRK: returns and interrupts, not references
            if t == (f + n) & 0xFFFF and kind == "dyn-jump" and OPCODES[op][1] == "rel":
                continue                            # fall-through
            if dup or any(e["from"] == f and e["source"] == "dynamic" and e["kind"] == kind
                          for e in idx.get(t, ())):
                continue
            idx.setdefault(t, []).append({"from": f, "kind": kind, "source": "dynamic"})
        self.xref_index = idx

    def _finish_items(self):
        mem = self.image.mem
        for it in self.items:
            a, n = it["addr"], it["size"]
            it["bytes"] = mem[a:a + n].hex()
            names = self.names_at(a)
            it["label"] = names[0] if names else None
            it["aliases"] = names[1:] + [x for x in self._ld65.get(a, ()) if x not in names]
            it["builtin"] = atarisyms.name_of(a) if not names else None
            c = self.ann_comments.get(a, {})
            it["comment_before"] = list(c.get("before") or [])
            it["comment_inline"] = c.get("inline", "")
            xs = self.xrefs_to(a)
            it["xref_count"] = len(xs)
            if it["kind"] == "code":
                b = list(mem[a:a + n])
                kind, target, acc = operand_info(it["op"], a, b)
                it["target"] = target
                it["target_label"] = self.ref_text(target, it["mode"] in ("zp", "zpx", "zpy", "izx", "izy"),
                                                   acc if acc in ("R", "W", "M") else "R") \
                    if target is not None else None
                it["text"] = self._code_text(it, b)
            elif it["kind"] == "byte":
                it["text"] = ".byte " + ",".join(hx(x, 2) for x in mem[a:a + n])
            elif it["kind"] == "word":
                it["text"] = ".word " + hx(mem[a] | mem[a + 1] << 8)
            elif it["kind"] == "addr":
                t = mem[a] | mem[a + 1] << 8
                it["target"] = t
                it["text"] = ".word " + self.ref_text(t)
            else:
                it["text"] = '.byte "' + "".join(chr(x) for x in mem[a:a + n]) + '"'
            if it["kind"] != "code":
                it["mnemonic"] = it["kind"]

    def _code_text(self, it, b) -> str:
        m, mode = it["mnemonic"], it["mode"]
        t = it["target_label"]
        lo = b[1] if len(b) > 1 else 0
        arg = {"imp": "", "acc": "A", "imm": "#" + hx(lo, 2), "zp": t, "zpx": f"{t},X", "zpy": f"{t},Y",
               "izx": f"({t},X)", "izy": f"({t}),Y", "rel": t, "abs": t, "abx": f"{t},X", "aby": f"{t},Y",
               "ind": f"({t})"}[mode]
        txt = m if it["official"] else m.lower()
        return (txt + " " + arg).rstrip()

    # -- queries
    def xrefs_to(self, addr: int) -> list[dict]:
        out = [dict(x, offset=0) for x in self.xref_index.get(addr, [])]
        i = self.item_index(addr)
        if i >= 0 and self.items[i]["addr"] == addr:
            for off in range(1, self.items[i]["size"]):
                out += [dict(x, offset=off) for x in self.xref_index.get(addr + off, [])]
        for x in out:
            j = self.item_index(x["from"])
            x["from_label"] = self.ref_text(x["from"]) if j >= 0 else None
            x["from_hex"] = hx(x["from"])
        return sorted(out, key=lambda x: (x["from"], x["kind"]))

    def range(self, start: int | None = None, end: int | None = None, limit: int = 256) -> dict:
        if not self.items:
            return {"items": [], "next": None, "start": 0, "end": 0}
        s = self.image.load if start is None else start
        i = self.item_index(s)
        if i < 0:
            i = max(0, bisect.bisect_left(self.starts, s))
        out = []
        while i < len(self.items) and len(out) < int(limit):
            it = self.items[i]
            if end is not None and it["addr"] >= end:
                break
            out.append(it)
            i += 1
        nxt = self.items[i]["addr"] if i < len(self.items) and (end is None or self.items[i]["addr"] < end) else None
        return {"items": out, "next": nxt, "start": out[0]["addr"] if out else s,
                "end": (out[-1]["addr"] + out[-1]["size"]) if out else s}

    def listing(self, items) -> str:
        lines = []
        for it in items:
            for c in it["comment_before"]:
                lines.append(f"        ; {c}")
            if it["label"]:
                lines.append(f"{it['label']}:")
            lines.append(f"{it['addr']:04X}  {it['bytes']:<8}  {it['text']}"
                         + (f"    ; {it['comment_inline']}" if it["comment_inline"] else "")
                         + (f"    ; {it['xref_count']} xref" if it["xref_count"] and not it["comment_inline"] else ""))
        return "\n".join(lines)

    def summary(self) -> dict:
        n = {"code": 0, "data": 0}
        for it in self.items:
            n["code" if it["kind"] == "code" else "data"] += it["size"]
        return {"classification": self.classification, "code_bytes": n["code"], "data_bytes": n["data"],
                "items": len(self.items)}


def analyze(image: Image, ann: Annotations | None = None, cov: Coverage | None = None) -> Analysis:
    return Analysis(image, ann, cov)


# ------------------------------------------------------------------ ca65 export
def _sanitize(name: str, used: set[str]) -> str:
    s = re.sub(r"[^A-Za-z0-9_]", "_", name)
    if not s or s[0].isdigit():
        s = "_" + s
    if s.lower() in RESERVED:
        s += "_"
    base, n = s, 2
    while s in used:
        s = f"{base}_{n}"
        n += 1
    used.add(s)
    return s


def export_ca65(an: Analysis, start: int | None = None, end: int | None = None,
                strings: bool = False) -> tuple[str, str]:
    """Return (source, ld65 cfg). Assembles with `ca65 -o x.o x.s` and `ld65 -C x.cfg -o x.bin x.o`
    to exactly the bytes in [start, end)."""
    img = an.image
    start = img.load if start is None else start
    end = img.end if end is None else end
    if not (0 <= start < end <= 0x10000):
        raise DisasmError("bad range")
    if not all(img.known[start:end]):
        raise DisasmError("range includes bytes that are not part of the image (non-contiguous); "
                          "export a range inside $%04X-$%04X" % (img.load, img.end - 1))
    i0 = an.item_index(start)
    if i0 < 0 or an.items[i0]["addr"] != start:
        raise DisasmError(f"start {hx(start)} is inside an item; start at an item boundary")
    items = []
    for it in an.items[i0:]:
        if it["addr"] >= end:
            break
        if it["addr"] + it["size"] > end:
            raise DisasmError(f"end {hx(end)} is inside the item at {hx(it['addr'])}")
        items.append(it)
    if not items or items[-1]["addr"] + items[-1]["size"] != end:
        raise DisasmError(f"end {hx(end)} is not an item boundary")
    mem = img.mem
    used: set[str] = set()
    inr = lambda a: start <= a < end                      # noqa: E731
    # label names for in-range item starts
    lab: dict[int, str] = {}
    starts = {it["addr"] for it in items}
    for it in items:
        a = it["addr"]
        names = an.names_at(a)
        refd = a in an.xref_index or any(x for x in an.xref_index if a < x < a + it["size"])
        if names:
            lab[a] = _sanitize(names[0], used)
        elif refd:
            lab[a] = _sanitize("L_%04X" % a, used)
    # a mid-item reference needs the container's label
    for t in list(an.xref_index) + [x for x in an._code_targets]:
        if inr(t):
            j = an.item_index(t)
            if j >= 0 and an.items[j]["addr"] not in lab and start <= an.items[j]["addr"] < end:
                a = an.items[j]["addr"]
                lab[a] = _sanitize("L_%04X" % a, used)
    equates: dict[str, int] = {}

    def ext_name(t, acc="R"):
        """A named equate for an address outside the exported range, or None."""
        names = list(an.ann_labels.get(t, "") and [an.ann_labels[t]] or []) + an._ld65.get(t, [])
        bn = atarisyms.name_of(t, acc)
        if bn:
            names.append(bn)
        if not names:
            return None
        n = names[0]
        for e, v in equates.items():
            if v == t:
                return e
        s = _sanitize(n, used)
        equates[s] = t
        return s

    def sym(t, zp=False, acc="R"):
        """Expression for an address; (text, is_name)."""
        if inr(t):
            j = an.item_index(t)
            base = an.items[j]["addr"] if j >= 0 else t
            if base in lab:
                return lab[base] if t == base else f"{lab[base]}+{t - base}", True
        else:
            n = ext_name(t, acc)
            if n:
                return n, True
        return (hx(t, 2) if (t < 0x100) else hx(t, 4)), False

    out: list[str] = []
    for it in items:
        a, n = it["addr"], it["size"]
        for c in it["comment_before"]:
            out.append(f"; {c}")
        if a in lab:
            out.append(f"{lab[a]}:")
        b = list(mem[a:a + n])
        cm = f"  ; {a:04X}" + (f" {it['comment_inline']}" if it["comment_inline"] else "")
        if it["kind"] == "code":
            op, m, mode = it["op"], it["mnemonic"], it["mode"]
            if op not in OFFICIAL:
                out.append(f"    .byte {','.join(hx(x, 2) for x in b)}    ; {it['text']}" + (f" {it['comment_inline']}" if it["comment_inline"] else ""))
                continue
            ml = m.lower()
            kind, target, _acc = operand_info(op, a, b)
            _acc = _acc if _acc in ("R", "W", "M") else "R"
            if mode == "imp":
                out.append(f"    {ml}{cm}")
            elif mode == "acc":
                out.append(f"    {ml} a{cm}")
            elif mode == "imm":
                out.append(f"    {ml} #{hx(b[1], 2)}{cm}")
            elif mode == "rel":
                if not inr(target):
                    out.append(f"    .byte {hx(b[0], 2)},{hx(b[1], 2)}    ; {it['text']} (target outside range)")
                    continue
                t, _ = sym(target)
                out.append(f"    {ml} {t}{cm}")
            else:
                t, isname = sym(target, acc=_acc)
                pre = "a:" if (mode in ("abs", "abx", "aby") and target < 0x100) else ""      # jmp (x) is always absolute
                if mode in ("zp", "zpx", "zpy", "izx", "izy") and inr(target):
                    t = hx(target, 2)
                arg = {"zp": t, "zpx": t + ",x", "zpy": t + ",y", "izx": f"({t},x)", "izy": f"({t}),y",
                       "abs": pre + t, "abx": pre + t + ",x", "aby": pre + t + ",y", "ind": f"({t})"}[mode]
                out.append(f"    {ml} {arg}{cm}")
        elif it["kind"] == "byte":
            out.append(f"    .byte {','.join(hx(x, 2) for x in b)}{cm}")
        elif it["kind"] == "word":
            out.append(f"    .word {hx(b[0] | b[1] << 8)}{cm}")
        elif it["kind"] == "addr":
            t = b[0] | b[1] << 8
            out.append(f"    .word {sym(t)[0]}{cm}")
        else:  # text
            txt = "".join(chr(x) for x in b)
            if strings:
                parts, cur = [], ""
                for x in b:
                    if x == 0x22:
                        if cur:
                            parts.append('"%s"' % cur)
                            cur = ""
                        parts.append("$22")
                    else:
                        cur += chr(x)
                if cur:
                    parts.append('"%s"' % cur)
                out.append(f"    .byte {','.join(parts)}{cm}")
            else:
                out.append(f"    .byte {','.join(hx(x, 2) for x in b)}    ; \"{txt}\"")
    head = [f"; {img.name}: {hx(start)}-{hx(end - 1)}, exported by a8dev disasm",
            "; assemble: ca65 -o x.o x.s && ld65 -C x.cfg -o x.bin x.o", ".setcpu \"6502\""]
    for n, v in sorted(equates.items(), key=lambda kv: (kv[1], kv[0])):
        head.append(f"{n} = {hx(v, 2 if v < 0x100 else 4)}")
    head += ["", '.segment "CODE"']
    src = "\n".join(head + out) + "\n"
    size = end - start
    cfg = ["MEMORY {", f"    MAIN: file = %O, start = {hx(start)}, size = ${size:04X};", "}",
           "SEGMENTS {", "    CODE: load = MAIN, type = ro;", "}"]
    return src, "\n".join(cfg) + "\n"


# ------------------------------------------------------------------ shared operations (REST + MCP)
_CACHE: dict = {}


def resolve_image(sel: dict, live=None) -> Image:
    """sel: {project, segment?} | {file, entry?, load?, segment?} | {live: true};
    live() -> {'ram': bytes, 'program': path}."""
    seg = sel.get("segment")
    seg = None if seg in (None, "") else int(seg)
    if sel.get("project"):
        return Image.from_project(sel["project"], segment=seg)
    if sel.get("file"):
        p = Path(sel["file"])
        ext = p.suffix.lower()
        if ext == ".atr":
            return Image.from_atr(p, sel.get("entry"), seg)
        if ext == ".xex":
            return Image.from_xex(_checked_file(p).read_bytes(), name=p.name, source=str(p), segment=seg)
        return Image.from_dump(p, sel.get("load"))
    if sel.get("live"):
        if live is None:
            raise DisasmError("no live session available")
        d = live()
        ram = d["ram"] if isinstance(d["ram"], bytes) else base64.b64decode(d["ram"])
        prog = d.get("program")
        project = None
        syms = None
        if prog:
            pp = Path(prog)
            if pp.suffix == ".xex" and pp.parent.name == "build" and PROJECT_RE.match(pp.parent.parent.name) \
                    and (pp.parent.parent / "Makefile").exists():
                project = pp.parent.parent.name
            syms = Symbols.load(pp)
        img = Image.from_memory(ram, name=project or "live", symbols=syms, project=project)
        img.live_coverage = d.get("coverage")
        return img
    raise DisasmError("choose an image: project=NAME, file=PATH (+entry, +load, +segment) or live=true")


def get_analysis(sel: dict, live=None) -> Analysis:
    img = resolve_image(sel, live)
    ann = Annotations.for_image(img) if (img.project or img.kind != "memory") else None
    cov = Coverage()
    lc = getattr(img, "live_coverage", None)
    if img.project:
        cov = load_coverage(img)
    if lc:
        cov = Coverage(set(cov.pcs) | set(lc.get("pcs", ())), set(cov.edges) | {tuple(e) for e in lc.get("edges", ())},
                       cov.version)
    key = (img.sha1, str(ann.path) if ann else None, ann.stamp() if ann else None,
           len(cov.pcs), len(cov.edges), cov.version, img.kind)
    hit = _CACHE.get(key)
    if hit:
        return hit
    an = analyze(img, ann, cov)
    if len(_CACHE) > 16:
        _CACHE.clear()
    _CACHE[key] = an
    return an


def _addr_of(an, v) -> int:
    """An address, ld65 symbol or saved annotation label."""
    if isinstance(v, str) and not v.strip().startswith(("$", "0x")) and not v.strip().isdigit():
        for a, n in an.ann_labels.items():
            if n == v.strip():
                return a
    return parse_addr(v, an.image.symbols)


def _num(v, default=None, symbols=None, an=None):
    if v in (None, ""):
        return default
    return _addr_of(an, v) if an is not None else parse_addr(v, symbols)


def op_range(sel: dict, start=None, end=None, limit: int = 256, live=None) -> dict:
    an = get_analysis(sel, live)
    s = _num(start, None, an=an)
    e = _num(end, None, an=an)
    r = an.range(s, e, min(int(limit), 4096))
    return {"image": an.image.to_dict(), **an.summary(), "start": r["start"], "end": r["end"], "next": r["next"],
            "items": r["items"], "listing": an.listing(r["items"]), "warnings": an.warnings,
            "annotation_file": str(an.ann.path) if an.ann else None}


def op_xrefs(sel: dict, addr, live=None) -> dict:
    an = get_analysis(sel, live)
    a = _addr_of(an, addr)
    xs = an.xrefs_to(a)
    return {"addr": a, "hex": hx(a), "label": (an.names_at(a) or [None])[0], "count": len(xs), "xrefs": xs,
            "classification": an.classification}


def op_annotate(sel: dict, addr, label=None, comment=None, inline=None, type=None, length=1, live=None) -> dict:
    an = get_analysis(sel, live)
    if an.ann is None:
        raise DisasmError("this image has no annotation file")
    return annotate(an.image, an.ann, _addr_of(an, addr), label, comment, inline, type, length)


def op_export(sel: dict, start=None, end=None, strings=False, live=None, out_dir=None) -> dict:
    an = get_analysis(sel, live)
    s = _num(start, None, an=an)
    e = _num(end, None, an=an)
    src, cfg = export_ca65(an, s, e, bool(strings))
    res = {"source": src, "cfg": cfg, "start": s if s is not None else an.image.load,
           "end": e if e is not None else an.image.end,
           "assemble": "ca65 -o out.o out.s && ld65 -C out.cfg -o out.bin out.o"}
    if out_dir:
        d = Path(out_dir)
        d.mkdir(parents=True, exist_ok=True)
        (d / "out.s").write_text(src)
        (d / "out.cfg").write_text(cfg)
        res["files"] = [str(d / "out.s"), str(d / "out.cfg")]
    return res

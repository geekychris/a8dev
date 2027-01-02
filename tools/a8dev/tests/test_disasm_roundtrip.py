"""Disassemble -> export_ca65 -> ca65/ld65 -> byte-identical.

Covers every official opcode (+ data, text, equates), projects/dbtest and projects/rock_blaster built
with RELEASE=1 (execution coverage captured from the emulator), per XEX segment, with and without
strings=True, and checks that xex.write puts the original file back together.

Needs ca65/ld65 (on PATH, or via the toolchain image). It FAILS (not skips) without a toolchain: the
round trip is the whole point of the exporter. Run by ./a8 selftest, or:
    .venv/bin/python tools/a8dev/tests/test_disasm_roundtrip.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools" / "a8dev" / "src"))

from a8dev import cpu6502, disasm as D, xex  # noqa: E402
from a8dev.emu import Emulator  # noqa: E402
from a8dev.symbols import Symbols  # noqa: E402

failures = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'} {name}{f'  ({detail})' if detail and not ok else ''}")
    if not ok:
        failures.append(name)


def section(t):
    print(f"\n== {t}")


def tool(cmd: str, cwd: Path):
    """Run `cmd` (a shell line using ca65/ld65) natively, or in the toolchain image."""
    if shutil.which("ca65") and shutil.which("ld65"):
        return subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True)
    image = next(ln.split("=", 1)[1].strip('"') for ln in (ROOT / "scripts" / "lib.sh").read_text().splitlines()
                 if ln.startswith("TOOLCHAIN_IMAGE="))
    return subprocess.run(["docker", "run", "--rm", "-u", f"{os.getuid()}:{os.getgid()}", "-v", f"{cwd}:/w", "-w", "/w",
                           image, "sh", "-c", cmd], capture_output=True, text=True)


def assemble(src: str, cfg: str, work: Path) -> bytes:
    (work / "o.s").write_text(src)
    (work / "o.cfg").write_text(cfg)
    r = tool("ca65 -o o.o o.s && ld65 -C o.cfg -o o.bin o.o", work)
    if r.returncode:
        raise RuntimeError(f"assembling the export failed:\n{r.stdout}{r.stderr}\n{src[:2000]}")
    return (work / "o.bin").read_bytes()


class Ann:
    """manual regions only"""
    warnings: list = []

    def __init__(self, regions):
        self._r = regions

    def labels(self):
        return {}

    def comments(self):
        return {}

    def regions(self):
        return self._r

    def entries(self):
        return []


def first_diff(a: bytes, b: bytes, base: int) -> str:
    n = next((i for i in range(min(len(a), len(b))) if a[i] != b[i]), min(len(a), len(b)))
    return f"lengths {len(a)}/{len(b)}, first difference at ${base + n:04X}: {a[n:n + 6].hex()} vs {b[n:n + 6].hex()}"


# ------------------------------------------------------------------ all opcodes
def all_opcodes_source() -> tuple[str, int]:
    """A program using every official opcode in every addressing mode ca65 spells, then data."""
    lines = [".setcpu \"6502\"", ".segment \"CODE\"", "start:"]
    nlab = 0
    for op in sorted(cpu6502.OFFICIAL):
        m, mode = cpu6502.OPCODES[op]
        ml = m.lower()
        arg = {"imp": "", "acc": " a", "imm": " #$5A", "zp": " $42", "zpx": " $42,x", "zpy": " $42,y",
               "izx": " ($42,x)", "izy": " ($42),y", "abs": " $1234", "abx": " $1234,x", "aby": " $1234,y",
               "ind": " ($1234)"}.get(mode)
        if mode == "rel":
            nlab += 1
            lines.append(f"back{nlab}:")
            lines.append(f"    {ml} back{nlab}")        # a backward and a forward branch inside the range
            lines.append(f"    {ml} fwd{nlab}")
            lines.append(f"fwd{nlab}:")
            continue
        if m in ("JMP", "JSR") and mode == "abs":
            arg = " start"
        lines.append(f"    {ml}{arg}")
        if mode in ("abs", "abx", "aby") and m not in ("JMP", "JSR"):
            lines.append(f"    {ml} a:$0042{arg[arg.index(','):] if ',' in arg else ''}")     # absolute in zero page
        if mode in ("abs", "abx", "aby"):
            lines.append(f"    {ml}{arg.replace('$1234', '$D40A')}".replace(" start", " start"))   # a hardware address
    lines += ["    rts", "data:", "    .byte $01,$02,$03,$FF,$00", "    .word $1234,$BEEF", "    .byte \"HELLO WORLD\"",
              "    .byte $80,$81", "    .addr start"]
    return "\n".join(lines) + "\n", len(lines)


def test_all_opcodes():
    section("all official opcodes")
    work = Path(tempfile.mkdtemp(prefix="a8rt-"))
    try:
        src, _ = all_opcodes_source()
        cfg = "MEMORY { MAIN: file = %O, start = $2000, size = $4000; }\nSEGMENTS { CODE: load = MAIN, type = ro; }\n"
        orig = assemble(src, cfg, work)
        # the data starts after `rts`: find it as the "HELLO" marker minus the earlier data
        data_at = orig.index(b"\x01\x02\x03\xff\x00")
        end = len(orig)
        regions = [{"start": 0x2000, "end": 0x2000 + data_at, "type": "code", "note": ""},
                   {"start": 0x2000 + data_at, "end": 0x2000 + data_at + 5, "type": "byte", "note": ""},
                   {"start": 0x2000 + data_at + 5, "end": 0x2000 + data_at + 9, "type": "word", "note": ""},
                   {"start": 0x2000 + data_at + 9, "end": 0x2000 + data_at + 20, "type": "text", "note": ""},
                   {"start": 0x2000 + data_at + 22, "end": 0x2000 + end, "type": "addr", "note": ""}]
        img = D.Image.from_xex(xex.make([(0x2000, orig)], runad=0x2000), "allops", segment=0)
        for strings in (False, True):
            an = D.analyze(img, Ann(regions))
            code_items = [it for it in an.items if it["kind"] == "code"]
            check(f"every official opcode was decoded (strings={strings})",
                  {it["op"] for it in code_items} >= set(cpu6502.OFFICIAL),
                  str(sorted(set(cpu6502.OFFICIAL) - {it["op"] for it in code_items})[:8]))
            s2, c2 = D.export_ca65(an, strings=strings)
            got = assemble(s2, c2, work)
            check(f"round trip is byte-identical (strings={strings})", got == orig, first_diff(got, orig, 0x2000))
    finally:
        shutil.rmtree(work, ignore_errors=True)


# ------------------------------------------------------------------ real programs
def project_roundtrip(name: str, xex_path: Path, coverage: set | None):
    data = xex_path.read_bytes()
    x = xex.parse(data)
    segs = x.loadable()
    syms = Symbols.load(xex_path)
    new = {}
    for strings in (False, True):
        work = Path(tempfile.mkdtemp(prefix="a8rt-"))
        try:
            for i, seg in enumerate(segs):
                img = D.Image.from_xex(data, name=name, symbols=syms, segment=i, source=str(xex_path))
                an = D.analyze(img, None, D.Coverage(coverage) if (coverage and i == D._main_segment(x)) else None)
                src, cfg = D.export_ca65(an, strings=strings)
                got = assemble(src, cfg, work)
                check(f"{name} segment {i} ${seg.start:04X}-${seg.end:04X} ({an.classification}, strings={strings})",
                      got == seg.data, first_diff(got, seg.data, seg.start))
                new[i] = got
        finally:
            shutil.rmtree(work, ignore_errors=True)
    rebuilt = []
    k = 0
    for s in x.segments:
        if s.special is None:
            rebuilt.append(xex.Segment(s.start, new[k], s.header))
            k += 1
        else:
            rebuilt.append(s)
    check(f"{name}: xex.write puts the original file back", xex.write(rebuilt) == data)


def capture_coverage(path: Path, ready: str, frames: int = 600) -> set:
    with Emulator() as e:
        e.load(str(path))
        e.run_until(ready, 600)
        e.cov_enable(True, True)
        e.run(frames)
        return e.cov_get()


def build_release(root: Path, name: str) -> tuple[subprocess.CompletedProcess, Path]:
    """Build projects/<name> with RELEASE=1 into its build/roundtrip; return (make's result, the .xex).

    BUILD is relative to the project: in Docker mode a8-make runs make in a container where the
    host's paths don't exist.
    """
    project = root / "projects" / name
    r = subprocess.run([str(root / "bin" / "a8-make"), "-C", str(project), "RELEASE=1", "BUILD=build/roundtrip"],
                       capture_output=True, text=True)
    return r, project / "build" / "roundtrip" / f"{name}.xex"


def test_projects():
    section("dbtest")
    p = ROOT / "projects" / "dbtest" / "build" / "dbtest.xex"
    if not p.exists():
        check("dbtest is built", False, "./a8 build dbtest")
        return
    cov = capture_coverage(p, "db: ready", 120)
    check("coverage captured", len(cov) > 50, str(len(cov)))
    project_roundtrip("dbtest", p, cov)

    section("rock_blaster (RELEASE=1)")
    r, out = build_release(ROOT, "rock_blaster")
    if r.returncode or not out.exists():
        check("rock_blaster RELEASE=1 builds", False, (r.stdout + r.stderr)[-400:])
        return
    cov = None
    try:
        with Emulator() as e:                      # a release build logs nothing: run past the title instead
            e.load(str(out))
            e.run(120)
            e.cov_enable(True, True)
            e.press("START", 3, 3)
            e.run(500)
            cov = e.cov_get()
    except Exception as ex:                          # coverage is a bonus on top of the static split
        print("  (no coverage:", ex, ")")
    check("rock_blaster coverage captured", bool(cov) and len(cov) > 100, str(len(cov or ())))
    project_roundtrip("rock_blaster", out, cov)


def main():
    if not (shutil.which("ca65") or shutil.which("docker")):
        check("a toolchain (ca65/ld65 on PATH, or Docker) is available", False)
    else:
        test_all_opcodes()
        test_projects()
    print(f"\n{'OK' if not failures else 'FAIL: ' + str(len(failures)) + ' failure(s)'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

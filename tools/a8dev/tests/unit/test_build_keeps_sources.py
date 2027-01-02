"""cc65 2.18's cl65 writes a temporary <name>.s beside <name>.c when it compiles with -c, then
deletes it: a hand-written <name>.s there is lost. Stub tools that behave the same way (no
toolchain needed) build a project whose C and asm files share names."""
import shutil
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
HANDWRITTEN = "; hand-written\n"

CL65 = """#!{python}
import sys
from pathlib import Path

argv = sys.argv[1:]
src = Path(argv[-1])
if src.suffix == ".c" and "-S" not in argv:     # compile and assemble in one go: 2.18's temporary
    src.with_suffix(".s").write_text("; temporary\\n")
    src.with_suffix(".s").unlink()
Path(argv[argv.index("-o") + 1]).write_text("")
"""
TOUCH = """#!{python}
import sys
from pathlib import Path

argv = sys.argv[1:]
Path(argv[argv.index("-o") + 1] if "-o" in argv else argv[1]).write_text("")
"""
CC65 = "#!/bin/sh\necho 'cc65 V2.18'\n"


def stub(path: Path, text: str) -> None:
    path.write_text(text)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


def test_compiling_c_keeps_the_asm_file_of_the_same_name(tmp_path: Path) -> None:
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    stub(stubs / "cc65", CC65)
    stub(stubs / "cl65", CL65.format(python=sys.executable))
    stub(stubs / "ca65", TOUCH.format(python=sys.executable))
    stub(stubs / "ar65", TOUCH.format(python=sys.executable))
    # projects/<game> next to projects/a8_3d, as a3d.mk expects
    game = tmp_path / "projects" / "game"
    (game / "src").mkdir(parents=True)
    a3d = tmp_path / "projects" / "a8_3d"
    (a3d / "lib").mkdir(parents=True)
    shutil.copy2(ROOT / "projects" / "a8_3d" / "a3d.mk", a3d / "a3d.mk")
    (game / "Makefile").write_text("NAME := game\ninclude ../a8_3d/a3d.mk\ninclude $(A8_SDK)/project.mk\n")
    sources = [game / "src" / "floor", a3d / "lib" / "line"]
    for base in sources:
        base.with_suffix(".c").write_text("")
        base.with_suffix(".s").write_text(HANDWRITTEN)

    env = {"PATH": f"{stubs}:/usr/bin:/bin"}
    r = subprocess.run(["make", "-C", str(game), f"A8_SDK={ROOT / 'sdk'}"], env=env, capture_output=True, text=True)

    assert r.returncode == 0, r.stdout + r.stderr
    for base in sources:
        asm = base.with_suffix(".s")
        assert asm.exists(), f"{asm.name} was deleted"
        assert asm.read_text() == HANDWRITTEN

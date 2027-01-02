"""test_disasm_roundtrip's release build in Docker mode, against a stub `docker` (no Docker needed).

The container sees the checkout at /work, so a host path in a make argument does not exist there.
"""
import importlib.util
import json
import shutil
import stat
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
ROUNDTRIP = ROOT / "tools" / "a8dev" / "tests" / "test_disasm_roundtrip.py"

# Answers `info` and `image inspect`; for `run`, records the argv and plays `make`: fails on a
# host path, maps -w back through the -v mount and creates $BUILD/x.xex.
STUB = """#!{python}
import json, sys
from pathlib import Path

argv = sys.argv[1:]
if argv[0] != "run":
    sys.exit(0)
Path({record!r}).write_text(json.dumps(argv))
host, _, inside = argv[argv.index("-v") + 1].rpartition(":")
make_args = argv[argv.index("make") + 1:]
if any(host in a for a in make_args):
    sys.exit("make: no such path in the container: " + " ".join(make_args))
workdir = Path(host) / Path(argv[argv.index("-w") + 1]).relative_to(inside)
build = next((a.split("=", 1)[1] for a in make_args if a.startswith("BUILD=")), "build")
out = workdir / build
out.mkdir(parents=True, exist_ok=True)
(out / "x.xex").write_bytes(b"xex")
"""


def load_roundtrip():
    spec = importlib.util.spec_from_file_location("disasm_roundtrip", ROUNDTRIP)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_release_build_passes_no_host_path_to_docker(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "repo"
    for rel in ("bin/a8-make", "scripts/lib.sh"):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, root / rel)
    (root / "projects" / "x").mkdir(parents=True)
    (root / "projects" / "x" / "Makefile").write_text("all:\n")
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    record = tmp_path / "docker-run.json"
    docker = stubs / "docker"
    docker.write_text(STUB.format(python=sys.executable, record=str(record)))
    docker.chmod(docker.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", str(stubs), prepend=":")
    monkeypatch.delenv("A8_NATIVE", raising=False)      # CI sets it: this is the Docker path

    result, xex_path = load_roundtrip().build_release(root, "x")

    assert result.returncode == 0, result.stdout + result.stderr
    assert xex_path == root / "projects" / "x" / "build" / "roundtrip" / "x.xex"
    assert xex_path.exists()
    assert "BUILD=build/roundtrip" in json.loads(record.read_text())

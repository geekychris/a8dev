"""dbtest: the program the debugger and disassembler tests run against.

Checks that it boots, logs, counts, computes fact(5) = 120 and that the asm chain fills table[]."""
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "a8dev" / "src"))

from a8dev.emu import Emulator  # noqa: E402

PROG = Path(__file__).resolve().parent / "build" / "dbtest.xex"
failures = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'} {name}{f'  ({detail})' if detail and not ok else ''}")
    if not ok:
        failures.append(name)


with Emulator() as e:
    e.load(str(PROG))
    check("logs db: ready", e.run_until("db: ready", 300))
    check("logs the frame line with fact(5)", e.run_until("result=120", 100), e.log(0)[-200:])
    n = e.read_mem("counter", 1)[0]
    table = e.read_mem("table", 8)
    check("counter is running", n >= 8, str(n))
    check("the asm chain wrote table[]", table[(n - 1) & 7] != 0 or any(table), table.hex())
    check("fact(5) in result", struct.unpack("<H", e.read_mem("result", 2))[0] == 120)
print("OK" if not failures else f"FAIL: {failures}")
sys.exit(1 if failures else 0)

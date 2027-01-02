"""Run coretest (the shared 6502 core on the 6502; run by `./a8 test coretest`)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "a8dev" / "src"))

from a8dev.emu import Emulator  # noqa: E402

PROG = Path(__file__).resolve().parent / "build" / "coretest.xex"

with Emulator() as emu:
    emu.load(PROG)
    done = emu.run_until("A8:DONE", 30000)
    log = [line for line in emu.debug_log if line.startswith(("coretest:", "A8:"))]
    print("\n".join(log))

ok = bool(done) and not any(line.startswith("A8:FAIL") for line in log)
print(f"{'PASS' if ok else 'FAIL'}: coretest")
sys.exit(0 if ok else 1)

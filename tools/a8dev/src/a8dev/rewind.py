"""Reverse stepping from deterministic snapshots.

The emulator is deterministic, so history is a ring of zlib-compressed ``.a8s``
snapshots taken at frame boundaries (every ``REWIND_INTERVAL`` frames, at most
``REWIND_MAX_ENTRIES`` and ``A8DEV_REWIND_MB`` MiB; the oldest is dropped).

* reverse **frame**: restore the nearest earlier snapshot and run forward to that frame;
* reverse **instruction**: restore a snapshot, replay to now with the trace on to learn
  the start cycle of the instruction ``count`` back, restore again and replay to that cycle.

Replays run with breakpoints and watchpoints off (``nobreak``). Anything done from the
host that changes the machine (memory/register writes, key changes, load, reset) must
call ``invalidate()``: replay would no longer reproduce what happened.
Mid-frame snapshots cannot be resumed by Atari800, so snapshots are only taken at frame
boundaries. The guest log is not rewound: lines written during a replay appear again.
"""
from __future__ import annotations

import os
import zlib
from pathlib import Path

from .emu import EmulatorError

REWIND_INTERVAL = 5          # frames between snapshots
REWIND_MAX_ENTRIES = 600


def rewind_cap() -> int:
    return int(float(os.environ.get("A8DEV_REWIND_MB", "64")) * 1024 * 1024)


class Rewind:
    def __init__(self, emu, tmpdir: str | os.PathLike | None = None):
        self.emu = emu
        self.on = False
        self.ring: list[dict] = []          # {frame, cycles, data, side, size}
        self.tmp = Path(tmpdir) if tmpdir else Path(emu._tmp)
        self.tmp.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------ status
    def status(self) -> dict:
        return {"enabled": self.on, "snapshots": len(self.ring), "bytes": sum(e["size"] for e in self.ring),
                "oldest_frame": self.ring[0]["frame"] if self.ring else None,
                "newest_frame": self.ring[-1]["frame"] if self.ring else None,
                "interval_frames": REWIND_INTERVAL, "max_bytes": rewind_cap()}

    def invalidate(self):
        self.ring.clear()

    def enable(self, on: bool = True) -> dict:
        if on:
            pos = self.emu.position()
            if pos["midframe"]:
                raise EmulatorError("enable rewind at a frame boundary (run to the next frame first)")
            self.on = True
            self.snapshot()
        else:
            self.on = False
            self.ring.clear()
        return self.status()

    # ------------------------------------------------------------ snapshots
    def snapshot(self, force: bool = False):
        """Take a snapshot if rewind is on, we are at a frame boundary and the last one is old enough."""
        if not self.on:
            return
        pos = self.emu.position()
        if pos["midframe"]:
            return
        if self.ring and not force and (self.ring[-1]["frame"] == pos["frame"]
                                        or pos["frame"] - self.ring[-1]["frame"] < REWIND_INTERVAL):
            return
        if self.ring and self.ring[-1]["frame"] > pos["frame"]:      # time went backwards (reset): start over
            self.ring.clear()
        p = self.tmp / "rw.a8s"
        self.emu.save_state(p)
        side = Path(str(p) + ".a8h")
        blob = zlib.compress(p.read_bytes(), 1)
        self.ring.append({"frame": pos["frame"], "cycles": pos["cycles"], "data": blob,
                          "side": side.read_bytes() if side.exists() else b"", "size": len(blob)})
        cap = rewind_cap()
        while len(self.ring) > 1 and (len(self.ring) > REWIND_MAX_ENTRIES
                                      or sum(e["size"] for e in self.ring) > cap):
            self.ring.pop(0)

    def _restore(self, e: dict):
        emu = self.emu
        p = self.tmp / "rw-load.a8s"
        p.write_bytes(zlib.decompress(e["data"]))
        Path(str(p) + ".a8h").write_bytes(e["side"])
        held, load_frame = list(emu._held), emu.load_frame
        emu.load_state(p)
        emu.load_frame = load_frame           # frame numbering since load survives a state load
        emu._held = held
        emu._push_input(log=False)

    # ------------------------------------------------------------ rewinding
    def rewind(self, unit: str = "instruction", count: int = 1) -> dict:
        if not self.on:
            raise EmulatorError("rewind is off: emu_rewind_enable first (the /debug page does it)")
        if unit not in ("instruction", "frame"):
            raise ValueError("unit is instruction or frame")
        count = max(1, int(count))
        emu = self.emu
        pos = emu.position()
        if not self.ring:
            raise EmulatorError("no history yet: run forward first")
        saved_stop = emu.last_stop
        mark = emu.mark
        try:
            if unit == "frame":
                target = pos["frame"] - count
                cands = [e for e in self.ring if e["frame"] <= target]
                if not cands:
                    raise EmulatorError(f"history too short: oldest snapshot is frame {self.ring[0]['frame']}, "
                                        f"asked for {target}")
                s = cands[-1]
                self._restore(s)
                if target > s["frame"]:
                    emu._run(target - s["frame"], nobreak=1)
                keep = [e for e in self.ring if e["frame"] <= target]
            else:
                tgt = self._instruction_cycle(pos, count)
                s = [e for e in self.ring if e["cycles"] < tgt or e["cycles"] == tgt][-1]
                self._restore(s)
                if tgt > s["cycles"]:
                    self._run_to_cycle(tgt)
                keep = [e for e in self.ring if e["cycles"] <= tgt]
            self.ring = keep or self.ring[:1]
        finally:
            emu.mark = max(mark, emu.log_end())      # replayed log lines are not "new"
        emu.last_stop = saved_stop
        r = emu.regs()
        emu.last_stop = {"why": "rewind", "reason": "rewind", "pc": r["PC"], "symbol": emu.symbols.name_of(r["PC"])}
        return {"unit": unit, "count": count, "regs": r, "pc": r["PC"], "position": emu.position(),
                "next": emu.disasm("pc", 1), "rewind": self.status()}

    def _run_to_cycle(self, cycle: int):
        emu = self.emu
        pos = emu.position()
        frames = (cycle - pos["cycles"]) // emu.cycles_per_frame + 3
        emu._run(frames, at=cycle, nobreak=1)

    def _instruction_cycle(self, cur: dict, count: int) -> int:
        """Start cycle of the instruction `count` before the current one."""
        emu = self.emu
        regs = emu.regs()
        before = [e for e in self.ring if e["cycles"] < cur["cycles"]]
        if not before:
            raise EmulatorError("history too short: no snapshot before the current instruction")
        if count > 8000:
            raise EmulatorError("at most 8000 instructions back at a time (use frames for more)")
        emu.trace_enable(True, True)
        try:
            self._restore(before[-1])
            self._run_to_cycle(cur["cycles"])
            tr = emu.trace_take(count + 4)
        finally:
            emu.trace_enable(False, False)
        # the replay stops before executing the instruction that was current: it is the last entry
        if not tr or tr[-1][0] != regs["PC"]:
            raise EmulatorError("replay diverged (the machine was changed from outside): history cleared")
        if len(tr) <= count:
            raise EmulatorError("history too short for that many instructions: rewind by frames, "
                                "or run with rewind on for longer")
        return tr[-1 - count][1]

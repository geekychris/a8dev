"""A tiny 6502 + the slice of the Emulator interface the Debugger uses, for headless tests.

Opcodes: LDA# AD STA INC DEC JSR RTS JMP BEQ NOP LDX# (enough for calls, recursion and loops).
A frame is 1000 cycles. Results have the shape of ``Emulator._result``.
"""
from __future__ import annotations

import pickle
import tempfile
from pathlib import Path

from a8dev import cpu6502
from a8dev.emu import EmulatorError
from a8dev.symbols import Symbols

CPF = 1000
CYC = {0xA9: 2, 0xAD: 4, 0x8D: 4, 0xEE: 6, 0xCE: 6, 0x20: 6, 0x60: 6, 0x4C: 3, 0xF0: 2, 0xEA: 2, 0xA2: 2}
SIZE = {0xA9: 2, 0xAD: 3, 0x8D: 3, 0xEE: 3, 0xCE: 3, 0x20: 3, 0x60: 1, 0x4C: 3, 0xF0: 2, 0xEA: 1, 0xA2: 2}

# main (loop) / f / g / r (recursive: r calls itself `depth` times)
PROGRAM = {
    0x2000: [0xA9, 0x03, 0x8D, 0x10, 0x30, 0x20, 0x00, 0x23, 0x20, 0x00, 0x21, 0xEE, 0x01, 0x30, 0x4C, 0x00, 0x20],
    0x2100: [0x20, 0x00, 0x22, 0xEA, 0x60],
    0x2200: [0xA9, 0x05, 0x8D, 0x00, 0x30, 0x60],
    0x2300: [0xCE, 0x10, 0x30, 0xF0, 0x03, 0x20, 0x00, 0x23, 0x60],
}
SYMS = {"_main": 0x2000, "_f": 0x2100, "_g": 0x2200, "_r": 0x2300, "_counter": 0x3001, "_depth": 0x3010,
        "_flag": 0x3000}

DBG = """version\tmajor=2,minor=0
file\tid=0,name="t.c",size=1,mtime=0,mod=0
mod\tid=0,name="t.o",file=0
seg\tid=0,name="CODE",start=0x002000,size=0x0400,addrsize=absolute,type=ro
span\tid=0,seg=0,start=0,size=5
span\tid=1,seg=0,start=5,size=3
span\tid=2,seg=0,start=8,size=3
span\tid=3,seg=0,start=11,size=3
span\tid=4,seg=0,start=14,size=3
span\tid=5,seg=0,start=0x100,size=3
span\tid=6,seg=0,start=0x103,size=2
span\tid=7,seg=0,start=0x200,size=6
span\tid=8,seg=0,start=0x300,size=5
span\tid=9,seg=0,start=0x305,size=3
span\tid=10,seg=0,start=0x308,size=1
span\tid=20,seg=0,start=0,size=17
span\tid=21,seg=0,start=0x100,size=5
span\tid=22,seg=0,start=0x200,size=6
span\tid=23,seg=0,start=0x300,size=9
line\tid=0,file=0,line=10,type=1,span=0
line\tid=1,file=0,line=11,type=1,span=1
line\tid=2,file=0,line=12,type=1,span=2
line\tid=3,file=0,line=13,type=1,span=3
line\tid=4,file=0,line=14,type=1,span=4
line\tid=5,file=0,line=20,type=1,span=5
line\tid=6,file=0,line=21,type=1,span=6
line\tid=7,file=0,line=30,type=1,span=7
line\tid=8,file=0,line=40,type=1,span=8
line\tid=9,file=0,line=41,type=1,span=9
line\tid=10,file=0,line=42,type=1,span=10
scope\tid=0,name="",mod=0,size=1,span=20+21+22+23
scope\tid=1,name="_main",mod=0,size=17,span=20
scope\tid=2,name="_f",mod=0,size=5,span=21
scope\tid=3,name="_g",mod=0,size=6,span=22
scope\tid=4,name="_r",mod=0,size=9,span=23
"""


class Result(dict):
    pass


class Fake:
    machine = "130xe"
    tv = "pal"
    cycles_per_frame = CPF

    def __init__(self, dbg_path: Path | None = None):
        self.mem = bytearray(65536)
        for a, bs in PROGRAM.items():
            self.mem[a:a + len(bs)] = bytes(bs)
        self.a = self.x = self.y = 0
        self.s = 0xFF
        self.p = 0x30
        self.pc = 0x2000
        self.cycles = 0
        self.frame = 0
        self.symbols = Symbols()
        self.symbols.addr.update(SYMS)
        self.program = str(dbg_path.with_suffix(".xex")) if dbg_path else None
        self._bps: dict[int, dict] = {}
        self._watches: dict[int, dict] = {}
        self._next = 1
        self._held: list[str] = []
        self.load_frame = 0
        self.mark = 0
        self.last_stop = None
        self._tmp = Path(tempfile.mkdtemp(prefix="fake6502-"))
        self._trace_on = False
        self._trace: list[tuple[int, int]] = []
        self._mid = False
        self.stop_at_cycle = None

    # ----------------------------------------------------------- the CPU
    def _push(self, v):
        self.mem[0x100 + self.s] = v & 0xFF
        self.s = (self.s - 1) & 0xFF

    def _pull(self):
        self.s = (self.s + 1) & 0xFF
        return self.mem[0x100 + self.s]

    def _accesses(self, op):
        """(read_addr, write_addr) of the instruction at pc"""
        ea = self.mem[self.pc + 1] | self.mem[self.pc + 2] << 8 if SIZE[op] == 3 else None
        if op == 0xAD:
            return ea, None
        if op in (0x8D,):
            return None, ea
        if op in (0xEE, 0xCE):
            return ea, ea
        return None, None

    def _exec(self) -> tuple[int | None, int | None, int]:
        pc = self.pc
        op = self.mem[pc]
        if op not in SIZE:
            raise EmulatorError(f"fake6502: opcode {op:02X} at {pc:04X}")
        n = SIZE[op]
        arg = self.mem[(pc + 1) & 0xFFFF] | self.mem[(pc + 2) & 0xFFFF] << 8
        ea = arg if n == 3 else None
        old = self.mem[ea] if ea is not None else 0
        self.pc = (pc + n) & 0xFFFF
        if op == 0xA9:
            self.a = arg & 0xFF
        elif op == 0xA2:
            self.x = arg & 0xFF
        elif op == 0xAD:
            self.a = self.mem[ea]
        elif op == 0x8D:
            self.mem[ea] = self.a
        elif op == 0xEE:
            self.mem[ea] = (self.mem[ea] + 1) & 0xFF
            self._z(self.mem[ea])
        elif op == 0xCE:
            self.mem[ea] = (self.mem[ea] - 1) & 0xFF
            self._z(self.mem[ea])
        elif op == 0x20:
            self._push((self.pc - 1) >> 8)
            self._push((self.pc - 1) & 0xFF)
            self.pc = ea
        elif op == 0x60:
            lo = self._pull()
            hi = self._pull()
            self.pc = ((hi << 8 | lo) + 1) & 0xFFFF
        elif op == 0x4C:
            self.pc = ea
        elif op == 0xF0:
            if self.p & 2:
                self.pc = (self.pc + (arg & 0xFF)) & 0xFFFF
        self.cycles += CYC[op]
        return (ea if op in (0xAD, 0xEE, 0xCE) else None), (ea if op in (0x8D, 0xEE, 0xCE) else None), old

    def _z(self, v):
        self.p = (self.p & ~2) | (2 if v == 0 else 0)

    # ----------------------------------------------------------- the Emulator slice
    def regs(self):
        return {"A": self.a, "X": self.x, "Y": self.y, "S": self.s, "P": self.p, "PC": self.pc, "FLAGS": ""}

    def read_mem(self, addr, length=1, bank=None, space="cpu"):
        a = self.addr(addr)
        return bytes(self.mem[a:a + int(length)])

    def peek(self, addr):
        return self.mem[self.addr(addr)]

    def addr(self, e):
        return self.symbols.resolve(e)

    def position(self):
        return {"frame": self.frame, "since_load": self.frame - self.load_frame, "cycles": self.cycles,
                "tstates": 0, "midframe": self._mid}

    def status(self):
        return {"mode": "paused", "frame": self.frame, "pc": self.pc}

    def log_end(self):
        return 0

    def disasm(self, addr="pc", count=12):
        a = self.pc if addr == "pc" else self.addr(addr)
        out = []
        for _ in range(count):
            n, b, text = cpu6502.disasm_one(lambda x: self.mem[x & 0xFFFF], a, lambda v: None)
            out.append(f"  {a:04X}  {' '.join(f'{x:02X}' for x in b):<9} {text}")
            a += n
        return out

    def hw(self):
        return {}

    def _res(self, why, ran, **kw):
        r = Result(why=why, reason=why, frames=ran, frame=self.frame, cycles=self.cycles, pc=self.pc,
                   regs=self.regs(), symbol=self.symbols.name_of(self.pc), midframe=self._mid,
                   since_load=self.frame - self.load_frame)
        r.update(kw)
        self.last_stop = {"why": why, "pc": self.pc}
        return r

    def _one(self):
        """execute one instruction; returns a stop dict or None"""
        self._note_pc()
        rd, wr, old = self._exec()
        stop = None
        for i, w in self._watches.items():
            for acc, ea in (("r", rd), ("w", wr)):
                if ea is not None and acc in w["kind"] and w["addr"] <= ea < w["addr"] + w["length"]:
                    stop = dict(why="watchpoint", id=i, addr=f"{ea:04x}", access=acc, insn_pc=f"{self.pc:04x}",
                                value=f"{self.mem[ea]:02x}", old=f"{old:02x}")
        if self.cycles // CPF > self.frame:
            self.frame = self.cycles // CPF
            self.crossed = True
        return stop

    def _run_loop(self, frames, steps=None, nobreak=False, at=None):
        start_frame = self.frame
        n = 0
        while True:
            if at is not None and self.cycles >= at:
                return self._stop("at", start_frame)
            if steps is not None and n >= steps:
                return self._stop("step", start_frame)
            if not nobreak and n > 0:               # resuming from a breakpoint does not re-stop on it
                for i, b in self._bps.items():
                    if b["addr"] == self.pc:
                        return self._stop("breakpoint", start_frame, id=i, **{"break": b["desc"]})
            stop = self._one()
            n += 1
            if stop and not nobreak:
                return self._stop(stop.pop("why"), start_frame, **stop)
            if steps is None and at is None and self.frame - start_frame >= frames:
                self._mid = False
                return self._res("frames", self.frame - start_frame)

    def _note_pc(self):
        """the C hook sees the instruction a run stops before: it is in the trace too (once)"""
        if self._trace_on and (not self._trace or self._trace[-1] != (self.pc, self.cycles)):
            self._trace.append((self.pc, self.cycles))

    def _stop(self, why, start_frame, **kw):
        self._note_pc()
        self._mid = True
        return self._res(why, self.frame - start_frame, **kw)

    def _run(self, frames, steps=None, nobreak=0, at=None, **kw):
        # a stop at a breakpoint is not re-reported when resuming from the same pc
        return self._run_loop(int(frames), steps, bool(nobreak), at)

    def run(self, frames=1):
        return self._run(frames)

    def continue_(self, max_frames=500):
        r = self._run(max_frames)
        r["stopped"] = r["why"] in ("breakpoint", "watchpoint")
        return r

    def stepi(self, count=1):
        r = self._run(1, steps=int(count))
        return {**r, "pc_symbol": r["symbol"], "next": self.disasm("pc", 1)}

    # ---- breakpoints
    def break_at(self, addr):
        a = self.addr(addr)
        i = self._next
        self._next += 1
        b = {"index": i, "addr": a, "desc": f"{addr}"}
        self._bps[i] = b
        return b

    def watch(self, addr, length=1, kind="w"):
        a = self.addr(addr)
        i = self._next
        self._next += 1
        w = {"index": i, "addr": a, "length": int(length), "kind": kind, "desc": f"{addr}"}
        self._watches[i] = w
        return w

    def delete(self, index=None, addr=None):
        if index is None and addr is None:
            self._bps.clear()
            self._watches.clear()
            return
        self._bps.pop(index, None)
        self._watches.pop(index, None)

    def breakpoints(self):
        return {"breakpoints": [{**b, "hits": 0} for b in self._bps.values()],
                "watchpoints": [{**w, "hits": 0} for w in self._watches.values()]}

    # ---- states / trace (rewind)
    def save_state(self, path):
        p = Path(path)
        p.write_bytes(pickle.dumps((bytes(self.mem), self.a, self.x, self.y, self.s, self.p, self.pc,
                                    self.cycles, self.frame)))
        Path(str(p) + ".a8h").write_bytes(b"x")
        return str(p)

    def load_state(self, path):
        (m, self.a, self.x, self.y, self.s, self.p, self.pc, self.cycles, self.frame) = pickle.loads(
            Path(path).read_bytes())
        self.mem = bytearray(m)
        self._mid = False

    def _push_input(self, log=True, state=None):
        pass

    def trace_enable(self, on=True, clear=True):
        self._trace_on = bool(on)
        if clear:
            self._trace = []
        return {"on": on, "total": len(self._trace)}

    def trace_take(self, n=64):
        return self._trace[-n:]

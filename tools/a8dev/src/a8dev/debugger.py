"""Source-level debugger on top of Emulator: stepping, conditional breakpoints,
value-filtered and read watchpoints, watch expressions, call stack, hardware
inspectors and rewind.

All state lives in the session process; ``debug_commands`` exposes it through the
Session command table, so the CLI, MCP tools and the DevBench /debug page share
one implementation.

Native (in the emulator): breakpoints, read/write watchpoints, instruction and
step-over runs. Host side (here): conditions, value filters, step out, line
stepping, run to cursor, expressions, call stack, rewind.
"""
from __future__ import annotations

import bisect
import re
from pathlib import Path

from . import cpu6502, inspectors
from .callstack import build_callstack, c_stack
from .dbgfile import DbgError, DbgFile, LINE_C
from .emu import EmulatorError
from .expr import Context, ExprError, evaluate
from .rewind import REWIND_INTERVAL, Rewind

STOPPING = ("breakpoint", "watchpoint", "cpu_jam")


def _hex(v) -> int | None:
    try:
        return int(v, 16) if isinstance(v, str) else None if v is None else int(v)
    except ValueError:
        return None


class Debugger:
    def __init__(self, emu, rewind: Rewind | None = None):
        self.emu = emu
        self.rw = rewind if rewind is not None else Rewind(emu)
        self.dbg: DbgFile | None = None
        self.dbg_error: str | None = None
        self._dbg_key = None
        self.cond: dict[int, dict] = {}          # native bp id -> {addr, cond, hits}
        self.line_bps: list[dict] = []           # {file, line, addr, id}
        self.watches: dict[int, dict] = {}       # native watch id -> {addr,len,mode,value,hits}
        self.exprs: list[str] = []
        self._labels_key = None
        self.last_stop: dict | None = None

    # ------------------------------------------------------------ debug info
    def refresh(self):
        """(Re)load the .dbg next to the program when the program or file changed."""
        prg = self.emu.program
        p = Path(prg).with_suffix(".dbg") if prg else None
        key = (str(p), p.stat().st_mtime_ns) if p and p.exists() else (str(p) if p else None, None)
        if key == self._dbg_key:
            return
        self._dbg_key = key
        self.dbg, self.dbg_error = None, None
        if p and p.exists():
            try:
                self.dbg = DbgFile.load(p)
            except (OSError, DbgError) as ex:
                self.dbg_error = str(ex)
        # line breakpoints that still resolve keep working; the rest are dropped
        keep = []
        for b in self.line_bps:
            a = self.dbg.line_to_addrs(b["file"], b["line"]) if self.dbg else []
            if a and a[0] == b["addr"]:
                keep.append(b)
            else:
                self._del_native(b["id"])
        self.line_bps = keep

    def invalidate(self):
        """The machine was changed from outside: history is no longer valid."""
        self.rw.invalidate()

    # ------------------------------------------------------------ helpers
    def _regs(self) -> dict:
        r = self.emu.regs()
        return {"pc": r["PC"], "a": r["A"], "x": r["X"], "y": r["Y"], "sp": r["S"], "p": r["P"]}

    def eval(self, expr: str) -> int:
        return evaluate(expr, Context(self._regs(), self.emu.peek, self.emu.symbols.resolve))

    def _labels(self):
        sy = self.emu.symbols
        if self._labels_key is None or self._labels_key[0] != len(sy.addr):
            lab = sorted((a, n) for n, a in sy.addr.items()
                         if "@" not in n and not n.startswith("__") and not re.fullmatch(r"L[0-9A-F]{4}", n))
            self._labels_key = (len(sy.addr), [a for a, _ in lab], lab)
        return self._labels_key[1], self._labels_key[2]

    def fn_of(self, addr: int):
        if self.dbg:
            f = self.dbg.function_at(addr)
            if f:
                return f
        addrs, lab = self._labels()
        i = bisect.bisect_right(addrs, addr) - 1
        return lab[i][0] if i >= 0 and addr - lab[i][0] < 0x1000 else None

    def line_of(self, addr: int) -> str | None:
        r = self.dbg.addr_to_line(addr) if self.dbg else None
        return f"{r[0]}:{r[1]}" if r else None

    def _cur_loc(self):
        return self.dbg.addr_to_line(self._regs()["pc"]) if self.dbg else None

    def _del_native(self, i):
        try:
            self.emu.delete(index=i)
        except EmulatorError:
            pass

    # ------------------------------------------------------------ running
    def _classify(self, r: dict, temp: dict, tids: dict) -> dict | None:
        """A native stop -> a user-visible stop, or None to resume (false condition, temp not met)."""
        i = r.get("id")
        why = r["why"]
        regs = self._regs()
        if why == "cpu_jam":
            return {"stop": "cpu_jam"}
        if why == "breakpoint":
            if i in tids:
                return {"stop": "temp"} if temp[tids[i]](regs) else None
            c = self.cond.get(i)
            if c and c.get("cond"):
                try:
                    ok = bool(self.eval(c["cond"]))
                except ExprError as ex:
                    c["error"] = str(ex)           # a broken condition stops: the user must see it
                    ok = True
                if not ok:
                    return None
            if c:
                c["hits"] = c.get("hits", 0) + 1
                return {"stop": "breakpoint", "condition": c.get("cond"), "hits": c["hits"],
                        **({"error": c["error"]} if c.get("error") else {})}
            return {"stop": "breakpoint"}
        if why == "watchpoint":
            addr, val = _hex(r.get("addr")), _hex(r.get("value"))
            w = self.watches.get(i)
            if w:
                if w.get("value") is not None and val != w["value"]:
                    return None
                w["hits"] = w.get("hits", 0) + 1
            return {"stop": "watch", "addr": addr, "access": r.get("access"), "value": val,
                    "old": _hex(r.get("old")), "insn_pc": _hex(r.get("insn_pc")),
                    "symbol": self.emu.symbols.name_of(addr) if addr is not None else None}
        return {"stop": why}

    def go(self, max_frames: int = 500, temp: dict | None = None) -> dict:
        """Run until a user stop. ``temp`` = {addr: accept(regs)->bool}: internal breakpoints
        (run to cursor / step over / step out). Returns {"stop": reason, ...}."""
        self.refresh()
        emu = self.emu
        temp = temp or {}
        tids = {}
        for a in temp:
            tids[emu.break_at(a)["index"]] = a
        try:
            left = int(max_frames)
            ran = 0
            while True:
                chunk = max(1, min(left, REWIND_INTERVAL)) if self.rw.on else max(1, left)
                r = emu.continue_(chunk)
                n = int(r.get("frames", 0))
                left -= n
                ran += n
                if r["why"] in STOPPING:
                    stop = self._classify(r, temp, tids)
                    if stop is not None:
                        return self._finish({**self._native(r), **stop, "frames": ran})
                    if left <= 0:
                        return self._finish({"stop": "frames", "frames": ran})
                    continue
                if r["why"] not in ("frames", "frame_limit", "position"):
                    return self._finish({"stop": r["why"], "frames": ran})
                self.rw.snapshot()
                if left <= 0:
                    return self._finish({"stop": "frames", "frames": ran})
        finally:
            for i in tids:
                self._del_native(i)

    @staticmethod
    def _native(r: dict) -> dict:
        """The emulator's own result keys (kept so existing callers of continue/step_over see them)."""
        return {k: r[k] for k in ("why", "reason", "frame", "since_load", "cycles", "midframe", "regs", "symbol",
                                  "break", "id") if k in r}

    def run_frames(self, frames: int = 1) -> dict:
        """Plain ``run`` that keeps the rewind history: chunks of REWIND_INTERVAL frames."""
        left, ran, r = max(1, int(frames)), 0, {}
        while left > 0:
            r = self.emu.run(min(left, REWIND_INTERVAL) if self.rw.on else left)
            n = int(r.get("frames", 0))
            ran += n
            left -= max(n, 1) if r["why"] not in STOPPING else left
            if r["why"] in STOPPING:
                break
            self.rw.snapshot()
        return {**r, "frames": ran}

    def _finish(self, res: dict) -> dict:
        pc = self._regs()["pc"]
        res.setdefault("pc", pc)
        res["pc_symbol"] = self.emu.symbols.name_of(pc)
        res["line"] = self.line_of(pc)
        self.last_stop = res
        return res

    def brief(self, res: dict) -> dict:
        r = self.emu.regs()
        return {**res, "regs": r, "pc": r["PC"], "next": self.emu.disasm("pc", 1)}

    # ------------------------------------------------------------ stepping
    def step_instruction(self) -> dict:
        self.refresh()
        r = self.emu.stepi(1)
        res = self._finish({"stop": "step" if r["why"] == "step" else r["why"]})
        return self.brief(res)

    def step_over(self) -> dict:
        self.refresh()
        r = self._regs()
        if self.emu.peek(r["pc"]) != 0x20:
            return self.step_instruction()
        sp0, ret = r["sp"], (r["pc"] + 3) & 0xFFFF
        return self.brief(self.go(500, {ret: lambda g: g["sp"] >= sp0}))

    def step_out(self, max_frames: int = 500) -> dict:
        """Run until the current function returns to its caller."""
        self.refresh()
        r = self._regs()
        sp0 = r["sp"]
        fr = self.callstack(items=1)["frames"]
        if len(fr) > 1:
            ret = fr[1]["return"]
            return self.brief(self.go(max_frames, {ret: lambda g: g["sp"] > sp0}))
        # no caller found on the stack: step until the RTS of this level has run
        depth = 0
        res = {"stop": "step-out"}
        for _ in range(200000):
            pc = self._regs()["pc"]
            op = self.emu.peek(pc)
            if op == 0x20:
                depth += 1
                stop = self.step_over()
                if stop.get("stop") not in ("step", "temp"):
                    return stop
                depth -= 1
                continue
            self.emu.stepi(1)
            if op in (0x60, 0x40):
                break
        return self.brief(self._finish(res))

    def step_line(self, mode: str = "into", max_steps: int = 20000) -> dict:
        """Source stepping: run until the source line changes. mode: into | over."""
        self.refresh()
        if not self.dbg:
            res = self.step_over() if mode == "over" else self.step_instruction()
            return {"error": "no debug info (.dbg) for this program; stepped one instruction", **res}
        if mode not in ("into", "over"):
            raise ValueError("mode is into or over")
        emu = self.emu
        start = self._cur_loc()
        sp0 = self._regs()["sp"]
        for _ in range(max_steps):
            r = self._regs()
            pc = r["pc"]
            if emu.peek(pc) == 0x20 and (mode == "over" or self.dbg.addr_to_line(
                    emu.peek(pc + 1) | emu.peek(pc + 2) << 8) is None):
                res = self.step_over()             # also steps over code without line info
                if res.get("stop") not in ("step", "temp"):
                    return res
            else:
                w = emu.stepi(1)
                if w["why"] not in ("step",):
                    return self.brief(self._finish({"stop": w["why"]}))
            r = self._regs()
            loc = self.dbg.addr_to_line(r["pc"])
            if loc is None:
                continue
            if (start is None or loc[:2] != start[:2] or r["sp"] != sp0) and \
                    r["pc"] in self.dbg.line_to_addrs(loc[0], loc[1]):
                break
        return self.brief(self._finish({"stop": "step"}))

    def run_to(self, addr, max_frames: int = 500) -> dict:
        a = self.emu.addr(addr)
        return self.brief(self.go(max_frames, {a: lambda g: True}))

    def run_to_line(self, file: str, line: int, max_frames: int = 500) -> dict:
        self.refresh()
        a = self._line_addrs(file, line)
        return self.brief(self.go(max_frames, {x: (lambda g: True) for x in a}))

    # ------------------------------------------------------------ breakpoints
    def _line_addrs(self, file, line):
        if not self.dbg:
            raise ValueError("no debug info (.dbg) loaded for this program")
        a = self.dbg.line_to_addrs(file, int(line))
        if not a:
            raise ValueError(f"no code at {file}:{line}")
        return a

    def break_line(self, file: str, line: int, toggle: bool = False) -> dict:
        self.refresh()
        for b in list(self.line_bps):
            if b["file"] == file and b["line"] == int(line):
                if toggle:
                    self.line_bps.remove(b)
                    self._del_native(b["id"])
                return self.bp_list()
        a = self._line_addrs(file, line)
        nb = self.emu.break_at(a[0])
        self.line_bps.append({"file": file, "line": int(line), "addr": a[0], "id": nb["index"]})
        return self.bp_list()

    def break_if(self, addr, cond: str | None = None) -> dict:
        a = self.emu.addr(addr)
        if cond:
            self.eval(cond)                    # validate now (symbols, syntax)
        nb = self.emu.break_at(addr)
        self.cond[nb["index"]] = {"addr": a, "cond": cond or None, "hits": 0}
        return self.bp_list()

    def watch_ex(self, addr, length: int = 1, mode: str = "w", value=None) -> dict:
        if mode not in ("w", "r", "rw"):
            raise ValueError("mode is w, r or rw")
        v = None if value in (None, "") else (int(value) if isinstance(value, int) else self.eval(str(value)))
        if v is not None and not 0 <= v <= 255:
            raise ValueError("a value filter is one byte (0..255)")
        w = self.emu.watch(addr, int(length), mode)
        self.watches[w["index"]] = {"addr": w["addr"], "len": int(length), "mode": mode, "value": v, "hits": 0}
        return self.bp_list()

    def watch_expr(self, expr: str | None = None, remove: bool = False) -> dict:
        if expr:
            if remove:
                self.exprs = [e for e in self.exprs if e != expr]
            else:
                self.eval(expr)
                if expr not in self.exprs:
                    self.exprs.append(expr)
        return {"exprs": self.eval_exprs()}

    def eval_exprs(self) -> list[dict]:
        out = []
        for e in self.exprs:
            try:
                v = self.eval(e)
                out.append({"expr": e, "value": v, "hex": f"${v & 0xFFFF:04X}"})
            except (ExprError, EmulatorError) as ex:
                out.append({"expr": e, "error": str(ex)})
        return out

    def delete(self, index=None, addr=None) -> dict:
        """Drop a breakpoint/watchpoint (by id, or every one at addr; neither = everything) and our metadata."""
        emu = self.emu
        if index is None and addr is None:
            ids = set(emu._bps) | set(emu._watches)
            emu.delete()
        else:
            ids = set()
            if index is not None:
                ids.add(int(index))
            if addr is not None:
                a = emu.addr(addr)
                ids |= {i for i, b in {**emu._bps, **emu._watches}.items() if b.get("addr") == a}
            for i in ids:
                emu.delete(index=i)
        for i in ids:
            self.cond.pop(i, None)
            self.watches.pop(i, None)
        self.line_bps = [b for b in self.line_bps if b["id"] not in ids]
        return self.bp_list()

    def bp_list(self) -> dict:
        base = self.emu.breakpoints()
        for b in base["breakpoints"]:
            c = self.cond.get(b["index"])
            if c:
                b["condition"], b["hits"] = c["cond"], max(c["hits"], b.get("hits", 0))
            for lb in self.line_bps:
                if lb["id"] == b["index"]:
                    b["file"], b["line"] = lb["file"], lb["line"]
        for w in base["watchpoints"]:
            m = self.watches.get(w["index"])
            if m:
                w["value"] = m["value"]
        base["line_breakpoints"] = list(self.line_bps)
        return base

    # ------------------------------------------------------------ stack
    def csp_addr(self) -> int | None:
        sy = self.emu.symbols
        for n in ("c_sp", "sp"):                     # cc65 2.19 git says c_sp, 2.18 says sp
            a = sy.addr.get(n)
            if a is not None and a < 0x100:
                return a
        return None

    def callstack(self, items: int = 8) -> dict:
        emu = self.emu
        self.refresh()
        r = self._regs()
        stack = emu.read_mem(0x100, 0x100)
        frames = build_callstack(r, lambda a: stack[a & 0xFF], emu.peek, emu.symbols.name_of,
                                 self.fn_of, items, self.line_of)
        sp = self.csp_addr()
        return {"frames": frames, "c_stack": c_stack(emu.peek, sp, self.dbg, r["pc"]) if sp is not None else None}

    # ------------------------------------------------------------ source
    def source(self, file: str) -> dict:
        """Text and line->address map of a source file of the .dbg. A file that cannot be found
        is not an error: ``missing: true`` tells the UI to show the disassembly instead."""
        self.refresh()
        name = self.dbg._match_file(file) if self.dbg else None
        if name is None:
            raise ValueError(f"{file!r} is not a source file of this program")
        lines = {}
        for (f, ln), addrs in self.dbg._by_line.items():
            if f == name:
                lines[ln] = min(addrs)
        p = self.resolve_source(name)
        if p is None:
            return {"file": name, "text": None, "lines": lines, "missing": True}
        return {"file": name, "text": p.read_text(errors="replace"), "lines": lines, "missing": False}

    def resolve_source(self, name: str) -> Path | None:
        """Find a .dbg source name on disk: project dir, repo root, sdk dirs. Only files inside the repo."""
        prg = Path(self.emu.program) if self.emu.program else None
        if not prg or not self.dbg:
            return None
        proj = prg.parent.parent
        root = proj.parent.parent
        try:
            root = root.resolve()
        except OSError:
            return None
        for c in self.dbg.source_candidates(name, proj, root):
            try:
                c = c.resolve()
                if c.is_file() and root in c.parents:
                    return c
            except OSError:
                continue
        return None

    # ------------------------------------------------------------ rewind
    def rewind_enable(self, on: bool = True) -> dict:
        return self.rw.enable(on)

    def rewind(self, unit: str = "instruction", count: int = 1) -> dict:
        res = self.rw.rewind(unit, count)
        res["line"] = self.line_of(res["pc"])
        self.last_stop = {"stop": "rewind", "pc": res["pc"]}
        return res

    # ------------------------------------------------------------ inspectors
    def hw_inspect(self) -> dict:
        e = self.emu
        return inspectors.inspect_all(e.hw(), e.read_mem, e.machine, e.tv)

    # ------------------------------------------------------------ state for the UI
    def state(self) -> dict:
        self.refresh()
        e = self.emu
        r = e.regs()
        pc = r["PC"]
        loc = self.dbg.addr_to_line(pc) if self.dbg else None
        pos = e.position()
        s = r["S"]
        st = {"regs": r, "pc": pc, "position": pos, "frame": pos["frame"], "program": e.program,
              "has_dbg": bool(self.dbg), "dbg_error": self.dbg_error,
              "location": {"file": loc[0], "line": loc[1], "c": loc[2] == LINE_C} if loc else None,
              "function": (self.dbg.function_at(pc) if self.dbg else None) or e.symbols.name_of(pc),
              "disasm": e.disasm("pc", 12), "callstack": self.callstack(), "exprs": self.eval_exprs(),
              "breakpoints": self.bp_list(), "rewind": self.rw.status(), "last_stop": self.last_stop,
              "source_files": self.dbg.source_files() if self.dbg else [],
              "mode": e.status().get("mode")}
        st["stack"] = list(e.read_mem(0x100 + s + 1, min(16, 0xFF - s))) if s < 0xFF else []
        return st

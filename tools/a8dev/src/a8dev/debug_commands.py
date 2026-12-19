"""Session commands for the debugger (see docs/DEBUGGER.md).

``Session.commands()`` merges these in; each has an MCP tool of the same name
prefixed ``emu_`` (tests/unit/test_mcp_server.py checks that).
"""
from __future__ import annotations

# session commands that change the machine from outside: replaying from an old snapshot
# would no longer reproduce what happened, so they clear the rewind history
MUTATING = frozenset({
    "write_mem", "set_reg", "press", "hold", "release", "type", "joystick", "sequence", "console",
    "load", "reset", "reload", "power_cycle", "reboot", "machine", "load_state", "replay", "arcade_play",
    "run_until", "run_to", "run_to_addr", "run_until_signal", "raw", "record_input", "mount",
})


def commands(sess) -> dict:
    d = sess.debugger
    e = sess.emu

    def cont(max_frames=500):
        r = d.go(max_frames)
        return {**r, "stopped": r["stop"] not in ("frames", "frame_limit")}

    def run(frames=1):
        if d.rw.on:
            return d.run_frames(frames)
        return e.run(frames)

    return {
        "continue": (cont, "continue(max_frames=500): run until a breakpoint (conditions honoured), "
                           "watchpoint (value filters honoured) or max_frames; stop says why"),
        "run": (run, "run(frames): advance N frames (stops at breakpoints; keeps rewind history)"),
        "step_over": (lambda: d.step_over(), "step_over(): one instruction; a JSR runs until it returns"),
        "delete": (lambda index=None, addr=None: d.delete(index, addr),
                   "delete(index?|addr?): no args = every breakpoint and watchpoint"),
        "step_out": (lambda max_frames=500: d.step_out(max_frames),
                     "step_out(max_frames=500): run until the current function returns to its caller"),
        "step_line": (lambda mode="into": d.step_line(mode),
                      "step_line(mode=into|over): run to the next C/asm source line (needs the .dbg)"),
        "run_to_line": (lambda file, line, max_frames=500: d.run_to_line(file, int(line), max_frames),
                        "run_to_line(file, line, max_frames=500): run to a source line"),
        "break_line": (lambda file, line, toggle=False: d.break_line(file, int(line), toggle),
                       "break_line(file, line, toggle=false): breakpoint on a source line (file as in .dbg)"),
        "break_if": (lambda addr, condition=None: d.break_if(addr, condition),
                     "break_if(addr, condition?): breakpoint at addr with an expression condition, "
                     "e.g. 'a == 3 && byte(counter) > 9'; a false condition resumes"),
        "watch_ex": (lambda addr, length=1, mode="w", value=None: d.watch_ex(addr, int(length), mode, value),
                     "watch_ex(addr, length=1, mode=w|r|rw, value?): watchpoint with an optional byte value filter"),
        "watch_expr": (lambda expr=None, remove=False: d.watch_expr(expr, remove),
                       "watch_expr(expr?, remove=false): add/remove a watch expression; returns all values"),
        "eval": (lambda expr: {"expr": expr, "value": d.eval(expr)}, "eval(expr): evaluate an expression now"),
        "rewind_enable": (lambda on=True: d.rewind_enable(on),
                          "rewind_enable(on=true): keep frame snapshots so you can step backwards"),
        "rewind": (lambda unit="instruction", count=1: d.rewind(unit, int(count)),
                   "rewind(unit=instruction|frame, count=1): step back (needs rewind_enable and history)"),
        "rewind_status": (lambda: d.rw.status(), "rewind_status(): snapshots, bytes, oldest frame"),
        "debug_state": (lambda: d.state(),
                        "debug_state(): registers, source location, call stack, C locals, disassembly, "
                        "breakpoints, watch expressions, rewind status"),
        "hw_inspect": (lambda: d.hw_inspect(),
                       "hw_inspect(): decoded ANTIC display list, DMACTL, GTIA, POKEY, PIA/banks"),
        "source": (lambda file: d.source(file), "source(file): text + line->address map of a .dbg source file"),
    }

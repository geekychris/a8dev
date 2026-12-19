"""Source-level debugger against the real emulator and projects/dbtest.

Run by ./a8 selftest, or:  .venv/bin/python tools/a8dev/tests/test_debugger.py
Needs the emulator (./a8 setup) and a built dbtest (./a8 build dbtest; selftest builds it first).
Unit coverage of the same logic (fake 6502) is in tests/unit/test_debugger_logic.py.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools" / "a8dev" / "src"))

from a8dev.debugger import Debugger  # noqa: E402
from a8dev.emu import Emulator, EmulatorError, ProtocolError  # noqa: E402
from a8dev.session import Session  # noqa: E402

PROG = ROOT / "projects" / "dbtest" / "build" / "dbtest.xex"
failures = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'} {name}{f'  ({detail})' if detail and not ok else ''}")
    if not ok:
        failures.append(name)


def section(t):
    print(f"\n== {t}")


def boot():
    e = Emulator()
    e.load(str(PROG))
    assert e.run_until("db: ready", 300)
    return e


def line_addr(d, file, text):
    """address of the first source line of `file` containing text"""
    src = d.source(file)["text"].splitlines()
    n = next(i + 1 for i, t in enumerate(src) if text in t)
    return n, d.dbg.line_to_addrs(file, n)[0]


def depth(d):
    return len(d.callstack(items=30)["frames"])


def test_source_level():
    section("break, step, step out, run to cursor")
    with boot() as e:
        d = Debugger(e)
        d.refresh()
        check("debug info loaded", d.dbg is not None and "src/main.c" in d.dbg.source_files(), str(d.dbg_error))
        n_main, _ = line_addr(d, "src/main.c", "gfx_init(GFX_TEXT")
        d.break_line("src/main.c", n_main - 0)
        e.reload()
        e.run(1)
        r = d.go(300)
        check("break in main shows file and line", r["stop"] == "breakpoint" and r["line"] == f"src/main.c:{n_main}",
              str(r.get("line")))
        a = r["line"]
        r = d.step_line("over")
        check("line step advances", r["line"] != a and r["line"].startswith("src/main.c:"), str(r["line"]))
        d.delete()

        n_fact, _ = line_addr(d, "src/main.c", "if (n < 2)")
        d.break_line("src/main.c", n_fact)
        d.go(300)
        for _ in range(2):
            d.go(10)                                    # fact(5) -> fact(4) -> fact(3)
        d3 = depth(d)
        d.delete()                                      # (a breakpoint inside the recursion would stop the step-out)
        r = d.step_out()
        check("step out of fact at depth 3 returns to the depth-2 caller",
              depth(d) == d3 - 1 and r["line"] == "src/main.c:" + str(n_fact + 2) and "stop" in r,
              f"{d3} -> {depth(d)} at {r.get('line')}")
        check("... and it is inside _fact", "fact" in (d.state()["function"] or ""))
        while depth(d) > 2 and "fact" in (d.state()["function"] or ""):
            d.step_out()
        d.step_out()
        check("step out to main", "main" in (d.state()["function"] or ""), d.state()["function"])
        r = d.step_out()
        check("step out of main has nowhere to go and says so", r.get("error", "").startswith("no caller")
              and "main" in (d.state()["function"] or ""), str(r.get("error")))

        n_chain, a_chain = line_addr(d, "src/main.c", "chain();")
        r = d.run_to_line("src/main.c", n_chain)
        check("run to cursor", e.regs()["PC"] == a_chain and r["stop"] == "temp", hex(e.regs()["PC"]))
        check("temp breakpoint removed", e.breakpoints()["breakpoints"] == [])

        st = d.state()
        r = d.step_line("into")
        check("line into a call enters the asm routine", d.state()["location"]["file"].endswith("chain.s"),
              str(d.state()["location"]))
        names = [f.get("symbol") for f in d.callstack()["frames"]]
        check("call stack shows _chain under main", names[0].startswith("_chain") and any(
            (n or "").startswith("_main") for n in names), str(names))
        d.step_out()
        check("step out of the asm chain lands in main", "main" in d.state()["function"])
        check("debug_state has callstack, rewind, source files",
              {"callstack", "rewind", "source_files", "disasm", "regs"} <= set(st) and st["has_dbg"])


def test_conditions_and_watches():
    section("conditional break, value and read/write watches")
    with boot() as e:
        d = Debugger(e)
        d.refresh()
        d.break_if("fact", "a == 2")
        r = d.go(100)
        check("conditional break fires only when true", r["stop"] == "breakpoint" and e.regs()["A"] == 2
              and r["hits"] == 1, str(e.regs()))
        d.delete()
        d.watch_ex("counter", 1, "w")
        r = d.go(100)
        check("write watch reports insn_pc and value", r["stop"] == "watch" and r["value"] == r["old"] + 1
              and r["insn_pc"] is not None and d.line_of(r["insn_pc"]) is not None, str(r))
        v = r["value"]
        d.delete()
        d.watch_ex("counter", 1, "w", value=v + 3)
        r = d.go(200)
        check("value-filtered watch skips other values", r["stop"] == "watch" and r["value"] == v + 3, str(r))
        d.delete()
        d.watch_ex("table", 8, "r")
        r = d.go(5)
        check("a read watch that nothing satisfies runs to the frame limit", r["stop"] == "frames")
        d.delete()
        d.watch_ex("counter", 1, "r")
        r = d.go(50)
        check("read watch fires (the program reads counter)", r["stop"] == "watch" and r["access"] == "r", str(r))
        d.delete()
        d.watch_expr("byte(counter) + 1")
        a = d.eval_exprs()[0]["value"]
        d.go(8)
        check("watch expression re-evaluated at the next stop", d.state()["exprs"][0]["value"] != a)


def test_rewind():
    section("rewind")
    with boot() as e:
        d = Debugger(e)
        d.refresh()
        e.run(1)
        d.rewind_enable(True)
        d.go(12)
        n_c, a_c = line_addr(d, "src/main.c", "chain();")
        d.run_to_line("src/main.c", n_c)
        regs0, pos0 = e.regs(), e.position()
        for _ in range(4):
            d.step_instruction()
        regs4 = e.regs()
        d.rewind("instruction", 4)
        check("reverse-step restores registers and cycle", e.regs() == regs0 and e.position()["cycles"] == pos0["cycles"],
              f"{e.regs()} vs {regs0}")
        for _ in range(4):
            d.step_instruction()
        check("stepping forward again reaches the same state", e.regs() == regs4)
        d.go(7)
        f = e.position()["frame"]
        h = e.screen_hash()
        d.go(3)
        d.rewind("frame", 3)
        check("frame rewind lands on the frame", e.position()["frame"] == f and not e.position()["midframe"])
        check("frame rewind reproduces the screen hash", e.screen_hash() == h)
        d.invalidate()
        check("a host mutation clears history", d.rw.status()["snapshots"] == 0)
        try:
            d.rewind("frame", 1)
            check("rewind without history is an error", False)
        except EmulatorError:
            check("rewind without history is an error", True)


def test_hw_inspect_and_session():
    section("hw_inspect and the session commands")
    with boot() as e:
        s = Session(e, {})
        h = s.call("hw_inspect", {})
        hw = e.hw()
        dl = h["antic"]["display_list"]
        check("hw_inspect matches DMACTL/DLIST", h["antic"]["dlist"] == hw["antic"]["dlist"]
              and h["antic"]["dmactl_decoded"]["value"] == hw["antic"]["dmactl"]
              and dl and dl["entries"][0]["addr"] == hw["antic"]["dlist"] and dl["end"] == "jvb", str(dl and dl["end"]))
        check("dbtest is a text mode screen", any(x.get("mode") == 2 for x in dl["entries"]))
        names = s.commands()
        check("every debugger command is in the table", all(n in names for n in (
            "step_out", "step_line", "break_line", "break_if", "watch_ex", "watch_expr", "rewind_enable",
            "rewind", "rewind_status", "debug_state", "hw_inspect", "source", "run_to_line", "eval")))
        s.call("break_if", {"addr": "fact", "condition": "a == 3"})
        r = s.call("continue", {"max_frames": 100})
        check("continue honours the condition and keeps the old result keys",
              r["stopped"] and r["why"] == "breakpoint" and "regs" in r and e.regs()["A"] == 3, str(r.get("regs")))
        r = s.call("step_over", {})
        check("step_over keeps its result shape", "next" in r and "regs" in r and "pc_symbol" in r)
        s.call("write_mem", {"addr": "table", "hex": "ff"})
        check("write_mem clears rewind history", s.debugger.rw.status()["snapshots"] == 0)
        st = s.call("debug_state", {})
        check("debug_state names the C stack", st["callstack"]["c_stack"] is not None)
        check("delete returns the (empty) list", s.call("delete", {})["breakpoints"] == [])


def test_old_emulator():
    section("old emulator without trace/cov")
    with boot() as e:
        orig = e._kv

        def old(line, timeout=60.0):
            if line.split()[0] in ("trace", "cov"):
                raise ProtocolError(f"unknown command {line.split()[0]} (try help)")
            return orig(line, timeout)
        e._kv = old
        try:
            e.trace_enable(True)
            check("probe gives the rebuild error", False)
        except EmulatorError as ex:
            check("probe gives the rebuild error", "rebuild" in str(ex) and "./a8 setup" in str(ex), str(ex))
        check("has_trace is False", e.has_trace() is False)
        e._kv = orig


def main():
    if not PROG.exists():
        print(f"SKIP: {PROG} not built (./a8 build dbtest)")
        return 0
    test_source_level()
    test_conditions_and_watches()
    test_rewind()
    test_hw_inspect_and_session()
    test_old_emulator()
    print(f"\n{'OK' if not failures else 'FAIL: ' + str(len(failures)) + ' failure(s)'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

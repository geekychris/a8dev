"""Debugger logic against a fake 6502 (no emulator)."""
import pytest

from a8dev.debugger import Debugger
from a8dev.emu import EmulatorError

from fake6502 import DBG, Fake


@pytest.fixture()
def env(tmp_path):
    (tmp_path / "t.dbg").write_text(DBG)
    f = Fake(tmp_path / "t.xex")
    return f, Debugger(f)


def run_to_pc(d, f, pc):
    d.go(50, {pc: lambda g: True})
    assert f.pc == pc


def test_step_instruction_and_over(env):
    f, d = env
    r = d.step_instruction()
    assert r["stop"] == "step" and f.pc == 0x2002
    f.pc = 0x2005                                   # JSR r
    f.mem[0x3010] = 2
    sp = f.s
    r = d.step_over()
    assert f.pc == 0x2008 and f.s == sp and r["stop"] == "temp"


def test_step_into_then_out_returns_to_caller(env):
    f, d = env
    f.pc = 0x2008                                   # JSR f
    d.step_instruction()
    assert f.pc == 0x2100
    d.step_out()
    assert f.pc == 0x200B


def test_step_out_of_recursion_lands_in_right_caller(env):
    f, d = env
    f.pc = 0x2005                                   # JSR r (depth 3 -> 2 -> 1 -> 0)
    f.mem[0x3010] = 3
    d.step_instruction()                            # into r level 1
    for _ in range(2):                              # run into level 3 at the JSR r
        d.go(5, {0x2305: lambda g: True})
        d.step_instruction()                        # now at 0x2300 of the next level
    depth_frames = len(d.callstack(items=20)["frames"])
    assert depth_frames >= 4
    sp_before = f.s
    d.step_out()
    assert f.pc == 0x2308 and f.s == sp_before + 2  # returned to the caller one level up (after its JSR r)
    assert len(d.callstack(items=20)["frames"]) == depth_frames - 1


def test_step_line_over_jsr(env):
    f, d = env
    d.refresh()
    assert d.dbg is not None
    # line 12 (JSR f at $2008): step over runs f to completion and lands on line 13
    f.pc = 0x2008
    r = d.step_line("over")
    assert f.pc == 0x200B and r["line"] == "t.c:13"
    f.pc = 0x2008
    r = d.step_line("into")
    assert f.pc == 0x2100 and r["line"] == "t.c:20"


def test_step_line_without_dbg_degrades(tmp_path):
    f = Fake()
    d = Debugger(f)
    r = d.step_line("into")
    assert "no debug info" in r["error"] and f.pc == 0x2002


def test_run_to_cursor_removes_temp_breakpoint(env):
    f, d = env
    r = d.run_to_line("t.c", 30)
    assert f.pc == 0x2200 and r["stop"] == "temp"
    assert f.breakpoints()["breakpoints"] == []


def test_conditional_break_resumes_on_false(env):
    f, d = env
    d.break_if("_g", "byte(counter) == 3")
    r = d.go(100)
    assert r["stop"] == "breakpoint" and f.mem[0x3001] == 3 and f.pc == 0x2200
    assert r["hits"] == 1
    with pytest.raises(Exception):
        d.break_if("_g", "nosuch + 1")


def test_line_breakpoint_toggle(env):
    f, d = env
    bl = d.break_line("t.c", 41)
    assert bl["line_breakpoints"][0]["addr"] == 0x2305
    assert d.break_line("t.c", 41, toggle=True)["line_breakpoints"] == []
    with pytest.raises(ValueError):
        d.break_line("t.c", 999)


def test_write_watch_with_value_filter_and_read_watch(env):
    f, d = env
    d.watch_ex("_counter", 1, "w", value=3)
    r = d.go(100)
    assert r["stop"] == "watch" and r["value"] == 3 and r["old"] == 2 and r["insn_pc"] == 0x200E
    d.delete()
    d.watch_ex("_flag", 1, "r")
    f.mem[0x3000] = 0
    # nothing reads _flag: the run ends on the frame limit
    r = d.go(2)
    assert r["stop"] == "frames"
    d.delete()
    d.watch_ex("_depth", 1, "rw")
    r = d.go(5)
    assert r["stop"] == "watch" and r["access"] in ("r", "w")


def test_watch_expressions_reevaluated_each_stop(env):
    f, d = env
    d.watch_expr("byte(counter) * 2")
    d.watch_expr("a + x")
    v1 = d.eval_exprs()
    d.step_instruction()
    f.mem[0x3001] = 21
    v2 = d.state()["exprs"]
    assert v2[0]["value"] == 42 and v1[0]["value"] != 42
    assert d.watch_expr("a + x", remove=True)["exprs"][0]["expr"] == "byte(counter) * 2"
    with pytest.raises(Exception):
        d.watch_expr("1 +")


def test_delete_clears_metadata(env):
    f, d = env
    d.break_if("_g", "a == 5")
    d.watch_ex("_counter", 1, "w", value=1)
    d.break_line("t.c", 41)
    d.delete()
    assert not d.cond and not d.watches and not d.line_bps
    assert d.bp_list()["breakpoints"] == []


def test_rewind_instruction_restores_exact_registers(env):
    f, d = env
    d.rewind_enable(True)
    d.go(7)                                         # takes snapshots at frame boundaries
    d.step_instruction()
    before = (f.regs(), f.cycles, bytes(f.mem[0x3000:0x3020]))
    for _ in range(5):
        d.step_instruction()
    mid = f.regs()
    r = d.rewind("instruction", 5)
    assert (f.regs(), f.cycles, bytes(f.mem[0x3000:0x3020])) == before
    assert r["unit"] == "instruction"
    d.step_instruction()
    for _ in range(4):
        d.step_instruction()
    assert f.regs() == mid


def test_rewind_frame_and_history_errors(env):
    f, d = env
    with pytest.raises(EmulatorError):
        d.rewind("frame", 1)                        # not enabled
    d.rewind_enable(True)
    d.go(12)
    fr = f.frame
    d.rewind("frame", 3)
    assert f.frame == fr - 3
    with pytest.raises(EmulatorError):
        d.rewind("frame", 1000)


def test_invalidate_clears_history(env):
    f, d = env
    d.rewind_enable(True)
    d.go(6)
    assert d.rw.status()["snapshots"] >= 2
    d.invalidate()
    assert d.rw.status()["snapshots"] == 0 and d.rw.on


def test_callstack_c_stack_hidden_without_sp(env):
    f, d = env
    f.pc = 0x2105
    assert d.callstack()["c_stack"] is None


def test_source_missing_file_is_not_an_error(env):
    f, d = env
    r = d.source("t.c")
    assert r["missing"] is True and r["lines"][10] == 0x2000
    with pytest.raises(ValueError):
        d.source("nosuch.c")


def test_step_out_without_a_caller_says_so(env):
    f, d = env
    r = d.step_out()
    assert r["stop"] == "no-caller" and "no caller" in r["error"] and f.pc == 0x2000

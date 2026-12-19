import asyncio

from a8dev import mcp_server


def tools():
    return {t.name: t for t in asyncio.run(mcp_server.server.list_tools())}


def test_tools_registered_with_descriptions():
    t = tools()
    for name in ("list_projects", "build", "run_tests", "arcade_games", "emu_boot", "emu_status",
                 "emu_reset", "emu_regs", "emu_disasm", "emu_break", "emu_read_mem"):
        assert name in t, name
    assert all((x.description or "").strip() for x in t.values())
    assert len(t) > 30


def test_no_session_started_on_import():
    assert mcp_server._session is None


def test_debugger_tools_cover_every_debug_command():
    from a8dev import debug_commands

    class FakeSess:
        debugger = type("D", (), {"rw": None})()
        emu = None
    t = tools()
    names = list(t)
    assert len(names) == len(set(names))
    # session commands that keep their old tool (emu_continue, emu_step_over, emu_delete, emu_run)
    kept = {"continue", "run", "step_over", "delete"}
    for cmd in debug_commands.commands(FakeSess()):
        if cmd not in kept:
            assert f"emu_{cmd}" in t, f"no MCP tool for session command {cmd}"
    for n in ("emu_step_out", "emu_break_line", "emu_break_if", "emu_watch_ex", "emu_watch_expr",
              "emu_rewind_enable", "emu_rewind", "emu_rewind_status", "emu_debug_state", "emu_hw_inspect"):
        assert (t[n].description or "").strip()

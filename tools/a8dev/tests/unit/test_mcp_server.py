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

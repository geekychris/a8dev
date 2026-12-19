"""Drive the /debug page in a browser against projects/dbtest (real emulator).

    pip install -e 'tools/a8dev[ui]' && playwright install chromium
    pytest tools/a8dev/tests/ui

Skips without Playwright, the emulator, cc65 or a built dbtest. Screenshots go to $A8DEV_UI_SHOTS
(default: a temp dir). Every session the test starts is stopped again (by pid, never by name).
"""
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

pytest.importorskip("playwright.sync_api")
from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools" / "a8dev" / "src"))

from a8dev.emu import emulator_binary  # noqa: E402

SHOTS = Path(os.environ.get("A8DEV_UI_SHOTS") or (ROOT / "build" / "ui-shots"))


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def bench():
    if not emulator_binary().exists():
        pytest.skip("emulator not built (./a8 setup)")
    if not (ROOT / "projects" / "dbtest" / "build" / "dbtest.xex").exists():
        pytest.skip("projects/dbtest not built (./a8 build dbtest)")
    port = _free_port()
    env = {**os.environ, "PYTHONPATH": str(ROOT / "tools" / "a8dev" / "src")}
    proc = subprocess.Popen([sys.executable, "-m", "a8dev.cli", "devbench", "--port", str(port)], env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=ROOT)
    base = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            urllib.request.urlopen(base + "/api/health", timeout=1)
            break
        except OSError:
            time.sleep(0.2)
    else:
        proc.terminate()
        pytest.fail("devbench did not start")
    yield base
    proc.terminate()
    proc.wait(10)


@pytest.fixture()
def page(bench):
    SHOTS.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1500, "height": 1100})
        pg.errors = []
        pg.on("console", lambda m: pg.errors.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: pg.errors.append(str(e)))
        pg.goto(f"{bench}/debug?project=dbtest")
        pg.wait_for_selector("#project option", state="attached")
        yield pg
        # stop the session this test started
        try:
            pid = pg.evaluate("pid")
            if pid:
                urllib.request.urlopen(urllib.request.Request(f"{bench}/api/sessions/{pid}", method="DELETE"), timeout=20)
        except Exception:
            pass
        b.close()


def attach(pg):
    pg.select_option("#project", "dbtest")
    pg.click("#attach")
    pg.wait_for_selector("#src .line.code", timeout=60000)


def line_no(pg):
    return int(pg.get_attribute("body", "data-line") or 0)


def wait_busy_done(pg):
    pg.wait_for_function("() => !busy && !running")


def regs_pc(pg):
    return int(pg.get_attribute("body", "data-pc"))


def src_line(pg, text):
    """line number of the first source line containing text"""
    return pg.evaluate("""(t) => { for (const l of document.querySelectorAll('#src .line'))
        if (l.querySelector('.txt').textContent.includes(t)) return +l.dataset.line; return 0; }""", text)


def click_gutter(pg, n):
    pg.click(f'#src .gut[data-line="{n}"]')


def test_attach_break_step_watch_rewind(page):
    pg = page
    attach(pg)
    pg.wait_for_selector("#callstack table")
    n_fact = src_line(pg, "if (n < 2)")
    n_call = src_line(pg, "result = fact(5);")
    assert n_fact and n_call

    # gutter click adds a breakpoint row; Run stops there; the source shows the current line
    click_gutter(pg, n_fact)
    pg.wait_for_selector("#bps .bprow")
    assert "main.c" in pg.inner_text("#bps") and str(n_fact) in pg.inner_text("#bps")
    pg.click("#btn-run")
    pg.wait_for_selector(f'#src .line.cur[data-line="{n_fact}"]', timeout=60000)
    assert "_fact" in pg.inner_text("#callstack")
    depth1 = pg.locator("#callstack tr.frame").count()

    # recursion: run to the next hit (deeper call), the stack grows; step out returns to the caller
    pg.click("#btn-run")
    pg.wait_for_function(f"() => document.querySelectorAll('#callstack tr.frame').length > {depth1}", timeout=60000)
    deeper = pg.locator("#callstack tr.frame").count()
    pg.click("#btn-out")
    pg.wait_for_function("() => !busy")
    # we stop at the breakpoint again in a (deeper) recursion or after returning: the stack never grows past `deeper`
    assert pg.locator("#callstack tr.frame").count() <= deeper + 1

    # line step changes the line
    before = line_no(pg)
    pg.click("#btn-lineover")
    pg.wait_for_function(f"() => document.body.dataset.line !== '{before}'", timeout=30000)

    # step instr changes PC; reverse-step restores the registers exactly
    pc0 = regs_pc(pg)
    regs0 = pg.inner_text("#r-line")
    pg.click("#btn-into")
    pg.wait_for_function(f"() => document.body.dataset.pc !== '{pc0}'")
    pg.click("#btn-rev")
    pg.wait_for_function(f"() => document.body.dataset.pc === '{pc0}'", timeout=30000)
    assert pg.inner_text("#r-line") == regs0

    # run to cursor: click a source line then the button
    pg.click("#bp-clear")
    pg.wait_for_function("() => document.querySelectorAll('#bps .bprow').length === 0")
    pg.click(f'#src .line[data-line="{n_call + 1}"] .txt')
    pg.click("#btn-runto")
    pg.wait_for_function("() => !busy")

    # watch expression updates
    pg.fill("#watch-expr", "byte(counter) + 1")
    pg.click("#watch-add")
    pg.wait_for_selector("#watches .wexpr")
    v1 = pg.inner_text("#watches .val")
    pg.fill("#frames", "8")
    pg.click("#btn-frames")
    pg.wait_for_function(f"() => document.querySelector('#watches .val').textContent !== {v1!r}", timeout=30000)

    # write watchpoint on counter fires
    pg.fill("#wp-addr", "counter")
    pg.select_option("#wp-mode", "w")
    pg.click("#wp-add")
    pg.wait_for_selector("#bps .wprow")
    pg.click("#btn-run")
    pg.wait_for_function("() => document.getElementById('msg').textContent.startsWith('watch')", timeout=60000)
    assert "$" in pg.inner_text("#msg")
    pg.screenshot(path=str(SHOTS / "debugger-watch.png"))

    # conditional breakpoint
    pg.click("#bp-clear")
    pg.fill("#bp-addr", "fact")
    pg.fill("#bp-cond", "byte(counter) == byte(counter)")
    pg.click("#bp-add")
    pg.wait_for_selector("#bps .bprow")
    assert "byte(counter)" in pg.inner_text("#bps")
    pg.click("#btn-run")
    pg.wait_for_function("() => document.getElementById('msg').textContent.startsWith('breakpoint')", timeout=60000)

    # memory viewer: symbol bytes and poke
    pg.fill("#mem-addr", "table")
    pg.click("#mem-go")
    pg.wait_for_function("() => document.getElementById('mem-sym').textContent.includes('table')")
    pg.fill("#mem-poke", "AA BB")
    pg.click("#mem-write")
    pg.wait_for_function("() => document.getElementById('mem-dump').textContent.includes('AA BB')".replace("AA BB", "aa bb"))

    # inspectors decode the display list
    pg.wait_for_selector("#dl .dl-row")
    assert "text 40x8" in pg.inner_text("#dl")
    pg.click('[data-hw="pokey"]')
    pg.wait_for_selector("#inspect table")
    pg.screenshot(path=str(SHOTS / "debugger.png"))
    assert pg.errors == []

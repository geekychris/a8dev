"""DevBench: web UI + REST API + MCP over HTTP, on one port (default :3680).

    ./a8 devbench [--port 3680] [--open]     (--open opens the arcade page in a browser)

    /                                        web UI (screen, log, input, debugger, console)
    /api/health
    /api/commands                            every session command with help
    /api/projects                            projects and their build output
    /api/projects/{name}/build   POST        build (cc65 in Docker)
    /api/projects/{name}/test    POST        ./a8 test <name>
    /api/sessions                GET|POST    list | start {"project", "window", "machine"}
    /api/sessions/{pid}          DELETE      stop a session
    /api/sessions/{pid}/select   POST        make it the default for /api/cmd
    /api/cmd/{command}           GET|POST    run a session command (JSON body or ?k=v)
    /api/sessions/{pid}/cmd/{command}        ... on a specific session
    /api/screen.png                          current frame (?scale=2&border=0)
    /arcade                                  the arcade: every game with its picture, Play buttons
    /api/arcade                              every project: the games (arcade.json) with on_image / built /
                                             note / problem, the other projects (tests, demos) with why
    /api/arcade/picture/{game}.png           a game's picture (or another project's screenshot)
    /api/arcade/build            POST        ./a8 arcade --image-only (games, menu, ATR image)
    /api/arcade/play             POST        {"game", "window": true, "direct": false, "resume": false}: boot
                                             the ATR and choose the game from the menu; a game not on the disk
                                             (or "direct") runs on its own, built first if need be. resume: a
                                             headless session free-runs once the game is up
    /debug                                   the debugger page (?project=dbtest&attach=1)
    /api/debug/source?project=&file=         a source file named in the project's debug info (repo files only)
    /api/debug/attach            POST        {"project", "debug": false}: paused session + rewind
    /disasm                                  the disassembler page
    /api/walkthrough[/{project}], /api/walkthrough/{play,stop,status}   captioned input replays (docs/WALKTHROUGHS.md)
    /api/disasm/{range,xrefs,annotate,export,coverage}   see docs/DISASSEMBLER.md
    /mcp                                     the MCP server (streamable HTTP)
"""
from __future__ import annotations

import base64
import json
import os
import subprocess
import threading
from pathlib import Path

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Route

from . import disasm
from .control import ProtocolError, SessionClient, list_sessions
from .emu import repo_root
from .session import resolve_program

ROOT = repo_root()
WEB = Path(__file__).parent / "web"


class Bench:
    def __init__(self):
        self.lock = threading.Lock()
        self.clients: dict[int, SessionClient] = {}
        self.locks: dict[int, threading.Lock] = {}
        self.selected: int | None = None

    def pid_for(self, pid: int | None) -> int:
        ss = list_sessions()
        pids = [s["pid"] for s in ss]
        if pid is None:
            pid = self.selected if self.selected in pids else (pids[-1] if pids else None)
        if pid is None:
            raise LookupError("no running session: start one (POST /api/sessions) or ./a8 run <project>")
        if pid not in pids:
            raise LookupError(f"no session {pid}")
        return pid

    def client(self, pid: int) -> tuple[SessionClient, threading.Lock]:
        with self.lock:
            c = self.clients.get(pid)
            if c is None or not c.alive:
                info = next(s for s in list_sessions() if s["pid"] == pid)
                c = SessionClient(info["control_port"])
                c.info = info
                self.clients[pid] = c
                self.locks[pid] = threading.Lock()
            return c, self.locks[pid]

    def call(self, pid: int | None, cmd: str, args: dict):
        pid = self.pid_for(pid)
        c, lk = self.client(pid)
        with lk:
            try:
                return c.call(cmd, **args)
            except (OSError, ProtocolError) as ex:
                if isinstance(ex, OSError):
                    self.clients.pop(pid, None)
                raise


bench = Bench()


def ok(data, status: int = 200):
    return JSONResponse(data, status_code=status)


def err(msg: str, status: int):
    return JSONResponse({"error": msg}, status_code=status)


def _coerce(v: str):
    try:
        return json.loads(v)
    except json.JSONDecodeError:
        return v


async def args_of(request: Request) -> dict:
    args = {k: _coerce(v) for k, v in request.query_params.items()}
    if request.method == "POST":
        body = await request.body()
        if body.strip():
            data = json.loads(body)
            if not isinstance(data, dict):
                raise ValueError("body must be a JSON object")
            args.update(data)
    return args


async def call(pid, cmd: str, args: dict):
    try:
        return ok(await run_in_threadpool(bench.call, pid, cmd, args))
    except LookupError as ex:
        return err(str(ex), 404)
    except ProtocolError as ex:
        return err(str(ex), 400)
    except OSError as ex:
        return err(f"session connection failed: {ex}", 502)


async def index(request: Request):
    return FileResponse(WEB / "index.html")


async def health(request: Request):
    return ok({"ok": True, "sessions": len(list_sessions()), "root": str(ROOT)})


async def commands(request: Request):
    return await call(None, "help", {})


async def projects(request: Request):
    out = []
    for d in sorted((ROOT / "projects").iterdir()):
        mk = d / "Makefile"
        if mk.exists():
            built = sorted(str(p.relative_to(ROOT)) for ext in ("*.xex", "*.atr") for p in (d / "build").glob(ext))
            out.append({"name": d.name, "built": built, "test": (d / "test.py").exists()})
    return ok(out)


def _run(cmd, timeout=1800):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return {"ok": r.returncode == 0, "exit": r.returncode, "output": (r.stdout + r.stderr)[-20000:]}


def _valid_project(name) -> bool:
    """A project name is a plain directory name: letters, digits, '_' and '-' only. Never a path."""
    return isinstance(name, str) and bool(disasm.PROJECT_RE.match(name)) and "\0" not in name


def _project_dir(name) -> Path | None:
    """ROOT/projects/<name> when the name is valid and it has a Makefile, else None."""
    if not _valid_project(name):
        return None
    d = ROOT / "projects" / name
    return d if (d / "Makefile").exists() else None


async def build(request: Request):
    name = request.path_params["name"]
    d = _project_dir(name)
    if d is None:
        return err(f"no project {name}", 404)
    return ok(await run_in_threadpool(_run, [str(ROOT / "bin" / "a8-make"), "-C", str(d)]))


async def test(request: Request):
    name = request.path_params["name"]
    if _project_dir(name) is None:
        return err(f"no project {name}", 404)
    return ok(await run_in_threadpool(_run, [str(ROOT / "a8"), "test", name]))


async def sessions(request: Request):
    if request.method == "GET":
        ss = list_sessions()
        for s in ss:
            s["selected"] = s["pid"] == (bench.selected or (ss[-1]["pid"] if ss else None))
        return ok(ss)
    a = await args_of(request)
    try:
        prog = resolve_program(a.get("project")) if a.get("project") else None
    except FileNotFoundError as ex:
        return err(str(ex), 404)

    def spawn():
        c = SessionClient.spawn(prog, window=bool(a.get("window")), machine=a.get("machine"))
        with bench.lock:
            bench.clients[c.info["pid"]] = c
            bench.locks[c.info["pid"]] = threading.Lock()
            bench.selected = c.info["pid"]
        return c.info
    try:
        return ok(await run_in_threadpool(spawn))
    except ProtocolError as ex:
        return err(str(ex), 500)


async def session_one(request: Request):
    pid = request.path_params["pid"]
    res = await call(pid, "quit", {})
    with bench.lock:
        c = bench.clients.pop(pid, None)
    if c is not None and c.proc is not None:
        await run_in_threadpool(c.close, True)
    return res


async def select(request: Request):
    pid = request.path_params["pid"]
    try:
        bench.pid_for(pid)
    except LookupError as ex:
        return err(str(ex), 404)
    bench.selected = pid
    return ok({"selected": pid})


async def run_cmd(request: Request):
    try:
        a = await args_of(request)
    except (ValueError, json.JSONDecodeError) as ex:
        return err(str(ex), 400)
    return await call(request.path_params.get("pid"), request.path_params["command"], a)


async def screen_png(request: Request):
    # t= is the pages' cache-buster, not a screenshot argument
    a = {k: _coerce(v) for k, v in request.query_params.items() if k != "t"}
    try:
        res = await run_in_threadpool(bench.call, request.path_params.get("pid"), "screenshot", a)
    except LookupError as ex:
        return err(str(ex), 404)
    except (ProtocolError, OSError) as ex:
        return err(str(ex), 400)
    return Response(base64.b64decode(res["png_b64"]), media_type="image/png",
                    headers={"Cache-Control": "no-store"})


async def arcade_page(request: Request):
    return FileResponse(WEB / "arcade.html")


def _public(g: dict) -> dict:
    """A catalog entry without host paths (has_picture instead)."""
    out = {k: v for k, v in g.items() if k not in ("picture", "image_picture", "ready")}
    out["has_picture"] = bool(g.get("image_picture") or g.get("picture"))
    return out


async def arcade_list(request: Request):
    from . import arcade
    c = await run_in_threadpool(arcade.catalog)
    return ok({**c, "games": [_public(g) for g in c["games"]], "others": [_public(g) for g in c["others"]]})


def _find(c: dict, name: str) -> dict | None:
    n = (name or "").lower()
    for g in c["games"] + c["others"]:
        if n in (g["project"].lower(), g["title"].lower()):
            return g
    return None


async def arcade_picture(request: Request):
    from . import arcade
    g = _find(await run_in_threadpool(arcade.catalog), request.path_params["game"])
    if g is None:
        return err(f"no project {request.path_params['game']!r}", 404)
    if not g.get("picture"):
        return err(f"{g['project']} has no picture", 404)
    return FileResponse(g["picture"], media_type="image/png")


async def arcade_build(request: Request):
    return ok(await run_in_threadpool(_run, [str(ROOT / "a8"), "arcade", "--image-only"]))


def _spawn(program: str, window: bool, **kw) -> dict:
    c = SessionClient.spawn(program, window=window, **kw)
    with bench.lock:
        bench.clients[c.info["pid"]] = c
        bench.locks[c.info["pid"]] = threading.Lock()
        bench.selected = c.info["pid"]
    return c.info


async def arcade_play(request: Request):
    """Play a game: from the arcade disk's menu when it is on the disk, otherwise
    (or with "direct": true) its own program in a session, built first if need be.
    "window": false keeps it headless (the arcade page shows it live; "resume":
    true lets it free-run once it has started)."""
    from . import arcade
    a = await args_of(request)
    window = a.get("window", True) is not False
    c = await run_in_threadpool(arcade.catalog)
    g = _find(c, a["game"]) if a.get("game") else None
    if a.get("game") and g is None:
        return err(f"no game {a['game']!r}; one of {', '.join(x['project'] for x in c['games'])}", 404)
    if g is None or (g.get("on_image") and not a.get("direct")):
        image = arcade.OUT / "arcade.atr"
        if not image.exists():
            return err("the arcade isn't built: POST /api/arcade/build (or ./a8 arcade)", 404)
        try:
            info = await run_in_threadpool(_spawn, str(image), window)
        except ProtocolError as ex:
            return err(str(ex), 500)
        if g is None:
            return ok({"session": info, "via": "menu"})
        res = await call(info["pid"], "arcade_play", {"game": g["project"]})
        if res.status_code != 200:
            return res
        out = {"session": info, "via": "menu", **json.loads(res.body)}
    else:
        proj = ROOT / "projects" / g["project"]
        if not g.get("built"):
            r = await run_in_threadpool(_run, [str(ROOT / "bin" / "a8-make"), "-C", str(proj)])
            if not r["ok"]:
                return err(f"{g['project']} failed to build:\n{r['output'][-1500:]}", 500)
        try:
            prog = resolve_program(g["project"])
            info = await run_in_threadpool(_spawn, prog, window)
        except (FileNotFoundError, ProtocolError) as ex:
            return err(str(ex), 500)
        out = {"session": info, "via": "direct", "game": g["title"]}
        ready = g.get("ready")
        if ready and not window:
            res = await call(info["pid"], "run_until", {"text": ready, "max_frames": 3000})
            out["started"] = res.status_code == 200 and json.loads(res.body).get("found", False)
        else:
            out["started"] = True
    if a.get("resume") and not window:
        await call(out["session"]["pid"], "resume", {})
    return ok(out)


_STATIC = {"debug.js": "text/javascript", "debug.css": "text/css", "disasm.js": "text/javascript"}


async def static(request: Request):
    name = request.path_params["name"]
    if name not in _STATIC:
        return err(f"no static file {name!r}", 404)
    return FileResponse(WEB / name, media_type=_STATIC[name])


async def debug_page(request: Request):
    return FileResponse(WEB / "debug.html")


def _project_program(name: str) -> str | None:
    """The newest built program of a project, or None. The name must be a real project directory."""
    if _project_dir(name) is None:
        return None
    try:
        return resolve_program(name)
    except FileNotFoundError:
        return None


def debug_source(project: str, file: str) -> tuple[dict | None, str | None, int]:
    """(payload, error, status) for GET /api/debug/source. Only files named in the project's debug info
    that live inside the repository are ever read: no '..', no absolute paths, no other projects."""
    from .dbgfile import DbgError, DbgFile
    from .debugger import resolve_source
    if _project_dir(project) is None:
        return None, f"no project {project!r}", 404
    parts = file.replace("\\", "/").split("/")
    if not file or ".." in parts or file.startswith(("/", "~")) or "\0" in file:
        return None, "bad file name (no '..' or absolute paths)", 400
    prog = _project_program(project)
    dbgp = Path(prog).with_suffix(".dbg") if prog else None
    if not dbgp or not dbgp.exists():
        return None, f"{project} has no debug info (build it first)", 404
    try:
        dbg = DbgFile.load(dbgp)
    except (OSError, DbgError) as ex:
        return None, str(ex), 404
    name = dbg._match_file(file)
    if name is None:
        return None, f"{file!r} is not a source file of {project}", 404
    lines = {ln: min(a) for (f, ln), a in dbg._by_line.items() if f == name}
    p = resolve_source(dbg, prog, name)
    if p is None:
        return {"file": name, "text": None, "lines": lines, "missing": True}, None, 200
    return {"file": name, "text": p.read_text(errors="replace"), "lines": lines, "missing": False}, None, 200


async def debug_source_route(request: Request):
    res, e, status = debug_source(request.query_params.get("project", ""), request.query_params.get("file", ""))
    return err(e, status) if e else ok(res)


async def debug_attach(request: Request):
    """Boot a project paused in its own session with rewind on. {"project", "debug": false}: debug=true
    rebuilds it first with DEBUG=1 (-O0: one C line per source line)."""
    a = await args_of(request)
    name = a.get("project", "")
    pdir = _project_dir(name)
    if pdir is None:
        return err(f"no project {name!r}", 404)
    built = False
    if a.get("debug"):
        r = await run_in_threadpool(_run, [str(ROOT / "bin" / "a8-make"), "-C", str(pdir), "DEBUG=1"])
        if not r["ok"]:
            return err(f"debug build failed:\n{r['output'][-1500:]}", 500)
        built = True
    prog = _project_program(name)
    if prog is None:
        return err(f"nothing built for {name} (POST /api/projects/{name}/build)", 404)
    try:
        info = await run_in_threadpool(_spawn, prog, False)
    except ProtocolError as ex:
        return err(str(ex), 500)
    out = {"session": info, "built": built}
    try:
        out["rewind"] = (await call_json(info["pid"], "rewind_enable", {}))
    except Exception as ex:      # rewind needs a frame boundary: not fatal
        out["rewind_error"] = str(ex)
    return ok(out)


async def call_json(pid, cmd: str, args: dict):
    return await run_in_threadpool(bench.call, pid, cmd, args)


# ---------------------------------------------------------------- walkthroughs

_WT_RUNS: dict[int, dict] = {}          # pid -> {"project", "caption", "frame", "frames", "done", "error", "stop"}
_WT_LOCK = threading.Lock()


async def walkthrough_index(request: Request):
    from . import walkthrough as wt
    return ok(wt.catalog())


async def walkthrough_get(request: Request):
    from . import walkthrough as wt
    try:
        return ok(wt.summary(request.path_params["project"]))
    except wt.WalkthroughError as ex:
        return err(str(ex), 404)


def _wt_thread(pid: int, doc: dict, st: dict):
    from . import walkthrough as wt

    def call(cmd, **a):
        return bench.call(pid, cmd, a)

    def on_caption(f, text):
        st.update(caption=text, frame=f)
    try:
        call("pause")                           # frames now advance only as the script runs them
        wt.play(doc, wt.SessionDriver(call, pace=0.02), on_caption=on_caption, verify=False, stop=lambda: st["stop"])
    except Exception as ex:                     # the session went away, or the emulator failed
        st["error"] = str(ex)
    try:
        call("release")
        call("resume")                          # hand the game back to the player
    except Exception:
        pass
    st["done"] = True


async def walkthrough_play(request: Request):
    """POST {"project", "pid"}: play the project's walkthrough in that session (it is reloaded first); captions are
    polled with GET /api/walkthrough/status?pid=N. One run per session at a time."""
    from . import walkthrough as wt
    a = await args_of(request)
    try:
        pid = int(a["pid"])
        doc = wt.load(a["project"])
    except KeyError as ex:
        return err(f"missing argument {ex}", 400)
    except (ValueError, TypeError):
        return err("pid must be a number", 400)
    except wt.WalkthroughError as ex:
        return err(str(ex), 404)
    with _WT_LOCK:
        cur = _WT_RUNS.get(pid)
        if cur and not cur["done"]:
            return err("a walkthrough is already playing in that session", 409)
        st = {"project": a["project"], "caption": "", "frame": 0, "frames": doc["frames"], "done": False, "error": None,
              "stop": False}
        _WT_RUNS[pid] = st
    threading.Thread(target=_wt_thread, args=(pid, doc, st), daemon=True).start()
    return ok({"started": True, "frames": doc["frames"]})


async def walkthrough_status(request: Request):
    try:
        pid = int(request.query_params.get("pid", ""))
    except ValueError:
        return err("pid must be a number", 400)
    st = _WT_RUNS.get(pid)
    if st is None:
        return ok({"running": False, "done": True, "caption": "", "frame": 0})
    return ok({k: v for k, v in st.items() if k != "stop"} | {"running": not st["done"]})


async def walkthrough_stop(request: Request):
    a = await args_of(request)
    st = _WT_RUNS.get(int(a.get("pid", -1)))
    if st:
        st["stop"] = True
    return ok({"stopped": bool(st)})


async def disasm_page(request: Request):
    return FileResponse(WEB / "disasm.html")


def _disasm_sel(a: dict) -> dict:
    """The image selector out of request arguments; a `file` must be inside the repo (or its build dir)."""
    sel = {k: a[k] for k in ("project", "file", "entry", "load", "segment", "live") if a.get(k) not in (None, "")}
    if sel.get("file"):
        p = Path(str(sel["file"])).expanduser()
        p = (p if p.is_absolute() else ROOT / p).resolve()
        if ROOT.resolve() not in p.parents:
            raise ValueError("file must be inside the repository")
        sel["file"] = str(p)
    return sel


def _live_fn(pid):
    def live():
        d = bench.call(pid, "memdump", {"space": "ram"})
        try:
            cov = bench.call(pid, "coverage", {"action": "take"})
            d["coverage"] = {"pcs": cov["pcs"]}
        except Exception:        # coverage off: static only
            d["coverage"] = None
        return d
    return live


async def disasm_op(request: Request):
    op = request.path_params["op"]
    try:
        a = await args_of(request)
        sel = _disasm_sel(a)
        live = _live_fn(a.get("pid")) if sel.get("live") else None
        if op == "range":
            res = await run_in_threadpool(lambda: disasm.op_range(sel, a.get("start"), a.get("end"), a.get("limit", 256), live))
        elif op == "xrefs":
            res = await run_in_threadpool(lambda: disasm.op_xrefs(sel, a["addr"], live))
        elif op == "annotate":
            if request.method != "POST":
                return err("annotate needs POST", 405)
            res = await run_in_threadpool(lambda: disasm.op_annotate(
                sel, a["addr"], a.get("label"), a.get("comment"), a.get("inline"), a.get("type"), a.get("length", 1), live))
        elif op == "export":
            res = await run_in_threadpool(lambda: disasm.op_export(sel, a.get("start"), a.get("end"), bool(a.get("strings")), live))
        elif op == "coverage":
            res = await run_in_threadpool(bench.call, a.get("pid"), "coverage", {
                k: a[k] for k in ("action", "frames", "keep") if k in a})
        else:
            return err(f"no such operation {op!r}", 404)
    except LookupError as ex:
        return err(str(ex), 404)
    except (disasm.DisasmError, ValueError, KeyError) as ex:
        return err(str(ex) if not isinstance(ex, KeyError) else f"missing argument {ex}", 400)
    except ProtocolError as ex:
        return err(str(ex), 400)
    return ok(res)


ROUTES = [
    Route("/", index),
    Route("/disasm", disasm_page),
    Route("/api/walkthrough", walkthrough_index),
    Route("/api/walkthrough/status", walkthrough_status),
    Route("/api/walkthrough/play", walkthrough_play, methods=["POST"]),
    Route("/api/walkthrough/stop", walkthrough_stop, methods=["POST"]),
    Route("/api/walkthrough/{project}", walkthrough_get),
    Route("/api/disasm/{op}", disasm_op, methods=["GET", "POST"]),
    Route("/debug", debug_page),
    Route("/static/{name}", static),
    Route("/api/debug/source", debug_source_route),
    Route("/api/debug/attach", debug_attach, methods=["POST"]),
    Route("/arcade", arcade_page),
    Route("/api/arcade", arcade_list),
    Route("/api/arcade/picture/{game}.png", arcade_picture),
    Route("/api/arcade/build", arcade_build, methods=["POST"]),
    Route("/api/arcade/play", arcade_play, methods=["POST"]),
    Route("/api/health", health),
    Route("/api/commands", commands),
    Route("/api/projects", projects),
    Route("/api/projects/{name}/build", build, methods=["POST"]),
    Route("/api/projects/{name}/test", test, methods=["POST"]),
    Route("/api/sessions", sessions, methods=["GET", "POST"]),
    Route("/api/sessions/{pid:int}", session_one, methods=["DELETE"]),
    Route("/api/sessions/{pid:int}/select", select, methods=["POST"]),
    Route("/api/sessions/{pid:int}/screen.png", screen_png),
    Route("/api/sessions/{pid:int}/cmd/{command}", run_cmd, methods=["GET", "POST"]),
    Route("/api/screen.png", screen_png),
    Route("/api/cmd/{command}", run_cmd, methods=["GET", "POST"]),
]


_SAFE_METHODS = ("GET", "HEAD", "OPTIONS")
_LOOPBACK = ("localhost", "127.0.0.1", "[::1]")


def _same_origin(request: Request) -> bool:
    """True when there is no Origin header (curl, MCP clients, scripts) or it names this server."""
    origin = request.headers.get("origin")
    if origin is None:
        return True
    from urllib.parse import urlsplit
    try:
        netloc = urlsplit(origin).netloc
    except ValueError:
        return False
    host = request.headers.get("host", "")
    if netloc and netloc == host:
        return True
    oh, _, op = netloc.rpartition(":")
    hh, _, hp = host.rpartition(":")
    return bool(op) and op == hp and oh in _LOOPBACK and hh in _LOOPBACK


def guard_post(fn):
    """Refuse cross-origin state-changing requests (a web page POSTing to the local DevBench)."""
    async def wrapper(request: Request):
        if request.method not in _SAFE_METHODS and not _same_origin(request):
            return err("cross-origin request refused", 403)
        return await fn(request)
    wrapper.__name__ = getattr(fn, "__name__", "guarded")
    return wrapper


ROUTES = [
    Route(r.path, guard_post(r.endpoint), methods=sorted(r.methods or ["GET"]), name=r.name)
    if r.methods and (r.methods - {"GET", "HEAD", "OPTIONS"}) else r
    for r in ROUTES
]


def make_app():
    """Our REST routes on the MCP server's Starlette app (keeps its lifespan for /mcp)."""
    from .mcp_server import server as mcp
    app = mcp.streamable_http_app(streamable_http_path="/mcp")
    app.router.routes[0:0] = ROUTES
    return app


def main(port: int = 3680, host: str = "127.0.0.1", open_browser: bool = False):
    import uvicorn
    url = f"http://{host}:{port}/"
    print(f"Atari 8-bit DevBench on {url}  (REST /api, MCP /mcp)", flush=True)
    print(f"  the arcade (every game, Play buttons): {url}arcade", flush=True)
    if open_browser:     # --open lands on the arcade; its header links back to the DevBench
        page = f"{url}arcade"
        threading.Timer(1.0, lambda: os.system(f"open {page} >/dev/null 2>&1 || xdg-open {page} >/dev/null 2>&1")).start()
    uvicorn.run(make_app(), host=host, port=port, log_level="warning")

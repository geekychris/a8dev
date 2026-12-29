import os
import re
from pathlib import Path

import pytest
import httpx  # noqa: F401  (test extra: a missing httpx must fail, not skip)
from starlette.applications import Starlette
from starlette.testclient import TestClient

from a8dev import devbench


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(devbench, "list_sessions", lambda *a, **k: [])
    return TestClient(Starlette(routes=devbench.ROUTES))


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    j = r.json()
    assert j["ok"] is True and j["sessions"] == 0 and j["root"]


def test_pages(client):
    r = client.get("/")
    assert r.status_code == 200 and "html" in r.text.lower()
    assert client.get("/arcade").status_code == 200


def test_routes_are_unique_and_documented():
    paths = [r.path for r in devbench.ROUTES]
    assert len(paths) == len(set(paths))
    for p in ("/api/health", "/api/commands", "/api/cmd/{command}", "/api/arcade"):
        assert p in paths


def test_unknown_session_is_a_client_error(client):
    r = client.post("/api/sessions/999999/select")
    assert 400 <= r.status_code < 500
    assert "error" in r.json()


def test_debug_routes_present_and_pages_served(client):
    paths = [r.path for r in devbench.ROUTES]
    for p in ("/debug", "/api/debug/source", "/api/debug/attach", "/static/{name}"):
        assert p in paths
    r = client.get("/debug")
    assert r.status_code == 200 and "A8 Debugger" in r.text
    for n in ("debug.js", "debug.css"):
        assert client.get(f"/static/{n}").status_code == 200
    assert client.get("/static/devbench.py").status_code == 404


def test_debug_source_rejects_bad_paths(client):
    for f in ("../../etc/passwd", "/etc/passwd", "src/../../x.c", "~/x"):
        r = client.get("/api/debug/source", params={"project": "dbtest", "file": f})
        assert r.status_code == 400, f
    assert client.get("/api/debug/source", params={"project": "nosuch", "file": "src/main.c"}).status_code == 404
    assert client.get("/api/debug/source", params={"project": "../x", "file": "src/main.c"}).status_code == 404
    assert client.get("/api/debug/source", params={"project": "", "file": "a.c"}).status_code == 404


def test_debug_source_only_serves_files_named_in_the_dbg(client, tmp_path, monkeypatch):
    # a built dbtest is needed for the positive case; the negative case needs only the project
    prog = devbench._project_program("dbtest")
    if prog is None:
        if os.environ.get("REQUIRE_BUILT") == "1":
            pytest.fail("dbtest not built (REQUIRE_BUILT=1); run bin/a8-make -C projects/dbtest")
        pytest.skip("dbtest not built")
    r = client.get("/api/debug/source", params={"project": "dbtest", "file": "src/main.c"})
    assert r.status_code == 200 and "fact" in r.json()["text"]
    assert client.get("/api/debug/source", params={"project": "dbtest", "file": "Makefile"}).status_code == 404
    assert client.get("/api/debug/source", params={"project": "dbtest", "file": "README.md"}).status_code == 404


def test_disasm_routes(client):
    c = client
    assert c.get("/disasm").status_code == 200
    assert c.get("/api/disasm/range").status_code == 400                       # no image chosen
    assert c.get("/api/disasm/range?file=/etc/passwd").status_code == 400      # outside the repo
    assert c.get("/api/disasm/range?project=../x").status_code == 400
    assert c.get("/api/disasm/nope?project=dbtest").status_code in (400, 404)
    assert c.get("/static/disasm.js").status_code == 200


def test_walkthrough_routes(client):
    r = client.get("/api/walkthrough")
    assert r.status_code == 200 and any(g["project"] == "rock_blaster" for g in r.json())
    assert client.get("/api/walkthrough/no_such_game").status_code == 404
    assert client.get("/api/walkthrough/status?pid=abc").status_code == 400
    assert client.get("/api/walkthrough/status?pid=1").json()["done"] is True
    assert client.post("/api/walkthrough/play", json={"project": "rock_blaster"}).status_code == 400
    assert client.post("/api/walkthrough/play", json={"project": "nope", "pid": 1}).status_code == 404


# ---- project-name validation and the Origin guard -------------------------------------------------

@pytest.fixture
def calls(monkeypatch):
    rec = []

    def fake(*a, **k):
        rec.append(a)
        return {"ok": True, "exit": 0, "output": ""}
    monkeypatch.setattr(devbench, "_run", fake)
    monkeypatch.setattr(devbench, "_spawn", lambda *a, **k: rec.append(a) or {})
    return rec


def test_debug_attach_rejects_absolute_project(client, calls, tmp_path):
    (tmp_path / "Makefile").write_text("all:\n")
    for dbg in (False, True):
        r = client.post("/api/debug/attach", json={"project": str(tmp_path), "debug": dbg})
        assert r.status_code == 404
    assert calls == []


@pytest.mark.parametrize("name", ["../x", "..", ".hidden", "a/b", "a\\b", "", "x\u0000y", 123, ["a"], None])
@pytest.mark.parametrize("dbg", [False, True])
def test_debug_attach_rejects_traversal_and_odd_names(client, calls, name, dbg):
    r = client.post("/api/debug/attach", json={"project": name, "debug": dbg})
    assert r.status_code == 404
    assert calls == []


def test_debug_attach_text_plain_body(client, calls, tmp_path):
    (tmp_path / "Makefile").write_text("all:\n")
    body = '{"project": "%s", "debug": true}' % tmp_path
    r = client.post("/api/debug/attach", content=body, headers={"content-type": "text/plain"})
    assert r.status_code == 404
    assert calls == []


def test_debug_source_rejects_bad_project(client, calls, tmp_path):
    (tmp_path / "Makefile").write_text("all:\n")
    for proj in (str(tmp_path), "../x", ".x"):
        r = client.get("/api/debug/source", params={"project": proj, "file": "a.c"})
        assert r.status_code == 404


def test_build_and_test_routes_reject_dot_names(client, calls):
    for op in ("build", "test"):
        assert client.post(f"/api/projects/.x/{op}").status_code == 404
        assert client.post(f"/api/projects/..x/{op}").status_code == 404
    assert calls == []


def test_valid_project_still_attaches_path(client, calls, monkeypatch):
    name = next(d.name for d in sorted((devbench.ROOT / "projects").iterdir())
                if (d / "Makefile").exists() and devbench._valid_project(d.name))
    monkeypatch.setattr(devbench, "_project_program", lambda n: "/nonexistent/prog.xex")
    r = client.post("/api/debug/attach", json={"project": name, "debug": True})
    assert r.status_code != 404 or "nothing built" in r.text
    assert calls and calls[0][0][:3] == [str(devbench.ROOT / "bin" / "a8-make"), "-C",
                                         str(devbench.ROOT / "projects" / name)]


def test_cross_origin_post_refused(client, calls):
    evil = {"origin": "http://evil.example"}
    assert client.post("/api/debug/attach", json={"project": "x"}, headers=evil).status_code == 403
    assert client.post("/api/sessions", json={}, headers=evil).status_code == 403
    assert calls == []
    same = {"origin": "http://testserver"}
    assert client.post("/api/debug/attach", json={"project": "nope"}, headers=same).status_code == 404
    assert client.post("/api/debug/attach", json={"project": "nope"}).status_code == 404
    assert client.get("/api/health", headers=evil).status_code == 200


def test_loopback_alias_same_port_is_same_origin(client):
    h = {"host": "127.0.0.1:3680", "origin": "http://localhost:3680"}
    assert client.post("/api/debug/attach", json={"project": "nope"}, headers=h).status_code == 404
    h = {"host": "127.0.0.1:3680", "origin": "http://localhost:9999"}
    assert client.post("/api/debug/attach", json={"project": "nope"}, headers=h).status_code == 403


def test_httpx_available_in_test_extra():
    root = Path(devbench.__file__).resolve().parents[2]
    text = (root / "pyproject.toml").read_text()
    m = re.search(r"^test\s*=\s*\[(.*?)\]", text, re.M | re.S)
    assert m and "httpx" in m.group(1) and "pytest" in m.group(1)
    ci = (root.parents[1] / "scripts" / "ci-setup.sh").read_text()
    assert "[test]" in ci

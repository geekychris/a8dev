import pytest

pytest.importorskip("httpx")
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

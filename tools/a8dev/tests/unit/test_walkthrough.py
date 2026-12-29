import pytest

from a8dev import walkthrough as wt


def doc():
    return {"version": 1, "game": "g", "frames": 100, "events": [{"f": 5, "keys": ["FIRE"]}],
            "captions": [{"f": 10, "text": "hi", "hash": "abcdef0123"}], "end": {"hash": "abcdef0123"}}


def test_valid():
    assert wt.validate(doc(), "g") == []


@pytest.mark.parametrize("mut", [
    lambda d: d.update(version=2), lambda d: d.update(frames=0), lambda d: d.update(frames=10**7),
    lambda d: d.update(game="x"), lambda d: d["events"].append({"f": 1, "keys": []}),
    lambda d: d["events"].append({"f": 500, "keys": []}), lambda d: d["events"][0].update(keys="FIRE"),
    lambda d: d.update(captions=[]), lambda d: d["captions"][0].update(text=""),
    lambda d: d["captions"][0].update(text="x" * 200), lambda d: d["captions"][0].pop("hash"),
    lambda d: d.pop("end")])
def test_invalid(mut):
    d = doc()
    mut(d)
    assert wt.validate(d, "g")


class Fake:
    """A driver whose 'screen hash' is a function of the keys held at each frame."""
    def __init__(self):
        self.f, self.held, self.acc = 0, [], 0

    def reload(self):
        self.f, self.held, self.acc = 0, [], 0

    def frame(self):
        return self.f

    def run(self, n):
        for _ in range(n):
            self.f += 1
            self.acc = (self.acc * 31 + len(self.held) + self.f) % 65521

    def keys(self, k):
        self.held = list(k)

    def hash(self):
        return f"{self.acc:08x}"


def test_play_reports_captions_and_checks_hashes():
    d = doc()
    seen = []
    r = wt.play(d, Fake(), on_caption=lambda f, t: seen.append((f, t)))
    assert seen == [(10, "hi")] and [c["f"] for c in r["checks"]] == [10, 100]
    assert not r["ok"]                                   # the placeholder hashes do not match: mismatches are caught
    # with the hashes this driver really produces, the same script passes, and a different script does not
    d["captions"][0]["hash"] = r["checks"][0]["got"]
    d["end"]["hash"] = r["checks"][1]["got"]
    assert wt.play(d, Fake())["ok"]
    d["events"][0]["keys"] = ["FIRE", "UP"]
    assert not wt.play(d, Fake())["ok"]


def test_stop_and_catalog_names():
    with pytest.raises(wt.WalkthroughError):
        wt.project_dir("../x")
    r = wt.play(doc(), Fake(), stop=lambda: True)
    assert r["stopped"]


# ------------------------------------------------------------------ expect lines

def with_expect(*items):
    d = doc()
    d["expect"] = [{"f": f, "line": line} for f, line in items]
    return d


def test_valid_expect():
    assert wt.validate(with_expect((0, "a"), (10, "b" * 160), (100, "a")), "g") == []


@pytest.mark.parametrize("expect", [
    "a", {"f": 1, "line": "a"}, None, ["a"], [None],
    [{"line": "a"}], [{"f": -1, "line": "a"}], [{"f": 101, "line": "a"}],
    [{"f": 20, "line": "a"}, {"f": 10, "line": "b"}],
    [{"f": 1}], [{"f": 1, "line": ""}], [{"f": 1, "line": "x" * 161}],
    [{"f": 1, "line": "a\nb"}], [{"f": 1, "line": "a\r"}], [{"f": 1, "line": 3}]])
def test_invalid_expect(expect):
    d = doc()
    d["expect"] = expect
    assert wt.validate(d, "g")


class LogFake(Fake):
    """Fake whose guest log grows at given frames."""
    def __init__(self, writes):
        super().__init__()
        self.writes = writes            # [(frame, text)]

    def log(self):
        return "".join(t for f, t in self.writes if f <= self.f)


def run_expect(writes, *items):
    d = with_expect(*items)
    probe = wt.play(doc(), Fake())
    d["captions"][0]["hash"], d["end"]["hash"] = [c["got"] for c in probe["checks"]]
    return wt.play(d, LogFake(writes))


def test_play_checks_expect_lines():
    r = run_expect([(3, "score=10\n")], (10, "score=10"))
    assert r["ok"] and r["expects"] == [{"f": 10, "line": "score=10", "ok": True}]
    assert [c["f"] for c in r["checks"]] == [10, 100]          # checks stay screen hashes only
    for writes, items in [
            ([], [(10, "a")]),                                  # never logged
            ([(11, "a\n")], [(10, "a")]),                       # logged after its frame
            ([(1, "score=100\n")], [(10, "score=10")]),         # prefix of a line
            ([(1, "a")], [(10, "a")]),                          # half-written line
            ([(1, "b\na\n")], [(10, "a"), (10, "b")]),          # wrong order
            ([(1, "a\n")], [(10, "a"), (20, "a")])]:            # repeated expect needs two lines
        r = run_expect(writes, *items)
        assert not r["ok"] and not r["expects"][-1]["ok"], (writes, items)
        assert all(c["ok"] for c in r["checks"])
    assert run_expect([(1, "a\n"), (15, "a\n")], (10, "a"), (20, "a"))["ok"]


def test_play_no_verify_never_reads_log():
    r = wt.play(with_expect((10, "a")), Fake(), verify=False)   # Fake has no log()
    assert r["ok"] and r["expects"] == []


class FakeEmu:
    machine = "130xe"

    def __init__(self):
        self.since, self.midframe, self.text, self.runs = 0, False, "old\n", []

    def position(self):
        return {"since_load": self.since, "midframe": self.midframe}

    def log_cursor(self):
        return len(self.text)

    def log_text(self, since=None):
        return self.text[since or 0:]

    def run(self, n):
        self.runs.append(n)
        self.since += n
        self.midframe = False

    def release(self):
        pass

    def frame_hash(self):
        return "abcdef0123"


def test_recorder_expect():
    emu = FakeEmu()
    rec = wt.Recorder(emu, "g")
    with pytest.raises(wt.WalkthroughError):
        rec.expect("old")                                       # logged before the recording started
    emu.text += "one\ntwo"
    emu.since = 7
    rec.expect("one")
    with pytest.raises(wt.WalkthroughError, match="g.*two"):
        rec.expect("two")                                       # half written
    with pytest.raises(wt.WalkthroughError):
        rec.expect("one")                                       # already matched
    emu.text += "\n"
    emu.midframe = True
    rec.expect("two")
    assert emu.runs == []
    rec.say("x", 0)
    assert rec.finish()["expect"] == [{"f": 7, "line": "one"}, {"f": 8, "line": "two"}]


def test_recorder_without_expect_omits_key():
    rec = wt.Recorder(FakeEmu(), "g")
    assert "expect" not in rec.finish()


def test_session_driver_log():
    calls = []

    def call(cmd, **args):
        calls.append((cmd, args))
        return {"log_cursor": {"cursor": 42}, "log": {"text": "hi\n", "cursor": 45}}.get(cmd, {})

    drv = wt.SessionDriver(call)
    drv.reload()
    assert drv.log() == "hi\n"
    assert [c[0] for c in calls] == ["reload", "log_cursor", "log"] and calls[-1][1] == {"since": 42}


def test_lint_requires_screenshot(tmp_path):
    d = tmp_path / "projects" / "g"
    d.mkdir(parents=True)
    (d / "Makefile").write_text("")
    guide = "".join(f"## {s}\n\ntext\n\n" for s in wt.REQUIRED_SECTIONS)
    (d / "WALKTHROUGH.md").write_text(guide)
    assert any("image" in b for b in wt.lint_markdown("g", tmp_path))
    (d / "shot.png").write_bytes(b"png")
    (d / "WALKTHROUGH.md").write_text(guide + "![a](shot.png)\n")
    assert wt.lint_markdown("g", tmp_path) == []


def test_every_arcade_game_has_expect_lines():
    games = wt.catalog()
    assert games
    for g in games:
        name = g["project"]
        assert wt.lint_markdown(name) == [], name
        d = wt.load(name)
        assert d.get("expect"), name
        if d["events"]:
            assert any(x["f"] > d["events"][0]["f"] for x in d["expect"]), name


def test_uncovered_projects_are_listed():
    text = (wt.ROOT / "WALKTHROUGH.md").read_text()
    for d in (wt.ROOT / "projects").iterdir():
        if (d / "Makefile").exists() and not (d / "arcade.json").exists():
            assert f"projects/{d.name}" in text, d.name

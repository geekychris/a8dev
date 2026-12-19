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

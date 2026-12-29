"""Game walkthroughs: a captioned, replayable input script per game.

projects/<p>/walkthrough.inputs   JSON, version 1 (see docs/WALKTHROUGHS.md)
projects/<p>/WALKTHROUGH.md       the written guide
projects/<p>/walkthrough_record.py   (optional) defines record(rec) that plays the game with a Recorder

The script is a list of key changes and captions at frame numbers counted from a fresh load, plus a hash of
the screen at every caption and at the end. Replaying it twice must give the same hashes. An optional `expect`
list, [{"f": frame, "line": "exact guest log line"}], names lines the game must have logged by that frame.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .emu import Emulator, repo_root

ROOT = repo_root()

VERSION = 1
MAX_FRAMES = 60000
MAX_LINE = 160
NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")
REQUIRED_SECTIONS = ("Goal", "Controls", "Walkthrough", "Tips")


class WalkthroughError(Exception):
    pass


def project_dir(name: str, root: Path | None = None) -> Path:
    if not NAME_RE.match(name or ""):
        raise WalkthroughError(f"bad project name {name!r}")
    d = (root or ROOT) / "projects" / name
    if not (d / "Makefile").exists():
        raise WalkthroughError(f"no project {name!r}")
    return d


def inputs_path(name: str, root: Path | None = None) -> Path:
    return project_dir(name, root) / "walkthrough.inputs"


def validate(doc, game: str | None = None) -> list[str]:
    """Problems with a parsed walkthrough.inputs (empty = fine)."""
    bad: list[str] = []
    if not isinstance(doc, dict):
        return ["not a JSON object"]
    if doc.get("version") != VERSION:
        bad.append(f"version must be {VERSION}")
    if game and doc.get("game") != game:
        bad.append(f"game must be {game!r}")
    frames = doc.get("frames")
    if not isinstance(frames, int) or not 0 < frames <= MAX_FRAMES:
        bad.append(f"frames must be an integer in 1..{MAX_FRAMES}")
        frames = MAX_FRAMES
    last = -1
    for i, ev in enumerate(doc.get("events", [])):
        f = ev.get("f") if isinstance(ev, dict) else None
        if not isinstance(f, int) or f < last or f > frames:
            bad.append(f"event {i}: f must be an ascending integer <= frames")
            continue
        last = f
        if not isinstance(ev.get("keys"), list) or not all(isinstance(k, str) for k in ev["keys"]):
            bad.append(f"event {i}: keys must be a list of key names")
    last = -1
    caps = doc.get("captions", [])
    if not caps:
        bad.append("at least one caption is required")
    for i, c in enumerate(caps):
        f = c.get("f") if isinstance(c, dict) else None
        if not isinstance(f, int) or f < last or f > frames:
            bad.append(f"caption {i}: f must be an ascending integer <= frames")
            continue
        last = f
        t = c.get("text")
        if not isinstance(t, str) or not t.strip() or len(t) > 160:
            bad.append(f"caption {i}: text must be 1..160 characters")
        if not isinstance(c.get("hash"), str) or not re.fullmatch(r"[0-9a-f]{8,64}", c["hash"]):
            bad.append(f"caption {i}: hash missing")
    end = doc.get("end")
    if not isinstance(end, dict) or not isinstance(end.get("hash"), str):
        bad.append("end.hash missing")
    if "expect" in doc:
        bad.extend(_validate_expect(doc["expect"], frames))
    return bad


def _validate_expect(items, frames: int) -> list[str]:
    if not isinstance(items, list):
        return ["expect must be a list"]
    bad: list[str] = []
    last = 0
    for i, x in enumerate(items):
        f = x.get("f") if isinstance(x, dict) else None
        if not isinstance(f, int) or f < last or f > frames:
            bad.append(f"expect {i}: f must be an ascending integer in 0..frames")
            continue
        last = f
        line = x.get("line")
        if not isinstance(line, str) or not 0 < len(line) <= MAX_LINE or "\n" in line or "\r" in line:
            bad.append(f"expect {i}: line must be 1..{MAX_LINE} characters on one line")
    return bad


def _find_line(log: str, line: str, start: int) -> int | None:
    """Index after the first complete (newline-terminated) line equal to `line`, from line number `start`."""
    complete = log.split("\n")[:-1]           # what follows the last newline is still being written
    for i in range(start, len(complete)):
        if complete[i] == line:
            return i + 1
    return None


def load(name: str, root: Path | None = None) -> dict:
    p = inputs_path(name, root)
    if not p.exists():
        raise WalkthroughError(f"{name} has no walkthrough.inputs")
    try:
        doc = json.loads(p.read_text())
    except ValueError as ex:
        raise WalkthroughError(f"{p.name}: {ex}") from None
    bad = validate(doc, name)
    if bad:
        raise WalkthroughError(f"{p.name}: " + "; ".join(bad))
    return doc


def lint_markdown(name: str, root: Path | None = None) -> list[str]:
    p = project_dir(name, root) / "WALKTHROUGH.md"
    if not p.exists():
        return ["WALKTHROUGH.md missing"]
    text = p.read_text()
    heads = {m.group(1).strip().lower() for m in re.finditer(r"^#{1,3}\s+(.+)$", text, re.M)}
    bad = [f"section {s!r} missing" for s in REQUIRED_SECTIONS if not any(h.startswith(s.lower()) for h in heads)]
    local = [m.group(1) for m in re.finditer(r"!\[[^\]]*\]\(([^)]+)\)", text) if not m.group(1).startswith("http")]
    if not local:
        bad.append("no screenshot (local image)")
    for img in local:
        if not (p.parent / img).exists():
            bad.append(f"image {img} missing")
    return bad


# ------------------------------------------------------------------ driving an emulator (direct or via a session)

class DirectDriver:
    def __init__(self, emu: Emulator):
        self.emu = emu

    def reload(self):
        self.emu.reload()
        self._since = self.emu.log_cursor()

    def log(self) -> str:
        """Guest log since reload()."""
        return self.emu.log_text(since=self._since)

    def frame(self) -> int:
        return self.emu.position()["since_load"]

    def run(self, n: int):
        if n > 0:
            self.emu.run(n)

    def keys(self, keys: list[str]):
        self.emu.release()
        if keys:
            self.emu.hold("+".join(keys) if len(keys) > 1 and all(k in ("UP", "DOWN", "LEFT", "RIGHT", "FIRE") for k in keys)
                          else keys)

    def hash(self) -> str:
        return self.emu.frame_hash()


class SessionDriver:
    """The same, through Session.call-style `call(cmd, **args)` (the DevBench player)."""

    def __init__(self, call, pace: float = 0.0):
        self.call = call
        self.pace = pace            # seconds of wall time per frame (0.02 = real time on PAL)

    def reload(self):
        self.call("reload")
        self._since = self.call("log_cursor")["cursor"]

    def log(self) -> str:
        """Guest log since reload()."""
        return self.call("log", since=self._since)["text"]

    def frame(self) -> int:
        return int(self.call("position")["since_load"])

    def run(self, n: int):
        import time
        while n > 0:
            k = min(n, 5) if self.pace else n
            self.call("run", frames=k)
            n -= k
            if self.pace:
                time.sleep(self.pace * k)

    def keys(self, keys: list[str]):
        self.call("release")
        if keys:
            self.call("hold", keys=keys)

    def hash(self) -> str:
        return self.call("frame_hash")["hash"]


def play(doc: dict, drv, on_caption=None, verify=True, stop=lambda: False) -> dict:
    """Run the script from a fresh load. Returns {ok, checks:[{f,expected,got,ok}], expects:[{f,line,ok}], frames}.
    With verify, `expect` lines are checked too, each after the previous one (the driver then needs log())."""
    drv.reload()
    start = drv.frame()
    timeline = [(e["f"], 0, e) for e in doc["events"]] + [(c["f"], 1, c) for c in doc["captions"]]
    if verify:
        timeline += [(x["f"], 2, x) for x in doc.get("expect", [])]
    timeline.sort(key=lambda t: (t[0], t[1]))
    checks: list[dict] = []
    expects: list[dict] = []
    matched = 0                                 # log lines used up by earlier expects
    for f, kind, item in timeline:
        if stop():
            return {"ok": False, "stopped": True, "checks": checks, "expects": expects}
        drv.run(f - (drv.frame() - start))
        if kind == 0:
            drv.keys(item["keys"])
        elif kind == 2:
            end = _find_line(drv.log(), item["line"], matched)
            matched = matched if end is None else end
            expects.append({"f": f, "line": item["line"], "ok": end is not None})
        else:
            if on_caption:
                on_caption(f, item["text"])
            if verify:
                got = drv.hash()
                checks.append({"f": f, "expected": item["hash"], "got": got, "ok": got == item["hash"]})
    drv.run(doc["frames"] - (drv.frame() - start))
    if verify:
        got = drv.hash()
        checks.append({"f": doc["frames"], "expected": doc["end"]["hash"], "got": got, "ok": got == doc["end"]["hash"]})
    return {"ok": all(c["ok"] for c in checks + expects), "checks": checks, "expects": expects, "frames": doc["frames"]}


def replay(name: str, runs: int = 2, root: Path | None = None) -> dict:
    """Replay the project's walkthrough `runs` times in fresh emulators (the test's body)."""
    from .session import resolve_program
    doc = load(name, root)
    prog = resolve_program(name)
    out = []
    for _ in range(runs):
        with Emulator(machine=doc.get("machine") or "130xe") as e:
            e.load(prog)
            out.append(play(doc, DirectDriver(e)))
    return {"ok": all(r["ok"] for r in out), "runs": out}


# ------------------------------------------------------------------ recording

class Recorder:
    """Plays a game and writes the script. record(rec) in walkthrough_record.py uses:
        rec.until("log line", max_frames)   run until the game logs it
        rec.run(n)                          run n frames
        rec.keys("UP", "FIRE")              hold exactly these (none = release all)
        rec.tap("START", hold=3)            hold, run, release
        rec.say("caption", frames=90)       caption now, then run `frames` (default 60)
        rec.expect("log line")              the replay must have logged exactly this line by now; runs no frames.
                                            Call it after the run()/say() that logs it, not straight after
                                            until() (the line may be half written). Lines match in order.
        rec.emu                             the Emulator, to read game state for a bot"""

    def __init__(self, emu: Emulator, game: str):
        self.emu, self.game = emu, game
        self.events: list[dict] = []
        self.captions: list[dict] = []
        self._held: list[str] = []
        self.expects: list[dict] = []
        self.t0 = emu.position()["since_load"]
        self._log_since = emu.log_cursor()
        self._matched = 0

    @property
    def frame(self) -> int:
        return self.emu.position()["since_load"] - self.t0

    def proxy(self):
        """The emulator as a bot sees it, with press/hold/release recorded into the script."""
        return _Proxy(self)

    def run(self, n: int):
        if n > 0:
            self.emu.run(n)

    def until(self, text: str, max_frames: int = 3000):
        if not self.emu.run_until(text, max_frames):
            raise WalkthroughError(f"{self.game}: never logged {text!r} within {max_frames} frames")

    def keys(self, *names: str):
        names = tuple(names)
        if list(names) == self._held:
            return
        pos = self.emu.position()
        DirectDriver(self.emu).keys(list(names))
        self._held = list(names)
        # input is sampled when a frame starts: a change made mid-frame is first seen by the next frame
        self.events.append({"f": self._next_frame(pos), "keys": list(names)})

    def _next_frame(self, pos: dict) -> int:
        return pos["since_load"] - self.t0 + (1 if pos["midframe"] else 0)

    def expect(self, line: str):
        end = _find_line(self.emu.log_text(since=self._log_since), line, self._matched)
        if end is None:
            raise WalkthroughError(f"{self.game}: has not logged the line {line!r}")
        self._matched = end
        self.expects.append({"f": self._next_frame(self.emu.position()), "line": line})

    def _boundary(self):
        if self.emu.position()["midframe"]:
            self.emu.run(1)               # finish the frame: hashes and replays compare at frame boundaries

    def tap(self, key: str, hold: int = 3, after: int = 3):
        self.keys(key)
        self.run(hold)
        self.keys()
        self.run(after)

    def say(self, text: str, frames: int = 60):
        self._boundary()
        self.captions.append({"f": self.frame, "text": text, "hash": self.emu.frame_hash()})
        self.run(frames)

    def finish(self) -> dict:
        self.keys()
        self._boundary()
        doc = {"version": VERSION, "game": self.game, "machine": self.emu.machine, "frames": self.frame,
               "events": self.events, "captions": self.captions, "end": {"hash": self.emu.frame_hash()}}
        if self.expects:
            doc["expect"] = self.expects
        return doc


class _Proxy:
    def __init__(self, rec):
        self._r = rec

    def __getattr__(self, name):
        return getattr(self._r.emu, name)

    def run(self, frames=1):
        return self._r.emu.run(frames)

    def hold(self, keys):
        cur = list(self._r._held)
        for k in ([keys] if isinstance(keys, str) else keys):
            for part in k.split("+"):
                if part not in cur:
                    cur.append(part)
        self._r.keys(*cur)

    def release(self, keys=None):
        if keys is None:
            self._r.keys()
        else:
            drop = {p for k in ([keys] if isinstance(keys, str) else keys) for p in k.split("+")}
            self._r.keys(*[k for k in self._r._held if k not in drop])

    def press(self, keys, hold_frames=3, release_frames=3):
        saved = list(self._r._held)
        self.hold(keys)
        self._r.emu.run(hold_frames)
        self._r.keys(*saved)
        self._r.emu.run(release_frames)


def record(name: str, root: Path | None = None) -> dict:
    """Run projects/<p>/walkthrough_record.py's record(rec), write walkthrough.inputs, verify it replays twice."""
    from .session import resolve_program
    d = project_dir(name, root)
    script = d / "walkthrough_record.py"
    if not script.exists():
        raise WalkthroughError(f"{name} has no walkthrough_record.py")
    ns: dict = {"__file__": str(script), "__name__": "walkthrough_record"}
    exec(compile(script.read_text(), str(script), "exec"), ns)
    if "record" not in ns:
        raise WalkthroughError("walkthrough_record.py must define record(rec)")
    with Emulator(machine="130xe") as e:
        e.load(resolve_program(name))
        rec = Recorder(e, name)
        ns["record"](rec)
        doc = rec.finish()
    bad = validate(doc, name)
    if bad:
        raise WalkthroughError("; ".join(bad))
    (d / "walkthrough.inputs").write_text(json.dumps(doc, indent=1) + "\n")
    res = replay(name, 2, root)
    if not res["ok"]:
        raise WalkthroughError("the recorded walkthrough does not replay identically")
    return {"frames": doc["frames"], "captions": len(doc["captions"]), "events": len(doc["events"])}


def catalog(root: Path | None = None) -> list[dict]:
    """The arcade games and whether each has a walkthrough."""
    out = []
    for d in sorted(((root or ROOT) / "projects").iterdir()):
        if (d / "arcade.json").exists():
            out.append({"project": d.name, "inputs": (d / "walkthrough.inputs").exists(),
                        "guide": (d / "WALKTHROUGH.md").exists()})
    return out


def summary(name: str, root: Path | None = None) -> dict:
    doc = load(name, root)
    d = project_dir(name, root)
    md = d / "WALKTHROUGH.md"
    return {"project": name, "frames": doc["frames"], "captions": [{"f": c["f"], "text": c["text"]} for c in doc["captions"]],
            "guide": md.read_text() if md.exists() else None}

# Game walkthroughs

Every game can ship a written guide, a captioned input script that replays the same game every time, and a
test that proves it still does.

| file (in `projects/<game>/`) | what |
|---|---|
| `WALKTHROUGH.md` | Goal, Controls, Walkthrough, Tips and at least one screenshot (checked by the test; images must exist) |
| `walkthrough.inputs` | JSON v1: `game`, `machine`, `frames`, `events` (`f`, `keys`), `captions` (`f`, `text` ≤160, `hash`), `end.hash`, optional `expect` (`f`, `line` ≤160) |
| `walkthrough_record.py` | `record(rec)` plays the game once to write the script |

Frames count from a fresh load; a key change at frame `f` is seen by frame `f`; hashes are the emulator's screen
hash at a frame boundary. Replaying from a fresh emulator must give every hash again, twice.

`expect` lists guest log (`a8_log`) lines the game must have written by frame `f`. A line matches only if it is
complete (newline-terminated) and exactly equal, and each entry must match a later line than the one before it.
The hashes say the screen is unchanged; the lines say what happened, so re-recording a broken game does not
silently accept it (`rec.expect` fails). The DevBench player ignores them.

## Commands
```sh
./a8 walkthrough --list                  # every arcade game: inputs / guide yes or no
./a8 walkthrough rock_blaster            # lint the guide, replay twice, compare hashes
./a8 walkthrough rock_blaster --record   # run walkthrough_record.py, write walkthrough.inputs, replay-verify it
```
DevBench: on `/arcade`, **Watch walkthrough** on the player replays the script in that session (paced at real
time, game paused otherwise) with the caption bar; click again to stop; the game is handed back when it ends.
REST: `GET /api/walkthrough`, `GET /api/walkthrough/{project}`, `POST /api/walkthrough/play {project, pid}`,
`GET /api/walkthrough/status?pid=`, `POST /api/walkthrough/stop {pid}`.
MCP: `walkthrough_list`, `walkthrough_get`, `walkthrough_play`.

## Writing one
```python
def record(rec):
    rec.until("rb: ready", 3000)           # run until the game logs this
    rec.say("The title screen.", 120)       # caption now (hash taken), then run 120 frames
    rec.tap("FIRE")                        # hold 3, release, run 3
    rec.keys("LEFT", "FIRE"); rec.run(90)  # hold exactly these
    rec.expect("rb: score=20")             # this exact line has been logged by now (runs no frames)
    bot = rec.proxy()                      # an Emulator whose press/hold/release are recorded: reuse test.py's bot
```
`frank_the_frog/walkthrough_record.py` runs that game's test bot this way. Re-record after any change to the game
that alters its frames; the test fails until you do (that is the point).
Call `rec.expect` after the `run()`/`say()` that logs the line, not straight after `until()`, which stops as soon
as the text appears, possibly before the newline.

## Tests
`tools/a8dev/tests/test_walkthroughs.py` (run by `./a8 selftest` and Jenkins pr-check): for every arcade.json game, both must exist, the
guide must lint, the script must have an `expect` line (after the first input, if there is input), and it is replayed twice in a **separate Python subprocess per game** (a crashed or hung
emulator fails that game only). Unit tests for the format: `tests/unit/test_walkthrough.py`.

## Status
All 28 arcade.json games have a guide, a script and a replay test (what is not covered: [../WALKTHROUGH.md](../WALKTHROUGH.md)); the test fails for any game that lacks either
file. The scripts are short scripted control tours (about 15-25 seconds that exercise each control, with captions);
`frank_the_frog` replays its test bot (about two levels). None is a full playthrough to the end of the game.

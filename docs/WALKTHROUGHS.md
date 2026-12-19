# Game walkthroughs

Every game can ship a written guide, a captioned input script that replays the same game every time, and a
test that proves it still does.

| file (in `projects/<game>/`) | what |
|---|---|
| `WALKTHROUGH.md` | Goal, Controls, Walkthrough, Tips (checked by the test; images must exist) |
| `walkthrough.inputs` | JSON v1: `game`, `machine`, `frames`, `events` (`f`, `keys`), `captions` (`f`, `text` ≤160, `hash`), `end.hash` |
| `walkthrough_record.py` | `record(rec)` plays the game once to write the script |

Frames count from a fresh load; a key change at frame `f` is seen by frame `f`; hashes are the emulator's screen
hash at a frame boundary. Replaying from a fresh emulator must give every hash again, twice.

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
    bot = rec.proxy()                      # an Emulator whose press/hold/release are recorded: reuse test.py's bot
```
`frank_the_frog/walkthrough_record.py` runs that game's test bot this way. Re-record after any change to the game
that alters its frames; the test fails until you do (that is the point).

## Tests
`tools/a8dev/tests/test_walkthroughs.py` (run by `./a8 selftest`): for every game with either file, both must exist, the
guide must lint, and the script is replayed twice in a **separate Python subprocess per game** (a crashed or hung
emulator fails that game only). Unit tests for the format: `tests/unit/test_walkthrough.py`.

## Status
Done: rock_blaster, planet_chomp, frank_the_frog. The other 25 arcade games have none yet; add them in batches of
at most ten (`./a8 walkthrough --list`). The scripts so far are short scripted or bot sessions, not full playthroughs.

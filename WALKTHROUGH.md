# Walkthrough coverage

All 28 arcade games (every `projects/*/` with an `arcade.json`) are covered: each
has a written guide (`WALKTHROUGH.md`), screenshots, a replay script
(`walkthrough.inputs` with screen hashes and expected log lines) and a replay
test, `tools/a8dev/tests/test_walkthroughs.py`, which Jenkins pr-check runs.
Format, commands and how to re-record: [docs/WALKTHROUGHS.md](docs/WALKTHROUGHS.md).

The scripts are short tours that exercise the controls, not full playthroughs.

## Not covered

| project | reason |
|---|---|
| `projects/a8_3d` | not a game: the 3D renderer's bench and demo. The games that share the renderer have their own walkthroughs |
| `projects/arcade` | not a game: the menu that launches the games from the arcade disk |
| `projects/capstest` | not a game: checks every hook of the caps.h backend |
| `projects/coretest` | not a game: runs the shared 6502 core's maths on the CPU |
| `projects/dbtest` | not a game: the debugger's test program |
| `projects/soundtest` | not a game: a test of the sound player |

No game is missing sources or ROMs: the emulator uses the free AltirraOS and
Altirra BASIC ROMs built into Atari800 (GPL-2.0, fetched at build time). The game
built into the XEGS is not covered: its ROM is not free and is not in this repo.

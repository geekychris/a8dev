# Rotoball walkthrough

## Goal
Split-screen ball sport: carry the ball over the other goal line. 1 player v the CPU, or 2.

## Controls
Stick drive+strafe, port 2: player 2.

## Walkthrough
1. Press FIRE on the title screen.
2. Controls: Stick drive+strafe, port 2: player 2.
3. Split-screen ball sport: carry the ball over the other goal line. 1 player v the CPU, or 2.
4. The scripted tour holds each direction in turn, then combines them with FIRE, so every control is exercised once.

![Rotoball](screenshots/carry.png)

![Rotoball animation](screenshots/rotoball.gif)

### Watch it
`./a8 walkthrough rotoball` replays `walkthrough.inputs` twice and checks every screen hash. In DevBench (`./a8 devbench`,
/arcade) press **Watch walkthrough** on the player: the script plays with these captions (frame numbers from load):

- frame 240: The title screen. Press FIRE to start.
- frame 423: Playing: Stick drive+strafe, port 2: player 2.
- frame 513: Hold LEFT for a moment...
- frame 693: ...then combine a direction with FIRE.
- frame 933: That is the tour. Re-record to follow a different line.

This is a scripted control tour (about 20 seconds), not a full playthrough of the game; the captions describe what is on screen.

More screens: `screenshots/play.png`, `screenshots/title.png`.

## Tips
- Try the controls in the order shown; the game is deterministic, so a replay always looks the same.
- Re-record with `./a8 walkthrough rotoball --record` (plays `walkthrough_record.py`) after any change that alters the game's frames.

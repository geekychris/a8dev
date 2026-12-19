# Sky Knights walkthrough

## Goal
Joust on flying mounts: strike from above, catch the pods before they hatch. One or two players.

## Controls
Stick fly, FIRE flap, port 2: player 2.

## Walkthrough
1. Press FIRE on the title screen.
2. Controls: Stick fly, FIRE flap, port 2: player 2.
3. Joust on flying mounts: strike from above, catch the pods before they hatch. One or two players.
4. The scripted tour holds each direction in turn, then combines them with FIRE, so every control is exercised once.

![Sky Knights](screenshots/play.png)

![Sky Knights animation](screenshots/sky_knights.gif)

### Watch it
`./a8 walkthrough sky_knights` replays `walkthrough.inputs` twice and checks every screen hash. In DevBench (`./a8 devbench`,
/arcade) press **Watch walkthrough** on the player: the script plays with these captions (frame numbers from load):

- frame 46: The title screen. Press FIRE to start.
- frame 229: Playing: Stick fly, FIRE flap, port 2: player 2.
- frame 319: Hold LEFT for a moment...
- frame 499: ...then combine a direction with FIRE.
- frame 739: That is the tour. Re-record to follow a different line.

This is a scripted control tour (about 16 seconds), not a full playthrough of the game; the captions describe what is on screen.

More screens: `screenshots/title.png`, `screenshots/wave.png`, `screenshots/wave6.png`.

## Tips
- Try the controls in the order shown; the game is deterministic, so a replay always looks the same.
- Re-record with `./a8 walkthrough sky_knights --record` (plays `walkthrough_record.py`) after any change that alters the game's frames.

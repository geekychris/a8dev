# Rolling Steel walkthrough

## Goal
Roll a steel marble down six floating courses against one clock: ice, sand, acid, chasers.

## Controls
Stick roll, FIRE start, up/down course, B autopilot.

## Walkthrough
1. Press FIRE on the title screen.
2. Controls: Stick roll, FIRE start, up/down course, B autopilot.
3. Roll a steel marble down six floating courses against one clock: ice, sand, acid, chasers.
4. The scripted tour holds each direction in turn, then combines them with FIRE, so every control is exercised once.

![Rolling Steel](screenshots/play.png)

![Rolling Steel animation](screenshots/rolling_steel.gif)

### Watch it
`./a8 walkthrough rolling_steel` replays `walkthrough.inputs` twice and checks every screen hash. In DevBench (`./a8 devbench`,
/arcade) press **Watch walkthrough** on the player: the script plays with these captions (frame numbers from load):

- frame 136: The title screen. Press FIRE to start.
- frame 319: Playing: Stick roll, FIRE start, up/down course, B autopilot.
- frame 409: Hold LEFT for a moment...
- frame 589: ...then combine a direction with FIRE.
- frame 829: That is the tour. Re-record to follow a different line.

This is a scripted control tour (about 18 seconds), not a full playthrough of the game; the captions describe what is on screen.

More screens: `screenshots/title.png`.

## Tips
- Try the controls in the order shown; the game is deterministic, so a replay always looks the same.
- Re-record with `./a8 walkthrough rolling_steel --record` (plays `walkthrough_record.py`) after any change that alters the game's frames.

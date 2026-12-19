# Lander 3D walkthrough

## Goal
Land on a pad in the Moon's craters, Mars's wind or an asteroid's low gravity, with a tank of fuel.

## Controls
Stick tips, FIRE thrust, SELECT/OPTION throttle, B autopilot.

## Walkthrough
1. Press FIRE on the title screen.
2. Controls: Stick tips, FIRE thrust, SELECT/OPTION throttle, B autopilot.
3. Land on a pad in the Moon's craters, Mars's wind or an asteroid's low gravity, with a tank of fuel.
4. The scripted tour holds each direction in turn, then combines them with FIRE, so every control is exercised once.

![Lander 3D](screenshots/approach.png)

![Lander 3D animation](screenshots/lander_3d.gif)

### Watch it
`./a8 walkthrough lander_3d` replays `walkthrough.inputs` twice and checks every screen hash. In DevBench (`./a8 devbench`,
/arcade) press **Watch walkthrough** on the player: the script plays with these captions (frame numbers from load):

- frame 411: The title screen. Press FIRE to start.
- frame 594: Playing: Stick tips, FIRE thrust, SELECT/OPTION throttle, B autopilot.
- frame 684: Hold LEFT for a moment...
- frame 864: ...then combine a direction with FIRE.
- frame 1104: That is the tour. Re-record to follow a different line.

This is a scripted control tour (about 23 seconds), not a full playthrough of the game; the captions describe what is on screen.

More screens: `screenshots/landed.png`, `screenshots/title.png`.

## Tips
- Try the controls in the order shown; the game is deterministic, so a replay always looks the same.
- Re-record with `./a8 walkthrough lander_3d --record` (plays `walkthrough_record.py`) after any change that alters the game's frames.

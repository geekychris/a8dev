# Orbit Docking walkthrough

## Goal
Dock with a spinning space station: roll to match its slot and close in gently, with limited fuel.

## Controls
Stick moves across, FIRE+stick in/out and roll (W S A D), START pause, B autopilot.

## Walkthrough
1. Press FIRE on the title screen.
2. Controls: Stick moves across, FIRE+stick in/out and roll (W S A D), START pause, B autopilot.
3. Dock with a spinning space station: roll to match its slot and close in gently, with limited fuel.
4. The scripted tour holds each direction in turn, then combines them with FIRE, so every control is exercised once.

![Orbit Docking](screenshots/lined_up.png)

![Orbit Docking animation](screenshots/orbit_docking.gif)

### Watch it
`./a8 walkthrough orbit_docking` replays `walkthrough.inputs` twice and checks every screen hash. In DevBench (`./a8 devbench`,
/arcade) press **Watch walkthrough** on the player: the script plays with these captions (frame numbers from load):

- frame 204: The title screen. Press FIRE to start.
- frame 387: Playing: Stick moves across, FIRE+stick in/out and roll (W S A D), START pause, B autopilot.
- frame 477: Hold LEFT for a moment...
- frame 657: ...then combine a direction with FIRE.
- frame 897: That is the tour. Re-record to follow a different line.

This is a scripted control tour (about 19 seconds), not a full playthrough of the game; the captions describe what is on screen.

More screens: `screenshots/approach.png`, `screenshots/station6.png`, `screenshots/title.png`.

## Tips
- Try the controls in the order shown; the game is deterministic, so a replay always looks the same.
- Re-record with `./a8 walkthrough orbit_docking --record` (plays `walkthrough_record.py`) after any change that alters the game's frames.

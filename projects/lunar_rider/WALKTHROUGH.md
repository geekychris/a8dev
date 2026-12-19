# Lunar Rider walkthrough

## Goal
Drive a moon buggy over craters, rocks and mines; shoot UFOs and meteors. 26 zones a loop.

## Controls
Stick: L/R speed, UP jump, FIRE shoot.

## Walkthrough
1. Press FIRE on the title screen.
2. Controls: Stick: L/R speed, UP jump, FIRE shoot.
3. Drive a moon buggy over craters, rocks and mines; shoot UFOs and meteors. 26 zones a loop.
4. The scripted tour holds each direction in turn, then combines them with FIRE, so every control is exercised once.

![Lunar Rider](screenshots/play.png)

![Lunar Rider animation](screenshots/lunar_rider.gif)

### Watch it
`./a8 walkthrough lunar_rider` replays `walkthrough.inputs` twice and checks every screen hash. In DevBench (`./a8 devbench`,
/arcade) press **Watch walkthrough** on the player: the script plays with these captions (frame numbers from load):

- frame 139: The title screen. Press FIRE to start.
- frame 322: Playing: Stick: L/R speed, UP jump, FIRE shoot.
- frame 412: Hold LEFT for a moment...
- frame 592: ...then combine a direction with FIRE.
- frame 832: That is the tour. Re-record to follow a different line.

This is a scripted control tour (about 18 seconds), not a full playthrough of the game; the captions describe what is on screen.

More screens: `screenshots/checkpoint.png`, `screenshots/title.png`.

## Tips
- Try the controls in the order shown; the game is deterministic, so a replay always looks the same.
- Re-record with `./a8 walkthrough lunar_rider --record` (plays `walkthrough_record.py`) after any change that alters the game's frames.

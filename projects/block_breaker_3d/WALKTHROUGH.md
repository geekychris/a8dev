# Block Breaker 3D walkthrough

## Goal
Breakout down a tunnel: steer the ball with a paddle frame into a block of bricks at the far end.

## Controls
Stick moves the paddle, FIRE serve, START pause, B autopilot, ESC title.

## Walkthrough
1. Press FIRE on the title screen.
2. Controls: Stick moves the paddle, FIRE serve, START pause, B autopilot, ESC title.
3. Breakout down a tunnel: steer the ball with a paddle frame into a block of bricks at the far end.
4. The scripted tour holds each direction in turn, then combines them with FIRE, so every control is exercised once.

![Block Breaker 3D](screenshots/first_light.png)

![Block Breaker 3D animation](screenshots/block_breaker_3d.gif)

### Watch it
`./a8 walkthrough block_breaker_3d` replays `walkthrough.inputs` twice and checks every screen hash. In DevBench (`./a8 devbench`,
/arcade) press **Watch walkthrough** on the player: the script plays with these captions (frame numbers from load):

- frame 62: The title screen. Press FIRE to start.
- frame 245: Playing: Stick moves the paddle, FIRE serve, START pause, B autopilot, ESC title.
- frame 335: Hold LEFT for a moment...
- frame 515: ...then combine a direction with FIRE.
- frame 755: That is the tour. Re-record to follow a different line.

This is a scripted control tour (about 16 seconds), not a full playthrough of the game; the captions describe what is on screen.

More screens: `screenshots/crossfire.png`, `screenshots/stairway.png`, `screenshots/title.png`.

## Tips
- Try the controls in the order shown; the game is deterministic, so a replay always looks the same.
- Re-record with `./a8 walkthrough block_breaker_3d --record` (plays `walkthrough_record.py`) after any change that alters the game's frames.

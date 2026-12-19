# Hello A8 walkthrough

## Goal
The a8dev first program: a bouncing ball sprite, a ship you move, POKEY beeps.

## Controls
Joystick left/right, FIRE beeps.

## Walkthrough
1. Press FIRE on the title screen.
2. Controls: Joystick left/right, FIRE beeps.
3. The a8dev first program: a bouncing ball sprite, a ship you move, POKEY beeps.
4. The scripted tour holds each direction in turn, then combines them with FIRE, so every control is exercised once.

![Hello A8](screenshots/play.png)

### Watch it
`./a8 walkthrough hello` replays `walkthrough.inputs` twice and checks every screen hash. In DevBench (`./a8 devbench`,
/arcade) press **Watch walkthrough** on the player: the script plays with these captions (frame numbers from load):

- frame 33: The title screen. Press FIRE to start.
- frame 216: Playing: Joystick left/right, FIRE beeps.
- frame 306: Hold LEFT for a moment...
- frame 486: ...then combine a direction with FIRE.
- frame 726: That is the tour. Re-record to follow a different line.

This is a scripted control tour (about 16 seconds), not a full playthrough of the game; the captions describe what is on screen.

## Tips
- Try the controls in the order shown; the game is deterministic, so a replay always looks the same.
- Re-record with `./a8 walkthrough hello --record` (plays `walkthrough_record.py`) after any change that alters the game's frames.

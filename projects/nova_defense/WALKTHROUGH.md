# Nova Defense walkthrough

## Goal
Hold off a marching swarm of 48 aliens from behind three crystal shields; shoot the comet for a bonus.

## Controls
Joystick left/right moves, FIRE shoots.

## Walkthrough
1. Press FIRE on the title screen.
2. Controls: Joystick left/right moves, FIRE shoots.
3. Hold off a marching swarm of 48 aliens from behind three crystal shields; shoot the comet for a bonus.
4. The scripted tour holds each direction in turn, then combines them with FIRE, so every control is exercised once.

![Nova Defense](screenshots/play.png)

![Nova Defense animation](screenshots/nova_defense.gif)

### Watch it
`./a8 walkthrough nova_defense` replays `walkthrough.inputs` twice and checks every screen hash. In DevBench (`./a8 devbench`,
/arcade) press **Watch walkthrough** on the player: the script plays with these captions (frame numbers from load):

- frame 42: The title screen. Press FIRE to start.
- frame 225: Playing: Joystick left/right moves, FIRE shoots.
- frame 315: Hold LEFT for a moment...
- frame 495: ...then combine a direction with FIRE.
- frame 735: That is the tour. Re-record to follow a different line.

This is a scripted control tour (about 16 seconds), not a full playthrough of the game; the captions describe what is on screen.

More screens: `screenshots/gameover.png`, `screenshots/hiscores.png`, `screenshots/title.png`, `screenshots/waveclear.png`.

## Tips
- Try the controls in the order shown; the game is deterministic, so a replay always looks the same.
- Re-record with `./a8 walkthrough nova_defense --record` (plays `walkthrough_record.py`) after any change that alters the game's frames.

# StakAttack walkthrough

## Goal
Seven gems in seven colours fall into the well: turn and slide them to fill rows before it overflows.

## Controls
Joystick moves, UP turns, DOWN drops, FIRE slams, START pauses.

## Walkthrough
1. Press FIRE on the title screen.
2. Controls: Joystick moves, UP turns, DOWN drops, FIRE slams, START pauses.
3. Seven gems in seven colours fall into the well: turn and slide them to fill rows before it overflows.
4. The scripted tour holds each direction in turn, then combines them with FIRE, so every control is exercised once.

![StakAttack](screenshots/play.png)

![StakAttack animation](screenshots/stakattack.gif)

### Watch it
`./a8 walkthrough stakattack` replays `walkthrough.inputs` twice and checks every screen hash. In DevBench (`./a8 devbench`,
/arcade) press **Watch walkthrough** on the player: the script plays with these captions (frame numbers from load):

- frame 42: The title screen. Press FIRE to start.
- frame 225: Playing: Joystick moves, UP turns, DOWN drops, FIRE slams, START pauses.
- frame 315: Hold LEFT for a moment...
- frame 495: ...then combine a direction with FIRE.
- frame 735: That is the tour. Re-record to follow a different line.

This is a scripted control tour (about 16 seconds), not a full playthrough of the game; the captions describe what is on screen.

More screens: `screenshots/gameover.png`, `screenshots/hiscore.png`, `screenshots/hiscores.png`, `screenshots/lineclear.png`, `screenshots/paused.png`, `screenshots/title.png`.

## Tips
- Try the controls in the order shown; the game is deterministic, so a replay always looks the same.
- Re-record with `./a8 walkthrough stakattack --record` (plays `walkthrough_record.py`) after any change that alters the game's frames.

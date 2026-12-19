# Bullion Dash walkthrough

## Goal
Grab all the gold, dig holes to trap the guards, then climb out: 150 levels and an editor.

## Controls
Joystick runs/climbs, FIRE+LEFT/RIGHT digs, E editor.

## Walkthrough
1. Press FIRE on the title screen.
2. Controls: Joystick runs/climbs, FIRE+LEFT/RIGHT digs, E editor.
3. Grab all the gold, dig holes to trap the guards, then climb out: 150 levels and an editor.
4. The scripted tour holds each direction in turn, then combines them with FIRE, so every control is exercised once.

![Bullion Dash](screenshots/play.png)

![Bullion Dash animation](screenshots/bullion_dash.gif)

### Watch it
`./a8 walkthrough bullion_dash` replays `walkthrough.inputs` twice and checks every screen hash. In DevBench (`./a8 devbench`,
/arcade) press **Watch walkthrough** on the player: the script plays with these captions (frame numbers from load):

- frame 48: The title screen. Press FIRE to start.
- frame 231: Playing: Joystick runs/climbs, FIRE+LEFT/RIGHT digs, E editor.
- frame 321: Hold LEFT for a moment...
- frame 501: ...then combine a direction with FIRE.
- frame 741: That is the tour. Re-record to follow a different line.

This is a scripted control tour (about 16 seconds), not a full playthrough of the game; the captions describe what is on screen.

More screens: `screenshots/cleared.png`, `screenshots/editor.png`, `screenshots/gameover.png`, `screenshots/hiscores.png`, `screenshots/level121.png`, `screenshots/level150-won.png`, `screenshots/title.png`.

## Tips
- Try the controls in the order shown; the game is deterministic, so a replay always looks the same.
- Re-record with `./a8 walkthrough bullion_dash --record` (plays `walkthrough_record.py`) after any change that alters the game's frames.

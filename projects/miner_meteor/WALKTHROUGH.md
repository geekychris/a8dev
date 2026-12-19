# Miner Meteor walkthrough

## Goal
Six caverns of keys, spikes, belts and crumbling floors: get every key out before the air runs out.

## Controls
Joystick walks, FIRE or UP jumps.

## Walkthrough
1. Press FIRE on the title screen.
2. Controls: Joystick walks, FIRE or UP jumps.
3. Six caverns of keys, spikes, belts and crumbling floors: get every key out before the air runs out.
4. The scripted tour holds each direction in turn, then combines them with FIRE, so every control is exercised once.

![Miner Meteor](screenshots/play.png)

![Miner Meteor animation](screenshots/miner_meteor.gif)

### Watch it
`./a8 walkthrough miner_meteor` replays `walkthrough.inputs` twice and checks every screen hash. In DevBench (`./a8 devbench`,
/arcade) press **Watch walkthrough** on the player: the script plays with these captions (frame numbers from load):

- frame 28: The title screen. Press FIRE to start.
- frame 211: Playing: Joystick walks, FIRE or UP jumps.
- frame 301: Hold LEFT for a moment...
- frame 481: ...then combine a direction with FIRE.
- frame 721: That is the tour. Re-record to follow a different line.

This is a scripted control tour (about 16 seconds), not a full playthrough of the game; the captions describe what is on screen.

More screens: `screenshots/cleared.png`, `screenshots/gameover.png`, `screenshots/hiscores.png`, `screenshots/title.png`, `screenshots/win.png`.

## Tips
- Try the controls in the order shown; the game is deterministic, so a replay always looks the same.
- Re-record with `./a8 walkthrough miner_meteor --record` (plays `walkthrough_record.py`) after any change that alters the game's frames.

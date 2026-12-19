# Emberkeep walkthrough

## Goal
Four chambers by a lantern's light: take the runes, keep the oil burning, mind the dark's things.

## Controls
Stick walk, FIRE begin.

## Walkthrough
1. Press FIRE on the title screen.
2. Controls: Stick walk, FIRE begin.
3. Four chambers by a lantern's light: take the runes, keep the oil burning, mind the dark's things.
4. The scripted tour holds each direction in turn, then combines them with FIRE, so every control is exercised once.

![Emberkeep](screenshots/play.png)

![Emberkeep animation](screenshots/emberkeep.gif)

### Watch it
`./a8 walkthrough emberkeep` replays `walkthrough.inputs` twice and checks every screen hash. In DevBench (`./a8 devbench`,
/arcade) press **Watch walkthrough** on the player: the script plays with these captions (frame numbers from load):

- frame 38: The title screen. Press FIRE to start.
- frame 221: Playing: Stick walk, FIRE begin.
- frame 311: Hold LEFT for a moment...
- frame 491: ...then combine a direction with FIRE.
- frame 731: That is the tour. Re-record to follow a different line.

This is a scripted control tour (about 16 seconds), not a full playthrough of the game; the captions describe what is on screen.

More screens: `screenshots/cellar.png`, `screenshots/portal.png`, `screenshots/title.png`.

## Tips
- Try the controls in the order shown; the game is deterministic, so a replay always looks the same.
- Re-record with `./a8 walkthrough emberkeep --record` (plays `walkthrough_record.py`) after any change that alters the game's frames.

# Stack Tower walkthrough

## Goal
Falling pieces wrap round a 16-column tower: turn it under them and fill whole rings to clear them.

## Controls
Stick turns/rotates/drops, FIRE hard drop, SELECT hold, OPTION rotate back.

## Walkthrough
1. Press FIRE on the title screen.
2. Controls: Stick turns/rotates/drops, FIRE hard drop, SELECT hold, OPTION rotate back.
3. Falling pieces wrap round a 16-column tower: turn it under them and fill whole rings to clear them.
4. The scripted tour holds each direction in turn, then combines them with FIRE, so every control is exercised once.

![Stack Tower](screenshots/playing.png)

![Stack Tower animation](screenshots/stack_tower.gif)

### Watch it
`./a8 walkthrough stack_tower` replays `walkthrough.inputs` twice and checks every screen hash. In DevBench (`./a8 devbench`,
/arcade) press **Watch walkthrough** on the player: the script plays with these captions (frame numbers from load):

- frame 318: The title screen. Press FIRE to start.
- frame 501: Playing: Stick turns/rotates/drops, FIRE hard drop, SELECT hold, OPTION rotate back.
- frame 591: Hold LEFT for a moment...
- frame 771: ...then combine a direction with FIRE.
- frame 1011: That is the tour. Re-record to follow a different line.

This is a scripted control tour (about 22 seconds), not a full playthrough of the game; the captions describe what is on screen.

More screens: `screenshots/title.png`.

## Tips
- Try the controls in the order shown; the game is deterministic, so a replay always looks the same.
- Re-record with `./a8 walkthrough stack_tower --record` (plays `walkthrough_record.py`) after any change that alters the game's frames.

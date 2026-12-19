# Boing Pinball walkthrough

## Goal
The Comet Tour table with the Boing ball: bumpers, drop targets, a ramp, missions and multiball.

## Controls
Stick left/right flippers, down+release plunger, up nudge, START.

## Walkthrough
1. Press FIRE on the title screen.
2. Controls: Stick left/right flippers, down+release plunger, up nudge, START.
3. The Comet Tour table with the Boing ball: bumpers, drop targets, a ramp, missions and multiball.
4. The scripted tour holds each direction in turn, then combines them with FIRE, so every control is exercised once.

![Boing Pinball](screenshots/play.png)

![Boing Pinball animation](screenshots/boing_pinball.gif)

### Watch it
`./a8 walkthrough boing_pinball` replays `walkthrough.inputs` twice and checks every screen hash. In DevBench (`./a8 devbench`,
/arcade) press **Watch walkthrough** on the player: the script plays with these captions (frame numbers from load):

- frame 68: The title screen. Press FIRE to start.
- frame 251: Playing: Stick left/right flippers, down+release plunger, up nudge, START.
- frame 341: Hold LEFT for a moment...
- frame 521: ...then combine a direction with FIRE.
- frame 761: That is the tour. Re-record to follow a different line.

This is a scripted control tour (about 17 seconds), not a full playthrough of the game; the captions describe what is on screen.

More screens: `screenshots/flippers.png`, `screenshots/title.png`.

## Tips
- Try the controls in the order shown; the game is deterministic, so a replay always looks the same.
- Re-record with `./a8 walkthrough boing_pinball --record` (plays `walkthrough_record.py`) after any change that alters the game's frames.

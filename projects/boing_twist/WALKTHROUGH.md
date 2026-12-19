# Boing Twist walkthrough

## Goal
A twisty puzzle on the Boing ball: twist its bands and flip its halves until the picture is whole.

## Controls
Stick: band + twist, FIRE flips, SELECT undo, OPTION peek.

## Walkthrough
1. Press FIRE on the title screen.
2. Controls: Stick: band + twist, FIRE flips, SELECT undo, OPTION peek.
3. A twisty puzzle on the Boing ball: twist its bands and flip its halves until the picture is whole.
4. The scripted tour holds each direction in turn, then combines them with FIRE, so every control is exercised once.

![Boing Twist](screenshots/play.png)

![Boing Twist animation](screenshots/boing_twist.gif)

### Watch it
`./a8 walkthrough boing_twist` replays `walkthrough.inputs` twice and checks every screen hash. In DevBench (`./a8 devbench`,
/arcade) press **Watch walkthrough** on the player: the script plays with these captions (frame numbers from load):

- frame 81: The title screen. Press FIRE to start.
- frame 264: Playing: Stick: band + twist, FIRE flips, SELECT undo, OPTION peek.
- frame 354: Hold LEFT for a moment...
- frame 534: ...then combine a direction with FIRE.
- frame 774: That is the tour. Re-record to follow a different line.

This is a scripted control tour (about 17 seconds), not a full playthrough of the game; the captions describe what is on screen.

More screens: `screenshots/peek.png`, `screenshots/select.png`, `screenshots/title.png`.

## Tips
- Try the controls in the order shown; the game is deterministic, so a replay always looks the same.
- Re-record with `./a8 walkthrough boing_twist --record` (plays `walkthrough_record.py`) after any change that alters the game's frames.

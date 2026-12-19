# ScAIry Fun walkthrough

## Goal
Ride in a car that drives itself: take the wheel just before its blind spots, then hand it back.

## Controls
FIRE autopilot on/off, stick steers and brakes (takes over), START pauses.

## Walkthrough
1. Press FIRE on the title screen.
2. Controls: FIRE autopilot on/off, stick steers and brakes (takes over), START pauses.
3. Ride in a car that drives itself: take the wheel just before its blind spots, then hand it back.
4. The scripted tour holds each direction in turn, then combines them with FIRE, so every control is exercised once.

![ScAIry Fun](screenshots/play.png)

![ScAIry Fun animation](screenshots/scairy_fun.gif)

### Watch it
`./a8 walkthrough scairy_fun` replays `walkthrough.inputs` twice and checks every screen hash. In DevBench (`./a8 devbench`,
/arcade) press **Watch walkthrough** on the player: the script plays with these captions (frame numbers from load):

- frame 107: The title screen. Press FIRE to start.
- frame 290: Playing: FIRE autopilot on/off, stick steers and brakes (takes over), START pauses.
- frame 380: Hold LEFT for a moment...
- frame 560: ...then combine a direction with FIRE.
- frame 800: That is the tour. Re-record to follow a different line.

This is a scripted control tour (about 17 seconds), not a full playthrough of the game; the captions describe what is on screen.

More screens: `screenshots/flood.png`, `screenshots/gameover.png`, `screenshots/ghost.png`, `screenshots/hiscores.png`, `screenshots/paused.png`, `screenshots/rushhour.png`, `screenshots/title.png`.

## Tips
- Try the controls in the order shown; the game is deterministic, so a replay always looks the same.
- Re-record with `./a8 walkthrough scairy_fun --record` (plays `walkthrough_record.py`) after any change that alters the game's frames.

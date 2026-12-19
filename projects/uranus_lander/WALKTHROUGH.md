# Uranus Lander walkthrough

## Goal
Land on the pads of Uranus: rotate, thrust gently, touch down upright. OPTION: autopilot.

## Controls
Stick: L/R rotate, FIRE/UP thrust.

## Walkthrough
1. Press FIRE on the title screen.
2. Controls: Stick: L/R rotate, FIRE/UP thrust.
3. Land on the pads of Uranus: rotate, thrust gently, touch down upright. OPTION: autopilot.
4. The scripted tour holds each direction in turn, then combines them with FIRE, so every control is exercised once.

![Uranus Lander](screenshots/play.png)

![Uranus Lander animation](screenshots/uranus_lander.gif)

### Watch it
`./a8 walkthrough uranus_lander` replays `walkthrough.inputs` twice and checks every screen hash. In DevBench (`./a8 devbench`,
/arcade) press **Watch walkthrough** on the player: the script plays with these captions (frame numbers from load):

- frame 50: The title screen. Press FIRE to start.
- frame 233: Playing: Stick: L/R rotate, FIRE/UP thrust.
- frame 323: Hold LEFT for a moment...
- frame 503: ...then combine a direction with FIRE.
- frame 743: That is the tour. Re-record to follow a different line.

This is a scripted control tour (about 16 seconds), not a full playthrough of the game; the captions describe what is on screen.

More screens: `screenshots/landed.png`, `screenshots/title.png`.

## Tips
- Try the controls in the order shown; the game is deterministic, so a replay always looks the same.
- Re-record with `./a8 walkthrough uranus_lander --record` (plays `walkthrough_record.py`) after any change that alters the game's frames.

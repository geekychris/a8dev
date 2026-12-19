# Spectral Keep walkthrough

## Goal
An isometric flip-screen adventure: three keeps, relics to carry to the throne, guards and ghosts.

## Controls
Stick walk, FIRE jump, OPTION pause; title: up/down keep, FIRE start.

## Walkthrough
1. Press FIRE on the title screen.
2. Controls: Stick walk, FIRE jump, OPTION pause; title: up/down keep, FIRE start.
3. An isometric flip-screen adventure: three keeps, relics to carry to the throne, guards and ghosts.
4. The scripted tour holds each direction in turn, then combines them with FIRE, so every control is exercised once.

![Spectral Keep](screenshots/hall.png)

![Spectral Keep animation](screenshots/spectral_keep.gif)

### Watch it
`./a8 walkthrough spectral_keep` replays `walkthrough.inputs` twice and checks every screen hash. In DevBench (`./a8 devbench`,
/arcade) press **Watch walkthrough** on the player: the script plays with these captions (frame numbers from load):

- frame 135: The title screen. Press FIRE to start.
- frame 318: Playing: Stick walk, FIRE jump, OPTION pause; title: up/down keep, FIRE start.
- frame 408: Hold LEFT for a moment...
- frame 588: ...then combine a direction with FIRE.
- frame 828: That is the tour. Re-record to follow a different line.

This is a scripted control tour (about 18 seconds), not a full playthrough of the game; the captions describe what is on screen.

More screens: `screenshots/play.png`, `screenshots/title.png`.

## Tips
- Try the controls in the order shown; the game is deterministic, so a replay always looks the same.
- Re-record with `./a8 walkthrough spectral_keep --record` (plays `walkthrough_record.py`) after any change that alters the game's frames.

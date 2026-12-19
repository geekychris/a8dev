# Tank Duel walkthrough

## Goal
A tank fight in a walled arena from the turret: scouts snipe, mortars lob, bulwarks wear a shield.

## Controls
Stick drive, FIRE shoot, OPTION pause, SELECT autopilot.

## Walkthrough
1. Press FIRE on the title screen.
2. Controls: Stick drive, FIRE shoot, OPTION pause, SELECT autopilot.
3. A tank fight in a walled arena from the turret: scouts snipe, mortars lob, bulwarks wear a shield.
4. The scripted tour holds each direction in turn, then combines them with FIRE, so every control is exercised once.

![Tank Duel](screenshots/play.png)

![Tank Duel animation](screenshots/tank_duel.gif)

### Watch it
`./a8 walkthrough tank_duel` replays `walkthrough.inputs` twice and checks every screen hash. In DevBench (`./a8 devbench`,
/arcade) press **Watch walkthrough** on the player: the script plays with these captions (frame numbers from load):

- frame 73: The title screen. Press FIRE to start.
- frame 256: Playing: Stick drive, FIRE shoot, OPTION pause, SELECT autopilot.
- frame 346: Hold LEFT for a moment...
- frame 526: ...then combine a direction with FIRE.
- frame 766: That is the tour. Re-record to follow a different line.

This is a scripted control tour (about 17 seconds), not a full playthrough of the game; the captions describe what is on screen.

More screens: `screenshots/fight.png`, `screenshots/title.png`.

## Tips
- Try the controls in the order shown; the game is deterministic, so a replay always looks the same.
- Re-record with `./a8 walkthrough tank_duel --record` (plays `walkthrough_record.py`) after any change that alters the game's frames.

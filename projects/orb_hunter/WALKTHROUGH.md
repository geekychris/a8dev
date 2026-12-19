# Orb Hunter walkthrough

## Goal
Explore 48 caverns of rock, magma and metal, shoot their creatures, find nine power-ups.

## Controls
Stick run/jump, FIRE shoot, DOWN roll.

## Walkthrough
1. Press FIRE on the title screen.
2. Controls: Stick run/jump, FIRE shoot, DOWN roll.
3. Explore 48 caverns of rock, magma and metal, shoot their creatures, find nine power-ups.
4. The scripted tour holds each direction in turn, then combines them with FIRE, so every control is exercised once.

![Orb Hunter](screenshots/play.png)

![Orb Hunter animation](screenshots/orb_hunter.gif)

### Watch it
`./a8 walkthrough orb_hunter` replays `walkthrough.inputs` twice and checks every screen hash. In DevBench (`./a8 devbench`,
/arcade) press **Watch walkthrough** on the player: the script plays with these captions (frame numbers from load):

- frame 40: The title screen. Press FIRE to start.
- frame 223: Playing: Stick run/jump, FIRE shoot, DOWN roll.
- frame 313: Hold LEFT for a moment...
- frame 493: ...then combine a direction with FIRE.
- frame 733: That is the tour. Re-record to follow a different line.

This is a scripted control tour (about 16 seconds), not a full playthrough of the game; the captions describe what is on screen.

More screens: `screenshots/item.png`, `screenshots/start.png`, `screenshots/title.png`.

## Tips
- Try the controls in the order shown; the game is deterministic, so a replay always looks the same.
- Re-record with `./a8 walkthrough orb_hunter --record` (plays `walkthrough_record.py`) after any change that alters the game's frames.

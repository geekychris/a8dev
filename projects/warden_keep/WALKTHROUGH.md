# Warden Keep walkthrough

## Goal
An isometric keep in the Knight Lore manner: push the barrels, take the jewels before the clock runs out.

## Controls
Stick step, FIRE begin, SELECT timed/relaxed, OPTION restart room.

## Walkthrough
1. Press FIRE on the title screen.
2. Controls: Stick step, FIRE begin, SELECT timed/relaxed, OPTION restart room.
3. An isometric keep in the Knight Lore manner: push the barrels, take the jewels before the clock runs out.
4. The scripted tour holds each direction in turn, then combines them with FIRE, so every control is exercised once.

![Warden Keep](screenshots/play.png)

![Warden Keep animation](screenshots/warden_keep.gif)

### Watch it
`./a8 walkthrough warden_keep` replays `walkthrough.inputs` twice and checks every screen hash. In DevBench (`./a8 devbench`,
/arcade) press **Watch walkthrough** on the player: the script plays with these captions (frame numbers from load):

- frame 37: The title screen. Press FIRE to start.
- frame 220: Playing: Stick step, FIRE begin, SELECT timed/relaxed, OPTION restart room.
- frame 310: Hold LEFT for a moment...
- frame 490: ...then combine a direction with FIRE.
- frame 730: That is the tour. Re-record to follow a different line.

This is a scripted control tour (about 16 seconds), not a full playthrough of the game; the captions describe what is on screen.

More screens: `screenshots/store.png`, `screenshots/title.png`, `screenshots/vault.png`.

## Tips
- Try the controls in the order shown; the game is deterministic, so a replay always looks the same.
- Re-record with `./a8 walkthrough warden_keep --record` (plays `walkthrough_record.py`) after any change that alters the game's frames.

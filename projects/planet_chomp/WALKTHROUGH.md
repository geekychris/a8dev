# Planet Chomp walkthrough

## Goal
Eat every crumb on the maze round the little planet while four spooks chase you.

## Controls
Stick steers (screen-relative), START or FIRE plays, SELECT or P pauses.

## Walkthrough
1. Press START on the title screen (it also runs an attract mode demo).
2. Push the stick towards a way you want; Chomp keeps going until you choose another.
3. Corners are your friend: spooks follow, so double back when one gets close.
4. Grab a key to turn the tables on the spooks, then eat the crumbs to finish the level.

![Planet Chomp](screenshots/play.png)

### Watch it
`./a8 walkthrough planet_chomp` replays `walkthrough.inputs` twice and checks every screen hash. In DevBench (`./a8 devbench`,
/arcade) press **Watch walkthrough** on the player: the script plays with these captions (frame numbers from load):

- frame 115: The title screen. Press START to play.
- frame 298: Eat every crumb on the little planet.
- frame 358: The stick steers; you keep going until you pick a new way.
- frame 538: Spooks chase you. Keep moving and use the corners.

This is a scripted control tour (about 17 seconds), not a full playthrough of the game.

## Tips
- Crumbs show on the status line; the level ends at zero.
- Pause with SELECT or P to think.

Re-record with `./a8 walkthrough planet_chomp --record` (plays `walkthrough_record.py`).

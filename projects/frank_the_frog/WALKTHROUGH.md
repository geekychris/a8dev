# Frank the Frog walkthrough

## Goal
Hop Frank over the road and across the river into the home slots at the top.

## Controls
Joystick hops (one push = one hop), FIRE or START starts, SELECT chooses the level.

## Walkthrough
1. Press FIRE on the title screen.
2. Cross the road lane by lane, waiting for gaps in the traffic.
3. On the river you must land on a log or turtle, and the ride carries Frank sideways: watch the screen edge.
4. Reach an empty home slot at the top to score and start again from the bottom.

![Frank the Frog](screenshots/play.png)

### Watch it
`./a8 walkthrough frank_the_frog` replays `walkthrough.inputs` twice and checks every screen hash. In DevBench (`./a8 devbench`,
/arcade) press **Watch walkthrough** on the player: the script plays with these captions (frame numbers from load):

- frame 42: The title screen. FIRE starts the game.
- frame 138: Frank starts at the bottom. Cross the road, then ride the logs over the river.
- frame 171: Time each hop for a gap in the traffic.
- frame 200: On the river you must land on a log or turtle, and ride it.
- frame 304: Fill the home slots at the top.
- frame 1281: Game over after level 2: FIRE plays again. A careful player gets further.

This is the game's test bot playing about 26 seconds (it crosses the road and river and loses on level 2), not a full playthrough of the game.

## Tips
- Hop early and wait for the gap, not the other way round.
- The recorded walkthrough is a bot's game (the test's bot): it reaches level 2 and then loses its last frog.

Re-record with `./a8 walkthrough frank_the_frog --record` (plays `walkthrough_record.py`).

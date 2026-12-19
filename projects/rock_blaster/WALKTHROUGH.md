# Rock Blaster walkthrough

## Goal
Shoot every rock in the wave without being hit; clear a wave to start a faster one.

## Controls
Joystick LEFT/RIGHT turn, UP thrust, FIRE shoots, FIRE starts from the title.

## Walkthrough
1. Press FIRE on the title screen.
2. Turn with LEFT/RIGHT and keep FIRE down; a big rock splits into two smaller ones, small ones vanish.
3. Thrust with UP, then turn round to brake: the ship drifts and wraps around the screen edges.
4. Clear the wave for the next one. A hit costs a ship; with none left you enter initials in the high-score table.

![Rock Blaster](screenshots/play.png)

### Watch it
`./a8 walkthrough rock_blaster` replays `walkthrough.inputs` twice and checks every screen hash. In DevBench (`./a8 devbench`,
/arcade) press **Watch walkthrough** on the player: the script plays with these captions (frame numbers from load):

- frame 70: The title screen. Press FIRE to start.
- frame 253: Your ship sits in the middle. Rocks drift in from the edges.
- frame 313: Hold LEFT to turn the ship, and FIRE to shoot.
- frame 403: Turn the other way and keep firing: big rocks split in two.
- frame 523: UP thrusts. The ship keeps drifting, so brake by turning round.
- frame 583: Clear the whole wave to reach a faster one.

This is a scripted control tour (about 17 seconds), not a full playthrough of the game.

## Tips
- Stay near the middle: rocks wrap round and arrive from every side.
- Shoot big rocks while they are far away so the halves have room to scatter.

Re-record with `./a8 walkthrough rock_blaster --record` (plays `walkthrough_record.py`).

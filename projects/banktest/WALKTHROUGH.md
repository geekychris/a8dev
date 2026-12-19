# 130XE Bank Test walkthrough

## Goal
Fills the 130XE's four extra 16K banks with patterns and checks them.

## Controls
none: watch it.

## Walkthrough
1. The demo starts by itself; nothing to press.
2. It prints its bank-switching results to the log and the screen.

![130XE Bank Test](screenshots/play.png)

### Watch it
`./a8 walkthrough banktest` replays `walkthrough.inputs` twice and checks every screen hash. In DevBench (`./a8 devbench`,
/arcade) press **Watch walkthrough** on the player: the script plays with these captions (frame numbers from load):

- frame 31: This demo needs no input: it runs by itself.
- frame 151: That is the tour. Re-record to follow a different line.

This is a scripted control tour (about 4 seconds), not a full playthrough of the game; the captions describe what is on screen.

## Tips
- Nothing to control: watch the log for the bank test result.
- Re-record with `./a8 walkthrough banktest --record` (plays `walkthrough_record.py`) after any change that alters the game's frames.

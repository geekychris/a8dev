# Jump Quest walkthrough

## Goal
RJ and Dale's scrolling platformer: stomp the bugs, grab the goodies, reach the flag in three levels.

## Controls
Joystick runs, FIRE jumps; on the title LEFT/RIGHT picks RJ or Dale.

## Walkthrough
1. Press FIRE on the title screen.
2. Controls: Joystick runs, FIRE jumps; on the title LEFT/RIGHT picks RJ or Dale.
3. RJ and Dale's scrolling platformer: stomp the bugs, grab the goodies, reach the flag in three levels.
4. The scripted tour holds each direction in turn, then combines them with FIRE, so every control is exercised once.

![Jump Quest](screenshots/play.png)

![Jump Quest animation](screenshots/jump_quest.gif)

### Watch it
`./a8 walkthrough jump_quest` replays `walkthrough.inputs` twice and checks every screen hash. In DevBench (`./a8 devbench`,
/arcade) press **Watch walkthrough** on the player: the script plays with these captions (frame numbers from load):

- frame 28: The title screen. Press FIRE to start.
- frame 211: Playing: Joystick runs, FIRE jumps; on the title LEFT/RIGHT picks RJ or Dale.
- frame 301: Hold LEFT for a moment...
- frame 481: ...then combine a direction with FIRE.
- frame 721: That is the tour. Re-record to follow a different line.

This is a scripted control tour (about 16 seconds), not a full playthrough of the game; the captions describe what is on screen.

More screens: `screenshots/cleared.png`, `screenshots/gameover.png`, `screenshots/hiscores.png`, `screenshots/level2.png`, `screenshots/level3.png`, `screenshots/title.png`, `screenshots/won.png`.

## Tips
- Try the controls in the order shown; the game is deterministic, so a replay always looks the same.
- Re-record with `./a8 walkthrough jump_quest --record` (plays `walkthrough_record.py`) after any change that alters the game's frames.

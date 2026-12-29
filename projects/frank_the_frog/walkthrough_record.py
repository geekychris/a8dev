"""Records walkthrough.inputs for Frank the Frog by running test.py's bot (its world model and hop chooser) through a
recording proxy. ./a8 walkthrough frank_the_frog --record"""
from pathlib import Path

HERE = Path(__file__).resolve().parent


def record(rec):
    src = (HERE / "test.py").read_text()
    ns = {"__file__": str(HERE / "test.py"), "__name__": "frank_bot"}
    exec(compile(src[:src.index("with Emulator() as e:\n    e.load(PROG)")], "test.py", "exec"), ns)
    rec.until("frank: ready", 3000)
    rec.say("The title screen. FIRE starts the game.", 90)
    rec.tap("FIRE", 3, 3)
    rec.until("frank: state=playing", 100)
    rec.say("Frank starts at the bottom. Cross the road, then ride the logs over the river.", 30)
    rec.expect("frank: state=playing score=0 lives=3 level=1")
    e = rec.proxy()
    # the bot plays; every hop it makes becomes a script event
    shown = set()
    orig_press = e.press

    def press(keys, hold_frames=3, release_frames=3):
        orig_press(keys, hold_frames, release_frames)
        row = ns["read_world"](rec.emu)[1]
        for r, text in ((11, "Time each hop for a gap in the traffic."), (6, "On the river you must land on a log or turtle, and ride it."),
                        (1, "Fill the home slots at the top.")):
            if row <= r and r not in shown and rec.frame < 6000:
                shown.add(r)
                rec.say(text, 0)

    class P:
        def __getattr__(self, n):
            return getattr(e, n)
    p = P()
    p.press = press
    p.run = e.run
    ns["bot_game"](p, max_frames=2400)
    rec.expect("frank: score=10")
    rec.say("Game over after level 2: FIRE plays again. A careful player gets further.", 30)

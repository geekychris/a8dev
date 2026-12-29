"""Records walkthrough.inputs for Boing Pinball: a fixed, scripted input pattern (no bot) that shows each control.
./a8 walkthrough boing_pinball --record"""


def record(rec):
    rec.until('pb: ready', 3000)
    rec.say('The title screen. Press FIRE to start.', 120)
    rec.expect("pb: ball n=1")
    rec.tap("FIRE", 3, 60)

    rec.say("Playing: Stick left/right flippers, down+release plunger, up nudge, START.", 90)
    for i, keys in enumerate([("LEFT",), ("RIGHT",), ("UP",), ("LEFT", "FIRE"), ("RIGHT", "FIRE"), ("FIRE",), ("DOWN",)]):
        rec.keys(*keys)
        if i == 0:
            rec.say("Hold LEFT for a moment...", 60)
        elif i == 3:
            rec.say("...then combine a direction with FIRE.", 60)
        else:
            rec.run(60)
    rec.keys()
    rec.expect("pb: score=100")
    rec.say("That is the tour. Re-record to follow a different line.", 60)
    rec.run(30)

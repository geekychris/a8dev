"""Records walkthrough.inputs for Block Breaker 3D: a fixed, scripted input pattern (no bot) that shows each control.
./a8 walkthrough block_breaker_3d --record"""


def record(rec):
    rec.until('bb: ready', 3000)
    rec.say('The title screen. Press FIRE to start.', 120)
    rec.tap("FIRE", 3, 60)
    rec.expect("bb: start level=1")

    rec.say("Playing: Stick moves the paddle, FIRE serve, START pause, B autopilot, ESC title.", 90)
    for i, keys in enumerate([("LEFT",), ("RIGHT",), ("UP",), ("LEFT", "FIRE"), ("RIGHT", "FIRE"), ("FIRE",), ("DOWN",)]):
        rec.keys(*keys)
        if i == 0:
            rec.say("Hold LEFT for a moment...", 60)
        elif i == 3:
            rec.say("...then combine a direction with FIRE.", 60)
        else:
            rec.run(60)
    rec.keys()
    rec.expect("bb: break cell=43 type=2 score=15 left=31")
    rec.say("That is the tour. Re-record to follow a different line.", 60)
    rec.run(30)

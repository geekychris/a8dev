"""Records walkthrough.inputs for Rotoball: a fixed, scripted input pattern (no bot) that shows each control.
./a8 walkthrough rotoball --record"""


def record(rec):
    rec.until('roto: ready', 3000)
    rec.say('The title screen. Press FIRE to start.', 120)
    rec.tap("FIRE", 3, 60)
    rec.expect("roto: start players=1")

    rec.say("Playing: Stick drive+strafe, port 2: player 2.", 90)
    for i, keys in enumerate([("LEFT",), ("RIGHT",), ("UP",), ("LEFT", "FIRE"), ("RIGHT", "FIRE"), ("FIRE",), ("DOWN",)]):
        rec.keys(*keys)
        if i == 0:
            rec.say("Hold LEFT for a moment...", 60)
        elif i == 3:
            rec.say("...then combine a direction with FIRE.", 60)
        else:
            rec.run(60)
    rec.keys()
    rec.expect("roto: goal p1=0 p2=1 pts=1")
    rec.say("That is the tour. Re-record to follow a different line.", 60)
    rec.run(30)

"""Records walkthrough.inputs for Boing Twist: a fixed, scripted input pattern (no bot) that shows each control.
./a8 walkthrough boing_twist --record"""


def record(rec):
    rec.until('bt: ready', 3000)
    rec.say('The title screen. Press FIRE to start.', 120)
    rec.tap("FIRE", 3, 60)
    rec.expect("bt: screen=SELECT")

    rec.say("Playing: Stick: band + twist, FIRE flips, SELECT undo, OPTION peek.", 90)
    for i, keys in enumerate([("LEFT",), ("RIGHT",), ("UP",), ("LEFT", "FIRE"), ("RIGHT", "FIRE"), ("FIRE",), ("DOWN",)]):
        rec.keys(*keys)
        if i == 0:
            rec.say("Hold LEFT for a moment...", 60)
        elif i == 3:
            rec.say("...then combine a direction with FIRE.", 60)
        else:
            rec.run(60)
    rec.keys()
    rec.say("That is the tour. Re-record to follow a different line.", 60)
    rec.run(30)

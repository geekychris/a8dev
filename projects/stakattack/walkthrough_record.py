"""Records walkthrough.inputs for StakAttack: a fixed, scripted input pattern (no bot) that shows each control.
./a8 walkthrough stakattack --record"""


def record(rec):
    rec.until('stak: ready', 3000)
    rec.say('The title screen. Press FIRE to start.', 120)
    rec.tap("FIRE", 3, 60)
    rec.expect("stak: start next=3 type=1")

    rec.say("Playing: Joystick moves, UP turns, DOWN drops, FIRE slams, START pauses.", 90)
    for i, keys in enumerate([("LEFT",), ("RIGHT",), ("UP",), ("LEFT", "FIRE"), ("RIGHT", "FIRE"), ("FIRE",), ("DOWN",)]):
        rec.keys(*keys)
        if i == 0:
            rec.say("Hold LEFT for a moment...", 60)
        elif i == 3:
            rec.say("...then combine a direction with FIRE.", 60)
        else:
            rec.run(60)
    rec.keys()
    rec.expect("stak: lock type=1 score=12")
    rec.say("That is the tour. Re-record to follow a different line.", 60)
    rec.run(30)

"""Records walkthrough.inputs for Lunar Rider: a fixed, scripted input pattern (no bot) that shows each control.
./a8 walkthrough lunar_rider --record"""


def record(rec):
    rec.until('lunar: ready', 3000)
    rec.say('The title screen. Press FIRE to start.', 120)
    rec.tap("FIRE", 3, 60)
    rec.expect("lunar: state=PLAYING score=0 lives=3 zone=1")

    rec.say("Playing: Stick: L/R speed, UP jump, FIRE shoot.", 90)
    for i, keys in enumerate([("LEFT",), ("RIGHT",), ("UP",), ("LEFT", "FIRE"), ("RIGHT", "FIRE"), ("FIRE",), ("DOWN",)]):
        rec.keys(*keys)
        if i == 0:
            rec.say("Hold LEFT for a moment...", 60)
        elif i == 3:
            rec.say("...then combine a direction with FIRE.", 60)
        else:
            rec.run(60)
    rec.keys()
    rec.expect("lunar: state=GAMEOVER score=0 lives=0 zone=1")
    rec.say("That is the tour. Re-record to follow a different line.", 60)
    rec.run(30)

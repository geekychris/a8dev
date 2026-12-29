"""Records walkthrough.inputs for Jump Quest: a fixed, scripted input pattern (no bot) that shows each control.
./a8 walkthrough jump_quest --record"""


def record(rec):
    rec.until('jq: ready', 3000)
    rec.say('The title screen. Press FIRE to start.', 120)
    rec.tap("FIRE", 3, 60)
    rec.expect("jq: state=playing level=1 player=1 lives=3 health=3 score=0")

    rec.say("Playing: Joystick runs, FIRE jumps; on the title LEFT/RIGHT picks RJ or Dale.", 90)
    for i, keys in enumerate([("LEFT",), ("RIGHT",), ("UP",), ("LEFT", "FIRE"), ("RIGHT", "FIRE"), ("FIRE",), ("DOWN",)]):
        rec.keys(*keys)
        if i == 0:
            rec.say("Hold LEFT for a moment...", 60)
        elif i == 3:
            rec.say("...then combine a direction with FIRE.", 60)
        else:
            rec.run(60)
    rec.keys()
    rec.expect("jq: died lives=2 level=1 x=52")
    rec.say("That is the tour. Re-record to follow a different line.", 60)
    rec.run(30)

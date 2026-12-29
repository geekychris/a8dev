"""Records walkthrough.inputs for Planet Chomp: START, then a fixed steer pattern. ./a8 walkthrough planet_chomp --record"""


def record(rec):
    rec.until("pc: ready", 3000)
    rec.say("The title screen. Press START to play.", 90)
    rec.tap("START", 3, 90)
    rec.say("Eat every crumb on the little planet.", 60)
    for i, d in enumerate(["RIGHT", "DOWN", "LEFT", "UP", "RIGHT", "DOWN"]):
        rec.keys(d)
        if i == 0:
            rec.say("The stick steers; you keep going until you pick a new way.", 90)
        elif i == 2:
            rec.say("Spooks chase you. Keep moving and use the corners.", 90)
        else:
            rec.run(90)
    rec.keys()
    rec.expect("pc: state=2 score=0 lives=3 level=1 crumbs=480")
    rec.run(30)

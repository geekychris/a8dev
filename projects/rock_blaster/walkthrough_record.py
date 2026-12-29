"""Records walkthrough.inputs for Rock Blaster: scripted inputs (turn, fire, thrust), no bot. ./a8 walkthrough rock_blaster --record"""


def record(rec):
    rec.until("rb: ready", 3000)
    rec.say("The title screen. Press FIRE to start.", 120)
    rec.tap("FIRE", 3, 60)
    rec.expect("rb: state=playing score=0 lives=3 level=1")
    rec.say("Your ship sits in the middle. Rocks drift in from the edges.", 60)
    rec.keys("LEFT", "FIRE")
    rec.say("Hold LEFT to turn the ship, and FIRE to shoot.", 90)
    rec.expect("rb: score=20")
    rec.keys("RIGHT", "FIRE")
    rec.say("Turn the other way and keep firing: big rocks split in two.", 120)
    rec.keys("UP", "RIGHT")
    rec.say("UP thrusts. The ship keeps drifting, so brake by turning round.", 60)
    rec.keys("FIRE")
    rec.say("Clear the whole wave to reach a faster one.", 240)
    rec.keys()
    rec.run(30)

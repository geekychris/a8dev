"""Records walkthrough.inputs for 130XE Bank Test: a fixed, scripted input pattern (no bot) that shows each control.
./a8 walkthrough banktest --record"""


def record(rec):
    rec.until('banktest: banks=', 3000)
    rec.say('This demo needs no input: it runs by itself.', 120)
    rec.say("That is the tour. Re-record to follow a different line.", 60)
    rec.expect("banktest: bank=0 ok=1 sum=1f00 first=0")
    rec.run(30)

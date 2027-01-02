"""caps.h on the Atari (sdk/src/caps.c): screen, players, collisions, pacing, POKEY."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "a8dev" / "src"))

from a8dev.emu import Emulator  # noqa: E402

HERE = Path(__file__).resolve().parent
PROG = HERE / "build" / "capstest.xex"
# snd_note_freq (MIDI 48..107), the entries the test uses
AUDF = {48: 241, 60: 120, 61: 113, 69: 71, 107: 7}
failures = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'} {name}{'' if ok or not detail else f'  ({detail})'}")
    if not ok:
        failures.append(name)


def box(x, y, w, h):
    """Screen pixels (x in colour clocks) as pixels of the 336x240 picture."""
    return {(8 + 2 * x + dx, 24 + y + dy) for dx in range(2 * w) for dy in range(h)}


def lit(emu, name):
    """Every pixel of the picture, border included, that is not black."""
    black = tuple(emu.palette()[:3])                 # colour 0 (not quite RGB 0,0,0)
    img = emu.screenshot(HERE / "build" / f"{name}.png")
    px = img.load()
    return {(x, y) for x in range(img.width) for y in range(img.height) if px[x, y] != black}


def bounds(pixels):
    if not pixels:
        return "nothing lit"
    xs, ys = [p[0] for p in pixels], [p[1] for p in pixels]
    return f"{len(pixels)} lit in x {min(xs)}..{max(xs)}, y {min(ys)}..{max(ys)}"


def run(tv, hz):
    print(f"-- {tv}")
    with Emulator(tv=tv) as emu:
        emu.load(PROG)

        def expect(line):
            ok = emu.run_until(line, 600)
            check(line.strip(), ok, [ln for ln in emu.debug_log if ln.startswith("capstest")][-3:])

        def screen(step, draw, name, *boxes):
            check(f"step {step}", emu.run_until(f"capstest: step {step} draw={draw}\n", 600))
            emu.run(5)
            got = lit(emu, step)
            want = set().union(*boxes)
            check(name, got == want, f"{bounds(got)}; want {bounds(want)}")

        expect(f"capstest: caps 0467 160x192 hz={hz} spr=4\n")
        expect("capstest: cells 4x8 map=64x32\n")
        expect("capstest: tile get=1 0 0\n")
        screen("A", 0, "tiles where they were put", box(0, 0, 4, 8), box(8, 8, 4, 8))
        screen("B", 0, "fine scroll by one pixel", box(0, 0, 3, 8), box(7, 8, 4, 8))
        screen("C", 0, "scroll 5,3", box(3, 5, 4, 8))
        # line 192 is ANTIC's spare scroll line: the map's next line, or at the bottom the last row again
        screen("D", 1, "the clamped far corner", box(8, 16, 4, 8), box(156, 184, 4, 8), box(156, 192, 4, 1))
        screen("E", 1, "caps_show(1)", box(0, 0, 4, 8), box(8, 8, 4, 8))
        screen("F", 1, "caps_show(0)", box(104, 80, 4, 8))
        screen("G", 1, "a player", box(20, 30, 8, 8))
        screen("H", 1, "players clipped to the playfield", box(0, 0, 4, 4), box(156, 188, 4, 4))
        expect("capstest: hits=3\n")
        expect("capstest: apart=0\n")
        screen("J", 1, "off screen and hidden")
        expect("capstest: pace ones=50 frames=50\n")

        def frames(step, name, *wholes):
            """12 pictures in a row: each is exactly one of the complete ones."""
            check(f"step {step}", emu.run_until(f"capstest: step {step} draw=", 600))
            emu.run(4)
            torn = []
            for i in range(12):
                emu.run(1)
                got = lit(emu, f"{step}-{tv}")
                if got not in wholes:
                    torn.append(f"frame {i}: {bounds(got)}")
            check(name, not torn, "; ".join(torn[:3]))

        def four(y):
            return set().union(*(box(20 + 30 * n, y, 8, 64) for n in range(4)))

        frames("T", "four tall players with a scroll: never torn", four(0))
        expect("capstest: tall ones=60\n")
        frames("U", "jumping players: whole, no leftovers", four(0), four(128))
        screen("V", 1, "the jumping players hidden")
        expect("capstest: flip blanks=1\n")

        def pokey(line, check_name, channel, audf, audc):
            expect(line)
            regs = emu.hw()["pokey"]
            got = (regs["audf"][channel], regs["audc"][channel])
            check(check_name, got[1] == audc and (audf is None or got[0] == audf),
                  f"AUDF/AUDC {got[0]}/{got[1]:02X}")

        pokey("capstest: note on\n", "a note", 0, AUDF[69], 0xAA)
        pokey("capstest: note low\n", "low notes and loud volumes clamp", 0, AUDF[48], 0xAF)
        pokey("capstest: note high\n", "high notes clamp", 0, AUDF[107], 0xA1)
        pokey("capstest: note off\n", "note 0 is off", 0, None, 0x00)
        pokey("capstest: sfx start\n", "noise effect starts", 1, AUDF[60], 0x83)
        check("buzz effect", emu.hw()["pokey"]["audc"][3] == 0xC8)
        pokey("capstest: sfx one\n", "one step a frame however often ticked", 1, AUDF[60], 0x82)
        regs = emu.hw()["pokey"]
        check("sweep is a semitone a frame", regs["audf"][2] == AUDF[61], str(regs))
        pokey("capstest: sfx end\n", "the effect decays to silence", 1, None, 0x00)
        check("done", emu.run_until("A8:DONE", 100))
        if failures:
            print("\n".join(emu.debug_log[-15:]))


run("pal", 50)
run("ntsc", 60)

print(f"{'FAIL' if failures else 'PASS'}: capstest")
sys.exit(1 if failures else 0)

"""Every arcade.json game (a game without WALKTHROUGH.md and walkthrough.inputs fails): lint the guide, replay the script twice in a fresh emulator
process (one subprocess per game, so a hung or crashed emulator fails just that game) and compare screen hashes
and expected log lines. Fails if a script has no expect line, or none after its first input. Never skips: a
missing emulator or build fails. ./a8 selftest and Jenkins pr-check run this file."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools" / "a8dev" / "src"))
from a8dev import walkthrough as wt  # noqa: E402

failures = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'} {name}{f'  ({detail})' if detail and not ok else ''}")
    if not ok:
        failures.append(name)


CHILD = ("import sys; sys.path.insert(0, %r); from a8dev import walkthrough as w; r = w.replay(sys.argv[1], 2); "
         "print('RESULT', r['ok'], [len(x['checks']) for x in r['runs']]); "
         "[print('EXPECT FAILED', e['f'], repr(e['line'])) for x in r['runs'] for e in x['expects'] if not e['ok']]; "
         "sys.exit(0 if r['ok'] else 1)" % str(ROOT / "tools/a8dev/src"))


def main():
    games = wt.catalog()
    print(f"{len(games)} arcade games, each must have a walkthrough")
    check("there are arcade games", bool(games))
    for g in games:
        name = g["project"]
        print(f"\n== {name}")
        check(f"{name}: has both WALKTHROUGH.md and walkthrough.inputs", g["inputs"] and g["guide"])
        if not (g["inputs"] and g["guide"]):
            continue
        bad = wt.lint_markdown(name)
        check(f"{name}: WALKTHROUGH.md is complete", not bad, "; ".join(bad))
        try:
            doc = wt.load(name)
        except wt.WalkthroughError as ex:
            check(f"{name}: walkthrough.inputs is valid", False, str(ex))
            continue
        expects, events = doc.get("expect", []), doc["events"]
        check(f"{name}: has expect lines", bool(expects))
        if events:
            check(f"{name}: expects a line logged after the first input", any(x["f"] > events[0]["f"] for x in expects))
        try:
            r = subprocess.run([sys.executable, "-c", CHILD, name], capture_output=True, text=True, timeout=300)
            check(f"{name}: replays twice with identical screen hashes and every expect line", r.returncode == 0,
                  (r.stdout + r.stderr)[-600:])
        except subprocess.TimeoutExpired:
            check(f"{name}: replay finishes", False, "timeout")
    print("\nOK" if not failures else f"\nFAIL: {len(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

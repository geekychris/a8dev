"""Every game that has a walkthrough.inputs: lint the guide, replay the script twice in a fresh emulator
process (one subprocess per game, so a hung or crashed emulator fails just that game) and compare screen hashes.
Also fails if a game that has one half of the pair lacks the other. ./a8 selftest runs this file."""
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
         "print('RESULT', r['ok'], [len(x['checks']) for x in r['runs']]); sys.exit(0 if r['ok'] else 1)" % str(ROOT / "tools/a8dev/src"))


def main():
    games = [g for g in wt.catalog() if g["inputs"] or g["guide"]]
    print(f"{len(games)} game(s) with walkthrough files; {len(wt.catalog())} arcade games")
    for g in games:
        name = g["project"]
        print(f"\n== {name}")
        check(f"{name}: has both WALKTHROUGH.md and walkthrough.inputs", g["inputs"] and g["guide"])
        if not (g["inputs"] and g["guide"]):
            continue
        bad = wt.lint_markdown(name)
        check(f"{name}: WALKTHROUGH.md is complete", not bad, "; ".join(bad))
        try:
            wt.load(name)
        except wt.WalkthroughError as ex:
            check(f"{name}: walkthrough.inputs is valid", False, str(ex))
            continue
        try:
            r = subprocess.run([sys.executable, "-c", CHILD, name], capture_output=True, text=True, timeout=300)
            check(f"{name}: replays twice with identical screen hashes", r.returncode == 0, (r.stdout + r.stderr)[-300:])
        except subprocess.TimeoutExpired:
            check(f"{name}: replay finishes", False, "timeout")
    print("\nOK" if not failures else f"\nFAIL: {len(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

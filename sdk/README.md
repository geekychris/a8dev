# a8dev SDK

The library every project links (reference: [docs/sdk.md](../docs/sdk.md)).

## Versioning

`A8_SDK_VERSION` (sdk/include/a8hw.h, included by every SDK header) is
`major * 10000 + minor * 100 + patch`.

- **patch**: fixes, faster code, docs. No API change.
- **minor**: additions only (new functions, headers, macros). Every existing
  program builds and behaves the same.
- **major**: a change that can break a program (renamed or removed function,
  changed meaning, memory map change). Only with the platform owner's
  agreement and every project in the repo updated in the same PR.

A project that needs something newer can say so:

```c
#if A8_SDK_VERSION < 10100
#error needs a8dev SDK 1.1
#endif
```

Changes to `sdk/` go through a PR that keeps `./a8 selftest` green.

## The shared 6502 core (sdk/vendor/retro-cores)

The CPU-only maths is [geekychris/retro-cores](https://github.com/geekychris/retro-cores)
`6502/`, the same code c64_dev links (RETROKIT-41, RETROKIT-44), vendored with
`git subtree --squash`, so the repo still builds with no network fetch:

```sh
# take a new version of the core (then ./a8 selftest and the walkthrough replays)
git subtree pull --prefix sdk/vendor/retro-cores https://github.com/geekychris/retro-cores.git main --squash
```

Change the core in retro-cores (with its host tests, `make -C 6502/tests`), not
in place here. `sdk/project.mk` builds these into `a8sdk.lib`:

| From the core | Stays in sdk/src |
|---|---|
| everything in `6502/src`: `fix16*.c` (+ `fix16_model.h`), `fix88.c`, `fix88_tab.c`, `isqrt16.c`, `fixmath.c`, `mul.s`, `rnd.c`, `vec3.c`; headers `fix16.h`, `fix88.h`, `fixmath.h`, `rnd.h`, `vec3.h` | everything machine-bound: ANTIC display lists, GTIA players/missiles, POKEY sound, the frame timer, input, log, 130XE banks, crt |

The multiplies are `mul.s` (quarter squares: ~200 cycles for 16 x 16, against ~1500 for cc65's).
A program that links one (`mul8`, `mulu16`, `mul16`, `mulq8`, `mulq14`, or anything in `fix88.c`:
`fix_mul`, `fix_div`, `fix_atan2`) also gets its 2 KB of page-aligned tables and 11 zero-page
bytes. `sdk/cfg/a8.cfg` places them in the `MULTAB` segment; **a project with its own `.cfg` needs
the same line** (`MULTAB: load = MAIN, type = ro, align = $100, optional = yes;`). The tables are
in `MAIN`, like `RODATA`, so they can be inside the 130XE bank window: don't multiply while a
bank is mapped unless they end below `$4000`. `mul.s` patches its own code and uses fixed zero-page
bytes: don't call it from a DLI or VBI.

Rendering stays per machine. The core's `include/caps.h` is the portable capability interface, and
a8dev implements all of it (`sdk/include/a8caps.h`, `sdk/src/caps.c` + `caps_vbi.s`): an ANTIC 4
tile map with HSCROL/VSCROL scroll, two buffers, the four players and POKEY. It is opt-in: a
program that calls no `caps_*` function links none of it. `projects/capstest` checks every hook.

## Changelog

- **1.3.0** (additions only): caps.h backend (`a8caps.h`: `caps_init`, frame, double buffer,
  sprites, scroll, tiles, sound) (RETROKIT-47).
- **1.2.2** (same functions and results, but **breaks the link of a custom `.cfg`**): the
  core's `mul.s`, `fix88.c` and `isqrt16.c` replace a8dev's `sdk/src/fix88.c` and cc65's
  multiply. `mul8` is now available. A program that links a multiply and has its own `.cfg`
  fails with `Missing memory area assignment for segment MULTAB` until that line is added
  (above). Every project in this repo has it (RETROKIT-47).
- **build fix** (same bytes with the pinned cc65): C is compiled in two steps (`cl65 -S` into
  build/obj, then `-c`), so cc65 2.18 no longer deletes a hand-written `.s` that shares its name
  with a `.c` (RETROKIT-47).
- **1.2.1** (unchanged API and bytes): the 6502 maths (fix16, fix88's sine table,
  fixmath, rnd, vec3) comes from the vendored retro-cores core, above.

- **1.2.1**: a8_log (printf) split from a8_log_s/a8_log_u/a8_done/a8_fail: using only
  those no longer links vsnprintf (~1.3K).
- **1.2.0**: `sound_tick` in asm (21 cycles idle, ~200 busy; was ~1,900 / 2,800 in C),
  same API and output (projects/soundtest); optional `LOWRAM` segment $0C00-$1FFF.
- **1.1.0**: project.mk `EXTRA_SRC_DIRS` (compile shared source directories).
- **1.0.0**: first release: a8.cfg memory map + crt init, log
  ($D1F0/$D1F1, compiled out with RELEASE=1), frame timer, input, POKEY
  sound/sfx/music, display lists (ANTIC 2/4/D/E/F + text rows), drawing and
  text, PMG, 130XE banks, fix8, fix16/vec3, project.mk, template, boot loader.

<p align="center">
  <img src="assets/logo.png" alt="A8dev logo" width="180">
</p>

# a8dev

End-to-end development of Atari 8-bit programs (400/800, XL/XE, 128K 130XE)
on macOS, Linux and Windows (WSL2): C and assembly built with
[cc65](https://cc65.github.io/) (and MADS) in Docker, run in a patched
[Atari800](https://atari800.github.io/) that scripts, agents and
[Claude Code](https://claude.com/claude-code) can drive deterministically
(MCP server, web DevBench, REST).

In the spirit of the sibling projects for the ZX Spectrum, the Amiga, the
Atari ST and the 3DO.

```sh
./a8 setup                 # toolchain image, emulator, Python env (idempotent)
./a8 new mygame            # a project from sdk/template
./a8 build hello           # -> projects/hello/build/hello.xex (+ .map, .lbl)
./a8 test hello            # headless, deterministic
./a8 shot hello -o hello.png
./a8 run hello             # in a window
./a8 devbench --open       # the arcade page + web UI + REST + MCP on :3680
```

## Play the games in a browser: the DevBench arcade

```sh
./a8 setup                 # once
./a8 devbench --open       # opens http://127.0.0.1:3680/arcade
```

The arcade page lists every game in `projects/` (each project with an
`arcade.json`) with its picture, description and controls:

- **Play here** runs the game headless and shows it live in the page. Click the
  screen and play with the keys of the Atari800 window: arrows = joystick,
  Option/Alt or Ctrl = fire, F4 START, F3 SELECT, F2 OPTION, letters, Space,
  Enter = RETURN (the START / SELECT / OPTION / FIRE buttons work too).
  Pause, Restart, Stop; *Debug it in the DevBench* opens the main page
  (registers, disassembly, breakpoints, memory, log) on the same session.
- **Play in a window** opens it in an Atari800 window.
- A game on the arcade disk (`build/arcade/arcade.atr`) starts from the disk's
  menu; one that isn't on it yet (added since the last build, or the disk
  isn't built) starts on its own, built first if need be. **Rebuild**
  (`./a8 arcade --image-only`) puts every game on the disk; **Open the menu**
  boots the disk in a window.
- *Other projects* lists the projects that aren't games (tests, the 3D
  library demo, the menu itself), with why, and runs them the same way.
- `/arcade#play=<project>` is a link that starts a game.

The main DevBench page (`/`) is the debugger: pick a project, build, boot,
step, set breakpoints; its header links to the arcade. The same as REST:
`GET /api/arcade` (every project, on the disk or not, built or not, any
problem), `POST /api/arcade/play {"game": "nova_defense", "window": false,
"resume": true}`, `GET /api/sessions/<pid>/screen.png`,
`POST /api/sessions/<pid>/cmd/hold {"keys": "UP+FIRE"}` / `release`. A game
joins the arcade with an `arcade.json` (see `tools/a8dev/src/a8dev/arcade.py`).

## Games

Ports of the Amiga originals (`amiga_mcp/examples`), each with its README (what's kept, what's left out, memory, speed), a headless play-through test and a place on the arcade disk (`./a8 arcade`). Frame rates are PAL, measured in the emulator; see each README for how.

| | Game | What it is | Machine | Speed |
|---|---|---|---|---|
| <img src="projects/block_breaker_3d/screenshots/first_light.png" width="160" alt="Block Breaker 3D"> | [Block Breaker 3D](projects/block_breaker_3d/README.md) | Breakout down a tunnel: steer the ball with a paddle frame into a block of bricks at the far end. | 64K 800XL | 40-50 fps |
| <img src="projects/boing_pinball/screenshots/play.png" width="160" alt="Boing Pinball"> | [Boing Pinball](projects/boing_pinball/README.md) | The Comet Tour table with the Boing ball: bumpers, drop targets, a ramp, missions and multiball. | 130XE | physics ~18 of 25 steps/s |
| <img src="projects/boing_twist/screenshots/play.png" width="160" alt="Boing Twist"> | [Boing Twist](projects/boing_twist/README.md) | A twisty puzzle on the Boing ball: twist its bands and flip its halves until the picture is whole. | 130XE | 15-17 pictures/s while moving |
| <img src="projects/bullion_dash/screenshots/play.png" width="160" alt="Bullion Dash"> | [Bullion Dash](projects/bullion_dash/README.md) | Grab all the gold, dig holes to trap the guards, then climb out: 150 levels and an editor. | 48K / 64K | 37-41 fps |
| <img src="projects/emberkeep/screenshots/play.png" width="160" alt="Emberkeep"> | [Emberkeep](projects/emberkeep/README.md) | Four chambers by a lantern's light: take the runes, keep the oil burning, mind the dark's things. | 48K / 64K (uses 130XE banks if there) | 39 fps avg, rules 50 Hz |
| <img src="projects/frank_the_frog/screenshots/play.png" width="160" alt="Frank the Frog"> | [Frank the Frog](projects/frank_the_frog/README.md) | Hop Frank over five lanes of traffic and a river of logs and lily pads into the four ponds. | 48K / 64K | 50 fps |
| <img src="projects/jump_quest/screenshots/play.png" width="160" alt="Jump Quest"> | [Jump Quest](projects/jump_quest/README.md) | RJ and Dale's scrolling platformer: stomp the bugs, grab the goodies, reach the flag in three levels. | 48K / 64K | 27-35 fps |
| <img src="projects/lander_3d/screenshots/approach.png" width="160" alt="Lander 3D"> | [Lander 3D](projects/lander_3d/README.md) | Land on a pad in the Moon's craters, Mars's wind or an asteroid's low gravity, with a tank of fuel. | 64K 800XL | 3-7.5 fps (avg 5.5) |
| <img src="projects/lunar_rider/screenshots/play.png" width="160" alt="Lunar Rider"> | [Lunar Rider](projects/lunar_rider/README.md) | Drive a moon buggy over craters, rocks and mines; shoot UFOs and meteors. 26 zones a loop. | 48K / 64K | 49.8 fps |
| <img src="projects/marble_tilt/screenshots/gatehouse.png" width="160" alt="Marble Tilt"> | [Marble Tilt](projects/marble_tilt/README.md) | Tilt a floating maze to roll a marble to the exit past holes, gates, bumpers and sand, against the clock. | 64K 800XL | 18-43 fps |
| <img src="projects/miner_meteor/screenshots/play.png" width="160" alt="Miner Meteor"> | [Miner Meteor](projects/miner_meteor/README.md) | Six caverns of keys, spikes, belts and crumbling floors: get every key out before the air runs out. | 48K / 64K | 50 fps |
| <img src="projects/nova_defense/screenshots/play.png" width="160" alt="Nova Defense"> | [Nova Defense](projects/nova_defense/README.md) | Hold off a marching swarm of 48 aliens from behind three crystal shields; shoot the comet for a bonus. | 48K / 64K | 48-50 fps (30-50 in the swarm) |
| <img src="projects/orb_hunter/screenshots/play.png" width="160" alt="Orb Hunter"> | [Orb Hunter](projects/orb_hunter/README.md) | Explore 48 caverns of rock, magma and metal, shoot their creatures, find nine power-ups. | 48K / 64K | 41 fps avg, rules 50 Hz |
| <img src="projects/orbit_docking/screenshots/lined_up.png" width="160" alt="Orbit Docking"> | [Orbit Docking](projects/orbit_docking/README.md) | Dock with a spinning space station: roll to match its slot and close in gently, with limited fuel. | 64K 800XL | 4.2-6.4 fps |
| <img src="projects/planet_chomp/screenshots/play.png" width="160" alt="Planet Chomp"> | [Planet Chomp](projects/planet_chomp/README.md) | A maze chase round a tiny planet: eat every crumb, dodge four spooks, grab a key to turn the tables. | 64K 800XL | 23-25 of 25 steps/s |
| <img src="projects/rock_blaster/screenshots/play.png" width="160" alt="Rock Blaster"> | [Rock Blaster](projects/rock_blaster/README.md) | Vector rock shooter: turn, thrust and fire; big rocks split in two, clear the wave for more. | 48K / 64K | 36-50 fps |
| <img src="projects/rolling_steel/screenshots/play.png" width="160" alt="Rolling Steel"> | [Rolling Steel](projects/rolling_steel/README.md) | Roll a steel marble down six floating courses against one clock: ice, sand, acid, chasers. | 130XE | 13-24 fps, physics 46-49 of 50 steps/s |
| <img src="projects/rotoball/screenshots/carry.png" width="160" alt="Rotoball"> | [Rotoball](projects/rotoball/README.md) | Split-screen ball sport: carry the ball over the other goal line. 1 player v the CPU, or 2. | 48K / 64K | 26 fps, rules 50 Hz |
| <img src="projects/sky_knights/screenshots/play.png" width="160" alt="Sky Knights"> | [Sky Knights](projects/sky_knights/README.md) | Joust on flying mounts: strike from above, catch the pods before they hatch. One or two players. | 48K / 64K | 35-48 fps (26 with two knights) |
| <img src="projects/spectral_keep/screenshots/hall.png" width="160" alt="Spectral Keep"> | [Spectral Keep](projects/spectral_keep/README.md) | An isometric flip-screen adventure: three keeps, relics to carry to the throne, guards and ghosts. | 130XE | 50 fps, logic 5-12.5 steps/s by room |
| <img src="projects/stack_tower/screenshots/playing.png" width="160" alt="Stack Tower"> | [Stack Tower](projects/stack_tower/README.md) | Falling pieces wrap round a 16-column tower: turn it under them and fill whole rings to clear them. | 64K 800XL | 24-48 fps |
| <img src="projects/stakattack/screenshots/play.png" width="160" alt="StakAttack"> | [StakAttack](projects/stakattack/README.md) | Seven gems in seven colours fall into the well: turn and slide them to fill rows before it overflows. | 48K / 64K (GTIA) | 50 fps |
| <img src="projects/uranus_lander/screenshots/play.png" width="160" alt="Uranus Lander"> | [Uranus Lander](projects/uranus_lander/README.md) | Land on the pads of Uranus: rotate, thrust gently, touch down upright. OPTION: autopilot. | 48K / 64K | 49.7 fps |
| <img src="projects/warden_keep/screenshots/play.png" width="160" alt="Warden Keep"> | [Warden Keep](projects/warden_keep/README.md) | An isometric keep in the Knight Lore manner: push the barrels, take the jewels before the clock runs out. | 64K 800XL | 50 fps |

## Playing in the window

`./a8 run <project>` and `./a8 arcade` open Atari800 in a window:

| Key | Atari |
|---|---|
| arrow keys | joystick 1 (keypad 8 / 5 / 4 / 6 also work) |
| Option (Mac) / Left Alt | fire (Right Ctrl also works) |
| F4 / F3 / F2 | START / SELECT / OPTION |
| F5 | RESET (the arcade: back to the menu) |
| F1 | Atari800's menu (a second keyboard joystick, W A S D + Left Ctrl, can be enabled there) |
| F9 | quit |
| other keys | the Atari keyboard |

The arrow keys are the joystick, so they aren't the Atari's cursor keys in a
window; programs read the joystick (the SDK's `input_read()` does both).
Holding Option and pressing a letter is an Atari800 shortcut (e.g.
Option+F fullscreen), not fire + that key.

- `sdk/` – the C library and headers for games (frame timer, display lists,
  player/missile graphics, POKEY sound and music, input, fixed point,
  130XE banks, the harness log). See [docs/sdk.md](docs/sdk.md).
- `sdk/vendor/retro-cores` – the shared 6502 core from
  [geekychris/retro-cores](https://github.com/geekychris/retro-cores) (git subtree;
  the same maths c64_dev links): 8.8 and 16.16 fixed point, multiplies, square
  roots, Q14 vectors, xorshift random numbers. What comes from it and what stays
  here: [sdk/README.md](sdk/README.md). Its `include/caps.h` is the capability
  interface each machine implements with a software fallback per call; a machine
  with hardware help puts its accelerated backend behind the same calls: here
  ANTIC/GTIA (display lists, players and missiles), on the Lynx the Suzy blitter
  (the accelerated sprite backend).
- `docs/` – getting started, SDK reference, the harness and MCP tools,
  Atari 8-bit gotchas.
- `projects/` – programs and games.

The Atari OS used is AltirraOS, the free replacement built into Atari800; no
copyrighted ROMs are needed or downloaded.

MIT licensed (see LICENSE). Atari800 is GPL-2.0; it is fetched into
`third_party/` and patched at build time, not distributed here.

## Running the CI checks locally

Jenkins pr-check runs [`cloudstack.build.yaml`](cloudstack.build.yaml). To run
the same checks from the repository root:

```sh
cws build run setup verify
```

Name both steps: `cws build run` on its own runs only `verify`, which fails on a
fresh clone because `setup` creates `.venv` and cc65.

Without `cws`, run `bash scripts/ci-setup.sh`, then the command in
`commands.verify` of `cloudstack.build.yaml`.

You need Python 3.10 or newer with `venv`, gcc, make, git, and network access on
the first setup (pip packages, the pinned cc65 and the Atari800 release tarball). Docker is not needed. If
`./a8 setup` made your `.venv` with uv, it has no pip: run
`.venv/bin/python -m ensurepip` before the `setup` step.

The setup step also builds the headless emulator. The verify step deletes and
rebuilds `projects/hello/build` and `projects/dbtest/build`, runs the unit tests
with `REQUIRE_BUILT=1` (so a missing build fails instead of skipping), then
rebuilds every arcade game and replays its walkthrough. The other emulator tests,
the UI tests and the game tests are not in CI. Run `./a8 setup` and then
`./a8 selftest` for them.
The UI tests are separate. They need the emulator from `./a8 setup` and a built
`projects/dbtest`; then:

```sh
.venv/bin/python -m ensurepip   # a .venv made by uv has no pip
.venv/bin/python -m pip install -e 'tools/a8dev[test,ui]'
.venv/bin/python -m playwright install chromium
bin/a8-make -C projects/dbtest
.venv/bin/python -m pytest tools/a8dev/tests/ui
```

## Retro Launcher

[Retro Launcher](https://github.com/geekychris/retro-launcher), the full-screen
menu for the retro machines, finds [`retro-launcher.toml`](retro-launcher.toml)
when this repository is in its projects folder and shows the Atari 8-bit as a card:
Enter boots `./a8 arcade --no-build` (the arcade disk), and its Power Engineer mode starts and links the DevBench
(`./a8 devbench --port 3680`) and its MCP endpoint. When the emulator or the arcade disk isn't built
yet, the card says "Not built" and B runs `scripts/build-emulator.sh` and `./a8 arcade --image-only`
(its `build_command`). The file is a system descriptor; the format is
in Retro Launcher's README ("Writing a system descriptor").

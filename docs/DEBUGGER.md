# DevBench debugger

`./a8 devbench`, then open <http://127.0.0.1:3680/debug?project=dbtest&attach=1>. Every game on `/arcade` has a
**Debug** link and the DevBench header links to `/debug` too. Everything is served on 127.0.0.1 as before; the
debugger adds no listener.

*Attach* boots the project **paused** in its own session (tick "debug build" to rebuild with `DEBUG=1`: `-O0`, so C
lines map one to one; the default `-Oirs` build interleaves them), or pick an existing session from the drop-down.
Rewind is switched on at attach. The page drives the same session commands as the MCP tools, so an agent and the
page can share a session.

> Screenshots: none are committed. `tests/ui/test_debugger_ui.py` writes `debugger*.png` to `$A8DEV_UI_SHOTS`
> (default `build/ui-shots/`) when it runs on a machine with the emulator, cc65 and Chromium.

## What is on the page

| Area | Notes |
|---|---|
| Toolbar | **Run** (free-run in 25-frame slices until a stop; **Pause** ends it), **Step instr**, **Step over** (a JSR), **Step out**, **Line into / over**, **Run to cursor** (click a source line first), **Run N frames**, **Back instr / Back frame** (rewind) |
| Source | C and asm from the ld65 debug file (`projects/<p>/build/<p>.dbg`; `sdk/project.mk` already passes `-g --dbgfile`). Current line highlighted, click the dot in the gutter to toggle a breakpoint. Names are resolved against the project dir, the repo root and `sdk/src`/`sdk/include` (cc65 records SDK files project-relative). Only files that are named in the `.dbg` **and** inside the repo are served. With no debug info, a PC outside any source, or a file that cannot be found the disassembly panel is the view |
| Registers | A X Y S PC and the P flags |
| Call stack | JSR return addresses on the 6502 stack, with symbols and source lines; below it cc65's **C software stack** pointer (`c_sp`, `sp` with cc65 2.18) and the locals of the current function that live on it (register parameters have no stack offset and are not shown) |
| Memory | hex + ASCII, symbol or `$addr`, poke (clears rewind history) |
| Watch | expressions, re-evaluated at every stop |
| Breakpoints | line, address/symbol, **conditional**; **watchpoints** (w, r, rw, optional byte value) |
| Hardware | ANTIC (DMACTL, display list decoded: mode lines, LMS addresses, DLI bits, JVB; CHBASE, PMBASE, NMIEN), GTIA (players, missiles, sizes, colours, PRIOR/GTIA mode), POKEY (4 channels: AUDF/AUDC, volume, distortion, frequency incl. AUDCTL clock select and 16-bit joins), PIA/PORTB banking |

### Expressions

Watch expressions and breakpoint conditions. No `eval`: a small parser handles numbers (`123 $FF 0xFF`), symbols
(C names with or without `_`), registers `a x y sp pc p` (`sp` is the 6502 S), flags `fn fv fb fd fi fz fc`,
`byte(e)`, `word(e)`, unary `*e` (a byte read), and `+ - * / % << >> & | ^ ~ ! == != < > <= >= && ||`.
Errors say what is wrong. Examples: `word(result)`, `a == 3 && byte(counter) > 9`, `fz && !fc`.

### Watchpoints

The emulator stops after the instruction that touched the address (`insn_pc` says which; operand accesses only, not
DMA or stack traffic). A **value filter** is applied on the host: a stop with another value resumes by itself, like a
false breakpoint condition. Conditional breakpoints are native breakpoints whose expression is evaluated on the host.

### Rewind

The emulator is deterministic, so history is a ring of zlib-compressed `.a8s` snapshots taken at frame boundaries
(every 5 frames, at most 600 and `A8DEV_REWIND_MB` MiB, default 64; the oldest is dropped). The page, `continue`,
`run` and the step commands keep the history.

* *Back frame*: restore the nearest earlier snapshot and run forward to that frame.
* *Back instruction*: restore a snapshot, replay to now with the emulator's trace (`trace` command, last 8192
  instructions) to learn the start cycle of the instruction N back, restore again and run to that cycle.

Replays run with breakpoints and watchpoints off. Anything that changes the machine from outside (write memory, set
registers, key presses, load, reset, `run_until`...) clears the history, because replay would no longer reproduce
what happened. The guest log is not rewound: lines the program writes again during a replay appear again. Mid-frame
snapshots cannot be resumed by Atari800, so snapshots are only taken at frame boundaries.

## For agents (MCP / `emu_cmd`)

| Tool | Session command |
|---|---|
| `emu_step_over`, `emu_step_out`, `emu_step_line(mode)`, `emu_run_to_line(file, line)` | `step_over`, `step_out`, `step_line`, `run_to_line` |
| `emu_break_line(file, line)`, `emu_break_if(addr, condition)` | `break_line`, `break_if` |
| `emu_watch_ex(addr, length, mode, value)`, `emu_watch_expr(expr)`, `emu_eval(expr)` | `watch_ex`, `watch_expr`, `eval` |
| `emu_rewind_enable`, `emu_rewind(unit, count)`, `emu_rewind_status` | `rewind_enable`, `rewind`, `rewind_status` |
| `emu_debug_state`, `emu_hw_inspect`, `emu_source(file)` | `debug_state`, `hw_inspect`, `source` |

`emu_continue` honours conditional breakpoints and value filters; `emu_delete` also drops their conditions. All
commands are at `/api/cmd/<command>` (and `/api/sessions/<pid>/cmd/<command>`). Other routes: `GET /debug`,
`GET /api/debug/source?project=&file=`, `POST /api/debug/attach {"project", "debug"}`.

## Needs a current emulator

Rewind (instruction) uses the `trace` command added to `emulator/ext/a8h.c` for this feature (with `cov`, used by the
disassembler). An emulator built before that answers with
`emulator too old: it has no 'trace' command (rebuild it: ./a8 setup, or scripts/build-emulator.sh)`; everything else
keeps working. Rebuilding installs by rename, so emulators that are running are not disturbed. With `trace` and `cov`
off nothing changes: the CPU hook is not armed for them, and a test checks that per-frame hashes are identical with
them on.

## Limits

Best-effort call stack (interrupt frames are not decoded; a tail `JMP` hides a frame; data that looks like a JSR
return address can add a frame, trailing frames without a symbol are dropped); no banked 130XE code debugging; stepping
is per instruction, not per cycle; no reverse-continue; a `-Oirs` build interleaves lines, use "debug build".

## Security

* Project names (`project` in `/api/debug/attach`, `/api/debug/source`, `/api/projects/{name}/...`) must match
  `[A-Za-z0-9_-]+` and name a directory under `projects/` with a Makefile; anything else (paths, `..`, leading `.`) is a 404
  and nothing is run.
* State-changing requests (POST/DELETE) carrying an `Origin` header that is not this server (same host:port, or a
  loopback alias on the same port) get 403, so a web page cannot drive the local DevBench. Requests without `Origin`
  (curl, MCP clients, scripts) are unaffected.

## Tests

* Unit tests need `pip install -e 'tools/a8dev[test]'` (pytest + httpx); `test_devbench.py` fails, not skips, without httpx.

* Unit (no emulator): `tools/a8dev/tests/unit/test_dbgfile.py`, `test_expr.py`, `test_callstack.py`,
  `test_debugger_logic.py` (a fake 6502, `fake6502.py`), `test_inspectors.py`, `test_devbench.py`, `test_mcp_server.py`.
* Emulator (run by `./a8 selftest`): `tests/test_debugger.py` (break/step/step-out of recursion/run to cursor,
  conditions, watches, rewind, `hw_inspect`, old-emulator probe) and the trace/cov section of `tests/test_emulator.py`.
* UI: `pip install -e 'tools/a8dev[ui]' && playwright install chromium`, then `pytest tools/a8dev/tests/ui`. It drives
  `/debug` against `projects/dbtest` on the real emulator and skips without Playwright, the emulator or a built dbtest.

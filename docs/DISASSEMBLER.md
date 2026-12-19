# Disassembler

Whole-memory 6502 listing with labels, a code/data split, cross references, saved annotations and an export
to ca65 that assembles back to the same bytes. Page: `/disasm?project=<p>`. Code: `tools/a8dev/src/a8dev/disasm.py`.

## Images
- `project=NAME` — `projects/NAME/build/NAME.xex` with its ld65 symbols (`.dbg`).
- `file=PATH` — a `.xex`, an arcade `.atr` (+ `entry=` title or index), or a raw dump (+ `load=$XXXX`). Inside the repo only.
- `live=true` — the session's RAM (`memdump`) plus whatever coverage the session holds.
- An XEX has several loadable segments (the system check at `$2E00` is overwritten by the program), so an
  image is **one segment** (`segment=N`; default: the one holding RUNAD). `xex.write` puts the segments back.

## Classification
Precedence per byte: **manual** region/entry > **trace** (executed addresses from `emu_coverage`) > **static**
(recursive descent from RUNAD, INITAD and code-segment symbols; stops at RTS/JMP/BRK, never follows
undocumented opcodes) > **data** (then text runs, `.word`/`.addr` tables). Hardware registers are named by
access: `STA HPOSP0` but `LDA M0PF`. The summary reports `static`, `static+trace` or `manual`.

## Annotations
`projects/<p>/disasm.json` (version 1, sorted keys, atomic write, unknown keys kept; a newer version or
unreadable file is read-only). Labels (`[A-Za-z_][A-Za-z0-9_]*`, unique), before/inline comments, regions
(`code|byte|word|addr|text`), entries. A different build only warns. Other segments use `disasm-seg<N>.json`;
standalone files use `build/disasm-standalone/<sha1>.json`.

## Export
`export_ca65(analysis, start, end, strings=False)` returns `(source, ld65 cfg)`; `ca65 -o o.o o.s && ld65 -C o.cfg
-o o.bin o.o` reproduces the segment byte for byte. Zero-page-range absolute operands use `a:`; undocumented
opcodes become `.byte`; addresses outside the range become equates; the range must start/end on item boundaries.
Tested by `tools/a8dev/tests/test_disasm_roundtrip.py` (all official opcodes, dbtest, rock_blaster `RELEASE=1`).

## Surfaces
- REST: `GET /api/disasm/{range,xrefs,export}`, `POST /api/disasm/{annotate,coverage}`.
- MCP: `disasm_range`, `disasm_xrefs`, `disasm_annotate`, `disasm_export`, `emu_coverage`, `emu_memdump`.
- Session commands: `memdump`, `coverage`. Coverage needs the `trace`/`cov` emulator commands (rebuild with `./a8 setup`).

/*
 * a8caps.h - the Atari 8-bit backend of retro-cores' caps.h (the portable hooks:
 * caps_init, frame, double buffer, sprites, scroll, tiles, sound), on ANTIC 4,
 * HSCROL/VSCROL, GTIA players and POKEY. Include this and call caps_init().
 *
 * It owns the screen $A000-$BFFF (its own charset, two display lists and two
 * tile maps), the deferred vertical-blank vector and the players: do not mix it
 * with gfx_init, pmg_set, the missiles or text_print_at (the players have two
 * PMG areas of their own). What is on screen changes in the vertical blank.
 * caps_flip returns once the new buffer is shown, at the next blank (also when
 * called right after caps_frame_wait).
 *
 * Screen     160 x 192; x is in colour clocks (half a hi-res pixel). ANTIC's
 *            vertical scroll shows one more line below: the map's next line (at
 *            the bottom of the map, the last row's first line again).
 * Tiles      4 x 8 pixels, A8CAPS_TILES of them, 8 bytes each: an ANTIC 4 glyph,
 *            2 bits a pixel (0 = COLOR4, 1 = COLOR0, 2 = COLOR1, 3 = COLOR2;
 *            a cell put with colour != 0 shows 3 as COLOR3). The charset is
 *            shared: define tiles before putting them on screen.
 * Map        64 x 32 cells per buffer; scroll x 0..96, y 0..64 (clamped)
 * Sprites    0..3 (GTIA players, 8 pixels wide, over the tiles); colour is an
 *            Atari colour byte (A8_COLOR). Shapes 0..A8CAPS_SHAPES-1: data =
 *            { height, height rows of 8 pixels }, height <= A8CAPS_SHAPE_MAXH.
 *            caps_sprite_commit reads the data and draws the players off
 *            screen; the next blank shows them. A second commit before that
 *            blank waits for it. Players and the flipped buffer are separate
 *            requests: a blank that falls between caps_sprite_commit and
 *            caps_flip shows the new players one frame before the new buffer.
 * Sound      4 voices; notes are clamped to MIDI 48..107
 */
#ifndef A8CAPS_H
#define A8CAPS_H
#include <stdint.h>
#include "a8hw.h"
#include "caps.h"

#define A8CAPS_SPRITES     4
#define A8CAPS_SHAPES      32
#define A8CAPS_SHAPE_MAXH  64
#define A8CAPS_TILES       128
#define A8CAPS_COLS        64
#define A8CAPS_ROWS        32
#define A8CAPS_MAX_X       96    /* 64 * 4 - 160 */
#define A8CAPS_MAX_Y       64    /* 32 * 8 - 192 */

#endif

/*
 * capstest - every hook of the caps.h backend (sdk/src/caps.c: ANTIC 4 tile
 * map, HSCROL/VSCROL scroll, GTIA players, POKEY). It walks through numbered
 * states, logging each, and test.py checks the screen and the chips at each.
 */
#include <stdint.h>
#include <string.h>
#include "a8caps.h"
#include "a8log.h"

static const uint8_t solid[8] = { 0x55, 0x55, 0x55, 0x55, 0x55, 0x55, 0x55, 0x55 };
static const uint8_t block[9] = { 8, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF };
static uint8_t tall[1 + A8CAPS_SHAPE_MAXH];

/* the four players at the tallest the backend takes, all at height y */
static void four(int16_t y)
{
    uint8_t n;
    for (n = 0; n < A8CAPS_SPRITES; ++n) caps_sprite_set(n, 4, 20 + 30 * n, y, 0x46);
}

static void wait(uint8_t n)
{
    while (n--) caps_frame_wait();
}

/* announce a state, then leave it on screen for the test to look at */
static void step(char name)
{
    a8_log("capstest: step %c draw=%u\n", name, caps_draw_buffer());
    wait(20);
}

static void sprites_done(void)
{
    caps_sprite_commit();
    wait(3);
}

int main(void)
{
    const caps_info *q;
    uint8_t i, ones;
    uint16_t before;

    caps_init();
    q = caps_query();
    a8_log("capstest: caps %04x %ux%u hz=%u spr=%u\n", q->flags, q->width, q->height, q->frame_hz, q->sprites);
    a8_log("capstest: cells %ux%u map=%ux%u\n", q->tile_w, q->tile_h, q->cols, q->rows);
    caps_tile_define(1, solid);

    /* A: tiles in the draw buffer (1), shown by the flip */
    caps_tile_put(2, 1, 1, 0);
    caps_tile_put(0, 0, 1, 0);
    caps_tile_put(64, 0, 1, 0);                 /* outside the map: ignored */
    caps_tile_put(0, 32, 1, 0);
    caps_tile_put(5, 5, 200, 0);                /* no such tile: ignored */
    a8_log("capstest: tile get=%u %u %u\n", caps_tile_get(2, 1), caps_tile_get(3, 1), caps_tile_get(5, 5));
    caps_flip();
    step('A');

    caps_scroll(1, 0);
    step('B');
    caps_scroll(5, 3);
    step('C');

    /* D: the far corner of the map (the other buffer) */
    caps_tile_put(26, 10, 1, 0);
    caps_tile_fill(63, 31, 5, 5, 1, 0);         /* clipped to one cell */
    caps_scroll(1000, 1000);                    /* clamps to 96, 64 */
    caps_flip();
    step('D');

    caps_scroll(0, 0);
    caps_show(1);
    step('E');
    caps_show(0);
    step('F');

    /* G: a player; both maps cleared */
    for (i = 0; i < 2; ++i) {
        caps_tile_fill(0, 0, 64, 32, 0, 0);
        caps_flip();
    }
    caps_sprite_shape(3, block);
    caps_sprite_set(0, 3, 20, 30, 0x46);
    caps_sprite_set(4, 3, 50, 50, 0x46);        /* no such sprite: ignored */
    sprites_done();
    step('G');

    /* H: clipped at the top left and bottom right */
    caps_sprite_set(0, 3, -4, -4, 0x46);
    caps_sprite_set(1, 3, 156, 188, 0x96);
    sprites_done();
    step('H');

    /* I: collisions */
    caps_sprite_set(0, 3, 60, 60, 0x46);
    caps_sprite_set(1, 3, 64, 62, 0x96);
    sprites_done();
    a8_log("capstest: hits=%u\n", caps_sprite_hits());
    caps_sprite_set(1, 3, 100, 62, 0x96);
    sprites_done();
    caps_sprite_hits();                         /* what was latched before the move */
    wait(3);
    a8_log("capstest: apart=%u\n", caps_sprite_hits());

    /* J: off screen and hidden */
    caps_sprite_set(0, 3, 200, 60, 0x46);
    caps_sprite_hide(1);
    sprites_done();
    step('J');

    /* one frame per loop when on time */
    caps_frame_wait();
    before = caps_frame_count();
    ones = 0;
    for (i = 0; i < 50; ++i) {
        caps_sprite_commit();
        caps_flip();
        if (caps_frame_wait() == 1) ++ones;
    }
    a8_log("capstest: pace ones=%u frames=%u\n", ones, caps_frame_count() - before);

    /* T: four tall players committed every frame, with a scroll: never torn.
       U: they jump each time (committed twice: the second waits for the first) */
    tall[0] = A8CAPS_SHAPE_MAXH;
    memset(tall + 1, 0xFF, A8CAPS_SHAPE_MAXH);
    caps_sprite_shape(4, tall);
    four(0);
    a8_log("capstest: step T draw=%u\n", caps_draw_buffer());
    ones = 0;
    caps_frame_wait();
    for (i = 0; i < 60; ++i) {
        caps_scroll(i & 31, 0);
        caps_sprite_commit();
        if (caps_frame_wait() == 1) ++ones;
    }
    a8_log("capstest: tall ones=%u\n", ones);
    a8_log("capstest: step U draw=%u\n", caps_draw_buffer());
    for (i = 0; i < 60; ++i) {
        four(i & 1 ? 0 : 128);             /* (where they are) */
        caps_sprite_commit();
        four(i & 1 ? 128 : 0);
        caps_scroll(i & 31, 0);
        caps_sprite_commit();
        caps_frame_wait();
    }
    for (i = 0; i < A8CAPS_SPRITES; ++i) caps_sprite_hide(i);
    sprites_done();
    step('V');

    /* a flip right after a wait that waited: shown at the next blank */
    caps_frame_wait();
    caps_frame_wait();
    i = RTCLOK2;
    caps_flip();
    a8_log("capstest: flip blanks=%u\n", (uint8_t)(RTCLOK2 - i));

    /* sound */
    caps_note(0, 69, 10);
    a8_log("capstest: note on\n");
    caps_note(0, 20, 20);                       /* clamped: note 48, volume 15 */
    a8_log("capstest: note low\n");
    caps_note(0, 127, 1);
    a8_log("capstest: note high\n");
    caps_note(0, 0, 10);
    a8_log("capstest: note off\n");

    caps_frame_wait();
    caps_sfx(1, 60, CAPS_FX_NOISE, 3, 16, 0);   /* one volume step a frame */
    caps_sfx(2, 60, CAPS_FX_TONE, 15, 1, 8);    /* one semitone a frame */
    caps_sfx(3, 60, CAPS_FX_BUZZ, 8, 16, 0);
    a8_log("capstest: sfx start\n");
    caps_frame_wait();
    caps_sound_tick();                          /* already ticked this frame */
    caps_sound_tick();
    a8_log("capstest: sfx one\n");
    wait(4);
    a8_log("capstest: sfx end\n");

    a8_done();
    for (;;) caps_frame_wait();
}

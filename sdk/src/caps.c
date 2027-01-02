/* a8caps.h: caps.h on ANTIC 4 + HSCROL/VSCROL, GTIA players and POKEY. What
   changes the screen is queued here and applied by caps_vbi.s. */
#include <string.h>
#include "a8game.h"
#include "a8pmg.h"
#include "a8caps.h"

/* $A000-$BFFF. The maps must not start a 4K page: the fine-scrolled fetch of
   row 0 starts up to 4 bytes before it, and ANTIC wraps inside 4K. */
#define CHARSET ((uint8_t *)0xA000)              /* 1K: 128 tiles */
#define DLIST0  ((uint8_t *)0xA400)
#define DLIST1  ((uint8_t *)0xA480)
#define MAP0    ((uint8_t *)0xA800)              /* 2K: 64 x 32 */
#define MAP1    ((uint8_t *)0xB800)
/* $B000-$B7FF is the players' second PMG area (PMG1 in caps_vbi.s) */
#define DL_ROWS 25                               /* 24 + one for VSCROL */

#define VOICES 4
#define NOTE_LO 48
#define NOTE_HI 107

/* shared with caps_vbi.s, which leaves everything alone while caps_lock is set */
extern volatile uint8_t caps_lock;
extern volatile uint8_t caps_flip_req;           /* buffer to show + 1; 0 = none */
extern uint8_t caps_scroll_dirty, caps_hsc, caps_vsc, caps_bottom;
extern int16_t caps_off;
extern volatile uint8_t caps_pm_req;             /* the hidden players are ready */
extern uint8_t caps_col[4];
extern uint8_t caps_hpos[4], caps_src_lo[4], caps_src_hi[4], caps_dst[4], caps_len[4], caps_mask[4];
extern volatile uint8_t caps_hit_bits;
extern void caps_vbi_install(void);
extern void caps_pm_build(void);

static uint8_t *const maps[2] = { MAP0, MAP1 };
static uint8_t draw;
static const uint8_t *shapes[A8CAPS_SHAPES];
static uint8_t spr_shape[4], spr_on[4], spr_colour[4];
static int16_t spr_x[4], spr_y[4];
static caps_info info = {
    CAPS_HW_SPRITES | CAPS_HW_FINE_SCROLL | CAPS_HW_TILEMAP | CAPS_DOUBLE_BUFFER |
    CAPS_SPRITE_COLLIDE | (VOICES << 8),
    160, 192, 50, 4, 4, 8, A8CAPS_COLS, A8CAPS_ROWS
};

/* effects: volume in sixteenths, pitch in eighths of a semitone */
static uint8_t fx_on[VOICES], fx_dist[VOICES], fx_vol[VOICES], fx_decay[VOICES];
static uint16_t fx_pitch[VOICES];
static int8_t fx_sweep[VOICES];
static uint16_t ticked;

static void build_dlist(uint8_t *dl, const uint8_t *map)
{
    uint8_t *d = dl;
    uint8_t i;

    *d++ = 0x70; *d++ = 0x70; *d++ = 0x70;       /* 24 blank lines */
    for (i = 0; i < DL_ROWS; ++i) {
        /* LMS + HSCROL, ANTIC 4; VSCROL on all but the last line of the region */
        *d++ = i < DL_ROWS - 1 ? 0x74 : 0x54;
        *d++ = (uint8_t)(uint16_t)map;
        *d++ = (uint8_t)((uint16_t)map >> 8);
    }
    *d++ = 0x41;
    *d++ = (uint8_t)(uint16_t)dl;
    *d = (uint8_t)((uint16_t)dl >> 8);
}

static void show_at_blank(uint8_t n)
{
    caps_flip_req = n + 1;
    while (caps_flip_req)
        ;
}

void caps_init(void)
{
    uint8_t t;

    frame_init();
    sound_init();
    caps_pm_req = 0;                             /* in case this is a second caps_init */
    SDMCTL = 0;                                  /* screen off while it is set up */
    t = RTCLOK2;
    while (RTCLOK2 == t)
        ;
    memset((void *)A8_SCREEN_ADDR, 0, 0x2000);
    build_dlist(DLIST0, MAP0);
    build_dlist(DLIST1, MAP1);
    CHBAS = (uint8_t)((uint16_t)CHARSET >> 8);
    CHACT = 2;
    COLOR0 = A8_COLOR(2, 8);
    COLOR1 = A8_COLOR(12, 10);
    COLOR2 = A8_COLOR(9, 6);
    COLOR3 = A8_COLOR(0, 12);
    COLOR4 = 0;
    pmg_init();
    info.frame_hz = frame_is_pal() ? 50 : 60;
    draw = 1;
    ticked = 0;
    memset(shapes, 0, sizeof shapes);
    memset(spr_on, 0, sizeof spr_on);
    memset(fx_on, 0, sizeof fx_on);
    caps_scroll(0, 0);
    caps_vbi_install();
    show_at_blank(0);
    SDMCTL = 0x3E;                               /* DL + normal playfield + players, single line */
}

const caps_info *caps_query(void) { return &info; }

uint8_t caps_frame_wait(void)
{
    uint8_t n = frame_wait();
    caps_sound_tick();
    return n;
}

uint16_t caps_frame_count(void) { return frame_count; }

uint8_t caps_draw_buffer(void) { return draw; }

void caps_flip(void)
{
    show_at_blank(draw);
    draw ^= 1;
}

void caps_show(uint8_t n) { show_at_blank(n & 1); }

/* ------------------------------------------------------------ scroll */

void caps_scroll(uint16_t x, uint16_t y)
{
    uint8_t fine, row, col;

    if (x > A8CAPS_MAX_X) x = A8CAPS_MAX_X;
    if (y > A8CAPS_MAX_Y) y = A8CAPS_MAX_Y;
    /* An HSCROL line is fetched 48 bytes wide, starting 16 colour clocks left of
       the picture: byte col shows pixel x at the left edge when
       col * 4 = x - 16 + fine. */
    fine = (uint8_t)(0 - (uint8_t)x) & 3;
    col = (uint8_t)(((uint8_t)x + fine) >> 2);   /* 0..24, then - 4 below */
    row = (uint8_t)(y >> 3);
    caps_lock = 1;
    caps_off = (int16_t)((uint16_t)row << 6) + col - 4;
    caps_hsc = fine;
    caps_vsc = (uint8_t)y & 7;
    caps_bottom = row == A8CAPS_ROWS - 24;       /* the spare line stays inside the map */
    caps_scroll_dirty = 1;
    caps_lock = 0;
}

/* ------------------------------------------------------------ tiles */

void caps_tile_define(uint8_t tile, const uint8_t *data)
{
    if (tile < A8CAPS_TILES) memcpy(CHARSET + ((uint16_t)tile << 3), data, 8);
}

void caps_tile_put(uint8_t col, uint8_t row, uint8_t tile, uint8_t colour)
{
    if (col >= A8CAPS_COLS || row >= A8CAPS_ROWS || tile >= A8CAPS_TILES) return;
    maps[draw][((uint16_t)row << 6) + col] = colour ? tile | 0x80 : tile;
}

uint8_t caps_tile_get(uint8_t col, uint8_t row)
{
    if (col >= A8CAPS_COLS || row >= A8CAPS_ROWS) return 0;
    return maps[draw][((uint16_t)row << 6) + col] & 0x7F;
}

void caps_tile_fill(uint8_t col, uint8_t row, uint8_t w, uint8_t h, uint8_t tile, uint8_t colour)
{
    uint8_t *p;

    if (col >= A8CAPS_COLS || row >= A8CAPS_ROWS || tile >= A8CAPS_TILES) return;
    if (w > A8CAPS_COLS - col) w = A8CAPS_COLS - col;
    if (h > A8CAPS_ROWS - row) h = A8CAPS_ROWS - row;
    p = maps[draw] + ((uint16_t)row << 6) + col;
    for (; h; --h, p += A8CAPS_COLS) memset(p, colour ? tile | 0x80 : tile, w);
}

/* ------------------------------------------------------------ sprites */

void caps_sprite_shape(uint8_t shape, const uint8_t *data)
{
    if (shape < A8CAPS_SHAPES) shapes[shape] = data;
}

void caps_sprite_set(uint8_t n, uint8_t shape, int16_t x, int16_t y, uint8_t colour)
{
    if (n >= A8CAPS_SPRITES || shape >= A8CAPS_SHAPES) return;
    spr_shape[n] = shape;
    spr_x[n] = x;
    spr_y[n] = y;
    spr_colour[n] = colour;
    spr_on[n] = 1;
}

void caps_sprite_hide(uint8_t n)
{
    if (n < A8CAPS_SPRITES) spr_on[n] = 0;
}

void caps_sprite_commit(void)
{
    uint8_t n, h, skip, mask;
    int16_t x, y;
    const uint8_t *data;

    while (caps_pm_req)                          /* the last commit is not shown yet; */
        ;                                        /* cancelling it could starve the screen */
    for (n = 0; n < A8CAPS_SPRITES; ++n) {
        caps_hpos[n] = 0;
        caps_len[n] = 0;
        data = shapes[spr_shape[n]];
        x = spr_x[n];
        y = spr_y[n];
        if (!spr_on[n] || !data || x <= -8 || x >= 160 || y >= 192) continue;
        h = data[0] > A8CAPS_SHAPE_MAXH ? A8CAPS_SHAPE_MAXH : data[0];
        if (y <= -(int16_t)h) continue;
        skip = 0;
        if (y < 0) { skip = (uint8_t)-y; h -= skip; y = 0; }
        if (h > 192 - y) h = (uint8_t)(192 - y);
        mask = 0xFF;                             /* pixels left/right of the playfield */
        if (x < 0) mask = 0xFF >> (uint8_t)-x;
        else if (x > 152) mask = (uint8_t)(0xFF << (uint8_t)(x - 152));
        data += 1 + skip;
        caps_hpos[n] = (uint8_t)(PMG_X0 + x);
        caps_src_lo[n] = (uint8_t)(uint16_t)data;
        caps_src_hi[n] = (uint8_t)((uint16_t)data >> 8);
        caps_dst[n] = (uint8_t)(PMG_Y0 + y);
        caps_len[n] = h;
        caps_mask[n] = mask;
        caps_col[n] = spr_colour[n];
    }
    caps_pm_build();
    caps_pm_req = 1;
}

uint16_t caps_sprite_hits(void)
{
    uint8_t h;
    caps_lock = 1;                               /* GTIA keeps latching meanwhile */
    h = caps_hit_bits;
    caps_hit_bits = 0;
    caps_lock = 0;
    return h;
}

/* ------------------------------------------------------------ sound */

static uint8_t clamp_note(uint8_t note)
{
    return note < NOTE_LO ? NOTE_LO : note > NOTE_HI ? NOTE_HI : note;
}

void caps_note(uint8_t ch, uint8_t note, uint8_t vol)
{
    if (ch >= VOICES) return;
    fx_on[ch] = 0;
    if (!note) { snd_off(ch); return; }
    snd_tone(ch, snd_note_freq[clamp_note(note) - NOTE_LO], SND_PURE, vol > 15 ? 15 : vol);
}

void caps_sfx(uint8_t ch, uint8_t note, uint8_t timbre, uint8_t vol, uint8_t decay, int8_t sweep)
{
    uint8_t n;

    if (ch >= VOICES) return;
    if (vol > 15) vol = 15;
    n = clamp_note(note);
    fx_dist[ch] = timbre == CAPS_FX_NOISE ? SND_NOISE : timbre == CAPS_FX_BUZZ ? SND_BUZZ : SND_PURE;
    fx_vol[ch] = vol << 4;
    fx_decay[ch] = decay ? decay : 1;
    fx_pitch[ch] = (uint16_t)n << 3;
    fx_sweep[ch] = sweep;
    fx_on[ch] = 1;
    snd_tone(ch, snd_note_freq[n - NOTE_LO], fx_dist[ch], vol);
}

void caps_sound_tick(void)
{
    uint8_t ch;
    int16_t pitch;

    if (ticked == frame_count) return;
    ticked = frame_count;
    for (ch = 0; ch < VOICES; ++ch) {
        if (!fx_on[ch]) continue;
        if (fx_vol[ch] <= fx_decay[ch]) {
            fx_on[ch] = 0;
            snd_off(ch);
            continue;
        }
        fx_vol[ch] -= fx_decay[ch];
        pitch = (int16_t)fx_pitch[ch] + fx_sweep[ch];
        if (pitch < NOTE_LO * 8) pitch = NOTE_LO * 8;
        if (pitch > NOTE_HI * 8) pitch = NOTE_HI * 8;
        fx_pitch[ch] = (uint16_t)pitch;
        snd_tone(ch, snd_note_freq[(pitch >> 3) - NOTE_LO], fx_dist[ch], fx_vol[ch] >> 4);
    }
}

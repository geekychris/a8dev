/*
 * coretest - the shared 6502 core (sdk/vendor/retro-cores/6502) on the Atari's
 * 6502: mul.s (quarter-square multiplies, self-modifying code), fix88,
 * isqrt16/isqrt32, fix16 and vec3, each checked here against cc65's own long
 * arithmetic or an exact property, and mul16 timed against cc65's multiply.
 * The core's host tests check the C on the host; this runs the same code, and
 * the assembly, on the CPU.
 *
 * Log lines: "coretest: <what> n=<checks>" per group, then A8:DONE, or
 * A8:FAIL <what> at the first wrong result.
 */
#include <stdint.h>
#include "a8game.h"
#include "a8log.h"
#include "fix88.h"
#include "fix16.h"
#include "fixmath.h"
#include "vec3.h"

static uint16_t s = 0x1234;                 /* a local xorshift16: test inputs */
static uint16_t next(void)
{
    s ^= s << 7;
    s ^= s >> 9;
    s ^= s << 8;
    return s;
}

static void fail(const char *what)
{
    a8_log("coretest: wrong %s\n", what);
    a8_fail(what);
    for (;;) ;
}

#define N 400
#define TIMED 2000

/* the OS frame counter (RTCLOK, low two bytes) */
static uint16_t frames(void)
{
    uint8_t hi, lo;
    do {
        hi = *(volatile uint8_t *)0x13;
        lo = *(volatile uint8_t *)0x14;
    } while (hi != *(volatile uint8_t *)0x13);
    return ((uint16_t)hi << 8) | lo;
}

static volatile int16_t ta = -12345, tb = 23456;
static volatile int32_t sink;

/* The same loop twice: mul.s must be at least twice as fast as cc65's long
   multiply, loop overhead and screen DMA included. */
static void timing(void)
{
    uint16_t i, t0, fast, slow;

    t0 = frames();
    for (i = 0; i < TIMED; ++i) sink = mul16(ta, tb);
    fast = frames() - t0;
    if (sink != (int32_t)-12345L * 23456L) fail("timed mul16");

    t0 = frames();
    for (i = 0; i < TIMED; ++i) sink = (int32_t)ta * tb;
    slow = frames() - t0;

    a8_log("coretest: timing n=%u mul16=%u cc65=%u frames\n", TIMED, fast, slow);
    if (fast * 2 > slow) fail("mul16 speed");
}

int main(void)
{
    uint16_t i;
    a8_log("coretest: start\n");

    /* mul.s against cc65's 32-bit multiply */
    for (i = 0; i < N; ++i) {
        uint16_t a = next(), b = next();
        int32_t p = (int32_t)(int16_t)a * (int16_t)b;
        if (mul8((uint8_t)a, (uint8_t)b) != (uint16_t)((uint8_t)a * (uint16_t)(uint8_t)b)) fail("mul8");
        if (mulu16(a, b) != (uint32_t)a * b) fail("mulu16");
        if (mul16((int16_t)a, (int16_t)b) != p) fail("mul16");
        if (mulq8((int16_t)a, (int16_t)b) != (int16_t)(p >> 8)) fail("mulq8");
        if (mulq14((int16_t)a, (int16_t)b) != (int16_t)(p >> 14)) fail("mulq14");
    }
    /* the edges */
    if (mulu16(0xFFFF, 0xFFFF) != 0xFFFE0001UL) fail("mulu16 max");
    if (mul16((int16_t)0x8000, (int16_t)0x8000) != 0x40000000L) fail("mul16 min");
    if (mul8(255, 255) != 65025u) fail("mul8 max");
    a8_log("coretest: mul n=%u\n", N * 5 + 3);

    /* 8.8 */
    for (i = 0; i < N; ++i) {
        int16_t a = (int16_t)next() >> 4, b = (int16_t)next() >> 4;
        if (fix_mul(a, b) != (fix8)(((int32_t)a * b) >> 8)) fail("fix_mul");
        if (b && fix_div(a, b) != (fix8)(((int32_t)a * 256) / b)) fail("fix_div");
    }
    if (fix_sin(0) != 0 || fix_sin(64) != 256 || fix_cos(0) != 256 || fix_sin(192) != -256) fail("fix_sin");
    if (fix_atan2(0, 10) != 0 || fix_atan2(10, 0) != 64 || fix_atan2(0, -10) != 128 || fix_atan2(-10, 0) != 192) fail("fix_atan2");
    a8_log("coretest: fix88 n=%u\n", N * 2 + 2);

    /* integer square roots: r*r <= v < (r+1)^2 */
    for (i = 0; i < N; ++i) {
        uint16_t v = next();
        uint32_t w = ((uint32_t)next() << 16) | next();
        uint16_t r = isqrt16(v);
        uint32_t q = isqrt32(w);
        if ((uint32_t)r * r > v || ((uint32_t)r + 1) * (r + 1) <= v) fail("isqrt16");
        if (q * q > w || (q + 1) * (q + 1) <= w) fail("isqrt32");
    }
    if (isqrt16(65535u) != 255 || isqrt32(0xFFFFFFFFUL) != 65535u) fail("isqrt max");
    a8_log("coretest: isqrt n=%u\n", N * 2 + 1);

    /* 16.16 (cc65 has no floats: 98304 = 1.5, 294912 = 4.5, 147456 = 2.25) */
    if (fmul(FROMI(3), 98304L) != 294912L) fail("fmul");
    if (fmul(-147456L, 262144L) != -589824L) fail("fmul neg");
    if (fdiv(FROMI(9), FROMI(4)) != 147456L) fail("fdiv");
    if (fsqrt(FROMI(144)) != FROMI(12)) fail("fsqrt");
    for (i = 0; i < N; ++i) {
        int16_t a = (int16_t)next() >> 2, b = (int16_t)next() >> 2;   /* |a*b| < 2^15: exact */
        if (fmul(FROMI(a), FROMI(b) >> 8) != ((fix)((int32_t)a * b) << 8)) fail("fmul sweep");
    }
    a8_log("coretest: fix16 n=%u\n", N + 4);

    /* Q14 vectors */
    {
        vec3 x, y, z, r;
        v3_set(&x, V3_ONE, 0, 0);
        v3_set(&y, 0, V3_ONE, 0);
        v3_cross(&z, &x, &y);
        if (z.x != 0 || z.y != 0 || z.z != V3_ONE) fail("v3_cross");
        if (v3_dot(&x, &y) != 0 || v3_dot(&x, &x) != V3_ONE) fail("v3_dot");
        v3_set(&r, 300, 0, -400);
        v3_norm(&r, &r);
        if (r.x < 9822 || r.x > 9838 || r.y != 0 || r.z < -13115 || r.z > -13099) fail("v3_norm");
    }
    a8_log("coretest: vec3 n=4\n");

    timing();

    a8_log("coretest: ok\n");
    a8_done();
    for (;;) ;
}

/*
 * dbtest - a tiny program for the debugger and disassembler tests.
 *
 * A recursive C function (fact), a global counter, an asm JSR chain that
 * writes a table, and a frame loop. Logs "db: ready" once and
 * "db: frame n=N" every 8 frames. Used by tools/a8dev/tests/test_debugger.py,
 * the UI tests and the disassembler round trip; it is not a game.
 */
#include "a8game.h"
#include "a8gfx.h"
#include "a8log.h"

uint8_t counter;
uint8_t table[8];
uint16_t result;

extern void chain(void);      /* chain.s: chain -> chain_b -> chain_c writes table[] */

uint16_t fact(uint8_t n)
{
    if (n < 2)
        return 1;
    return n * fact(n - 1);
}

int main(void)
{
    gfx_init(GFX_TEXT, 0);
    text_print_at(2, 1, "DBTEST");
    frame_init();
    a8_log("db: ready\n");
    for (;;) {
        frame_wait();
        ++counter;
        result = fact(5);
        chain();
        if ((counter & 7) == 0)
            a8_log("db: frame n=%u result=%u\n", counter, result);
    }
}

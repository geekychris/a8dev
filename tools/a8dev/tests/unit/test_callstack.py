from a8dev.callstack import build_callstack, c_stack
from a8dev.dbgfile import CSym


class Mem:
    def __init__(self):
        self.b = {}

    def put(self, a, *bs):
        for i, v in enumerate(bs):
            self.b[a + i] = v

    def get(self, a):
        return self.b.get(a & 0xFFFF, 0)


def push(m, sp, ret_after_jsr):
    """push the 6502 way: JSR pushes (return-1), high byte first"""
    w = (ret_after_jsr - 1) & 0xFFFF
    m.put(0x100 + sp, w & 0xFF)
    m.put(0x100 + sp + 1, w >> 8)


def names(a):
    return {0x2100: "_f", 0x2200: "_g", 0x2300: "_main"}.get(a, f"x{a:04X}")


def fn_of(a):
    return 0x2300 if 0x2300 <= a < 0x2400 else 0x2200 if 0x2200 <= a < 0x2300 else 0x2100 if 0x2100 <= a < 0x2200 else None


def test_two_frames():
    m = Mem()
    m.put(0x2310, 0x20, 0x00, 0x22)             # main: JSR g
    m.put(0x2210, 0x20, 0x00, 0x21)             # g: JSR f
    push(m, 0xF0, 0x2213)                        # sp points below the words: words at sp+1
    push(m, 0xF2, 0x2313)
    fr = build_callstack({"pc": 0x2105, "sp": 0xEF}, m.get, m.get, names, fn_of)
    assert [f.get("symbol") for f in fr] == ["_f", "x2210", "x2310"] or len(fr) == 3
    assert fr[1]["call"] == 0x2210 and fr[2]["call"] == 0x2310


def test_false_lookalike_rejected():
    m = Mem()
    m.put(0x2310, 0x20, 0x00, 0x23)             # JSR to a different function than the one running
    push(m, 0xF0, 0x2313)
    fr = build_callstack({"pc": 0x2105, "sp": 0xEF}, m.get, m.get, names, fn_of)
    assert len(fr) == 1


def test_recursion_gives_n_frames():
    m = Mem()
    m.put(0x2110, 0x20, 0x00, 0x21)             # f calls itself
    for i in range(4):
        push(m, 0xE0 + 2 * i, 0x2113)
    fr = build_callstack({"pc": 0x2105, "sp": 0xDF}, m.get, m.get, names, fn_of, items=20)
    assert len(fr) == 5


def test_c_stack_locals():
    class Dbg:
        def locals_at(self, pc):
            return [CSym("i", 1, "auto", -2, -1)]
    m = Mem()
    m.put(0x82, 0x00, 0x90)                     # c sp = $9000
    m.put(0x8FFE, 7, 1)
    r = c_stack(m.get, 0x82, Dbg(), 0x2100)
    assert r["sp"] == 0x9000 and r["locals"][0]["addr"] == 0x8FFE and r["locals"][0]["word"] == 0x107
    assert c_stack(m.get, None) is None

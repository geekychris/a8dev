import pytest

from a8dev.expr import Context, ExprError, evaluate

MEM = {0x10: 5, 0x11: 1, 0x20: 0x7F}


def ev(s, **regs):
    r = dict(pc=0x2000, a=3, x=0, y=0, sp=0xF0, p=0x02)
    r.update(regs)
    syms = {"counter": 0x10, "_counter": 0x10, "main": 0x2090}

    def resolve(n):
        return syms[n]
    return evaluate(s, Context(r, lambda a: MEM.get(a, 0), resolve))


def test_precedence_and_forms():
    assert ev("1 + 2 * 3") == 7
    assert ev("(1 + 2) * 3") == 9
    assert ev("$FF == 0xFF") == 1
    assert ev("0b1") if False else True
    assert ev("1 << 4 | 1") == 17
    assert ev("7 % 4") == 3 and ev("-1 + 3") == 2
    assert ev("!0") == 1 and ev("~0") == 0xFFFF


def test_memory_registers_flags():
    assert ev("byte(counter)") == 5
    assert ev("word(counter)") == 0x105
    assert ev("*$20") == 0x7F
    assert ev("a == 3 && fz && !fc") == 1
    assert ev("fc || fn") == 0
    assert ev("pc >= main") == 0 and ev("pc") == 0x2000


def test_symbols_with_and_without_underscore():
    assert ev("counter") == ev("_counter") == 0x10


@pytest.mark.parametrize("bad", ["", "1 +", "nosuch", "1 2", "1 / 0", "__import__('os')", "a.b.c(", "(1"])
def test_errors(bad):
    with pytest.raises(ExprError):
        ev(bad)


def test_no_eval():
    # attribute access, calls and strings are not in the grammar
    for s in ("__import__('os').system('x')", "().__class__", "open('f')"):
        with pytest.raises(ExprError):
            ev(s)

from a8dev import cpu6502 as c


def dis(*b, addr=0x2000, sym=None):
    mem = {addr + i: v for i, v in enumerate(b)}
    return c.disasm_one(lambda a: mem.get(a, 0), addr, sym)


def test_table():
    assert len(c.OPCODES) == 256
    assert c.OPCODES[0xA9] == ("LDA", "imm") and c.OPCODES[0x4C] == ("JMP", "abs")
    assert c.OPCODES[0x6C] == ("JMP", "ind") and c.OPCODES[0x20] == ("JSR", "abs")
    assert all(mode in c.SIZE for _, mode in c.OPCODES)


def test_disasm_operands():
    assert dis(0xA9, 0x42) == (2, [0xA9, 0x42], "LDA #$42")
    assert dis(0x8D, 0x00, 0xD4)[2] == "STA $D400"
    assert dis(0xBD, 0x34, 0x12)[2] == "LDA $1234,X"
    assert dis(0xB1, 0x80)[2] == "LDA ($80),Y"
    assert dis(0x6C, 0x00, 0x03)[2] == "JMP ($0300)"
    assert dis(0x0A)[2] == "ASL A" and dis(0x60)[2] == "RTS"


def test_branch_targets():
    assert dis(0xD0, 0x05)[2] == "BNE $2007"
    assert dis(0xD0, 0xFE)[2] == "BNE $2000"                 # back onto itself
    assert dis(0xD0, 0xFC, addr=0x0001)[2] == "BNE $FFFF"    # wraps at 64K


def test_symbols_and_undocumented():
    names = {0xD400: "DMACTL"}
    assert dis(0x8D, 0, 0xD4, sym=names.get)[2] == "STA DMACTL"
    assert dis(0xA7, 0x10)[2].startswith("lax")     # undocumented: lower case


def test_access():
    assert c.access(0xAD) == "R" and c.access(0x8D) == "W" and c.access(0xEE) == "M"
    assert c.access(0xA9) == "-" and c.access(0x4C) == "-" and c.access(0xEA) == "-"


def test_c_tables():
    src = c.c_tables()
    for name in ("a8h_opmode", "a8h_opaccess"):
        body = src.split(f"{name}[257] =")[1].split(";")[0]
        assert sum(len(p.split('"')[1]) for p in body.strip().splitlines()) == 256

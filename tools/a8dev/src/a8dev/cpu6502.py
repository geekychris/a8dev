"""6502 opcode table (NMOS, with the undocumented opcodes) and a disassembler."""

_ROWS = """
BRK imp|ORA izx|JAM imp|SLO izx|NOP zp|ORA zp|ASL zp|SLO zp|PHP imp|ORA imm|ASL acc|ANC imm|NOP abs|ORA abs|ASL abs|SLO abs
BPL rel|ORA izy|JAM imp|SLO izy|NOP zpx|ORA zpx|ASL zpx|SLO zpx|CLC imp|ORA aby|NOP imp|SLO aby|NOP abx|ORA abx|ASL abx|SLO abx
JSR abs|AND izx|JAM imp|RLA izx|BIT zp|AND zp|ROL zp|RLA zp|PLP imp|AND imm|ROL acc|ANC imm|BIT abs|AND abs|ROL abs|RLA abs
BMI rel|AND izy|JAM imp|RLA izy|NOP zpx|AND zpx|ROL zpx|RLA zpx|SEC imp|AND aby|NOP imp|RLA aby|NOP abx|AND abx|ROL abx|RLA abx
RTI imp|EOR izx|JAM imp|SRE izx|NOP zp|EOR zp|LSR zp|SRE zp|PHA imp|EOR imm|LSR acc|ALR imm|JMP abs|EOR abs|LSR abs|SRE abs
BVC rel|EOR izy|JAM imp|SRE izy|NOP zpx|EOR zpx|LSR zpx|SRE zpx|CLI imp|EOR aby|NOP imp|SRE aby|NOP abx|EOR abx|LSR abx|SRE abx
RTS imp|ADC izx|JAM imp|RRA izx|NOP zp|ADC zp|ROR zp|RRA zp|PLA imp|ADC imm|ROR acc|ARR imm|JMP ind|ADC abs|ROR abs|RRA abs
BVS rel|ADC izy|JAM imp|RRA izy|NOP zpx|ADC zpx|ROR zpx|RRA zpx|SEI imp|ADC aby|NOP imp|RRA aby|NOP abx|ADC abx|ROR abx|RRA abx
NOP imm|STA izx|NOP imm|SAX izx|STY zp|STA zp|STX zp|SAX zp|DEY imp|NOP imm|TXA imp|XAA imm|STY abs|STA abs|STX abs|SAX abs
BCC rel|STA izy|JAM imp|AHX izy|STY zpx|STA zpx|STX zpy|SAX zpy|TYA imp|STA aby|TXS imp|TAS aby|SHY abx|STA abx|SHX aby|AHX aby
LDY imm|LDA izx|LDX imm|LAX izx|LDY zp|LDA zp|LDX zp|LAX zp|TAY imp|LDA imm|TAX imp|LAX imm|LDY abs|LDA abs|LDX abs|LAX abs
BCS rel|LDA izy|JAM imp|LAX izy|LDY zpx|LDA zpx|LDX zpy|LAX zpy|CLV imp|LDA aby|TSX imp|LAS aby|LDY abx|LDA abx|LDX aby|LAX aby
CPY imm|CMP izx|NOP imm|DCP izx|CPY zp|CMP zp|DEC zp|DCP zp|INY imp|CMP imm|DEX imp|AXS imm|CPY abs|CMP abs|DEC abs|DCP abs
BNE rel|CMP izy|JAM imp|DCP izy|NOP zpx|CMP zpx|DEC zpx|DCP zpx|CLD imp|CMP aby|NOP imp|DCP aby|NOP abx|CMP abx|DEC abx|DCP abx
CPX imm|SBC izx|NOP imm|ISC izx|CPX zp|SBC zp|INC zp|ISC zp|INX imp|SBC imm|NOP imp|SBC imm|CPX abs|SBC abs|INC abs|ISC abs
BEQ rel|SBC izy|JAM imp|ISC izy|NOP zpx|SBC zpx|INC zpx|ISC zpx|SED imp|SBC aby|NOP imp|ISC aby|NOP abx|SBC abx|INC abx|ISC abx
"""

OPCODES = []          # index = opcode: (mnemonic, mode)
for _row in _ROWS.strip().splitlines():
    for _cell in _row.split("|"):
        _m, _mode = _cell.split()
        OPCODES.append((_m, _mode))
assert len(OPCODES) == 256

SIZE = {"imp": 1, "acc": 1, "imm": 2, "zp": 2, "zpx": 2, "zpy": 2, "izx": 2, "izy": 2,
        "rel": 2, "abs": 3, "abx": 3, "aby": 3, "ind": 3}

DOCUMENTED = {"ADC", "AND", "ASL", "BCC", "BCS", "BEQ", "BIT", "BMI", "BNE", "BPL", "BRK",
              "BVC", "BVS", "CLC", "CLD", "CLI", "CLV", "CMP", "CPX", "CPY", "DEC", "DEX",
              "DEY", "EOR", "INC", "INX", "INY", "JMP", "JSR", "LDA", "LDX", "LDY", "LSR",
              "NOP", "ORA", "PHA", "PHP", "PLA", "PLP", "ROL", "ROR", "RTI", "RTS", "SBC",
              "SEC", "SED", "SEI", "STA", "STX", "STY", "TAX", "TAY", "TSX", "TXA", "TXS", "TYA"}

READS = {"ORA", "AND", "EOR", "ADC", "SBC", "CMP", "CPX", "CPY", "BIT", "LDA", "LDX", "LDY",
         "LAX", "LAS", "NOP"}
WRITES = {"STA", "STX", "STY", "SAX", "AHX", "TAS", "SHY", "SHX"}
RMW = {"ASL", "LSR", "ROL", "ROR", "INC", "DEC", "SLO", "RLA", "SRE", "RRA", "DCP", "ISC"}


def access(op):
    """'R', 'W', 'M' (read-modify-write) or '-' for a data access through the operand."""
    m, mode = OPCODES[op]
    if mode in ("imp", "acc", "imm", "rel") or m in ("JMP", "JSR"):
        return "-"
    if m in WRITES:
        return "W"
    if m in RMW:
        return "M"
    if m in READS:
        return "R"
    return "-"


# The 151 canonical official opcodes: the documented mnemonic, not the $EB SBC duplicate and
# NOP only as $EA. Anything else is undocumented and exported as .byte by the disassembler.
OFFICIAL = frozenset(op for op, (m, _) in enumerate(OPCODES)
                     if m in DOCUMENTED and op != 0xEB and (m != "NOP" or op == 0xEA))
assert len(OFFICIAL) == 151


def operand_info(op, addr, bytes_):
    """What an instruction's operand refers to: (kind, target, access).

    kind: 'jsr' | 'jmp' | 'branch' | 'mem' (a data access through the operand) | None;
    target: 16-bit address (the base address for indexed modes) or None;
    access: 'R' | 'W' | 'M' | '-'. JMP (ind) reads its pointer: ('mem', ptr, 'R').
    """
    m, mode = OPCODES[op]
    if mode in ("imp", "acc", "imm"):
        return None, None, "-"
    lo = bytes_[1] if len(bytes_) > 1 else 0
    if mode == "rel":
        return "branch", (addr + 2 + (lo - 256 if lo >= 128 else lo)) & 0xFFFF, "-"
    if mode in ("zp", "zpx", "zpy", "izx", "izy"):
        word = lo
    else:
        word = lo | ((bytes_[2] if len(bytes_) > 2 else 0) << 8)
    if m == "JSR":
        return "jsr", word, "-"
    if m == "JMP" and mode == "abs":
        return "jmp", word, "-"
    if mode == "ind":
        return "mem", word, "R"
    return "mem", word, access(op)


def disasm_one(read, addr, sym=None):
    """Disassemble one instruction. read(addr) -> byte; sym(addr) -> name or None.
    Returns (size, bytes list, text)."""
    op = read(addr)
    m, mode = OPCODES[op]
    n = SIZE[mode]
    b = [read((addr + i) & 0xFFFF) for i in range(n)]
    lo = b[1] if n > 1 else 0
    word = lo | (b[2] << 8) if n > 2 else lo

    def name(v, digits):
        s = sym(v) if sym else None
        return s if s else ("$%0*X" % (digits, v))

    if mode in ("imp",):
        arg = ""
    elif mode == "acc":
        arg = "A"
    elif mode == "imm":
        arg = "#$%02X" % lo
    elif mode == "zp":
        arg = name(lo, 2)
    elif mode == "zpx":
        arg = name(lo, 2) + ",X"
    elif mode == "zpy":
        arg = name(lo, 2) + ",Y"
    elif mode == "izx":
        arg = "(%s,X)" % name(lo, 2)
    elif mode == "izy":
        arg = "(%s),Y" % name(lo, 2)
    elif mode == "rel":
        tgt = (addr + 2 + (lo - 256 if lo >= 128 else lo)) & 0xFFFF
        arg = name(tgt, 4)
    elif mode == "abs":
        arg = name(word, 4)
    elif mode == "abx":
        arg = name(word, 4) + ",X"
    elif mode == "aby":
        arg = name(word, 4) + ",Y"
    else:  # ind
        arg = "(%s)" % name(word, 4)
    text = m if m in DOCUMENTED else m.lower()
    return n, b, (text + " " + arg).rstrip()


def c_tables():
    """C source for a8h.c's watchpoint decoder (mode and access per opcode)."""
    code = {"imp": "i", "acc": "i", "imm": "#", "zp": "z", "zpx": "x", "zpy": "y", "abs": "a",
            "abx": "X", "aby": "Y", "ind": "n", "izx": "p", "izy": "q", "rel": "r"}
    modes = "".join(code[OPCODES[i][1]] for i in range(256))
    acc = "".join(access(i) for i in range(256))
    out = []
    for nm, s in (("a8h_opmode", modes), ("a8h_opaccess", acc)):
        out.append("static const char %s[257] =" % nm)
        for i in range(0, 256, 64):
            out.append('\t"%s"' % s[i:i + 64])
        out[-1] += ";"
    return "\n".join(out)


if __name__ == "__main__":
    print(c_tables())

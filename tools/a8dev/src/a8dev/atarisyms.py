"""Built-in names for Atari 8-bit addresses: hardware registers, OS shadows and vectors, CIO/SIO entries.

The chip registers have different meanings when read and written (``$D01F`` is CONSOL either way, but
``$D000`` is HPOSP0 written and M0PF read), so ``name_of(addr, access)`` takes the access kind:
``'R'``, ``'W'`` or ``'M'`` (read-modify-write, which reads then writes: the write name is used).
Only exact register addresses are named; mirrors of the chips stay numeric.
"""
from __future__ import annotations

# ---- page 0 / 2 / 3 OS variables (a useful subset: what games touch)
OS_VARS = {
    0x0000: "LINZBS", 0x0008: "WARMST", 0x0009: "BOOT", 0x000A: "DOSVEC", 0x000C: "DOSINI",
    0x0012: "RTCLOK", 0x0013: "RTCLOK1", 0x0014: "RTCLOK2", 0x004D: "ATRACT", 0x004E: "DRKMSK",
    0x004F: "COLRSH", 0x0058: "SAVMSC", 0x0059: "SAVMSC_H", 0x0200: "VDSLST", 0x0201: "VDSLST_H",
    0x0202: "VPRCED", 0x0204: "VINTER", 0x0206: "VBREAK", 0x0208: "VKEYBD", 0x020A: "VSERIN",
    0x020C: "VSEROR", 0x020E: "VSEROC", 0x0210: "VTIMR1", 0x0212: "VTIMR2", 0x0214: "VTIMR4",
    0x0216: "VIMIRQ", 0x0218: "CDTMV1", 0x021A: "CDTMV2", 0x021C: "CDTMV3", 0x021E: "CDTMV4",
    0x0220: "CDTMV5", 0x0222: "VVBLKI", 0x0224: "VVBLKD", 0x0226: "CDTMA1", 0x0228: "CDTMA2",
    0x022A: "CDTMF3", 0x022B: "SRTIMR", 0x022C: "CDTMF4", 0x022D: "INTEMP", 0x022E: "CDTMF5",
    0x022F: "SDMCTL", 0x0230: "SDLSTL", 0x0231: "SDLSTH", 0x0232: "SSKCTL", 0x026F: "GPRIOR",
    0x0270: "PADDL0", 0x0278: "STICK0", 0x0279: "STICK1", 0x027A: "STICK2", 0x027B: "STICK3",
    0x027C: "PTRIG0", 0x0284: "STRIG0", 0x0285: "STRIG1", 0x02C0: "PCOLR0", 0x02C1: "PCOLR1",
    0x02C2: "PCOLR2", 0x02C3: "PCOLR3", 0x02C4: "COLOR0", 0x02C5: "COLOR1", 0x02C6: "COLOR2",
    0x02C7: "COLOR3", 0x02C8: "COLOR4", 0x02E0: "RUNAD", 0x02E2: "INITAD", 0x02E5: "MEMTOP",
    0x02E7: "MEMLO", 0x02F0: "CRSINH", 0x02F3: "CHACT", 0x02F4: "CHBAS", 0x02FC: "CH",
    0x0300: "DDEVIC", 0x0301: "DUNIT", 0x0302: "DCOMND", 0x0303: "DSTATS", 0x0304: "DBUFLO",
    0x0306: "DTIMLO", 0x0308: "DBYTLO", 0x030A: "DAUX1", 0x030B: "DAUX2", 0x0340: "IOCB0",
}

# ---- OS entry points (the jump table at $E450 and friends)
OS_ENTRY = {
    0xE400: "EDITRV", 0xE410: "SCRENV", 0xE420: "KEYBDV", 0xE430: "PRINTV", 0xE440: "CASETV",
    0xE450: "DISKIV", 0xE453: "DSKINV", 0xE456: "CIOV", 0xE459: "SIOV", 0xE45C: "SETVBV",
    0xE45F: "SYSVBV", 0xE462: "XITVBV", 0xE465: "SIOINV", 0xE468: "SENDEV", 0xE46B: "INTINV",
    0xE46E: "CIOINV", 0xE471: "BLKBDV", 0xE474: "WARMSV", 0xE477: "COLDSV", 0xE47A: "RBLOKV",
    0xE47D: "CSOPIV", 0xE480: "VCTABL",
}

# ---- hardware: (write name, read name)
GTIA = {
    0xD000: ("HPOSP0", "M0PF"), 0xD001: ("HPOSP1", "M1PF"), 0xD002: ("HPOSP2", "M2PF"), 0xD003: ("HPOSP3", "M3PF"),
    0xD004: ("HPOSM0", "P0PF"), 0xD005: ("HPOSM1", "P1PF"), 0xD006: ("HPOSM2", "P2PF"), 0xD007: ("HPOSM3", "P3PF"),
    0xD008: ("SIZEP0", "M0PL"), 0xD009: ("SIZEP1", "M1PL"), 0xD00A: ("SIZEP2", "M2PL"), 0xD00B: ("SIZEP3", "M3PL"),
    0xD00C: ("SIZEM", "P0PL"), 0xD00D: ("GRAFP0", "P1PL"), 0xD00E: ("GRAFP1", "P2PL"), 0xD00F: ("GRAFP2", "P3PL"),
    0xD010: ("GRAFP3", "TRIG0"), 0xD011: ("GRAFM", "TRIG1"), 0xD012: ("COLPM0", "TRIG2"), 0xD013: ("COLPM1", "TRIG3"),
    0xD014: ("COLPM2", "PAL"), 0xD015: ("COLPM3", None), 0xD016: ("COLPF0", None), 0xD017: ("COLPF1", None),
    0xD018: ("COLPF2", None), 0xD019: ("COLPF3", None), 0xD01A: ("COLBK", None), 0xD01B: ("PRIOR", None),
    0xD01C: ("VDELAY", None), 0xD01D: ("GRACTL", None), 0xD01E: ("HITCLR", None), 0xD01F: ("CONSOL", "CONSOL"),
}
POKEY = {
    0xD200: ("AUDF1", "POT0"), 0xD201: ("AUDC1", "POT1"), 0xD202: ("AUDF2", "POT2"), 0xD203: ("AUDC2", "POT3"),
    0xD204: ("AUDF3", "POT4"), 0xD205: ("AUDC3", "POT5"), 0xD206: ("AUDF4", "POT6"), 0xD207: ("AUDC4", "POT7"),
    0xD208: ("AUDCTL", "ALLPOT"), 0xD209: ("STIMER", "KBCODE"), 0xD20A: ("SKRES", "RANDOM"),
    0xD20B: ("POTGO", None), 0xD20D: ("SEROUT", "SERIN"), 0xD20E: ("IRQEN", "IRQST"), 0xD20F: ("SKCTL", "SKSTAT"),
}
PIA = {0xD300: ("PORTA", "PORTA"), 0xD301: ("PORTB", "PORTB"), 0xD302: ("PACTL", "PACTL"), 0xD303: ("PBCTL", "PBCTL")}
ANTIC = {
    0xD400: ("DMACTL", None), 0xD401: ("CHACTL", None), 0xD402: ("DLISTL", None), 0xD403: ("DLISTH", None),
    0xD404: ("HSCROL", None), 0xD405: ("VSCROL", None), 0xD407: ("PMBASE", None), 0xD409: ("CHBASE", None),
    0xD40A: ("WSYNC", None), 0xD40B: (None, "VCOUNT"), 0xD40C: (None, "PENH"), 0xD40D: (None, "PENV"),
    0xD40E: ("NMIEN", None), 0xD40F: ("NMIRES", "NMIST"),
}
HARDWARE: dict[int, tuple[str | None, str | None]] = {**GTIA, **POKEY, **PIA, **ANTIC}

# the harness' own ports (sdk/include/a8log.h): not Atari hardware
HARNESS = {0xD1F0: "A8_LOG", 0xD1F1: "A8_SIGNAL"}


def name_of(addr: int, access: str = "R") -> str | None:
    """Built-in name for an address, or None. ``access``: R, W or M (read-modify-write)."""
    hw = HARDWARE.get(addr)
    if hw:
        w, r = hw
        n = w if access in ("W", "M") else r
        if n is None:
            n = w or r                      # a register with one direction only: name it either way
        return n
    return HARNESS.get(addr) or OS_ENTRY.get(addr) or OS_VARS.get(addr)


def all_names() -> dict[int, list[str]]:
    out: dict[int, list[str]] = {}
    for a, (w, r) in HARDWARE.items():
        out[a] = [n for n in dict.fromkeys((w, r)) if n]
    for d in (HARNESS, OS_ENTRY, OS_VARS):
        for a, n in d.items():
            out.setdefault(a, []).append(n)
    return out

"""Decoders for the Atari's custom chips: what the registers *mean*.

Pure functions over the harness' ``hw`` dictionary (``Emulator.hw()``: the
values last written to ANTIC / GTIA / POKEY / PIA) and a ``read(addr, n)``
callable for RAM. Used by the /debug page and the ``hw_inspect`` command.
"""
from __future__ import annotations

# scan lines and ANTIC mode names ("map" modes are bitmap modes)
_MODES = {
    0x2: ("text 40x8", 8, "text"), 0x3: ("text 40x10", 10, "text"), 0x4: ("text 40x8 4-colour", 8, "text"),
    0x5: ("text 40x16 4-colour", 16, "text"), 0x6: ("text 20x8 5-colour", 8, "text"),
    0x7: ("text 20x16 5-colour", 16, "text"), 0x8: ("map 40x8 4-colour", 8, "map"),
    0x9: ("map 80x4 2-colour", 4, "map"), 0xA: ("map 80x4 4-colour", 4, "map"),
    0xB: ("map 160x2 2-colour", 2, "map"), 0xC: ("map 160x1 2-colour", 1, "map"),
    0xD: ("map 160x2 4-colour", 2, "map"), 0xE: ("map 160x1 4-colour", 1, "map"),
    0xF: ("map 320x1 2-colour", 1, "map"),
}
# bytes of screen data per line at normal playfield width
_BYTES = {0x2: 40, 0x3: 40, 0x4: 40, 0x5: 40, 0x6: 20, 0x7: 20, 0x8: 10, 0x9: 10, 0xA: 20, 0xB: 20,
          0xC: 20, 0xD: 40, 0xE: 40, 0xF: 40}
_WIDTH = {0: "off", 1: "narrow", 2: "normal", 3: "wide"}
_SIZE = {0: "1x", 1: "2x", 2: "1x", 3: "4x"}
_GTIA_MODES = {0: "normal", 1: "GTIA mode 9 (16 luminances)", 2: "GTIA mode 10 (9 colours)",
               3: "GTIA mode 11 (16 hues)"}


def decode_dmactl(v: int) -> dict:
    return {"value": v, "playfield": _WIDTH[v & 3], "missile_dma": bool(v & 4), "player_dma": bool(v & 8),
            "pm_resolution": "single line" if v & 16 else "double line", "display_list_dma": bool(v & 32)}


def decode_display_list(read, start: int, limit: int = 256) -> dict:
    """Walk the display list at ``start``. Stops at a JVB, a jump back into the list,
    ``limit`` instructions, or when it would leave the 64K space."""
    ents: list[dict] = []
    a = start & 0xFFFF
    seen = set()
    scan = 0
    end = "limit"
    while len(ents) < limit:
        if a in seen:
            end = "loop"
            break
        seen.add(a)
        b = read(a, 1)[0]
        lo, dli, lms = b & 15, bool(b & 0x80), bool(b & 0x40)
        e = {"addr": a, "byte": b, "dli": dli}
        if lo == 0:
            n = ((b >> 4) & 7) + 1
            e.update(kind="blank", lines=n)
            scan += n
            a = (a + 1) & 0xFFFF
        elif lo == 1:
            t = read(a + 1, 2)
            tgt = t[0] | t[1] << 8
            e.update(kind="jvb" if lms else "jmp", target=tgt, lines=0)
            ents.append(e)
            if lms:
                end = "jvb"
                break
            a = tgt
            continue
        else:
            name, h, cls = _MODES[lo]
            e.update(kind="mode", mode=lo, name=name, lines=h, hscroll=bool(b & 0x10), vscroll=bool(b & 0x20),
                     bytes=_BYTES[lo])
            n = 1
            if lms:
                t = read(a + 1, 2)
                e["lms"] = t[0] | t[1] << 8
                n = 3
            scan += h
            a = (a + n) & 0xFFFF
        e["scanline"] = scan - e.get("lines", 0)
        ents.append(e)
    return {"start": start, "entries": ents, "scanlines": scan, "end": end,
            "dli_count": sum(1 for x in ents if x["dli"])}


def decode_gtia(g: dict) -> dict:
    prior = g["prior"]
    sizes = [_SIZE[v & 3] for v in g["sizep"]]
    ms = g["sizem"]
    return {
        "players": [{"n": i, "x": g["hposp"][i], "size": sizes[i], "graphics": g["grafp"][i],
                     "colour": g["colpm"][i]} for i in range(4)],
        "missiles": [{"n": i, "x": g["hposm"][i], "size": _SIZE[(ms >> (2 * i)) & 3],
                      "graphics": (g["grafm"] >> (2 * i)) & 3} for i in range(4)],
        "playfield_colours": g["colpf"], "background": g["colbk"],
        "priority": prior & 15, "fifth_player": bool(prior & 16), "multicolour_players": bool(prior & 32),
        "mode": _GTIA_MODES[(prior >> 6) & 3], "prior": prior, "vdelay": g["vdelay"],
        "gractl": g["gractl"], "players_dma_latched": bool(g["gractl"] & 2),
        "triggers": g["trig"], "consol": g["consol"],
    }


def _hz(clk: float, div: float) -> float:
    return clk / (2.0 * div)


def decode_pokey(p: dict, tv: str = "pal") -> dict:
    cpu = 1773447.0 if tv == "pal" else 1789772.5
    audctl = p["audctl"]
    base = cpu / (114 if audctl & 1 else 28)       # 15 kHz or 64 kHz tick
    fast = [bool(audctl & 0x40), False, bool(audctl & 0x20), False]   # channels 1 and 3 at the CPU clock
    join12, join34 = bool(audctl & 0x10), bool(audctl & 0x08)
    f, c = p["audf"], p["audc"]
    chans = []
    for i in range(4):
        vol = c[i] & 15
        ch = {"n": i + 1, "audf": f[i], "audc": c[i], "volume": vol,
              "force_volume": bool(c[i] & 0x10), "distortion": (c[i] >> 5) & 7}
        hz = None
        if (i == 0 and join12) or (i == 2 and join34):
            n = f[i] | f[i + 1] << 8
            ch["linked_with"] = i + 2
            hz = _hz(cpu, n + 7) if fast[i] else _hz(base, n + 1)
        elif (i == 1 and join12) or (i == 3 and join34):
            ch["linked_with"] = i
            hz = None                              # the high byte of a 16-bit channel
            ch["hz"] = None
        else:
            hz = _hz(cpu, f[i] + 4) if fast[i] else _hz(base, f[i] + 1)
        ch["hz"] = None if hz is None else round(hz, 2)
        ch["silent"] = vol == 0
        chans.append(ch)
    return {"channels": chans, "audctl": audctl,
            "clock": "15 kHz" if audctl & 1 else "64 kHz",
            "highpass_1_3": bool(audctl & 2), "highpass_2_4": bool(audctl & 4),
            "poly9": bool(audctl & 0x80), "skctl": p["skctl"], "irqen": p["irqen"]}


def decode_pia(h: dict, machine: str = "130xe") -> dict:
    pia, mem = h["pia"], h["mem"]
    portb = pia["portb"] | pia["portb_mask"]
    xl = machine not in ("800", "400")
    out = {"porta": pia["porta"], "portb": portb, "machine": machine}
    if not xl:
        out["text"] = "400/800: no banking"
        return out
    banks = mem.get("xe_banks", 0)
    out.update(os_rom=bool(portb & 1), basic=not (portb & 2), selftest=bool(mem.get("selftest")),
               cpu_bank=None if not banks or portb & 0x10 else (portb >> 2) & 3,
               antic_bank=None if not banks or portb & 0x20 else (portb >> 2) & 3,
               ram_kb=mem.get("ram_kb"))
    bits = ["OS ROM " + ("on" if out["os_rom"] else "off (RAM)"), "BASIC " + ("on" if out["basic"] else "off")]
    if banks:
        bits.append("CPU bank " + (str(out["cpu_bank"]) if out["cpu_bank"] is not None else "main"))
        bits.append("ANTIC bank " + (str(out["antic_bank"]) if out["antic_bank"] is not None else "main"))
    out["text"] = ", ".join(bits)
    return out


def inspect_all(hw: dict, read, machine: str = "130xe", tv: str = "pal") -> dict:
    """Everything the page shows for the custom chips."""
    a = hw["antic"]
    res = {"antic": {**a, "dmactl_decoded": decode_dmactl(a["dmactl"]),
                     "chbase_addr": a["chbase"] << 8, "pmbase_addr": a["pmbase"] << 8,
                     "display_list": decode_display_list(read, a["dlist"]) if a["dmactl"] & 0x20 else None,
                     "dli_enabled": bool(a["nmien"] & 0x80), "vbi_enabled": bool(a["nmien"] & 0x40)},
           "gtia": decode_gtia(hw["gtia"]), "pokey": decode_pokey(hw["pokey"], tv),
           "pia": decode_pia(hw, machine)}
    return res

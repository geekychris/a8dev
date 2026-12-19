from a8dev import inspectors as I


def ram(blob: dict):
    def read(addr, n):
        return bytes(blob.get((addr + i) & 0xFFFF, 0) for i in range(n))
    return read


def test_display_list_decode():
    m = {}
    dl = 0x4000
    prog = [0x70, 0x70, 0x42, 0x00, 0xA0, 0x02, 0x82, 0x4F, 0x00, 0xB0, 0x0F, 0x41, 0x00, 0x40]
    for i, b in enumerate(prog):
        m[dl + i] = b
    d = I.decode_display_list(ram(m), dl)
    kinds = [(e["kind"], e.get("mode"), e.get("lms"), e["dli"]) for e in d["entries"]]
    assert kinds == [("blank", None, None, False), ("blank", None, None, False),
                     ("mode", 2, 0xA000, False), ("mode", 2, None, False), ("mode", 2, None, True),
                     ("mode", 15, 0xB000, False), ("mode", 15, None, False), ("jvb", None, None, False)]
    assert d["end"] == "jvb" and d["dli_count"] == 1
    assert d["scanlines"] == 8 * 2 + 8 * 3 + 1 * 2
    assert d["entries"][2]["scanline"] == 16 and d["entries"][2]["name"] == "text 40x8"
    assert d["entries"][-1]["target"] == 0x4000


def test_display_list_jump_loop_stops():
    m = {0x4000: 0x01, 0x4001: 0x00, 0x4002: 0x40}      # JMP to itself
    d = I.decode_display_list(ram(m), 0x4000)
    assert d["end"] == "loop"


def test_dmactl():
    d = I.decode_dmactl(0x3E)
    assert d["playfield"] == "normal" and d["missile_dma"] and d["player_dma"]
    assert d["pm_resolution"] == "single line" and d["display_list_dma"]
    assert I.decode_dmactl(0x21)["playfield"] == "narrow"
    assert I.decode_dmactl(0)["display_list_dma"] is False


def test_gtia():
    g = {"hposp": [10, 20, 30, 40], "hposm": [1, 2, 3, 4], "sizep": [0, 1, 3, 2], "sizem": 0b11100100,
         "grafp": [0xFF, 0, 0, 0], "grafm": 0b00000011, "colpm": [1, 2, 3, 4], "colpf": [5, 6, 7, 8],
         "colbk": 9, "prior": 0x41, "vdelay": 0, "gractl": 3, "trig": [1, 1, 1, 1], "consol": 7}
    d = I.decode_gtia(g)
    assert [p["size"] for p in d["players"]] == ["1x", "2x", "4x", "1x"]
    assert [m["size"] for m in d["missiles"]] == ["1x", "2x", "1x", "4x"]
    assert d["missiles"][0]["graphics"] == 3 and d["players"][2]["x"] == 30
    assert d["priority"] == 1 and d["mode"].startswith("GTIA mode 9") and not d["fifth_player"]
    assert I.decode_gtia({**g, "prior": 0x30})["fifth_player"] and I.decode_gtia({**g, "prior": 0x30})["multicolour_players"]


def test_pokey_frequency_volume():
    base = {"audf": [0, 0, 0, 0], "audc": [0xA8, 0x10, 0, 0], "audctl": 0, "kbcode": 0, "irqen": 0, "irqst": 0,
            "skstat": 0, "skctl": 3, "random": 0}
    p = I.decode_pokey({**base, "audf": [100, 0, 0, 0]}, "pal")
    c = p["channels"][0]
    assert c["volume"] == 8 and c["distortion"] == 5 and not c["silent"]
    assert abs(c["hz"] - 1773447 / 28 / 2 / 101) < 0.01
    assert p["channels"][1]["force_volume"] and p["channels"][2]["silent"]
    # 15 kHz clock
    p15 = I.decode_pokey({**base, "audf": [100, 0, 0, 0], "audctl": 1})
    assert abs(p15["channels"][0]["hz"] - 1773447 / 114 / 2 / 101) < 0.01 and p15["clock"] == "15 kHz"
    # 16-bit join of channels 1+2 at 1.79 MHz: ctl bits 4 and 6
    p16 = I.decode_pokey({**base, "audf": [0x34, 0x12, 0, 0], "audctl": 0x50})
    assert p16["channels"][0]["linked_with"] == 2
    assert abs(p16["channels"][0]["hz"] - 1773447 / 2 / (0x1234 + 7)) < 0.01
    assert p16["channels"][1]["hz"] is None
    # NTSC differs
    assert I.decode_pokey({**base, "audf": [100, 0, 0, 0]}, "ntsc")["channels"][0]["hz"] != c["hz"]


def test_pia_banks():
    h = {"pia": {"porta": 0, "portb": 0xFF, "portb_mask": 0}, "mem": {"ram_kb": 128, "xe_banks": 4, "selftest": 0}}
    d = I.decode_pia(h, "130xe")
    assert d["os_rom"] and not d["basic"] and d["cpu_bank"] is None
    h["pia"]["portb"] = 0b11111110 & ~0x10 & ~0x0C | 0x04    # OS off, CPU bank 1
    d = I.decode_pia(h, "130xe")
    assert not d["os_rom"] and d["cpu_bank"] == 1 and "CPU bank 1" in d["text"]
    assert I.decode_pia(h, "800")["text"].startswith("400/800")

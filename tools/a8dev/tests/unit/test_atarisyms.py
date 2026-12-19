from a8dev import atarisyms as S


def test_names_differ_on_read_and_write():
    assert S.name_of(0xD000, "W") == "HPOSP0" and S.name_of(0xD000, "R") == "M0PF"
    assert S.name_of(0xD010, "R") == "TRIG0" and S.name_of(0xD010, "W") == "GRAFP3"
    assert S.name_of(0xD20A, "R") == "RANDOM" and S.name_of(0xD20A, "W") == "SKRES"
    assert S.name_of(0xD40A, "W") == "WSYNC" and S.name_of(0xD40B, "R") == "VCOUNT"
    assert S.name_of(0xD40F, "R") == "NMIST" and S.name_of(0xD40F, "W") == "NMIRES"
    assert S.name_of(0xD01F, "R") == S.name_of(0xD01F, "W") == "CONSOL"


def test_read_modify_write_uses_the_write_name():
    assert S.name_of(0xD01B, "M") == "PRIOR"
    assert S.name_of(0xD000, "M") == "HPOSP0"


def test_one_directional_registers_are_named_either_way():
    assert S.name_of(0xD01B, "R") == "PRIOR"
    assert S.name_of(0xD40B, "W") == "VCOUNT"


def test_os_and_harness_names():
    assert S.name_of(0x022F) == "SDMCTL" and S.name_of(0xE456) == "CIOV" and S.name_of(0x02C4) == "COLOR0"
    assert S.name_of(0xD1F0) == "A8_LOG"
    assert S.name_of(0x1234) is None and S.name_of(0xD030) is None      # mirrors stay numeric


def test_no_duplicate_names_for_different_addresses():
    seen = {}
    for a, names in S.all_names().items():
        for n in names:
            assert seen.setdefault(n, a) == a or n in ("CONSOL",), (n, hex(a), hex(seen[n]))

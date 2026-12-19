import struct

import pytest

from a8dev import atr


def xex(payload=b"\x60", start=0x2000):
    return b"\xff\xff" + struct.pack("<HH", start, start + len(payload) - 1) + payload


def test_roundtrip(tmp_path):
    files = [("menu", xex(b"\xea" * 5)), ("game", xex(b"\x60" * 300, 0x3000))]
    path = tmp_path / "d.atr"
    entries = atr.make_disk(path, b"\x01" * 100, files)
    assert [e["title"] for e in entries] == ["menu", "game"]
    assert entries[0]["sector"] == atr.FIRST_FILE
    assert entries[1]["sector"] == atr.FIRST_FILE + 1      # 9 bytes fit one sector
    out = atr.read_directory(path)
    assert [e["title"] for e in out] == ["MENU", "GAME"]
    assert [e["length"] for e in out] == [len(f[1]) for f in files]
    assert [e["data"] for e in out] == [f[1] for f in files]


def test_image_is_at_least_a_standard_disk(tmp_path):
    p = tmp_path / "d.atr"
    atr.make_disk(p, b"", [("a", xex())])
    raw = p.read_bytes()
    assert raw[:2] == b"\x96\x02"
    assert len(raw) == 16 + 720 * atr.SECTOR
    assert atr.atr_header(720)[2:4] == struct.pack("<H", 720 * 8)


def test_picture_is_stored(tmp_path):
    p = tmp_path / "d.atr"
    pic = bytes(range(256)) * 4
    atr.make_disk(p, b"", [("menu", xex()), ("g", xex())], [pic])
    raw = p.read_bytes()[16:]
    off = (atr.PIC_SECTOR - 1) * atr.SECTOR
    assert raw[off:off + atr.PIC_BYTES] == pic


@pytest.mark.parametrize("data", [
    b"",                                        # no segments
    b"\xff\xff\x00\x20",                        # truncated header
    b"\xff\xff\x00\x20\xff\x1f",                # end before start
    b"\xff\xff\x00\x20\x04\x20\x01\x02",        # segment runs past the end
])
def test_check_xex_rejects(data):
    with pytest.raises(atr.AtrError):
        atr.check_xex(data)


def test_check_xex_accepts_multiple_segments():
    atr.check_xex(xex(b"\x01\x02") + struct.pack("<HH", 0x2E0, 0x2E1) + b"\x00\x20")


def test_limits(tmp_path):
    p = tmp_path / "d.atr"
    with pytest.raises(atr.AtrError):
        atr.make_disk(p, b"x" * (atr.BOOT_SECTORS * atr.SECTOR + 1), [])
    with pytest.raises(atr.AtrError):
        atr.make_disk(p, b"", [("a", xex())] * (atr.MAX_ENTRIES + 1))
    with pytest.raises(atr.AtrError):
        atr.make_disk(p, b"", [("a", b"bad")])
    with pytest.raises(atr.AtrError):
        atr.make_disk(p, b"", [("a", xex()), ("b", xex())], [b"short"])


def test_read_directory_rejects_non_atr(tmp_path):
    p = tmp_path / "x.atr"
    p.write_bytes(b"\0" * 64)
    with pytest.raises(atr.AtrError):
        atr.read_directory(p)

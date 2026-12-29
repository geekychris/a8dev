import os

import pytest

from a8dev import xex


def sample():
    return xex.make([(0x2E00, b"\x60" * 4), (0x2000, bytes(range(16)))], runad=0x2001)


def test_round_trip_is_byte_identical():
    d = sample()
    x = xex.parse(d)
    assert xex.write(x) == d
    assert [s.start for s in x.segments] == [0x2E00, 0x2000, 0x02E0]
    assert x.runad == 0x2001 and x.initads == []


def test_initad_and_runad_are_special_segments():
    d = xex.write([xex.Segment(0x2E00, b"\x60", True), xex.Segment(0x02E2, b"\x00\x2e"),
                   xex.Segment(0x2000, b"\xea\x60"), xex.Segment(0x02E0, b"\x00\x20")])
    x = xex.parse(d)
    assert x.initads == [0x2E00] and x.runad == 0x2000
    assert [s.start for s in x.loadable()] == [0x2E00, 0x2000]
    assert xex.write(x) == d


def test_header_markers_in_the_middle_are_preserved():
    d = b"\xff\xff\x00\x20\x01\x20\xaa\xbb" + b"\xff\xff\x00\x30\x00\x30\xcc" + b"\x00\x40\x00\x40\xdd"
    x = xex.parse(d)
    assert [s.header for s in x.segments] == [True, True, False]
    assert xex.write(x) == d


@pytest.mark.parametrize("bad", [b"", b"\x00\x00\x00\x20\x00\x20\x00", b"\xff\xff\x00\x20\x05\x20\x01",
                                 b"\xff\xff\x00\x20", b"\xff\xff\x10\x20\x00\x20\x00"])
def test_bad_files(bad):
    with pytest.raises(xex.XexError):
        xex.parse(bad)


def test_real_projects_round_trip():
    from pathlib import Path
    root = Path(__file__).resolve().parents[4] / "projects"
    found = 0
    for p in root.glob("*/build/*.xex"):
        d = p.read_bytes()
        assert xex.write(xex.parse(d)) == d, p
        found += 1
    if not found:
        if os.environ.get("REQUIRE_BUILT") == "1":
            pytest.fail("no built projects (REQUIRE_BUILT=1); build one with bin/a8-make -C projects/hello")
        pytest.skip("no built projects")

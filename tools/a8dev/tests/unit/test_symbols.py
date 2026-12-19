import pytest

from a8dev.symbols import Symbols

LBL = """al 002090 ._main
al 002000 ._start
al 002100 .@loop
al 000100 .__STACKSIZE__
al 002150 .L0012
"""
MAP = """Segment list:
-------------
Name                  Start     End    Size  Align
----------------------------------------------------
CODE                  002000  0020FF  000100  00001

Exports list by name:
---------------------
_helper                   002200 RLA    _other                    002210 RLA
__SIZE__                  000010 REA

Exports list by value:
"""


@pytest.fixture
def syms(tmp_path):
    (tmp_path / "p.lbl").write_text(LBL)
    (tmp_path / "p.map").write_text(MAP)
    return Symbols.load(tmp_path / "p.xex")


def test_parse(syms):
    assert syms.lookup("main") == 0x2090 == syms.lookup("_main")
    assert syms.lookup("__STACKSIZE__") is None         # linker symbol skipped
    assert syms.info["@loop"]["scope"] == "local"
    assert syms.lookup("helper") == 0x2200 and syms.info["_helper"]["scope"] == "public"
    assert syms.lookup("_SIZE__") is None
    assert syms.segments == [{"name": "CODE", "start": 0x2000, "end": 0x20FF, "size": 0x100}]
    assert syms.segment_of(0x2050) == "CODE" and syms.segment_of(0x4000) is None


def test_missing_files_are_empty(tmp_path):
    assert len(Symbols.load(tmp_path / "none.xex")) == 0
    assert len(Symbols.load(None)) == 0


def test_resolve(syms):
    assert syms.resolve(0x1234) == 0x1234
    assert syms.resolve("main") == 0x2090
    assert syms.resolve("main+0x10") == 0x20A0
    assert syms.resolve("main - 16") == 0x2080
    assert syms.resolve("$d000") == 0xD000
    assert syms.resolve("0x80") == 0x80
    assert syms.resolve("pc", {"PC": 0x2222}) == 0x2222
    assert syms.locate("main") == (0x2090, None)


@pytest.mark.parametrize("bad", ["nosuchsym", 0x10000, "main+0xffff0"])
def test_resolve_errors(syms, bad):
    with pytest.raises(ValueError):
        syms.resolve(bad)


def test_name_of_and_search(syms):
    assert syms.name_of(0x2090) == "_main"
    assert syms.name_of(0x2094) == "_main+0x4"
    assert syms.name_of(0x2155) == "_main+0xc5"    # local L0012 loses to a named label
    assert syms.name_of(0x10) is None
    found = syms.search("^_(main|start)$")
    assert [d["name"] for d in found] == ["_start", "_main"]
    assert found[0]["hex"] == "$2000"
    assert len(syms.search("", limit=2)) == 2

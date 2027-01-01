from pathlib import Path

import pytest

from a8dev.dbgfile import DbgError, DbgFile, LINE_ASM, LINE_C

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "mini.dbg"   # trimmed from a real dbtest build


@pytest.fixture(scope="module")
def d():
    return DbgFile.load(FIX)


def test_parse_fixture(d):
    assert d.files[2] == "src/main.c" and d.files[8] == "src/chain.s"
    assert d.segs[0][0] == "CODE" and d.segs[0][1] == 0x2090
    assert "src/main.c" in d.source_files() and "src/chain.s" in d.source_files()
    # C sources sort before the generated asm
    assert d.source_files()[0] == "src/main.c"


def test_line_and_addr_agree_both_ways(d):
    seen = 0
    for (f, ln), addrs in d._by_line.items():
        for a in addrs:
            loc = d.addr_to_line(a)
            assert loc is not None             # every line start maps back to some line ...
            seen += 1
            assert d.line_to_addrs(loc[0], loc[1])   # ... that has code
    assert seen > 20
    a = d.line_to_addrs("src/main.c", 20)
    assert a and d.addr_to_line(a[0])[:2] == ("src/main.c", 20)
    assert d.addr_to_line(a[0])[2] == LINE_C
    assert d.line_to_addrs("main.c", 20) == a            # unambiguous basename
    assert d.line_to_addrs("src/main.c", 9999) == []
    assert d.line_to_addrs("nope.c", 20) == []
    assert d.addr_to_line(0x10) is None


def test_c_line_beats_generated_asm(d):
    for a in d.line_to_addrs("src/main.c", 20):
        assert d.addr_to_line(a)[2] == LINE_C


def test_asm_source_lines(d):
    a = d.line_to_addrs("src/chain.s", 19)
    assert a
    loc = d.addr_to_line(a[0])
    assert loc[0] == "src/chain.s" and loc[2] == LINE_ASM


def test_function_ranges_and_locals(d):
    a = d.line_to_addrs("src/main.c", 20)[0]
    assert d.function_at(a) == "_fact"
    assert d.function_at(0x10) is None
    names = {c.name for c in d.locals_at(a)}
    assert names <= {"n"}                    # fact's parameter is in a register: no stack offset


def test_unknown_version_raises():
    with pytest.raises(DbgError):
        DbgFile.parse("version\tmajor=3,minor=0\n")


def test_not_a_dbg_file_raises():
    with pytest.raises(DbgError):
        DbgFile.parse("hello world\nnothing here\n")


def test_tolerates_odd_records():
    d = DbgFile.parse("version\tmajor=2,minor=0\nbogus line\nspan\tid=x\n")
    assert d.addr_to_line(0) is None


def test_missing_file_is_a_plain_error(tmp_path):
    with pytest.raises(FileNotFoundError):
        DbgFile.load(tmp_path / "none.dbg")


def test_source_candidates(d, tmp_path):
    c = d.source_candidates("../../sdk/src/frame.c", tmp_path / "projects" / "p", tmp_path)
    assert tmp_path / "sdk" / "src" / "frame.c" in c


def test_source_candidates_vendored_core(tmp_path):
    """The 6502 core's modules (sdk/vendor/retro-cores/6502) compile to build/obj/sdk/ too."""
    proj = tmp_path / "projects" / "p"
    d = DbgFile.parse('version\tmajor=2,minor=0\nfile\tid=0,name="fix16.c",mod=0\nmod\tid=0,name="build/obj/sdk/fix16.c.o",file=0\n')
    core = tmp_path / "sdk" / "vendor" / "retro-cores" / "6502" / "src" / "fix16.c"
    assert core in d.source_candidates("fix16.c", proj, tmp_path)
    assert core in d.source_candidates("../../sdk/vendor/retro-cores/6502/src/fix16.c", proj, tmp_path)

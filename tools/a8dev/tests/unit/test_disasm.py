import pytest

from a8dev import disasm as D
from a8dev import xex


def image(code: bytes, load=0x2000, run=None, extra=()):
    segs = [(load, code)] + list(extra)
    d = xex.make(segs, runad=run)
    return D.Image.from_xex(d, name="t", segment=0 if run is None else None)


def kinds(an):
    return [(it["addr"], it["kind"], it["source"]) for it in an.items]


def test_recursive_descent_stops_at_rts_and_jmp_and_follows_calls():
    # 2000: JSR 2008 ; RTS ; 2004: data ; 2008: LDA #1 ; JMP 2010 ; 200D: junk ; 2010: RTS
    code = bytes([0x20, 0x08, 0x20, 0x60, 0xDE, 0xAD, 0xBE, 0xEF, 0xA9, 0x01, 0x4C, 0x10, 0x20, 0xFF, 0xFF, 0xFF, 0x60])
    an = D.analyze(image(code, run=0x2000))
    k = {a: (kind, src) for a, kind, src in kinds(an)}
    assert k[0x2000] == ("code", "static") and k[0x2003] == ("code", "static")
    assert k[0x2008] == ("code", "static") and k[0x2010] == ("code", "static")
    assert k[0x2004][0] == "byte"                      # after the RTS: data, nobody jumps there
    assert k[0x200D][0] == "byte"                      # after the JMP
    assert an.classification == "static"


def test_descent_avoids_data_segments():
    code = bytes([0x20, 0x08, 0x20, 0x60, 0, 0, 0, 0, 0xEA, 0x60])
    img = image(code, run=0x2000)
    img.segments = [{"name": "CODE", "start": 0x2000, "end": 0x2003, "size": 4},
                    {"name": "RODATA", "start": 0x2004, "end": 0x2009, "size": 6}]
    an = D.analyze(img)
    assert dict((a, kind) for a, kind, _ in kinds(an))[0x2008] != "code"


def test_precedence_manual_over_trace_over_static_over_data():
    # JSR 2006 ; RTS ; 2004: INX INX ; 2006: LDA #0 ; RTS
    code = bytes([0x20, 0x06, 0x20, 0x60, 0xE8, 0xE8, 0xA9, 0x00, 0x60])
    img = image(code, run=0x2000)
    base = D.analyze(img)
    assert {a: k for a, k, _ in kinds(base)}[0x2004] == "byte"           # nobody reaches it
    cov = D.Coverage({0x2004, 0x2005})
    tr = D.analyze(img, None, cov)
    ks = {a: (k, s) for a, k, s in kinds(tr)}
    assert ks[0x2004] == ("code", "trace") and ks[0x2000] == ("code", "static")
    assert tr.classification == "static+trace"

    class Ann:
        warnings = []

        def labels(self):
            return {}

        def comments(self):
            return {}

        def regions(self):
            return [{"start": 0x2004, "end": 0x2006, "type": "byte", "note": ""}]

        def entries(self):
            return []
    man = D.analyze(img, Ann(), cov)
    assert {a: (k, s) for a, k, s in kinds(man)}[0x2004][1] == "manual"      # manual beats the trace
    assert {a: k for a, k, _ in kinds(man)}[0x2004] == "byte"


def test_manual_code_region_and_entries():
    class Ann:
        warnings = []
        labels = lambda self: {}            # noqa: E731
        comments = lambda self: {}          # noqa: E731
        regions = lambda self: [{"start": 0x2004, "end": 0x2006, "type": "code", "note": ""}]   # noqa: E731
        entries = lambda self: [0x2006]     # noqa: E731
    code = bytes([0x60, 0, 0, 0, 0xE8, 0xE8, 0xA9, 0x00, 0x60])
    an = D.analyze(image(code, run=0x2000), Ann())
    ks = {a: (k, s) for a, k, s in kinds(an)}
    assert ks[0x2004] == ("code", "manual") and ks[0x2006] == ("code", "static")


def test_xref_kinds_mid_instruction_and_indirect_jmp():
    # 2000: JSR 2010 ; LDA 3000 ; STA 3001 ; INC 3002 ; BNE 2000 ; JMP (3004) ; RTS ... 2010: RTS
    code = bytes([0x20, 0x10, 0x20, 0xAD, 0x00, 0x30, 0x8D, 0x01, 0x30, 0xEE, 0x02, 0x30, 0xD0, 0xF2,
                  0x6C, 0x04, 0x30, 0x60, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0x60])
    an = D.analyze(image(code, run=0x2000))
    by = lambda t: {x["kind"] for x in an.xrefs_to(t)}      # noqa: E731
    assert by(0x2010) == {"jsr"} and by(0x3000) == {"read"} and by(0x3001) == {"write"}
    assert by(0x3002) == {"rmw"} and by(0x2000) == {"branch"}
    assert by(0x3004) == {"read"}                         # JMP (x) reads x
    # a reference into the middle of the LDA is reported on that instruction with its offset
    code2 = bytes([0x4C, 0x04, 0x20, 0x60, 0xAD, 0x00, 0x30, 0x60])
    an2 = D.analyze(image(code2, run=0x2000))
    xs = an2.xrefs_to(0x2004)
    assert any(x["kind"] == "jmp" and x["from"] == 0x2000 for x in xs)


def test_names_precedence_and_hardware_by_access():
    code = bytes([0xA9, 0x00, 0x8D, 0x0A, 0xD4, 0xAD, 0x0B, 0xD4, 0x8D, 0x00, 0xD0, 0xAD, 0x00, 0xD0, 0xE6, 0x4D, 0x60])
    an = D.analyze(image(code, run=0x2000))
    text = [it["text"] for it in an.items if it["kind"] == "code"]
    assert "STA WSYNC" in text and "LDA VCOUNT" in text and "STA HPOSP0" in text and "LDA M0PF" in text
    assert "INC ATRACT" in text


def test_text_runs_and_data_split():
    code = bytes([0x60]) + b"HELLO WORLD" + bytes([0x01, 0x02, 0x03])
    an = D.analyze(image(code, run=0x2000))
    ks = [(it["kind"], it["size"]) for it in an.items]
    assert ("text", 11) in ks


def test_undocumented_opcodes_are_not_followed_and_marked():
    code = bytes([0xA9, 0x01, 0x03, 0x10, 0x60])        # LDA #1 ; SLO (zp,X) (undocumented)
    an = D.analyze(image(code, run=0x2000))
    k = {a: (kind) for a, kind, _ in kinds(an)}
    assert k[0x2000] == "code" and k[0x2002] != "code"


def test_export_details():
    # zero-page-range absolute (a:), equates for hardware, label+n, undocumented as .byte
    code = bytes([0xAD, 0x05, 0x00, 0x8D, 0x0A, 0xD4, 0x4C, 0x04, 0x20, 0x03, 0x10, 0x60])
    an = D.analyze(image(code, run=0x2000))
    src, cfg = D.export_ca65(an)
    assert "lda a:$05" in src
    assert "WSYNC = $D40A" in src and "sta WSYNC" in src
    assert ".setcpu" in src and "start = $2000, size = $000C" in cfg
    assert ".byte $03,$10" in src
    assert "jmp L_2003+1" in src


def test_export_range_must_be_on_item_boundaries():
    an = D.analyze(image(bytes([0xAD, 0x00, 0x30, 0x60]), run=0x2000))
    with pytest.raises(D.DisasmError):
        D.export_ca65(an, 0x2001, 0x2004)
    with pytest.raises(D.DisasmError):
        D.export_ca65(an, 0x2000, 0x2002)
    with pytest.raises(D.DisasmError):
        D.export_ca65(an, 0x1000, 0x2000)


def test_export_labels_are_sanitised_and_unique():
    an = D.analyze(image(bytes([0xEA, 0x60]), run=0x2000))
    an.ann_labels = {0x2000: "lda", 0x2001: "lda"}
    src, _ = D.export_ca65(an)
    assert "lda_:" in src and "lda__2:" in src

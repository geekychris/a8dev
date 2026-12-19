import json
import threading

import pytest

from a8dev import disasm as D
from a8dev import xex


def img(code=bytes([0xEA, 0xEA, 0x60]), load=0x2000):
    return D.Image.from_xex(xex.make([(load, code)], runad=load), "t", segment=0)


def test_label_comment_region_round_trip(tmp_path):
    i = img()
    ann = D.Annotations(tmp_path / "disasm.json", i.sha1)
    D.annotate(i, ann, 0x2000, label="start", comment="Entry\npoint", inline="nop sled")
    D.annotate(i, ann, 0x2001, type="byte", length=2)
    doc = json.loads((tmp_path / "disasm.json").read_text())
    assert doc["version"] == 1 and doc["image_sha1"] == i.sha1
    assert doc["labels"] == {"$2000": "start"}
    assert doc["comments"]["$2000"] == {"before": ["Entry", "point"], "inline": "nop sled"}
    assert doc["regions"] == [{"start": "$2001", "end": "$2003", "type": "byte"}]
    an = D.analyze(i, D.Annotations(tmp_path / "disasm.json", i.sha1))
    first = an.items[0]
    assert first["label"] == "start" and first["comment_before"] == ["Entry", "point"] and first["comment_inline"] == "nop sled"
    assert an.items[1]["kind"] == "byte" and an.items[1]["source"] == "manual"
    # removing
    D.annotate(i, ann, 0x2000, label="", comment="", inline="")
    D.annotate(i, ann, 0x2001, type="clear")
    doc = json.loads((tmp_path / "disasm.json").read_text())
    assert doc["labels"] == {} and doc["comments"] == {} and doc["regions"] == []


def test_unknown_keys_are_preserved_and_keys_sorted(tmp_path):
    p = tmp_path / "disasm.json"
    p.write_text(json.dumps({"version": 1, "image_sha1": "x", "zzz": {"keep": 1}, "labels": {}, "comments": {},
                             "regions": [], "entries": []}))
    i = img()
    ann = D.Annotations(p, i.sha1)
    D.annotate(i, ann, 0x2000, label="a")
    text = p.read_text()
    assert json.loads(text)["zzz"] == {"keep": 1}
    keys = [k for k in json.loads(text)]
    assert keys == sorted(keys)


@pytest.mark.parametrize("bad", ["1abc", "has space", "a-b", "ünï", "x;y"])
def test_bad_labels_rejected(tmp_path, bad):
    i = img()
    ann = D.Annotations(tmp_path / "d.json", i.sha1)
    with pytest.raises(D.DisasmError):
        D.annotate(i, ann, 0x2000, label=bad)
    assert not (tmp_path / "d.json").exists()


def test_duplicate_label_rejected_and_bad_type_and_length(tmp_path):
    i = img()
    ann = D.Annotations(tmp_path / "d.json", i.sha1)
    D.annotate(i, ann, 0x2000, label="one")
    with pytest.raises(D.DisasmError):
        D.annotate(i, ann, 0x2001, label="one")
    with pytest.raises(D.DisasmError):
        D.annotate(i, ann, 0x2000, type="bogus")
    with pytest.raises(D.DisasmError):
        D.annotate(i, ann, 0xFFFF, type="byte", length=5)


def test_future_version_is_read_only(tmp_path):
    p = tmp_path / "d.json"
    p.write_text(json.dumps({"version": 2, "labels": {"$2000": "x"}}))
    i = img()
    ann = D.Annotations(p, i.sha1)
    assert ann.read_only and any("newer" in w for w in ann.warnings)
    with pytest.raises(D.DisasmError):
        D.annotate(i, ann, 0x2000, label="y")
    assert json.loads(p.read_text())["labels"] == {"$2000": "x"}       # untouched


def test_unreadable_file_is_left_alone(tmp_path):
    p = tmp_path / "d.json"
    p.write_text("{not json")
    ann = D.Annotations(p, "s")
    assert ann.read_only
    assert p.read_text() == "{not json"


def test_different_build_warns_only(tmp_path):
    p = tmp_path / "d.json"
    p.write_text(json.dumps({"version": 1, "image_sha1": "old", "labels": {"$2000": "x"}}))
    ann = D.Annotations(p, "new")
    assert not ann.read_only and any("different build" in w for w in ann.warnings)
    assert ann.labels() == {0x2000: "x"}


def test_concurrent_writers_lose_nothing(tmp_path):
    i = img(bytes([0xEA] * 40))
    p = tmp_path / "d.json"
    errors = []

    def worker(k):
        try:
            ann = D.Annotations(p, i.sha1)           # each writer has its own object
            for n in range(8):
                D.annotate(i, ann, 0x2000 + k * 8 + n, label=f"l_{k}_{n}")
        except Exception as ex:      # pragma: no cover
            errors.append(ex)
    ts = [threading.Thread(target=worker, args=(k,)) for k in range(4)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert not errors
    doc = json.loads(p.read_text())
    assert len(doc["labels"]) == 32
    assert not list(tmp_path.glob(".disasm-*.tmp"))              # no stray temp files


def test_annotation_names_win_over_ld65_names(tmp_path):
    from a8dev.symbols import Symbols
    s = Symbols()
    s.addr["_ldname"] = 0x2000
    i = D.Image.from_xex(xex.make([(0x2000, bytes([0xEA, 0x60]))], runad=0x2000), "t", symbols=s, segment=0)
    ann = D.Annotations(tmp_path / "d.json", i.sha1)
    assert D.analyze(i, ann).items[0]["label"] == "_ldname"
    D.annotate(i, ann, 0x2000, label="mine")
    an = D.analyze(i, ann)
    assert an.items[0]["label"] == "mine" and "_ldname" in an.items[0]["aliases"]


def test_standalone_annotations_live_under_build_keyed_by_content(tmp_path):
    i = img()
    a = D.Annotations.for_image(i, root=tmp_path)
    assert a.path.parent == tmp_path / "build" / "disasm-standalone" and a.path.name.startswith(i.sha1[:16])
    j = D.Image.from_xex(xex.make([(0x2000, bytes([0xEA, 0xEA, 0xEA, 0x60]))], runad=0x2000), "t", segment=0)
    assert D.Annotations.for_image(j, root=tmp_path).path != a.path


def test_op_functions_use_project_files(tmp_path, monkeypatch):
    proj = tmp_path / "projects" / "demo"
    (proj / "build").mkdir(parents=True)
    (proj / "Makefile").write_text("NAME := demo\n")
    (proj / "build" / "demo.xex").write_bytes(xex.make([(0x2000, bytes([0xEA, 0x60]))], runad=0x2000))
    monkeypatch.setattr(D, "_ROOT", tmp_path)
    r = D.op_annotate({"project": "demo"}, "$2000", label="go")
    assert (proj / "disasm.json").exists() and r["labels"] == "go"
    rng = D.op_range({"project": "demo"})
    assert rng["items"][0]["label"] == "go" and "go:" in rng["listing"]
    assert D.op_xrefs({"project": "demo"}, "go")["label"] == "go"
    with pytest.raises(D.DisasmError):
        D.op_range({"project": "../etc"})
    with pytest.raises(D.DisasmError):
        D.op_range({})

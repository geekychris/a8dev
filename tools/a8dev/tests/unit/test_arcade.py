import json

import pytest

from a8dev import arcade


def project(root, name, meta=None, makefile=True):
    d = root / "projects" / name
    d.mkdir(parents=True)
    if makefile:
        (d / "Makefile").write_text("NAME := x\n")
    if meta is not None:
        (d / "arcade.json").write_text(meta if isinstance(meta, str) else json.dumps(meta))
    return d


def test_games_sorted_by_title(tmp_path):
    project(tmp_path, "b_game", {"title": "Alpha", "ready": "a: ready"})
    project(tmp_path, "a_game", {"title": "zeta", "ready": "z: ready", "picture": "p.png"})
    project(tmp_path, "plain")
    gs = arcade.games(tmp_path)
    assert [g["title"] for g in gs] == ["Alpha", "zeta"]
    assert [g["index"] for g in gs] == [0, 1]
    assert gs[1]["picture"].endswith("a_game/p.png") and gs[0]["picture"] is None
    assert gs[0]["short"] == "bgame" and gs[0]["picture_frames"] == 100


@pytest.mark.parametrize("meta", ["{not json", {"title": "T"}, {"ready": "r"}])
def test_games_rejects_bad_arcade_json(tmp_path, meta):
    project(tmp_path, "g", meta)
    with pytest.raises(arcade.ArcadeError):
        arcade.games(tmp_path)


def test_catalog_reports_problems_without_raising(tmp_path):
    project(tmp_path, "good", {"title": "Good", "ready": "r", "description": "d", "controls": "c"})
    project(tmp_path, "broken", "{nope")
    project(tmp_path, "partial", {"title": "Partial", "ready": "r"})
    project(tmp_path, "demo")
    cat = arcade.catalog(tmp_path)
    by = {g["project"]: g for g in cat["games"]}
    assert by["good"]["problem"] is None and not by["good"]["on_image"]
    assert by["broken"]["problem"].startswith("arcade.json:")
    assert "description" in by["partial"]["problem"] and "controls" in by["partial"]["problem"]
    assert [o["project"] for o in cat["others"]] == ["demo"]
    assert cat["built"] is False and sorted(cat["missing_from_image"]) == ["broken", "good", "partial"]


def test_picture_bytes_is_deterministic_menu_picture():
    from PIL import Image
    pal = bytes(v for i in range(256) for v in (i, i, i))
    img = Image.new("RGB", (320, 192), (0, 0, 0))
    for x in range(160, 320):
        for y in range(192):
            img.putpixel((x, y), (250, 250, 250))
    a = arcade.picture_bytes(img, pal)
    assert len(a) == arcade.PIC_BYTES == 1024 and a[-1] == 0xA8
    assert a == arcade.picture_bytes(img, pal)
    assert a[0] != a[1]                          # two distinct colours found
    row = a[4:4 + 20]                            # left half one colour, right half the other
    assert row[:10] == bytes([row[0]]) * 10 and row[10:] == bytes([row[19]]) * 10
    assert row[0] != row[19]

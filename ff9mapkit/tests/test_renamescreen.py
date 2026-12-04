"""The rename screen for custom [[playable]] characters: the `rename` choice row, the background sprite and the
profile line (content/party.py, content/renamescreen.py). Pure: nothing here reads the install."""
from __future__ import annotations

import io
from types import SimpleNamespace

import pytest
from PIL import Image

from ff9mapkit import build
from ff9mapkit.content import party as P
from ff9mapkit.content import playable as PL
from ff9mapkit.content import renamescreen as RS

# stock Daguerreo (field 2800) renames Zidane with exactly these bytes: Wait(5); Menu(1, 12); Wait(10)
DAGUERREO_ZIDANE = bytes.fromhex("2200057500010c22000a")


def test_rename_is_stocks_sequence_for_a_canon_character():
    assert P.rename_body(P.resolve_rename("zidane")) == DAGUERREO_ZIDANE


@pytest.mark.parametrize("token,cid", [("Vivi", 1), ("dagger", 2), ("salamander", 7), ("beatrix", 11),
                                       (0, 0), (26, 26), ("63", 63)])
def test_resolve_rename_gives_the_character_id(token, cid):
    # the CharacterId, NOT the party opcode's old index (where Beatrix comes before Cinna, Marcus and Blank)
    assert P.resolve_rename(token) == cid


def test_a_custom_rename_sends_twelve_plus_the_id():
    # a raw custom id would decode as `n - 12`: 26 would rename character 14, 12 would rename Zidane
    assert P.rename_body(26) == bytes.fromhex("22000575000126" "22000a")
    assert P.rename_body(63)[3:7] == bytes([0x75, 0x00, 0x01, 75])


@pytest.mark.parametrize("bad", [True, 12.5, -1, 64, "nobody", None])
def test_resolve_rename_refuses(bad):
    with pytest.raises(ValueError):
        P.resolve_rename(bad)


def test_parse_takes_profile_and_rename_art():
    s = PL.parse_playable({"name": "Pell", "borrow": "freya", "profile": "Race: Heron\nAge: 31",
                           "rename_art": "art/pell_name.png"})
    assert s["profile"] == "Race: Heron\nAge: 31" and s["rename_art"] == "art/pell_name.png"
    assert PL.parse_playable({"name": "Pell", "borrow": "freya"})["profile"] is None
    for bad in ({"profile": 3}, {"rename_art": ""}, {"rename_art": 7}):
        with pytest.raises(PL.PlayableError):
            PL.parse_playable({"name": "X", "borrow": "vivi", **bad})


def _png(tmp_path, name, size, color):
    p = tmp_path / name
    Image.new("RGB", size, color).save(p)
    return p.name


def test_background_is_a_light_panel_without_art(tmp_path):
    png, warns = RS.background(base_dir=tmp_path)
    img = Image.open(io.BytesIO(png)).convert("RGB")
    assert img.size == (RS.SCREEN_W, RS.SCREEN_H) and not warns
    assert img.getpixel((10, 10)) == RS.PANEL and img.getpixel((RS.SCREEN_W - 10, 300)) == RS.PANEL


def test_background_puts_the_portrait_left_and_fades_it_into_the_panel(tmp_path):
    name = _png(tmp_path, "face.png", (132, 190), (200, 30, 30))
    img = Image.open(io.BytesIO(RS.background(portrait=name, base_dir=tmp_path)[0])).convert("RGB")
    width = round(132 * RS.SCREEN_H / 190)
    assert img.getpixel((20, 360)) == (200, 30, 30)                      # the portrait, at full height
    mid = img.getpixel((int(width * 0.8), 360))
    assert mid != (200, 30, 30) and mid != RS.PANEL                       # fading
    assert img.getpixel((width + 20, 360)) == RS.PANEL                    # the text side stays light


def test_rename_art_is_used_and_an_odd_size_is_warned(tmp_path):
    name = _png(tmp_path, "art.png", (640, 480), (10, 120, 10))
    png, warns = RS.background(rename_art=name, portrait="ignored.png", base_dir=tmp_path)
    img = Image.open(io.BytesIO(png)).convert("RGB")
    assert img.size == (RS.SCREEN_W, RS.SCREEN_H) and img.getpixel((500, 300)) == (10, 120, 10)
    assert any("stretched" in w for w in warns)
    with pytest.raises(RS.RenameScreenError):
        RS.background(rename_art="missing.png", base_dir=tmp_path)


def test_profile_lines_quote_and_default_blank():
    text = RS.localization_patch([{"id": 63, "profile": 'Says "no"\nAge: 40'}, {"id": 26, "profile": None}])
    lines = text.split("\n")
    assert lines[0] == RS.LANGS_HEADER
    assert lines[1] == "CharacterProfile26," + ",".join(['""'] * 7)          # blank: the raw key never shows
    assert text.count('"Says ""no""\nAge: 40"') == 7                         # CSV-quoted, multi-line, every language
    assert RS.localization_patch([]) == ""


def test_build_writes_a_background_and_a_profile_per_character(tmp_path):
    from ff9mapkit.config import ModLayout
    layout = ModLayout(tmp_path / "mod")
    _png(tmp_path, "face.png", (132, 190), (0, 0, 200))
    projects = [SimpleNamespace(base_dir=tmp_path, raw={"playable": [
        {"name": "Iviv", "borrow": "vivi"},
        {"id": 26, "name": "Pell", "borrow": "freya", "portrait": "face.png", "profile": "Race: Heron"}]})]
    assert build._emit_rename_screen(projects, layout) == []
    assert sorted(p.name for p in layout.rename_screen_dir.iterdir()) == ["name12", "name26"]
    assert Image.open(layout.rename_screen_dir / "name26").getpixel((20, 360))[:3] == (0, 0, 200)
    text = layout.localization_patch_txt.read_text(encoding="utf-8")
    assert "CharacterProfile12," in text and 'CharacterProfile26,"Race: Heron"' in text
    assert layout.localization_patch_txt.parts[-4:] == ("StreamingAssets", "Data", "Text", "LocalizationPatch.txt")
    assert layout.rename_screen_dir.parts[-4:] == ("FF9_Data", "EmbeddedAsset", "UI", "Sprites")


def test_a_choice_row_renames_through_the_stock_sequence():
    from ff9mapkit.content import choice as C
    assert DAGUERREO_ZIDANE in C.option_body({"text": "Zidane", "rename": "zidane"})
    assert P.rename_body(26) in C.option_body({"text": "Pell", "rename": 26})


def test_build_writes_nothing_without_custom_characters(tmp_path):
    from ff9mapkit.config import ModLayout
    layout = ModLayout(tmp_path)
    assert build._emit_rename_screen([SimpleNamespace(raw={})], layout) == []
    assert not layout.rename_screen_dir.exists() and not layout.localization_patch_txt.exists()

"""Equipment permission for custom [[playable]] characters -> ``Data/Items/ItemEquipPatch.txt``.

Pure: the base Items.csv equip table is passed in (the build's ``base_equip`` seam), so nothing here reads the
install. The engine's line grammar is ``<CharacterId> Add <item ids>`` (ff9item.2.cs:598-631)."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from ff9mapkit import build
from ff9mapkit.content import itemequip as IE
from ff9mapkit.content import playable as PL

# a tiny synthetic base: item id -> the canon characters whose Items.csv column is set
BASE = {
    1: ["Zidane", "Blank"],          # Dagger
    2: ["Zidane"],                   # Mage Masher
    5: ["Vivi"],                     # a staff
    6: ["Vivi", "Garnet"],           # a rod-like item
    70: ["Vivi"],                    # Mage Staff
    88: ["Steiner"],                 # a sword
}


def _spec(**kw):
    spec = {"id": 12, "name": "Iviv", "equip_like": 1, "equip_add": [], "equip_remove": []}
    spec.update(kw)
    return spec


def _lines(text):
    return [l for l in text.splitlines() if l and not l.startswith("//")]


def test_equips_like_the_borrow():
    assert _lines(IE.build_patch([_spec()], BASE)) == ["12 Add 5 6 70"]


def test_follows_the_mods_item_rewrites_of_the_donor():
    # the mod gives Vivi the Dagger and takes away the staff -> "like Vivi" means the MOD's Vivi
    rewrites = {1: ["Zidane", "Vivi"], 5: ["Garnet"]}
    assert _lines(IE.build_patch([_spec()], BASE, rewrites)) == ["12 Add 1 6 70"]


def test_add_remove_and_opt_out():
    text = IE.build_patch([_spec(equip_add=["Mage Masher"], equip_remove=[70])], BASE)
    assert _lines(text) == ["12 Add 2 5 6"]
    assert "+1 added" in text and "-1 removed" in text
    # opted out with nothing added -> no line at all (starting gear only, today's behaviour)
    assert IE.build_patch([_spec(equip_like=None)], BASE) == ""
    # opted out but explicitly granted one item
    assert _lines(IE.build_patch([_spec(equip_like=None, equip_add=[88])], BASE)) == ["12 Add 88"]


def test_several_characters_and_a_guest_donor():
    specs = [_spec(), _spec(id=40, name="Blanq", equip_like=10)]           # 10 = Blank (a guest column)
    assert _lines(IE.build_patch(specs, BASE)) == ["12 Add 5 6 70", "40 Add 1"]


def test_unknown_item_is_a_clear_error():
    with pytest.raises(IE.ItemEquipError, match="equip_add"):
        IE.build_patch([_spec(equip_add=["Not A Real Item"])], BASE)


def test_parse_playable_equip_keys():
    s = PL.parse_playable({"name": "Iviv", "borrow": "vivi"})
    assert s["equip_like"] == 1 and s["equip_add"] == [] and s["equip_remove"] == []   # default: the borrow
    assert PL.parse_playable({"name": "X", "borrow": "vivi", "equip_like": "steiner"})["equip_like"] == 3
    assert PL.parse_playable({"name": "X", "borrow": "vivi", "equip_like": False})["equip_like"] is None
    for bad in ({"equip_like": "nobody"}, {"equip_like": 12}, {"equip_add": "Dagger"},
                {"equip_add": ["Not A Real Item"]}, {"equip_remove": [True]}):
        with pytest.raises(PL.PlayableError):
            PL.parse_playable({"name": "X", "borrow": "vivi", **bad})


def test_build_emits_the_patch_into_the_mod(tmp_path):
    from ff9mapkit.config import ModLayout
    layout = ModLayout(tmp_path)
    projects = [SimpleNamespace(raw={"playable": [{"name": "Iviv", "borrow": "vivi"},
                                                  {"id": 40, "name": "Kniv", "borrow": "steiner"}],
                                     "item": [{"name": "Dagger", "equippable_by": ["Zidane", "Steiner"]}]})]
    warns = build._emit_item_equip_patch(projects, layout, base_equip=BASE)
    text = layout.item_equip_patch_txt.read_text(encoding="utf-8")
    assert _lines(text) == ["12 Add 5 6 70", "40 Add 1 88"]          # Kniv follows the mod's Steiner (+ Dagger)
    assert any("RELAUNCH" in w for w in warns)


def test_build_writes_nothing_without_custom_characters(tmp_path):
    from ff9mapkit.config import ModLayout
    layout = ModLayout(tmp_path)
    assert build._emit_item_equip_patch([SimpleNamespace(raw={})], layout, base_equip=BASE) == []
    opted_out = [SimpleNamespace(raw={"playable": [{"name": "Iviv", "borrow": "vivi", "equip_like": False}]})]
    assert build._emit_item_equip_patch(opted_out, layout, base_equip=BASE) == []
    assert not layout.item_equip_patch_txt.exists()


def test_build_warns_and_skips_without_an_install(tmp_path, monkeypatch):
    from ff9mapkit.config import ModLayout
    layout = ModLayout(tmp_path)
    monkeypatch.setattr(IE, "base_equip_table", lambda game=None: (_ for _ in ()).throw(IE.ItemEquipError("no install")))
    warns = build._emit_item_equip_patch([SimpleNamespace(raw={"playable": [{"name": "Iviv", "borrow": "vivi"}]})],
                                         layout)
    assert any("starting gear" in w for w in warns) and not layout.item_equip_patch_txt.exists()

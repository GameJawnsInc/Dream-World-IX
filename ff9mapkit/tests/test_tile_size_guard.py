"""THE TILE-SIZE LAW: the engine cuts every room's atlas by ONE setting (played 2026-12-22, tutorial S7).

A campaign zip built on a Moguri install drew S7's first room scrambled on a game without Moguri, and nothing had
said so. Deploy now warns when the rooms do not match the install, and pack says who will see them scrambled.
"""
from __future__ import annotations

import pytest

from ff9mapkit import cli, deploystack as DS, extract


@pytest.fixture
def mod(tmp_path, monkeypatch):
    """``mod({"A": 64, "B": 32})`` builds a mod folder with one forked room per entry; the tile size is read off a
    fake scene, since a real ``.bgs`` is game data (:func:`extract._derive_native_tile_size` has its own tests)."""
    from PIL import Image
    monkeypatch.setattr(extract, "_derive_native_tile_size", lambda bgs, w, h: int(bgs))
    root = tmp_path / "MyMod"

    def make(rooms):
        for name, size in rooms.items():
            d = root / "StreamingAssets/assets/resources/FieldMaps" / f"FBG_N11_{name}"
            d.mkdir(parents=True)
            Image.new("RGBA", (8, 8)).save(d / "atlas.png")
            (d / f"FBG_N11_{name}.bgs.bytes").write_text(str(size))
        root.mkdir(exist_ok=True)
        return root
    return make


def _install(monkeypatch, size):
    monkeypatch.setattr(extract, "_active_tilesize", lambda game=None: size)


def test_rooms_are_sorted_by_the_size_they_are_packed_at(mod):
    root = mod({"MY_ROOM": 64, "B": 32, "C": 64})
    assert DS.native_tile_sizes(root) == {64: ["C", "MY_ROOM"], 32: ["B"]}


def test_a_deploy_that_will_draw_scrambled_says_so(mod, monkeypatch):
    root = mod({"A": 64, "B": 32})
    _install(monkeypatch, 32)
    w = DS.tile_size_warning("game", root)
    assert "(A)" in w and "forked with Moguri Mod" in w and "TileSize 32 here, 64" in w
    _install(monkeypatch, 64)
    w = DS.tile_size_warning("game", root)
    assert "(B)" in w and "forked without Moguri Mod" in w


def test_matching_rooms_and_layered_rooms_are_quiet(mod, monkeypatch):
    _install(monkeypatch, 64)
    root = mod({"A": 64})
    (root / "StreamingAssets/assets/resources/FieldMaps/FBG_N11_LAYERED").mkdir()
    assert DS.tile_size_warning("game", root) is None


def test_an_unreadable_scene_never_breaks_the_check(mod, monkeypatch):
    _install(monkeypatch, 32)
    root = mod({"A": 64})
    next(root.rglob("*.bgs.bytes")).write_text("not a scene")
    assert DS.tile_size_warning("game", root) is None and DS.tile_size_share_note(root) == []


@pytest.mark.parametrize("size, who", [(64, "do not use Moguri Mod"), (32, "Players who use Moguri Mod")])
def test_pack_says_who_will_see_it_scrambled(mod, tmp_path, capsys, size, who):
    root = mod({"A": size})
    (root / "DictionaryPatch.txt").write_text("FieldScene 4300 11 A A 4300\n")
    assert cli.main(["pack", str(root), "--out", str(tmp_path / "x.zip")]) == 0
    assert who in capsys.readouterr().err

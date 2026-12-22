"""``pack --moguri``: one zip for players with Moguri Mod, one for players without (played both ways 2026-12-22)."""
from __future__ import annotations

import os
import zipfile
from pathlib import Path

import pytest

from ff9mapkit import cli, deploystack, pack, stamp
from ff9mapkit.editor import jobs
from ff9mapkit.scene import bgs, tilesize

Image = pytest.importorskip("PIL.Image")


def _color(i):
    return (10 + i * 7 % 240, 200 - i * 5 % 190, 40 + i * 11 % 200, 255)


def _atlas(n, tile, cols, rows, detail=False):
    """``n`` cells of flat colour at tile size ``tile``; ``detail`` splits each cell into quarters."""
    im = Image.new("RGBA", (cols * (tile + 4), rows * (tile + 4)))
    for i in range(n):
        x, y = 2 + i % cols * (tile + 4), 2 + i // cols * (tile + 4)
        im.paste(_color(i), (x, y, x + tile, y + tile))
        if detail:
            im.paste(_color(i + 50), (x, y, x + tile // 2, y + tile // 2))
    return im


def _cell(im, i, tile):
    cols = im.width // (tile + 4)
    x, y = 2 + i % cols * (tile + 4), 2 + i // cols * (tile + 4)
    return im.crop((x, y, x + tile, y + tile))


@pytest.fixture
def scenes(monkeypatch):
    """Fake scenes: a ``.bgs`` whose bytes are its sprite count (a real one is game data)."""
    from types import SimpleNamespace as NS
    monkeypatch.setattr(bgs, "parse_overlays", lambda b: (None, [NS(spriteCount=int(b), sprites=[])]))

    def resolve(b, ov, w, ts):
        cols = w // (ts + 4)
        ov[0].sprites = [NS(atlasX=2 + i % cols * (ts + 4), atlasY=2 + i // cols * (ts + 4)) for i in range(int(b))]
    monkeypatch.setattr(bgs, "resolve_sprites", resolve)


@pytest.mark.parametrize("src, dst", [(64, 32), (32, 64)])
def test_every_tile_keeps_its_place_and_its_picture(src, dst):
    im = _atlas(23, src, 6, 9, detail=True)
    out = tilesize.repack(im, src, dst)
    for i in range(23):
        c = _cell(out, i, dst)
        assert c.getpixel((0, 0)) == _color(i + 50) and c.getpixel((dst - 1, dst - 1)) == _color(i), i


def test_a_round_trip_through_the_bigger_size_changes_nothing():
    im = _atlas(23, 32, 6, 9, detail=True)
    back = tilesize.repack(tilesize.repack(im, 32, 64), 64, 32)
    assert all(_cell(back, i, 32).tobytes() == _cell(im, i, 32).tobytes() for i in range(23))


def test_halving_never_blends_two_tiles_and_the_margin_repeats_the_edge():
    out = tilesize.repack(_atlas(9, 64, 3, 3), 64, 32)
    assert all(len(_cell(out, i, 32).getcolors()) == 1 for i in range(9))
    assert out.getpixel((0, 10)) == out.getpixel((1, 10)) == _color(0) == out.getpixel((10, 0))
    assert out.getpixel((34, 10)) == _color(0) and out.getpixel((36, 10)) == _color(1)


def test_tiles_past_the_scenes_own_count_are_kept_and_named_empty_ones_too():
    im = _atlas(20, 32, 6, 9)
    assert tilesize._cells(im, 32) == 20                              # e.g. a localized title's sprites
    out = tilesize.repack(im, 32, 64, at_least=30)
    assert (out.width // 68) * (out.height // 68) >= 30 and _cell(out, 19, 64).getpixel((5, 5)) == _color(19)


def _mod(tmp_path, rooms) -> Path:
    root = tmp_path / "dist"
    maps = root / "StreamingAssets/assets/resources/FieldMaps"
    for name, tile in rooms.items():
        d = maps / f"FBG_N11_{name}"
        d.mkdir(parents=True)
        _atlas(23, tile, 6, 4).save(d / "atlas.png")
        (d / f"FBG_N11_{name}.bgs.bytes").write_text("23")
    root.mkdir(exist_ok=True)
    (root / "DictionaryPatch.txt").write_text("FieldScene 4300 11 A A 4300\n")
    (root / "ModDescription.xml").write_text("<Mod><Name>x</Name></Mod>")
    stamp.write(root, stamp.finalize({"version": stamp.STAMP_VERSION, "members": []}, root))
    return root


def _unzip(z, to):
    with zipfile.ZipFile(z) as zf:
        zf.extractall(to)
    return next(Path(to).iterdir())


def test_both_makes_a_zip_for_each_and_leaves_the_folder_alone(tmp_path, scenes, capsys):
    root = _mod(tmp_path, {"A": 64, "B": 32})
    before = stamp.content_digest(root)
    assert cli.main(["pack", str(root), "--name", "Mine", "--out", str(tmp_path / "Mine.zip"), "--moguri", "both"]) == 0
    assert stamp.content_digest(root) == before and not (tmp_path / "Mine.zip").exists()
    said = capsys.readouterr()
    assert "WITH Moguri" in said.out and "WITHOUT Moguri" in said.out and "scrambled" not in said.err
    for tail, size in (("with", 64), ("without", 32)):
        got = _unzip(tmp_path / f"Mine-{tail}-moguri.zip", tmp_path / tail)
        assert got.name == "Mine" and deploystack.native_tile_sizes(got) == {size: ["A", "B"]}
        drift = stamp.verify(got)
        assert [f for f in (*drift.changed, *drift.missing, *drift.extra) if f != "ModDescription.xml"] == []


def test_one_kind_of_player_gets_one_zip_under_the_name_you_gave(tmp_path, scenes):
    root = _mod(tmp_path, {"A": 64})
    assert pack.pack_for(root, tmp_path / "x.zip", "without") == [((tmp_path / "x.zip"), "without")]
    assert deploystack.native_tile_sizes(_unzip(tmp_path / "x.zip", tmp_path / "o")) == {32: ["A"]}


def test_a_mod_with_no_forked_rooms_is_one_zip_for_everyone(tmp_path, scenes, capsys):
    root = _mod(tmp_path, {})
    assert cli.main(["pack", str(root), "--out", str(tmp_path / "x.zip"), "--moguri", "both"]) == 0
    assert "for everyone" in capsys.readouterr().out
    assert [p.name for p in tmp_path.glob("*.zip")] == ["x.zip"]


def test_a_room_that_cannot_be_converted_stops_the_zip(tmp_path, scenes, capsys, monkeypatch):
    root = _mod(tmp_path, {"A": 64})
    monkeypatch.setattr(tilesize, "repack", lambda *a, **k: (_ for _ in ()).throw(ValueError("no tiles")))
    assert cli.main(["pack", str(root), "--out", str(tmp_path / "x.zip"), "--moguri", "without"]) == 2
    assert "FBG_N11_A" in capsys.readouterr().err and not list(tmp_path.glob("*.zip"))


def test_pack_without_a_folder_still_says_so(tmp_path, capsys):
    assert cli.main(["pack", str(tmp_path / "nope"), "--moguri", "both"]) == 2
    assert "not found" in capsys.readouterr().err


# ------------------------------------------------------------------------------------------ the Workspace dialog
@pytest.fixture(scope="module")
def app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize("rooms, untick, want", [({"A": 64}, False, "both"), ({"A": 64}, True, None), ({}, False, None)])
def test_the_dialog_offers_two_zips_only_when_a_room_needs_them(app, tmp_path, scenes, monkeypatch, rooms, untick, want):
    from PySide6.QtWidgets import QCheckBox, QFileDialog

    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace import builddoc, widgets
    root, runs = _mod(tmp_path, rooms), []
    doc = builddoc.BuildDoc(pick_palette("dark"), Path(__file__).resolve().parents[2],
                            run=lambda argv, **kw: runs.append((argv, kw)) or True, problems=lambda *a, **k: None)
    monkeypatch.setattr(doc, "_pack_guess", lambda: (root, "Mine"))

    def answer(dlg, read=None, **k):
        box = dlg.findChild(QCheckBox)
        assert box.isEnabled() is bool(rooms) and box.isChecked() is bool(rooms)
        box.setChecked(box.isChecked() and not untick)
        got = read()
        dlg.deleteLater()
        return got
    monkeypatch.setattr(widgets, "exec_and_free", answer)
    monkeypatch.setattr(builddoc, "QFileDialog", type("D", (QFileDialog,), {
        "getSaveFileName": staticmethod(lambda *a, **k: (str(tmp_path / "Mine.zip"), ""))}))
    doc.on_pack()
    argv, kw = runs[0]
    assert argv == jobs.pack_argv(root, tmp_path / "Mine.zip", name="Mine", moguri=want)
    assert ("Mine-with-moguri.zip and" in kw["ok_next"]) is (want == "both")

"""World-tab GUI fixes, batch 5 (``workspace/worlddoc.py``, ``worldterrain.py``, ``worldlandmark.py``,
``worldforest.py``): the blank world's world-island command, a sky pick that leaves no dead Teleport button, Level
following the click again after a shape is done, the landmark card's Show in game and its blank-world Remove words,
Copy command copying every call Accept runs, and a card's jobs leaving no temp dir behind.

Hermetic: every install is a pinned tmp tree (``_pin`` and ``_no_real_install`` close the real-install fall-through),
the blank world's dispatcher is a seam (``_template``), and every job is a scripted runner. Nothing is written outside
``tmp_path`` -- the cards' temp dirs included (``tempfile.tempdir`` is pointed there)."""
from __future__ import annotations

import os
import tempfile

import numpy as np
import pytest

from ff9mapkit import cli
from ff9mapkit.world import blankworld as BW

from .test_world_blank import WORLD, _install, _land, _template  # noqa: F401  (the dispatcher seam: autouse)
from .test_world_forestedit import _no_real_install  # noqa: F401  (autouse: no real install)
from .test_worldcoast import _pin  # noqa: F401  (autouse: the install guard)
from .test_worldforest import Scripted

DOOR = 30951


@pytest.fixture(scope="module")
def app():
    pytest.importorskip("PySide6", reason="GUI extra not installed")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture
def tmpdir_pinned(tmp_path, monkeypatch):
    """Every ``tempfile.mkdtemp`` of this test lands in one dir under tmp_path, so what a card leaves is countable."""
    d = tmp_path / "tmp"
    d.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(d))
    return d


def _left(d):
    return sorted(p.name for p in d.iterdir() if p.name.startswith("ff9_"))


def _clip():
    from PySide6.QtGui import QGuiApplication
    return QGuiApplication.clipboard().text()


def _empty_soup():
    from ff9mapkit.world.forestedit import SoupIndex
    return SoupIndex({"pos": np.zeros((0, 3)), "tris": np.zeros((0, 3), dtype=np.int64), "meta": [], "coast": [],
                      "blocks": []})


# ---------------------------------------------------------------- worlddoc: the free site's command on a blank world
def test_a_blank_world_s_free_site_opens_the_island_card_for_the_blank_world(app, tmp_path):
    """On a blank world every block is open sea, so the strip offers a free site. It offered "Copy world-island command"
    (a terminal a newcomer never opens; its first cut, without ``--target-disc 9 --all-sea-target``, minted the island
    into the game's own Disc1). Now Add an island here opens Edit the map ▸ Add an island with its island on that
    block's centre, the card editing the blank world it was opened on."""
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace import worldscan
    from ff9mapkit.workspace.worlddoc import WorldDoc
    from ff9mapkit.workspace.worldisland import IslandTool
    game = _install(tmp_path)
    _land(game, WORLD, 1)
    BW.make(game, WORLD)
    run = Scripted()
    run.hold = True                                              # the card's check: recorded, never answered
    doc = WorldDoc(pick_palette("dark"), game_path_fn=lambda: game, drafts_root=tmp_path / "drafts",
                   island_runner=run)
    doc.refresh(sync=True, folder=(game / WORLD, 9))
    assert doc._disc == 9
    doc.canvas.select((2, 2))
    assert doc.sel_chip.text() == "free site" and not doc.site_btn.isHidden()
    assert doc.site_btn.text() == "Add an island here" and "terminal" not in doc.site_btn.toolTip()
    tool = doc._add_island_here(sync=True)
    assert isinstance(tool, IslandTool) and tool is doc._island and not tool.isHidden() and doc._mode3d
    assert tool.disc() == 9, "the card edits the blank world, never the game's own Disc1"
    assert tool.center == pytest.approx(worldscan.block_center(2, 2))
    assert tool.blank_args() == ["--target-disc", "9", "--all-sea-target"]    # its writes go to the blank world


# ---------------------------------------------------------------- worlddoc: a sky pick after a land pick
def test_a_sky_pick_after_a_land_pick_leaves_no_teleport_and_a_true_copy_label(app, tmp_path, monkeypatch):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace import worldscan
    from ff9mapkit.workspace.worlddoc import WorldDoc
    monkeypatch.setattr(worldscan, "stock_context", lambda game: None)   # (no stock read, no cache written)
    game = _install(tmp_path)
    _land(game, WORLD, 1)
    went = []
    doc = WorldDoc(pick_palette("dark"), game_path_fn=lambda: game, drafts_root=tmp_path / "drafts",
                   on_teleport=lambda x, z: went.append((x, z)))
    doc.refresh(sync=True, folder=(game / WORLD, 1))
    doc._on_pick(((26.0, 3.2, -26.0), "Terrain"), sync=True)
    assert not doc.teleport_btn.isHidden() and doc.open_btn.isHidden()
    assert doc.copy_btn.text() == "Copy position"
    doc._on_pick(None, sync=True)                                # the sky
    assert doc.sel_title.text() == "Sky"
    assert doc.teleport_btn.isHidden(), "a dead Teleport button: there is no point to go to"
    doc.teleport_btn.click()
    assert went == []
    assert doc.copy_btn.text() == "Copy centre coords"          # what it copies now: the selected block's centre
    assert doc.copy_btn.isEnabled() and doc._selected == (0, 0)
    doc._copy_coords()
    assert _clip() == "32 -32"


# ---------------------------------------------------------------- worldterrain: Level follows the click again
def test_level_follows_the_click_again_once_the_card_closes(app, tmp_path):
    from .test_worldterrain import _answer, _card
    tool, _panel = _card(app, tmp_path, Scripted(_answer))
    tool.op_box.setCurrentIndex(tool.op_box.findData("flatten"))
    tool.place(396.0, -478.0, 6.26)
    assert tool.level.value() == 6.5
    tool.level.setValue(12.0)                                    # set by hand: it holds for this shape
    tool.place(410.0, -470.0, 9.1)
    assert tool.level.value() == 12.0
    tool.close_tool()                                            # put away: the next shape follows its click
    tool.open_tool()
    tool.place(410.0, -470.0, 9.1)
    assert tool.level.value() == 9.0
    tool.level.setValue(12.0)
    tool._timer.stop()
    tool._check()
    tool.accept_btn.click()                                      # accepted: a level TYPED by hand holds --
    assert tool.center is None and "In the draft" in tool.verdict_lbl.text()   # flatten the next spot to it
    tool.place(396.0, -478.0, 6.26)
    assert tool.level.value() == 12.0, "a typed flatten level was overwritten by the next click"
    tool.close_tool()
    tool.open_tool()
    tool.edit_row({"table": "terrain", "at": [396.0, -478.0], "radius": 10.0, "op": "flatten", "height": 26.0},
                  label="reshape", on_accepted=lambda *a: None, on_cancel=lambda *a: None)
    assert tool.level.value() == 26.0                            # an opened step holds its own height...
    tool.close_tool()                                            # ...until its card is put away
    tool.open_tool()
    tool.place(396.0, -478.0, 6.26)
    assert tool.level.value() == 6.5


# ---------------------------------------------------------------- worldforest: Copy command copies every call
def _terrain(app, tmp_path, run, *, disc=1, ask=None):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worldterrain import TerrainTool
    from ff9mapkit.workspace.worldview3d import WorldView3DPanel
    from .test_world_forestedit import _game, _mod
    game = _game(tmp_path)
    src = _mod(game, WORLD, ((0, 0),))
    empty = _empty_soup()
    tool = TerrainTool(pick_palette("dark"), WorldView3DPanel(pick_palette("dark")), game_fn=lambda: game,
                       source_fn=lambda: src, runner=run, drafts_root=tmp_path / "drafts", sync=True,
                       soup_fn=lambda folder: empty, disc_fn=lambda: disc, ask=ask or (lambda t, x: True))
    tool.open_tool()
    return tool


def test_copy_command_copies_both_calls_of_a_two_call_accept(app, tmp_path):
    """The reshape's Accept runs disc 1, then disc 4's own ground; Copy command copied the first call only."""
    from .test_worldterrain import _answer
    tool = _terrain(app, tmp_path, Scripted(_answer))
    tool.place(396.0, -478.0, 5.0)
    tool._timer.stop()
    tool._copy_command()
    assert "&&" not in _clip(), "Windows PowerShell 5.1 cannot parse && -- one call per line"
    calls = _clip().splitlines()
    assert len(calls) == 2, _clip()
    one, four = (c.split() for c in calls)
    assert one[:2] == ["ff9mapkit", "world-terrain"] and four[:2] == ["ff9mapkit", "world-terrain"]
    assert "--disc" not in one and four[four.index("--disc") + 1] == "4" and "--skip-mirror" in four
    for c in (one, four):
        assert "--dry-run" not in c and "--report-json" not in c
        assert any(a.endswith(f"{WORLD}.draft") for a in c)      # the draft, never the live folder
        cli.build_parser().parse_args(c[1:])                     # each a whole command


def test_copy_command_on_a_blank_world_is_its_one_call(app, tmp_path):
    from .test_worldterrain import _answer
    tool = _terrain(app, tmp_path, Scripted(_answer), disc=9)
    tool.place(396.0, -478.0, 5.0)
    tool._timer.stop()
    tool._copy_command()
    text = _clip()
    assert "&&" not in text and text.endswith("--target-disc 9") and "--skip-mirror" not in text


# ---------------------------------------------------------------- worldforest: no temp dir left behind
def _promote_too(kind, argv):
    from .test_worldterrain import _answer
    if "world-promote" in argv:
        return {"ok": True, "cells": [[6, 7]]}
    return _answer(kind, argv)


def test_check_accept_and_promote_leave_no_temp_dir(app, tmp_path, tmpdir_pinned):
    run = Scripted(_promote_too)
    tool = _terrain(app, tmp_path, run)
    tool.place(396.0, -478.0, 5.0)
    tool._timer.stop()
    tool._check()
    assert "Passes every gate" in tool.verdict_lbl.text()
    assert _left(tmpdir_pinned) == []                            # the check's verdict read: its dir gone
    tool.accept_btn.click()
    assert len(run.argvs) == 3 and "In the draft" in tool.verdict_lbl.text()
    assert _left(tmpdir_pinned) == []                            # both calls' verdicts read: the dir gone
    tool._promote()
    assert "world-promote" in run.argvs[-1] and "Promoted into" in tool.verdict_lbl.text()
    assert _left(tmpdir_pinned) == []
    tool._revert()
    assert "--revert" in run.argvs[-1] and _left(tmpdir_pinned) == []


def test_a_killed_check_s_temp_dir_goes_when_the_card_closes(app, tmp_path, tmpdir_pinned):
    from .test_worldterrain import _answer
    run = Scripted(_answer)
    run.hold = True                                              # the check runs and never ends
    tool = _terrain(app, tmp_path, run)
    tool.place(396.0, -478.0, 5.0)
    tool._timer.stop()
    tool._check()
    assert len(_left(tmpdir_pinned)) == 1                        # its dir, while it runs
    tool.close_tool()                                            # killed: its done never comes
    assert _left(tmpdir_pinned) == []


# ---------------------------------------------------------------- worldlandmark: Show in game and the Remove words
AT = (16.0, -16.0)                                               # cell (0, 0), block (0, 0)
WAY_OUT = {"cell": (0, 0), "event": 1, "at": (16, -16), "block": (0, 0), "worlds": ["world13"], "enters": DOOR,
           "route": "direct", "name": None, "world": 9013}


def _landmark(app, tmp_path, *, disc, placed=(), reload=True):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worldlandmark import LandmarkTool
    from ff9mapkit.workspace.worldview3d import WorldView3DPanel
    game = _install(tmp_path)
    _land(game, WORLD, disc)
    asked, reloads = [], []

    def plan(kind, argv):
        if "--remove" in argv:
            return {"ok": True, "dry_run": False, "removed": {**WAY_OUT, "world": 9013 if disc != 1 else None},
                    "refused": None, "words": ["the way out in cell (0, 0)", "its trigger out of 7 dispatcher files"]}
        return {"ok": True, "dry_run": kind == "check", "world": 9013 if disc != 1 else None, "enters": DOOR,
                "tiles": 12, "route": "direct", "words": [], "warnings": [], "refused": None, "written": []}

    def ask(title, text):
        asked.append((title, text))
        return True
    run = Scripted(plan)
    tool = LandmarkTool(pick_palette("dark"), WorldView3DPanel(pick_palette("dark")), game_fn=lambda: game,
                        source_fn=lambda: game / WORLD, runner=run, drafts_root=tmp_path / "drafts", sync=True,
                        soup_fn=lambda folder: _empty_soup(), disc_fn=lambda: disc, ask=ask,
                        outline_fn=lambda _key: {"fields": {DOOR: "FF9CustomMap"}, "placed": list(placed)},
                        on_reload=(lambda x, z: reloads.append((x, z))) if reload else None)
    tool.open_tool()
    return tool, run, asked, reloads


def _place(tool):
    tool.enters_box.setEditText(str(DOOR))
    tool.place(*AT, 3.0)
    tool._timer.stop()
    tool._check()
    assert tool.accept_btn.isEnabled(), tool.verdict_lbl.text()
    tool.accept_btn.click()


def test_a_blank_world_s_way_out_offers_the_show_in_game_its_words_name(app, tmp_path, tmpdir_pinned):
    """The words said "Show in game picks it up", but the card hid Show in game always."""
    tool, run, asked, reloads = _landmark(app, tmp_path, disc=9)
    assert tool.show_btn.isHidden()                              # nothing placed yet: nowhere to show
    _place(tool)
    assert "Show in game picks it up" in asked[-1][1]
    assert "Show in game picks it up" in tool.verdict_lbl.text()
    assert not tool.show_btn.isHidden(), "the words name a button the card hides"
    tool.show_btn.click()
    assert reloads == [AT]
    assert _left(tmpdir_pinned) == []                            # the landmark's jobs leave no dir either


def test_without_a_reload_the_words_never_name_show_in_game(app, tmp_path):
    tool, _run, asked, _reloads = _landmark(app, tmp_path, disc=9, reload=False)
    _place(tool)
    assert tool.show_btn.isHidden()
    for text in (asked[-1][1], tool.verdict_lbl.text()):
        assert "Show in game" not in text and "enter the world again" in text, text


def test_the_game_s_own_world_keeps_show_in_game_hidden(app, tmp_path):
    """A landmark of the game's own world is read at launch: no in-place reload picks it up."""
    tool, _run, _asked, _reloads = _landmark(app, tmp_path, disc=1)
    _place(tool)
    assert "Relaunch the game" in tool.verdict_lbl.text() and tool.show_btn.isHidden()


def test_removing_a_blank_world_s_way_out_asks_in_its_own_words(app, tmp_path):
    tool, run, asked, _reloads = _landmark(app, tmp_path, disc=9, placed=[WAY_OUT])
    tool.place(*AT, 3.0)
    tool._timer.stop()
    assert not tool.remove_btn.isHidden()
    tool._remove()
    title, text = asked[-1]
    assert title == "Remove the way out?"
    assert "blank world's script" in text and "relaunch" not in text and "name out of the table" not in text
    assert "--remove" in run.argvs[-1]
    assert "Show in game picks it up" in tool.verdict_lbl.text() and "no relaunch" in tool.verdict_lbl.text()


def test_removing_a_landmark_of_the_game_s_own_world_still_says_relaunch(app, tmp_path):
    tool, _run, asked, _reloads = _landmark(app, tmp_path, disc=1, placed=[{**WAY_OUT, "world": None,
                                                                            "name": "Waystation"}])
    tool.place(*AT, 3.0)
    tool._timer.stop()
    tool._remove()
    title, text = asked[-1]
    assert title == "Remove the landmark?" and '"Waystation"' in text and "relaunch" in text

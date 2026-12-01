"""Reshaping the ground from the World tab (``world/terrainedit.py``, ``workspace/worldterrain.py``): the one
command, the ghost, the map-edge law, ``world-terrain --report-json`` and a refusal that says where, the
``[[terrain]]`` recipe row (the same call as the command), the card, and THE ACCEPTANCE on real bytes
(install-gated): the card's two calls, the same calls typed by hand, and the recipe composed into a draft write the
same bytes on both discs."""
from __future__ import annotations

import json
import os
import warnings
from pathlib import Path

import numpy as np
import pytest

from ff9mapkit import cli
from ff9mapkit.world import draft as D
from ff9mapkit.world import fuse as FU
from ff9mapkit.world import mesh as M
from ff9mapkit.world import recipe as RC
from ff9mapkit.world import terrain as T
from ff9mapkit.world import terrainedit as TE

from .test_world_forestedit import _game, _mod
from .test_worldcoast import REAL_GAME, _pin  # noqa: F401  (the autouse install guard; the install resolved first)


# ---------------------------------------------------------------- the command and its row
def test_the_command_spells_each_operation_and_the_row_is_the_command():
    argv = TE.command("M", (396.04, -478.0), op="raise", radius=12, amount=2, report="r.json")
    assert argv == ["world-terrain", "--mod-folder", "M", "--at", "396,-478", "--radius", "12", "--raise", "2",
                    "--dry-run", "--report-json", "r.json"]
    a = cli.build_parser().parse_args(argv)
    assert (a.at, a.radius, a.raise_h, a.lower, a.flatten, a.falloff) == ([396.0, -478.0], 12.0, 2.0, None, False,
                                                                           "smooth")
    low = TE.command("M", (396.0, -478.0), op="lower", radius=8.5, amount=1.5, falloff="cone", dry_run=False)
    assert low == ["world-terrain", "--mod-folder", "M", "--at", "396,-478", "--radius", "8.5", "--lower", "1.5",
                   "--falloff", "cone"]
    flat = TE.command("M", (396.0, -478.0), op="flatten", radius=10, height=26.04, dry_run=False)
    assert flat == ["world-terrain", "--mod-folder", "M", "--at", "396,-478", "--radius", "10", "--flatten",
                    "--height", "26"]
    assert RC.row_for(TE.command("-", (396.0, -478.0), op="raise", radius=12, amount=2, dry_run=False)) == \
        {"table": "terrain", "at": [396.0, -478.0], "radius": 12.0, "op": "raise", "amount": 2.0}
    row = RC.row_for(low)
    assert row == {"table": "terrain", "at": [396.0, -478.0], "radius": 8.5, "op": "lower", "amount": 1.5,
                   "falloff": "cone"}
    assert RC.label(row) == "lower 1.5 over r8.5 at 396, -478" and RC.anchor(row) == (396.0, -478.0)
    row = RC.row_for(flat)
    assert row == {"table": "terrain", "at": [396.0, -478.0], "radius": 10.0, "op": "flatten", "height": 26.0}
    assert RC.label(row) == "level to y 26 over r10 at 396, -478"
    assert RC.canon({**row, "falloff": "smooth"}) == row and "terrain" in RC.EDITOR_TABLES
    with pytest.raises(ValueError, match="names the height"):
        TE.command("M", (1.0, -2.0), op="flatten", radius=10)
    with pytest.raises(ValueError, match="names its --height"):
        RC.row_for(["world-terrain", "--mod-folder", "-", "--at", "1,-2", "--radius", "10", "--flatten"])
    with pytest.raises(ValueError, match="not a ridge"):
        RC.row_for(["world-terrain", "--mod-folder", "-", "--radius", "10", "--raise", "2", "--ridge", "0", "0", "9",
                    "-9"])
    with pytest.raises(ValueError, match="the plain disc-1 reshape"):
        RC.row_for(["world-terrain", "--mod-folder", "-", "--at", "1,-2", "--radius", "10", "--raise", "2",
                    "--allow-steep"])


def test_accept_is_two_calls_disc_1_then_disc_4_s_own_ground():
    one, four = TE.commands("D", (396.0, -478.0), op="raise", radius=12, amount=2, report="a.json", report4="b.json")
    assert one[-2:] == ["--report-json", "a.json"] and "--disc" not in one and "--dry-run" not in one
    assert four[four.index("--disc") + 1] == "4" and "--skip-mirror" in four and four[-1] == "b.json"
    assert [a for a in four if a not in ("--disc", "4", "--skip-mirror", "b.json")] == \
        [a for a in one if a != "a.json"]


# ---------------------------------------------------------------- the ghost and the one cheap law
def test_the_ghost_is_the_stamp_the_falloff_draws():
    for kind in TE.FALLOFFS:
        t = np.linspace(0.0, 1.0, 21)
        assert np.allclose(TE.weight(t, kind), [M._falloff(float(v), kind) for v in t])   # the verb's own falloff
    tris, rim = TE.ghost((100.0, -200.0), op="raise", radius=12.0, amount=2.0, ground_y=5.0)
    assert rim.shape == (TE.SPOKES, 3) and np.allclose(rim[:, 1], 5.0)
    assert np.allclose(np.hypot(rim[:, 0] - 100.0, rim[:, 2] + 200.0), 12.0)
    assert abs(tris[..., 1].max() - 7.0) < 1e-9 and abs(tris[..., 1].min() - 5.0) < 1e-9   # a dome, 2 over the lawn
    dish, _r = TE.ghost((100.0, -200.0), op="lower", radius=12.0, amount=2.0, ground_y=5.0)
    assert abs(dish[..., 1].min() - 3.0) < 1e-9 and abs(dish[..., 1].max() - 5.0) < 1e-9
    plate, _r = TE.ghost((100.0, -200.0), op="flatten", radius=12.0, ground_y=5.0, height=8.0)
    assert abs(plate[..., 1].max() - 8.0) < 1e-9 and abs(plate[..., 1].min() - 5.0) < 1e-9
    assert np.hypot(tris[..., 0] - 100.0, tris[..., 2] + 200.0).max() <= 12.0 + 1e-9


def test_the_disc_must_stay_on_the_map():
    """``world-terrain`` does not wrap: across the seam it stops at the edge and leaves a step, so the card refuses
    there. The block rect is ``reshape``'s own."""
    assert TE.blocks((396.0, -478.0), 12.0) == [(6, 7)]
    assert TE.blocks((390.0, -450.0), 12.0) == [(5, 6), (6, 6), (5, 7), (6, 7)]
    assert T._block_index_range(390.0 - 12, 390.0 + 12, -450.0 - 12, -450.0 + 12) == (5, 6, 6, 7)
    ok = TE.preview((396.0, -478.0), 12.0)
    assert ok["ok"] and ok["blocks"] == [(6, 7)]
    seam = TE.preview((6.0, -478.0), 12.0)
    assert not seam["ok"] and "world's seam" in seam["why"] and seam["where"] == [(6.0, -478.0)]
    assert not TE.preview((1530.0, -478.0), 12.0)["ok"] and not TE.preview((400.0, -5.0), 12.0)["ok"]


# ---------------------------------------------------------------- the verdict, and a refusal that says where
def _stub_reshape(monkeypatch, calls, summary=None, raises=None):
    def reshape(mod, **kw):
        calls.append((str(mod), kw))
        if raises is not None:
            raise raises
        return summary or {"op": "raise", "radius": kw["radius"], "dry_run": kw["dry_run"], "disc": kw.get("disc", 1),
                           "blocks": [{"block": [6, 7], "moved": 101}, {"block": [5, 7], "moved": 20}],
                           "skipped_sea": [], "off_grid": [], "stacked_on": ["x"], "pinned": 38,
                           "walkability": {"[6, 7]": {"max_slope_deg": 25.0, "flank_warn": False,
                                                      "one_way_wall": False},
                                           "[5, 7]": {"max_slope_deg": 31.5, "flank_warn": True,
                                                      "one_way_wall": False}}, "entrances": []}
    monkeypatch.setattr(T, "reshape", reshape)


def test_report_json_carries_the_reshape_s_verdict(monkeypatch, tmp_path):
    calls = []
    _stub_reshape(monkeypatch, calls)
    game = _game(tmp_path)
    rep = tmp_path / "v.json"
    argv = ["--game", str(game)] + TE.command("M", (396.0, -478.0), op="raise", radius=20, amount=2, report=rep)
    assert cli.main(argv) == 0
    v = json.loads(rep.read_text())
    assert v["ok"] and v["dry_run"] and v["center"] == [396.0, -478.0] and v["blocks"] == [[6, 7], [5, 7]]
    assert v["report"] == {"op": "raise", "radius": 20.0, "moved": 121, "pinned": 38, "max_slope_deg": 31.5,
                           "flank_warn": True, "flatten_height": None, "stacked_on": 1, "skipped_sea": 0,
                           "entrances": []}
    assert calls[0][1]["at"] == (396.0, -478.0) and calls[0][1]["amount"] == 2.0 and calls[0][1]["dry_run"]
    # nothing under the disc: not a pass
    calls.clear()
    _stub_reshape(monkeypatch, calls, summary={"op": "raise", "radius": 4.0, "dry_run": True, "blocks": [],
                                               "skipped_sea": [], "off_grid": [], "stacked_on": []})
    assert cli.main(argv) == 2
    v = json.loads(rep.read_text())
    assert not v["ok"] and v["refused"]["gate"] == "ground" and "holds no corner of the ground" in \
        v["refused"]["message"]
    # a gate's refusal carries its gate and its place
    wall = {"rise": 6.1, "was": 0.4, "run": 2.0, "reach": 2.34375, "topograph": 0, "at": (16.5, -22.25)}
    _stub_reshape(monkeypatch, calls, raises=T.ReshapeRefused("walk", "ONE-WAY WALL in block (6, 7): ...",
                                                              where=[(400.5, -470.25)], wall=wall))
    assert cli.main(argv) == 2
    v = json.loads(rep.read_text())
    assert v["refused"]["gate"] == "walk" and v["refused"]["where"] == [[400.5, -470.25]]
    assert v["refused"]["text"] == "ONE-WAY WALL in block (6, 7): ..."        # the verb's own words, kept
    assert v["refused"]["message"] == ("it would leave a wall the party cannot climb back up: one edge would rise "
                                       "6.1u over 2u of ground, and the party climbs about 2.3u a step. Use a "
                                       "smaller amount, a wider radius or a softer edge")


def test_the_one_way_wall_refusal_marks_the_wall_in_world_coordinates():
    """The walk gate judges block-local vertices; its refusal names the WORLD point (the card marks it)."""
    from ff9mapkit.world.extract import CH_POS, CH_TAN, encode_id

    class Ter:
        pass
    ter = Ter()
    ter.chan_arrays = {CH_POS: [[10.0, 3.0, -10.0], [10.4, 9.0, -10.0], [10.0, 3.0, -10.4]],
                       CH_TAN: [[float(encode_id(topograph=0)), 0, 0, 1]] * 3}
    ter.tangents = ter.chan_arrays[CH_TAN]
    ter.tris = [[0, 1, 2]]
    with pytest.raises(T.ReshapeRefused, match="ONE-WAY WALL in block \\(6, 7\\)") as exc:
        T._walk_gate(ter, [3.0, 3.0, 3.0], (6, 7), {}, allow_steep=False)
    assert exc.value.gate == "walk" and exc.value.wall["rise"] == 6.0 and "cannot climb back up" in exc.value.plain()
    (wx, wz), = exc.value.where
    assert 384.0 + 9.9 <= wx <= 384.0 + 10.5 and -448.0 - 10.5 <= wz <= -448.0 - 9.9
    summary = {}
    T._walk_gate(ter, [3.0, 3.0, 3.0], (6, 7), summary, allow_steep=True)      # allowed: reported, not refused
    assert summary["walkability"]["[6, 7]"]["one_way_wall"]


# ---------------------------------------------------------------- the [[terrain]] row runs the command's own call
def test_the_terrain_row_is_the_command(monkeypatch, tmp_path):
    calls = []
    _stub_reshape(monkeypatch, calls)
    game = _game(tmp_path)
    for kw in (dict(op="raise", radius=20, amount=2), dict(op="lower", radius=8.5, amount=1.5, falloff="cone"),
               dict(op="flatten", radius=10, height=26.0, falloff="gauss")):
        calls.clear()
        argv = TE.command("Src", (396.0, -478.0), dry_run=False, **kw)
        assert cli.main(["--game", str(game)] + argv) == 0
        (_mod1, by_hand), = calls
        calls.clear()
        row = RC.row_for(argv)
        out = FU.compose_layout("Src", {"terrain": [{k: v for k, v in row.items() if k != "table"}]}, game=game)
        assert out["clean"], out["gates"]
        (_mod2, by_row), = calls
        same = ("at", "radius", "amount", "flatten", "height", "falloff", "dry_run")
        assert {k: by_row[k] for k in same} == {k: by_hand[k] for k in same}, kw
    bad = FU.compose_layout("Src", {"terrain": [{"at": [1.0, -2.0], "radius": 10.0, "op": "flatten"}]}, game=game)
    assert not bad["clean"] and "needs height" in bad["gates"][-1]["error"]
    bad = FU.compose_layout("Src", {"terrain": [{"at": [1.0, -2.0], "radius": 10.0, "op": "raise", "amount": 2.0,
                                                 "allow_steep": True}]}, game=game)
    assert not bad["clean"]                              # a key the row does not have is refused, not ignored


def test_the_replay_window_is_the_disc_s_blocks_and_their_ring():
    row = {"table": "terrain", "at": [390.0, -450.0], "radius": 12.0, "op": "raise", "amount": 2.0}
    assert RC.row_cells(row) == [(5, 6), (6, 6), (5, 7), (6, 7)]
    win = RC.replay_window({"row": row, "cells": []})
    assert {(5, 6), (6, 6), (5, 7), (6, 7)} <= win and (4, 5) in win and (7, 8) in win and (8, 8) not in win


# ---------------------------------------------------------------- the card
@pytest.fixture(scope="module")
def app():
    pytest.importorskip("PySide6", reason="GUI extra not installed")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _card(app, tmp_path, run):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worldterrain import TerrainTool
    from ff9mapkit.workspace.worldview3d import WorldView3DPanel
    from ff9mapkit.world.forestedit import SoupIndex
    game = _game(tmp_path)
    src = _mod(game, "FF9CustomMap-world", ((0, 0),))
    panel = WorldView3DPanel(pick_palette("dark"))
    empty = SoupIndex({"pos": np.zeros((0, 3)), "tris": np.zeros((0, 3), dtype=np.int64), "meta": [], "coast": [],
                       "blocks": []})                    # stock land: the folder holds no kit island there
    tool = TerrainTool(pick_palette("dark"), panel, game_fn=lambda: game, source_fn=lambda: src, runner=run,
                       drafts_root=tmp_path / "drafts", sync=True, soup_fn=lambda folder: empty)
    tool.open_tool()
    return tool, panel


def _answer(kind, argv):
    return {"ok": True, "dry_run": kind == "check", "center": [396.0, -478.0], "blocks": [[6, 7], [5, 7]],
            "written": [], "refused": None,
            "report": {"op": "raise", "radius": 20.0, "moved": 121, "pinned": 38, "max_slope_deg": 25.0,
                       "flank_warn": False, "flatten_height": None, "stacked_on": 0, "skipped_sea": 0,
                       "entrances": []}}


def test_the_card_stamps_a_raise_checks_it_and_writes_both_discs(app, tmp_path):
    from .test_worldforest import Scripted
    run = Scripted(_answer)
    tool, panel = _card(app, tmp_path, run)
    assert "Click the land you want to reshape" in tool.verdict_lbl.text()
    assert tool.level.isHidden() and not tool.amount.isHidden()
    tool.radius.setValue(20.0)
    tool.place(396.0, -478.0, 5.0)
    ghost, rim = TE.ghost((396.0, -478.0), op="raise", radius=20.0, amount=2.0, ground_y=5.0)
    assert np.allclose(panel._overlays[0][0], ghost.reshape(-1, 3))      # the stamp, on the ground that was clicked
    assert np.allclose(panel._ghost["poly"], rim[:, [0, 2]])
    tool._timer.stop()
    tool._check()
    (argv,) = run.argvs
    assert argv[5:] == TE.command(tool.draft(), (396.0, -478.0), op="raise", radius=20.0, amount=2.0, dry_run=True,
                                  report=argv[-1])
    text = tool.verdict_lbl.text()
    assert "Passes every gate at x 396, z -478: 121 ground corners move over 2 blocks" in text
    assert "38 held where the land meets water" in text
    tool.accept_btn.click()
    one, four = run.argvs[1], run.argvs[2]               # Accept: disc 1, then disc 4's own ground
    assert "--disc" not in one and four[four.index("--disc") + 1] == "4" and "--skip-mirror" in four
    assert D.recipe_rows(tool.draft()) == [{"table": "terrain", "at": [396.0, -478.0], "radius": 20.0, "op": "raise",
                                            "amount": 2.0}]
    assert tool._last_center == (396.0, -478.0)


def test_level_follows_the_ground_you_click_until_you_set_it(app, tmp_path):
    from .test_worldforest import Scripted
    run = Scripted(_answer)
    tool, panel = _card(app, tmp_path, run)
    tool.op_box.setCurrentIndex(tool.op_box.findData("flatten"))
    assert tool.amount.isHidden() and not tool.level.isHidden() and tool.amount_lbl.isHidden()
    tool.place(396.0, -478.0, 6.26)
    assert tool.level.value() == 6.5                     # the clicked ground's height, on the half unit
    assert tool._cmd("-", dry_run=False)[7:] == ["--flatten", "--height", "6.5"]
    tool.place(410.0, -470.0, 9.1)
    assert tool.level.value() == 9.0                     # still following the click
    tool.level.setValue(12.0)                            # set by hand: it stays
    tool.place(396.0, -478.0, 6.26)
    assert tool.level.value() == 12.0
    assert tool.row() == {"table": "terrain", "at": [396.0, -478.0], "radius": 12.0, "op": "flatten", "height": 12.0}
    plate = panel._overlays[0][0]
    assert abs(plate[:, 1].max() - 12.0) < 1e-9          # the ghost: a plate at the level


def test_the_card_refuses_the_map_s_edge_and_says_a_gate_s_refusal(app, tmp_path):
    from .test_worldforest import Scripted

    def refuse(kind, argv):
        return {"ok": False, "dry_run": True, "center": [396.0, -478.0], "blocks": [], "written": [], "report": None,
                "refused": {"gate": "walk", "message": "it would leave a wall the party cannot climb back up",
                            "detail": "", "where": [[400.0, -470.0]]}}
    run = Scripted(refuse)
    tool, panel = _card(app, tmp_path, run)
    tool.place(6.0, -478.0, 3.0)
    tool._timer.stop()
    tool._check()
    assert not run.argvs and "does not carry across the world's seam" in tool.verdict_lbl.text()
    tool.place(396.0, -478.0, 3.0)
    tool._timer.stop()
    tool._check()
    assert len(run.argvs) == 1
    assert ("Refused by the one-way wall gate: it would leave a wall the party cannot climb back up. The marks "
            "show where.") in tool.verdict_lbl.text()
    assert not tool.accept_btn.isEnabled()


def test_the_card_opens_a_placed_reshape_again(app, tmp_path):
    from .test_worldforest import Scripted
    tool, _p = _card(app, tmp_path, Scripted(_answer))
    for row in ({"table": "terrain", "at": [396.0, -478.0], "radius": 8.5, "op": "lower", "amount": 1.5,
                 "falloff": "cone"},
                {"table": "terrain", "at": [396.0, -478.0], "radius": 10.0, "op": "flatten", "height": 26.0}):
        tool.edit_row(row, label="reshape", on_accepted=lambda *a: None, on_cancel=lambda *a: None)
        assert RC.canon(tool.row()) == RC.canon(row)
        tool._end_edit()
    with pytest.raises(ValueError, match="not one the card offers"):
        tool.load_row({"table": "terrain", "at": [1.0, -2.0], "radius": 10.0, "op": "ridge", "amount": 1.0})


def test_the_menu_opens_the_reshape_card(app):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worlddoc import WorldDoc
    doc = WorldDoc(pick_palette("dark"))
    act = doc.tool_actions["terrain"]
    assert act.text() == "Reshape the ground" and "world-terrain holds every seam" in act.toolTip()
    assert doc.EDIT_CARDS["terrain"] == "terrain" and hasattr(doc, "open_terrain")
    assert set(doc.EDIT_CARDS) == set(RC.EDITABLE_TABLES)                 # every editable table has its card


# ---------------------------------------------------------------- THE ACCEPTANCE, on real bytes
def _bytes(root: Path) -> dict:
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in (root / "FF9_Data" / "WorldMap").rglob("*.ff9mesh") if ".bak-" not in p.name}


def test_the_card_s_calls_the_hand_typed_calls_and_the_recipe_write_the_same_ground(tmp_path):
    """Drafts of a scratch folder OUTSIDE the install; the reshape reads the install's stock ground (--game). Three
    ways to the same edit -- the card's two calls, the two calls typed by hand, the recipe composed into a draft --
    and one set of bytes, on disc 1 and disc 4."""
    if REAL_GAME is None:
        warnings.warn("the reshape card's identity went unchecked on real bytes: no FF9 install + UnityPy. Re-run in "
                      "the MAIN repo (C:/gd/Dream-World-IX/ff9mapkit).", UserWarning)
        pytest.skip("needs the FF9 install + UnityPy")
    scratch = _game(tmp_path)                            # made first: a missing folder must never resolve elsewhere
    src = _mod(scratch, "Src", ((0, 0),))
    assert src.is_relative_to(tmp_path)
    at, kw = (396.0, -478.0), dict(op="raise", radius=20.0, amount=2.0)
    built = {}
    for name in ("card", "hand"):
        d = D.ensure_draft(src, game=scratch, root=tmp_path / f"drafts_{name}")
        assert Path(d).is_relative_to(tmp_path)
        calls = TE.commands(d, at, **kw) if name == "card" else [
            ["world-terrain", "--mod-folder", str(d), "--at", "396", "-478", "--radius", "20", "--raise", "2"],
            ["world-terrain", "--mod-folder", str(d), "--at", "396,-478", "--radius", "20", "--raise", "2", "--disc",
             "4", "--skip-mirror"]]
        for argv in calls:
            assert cli.main(["--game", str(REAL_GAME)] + [str(a) for a in argv]) == 0
        built[name] = _bytes(Path(d))
    d = D.ensure_draft(src, game=scratch, root=tmp_path / "drafts_recipe")
    row = RC.row_for(TE.command("-", at, dry_run=False, **kw))
    out = FU.compose_layout(str(d), {"terrain": [{k: v for k, v in row.items() if k != "table"}]},
                            game=str(REAL_GAME), allow_overwrite=True)
    assert out["clean"], out["gates"]
    built["recipe"] = _bytes(Path(d))
    moved = {p for p in built["card"] if "Block[6][7] Terrain" in p or "Block[5][7] Terrain" in p}
    assert {p.split("/")[2] for p in moved} == {"Disc1", "Disc4"}        # both discs written
    assert built["card"] == built["hand"] == built["recipe"]
    # ...and it is a reshape: the same vertex count as stock, heights moved, nothing else
    from ff9mapkit.world import extract as X
    stock = X.read_block(6, 7, disc=1, part="terrain", game=REAL_GAME)
    mine = M.read_ff9mesh(next(Path(d).rglob("Disc1/**/Block[[]6[]][[]7[]] Terrain.ff9mesh")))
    assert len(mine["verts"]) == len(stock.verts)
    dy = [m[1] - s[1] for m, s in zip(mine["verts"], stock.verts)]
    assert max(dy) > 0.05 and min(dy) >= -1e-5 and max(dy) <= 2.0 + 1e-5     # raised, never past the amount
    assert all(abs(m[0] - s[0]) < 1e-5 and abs(m[2] - s[2]) < 1e-5 for m, s in zip(mine["verts"], stock.verts))

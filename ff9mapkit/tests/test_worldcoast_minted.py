"""The coast card on a MINTED island (overworld editor rung C38, the card side): a click on the coast of an island the
draft's own recipe minted shapes a stretch of it -- the card names the island step, draws its coast with the stretch
that moves, offers how far along the coast (Width) and how far out or in (Move), Checks the island's own command with
the edit appended (``world-island --coast-edit``, a dry run), and Accepts it as an EDIT OF THE ISLAND STEP through the
recipe bar's own lift and put-back. The stock morphs stay exactly as they are on stock coast (test_worldcoast.py).

Hermetic: a tmp install, the draft's steps recorded with fake bytes, scripted runners (the card's island jobs and the
bar's world-fuse put-backs). THE CALL-SITE LAW: every new mechanism is spent here at the call site the user reaches --
the click, the handles, Check, Accept, the bar's Edit, the blank world's menu."""
from __future__ import annotations

import json
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from ff9mapkit.world import coastedit as CE
from ff9mapkit.world import draft as D
from ff9mapkit.world import mesh as M
from ff9mapkit.world import recipe as RC
from ff9mapkit.world import sketch as SK

from .test_world_forestedit import _game, _mod
from .test_world_interior import GRASS, _MAIN_U, _bm
from .test_worldcoast import REAL_GAME, _pin  # noqa: F401  (the autouse install guard; the install resolved first)

ROLLED = {"table": "island", "center": [96.0, -160.0], "seed": 5.0}            # r24: block (1, 2) alone
DRAWN = {"table": "island", "sketch": [[66.0, -180.0], [130.0, -174.0], [96.0, -124.0]], "seed": 9.0}
FOREST = {"table": "forest", "center": [800.0, -300.0], "donor": "15,15"}    # a later step, far off


@pytest.fixture(scope="module")
def app():
    pytest.importorskip("PySide6", reason="GUI extra not installed")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _write(d, blk, y, part="Terrain", disc=1):
    """A fake file at block ``blk`` of draft ``d`` (its bytes vary with ``y``): what a step writes."""
    M.deploy_override(_bm([(((0, y, 0), (4, y, 0), (0, y, -4)), GRASS, _MAIN_U)], name=f"Block[{blk[0]}][{blk[1]}] "
                           f"{part}", x=blk[0], y=blk[1]), mod_folder=str(d), game=d.parent.parent / "game",
                      part=part, disc=disc)


def _step(d, row, blocks, y=3.2, disc=1):
    """Record ``row`` as a step of draft ``d``, its fake bytes at ``blocks``."""
    D.begin_step(d, blocks)
    for b in blocks:
        _write(d, b, y, disc=disc)
    D.commit_step(d, row, RC.label(row))


def _tree(d) -> dict:
    return {p.relative_to(d).as_posix(): p.read_bytes() for p in (Path(d) / "FF9_Data").rglob("*.ff9mesh")}


class Fuse:
    """The bar's jobs: its world-fuse put-backs scripted (each row composed again writes nothing new, or, ``refuse``,
    refuses on the new ground), its world-promote (an in-game step's chain) run here, as the CLI runs it."""

    def __init__(self):
        self.argvs, self.refuse = [], False

    def start(self, argv, cwd, done):
        argv = [str(a) for a in argv]
        self.argvs.append(argv)
        if "world-promote" in argv:
            from ff9mapkit import cli
            done(cli.main(argv[3:]), "")
            return
        done(2, "the forest's ground is gone") if self.refuse else done(0, "")

    def kill(self):
        pass

    def busy(self):
        return False


def _island_answer(writes):
    """The island job's verdict, as world-island --report-json writes it (coast_edit included); an Accept writes the
    island's fake bytes again (moved: so the step keeps its block)."""
    def answer(kind, argv):
        eds = [SK.parse_coast_edit(a.split("=", 1)[1]) for a in argv if str(a).startswith("--coast-edit=")]
        if kind == "accept":
            d = Path(argv[argv.index("--mod-folder") + 1])
            writes.append(argv)
            _write(d, (1, 2), 3.2 + 0.1 * len(eds), disc=9 if "--target-disc" in argv else 1)
        return {"ok": True, "dry_run": kind == "check", "center": [96.0, -160.0], "seed": 5.0, "blocks": [[1, 2]],
                "written": [], "report": {"clean": True}, "refused": None,
                "coast_edits": [list(e) for e in eds],
                "coast_edit": {"edits": [{"at": [e[0], e[1]], "width": e[2], "depth": e[3], "points": 21,
                                          "most": abs(e[3])} for e in eds],
                               "moved": 21, "stretch": [1.0], "stamps_kept": 2, "stamps_dropped": [], "pin_s": 0.2}}
    return answer


def _empty_soup():
    from ff9mapkit.world.forestedit import SoupIndex
    return SoupIndex({"pos": np.zeros((0, 3)), "tris": np.zeros((0, 3), dtype=np.int64), "meta": [], "coast": [],
                      "blocks": []})


def _doc(app, tmp_path, rows, *, disc=1, cells=None):
    """The World tab on a tmp install whose draft holds ``rows`` as steps (an island at block (1, 2), the rest far
    off, or each at its ``cells``), the coast card's jobs and the bar's put-backs scripted."""
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worlddoc import WorldDoc
    from .test_worldforest import Scripted
    game = _game(tmp_path)
    src = _mod(game, "FF9CustomMap-world", ((0, 0),))
    writes = []
    run, fuse = Scripted(_island_answer(writes)), Fuse()
    empty = _empty_soup()
    doc = WorldDoc(pick_palette("dark"), game_path_fn=lambda: game, drafts_root=tmp_path / "drafts",
                   coast_runner=run, coast_seams={"sync": True, "stack_fn": lambda: [], "soup_fn": lambda f: empty,
                                                  "land_fn": lambda: set()},
                   recipe_runner=fuse, recipe_seams={"ask": lambda t, x: True})
    doc._census, doc._game = SimpleNamespace(root=src), game
    doc._disc = disc
    d = D.ensure_draft(src, game=game, root=tmp_path / "drafts", disc=disc)
    for n, row in enumerate(rows):
        blocks = cells[n] if cells else [(1, 2)] if row["table"] == "island" else [(12, 4)]
        _step(d, row, blocks, y=3.2 + n, disc=9 if disc != 1 else 1)
    doc.set_view_mode("3d", sync=True)
    return doc, d, run, fuse


def _coast_point(row, frac, edits=None):
    r = CE.ring(row, edits)
    return tuple(float(v) for v in r[int(len(r) * frac) % len(r)])


# ---------------------------------------------------------------- the kit half: which island, which edit, the command
@pytest.mark.parametrize("row", [ROLLED, DRAWN], ids=["rolled", "drawn"])
def test_a_click_names_the_island_step_whose_coast_it_is_on(row):
    steps = [{"row": FOREST, "cells": [[12, 4]]}, {"row": row, "cells": [[1, 2]]}]
    x, z = _coast_point(row, 0.3)
    hit = CE.island_at(steps, x + 2.0, z)
    assert hit["k"] == 1 and hit["on_coast"] and hit["why"] is None and hit["d"] <= CE.MINTED_REACH
    cx, cz = np.mean(CE.ring(row), axis=0)
    mid = CE.island_at(steps, float(cx), float(cz))       # the island's middle: named, not its coast
    assert mid["k"] == 1 and not mid["on_coast"]
    assert CE.island_at(steps, 500.0, -500.0) is None    # open sea
    assert CE.island_at([{"row": {"table": "prefab", "name": "x", "cell": [1, 2]}, "cells": [[1, 2]]}],
                        100.0, -150.0)["why"].startswith("this land came in a prefab")
    px, pz = CE.snap(CE.ring(row), x + 2.0, z)            # the coast point: the ring point the mint's edit picks
    r = [tuple(p) for p in CE.ring(row)]
    assert SK.nearest_vertex(r, px, pz) == SK.nearest_vertex(r, x + 2.0, z) and (px, pz) == (round(px, 1),
                                                                                             round(pz, 1))


def test_the_command_is_the_island_s_own_with_the_edit_appended():
    e1, e2 = (*_coast_point(ROLLED, 0.25), 40.0, 4.0), (*_coast_point(ROLLED, 0.75), 32.0, -3.5)
    one = CE.island_command(ROLLED, [e1], "D", dry_run=True, report="r.json", allow_overwrite=True)
    assert one == ["world-island", "--mod-folder", "D", "--center", "96,-160", "--seed", "5",
                   f"--coast-edit={SK.fmt_coast_edit(e1)}", "--allow-overwrite", "--dry-run", "--report-json", "r.json"]
    row = RC.row_for(CE.island_command(ROLLED, [e1], "-", dry_run=False))
    assert row == {**ROLLED, "coast_edits": [[round(v, 1) for v in e1]]} and CE.carried(row) is None
    two = RC.row_for(CE.island_command(row, CE.edits_with(row, edit=e2), "-", dry_run=False))
    assert len(two["coast_edits"]) == 2 and two["coast_edits"][0] == row["coast_edits"][0]     # the list grows
    assert RC.row_for(CE.island_command(two, CE.edits_with(two, pick=0, remove=True), "-", dry_run=False)) \
        == {**ROLLED, "coast_edits": [two["coast_edits"][1]]}
    assert "coast_edits" not in RC.row_for(CE.island_command(row, [], "-", dry_run=False))   # all gone: the island
    with pytest.raises(ValueError, match="plain disc-1 mint"):                                # a row never carries
        RC.row_for(CE.island_command(row, [e1], "-", dry_run=False, allow_overwrite=True))    # the overwrite


def test_a_row_the_card_cannot_write_back_is_refused_in_words():
    for odd, words in (({"relief_amp": 2.0}, "rolling relief"), ({"rim_run": 1.5}, "a wall run of its own"),
                       ({"patches": 0}, "meadow patches"), ({"seed": 5.5}, "would not write its island step back")):
        why = CE.carried({**ROLLED, **odd})
        assert words in why and "_" not in why, why
    assert CE.carried({"table": "forest"}) == "it is not an island step"


def test_a_placed_edit_is_picked_by_its_marker_and_the_ghost_is_the_stretch():
    e1 = (*CE.snap(CE.ring(ROLLED), *_coast_point(ROLLED, 0.25)), 40.0, 6.0)
    row = {**ROLLED, "coast_edits": [list(e1)]}
    (mx, mz), = CE.placed_points(row)
    assert math_dist((mx, mz), e1[:2]) == pytest.approx(6.0, abs=0.5)    # the marker stands on the pushed coast
    assert CE.pick_edit(row, mx + 1.0, mz) == 0 and CE.pick_edit(row, *e1[:2]) == 0
    assert CE.pick_edit(row, *_coast_point(row, 0.75)) is None           # far round the coast: a new stretch
    ch = CE.change(row, [])                                               # taking it out moves its stretch back
    assert len(ch["runs"]) == 1 and np.allclose(ch["after"], CE.ring(ROLLED))
    tris, rim = CE.band(ch["before"], ch["after"], ch["runs"][0], 3.2)
    assert tris.shape == (2 * (len(ch["runs"][0]) + 1), 3, 3) and np.allclose(tris[:, :, 1], 3.2)
    assert rim.shape == (2 * len(ch["runs"][0]) + 2, 3)                  # the new coast out, the old back
    bad = CE.change(row, CE.edits_with(row, edit=(*e1[:2], 40.0, 30.0)))
    assert bad["after"] is None and "push out at most 12u" in bad["why"]


def math_dist(a, b):
    return float(np.hypot(a[0] - b[0], a[1] - b[1]))


# ---------------------------------------------------------------- the card: a click, the handles, Check, Accept
def test_a_click_on_a_minted_coast_shows_the_stretch_and_checks_the_island_s_own_command(app, tmp_path):
    doc, d, run, _fuse = _doc(app, tmp_path, [ROLLED, FOREST])
    tool = doc.open_coast(sync=True)
    x, z = _coast_point(ROLLED, 0.25)
    tool.place(x + 1.5, z, 3.2)
    assert tool.minted() and tool._isl["k"] == 0 and tool._pick is None
    assert not tool.width.isHidden() and not tool.move.isHidden() and tool.verb_box.isHidden() \
        and tool.depth.isHidden() and tool.remove_btn.isHidden()
    assert (tool.width.minimum(), tool.width.maximum()) == SK.EDIT_WIDTH
    assert (tool.move.minimum(), tool.move.maximum()) == SK.EDIT_DEPTH
    assert tool.way_lbl.text() == "push out" and tool.window_lbl.text() == "Step 1: new stretch"
    pt = CE.snap(CE.ring(ROLLED), x + 1.5, z)
    assert tool.center == pt and tool.width.isEnabled() and tool.move.isEnabled()
    ghost = doc._view3d._ghost
    ch = CE.change(ROLLED, [(*pt, CE.NEW_WIDTH, CE.NEW_DEPTH)])
    assert ghost["center"] == pt and np.allclose(ghost["poly"], CE.band(ch["before"], ch["after"], ch["runs"][0],
                                                                        3.2)[1][:, [0, 2]])
    assert len(doc._view3d._overlays) == 2 + 1           # the stretch (fill, outline), the island's coast
    tool._timer.stop()
    tool._check()
    (argv,) = run.argvs
    assert argv[5:] == CE.island_command(ROLLED, [(*pt, 40.0, 4.0)], tool.draft(), dry_run=True, report=argv[-1],
                                         allow_overwrite=True)
    text = tool.verdict_lbl.text()
    assert text.startswith("Passes the island's gates: 21 coast points move out, 4 u at most, over 40 u of shore.")
    assert text.endswith("Accept writes island step 1 again with it; the 1 step after it goes back on top.")
    assert tool.accept_btn.isEnabled()
    tool.move.setValue(-3.0)                             # pull it in: the words follow, the check is new
    assert tool.way_lbl.text() == "pull in" and not tool.accept_btn.isEnabled()


def test_accept_is_an_edit_of_the_island_step_and_undo_and_redo_walk_it(app, tmp_path):
    doc, d, run, fuse = _doc(app, tmp_path, [ROLLED, FOREST])
    before = _tree(d)
    tool = doc.open_coast(sync=True)
    pt = CE.snap(CE.ring(ROLLED), *_coast_point(ROLLED, 0.25))
    tool.place(*pt, 3.2)
    tool._timer.stop()
    tool._check()
    tool.accept_btn.click()
    acc = run.argvs[-1]                                   # written on the LIFTED draft: no dry run, no overwrite
    assert "--dry-run" not in acc and "--allow-overwrite" not in acc
    assert acc[5:-2] == CE.island_command(ROLLED, [(*pt, 40.0, 4.0)], tool.draft(), dry_run=False)
    h = D.history(d)
    assert h["edit"] is None and h["cursor"] == 2         # the island step edited in its place, the forest on top
    assert D.recipe_rows(d) == [{**ROLLED, "coast_edits": [[pt[0], pt[1], 40.0, 4.0]]}, FOREST]
    assert "Edited step 1" in doc._recipe.status_lbl.text()
    edited = _tree(d)
    assert edited != before
    assert not tool.isHidden() and not tool.editing() and not tool.minted()   # back for the next stretch
    doc._recipe.undo_btn.click()
    doc._recipe.undo_btn.click()
    assert D.history(d)["cursor"] == 0
    doc._recipe.redo_btn.click()
    doc._recipe.redo_btn.click()
    assert _tree(d) == edited and D.recipe_rows(d)[0]["coast_edits"] == [[pt[0], pt[1], 40.0, 4.0]]


def test_edits_stack_and_a_placed_one_moves_or_comes_out(app, tmp_path):
    e1 = (*CE.snap(CE.ring(ROLLED), *_coast_point(ROLLED, 0.25)), 40.0, 4.0)
    shaped = {**ROLLED, "coast_edits": [list(e1)]}
    doc, d, run, _fuse = _doc(app, tmp_path, [shaped, FOREST])
    tool = doc.open_coast(sync=True)
    far = CE.snap(CE.ring(shaped), *_coast_point(shaped, 0.7))
    tool.place(*far, 3.2)                                 # another stretch: the list grows
    assert tool._pick is None and "(1 shaped)" in tool.window_lbl.text()
    tool.move.setValue(-2.5)
    tool._timer.stop()
    tool._check()
    assert [a for a in run.argvs[-1] if a.startswith("--coast-edit=")] == [
        f"--coast-edit={SK.fmt_coast_edit(e1)}", f"--coast-edit={SK.fmt_coast_edit((*far, 40.0, -2.5))}"]
    (mx, mz), = CE.placed_points(shaped)
    tool.place(mx, mz, 3.2)                               # its marker: the placed stretch, its own handles
    assert tool._pick == 0 and tool.center == e1[:2] and (tool.width.value(), tool.move.value()) == (40.0, 4.0)
    assert not tool.remove_btn.isHidden() and "stretch 1 of 1" in tool.window_lbl.text()
    n = len(run.argvs)
    tool._timer.stop()
    tool._check()                                         # as it is: nothing to judge, nothing to write
    assert len(run.argvs) == n and not tool.accept_btn.isEnabled()
    assert tool.verdict_lbl.text().startswith("Stretch 1 as it is: drag it along the coast")
    made = CE.change(shaped, [list(e1)], base=[])         # its ghost: the land the stretch made, outlined
    assert np.allclose(doc._view3d._ghost["poly"], CE.band(made["before"], made["after"], made["runs"][0],
                                                           3.2)[1][:, [0, 2]])
    assert [o[1] for o in doc._view3d._overlays[2:]][-1] != [o[1] for o in doc._view3d._overlays[2:]][0]   # warn pin
    moved = CE.snap(CE.ring(ROLLED), *_coast_point(ROLLED, 0.3))
    tool.drop_at(moved[0] + 0.7, moved[1])                # dragged along the coast: it moves there
    assert tool.center == CE.snap(CE.edit_base(shaped, 0), moved[0] + 0.7, moved[1])
    tool._timer.stop()
    tool._check()
    assert [a for a in run.argvs[-1] if a.startswith("--coast-edit=")] == [
        f"--coast-edit={SK.fmt_coast_edit((*tool.center, 40.0, 4.0))}"]
    tool.remove_btn.click()                               # taken out: the island with no edit at all
    assert not tool.width.isEnabled() and not tool.move.isEnabled()      # it comes out: its handles wait
    tool._timer.stop()
    tool._check()
    assert not [a for a in run.argvs[-1] if a.startswith("--coast-edit=")]
    assert "stretch 1 taken out" in tool.verdict_lbl.text()
    tool.accept_btn.click()
    assert D.recipe_rows(d) == [ROLLED, FOREST]


def test_the_bar_s_edit_of_a_shaped_island_opens_the_coast_card_and_says_it_back(app, tmp_path):
    e1 = (*CE.snap(CE.ring(DRAWN), *_coast_point(DRAWN, 0.4)), 24.0, -2.0)
    shaped = {**DRAWN, "coast_edits": [list(e1)]}
    doc, d, run, _fuse = _doc(app, tmp_path, [shaped, FOREST])
    bar = doc._recipe
    bar.select(0)
    bar.edit_btn.click()
    tool = doc._coast
    assert tool is not None and tool.editing() and tool.minted() and tool._isl["lifted"] and tool._pick == 0
    assert RC.canon(tool.row()) == RC.canon(shaped) and tool.title_lbl.text() == "Edit coast"
    assert D.history(d)["edit"] is not None                # lifted: the Check judges the island without the overwrite
    tool._timer.stop()
    tool._check()
    assert "--allow-overwrite" not in run.argvs[-1] and "--dry-run" in run.argvs[-1]
    tool.width.setValue(32.0)                             # retuned, then Accept the edit
    tool._timer.stop()
    tool._check()
    tool.accept_btn.click()
    assert D.recipe_rows(d)[0]["coast_edits"] == [[e1[0], e1[1], 32.0, -2.0]] and D.history(d)["edit"] is None
    # an island step the card cannot say back is refused in words, and the draft goes back
    _step(d, {**ROLLED, "center": [300.0, -300.0], "rim_run": 1.5, "coast_edits": [[320.0, -300.0, 30.0, 2.0]]},
          [(4, 4)])
    bar.select(2)
    bar.edit_btn.click()
    assert "Not opened in its card: its island step has a wall run of its own" in bar.status_lbl.text()
    assert D.history(d)["edit"] is None and D.history(d)["cursor"] == 3


def test_an_edit_that_reaches_a_block_another_step_holds_is_refused_before_any_job(app, tmp_path):
    doc, d, run, _fuse = _doc(app, tmp_path, [ROLLED, FOREST])
    _write(d, (2, 2), 1.0)                                # another edit holds the block east of the island
    tool = doc.open_coast(sync=True)
    east = max(CE.ring(ROLLED), key=lambda p: p[0])
    tool.place(float(east[0]), float(east[1]), 3.2)
    tool.width.setValue(60.0)
    tool.move.setValue(12.0)                              # pushed out past x = 128, into block (2, 2)
    tool._timer.stop()
    tool._check()
    assert not run.argvs and "Not this stretch: block (2, 2) already holds an edit" in tool.verdict_lbl.text()


def test_a_click_on_the_island_s_middle_asks_for_its_coast_and_stock_still_scans_windows(app, tmp_path):
    from .test_worldcoast import CLIFF
    doc, d, run, _fuse = _doc(app, tmp_path, [ROLLED])
    scans = []
    doc._coast_seams["outline_fn"] = lambda cell: [] if cell == "-" else (scans.append(cell) or [CLIFF])
    tool = doc.open_coast(sync=True)
    tool.place(96.0, -160.0, 3.2)                         # the island's middle
    assert tool.minted() and tool.center is None and "click its coast" in tool.window_lbl.text()
    assert not tool.width.isEnabled() and not tool.move.isEnabled()      # no stretch named: nothing to set
    assert "Click this island's coast" in tool.verdict_lbl.text() and not scans
    assert len(doc._view3d._overlays) == 1                # its coast drawn, nothing to drag
    tool.place(205.0, -521.0, 2.0)                        # a stock coast: the windows, as before (rung C5)
    assert not tool.minted() and scans == ["3,8"] and not tool.verb_box.isHidden() and tool.width.isHidden()


def test_a_later_step_that_refuses_on_the_new_ground_leaves_the_draft_as_it_was(app, tmp_path):
    """The put-back is the bar's own: a step after the island that refuses on the edited ground (composed again by
    world-fuse) cancels the edit, the draft exactly as it was, and the card comes back for another try."""
    on = {"table": "forest", "center": [100.0, -150.0], "donor": "15,15"}     # on the island: it reads its block
    doc, d, run, fuse = _doc(app, tmp_path, [ROLLED, on], cells=[[(1, 2)], [(1, 2)]])
    fuse.refuse = True
    before = _tree(d)
    tool = doc.open_coast(sync=True)
    tool.place(*CE.snap(CE.ring(ROLLED), *_coast_point(ROLLED, 0.25)), 3.2)
    tool._timer.stop()
    tool._check()
    tool.accept_btn.click()
    assert fuse.argvs and fuse.argvs[-1][5] == "world-fuse"                   # the forest composed again: refused
    text = doc._recipe.status_lbl.text()
    assert text.startswith("Not edited: on the new ground, forest") and "exactly as it was" in text, text
    assert _tree(d) == before and D.recipe_rows(d) == [ROLLED, on] and D.history(d)["edit"] is None
    assert not tool.isHidden() and not tool.editing()


def test_an_island_step_in_the_game_comes_out_for_the_edit_and_goes_back_in(app, monkeypatch, tmp_path):
    """Rung C19's chain carries the coast card's opener: the step's promote reverted, the edit written by this card,
    the recipe promoted again."""
    from .test_world_forestedit import _fake_mirror
    _fake_mirror(monkeypatch)
    doc, d, run, fuse = _doc(app, tmp_path, [ROLLED, FOREST])
    D.promote(d, game=doc._game, log=lambda *a: None)
    bar = doc._recipe
    bar.refresh()
    asked = []
    bar._ask = lambda title, text: asked.append(title) or True
    tool = doc.open_coast(sync=True)
    pt = CE.snap(CE.ring(ROLLED), *_coast_point(ROLLED, 0.25))
    tool.place(*pt, 3.2)
    tool._timer.stop()
    tool._check()
    tool.accept_btn.click()
    assert asked == ["Edit a step that is in the game?"]
    promotes = [a for a in fuse.argvs if "world-promote" in a]
    assert "--revert" in promotes[0] and "--revert" not in promotes[-1]
    assert D.recipe_rows(d) == [{**ROLLED, "coast_edits": [[pt[0], pt[1], 40.0, 4.0]]}, FOREST]
    h = D.history(d)
    assert h["promoted"] == 2 and h["edit"] is None
    assert "Promoted into FF9CustomMap-world again" in bar.status_lbl.text(), bar.status_lbl.text()
    assert not tool.isHidden() and not tool.editing()


# ---------------------------------------------------------------- a blank world: the card, for minted coast only
def test_the_blank_world_offers_the_card_for_its_own_islands_only(app, tmp_path):
    from ff9mapkit.workspace.worlddoc import BLANK_COAST_TIP, BLANK_TOOLS, BLANK_WHY
    assert "coast" in BLANK_TOOLS and "coast" not in BLANK_WHY
    doc, d, run, _fuse = _doc(app, tmp_path, [ROLLED], disc=9)
    scans = []
    doc._coast_seams["outline_fn"] = lambda cell: [] if cell == "-" else (scans.append(cell) or [])
    doc._sync_world_tools()
    act = doc.tool_actions["coast"]
    assert act.isEnabled() and act.toolTip() == BLANK_COAST_TIP
    tool = doc.open_coast(sync=True)
    assert tool is not None and tool.disc() == 9
    tool.place(700.0, -700.0, 0.0)                        # open sea: never a stock window there
    assert not tool.minted() and not scans and "island this draft made" in tool.verdict_lbl.text()
    pt = CE.snap(CE.ring(ROLLED), *_coast_point(ROLLED, 0.6))
    tool.place(*pt, 3.2)
    tool._timer.stop()
    tool._check()
    assert run.argvs[-1][-5:] == ["--report-json", run.argvs[-1][-4], "--target-disc", "9", "--all-sea-target"]
    tool.accept_btn.click()
    acc = run.argvs[-1]
    assert acc[-3:] == ["--target-disc", "9", "--all-sea-target"] and "--allow-overwrite" not in acc
    assert D.recipe_rows(d) == [{**ROLLED, "coast_edits": [[pt[0], pt[1], 40.0, 4.0]]}] and not scans

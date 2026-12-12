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
    note = doc._recipe.status_lbl.toolTip()               # the bar's note: said whole by the card, one line here
    assert note.startswith("Edited step 1") and tool.verdict_lbl.text().startswith(note)
    assert doc._recipe.status_lbl.text() == "Edited step 1: the coast card below says how."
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
    text = doc._recipe.status_lbl.toolTip()               # (the bar's note, said whole by the card that came back)
    assert text.startswith("Not edited: on the new ground, forest") and "exactly as it was" in text, text
    assert tool.verdict_lbl.text() == text + " Click its coast to try again."
    assert doc._recipe.status_lbl.text() == "Not edited: the coast card below says why."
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
    assert "Promoted into FF9CustomMap-world again" in bar.status_lbl.toolTip(), bar.status_lbl.toolTip()
    assert "Promoted into FF9CustomMap-world again" in tool.verdict_lbl.text()       # (said whole by the card)
    assert not tool.isHidden() and not tool.editing()


# ---------------------------------------------------------------- the review of the card (C38): each finding fenced
BIG = {"table": "island", "center": [800.0, -672.0], "seed": 5.0, "radius": 56.0}    # r56: blocks (11-13, 9-11)
BIG_CELLS = [(bx, by) for bx in (11, 12, 13) for by in (9, 10, 11)]


def _on_headland():
    """BIG with stretch 1 pushed out (+10 over 60u) and stretch 2 placed ON that headland's new coast, more than 8u
    along from its marker (so the click started a new stretch), its point 8u off the island's bare coast."""
    e1 = (858.7, -672.0, 60.0, 10.0)
    row1 = {**BIG, "coast_edits": [list(e1)]}
    r1 = CE.ring(row1)
    (m1,) = CE.placed_points(row1)
    i = int(np.argmin(np.hypot(r1[:, 0] - m1[0], r1[:, 1] - m1[1])))
    q = next(r1[(i + k) % len(r1)] for k in range(1, 12) if math_dist(r1[(i + k) % len(r1)], m1) > 9.0)
    assert CE.pick_edit(row1, *q) is None
    e2 = (*CE.snap(CE.edit_base(row1), *q), 32.0, 3.0)
    assert CE.coast_distance(CE.ring(BIG), *e2[:2]) > SK.EDIT_REACH      # it stands on stretch 1's land only
    return {**BIG, "coast_edits": [list(e1), list(e2)]}, e1, e2


def test_two_shaped_islands_each_draw_and_judge_their_own_stretch(app, tmp_path):
    """The card's reads were memoised by stretch index and edit list alone: B's stretch 1 drew A's band (the drag's
    hold too), and B's Remove judged A's blocks."""
    other = {"table": "island", "center": [480.0, -160.0], "seed": 5.0}       # r24: block (7, 2) alone
    a = {**ROLLED, "coast_edits": [[*CE.snap(CE.ring(ROLLED), *_coast_point(ROLLED, 0.25)), 40.0, 4.0]]}
    b = {**other, "coast_edits": [[*CE.snap(CE.ring(other), *_coast_point(other, 0.25)), 40.0, 4.0]]}
    doc, d, run, _fuse = _doc(app, tmp_path, [a, b], cells=[[(1, 2)], [(7, 2)]])
    tool = doc.open_coast(sync=True)
    for k, row in enumerate((a, b)):
        (mx, mz), = CE.placed_points(row)
        tool.place(mx, mz, 3.2)
        assert tool._isl["k"] == k and tool._pick == 0
        poly, ring = np.asarray(doc._view3d._ghost["poly"]), CE.ring(row)
        assert ring[:, 0].min() - 1 <= poly[:, 0].min() and poly[:, 0].max() <= ring[:, 0].max() + 1, (k, poly)
    for k, (row, blk) in enumerate(((a, (1, 2)), (b, (7, 2)))):
        (mx, mz), = CE.placed_points(row)
        tool.place(mx, mz, 3.2)
        tool.remove_btn.click()
        assert [tuple(x) for x in tool._preview["blocks"]] == [blk], (k, tool._preview)


def test_the_card_says_how_its_island_edit_ended(app, monkeypatch, tmp_path):
    """Its line after the edit closed: the write's own "Writing ..." stood on an idle card (jobs that end later, as
    the real runner's do), and jobs that end at once said "Not written" over a write that landed. The card says the
    bar's closing note whole and the bar keeps one line: beside the open card that note wrapped the bar to seven lines
    at 150% and clipped the card's own words (gui_snap world:3d-coast-minted, -written)."""
    doc, d, run, fuse = _doc(app, tmp_path / "one", [ROLLED, FOREST])
    tool = doc.open_coast(sync=True)
    pt = CE.snap(CE.ring(ROLLED), *_coast_point(ROLLED, 0.25))
    tool.place(*pt, 3.2)
    tool._timer.stop()
    tool._check()
    run.hold = True                                       # the island's write ends later, as a real job's does
    tool.accept_btn.click()
    assert tool.editing() and tool.verdict_lbl.text().startswith("Writing the coast edit into the draft")
    run.wait()
    assert D.history(d)["edit"] is None and D.recipe_rows(d)[0]["coast_edits"] == [[pt[0], pt[1], 40.0, 4.0]]
    assert not tool.isHidden() and not tool.editing()
    bar = doc._recipe
    note = bar.status_lbl.toolTip()
    assert note.startswith("Edited step 1: ") and "back on top" in note, note
    assert tool.verdict_lbl.text() == note + " Click a coast to shape another stretch."
    assert bar.status_lbl.text() == "Edited step 1: the coast card below says how."
    run.hold = False
    far = CE.snap(CE.edit_base(D.recipe_rows(d)[0]), *_coast_point(D.recipe_rows(d)[0], 0.7))
    tool.place(*far, 3.2)                                 # inline jobs: the edit opens and closes inside the click
    tool._timer.stop()
    tool._check()
    tool.accept_btn.click()
    assert len(D.recipe_rows(d)[0]["coast_edits"]) == 2
    assert tool.verdict_lbl.text().startswith("Edited step 1: "), tool.verdict_lbl.text()
    bar.undo_btn.click()                                  # a later note is the bar's own again (never the card's)
    assert bar.status_lbl.text().startswith("Undone: ") and not bar.status_lbl.toolTip()
    assert tool.verdict_lbl.text().startswith("Edited step 1: ")
    # a step put back refuses: the edit closes without the coast, the draft as it was
    on = {"table": "forest", "center": [100.0, -150.0], "donor": "15,15"}
    doc2, d2, run2, fuse2 = _doc(app, tmp_path / "two", [ROLLED, on], cells=[[(1, 2)], [(1, 2)]])
    fuse2.refuse = True
    t2 = doc2.open_coast(sync=True)
    t2.place(*pt, 3.2)
    t2._timer.stop()
    t2._check()
    t2.accept_btn.click()
    assert "exactly as it was" in doc2._recipe.status_lbl.toolTip()
    assert t2.verdict_lbl.text().startswith("Not edited: on the new ground") and t2.verdict_lbl.text().endswith(
        "Click its coast to try again.")
    # the bar never lifts the step (an in-game step's chain, declined): the card says so, and nothing comes back
    from .test_world_forestedit import _fake_mirror
    _fake_mirror(monkeypatch)
    doc3, d3, run3, _fuse3 = _doc(app, tmp_path / "three", [ROLLED, FOREST])
    D.promote(d3, game=doc3._game, log=lambda *a: None)
    doc3._recipe.refresh()
    doc3._recipe._ask = lambda title, text: False
    t3 = doc3.open_coast(sync=True)
    t3.place(*pt, 3.2)
    t3._timer.stop()
    t3._check()
    t3.accept_btn.click()
    assert t3.verdict_lbl.text().startswith("Not written: the recipe bar did not open"), t3.verdict_lbl.text()
    assert t3._handed is None and not doc3._coast_reopen and D.history(d3)["edit"] is None


def test_a_stretch_the_handles_cannot_say_is_refused_at_the_click(app, tmp_path):
    """A row with a stretch 30.5u wide (a recipe written by hand): the click took it and its Check passed, and only the
    lifted Accept refused it; a pick of that stretch showed 31 and offered an Accept the user never asked for."""
    e1 = (*CE.snap(CE.ring(ROLLED), *_coast_point(ROLLED, 0.25)), 30.5, 4.0)
    odd = {**ROLLED, "coast_edits": [list(e1)]}
    words = "its coast's stretch 1 is shaped past what the card's handles can say (30.5 u wide, moved +4 u)"
    assert CE.carried(odd) == words
    assert "stretch 1 is shaped past" in CE.carried({**ROLLED, "coast_edits": [[*e1[:2], 40.0, 14.0]]})
    doc, d, run, _fuse = _doc(app, tmp_path, [odd, FOREST])
    tool = doc.open_coast(sync=True)
    (mx, mz), = CE.placed_points(odd)
    for x, z in ((mx, mz), CE.snap(CE.ring(odd), *_coast_point(odd, 0.7))):     # its marker, and a new stretch
        tool.place(x, z, 3.2)
        tool._timer.stop()
        tool._check()
        assert tool.minted() and tool.verdict_lbl.text() == f"Not this island: {words}."
        assert not run.argvs and not tool.accept_btn.isEnabled()
    tool.close_tool()
    doc._recipe.select(0)
    doc._recipe.edit_btn.click()                          # the bar's Edit: the same words, the draft as it was
    assert f"Not opened in its card: {words}" in doc._recipe.status_lbl.text()
    assert D.history(d)["edit"] is None


def test_on_a_minted_coast_the_words_name_world_island_and_copy_waits_for_the_edit(app, tmp_path):
    """The words named the stock morph's command, and Copy command copied a bare world-island against the un-lifted
    draft -- not what Accept runs, refused on the island's own blocks."""
    from PySide6.QtGui import QGuiApplication
    from ff9mapkit.workspace import worldcoast as WC
    shaped = {**ROLLED, "coast_edits": [[*CE.snap(CE.ring(ROLLED), *_coast_point(ROLLED, 0.25)), 40.0, 4.0]]}
    doc, d, run, _fuse = _doc(app, tmp_path, [shaped, FOREST])
    tool = doc.open_coast(sync=True)
    assert "world-transplant" in tool.copy_btn.toolTip()                 # a stock coast: as before
    tool.place(*CE.snap(CE.ring(shaped), *_coast_point(shaped, 0.7)), 3.2)
    assert tool.minted() and not tool.copy_btn.isEnabled() and tool.copy_btn.toolTip() == WC.COPY_WAITS
    QGuiApplication.clipboard().setText("-")
    tool._copy_command()
    assert QGuiApplication.clipboard().text() == "-"
    tool.close_tool()
    assert "world-transplant" in tool.copy_btn.toolTip()
    doc._recipe.select(0)
    doc._recipe.edit_btn.click()                          # lifted: the copy is the command Accept runs
    tool = doc._coast
    assert tool.editing() and tool.minted()
    for tip in (tool.accept_btn.toolTip(), tool.copy_btn.toolTip()):
        assert "world-island" in tip and "world-transplant" not in tip, tip
    assert tool.copy_btn.isEnabled()
    tool.copy_btn.click()
    got = QGuiApplication.clipboard().text()
    assert got.startswith("ff9mapkit world-island --mod-folder") and "--coast-edit=" in got \
        and "--allow-overwrite" not in got and "--dry-run" not in got


def test_a_stretch_on_another_s_headland_keeps_its_place_when_that_one_moves_or_goes(app, tmp_path):
    """Stretch 2 placed on stretch 1's headland named a ring point by a point on stretch 1's land: Remove or a move of
    stretch 1 left it off the coast ("pick it on the coast", for a Remove), or re-anchored it elsewhere. Now every
    later stretch keeps its ring point (``coastedit.carry_later``), and the card says so in its own numbers."""
    from ff9mapkit.world import sketch as SKm
    row, e1, e2 = _on_headland()
    bare = [tuple(p) for p in CE.ring(BIG)]
    i2 = SKm.nearest_vertex([tuple(p) for p in CE.edit_base(row, 1)], *e2[:2])
    kept = (round(bare[i2][0], 1), round(bare[i2][1], 1), *e2[2:])      # stretch 2 on its ring point, bare coast
    doc, d, run, _fuse = _doc(app, tmp_path, [row], cells=[BIG_CELLS])
    tool = doc.open_coast(sync=True)
    (m1, _m2) = CE.placed_points(row)
    tool.place(*m1, 3.2)
    assert tool._pick == 0
    tool.remove_btn.click()
    tool._timer.stop()
    tool._check()
    text = tool.verdict_lbl.text()
    assert run.argvs, text                                # (it was refused before any job: "pick it on the coast")
    assert [a for a in run.argvs[-1] if a.startswith("--coast-edit=")] == [f"--coast-edit={SK.fmt_coast_edit(kept)}"]
    assert "stretch 1 taken out" in text and "stretch 2 after it keeps its place along the coast" in text, text
    eds, carried = CE.carry_later(row, 0, CE.edits_with(row, pick=0, remove=True))     # the kit's own call
    assert eds == [kept] and carried == [1] and CE.coast_distance(CE.ring(BIG), *kept[:2]) < 0.1
    assert CE.preview(row, eds, land=set(), occupied=lambda b: {})["ok"]
    assert CE.carry_later(row, 0, CE._edits(row)) == (CE._edits(row), [])           # nothing changed: as written
    tool.remove_btn.click()                               # (Remove off) dragged far round the coast instead
    far = CE.snap(CE.edit_base(row, 0), *bare[(i2 + len(bare) // 2) % len(bare)])
    tool.drop_at(*far)
    tool._timer.stop()
    tool._check()
    (a1, a2) = [SK.parse_coast_edit(a.split("=", 1)[1]) for a in run.argvs[-1] if a.startswith("--coast-edit=")]
    assert a1[:2] == far and SKm.nearest_vertex(bare, *a2[:2]) == i2 and a2[2:] == e2[2:]
    assert "stretch 2 after it keeps its place" in tool.verdict_lbl.text()
    # the laws' own words number the list the job ran; the card's line numbers its stretches as it shows them
    run.answer = lambda kind, argv: {"ok": False, "dry_run": True, "refused": {
        "gate": "coast-edit", "message": "coast edit 1 at 1.0, 2.0 makes the coast cross itself: make it shallower or "
        "wider", "where": []}}
    tool.place(*m1, 3.2)
    tool.remove_btn.click()
    tool._timer.stop()
    tool._check()
    assert tool.verdict_lbl.text().startswith("Refused by the coast edit's laws: stretch 2 at 1.0, 2.0 makes"), \
        tool.verdict_lbl.text()


def test_a_retuned_stretch_s_edit_says_its_handles_changed(app, tmp_path):
    """The bar's line read "X is now X" for a stretch moved or retuned (the label counts stretches only)."""
    e1 = (*CE.snap(CE.ring(ROLLED), *_coast_point(ROLLED, 0.25)), 40.0, 4.0)
    shaped = {**ROLLED, "coast_edits": [list(e1)]}
    doc, d, run, _fuse = _doc(app, tmp_path, [shaped, FOREST])
    tool = doc.open_coast(sync=True)
    (mx, mz), = CE.placed_points(shaped)
    tool.place(mx, mz, 3.2)
    tool.width.setValue(48.0)
    tool._timer.stop()
    tool._check()
    tool.accept_btn.click()
    assert D.recipe_rows(d)[0]["coast_edits"] == [[e1[0], e1[1], 48.0, 4.0]]
    text = doc._recipe.status_lbl.toolTip()               # (the bar's note; the card says it whole)
    assert text.startswith(f"Edited step 1: {RC.label(shaped)}: its handles changed, though its words read the "
                           "same."), text
    assert tool.verdict_lbl.text().startswith(text)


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


# ---------------------------------------------------------------- the integrated review of C38 (the card): each fenced
def _east_push(tool):
    east = max(CE.ring(ROLLED), key=lambda p: p[0])
    tool.place(float(east[0]), float(east[1]), 3.2)
    tool.width.setValue(60.0)
    tool.move.setValue(12.0)                              # pushed out past x = 128, into block (2, 2)
    tool._timer.stop()
    tool._check()


def test_an_undone_step_is_not_a_later_step_of_an_open_island_edit(app, tmp_path):
    """The edit lifts the undone steps too (the redo stack), but only the applied ones go back on top: the card read
    every lifted step as a later one, refused a stretch on a block only an undone step held, and said "the 1 step after
    it goes back on top" when none would."""
    shaped = {**ROLLED, "coast_edits": [[*CE.snap(CE.ring(ROLLED), *_coast_point(ROLLED, 0.75)), 40.0, 4.0]]}
    east = {"table": "forest", "center": [160.0, -160.0], "donor": "15,15"}
    for undone in (True, False):
        doc, d, run, _fuse = _doc(app, tmp_path / str(undone), [shaped, east], cells=[[(1, 2)], [(2, 2)]])
        bar = doc._recipe
        if undone:
            bar.undo_btn.click()                          # the forest on the redo stack: (2, 2) is free
        bar.select(0)
        bar.edit_btn.click()
        tool = doc._coast
        assert tool.editing() and tool._isl["lifted"] and len(D.history(d)["edit"]["lifted"]) == 2
        _east_push(tool)
        text = tool.verdict_lbl.text()
        if undone:
            assert tool._lifted_later() == set() and tool._later_steps() == 0
            assert text.startswith("Passes the island's gates") and "back on top" not in text, text
        else:                                             # applied: it goes back on top, and holds its block
            assert tool._lifted_later() == {(2, 2)} and tool._later_steps() == 1
            assert "block (2, 2) already holds an edit in a later step of this draft" in text, text
        tool.close_tool()


def test_a_blank_world_never_reads_the_stock_click_made_on_disc_1(app, tmp_path):
    """On disc 1 a stock coast click held its block; on a blank world the card opened on it again, read that block's
    stock windows and said "No lawful window near the click in block (3, 8)." over the stock verb box."""
    from .test_worldcoast import CLIFF
    doc, d, run, _fuse = _doc(app, tmp_path, [ROLLED])
    scans = []
    doc._coast_seams["outline_fn"] = lambda cell: [] if cell == "-" else (scans.append(cell) or [CLIFF])
    tool = doc.open_coast(sync=True)
    tool.place(205.0, -521.0, 2.0)                        # a stock coast on disc 1
    assert scans == ["3,8"] and tool._cell == (3, 8)
    tool.close_tool()
    doc._disc = 9                                         # the switch WorldDoc.refresh makes
    for t in doc._carry_tools():
        t.world_changed()
    doc._sync_world_tools()
    scans.clear()
    tool = doc.open_coast(sync=True)
    assert not scans and tool._cell is None and tool.donor() == "-"
    assert tool.window_lbl.text() == "Click an island's coast." and "block" not in tool.verdict_lbl.text()
    assert tool.verb_box.isHidden() and tool.depth.isHidden()
    for tip in (tool.copy_btn.toolTip(), tool.accept_btn.toolTip(), tool.close_btn.toolTip()):
        assert "world-transplant" not in tip and "coast morph" not in tip, tip
    doc._disc = 1                                         # back: the stock card as it was
    for t in doc._carry_tools():
        t.world_changed()
    tool = doc.open_coast(sync=True)
    assert tool.window_lbl.text() == "Click a coast." and not tool.verb_box.isHidden()
    tool.place(205.0, -521.0, 2.0)
    assert scans == ["3,8"] and "cliff run in block (3, 8)" in tool.window_lbl.text()


def test_undo_of_the_island_the_card_holds_takes_its_pass_words_too(app, tmp_path):
    """The card let the island go (Undo took its step out) but its line still said "Accept writes island step 2 again
    with it"."""
    doc, d, run, _fuse = _doc(app, tmp_path, [FOREST, ROLLED], cells=[[(12, 4)], [(1, 2)]])
    tool = doc.open_coast(sync=True)
    tool.place(*CE.snap(CE.ring(ROLLED), *_coast_point(ROLLED, 0.25)), 3.2)
    tool._timer.stop()
    tool._check()
    assert "Accept writes island step 2 again" in tool.verdict_lbl.text()
    doc._recipe.undo_btn.click()                          # the island's step undone
    assert not tool.minted() and not tool.accept_btn.isEnabled()
    text = tool.verdict_lbl.text()
    assert text == "Island step 2 is no longer in the draft (undone or taken out): click a coast.", text


def test_a_retuned_accept_after_a_refused_one_says_it_was_written(app, tmp_path):
    """The card froze the row its first Accept handed the edit; a refused lifted write, then a retuned one that
    landed, ended the bar's success note with "Click its coast to try again."."""
    doc, d, run, _fuse = _doc(app, tmp_path, [ROLLED, FOREST])
    good, n = _island_answer([]), {"acc": 0}

    def answer(kind, argv):
        if kind == "accept":
            n["acc"] += 1
            if n["acc"] == 1:
                return {"ok": False, "dry_run": False, "refused": {"gate": "mint", "message": "the lip refused",
                                                                   "where": []}}
        return good(kind, argv)
    run.answer = answer
    tool = doc.open_coast(sync=True)
    pt = CE.snap(CE.ring(ROLLED), *_coast_point(ROLLED, 0.25))
    tool.place(*pt, 3.2)
    tool._timer.stop()
    tool._check()
    tool.accept_btn.click()
    assert tool.editing() and "Refused by the mint's gates" in tool.verdict_lbl.text()
    tool.width.setValue(48.0)
    tool._timer.stop()
    tool._check()
    tool.accept_btn.click()
    assert D.recipe_rows(d)[0]["coast_edits"] == [[pt[0], pt[1], 48.0, 4.0]] and D.history(d)["edit"] is None
    text = tool.verdict_lbl.text()
    assert text.startswith("Edited step 1: ") and text.endswith(" Click a coast to shape another stretch."), text


def test_a_blank_world_shows_no_stock_handle_or_word_and_a_click_off_the_island_stops_its_check(app, tmp_path):
    """A blank world showed the stock morph's verb box and Depth, Copy command named world-transplant, and a Check
    still running when the click left the island ran on."""
    from ff9mapkit.workspace import worldcoast as WC
    doc, d, run, _fuse = _doc(app, tmp_path, [ROLLED], disc=9)
    tool = doc.open_coast(sync=True)
    assert tool.verb_box.isHidden() and tool.depth.isHidden() and tool.depth_lbl.isHidden()
    assert tool.width.isHidden() and tool.move.isHidden()
    assert tool.window_lbl.text() == "Click an island's coast." and tool.verdict_lbl.text() == WC.BLANK_OPEN
    for tip in (tool.copy_btn.toolTip(), tool.accept_btn.toolTip(), tool.close_btn.toolTip()):
        assert "world-transplant" not in tip and "coast morph" not in tip, tip
    tool.place(*CE.snap(CE.ring(ROLLED), *_coast_point(ROLLED, 0.6)), 3.2)
    run.hold = True
    tool._timer.stop()
    tool._check()
    assert tool._job and tool._job[0] == "check"
    tool.place(700.0, -700.0, 0.0)                        # open sea while it runs
    assert tool._job is None and run.killed >= 1 and run.pending is None
    assert tool.verb_box.isHidden() and tool.depth.isHidden() and "world-transplant" not in tool.copy_btn.toolTip()


@pytest.mark.parametrize("move,remove", [(-8.0, False), (10.0, False), (10.0, True)], ids=["pull", "push", "remove"])
def test_show_in_game_after_a_stretch_stands_on_the_island_as_written(app, tmp_path, move, remove):
    """Show in game went to the stretch's point on the coast as it was: a pull-in, or a pushed headland's Remove, made
    that point sea. It goes to land on the island as written, at least SHOW_INLAND inside its coast."""
    pt = CE.snap(CE.ring(ROLLED), *_coast_point(ROLLED, 0.25))
    rows = [{**ROLLED, "coast_edits": [[pt[0], pt[1], 48.0, move]]} if remove else ROLLED, FOREST]
    doc, d, run, _fuse = _doc(app, tmp_path, rows)
    tool = doc.open_coast(sync=True)
    if remove:
        tool.place(*CE.placed_points(rows[0])[0], 3.2)
        tool.remove_btn.click()
    else:
        tool.place(*pt, 3.2)
        tool.width.setValue(48.0)
        tool.move.setValue(move)
    old = tool.center
    tool._timer.stop()
    tool._check()
    tool.accept_btn.click()
    row = D.recipe_rows(d)[0]
    assert ("coast_edits" not in row) if remove else row["coast_edits"] == [[pt[0], pt[1], 48.0, move]]
    ring = CE.ring(row)
    t = tool._show_target()
    assert CE._inside(ring, *t) and CE.coast_distance(ring, *t) >= 4.0 - 0.01, (t, old)     # (SHOW_INLAND)
    if move < 0:                                         # (the point it stood on is sea now)
        assert not CE._inside(ring, *old), old
    elif remove:                                         # (the stretch's own point, on the shore: no land to stand on)
        assert CE.coast_distance(ring, *old) < 1.0, old
    assert math_dist(t, old) < 24.0                       # by the stretch, not the far side of the island


def test_the_show_point_stands_inland_of_the_coast_as_written():
    pytest.importorskip("PySide6", reason="GUI extra not installed")
    from ff9mapkit.workspace import worldcoast as WC
    for row in (ROLLED, DRAWN, BIG):
        ring = CE.ring(row)
        for frac in (0.0, 0.3, 0.55, 0.8):
            t = WC.show_point(row, [], _coast_point(row, frac))
            assert CE._inside(ring, *t) and CE.coast_distance(ring, *t) >= WC.SHOW_INLAND - 0.01, (row, frac, t)
    assert WC.show_point(ROLLED, [], None) == (96.0, -160.0)


def test_the_show_point_falls_back_to_the_island_s_centre(monkeypatch):
    """No step of the walk stands far enough inland (a thin island; here an inland margin no island has): the
    centre, which the mint keeps on land."""
    pytest.importorskip("PySide6", reason="GUI extra not installed")
    from ff9mapkit.workspace import worldcoast as WC
    monkeypatch.setattr(WC, "SHOW_INLAND", 1e6)
    assert WC.show_point(ROLLED, [], _coast_point(ROLLED, 0.3)) == (96.0, -160.0)


def test_a_stock_coast_s_show_point_is_its_window_s_midpoint_as_before(app, tmp_path):
    from .test_worldcoast import CLIFF
    doc, d, run, _fuse = _doc(app, tmp_path, [ROLLED])
    doc._coast_seams["outline_fn"] = lambda cell: [] if cell == "-" else [CLIFF]
    tool = doc.open_coast(sync=True)
    tool.place(205.0, -521.0, 2.0)
    (x0, z0), (x1, z1) = CE.span(tool._window, tool.verb())
    assert tool._show_point({}) == ((x0 + x1) / 2, (z0 + z1) / 2)

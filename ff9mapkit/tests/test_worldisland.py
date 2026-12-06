"""A new island from the World tab (overworld editor rung C5): the ghost is the mint's own coastline, the mint's first
laws as a preview, the command, ``world-island --report-json``, the ``[[island]]`` recipe row (the same call as the
command), the island card, and THE ACCEPTANCE on real bytes (install-gated): the card's call, the same call typed by
hand, and the recipe composed into a draft write the same bytes."""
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
from ff9mapkit.world import island as I
from ff9mapkit.world import islandedit as IE
from ff9mapkit.world import recipe as RC

from .test_world_forestedit import _game, _mod
from .test_worldcoast import REAL_GAME, _pin  # noqa: F401  (the autouse install guard; the install resolved first)


# ---------------------------------------------------------------- the ghost is the mint's coast
@pytest.mark.parametrize("kw", [dict(radius=24.0, seed=5.0, lobes=1), dict(radius=30.0, seed=17.0, lobes=2),
                                dict(radius=72.0, seed=5.0, lobes=1), dict(radius=40.0, seed=900.0, lobes=3)])
def test_the_ghost_is_the_coast_the_mint_builds(kw):
    center = (800.0, -640.0)
    built = I.build_landmass(center=center, base_radius=kw["radius"], seed=kw["seed"], lobes=kw["lobes"], stamps=None)
    ring = IE.outline(center, **kw)
    assert np.allclose(np.asarray(built["outline"]), ring)
    blocks = IE.footprint(ring)
    assert {tuple(b) for b in built["blocks"]} <= set(blocks)          # every block the mint fills, at least


def test_the_mint_s_first_laws_preview():
    ring = IE.outline((96.0, -160.0), radius=24.0, seed=5.0)
    (b,) = IE.footprint(ring)
    assert b == (1, 2)
    free = IE.preview(ring, land=set(), occupied=lambda blocks: {})
    assert free["ok"] and free["blocks"] == [(1, 2)]
    land = IE.preview(ring, land={(1, 2)}, occupied=lambda blocks: {})
    assert not land["ok"] and "real land or coast at block (1, 2)" in land["why"] and land["where"] == [(96.0, -160.0)]
    taken = IE.preview(ring, land=set(), occupied=lambda blocks: {(1, 2): ["FF9CustomMap-world"]})
    assert not taken["ok"] and "already holds an edit in FF9CustomMap-world" in taken["why"]
    edge = IE.preview(IE.outline((96.0, -20.0), radius=24.0, seed=5.0), land=set(), occupied=lambda b: {})
    assert not edge["ok"] and "off the top or bottom" in edge["why"]


def test_the_water_shrine_s_block_is_refused_by_the_preview_too():
    """C35: the mint's census refuses block (3, 9) on every disc (the engine loads the Water Shrine's block in an
    order of its own). On a blank world no stock land refused it first, so an 880u C learned it only after each seed's
    full minute-long check; the preview says it at once now, and marks the block."""
    from ff9mapkit.world import placement as PL
    from ff9mapkit.world import mesh as M
    assert 9 * M.GRID_COLS + 3 == PL.WATER_SHRINE_BLOCK
    ring = IE.outline((224.0, -608.0), radius=24.0, seed=5.0)
    shrine = IE.preview(ring, land=set(), occupied=lambda b: {})
    assert not shrine["ok"] and "block (3, 9)" in shrine["why"] and shrine["where"] == [(224.0, -608.0)]
    wrapped = IE.preview([(x - 1536.0, z) for x, z in ring], land=set(), occupied=lambda b: {})
    assert not wrapped["ok"] and "block (3, 9)" in wrapped["why"]                  # the same block a world away
    assert IE.preview(IE.outline((288.0, -608.0), radius=24.0, seed=5.0), land=set(), occupied=lambda b: {})["ok"]


def test_the_command_and_its_row():
    argv = IE.command("M", (96.04, -160.0), seed=17, radius=30, lobes=2, height=3.6, ground="snow", report="r.json")
    assert argv == ["world-island", "--mod-folder", "M", "--center", "96,-160", "--seed", "17", "--radius", "30",
                    "--lobes", "2", "--height", "3.6", "--ground", "snow", "--dry-run", "--report-json", "r.json"]
    a = cli.build_parser().parse_args(argv)
    assert (a.center, a.seed, a.radius, a.lobes, a.height, a.ground) == ("96,-160", 17.0, 30.0, 2, 3.6, "snow")
    row = RC.row_for(IE.command("-", (96.0, -160.0), seed=5, dry_run=False))
    assert row == {"table": "island", "center": [96.0, -160.0], "seed": 5.0}
    assert RC.label(row) == "island r24 seed 5 at 96, -160"
    with pytest.raises(ValueError, match="names its --seed"):
        RC.row_for(["world-island", "--mod-folder", "-", "--center", "1,2"])
    assert IE.grounds() == ["grass", "desert", "snow"]


# ---------------------------------------------------------------- the CLI's verdict and the [[island]] row
def _stub_mint(monkeypatch):
    """The mint stubbed, every call recorded as its BOUND arguments (defaults applied): the CLI passes each default
    explicitly, a recipe row only what it names, and the two must mean the same call."""
    import inspect
    sig = inspect.signature(I.landmass)
    calls = []

    def landmass(mod, **kw):
        bound = sig.bind(mod, **kw)
        bound.apply_defaults()
        calls.append((str(mod), {k: v for k, v in bound.arguments.items() if k not in ("game", "mod_folder")}))
        return {"op": "landmass", "center": list(kw.get("center") or (0, 0)), "seed": kw["seed"], "radius":
                kw["base_radius"], "blocks": [{"block": [1, 2], "verts": 3, "tris": 1}], "report": {"clean": True},
                "area": None}
    monkeypatch.setattr(I, "landmass", landmass)
    return calls


def test_report_json_carries_the_mint_s_verdict(monkeypatch, tmp_path):
    _stub_mint(monkeypatch)
    game = _game(tmp_path)
    rep = tmp_path / "v.json"
    assert cli.main(["--game", str(game)] + IE.command("M", (96.0, -160.0), seed=5, report=rep)) == 0
    v = json.loads(rep.read_text())
    assert v["ok"] and v["blocks"] == [[1, 2]] and v["seed"] == 5.0 and v["center"] == [96.0, -160.0]

    def refuse(mod, **kw):
        raise ValueError("landmass footprint touches REAL world block(s) {(1, 2): {'sea4': 8}} -- the island cannot "
                         "deploy there")
    monkeypatch.setattr(I, "landmass", refuse)
    assert cli.main(["--game", str(game)] + IE.command("M", (96.0, -160.0), seed=5, report=rep)) == 2
    v = json.loads(rep.read_text())
    assert not v["ok"] and v["refused"]["where"] == [[96.0, -160.0]] and "REAL world block" in v["refused"]["message"]


def test_the_island_row_is_the_command(monkeypatch, tmp_path):
    calls = _stub_mint(monkeypatch)
    game = _game(tmp_path)
    argv = IE.command("Src", (96.0, -160.0), seed=17, radius=30, lobes=2, height=3.6, ground="snow", dry_run=False)
    assert cli.main(["--game", str(game)] + argv) == 0
    by_hand = list(calls)
    calls.clear()
    row = RC.row_for(argv)
    FU.compose_layout("Src", {"island": [{k: v for k, v in row.items() if k != "table"}]}, game=game)
    assert calls == by_hand


# ---------------------------------------------------------------- the island card
@pytest.fixture(scope="module")
def app():
    pytest.importorskip("PySide6", reason="GUI extra not installed")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _card(app, tmp_path, runner, land=frozenset(), stack=()):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worldisland import IslandTool
    from ff9mapkit.workspace.worldview3d import WorldView3DPanel
    game = _game(tmp_path)
    src = _mod(game, "FF9CustomMap-world", ((0, 0),))
    panel = WorldView3DPanel(pick_palette("dark"))
    tool = IslandTool(pick_palette("dark"), panel, game_fn=lambda: game, source_fn=lambda: src, runner=runner,
                      drafts_root=tmp_path / "drafts", sync=True, stack_fn=lambda: list(stack),
                      outline_fn=lambda d: set(land))
    tool.open_tool()
    return tool, panel


def test_the_card_draws_the_coast_judges_it_and_mints_into_the_draft(app, tmp_path):
    from .test_worldforest import Scripted

    def answer(kind, argv):
        return {"ok": True, "dry_run": kind == "check", "center": [96.0, -160.0], "seed": 5.0, "blocks": [[1, 2]],
                "written": [], "report": {"clean": True}, "refused": None}
    run = Scripted(answer)
    tool, panel = _card(app, tmp_path, run)
    assert (tool.radius.minimum(), tool.radius.maximum()) == IE.RADIUS_RANGE
    assert (tool.lobes.minimum(), tool.lobes.maximum()) == IE.LOBES_RANGE
    tool.seed.setValue(5)
    tool.place(96.0, -160.0, 0.0)
    tris = panel._overlays[0][0]
    assert np.allclose(tris[:, 1], 3.2)                  # the land at its height
    ring = IE.outline((96.0, -160.0), radius=24.0, seed=5.0)
    assert np.allclose(panel._ghost["poly"], ring)       # the coast the mint will build
    tool._timer.stop()
    tool._check()
    (argv,) = run.argvs
    assert argv[5:] == IE.command(tool.draft(), (96.0, -160.0), seed=5, dry_run=True, report=argv[-1])
    assert "Passes every gate" in tool.verdict_lbl.text()
    tool.accept_btn.click()
    assert D.recipe_rows(tool.draft()) == [{"table": "island", "center": [96.0, -160.0], "seed": 5.0}]
    assert tool._last_center == (96.0, -160.0)
    tool.seed.setValue(6)                                # a new seed is a new shape: the ghost follows
    tool.place(96.0, -160.0)
    assert np.allclose(panel._ghost["poly"], IE.outline((96.0, -160.0), radius=24.0, seed=6.0))


def test_the_card_refuses_real_land_and_a_block_already_edited(app, tmp_path):
    from ff9mapkit.world import mesh as M
    from .test_world_interior import GRASS, _MAIN_U, _bm
    from .test_worldforest import Scripted
    run = Scripted()
    tool, _p = _card(app, tmp_path, run, land={(1, 2)})
    tool.seed.setValue(5)
    tool.place(96.0, -160.0)
    tool._timer.stop()
    tool._check()
    assert not run.argvs and "real land or coast at block (1, 2)" in tool.verdict_lbl.text()
    game = _game(tmp_path / "two")
    M.deploy_override(_bm([(((0, 3.0, 0), (4, 3.0, 0), (0, 3.0, -4)), GRASS, _MAIN_U)], name="Block[1][2] Terrain",
                          x=1, y=2), mod_folder="Other", game=game, part="Terrain", disc=1)
    tool2, _p2 = _card(app, tmp_path / "three", run, stack=[str(game / "Other")])
    tool2.seed.setValue(5)
    tool2.place(96.0, -160.0)
    assert "already holds an edit in Other" in tool2.verdict_lbl.text()


# ---------------------------------------------------------------- the card: draw the coast
CORNERS = [(66.0, -180.0), (130.0, -174.0), (96.0, -124.0)]


def _drawing(app, tmp_path, run, **kw):
    tool, panel = _card(app, tmp_path, run, **kw)
    tool.shape_box.setCurrentIndex(tool.shape_box.findData("drawn"))
    tool.seed.setValue(5)
    return tool, panel


def test_the_card_draws_a_coast_through_the_corners_you_lay(app, tmp_path):
    from ff9mapkit.world import sketch as SK
    from .test_worldforest import Scripted

    def answer(kind, argv):
        return {"ok": True, "dry_run": kind == "check", "center": [97.0, -159.5], "seed": 5.0, "blocks": [[1, 2]],
                "sketch": [list(c) for c in CORNERS], "written": [], "report": {"clean": True}, "refused": None}
    run = Scripted(answer)
    tool, panel = _drawing(app, tmp_path, run)
    assert tool.drawn() and tool.radius.isHidden() and tool.lobes.isHidden() and tool.radius_lbl.isHidden()
    assert not tool.undo_corner_btn.isHidden() and "lay the corners" in tool.verdict_lbl.text()
    tool.place(*CORNERS[0], 0.0)
    tool.place(*CORNERS[1], 0.0)
    assert tool.center is None and panel._ghost is None and len(panel._overlays) == 2   # two corner pins, no coast
    assert "2 corners laid: 1 more draws the coast" in tool.verdict_lbl.text()
    assert not tool.accept_btn.isEnabled() and not run.argvs
    tool.place(*CORNERS[2], 0.0)
    ring = IE.outline(None, seed=5.0, sketch=CORNERS)
    assert np.allclose(panel._ghost["poly"], ring)       # the coast the mint will build through them
    assert tool.sketch() == CORNERS and tool.center is not None
    fill = panel._overlays[0][0]
    assert np.allclose(fill[:, 1], 3.2)                  # the land at its height...
    tri = fill.reshape(-1, 3, 3)
    e1, e2 = tri[:, 1, [0, 2]] - tri[:, 0, [0, 2]], tri[:, 2, [0, 2]] - tri[:, 0, [0, 2]]
    area = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]).sum() / 2
    assert abs(area - abs(SK.area2([tuple(q) for q in ring])) / 2) < 1e-6   # ...filling the coast exactly
    assert len(panel._overlays) == 2 + len(CORNERS)      # the fill, the rim, and a pin on each corner
    tool._timer.stop()
    tool._check()
    (argv,) = run.argvs
    assert argv[5:] == IE.command(tool.draft(), None, seed=5, sketch=CORNERS, dry_run=True, report=argv[-1])
    assert "a drawn island of 3 corners" in tool.verdict_lbl.text()
    tool.accept_btn.click()
    assert D.recipe_rows(tool.draft()) == [{"table": "island", "sketch": [list(c) for c in CORNERS], "seed": 5.0}]
    assert tool._last_center == (97.0, -159.5)
    assert tool.sketch() == [] and tool.center is None   # the next click starts another coast


def test_undo_clear_and_a_drag_move_the_corners(app, tmp_path):
    from .test_worldforest import Scripted
    tool, panel = _drawing(app, tmp_path, Scripted())
    for c in CORNERS:
        tool.place(*c, 0.0)
    tool._timer.stop()
    cx, cz = tool.fcenter()
    tool.drag_to(cx + 20.0, cz - 8.0)                    # the ghost dragged: the whole sketch goes with it
    assert tool.sketch() == [(x + 20.0, z - 8.0) for x, z in CORNERS]
    assert np.allclose(panel._ghost["poly"], IE.outline(None, seed=5.0, sketch=tool.sketch()))
    tool.undo_corner_btn.click()
    assert len(tool.sketch()) == 2 and panel._ghost is None and tool.center is None
    tool.place(100.4, -120.2, 0.0)                       # a corner lands on the half-unit grid
    assert tool.sketch()[-1] == (100.5, -120.0)
    tool.place(100.6, -120.1, 0.0)                       # a double click lays one corner
    assert len(tool.sketch()) == 3
    tool.clear_corners_btn.click()
    assert tool.sketch() == [] and panel._overlays == [] and "lay the corners" in tool.verdict_lbl.text()
    tool.shape_box.setCurrentIndex(tool.shape_box.findData("rolled"))
    assert not tool.radius.isHidden() and not tool.lobes_lbl.isHidden() and tool.undo_corner_btn.isHidden()
    tool.place(96.0, -160.0)                             # a rolled shape again: one click places it
    assert tool.center == (96.0, -160.0) and tool.sketch() == []


def test_a_drag_carries_the_centre_and_the_drop_searches_it(app, tmp_path, monkeypatch):
    """The owner's lag: a crescent's centre search ran on every drag step. A drag step now carries the last centre
    with the coast (no search), and the drop searches it exactly where the coast landed."""
    from ff9mapkit.world import sketch as SK
    from .test_worldforest import Scripted
    tool, _panel = _drawing(app, tmp_path, Scripted())
    for c in CORNERS:
        tool.place(*c, 0.0)
    tool._timer.stop()
    searched, real = [], SK.centre
    monkeypatch.setattr(SK, "centre", lambda ring: searched.append(len(ring)) or real(ring))
    cx, cz = tool.fcenter()
    for k in range(1, 4):
        tool.drag_to(cx + 4.0 * k, cz)
    assert searched == [] and tool.center == (cx + 12.0, cz)
    tool.drop_at(cx + 16.0, cz)
    assert len(searched) == 1
    assert tool.center == tuple(real(SK.dress(tool.sketch(), seed=5.0)))


def _big_c(cx=768.0, cz=-640.0, r=420.0, n=14):
    """A drawn C about 780u across, opening east (the owner drew one past the old 400u cap)."""
    import math
    m = n // 2
    out = [(cx + r * math.cos(math.radians(30 + 300 * k / (m - 1))),
            cz + 0.8 * r * math.sin(math.radians(30 + 300 * k / (m - 1)))) for k in range(m)]
    inner = [(cx + 0.5 * r * math.cos(math.radians(330 - 300 * k / (n - m - 1))),
              cz + 0.4 * r * math.sin(math.radians(330 - 300 * k / (n - m - 1)))) for k in range(n - m)]
    return [(round(x * 2) / 2, round(z * 2) / 2) for x, z in out + inner]


def test_a_big_drawn_coast_says_how_long_its_check_and_accept_take(app, tmp_path):
    """C35: a drawn coast's mint grows with its land -- a few seconds for a small one, tens of seconds for one near
    the 900u cap (C36; it was minutes before) -- so the card says how long, from the blocks its preview counted, for
    the check and for the Accept (the same mint, and every file written)."""
    from ff9mapkit.world import sketch as SK
    from .test_worldforest import Scripted
    run = Scripted()
    run.hold = True
    tool, _panel = _drawing(app, tmp_path, run)
    for c in CORNERS:
        tool.place(*c, 0.0)
    tool._timer.stop()
    tool._check()
    assert "Checking every gate (a few seconds)" in tool.verdict_lbl.text()
    run.pending = None
    tool.clear_corners_btn.click()
    big = _big_c()
    assert 700.0 < SK.span(SK.dress(big, seed=5.0)) <= SK.MAX_SPAN
    for c in big:
        tool.place(*c, 0.0)
    tool._timer.stop()
    n = len(tool._preview["blocks"])
    took = IE.mint_time(n)
    assert n > 80 and took not in ("a few seconds", "") and took != IE.mint_time(4)
    tool._check()
    assert f"Checking every gate ({took})" in tool.verdict_lbl.text()
    run.pending()
    assert tool.accept_btn.isEnabled()
    tool.accept_btn.click()
    accepting = IE.mint_time(n, "accept")
    assert "Writing the island into the draft" in tool.verdict_lbl.text() and f"({accepting})" in tool.verdict_lbl.text()
    assert IE.mint_seconds(n) * IE.ACCEPT_FACTOR > IE.mint_seconds(n)


def test_an_accept_says_its_own_time_when_the_check_is_quick(app, tmp_path):
    """C36: a coast can check in a few seconds and still take about 20 to accept (57 blocks: 10 s, 15 s); the Accept
    says its time whenever that time is more than a few seconds, and nothing when it is quick."""
    from .test_worldforest import Scripted
    tool, _panel = _drawing(app, tmp_path, Scripted())
    for n, check, accept in ((4, "a few seconds", ""), (57, "a few seconds", "about 20 seconds"),
                             (120, "about 20 seconds", "about 30 seconds")):
        tool._preview = {"ok": True, "blocks": [(0, k) for k in range(n)]}
        assert (tool.job_time("check"), tool.job_time("accept")) == (check, accept), n


def test_the_mint_time_is_the_measured_one_in_words():
    """``islandedit.mint_time``: the measured dry-run seconds (``MINT_SECONDS``, joined straight) said plainly."""
    assert IE.mint_time(0) == IE.mint_time(4) == "a few seconds"
    secs = [IE.mint_seconds(b) for b in range(0, 400, 5)]
    assert secs == sorted(secs) and all(s > 0 for s in secs)          # more land never takes less time
    for b, s in IE.MINT_SECONDS:
        assert abs(IE.mint_seconds(b) - s) < 1e-9                     # it passes through every measurement
    assert IE.mint_time(122) == "about 20 seconds" and IE.mint_time(122, "accept") == "about 30 seconds"   # C35's C
    assert IE.mint_time(IE.MINT_SECONDS[-1][0]) == "about 30 seconds"                  # the fattest coast the cap allows
    assert IE.mint_time(400) == "about a minute and a half"                            # (past it, the slope carried on)


def test_a_coast_that_crosses_itself_is_refused_while_it_is_drawn(app, tmp_path):
    from .test_worldforest import Scripted
    run = Scripted()
    tool, panel = _drawing(app, tmp_path, run)
    for c in ((66.0, -180.0), (126.0, -180.0), (66.0, -140.0), (126.0, -140.0)):     # a bow tie
        tool.place(*c, 0.0)
    tool._timer.stop()
    tool._check()
    assert not run.argvs                                 # refused by the cheap laws: no job runs
    assert "Not an island yet" in tool.verdict_lbl.text() and "crosses itself" in tool.verdict_lbl.text()
    assert len(panel._overlays) > 2 + 4                  # ...and marked where it crosses


def test_the_card_opens_a_drawn_step_again(app, tmp_path):
    from .test_worldforest import Scripted
    tool, panel = _card(app, tmp_path, Scripted())
    row = {"table": "island", "sketch": [list(c) for c in CORNERS], "seed": 9.0, "height": 3.6}
    tool.edit_row(row, label="island", on_accepted=lambda *a: None, on_cancel=lambda *a: None)
    assert tool.drawn() and tool.sketch() == CORNERS and tool.seed.value() == 9
    assert RC.canon(tool.row()) == RC.canon(row)
    assert np.allclose(panel._ghost["poly"], IE.outline(None, seed=9.0, sketch=CORNERS))
    tool2, _p = _card(app, tmp_path / "b", Scripted())
    tool2.edit_row({"table": "island", "center": [96.0, -160.0], "seed": 5.0}, label="island",
                   on_accepted=lambda *a: None, on_cancel=lambda *a: None)
    assert not tool2.drawn() and tool2.center == (96.0, -160.0)


def test_a_step_whose_coast_was_shaped_is_refused_in_words_not_its_key(app, tmp_path):
    """A recipe row with coast edits (world-island --coast-edit; Open recipe brings one in): the card has no handle
    for them, so it must not open the step (its Accept would mint the island without them), and the bar's banner
    ("Not opened in its card: <this>. Delete still works.") says why in words -- it said the row's key, coast_edits."""
    from .test_worldforest import Scripted
    for sub, row in (("r", {"table": "island", "center": [96.0, -160.0], "seed": 5.0,
                            "coast_edits": [[119.0, -160.0, 30.0, 2.5]]}),
                     ("d", {"table": "island", "sketch": [list(c) for c in CORNERS], "seed": 9.0,
                            "coast_edits": [[96.0, -140.0, 30.0, 2.5], [80.0, -150.0, 24.0, -2.0]]})):
        tool, _p = _card(app, tmp_path / sub, Scripted())
        with pytest.raises(ValueError) as e:
            tool.edit_row(row, label="island", on_accepted=lambda *a: None, on_cancel=lambda *a: None)
        n = len(row["coast_edits"])
        assert str(e.value) == (f"its coast is shaped in {n} place{'s' if n != 1 else ''}, which this card has no "
                                "handle for: the Shape a coast card opens it")
        assert "_" not in str(e.value) and not tool.editing()
        tool.close_tool()


# ---------------------------------------------------------------- a rolled shape's coast-only gates
STEEP = dict(center=(1214.2, -308.5), radius=31.4, seed=216.0)     # a blob whose corner dent stands the wall up


def test_the_coast_laws_are_the_mint_s_own_and_cost_no_job():
    """A deep corner dent stands a blob's wall near vertical: the mint's walk-filter gate refuses it, and the card's
    coast laws say so from the outline alone, marking the spot."""
    built = I.build_landmass(center=STEEP["center"], base_radius=STEEP["radius"], seed=STEEP["seed"], stamps=None)
    rep = I.verify_landmass(built)
    assert rep["walk_filter_fails"] > 0 and not rep["clean"]
    cl = IE.coast_laws(STEEP["center"], radius=STEEP["radius"], seed=STEEP["seed"])
    assert not cl["ok"] and "too steep" in cl["why"] and cl["where"]
    ring = IE.outline(STEEP["center"], radius=STEEP["radius"], seed=STEEP["seed"])
    assert all(np.hypot(ring[:, 0] - x, ring[:, 1] - z).min() < 4.0 for x, z in cl["where"])   # marks on the coast
    assert "the cliff wall stands too steep" in I.refusal_reasons(rep)[0]
    assert IE.coast_laws((96.0, -160.0), radius=24.0, seed=5.0) == {"ok": True, "why": "", "where": []}


@pytest.mark.parametrize("k", range(4))
def test_the_steep_wall_count_is_the_mint_s_walk_filter_count(k):
    """THE FENCE: ``steep_wall_points`` re-walks the mint's wall from the outline; held to ``verify_landmass`` over
    seeded blobs of every lobe count (a mint that changes its wall must change this with it)."""
    import random
    rng = random.Random(1200 + k)
    seen = 0
    for _ in range(10):
        c = (round(100 + 1300 * rng.random(), 1), round(-100 - 1000 * rng.random(), 1))
        r, s, lobes = round(rng.uniform(16, 60), 1), float(rng.randint(0, 996)), rng.choice((1, 1, 2, 3))
        try:
            built = I.build_landmass(center=c, base_radius=r, seed=s, lobes=lobes, stamps=None)
        except ValueError:
            continue
        rep = I.verify_landmass(built)
        pts = I.steep_wall_points(built["outline"], center=c, radii=I._blob_radii(c, r, s, lobes))
        assert (len(pts) > 0) == (rep["walk_filter_fails"] > 0), (c, r, s, lobes)
        ok = rep["walk_filter_fails"] == 0 and rep["shape"]["ok"]
        assert IE.coast_laws(c, radius=r, seed=s, lobes=lobes)["ok"] == ok, (c, r, s, lobes)
        seen += 1
    assert seen >= 8


def test_the_card_refuses_a_steep_shape_at_once_and_new_shape_rolls_past_it(app, tmp_path):
    from .test_worldforest import Scripted
    run = Scripted()
    tool, panel = _card(app, tmp_path, run)
    tool.radius.setValue(31.0)                           # (the spin is whole units: a steep seed at r31)
    steep = next(s for s in range(997)
                 if not IE.coast_laws((1214.0, -308.5), radius=31.0, seed=float(s))["ok"])
    tool.seed.setValue(steep)
    tool.place(1214.0, -308.5)
    tool._timer.stop()
    tool._check()
    assert not run.argvs and "Not this shape" in tool.verdict_lbl.text()
    assert "New shape rolls one that passes" in tool.verdict_lbl.text()
    for _ in range(12):                                  # New shape: only seeds whose coast passes
        tool.reroll_btn.click()
        assert IE.coast_laws(tool.center, radius=31.0, seed=float(tool.seed.value()))["ok"]


def test_a_refused_mint_says_why_in_words(monkeypatch, tmp_path):
    """The mint's refusal leads with its reasons and advice; the verdict the card reads carries only those (the
    full report stays in the printed text), with the steep wall's marks."""
    from ff9mapkit.world import mesh as M
    monkeypatch.setattr(I, "_real_block_parts", lambda blk, **k: {})
    monkeypatch.setattr(M, "mod_overwrite_gate", lambda *a, **k: None)
    monkeypatch.setattr(I, "_sea_plane", lambda disc, game: None)
    with pytest.raises(I.LandmassRefused, match="the cliff wall stands too steep in 1 place") as exc:
        I.landmass("modx", center=STEEP["center"], base_radius=STEEP["radius"], seed=STEEP["seed"], flat=True,
                   game=tmp_path, dry_run=True)
    e = exc.value
    assert str(e).startswith("landmass NOT CLEAN -- refusing to deploy: the cliff wall stands too steep")
    assert "Roll another --seed" in str(e) and "Full report: {" in str(e)
    assert e.gate == "mint" and e.where and e.reasons
    game = _game(tmp_path / "g")
    rep = tmp_path / "v.json"
    argv = ["--game", str(game), "world-island", "--mod-folder", "M", "--center", "1214.2,-308.5", "--radius", "31.4",
            "--seed", "216", "--flat", "--dry-run", "--report-json", str(rep)]
    assert cli.main(argv) == 2
    v = json.loads(rep.read_text())
    assert v["refused"]["gate"] == "mint" and "Full report" not in v["refused"]["message"]
    assert v["refused"]["message"].startswith("the cliff wall stands too steep in 1 place")
    assert v["refused"]["where"] == [list(w) for w in e.where]


# ---------------------------------------------------------------- THE ACCEPTANCE, on real bytes
def _bytes(root: Path) -> dict:
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in (root / "FF9_Data" / "WorldMap").rglob("*.ff9mesh") if ".bak-" not in p.name}


def test_the_card_s_call_the_hand_typed_call_and_the_recipe_mint_the_same_island(tmp_path):
    if REAL_GAME is None:
        warnings.warn("the island card's identity went unchecked on real bytes: no FF9 install + UnityPy. Re-run in "
                      "the MAIN repo (C:/gd/Dream-World-IX/ff9mapkit).", UserWarning)
        pytest.skip("needs the FF9 install + UnityPy")
    scratch = _game(tmp_path)                            # made first: a missing folder must never resolve elsewhere
    src = _mod(scratch, "Src", ((0, 0),))
    assert src.is_relative_to(tmp_path)
    land = IE.stock_land(game=REAL_GAME)
    center = next((64.0 * bx + 32.0, -(64.0 * by + 32.0)) for by in range(2, 18) for bx in range(1, 23)
                  if not {(bx + i, by + j) for i in (-1, 0, 1) for j in (-1, 0, 1)} & land)
    argv = IE.command("X", center, seed=5, dry_run=False)
    drafts = []
    for name in ("editor", "hand"):
        d = D.ensure_draft(src, game=REAL_GAME, root=tmp_path / name)
        drafts.append(d)
        assert cli.main(["--game", str(REAL_GAME)] + [str(d) if a == "X" else a for a in argv]) == 0
    composed = D.ensure_draft(src, game=REAL_GAME, root=tmp_path / "composed")
    recipe = tmp_path / "r.toml"
    recipe.write_text(RC.dumps([RC.row_for(argv)]), encoding="utf-8")
    assert cli.main(["--game", str(REAL_GAME), "world-fuse", str(recipe), "--mod-folder", str(composed)]) == 0
    ed = _bytes(drafts[0])
    assert ed == _bytes(drafts[1]) == _bytes(composed) and ed != _bytes(src)

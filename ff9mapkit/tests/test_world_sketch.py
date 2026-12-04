"""A coast you draw (``world-island --sketch``, ``world/sketch.py``): the corners dressed into the kit's coast
language, the cheap laws, the mint through the custom outline, the canonical frame, and the command / recipe /
``world-fuse`` row -- plus the two meadow-stamp guards the sketch sweep found (they fix blob mints too):

* THE RAGGED STAMP (``grassland.stamp_tiles_box``): a stock stamp whose triangles do not cover its box left a hole
  in the grass wherever it was placed;
* THE LIP T-JUNCTION (``island.LIP_T_GUARD``): a stamp box laid against a lip piece's cut vertex met it in a T.

Every guard here is BROKEN ONCE in its own test: the crescent without its rounded tips, the T guard switched off."""
from __future__ import annotations

import math

import numpy as np
import pytest

from ff9mapkit import cli
from ff9mapkit.world import fuse as FU
from ff9mapkit.world import grassland as G
from ff9mapkit.world import island as I
from ff9mapkit.world import islandedit as IE
from ff9mapkit.world import mesh as M
from ff9mapkit.world import recipe as RC
from ff9mapkit.world import sketch as SK

CX, CZ = 672.0, -608.0


def _at(pts, cx=CX, cz=CZ):
    return [(cx + x, cz + z) for x, z in pts]


TRIANGLE = _at([(-30, -20), (34, -14), (0, 36)])
BAR = _at([(-70, -10), (70, -14), (72, 12), (-68, 14)])
ELL = _at([(-40, -40), (-10, -40), (-8, 10), (40, 12), (40, 40), (-40, 40)])
CRESCENT = _at([(0, -50), (30, -30), (40, 0), (30, 30), (0, 50), (12, 26), (18, 0), (12, -26)])
HOOK = _at([(-50, 30), (-50, -30), (10, -40), (50, -10), (40, 30), (10, 34), (16, 6), (-4, -8), (-24, 0), (-22, 34)])
SHAPES = {"triangle": TRIANGLE, "bar": BAR, "L": ELL, "crescent": CRESCENT, "hook": HOOK}


# ---------------------------------------------------------------- the words a command spells
def test_parse_and_fmt_are_each_other_s_inverse():
    pts = SK.parse("600,-560 700.5,-570;690,-640.5")
    assert pts == [(600.0, -560.0), (700.5, -570.0), (690.0, -640.5)]
    assert SK.fmt(pts) == "600,-560 700.5,-570 690,-640.5"
    assert SK.parse(SK.fmt(pts)) == pts
    with pytest.raises(ValueError, match="corner 2 is 'seven'"):
        SK.parse("1,2 seven 3,4")
    with pytest.raises(ValueError, match="not a finite point"):
        SK.parse("1,2 nan,4 5,6")


# ---------------------------------------------------------------- the dressing
def test_the_same_corners_and_seed_draw_the_same_coast():
    a, b = SK.dress(HOOK, seed=7.0), SK.dress(HOOK, seed=7.0)
    assert a == b
    assert SK.dress(HOOK, seed=8.0) != a                 # the seed is the wobble
    assert SK.area2(a) > 0                               # always counter-clockwise, whichever way it was drawn
    back = SK.dress(HOOK[::-1], seed=7.0)
    assert SK.area2(back) > 0 and len(back) == len(a)
    assert abs(abs(SK.area2(back)) - abs(SK.area2(a))) < 0.02 * abs(SK.area2(a))


@pytest.mark.parametrize("name", sorted(SHAPES))
def test_the_coast_runs_through_its_corners_at_an_even_step(name):
    ring = SK.dress(SHAPES[name], seed=3.0)
    step = [math.dist(ring[i], ring[(i + 1) % len(ring)]) for i in range(len(ring))]
    assert max(step) < 8.0                               # no rim edge the grain gate refuses
    assert 0.5 < min(step) and max(step) < 3 * SK.SPACING
    # every corner the user laid is ON the coast, give or take the dressing (its bands sum to under 3.7u) and the
    # rounding of a doubled-back tip
    for cx, cz in SHAPES[name]:
        assert min(math.dist((cx, cz), p) for p in ring) < 6.0
    assert max(SK._vertex_turn(ring, i) for i in range(len(ring))) <= SK.TIP_TURN + 1e-6


def test_a_sketch_moves_whole():
    a = SK.dress(TRIANGLE, seed=5.0)
    b = SK.dress(SK.moved(TRIANGLE, 64.0, -128.0), seed=5.0)
    assert np.allclose(np.asarray(b) - np.asarray(a), (64.0, -128.0), atol=1e-9)


def test_too_few_too_many_and_doubled_corners_are_refused():
    with pytest.raises(SK.SketchRefused, match="3 to 48 corners, not 2"):
        SK.dress(TRIANGLE[:2])
    with pytest.raises(SK.SketchRefused, match="not 49"):
        SK.dress([(CX + 100 * math.cos(k / 49 * 6.283), CZ + 100 * math.sin(k / 49 * 6.283)) for k in range(49)])
    with pytest.raises(SK.SketchRefused, match="corners 1 and 2 stand on one spot") as exc:
        SK.dress([TRIANGLE[0], (TRIANGLE[0][0] + 0.5, TRIANGLE[0][1])] + TRIANGLE[1:])
    assert exc.value.where == [TRIANGLE[0]]


# ---------------------------------------------------------------- the cheap laws
@pytest.mark.parametrize("name", sorted(SHAPES))
def test_the_sample_sketches_pass_the_cheap_laws(name):
    for seed in (1.0, 7.0, 42.0):
        ck = SK.check(SK.dress(SHAPES[name], seed=seed))
        assert ck["ok"], (name, seed, ck["why"])
        assert SK.MED_TURN[0] <= ck["shape"]["med_turn"] <= SK.MED_TURN[1]


def test_the_shape_law_is_the_mint_s_own_measurement():
    ring = SK.dress(BAR, seed=4.0)
    assert SK.check(ring)["shape"] == M.outline_shape_stats(ring)
    built = I.build_landmass(center=SK.centre(ring), outline=ring, seed=4.0, n_patches=0)
    assert {k: v for k, v in I.verify_landmass(built)["shape"].items() if k != "ok"} == SK.check(ring)["shape"]


def test_a_coast_that_crosses_itself_is_refused_where_it_crosses():
    bow = _at([(-30, -20), (30, -20), (-30, 20), (30, 20)])          # a bow tie
    ck = SK.check(SK.dress(bow, seed=1.0))
    assert not ck["ok"] and "crosses itself" in ck["why"] and ck["where"]
    assert all(abs(x - CX) < 20 and abs(z - CZ) < 20 for x, z in ck["where"])   # the marks stand at the crossing


def test_a_speck_a_thin_neck_and_a_continent_are_refused():
    speck = SK.check(SK.dress(_at([(-6, -5), (6, -5), (0, 6)]), seed=1.0))
    assert not speck["ok"] and "too small to hold ground" in speck["why"]
    dumbbell = _at([(-40, -16), (-10, -2), (10, -2), (40, -16), (40, 16), (10, 2), (-10, 2), (-40, 16)])
    neck = SK.check(SK.dress(dumbbell, seed=1.0, undulation=0.0, ripple=0.0))
    assert not neck["ok"] and "too close together" in neck["why"]
    assert all(abs(x - CX) < 16 for x, _z in neck["where"])          # the marks stand in the neck
    half = SK.MAX_SPAN / 2 + 50
    wide = SK.check(SK.dress(_at([(-half, -40), (half, -40), (half, 40), (-half, 40)]), seed=1.0))
    assert not wide["ok"] and f"spans more than {SK.MAX_SPAN:g}u" in wide["why"]


def test_a_straight_coast_is_too_straight_without_its_ripple():
    """The ripple band is what keeps a long straight stretch in stock's language (a median turn of 8 degrees or more
    per 8u): the same bar with both bands off reads too straight."""
    bare = SK.check(SK.dress(_at([(-150, -40), (150, -40), (150, 40), (-150, 40)]), seed=1.0, undulation=0.0,
                             ripple=0.0))
    assert not bare["ok"] and "too straight" in bare["why"]
    assert SK.check(SK.dress(_at([(-150, -40), (150, -40), (150, 40), (-150, 40)]), seed=1.0))["ok"]


# ---------------------------------------------------------------- the centre the mint grounds on
def test_the_centre_stands_on_the_land():
    for name, pts in SHAPES.items():
        ring = SK.dress(pts, seed=2.0)
        cx, cz = SK.centre(ring)
        assert SK._inside(cx, cz, ring), name
        assert SK._coast_distance(cx, cz, ring) >= 4.0, name
        assert cx * 2 == int(cx * 2) and cz * 2 == int(cz * 2)        # on the editor's half-unit grid
    # a horseshoe's centroid lies in its bay: the centre is then the land point farthest from the coast
    arc = [math.radians(a) for a in (-140, -90, -45, 0, 45, 90, 140)]
    shoe = _at([(52 * math.cos(a), 52 * math.sin(a)) for a in arc]
               + [(30 * math.cos(a), 30 * math.sin(a)) for a in reversed(arc)])
    ring = SK.dress(shoe, seed=2.0)
    assert SK.check(ring)["ok"]
    n = len(ring)
    a2 = SK.area2(ring)
    gx = sum((ring[i][0] + ring[(i + 1) % n][0]) * (ring[i][0] * ring[(i + 1) % n][1]
                                                    - ring[(i + 1) % n][0] * ring[i][1]) for i in range(n)) / (3 * a2)
    gz = sum((ring[i][1] + ring[(i + 1) % n][1]) * (ring[i][0] * ring[(i + 1) % n][1]
                                                    - ring[(i + 1) % n][0] * ring[i][1]) for i in range(n)) / (3 * a2)
    assert not SK._inside(gx, gz, ring)                  # the centroid: open water
    cx, cz = SK.centre(ring)
    assert SK._inside(cx, cz, ring) and SK._coast_distance(cx, cz, ring) >= 8.0
    built = I.build_landmass(center=(cx, cz), outline=ring, seed=2.0, n_patches=0)
    assert I.verify_landmass(built)["clean"]             # ...and a horseshoe mints clean


def _farthest_inside_by_the_old_loop(ring):
    """``sketch.centre``'s fallback as it was, point by point (the reference the fast search must equal)."""
    xs, zs = [p[0] for p in ring], [p[1] for p in ring]
    best = None
    x = math.floor(min(xs) / 2.0) * 2.0 + 1.0
    while x < max(xs):
        z = math.floor(min(zs) / 2.0) * 2.0 + 1.0
        while z < max(zs):
            if SK._inside(x, z, ring):
                d = SK._coast_distance(x, z, ring)
                if best is None or d > best[0]:
                    best = (d, x, z)
            z += 2.0
        x += 2.0
    return None if best is None else (best[1], best[2])


def _c_shape(n, r, cx=768.0, cz=-640.0):
    """``n`` corners round a C (a 300-degree arc, outer then inner) about ``2 r`` across: the owner's drawn shape."""
    m = n // 2 + n % 2
    out = [(cx + r * math.cos(math.radians(30 + 300 * k / (m - 1))),
            cz + 0.8 * r * math.sin(math.radians(30 + 300 * k / (m - 1)))) for k in range(m)]
    inner = [(cx + 0.5 * r * math.cos(math.radians(330 - 300 * k / (n - m - 1))),
              cz + 0.4 * r * math.sin(math.radians(330 - 300 * k / (n - m - 1)))) for k in range(n - m)]
    return [(round(x, 1), round(z, 1)) for x, z in out + inner]


@pytest.mark.parametrize("shape,seed", [("shoe", 2.0), ("crescent", 3.0), ("c24", 5.0), ("c60", 7.0), ("c60", 8.0)])
def test_the_farthest_land_point_is_the_old_loop_s_own(shape, seed):
    """THE SAME POINT, FAST: the numpy search returns the old point-by-point loop's point exactly (the mint is centred
    on it), on a crescent's bay-side centroid and on drawn Cs of 24 and 60 units' radius."""
    arc = [math.radians(a) for a in (-140, -90, -45, 0, 45, 90, 140)]
    pts = {"shoe": _at([(52 * math.cos(a), 52 * math.sin(a)) for a in arc]
                       + [(30 * math.cos(a), 30 * math.sin(a)) for a in reversed(arc)]),
           "crescent": CRESCENT, "c24": _c_shape(8, 24.0 * 2), "c60": _c_shape(10, 60.0)}[shape]
    ring = SK.dress(pts, seed=seed)
    assert SK._farthest_inside(ring) == _farthest_inside_by_the_old_loop(ring)


def test_a_big_drawn_c_finds_its_centre_without_freezing_the_editor():
    """The owner's lag: a C about 300u across took the old loop 2 to 6.6 s per corner and drag step, on the window's
    thread. The bound here is loose (a loaded machine), the old loop's best was 2.2 s."""
    import time
    ring = SK.dress(_c_shape(12, 170.0), seed=5.0)
    assert len(ring) > 500
    t0 = time.perf_counter()
    cx, cz = SK.centre(ring)
    took = time.perf_counter() - t0
    assert SK._inside(cx, cz, ring) and took < 1.0, took


# ---------------------------------------------------------------- the mint: every gate, hermetic
@pytest.mark.parametrize("name", sorted(SHAPES))
def test_a_sketched_island_passes_every_mint_gate(name):
    for seed in (1.0, 42.0):
        ring = SK.dress(SHAPES[name], seed=seed)
        built = I.build_landmass(center=SK.centre(ring), outline=ring, seed=seed, n_patches=0)
        rep = I.verify_landmass(built)
        assert rep["clean"], (name, seed, {k: v for k, v in rep.items() if k not in ("placement", "texgates")})
        assert rep["lip_streaks"] == 0


def test_the_rounded_tips_are_what_lets_the_wall_follow_a_crescent(monkeypatch):
    """BREAK IT: without ``_capes`` the crescent's horn turns over 110 degrees at one ring vertex, the wall's crest
    crosses itself there, and the mint leaves a hole its closed-surface gate refuses."""
    monkeypatch.setattr(SK, "_capes", lambda ring, **k: list(ring))
    ring = SK.dress(CRESCENT, seed=1.0)
    assert max(SK._vertex_turn(ring, i) for i in range(len(ring))) > 100.0
    ck = SK.check(ring)
    assert not ck["ok"] and "too sharp for the cliff wall" in ck["why"] and ck["where"]
    built = I.build_landmass(center=SK.centre(ring), outline=ring, seed=1.0, n_patches=0)
    rep = I.verify_landmass(built)
    assert not rep["clean"] and rep["open_edges"] > 0


# ---------------------------------------------------------------- THE LATTICE-LINE T
T_CRESCENT = [(1380.0, -160.0), (1410.0, -140.0), (1420.0, -110.0), (1410.0, -80.0), (1380.0, -60.0),
              (1392.0, -84.0), (1398.0, -110.0), (1392.0, -136.0)]


def test_two_lip_tris_meeting_along_a_lattice_line_are_welded(monkeypatch):
    """A crowded lip (this crescent's north tip, seed 3) left one grass piece holding a vertex part way along an edge
    its neighbour kept whole: three open edges, a refused island. The weld splits the whole edge there. BREAK IT:
    with the weld off the open edges are back."""
    ring = SK.dress(T_CRESCENT, seed=3.0)
    assert SK.check(ring)["ok"]
    kw = dict(center=SK.centre(ring), outline=ring, seed=3.0, n_patches=0)
    rep = I.verify_landmass(I.build_landmass(**kw))
    assert rep["clean"] and rep["open_edges"] == 0
    monkeypatch.setattr(I, "LATTICE_T_WELD", False)
    rep = I.verify_landmass(I.build_landmass(**kw))
    assert not rep["clean"] and rep["open_edges"] == 3


def test_the_weld_hands_a_clean_lip_back_untouched():
    """No mint that built clean changes: with nothing to weld, every piece comes back the very tuple that went in."""
    whole = ((0.0, 3.2, 0.0), (4.0, 3.2, 0.0), (4.0, 3.2, -4.0))
    lip = ((4.0, 3.2, 0.0), (5.5, 3.2, -1.0), (4.0, 3.2, -4.0))
    pieces = [((0, -1), whole), ((1, -1), lip)]
    out = I._weld_lattice_ts(pieces)
    assert out == pieces and all(a[1] is b[1] for a, b in zip(out, pieces))
    # ...and a vertex part way along the shared edge splits the whole one there, in its own cell
    cut = ((4.0, 3.2, -1.5), (5.5, 3.2, -1.0), (4.0, 3.2, -4.0))
    out = I._weld_lattice_ts([((0, -1), whole), ((1, -1), ((4.0, 3.2, 0.0), (5.5, 3.2, -1.0), (4.0, 3.2, -1.5))),
                              ((1, -1), cut)])
    assert [c for c, _t in out] == [(0, -1), (0, -1), (1, -1), (1, -1)]
    assert out[0][1] == ((4.0, 3.2, 0.0), (4.0, 3.2, -1.5), (0.0, 3.2, 0.0))
    assert out[1][1] == ((4.0, 3.2, -1.5), (4.0, 3.2, -4.0), (0.0, 3.2, 0.0))
    # a vertex the gate reads as the edge's own end (the same 3-decimal key) is left alone
    near = ((4.0, 3.2, -0.0004), (5.5, 3.2, -1.0), (4.0, 3.2, -4.0))
    assert I._weld_lattice_ts([((0, -1), whole), ((1, -1), near)])[0][1] is whole


# ---------------------------------------------------------------- landmass(sketch=): the deploy path
def _hermetic(monkeypatch):
    monkeypatch.setattr(I, "_real_block_parts", lambda blk, **k: {})
    monkeypatch.setattr(M, "mod_overwrite_gate", lambda *a, **k: None)
    monkeypatch.setattr(I, "_sea_plane", lambda disc, game: None)


def test_landmass_mints_the_sketch_and_reports_it(monkeypatch, tmp_path):
    _hermetic(monkeypatch)
    s = I.landmass("modx", sketch=TRIANGLE, seed=7.0, flat=True, game=tmp_path, dry_run=True)
    assert s["sketch"] == [list(p) for p in TRIANGLE] and s["radius"] is None and s["seed"] == 7.0
    ring = SK.dress(TRIANGLE, seed=7.0)
    assert tuple(s["center"]) == SK.centre(ring) and SK._inside(*s["center"], ring)
    assert s["report"]["clean"] and len(s["blocks"]) >= 1


def test_a_sketch_places_itself_and_takes_no_blob_handles(monkeypatch, tmp_path):
    _hermetic(monkeypatch)
    kw = dict(seed=7.0, flat=True, game=tmp_path, dry_run=True)
    with pytest.raises(ValueError, match="a sketch places itself"):
        I.landmass("modx", sketch=TRIANGLE, center=(CX, CZ), **kw)
    with pytest.raises(ValueError, match="no lobes, beach or prefab frame"):
        I.landmass("modx", sketch=TRIANGLE, lobes=2, **kw)
    with pytest.raises(ValueError, match="keeps the default cliff run"):
        I.landmass("modx", sketch=TRIANGLE, rim_run=0.6, **kw)
    with pytest.raises(SK.SketchRefused, match="crosses itself") as exc:
        I.landmass("modx", sketch=_at([(-30, -20), (30, -20), (-30, 20), (30, 20)]), **kw)
    assert exc.value.where                               # the refusal carries its marks


def test_one_canonical_frame_whichever_side_of_the_seam_it_was_drawn(monkeypatch, tmp_path):
    """A sketch drawn a world's width away is the same island: folded whole until its centre stands in [0, 1536)."""
    _hermetic(monkeypatch)
    kw = dict(seed=7.0, flat=True, game=tmp_path, dry_run=True)
    home = I.landmass("modx", sketch=TRIANGLE, **kw)
    for dx in (1536.0, -1536.0):
        far = I.landmass("modx", sketch=SK.moved(TRIANGLE, dx, 0.0), **kw)
        assert far["sketch"] == home["sketch"] and far["center"] == home["center"]
        assert far["blocks"] == home["blocks"]


def test_a_bare_sketch_has_a_seed_of_its_own():
    assert SK.default_seed(TRIANGLE) == float(int(TRIANGLE[0][0] * 7 + TRIANGLE[0][1] * 13) % 997)
    assert 0 <= SK.default_seed([(-5.0, -3.0), (1, 1), (2, 2)]) < 997


# ---------------------------------------------------------------- the command, the row, the recipe
def test_the_command_spells_the_sketch_and_the_row_is_the_command():
    pts = SK.snapped(TRIANGLE)
    argv = IE.command("M", None, seed=17, height=3.6, ground="snow", sketch=pts, report="r.json")
    assert argv == ["world-island", "--mod-folder", "M", "--sketch", SK.fmt(pts), "--seed", "17", "--height", "3.6",
                    "--ground", "snow", "--dry-run", "--report-json", "r.json"]
    a = cli.build_parser().parse_args(argv)
    assert a.sketch == SK.fmt(pts) and a.center is None and a.cell is None
    row = RC.row_for(IE.command("-", None, seed=5, sketch=pts, dry_run=False))
    assert row == {"table": "island", "sketch": [list(p) for p in pts], "seed": 5.0}
    assert RC.canon(row) == row
    cx, cz = SK.centre(SK.dress(pts, seed=5.0))
    assert RC.anchor(row) == (cx, cz)
    assert RC.label(row) == f"island drawn with 3 corners, seed 5 at {RC._num(cx)}, {RC._num(cz)}"
    with pytest.raises(ValueError, match="no radius or lobes"):
        RC.row_for(["world-island", "--mod-folder", "-", "--sketch", SK.fmt(pts), "--seed", "5", "--lobes", "2"])
    with pytest.raises(ValueError, match="not a file of them"):
        RC.row_for(["world-island", "--mod-folder", "-", "--sketch", "@corners.txt", "--seed", "5"])
    # the placement flags are one group: a sketch beside a centre is the parser's refusal
    with pytest.raises(SystemExit):
        cli.build_parser().parse_args(["world-island", "--mod-folder", "M", "--sketch", "1,2 3,4 5,6",
                                       "--center", "1,2"])


def test_the_ghost_is_the_coast_the_mint_builds_and_the_window_follows_it():
    pts = SK.snapped(HOOK)
    ring = IE.outline(None, seed=9.0, sketch=pts)
    built = I.build_landmass(center=SK.centre([tuple(p) for p in ring]), outline=[tuple(p) for p in ring], seed=9.0,
                             n_patches=0)
    assert np.allclose(np.asarray(built["outline"]), ring)
    assert {tuple(b) for b in built["blocks"]} <= set(IE.footprint(ring))
    step = {"row": {"table": "island", "sketch": [list(p) for p in pts], "seed": 9.0}, "cells": []}
    assert {(bx % 24, by) for bx, by in IE.footprint(ring)} <= RC.replay_window(step)


def test_the_cli_reads_a_sketch_inline_or_from_a_file_and_reports_its_marks(monkeypatch, tmp_path):
    import json
    calls = []

    def landmass(mod, **kw):
        calls.append(kw)
        return {"op": "landmass", "center": [1.0, 2.0], "seed": kw["seed"], "radius": None, "sketch":
                [list(p) for p in kw["sketch"]], "blocks": [{"block": [1, 2], "verts": 3, "tris": 1}],
                "report": {"clean": True}, "area": None}
    monkeypatch.setattr(I, "landmass", landmass)
    rep = tmp_path / "v.json"
    pts = SK.snapped(TRIANGLE)
    assert cli.main(["--game", str(tmp_path)] + IE.command("M", None, seed=5, sketch=pts, report=rep)) == 0
    assert calls[-1]["sketch"] == pts and "center" not in calls[-1] and "cell" not in calls[-1]
    v = json.loads(rep.read_text())
    assert v["ok"] and v["sketch"] == [list(p) for p in pts]
    f = tmp_path / "corners.txt"
    f.write_text(SK.fmt(pts).replace(" ", "\n"), encoding="utf-8")
    assert cli.main(["--game", str(tmp_path), "world-island", "--mod-folder", "M", "--sketch", f"@{f}", "--seed", "5",
                     "--dry-run"]) == 0
    assert calls[-1]["sketch"] == pts

    def refuse(mod, **kw):
        raise SK.SketchRefused("the sketch is not an island the mint can build: the coast crosses itself",
                               [(10.0, -20.0)])
    monkeypatch.setattr(I, "landmass", refuse)
    assert cli.main(["--game", str(tmp_path)] + IE.command("M", None, seed=5, sketch=pts, report=rep)) == 2
    v = json.loads(rep.read_text())
    assert not v["ok"] and v["refused"]["where"] == [[10.0, -20.0]] and "crosses itself" in v["refused"]["message"]


def test_the_island_row_runs_the_command_s_own_call(monkeypatch, tmp_path):
    import inspect
    sig = inspect.signature(I.landmass)
    calls = []

    def landmass(mod, **kw):
        bound = sig.bind(mod, **kw)
        bound.apply_defaults()
        calls.append({k: v for k, v in bound.arguments.items() if k not in ("game", "mod_folder")})
        return {"op": "landmass", "center": [1.0, 2.0], "seed": kw["seed"], "radius": None, "sketch":
                [list(p) for p in kw["sketch"]], "blocks": [{"block": [1, 2], "verts": 3, "tris": 1}],
                "report": {"clean": True}, "area": None}
    monkeypatch.setattr(I, "landmass", landmass)
    (tmp_path / "StreamingAssets").mkdir()
    argv = IE.command("Src", None, seed=17, height=3.6, ground="snow", sketch=SK.snapped(HOOK), dry_run=False)
    assert cli.main(["--game", str(tmp_path)] + argv) == 0
    by_hand = list(calls)
    calls.clear()
    row = RC.row_for(argv)
    FU.compose_layout("Src", {"island": [{k: v for k, v in row.items() if k != "table"}]}, game=tmp_path)
    assert calls == by_hand
    both = FU.compose_layout("Src", {"island": [{"sketch": row["sketch"], "seed": 1.0, "center": [1, 2]}]},
                             game=tmp_path)
    assert not both["clean"] and "places itself" in both["gates"][-1]["error"]


# ---------------------------------------------------------------- THE RAGGED STAMP
def _cell(ci, cj, fam="B"):
    """One whole 4u cell of a synthetic stamp: two triangles, a lawful UV affine."""
    rec = {"au": -0.01513671875, "bu": 0.0, "cu": 0.4541015625, "av": 0.0, "bv": 0.0078125, "cv": 0.369140625,
           "fam": fam}                                   # a stock strip cell's own affine: UVs in the B region
    return [{"poly": [[0.0, 4.0], [4.0, 4.0], [4.0, 0.0]], **rec}, {"poly": [[0.0, 4.0], [4.0, 0.0], [0.0, 0.0]], **rec}]


def _stamp(w, h):
    return {"block": [0, 0], "core": 1, "w": w, "h": h, "trunc": 0,
            "cells": {f"{i},{j}": _cell(i, j) for i in range(w) for j in range(h)}}


def _notched():
    """A 3x3 stamp as stock's ragged ones are: a triangle of its top row stops at an INSIDE point (no vertex of it
    stands part way along the border, so the border-lattice guard passes it) and leaves a notch under the border."""
    s = _stamp(3, 3)
    s["cells"]["1,2"][0] = {**s["cells"]["1,2"][0], "poly": [[0.0, 4.0], [2.0, 3.0], [4.0, 0.0]]}
    return s


def test_a_stamp_must_cover_its_box_and_nothing_else():
    whole = _stamp(3, 3)
    assert G.stamp_tiles_box(whole)
    assert not G.stamp_tiles_box(_notched())             # a triangle of the top row stops short of the border
    poke = _stamp(3, 3)                                  # ...and one that reaches 1u past it
    poke["cells"]["2,2"][0] = {**poke["cells"]["2,2"][0], "poly": [[0.0, 4.0], [5.0, 4.0], [4.0, 0.0]]}
    assert not G.stamp_tiles_box(poke)
    hair = _stamp(3, 3)                                  # stock's float noise is not a notch
    hair["cells"]["1,1"][0] = {**hair["cells"]["1,1"][0], "poly": [[0.0, 4.0], [4.0, 4.0], [4.0, 0.0001]]}
    assert G.stamp_tiles_box(hair)


def test_a_ragged_stamp_is_passed_over_and_the_next_one_placed():
    cells = [(i, j) for i in range(40, 60) for j in range(-160, -140)]
    notch = _notched()
    whole = {**_stamp(3, 3), "trunc": 6}                 # a worse-ranked stamp: placed only because the first is not
    placed, stamped = G.place_stamps(cells, [notch, whole], box_ok=lambda box: True, n_patches=2)
    assert len(placed) == 2 and all(pl[5] is whole for pl in placed)
    assert G.place_stamps(cells, [notch], box_ok=lambda box: True, n_patches=2) == ([], {})


def test_a_mint_with_only_a_ragged_stamp_is_whole_grass():
    """The hole itself: the notched stamp forced into a mint leaves open edges; passed over, the mint is clean."""
    kw = dict(center=(CX, CZ), base_radius=34.0, seed=3.0, n_patches=1)
    built = I.build_landmass(stamps=[_notched()], **kw)
    rep = I.verify_landmass(built)
    assert not built["placements"] and rep["clean"] and rep["open_edges"] == 0
    built = I.build_landmass(stamps=[_stamp(3, 3)], **kw)
    assert len(built["placements"]) == 1 and I.verify_landmass(built)["clean"]      # a whole stamp still places


def test_the_guard_is_what_keeps_the_hole_out(monkeypatch):
    """BREAK IT: with the tiling test answering yes for everything, the notched stamp places and the mint's
    closed-surface gate finds the hole."""
    monkeypatch.setattr(G, "stamp_tiles_box", lambda stamp, **k: True)
    built = I.build_landmass(center=(CX, CZ), base_radius=34.0, seed=3.0, n_patches=1, stamps=[_notched()])
    assert len(built["placements"]) == 1
    rep = I.verify_landmass(built)
    assert not rep["clean"] and rep["open_edges"] >= 3


# ---------------------------------------------------------------- THE LIP T-JUNCTION
def _t_cases():
    """Sketched mints, each with one whole 3x3 stamp to place: a few hundred lip cells for a box to lie against."""
    out = []
    for k, (pts, seed) in enumerate(((TRIANGLE, 7.0), (TRIANGLE, 1.0), (ELL, 3.0), (HOOK, 5.0), (BAR, 2.0),
                                     (CRESCENT, 9.0), (ELL, 11.0), (HOOK, 13.0))):
        for sseed in (0xF92, 0xF93, 0xF94):
            out.append((k, pts, seed, sseed))
    return out


def _t_mint(pts, seed, sseed):
    ring = SK.dress(pts, seed=seed)
    built = I.build_landmass(center=SK.centre(ring), outline=ring, seed=seed, n_patches=3, stamps=[_stamp(3, 3)],
                             stamp_seed=sseed)
    return built, I.verify_landmass(built)


def test_no_stamp_box_meets_a_lip_cut_in_a_t(monkeypatch):
    """With the guard, every case is clean and stamps still place; BREAK IT (the guard off) and a box laid against a
    lip piece's cut vertex leaves its three open edges in at least one of the same cases."""
    placed = 0
    for _k, pts, seed, sseed in _t_cases():
        built, rep = _t_mint(pts, seed, sseed)
        assert rep["clean"], (_k, seed, sseed, rep["open_edges"])
        placed += len(built["placements"])
    assert placed > 0
    monkeypatch.setattr(I, "LIP_T_GUARD", False)
    broken = [(k, seed, sseed) for k, pts, seed, sseed in _t_cases() if not _t_mint(pts, seed, sseed)[1]["clean"]]
    assert broken, "the guard's cases no longer reproduce the T: find new ones (a sketch sweep with stamps on)"

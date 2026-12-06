"""THE ISLAND MINT, FASTER AND THE SAME (the island lane's speedups in ``world/island.py``).

Each fast path is held here to the code it replaced, copied verbatim below from the commit before it (ae42dd7e):
the indexed sea-cut cover (``_TriCover``) against the full walk, the clipping helpers bit for bit, the numpy
footprint-holes probe against its loop (with and without numpy), the sea cut made once per block and handed to the
Accept, and a drawn coast's centre found once. The whole mint, old package against new on the install's own data, is
``studies/overworld-editor/perf/island_identity.py``. Pure unit tests: no install, no extracted templates.
"""
import dataclasses
import math
import random
import sys

import pytest

from ff9mapkit.world import island as I
from ff9mapkit.world import mesh as M
from ff9mapkit.world import sketch as SK
from ff9mapkit.world.extract import CH_POS

from .test_sea4_under_land import _land_square, _mesh
from .test_world_island import _synth_plane as _sea_grid


# ---------------------------------------------------------------- the code before, verbatim (ae42dd7e)
def _old_xz_inside(cover, x, z) -> bool:
    for minx, maxx, minz, maxz, a, b, c in cover:
        if x < minx or x > maxx or z < minz or z > maxz:
            continue
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-12:
            continue
        w0 = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (z - c[1])) / d
        w1 = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (z - c[1])) / d
        if w0 >= -1e-9 and w1 >= -1e-9 and (1.0 - w0 - w1) >= -1e-9:
            return True
    return False


def _old_clip_halfplane(poly, a, b):
    out = []
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        sp = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
        sq = (b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0])
        if sp >= 0:
            out.append(p)
        if (sp >= 0) != (sq >= 0):
            t = sp / (sp - sq)
            out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return out


def _old_poly_area(poly) -> float:
    return 0.5 * sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
                     for i in range(len(poly)))


def _old_ccw(tri):
    return list(tri) if _old_poly_area(tri) >= 0 else [tri[0], tri[2], tri[1]]


def _old_xz_uncovered_area(cover, tri) -> float:
    xs, zs = [p[0] for p in tri], [p[1] for p in tri]
    lox, hix, loz, hiz = min(xs), max(xs), min(zs), max(zs)
    pieces = [_old_ccw(tri)]
    for minx, maxx, minz, maxz, a, b, c in cover:
        if maxx < lox or minx > hix or maxz < loz or minz > hiz:
            continue
        if abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) < 1e-12:
            continue
        ct = _old_ccw((a, b, c))
        nxt = []
        for poly in pieces:
            rest = poly
            for k in range(3):
                e0, e1 = ct[k], ct[(k + 1) % 3]
                outside = _old_clip_halfplane(rest, e1, e0)
                if len(outside) >= 3 and _old_poly_area(outside) > 1e-12:
                    nxt.append(outside)
                rest = _old_clip_halfplane(rest, e0, e1)
                if len(rest) < 3:
                    break
        pieces = nxt
        if not pieces:
            return 0.0
    return sum(_old_poly_area(p) for p in pieces)


def _old_hole_hit(gpos, gtris, px, pz) -> bool:
    for tri in gtris:
        a, b, c = gpos[tri[0]], gpos[tri[1]], gpos[tri[2]]
        d = (b[2]-c[2])*(a[0]-c[0]) + (c[0]-b[0])*(a[2]-c[2])
        if abs(d) < 1e-9:
            continue
        w0 = ((b[2]-c[2])*(px-c[0]) + (c[0]-b[0])*(pz-c[2])) / d
        w1 = ((c[2]-a[2])*(px-c[0]) + (a[0]-c[0])*(pz-c[2])) / d
        if w0 >= -.02 and w1 >= -.02 and 1-w0-w1 >= -.02:
            return True
    return False


# ---------------------------------------------------------------- fixtures
def _soup(rng, n=240):
    """A cover-like soup in a block's local frame and around it: small tris (some on the 8u index lines, some
    sharing corners), long ones over many cells, plan-degenerate ones (a vertical wall's shadow)."""
    tris = []
    for k in range(n):
        if k % 9 == 0:                                   # corners ON the index lines
            x, z = 8.0 * rng.randint(-1, 8), -8.0 * rng.randint(-1, 8)
            tris.append([(x, 3.2, z), (x + 8.0, 3.2, z), (x, 3.2, z - 8.0)])
        elif k % 13 == 0:                                # a long sliver over many cells
            x, z = rng.uniform(-10, 70), rng.uniform(-70, 10)
            tris.append([(x, 3.2, z), (x + rng.uniform(20, 60), 3.2, z - rng.uniform(1, 40)), (x + 0.5, 3.2, z - 1.0)])
        elif k % 17 == 0:                                # plan-degenerate: three corners on one plan line
            x, z = rng.uniform(0, 60), rng.uniform(-60, 0)
            tris.append([(x, 0.0, z), (x + 2.0, 1.0, z + 1.0), (x + 4.0, 3.2, z + 2.0)])
        else:
            x, z = rng.uniform(-6, 70), rng.uniform(-70, 6)
            tris.append([(x, 3.2, z), (x + rng.uniform(-6, 6), 3.2, z + rng.uniform(-6, 6)),
                         (x + rng.uniform(-6, 6), 3.2, z + rng.uniform(-6, 6))])
    return _mesh("Terrain", tris)


def _probe_points(rng, cover):
    pts = [(8.0 * i, -8.0 * j) for i in range(-1, 10) for j in range(-1, 10)]          # cell corners exactly
    pts += [(4.0 * i + 0.0, -8.0 * j) for i in range(-1, 18) for j in range(0, 9, 3)]    # on a cell line
    pts += [(rng.uniform(-10, 74), rng.uniform(-74, 10)) for _ in range(600)]
    for row in cover[:80]:                                # the cover's own corners and edge midpoints
        a, b, c = row[4], row[5], row[6]
        pts += [a, b, c, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)]
    return pts


# ---------------------------------------------------------------- the indexed cover
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_the_indexed_cover_answers_exactly_as_the_full_walk(seed):
    rng = random.Random(seed)
    land = _soup(rng)
    cover = I._xz_tri_cover(land)
    assert isinstance(cover, I._TriCover) and isinstance(cover, list) and cover.grid
    plain = list(cover)
    assert plain == cover and len(plain) == len(land.tris)
    for x, z in _probe_points(rng, cover):
        assert I._xz_inside(cover, x, z) == _old_xz_inside(plain, x, z), (x, z)
        assert I._xz_inside(plain, x, z) == _old_xz_inside(plain, x, z), (x, z)
    queries = [[(8.0 * i, -8.0 * j), (8.0 * i + 4.0, -8.0 * j), (8.0 * i, -8.0 * j - 4.0)]
               for i in range(8) for j in range(8)]       # the plane's own half-tiles: on the lines
    for _ in range(300):
        x, z = rng.uniform(-8, 72), rng.uniform(-72, 8)
        s = rng.choice((0.5, 2.0, 4.0, 12.0, 40.0))
        queries.append([(x, z), (x + rng.uniform(0, s), z + rng.uniform(-s, s)), (x - rng.uniform(0, s), z - s)])
    for tri in queries:
        want = repr(_old_xz_uncovered_area(plain, tri))
        assert repr(I._xz_uncovered_area(cover, tri)) == want, tri
        assert repr(I._xz_uncovered_area(plain, tri)) == want, tri


def test_a_cover_with_a_corner_not_finite_walks_every_row():
    land = _land_square(16.0, 48.0, -48.0, -16.0)
    land.chan_arrays[CH_POS].append([math.nan, 3.2, -30.0])
    land.chan_arrays[CH_POS].append([40.0, 3.2, -30.0])
    land.chan_arrays[CH_POS].append([40.0, 3.2, -20.0])
    land.tris.append([6, 7, 8])
    cover = I._xz_tri_cover(land)
    assert cover.grid is None
    for x, z in [(32.0, -32.0), (8.0, -8.0), (40.0, -25.0), (math.nan, -30.0), (math.inf, 0.0)]:
        assert I._xz_inside(cover, x, z) == _old_xz_inside(list(cover), x, z)
    tri = [(30.0, -30.0), (34.0, -30.0), (30.0, -34.0)]
    assert repr(I._xz_uncovered_area(cover, tri)) == repr(_old_xz_uncovered_area(list(cover), tri))
    clean = I._xz_tri_cover(_land_square(16.0, 48.0, -48.0, -16.0))
    assert clean.at_point(math.nan, 0.0) is None and clean.in_box(0.0, math.inf, 0.0, 1.0) is None
    assert clean.in_box(-1e6, 1e6, -1e6, 1e6) is None    # a box over too many cells walks the rows


def test_a_cover_with_a_corner_far_off_walks_every_row_and_builds_at_once():
    """C36 review: a corrupt Terrain with a vertex tens of thousands of units out (read as ``under`` by the census or a
    river's sea cut) must not file its row under millions of 8u cells -- the old walk answered at once."""
    import time
    land = _land_square(16.0, 48.0, -48.0, -16.0)
    land.chan_arrays[CH_POS].append([-40000.0, 3.2, -30.0])
    land.chan_arrays[CH_POS].append([40.0, 3.2, 30000.0])
    land.chan_arrays[CH_POS].append([40.0, 3.2, -20.0])
    land.tris.append([6, 7, 8])
    t = time.perf_counter()
    cover = I._xz_tri_cover(land)
    assert time.perf_counter() - t < 1.0 and cover.grid is None
    for x, z in [(32.0, -32.0), (8.0, -8.0), (40.0, -25.0), (-100.0, -10.0), (0.0, 100.0)]:
        assert I._xz_inside(cover, x, z) == _old_xz_inside(list(cover), x, z)
    tri = [(30.0, -30.0), (34.0, -30.0), (30.0, -34.0)]
    assert repr(I._xz_uncovered_area(cover, tri)) == repr(_old_xz_uncovered_area(list(cover), tri))


def test_the_clipping_helpers_give_the_old_floats():
    rng = random.Random(7)
    for _ in range(3000):
        n = rng.randint(3, 7)
        cx, cz, r = rng.uniform(-50, 50), rng.uniform(-50, 50), rng.uniform(0.01, 30)
        poly = [(cx + r * math.cos(2 * math.pi * k / n + 0.3), cz + r * math.sin(2 * math.pi * k / n + 0.3))
                for k in range(n)]
        a = (rng.uniform(-60, 60), rng.uniform(-60, 60))
        b = rng.choice([(rng.uniform(-60, 60), rng.uniform(-60, 60)), (a[0], a[1] + 1.0), poly[0]])
        assert repr(I._clip_halfplane(poly, a, b)) == repr(_old_clip_halfplane(poly, a, b))
        assert repr(I._poly_area(poly)) == repr(_old_poly_area(poly))
        assert repr(I._poly_area(tuple(poly))) == repr(_old_poly_area(tuple(poly)))
    assert repr(I._poly_area([])) == repr(_old_poly_area([]))
    assert I._clip_halfplane([], (0.0, 0.0), (1.0, 0.0)) == []


# ---------------------------------------------------------------- the footprint-holes probe
def _hole_points(built, rng):
    top = built["top"]
    xs, zs = [p[0] for p in top], [p[2] for p in top]
    pts = [(min(xs) + (max(xs) - min(xs)) * i / 29, min(zs) + (max(zs) - min(zs)) * j / 29)
           for i in range(30) for j in range(30)]
    gpos = built["world"]["pos"]
    for tri in built["world"]["tris"][:300]:             # on and just past the soup's own edges and corners
        a, b = gpos[tri[0]], gpos[tri[1]]
        for t in (0.0, 0.5, 1.0, 1.01, -0.01):
            pts.append((a[0] + t * (b[0] - a[0]), a[2] + t * (b[2] - a[2])))
    pts += [(rng.uniform(min(xs) - 5, max(xs) + 5), rng.uniform(min(zs) - 5, max(zs) + 5)) for _ in range(400)]
    return pts


def test_the_footprint_probe_answers_as_its_loop_with_and_without_numpy(monkeypatch):
    pytest.importorskip("numpy")
    rng = random.Random(11)
    built = I.build_landmass(center=(224.0, -96.0), base_radius=20.0, seed=5.0)
    gpos = [list(p) for p in built["world"]["pos"]]
    gtris = [list(t) for t in built["world"]["tris"]]
    gpos += [[10.0, 0.0, -10.0], [12.0, 1.0, -10.0], [14.0, 3.0, -10.0], [200.0, 3.2, -100.0], [201.0, 3.2, -100.0],
             [200.0, 3.2, -101.0]]                       # a plan-degenerate tri (the loop skips it) and a whole one
    n = len(gpos)
    gtris += [[n - 6, n - 5, n - 4], [n - 3, n - 2, n - 1]]
    pts = _hole_points(built, rng) + [(11.0, -10.0), (200.2, -100.2)]
    covers = I._footprint_hit_test(gpos, gtris)
    hits = [covers(px, pz) for px, pz in pts]
    assert hits == [_old_hole_hit(gpos, gtris, px, pz) for px, pz in pts]
    assert any(hits) and not all(hits)                   # the probe saw both answers
    monkeypatch.setitem(sys.modules, "numpy", None)      # no numpy: the loop itself
    loop = I._footprint_hit_test(gpos, gtris)
    assert [loop(px, pz) for px, pz in pts] == hits
    assert I._footprint_hit_test(gpos, [])(1.0, 1.0) is False


# ---------------------------------------------------------------- the sea cut once per block
def _count_cuts(monkeypatch):
    calls = []
    real = I._cut_plane

    def counted(plane, bx, by, cut_cells, under=None, label_x=None, rule="area"):
        calls.append((bx, by))
        return real(plane, bx, by, cut_cells, under, label_x=label_x, rule=rule)
    monkeypatch.setattr(I, "_cut_plane", counted)
    return calls, real


def test_verify_cuts_each_block_s_sea_once_and_hands_the_cut_on(monkeypatch):
    built = I.build_landmass(center=(256.0, -96.0), base_radius=26.0, seed=5.0)   # across the x=256 border
    plane = _sea_grid()
    calls, real = _count_cuts(monkeypatch)
    cuts = {}
    rep = I.verify_landmass(built, sea_plane=plane, _sea_cuts=cuts)
    assert sorted(calls) == sorted(built["blocks"]) and len(calls) == len(set(calls))   # once a block
    assert set(cuts) == set(built["blocks"])
    for blk, (cells, under, sea) in cuts.items():
        assert cells == frozenset() and under is built["blocks"][blk]
        assert sea == real(plane, blk[0], blk[1], frozenset(), under)                     # what a fresh cut gives
    calls.clear()
    assert I.verify_landmass(built, sea_plane=plane) == rep                              # the cache changes nothing
    assert len(calls) == len(built["blocks"])


@pytest.mark.parametrize("wbx", [3, 23])
def test_the_accept_takes_the_verify_s_cut_exactly(monkeypatch, wbx):
    built = I.build_landmass(center=(224.0, -96.0), base_radius=20.0, seed=5.0)
    (blk, bm), = built["blocks"].items()
    plane = _sea_grid()
    calls, real = _count_cuts(monkeypatch)
    fresh = I._sea4_override(plane, blk[0], blk[1], frozenset(), bm, wbx)
    assert calls == [blk]
    entry = (frozenset(), bm, real(plane, blk[0], blk[1], frozenset(), bm))
    calls.clear()
    reused = I._sea4_override(plane, blk[0], blk[1], frozenset(), bm, wbx, cut=entry)
    assert calls == [] and reused == fresh and reused.x == wbx and reused.name == f"Block[{wbx}][{blk[1]}] Sea4"
    assert [f.name for f in dataclasses.fields(reused)] == [f.name for f in dataclasses.fields(fresh)]
    reused.chan_arrays[CH_POS][0][0] += 1.0             # its own lists: the verify's cut is not touched
    assert entry[2].chan_arrays[CH_POS][0][0] != reused.chan_arrays[CH_POS][0][0]
    other = _land_square(0.0, 8.0, -8.0, 0.0)
    for cut in ((frozenset({(1, 2)}), bm, entry[2]), (frozenset(), other, entry[2])):   # other cells / land: cut
        calls.clear()
        assert I._sea4_override(plane, blk[0], blk[1], frozenset(), bm, wbx, cut=cut) == fresh
        assert calls == [blk]
    whole = _land_square(-1.0, 65.0, -65.0, 1.0)         # the land took the whole plane: the blanking stub, reused too
    gone = (frozenset(), whole, real(plane, blk[0], blk[1], frozenset(), whole))
    assert gone[2].vcount == 0
    assert I._sea4_override(plane, blk[0], blk[1], frozenset(), whole, wbx, cut=gone) == \
        M.hidden_block_mesh(name=f"Block[{wbx}][{blk[1]}] Sea4", disc=plane.disc, x=wbx, y=blk[1])


def test_an_accept_cuts_no_sea_the_verify_cut(monkeypatch, tmp_path):
    """landmass' write: each block's Sea4 is the verify's cut (one cut a block in all), and what it writes is the
    fresh cut's bytes."""
    monkeypatch.setattr(I, "_real_block_parts", lambda blk, **k: {})
    monkeypatch.setattr(M, "mod_overwrite_gate", lambda *a, **k: None)
    monkeypatch.setattr(I, "_sea_plane", lambda disc, game: _sea_grid())
    seas = []
    monkeypatch.setattr(M, "deploy_override", lambda bm, **k: seas.append(bm) if k.get("part") == "Sea4" else None)
    monkeypatch.setattr(M, "deploy_donor_sidecar", lambda *a, **k: None)
    calls, real = _count_cuts(monkeypatch)
    s = I.landmass(str(tmp_path / "mod"), center=(256.0, -96.0), base_radius=26.0, seed=5.0, flat=True,
                   game=tmp_path, coastnav=False, skip_mirror=True)
    blocks = sorted(tuple(b["block"]) for b in s["blocks"])
    assert sorted(calls) == blocks and len(seas) == len(blocks)
    built = I.build_landmass(center=(256.0, -96.0), base_radius=26.0, seed=5.0)
    for sea in seas:
        bm = built["blocks"][(sea.x, sea.y)]
        want = real(_sea_grid(), sea.x, sea.y, frozenset(), bm, label_x=sea.x)
        assert M.ff9mesh_bytes(sea) == M.ff9mesh_bytes(want)


# ---------------------------------------------------------------- a drawn coast's centre, found once
TRIANGLE = [(642.0, -628.0), (706.0, -622.0), (672.0, -572.0)]


@pytest.mark.parametrize("dx, searches", [(0.0, 1), (1536.0, 2), (-1536.0, 2)])
def test_a_drawn_coast_s_centre_is_found_once_unless_it_folds(monkeypatch, tmp_path, dx, searches):
    monkeypatch.setattr(I, "_real_block_parts", lambda blk, **k: {})
    monkeypatch.setattr(M, "mod_overwrite_gate", lambda *a, **k: None)
    monkeypatch.setattr(I, "_sea_plane", lambda disc, game: None)
    seen, real = [], SK.centre
    monkeypatch.setattr(SK, "centre", lambda ring: seen.append(len(ring)) or real(ring))
    s = I.landmass("modx", sketch=SK.moved(TRIANGLE, dx, 0.0), seed=7.0, flat=True, game=tmp_path, dry_run=True)
    assert len(seen) == searches
    assert tuple(s["center"]) == real(SK.dress(TRIANGLE, seed=7.0))

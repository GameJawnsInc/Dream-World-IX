"""The mint, fast (editor rung C35). Its grass triangulation: ``island._delaunay`` finds each point's bad triangles from
a grid of circumcircle boxes instead of scanning every triangle with ``incirc``, and must return EXACTLY what the old
scan returned -- the same triangles in the same order (the mint walks them in order, and every island's bytes, every
prefab fingerprint and every identity baseline rest on it). The old scan is kept here, verbatim, as the reference."""
from __future__ import annotations

import math
import random
import time

import pytest

from ff9mapkit.world import island as I
from ff9mapkit.world import sketch as SK


def _delaunay_by_the_old_scan(pts):
    """``island._delaunay`` as it was (Bowyer-Watson, every triangle tested for every point), verbatim."""
    minx = min(p[0] for p in pts)
    maxx = max(p[0] for p in pts)
    minz = min(p[1] for p in pts)
    maxz = max(p[1] for p in pts)
    d = max(maxx - minx, maxz - minz) * 10 + 10
    mx = (minx + maxx) / 2
    mz = (minz + maxz) / 2
    P_ = list(pts) + [(mx - 2 * d, mz - d), (mx, mz + 2 * d), (mx + 2 * d, mz - d)]
    n = len(pts)
    tris = {(n, n + 1, n + 2)}

    def incirc(a, b, c, p):
        ax, az = P_[a]
        bx, bz = P_[b]
        cx, cz = P_[c]
        px, pz = P_[p]
        ax -= px; az -= pz; bx -= px; bz -= pz; cx -= px; cz -= pz  # noqa: E702
        det = ((ax*ax+az*az)*(bx*cz-cx*bz) - (bx*bx+bz*bz)*(ax*cz-cx*az) + (cx*cx+cz*cz)*(ax*bz-bx*az))
        o = (bx - ax) * (cz - az) - (bz - az) * (cx - ax)
        return det > 0 if o > 0 else det < 0

    for i in range(n):
        bad = [t for t in tris if incirc(t[0], t[1], t[2], i)]
        ec = {}
        for t in bad:
            for e in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
                k = (min(e), max(e))
                ec[k] = ec.get(k, 0) + 1
        tris -= set(bad)
        for (a, b), c in ec.items():
            if c == 1:
                tris.add((a, b, i))
    return [t for t in tris if all(v < n for v in t)]


def _recorded_inputs(monkeypatch, build):
    """Every point list the mint hands ``_delaunay`` while ``build()`` runs (the real inputs: a crest ring, then the
    4u lattice inside it -- the degenerate, co-circular case)."""
    seen, real = [], I._delaunay
    monkeypatch.setattr(I, "_delaunay", lambda pts, *a: seen.append(list(pts)) or real(pts, *a))
    build()
    monkeypatch.setattr(I, "_delaunay", real)
    return seen


def test_random_points_triangulate_as_the_old_scan_did():
    rng = random.Random(11)
    for n in (3, 4, 12, 60, 300):
        pts = [(rng.uniform(-50, 50), rng.uniform(-40, 40)) for _ in range(n)]
        assert I._delaunay(pts) == _delaunay_by_the_old_scan(pts), n


def test_a_lattice_and_its_ring_triangulate_as_the_old_scan_did():
    """The co-circular case the mint builds: a 4u lattice (every square's corners on one circle) inside a ring."""
    pts = [(48.0 * math.cos(a), 40.0 * math.sin(a)) for a in (2 * math.pi * k / 90 for k in range(90))]
    pts += [(x, z) for x in range(-44, 45, 4) for z in range(-36, 37, 4) if (x / 48.0) ** 2 + (z / 40.0) ** 2 < 0.85]
    assert I._delaunay(pts) == _delaunay_by_the_old_scan(pts)


@pytest.mark.parametrize("kind", ["blob", "drawn"])
def test_the_mint_s_own_inputs_triangulate_as_the_old_scan_did(monkeypatch, kind):
    if kind == "blob":
        build = lambda: I.build_landmass(center=(672.0, -608.0), base_radius=40.0, seed=7.0, n_patches=0)  # noqa: E731
    else:
        crescent = [(672.0 + x, -608.0 + z) for x, z in
                    [(0, -60), (36, -36), (48, 0), (36, 36), (0, 60), (14, 30), (22, 0), (14, -30)]]
        ring = SK.dress(crescent, seed=3.0)
        build = lambda: I.build_landmass(center=SK.centre(ring), outline=ring, seed=3.0, n_patches=0)  # noqa: E731
    inputs = _recorded_inputs(monkeypatch, build)
    assert inputs
    for pts in inputs:
        assert I._delaunay(pts) == _delaunay_by_the_old_scan(pts)


def test_without_numpy_the_big_triangles_are_tested_in_the_loop_and_agree(monkeypatch):
    """numpy is optional for the kit: the always-tested triangles fall back to ``incirc`` one by one."""
    import sys
    pts = [(40.0 * math.cos(a), 30.0 * math.sin(a)) for a in (2 * math.pi * k / 60 for k in range(60))]
    pts += [(float(x), float(z)) for x in range(-36, 37, 4) for z in range(-24, 25, 4)
            if (x / 40.0) ** 2 + (z / 30.0) ** 2 < 0.85]
    with_np = I._delaunay(pts)
    monkeypatch.setitem(sys.modules, "numpy", None)
    assert I._delaunay(pts) == with_np == _delaunay_by_the_old_scan(pts)


def test_unordered_it_is_the_same_triangles_sorted():
    """``keep_order=False`` (a drawn coast past the pre-C35 cap) skips the scan that kept the order: the same
    triangles, sorted -- the set never depended on the order, only the list did."""
    rng = random.Random(5)
    pts = [(rng.uniform(-80, 80), rng.uniform(-60, 60)) for _ in range(400)]
    pts += [(float(x), float(z)) for x in range(-40, 41, 4) for z in range(-28, 29, 4)]
    assert I._delaunay(pts, keep_order=False) == sorted(_delaunay_by_the_old_scan(pts))


class _Built(Exception):
    pass


@pytest.mark.parametrize("span, kept", [(380.0, True), (560.0, False)])
def test_only_a_drawn_coast_past_the_old_cap_mints_in_the_fast_order(monkeypatch, span, kept):
    """Every coast the kit could mint before C35 (a drawn one up to its 400u cap, any rolled one) keeps its bytes;
    only a drawn coast past that cap -- new land -- takes the sorted grass order."""
    assert SK.MAX_SPAN > SK.ORDER_SPAN

    def stop(**kw):
        raise _Built(kw)
    monkeypatch.setattr(I, "build_landmass", stop)
    r = span / 2.0
    corners = [(768.0 + r * math.cos(a), -640.0 + 0.6 * r * math.sin(a))
               for a in (2 * math.pi * k / 16 for k in range(16))]
    with pytest.raises(_Built) as got:
        I.landmass("unused", sketch=corners, seed=3.0)
    assert got.value.args[0]["keep_order"] is (SK.span(SK.dress(corners, seed=3.0)) <= SK.ORDER_SPAN) is kept
    with pytest.raises(_Built) as rolled:
        I.landmass("unused", center=(768.0, -640.0), base_radius=40.0, seed=3.0)
    assert rolled.value.args[0]["keep_order"] is True


def test_a_large_island_s_grass_triangulates_in_seconds_not_minutes():
    """The 600u drawn C's grass spent 278 s here. This 400u x 320u lattice (6,057 points) took the old scan 33 s."""
    pts = [(200.0 * math.cos(a), 160.0 * math.sin(a)) for a in (2 * math.pi * k / 400 for k in range(400))]
    pts += [(x, z) for x in range(-196, 197, 4) for z in range(-156, 157, 4)
            if (x / 200.0) ** 2 + (z / 160.0) ** 2 < 0.9]
    t0 = time.perf_counter()
    tris = I._delaunay(pts)
    took = time.perf_counter() - t0
    assert len(tris) > 2 * len(pts) - 500 and took < 10.0, took


def test_the_indexed_land_test_is_the_point_in_polygon_test():
    """``_pip_index`` (grass_fill's land test, C35) against ``_pip`` itself: a drawn C's crest and a jagged star, at
    lattice points (on the coast's own vertex rows too), random points and the ring's vertices."""
    rng = random.Random(9)
    crescent = [(672.0 + x, -608.0 + z) for x, z in
                [(0, -60), (36, -36), (48, 0), (36, 36), (0, 60), (14, 30), (22, 0), (14, -30)]]
    star = [(r * math.cos(a), r * math.sin(a)) for a, r in
            ((2 * math.pi * k / 40, 30.0 if k % 2 else 12.0 + rng.random()) for k in range(40))]
    for poly in (SK.dress(crescent, seed=3.0), star, [(0.0, 0.0), (8.0, 0.0), (8.0, 8.0), (0.0, 8.0)]):
        inside = I._pip_index(poly)
        xs, zs = [p[0] for p in poly], [p[1] for p in poly]
        qs = [(float(x), float(z)) for x in range(int(min(xs)) - 4, int(max(xs)) + 5, 2)
              for z in range(int(min(zs)) - 4, int(max(zs)) + 5, 2)]
        qs += [(rng.uniform(min(xs), max(xs)), rng.uniform(min(zs), max(zs))) for _ in range(500)]
        qs += [tuple(p) for p in poly] + [(p[0] - 0.5, p[1]) for p in poly]
        assert [inside(x, z) for x, z in qs] == [I._pip(x, z, poly) for x, z in qs]

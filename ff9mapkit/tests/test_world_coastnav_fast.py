"""The coast-nav stamp's fast paths, each pinned to the plain scan it replaced (bit-for-bit, ties included).

The stamp was 61-65% of every island Accept: an O(n^2) locale scan per cell, a ground query that re-derived each
triangle's point-independent filters per point and asked the same lattice points again for every neighbouring cell,
and per-water-triangle any() scans over every ground sample of the cell. Each replacement asks only what can answer
and applies the ORIGINAL expression; these tests hold each one to the scan on adversarial data (the x seam, exact ties,
reaches past the buckets). The real-data identity -- old vs new over the live folder and minted scratch worlds -- is
``studies/overworld-editor/perf/coastnav_identity.py``.
"""
from __future__ import annotations

import math
import random
import struct

import pytest

from ff9mapkit.world import coastnav as CN
from ff9mapkit.world.frames import wrap_world_xz


# ---------------------------------------------------------------- the plain scans (the code these replaced)
def _scan_split(raw):
    lows, highs = [], []
    for gx, gz, gy in raw:
        near_hi = any(abs(CN._tdx(gx, px)) <= CN.LOCALE_R and abs(gz - pz) <= CN.LOCALE_R
                      and math.hypot(CN._tdx(gx, px), gz - pz) <= CN.LOCALE_R and py >= CN.LOCALE_HIGH_Y
                      for px, pz, py in raw)
        (highs if near_hi else lows).append((gx, gz))
    return lows, highs


def _scan_near(cxm, cz, pts, reach):
    return any(math.hypot(CN._tdx(cxm, gx), cz - gz) <= reach for gx, gz in pts)


def _scan_hug(cxm, cz, ta, tb, tc, highs, reach, belt):
    return any(math.hypot(CN._tdx(cxm, gx), cz - gz) <= reach
               and CN._tri_dist2d(cxm + CN._tdx(gx, cxm), gz, ta, tb, tc) <= belt for gx, gz in highs)


def _lattice_raw(rng, x0, z0, n=40, step=2.0):
    """A cell-like lattice of ground samples (x folded), heights spread across both thresholds."""
    raw = []
    for i in range(n):
        for j in range(n):
            if rng.random() < 0.55:
                x = (x0 + i * step) % CN.WORLD_W
                raw.append((x, z0 - j * step, rng.choice((0.0, 1.0, 1.4, 1.5, 1.9, 2.0, 2.5, 3.2, -0.3))))
    return raw


@pytest.mark.parametrize("x0", [500.0, 1500.0, 1520.0])        # 1500/1520: the lattice straddles the x seam
def test_split_by_locale_matches_the_scan(x0):
    rng = random.Random(int(x0))
    raw = _lattice_raw(rng, x0, -300.0)
    assert CN._split_by_locale(raw) == _scan_split(raw)


def test_split_by_locale_off_lattice_points():
    rng = random.Random(7)
    raw = [(rng.uniform(0, 12) % CN.WORLD_W if k % 2 else rng.uniform(1530, 1536) % CN.WORLD_W,
            rng.uniform(-20, -8), rng.uniform(0.0, 3.0)) for k in range(400)]
    assert CN._split_by_locale(raw) == _scan_split(raw)


def _ground(rng, x0, z0):
    lows, highs = CN._split_by_locale(_lattice_raw(rng, x0, z0))
    return lows, highs


@pytest.mark.parametrize("x0", [600.0, 1510.0])
def test_ground_locale_is_locale_of(x0):
    rng = random.Random(11 + int(x0))
    lows, highs = _ground(rng, x0, -500.0)
    G = CN._Ground(lows, highs)
    probes = [(x0 + rng.uniform(-12, 92), -500.0 - rng.uniform(-12, 92)) for _ in range(1500)]
    probes += [(gx + dx, gz + dz) for gx, gz in (lows[:30] + highs[:30])
               for dx, dz in ((1.0, 0.0), (0.0, -1.0), (3.0, 4.0), (7.0, 0.0), (-6.999, 0.0))]
    probes += [(px - CN.WORLD_W, pz) for px, pz in probes[:200]]          # unfolded probes fold the same
    for px, pz in probes:
        assert G.locale(px, pz) is CN._locale_of(px, pz, lows, highs), (px, pz)


def test_ground_locale_keeps_the_first_strict_minimum():
    """A probe equidistant from a high and a low: the scan meets the high first (highs before lows) and keeps it."""
    highs, lows = [(100.0, -100.0)], [(104.0, -100.0)]
    G = CN._Ground(lows, highs)
    assert CN._locale_of(102.0, -100.0, lows, highs) is True
    assert G.locale(102.0, -100.0) is True
    # and within one list, the earlier of two equidistant points (different classes would differ)
    G2 = CN._Ground([(96.0, -100.0)], [(100.0, -96.0), (100.0, -104.0)])
    assert G2.locale(100.0, -100.0) is CN._locale_of(100.0, -100.0, [(96.0, -100.0)],
                                                     [(100.0, -96.0), (100.0, -104.0)])


@pytest.mark.parametrize("x0", [700.0, 1500.0])
def test_ground_near_and_hug_match_the_scans(x0):
    rng = random.Random(23 + int(x0))
    lows, highs = _ground(rng, x0, -800.0)
    G = CN._Ground(lows, highs)
    for _ in range(600):
        cx = (x0 + rng.uniform(-30, 110)) % CN.WORLD_W
        cz = -800.0 - rng.uniform(-30, 110)
        r = rng.choice((1.0, 3.0, 9.0, 40.0))
        ta, tb, tc = [(cx + rng.uniform(-r, r), cz + rng.uniform(-r, r)) for _ in range(3)]
        reach = CN.BELT_R + max(math.hypot(cx - p[0], cz - p[1]) for p in (ta, tb, tc))
        for f in (CN.FRINGE_R, 30.0, 0.5, 900.0):                        # 900: rings past the torus -> full scan
            assert G.near(cx, cz, False, f) == _scan_near(cx, cz, lows, f)
            assert G.near(cx, cz, True, f) == _scan_near(cx, cz, highs, f)
        for rr in (reach, reach * 9.0, 800.0):
            assert G.hug(cx, cz, ta, tb, tc, rr, CN.BELT_R) == _scan_hug(cx, cz, ta, tb, tc, highs, rr, CN.BELT_R)


def test_buckets_cover_every_point_within_reach():
    rng = random.Random(5)
    pts = [(rng.uniform(0, CN.WORLD_W), rng.uniform(-1280, 0)) for _ in range(3000)]
    for size in (4.0, 8.0, 32.0):
        b = CN._Buckets(pts, size)
        for _ in range(300):
            qx, qz = rng.uniform(0, CN.WORLD_W), rng.uniform(-1280, 0)
            r = rng.uniform(0, 60)
            got = set(b.near(qx, qz, r))
            lazy = list(b.iter_near(qx, qz, r))
            assert len(lazy) == len(set(lazy)) and set(lazy) == got, "the lazy rings: same points, each once"
            for p in pts:
                if abs(CN._tdx(qx, p[0])) <= r and abs(qz - p[1]) <= r:
                    assert p in got, (size, qx, qz, r, p)


# ---------------------------------------------------------------- the ground query
def _mesh_bytes(verts, tris, idalls):
    """A minimal F9WM mesh: positions + tangents (flags=4); tangent.x of each vertex = its tri's IDALL."""
    tan = [0.0] * len(verts)
    for (a, b, c), idall in zip(tris, idalls):
        for k in (a, b, c):
            tan[k] = float(idall)
    idx = [k for t in tris for k in t]
    out = bytearray(b"F9WM" + struct.pack("<iiii", 1, len(verts), len(idx), 4))
    for v in verts:
        out += struct.pack("<3f", *v)
    for t in tan:
        out += struct.pack("<4f", t, 0.0, 0.0, 0.0)
    out += struct.pack(f"<{len(idx)}i", *idx)
    return bytes(out)


def _soup(rng, n, y0):
    """Independent random triangles over one block (local coords), some flipped, some skip-IDALL, some slivers."""
    verts, tris, ids = [], [], []
    for _ in range(n):
        cx, cz = rng.uniform(0, 64), rng.uniform(-64, 0)
        pts = [(cx + rng.uniform(-14, 14), y0 + rng.uniform(-3, 3), cz + rng.uniform(-14, 14)) for _ in range(3)]
        if rng.random() < 0.1:                                             # plan-degenerate
            pts[2] = (pts[0][0], pts[2][1], pts[0][2])
        base = len(verts)
        verts += pts
        tris.append((base, base + 1, base + 2))
        ids.append(rng.choice((57 << 2, 33 << 2, 4078, 2040, 4088, 53 << 2, (13 << 2) | (4 << 8))))
    return verts, tris, ids


def _synthetic_world(tmp_path, monkeypatch, rng):
    from ff9mapkit import config
    monkeypatch.setattr(config, "find_game_path", lambda game=None: tmp_path)
    for (bx, by) in ((0, 3), (23, 3), (5, 3)):
        for part, y0 in (("Terrain", 2.0), ("Sea4", 0.0), ("Object", 4.0)):
            p = CN._part_path(tmp_path / "MOD" / "FF9_Data" / "WorldMap", 9, bx, by, part)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(_mesh_bytes(*_soup(rng, 60, y0)))


def test_query_top_fast_matches_the_scan(tmp_path, monkeypatch):
    rng = random.Random(3)
    _synthetic_world(tmp_path, monkeypatch, rng)
    fast, plain = CN._Loader("MOD", 9), CN._Loader("MOD", 9)
    pts = []
    for bx in (0, 23, 5):
        for _ in range(2500):
            pts.append((bx * 64.0 + rng.uniform(-2, 66), -3 * 64.0 - rng.uniform(-2, 66)))
    pts += [(x + CN.WORLD_W, z) for x, z in pts[:300]] + [(x - CN.WORLD_W, z - 1280.0) for x, z in pts[:300]]
    hits = 0
    for x, z in pts + pts[:500]:                                           # the tail re-asks: memo answers
        want = CN._query_top_scan(plain, *wrap_world_xz(x, z), None)
        got = CN._query_top(fast, x, z)
        assert got == want and (got is None or all(type(a) is type(b) for a, b in zip(got, want))), (x, z)
        if got is not None:
            assert math.copysign(1.0, got[2]) == math.copysign(1.0, want[2])
            hits += 1
    assert hits > 1000 and fast._memo


def test_query_top_parts_filter_and_a_patched_loader_take_the_scan(tmp_path, monkeypatch):
    rng = random.Random(9)
    _synthetic_world(tmp_path, monkeypatch, rng)
    ld = CN._Loader("MOD", 9)
    for _ in range(300):
        x, z = rng.uniform(0, 64), -192.0 - rng.uniform(0, 64)
        assert CN._query_top(ld, x, z, parts=("Sea4",)) == CN._query_top_scan(ld, *wrap_world_xz(x, z), ("Sea4",))
    assert not ld._memo, "a parts filter never memoizes"
    calls = []
    real = CN._Loader.parts
    monkeypatch.setattr(CN._Loader, "parts", lambda self, bx, by: calls.append((bx, by)) or real(self, bx, by))
    ld2 = CN._Loader("MOD", 9)
    CN._query_top(ld2, 10.0, -200.0)
    CN._query_top(ld2, 10.0, -200.0)
    assert len(calls) == 2 and not ld2._memo, "a patched reader is asked every time, as before"


# ---------------------------------------------------------------- the lazy ground scan
def test_ground_scan_runs_only_for_a_cell_with_water_to_class(tmp_path, monkeypatch):
    """The hidden Sea1 stub (1 tri, topo 0) is a non-empty sea part, but no water: its cell needs no ground."""
    from ff9mapkit import config
    monkeypatch.setattr(config, "find_game_path", lambda game=None: tmp_path)
    root = tmp_path / "MOD" / "FF9_Data" / "WorldMap"
    stub = _mesh_bytes([(0.0, -9.0, 0.0), (1.0, -9.0, 0.0), (0.0, -9.0, -1.0)], [(0, 1, 2)], [1])
    for cell in ((4, 4), (5, 4)):
        p = CN._part_path(root, 9, *cell, "Sea1")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(stub)
    sea = _mesh_bytes([(0.0, 0.0, 0.0), (64.0, 0.0, 0.0), (0.0, 0.0, -64.0), (64.0, 0.0, -64.0)],
                      [(0, 2, 1), (1, 2, 3)], [57 << 2, 57 << 2])
    CN._part_path(root, 9, 5, 4, "Sea4").write_bytes(sea)
    land = _mesh_bytes([(0.0, 3.0, 0.0), (64.0, 3.0, 0.0), (0.0, 3.0, -64.0)], [(0, 1, 2)], [13 << 2])   # up-facing
    CN._part_path(root, 9, 4, 4, "Terrain").write_bytes(land)
    scanned = []
    real = CN._cell_grounds
    monkeypatch.setattr(CN, "_cell_grounds", lambda ld, bx, by: scanned.append((bx, by)) or real(ld, bx, by))
    out = CN.stamp("MOD", disc=9, deploy=False)
    assert scanned == [(5, 4)]
    assert out["totals"], "the water beside the land was classed"

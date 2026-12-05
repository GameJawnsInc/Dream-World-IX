"""THE COAST NAVIGATION STAMP -- vehicle legality classes on a synthetic coast.

Productized from ``studies/overworld-topography/southern-ring/stamp_coast_nav.py`` (Southern Ring
R5d ``9520b0a3`` THE SAIL-THROUGH SEAL + R5e ``3aef6cab`` THE STANDOFF BELT, owner-confirmed in
game ``105c39a8``). It lived as a one-off study script for five days and was re-derived from
scratch in the meantime, which is why it is a kit module now.

THE PROBLEM. A synthetic landmass ships a full-cell ocean plane under its land. The engine's
movement gate ``w_movementRoundCheck`` (``ff9.cs:5682``) raycasts the next position via
``w_cellHit`` **using the actor's triangle cache**, then bit-tests the hit triangle's topograph
against the vehicle's mask. Sailing, that cache is full of water triangles, so at an under-land
position the probe hits the ocean underneath the terrain (topo 57, in the Narciss mask) and the
move is LEGAL -- the hull crosses the cliff. Stock never has water under land.

THE FIX is navigation-only: re-derive every water triangle's topograph class in every deployed sea
override. **Topograph bits only** (IDALL mask ``0xFC`` in ``tangent.x``) -- geometry, UV, material,
event, area and flags are byte-preserved, so nothing about the look changes.

    class            topo   rule
    KEEL-BLOCK        56    any of centroid+3 corners under HIGH-LOCALE ground   (the seal)
    STANDOFF BELT     55    open water within BELT_R of a HIGH-locale front      (the padding)
    CLIFF-FRONT       54    open water fronting HIGH ground, beyond the belt     (policy)
    BEACH-FRONT       53    other water within FRINGE_R of ground                (landable)
    open sea          57    unchanged

The Narciss-class legality mask is exactly ``{53, 54, 57}`` (``limit0`` 0x02600000). 55 and 56 are
water-class but outside it, so the hull is refused while every triangle still exists and renders.
**53 is additionally the class the get-off gate demands** -- a coast with no 53 can be sailed to and
not landed on.

RELATION TO THE SEA4 CUT (``island._cut_plane``'s ``under``). For the SEAL the two are SUBSTITUTES,
not complements: two exits from the same gate. The cut exits via "no hit at all, mask never
consulted"; the stamp exits via "hit succeeded, topo not in mask". The cut is stronger where it
applies -- a miss short-circuits before any mask test, so it walls off EVERY vehicle, whereas topo
55 is legal for the Light Blue and Red Chocobos. The cut has no belt and no landability, which is
what this module adds. Running both is intended: the keel rule is an OR over centroid+3 corners
while the cut's test is an AND over 3 corners, so the stamp also closes the straddling-triangle
leak the conservative cut leaves behind.

⚠ THE ORIGIN CONVENTION (the instrument bug that cost the Southern Ring three rounds):
``block_world_origin`` returns the cell's WEST,NORTH corner and a cell spans z **downward**, from
``oz`` to ``oz - 64``. Scanning ``oz .. oz + 64`` reads the NEIGHBOUR ROW, and a seal measured that
way passed its own probe with zero leaks and still failed the owner's playtest.
"""
from __future__ import annotations

import math
import re
import shutil
import struct
import time
from pathlib import Path

from .. import config

BLOCK = 64.0
WORLD_W = 1536.0
WATER = {53, 54, 55, 56, 57}
SEA_PARTS = ("Sea1", "Sea2", "Sea3", "Sea4", "Sea5")
# the loader scans placement.REGISTRATION_ORDER (audit rec 11) -- the local PARTS_ORDER copy it
# replaced had drifted (Sea5 before Sea4, no Beach2/Stream/River/RiverJoint/Falls at all).

KEEL, BEACH, BELT, CLIFF = 56, 53, 55, 54

HIGH_Y = 1.5            #: a single ground sample at/above this is high...
LOCALE_R = 3.0          #: ...but a sample's CLASS is its LOCALE: low only if no ground within
LOCALE_HIGH_Y = 2.0     #: LOCALE_R rises to LOCALE_HIGH_Y. A cliff-BASE vertex sits at the
                        #: waterline (y < 1.5) and is emphatically not a beach.
STEP_G = 2.0            #: the ground scan's step -- must be finer than LOCALE_R or a sample has
                        #: no neighbours to be classified against.
FRINGE_R = 16.0         #: how far from ground the near-shore classes reach
BELT_R = 3.5            #: THE STANDOFF BELT width. In-game proven at 3.5. The study derives a
                        #: 4.375u ceiling from the get-off sweep (Narciss radius 560, ff9.S=/256);
                        #: that derivation is disputed (the sweep is a conjunction over eight radii
                        #: probed on-foot), but the VALUE is playtest-confirmed either way.

#: Shared-vertex resolution. A triangle's class is read from its FIRST vertex's tangent.x, so a
#: vertex shared across a class boundary decides whole triangles. KEEL first -- beach-claimed verts
#: once left 23 first-vert holes in the seal. BEACH above CLIFF and BELT: the get-off gate reads the
#: tile under the hull, so erring landable at a seam preserves a landing, and losing the last
#: half-triangle of standoff costs nothing.
PRIORITY = {KEEL: 0, BEACH: 1, CLIFF: 2, BELT: 3}

#: Landability policies. ``land-anywhere`` is the Southern Ring's owner-confirmed property (every
#: near-shore triangle is landable 53). ``cliffs-refuse`` restores the stock grammar the R5d survey
#: measured -- "topo 53 fronts BEACHES ONLY; cliff-front water is 54/55/56/57" -- so a cliff-ringed
#: island can be sailed to but not disembarked on, and needs a genuine low shore to be a
#: destination.
POLICIES = ("land-anywhere", "cliffs-refuse")


def _worldmap_root(mod_folder: str, game=None) -> Path:
    return config.find_game_path(game) / mod_folder / "FF9_Data" / "WorldMap"


def _part_path(root: Path, disc: int, bx: int, by: int, part: str) -> Path:
    return root / f"Disc{disc}" / "0_1" / f"r{by}" / f"Block[{bx}][{by}] {part}.ff9mesh"


def deployed_sea_cells(mod_folder: str, disc: int, game=None):
    """Every cell with at least one deployed Sea1..Sea5 override in this disc's namespace."""
    root = _worldmap_root(mod_folder, game) / f"Disc{disc}" / "0_1"
    cells = set()
    if not root.is_dir():
        return []
    for p in root.rglob("*.ff9mesh"):
        m = re.match(r"Block\[(\d+)\]\[(\d+)\] (Sea[1-5])\.ff9mesh$", p.name)
        if m:
            cells.add((int(m.group(1)), int(m.group(2))))
    return sorted(cells)


# the spatial index was promoted to placement.build_index (2026-08-04, audit rec 2) so a
# calibration fix lands ONCE; these aliases keep every call site and the measured semantics
# (the un-indexed pass was the ~hour-per-pass cost measured on 2026-07-30).
from .placement import INDEX_GRID as _GRID               # noqa: E402
from .placement import build_index as _build_grid        # noqa: E402
from .placement import REGISTRATION_ORDER                # noqa: E402  (audit rec 11: one order)
# the hot paths' modules, bound once (a per-call `from . import` cost ~1 us on every ground query); every use is an
# attribute read at call time, as the per-call imports were
from . import extract as _W                               # noqa: E402
from . import frames as _FR                               # noqa: E402
from . import placement as _P                             # noqa: E402


class _Loader:
    """Stacked block-part reader, cached. Reads this disc's deployed override, falling back to the
    stock tree when the disc is a real one (a synthetic namespace has no stock tree, so only what we
    deployed exists -- which is correct).

    THE READ IS FROZEN AT FIRST TOUCH: a cell's parts are read once and never re-read, so every ground
    query through one loader is a pure function of the point -- which is what lets :func:`_query_top`
    remember its answers (``_memo``) and prepare each triangle's point-independent arithmetic once
    (``_rows``). Both live and die with the loader."""

    def __init__(self, mod_folder, disc, game=None):
        self.mod_folder, self.disc, self.game, self._c = mod_folder, disc, game, {}
        self._memo = {}          # wrapped (wx, wz) -> _query_top's answer over the full stack
        self._rows = {}          # (bx, by) -> [(part, bm, grid, per-tri prepared rows)]

    def parts(self, bx, by):
        key = (bx, by)
        if key not in self._c:
            out = []
            if self.disc in (1, 4):
                from .entrance import read_block_stacked
                for part in REGISTRATION_ORDER:
                    try:
                        bm = read_block_stacked(self.mod_folder, bx, by, disc=self.disc,
                                                part=part.lower(), game=self.game, missing_ok=True)
                    except (ValueError, FileNotFoundError):
                        bm = None
                    if bm is not None and bm.tris:
                        out.append((part, bm, _build_grid(bm)))
            else:
                # a SYNTHETIC namespace: only deployed overrides exist -- read them directly and
                # never consult the stock fallback. The stacked read's fallback rescans every
                # p0data bundle per missing part on a disc no bundle serves (928 UnityPy loads for
                # ONE cell, 97% of a stamp's profiled runtime).
                from . import mesh as M
                root = _worldmap_root(self.mod_folder, self.game)
                for part in REGISTRATION_ORDER:
                    p = _part_path(root, self.disc, bx, by, part)
                    if p.is_file():
                        bm = M.blockmesh_from_ff9mesh(p, disc=self.disc, x=bx, y=by,
                                                      part=part.lower())
                        if bm.tris:
                            out.append((part, bm, _build_grid(bm)))
            self._c[key] = out
        return self._c[key]

    def _prepared(self, bx, by):
        """``parts(bx, by)`` with a lazily-filled row per triangle (``_TODO`` until first asked)."""
        key = (bx, by)
        got = self._rows.get(key)
        if got is None:
            got = self._rows[key] = [(nm, bm, grid, [_TODO] * len(bm.tris))
                                     for nm, bm, grid in self.parts(bx, by)]
        return got


_LOADER_PARTS = _Loader.parts       # the fast path runs only while this is the reader (a patched one is honoured)
_TODO = object()                    # a triangle row not prepared yet
_MISS = object()


def _prep_row(bm, t, ox, oz):
    """Triangle ``t``'s point-independent half of :func:`_query_top`'s test, or None when a point-independent filter
    drops it (the IDALL skip set, a plan-degenerate triangle, not up-facing). The SAME expressions on the same
    operands as the per-point code, so the same floats; only the barycentric point test is left per point."""
    tri = bm.tris[t]
    idall = int(round(bm.tangents[tri[0]][0]))
    if idall in _P.IDALL_SKIP:
        return None
    V = bm.verts
    a, b, c = [(V[k][0] + ox, V[k][1], V[k][2] + oz) for k in tri]
    d = (b[0] - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (b[2] - a[2])
    if abs(d) < 1e-12:
        return None
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    ny = uz * vx - ux * vz
    if ny <= 0.0:
        return None
    L2 = (uy * vz - uz * vy) ** 2 + ny * ny + (ux * vy - uy * vx) ** 2
    if ny * ny <= 0.01 * L2:
        return None
    #       a.x   a.z   d  c.z-a.z c.x-a.x b.x-a.x b.z-a.z a.y   b.y-a.y c.y-a.y topograph
    return (a[0], a[2], d, vz, vx, ux, uz, a[1], uy, vy, _W.decode_id(idall)["topograph"])


def _query_top_fast(loader, wx, wz):
    """:func:`_query_top` over a real :class:`_Loader`'s full stack, ``(wx, wz)`` already wrapped: the same triangles
    tried in the same order, each one's point-independent filters prepared once (:func:`_prep_row`)."""
    bx, by = math.floor(wx / BLOCK), math.floor(-wz / BLOCK)
    ox, oz = _W.block_world_origin(bx, by)
    key = (math.floor((wx - ox) / _GRID), math.floor((wz - oz) / _GRID))
    for nm, bm, grid, rows in loader._prepared(bx, by):
        cands = grid.get(key)
        if not cands:
            continue
        for t in cands:
            r = rows[t]
            if r is _TODO:
                r = rows[t] = _prep_row(bm, t, ox, oz)
            if r is None:
                continue
            a0, a2, d, c2a2, c0a0, b0a0, b2a2, a1, b1a1, c1a1, topo = r
            w1 = ((wx - a0) * c2a2 - c0a0 * (wz - a2)) / d
            w2 = (b0a0 * (wz - a2) - (wx - a0) * b2a2) / d
            if w1 < -1e-9 or w2 < -1e-9 or w1 + w2 > 1 + 1e-9:
                continue
            y = a1 + w1 * b1a1 + w2 * c1a1
            return (nm, topo, y)
    return None


def _query_top(loader, wx, wz, parts=None):
    """First part in registration order covering ``(wx, wz)`` -> ``(part, topo, y)`` or None.

    Matches the engine's own ground query on the two filters that decide whether a triangle is
    ground at all (:mod:`ff9mapkit.world.placement` rules 4): the IDALL skip set, and UP-FACING by
    the GEOMETRIC winding normal. The study script this was ported from omitted both, which let a
    downward-facing sub-sea skirt register as "ground" -- on the Path D cliff island that surfaced
    as one or two phantom samples at y=-80 per cell, and because they classified LOW they painted
    228 verts of landable 53 onto a coast that has no shore at all.

    ``parts`` optionally restricts the query to a set/tuple of part names (e.g. the seas only --
    what the boat's cache-favoured ``w_cellHit`` effectively reads under land); None = the full
    stack.

    THE MEMO: over a real :class:`_Loader` and the full stack, the answer is remembered per wrapped point. The
    loader reads each cell once and never again, so a second ask of the same point can only get the same answer --
    and the stamp's 18u margins and shared triangle corners ask the same points over and over.

    The fast path and the memo take PLAIN FLOATS only (every kit caller; an int folds to one). Equal keys must mean
    the same arithmetic, and a numpy scalar breaks that: ``np.float32(v) == v`` and they hash alike, yet the scan
    keeps float32 sums for one and float64 sums for the other -- a shared entry would hand one input type the other's
    answer. Any other type takes the plain scan, exactly as before."""
    # the one toroidal fold (audit rec 12) -- this site used to wrap X only, so an
    # off-window z silently addressed a nonexistent row instead of the wrapped block
    wx, wz = _FR.wrap_world_xz(wx, wz)
    if (parts is None and type(wx) is float and type(wz) is float and type(loader) is _Loader
            and _Loader.parts is _LOADER_PARTS and "parts" not in loader.__dict__):
        key = (wx, wz)                        # (the fold never yields -0.0 for x nor +0.0 for z: one key per point)
        got = loader._memo.get(key, _MISS)
        if got is _MISS:
            got = loader._memo[key] = _query_top_fast(loader, wx, wz)
        return got
    return _query_top_scan(loader, wx, wz, parts)


def _query_top_scan(loader, wx, wz, parts):
    """:func:`_query_top`'s plain scan, ``(wx, wz)`` already wrapped: any loader, any ``parts`` filter."""
    from . import extract as W
    from .placement import IDALL_SKIP
    bx, by = math.floor(wx / BLOCK), math.floor(-wz / BLOCK)
    ox, oz = W.block_world_origin(bx, by)
    for nm, bm, grid in loader.parts(bx, by):
        if parts is not None and nm not in parts:
            continue
        cands = grid.get((math.floor((wx - ox) / _GRID), math.floor((wz - oz) / _GRID)))
        if not cands:
            continue
        for t in cands:
            tri = bm.tris[t]
            if int(round(bm.tangents[tri[0]][0])) in IDALL_SKIP:
                continue
            a, b, c = [(bm.verts[k][0] + ox, bm.verts[k][1], bm.verts[k][2] + oz) for k in tri]
            # cheap rejector first (most triangles fail the point test); the facing test only
            # decides among triangles that actually cover the point, so order is a pure speedup.
            d = (b[0] - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (b[2] - a[2])
            if abs(d) < 1e-12:
                continue
            w1 = ((wx - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (wz - a[2])) / d
            w2 = ((b[0] - a[0]) * (wz - a[2]) - (wx - a[0]) * (b[2] - a[2])) / d
            if w1 < -1e-9 or w2 < -1e-9 or w1 + w2 > 1 + 1e-9:
                continue
            ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
            vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
            ny = uz * vx - ux * vz
            if ny <= 0.0:                              # not up-facing -> the engine never grounds here
                continue
            L2 = (uy * vz - uz * vy) ** 2 + ny * ny + (ux * vy - uy * vx) ** 2
            if ny * ny <= 0.01 * L2:                   # ny/|n| <= 0.1, without the sqrt
                continue
            y = a[1] + w1 * (b[1] - a[1]) + w2 * (c[1] - a[1])
            topo = W.decode_id(int(round(bm.tangents[tri[0]][0])))["topograph"]
            return (nm, topo, y)
    return None


def _cell_grounds(loader, bx, by):
    """Ground samples over the cell plus an 18u margin, split into LOW and HIGH by LOCALE."""
    from . import extract as W
    ox, oz = W.block_world_origin(bx, by)
    raw = []
    x = ox - 18.0
    while x <= ox + BLOCK + 18.0:
        z = oz + 18.0
        while z >= oz - BLOCK - 18.0:                 # ⚠ DOWNWARD -- see the origin convention
            g = _query_top(loader, x, z)
            if g is not None and g[1] not in WATER:
                raw.append((x % WORLD_W, z, g[2]))
            z -= STEP_G
        x += STEP_G
    return _split_by_locale(raw)


def _split_by_locale(raw):
    """``raw`` ground samples ``(x folded, z, y)`` -> ``(lows, highs)`` of ``(x, z)``, in raw's order: a sample is HIGH
    when any sample within LOCALE_R (itself included) stands at or above LOCALE_HIGH_Y."""
    R, HY = LOCALE_R, LOCALE_HIGH_Y
    # THE LOCALE, bucketed. near_hi asks whether ANY high sample (py >= HY) lies within R of this one, so only the
    # high samples are bucketed, and only the buckets that can hold one within R are asked -- the same predicate on
    # every sample it could be true of (an any() has no order). A high sample is its own witness: it is in raw, at
    # distance 0 (_tdx(g, g) is exactly 0.0), so it needs no scan at all.
    hi = _Buckets([(px, pz, py) for px, pz, py in raw if py >= HY], _bucket_size(R))
    lows, highs = [], []
    for gx, gz, gy in raw:
        if gy >= HY and R >= 0.0:
            near_hi = True
        else:
            near_hi = any(abs(_tdx(gx, px)) <= R and abs(gz - pz) <= R
                          and math.hypot(_tdx(gx, px), gz - pz) <= R and py >= HY
                          for px, pz, py in hi.iter_near(gx, gz, R))
        (highs if near_hi else lows).append((gx, gz))
    return lows, highs


def _bucket_size(r: float) -> float:
    """The smallest bucket edge dividing the world's width (a power of two from 4u) that is wider than ``r``: one
    ring of neighbours then covers every point within ``r``. A wider reach falls back to rings of the largest."""
    s = 4.0
    while s <= r + 1e-6 and s < 256.0:
        s *= 2.0
    return s


class _Buckets:
    """Points ``(x, z, ...)`` with x FOLDED into the world's width (as the ground samples are), bucketed on a torus in x
    (the world wraps there: the predicates measure x by :func:`_tdx`) and a plain grid in z (they measure z plainly).

    :meth:`near` yields every stored point that could lie within ``r`` of a query -- a SUPERSET, the caller applies
    its own exact predicate -- in bucket order, or ALL the points in their list order when the rings would cover the
    torus or ask more buckets than there are points. A point in a bucket ``k + 1`` rings away is more than ``k * size``
    from the query on that axis, and ``k`` is taken so that exceeds ``r`` by a 1e-6 margin (float noise on a ~1e3
    coordinate is ~1e-13). A reach that is not a plain number in ``[0, 1e9]`` (NaN, inf, negative: a tuned constant
    the scans still answer) or a query off the finite line takes ALL the points too: there are no rings to count."""

    def __init__(self, pts, size: float):
        self.pts, self.size = pts, size
        self.nx = int(WORLD_W / size)
        b = {}
        for p in pts:
            b.setdefault((math.floor(p[0] / size) % self.nx, math.floor(p[1] / size)), []).append(p)
        self.b = b

    def rings(self, r: float) -> int:
        return int((r + 1e-6) // self.size) + 1

    def _whole(self, qx, qz, r) -> int | None:
        """``k``, the rings to ask, or None when every point is the answer (in list order)."""
        if not (0.0 <= r <= 1e9 and math.isfinite(qx) and math.isfinite(qz)):
            return None
        k = self.rings(r)
        return None if 2 * k + 1 > self.nx or (2 * k + 1) ** 2 > len(self.pts) else k

    def near(self, qx: float, qz: float, r: float):
        """The candidates as a list (or ``pts`` itself, when falling back to all of them)."""
        k = self._whole(qx, qz, r)
        if k is None:
            return self.pts
        size, nx, b = self.size, self.nx, self.b
        ix, iz = math.floor(qx / size), math.floor(qz / size)
        out = []
        for i in range(ix - k, ix + k + 1):
            i %= nx
            for j in range(iz - k, iz + k + 1):
                got = b.get((i, j))
                if got:
                    out.extend(got)
        return out

    def iter_near(self, qx: float, qz: float, r: float):
        """The same candidates, lazily, the query's own bucket first and then ring by ring outward -- for an any(),
        which stops at the first point its predicate accepts (its answer does not depend on the order)."""
        k = self._whole(qx, qz, r)
        if k is None:
            yield from self.pts
            return
        size, nx, b = self.size, self.nx, self.b
        ix, iz = math.floor(qx / size), math.floor(qz / size)
        for di, dj in _ring_offsets(k):           # (2k+1 <= nx: every x bucket at most once)
            got = b.get(((ix + di) % nx, iz + dj))
            if got:
                yield from got


_RINGS: dict = {}


def _ring_offsets(k: int) -> list:
    """Every ``(di, dj)`` with ``|di|, |dj| <= k``, nearest ring first (cached per ``k``)."""
    got = _RINGS.get(k)
    if got is None:
        got = _RINGS[k] = sorted(((i, j) for i in range(-k, k + 1) for j in range(-k, k + 1)),
                                 key=lambda o: (max(abs(o[0]), abs(o[1])), o))
    return got


class _Ground:
    """A cell's LOW and HIGH ground samples (:func:`_cell_grounds`), bucketed for the per-water-triangle tests. Each
    test asks only the buckets that can hold a point it could accept and applies the ORIGINAL expression to them."""

    def __init__(self, lows, highs):
        self.lows, self.highs = lows, highs
        self._lo = self._hi = self._all = None

    def locale(self, px, pz):
        """:func:`_locale_of`, exactly: the candidates it could ever keep (both deltas under its 7.0 start) visited in
        its ORIGINAL order -- highs then lows, each in list order -- so the first strict minimum still wins a tie."""
        if self._all is None:
            tagged = [(gx, gz, i, True) for i, (gx, gz) in enumerate(self.highs)]
            n = len(tagged)
            tagged += [(gx, gz, n + i, False) for i, (gx, gz) in enumerate(self.lows)]
            self._all = _Buckets(tagged, 8.0)
        px %= WORLD_W
        cands = self._all.near(px, pz, 7.0)
        if cands is not self._all.pts:
            cands = sorted(cands, key=_order)
        best_d, best_cls = 7.0, None
        for gx, gz, _i, cls in cands:
            if abs(_tdx(px, gx)) >= best_d or abs(pz - gz) >= best_d:
                continue
            d = math.hypot(_tdx(px, gx), pz - gz)
            if d < best_d:
                best_d, best_cls = d, cls
        return best_cls

    def _buckets(self, which):
        if which:
            if self._hi is None:
                self._hi = _Buckets(self.highs, 8.0)
            return self._hi
        if self._lo is None:
            self._lo = _Buckets(self.lows, 8.0)
        return self._lo

    def near(self, cxm, cz, which, reach):
        """``any(hypot(_tdx(cxm, gx), cz - gz) <= reach)`` over the highs (``which``) or the lows."""
        return any(math.hypot(_tdx(cxm, gx), cz - gz) <= reach
                   for gx, gz in self._buckets(which).iter_near(cxm, cz, reach))

    def hug(self, cxm, cz, ta, tb, tc, reach, belt):
        """The standoff belt's test over the highs: within ``reach`` of the centroid AND within ``belt`` of the
        triangle itself."""
        return any(math.hypot(_tdx(cxm, gx), cz - gz) <= reach
                   and _tri_dist2d(cxm + _tdx(gx, cxm), gz, ta, tb, tc) <= belt
                   for gx, gz in self._buckets(True).iter_near(cxm, cz, reach))


def _order(p):
    return p[2]


def _tri_dist2d(px, pz, a, b, c):
    """Exact 2D point-to-triangle distance (0 inside). Corner/centroid probing misses a mid-EDGE
    approach to a wall, which reads sailable."""
    d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
    if abs(d) > 1e-12:
        w1 = ((px - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (pz - a[1])) / d
        w2 = ((b[0] - a[0]) * (pz - a[1]) - (px - a[0]) * (b[1] - a[1])) / d
        if w1 >= 0 and w2 >= 0 and w1 + w2 <= 1:
            return 0.0
    best = float("inf")
    for p, q in ((a, b), (b, c), (c, a)):
        vx, vz = q[0] - p[0], q[1] - p[1]
        L2 = vx * vx + vz * vz
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - p[0]) * vx + (pz - p[1]) * vz) / L2))
        best = min(best, math.hypot(px - (p[0] + t * vx), pz - (p[1] + t * vz)))
    return best


def _tdx(a, b):
    """Toroidal x-delta on the 1536u world: the SHORTEST signed a-b, exactly the engine's own
    ff9.PosDiff. Ground points are stored folded (x % WORLD_W), so a plain ``a - b`` across the
    x-seam reads ~1534u where the engine walks 2u -- which silently blinded the standoff belt,
    the locale classifier and the fringe test for any coast within 18u of columns 0/23."""
    return (a - b + WORLD_W / 2.0) % WORLD_W - WORLD_W / 2.0


def _locale_of(px, pz, lows, highs):
    """LOCALE of the ground nearest a probe point: True=high / False=low / None if none near."""
    px %= WORLD_W
    best_d, best_cls = 7.0, None
    for cls, pts in ((True, highs), (False, lows)):
        for gx, gz in pts:
            if abs(_tdx(px, gx)) >= best_d or abs(pz - gz) >= best_d:
                continue
            d = math.hypot(_tdx(px, gx), pz - gz)
            if d < best_d:
                best_d, best_cls = d, cls
    return best_cls


def _parse_header(data):
    from .mesh import read_ff9mesh_header             # THE one header parser (audit rec 10)
    version, vcount, icount, flags = read_ff9mesh_header(data)
    off = 20 + vcount * 12
    if flags & 1:
        off += vcount * 12
    if flags & 2:
        off += vcount * 8
    assert flags & 4, "sea override without tangents?!"
    return vcount, icount, off, off + vcount * 16


def stamp(mod_folder: str, *, disc: int = 1, cells=None, policy: str = "land-anywhere",
          deploy: bool = False, game=None, backup_dir: Path | None = None,
          mirror_disc: int | None = None, backup: bool = True, skip_mirror=False) -> dict:
    """Stamp navigation classes onto every deployed sea override in ``disc``'s namespace.

    ``cells`` restricts to an iterable of ``(bx, by)``; default is every cell with a sea override.
    ``policy`` is one of :data:`POLICIES`.
    THE DISC-4 MIRROR: a deploy ends in :func:`~ff9mapkit.world.discmirror.auto_mirror` over the
    files it rewrote (``summary["written"]``), like every other world-override writer -- without it
    a restamp that sealed disc 1's cliffs left disc 4 sailable (operators NOTES F6). It copies only
    cells whose real ground is the same on both discs, and refuses a synthetic namespace (Path D's
    Disc9) by itself. ``skip_mirror`` opts out (``True``) or defers to the caller's single pass
    (``discmirror.DEFERRED``, what world-island's emitter passes).
    ``mirror_disc`` is the older LOCKSTEP pairing, kept for scripts: it restamps an EXISTING copy on
    that disc in the same pass and refuses when the two copies already differ. Opt-in since the verb
    was built for Path D's Disc9, not because disc 4's water differs; Disc4 no longer needs it.
    ``backup=False`` skips the pre-write file backups -- for an EMITTER calling this over sea files
    it deployed moments earlier in the same run, where the pre-stamp state is the emitter's own
    output and re-running the emitter reproduces it. Keep the default for standalone stamping.
    Read-only unless ``deploy``."""
    if policy not in POLICIES:
        raise ValueError(f"policy must be one of {POLICIES}, got {policy!r}")
    root = _worldmap_root(mod_folder, game)
    loader = _Loader(mod_folder, disc, game)
    todo = sorted(cells) if cells is not None else deployed_sea_cells(mod_folder, disc, game)
    if backup_dir is None:
        # the repo's own backups/ (this file is <repo>/ff9mapkit/ff9mapkit/world/coastnav.py);
        # falls back to CWD when the kit is installed rather than run from a checkout.
        repo = Path(__file__).resolve().parents[3]
        base = repo if (repo / ".git").exists() or (repo / "ff9mapkit").is_dir() else Path.cwd()
        backup_dir = base / "backups" / f"coastnav-disc{disc}-{time.strftime('%Y%m%d-%H%M%S')}"
    summary = {"disc": disc, "policy": policy, "deploy": deploy, "cells": [], "totals": {},
               "backup_dir": str(backup_dir) if (deploy and backup) else None}
    written = []
    from . import extract as W
    for bx, by in todo:
        lows = highs = ground = None
        cell_out = []
        for part in SEA_PARTS:
            p = _part_path(root, disc, bx, by, part)
            if not p.is_file():
                continue
            data = bytearray(p.read_bytes())
            pm = _part_path(root, mirror_disc, bx, by, part) if mirror_disc is not None else None
            if pm is not None and pm.is_file():
                assert pm.read_bytes() == bytes(data), \
                    f"disc parity ALREADY broken for {p.name} -- refusing to stamp"
            vcount, icount, tan_off, idx_off = _parse_header(bytes(data))
            if icount == 0:
                continue
            if lows is None:
                # the ground scan stays HERE, at the cell's first non-empty sea part -- even the 1-tri hidden Sea1
                # stub of an all-land cell, which has no water to class. Running it only for a cell with a water
                # triangle saved one scan in nine and changed no answer on valid data, but the scan READS: it opens
                # every part within 18u, so a broken neighbour must fail this cell's stamp the way it always did.
                lows, highs = _cell_grounds(loader, bx, by)
                ground = _Ground(lows, highs)
            # one unpack per channel where the header's sizes fit the file -- the same values the per-vertex reads
            # give; anything else (a cut file, a negative count) takes those reads, so it fails as and where it did
            if 0 <= vcount and 20 + 12 * vcount <= len(data):
                flat = struct.unpack_from(f"<{3 * vcount}f", data, 20)
                verts = list(zip(flat[0::3], flat[1::3], flat[2::3]))     # == the per-vertex "<3f" tuples
            else:
                verts = [struct.unpack_from("<3f", data, 20 + i * 12) for i in range(vcount)]
            idx = struct.unpack_from(f"<{icount}i", data, idx_off)
            ox, oz = W.block_world_origin(bx, by)
            tan_x = (struct.unpack_from(f"<{4 * vcount}f", data, tan_off)[0::4]
                     if 0 <= vcount and 0 <= tan_off and tan_off + 16 * vcount <= len(data) else ())
            n_tan = len(tan_x)

            def topo_of(vi):
                if 0 <= vi < n_tan:
                    return (int(round(tan_x[vi])) & 0xFC) >> 2
                return (int(round(struct.unpack_from("<f", data, tan_off + vi * 16)[0])) & 0xFC) >> 2

            want = {}
            for t in range(icount // 3):
                tri = idx[t * 3:t * 3 + 3]
                if any(topo_of(vi) not in WATER for vi in tri):
                    continue
                cx = sum(verts[vi][0] for vi in tri) / 3 + ox
                cz = sum(verts[vi][2] for vi in tri) / 3 + oz
                # centroid AND all three corners: a big straddling tri whose centroid sits over
                # open water can still reach under the cliff. ANY probe under high-locale ground
                # keels the whole triangle.
                probes = [(cx, cz)] + [(verts[vi][0] + ox, verts[vi][2] + oz) for vi in tri]
                tops = [_query_top(loader, px, pz) for px, pz in probes]
                grounded = [(px, pz, g) for (px, pz), g in zip(probes, tops)
                            if g is not None and g[1] not in WATER]
                if grounded:
                    def is_high(px, pz, g):
                        # raw height OR locale: raw alone misses a thin wall trim at the waterline,
                        # locale alone misses a mid-height bank between the two thresholds.
                        return True if g[2] >= HIGH_Y else bool(ground.locale(px, pz))
                    cls = KEEL if any(is_high(*gr) for gr in grounded) else BEACH
                else:
                    cxm = cx % WORLD_W
                    # bring each tri vert into the probe's OWN frame (cxm + shortest delta):
                    # a per-vertex fold would tear a seam-spanning tri into a 1536u sliver,
                    # and plain deltas read ~1534u where the engine walks 2u
                    ta, tb, tc = [(cxm + _tdx((verts[vi][0] + ox) % WORLD_W, cxm),
                                   verts[vi][2] + oz) for vi in tri]
                    reach = BELT_R + max(math.hypot(cxm - p[0], cz - p[1]) for p in (ta, tb, tc))
                    # (each test asks only the buckets that can hold a point it accepts: _Ground)
                    if ground.hug(cxm, cz, ta, tb, tc, reach, BELT_R):
                        cls = BELT
                    else:
                        near_low = ground.near(cxm, cz, False, FRINGE_R)
                        near_high = ground.near(cxm, cz, True, FRINGE_R)
                        if policy == "cliffs-refuse" and near_high and not near_low:
                            # the stock grammar R5d measured: 53 fronts BEACHES ONLY, never cliffs.
                            # Boat-legal (54 is in the mask) so you can sail up to it, but the get-off
                            # gate demands 53, so a cliff-ringed island cannot be disembarked on.
                            cls = CLIFF
                        elif near_low or near_high:
                            cls = BEACH
                        else:
                            continue
                for vi in tri:
                    if vi not in want or PRIORITY[cls] < PRIORITY[want[vi]]:
                        want[vi] = cls
            changed = {vi: cls for vi, cls in want.items() if topo_of(vi) != cls}
            if not changed:
                continue
            if deploy:
                if backup:
                    backup_dir.mkdir(parents=True, exist_ok=True)
                    for src, tag in ((p, f"disc{disc}"), (pm, f"disc{mirror_disc}")):
                        if src is not None and src.is_file():
                            bk = backup_dir / f"{src.name}.{tag}"
                            if not bk.exists():
                                shutil.copy2(src, bk)
                for vi, cls in changed.items():
                    o = tan_off + vi * 16
                    old = int(round(struct.unpack_from("<f", data, o)[0]))
                    struct.pack_into("<f", data, o, float((old & ~0xFC) | (cls << 2)))
                p.write_bytes(bytes(data))
                # the stamp is a legitimate in-place rewrite of a DEPLOYED override -- ledger
                # it, or the next deploy_override at this cell+part refuses our own bytes as
                # foreign (the rec-16 compose smoke's live find)
                from . import mesh as M
                M.record_ledger_write(p, cell=(bx, by), part=part, write_disc=disc)
                written.append(p)
                if pm is not None and pm.is_file():
                    pm.write_bytes(bytes(data))
                    M.record_ledger_write(pm, cell=(bx, by), part=part,
                                          write_disc=mirror_disc)
                    written.append(pm)
            by_cls = {}
            for cls in changed.values():
                by_cls[cls] = by_cls.get(cls, 0) + 1
                summary["totals"][cls] = summary["totals"].get(cls, 0) + 1
            cell_out.append({"part": part, "verts": len(changed), "classes": by_cls})
        if cell_out:
            summary["cells"].append({"block": [bx, by], "parts": cell_out})
    if deploy:
        from . import discmirror as DM
        summary["written"] = [str(p) for p in written]
        summary["mirror"] = DM.auto_mirror(written, mod_folder=mod_folder, skip_mirror=skip_mirror)
    return summary

"""THE NARROWEST WALLS a vehicle could hop (rung C43 study; reads the stock map through the kit).

The world map moves a vehicle by testing ONE point a step ahead (``ff9.w_movementRoundCheck``): the ground there
must read a topograph in the vehicle's ``limit`` set, or the step slides up to 90 degrees either way and tries again
(on foot, chocobo, boat); a flyer tests straight ahead only. Nothing between here and there is looked at. So a
vehicle whose step is longer than a wall is wide lands beyond it -- across the river the story has not opened yet,
through the spit that walls a lake off from the sea. Stock's speeds are all safe on stock's map; a faster vehicle is
safe only while its step stays under the narrowest wall that parts two regions it could not otherwise reach.

This module measures that wall, per kind of ground a vehicle may be given (a stock vehicle's ``limit`` set):

1. :func:`topo_raster` -- the topograph the engine's ground query reads at every point of the map, on a
   :data:`RES`-unit grid, from the block meshes as :mod:`.placement` models the query: each block's parts in the
   engine's REGISTRATION order, the first mesh with a hit winning, the first triangle in buffer order winning within
   it, skipped IDALLs and down-facing (by winding) triangles never hit. Painted last-wins in reverse order, so the
   first wins. ``kind="sky"`` reads from above (a flyer casts from the sky; on foot the ray starts 2.34 u above the
   feet, which on continuous ground reads the same surface); ``kind="water"`` reads from a hull's height
   (:data:`WATER_RAY`): a bridge's deck above it is out of reach and the water under it is what a boat meets. An
   open-ocean block (no meshes of its own: the shared SeaBlockPrefab) reads deep water; a point no triangle covers
   reads :data:`MISS`, a wall for every vehicle (the step is refused when the query misses).
2. :func:`walls` -- the regions of the map a vehicle may stand on (8-connected, wrapping at the map's edges as the
   world does) and the illegal runs between two DIFFERENT regions along rows, columns and both diagonals. Joined in
   order of width (Kruskal), the first join of two regions that each hold a place to stand (:data:`BIG_AREA`) is the
   wall that caps the speed. A speck of legal ground inside a wall is a region too, so a chain of short hops counts.

The width is measured from the last legal grid point to the next, so it is within one grid step (and, across a
wall at an angle between the four directions, a factor of up to 1.08) of the true width. :data:`MARGIN` covers both.
"""
from __future__ import annotations

import math

RES = 0.5                    # world units per grid point
WORLD_W, WORLD_H = 1536.0, 1280.0
BLOCKS_X, BLOCKS_Z = 24, 20
BLOCK = 64.0
MISS = 255                   # no triangle covers the point: the step is refused there (a wall for every vehicle)
OPEN_SEA_TOPO = 57           # an open-ocean block's shared deep sheet (Water (deep), ff9.cs's own comment)
HULL_Y = -0.703125           # the Blue Narciss rides here (in game, c42_lab: y -0.703125 aboard)
WATER_RAY = HULL_Y + 2.34375  # the down ray's origin above a hull (placement rule 1): higher triangles are out of reach
BIG_AREA = 64.0              # a region with room to stand and go somewhere: 8 x 8 units
MARGIN = 0.8                 # the step a speed may reach, as a share of the wall it must not hop
UP_NY = 0.1                  # placement rule 4: up-facing when the winding normal's y exceeds this


def _up_facing(a, b, c) -> bool:
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    n = math.sqrt(nx * nx + ny * ny + nz * nz)
    return n > 0.0 and ny / n > UP_NY


class Raster:
    """One map's ground-query read: ``topo`` (``uint8 (H, W)``, :data:`MISS` where no triangle), ``tri`` (``int32
    (H, W)``: the index into ``xy`` of the triangle the query hits there, -1 none, -2 an open-ocean block) and ``xy``
    (``float32 (N, 3, 2)``: each painted triangle's corners in plan, world x and z)."""

    def __init__(self, topo, tri, xy, res):
        self.topo, self.tri, self.xy, self.res = topo, tri, xy, res


def raster(disc: int = 1, *, kind: str = "sky", game=None, lod: str = "0_1", res: float = RES, blocks=None,
           tris_fn=None) -> Raster:
    """The topograph the ground query reads at each point (row = ``-z / res``, column = ``x / res``), and which
    triangle it hits. ``blocks`` limits it to some blocks (the rest stay :data:`MISS`); ``tris_fn(bx, by, part)``
    replaces the stock read (a test's fixture, or a folder's stacked read)."""
    import numpy as np
    from PIL import Image, ImageDraw
    from ff9mapkit.world import discmirror as DM, transplant as T
    from ff9mapkit.world.placement import IDALL_SKIP, REGISTRATION_ORDER
    if kind not in ("sky", "water"):
        raise ValueError("kind is 'sky' or 'water'")
    w, h = int(round(WORLD_W / res)), int(round(WORLD_H / res))
    img, ids = Image.new("L", (w, h), MISS), Image.new("I", (w, h), -1)
    draw, draw_id = ImageDraw.Draw(img), ImageDraw.Draw(ids)
    xy = []
    if tris_fn is None:
        real = DM._real_parts(disc, lod, game=game)

        def tris_fn(bx, by, part):
            return T.world_tris(bx, by, part, disc=disc, lod=lod, game=game)
        parts_of = real.get
    else:
        def parts_of(b):
            return {p.lower() for p in REGISTRATION_ORDER}
    todo = sorted(blocks) if blocks is not None else [(bx, by) for by in range(BLOCKS_Z) for bx in range(BLOCKS_X)]
    for bx, by in todo:
        parts = parts_of((bx, by))
        if not parts:
            x0, z0 = bx * BLOCK / res, by * BLOCK / res
            box = (x0, z0, x0 + BLOCK / res - 1, z0 + BLOCK / res - 1)
            draw.rectangle(box, fill=OPEN_SEA_TOPO)
            draw_id.rectangle(box, fill=-2)
            continue
        for part in reversed(REGISTRATION_ORDER):            # last painted wins: the first registered wins
            if part.lower() not in parts:
                continue
            for t in reversed(tris_fn(bx, by, part.lower()) or ()):   # the first triangle in buffer order wins
                idall = int(round(t[0][3][0]))
                if idall in IDALL_SKIP:
                    continue
                a, b, c = (v[0] for v in t)
                if not _up_facing(a, b, c):
                    continue
                if kind == "water" and min(a[1], b[1], c[1]) > WATER_RAY:
                    continue
                poly = [(q[0] / res, -q[2] / res) for q in (a, b, c)]
                draw.polygon(poly, fill=(idall & 0xFC) >> 2)
                draw_id.polygon(poly, fill=len(xy))
                xy.append(((a[0], a[2]), (b[0], b[2]), (c[0], c[2])))
    return Raster(np.array(img, dtype=np.uint8), np.array(ids, dtype=np.int32),
                  np.asarray(xy, dtype=np.float32).reshape(-1, 3, 2), res)


def topo_raster(disc: int = 1, *, kind: str = "sky", game=None, lod: str = "0_1", res: float = RES, blocks=None,
                tris_fn=None):
    """``uint8 (H, W)``: :func:`raster`'s topographs alone."""
    return raster(disc, kind=kind, game=game, lod=lod, res=res, blocks=blocks, tris_fn=tris_fn).topo


def legal_set(limit0: int, limit1: int) -> frozenset:
    """The topographs a ``limit`` pair allows (``ff9.w_movementCheckTopographID``: limit1 bits = 0-31, limit0 = 32-63)."""
    return frozenset([t for t in range(32) if limit1 >> t & 1] + [t + 32 for t in range(32) if limit0 >> t & 1])


class _UF:
    def __init__(self, n: int):
        self.p = list(range(n))

    def find(self, a: int) -> int:
        p = self.p
        while p[a] != a:
            p[a] = p[p[a]]
            a = p[a]
        return a

    def union(self, a: int, b: int) -> int:
        a, b = self.find(a), self.find(b)
        if a != b:
            self.p[b] = a
        return a


def regions(legal):
    """``(labels, areas)``: each legal grid point's region (``int32``, -1 off it) and each region's area in square
    units. 8-connected, and joined across the map's edges (the world wraps both ways)."""
    import numpy as np
    h, w = legal.shape
    runs = []                                             # (row, start, end) half-open
    row_runs = []
    for r in range(h):
        line = legal[r].astype(np.int8)
        d = np.diff(np.concatenate(([0], line, [0])))
        s, e = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
        first = len(runs)
        runs.extend((r, int(a), int(b)) for a, b in zip(s, e))
        row_runs.append((first, len(runs)))
    uf = _UF(len(runs))

    def join_rows(ra, rb):
        (a0, a1), (b0, b1) = row_runs[ra], row_runs[rb]
        i, j = a0, b0
        while i < a1 and j < b1:
            _, s1, e1 = runs[i]
            _, s2, e2 = runs[j]
            if s1 <= e2 and s2 <= e1:                      # overlap or diagonal touch (8-connected)
                uf.union(i, j)
            if e1 < e2:
                i += 1
            else:
                j += 1
    for r in range(1, h):
        join_rows(r - 1, r)
    join_rows(h - 1, 0)                                   # the world wraps top to bottom
    for r in range(h):                                    # ... and left to right
        a0, a1 = row_runs[r]
        if a1 > a0 and runs[a0][1] == 0:
            for rr in (r - 1, r, (r + 1) % h):
                b0, b1 = row_runs[rr % h]
                if b1 > b0 and runs[b1 - 1][2] == w:
                    uf.union(a0, b1 - 1)
    labels = np.full((h, w), -1, dtype=np.int32)
    roots = {}
    for k, (r, s, e) in enumerate(runs):
        root = uf.find(k)
        lab = roots.setdefault(root, len(roots))
        labels[r, s:e] = lab
    areas = np.bincount(labels[labels >= 0].ravel(), minlength=len(roots)).astype(np.float64) * RES * RES
    return labels, areas


def _line_edges(lines, step: float, wrap: bool):
    """Illegal runs between two different regions along each 1-D line of ``lines`` (a list of int32 arrays, or a
    2-D array of rows): ``(a, b, width, line_no, mid_index)`` arrays."""
    import numpy as np
    A, B, Wd, L, M = [], [], [], [], []
    for n, line in enumerate(lines):
        n_pts = len(line)
        if wrap:
            line = np.concatenate((line, line))
        idx = np.flatnonzero(line >= 0)
        if len(idx) < 2:
            continue
        d = np.diff(idx)
        k = np.flatnonzero(d > 1)
        if wrap:
            k = k[idx[k] < n_pts]
        if not len(k):
            continue
        a, b = line[idx[k]], line[idx[k + 1]]
        keep = a != b
        if not keep.any():
            continue
        k = k[keep]
        A.append(a[keep])
        B.append(b[keep])
        Wd.append((d[k] - 1) * step)
        L.append(np.full(len(k), n, dtype=np.int32))
        M.append(((idx[k] + idx[k + 1]) // 2) % n_pts)
    if not A:
        z = np.zeros(0)
        return z, z, z, z, z
    return (np.concatenate(A), np.concatenate(B), np.concatenate(Wd), np.concatenate(L), np.concatenate(M))


REFINE_BELOW = 3.0           # a coarse wall under this is measured exactly from its triangles
PER_PAIR = 4                 # ... at up to this many places along it (6 units apart at least)
_SPREAD = 6.0


def _seg_point_dist(P, S0, S1):
    """Distances from each point of ``P (n, 2)`` to each segment ``S0-S1 (m, 2)``: ``(n, m)``."""
    import numpy as np
    d = S1 - S0
    L2 = (d * d).sum(-1)
    L2 = np.where(L2 > 0, L2, 1.0)
    t = ((P[:, None, :] - S0[None]) * d[None]).sum(-1) / L2[None]
    t = np.clip(t, 0.0, 1.0)
    q = S0[None] + t[..., None] * d[None]
    return np.sqrt(((P[:, None, :] - q) ** 2).sum(-1))


def _cross(o, a, b):
    return (a[..., 0] - o[..., 0]) * (b[..., 1] - o[..., 1]) - (a[..., 1] - o[..., 1]) * (b[..., 0] - o[..., 0])


def _tri_sets_distance(TA, TB):
    """The least plan distance between any triangle of ``TA (n, 3, 2)`` and any of ``TB (m, 3, 2)`` (0 where they
    overlap), and the midpoint of the two closest points."""
    import numpy as np
    SA0, SA1 = TA.reshape(-1, 2), np.roll(TA, -1, axis=1).reshape(-1, 2)
    SB0, SB1 = TB.reshape(-1, 2), np.roll(TB, -1, axis=1).reshape(-1, 2)
    # two triangles overlap in plan: edges crossing properly, or a corner strictly inside the other (touching --
    # a corner on an edge, collinear edges that meet -- is a corner-to-edge distance of 0 below)
    o1 = _cross(SA0[:, None], SA1[:, None], SB0[None])
    o2 = _cross(SA0[:, None], SA1[:, None], SB1[None])
    o3 = _cross(SB0[None], SB1[None], SA0[:, None])
    o4 = _cross(SB0[None], SB1[None], SA1[:, None])
    hit = (o1 * o2 < 0) & (o3 * o4 < 0)
    if hit.any():
        i, j = np.argwhere(hit)[0]
        return 0.0, tuple(((SA0[i] + SB0[j]) / 2).tolist())
    for P, T in ((TA.reshape(-1, 2), TB), (TB.reshape(-1, 2), TA)):
        c0 = _cross(T[None, :, 0], T[None, :, 1], P[:, None])
        c1 = _cross(T[None, :, 1], T[None, :, 2], P[:, None])
        c2 = _cross(T[None, :, 2], T[None, :, 0], P[:, None])
        inside = ((c0 > 0) & (c1 > 0) & (c2 > 0)) | ((c0 < 0) & (c1 < 0) & (c2 < 0))
        if inside.any():
            i, _ = np.argwhere(inside)[0]
            return 0.0, tuple(P[i].tolist())
    dab = _seg_point_dist(SA0, SB0, SB1)            # A's corners to B's edges
    dba = _seg_point_dist(SB0, SA0, SA1)
    ia = np.unravel_index(np.argmin(dab), dab.shape)
    ib = np.unravel_index(np.argmin(dba), dba.shape)
    if dab[ia] <= dba[ib]:
        return float(dab[ia]), tuple(SA0[ia[0]].tolist())
    return float(dba[ib]), tuple(SB0[ib[0]].tolist())


def _side(rast, labels, lab, r0, r1, c0, c1):
    """The plan triangles the ground query shows on region ``lab`` within rows r0:r1, columns c0:c1 (an open-ocean
    pixel as its own square)."""
    import numpy as np
    res = rast.res
    win = labels[r0:r1, c0:c1] == lab
    ids = rast.tri[r0:r1, c0:c1][win]
    tris = [rast.xy[np.unique(ids[ids >= 0])]]
    rr, cc = np.nonzero(win & (rast.tri[r0:r1, c0:c1] == -2))
    if len(rr):
        x0, z0 = (cc + c0) * res, -(rr + r0) * res
        sq = np.stack([np.stack([x0, z0], -1), np.stack([x0 + res, z0], -1), np.stack([x0, z0 - res], -1)], 1)
        sq2 = np.stack([np.stack([x0 + res, z0 - res], -1), np.stack([x0, z0 - res], -1), np.stack([x0 + res, z0], -1)], 1)
        tris += [sq.astype(np.float32), sq2.astype(np.float32)]
    out = np.concatenate(tris) if tris else np.zeros((0, 3, 2), np.float32)
    return out.astype(np.float64)


def exact_width(rast, labels, a: int, b: int, at, reach: float = REFINE_BELOW + 3.0):
    """The least plan distance between regions ``a`` and ``b``'s triangles within ``reach`` of world point ``at``:
    ``(width, (x, z))``, or None when either has no triangle there."""
    h, w = labels.shape
    res = rast.res
    c, r = int(round(at[0] / res)), int(round(-at[1] / res))
    k = int(math.ceil(reach / res))
    r0, r1, c0, c1 = max(0, r - k), min(h, r + k + 1), max(0, c - k), min(w, c + k + 1)
    TA, TB = _side(rast, labels, a, r0, r1, c0, c1), _side(rast, labels, b, r0, r1, c0, c1)
    if not len(TA) or not len(TB):
        return None
    d, mid = _tri_sets_distance(TA, TB)
    return round(d, 3), (round(mid[0], 1), round(mid[1], 1))


def walls(legal, *, rast=None, big: float = BIG_AREA, keep: int = 5, refine_below: float = REFINE_BELOW,
          joined_below: float = 0.0) -> dict:
    """The walls between regions of ``legal`` (bool ``(H, W)`` grid), joined narrowest first. With ``rast`` (the
    :class:`Raster` the grid came from), every wall under ``refine_below`` is measured exactly from its triangles at
    up to :data:`PER_PAIR` places. Regions a wall no wider than ``joined_below`` parts are joined first and not
    reported (what stock's own steps already cross). Returns ``{"regions", "big", "joined", "walls": [{"width",
    "at": (x, z), "sizes": (area, area), "exact"}, ...]}`` -- the first ``keep`` joins of two regions that each hold
    :data:`BIG_AREA` (or ``big``), narrowest first; ``walls[0]["width"]`` caps the step."""
    import numpy as np
    labels, areas = regions(legal)
    h, w = labels.shape
    found = []
    a, b, wd, ln, md = _line_edges(labels, RES, True)                     # rows: (row, col)
    found.append((a, b, wd, md * RES, -ln * RES))
    a, b, wd, ln, md = _line_edges(labels.T, RES, True)                   # columns: (col, row)
    found.append((a, b, wd, ln * RES, -md * RES))
    diag = math.sqrt(2.0) * RES
    for flip in (False, True):
        g = labels[:, ::-1] if flip else labels
        offs = list(range(-(h - 1), w))
        lines = [np.diagonal(g, o) for o in offs]
        a, b, wd, ln, md = _line_edges(lines, diag, False)
        o = np.asarray(offs)[ln.astype(int)] if len(ln) else ln
        row = md + np.maximum(-o, 0)
        col = md + np.maximum(o, 0)
        col = (w - 1 - col) if flip else col
        found.append((a, b, wd, col * RES, -row * RES))
    if not sum(len(f[0]) for f in found):
        return {"regions": int(len(areas)), "big": int(sum(1 for x in areas if x >= big)), "joined": 0, "walls": [],
                "pairs": []}
    A = np.concatenate([f[0] for f in found]).astype(np.int64)
    B = np.concatenate([f[1] for f in found]).astype(np.int64)
    WD = np.concatenate([f[2] for f in found])
    X = np.concatenate([f[3] for f in found])
    Z = np.concatenate([f[4] for f in found])
    lo, hi = np.minimum(A, B), np.maximum(A, B)
    order = np.lexsort((WD, hi, lo))                                        # by pair, narrowest first within it
    lo, hi, WD, X, Z = lo[order], hi[order], WD[order], X[order], Z[order]
    starts = np.flatnonzero(np.r_[True, (lo[1:] != lo[:-1]) | (hi[1:] != hi[:-1])])
    ends = np.r_[starts[1:], len(lo)]
    pairs = []                                                              # (width, lo, hi, (x, z), exact)
    for s0, e0 in zip(starts, ends):
        best = (float(WD[s0]), (round(float(X[s0]), 1), round(float(Z[s0]), 1)), False)
        if rast is not None and WD[s0] <= refine_below:
            kept, exact = [], None
            for k in range(s0, e0):
                if WD[k] > refine_below or len(kept) >= PER_PAIR:
                    break
                p = (float(X[k]), float(Z[k]))
                if any((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 < _SPREAD ** 2 for q in kept):
                    continue
                kept.append(p)
                got = exact_width(rast, labels, int(lo[s0]), int(hi[s0]), p)
                if got is not None and (exact is None or got[0] < exact[0]):
                    exact = got
            if exact is not None:
                best = (exact[0], exact[1], True)
        pairs.append((best[0], int(lo[s0]), int(hi[s0]), best[1], best[2]))
    pairs.sort(key=lambda t: t[0])
    n = len(areas)
    uf = _UF(n)
    is_big = [bool(areas[i] >= big) for i in range(n)]
    out, joined = [], 0
    for width, la, lb, at, exact in pairs:
        ra, rb = uf.find(la), uf.find(lb)
        if ra == rb:
            continue
        if width <= joined_below:
            joined += 1
        elif is_big[ra] and is_big[rb] and len(out) < keep:
            out.append({"width": round(width, 3), "at": at, "exact": exact,
                        "sizes": (round(float(areas[la]), 1), round(float(areas[lb]), 1))})
        root = uf.union(ra, rb)
        is_big[root] = is_big[ra] or is_big[rb]
    return {"regions": int(n), "big": int(sum(1 for x in areas if x >= big)), "joined": joined, "walls": out,
            "pairs": [{"width": round(wd_, 3), "at": at_, "exact": ex_, "big": bool(areas[la_] >= big and areas[lb_] >= big)}
                      for wd_, la_, lb_, at_, ex_ in pairs[:40]]}


def step_per_unit(vtype: int) -> float:
    """World units a vehicle of movement type ``vtype`` covers per frame per unit of ``speed_move``, at full
    stick: on foot / chocobo ``speed * 4096 >> 12`` then ``S()`` (1/256); boat and flyers settle at
    ``S(speed * 127 / p1) / p3`` (p1 = 4, p3 = 32; ``w_movementShipOperation`` / ``PlaneOperation``)."""
    if vtype == 0:
        return 1.0 / 256.0
    if vtype in (1, 2):
        return 127.0 / 4.0 / 256.0 / 32.0
    raise ValueError(f"movement type {vtype} has no input handler (only 0 on foot, 1 flying, 2 sailing)")


def speed_ceiling(width: float, vtype: int, margin: float = MARGIN) -> int:
    """The fastest ``speed_move`` whose step stays under ``margin`` of a wall ``width`` units wide."""
    return int(math.floor(width * margin / step_per_unit(vtype)))

"""A coast you draw: a few corner points become an island outline in the kit's coast language.

``world-island`` mints a seeded blob (one perturbed circle, or two or three lobes). ``world-island --sketch`` mints
the shape YOU lay down -- a crescent, a bar, an L, a hooked spit -- through the custom-outline mint the river carry
proved in game (``island.build_landmass(outline=)``). The sketch is only the massing. The coast itself is drawn by
:func:`dress`, in three steps:

1. **Round it.** A closed centripetal Catmull-Rom curve through the corners (it passes through every point you
   placed, and never loops or overshoots between unevenly spaced ones the way the uniform spline does).
2. **Walk it.** The curve resampled at an even ``SPACING`` along its length, so the ring has no long edge (the
   mint's grain gate refuses a rim edge over 8u) and no crowded one.
3. **Dress it.** Each point moved along the curve's normal by the same two bands the blob mints draw with, in WORLD
   units, so a coast reads the same on a small island and a long one: a gentle undulation (wavelengths about 30 to
   75u, the blob's own low harmonics at radius 24) and the 8u-scale ripple (about 10 to 18u, ``multi_blob_outline``'s
   ripple at radius 26). A long straight stretch needs the ripple: stock coasts turn a median 22 degrees per 8u, and
   the shape gate refuses an outline whose median falls under 8. Every wave is a whole number of cycles round the
   perimeter, so the ring closes on itself; ``seed`` picks the phases and the amplitudes, as it does for a blob.

THE GATES ARE THE MINT'S OWN. :func:`check` runs the cheap ones here (a coast that crosses itself, one too small to
hold ground, the shape gate through ``mesh.outline_shape_stats`` -- the very call ``verify_landmass`` makes), so the
editor can refuse a sketch while it is being drawn; ``world-island`` then judges everything else exactly as it judges
a blob. Nothing here writes a byte, and none of it reads the install.

A SKETCH IS WORLD POINTS. Its corners are absolute ``(x, z)``; :func:`moved` shifts a sketch whole. The mint's centre
is :func:`centre` (the area centroid when it stands on the land, else the land point farthest from the coast), where
the placement census proves the island grounds and where the debug menu's teleport lands.
"""
from __future__ import annotations

import math

SPACING = 2.5                      # ring vertex spacing along the coast (u): the blob mints run 1.6 to 3.9
MIN_POINTS, MAX_POINTS = 3, 48     # corners in one sketch
MIN_PERIMETER = 60.0               # under this no ground is left inside the wall (a blob of radius 12 runs ~75)
MAX_SPAN = 900.0                   # wider is past what was proven in game (C35: an 880u C): mint it in pieces
ORDER_SPAN = 400.0                 # the cap before C35: a coast at or under it mints its old bytes (island._delaunay)
#: (wavelength u, amplitude u) of the gentle undulation: the blob's f = 2, 3, 5 harmonics at radius 24
UNDULATION = ((75.0, 0.95), (50.0, 0.63), (30.0, 0.38))
#: ...and of the 8u-scale ripple: ``multi_blob_outline``'s f = 9, 13, 17 at radius 26
RIPPLE = ((18.0, 0.57), (12.5, 0.57), (9.6, 0.57))
#: the shape gate's own bounds (``island.verify_landmass``)
MED_TURN, ACUTE_MAX, MAX_TURN = (8.0, 35.0), 0.12, 150.0
TIP_TURN = 50.0                    # one ring vertex turns at most this (a tip rounder than the wall's 1u run)
RIM_RUN = 1.0                      # the wall's run: the crest stands this far inside the coast (the mint's default)


class SketchRefused(ValueError):
    """A sketch no island can be minted from. ``where`` holds the world ``(x, z)`` points to mark."""

    gate = "sketch"

    def __init__(self, msg, where=()):
        super().__init__(msg)
        self.where = [tuple(map(float, w)) for w in where]


def _hash01(seed: float, k: float) -> float:
    v = math.sin(seed * 12.9898 + k * 78.233) * 43758.5453
    return v - math.floor(v)


def parse(text: str) -> list:
    """``"x,z x,z x,z"`` (spaces or semicolons between corners) as ``[(x, z), ...]``; raises ``ValueError`` naming
    the corner it cannot read."""
    pts = []
    for n, tok in enumerate(str(text).replace(";", " ").split(), 1):
        try:
            x, z = (float(v) for v in tok.split(","))
        except ValueError:
            raise ValueError(f"sketch corner {n} is {tok!r}: write each corner as X,Z (world units), with spaces "
                             "between corners") from None
        if not (math.isfinite(x) and math.isfinite(z)):
            raise ValueError(f"sketch corner {n} is not a finite point")
        pts.append((x, z))
    return pts


def fmt(points) -> str:
    """A sketch as the command spells it (:func:`parse`'s inverse): each coordinate at most one decimal."""
    def num(v):
        v = round(float(v), 1)
        return str(int(v)) if v == int(v) else f"{v:.1f}"
    return " ".join(f"{num(x)},{num(z)}" for x, z in points)


def default_seed(points) -> float:
    """The coast seed a sketch gets when none is named: from its first corner, as a blob's comes from its centre
    (0 to 996). A command or a recipe row should name its seed; this keeps a bare ``--sketch`` deterministic."""
    x, z = points[0]
    return float(int(x * 7 + z * 13) % 997)


def snapped(points, step: float = 0.5) -> list:
    """The corners on the editor's grid (what :func:`fmt` can say exactly)."""
    return [(round(x / step) * step, round(z / step) * step) for x, z in points]


def moved(points, dx: float, dz: float) -> list:
    return [(x + dx, z + dz) for x, z in points]


def area2(ring) -> float:
    """Twice the ring's signed area (> 0: counter-clockwise in ``(x, z)``)."""
    n = len(ring)
    return sum(ring[i][0] * ring[(i + 1) % n][1] - ring[(i + 1) % n][0] * ring[i][1] for i in range(n))


def _inside(px, pz, ring) -> bool:
    c = False
    n = len(ring)
    for i in range(n):
        (ax, az), (bx, bz) = ring[i], ring[(i + 1) % n]
        if (az > pz) != (bz > pz) and px < ax + (pz - az) / (bz - az) * (bx - ax):
            c = not c
    return c


def _coast_distance(px, pz, ring) -> float:
    best = math.inf
    n = len(ring)
    for i in range(n):
        (ax, az), (bx, bz) = ring[i], ring[(i + 1) % n]
        ex, ez = bx - ax, bz - az
        L2 = ex * ex + ez * ez
        t = 0.0 if L2 <= 0 else max(0.0, min(1.0, ((px - ax) * ex + (pz - az) * ez) / L2))
        best = min(best, math.hypot(px - ax - t * ex, pz - az - t * ez))
    return best


def centre(ring) -> tuple:
    """The point the mint is centred on: the ring's area centroid when it stands on the land at least 4u from the
    coast (every convex sketch), else the land point farthest from the coast on a 2u grid (a crescent's centroid
    lies in its bay). On the editor's 0.5u grid."""
    a2 = area2(ring)
    n = len(ring)
    if abs(a2) > 1e-9:
        cx = sum((ring[i][0] + ring[(i + 1) % n][0])
                 * (ring[i][0] * ring[(i + 1) % n][1] - ring[(i + 1) % n][0] * ring[i][1]) for i in range(n)) / (3 * a2)
        cz = sum((ring[i][1] + ring[(i + 1) % n][1])
                 * (ring[i][0] * ring[(i + 1) % n][1] - ring[(i + 1) % n][0] * ring[i][1]) for i in range(n)) / (3 * a2)
        if _inside(cx, cz, ring) and _coast_distance(cx, cz, ring) >= 4.0:
            return (round(cx * 2) / 2, round(cz * 2) / 2)
    best = _farthest_inside(ring)
    if best is None:
        raise SketchRefused("the sketch encloses no land", ring[:1])
    return best


def _farthest_inside(ring):
    """The 2u-grid point inside ``ring`` farthest from its coast (the first such in x-then-z order), or None.

    THE SAME POINT, FAST (the owner: "adding corners past the ~10th started to lag the editor badly"). Walked point
    by point in Python, a crescent about 300u across took 2 to 6.6 s -- 28,000 grid points, each tested against the
    whole ~550-point coast twice -- and the island card ran it on the window's thread on every corner and every drag
    step. Here the grid is judged at once with numpy, segment by segment: the inside test is the same float64
    operations in the same order (bit-identical), and the distances are within an ulp of ``math.hypot``'s, so the few
    points within 1e-9 of the best are measured again with :func:`_coast_distance` itself and the first strict
    maximum in the old x-then-z order wins, as it did. Fenced against the old loop in ``test_world_sketch.py``."""
    import numpy as np
    xs, zs = [p[0] for p in ring], [p[1] for p in ring]
    gx, x = [], math.floor(min(xs) / 2.0) * 2.0 + 1.0    # the grid as the old loop stepped it (accumulated)
    while x < max(xs):
        gx.append(x)
        x += 2.0
    gz, z = [], math.floor(min(zs) / 2.0) * 2.0 + 1.0
    while z < max(zs):
        gz.append(z)
        z += 2.0
    if not gx or not gz:
        return None
    px = np.repeat(np.asarray(gx, dtype=np.float64), len(gz))       # x-major: for x, for z
    pz = np.tile(np.asarray(gz, dtype=np.float64), len(gx))
    n = len(ring)
    inside = np.zeros(px.shape, dtype=bool)
    for i in range(n):
        (ax, az), (bx, bz) = ring[i], ring[(i + 1) % n]
        if az == bz:
            continue                                     # (no point has (az > pz) != (bz > pz): the old test skips)
        crosses = (az > pz) != (bz > pz)
        inside ^= crosses & (px < ax + (pz - az) / (bz - az) * (bx - ax))
    if not inside.any():
        return None
    qx, qz = px[inside], pz[inside]
    best = np.full(qx.shape, np.inf)
    for i in range(n):
        (ax, az), (bx, bz) = ring[i], ring[(i + 1) % n]
        ex, ez = bx - ax, bz - az
        L2 = ex * ex + ez * ez
        t = np.zeros(qx.shape) if L2 <= 0 else np.clip(((qx - ax) * ex + (qz - az) * ez) / L2, 0.0, 1.0)
        np.minimum(best, np.hypot(qx - ax - t * ex, qz - az - t * ez), out=best)
    near = np.flatnonzero(best >= best.max() - 1e-9)     # (in grid order: x-major, as the old loop walked it)
    win = None
    for k in near:
        d = _coast_distance(float(qx[k]), float(qz[k]), ring)
        if win is None or d > win[0]:
            win = (d, float(qx[k]), float(qz[k]))
    return (win[1], win[2])


def rounded(points, *, per_span: int = 24) -> list:
    """The closed centripetal Catmull-Rom curve through ``points``, ``per_span`` samples a corner."""
    P = [tuple(map(float, p)) for p in points]
    n = len(P)
    out = []
    for i in range(n):
        p0, p1, p2, p3 = P[i - 1], P[i], P[(i + 1) % n], P[(i + 2) % n]
        t0 = 0.0
        t1 = t0 + math.sqrt(math.dist(p0, p1)) or 1e-6
        t2 = t1 + (math.sqrt(math.dist(p1, p2)) or 1e-6)
        t3 = t2 + (math.sqrt(math.dist(p2, p3)) or 1e-6)
        for k in range(per_span):
            t = t1 + (t2 - t1) * k / per_span

            def lerp(a, b, ta, tb):
                w = (t - ta) / (tb - ta)
                return (a[0] + (b[0] - a[0]) * w, a[1] + (b[1] - a[1]) * w)
            a1, a2_, a3 = lerp(p0, p1, t0, t1), lerp(p1, p2, t1, t2), lerp(p2, p3, t2, t3)
            b1, b2 = lerp(a1, a2_, t0, t2), lerp(a2_, a3, t1, t3)
            out.append(lerp(b1, b2, t1, t2))
    return out


def resampled(curve, spacing: float = SPACING) -> list:
    """``curve`` (closed) walked at an even step near ``spacing``: ``round(perimeter / spacing)`` points."""
    n = len(curve)
    seg = [math.dist(curve[i], curve[(i + 1) % n]) for i in range(n)]
    total = sum(seg)
    m = max(12, int(round(total / spacing)))
    out, i, acc = [], 0, 0.0
    for k in range(m):
        target = total * k / m
        while i < n - 1 and acc + seg[i] <= target:
            acc += seg[i]
            i += 1
        t = 0.0 if seg[i] <= 1e-12 else (target - acc) / seg[i]
        a, b = curve[i], curve[(i + 1) % n]
        out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


def dress(points, *, seed: float = 0.0, spacing: float = SPACING, undulation: float = 1.0,
          ripple: float = 1.0) -> list:
    """The coast ring for a sketch: ``[(x, z), ...]``, counter-clockwise, for ``build_landmass(outline=)`` (module
    docstring). ``undulation`` and ``ripple`` scale the two bands (1.0 = the blob mints' own); deterministic per
    ``seed``. Raises :class:`SketchRefused` for a sketch with too few or too many corners."""
    pts = [tuple(map(float, p)) for p in points]
    if not MIN_POINTS <= len(pts) <= MAX_POINTS:
        raise SketchRefused(f"a sketch has {MIN_POINTS} to {MAX_POINTS} corners, not {len(pts)}", pts[:1])
    for i, p in enumerate(pts):
        if math.dist(p, pts[(i + 1) % len(pts)]) < 1.0:
            raise SketchRefused(f"corners {i + 1} and {(i + 1) % len(pts) + 1} stand on one spot", [p])
    if area2(pts) < 0:
        pts = pts[::-1]                                  # one winding: the same corners draw the same coast
        pts = pts[-1:] + pts[:-1]                        # ...starting from the same first corner
    base = resampled(rounded(pts), spacing)
    n = len(base)
    step = [math.dist(base[i], base[(i + 1) % n]) for i in range(n)]
    perim = sum(step)
    waves = []
    for k, (lam, amp) in enumerate(UNDULATION):
        m = max(2, int(round(perim / lam)))
        waves.append((m, undulation * amp * (0.45 + 0.55 * _hash01(seed, 3 * k)), 2 * math.pi * _hash01(seed, 3 * k + 1)))
    for k, (lam, amp) in enumerate(RIPPLE):
        m = max(3, int(round(perim / lam)))
        waves.append((m, ripple * amp * (0.5 + 0.5 * _hash01(seed, 40 + 5 * k)),
                      2 * math.pi * _hash01(seed, 41 + 5 * k)))
    out, s = [], 0.0
    for i in range(n):
        (ax, az), (bx, bz) = base[i - 1], base[(i + 1) % n]
        tx, tz = bx - ax, bz - az
        L = math.hypot(tx, tz) or 1.0
        nx, nz = tz / L, -tx / L                         # the outward normal of a counter-clockwise ring
        u = 2 * math.pi * s / perim
        d = sum(a * math.sin(m * u + ph) for m, a, ph in waves)
        out.append((base[i][0] + d * nx, base[i][1] + d * nz))
        s += step[i]
    return _capes(out)


def _vertex_turn(ring, i) -> float:
    n = len(ring)
    p0, p1, p2 = ring[i - 1], ring[i], ring[(i + 1) % n]
    a1 = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    a2 = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
    return math.degrees(abs((a2 - a1 + math.pi) % (2 * math.pi) - math.pi))


def _capes(ring, *, cap: float = TIP_TURN, passes: int = 60) -> list:
    """Round every tip the wall cannot follow. Where the outline doubles back (a crescent's horn, a spit's end) one
    ring vertex turns 110 degrees or more, and the wall's crest -- the ring moved 1u inward along each vertex's
    normal -- crosses itself there: the mint then leaves a one-triangle hole in the grass and its closed-surface
    gate refuses the island. A vertex turning more than ``cap`` and its two neighbours are relaxed toward their
    neighbours' mean until none does: the spike becomes a small rounded cape, as stock headlands end. The rest of
    the coast does not move."""
    ring = list(ring)
    n = len(ring)
    for _ in range(passes):
        sharp = [i for i in range(n) if _vertex_turn(ring, i) > cap]
        if not sharp:
            break
        touch = sorted({(i + d) % n for i in sharp for d in (-1, 0, 1)})
        new = {i: ((ring[i - 1][0] + 2 * ring[i][0] + ring[(i + 1) % n][0]) / 4.0,
                   (ring[i - 1][1] + 2 * ring[i][1] + ring[(i + 1) % n][1]) / 4.0) for i in touch}
        for i, p in new.items():
            ring[i] = p
    return ring


def fill(ring) -> list:
    """The ring's inside as triangles, ``[(i, j, k), ...]`` indices into ``ring``: ear clipping, for a simple ring
    of either winding (the editor's ghost: a fan from the middle spills across a crescent's bay). A ring it cannot
    finish (one that crosses itself) returns the ears it found."""
    n = len(ring)
    if n < 3:
        return []
    idx = list(range(n)) if area2(ring) > 0 else list(range(n - 1, -1, -1))

    def cross(o, a, b):
        return (ring[a][0] - ring[o][0]) * (ring[b][1] - ring[o][1]) - (ring[a][1] - ring[o][1]) * (ring[b][0] - ring[o][0])
    out = []
    guard = 0
    while len(idx) > 3 and guard < 4 * n:
        m = len(idx)
        clipped = False
        for q in range(m):
            a, b, c = idx[q - 1], idx[q], idx[(q + 1) % m]
            if cross(a, b, c) <= 1e-12:                  # a reflex (or flat) corner is no ear
                continue
            ax, az = ring[a]
            bx, bz = ring[b]
            cx, cz = ring[c]
            lo_x, hi_x, lo_z, hi_z = min(ax, bx, cx), max(ax, bx, cx), min(az, bz, cz), max(az, bz, cz)
            for p in idx:
                if p in (a, b, c):
                    continue
                px, pz = ring[p]
                if not (lo_x <= px <= hi_x and lo_z <= pz <= hi_z):
                    continue
                if cross(a, b, p) >= 0 and cross(b, c, p) >= 0 and cross(c, a, p) >= 0:
                    break                                # another corner stands in the ear
            else:
                out.append((a, b, c))
                del idx[q]
                clipped = True
                break
        if not clipped:
            break
        guard += 1
    if len(idx) == 3:
        out.append(tuple(idx))
    return out


def _crossings(ring) -> list:
    """Points where the closed ring crosses itself (a grid-binned segment test)."""
    n = len(ring)
    cell = 8.0
    bins = {}
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        for gx in range(int(math.floor(min(a[0], b[0]) / cell)), int(math.floor(max(a[0], b[0]) / cell)) + 1):
            for gz in range(int(math.floor(min(a[1], b[1]) / cell)), int(math.floor(max(a[1], b[1]) / cell)) + 1):
                bins.setdefault((gx, gz), []).append(i)

    def orient(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    hits, seen = [], set()
    for idx in bins.values():
        for ai in range(len(idx)):
            for bi in range(ai + 1, len(idx)):
                i, j = idx[ai], idx[bi]
                if (i, j) in seen or abs(i - j) in (0, 1, n - 1):
                    continue
                seen.add((i, j))
                p, q, r, s = ring[i], ring[(i + 1) % n], ring[j], ring[(j + 1) % n]
                if orient(p, q, r) * orient(p, q, s) < 0 and orient(r, s, p) * orient(r, s, q) < 0:
                    hits.append(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2))
    return hits


def narrows(ring, *, width: float = 6.0) -> list:
    """Points where two stretches of coast that are far apart ALONG the coast come within ``width`` of each other: a
    neck too thin to hold ground between its two walls (the wall alone runs 1u in from each side)."""
    n = len(ring)
    cell = width
    bins = {}
    for i, (x, z) in enumerate(ring):
        bins.setdefault((math.floor(x / cell), math.floor(z / cell)), []).append(i)
    seg = [math.dist(ring[i], ring[(i + 1) % n]) for i in range(n)]
    cum = [0.0]
    for v in seg[:-1]:
        cum.append(cum[-1] + v)
    perim = sum(seg)
    out = []
    for (gx, gz), idx in bins.items():
        for i in idx:
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for j in bins.get((gx + dx, gz + dz), ()):
                        if j <= i:
                            continue
                        along = abs(cum[j] - cum[i])
                        along = min(along, perim - along)
                        if along > 4.0 * width and math.dist(ring[i], ring[j]) < width:
                            out.append(((ring[i][0] + ring[j][0]) / 2, (ring[i][1] + ring[j][1]) / 2))
    return out


def span(ring) -> float:
    """The ring's width or depth, whichever is greater (world units)."""
    xs, zs = [p[0] for p in ring], [p[1] for p in ring]
    return max(max(xs) - min(xs), max(zs) - min(zs))


def check(ring) -> dict:
    """The cheap laws for a dressed ring: ``{"ok", "why", "where", "shape"}``. The shape entry is the gate's own
    measurement (``mesh.outline_shape_stats``)."""
    from . import mesh as M
    ring = [tuple(map(float, p)) for p in ring]

    def refuse(why, where=(), shape=None):
        return {"ok": False, "why": why, "where": [tuple(w) for w in where][:24], "shape": shape}
    if span(ring) > MAX_SPAN:
        return refuse(f"it spans more than {MAX_SPAN:g}u: mint a landmass that size as several islands")
    cross = _crossings(ring)
    if cross:
        return refuse("the coast crosses itself: move a corner so the outline does not fold over", cross)
    shape = M.outline_shape_stats(ring)
    if shape["perimeter"] < MIN_PERIMETER:
        return refuse(f"it is too small to hold ground (a coast of {shape['perimeter']:.0f}u; the smallest island "
                      f"runs about {MIN_PERIMETER:g}u round)", ring[:1], shape)
    thin = narrows(ring)
    if thin:
        return refuse("two stretches of coast run too close together to hold ground between them: widen the neck",
                      thin, shape)
    from .island import _inset_ring
    try:
        fold = _crossings(_inset_ring(ring, RIM_RUN))    # the wall's crest: the mint's own inset
    except ValueError as e:
        return refuse(str(e), (), shape)
    if fold:
        return refuse("a tip is too sharp for the cliff wall to follow (its crest would cross itself): round the "
                      "tip off or widen it", fold, shape)
    if shape["max_turn"] >= MAX_TURN:
        return refuse(f"a corner turns {shape['max_turn']:.0f} degrees (stock coasts stay under {MAX_TURN:g}): "
                      "open it out", _sharpest(ring), shape)
    if shape["acute"] > ACUTE_MAX:
        return refuse(f"too many sharp corners ({shape['acute'] * 100:.0f}% of the coast turns 80 degrees or more; "
                      f"stock keeps it under {ACUTE_MAX * 100:.0f}%): space the corners out", _sharpest(ring), shape)
    if not MED_TURN[0] <= shape["med_turn"] <= MED_TURN[1]:
        side = "too straight" if shape["med_turn"] < MED_TURN[0] else "too crumpled"
        return refuse(f"the coast is {side} for a stock coastline (it turns a median {shape['med_turn']:.1f} degrees "
                      f"per 8u; stock runs {MED_TURN[0]:g} to {MED_TURN[1]:g})", (), shape)
    return {"ok": True, "why": "", "where": [], "shape": shape}


def _sharpest(ring, k: int = 4) -> list:
    n = len(ring)
    turns = []
    for i in range(n):
        p0, p1, p2 = ring[i - 3], ring[i], ring[(i + 3) % n]
        a1 = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
        a2 = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
        turns.append((abs((a2 - a1 + math.pi) % (2 * math.pi) - math.pi), ring[i]))
    return [p for _t, p in sorted(turns, reverse=True)[:k]]

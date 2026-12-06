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


# ------------------------------------------------------------------------------------------- coast edits (rung C38)
#
# A COAST EDIT shapes one stretch of a minted island's coast, on either kind of island (a drawn coast's dressed ring
# or a rolled blob's): the ring point nearest a picked (x, z), and the ring either side of it over an along-shore
# span WIDTH, move along the coast's outward normals by DEPTH * cos^2(pi t / WIDTH), t the along-shore distance from
# the picked point. THE ZERO-END-SLOPE DISPLACEMENT LAW (the coast-morph pillar's BOW v2): the profile is the whole
# DEPTH at the point and leaves the coast at both ends of the span with zero slope, so the stretch blends into the
# coast either side with no kink; every point outside the span stays exactly where it was. DEPTH > 0 pushes the coast
# out to sea, < 0 pulls it in. Edits apply in order, each to the ring the one before it left.
#
# The laws an edit answers here are the cheap ones (:func:`check`'s: a coast that crosses itself, a neck too thin, a
# tip the wall cannot follow, the shape gate), judged on what the edit CHANGED -- a rolled blob's ring was never held
# to :func:`check`, so a finding the unedited ring already had is not the edit's. The mint's own gates judge the rest
# (``island.build_landmass(coast_edits=)``, which also keeps the rest of the island exactly as it was).

#: how far a coast edit's point may stand from this island's coast (u): farther, it names no stretch of it
EDIT_REACH = 6.0
#: THE LAWFUL RANGES, measured (studies/overworld-editor/perf/coast_edit_identity.py sweep: the ring laws over 17952
#: edits -- 11 widths x 17 depths at 8 points round 12 islands, rolled blobs r24 to r88 of one to three lobes and
#: drawn coasts to a 600u C -- then 1408 full mints of a sample): the widest band of depths in which at least three
#: edits in four mint clean AT EVERY WIDTH in range. Width 12 fails it (61% at -10); depth -12 at width 16 (65%) and
#: +16 (72%) fail it. In range 93% of blob edits and 92% of drawn-coast edits mint clean; every refusal there is one of
#: the ring laws below, said before any mint (the sweep's one mint-gate refusal after them, a cracked weld, was at +16).
#: The width tops out at 120 though 160 still mints: past it a stretch is most of a small island's coast (r24 runs
#: about 150u round) -- that is reshaping the island, not a stretch of its coast.
#: the along-shore span one edit may shape (u)
EDIT_WIDTH = (16.0, 120.0)
#: how far one edit may move the coast (u, signed: + out to sea, - in)
EDIT_DEPTH = (-10.0, 12.0)
#: a smaller move is no edit (the mint's lattice snap alone moves the crest 0.15u)
EDIT_MIN_DEPTH = 0.5
#: the island's centre must stay this far inside its edited coast (the wall runs 1u in; the centre grounds on grass)
CENTRE_CLEAR = 2.0


class CoastEditRefused(ValueError):
    """A coast edit the island cannot take. ``where`` holds the world ``(x, z)`` points to mark."""

    gate = "coast-edit"

    def __init__(self, msg, where=()):
        super().__init__(msg)
        self.where = [tuple(map(float, w)) for w in where]


def parse_coast_edit(text: str) -> tuple:
    """``"X,Z:WIDTH:DEPTH"`` as ``(x, z, width, depth)`` floats; raises ``ValueError`` in plain words."""
    parts = str(text).strip().split(":")
    try:
        if len(parts) != 3:
            raise ValueError
        x, z = (float(v) for v in parts[0].split(","))
        w, d = float(parts[1]), float(parts[2])
    except ValueError:
        raise ValueError(f"a coast edit is X,Z:WIDTH:DEPTH (a point on the coast, the stretch's width and how far to "
                         f"push it out, negative to pull it in, all in world units), not {text!r}") from None
    if not all(math.isfinite(v) for v in (x, z, w, d)):
        raise ValueError(f"a coast edit's numbers must be finite, not {text!r}")
    return (x, z, w, d)


def fmt_coast_edit(edit) -> str:
    """A coast edit as the command spells it (:func:`parse_coast_edit`'s inverse; each number at most 0.1u)."""
    def num(v):
        v = round(float(v), 1)
        return str(int(v)) if v == int(v) else f"{v:.1f}"
    x, z, w, d = edit
    return f"{num(x)},{num(z)}:{num(w)}:{num(d)}"


def edit_profile(t: float, width: float, depth: float) -> float:
    """How far the coast moves ``t`` along the shore from an edit's point: ``depth * cos^2(pi t / width)`` inside the
    span (``|t| < width / 2``), else exactly 0. Its slope is 0 at the point and at both ends."""
    if abs(t) >= width / 2.0:
        return 0.0
    return depth * math.cos(math.pi * t / width) ** 2


def outward_normals(ring, along: float = 0.0) -> list:
    """Each ring vertex's outward unit normal, for either winding: the normal of the chord between the two points
    ``along`` u either side of it round the coast (0: its two neighbours, ``dress``' own normal). A coast edit reads it
    at a quarter of its width: a vertex's own normal turns sharply at a blob's corner dent, and normals that converge
    there fold the edited coast over itself (measured: 279 of 3168 blob edits and 404 of 2640 drawn-coast edits
    crossed with vertex normals, 6 and 58 read at a quarter width)."""
    n = len(ring)
    sgn = 1.0 if area2(ring) > 0 else -1.0
    out = []
    for i in range(n):
        if along > 0.0:
            (ax, az), (bx, bz) = _along(ring, i, -along), _along(ring, i, along)
        else:
            (ax, az), (bx, bz) = ring[i - 1], ring[(i + 1) % n]
        tx, tz = bx - ax, bz - az
        L = math.hypot(tx, tz) or 1.0
        out.append((sgn * tz / L, -sgn * tx / L))
    return out


def _along(ring, k: int, s: float):
    """The point ``s`` u (signed) round the coast from vertex ``k``."""
    n = len(ring)
    step = 1 if s >= 0 else -1
    s = abs(s)
    cur = k
    for _ in range(n):
        nxt = (cur + step) % n
        L = math.dist(ring[cur], ring[nxt])
        if s <= L:
            t = s / L if L > 0 else 0.0
            return (ring[cur][0] + t * (ring[nxt][0] - ring[cur][0]), ring[cur][1] + t * (ring[nxt][1] - ring[cur][1]))
        s -= L
        cur = nxt
    return ring[cur]


def nearest_vertex(ring, x: float, z: float) -> int:
    """The index of the ring vertex nearest ``(x, z)`` (the first on a tie)."""
    best, bi = None, 0
    for i, (px, pz) in enumerate(ring):
        d = (px - x) ** 2 + (pz - z) ** 2
        if best is None or d < best:
            best, bi = d, i
    return bi


def _wrapped_to(ring, x: float) -> float:
    """``x`` moved by whole world widths (1536u) to stand nearest the ring's middle: a point given across the seam
    names the same coast."""
    mid = sum(p[0] for p in ring) / len(ring)
    return mid + ((x - mid + 768.0) % 1536.0 - 768.0)


def edit_span(ring, i0: int, width: float) -> dict:
    """``{index: t}``: every ring vertex strictly within ``width / 2`` along the shore of vertex ``i0`` (``t`` signed,
    forward along the ring positive). Raises :class:`CoastEditRefused` when the span reaches all round the coast."""
    n = len(ring)
    half = width / 2.0
    out = {i0: 0.0}
    for step in (1, -1):
        k, s = i0, 0.0
        while True:
            k2 = (k + step) % n
            s += math.dist(ring[k], ring[k2])
            if s >= half:
                break
            if k2 in out:
                raise CoastEditRefused(f"a stretch {width:g}u wide reaches all round this island's coast "
                                       f"({perimeter(ring):.0f}u): make it narrower", [ring[i0]])
            out[k2] = step * s
            k = k2
    return out


def perimeter(ring) -> float:
    n = len(ring)
    return sum(math.dist(ring[i], ring[(i + 1) % n]) for i in range(n))


def _shape_bits(ring) -> list:
    """The shape gate's failures for ``ring`` in plain words (``island.verify_landmass``' bounds), [] when it passes."""
    from . import mesh as M
    st = M.outline_shape_stats(ring)
    bits = []
    if st["med_turn"] < MED_TURN[0]:
        bits.append(f"too straight (a median turn of {st['med_turn']:.1f} degrees per 8u; stock runs "
                    f"{MED_TURN[0]:g} to {MED_TURN[1]:g})")
    elif st["med_turn"] > MED_TURN[1]:
        bits.append(f"too crumpled (a median turn of {st['med_turn']:.1f} degrees per 8u; stock runs "
                    f"{MED_TURN[0]:g} to {MED_TURN[1]:g})")
    if st["max_turn"] >= MAX_TURN:
        bits.append(f"a corner turns {st['max_turn']:.0f} degrees (stock coasts stay under {MAX_TURN:g})")
    if st["acute"] > ACUTE_MAX:
        bits.append(f"{st['acute'] * 100:.0f}% of it turns 80 degrees or more (stock keeps that under "
                    f"{ACUTE_MAX * 100:.0f}%)")
    return bits


def blob_crest(ring, radii, center, weight, rim_run: float = RIM_RUN) -> list:
    """A rolled blob's crest under coast edits: ``[(x, z), ...]``, one per coast point. Where ``weight`` is 0 (no edit
    reached the point) it is the blob's own: the point moved ``rim_run`` toward the centre, ``island.build_landmass``'
    float for float. Where an edit reached, the inward direction turns from the centre toward the coast's own inward
    normal (a drawn coast's crest rule) by the edit's weight (its profile: 1 at its point, 0 at its ends): a blob's
    radial crest slides along any stretch of coast that runs toward the centre and stands the wall near vertical --
    the flank of a pushed-out headland, a corner dent an edit deepens (measured: 683 of 3168 blob edits refused for a
    steep wall with the radial crest kept)."""
    cx, cz = center
    out = []
    inset = None
    for k, ((ox, oz), r) in enumerate(zip(ring, radii)):
        w = weight[k]
        if w == 0.0:
            ux, uz = (ox - cx) / r, (oz - cz) / r
            out.append((cx + ux * (r - rim_run), cz + uz * (r - rim_run)))
            continue
        if inset is None:
            from .island import _inset_ring
            inset = _inset_ring(ring, 1.0)
        nx, nz = inset[k][0] - ox, inset[k][1] - oz       # the coast's inward unit normal
        ux, uz = (cx - ox) / r, (cz - oz) / r             # toward the centre
        dx, dz = (1.0 - w) * ux + w * nx, (1.0 - w) * uz + w * nz
        L = math.hypot(dx, dz)
        if L < 1e-9:
            dx, dz, L = nx, nz, 1.0
        out.append((ox + rim_run * dx / L, oz + rim_run * dz / L))
    return out


def _findings(ring, *, radii=None, center=None, weight=None, land_height: float = 3.2,
              rim_run: float = RIM_RUN) -> dict:
    """The cheap laws' marks for a ring, by law: ``{law: set of (x, z)}``; the shape gate as ``{"shape": [bits]}``.
    A blob (``radii``) is judged on its own crest (:func:`blob_crest`, ``weight`` the edits' reach), ``rim_run`` in
    from its coast as the island's mint stands it."""
    out = {"cross": set(_crossings(ring)), "neck": set(narrows(ring))}
    if radii is None:
        from .island import _inset_ring
        try:
            out["tip"] = set(_crossings(_inset_ring(ring, rim_run)))
        except ValueError:
            out["tip"] = {("fold", 0.0)}
    else:
        from .island import steep_wall_points
        try:
            crest = blob_crest(ring, radii, center, weight or [0.0] * len(ring), rim_run=rim_run)
        except ValueError:
            out["tip"] = {("fold", 0.0)}
        else:
            out["tip"] = set(_crossings(crest))
            out["steep"] = set(steep_wall_points(ring, rim=crest, land_height=land_height))
    out["shape"] = _shape_bits(ring)
    return out


#: a coast edit's direction is the coast's normal read this fraction of its width either side of each point
EDIT_NORMAL_ALONG = 0.25


def coast_edit(ring, edit, *, radii=None, center=None, weight=None, land_height: float = 3.2,
               rim_run: float = RIM_RUN, index: int = 1) -> dict:
    """One coast edit on ``ring`` (``[(x, z), ...]``, the island's dressed coast): ``{"ring", "radii", "weight",
    "moved", "picked"}`` -- the edited ring; a rolled blob's radii (``radii``: each point's distance from ``center``,
    the moved ones re-measured; None for a drawn coast) and its crest weights (``weight``, :func:`blob_crest`: each
    point the edit reached takes the larger of its old weight and the edit's profile); ``moved`` ``{index:
    displacement}``; ``picked`` the coast point the edit's point named.

    Refuses (:class:`CoastEditRefused`, in plain words, the edit's point marked) a point too far from this coast, a
    width or depth outside the measured ranges, and an edited ring the cheap laws refuse where the unedited one passed
    them (a coast that crosses itself, a neck too thin, a tip the cliff wall cannot follow, the shape gate; on a blob
    also a wall too steep, judged on its crest ``rim_run`` in from its coast, as its mint stands it)."""
    ring = [tuple(map(float, p)) for p in ring]
    x, z, width, depth = (float(v) for v in edit)
    if not all(math.isfinite(v) for v in (x, z, width, depth)):
        # (a recipe row reaches here without parse_coast_edit: TOML reads nan and inf as numbers)
        raise CoastEditRefused(f"coast edit {index}: a coast edit's numbers must be finite, not "
                               f"{', '.join(f'{v:g}' for v in (x, z, width, depth))}")
    tag = f"coast edit {index} at {x:.1f}, {z:.1f}"       # the point as given: the words name what the user wrote
    x = _wrapped_to(ring, x)
    mark = [(x, z)]
    if not EDIT_WIDTH[0] <= width <= EDIT_WIDTH[1]:
        raise CoastEditRefused(f"{tag}: a stretch {width:g}u wide is outside what an edit can shape "
                               f"({EDIT_WIDTH[0]:g} to {EDIT_WIDTH[1]:g}u)", mark)
    if abs(depth) < EDIT_MIN_DEPTH:
        raise CoastEditRefused(f"{tag}: a move of {depth:g}u is too small to see (at least {EDIT_MIN_DEPTH:g}u, "
                               "positive to push the coast out, negative to pull it in)", mark)
    if not EDIT_DEPTH[0] <= depth <= EDIT_DEPTH[1]:
        raise CoastEditRefused(f"{tag}: a move of {depth:+g}u is outside what an edit can make (pull in at most "
                               f"{-EDIT_DEPTH[0]:g}u, push out at most {EDIT_DEPTH[1]:g}u)", mark)
    off = _coast_distance(x, z, ring)
    if off > EDIT_REACH:
        raise CoastEditRefused(f"{tag}: the point is {off:.0f}u from this island's coast (pick it on the coast, "
                               f"within {EDIT_REACH:g}u)", mark)
    i0 = nearest_vertex(ring, x, z)
    along = edit_span(ring, i0, width)
    nrm = outward_normals(ring, along=EDIT_NORMAL_ALONG * width)
    out = list(ring)
    moved, reach = {}, {}
    for k, t in along.items():
        d = edit_profile(t, width, depth)
        if d != 0.0:
            out[k] = (ring[k][0] + d * nrm[k][0], ring[k][1] + d * nrm[k][1])
            moved[k] = d
            reach[k] = d / depth                         # the profile's own weight, 0 to 1
    radii2 = weight2 = None
    if radii is not None:
        weight = list(weight or [0.0] * len(ring))
        radii2, weight2 = list(radii), list(weight)
        for k in moved:
            radii2[k] = math.hypot(out[k][0] - center[0], out[k][1] - center[1])
            weight2[k] = max(weight2[k], reach[k])
    before = _findings(ring, radii=radii, center=center, weight=weight, land_height=land_height, rim_run=rim_run)
    after = _findings(out, radii=radii2, center=center, weight=weight2, land_height=land_height, rim_run=rim_run)
    words = {"cross": "makes the coast cross itself",
             "neck": "brings two stretches of coast too close together to hold ground between them",
             "tip": "makes a tip too sharp for the cliff wall to follow (its crest would cross itself)",
             "steep": "stands the cliff wall too steep"}
    for law in ("cross", "neck", "tip", "steep"):
        new = sorted(after.get(law, set()) - before.get(law, set()), key=repr)
        if new:
            where = [p for p in new if isinstance(p[0], float)] or mark
            raise CoastEditRefused(f"{tag} {words[law]}: make it shallower or wider", where)
    if after["shape"] and not before["shape"]:
        raise CoastEditRefused(f"{tag} puts the coastline off stock's shape language: " + ", ".join(after["shape"])
                               + ": make it shallower or wider", mark)
    if perimeter(out) < MIN_PERIMETER <= perimeter(ring):
        raise CoastEditRefused(f"{tag} leaves too little coast to hold ground", mark)
    if span(out) > MAX_SPAN >= span(ring):
        raise CoastEditRefused(f"{tag} makes the island wider than {MAX_SPAN:g}u", mark)
    # the island keeps its centre (the point its mint grounds on, the debug menu's teleport): an edit may not take
    # that ground (measured: 9 of 1292 sweep edits that passed every law above pulled a crescent's bay over it)
    if center is not None and _inside(center[0], center[1], ring) and (
            not _inside(center[0], center[1], out) or _coast_distance(center[0], center[1], out) < CENTRE_CLEAR):
        raise CoastEditRefused(f"{tag} takes the ground the island is centred on ({center[0]:g}, {center[1]:g}): "
                               "edit another stretch, or pull it in less", [tuple(center)])
    return {"ring": out, "radii": radii2, "weight": weight2, "moved": moved, "picked": ring[i0]}


def apply_coast_edits(ring, edits, *, radii=None, center=None, land_height: float = 3.2,
                      rim_run: float = RIM_RUN) -> dict:
    """Every edit in ``edits`` (``[(x, z, width, depth), ...]``) in order, each on the ring the one before it left:
    ``{"ring", "radii", "crest", "moved", "moved_by", "edits"}`` -- ``crest`` a rolled blob's crest at every point an
    edit reached (:func:`blob_crest`, ``rim_run`` in from the coast as the island's own wall stands; None for a drawn
    coast, whose crest the mint insets from the ring itself), ``moved`` the indices of every point any edit moved,
    ``moved_by`` each edit's own (a list of sets, in order), ``edits`` one record per edit (its point, the coast
    point it picked, how many points it moved and how far at most). Raises
    :class:`CoastEditRefused` at the first edit the island cannot take -- among them one whose stretch, with the
    stretches before it, leaves no point of the coast where it was (an edit shapes a stretch of a coast, not all of
    it: the rest of the island is kept against what the edits did not move)."""
    ring = [tuple(map(float, p)) for p in ring]
    radii = None if radii is None else list(radii)
    weight = None if radii is None else [0.0] * len(ring)
    moved, moved_by, recs = set(), [], []
    for n, e in enumerate(edits, 1):
        if len(e) != 4:
            raise CoastEditRefused(f"coast edit {n} is not X,Z:WIDTH:DEPTH: {e!r}")
        r = coast_edit(ring, e, radii=radii, center=center, weight=weight, land_height=land_height, rim_run=rim_run,
                       index=n)
        recs.append({"at": [float(e[0]), float(e[1])], "width": float(e[2]), "depth": float(e[3]),
                     "picked": [round(v, 3) for v in r["picked"]], "points": len(r["moved"]),
                     "most": round(max(abs(v) for v in r["moved"].values()), 3) if r["moved"] else 0.0})
        ring, radii, weight = r["ring"], r["radii"], r["weight"]
        moved |= set(r["moved"])
        moved_by.append(set(r["moved"]))
        if len(moved) >= len(ring):
            raise CoastEditRefused(f"coast edit {n} at {float(e[0]):.1f}, {float(e[1]):.1f}"
                                   + {1: " reaches", 2: " and the edit before it reach"}.get(
                                       n, " and the edits before it reach")
                                   + f" all round this island's coast ({perimeter(ring):.0f}u): leave some of it as "
                                   "it was -- make the stretches narrower", [r["picked"]])
    crest = None
    if radii is not None:
        full = blob_crest(ring, radii, center, weight, rim_run=rim_run)
        crest = {k: full[k] for k in range(len(ring)) if weight[k] > 0.0}
    return {"ring": ring, "radii": radii, "crest": crest, "moved": moved, "moved_by": moved_by, "edits": recs}

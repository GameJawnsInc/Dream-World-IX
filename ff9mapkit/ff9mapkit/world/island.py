"""Fully-SYNTHETIC overworld islands / landmasses -- the in-game-proven builder (2026-07-07), productized.

Composes everything the synth-island session proved, layer by layer:

* **Coastline**: :func:`ff9mapkit.world.mesh.blob_outline` -- FF9's measured shape language (gentle
  ~25u-radius curves + occasional corner dents), any radius, deterministic per seed.
* **Rock wall**: the faithful ~73 deg cliff profile (``rim_run`` 1.0 at ``land_height`` 3.2) textured by
  the measured rock-band rule -- U advances with GLOBAL along-shore arc-length (constant density, window-
  translated so the strip's sawtooth wrap lands on triangle boundaries, never mid-tri: the smear fix),
  V climbs the face.
* **Grass**: the real tile language from :mod:`ff9mapkit.world.grassland` -- lattice mains
  (quadrant+rotation, direction-aware bleed), verbatim meadow STAMPS, OPT-IN rolling RELIEF
  (a deterministic world-XZ value-noise height field, off by default -- see ``relief_amp``),
  position-welded smoothed normals.
* **Placement**: winding is enforced at emit and the build is gated by the offline engine simulator
  (:mod:`ff9mapkit.world.placement`) -- the old synth blob stranded the player 3x in-game because its top
  was wound down-facing; MISS anywhere in a cell is a stranding spot or an invisible vehicle wall.

**Multi-cell by construction**: the landmass is built as ONE watertight triangle soup in WORLD
coordinates, then every triangle is CLIPPED at the 64u block borders (the engine raycasts only the block
containing the query point -- a cross-border triangle is a collision hole) and partitioned into per-block
``Terrain`` overrides. Both halves of a straddling triangle share the same cut points, so watertightness
across borders holds by construction; the wall's arc-length U is global, so the rock band chains
seamlessly across cells. Each touched block also gets a hole-patched full-cell deep Sea4 plane
(:func:`ff9mapkit.world.mesh.fill_missing_grid_quads` -- the real (12,0) plane is missing one quad),
blanked Object/Sea1/2/3/5 parts, and a ``Donor.txt`` naming a Terrain-carrying donor for the s34 divert.

Needs the custom engine (s34 world overrides); a NEW block id needs a world re-entry to stream the
override. Full story: project memories ``project-ff9-overworld-coast-mosaic`` +
``project-ff9-overworld-placement-rules``.
"""
from __future__ import annotations

import collections
import dataclasses
import math
import random

from . import grassland as G
from . import placement as P

BLOCK = 64.0
GRID = 4.0
LAND_TOPO = 0
CLIFF_TOPO = 58
MAX_FLANK = 28.6                                         # measured lowland-grass slope p99 (= interior.MAX_FLANK);
#                                                         the OPT-IN relief ceiling -- ground tris must stay under it
ROCK_U = (0.699, 0.947)                                  # the measured grey-rock atlas band
ROCK_V = (0.923, 0.893)                                  # V: base -> top (the rock climbs the face)
ROCK_DENSITY = 0.0125                                    # texels/u along the shore (measured constant)
SEA_PLANE_SOURCE = (12, 0)                               # the game's only full-cell deep Sea4 plane
DEFAULT_DONOR = (0, 0)                                   # Uaho: a Terrain-carrying donor for the s34 divert
HIDDEN_PARTS = ("Object", "Sea1", "Sea2", "Sea3", "Sea5", "Beach1")
#: THE CELL-CLIPPED LIP (the lip-streak fix): a crest vertex this near a 4u lattice line is moved ONTO it (stock's
#: crease sits on the lattice lines: 1216 of 1540 disc-1 crest verts), and a grass clip point this near a lattice
#: corner onto the corner -- a vertex just off a line leaves a sliver cell piece. Crest CUTS are never moved: they
#: stay on the crest edge, so the wall keeps its own rock texture.
LATTICE_SNAP = 0.15
#: a cell-lip wall quad takes its o0-r1 diagonal when the o1-r0 one would lean under this |normal.y| (a kit wall
#: leans ~0.29; the engine's walk filter drops <= 0.1) and the other leans less
WALL_LEAN_FLOOR = 0.2
#: a JOIN segment's cuts (a crest edge ending at a stock-pinned column) sit this far landward along their own line,
#: so the chain into the column is not plan-collinear: river's open zip fans round the column over these very crest
#: points, and a collinear triple there is a plan-flat step it must route round -- it folded over the stock wall
#: (cluster C's G4). The cut stays exactly on its lattice line.
JOIN_CUT_DENT = 0.01
#: the lip's own mains stream: a cell-lip mint's NEW lip cells draw from ``mains_seed`` plus this
LIP_MAINS_SEED = 0x11F
#: THE PREFAB FRAME's relief seed is the island seed (x1000) salted with this, never the centre (PREFABS.md)
PREFAB_RELIEF_SALT = 0xF93
#: THE LIP T-JUNCTION guard (see ``box_ok`` in :func:`build_landmass`): on always. A name so its test can switch it
#: off and watch the open edges come back -- a guard nothing can break proves nothing.
LIP_T_GUARD = True
#: THE LATTICE-LINE T weld (:func:`_weld_lattice_ts`): on always; a name for the same reason.
LATTICE_T_WELD = True
#: per-family beach reference blocks (language pins AND the beach block's divert
#: donor -- both host Terrain+Sea1/2/4/5+Beach1 transforms, verified 2026-07-15)
BEACH_PINS = {"grass": (7, 17), "desert": (20, 5)}


# --------------------------------------------------------------------------- geometry helpers

def _delaunay(pts, keep_order: bool = True):
    """Bowyer-Watson in the XZ plane over ``[(x, z), ...]``; returns index triples.

    ``keep_order`` (the default) returns them in the order the original scan did, which every mint before C35 was
    built on; off, the same triangles come back sorted and the per-point scan that kept the order is skipped -- only
    a drawn coast past the pre-C35 cap asks for that (``sketch.ORDER_SPAN``): no recipe from before could hold one."""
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
        ax -= px; az -= pz; bx -= px; bz -= pz; cx -= px; cz -= pz
        det = ((ax*ax+az*az)*(bx*cz-cx*bz) - (bx*bx+bz*bz)*(ax*cz-cx*az) + (cx*cx+cz*cz)*(ax*bz-bx*az))
        o = (bx - ax) * (cz - az) - (bz - az) * (cx - ax)
        return det > 0 if o > 0 else det < 0

    # THE SAME TRIANGULATION, FAST (editor rung C35). The scan above every triangle per point was 93% of a large
    # drawn island's mint (a 600u C: 278 of 299 s, 282M incirc calls; quadratic in the island's area). The set of
    # BAD triangles is now found from candidates -- a grid of each triangle's circumcircle box, padded, plus the
    # triangles too big to grid (the super triangle's, slivers, a circle over 16 cells), always tested -- with the
    # same ``incirc``: a
    # triangle a point is inside the circumcircle of is in the cells that circle's box covers, so the set is the old
    # one exactly. Its ORDER is the old one too: the bad list is still the scan of ``tris`` in the set's own order,
    # now a C-level membership filter instead of a Python call per triangle, and every set operation runs as before
    # -- so the triangles come back in the same order, and every mint's bytes are unchanged (fenced against the old
    # scan in test_world_delaunay.py, order included).
    # THE BIG SET, AS COLUMNS: the triangles on the super triangle (one per hull edge: the whole coast ring) were 95%
    # of what was left, every one tested for every point; and while the lattice fills column by column, the long thin
    # triangles at its front spanned dozens of cells each. Both are tested at once with numpy: the same float64
    # operations in the same order as ``incirc``, so the same verdicts. Without numpy, the loop.
    # Past the pre-C35 cap (``keep_order=False``) the order is not kept: no scan, and the triangles come back sorted.
    span = max(maxx - minx, maxz - minz, 1.0)
    cell = max(8.0, span / 128.0)
    big_cells = 16                                       # a box over more cells than this joins the big set
    grid, big, where = {}, {}, {}
    try:
        import numpy as np
    except ImportError:                                  # numpy is optional for the kit
        np = None
    cols = np.zeros((6, 64)) if np is not None else None  # ax az bx bz cx cz of each big triangle, one column a slot
    alive = np.zeros(64, dtype=bool) if np is not None else None
    slot_tri, free = [None] * 64, list(range(63, -1, -1))

    def big_add(t):
        nonlocal cols, alive
        if cols is None:
            big[t] = None
            return
        if not free:
            m = len(slot_tri)
            cols = np.concatenate([cols, np.zeros((6, m))], axis=1)
            alive = np.concatenate([alive, np.zeros(m, dtype=bool)])
            slot_tri.extend([None] * m)
            free.extend(range(2 * m - 1, m - 1, -1))
        k = free.pop()
        (ax, az), (bx, bz), (cx, cz) = P_[t[0]], P_[t[1]], P_[t[2]]
        cols[:, k] = (ax, az, bx, bz, cx, cz)
        alive[k] = True
        slot_tri[k] = t
        big[t] = k

    def big_drop(t):
        k = big.pop(t)
        if cols is not None:
            alive[k] = False
            slot_tri[k] = None
            free.append(k)

    def big_hits(i):
        if cols is None:
            return [t for t in big if incirc(t[0], t[1], t[2], i)]
        px, pz = P_[i]
        ax, az, bx, bz, cx, cz = cols[0] - px, cols[1] - pz, cols[2] - px, cols[3] - pz, cols[4] - px, cols[5] - pz
        det = ((ax*ax+az*az)*(bx*cz-cx*bz) - (bx*bx+bz*bz)*(ax*cz-cx*az) + (cx*cx+cz*cz)*(ax*bz-bx*az))
        o = (bx - ax) * (cz - az) - (bz - az) * (cx - ax)
        return [slot_tri[k] for k in np.flatnonzero(np.where(o > 0, det > 0, det < 0) & alive)]

    def register(t):
        (ax, az), (bx, bz), (cx, cz) = P_[t[0]], P_[t[1]], P_[t[2]]
        dd = 2.0 * (ax * (bz - cz) + bx * (cz - az) + cx * (az - bz))
        if t[0] >= n or t[1] >= n or t[2] >= n or abs(dd) < 1e-12:
            big_add(t)
            where[t] = None
            return
        a2, b2, c2 = ax * ax + az * az, bx * bx + bz * bz, cx * cx + cz * cz
        ux = (a2 * (bz - cz) + b2 * (cz - az) + c2 * (az - bz)) / dd
        uz = (a2 * (cx - bx) + b2 * (ax - cx) + c2 * (bx - ax)) / dd
        r = math.hypot(ax - ux, az - uz)
        pad = 1e-6 * (r + abs(ux) + abs(uz)) + 1e-3      # far wider than incirc's own float error at this scale
        x0, x1 = int(math.floor((ux - r - pad) / cell)), int(math.floor((ux + r + pad) / cell))
        z0, z1 = int(math.floor((uz - r - pad) / cell)), int(math.floor((uz + r + pad) / cell))
        if (x1 - x0 + 1) * (z1 - z0 + 1) > big_cells:
            big_add(t)
            where[t] = None
            return
        keys = [(gx, gz) for gx in range(x0, x1 + 1) for gz in range(z0, z1 + 1)]
        for k in keys:
            grid.setdefault(k, set()).add(t)
        where[t] = keys

    def unregister(t):
        keys = where.pop(t)
        if keys is None:
            big_drop(t)
            return
        for k in keys:
            grid[k].discard(t)

    register((n, n + 1, n + 2))
    for i in range(n):
        px, pz = P_[i]
        cand = grid.get((int(math.floor(px / cell)), int(math.floor(pz / cell))), ())
        hits = {t for t in cand if incirc(t[0], t[1], t[2], i)}
        hits.update(big_hits(i))
        bad = list(filter(hits.__contains__, tris)) if keep_order else list(hits)   # the old scan's order
        ec = {}
        for t in bad:
            for e in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
                k = (min(e), max(e))
                ec[k] = ec.get(k, 0) + 1
        tris -= set(bad)
        for t in bad:
            unregister(t)
        for (a, b), c in ec.items():
            if c == 1:
                tris.add((a, b, i))
                register((a, b, i))
    return [t for t in (tris if keep_order else sorted(tris)) if all(v < n for v in t)]


def _seg_cross(p, q, r, s):
    """True PROPER crossing of XZ segments pq / rs (strict: shared endpoints and touches don't count)."""
    def orient(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    d1, d2 = orient(p, q, r), orient(p, q, s)
    d3, d4 = orient(r, s, p), orient(r, s, q)
    return d1 * d2 < 0 and d3 * d4 < 0


def _recover_ring_edges(xz, tri_idx, nring):
    """Constrained-edge recovery: force every rim ring edge ``(i, i+1 mod nring)`` to be an edge of the
    triangulation (Sloan-style diagonal flips). The Delaunay is UNCONSTRAINED -- at a concave corner
    dent it may legally pick the OTHER diagonal of the quad spanning the notch; the centroid keep-filter
    then drops both cover triangles, and the face between the wall top and the grass ships MISSING (the
    seed-42 one-triangle grass hole, in-game 2026-07-13). Returns ``(tris, flips)``; with ``flips == 0``
    the input list is returned UNTOUCHED, so every already-proven mint (island E, the world-forest /
    world-hill byte-identity baseline) rebuilds bit-identically."""
    def edge_map(tris):
        em = collections.defaultdict(list)
        for t in tris:
            for e in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
                em[(min(e), max(e))].append(t)
        return em

    work, flips = None, 0                                # copy lazily: no flips -> tri_idx untouched
    em = edge_map(tri_idx)
    for i in range(nring):
        a, b = i, (i + 1) % nring
        want = (min(a, b), max(a, b))
        guard = 0
        while want not in em:
            guard += 1
            if guard > 4 * len(tri_idx) + 16:
                raise ValueError(f"ring edge {a}-{b} at {xz[a]}-{xz[b]} unrecoverable (flip cascade "
                                 f"did not terminate) -- change --seed/--radius")
            for (c, d), owners in em.items():
                if len(owners) != 2 or a in (c, d) or b in (c, d):
                    continue
                if not _seg_cross(xz[a], xz[b], xz[c], xz[d]):
                    continue
                t1, t2 = owners
                e_ = next(v for v in t1 if v != c and v != d)
                f_ = next(v for v in t2 if v != c and v != d)
                if not _seg_cross(xz[e_], xz[f_], xz[c], xz[d]):
                    continue                             # non-convex quad: this flip would fold
                if work is None:
                    work = list(tri_idx)
                work.remove(t1)
                work.remove(t2)
                work.append((e_, f_, c))
                work.append((e_, f_, d))
                flips += 1
                em = edge_map(work)
                break
            else:
                raise ValueError(f"ring edge {a}-{b} at {xz[a]}-{xz[b]} unrecoverable (no flippable "
                                 f"crossing edge; a point may sit exactly on it) -- change --seed/--radius")
    return (tri_idx, 0) if work is None else (work, flips)


def _inset_ring(ring, d):
    """A closed ``[(x, z), ...]`` ring's rim: each vertex moved ``d`` along its inward normal (the mean of its two
    edges' inward normals), whichever way the ring winds."""
    n = len(ring)
    area2 = sum(ring[i][0] * ring[(i + 1) % n][1] - ring[(i + 1) % n][0] * ring[i][1] for i in range(n))
    sgn = 1.0 if area2 > 0 else -1.0                     # > 0: counter-clockwise in (x, z), the inside on the left
    out = []
    for i in range(n):
        (ax, az), (bx, bz), (cx, cz) = ring[i - 1], ring[i], ring[(i + 1) % n]
        nx, nz = 0.0, 0.0
        for (px, pz), (qx, qz) in (((ax, az), (bx, bz)), ((bx, bz), (cx, cz))):
            L = math.hypot(qx - px, qz - pz)
            if L > 0:
                nx += sgn * -(qz - pz) / L               # the left normal (-dz, dx), flipped for a clockwise ring
                nz += sgn * (qx - px) / L
        L = math.hypot(nx, nz)
        if L < 1e-12:
            raise ValueError(f"outline vertex {i} at ({bx:.2f}, {bz:.2f}) folds back on itself")
        out.append((bx + d * nx / L, bz + d * nz / L))
    return out


def _lat_snap(c: float) -> float:
    """``c`` moved onto its nearest 4u lattice line when within :data:`LATTICE_SNAP` of it, else unchanged."""
    g = GRID * round(c / GRID)
    return g if abs(c - g) < LATTICE_SNAP else c


def _lat_cross(a, b, axis: int, g: float, other: int, snap: bool = True):
    """Where the segment ``a``-``b`` meets the lattice line ``axis = g``: computed from the endpoints in a CANONICAL
    order (both tris sharing the edge get the identical floats), the line's coordinate exact, and the ``other``
    coordinate snapped onto a crossing line when the point is that near a lattice corner."""
    if (a[0], a[-1]) > (b[0], b[-1]):                   # (x, z) of a 2D or a 3D point
        a, b = b, a
    t = (g - a[axis]) / (b[axis] - a[axis])
    p = [a[k] + t * (b[k] - a[k]) for k in range(len(a))]
    p[axis] = g
    if snap:
        p[other] = _lat_snap(p[other])
    return tuple(p)


def _lattice_cuts(a, b):
    """THE CELL-CLIPPED LIP, the crest half: the points (in order from ``a``) where the XZ segment ``a -> b`` strictly
    crosses a 4u lattice line, each computed from ``a`` and ``b`` themselves and exactly on its line -- so every cut
    lies ON the crest edge (a crossing through a lattice corner is that corner). The crest's ends are already snapped
    (:func:`_lat_snap`), so a crest vertex is either on a line or clear of it, and the grass clip (:func:`_cell_clip`)
    never has to split a crest edge."""
    hits = []
    for axis in (0, 1):
        if a[axis] == b[axis]:
            continue
        lo, hi = sorted((a[axis], b[axis]))
        for k in range(math.floor(lo / GRID), math.floor(hi / GRID) + 2):
            g = GRID * k
            if (a[axis] - g) * (b[axis] - g) < 0:
                hits.append(((g - a[axis]) / (b[axis] - a[axis]), _lat_cross(a, b, axis, g, 1 - axis, snap=False)))
    cuts = []
    for _t, q in sorted(hits):
        if cuts and math.dist(cuts[-1], q) < 1e-9:      # both families at one point: the lattice corner itself
            cuts[-1] = (GRID * round(q[0] / GRID), GRID * round(q[1] / GRID))
        else:
            cuts.append(q)
    return cuts


def _wall_lean(tris) -> float:
    """The smallest |normal.y| over ``tris`` (1 = level, 0 = vertical)."""
    worst = 1.0
    for a, b, c in tris:
        e1 = [b[q] - a[q] for q in range(3)]
        e2 = [c[q] - a[q] for q in range(3)]
        n = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0])
        worst = min(worst, abs(n[1]) / (math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2) or 1.0))
    return worst


WALK_FILTER_NY = 0.1               # the engine's walkmesh filter drops a triangle whose |normal.y| is at or under this


def steep_wall_points(outline, *, center=None, radii=None, land_height: float = 3.2, rim_run: float = 1.0,
                      rim=None) -> list:
    """Where the mint's cliff wall would stand too steep: the plan ``(x, z)`` middle of every coast segment whose
    wall triangles the engine's walkmesh filter would drop (``|normal.y| <= WALK_FILTER_NY``) -- the mint's
    ``walk_filter_fails``, which ``verify_landmass`` refuses, from the outline alone and in a millisecond.

    WHY A BLOB HAS THEM AND A SKETCH DOES NOT. A blob's crest is its coast moved ``rim_run`` toward the CENTRE; on
    the flank of a deep corner dent the coast itself runs toward the centre, so the crest slides along the coast
    instead of inland and the wall between them stands near vertical (10 of 150 random blob mints, measured). A
    custom outline's crest moves along each vertex's inward NORMAL, so its wall always leans.

    This is :func:`build_landmass`' own wall, step for step: the crest (the radial inset for ``radii`` -- a blob's,
    from ``mesh.blob_outline`` -- else :func:`_inset_ring`), the lattice snap, and the diagonal rule of the
    cell-clipped lip (the pieces a crest cut makes lie in their triangle's plane, so they lean as it does).
    ``tests/test_world_sketch.py`` holds it to the mint's count. A beach or join mint is not modelled. ``rim`` gives
    the crest outright (an edited blob's, ``sketch.blob_crest``; or a mint's own ``rim``), in place of either rule."""
    n = len(outline)
    if rim is not None:
        rim = [(float(p[0]), float(p[1])) for p in rim]
    elif radii is None:
        rim = _inset_ring([(float(x), float(z)) for x, z in outline], rim_run)
    else:
        cx, cz = center
        rim = [(cx + (ox - cx) / r * (r - rim_run), cz + (oz - cz) / r * (r - rim_run))
               for (ox, oz), r in zip(outline, radii)]
    rim = [(_lat_snap(x), _lat_snap(z)) for x, z in rim]
    out = []
    for i in range(n):
        j = (i + 1) % n
        o0, o1 = (outline[i][0], 0.0, outline[i][1]), (outline[j][0], 0.0, outline[j][1])
        r0, r1 = (rim[i][0], land_height, rim[i][1]), (rim[j][0], land_height, rim[j][1])
        on_o1 = ((o0, o1, r0), (r0, o1, r1))
        on_o0 = ((o0, o1, r1), (o0, r0, r1))
        lean1 = _wall_lean(on_o1)
        split = on_o1 if (lean1 >= WALL_LEAN_FLOOR or lean1 >= _wall_lean(on_o0)) else on_o0
        if _wall_lean(split) <= WALK_FILTER_NY:
            out.append(((o0[0] + o1[0]) / 2.0, (o0[2] + o1[2]) / 2.0))
    return out


class LandmassRefused(ValueError):
    """The mint built the island and its gates refused it. ``gate`` names the lane for the editor (``"mint"``),
    ``where`` the plan points to mark, ``reasons`` the refusal in plain words (one per failing gate)."""

    gate = "mint"

    def __init__(self, msg, *, reasons=(), where=()):
        super().__init__(msg)
        self.reasons = list(reasons)
        self.where = [tuple(map(float, w)) for w in where]


def refusal_reasons(report: dict) -> list:
    """A ``verify_landmass`` report's failing gates in plain words, the worst first."""
    out = []
    n = report.get("open_edges", 0)
    if n or report.get("missing_faces", 0) or report.get("holes", 0):
        out.append(f"the grass has a hole in it ({n} open edge{'s' if n != 1 else ''} at lawn height)")
    n = report.get("walk_filter_fails", 0)
    if n:
        out.append(f"the cliff wall stands too steep in {n} place{'s' if n != 1 else ''} (the engine drops a "
                   "near-vertical triangle from the walkmesh)")
    if report.get("down_facing", 0):
        out.append(f"{report['down_facing']} triangle{'s' if report['down_facing'] != 1 else ''} face down")
    if report.get("cracks", 0):
        out.append(f"{report['cracks']} weld{'s' if report['cracks'] != 1 else ''} cracked")
    if report.get("grass_over_8u", 0):
        out.append(f"{report['grass_over_8u']} grass triangle{'s' if report['grass_over_8u'] != 1 else ''} run past "
                   "the 8u grain")
    if report.get("uv_out_of_region", 0):
        out.append(f"{report['uv_out_of_region']} texture corners leave their atlas region")
    shape = report.get("shape") or {}
    if shape and not shape.get("ok", True):
        med, mx, ac = shape.get("med_turn", 0.0), shape.get("max_turn", 0.0), shape.get("acute", 0.0)
        bits = []
        if med < 8.0:
            bits.append(f"too straight (a median turn of {med:.1f} degrees per 8u; stock runs 8 to 35)")
        elif med > 35.0:
            bits.append(f"too crumpled (a median turn of {med:.1f} degrees per 8u; stock runs 8 to 35)")
        if mx >= 150.0:
            bits.append(f"one corner turns {mx:.0f} degrees (stock stays under 150)")
        if ac > 0.12:
            bits.append(f"{ac * 100:.0f}% of it turns 80 degrees or more (stock keeps that under 12%)")
        out.append("the coastline is off stock's shape language: " + ", ".join(bits or ["see the report"]))
    if report.get("main_slope_p99", 0.0) > MAX_FLANK + 1e-6:
        out.append(f"the rolling relief is too steep (ground slope p99 {report['main_slope_p99']} degrees; the "
                   f"walk envelope is {MAX_FLANK})")
    bad = [g.get("gate", "?") for g in report.get("texgates") or () if not g.get("ok", True)]
    if bad:
        out.append("the texture and sea gates refuse it (" + ", ".join(bad) + ")")
    bad_place = [blk for blk, e in (report.get("placement") or {}).items()
                 if e.get("miss") or e.get("stacked", 0) or not e.get("centre_ok", True)]
    if bad_place:
        out.append("the engine's ground query fails on block" + ("s " if len(bad_place) > 1 else " ")
                   + ", ".join(f"({a}, {b})" for a, b in sorted(bad_place)))
    return out


def _plane_y(tri, x: float, z: float) -> float:
    """The height of the plane through ``tri`` at plan point ``(x, z)``."""
    (ax, ay, az), (bx, by, bz), (qx, qy, qz) = tri
    d = (bz - qz) * (ax - qx) + (qx - bx) * (az - qz)
    w0 = ((bz - qz) * (x - qx) + (qx - bx) * (z - qz)) / d
    w1 = ((qz - az) * (x - qx) + (ax - qx) * (z - qz)) / d
    return w0 * ay + w1 * by + (1.0 - w0 - w1) * qy


def _cell_clip(tri):
    """THE CELL-CLIPPED LIP, the grass half: a grass tri ``((x, y, z) x3)`` as ``[(cell, tri), ...]``, one piece per 4u
    cell it covers. A tri inside one cell (the whole lattice interior) is returned untouched; a lip tri spanning a line
    is cut on it (Sutherland-Hodgman, a vertex ON a line kept on both sides), so every piece wears its own cell's
    mains map exactly, no corner clamped. Each cut on a side of the tri is computed from THAT SIDE's own two ends
    (:func:`_lat_cross`, canonical order) -- never from an earlier cut -- so every piece of this tri and of the tri
    across that side holds the identical floats there."""
    xs = [p[0] for p in tri]
    zs = [p[2] for p in tri]
    ci = math.floor(sum(xs) / 3.0 / GRID)
    cj = math.floor(sum(zs) / 3.0 / GRID)
    if all(GRID * ci <= x <= GRID * (ci + 1) for x in xs) and all(GRID * cj <= z <= GRID * (cj + 1) for z in zs):
        return [((ci, cj), tri)]
    sides = ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0]))
    out = []
    for i in range(math.floor(min(xs) / GRID), math.floor(max(xs) / GRID) + 1):
        for j in range(math.floor(min(zs) / GRID), math.floor(max(zs) / GRID) + 1):
            poly = list(zip(tri, ({0, 2}, {0, 1}, {1, 2})))  # (point, the tri sides it lies on)
            for axis, g, sgn in ((0, GRID * i, 1), (0, GRID * (i + 1), -1), (2, GRID * j, 1), (2, GRID * (j + 1), -1)):
                nxt = []
                for k in range(len(poly)):
                    (a, sa_), (b, sb_) = poly[k], poly[(k + 1) % len(poly)]
                    da, db = sgn * (a[axis] - g), sgn * (b[axis] - g)
                    if da >= 0:
                        nxt.append((a, sa_))
                    if da * db < 0:
                        side = sa_ & sb_                 # a stretch of a tri side, else of an earlier cut's line
                        if side:
                            q = _lat_cross(*sides[min(side)], axis, g, 2 - axis)
                        else:                            # a lattice corner inside the tri: y off the tri's plane
                            q = _lat_cross(a, b, axis, g, 2 - axis)
                            q = (q[0], _plane_y(tri, q[0], q[2]), q[2])
                        nxt.append((q, side))
                poly = [q for k, q in enumerate(nxt) if q[0] != nxt[k - 1][0]] if len(nxt) > 1 else nxt
                if len(poly) < 3:
                    break
            poly = [q for q, _s in poly]
            for k in range(1, len(poly) - 1):
                piece = (poly[0], poly[k], poly[k + 1])
                if abs((piece[1][0] - piece[0][0]) * (piece[2][2] - piece[0][2])
                       - (piece[2][0] - piece[0][0]) * (piece[1][2] - piece[0][2])) > 1e-9:
                    out.append(((i, j), piece))
    return out


def _pip(px, pz, poly):
    inside = False
    n = len(poly)
    for i in range(n):
        x1, z1 = poly[i]
        x2, z2 = poly[(i + 1) % n]
        if (z1 > pz) != (z2 > pz):
            if px < x1 + (pz - z1) / (z2 - z1) * (x2 - x1):
                inside = not inside
    return inside


def _pip_index(poly, band: float = GRID):
    """:func:`_pip` over ``poly``, fast for many queries (editor rung C35): the edges filed by the ``band``-tall z
    rows they span. An edge only toggles a point whose z it straddles (``(z1 > pz) != (z2 > pz)``: ``min z <= pz <
    max z``), and such an edge spans the point's own row -- so the row's edges, tested with the same expression, give
    the same parity as every edge. -> ``inside(px, pz)``."""
    rows = {}
    n = len(poly)
    for i in range(n):
        (x1, z1), (x2, z2) = poly[i], poly[(i + 1) % n]
        for r in range(math.floor(min(z1, z2) / band), math.floor(max(z1, z2) / band) + 1):
            rows.setdefault(r, []).append((x1, z1, x2, z2))

    def inside(px, pz):
        hit = False
        for x1, z1, x2, z2 in rows.get(math.floor(pz / band), ()):
            if (z1 > pz) != (z2 > pz):
                if px < x1 + (pz - z1) / (z2 - z1) * (x2 - x1):
                    hit = not hit
        return hit
    return inside


def _clip_poly(poly, axis, val, keep_ge):
    """Sutherland-Hodgman half-plane clip of ``[(x, y, z, u, v), ...]`` (all attributes lerped)."""
    out = []
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        da = (a[axis] - val) if keep_ge else (val - a[axis])
        db = (b[axis] - val) if keep_ge else (val - b[axis])
        if da >= 0:
            out.append(a)
        if (da >= 0) != (db >= 0):
            t = da / (da - db)
            out.append(tuple(a[k] + t * (b[k] - a[k]) for k in range(5)))
    return out


def _weld_lattice_ts(pieces):
    """THE LATTICE-LINE T (2026-12-01, found on a sketched crescent's tip). The cell-clipped lip cuts each grass tri
    at the lattice lines it crosses, and two tris that meet ALONG a lattice line are each cut by the lines crossing
    it at their own places -- so one side can hold a vertex part way along an edge the other side kept whole: a T,
    three open edges at lawn height, and ``verify_landmass`` refused the island ("the grass has a hole in it"). It
    wants a crowded lip: a narrow tip, a tight corner.

    Every piece edge that runs along a lattice line is split at each other piece's vertex standing strictly inside
    it (a fan from the piece's third corner, in its own cell, so its mains map is unchanged). The inside test is the
    gate's own key (3 decimals): a vertex the gate reads as the edge's end is left alone. NO MINT THAT BUILT CLEAN
    CHANGES -- such a vertex always left its open edges, so a clean mint has none and every piece comes back as it
    went in."""
    def k3(p):
        return (round(p[0], 3), round(p[2], 3))

    def line_of(v):
        g = round(v / GRID)
        return g if abs(v - GRID * g) < 1e-9 else None
    on_line = collections.defaultdict(dict)              # (axis, lattice line) -> {gate key: the vertex}
    for _cell, tri in pieces:
        for p in tri:
            for axis in (0, 2):
                g = line_of(p[axis])
                if g is not None:
                    on_line[(axis, g)].setdefault(k3(p), p)

    def split(tri):
        for e in range(3):
            a, b, c = tri[e], tri[(e + 1) % 3], tri[(e + 2) % 3]
            for axis in (0, 2):
                g = line_of(a[axis])
                if g is None or line_of(b[axis]) != g:
                    continue
                other = 2 - axis
                lo, hi = sorted((a[other], b[other]))
                ends = {k3(a), k3(b)}
                mids = [p for key, p in on_line[(axis, g)].items()
                        if key not in ends and lo < p[other] < hi]
                if not mids:
                    continue
                mids.sort(key=lambda p: abs(p[other] - a[other]))
                chain = [a] + mids + [b]
                out = []
                for m in range(len(chain) - 1):
                    out.extend(split((chain[m], chain[m + 1], c)))
                return out
        return [tri]

    out = []
    for cell, tri in pieces:
        parts = split(tri)
        if len(parts) == 1:
            out.append((cell, tri))                      # untouched: the very tuple that came in
        else:
            out.extend((cell, part) for part in parts)
    return out


def _split_at_borders(parent_tris):
    """Partition a WORLD-coord tri soup at the 64u block borders: each triangle is clipped to every block
    rectangle it overlaps (the engine raycasts only the containing block -- a straddler is a collision
    hole in its neighbour). ``parent_tris`` = ``[(corners[(x, y, z, u, v)] x3, idall, fam)]``. Returns
    ``{(bx, by): [(corners x3, idall, fam), ...]}`` -- watertight across borders by construction (both
    halves of a straddler share the same cut points)."""
    out = collections.defaultdict(list)
    for corners, idall, fam in parent_tris:
        xs = [c[0] for c in corners]
        zs = [c[2] for c in corners]
        bx0 = math.floor(min(xs) / BLOCK)
        bx1 = math.floor((max(xs) - 1e-9) / BLOCK)
        bz0 = math.floor(min(zs) / BLOCK)
        bz1 = math.floor((max(zs) - 1e-9) / BLOCK)
        for bx in range(bx0, bx1 + 1):
            for bz in range(bz0, bz1 + 1):
                poly = [tuple(c) for c in corners]
                if bx1 > bx0:
                    poly = _clip_poly(poly, 0, bx * BLOCK, True)
                    if len(poly) >= 3:
                        poly = _clip_poly(poly, 0, (bx + 1) * BLOCK, False)
                if bz1 > bz0 and len(poly) >= 3:
                    poly = _clip_poly(poly, 2, bz * BLOCK, True)
                    if len(poly) >= 3:
                        poly = _clip_poly(poly, 2, (bz + 1) * BLOCK, False)
                if len(poly) < 3:
                    continue
                for k in range(1, len(poly) - 1):        # fan triangulation (S-H output is convex)
                    tri = (poly[0], poly[k], poly[k + 1])
                    e1x, e1z = tri[1][0] - tri[0][0], tri[1][2] - tri[0][2]
                    e2x, e2z = tri[2][0] - tri[0][0], tri[2][2] - tri[0][2]
                    if abs(e1z * e2x - e1x * e2z) < 1e-7:
                        continue                         # degenerate sliver from the clip
                    by = -bz - 1                         # world z in [-64(by+1), -64by] <-> block row by
                    out[(bx, by)].append((tri, idall, fam))
    return out


# --------------------------------------------------------------------------- the builder

def build_landmass(*, center, base_radius: float = 24.0, seed=None, lobes: int = 1, land_height: float = 3.2,
                   rim_run: float = 1.0, undulation: float = 0.11, n_corners: int = 3,
                   corner_strength: float = 0.26, n_patches: int = 2, stamps=None,
                   mains_seed: int = 0xF91, stamp_seed: int = 0xF92, ground: str = "grass",
                   relief_amp: float = 0.0, relief_seed=None,
                   beach=None, disc: int = 1, game=None,
                   outline=None, rim_at=None, shore_origin: float = 0.0, cell_lip: bool = True,
                   prefab_frame: bool = False, keep_order: bool = True, coast_edits=None,
                   _edit=None, _pins_out=None) -> dict:
    """Build a synthetic cliff landmass around WORLD ``center = (cx, cz)`` as per-block ``Terrain``
    meshes. ``lobes=1`` = the perturbed-circle outline; ``lobes>=2`` = the ASYMMETRIC multi-lobe union
    (:func:`mesh.multi_blob_outline` -- elongation, waists, natural corner creases; the shape gate in
    :func:`verify_landmass` checks it against the measured FF9 coastline language). The interior is
    FLAT at ``land_height`` when ``relief_amp=0`` (the default -- explicit local height comes from the
    studied verbs world-hill / world-forest / world-mountain). ``relief_amp>0`` turns ON the OPT-IN
    ambient rolling relief (:func:`grassland.relief`): a deterministic WORLD-XZ value-noise field,
    scaled per ground family (``GROUNDS[..]["relief_scale"]``), faded to exactly 0 at the wall-top rim
    (welds hold) -- the RESURRECTION of the field RETIRED 2026-07-15 (THE DEAD-RELIEF DISCOVERY, a
    block-local-keyed field sampled with world coords; this one is world-keyed BY CONSTRUCTION so the
    frame bug cannot recur and cross-block seams weld). Relief is MUTUALLY EXCLUSIVE with the explicit-
    height verbs per island (the ROLLING-RELIEF ENVELOPE 2.4u gate is the backstop). ``relief_seed``
    defaults from the centre. ``stamps`` = a list / ``"auto"`` (load from the
    install) / ``None`` (hermetic). ``ground`` picks the walkable
    ground family from :data:`grassland.GROUNDS` (the byte-measured TRANSLATION LAWS): ``"grass"``
    (the identity -- bit-frozen) or ``"desert"`` (topo-17 mains + the desert cliff-wall band; meadow
    stamps are grass vocabulary and are disabled). Returns
    ``{"blocks": {(bx, by): BlockMesh}, "outline", "seed", "report"}`` -- run :func:`verify_landmass`
    (or let :func:`landmass` do it) before deploying.

    A CUSTOM OUTLINE (``world-river``, studies/terrain-malleability/watercarry/PLAN.md): ``outline`` is the coast
    ring ``[(x, z), ...]`` at y 0 (either winding) in place of the blob; its rim insets ``rim_run`` along each
    vertex's inward normal. ``rim_at = {index: (x, y, z)}`` fixes the crest above outline vertex ``index``
    exactly (a join column: the kit's wall meets a stock lip there, so its crest is the stock crest, bit for bit).
    ``shore_origin`` shifts the wall's arc-length origin, so the rock band's U lands a given value at a given
    vertex. All three default to the blob mint, byte for byte.

    THE CELL-CLIPPED LIP (``cell_lip=True``, the default; the lip-streak fix, see the comment at the crest cuts): the
    crest is snapped onto and cut at the 4u lattice lines and the grass clipped per cell, so no lip tri wears a
    collapsed mains map. ``cell_lip=False`` is the pre-fix mint byte for byte -- the input the July world-forest /
    world-hill / world-mountain benches were proven on, which their identity nets rebuild. A beach mint always keeps
    the old lip.

    THE PREFAB FRAME (``prefab_frame=True``, opt-in; studies/overworld-editor/PREFABS.md): the mint is the SAME land,
    shifted, wherever it is placed by whole 64u blocks -- so one in-game walk of a prefab stands for every site. Two of
    the mint's draws read ABSOLUTE position and are made relative here: the meadow-decal shuffle runs over the cells
    in sorted order (:func:`grassland.place_stamps` ``ordered``), and the rolling relief is read in the frame of the
    block holding the centre, its seed from ``seed`` rather than the centre. ``seed`` is then required (its default
    comes from the centre too). Off (the default), every mint is byte-for-byte what it was: each recipe on disk replays
    its own bytes. A shift that is not a whole block re-clips the cells and is different land either way (measured).

    ``keep_order`` (the default) lays the grass in the triangulation's original order. Off, it lays the same triangles
    sorted, which skips a scan quadratic in the island's area (:func:`_delaunay`): a drawn coast past
    ``sketch.ORDER_SPAN`` mints that way, since no recipe from before C35 could hold one.

    COAST EDITS (``coast_edits = [(x, z, width, depth), ...]``, rung C38; ``sketch.apply_coast_edits``): the island
    with stretches of its coast pushed out or pulled in, and the rest of it as it was -- see :func:`_edited_landmass`.
    None or empty is the mint above, byte for byte (``_edit`` and ``_pins_out`` are that function's own)."""
    if coast_edits:
        return _edited_landmass(dict(
            center=center, base_radius=base_radius, seed=seed, lobes=lobes, land_height=land_height, rim_run=rim_run,
            undulation=undulation, n_corners=n_corners, corner_strength=corner_strength, n_patches=n_patches,
            stamps=stamps, mains_seed=mains_seed, stamp_seed=stamp_seed, ground=ground, relief_amp=relief_amp,
            relief_seed=relief_seed, beach=beach, disc=disc, game=game, outline=outline, rim_at=rim_at,
            shore_origin=shore_origin, cell_lip=cell_lip, prefab_frame=prefab_frame, keep_order=keep_order),
            coast_edits)
    from . import mesh as M
    from .extract import BlockMesh, encode_id, CH_POS, CH_NRM, CH_UV, CH_TAN
    gspec = G.GROUNDS[ground]
    # THE WALL-CONTEXT LAW (family_wall_envelope.py, 2026-07-15): a mint's rim walls are
    # SEA cliffs by construction, and a family whose wall band is measured INTERIOR-ONLY
    # (canyon: red-band wall tris map-wide, 0 open-sea coastal -- the Forgotten's sea
    # cliffs are topo-49 murals) can never dress them in-language.
    #
    # THE GATE FAILS CLOSED (fixed 2026-07-19). This test was `is False`, which let an
    # UNSET key through: scrub/brush/dunes omit wall_coastal entirely, so .get() returned
    # None, `None is False` is False, and the gate silently ALLOWED an island mint for
    # every unmeasured family -- the exact case it exists to catch. An unmeasured family
    # is not a permitted one. Sibling gate transplant.py GroundRetile.for_donor was always
    # `is not True` (fail-closed); the two chokepoints now agree.
    if gspec.get("wall_coastal") is not True:
        why = ("is INTERIOR-ONLY in stock (0 open-sea coastal faces map-wide)"
               if gspec.get("wall_coastal") is False
               else "has NO MEASURED open-sea coastal usage")
        raise ValueError(f"--ground {ground}: THE WALL-CONTEXT LAW -- the {ground} wall "
                         f"band {why}; a minted island's rim is a sea cliff, so a "
                         f"{ground} island is off-language. Use {ground} as interior "
                         f"ground behind a lawful coast instead. Coastal-wall grounds: "
                         f"{sorted(n for n, g in G.GROUNDS.items() if g.get('wall_coastal'))}")

    cx, cz = center
    if prefab_frame:
        if seed is None:
            raise ValueError("the prefab frame needs an explicit seed: the default seed comes from the centre, so the "
                             "same prefab would mint a different island at every site")
        if beach is not None or outline is not None:
            raise ValueError("the prefab frame covers the blob mint only: a beach or custom-outline mint has not been "
                             "measured under a shift (studies/overworld-editor/PREFABS.md)")
    # the frame's origin: the corner of the block holding the centre (moves with the island in whole blocks)
    frame_x = BLOCK * math.floor(cx / BLOCK) if prefab_frame else 0.0
    frame_z = BLOCK * math.floor(cz / BLOCK) if prefab_frame else 0.0
    if seed is None:
        seed = float(int(cx * 7 + cz * 13) % 997)
    if outline is not None:
        if lobes != 1 or beach is not None:
            raise ValueError("a custom outline mints its own ring: lobes and beach do not apply")
        outline = [(float(x), float(z)) for x, z in outline]
        if len(outline) < 3:
            raise ValueError("a custom outline needs at least 3 points")
        radii = None
    elif lobes >= 2:
        outline, radii = M.multi_blob_outline(cx, cz, lobes=lobes, base_radius=base_radius, seed=seed,
                                              undulation=undulation)
    else:
        # adaptive outline density (2026-07-15, the horseshoe-scale benches): the fixed
        # n=96 ring leaves >8u rim segments past ~r60 (undulation stretches arcs; the 8u
        # on-grain gate then fails). max(96, ceil(1.6*r)) keeps n = 96 for EVERY existing
        # radius (r <= 60 -- all frozen identity baselines) and densifies beyond.
        outline, radii = M.blob_outline(cx, cz, base_radius=base_radius, seed=seed, undulation=undulation,
                                        n=max(96, int(math.ceil(base_radius * 1.6))),
                                        n_corners=n_corners, corner_strength=corner_strength)
    if _edit is not None and _edit.get("blob") is not None:
        outline, radii = _edit["blob"]                   # a rolled blob's edited ring: still the blob's (radial) crest
    nring = len(outline)
    # THE LADDER MINT (islandbeach): a beach arc pulls its rim back to the bank run,
    # so the berm profile replaces the wall there (beach=None = byte-identical mints)
    barc, arc_interior = None, set()
    if beach is not None:
        from . import islandbeach as IB
        barc = IB.plan_arc(outline, (cx, cz), beach["bearing"])
        arc_interior = set(barc["idx"])
        bank_run = float(beach.get("bank_run", 7.0))
    rim = []
    if radii is None:                                    # a custom ring: inset along each vertex's inward normal
        rim = _inset_ring(outline, rim_run)
    else:
        for i, ((ox, oz), r) in enumerate(zip(outline, radii)):
            ux, uz = (ox - cx) / r, (oz - cz) / r
            ins = bank_run if i in arc_interior else rim_run
            rim.append((cx + ux * (r - ins), cz + uz * (r - ins)))
        for i, p in ((_edit or {}).get("crest") or {}).items():
            rim[i] = (float(p[0]), float(p[1]))          # an edited blob's crest where an edit reached (sketch.blob_crest)
    rim_y = {}                                           # THE JOIN CRESTS: fixed rim points, exact floats
    for i, (x, y, z) in sorted((rim_at or {}).items()):
        if not 0 <= i < nring:
            raise ValueError(f"rim_at index {i} is not on the {nring}-point outline")
        rim[i] = (float(x), float(z))
        rim_y[i] = float(y)
    cell_lip = cell_lip and beach is None
    top0 = [(x, rim_y.get(i, land_height), z) for i, (x, z) in enumerate(rim)]   # the pre-fix crest (see below)
    for i in range(nring if cell_lip else 0):            # THE CELL-CLIPPED LIP: the crest onto the lattice lines it
        if not {i, (i - 1) % nring, (i + 1) % nring} & set(rim_y):  # nearly sits on -- not a join crest (stock's own
            rim[i] = (_lat_snap(rim[i][0]), _lat_snap(rim[i][1]))  # float) nor its neighbours (its wall quads)
    top = [(x, rim_y.get(i, land_height), z) for i, (x, z) in enumerate(rim)]
    bch = None
    if barc is not None:
        bch = IB.build_beach(outline, radii, (cx, cz), barc, ground=ground,
                             land_height=land_height, rim=rim,
                             width=float(beach.get("width", 2.4)),
                             swash=float(beach.get("swash", 4.0)),
                             pins_from=tuple(beach.get("pins_from")
                                             or BEACH_PINS[ground]),
                             disc=disc, game=game)

    # global shore arc-length (continuous across cells -> the rock band chains block to block)
    cum = [0.0] * nring
    for i in range(1, nring):
        cum[i] = cum[i-1] + math.hypot(outline[i][0]-outline[i-1][0], outline[i][1]-outline[i-1][1])
    perim = cum[-1] + math.hypot(outline[0][0]-outline[-1][0], outline[0][1]-outline[-1][1])
    # THE ARC PIN (a coast edit, rung C38): the wall's rock U reads each corner's arc length from ``arc``, the unedited
    # island's own ``cum`` with the edited stretches re-spaced inside themselves (:func:`_arc_override`), round the
    # unedited perimeter -- so the rock outside an edit keeps its texture float for float. Unedited, the same lists.
    arc, arc_perim = (cum, perim) if _edit is None else (_edit["arc"], _edit["perim"])
    if _pins_out is not None:
        _pins_out.update(outline=[tuple(p) for p in outline], radii=None if radii is None else list(radii),
                         cum=list(cum), perim=perim)

    # THE CELL-CLIPPED LIP (the lip-streak fix). A mains UV is its 4u cell's own map, CLAMPED to the cell's window,
    # so a grass tri spanning two cells collapses: two corners clamp onto one edge and the tri wears a rank-1 stripe
    # -- the streaked grass band along the lip of every kit cliff (the live islands carried 23 such tris, cluster C's
    # mint 12). Stock never does it: its 2481 lip-grass tris on topo-58 crests (disc 1) hold the interior grass's
    # own density, Jacobian aspect p50 2.00 / max 5.8, none collapsed, and its crease carries a vertex where it
    # crosses a lattice line (1216 of its 1540 crest verts sit on one). So the kit cuts each crest edge where it
    # crosses a lattice line (the grass Delaunay takes the cuts as ring vertices; the wall tri holding that edge is
    # cut up at them in its own plane, wearing its own rock map -- below) and clips every grass tri at the cell lines
    # (THE TILE-RECT CONTAINMENT LAW's per-cell clip): each grass piece wears its own cell's map, nothing clamped.
    # The outline and every base vertex stay. A BEACH mint (THE LADDER MINT, falsified in game and superseded) keeps
    # the old lip whole: its berm welds to the arc's rim edges, so cutting them would split the berm too.
    crest_cuts = {}
    for i in range(nring if cell_lip else 0):
        j = (i + 1) % nring
        join = bool({i, j} & set(rim_y))
        cuts = _lattice_cuts(rim[i], rim[j])
        if join:
            dented = []
            for (x, z) in cuts:
                on_x = x == GRID * round(x / GRID)       # on an x-line: slide along z, else along x
                for sgn in (1.0, -1.0):
                    q = (x, z + sgn * JOIN_CUT_DENT) if on_x else (x + sgn * JOIN_CUT_DENT, z)
                    if _pip(q[0], q[1], rim):
                        break
                dented.append(q)
            cuts = dented
        if cuts:
            (ax, az), (bx, bz) = rim[i], rim[j]
            ya, yb = top[i][1], top[j][1]
            seg2 = (bx - ax) ** 2 + (bz - az) ** 2
            l_out = (perim if j == 0 else cum[j]) - cum[i]
            crest_cuts[i] = []
            for (x, z) in cuts:
                t = ((x - ax) * (bx - ax) + (z - az) * (bz - az)) / seg2
                crest_cuts[i].append((t, (x, ya if ya == yb else ya + t * (yb - ya), z), cum[i] + t * l_out))
    ring = []                                            # the crest chain: each rim vertex, then its edge's cuts
    for i in range(nring):
        ring.append(top[i])
        ring.extend(p for _t, p, _s in crest_cuts.get(i, ()))

    def grass_fill(ring_pts, layout=False):
        """The grass over a crest chain: a lattice interior inside it, the Delaunay with the chain's edges
        recovered, the land kept, the big-mint refinement. -> ``(fill, ring_flips, was_land)``.

        ``layout``: this fill is only the LAYOUT the mains and the stamps are drawn over (the uncut crest's, in a
        cell-lip mint), not the grass the mint writes -- so a crest edge over 8u is left as it is (see the
        refinement)."""
        poly = [(p[0], p[2]) for p in ring_pts]
        was_land = _pip_index(poly)                      # _pip over poly, by rows (C35: it was O(coast) a query)
        near_ring = {}                                   # the crest's points by 4u cell: those a lattice point can be
        for (tx, _ty, tz) in ring_pts:                   # within GRID*0.4 of stand in its own cell or the 8 around it
            near_ring.setdefault((math.floor(tx / GRID), math.floor(tz / GRID)), []).append((tx, tz))

        # grass interior: rim weld ring + a lattice-aligned interior grid
        xs = [p[0] for p in ring_pts]
        zs = [p[2] for p in ring_pts]
        interior = []
        gx = math.floor(min(xs) / GRID) * GRID
        while gx <= max(xs):
            gz = math.floor(min(zs) / GRID) * GRID
            while gz <= max(zs):
                ci, cj = math.floor(gx / GRID), math.floor(gz / GRID)
                if was_land(gx, gz) and all((gx-tx)**2 + (gz-tz)**2 > (GRID*0.4)**2
                                            for di in (-1, 0, 1) for dj in (-1, 0, 1)
                                            for (tx, tz) in near_ring.get((ci + di, cj + dj), ())):
                    interior.append((gx, land_height, gz))
                gz += GRID
            gx += GRID
        allpts = list(ring_pts) + interior
        xz = [(p[0], p[2]) for p in allpts]
        tri_idx, flips = _recover_ring_edges(xz, _delaunay(xz, keep_order), len(ring_pts))
        keep = []
        for (i, j, k) in tri_idx:
            ccx = (xz[i][0] + xz[j][0] + xz[k][0]) / 3
            ccz = (xz[i][1] + xz[j][1] + xz[k][1]) / 3
            keep.append(was_land(ccx, ccz))
        edge_tris = collections.defaultdict(list)
        for t, (i, j, k) in enumerate(tri_idx):
            for e in ((i, j), (j, k), (k, i)):
                edge_tris[(min(e), max(e))].append(t)
        outside, stack = set(), []
        for t, (i, j, k) in enumerate(tri_idx):
            if not keep[t] and any(len(edge_tris[(min(e), max(e))]) == 1 for e in ((i, j), (j, k), (k, i))):
                outside.add(t)
                stack.append(t)
        while stack:                                     # enclosed pinholes (steep-wall XZ shadows) re-fill
            t = stack.pop()
            (i, j, k) = tri_idx[t]
            for e in ((i, j), (j, k), (k, i)):
                for t2 in edge_tris[(min(e), max(e))]:
                    if not keep[t2] and t2 not in outside:
                        outside.add(t2)
                        stack.append(t2)
        for t in range(len(tri_idx)):
            if not keep[t] and t not in outside:
                keep[t] = True
        fill = [(allpts[i], allpts[j], allpts[k]) for t, (i, j, k) in enumerate(tri_idx) if keep[t]]

        # THE BIG-MINT REFINEMENT (conditional, 2026-07-15): a large-radius interior Delaunay
        # can leave a few grass tris with plan edges over the 8u on-grain gate (the
        # horseshoe-scale r69+ mints). Split the longest such edge at its midpoint in BOTH
        # owning tris (identical midpoint floats -> the weld holds) until none remain.
        # STRICTLY a no-op on any mint that never trips it -- every frozen identity baseline
        # (island E, the r31/r50/r52 benches) rebuilds bit-identically.
        #
        # THE LAYOUT'S LONG CREST EDGE (2026-12-01). An over-8u edge with ONE owner is a crest edge (a blob's
        # corner dent stretches a ring segment past 8u from about r45, where the ring still has its 96 points).
        # The grass the mint WRITES never has one in a cell-lip mint: its crest is cut at every lattice line, so
        # no piece of it runs past 5.7u. But the cell-lip mint also fills the UNCUT crest, only to lay the mains
        # and the stamps out as the pre-fix mint did, and that fill raised here -- refusing an island whose real
        # grass was fine (8 of 150 random blob mints, every one r45 to r60). In the layout fill such an edge is
        # left alone: only the cell each of its triangles falls in is read from it. No mint that built changes.
        _kkm = lambda p: (round(p[0], 3), round(p[2], 3))  # noqa: E731
        crest_long = set()
        for _pass in range(64):
            worst = None
            for tri in fill:
                for a, b in ((0, 1), (1, 2), (2, 0)):
                    d = math.hypot(tri[a][0] - tri[b][0], tri[a][2] - tri[b][2])
                    if d > 8.0 and (worst is None or d > worst[0]):
                        key = tuple(sorted((_kkm(tri[a]), _kkm(tri[b]))))
                        if key not in crest_long:
                            worst = (d, key)
            if worst is None:
                break
            owners = []
            for fi, tri in enumerate(fill):
                for a, b in ((0, 1), (1, 2), (2, 0)):
                    if tuple(sorted((_kkm(tri[a]), _kkm(tri[b])))) == worst[1]:
                        owners.append((fi, a, b))
                        break
            if layout and len(owners) == 1:
                crest_long.add(worst[1])
                continue
            if len(owners) != 2:
                raise ValueError(f"an over-8u grass edge has {len(owners)} owner(s) -- "
                                 f"change --seed/--radius")
            (fi0, a0, b0) = owners[0]
            pa, pb = fill[fi0][a0], fill[fi0][b0]
            m = ((pa[0] + pb[0]) / 2.0, (pa[1] + pb[1]) / 2.0, (pa[2] + pb[2]) / 2.0)
            done = {fi for fi, _, _ in owners}
            new_fill = [tri for fi, tri in enumerate(fill) if fi not in done]
            for fi, a, b in owners:
                tri = fill[fi]
                c = [v for k2, v in enumerate(tri) if k2 not in (a, b)][0]
                new_fill.append((tri[a], m, c))
                new_fill.append((m, tri[b], c))
            fill = new_fill
        return fill, flips, was_land

    fill, ring_flips, was_land = grass_fill(ring)
    # THE LIP-ONLY CHANGE: the mains field and the meadow stamps are drawn over the PRE-FIX mint's cells (its fill
    # over the uncut crest), so a cell-lip mint's interior is the pre-fix mint's byte for byte -- the same quadrants,
    # the same stamps, every world-forest / world-hill / world-mountain site still lawful -- and only the lip's new
    # cells draw (from their own seeded stream, against the interior's picks).
    fill0, _flips0, was_land0 = grass_fill(top0, layout=True) if cell_lip else (fill, ring_flips, was_land)

    # OPT-IN rolling relief (world-XZ value noise; default relief_amp=0 => flat => byte-identity).
    r_amp = relief_amp * gspec.get("relief_scale", 1.0)
    if relief_seed is not None:
        r_seed = int(relief_seed)
    elif prefab_frame:
        r_seed = (int(round(float(seed) * 1000.0)) ^ PREFAB_RELIEF_SALT) & 0xFFFFFFFF
    else:
        r_seed = int(cx * 7 + cz * 13) & 0xFFFFFFFF
    rim_keys = {(round(x, 3), round(z, 3)) for (x, _y, z) in ring}

    def _edge_dist(x, z):
        return math.sqrt(min((x - tx) ** 2 + (z - tz) ** 2 for (tx, _, tz) in top0))

    crest_y = {(round(top[i][0], 3), round(top[i][2], 3)): y for i, y in rim_y.items()}
    crest_y.update({(round(p[0], 3), round(p[2], 3)): p[1] for cuts in crest_cuts.values() for _t, p, _s in cuts
                    if p[1] != land_height})          # a cut beside a join crest keeps its lerped height

    def fill_y(x, z):
        if crest_y and (round(x, 3), round(z, 3)) in crest_y:
            return crest_y[(round(x, 3), round(z, 3))]   # a join crest keeps its stock height
        if r_amp == 0.0:
            return land_height                           # flat interior; exact weld at the wall top
        if (round(x, 3), round(z, 3)) in rim_keys:
            return land_height                           # THE RIM WELD: the wall-top ring never moves
        w = G.relief_fade(_edge_dist(x, z))              # fade to 0 at the rim (welds), full inland
        if w == 0.0:
            return land_height
        return land_height + w * G.relief(x - frame_x, z - frame_z, seed=r_seed, amp=r_amp)

    # THE CELL-CLIPPED LIP, the grass half: every grass tri as its per-cell pieces (an interior lattice tri is one
    # piece, itself; a beach mint keeps every tri whole, as before).
    pieces = []                                          # [(cell, ((x, y, z) x3))]
    for (a, b, c) in fill:
        tri = tuple((p[0], fill_y(p[0], p[2]), p[2]) for p in (a, b, c))
        if cell_lip:
            pieces.extend(_cell_clip(tri))
        else:
            pieces.append(((math.floor(sum(p[0] for p in tri) / 3.0 / GRID),
                            math.floor(sum(p[2] for p in tri) / 3.0 / GRID)), tri))
    if cell_lip and LATTICE_T_WELD:
        pieces = _weld_lattice_ts(pieces)
    cells_used = sorted({(math.floor((a[0]+b[0]+c[0])/3 / 4), math.floor((a[2]+b[2]+c[2])/3 / 4))
                         for (a, b, c) in fill0}
                        | (set(bch["berm_cells"]) if bch is not None else set()))
    if _edit is None:
        cell_quad, cell_ori = G.assign_mains(cells_used, seed=mains_seed)
    else:                                                # THE MAINS PIN (rung C38): the unedited island's tiles kept
        cell_quad, cell_ori = G.assign_mains_pinned(cells_used, _edit["quad"], _edit["ori"], seed=mains_seed)
    lip_cells = sorted({cell for cell, _tri in pieces} - set(cells_used))
    if lip_cells:
        if _edit is None:
            q2, o2 = G.assign_mains_seeded(lip_cells, cell_quad, cell_ori, seed=mains_seed + LIP_MAINS_SEED)
        else:
            q2, o2 = G.assign_mains_pinned(lip_cells, _edit["quad"], _edit["ori"], pre_quad=cell_quad,
                                           pre_ori=cell_ori, seed=mains_seed + LIP_MAINS_SEED)
        cell_quad.update(q2)
        cell_ori.update(o2)
    if _pins_out is not None:
        _pins_out.update(quad=dict(cell_quad), ori=dict(cell_ori))

    if ground != "grass":
        stamps = None                                    # meadow stamps are GRASS vocabulary
    if stamps == "auto":
        stamps = G.extract_stamps(disc, game=game)

    # THE LIP T-JUNCTION guard (2026-12-01, the sketched-island sweep). The cell-clipped lip cuts a lip tri where it
    # crosses a lattice line, so a lip piece can put a vertex PART WAY along a 4u cell edge. A stamp's border edge is
    # that edge whole (its border verts are lattice corners: the border-lattice guard), so a stamp box laid against
    # such a piece met it in a T: three open edges at lawn height, and verify_landmass refused the island (3 of 37
    # sketched mints; a blob's rounder lip seldom reaches a box). A box with such a vertex on its border is passed
    # over. No clean mint changes: a T on a placed box always left its open edges, so no clean mint ever held one.
    lip_ts = []
    if cell_lip and LIP_T_GUARD:
        seen_t = set()
        for _cell, ptri in pieces:
            for (px, _py, pz) in ptri:
                on_x = abs(px / GRID - round(px / GRID)) < 1e-6
                on_z = abs(pz / GRID - round(pz / GRID)) < 1e-6
                if on_x != on_z and (px, pz) not in seen_t:   # on one lattice line, not at a lattice corner
                    seen_t.add((px, pz))
                    lip_ts.append((px, pz))

    def box_ok(box):
        for (i, j) in box:
            for (qx, qz) in ((4*i, 4*j), (4*i + 4, 4*j), (4*i, 4*j + 4), (4*i + 4, 4*j + 4)):
                if any((qx - tx) ** 2 + (qz - tz) ** 2 < 0.25 for (tx, _, tz) in top0):
                    return False
                if not was_land0(qx, qz):
                    return False
        cs = set(box)
        min_x = min(c[0] for c in box) * 4
        max_x = max(c[0] for c in box) * 4 + 4
        min_z = min(c[1] for c in box) * 4
        max_z = max(c[1] for c in box) * 4 + 4
        for (px, pz) in lip_ts:
            if min_x - 1e-6 <= px <= max_x + 1e-6 and min_z - 1e-6 <= pz <= max_z + 1e-6 and (
                    min(abs(px - min_x), abs(px - max_x)) < 1e-6 or min(abs(pz - min_z), abs(pz - max_z)) < 1e-6):
                return False
        for (a, b, c) in fill0:
            inside_c = (math.floor((a[0]+b[0]+c[0])/3 / 4), math.floor((a[2]+b[2]+c[2])/3 / 4)) in cs
            for p in (a, b, c):
                p_in = min_x - 1e-6 <= p[0] <= max_x + 1e-6 and min_z - 1e-6 <= p[2] <= max_z + 1e-6
                p_strict = min_x + 1e-6 < p[0] < max_x - 1e-6 and min_z + 1e-6 < p[2] < max_z - 1e-6
                if (inside_c and not p_in) or (not inside_c and p_strict):
                    return False
        return True

    if _edit is None:
        placements, stamped_cell = ([], {}) if not stamps else G.place_stamps(
            cells_used, stamps, box_ok=box_ok, seed=stamp_seed, n_patches=n_patches, ordered=prefab_frame)
    else:                                                # THE STAMP PIN (rung C38): the unedited island's decals kept
        placements, stamped_cell, _edit["dropped"] = G.keep_stamps(_edit["placements"], cells_used, box_ok=box_ok)
    if _pins_out is not None:
        _pins_out["placements"] = list(placements)

    shore_memo = {}                                      # (x, z) -> its arc length: a wall corner is asked ~6 times

    def shore_s(x, z):
        # memoized on the exact point: the scan below is a pure function of it (outline, cum and shore_origin are
        # fixed by now), and the keys a dict merges (0.0 / -0.0) give the same squared distances. PLAIN FLOATS
        # only: a numpy scalar equals and hashes like its float yet does its sums in its own width, so a shared key
        # could hand one type the other's nearest corner (coastnav's ground memo keeps the same rule)
        plain = type(x) is float and type(z) is float
        got = shore_memo.get((x, z)) if plain else None
        if got is not None:
            return got
        bi, bd = 0, None
        for i, (ox, oz) in enumerate(outline):
            d = (x - ox) ** 2 + (z - oz) ** 2
            if bd is None or d < bd:
                bd, bi = d, i
        s = arc[bi] + shore_origin if shore_origin else arc[bi]
        if plain:
            shore_memo[(x, z)] = s
        return s

    idw = float(encode_id(topograph=CLIFF_TOPO))
    idg = float(encode_id(topograph=gspec["topo"]))
    parent = []                                          # (corners[(x,y,z,u,v)]x3, idall, fam)

    def up(c0, c1, c2):
        ny = (c1[2]-c0[2])*(c2[0]-c0[0]) - (c1[0]-c0[0])*(c2[2]-c0[2])
        return (c0, c1, c2) if ny > 0 else (c0, c2, c1)

    # the cliff-wall band, shifted per ground family (THE WALL TRANSLATION LAW)
    ru0, ru1 = ROCK_U[0] + gspec["wall_du"], ROCK_U[1] + gspec["wall_du"]
    rv0, rv1 = ROCK_V[0] + gspec["wall_dv"], ROCK_V[1] + gspec["wall_dv"]
    strip_w = ru1 - ru0

    def rock_uvs(pts3):
        s = [shore_s(p[0], p[2]) for p in pts3]
        ref = s[0]
        s = [ref + ((sk - ref + arc_perim / 2.0) % arc_perim) - arc_perim / 2.0 for sk in s]
        ph = [sk * ROCK_DENSITY for sk in s]
        base = math.floor(min(ph) / strip_w)
        off = min(ph) - base * strip_w
        span = max(ph) - min(ph)
        if off + span > strip_w:                         # window-translate: the wrap lands on a tri boundary
            off = max(0.0, strip_w - span)
        # THE WALL V CORNER-ROLE LAW: the V row is the corner's ROLE -- a crest (any height above the sea) is the
        # top row, a base the bottom -- so a join crest at a stock height still lands the language's row. Every
        # blob wall corner sits at 0 or land_height, where role and height give the same float.
        return [(ru0 + min(off + (p - min(ph)), strip_w),
                 rv0 + (1.0 if pt[1] > 0.0 else 0.0) * (rv1 - rv0))
                for p, pt in zip(ph, pts3)]

    wall_skip = bch["wall_skip"] if bch is not None else ()
    for i in range(nring):                               # the wall band
        j = (i + 1) % nring
        if (i, j) in wall_skip:
            continue                                     # the beach profile replaces the wall here
        o0 = (outline[i][0], 0.0, outline[i][1])
        o1 = (outline[j][0], 0.0, outline[j][1])
        r0 = (rim[i][0], top[i][1], rim[i][1])
        r1 = (rim[j][0], top[j][1], rim[j][1])
        # a beach TRANSITION segment mixes rim insets (1u wall -> the 7u bank); the
        # default diagonal can mint a near-vertical sliver, and the two arc ends
        # MIRROR -- pick the diagonal with the healthier worst lean (only ever
        # taken with a beach: existing mints stay byte-identical)
        if bch is not None and (i in arc_interior or j in arc_interior):
            def _min_ny(tris_):
                worst = 1.0
                for t_ in tris_:
                    (a_, b_, c_) = t_
                    e1_ = [b_[q] - a_[q] for q in range(3)]
                    e2_ = [c_[q] - a_[q] for q in range(3)]
                    gn_ = [e1_[1]*e2_[2]-e1_[2]*e2_[1], e1_[2]*e2_[0]-e1_[0]*e2_[2],
                           e1_[0]*e2_[1]-e1_[1]*e2_[0]]
                    gl_ = math.sqrt(sum(q*q for q in gn_)) or 1.0
                    worst = min(worst, abs(gn_[1]) / gl_)
                return worst
            cand_a = (up(o0, o1, r0), up(r0, o1, r1))
            cand_b = (up(o0, o1, r1), up(o0, r1, r0))
            split = cand_a if _min_ny(cand_a) >= _min_ny(cand_b) else cand_b
        elif cell_lip:
            # THE CREST CUTS on the wall: the quad split on one diagonal, as before the fix, and the tri that holds
            # the crest edge cut up along the crest chain r0 -> cuts -> r1, in its own plane (the cuts lie ON the crest
            # edge) and wearing ITS rock map: each piece's UVs are that uncut tri's, interpolated at the cut, the
            # strip's window-translate included -- so the wall shows exactly the rock it did. (Mapping each piece on
            # its own showed in game as seams down the rock: a fan to the other base vertex maps the strip
            # off-affine, and a piece translated alone at the strip's wrap stops matching its neighbour.) The
            # diagonal is the quad's o1-r0 (the pre-fix split) unless that tri would stand steeper than
            # WALL_LEAN_FLOOR where the o0-r1 one leans less: the lattice snap can swing a crest edge over a base
            # vertex at a corner. Beside a join column it is always o1-r0 -- the J gates judge that very plane.
            cuts = crest_cuts.get(i, ())
            chain = [r0] + [p for _t, p, _s in cuts] + [r1]
            ts = [0.0] + [t for t, _p, _s in cuts] + [1.0]
            on_o1 = (up(o0, o1, r0), up(r0, o1, r1))
            on_o0 = (up(o0, o1, r1), up(o0, r0, r1))
            lean1 = _wall_lean(on_o1)
            keep, holder = on_o1 if ({i, j} & set(rim_y) or lean1 >= WALL_LEAN_FLOOR
                                     or lean1 >= _wall_lean(on_o0)) else on_o0
            hold_uv = dict(zip(holder, rock_uvs(holder)))
            (ua, va), (ub, vb) = hold_uv[r0], hold_uv[r1]
            base = next(q for q in holder if q is not r0 and q is not r1)
            at = {q: (ua + t * (ub - ua), va + t * (vb - va)) for q, t in zip(chain, ts)}
            at[base] = hold_uv[base]
            parent.append((tuple((q[0], q[1], q[2], u, v) for q, (u, v) in zip(keep, rock_uvs(keep))), idw, "rock"))
            for m in range(len(chain) - 1):
                piece = up(chain[m], base, chain[m + 1])
                parent.append((tuple((q[0], q[1], q[2], *at[q]) for q in piece), idw, "rock"))
            continue
        else:
            split = (up(o0, o1, r0), up(r0, o1, r1))
        for tri in split:
            uvs = rock_uvs(tri)
            parent.append((tuple((p[0], p[1], p[2], u, v) for p, (u, v) in zip(tri, uvs)), idw, "rock"))

    for cell, tri in pieces:                             # the grass (mains cells; stamped cells replaced below)
        if cell in stamped_cell:
            continue
        quad, ori = cell_quad[cell], cell_ori[cell]
        tri = up(*tri)
        corners = tuple((p[0], p[1], p[2], *G.ground_uv(p[0], p[2], cell, quad, ori, ground))
                        for p in tri)
        parent.append((corners, idg, "main"))
    for corners, fam in G.stamp_geometry(placements):    # verbatim meadow stamps (exact real corner UVs)
        pts = [(x, fill_y(x, z), z) for (x, z, _, _) in corners]
        uvv = [(u, v) for (_, _, u, v) in corners]
        order = up(*pts)
        remap = [pts.index(p) for p in order]
        parent.append((tuple((p[0], p[1], p[2], *uvv[r]) for p, r in zip(order, remap)), idg, fam))

    if bch is not None:                                  # THE LADDER MINT's terrain half
        from . import islandbeach as IB
        id_sand = float(encode_id(topograph=IB.SAND_TOPO[ground]))
        for item, famname in bch["terrain"]:
            if famname == "berm":                        # the island's own ground family
                ccx = sum(p[0] for p in item) / 3.0
                ccz = sum(p[2] for p in item) / 3.0
                cell = (math.floor(ccx / 4), math.floor(ccz / 4))
                quad, ori = cell_quad[cell], cell_ori[cell]
                corners = tuple((p[0], p[1], p[2],
                                 *G.ground_uv(p[0], p[2], cell, quad, ori, ground))
                                for p in item)
                parent.append((corners, idg, "main"))
            else:                                        # sand: uvs already assigned
                parent.append((item, id_sand, "sand"))

    by_block = _split_at_borders(parent)
    if _pins_out is not None:                            # the unedited island's cheap parts are all a coast edit needs
        _pins_out["by_block"] = by_block
        return None
    if _edit is not None:                                # THE ORDER PIN (rung C38): see _keep_order
        by_block = _keep_order(by_block, _edit["order"])

    # THE GRID-BOUNDS GATE, seam-aware since 2026-08-27 (was: 2026-07-21, the dunes off-grid
    # incident). ROWS stay EDGED: overrides on rows outside 0..19 are dead files and every census
    # there is vacuously clean -- the dunes refusal is unchanged. COLUMNS now WRAP: the engine's
    # world is an x-torus (WMWorld.Wrap shifts the whole world in 64u steps mod 1536; block
    # identity is only ever the wrapped InitialX in [0,24)), so an unwrapped column -1 is a lawful
    # mint into column 23 -- THE SEAM-WRAP GAP the composed-world judge named as the unblock for
    # the (48,-240) pocket. Keys stay UNWRAPPED through build+verify (texgates' world-coord
    # round-trip, sea-plan adjacency-by-key-increment, and the census centre check all need the
    # continuous frame); the label wraps once, at the deploy stage in landmass(). The engine
    # invariant that remains: exactly ONE Terrain mesh per wrapped cell, so two distinct unwrapped
    # columns colliding on one wrapped label (footprint >= 24 columns = the whole 1536u world)
    # must refuse.
    off_rows = sorted(blk for blk in by_block if not (0 <= blk[1] < M.GRID_ROWS))
    if off_rows:
        if _edit is not None:                            # the rows, for _edited_landmass' words (the edit's)
            _edit["off_rows"] = sorted({b[1] for b in off_rows})
        raise ValueError(
            f"landmass footprint {sorted(by_block)} spills OFF the {M.GRID_COLS}x{M.GRID_ROWS} "
            f"overworld block grid at rows {sorted({b[1] for b in off_rows})} (rows 0..{M.GRID_ROWS - 1}; "
            f"world z 0..{M.GRID_WORLD_Z_MIN}). The engine never streams off-grid rows (z wraps "
            f"engine-side, but edged-z is kit policy). Shift center=({cx:.0f},{cz:.0f}) / "
            f"base_radius={base_radius} so every touched block is on the map.")
    label_owner = {}
    for ublk in sorted(by_block):
        lab = (M.wrap_block_col(ublk[0]), ublk[1])
        prev = label_owner.setdefault(lab, ublk)
        if prev != ublk:
            raise ValueError(
                f"landmass footprint wraps onto itself: unwrapped columns {prev[0]} and "
                f"{ublk[0]} both land on wrapped cell {lab} -- the footprint spans >= "
                f"{M.GRID_COLS} columns (the whole 1536u world). One Terrain mesh per cell is "
                f"an engine invariant (WMWorldPrefabMaker); shrink base_radius={base_radius}.")

    # per-block BlockMesh in block-LOCAL coordinates, with globally-smoothed welded normals
    gpos, gtris, gmeta = [], [], []                      # the split soup, still in world coords
    blk_run = {}                                         # blk -> its run of gtris (laid block by block, in order)
    for blk, items in sorted(by_block.items()):
        t0 = len(gtris)
        for corners, idall, fam in items:
            base = len(gpos)
            for c in corners:
                gpos.append([c[0], c[1], c[2]])
            gtris.append([base, base + 1, base + 2])
            gmeta.append((blk, idall, fam, [(c[3], c[4]) for c in corners]))
        blk_run[blk] = (t0, len(gtris))
    gnrm = G.smooth_normals(gpos, gtris, range(len(gpos)))

    blocks = {}
    for blk in sorted(by_block):
        bx, by = blk
        pos, nrm, uv, tan, flat, tris = [], [], [], [], [], []
        # the block's own run of gtris: the soup above was laid one block at a time in this very order, so the run
        # holds exactly the tris a walk over all of gtris keeps for this block, in the walk's order
        for tidx in range(*blk_run[blk]):
            tri = gtris[tidx]
            tblk, idall, fam, uvv = gmeta[tidx]
            if tblk != blk:
                continue
            base = len(pos)
            for vid, (u, v) in zip(tri, uvv):
                w = gpos[vid]
                pos.append([w[0] - BLOCK * bx, w[1], w[2] + BLOCK * (by + 1) - BLOCK])
                nrm.append(list(gnrm[vid]))
                uv.append([u, v])
                tan.append([idall, 0.0, 0.0, 1.0])
                flat.append(len(pos) - 1)
            tris.append([base, base + 1, base + 2])
        blocks[blk] = BlockMesh(name=f"Block[{bx}][{by}] Terrain", disc=disc, x=bx, y=by, lod="0_1",
                                vcount=len(pos), stride=48,
                                channels={CH_POS: (0, 3), CH_NRM: (12, 3), CH_UV: (24, 2), CH_TAN: (32, 4)},
                                chan_arrays={CH_POS: pos, CH_NRM: nrm, CH_UV: uv, CH_TAN: tan},
                                flat_index=flat, tris=tris, raw_vbuf=b"", raw_ibuf=b"", use32=True, submeshes=[])

    return {"blocks": blocks, "outline": outline, "rim": rim, "rim_y": rim_y, "shore_origin": shore_origin,
            "crest_cuts": sum(len(c) for c in crest_cuts.values()),
            "seed": seed, "center": (cx, cz),
            "prefab_frame": (frame_x, frame_z) if prefab_frame else None,
            "was_land": was_land, "top": top, "placements": placements, "ring_edge_flips": ring_flips,
            "ground": ground, "beach": bch,
            # THE MINTED (quad,ori) FIELD -- the very per-4u-cell window assignment every mains tri
            # above was emitted through (G.ground_uv(..., cell, quad, ori, ground)).  Handed to
            # texgates.one_window_gate by verify_landmass: THE ONE-WINDOW-PER-TRI LAW can only be
            # judged against the field the generator actually minted with (a blind lattice search
            # reproduces <20% of lawful stock ground -- see texgates' calibration docstring).
            "mains_field": {cell: (cell_quad[cell], cell_ori[cell]) for cell in cell_quad},
            "world": {"pos": gpos, "tris": gtris, "meta": gmeta, "nrm": gnrm}}


# --------------------------------------------------------------------------- coast edits (rung C38)

def _arc_override(ring, cum, perim, moved):
    """THE ARC PIN: the arc length the wall's rock U reads at each ring point of an edited coast. Outside every
    edited stretch it is the unedited island's own ``cum`` (the very floats); inside one, the stretch's two unmoved
    end points keep theirs and the points between are re-spaced by the EDITED ring's own lengths, so the rock runs on
    unbroken into the stretch and out of it. ``shore_origin`` is one offset for the whole ring: it cannot pin both
    sides of a stretch whose length changed (the critic's reading), and a ring rotated to put the stretch last pins
    only against itself. Returns ``(arc, stretch)``, ``stretch`` per edited stretch: the rock's texels per unit
    there, relative to the rest of the coast (1 = as before; a stretch pushed out lengthens and reads under 1)."""
    n = len(ring)
    arc, stretch = list(cum), []
    if len(moved) >= n:
        raise ValueError("the coast edits move every point of the coast: nothing is left to keep")
    for a in sorted(moved):
        if (a - 1) % n in moved:
            continue                                     # not the first point of its stretch
        b = a
        while (b + 1) % n in moved:
            b = (b + 1) % n
        lo, hi = (a - 1) % n, (b + 1) % n                # the stretch's unmoved end points
        run, k = [lo], lo
        while True:                                      # lo == hi: ONE point unmoved, the stretch runs all round
            k = (k + 1) % n                              # back to it (a while-k-!=-hi walk stopped at once there and
            run.append(k)                                # divided by a zero length)
            if k == hi:
                break
        t_lo = cum[lo]
        t_hi = cum[hi] + (perim if hi <= lo else 0.0)    # walked past the ring's start: one more time round
        lc = [0.0]
        for p, q in zip(run, run[1:]):
            lc.append(lc[-1] + math.hypot(ring[q][0] - ring[p][0], ring[q][1] - ring[p][1]))
        for pos, k in enumerate(run[1:-1], 1):
            t = t_lo + (t_hi - t_lo) * lc[pos] / lc[-1]
            arc[k] = t - perim if k < lo else t           # past the start: the arc the ring's own numbering gives
        stretch.append(round((t_hi - t_lo) / lc[-1], 4))
    return arc, stretch


def _keep_order(by_block, old_by_block):
    """THE ORDER PIN: each block's triangles in the unedited island's order. The grass triangulation numbers the
    coast's points first and the lattice after them, so an edit that adds or loses a crest cut renumbers every point
    and the triangles come out in another order -- the same triangles, so the same land, but other bytes (the critic's
    measurement: three untouched blocks of a pinned notch differed in order alone), and the editor's put-back judges
    a block by its bytes. A triangle the unedited island also had (its corners, texture, kind: every float equal) takes
    that island's place in the block; any other follows, SORTED by its own floats (as is every triangle of a block
    the unedited island did not have). A block the edit did not reach is then the unedited block byte for byte. Only
    an edit's mint is reordered: a mint without edits never comes here.

    Why sorted, not in the triangulation's own order: that order is the whole ring's numbering, so a second edit far
    away renumbered the first's new triangles, and the smoothed normals (a sum over each corner's triangles, in order)
    changed in their last bits -- adding an edit re-wrote blocks only an earlier edit had reached (the review's
    measurement: [A] then [A, B] changed 24 to 138 tris round A, 47u to 141u from B, with the grass tiles' own share,
    ``grassland.assign_mains_pinned``). Sorted, a new triangle's place is its own."""
    out = {}
    for blk, items in by_block.items():
        old = old_by_block.get(blk)
        if not old:
            out[blk] = sorted(items)
            continue
        where = collections.defaultdict(list)
        for k, it in enumerate(old):
            where[it].append(k)
        used = collections.Counter()
        kept, new = [], []
        for it in items:
            slots = where.get(it)
            if slots is not None and used[it] < len(slots):
                kept.append((slots[used[it]], it))
                used[it] += 1
            else:
                new.append(it)
        kept.sort(key=lambda s: s[0])
        out[blk] = [it for _s, it in kept] + sorted(new)
    return out


def _off_map_refusal(rows, ed):
    """The grid-bounds refusal for an island its coast edits took off the map (the island without them fits): a
    ``sketch.CoastEditRefused`` naming each PUSH whose stretch, as the edits leave the coast, has a point on an
    off-map row (``rows``, the gate's own), marked at the coast point it picked; "its coast edits" when no push's
    point is off the map (the footprint spilled past the coast itself). A pull never takes land off the map, so one
    that shares a point with an off-map push is not named."""
    from . import mesh as M
    from . import sketch as SK
    ring, recs = ed["ring"], ed["edits"]

    def row(z):
        return -math.floor(z / BLOCK) - 1

    def off(p):                                          # off in every row _split_at_borders could give the point: it
        z = p[1]                                         # reads a top edge as max - 1e-9 and a bottom edge as min, so
        return not any(0 <= row(v) < M.GRID_ROWS for v in (z, z - 1e-9))   # a point exactly on z 0 is on the map
    named = [n for n, idx in enumerate(ed.get("moved_by") or (), 1)
             if recs[n - 1]["depth"] > 0 and any(off(ring[i]) for i in idx)]

    def at(n):                                           # the point as the edit gave it (the record's 'at')
        return f"{n} at {recs[n - 1]['at'][0]:.1f}, {recs[n - 1]['at'][1]:.1f}"
    if len(named) == 1:
        who, them = f"coast edit {at(named[0])} pushes", "that stretch"
    elif named:
        who, them = f"coast edits {', '.join(at(n) for n in named[:-1])} and {at(named[-1])} push", "those stretches"
    else:
        who, them = "its coast edits push", "them"
    edges = [w for w, hit in (("top edge (world z 0)", any(r < 0 for r in rows)),
                              (f"bottom edge (world z {M.GRID_WORLD_Z_MIN})", any(r >= M.GRID_ROWS for r in rows)))
             if hit]
    return SK.CoastEditRefused(
        f"{who} the island off the map, past its {' and '.join(edges)}: the island would reach rows {list(rows)} "
        f"(the map's rows are 0..{M.GRID_ROWS - 1}), where without its coast edits it stays on the map. Push "
        f"{them} out less, or shape the coast further from the edge",
        [tuple(recs[n - 1]["picked"]) for n in named] or [tuple(r["picked"]) for r in recs])


def _edited_landmass(kw: dict, edits) -> dict:
    """:func:`build_landmass` with coast edits (rung C38): the island as ``kw`` mints it, with stretches of its coast
    pushed out or pulled in (``sketch.apply_coast_edits``: the ring point nearest each edit's point and the ring round
    it, along the outward normals, a zero-end-slope profile), and everything the edits did not reach AS IT WAS.

    A re-mint from an edited outline is local in geometry but not in texture or decals (the map's measurement: 25-27%
    of triangles kept their UVs). Three draws read the WHOLE island, and each is pinned to the unedited mint, which is
    built first from the same arguments (``_pins_out``: its cheap parts, no gates, no meshes) -- so a replay of the
    same row rebuilds the same pins:

    * THE ARC PIN -- the wall's rock U is the arc length round the coast from its first point, so a stretch that grew
      re-phased all the rock after it: :func:`_arc_override`.
    * THE MAINS PIN -- the grass tiles are one random stream over the cells in sorted order:
      ``grassland.assign_mains_pinned`` (the cells an edit makes new draw each from its own stream).
    * THE STAMP PIN -- the meadow decals are a shuffle over every cell: ``grassland.keep_stamps``; a decal whose ground
      the edit took is dropped and REPORTED (``coast_edit["stamps_dropped"]``), never re-placed elsewhere.
    * THE ORDER PIN -- :func:`_keep_order`, so a block the edit did not reach is its unedited bytes (and the new
      triangles sorted, so a block one edit reached keeps its bytes when another edit is added far away).

    So the pins hold against the unedited island AND against an earlier list of edits: [A] then [A, B] changes
    nothing far from B (``perf/coast_edit_identity.py incremental``). Not on an island with rolling relief: its
    ground eases to the cliff top over 12u, so it moves wherever the crest moves (refused in words).

    A ROLLED BLOB stays a blob: its edited points and their radii replace the blob's own (``_edit["blob"]``), and its
    crest stays the blob's radial inset wherever no edit reached, the very float it was; where one did, the crest
    turns toward the coast's own inward normal by the edit's weight (``_edit["crest"]``, ``sketch.blob_crest``: a
    radial crest stands the wall near vertical on a stretch that runs toward the centre). (Re-basing the blob onto a
    custom outline instead re-insets the whole crest along the normals -- the whole island repainted once, 505 of 588
    tris -- and ``rim_at`` is no clean seam for it: it also suppresses the lattice snap and changes the wall rule
    beside each fixed point.)

    The mint's own gates judge the result as they judge any island. Returns :func:`build_landmass`' dict plus
    ``"coast_edit"``: the edits (where each picked the coast), how many coast points moved, the rock's stretch per
    edited stretch, the decals kept and dropped, the radii (a blob's) and the seconds the unedited island's pins
    took."""
    import time
    from . import sketch as SK
    if kw["beach"] is not None:
        raise ValueError("a coast edit shapes a cliff coast: it does not apply to a beach mint")
    if kw["prefab_frame"]:
        raise ValueError("a coast edit is not measured under the prefab frame: edit the island without it")
    if not kw["cell_lip"]:
        raise ValueError("a coast edit builds on the cell-clipped lip (cell_lip=True)")
    if kw["rim_at"] or kw["shore_origin"]:
        raise ValueError("a coast edit does not apply to a coast joined to stock (rim_at / shore_origin)")
    if kw["relief_amp"] * G.GROUNDS[kw["ground"]].get("relief_scale", 1.0) != 0.0:
        # THE RELIEF FADE: rolling relief eases to nothing over the 12u inside the cliff top (grassland.relief_fade,
        # the weld), so wherever the crest moves the ground's height moves with it 12u inland, and the smoothed
        # normals carry it a triangle further (measured: ground changed 18 to 23u from the edited coast, and blocks
        # the edit did not reach changed bytes); the flat island is what an edit is measured to keep
        raise ValueError(f"a coast edit keeps the rest of the island as it was only on a flat island: rolling relief "
                         f"eases to the cliff top over its last {G.relief_fade.__kwdefaults__['fade_hi']:g}u, so "
                         "moving the coast would reshape the ground about 20u inland of the stretch. Mint the island "
                         "without the relief to shape its coast")
    t0 = time.perf_counter()
    pins = {}
    try:
        build_landmass(**kw, _pins_out=pins)
    except ValueError as e:
        raise ValueError(f"the island before its coast edits cannot be minted, so there is nothing to edit: {e}") from e
    pin_s = time.perf_counter() - t0
    cx, cz = kw["center"]
    ed = SK.apply_coast_edits(pins["outline"], edits, radii=pins["radii"], center=(cx, cz),
                              land_height=kw["land_height"], rim_run=kw["rim_run"])
    arc, stretch = _arc_override(ed["ring"], pins["cum"], pins["perim"], ed["moved"])
    edit = {"arc": arc, "perim": pins["perim"], "quad": pins["quad"], "ori": pins["ori"],
            "placements": pins["placements"], "order": pins["by_block"], "dropped": []}
    kw2 = dict(kw, stamps=None)                          # the decals come from the pins: no library to read
    if pins["radii"] is None:
        kw2["outline"] = ed["ring"]
    else:
        edit["blob"] = (ed["ring"], ed["radii"])
        edit["crest"] = ed["crest"]
    try:
        built = build_landmass(**kw2, _edit=edit)
    except ValueError as e:
        from . import mesh as M
        if "off_rows" not in edit or any(not 0 <= blk[1] < M.GRID_ROWS for blk in pins["by_block"]):
            raise                                        # another gate, or off the map unedited too: its words
        raise _off_map_refusal(edit["off_rows"], ed) from e

    def dropped(pl):
        oi, oj, wc, hc = pl[0], pl[1], pl[2], pl[3]
        return {"at": [round(4.0 * (oi + wc / 2.0), 2), round(4.0 * (oj + hc / 2.0), 2)], "cells": [wc, hc],
                "box": [4.0 * oi, 4.0 * oj, 4.0 * (oi + wc), 4.0 * (oj + hc)]}
    built["coast_edit"] = {"edits": ed["edits"], "moved": len(ed["moved"]), "stretch": stretch,
                           "stamps_kept": len(built["placements"]),
                           "stamps_dropped": [dropped(pl) for pl in edit["dropped"]],
                           "radii": ed["radii"], "pin_s": round(pin_s, 3)}
    return built


#: THE LIP-STREAK DETECTOR's thresholds: a flat (|normal.y| > 0.5), real (area > 0.05 u^2) Terrain tri whose in-plane
#: 3D->UV Jacobian has a singular-value ratio over this is the streaked grass band (its map near rank 1). Stock's
#: disc-1 lip grass peaks at 5.8 (p50 2.00, the atlas's own 2:1); the pre-fix kit lip reached 1e33.
LIP_STREAK_RATIO = 20.0


def uv_streak(pts, uvs, *, ratio: float = LIP_STREAK_RATIO, min_area: float = 0.05, min_ny: float = 0.5):
    """THE LIP-STREAK DETECTOR on one tri: its singular-value ratio when it is flat, real and over ``ratio`` (inf when
    the map is rank 1 outright), else ``None``. ``pts`` = three (x, y, z), ``uvs`` = three (u, v)."""
    (ax, ay, az), (bx, by, bz), (qx, qy, qz) = pts
    e1, e2 = (bx - ax, by - ay, bz - az), (qx - ax, qy - ay, qz - az)
    n = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0])
    nl = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2)
    if nl / 2.0 <= min_area or abs(n[1]) / nl <= min_ny:
        return None
    l1 = math.sqrt(e1[0] ** 2 + e1[1] ** 2 + e1[2] ** 2)
    t1 = tuple(c / l1 for c in e1)                       # an in-plane orthonormal frame (t1, t2)
    t2 = (n[1] * t1[2] - n[2] * t1[1], n[2] * t1[0] - n[0] * t1[2], n[0] * t1[1] - n[1] * t1[0])
    t2 = tuple(c / nl for c in t2)
    dot = lambda a, b: a[0] * b[0] + a[1] * b[1] + a[2] * b[2]  # noqa: E731
    e11, e12, e21, e22 = dot(e1, t1), dot(e2, t1), dot(e1, t2), dot(e2, t2)
    det_e = e11 * e22 - e12 * e21
    (u0, v0), (u1, v1), (u2, v2) = uvs
    d11, d12, d21, d22 = u1 - u0, u2 - u0, v1 - v0, v2 - v0
    j11 = (d11 * e22 - d12 * e21) / det_e                # J = D E^-1
    j12 = (-d11 * e12 + d12 * e11) / det_e
    j21 = (d21 * e22 - d22 * e21) / det_e
    j22 = (-d21 * e12 + d22 * e11) / det_e
    f2 = j11 ** 2 + j12 ** 2 + j21 ** 2 + j22 ** 2       # sigma1^2 + sigma2^2
    dj = abs(j11 * j22 - j12 * j21)                      # sigma1 * sigma2
    root = math.sqrt(max(f2 * f2 - 4.0 * dj * dj, 0.0))
    s1, s2 = math.sqrt((f2 + root) / 2.0), math.sqrt(max((f2 - root) / 2.0, 0.0))
    r = s1 / s2 if s2 > 0.0 else math.inf
    return r if r > ratio else None


def lip_streak_tris(built: dict, **kw) -> list:
    """Every :func:`uv_streak` tri of a :func:`build_landmass` result, as ``[(ratio, area, (cx, cz), fam), ...]``."""
    gpos, gtris, gmeta = built["world"]["pos"], built["world"]["tris"], built["world"]["meta"]
    out = []
    for tri, (_blk, _idall, fam, uvv) in zip(gtris, gmeta):
        pts = [gpos[v] for v in tri]
        r = uv_streak(pts, uvv, **kw)
        if r is not None:
            e1 = [pts[1][k] - pts[0][k] for k in range(3)]
            e2 = [pts[2][k] - pts[0][k] for k in range(3)]
            area = 0.5 * math.sqrt((e1[1] * e2[2] - e1[2] * e2[1]) ** 2 + (e1[2] * e2[0] - e1[0] * e2[2]) ** 2
                                   + (e1[0] * e2[1] - e1[1] * e2[0]) ** 2)
            out.append((r, area, (sum(p[0] for p in pts) / 3.0, sum(p[2] for p in pts) / 3.0), fam))
    return out


def _footprint_hit_test(gpos, gtris):
    """The footprint-holes probe of :func:`verify_landmass`: ``covers(px, pz)`` -- does any soup tri hold the point,
    within its barycentric slack of 0.02?

    With numpy, every tri is judged at once: each tri's sample-free terms are the loop's own subtractions and its
    ``d`` the loop's own sum of products, computed once; per sample the same operations follow in the same order
    (IEEE float64 ufuncs give Python's float results bit for bit, and numpy fuses no multiply-add). The loop broke
    at its first hit; ``any`` over all of them is the same answer, since each tri's test stands alone. A tri the
    loop skipped (``abs(d) < 1e-9``) is left out. Without numpy, the loop itself."""
    try:
        import numpy as np
    except ImportError:                                  # pragma: no cover -- the base install may carry no numpy
        np = None
    if np is None or not gtris:
        def covers(px, pz):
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
        return covers
    T = np.asarray(gtris, dtype=np.intp).reshape(-1, 3)
    X = np.asarray([v[0] for v in gpos], dtype=np.float64)
    Z = np.asarray([v[2] for v in gpos], dtype=np.float64)
    ax, az, bx, bz, cx, cz = X[T[:, 0]], Z[T[:, 0]], X[T[:, 1]], Z[T[:, 1]], X[T[:, 2]], Z[T[:, 2]]
    k_bc = bz - cz                                       # b[2]-c[2]
    k_ac = ax - cx                                       # a[0]-c[0]
    k_cb = cx - bx                                       # c[0]-b[0]
    d = k_bc * k_ac + k_cb * (az - cz)                   # ... + (c[0]-b[0])*(a[2]-c[2])
    keep = ~(np.abs(d) < 1e-9)                           # (a NaN d is kept, as the loop kept it: no w passes)
    k_bc, k_ac, k_cb, d, cx, cz = k_bc[keep], k_ac[keep], k_cb[keep], d[keep], cx[keep], cz[keep]
    k_ca = (cz - az[keep])                               # c[2]-a[2]

    def covers(px, pz):
        dx = px - cx                                     # px-c[0]
        dz = pz - cz                                     # pz-c[2]
        w0 = (k_bc * dx + k_cb * dz) / d
        w1 = (k_ca * dx + k_ac * dz) / d
        return bool(((w0 >= -.02) & (w1 >= -.02) & (1 - w0 - w1 >= -.02)).any())
    return covers


def verify_landmass(built: dict, *, sea_plane=None, land_height: float = 3.2,
                    texgates: bool = True, enforce_texgates: bool = False,
                    allow_texgates: bool = False, _sea_cuts=None) -> dict:
    """The offline gate suite over a :func:`build_landmass` result: watertight (cracks), the
    closed-surface once-edge audit (``open_edges`` / ``missing_faces`` -- no boundary above the y=0
    sea skirt), winding (down-facing / engine walk-filter fails, wall AND grass), on-grain (grass
    tris > 8u), footprint holes, per-family UV bounds, and -- when ``sea_plane`` is given -- the
    ENGINE PLACEMENT census per block
    (MISS must be 0 everywhere; the centre must ground on walkable grass). Returns a report dict with
    ``clean``.

    THE TEXTURE + SEA GATES (``texgates=True``, the default -- the Rung-F UV/relief fold-back,
    2026-07-25): :func:`ff9mapkit.world.texgates.texture_sea_gates` also runs over the just-minted
    BlockMesh set and lands in ``report["texgates"]`` -- zero-uv-area, THE ONE-WINDOW-PER-TRI LAW
    (judged against ``built["mains_field"]``, the field this very mint emitted through),
    family mains-rect membership, and -- only when ``sea_plane`` is given -- the 3-predicate sea
    gate. They follow :func:`~ff9mapkit.world.transplant.wang_carry_gate`'s policy: **WARN by
    default** (``ok`` stays True, ``warn`` surfaces the finding, ``clean`` is unaffected),
    ``enforce_texgates=True`` folds a failure into ``clean``, ``allow_texgates=True`` waives even
    then. Purely read-only -- it mutates no byte of ``built`` and changes no output byte.

    ``lip_streaks`` counts :func:`lip_streak_tris` (THE LIP-STREAK DETECTOR, report-only: a cell-lip mint reads 0;
    a ``cell_lip=False`` or beach mint can read more, and ``clean`` does not move for it).

    THE SEA CUT ONCE PER BLOCK: each block's Sea4 is cut from ``sea_plane`` once and shared by the texture + sea
    gates and the placement census (it was cut for each); neither writes to a mesh. ``_sea_cuts`` (a dict, private to
    :func:`landmass`) receives the cuts, ``{blk: (cut_cells, under, sea)}``, so the Accept's
    :func:`_sea4_override` reuses them rather than cutting a third time."""
    from .extract import decode_id
    gpos = built["world"]["pos"]
    gtris = built["world"]["tris"]
    gmeta = built["world"]["meta"]
    ground = built.get("ground", "grass")
    gspec = G.GROUNDS[ground]
    g_topo = gspec["topo"]
    main_region = G.ground_main_region(ground)
    rock_lo_u = ROCK_U[0] + gspec["wall_du"]
    rock_hi_u = ROCK_U[1] + gspec["wall_du"]
    rock_lo_v = min(ROCK_V) + gspec["wall_dv"]
    rock_hi_v = max(ROCK_V) + gspec["wall_dv"]
    report = {}
    seen = {}
    cracks = 0
    for v in gpos:
        k = (round(v[0], 3), round(v[2], 3))
        if k in seen and abs(seen[k] - v[1]) > 1e-3:
            cracks += 1
        else:
            seen[k] = v[1]
    down = steep = big = oob = 0
    ground_slopes = []                                   # per-tri slope (deg) over walkable ground topo (relief gate)
    for tidx, tri in enumerate(gtris):
        a, b, c = gpos[tri[0]], gpos[tri[1]], gpos[tri[2]]
        ny2 = (b[2]-a[2])*(c[0]-a[0]) - (b[0]-a[0])*(c[2]-a[2])
        if ny2 <= 0:
            down += 1
        e1 = [b[k]-a[k] for k in range(3)]
        e2 = [c[k]-a[k] for k in range(3)]
        gn = [e1[1]*e2[2]-e1[2]*e2[1], e1[2]*e2[0]-e1[0]*e2[2], e1[0]*e2[1]-e1[1]*e2[0]]
        gl = math.sqrt(sum(q*q for q in gn)) or 1.0
        if gn[1]/gl <= 0.1:
            steep += 1                                   # the engine's walkmesh filter would drop it
        _, idall, fam, uvv = gmeta[tidx]
        topo = decode_id(int(round(idall)))["topograph"]
        if topo == g_topo:
            ground_slopes.append(math.degrees(math.acos(max(-1.0, min(1.0, abs(gn[1]) / gl)))))
            e = max(math.dist((a[0], a[2]), (b[0], b[2])), math.dist((b[0], b[2]), (c[0], c[2])),
                    math.dist((a[0], a[2]), (c[0], c[2])))
            if e > 8:
                big += 1
        lo_u, lo_v, hi_u, hi_v = (rock_lo_u - 1e-3, rock_lo_v - 1e-3, rock_hi_u + 1e-3, rock_hi_v + 1e-3) \
            if fam == "rock" else (main_region if fam == "main"
                                   else G.FAM_REGION.get(fam, G.FAM_REGION["?"]))
        for (u, v) in uvv:
            if not (lo_u - 1e-4 <= u <= hi_u + 1e-4 and lo_v - 1e-4 <= v <= hi_v + 1e-4):
                oob += 1
    # footprint holes: sample the rim polygon interior against the soup's XZ coverage
    was_land = built["was_land"]
    top = built["top"]
    xs = [p[0] for p in top]
    zs = [p[2] for p in top]
    holes = tot = 0
    covers = _footprint_hit_test(gpos, gtris)
    for i in range(30):
        for j in range(30):
            px = min(xs) + (max(xs) - min(xs)) * i / 29
            pz = min(zs) + (max(zs) - min(zs)) * j / 29
            if not was_land(px, pz):
                continue
            tot += 1
            if not covers(px, pz):
                holes += 1
    # THE CLOSED-SURFACE GATE (the seed-42 grass sliver, 2026-07-13): a position-welded once-edge
    # (an edge used by exactly one triangle) may lie ONLY on the sea-skirt boundary -- the y=0
    # outline ring, where the wall base lawfully meets the separate Sea4 plane part. Any once-edge
    # with a vertex above the waterline is a real crack/hole; a closed 3-cycle of them is the
    # one-missing-face signature the sampled ``holes`` grid cannot see (the shipped sliver was
    # ~1.7 u^2 -- far under the ~1.4u sample spacing).
    ecnt = collections.Counter()
    for tri in gtris:
        pts = [(round(gpos[v][0], 3), round(gpos[v][1], 3), round(gpos[v][2], 3)) for v in tri]
        for q in range(3):
            if pts[q] == pts[(q + 1) % 3]:
                continue                                 # a rounded-zero-length key is not an edge: the
            ecnt[tuple(sorted((pts[q], pts[(q + 1) % 3])))] += 1  # border clip mints ~0.0005u hairline
            # cut-vert pairs (real surface per THE HAIRLINE LAW; island E carries one at x=384)
    # a beach terrain lawfully ENDS at the sand seam (welded by the separate Beach1
    # part) -- once-edges with BOTH verts on the S chain are the beach analogue of
    # the y=0 skirt ring
    beach_seam = set()
    if built.get("beach"):
        beach_seam = {(round(p[0], 3), round(p[1], 3), round(p[2], 3))
                      for p in built["beach"]["chains"]["S"]}
    open_bad = [e for e, n in ecnt.items() if n == 1
                and not (e[0][1] <= 1e-3 and e[1][1] <= 1e-3)
                and not (e[0] in beach_seam and e[1] in beach_seam)]
    open_adj = collections.defaultdict(set)
    for ea, eb in open_bad:
        open_adj[ea].add(eb)
        open_adj[eb].add(ea)
    miss_faces = {tuple(sorted((p, q, r))) for p in open_adj for q in open_adj[p] for r in open_adj[q]
                  if r != p and p in open_adj[r]}
    # THE RELIEF SLOPE ENVELOPE (2026-07-21): the walkable ground's per-tri slope p99 must stay under
    # the measured lowland-grass ceiling MAX_FLANK (28.6 deg). A FLAT mint reads p99 = 0 (every ground
    # tri is horizontal), so this is vacuously clean for every frozen identity baseline; it only bites
    # an OPT-IN relief mint whose amplitude was pushed off the calibrated band.
    ss = sorted(ground_slopes)
    if ss:
        kk = (len(ss) - 1) * 0.99
        lo = int(math.floor(kk))
        main_slope_p99 = ss[lo] if lo >= len(ss) - 1 else ss[lo] + (ss[lo + 1] - ss[lo]) * (kk - lo)
    else:
        main_slope_p99 = 0.0
    report.update(cracks=cracks, down_facing=down, walk_filter_fails=steep, grass_over_8u=big,
                  uv_out_of_region=oob, holes=holes, holes_sampled=tot,
                  open_edges=len(open_bad), missing_faces=len(miss_faces),
                  main_slope_p99=round(main_slope_p99, 2), lip_streaks=len(lip_streak_tris(built)))

    # the coastline SHAPE gate: the generated outline must sit inside the measured FF9 language
    # (real disc-1 coasts: med turn 22 deg/8u, corner(45-80) 15%, acute(>=80) 7%)
    from . import mesh as _M
    shape = _M.outline_shape_stats(built["outline"])
    shape["ok"] = 8.0 <= shape["med_turn"] <= 35.0 and shape["acute"] <= 0.12 and shape["max_turn"] < 150.0
    report["shape"] = shape

    sea_cuts = {} if _sea_cuts is None else _sea_cuts

    def _sea4(blk, bm, cut_cells):
        """The block's Sea4 cut, once per block: a pure function of the plane, the block, the cut cells and
        ``bm``'s positions (the gates below only read it)."""
        got = sea_cuts.get(blk)
        if got is not None and got[0] == cut_cells and got[1] is bm:
            return got[2]
        sea = _cut_plane(sea_plane, blk[0], blk[1], cut_cells, bm)
        sea_cuts[blk] = (cut_cells, bm, sea)
        return sea

    def _meshlist(blk, bm):
        """The block's full deploy part list (Terrain + the sea/beach parts) in the engine's
        scan order (``placement.build_meshlist`` owns the sort -- audit rec 11; the beach
        branch used to hand-append Beach1 LAST, after every sea) -- ONE construction shared
        by the placement census and THE TEXTURE + SEA GATES below. Requires ``sea_plane``."""
        from . import mesh as M
        bx, by = blk
        beach = built.get("beach")
        is_beach = beach is not None and tuple(beach["block"]) == blk
        hid = lambda nm: M.hidden_block_mesh(name=nm, disc=bm.disc, x=bx, y=by)  # noqa: E731
        parts = {"Object": hid("Object"), "Terrain": bm,
                 "Sea1": hid("Sea1"), "Sea2": hid("Sea2"), "Sea3": hid("Sea3"),
                 "Sea4": None if is_beach else _sea4(blk, bm, frozenset()), "Sea5": hid("Sea5")}
        if is_beach:                                     # (its uncut-cells plane was cut only to be replaced here)
            parts.update(
                Sea1=_part_blockmesh("Sea1", blk, beach["sea1"], bm.disc),
                Sea2=_part_blockmesh("Sea2", blk, beach["wash"], bm.disc),
                Sea4=_sea4(blk, bm, beach["sea4_cut"]),
                Sea5=_part_blockmesh("Sea5", blk, beach["sea5"], bm.disc),
                Beach1=_part_blockmesh("Beach1", blk, beach["foam"], bm.disc))
        return P.build_meshlist(parts)

    # THE TEXTURE + SEA GATES (read-only; WARN unless enforce_texgates). The sea half needs the
    # real part list, so it runs only when a sea_plane was supplied -- the texture half always does.
    texgate_list = []
    if texgates:
        from . import texgates as TG
        blocks_in = ({blk: _meshlist(blk, bm) for blk, bm in built["blocks"].items()}
                     if sea_plane is not None
                     else {blk: [("Terrain", bm)] for blk, bm in built["blocks"].items()})
        texgate_list = TG.texture_sea_gates(blocks_in, set(built["blocks"]),
                                            quad_ori=built.get("mains_field"),
                                            enforce=enforce_texgates, allow=allow_texgates,
                                            sea=sea_plane is not None)
        report["texgates"] = texgate_list

    place_reports = {}
    if sea_plane is not None:
        cx, cz = built["center"]
        for blk, bm in built["blocks"].items():
            bx, by = blk
            meshlist = _meshlist(blk, bm)
            cen = P.census(meshlist, frame="block_local")
            entry = {"counts": cen["counts"], "miss": len(cen["miss"]),
                     "stacked": len(cen["stacked"])}
            lx, lz = cx - BLOCK * bx, cz + BLOCK * (by + 1) - BLOCK
            if 0.0 <= lx <= BLOCK and -BLOCK <= lz <= 0.0:
                gy, nm, _, topo = P.place(meshlist, lx, lz)
                entry["centre"] = (round(gy, 2), nm, topo)
                entry["centre_ok"] = nm == "Terrain" and topo == g_topo
            place_reports[blk] = entry
        report["placement"] = place_reports
    report["clean"] = (cracks == 0 and down == 0 and steep == 0 and big == 0 and oob == 0 and holes == 0
                       and len(open_bad) == 0 and shape["ok"] and main_slope_p99 <= MAX_FLANK + 1e-6
                       and all(e["miss"] == 0 and e.get("stacked", 0) == 0
                               and e.get("centre_ok", True) for e in place_reports.values())
                       # WARN-default: every texgate's own ``ok`` is True unless enforce_texgates
                       and all(g["ok"] for g in texgate_list))
    return report


# --------------------------------------------------------------------------- deploy

def _part_blockmesh(part, blk, tris, disc, label_x=None):
    """World-frame ``[(pos, nrm, uv, tan) x3]`` tris -> a block-local BlockMesh
    (the beach's Sea1/Sea2/Sea5/Beach1 parts). ``blk`` is the UNWRAPPED key the local conversion
    runs against; ``label_x`` (default: ``blk[0]``) is the wrapped column the identity carries."""
    from .extract import BlockMesh, CH_POS, CH_NRM, CH_UV, CH_TAN
    bx, by = blk
    lx = bx if label_x is None else label_x
    pos, nrm, uv, tan, flat, tidx = [], [], [], [], [], []
    for t3 in tris:
        base = len(pos)
        for (p, n, u, t4) in t3:
            pos.append([p[0] - BLOCK * bx, p[1], p[2] + BLOCK * by])
            nrm.append(list(n))
            uv.append([u[0], u[1]])
            tan.append(list(t4))
            flat.append(len(pos) - 1)
        tidx.append([base, base + 1, base + 2])
    return BlockMesh(name=f"Block[{lx}][{by}] {part}", disc=disc, x=lx, y=by, lod="0_1",
                     vcount=len(pos), stride=48,
                     channels={CH_POS: (0, 3), CH_NRM: (12, 3), CH_UV: (24, 2), CH_TAN: (32, 4)},
                     chan_arrays={CH_POS: pos, CH_NRM: nrm, CH_UV: uv, CH_TAN: tan},
                     flat_index=flat, tris=tidx, raw_vbuf=b"", raw_ibuf=b"", use32=True,
                     submeshes=[])


#: The cover index's cell (u). A power of two, so ``x / _COVER_CELL`` is exact and ``floor`` of it is monotone in x:
#: a row whose AABB holds x is always in the bucket of x's cell.
_COVER_CELL = 8.0
_COVER_MAX_CELLS = 4096          # a query box over more cells than this walks the rows instead (same rows, same order)


class _TriCover(list):
    """:func:`_xz_tri_cover`'s rows (a plain list of them), plus an index over them, built once.

    ``grid`` maps a ``_COVER_CELL`` cell to the ascending indices of the rows whose AABB touches it (``None`` when a
    row's AABB is not finite: then every query walks the whole list, as before). ``ccw`` and ``flat`` are each row's
    :func:`_ccw` corners and its plan-degenerate test, the very calls :func:`_xz_uncovered_area` made per query.
    THE INDEX IS AN ACCELERATOR, NEVER A FILTER: a query takes the rows of the cells its point or box touches, in the
    ORIGINAL row order, and still runs each row's own AABB reject -- so the rows that pass are exactly the rows the
    full walk passes, in the same order (the area clipping is order-sensitive in float). Build a fresh cover for
    a changed mesh: the index does not follow edits to the list."""

    def __init__(self, rows):
        super().__init__(rows)
        self.ccw = []
        self.flat = []
        grid = {}
        for k, (minx, maxx, minz, maxz, a, b, c) in enumerate(self):
            self.flat.append(abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) < 1e-12)
            self.ccw.append(_ccw((a, b, c)))
            if grid is None:
                continue
            if not all(math.isfinite(v) for v in (minx, maxx, minz, maxz)):
                grid = None                              # a NaN/inf corner: no index, the full walk decides
                continue
            gx0, gx1 = math.floor(minx / _COVER_CELL), math.floor(maxx / _COVER_CELL)
            gz0, gz1 = math.floor(minz / _COVER_CELL), math.floor(maxz / _COVER_CELL)
            if (gx1 - gx0 + 1) * (gz1 - gz0 + 1) > _COVER_MAX_CELLS:
                grid = None                              # a corrupt far corner: filing it would take minutes (the
                continue                                 # walk answers at once, as it always did)
            for gx in range(gx0, gx1 + 1):
                for gz in range(gz0, gz1 + 1):
                    grid.setdefault((gx, gz), []).append(k)
        self.grid = grid

    def at_point(self, x, z):
        """The indices of the rows whose AABB can hold ``(x, z)`` (ascending), or ``None``: walk every row."""
        if self.grid is None or not (math.isfinite(x) and math.isfinite(z)):
            return None
        return self.grid.get((math.floor(x / _COVER_CELL), math.floor(z / _COVER_CELL)), ())

    def in_box(self, lox, hix, loz, hiz):
        """The indices of the rows whose AABB can meet the box (ascending, each once), or ``None``: walk every row."""
        if self.grid is None or not all(math.isfinite(v) for v in (lox, hix, loz, hiz)):
            return None
        gx0, gx1 = math.floor(lox / _COVER_CELL), math.floor(hix / _COVER_CELL)
        gz0, gz1 = math.floor(loz / _COVER_CELL), math.floor(hiz / _COVER_CELL)
        if (gx1 - gx0 + 1) * (gz1 - gz0 + 1) > _COVER_MAX_CELLS:
            return None
        grid = self.grid
        if gx0 == gx1 and gz0 == gz1:
            return grid.get((gx0, gz0), ())
        got = set()
        for gx in range(gx0, gx1 + 1):
            for gz in range(gz0, gz1 + 1):
                got.update(grid.get((gx, gz), ()))
        return sorted(got)


def _xz_tri_cover(bm):
    """The block's Terrain triangles projected to LOCAL XZ, as ``(minx, maxx, minz, maxz, a, b, c)``
    rows -- the footprint test used by THE SEA4-UNDER-LAND LAW. ``bm`` and the Sea4 plane share the
    block-local frame (both span x 0..BLOCK, z -BLOCK..0), so no world transform is needed. The rows come as a
    :class:`_TriCover` (a list, indexed for :func:`_xz_inside` and :func:`_xz_uncovered_area`)."""
    from .extract import CH_POS
    P = bm.chan_arrays[CH_POS]
    rows = []
    for tri in bm.tris:
        a, b, c = (P[tri[0]][0], P[tri[0]][2]), (P[tri[1]][0], P[tri[1]][2]), (P[tri[2]][0], P[tri[2]][2])
        rows.append((min(a[0], b[0], c[0]), max(a[0], b[0], c[0]),
                     min(a[1], b[1], c[1]), max(a[1], b[1], c[1]), a, b, c))
    return _TriCover(rows)


def _xz_inside(cover, x, z) -> bool:
    """Is ``(x, z)`` inside any triangle of ``cover``? Barycentric, sign-agnostic (the land mesh's
    winding is not guaranteed), with an AABB reject first. A :class:`_TriCover` is asked only the rows of the
    point's cell -- every row whose AABB holds the point is among them, so the answer is the full walk's."""
    ks = cover.at_point(x, z) if isinstance(cover, _TriCover) else None
    for minx, maxx, minz, maxz, a, b, c in (cover if ks is None else [cover[k] for k in ks]):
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


SEA_CUT_EPS_AREA = 1e-3          # u^2 of a sea tri left uncovered below which it counts as wholly under land
#                                  (shared-edge float slivers are ~1e-12; the round-23 cove wedge was ~0.5)


def _clip_halfplane(poly, a, b):
    """``poly`` (a convex polygon, CCW, list of (x, z)) cut to the left of the directed line ``a``->``b``."""
    # Each vertex's side is measured once, by the edge's own expression operand for operand: vertex i's ``sq`` was
    # vertex i+1's ``sp`` -- the same floats from the same operations -- so it is read back, not measured again.
    out = []
    n = len(poly)
    ax, az = a[0], a[1]
    dx, dz = b[0] - ax, b[1] - az
    side = [dx * (p[1] - az) - dz * (p[0] - ax) for p in poly]
    for i in range(n):
        p, sp, sq = poly[i], side[i], side[(i + 1) % n]
        if sp >= 0:
            out.append(p)
        if (sp >= 0) != (sq >= 0):
            q = poly[(i + 1) % n]
            t = sp / (sp - sq)
            out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return out


def _poly_area(poly) -> float:
    # the same terms, in the same order, into the same ``sum`` (a list rather than a generator: sum reads it alike)
    return 0.5 * sum([p[0] * q[1] - q[0] * p[1] for p, q in zip(poly, poly[1:] + poly[:1])])


def _ccw(tri):
    return list(tri) if _poly_area(tri) >= 0 else [tri[0], tri[2], tri[1]]


def _xz_uncovered_area(cover, tri) -> float:
    """The plan area of the tri ``tri`` ((x, z) corners) that NO triangle of ``cover`` covers: the tri minus each
    overlapping cover tri in turn, by exact convex clipping (a convex region minus a convex tri is at most three convex
    pieces: the parts outside each of its edges). Pure Python -- the base install carries no geometry library."""
    xs, zs = [p[0] for p in tri], [p[1] for p in tri]
    lox, hix, loz, hiz = min(xs), max(xs), min(zs), max(zs)
    pieces = [_ccw(tri)]
    # a _TriCover hands over only the rows its box's cells hold (ascending = the original order) and each row's own
    # degenerate test and _ccw corners, computed once at build; a plain list is walked whole, as before
    ks = cover.in_box(lox, hix, loz, hiz) if isinstance(cover, _TriCover) else None
    if ks is None:
        rows = ((k, row) for k, row in enumerate(cover))
        flat = ccw = None
    else:
        rows = ((k, cover[k]) for k in ks)
        flat, ccw = cover.flat, cover.ccw
    for k, (minx, maxx, minz, maxz, a, b, c) in rows:
        if maxx < lox or minx > hix or maxz < loz or minz > hiz:
            continue
        if (flat[k] if flat is not None
                else abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) < 1e-12):
            continue                                     # a plan-degenerate (vertical) cover tri covers nothing
        ct = ccw[k] if ccw is not None else _ccw((a, b, c))
        nxt = []
        for poly in pieces:
            rest = poly
            for k in range(3):                           # peel off the part outside each edge of the cover tri
                e0, e1 = ct[k], ct[(k + 1) % 3]
                outside = _clip_halfplane(rest, e1, e0)
                if len(outside) >= 3 and _poly_area(outside) > 1e-12:
                    nxt.append(outside)
                rest = _clip_halfplane(rest, e0, e1)
                if len(rest) < 3:
                    break
        pieces = nxt
        if not pieces:
            return 0.0
    return sum(_poly_area(p) for p in pieces)


def _sea4_override(plane, bx, by, cut_cells, under, wbx, cut=None):
    """The block's Sea4 override: the cut plane, or -- when the land footprint consumed the WHOLE
    plane -- a hidden blanking stub.

    ``cut``: :func:`verify_landmass`' own cut of this block, ``(cut_cells, under, sea)`` (its ``_sea_cuts`` entry),
    taken in place of cutting again when it was cut from these very cells and this very ``under`` -- the cut reads
    only ``under``'s positions, which nothing between the verify and the write moves (``stamp_area`` sets tangent
    x). It is relabelled to ``wbx`` and its vertex lists copied, exactly what ``_cut_plane(..., label_x=wbx)``
    returns.

    THE INTERIOR-BLOCK SEA (found by the first continent-scale mint, r144 at (1520,-464),
    2026-08-28): every prior mint (r20..r72) kept some sea in every footprint block, so
    ``_cut_plane`` never came back empty and the 0-vert mesh sailed into ``write_ff9mesh``'s
    loader-range refusal mid-deploy, stranding a partial write. A fully-interior land block's
    correct sea is NONE -- but the file must still exist: the cell's ``Donor.txt`` diverts it to
    the donor prefab, and an UN-overridden part FREE-RIDES that donor's own geometry verbatim
    (the free-ride trap), which here would render the donor's real sea beneath our land. The
    blanking stub is exactly how ``HIDDEN_PARTS`` already suppresses the donor's other parts."""
    from . import mesh as M
    if cut is not None and cut[1] is under and cut[0] == cut_cells and cut[2].x == bx and cut[2].y == by:
        done = cut[2]
        sea = dataclasses.replace(done, x=wbx, name=f"Block[{wbx}][{by}] Sea4",
                                  chan_arrays={ci: [list(v) for v in arr] for ci, arr in done.chan_arrays.items()},
                                  flat_index=list(done.flat_index), tris=[list(t) for t in done.tris])
    else:
        sea = _cut_plane(plane, bx, by, cut_cells, under, label_x=wbx)
    if sea.vcount == 0:
        return M.hidden_block_mesh(name=f"Block[{wbx}][{by}] Sea4", disc=plane.disc, x=wbx, y=by)
    return sea


def _cut_plane(plane, bx, by, cut_cells, under=None, label_x=None, rule="area"):
    """The block's full-cell Sea4 plane MINUS the beach-claimed lattice cells (the ladder owns them:
    undropped deep tiles under new bands are off-language) and MINUS everything under ``under``'s
    footprint.

    **THE SEA4-UNDER-LAND LAW.** A deep-sea plane must never span beneath land. The ground query
    (:func:`ff9mapkit.world.placement.place`) rejects any triangle hit ABOVE the ray origin, and a
    sea-level actor casts from only ``y + 2.34375`` -- so on land standing at y=3.2 every Terrain
    tri is rejected and the ray falls through to whatever sits underneath. Leave the plane whole and
    it reads deep sea (topo 57), which is why a boat sailed straight through the Rung-5a island.
    Cut it and the sea-level ray MISSES instead, and a water-area miss IS the engine's invisible
    vehicle wall (placement.py rule 2, airship-proven). This is why the fix is NOT a beach: cliff
    coasts and beach coasts alike simply must not have ocean underneath them.

    ``rule`` -- what "under land" means. ``"area"`` (every deployed Sea4): the tri's WHOLE AREA is covered, so a cove's
    inner corner keeps its water (canopystep/HOLES.md). ``"corners"``: all three corners are covered -- the census's
    MODEL of the sea (``interior.census_gate``), kept on purpose: there a hole the carve punched inside the land must
    lose the sea beneath it so the hole reads MISS, and an area test would keep that sea and hide the hole."""
    if rule not in ("area", "corners"):
        raise ValueError(f"_cut_plane rule {rule!r}: 'area' or 'corners'")
    from .extract import CH_POS, CH_NRM, CH_UV, CH_TAN
    ca = plane.chan_arrays
    cover = _xz_tri_cover(under) if under is not None else None
    pos, nrm, uv, tan, flat, tidx = [], [], [], [], [], []
    for tri in plane.tris:
        cxl = sum(ca[CH_POS][j][0] for j in tri) / 3.0
        czl = sum(ca[CH_POS][j][2] for j in tri) / 3.0
        cxw, czw = cxl + BLOCK * bx, czl - BLOCK * by
        if (math.floor(cxw / 4.0), math.floor(czw / 4.0)) in cut_cells:
            continue
        # CONSERVATIVE cut: drop the tri only when its WHOLE AREA is under land. A centroid test
        # removes tris that overhang the shoreline and tears a query/render hole just outside the
        # land -- caught by the placement census (MISS) the first time this was written that way.
        # "All three corners under land" is the same hole at a COVE'S INNER CORNER: on a concave
        # coast a half-tile's corners can all sit under the two walls while its middle spans the
        # cove's water (the round-23 sky wedges, studies/terrain-malleability/canopystep/HOLES.md).
        # The corner test stays as the cheap first filter; the area test decides (``rule="area"``).
        if cover is not None and all(_xz_inside(cover, ca[CH_POS][j][0], ca[CH_POS][j][2]) for j in tri) \
                and (rule == "corners"
                     or _xz_uncovered_area(cover, [(ca[CH_POS][j][0], ca[CH_POS][j][2]) for j in tri])
                     < SEA_CUT_EPS_AREA):
            continue
        base = len(pos)
        for j in tri:
            pos.append(list(ca[CH_POS][j]))
            nrm.append(list(ca[CH_NRM][j]))
            uv.append(list(ca[CH_UV][j]))
            tan.append(list(ca[CH_TAN][j]))
            flat.append(len(pos) - 1)
        tidx.append([base, base + 1, base + 2])
    # THE DUAL FRAME (seam wrap): the cut-cell reconstruction above needs the UNWRAPPED column
    # (cxw must land in the same continuous frame as the beach's sea4_cut cells), while the
    # returned identity must carry the WRAPPED label the engine can actually probe.
    lx = bx if label_x is None else label_x
    return dataclasses.replace(plane, x=lx, y=by, name=f"Block[{lx}][{by}] Sea4",
                               vcount=len(pos),
                               chan_arrays={CH_POS: pos, CH_NRM: nrm, CH_UV: uv, CH_TAN: tan},
                               flat_index=flat, tris=tidx, raw_vbuf=b"", raw_ibuf=b"")


def _sea_plane(disc: int = 1, game=None):
    from . import extract as X
    from . import mesh as M
    return M.fill_missing_grid_quads(X.read_block(*SEA_PLANE_SOURCE, disc=disc, part="sea4", game=game))


def _real_block_parts(blk, *, disc: int = 1, lod: str = "0_1", game=None) -> dict:
    """The REAL game's per-block mesh assets at ``blk`` as ``{part: tri_count}`` (empty = true open
    ocean, which renders from the shared SeaBlockPrefab). Non-empty means the block loads its OWN
    prefab -- and a sea-only prefab has no ``Terrain`` transform for the loose override to bind to,
    so an island fragment deployed there silently never renders (the (6,17) canvas incident,
    2026-07-12)."""
    from .transplant import PARTS, world_tris
    occ = {}
    for p in PARTS:
        n = len(world_tris(blk[0], blk[1], p, disc=disc, lod=lod, game=game))
        if n:
            occ[p] = n
    return occ


def _blob_radii(center, base_radius, seed, lobes):
    """A blob mint's per-angle radii (``build_landmass``' own outline call)."""
    from . import mesh as M
    if lobes >= 2:
        return M.multi_blob_outline(center[0], center[1], lobes=lobes, base_radius=base_radius, seed=seed,
                                    undulation=0.11)[1]
    return M.blob_outline(center[0], center[1], base_radius=base_radius, seed=seed, undulation=0.11,
                          n=max(96, int(math.ceil(base_radius * 1.6))), n_corners=3, corner_strength=0.26)[1]


def landmass(mod_folder: str, *, center=None, cell=None, sketch=None, base_radius: float = 24.0, seed=None,
             lobes: int = 1,
             land_height: float = 3.2, rim_run: float = 1.0, n_patches: int = 2, flat: bool = False,
             ground: str = "grass", relief_amp: float = 0.0, relief_seed=None,
             beach=None, donor=DEFAULT_DONOR, disc: int = 1, lod: str = "0_1",
             game=None, dry_run: bool = False, skip_mirror: bool = False,
             target_disc: int | None = None, all_sea_target: bool = False,
             coastnav: bool = True, coastnav_policy: str = "land-anywhere",
             allow_overwrite: bool = False, area: int | None = None, prefab_frame: bool = False,
             coast_edits=None) -> dict:
    """Build, GATE, and deploy a synthetic landmass. ``cell=(bx, by)`` centres it on that block;
    ``center=(wx, wz)`` places it anywhere (a multi-block landmass splits per block automatically).
    ``sketch=[(wx, wz), ...]`` mints the shape YOU drew instead of a seeded blob: its corners, in world units, are
    rounded and dressed into the kit's coast language by :func:`ff9mapkit.world.sketch.dress` (``seed`` picks the
    coast's wobble) and minted through the custom outline (``build_landmass(outline=)``, the river carry's mint);
    every gate below judges it as it judges a blob. A sketch places itself (no ``center`` / ``cell``), takes no
    ``lobes`` / ``beach`` / ``prefab_frame``, and ``base_radius`` does not apply.
    Raises ``ValueError`` with the report if any gate fails. Deploys per touched block: the ``Terrain``
    override + a hole-patched full-cell deep ``Sea4`` + blanked ``Object``/``Sea1/2/3/5`` + a ``Donor.txt``
    naming ``donor`` (must carry a Terrain transform for the s34 divert), then auto-mirrors the written
    overrides to Disc4 (THE DISC-4 GAP; pass ``skip_mirror=True`` to opt out). RELAUNCH / re-enter the world
    for a first-time block.

    THE COAST-NAV EMITTER DEFAULT (``coastnav``, on by default): after the deploy, the island's own
    sea overrides are stamped with vehicle navigation classes (:func:`ff9mapkit.world.coastnav.stamp`
    -- keel-block under land, the 3.5u standoff belt, landability per ``coastnav_policy``). Without it
    a fresh mint ships boat-permeable straddling triangles, no standoff and no get-off classes -- the
    R5d/R5e lesson, re-derived from scratch once already. Runs BEFORE the disc-4 mirror so the mirror
    carries the stamped bytes. ``coastnav_policy``: ``"land-anywhere"`` (default -- the Southern
    Ring's plateau-isle property) or ``"cliffs-refuse"`` (stock grammar: a shore with no low ground
    can be sailed to but never disembarked on).

    THE AREA (terrain study policy R1): the island's ground -- Terrain and the Beach1 sand -- is stamped with ``area``,
    default :data:`ff9mapkit.world.mesh.SAFE_ROAD_AREA` (14, the safe road: no random battles on kit ground under the
    s60 engine patch; reads "Lindblum Plateau"). The open-ocean target law means an island never joins stock land, so
    there is no host area to inherit. Its sea keeps area 0, as the stock ocean does. Mints used to stamp area 0: zone 0,
    Mist Continent battles on the grass and "Gunitas Basin" in the title.

    COAST EDITS (``coast_edits = [(x, z, width, depth), ...]``, rung C38): stretches of the island's coast pushed out
    or pulled in, the rest of it kept as it was (:func:`_edited_landmass`); either kind of island, flat (no
    ``relief_amp``). The island keeps
    its place (a drawn island's centre is its unedited coast's). The summary then says what each edit did and which
    meadow decals it took the ground of (``coast_edit``). None or empty: the mint without them, byte for byte."""
    from . import mesh as M
    from . import discmirror as DM
    from .terrain import minted_area
    stamp = minted_area(area)
    outline = None
    keep_order = True
    if sketch is not None:
        from . import sketch as SK
        if center is not None or cell is not None:
            raise ValueError("a sketch places itself: give sketch=, or center=/cell=, not both")
        if lobes != 1 or beach is not None or prefab_frame:
            raise ValueError("a sketched island takes no lobes, beach or prefab frame: its corners are its shape")
        if abs(float(rim_run) - SK.RIM_RUN) > 1e-9:
            raise ValueError(f"a sketched island keeps the default cliff run ({SK.RIM_RUN:g}): its tips are rounded "
                             "for that wall")
        sketch = [(float(x), float(z)) for x, z in sketch]
        if seed is None:
            seed = SK.default_seed(sketch)
        # ONE CANONICAL FRAME, as for a blob's centre below: the sketch whole, moved by the world's width until
        # its centre stands in [0, 1536)
        outline, center = SK.dress(sketch, seed=seed), None
        centre0 = SK.centre(outline)
        fold = centre0[0] // (BLOCK * M.GRID_COLS) * (BLOCK * M.GRID_COLS)
        if fold:
            sketch = SK.moved(sketch, -fold, 0.0)
            outline = SK.dress(sketch, seed=seed)
        ck = SK.check(outline)
        if not ck["ok"]:
            raise SK.SketchRefused(f"the sketch is not an island the mint can build: {ck['why']}", ck["where"])
        center = SK.centre(outline) if fold else centre0  # unfolded, the same outline: its centre is found already
        keep_order = SK.span(outline) <= SK.ORDER_SPAN   # past the pre-C35 cap: new land, the fast grass order
    elif center is None:
        if cell is None:
            raise ValueError("give center=(wx, wz), cell=(bx, by) or sketch=[(wx, wz), ...]")
        center = (BLOCK * cell[0] + BLOCK / 2, -BLOCK * cell[1] - BLOCK / 2)
    # canonicalize the centre into [0,1536): cx and cx+1536 name the SAME physical site, but the
    # relief noise field and the mains RNG run over UNWRAPPED coords, so they would mint
    # DIFFERENT terrain -- one canonical frame keeps a re-run reproducible from the recorded
    # summary (the summary's center is this canonical value).
    center = (center[0] % (BLOCK * M.GRID_COLS), center[1])
    built = build_landmass(center=center, base_radius=base_radius, seed=seed, lobes=lobes,
                           land_height=land_height, rim_run=rim_run, n_patches=n_patches,
                           stamps=None if flat else "auto",
                           ground=ground, relief_amp=relief_amp, relief_seed=relief_seed,
                           beach=beach, disc=disc, game=game, prefab_frame=prefab_frame, outline=outline,
                           keep_order=keep_order, coast_edits=coast_edits)
    # THE OPEN-OCEAN TARGET LAW (the world-transplant gate, ported here 2026-07-12): every
    # footprint block must be TRUE open ocean. No escape hatch -- on a sea-only real block the
    # Terrain override has no transform to bind to (the fragment silently never renders), and
    # on a real land block the island would replace real continent geometry.
    #
    # ``all_sea_target`` opts out, and ONLY a genuinely all-sea target grid may set it. The law is a
    # PROXY: it probes the REAL disc's per-block assets to infer "is the target grid's WMBlock IsSea?".
    # On a Path D world in BLANK mode that proxy is broken in both directions -- s75 forces IsSea on all
    # 480 cells, so every coord is lawful, yet the probe would refuse most of the grid purely because the
    # unrelated disc-1 map has land at those coords; and "a land block would be shredded" is impossible
    # by construction, since the bytes land in a namespace s74 keeps disjoint from the real tree.
    # DELIBERATELY NOT keyed on ``target_disc != disc``: in s75 CLONE mode the synthetic grid's IsSea
    # flags ARE the stock flags this probe measures, so the law stays exactly correct there and must keep
    # running. Folding the skip into the retarget would fail-OPEN on precisely the mode that needs it.
    # THE SEAM WRAP: both install-probing gates below MUST see the WRAPPED labels -- the real
    # map and the mod tree are keyed on them, and probing an unwrapped (-1, y) returns [] /
    # scans a filename that cannot exist, making both gates VACUOUSLY green on exactly the
    # seam-side blocks (the dunes-class hole, engine edition).
    wlabels = sorted({(M.wrap_block_col(bx), by) for (bx, by) in built["blocks"]})
    occupied = {} if all_sea_target else {blk: occ for blk in wlabels
                                          if (occ := _real_block_parts(blk, disc=disc, lod=lod, game=game))}
    if occupied:
        raise ValueError(
            f"landmass footprint touches REAL world block(s) {occupied} -- the island cannot "
            f"deploy there (a sea-only prefab has no Terrain transform to override; a land "
            f"block would be shredded). Shift --center or change --seed/--radius until every "
            f"touched block is empty open ocean.")

    # THE MOD-OVERWRITE GATE, back-ported. The law above probes the STOCK tree, which answers
    # "does the REAL game ship assets here" -- a different question from "is this target free".
    # `transplant._mod_overwrite_gate` closed exactly this hole on 2026-07-15 (the dunes-islet
    # incident: a target already holding a PRIOR MOD DEPLOY sailed through and was silently
    # overwritten), but this lane had copied the pre-fix shape three days earlier (see "ported
    # here 2026-07-12" above) and the fix was never propagated. Measured cost: a `world-island`
    # at the recorded Aldermarch centre passes the stock law with all 19 footprint blocks
    # "free" while six of them hold the owner-confirmed R4 bench, on both discs.
    wdisc = disc if target_disc is None else int(target_disc)
    M.mod_overwrite_gate(wlabels, mod_folder, disc=wdisc, lod=lod, game=game,
                         allow_overwrite=allow_overwrite, what="landmass footprint")
    plane = _sea_plane(disc, game)
    sea_cuts = {}                                        # the verify's Sea4 cuts, reused by the write below
    report = verify_landmass(built, sea_plane=plane, land_height=land_height, _sea_cuts=sea_cuts)
    if not report["clean"]:
        # name the failing placement probes too: the report minus 'placement' (it is long) once printed every
        # gate clean while a block's centre probe had failed -- an island centred on a block corner
        bad_place = {blk: {k: e[k] for k in ("miss", "stacked", "centre", "centre_ok") if k in e}
                     for blk, e in (report.get("placement") or {}).items()
                     if e["miss"] or e.get("stacked", 0) or not e.get("centre_ok", True)}
        reasons = refusal_reasons(report)
        advice = ("Move a corner or roll another --seed." if sketch is not None
                  else "Roll another --seed, or nudge --radius or the centre.")
        where = []
        if report.get("walk_filter_fails") and beach is None:
            if coast_edits:                              # an edited island: its own crest, as minted
                where = steep_wall_points(built["outline"], rim=built["rim"], land_height=land_height)
            else:
                where = steep_wall_points(built["outline"], center=built["center"],
                                          radii=None if outline is not None else _blob_radii(
                                              built["center"], base_radius, built["seed"], lobes),
                                          land_height=land_height, rim_run=rim_run)
        raise LandmassRefused(
            "landmass NOT CLEAN -- refusing to deploy: " + ("; ".join(reasons) or "a gate failed") + f". {advice} "
            f"Full report: { {k: v for k, v in report.items() if k != 'placement'} }"
            + (f"; failing placement probes: {bad_place}" if bad_place else ""), reasons=reasons, where=where)
    summary = {"op": "landmass", "center": list(built["center"]), "seed": built["seed"],
               "radius": base_radius, "blocks": [], "report": report, "area": stamp}
    if sketch is not None:
        summary.update(radius=None, sketch=[list(p) for p in sketch])
    if prefab_frame:
        summary["prefab_frame"] = list(built["prefab_frame"])
    if coast_edits:
        ce = built["coast_edit"]
        summary["coast_edits"] = [[float(v) for v in e] for e in coast_edits]
        summary["coast_edit"] = {k: ce[k] for k in ("edits", "moved", "stretch", "stamps_kept", "stamps_dropped",
                                                    "pin_s")}
    # THE READ/WRITE DISC SPLIT. `disc` stays the READ disc -- which stock tree the meshes, sea plane, stamps
    # and donor prefabs borrow real bytes from. It MUST remain 1 or 4: extract._worldmap_env has no other
    # `worldmap/disc{N}/` bundle tree to scan and raises for anything else. `target` is purely where the
    # produced overrides are DEPLOYED. The two differ only for a synthetic world (engine patch s74).
    target = disc if target_disc is None else int(target_disc)
    bch = built.get("beach")
    written = []
    for blk, bm in sorted(built["blocks"].items()):
        bx, by = blk
        # THE SEAM WRAP POINT. Geometry was built AND verified in continuous unwrapped world
        # coords (block-locals were computed against the unwrapped key, and 24*64 = the 1536u
        # world width, so the wrapped block's local frame is bit-identical); the engine's
        # namespace holds only wrapped labels (InitialX in [0,24) -- a Block[-1]/Block[24] file
        # is DEAD, never probed). Everything from here down that names, writes, stamps or
        # mirrors uses wbx; everything that reasons about the mint's own geometry (is_bch, the
        # sea4 cut cells) stays on the unwrapped key.
        wbx = M.wrap_block_col(bx)
        entry = {"block": [wbx, by], "verts": bm.vcount, "tris": len(bm.tris)}
        is_bch = bch is not None and tuple(bch["block"]) == blk
        if not dry_run:
            bmw = bm if wbx == bx else dataclasses.replace(bm, x=wbx, name=f"Block[{wbx}][{by}] Terrain")
            M.stamp_area(bmw, stamp["area"])
            written.append(M.deploy_override(bmw, mod_folder=mod_folder, game=game, lod=lod, disc=target, part="Terrain"))
            # THE SEA4-UNDER-LAND LAW -- the land footprint is cut from the plane on EVERY land block,
            # beach or cliff (see _cut_plane). Leaving it whole makes the island boat-permeable.
            sea = _sea4_override(plane, bx, by, bch["sea4_cut"] if is_bch else frozenset(), bm, wbx,
                                 cut=sea_cuts.get(blk))
            written.append(M.deploy_override(sea, mod_folder=mod_folder, game=game, lod=lod, disc=target, part="Sea4"))
            if is_bch:
                # the beach block: real ladder parts + the beach-bearing divert donor
                for part, key in (("Sea1", "sea1"), ("Sea2", "wash"),
                                  ("Sea5", "sea5"), ("Beach1", "foam")):
                    pbm = _part_blockmesh(part, blk, bch[key], disc, label_x=wbx)
                    if part == "Beach1":                   # walkable sand: the island's area (the sea keeps 0)
                        M.stamp_area(pbm, stamp["area"])
                    written.append(M.deploy_override(pbm, mod_folder=mod_folder, game=game, lod=lod, disc=target,
                                                     part=part))
                for part in ("Object", "Sea3"):
                    written.append(M.deploy_override(M.hidden_block_mesh(name=f"Block[{wbx}][{by}] {part}",
                                                                         disc=disc, x=wbx, y=by),
                                                     mod_folder=mod_folder, game=game, lod=lod, disc=target, part=part))
                written.append(M.deploy_donor_sidecar(bch["pins_from"][0], bch["pins_from"][1],
                                                      mod_folder=mod_folder, disc=target, x=wbx, y=by,
                                                      lod=lod, game=game))
                entry["beach"] = {"tris": {k: len(bch[k]) for k in
                                           ("foam", "wash", "sea1", "sea5")},
                                  "sea4_cut": len(bch["sea4_cut"]),
                                  "divert": list(bch["pins_from"])}
            else:
                for part in HIDDEN_PARTS:
                    written.append(M.deploy_override(M.hidden_block_mesh(name=f"Block[{wbx}][{by}] {part}",
                                                                         disc=disc, x=wbx, y=by),
                                                     mod_folder=mod_folder, game=game, lod=lod, disc=target, part=part))
                written.append(M.deploy_donor_sidecar(donor[0], donor[1], mod_folder=mod_folder, disc=target,
                                                      x=wbx, y=by, lod=lod, game=game))
        summary["blocks"].append(entry)
    if not dry_run and summary["blocks"]:
        if coastnav:
            # backup=False: the pre-stamp state is this very call's own output (re-run to reproduce).
            # The stamp mutates only files already in `written`, so the mirror below carries the
            # stamped bytes and Disc1/Disc4 parity holds without a second pass (DEFERRED: the
            # stamp's own auto-mirror stands down for it).
            from . import coastnav as CN
            summary["coastnav"] = CN.stamp(mod_folder, disc=target,
                                           cells=[tuple(b["block"]) for b in summary["blocks"]],
                                           policy=coastnav_policy, deploy=True, game=game,
                                           backup=False, skip_mirror=DM.DEFERRED)
        DM.auto_mirror(written, mod_folder=mod_folder, skip_mirror=skip_mirror)
    return summary

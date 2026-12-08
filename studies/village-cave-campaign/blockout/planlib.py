"""Ground plans: what a room's floor is, where its doors, arrival spots and people are.

A plan module (plans/<key>.py) builds one ``Plan``. The render (scenes/<key>.py, in Blender) and the
field wiring (wire.py) both read it, so the walkmesh is the floor the picture was rendered from.

Coordinates everywhere are (east, north) in FF9 world units = FF9's own (x, z). North (+z) is INTO the
picture, the camera stands to the south (-z). A person is 560 tall and about 100 wide; the player's centre
stops 80 units short of any walkmesh edge; two NPCs jam under 112 apart, an NPC and the player under 152.

Importing this module needs numpy only (it is imported inside Blender too). ``Plan.rasterize`` and the
walkmesh need scipy and run outside Blender: wire.py does that and leaves out/<key>/plan.npz, which the
Blender side loads.
"""
import math

import numpy as np

CELL = 10.0                      # raster cell, world units
WALK_RADIUS = 80.0               # the player's controller radius (cam.COLLISION_RADIUS_W)
FACE = {"south": 0, "west": 64, "north": 128, "east": 192}


# --------------------------------------------------------------------------- small geometry helpers
def smooth_path(pts, per=8):
    """Catmull-Rom through the points: (K, 2) -> ((K-1)*per+1, 2)."""
    p = np.asarray(pts, np.float64)
    if len(p) < 3:
        t = np.linspace(0, 1, per + 1)[:, None]
        return p[0] + (p[-1] - p[0]) * t
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(len(p) - 1):
        p0, p1, p2, p3 = q[i], q[i + 1], q[i + 2], q[i + 3]
        for k in range(per):
            t = k / per
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(p[-1])
    return np.array(out)


def rect(x0, z0, x1, z1):
    """An axis-aligned rectangle as a polygon (counter-clockwise seen from above)."""
    return [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]


def door_zone(edge, centre, half_width, depth):
    """The common door: a zone ``depth`` deep across one edge of the room, centred on ``centre`` along it.

    edge: 'south' (the front, toward the camera), 'north' (the back), 'west' or 'east'. ``centre`` is the
    x (south/north) or z (west/east) of the door's middle; the zone's outer edge is at ``edge_at``. Returns
    a function of the edge coordinate so plans read naturally: door_zone('south', 0, 300, 400)(-2600).
    The walk-out edge (q0->q1) comes first, as the kit wants.
    """
    def at(edge_at):
        c, h, e = centre, half_width, edge_at
        if edge == "south":
            return [(c - h, e), (c + h, e), (c + h, e + depth), (c - h, e + depth)]
        if edge == "north":
            return [(c + h, e), (c - h, e), (c - h, e - depth), (c + h, e - depth)]
        if edge == "west":
            return [(e, c + h), (e, c - h), (e + depth, c - h), (e + depth, c + h)]
        if edge == "east":
            return [(e, c - h), (e, c + h), (e - depth, c + h), (e - depth, c - h)]
        raise ValueError(edge)
    return at


def facing_vec(face):
    """FF9 facing byte -> (dx, dz) unit vector. 0 = south (toward the camera), 64 west, 128 north, 192 east."""
    a = face / 256.0 * 2 * math.pi
    return (-math.sin(a), -math.cos(a))


def _point_seg_dist(px, pz, a, b):
    ax, az = a
    bx, bz = b
    dx, dz = bx - ax, bz - az
    L2 = dx * dx + dz * dz
    t = np.clip(((px - ax) * dx + (pz - az) * dz) / L2, 0, 1) if L2 > 0 else 0.0
    return np.hypot(px - (ax + t * dx), pz - (az + t * dz))


def _inside_poly(px, pz, poly):
    """Even-odd point-in-polygon, vectorised over px, pz."""
    poly = np.asarray(poly, np.float64)
    inside = np.zeros(np.broadcast(px, pz).shape, bool)
    n = len(poly)
    for i in range(n):
        x1, z1 = poly[i]
        x2, z2 = poly[(i + 1) % n]
        if z1 == z2:
            continue
        cond = (z1 > pz) != (z2 > pz)
        xint = x1 + (pz - z1) * (x2 - x1) / (z2 - z1)
        inside ^= cond & (px < xint)
    return inside


# --------------------------------------------------------------------------- the walkable region
class Region:
    """A union of shapes minus cut-outs, applied in the order given (later shapes win)."""

    def __init__(self):
        self.ops = []                              # (sign, kind, args)

    def poly(self, pts):
        self.ops.append((+1, "poly", [tuple(map(float, p)) for p in pts]))
        return self

    def disc(self, centre, r):
        self.ops.append((+1, "disc", (tuple(map(float, centre)), float(r))))
        return self

    def ribbon(self, pts, half_width, per=8, smooth=True, caps=(False, False)):
        """A band ``half_width`` either side of a path (smoothed through the points). ``half_width`` may be
        a number or a function of t (0 at the first point, 1 at the last). ``caps`` = (start, end): True
        rounds that end off; False (the default) cuts it square across the path, so a path that runs off
        the edge of the picture stops exactly at its last point."""
        path = smooth_path(pts, per) if smooth and len(pts) > 2 else np.asarray(pts, float)
        self.ops.append((+1, "ribbon", (path, half_width, tuple(caps))))
        return self

    def cut_poly(self, pts):
        self.ops.append((-1, "poly", [tuple(map(float, p)) for p in pts]))
        return self

    def cut_disc(self, centre, r):
        self.ops.append((-1, "disc", (tuple(map(float, centre)), float(r))))
        return self

    def cut_ribbon(self, pts, half_width, per=8, smooth=True, caps=(True, True)):
        path = smooth_path(pts, per) if smooth and len(pts) > 2 else np.asarray(pts, float)
        self.ops.append((-1, "ribbon", (path, half_width, tuple(caps))))
        return self

    def bounds(self):
        xs, zs = [], []
        for _s, kind, a in self.ops:
            if kind == "poly":
                p = np.asarray(a)
                xs += [p[:, 0].min(), p[:, 0].max()]
                zs += [p[:, 1].min(), p[:, 1].max()]
            elif kind == "disc":
                (cx, cz), r = a
                xs += [cx - r, cx + r]
                zs += [cz - r, cz + r]
            else:
                path, hw, _caps = a
                w = hw if not callable(hw) else max(hw(t) for t in np.linspace(0, 1, 11))
                xs += [path[:, 0].min() - w, path[:, 0].max() + w]
                zs += [path[:, 1].min() - w, path[:, 1].max() + w]
        return min(xs), min(zs), max(xs), max(zs)

    def contains(self, x, z):
        """Exact (vector) membership, independent of any raster."""
        x, z = np.asarray(x, float), np.asarray(z, float)
        m = np.zeros(np.broadcast(x, z).shape, bool)
        for sign, kind, a in self.ops:
            if kind == "poly":
                hit = _inside_poly(x, z, a)
            elif kind == "disc":
                (cx, cz), r = a
                hit = np.hypot(x - cx, z - cz) <= r
            else:
                path, hw, caps = a
                hit = np.zeros_like(m)
                n = len(path)
                for i in range(n - 1):
                    w = hw if not callable(hw) else hw(i / max(n - 2, 1))
                    hit |= _point_seg_dist(x, z, path[i], path[i + 1]) <= w
                # a square end: drop everything beyond the end point, measured along the path's end direction
                for end, (p, q) in ((0, (path[0], path[min(2, n - 1)])), (1, (path[-1], path[max(-3, -n)]))):
                    if caps[end]:
                        continue
                    d = (q - p) / max(np.linalg.norm(q - p), 1e-9)
                    hit &= (x - p[0]) * d[0] + (z - p[1]) * d[1] >= 0
            m = (m | hit) if sign > 0 else (m & ~hit)
        return m


# --------------------------------------------------------------------------- the plan
class Plan:
    """Everything a room's ground plan says. Plans fill one in at import time; nothing here is slow."""

    def __init__(self, key):
        self.key = key
        self.walk = Region()            # where the player may walk (the walkmesh is cut from this)
        self.exits = {}                 # name -> zone quad [(x, z) * 4], walk-out edge first
        self.arrivals = {}              # entrance -> ((x, z), face); entrance 0 = [player] spawn
        self.npcs = {}                  # name -> ((x, z), face)
        self.events = {}                # name -> zone quad (an [[event]]/[[choice]] zone, logic in field.toml)
        self.markers = {}               # name -> (x, z): spots the field.toml uses (chest, save moogle, boss)
        self.pieces = {}                # object pass index (>= 10) -> (name, (x, z) the piece stands on)
        self.islands = []               # [((x, z), r, why)]: floor patches cut off from the walk, for NPCs to stand on
        self.notes = []                 # free text for the design doc: what this room is for

    # ---- declarations
    def exit(self, name, zone):
        self.exits[name] = [tuple(map(float, p)) for p in zone]

    def arrival(self, entrance, pos, face):
        self.arrivals[int(entrance)] = (tuple(map(float, pos)), int(face) % 256)

    def npc(self, name, pos, face=0):
        self.npcs[name] = (tuple(map(float, pos)), int(face) % 256)

    def event(self, name, zone):
        self.events[name] = [tuple(map(float, p)) for p in zone]

    def marker(self, name, pos):
        self.markers[name] = tuple(map(float, pos))

    def island(self, centre, r=70.0, why=""):
        """A small patch of walkmesh, CUT OFF from the walkable floor, for an NPC who stands where the player
        cannot go (behind a counter). Laid down after every cut, so it survives them.

        Why it is needed: the engine snaps every actor onto the walkmesh each frame and puts one that is on no
        triangle back where it last stood (FieldMapActorController.UpdateActiveTri -> ResetPos). An NPC placed
        off the floor therefore does not stay there: in HM_INN the Innkeeper and the Shopkeeper both ended up
        at one spot on the open floor, drawn inside each other. On an island the NPC stands on real triangles,
        and no edge joins the island to the floor, so the player can never walk onto it."""
        self.islands.append((tuple(map(float, centre)), float(r), why))

    def piece(self, index, name, foot):
        if index < 10:
            raise ValueError("front-piece pass indices start at 10 (0-9 are the plate)")
        self.pieces[int(index)] = (name, tuple(map(float, foot)))

    # ---- raster + walkmesh (CPython, scipy)
    def rasterize(self, pad=2500.0):
        """The walkable mask on a CELL grid, and the grid's frame: (mask[z, x], x0, z0)."""
        bx0, bz0, bx1, bz1 = self.walk.bounds()
        x0, z0 = math.floor((bx0 - pad) / CELL) * CELL, math.floor((bz0 - pad) / CELL) * CELL
        nx, nz = int((bx1 + pad - x0) / CELL) + 1, int((bz1 + pad - z0) / CELL) + 1
        xs = x0 + (np.arange(nx) + 0.5) * CELL
        zs = z0 + (np.arange(nz) + 0.5) * CELL
        X, Z = np.meshgrid(xs, zs)
        mask = self.walk.contains(X, Z)
        for (cx, cz), r, _why in self.islands:
            mask |= (X - cx) ** 2 + (Z - cz) ** 2 <= r * r
        return mask, x0, z0

    def walkmesh(self, boundary_step=140.0, interior_step=320.0, simplify=12.0):
        """Triangulate the walkable region -> (verts (N, 2), tris (M, 3), loops [list of (K, 2)]).

        A conforming Delaunay: the outline is resampled, interior points are scattered on a staggered
        grid, and any outline segment the triangulation lacks is split at its midpoint and the whole is
        re-triangulated, until every outline segment is a triangle edge. Then no triangle crosses the
        outline, so keeping the triangles whose centre is inside covers the floor exactly."""
        from scipy.spatial import Delaunay
        mask, x0, z0 = self.rasterize()
        loops = [_simplify(l, simplify) for l in _trace(mask, x0, z0)]
        loops = [l for l in loops if len(l) >= 3 and abs(_area(l)) > 4 * CELL * CELL]
        rings = [_resample(l, boundary_step) for l in loops]
        bnd = np.vstack(rings)
        bx0, bz0 = bnd.min(0)
        bx1, bz1 = bnd.max(0)
        gx, gz = np.meshgrid(np.arange(bx0, bx1, interior_step), np.arange(bz0, bz1, interior_step))
        g = np.stack([gx.ravel(), gz.ravel()], -1)
        g = g + ((np.arange(gx.shape[0])[:, None] % 2) * np.ones_like(gx)).ravel()[:, None] * np.array([interior_step / 2, 0])
        if len(g):
            g = g[_in_loops(g[:, 0], g[:, 1], loops)]
            g = g[_dist_to_loops(g, loops) > interior_step * 0.45]
        for _it in range(40):
            allp = np.vstack([np.vstack(rings), g]) if len(g) else np.vstack(rings)
            key = {}
            for i, p in enumerate(np.round(allp, 3)):
                key.setdefault((p[0], p[1]), i)
            uniq = sorted(set(key.values()))
            allp = allp[uniq]
            key = {(round(p[0], 3), round(p[1], 3)): i for i, p in enumerate(allp)}
            tri = Delaunay(allp).simplices
            edges = set()
            for a, b, c in tri:
                for u, v in ((a, b), (b, c), (c, a)):
                    edges.add((min(u, v), max(u, v)))
            missing = 0
            new_rings = []
            for r in rings:
                out = []
                n = len(r)
                for k in range(n):
                    a, b = r[k], r[(k + 1) % n]
                    out.append(a)
                    ia, ib = key[(round(a[0], 3), round(a[1], 3))], key[(round(b[0], 3), round(b[1], 3))]
                    if (min(ia, ib), max(ia, ib)) not in edges:
                        out.append((a + b) / 2)
                        missing += 1
                new_rings.append(np.array(out))
            if not missing:
                break
            rings = new_rings
            # interior points crowding a split segment would only force more splits: thin them
            if len(g):
                g = g[_dist_to_loops(g, [np.asarray(r) for r in rings]) > interior_step * 0.3]
        else:
            raise RuntimeError(f"{self.key}: the outline would not conform after 40 rounds of splitting")
        cen = allp[tri].mean(1)
        keep = _in_loops(cen[:, 0], cen[:, 1], loops)
        # twice each triangle's signed area: _orient writes the 2-D cross product out by hand, because numpy 2.5
        # removed np.cross on 2-D vectors (a ValueError; deprecated since 2.0)
        A = allp[tri]
        keep &= np.abs(_orient(A[:, 0], A[:, 1], A[:, 2])) > 1.0
        tris = tri[keep].copy()
        A = allp[tris]
        cw = _orient(A[:, 0], A[:, 1], A[:, 2]) < 0
        tris[cw] = tris[cw][:, [0, 2, 1]]
        used = np.unique(tris)
        remap = -np.ones(len(allp), int)
        remap[used] = np.arange(len(used))
        return allp[used], remap[tris], loops

    def dist_to_edge(self, pts, loops):
        return _dist_to_loops(np.asarray(pts, float).reshape(-1, 2), loops)

    # ---- checks (CPython)
    def check(self, loops, verts=None, tris=None):
        """Warnings about the plan, each a sentence. Empty list = clean."""
        w = []
        inside = lambda p: bool(_in_loops(np.array([p[0]]), np.array([p[1]]), loops)[0])  # noqa: E731
        d = lambda p: float(self.dist_to_edge([p], loops)[0])  # noqa: E731
        if 0 not in self.arrivals:
            w.append("no entrance-0 arrival: the field needs a default spawn (New Game and debug warps land there)")
        for ent, (p, _f) in sorted(self.arrivals.items()):
            if not inside(p):
                w.append(f"arrival {ent} at {p} is OFF the walkable floor (the player would strand)")
            elif d(p) < WALK_RADIUS + 20:
                w.append(f"arrival {ent} at {p} is only {d(p):.0f} from the floor's edge (want >= 100)")
            for name, zone in self.exits.items():
                zx = [q[0] for q in zone]
                zz = [q[1] for q in zone]
                if _inside_poly(np.array([p[0]]), np.array([p[1]]), zone)[0]:
                    w.append(f"arrival {ent} at {p} is INSIDE exit {name}: arriving would leave again at once")
                elif (min(zx) - 120 <= p[0] <= max(zx) + 120) and (min(zz) - 120 <= p[1] <= max(zz) + 120):
                    w.append(f"arrival {ent} at {p} is within 120 of exit {name}: one step and it fires")
        for name, zone in self.exits.items():
            z = np.asarray(zone)
            cen = z.mean(0)
            # a door zone must overlap the walkable floor, or it can never fire
            xs = np.linspace(z[:, 0].min(), z[:, 0].max(), 9)
            zs = np.linspace(z[:, 1].min(), z[:, 1].max(), 9)
            X, Z = np.meshgrid(xs, zs)
            inq = _inside_poly(X, Z, zone)
            onfloor = _in_loops(X[inq], Z[inq], loops)
            if not onfloor.any():
                w.append(f"exit {name} (centre {cen.round()}) does not overlap the walkable floor: it can never fire")
            else:
                # the player's centre can come no closer than 80 to the floor edge: is any of that reachable?
                reach = onfloor & (_dist_to_loops(np.stack([X[inq], Z[inq]], -1), loops) > WALK_RADIUS)
                if not reach.any():
                    w.append(f"exit {name}: every floor point inside it is within 80 of an edge; the player's "
                             "centre cannot reach it")
        names = list(self.npcs)
        on_island = lambda p: any(math.dist(p, c) <= r for c, r, _w in self.islands)  # noqa: E731
        for n in names:
            p, _f = self.npcs[n]
            if not inside(p):
                w.append(f"NPC {n} at {p} is off the floor: the engine snaps every actor onto the walkmesh and "
                         "moves one that is on no triangle back to where it last stood, so it will not stay "
                         "there. Stand it on P.island() if the player must not reach it.")
            elif on_island(p):
                pass                               # by design: a patch of its own, beyond the player's reach
            elif d(p) < WALK_RADIUS + 40:
                w.append(f"NPC {n} at {p} is only {d(p):.0f} from the floor's edge: the player cannot walk up to "
                         "them from that side and lint will call it a wall-hugger (want >= 120)")
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                a, b = self.npcs[names[i]][0], self.npcs[names[j]][0]
                dd = math.dist(a, b)
                if dd < 112:
                    w.append(f"NPCs {names[i]} and {names[j]} are {dd:.0f} apart: they jam (< 112)")
                elif dd < 250:
                    w.append(f"NPCs {names[i]} and {names[j]} are {dd:.0f} apart: reads cramped (< 250)")
        for n, (p, _f) in self.npcs.items():
            for ent, (q, _g) in self.arrivals.items():
                if math.dist(p, q) < 200:
                    w.append(f"NPC {n} is {math.dist(p, q):.0f} from arrival {ent}: the player lands on them")
        if verts is not None and tris is not None:
            A = verts[tris]
            area = np.abs(_orient(A[:, 0], A[:, 1], A[:, 2])).sum() / 2
            want = sum(_area(l) for l in loops)
            if want > 0 and area < 0.93 * want:
                w.append(f"the walkmesh covers {area / want * 100:.0f}% of the planned floor (holes left by the "
                         "triangulator: simplify the outline there)")
            comps = _components(tris, len(verts))
            want_comps = 1 + len(self.islands)
            if comps != want_comps:
                w.append(f"the walkmesh is in {comps} separate pieces, want {want_comps} (the floor"
                         + (f" + {len(self.islands)} island(s)" if self.islands else "")
                         + "): every floor spot must connect, and an island must not touch the floor")
            if len(tris) > 900:
                w.append(f"{len(tris)} walkmesh triangles is a lot (real fields run 40-400)")
        return w


# --------------------------------------------------------------------------- raster -> outline
def _trace(mask, x0, z0):
    """Boundary loops of a boolean raster, in world coordinates, filled side on the LEFT
    (outer loops counter-clockwise, holes clockwise, seen from above with +z up)."""
    m = np.pad(mask, 1).astype(bool)
    H, W = m.shape
    edges = {}
    # a filled cell (i, j) contributes each side whose neighbour is empty, directed with the cell on the left.
    # corners are (row, col) lattice points; row grows with z (north), col with x (east).
    ii, jj = np.nonzero(m)
    for i, j in zip(ii.tolist(), jj.tolist()):
        if not m[i - 1, j]:                      # the south side: west -> east
            edges.setdefault((i, j), []).append((i, j + 1))
        if not m[i, j + 1]:                      # the east side: south -> north
            edges.setdefault((i, j + 1), []).append((i + 1, j + 1))
        if not m[i + 1, j]:                      # the north side: east -> west
            edges.setdefault((i + 1, j + 1), []).append((i + 1, j))
        if not m[i, j - 1]:                      # the west side: north -> south
            edges.setdefault((i + 1, j), []).append((i, j))
    loops = []
    while edges:
        start = next(iter(edges))
        loop = [start]
        cur = start
        prev_dir = None
        while True:
            outs = edges[cur]
            if len(outs) == 1:
                nxt = outs.pop()
            else:                                # a saddle: keep the filled cells on the left -> turn left
                def turn(o):
                    d = (o[0] - cur[0], o[1] - cur[1])
                    if prev_dir is None:
                        return 0
                    return -(prev_dir[1] * d[0] - prev_dir[0] * d[1])
                outs.sort(key=turn)
                nxt = outs.pop()
            if not outs:
                del edges[cur]
            prev_dir = (nxt[0] - cur[0], nxt[1] - cur[1])
            cur = nxt
            if cur == start:
                break
            loop.append(cur)
        arr = np.array(loop, float)
        # lattice (row, col) -> world (x, z); the pad shifts by one cell
        world = np.stack([x0 + (arr[:, 1] - 1) * CELL, z0 + (arr[:, 0] - 1) * CELL], -1)
        loops.append(world)
    return loops


def _simplify(pts, tol):
    """Douglas-Peucker on a closed loop."""
    pts = np.asarray(pts, float)
    if len(pts) < 4:
        return pts
    # split at the two most distant points so the closed loop becomes two open chains
    i0 = 0
    i1 = int(np.argmax(np.hypot(*(pts - pts[0]).T)))

    def dp(chain):
        if len(chain) < 3:
            return chain
        a, b = chain[0], chain[-1]
        d = np.array([_point_seg_dist(p[0], p[1], a, b) for p in chain[1:-1]])
        k = int(np.argmax(d)) + 1
        if d[k - 1] > tol:
            return np.vstack([dp(chain[:k + 1])[:-1], dp(chain[k:])])
        return np.array([a, b])
    c1 = dp(pts[i0:i1 + 1])
    c2 = dp(np.vstack([pts[i1:], pts[:1]]))
    out = np.vstack([c1[:-1], c2[:-1]])
    return out


def _resample(loop, step):
    """Points along a closed loop, no further apart than ``step``, corners kept."""
    out = []
    n = len(loop)
    for i in range(n):
        a, b = loop[i], loop[(i + 1) % n]
        L = float(np.hypot(*(b - a)))
        k = max(1, int(math.ceil(L / step)))
        for t in range(k):
            out.append(a + (b - a) * (t / k))
    return np.array(out)


def _area(loop):
    x, z = loop[:, 0], loop[:, 1]
    return 0.5 * float(np.dot(x, np.roll(z, -1)) - np.dot(np.roll(x, -1), z))


def _in_loops(x, z, loops):
    inside = np.zeros(np.shape(x), bool)
    for l in loops:
        inside ^= _inside_poly(x, z, l)
    return inside


def _dist_to_loops(p, loops):
    p = np.asarray(p, float).reshape(-1, 2)
    best = np.full(len(p), np.inf)
    for l in loops:
        a = l
        b = np.roll(l, -1, axis=0)
        d = b - a
        L2 = np.maximum((d ** 2).sum(1), 1e-9)
        t = np.clip(((p[:, None, :] - a[None]) * d[None]).sum(-1) / L2[None], 0, 1)
        q = a[None] + t[..., None] * d[None]
        best = np.minimum(best, np.hypot(*(p[:, None, :] - q).transpose(2, 0, 1)).min(1))
    return best


def _cross(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _crosses(tri, segs):
    """Does any side of the triangle PROPERLY cross a boundary segment (shared endpoints excluded)?"""
    for k in range(3):
        p, q = tri[k], tri[(k + 1) % 3]
        a, b = segs[:, :2], segs[:, 2:]
        d1 = _orient(a, b, p)
        d2 = _orient(a, b, q)
        d3 = _orient(p, q, a)
        d4 = _orient(p, q, b)
        hit = (d1 * d2 < -1e-6) & (d3 * d4 < -1e-6)
        if hit.any():
            return True
    return False


def _orient(a, b, c):
    a, b, c = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float), np.asarray(c, float))
    return (b[..., 0] - a[..., 0]) * (c[..., 1] - a[..., 1]) - (b[..., 1] - a[..., 1]) * (c[..., 0] - a[..., 0])


def _components(tris, n):
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for a, b, c in tris:
        for u, v in ((a, b), (b, c)):
            ru, rv = find(int(u)), find(int(v))
            if ru != rv:
                parent[ru] = rv
    used = np.unique(tris)
    return len({find(int(i)) for i in used})


# --------------------------------------------------------------------------- terrain around the floor
def ground_field(plan, mask, x0, z0):
    """Distance (world units) from each raster cell to the walkable floor: 0 on it, growing outside.
    The Blender ground uses it to keep the floor flat at y = 0 and raise banks and walls beyond."""
    from scipy import ndimage
    return ndimage.distance_transform_edt(~mask) * CELL


def save_npz(path, plan, mask, x0, z0, verts, tris, loops):
    """What the Blender side needs: the raster, its distance field, the walkmesh and the outline."""
    dist = ground_field(plan, mask, x0, z0)
    lo = np.empty(len(loops), dtype=object)
    for i, l in enumerate(loops):
        lo[i] = np.asarray(l, float)
    np.savez_compressed(path, mask=mask, dist=dist.astype(np.float32), x0=x0, z0=z0, cell=CELL,
                        verts=verts, tris=tris, loops=lo)


def load_npz(path):
    d = np.load(path, allow_pickle=True)
    return {k: d[k] for k in d.files}

"""Ground plans: what a room's floor is, where its doors, arrival spots and people are.

A plan module (plans/<key>.py) builds one ``Plan``. The render (scenes/<key>.py, in Blender) and the
field wiring (wire.py) both read it, so the walkmesh is the floor the picture was rendered from.

Coordinates everywhere are (east, north) in FF9 world units = FF9's own (x, z). North (+z) is INTO the
picture, the camera stands to the south (-z). A person is 560 tall and about 100 wide; the player's centre
stops 80 units short of any walkmesh edge; two NPCs jam under 112 apart, an NPC and the player under 152.

Importing this module needs numpy only (it is imported inside Blender too). ``Plan.rasterize`` and the
walkmesh need scipy and run outside Blender: wire.py does that and leaves out/<key>/plan.npz, which the
Blender side loads.

FLOOR HEIGHT. A plan's floor is flat at height 0 unless it says otherwise: ``P.level(poly, h)`` lifts an area to h,
``P.ramp(a, b, h0, h1, half_width)`` climbs from h0 at a to h1 at b, ``P.rise(fn, poly)`` takes any function. Heights
are up-positive world units (a person is 560 tall); later shapes win where they overlap. They change no outline: the
walkable region is ``P.walk`` as before, and a height only says how high each part of it stands. Where two levels
meet without a ramp the floor would climb in one triangle, a wall the player walks up: cut a line between them
and let them meet only through ramps; ``Plan.check`` names any such place. A plan with no height shapes builds
exactly the walkmesh it built before.

The usual terraces, in order: ``P.terrace(poly, h)`` for each level, with the lower one running right up to the
foot of the upper one's wall; ``P.wall_line(line)`` along each such meeting; then ``P.stair(a, b, h0, h1, hw)`` for
each flight (it walls itself off from the floor beside it). The Blender ground (bl_block ``Stage.ground``) stands
every wall in the middle of its cut, and raises banks from the nearest floor's own height.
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


# --------------------------------------------------------------------------- the floor's height
class Heights:
    """How high the walkable floor stands at (x, z): 0 everywhere, then each shape in the order given (later
    shapes win where they overlap). Up-positive world units. numpy only (Blender reads it too)."""

    def __init__(self):
        self.ops = []                              # (kind, area, args); area = polygon, ("ribbon", ...) or None

    def __bool__(self):
        return bool(self.ops)

    def level(self, pts, h):
        self.ops.append(("level", [tuple(map(float, p)) for p in pts], float(h)))

    def ramp(self, a, b, h0, h1, half_width=None, pts=None):
        a, b = tuple(map(float, a)), tuple(map(float, b))
        area = [tuple(map(float, p)) for p in pts] if pts is not None else None
        self.ops.append(("ramp", area, (a, b, float(h0), float(h1), None if half_width is None else float(half_width))))

    def rise(self, fn, pts=None):
        self.ops.append(("rise", None if pts is None else [tuple(map(float, p)) for p in pts], fn))

    def at(self, x, z):
        x, z = np.asarray(x, float), np.asarray(z, float)
        h = np.zeros(np.broadcast(x, z).shape)
        for kind, area, arg in self.ops:
            if kind == "ramp":
                (ax, az), (bx, bz), h0, h1, hw = arg
                dx, dz = bx - ax, bz - az
                L2 = max(dx * dx + dz * dz, 1e-9)
                t = ((x - ax) * dx + (z - az) * dz) / L2
                if area is not None:
                    hit = _inside_poly(x, z, area)
                elif hw is not None:                # a band hw either side of a->b, square at both ends
                    hit = (t >= 0) & (t <= 1) & (np.abs((x - ax) * dz - (z - az) * dx) / math.sqrt(L2) <= hw)
                else:
                    hit = np.ones_like(h, bool)
                val = h0 + (h1 - h0) * np.clip(t, 0, 1)
            else:
                hit = np.ones_like(h, bool) if area is None else _inside_poly(x, z, area)
                val = arg if kind == "level" else np.asarray(arg(x, z), float)
            h = np.where(hit, val, h)
        return h

    def labels(self):
        """(centre (x, z), text) for each shape, for the plan picture."""
        out = []
        for kind, area, arg in self.ops:
            if kind == "level":
                out.append((np.mean(area, 0), f"h {arg:.0f}"))
            elif kind == "ramp":
                (ax, az), (bx, bz), h0, h1, _hw = arg
                out.append((((ax + bx) / 2, (az + bz) / 2), f"ramp {h0:.0f}->{h1:.0f}"))
            elif area is not None:
                out.append((np.mean(area, 0), "rise"))
        return out


# --------------------------------------------------------------------------- the plan
class Plan:
    """Everything a room's ground plan says. Plans fill one in at import time; nothing here is slow."""

    def __init__(self, key):
        self.key = key
        self.walk = Region()            # where the player may walk (the walkmesh is cut from this)
        self.exits = {}                 # name -> zone quad [(x, z) * 4], walk-out edge first
        self.arrivals = {}              # entrance -> ((x, z), face); entrance 0 = [player] spawn
        self.npcs = {}                  # name -> ((x, z), face)
        self.events = {}                # name -> zone quad of an [[event]], its logic in field.toml. A question ([[choice]]) is not joined by
                                        # name: write its zone in the field.toml, and mark the place here with P.marker
        self.markers = {}               # name -> (x, z): spots the field.toml uses (chest, save moogle, boss)
        self.pieces = {}                # object pass index (>= 10) -> (name, (x, z) the piece stands on)
        self.islands = []               # [((x, z), r, why)]: floor patches cut off from the walk, for NPCs to stand on
        self.heights = Heights()        # how high the floor stands where (0 everywhere unless a shape says)
        self.notes = []                 # free text for the design doc: what this room is for

    # ---- the floor's height (up-positive; see the module's FLOOR HEIGHT)
    def level(self, pts, h):
        """The floor inside the polygon stands at height ``h``."""
        self.heights.level(pts, h)

    def ramp(self, a, b, h0, h1, half_width=None, pts=None):
        """The floor climbs evenly from ``h0`` at ``a`` to ``h1`` at ``b`` ((x, z) points): over a band ``half_width``
        either side of a->b (square ends), or over the polygon ``pts`` (holding h0 before a and h1 beyond b)."""
        self.heights.ramp(a, b, h0, h1, half_width, pts)

    def rise(self, fn, pts=None):
        """The floor's height is ``fn(x, z)`` (vectorised) inside the polygon ``pts`` (everywhere without one)."""
        self.heights.rise(fn, pts)

    def height(self, x, z):
        """How high the floor stands at (x, z): an array shaped like x and z."""
        return self.heights.at(x, z)

    def floor_height(self, x, z):
        """``height`` for points ON the walkable floor's outline as well as inside it (the walkmesh's verts).

        The outline is traced round the floor's cells, so many of its points lie exactly on a terrace's polygon
        edge, or a little outside a slanted one, where ``height`` reads the shape as missed (0). Each point is read
        instead at the nearest spot the walkable floor contains -- itself, or one up to 18 away -- so it takes the
        height of the floor it bounds, and never of the floor across a wall_line or a stair's side gap."""
        x, z = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(z, float))
        if not self.heights:
            return np.zeros(x.shape)
        px, pz = x.copy(), z.copy()
        found = self._walkable(px, pz)
        for r in (6.0, 12.0, 18.0):
            for a in np.linspace(0, 2 * math.pi, 8, endpoint=False):
                todo = ~found
                if not todo.any():
                    break
                qx, qz = x[todo] + r * math.cos(a), z[todo] + r * math.sin(a)
                ok = self._walkable(qx, qz)
                idx = np.nonzero(todo)[0][ok]
                px[idx], pz[idx] = qx[ok], qz[ok]
                found[idx] = True
        return self.heights.at(px, pz)

    def _walkable(self, x, z):
        inside = self.walk.contains(x, z)
        for (cx, cz), r, _why in self.islands:
            inside |= (x - cx) ** 2 + (z - cz) ** 2 <= r * r
        return inside

    def terrace(self, pts, h):
        """Walkable floor over the polygon, standing at height ``h`` (``walk.poly`` + ``level``)."""
        self.walk.poly(pts)
        self.level(pts, h)

    def stair(self, a, b, h0, h1, half_width, gap=40.0):
        """A straight flight from ``a`` at ``h0`` to ``b`` at ``h1``, ``half_width`` either side, square at both ends: the
        player steps on at ``a`` and off at ``b`` and nowhere else. Along each side a ``gap`` is cut out of whatever
        floor lies beside it (a flight that climbs out of a terrace into the one above has floor at the wrong height
        on both sides), and the Blender ground puts the flight's side walls in the middle of those gaps. Declare it
        AFTER the floors it joins, with ``a`` and ``b`` well inside them (the flight reaches ``h0``/``h1`` only there)."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        d = (b - a) / max(np.linalg.norm(b - a), 1e-9)
        side = np.array([-d[1], d[0]]) * (half_width + gap / 2)
        for s in (side, -side):
            self.walk.cut_ribbon([a + s, b + s], gap / 2, smooth=False, caps=(False, False))
        self.walk.ribbon([a, b], half_width, smooth=False)
        self.ramp(a, b, h0, h1, half_width)

    def wall_line(self, pts, gap=40.0):
        """Where two floors at different heights meet (the foot of one terrace's wall is the edge of the other):
        a thin cut along the line, so they join only through stairs and ramps. The Blender ground stands the wall
        in the middle of it. Declare it after both floors and before any stair that crosses it."""
        self.walk.cut_ribbon(pts, gap / 2, smooth=False, caps=(True, True))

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

    def walkmesh(self, boundary_step=140.0, interior_step=320.0, simplify=12.0, height_tol=10.0):
        """Triangulate the walkable region -> (verts (N, 2), tris (M, 3), loops [list of (K, 2)]).

        A conforming Delaunay: the outline is resampled, interior points are scattered on a staggered
        grid, and any outline segment the triangulation lacks is split at its midpoint and the whole is
        re-triangulated, until every outline segment is a triangle edge. Then no triangle crosses the
        outline, so keeping the triangles whose centre is inside covers the floor exactly.

        On a plan with heights the verts stay (x, z) (``Plan.height`` gives each one's height), and triangles
        are added where the flat triangle would stray more than ``height_tol`` from the planned floor (across the
        crease at a ramp's foot and head), so the player's feet follow the slope the picture was rendered with."""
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
        allp, tri, rings, g = self._conform(rings, g, loops, interior_step * 0.3)
        if self.heights:
            for _round in range(10):
                verts, tris = _keep_inside(allp, tri, loops)
                add = self._height_misfits(verts, tris, height_tol, loops)
                if not len(add):
                    break
                g = np.vstack([g, add]) if len(g) else add
                allp, tri, rings, g = self._conform(rings, g, loops, 30.0)
        return _keep_inside(allp, tri, loops) + (loops,)

    def _height_misfits(self, verts, tris, tol, loops):
        """Points to add where the flat triangles stray more than ``tol`` from the planned height: each such
        triangle's centre, and the middle of each of its sides that is not on the outline."""
        h = self.floor_height(verts[:, 0], verts[:, 1])
        A = verts[tris]
        H = h[tris]
        # sample each triangle at its centre and its sides' middles; the triangle's own height there is linear
        w = np.array([[1, 1, 1], [2, 2, 0], [0, 2, 2], [2, 0, 2]], float)
        w /= w.sum(1, keepdims=True)
        P = np.einsum("sk,tkd->tsd", w, A)
        lin = np.einsum("sk,tk->ts", w, H)
        err = np.abs(lin - self.floor_height(P[..., 0].ravel(), P[..., 1].ravel()).reshape(lin.shape))
        bad = err.max(1) > tol
        if not bad.any():
            return np.zeros((0, 2))
        pts = [P[bad, 0]]
        side = P[bad, 1:].reshape(-1, 2)
        side_err = err[bad, 1:].reshape(-1)
        keep = (side_err > tol) & (_dist_to_loops(side, loops) > 25.0)
        pts.append(side[keep])
        out = np.vstack(pts)
        # a side's middle is shared by two triangles: add it once
        _u, first = np.unique(np.round(out, 1), axis=0, return_index=True)
        return out[np.sort(first)]

    def _conform(self, rings, g, loops, thin):
        """Delaunay over the outline and the interior points, splitting outline segments the triangulation lacks
        until every one is an edge; interior points nearer than ``thin`` to a split segment are dropped (they would
        only force more splits). -> (points, triangles, the rings as split, the interior points kept)."""
        from scipy.spatial import Delaunay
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
                g = g[_dist_to_loops(g, [np.asarray(r) for r in rings]) > thin]
        else:
            raise RuntimeError(f"{self.key}: the outline would not conform after 40 rounds of splitting")
        return allp, tri, rings, g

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
                if _inside_poly(np.array([p[0]]), np.array([p[1]]), zone)[0]:
                    w.append(f"arrival {ent} at {p} is INSIDE exit {name}: arriving would leave again at once")
                elif min(float(_point_seg_dist(p[0], p[1], zone[i], zone[(i + 1) % len(zone)])) for i in range(len(zone))) < 120:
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
                         + "): every floor spot must connect, and an island must not touch the floor. The smallest lie near "
                         + ", ".join(f"({l[:, 0].mean():.0f}, {l[:, 1].mean():.0f})" for l in sorted((l for l in loops if _area(l) > 0), key=_area)[:max(comps - 1, 1)]))
            if len(tris) > 900:
                w.append(f"{len(tris)} walkmesh triangles is a lot (real fields run 40-400)")
            if self.heights:
                w += self._height_check(verts, tris)
        return w

    def _height_check(self, verts, tris):
        """A plan with heights: where its floor climbs steeper than 45 degrees in one triangle (two levels meet
        without a ramp), and where the walkmesh still strays from the planned height."""
        w = []
        h = self.floor_height(verts[:, 0], verts[:, 1])
        A, H = verts[tris], h[tris]
        # the gradient of the plane through each triangle: solve [e1; e2] g = [dh1, dh2]
        e1, e2 = A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]
        det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
        d1, d2 = H[:, 1] - H[:, 0], H[:, 2] - H[:, 0]
        gx = (d1 * e2[:, 1] - d2 * e1[:, 1]) / det
        gz = (e1[:, 0] * d2 - e2[:, 0] * d1) / det
        grad = np.hypot(gx, gz)
        steep = np.nonzero(grad > 1.0)[0]
        if len(steep):
            worst = steep[np.argmax(grad[steep])]
            c = A[worst].mean(0)
            w.append(f"the floor climbs steeper than 45 degrees in {len(steep)} triangle(s), worst "
                     f"{math.degrees(math.atan(grad[worst])):.0f} degrees near ({c[0]:.0f}, {c[1]:.0f}): two levels meet "
                     "there without a ramp, and the player would walk up the wall. Cut a line between them "
                     "(walk.cut_ribbon) or make it a ramp")
        miss = self._height_misfits(verts, tris, 40.0, [])
        if len(miss):
            w.append(f"the walkmesh strays more than 40 from the planned floor height at {len(miss)} spot(s), e.g. "
                     f"({miss[0][0]:.0f}, {miss[0][1]:.0f}): a height step with no ramp, or a slope too fine for "
                     "the triangles")
        return w


def _keep_inside(allp, tri, loops):
    """The triangles whose centre is inside the outline, wound counter-clockwise, and the points they use:
    -> (verts (N, 2), tris (M, 3))."""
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
    return allp[used], remap[tris]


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


def floor_base(plan, mask, x0, z0, sharp=60.0, blend=400.0):
    """The height the Blender ground stands on at each raster cell, so banks rise from each terrace's own level: on
    the floor, the floor's own height; within ``sharp`` of it, the NEAREST floor's height (so a wall stands exactly
    in the middle of a wall_line or a stair's side gap); further out, blending over ``blend`` into a smoothed height
    (so where two levels' open ground meets away from any wall, the land slopes between them instead of stepping
    along a jagged line). All 0 on a plan without heights."""
    if not plan.heights:
        return np.zeros(mask.shape, np.float32)
    from scipy import ndimage
    H, W = mask.shape
    X, Z = np.meshgrid(x0 + (np.arange(W) + 0.5) * CELL, z0 + (np.arange(H) + 0.5) * CELL)
    hf = plan.height(X, Z)
    d, (ii, jj) = ndimage.distance_transform_edt(~mask, return_indices=True)
    near = hf[ii, jj]
    smooth = ndimage.gaussian_filter(near, sigma=300.0 / CELL, mode="nearest")
    t = np.clip((d * CELL - sharp) / blend, 0, 1)
    return np.where(mask, hf, near * (1 - t) + smooth * t).astype(np.float32)


def save_npz(path, plan, mask, x0, z0, verts, tris, loops):
    """What the Blender side needs: the raster, its distance field, the floor height under it (``base``, the nearest
    floor's), the walkmesh with each vert's height (``vh``) and the outline."""
    dist = ground_field(plan, mask, x0, z0)
    lo = np.empty(len(loops), dtype=object)
    for i, l in enumerate(loops):
        lo[i] = np.asarray(l, float)
    np.savez_compressed(path, mask=mask, dist=dist.astype(np.float32), x0=x0, z0=z0, cell=CELL,
                        verts=verts, tris=tris, loops=lo, base=floor_base(plan, mask, x0, z0),
                        vh=plan.floor_height(verts[:, 0], verts[:, 1]))


def load_npz(path):
    d = np.load(path, allow_pickle=True)
    return {k: d[k] for k in d.files}

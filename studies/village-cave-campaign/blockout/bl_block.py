"""Blockout helpers for the Hollowmere rooms. Runs inside Blender (bpy + numpy only).

A blockout is the room's MASSING on the field's exact camera: ground, walls, buildings, trees, rocks and
props as simple shapes in flat colours, lit once, rendered, and cut into the layers the engine needs.
It is not the art. It is what the art pass (the render route of studies/field-painting/vivi-house)
replaces, piece by piece, keeping the same plan, camera and front-piece indices.

A room's scene script (scenes/<key>.py) does:

    import bl_block as B
    S = B.Stage("gate")                 # reads out/gate/cam.json and out/gate/plan.npz, clears the scene
    S.ground(...)                       # the floor and the land around it, from the plan
    B.hut(S.mb("wood"), ...)            # massing, batched per material (and per front piece)
    S.render()                          # camera check, light, Cycles, out/gate/render_blockout.npz

Coordinates are (east, north, up) in FF9 WORLD UNITS (a person is 560 tall). FF9's own (x, y, z) is
(east, up, north). Meshes are scaled to Blender units (SCALE = 0.01) when built.

Object pass index: 0 = the plate. 10 and up = a FRONT PIECE (something a character can stand behind);
finish.py cuts each one out of the picture, and the plan says where it stands so wire.py can give its
layer the right depth. Keep each front piece one pass index, however many materials it uses.
"""
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import planlib as PL  # noqa: E402
import rooms as RM  # noqa: E402

SCALE = 0.01
UP = np.array([0.0, 0.0, 1.0])


# --------------------------------------------------------------------------- colour
def hexc(h):
    """'#rrggbb' (sRGB) -> linear RGB array."""
    h = h.lstrip("#")
    c = np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float64) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def pick(rng, colours, n=1, jitter=0.06):
    """n colours drawn from a list of hex strings, each nudged a little in value."""
    pal = np.array([hexc(c) for c in colours])
    out = pal[rng.integers(0, len(pal), n)]
    out = out * (1.0 + rng.uniform(-jitter, jitter, (n, 1))) * (1.0 + rng.uniform(-jitter / 3, jitter / 3, (n, 3)))
    return out[0] if n == 1 else out


# Palettes. The village ones are the Vivi study's, picked off Black Mage Village: salmon wood, pink-tan
# ground, dark quiet greens, nearly neutral shadows (70-83% warm hues there).
PAL = {
    "wood":      ["#b9735a", "#a8684f", "#c08468", "#9a6a55", "#8a5a4a", "#b07a60"],
    "wood_pale": ["#d9a184", "#e3b094", "#c98a6c", "#ecc4a4", "#d49878"],
    "wood_dark": ["#5a3a2c", "#4c3228", "#63402f"],
    "thatch":    ["#8f6a5c", "#a07c6c", "#7c5a50", "#96705e", "#b0806a"],
    "roof_hat":  ["#4a4458", "#3e3a4c", "#544c60", "#463e52"],       # the pointed mage-hat roofs
    "plaster":   ["#d8c0a0", "#cfb594", "#e0caa8", "#c7aa88"],
    "stone":     ["#948c82", "#a69c8e", "#857c74", "#a0968a", "#b0a090"],
    "dirt":      ["#b08870", "#a47c66", "#bc967c", "#9c745e"],          # paths: pink-tan
    "grass":     ["#4c5c34", "#566436", "#40502e", "#5f6a3a", "#445839"],
    "leaf":      ["#2f5f3a", "#3a6a40", "#274f38", "#3a7446", "#456c3a"],
    "leaf_dark": ["#1f4636", "#24402f", "#2a4a34"],
    "bark":      ["#6a4e3c", "#5a4638", "#74584a", "#4e3d33"],
    "rock":      ["#6e6660", "#7a7068", "#5e5852", "#857a70"],
    "cave_rock": ["#4a4250", "#55485a", "#3e3846", "#5c5060", "#463e4c"],  # violet-grey cave stone
    "cave_floor": ["#6a5a5c", "#5e5054", "#74625e"],
    "root":      ["#5e4436", "#4c382e", "#6a4c3a"],
    "cloth_red": ["#b8483a", "#a83c30"],
    "cloth_blue": ["#3f6a8a", "#365e7c"],
    "metal":     ["#5a5a5e", "#6a6a70"],
    "water":     ["#2c4a52", "#30525a"],
    "sky":       ["#a4b0aa"],
}


# --------------------------------------------------------------------------- the batched mesh builder
class MB:
    """Accumulates triangles and quads with a colour per vertex; ``build`` makes one Blender object."""

    def __init__(self):
        self.V, self.C, self.T, self.Q = [], [], [], []
        self.n = 0

    def add(self, v, col, tris=None, quads=None):
        v = np.asarray(v, np.float64).reshape(-1, 3)
        n = len(v)
        col = np.asarray(col, np.float64)
        if col.ndim == 1:
            col = np.broadcast_to(col[None, :3], (n, 3))
        self.V.append(v)
        self.C.append(np.ascontiguousarray(col[:, :3]))
        if tris is not None and len(tris):
            self.T.append(np.asarray(tris, np.int64).reshape(-1, 3) + self.n)
        if quads is not None and len(quads):
            self.Q.append(np.asarray(quads, np.int64).reshape(-1, 4) + self.n)
        self.n += n

    def build(self, name, mat, pass_index=0, camera=True, shadow=True):
        if not self.n:
            return None
        V = np.concatenate(self.V) * SCALE
        C = np.concatenate(self.C).astype(np.float32)
        T = np.concatenate(self.T) if self.T else np.zeros((0, 3), np.int64)
        Q = np.concatenate(self.Q) if self.Q else np.zeros((0, 4), np.int64)
        me = bpy.data.meshes.new(name)
        me.vertices.add(len(V))
        me.loops.add(len(T) * 3 + len(Q) * 4)
        me.polygons.add(len(T) + len(Q))
        me.vertices.foreach_set("co", V.astype(np.float32).ravel())
        lv = np.concatenate([T.ravel(), Q.ravel()]).astype(np.int32)
        me.loops.foreach_set("vertex_index", lv)
        starts = np.concatenate([np.arange(len(T)) * 3, len(T) * 3 + np.arange(len(Q)) * 4]).astype(np.int32)
        me.polygons.foreach_set("loop_start", starts)
        try:
            me.polygons.foreach_set("loop_total", np.concatenate([np.full(len(T), 3), np.full(len(Q), 4)]).astype(np.int32))
        except Exception:                                # noqa: BLE001 - read-only on newer Blender
            pass
        ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        ca.data.foreach_set("color", np.concatenate([C, np.ones((len(C), 1), np.float32)], 1).ravel())
        me.update()
        me.validate()
        me.materials.append(mat)
        ob = bpy.data.objects.new(name, me)
        ob.pass_index = pass_index
        ob.visible_camera = camera
        ob.visible_shadow = shadow
        bpy.context.scene.collection.objects.link(ob)
        return ob


# --------------------------------------------------------------------------- primitives (all batched into an MB)
def _frame(axis):
    a = np.asarray(axis, float)
    a = a / np.linalg.norm(a)
    ref = np.array([1.0, 0, 0]) if abs(a[0]) < 0.9 else np.array([0, 1.0, 0])
    u = np.cross(a, ref)
    u /= np.linalg.norm(u)
    return u, np.cross(a, u), a


def box(mb, centre, size, col, yaw_deg=0.0, base=True):
    """An axis box. ``centre`` is (x, n, up); with base=True ``centre[2]`` is the BOTTOM, not the middle.
    ``size`` = (east, north, up) extents before the yaw (degrees, counter-clockwise seen from above)."""
    cx, cn, cz = centre
    sx, sn, sz = (s / 2.0 for s in size)
    z0 = cz if base else cz - sz
    c, s = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))
    v = []
    for zz in (z0, z0 + 2 * sz):
        for (dx, dn) in ((-sx, -sn), (sx, -sn), (sx, sn), (-sx, sn)):
            v.append((cx + dx * c - dn * s, cn + dx * s + dn * c, zz))
    q = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    mb.add(v, col, quads=q)


def lathe(mb, profile, centre, col, segs=20, wobble=0.0, seed=0, arc=(0.0, 2 * math.pi), close_top=True):
    """Spin a (radius, height) profile about a vertical axis at ``centre`` (x, n, up)."""
    rng = np.random.default_rng(seed)
    prof = np.asarray(profile, float)
    full = abs(arc[1] - arc[0] - 2 * math.pi) < 1e-6
    ns = segs if full else segs + 1
    th = arc[0] + (arc[1] - arc[0]) * np.arange(ns) / segs
    jit = 1.0 + wobble * rng.uniform(-1, 1, (len(prof), ns))
    v = []
    for i, (r, h) in enumerate(prof):
        for j, t in enumerate(th):
            v.append((centre[0] + r * jit[i, j] * math.cos(t), centre[1] + r * jit[i, j] * math.sin(t), centre[2] + h))
    q = []
    for i in range(len(prof) - 1):
        for j in range(segs):
            j2 = (j + 1) % ns if full else j + 1
            q.append((i * ns + j, i * ns + j2, (i + 1) * ns + j2, (i + 1) * ns + j))
    t = []
    if close_top and prof[-1][0] > 1e-3:
        top = len(v)
        v.append((centre[0], centre[1], centre[2] + prof[-1][1]))
        base_i = (len(prof) - 1) * ns
        for j in range(segs):
            j2 = (j + 1) % ns if full else j + 1
            t.append((base_i + j, base_i + j2, top))
    mb.add(v, col, tris=t, quads=q)


def cylinder(mb, centre, r, h, col, segs=16, r_top=None):
    lathe(mb, [(r, 0.0), (r if r_top is None else r_top, h)], centre, col, segs=segs)


def cone(mb, centre, r, h, col, segs=16, tip_offset=(0.0, 0.0)):
    """A cone; ``tip_offset`` (east, north) leans the tip over, as the village's floppy hat roofs do."""
    v = []
    for j in range(segs):
        t = 2 * math.pi * j / segs
        v.append((centre[0] + r * math.cos(t), centre[1] + r * math.sin(t), centre[2]))
    v.append((centre[0] + tip_offset[0], centre[1] + tip_offset[1], centre[2] + h))
    v.append((centre[0], centre[1], centre[2]))
    tris = [(j, (j + 1) % segs, segs) for j in range(segs)] + [((j + 1) % segs, j, segs + 1) for j in range(segs)]
    mb.add(v, col, tris=tris)


def tube(mb, pts, radius, col, sides=8):
    """A tube along a polyline of (x, n, up) points (posts, branches, roots, beams)."""
    pts = np.asarray(pts, float)
    radius = np.broadcast_to(np.asarray(radius, float), (len(pts),))
    v = []
    for i, p in enumerate(pts):
        d = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]
        u, w, _a = _frame(d)
        for k in range(sides):
            t = 2 * math.pi * k / sides
            v.append(p + radius[i] * (math.cos(t) * u + math.sin(t) * w))
    q = []
    for i in range(len(pts) - 1):
        for k in range(sides):
            k2 = (k + 1) % sides
            q.append((i * sides + k, i * sides + k2, (i + 1) * sides + k2, (i + 1) * sides + k))
    mb.add(v, col, quads=q)


_SPH = {}


def _sphere(rings=6, segs=10):
    key = (rings, segs)
    if key not in _SPH:
        v = [(0, 0, -1)]
        for i in range(1, rings):
            ph = -math.pi / 2 + math.pi * i / rings
            for j in range(segs):
                t = 2 * math.pi * j / segs
                v.append((math.cos(ph) * math.cos(t), math.cos(ph) * math.sin(t), math.sin(ph)))
        v.append((0, 0, 1))
        tris, quads = [], []
        for j in range(segs):
            tris.append((0, 1 + (j + 1) % segs, 1 + j))
        for i in range(rings - 2):
            for j in range(segs):
                a = 1 + i * segs + j
                b = 1 + i * segs + (j + 1) % segs
                quads.append((a, b, b + segs, a + segs))
        top = len(v) - 1
        base = 1 + (rings - 2) * segs
        for j in range(segs):
            tris.append((base + j, base + (j + 1) % segs, top))
        _SPH[key] = (np.array(v, float), tris, quads)
    return _SPH[key]


def blob(mb, centre, radii, col, rng=None, lump=0.18, rings=6, segs=10):
    """A lumpy ellipsoid (a bush, a canopy, a boulder, a stalagmite base)."""
    v, tris, quads = _sphere(rings, segs)
    rng = rng or np.random.default_rng(0)
    k = 1.0 + lump * rng.uniform(-1, 1, len(v))
    pts = np.asarray(centre, float) + v * np.asarray(radii, float) * k[:, None]
    mb.add(pts, col, tris=tris, quads=quads)


def rock(mb, centre, size, col, rng=None, flat=0.6):
    """A boulder sitting on the ground: a squashed lumpy blob, its base sunk a little."""
    rng = rng or np.random.default_rng(1)
    r = np.asarray(size, float) / 2
    blob(mb, (centre[0], centre[1], centre[2] + r[2] * flat * 0.6), (r[0], r[1], r[2] * flat), col, rng, lump=0.25)


def tree(mbs, base, height, crown, rng, trunk_r=None, tiers=3, pal_leaf="leaf"):
    """A blockout tree: a trunk and a few stacked canopy blobs. ``mbs`` = (trunk MB, leaf MB)."""
    mt, ml = mbs
    trunk_r = trunk_r or max(40.0, height * 0.05)
    x, n, z = base
    lean = rng.uniform(-0.08, 0.08, 2) * height
    tube(mt, [(x, n, z - 40), (x + lean[0] * 0.5, n + lean[1] * 0.5, z + height * 0.5), (x + lean[0], n + lean[1], z + height)],
         [trunk_r, trunk_r * 0.8, trunk_r * 0.5], pick(rng, PAL["bark"]), sides=7)
    for t in range(tiers):
        f = (t + 1) / tiers
        c = (x + lean[0] * f + rng.uniform(-0.15, 0.15) * crown, n + lean[1] * f + rng.uniform(-0.15, 0.15) * crown,
             z + height * (0.55 + 0.45 * f))
        rr = crown * (1.1 - 0.35 * f)
        blob(ml, c, (rr, rr, rr * 0.75), pick(rng, PAL[pal_leaf]), rng)


def pine(mbs, base, height, radius, rng):
    """A dark conifer: trunk plus three stacked cones (the forest wall behind the clearings)."""
    mt, ml = mbs
    x, n, z = base
    tube(mt, [(x, n, z - 30), (x, n, z + height * 0.35)], [radius * 0.12, radius * 0.1], pick(rng, PAL["bark"]), sides=6)
    for t in range(3):
        f = t / 3
        cone(ml, (x, n, z + height * (0.18 + 0.27 * t)), radius * (1.0 - 0.25 * t), height * (0.45 - 0.05 * t),
             pick(rng, PAL["leaf_dark"] + PAL["leaf"][:2]), segs=9)


def hut(mbs, centre, radius, wall_h, rng, door_dir_deg=-90.0, hat_h=None, tip_lean=(0.0, 0.0),
        door=True, windows=2, pal_wall="wood", pal_roof="roof_hat"):
    """A round village hut: a board wall and a pointed, brimmed hat for a roof, door facing ``door_dir_deg``
    (degrees counter-clockwise from east, seen from above: -90 = south, toward the camera).
    ``mbs`` = (wall MB, roof MB, trim MB, glow MB or None)."""
    mw, mr, mt, mg = mbs
    x, n, z = centre
    lathe(mw, [(radius, 0), (radius * 0.97, wall_h)], (x, n, z), pick(rng, PAL[pal_wall]), segs=22, wobble=0.015, seed=int(rng.integers(1e6)))
    hat_h = hat_h or radius * 2.4
    brim = radius * 1.35
    # the brim: a shallow flared ring, then the crown cone with its tip leaning over
    lathe(mr, [(brim, wall_h - 40), (radius * 0.95, wall_h + 70), (radius * 0.85, wall_h + 90)], (x, n, z),
          pick(rng, PAL[pal_roof]), segs=22, wobble=0.04, seed=int(rng.integers(1e6)), close_top=False)
    cone(mr, (x, n, z + wall_h + 80), radius * 0.86, hat_h, pick(rng, PAL[pal_roof]), segs=18, tip_offset=tip_lean)
    a = math.radians(door_dir_deg)
    dx, dn = math.cos(a), math.sin(a)
    if door:
        # a dark door slab set just proud of the wall, and a step in front
        box(mt, (x + dx * (radius + 8), n + dn * (radius + 8), z), (200, 30, 330), pick(rng, PAL["wood_dark"]),
            yaw_deg=math.degrees(a) + 90)
        box(mt, (x + dx * (radius + 70), n + dn * (radius + 70), z - 20), (300, 120, 40), pick(rng, PAL["stone"]),
            yaw_deg=math.degrees(a) + 90)
    for k in range(windows):
        wa = a + math.radians(55 if k == 0 else -55)
        wx, wn = math.cos(wa), math.sin(wa)
        target = mg if mg is not None else mt
        box(target, (x + wx * (radius + 4), n + wn * (radius + 4), z + wall_h * 0.5), (110, 20, 120),
            hexc("#ffcf5a") if mg is not None else pick(rng, PAL["wood_dark"]), yaw_deg=math.degrees(wa) + 90)


def post_row(mb, pts, rng, height=520, radius=38, spacing=110, sharpen=True, pal="wood"):
    """A palisade: upright logs along a polyline of (x, n) points, ground at up = 0 unless given (x, n, up)."""
    pts = np.asarray(pts, float)
    if pts.shape[1] == 2:
        pts = np.hstack([pts, np.zeros((len(pts), 1))])
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        L = np.linalg.norm(b[:2] - a[:2])
        k = max(1, int(L // spacing))
        for t in range(k):
            p = a + (b - a) * (t + 0.5) / k
            h = height * rng.uniform(0.88, 1.08)
            col = pick(rng, PAL[pal])
            cylinder(mb, (p[0], p[1], p[2] - 30), radius, h, col, segs=7)
            if sharpen:
                cone(mb, (p[0], p[1], p[2] - 30 + h), radius, radius * 2.2, col, segs=7)


def rail_fence(mb, pts, rng, height=300, post_r=26, spacing=380):
    """Posts and two rails along a polyline of (x, n) points."""
    pts = np.asarray(pts, float)
    col = pick(rng, PAL["wood_pale"])
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        L = np.linalg.norm(b - a)
        k = max(1, int(L // spacing))
        for t in range(k + 1):
            p = a + (b - a) * t / k
            cylinder(mb, (p[0], p[1], -20), post_r, height, pick(rng, PAL["wood_pale"]), segs=6)
        for hh in (height * 0.45, height * 0.85):
            tube(mb, [(a[0], a[1], hh), (b[0], b[1], hh)], 14, col, sides=5)


def lantern(mbs, pos, rng, post_h=620, lit=True):
    """A lantern on a post. ``mbs`` = (post MB, glow MB)."""
    mp, mg = mbs
    x, n, z = pos
    tube(mp, [(x, n, z - 20), (x, n, z + post_h), (x + 60, n, z + post_h + 40)], [22, 20, 16], pick(rng, PAL["wood_dark"]), sides=6)
    box(mg, (x + 70, n, z + post_h - 90), (70, 70, 100), hexc("#ffb648") if lit else pick(rng, PAL["metal"]))


def barrel(mb, pos, rng, r=70, h=150):
    lathe(mb, [(r * 0.85, 0), (r, h * 0.5), (r * 0.85, h)], pos, pick(rng, PAL["wood"]), segs=12)


def crate(mb, pos, rng, s=130, yaw=None):
    box(mb, pos, (s, s, s), pick(rng, PAL["wood_pale"]), yaw_deg=rng.uniform(0, 90) if yaw is None else yaw)


def woodpile(mb, pos, rng, length=300, rows=3):
    x, n, z = pos
    for r in range(rows):
        for k in range(rows - r + 2):
            xx = x - length / 2 + 30 + k * 55 + r * 27
            tube(mb, [(xx, n - 90, z + 30 + r * 52), (xx, n + 90, z + 30 + r * 52)], 26, pick(rng, PAL["wood"]), sides=6)


def well(mbs, pos, rng, r=170):
    """A stone well with a little hat roof on two posts. ``mbs`` = (stone MB, wood MB, roof MB)."""
    ms, mw, mr = mbs
    x, n, z = pos
    lathe(ms, [(r, 0), (r, 110), (r * 0.78, 110), (r * 0.78, 40)], (x, n, z), pick(rng, PAL["stone"]), segs=16, close_top=False)
    for sgn in (-1, 1):
        tube(mw, [(x + sgn * r * 0.9, n, z), (x + sgn * r * 0.9, n, z + 430)], 20, pick(rng, PAL["wood_dark"]), sides=6)
    cone(mr, (x, n, z + 420), r * 1.25, 260, pick(rng, PAL["roof_hat"]), segs=12)


def bridge(mb, a, b, width, rng, height=40):
    """Planks from a to b ((x, n) points), ``width`` wide, laid at ``height``."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    L = np.linalg.norm(d)
    yaw = math.degrees(math.atan2(d[1], d[0]))
    k = max(2, int(L // 70))
    for t in range(k):
        p = a + d * (t + 0.5) / k
        box(mb, (p[0], p[1], height - 30), (L / k * 0.9, width * rng.uniform(0.95, 1.05), 30), pick(rng, PAL["wood_pale"]), yaw_deg=yaw)


def crystal(mb, pos, rng, h=260, r=60, tilt=0.25):
    """A pointed crystal cluster (emissive in caves: give it the glow material's MB)."""
    x, n, z = pos
    for k in range(3):
        a = rng.uniform(0, 2 * math.pi)
        lean = (math.cos(a) * tilt * h, math.sin(a) * tilt * h)
        hh = h * rng.uniform(0.55, 1.0)
        cone(mb, (x + math.cos(a) * r * 0.6, n + math.sin(a) * r * 0.6, z - 10), r * rng.uniform(0.5, 0.9), hh,
             hexc("#9ad8ff") * rng.uniform(0.8, 1.1), segs=5, tip_offset=lean)


def stalagmite(mb, pos, rng, h=500, r=110, pal="cave_rock"):
    x, n, z = pos
    lathe(mb, [(r, -30), (r * 0.7, h * 0.35), (r * 0.35, h * 0.75), (8, h)], (x, n, z), pick(rng, PAL[pal]), segs=9,
          wobble=0.1, seed=int(rng.integers(1e6)), close_top=False)


def root(mb, pts, rng, r0=60, r1=20):
    """A thick root along (x, n, up) points, thinning toward its end."""
    pts = np.asarray(pts, float)
    tube(mb, pts, np.linspace(r0, r1, len(pts)), pick(rng, PAL["root"]), sides=7)


def water(mb, poly, level, col=None):
    """A flat water surface over a polygon of (x, n) points (fan-triangulated: keep it convex)."""
    poly = np.asarray(poly, float)
    v = [(p[0], p[1], level) for p in poly]
    tris = [(0, i, i + 1) for i in range(1, len(poly) - 1)]
    mb.add(v, hexc("#2c4a52") if col is None else col, tris=tris)


# --------------------------------------------------------------------------- the stage
class Stage:
    """One room's Blender scene: its camera, its plan, its materials and its render."""

    def __init__(self, key, seed=None):
        self.room = RM.Room(key)
        self.args = self._args()
        self.cam = json.loads((self.room.out / "cam.json").read_text(encoding="utf-8"))
        self.plan = self.room.plan().P
        self.npz = PL.load_npz(self.room.out / "plan.npz")
        self.rng = np.random.default_rng(self.room.id if seed is None else seed)
        for ob in list(bpy.data.objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        self.sc = bpy.context.scene
        self.mats = {"vc": _mat_vc("vc"), "vc_gloss": _mat_vc("vc_gloss", rough=0.25),
                     "glow": _mat_glow("glow", 6.0), "glow_soft": _mat_glow("glow_soft", 2.0),
                     "water": _mat_vc("water", rough=0.08)}
        self.mbs = {}
        self.lights = []

    @staticmethod
    def _args():
        a = {"res": 100, "spp": 32, "tag": "blockout", "device": "GPU", "save_blend": 1}
        argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
        for i in range(0, len(argv) - 1, 2):
            k = argv[i].lstrip("-").replace("-", "_")
            if k in a:
                a[k] = type(a[k])(argv[i + 1]) if not isinstance(a[k], str) else argv[i + 1]
        return a

    def mb(self, mat="vc", piece=0, camera=True, shadow=True):
        """The batch for one material and pass index. ``camera=False`` = seen by the light only (the
        cut-away walls of an interior, a cave's ceiling): it shades the room but is not in the picture."""
        key = (mat, piece, camera, shadow)
        if key not in self.mbs:
            self.mbs[key] = MB()
        return self.mbs[key]

    # ---- the ground: the plan's floor where one may walk, rising beyond it
    def ground(self, height=None, colour=None, step=40.0, margin=60.0, extent=None, piece=0, deck=None, deck_depth=600.0):
        """The terrain from the plan's distance field. ``height(d, x, n)`` -> up (world units) for a point
        ``d`` units outside the walkable floor (d = 0 on it); keep it 0 for d < margin so feet stay on it.
        ``colour(d, x, n)`` -> linear RGB. ``extent`` = (x0, n0, x1, n1) to limit the mesh (default: the
        plan raster, which pads the floor by 2500 all round).

        On a plan with heights (planlib's FLOOR HEIGHT) ``height`` is measured from the NEAREST floor's height
        (``base`` in plan.npz): the floor itself stands at its planned height, and a bank beside a terrace rises
        from the terrace. Where two levels' banks meet (the line cut between them) the ground steps from one to
        the other: a retaining wall, which a scene can face with stone. On a flat plan the base is 0 everywhere.

        ``deck(x, n)`` -> bool array marks walkable cells that are NOT ground: a jetty, a bridge, a plank walk pegged
        to a cliff, over open air. The ground under them follows ``height`` as if they lay ``deck_depth`` off the floor
        (so a drop runs on under the deck); the scene builds the deck itself (``bridge``, boxes, posts). Mark every
        open-air cell near the deck, not just the walkable planks: an unmarked cell within ``margin`` of the floor is
        held at the floor's height, a lip of rock round the deck (the Long Ledge marks all of its open air)."""
        mask, dist = self.npz["mask"], self.npz["dist"]
        x0, z0, cell = float(self.npz["x0"]), float(self.npz["z0"]), float(self.npz["cell"])
        H, W = mask.shape
        e = extent or (x0, z0, x0 + W * cell, z0 + H * cell)
        xs = np.arange(e[0], e[2] + step, step)
        ns = np.arange(e[1], e[3] + step, step)
        X, N = np.meshgrid(xs, ns)
        ci = np.clip(((N - z0) / cell).astype(int), 0, H - 1)
        cj = np.clip(((X - x0) / cell).astype(int), 0, W - 1)
        D = dist[ci, cj]
        on_deck = np.zeros(D.shape, bool) if deck is None else np.asarray(deck(X, N), bool)
        D = np.where(on_deck, np.maximum(D, deck_depth), D)
        if height is None:
            def height(d, x, n):
                return np.where(d < margin, 0.0, (d - margin) * 0.12)
        Z = np.asarray(height(D, X, N), float)
        Z = np.where((D < margin) & ~on_deck, 0.0, Z)
        if "base" in self.npz and np.any(self.npz["base"]):
            Z = Z + self.npz["base"][ci, cj]
        if colour is None:
            dirt, grass = hexc(PAL["dirt"][0]), hexc(PAL["grass"][0])

            def colour(d, x, n):
                t = np.clip((d - 20) / 120.0, 0, 1)[..., None]
                return dirt * (1 - t) + grass * t
        C = np.asarray(colour(D, X, N), float).reshape(-1, 3)
        V = np.stack([X.ravel(), N.ravel(), Z.ravel()], -1)
        nx = len(xs)
        ii, jj = np.meshgrid(np.arange(len(ns) - 1), np.arange(nx - 1), indexing="ij")
        a = (ii * nx + jj).ravel()
        quads = np.stack([a, a + 1, a + nx + 1, a + nx], -1)
        self.mb("vc", piece).add(V, C, quads=quads)
        self.ground_sampler = (xs, ns, Z)
        return Z

    def ground_at(self, x, n):
        """The terrain height at (x, n) (bilinear on the ground mesh); 0 before ground() is called."""
        if not hasattr(self, "ground_sampler"):
            return 0.0
        xs, ns, Z = self.ground_sampler
        fx = np.clip((x - xs[0]) / (xs[1] - xs[0]), 0, len(xs) - 1.001)
        fn = np.clip((n - ns[0]) / (ns[1] - ns[0]), 0, len(ns) - 1.001)
        i, j = int(fn), int(fx)
        u, v = fx - j, fn - i
        return float(Z[i, j] * (1 - u) * (1 - v) + Z[i, j + 1] * u * (1 - v) + Z[i + 1, j] * (1 - u) * v + Z[i + 1, j + 1] * u * v)

    def on_ground(self, x, n, lift=0.0):
        return (x, n, self.ground_at(x, n) + lift)

    def floor_at(self, x, n):
        """The PLAN's floor height at (x, n) (0 on a flat plan): where a thing standing on the walkable floor
        stands, whether or not ground() has been called."""
        return float(self.plan.height(x, n))

    def dist_at(self, x, n):
        """How far (x, n) is from the walkable floor (0 on it)."""
        x0, z0, cell = float(self.npz["x0"]), float(self.npz["z0"]), float(self.npz["cell"])
        H, W = self.npz["mask"].shape
        i = int(np.clip((n - z0) / cell, 0, H - 1))
        j = int(np.clip((x - x0) / cell, 0, W - 1))
        return float(self.npz["dist"][i, j])

    def scatter(self, n, box_xn, min_dist=150.0, max_dist=1e9, spacing=0.0, tries=40):
        """Up to ``n`` points in a (x0, n0, x1, n1) box whose distance from the walkable floor lies in
        [min_dist, max_dist], at least ``spacing`` apart (trees, rocks, bushes off the walk)."""
        out = []
        for _ in range(n * tries):
            if len(out) >= n:
                break
            x = self.rng.uniform(box_xn[0], box_xn[2])
            y = self.rng.uniform(box_xn[1], box_xn[3])
            d = self.dist_at(x, y)
            if not (min_dist <= d <= max_dist):
                continue
            if spacing and any(math.hypot(x - a, y - b) < spacing for a, b in out):
                continue
            out.append((x, y))
        return out

    # ---- light
    def sun(self, direction=(0.48, 0.42, -0.77), energy=8.5, colour=(1.0, 0.84, 0.68), sky="#a4b0aa", sky_strength=0.5):
        """Sunlight travelling along ``direction`` (east, north, up); the default comes from behind-left
        of the camera, low and warm, as in Vivi's house."""
        d = np.asarray(direction, float)
        d /= np.linalg.norm(d)
        sun = bpy.data.lights.new("Sun", "SUN")
        sun.energy, sun.color, sun.angle = energy, colour, math.radians(1.0)
        ob = bpy.data.objects.new("Sun", sun)
        self.sc.collection.objects.link(ob)
        ob.rotation_euler = Vector(-d).to_track_quat("Z", "Y").to_euler()
        self.world(sky, sky_strength)

    def world(self, colour="#a4b0aa", strength=0.5):
        w = bpy.data.worlds.new("World")
        w.use_nodes = True
        bg = w.node_tree.nodes["Background"]
        bg.inputs["Color"].default_value = (*hexc(colour), 1.0)
        bg.inputs["Strength"].default_value = strength
        self.sc.world = w

    def point(self, name, pos, colour=(1.0, 0.62, 0.28), power=300.0, radius=0.4):
        """A point light at (x, n, up) world units (lanterns, fires, crystal glow)."""
        ld = bpy.data.lights.new(name, "POINT")
        ld.energy, ld.color, ld.shadow_soft_size = power, colour, radius
        lo = bpy.data.objects.new(name, ld)
        lo.location = tuple(float(v) * SCALE for v in pos)
        self.sc.collection.objects.link(lo)

    def area(self, name, pos, size, colour=(1, 1, 1), power=500.0, aim=(0, 0, -1)):
        """A soft rectangular fill light at (x, n, up), facing ``aim``."""
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy, ld.color, ld.size = power, colour, size * SCALE
        lo = bpy.data.objects.new(name, ld)
        lo.location = tuple(float(v) * SCALE for v in pos)
        lo.rotation_euler = Vector(-np.asarray(aim, float)).to_track_quat("Z", "Y").to_euler()
        self.sc.collection.objects.link(lo)

    # ---- camera, render
    def setup_camera(self):
        cd = bpy.data.cameras.new("FF9Cam")
        ob = bpy.data.objects.new("FF9Cam", cd)
        self.sc.collection.objects.link(ob)
        b = self.cam["blender"]
        r, u, f = Vector(b["right"]), Vector(b["vertical"]), Vector(b["forward"])
        ob.matrix_world = Matrix(((r.x, u.x, -f.x, b["location"][0]), (r.y, u.y, -f.y, b["location"][1]),
                                  (r.z, u.z, -f.z, b["location"][2]), (0, 0, 0, 1)))
        cd.sensor_fit = "HORIZONTAL"
        cd.sensor_width = 36.0
        # the lens is measured against the WINDOW width (a scrolling room's visible screen), and the
        # painting is wider: shift nothing, just widen the sensor in proportion
        rw, rh = self.cam["range"]
        win = self.cam.get("window_width", rw)
        cd.lens = 18.0 * self.cam["proj"] / (win / 2.0)
        cd.sensor_width = 36.0 * rw / win
        cd.clip_start, cd.clip_end = 1.0, 2000.0
        self.sc.camera = ob
        self.sc.render.resolution_x, self.sc.render.resolution_y = rw * 4, rh * 4
        self.sc.render.resolution_percentage = int(self.args["res"])
        self.sc.render.pixel_aspect_x, self.sc.render.pixel_aspect_y = 14.0, 15.0
        bpy.context.view_layer.update()
        from bpy_extras.object_utils import world_to_camera_view
        worst = 0.0
        for c in self.cam["check"]:
            ndc = world_to_camera_view(self.sc, ob, Vector(c["blender"]))
            worst = max(worst, abs(ndc.x * rw - c["canvas"][0]), abs((1.0 - ndc.y) * rh - c["canvas"][1]))
        print(f"CAMERA CHECK: worst disagreement with the engine projection = {worst:.3f} game px over {len(self.cam['check'])} points")
        if worst > 0.75:
            raise SystemExit("the Blender camera does not reproduce the field camera; not rendering")
        # a multilayer EXR cannot carry a non-square pixel aspect: render square pixels on 15/14 the rows
        self.sc.render.pixel_aspect_x = self.sc.render.pixel_aspect_y = 1.0
        self.sc.render.resolution_y = rh * 4 * 15 // 14
        return ob

    def setup_render(self):
        sc = self.sc
        sc.render.engine = "CYCLES"
        cy = sc.cycles
        cy.samples = int(self.args["spp"])
        cy.use_adaptive_sampling = True
        cy.adaptive_threshold = 0.03
        cy.use_denoising = True
        try:
            cy.denoiser = "OPENIMAGEDENOISE"
        except Exception:                                # noqa: BLE001
            pass
        cy.max_bounces, cy.diffuse_bounces = 4, 2
        cy.caustics_reflective = cy.caustics_refractive = False
        why = "asked for (--device CPU)"
        if self.args["device"] == "GPU":
            # an AMD card through HIP (the owner's PC); with none (a cloud VM, a machine without the HIP runtime) no
            # device is marked and Cycles stays on the CPU, which it uses whatever the device list says
            why = "no HIP GPU found"
            try:
                pr = bpy.context.preferences.addons["cycles"].preferences
                pr.compute_device_type = "HIP"
                pr.get_devices()
                for d in pr.devices:
                    d.use = d.type == "HIP"
                if any(d.use for d in pr.devices):
                    cy.device = "GPU"
                    why = ", ".join(d.name for d in pr.devices if d.use)
            except Exception as e:                       # noqa: BLE001
                why = f"GPU unavailable ({e})"
        print(f"render device: {cy.device}: {why}" + (f"; {sc.render.threads} CPU threads" if cy.device == "CPU" else ""))
        vl = bpy.context.view_layer
        vl.use_pass_z = True
        vl.use_pass_object_index = True
        ims = sc.render.image_settings
        if hasattr(ims, "media_type"):
            try:
                ims.media_type = "MULTI_LAYER_IMAGE"
            except Exception:                            # noqa: BLE001
                pass
        ims.file_format = "OPEN_EXR_MULTILAYER"
        ims.color_depth = "32"
        sc.render.film_transparent = False
        sc.view_settings.view_transform = "Standard"

    def build_meshes(self):
        for (mat, piece, camera, shadow), m in self.mbs.items():
            m.build(f"{mat}_{piece}_{int(camera)}{int(shadow)}", self.mats[mat], pass_index=piece, camera=camera, shadow=shadow)

    def render(self):
        self.build_meshes()
        self.setup_camera()
        self.setup_render()
        out = self.room.out
        tag = self.args["tag"]
        if self.args["save_blend"]:
            bpy.ops.wm.save_as_mainfile(filepath=str(out / f"scene_{tag}.blend"))
        self.sc.render.filepath = str(out / f"render_{tag}.exr")
        faces = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
        print(f"scene: {len(bpy.data.objects)} objects, {faces} faces; rendering at {self.args['spp']} samples")
        bpy.ops.render.render(write_still=True)
        ch = _read_exr(out / f"render_{tag}.exr")
        names = sorted(ch)

        def find(suffixes):
            for s in suffixes:
                for nm in names:
                    if nm.endswith(s):
                        return ch[nm]
            raise KeyError(suffixes)
        rgb = np.stack([find([f"Combined.{c}"]) for c in "RGB"], -1).astype(np.float32)
        idx = find(["Object Index.X", "IndexOB.X", "IndexOB.R"]).astype(np.float32)
        dep = find(["Depth.Z", "Z.Z", ".Z"]).astype(np.float32)
        np.savez_compressed(out / f"render_{tag}.npz", rgb=rgb, index=idx, depth=dep)
        print("wrote", out / f"render_{tag}.npz", rgb.shape)


# --------------------------------------------------------------------------- materials
def _mat_vc(name, rough=0.85):
    """Principled, base colour from the mesh's vertex colours."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes.get("Principled BSDF")
    a = nt.nodes.new("ShaderNodeVertexColor")
    a.layer_name = "Col"
    nt.links.new(a.outputs["Color"], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = rough
    for nm in ("Specular IOR Level", "Specular"):
        if nm in p.inputs:
            p.inputs[nm].default_value = 0.25
            break
    return m


def _mat_glow(name, strength):
    """Emission in the vertex colour: lit windows, lantern glass, crystals, embers."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for nd in list(nt.nodes):
        nt.nodes.remove(nd)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    a = nt.nodes.new("ShaderNodeVertexColor")
    a.layer_name = "Col"
    nt.links.new(a.outputs["Color"], em.inputs["Color"])
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return m


def _read_exr(path):
    import OpenImageIO as oiio
    chans = {}
    sub = 0
    while True:
        buf = oiio.ImageBuf(str(path), sub, 0)
        if buf.has_error or buf.nsubimages == 0:
            break
        spec = buf.spec()
        px = np.asarray(buf.get_pixels(oiio.FLOAT))
        for i, nm in enumerate(spec.channelnames):
            part = spec.getattribute("name") or ""
            chans[(part + "." + nm) if part and not nm.startswith(part) else nm] = px[..., i]
        sub += 1
        if sub >= buf.nsubimages:
            break
    return chans

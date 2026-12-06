"""Vivi's house, built and rendered in Blender on the field's exact camera. The ground plan is plan.py.

    blender -b -P studies/field-painting/vivi-house/bl_scene.py -- [--res 100] [--spp 160] [--lamps 1] [--tag final]

Writes out/render_<tag>.npz: linear RGB, the object-index pass (which front piece each pixel belongs to)
and depth. ``finish.py`` turns that into the painted layers. Run ``cam_export.py`` first.

All positions are (east, north, up) in FF9 world units; see bl_lib.py.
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
import bl_lib as B
from bl_lib import MB, hexc, pick, unit
from plan import (
    DECK_HALF,
    DECK_R,
    DOOR0,
    DOOR_DIR,
    HC,
    PATH_S,
    PHI,
    WALL_H,
    WALL_R,
    path_halfwidth,
)

ARGS = {"res": 100, "spp": 160, "lamps": 1, "tag": "final", "device": "GPU", "save_blend": 0, "grass": 1.0}
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for i in range(0, len(argv) - 1, 2):
    k = argv[i].lstrip("-")
    ARGS[k] = type(ARGS[k])(argv[i + 1]) if k in ARGS and not isinstance(ARGS[k], str) else argv[i + 1]

CAM = json.loads((HERE / "out" / "cam.json").read_text(encoding="utf-8"))
RNG = np.random.default_rng(31520)
UP = np.array([0.0, 0.0, 1.0])

# front pieces: things a character can stand behind. finish.py cuts these out by index.
PIECE = {"fence": 10, "lantern": 11, "sign": 12, "stump": 13, "mailbox": 14, "birch_front": 15}

# --------------------------------------------------------------------------- the plan
SUN = unit(np.array([0.48, 0.42, -0.77]))      # the way sunlight travels: from behind-left of the camera


def path_info(x, n):
    """Distance to the path's centre line, and how far along it (0 = bottom of the picture, 1 = door)."""
    x, n = np.asarray(x, float), np.asarray(n, float)
    shape = x.shape
    p = np.stack([x.ravel(), n.ravel()], -1)
    a, b = PATH_S[:-1], PATH_S[1:]
    ab = b - a
    dmin, tt = np.empty(len(p)), np.empty(len(p))
    for s0 in range(0, len(p), 20000):
        pc = p[s0:s0 + 20000]
        t = np.clip(((pc[:, None, :] - a) * ab).sum(-1) / (ab * ab).sum(-1), 0, 1)
        d = np.linalg.norm(pc[:, None, :] - (a + ab * t[..., None]), axis=-1)
        i = d.argmin(-1)
        r = np.arange(len(pc))
        dmin[s0:s0 + 20000] = d[r, i]
        tt[s0:s0 + 20000] = (i + t[r, i]) / len(a)
    return dmin.reshape(shape), tt.reshape(shape)


def path_mask(x, n):
    """0..1, 0.5 on the path's edge."""
    d, t = path_info(x, n)
    hw = path_halfwidth(t)
    m = 0.5 + (hw - d) / 140.0
    fc = DOOR0 + DOOR_DIR * 330
    df = np.hypot(np.asarray(x) - fc[0], np.asarray(n) - fc[1])
    m = np.maximum(m, 0.5 + (430.0 - df) / 140.0)
    return np.clip(m, 0, 1)


def ground_h(x, n):
    x, n = np.asarray(x, float), np.asarray(n, float)
    d, t = path_info(x, n)
    away = np.clip((d - 300.0) / 800.0, 0, 1)
    h = 95.0 * away ** 1.3 * (0.3 + B.fbm(x / 900.0 + 3, n / 900.0 + 7, 3, 11)) \
        + 16.0 * (B.fbm(x / 170.0, n / 170.0, 3, 5) - 0.5) * away
    dh = np.hypot(x - HC[0], n - HC[1])
    return h * np.clip((dh - 780.0) / 500.0, 0, 1)


def on_ground(x, n, lift=0.0):
    return np.stack([np.asarray(x, float), np.asarray(n, float), ground_h(x, n) + lift], -1)


class Xf:
    """A rotation and an origin, for building a thing in its own frame."""

    def __init__(self, R, origin):
        self.R, self.o = np.asarray(R, float), np.asarray(origin, float)

    def p(self, v):
        return np.asarray(v, float) @ self.R.T + self.o

    def d(self, v):
        return np.asarray(v, float) @ self.R.T


def rot(axis, ang):
    return np.array(Matrix.Rotation(ang, 3, axis))


HOUSE = Xf(rot("Z", PHI), (HC[0], HC[1], 0.0))
HAT = Xf(rot("Z", PHI) @ rot("X", math.radians(-8.0)) @ rot("Y", math.radians(3.0)), (HC[0], HC[1], WALL_H - 40.0))

MBS = {}


def mb(mat, piece=0):
    return MBS.setdefault((mat, piece), MB())


WOOD_ROOF = ["#d9a184", "#e3b094", "#c98a6c", "#bd7a5e", "#ecc4a4", "#b0806a", "#d49878", "#c4927a", "#e6b89a", "#b87458", "#a87862"]
WOOD_ROOF_OLD = ["#8f6a5c", "#a07c6c", "#7c5a50", "#96705e", "#b0806a"]
WOOD_PLANK = ["#b9735a", "#a8684f", "#c08468", "#9a6a55", "#8a5a4a", "#b07a60"]
WOOD_GREY = ["#8b8378", "#77706a", "#9a8f80", "#6e6660"]
WOOD_DARK = ["#5a3a2c", "#4c3228", "#63402f"]
PAINT_BLUE = ["#5f7890", "#526c86", "#6c8498", "#48607a", "#7d7a74", "#566f84"]
FACE_DARK = ["#2b2730", "#332c33", "#24222a"]
BARK = ["#6a4e3c", "#5a4638", "#74584a", "#4e3d33"]
BIRCH = ["#cfc7b5", "#b8b4a4", "#d9d2c0", "#a9a595"]
STONE = ["#948c82", "#a69c8e", "#857c74", "#a0968a", "#78805e", "#b0a090"]
LEAF = ["#588a40", "#6f9c4a", "#467438", "#80a650", "#3c6836", "#8ea04c"]
LEAF_DARK = ["#2f5f3a", "#2c6a5c", "#274f38", "#3a7446", "#1f4636"]
GRASS = ["#4c5c34", "#566436", "#40502e", "#5f6a3a", "#37492c", "#4e5d34", "#334a30", "#445839", "#686e3c", "#3a4a28"]
PINK = ["#d84a8a", "#e86aa0", "#c93a78", "#f08ab4"]
CAP = ["#c8402c", "#d5502f", "#b83424", "#d9603a"]


# --------------------------------------------------------------------------- ground
def build_ground():
    xs = np.arange(-5200, 5201, 40.0)
    ns = np.arange(-4200, 7001, 40.0)
    X, N = np.meshgrid(xs, ns)
    Hh = ground_h(X, N)
    m = path_mask(X, N)
    moss = B.fbm(X / 420.0 + 2, N / 420.0 + 9, 4, 3)
    base = np.where((moss > 0.55)[..., None], hexc("#44542e"), hexc("#38462c"))
    earth = hexc("#946a58")
    yard = np.clip(1.0 - (np.hypot(X - HC[0], N - (HC[1] - 250)) - 1150.0) / 500.0, 0, 1)
    bare = np.clip((B.fbm(X / 300.0 + 30, N / 300.0, 3, 8) - 0.55 + 0.3 * yard) * 5, 0, 1)[..., None]
    col = base * (1 - bare) + earth * bare
    v = np.stack([X, N, Hh], -1).reshape(-1, 3)
    W, Hn = len(xs), len(ns)
    idx = np.arange(W * Hn).reshape(Hn, W)
    q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
    uv = np.stack([m.ravel(), np.zeros(m.size)], -1)
    g = mb("ground")
    g.add(v, col.reshape(-1, 3), quads=q, uv=uv, smooth=True)


def scatter(n, xr, nr, rng=RNG):
    return rng.uniform(xr[0], xr[1], n), rng.uniform(nr[0], nr[1], n)


def deck_area(x, n, margin=0.0):
    """True on the plank deck that wraps the front of the house."""
    dx, dn = np.asarray(x) - HC[0], np.asarray(n) - HC[1]
    r = np.hypot(dx, dn)
    a = np.arctan2(dn, dx) - (math.atan2(DOOR_DIR[1], DOOR_DIR[0]))
    a = np.abs(np.angle(np.exp(1j * a)))
    return (r < DECK_R + margin) & (a < DECK_HALF + margin / 900.0)


def clear_of_things(x, n, margin=0.0):
    """True where the ground is free: off the path, outside the house."""
    ok = path_mask(x, n) < 0.36
    ok &= np.hypot(x - HC[0], n - HC[1]) > 760 + margin
    ok &= ~deck_area(x, n, 40 + margin)
    return ok


def build_grass():
    n = int(90000 * ARGS["grass"])
    x, nn = scatter(n, (-2700, 2700), (-3500, 4600))
    lush = B.fbm(x / 520.0, nn / 520.0, 3, 21)
    yard = np.clip(1.0 - (np.hypot(x - HC[0], nn - (HC[1] - 250)) - 1150.0) / 500.0, 0, 1)
    keep = clear_of_things(x, nn) & (lush - 0.3 * yard > 0.36) & (RNG.uniform(0, 1, n) < np.clip((lush - 0.33) * 4.5, 0.1, 1))
    x, nn, lush = x[keep], nn[keep], lush[keep]
    per = 7
    T = len(x)
    ang = RNG.uniform(0, 2 * math.pi, (T, per))
    rad = RNG.uniform(0, 34, (T, per))
    bx = (x[:, None] + np.cos(ang) * rad).ravel()
    bn = (nn[:, None] + np.sin(ang) * rad).ravel()
    lean = np.stack([np.cos(ang).ravel(), np.sin(ang).ravel(), np.zeros(T * per)], -1) * RNG.uniform(0.25, 1.0, (T * per, 1))
    tall = np.repeat(0.55 + 1.3 * np.clip(lush - 0.34, 0, 0.5) + RNG.uniform(0, 0.35, T), per)
    hgt = RNG.uniform(52, 98, T * per) * tall
    tone = np.repeat(pick(RNG, GRASS, T, 0.14), per, axis=0) * RNG.uniform(0.85, 1.12, (T * per, 1))
    patch = B.fbm(bx / 900.0 + 60, bn / 900.0 + 7, 2, 41)[:, None]
    tone = tone * np.where(patch > 0.5, np.array([1.1, 1.04, 0.8]), np.array([0.86, 0.97, 1.08]))
    B.blades(mb("grass"), on_ground(bx, bn, -4), lean, hgt, RNG.uniform(7, 14, T * per), tone, RNG)
    # coarse tufts: fewer, bigger blades, the ones a painter would actually draw
    k = int(1000 * ARGS["grass"])
    x, nn = scatter(k, (-2600, 2600), (-3400, 3600))
    keep = clear_of_things(x, nn, 10)
    x, nn = x[keep], nn[keep]
    per = 10
    T = len(x)
    ang = RNG.uniform(0, 2 * math.pi, (T, per))
    bx = (x[:, None] + np.cos(ang) * RNG.uniform(0, 26, (T, per))).ravel()
    bn = (nn[:, None] + np.sin(ang) * RNG.uniform(0, 26, (T, per))).ravel()
    lean = np.stack([np.cos(ang).ravel(), np.sin(ang).ravel(), np.zeros(T * per)], -1) * RNG.uniform(0.5, 1.5, (T * per, 1))
    B.blades(mb("grass"), on_ground(bx, bn, -4), lean, RNG.uniform(90, 165, T * per), RNG.uniform(13, 23, T * per),
             np.repeat(pick(RNG, GRASS + LEAF, T, 0.14), per, axis=0), RNG)
    # litter: fallen strips of roof, twigs and dead leaves, on the grass and the path alike
    k = 520
    x, nn = scatter(k, (-2000, 2000), (-3300, 1400))
    keep = np.hypot(x - HC[0], nn - HC[1]) > 760
    x, nn = x[keep], nn[keep]
    yaw = RNG.uniform(0, math.pi, len(x))
    Ld = np.stack([np.cos(yaw), np.sin(yaw), RNG.uniform(-0.05, 0.12, len(x))], -1)
    B.planks(mb("wood"), on_ground(x, nn, 9), Ld, np.cross(UP, Ld), RNG.uniform(60, 190, len(x)), RNG.uniform(12, 34, len(x)), 8,
             pick(RNG, WOOD_ROOF + WOOD_ROOF_OLD + WOOD_DARK, len(x), 0.1), taper=RNG.uniform(0.3, 1.0, len(x)), rng=RNG)
    x, nn = scatter(700, (-2200, 2200), (-3300, 1800))
    keep = np.hypot(x - HC[0], nn - HC[1]) > 740
    x, nn = x[keep], nn[keep]
    yaw = RNG.uniform(0, 2 * math.pi, len(x))
    B.leaves(mb("leaf"), on_ground(x, nn, 7), np.stack([np.cos(yaw), np.sin(yaw), np.zeros(len(x))], -1),
             np.broadcast_to(UP, (len(x), 3)) + RNG.normal(0, 0.25, (len(x), 3)), RNG.uniform(50, 95, len(x)),
             RNG.uniform(26, 48, len(x)), pick(RNG, ["#b99a4a", "#a8763e", "#c9b060", "#8a6a3c", "#9aa04a"], len(x), 0.1))
    # broad-leaf weeds
    k = int(520 * ARGS["grass"])
    x, nn = scatter(k, (-2600, 2600), (-3400, 4200))
    keep = clear_of_things(x, nn, 40)
    x, nn = x[keep], nn[keep]
    for i in range(len(x)):
        m = RNG.integers(5, 9)
        a = np.linspace(0, 2 * math.pi, m, endpoint=False) + RNG.uniform(0, 6)
        ax = np.stack([np.cos(a), np.sin(a), RNG.uniform(0.5, 1.3, m)], -1)
        base = on_ground(np.full(m, x[i]), np.full(m, nn[i]), 6)
        ln = RNG.uniform(70, 150)
        B.leaves(mb("leaf"), base, ax, np.broadcast_to(UP, (m, 3)) + ax * 0.3, ln, ln * 0.5,
                 pick(RNG, LEAF + GRASS[:4], m, 0.12))
    # little flowers: specks of colour, in drifts
    k = int(700 * ARGS["grass"])
    x, nn = scatter(k, (-2200, 2200), (-3200, 2200))
    keep = clear_of_things(x, nn, 20) & (B.fbm(x / 380.0 + 40, nn / 380.0, 2, 33) > 0.56)
    x, nn = x[keep], nn[keep]
    for cols in (["#f2e9d8", "#f4f0e6"], ["#f0c84a", "#e8b83a"], ["#e86aa0", "#d84a8a"]):
        sel = RNG.uniform(0, 1, len(x)) < 0.34
        B.blossom(mb("leaf"), RNG, on_ground(x[sel], nn[sel], RNG.uniform(60, 100, int(sel.sum()))), 9.0, cols, per=2)


def build_path_stones():
    """Edging stones and a few proud slabs: the shader paves the path, these give it real edges."""
    g = mb("stone")
    t = RNG.uniform(0.02, 0.97, 150)
    idx = (t * (len(PATH_S) - 1)).astype(int)
    p = PATH_S[idx]
    tan = unit(PATH_S[np.minimum(idx + 1, len(PATH_S) - 1)] - PATH_S[np.maximum(idx - 1, 0)])
    nor = np.stack([-tan[:, 1], tan[:, 0]], -1)
    side = RNG.choice([-1.0, 1.0], len(t))
    off = path_halfwidth(t) * RNG.uniform(0.9, 1.25, len(t))
    q = p + nor * (side * off)[:, None]
    keep = RNG.uniform(0, 1, len(t)) < 0.55
    q = q[keep]
    r = np.stack([RNG.uniform(34, 78, len(q)), RNG.uniform(30, 62, len(q)), RNG.uniform(16, 34, len(q))], -1)
    B.blobs(g, on_ground(q[:, 0], q[:, 1], 6), r, pick(RNG, ["#7c746a", "#8a8074", "#6e7252", "#93877a", "#64684c"], len(q), 0.1), RNG, lump=0.2)
    # pebbles scattered on the path itself
    x, nn = scatter(700, (-900, 700), (-3400, -150))
    keep = path_mask(x, nn) > 0.6
    x, nn = x[keep], nn[keep]
    r = np.stack([RNG.uniform(12, 34, len(x)), RNG.uniform(10, 28, len(x)), RNG.uniform(6, 14, len(x))], -1)
    B.blobs(g, on_ground(x, nn, 3), r, pick(RNG, ["#c49a84", "#b88a74", "#d2ab94", "#a8907f"], len(x), 0.1), RNG,
            lump=0.22, rings=4, segs=6)


# --------------------------------------------------------------------------- the house
def wall_r(h):
    return WALL_R + 46.0 * np.sin(math.pi * np.clip(np.asarray(h, float) / WALL_H, 0, 1)) ** 0.8


def build_house_body():
    w, wd = mb("wood"), mb("wood")
    n_st = 44
    th = np.arange(n_st) * 2 * math.pi / n_st + 0.03
    dth = np.angle(np.exp(1j * (th + math.pi / 2)))            # angle away from the door, which is at -90 deg
    door = np.abs(dth) < 0.30
    face = np.abs(dth) < 1.2
    width = 2 * math.pi * (WALL_R + 30) / n_st * 0.93

    def staves(h0, h1, sel, colours, jit=0.07):
        k = int(sel.sum())
        if not k:
            return
        a = th[sel]
        rad = np.stack([np.cos(a), np.sin(a), np.zeros(k)], -1)
        r0, r1 = wall_r(h0), wall_r(h1)
        p0 = rad * r0 + UP * (h0 + RNG.uniform(-8, 8, (k, 1)))
        p1 = rad * r1 + UP * h1
        Ld = unit(p1 - p0)
        Wd = np.cross(rad, Ld)
        bow = (wall_r((h0 + h1) / 2) - (r0 + r1) / 2) / max(h1 - h0, 1)
        B.planks(w, HOUSE.p(p0), HOUSE.d(Ld), HOUSE.d(Wd), (h1 - h0) + RNG.uniform(-10, 14, k),
                 width * RNG.uniform(0.86, 1.0, k), 34, pick(RNG, colours, k, jit), bow=bow, segs=3, rng=RNG)

    staves(45, 410, ~door, PAINT_BLUE, 0.16)
    staves(410, WALL_H + 20, face & ~door, FACE_DARK, 0.04)
    staves(410, WALL_H + 20, ~face, WOOD_GREY, 0.14)
    staves(640, WALL_H + 20, door, FACE_DARK, 0.04)
    # the dark core behind the gaps, and the floor of the doorway
    prof = [(float(wall_r(h)) - 26, h) for h in np.linspace(0, WALL_H + 10, 9)]
    B.lathe(mb("stone"), prof, (HC[0], HC[1], 0), hexc("#1d1718"), segs=36)
    # a belt where the paint stops
    a = np.linspace(-math.pi / 2 + 0.33, 1.5 * math.pi - 0.33, 60)
    r = float(wall_r(410)) + 30
    ring = np.stack([np.cos(a) * r, np.sin(a) * r, np.full(len(a), 410.0) + 6 * np.sin(a * 5)], -1)
    B.rope(wd, HOUSE.p(ring), 30, hexc("#c2a05e"), rng=RNG)
    B.rope(wd, HOUSE.p(ring + UP * 50), 22, hexc("#a88a50"), rng=RNG)
    # stone footing
    a = np.linspace(0, 2 * math.pi, 30, endpoint=False) + RNG.uniform(-0.05, 0.05, 30)
    a = a[np.abs(np.angle(np.exp(1j * (a + math.pi / 2)))) > DECK_HALF + 0.05]
    c = np.stack([np.cos(a) * 690, np.sin(a) * 690, RNG.uniform(30, 60, len(a))], -1)
    r = np.stack([RNG.uniform(110, 170, len(a)), RNG.uniform(80, 110, len(a)), RNG.uniform(70, 120, len(a))], -1)
    B.blobs(mb("stone"), HOUSE.p(c), r, pick(RNG, STONE, len(a), 0.1), RNG, lump=0.2)

    # the door: an arch of boards in a heavy frame
    y = -(WALL_R + 18)
    xs = np.linspace(-150, 150, 5)
    hs = 470 + 150 * np.cos(xs / 190.0 * math.pi / 2)
    p0 = np.stack([xs, np.full(5, y), np.full(5, 22.0)], -1)
    B.planks(wd, HOUSE.p(p0), HOUSE.d(UP), HOUSE.d((1, 0, 0)), hs, 71, 22,
             pick(RNG, ["#8a5a40", "#7a4c36", "#93624a"], 5, 0.06), rng=RNG)
    for hb in (150.0, 400.0):
        B.planks(wd, HOUSE.p((-178, y - 16, hb)), HOUSE.d((1, 0, 0)), HOUSE.d(UP), 356, 54, 16, hexc("#5a3a2c"), rng=RNG)
    arch = [(-205, y - 8, 0), (-212, y - 8, 300), (-190, y - 8, 520), (-110, y - 8, 640), (0, y - 8, 682),
            (110, y - 8, 640), (190, y - 8, 520), (212, y - 8, 300), (205, y - 8, 0)]
    B.tube(wd, HOUSE.p(B.smooth_path(arch, 5)), 38, hexc("#6a4632"), sides=8, rng=RNG)
    B.blobs(mb("metal"), HOUSE.p((108, y - 34, 290)), (20, 20, 20), hexc("#b8943a"), RNG, lump=0.05)
    # the deck: boards fanned round the front of the house, as the village builds them
    nd = 34
    a = -math.pi / 2 + np.linspace(-DECK_HALF, DECK_HALF, nd) + RNG.uniform(-0.012, 0.012, nd)
    rad = np.stack([np.cos(a), np.sin(a), np.zeros(nd)], -1)
    r0 = WALL_R + 26
    ln = (DECK_R - r0) + RNG.uniform(-70, 60, nd)
    step = 2 * DECK_HALF / (nd - 1)
    B.planks(wd, HOUSE.p(rad * r0 + UP * 14), HOUSE.d(rad), HOUSE.d(np.cross(UP, rad)), ln, r0 * step * 0.93, 24,
             pick(RNG, WOOD_PLANK, nd, 0.1), taper=(r0 + ln) / r0, bend=RNG.uniform(-0.004, 0.004, nd), segs=2, rng=RNG)
    B.planks(wd, HOUSE.p((-190, -(WALL_R + 34), 34)), HOUSE.d((1, 0, 0)), HOUSE.d((0, -1, 0.0)), 380, 96, 22,
             pick(RNG, WOOD_PLANK, 1, 0.06)[0], rng=RNG)

    # the eyes: two oval windows, lit from inside
    glow = mb("glow")
    for sgn in (-1.0, 1.0):
        a0 = -math.pi / 2 + sgn * 0.63
        hw = 505.0
        rr = float(wall_r(hw)) + 14
        c = np.array([math.cos(a0) * rr, math.sin(a0) * rr, hw])
        rad = np.array([math.cos(a0), math.sin(a0), 0.0])
        tg = np.array([-math.sin(a0), math.cos(a0), 0.0])
        t = np.linspace(0, 2 * math.pi, 22)
        ring = c + np.cos(t)[:, None] * tg * 100 + np.sin(t)[:, None] * UP * 116 + rad * 12
        B.tube(wd, HOUSE.p(ring), 23, hexc("#4a3226"), sides=7, cap=False, rng=RNG)
        disc = c + np.cos(t[:-1])[:, None] * tg * 96 + np.sin(t[:-1])[:, None] * UP * 112
        v = np.vstack([disc, c + rad * 10])
        k = len(disc)
        glow.add(HOUSE.p(v), hexc("#ffd060"), tris=[(i, (i + 1) % k, k) for i in range(k)])


def hat_surface(rho, th):
    """The brim: height above the hat's origin at radius rho, angle th (hat frame)."""
    f = np.clip((rho - 520.0) / 480.0, 0, 1.4)
    wave = 55 * np.sin(3 * th + 0.6) + 30 * np.sin(5 * th + 2.0)
    return 80.0 - 0.25 * (rho - 520.0) + wave * f ** 1.5


def hat_edge(th):
    return 965.0 + 50 * np.sin(2 * th + 1.0) + 28 * np.sin(7 * th)


def build_hat():
    w = mb("wood")
    # brim underlay
    th = np.linspace(0, 2 * math.pi, 72, endpoint=False)
    fr = np.linspace(0, 1, 7)
    RHO = 500 + (hat_edge(th)[None, :] - 500) * fr[:, None]
    TH = np.broadcast_to(th, RHO.shape)
    v = np.stack([RHO * np.cos(TH), RHO * np.sin(TH), hat_surface(RHO, TH) - 14], -1)
    A = len(th)
    q = [(k * A + s, k * A + (s + 1) % A, (k + 1) * A + (s + 1) % A, (k + 1) * A + s) for k in range(len(fr) - 1)
         for s in range(A)]
    mb("stone").add(HAT.p(v.reshape(-1, 3)), hexc("#4a2e28"), quads=q, smooth=True)
    # rafters under the brim, the ends of poles showing
    for a in np.linspace(0, 2 * math.pi, 14, endpoint=False) + 0.2:
        r0, r1 = 560.0, float(hat_edge(a)) - 30
        pts = np.array([(math.cos(a) * r, math.sin(a) * r, float(hat_surface(r, a)) - 40) for r in (r0, (r0 + r1) / 2, r1)])
        B.tube(w, HAT.p(pts), [30, 27, 22], pick(RNG, WOOD_DARK, 1)[0], sides=6, rng=RNG)

    def patch(a, t):
        """A sewn-on patch: strips of another colour in one area."""
        d1 = np.abs(np.angle(np.exp(1j * (a - 4.15)))) < 0.33
        d2 = np.abs(np.angle(np.exp(1j * (a - 5.55)))) < 0.25
        return (d1 & (t > 0.18) & (t < 0.42)) | (d2 & (t > 0.5) & (t < 0.68))

    # brim strips, outermost tier first so inner tiers lie on top
    for ti, rho0 in enumerate((880.0, 800.0, 715.0, 630.0, 545.0)):
        cnt = int(2 * math.pi * rho0 / 30)
        a = np.linspace(0, 2 * math.pi, cnt, endpoint=False) + RNG.uniform(-0.04, 0.04, cnt)
        lift = 10 + 7 * ti + RNG.uniform(0, 10, cnt)
        p0 = np.stack([rho0 * np.cos(a), rho0 * np.sin(a), hat_surface(rho0, a) + lift], -1)
        p1 = np.stack([(rho0 + 60) * np.cos(a), (rho0 + 60) * np.sin(a), hat_surface(rho0 + 60, a) + lift], -1)
        Ld = unit(p1 - p0)
        tg = np.stack([-np.sin(a), np.cos(a), np.zeros(cnt)], -1)
        yaw = RNG.normal(0, 0.2, cnt)[:, None]
        Ld2 = unit(Ld * np.cos(yaw) + tg * np.sin(yaw))
        Wd = np.cross(np.cross(Ld2, tg), Ld2)
        Wd = np.where((Wd * tg).sum(-1, keepdims=True) < 0, -Wd, Wd)
        front = np.clip(-np.sin(a), 0, 1)                     # 1 at the door side: keep the fringe short there
        ln = (RNG.uniform(250, 430, cnt) * (1 - 0.35 * front)) if ti == 0 else RNG.uniform(210, 340, cnt)
        bend = RNG.uniform(-0.2, -0.03, cnt) * (1 - 0.6 * front) if ti == 0 else RNG.uniform(-0.07, 0.06, cnt)
        col = pick(RNG, WOOD_ROOF, cnt, 0.12)
        B.planks(w, HAT.p(p0), HAT.d(Ld2), HAT.d(Wd), ln, RNG.uniform(18, 46, cnt), 9, col,
                 taper=RNG.uniform(0.3, 0.85, cnt), bend=bend, segs=2, rng=RNG)

    # the crown: a tall cone whose tip flops over to the east
    ctrl = np.array([(0, 0, 60), (20, 0, 420), (95, -10, 740), (250, -25, 930), (430, -40, 985), (570, -50, 920),
                     (640, -55, 800)], float)
    crad = np.array([540, 400, 262, 156, 96, 50, 12], float)
    axis = B.smooth_path(ctrl, 6)
    rad = np.maximum(B.smooth_path(crad[:, None], 6)[:, 0], 8.0)
    K = len(axis)
    tan = unit(np.gradient(axis, axis=0))
    e1 = [unit(np.cross(tan[0], np.array([0.0, 1.0, 0.0])))]
    for k in range(1, K):
        e1.append(unit(e1[-1] - tan[k] * (e1[-1] @ tan[k])))
    e1 = np.array(e1)
    e2 = np.cross(tan, e1)
    B.tube(mb("stone"), HAT.p(axis), rad * 0.97, hexc("#4a2e28"), sides=14)
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(axis, axis=0), axis=1))])
    total = arc[-1]
    s = 90.0
    tiers = []
    while s < total - 20:
        tiers.append(s)
        s += 50.0
    for s in tiers[::-1]:                                    # top first: lower tiers are added last, but each
        k = np.searchsorted(arc, s)                          # strip hangs DOWN over the tier below it
        f = (s - arc[k - 1]) / max(arc[k] - arc[k - 1], 1e-6)
        ctr = axis[k - 1] * (1 - f) + axis[k] * f
        r = rad[k - 1] * (1 - f) + rad[k] * f
        t_, a1, a2 = tan[k], e1[k], e2[k]
        cnt = max(9, int(2 * math.pi * r / 27))
        a = np.linspace(0, 2 * math.pi, cnt, endpoint=False) + RNG.uniform(0, 1)
        out = np.cos(a)[:, None] * a1 + np.sin(a)[:, None] * a2
        tg = -np.sin(a)[:, None] * a1 + np.cos(a)[:, None] * a2
        p0 = ctr + out * (r + 10 + RNG.uniform(0, 14, cnt))[:, None]
        slope = (rad[max(k - 3, 0)] - r) / max(arc[k] - arc[max(k - 3, 0)], 1e-6)
        Ld = unit(-t_ + out * slope)
        yaw = RNG.normal(0, 0.2, cnt)[:, None]
        Ld = unit(Ld * np.cos(yaw) + tg * np.sin(yaw))
        Wd = np.cross(out, Ld)
        frac = s / total
        ln = np.minimum(RNG.uniform(260, 440, cnt), 2.4 * r + 140)
        wdt = np.minimum(RNG.uniform(18, 44, cnt), 0.25 * r + 10)
        col = np.where((RNG.uniform(0, 1, cnt) < 0.25 + 0.5 * frac)[:, None], pick(RNG, WOOD_ROOF_OLD, cnt, 0.08),
                       pick(RNG, WOOD_ROOF, cnt, 0.09))
        pm = patch(np.arctan2((out @ HAT.R.T)[:, 1], (out @ HAT.R.T)[:, 0]) % (2 * math.pi), frac)
        col = np.where(pm[:, None], pick(RNG, ["#b9963e", "#c9a64a", "#a8842f"], cnt, 0.06), col)
        B.planks(w, HAT.p(p0), HAT.d(Ld), HAT.d(Wd), ln, wdt, 9, col, taper=RNG.uniform(0.3, 0.85, cnt),
                 bend=RNG.uniform(0.0, 0.14, cnt), segs=2, rng=RNG)
    # the hat band, tied at the front
    a = np.linspace(0, 2 * math.pi, 49)
    for s_b, tr in ((300.0, 30.0), (352.0, 24.0)):
        k = int(np.searchsorted(arc, s_b))
        rr = rad[k] + 44
        ring = axis[k] + (np.cos(a)[:, None] * e1[k] + np.sin(a)[:, None] * e2[k]) * rr + tan[k] * (7 * np.sin(4 * a))[:, None]
        B.rope(w, HAT.p(ring), tr * 1.1, hexc("#c9a85c"), rng=RNG)
    k = int(np.searchsorted(arc, 326.0))
    knot = axis[k] + np.array([-0.25, -0.97, 0.0]) * (rad[k] + 62)
    B.blobs(w, HAT.p(knot), (62, 46, 58), hexc("#b89850"), RNG, lump=0.12)
    for sx in (-1, 1):
        pts = np.array([knot, knot + (sx * 50, -40, -120), knot + (sx * 95, -60, -260)], float)
        B.tube(w, HAT.p(pts), [17, 14, 9], hexc("#c9a85c"), sides=6, rng=RNG)
    # the stovepipe
    pipe = np.array([(-370, 200, 200), (-410, 240, 500), (-470, 270, 700), (-445, 285, 840)], float)
    B.tube(mb("metal"), HAT.p(B.smooth_path(pipe, 4)), 56, hexc("#3c3b42"), sides=10, rng=RNG)
    cap = HAT.p(pipe[-1])
    B.lathe(mb("metal"), [(100, 0), (92, 18), (20, 80), (0, 88)], (cap[0], cap[1], cap[2] + 30), hexc("#4a4850"), segs=12)


# --------------------------------------------------------------------------- trees and foliage
def birch(piece, base, top, r0, r1, clouds, seed, flowers=True, colours=LEAF):
    rng = np.random.default_rng(seed)
    b, t = np.array(base, float), np.array(top, float)
    b[2] = float(ground_h(b[0], b[1])) - 10
    mid = (b + t) / 2 + np.array([rng.uniform(-60, 60), rng.uniform(-40, 40), 0])
    pts = B.smooth_path([b, (b + mid) / 2 + rng.normal(0, 14, 3), mid, (mid + t) / 2 + rng.normal(0, 14, 3), t], 4)
    K = len(pts)
    rr = np.linspace(r0, r1, K)
    band = (B.vnoise(np.arange(K) * 0.9, np.zeros(K), seed) > 0.72)
    col = np.where(band[:, None], hexc("#6a665c"), pick(rng, BIRCH, K, 0.05))
    B.tube(mb("bark_pale", piece), pts, rr, col, sides=8, rng=rng)
    L = mb("leaf", piece)
    for (frac, off, radii, n, size) in clouds:
        c = b + (t - b) * frac + np.array(off, float)
        # a twig out to the clump
        B.tube(mb("bark_pale", piece), [b + (t - b) * (frac - 0.04), (b + (t - b) * frac + c) / 2 + UP * 20, c],
               [r1 * 0.7, r1 * 0.5, r1 * 0.3], hexc("#8a8472"), sides=5, rng=rng)
        B.leaf_cloud(L, rng, c, radii, int(n * 1.9), size * 0.6, colours,
                     flower=(int(n * 0.2), size * 0.17, PINK) if flowers else None)


def build_birches():
    # beside the house, holding up the brim, wound with flowering vine
    birch(0, (-760, -40, 0), (-700, 40, 2900), 44, 26,
          [(0.33, (-130, -160, 0), (300, 240, 200), 150, 105), (0.44, (120, -210, 40), (280, 220, 190), 130, 100),
           (0.56, (-200, -100, 0), (330, 260, 220), 150, 110)], 101)
    birch(0, (1010, -260, 0), (1090, -180, 2900), 42, 26,
          [(0.30, (90, -180, 0), (300, 230, 200), 140, 105), (0.42, (-170, -230, 30), (270, 210, 180), 120, 98),
           (0.52, (160, -120, 0), (300, 240, 210), 130, 105)], 102)
    # the framing tree in the near left corner: a front piece
    birch(PIECE["birch_front"], (-1150, -2620, 0), (-1010, -2560, 3000), 60, 38,
          [(0.74, (120, 60, 0), (380, 280, 230), 170, 120), (0.82, (-80, 120, 60), (420, 300, 240), 180, 125),
           (0.9, (200, 0, 0), (400, 300, 220), 170, 120)], 103, flowers=False)


def build_forest():
    bark, L = mb("bark"), mb("leaf_dark")
    rng = np.random.default_rng(77)
    spots = [(-2500, 1500, 250), (-1700, 2300, 300), (-950, 3300, 330), (1500, 1900, 290), (2400, 1300, 260),
             (2100, 3000, 340), (600, 3800, 320), (-300, 2700, 260), (-2900, 3200, 330), (3100, 2400, 300),
             (-1900, 4300, 340), (1300, 4500, 330), (-3300, 700, 270), (3300, 500, 280), (-600, 4700, 300),
             (2700, 4300, 320), (-2300, -400, 200), (2500, -600, 210)]
    for (x, n, r) in spots:
        lean = rng.normal(0, 90, 2)
        base = np.array([x, n, float(ground_h(x, n)) - 20])
        pts = B.smooth_path([base, base + (lean[0] * 0.3, lean[1] * 0.3, 900), base + (lean[0], lean[1], 2300),
                             base + (lean[0] * 1.8, lean[1] * 1.8, 4300)], 4)
        K = len(pts)
        rr = r * (1.0 + 0.9 * np.exp(-np.linspace(0, 5, K) * 2.2)) * np.linspace(1.0, 0.72, K)
        B.tube(bark, pts, rr, pick(rng, BARK, K, 0.06), sides=12, rng=rng)
        for _ in range(rng.integers(2, 5)):                    # roots
            a = rng.uniform(0, 2 * math.pi)
            d = np.array([math.cos(a), math.sin(a), 0])
            B.tube(bark, [base + d * r * 0.6 + UP * 260, base + d * r * 1.5 + UP * 90, base + d * r * 2.6 - UP * 20],
                   [r * 0.42, r * 0.3, r * 0.14], pick(rng, BARK, 1)[0], sides=7, rng=rng)
        for _ in range(rng.integers(1, 3)):                    # low boughs with hanging leaves
            a = rng.uniform(0, 2 * math.pi)
            d = np.array([math.cos(a), math.sin(a), 0])
            h = rng.uniform(1100, 2200)
            tip = base + d * rng.uniform(700, 1200) + UP * (h + rng.uniform(100, 400))
            B.tube(bark, [base + UP * h, (base + UP * h + tip) / 2 + UP * 120, tip], [r * 0.3, r * 0.2, r * 0.08],
                   pick(rng, BARK, 1)[0], sides=6, rng=rng)
            B.leaf_cloud(L, rng, tip, (480, 420, 300), 260, 100, LEAF_DARK)
    # bushes and ferns behind and beside the house
    for _ in range(46):
        x, n = rng.uniform(-3200, 3200), rng.uniform(900, 4600)
        if math.hypot(x - HC[0], n - HC[1]) < 950:
            continue
        s = rng.uniform(220, 460)
        B.leaf_cloud(L, rng, (x, n, float(ground_h(x, n)) + s * 0.55), (s * 1.3, s * 1.1, s * 0.75), int(s * 0.9),
                     rng.uniform(75, 110), LEAF_DARK if rng.uniform() < 0.7 else LEAF)
    for (x, n, s) in ((-1500, 300, 330), (-1250, 900, 380), (1500, 500, 340), (1700, -300, 280), (-1900, -900, 300),
                      (1900, -1500, 320), (-1700, -2000, 260), (1500, -2700, 300), (850, 1300, 360), (-700, 1450, 380)):
        B.leaf_cloud(mb("leaf"), rng, (x, n, float(ground_h(x, n)) + s * 0.5), (s * 1.2, s, s * 0.7), int(s * 0.9), 80,
                     LEAF, flower=(12, 13, PINK) if rng.uniform() < 0.5 else None)
    for _ in range(46):
        x, n = rng.uniform(-3300, 3300), rng.uniform(1400, 3900)
        if abs(x - HC[0]) < 700 and n < 2000:
            continue
        s = rng.uniform(260, 520)
        B.leaf_cloud(L if rng.uniform() < 0.75 else mb("leaf"), rng, (x, n, rng.uniform(800, 2100)), (s * 1.3, s, s * 0.6),
                     int(s * 0.8), rng.uniform(80, 115), LEAF_DARK + LEAF[:2], droop=0.5)
    # the far wall of forest
    bd = MB()
    bd.add([(-9000, 6800, -200), (9000, 6800, -200), (9000, 6800, 5200), (-9000, 6800, 5200)], (1, 1, 1),
           quads=[(0, 1, 2, 3)])
    bd.build("backdrop", MATS["backdrop"], shadow=False)


def build_canopy():
    """Leaves high overhead, never seen: they break the sun into pools and dapples."""
    rng = np.random.default_rng(909)
    c = MB()
    pools = [((-20, -330), (900, 700)), ((200, -1500), (520, 600)), ((-330, -2600), (420, 340)),
             ((1100, 1350), (720, 600)), ((560, 250), (520, 480)), ((-900, -1500), (380, 320)), ((1100, -1900), (360, 300)),
             ((-1900, 2700), (520, 480)), ((1900, 3000), (560, 480)), ((400, 3800), (500, 420))]
    step = 430.0
    for gx in np.arange(-3600, 3601, step):
        for gn in np.arange(-4200, 5801, step):
            x, n = gx + rng.uniform(-170, 170), gn + rng.uniform(-170, 170)
            dens = B.fbm(x / 1500.0 + 4, n / 1500.0 + 1, 3, 13)
            inpool = min(((x - px) / rx) ** 2 + ((n - pn) / rn) ** 2 for (px, pn), (rx, rn) in pools)
            far = max(abs(x) / 2100.0, (n - (-600)) / 2700.0 if n > -600 else (-600 - n) / 2700.0)
            p_keep = 0.12 + 0.7 * np.clip((dens - 0.42) * 4, 0, 1)
            if inpool < 1.0:
                p_keep *= 0.04 + 0.2 * inpool
            if far > 1.0:
                p_keep = max(p_keep, 0.8)                      # the edges of the picture stay in shade
            if rng.uniform() > p_keep:
                continue
            h = rng.uniform(2200, 3300)
            t = h / -SUN[2]
            ctr = np.array([x, n, 0.0]) - SUN * t
            s = rng.uniform(260, 430)
            B.leaf_cloud(c, rng, ctr, (s * 1.25, s * 1.25, s * 0.5), int(rng.uniform(26, 44)), rng.uniform(190, 280), LEAF,
                         droop=0.1)
    # small sprays everywhere, pools included: the speckle inside the light
    for _ in range(2600):
        x, n = rng.uniform(-3400, 3400), rng.uniform(-4000, 5400)
        if B.fbm(x / 600.0 + 9, n / 600.0 + 2, 2, 29) < 0.40:
            continue
        h = rng.uniform(1700, 2800)
        ctr = np.array([x, n, 0.0]) - SUN * (h / -SUN[2])
        s = rng.uniform(90, 210)
        B.leaf_cloud(c, rng, ctr, (s, s, s * 0.5), int(rng.uniform(5, 13)), rng.uniform(120, 230), LEAF, droop=0.1)
    c.build("canopy", MATS["gobo"], camera=False)


# --------------------------------------------------------------------------- things outside
def build_fence(piece, pts, seed, broken=()):
    rng = np.random.default_rng(seed)
    w = mb("wood", piece)
    pts = np.array(pts, float)
    tops = []
    for i, (x, n) in enumerate(pts):
        g = float(ground_h(x, n))
        h = rng.uniform(250, 330)
        lean = rng.normal(0, 26, 2)
        p = [(x, n, g - 20), (x + lean[0] * 0.5, n + lean[1] * 0.5, g + h * 0.55), (x + lean[0], n + lean[1], g + h)]
        B.tube(w, B.smooth_path(p, 3), [36, 34, 33, 32, 30, 28, 27], pick(rng, WOOD_PLANK + WOOD_GREY, 1)[0], sides=7, rng=rng)
        B.blobs(w, [(x + lean[0], n + lean[1], g + h + 8)], (38, 38, 26), pick(rng, WOOD_PLANK, 1)[0], rng, lump=0.1)
        tops.append((x + lean[0] * 0.7, n + lean[1] * 0.7, g))
    for i in range(len(pts) - 1):
        a, b = np.array(tops[i]), np.array(tops[i + 1])
        for lvl in (0.42, 0.78):
            ha, hb = 300 * lvl + rng.uniform(-25, 25), 300 * lvl + rng.uniform(-25, 25)
            if (i, lvl) in broken:
                hb = 20.0
            pa, pb = a + UP * ha - (b - a) * 0.08, b + UP * hb + (b - a) * 0.08
            mid = (pa + pb) / 2 + UP * rng.uniform(-22, 22) + rng.normal(0, 8, 3)
            B.tube(w, B.smooth_path([pa, mid, pb], 3), [23, 25, 24, 23, 24, 22, 20],
                   pick(rng, WOOD_PLANK + WOOD_GREY, 1)[0], sides=6, rng=rng)
            for q in (a + UP * ha, b + UP * hb):                # the lashing
                B.blobs(w, [q], (38, 38, 26), hexc("#c9b58a"), rng, lump=0.15, rings=4, segs=6)


def mushrooms(piece, x, n, k, seed, spread=90):
    rng = np.random.default_rng(seed)
    for _ in range(k + 2):
        px, pn = x + rng.normal(0, spread), n + rng.normal(0, spread * 0.7)
        g = float(ground_h(px, pn))
        r = rng.uniform(26, 50)
        h = rng.uniform(55, 110)
        B.lathe(mb("stone", piece), [(r * 0.3, 0), (r * 0.22, h * 0.6), (r * 0.2, h)], (px, pn, g), hexc("#e2d4bc"), segs=8)
        capc = pick(rng, CAP, 1, 0.08)[0]
        B.lathe(mb("cap", piece), [(r * 0.9, h - 6), (r, h + r * 0.08), (r * 0.8, h + r * 0.34), (r * 0.42, h + r * 0.6),
                                   (0.5, h + r * 0.7)], (px, pn, g), capc, segs=10)


def build_props():
    rng = np.random.default_rng(555)
    # fences
    build_fence(PIECE["fence"], [(-1020, -2950), (-900, -2520), (-700, -2150), (-470, -1840)], 201, broken=((1, 0.78),))
    build_fence(0, [(900, -1150), (1120, -820), (1330, -450), (1440, -40)], 202, broken=((2, 0.42),))
    build_fence(0, [(-1130, -620), (-1260, -200), (-1300, 260)], 203)

    # stump with the axe left in it
    sx, sn = 900.0, -1900.0
    g = float(ground_h(sx, sn))
    st = mb("bark", PIECE["stump"])
    cols = np.array([hexc("#5a4638"), hexc("#6a4e3c"), hexc("#74584a"), hexc("#6a4e3c"), hexc("#d2b08a")])
    B.lathe(st, [(215, -10), (170, 40), (146, 120), (140, 200), (132, 214)], (sx, sn, g), cols, segs=14, wobble=0.16,
            seed=4, close_top=True)
    for a in (0.4, 2.1, 3.6, 5.2):
        d = np.array([math.cos(a), math.sin(a), 0])
        B.tube(st, [(sx, sn, g + 90) + d * 120, (sx, sn, g + 30) + d * 230, (sx, sn, g - 20) + d * 330], [60, 42, 18],
               hexc("#5a4638"), sides=7, rng=rng)
    wd = mb("wood", PIECE["stump"])
    B.tube(wd, [(sx + 10, sn - 10, g + 235), (sx - 80, sn - 40, g + 370), (sx - 190, sn - 70, g + 500)], [15, 14, 13],
           hexc("#b98a5c"), sides=6, rng=rng)
    B.planks(mb("metal", PIECE["stump"]), (sx + 40, sn - 4, g + 196), unit((-0.55, -0.2, 0.8)), unit((0.75, 0.2, 0.6)),
             105, 86, 24, hexc("#5a5c64"), taper=1.25, rng=rng)
    mushrooms(PIECE["stump"], sx - 190, sn - 150, 5, 301, 60)

    # the sign at the foot of the path, with a hat cut into it
    px, pn = 470.0, -2480.0
    g = float(ground_h(px, pn))
    sg = mb("wood", PIECE["sign"])
    B.tube(sg, [(px, pn, g - 20), (px + 12, pn, g + 230), (px + 30, pn + 6, g + 470)], [28, 25, 21], hexc("#7a5a4c"), sides=7, rng=rng)
    for i, hb in enumerate((300.0, 392.0)):
        B.planks(sg, (px - 170 + 14 * i, pn - 30, g + hb), unit((1, 0, 0.06 - 0.1 * i)), UP, 360, 86, 24,
                 pick(rng, ["#b98a66", "#a87a58"], 1)[0], rng=rng)
    dk = hexc("#2a2020")
    B.planks(sg, (px - 86, pn - 46, g + 318), (1, 0, 0), UP, 190, 20, 8, dk, rng=rng)             # the brim
    B.planks(sg, (px + 6, pn - 46, g + 326), unit((0.16, 0, 1)), (1, 0, 0), 112, 96, 8, dk, taper=0.08, rng=rng)
    mushrooms(PIECE["sign"], px + 120, pn - 60, 3, 302, 50)

    # the lantern on its bent post
    lx, ln_ = 520.0, -1380.0
    g = float(ground_h(lx, ln_))
    lw = mb("wood", PIECE["lantern"])
    post = B.smooth_path([(lx, ln_, g - 20), (lx + 6, ln_ - 4, g + 300), (lx + 20, ln_ - 10, g + 500),
                          (lx - 60, ln_ - 16, g + 590), (lx - 150, ln_ - 20, g + 580)], 4)
    B.tube(lw, post, np.linspace(31, 15, len(post)), hexc("#6a4e3c"), sides=7, rng=rng)
    hang = np.array([lx - 150, ln_ - 20, g + 580])
    B.tube(mb("metal", PIECE["lantern"]), [hang, hang - UP * 70], 5, hexc("#2c2c30"), sides=4, rng=rng)
    lc = (hang[0], hang[1], hang[2] - 205)
    B.lathe(mb("metal", PIECE["lantern"]), [(8, 135), (50, 120), (60, 108)], lc, hexc("#3a3a40"), segs=8)
    B.lathe(mb("metal", PIECE["lantern"]), [(52, 0), (56, 12), (40, 18)], lc, hexc("#3a3a40"), segs=8)
    B.lathe(mb("lamp", PIECE["lantern"]), [(40, 18), (50, 60), (48, 108)], lc, hexc("#ffc060"), segs=8)
    for a in np.linspace(0, 2 * math.pi, 4, endpoint=False) + 0.4:
        d = np.array([math.cos(a), math.sin(a), 0]) * 53
        B.tube(mb("metal", PIECE["lantern"]), [np.array(lc) + d + UP * 14, np.array(lc) + d + UP * 110], 5, hexc("#2c2c30"),
               sides=4, rng=rng)

    # the mailbox
    mx, mn = -250.0, -1420.0
    g = float(ground_h(mx, mn))
    mw = mb("wood", PIECE["mailbox"])
    B.tube(mw, [(mx, mn, g - 20), (mx - 8, mn, g + 170), (mx - 4, mn, g + 330)], [25, 23, 21], hexc("#7a5a4c"), sides=7, rng=rng)
    B.planks(mw, (mx - 4, mn + 80, g + 392), (0, -1, 0), (1, 0, 0), 190, 124, 112, hexc("#6f8597"), rng=rng)
    B.planks(mw, (mx - 4, mn + 92, g + 458), (0, -1, 0), (1, 0, 0), 214, 150, 18, hexc("#8f5a48"), rng=rng)
    B.tube(mb("metal", PIECE["mailbox"]), [(mx + 66, mn - 20, g + 400), (mx + 70, mn - 20, g + 520)], 5, hexc("#2c2c30"),
           sides=4, rng=rng)
    B.blobs(mb("cap", PIECE["mailbox"]), [(mx + 70, mn - 20, g + 540)], (30, 30, 30), hexc("#d23a2c"), rng, lump=0.08)

    # by the door: barrel, pots, firewood
    def lathe_at(mat, prof, lp, col, **kw):
        p = HOUSE.p(lp)
        B.lathe(mb(mat), prof, (p[0], p[1], p[2]), col, **kw)
    bc = np.array([hexc(c) for c in ("#8a5a40", "#93624a", "#9a6a55", "#93624a", "#8a5a40", "#b98a66")])
    lathe_at("wood", [(92, 0), (116, 60), (124, 128), (116, 196), (96, 252), (88, 256)], (430, -790, 26), bc, segs=14, close_top=True)
    for hb in (58.0, 198.0):
        a = np.linspace(0, 2 * math.pi, 25)
        ring = np.stack([430 + np.cos(a) * 119, -790 + np.sin(a) * 119, np.full(len(a), hb + 26)], -1)
        B.tube(mb("metal"), HOUSE.p(ring), 9, hexc("#3a3a40"), sides=5, cap=False, rng=rng)
    pot = [(60, 0), (96, 40), (104, 90), (80, 140), (58, 160), (70, 176)]
    lathe_at("clay", pot, (-420, -770, 26), hexc("#b5653f"), segs=12)
    lathe_at("clay", [(r * 0.7, h * 0.7) for r, h in pot], (-545, -700, 26), hexc("#a8583a"), segs=12)
    lw2 = mb("wood")
    for row, cnt in enumerate((4, 3, 2)):
        for i in range(cnt):
            c = HOUSE.p((-1010 + 48 * row + i * 96 + rng.uniform(-6, 6), -330, 46 + row * 80))
            d = HOUSE.d((0, -1, 0))
            ln = rng.uniform(110, 150)
            bk = pick(rng, BARK, 1)[0]
            B.tube(lw2, [c - d * 130, c + d * ln, c + d * (ln + 2)], rng.uniform(40, 48),
                   np.array([bk, bk, hexc("#d2b08a")]), sides=8, rng=rng)
    # mushrooms here and there
    for (x, n, k, sd) in ((-560, -1900, 5, 311), (520, -1100, 4, 312), (-900, -1250, 6, 313), (1150, -1250, 4, 314),
                          (-150, -2950, 4, 315), (760, -420, 3, 316), (-1500, -1700, 5, 317)):
        mushrooms(0, x, n, k, sd)
    # stepping stones off the end of the stoop
    for (dx, dn, r) in ((-40, -500, 90), (70, -640, 78), (-60, -780, 84)):
        p = HOUSE.p((dx, -(WALL_R) + dn + 0, 4))
        B.blobs(mb("stone"), [p], (r, r * 0.8, 14), pick(rng, STONE, 1)[0], rng, lump=0.14)


# --------------------------------------------------------------------------- scene, camera, light
MATS = {}


def setup_scene():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    sc = bpy.context.scene
    MATS.update({
        "wood": B.mat_wood(), "stone": B.mat_rough("stone", 2.4, 0.3), "bark": B.mat_bark(),
        "bark_pale": B.mat_rough("bark_pale", 5.0, 0.22, bump=0.5, bump_dist=0.02),
        "leaf": B.mat_leaf("leaf", 0.3), "leaf_dark": B.mat_leaf("leaf_dark", 0.2), "grass": B.mat_leaf("grass", 0.12), "gobo": B.mat_leaf("gobo", 0.0),
        "ground": B.mat_ground(), "metal": B.mat_rough("metal", 6.0, 0.2, rough=0.55, bump=0.3),
        "clay": B.mat_rough("clay", 4.0, 0.18, rough=0.7, bump=0.3), "cap": B.mat_rough("cap", 9.0, 0.16, rough=0.5, bump=0.2),
        # The lit glass is the same in both renders: a light source belongs to the plate. What --lamps
        # switches is only the light the lamps THROW (setup_light), which becomes the additive layer.
        "glow": B.mat_emit("glow", "#ffcf5a", 5.5),
        "lamp": B.mat_emit("lamp", "#ffb648", 14.0),
        "backdrop": B.mat_backdrop(),
    })
    return sc


def setup_camera(sc):
    cd = bpy.data.cameras.new("FF9Cam")
    ob = bpy.data.objects.new("FF9Cam", cd)
    sc.collection.objects.link(ob)
    b = CAM["blender"]
    r, u, f = Vector(b["right"]), Vector(b["vertical"]), Vector(b["forward"])
    M = Matrix(((r.x, u.x, -f.x, b["location"][0]), (r.y, u.y, -f.y, b["location"][1]),
                (r.z, u.z, -f.z, b["location"][2]), (0, 0, 0, 1)))
    ob.matrix_world = M
    cd.sensor_fit = "HORIZONTAL"
    cd.sensor_width = 36.0
    cd.lens = 18.0 * CAM["proj"] / (CAM["range"][0] / 2.0)
    cd.clip_start, cd.clip_end = 1.0, 2000.0
    sc.camera = ob
    rw, rh = CAM["range"]
    sc.render.resolution_x, sc.render.resolution_y = rw * 4, rh * 4
    sc.render.resolution_percentage = int(ARGS["res"])
    sc.render.pixel_aspect_x, sc.render.pixel_aspect_y = 14.0, 15.0       # the engine's 14/15 vertical scale
    bpy.context.view_layer.update()
    from bpy_extras.object_utils import world_to_camera_view
    worst = 0.0
    for c in CAM["check"]:
        ndc = world_to_camera_view(sc, ob, Vector(c["blender"]))
        px, py = ndc.x * rw, (1.0 - ndc.y) * rh
        worst = max(worst, abs(px - c["canvas"][0]), abs(py - c["canvas"][1]))
    print(f"CAMERA CHECK: worst disagreement with the engine projection = {worst:.3f} game px over {len(CAM['check'])} points")
    if worst > 0.75:
        raise SystemExit("the Blender camera does not reproduce the field camera; not rendering")
    # A multilayer EXR cannot carry a non-square pixel aspect, so render the same view with square pixels
    # on 15/14 as many rows (448 * 4 * 15 / 14 = 1920 exactly); finish.py squeezes it back to 1792 rows.
    sc.render.pixel_aspect_x = sc.render.pixel_aspect_y = 1.0
    sc.render.resolution_y = rh * 4 * 15 // 14
    return ob


def setup_light(sc):
    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy = 8.5
    sun.color = (1.0, 0.84, 0.68)
    sun.angle = math.radians(1.0)
    ob = bpy.data.objects.new("Sun", sun)
    sc.collection.objects.link(ob)
    ob.rotation_euler = Vector(-SUN).to_track_quat("Z", "Y").to_euler()
    w = bpy.data.worlds.new("World")
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (*hexc("#a4b0aa"), 1.0)
    bg.inputs["Strength"].default_value = 0.5
    sc.world = w
    if ARGS["lamps"]:
        for name, pos, col, power, rad in (
                ("LanternLight", (370, -1400, 380), (1.0, 0.62, 0.28), 320.0, 0.4),
                ("EyeL", HOUSE.p((-380, -640, 560)), (1.0, 0.72, 0.35), 90.0, 0.6),
                ("EyeR", HOUSE.p((380, -640, 560)), (1.0, 0.72, 0.35), 90.0, 0.6)):
            ld = bpy.data.lights.new(name, "POINT")
            ld.energy, ld.color, ld.shadow_soft_size = power, col, rad
            lo = bpy.data.objects.new(name, ld)
            lo.location = tuple(float(v) * B.SCALE for v in pos)
            sc.collection.objects.link(lo)


def setup_render(sc):
    sc.render.engine = "CYCLES"
    cy = sc.cycles
    cy.samples = int(ARGS["spp"])
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.02
    cy.use_denoising = True
    try:
        cy.denoiser = "OPENIMAGEDENOISE"
    except Exception:                                    # noqa: BLE001
        pass
    cy.max_bounces = 6
    cy.diffuse_bounces = 3
    cy.transmission_bounces = 4
    cy.transparent_max_bounces = 4
    cy.caustics_reflective = cy.caustics_refractive = False
    if ARGS["device"] == "GPU":
        try:
            pr = bpy.context.preferences.addons["cycles"].preferences
            pr.compute_device_type = "HIP"
            pr.get_devices()
            for d in pr.devices:
                d.use = d.type == "HIP"
            if any(d.use for d in pr.devices):
                cy.device = "GPU"
                print("render device: GPU (HIP)", [d.name for d in pr.devices if d.use])
        except Exception as e:                           # noqa: BLE001
            print("GPU unavailable, using CPU:", e)
    vl = bpy.context.view_layer
    vl.use_pass_z = True
    vl.use_pass_object_index = True
    ims = sc.render.image_settings
    if hasattr(ims, "media_type"):
        try:
            ims.media_type = "MULTI_LAYER_IMAGE"
        except Exception:                                # noqa: BLE001
            pass
    ims.file_format = "OPEN_EXR_MULTILAYER"
    ims.color_depth = "32"
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "Standard"


def read_exr(path):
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


def main():
    sc = setup_scene()
    build_ground()
    build_house_body()
    build_hat()
    build_birches()
    build_forest()
    build_props()
    build_path_stones()
    build_grass()
    for (mat, piece), m in MBS.items():
        m.build(f"{mat}_{piece}", MATS[mat], pass_index=piece)
    build_canopy()
    setup_camera(sc)
    setup_light(sc)
    setup_render(sc)
    render_and_save(sc, HERE / "out")


def render_and_save(sc, out):
    """Render the scene and write out/render_<tag>.npz (linear colour, object index, depth)."""
    tag = ARGS["tag"]
    if ARGS["save_blend"]:
        bpy.ops.wm.save_as_mainfile(filepath=str(out / f"scene_{tag}.blend"))
    sc.render.filepath = str(out / f"render_{tag}.exr")
    tris = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
    print(f"scene: {len(bpy.data.objects)} objects, {tris} faces; rendering {sc.render.resolution_x * ARGS['res'] // 100}"
          f" x {sc.render.resolution_y * ARGS['res'] // 100} at {ARGS['spp']} samples")
    bpy.ops.render.render(write_still=True)
    ch = read_exr(out / f"render_{tag}.exr")
    names = sorted(ch)
    print("channels:", names)

    def find(suffixes):
        for s in suffixes:
            for n in names:
                if n.endswith(s):
                    return ch[n]
        raise KeyError(suffixes)
    rgb = np.stack([find([f"Combined.{c}"]) for c in "RGB"], -1).astype(np.float32)
    idx = find(["Object Index.X", "IndexOB.X", "IndexOB.R"]).astype(np.float32)
    dep = find(["Depth.Z", "Z.Z", ".Z"]).astype(np.float32)
    np.savez_compressed(out / f"render_{tag}.npz", rgb=rgb, index=idx, depth=dep)
    print("wrote", out / f"render_{tag}.npz", rgb.shape, "linear mean", float(rgb.mean()))


if __name__ == "__main__":
    main()

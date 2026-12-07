"""The art pass's builders: Vivi's-house quality pieces, made general enough for any Hollowmere room.

The blockout (../blockout) masses a room in flat vertex colours. The art pass rebuilds it on the same camera
and the same ground plan with the render route of studies/field-painting/vivi-house: boards, thatch strips,
grass blades and leaves, procedural wood/stone/ground materials, sun through a leaf canopy. That study's
``bl_lib`` (meshes + materials) and ``finish`` (grade + brush strokes) are loaded from there, not copied.

What is new here is only what that study fixed to one house: a round hut of any size with its door any
way (``house``), its hat with any crown and lean (``hat``), a stick fence along any line (``fence``), a forest
tree (``tree``), the canopy that dapples the sun (``canopy``), grass over any ground (``grass``), and water.

Coordinates are (east, north, up) in FF9 world units, as in both studies. Runs inside Blender, except
``load_vivi``, which the CPython finish uses too.
"""
import importlib.util
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
VIVI = STUDY.parent / "field-painting" / "vivi-house"
UP = np.array([0.0, 0.0, 1.0])

# the village's colours (from the Vivi study, picked off the Black Mage Village rooms)
WOOD_ROOF = ["#d9a184", "#e3b094", "#c98a6c", "#bd7a5e", "#ecc4a4", "#b0806a", "#d49878", "#c4927a", "#e6b89a", "#b87458", "#a87862"]
WOOD_ROOF_OLD = ["#8f6a5c", "#a07c6c", "#7c5a50", "#96705e", "#b0806a"]
WOOD_PLANK = ["#b9735a", "#a8684f", "#c08468", "#9a6a55", "#8a5a4a", "#b07a60"]
WOOD_GREY = ["#8b8378", "#77706a", "#9a8f80", "#6e6660"]
WOOD_DARK = ["#5a3a2c", "#4c3228", "#63402f"]
FACE_DARK = ["#2b2730", "#332c33", "#24222a"]
BARK = ["#6a4e3c", "#5a4638", "#74584a", "#4e3d33"]
STONE = ["#948c82", "#a69c8e", "#857c74", "#a0968a", "#78805e", "#b0a090"]
LEAF = ["#588a40", "#6f9c4a", "#467438", "#80a650", "#3c6836", "#8ea04c"]
LEAF_DARK = ["#2f5f3a", "#2c6a5c", "#274f38", "#3a7446", "#1f4636"]
GRASS = ["#4c5c34", "#566436", "#40502e", "#5f6a3a", "#37492c", "#4e5d34", "#334a30", "#445839", "#686e3c", "#3a4a28"]
PINK = ["#d84a8a", "#e86aa0", "#c93a78", "#f08ab4"]
CAP = ["#c8402c", "#d5502f", "#b83424", "#d9603a"]
CLOTH = ["#b84a3a", "#5f7890", "#e8dcc4", "#8a6a9a", "#c9a64a"]


def load_vivi(name):
    """Import one of the Vivi study's modules under the name ``vivi_<name>``.

    That study's modules import each other by bare names (``plan``, ``rooms``, ``strokes``) that this study
    uses for different modules, and its ``finish`` reads ``--room`` from the command line at import. So the
    load runs with that study first on the path, its own names in sys.modules, and a bare argv; afterwards
    this study's modules are put back. The loaded module keeps references to the Vivi ones it imported."""
    key = f"vivi_{name}"
    if key in sys.modules:
        return sys.modules[key]
    shadow = ("plan", "rooms", "strokes", "bl_lib", "finish")
    saved = {k: sys.modules.pop(k) for k in shadow if k in sys.modules}
    argv = sys.argv
    sys.path.insert(0, str(VIVI))
    sys.argv = [argv[0]]
    try:
        spec = importlib.util.spec_from_file_location(key, VIVI / f"{name}.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[key] = mod
        spec.loader.exec_module(mod)
    finally:
        sys.argv = argv
        sys.path.remove(str(VIVI))
        for k in shadow:
            sys.modules.pop(k, None)
        sys.modules.update(saved)
    return mod


# --------------------------------------------------------------------------- frames
class Xf:
    """A rotation and an origin, for building a thing in its own frame (as the Vivi scene does)."""

    def __init__(self, R, origin):
        self.R, self.o = np.asarray(R, float), np.asarray(origin, float)

    def p(self, v):
        return np.asarray(v, float) @ self.R.T + self.o

    def d(self, v):
        return np.asarray(v, float) @ self.R.T


def rot(axis, ang):
    c, s = math.cos(ang), math.sin(ang)
    if axis == "Z":
        return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])
    if axis == "X":
        return np.array([[1.0, 0, 0], [0, c, -s], [0, s, c]])
    return np.array([[c, 0, s], [0, 1.0, 0], [-s, 0, c]])


def door_frame(centre, door_deg, ground=0.0):
    """The frame of a round thing whose door faces ``door_deg`` (degrees counter-clockwise from east, -90 =
    south): local -y is the door, as in the Vivi house."""
    return Xf(rot("Z", math.radians(door_deg) + math.pi / 2), (centre[0], centre[1], ground))


# --------------------------------------------------------------------------- a round hut
def house(B, mb, rng, frame, R, H, *, piece=0, door=1.0, windows=(), lower=WOOD_PLANK, upper=WOOD_GREY, footing=True,
          dark_door=None):
    """A round hut of upright boards in ``frame`` (door at local -y), radius R, wall height H.

    ``mb(mat, piece)`` returns the batch for a material. ``door`` scales the arched plank door (0 = none).
    ``windows`` = [(local angle rad, centre height, half-width, half-height, glass hex, lit)], the glass lit
    (emissive) or dark. The wall bulges a little at mid height, as the village's huts do."""
    pick, hexc, unit = B.pick, B.hexc, B.unit
    bulge = 46.0 * R / 640.0

    def wall_r(h):
        return R + bulge * np.sin(math.pi * np.clip(np.asarray(h, float) / H, 0, 1)) ** 0.8

    n_st = max(20, int(2 * math.pi * R / 91))
    th = np.arange(n_st) * 2 * math.pi / n_st + 0.03
    dth = np.angle(np.exp(1j * (th + math.pi / 2)))         # from the door, which is at -90 deg
    half_door = (195.0 * door) / R if door else 0.0
    gap = np.abs(dth) < half_door
    width = 2 * math.pi * (R + 30) / n_st * 0.93
    belt = 0.47 * H
    door_top = 600.0 * door

    def staves(h0, h1, sel, colours, jit=0.08):
        k = int(sel.sum())
        if not k:
            return
        a = th[sel]
        rad = np.stack([np.cos(a), np.sin(a), np.zeros(k)], -1)
        r0, r1 = wall_r(h0), wall_r(h1)
        p0 = rad * r0 + UP * (h0 + rng.uniform(-8, 8, (k, 1)))
        p1 = rad * r1 + UP * h1
        Ld = unit(p1 - p0)
        Wd = np.cross(rad, Ld)
        bow = (wall_r((h0 + h1) / 2) - (r0 + r1) / 2) / max(h1 - h0, 1)
        B.planks(mb("wood", piece), frame.p(p0), frame.d(Ld), frame.d(Wd), (h1 - h0) + rng.uniform(-10, 14, k),
                 width * rng.uniform(0.86, 1.0, k), 34, pick(rng, colours, k, jit), bow=bow, segs=3, rng=rng)

    staves(40, belt, ~gap, lower, 0.12)
    staves(belt, H + 20, ~gap, upper, 0.12)
    if door:
        staves(door_top + 20, H + 20, gap, upper, 0.1)
    # the dark core behind the gaps between boards
    prof = [(float(wall_r(h)) - 26, h) for h in np.linspace(0, H + 10, 9)]
    c0 = frame.p((0, 0, 0))
    B.lathe(mb("stone", piece), prof, (c0[0], c0[1], c0[2]), hexc("#1d1718"), segs=36)
    # a rope belt where the lower boards end
    a = np.linspace(-math.pi / 2 + half_door + 0.04, 1.5 * math.pi - half_door - 0.04, 64)
    rr = float(wall_r(belt)) + 30
    ring = np.stack([np.cos(a) * rr, np.sin(a) * rr, np.full(len(a), belt) + 6 * np.sin(a * 5)], -1)
    B.rope(mb("wood", piece), frame.p(ring), 26, hexc("#c2a05e"), rng=rng)
    if footing:
        a = np.linspace(0, 2 * math.pi, int(R / 22), endpoint=False) + rng.uniform(-0.05, 0.05, int(R / 22))
        a = a[np.abs(np.angle(np.exp(1j * (a + math.pi / 2)))) > half_door + 0.1]
        c = np.stack([np.cos(a) * (R + 45), np.sin(a) * (R + 45), rng.uniform(20, 45, len(a))], -1)
        r = np.stack([rng.uniform(90, 150, len(a)), rng.uniform(70, 100, len(a)), rng.uniform(55, 100, len(a))], -1) * (R / 640) ** 0.5
        B.blobs(mb("stone", piece), frame.p(c), r, pick(rng, STONE, len(a), 0.1), rng, lump=0.2)
    if door:
        s = door
        y = -(R + 18)
        xs = np.linspace(-150 * s, 150 * s, 5)
        hs = (470 + 150 * np.cos(xs / (190.0 * s) * math.pi / 2)) * s
        p0 = np.stack([xs, np.full(5, y), np.full(5, 22.0)], -1)
        cols = dark_door or ["#8a5a40", "#7a4c36", "#93624a"]
        B.planks(mb("wood", piece), frame.p(p0), frame.d(UP), frame.d((1, 0, 0)), hs, 71 * s, 22,
                 pick(rng, cols, 5, 0.06), rng=rng)
        for hb in (150.0 * s, 400.0 * s):
            B.planks(mb("wood", piece), frame.p((-178 * s, y - 16, hb)), frame.d((1, 0, 0)), frame.d(UP), 356 * s, 54 * s,
                     16, hexc("#5a3a2c"), rng=rng)
        arch = np.array([(-205, y - 8, 0), (-212, y - 8, 300), (-190, y - 8, 520), (-110, y - 8, 640), (0, y - 8, 682),
                         (110, y - 8, 640), (190, y - 8, 520), (212, y - 8, 300), (205, y - 8, 0)], float)
        arch[:, [0, 2]] *= s
        B.tube(mb("wood", piece), frame.p(B.smooth_path(arch, 5)), 38 * s, hexc("#6a4632"), sides=8, rng=rng)
        B.blobs(mb("metal", piece), frame.p((108 * s, y - 34, 290 * s)), (20, 20, 20), hexc("#b8943a"), rng, lump=0.05)
        # the step: two flat stones
        for (dx, dn, r) in ((-60 * s, -90, 120 * s), (70 * s, -120, 100 * s)):
            B.blobs(mb("stone", piece), frame.p((dx, y + dn, 6)), (r, r * 0.6, 16), pick(rng, STONE, 1, 0.06)[0], rng,
                    lump=0.12)
    for (ang, hc, hw, hh, glass, lit) in windows:
        rr = float(wall_r(hc)) + 14
        c = np.array([math.cos(ang) * rr, math.sin(ang) * rr, hc])
        rad = np.array([math.cos(ang), math.sin(ang), 0.0])
        tg = np.array([-math.sin(ang), math.cos(ang), 0.0])
        t = np.linspace(0, 2 * math.pi, 22)
        ring = c + np.cos(t)[:, None] * tg * hw + np.sin(t)[:, None] * UP * hh + rad * 12
        B.tube(mb("wood", piece), frame.p(ring), 22, hexc("#4a3226"), sides=7, cap=False, rng=rng)
        disc = c + np.cos(t[:-1])[:, None] * tg * (hw - 4) + np.sin(t[:-1])[:, None] * UP * (hh - 4)
        k = len(disc)
        v = np.vstack([disc, c + rad * 10])
        tris = [(i, (i + 1) % k, k) for i in range(k)]
        mb("glow" if lit else "glass", piece).add(frame.p(v), hexc(glass), tris=tris)
        if not lit:                                        # a cross of glazing bars
            for d in (tg * hw, UP * hh):
                B.tube(mb("wood", piece), frame.p([c - d + rad * 14, c + d + rad * 14]), 9, hexc("#4a3226"), sides=5,
                       rng=rng)
    return wall_r


# --------------------------------------------------------------------------- its hat
def hat(B, mb, rng, frame, s, crown, crown_r, *, piece=0, brim=965.0, brim_inner=500.0, droop=0.25, band=True,
        pipe=None, patch=None, patch_colours=("#b9963e", "#c9a64a", "#a8842f"), fringe_front=0.35):
    """A thatched witch's-hat roof: the Vivi house's hat, scaled by ``s`` (1 = Vivi's, on a 640 wall).

    ``frame`` sits at the hat's base, door at local -y. ``crown`` = the crown's centre line [(x, y, z), ...]
    and ``crown_r`` its radius at each point, in Vivi units (scaled by s): lean the points to make it
    crooked and drop the last ones to make the tip flop. ``brim`` is the brim's mean outer radius, ``droop``
    how steeply it falls outward. ``pipe`` = a stovepipe's centre line, or None. ``patch(angle, frac)`` marks
    strips sewn on in another colour. Returns ``underside(x, n)``: the world height of the brim's underside
    over a ground point (for posts that hold the brim up)."""
    pick, hexc, unit = B.pick, B.hexc, B.unit

    def surface(rho, th):
        f = np.clip((rho - 520.0) / 480.0, 0, 1.4)
        wave = 55 * np.sin(3 * th + 0.6) + 30 * np.sin(5 * th + 2.0)
        return 80.0 - droop * (rho - 520.0) + wave * f ** 1.5

    def edge(th):
        return brim + 50 * np.sin(2 * th + 1.0) + 28 * np.sin(7 * th)

    def P(v):                                               # Vivi units -> the hat's frame -> world
        return frame.p(np.asarray(v, float) * s)

    w = mb("wood", piece)
    th = np.linspace(0, 2 * math.pi, 72, endpoint=False)
    fr = np.linspace(0, 1, 7)
    RHO = brim_inner + (edge(th)[None, :] - brim_inner) * fr[:, None]
    TH = np.broadcast_to(th, RHO.shape)
    v = np.stack([RHO * np.cos(TH), RHO * np.sin(TH), surface(RHO, TH) - 14], -1)
    A = len(th)
    q = [(k * A + j, k * A + (j + 1) % A, (k + 1) * A + (j + 1) % A, (k + 1) * A + j) for k in range(len(fr) - 1)
         for j in range(A)]
    mb("stone", piece).add(P(v.reshape(-1, 3)), hexc("#4a2e28"), quads=q, smooth=True)
    for a in np.linspace(0, 2 * math.pi, 14, endpoint=False) + 0.2:     # rafter ends under the brim
        r0, r1 = 560.0, float(edge(a)) - 30
        pts = np.array([(math.cos(a) * r, math.sin(a) * r, float(surface(r, a)) - 40) for r in (r0, (r0 + r1) / 2, r1)])
        B.tube(w, P(pts), np.array([30, 27, 22]) * s, pick(rng, WOOD_DARK, 1)[0], sides=6, rng=rng)
    # brim strips, outermost tier first so the inner tiers lie on top
    tiers = np.arange(brim - 85.0, brim_inner + 20.0, -84.0)
    for ti, rho0 in enumerate(tiers):
        cnt = int(2 * math.pi * rho0 / 30)
        a = np.linspace(0, 2 * math.pi, cnt, endpoint=False) + rng.uniform(-0.04, 0.04, cnt)
        lift = 10 + 7 * ti + rng.uniform(0, 10, cnt)
        p0 = np.stack([rho0 * np.cos(a), rho0 * np.sin(a), surface(rho0, a) + lift], -1)
        p1 = np.stack([(rho0 + 60) * np.cos(a), (rho0 + 60) * np.sin(a), surface(rho0 + 60, a) + lift], -1)
        Ld = unit(p1 - p0)
        tg = np.stack([-np.sin(a), np.cos(a), np.zeros(cnt)], -1)
        yaw = rng.normal(0, 0.2, cnt)[:, None]
        Ld2 = unit(Ld * np.cos(yaw) + tg * np.sin(yaw))
        Wd = np.cross(np.cross(Ld2, tg), Ld2)
        Wd = np.where((Wd * tg).sum(-1, keepdims=True) < 0, -Wd, Wd)
        front = np.clip(-np.sin(a), 0, 1)                   # the door side: a shorter fringe
        if ti == 0:
            ln = rng.uniform(250, 430, cnt) * (1 - fringe_front * front)
            bend = rng.uniform(-0.2, -0.03, cnt) * (1 - 0.6 * front)
        else:
            ln, bend = rng.uniform(210, 340, cnt), rng.uniform(-0.07, 0.06, cnt)
        col = pick(rng, WOOD_ROOF, cnt, 0.12)
        old = rng.uniform(0, 1, cnt) < 0.18
        col = np.where(old[:, None], pick(rng, WOOD_ROOF_OLD, cnt, 0.08), col)
        B.planks(w, P(p0), frame.d(Ld2), frame.d(Wd), ln * s, rng.uniform(18, 46, cnt) * s, 9 * s ** 0.5, col,
                 taper=rng.uniform(0.3, 0.85, cnt), bend=bend, segs=2, rng=rng)
    # the crown
    axis = B.smooth_path(np.asarray(crown, float), 6)
    rad = np.maximum(B.smooth_path(np.asarray(crown_r, float)[:, None], 6)[:, 0], 8.0)
    K = len(axis)
    tan = unit(np.gradient(axis, axis=0))
    e1 = [unit(np.cross(tan[0], np.array([0.0, 1.0, 0.0])))]
    for k in range(1, K):
        e1.append(unit(e1[-1] - tan[k] * (e1[-1] @ tan[k])))
    e1 = np.array(e1)
    e2 = np.cross(tan, e1)
    B.tube(mb("stone", piece), P(axis), rad * 0.97 * s, hexc("#4a2e28"), sides=14)
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(axis, axis=0), axis=1))])
    total = arc[-1]
    tiers, t = [], 90.0
    while t < total - 20:
        tiers.append(t)
        t += 50.0
    for t in tiers[::-1]:                                   # top first: each strip hangs over the tier below
        k = int(np.searchsorted(arc, t))
        f = (t - arc[k - 1]) / max(arc[k] - arc[k - 1], 1e-6)
        ctr = axis[k - 1] * (1 - f) + axis[k] * f
        r = rad[k - 1] * (1 - f) + rad[k] * f
        t_, a1, a2 = tan[k], e1[k], e2[k]
        cnt = max(9, int(2 * math.pi * r / 27))
        a = np.linspace(0, 2 * math.pi, cnt, endpoint=False) + rng.uniform(0, 1)
        out = np.cos(a)[:, None] * a1 + np.sin(a)[:, None] * a2
        tg = -np.sin(a)[:, None] * a1 + np.cos(a)[:, None] * a2
        p0 = ctr + out * (r + 10 + rng.uniform(0, 14, cnt))[:, None]
        slope = (rad[max(k - 3, 0)] - r) / max(arc[k] - arc[max(k - 3, 0)], 1e-6)
        Ld = unit(-t_ + out * slope)
        yaw = rng.normal(0, 0.2, cnt)[:, None]
        Ld = unit(Ld * np.cos(yaw) + tg * np.sin(yaw))
        Wd = np.cross(out, Ld)
        frac = t / total
        ln = np.minimum(rng.uniform(260, 440, cnt), 2.4 * r + 140)
        wdt = np.minimum(rng.uniform(18, 44, cnt), 0.25 * r + 10)
        col = np.where((rng.uniform(0, 1, cnt) < 0.25 + 0.5 * frac)[:, None], pick(rng, WOOD_ROOF_OLD, cnt, 0.08),
                       pick(rng, WOOD_ROOF, cnt, 0.09))
        if patch is not None:
            pm = patch(np.arctan2(out[:, 1], out[:, 0]) % (2 * math.pi), frac)
            col = np.where(pm[:, None], pick(rng, patch_colours, cnt, 0.06), col)
        B.planks(w, P(p0), frame.d(Ld), frame.d(Wd), ln * s, wdt * s, 9 * s ** 0.5, col, taper=rng.uniform(0.3, 0.85, cnt),
                 bend=rng.uniform(0.0, 0.14, cnt), segs=2, rng=rng)
    if band:                                                # the hat band, knotted at the front
        a = np.linspace(0, 2 * math.pi, 49)
        for s_b, tr in ((300.0, 30.0), (352.0, 24.0)):
            k = int(np.searchsorted(arc, s_b))
            rr = rad[k] + 44
            ring = axis[k] + (np.cos(a)[:, None] * e1[k] + np.sin(a)[:, None] * e2[k]) * rr + tan[k] * (7 * np.sin(4 * a))[:, None]
            B.rope(w, P(ring), tr * 1.1 * s, hexc("#c9a85c"), rng=rng)
        k = int(np.searchsorted(arc, 326.0))
        knot = axis[k] + np.array([-0.25, -0.97, 0.0]) * (rad[k] + 62)
        B.blobs(w, P(knot), np.array([62, 46, 58]) * s, hexc("#b89850"), rng, lump=0.12)
        for sx in (-1, 1):
            pts = np.array([knot, knot + (sx * 50, -40, -120), knot + (sx * 95, -60, -260)], float)
            B.tube(w, P(pts), np.array([17, 14, 9]) * s, hexc("#c9a85c"), sides=6, rng=rng)
    if pipe is not None:
        pipe = np.asarray(pipe, float)
        B.tube(mb("metal", piece), P(B.smooth_path(pipe, 4)), 56 * s, hexc("#3c3b42"), sides=10, rng=rng)
        cap = P(pipe[-1])
        B.lathe(mb("metal", piece), [(100 * s, 0), (92 * s, 18 * s), (20 * s, 80 * s), (0, 88 * s)],
                (cap[0], cap[1], cap[2] + 30 * s), hexc("#4a4850"), segs=12)

    def underside(x, n):
        loc = (np.array([x, n, frame.o[2]]) - frame.o) @ frame.R          # world -> the hat's frame (R is a rotation)
        lx, ly = loc[0] / s, loc[1] / s
        rho, a = math.hypot(lx, ly), math.atan2(ly, lx)
        return float(P((lx, ly, float(surface(rho, a)) - 14))[2])
    return underside


# --------------------------------------------------------------------------- outside
def fence(B, mb, rng, pts, ground, *, piece=0, height=(250, 330), broken=()):
    """A stick fence: leaning posts with knobbed tops along ``pts`` [(x, n)], two lashed rails between each pair.
    ``ground(x, n)`` -> height. ``broken`` = {(i, level)}: that rail has dropped at one end."""
    pick, hexc = B.pick, B.hexc
    w = mb("wood", piece)
    pts = np.array(pts, float)
    tops = []
    for (x, n) in pts:
        g = float(ground(x, n))
        h = rng.uniform(*height)
        lean = rng.normal(0, 22, 2)
        p = [(x, n, g - 20), (x + lean[0] * 0.5, n + lean[1] * 0.5, g + h * 0.55), (x + lean[0], n + lean[1], g + h)]
        B.tube(w, B.smooth_path(p, 3), [23, 22, 21, 20, 19, 18, 17], pick(rng, WOOD_PLANK + WOOD_GREY, 1)[0], sides=7, rng=rng)
        B.blobs(w, [(x + lean[0], n + lean[1], g + h + 6)], (24, 24, 17), pick(rng, WOOD_PLANK, 1)[0], rng, lump=0.1)
        tops.append((x + lean[0] * 0.7, n + lean[1] * 0.7, g))
    top = height[0]
    for i in range(len(pts) - 1):
        a, b = np.array(tops[i]), np.array(tops[i + 1])
        for lvl in (0.42, 0.78):
            ha, hb = top * lvl + rng.uniform(-20, 20), top * lvl + rng.uniform(-20, 20)
            if (i, lvl) in broken:
                hb = 20.0
            pa, pb = a + UP * ha - (b - a) * 0.06, b + UP * hb + (b - a) * 0.06
            mid = (pa + pb) / 2 + UP * rng.uniform(-14, 14) + rng.normal(0, 6, 3)
            B.tube(w, B.smooth_path([pa, mid, pb], 3), [17, 19, 18, 17, 18, 16, 15], pick(rng, WOOD_PLANK + WOOD_GREY, 1)[0],
                   sides=6, rng=rng)
            for q in (a + UP * ha, b + UP * hb):
                B.blobs(w, [q], (30, 30, 20), hexc("#c9b58a"), rng, lump=0.15, rings=4, segs=6)


def tree(B, mb, rng, base, r, height, *, piece=0, clouds=3, leaf=LEAF_DARK, leaf2=LEAF, spread=1.0):
    """A forest tree as the Vivi study grows them: a flaring trunk, a few roots, boughs ending in leaf clouds."""
    pick = B.pick
    bark, L = mb("bark", piece), mb("leaf_dark", piece)
    base = np.asarray(base, float)
    lean = rng.normal(0, 70, 2)
    pts = B.smooth_path([base, base + (lean[0] * 0.3, lean[1] * 0.3, height * 0.25), base + (lean[0], lean[1], height * 0.6),
                         base + (lean[0] * 1.6, lean[1] * 1.6, height)], 4)
    K = len(pts)
    rr = r * (1.0 + 0.9 * np.exp(-np.linspace(0, 5, K) * 2.2)) * np.linspace(1.0, 0.7, K)
    B.tube(bark, pts, rr, pick(rng, BARK, K, 0.06), sides=11, rng=rng)
    for _ in range(rng.integers(2, 5)):
        a = rng.uniform(0, 2 * math.pi)
        d = np.array([math.cos(a), math.sin(a), 0])
        B.tube(bark, [base + d * r * 0.6 + UP * r, base + d * r * 1.5 + UP * r * 0.35, base + d * r * 2.6 - UP * 20],
               [r * 0.42, r * 0.3, r * 0.14], pick(rng, BARK, 1)[0], sides=7, rng=rng)
    for _ in range(clouds):
        a = rng.uniform(0, 2 * math.pi)
        d = np.array([math.cos(a), math.sin(a), 0])
        h = rng.uniform(0.45, 0.8) * height
        tip = base + d * rng.uniform(300, 700) * spread + UP * (h + rng.uniform(80, 300))
        B.tube(bark, [base + UP * h, (base + UP * h + tip) / 2 + UP * 100, tip], [r * 0.3, r * 0.2, r * 0.08],
               pick(rng, BARK, 1)[0], sides=6, rng=rng)
        sz = rng.uniform(380, 520) * spread
        B.leaf_cloud(L if rng.uniform() < 0.75 else mb("leaf", piece), rng, tip, (sz, sz * 0.9, sz * 0.62), int(sz * 0.55),
                     rng.uniform(85, 115), leaf + leaf2[:2], droop=0.45)
    top = pts[-1]
    sz = rng.uniform(420, 600) * spread
    B.leaf_cloud(L, rng, top, (sz, sz * 0.9, sz * 0.6), int(sz * 0.6), rng.uniform(90, 120), leaf, droop=0.4)


def canopy(B, rng, sun, pools, box, mat, *, step=430.0, edge=None):
    """Leaves high overhead that the camera never sees: they break the sun into pools of light on the ground
    and dapples everywhere else (the Vivi house's canopy, with its own pools). ``pools`` = [((x, n), (rx, rn))],
    ``box`` = (x0, n0, x1, n1). ``edge(x, n)`` > 1 means keep that part in shade (the picture's edges)."""
    c = B.MB()
    sun = np.asarray(sun, float)
    for gx in np.arange(box[0], box[2] + 1, step):
        for gn in np.arange(box[1], box[3] + 1, step):
            x, n = gx + rng.uniform(-170, 170), gn + rng.uniform(-170, 170)
            dens = B.fbm(x / 1500.0 + 4, n / 1500.0 + 1, 3, 13)
            inpool = min(((x - px) / rx) ** 2 + ((n - pn) / rn) ** 2 for (px, pn), (rx, rn) in pools)
            p_keep = 0.12 + 0.7 * np.clip((dens - 0.42) * 4, 0, 1)
            if inpool < 1.0:
                p_keep *= 0.04 + 0.2 * inpool
            if edge is not None and edge(x, n) > 1.0:
                p_keep = max(p_keep, 0.8)
            if rng.uniform() > p_keep:
                continue
            h = rng.uniform(2200, 3300)
            ctr = np.array([x, n, 0.0]) - sun * (h / -sun[2])
            sz = rng.uniform(260, 430)
            B.leaf_cloud(c, rng, ctr, (sz * 1.25, sz * 1.25, sz * 0.5), int(rng.uniform(26, 44)), rng.uniform(190, 280), LEAF,
                         droop=0.1)
    for _ in range(int((box[2] - box[0]) * (box[3] - box[1]) / 26000.0)):     # the Vivi house's density
        x, n = rng.uniform(box[0], box[2]), rng.uniform(box[1], box[3])
        if B.fbm(x / 600.0 + 9, n / 600.0 + 2, 2, 29) < 0.40:
            continue
        h = rng.uniform(1700, 2800)
        ctr = np.array([x, n, 0.0]) - sun * (h / -sun[2])
        sz = rng.uniform(90, 210)
        B.leaf_cloud(c, rng, ctr, (sz, sz, sz * 0.5), int(rng.uniform(5, 13)), rng.uniform(120, 230), LEAF, droop=0.1)
    c.build("canopy", mat, camera=False)


def grass(B, mb, rng, box, keep, ground, *, density=1.0, lushness=None, tall=1.0):
    """Grass over a box (x0, n0, x1, n1): clumps of blades where ``keep(x, n)``, as the Vivi house's lawn, plus
    coarse tufts, broad-leaf weeds and drifts of little flowers. ``tall(x, n)`` (optional) caps the height,
    0..1 (low in front of things a character walks behind on screen)."""
    pick = B.pick
    area = (box[2] - box[0]) * (box[3] - box[1])
    n = int(90000 * density * area / (5400.0 * 8100.0))
    x = rng.uniform(box[0], box[2], n)
    nn = rng.uniform(box[1], box[3], n)
    lush = B.fbm(x / 520.0, nn / 520.0, 3, 21)
    ok = keep(x, nn) & (lush > 0.3) & (rng.uniform(0, 1, n) < np.clip((lush - 0.28) * 4.5, 0.15, 1))
    x, nn, lush = x[ok], nn[ok], lush[ok]
    cap = tall(x, nn) if callable(tall) else np.full(len(x), float(tall))
    per = 7
    T = len(x)
    ang = rng.uniform(0, 2 * math.pi, (T, per))
    rad = rng.uniform(0, 34, (T, per))
    bx = (x[:, None] + np.cos(ang) * rad).ravel()
    bn = (nn[:, None] + np.sin(ang) * rad).ravel()
    lean = np.stack([np.cos(ang).ravel(), np.sin(ang).ravel(), np.zeros(T * per)], -1) * rng.uniform(0.25, 1.0, (T * per, 1))
    hscale = np.repeat((0.55 + 1.3 * np.clip(lush - 0.34, 0, 0.5) + rng.uniform(0, 0.35, T)) * cap, per)
    hgt = rng.uniform(52, 98, T * per) * hscale
    tone = np.repeat(pick(rng, GRASS, T, 0.14), per, axis=0) * rng.uniform(0.85, 1.12, (T * per, 1))
    patch = B.fbm(bx / 900.0 + 60, bn / 900.0 + 7, 2, 41)[:, None]
    tone = tone * np.where(patch > 0.5, np.array([1.1, 1.04, 0.8]), np.array([0.86, 0.97, 1.08]))
    g = np.stack([bx, bn, ground(bx, bn) - 4], -1)
    B.blades(mb("grass"), g, lean, hgt, rng.uniform(7, 14, T * per), tone, rng)
    # coarse tufts
    k = int(1000 * density * area / (5400.0 * 8100.0))
    x, nn = rng.uniform(box[0], box[2], k), rng.uniform(box[1], box[3], k)
    ok = keep(x, nn)
    x, nn = x[ok], nn[ok]
    cap = tall(x, nn) if callable(tall) else np.full(len(x), float(tall))
    per = 10
    T = len(x)
    ang = rng.uniform(0, 2 * math.pi, (T, per))
    bx = (x[:, None] + np.cos(ang) * rng.uniform(0, 26, (T, per))).ravel()
    bn = (nn[:, None] + np.sin(ang) * rng.uniform(0, 26, (T, per))).ravel()
    lean = np.stack([np.cos(ang).ravel(), np.sin(ang).ravel(), np.zeros(T * per)], -1) * rng.uniform(0.5, 1.5, (T * per, 1))
    g = np.stack([bx, bn, ground(bx, bn) - 4], -1)
    B.blades(mb("grass"), g, lean, rng.uniform(90, 165, T * per) * np.repeat(cap, per), rng.uniform(13, 23, T * per),
             np.repeat(pick(rng, GRASS + LEAF, T, 0.14), per, axis=0), rng)
    # broad-leaf weeds
    k = int(520 * density * area / (5400.0 * 8100.0))
    x, nn = rng.uniform(box[0], box[2], k), rng.uniform(box[1], box[3], k)
    ok = keep(x, nn)
    for i in np.nonzero(ok)[0]:
        m = int(rng.integers(5, 9))
        a = np.linspace(0, 2 * math.pi, m, endpoint=False) + rng.uniform(0, 6)
        ax = np.stack([np.cos(a), np.sin(a), rng.uniform(0.5, 1.3, m)], -1)
        base = np.stack([np.full(m, x[i]), np.full(m, nn[i]), np.full(m, float(ground(x[i], nn[i])) + 6)], -1)
        ln = rng.uniform(70, 150) * float(tall(x[i:i + 1], nn[i:i + 1])[0] if callable(tall) else tall)
        B.leaves(mb("leaf"), base, ax, np.broadcast_to(UP, (m, 3)) + ax * 0.3, ln, ln * 0.5, pick(rng, LEAF + GRASS[:4], m, 0.12))
    # little flowers, in drifts
    k = int(700 * density * area / (5400.0 * 8100.0))
    x, nn = rng.uniform(box[0], box[2], k), rng.uniform(box[1], box[3], k)
    ok = keep(x, nn) & (B.fbm(x / 380.0 + 40, nn / 380.0, 2, 33) > 0.56)
    x, nn = x[ok], nn[ok]
    for cols in (["#f2e9d8", "#f4f0e6"], ["#f0c84a", "#e8b83a"], ["#e86aa0", "#d84a8a"]):
        sel = rng.uniform(0, 1, len(x)) < 0.34
        hs = rng.uniform(50, 90, int(sel.sum())) * (tall(x[sel], nn[sel]) if callable(tall) else tall)
        B.blossom(mb("leaf"), rng, np.stack([x[sel], nn[sel], ground(x[sel], nn[sel]) + hs], -1), 9.0, cols, per=2)


def mushrooms(B, mb, rng, x, n, k, ground, *, piece=0, spread=90):
    for _ in range(k + 2):
        px, pn = x + rng.normal(0, spread), n + rng.normal(0, spread * 0.7)
        g = float(ground(px, pn))
        r = rng.uniform(24, 46)
        h = rng.uniform(50, 100)
        B.lathe(mb("stone", piece), [(r * 0.3, 0), (r * 0.22, h * 0.6), (r * 0.2, h)], (px, pn, g), B.hexc("#e2d4bc"), segs=8)
        B.lathe(mb("cap", piece), [(r * 0.9, h - 6), (r, h + r * 0.08), (r * 0.8, h + r * 0.34), (r * 0.42, h + r * 0.6),
                                   (0.5, h + r * 0.7)], (px, pn, g), B.pick(rng, CAP, 1, 0.08)[0], segs=10)


def lily_pads(B, mb, rng, centres, level):
    """Round floating leaves with a notch cut in, some with a flower."""
    for (x, n) in centres:
        r = rng.uniform(55, 95)
        a0 = rng.uniform(0, 2 * math.pi)
        a = a0 + np.linspace(0.35, 2 * math.pi - 0.35, 16)
        rim = np.stack([x + r * np.cos(a), n + r * 0.92 * np.sin(a), np.full(len(a), level + 3.0)], -1)
        v = np.vstack([rim, [(x, n, level + 4.0)]])
        k = len(rim)
        col = B.pick(rng, ["#33522e", "#3c5a32", "#46623a", "#2c4a2c"], 1, 0.08)[0]
        mb("leaf").add(v, np.vstack([np.broadcast_to(col * 0.85, (k, 3)), col[None]]), tris=[(i, i + 1, k) for i in range(k - 1)])
        if rng.uniform() < 0.3:
            B.blossom(mb("leaf"), rng, [(x + rng.uniform(-20, 20), n + rng.uniform(-20, 20), level + 14)], 11.0,
                      ["#f4dce8", "#f08ab4", "#f2e9d8"], per=4)


# --------------------------------------------------------------------------- materials the Vivi study lacks
def mat_water(B, name="water"):
    """Still pond water: dark, murky green-brown in its depths, a glossy surface with slow ripples."""
    m, nt, out = B._mat(name)
    L = nt.links.new
    geo = B._n(nt, "ShaderNodeNewGeometry")
    nz = B._n(nt, "ShaderNodeTexNoise")
    B._inp(nz, "Scale", 0.35); B._inp(nz, "Detail", 3.0)
    L(geo.outputs["Position"], nz.inputs["Vector"])
    # dark: sun that reaches still water goes into it, so the canopy's dapples must not paint pale spots on it
    murk = B._mixcol(nt, nz.outputs[0], B.hexc("#0c1a15"), B.hexc("#1a2618"))
    b = B._principled(nt, 0.04, 0.6)
    B._inp(b, "IOR", 1.33)
    L(murk, b.inputs["Base Color"])
    rip = B._n(nt, "ShaderNodeTexNoise")
    B._inp(rip, "Scale", 6.0); B._inp(rip, "Detail", 4.0)
    mp = B._n(nt, "ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 2.6, 1.0)
    L(geo.outputs["Position"], mp.inputs["Vector"])
    L(mp.outputs["Vector"], rip.inputs["Vector"])
    bp = B._n(nt, "ShaderNodeBump")
    B._inp(bp, "Strength", 0.32); B._inp(bp, "Distance", 0.03)
    L(rip.outputs[0], bp.inputs["Height"])
    L(bp.outputs["Normal"], b.inputs["Normal"])
    L(b.outputs["BSDF"], out.inputs["Surface"])
    return m


def mat_glass(B, name="glass"):
    """Dark window glass with a little sheen."""
    m, nt, out = B._mat(name)
    col = B._n(nt, "ShaderNodeAttribute", attribute_name="Col")
    b = B._principled(nt, 0.18, 0.6)
    nt.links.new(col.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(b.outputs["BSDF"], out.inputs["Surface"])
    return m


def mat_cloth(B, name="cloth"):
    """Washing and rags: the vertex colour, soft, with the light coming through a little."""
    m, nt, out = B._mat(name)
    L = nt.links.new
    col = B._n(nt, "ShaderNodeAttribute", attribute_name="Col")
    d = B._n(nt, "ShaderNodeBsdfDiffuse")
    t = B._n(nt, "ShaderNodeBsdfTranslucent")
    L(col.outputs["Color"], d.inputs["Color"])
    L(col.outputs["Color"], t.inputs["Color"])
    mx = B._n(nt, "ShaderNodeMixShader")
    mx.inputs[0].default_value = 0.25
    L(d.outputs["BSDF"], mx.inputs[1]); L(t.outputs["BSDF"], mx.inputs[2])
    L(mx.outputs["Shader"], out.inputs["Surface"])
    return m


# =========================================================================== caves
CAVE_ROCK = ["#4a4250", "#55485a", "#3e3846", "#5c5060", "#463e4c"]       # violet-grey (the blockout's palette)
CAVE_FLOOR = ["#6a5a5c", "#5e5054", "#74625e"]
CALCITE = ["#b8aeb4", "#a89ea6", "#c6bcc0", "#9a9098"]                    # the pale skin of dripstone
CRYSTAL = ["#4a9ad8", "#5aaee8", "#3a86c8", "#78c0f0", "#4ab0c8"]
GLOWWORM = "#a8f0dc"
ROOT = ["#4a3830", "#3c2e28", "#54403a", "#342828"]


def _rot_to(d):
    """A rotation taking +z onto the unit vector d."""
    d = np.asarray(d, float) / np.linalg.norm(d)
    z = np.array([0.0, 0.0, 1.0])
    v = np.cross(z, d)
    c = float(z @ d)
    if np.linalg.norm(v) < 1e-9:
        return np.eye(3) if c > 0 else np.diag([1.0, -1.0, -1.0])
    vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + vx + vx @ vx * (1.0 / (1.0 + c))


def crystals(B, mb, rng, base, n, size, *, colours=CRYSTAL, spread=0.6, piece=0):
    """A cluster of n hexagonal crystals growing out of a point: each a six-sided prism with a pointed end,
    leaning out from the cluster's axis. ``size`` = the biggest one's length."""
    base = np.asarray(base, float)
    for k in range(n):
        L = size * rng.uniform(0.35, 1.0) * (1.0 if k == 0 else 0.85)
        r = L * rng.uniform(0.11, 0.17)
        d = UP + rng.normal(0, spread, 3) * np.array([1, 1, 0.3])
        Rm = _rot_to(d)
        ang = np.arange(6) * math.pi / 3 + rng.uniform(0, 1)
        ring = np.stack([np.cos(ang) * r, np.sin(ang) * r, np.zeros(6)], -1)
        v = np.vstack([ring + [0, 0, -L * 0.1], ring * 1.04 + [0, 0, L * 0.72], [[0, 0, L]]])
        v = v @ Rm.T + base + rng.normal(0, size * 0.06, 3) * np.array([1, 1, 0.2])
        quads = [(i, (i + 1) % 6, 6 + (i + 1) % 6, 6 + i) for i in range(6)]
        tris = [(6 + i, 6 + (i + 1) % 6, 12) for i in range(6)]
        col = B.pick(rng, colours, 1, 0.06)[0]
        cc = np.vstack([np.broadcast_to(col * 0.45, (6, 3)), np.broadcast_to(col * 0.9, (6, 3)), [col * 1.2]])
        mb("crystal", piece).add(v, cc, quads=quads, tris=tris)


def dripstone(B, mb, rng, pos, h, r, *, down=False, piece=0, colours=CAVE_ROCK, flutes=0.18, knobs=0):
    """A stalagmite (or, with ``down``, a stalactite hanging from pos): fluted, rock at the root and pale
    calcite toward the tip, the tip closed."""
    ts = np.array([0.0, 0.08, 0.2, 0.34, 0.5, 0.66, 0.8, 0.92, 1.0])
    rs = np.array([1.0, 0.9, 0.74, 0.6, 0.47, 0.34, 0.22, 0.11, 0.02]) * (1 + rng.uniform(-0.14, 0.14, len(ts)))
    rs[-1] = 0.02
    prof = [(r * a, -30.0 if t == 0 else h * t) for a, t in zip(rs, ts)]
    if down:
        prof = [(a, -b) for a, b in prof]
    rock = B.pick(rng, list(colours), 1, 0.06)[0]
    pale = B.pick(rng, CALCITE, 1, 0.05)[0]
    cols = np.array([rock * (1 - t) + pale * t for t in np.linspace(0, 0.5, len(prof)) ** 1.5])
    B.lathe(mb("rock", piece), prof, tuple(pos), cols, segs=16, wobble=flutes, seed=int(rng.integers(1_000_000)),
            close_top=not down)
    # flowstone knobs: lumps on the dripstone's skin, which break its outline (a clean cone reads as a tusk)
    for _ in range(knobs):
        t = rng.uniform(0.05, 0.7)
        rr = float(np.interp(t, [p_[1] / (h if not down else -h) for p_ in prof[1:]], [p_[0] for p_ in prof[1:]]))
        a = rng.uniform(0, 2 * math.pi)
        c = np.asarray(pos, float) + np.array([math.cos(a) * rr * 0.85, math.sin(a) * rr * 0.85, (-1 if down else 1) * h * t])
        k = rr * rng.uniform(0.18, 0.34)
        tone = rock * (1 - (t ** 1.5) * 0.5) + pale * (t ** 1.5) * 0.5
        B.blobs(mb("rock", piece), [c], (k, k, k * rng.uniform(1.6, 2.6)), tone * 1.06, rng, lump=0.25, rings=4, segs=7)


def glowworms(B, mb, rng, anchors, outward, *, piece=0):
    """Glowworms as the eye finds them: a bead of light at the end of a fine silk thread hanging from rock.
    ``anchors`` (M,3) on or near the rock, ``outward`` (M,3) the way out of it (the thread hangs clear)."""
    a = np.asarray(anchors, float) + np.asarray(outward, float) * 18.0
    M = len(a)
    ln = rng.uniform(30, 130, M)
    for i in range(M):
        top, bot = a[i], a[i] - UP * ln[i]
        B.tube(mb("silk", piece), [top, (top + bot) / 2 + rng.normal(0, 3, 3), bot], 0.8, B.hexc("#4a5a58"), sides=3,
               cap=False, rng=rng)
    r = rng.uniform(8, 13, M)
    B.blobs(mb("glowworm", piece), a - UP * ln[:, None], np.stack([r, r, r * 1.2], -1),
            B.pick(rng, [GLOWWORM, "#b8f8e8", "#90e4d0"], M, 0.1), rng, lump=0.1, rings=3, segs=5)


def mat_cave(B, name="cave", floor_mask=True):
    """Cave rock and cave floor from one material. The vertex colour is the base; uv.x is a floor mask (1 on
    the walk). Rock: strata in warped bands up the wall, a network of cracks, grain and strong relief.
    Floor: packed grit with small stones standing proud. Damp makes both a little glossy low down.
    ``floor_mask=False`` is the rock-only version, for everything but the ground: the primitives' own uvs are
    not a floor mask (read as one, they pocked every stalagmite with the floor's pebbles)."""
    m, nt, out = B._mat(name)
    L = nt.links.new
    col = B._n(nt, "ShaderNodeAttribute", attribute_name="Col")
    uv = B._n(nt, "ShaderNodeUVMap")
    sep = B._n(nt, "ShaderNodeSeparateXYZ")
    L(uv.outputs["UV"], sep.inputs["Vector"])
    geo = B._n(nt, "ShaderNodeNewGeometry")

    def rng_(src, a, b, c, d):
        r = B._n(nt, "ShaderNodeMapRange")
        B._inp(r, "From Min", a); B._inp(r, "From Max", b); B._inp(r, "To Min", c); B._inp(r, "To Max", d)
        L(src, r.inputs["Value"])
        return r.outputs["Result"]

    def mul(a, b):
        n = B._n(nt, "ShaderNodeMath", operation="MULTIPLY")
        L(a, n.inputs[0]); L(b, n.inputs[1])
        return n.outputs["Value"]

    def mix(fac, a, b):
        n = nt.nodes.new("ShaderNodeMix")
        n.data_type = "FLOAT"
        ins = [s for s in n.inputs if s.enabled]
        L(fac, ins[0]); L(a, ins[1]); L(b, ins[2])
        return [s for s in n.outputs if s.enabled][0]
    warp = B._n(nt, "ShaderNodeTexNoise")
    B._inp(warp, "Scale", 0.5); B._inp(warp, "Detail", 3.0)
    L(geo.outputs["Position"], warp.inputs["Vector"])
    wv = B._n(nt, "ShaderNodeVectorMath", operation="SCALE")
    L(warp.outputs[1], wv.inputs[0]); wv.inputs["Scale"].default_value = 0.9
    wp = B._n(nt, "ShaderNodeVectorMath", operation="ADD")
    L(geo.outputs["Position"], wp.inputs[0]); L(wv.outputs["Vector"], wp.inputs[1])
    wave = B._n(nt, "ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "Z"
    B._inp(wave, "Scale", 0.2); B._inp(wave, "Distortion", 11.0); B._inp(wave, "Detail", 4.0)
    L(wp.outputs["Vector"], wave.inputs["Vector"])
    strata = rng_(wave.outputs["Fac"], 0.15, 0.85, 0.86, 1.1)
    crack = B._n(nt, "ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
    B._inp(crack, "Scale", 0.6); B._inp(crack, "Randomness", 1.0)
    L(wp.outputs["Vector"], crack.inputs["Vector"])
    cracks = rng_(crack.outputs["Distance"], 0.0, 0.02, 0.8, 1.0)
    grain = B._n(nt, "ShaderNodeTexNoise")
    B._inp(grain, "Scale", 8.0); B._inp(grain, "Detail", 6.0); B._inp(grain, "Roughness", 0.65)
    L(geo.outputs["Position"], grain.inputs["Vector"])
    gr = rng_(grain.outputs[0], 0.3, 0.7, 0.8, 1.15)
    big = B._n(nt, "ShaderNodeTexNoise")
    B._inp(big, "Scale", 0.22); B._inp(big, "Detail", 3.0)
    L(geo.outputs["Position"], big.inputs["Vector"])
    rock = mul(mul(mul(strata, cracks), gr), rng_(big.outputs[0], 0.3, 0.7, 0.72, 1.2))
    peb = B._n(nt, "ShaderNodeTexVoronoi", feature="F1")
    B._inp(peb, "Scale", 7.0); B._inp(peb, "Randomness", 0.9)
    L(geo.outputs["Position"], peb.inputs["Vector"])
    pebs = rng_(peb.outputs["Distance"], 0.0, 0.45, 1.05, 0.93)
    floor = mul(pebs, gr)
    fm = sep.outputs["X"]
    if not floor_mask:
        zero = B._n(nt, "ShaderNodeValue")
        zero.outputs[0].default_value = 0.0
        fm = zero.outputs[0]
    shade = mix(fm, rock, floor)
    base = B._n(nt, "ShaderNodeVectorMath", operation="SCALE")
    L(col.outputs["Color"], base.inputs[0]); L(shade, base.inputs["Scale"])
    b = B._principled(nt, 0.86, 0.3)
    L(base.outputs["Vector"], b.inputs["Base Color"])
    zsep = B._n(nt, "ShaderNodeSeparateXYZ")
    L(geo.outputs["Position"], zsep.inputs["Vector"])
    damp = rng_(zsep.outputs["Z"], 0.0, 3.0, 0.42, 0.88)                # wet and glossier near the floor
    L(damp, b.inputs["Roughness"])
    h = mix(fm, mul(mul(wave.outputs["Fac"], cracks), gr), pebs)
    bp = B._n(nt, "ShaderNodeBump")
    B._inp(bp, "Strength", 1.0); B._inp(bp, "Distance", 0.16)
    L(h, bp.inputs["Height"])
    L(bp.outputs["Normal"], b.inputs["Normal"])
    L(b.outputs["BSDF"], out.inputs["Surface"])
    return m


def mat_crystal(B, name="crystal", glow=1.6):
    """Cave crystal: glossy facets in the vertex colour, lit from within (emission in the same colour)."""
    m, nt, out = B._mat(name)
    L = nt.links.new
    col = B._n(nt, "ShaderNodeAttribute", attribute_name="Col")
    half = B._n(nt, "ShaderNodeVectorMath", operation="SCALE")
    L(col.outputs["Color"], half.inputs[0]); half.inputs["Scale"].default_value = 0.4
    b = B._principled(nt, 0.12, 0.7)
    L(half.outputs["Vector"], b.inputs["Base Color"])
    for nm in ("Emission Color", "Emission"):
        if nm in b.inputs:
            L(col.outputs["Color"], b.inputs[nm])
            break
    B._inp(b, "Emission Strength", glow)
    L(b.outputs["BSDF"], out.inputs["Surface"])
    return m


# =========================================================================== the old forest
FOREST_FLOOR = ["#3a4229", "#424a2c", "#353d27", "#4a4f30"]           # leaf litter and moss in shade
MOSS = ["#55693a", "#4d6236", "#5f7440", "#6a7a40"]
THORN = ["#4a2f2a", "#3e2824", "#563530"]
BARK_OLD = ["#4c4636", "#433f31", "#55503e", "#3d3a2e"]
FERN = ["#3f6a34", "#4a7a3a", "#356030", "#56823e", "#2f5a32"]


def fern(B, mb, rng, base, size, *, fronds=7, colours=FERN, piece=0):
    """A fern: fronds arching out of a crown, each a curved stem lined with pairs of leaflets that shrink
    toward its tip."""
    base = np.asarray(base, float)
    P, Ax, Nm, Ln, Wd, Cl = [], [], [], [], [], []
    for f in range(fronds):
        a = 2 * math.pi * f / fronds + rng.uniform(-0.35, 0.35)
        d = np.array([math.cos(a), math.sin(a), 0.0])
        side = np.cross(UP, d)
        L = size * rng.uniform(0.7, 1.1)
        lift = rng.uniform(0.55, 1.05)
        t = np.linspace(0, 1, 9)
        pts = base + d * (L * t)[:, None] + UP * (L * lift * (t - 1.15 * t ** 2))[:, None]
        B.tube(mb("leaf", piece), pts, np.linspace(5, 1.5, len(t)), B.hexc("#3a5a2a"), sides=3, cap=False, rng=rng)
        col = B.pick(rng, colours, 1, 0.08)[0]
        for tt in np.linspace(0.12, 0.94, 9):
            p = base + d * L * tt + UP * L * lift * (tt - 1.15 * tt ** 2)
            ln = L * 0.26 * (1.05 - tt) + 6
            for sgn in (-1, 1):
                P.append(p)
                Ax.append(B.unit(side * sgn + d * 0.45 - UP * 0.15))
                Nm.append(UP + d * 0.2)
                Ln.append(ln)
                Wd.append(ln * 0.42)
                Cl.append(col * (0.8 + 0.35 * tt))
    B.leaves(mb("leaf", piece), np.array(P), np.array(Ax), np.array(Nm), np.array(Ln), np.array(Wd), np.array(Cl), fold=0.15)


def bramble(B, mb, rng, base, size, *, canes=8, piece=0):
    """A bramble brake: thorny canes arching up and over back to the ground, a few leaves, dark berries."""
    base = np.asarray(base, float)
    for _ in range(canes):
        a = rng.uniform(0, 2 * math.pi)
        d = np.array([math.cos(a), math.sin(a), 0.0])
        L = size * rng.uniform(0.8, 1.5)
        h = size * rng.uniform(0.45, 0.9)
        t = np.linspace(0, 1, 9)
        pts = (base + rng.normal(0, size * 0.15, 3) * np.array([1, 1, 0]) + d * (L * t)[:, None]
               + UP * (4 * h * t * (1 - t) - 20)[:, None])
        col = B.pick(rng, THORN, 1, 0.08)[0]
        B.tube(mb("bark", piece), pts, np.linspace(11, 4, len(t)), col, sides=5, cap=False, rng=rng)
        for k in range(1, len(t) - 1):                     # thorns, a pair at each joint
            tg = B.unit(pts[k + 1] - pts[k - 1])
            for sgn in (-1, 1):
                out = B.unit(np.cross(tg, UP) * sgn + UP * 0.4 + tg * 0.3)
                B.tube(mb("bark", piece), [pts[k], pts[k] + out * 28], [4, 0.5], col * 0.8, sides=3, cap=False, rng=rng)
        m = 12                                             # leaves in threes along the cane, a mass, not a wire
        pos = pts[np.repeat(np.arange(1, 7), 2)] + rng.normal(0, 22, (m, 3))
        ax = B.unit(rng.normal(0, 1, (m, 3)) + UP * 0.1)
        B.leaves(mb("leaf", piece), pos, ax, np.broadcast_to(UP, (m, 3)) + rng.normal(0, 0.4, (m, 3)), rng.uniform(48, 80, m),
                 rng.uniform(30, 48, m), B.pick(rng, ["#2f4a2a", "#3a5230", "#28402a", "#344c2c"], m, 0.08))
        if rng.uniform() < 0.5:
            k = int(rng.integers(3, 7))
            B.blobs(mb("cap", piece), pts[k] + rng.normal(0, 14, (3, 3)), (9, 9, 9),
                    B.pick(rng, ["#2a1a2a", "#3a1a22", "#4a2030"], 3, 0.1), rng, lump=0.1, rings=3, segs=5)


def mat_soil(B, name="soil"):
    """The forest floor. The vertex colour is the base; uv.x is the trail mask (1 on the walk): there, packed
    earth with grit; off it, leaf litter in flecks over patches of moss and bare soil."""
    m, nt, out = B._mat(name)
    L = nt.links.new
    col = B._n(nt, "ShaderNodeAttribute", attribute_name="Col")
    uv = B._n(nt, "ShaderNodeUVMap")
    sep = B._n(nt, "ShaderNodeSeparateXYZ")
    L(uv.outputs["UV"], sep.inputs["Vector"])
    geo = B._n(nt, "ShaderNodeNewGeometry")

    def rng_(src, a, b, c, d):
        r = B._n(nt, "ShaderNodeMapRange")
        B._inp(r, "From Min", a); B._inp(r, "From Max", b); B._inp(r, "To Min", c); B._inp(r, "To Max", d)
        L(src, r.inputs["Value"])
        return r.outputs["Result"]

    def mul(a, b):
        n = B._n(nt, "ShaderNodeMath", operation="MULTIPLY")
        L(a, n.inputs[0]); L(b, n.inputs[1])
        return n.outputs["Value"]

    def tex(kind, scale, **kw):
        n = B._n(nt, kind, **kw)
        B._inp(n, "Scale", scale)
        L(geo.outputs["Position"], n.inputs["Vector"])
        return n
    fine = tex("ShaderNodeTexNoise", 7.0)
    B._inp(fine, "Detail", 6.0); B._inp(fine, "Roughness", 0.65)
    patch = tex("ShaderNodeTexNoise", 0.7)
    B._inp(patch, "Detail", 3.0)
    fleck = tex("ShaderNodeTexVoronoi", 11.0, feature="F1")
    grit = tex("ShaderNodeTexVoronoi", 16.0, feature="F1")
    off = mul(mul(rng_(fine.outputs[0], 0.3, 0.7, 0.78, 1.18), rng_(patch.outputs[0], 0.35, 0.65, 0.8, 1.18)),
              rng_(fleck.outputs["Distance"], 0.0, 0.35, 1.22, 0.86))
    on = mul(rng_(fine.outputs[0], 0.3, 0.7, 0.88, 1.1), rng_(grit.outputs["Distance"], 0.0, 0.3, 1.1, 0.94))
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type = "FLOAT"
    ins = [s for s in mx.inputs if s.enabled]
    L(sep.outputs["X"], ins[0]); L(off, ins[1]); L(on, ins[2])
    shade = [s for s in mx.outputs if s.enabled][0]
    base = B._n(nt, "ShaderNodeVectorMath", operation="SCALE")
    L(col.outputs["Color"], base.inputs[0]); L(shade, base.inputs["Scale"])
    b = B._principled(nt, 0.93, 0.15)
    L(base.outputs["Vector"], b.inputs["Base Color"])
    bp = B._n(nt, "ShaderNodeBump")
    B._inp(bp, "Strength", 0.7); B._inp(bp, "Distance", 0.05)
    L(shade, bp.inputs["Height"])
    L(bp.outputs["Normal"], b.inputs["Normal"])
    L(b.outputs["BSDF"], out.inputs["Surface"])
    return m


def mat_haze(B, name="haze", density=0.004, colour=(0.85, 0.9, 0.75), anisotropy=0.2):
    """A thin volume of forest air: where the sun comes through the canopy's gaps it lights up as shafts."""
    m = bpy_new_material(name)
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    v = nt.nodes.new("ShaderNodeVolumePrincipled")
    v.inputs["Density"].default_value = density
    v.inputs["Color"].default_value = (*colour, 1.0)
    if "Anisotropy" in v.inputs:
        v.inputs["Anisotropy"].default_value = anisotropy
    nt.links.new(v.outputs["Volume"], out.inputs["Volume"])
    return m


def bpy_new_material(name):
    import bpy
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m

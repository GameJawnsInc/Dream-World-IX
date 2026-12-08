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


def tree(B, mb, rng, base, r, height, *, piece=0, clouds=3, leaf=LEAF_DARK, leaf2=LEAF, spread=1.0, lichen=0, ivy=False,
         leaf_scale=1.0):
    """A forest tree as the Vivi study grows them: a flaring trunk, a few roots, boughs ending in leaf clouds.
    ``lichen`` = patches of lichen and moss sunk into the trunk's bark (in the 'moss' batch), ``ivy`` = a vine climbing
    it: a trunk near the camera in shade is otherwise one flat slab at game size. Both are drawn last, so the
    defaults (none) leave every tree as it was. ``leaf_scale`` sizes the leaves (a small tree seen from afar wants
    smaller ones; 1 = as before)."""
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
                     rng.uniform(85, 115) * leaf_scale, leaf + leaf2[:2], droop=0.45)
    top = pts[-1]
    sz = rng.uniform(420, 600) * spread
    B.leaf_cloud(L, rng, top, (sz, sz * 0.9, sz * 0.6), int(sz * 0.6), rng.uniform(90, 120) * leaf_scale, leaf, droop=0.4)
    tz = pts[:, 2]
    for _ in range(lichen):
        hh = rng.uniform(base[2] + 80, base[2] + 0.55 * height)
        c = np.array([np.interp(hh, tz, pts[:, i]) for i in range(2)])
        rad = float(np.interp(hh, tz, rr))
        a = rng.uniform(0, 2 * math.pi)
        sz = rad * rng.uniform(0.1, 0.22)
        B.blobs(mb("moss", piece), [(c[0] + math.cos(a) * rad * 0.93, c[1] + math.sin(a) * rad * 0.93, hh)],
                (sz, sz, sz * rng.uniform(1.5, 3.0)), pick_one(B, rng, ["#4a5240", "#454e3d", "#505844"] + MOSS, 0.08), rng, lump=0.35)
    if ivy:
        a0 = rng.uniform(0, 2 * math.pi)
        st = np.linspace(base[2] + 30, base[2] + 0.5 * height, 24)
        sa = a0 + st / 700.0 + np.cumsum(rng.normal(0, 0.05, len(st)))
        cx, cn = np.interp(st, tz, pts[:, 0]), np.interp(st, tz, pts[:, 1])
        ra = np.interp(st, tz, rr) * 1.01 + 6
        stem = np.stack([cx + np.cos(sa) * ra, cn + np.sin(sa) * ra, st], -1)
        B.tube(bark, stem, np.linspace(9, 3, len(st)), B.hexc("#3a3428"), sides=4, cap=False, rng=rng)
        k = int(rng.integers(110, 170))
        hh = rng.uniform(st[0], st[-1], k)
        aa = np.interp(hh, st, sa) + rng.normal(0, 0.14, k)
        ra_k = np.interp(hh, st, ra)
        pos = np.stack([np.interp(hh, st, cx) + np.cos(aa) * ra_k, np.interp(hh, st, cn) + np.sin(aa) * ra_k, hh], -1)
        out = np.stack([np.cos(aa), np.sin(aa), np.zeros(k)], -1)
        B.leaves(mb("leaf", piece), pos, unit_rows(out * 0.5 - UP * 0.6 + rng.normal(0, 0.35, (k, 3))), out,
                 rng.uniform(32, 52, k), rng.uniform(26, 40, k), B.pick(rng, LEAF_DARK + ["#3a6a3a"], k, 0.1))


def canopy(B, rng, sun, pools, box, mat, *, step=430.0, edge=None, sprinkle=None):
    """Leaves high overhead that the camera never sees: they break the sun into pools of light on the ground
    and dapples everywhere else (the Vivi house's canopy, with its own pools). ``pools`` = [((x, n), (rx, rn))],
    ``box`` = (x0, n0, x1, n1). ``edge(x, n)`` > 1 means keep that part in shade (the picture's edges).
    ``sprinkle(x, n)`` -> 0..1 (the square's; default none: every room as before) thins the small leaf clumps that
    speckle the ground everywhere: the share of them kept over that spot, so a pool can be a pool and not confetti
    (it draws from its own random stream)."""
    c = B.MB()
    sun = np.asarray(sun, float)
    rng2 = np.random.default_rng(4242)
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
        if sprinkle is not None and rng2.uniform() > sprinkle(x, n):
            continue
        B.leaf_cloud(c, rng, ctr, (sz, sz, sz * 0.5), int(rng.uniform(5, 13)), rng.uniform(120, 230), LEAF, droop=0.1)
    c.build("canopy", mat, camera=False)


def grass(B, mb, rng, box, keep, ground, *, density=1.0, lushness=None, tall=1.0, weeds=1.0):
    """Grass over a box (x0, n0, x1, n1): clumps of blades where ``keep(x, n)``, as the Vivi house's lawn, plus
    coarse tufts, broad-leaf weeds and drifts of little flowers. ``tall(x, n)`` (optional) caps the height,
    0..1 (low in front of things a character walks behind on screen). ``weeds`` scales how many broad-leaf weeds
    (1 = as before; in sunny open grass they read as bright lettuce)."""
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
    k = int(520 * density * area / (5400.0 * 8100.0) * weeds)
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
def mat_water(B, name="water", ripple=0.32, ripple_scale=6.0, colours=("#0c1a15", "#1a2618"), murk_scale=0.35):
    """Still pond water: dark, murky green-brown in its depths, a glossy surface with slow ripples. ``ripple`` = the
    ripples' bump strength and ``ripple_scale`` their size, ``colours`` the two depths' colours and ``murk_scale`` the
    size of their patches (the defaults draw the water as before)."""
    m, nt, out = B._mat(name)
    L = nt.links.new
    geo = B._n(nt, "ShaderNodeNewGeometry")
    nz = B._n(nt, "ShaderNodeTexNoise")
    B._inp(nz, "Scale", murk_scale); B._inp(nz, "Detail", 3.0)
    L(geo.outputs["Position"], nz.inputs["Vector"])
    # dark: sun that reaches still water goes into it, so the canopy's dapples must not paint pale spots on it
    murk = B._mixcol(nt, nz.outputs[0], B.hexc(colours[0]), B.hexc(colours[1]))
    b = B._principled(nt, 0.04, 0.6)
    B._inp(b, "IOR", 1.33)
    L(murk, b.inputs["Base Color"])
    rip = B._n(nt, "ShaderNodeTexNoise")
    B._inp(rip, "Scale", ripple_scale); B._inp(rip, "Detail", 4.0)
    mp = B._n(nt, "ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 2.6, 1.0)
    L(geo.outputs["Position"], mp.inputs["Vector"])
    L(mp.outputs["Vector"], rip.inputs["Vector"])
    bp = B._n(nt, "ShaderNodeBump")
    B._inp(bp, "Strength", ripple); B._inp(bp, "Distance", 0.03)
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


def crystals(B, mb, rng, base, n, size, *, colours=CRYSTAL, spread=0.6, piece=0, axis=None):
    """A cluster of n hexagonal crystals growing out of a point: each a six-sided prism with a pointed end,
    leaning out from the cluster's axis. ``size`` = the biggest one's length. ``axis`` = the way the cluster grows
    (default straight up; a cluster on a rock face grows out of it)."""
    base = np.asarray(base, float)
    grow = UP if axis is None else np.asarray(axis, float) / np.linalg.norm(axis)
    for k in range(n):
        L = size * rng.uniform(0.35, 1.0) * (1.0 if k == 0 else 0.85)
        r = L * rng.uniform(0.11, 0.17)
        d = grow + rng.normal(0, spread, 3) * np.array([1, 1, 0.3])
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


def dripstone(B, mb, rng, pos, h, r, *, down=False, piece=0, colours=CAVE_ROCK, flutes=0.18, knobs=0, calcite=CALCITE):
    """A stalagmite (or, with ``down``, a stalactite hanging from pos): fluted, rock at the root and pale
    calcite toward the tip, the tip closed. ``calcite`` = the tip's colours (in a hall lit only by glowworms the pale
    default reads as bone)."""
    ts = np.array([0.0, 0.08, 0.2, 0.34, 0.5, 0.66, 0.8, 0.92, 1.0])
    rs = np.array([1.0, 0.9, 0.74, 0.6, 0.47, 0.34, 0.22, 0.11, 0.02]) * (1 + rng.uniform(-0.14, 0.14, len(ts)))
    rs[-1] = 0.02
    prof = [(r * a, -30.0 if t == 0 else h * t) for a, t in zip(rs, ts)]
    if down:
        prof = [(a, -b) for a, b in prof]
    rock = B.pick(rng, list(colours), 1, 0.06)[0]
    pale = B.pick(rng, list(calcite), 1, 0.05)[0]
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


def glowworms(B, mb, rng, anchors, outward, *, piece=0, thread=(30.0, 130.0), bead=(8.0, 13.0), colours=None, mat="glowworm",
              silk_r=0.8):
    """Glowworms as the eye finds them: a bead of light at the end of a fine silk thread hanging from rock.
    ``anchors`` (M,3) on or near the rock, ``outward`` (M,3) the way out of it (the thread hangs clear). ``thread`` = the
    threads' lengths, ``bead`` = the beads' radii, ``colours`` = the beads' vertex colours (default the hall's first
    three), ``mat`` = the beads' material: thousands of small ones, in several brightnesses, are a sky of them; the
    defaults draw the few large ones of the first passes, with the same random draws."""
    a = np.asarray(anchors, float) + np.asarray(outward, float) * 18.0
    M = len(a)
    ln = rng.uniform(thread[0], thread[1], M)
    for i in range(M):
        top, bot = a[i], a[i] - UP * ln[i]
        B.tube(mb("silk", piece), [top, (top + bot) / 2 + rng.normal(0, 3, 3), bot], silk_r, B.hexc("#4a5a58"), sides=3,
               cap=False, rng=rng)
    r = rng.uniform(bead[0], bead[1], M)
    B.blobs(mb(mat, piece), a - UP * ln[:, None], np.stack([r, r, r * 1.2], -1),
            B.pick(rng, [GLOWWORM, "#b8f8e8", "#90e4d0"] if colours is None else list(colours), M, 0.1), rng, lump=0.1, rings=3,
            segs=5)


def mat_cave(B, name="cave", floor_mask=True, cracks=1.0):
    """Cave rock and cave floor from one material. The vertex colour is the base; uv.x is a floor mask (1 on
    the walk). Rock: strata in warped bands up the wall, a network of cracks, grain and strong relief.
    Floor: packed grit with small stones standing proud. Damp makes both a little glossy low down.
    ``floor_mask=False`` is the rock-only version, for everything but the ground: the primitives' own uvs are
    not a floor mask (read as one, they pocked every stalagmite with the floor's pebbles). ``cracks`` scales the crack
    network's darkening (1 = as before; on a face of layered rock it and the beds together read as masonry)."""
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
    cracks = rng_(crack.outputs["Distance"], 0.0, 0.02, 1.0 - 0.2 * cracks, 1.0)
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


# =========================================================================== the village gate (and any room that needs these)
PINE = ["#22392f", "#284334", "#1e352b", "#2e4a39", "#253f33"]      # needles in shade: dark and cool
PINE_BARK = ["#55443a", "#4a3c33", "#5e4b3f", "#423630"]
LOG = WOOD_PLANK + WOOD_GREY                                        # weathered logs
LOG_CUT = ["#e2b894", "#d9a884", "#ecc6a4"]                         # fresh-cut or hewn wood: pale
ROPE = "#c2a05e"
PAPER = ["#e8dcc4", "#efe4cc", "#ddd0b4", "#e4d6bc"]
STONE_GREY = ["#857c74", "#8e857a", "#7a726a", "#948c82"]          # the village stone without its green one, darker


def occluder(S):
    """The camera's occlusion test for placing things in the plate (trail.py's, for any room's Stage).

    Returns ``(project, hides_walk)``. ``project(x, n, up)`` -> (canvas x, canvas y, planar depth).
    ``hides_walk(x, n, r, top=6000, up=0)``: would a thing r wide standing at (x, n), from ``up`` to ``top``,
    cover a walker who is BEHIND it on screen? Such a thing in the plate is drawn under that walker, so it
    belongs in a front piece, lower, or somewhere else. (``occlusion.py`` audits the finished render.)"""
    c = S.cam
    pos = np.array(c["ff9"]["pos"])
    R = np.array([c["ff9"]["right"], c["ff9"]["vertical"], c["ff9"]["forward"]])
    rw, rh = c["range"]

    def project(x, n, up):
        v = R @ (np.array([x, up, n], float) - pos)
        return rw / 2 + c["proj"] * v[0] / v[2], rh / 2 - c["proj"] * c["k"] * v[1] / v[2], v[2]

    err = max(max(abs(project(p["world"][0], p["world"][2], p["world"][1])[0] - p["canvas"][0]),
                  abs(project(p["world"][0], p["world"][2], p["world"][1])[1] - p["canvas"][1])) for p in c["check"])
    assert err < 0.5, f"the occlusion projector disagrees with the camera by {err:.2f} px"
    mask = S.npz["mask"]
    x0, z0, cell = float(S.npz["x0"]), float(S.npz["z0"]), float(S.npz["cell"])
    ii, jj = np.nonzero(mask[::5, ::5])
    wx, wn = x0 + (jj * 5 + 0.5) * cell, z0 + (ii * 5 + 0.5) * cell
    V = R @ (np.stack([wx, np.zeros_like(wx), wn], -1) - pos).T
    Vh = R @ (np.stack([wx, np.full_like(wx, 600.0), wn], -1) - pos).T
    col = rw / 2 + c["proj"] * V[0] / V[2]
    foot = rh / 2 - c["proj"] * c["k"] * V[1] / V[2]
    head = rh / 2 - c["proj"] * c["k"] * Vh[1] / Vh[2]
    dep, half = V[2], c["proj"] * 70 / V[2]

    def hides_walk(x, n, r, top=6000.0, up=0.0):
        cx, rb, d = project(x, n, up)
        _cx, rt, dtop = project(x, n, top)
        if dtop < 60 or rt > rb:
            rt = -1e9
        rpx = c["proj"] * r / d
        return bool(((dep > d + 40) & (np.abs(col - cx) < rpx + half) & (head < rb) & (foot > rt)).any())
    return project, hides_walk


def box(mb, centre, size, col, R=None, uv_scale=100.0):
    """A closed box (8 corners, 6 faces) of ``size`` (sx, sy, sz) centred at ``centre``, turned by R (3x3)."""
    s = np.asarray(size, float) / 2
    c = np.array([(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)], float) * s
    if R is not None:
        c = c @ np.asarray(R, float).T
    v = c + np.asarray(centre, float)
    q = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    mb.add(v, col, quads=q, uv=v[:, :2] / uv_scale)


def pine(B, mb, rng, base, height, radius, *, piece=0, colours=PINE, bark=PINE_BARK, bare=0.22, droop=0.5, spray=1.0,
         mat="needle"):
    """A conifer: a straight trunk that tapers to a leader; whorls of boughs that droop and shorten toward the top,
    each lined with tufts of needles fanning out and down. ``bare`` = the share of trunk below the lowest whorl (dead
    stubs there), ``spray`` scales the tufts per bough (fewer for far trees). ``mb(mat, piece)`` gives the batches:
    'bark' for wood, ``mat`` for the needles."""
    base = np.asarray(base, float)
    lean = rng.normal(0, 0.012, 2) * height
    t = np.linspace(0, 1, 8)
    axis = base + np.stack([lean[0] * t ** 2, lean[1] * t ** 2, -40 + (height + 40) * t], -1)

    def at(f):
        return np.array([np.interp(f, t, axis[:, i]) for i in range(3)])
    r0 = max(20.0, height * 0.019)
    B.tube(mb("bark", piece), axis, r0 * (1 - 0.9 * t) * (1 + 0.6 * np.exp(-t * 14)), pick_one(B, rng, bark), sides=9, rng=rng)
    P, AX, NM, LN, CL = [], [], [], [], []
    h = bare * height
    while h < height * 0.96:
        f = h / height
        nb = int(rng.integers(5, 8))
        Lb = radius * (1 - f) ** 0.9 * rng.uniform(0.8, 1.1) + 30
        dr = droop * (1.25 - 0.7 * f)
        for a in np.linspace(0, 2 * math.pi, nb, endpoint=False) + rng.uniform(0, 2 * math.pi):
            a += rng.uniform(-0.25, 0.25)
            d = np.array([math.cos(a), math.sin(a), 0.0])
            side = np.cross(UP, d)
            s = np.linspace(0, 1, 5)
            pts = at(f) + d * (Lb * s)[:, None] + UP * (Lb * (0.22 * s - dr * s ** 1.8))[:, None]
            B.tube(mb("bark", piece), pts, np.linspace(Lb * 0.045 + 5, 2, 5), pick_one(B, rng, bark) * 0.9, sides=4, cap=False,
                   rng=rng)
            m = max(2, int(Lb / 46 * spray))
            for sk in np.linspace(0.22, 1.0, m):
                p = at(f) + d * Lb * sk + UP * Lb * (0.22 * sk - dr * sk ** 1.8)
                q = 6
                phi = rng.uniform(-1.2, 1.2, q)
                ax = (d[None] * np.cos(phi)[:, None] + side[None] * np.sin(phi)[:, None] * 0.9
                      + UP * rng.uniform(-0.55, 0.05, (q, 1)))
                P.append(np.broadcast_to(p, (q, 3)) + rng.normal(0, 8, (q, 3)))
                AX.append(ax)
                NM.append(UP + rng.normal(0, 0.35, (q, 3)))
                LN.append(rng.uniform(62, 112, q) * (0.75 + 0.35 * (1 - sk)) * (0.8 + 0.4 * (1 - f)))
                CL.append(np.broadcast_to((0.74 + 0.36 * sk) * (0.88 + 0.3 * f), (q,)))
        h += height * rng.uniform(0.065, 0.095)
    for _ in range(int(rng.integers(3, 7)) if bare > 0.1 else 0):  # dead stubs on the bare trunk
        f = rng.uniform(0.06, bare)
        a = rng.uniform(0, 2 * math.pi)
        d = np.array([math.cos(a), math.sin(a), rng.uniform(-0.3, 0.1)])
        B.tube(mb("bark", piece), [at(f), at(f) + d * rng.uniform(50, 140)], [7, 2], pick_one(B, rng, bark) * 1.1, sides=4,
               cap=False, rng=rng)
    top = at(1.0)                                                  # the leader's tuft
    q = 14
    ax = unit_rows(rng.normal(0, 1, (q, 3)) * np.array([1, 1, 0.4]) + UP * 0.6)
    P.append(np.broadcast_to(top - UP * 40, (q, 3)) + rng.normal(0, 10, (q, 3)))
    AX.append(ax)
    NM.append(np.broadcast_to(UP, (q, 3)))
    LN.append(rng.uniform(50, 80, q))
    CL.append(np.full(q, 1.1))
    P, AX, NM, LN, CL = (np.concatenate(a_) for a_ in (P, AX, NM, LN, CL))
    col = B.pick(rng, colours, len(P), 0.1) * CL[:, None]
    B.leaves(mb(mat, piece), P, AX, NM, LN, LN * rng.uniform(0.22, 0.32, len(P)), col, fold=0.3)


def pick_one(B, rng, colours, jitter=0.06):
    return B.pick(rng, colours, 1, jitter)[0]


def unit_rows(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def palisade(B, mb, rng, pts, ground, *, piece=0, height=(540.0, 640.0), radius=(34.0, 46.0), spacing=100.0,
             rails=(0.3, 0.7), inside=-1.0, colours=LOG, cut=LOG_CUT):
    """A palisade of sharpened logs along the polyline ``pts`` [(x, n)]: each log a little crooked and leaning, darker
    toward the foot, its point hewn in facets that show paler wood; two rails across the ``inside`` face (-1 = to the
    right of the line's direction), lashed to every log. ``ground(x, n)`` -> height."""
    pts = np.asarray(pts, float)
    logs = []
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        k = max(1, int(np.linalg.norm(b - a) // spacing))
        for j in range(k):
            p = a + (b - a) * (j + 0.5) / k + rng.normal(0, 6, 2)
            logs.append((p, (b - a) / np.linalg.norm(b - a)))
    w = mb("wood", piece)
    tops = []
    for (p, tg) in logs:
        g = float(ground(*p))
        h = rng.uniform(*height)
        r = rng.uniform(*radius)
        lean = rng.normal(0, 10, 2)
        crook = rng.normal(0, 6, 2)
        path = np.array([(p[0], p[1], g - 40), (p[0] + crook[0] + lean[0] * 0.4, p[1] + crook[1] + lean[1] * 0.4, g + h * 0.5),
                         (p[0] + lean[0], p[1] + lean[1], g + h)])
        path = B.smooth_path(path, 3)
        col = pick_one(B, rng, colours, 0.1)
        cc = np.array([col * (0.55 + 0.45 * min(1.0, k_ / (len(path) * 0.45))) for k_ in range(len(path))])
        B.tube(w, path, np.linspace(r * 1.04, r * 0.95, len(path)), cc, sides=9, rng=rng)
        tip = path[-1]
        pale = pick_one(B, rng, cut, 0.08)
        B.lathe(w, [(r * 0.97, 0), (r * 0.62, r * 0.85), (r * 0.16, r * 1.95), (1.0, r * 2.25)], (tip[0], tip[1], tip[2] - 4),
                np.array([col, pale * 0.9, pale, pale * 0.95]), segs=6, smooth=False)
        tops.append((p, g, h, r, tg))
    nrm = lambda tg: np.array([tg[1], -tg[0]]) * -inside          # the inside face's way out, in plan
    for lvl in rails:
        for i0 in range(0, len(tops) - 1, 4):
            seg = tops[i0:i0 + 5]
            if len(seg) < 2:
                continue
            q = []
            for (p, g, h, r, tg) in seg:
                o = nrm(tg) * (r + 14)
                q.append((p[0] + o[0], p[1] + o[1], g + height[0] * lvl + rng.uniform(-12, 12)))
            q = np.array(q)
            q[0] -= np.append((q[1] - q[0])[:2] * 0.3, 0)
            q[-1] += np.append((q[-1] - q[-2])[:2] * 0.3, 0)
            B.tube(w, B.smooth_path(q, 3), rng.uniform(15, 19), pick_one(B, rng, colours, 0.1) * 0.85, sides=6, rng=rng)
            for (p, g, h, r, tg) in seg:
                o = nrm(tg) * (r + 6)
                B.blobs(w, [(p[0] + o[0], p[1] + o[1], g + height[0] * lvl)], (r * 0.7, r * 0.7, 20), B.hexc(ROPE), rng,
                        lump=0.15, rings=4, segs=6)
    return tops


def barrel(B, mb, rng, pos, *, r=66.0, h=158.0, piece=0, colours=("#8a5a40", "#93624a", "#9a6a55", "#7e5038"),
           hoop="#3a3a40", lid=True):
    """A coopered barrel standing at ``pos`` (x, n, up): staves bowed out at the belly, a dark core behind their gaps,
    four iron hoops, a lid of boards."""
    pos = np.asarray(pos, float)
    k = max(12, int(2 * math.pi * r / 30))
    a = np.arange(k) * 2 * math.pi / k + rng.uniform(0, 1)
    rad = np.stack([np.cos(a), np.sin(a), np.zeros(k)], -1)
    tg = np.stack([-np.sin(a), np.cos(a), np.zeros(k)], -1)
    end = 0.86
    B.planks(mb("wood", piece), pos + rad * r * end + UP * 2, UP, -tg, h + rng.uniform(-4, 4, k), 2 * math.pi * r * 0.93 / k,
             10, B.pick(rng, list(colours), k, 0.08), bow=(1 - end) * r / h, segs=4, rng=rng)   # N = UP x -tg: outward
    B.lathe(mb("stone", piece), [(r * end - 6, 0), (r - 8, h * 0.5), (r * end - 6, h - 2)], tuple(pos), B.hexc("#2a1c16"),
            segs=16, close_top=True)
    for f in (0.1, 0.32, 0.68, 0.9):
        rr = r * (end + (1 - end) * 4 * f * (1 - f)) + 6
        ang = np.linspace(0, 2 * math.pi, 29)
        ring = np.stack([pos[0] + np.cos(ang) * rr, pos[1] + np.sin(ang) * rr, np.full(29, pos[2] + h * f)], -1)
        B.tube(mb("metal", piece), ring, 5.5, B.hexc(hoop), sides=4, cap=False, rng=rng)
    if lid:
        top = pos[2] + h - 12
        ri = r * end - 8
        for x in np.linspace(-ri * 0.66, ri * 0.66, 3):
            half = math.sqrt(max(ri * ri - x * x, 1))
            B.planks(mb("wood", piece), (pos[0] + x, pos[1] - half, top), (0, 1, 0), (1, 0, 0), 2 * half, ri * 0.64, 8,
                     pick_one(B, rng, list(colours), 0.08) * 1.08, rng=rng)


def crate(B, mb, rng, centre, size, *, yaw=0.0, piece=0, colours=WOOD_PLANK):
    """A plank crate: boards on every face over a dark core, battens on the corners. ``centre`` is its base centre."""
    cx, cn, cz = centre
    Rz = rot("Z", yaw)
    s = float(size)
    box(mb("stone", piece), (cx, cn, cz + s / 2), (s - 8, s - 8, s - 8), B.hexc("#2a1c16"), R=Rz)
    nb = 4
    for face in range(4):
        ang = yaw + face * math.pi / 2
        out = np.array([math.cos(ang - math.pi / 2), math.sin(ang - math.pi / 2), 0.0])
        along = np.array([math.cos(ang), math.sin(ang), 0.0])
        for j in range(nb):
            z = cz + 6 + j * (s - 12) / nb
            p0 = np.array([cx, cn, z]) + out * (s / 2 - 4) - along * s / 2
            B.planks(mb("wood", piece), p0, along, UP, s, (s - 12) / nb * 0.92, 10, pick_one(B, rng, colours, 0.1), rng=rng)
        for sx in (-1, 1):
            p0 = np.array([cx, cn, cz]) + out * (s / 2 + 2) + along * sx * (s / 2 - 14)
            B.planks(mb("wood", piece), p0, UP, along, s, 24, 12, pick_one(B, rng, WOOD_DARK, 0.1), rng=rng)
    for j in range(nb):
        p0 = np.array([cx, cn, cz + s]) + Rz @ np.array([-s / 2, -s / 2 + (j + 0.5) * s / nb, 0.0])
        B.planks(mb("wood", piece), p0, Rz @ np.array([1.0, 0, 0]), Rz @ np.array([0, 1.0, 0]), s, s / nb * 0.92, 10,
                 pick_one(B, rng, colours, 0.1) * 1.1, rng=rng)


def dark_lantern(B, mb, rng, hang, *, chain=70.0, scale=1.0, piece=0, glass="glass", glass_col="#3a2c22", flame=None):
    """A hanging lantern with no flame (every lantern in the village is out, the lane's lanterns): a chain down from
    ``hang`` (x, n, up), an iron cap and base, dark glass, four corner rods. A LIT one: ``glass`` = an emissive batch
    and ``glass_col`` its colour, ``flame`` = the batch for a flame inside (the defaults draw the dark one, as before).
    Returns the glass's centre."""
    hang = np.asarray(hang, float)
    s = scale
    B.tube(mb("metal", piece), [hang, hang - UP * chain], 5 * s, B.hexc("#2c2c30"), sides=4, rng=rng)
    lc = hang - UP * (chain + 135 * s)
    B.lathe(mb("metal", piece), [(8 * s, 135 * s), (50 * s, 120 * s), (60 * s, 108 * s)], tuple(lc), B.hexc("#3a3a40"), segs=8)
    B.lathe(mb("metal", piece), [(52 * s, 0), (56 * s, 12 * s), (40 * s, 18 * s)], tuple(lc), B.hexc("#3a3a40"), segs=8)
    B.lathe(mb(glass, piece), [(40 * s, 18 * s), (50 * s, 60 * s), (48 * s, 108 * s)], tuple(lc), B.hexc(glass_col), segs=8)
    for a in np.linspace(0, 2 * math.pi, 4, endpoint=False) + 0.4:
        d = np.array([math.cos(a), math.sin(a), 0]) * 53 * s
        B.tube(mb("metal", piece), [lc + d + UP * 14 * s, lc + d + UP * 112 * s], 4 * s, B.hexc("#2c2c30"), sides=4, rng=rng)
    if flame is not None:
        B.lathe(mb(flame, piece), [(9 * s, 30 * s), (14 * s, 46 * s), (8 * s, 70 * s), (0.5, 92 * s)], tuple(lc), B.hexc("#ffd27a"),
                segs=8)
    return lc + UP * 60 * s


def lantern_post(B, mb, rng, foot, ground, *, arm=(-1.0, 0.0), height=600.0, piece=0):
    """A bent wooden post with a dark lantern hanging from its arm (the lane's), the arm pointing ``arm`` in plan."""
    px, pn = foot
    g = float(ground(px, pn))
    d = np.array([arm[0], arm[1]], float)
    d /= np.linalg.norm(d)
    k = height / 600.0
    off = np.array([0.0, -6, -20, 60, 150])
    up = np.array([-20.0, 330, 540, 630, 620]) * k
    side = np.array([-d[1], d[0]]) * np.array([0, 3, 8, 14, 18])[:, None] * 0.5
    pts = np.stack([px + off * d[0] + side[:, 0], pn + off * d[1] + side[:, 1], g + up], -1)
    post = B.smooth_path(pts, 4)
    B.tube(mb("wood", piece), post, np.linspace(30, 15, len(post)), B.hexc("#6a4e3c"), sides=7, rng=rng)
    dark_lantern(B, mb, rng, post[-1] - UP * 4, chain=70.0, piece=piece)


def notice_board(B, mb, rng, foot, facing_deg, ground, *, piece=0, width=300.0, height=440.0, board=200.0, papers=5,
                 roof=True):
    """A notice board: two posts, a board of planks in a frame, a little pent roof of thatch strips (or, with
    ``roof=False``, a plain capping plank), notices pinned on (pale, curling at the corners). ``facing_deg`` = the way
    its face looks (degrees counter-clockwise from east)."""
    fr = door_frame(foot, facing_deg, float(ground(*foot)))
    w = mb("wood", piece)
    for sx in (-1, 1):
        pts = fr.p([(sx * width / 2, 0, -30), (sx * width / 2 + sx * 4, 2, height * 0.6), (sx * width / 2, 4, height)])
        B.tube(w, pts, [20, 18, 16], pick_one(B, rng, WOOD_DARK + ["#6a4e3c"], 0.08), sides=7, rng=rng)
    z1 = height - 50
    nb = 4
    for j in range(nb):
        z = z1 - board + j * board / nb
        B.planks(w, fr.p((-width / 2 - 14, -20, z + board / nb / 2)), fr.d((1, 0, 0)), fr.d(UP), width + 28 + rng.uniform(-6, 10),
                 board / nb * 0.94, 16, pick_one(B, rng, WOOD_PLANK, 0.1), rng=rng)
    for (sx_, zz) in ((0, z1 + 8), (0, z1 - board - 8)):                     # the frame: a rail above and below
        B.planks(w, fr.p((-width / 2 - 20, -26, zz)), fr.d((1, 0, 0)), fr.d(UP), width + 40, 22, 14,
                 pick_one(B, rng, WOOD_DARK, 0.08), rng=rng)
    if not roof:
        B.planks(w, fr.p((-width / 2 - 34, -6, height + 6)), fr.d((1, 0, 0)), fr.d(unit_rows(np.array([0.0, -1.0, 0.45]))),
                 width + 68, 74, 14, pick_one(B, rng, WOOD_GREY, 0.08), rng=rng)
    for ti, (y0, z0_) in enumerate(((50, height + 38),) if roof else ()):     # the pent roof: one tier of strips
        cnt = int((width + 120) / 26)
        xs = np.linspace(-width / 2 - 60, width / 2 + 60, cnt) + rng.uniform(-6, 6, cnt)
        p0 = fr.p(np.stack([xs, np.full(cnt, y0), np.full(cnt, z0_) + rng.uniform(-6, 6, cnt)], -1))
        Ld = fr.d(unit_rows(np.array([0.0, -1.0, -0.62])))
        B.planks(w, p0, Ld, fr.d((1, 0, 0)), rng.uniform(150, 190, cnt) - ti * 25, rng.uniform(22, 34, cnt), 7,
                 B.pick(rng, WOOD_ROOF + WOOD_ROOF_OLD, cnt, 0.1), taper=rng.uniform(0.4, 0.9, cnt), bend=rng.uniform(-0.1, 0.02, cnt),
                 segs=2, rng=rng)
    spots = [(-0.28, 0.62), (0.22, 0.7), (-0.05, 0.34), (0.3, 0.3), (-0.33, 0.22), (0.05, 0.8)][:papers]
    for (u, v) in spots:
        pw, ph = rng.uniform(60, 92), rng.uniform(70, 104)
        tilt = rng.uniform(-0.18, 0.18)
        ax = np.array([math.cos(tilt), 0, math.sin(tilt)])
        up_ = np.array([-math.sin(tilt), 0, math.cos(tilt)])
        c = np.array([u * width, -32.0, z1 - board + v * board])
        B.planks(mb("cloth", piece), fr.p(c - ax * pw / 2), fr.d(ax), fr.d(up_), pw, ph, 2, pick_one(B, rng, PAPER, 0.05),
                 bend=rng.uniform(-0.05, 0.02), segs=2, rng=rng)
        B.blobs(mb("metal", piece), [fr.p(c + up_ * (ph / 2 - 10) + np.array([0, -6.0, 0]))], (6, 6, 6), B.hexc("#4a3030"), rng,
                lump=0.05, rings=3, segs=5)


def woodpile(B, mb, rng, centre, ground, *, length=420.0, depth=150.0, rows=4, yaw_deg=0.0, piece=0):
    """Split firewood stacked between two pairs of stakes: billets of rough section with bark outside and pale cut ends
    toward the local -y side (turn it with ``yaw_deg`` so the ends face the camera)."""
    fr = Xf(rot("Z", math.radians(yaw_deg)), (centre[0], centre[1], float(ground(*centre))))
    w, bk = mb("wood", piece), mb("bark", piece)
    for row in range(rows):
        cnt = int(length / 66) - (row % 2)
        xs = np.linspace(-length / 2 + 36, length / 2 - 36, cnt) + rng.uniform(-8, 8, cnt) + (row % 2) * 33
        for x in xs:
            r = rng.uniform(28, 38)
            ln = depth * rng.uniform(0.85, 1.05)
            y0 = -depth / 2 + rng.uniform(-14, 10)
            z = 26 + row * 54 + rng.uniform(-4, 4)
            pts = fr.p([(x, y0, z), (x, y0 + 4, z), (x, y0 + ln - 4, z), (x, y0 + ln, z)])
            cut_c = pick_one(B, rng, LOG_CUT, 0.08)
            bark_c = pick_one(B, rng, BARK, 0.08)
            B.tube(bk, pts, r, np.array([cut_c, bark_c, bark_c, cut_c]), sides=int(rng.integers(4, 6)), rng=rng, smooth=False)
    for sx in (-1, 1):
        for sy in (-1, 1):
            p = fr.p([(sx * (length / 2 + 4), sy * depth * 0.3, -30), (sx * (length / 2 + 10), sy * depth * 0.3, rows * 54 + 50)])
            B.tube(w, p, [17, 14], pick_one(B, rng, WOOD_GREY + WOOD_DARK, 0.08), sides=6, rng=rng)


def chopping_block(B, mb, rng, pos, ground, *, piece=0, axe=True, axe_deg=None):
    """A stump for splitting on: bark sides, a pale scarred top, an axe bitten into it (its handle pointing away from
    ``axe_deg``, degrees counter-clockwise from east; None = any way), chips round its foot."""
    x, n = pos
    g = float(ground(x, n))
    B.lathe(mb("bark", piece), [(86, -24), (82, 30), (78, 92), (76, 100)], (x, n, g), pick_one(B, rng, BARK, 0.06), segs=12)
    B.lathe(mb("wood", piece), [(76, 100), (40, 103), (0.5, 104)], (x, n, g), pick_one(B, rng, LOG_CUT, 0.06), segs=12)
    if axe:
        a = rng.uniform(0, 2 * math.pi) if axe_deg is None else math.radians(axe_deg)
        d = np.array([math.cos(a), math.sin(a), 0.0])
        bite = np.array([x, n, g + 96]) + d * 12
        B.tube(mb("wood", piece), [bite + UP * 10, bite - d * 120 + UP * 150, bite - d * 230 + UP * 270], [10, 9, 11],
               B.hexc("#8a6a4a"), sides=6, rng=rng)
        B.planks(mb("metal", piece), bite - UP * 20 + np.cross(UP, d) * 0, UP, d, 70, 60, 10, B.hexc("#5a5a60"), taper=0.7, rng=rng)
    k = 26
    ang, rr = rng.uniform(0, 2 * math.pi, k), rng.uniform(90, 220, k)
    cx, cn = x + np.cos(ang) * rr, n + np.sin(ang) * rr
    yaw = rng.uniform(0, math.pi, k)
    Ld = np.stack([np.cos(yaw), np.sin(yaw), np.zeros(k)], -1)
    B.planks(mb("wood", piece), np.stack([cx, cn, np.asarray(ground(cx, cn)) + 3], -1), Ld, np.cross(UP, Ld), rng.uniform(22, 50, k),
             rng.uniform(10, 22, k), 5, B.pick(rng, LOG_CUT + WOOD_ROOF, k, 0.1), rng=rng)


def trough(B, mb, rng, centre, size, ground, *, yaw_deg=0.0, piece=0, water=0.78, mat="stone", colours=None):
    """A trough: four slabs and a floor (stone, or boards with ``mat='wood'``), still water inside up to ``water`` of
    its height."""
    lx, ly, h = size
    fr = Xf(rot("Z", math.radians(yaw_deg)), (centre[0], centre[1], float(ground(*centre))))
    st = mb(mat, piece)
    STONE_GREY_ = colours or STONE_GREY
    t = 34.0
    for (p0, L, ln) in (((-lx / 2, -ly / 2 + t / 2), (1, 0, 0), lx), ((-lx / 2, ly / 2 - t / 2), (1, 0, 0), lx),
                        ((-lx / 2 + t / 2, -ly / 2 + t), (0, 1, 0), ly - 2 * t), ((lx / 2 - t / 2, -ly / 2 + t), (0, 1, 0), ly - 2 * t)):
        # a slab: from its start edge (at half height) along L, h tall (W = up), t thick
        B.planks(st, fr.p((p0[0], p0[1], h / 2)), fr.d(L), fr.d(UP), ln, h, t, pick_one(B, rng, STONE_GREY_, 0.08), rng=rng)
    box(st, fr.p((0, 0, 12)), (lx - 2 * t, ly - 2 * t, 24), pick_one(B, rng, STONE_GREY_, 0.06), R=fr.R)
    v = fr.p([(-lx / 2 + t, -ly / 2 + t, h * water), (lx / 2 - t, -ly / 2 + t, h * water), (lx / 2 - t, ly / 2 - t, h * water),
              (-lx / 2 + t, ly / 2 - t, h * water)])
    mb("water", piece).add(v, (1, 1, 1), quads=[(0, 1, 2, 3)])


# =========================================================================== the old road (and any meadow or forest edge)
TRUNK = ["#44473d", "#3c4038", "#4a4d42", "#383c34"]               # the Thornwood's grey-green old bark (trail.py's)
LICHEN = ["#4a5240", "#454e3d", "#505844", "#424a3a"]              # just greener than the bark: texture, not spots
RAIL = ["#8b8378", "#7e766c", "#958a7c", "#77706a", "#9a8f80"]     # split rails left out for years: silver-grey
LICHEN_ROCK = ["#9a9a74", "#8e9068", "#a4a07a", "#86905e", "#a49872"]   # rosettes on a sunny stone, a little paler than it


def giant_trunk(B, mb, rng, base, r, h, *, piece=0, roots=4, root_arc=(0.0, 2 * math.pi), ivy=True, lichen=0, colours=TRUNK,
                moss_arc=(0.6, 2.6), ivy_top=(1400.0, 2800.0), flare=1.0):
    """An old forest giant, Thornwood Trail's (trail.py's ``giant_trunk``, made general): a fluted trunk flaring into
    the floor, buttress roots pointing within ``root_arc`` (radians counter-clockwise from east: keep them off a walk),
    moss at its foot on the ``moss_arc`` side, ``lichen`` patches sunk into the bark (a trunk in shade is otherwise one
    flat slab at game size) and ivy climbing it. ``base`` = (x, n, ground); make ``h`` reach out of the frame. ``flare``
    scales how far the foot spreads (1 = the trail's; less where a walk passes close)."""
    x, n, z = (float(v) for v in base)
    col = pick_one(B, rng, colours, 0.06)
    prof = [(r * (1 + 0.8 * flare), -60), (r * (1 + 0.35 * flare), 90), (r * (1 + 0.08 * flare), 300), (r * 1.0, max(h * 0.35, 420)),
            (r * 0.94, max(h * 0.65, 700)),
            (r * 0.88, max(h, 900))]
    B.lathe(mb("bark", piece), prof, (x, n, z), np.array([col * 0.9, col, col, col * 1.05, col, col * 0.95]), segs=18,
            wobble=0.08, seed=int(rng.integers(1_000_000)))
    ph = np.array([p[1] for p in prof])
    pr = np.array([p[0] for p in prof])
    for _ in range(lichen):
        hh = rng.uniform(120, min(h, 3000))
        a = rng.uniform(0, 2 * math.pi)
        rr = float(np.interp(hh, ph, pr))
        sz = rr * rng.uniform(0.08, 0.18)
        B.blobs(mb("moss", piece), [(x + math.cos(a) * rr * 0.93, n + math.sin(a) * rr * 0.93, z + hh)],
                (sz, sz, sz * rng.uniform(1.5, 3.0)), pick_one(B, rng, LICHEN if rng.uniform() < 0.85 else MOSS), rng, lump=0.35)
    for _ in range(roots):
        a = rng.uniform(*root_arc)
        L = r * rng.uniform(2.0, 3.4)
        pts = [(x + math.cos(a) * r * 0.85, n + math.sin(a) * r * 0.85, z + r * 1.1),
               (x + math.cos(a) * L * 0.55, n + math.sin(a) * L * 0.55, z + r * 0.3),
               (x + math.cos(a) * L, n + math.sin(a) * L, z - 30)]
        B.tube(mb("bark", piece), B.smooth_path(np.array(pts), 4), np.linspace(r * 0.42, r * 0.06, 9), col * rng.uniform(0.85, 1.05),
               sides=8, rng=rng)
    for _ in range(int(rng.integers(3, 7))):
        a = rng.uniform(*moss_arc)
        rr = r * rng.uniform(1.0, 1.5)
        B.blobs(mb("moss", piece), [(x + math.cos(a) * rr, n + math.sin(a) * rr, z + rng.uniform(0, r * 0.9))],
                (r * 0.45, r * 0.35, r * 0.3), pick_one(B, rng, MOSS), rng, lump=0.3)
    if ivy:
        a0 = rng.uniform(0, 2 * math.pi)
        top = min(h, rng.uniform(*ivy_top))
        st = np.linspace(40, top, 24)
        sa = a0 + st / 900.0 + np.cumsum(rng.normal(0, 0.05, len(st)))
        rr = r * 1.01 + 6
        B.tube(mb("bark", piece), np.stack([x + np.cos(sa) * rr, n + np.sin(sa) * rr, z + st], -1), np.linspace(9, 3, len(st)),
               B.hexc("#3a3428"), sides=4, cap=False, rng=rng)
        k = int(rng.integers(90, 160))
        hh = rng.uniform(40, top, k)
        aa = a0 + hh / 900.0 + np.interp(hh, st, sa - a0 - st / 900.0) + rng.normal(0, 0.12, k)
        pos = np.stack([x + np.cos(aa) * rr, n + np.sin(aa) * rr, z + hh], -1)
        out = np.stack([np.cos(aa), np.sin(aa), np.zeros(k)], -1)
        B.leaves(mb("leaf", piece), pos, unit_rows(out * 0.5 - UP * 0.6 + rng.normal(0, 0.35, (k, 3))), out,
                 rng.uniform(32, 52, k), rng.uniform(26, 40, k), B.pick(rng, LEAF_DARK + ["#3a6a3a"], k, 0.1))


def cart_wheel(B, mb, rng, centre, axis, r, *, width=34.0, spokes=10, piece=0, colours=("#6a4a36", "#5e4232", "#74523c"),
               tyre="#3a383c", broken=0):
    """A spoked cart wheel on ``axis`` (any way): a turned hub, ``spokes`` spokes dished a little outward, a rim of
    felloes with an iron tyre round it. ``broken`` = how many spokes are gone (a wheel that came off)."""
    c = np.asarray(centre, float)
    a = np.asarray(axis, float)
    a = a / np.linalg.norm(a)
    u = np.cross(a, UP if abs(a @ UP) < 0.9 else np.array([1.0, 0.0, 0.0]))
    u /= np.linalg.norm(u)
    v = np.cross(a, u)
    t = np.linspace(0, 2 * math.pi, 49)
    rim = c + (np.cos(t)[:, None] * u + np.sin(t)[:, None] * v) * (r - 17)
    B.tube(mb("wood", piece), rim, 17, pick_one(B, rng, list(colours), 0.06), sides=6, cap=False, rng=rng, squash=width / 34.0)
    B.tube(mb("metal", piece), c + (np.cos(t)[:, None] * u + np.sin(t)[:, None] * v) * (r - 1), 6, B.hexc(tyre), sides=5,
           cap=False, rng=rng, squash=width / 12.0)
    B.tube(mb("wood", piece), [c - a * width * 1.1, c - a * width * 0.6, c + a * width * 0.6, c + a * width * 1.3],
           [r * 0.1, r * 0.18, r * 0.18, r * 0.11], pick_one(B, rng, list(colours), 0.06) * 0.9, sides=10, rng=rng)
    gone = set(rng.choice(spokes, size=min(broken, spokes), replace=False).tolist()) if broken else set()
    for k in range(spokes):
        if k in gone:
            continue
        ang = 2 * math.pi * k / spokes + 0.2
        d = math.cos(ang) * u + math.sin(ang) * v
        B.tube(mb("wood", piece), [c + d * r * 0.15 - a * 6, c + d * (r - 26) + a * 8], [8, 6], pick_one(B, rng, list(colours), 0.06),
               sides=5, rng=rng)


def rail_fence(B, mb, rng, pts, ground, *, piece=0, height=(240.0, 300.0), levels=(0.42, 0.8), dropped=(), missing=(),
               colours=RAIL):
    """A pasture fence of split rails: hewn posts, square and leaning a little, with rails split from logs (flat-sided,
    silver-grey) laid between them and lashed on. ``dropped`` = {(i, level index)}: that rail's far end has fallen to the
    grass; ``missing`` = {(i, level index)}: the rail lies in the grass below its place. ``pts`` [(x, n)], ``ground(x, n)``."""
    w = mb("wood", piece)
    pts = np.asarray(pts, float)
    tops = []
    for (x, n) in pts:
        g = float(ground(x, n))
        h = rng.uniform(*height)
        lean = rng.normal(0, 16, 2)
        B.tube(w, [(x, n, g - 30), (x + lean[0] * 0.5, n + lean[1] * 0.5, g + h * 0.5), (x + lean[0], n + lean[1], g + h)],
               [24, 22, 20], pick_one(B, rng, list(colours), 0.08), sides=4, rng=rng, smooth=False)
        B.lathe(w, [(20, 0), (14, 18), (2, 30)], (x + lean[0], n + lean[1], g + h - 2), pick_one(B, rng, list(colours), 0.08) * 1.08,
                segs=4, smooth=False)
        tops.append((x, n, g, lean))
    for i in range(len(pts) - 1):
        x0, n0, g0, l0 = tops[i]
        x1, n1, g1_, l1 = tops[i + 1]
        d = np.array([x1 - x0, n1 - n0, 0.0])
        side = np.cross(UP, d / max(np.linalg.norm(d), 1e-6)) * (14 if i % 2 else -14)
        for li, lvl in enumerate(levels):
            ha = g0 + height[0] * lvl + rng.uniform(-14, 14)
            hb = g1_ + height[0] * lvl + rng.uniform(-14, 14)
            pa = np.array([x0 + l0[0] * lvl, n0 + l0[1] * lvl, ha]) - d * 0.05 + side
            pb = np.array([x1 + l1[0] * lvl, n1 + l1[1] * lvl, hb]) + d * 0.05 + side
            col = pick_one(B, rng, list(colours), 0.1)
            if (i, li) in missing:                                  # down in the grass below its place
                mid = (pa + pb) / 2
                pa = np.array([pa[0], pa[1], float(ground(pa[0], pa[1])) + 14]) + rng.normal(0, 30, 3) * (1, 1, 0)
                pb = np.array([pb[0], pb[1], float(ground(pb[0], pb[1])) + 14]) + rng.normal(0, 30, 3) * (1, 1, 0)
                B.tube(w, [pa, (pa + pb) / 2 + (0, 0, 4), pb], [15, 17, 14], col, sides=5, rng=rng, squash=0.6)
                continue
            if (i, li) in dropped:
                pb = np.array([pb[0] - d[0] * 0.12, pb[1] - d[1] * 0.12, float(ground(pb[0], pb[1])) + 12])
            mid = (pa + pb) / 2 + UP * rng.uniform(-16, 4) + rng.normal(0, 5, 3) * (1, 1, 0)
            B.tube(w, B.smooth_path([pa, mid, pb], 3), [16, 18, 18, 17, 18, 16, 15], col, sides=5, rng=rng, squash=0.6)
            if (i, li) not in dropped:
                for q in (pa, pb):
                    B.blobs(w, [q], (20, 20, 14), B.hexc("#7a6c52"), rng, lump=0.15, rings=4, segs=6)


def boulder(B, mb, rng, pos, size, *, piece=0, colours=STONE_GREY, lichen=24, moss=0.6, sink=0.4):
    """A field boulder sunk in the grass: three or four rounded masses run together (one lumpy blob reads as a pillow),
    pale lichen rosettes over its sunny top and a cap of moss on its north side (``moss`` 0..1). ``pos`` = (x, n, ground),
    ``size`` = (sx, sn, sz) half-sizes."""
    x, n, g = (float(v) for v in pos)
    sx, sn, sz = size
    c = np.array([x, n, g + sz * (1 - sink) * 0.7])
    col = pick_one(B, rng, list(colours), 0.06)
    B.blobs(mb("stone", piece), [c], (sx, sn, sz), col, rng, lump=0.16, rings=7, segs=12)
    for _ in range(int(rng.integers(2, 4))):
        a = rng.uniform(0, 2 * math.pi)
        f = rng.uniform(0.45, 0.7)
        off = np.array([math.cos(a) * sx * 0.55, math.sin(a) * sn * 0.55, rng.uniform(-0.25, 0.15) * sz])
        B.blobs(mb("stone", piece), [c + off], (sx * f, sn * f, sz * rng.uniform(0.55, 0.85)), col * rng.uniform(0.9, 1.06), rng,
                lump=0.14, rings=6, segs=10)
    k = int(lichen)
    if k:
        th, ph = rng.uniform(0, 2 * math.pi, k), rng.uniform(0.15, 1.0, k)
        p = c + np.stack([np.cos(th) * np.sin(ph) * sx, np.sin(th) * np.sin(ph) * sn, np.cos(ph) * sz], -1) * 0.98
        r = rng.uniform(0.04, 0.09, k)[:, None] * min(sx, sn)
        B.blobs(mb("moss", piece), p, np.hstack([r, r, r * 0.35]), B.pick(rng, LICHEN_ROCK, k, 0.08), rng, lump=0.3, rings=3, segs=6)
    if moss > 0:
        B.blobs(mb("moss", piece), [c + (0, sn * 0.45, sz * 0.62)], (sx * 0.55 * moss + 20, sn * 0.45 * moss + 16, sz * 0.22),
                pick_one(B, rng, MOSS), rng, lump=0.3)


# =========================================================================== the cliff hollow (and any rock face, any root)
CLIFF_ROCK = ["#5a5658", "#555256", "#5e5a5c", "#504e52", "#5a585a", "#56535a", "#585456"]   # the hall's violet-grey, weathered
CLIFF_MOSS = ["#4a5a3a", "#526440", "#44543a", "#5a6a44"]                                    # greyer in daylight; moss on it


def smoothstep(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


class Strata:
    """The bedding of a face of layered rock, as the hall's rock is layered: beds of uneven thickness, each standing out
    or set back by its hardness; a softer bed weathers back at its foot, so the bed below it shows a ledge, which comes
    and goes along the face. Some beds are broken into blocks by joints (leaning a little, of uneven depth), some are
    whole. ``offset(x, h)`` = how far the face stands out (toward the viewer) at x along the face and height h;
    ``bed(x, h)`` = (bed index, 0..1 up through the bed); ``colour(x, h)`` = the rock's vertex colour. World units. The
    beds rise and fall a little along the face (``warp``) and may dip (``dip`` = rise per unit of x), as real bedding does.
    (Level, even beds with joints at even spacing read as a wall of masonry, not as a cliff.) ``pinch`` swells and thins
    each bed along the face, independently of its neighbours, so a bed can run out between two others; ``ledge_floor``
    is how much of its undercut a bed keeps where the undercut is weakest (below 0, it runs out in places: a line of
    shadow under every bed, end to end, is a course of masonry again)."""

    def __init__(self, B, rng, height, *, band=(110.0, 460.0), out=(-45.0, 70.0), joint=(260.0, 900.0), unjointed=0.35,
                 x0=-4000.0, x1=4000.0, colours=CLIFF_ROCK, warp=55.0, soft=0.4, joint_depth=30.0, joint_width=22.0, dip=0.0,
                 pinch=0.0, ledge_floor=0.35):
        self.B = B
        hs = [-300.0]
        while hs[-1] < height + 400:
            t = rng.uniform(*band) if rng.uniform() > 0.18 else rng.uniform(50, 90)     # now and then a thin parting
            hs.append(hs[-1] + t)
        self.beds = np.array(hs)
        nb = len(hs) - 1
        self.out = rng.uniform(*out, nb)
        self.soft = rng.uniform(0, 1, nb) < soft
        self.joints, self.slant, self.jdep, self.block = [], [], [], []
        for _ in range(nb):
            m = 0 if rng.uniform() < unjointed else max(2, int((x1 - x0) / rng.uniform(*joint)))
            j = np.sort(rng.uniform(x0, x1, max(m, 1))) if m else np.array([x0 - 1e6])
            self.joints.append(j)
            self.slant.append(rng.normal(0, 0.22, len(j)))
            self.jdep.append(rng.uniform(0.35, 1.0, len(j)) * (1.0 if m else 0.0))
            self.block.append(rng.uniform(-12, 12, len(j) + 1) * (1.0 if m else 0.0))
        self.cols = B.pick(rng, list(colours), nb, 0.07)
        self.warp = warp
        self.jd, self.jw = joint_depth, joint_width
        self.dip = dip
        self.seed = int(rng.integers(1000))
        self.pinch, self.ledge_floor = pinch, ledge_floor

    def bed(self, X, H):
        X, H = np.asarray(X, float), np.asarray(H, float)
        Hw = H + self.dip * X + self.warp * np.sin(X / 520.0 + 0.4) + 0.5 * self.warp * np.sin(X / 211.0 + 1.3)
        if self.pinch:
            Hw = Hw + self.pinch * 2 * (self.B.fbm(X / 760.0 + self.seed, H / 430.0 + 11, 3, 29) - 0.5)
        k = np.clip(np.searchsorted(self.beds, Hw, side="right") - 1, 0, len(self.out) - 1)
        p = np.clip((Hw - self.beds[k]) / (self.beds[k + 1] - self.beds[k]), 0, 1)
        return k, p

    def _joints(self, X, H, k, p):
        jd, blk, dep = np.full(X.shape, 1e9), np.zeros(X.shape), np.zeros(X.shape)
        for kk in np.unique(k):
            m = k == kk
            j, sl = self.joints[kk], self.slant[kk]
            mid = 0.5 * (self.beds[kk] + self.beds[kk + 1])
            xs = X[m]
            i = np.clip(np.searchsorted(j, xs), 0, len(j))
            il, ir = np.clip(i - 1, 0, len(j) - 1), np.clip(i, 0, len(j) - 1)
            dh = H[m] - mid
            dl = np.abs(xs - (j[il] + sl[il] * dh))
            dr = np.abs(j[ir] + sl[ir] * dh - xs)
            near_l = dl < dr
            jd[m] = np.minimum(dl, dr)
            dep[m] = np.where(near_l, self.jdep[kk][il], self.jdep[kk][ir])
            blk[m] = self.block[kk][i]
        return jd, blk, dep

    def offset(self, X, H):
        X, H = np.broadcast_arrays(np.asarray(X, float), np.asarray(H, float))
        k, p = self.bed(X, H)
        fb = self.B.fbm
        o = self.out[k] + 26 * (0.5 - p)                                      # each bed leans back a little
        ledge = np.maximum(self.ledge_floor + 0.9 * fb(X / 420.0 + self.seed, k * 3.1, 2, 13), 0)   # its undercut comes and goes
        o = o - np.where(self.soft[k], 80.0, 42.0) * ledge * (1 - smoothstep(p / 0.24))
        o = o - 18 * smoothstep((p - 0.82) / 0.18)                             # its top edge worn round
        jd, blk, dep = self._joints(X, H, k, p)
        o = o + blk - self.jd * dep * np.clip(1 - jd / self.jw, 0, 1) ** 1.5    # blocks, a groove at each joint
        o = o + 30 * (fb(X / 110.0 + self.seed, H / 110.0, 4, 77) - 0.5) + 9 * (fb(X / 33.0, H / 33.0 + self.seed, 2, 5) - 0.5)
        return o

    def floor_of(self, k, X):
        """The height of bed ``k``'s foot at x along the face (where the bed below it shows its ledge)."""
        X = np.asarray(X, float)
        H = self.beds[k] - self.dip * X - self.warp * np.sin(X / 520.0 + 0.4) - 0.5 * self.warp * np.sin(X / 211.0 + 1.3)
        for _ in range(4 if self.pinch else 0):            # the pinch term reads h itself: a few fixed-point steps
            H = (self.beds[k] - self.dip * X - self.warp * np.sin(X / 520.0 + 0.4) - 0.5 * self.warp * np.sin(X / 211.0 + 1.3)
                 - self.pinch * 2 * (self.B.fbm(X / 760.0 + self.seed, H / 430.0 + 11, 3, 29) - 0.5))
        return H

    def colour(self, X, H):
        X, H = np.asarray(X, float), np.asarray(H, float)
        k, p = self.bed(X, H)
        jd, blk, dep = self._joints(X, H, k, p)
        c = self.cols[k] * (1 + 0.004 * blk)[..., None]
        c = c * (0.86 + 0.28 * self.B.fbm(X / 190.0 + 3, H / 120.0 + self.seed, 3, 5))[..., None]
        c = c * (1 - 0.3 * dep * np.clip(1 - jd / (self.jw + 6), 0, 1))[..., None]   # joints dark
        c = c * (1 - 0.25 * (1 - smoothstep(p / 0.2)) * self.soft[k])[..., None]  # the undercut in shadow, by its colour too
        return c


def add_quads(mb, V, C, quads, uv=None, smooth=True):
    """Add the quads ``quads`` (indices into V) to ``mb`` with only the vertices they use."""
    quads = np.asarray(quads, np.int64).reshape(-1, 4)
    if not len(quads):
        return
    used, inv = np.unique(quads.ravel(), return_inverse=True)
    mb.add(V[used], C[used], quads=inv.reshape(-1, 4), uv=None if uv is None else uv[used], smooth=smooth)


def rock_block(B, mb, rng, centre, size, *, piece=0, colours=CLIFF_ROCK, cuts=12, chip=0.12, rings=12, segs=18, mat="cliff",
               flat_top=0.75, box=4.0, moss=0.0, moss_colours=CLIFF_MOSS):
    """A block fallen from a cliff of layered rock: a rounded box (``box`` = its squareness, 2 = an ellipsoid) cut by
    ``cuts`` planes into flat, chipped faces (a lumpy blob reads as a pillow, a clean box as masonry). ``size`` = half-sizes
    (sx, sn, sz); ``flat_top`` < 1 cuts a bedding plane across its top, as a block that split along its bed; ``moss``
    0..1 greens its upward faces. ``centre`` = its middle."""
    sv, (tr, qd) = B._sphere(rings, segs)
    d = np.asarray(sv, float)
    sq = (np.abs(d) ** box).sum(1) ** (1.0 / box)
    d0 = d / sq[:, None]                                    # the rounded box
    nrm = B.unit(rng.normal(0, 1, (cuts, 3)) * np.array([1.0, 1.0, 0.6]))
    off = rng.uniform(0.62, 0.9, cuts)
    if flat_top < 1:
        nrm = np.vstack([nrm, B.unit(np.array([[rng.normal(0, 0.12), rng.normal(0, 0.12), 1.0]]))])
        off = np.append(off, flat_top)
    dn = d0 @ nrm.T
    lim = np.where(dn > 1e-3, off[None, :] / np.maximum(dn, 1e-3), 9.0).min(1)
    r = np.minimum(1.0, lim)
    v = d0 * r[:, None] * np.asarray(size, float) + rng.normal(0, chip * 0.1, (len(d), 3)) * min(size)
    yaw = rng.uniform(0, 2 * math.pi)
    v = v @ rot("Z", yaw).T + np.asarray(centre, float)
    col = pick_one(B, rng, list(colours), 0.07)
    # faces that were cut are planes of fresher rock; the old rounded skin left between them is darker, weathered
    cut = (r < 0.999)
    shade = (0.92 + 0.16 * rng.uniform(0, 1, len(v))) * np.where(cut, 1.0, 0.82) * (0.85 + 0.15 * np.clip(d[:, 2] + 0.5, 0, 1))
    c = col[None, :] * shade[:, None]
    if moss > 0:
        up = np.clip((d[:, 2] - 0.35) / 0.4, 0, 1) * np.clip(moss + 0.35 * rng.normal(0, 1, len(v)), 0, 1)
        mc = B.pick(rng, list(moss_colours), len(v), 0.08)
        c = c * (1 - up[:, None]) + mc * up[:, None]
    mb(mat, piece).add(v, c, tris=tr, quads=qd, smooth=False)
    return v


ROOT_BARK = ["#4a3c34", "#40342e", "#52443a", "#3a302a", "#4c4038"]       # old root bark: grey-brown, dark (the hall's ROOT)


def root(B, mb, rng, pts, r0, r1=None, *, piece=0, colours=ROOT_BARK, knots=4, wander=0.35, rootlets=0, rootlet_len=(90.0, 240.0),
         follow=None, hairs=0, sides=9, mat="bark", per=6, squash=1.0, normal=None):
    """A root, gnarled: a tube through ``pts`` (K,3), smoothed, radius ``r0`` at its start tapering to ``r1`` (default a
    quarter of it), swelling at ``knots`` and wandering off its line by ``wander`` of its radius, so it is never a clean
    pipe. ``follow(P, radii)`` (optional, (M,3), (M,) -> (M,3)) puts points onto the surface it creeps over (rock, ground), so it and
    its side roots hug it. ``rootlets`` side roots branch off it, ``hairs`` fine hair roots dangle from it (a root
    hanging in the air). ``piece`` may be a function of the centre line (K,3) -> a pass index per point: the root is then
    cut where it passes from one front piece into another (the runs overlap and are not capped where they meet: a cap's
    flat disc, its ring turned a little off the other run's, showed as a pale chip). ``normal`` = the surface it creeps over
    faces this way (default up, the ground): its side roots and its wander spread across that surface, not off it.
    Returns its centre line and radii."""
    p = B.smooth_path(np.asarray(pts, float), per)
    seg = np.linalg.norm(np.diff(p, axis=0), axis=1)
    arc = np.concatenate([[0.0], np.cumsum(seg)])
    t = arc / max(arc[-1], 1e-6)
    r1 = r0 * 0.25 if r1 is None else r1
    rad = r0 + (r1 - r0) * t ** 0.8
    for _ in range(knots):
        tk = rng.uniform(0.05, 0.9)
        rad = rad * (1 + rng.uniform(0.12, 0.3) * np.exp(-((t - tk) / rng.uniform(0.015, 0.04)) ** 2))
    tan = np.gradient(p, axis=0)
    tan /= np.maximum(np.linalg.norm(tan, axis=1, keepdims=True), 1e-9)
    side = np.cross(tan, UP if normal is None else np.asarray(normal, float))
    side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-6)
    up2 = np.cross(side, tan)
    w1 = B.fbm(arc / 260.0 + rng.uniform(0, 50), np.zeros_like(arc) + rng.uniform(0, 50), 3, 9) - 0.5
    w2 = B.fbm(arc / 260.0 + rng.uniform(0, 50), np.zeros_like(arc) + rng.uniform(0, 50), 3, 11) - 0.5
    p = p + side * (2 * wander * rad * w1)[:, None] + up2 * (wander * rad * w2)[:, None]
    if follow is not None:
        p = follow(p, rad)
    base = pick_one(B, rng, list(colours), 0.06)
    tone = 0.9 + 0.2 * B.fbm(arc / 120.0 + rng.uniform(0, 40), np.zeros_like(arc), 2, 3)
    cols = base[None, :] * tone[:, None]
    ids = np.asarray(piece(p)).astype(int) if callable(piece) else np.full(len(p), int(piece))
    cuts = [0] + [i for i in range(1, len(p)) if ids[i] != ids[i - 1]] + [len(p)]
    for s0, e0 in zip(cuts[:-1], cuts[1:]):                  # one run per front piece it passes through (``piece`` may
        a0, b0 = max(s0 - 1, 0), min(e0 + 1, len(p))         # be a function of its centre line), overlapping a point
        B.tube(mb(mat, int(ids[s0])), p[a0:b0], rad[a0:b0], cols[a0:b0], sides=sides, rng=rng, squash=squash,
               cap=len(cuts) == 2)
    for _ in range(rootlets):
        k = int(rng.integers(max(1, int(len(p) * 0.08)), max(2, int(len(p) * 0.85))))
        dirn = side[k] * rng.choice([-1, 1]) * rng.uniform(0.5, 1.0) + tan[k] * rng.uniform(0.2, 0.8)
        dirn = dirn / max(np.linalg.norm(dirn), 1e-6)
        ln = rng.uniform(*rootlet_len) * (1.1 - 0.5 * t[k])
        q = [p[k] + dirn * ln * f + rng.normal(0, ln * 0.08, 3) * (f > 0) for f in (0.0, 0.35, 0.7, 1.0)]
        root(B, mb, rng, q, max(rad[k] * 0.42, 3.0), 1.5, piece=int(ids[k]), colours=colours, knots=1, wander=0.4, follow=follow,
             sides=6, mat=mat, per=4, squash=squash, normal=normal)
    for _ in range(hairs):
        k = int(rng.integers(0, len(p)))
        ln = rng.uniform(30, 130)
        h0 = p[k] - UP * rad[k] * 0.8
        B.tube(mb(mat, int(ids[k])), [h0, h0 - UP * ln * 0.5 + rng.normal(0, 6, 3), h0 - UP * ln + rng.normal(0, 10, 3)],
               [rng.uniform(1.8, 3.2), 1.6, 0.8], base * 0.85, sides=4, cap=False, rng=rng)
    return p, rad


# =========================================================================== the root stair (and any shaft, any great root)
def face_strip(mb, line, nrm, hs, off, col, *, uv=None, keep=None):
    """A face hung along a line, as a grid of quads: row r at height ``hs[r]``, column k at ``line[k] + nrm[k] * off[r, k]``
    (``line``, ``nrm`` (K, 2) in plan, ``nrm`` the way the face looks). ``off`` (R, K), ``col`` (R, K, 3), ``uv`` (R, K, 2) or
    None, ``keep`` (R-1, K-1) the quads to build (default all). Rows may run up (a wall rising from its foot) or down (a cliff
    falling from its lip); the quads face along ``nrm`` either way. Returns the vertex grid (R, K, 3)."""
    hs = np.asarray(hs, float)
    off = np.asarray(off, float)
    R, Kk = off.shape
    V = np.stack([line[None, :, 0] + nrm[None, :, 0] * off, line[None, :, 1] + nrm[None, :, 1] * off,
                  np.broadcast_to(hs[:, None], off.shape)], -1)
    i, j = np.meshgrid(np.arange(R - 1), np.arange(Kk - 1), indexing="ij")
    a = i * Kk + j
    T = np.gradient(np.asarray(line, float), axis=0)
    right = float(np.mean(T[:, 1] * nrm[:, 0] - T[:, 0] * nrm[:, 1])) > 0       # does the face look to the line's right?
    up = hs[-1] > hs[0]
    q = np.stack([a, a + 1, a + Kk + 1, a + Kk], -1) if up == right else np.stack([a, a + Kk, a + Kk + 1, a + 1], -1)
    q = q if keep is None else q[keep]
    add_quads(mb, V.reshape(-1, 3), np.asarray(col, float).reshape(-1, 3), q.reshape(-1, 4),
              uv=None if uv is None else np.asarray(uv, float).reshape(-1, 2))
    return V


def great_root(B, mb, rng, centre, crown, half_w, half_h, *, p_top=3.0, p_bot=2.2, sides=40, colours=ROOT_BARK, worn=0.0,
               worn_colours=("#6a5c52", "#625448", "#706258"), bumps=0.05, knots=4, twist=0.0015, piece=0, mat="bark",
               shade_under=0.35, seam=0.0):
    """A great root lying along ``centre`` (K, 2, in plan), its top at ``crown`` (K,), ``half_w`` across and ``half_h`` deep
    (K,): a superellipse in section, flatter on top (``p_top``) than below (``p_bot``), so a root a path runs over carries
    the path on its crown and still shows its round body on both sides. Its bark is furrowed along its length (``uv.x``
    runs along it, turning a little with ``twist``), knotted, swelling and pinching; ``worn`` 0..1 greys and pales the crown,
    where feet go; the underside is darker (``shade_under``). Returns the rings (K, sides, 3) and their angles (sides,): 0 =
    the root's right side (its +x when it runs north), pi/2 its crown, -pi/2 its underside. ``seam`` = the angle the
    rings start at, where the bark's uv wraps (one column of quads carries the whole texture backwards: a dark line along
    the root). The default, 0, is the root's right side, as before; -pi/2 hides it underneath."""
    C = np.asarray(centre, float)
    crown, hw, hh = (np.broadcast_to(np.asarray(v, float), (len(C),)).copy() for v in (crown, half_w, half_h))
    seg = np.linalg.norm(np.diff(C, axis=0), axis=1)
    arc = np.concatenate([[0.0], np.cumsum(seg)])
    T = np.gradient(C, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
    side = np.stack([T[:, 1], -T[:, 0]], -1)                        # the right of its run, in plan
    t = arc / max(arc[-1], 1e-6)
    sw = np.ones(len(C))
    for _ in range(knots):                                          # swellings
        tk = rng.uniform(0.04, 0.96)
        sw = sw * (1 + rng.uniform(0.06, 0.16) * np.exp(-((t - tk) / rng.uniform(0.02, 0.06)) ** 2))
    th = np.linspace(0, 2 * math.pi, sides, endpoint=False) + seam
    c, s = np.cos(th), np.sin(th)
    p = np.where(s > 0, p_top, p_bot)
    u = np.sign(c) * np.abs(c) ** (2.0 / p)
    v = np.sign(s) * np.abs(s) ** (2.0 / p)
    seed = rng.uniform(0, 50)
    bump = 1 + bumps * 2 * (B.fbm(arc[:, None] / 70.0 + seed, th[None, :] * 2.2 + seed, 3, 7) - 0.5)
    # the crown stays even: the walk is on it. (The first pass multiplied the whole radius here, not the bumps: the crown
    # sank into a trough 0.85 of the root's depth below the walk, and the root read as two logs side by side. Only the
    # Root Stair draws great roots.)
    bump = 1 + (bump - 1) * (1 - 0.85 * np.clip(s, 0, 1)[None, :] ** 6)
    bump = bump + (sw[:, None] - 1) * (1 - np.clip(s, 0, 1)[None, :] ** 6)
    U = hw[:, None] * u[None, :] * bump
    Vv = hh[:, None] * v[None, :] * bump
    X = C[:, None, 0] + side[:, None, 0] * U
    N = C[:, None, 1] + side[:, None, 1] * U
    Y = (crown - hh)[:, None] + Vv
    rings = np.stack([X, N, Y], -1)
    base = pick_one(B, rng, list(colours), 0.06)
    tone = 0.88 + 0.24 * B.fbm(arc[:, None] / 130.0 + seed, th[None, :] * 1.3, 2, 3)
    col = base[None, None, :] * tone[..., None]
    if worn > 0:
        top = np.clip((s - 0.55) / 0.35, 0, 1)[None, :] * worn
        wc = B.pick(rng, list(worn_colours), len(C), 0.05)[:, None, :]
        col = col * (1 - top[..., None]) + wc * top[..., None]
    col = col * (1 - shade_under * np.clip(-s, 0, 1) ** 1.5)[None, :, None]
    perim = float(np.mean(2 * math.pi * np.sqrt((hw ** 2 + hh ** 2) / 2)))
    uvx = np.broadcast_to(arc[:, None] / 100.0, rings.shape[:2]) + 0.0
    uvy = np.broadcast_to(th[None, :] * perim / (2 * math.pi * 100.0), rings.shape[:2]) + twist * arc[:, None]
    Kk = len(C)
    i, j = np.meshgrid(np.arange(Kk - 1), np.arange(sides), indexing="ij")
    j2 = (j + 1) % sides
    q = np.stack([i * sides + j, (i + 1) * sides + j, (i + 1) * sides + j2, i * sides + j2], -1).reshape(-1, 4)
    mb(mat, piece).add(rings.reshape(-1, 3), col.reshape(-1, 3), quads=q, uv=np.stack([uvx, uvy], -1).reshape(-1, 2), smooth=True)
    return rings, th


# =========================================================================== the root chamber (and any room the boss arena shares)
# The boss arena's look (blockout/battle_bake.py's grains, blockout/battle_arena.py's grade) as field-picture materials.
LAIR_ROCK = ["#544e70", "#4e486a", "#5a5476", "#4a4464", "#524c6e", "#504a6c"]   # grey-violet layered rock, a breath blue:
# under the stone's amber it lands grey-violet (redder, it went mauve and beige, and every hue in the room was warm)
AMBER_BARK = ["#7e5638", "#744e36", "#86603e", "#6c4a34", "#7a5438"]              # the arena's roots: amber-brown bark
EARTH = ["#6e5a50", "#64524a", "#5a4840", "#705c50"]                               # packed earth, pink-brown


def mat_earth(B, name="earth", cell=150.0, crack=0.06, crack_dark=0.45, patch=0.18, grain=0.12, bump=0.5):
    """Packed earth, as the boss arena's floor (battle_bake.py's floor grain): the vertex colour over a fine grain,
    broad patches of lighter and darker earth, and a net of drying cracks ``cell`` world units across (``crack`` = a
    crack's half-width in cell units, ``crack_dark`` how much it darkens). uv.x masks the cracks (1 = dry and cracked, 0 =
    none): damp earth at the walls' feet does not crack."""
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
    fine = tex("ShaderNodeTexNoise", 9.0)
    B._inp(fine, "Detail", 9.0); B._inp(fine, "Roughness", 0.62)
    big = tex("ShaderNodeTexNoise", 0.75)
    B._inp(big, "Detail", 3.0)
    vor = tex("ShaderNodeTexVoronoi", 100.0 / cell, feature="DISTANCE_TO_EDGE")
    B._inp(vor, "Randomness", 1.0)
    edge = rng_(vor.outputs["Distance"], 0.0, crack, 0.0, 1.0)               # 0 in a crack, 1 on the plates
    cr = B._n(nt, "ShaderNodeMath", operation="SUBTRACT")                     # how much crack: (1 - edge) * mask
    cr.inputs[0].default_value = 1.0
    L(edge, cr.inputs[1])
    cover = tex("ShaderNodeTexNoise", 100.0 / (cell * 1.7))          # not every plate's edge has opened: drying cracks run
    B._inp(cover, "Detail", 2.0)                                       # in broken lines, not a paving's even net
    crk = mul(mul(cr.outputs["Value"], sep.outputs["X"]), rng_(cover.outputs[0], 0.42, 0.58, 0.0, 1.0))
    dark = rng_(crk, 0.0, 1.0, 1.0, 1.0 - crack_dark)
    shade = mul(mul(rng_(fine.outputs[0], 0.3, 0.7, 1.0 - grain, 1.0 + grain), rng_(big.outputs[0], 0.3, 0.7, 1.0 - patch, 1.0 + patch)),
                dark)
    base = B._n(nt, "ShaderNodeVectorMath", operation="SCALE")
    L(col.outputs["Color"], base.inputs[0]); L(shade, base.inputs["Scale"])
    b = B._principled(nt, 0.92, 0.15)
    L(base.outputs["Vector"], b.inputs["Base Color"])
    h = B._n(nt, "ShaderNodeMath", operation="SUBTRACT")
    L(fine.outputs[0], h.inputs[0]); L(crk, h.inputs[1])
    bp = B._n(nt, "ShaderNodeBump")
    B._inp(bp, "Strength", bump); B._inp(bp, "Distance", 0.05)
    L(h.outputs["Value"], bp.inputs["Height"])
    L(bp.outputs["Normal"], b.inputs["Normal"])
    L(b.outputs["BSDF"], out.inputs["Surface"])
    return m


def mat_orb(B, name="orb", heart=(1.0, 0.9, 0.66), mid=(1.0, 0.6, 0.2), rim=(0.55, 0.16, 0.03), look=2.0, light=24.0, blend=0.5):
    """The lamp-stone, as the arena draws it: a clean sphere shaded by how squarely it faces the eye, pale gold at its
    heart, amber, ember at its rim (pure emission in one colour drew as a flat white disc). To the camera it shows that at
    ``look``; to everything else it is a strong lamp (``light``) in its amber, so the throne behind it and the floor
    before it are lit by the stone itself."""
    m, nt, out = B._mat(name)
    L = nt.links.new
    lw = B._n(nt, "ShaderNodeLayerWeight")
    B._inp(lw, "Blend", blend)                                   # above 0.5: the amber and the ember reach further in
    ramp = B._n(nt, "ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, (*heart, 1.0)
    els[1].position, els[1].color = 1.0, (*rim, 1.0)
    e = els.new(0.55)
    e.color = (*mid, 1.0)
    L(lw.outputs["Facing"], ramp.inputs["Fac"])
    seen = B._n(nt, "ShaderNodeEmission")
    L(ramp.outputs["Color"], seen.inputs["Color"])
    B._inp(seen, "Strength", look)
    lamp = B._n(nt, "ShaderNodeEmission")
    lamp.inputs["Color"].default_value = (*mid, 1.0)
    B._inp(lamp, "Strength", light)
    lp = B._n(nt, "ShaderNodeLightPath")
    mx = B._n(nt, "ShaderNodeMixShader")
    L(lp.outputs["Is Camera Ray"], mx.inputs[0])
    L(lamp.outputs["Emission"], mx.inputs[1]); L(seen.outputs["Emission"], mx.inputs[2])
    L(mx.outputs["Shader"], out.inputs["Surface"])
    return m


def mat_halo(B, name="halo", colour=(1.0, 0.62, 0.26), strength=0.6, power=2.2):
    """A glow round a lamp: a disc (uv = its local coordinates, 0 at the centre, 1 at the rim) that ADDS light falling off
    to nothing at its rim, and is otherwise fully transparent, so the index and depth passes see through it."""
    m, nt, out = B._mat(name)
    L = nt.links.new
    uv = B._n(nt, "ShaderNodeUVMap")
    ln = B._n(nt, "ShaderNodeVectorMath", operation="LENGTH")
    L(uv.outputs["UV"], ln.inputs[0])
    r = B._n(nt, "ShaderNodeMapRange")
    B._inp(r, "From Min", 0.0); B._inp(r, "From Max", 1.0); B._inp(r, "To Min", 1.0); B._inp(r, "To Max", 0.0)
    L(ln.outputs["Value"], r.inputs["Value"])
    pw = B._n(nt, "ShaderNodeMath", operation="POWER")
    L(r.outputs["Result"], pw.inputs[0]); pw.inputs[1].default_value = power
    em = B._n(nt, "ShaderNodeEmission")
    em.inputs["Color"].default_value = (*colour, 1.0)
    st = B._n(nt, "ShaderNodeMath", operation="MULTIPLY")
    L(pw.outputs["Value"], st.inputs[0]); st.inputs[1].default_value = strength
    L(st.outputs["Value"], em.inputs["Strength"])
    tr = B._n(nt, "ShaderNodeBsdfTransparent")
    add = B._n(nt, "ShaderNodeAddShader")
    L(tr.outputs["BSDF"], add.inputs[0]); L(em.outputs["Emission"], add.inputs[1])
    L(add.outputs["Shader"], out.inputs["Surface"])
    return m


def halo_disc(mb, centre, r, toward, segs=48):
    """The disc ``mat_halo`` shades: at ``centre``, radius ``r``, facing ``toward`` (a direction)."""
    d = np.asarray(toward, float)
    d = d / np.linalg.norm(d)
    u = np.cross(d, UP)
    u = u / max(np.linalg.norm(u), 1e-9)
    w = np.cross(u, d)
    th = np.linspace(0, 2 * math.pi, segs, endpoint=False)
    rim = np.asarray(centre, float) + r * (np.cos(th)[:, None] * u + np.sin(th)[:, None] * w)
    v = np.vstack([np.asarray(centre, float)[None, :], rim])
    uv = np.vstack([[0.0, 0.0], np.stack([np.cos(th), np.sin(th)], -1)])
    tris = [(0, 1 + s, 1 + (s + 1) % segs) for s in range(segs)]
    mb.add(v, (1.0, 1.0, 1.0), tris=tris, uv=uv)


def root_flare(B, mb, rng, foot, out, r, *, n=4, reach=(150.0, 330.0), spread=1.6, colours=ROOT_BARK, mat="bark", piece=0,
               follow=None, sink=0.3):
    """The foot of a root that comes down a face to the ground. One swollen stump reads as a boot (the arena's flared feet
    did); a real root's foot divides: ``n`` tapering roots leave it and spread over the ground away from the face
    (``out``, a plan direction, fanned over ``spread`` radians), half sunk, each thinner than the last. ``foot`` = where the
    root meets the ground (x, n, up), ``r`` its radius there. ``follow`` (as ``root``'s) keeps them on uneven ground."""
    foot = np.asarray(foot, float)
    a0 = math.atan2(out[1], out[0])
    for k in range(n):
        f = 0.5 if n == 1 else k / (n - 1)
        a = a0 + (f - 0.5) * spread + rng.normal(0, 0.12)
        d = np.array([math.cos(a), math.sin(a), 0.0])
        ln = rng.uniform(*reach) * (1.0 - 0.25 * abs(f - 0.5))
        rk = r * rng.uniform(0.45, 0.62)
        side = np.cross(UP, d)
        pts = [foot + UP * r * 0.2, foot + d * ln * 0.3 + side * rng.normal(0, ln * 0.06),
               foot + d * ln * 0.65 + side * rng.normal(0, ln * 0.1), foot + d * ln + side * rng.normal(0, ln * 0.12)]
        pts = np.array(pts)
        pts[1:, 2] = foot[2] + rk * np.array([sink + 0.15, sink, sink - 0.6])
        root(B, mb, rng, pts, rk, rk * 0.45, piece=piece, colours=colours, knots=2, wander=0.3, rootlets=1, rootlet_len=(60.0, 140.0),
             follow=follow, sides=8, mat=mat, per=4)


# =========================================================================== the square (and any village plaza)
SHRINE_STONE = ["#857b70", "#8c8276", "#7e756b", "#918779", "#7a7268"]   # dressed stone, warm grey, a little below mid value
                                                                         # (paler, in a sun pool it read near white)
IRON = ["#34343a", "#3a383e", "#2e2e34", "#3c3a3e"]                       # cold iron
RUST = ["#5a4236", "#634838", "#52403a"]
WAX = ["#d2c6aa", "#cabd9e", "#d8ccb2"]


def _axis_rot(axis, ang):
    """The rotation by ``ang`` radians about ``axis`` (Rodrigues)."""
    k = np.asarray(axis, float)
    k = k / max(np.linalg.norm(k), 1e-9)
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(ang) * K + (1 - math.cos(ang)) * K @ K


def _sweep_block(prof, a_lo, a_hi, segs):
    """An annular sector: the (r, z) profile loop ``prof`` swept round the up axis from ``a_lo`` to ``a_hi``. Returns the
    vertices (flat), the quads round the sweep and the triangles of its two end caps."""
    P = len(prof)
    A = np.linspace(a_lo, a_hi, segs + 1)
    pr = np.asarray(prof, float)
    V = np.stack([np.cos(A)[:, None] * pr[None, :, 0], np.sin(A)[:, None] * pr[None, :, 0],
                  np.broadcast_to(pr[None, :, 1], (len(A), P))], -1).reshape(-1, 3)
    quads = [(k * P + p, (k + 1) * P + p, (k + 1) * P + (p + 1) % P, k * P + (p + 1) % P) for k in range(segs) for p in range(P)]
    tris = [(0, p, p + 1) for p in range(1, P - 1)] + [(segs * P, segs * P + p + 1, segs * P + p) for p in range(1, P - 1)]
    return V, quads, tris


def stone_ring(B, mb, rng, centre, r0, r1, z0, z1, *, n=16, colours=SHRINE_STONE, piece=0, mat="stone", gap=7.0, bevel=12.0,
               jitter=(5.0, 0.015), heave=None, skip=(), a0=0.0, segs=None, shade=0.78):
    """A ring of dressed stone blocks round ``centre`` (x, n, up): ``n`` annular sectors from radius ``r0`` to ``r1`` and
    height ``z0`` to ``z1``, the top's edges bevelled, each a little out of true (``jitter`` = (height, tilt in radians)),
    a joint ``gap`` wide between them: a step of a round plinth, or a course of flags round one. ``heave(angle)`` -> (lift,
    tilt): blocks shoved up from below and tipped outward. ``skip`` = blocks left out (a flag gone). The faces darken toward
    their foot (``shade``). Returns each block's (angle, top centre)."""
    c = np.asarray(centre, float)
    seg = segs or max(2, int(2 * math.pi * r1 / n / 90))
    out = []
    for i in range(n):
        if i in skip:
            continue
        ga = gap / max(r1, 1.0)
        lo, hi = a0 + 2 * math.pi * i / n + ga / 2, a0 + 2 * math.pi * (i + 1) / n - ga / 2
        am = (lo + hi) / 2
        lift, tilt = rng.uniform(-1, 1) * jitter[0], rng.normal(0, jitter[1])
        if heave is not None:
            l2, t2 = heave(am)
            lift, tilt = lift + l2, tilt + t2
        b = min(bevel, (z1 - z0) * 0.45, (r1 - r0) * 0.3)
        prof = [(r0, z0), (r1, z0), (r1, z1 - b), (r1 - b, z1), (r0 + b * 0.5, z1), (r0, z1 - b * 0.5)]
        V, q, t = _sweep_block(prof, lo, hi, seg)
        rad = np.array([math.cos(am), math.sin(am), 0.0])
        pivot = rad * r0 + UP * z0                            # a heaved block tips outward about its inner foot
        V = (V - pivot) @ _axis_rot(np.cross(UP, rad), tilt).T + pivot + UP * lift + c
        col = pick_one(B, rng, list(colours), 0.07)
        hz = np.clip((V[:, 2] - c[2] - z0 - lift) / max(z1 - z0, 1.0), 0, 1)
        cc = col[None, :] * (shade + (1 - shade) * hz)[:, None] * rng.uniform(0.94, 1.06, (len(V), 1))
        mb(mat, piece).add(V, cc, quads=q, tris=t, smooth=False)
        out.append((am, c + rad * (r0 + r1) / 2 + UP * (z1 + lift)))
    return out


def lantern_cage(B, mb, rng, base, *, r=125.0, h=170.0, bars=8, wrenched=(), snapped=(), toward=(1.0, 0.0), piece=0):
    """The empty iron cage a lamp-stone sat in, on a capital at ``base`` (x, n, up): a floor plate on four scroll brackets, a
    base ring, ``bars`` bars bulging out and in again, a top ring, a domed cap and a finial with a ring; inside, the stone's
    seat (a cup on four claws, bent open) -- EMPTY. ``wrenched`` = bars torn outward (by what pulled the stone out), bowed
    and twisted; ``snapped`` = bars broken through, a stub left at each end. Bar 0 points along ``toward`` (plan). Mostly
    cold iron, a few bars rusted. Returns the finial's top."""
    base = np.asarray(base, float)
    a0 = math.atan2(toward[1], toward[0])
    met = mb("metal", piece)

    def iron():
        return pick_one(B, rng, IRON, 0.06)
    T = np.linspace(0, 2 * math.pi, 41)

    def ring(rr, z, tr):
        B.tube(met, np.stack([base[0] + rr * np.cos(T), base[1] + rr * np.sin(T), np.full(len(T), base[2] + z)], -1), tr, iron(),
               sides=6, cap=False, rng=rng)
    B.lathe(met, [(r + 16, 0), (r + 18, 10), (r + 8, 20), (r * 0.5, 22), (1, 24)], tuple(base), iron(), segs=28)
    ring(r, 22, 11)
    ring(r * 0.96, h, 10)
    for k in range(bars):
        a = a0 + 2 * math.pi * k / bars
        d = np.array([math.cos(a), math.sin(a), 0.0])
        side = np.cross(UP, d)
        col = iron() if rng.uniform() > 0.3 else pick_one(B, rng, RUST, 0.06)
        if k in wrenched:
            bow, tw = rng.uniform(80, 120), rng.choice([-1, 1]) * rng.uniform(25, 45)
            pts = [base + d * r + UP * 24, base + d * (r + bow * 0.55) + side * tw * 0.5 + UP * (h * 0.3),
                   base + d * (r + bow) + side * tw + UP * (h * 0.55), base + d * (r + bow * 0.45) + side * tw * 0.4 + UP * (h * 0.82),
                   base + d * r * 0.96 + UP * h]
        else:
            pts = [base + d * r + UP * 24, base + d * (r + 24) + UP * (h * 0.5), base + d * r * 0.96 + UP * h]
        pts = B.smooth_path(np.array(pts), 4)
        if k in snapped:                                      # broken through: a stub at each end, the ends bent apart
            m = len(pts) // 2
            lo, hi = pts[:m - 1].copy(), pts[m + 2:].copy()
            lo[-1] += d * 26
            hi[0] += d * 18 - side * 14
            B.tube(met, lo, 8, col, sides=6, rng=rng)
            B.tube(met, hi, 8, col, sides=6, rng=rng)
        else:
            B.tube(met, pts, 8, col, sides=6, rng=rng)
    B.lathe(met, [(r + 30, h + 2), (r + 34, h + 14), (r * 0.95, h + 40), (r * 0.62, h + 80), (r * 0.25, h + 108), (14, h + 116)],
            tuple(base), iron(), segs=28, close_top=True)
    B.lathe(met, [(16, h + 114), (22, h + 138), (9, h + 150), (15, h + 160), (2, h + 186)], tuple(base), iron(), segs=10,
            close_top=True)
    tr = np.linspace(0, 2 * math.pi, 17)
    top = base + UP * (h + 186)
    loop = top + UP * 22 + np.stack([np.cos(tr) * 22, np.zeros_like(tr), np.sin(tr) * 22], -1)
    B.tube(met, loop, 5, iron(), sides=5, cap=False, rng=rng)
    for k in range(4):                                         # scroll brackets under the floor
        a = a0 + math.pi / 4 + k * math.pi / 2
        d = np.array([math.cos(a), math.sin(a), 0.0])
        sc = B.smooth_path(np.array([base + d * (r + 12) + UP * 8, base + d * (r + 46) - UP * 26, base + d * (r + 26) - UP * 66,
                                     base + d * (r - 10) - UP * 62, base + d * (r * 0.55) - UP * 78]), 4)
        B.tube(met, sc, 7, iron(), sides=5, rng=rng)
    seat = base + UP * 24                                      # the stone's seat: a cup on claws, empty
    B.lathe(met, [(18, 0), (44, 22), (60, 54), (56, 60)], tuple(seat), iron(), segs=16)
    B.lathe(mb("stone", piece), [(52, 56), (38, 30), (6, 8)], tuple(seat), B.hexc("#18161a"), segs=16)
    for k in range(4):
        a = a0 + math.pi / 4 + k * math.pi / 2 + rng.normal(0, 0.15)
        d = np.array([math.cos(a), math.sin(a), 0.0])
        splay = rng.uniform(0.6, 1.4)
        claw = B.smooth_path(np.array([seat + d * 56 + UP * 56, seat + d * (66 + 30 * splay) + UP * 92,
                                       seat + d * (70 + 70 * splay) + UP * (112 - 20 * splay)]), 4)
        B.tube(met, claw, np.linspace(9, 3, len(claw)), iron(), sides=5, rng=rng)
    return top + UP * 44


def pump(B, mb, rng, foot, ground, *, facing_deg=-90.0, height=400.0, piece=0):
    """A village hand pump, its spout toward ``facing_deg`` (local -y): a shallow basin of dressed stones round dark water, a
    square timber post of four boards with an iron head and cap, a spout curving down over the basin, an iron handle
    out to one side (local +x), a bucket on the basin's rim. Everything within about 140 of ``foot``."""
    g = float(ground(*foot))
    fr = door_frame(foot, facing_deg, g)
    met, w = mb("metal", piece), mb("wood", piece)
    bc = fr.p((0, -40, 0))
    stone_ring(B, mb, rng, bc, 56, 96, -6, 44, n=7, piece=piece, gap=8.0, bevel=8.0, jitter=(3.0, 0.03))
    t = np.linspace(0, 2 * math.pi, 18, endpoint=False)
    disc = np.vstack([bc + np.stack([np.cos(t) * 58, np.sin(t) * 58, np.full(len(t), 26.0)], -1), [bc + UP * 26]])
    mb("water", piece).add(disc, (1, 1, 1), tris=[(i, (i + 1) % len(t), len(t)) for i in range(len(t))])
    pc = fr.p((0, 34, 0))
    box(mb("stone", piece), pc + UP * height / 2, (78, 78, height), B.hexc("#2a1c16"), R=fr.R)
    for f in range(4):                                         # four boards round it, a little proud and uneven
        ang = f * math.pi / 2
        o = fr.d((math.cos(ang - math.pi / 2), math.sin(ang - math.pi / 2), 0.0))
        al = fr.d((math.cos(ang), math.sin(ang), 0.0))
        B.planks(w, pc + o * 42 - al * 46 + UP * (height / 2), al, UP, 92, height + rng.uniform(-8, 6), 12,
                 pick_one(B, rng, WOOD_PLANK + WOOD_GREY[:2], 0.08), rng=rng)
    box(w, pc + UP * (height + 10), (112, 112, 22), pick_one(B, rng, WOOD_DARK, 0.06), R=fr.R)
    head = pc + UP * (height + 20)
    B.lathe(met, [(44, 0), (48, 18), (44, 86), (52, 96), (30, 118), (8, 126)], tuple(head), pick_one(B, rng, IRON, 0.05), segs=12,
            close_top=True)
    spout = B.smooth_path(np.array([head + fr.d((0, -30, 0)) + UP * 58, head + fr.d((0, -92, 0)) + UP * 50,
                                    head + fr.d((0, -128, 0)) + UP * 22, head + fr.d((0, -136, 0)) - UP * 18]), 4)
    B.tube(met, spout, np.linspace(15, 12, len(spout)), pick_one(B, rng, IRON, 0.05), sides=8, rng=rng)
    piv = head + fr.d((36, 0, 0)) + UP * 104
    handle = B.smooth_path(np.array([piv - fr.d((20, 0, 0)), piv + fr.d((60, 0, 0)) + UP * 46, piv + fr.d((150, -10, 0)) + UP * 40,
                                     piv + fr.d((196, -16, 0)) + UP * 6]), 4)
    B.tube(met, handle, np.linspace(11, 8, len(handle)), pick_one(B, rng, IRON, 0.05), sides=6, rng=rng)
    B.blobs(met, [handle[-1]], (16, 16, 16), B.hexc("#4a4448"), rng, lump=0.05)
    barrel(B, mb, rng, fr.p((92, -64, 0)), r=42.0, h=84.0, piece=piece, lid=False)
    return pc


def stall(B, mb, rng, centre, facing_deg, ground, *, width=620.0, depth=260.0, counter=290.0, front=640.0, back=800.0,
          stripes=("#a8483a", "#ded2b8"), piece=0):
    """A market stall shut up: its front (local -y) a counter of upright boards under a top board, the shutters down above
    it and barred; four posts; a striped cloth awning from the back posts down over the front, sagging between the posts,
    its front edge cut in scallops; crates and a sack beside it."""
    g = float(ground(*centre))
    fr = door_frame(centre, facing_deg, g)
    w, hw, hd = mb("wood", piece), width / 2, depth / 2
    box(mb("stone", piece), fr.p((0, 0, counter / 2)), (width - 20, depth - 20, counter), B.hexc("#2a1c16"), R=fr.R)
    xs = np.arange(-hw + 30, hw - 10, 58)
    B.planks(w, fr.p(np.stack([xs, np.full(len(xs), -hd - 6), np.full(len(xs), 0.0)], -1)), fr.d(UP), fr.d((1, 0, 0)),
             counter + rng.uniform(-10, 6, len(xs)), 54, 14, B.pick(rng, WOOD_PLANK, len(xs), 0.08), rng=rng)
    for sx in (-1, 1):                                         # the sides
        ys = np.arange(-hd + 30, hd - 10, 60)
        B.planks(w, fr.p(np.stack([np.full(len(ys), sx * (hw + 6)), ys, np.zeros(len(ys))], -1)), fr.d(UP), fr.d((0, 1, 0)),
                 counter, 56, 14, B.pick(rng, WOOD_GREY + WOOD_PLANK[:2], len(ys), 0.08), rng=rng)
    B.planks(w, fr.p((-hw - 26, -hd - 30, counter + 6)), fr.d((1, 0, 0)), fr.d((0, 1, 0)), width + 52, depth * 0.42, 18,
             pick_one(B, rng, WOOD_GREY, 0.06), rng=rng)                         # the counter's top board
    sh = counter + 24                                          # the shutters: boards from the counter up to the awning
    xs = np.arange(-hw + 34, hw - 10, 64)
    B.planks(w, fr.p(np.stack([xs, np.full(len(xs), -hd + 40), np.full(len(xs), sh)], -1)), fr.d(UP), fr.d((1, 0, 0)),
             front - sh - 30 + rng.uniform(-6, 6, len(xs)), 60, 12, B.pick(rng, WOOD_GREY + WOOD_PLANK[2:4], len(xs), 0.08), rng=rng)
    for hb in (sh + 70, front - 110):
        B.planks(w, fr.p((-hw, -hd + 30, hb)), fr.d((1, 0, 0)), fr.d(UP), width, 40, 14, pick_one(B, rng, WOOD_DARK, 0.06), rng=rng)
    B.blobs(mb("metal", piece), [fr.p((0, -hd + 16, sh + 70))], (18, 10, 22), B.hexc("#3a3a40"), rng, lump=0.05)   # a padlock
    tops = {}
    for sx in (-1, 1):
        for sy, top in ((-1, front), (1, back)):
            p = fr.p((sx * (hw + 20), sy * (hd + 20), -20))
            B.tube(w, [p, p + UP * (top + 34)], [20, 17], pick_one(B, rng, WOOD_DARK + ["#6a4e3c"], 0.08), sides=7, rng=rng)
            tops[(sx, sy)] = p + UP * top
    k = 9                                                      # the awning, in stripes, sagging between the posts
    for i in range(k):
        f0, f1 = i / k, (i + 1) / k
        cols = []
        quads, V = [], []
        for j, fy in enumerate(np.linspace(0, 1, 6)):
            for f in (f0, f1):
                back_p = tops[(-1, 1)] * (1 - f) + tops[(1, 1)] * f
                front_p = tops[(-1, -1)] * (1 - f) + tops[(1, -1)] * f
                p = back_p * (1 - fy) + front_p * fy + fr.d((0, -60 * fy, 0)) - UP * 38 * math.sin(math.pi * f) * (0.4 + fy)
                V.append(p)
        V = np.array(V)
        for j in range(5):
            quads.append((j * 2, j * 2 + 1, j * 2 + 3, j * 2 + 2))
        col = B.hexc(stripes[i % 2]) * rng.uniform(0.92, 1.04)
        mb("cloth", piece).add(V, col, quads=quads)
        fm = (f0 + f1) / 2                                     # its scallop
        edge = V[-2:]
        mid = (edge[0] + edge[1]) / 2 - UP * 46
        mb("cloth", piece).add(np.vstack([edge, [mid]]), col * 0.96, tris=[(0, 1, 2)])
    for (dx, dy, s, yaw) in ((hw + 140, -40, 120.0, 0.3), (hw + 120, 110, 110.0, -0.2)):
        crate(B, mb, rng, fr.p((dx, dy, 0)), s, yaw=math.radians(facing_deg) + yaw, piece=piece)
    crate(B, mb, rng, fr.p((hw + 135, 30, 120)), 90.0, yaw=math.radians(facing_deg) + 0.6, piece=piece)
    c = fr.p((-hw - 120, -30, 50))
    B.blobs(mb("cloth", piece), [c], (56, 46, 62), B.hexc("#b89a6a"), rng, lump=0.12)
    B.blobs(mb("cloth", piece), [c + UP * 62], (26, 24, 20), B.hexc("#a88a5a"), rng, lump=0.12)


def eave(B, mb, rng, centre, r0, r1, z0, z1, *, piece=0, fringe=(170.0, 290.0), rafters=26, front=0.0):
    """A thatched eave round a drum: a hat's brim with no crown, sloping from radius ``r0`` at height ``z0`` down to ``r1``
    at ``z1`` (``centre`` = (x, n, up) of the drum's axis at the ground), in tiers of strips laid outermost first so the
    inner tiers lie on top, a ragged fringe over its edge, rafter ends under it and a dark underside. For a building whose
    upper storey stands back from its lower one (the Lantern Inn). ``front`` shortens the fringe toward local -y (the door's side,
    south: 0 = all round alike) by that fraction, as a hat's ``fringe_front`` does."""
    pick, hexc, unit = B.pick, B.hexc, B.unit
    c = np.asarray(centre, float)
    slope = (z1 - z0) / (r1 - r0)

    def surf(rho, th):
        f = np.clip((rho - r0) / (r1 - r0), 0, 1.3)
        return z0 + slope * (rho - r0) + (14 * np.sin(3 * th + 0.6) + 9 * np.sin(5 * th + 2.0)) * f ** 1.5

    def edge(th):
        return r1 + 22 * np.sin(2 * th + 1.0) + 12 * np.sin(7 * th)
    th = np.linspace(0, 2 * math.pi, 72, endpoint=False)
    fr = np.linspace(0, 1, 4)
    RHO = r0 + (edge(th)[None, :] - r0) * fr[:, None]
    TH = np.broadcast_to(th, RHO.shape)
    v = np.stack([RHO * np.cos(TH), RHO * np.sin(TH), surf(RHO, TH) - 12], -1).reshape(-1, 3) + c
    A_ = len(th)
    q = [(k * A_ + j, k * A_ + (j + 1) % A_, (k + 1) * A_ + (j + 1) % A_, (k + 1) * A_ + j) for k in range(len(fr) - 1) for j in range(A_)]
    mb("stone", piece).add(v, hexc("#4a2e28"), quads=q, smooth=True)
    w = mb("wood", piece)
    for a in np.linspace(0, 2 * math.pi, rafters, endpoint=False) + 0.1:
        ra, rb = r0 + 20.0, float(edge(a)) - 24
        pts = np.array([(math.cos(a) * r, math.sin(a) * r, float(surf(r, a)) - 30) for r in (ra, (ra + rb) / 2, rb)]) + c
        B.tube(w, pts, [22, 20, 17], pick(rng, WOOD_DARK, 1)[0], sides=6, rng=rng)
    tiers = np.arange(r1 - 70.0, r0 + 10.0, -70.0)
    for ti, rho0 in enumerate(tiers):
        cnt = int(2 * math.pi * rho0 / 28)
        a = np.linspace(0, 2 * math.pi, cnt, endpoint=False) + rng.uniform(-0.04, 0.04, cnt)
        lift = 8 + 6 * ti + rng.uniform(0, 8, cnt)
        p0 = np.stack([rho0 * np.cos(a), rho0 * np.sin(a), surf(rho0, a) + lift], -1)
        p1 = np.stack([(rho0 + 60) * np.cos(a), (rho0 + 60) * np.sin(a), surf(rho0 + 60, a) + lift], -1)
        Ld = unit(p1 - p0)
        tg = np.stack([-np.sin(a), np.cos(a), np.zeros(cnt)], -1)
        yaw = rng.normal(0, 0.2, cnt)[:, None]
        Ld2 = unit(Ld * np.cos(yaw) + tg * np.sin(yaw))
        Wd = np.cross(np.cross(Ld2, tg), Ld2)
        Wd = np.where((Wd * tg).sum(-1, keepdims=True) < 0, -Wd, Wd)
        if ti == 0:
            ln, bend = rng.uniform(*fringe, cnt) * (1 - front * np.clip(-np.sin(a), 0, 1)), rng.uniform(-0.2, -0.03, cnt)
        else:
            ln, bend = rng.uniform(150, 250, cnt), rng.uniform(-0.07, 0.06, cnt)
        col = pick(rng, WOOD_ROOF, cnt, 0.12)
        col = np.where((rng.uniform(0, 1, cnt) < 0.2)[:, None], pick(rng, WOOD_ROOF_OLD, cnt, 0.08), col)
        B.planks(w, p0 + c, Ld2, Wd, ln, rng.uniform(18, 40, cnt), 8, col, taper=rng.uniform(0.3, 0.85, cnt), bend=bend, segs=2, rng=rng)


def hanging_sign(B, mb, rng, wall, out, *, reach=180.0, drop=70.0, board=(210.0, 150.0), piece=0):
    """An inn's sign: an iron bracket out from ``wall`` (x, n, up) along ``out`` (plan), a scroll under it, a board on two
    rings hanging from its end, framed, a lantern painted on both faces (a dark body, a warm pane). Returns the board's
    centre."""
    wall = np.asarray(wall, float)
    d = np.array([out[0], out[1], 0.0], float)
    d /= np.linalg.norm(d)
    met = mb("metal", piece)
    tip = wall + d * reach
    B.tube(met, [wall, tip], 9, B.hexc("#2e2e34"), sides=6, rng=rng)
    sc = B.smooth_path(np.array([wall - UP * 90, wall + d * 50 - UP * 50, wall + d * 110 - UP * 12, tip - d * 20]), 4)
    B.tube(met, sc, 6, B.hexc("#2e2e34"), sides=5, rng=rng)
    bw, bh = board
    mid = tip - d * (bw / 2 + 12)                              # the board hangs under the bracket's outer part
    for s in (-0.34, 0.34):
        a = mid + d * bw * s
        B.tube(met, [a, a - UP * drop], 4, B.hexc("#3a3a40"), sides=4, rng=rng)
    c = mid - UP * (drop + bh / 2)
    n = np.cross(UP, d)                                        # the board's face looks along n and -n
    B.planks(mb("wood", piece), c - d * bw / 2, d, UP, bw, bh, 16, pick_one(B, rng, ["#8a5a40", "#7a4c36"], 0.05), rng=rng)
    for (p0, L, ln) in ((c - d * bw / 2 + UP * bh / 2, d, bw), (c - d * bw / 2 - UP * bh / 2, d, bw)):
        B.planks(mb("wood", piece), p0, L, n, ln, 14, 22, pick_one(B, rng, WOOD_DARK, 0.05), rng=rng)
    for sgn in (-1, 1):                                        # the painted lantern, on both faces
        f = c + n * sgn * 9
        B.planks(mb("wood", piece), f - d * 26 - UP * 44, UP, d, 88, 52, 2, B.hexc("#2a2224"), rng=rng)
        B.planks(mb("wood", piece), f + n * sgn * 1 - d * 16 - UP * 30, UP, d, 54, 32, 2, B.hexc("#e8b04a"), rng=rng)
        B.planks(mb("wood", piece), f - d * 36 + UP * 44, d, UP, 72, 16, 2, B.hexc("#2a2224"), rng=rng)
    return c


# =========================================================================== interiors (the Lantern Inn; the Elder's House)
# A cut-away round room, staged as the Vivi room and the blockout stage it: the front of the wall sawn to a low stub so
# the camera sees in, the front wall and roof still there for the LIGHT (seen by no camera), the back half of the hat
# roof over the room. Positions are world (east, north, up); ``centre`` is the room's centre on the floor.
OIL_TIN = ["#6e7468", "#5e665c", "#7a786a", "#646a60", "#6a6458"]   # the lamplighters' oil cans: tinned iron, dull
OIL_PAINT = ["#7a3a2e", "#3e5a4a", "#8a6a3a", "#4a5a6a", "#6a4a3a"]  # ... some painted, the paint worn
BRASS = ["#b8943a", "#a8843a", "#c9a24a"]
SOOT = "#2a2420"
GLASS_WARES = ["#3f7a8a", "#4a8a6a", "#2f6a8a", "#6a9a5a", "#8a5a7a", "#b8483a", "#d8b45a", "#5a8a9a"]


def from_south(th):
    """How far round a round wall a bearing (radians, from east) is from its door at the south: 0 there, pi at the back."""
    return np.abs(np.angle(np.exp(1j * (np.asarray(th, float) + math.pi / 2))))


def cut_height(th, wall_h, *, stub=105.0, stub_rag=55.0, low=150.0, rag=70.0):
    """The sawn top edge of a cut-away round wall (the blockout's): a low ragged stub across the front, climbing at the
    sides to the full wall ``wall_h`` round the back. ``th`` = bearings in radians from east."""
    th = np.asarray(th, float)
    a = from_south(th)
    r = 0.5 + 0.5 * np.sin(th * 11.0 + 2.0 * np.cos(th * 7.3))
    t = np.clip((a - 1.0) / 0.5, 0, 1)
    ramp = low + (wall_h - low) * t ** 1.5 + rag * (r - 0.5) * (t < 1)
    return np.where(a < 1.0, stub + stub_rag * r, np.minimum(ramp, wall_h + 12.0))


def cutaway_wall(B, mb, rng, centre, rf, wall_h, door_half, *, front_piece=0, staves=72, inner=WOOD_PLANK, outer=WOOD_PLANK,
                 storey=None, upper=None, openings=(), height=None, thick=44.0):
    """The round wall of a cut-away room: upright boards round the inner face (radius ``rf`` about ``centre``), sawn along
    ``height(th)`` (default ``cut_height``), none across the doorway (``door_half`` either side of south). The boards the
    camera sees from OUTSIDE (the front stub) take ``outer``, the rest ``inner``; those in the front half are
    ``front_piece``. A two-storey wall: above ``storey`` the boards are ``upper`` (a joint between the two). ``openings`` =
    [(bearing deg, half-width, sill, head)]: a window's boards stop at its sill and start again over its head. Returns the
    boards' (bearings, tops)."""
    c = np.asarray(centre, float)
    th = (np.arange(staves) + 0.5) * 2 * math.pi / staves - math.pi / 2
    a = from_south(th)
    keep = a > math.asin(min((door_half + 14) / rf, 1.0))
    th, a = th[keep], a[keep]
    top = (height or (lambda t: cut_height(t, wall_h)))(th) + rng.uniform(-8, 8, len(th))
    rad = np.stack([np.cos(th), np.sin(th), np.zeros(len(th))], -1)
    tg = np.stack([-np.sin(th), np.cos(th), np.zeros(len(th))], -1)
    width = 2 * math.pi * (rf + thick / 2) / staves * rng.uniform(0.9, 0.985, len(th))
    col = np.where((a < 1.27)[:, None], B.pick(rng, outer, len(th), 0.1), B.pick(rng, inner, len(th), 0.09))
    col_up = B.pick(rng, upper or inner, len(th), 0.09)
    spans = []                                               # (lo, hi) runs of each board
    for i, t in enumerate(th):
        cut = [(-20.0, float(top[i]))]
        for (deg, hw, sill, head) in openings:
            if abs(math.degrees(math.atan2(math.sin(t - math.radians(deg)), math.cos(t - math.radians(deg))))) * math.pi / 180 * rf < hw:
                cut = [(lo, min(hi, sill)) for (lo, hi) in cut] + [(head, hi) for (lo, hi) in cut if hi > head]
        spans.append([(lo, hi) for (lo, hi) in cut if hi - lo > 8])
    for i in range(len(th)):
        piece = front_piece if a[i] < math.pi / 2 else 0
        base = c + rad[i] * (rf + thick / 2)
        for (lo, hi) in spans[i]:
            parts = [(lo, hi, col[i])]
            if storey is not None and lo < storey < hi:
                parts = [(lo, storey - 4, col[i]), (storey + 4, hi, col_up[i])]
            elif storey is not None and lo >= storey:
                parts = [(lo, hi, col_up[i])]
            for (l0, l1, cc) in parts:
                B.planks(mb("wood", piece), base + UP * l0, UP, tg[i], l1 - l0, width[i], thick, cc, segs=2, rng=rng)
    return th, top


def cutaway_shell(B, mb_shell, centre, rf, wall_h, door_half, roof, *, arc=(math.radians(-4.0), math.radians(184.0)),
                  holes=(), door_h=430.0, col="#3a2c26", roof_col="#3a2a24"):
    """What the camera does not see but the light does (the Vivi room's): the front of the wall, whole, with the door
    and ``holes`` cut in it, and the front of the roof, so daylight comes in the shape of the door and the windows.
    ``roof`` = the roof's profile [(radius, height), ...] from its eaves up. ``holes`` = [(bearing deg, centre height,
    half-width, half-height)], ellipses on the wall. ``mb_shell`` is ONE batch, built with camera=False."""
    c = np.asarray(centre, float)
    a0, a1 = arc
    ths = np.linspace(a1, a0 + 2 * math.pi, 150)
    hs = np.linspace(0, wall_h, 45)
    r = rf + 24
    v = np.array([[(c[0] + math.cos(t) * r, c[1] + math.sin(t) * r, c[2] + h) for h in hs] for t in ths])
    quads = []
    for i in range(len(ths) - 1):
        tm = (ths[i] + ths[i + 1]) / 2
        x = r * math.cos(tm)
        south = math.sin(tm) < 0
        for j in range(len(hs) - 1):
            hm = (hs[j] + hs[j + 1]) / 2
            door = south and abs(x) < door_half and hm < door_h + 160 * math.cos(min(abs(x) / door_half, 1) * math.pi / 2)
            win = False
            for (deg, hc, hw, hh) in holes:
                da = math.atan2(math.sin(tm - math.radians(deg)), math.cos(tm - math.radians(deg))) * rf
                win |= (da / hw) ** 2 + ((hm - hc) / hh) ** 2 < 1.0
            if not (door or win):
                quads.append((i * len(hs) + j, (i + 1) * len(hs) + j, (i + 1) * len(hs) + j + 1, i * len(hs) + j + 1))
    mb_shell.add(v.reshape(-1, 3), B.hexc(col), quads=quads)
    prof = [(roof[0][0] + 80, roof[0][1] - 24)] + list(roof)
    B.lathe(mb_shell, prof, tuple(c), B.hexc(roof_col), segs=40, arc=(a1, a0 + 2 * math.pi))
    B.lathe(mb_shell, prof[:2], tuple(c), B.hexc(roof_col), segs=40, arc=(a0, a1))


def thatch_inside(B, mb, rng, centre, roof, *, arc=(math.radians(-4.0), math.radians(184.0)), rafters=13, battens=105.0,
                  piece=0, colours=("#5a4034", "#6a4a3a", "#4c362c", "#74523e"), rafter_cols=WOOD_DARK, strips=1.0, top=2100.0):
    """The underside of a thatched hat roof seen from inside (the back half, ``arc``): its dark lining, the rafters, the
    battens the thatch is tied to, and between the battens the straw's ends hanging a little, in bundles. ``roof`` = its
    profile [(radius, height), ...] from the eaves up. ``strips`` scales the straw."""
    c = np.asarray(centre, float)
    a0, a1 = arc
    pr = np.asarray(roof, float)
    B.lathe(mb("stone", piece), [(r, h) for r, h in pr], tuple(c), B.hexc("#1e1612"), segs=40, arc=arc)
    for t in np.linspace(a0 + 0.05, a1 - 0.05, rafters):
        pts = np.array([(c[0] + math.cos(t) * (r - 34), c[1] + math.sin(t) * (r - 34), c[2] + h) for r, h in pr[:4]])
        sp = B.smooth_path(pts, 3)
        B.tube(mb("wood", piece), sp, np.linspace(30, 20, len(sp)), pick_one(B, rng, rafter_cols, 0.08), sides=6, rng=rng)
    for h in np.arange(pr[0, 1] + 70, top, battens):
        r = float(np.interp(h, pr[:, 1], pr[:, 0])) - 22
        a = np.linspace(a0, a1, 44)
        ring = np.stack([c[0] + np.cos(a) * r, c[1] + np.sin(a) * r, np.full(44, c[2] + h)], -1)
        B.tube(mb("wood", piece), ring, 10, pick_one(B, rng, colours, 0.08) * 1.35, sides=5, cap=False, rng=rng)
    # the straw between the battens: bundles laid down the slope, their ends hanging a little below the batten
    for h in np.arange(pr[0, 1] + 40, top - 60, battens):
        r = float(np.interp(h, pr[:, 1], pr[:, 0])) - 14
        r2 = float(np.interp(h + battens, pr[:, 1], pr[:, 0])) - 14
        cnt = int((a1 - a0) * r / 34 * strips)
        a = np.linspace(a0, a1, cnt) + rng.uniform(-0.01, 0.01, cnt)
        p0 = np.stack([c[0] + np.cos(a) * r2, c[1] + np.sin(a) * r2, np.full(cnt, c[2] + h + battens + 10)], -1)
        p1 = np.stack([c[0] + np.cos(a) * r, c[1] + np.sin(a) * r, np.full(cnt, c[2] + h - 26)], -1)
        Ld = unit_rows(p1 - p0)
        tg = np.stack([-np.sin(a), np.cos(a), np.zeros(cnt)], -1)
        ln = np.linalg.norm(p1 - p0, axis=1) + rng.uniform(0, 30, cnt)
        B.planks(mb("thatch", piece), p0, Ld, tg, ln, rng.uniform(26, 44, cnt), 10, B.pick(rng, list(colours), cnt, 0.12),
                 taper=rng.uniform(0.4, 0.8, cnt), bend=rng.uniform(-0.06, 0.02, cnt), segs=2, rng=rng)


def oil_can(B, mb, rng, pos, *, h=120.0, r=40.0, yaw=None, colours=None, piece=0, spout=True, handle=True, mat="metal"):
    """A lamplighter's oil can standing at ``pos`` (x, n, up): a tin body with a sloping shoulder, a screw cap, a long thin
    spout from the shoulder and a wire bail; tinned grey or worn paint, a dent's darker band. Returns its top centre."""
    pos = np.asarray(pos, float)
    yaw = rng.uniform(0, 2 * math.pi) if yaw is None else yaw
    col = pick_one(B, rng, colours or (OIL_TIN if rng.uniform() < 0.65 else OIL_PAINT), 0.08)
    m = mb(mat, piece)
    B.lathe(m, [(r * 0.96, 0), (r, 5), (r, h * 0.7), (r * 0.92, h * 0.8), (r * 0.55, h * 0.92), (r * 0.32, h * 0.95)],
            tuple(pos), np.array([col * 0.7, col, col, col * 1.05, col * 1.1, col]), segs=10, close_top=True)
    B.lathe(m, [(r * 1.02, h * 0.3), (r * 1.02, h * 0.42)], tuple(pos), col * 0.78, segs=10)      # a band (a label, a dent)
    B.lathe(m, [(r * 0.24, h * 0.94), (r * 0.24, h + 10), (r * 0.2, h + 14)], tuple(pos), B.hexc("#3a3a40"), segs=8, close_top=True)
    d = np.array([math.cos(yaw), math.sin(yaw), 0.0])
    if spout:
        s0 = pos + d * r * 0.6 + UP * h * 0.84
        B.tube(m, [s0, s0 + d * r * 0.7 + UP * h * 0.22, s0 + d * r * 1.25 + UP * h * 0.5], [r * 0.13, r * 0.09, r * 0.06],
               col * 0.9, sides=5, rng=rng)
    if handle:
        side = np.cross(UP, d)
        arc_ = [pos + side * r * 0.5 * math.cos(t) + UP * (h * 0.96 + r * 0.55 * math.sin(t)) for t in np.linspace(0, math.pi, 7)]
        B.tube(m, arc_, 2.5, B.hexc("#3a3a40"), sides=4, cap=False, rng=rng)
    return pos + UP * (h + 14)


def oil_lamp(B, mb, rng, pos, *, scale=1.0, piece=0, lit=True, glass="lamp_glass", flame="flame", metal=BRASS):
    """A table oil lamp at ``pos`` (x, n, up): a brass foot and font, a wick collar, a glass chimney -- lit, the chimney a
    warm glow with a flame inside (``glass``/``flame`` = emissive batches); unlit, dark glass. Returns the flame's centre."""
    s = scale
    pos = np.asarray(pos, float)
    br = pick_one(B, rng, metal, 0.05)
    B.lathe(mb("metal", piece), [(38 * s, 0), (40 * s, 6 * s), (16 * s, 20 * s), (14 * s, 44 * s), (36 * s, 60 * s), (40 * s, 82 * s),
                                 (30 * s, 100 * s), (16 * s, 108 * s)], tuple(pos), br, segs=12, close_top=True)
    B.lathe(mb("metal", piece), [(17 * s, 106 * s), (19 * s, 118 * s), (14 * s, 124 * s)], tuple(pos), br * 0.8, segs=10)
    B.lathe(mb(glass if lit else "glass", piece), [(15 * s, 122 * s), (24 * s, 146 * s), (25 * s, 162 * s), (13 * s, 196 * s), (13 * s, 232 * s)],
            tuple(pos), B.hexc("#ffb868") if lit else B.hexc("#3a2c22"), segs=10)
    if lit:
        B.lathe(mb(flame, piece), [(6 * s, 128 * s), (9 * s, 140 * s), (5 * s, 158 * s), (0.5, 176 * s)], tuple(pos),
                B.hexc("#ffe0a0"), segs=8)
    return pos + UP * 150 * s


def shelf_wares(B, mb, rng, p0, along, back, length, *, depth=70.0, piece=0, colours=GLASS_WARES, cans=0.2, gap=0.12):
    """Jars, bottles, boxes and now and then an oil can along a shelf: from ``p0`` (the front edge of the shelf's top, x n up)
    for ``length`` along ``along``; ``back`` points from the shelf's front edge to the wall, ``depth`` the shelf's depth.
    ``gap`` = the share of empty places."""
    p0, along, back = (np.asarray(v, float) for v in (p0, along, back))
    u = 20.0
    while u < length - 30:
        kind = rng.uniform()
        c = p0 + along * u + back * rng.uniform(depth * 0.35, depth * 0.6)
        if kind < gap:
            u += rng.uniform(25, 60)
            continue
        if kind < 0.45:                                       # a bottle: a body, a shoulder, a neck, a cork
            r, h = rng.uniform(13, 22), rng.uniform(55, 95)
            col = pick_one(B, rng, colours, 0.1)
            B.lathe(mb("glass", piece), [(r * 0.9, 0), (r, 6), (r, h * 0.6), (r * 0.45, h * 0.78), (r * 0.36, h * 0.95)], tuple(c + along * r),
                    col, segs=8)
            B.lathe(mb("wood", piece), [(r * 0.38, h * 0.93), (r * 0.36, h * 1.05)], tuple(c + along * r), B.hexc("#a8805a"), segs=6,
                    close_top=True)
            u += 2 * r + rng.uniform(4, 14)
        elif kind < 0.7:                                      # a jar of clay, a lid of cloth tied on
            r, h = rng.uniform(20, 32), rng.uniform(45, 80)
            B.lathe(mb("clay", piece), [(r * 0.7, 0), (r, h * 0.3), (r, h * 0.75), (r * 0.7, h * 0.92), (r * 0.74, h)], tuple(c + along * r),
                    pick_one(B, rng, ["#b5653f", "#a8583a", "#c9b58a", "#8a8a7a", "#6a8a8a"], 0.08), segs=10)
            if rng.uniform() < 0.5:
                B.lathe(mb("cloth", piece), [(r * 0.8, h), (r * 0.82, h + 8), (r * 0.3, h + 14)], tuple(c + along * r),
                        pick_one(B, rng, CLOTH, 0.08), segs=8)
            u += 2 * r + rng.uniform(4, 12)
        elif kind < 0.86 or cans <= 0:                         # a box
            w, d_, h = rng.uniform(40, 70), rng.uniform(34, 50), rng.uniform(30, 60)
            yaw = math.atan2(along[1], along[0]) + rng.normal(0, 0.15)
            box(mb("wood", piece), c + along * w / 2 + UP * h / 2, (w, d_, h), pick_one(B, rng, WOOD_PLANK + CLOTH[:2], 0.1), R=rot("Z", yaw))
            u += w + rng.uniform(4, 12)
        else:
            oil_can(B, mb, rng, c + along * 26, h=rng.uniform(70, 95), r=24, piece=piece)
            u += 60 + rng.uniform(4, 12)


def mat_vc_emit(B, name, strength):
    """Emission in the vertex colour (Cliff Hollow's flames, embers and lamp glass)."""
    m, nt, out = B._mat(name)
    col = B._n(nt, "ShaderNodeAttribute", attribute_name="Col")
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Strength"].default_value = strength
    nt.links.new(col.outputs["Color"], e.inputs["Color"])
    nt.links.new(e.outputs["Emission"], out.inputs["Surface"])
    return m


# --- the Elder's House (31604) ---
# A cut-away round room (the Vivi room's staging, as the blockout stages it): the front of the wall sawn to a low stub so the
# camera sees in, the front wall and roof still there for the LIGHT only, the back half of the hat roof over the room. The
# shell builders follow the Lantern Inn's on master (cutaway_wall, cutaway_shell, thatch_inside), under names of their own so
# the two branches merge without either changing the other's; ``room_wall`` also takes the outside's two tiers of boards (a
# belt between) and round openings. Then the Elder's things: the carved cradle the lamp-stone rests in (the village's
# cared-for counterpart of the Root Chamber's woven bowl, sized for the same stone), bookshelves that follow a round wall, a
# cold hearth, a candle, a heap of maps. Positions are world (east, north, up).
CRADLE_WOOD = ["#8a5a3c", "#966446", "#7e5238", "#9a6a48"]     # carved rootwood, polished by hands: warmer and paler than the room's
VELVET = ["#5a1c26", "#641f2a", "#4e1820"]                     # the cushion: old wine-red velvet
GILT = ["#b8943a", "#a8843a", "#c9a24a"]
BOOK_COLS = ["#5e3028", "#2e424c", "#7a6436", "#3a4a34", "#4a3444", "#9a8e76", "#30303c", "#6a4228", "#a49a84", "#4a3a2a",
             "#545438", "#3e2a22"]                              # old bindings: muted, a few pale vellum spines
PAPER_OLD = ["#e2d6b8", "#d8caa8", "#e8dcc0", "#cfc09c", "#ddd0b0"]
INK = ["#2a2228", "#3a2a26", "#28303a"]
ASH = ["#a8a29a", "#b4aea4", "#9a948c", "#bcb6ac", "#a09a92"]     # pale: ash long cold
CHAR = ["#231e1a", "#2c2520", "#1c1816", "#34291f"]
SOOT_DARK = "#1e1a18"


def _from_door(th):
    """How far round a round wall a bearing (radians, from east) is from its door at the south: 0 there, pi at the back."""
    return np.abs(np.angle(np.exp(1j * (np.asarray(th, float) + math.pi / 2))))


def room_cut(th, wall_h, *, stub=105.0, stub_rag=55.0, low=150.0, rag=70.0):
    """The sawn top edge of a cut-away round wall (the blockout's): a low ragged stub across the front, climbing at the
    sides to the full wall ``wall_h`` round the back. ``th`` = bearings in radians from east."""
    th = np.asarray(th, float)
    a = _from_door(th)
    r = 0.5 + 0.5 * np.sin(th * 11.0 + 2.0 * np.cos(th * 7.3))
    t = np.clip((a - 1.0) / 0.5, 0, 1)
    ramp = low + (wall_h - low) * t ** 1.5 + rag * (r - 0.5) * (t < 1)
    return np.where(a < 1.0, stub + stub_rag * r, np.minimum(ramp, wall_h + 12.0))


def room_wall(B, mb, rng, centre, rf, wall_h, door_half, *, front_piece=0, staves=72, lower=WOOD_PLANK, upper=WOOD_GREY,
              outer=WOOD_PLANK, belt=None, openings=(), height=None, thick=44.0):
    """The round wall of a cut-away room: upright boards round the inner face (radius ``rf`` about ``centre``), sawn along
    ``height(th)`` (default ``room_cut``), none across the doorway (``door_half`` either side of south). As the village's
    huts are outside (``house``): ``lower`` boards up to ``belt``, ``upper`` boards above it; the boards the camera sees
    from OUTSIDE (the front stub) take ``outer``; those in the front half are ``front_piece``. ``openings`` = [(bearing
    deg, centre height, half-width, half-height)]: an ellipse (a round window when the two halves are equal) the boards
    stop round. Returns the boards' (bearings, tops)."""
    c = np.asarray(centre, float)
    th = (np.arange(staves) + 0.5) * 2 * math.pi / staves - math.pi / 2
    a = _from_door(th)
    keep = a > math.asin(min((door_half + 14) / rf, 1.0))
    th, a = th[keep], a[keep]
    top = (height or (lambda t: room_cut(t, wall_h)))(th) + rng.uniform(-8, 8, len(th))
    rad = np.stack([np.cos(th), np.sin(th), np.zeros(len(th))], -1)
    tg = np.stack([-np.sin(th), np.cos(th), np.zeros(len(th))], -1)
    width = 2 * math.pi * (rf + thick / 2) / staves * rng.uniform(0.9, 0.985, len(th))
    col_lo = np.where((a < 1.27)[:, None], B.pick(rng, outer, len(th), 0.1), B.pick(rng, lower, len(th), 0.09))
    col_up = B.pick(rng, upper, len(th), 0.09)
    for i, t in enumerate(th):
        spans = [(-20.0, float(top[i]))]
        for (deg, hc, hw, hh) in openings:
            dx = math.atan2(math.sin(t - math.radians(deg)), math.cos(t - math.radians(deg))) * rf
            if abs(dx) >= hw:
                continue
            k = hh * math.sqrt(max(1.0 - (dx / hw) ** 2, 0.0))
            cut = []
            for (lo, hi) in spans:
                if hi <= hc - k or lo >= hc + k:
                    cut.append((lo, hi))
                    continue
                if lo < hc - k:
                    cut.append((lo, hc - k))
                if hi > hc + k:
                    cut.append((hc + k, hi))
            spans = cut
        piece = front_piece if a[i] < math.pi / 2 else 0
        base = c + rad[i] * (rf + thick / 2)
        for (lo, hi) in spans:
            parts = [(lo, hi, col_lo[i])]
            if belt is not None and lo < belt < hi:
                parts = [(lo, belt - 4, col_lo[i]), (belt + 4, hi, col_up[i])]
            elif belt is not None and lo >= belt:
                parts = [(lo, hi, col_up[i])]
            for (l0, l1, cc) in parts:
                if l1 - l0 > 6:
                    B.planks(mb("wood", piece), base + UP * l0, UP, tg[i], l1 - l0, width[i], thick, cc, segs=2, rng=rng)
    return th, top


def room_shell(B, mb_shell, centre, rf, wall_h, door_half, roof, *, arc=(math.radians(-4.0), math.radians(184.0)),
               holes=(), door_h=430.0, col="#3a2c26", roof_col="#3a2a24"):
    """What the camera does not see but the light does (the Vivi room's): the front of the wall, whole, with the door
    and ``holes`` cut in it, and the front of the roof, so daylight comes in the shape of the door and the windows.
    ``roof`` = the roof's profile [(radius, height), ...] from its eaves up. ``holes`` = [(bearing deg, centre height,
    half-width, half-height)], ellipses on the wall. ``mb_shell`` is ONE batch, built with camera=False."""
    c = np.asarray(centre, float)
    a0, a1 = arc
    ths = np.linspace(a1, a0 + 2 * math.pi, 150)
    hs = np.linspace(0, wall_h, 45)
    r = rf + 24
    v = np.array([[(c[0] + math.cos(t) * r, c[1] + math.sin(t) * r, c[2] + h) for h in hs] for t in ths])
    quads = []
    for i in range(len(ths) - 1):
        tm = (ths[i] + ths[i + 1]) / 2
        x = r * math.cos(tm)
        south = math.sin(tm) < 0
        for j in range(len(hs) - 1):
            hm = (hs[j] + hs[j + 1]) / 2
            door = south and abs(x) < door_half and hm < door_h + 160 * math.cos(min(abs(x) / door_half, 1) * math.pi / 2)
            win = False
            for (deg, hc, hw, hh) in holes:
                da = math.atan2(math.sin(tm - math.radians(deg)), math.cos(tm - math.radians(deg))) * rf
                win |= (da / hw) ** 2 + ((hm - hc) / hh) ** 2 < 1.0
            if not (door or win):
                quads.append((i * len(hs) + j, (i + 1) * len(hs) + j, (i + 1) * len(hs) + j + 1, i * len(hs) + j + 1))
    mb_shell.add(v.reshape(-1, 3), B.hexc(col), quads=quads)
    prof = [(roof[0][0] + 80, roof[0][1] - 24)] + list(roof)
    B.lathe(mb_shell, prof, tuple(c), B.hexc(roof_col), segs=40, arc=(a1, a0 + 2 * math.pi))
    B.lathe(mb_shell, prof[:2], tuple(c), B.hexc(roof_col), segs=40, arc=(a0, a1))


def roof_inside(B, mb, rng, centre, roof, *, arc=(math.radians(-4.0), math.radians(184.0)), rafters=13, battens=105.0,
                piece=0, colours=("#5a4034", "#6a4a3a", "#4c362c", "#74523e"), rafter_cols=WOOD_DARK, strips=1.0, top=2100.0):
    """The underside of a thatched hat roof seen from inside (the back half, ``arc``): its dark lining, the rafters, the
    battens the thatch is tied to, and between the battens the straw's ends hanging a little, in bundles. ``roof`` = its
    profile [(radius, height), ...] from the eaves up. ``strips`` scales the straw."""
    c = np.asarray(centre, float)
    a0, a1 = arc
    pr = np.asarray(roof, float)
    B.lathe(mb("stone", piece), [(r, h) for r, h in pr], tuple(c), B.hexc("#1e1612"), segs=40, arc=arc)
    for t in np.linspace(a0 + 0.05, a1 - 0.05, rafters):
        pts = np.array([(c[0] + math.cos(t) * (r - 34), c[1] + math.sin(t) * (r - 34), c[2] + h) for r, h in pr[:4]])
        sp = B.smooth_path(pts, 3)
        B.tube(mb("wood", piece), sp, np.linspace(30, 20, len(sp)), pick_one(B, rng, rafter_cols, 0.08), sides=6, rng=rng)
    for h in np.arange(pr[0, 1] + 70, top, battens):
        r = float(np.interp(h, pr[:, 1], pr[:, 0])) - 22
        a = np.linspace(a0, a1, 44)
        ring = np.stack([c[0] + np.cos(a) * r, c[1] + np.sin(a) * r, np.full(44, c[2] + h)], -1)
        B.tube(mb("wood", piece), ring, 10, pick_one(B, rng, colours, 0.08) * 1.35, sides=5, cap=False, rng=rng)
    for h in np.arange(pr[0, 1] + 40, top - 60, battens):
        r = float(np.interp(h, pr[:, 1], pr[:, 0])) - 14
        r2 = float(np.interp(h + battens, pr[:, 1], pr[:, 0])) - 14
        cnt = int((a1 - a0) * r / 34 * strips)
        a = np.linspace(a0, a1, cnt) + rng.uniform(-0.01, 0.01, cnt)
        p0 = np.stack([c[0] + np.cos(a) * r2, c[1] + np.sin(a) * r2, np.full(cnt, c[2] + h + battens + 10)], -1)
        p1 = np.stack([c[0] + np.cos(a) * r, c[1] + np.sin(a) * r, np.full(cnt, c[2] + h - 26)], -1)
        Ld = unit_rows(p1 - p0)
        tg = np.stack([-np.sin(a), np.cos(a), np.zeros(cnt)], -1)
        ln = np.linalg.norm(p1 - p0, axis=1) + rng.uniform(0, 30, cnt)
        B.planks(mb("thatch", piece), p0, Ld, tg, ln, rng.uniform(26, 44, cnt), 10, B.pick(rng, list(colours), cnt, 0.12),
                 taper=rng.uniform(0.4, 0.8, cnt), bend=rng.uniform(-0.06, 0.02, cnt), segs=2, rng=rng)


def carved_cradle(B, mb, rng, foot, *, stone_r=200.0, rim_r=148.0, rim_h=430.0, sink=70.0,
                  fingers=(0.0, 22.0, 44.0, 66.0, 114.0, 136.0, 158.0, 180.0), curl=(40.0, 50.0), tassels=(-62.0, -118.0), piece=0,
                  wood=CRADLE_WOOD, velvet=VELVET, gilt=GILT):
    """The cradle the lamp-stone rests in, carved: the village's cared-for counterpart of the Root Chamber's throne (its
    woven bowl, the fingers curling up round the stone, the twisted stem). A turned foot with carved root-toes; three roots
    twisted into a stem, gilt bands round it; a turned bowl with roots carved twining up its outside (the throne's bowl is
    roots woven), its rim a carved braid (the throne's coiled rim, cut in wood), blackened inside where the warm stone
    sat; in its bottom the stone's pad, old velvet in the shape of its underside, worn paler in the middle, a gold cord
    round its rolled edge; tassels tied to the rim; and the fingers, a claw closed round a ball that is not there: rising
    from the rim, following the stone out and up past its middle in two knuckled joints with gilt bands, curling in over
    it, a gilt talon at each tip pointing at where it was (``fingers`` = their bearings, ``curl`` = how far up past the
    stone's middle their tips reach, degrees). Keep them to the sides as the camera sees it, in two cupped hands: one in
    front of the stone's face read as a tusk on the throne, and with the stone gone one behind it stands in the empty
    space like a stake. And none nearer the camera than the foot: a walker can stand beside the bowl a little in
    front of the foot (the piece's depth), and a finger reaching forward past him would be drawn under him. Sized for a
    stone of ``stone_r`` (the
    lair's is 200) sitting ``sink`` deep under the rim. Batches: 'carved' (the wood), 'velvet', 'metal' (the gilt).
    ``foot`` = (x, n, floor up). Returns the empty stone's centre."""
    f = np.asarray(foot, float)
    cw = mb("carved", piece)

    def W(j=0.06):
        return pick_one(B, rng, wood, j)

    def G():
        return pick_one(B, rng, gilt, 0.05)
    Hc = rim_h - sink + stone_r                                   # where the stone's centre was: it sat deep, ``sink`` under the rim
    # the foot: a turned base, and carved root-toes spreading from the stem onto it
    B.lathe(cw, [(108, 0), (112, 12), (104, 28), (84, 48), (66, 70)], tuple(f), W() * 0.8, segs=24, close_top=True)
    for k in range(5):
        a = 2 * math.pi * k / 5 + 0.3
        d = np.array([math.cos(a), math.sin(a), 0.0])
        pts = B.smooth_path(np.array([f + d * 40 + UP * 150, f + d * 72 + UP * 80, f + d * 98 + UP * 34, f + d * 114 + UP * 8]), 3)
        B.tube(cw, pts, np.linspace(26, 10, len(pts)), W(), sides=8, rng=rng)
    # the stem: three roots twisted together from the foot up to the bowl, gilt bands round it
    z0, z1 = 60.0, rim_h - 150.0
    for k in range(3):
        a0 = 2 * math.pi * k / 3
        t = np.linspace(0, 1, 12)
        a = a0 + t * 2.4
        rr = 34 + 5 * np.sin(math.pi * t)
        pts = np.stack([f[0] + np.cos(a) * rr, f[1] + np.sin(a) * rr, f[2] + z0 + (z1 - z0) * t], -1)
        B.tube(cw, pts, np.linspace(30, 26, len(pts)), W(), sides=9, rng=rng)
    for hb in (z0 + 70.0, z1 - 40.0):
        B.lathe(mb("metal", piece), [(66, hb - 9), (69, hb), (66, hb + 9)], tuple(f), G(), segs=18)
    # the bowl, turned: its outside, and its inside blackened by the warm stone
    out = [(50, z1 - 10), (96, z1 + 14), (128, z1 + 48), (rim_r + 6, z1 + 96), (rim_r + 10, rim_h - 26), (rim_r + 4, rim_h)]
    B.lathe(cw, out, tuple(f), np.array([W() * 0.9 for _ in out]), segs=28)
    def under(p):                                                 # the stone's underside over radius p
        return Hc - math.sqrt(max(stone_r ** 2 - p ** 2, 0.0))
    inner = [(rim_r - 4, rim_h)] + [(float(p), under(p) - 3) for p in np.linspace(rim_r - 12, 30, 7)] + [(0.5, under(0) - 3)]
    scorch = np.array([B.hexc(h) for h in ("#5a3a2a", "#4a2e22", "#3a2218", "#2e1a12", "#24140e", "#1e120c", "#1a100a", "#180e0a",
                                           "#180e0a")])
    B.lathe(cw, inner, tuple(f), scorch, segs=28)
    t = np.linspace(0, 2 * math.pi, 73)
    rim = np.stack([f[0] + np.cos(t) * (rim_r + 2), f[1] + np.sin(t) * (rim_r + 2), np.full(73, f[2] + rim_h + 4)], -1)
    B.rope(cw, rim, 20, W() * 0.95, turns_per_100=1.1, strands=3, rng=rng)        # the rim: a braid cut in the wood
    hb = z1 + 72                                                  # a gilt band and studs round the bowl's belly
    rb = float(np.interp(hb, [p[1] for p in out], [p[0] for p in out]))
    B.lathe(mb("metal", piece), [(rb + 2, hb - 8), (rb + 4, hb), (rb + 2, hb + 8)], tuple(f), G(), segs=28)
    a = np.linspace(0, 2 * math.pi, 18, endpoint=False)
    B.blobs(mb("metal", piece), np.stack([f[0] + np.cos(a) * (rb + 6), f[1] + np.sin(a) * (rb + 6), np.full(18, f[2] + hb)], -1),
            (7, 7, 7), G(), rng, lump=0.05, rings=3, segs=6)
    # carved roots twining up the bowl's outside from the stem to the rim (the throne's bowl is roots woven; this one is
    # roots carved)
    hs = np.linspace(z1 - 6, rim_h - 6, 10)
    rs = np.interp(hs, [p[1] for p in out], [p[0] for p in out]) + 8
    for k in range(10):
        ang = 2 * math.pi * k / 10 + np.linspace(0, 0.9, len(hs))
        pts = np.stack([f[0] + np.cos(ang) * rs, f[1] + np.sin(ang) * rs, f[2] + hs], -1)
        B.tube(cw, pts, np.linspace(12, 17, len(hs)), W() * 1.06, sides=7, rng=rng)
    # in the bottom of the blackened bowl, the stone's pad: old velvet in the shape of its underside, worn paler in the
    # middle, a rolled edge under a gold cord; two tassels on cords tied to the rim, hung over its front
    pad = 110.0
    rho = np.linspace(0.5, pad, 7)
    prof = [(float(p), under(p) + 3) for p in rho] + [(pad + 6, under(pad + 6) + 12), (pad + 12, under(pad + 12) + 4)]
    vc = pick_one(B, rng, velvet, 0.04)
    cols = np.array([vc * (1.3 - 0.45 * i / 6) for i in range(7)] + [vc * 0.8, vc * 0.6])
    B.lathe(mb("velvet", piece), prof, tuple(f), cols, segs=32)
    t = np.linspace(0, 2 * math.pi, 49)
    cord = np.stack([f[0] + np.cos(t) * (pad + 6), f[1] + np.sin(t) * (pad + 6), np.full(49, f[2] + under(pad + 6) + 14)], -1)
    B.rope(mb("metal", piece), cord, 4, G(), turns_per_100=3.0, strands=2, rng=rng)
    for deg in tassels:
        d = np.array([math.cos(math.radians(deg)), math.sin(math.radians(deg)), 0.0])
        q0 = f + d * (rim_r + 14) + UP * (rim_h + 2)
        q1 = f + d * (rim_r + 26) + UP * (rim_h - 10)
        q2 = f + d * (rim_r + 28) + UP * (rim_h - 50)
        B.tube(mb("metal", piece), B.smooth_path(np.array([q0, q1, q2]), 3), 3.5, G(), sides=4, rng=rng)
        B.lathe(mb("metal", piece), [(5, -4), (11, -16), (14, -44), (9, -60)], tuple(q2), G(), segs=8, close_top=True)
    # the fingers: a claw closed round a ball that is not there. Each rises from the rim, follows the stone out and up past
    # its middle in two knuckled joints and curls in over it, a gilt talon at its tip pointing at where the stone was
    Rg = stone_r + 18.0
    el0 = math.asin(float(np.clip((rim_h + 6 - Hc) / Rg, -1, 1)))
    for deg in fingers:
        b = math.radians(deg + rng.uniform(-3, 3))
        el1 = math.radians(rng.uniform(*curl))
        t = np.linspace(0, 1, 11)
        el = el0 + (el1 - el0) * t
        bb = b + math.radians(rng.uniform(-5, 5)) * t
        knuck = 10 * (np.exp(-((t - 0.38) / 0.08) ** 2) + np.exp(-((t - 0.7) / 0.08) ** 2))
        rr = Rg + 4 * np.sin(math.pi * t) + knuck - 40 * np.clip((t - 0.78) / 0.22, 0, 1) ** 2      # the tip curls in
        pts = np.stack([f[0] + np.cos(bb) * np.cos(el) * rr, f[1] + np.sin(bb) * np.cos(el) * rr, f[2] + Hc + np.sin(el) * rr], -1)
        c0 = W()
        cols = np.array([c0 * (1.0 - 0.3 * float(s) ** 2) for s in t])   # darker toward the tip: the stone's warmth
        B.tube(cw, pts, 22 - 10 * t + 6 * knuck / 10, cols, sides=9, rng=rng)
        tipd = unit_rows(np.array([f + UP * Hc - pts[-1]]))[0]
        B.tube(mb("metal", piece), [pts[-2] + (pts[-1] - pts[-2]) * 0.5, pts[-1], pts[-1] + tipd * 26], [12, 10, 2], G(), sides=7, rng=rng)
        for kn in (0.38, 0.7):                                   # a gilt band at each knuckle
            q = pts[int(round(kn * (len(pts) - 1)))]
            tq = B.unit(pts[min(int(round(kn * (len(pts) - 1))) + 1, len(pts) - 1)] - q)
            e1 = B.unit(np.cross(tq, UP))
            e2 = np.cross(tq, e1)
            ring = [q + (math.cos(s) * e1 + math.sin(s) * e2) * 22 for s in np.linspace(0, 2 * math.pi, 11)]
            B.tube(mb("metal", piece), ring, 3, G(), sides=4, cap=False, rng=rng)
    return f + UP * Hc


def round_bookcase(B, mb, rng, centre, a0, a1, r_wall, depth, height, levels, *, piece=0, seg_deg=8.0, books=BOOK_COLS, fill=0.84,
                   frame=WOOD_DARK, shelf=None):
    """Bookshelves standing round a round wall from bearing ``a0`` to ``a1`` (degrees about ``centre``): straight bays a
    few degrees wide, each a back board, uprights at its ends and a shelf at each of ``levels`` (heights), ``depth`` deep
    from the wall's face ``r_wall`` inward. On every shelf but the top one: runs of books of uneven height, now and then one
    leaning, a stack lying flat, a jar, a gap (``fill`` = the share of the shelf that is full). Batches: 'wood', 'cloth'
    (the bindings), 'clay'."""
    c = np.asarray(centre, float)
    shelf = shelf or ["#6a4632", "#5e3e2c", "#744c36", "#63402f"]
    nseg = max(1, int(round((a1 - a0) / seg_deg)))
    rm = r_wall - 14 - depth / 2
    for k in range(nseg):
        s0, s1 = a0 + (a1 - a0) * k / nseg, a0 + (a1 - a0) * (k + 1) / nseg
        sm = math.radians((s0 + s1) / 2)
        rd = np.array([math.cos(sm), math.sin(sm), 0.0])
        tg = np.array([-math.sin(sm), math.cos(sm), 0.0])
        ln = math.radians(s1 - s0) * rm
        mid = c + rd * rm
        B.planks(mb("wood", piece), mid + rd * (depth / 2 + 4) - tg * (ln / 2 + 6) + UP * height / 2, tg, UP, ln + 12, height, 14,
                 B.hexc("#3a2820"), rng=rng)                        # the back
        for e in (-1, 1):                                          # the uprights
            B.planks(mb("wood", piece), mid + tg * e * ln / 2, UP, rd, height + 20, depth + 8, 24, pick_one(B, rng, frame, 0.06), rng=rng)
        for lv in levels:
            B.planks(mb("wood", piece), mid - tg * ln / 2 + UP * lv, tg, rd, ln, depth, 22, pick_one(B, rng, shelf, 0.06), rng=rng)
        for lv in levels[:-1]:
            u = -ln / 2 + 18
            while u < ln / 2 - 26:
                q = mid + tg * u + UP * (lv + 11)
                kind = rng.uniform()
                if kind > fill:                                       # a gap
                    u += rng.uniform(30, 80)
                elif kind < 0.08:                                     # a stack lying flat
                    hgt = 0.0
                    for j in range(int(rng.integers(2, 5))):
                        bl, bw, bt = rng.uniform(100, 130), rng.uniform(70, 96), rng.uniform(16, 26)
                        Ld = B.unit(tg * math.cos(rng.normal(0, 0.12)) + rd * math.sin(rng.normal(0, 0.12)))
                        B.planks(mb("cloth", piece), q + tg * 60 + UP * (hgt + bt / 2) - Ld * bl / 2, Ld, np.cross(UP, Ld), bl, bw, bt,
                                 pick_one(B, rng, books, 0.08), rng=rng)
                        hgt += bt
                    u += 140
                elif kind < 0.15:                                     # a jar
                    r = rng.uniform(22, 32)
                    B.lathe(mb("clay", piece), [(r * 0.7, 0), (r, r * 0.6), (r, r * 1.7), (r * 0.5, r * 2.3), (r * 0.56, r * 2.5)],
                            tuple(q + tg * r - rd * 6), pick_one(B, rng, ["#5a6e6e", "#8a4a32", "#6a7250", "#a8987a"], 0.08), segs=10)
                    u += 2 * r + 10
                else:                                                 # a run of books, their spines near the shelf's front
                    for j in range(int(rng.integers(3, 9))):
                        if u > ln / 2 - 26:
                            break
                        bw, bh = rng.uniform(20, 40), rng.uniform(96, 152)
                        lean = rng.normal(0, 0.03) if rng.uniform() < 0.88 else float(rng.choice([-1, 1])) * rng.uniform(0.15, 0.3)
                        Ld = B.unit(UP + tg * lean)
                        dpt = depth - rng.uniform(30, 50)
                        B.planks(mb("cloth", piece), mid + tg * (u + bw / 2) + UP * (lv + 11) - rd * ((depth - dpt) / 2 - 6), Ld, rd, bh, dpt,
                                 bw, pick_one(B, rng, books, 0.09), rng=rng)
                        u += bw + rng.uniform(1, 5) + (abs(lean) * bh * 0.6 if abs(lean) > 0.1 else 0)
                    u += rng.uniform(4, 16)


def cold_hearth(B, mb, rng, centre, rad, *, piece=0, tripod=(0.0, 0.0), tripod_h=380.0, pot_h=150.0, stones=STONE_GREY):
    """A round open hearth gone cold: two courses of fitted stones round a firebox sunk a little, a bed of grey ash in it
    with black char in patches, charred logs fallen in (their ends burnt grey), the iron grate's legs, a tripod over it with
    a pot hung cold on its chain (``tripod`` = its tip's offset from the centre; keep it low if anything stands behind it
    on screen), a poker leaning on the ring. ``centre`` = (x, n, floor up). Batches: 'shrine' (the dressed stones),
    'stone', 'bark', 'metal'. Returns the pot's centre."""
    c = np.asarray(centre, float)
    stone_ring(B, mb, rng, c, rad - 62, rad, -6, 48, n=15, colours=stones, piece=piece, mat="shrine", gap=8.0, bevel=10.0, a0=0.1)
    stone_ring(B, mb, rng, c, rad - 52, rad - 10, 44, 86, n=12, colours=stones, piece=piece, mat="shrine", gap=9.0, bevel=10.0, a0=0.36)
    # the firebox: a dark hollow, sooted stones inside the ring, the ash bed
    B.lathe(mb("stone", piece), [(rad - 60, 80), (rad - 66, 50), (rad - 70, 20)], tuple(c), B.hexc(SOOT_DARK), segs=24)
    B.lathe(mb("stone", piece), [(0.5, 18), (rad - 68, 18)], tuple(c), B.hexc("#1a1614"), segs=24)
    ash = [(0.5, 46), (rad * 0.3, 44), (rad * 0.55, 38), (rad - 70, 24)]
    B.lathe(mb("stone", piece), ash, tuple(c), np.array([pick_one(B, rng, ASH, 0.06) * f for f in (1.0, 0.95, 0.85, 0.6)]), segs=24,
            wobble=0.05, seed=int(rng.integers(1e6)))
    k = 60                                                        # char and clinker on the ash
    a, rr = rng.uniform(0, 2 * math.pi, k), (rad - 76) * np.sqrt(rng.uniform(0, 1, k))
    B.blobs(mb("stone", piece), np.stack([c[0] + np.cos(a) * rr, c[1] + np.sin(a) * rr, c[2] + 44 - rr * 0.12], -1),
            np.stack([rng.uniform(8, 20, k), rng.uniform(6, 16, k), rng.uniform(3, 7, k)], -1), B.pick(rng, CHAR + ASH[:2], k, 0.08), rng,
            lump=0.3, rings=3, segs=5)
    for j in range(4):                                            # charred logs, fallen in; their ends burnt to grey
        ang = rng.uniform(0, math.pi)
        d = np.array([math.cos(ang), math.sin(ang), 0.0])
        off = np.array([rng.normal(0, 22), rng.normal(0, 22), 0.0])
        ln = rng.uniform(110, 170)
        p0 = c + off - d * ln / 2 + UP * (52 + 14 * j)
        p1 = c + off + d * ln / 2 + UP * (46 + 10 * j + rng.uniform(-10, 10))
        ch = pick_one(B, rng, CHAR, 0.06)
        path = B.smooth_path(np.array([p0, (p0 + p1) / 2 + UP * 4, p1]), 3)
        K = len(path)
        cols = np.array([pick_one(B, rng, ASH, 0.05) * 0.8 if i in (0, K - 1) else ch for i in range(K)])
        B.tube(mb("bark", piece), path, np.linspace(22, 16, K), cols, sides=7, rng=rng)
    for ang in (0.5, 2.6, 4.7):                                   # the grate's legs
        B.tube(mb("metal", piece), [c + np.array([math.cos(ang) * 74, math.sin(ang) * 74, 40]),
                                    c + np.array([math.cos(ang) * 64, math.sin(ang) * 64, 112])], 9, B.hexc("#2e2d32"), sides=5, rng=rng)
    tip = c + np.array([tripod[0], tripod[1], tripod_h])
    for ang in (0.25, 2.35, 4.45):
        foot = c + np.array([math.cos(ang) * (rad - 30), math.sin(ang) * (rad - 30), 84])
        B.tube(mb("metal", piece), [foot, (foot + tip) / 2 + rng.normal(0, 4, 3), tip], [11, 10, 9], B.hexc("#34333a"), sides=6, rng=rng)
    B.blobs(mb("metal", piece), [tip + UP * 6], (16, 16, 12), B.hexc("#2c2b30"), rng, lump=0.1)
    pot = tip - UP * (tripod_h - pot_h)
    for q in np.linspace(tip, pot + UP * 96, 7)[1:-1]:
        B.blobs(mb("metal", piece), [q], (5, 5, 9), B.hexc("#2a2a2e"), rng, lump=0.1, rings=3, segs=5)
    B.lathe(mb("metal", piece), [(26, 0), (58, 20), (68, 60), (60, 96), (46, 106)], tuple(pot), B.hexc("#2e2e34"), segs=16, close_top=True)
    hd = [pot + np.array([math.cos(s) * 56, 0, 104 + math.sin(s) * 40]) for s in np.linspace(0, math.pi, 9)]
    B.tube(mb("metal", piece), hd, 4, B.hexc("#26262a"), sides=4, cap=False, rng=rng)
    pd = np.array([math.cos(-0.9), math.sin(-0.9), 0.0])         # the poker against the ring
    pk = c + pd * (rad + 8)
    B.tube(mb("metal", piece), [pk + UP * 4, pk + UP * 250 - pd * 60], 6, B.hexc("#2e2d32"), sides=5, rng=rng)
    return pot


def candle(B, mb, rng, pos, *, h=90.0, r=12.0, lit=True, piece=0, dish=True, drips=6):
    """A candle in a brass dish at ``pos`` (x, n, up): the stub, wax run down its side and pooled in the dish, the wick;
    lit, a small flame (the 'flame' batch, emissive) over it. Batches: 'metal', 'wax', 'flame'. Returns the flame's
    centre."""
    p = np.asarray(pos, float)
    if dish:
        g = pick_one(B, rng, GILT, 0.06)
        B.lathe(mb("metal", piece), [(0.5, 0), (40, 0), (46, 6), (38, 10), (14, 10)], tuple(p), g, segs=14)
        B.tube(mb("metal", piece), [p + np.array([42, 0, 8]), p + np.array([60, 0, 26]), p + np.array([66, 0, 46]), p + np.array([56, 0, 56])],
               5, g, sides=5, rng=rng)
        p = p + UP * 8
    wax = pick_one(B, rng, WAX, 0.04)
    B.lathe(mb("wax", piece), [(r + 2, 0), (r, 6), (r, h), (r * 0.7, h + 6), (2, h + 4)], tuple(p), wax, segs=10)
    for _ in range(drips):
        a = rng.uniform(0, 2 * math.pi)
        d = np.array([math.cos(a), math.sin(a), 0.0])
        top = p + d * r + UP * (h + 2)
        ln = rng.uniform(h * 0.3, h * 0.9)
        B.tube(mb("wax", piece), [top, top + d * 2 - UP * ln * 0.5, top + d * 3 - UP * ln], [3.5, 3.0, 4.0], wax * 0.97, sides=5, rng=rng)
    B.blobs(mb("wax", piece), [p + np.array([rng.uniform(-14, 14), rng.uniform(-14, 14), 2])], (22, 18, 3), wax * 0.95, rng, lump=0.2)
    B.tube(mb("metal", piece), [p + UP * (h + 2), p + UP * (h + 14)], 1.6, B.hexc("#1a1614"), sides=3, rng=rng)
    if lit:
        B.lathe(mb("flame", piece), [(3, h + 10), (7, h + 20), (5.5, h + 34), (0.5, h + 52)], tuple(p), B.hexc("#ffe2a0"), segs=8)
    return p + UP * (h + 30)


def map_heap(B, mb, rng, centre, along, across, half_l, half_w, top, *, sheets=16, rolls=5, piece=0, inked=0.7):
    """A desk's heap of maps and notes over a rectangle (``centre`` on the desk top at height ``top``, ``along``/``across``
    its axes): loose sheets every which way, one on another, their edges curling; ink on the top ones (wandering lines: a
    coast, a cave's passages); maps rolled and lying across the heap, some tied. Batches: 'paper', 'cloth'. Returns the
    heap's top."""
    c = np.asarray(centre, float)
    al = B.unit(np.asarray(along, float))
    ac = B.unit(np.asarray(across, float))
    h = 0.0
    for k in range(sheets):
        q = c + al * rng.uniform(-half_l * 0.8, half_l * 0.8) + ac * rng.uniform(-half_w * 0.75, half_w * 0.75) + UP * (top + 2 + h)
        yaw = rng.normal(0, 0.45)
        Ld = B.unit(al * math.cos(yaw) + ac * math.sin(yaw))
        Wd = np.cross(UP, Ld)
        L_, W_ = rng.uniform(120, 190), rng.uniform(90, 140)
        B.planks(mb("paper", piece), q - Ld * L_ / 2, Ld, Wd, L_, W_, 2.5, pick_one(B, rng, PAPER_OLD, 0.06),
                 bend=rng.uniform(-0.02, 0.06), segs=3, rng=rng)
        h += 3.2
        if rng.uniform() < inked and k > sheets * 0.4:                     # ink on it
            for j in range(int(rng.integers(3, 7))):
                d = B.unit(Ld * rng.normal() + Wd * rng.normal())
                pts = [q + Ld * rng.uniform(-0.4, 0.3) * L_ + Wd * rng.uniform(-0.35, 0.35) * W_]
                for _ in range(4):
                    d = B.unit(d + rng.normal(0, 0.5, 3) * np.array([1, 1, 0]))
                    pts.append(pts[-1] + d * rng.uniform(10, 24))
                rel = np.array(pts) - q
                pts = q + Ld * np.clip(rel @ Ld, -L_ * 0.45, L_ * 0.45)[:, None] + Wd * np.clip(rel @ Wd, -W_ * 0.45, W_ * 0.45)[:, None] + UP * 2.4
                for i in range(len(pts) - 1):
                    seg = pts[i + 1] - pts[i]
                    sl = float(np.linalg.norm(seg))
                    if sl > 1:
                        B.planks(mb("paper", piece), pts[i], seg / sl, np.cross(UP, seg / sl), sl, 3.2, 0.6, pick_one(B, rng, INK, 0.05), rng=rng)
    for k in range(rolls):
        q = c + al * rng.uniform(-half_l * 0.6, half_l * 0.6) + ac * rng.uniform(-half_w * 0.5, half_w * 0.5)
        yaw = rng.normal(0, 0.35)
        d = B.unit(al * math.cos(yaw) + ac * math.sin(yaw))
        rr = rng.uniform(13, 19)
        ln = rng.uniform(170, 260)
        z = top + h + rr + 2 + k * 2
        col = pick_one(B, rng, PAPER_OLD, 0.06)
        B.tube(mb("paper", piece), [q - d * ln / 2 + UP * z, q + d * ln / 2 + UP * z], rr, col, sides=10, rng=rng)
        if rng.uniform() < 0.6:                                     # tied with a cord
            n1 = B.unit(np.cross(d, UP))
            m = q + d * rng.uniform(-30, 30) + UP * z
            ring = [m + (math.cos(s) * n1 + math.sin(s) * UP) * (rr + 1.5) for s in np.linspace(0, 2 * math.pi, 11)]
            B.tube(mb("cloth", piece), ring, 2.5, pick_one(B, rng, ["#8a2a22", "#6a4a2a", "#3a4a5a"], 0.05), sides=4, cap=False, rng=rng)
    return top + h


def mat_vc_glow(B, name, strength):
    """Emission in the vertex colour (a flame, a sky seen through a window)."""
    m, nt, out = B._mat(name)
    col = B._n(nt, "ShaderNodeAttribute", attribute_name="Col")
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Strength"].default_value = strength
    nt.links.new(col.outputs["Color"], e.inputs["Color"])
    nt.links.new(e.outputs["Emission"], out.inputs["Surface"])
    return m


def mat_velvet(B, name="velvet", sheen=0.8):
    """Velvet: the vertex colour, fully rough, a soft sheen at grazing angles (where the pile lies over)."""
    m, nt, out = B._mat(name)
    col = B._n(nt, "ShaderNodeAttribute", attribute_name="Col")
    b = B._principled(nt, 1.0, 0.1)
    B._inp(b, "Sheen Weight", sheen)
    B._inp(b, "Sheen Roughness", 0.4)
    nt.links.new(col.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(b.outputs["BSDF"], out.inputs["Surface"])
    return m

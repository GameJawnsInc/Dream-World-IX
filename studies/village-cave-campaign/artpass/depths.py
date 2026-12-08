"""HM_DEPTHS (31609) -- Bellroot Cave, the Root Stair, the ART PASS: one floor below Glowworm Hall, down a shaft.

    blender -b --factory-startup -P studies/village-cave-campaign/artpass/depths.py -- --tag art [--spp 160]
            [--res 100] [--save_blend 0]

Same camera (out/depths/cam.json, checked against the engine before it renders), same ground plan (plans/depths.py: the
walkable floor, the two doors, the chest marker), the same two front pieces at the same places (the low rock arch over
the way to the Root Chamber 10, the root-wrapped column at the right edge 11). Only the picture changes. Writes
out/depths/render_<tag>.npz; ``finish.py --room depths`` turns it into the room's art.

The room is the hall's cave one floor down: the same violet-grey layered rock, the same crystals and glowworms, the same
roots, but darker and deeper. The floor is flat (the plan's), so the descent is the switchbacks; the picture sells the
drop. The ledge is a shelf on the walls of a dark shaft where it runs along them (the back wall under the hall's tunnel,
the west wall, the east wall) and a rib of rock across the shaft where it does not; everywhere else it ends in a cliff
whose layered face falls away into black. Its middle leg crosses a break in the rib on a GREAT ROOT: a round body of
furrowed bark wider than the path, its crown worn pale where feet go, gripping the rock at both ends, roots braided along
its flanks, rootlets and glowworms hanging from its underside into the void, which shows beside it and under it. The spur
off the third leg crosses to the root-island on a second root. Roots thicken going down: thin ones down the back wall from
the hall above, more and thicker over the lower lips and on the island, and the low arch at the bottom wrapped in them.
Light: no daylight. Blue crystals at the walls' feet and on the cliff faces below the lips (lighting the drop from
within), glowworms on the walls and under the roots, the hall's light spilling down its tunnel at the top, and a faint
warm breath from the Root Chamber below the arch.

THE FOLLOW-UP PASS (Fable 5.2) makes the stair carry a walker from the hall to the chamber (``descent``: 0 on the first
leg, 1 on the last). Above, the hall as its own follow-up left it: its glowworms by the thousand, small, in drifts under
the beds round the tunnel's mouth and down the tunnel, thinning out leg by leg, and its crystals fewer, smaller, deeper,
none below the third leg. Below, the Root Chamber: great amber-barked roots coming up out of the dark under the low legs
(``build_deep_roots``, where two sheets of mist were), the roots on the lips and the arch in the chamber's bark, the
floor turning from grey rock to its packed earth, and its lamp-stone's amber through the arch onto the last leg and up
out of the deep (lamps, and ``build_embers``' glow in the air). The floor has a trodden line. The great root is one body:
its crown had sunk into a trough (a slip in ``lib.great_root``, mended there), which read as two logs.

The land: the plan's walkable floor flat at 0, its edges hung with cliff faces (``face_strip`` along the traced outline of
the rock: the walk minus the two root spans), the shaft's walls as one face along a hand-drawn wall line (with the hall
tunnel's opening cut in it), nothing below but dark. Nothing in plans/ or blockout/scenes/ changed.
"""
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "blockout"))
import bl_block as BB  # noqa: E402  -- the Stage: this room's camera, plan raster and render

sys.path.insert(0, str(HERE))
import lib as A  # noqa: E402

B = A.load_vivi("bl_lib")
hexc, pick = B.hexc, B.pick
PL = BB.PL

S = BB.Stage("depths")
RNG = np.random.default_rng(31609)
K = S.room.plan()                       # the plan module: Z1, Z2, Z3, BRIDGE, ISLAND, ISLAND_R, TUNNEL_N, TUNNEL_S_X, HW
PIECE = {name: pid for pid, (name, _foot) in S.plan.pieces.items()}     # tunnel 10, column 11
PROJECT, HIDES = A.occluder(S)
CAM = np.asarray(S.cam["ff9"]["pos"], float)
CX, CH, CZ = CAM[0], CAM[1], CAM[2]
MBS = {}


def mb(mat, piece=0):
    return MBS.setdefault((mat, piece), B.MB())


# =========================================================================== the plan
NPZ = S.npz
X0, Z0, CELL = float(NPZ["x0"]), float(NPZ["z0"]), float(NPZ["cell"])
MASK, DIST = NPZ["mask"], NPZ["dist"]
MH, MW = MASK.shape
OUTLINE = np.asarray(NPZ["loops"][0], float)
Z2 = float(K.Z2)
BRIDGE_X = float(K.BRIDGE[1])                     # leg 2's span |x| < 330 is a root over the gap
ISLAND, ISLAND_R = (float(K.ISLAND[0]), float(K.ISLAND[1])), float(K.ISLAND_R)
SPUR_N = (-1335.0, -1065.0)                       # the spur's gap (z), between the low leg and the island
SPUR_X = 640.0
LANE = (-850.0, -270.0)                           # the way out to the Root Chamber, between the arch's posts
OPEN_X, OPEN_HALF, OPEN_SPRING, OPEN_CROWN = 480.0, 250.0, 430.0, 790.0   # the hall tunnel's opening in the back wall
ARCH_Z = -2300.0                                  # the low arch (front piece 10), on the plan's foot
COLX, COLN = 980.0, -2000.0                       # the column (front piece 11), on the plan's foot


def descent(n):
    """How far down the stair a spot is, by its place on the plan: 0 on the first leg under the hall, 1 on the last leg by
    the arch. The follow-up pass hangs the picture on it: the hall's glowworms and crystals thin out with it, the roots
    thicken and warm with it, the floor turns from the hall's grey rock to the Root Chamber's packed earth."""
    return np.clip((700.0 - np.asarray(n, float)) / 2300.0, 0, 1)


def raster(a, x, n):
    i = np.clip(((np.asarray(n, float) - Z0) / CELL).astype(int), 0, MH - 1)
    j = np.clip(((np.asarray(x, float) - X0) / CELL).astype(int), 0, MW - 1)
    return a[i, j]


def dist_at(x, n):
    return raster(DIST, x, n)


def walk_at(x, n):
    return raster(MASK, x, n)


def inside_dist(x, n):
    """How far (x, n) is from the walk's outline (either side)."""
    p = np.stack([np.ravel(x), np.ravel(n)], -1).astype(float)
    out = np.concatenate([PL._dist_to_loops(p[k:k + 20000], [OUTLINE]) for k in range(0, len(p), 20000)])
    return out.reshape(np.shape(x))


def bridge_gap(x, n):
    """True over leg 2's break: the rock is gone and the great root is the floor."""
    x, n = np.asarray(x, float), np.asarray(n, float)
    ph = np.where(x < 0, 1.3, 4.1)
    end = BRIDGE_X + 22 * np.sin(n / 47.0 + ph) + 9 * np.sin(n / 19.0 + 2 * ph)
    return (np.abs(x) < end) & (np.abs(n - Z2) < 330)


def spur_gap(x, n):
    x, n = np.asarray(x, float), np.asarray(n, float)
    top = SPUR_N[1] + 14 * np.sin(x / 41.0 + 0.7)
    bot = SPUR_N[0] + 16 * np.sin(x / 53.0 + 2.1)
    return (n < top) & (n > bot) & (np.abs(x - SPUR_X) < 320)


def in_gap(x, n):
    return bridge_gap(x, n) | spur_gap(x, n)


def lane(x, n):
    return (np.asarray(x) > LANE[0]) & (np.asarray(x) < LANE[1]) & (np.asarray(n) < -2150)


def throat_floor(x, n):
    return (np.abs(np.asarray(x) - OPEN_X) < 240) & (np.asarray(n) > 1500) & (np.asarray(n) < 2600)


# =========================================================================== the shaft's wall line
# The foot of the shaft's walls at the ledge's level, from the south-west up the west side, along the back under the
# hall's tunnel and down the east side: the shaft is on its right. It runs about 35 behind the walk where the ledge is
# a shelf on the wall (the down leg, the west turn, the first leg, the east turn) and leaves it elsewhere.
WALL_CTRL = [(-880, -3000), (-858, -2400), (-850, -2150), (-862, -1900), (-880, -1660), (-940, -1420), (-958, -1180),
             (-930, -930), (-960, -700), (-1060, -450), (-1220, -170), (-1288, 120), (-1290, 420), (-1287, 700),
             (-1282, 920), (-1250, 1060), (-1150, 1265), (-1030, 1420), (-900, 1470), (-600, 1500), (-340, 1527),
             (0, 1525), (260, 1517), (480, 1515), (730, 1515), (1000, 1530), (1250, 1505), (1430, 1380), (1490, 1120),
             (1450, 800), (1340, 500), (1240, 300), (1215, 150), (1262, -20), (1275, -170), (1252, -420), (1195, -620),
             (1250, -900), (1360, -1300), (1460, -1800), (1530, -2400), (1560, -3000)]


def resample_open(P, step):
    P = np.asarray(P, float)
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    arc = np.concatenate([[0.0], np.cumsum(seg)])
    m = max(2, int(arc[-1] / step) + 1)
    t = np.linspace(0, arc[-1], m)
    return np.stack([np.interp(t, arc, P[:, i]) for i in range(P.shape[1])], -1)


def resample_closed(P, step):
    Q = np.vstack([P, P[:1]])
    seg = np.linalg.norm(np.diff(Q, axis=0), axis=1)
    arc = np.concatenate([[0.0], np.cumsum(seg)])
    m = max(8, int(arc[-1] / step))
    t = np.arange(m) * arc[-1] / m
    return np.stack([np.interp(t, arc, Q[:, 0]), np.interp(t, arc, Q[:, 1])], -1)


def smooth_closed(P, sigma):
    k = int(3 * sigma) + 1
    w = np.exp(-0.5 * (np.arange(-k, k + 1) / sigma) ** 2)
    w /= w.sum()
    return sum(wi * np.roll(P, -(i - k), axis=0) for i, wi in enumerate(w))


WL = resample_open(PL.smooth_path(np.array(WALL_CTRL, float), 6), 14.0)
_t = np.gradient(WL, axis=0)
_t /= np.linalg.norm(_t, axis=1, keepdims=True)
WN = np.stack([_t[:, 1], -_t[:, 0]], -1)                        # into the shaft (the line's right)
WS = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(WL, axis=0), axis=1))])
S_OPEN = float(WS[np.argmin(np.hypot(WL[:, 0] - OPEN_X, WL[:, 1] - 1515.0))])


def wall_sd_exact(x, n):
    """Signed distance to the wall line: positive inside the wall, negative out in the shaft."""
    x, n = np.asarray(x, float).ravel(), np.asarray(n, float).ravel()
    best = np.full(x.shape, np.inf)
    sgn = np.ones(x.shape)
    ctrl = WL[::3]
    for a, b in zip(ctrl[:-1], ctrl[1:]):
        d = b - a
        L2 = max(float(d @ d), 1e-9)
        t = np.clip(((x - a[0]) * d[0] + (n - a[1]) * d[1]) / L2, 0, 1)
        dd = np.hypot(x - (a[0] + t * d[0]), n - (a[1] + t * d[1]))
        cr = d[0] * (n - a[1]) - d[1] * (x - a[0])
        m = dd < best
        best = np.where(m, dd, best)
        sgn = np.where(m, np.where(cr > 0, 1.0, -1.0), sgn)
    return best * sgn


_WX = np.arange(-2200.0, 2400.0, 20.0)
_WN = np.arange(-3400.0, 3200.0, 20.0)
_GX, _GN = np.meshgrid(_WX, _WN)
WSD = wall_sd_exact(_GX, _GN).reshape(_GX.shape)
del _GX, _GN


def wall_sd(x, n):
    x, n = np.asarray(x, float), np.asarray(n, float)
    fx = np.clip((x - _WX[0]) / 20.0, 0, len(_WX) - 1.001)
    fn = np.clip((n - _WN[0]) / 20.0, 0, len(_WN) - 1.001)
    i, j = fn.astype(int), fx.astype(int)
    u, w = fx - j, fn - i
    return (WSD[i, j] * (1 - u) * (1 - w) + WSD[i, j + 1] * u * (1 - w) + WSD[i + 1, j] * (1 - u) * w
            + WSD[i + 1, j + 1] * u * w)


def wl_at(s):
    """The wall line's point and its normal (into the shaft) at arc length s."""
    s = np.asarray(s, float)
    p = np.stack([np.interp(s, WS, WL[:, 0]), np.interp(s, WS, WL[:, 1])], -1)
    nn = np.stack([np.interp(s, WS, WN[:, 0]), np.interp(s, WS, WN[:, 1])], -1)
    return p, nn / np.maximum(np.linalg.norm(nn, axis=-1, keepdims=True), 1e-9)


def wall_s_of(x, n):
    """The arc length of the wall line's point nearest each (x, n)."""
    x, n = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(n, float))
    d = (x[:, None] - WL[None, :, 0]) ** 2 + (n[:, None] - WL[None, :, 1]) ** 2
    return WS[np.argmin(d, axis=1)]


# =========================================================================== the rock: one bedding for the whole shaft
ROCK = ["#4e4648", "#564c4f", "#484042", "#5a5053", "#504849", "#534a4b"]    # the hall's violet-grey, warmed to a breath of violet:
# in the dark the violet turned every shadow blue
ST = A.Strata(B, np.random.default_rng(316090), 4800.0, x0=-600.0, x1=30000.0, band=(110.0, 400.0), joint=(900.0, 2600.0),
              unjointed=0.9, joint_depth=12.0, joint_width=14.0, warp=110.0, dip=0.05, pinch=170.0, ledge_floor=-0.45,
              colours=ROCK)
# few joints and undercuts that run out: a first test with more of both read as padded blocks of masonry
H0 = 2000.0                                       # Strata's heights start below the deepest row: H = h + H0


def fade_down(h, scale=1000.0, floor=0.015):
    """Below the ledge the light dies: 1 at the lip, toward black ``scale`` below it."""
    return np.clip(1 + np.minimum(np.asarray(h, float), 0) / scale, floor, 1) ** 1.6


# --------------------------------------------------------------------------- the shaft's walls
def hole_sd(ds, h):
    """How far (s, h) on the back wall is outside the hall tunnel's opening (negative inside): a round top on jambs."""
    ax = np.abs(np.asarray(ds, float))
    h = np.asarray(h, float)
    e = np.sqrt((ax / OPEN_HALF) ** 2 + (np.clip(h - OPEN_SPRING, 0, None) / (OPEN_CROWN - OPEN_SPRING)) ** 2)
    jag = 7 * np.sin(h / 51.0) + 6 * np.sin(ax / 37.0 + 1.0)
    return np.where(h <= OPEN_SPRING, ax - OPEN_HALF, (e - 1) * OPEN_HALF * 0.85) + jag


def wall_off(s, h):
    """How far the wall stands out into the shaft at (s, h): the bedding, the wall's big forms (buttresses, bays, a few
    deep cracks), a straight foot where the ledge runs along it (it must not bulge over the walk), leaning into the shaft
    below the ledge, and the opening's proud lip."""
    s, h = np.broadcast_arrays(np.asarray(s, float), np.asarray(h, float))
    o = ST.offset(s, h + H0)
    mass = (150 * (B.fbm(s / 640.0 + 2, h / 900.0 + 7, 3, 91) - 0.5) * 2 + 50 * np.sin(s / 260.0 + 1.6 * np.sin(h / 640.0))
            + 22 * np.sin(s / 97.0 + h / 410.0)
            # the hall's flutes and crusts: vertical ribs and a craggy skin
            + 30 * np.sin(s / 47.0 + 2.2 * np.cos(h / 39.0)) + 18 * np.sin(h / 43.0 - s / 71.0)
            + 40 * (B.fbm(s / 140.0 + 3, h / 140.0 + 9, 4, 17) - 0.5))
    for sf in (2600.0, 3900.0, 5200.0, 6900.0, 8300.0):          # cracks running up through many beds
        w = 34 + 22 * np.sin(h / 170.0 + sf)
        mass = mass - 110 * np.exp(-((s - sf - 40 * np.sin(h / 300.0 + sf)) / w) ** 2)
    o = o + mass
    foot = A.smoothstep((h - 380.0) / 420.0) + (h < -60) * 1.0        # 0 on the foot (-60..380), 1 off it
    o = o * foot + np.clip(o, -70.0, 18.0) * (1 - foot)
    o = o + np.clip(-h, 0, None) * 0.05                               # the shaft narrows a little going down
    sd = np.clip(hole_sd(s - S_OPEN, h), 0, None)
    near = np.abs(s - S_OPEN) < 700
    o = o + near * (55 * np.exp(-(sd / 110.0) ** 2) - 80 * (1 - A.smoothstep(sd / 40.0))) * (h > -60)
    return o


WH = np.concatenate([np.arange(-1900.0, -500.0, 40.0), np.arange(-500.0, 2760.0, 14.0)])


def build_walls():
    s = WS
    Sg, Hg = np.meshgrid(s, WH)                                       # [h, k]
    O = wall_off(Sg, Hg)
    col = ST.colour(Sg, Hg + H0) * 0.55                               # damp, dark: the walk is the light value
    dO = np.gradient(O, WH, axis=0)
    ledge = np.clip(-dO * 1.1, 0, 1)[..., None]                       # a bed's top (it steps back going up): paler, dusty
    under = np.clip(dO * 1.0, 0, 1)[..., None]                        # an undercut: dark
    col = col * (1 + 0.16 * ledge) * (1 - 0.32 * under)
    low = np.clip(1 - np.abs(Hg) / 420.0, 0, 1)[..., None]             # damp at the ledge's level
    col = col * (1 - 0.25 * low) + hexc("#3a3c3e") * (0.25 * low)
    streak = np.zeros(Sg.shape)                                        # flowstone: pale streaks under some ledges
    srng = np.random.default_rng(316091)
    for sx in srng.uniform(0, WS[-1], 34):
        w = srng.uniform(18, 50)
        top = srng.uniform(200, 1700)
        streak = np.maximum(streak, np.clip(1 - np.abs(Sg - sx - 14 * np.sin(Hg / 130.0)) / w, 0, 1)
                            * np.clip((top - Hg) / 260.0, 0, 1) * np.clip((Hg - top + 900) / 500.0, 0, 1))
    col = col * (1 - 0.3 * streak[..., None]) + pick(srng, A.CALCITE, 1, 0.0)[0] * (0.3 * streak[..., None])
    col = col * (1 - 0.4 * wall_root_stain(Sg, Hg)[..., None])
    col = col * np.clip(1 - (Hg - 200) / 1500.0, 0.12, 1)[..., None]     # up the walls into gloom
    col = col * fade_down(Hg, 700.0)[..., None]
    P, Nn = wl_at(s)
    # the hall tunnel's opening: the quads inside it are dropped, the corners left inside slid out onto its edge
    nh, nk = Sg.shape
    qs = (Sg[:-1, :-1] + Sg[1:, 1:]) / 2
    qh = (Hg[:-1, :-1] + Hg[1:, 1:]) / 2
    keep = ~((hole_sd(qs - S_OPEN, qh) < 0) & (qh > -80))
    inside = (hole_sd(Sg - S_OPEN, Hg) < 0) & (Hg > -80)
    rows = np.zeros(Hg.shape, bool)
    rows[:-1, :-1] |= keep
    rows[1:, 1:] |= keep
    rows[:-1, 1:] |= keep
    rows[1:, :-1] |= keep
    fix = inside & rows
    if fix.any():
        vs, vh = Sg[fix] - S_OPEN, Hg[fix]
        cs, chh = np.zeros_like(vs), np.minimum(vh, OPEN_SPRING)
        lo, hi = np.ones(len(vs)), np.full(len(vs), 2.0)
        for _ in range(18):
            mid = (lo + hi) / 2
            out_ = hole_sd(cs + vs * mid, chh + (vh - chh) * mid) >= 0
            hi, lo = np.where(out_, mid, hi), np.where(out_, lo, mid)
        Sg, Hg = Sg.copy(), Hg.copy()
        Sg[fix] = S_OPEN + vs * hi
        Hg[fix] = chh + (vh - chh) * hi
        O = O.copy()
        O[fix] = wall_off(Sg[fix], Hg[fix])
    # rows are no longer one height each where the opening's edge was snapped: build the grid by hand
    Pk, Nk = wl_at(Sg)
    V = np.stack([Pk[..., 0] + Nk[..., 0] * O, Pk[..., 1] + Nk[..., 1] * O, Hg], -1)
    i, j = np.meshgrid(np.arange(nh - 1), np.arange(nk - 1), indexing="ij")
    a = i * nk + j
    q = np.stack([a, a + 1, a + nk + 1, a + nk], -1)[keep]              # rows run up, the line has the shaft on its right
    A.add_quads(mb("rock"), V.reshape(-1, 3), col.reshape(-1, 3), q.reshape(-1, 4))
    return O


def wall_xyz(s, h, extra=0.0):
    p, nn = wl_at(s)
    o = wall_off(s, h) + extra
    return np.stack([p[..., 0] + nn[..., 0] * o, p[..., 1] + nn[..., 1] * o, np.broadcast_to(np.asarray(h, float), np.shape(o))], -1)


def build_throat():
    """The hall's tunnel behind the opening: a vault of the same rock climbing away north into black."""
    ns = np.arange(1440.0, 2620.0, 26.0)
    th = np.linspace(-0.1, math.pi + 0.1, 34)
    N, T = np.meshgrid(ns, th, indexing="ij")
    t = np.clip((N - 1500) / 1000.0, 0, 1)
    cx = OPEN_X + 140 * t ** 2
    w = (OPEN_HALF + 45) * (1 - 0.12 * t)
    rise = np.clip(N - 1900, 0, None) * 0.28
    hh = OPEN_CROWN + 60 - 80 * t
    bump = 1 + 0.07 * (B.fbm(N / 80.0, T * 3.0, 3, 61) - 0.5) * 2
    Xv = cx + w * np.cos(T) * bump
    Zv = np.maximum(hh * np.sin(T) * bump, -40) + rise
    fade = np.clip(1 - (N - 1560) / 700.0, 0.02, 1) ** 1.5
    C = hexc(ROCK[0])[None, None, :] * fade[..., None] * (0.8 + 0.35 * B.fbm(N / 60.0 + 3, T * 5.0, 2, 7))[..., None]
    V = np.stack([Xv, N, Zv], -1).reshape(-1, 3)
    nn, nt = N.shape
    i, j = np.meshgrid(np.arange(nn - 1), np.arange(nt - 1), indexing="ij")
    a = (i * nt + j).ravel()
    mb("rock").add(V, C.reshape(-1, 3), quads=np.stack([a, a + nt, a + nt + 1, a + 1], -1), smooth=True)
    end = ns[-1]
    mb("black").add([(OPEN_X - 600, end, -60), (OPEN_X + 600, end, -60), (OPEN_X + 600, end, 1600), (OPEN_X - 600, end, 1600)],
                    (0.0, 0.0, 0.0), quads=[(0, 1, 2, 3)])


# --------------------------------------------------------------------------- the floor
FLOOR = ["#5c4f48", "#524640", "#64564e", "#584a44"]      # the ledge's top: dusty rock, brown-grey, paler than the damp walls
EARTH = "#6a5646"                                         # the trodden line: packed earth, brown
DAMP = "#2a2422"                                          # wet patches, near black
LOW_EARTH = "#6e5548"                                     # the Root Chamber's packed earth (lib.EARTH), which the low legs turn to


def floor_colour(x, n, din):
    """The ledge's floor: damp rock at its edges, packed earth along its middle where the feet go, darker by the walls."""
    x, n = np.asarray(x, float), np.asarray(n, float)
    fl = np.array([hexc(c) for c in FLOOR])
    mott = B.fbm(x / 300.0 + 2, n / 300.0 + 5, 3, 7)[..., None]
    c = fl[0] * (1 - mott) + fl[1] * mott
    c = c * (0.85 + 0.3 * B.fbm(x / 90.0 + 11, n / 90.0 + 3, 3, 13))[..., None]
    dn = descent(n)[..., None]
    c = c * (1 - 0.45 * dn) + hexc(LOW_EARTH) * (0.45 * dn) * (0.85 + 0.3 * mott)       # going down: the chamber's earth
    worn = (np.clip((din - 70) / 110.0, 0, 1) * np.clip(0.55 + 0.9 * (B.fbm(x / 420.0 + 7, n / 420.0, 2, 19) - 0.5), 0, 1))[..., None]
    c = c * (1 - 0.5 * worn) + hexc(EARTH) * (0.5 * worn) * (0.9 + 0.2 * mott)
    # the trodden line: a pale ribbon down the walk's middle, wandering a little, and the floor darker toward its edges
    # (one even sheet on all four legs gave the eye nothing to follow)
    trod = np.clip((din - 105 - 40 * (B.fbm(x / 260.0 + 3, n / 260.0 + 8, 2, 37) - 0.5)) / 70.0, 0, 1)[..., None]
    c = c * (0.72 + 0.4 * trod)
    damp = np.clip((B.fbm(x / 230.0 + 17, n / 230.0 + 3, 3, 23) - 0.46) * 3.2, 0, 1)[..., None]
    c = c * (1 - 0.5 * damp) + hexc(DAMP) * (0.5 * damp)
    fleck = np.clip((B.fbm(x / 34.0 + 5, n / 34.0 + 9, 2, 29) - 0.62) * 5, 0, 1)[..., None]   # small dark stones and holes
    c = c * (1 - 0.35 * fleck)
    near_wall = np.clip(1 - (-wall_sd(x, n)) / 160.0, 0, 1)[..., None]
    c = c * (1 - 0.3 * near_wall)
    lip = np.exp(-((din - 6) / 12.0) ** 2)[..., None] * (~walk_wall_side(x, n))[..., None]
    c = c * (1 + 0.28 * lip)
    c = np.where(throat_floor(x, n)[..., None], c * (np.clip(1 - (n - 1650) / 600.0, 0.02, 1) ** 1.5)[..., None], c)
    c = np.where(lane(x, n)[..., None], c * np.clip(1 - (-2150 - n) / 500.0, 0.15, 1)[..., None], c)
    return c


def walk_wall_side(x, n):
    return wall_sd(x, n) > -90


def floor_uv(x, n, din):
    """uv.x of the cave material: 1 = grit and pebbles, 0 = the rock's strata and cracks. Grit along the trodden middle,
    cracked rock toward the edges."""
    return np.clip(0.12 + 0.4 * np.clip((din - 60) / 120.0, 0, 1), 0, 1)


GSTEP = 14.0
GXS = np.arange(-1450.0, 1700.0, GSTEP)
GNS = np.arange(-2700.0, 2620.0, GSTEP)


def build_floor():
    Xg, Ng = np.meshgrid(GXS, GNS)
    d = dist_at(Xg, Ng)
    wsd = wall_sd(Xg, Ng)
    gap = in_gap(Xg, Ng)
    shelf = (wsd > -30) & (d < 170) & ((d + np.clip(-wsd, 0, None)) < 95)     # between a shelf and its wall, and under the wall
    fl = (((d < 16) | shelf) & ~gap) | lane(Xg, Ng) | throat_floor(Xg, Ng)
    Hh = np.where(throat_floor(Xg, Ng), np.clip(Ng - 1900, 0, None) * 0.28, 0.0)
    din = inside_dist(Xg, Ng)
    col = floor_colour(Xg, Ng, din)
    uvx = floor_uv(Xg, Ng, din)
    v = np.stack([Xg, Ng, Hh], -1).reshape(-1, 3)
    W, Hn = len(GXS), len(GNS)
    idx = np.arange(W * Hn).reshape(Hn, W)
    q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1)
    ok = fl[:-1, :-1] & fl[:-1, 1:] & fl[1:, 1:] & fl[1:, :-1]
    A.add_quads(mb("cave"), v, col.reshape(-1, 3), q[ok].reshape(-1, 4),
                uv=np.stack([uvx.ravel(), np.zeros(uvx.size)], -1))


# --------------------------------------------------------------------------- the cliffs: the rock's outline, hung with faces
def rock_loops():
    """The outline of the ledge's rock (the walk less the two root spans), smoothed: (points, outward normals) per loop."""
    gx, gn = np.meshgrid(X0 + (np.arange(MW) + 0.5) * CELL, Z0 + (np.arange(MH) + 0.5) * CELL)
    rock = MASK & ~in_gap(gx, gn)
    out = []
    for l in PL._trace(rock, X0, Z0):
        if PL._area(l) < 40000:
            continue
        P = resample_closed(smooth_closed(resample_closed(l, 5.0), 6.0), 12.0)
        T = np.roll(P, -1, 0) - np.roll(P, 1, 0)
        Nn = np.stack([T[:, 1], -T[:, 0]], -1)
        Nn = smooth_closed(Nn / np.linalg.norm(Nn, axis=1, keepdims=True), 3.0)
        out.append((P, Nn / np.linalg.norm(Nn, axis=1, keepdims=True)))
    return out


LIP = np.array([(-40, 1.4), (-26, 1.5), (-14, 1.0), (-5, -0.6), (3, -5), (9, -13), (13, -24), (15, -38)], float)
FH = np.concatenate([np.arange(-52.0, -500.0, -14.0), np.arange(-500.0, -1100.0, -25.0), np.arange(-1100.0, -1960.0, -60.0)])
CURTAINS = []                                     # (line, normals, arc, strata offset): for roots and crystals on them


def curtain_off(s, h):
    """How far a cliff face stands out from the lip's line at (s, h), h below the lip: a groove of shadow just under the
    lip, then the bedding and the face's big forms, leaning out a little with depth (the ribs widen going down)."""
    s, h = np.broadcast_arrays(np.asarray(s, float), np.asarray(h, float))
    w = A.smoothstep((-h - 45.0) / 150.0)
    forms = (55 * np.sin(s / 240.0 + 2.2 * B.fbm(s / 520.0, h / 700.0 + 3, 2, 5)) * np.clip(-h / 300.0, 0, 1)
             + 80 * (B.fbm(s / 380.0 + 7, h / 600.0, 3, 9) - 0.5))
    return 15 + w * (0.75 * ST.offset(s, h + H0) + 0.05 * (-h) + forms) - 22 * np.exp(-((h + 100) / 50.0) ** 2)


def cliff_runs():
    """Runs of the rock's outline that end in a cliff (not against a wall, not where the floor runs on)."""
    runs = []
    s_base = 9000.0
    for P, Nn in rock_loops():
        q = P + Nn * 55
        kind = np.where(lane(q[:, 0], q[:, 1]) | throat_floor(q[:, 0], q[:, 1]), 2, np.where(wall_sd(q[:, 0], q[:, 1]) > -20, 1, 0))
        cliff = kind == 0
        n = len(P)
        if cliff.all():
            runs.append((np.vstack([P, P[:1]]), np.vstack([Nn, Nn[:1]]), s_base))
            s_base += n * 12 + 500
            continue
        start = int(np.argmin(cliff))                                # begin the walk round at a non-cliff point
        order = np.roll(np.arange(n), -start)
        cur = []
        for k in list(order) + [order[0]]:
            if cliff[k]:
                cur.append(k)
            elif cur:
                ext = [(cur[0] - 2) % n, (cur[0] - 1) % n] + cur + [(cur[-1] + 1) % n, (cur[-1] + 2) % n]
                runs.append((P[ext], Nn[ext], s_base))
                s_base += len(ext) * 12 + 500
                cur = []
    return runs


def build_cliffs():
    for line, nrm, s0 in cliff_runs():
        arc = s0 + np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
        Kk = len(line)
        hs = np.concatenate([LIP[:, 1], FH])
        Sg = np.broadcast_to(arc[None, :], (len(hs), Kk))
        Hg = np.broadcast_to(hs[:, None], (len(hs), Kk))
        O = np.vstack([np.broadcast_to(LIP[:, 0][:, None], (len(LIP), Kk)), curtain_off(Sg[len(LIP):], Hg[len(LIP):])])
        X = line[None, :, 0] + nrm[None, :, 0] * O
        N = line[None, :, 1] + nrm[None, :, 1] * O
        din = np.abs(O)
        # the lip rows are floor (the same colour and grit as the floor they lie over), the face rows rock
        fcol = floor_colour(X[:len(LIP)], N[:len(LIP)], np.maximum(-O[:len(LIP)], 0))
        rcol = ST.colour(Sg[len(LIP):], Hg[len(LIP):] + H0) * 0.62
        Hf = Hg[len(LIP):]
        Of = O[len(LIP):]
        dO = np.gradient(Of, axis=0) / np.gradient(Hf, axis=0)
        under = np.clip(-dO * 1.2, 0, 1)[..., None]                         # face stepping out going down: a ledge's top
        rcol = rcol * (1 + 0.12 * under)
        groove = np.exp(-((Hf + 100) / 55.0) ** 2)[..., None]
        rcol = rcol * (1 - 0.35 * groove)
        streak = np.clip(B.fbm(Sg[len(LIP):] / 45.0 + 3, Hf / 900.0, 2, 31) - 0.62, 0, 1)[..., None] * 2.5
        rcol = rcol * (1 - 0.4 * streak) + hexc(A.CALCITE[1]) * (0.4 * streak) * np.clip(1 + Hf[..., None] / 500.0, 0, 1)
        rcol = rcol * (1 - 0.4 * cliff_root_stain(X[len(LIP):], N[len(LIP):], Hf)[..., None])
        rcol = rcol * fade_down(Hf, 680.0)[..., None]
        top = np.clip((np.arange(len(LIP))[:, None] - 3) / 4.0, 0, 1)[..., None]   # the worn edge: paler as it rolls over
        fcol = fcol * (1 + 0.25 * np.exp(-((np.arange(len(LIP))[:, None] - 4) / 1.5) ** 2))[..., None] * (1 - 0.2 * top)
        col = np.concatenate([fcol, rcol], 0)
        uvx = np.concatenate([floor_uv(X[:len(LIP)], N[:len(LIP)], din[:len(LIP)]) * np.clip(1 - np.arange(len(LIP))[:, None] / 7.0, 0, 1),
                              np.zeros(Of.shape)], 0)
        uv = np.stack([uvx, np.zeros(uvx.shape)], -1)
        A.face_strip(mb("cave"), line, nrm, hs, O, col, uv=uv)
        CURTAINS.append((line, nrm, arc))


def curtain_xyz(c, s, h, extra=0.0):
    line, nrm, arc = c
    p = np.stack([np.interp(s, arc, line[:, 0]), np.interp(s, arc, line[:, 1])], -1)
    nn = np.stack([np.interp(s, arc, nrm[:, 0]), np.interp(s, arc, nrm[:, 1])], -1)
    nn = nn / np.maximum(np.linalg.norm(nn, axis=-1, keepdims=True), 1e-9)
    o = curtain_off(s, h) + extra
    return np.stack([p[..., 0] + nn[..., 0] * o, p[..., 1] + nn[..., 1] * o, np.broadcast_to(np.asarray(h, float), np.shape(o))], -1), nn


def curtain_s(c, x, n):
    """The arc length on cliff face ``c`` nearest each (x, n)."""
    line, _nrm, arc = c
    x, n = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(n, float))
    d = (x[:, None] - line[None, :, 0]) ** 2 + (n[:, None] - line[None, :, 1]) ** 2
    return arc[np.argmin(d, axis=1)]


def curtain_near(x, n):
    """The cliff face and arc length nearest a point in plan."""
    best = None
    for c in CURTAINS:
        line, _nrm, arc = c
        d = np.hypot(line[:, 0] - x, line[:, 1] - n)
        k = int(np.argmin(d))
        if best is None or d[k] < best[0]:
            best = (float(d[k]), c, float(arc[k]))
    return best[1], best[2]


# =========================================================================== roots
# Roots thicken going down: thin ones down the back wall from the hall above; on the ledges below, more of them and
# thicker, over the lips and down the cliffs; the two great roots; the island clutched by them; the arch wrapped in them.
def wall_root_specs():
    """Roots on the shaft's walls as (s, h) control lines: (points (k, 2), radius, run along the foot (signed length) or 0).
    From above the frame (the hall's floor is over this shaft), meandering down; most end on the face, some reach the
    foot and run along it."""
    rng = np.random.default_rng(316092)
    out = []
    s_lo, s_hi = float(wall_s_of(-1250, 700)[0]), float(wall_s_of(1450, 1100)[0])
    for (s_top, r0, s_end, h_end, run) in ((s_lo + 200, 20, s_lo + 420, 0, 520), (S_OPEN - 1500, 24, S_OPEN - 1380, 0, -420),
                                           (S_OPEN - 760, 18, S_OPEN - 560, 300, 0), (S_OPEN - 380, 26, S_OPEN - 300, 0, 0),
                                           (S_OPEN + 340, 26, S_OPEN + 300, 0, 0), (S_OPEN + 820, 20, S_OPEN + 700, -700, 0),
                                           (S_OPEN - 1100, 13, S_OPEN - 1180, 700, 0), (S_OPEN + 1250, 15, S_OPEN + 1160, -400, 0),
                                           (s_lo + 900, 14, s_lo + 820, 500, 0)):
        k = 10
        t = np.linspace(0, 1, k)
        hs = 2700 + (h_end - 2700) * t
        amp, fr, ph = rng.uniform(110, 220), rng.uniform(4.0, 7.0), rng.uniform(0, 6.3)
        ss = s_top + (s_end - s_top) * t ** 1.4 + amp * np.sin(t * fr + ph) * (1 - t) ** 0.8
        ss = np.clip(ss, s_lo - 900, s_hi + 900)
        out.append((np.stack([ss, hs], -1), r0, run))
    return out


WALL_ROOTS = wall_root_specs()


def wall_root_stain(Sg, Hg):
    st = np.zeros(np.shape(Sg))
    for P, r0, _run in WALL_ROOTS:
        q = PL.smooth_path(P, 6)
        d = np.full(np.shape(Sg), 1e9)
        for i in range(len(q) - 1):
            d = np.minimum(d, PL._point_seg_dist(Sg, Hg, q[i], q[i + 1]))
        st = np.maximum(st, np.exp(-(d / (2.2 * r0 + 14)) ** 2))
    return st


DARK_ROOT = ["#3e322c", "#362c28", "#443630", "#30282a"]      # roots in the dark below the lips
LOW_ROOT = ["#5a4434", "#524032", "#604a38", "#4a3a2e"]       # the Root Chamber's amber bark (lib.AMBER_BARK), in the dark


def root_cols(n):
    """A root's bark by how far down the stair it is: the hall's dark grey-brown roots at the top, the chamber's amber
    ones at the bottom."""
    t = float(descent(n))
    rgb = lambda h: np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)
    return ["#%02x%02x%02x" % tuple(int(round(v)) for v in rgb(a) * (1 - t) + rgb(b) * t) for a, b in zip(DARK_ROOT, LOW_ROOT)]


CLIFF_ROOT_SPOTS = []          # (x, n, radius, how deep it hangs): set by plan_cliff_roots(), read by the cliff faces' stain


def plan_cliff_roots():
    """Where roots come over the lips into the dark: few and thin at the top, more and thicker below."""
    spots = [((-200, 1050), 16, 520, None), ((400, 945), 13, 380, None),          # leg 1 / the landing: thin
             ((-620, 35), 26, 700, None), ((560, 35), 30, 760, None), ((900, 110), 22, 600, None),   # leg 2's ribs (south side)
             ((-300, -1050), 40, 1100, None), ((90, -1055), 42, 1250, (-260, -760)), ((300, -1052), 34, 950, None),   # leg 3
             ((-405, -1420), 42, 1100, (-860, -1300)), ((-375, -1880), 44, 1200, (-800, -1960)),   # across the down leg, over
             ((-810, 600), 20, 600, None), ((-700, 1010), 14, 500, None)]                           # the west turn's inner side
    CLIFF_ROOT_SPOTS.extend(spots)


def cliff_root_stain(X, N, H):
    st = np.zeros(np.shape(X))
    for (x, n), r, deep, _start in CLIFF_ROOT_SPOTS:
        d = np.hypot(X - x, N - n)
        st = np.maximum(st, np.exp(-(d / (2.4 * r + 20)) ** 2) * np.clip(1 + H / (deep + 200), 0, 1))
    return st


def on_wall(normal_s):
    def f(Q, rad):
        Q = np.array(Q, float)
        r = np.broadcast_to(np.asarray(rad, float), (len(Q),))
        s = wall_s_of(Q[:, 0], Q[:, 1])
        P = wall_xyz(s, Q[:, 2], r * 0.3)
        low = P[:, 2] < r * 0.3                                    # at the foot: on the floor, half sunk
        P[low, 2] = np.maximum(P[low, 2], r[low] * -0.2)
        return P
    return f


def build_wall_roots():
    rng = np.random.default_rng(316093)
    for P2, r0, run in WALL_ROOTS:
        ss, hs = P2[:, 0], P2[:, 1]
        if run:
            ext = np.linspace(0, run, 6)[1:]
            ss = np.concatenate([ss, ss[-1] + ext])
            hs = np.concatenate([hs, np.full(len(ext), 0.0)])
        pts = wall_xyz(ss, hs, r0 * 0.3)
        nrm = wl_at(np.array([float(np.mean(ss))]))[1][0]
        A.root(B, mb, rng, pts, r0, r0 * (0.55 if run else 0.2), knots=5, wander=0.45, rootlets=int(r0 / 6), rootlet_len=(140.0, 360.0),
               follow=on_wall(None), sides=9 if r0 > 18 else 7, normal=(nrm[0], nrm[1], 0.0), hairs=2)


def floor_follow(sink):
    def f(P, rad):
        P = np.array(P, float)
        r = np.broadcast_to(np.asarray(rad, float), (len(P),))
        on = P[:, 2] > -30
        P[on, 2] = r[on] * sink
        return P
    return f


def build_cliff_roots():
    """Roots across the floor of a ledge to its lip, rolling tight over it, and down the cliff face into the dark, sunk in
    the rock (a sixth of each stands proud of it) with the rock stained round it; side roots spread over the face; hair
    roots hang. (Anchored on the lip's own line: a first try anchored on a spot past the lip left a root standing out in
    the air like a beam, and pale smooth ones read as pipes.)"""
    rng = np.random.default_rng(316094)
    for (x, n), r0, deep, start in CLIFF_ROOT_SPOTS:
        c, s = curtain_near(x, n)
        line, nrm, arc = c
        L = np.array([np.interp(s, arc, line[:, 0]), np.interp(s, arc, line[:, 1])])
        nn = np.array([np.interp(s, arc, nrm[:, 0]), np.interp(s, arc, nrm[:, 1])])
        nn /= np.linalg.norm(nn)
        if start is None:
            back = rng.uniform(150, 300)
            start = L - nn * back
        start = np.asarray(start, float)
        mid = (start + L) / 2 + np.array([-nn[1], nn[0]]) * rng.normal(0, 40)
        pts = [(start[0], start[1], -r0 * 0.75), (mid[0], mid[1], -r0 * 0.62), (*(L - nn * 10), -r0 * 0.5),
               (*(L + nn * (r0 * 0.3 + 6)), -r0 * 0.6 - 18)]
        hs = -np.array([90.0, 180.0, 320.0, 500.0, 720.0, 960.0, 1250.0])
        hs = hs[hs > -deep - 60]
        ds = rng.choice([-1, 1]) * np.linspace(0, rng.uniform(220, 480), len(hs)) + np.cumsum(rng.normal(0, 50, len(hs)))
        # down the face at a slant (straight down, a dark root read as a post holding up the ledge)
        P, _ = curtain_xyz(c, s + ds, hs, r0 * 0.15)
        pts = np.vstack([np.array(pts), P])

        def follow(Q, rad, c=c):
            Q = np.array(Q, float)
            r = np.broadcast_to(np.asarray(rad, float), (len(Q),))
            on = walk_at(Q[:, 0], Q[:, 1]) & (Q[:, 2] > -45)
            low = ~on                                  # off the walk: on the face (a side root branching at the lip rose into the air)
            if low.any():
                Pq, _ = curtain_xyz(c, curtain_s(c, Q[low, 0], Q[low, 1]), np.minimum(Q[low, 2], -50.0), r[low] * 0.15)
                Q[low] = Pq
            Q[on, 2] = np.minimum(Q[on, 2], r[on] * -0.55)
            return Q
        A.root(B, mb, rng, pts, r0, r0 * 0.25, knots=7, wander=0.4, rootlets=int(r0 / 5), rootlet_len=(160.0, 420.0),
               follow=follow, sides=10 if r0 > 25 else 8, normal=(nn[0], nn[1], 0.0), hairs=int(r0 / 8), colours=root_cols(n),
               squash=0.7)


# --------------------------------------------------------------------------- the great root bridge
BRIDGE = {}


def build_bridge():
    """Leg 2's break, spanned by one great root: its crown is the path (flat, worn pale), its body round below it and wider
    than the path, so its flanks and underside show over the drop. It grips the rock at both ends (roots splaying over the
    ribs' ends and down their faces), lesser roots run braided along its lower flanks, and rootlets and glowworms hang from
    its underside into the void."""
    rng = np.random.default_rng(316095)
    xs = np.linspace(-560.0, 560.0, 113)
    t = xs / 560.0
    cz = Z2 + 5 + 30 * np.sin(xs / 260.0 + 0.6) - 8 * t
    ax = np.abs(xs)
    crown = np.where(ax < 365, 3.0, 3.0 - (ax - 365) * 0.55)           # flush with the walk, then into the rock at both ends
    half_w = 290 + 40 * np.clip((ax - 200) / 250.0, 0, 1) + 14 * np.sin(xs / 97.0)
    half_w = half_w * (1 - 0.5 * A.smoothstep((ax - 410) / 150.0))     # into the rock at both ends: left as wide as the rib, its
    # open east end showed past the rib's lip like a sawn log
    half_h = 150 + 70 * np.clip((ax - 150) / 300.0, 0, 1) ** 1.2        # thinner mid-span: its underside arches up
    rings, th = A.great_root(B, mb, rng, np.stack([xs, cz], -1), crown, half_w, half_h, p_top=3.4, p_bot=2.1, sides=48,
                             colours=["#5a4a40", "#54463c", "#5e4e42"], worn=0.4, bumps=0.07, knots=7, twist=0.002,
                             worn_colours=("#6a5a4e", "#645448", "#6e5e52"), shade_under=0.2, seam=-math.pi / 2)
    BRIDGE.update(xs=xs, cz=cz, crown=crown, half_w=half_w, half_h=half_h, rings=rings, th=th)
    under = rings[:, (np.sin(th) < -0.55)]                                 # the underside's points
    # lesser roots braided along its lower flanks, end to end, then down the ribs' faces
    for side, ph in ((1, 1.7),):          # the north flank only: on the near one its shadow was a crease along the whole
        # root, and crown and flank read as two logs side by side
        k = 21
        xx = np.linspace(-500, 500, k)
        phi = -(0.25 + 0.4 * (0.5 + 0.5 * np.sin(xx / 150.0 + ph))) * math.pi / 2    # below the waist, swinging under it
        zc = np.interp(xx, xs, cz)
        hw, hh, cr = np.interp(xx, xs, half_w), np.interp(xx, xs, half_h), np.interp(xx, xs, crown)
        r0 = rng.uniform(46, 60)
        nu, nv = np.cos(phi) / hw, np.sin(phi) / hh
        nl = np.hypot(nu, nv)
        u = hw * np.cos(phi) + nu / nl * r0 * 0.55
        v = hh * np.sin(phi) + nv / nl * r0 * 0.55
        P = np.stack([xx, zc + side * u, cr - hh + v], -1)
        ends = np.clip((np.abs(xx) - 380) / 120.0, 0, 1)                   # at both ends they sink back into its body
        P[:, 1] = P[:, 1] + (zc - P[:, 1]) * ends * 0.6
        P[:, 2] = P[:, 2] + ((cr - hh) - P[:, 2]) * ends * 0.6
        A.root(B, mb, rng, P, r0, r0 * 0.6, knots=4, wander=0.2, rootlets=2, rootlet_len=(120.0, 260.0), sides=10)
    # roots gripping the rib ends: over their floor (low, half sunk) and down their faces
    for sx in (-1, 1):
        for (dz, r0, reach) in ((-150, 40, 260), (-20, 34, 200), (150, 44, 280), (240, 30, 180)):
            x0 = sx * 360
            z0 = Z2 + dz
            pts = [(x0 - sx * 20, z0, -10), (x0 + sx * reach * 0.5, z0 + rng.normal(0, 30), -r0 * 0.4),
                   (x0 + sx * reach, z0 + rng.normal(0, 40), -r0 * 0.5)]
            # (none goes on over the rib's lip: thin roots dropping down its face beside the great one read as stakes)
            A.root(B, mb, rng, np.array(pts, float), r0, r0 * 0.3, knots=3, wander=0.3, rootlets=2, follow=floor_follow(-0.4), sides=9)
    # rootlets hanging from its underside, and glowworms on threads among them
    sel = under[np.abs(under[:, :, 0]) < 330].reshape(-1, 3) if under.ndim == 3 else under
    sel = sel[rng.permutation(len(sel))]
    for k, p in enumerate(sel[:22]):
        ln = rng.uniform(160, 620) * (1.6 if k < 6 else 1.0)
        pts = [p + (0, 0, 10), p + (rng.normal(0, 20), rng.normal(0, 20), -ln * 0.5), p + (rng.normal(0, 40), rng.normal(0, 40), -ln)]
        A.root(B, mb, rng, np.array(pts), rng.uniform(14, 24) if k < 6 else rng.uniform(5, 11), 1.5, knots=2, wander=0.5,
               hairs=int(rng.integers(1, 4)), sides=7, per=3, rootlets=2 if k < 6 else 0, rootlet_len=(60.0, 160.0), colours=DARK_ROOT)
    g = sel[22:112]                      # the hall's small ones, the last drift of them on the way down
    A.glowworms(B, mb, rng, g[:30] + (0, 0, -6), np.zeros(g[:30].shape), thread=(40.0, 300.0), bead=(5.5, 8.5), silk_r=0.6)
    A.glowworms(B, mb, rng, g[30:] + (0, 0, -6), np.zeros(g[30:].shape), thread=(20.0, 240.0), bead=(3.6, 6.0), mat="glowdim", silk_r=0.6)
    S.point("UnderBridge", (0, Z2, -460), colour=WORM_LIGHT, power=110.0, radius=1.2)
    S.point("BridgeFlank", (0, Z2 - 620, 150), colour=(0.62, 0.74, 0.8), power=150.0, radius=2.0)   # its near flank: round, not a dark band


# --------------------------------------------------------------------------- the spur's root and the root-island
def build_spur():
    """The spur crosses to the island on a second great root, running north-south; at the island it splits into roots
    that clutch round the island's rim and down its sides into the dark."""
    rng = np.random.default_rng(316096)
    ns = np.linspace(-880.0, -1500.0, 63)
    cx = 600 + 40 * np.clip((-880 - ns) / 300.0, 0, 1) + 10 * np.sin(ns / 120.0)
    over = (ns < SPUR_N[1] + 40) & (ns > SPUR_N[0] - 40)
    dn = np.where(ns > SPUR_N[1] + 40, ns - (SPUR_N[1] + 40), np.where(ns < SPUR_N[0] - 40, SPUR_N[0] - 40 - ns, 0))
    crown = 3.0 - dn * 0.6
    half_w = 250 + 30 * np.clip(dn / 120.0, 0, 1) + 12 * np.sin(ns / 83.0)
    half_h = 140 + 60 * np.clip(dn / 150.0, 0, 1)
    rings, th = A.great_root(B, mb, rng, np.stack([cx, ns], -1), crown, half_w, half_h, p_top=3.4, p_bot=2.1, sides=44,
                             colours=["#5c4836", "#564434", "#624c3a"], worn=0.45, bumps=0.07, knots=6, twist=0.002,
                             worn_colours=("#6e5c4c", "#685646", "#726050"), shade_under=0.2, seam=-math.pi / 2)
    under = rings[over][:, np.sin(th) < -0.55].reshape(-1, 3)
    under = under[rng.permutation(len(under))]
    for p in under[:8]:
        ln = rng.uniform(200, 700)
        pts = [p + (0, 0, 10), p + (rng.normal(0, 20), rng.normal(0, 20), -ln * 0.5), p + (rng.normal(0, 40), rng.normal(0, 40), -ln)]
        A.root(B, mb, rng, np.array(pts), rng.uniform(6, 12), 1.5, knots=1, wander=0.5, hairs=2, sides=6, per=3)
    A.glowworms(B, mb, rng, under[8:22] + (0, 0, -6), np.zeros(under[8:22].shape), thread=(20.0, 200.0), bead=(3.6, 6.0), mat="glowdim",
                silk_r=0.6)
    # the island, clutched: roots from the spur's root splay round the rim (low, half sunk) and over it, down the sides
    ix, iz = ISLAND
    for deg, r0, back in ((150, 52, 0.55), (118, 40, 0.75), (200, 46, 0.5), (32, 50, 0.55), (62, 38, 0.75), (-20, 42, 0.5)):
        a = math.radians(deg + rng.uniform(-5, 5))                 # from the spur's root, over the rim, down the side
        start = (ix + math.cos(a) * 60 + rng.normal(0, 20), SPUR_N[0] + 25, -r0 * 0.5)
        mid = (ix + math.cos(a) * ISLAND_R * back, iz + math.sin(a) * ISLAND_R * back + 40, -r0 * 0.45)
        rimp = (ix + math.cos(a) * (ISLAND_R - 25), iz + math.sin(a) * (ISLAND_R - 25), -r0 * 0.4)
        pts = [start, mid, rimp]
        c, s = curtain_near(ix + math.cos(a) * ISLAND_R, iz + math.sin(a) * ISLAND_R)
        P, _ = curtain_xyz(c, np.array([s, s + rng.normal(0, 50), s + rng.normal(0, 80), s + rng.normal(0, 100)]),
                           np.array([-70.0, -260.0, -600.0, -1100.0]), r0 * 0.3)
        pts = np.vstack([np.array(pts), P])

        def follow(Q, rad, c=c):
            Q = np.array(Q, float)
            r = np.broadcast_to(np.asarray(rad, float), (len(Q),))
            low = Q[:, 2] < -45
            if low.any():
                Pq, _ = curtain_xyz(c, curtain_s(c, Q[low, 0], Q[low, 1]), Q[low, 2], r[low] * 0.3)
                Q[low] = Pq
            Q[~low, 2] = np.minimum(Q[~low, 2], r[~low] * -0.4)
            return Q
        A.root(B, mb, rng, pts, r0, r0 * 0.3, knots=4, wander=0.3, rootlets=3, rootlet_len=(140.0, 340.0), follow=follow,
               sides=10, hairs=int(r0 / 9), colours=LOW_ROOT)


# =========================================================================== crystals, glowworms, dripstone, grit
def cutaway(x, n):
    """The highest a thing at (x, n) may stand without hiding any walkable floor behind it from the camera."""
    x, n = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(n, float))
    vx, vz = x - CX, n - CZ
    dp = np.hypot(vx, vz)
    ux, uz = vx / np.maximum(dp, 1e-6), vz / np.maximum(dp, 1e-6)
    first = np.full(np.shape(x), np.inf)
    for s in np.arange(20.0, 4200.0, 20.0):
        hit = walk_at(x + ux * s, n + uz * s) & ~np.isfinite(first)
        first = np.where(hit, s, first)
    with np.errstate(invalid="ignore"):          # no floor behind: inf / inf, which the where below discards
        allowed = CH * first / np.maximum(dp + first, 1.0)
    return np.where(np.isfinite(first), allowed * 0.82 - 30.0, np.inf)


def fits(x, n, top):
    return top < float(cutaway(x, n)[0]) - 20


CRYSTAL_LIGHT = (0.62, 0.8, 1.0)                 # paler than the crystals: a strong blue turned every lit pixel blue
DEEP_CRYSTAL = ["#4a84c4", "#5a98d8", "#3e72b0", "#70aae0", "#4c98b4"]      # the hall's follow-up's: deeper, facets shaded
WORM_LIGHT = (0.5, 0.93, 0.8)                    # the hall's glowworms' light


def crystal_cluster(p, axis, size, n_clusters=3, light=450.0, name="Crystal", base=True, out=0.0):
    p = np.asarray(p, float)
    axis = np.asarray(axis, float)
    rng = RNG
    if base:
        B.blobs(mb("rock"), [p - axis * 30], (size * 0.55, size * 0.5, size * 0.28), pick(rng, ROCK, 1)[0], rng, lump=0.25)
    for _ in range(n_clusters):
        A.crystals(B, mb, rng, p + rng.normal(0, size * 0.18, 3) * (1, 1, 0.4), int(rng.integers(3, 7)), size * rng.uniform(0.55, 1.0),
                   axis=axis, spread=0.45, colours=DEEP_CRYSTAL)
    if light:
        ax = axis / np.linalg.norm(axis)
        q = p + ax * size * 0.6 + np.array([ax[0], ax[1], 0.0]) * out + np.array([0.0, -40.0, 30.0])
        S.point(f"{name}_{p[0]:.0f}_{p[1]:.0f}", tuple(q), colour=CRYSTAL_LIGHT, power=light * 1.3, radius=0.6)


def build_crystals():
    # at the walls' feet where the ledge runs along them (behind the walk on screen, so a walker is always in front of
    # them), or higher up a side wall
    # (the follow-up pass: they are the hall's, so they are biggest under it and thin out going down: none below leg 3)
    for (x, n, size, power) in ((-760, 1490, 230, 520), (60, 1540, 170, 400), (-1300, 780, 210, 480),
                                (1290, -250, 150, 300), (850, 1540, 160, 260), (-1300, 300, 150, 260)):
        s = float(wall_s_of(x, n)[0])
        nn = wl_at(np.array([s]))[1][0]
        # a cluster at a side wall's foot stands beside the walk, not behind it: a walker further from the camera would be
        # drawn over it. So it grows higher up the wall, above where a walker's head reaches on screen: the camera's test
        # picks the lowest height that passes, else it is left out.
        for h in (40.0, 600.0, 800.0, 1000.0, 1200.0):
            P = wall_xyz(np.array([s]), np.array([h]), 10.0)[0]
            axis = np.array([nn[0] * (0.3 if h < 100 else 0.8), nn[1] * (0.3 if h < 100 else 0.8), 1.0])
            if not HIDES(P[0] + nn[0] * size * 0.3, P[1] + nn[1] * size * 0.3, size * 0.4, top=h + size, up=max(h - 60, 0.0)):
                break
        else:
            print(f"wall crystal at ({x}, {n}) would stand in front of the walk; left out")
            continue
        crystal_cluster(P, axis, size, light=power * 0.75, name="WallCrystal", out=220.0, base=h < 100)   # up a wall: out of the rock
    # on the far (north) lips of the two ribs that cross the shaft: on screen they stand over the gap beyond, never over
    # the walk, and they light the ledge from its edge
    # (the two beside the bridge's ends pulled the eye off it and are gone; one is left, small, on the second rib)
    for (x, n, size, power) in ((-700, -600, 140, 260),):
        c, s = curtain_near(x, n)
        P, nn = curtain_xyz(c, np.array([s]), np.array([-30.0]), 18.0)
        top = size * 0.95
        if not fits(P[0][0], P[0][1], top):
            print(f"lip crystal at ({x}, {n}) would hide the walk behind it; left out")
            continue
        crystal_cluster(P[0], np.array([nn[0][0] * 0.6, nn[0][1] * 0.6, 1.0]), size, light=power, name="LipCrystal")
    # on the cliff faces just below the lips: the drop lit from within
    for (x, n, h, size, power) in ((-560, 1045, -170, 170, 300), (-812, 720, -200, 130, 220), (560, 35, -260, 110, 160)):
        c, s = curtain_near(x, n)
        P, nn = curtain_xyz(c, np.array([s]), np.array([float(h)]), 8.0)
        nn = nn[0]
        crystal_cluster(P[0], np.array([nn[0], nn[1], 0.55]), size, light=power, name="FaceCrystal")
    # small ones in the walls' cracks, higher up
    rng = np.random.default_rng(316097)
    for _ in range(30):
        s = rng.uniform(WS[10], WS[-10])
        h = rng.uniform(250, 1800)
        if abs(s - S_OPEN) < 380:
            continue
        P = wall_xyz(np.array([s]), np.array([h]), 0.0)[0]
        nn = wl_at(np.array([s]))[1][0]
        if rng.uniform() < float(descent(P[1])) * 1.3:             # fewer going down
            continue
        A.crystals(B, mb, rng, P, int(rng.integers(2, 5)), rng.uniform(60, 120), axis=(nn[0], nn[1], 0.8), spread=0.6,
                   colours=DEEP_CRYSTAL)


def build_glowworms():
    """The hall's glowworms, coming down its tunnel and thinning out: thousands of small ones in drifts under the beds
    that stand out of the shaft's walls, thickest round the tunnel's mouth and on the back wall, fewer on each leg down,
    none by the arch (the first pass had nine clusters of large ones, the same at every level). The teal light they
    throw on the rock, and a soft glow in the air before the thickest drifts."""
    rng = np.random.default_rng(316098)
    M = 70000
    s = rng.uniform(WS[20], WS[-20], M)
    h = rng.uniform(260, 2500, M)
    dodh = (wall_off(s, h + 14) - wall_off(s, h - 14)) / 28.0
    drift = A.smoothstep((B.fbm(s / 820.0 + 5, h / 300.0 + 2, 3, 41) - 0.42) / 0.2)
    fine = 0.35 + 0.65 * A.smoothstep((B.fbm(s / 150.0 + 9, h / 90.0 + 4, 2, 43) - 0.35) / 0.3)
    p, _nn = wl_at(s)
    down = descent(p[:, 1])
    top = np.clip(1 - down * 1.25, 0, 1) ** 1.6                              # 1 under the hall, 0 from leg 3 down
    mouth = np.exp(-(((s - S_OPEN) / 1500.0) ** 2))                           # thickest round the tunnel's mouth
    dens = drift * fine * top * (0.3 + 0.7 * mouth)
    dens = dens * np.where(dodh > 0.22, 1.0 + 2.5 * np.clip((dodh - 0.22) / 0.4, 0, 1), np.clip((h - 560) / 200.0, 0, 1) * 0.3)
    ok = (rng.uniform(0, 1, M) < dens * 0.27) & (hole_sd(s - S_OPEN, h) > 50)
    P = wall_xyz(s[ok], h[ok], -4.0)
    ok[ok] = (P[:, 0] > -1500) & (P[:, 0] < 1650)
    s, h, dodh = s[ok], h[ok], dodh[ok]
    P = wall_xyz(s, h, -4.0)
    nn = wl_at(s)[1]
    out3 = np.concatenate([nn, np.zeros((len(s), 1))], -1)
    hang = dodh > 0.22                                              # under rock: the thread hangs free
    bright = rng.uniform(0, 1, len(s)) < 0.22
    for sel, thread, bead, mat in ((hang & bright, (30.0, 190.0), (6.0, 9.0), "glowworm"), (hang & ~bright, (20.0, 150.0), (3.6, 6.0), "glowdim"),
                                   (~hang & bright, (8.0, 40.0), (5.5, 8.0), "glowworm"), (~hang & ~bright, (6.0, 30.0), (3.4, 5.5), "glowdim")):
        if sel.any():
            A.glowworms(B, mb, rng, P[sel], out3[sel], thread=thread, bead=bead, mat=mat, silk_r=0.6)
    print(f"glowworms on the walls: {len(s)} ({int(hang.sum())} on threads under rock)")
    bins = np.floor(s / 420.0).astype(int)
    k = 0
    for bb in np.unique(bins):
        m = bins == bb
        if m.sum() < 30:
            continue
        sm, hm = float(np.mean(s[m])), float(np.median(h[m]))
        q = wall_xyz(np.array([sm]), np.array([hm - 120]), 300.0)[0]
        S.point(f"Glowworms{k}", tuple(q), colour=WORM_LIGHT, power=float(np.clip(20 + m.sum() * 0.3, 30, 150)), radius=1.6)
        c = wall_xyz(np.array([sm]), np.array([hm]), 120.0)[0]
        A.halo_disc(mb("halo"), c, float(np.clip(260 + m.sum() * 1.2, 300, 620)), CAM[[0, 2, 1]] - c)
        k += 1
    # down the hall's tunnel, on its walls and from its vault: where they come from
    # (under its vault, over a walker's head on screen: on its walls lower down they stood in front of one, 6% of him)
    for (x, n, hh, kk) in ((OPEN_X - 150, 1700, 700, 40), (OPEN_X + 160, 1760, 700, 46), (OPEN_X + 60, 1950, 770, 40),
                           (OPEN_X + 150, 2150, 660, 30)):
        a = np.stack([x + rng.normal(0, 50, kk), n + np.abs(rng.normal(0, 110, kk)), hh + rng.normal(0, 35, kk)], -1)
        A.glowworms(B, mb, rng, a, np.zeros((kk, 3)), thread=(10.0, 70.0), bead=(4.5, 7.5), mat="glowworm" if n < 1800 else "glowdim",
                    silk_r=0.6)
    # on the cliff faces under the lips: a drift under leg 1, a few under leg 2, none below
    for i, (x, n, hc, kk) in enumerate(((-500, 1040, -150, 60), (-100, 1045, -220, 40), (620, 40, -200, 26), (-700, 35, -180, 22))):
        c, sc = curtain_near(x, n)
        ss, hh = sc + rng.normal(0, 160, kk), hc + rng.normal(0, 70, kk)
        Pc, nc = curtain_xyz(c, ss, hh, -6.0)
        A.glowworms(B, mb, rng, Pc, np.concatenate([nc, np.zeros((kk, 1))], -1), thread=(10.0, 90.0), bead=(3.6, 6.5), mat="glowdim",
                    silk_r=0.6)
        if i < 2:
            q, _ = curtain_xyz(c, np.array([sc]), np.array([float(hc) - 80]), 150.0)
            S.point(f"FaceGlowworms{i}", tuple(q[0]), colour=WORM_LIGHT, power=70.0, radius=1.2)


# --------------------------------------------------------------------------- the great roots below (the follow-up pass)
def build_deep_roots():
    """What the stair goes down to: the Root Chamber's great roots, coming up out of the dark under the low legs. They
    cross the void below the ledges (all of each is below the walk's level, so none can stand in front of a walker),
    thicker and nearer the lips the further down the stair, amber bark, lit from below by the chamber's light. The first
    pass had two sheets of mist there, which read as a scribble."""
    rng = np.random.default_rng(316104)
    for path, r0, r1 in (
            # out of the west wall under the down leg, across under the island and away east into the dark
            (((-1250, -1250, -420), (-900, -1500, -330), (-380, -1900, -430), (150, -2060, -560), (700, -2150, -700), (1500, -2500, -1000)), 150, 90),
            # up out of the deep between the down leg and the island, to grip the low leg's lip
            (((260, -2700, -1500), (200, -2100, -1050), (120, -1600, -700), (60, -1260, -420), (-40, -1085, -230)), 125, 60),
            # from under the island down and south-west
            (((560, -1500, -260), (420, -1820, -480), (150, -2250, -800), (-300, -2800, -1200)), 110, 70),
            # down the east wall past the column
            (((1500, -700, -240), (1330, -1150, -420), (1180, -1700, -640), (1050, -2400, -900)), 120, 80),
            # higher up, thinner and darker: under leg 2's east rib and under the bridge's west rib
            (((1250, 60, -330), (900, -260, -520), (420, -420, -820), (-100, -420, -1150)), 80, 40),
            (((-1150, 380, -300), (-860, -40, -520), (-520, -330, -820)), 64, 34)):
        pts = np.array(path, float)
        A.root(B, mb, rng, pts, r0, r1, knots=6, wander=0.35, rootlets=5, rootlet_len=(220.0, 620.0), sides=14, hairs=4,
               colours=root_cols(float(np.mean(pts[:, 1]))), per=8)


def build_dripstone():
    rng = np.random.default_rng(316099)
    # stalactites from the beds that stand out high on the back and side walls
    n_done = 0
    for _ in range(80):
        if n_done >= 14:
            break
        s = rng.uniform(WS[30], WS[-30])
        h = rng.uniform(800, 1900)
        if abs(s - S_OPEN) < 450:
            continue
        P = wall_xyz(np.array([s]), np.array([h]))[0]
        if not (-1500 < P[0] < 1600 and P[1] > -700):
            continue
        nn = wl_at(np.array([s]))[1][0]
        o = np.array([nn[0], nn[1], 0.0])
        r = rng.uniform(60, 130)
        for k in range(int(rng.integers(3, 7))):
            ds = s + rng.uniform(-r, r) * 1.4                         # rooted in the rock: its base inside the face
            d = wall_xyz(np.array([ds]), np.array([h + rng.uniform(-60, 60)]), -r * 0.5)[0]
            A.dripstone(B, mb, rng, d, rng.uniform(140, 520) * (1.0 if k == 0 else 0.6), r * rng.uniform(0.35, 0.6), down=True,
                        colours=ROCK)
        n_done += 1
    # small stalactites under the cliffs' lips, hanging into the dark
    for (x, n) in ((-450, 1045), (300, 1040), (-150, 25), (650, 25), (-500, -1050), (200, -1053), (-345, -1300), (600, -1930)):
        c, s = curtain_near(x, n)
        for _ in range(int(rng.integers(2, 5))):
            P, nn = curtain_xyz(c, np.array([s + rng.uniform(-90, 90)]), np.array([-110.0]), 10.0)
            A.dripstone(B, mb, rng, P[0], rng.uniform(90, 260), rng.uniform(16, 32), down=True, colours=ROCK)
    # stalagmites and fallen stones at the walls' feet, off the walk
    for _ in range(120):
        s = rng.uniform(WS[5], WS[-5])
        P = wall_xyz(np.array([s]), np.array([20.0]), rng.uniform(10, 40))[0]
        x, n = P[0], P[1]
        if dist_at(x, n) < 18 or abs(s - S_OPEN) < 330 or not (-1500 < x < 1600):
            continue
        z = 0.0
        if rng.uniform() < 0.35:
            h = rng.uniform(150, 380)
            if fits(x, n, h):
                A.dripstone(B, mb, rng, (x, n, z - 10), h, rng.uniform(30, 60), knobs=int(h / 110), colours=ROCK)
        else:
            r = rng.uniform(20, 60)
            if fits(x, n, r):
                B.blobs(mb("rock"), [(x, n, r * 0.3)], (r, r * 0.85, r * 0.6), pick(rng, ROCK, 1, 0.1)[0], rng, lump=0.25, rings=4, segs=7)


def build_grit():
    """Grit and small stones on the ledges: few on the trodden middle, more toward the edges and the walls."""
    rng = np.random.default_rng(316100)
    k = 5000
    x, n = rng.uniform(-1300, 1300, k), rng.uniform(-2200, 1900, k)
    on = walk_at(x, n) & ~in_gap(x, n)
    x, n = x[on], n[on]
    din = inside_dist(x, n)
    keep = rng.uniform(0, 1, len(x)) < np.clip(0.15 + (90 - din) / 100.0, 0.12, 1.0)
    x, n = x[keep], n[keep]
    kk = len(x)
    r = np.stack([rng.uniform(5, 14, kk), rng.uniform(4, 11, kk), rng.uniform(3, 7, kk)], -1)
    big = rng.uniform(0, 1, kk) < 0.05
    r[big] *= 2.6
    B.blobs(mb("rock"), np.stack([x, n, np.full(kk, 2.0)], -1), r * 0.8, pick(rng, ["#4a4244", "#54494a", "#443c3e", "#5a4e4c"], kk, 0.1),
            rng, lump=0.25, rings=4, segs=6)


# =========================================================================== the front pieces
def build_arch():
    """Front piece 10: the low rock arch over the way on to the Root Chamber, wrapped in the roots heading down to it."""
    pid = PIECE["tunnel"]
    rng = np.random.default_rng(316101)
    # two posts of the shaft's rock, lumpy, and a rough lintel between them (cut blocks with flat tops read as a heap of slabs)
    for (px, r) in ((-880, 150), (-235, 125)):
        for (dz, z, s) in ((0, 110, (1.2, 1.1, 1.15)), (12, 330, (1.0, 0.95, 1.05)), (-8, 540, (1.05, 1.0, 0.9))):
            B.blobs(mb("rock", pid), [(px + rng.normal(0, 14), ARCH_Z + dz, z)], (r * s[0], r * s[1], 150 * s[2]),
                    pick(rng, ROCK, 1, 0.05)[0] * 0.8, rng, lump=0.2, rings=7, segs=14)
    span = B.smooth_path(np.array([(-1010, ARCH_Z + 15, 600), (-760, ARCH_Z - 5, 680), (-560, ARCH_Z - 12, 705), (-360, ARCH_Z - 5, 685),
                                   (-120, ARCH_Z + 15, 610)]), 6)
    rad = np.interp(np.linspace(0, 1, len(span)), [0, 0.25, 0.5, 0.75, 1], [150, 118, 104, 120, 150])
    rad = rad * (1 + 0.1 * np.sin(np.arange(len(span)) * 1.7))
    B.tube(mb("rock", pid), span, rad, pick(rng, ROCK, 1)[0] * 0.8, sides=16, rng=rng)
    for (x, z, s) in ((-780, 700, (150, 105, 95)), (-540, 725, (160, 100, 90)), (-320, 700, (140, 100, 95))):
        B.blobs(mb("rock", pid), [(x, ARCH_Z + 10, z)], s, pick(rng, ROCK, 1, 0.05)[0] * 0.8, rng, lump=0.22, rings=6, segs=12)
    # thick roots heading down to the Root Chamber: off the west wall onto the lintel, along its top and over its front,
    # down the posts; one wraps the left post; a curtain of rootlets hangs from under the lintel
    for path, r0 in ((((-1080, ARCH_Z - 40, 1150), (-960, ARCH_Z - 10, 860), (-760, ARCH_Z - 30, 800), (-560, ARCH_Z - 80, 790),
                       (-430, ARCH_Z - 150, 650), (-380, ARCH_Z - 175, 430), (-350, ARCH_Z - 170, 220)), 46),
                     (((-1060, ARCH_Z + 60, 1000), (-900, ARCH_Z + 40, 830), (-620, ARCH_Z + 20, 810), (-330, ARCH_Z - 30, 780),
                       (-180, ARCH_Z - 110, 640), (-150, ARCH_Z - 160, 420), (-170, ARCH_Z - 170, 160), (-200, ARCH_Z - 150, -150)), 54),
                     (((-1000, ARCH_Z - 60, 760), (-930, ARCH_Z - 150, 600), (-880, ARCH_Z - 170, 420), (-830, ARCH_Z - 150, 250),
                       (-880, ARCH_Z - 160, 60), (-930, ARCH_Z - 120, -150)), 40)):
        A.root(B, mb, rng, np.array(path, float), r0, r0 * 0.55, piece=pid, knots=4, wander=0.3, rootlets=3, rootlet_len=(90.0, 220.0),
               sides=10, hairs=3, colours=LOW_ROOT)
    for k in range(14):
        x = rng.uniform(-930, -190)
        top = 520.0 + rng.uniform(-20, 20)
        ln = rng.uniform(50, 230)
        pts = [(x, ARCH_Z - 95, top), (x + rng.normal(0, 8), ARCH_Z - 110, top - ln * 0.5), (x + rng.normal(0, 14), ARCH_Z - 112, top - ln)]
        A.root(B, mb, rng, np.array(pts), rng.uniform(4, 9), 1.5, piece=pid, knots=1, wander=0.5, hairs=int(rng.integers(1, 4)), colours=DARK_ROOT,
               sides=6, per=3)             # thin: thick ones, lit from behind by the chamber, read as fangs


def build_column():
    """Front piece 11: a stalactite that met a stalagmite, fluted, pale calcite at its waist, three roots spiralling down it
    from the dark above and on down into the dark below."""
    pid = PIECE["column"]
    rng = np.random.default_rng(316102)
    prof = [(270, -1900), (235, -1100), (205, -500), (185, 0), (170, 500), (150, 1000), (130, 1500), (140, 2000), (185, 2700),
            (250, 3400), (330, 4300)]
    hs = np.array([p[1] for p in prof], float)
    t = np.clip(1 - np.abs(hs - 1300) / 1600.0, 0, 1) ** 1.5
    rock, pale = pick(rng, ROCK, 1, 0.04)[0], pick(rng, A.CALCITE, 1, 0.04)[0]
    cols = np.array([rock * (1 - 0.45 * f) + pale * 0.45 * f for f in t]) * fade_down(hs, 1200.0)[:, None]
    B.lathe(mb("rock", pid), prof, (COLX, COLN, 0.0), cols, segs=28, wobble=0.16, seed=316103)
    for _ in range(26):                                       # flowstone knobs and drapery
        h = rng.uniform(-700, 2400)
        r = float(np.interp(h, hs, [p[0] for p in prof]))
        a = rng.uniform(0, 2 * math.pi)
        k = r * rng.uniform(0.15, 0.3)
        tone = rock * (1 - 0.4 * float(np.interp(h, hs, t))) + pale * 0.4 * float(np.interp(h, hs, t))
        B.blobs(mb("rock", pid), [(COLX + math.cos(a) * r * 0.9, COLN + math.sin(a) * r * 0.9, h)], (k, k, k * rng.uniform(1.8, 3.2)),
                tone * 1.05 * float(fade_down(h, 1200.0)), rng, lump=0.25, rings=4, segs=7)
    for k in range(3):
        pts = []
        for j in range(26):
            h = 3800 - j * 230
            a = k * 2.1 + j * 0.42
            r = float(np.interp(h, hs, [p[0] for p in prof]))
            pts.append((COLX + math.cos(a) * (r + 30), COLN + math.sin(a) * (r + 30), h))
        A.root(B, mb, rng, np.array(pts), rng.uniform(50, 66), 30, piece=pid, knots=6, wander=0.2, rootlets=4, rootlet_len=(140.0, 300.0),
               sides=10, hairs=3, colours=LOW_ROOT)


def spot(name, pos, target, angle_deg, blend, colour, power, radius=0.8):
    """A spot light from ``pos`` toward ``target`` (world units): a faint light from far above, on one place."""
    import bpy
    from mathutils import Vector
    ld = bpy.data.lights.new(name, "SPOT")
    ld.energy, ld.color, ld.shadow_soft_size = power, colour, radius
    ld.spot_size, ld.spot_blend = math.radians(angle_deg), blend
    ob = bpy.data.objects.new(name, ld)
    ob.location = tuple(float(v) * BB.SCALE for v in pos)
    ob.rotation_euler = Vector(np.asarray(target, float) - np.asarray(pos, float)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(ob)


def build_embers():
    """The chamber's light as a glow in the air: before the arch's opening and deep in the void under the low legs. Discs
    that add light and are see-through to the passes (lib.halo_disc), as the hall's glowworms' glow is."""
    for (c, r) in (((-560, -2330, 300), 520.0), ((150, -2400, -900), 900.0), ((1000, -2100, -800), 500.0)):
        c = np.array(c, float)
        A.halo_disc(mb("ember"), c, r, CAM[[0, 2, 1]] - c)


# =========================================================================== materials, light, render
MATS = {
    "cave": A.mat_cave(B), "rock": A.mat_cave(B, "rock", floor_mask=False), "crystal": A.mat_crystal(B, glow=0.3), "bark": B.mat_bark(),
    "glowworm": B.mat_emit("glowworm", "#9af6de", 5.0), "glowdim": B.mat_emit("glowdim", "#6ee0c4", 1.8),      # the hall's
    "silk": B.mat_rough("silk", 4.0, 0.1, rough=0.4, bump=0.0),
    "black": B.mat_emit("black", "#000000", 0.0),
    "halo": A.mat_halo(B, colour=(0.35, 0.9, 0.75), strength=0.035, power=2.4),                                # the hall's teal
    "ember": A.mat_halo(B, "ember", colour=(1.0, 0.6, 0.26), strength=0.028, power=2.2),                       # the chamber's amber
}


def main():
    S.world("#05060a", 0.04)
    plan_cliff_roots()
    build_floor()
    build_walls()
    build_throat()
    build_cliffs()
    build_bridge()
    build_spur()
    build_wall_roots()
    build_cliff_roots()
    build_deep_roots()
    build_crystals()
    build_glowworms()
    build_embers()
    build_dripstone()
    build_grit()
    build_arch()
    build_column()
    import bpy
    for (mat, piece), m in MBS.items():
        glow = mat in ("halo", "ember")
        ob = m.build(f"{mat}_{piece}", MATS[mat], pass_index=piece, shadow=not glow)
        if glow and ob is not None:                             # seen by the camera only: it lights nothing
            ob.visible_diffuse = ob.visible_glossy = ob.visible_transmission = ob.visible_volume_scatter = False
    bpy.context.view_layer.pass_alpha_threshold = 0.5
    ceil = B.MB()                                    # the shaft's roof, which nobody sees: it keeps the light in
    ceil.add([(-3000, -3500, 3300), (3200, -3500, 3300), (3200, 3500, 3300), (-3000, 3500, 3300)], hexc("#0c0a0e"), quads=[(3, 2, 1, 0)])
    ceil.build("ceiling", MATS["rock"], camera=False)
    S.area("ShaftFill", (0, -200, 3000), 3600, colour=(0.7, 0.8, 0.84), power=15.0, aim=(0.0, 0.15, -1.0))
    spot("RootLight", (60, Z2 - 260, 3100), (0, Z2 - 40, 0), 26.0, 0.6, (0.72, 0.92, 0.86), 11000.0)    # the hall's glow, from far above
    spot("IslandLight", (ISLAND[0] - 60, ISLAND[1] - 120, 3100), (ISLAND[0] - 10, ISLAND[1] + 200, 0), 19.0, 0.7, (0.95, 0.88, 0.76),
         6500.0)                                   # the island and the spur's root that leads to it
    # the hall above: its glowworms' light down its tunnel and on the landing
    S.point("HallLight", (OPEN_X + 80, 2400, 480), colour=(0.55, 0.9, 0.86), power=900.0, radius=1.0)
    S.point("HallSpill", (OPEN_X, 1700, 300), colour=(0.5, 0.86, 0.9), power=420.0, radius=0.8)
    S.point("Landing", (OPEN_X - 40, 1330, 620), colour=WORM_LIGHT, power=260.0, radius=1.5)
    # the Root Chamber below: its lamp-stone's amber, through the arch onto the last leg and up out of the deep
    S.point("RootChamber", (-560, -2720, 150), colour=(1.0, 0.7, 0.44), power=1300.0, radius=1.5)   # beyond the arch
    S.point("ArchBreath", (-570, -2300, 340), colour=(1.0, 0.72, 0.46), power=2400.0, radius=1.2)    # in its opening: the last leg's floor
    for name, pos, power in (("DeepW", (-250, -1900, -800), 150.0), ("DeepMid", (300, -2350, -1100), 300.0),
                             ("DeepE", (1150, -2000, -800), 110.0)):
        S.point(name, pos, colour=(1.0, 0.68, 0.42), power=power, radius=2.0)
    S.render()


main()

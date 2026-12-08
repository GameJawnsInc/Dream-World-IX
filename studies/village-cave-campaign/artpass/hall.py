"""HM_HALL (31608) -- Bellroot Cave, Glowworm Hall, the ART PASS (and its follow-up pass).

    blender -b --factory-startup -P studies/village-cave-campaign/artpass/hall.py -- --tag art [--spp 160]
            [--res 100] [--save_blend 0]

Same camera, same ground plan (plans/hall.py), the same four front pieces in the same places; only the
picture changes. Writes out/hall/render_<tag>.npz; ``finish.py --room hall`` makes the room's art from it.

The first pass (Opus 5.5) made the rock rock, the dripstone dripstone, the crystals prisms, hung the glowworms on
threads and brought roots down the walls. The follow-up pass (Fable 5.2) is a second look after the three other caves
were made (Cliff Hollow outside, the Root Stair and the Root Chamber below), and brings the hall up to them:
  - the hall is lit by its glowworms: thousands of small blue-green points on silk threads, in drifts under the beds
    that stand out of the walls and under the walls' overhang, thickest on the back wall and over the pool, with the
    teal light they throw on the rock. The daylight from the passage is one small cold pool on the floor at the
    bottom of the picture; the cut-away rock either side of it is dark (it was the brightest thing in the picture);
  - the walls are the cave's layered rock (lib.Strata, as on Cliff Hollow's cliff and the Root Stair's shaft): a face
    hung along the wall's foot, beds of uneven thickness standing out or set back, buttresses, bays, cracks, leaning
    back to a man's height and then arching over into the roof. The first pass's fluted slabs and blob shelves are
    behind it (the height field is still the land: the floor, the pool's bay, the cut-away rock in front, the tunnel);
  - the tunnel is a hole in the back wall, round-topped, under the arch (front piece 13, now blocks of the same rock),
    and the roots gather over it and go down it: that is the way on, to the Root Stair, where the roots thicken;
  - crystals are fewer, smaller and deeper blue, and every one is tested against the walk (lib.occluder): at a side
    wall's foot one would stand in front of a walker further up the room, so there it grows higher up the wall;
  - a shelf of rock over the pool's far end hangs a fringe of glowworms over the water, which reflects them.
The land (the walk, the pool's bay, the cut-away in front, the tunnel running on) is the blockout's, copied from
scenes/hall.py; keep the two in step.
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

S = BB.Stage("hall")
RNG = np.random.default_rng(31608)
PM = S.room.plan()
PL = BB.PL
PROJECT, HIDES = A.occluder(S)
CAM = np.asarray(S.cam["ff9"]["pos"], float)
CX, CH, CZ = CAM[0], CAM[1], CAM[2]
mask = S.npz["mask"]
MX0, MZ0, CELL = float(S.npz["x0"]), float(S.npz["z0"]), float(S.npz["cell"])
MH, MW = mask.shape
DIST = S.npz["dist"]
(PCX, PCZ), (PRX, PRZ) = PM.POOL
TUN = PL.smooth_path(PM.TUNNEL_VIS, 10)
THW = float(PM.TUNNEL_HW)
EXTENT = (-3400, -3300, 3600, 4400)
WALL_H = 3000.0
PIECE = {name: pid for pid, (name, _foot) in S.plan.pieces.items()}     # column 10, crystals 11, stalagmite 12, arch 13
MBS = {}
AX, AZ = 0.5 * (PM.ARCH_LEGS[0][0] + PM.ARCH_LEGS[1][0]), PM.ARCH_Z
FX, FN = PM.CRYSTALS_FRONT
LX, LN = PM.COLUMN
SX, SN = PM.STALAG
MOUTH_N = 1075.0                    # the back wall crosses the tunnel here, just behind the arch's legs: the mouth


def mb(mat, piece=0):
    return MBS.setdefault((mat, piece), B.MB())


# --------------------------------------------------------------------------- the land (from scenes/hall.py)
def tunnel_dist(x, n):
    dd = np.full(np.shape(x), 1e9)
    for i in range(len(TUN) - 1):
        dd = np.minimum(dd, PL._point_seg_dist(x, n, TUN[i], TUN[i + 1]))
    return dd


def pool_e(x, n):
    return ((x - PCX) / PRX) ** 2 + ((n - PCZ) / PRZ) ** 2


_GX, _GN = np.meshgrid(MX0 + (np.arange(MW) + 0.5) * CELL, MZ0 + (np.arange(MH) + 0.5) * CELL)
WALK = mask | (pool_e(_GX, _GN) < 1.1)                                   # what a wall may not hide: the walk and the pool
SEEN = WALK | ((_GN > 1300) & (tunnel_dist(_GX, _GN) < THW + 20))        # and, for the land in front, the tunnel's picture
# where the walls stand: round the walk and the pool's bay (joined to the walk by its low rim), straight across the tunnel
WALLREG = (((DIST < 45) | (pool_e(_GX, _GN) < 1.25) | ((np.abs(_GX + 820) < 80) & (np.abs(_GN - 230) < 170)))
           & ~((_GN > MOUTH_N) & (tunnel_dist(_GX, _GN) < THW + 500)))
del _GX, _GN


def _cell(a, x, n):
    i = np.clip(((np.asarray(n, float) - MZ0) / CELL).astype(int), 0, MH - 1)
    j = np.clip(((np.asarray(x, float) - MX0) / CELL).astype(int), 0, MW - 1)
    return a[i, j]


def _cut(x, n, floor):
    """The highest a thing at (x, n) may stand without hiding any of ``floor`` behind it from the camera."""
    x, n = np.asarray(x, float), np.asarray(n, float)
    vx, vz = x - CX, n - CZ
    dp = np.hypot(vx, vz)
    ux, uz = vx / np.maximum(dp, 1e-6), vz / np.maximum(dp, 1e-6)
    first = np.full(np.shape(x), np.inf)
    for s in np.arange(20.0, 3200.0, 25.0):
        hit = _cell(floor, x + ux * s, n + uz * s) & ~np.isfinite(first)
        first = np.where(hit, s, first)
    with np.errstate(invalid="ignore"):
        allowed = CH * first / np.maximum(dp + first, 1.0)
    return np.where(np.isfinite(first), allowed * 0.82 - 30.0, np.inf)


def cutaway(x, n):
    return _cut(x, n, SEEN)


def cutaway_walk(x, n):
    return _cut(x, n, WALK)


def ncap(n):
    """The walls step down toward the camera (the cut-away), as the first pass had them."""
    return np.interp(n, [-2700, -1500, -600, 300, 1100], [300, 650, 1500, 3000, 6000])


def dist_at(x, n):
    return _cell(DIST, x, n)


def edge_dist(x, n):
    """Distance from the floor, counting the tunnel's picture beyond the walkmesh as floor."""
    d = dist_at(x, n)
    dt = np.where(np.asarray(n) > 1300, np.clip(tunnel_dist(x, n) - THW, 0, None), 1e9)
    return np.minimum(d, dt)


SKIN_BACK = 220.0                   # where the layered face stands, the height field's wall stands this far behind it


def skin_weight(x, n):
    """1 where the wall is tall enough to carry the layered face, 0 where it is cut away low (the land in front)."""
    return A.smoothstep((np.minimum(cutaway_walk(x, n), ncap(n)) - 250.0) / 350.0)


def height(x, n):
    de0 = edge_dist(x, n)
    de = np.clip(de0 - SKIN_BACK * skin_weight(x, n) * np.clip((de0 - 40) / 60.0, 0, 1), 0, None)
    rise = np.clip((de - 50) / 520.0, 0, 1) ** 0.75
    lumps = (140 * np.sin(x / 170.0 + np.cos(n / 230.0) * 2.1) * np.cos(n / 190.0 - x / 410.0)
             + 45 * np.sin(x / 61.0 + n / 77.0))
    flutes = (55 * np.sin(x / 47.0 + np.cos(n / 39.0) * 2.2) + 38 * np.sin(n / 43.0 - x / 71.0)
              + 70 * (B.fbm(x / 260.0 + 3, n / 260.0 + 9, 4, 17) - 0.5))
    wall = (rise * WALL_H + np.clip(de - 600, 0, None) * 1.3 + lumps * np.clip((de - 80) / 200, 0, 1)
            + flutes * np.clip((de - 70) / 220, 0, 1))
    wall = np.minimum(wall, ncap(n) + lumps * 0.25)
    e = pool_e(x, n)
    wall = np.where(e < 2.2, wall * np.clip((e - 1.25) / 0.95, 0, 1) + 30 * np.clip(e - 0.85, 0, 1), wall)
    wall = np.where(e < 1.0, -110 * (1 - e) - 20, wall)
    return np.minimum(wall, np.maximum(cutaway(x, n), 0.0))


TRAIL = PL.smooth_path([(-70, -2300), (-40, -1500), (150, -700), (480, 150), (700, 700), (850, 1200), (920, 1600)], 10)


def colour(x, n, de, Hh):
    fl = [hexc(c) for c in A.CAVE_FLOOR]
    rk = [hexc(c) for c in HALL_ROCK]
    mott = 0.5 + 0.5 * np.sin(x / 83.0 + np.cos(n / 117.0) * 2.3) * np.cos(n / 71.0)
    big = B.fbm(x / 600.0 + 1, n / 600.0 + 4, 3, 5)[..., None]
    floor = (fl[0] * (1 - mott[..., None]) + fl[1] * mott[..., None]) * 0.8
    # damp: broad dark patches where water stands on the floor, most toward the pool's side and the back wall
    damp = A.smoothstep((B.fbm(x / 420.0 + 7, n / 420.0 + 2, 3, 23) - 0.46) / 0.14)[..., None] * 0.42
    floor = floor * (1 - damp) + hexc("#34343c") * damp
    rock = (rk[1] * (1 - big) + rk[3] * big) * (0.9 + 0.2 * mott[..., None]) * 0.45      # the land in front: dark rock
    low = np.clip(1 - (Hh - 40) / 500.0, 0, 1)[..., None] * (de > 60)[..., None]
    rock = rock * (1 - low * 0.35) + hexc("#2c3432") * low * 0.35
    dtr = np.full(np.shape(x), 1e9)
    for i in range(len(TRAIL) - 1):
        dtr = np.minimum(dtr, PL._point_seg_dist(x, n, TRAIL[i], TRAIL[i + 1]))
    worn = np.clip(1 - (dtr - 70) / 190, 0, 1)[..., None] * 0.5 * (0.6 + 0.8 * B.fbm(x / 150.0, n / 150.0 + 3, 2, 31))[..., None]
    floor = floor * (1 - worn) + hexc("#84747a") * worn
    t = np.clip((de - 30) / 120.0, 0, 1)[..., None]
    c = floor * (1 - t) + rock * t
    bore = np.clip(1 - (tunnel_dist(x, n) - THW - 60) / 360, 0, 1)
    dark = (1 - (1 - np.clip(1 - (n - 1150) / 700, 0.08, 1)) * bore)[..., None]
    c = np.where((pool_e(x, n) < 1.15)[..., None], hexc("#22222a"), c)
    fade = np.clip(1 - (de - 500) / 1400, 0.3, 1)[..., None]
    return c * dark * fade


GSTEP = 22.0
GXS = np.arange(EXTENT[0], EXTENT[2] + GSTEP, GSTEP)
GNS = np.arange(EXTENT[1], EXTENT[3] + GSTEP, GSTEP)


def build_ground():
    Xg, Ng = np.meshgrid(GXS, GNS)
    Hh = height(Xg, Ng)
    de = edge_dist(Xg, Ng)
    col = colour(Xg, Ng, de, Hh)
    flo = np.clip(1 - (de - 10) / 60.0, 0, 1)
    v = np.stack([Xg, Ng, Hh], -1).reshape(-1, 3)
    W, Hn = len(GXS), len(GNS)
    idx = np.arange(W * Hn).reshape(Hn, W)
    q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
    mb("cave").add(v, col.reshape(-1, 3), quads=q, uv=np.stack([flo.ravel(), np.zeros(flo.size)], -1), smooth=True)
    S.ground_sampler = (GXS, GNS, Hh)


def gh(x, n):
    _xs, _ns, Z = S.ground_sampler
    x, n = np.asarray(x, float), np.asarray(n, float)
    fx = np.clip((x - GXS[0]) / GSTEP, 0, len(GXS) - 1.001)
    fn = np.clip((n - GNS[0]) / GSTEP, 0, len(GNS) - 1.001)
    i, j = fn.astype(int), fx.astype(int)
    u, w = fx - j, fn - i
    return Z[i, j] * (1 - u) * (1 - w) + Z[i, j + 1] * u * (1 - w) + Z[i + 1, j] * (1 - u) * w + Z[i + 1, j + 1] * u * w


def g1(x, n):
    return float(gh(x, n))


def fits(x, n, top):
    """True where something this tall can stand at (x, n) without hiding any floor from the camera."""
    return top < float(cutaway(np.array([x]), np.array([n]))[0]) - 20


# --------------------------------------------------------------------------- the wall line (the layered face's foot)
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


def _wall_line():
    loops = sorted((np.asarray(l, float) for l in PL._trace(WALLREG, MX0, MZ0)), key=lambda l: -abs(PL._area(l)))
    l = loops[0]
    if PL._area(l) < 0:
        l = l[::-1]                                              # counter-clockwise: the room on the line's left
    P = resample_closed(smooth_closed(resample_closed(l, 5.0), 7.0), 16.0)
    P = np.roll(P, -int(np.argmin(P[:, 1])), axis=0)             # the seam at the passage's south end, where no wall stands
    T = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    Nn = np.stack([-T[:, 1], T[:, 0]], -1)                       # into the room
    Nn = smooth_closed(Nn / np.linalg.norm(Nn, axis=1, keepdims=True), 3.0)
    return P, Nn / np.linalg.norm(Nn, axis=1, keepdims=True)


WL, WN = _wall_line()
_seg = np.linalg.norm(np.diff(np.vstack([WL, WL[:1]]), axis=0), axis=1)
WS = np.concatenate([[0.0], np.cumsum(_seg)])                   # K + 1: the last is the loop's length
WLEN = float(WS[-1])
_WLX, _WNX = np.vstack([WL, WL[:1]]), np.vstack([WN, WN[:1]])


def wl_at(s):
    """The wall line's point and its normal (into the room) at arc length s."""
    s = np.asarray(s, float) % WLEN
    p = np.stack([np.interp(s, WS, _WLX[:, 0]), np.interp(s, WS, _WLX[:, 1])], -1)
    nn = np.stack([np.interp(s, WS, _WNX[:, 0]), np.interp(s, WS, _WNX[:, 1])], -1)
    return p, nn / np.maximum(np.linalg.norm(nn, axis=-1, keepdims=True), 1e-9)


def wall_s_of(x, n):
    """The arc length of the wall line's point nearest each (x, n)."""
    x, n = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(n, float))
    d = (x[:, None] - WL[None, :, 0]) ** 2 + (n[:, None] - WL[None, :, 1]) ** 2
    return WS[np.argmin(d, axis=1)]


def s_of(x, n):
    return float(wall_s_of(x, n)[0])


# the mouth: the columns where the wall crosses the tunnel, and the opening's shape (a round top on jambs)
CROSS = (WL[:, 1] > MOUTH_N - 40) & (tunnel_dist(WL[:, 0], WL[:, 1]) < THW + 70)
MOUTH_X = float(0.5 * (WL[CROSS, 0].min() + WL[CROSS, 0].max()))
MOUTH_HALF = float(0.5 * (WL[CROSS, 0].max() - WL[CROSS, 0].min()))
S_MOUTH = float(WS[:-1][CROSS].mean())
MOUTH_SPRING, MOUTH_CROWN = 470.0, 790.0


def _hcap():
    """How high the face may stand at each column: the cut-away (it may hide neither the walk nor the pool), stepping
    down toward the camera, a little uneven; and, across the mouth, where the opening's top is."""
    back = WL - WN * 260.0
    hc = np.minimum(np.minimum(cutaway_walk(WL[:, 0], WL[:, 1]), cutaway_walk(back[:, 0], back[:, 1])), ncap(WL[:, 1]))
    hc = np.where(CROSS, ncap(WL[:, 1]), hc)
    hc = np.minimum(hc, 2600.0)
    for k in range(1, 7):
        hc = np.minimum(hc, np.minimum(np.roll(hc, k), np.roll(hc, -k)))
    hc = smooth_closed(hc[:, None], 5.0)[:, 0]
    hc = hc * (0.92 + 0.16 * B.fbm(WS[:-1] / 300.0 + 4, np.zeros(len(hc)) + 2, 3, 61))
    dx = (WL[:, 0] - MOUTH_X) / (MOUTH_HALF * 0.9)
    hb = np.where(CROSS, MOUTH_SPRING + (MOUTH_CROWN - MOUTH_SPRING) * np.sqrt(np.clip(1 - dx ** 2, 0, 1)), -200.0)
    return hc, hb


HCAP, HBOT = _hcap()
OVER = smooth_closed(np.clip(-WN[:, 1], 0, 1)[:, None], 10.0)[:, 0] * 0.75 + 0.25     # the wall that faces the camera arches most


def _col(a, s):
    return np.interp(np.asarray(s, float) % WLEN, WS, np.append(a, a[0]))


def hcap_at(s):
    return _col(HCAP, s)


# --------------------------------------------------------------------------- the rock: one bedding for the whole hall
HALL_ROCK = ["#4c4650", "#544c57", "#443e49", "#5a525e", "#4a444e", "#504a54"]   # the cave's violet-grey (lib.CAVE_ROCK), a
# breath greyer: under the glowworms' teal a stronger violet went periwinkle
HALL_CALCITE = ["#8c8692", "#7e7886", "#98929c", "#747080"]                     # dripstone's skin, as the glowworms light it
FOOT_CALCITE = ["#6e6a78", "#666270", "#787482"]                               # and beside a crystal, where the pale one went white
HALL_DARK = ["#3a363e", "#403a43", "#353039", "#443e48"]                        # the same rock out of the light (the land in front)
ST = A.Strata(B, np.random.default_rng(316080), 3400.0, x0=-600.0, x1=WLEN + 600.0, band=(110.0, 400.0), joint=(900.0, 2600.0),
              unjointed=0.85, joint_depth=14.0, joint_width=14.0, warp=90.0, dip=0.03, pinch=150.0, ledge_floor=-0.35,
              colours=HALL_ROCK)
H0 = 500.0
_crk = np.random.default_rng(316081)
CRACKS = [(float(s), float(_crk.uniform(0, 6))) for s in _crk.uniform(0, WLEN, 9)]


def lean(h, over):
    """The wall's section: it leans back to a man's height and a half, then arches over into the roof."""
    h = np.asarray(h, float)
    q = np.clip(h - 750.0, 0, None)
    return -0.10 * np.clip(h, 0, 700.0) + over * np.where(q < 800.0, 0.0003 * q * q, 192.0 + 0.48 * (q - 800.0))


def wall_off(s, h):
    """How far the face stands out into the room at (s, h): the bedding, the wall's big forms (buttresses, bays, a few
    deep cracks), a straight foot (it must not bulge over the walk), and its lean."""
    s, h = np.broadcast_arrays(np.asarray(s, float), np.asarray(h, float))
    o = ST.offset(s, h + H0)
    mass = (120 * (B.fbm(s / 640.0 + 2, h / 900.0 + 7, 3, 91) - 0.5) * 2 + 45 * np.sin(s / 260.0 + 1.6 * np.sin(h / 640.0))
            + 22 * np.sin(s / 97.0 + h / 410.0)
            + 26 * np.sin(s / 47.0 + 2.2 * np.cos(h / 39.0)) + 16 * np.sin(h / 43.0 - s / 71.0)   # the first pass's flutes
            + 40 * (B.fbm(s / 140.0 + 3, h / 140.0 + 9, 4, 17) - 0.5))
    for sf, ph in CRACKS:
        w = 34 + 22 * np.sin(h / 170.0 + ph)
        mass = mass - 105 * np.exp(-((s - sf - 40 * np.sin(h / 300.0 + ph)) / w) ** 2)
    o = o + mass
    foot = A.smoothstep((h - 330.0) / 380.0)
    o = o * foot + np.clip(o, -70.0, 14.0) * (1 - foot)
    return o + lean(h, _col(OVER, s))


def wall_xyz(s, h, extra=0.0):
    p, nn = wl_at(s)
    o = wall_off(s, h) + extra
    return np.stack([p[..., 0] + nn[..., 0] * o, p[..., 1] + nn[..., 1] * o, np.broadcast_to(np.asarray(h, float), np.shape(o))], -1)


def on_wall(Q, rad):
    """Put points onto the face (a root's ``follow``): at the foot they lie on the floor, half sunk."""
    Q = np.array(Q, float)
    r = np.broadcast_to(np.asarray(rad, float), (len(Q),))
    s = wall_s_of(Q[:, 0], Q[:, 1])
    P = wall_xyz(s, Q[:, 2], r * 0.3)
    low = P[:, 2] < r * 0.3
    P[low, 2] = np.maximum(P[low, 2], r[low] * -0.2)
    return P


# --------------------------------------------------------------------------- roots on the walls
def wall_root_specs():
    """Roots on the walls as (s, h) lines: (points (k, 2), radius, run along the foot (signed length) or 0). They come
    down from the wood above; the thick ones gather over the tunnel's mouth and go down it (the Root Stair is below)."""
    rng = np.random.default_rng(316082)
    sw, se = s_of(590, 900), s_of(1010, 900)                      # the tunnel's west and east jambs (s falls going in on the west)
    specs = ((s_of(60, 1100), 30, sw + 60, 640, 0), (s_of(420, 1000), 22, S_MOUTH + 40, 880, 0),
             (se - 520, 34, se - 80, 0, 300), (se - 1100, 18, se - 900, 900, 0),
             (s_of(-420, 1150), 20, s_of(-560, 1150), 0, 380), (s_of(-900, 700), 15, s_of(-880, 520), 620, 0),
             (s_of(-800, -200), 22, s_of(-790, -520), 0, -360), (s_of(1080, -300), 16, s_of(1090, -120), 760, 0),
             (s_of(-150, 1150), 13, s_of(-60, 1150), 1050, 0))
    out = []
    for (s_top, r0, s_end, h_end, run) in specs:
        k = 10
        t = np.linspace(0, 1, k)
        h_top = min(2350.0, float(hcap_at(s_top)) - 30.0)
        hs = h_top + (h_end - h_top) * t
        amp, fr, ph = rng.uniform(90, 190), rng.uniform(4.0, 7.0), rng.uniform(0, 6.3)
        ss = s_top + (s_end - s_top) * t ** 1.4 + amp * np.sin(t * fr + ph) * (1 - t) ** 0.8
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


def build_wall_roots():
    rng = np.random.default_rng(316083)
    for P2, r0, run in WALL_ROOTS:
        ss, hs = P2[:, 0], P2[:, 1]
        if run:
            ext = np.linspace(0, run, 6)[1:]
            ss = np.concatenate([ss, ss[-1] + ext])
            hs = np.concatenate([hs, np.full(len(ext), 0.0)])
        pts = wall_xyz(ss, hs, r0 * 0.3)
        nrm = wl_at(np.array([float(np.mean(ss))]))[1][0]
        A.root(B, mb, rng, pts, r0, r0 * (0.55 if run else 0.2), knots=5, wander=0.45, rootlets=int(r0 / 6),
               rootlet_len=(140.0, 360.0), follow=on_wall, sides=9 if r0 > 18 else 7, normal=(nrm[0], nrm[1], 0.0), hairs=2,
               colours=A.ROOT_BARK)


# --------------------------------------------------------------------------- the walls
WH = np.concatenate([np.arange(-200.0, 0.0, 40.0), np.arange(0.0, 2640.0, 15.0)])


def build_walls():
    K = len(WL)
    cols = np.arange(K + 1) % K                                       # the loop closed: the last column is the first again
    s = WS.copy()
    hc, hb = HCAP[cols], HBOT[cols]
    Sg = np.broadcast_to(s[None, :], (len(WH), K + 1))
    Hg = np.clip(WH[:, None], hb[None, :], np.maximum(hc, hb + 1)[None, :])
    O = wall_off(Sg, Hg)
    col = ST.colour(Sg, Hg + H0) * 0.8
    dO = np.gradient(wall_off(Sg, np.broadcast_to(WH[:, None], Sg.shape)), WH, axis=0)
    ledge = np.clip(-dO * 1.1, 0, 1)[..., None]                       # a bed's top (it steps back going up): paler, dusty
    under = np.clip((dO - 0.3) * 1.0, 0, 1)[..., None]                # an undercut: dark
    col = col * (1 + 0.18 * ledge) * (1 - 0.3 * under)
    low = np.clip(1 - Hg / 460.0, 0, 1)[..., None]                    # damp: a green-grey bloom low on the walls
    col = col * (1 - 0.3 * low) + hexc("#343c3a") * (0.3 * low)
    streak = np.zeros(Sg.shape)                                       # flowstone: pale streaks under some ledges
    srng = np.random.default_rng(316084)
    for sx in srng.uniform(0, WLEN, 40):
        w = srng.uniform(18, 50)
        top = srng.uniform(300, 1900)
        streak = np.maximum(streak, np.clip(1 - np.abs(Sg - sx - 14 * np.sin(Hg / 130.0)) / w, 0, 1)
                            * np.clip((top - Hg) / 260.0, 0, 1) * np.clip((Hg - top + 900) / 500.0, 0, 1))
    col = col * (1 - 0.3 * streak[..., None]) + pick(srng, HALL_CALCITE, 1, 0.0)[0] * (0.3 * streak[..., None])
    col = col * (1 - 0.4 * wall_root_stain(Sg, Hg)[..., None])
    P, Nn = wl_at(Sg)
    V = np.stack([P[..., 0] + Nn[..., 0] * O, P[..., 1] + Nn[..., 1] * O, Hg], -1)
    # the top: a shelf of rock running back from the face's top edge to the land behind it
    top = V[-1].copy()
    top[:, :2] -= Nn[-1] * (SKIN_BACK + 160.0)
    V = np.concatenate([V, top[None]], 0)
    col = np.concatenate([col, col[-1:] * 0.9], 0)
    nh, nk = V.shape[:2]
    i, j = np.meshgrid(np.arange(nh - 1), np.arange(nk - 1), indexing="ij")
    stand = np.minimum(hc[:-1], hc[1:]) > 250.0                       # the columns where a wall stands at all
    hlo = WH.copy()
    hlo[-1] = -1e9                                                    # the shelf's row: wherever a wall stands
    hhi = np.append(WH[1:], 1e9)
    keep = (stand[None, :] & (hlo[:, None] < np.maximum(hc[:-1], hc[1:])[None, :])
            & (hhi[:, None] > np.minimum(hb[:-1], hb[1:])[None, :]))
    a = i * nk + j
    q = np.stack([a, a + nk, a + nk + 1, a + 1], -1)[keep]            # rows run up, the room on the line's left
    A.add_quads(mb("wall"), V.reshape(-1, 3), col.reshape(-1, 3), q.reshape(-1, 4))
    # the tunnel's roof, which nobody sees: it keeps the hall's light out of the tunnel
    roof = B.MB()
    roof.add([(MOUTH_X - 700, MOUTH_N - 10, MOUTH_CROWN + 60), (MOUTH_X + 700, MOUTH_N - 10, MOUTH_CROWN + 60),
              (MOUTH_X + 700, 2900, MOUTH_CROWN + 60), (MOUTH_X - 700, 2900, MOUTH_CROWN + 60)], hexc("#0c0a0e"), quads=[(3, 2, 1, 0)])
    roof.build("tunnel_roof", MATS["rock"], camera=False)


# --------------------------------------------------------------------------- crystals
CRYSTAL_LIGHT = (0.8, 0.87, 1.0)                 # paler than the crystals (the Root Stair's): a strong blue turns every lit pixel blue
DEEP_CRYSTAL = ["#4a84c4", "#5a98d8", "#3e72b0", "#70aae0", "#4c98b4"]


def crystal_cluster(p, axis, size, n_clusters=3, light=450.0, name="Crystal", base=True, out=0.0, piece=0):
    p = np.asarray(p, float)
    axis = np.asarray(axis, float)
    if base:
        B.blobs(mb("rock", piece), [p - axis * 30], (size * 0.5, size * 0.45, size * 0.24), pick(RNG, HALL_ROCK, 1)[0] * 0.8, RNG,
                lump=0.25)
    for _ in range(n_clusters):
        A.crystals(B, mb, RNG, p + RNG.normal(0, size * 0.16, 3) * (1, 1, 0.4), int(RNG.integers(3, 7)), size * RNG.uniform(0.5, 1.0),
                   axis=axis, spread=0.4, colours=DEEP_CRYSTAL, piece=piece)
    if light:
        ax = axis / np.linalg.norm(axis)
        q = p + ax * size * 0.6 + np.array([ax[0], ax[1], 0.0]) * out + np.array([0.0, -40.0, 30.0])
        S.point(f"{name}_{p[0]:.0f}_{p[1]:.0f}", tuple(q), colour=CRYSTAL_LIGHT, power=light * 0.5, radius=0.6)


def build_crystals():
    # at the walls' feet where a walker is always in front of them (the back wall, the pool's far side, the chest's
    # nook); at a side wall's foot a walker further up the room would be drawn over one, so there the camera's test
    # picks the lowest height up the wall that passes, else it is left out
    for (x, n, size, power) in ((-330, 1170, 250, 520), (250, 1150, 290, 600), (-1160, 640, 230, 420), (-600, 1040, 220, 460),
                                (1180, 120, 230, 420), (-800, -900, 210, 380), (1100, -620, 190, 320), (-1330, 200, 170, 0)):
        s = s_of(x, n)
        nn = wl_at(np.array([s]))[1][0]
        for h in (30.0, 620.0, 800.0, 1000.0, 1200.0):
            if h > hcap_at(s) - size:
                continue
            P = wall_xyz(np.array([s]), np.array([h]), 12.0)[0]
            axis = np.array([nn[0] * (0.3 if h < 100 else 0.8), nn[1] * (0.3 if h < 100 else 0.8), 1.0])
            if not HIDES(P[0] + nn[0] * size * 0.3, P[1] + nn[1] * size * 0.3, size * 0.45, top=h + size, up=max(h - 60, 0.0)):
                break
        else:
            print(f"wall crystal at ({x}, {n}) would stand in front of the walk; left out")
            continue
        print(f"wall crystal at ({x}, {n}): {h:.0f} up the wall")
        crystal_cluster(P, axis, size, light=power, name="WallCrystal", out=200.0, base=h < 100)
    rng = np.random.default_rng(316085)                            # small ones in the walls' cracks, higher up
    for _ in range(46):
        s = rng.uniform(0, WLEN)
        h = rng.uniform(260, 1900)
        if abs(s - S_MOUTH) < 420 or h > hcap_at(s) - 150:
            continue
        P = wall_xyz(np.array([s]), np.array([h]), 0.0)[0]
        nn = wl_at(np.array([s]))[1][0]
        if HIDES(P[0], P[1], 90.0, top=h + 150, up=h - 30):
            continue
        A.crystals(B, mb, rng, P, int(rng.integers(2, 5)), rng.uniform(60, 130), axis=(nn[0], nn[1], 0.8), spread=0.6,
                   colours=DEEP_CRYSTAL)


# --------------------------------------------------------------------------- the glowworms
WORM_LIGHT = (0.5, 0.93, 0.8)                     # a strong teal turned the whole back wall mint
BACK_S = (s_of(1010, 900), s_of(-900, 900))       # the back wall, the tunnel's east jamb round to the chest's nook
POOL_S = (s_of(-1000, 700), s_of(-1340, 0))       # the wall round the pool's far side


def _in_run(s, run, soft=350.0):
    a, b = run
    return np.clip((s - a) / soft + 1, 0, 1) * np.clip((b - s) / soft + 1, 0, 1)


def build_glowworms():
    """Thousands of them, in drifts: under the beds that stand out of the walls and under the walls' overhang, thickest
    on the back wall and round the pool; the teal light they throw on the rock; a soft glow in the air before the
    thickest drifts."""
    rng = np.random.default_rng(316086)
    M = 60000
    s = rng.uniform(0, WLEN, M)
    h = rng.uniform(330, 2350, M)
    dodh = (wall_off(s, h + 14) - wall_off(s, h - 14)) / 28.0
    drift = A.smoothstep((B.fbm(s / 820.0 + 5, h / 300.0 + 2, 3, 41) - 0.43) / 0.2)
    fine = 0.35 + 0.65 * A.smoothstep((B.fbm(s / 150.0 + 9, h / 90.0 + 4, 2, 43) - 0.35) / 0.3)
    focus = _in_run(s, (BACK_S[0], POOL_S[1]))
    p, _nn = wl_at(s)
    near = np.clip((p[:, 1] + 900) / 700.0, 0, 1)                     # few on the walls nearest the camera
    dens = drift * fine * (0.22 + 0.78 * focus) * (0.25 + 0.75 * near)
    dens = dens * np.where(dodh > 0.22, 1.0 + 2.5 * np.clip((dodh - 0.22) / 0.4, 0, 1), np.clip((h - 620) / 200.0, 0, 1) * 0.25)
    ok = (rng.uniform(0, 1, M) < dens * 0.9) & (h < hcap_at(s) - 60) & (np.abs(s - S_MOUTH) > MOUTH_HALF + 40)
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
    # their light on the rock, and a glow in the air before the thickest drifts
    bins = np.floor(s / 420.0).astype(int)
    k = 0
    for b in np.unique(bins):
        m = bins == b
        if m.sum() < 40:
            continue
        sm, hm = float(np.mean(s[m])), float(np.median(h[m]))
        q = wall_xyz(np.array([sm]), np.array([hm - 120]), 300.0)[0]
        S.point(f"Glowworms{k}", tuple(q), colour=WORM_LIGHT, power=float(np.clip(20 + m.sum() * 0.3, 30, 150)), radius=1.6)
        c = wall_xyz(np.array([sm]), np.array([hm]), 120.0)[0]
        A.halo_disc(mb("halo"), c, float(np.clip(260 + m.sum() * 1.2, 300, 620)), CAM[[0, 2, 1]] - c)
        k += 1
    # under the arch: a curtain of them in the tunnel mouth's dark
    k = 34
    xs = rng.uniform(PM.ARCH_LEGS[0][0] + 150, PM.ARCH_LEGS[1][0] - 150, k)
    ns = np.full(k, AZ - 50.0) + rng.uniform(-50, 60, k)
    A.glowworms(B, mb, rng, np.stack([xs, ns, rng.uniform(720, 790, k)], -1), np.broadcast_to(np.array([0.0, -1.0, 0.0]), (k, 3)),
                piece=PIECE["arch"], thread=(20.0, 150.0), bead=(4.5, 7.5), silk_r=0.6)
    # and down the tunnel, on its walls: the way on is not black
    for (x, n, hh, kk) in ((690, 1500, 420, 26), (1060, 1750, 520, 30), (760, 2050, 380, 22)):
        a = np.stack([x + rng.normal(0, 60, kk), n + rng.normal(0, 150, kk), hh + rng.normal(0, 110, kk)], -1)
        A.glowworms(B, mb, rng, a, np.zeros((kk, 3)), thread=(10.0, 60.0), bead=(5.0, 8.0), mat="glowdim", silk_r=0.6)


def build_pool():
    t = np.linspace(0, 2 * math.pi, 48, endpoint=False)
    rim = np.stack([PCX + PRX * 1.3 * np.cos(t), PCZ + PRZ * 1.2 * np.sin(t), np.full(len(t), -28.0)], -1)
    v = np.vstack([rim, [(PCX, PCZ, -28.0)]])
    k = len(rim)
    mb("water").add(v, (1, 1, 1), tris=[(i, (i + 1) % k, k) for i in range(k)])
    for kk in range(26):                                             # a pale calcite rim on the walk's side, lumps of it
        a = 2 * math.pi * kk / 26 + RNG.uniform(-0.08, 0.08)
        px, pn = PCX + PRX * 1.06 * math.cos(a), PCZ + PRZ * 1.04 * math.sin(a)
        if dist_at(px, pn) < 60 or math.cos(a) < 0.1 or kk % 2:
            continue
        r = RNG.uniform(40, 90)
        B.blobs(mb("rock"), [(px, pn, -18)], (r, r * 0.8, r * 0.3), pick(RNG, HALL_CALCITE, 1, 0.06)[0] * 0.7, RNG, lump=0.2)
    # a shelf of rock over the pool's far end, and the glowworms that hang from it over the water (which reflects them)
    rng = np.random.default_rng(316087)
    s = s_of(PCX - 40, PCZ + PRZ * 1.25)
    p, nn = wl_at(np.array([s]))
    c = np.array([p[0][0] + nn[0][0] * 60, p[0][1] + nn[0][1] * 60, 400.0])
    A.rock_block(B, mb, rng, c, (230, 190, 55), cuts=9, flat_top=0.8, colours=HALL_ROCK, mat="rock")
    A.rock_block(B, mb, rng, c + (150, 40, -60), (120, 110, 50), cuts=7, flat_top=0.8, colours=HALL_ROCK, mat="rock")
    kk = 150
    a = np.stack([c[0] + rng.uniform(-200, 200, kk), c[1] + rng.uniform(-170, 60, kk) * 1.0, np.full(kk, c[2] - 40.0)], -1)
    a[:, :2] += nn[0] * rng.uniform(-10, 60, kk)[:, None]
    A.glowworms(B, mb, rng, a[:40], np.zeros((40, 3)), thread=(40.0, 260.0), bead=(6.0, 9.0), silk_r=0.6)
    A.glowworms(B, mb, rng, a[40:], np.zeros((kk - 40, 3)), thread=(20.0, 220.0), bead=(3.6, 6.0), mat="glowdim", silk_r=0.6)


# --------------------------------------------------------------------------- dripstone, stones
def clear_of_pieces(x, n, r=350.0):
    return (math.hypot(x - AX, n - AZ) > r + 150 and math.hypot(x - FX, n - FN) > r and math.hypot(x - LX, n - LN) > r
            and math.hypot(x - SX, n - SN) > r and pool_e(x, n) > 1.5)


def build_dripstone():
    rng = np.random.default_rng(316088)
    # stalagmites at the walls' feet, each tested against the walk
    made, spots = 0, []
    for _ in range(140):
        s = rng.uniform(0, WLEN)
        if hcap_at(s) < 500 or abs(s - S_MOUTH) < 520:
            continue
        p, nn = wl_at(np.array([s]))
        x, n = p[0] + nn[0] * rng.uniform(18, 34)
        hh, r = rng.uniform(180, 460), rng.uniform(55, 105)
        if not clear_of_pieces(x, n, 240) or HIDES(x, n, r, top=hh) or any(math.hypot(x - u, n - v) < 330 for u, v in spots):
            continue
        spots.append((x, n))
        A.dripstone(B, mb, rng, (x, n, -10), hh, r, knobs=int(hh / 110), colours=HALL_ROCK, calcite=FOOT_CALCITE)
        if rng.uniform() < 0.5:
            a = rng.uniform(0, 2 * math.pi)
            x2, n2 = x + math.cos(a) * r * 1.3, n + math.sin(a) * r * 1.3
            if dist_at(x2, n2) > 0 and not HIDES(x2, n2, r * 0.6, top=hh * 0.5):
                A.dripstone(B, mb, rng, (x2, n2, -10), hh * rng.uniform(0.3, 0.6), r * 0.6, colours=HALL_ROCK, calcite=FOOT_CALCITE)
        made += 1
        if made >= 11:
            break
    # stalactites under the walls' overhang and under the beds that stand out, in clusters
    made = 0
    for _ in range(400):
        s = rng.uniform(0, WLEN)
        h = rng.uniform(820, 2100)
        if h > hcap_at(s) - 80 or abs(s - S_MOUTH) < 300:
            continue
        if (wall_off(s, h + 14) - wall_off(s, h - 14)) / 28.0 < 0.3:
            continue
        nn = wl_at(np.array([s]))[1][0]
        for k in range(int(rng.integers(2, 6))):
            ss, hh = s + rng.normal(0, 60), h + rng.normal(0, 30)
            c = wall_xyz(np.array([ss]), np.array([hh]), -6.0)[0]
            ln = rng.uniform(90, 360) * (1.0 if k == 0 else 0.6)
            A.dripstone(B, mb, rng, c + np.array([nn[0], nn[1], 0.0]) * rng.uniform(0, 30), ln, ln * rng.uniform(0.09, 0.15) + 8,
                        down=True, colours=HALL_ROCK, calcite=HALL_CALCITE)
        made += 1
        if made >= 34:
            break


def build_front():
    """The cut-away rock in front, either side of the way in: blocks fallen from the walls and stubs of dripstone, low
    (nothing here may hide the floor behind it) and dark."""
    rng = np.random.default_rng(316089)
    dark = HALL_DARK
    for (x, n) in S.scatter(26, (-1900, -2700, 1900, -1250), min_dist=130, max_dist=900, spacing=230):
        if not clear_of_pieces(x, n, 330):
            continue
        sz = rng.uniform(70, 190)
        z = g1(x, n)
        if not fits(x, n, z + sz * 0.9):
            continue
        if rng.uniform() < 0.7:
            A.rock_block(B, mb, rng, (x, n, z + sz * 0.3), (sz * rng.uniform(0.9, 1.4), sz * rng.uniform(0.7, 1.0), sz * rng.uniform(0.5, 0.8)),
                         cuts=10, flat_top=0.8, colours=dark, mat="rock")
        else:
            A.dripstone(B, mb, rng, (x, n, z - 10), sz * 1.6, sz * 0.4, knobs=2, colours=HALL_ROCK, calcite=HALL_CALCITE)


def build_floor():
    """Gravel on the floor, close to its own colour; stones where it meets the walls."""
    k = 260
    x, n = RNG.uniform(-1200, 1300, k), RNG.uniform(-2300, 1500, k)
    d = dist_at(x, n)
    ok = (d < 1) & (pool_e(x, n) > 1.2) & (np.hypot(x - SX, n - SN) > 200)
    x, n = x[ok], n[ok]
    r = RNG.uniform(5, 13, len(x))
    B.blobs(mb("rock"), np.stack([x, n, gh(x, n) + 1], -1), np.stack([r, r * 0.85, r * 0.4], -1),
            pick(RNG, A.CAVE_FLOOR, len(x), 0.06) * 0.92, RNG, lump=0.25, rings=3, segs=6)
    k = 380
    x, n = RNG.uniform(-1500, 1500, k), RNG.uniform(-2400, 1600, k)
    d = dist_at(x, n)
    ok = (d > 4) & (d < 42) & (pool_e(x, n) > 1.3) & (gh(x, n) < 60) & ~((n > 900) & (tunnel_dist(x, n) < THW + 60))
    x, n = x[ok], n[ok]
    r = RNG.uniform(16, 46, len(x))
    keep = [i for i in range(len(x)) if not HIDES(x[i], n[i], r[i], top=r[i] * 0.8)]
    x, n, r = x[keep], n[keep], r[keep]
    B.blobs(mb("rock"), np.stack([x, n, gh(x, n)], -1), np.stack([r, r * 0.8, r * 0.5], -1),
            pick(RNG, HALL_ROCK, len(x), 0.08) * 0.8, RNG, lump=0.25, rings=4, segs=7)


# --------------------------------------------------------------------------- the four front pieces
def build_pieces():
    # 10: the left-foreground stalagmite column
    z = g1(LX, LN)
    for (dx, dn, h, r) in ((0, 0, 820, 185), (-170, -60, 560, 115), (150, -90, 380, 92), (60, 120, 300, 70)):
        A.dripstone(B, mb, RNG, (LX + dx, LN + dn, z - 10), h, r, piece=PIECE["column"], flutes=0.24, knobs=int(h / 70),
                    colours=HALL_ROCK, calcite=HALL_CALCITE)
    B.blobs(mb("rock", PIECE["column"]), [(LX, LN, z - 30)], (420, 320, 140), pick(RNG, HALL_ROCK, 1)[0] * 0.7, RNG, lump=0.25)
    # 11: the right-foreground crystal cluster, on a block of the wall's rock
    z = g1(FX, FN) - 20
    A.rock_block(B, mb, RNG, (FX, FN, z + 40), (300, 240, 150), piece=PIECE["crystals"], cuts=10, flat_top=0.8,
                 colours=HALL_DARK, mat="rock")
    for _ in range(4):
        A.crystals(B, mb, RNG, (FX + RNG.uniform(-100, 100), FN + RNG.uniform(-70, 70), z + 110), int(RNG.integers(4, 7)),
                   RNG.uniform(240, 400), spread=0.4, piece=PIECE["crystals"], colours=DEEP_CRYSTAL)
    S.point("CrystalFront", (FX - 80, FN + 160, z + 420), colour=CRYSTAL_LIGHT, power=240.0, radius=0.6)
    # 12: the stalagmite in the middle of the floor
    A.dripstone(B, mb, RNG, (SX, SN, -10), 840, 140, piece=PIECE["stalagmite"], flutes=0.24, knobs=12, colours=HALL_ROCK, calcite=HALL_CALCITE)
    A.dripstone(B, mb, RNG, (SX + 85, SN + 70, -10), 430, 82, piece=PIECE["stalagmite"], knobs=5, colours=HALL_ROCK, calcite=HALL_CALCITE)
    A.dripstone(B, mb, RNG, (SX - 90, SN + 40, -10), 210, 60, piece=PIECE["stalagmite"], colours=HALL_ROCK, calcite=HALL_CALCITE)
    B.blobs(mb("rock", PIECE["stalagmite"]), [(SX - 30, SN - 10, -40)], (270, 250, 80), pick(RNG, HALL_ROCK, 1)[0], RNG,
            lump=0.3, rings=6, segs=14)
    # 13: the rock arch over the tunnel's mouth: blocks of the wall's rock, a root over its lintel
    arch = PIECE["arch"]
    LR = float(PM.ARCH_LEG_R)
    (llx, _), (rlx, _) = PM.ARCH_LEGS
    rk = HALL_ROCK
    for (bx, bz), sg in zip(PM.ARCH_LEGS, (1, -1)):
        A.rock_block(B, mb, RNG, (bx, bz, 170), (LR * 1.12, LR * 1.05, 215), piece=arch, cuts=10, flat_top=0.85, colours=rk, mat="rock")
        A.rock_block(B, mb, RNG, (bx + sg * 14, bz - 8, 500), (LR * 1.0, LR * 0.95, 175), piece=arch, cuts=10, flat_top=0.85, colours=rk,
                     mat="rock")
        A.rock_block(B, mb, RNG, (bx + sg * 60, bz - 4, 760), (LR * 1.12, LR * 0.95, 130), piece=arch, cuts=9, flat_top=0.85, colours=rk,
                     mat="rock")
        B.blobs(mb("rock", arch), [(bx, bz - 40, 20)], (LR * 1.25, LR * 1.1, 70), hexc(rk[0]) * 0.9, RNG, lump=0.25)
    for (cx, cz, sz) in (((llx + AX) / 2 - 10, 905, (215, 150, 105)), (AX, 960, (240, 160, 115)), ((rlx + AX) / 2 + 10, 905, (215, 150, 105)),
                         (AX - 60, 1120, (400, 175, 95))):
        A.rock_block(B, mb, RNG, (cx, AZ + 4, cz), sz, piece=arch, cuts=10, flat_top=0.82, colours=rk, mat="rock")
    rng = np.random.default_rng(316090)
    # the root that comes down the back wall and over the lintel, its end hanging in the mouth; and one down the east leg
    A.root(B, mb, rng, [(llx - 120, AZ - 40, 1330), (llx + 60, AZ - 150, 1190), (AX - 60, AZ - 178, 1085), (AX + 150, AZ - 170, 930),
                        (AX + 110, AZ - 150, 720), (AX + 150, AZ - 140, 560)], 44, 7, piece=arch, knots=5, wander=0.4, rootlets=3,
           rootlet_len=(120.0, 260.0), hairs=14, sides=9)
    A.root(B, mb, rng, [(rlx + 90, AZ - 30, 1220), (rlx + 30, AZ - 150, 1010), (rlx - 40, AZ - 150, 700), (rlx + 30, AZ - 152, 380),
                        (rlx - 10, AZ - 150, 120)], 26, 9, piece=arch, knots=4, wander=0.4, rootlets=2, hairs=3, sides=8)
    for t, ln in ((0.2, 300), (0.52, 170), (0.8, 240)):                        # rootlets hanging under the lintel, unlike lengths
        rx = llx + LR + 60 + (rlx - llx - 2 * LR - 120) * t
        A.root(B, mb, rng, [(rx, AZ - 60, 850), (rx + rng.normal(0, 20), AZ - 80, 850 - ln * 0.5), (rx + rng.normal(0, 30), AZ - 86, 850 - ln)],
               11, 2.5, piece=arch, knots=1, wander=0.5, hairs=4, sides=6, per=4)


# --------------------------------------------------------------------------- materials, light, render
def spot(name, pos, target, angle_deg, blend, colour, power, radius=0.8):
    """A spot light from ``pos`` toward ``target`` (world units): light that falls on one place (the Root Stair's)."""
    import bpy
    from mathutils import Vector
    ld = bpy.data.lights.new(name, "SPOT")
    ld.energy, ld.color, ld.shadow_soft_size = power, colour, radius
    ld.spot_size, ld.spot_blend = math.radians(angle_deg), blend
    ob = bpy.data.objects.new(name, ld)
    ob.location = tuple(float(v) * BB.SCALE for v in pos)
    ob.rotation_euler = Vector(np.asarray(target, float) - np.asarray(pos, float)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(ob)


MATS = {
    "cave": A.mat_cave(B), "rock": A.mat_cave(B, "rock", floor_mask=False), "wall": A.mat_cave(B, "wall", floor_mask=False, cracks=0.5),
    "crystal": A.mat_crystal(B, glow=0.22), "bark": B.mat_bark(), "water": A.mat_water(B, ripple=0.1, colours=("#0a1418", "#141c22")),
    "glowworm": B.mat_emit("glowworm", "#9af6de", 5.0), "glowdim": B.mat_emit("glowdim", "#6ee0c4", 1.8),
    "silk": B.mat_rough("silk", 4.0, 0.1, rough=0.4, bump=0.0),
    "halo": A.mat_halo(B, colour=(0.35, 0.9, 0.75), strength=0.035, power=2.4),
}


def main():
    import bpy
    S.world("#04050a", 0.03)
    build_ground()
    build_walls()
    build_wall_roots()
    build_crystals()
    build_glowworms()
    build_pool()
    build_dripstone()
    build_front()
    build_pieces()
    build_floor()
    for (mat, piece), m in MBS.items():
        ob = m.build(f"{mat}_{piece}", MATS[mat], pass_index=piece, shadow=mat not in ("halo",))
        if mat == "halo" and ob is not None:                    # seen by the camera only: it lights nothing
            ob.visible_diffuse = ob.visible_glossy = ob.visible_transmission = ob.visible_volume_scatter = False
    bpy.context.view_layer.pass_alpha_threshold = 0.5
    ceil = B.MB()                                    # the ceiling nobody sees: it keeps the light in the hall
    ceil.add([(-3700, -2800, 2800), (3900, -2800, 2800), (3900, 4600, 2800), (-3700, 4600, 2800)], hexc("#2a2430"),
             quads=[(3, 2, 1, 0)])
    ceil.build("ceiling", MATS["cave"], camera=False)
    # the daylight behind you: one cold pool on the passage's floor, and what it throws up the way in
    spot("Daylight", (-80, -3500, 1000), (-50, -1850, 0), 26.0, 0.8, (1.0, 0.93, 0.82), 5200.0, radius=1.5)
    S.area("CaveFill", (100, 0, 2500), 2600, colour=(0.5, 0.62, 0.9), power=20.0, aim=(0.0, 0.0, -1.0))
    S.point("TunnelBreath", (800, 1190, 330), colour=(0.45, 0.8, 0.85), power=420.0, radius=0.6)   # the way on: not black
    S.point("ArchWash", (AX, AZ - 330, 880), colour=WORM_LIGHT, power=130.0, radius=1.2)           # the arch's face
    S.area("PassageFill", (-80, -2500, 700), 900, colour=(0.8, 0.88, 1.0), power=180.0, aim=(0.0, 0.6, -0.8))
    for ob in bpy.data.objects:                      # the wet floor and the pool mirror the glowworms, not the lamps that stand
        if ob.type == "LIGHT":                       # in for the daylight and the cave's dark
            ob.visible_glossy = False
    S.render()


main()

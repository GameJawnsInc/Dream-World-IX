"""HM_LAIR (31610) -- Bellroot Cave, the Root Chamber, the ART PASS: the boss room, made to read as the same room as its
battle arena (BBG_B316, battle 31611 HM_WARDEN, see README *The boss arena*).

    blender -b --factory-startup -P studies/village-cave-campaign/artpass/lair.py -- --tag art [--spp 160]
            [--res 100] [--save_blend 0]

Same camera (out/lair/cam.json, checked against the engine before it renders), same ground plan (plans/lair.py: the
chamber's disc, the tunnel, the throne's nest and the two knuckle notches cut out of it, the door, every spot), the same
front piece at the same place (the root arch over the tunnel, 10, its foot at (0, ARCH_Z)). Only the picture changes.
Writes out/lair/render_<tag>.npz; ``finish.py --room lair`` turns it into the room's art.

What the arena established, carried here: grey-violet layered rock; amber roots with lengthwise bark that RIDE the wall up
out of the floor's edge, and roots creeping out over the floor's rim; a floor of packed earth with patches and drying
cracks; spikes and rubble at the wall's foot; cool crystals in the wall; at the back the THRONE of braided roots with the
LAMP-STONE in it, a clean sphere pale gold at its heart to ember at its rim, with a warm glow; the three-strand ROOT ARCH
over the tunnel; violet shadows, and the light falling away from the stone into violet-black.
What the arena's look-pass left for this one, fixed here: the roots' flared feet read as boots (here a root's foot DIVIDES
into tapering roots that spread over the floor and sink, ``lib.root_flare``); the throne's bowl was a plain lathe (here it
is woven of roots, a basket under the stone with fingers curling up round it); a thin dark slit under the throne's nest
(here the nest is a mound of the floor itself, coiled with roots that spill over its edge onto the floor).

The land: the plan's walkable floor flat at 0 (the nest a low mound), the walls one face of layered rock (``A.Strata``)
hung along a wall line that runs up the tunnel's west side, round the chamber (standing back in an alcove for the throne)
and down the tunnel's east side. The wall leans back as it climbs, as the blockout's did (vertical at the foot, 520 back
at 2600). Toward the camera it may not stand taller than the camera's line over the walk behind it (``cutaway``): there it
is a low lip, and a bank of rock reaches back from its top. Nothing in plans/ or blockout/scenes/ changed; the battle
arena is baked from blockout/scenes/lair.py and is untouched.

THE LIGHT is the stone's, falling away into the room's violet: the stone itself (``lib.mat_orb``: what the camera sees, and
a weaker lamp for everything else), a lamp in front of it for the throne, a warm spot pooling on the floor before it (an
omni lamp strong enough for the floor lit the walls, which face it, brighter than the floor it grazes), a weak violet fill
from above, a cool glimmer down the tunnel. The glow round the stone is an additive disc the passes see through. Roots far
from the stone are darker in their own colour too. No light layers: nobody can stand behind the stone (finish.py's
``--value-pos`` and ``--violet`` keep the falloff and the violet shadows through the grade; README, *Root Chamber*).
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

S = BB.Stage("lair")
RNG = np.random.default_rng(31610)
K = S.room.plan()                        # the plan module: CX, CZ, CR, THRONE, ARCH_Z, WARDEN, KNUCKLES
CX, CZ, CR = K.CX, K.CZ, K.CR
TX, TZ = K.THRONE
ARCH_Z = K.ARCH_Z
KNUCKLES = K.KNUCKLES
ORB = np.array([TX, TZ - 20.0, 640.0])   # scenes/lair.py's lamp-stone: the arena's stands at the same spot
ORB_R = 200.0
PIECE = {name: pid for pid, (name, _foot) in S.plan.pieces.items()}     # arch 10
PROJECT, HIDES = A.occluder(S)
CAM = np.asarray(S.cam["ff9"]["pos"], float)
CAMX, CAMH, CAMZ = CAM[0], CAM[1], CAM[2]
MBS = {}


def mb(mat, piece=0):
    return MBS.setdefault((mat, piece), B.MB())


# =========================================================================== the plan
NPZ = S.npz
X0, Z0, CELL = float(NPZ["x0"]), float(NPZ["z0"]), float(NPZ["cell"])
MASK, DIST = NPZ["mask"], NPZ["dist"]
MH, MW = MASK.shape
OUTLINE = np.asarray(NPZ["loops"][0], float)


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


def cutaway(x, n):
    """The highest a thing at (x, n) may stand without hiding any walkable floor behind it from the camera (depths.py's)."""
    x, n = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(n, float))
    vx, vz = x - CAMX, n - CAMZ
    dp = np.hypot(vx, vz)
    ux, uz = vx / np.maximum(dp, 1e-6), vz / np.maximum(dp, 1e-6)
    first = np.full(np.shape(x), np.inf)
    for s in np.arange(20.0, 4200.0, 20.0):
        hit = walk_at(x + ux * s, n + uz * s) & ~np.isfinite(first)
        first = np.where(hit, s, first)
    with np.errstate(invalid="ignore"):
        allowed = CAMH * first / np.maximum(dp + first, 1.0)
    return np.where(np.isfinite(first), allowed * 0.82 - 30.0, np.inf)


def fits(x, n, top):
    return top < float(cutaway(x, n)[0]) - 20


def smooth(t):
    return A.smoothstep(t)


# =========================================================================== the wall line
# Up the tunnel's west side (on the ribbon's own line, 305 out from its middle), round the chamber at 35 past the floor's
# edge, standing back in an alcove round the throne, and down the tunnel's east side. The room is on the line's right.
RIB = PL.smooth_path(np.array([(0, -3000), (0, -2180), (-30, -1880), (0, -1500), (0, -1100)], float), 8)
ALCOVE = 340.0


def rib_x(z):
    order = np.argsort(RIB[:, 1])
    return np.interp(z, RIB[order, 1], RIB[order, 0])


def wall_ctrl():
    def mouth(z):                                    # the tunnel widens where it opens: the arch's feet stand on the floor
        return 185.0 * math.exp(-((z + 1430.0) / 160.0) ** 2)
    west = [(rib_x(z) - 305 - mouth(z) + 10 * math.sin(z / 190.0), z) for z in np.arange(-3000.0, -1380.0, 60.0)]
    circ = []
    for th in np.linspace(4.29, -1.15, 180):
        r = CR + 35 + ALCOVE * math.exp(-((th - math.pi / 2) / 0.3) ** 2) + 16 * math.sin(th * 9 + 0.4)
        circ.append((CX + r * math.cos(th), CZ + r * math.sin(th)))
    east = [(rib_x(z) + 305 + mouth(z) + 10 * math.sin(z / 170.0 + 1.0), z) for z in np.arange(-1380.0, -3000.0, -60.0)]
    return np.array(west + circ + east, float)


def resample_open(P, step):
    P = np.asarray(P, float)
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    arc = np.concatenate([[0.0], np.cumsum(seg)])
    m = max(2, int(arc[-1] / step) + 1)
    t = np.linspace(0, arc[-1], m)
    return np.stack([np.interp(t, arc, P[:, i]) for i in range(P.shape[1])], -1)


WL = resample_open(PL.smooth_path(wall_ctrl(), 4), 14.0)
_t = np.gradient(WL, axis=0)
_t /= np.linalg.norm(_t, axis=1, keepdims=True)
WN = np.stack([_t[:, 1], -_t[:, 0]], -1)                        # into the room (the line's right)
WS = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(WL, axis=0), axis=1))])
S_BACK = float(WS[np.argmax(WL[:, 1])])                         # the alcove's back, behind the throne


def wall_sd_exact(x, n):
    """Signed distance to the wall line: positive inside the rock, negative out in the room."""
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


_WX = np.arange(-2600.0, 2620.0, 20.0)
_WN = np.arange(-3200.0, 2000.0, 20.0)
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
    """The wall line's point and its normal (into the room) at arc length s."""
    s = np.asarray(s, float)
    p = np.stack([np.interp(s, WS, WL[:, 0]), np.interp(s, WS, WL[:, 1])], -1)
    nn = np.stack([np.interp(s, WS, WN[:, 0]), np.interp(s, WS, WN[:, 1])], -1)
    return p, nn / np.maximum(np.linalg.norm(nn, axis=-1, keepdims=True), 1e-9)


def wall_s_of(x, n):
    x, n = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(n, float))
    d = (x[:, None] - WL[None, :, 0]) ** 2 + (n[:, None] - WL[None, :, 1]) ** 2
    return WS[np.argmin(d, axis=1)]


def theta_of(s):
    """The angle round the chamber's centre of the wall line's point at s (east 0, the back pi/2)."""
    p, _ = wl_at(s)
    return np.arctan2(p[..., 1] - CZ, p[..., 0] - CX)


def in_alcove(s, half=520.0):
    return np.abs(np.asarray(s, float) - S_BACK) < half


# =========================================================================== the rock: one bedding for the whole chamber
ST = A.Strata(B, np.random.default_rng(316100), 4200.0, x0=-600.0, x1=12000.0, band=(120.0, 420.0), joint=(900.0, 2600.0),
              unjointed=0.85, joint_depth=14.0, joint_width=14.0, warp=110.0, dip=0.04, pinch=170.0, ledge_floor=-0.4,
              colours=A.LAIR_ROCK)
H0 = 300.0                                       # Strata's heights start below the floor: H = h + H0


def lean(h):
    """The blockout's wall profile: vertical at its foot, leaning back 520 by 2600 (scenes/lair.py's height())."""
    return 520.0 * (np.clip(np.asarray(h, float), 0, None) / 2600.0) ** 1.667


WALL_ROOTS = []                                  # (s, h) control lines of the roots that ride the walls: for the stain


def wall_off(s, h):
    """How far the wall stands out into the room at (s, h): the bedding, the wall's big forms (buttresses and bays, a few
    deep cracks), a straight foot (it must not bulge over the walk), leaning back as it climbs."""
    s, h = np.broadcast_arrays(np.asarray(s, float), np.asarray(h, float))
    o = 0.85 * ST.offset(s, h + H0)
    mass = (120 * (B.fbm(s / 620.0 + 2, h / 900.0 + 7, 3, 91) - 0.5) * 2 + 40 * np.sin(s / 260.0 + 1.6 * np.sin(h / 640.0))
            + 18 * np.sin(s / 97.0 + h / 410.0) + 30 * (B.fbm(s / 150.0 + 3, h / 150.0 + 9, 4, 17) - 0.5))
    for sf in (900.0, 2300.0, 3900.0, 5600.0, 7100.0, 8600.0):    # cracks running up through many beds
        w = 34 + 20 * np.sin(h / 170.0 + sf)
        mass = mass - 95 * np.exp(-((s - sf - 40 * np.sin(h / 300.0 + sf)) / w) ** 2) * smooth((h - 250) / 300.0)
    o = o + mass * smooth((h - 200) / 500.0)
    foot = smooth((h - 300.0) / 400.0)
    o = o * foot + (np.clip(o, -110.0, 15.0) - 25.0 * (1 - smooth(h / 120.0))) * (1 - foot)
    return o - lean(h)


def wall_root_stain(Sg, Hg):
    st = np.zeros(np.shape(Sg))
    for P, r0 in WALL_ROOTS:
        q = PL.smooth_path(P, 4)
        d = np.full(np.shape(Sg), 1e9)
        lo, hi = q[:, 0].min() - 6 * r0 - 60, q[:, 0].max() + 6 * r0 + 60
        sel = (Sg >= lo) & (Sg <= hi)
        if not sel.any():
            continue
        ss, hh = Sg[sel], Hg[sel]
        dd = np.full(ss.shape, 1e9)
        for i in range(len(q) - 1):
            dd = np.minimum(dd, PL._point_seg_dist(ss, hh, q[i], q[i + 1]))
        d[sel] = dd
        st = np.maximum(st, np.exp(-(d / (2.0 * r0 + 14)) ** 2))
    return st


WH = np.concatenate([np.arange(-60.0, 1400.0, 14.0), np.arange(1400.0, 3400.0, 24.0)])
TOPS = {}


def wall_xyz(s, h, extra=0.0):
    p, nn = wl_at(s)
    o = wall_off(s, h) + extra
    return np.stack([p[..., 0] + nn[..., 0] * o, p[..., 1] + nn[..., 1] * o, np.broadcast_to(np.asarray(h, float), np.shape(o))], -1)


def front_cap(n):
    """The blockout's front: toward the camera the rock stays low (scenes/lair.py's `front` factor on its 2600 wall)."""
    return 2600.0 * (0.12 + 0.88 * smooth((np.asarray(n, float) + 1250.0) / 1150.0)) + 200.0


def wall_tops():
    """How tall the wall may stand at each column: as tall as the camera's line over the walk behind it allows (the front
    of the chamber, the tunnel's sides: a lip), and low toward the camera as the blockout's was, else to the roof.
    Smoothed along the wall, so its top edge runs as a line."""
    Sg, Hg = np.meshgrid(WS, WH)
    V = wall_xyz(Sg, Hg)
    allowed = cutaway(V[..., 0].ravel(), V[..., 1].ravel()).reshape(Sg.shape)
    ok = Hg <= allowed
    bad = ~ok
    first = np.where(bad.any(0), bad.argmax(0), len(WH) - 1)
    top = WH[np.maximum(first - 1, 0)]
    top = np.minimum(np.minimum(top, 3300.0), front_cap(WL[:, 1]))
    top = np.lib.stride_tricks.sliding_window_view(np.pad(top, 7, mode="edge"), 15).min(-1)     # (Blender has no scipy)
    g = np.exp(-0.5 * (np.arange(-12, 13) / 4.0) ** 2)
    top = np.convolve(np.pad(top, 12, mode="edge"), g / g.sum(), mode="valid")
    top = np.maximum(top, 50.0)
    TOPS["top"] = top
    return top


def P_n(s):
    return np.interp(s, WS, WL[:, 1])


def build_walls():
    top = TOPS["top"]
    Sg, Hg = np.meshgrid(WS, WH)                                       # [h, k]
    Hc = np.minimum(Hg, top[None, :])
    O = wall_off(Sg, Hc)
    col = ST.colour(Sg, Hc + H0) * 0.58
    dO = np.gradient(O, WH, axis=0)
    ledge = np.clip(-dO * 1.1, 0, 1)[..., None]                       # a bed's top (it steps back going up): paler, dusty
    under = np.clip(dO * 1.0, 0, 1)[..., None]                        # an undercut: dark
    col = col * (1 + 0.18 * ledge) * (1 - 0.32 * under)
    low = np.clip(1 - np.abs(Hc) / 380.0, 0, 1)[..., None]             # damp at the foot
    col = col * (1 - 0.22 * low) + hexc("#2e2830") * (0.22 * low)
    streak = np.zeros(Sg.shape)                                        # pale seeps under some ledges
    srng = np.random.default_rng(316101)
    for sx in srng.uniform(0, WS[-1], 30):
        w = srng.uniform(18, 46)
        tp = srng.uniform(400, 2000)
        streak = np.maximum(streak, np.clip(1 - np.abs(Sg - sx - 14 * np.sin(Hc / 130.0)) / w, 0, 1)
                            * np.clip((tp - Hc) / 260.0, 0, 1) * np.clip((Hc - tp + 800) / 500.0, 0, 1))
    col = col * (1 - 0.22 * streak[..., None]) + hexc("#8a8290") * (0.22 * streak[..., None])
    col = col * (1 - 0.42 * wall_root_stain(Sg, Hc)[..., None])        # damp and dark round the roots on it
    col = col * np.clip(1 - (Hc - 1200) / 2200.0, 0.3, 1)[..., None]   # the upper walls toward violet-black
    col = col * np.clip(1 + (P_n(Sg) + 1100.0) / 2400.0, 0.45, 1)[..., None]    # and toward the camera: the tunnel, the lips
    P, Nn = wl_at(Sg)
    V = np.stack([P[..., 0] + Nn[..., 0] * O, P[..., 1] + Nn[..., 1] * O, Hc], -1)
    nh, nk = Sg.shape
    i, j = np.meshgrid(np.arange(nh - 1), np.arange(nk - 1), indexing="ij")
    a = i * nk + j
    q = np.stack([a, a + 1, a + nk + 1, a + nk], -1)
    over = (Hg[:-1, :-1] >= np.minimum(top[:-1], top[1:])[None, :])
    A.add_quads(mb("rock"), V.reshape(-1, 3), col.reshape(-1, 3), q[~over].reshape(-1, 4))
    build_caps(top)


def build_caps(top):
    """Where the wall is only a lip (the chamber's front, the tunnel's sides), a bank of the same rock reaches back from its
    top, no taller than the camera's line over the walk allows, broken by the bedding's ledges."""
    cols = np.nonzero(top < 3000)[0]
    if not len(cols):
        return
    k0, k1 = cols.min(), cols.max()
    ks = np.arange(max(k0 - 2, 0), min(k1 + 3, len(WS)))
    us = np.array([-12.0, 10, 40, 90, 160, 260, 400, 580, 800, 1060, 1400, 1800])
    s = WS[ks]
    p, nn = wl_at(s)
    t0 = top[ks]
    o0 = wall_off(s, t0)
    X = p[None, :, 0] + nn[None, :, 0] * (o0[None, :] - us[:, None])
    N = p[None, :, 1] + nn[None, :, 1] * (o0[None, :] - us[:, None])
    want = t0[None, :] + us[:, None] * 0.55 + 40 * (B.fbm(X / 260.0, N / 260.0, 3, 5) - 0.5)
    allowed = cutaway(X.ravel(), N.ravel()).reshape(X.shape)
    Hh = np.minimum(np.minimum(want, front_cap(N)), np.maximum(allowed, t0[None, :] - 40))
    Hh[0] = t0 - 4
    lump = 60 * (B.fbm(X / 180.0 + 4, N / 180.0, 3, 9) - 0.5)
    Hh[2:] = Hh[2:] + np.minimum(lump[2:], 0)
    col = ST.colour(np.broadcast_to(s[None, :], X.shape) + us[:, None] * 0.7, Hh + H0) * 0.42
    col = col * np.clip(1 + (N + 1100.0) / 2400.0, 0.45, 1)[..., None]        # darker toward the camera
    col = col * (0.85 + 0.3 * B.fbm(X / 90.0 + 7, N / 90.0, 3, 13))[..., None]
    nr, nk = X.shape
    i, j = np.meshgrid(np.arange(nr - 1), np.arange(nk - 1), indexing="ij")
    a = i * nk + j
    q = np.stack([a, a + nk, a + nk + 1, a + 1], -1)
    use = (top[ks][:-1] < 3000) & (top[ks][1:] < 3000)
    q = q[:, use]
    A.add_quads(mb("rock"), np.stack([X, N, Hh], -1).reshape(-1, 3), col.reshape(-1, 3), q.reshape(-1, 4))
    CAPS.update(X=X, N=N, H=Hh, s=s)


CAPS = {}


def cap_height(x, n):
    """The bank's top at (x, n) (inverse-distance over the nearest cap vertices), for things standing on it."""
    if not CAPS:
        return 0.0
    X, N, H = CAPS["X"].ravel(), CAPS["N"].ravel(), CAPS["H"].ravel()
    d = (X - x) ** 2 + (N - n) ** 2
    k = np.argpartition(d, 8)[:8]
    w = 1.0 / (d[k] + 400.0)
    return float((H[k] * w).sum() / w.sum())


# =========================================================================== the floor
NEST_H = 70.0


def nest_h(x, n):
    """The throne's nest: a low mound of the floor itself (the plan cuts it out of the walk), rising from the walk's edge,
    so the throne stands on earth and nothing opens under it."""
    tr = np.hypot(np.asarray(x, float) - TX, np.asarray(n, float) - TZ)
    return NEST_H * smooth((345.0 - tr) / 200.0) * (dist_at(x, n) > 12)


def floor_colour(x, n, din):
    x, n = np.asarray(x, float), np.asarray(n, float)
    ea = np.array([hexc(c) for c in A.EARTH])
    mott = B.fbm(x / 300.0 + 2, n / 300.0 + 5, 3, 7)[..., None]
    c = ea[0] * (1 - mott) + ea[2] * mott
    c = c * (0.88 + 0.24 * B.fbm(x / 80.0 + 11, n / 80.0 + 3, 3, 13))[..., None]
    wsd = wall_sd(x, n)
    near = np.clip(1 - (-wsd) / 260.0, 0, 1)[..., None]               # damp and dark toward the walls' feet
    c = c * (1 - 0.45 * near) + hexc("#2c2428") * (0.2 * near)
    trod = np.exp(-(((x - rib_x(n) * (n < -1100)) / 260.0) ** 2)) * (n < 700)    # the trodden way, tunnel to throne: paler
    c = c * (1 + 0.1 * trod[..., None] * (0.6 + 0.8 * mott))
    tr = np.hypot(x - TX, n - TZ)
    c = c * (1 - 0.62 * np.clip(1 - (tr - 300) / 120.0, 0, 1)[..., None])   # the nest: darker, root-stained earth
    c = c * (1 - 0.35 * floor_root_stain(x, n)[..., None])
    pool = np.hypot(x - TX, n - (TZ - 750.0))                              # follow-up: the earth darker away from the stone's pool
    c = c * np.clip(1.12 - pool / 2300.0, 0.5, 1.0)[..., None]
    return c


FLOOR_ROOTS = []                                  # (x, n, r) points along roots lying on the floor: their stain


def floor_root_stain(x, n):
    st = np.zeros(np.shape(x))
    for (px, pn, r) in FLOOR_ROOTS:
        d = np.hypot(x - px, n - pn)
        st = np.maximum(st, np.exp(-(d / (1.8 * r + 16)) ** 2))
    return st


GSTEP = 14.0
GXS = np.arange(-1700.0, 1700.0, GSTEP)
GNS = np.arange(-3000.0, 1600.0, GSTEP)


def build_floor():
    Xg, Ng = np.meshgrid(GXS, GNS)
    wsd = wall_sd(Xg, Ng)
    fl = wsd < 110
    Hh = nest_h(Xg, Ng)
    din = inside_dist(Xg, Ng)
    col = floor_colour(Xg, Ng, din)
    # cracks where the earth is dry: the chamber, not the damp walls' feet nor the tunnel's lower end
    uvx = np.clip((-wsd - 120) / 200.0, 0, 1) * np.clip((Ng + 2100) / 500.0, 0.35, 1) * np.clip(1 - Hh / 40.0, 0.2, 1)
    uvx = uvx * np.clip(B.fbm(Xg / 380.0 + 9, Ng / 380.0 + 4, 3, 23) * 2.8 - 0.8, 0, 1)   # follow-up: in patches, not a net all over
    v = np.stack([Xg, Ng, Hh], -1).reshape(-1, 3)
    W, Hn = len(GXS), len(GNS)
    idx = np.arange(W * Hn).reshape(Hn, W)
    q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1)
    ok = fl[:-1, :-1] & fl[:-1, 1:] & fl[1:, 1:] & fl[1:, :-1]
    A.add_quads(mb("earth"), v, col.reshape(-1, 3), q[ok].reshape(-1, 4), uv=np.stack([uvx.ravel(), np.zeros(uvx.size)], -1))


def dim(palette, f):
    """The palette (sRGB hex) scaled by f in linear light."""
    out = []
    for h in palette:
        c = np.clip(hexc(h) * f, 0, 1)
        c = np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)
        out.append("#%02x%02x%02x" % tuple(int(round(v * 255)) for v in c))
    return out


def bark_near(x, n, h=600.0):
    """The amber bark, dimmed with the distance from the lamp-stone."""
    d = float(np.linalg.norm(np.array([x, n, h]) - ORB))
    return dim(A.AMBER_BARK, float(np.clip(1.35 - d / 1700.0, 0.3, 1.0)))


# =========================================================================== roots on the walls
DARK_BARK = ["#4a3428", "#42302a", "#523a2c", "#3c2c26"]        # the oldest roots, deep in the wall's shadow


def on_wall(lift=0.3):
    """Follow: points onto the wall's face, standing ``lift`` of their radius proud of it (a root rides the rock, it does
    not hang off it); low down, sunk into the rock instead (half its radius at the floor), so a thick root's foot does not
    bulge out over the walk's rim; at the foot, onto the floor, half sunk."""
    def f(Q, rad):
        Q = np.array(Q, float)
        r = np.broadcast_to(np.asarray(rad, float), (len(Q),))
        s = wall_s_of(Q[:, 0], Q[:, 1])
        lf = lift - (lift + 0.5) * (1 - smooth(Q[:, 2] / 520.0))
        P = wall_xyz(s, np.maximum(Q[:, 2], 0.0), r * lf)
        low = Q[:, 2] < r * 0.4
        P[low, 2] = np.maximum(Q[low, 2], r[low] * -0.25)
        return P
    return f


def climber_specs():
    """The roots that ride the walls, as (s, h) control lines: from a foot at the floor's edge up the rock, meandering,
    some out of the top of the frame, some diving back into the rock. Round the sides and the back; the throne owns the
    alcove; none on the chamber's low front lips."""
    rng = np.random.default_rng(316102)
    top = TOPS["top"]
    out = []
    th_all = theta_of(WS)
    tall = (top > 1500) & (th_all > -0.75) & (th_all < math.pi + 0.75)
    cand = WS[tall]
    s_lo, s_hi = cand.min() + 60, cand.max() - 60
    k = 0
    s = s_lo
    while s < s_hi:
        if in_alcove(s, 560):
            s += 120
            continue
        major = k % 3 != 2
        r0 = rng.uniform(30, 72) if major else rng.uniform(13, 27)
        h_end = rng.uniform(2400, 3300) if (major or rng.uniform() < 0.4) else rng.uniform(900, 1900)
        n = 9
        t = np.linspace(0, 1, n)
        sway = rng.uniform(-420, 420)
        sway = math.copysign(220 + abs(sway) * 1.35, S_BACK - s)      # follow-up: every one leans to the stone as it climbs
        amp, fr, ph = rng.uniform(70, 190), rng.uniform(3.0, 6.0), rng.uniform(0, 6.3)
        hs = np.concatenate([[0.0], h_end * t[1:] ** 1.1])
        ss = s + sway * t ** 1.3 + amp * np.sin(t * fr + ph) * t ** 0.7
        out.append((np.stack([ss, hs], -1), r0, h_end < 2300))
        s += rng.uniform(270, 540) if major else rng.uniform(120, 230)
        k += 1
    return out


def cross_specs(climbers):
    """Cross-roots binding neighbouring climbers, riding the rock between them."""
    rng = np.random.default_rng(316103)
    out = []
    for band in (520.0, 1050.0, 1700.0):
        for (Pa, ra, _), (Pb, rb, _) in zip(climbers[:-1], climbers[1:]):
            if rng.uniform() < 0.45:
                continue
            ha, hb = band + rng.uniform(-120, 120), band + rng.uniform(-120, 120)
            if ha > Pa[-1, 1] - 80 or hb > Pb[-1, 1] - 80:
                continue
            sa, sb = np.interp(ha, Pa[:, 1], Pa[:, 0]), np.interp(hb, Pb[:, 1], Pb[:, 0])
            if abs(sb - sa) > 520 or in_alcove((sa + sb) / 2, 600):
                continue
            f = np.linspace(-0.05, 1.05, 6)
            ss = sa + (sb - sa) * f
            hs = ha + (hb - ha) * f + rng.uniform(25, 70) * np.sin(f * math.pi) * rng.choice([-1, 1])
            out.append((np.stack([ss, hs], -1), rng.uniform(16, 26)))
    return out


PLAN = {}


def plan_wall_roots():
    """The climbers', cross-roots' and great roots' lines on the wall, before the wall is coloured (it is stained round
    them)."""
    PLAN["climbers"] = climber_specs()
    PLAN["crosses"] = cross_specs(PLAN["climbers"])
    PLAN["great"] = [(-1150.0, 92.0), (-780.0, 78.0), (800.0, 80.0), (1180.0, 96.0)]
    for P2, r0, _d in PLAN["climbers"]:
        WALL_ROOTS.append((P2, r0))
    for P2, r0 in PLAN["crosses"]:
        WALL_ROOTS.append((P2, r0))
    for ds, r0 in PLAN["great"]:
        s0 = S_BACK + ds
        WALL_ROOTS.append((np.stack([s0 + GREAT_S, GREAT_H], -1), r0))


GREAT_S = np.array([0.0, 60, 140, 190, 230, 250])
GREAT_H = np.array([3400.0, 2700, 1900, 1200, 600, 0.0])


def build_wall_roots():
    rng = np.random.default_rng(316104)
    climbers, crosses = PLAN["climbers"], PLAN["crosses"]
    for P2, r0, dives in climbers:
        ss, hs = P2[:, 0], P2[:, 1]
        pts = wall_xyz(ss, hs, r0 * 0.3)
        pts[0, 2] = -r0 * 0.2
        if dives:                                                   # its tip goes back into the rock
            pts[-1] = wall_xyz(ss[-1:], hs[-1:], -r0 * 1.5)[0]
        nrm = wl_at(np.array([float(ss[0])]))[1][0]
        pal = bark_near(pts[0, 0], pts[0, 1])
        A.root(B, mb, rng, pts, r0, r0 * (0.3 if dives else 0.55), knots=5, wander=0.35, rootlets=int(r0 / 9),
               rootlet_len=(160.0, 420.0), follow=on_wall(0.3), sides=11 if r0 > 30 else 8, normal=(nrm[0], nrm[1], 0.0),
               colours=pal, mat="bark")
        foot = wall_xyz(ss[:1], np.array([0.0]), 0.0)[0]
        foot[2] = 0.0
        # the foot divides and spreads over the floor's edge (one swollen stump read as a boot)
        A.root_flare(B, mb, rng, foot, (nrm[0], nrm[1]), r0 * 1.1, n=2, reach=(110.0, 220.0) if r0 > 30 else (70.0, 140.0),
                     spread=1.5, colours=pal, sink=0.0)
        FLOOR_ROOTS.append((foot[0] + nrm[0] * 120, foot[1] + nrm[1] * 120, r0 * 0.6))
    for P2, r0 in crosses:
        pts = wall_xyz(P2[:, 0], P2[:, 1], r0 * 0.3)
        nrm = wl_at(np.array([float(P2[2, 0])]))[1][0]
        A.root(B, mb, rng, pts, r0, r0 * 0.7, knots=3, wander=0.3, rootlets=1, follow=on_wall(0.3), sides=8,
               normal=(nrm[0], nrm[1], 0.0), colours=bark_near(pts[2, 0], pts[2, 1], pts[2, 2]))


def great_roots():
    """A few great roots dropping out of the dark above the back wall, either side of the throne (scenes/lair.py's four)."""
    rng = np.random.default_rng(316105)
    for ds, r0 in PLAN["great"]:
        s0 = S_BACK + ds
        ss, hs = s0 + GREAT_S, GREAT_H
        pts = wall_xyz(ss, hs, r0 * 0.3)
        pts[-1, 2] = -r0 * 0.2
        nrm = wl_at(np.array([s0]))[1][0]
        A.root(B, mb, rng, pts, r0 * 0.75, r0, knots=6, wander=0.3, rootlets=3, rootlet_len=(200.0, 500.0), follow=on_wall(0.3),
               sides=12, normal=(nrm[0], nrm[1], 0.0), colours=A.AMBER_BARK)
        foot = wall_xyz(ss[-1:], np.array([0.0]), 0.0)[0]
        foot[2] = 0.0
        A.root_flare(B, mb, rng, foot, (nrm[0], nrm[1]), r0, n=4, reach=(180.0, 360.0), spread=2.1, colours=A.AMBER_BARK, sink=0.25)
        FLOOR_ROOTS.append((foot[0] + nrm[0] * 150, foot[1] + nrm[1] * 150, r0 * 0.6))


def build_floor_roots():
    """Roots creeping from the walls' feet out over the floor's rim (the arena's), half sunk, low: a walker's feet are
    drawn over them."""
    rng = np.random.default_rng(316106)
    n_done = 0
    for _ in range(200):
        if n_done >= 22:
            break
        s = rng.uniform(WS[0], WS[-1])
        th = float(theta_of(np.array([s]))[0])
        if not (-0.9 < th < math.pi + 0.9) or in_alcove(s, 480):
            continue
        p, nn = wl_at(np.array([s]))
        p, nn = p[0], nn[0]
        if p[1] < -1250:                                  # not in the tunnel
            continue
        L = rng.uniform(170, 460)
        r0 = rng.uniform(16, 32)
        side = np.array([-nn[1], nn[0]])
        bend = rng.uniform(-0.5, 0.5)
        pts = []
        for f in (-0.1, 0.15, 0.4, 0.65, 0.88, 1.0):
            q = p + nn * (L * f) + side * bend * L * f * f
            pts.append((q[0], q[1], r0 * (0.3 if f > 0 else 0.6)))
        pts = np.array(pts)
        if not all(fits(x, n_, r0 * 1.4) or walk_at(x, n_) for x, n_, _ in pts):
            continue
        A.root(B, mb, rng, pts, r0, 1.5, knots=2, wander=0.3, rootlets=1, rootlet_len=(60.0, 140.0), sides=8,
               colours=A.AMBER_BARK, squash=0.75)
        for x, n_, _ in pts[1:]:
            FLOOR_ROOTS.append((x, n_, r0))
        n_done += 1


def build_veins():
    """Follow-up: the roots own the floor too. Thin roots run out from the throne's nest across the earth, half sunk and
    flat, wandering and branching, toward the tunnel and the walls: each one leads the eye, and a walker, to the stone.
    They lie under a walker's feet."""
    rng = np.random.default_rng(316120)
    for k in range(9):
        a = -math.pi / 2 + (k - 4) * 0.33 + rng.uniform(-0.13, 0.13)
        L = rng.uniform(520, 1250) * (1.5 if abs(k - 4) <= 1 else 1.0)
        r0 = rng.uniform(28, 46)
        d = np.array([math.cos(a), math.sin(a)])
        sd = np.array([-d[1], d[0]])
        p0 = np.array([TX, TZ]) + d * 290
        ph, amp = rng.uniform(0, 6.3), rng.uniform(110, 260)
        pts = []
        for f in np.linspace(0, 1, 10):
            q = p0 + d * L * f + sd * amp * (math.sin(f * 5.2 + ph) - math.sin(ph)) * f ** 0.7
            if f > 0.15 and not walk_at(q[0], q[1]):
                break
            pts.append((q[0], q[1], nest_h(q[0], q[1]) + r0 * (0.3 - 0.2 * f)))
        if len(pts) < 4:
            continue
        pts = np.array(pts)
        A.root(B, mb, rng, pts, r0, 2.0, knots=2, wander=0.3, rootlets=3, rootlet_len=(110.0, 300.0), sides=8,
               colours=dim(A.AMBER_BARK, 0.8), squash=0.5)
        for x, n_, _ in pts[1:]:
            FLOOR_ROOTS.append((x, n_, r0 * 1.2))


def build_lanterns():
    """Follow-up: this is not the first light the roots have taken. Dead lanterns hang in them on the back wall either
    side of the throne, each in the crook of a root that came down for it, their glass dark: the village's lamp-stone
    is only the last and the greatest."""
    rng = np.random.default_rng(316121)
    for ds, h, sc in ((-700.0, 1250.0, 1.25), (-1010.0, 1050.0, 1.1), (-1420.0, 1420.0, 1.2), (660.0, 1150.0, 1.15), (1080.0, 1380.0, 1.25),
                      (1500.0, 1100.0, 1.1)):
        s0 = S_BACK + ds
        hang = wall_xyz(np.array([s0]), np.array([h]), 150.0)[0]
        if HIDES(hang[0], hang[1], 80.0 * sc, top=h + 40, up=max(h - 260 * sc, 0.0)):
            print(f"lantern at ds {ds} would stand in front of the walk; left out")
            continue
        pts = np.stack([wall_xyz(np.array([s0 + 60]), np.array([h + 620]), 12.0)[0], wall_xyz(np.array([s0 + 25]), np.array([h + 330]), 60.0)[0],
                        hang + (0, 0, 90.0), hang + (0, 0, 10.0)])
        A.root(B, mb, rng, pts, 20, 7.0, knots=2, wander=0.3, hairs=3, sides=7, colours=bark_near(hang[0], hang[1], h), per=5)
        A.dark_lantern(B, mb, rng, hang, chain=26.0, scale=sc, glass_col="#22222c")


def build_knuckles():
    """The two root knuckles: low humps of root at the wall's foot in the notches the plan cuts for them (scenes/lair.py's:
    every root inside its hole, under ~80 tall)."""
    rng = np.random.default_rng(316107)
    for (kx, kn, kr) in KNUCKLES:
        out = math.atan2(kn - CZ, kx - CX)
        for j, a in enumerate((out + 1.2, out + 1.9, out + 2.6)):
            r0 = 34 - 3 * j
            sp = kr - r0 - 15
            dx, dn = math.cos(a) * sp, math.sin(a) * sp
            peak = 44 - 4 * j
            pts = np.array([(kx - dx, kn - dn, -30), (kx - dx * 0.45, kn - dn * 0.45, peak), (kx + dx * 0.45, kn + dn * 0.45, peak - 6),
                            (kx + dx, kn + dn, -30)])
            A.root(B, mb, rng, pts, r0, r0 * 0.7, knots=0, wander=0.08, sides=10, colours=A.AMBER_BARK, per=6)
        A.rock_block(B, mb, rng, (kx + math.cos(out) * kr * 0.35, kn + math.sin(out) * kr * 0.35, 5.0), (kr * 0.5, kr * 0.42, 45),
                     colours=A.LAIR_ROCK, mat="rock", flat_top=0.6)


# =========================================================================== the throne and the lamp-stone
def build_throne():
    """The throne of roots in the alcove: a braided back climbing the alcove's wall from the nest; two arms each side
    curling forward to the bowl; the bowl WOVEN of roots under the stone (a basket, not a turned dish), with fingers
    curling up round its lower half; a twisted stem under the bowl down into the nest, its roots spilling over the nest
    onto the floor; tendrils hanging over the stone from above."""
    rng = np.random.default_rng(316108)
    ox, on, oz = ORB
    back_n = float(wl_at(np.array([S_BACK]))[0][0][1])               # the alcove's back wall at its foot

    def nest_follow(P, rad):
        P = np.array(P, float)
        r = np.broadcast_to(np.asarray(rad, float), (len(P),))
        g = nest_h(P[:, 0], P[:, 1])
        low = P[:, 2] < g + r * 0.35
        P[low, 2] = g[low] + r[low] * 0.3
        return P
    # the back: seven strands braided round each other, rising from the nest up the alcove's wall, opening out at the top
    for k in range(5):
        ph = 2 * math.pi * k / 5
        side = -1.0 if k % 2 else 1.0
        pts = []
        for i in range(24):
            t = i / 23
            h = -20 + t * 3100
            a = ph + t * 6.0                                         # a braid: each strand round the others
            rad = 175 * (1 - 0.2 * t) * (1 - smooth((t - 0.62) / 0.3))
            fan = side * (140 + 230 * (k // 2)) * smooth((t - 0.58) / 0.42)    # it opens out high up, over the alcove's wall
            x = ox + math.cos(a) * rad + fan
            n_ = back_n - 80 + math.sin(a) * rad * 0.5 + lean(h) * 0.95
            pts.append((x, n_, h))
        A.root(B, mb, rng, np.array(pts), rng.uniform(72, 86), rng.uniform(40, 48), knots=5, wander=0.15, rootlets=2,
               rootlet_len=(160.0, 380.0), sides=12, colours=A.AMBER_BARK, per=3)
    # the arms: from the nest's sides, rising and curling forward and in to the bowl
    for side in (-1, 1):
        for k, (dz, lift, r0) in enumerate(((0.0, 0.0, 96.0), (70.0, 90.0, 74.0), (-40.0, 40.0, 58.0))):
            pts = np.array([(ox + side * 600, on + 200 + dz, -20), (ox + side * 560, on + 150 + dz, 120 + lift * 0.3),
                            (ox + side * 470, on + 50 + dz, 280 + lift), (ox + side * 320, on - 40 + dz * 0.5, 430 + lift * 0.6),
                            (ox + side * 190, on - 60, 455 + lift * 0.3)])
            A.root(B, mb, rng, pts, r0, r0 * 0.5, knots=4, wander=0.25, rootlets=1, follow=nest_follow, sides=11, colours=A.AMBER_BARK)
            A.root_flare(B, mb, rng, (ox + side * 600, on + 200 + dz, nest_h(ox + side * 600, on + 200 + dz)), (side * 0.6, -0.8), r0,
                         n=2, reach=(150.0, 280.0), spread=1.2, colours=A.AMBER_BARK, follow=nest_follow, sink=0.3)
    # the bowl: roots looping under the stone from one side to the other, crossing (a basket), and a rim coiled round it
    for k in range(8):
        a0 = rng.uniform(0, 2 * math.pi)
        da = math.pi + rng.uniform(-0.5, 0.5)
        t = np.linspace(0, 1, 11)
        ang = a0 + da * t
        rho = 255 - 120 * np.sin(math.pi * t) + rng.uniform(-15, 15)
        hh = 500 - 110 * np.sin(math.pi * t) + rng.uniform(-20, 20)
        pts = np.stack([ox + rho * np.cos(ang), on + rho * np.sin(ang), hh], -1)
        A.root(B, mb, rng, pts, rng.uniform(26, 38), rng.uniform(22, 30), knots=2, wander=0.15, sides=9, colours=A.AMBER_BARK, per=4)
    for k in range(2):                                              # the rim: one root coiled round, a turn and a half
        a = np.linspace(0, 2 * math.pi * 1.45, 40) + k * 2.2
        rho = 250 + 14 * np.sin(a * 3 + k) + k * 12
        pts = np.stack([ox + rho * np.cos(a), on + rho * np.sin(a), 470 + 18 * np.sin(a * 2 + k) - k * 26], -1)
        A.root(B, mb, rng, pts, rng.uniform(34, 40), 22, knots=3, wander=0.1, sides=10, colours=A.AMBER_BARK, per=2)
    for k in range(6):                                              # the fingers, curling up round its lower half
        a = 2 * math.pi * k / 6 + 0.35 + rng.uniform(-0.15, 0.15)
        if abs(math.remainder(a + math.pi / 2, 2 * math.pi)) < 0.75:  # none across the stone's face (it read as a tusk)
            continue
        pts = []
        for f in np.linspace(0, 1, 6):
            el = -0.55 + 0.62 * f                                   # from under the bowl's rim up to just below the equator
            rr = ORB_R + 20 - 10 * f
            pts.append((ox + math.cos(a + 0.25 * f) * rr * math.cos(el) * 1.08, on + math.sin(a + 0.25 * f) * rr * math.cos(el) * 1.08,
                        oz + rr * math.sin(el)))
        A.root(B, mb, rng, np.array(pts), rng.uniform(20, 26), 5.0, knots=1, wander=0.1, sides=8, colours=A.AMBER_BARK, per=4)
    # the stem: three roots twisted together from under the bowl down into the nest, spreading over it
    for k in range(3):
        a0 = 2 * math.pi * k / 3
        pts = []
        for i in range(8):
            t = i / 7
            a = a0 + t * 2.4
            pts.append((ox + math.cos(a) * (60 + 40 * t), on + 40 + math.sin(a) * (60 + 40 * t), 360 * (1 - t) - 10))
        A.root(B, mb, rng, np.array(pts), 62, 82, knots=3, wander=0.15, sides=11, colours=dim(A.AMBER_BARK, 0.42), follow=nest_follow)
        foot = np.array([ox + math.cos(a0 + 2.4) * 100, on + 40 + math.sin(a0 + 2.4) * 100, nest_h(ox, on)])
        d = foot[:2] - np.array([ox, on])
        A.root_flare(B, mb, rng, foot, d / np.linalg.norm(d), 70, n=3, reach=(200.0, 360.0), spread=1.4, colours=dim(A.AMBER_BARK, 0.5),
                     follow=nest_follow, sink=0.3)
    # the nest: roots coiled on the mound, spilling over its edge onto the floor
    for k in range(9):
        a = -math.pi * 0.95 + math.pi * 0.9 * k / 8 + rng.uniform(-0.1, 0.1)      # the front half of the nest
        c0 = np.array([TX + math.cos(a) * 170, TZ + math.sin(a) * 170])
        d = np.array([math.cos(a), math.sin(a)])
        sd = np.array([-d[1], d[0]]) * rng.choice([-1, 1])
        L = rng.uniform(300, 480)
        pts = np.array([(c0[0] + sd[0] * 60, c0[1] + sd[1] * 60, 40), (*(c0 + d * L * 0.4 + sd * 50), 30),
                        (*(c0 + d * L * 0.75 + sd * 10), 10), (*(c0 + d * L), 0)])
        r0 = rng.uniform(26, 40)
        if not walk_at(*pts[-1, :2]) and not fits(pts[-1, 0], pts[-1, 1], r0 * 1.4):
            continue
        A.root(B, mb, rng, pts, r0, 2.0, knots=2, wander=0.3, rootlets=1, rootlet_len=(60.0, 160.0), follow=nest_follow, sides=9,
               colours=dim(A.AMBER_BARK, 0.6), squash=0.8)
        for q in pts[1:]:
            FLOOR_ROOTS.append((q[0], q[1], r0))
    # tendrils hanging over the stone from above
    for side in (-1, 1):                                            # (looping down to the bowl, they read as a birdcage)
        pts = np.array([(ox + side * 260, back_n - 160, 1650), (ox + side * 330, on + 170, 1250), (ox + side * 300, on + 90, 980),
                        (ox + side * 280, on + 40, 860)])
        A.root(B, mb, rng, pts, 30, 3.0, knots=2, wander=0.4, hairs=8, rootlets=2, rootlet_len=(80.0, 180.0), sides=8,
               colours=A.AMBER_BARK, per=5)


def build_stone():
    """The lamp-stone: a clean sphere (mat_orb), and its glow (an additive disc facing the camera, see-through to the
    passes)."""
    sv, (tr, qd) = B._sphere(18, 36)
    v = np.asarray(sv, float) * ORB_R + ORB
    mb("orb").add(v, (1.0, 1.0, 1.0), tris=tr, quads=qd, smooth=True)
    toward = CAM - ORB
    toward = toward / np.linalg.norm(toward)
    A.halo_disc(mb("halo"), ORB + toward * ORB_R * 1.3, ORB_R * 4.4, toward)


# =========================================================================== crystals, spikes, rubble
CRYSTAL = ["#3a4ac0", "#4656d0", "#3242aa", "#5a62d8", "#3c5ac8"]     # the arena's cool violet-blue (paler, they went white)
CRYSTAL_LIGHT = (0.62, 0.66, 1.0)


def build_crystals():
    """Cool accents in the walls, the Glowworm Hall's light almost spent: scenes/lair.py's four and the arena's extra ones
    that a field camera sees, each grown out of the face as high as it must be to stand off the walk."""
    rng = np.random.default_rng(316109)
    for (th, size, power) in ((-0.3, 260, 300), (0.25, 230, 260), (2.9, 240, 260), (3.45, 260, 300), (0.78, 200, 200),
                              (2.42, 210, 220), (1.18, 160, 140), (1.98, 170, 150)):
        size = size * 0.8                                   # follow-up: smaller and deeper (they were flat pale cut-outs)
        sth = theta_of(WS)
        k = int(np.argmin(np.abs(np.angle(np.exp(1j * (sth - th))))))
        s = float(WS[k])
        nn = wl_at(np.array([s]))[1][0]
        for h in (120.0, 500.0, 800.0, 1100.0, 1400.0):
            P = wall_xyz(np.array([s]), np.array([h]), 10.0)[0]
            if not HIDES(P[0] + nn[0] * size * 0.3, P[1] + nn[1] * size * 0.3, size * 0.4, top=h + size, up=max(h - 60, 0.0)):
                break
        else:
            print(f"crystal at theta {th} would stand in front of the walk; left out")
            continue
        axis = np.array([nn[0] * 0.75, nn[1] * 0.75, 0.9 if h < 200 else 0.6])
        B.blobs(mb("rock"), [P - axis * 25], (size * 0.5, size * 0.45, size * 0.3), pick(rng, A.LAIR_ROCK, 1)[0] * 0.8, rng, lump=0.25)
        for _ in range(3):
            A.crystals(B, mb, rng, P + rng.normal(0, size * 0.16, 3) * (1, 1, 0.4), int(rng.integers(3, 6)), size * rng.uniform(0.55, 1.0),
                       colours=CRYSTAL, axis=axis, spread=0.45)
        if power:
            q = P + np.array([nn[0], nn[1], 0.0]) * 200 + np.array([0.0, 0.0, size * 0.5])
            S.point(f"Crystal_{th:.2f}", tuple(q), colour=CRYSTAL_LIGHT, power=power * 0.5, radius=0.6)
    for _ in range(18):                                     # small ones in the cracks, higher up
        s = rng.uniform(WS[0], WS[-1])
        th = float(theta_of(np.array([s]))[0])
        if not (-0.5 < th < math.pi + 0.5) or in_alcove(s, 600) or TOPS["top"][np.searchsorted(WS, s) - 1] < 2500:
            continue
        h = rng.uniform(700, 2200)
        P = wall_xyz(np.array([s]), np.array([h]), 0.0)[0]
        nn = wl_at(np.array([s]))[1][0]
        A.crystals(B, mb, rng, P, int(rng.integers(2, 4)), rng.uniform(60, 120), colours=CRYSTAL, axis=(nn[0], nn[1], 0.8), spread=0.6)


SPIKE_TIP = ["#6c6680", "#746e88", "#645e78"]      # follow-up: the spikes' tips (pale calcite read as white cones by the throne)


def build_spikes():
    """Spikes and rubble at the wall's foot (the arena's), where they stand off the walk and hide none of it."""
    rng = np.random.default_rng(316110)
    n_sp = 0
    for _ in range(260):
        s = rng.uniform(WS[0], WS[-1])
        th = float(theta_of(np.array([s]))[0])
        if not (-0.7 < th < math.pi + 0.7) or in_alcove(s, 560):
            continue
        P = wall_xyz(np.array([s]), np.array([20.0]), rng.uniform(20, 70))[0]
        x, n = P[0], P[1]
        if dist_at(x, n) < 25 or walk_at(x, n):
            continue
        if rng.uniform() < 0.4 and n_sp < 16:
            h = rng.uniform(170, 420)
            r = rng.uniform(40, 75)
            if fits(x, n, h):
                A.dripstone(B, mb, rng, (x, n, -10.0), h, r, knobs=int(h / 120), colours=A.LAIR_ROCK, flutes=0.2, calcite=SPIKE_TIP)
                n_sp += 1
                for _j in range(int(rng.integers(0, 2))):              # a short one beside it
                    a, d = rng.uniform(0, 6.28), r * rng.uniform(1.1, 1.6)
                    if fits(x + d * math.cos(a), n + d * math.sin(a), h * 0.5) and not walk_at(x + d * math.cos(a), n + d * math.sin(a)):
                        A.dripstone(B, mb, rng, (x + d * math.cos(a), n + d * math.sin(a), -10.0), h * rng.uniform(0.3, 0.55),
                                    r * rng.uniform(0.5, 0.7), colours=A.LAIR_ROCK, calcite=SPIKE_TIP)
        else:
            r = rng.uniform(30, 90)
            if fits(x, n, r):
                A.rock_block(B, mb, rng, (x, n, r * 0.25), (r, r * 0.85, r * 0.55), colours=A.LAIR_ROCK, mat="rock", cuts=9,
                             rings=8, segs=12)


def build_grit():
    """Grit, pebbles and broken rootlets on the floor: fewer on the trodden middle, more toward the walls."""
    rng = np.random.default_rng(316111)
    k = 6000
    x, n = rng.uniform(-1300, 1300, k), rng.uniform(-2200, 1000, k)
    on = walk_at(x, n)
    x, n = x[on], n[on]
    din = inside_dist(x, n)
    keep = rng.uniform(0, 1, len(x)) < np.clip(0.015 + (120 - din) / 400.0, 0.01, 0.3)
    x, n = x[keep], n[keep]
    kk = len(x)
    r = np.stack([rng.uniform(5, 13, kk), rng.uniform(4, 10, kk), rng.uniform(3, 6, kk)], -1)
    big = rng.uniform(0, 1, kk) < 0.05
    r[big] *= 2.4
    B.blobs(mb("rock"), np.stack([x, n, np.full(kk, 2.0)], -1), r * 0.8, pick(rng, ["#5e4e4a", "#66544c", "#584844", "#6a5850"], kk, 0.1),
            rng, lump=0.25, rings=4, segs=6)
    for _ in range(14):                                     # broken rootlets lying about
        i = int(rng.integers(0, kk))
        a = rng.uniform(0, 2 * math.pi)
        L = rng.uniform(40, 110)
        p0 = np.array([x[i], n[i], 3.0])
        d = np.array([math.cos(a), math.sin(a), 0.0])
        B.tube(mb("bark"), [p0, p0 + d * L * 0.5 + rng.normal(0, 8, 3) * (1, 1, 0), p0 + d * L], [5, 4, 2], pick(rng, A.AMBER_BARK, 1)[0] * 0.8,
               sides=5, rng=rng)


# =========================================================================== the tunnel's banks
def build_banks():
    """Blocks fallen along the tunnel's sides and on the banks over the chamber's front, as tall as the camera's line
    over the walk allows. (Roots run along the banks' tops stood as hoops over their uneven tops, and were taken out.)"""
    rng = np.random.default_rng(316112)
    placed = 0
    for _ in range(400):
        if placed >= 26:
            break
        x = rng.uniform(-1400, 1400)
        n = rng.uniform(-2700, -700)
        if wall_sd(x, n) < 40 or abs(x) < 300:
            continue
        g = cap_height(x, n)
        r = rng.uniform(110, 260)
        top = g + r * 0.9
        if not fits(x, n, top) or not fits(x + r * 0.7, n, top) or not fits(x - r * 0.7, n, top):
            continue
        A.rock_block(B, mb, rng, (x, n, g + r * 0.25), (r, r * rng.uniform(0.7, 1.0), r * rng.uniform(0.5, 0.7)), colours=A.LAIR_ROCK,
                     mat="rock", cuts=12, flat_top=0.7)
        placed += 1
    # follow-up: roots come over the chamber's rim and away over the banks, riding their tops (each point set on the
    # bank, so none stands as a hoop), the stone's light on their crowns: the dark band has something in it
    rng = np.random.default_rng(316122)
    done = 0
    for _ in range(300):
        if done >= 9:
            break
        s0 = rng.uniform(WS[0], WS[-1])
        p, nn = wl_at(np.array([s0]))
        p, nn = p[0], nn[0]
        if not (-1500 < p[1] < -650) or abs(p[0]) < 380 or TOPS["top"][min(np.searchsorted(WS, s0), len(WS) - 1)] > 900:
            continue
        d = -nn * 0.6 + np.array([0.25 * np.sign(p[0]), -0.75])
        d = d / np.linalg.norm(d)
        sd = np.array([-d[1], d[0]])
        L, r0 = rng.uniform(600, 1300), rng.uniform(34, 62)
        ph = rng.uniform(0, 6.3)
        q = [p + nn * 30 + d * L * f + sd * 210 * (math.sin(f * 5.0 + ph) - math.sin(ph)) * f ** 0.6 for f in np.linspace(0, 1, 9)]
        rr = r0 + (10 - r0) * np.linspace(0, 1, 9)
        pts = np.array([(x, n_, cap_height(x, n_) + r * 0.3) for (x, n_), r in zip(q, rr)])
        pts[0, 2] = min(pts[0, 2], TOPS["top"][min(np.searchsorted(WS, s0), len(WS) - 1)] - r0 * 0.3)
        if not all(fits(x, n_, h + r * 1.2) for (x, n_, h), r in zip(pts, rr)):
            continue
        A.root(B, mb, rng, pts, r0, 10.0, knots=4, wander=0.3, rootlets=2, rootlet_len=(120.0, 300.0), sides=10,
               colours=dim(A.AMBER_BARK, 0.8), per=4)
        done += 1
    print("bank roots:", done)


# =========================================================================== the front piece: the root arch (10)
def arch_line():
    """The arch's centre line in the (east, up) plane at ARCH_Z, foot to foot."""
    ctrl = np.array([(-400, -40), (-396, 260), (-355, 500), (-240, 680), (-92, 755), (0, 765), (92, 755), (240, 680), (355, 500),
                     (396, 260), (400, -40)], float)
    return PL.smooth_path(ctrl, 8)


def build_arch():
    """Front piece 10: three roots braided into one arch over the tunnel's mouth (the arena's three-strand arch), their
    bark lengthwise, a few rootlets under the crown; at each foot the strands part and grip the ground and the bank,
    spreading away from the walk."""
    pid = PIECE["arch"]
    rng = np.random.default_rng(316113)
    c = arch_line()
    seg = np.linalg.norm(np.diff(c, axis=0), axis=1)
    arc = np.concatenate([[0.0], np.cumsum(seg)])
    tan = np.gradient(c, axis=0)
    tan /= np.linalg.norm(tan, axis=1, keepdims=True)
    nrm = np.stack([-tan[:, 1], tan[:, 0]], -1)                      # in the arch's plane, toward its inside
    period = 760.0
    ends = np.clip(np.minimum(arc, arc[-1] - arc) / 260.0, 0, 1)    # the braid opens out toward the feet
    for k, r0 in enumerate((54.0, 45.0, 40.0)):
        tw = 2 * math.pi * k / 3 + arc / period * 2 * math.pi
        rho = 52.0 + 70.0 * (1 - ends)                               # follow-up: looser, so it reads as three
        ox = nrm[:, 0] * np.cos(tw) * rho * (0.45 + 0.55 * ends)       # at the feet they part along the tunnel, not into it
        oh = nrm[:, 1] * np.cos(tw) * rho
        on_ = np.sin(tw) * rho * (0.85 + 0.6 * (1 - ends))
        P = np.stack([c[:, 0] + ox, ARCH_Z + on_, c[:, 1] + oh], -1)
        sel = P[:, 2] > 120
        P = P[sel]
        A.root(B, mb, rng, P, r0, r0 * 0.9, piece=pid, knots=5, wander=0.12, rootlets=0, sides=12, colours=A.AMBER_BARK, per=1)
        # each strand's two ends grip the ground: away from the walk, along the bank's foot or into it
        for end in (0, -1):
            q = P[end]
            sx = 1.0 if q[0] > 0 else -1.0
            a = math.atan2(q[1] - ARCH_Z, 0.35 * sx) if abs(q[1] - ARCH_Z) > 15 else (0.0 if sx > 0 else math.pi)
            d = np.array([math.cos(a), math.sin(a)])
            d = d / np.linalg.norm(d)
            foot = np.array([q[0] + d[0] * 40, q[1] + d[1] * 40, 0.0])
            pts = np.array([q, (q + foot) / 2 + (sx * 12, 0, 20), foot + (sx * 25, 0, r0 * 0.3)])
            A.root(B, mb, rng, pts, r0 * 0.95, r0 * 0.85, piece=pid, knots=1, wander=0.1, sides=10, colours=A.AMBER_BARK, per=3)
            out = np.array([sx * 0.8, d[1] * 0.9])
            A.root_flare(B, mb, rng, foot + (sx * 25, 0, 0), out / np.linalg.norm(out), r0 * 0.85, n=3, reach=(150.0, 300.0),
                         spread=1.3, colours=A.AMBER_BARK, piece=pid, sink=0.3)
    # rootlets hanging under the crown, short (they hang over the walk)
    for k in range(10):
        f = rng.uniform(0.3, 0.7)
        i = int(f * (len(c) - 1))
        x = c[i, 0] + rng.normal(0, 20)
        top = c[i, 1] - 60
        ln = rng.uniform(40, 120)
        pts = [(x, ARCH_Z + rng.normal(0, 20), top), (x + rng.normal(0, 6), ARCH_Z + rng.normal(0, 20), top - ln * 0.5),
               (x + rng.normal(0, 10), ARCH_Z + rng.normal(0, 25), top - ln)]
        A.root(B, mb, rng, np.array(pts), rng.uniform(5, 11), 1.5, piece=pid, knots=1, wander=0.5, hairs=int(rng.integers(0, 3)),
               colours=A.AMBER_BARK, sides=6, per=3)


# =========================================================================== materials, light, render
MATS = {
    "rock": A.mat_cave(B, "rock", floor_mask=False, cracks=0.3), "earth": A.mat_earth(B, cell=215.0), "bark": B.mat_bark(),
    "crystal": A.mat_crystal(B, glow=0.2), "metal": B.mat_rough("metal", 6.0, 0.2, rough=0.55, bump=0.3),
    "glass": A.mat_glass(B), "black": B.mat_emit("black", "#000000", 0.0),
    "orb": A.mat_orb(B, heart=(1.0, 0.86, 0.56), mid=(1.0, 0.5, 0.13), rim=(0.5, 0.11, 0.02), blend=0.74, look=0.8, light=6.0),
    "halo": A.mat_halo(B, colour=(1.0, 0.5, 0.16), strength=0.15),
}


def spot(name, pos, target, angle_deg, blend, colour, power, radius=0.8):
    """A spot light from ``pos`` toward ``target`` (world units) (depths.py's)."""
    import bpy
    from mathutils import Vector
    ld = bpy.data.lights.new(name, "SPOT")
    ld.energy, ld.color, ld.shadow_soft_size = power, colour, radius
    ld.spot_size, ld.spot_blend = math.radians(angle_deg), blend
    ob = bpy.data.objects.new(name, ld)
    ob.location = tuple(float(v) * BB.SCALE for v in pos)
    ob.rotation_euler = Vector(np.asarray(target, float) - np.asarray(pos, float)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(ob)


def main():
    import bpy
    wall_tops()                       # first: the roots read the wall's tops, and the wall is stained round the roots
    plan_wall_roots()
    build_walls()
    build_wall_roots()
    great_roots()
    build_floor_roots()
    build_throne()
    build_veins()
    build_lanterns()
    build_floor()                     # after the roots: their stains are in its colours
    build_knuckles()
    build_stone()
    build_crystals()
    build_spikes()
    build_grit()
    build_banks()
    build_arch()
    for (mat, piece), m in MBS.items():
        ob = m.build(f"{mat}_{piece}", MATS[mat], pass_index=piece, shadow=mat not in ("halo",))
        if mat == "halo" and ob is not None:                    # seen by the camera only: it lights nothing
            ob.visible_diffuse = ob.visible_glossy = ob.visible_transmission = ob.visible_volume_scatter = False
    bpy.context.view_layer.pass_alpha_threshold = 0.5
    ceil = B.MB()                                    # the roof, which nobody sees: it keeps the light in
    ceil.add([(-3200, -3600, 3500), (3200, -3600, 3500), (3200, 2200, 3500), (-3200, 2200, 3500)], hexc("#0c0a0e"), quads=[(3, 2, 1, 0)])
    ceil.build("ceiling", MATS["rock"], camera=False)
    S.world("#1c1626", 0.02)
    # the room's own violet ambient, from above (the arena's every shadow leans violet), weak: the lamp-stone does the rest
    S.area("VioletFill", (0, -900, 3300), 2600, colour=(0.6, 0.55, 0.9), power=90.0, aim=(0, 0.3, -1))
    ox, on, oz = ORB
    S.point("LampStone", (ox, on - ORB_R - 330, oz + 120), colour=(1.0, 0.7, 0.34), power=2200.0, radius=1.2)
    # the stone's light pools on the floor before the throne (an omni lamp strong enough for that lit the walls, which
    # face it, brighter than the floor it grazes)
    spot("StonePool", (ox, on - 250, 1500), (ox, on - 900, 0), 80.0, 0.9, (1.0, 0.7, 0.36), 9000.0, radius=2.0)
    S.point("LampStoneFloor", (ox, on - 520, 300), colour=(1.0, 0.68, 0.36), power=480.0, radius=1.5)
    S.point("TunnelGlow", (0, -2750, 300), colour=(0.55, 0.62, 1.0), power=150.0, radius=1.0)    # the way out reads as one
    S.point("ArchFace", (0, -2150, 1100), colour=(0.6, 0.58, 0.95), power=120.0, radius=2.0)     # models the arch's dark side
    # follow-up: the stone's light reaches the arch: its crown and the strands' upper sides, and the banks' tops beside it
    spot("ArchRim", (0, -420, 1250), (0, ARCH_Z, 700), 44.0, 0.7, (1.0, 0.66, 0.32), 5200.0, radius=1.5)
    # ... and spills, weak, over the banks either side of the tunnel: their tops and the roots on them have a form
    spot("BankSpill", (0, -200, 2000), (0, -2000, 100), 120.0, 1.0, (1.0, 0.62, 0.34), 3000.0, radius=3.0)
    S.render()


main()

"""HM_MOUTH (31607) -- Thornwood, Cliff Hollow, the ART PASS: the end of the Thornwood and the door to Bellroot Cave.

    blender -b --factory-startup -P studies/village-cave-campaign/artpass/mouth.py -- --tag art [--spp 160]
            [--res 100] [--haze 1] [--lamps 1] [--save_blend 0]

Same camera (out/mouth/cam.json, checked against the engine before it renders), same ground plan (plans/mouth.py: the
walkable floor, the doors, every spot), the same two front pieces at the same places (the mouth's rock lip with its
roots 10, the west boulder 11). Only the picture changes. Writes out/mouth/render_<tag>.npz and out/mouth/lights.json;
``finish.py --room mouth`` turns the renders into the room's art.

The clearing sits between the trail (the forest you come from) and Glowworm Hall (the cave you go into), and is made of
both. The forest is the trail's: ferns, brambles, leaf litter, a cold light from above through a canopy the camera never
sees, a thin haze lit only where the sun comes through its gaps. The cliff is the hall's rock in daylight: beds of
layered stone, each standing out or set back, swelling and pinching out, a few broken into blocks at their joints,
ledges with moss and ferns on them. Roots come down the cliff from the forest above, gather at the mouth and pour out of it over the rock lip and
across the clearing (it is Bellroot Cave: in the hall they climb down the walls); one heaves up out of the ground in an
arch at the west edge (the "roots" read). The mouth is dark inside. On the right is the Lost Hunter's camp: a campfire,
a tent, the fallen log, his gear, and a lit lantern by the save moogle's spot. The fire and the lantern are the only
warm light.

THE LAMPS: ``--lamps 0`` renders the same scene with the fire out and the lantern dark (no flames, no point lights,
dark glass, cold embers). The plate is the lamps-out picture; ``finish.py --unlit`` makes the additive light layers
from the difference, one per light (out/mouth/lights.json gives each its spot), so the warm light is painted on top of
a cold picture and a character standing in front of the fire covers it.
THE PASSES RENDER: render again with ``--tag passes --haze 0 --lamps 0 --spp 4`` and finish with ``--passes passes``:
Cycles writes the index and depth passes from one sample, and a ray that scattered in the haze first leaves a hole.
The land (its height function, the cliff line, the roots' courses) is the blockout's, copied from scenes/mouth.py; the
art pass moves the cliff top's plateau back behind the deeper face and keeps it out of the throat, both unseen. Keep
the two in step. Nothing in the plan moved.
"""
import json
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

ARGS = {"haze": 1.0, "lamps": 1.0}
_argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for i in range(0, len(_argv) - 1, 2):
    k = _argv[i].lstrip("-")
    if k in ARGS:
        ARGS[k] = float(_argv[i + 1])
LAMPS = ARGS["lamps"] > 0

S = BB.Stage("mouth")
RNG = np.random.default_rng(31607)
K = S.room.plan()                       # the plan module: MX, FACE_Z, FIRE, FIRE_R, LOG_X, BOULDER, SAVE
MX, FACE_Z = K.MX, K.FACE_Z
FIRE, FIRE_R = K.FIRE, K.FIRE_R
LOG_X, BOULDER, SAVE = K.LOG_X, K.BOULDER, K.SAVE
ARCH_HALF, ARCH_SPRING, ARCH_TOP = 300.0, 600.0, 900.0  # scenes/mouth.py: the opening's half-width, spring, crown
PIECE = {name: pid for pid, (name, _foot) in S.plan.pieces.items()}     # mouth 10, boulder 11
PROJECT, HIDES = A.occluder(S)
SUN = B.unit(np.array([-0.62, 0.38, -0.69]))  # the way sunlight travels: from high behind the camera's RIGHT, so the
                                              # camp lies in the cliff's shade and the left of the cliff takes the light
CANOPY_UP = 4300.0
TENT = (1370.0, 40.0)                         # scenes/mouth.py's (1420, -60), a little in from the frame's edge
WAY_LANTERN = (470.0, 560.0)                  # the villagers' way lantern, dark, right of the mouth and north of the walk
LANTERN_FOOT = (1068.0, -335.0)               # the lantern's stick, just off the floor's east edge, by the save spot
MBS = {}


def mb(mat, piece=0):
    return MBS.setdefault((mat, piece), B.MB())


# --------------------------------------------------------------------------- the land (scenes/mouth.py's)
NPZ = S.npz
X0, Z0, CELL = float(NPZ["x0"]), float(NPZ["z0"]), float(NPZ["cell"])
DIST = NPZ["dist"]


def dist_at(x, n):
    H, W = DIST.shape
    i = np.clip(((np.asarray(n, float) - Z0) / CELL).astype(int), 0, H - 1)
    j = np.clip(((np.asarray(x, float) - X0) / CELL).astype(int), 0, W - 1)
    return DIST[i, j]


def base(x):
    """The cliff line (the blockout's): the face curves forward on both sides, so the clearing sits in a hollow."""
    x = np.asarray(x, float)
    return FACE_Z - 0.00024 * (x - MX) ** 2 + 35 * np.sin(x / 170.0) * np.clip(np.abs(x - MX) / 400 - 0.4, 0, 1)


def cliff_h(x):
    x = np.asarray(x, float)
    return 2050 + 260 * np.sin(x / 610.0 + 0.7) + 140 * np.cos(x / 233.0)


def top_h(x):
    """The art pass's rim: never lower than the top of the frame, so the cliff fills the top of the picture."""
    return np.maximum(cliff_h(x), 2150.0) + 220.0


def arch_half(h):
    h = np.asarray(h, float)
    t = np.clip((h - ARCH_SPRING) / (ARCH_TOP - ARCH_SPRING), 0, 1)
    return np.where(h >= ARCH_TOP, 0.0, ARCH_HALF * np.sqrt(np.clip(1 - t ** 2, 0, 1)))


ROOTS = [                                                    # scenes/mouth.py's: (path, radius at the mouth)
    ([(MX - 90, 1000), (MX - 140, 640), (-560, 330), (-860, 20), (-1000, -200)], 68),
    ([(MX + 40, 1000), (MX + 70, 560), (40, 160), (230, -260), (180, -640), (-20, -980)], 62),
    ([(MX + 150, 980), (60, 640), (420, 420), (820, 330), (1250, 380)], 55),
    ([(MX - 200, 940), (-700, 760), (-1200, 640), (-1700, 420)], 60),
    ([(MX - 40, 1000), (MX - 20, 700), (-380, 120), (-560, -420), (-800, -820)], 42),
]
ROOT_PATHS = [PL.smooth_path(p, 10) for p, _r in ROOTS]


def root_dist(x, n):
    dd = np.full(np.shape(x), 1e9)
    for path in ROOT_PATHS:
        for i in range(len(path) - 1):
            dd = np.minimum(dd, PL._point_seg_dist(x, n, path[i], path[i + 1]))
    return dd


WAYS = [PL.smooth_path(w, 10) for w in (                    # the trodden ways: the trail up to the mouth, and off to the camp
    [(120, -2700), (90, -2300), (30, -1850), (-70, -1300), (-170, -500), (MX, 250), (MX, 1300)],
    [(-40, -1500), (240, -1150), (420, -640), (700, -380)],
)]


def way_dist(x, n):
    dd = np.full(np.shape(x), 1e9)
    for path in WAYS:
        for i in range(len(path) - 1):
            dd = np.minimum(dd, PL._point_seg_dist(x, n, path[i], path[i + 1]))
    return dd


def off_way(x, n):
    """0 on the trodden ways and round the fire, 1 where few feet go (broken up, so the way's edge wanders)."""
    wob = 90 * (B.fbm(np.asarray(x, float) / 260.0 + 31, np.asarray(n, float) / 260.0 + 4, 3, 53) - 0.5) * 2
    o = np.clip((way_dist(x, n) + wob - 150) / 230.0, 0, 1)
    return o * np.clip((np.hypot(np.asarray(x) - FIRE[0], np.asarray(n) - FIRE[1]) - FIRE_R - 110) / 200.0, 0, 1)


def in_throat(x, n):
    return (np.abs(np.asarray(x) - MX) < 720) & (np.asarray(n) < 2200)


def height(d, x, n):
    """The blockout's land: flat on the walk, banks rising off it, the cliff's plateau behind the face. The art pass's
    face stands up to 120 deeper than the blockout's, so the plateau starts 200 further back; and it is kept out of the
    throat, whose walls and roof are their own (both unseen from the camera)."""
    bank = np.clip((d - 60) / 800.0, 0, 1) ** 1.4 * 240
    noise = 30 * np.sin(x / 310.0) * np.cos(n / 270.0) * np.clip((d - 100) / 300, 0, 1)
    t = np.clip((n - base(x) - 200) / 60.0, 0, 1)
    carve = np.clip((d - 50) / 90.0, 0, 1)
    top = top_h(x) + 40 * np.sin(x / 140.0) * np.cos(n / 190.0)
    return np.maximum(bank + noise, top * t * carve * ~in_throat(x, n))


GSTEP = 30.0
GXS = np.arange(-3300, 3301, GSTEP)
GNS = np.arange(-3800, 2401, GSTEP)
DIRT = ["#524e44", "#4c483f", "#565147", "#48453d"]          # packed earth under the cliff: grey, a breath brown, not
                                                              # the trail's brown (brown earth checked warm on every grade
                                                              # that kept the lit rock inside the mood band; grey-olive
                                                              # went teal, like concrete)
FLOOR_DARK = ["#3a3a2c", "#33352a"]                           # damp soil at the cliff's foot


def build_ground():
    Xg, Ng = np.meshgrid(GXS, GNS)
    D = dist_at(Xg, Ng)
    Hh = height(D, Xg, Ng)
    mott = B.fbm(Xg / 380.0 + 2, Ng / 380.0 + 5, 3, 7)[..., None]
    fl = np.array([hexc(c) for c in A.FOREST_FLOOR])
    floor = fl[0] * (1 - mott) + fl[3] * mott
    moss = np.clip((B.fbm(Xg / 520.0 + 9, Ng / 520.0 + 1, 3, 12) - 0.55) * 4, 0, 1)[..., None]
    floor = floor * (1 - moss * 0.6) + hexc(A.MOSS[0]) * moss * 0.6
    dr = hexc(DIRT[0]) * (1 - mott * 0.5) + hexc(DIRT[3]) * (mott * 0.5)
    # the clearing is trodden earth, bare where the roots have killed the grass: greyer than the trail's
    rd = root_dist(Xg, Ng)
    dead = np.clip(1 - (rd - 60) / 140.0, 0, 1)[..., None]
    dr = dr * (1 - 0.25 * dead) + hexc("#6e6a58") * (0.25 * dead)
    ash = np.clip(1 - (np.hypot(Xg - FIRE[0], Ng - FIRE[1]) - FIRE_R) / 160.0, 0, 1)[..., None]
    dr = dr * (1 - 0.4 * ash) + hexc("#3a3634") * (0.4 * ash)
    damp = np.clip((B.fbm(Xg / 300.0 + 17, Ng / 300.0 + 3, 3, 23) - 0.48) * 3.5, 0, 1)[..., None]   # damp, darker patches
    dr = dr * (1 - 0.35 * damp) + hexc("#3e3a2e") * (0.35 * damp)
    off = off_way(Xg, Ng)[..., None]                               # off the ways the earth is darker and going green
    dr = dr * (1 + 0.07 * (1 - off))
    dr = dr * (1 - 0.55 * off) + (floor * 0.5 + hexc("#3a3c30") * 0.5) * (0.55 * off)
    walk = np.clip(1 - (D - 20) / 100.0, 0, 1)
    col = floor * (1 - walk[..., None]) + dr * walk[..., None]
    b = base(Xg)
    foot = np.clip(1 - (b - Ng - 120) / 380.0, 0, 1)[..., None]        # damp, dark soil along the cliff's foot
    col = col * (1 - 0.5 * foot) + hexc(FLOOR_DARK[0]) * (0.5 * foot)
    # inside the mouth: the trodden floor falls away to black
    inside = np.clip((Ng - (FACE_Z - 80)) / 380.0, 0, 1) * (np.abs(Xg - MX) < 700)
    col = col * (1 - 0.93 * inside[..., None])                     # (not quite: the glowworms' light finds it)
    col = col * (1 - 0.35 * np.clip((-Ng - 2300) / 1200.0, 0, 1))[..., None]   # the wood's floor darker toward the camera
    v = np.stack([Xg, Ng, Hh], -1).reshape(-1, 3)
    W, Hn = len(GXS), len(GNS)
    idx = np.arange(W * Hn).reshape(Hn, W)
    q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
    mask = walk * (1 - inside) * (1 - 0.6 * off[..., 0])
    mb("soil").add(v, col.reshape(-1, 3), quads=q, uv=np.stack([mask.ravel(), np.zeros(mask.size)], -1), smooth=True)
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


# --------------------------------------------------------------------------- the cliff: the hall's rock, layered
ROCK = ["#5e5b57", "#585651", "#625f5a", "#54524e", "#5c5955", "#5a5752", "#605c58"]   # grey, a breath warm: the sky and
# the teal shade make it the hall's violet-grey; violet-grey under them came out periwinkle
FALLEN = ["#504d49", "#4b4845", "#53504b", "#484643"]       # blocks fallen from it: their flat tops see the whole sky
ST = A.Strata(B, np.random.default_rng(316070), 2900.0, x0=-3600.0, x1=3600.0, band=(170.0, 640.0), joint=(900.0, 2600.0),
              unjointed=0.85, joint_depth=22.0, joint_width=18.0, warp=130.0, dip=0.09, pinch=170.0, ledge_floor=-0.25,
              colours=ROCK)
# the beds dip gently west, swell and pinch out; few are jointed, and their undercuts come and go (a test with every bed
# jointed and undercut end to end read as a wall of masonry)


def hole_sd(X, H):
    """How far (x, h) on the face is outside the cave's opening (negative inside): a round top on upright jambs."""
    ax = np.abs(np.asarray(X, float) - MX)
    H = np.asarray(H, float)
    e = np.sqrt((ax / ARCH_HALF) ** 2 + (np.clip(H - ARCH_SPRING, 0, None) / (ARCH_TOP - ARCH_SPRING)) ** 2)
    jag = 8 * np.sin(H / 53.0) + 6 * np.sin(ax / 41.0 + 1.0)
    return np.where(H <= ARCH_SPRING, ax - ARCH_HALF, (e - 1) * ARCH_HALF * 0.85) + jag


FISSURES = [(-1380.0, 0.0, 2900.0), (-700.0, 1300.0, 2900.0), (560.0, 400.0, 2900.0), (1320.0, 0.0, 2600.0), (2000.0, 0.0, 2900.0)]


def face_off(X, H):
    """How far the face stands out at (x, h): the bedding and the face's big forms, and the mouth's raised lip. (No bed
    stands out over the opening: from the camera's height its straight edge hid the arch's round crown.)"""
    X, H = np.broadcast_arrays(np.asarray(X, float), np.asarray(H, float))
    o = ST.offset(X, H)
    ax = np.abs(X - MX)
    # the face's big forms: buttresses and gullies, bulges and bays (flattened near the mouth, so the arch stands upright)
    mass = (190 * (B.fbm(X / 620.0 + 2, H / 900.0 + 7, 3, 91) - 0.5) * 2 + 60 * np.sin(X / 270.0 + 1.6 * np.sin(H / 640.0))
            + 25 * np.sin(X / 113.0 + H / 410.0) + 90 * np.sin(X / 900.0 + 0.8) * np.clip(H / 1500.0, 0, 1))
    for (xf, h0, h1) in FISSURES:                         # a few deep cracks running up through many beds
        w = 40 + 25 * np.sin(H / 170.0 + xf)
        mass = mass - (120 * np.exp(-((X - xf - 45 * np.sin(H / 310.0 + xf)) / w) ** 2) * A.smoothstep((H - h0) / 150.0)
                       * (1 - A.smoothstep((H - h1) / 150.0)))
    o = o + mass * np.clip((ax - 250) / 700.0, 0.2, 1.0)
    sd = np.clip(hole_sd(X, H), 0, None)
    o = o + 75 * np.exp(-(sd / 120.0) ** 2) * (H > -60) - 90 * (1 - A.smoothstep(sd / 45.0)) * (H > -60)   # a lip that
    # stands proud round the opening and turns in at its edge: the rock's thickness, catching the light
    return o


def face_n(X, H):
    return base(X) - face_off(X, H)


def on_face(P, rad=0.0, lift=0.55):
    """Points (x, ?, h) moved onto the face, standing ``lift`` of their radius proud of it."""
    P = np.array(P, float)
    P[:, 1] = face_n(P[:, 0], P[:, 2]) - np.asarray(rad) * lift
    return P


FDX, FDH = 14.0, 14.0


def build_cliff():
    xs = np.arange(-2900, 2901, FDX)
    hs = np.arange(-80, float(top_h(xs).max()) + FDH, FDH)
    X, H = np.meshgrid(xs, hs)                                       # [h, x]
    tops = top_h(xs)
    Hc = np.minimum(H, tops[None, :])
    O = face_off(X, Hc)
    N = base(X) - O
    col = ST.colour(X, Hc)
    # light and moss by the surface's own shape: a ledge's top (the face steps back going up) is pale and mossy, an
    # undercut (it steps out going up) dark; low on the face damp and greener; wet streaks below some ledges
    dO = np.gradient(O, FDH, axis=0)
    ledge = np.clip(-dO * 1.2, 0, 1)[..., None]
    under = np.clip(dO * 1.0, 0, 1)[..., None]
    mossc = np.array([hexc(c) for c in A.CLIFF_MOSS])
    mz = mossc[(np.abs(X * 7 + Hc * 3).astype(int) // 97) % len(mossc)]
    mfac = ledge * np.clip((B.fbm(X / 210.0 + 5, Hc / 210.0, 3, 41) - 0.35) * 3, 0, 1)[..., None]
    col = col * (1 - 0.5 * mfac) + mz * (0.5 * mfac)
    col = col * (1 + 0.12 * ledge) * (1 - 0.3 * under)
    low = np.clip(1 - Hc / 500.0, 0, 1)[..., None]
    col = col * (1 - 0.3 * low) + hexc("#3c4238") * (0.3 * low)
    streak_x = np.random.default_rng(31671).uniform(-2600, 2600, 26)
    streak = np.zeros(X.shape)
    for sx in streak_x:
        w = np.random.default_rng(int(sx * 10) % 9973).uniform(25, 70)
        top_s = np.random.default_rng(int(sx) % 7919).uniform(500, 2200)
        streak = np.maximum(streak, np.clip(1 - np.abs(X - sx - 20 * np.sin(Hc / 160.0)) / w, 0, 1)
                            * np.clip((top_s - Hc) / 400.0, 0, 1) * np.clip(Hc / 300.0, 0, 1))
    col = col * (1 - 0.32 * streak[..., None]) + hexc("#2e3a32") * (0.12 * streak[..., None])
    col = col * (1 - 0.38 * root_stain(X, Hc)[..., None])        # damp and dark round the roots that creep over it
    near_top = np.clip((Hc - (tops[None, :] - 500)) / 500.0, 0, 1)[..., None]   # the rim: grass and moss creep over
    col = col * (1 - 0.45 * near_top) + hexc("#3c4a30") * (0.45 * near_top)
    shade = (1 - 0.5 * A.smoothstep((Hc - 950) / 1300.0)) * (1 - 0.3 * A.smoothstep((np.abs(X - MX) - 1000) / 900.0))
    col = col * shade[..., None]
    V = np.stack([X, N, Hc], -1).reshape(-1, 3)
    C = col.reshape(-1, 3)
    nh, nx = H.shape
    i, j = np.meshgrid(np.arange(nh - 1), np.arange(nx - 1), indexing="ij")
    a = (i * nx + j).ravel()
    quads = np.stack([a, a + 1, a + nx + 1, a + nx], -1)
    qx = (X[:-1, :-1] + X[1:, 1:]).ravel() / 2
    qh = (H[:-1, :-1] + H[1:, 1:]).ravel() / 2
    top_q = np.minimum(tops[:-1], tops[1:])[None, :].repeat(nh - 1, 0).ravel()
    sd = hole_sd(qx, qh)
    hole = (sd < 0) & (qh > -70)
    over = qh - FDH / 2 > top_q
    lip = (sd < 200) & (qh < ARCH_TOP + 470) & (np.abs(qx - MX) < 700) & ~hole
    # the kept quads' corners that fall inside the opening are slid out onto its edge, so the edge is a smooth curve,
    # not the grid's staircase
    kept = quads[~hole & ~over]
    vin = np.unique(kept.ravel())
    vx, vh = V[vin, 0], V[vin, 2]
    inside = (hole_sd(vx, vh) < 0) & (vh > -70)
    vin, vx, vh = vin[inside], vx[inside], vh[inside]
    cx, ch = np.full(len(vx), MX), np.minimum(vh, ARCH_SPRING)
    lo, hi = np.ones(len(vx)), np.full(len(vx), 1.8)
    for _ in range(18):
        mid = (lo + hi) / 2
        out_ = hole_sd(cx + (vx - cx) * mid, ch + (vh - ch) * mid) >= 0
        hi, lo = np.where(out_, mid, hi), np.where(out_, lo, mid)
    nx_, nh_ = cx + (vx - cx) * hi, ch + (vh - ch) * hi
    V[vin, 0], V[vin, 2] = nx_, nh_
    V[vin, 1] = base(nx_) - face_off(nx_, nh_)
    A.add_quads(mb("cliff", PIECE["mouth"]), V, C, quads[lip & ~over], smooth=True)
    A.add_quads(mb("cliff"), V, C, quads[~lip & ~hole & ~over], smooth=True)
    # the cap: from each column's top back over the plateau (grass and moss)
    v2 = np.stack([xs, base(xs) - face_off(xs, tops) + 10, tops], -1)
    v3 = np.stack([xs, base(xs) + 420, tops + 30], -1)
    capc = np.array([hexc("#3c4a30")] * len(xs))
    mb("cliff").add(np.vstack([v2, v3]), np.vstack([capc, capc * 0.85]),
                    quads=[(k, k + 1, len(xs) + k + 1, len(xs) + k) for k in range(len(xs) - 1)])
    return O


def build_throat():
    """The cave's throat behind the opening: a vault of the same rock, bending away to the left and falling into black."""
    ns = np.arange(FACE_Z - 110, 2050, 30.0)
    th = np.linspace(-0.08, math.pi + 0.08, 30)
    N, T = np.meshgrid(ns, th, indexing="ij")
    t = np.clip((N - FACE_Z) / 1100.0, 0, 1)
    cx = MX - 220 * t ** 2
    w = (ARCH_HALF + 40) * (1 - 0.18 * t)
    hh = (ARCH_TOP + 70) * (1 - 0.22 * t)
    bump = 1 + 0.08 * (B.fbm(N / 90.0, T * 3.0, 3, 61) - 0.5) * 2
    Xv = cx + w * np.cos(T) * bump
    Zv = np.maximum(hh * np.sin(T) * bump, -40)
    fade = np.clip(1 - (N - FACE_Z + 60) / 800.0, 0.07, 1) ** 1.5      # the rock is there to be found by the glow inside
    base_c = hexc("#4a4250")
    C = base_c[None, None, :] * fade[..., None] * (0.85 + 0.3 * B.fbm(N / 60.0 + 3, T * 5.0, 2, 7))[..., None]
    V = np.stack([Xv, N, Zv], -1).reshape(-1, 3)
    nn, nt = N.shape
    i, j = np.meshgrid(np.arange(nn - 1), np.arange(nt - 1), indexing="ij")
    a = (i * nt + j).ravel()
    mb("cliff").add(V, C.reshape(-1, 3), quads=np.stack([a, a + nt, a + nt + 1, a + 1], -1), smooth=True)
    end = ns[-1]
    cxe = float(MX - 220)
    mb("black").add([(cxe - 600, end, -60), (cxe + 600, end, -60), (cxe + 600, end, 1300), (cxe - 600, end, 1300)],
             (0.0, 0.0, 0.0), quads=[(0, 1, 2, 3)])


def throat_at(n, th, inset=0.0):
    """A point on the throat's vault (build_throat's, without its bumps), ``inset`` in from the rock, and the way out of it."""
    n, th = np.asarray(n, float), np.asarray(th, float)
    t = np.clip((n - FACE_Z) / 1100.0, 0, 1)
    cx = MX - 220 * t ** 2
    w = (ARCH_HALF + 40) * (1 - 0.18 * t)
    hh = (ARCH_TOP + 70) * (1 - 0.22 * t)
    out = np.stack([-np.cos(th), np.zeros_like(th), -np.sin(th) * 0.6], -1)
    P = np.stack([cx + w * np.cos(th), n, np.maximum(hh * np.sin(th), 0.0)], -1)
    return P + out * inset, out


def seen_in_throat(P):
    """Is a point inside the throat under the camera's line through the opening's top? (The rest is unseen.)"""
    return P[:, 2] < ARCH_TOP - 60 - 0.5 * (P[:, 1] - FACE_Z)


def build_throat_glow():
    """What the cave is, seen from outside: Glowworm Hall's first glowworms on the throat's walls, thicker the deeper
    in, two small clusters of its crystals at the foot of the far wall, and their blue-green light on the rock and the
    floor. They are the cave's own light, in the plate, lamps on or out. All of it is past the door (z 930) or on the
    walls, so nobody walks behind it."""
    rng = np.random.default_rng(31690)
    k = 1100                                                  # (few and small: the camera sees the walls edge on, and many
    n = FACE_Z + 420 + 760 * rng.uniform(0, 1, k) ** 0.8      # beads there ran together into two flat cyan slabs)
    th = rng.uniform(0.04, math.pi - 0.04, k)
    P, out = throat_at(n, th, 14.0)
    drift = B.fbm(n / 150.0 + 3, th * 2.2 + 1, 3, 77)
    ok = seen_in_throat(P) & (drift > 0.5) & (rng.uniform(0, 1, k) < np.clip((n - FACE_Z) / 900.0, 0.25, 1))
    P, out = P[ok], out[ok]
    bright = rng.uniform(0, 1, len(P)) < 0.2
    A.glowworms(B, mb, rng, P[bright], out[bright], thread=(8.0, 60.0), bead=(5.0, 7.5), mat="glowworm", silk_r=0.6)
    A.glowworms(B, mb, rng, P[~bright], out[~bright], thread=(6.0, 40.0), bead=(3.6, 5.5), mat="glowdim", silk_r=0.6)
    print(f"throat: {len(P)} glowworms ({int(bright.sum())} bright)")
    for (nn, th_, size) in ((FACE_Z + 520, 0.10, 150.0), (FACE_Z + 860, 0.22, 190.0), (FACE_Z + 330, math.pi - 0.08, 110.0)):
        Pc, oc = throat_at(np.array([nn]), np.array([th_]), 30.0)
        x, n_, z = Pc[0]
        hid = HIDES(x, n_, size * 0.5, top=z + size)
        print(f"throat crystal at ({x:.0f}, {n_:.0f}, {z:.0f}) hides a walker: {hid}")
        if hid:
            continue
        for _ in range(2):
            A.crystals(B, mb, rng, Pc[0] + rng.normal(0, size * 0.18, 3) * (1, 1, 0.3), int(rng.integers(3, 6)), size * rng.uniform(0.6, 1.0),
                       axis=(oc[0][0], -0.25, 0.9), spread=0.45, colours=["#3a7ab8", "#4a8ec8", "#3470a8", "#5a9ad0"])
        S.point(f"ThroatCrystal{int(nn)}", (x + oc[0][0] * 120, n_ - 40, z + 150), colour=(0.62, 0.86, 1.0), power=14.0, radius=0.3)
    # (deep in, past the bend: nearer the opening it lit the jambs' inner sides, two flat cyan slabs)
    S.point("ThroatGlow", (MX - 110, FACE_Z + 800, 300), colour=(0.42, 0.95, 0.82), power=7.0, radius=0.6)
    S.point("ThroatGlowDeep", (MX - 200, FACE_Z + 1080, 260), colour=(0.42, 0.95, 0.82), power=20.0, radius=0.6)


# --------------------------------------------------------------------------- roots: down the cliff, out of the mouth
def piece_of(P):
    """The mouth's piece takes a root where it hangs over or beside the opening; the plate takes the rest."""
    return np.where((P[:, 2] < ARCH_TOP + 430) & (np.abs(P[:, 0] - MX) < 650) & (P[:, 1] > FACE_Z - 260),
                    PIECE["mouth"], 0)


def cliff_root_specs():
    """The Bellroot's roots on the face, as control lines: (points (K,3) on the face, radius, the way into the opening or
    None). A web of them, as over the mouth of Gizamaluke's Grotto: thick and thin, meandering down from the forest above
    and gathering over the opening, where they go in under its top; thin ones spread out across the beds and end; one comes
    down beside the opening to the ground. (Roots straight down the face, standing proud of it, read as a cage of poles.)"""
    rng = np.random.default_rng(31672)
    topz = 2300.0                                             # above the top of the frame
    inside = lambda x, d: [(x, FACE_Z - 80, ARCH_TOP - 40 - d), (x - 10, FACE_Z + 40, ARCH_TOP - 120 - d),
                           (x - 20, FACE_Z + 160, ARCH_TOP - 170 - d)]
    out = []
    # (x at the top, radius, x where it reaches the opening's top, how far into the opening it dips)
    for (xt, r0, xin, d) in ((-760, 30, -400, 30), (380, 28, -40, 0), (-80, 22, -220, 10), (800, 18, 30, 40),
                             (-1150, 15, -470, 50)):
        k = 9
        t = np.linspace(0, 1, k)
        hs = topz + (ARCH_TOP + 70 - topz) * t
        amp, fr, ph = rng.uniform(70, 150), rng.uniform(5.0, 8.0), rng.uniform(0, 6.3)
        xs = xt + (xin - xt) * t ** 1.5 + amp * np.sin(t * fr + ph) * (1 - t) ** 0.8 + rng.normal(0, 18, k) * (1 - t)
        out.append((np.stack([xs, np.zeros(k), hs], -1), r0, inside(xin, d)))
    for _ in range(9):                                        # thin ones: from the rim, spreading, ending on the face
        xt = rng.uniform(-1500, 1300)
        if abs(xt - MX) < 250:
            continue
        ln = rng.uniform(500, 1100)
        k = 6
        t = np.linspace(0, 1, k)
        hs = topz - ln * t
        lean = rng.uniform(-0.5, 0.5) + 0.35 * np.sign(MX - xt)
        xs = xt + lean * ln * t + rng.uniform(40, 90) * np.sin(t * rng.uniform(4, 7) + rng.uniform(0, 6.3))
        out.append((np.stack([xs, np.zeros(k), hs], -1), rng.uniform(8, 13), None))
    xs = np.array([-1000, -930, -830, -760, -700, -665, -680, -730])     # down beside the opening to the ground
    hs = np.array([topz, 1850, 1450, 1080, 760, 480, 230, 40])
    out.append((np.stack([xs, np.zeros(8), hs], -1), 26, None))
    return out


CLIFF_ROOTS = cliff_root_specs()
ROOT_LIFT = 0.3                                               # sunk in the rock: only a third of a root stands proud of it


def root_stain(X, H):
    """0..1: how near (x, h) on the face is to one of the roots on it (the rock round a root is damp and dark)."""
    st = np.zeros(np.shape(X))
    for P, r0, _ in CLIFF_ROOTS:
        q = PL.smooth_path(P[:, [0, 2]], 6)
        d = np.full(np.shape(X), 1e9)
        for i in range(len(q) - 1):
            d = np.minimum(d, PL._point_seg_dist(X, H, q[i], q[i + 1]))
        st = np.maximum(st, np.exp(-(d / (1.9 * r0 + 12)) ** 2))
    return st


def build_cliff_roots():
    def on_rock(Q, rad):
        out = on_face(Q, rad, ROOT_LIFT)
        g = gh(out[:, 0], out[:, 1])
        r = np.broadcast_to(np.asarray(rad, float), (len(out),))
        low = out[:, 2] < g + r * 0.3
        out[low, 2] = g[low] + r[low] * 0.3
        return out

    for (P, r0, into) in CLIFF_ROOTS:
        P = on_face(P, r0, ROOT_LIFT)
        if into is not None:
            P = np.vstack([P, np.array(into, float)])

            def follow(Q, rad):
                cut = np.searchsorted(-Q[:, 2], -(ARCH_TOP + 140))
                Q2 = Q.copy()
                Q2[:cut] = on_face(Q[:cut], np.asarray(rad)[:cut] if np.ndim(rad) else rad, ROOT_LIFT)
                return Q2
        else:
            follow = on_rock
        A.root(B, mb, RNG, P, r0, r0 * (0.5 if into is not None else 0.2), piece=piece_of, knots=6, wander=0.5,
               rootlets=int(r0 / 7), rootlet_len=(150.0, 420.0), follow=follow, sides=10 if r0 > 20 else 7,
               normal=(0.0, 1.0, 0.0))


def build_mouth():
    """Front piece 10: the opening's rim (the face round it is already in the piece), its jamb stones, the curtain of
    roots hanging from the brow, and the roots spilling out over the lip at the jambs' feet."""
    pid = PIECE["mouth"]
    rng = np.random.default_rng(31673)
    for sgn in (-1, 1):                                    # jamb stones, fallen from the brow, off the walk
        for (dx, dn, s) in ((390, -150, (150, 120, 130)), (470, -60, (190, 150, 210)), (560, -230, (110, 90, 90))):
            x, n = MX + sgn * dx, FACE_Z + dn
            z = g1(x, n)
            if HIDES(x, n, s[0] * 0.8, top=z + s[2] * 1.4):
                print(f"jamb stone at ({x:.0f}, {n:.0f}) would stand in front of the walk; left out")
                continue
            A.rock_block(B, mb, rng, (x, n, z + s[2] * 0.55), s, piece=pid, cuts=12, flat_top=0.8, moss=0.6, colours=FALLEN)
    # the curtain: rootlets hanging from the brow into the opening; short over the walk (above head height), long at
    # the sides, where nobody passes
    for k in range(12):
        x = MX + rng.uniform(-ARCH_HALF + 30, ARCH_HALF - 30)
        top = ARCH_SPRING + (ARCH_TOP - ARCH_SPRING) * math.sqrt(max(0.0, 1 - ((x - MX) / ARCH_HALF) ** 2)) - 10
        side = abs(x - MX) > 235
        bot = rng.uniform(140, 420) if side else max(rng.uniform(560, 800), 600.0)
        if bot > top - 40:
            bot = top - rng.uniform(40, 140)
            if not side and bot < 600:
                continue
        n = FACE_Z + rng.uniform(-30, 70)
        hz = np.linspace(top, bot, 6)
        pts = [(x + 18 * math.sin(f * 3 + k) + rng.normal(0, 6), n + rng.normal(0, 8), z) for f, z in zip(np.linspace(0, 1, 6), hz)]
        A.root(B, mb, rng, pts, rng.uniform(7, 15), 2.0, piece=pid, knots=1, wander=0.5, hairs=int(rng.integers(0, 3)), sides=6,
               per=3)
    # roots spilling out over the lip at the jambs' feet and down onto the ground
    for sgn, path, r0 in ((-1, [(MX - 280, FACE_Z + 120, 90), (MX - 330, FACE_Z - 10, 160), (MX - 380, FACE_Z - 120, 60),
                                (MX - 420, FACE_Z - 220, 0)], 46),
                          (1, [(MX + 270, FACE_Z + 120, 80), (MX + 320, FACE_Z - 20, 170), (MX + 360, FACE_Z - 140, 50),
                               (MX + 420, FACE_Z - 240, 0)], 42)):
        A.root(B, mb, rng, path, r0, r0 * 0.6, piece=pid, knots=3, wander=0.3, rootlets=3, rootlet_len=(80.0, 180.0), sides=9)


def ground_follow(sink):
    """Roots across the ground: half sunk, dipping in and out of the earth along their run (the walk stays flat: they are
    paint, not steps)."""
    def f(P, rad):
        P = np.array(P, float)
        arc = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(P[:, :2], axis=0), axis=1))])
        r = np.broadcast_to(np.asarray(rad, float), (len(P),))
        dip = sink + 0.28 * np.sin(arc / 260.0 + P[0, 0] / 97.0)
        inside = np.clip((P[:, 1] - FACE_Z + 40) / 200.0, 0, 1)            # in the throat they ride higher, coming out
        P[:, 2] = gh(P[:, 0], P[:, 1]) + r * (dip * (1 - inside) + 0.05 * inside)
        return P
    return f


def build_ground_roots():
    rng = np.random.default_rng(31674)
    for (pts, r0), path in zip(ROOTS, ROOT_PATHS):
        P = np.array([(x, n, 0.0) for x, n in pts])
        P = np.vstack([[(pts[0][0] + rng.normal(0, 30), pts[0][1] + 260, 0.0)], P])       # from deeper in the throat
        A.root(B, mb, rng, P, r0 * 0.85, r0 * 0.4, colours=["#4a3e36", "#443830", "#50443a", "#40362f"], knots=7, wander=0.25,
               rootlets=6, rootlet_len=(120.0, 320.0), follow=ground_follow(-0.16), sides=10, squash=0.85)
    # the dead grass along them: pale, short, broken
    k = 9000
    x, n = rng.uniform(-1700, 1500, k), rng.uniform(-1200, 900, k)
    rd = root_dist(x, n)
    ok = (rd < rng.uniform(40, 150, k)) & (n < base(x) - 120) & ~((np.abs(x - MX) < 320) & (n > 450))
    x, n = x[ok], n[ok]
    T = len(x)
    lean = np.stack([rng.normal(0, 0.6, T), rng.normal(0, 0.6, T), np.zeros(T)], -1)
    B.blades(mb("grass"), np.stack([x, n, gh(x, n) - 2], -1), lean, rng.uniform(16, 46, T), rng.uniform(6, 10, T),
             pick(rng, ["#6e6a52", "#66624c", "#767258", "#5e5a46"], T, 0.08), rng)


def build_arch_root():
    """The read at the west edge: a root as thick as a man's waist heaved up out of the earth in an arch, the grass round
    it dead. It is the end of the root that crawls out of the mouth along the clearing's west side."""
    rng = np.random.default_rng(31675)
    path = [(-1030, -150, -70), (-1110, -170, 60), (-1200, -205, 230), (-1310, -245, 300), (-1420, -280, 220),
            (-1500, -305, 60), (-1560, -320, -80)]
    p, rad = A.root(B, mb, rng, path, 78, 64, knots=5, wander=0.18, rootlets=0, sides=14)
    A.root(B, mb, rng, [(-1440, -290, 120), (-1520, -240, 40), (-1600, -200, -40)], 34, 10, knots=2, sides=8)
    A.root(B, mb, rng, [(-1150, -185, 120), (-1180, -120, 40), (-1230, -60, -30)], 30, 9, knots=2, sides=8)
    for k in range(len(p)):                                  # moss along its top, clods of earth it lifted at its feet
        if p[k, 2] > 150 and rng.uniform() < 0.35:
            B.blobs(mb("moss"), [p[k] + A.UP * rad[k] * 0.75], (rad[k] * 0.7, rad[k] * 0.55, 14), A.pick_one(B, rng, A.MOSS), rng, lump=0.3)
    for (x, n) in ((-1060, -150), (-1530, -315)):
        for _ in range(6):
            q = (x + rng.normal(0, 70), n + rng.normal(0, 50))
            r = rng.uniform(20, 46)
            B.blobs(mb("stone"), [(q[0], q[1], g1(*q) + r * 0.3)], (r, r * 0.8, r * 0.5), A.pick_one(B, rng, ["#4a4236", "#3e382e"]),
                    rng, lump=0.3)
    k = 1400                                                  # the dead grass round it
    a, rr = rng.uniform(0, 2 * math.pi, k), rng.uniform(0, 380, k)
    x, n = -1290 + np.cos(a) * rr * 1.25, -235 + np.sin(a) * rr * 0.7
    ok = dist_at(x, n) > 40
    x, n = x[ok], n[ok]
    T = len(x)
    B.blades(mb("grass"), np.stack([x, n, gh(x, n) - 2], -1), np.stack([rng.normal(0, 0.7, T), rng.normal(0, 0.7, T), np.zeros(T)], -1),
             rng.uniform(20, 70, T), rng.uniform(6, 11, T), pick(rng, ["#8a8466", "#7e7a5e", "#94906e", "#76725a", "#6a6650"], T, 0.08), rng)


# --------------------------------------------------------------------------- the boulder (front piece 11)
BOULDER_MOSS = ["#34422c", "#3a4830", "#303e2a", "#3e4c32"]   # moss in the wood's shade (the cliff's, lit by the whole sky, went mint)
def build_boulder():
    """A block fallen from the cliff long ago, its bedding showing, moss over its top; ferns at its foot."""
    pid = PIECE["boulder"]
    rng = np.random.default_rng(31676)
    bx, bn = BOULDER
    z = g1(bx, bn)
    dark = ["#403e3a", "#3c3a37", "#44413d", "#3a3836"]   # the cliff's rock, darker: its flat top, lit by the whole sky,
    # came out the brightest thing in the picture's corner (violet-grey went cyan)
    A.rock_block(B, mb, rng, (bx - 20, bn + 20, z + 150), (285, 225, 260), piece=pid, cuts=14, flat_top=0.8, colours=dark, moss=0.45,
                 moss_colours=BOULDER_MOSS)
    A.rock_block(B, mb, rng, (bx - 175, bn + 110, z + 70), (150, 130, 120), piece=pid, cuts=10, flat_top=0.85, colours=dark, moss=0.35,
                 moss_colours=BOULDER_MOSS)
    for (dx, dn, s) in ((-180, -120, 170), (90, -170, 140), (-260, 60, 190)):   # ferns at its foot (the plate)
        x, n = bx + dx, bn + dn
        if not HIDES(x, n, 120, top=s * 0.7):
            A.fern(B, mb, rng, (x, n, g1(x, n)), s, fronds=8)


# --------------------------------------------------------------------------- the camp
def mat_vc_emit(name, strength):
    m, nt, out = B._mat(name)
    col = B._n(nt, "ShaderNodeAttribute", attribute_name="Col")
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Strength"].default_value = strength
    nt.links.new(col.outputs["Color"], e.inputs["Color"])
    nt.links.new(e.outputs["Emission"], out.inputs["Surface"])
    return m


def build_fire():
    rng = np.random.default_rng(31677)
    fx, fn = FIRE
    g = g1(fx, fn)
    for k in range(12):                                          # the ring of sooty stones
        a = 2 * math.pi * k / 12 + rng.uniform(-0.08, 0.08)
        rr = FIRE_R - 30 + rng.uniform(-8, 8)
        s = rng.uniform(34, 50)
        A.rock_block(B, mb, rng, (fx + math.cos(a) * rr, fn + math.sin(a) * rr, g + s * 0.45), (s * 1.2, s, s * 0.8), cuts=7,
                     colours=["#4a4846", "#3e3c3c", "#545050", "#46423e"], flat_top=0.8)
    B.blobs(mb("stone"), [(fx, fn, g - 6)], (FIRE_R - 40, FIRE_R - 40, 12), hexc("#2e2c2a"), rng, lump=0.1)   # the ash bed
    k = 60
    a, rr = rng.uniform(0, 2 * math.pi, k), rng.uniform(0, FIRE_R - 50, k)
    B.blobs(mb("stone"), np.stack([fx + np.cos(a) * rr, fn + np.sin(a) * rr, np.full(k, g + 4)], -1), (9, 8, 5),
            pick(rng, ["#5a5654", "#6a6662", "#3a3634"], k, 0.08), rng, lump=0.3, rings=3, segs=5)
    for k in range(5):                                           # charred logs, ends together in the middle
        a = 2 * math.pi * k / 5 + 0.3
        d = np.array([math.cos(a), math.sin(a), 0.0])
        p0 = np.array([fx, fn, g]) + d * 95 + A.UP * 10
        p1 = np.array([fx, fn, g]) + d * 12 + A.UP * 34
        B.tube(mb("bark"), [p0, (p0 + p1) / 2 + A.UP * 4, p1], [17, 15, 12], hexc("#2a2420"), sides=7, rng=rng)
        B.blobs(mb("ember" if LAMPS else "stone"), [p1 + d * 4], (13, 13, 11), hexc("#ff6a1a") if LAMPS else hexc("#2a2220"), rng,
                lump=0.2, rings=4, segs=6)
    k = 40                                                        # embers in the ash
    a, rr = rng.uniform(0, 2 * math.pi, k), rng.uniform(0, 60, k)
    B.blobs(mb("ember" if LAMPS else "stone"), np.stack([fx + np.cos(a) * rr, fn + np.sin(a) * rr, np.full(k, g + 8)], -1), (7, 7, 5),
            pick(rng, ["#ff5a10", "#ff8a2a", "#e04a10"], k, 0.1) if LAMPS else pick(rng, ["#2a2220", "#34302c"], k, 0.1), rng,
            lump=0.3, rings=3, segs=5)
    # a blackened pot on the stones
    a = math.radians(-30)
    px, pn = fx + math.cos(a) * (FIRE_R - 34), fn + math.sin(a) * (FIRE_R - 34)
    B.lathe(mb("metal"), [(26, 0), (40, 14), (44, 40), (38, 64), (40, 70)], (px, pn, g + 46), hexc("#2c2a2c"), segs=12)
    B.tube(mb("metal"), [(px - 38, pn, g + 112), (px, pn, g + 136), (px + 38, pn, g + 112)], 2.5, hexc("#3a3a3e"), sides=4, cap=False,
           rng=rng)
    if LAMPS:                                                     # the flames: tongues leaning together, gold at the root
        for k in range(7):
            a = rng.uniform(0, 2 * math.pi)
            rr = rng.uniform(0, 34)
            h = rng.uniform(70, 125) * (1.0 if k else 1.2)
            c = np.array([fx + math.cos(a) * rr, fn + math.sin(a) * rr, g + 22])
            lean = np.array([-math.cos(a) * rr * 0.5 + rng.normal(0, 8), -math.sin(a) * rr * 0.5 + rng.normal(0, 8), 0.0])
            pts = [c, c + lean * 0.3 + A.UP * h * 0.35, c + lean * 0.8 + A.UP * h * 0.75 + rng.normal(0, 5, 3), c + lean + A.UP * h]
            rad = [rng.uniform(16, 24), rng.uniform(14, 20), 8, 1.0]
            cols = np.array([hexc("#ffd27a"), hexc("#ffb040"), hexc("#ff7a20"), hexc("#e0501a")])
            B.tube(mb("flame"), B.smooth_path(np.array(pts), 3), np.interp(np.linspace(0, 1, 10), [0, 0.33, 0.66, 1], rad),
                   np.array([cols[min(int(i / 3.3), 3)] for i in range(10)]), sides=7, rng=rng)
        S.point("Campfire", (fx, fn, g + 150), colour=(1.0, 0.52, 0.22), power=700.0, radius=0.5)
        S.point("CampfireLow", (fx, fn, g + 40), colour=(1.0, 0.42, 0.14), power=200.0, radius=0.4)


def build_tent():
    """An A-frame of weathered canvas against the cliff, its door open toward the fire; guy ropes, pegs, a bedroll."""
    rng = np.random.default_rng(31678)
    tx, tn = TENT
    g = g1(tx, tn)
    yaw = math.atan2(FIRE[1] - tn, FIRE[0] - tx)               # the door end looks at the fire
    fr = A.Xf(A.rot("Z", yaw), (tx, tn, g))                   # local +x = toward the fire
    L, Wd, Hr = 300.0, 290.0, 400.0                          # half length, half width at the foot, ridge height
    canvas = ["#5e5c52", "#57554c", "#646156", "#535148"]
    for sgn in (-1, 1):                                       # the two sides, sagging between the poles
        for j in range(8):
            u = -L + (j + 0.5) * 2 * L / 8
            top = fr.p((u, 0.0, Hr - 12 - 10 * math.sin(math.pi * (j + 0.5) / 8)))
            foot = fr.p((u, sgn * Wd, 6))
            d = foot - top
            ln = float(np.linalg.norm(d))
            B.planks(mb("cloth"), top, d / ln, fr.d((1, 0, 0)), ln + 30, 2 * L / 8 + 6, 5, A.pick_one(B, rng, canvas, 0.05),
                     bow=0.04, segs=4, rng=rng)
    for u in (-L, L):                                         # poles and the ridge
        B.tube(mb("wood"), [fr.p((u, 0, -20)), fr.p((u, 0, Hr + 40))], 12, hexc("#5e4a3c"), sides=6, rng=rng)
    B.tube(mb("wood"), [fr.p((-L - 40, 0, Hr + 8)), fr.p((L + 40, 0, Hr + 8))], 10, hexc("#5e4a3c"), sides=6, rng=rng)
    # the back end closed, the door end open: a dark inside, one flap tied back
    v = [fr.p((-L + 2, -Wd, 8)), fr.p((-L + 2, Wd, 8)), fr.p((-L + 2, 0, Hr - 10))]
    mb("cloth").add(np.array(v), hexc("#4c4a44"), tris=[(0, 1, 2)])
    v = [fr.p((L - 60, -Wd * 0.9, 4)), fr.p((L - 60, Wd * 0.9, 4)), fr.p((L - 60, 0, Hr - 30))]
    mb("stone").add(np.array(v), hexc("#141210"), tris=[(0, 1, 2)])
    B.planks(mb("cloth"), fr.p((L, 0, Hr - 20)), fr.d(A.unit_rows(np.array([0.25, -0.6, -0.75]))), fr.d((1, 0, 0)), 420, 150, 5,
             hexc("#62605a"), bow=0.06, segs=4, rng=rng)
    for (u, sgn) in ((-L, -1), (-L, 1), (L, -1), (L, 1)):     # guy ropes to pegs
        top = fr.p((u, 0, Hr + 30))
        peg = fr.p((u + np.sign(u) * 150, sgn * (Wd + 150), 0))
        peg[2] = g1(peg[0], peg[1])
        B.tube(mb("wood"), [top, (top + peg) / 2 - A.UP * 10, peg + A.UP * 30], 2.2, hexc(A.ROPE) * 0.8, sides=4, cap=False, rng=rng)
        B.tube(mb("wood"), [peg - A.UP * 10, peg + A.UP * 34], [7, 5], hexc("#6e5a44"), sides=5, rng=rng)
    # a rolled bedroll and the hunter's pack by the door
    bed = fr.p((L + 110, 130, 40))
    B.tube(mb("cloth"), [bed - fr.d((0, 110, 0)), bed + fr.d((0, 110, 0))], 40, hexc("#5a6070"), sides=12, rng=rng)
    for s_ in (-60, 60):
        B.tube(mb("wood"), [bed + fr.d((0, s_, 0)) + fr.d((-42, 0, 0)), bed + fr.d((0, s_, 0)) + A.UP * 42,
                            bed + fr.d((0, s_, 0)) + fr.d((42, 0, 0))], 4, hexc(A.ROPE) * 0.7, sides=4, cap=False, rng=rng)
    pk = fr.p((L + 60, 170, 0))
    B.blobs(mb("cloth"), [pk + A.UP * 70], (70, 55, 80), hexc("#5e5444"), rng, lump=0.12)
    B.blobs(mb("cloth"), [pk + A.UP * 150 + fr.d((0, -10, 0))], (50, 40, 24), hexc("#4a5060"), rng, lump=0.15)
    # his spear, leaning on the door pole; a bow and a quiver on the pack
    sp = fr.p((L + 8, -30, 0))
    B.tube(mb("wood"), [sp + fr.d((60, -40, -10)), sp + A.UP * 620 + fr.d((-20, 10, 0))], [8, 6], hexc("#6a5a48"), sides=5, rng=rng)
    tip = sp + A.UP * 620 + fr.d((-20, 10, 0))
    B.lathe(mb("metal"), [(10, 0), (13, 20), (0.5, 80)], tuple(tip), hexc("#7a7a80"), segs=6)
    bw = fr.p((L + 30, 230, 0))
    arc_pts = [bw + A.UP * (10 + 360 * f) + fr.d((50 * math.sin(math.pi * f), 0, 0)) for f in np.linspace(0, 1, 7)]
    B.tube(mb("wood"), arc_pts, 7, hexc("#5a4434"), sides=5, rng=rng)
    B.tube(mb("wood"), [arc_pts[0], arc_pts[-1]], 1.2, hexc("#c8c0a8"), sides=3, cap=False, rng=rng)


def build_log():
    """The fallen trunk along the floor's east edge: old grey bark, a little moss, its broken end weathered pale."""
    rng = np.random.default_rng(31679)
    path = np.array([(LOG_X - 10, -1330, 0.0), (LOG_X + 20, -800, 0.0), (LOG_X + 48, -400, 0.0)])
    path[:, 2] = gh(path[:, 0], path[:, 1]) + np.array([66, 72, 64])
    p = B.smooth_path(path, 8)
    B.tube(mb("bark"), p, np.linspace(78, 66, len(p)), A.pick_one(B, rng, A.BARK_OLD, 0.05), sides=14, rng=rng)
    end = p[-1]
    B.lathe(mb("wood"), [(64, 0), (40, 8), (30, 14), (0.5, 20)], (end[0], end[1], end[2]), hexc("#8a8270"), segs=12)
    B.blobs(mb("wood"), [end + np.array([10, 30, 20])], (40, 30, 50), hexc("#7a7262"), rng, lump=0.35)
    B.tube(mb("bark"), [p[len(p) // 3] + np.array([40, 0, 40]), p[len(p) // 3] + np.array([170, 50, 190])], [24, 10],
           A.pick_one(B, rng, A.BARK_OLD, 0.05), sides=7, rng=rng)
    for k in range(4, len(p) - 2, 3):
        if rng.uniform() < 0.7:
            B.blobs(mb("moss"), [p[k] + np.array([10, 0, 62])], (80, 55, 12), A.pick_one(B, rng, A.CLIFF_MOSS), rng, lump=0.35)


def build_lantern():
    """A crooked stick pushed into the earth by the save spot, a lit lantern hanging from its crook (lamps out: dark)."""
    rng = np.random.default_rng(31680)
    x, n = LANTERN_FOOT
    g = g1(x, n)
    stick = B.smooth_path(np.array([(x, n, g - 30), (x + 6, n + 10, g + 260), (x + 2, n + 30, g + 470), (x + 18, n + 70, g + 540),
                                    (x + 40, n + 100, g + 520)]), 4)
    B.tube(mb("wood"), stick, np.linspace(14, 8, len(stick)), hexc("#5a4838"), sides=6, rng=rng)
    hang = stick[-1] - A.UP * 6
    glass = A.dark_lantern(B, mb, rng, hang, chain=40.0, scale=0.9, glass="lamp_glass" if LAMPS else "glass",
                           glass_col="#ffc878" if LAMPS else "#3a2c22", flame="flame" if LAMPS else None)
    if LAMPS:
        S.point("Lantern", tuple(glass), colour=(1.0, 0.72, 0.42), power=170.0, radius=0.25)
    return glass


# --------------------------------------------------------------------------- the clearing's edges, the cliff's foot, the wood
def build_foot():
    """Blocks fallen from the cliff along its foot, moss and ferns between them; ledge plants up the face."""
    rng = np.random.default_rng(31681)
    for x in np.arange(-2600, 2600, 110.0):
        if abs(x - MX) < 640 or (1100 < x < 1800):              # the mouth, and behind the tent
            continue
        if abs(x - GIANT[0]) < 330 or abs(x - WAY_LANTERN[0]) < 150:   # the giant's foot, the way lantern
            continue
        n = float(base(x)) - rng.uniform(60, 230)
        if dist_at(x, n) < 130:
            continue
        s = rng.uniform(70, 260) * (1.0 if rng.uniform() < 0.7 else 0.5)
        z = g1(x, n)
        if HIDES(x, n, s, top=z + s * 1.6):
            continue
        A.rock_block(B, mb, rng, (x, n, z + s * 0.45), (s * rng.uniform(0.9, 1.3), s * rng.uniform(0.7, 1.0), s * rng.uniform(0.6, 0.9)),
                     cuts=int(rng.integers(9, 13)), flat_top=0.8, moss=rng.uniform(0.2, 0.7), colours=FALLEN)
    for (x, n) in S.scatter(70, (-2600, -1200, 2600, 900), min_dist=120, max_dist=900, spacing=150):
        if n > float(base(x)) - 60 or abs(x - MX) < 600 or math.hypot(x - TENT[0], n - TENT[1]) < 420:
            continue
        s = rng.uniform(130, 220)
        if HIDES(x, n, 120, top=s * 0.8):
            continue
        A.fern(B, mb, rng, (x, n, g1(x, n)), s, fronds=int(rng.integers(6, 10)))


def build_ledges(O):
    """Plants on the face's ledges: moss along them, small ferns and grass in the joints, ivy hanging from them."""
    rng = np.random.default_rng(31682)
    count = 0
    for _ in range(2600):
        x = rng.uniform(-2300, 2300)
        k = int(rng.integers(2, len(ST.beds) - 2))
        h = float(ST.floor_of(k, x))
        if not (150 < h < 2500) or hole_sd(np.array([x]), np.array([h]))[0] < 140:
            continue
        step = float(face_off(np.array([x]), np.array([h - 20]))[0] - face_off(np.array([x]), np.array([h + 40]))[0])
        if step < 30:
            continue
        p = np.array([x, float(face_n(np.array([x]), np.array([h - 20]))[0]) + 6, h - 8])
        roll = rng.uniform()
        if roll < 0.15:
            continue
        elif roll < 0.45:
            A.fern(B, mb, rng, p, rng.uniform(60, 110), fronds=int(rng.integers(5, 8)))
        elif roll < 0.8:
            m = int(rng.integers(8, 20))
            B.blades(mb("grass"), np.broadcast_to(p, (m, 3)) + rng.normal(0, 14, (m, 3)) * (1, 0.3, 0.2),
                     np.stack([rng.normal(0, 0.5, m), -np.abs(rng.normal(0.4, 0.3, m)), np.zeros(m)], -1), rng.uniform(40, 90, m),
                     rng.uniform(6, 10, m), pick(rng, A.GRASS, m, 0.1), rng)
        else:                                                  # ivy hanging down the face below the ledge
            ln = rng.uniform(150, 520)
            m = int(ln / 14)
            hz = h - rng.uniform(0, ln, m)
            xx = x + rng.normal(0, 26, m) + 30 * np.sin(hz / 90.0)
            nn = face_n(xx, hz) - 10
            B.leaves(mb("leaf"), np.stack([xx, nn, hz], -1), A.unit_rows(rng.normal(0, 1, (m, 3)) * (1, 0.3, 1) - A.UP * 0.6),
                     np.broadcast_to(np.array([0.0, -1.0, 0.2]), (m, 3)) + rng.normal(0, 0.3, (m, 3)), rng.uniform(26, 44, m) * 0.7,
                     rng.uniform(20, 34, m) * 0.7, pick(rng, A.LEAF_DARK + ["#3a5a34"], m, 0.1) * 0.6)
        count += 1
    print(f"ledges: {count} plants")
    # from the rim at the top of the frame: ivy curtains and the edge of the forest above, hanging over
    for x in np.arange(-2200, 2300, 140.0):
        if rng.uniform() < 0.35:
            continue
        top = float(top_h(np.array([x]))[0])
        ln = rng.uniform(300, 900)
        m = int(ln / 12)
        hz = top - rng.uniform(0, ln, m) ** 1.0
        xx = x + rng.normal(0, 40, m) + 40 * np.sin(hz / 120.0)
        nn = face_n(xx, hz) - 14
        B.leaves(mb("leaf_dark"), np.stack([xx, nn, hz], -1), A.unit_rows(rng.normal(0, 1, (m, 3)) * (1, 0.3, 1) - A.UP * 0.7),
                 np.broadcast_to(np.array([0.0, -1.0, 0.3]), (m, 3)) + rng.normal(0, 0.3, (m, 3)), rng.uniform(34, 56, m) * 0.75,
                 rng.uniform(26, 40, m) * 0.75, pick(rng, A.LEAF_DARK, m, 0.1) * 0.6)


def build_wood():
    """The Thornwood at the bottom of the picture (the trail's): ferns and brambles, mossy stones, leaf litter, roots
    across the trail. Nothing tall: the camera sits high, and anything near it comes out bigger than a character."""
    rng = np.random.default_rng(31683)
    for (x, n) in S.scatter(200, (-2400, -3400, 2400, 400), min_dist=110, max_dist=1400, spacing=150):
        if n > float(base(x)) - 220 or math.hypot(x - TENT[0], n - TENT[1]) < 420 or math.hypot(x - BOULDER[0], n - BOULDER[1]) < 330:
            continue
        if -400 < n and x < -1000 and math.hypot(x + 1290, n + 235) < 380:   # the arch root's patch stays open
            continue
        s = rng.uniform(140, 240) * float(np.clip((n + 3600) / 1700.0, 0.55, 1.0))   # small near the camera
        if HIDES(x, n, 140, top=s * 0.8):
            s = 110.0
            if HIDES(x, n, 120, top=90):
                continue
        A.fern(B, mb, rng, (x, n, g1(x, n)), s, fronds=int(rng.integers(6, 10)))
    for (x, n) in S.scatter(30, (-2400, -3400, 2400, -600), min_dist=220, max_dist=1500, spacing=320):
        sz = rng.uniform(150, 240)
        if HIDES(x, n, sz, top=sz * 1.1) or math.hypot(x - BOULDER[0], n - BOULDER[1]) < 380:
            continue
        A.bramble(B, mb, rng, (x, n, g1(x, n)), sz, canes=int(rng.integers(12, 18)))
    for _ in range(40):
        x, n = rng.uniform(-2400, 2400), rng.uniform(-3400, -400)
        if dist_at(x, n) < 200:
            continue
        sz = rng.uniform(120, 260)
        if HIDES(x, n, sz / 2, top=sz * 0.6):
            continue
        z = g1(x, n)
        B.blobs(mb("stone"), [(x, n, z + sz * 0.2)], (sz * 0.55, sz * 0.45, sz * 0.4), A.pick_one(B, rng, ["#5e5e52", "#56584a", "#6a685a"]),
                rng, lump=0.22)
        B.blobs(mb("moss"), [(x, n, z + sz * 0.5)], (sz * 0.42, sz * 0.36, sz * 0.12), A.pick_one(B, rng, A.MOSS), rng, lump=0.3)
    # grass tufts at the clearing's margins (not on its trodden floor, not in the wood)
    def keep(x, n):
        d = dist_at(x, n)
        return ((d > 30) & (d < 650) & (n < base(x) - 160) & (n > -1900) & (np.hypot(x - TENT[0], n - TENT[1]) > 380)
                & (np.hypot(x - FIRE[0], n - FIRE[1]) > FIRE_R + 60))
    A.grass(B, mb, rng, (-2400, -1900, 2400, 900), keep, gh, density=0.55, tall=0.75, weeds=0.0)

    def keep_floor(x, n):                                    # thin, short grass creeping onto the floor off the ways
        return ((dist_at(x, n) <= 30) & (off_way(x, n) > 0.75) & (root_dist(x, n) > 150) & (n < base(x) - 260)
                & (np.hypot(x - FIRE[0], n - FIRE[1]) > FIRE_R + 260))
    A.grass(B, mb, np.random.default_rng(31692), (-1300, -2100, 1100, 600), keep_floor, gh, density=0.16, tall=0.2, weeds=0.0)
    # leaf litter everywhere, thin on the walk
    k = 9000
    x, n = rng.uniform(-2600, 2600, k), rng.uniform(-3400, 900, k)
    on = dist_at(x, n) < 40
    ok = (n < base(x) - 60) & (~on | (rng.uniform(size=k) < 0.04)) & (np.hypot(x - FIRE[0], n - FIRE[1]) > FIRE_R + 30)
    x, n = x[ok], n[ok]
    yaw = rng.uniform(0, 2 * math.pi, len(x))
    B.leaves(mb("leaf"), np.stack([x, n, gh(x, n) + 5], -1), np.stack([np.cos(yaw), np.sin(yaw), np.zeros(len(x))], -1),
             np.broadcast_to(A.UP, (len(x), 3)) + rng.normal(0, 0.25, (len(x), 3)), rng.uniform(30, 56, len(x)),
             rng.uniform(18, 30, len(x)), np.where(on[ok][:, None], pick(rng, ["#4a4838", "#444234", "#4e4a3a", "#424032"], len(x), 0.1),
                                                     pick(rng, ["#5a5636", "#525030", "#625c3c", "#4a4a2c", "#4a4e2e", "#5e5838"], len(x), 0.12)),
             fold=0.1)
    # the clearing's floor: grit and pebbles, a few stones, moss creeping in from the edges
    k = 800
    x, n = rng.uniform(-1200, 1100, k), rng.uniform(-2700, 700, k)
    x, n = x[::2], n[::2]                                    # half as many (the follow-up: they read as confetti)
    d = dist_at(x, n)
    ok = (d < 30) & (np.hypot(x - FIRE[0], n - FIRE[1]) > FIRE_R + 20) & (n < FACE_Z - 120)
    x, n = x[ok], n[ok]
    kk = len(x)
    r = np.stack([rng.uniform(5, 15, kk), rng.uniform(4, 12, kk), rng.uniform(3, 7, kk)], -1)
    big = rng.uniform(0, 1, kk) < 0.04
    r[big] *= 2.4
    B.blobs(mb("stone"), np.stack([x, n, gh(x, n) + 2], -1), r * 0.8, pick(rng, ["#4e4a42", "#54504a", "#48443e", "#504c44"], kk, 0.1),
            rng, lump=0.25, rings=4, segs=6)


GIANT = (-1530.0, 250.0, 150.0)                              # (x, n, radius): at the cliff's foot, west of every walk


def build_edge():
    """The Thornwood comes up to the cliff: one of the trail's giants at the hollow's west side, its trunk leaving the
    frame (the trail's last screen shows this cliff behind such trunks), and the last of the villagers' way lanterns
    beside the mouth, as dark as the two on the trail."""
    rng = np.random.default_rng(31691)
    x, n, r = GIANT
    print("giant: canvas", [round(float(v), 1) for v in PROJECT(x, n, 0.0)], "hides a walker:", HIDES(x, n, r * 1.6))
    A.giant_trunk(B, mb, rng, (x, n, g1(x, n)), r, 3400.0, roots=4, root_arc=(math.radians(200), math.radians(340)), lichen=50,
                  ivy=True, flare=0.8)
    for (dx, dn, s) in ((230, -150, 190), (-60, -260, 210), (300, 40, 150)):
        if not HIDES(x + dx, n + dn, 120, top=s * 0.7):
            A.fern(B, mb, rng, (x + dx, n + dn, g1(x + dx, n + dn)), s, fronds=8)
    (x, n), arm = WAY_LANTERN, (-1.0, -0.35)
    print("way lantern: canvas", [round(float(v), 1) for v in PROJECT(x, n, 0.0)], "hides a walker:", HIDES(x, n, 60, top=860),
          HIDES(x + arm[0] * 190, n + arm[1] * 190, 90, top=860))
    g = g1(x, n)
    d = B.unit(np.array([arm[0], arm[1], 0.0]))
    offs, ups = np.array([0.0, -8, -26, 70, 190]), np.array([-20.0, 420, 700, 830, 815])      # the trail's post
    post = B.smooth_path(np.stack([x + offs * d[0], n + offs * d[1], g + ups], -1), 4)
    B.tube(mb("wood"), post, np.linspace(34, 17, len(post)), hexc("#5c5446"), sides=7, rng=rng)
    A.dark_lantern(B, mb, rng, post[-1] - A.UP * 4, chain=60.0, scale=1.2)
    B.blobs(mb("moss"), [(x, n, g + 10)], (70, 60, 30), pick(rng, A.MOSS, 1)[0], rng, lump=0.3)


# --------------------------------------------------------------------------- the canopy, the haze
def build_canopy():
    """Leaves high overhead that the camera never sees: the clearing lies in their shade, and the sun comes through a few
    gap, onto the arch root. None on the clearing's floor: a pool of sun there is the largest, smoothest bright thing in
    the picture, and after the grade it read as a puddle; none on the face (wide, pale blots like paint; small, on the
    roots above the mouth, a pale pink stub like a broken stick); none near the camera (a fern lit neon)."""
    rng = np.random.default_rng(31684)
    targets = [((-1300, -260, 0), 150)]
    gaps = []
    for (x, n, z), r in targets:
        f = (CANOPY_UP - z) / -SUN[2]
        gaps.append((np.array([x - SUN[0] * f, n - SUN[1] * f]), r))
    step = 150.0
    gx = np.arange(-16000, 16000, step)
    gn = np.arange(-12000, 16000, step)
    X, N = np.meshgrid(gx, gn)
    keep = np.ones_like(X, bool)
    for (c, r) in gaps:
        keep &= np.hypot(X + step / 2 - c[0], N + step / 2 - c[1]) > r
    ii, jj = np.nonzero(keep)
    x0, n0 = gx[jj], gn[ii]
    v = np.stack([np.stack([x0, n0], -1), np.stack([x0 + step, n0], -1), np.stack([x0 + step, n0 + step], -1),
                  np.stack([x0, n0 + step], -1)], 1).reshape(-1, 2)
    v = np.hstack([v, np.full((len(v), 1), CANOPY_UP)])
    sheet = B.MB()
    sheet.add(v, hexc("#203020"), quads=np.arange(len(v)).reshape(-1, 4))
    sheet.build("canopy_sheet", MATS["gobo"], camera=False)
    spray = B.MB()
    for (c, r) in gaps:
        for _ in range(int(r / 16)):
            a, rr = rng.uniform(0, 2 * math.pi), r * rng.uniform(0.5, 1.15)
            p = np.array([c[0] + math.cos(a) * rr, c[1] + math.sin(a) * rr, CANOPY_UP - rng.uniform(20, 200)])
            s = rng.uniform(60, 150)
            B.leaf_cloud(spray, rng, p, (s, s, s * 0.4), int(rng.integers(5, 12)), rng.uniform(90, 160), A.LEAF, droop=0.1)
    spray.build("canopy_spray", MATS["gobo"], camera=False)
    if ARGS["haze"] > 0:      # forest air, for the shafts: only in the hollow's west corner, so no shaft crosses the mouth
        air = B.MB()
        x0_, x1_, n0_, n1_, z0_, z1_ = -3600.0, -560.0, -1700.0, 640.0, -200.0, CANOPY_UP - 250
        cv = [(x0_, n0_, z0_), (x1_, n0_, z0_), (x1_, n1_, z0_), (x0_, n1_, z0_), (x0_, n0_, z1_), (x1_, n0_, z1_), (x1_, n1_, z1_),
              (x0_, n1_, z1_)]
        air.add(cv, (1, 1, 1), quads=[(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
        air.build("haze", A.mat_haze(B, density=0.014 * ARGS["haze"], colour=(0.78, 0.9, 0.95), anisotropy=0.0), shadow=False)


# --------------------------------------------------------------------------- materials, light, render
MATS = {
    "soil": A.mat_soil(B), "cliff": A.mat_cave(B, "cliff", floor_mask=False), "bark": B.mat_bark(), "wood": B.mat_wood(),
    "stone": B.mat_rough("stone", 2.4, 0.3), "moss": B.mat_rough("moss", 9.0, 0.35, rough=0.95, bump=0.8, bump_dist=0.02),
    "leaf": B.mat_leaf("leaf", 0.3), "leaf_dark": B.mat_leaf("leaf_dark", 0.2), "grass": B.mat_leaf("grass", 0.14),
    "gobo": B.mat_leaf("gobo", 0.0), "cloth": A.mat_cloth(B), "metal": B.mat_rough("metal", 6.0, 0.2, rough=0.55, bump=0.3),
    "cap": B.mat_rough("cap", 9.0, 0.16, rough=0.5, bump=0.2), "glass": A.mat_glass(B), "black": B.mat_emit("black", "#000000", 0.0),
    "silk": B.mat_rough("silk", 4.0, 0.1), "glowworm": B.mat_emit("glowworm", "#9af6de", 3.5),
    "glowdim": B.mat_emit("glowdim", "#6ee0c4", 1.8), "crystal": A.mat_crystal(B, glow=0.2),
    "flame": mat_vc_emit("flame", 7.0), "ember": mat_vc_emit("ember", 3.0), "lamp_glass": mat_vc_emit("lamp_glass", 3.5),
}


def main():
    import bpy
    build_ground()
    O = build_cliff()
    build_throat()
    build_throat_glow()
    build_mouth()
    build_cliff_roots()
    build_ground_roots()
    build_arch_root()
    build_boulder()
    build_fire()
    build_tent()
    build_log()
    glass = build_lantern()
    build_foot()
    build_ledges(O)
    build_wood()
    build_edge()
    for (mat, piece), m in MBS.items():
        m.build(f"{mat}_{piece}", MATS[mat], pass_index=piece)
    build_canopy()
    # a pale sun through the canopy's gaps, a teal shade under it (the trail's light), and a cool light from the open sky
    # behind the camera for the cliff's face, which the overhead fill only grazes
    S.sun(direction=tuple(SUN), energy=10.0, colour=(0.92, 0.95, 0.88), sky="#56767a", sky_strength=0.5)
    S.area("CanopyFill", (0, 0, CANOPY_UP - 300), 16000, colour=(0.55, 0.78, 0.86), power=60000.0)
    # (far off: near, it lit the boulder and the ferns by the camera twice as bright as the cliff)
    S.area("FaceFill", (0, -19000, 7500), 12000, colour=(0.74, 0.78, 0.8), power=234000.0, aim=(0.0, 0.95, -0.31))
    out = S.room.out
    lights = {"fire": {"at": [FIRE[0], FIRE[1], 120.0], "reach": [260.0, 700.0], "foot": [FIRE[0], FIRE[1]]},
              "lantern": {"at": [float(glass[0]), float(glass[1]), float(glass[2])], "reach": [160.0, 450.0],
                          "foot": [LANTERN_FOOT[0], LANTERN_FOOT[1] - 120.0]}}
    (out / "lights.json").write_text(json.dumps(lights, indent=1), encoding="utf-8")
    sc = bpy.context.scene
    haze = bpy.data.objects.get("haze")
    if haze is not None:                                     # only the sun lights the air: the fills and the lamps do not
        keep = bpy.data.collections.new("haze_unlit")
        keep.objects.link(haze)
        for nm in ("CanopyFill", "FaceFill", "Campfire", "CampfireLow", "Lantern", "ThroatGlow", "ThroatGlowDeep"):
            ob = bpy.data.objects.get(nm)
            if ob is not None:
                ob.light_linking.receiver_collection = keep
        keep.collection_objects[0].light_linking.link_state = "EXCLUDE"
        sc.world.cycles_visibility.scatter = False
    sc.cycles.volume_step_rate = 4.0
    sc.cycles.volume_max_steps = 256
    S.render()


main()

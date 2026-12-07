"""HM_MOUTH (31607) -- Thornwood, Cliff Hollow, blocked out in Blender on the field's exact camera.

    blender -b -P studies/village-cave-campaign/blockout/scenes/mouth.py -- [--spp 32] [--res 100]

(run.py does this with the right steps around it). Reads out/mouth/cam.json and out/mouth/plan.npz.

What is here, south (bottom of the picture) to north (back):
  - the trail coming up out of the dark Thornwood between big trees, front left a mossy boulder biting into
    the clearing's west edge (front piece 11)
  - the clearing: pink-tan trodden earth, roots snaking out of the cave across it with dead grass where they
    passed, a thick root arching out of the ground on the left
  - the camp on the right: a ring of stones round a lit campfire, a fallen log, a little tent and a lantern
    on a post by the save moogle's spot
  - the CLIFF: a tall grey wall of stacked strata curving round the clearing (the hollow), pines along its top
  - in it, a little left of centre, the cave mouth: a round-topped dark arch, its rock lip and the curtain of
    roots hanging over it are front piece 10 (a character walking in passes behind them)
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bl_block as B  # noqa: E402
from bl_block import PAL, hexc, pick  # noqa: E402

S = B.Stage("mouth")
R = S.rng
plan = S.plan

MX, FACE_Z = -220.0, 860.0          # plans/mouth.py: the mouth's centre line and the cliff face there
FIRE, FIRE_R = (560.0, -820.0), 150.0
LOG_X = 1090.0
SAVE = (720.0, -330.0)
BOULDER = (-1120.0, -1450.0)
ARCH_HALF, ARCH_SPRING, ARCH_TOP = 300.0, 600.0, 900.0   # the opening: half-width, where the round top starts, its crown


# ---- the cliff line: the face curves forward on both sides, so the clearing sits in a hollow
def base(x):
    x = np.asarray(x, float)
    return FACE_Z - 0.00024 * (x - MX) ** 2 + 35 * np.sin(x / 170.0) * np.clip(np.abs(x - MX) / 400 - 0.4, 0, 1)


def cliff_h(x):
    x = np.asarray(x, float)
    return 2050 + 260 * np.sin(x / 610.0 + 0.7) + 140 * np.cos(x / 233.0)


def arch_half(h):
    """Half-width of the cave opening at height h (0 above the crown)."""
    h = np.asarray(h, float)
    t = np.clip((h - ARCH_SPRING) / (ARCH_TOP - ARCH_SPRING), 0, 1)
    return np.where(h >= ARCH_TOP, 0.0, ARCH_HALF * np.sqrt(np.clip(1 - t ** 2, 0, 1)))


# ---- the roots snaking out of the mouth across the ground (x, n) and their radius at the mouth
ROOTS = [
    ([(MX - 90, 1000), (MX - 140, 640), (-560, 330), (-860, 20), (-1000, -200)], 68),
    ([(MX + 40, 1000), (MX + 70, 560), (40, 160), (230, -260), (180, -640), (-20, -980)], 62),
    ([(MX + 150, 980), (60, 640), (420, 420), (820, 330), (1250, 380)], 55),
    ([(MX - 200, 940), (-700, 760), (-1200, 640), (-1700, 420)], 60),
    ([(MX - 40, 1000), (MX - 20, 700), (-380, 120), (-560, -420), (-800, -820)], 42),
]
ROOT_PATHS = [B.PL.smooth_path(p, 10) for p, _r in ROOTS]


def root_dist(x, n):
    dd = np.full(np.shape(x), 1e9)
    for path in ROOT_PATHS:
        for i in range(len(path) - 1):
            dd = np.minimum(dd, B.PL._point_seg_dist(x, n, path[i], path[i + 1]))
    return dd


# ---- the land: flat on the walk, grassy banks rising off it, the cliff plateau behind the face
def height(d, x, n):
    bank = np.clip((d - 60) / 800.0, 0, 1) ** 1.4 * 240
    noise = 30 * np.sin(x / 310.0) * np.cos(n / 270.0) * np.clip((d - 100) / 300, 0, 1)
    t = np.clip((n - base(x)) / 60.0, 0, 1)                       # the heightfield's own face sits behind the wall
    carve = np.clip((d - 50) / 90.0, 0, 1)                         # the slot through the cliff to the cave
    top = cliff_h(x) + 40 * np.sin(x / 140.0) * np.cos(n / 190.0)
    return np.maximum(bank + noise, top * t * carve)


def colour(d, x, n):
    dirt, dirt2 = hexc(PAL["dirt"][0]), hexc(PAL["dirt"][2])
    grass, grass2 = hexc("#3e4e30"), hexc("#4a5634")              # the Thornwood's grass: darker, quieter
    dead, dead2 = hexc("#8c7a4e"), hexc("#7a6644")                 # grass the roots have passed over
    moss, rockc = hexc("#3c4a32"), hexc("#626266")
    t = np.clip((d - 20) / 110.0, 0, 1)
    mott = 0.5 + 0.5 * np.sin(x / 97.0 + np.cos(n / 131.0) * 2.0)
    g = grass * (1 - mott[..., None]) + grass2 * mott[..., None]
    rd = root_dist(x, n)
    dz = np.clip(1 - (rd - 60) / 110, 0, 1)[..., None]             # a band of dead grass along each root
    g = g * (1 - dz) + (dead * (1 - mott[..., None]) + dead2 * mott[..., None]) * dz
    dr = dirt * (1 - mott[..., None] * 0.5) + dirt2 * (mott[..., None] * 0.5)
    dr = dr * (1 - 0.35 * dz) + dead * 0.35 * dz
    c = dr * (1 - t[..., None]) + g * t[..., None]
    # rubble at the cliff foot and the cliff top's rim are rock; the plateau beyond is mossy
    b = base(x)
    rim = ((n > b - 90) & (n < b + 220))[..., None]
    c = np.where(rim, rockc * (0.9 + 0.2 * mott[..., None]), c)
    c = np.where((n >= b + 220)[..., None], moss * (0.85 + 0.3 * mott[..., None]), c)
    # inside the mouth: the trodden floor and the slot walls fall away to black
    inside = np.clip((n - (FACE_Z - 60)) / 330.0, 0, 1) * (np.abs(x - MX) < 520) * (height(d, x, n) < 400)
    c = c * (1 - 0.93 * inside[..., None])
    return c


S.ground(height, colour, step=40.0, extent=(-4200, -3600, 4200, 6000))


# ---- the cliff face: a wall of strata along the cliff line, with the round-topped cave opening in it
def cliff_wall(mb, x0=-4200.0, x1=4200.0, dx=45.0, dh=55.0):
    xs = np.arange(x0, x1 + dx, dx)
    keep = base(xs) > -2700
    xs = xs[keep]
    tops = cliff_h(xs)
    hmax = float(tops.max())
    hs = np.arange(0.0, hmax + dh, dh)
    nx, nh = len(xs), len(hs)
    X, Hh = np.meshgrid(xs, hs)                                    # [h, x]
    Hc = np.minimum(Hh, tops[None, :])                             # every column stops at its own top
    band = np.floor(Hc / 260.0 + 0.25 * np.sin(X / 520.0))
    ph = np.mod(Hc / 260.0 + 0.25 * np.sin(X / 520.0), 1.0)
    ledge = ph < 0.18
    shelf = np.clip(1 - np.abs(ph - 0.09) / 0.12, 0, 1)            # a soft ledge at the top of each stratum
    bulge = (60 + 40 * np.sin(X / 260.0 + band * 1.7) + 18 * np.sin(Hc / 97.0 + X / 300.0)
             + 35 * shelf + 15 * np.cos(band * 2.3 + X / 190.0))
    # near the mouth the face stands upright and smooth-ish, so the arch (and its lip, in front) reads
    bulge = bulge * np.clip(np.abs(X - MX) / 700.0, 0.25, 1.0)
    N = base(X) - 10 - np.maximum(bulge, 0)
    greys = np.array([hexc(c) for c in ("#6a6a6c", "#5e5e62", "#737274", "#56565a", "#666468")])
    col = greys[(band.astype(int) % len(greys))]
    col = col * (1 + 0.10 * np.sin(X / 61.0 + Hc / 41.0))[..., None]
    col = np.where(ledge[..., None], col * 1.10, col)
    crev = np.clip((80 - bulge) / 80.0, 0, 1)[..., None]           # recesses darker
    col = col * (1 - 0.35 * crev)
    V = np.stack([X, N, Hc], -1).reshape(-1, 3)
    C = col.reshape(-1, 3)
    i, j = np.meshgrid(np.arange(nh - 1), np.arange(nx - 1), indexing="ij")
    a = (i * nx + j).ravel()
    quads = np.stack([a, a + 1, a + nx + 1, a + nx], -1)
    # drop the quads inside the opening, and the flat ones above a column's own top
    qc_x = (X[:-1, :-1] + X[1:, 1:]).ravel() / 2
    qc_h = (Hh[:-1, :-1] + Hh[1:, 1:]).ravel() / 2
    top_q = np.minimum(tops[:-1], tops[1:])[None, :].repeat(nh - 1, 0).ravel()
    hole = np.abs(qc_x - MX) < arch_half(qc_h)
    over = qc_h - dh / 2 > top_q
    quads = quads[~(hole | over)]
    mb.add(V, C, quads=quads)
    # the cap: from each column's top back onto the plateau
    v2 = np.stack([xs, base(xs) - 10 - 40, tops], -1)
    v3 = np.stack([xs, base(xs) + 240, tops + 20], -1)
    capc = np.array([hexc("#4a5238")] * nx)
    mb.add(np.vstack([v2, v3]), np.vstack([capc, capc * 0.85]),
           quads=[(k, k + 1, nx + k + 1, nx + k) for k in range(nx - 1)])


cliff_wall(S.mb())

# the cave throat: a roof over the slot (it shades the inside) and a black back wall
B.box(S.mb(), (MX, 1300, ARCH_TOP - 20), (900, 900, 1250), hexc("#3a3640"))
B.box(S.mb(), (MX, 1330, -20), (700, 60, 1000), hexc("#08070a"))
for sx in (-1, 1):                                                 # dark slot walls just inside the opening
    B.box(S.mb(), (MX + sx * 330, 1080, -20), (90, 460, 1000), hexc("#1a1720"))

# ---- the arch: its rock lip, jamb stones and the curtain of hanging roots (front piece 10)
lip = S.mb("vc", 10)
ang = np.linspace(0, math.pi, 15)
rim = []
for a in ang:                                                      # round top on two upright jambs
    rim.append((MX - math.cos(a) * (ARCH_HALF + 20), FACE_Z - 70, ARCH_SPRING + math.sin(a) * (ARCH_TOP - ARCH_SPRING + 30)))
rim = [(MX - ARCH_HALF - 30, FACE_Z - 60, -20)] + rim + [(MX + ARCH_HALF + 30, FACE_Z - 60, -20)]
B.tube(lip, rim, 85, pick(R, ["#74737a", "#7c7a80"]), sides=8)
for (dx, h, s) in ((-420, 0, 330), (-400, 420, 260), (410, 0, 360), (420, 380, 240), (-260, 980, 280),
                   (0, 1060, 330), (250, 990, 290)):
    B.rock(lip, (MX + dx, FACE_Z - 80, h), (s * 1.3, s, s * 1.4), pick(R, ["#5e5c60", "#68666a", "#545256"]), R, flat=0.85)
# hanging roots: long ones at the sides, short ones over the middle (above head height: 560)
for (dx, top, bot) in ((-250, 940, 160), (-200, 960, 340), (-130, 990, 600), (-60, 1000, 700), (20, 1000, 640),
                       (90, 990, 720), (150, 970, 470), (220, 950, 240), (270, 930, 120)):
    pts = []
    for k in range(7):
        f = k / 6
        pts.append((MX + dx + 25 * math.sin(f * 5 + dx), FACE_Z - 95 - 18 * math.sin(f * 3), top + (bot - top) * f))
    B.root(lip, pts, R, r0=26, r1=9)
# thick roots coming over the lip and down the face beside the opening
B.root(lip, [(MX - 120, FACE_Z + 60, 1500), (MX - 200, FACE_Z - 70, 1100), (MX - 360, FACE_Z - 120, 760),
             (MX - 430, FACE_Z - 140, 300), (MX - 470, FACE_Z - 160, 10)], R, r0=70, r1=40)
B.root(lip, [(MX + 160, FACE_Z + 60, 1450), (MX + 250, FACE_Z - 70, 1050), (MX + 380, FACE_Z - 130, 640),
             (MX + 460, FACE_Z - 150, 200), (MX + 520, FACE_Z - 120, 10)], R, r0=60, r1=35)

# ---- the roots across the ground (half sunk; the player walks over them)
groots = S.mb()
for (pts, r0), path in zip(ROOTS, ROOT_PATHS):
    sub = path[::2]
    rr = np.linspace(r0, 16, len(sub))
    p3 = [(p[0], p[1], S.ground_at(p[0], p[1]) + r * 0.35) for p, r in zip(sub, rr)]
    B.tube(groots, p3, rr, pick(R, PAL["root"]), sides=7)
# the thick root arching out of the ground on the left (the "roots" examine spot is beside it)
B.root(S.mb(), [(-1120, 120, -40), (-1170, -40, 190), (-1190, -200, 230), (-1160, -360, 120), (-1120, -470, -40)], R,
       r0=95, r1=60)
B.root(S.mb(), [(-1300, 300, -30), (-1220, 120, 60), (-1180, -120, 30)], R, r0=50, r1=25)

# ---- the camp on the right: stone ring and fire, the fallen log, a tent, the save lantern
camp = S.mb()
for k in range(11):
    a = 2 * math.pi * k / 11 + 0.2
    B.rock(camp, (FIRE[0] + math.cos(a) * (FIRE_R - 25), FIRE[1] + math.sin(a) * (FIRE_R - 25), 0), (70, 60, 60),
           pick(R, PAL["stone"]), R)
for k in range(3):
    a = math.pi * k / 3 + 0.3
    B.tube(camp, [(FIRE[0] - math.cos(a) * 90, FIRE[1] - math.sin(a) * 90, 12), (FIRE[0] + math.cos(a) * 90, FIRE[1] + math.sin(a) * 90, 40)],
           18, hexc("#2c221e"), sides=6)
B.blob(S.mb("glow_soft"), (FIRE[0], FIRE[1], 30), (70, 70, 30), hexc("#ff7a28"), R)
for k in range(4):                                                 # the flames: small leaning cones
    a = 2 * math.pi * k / 4
    B.cone(S.mb("glow"), (FIRE[0] + math.cos(a) * 30, FIRE[1] + math.sin(a) * 30, 30), 34, 130 + 40 * (k % 2),
           hexc("#ffb040"), segs=6, tip_offset=(math.cos(a) * 10, math.sin(a) * 10))
S.point("Campfire", (FIRE[0], FIRE[1], 170), colour=(1.0, 0.55, 0.22), power=520.0, radius=0.6)
B.tube(camp, [(LOG_X, -1260, 75), (LOG_X + 20, -800, 80), (LOG_X + 45, -380, 72)], [85, 80, 72], pick(R, PAL["bark"]), sides=10)
B.tube(camp, [(LOG_X + 30, -620, 120), (LOG_X + 150, -560, 260)], [26, 14], pick(R, PAL["bark"]), sides=6)
B.cylinder(camp, (LOG_X + 45, -380, -10), 72, 155, hexc("#c49a74"), segs=10)          # the broken end, pale wood
B.cone(camp, (1420, -60, -10), 360, 480, pick(R, ["#8a6e52", "#7e6448"]), segs=4, tip_offset=(0, 0))  # the tent
B.box(camp, (1420, -60 - 250, -10), (180, 20, 300), hexc("#3a2c22"), yaw_deg=0)        # its open flap, dark
B.box(camp, (1200, -1000, 0), (120, 90, 110), pick(R, PAL["wood_pale"]), yaw_deg=20)    # the hunter's pack
B.tube(camp, [(1180, -1150, 0), (1260, -880, 820)], 12, pick(R, PAL["wood_dark"]), sides=5)  # his spear, leaning
B.lantern((S.mb(), S.mb("glow")), (1070, -260, 0), R, post_h=560)                     # the camp lantern by the save spot
S.point("SaveLantern", (1140, -260, 480), colour=(1.0, 0.78, 0.45), power=160.0)

# ---- the boulder biting into the west edge (front piece 11)
bould = S.mb("vc", 11)
B.rock(bould, (BOULDER[0], BOULDER[1], -30), (560, 470, 620), pick(R, PAL["rock"]), R, flat=0.9)
B.blob(bould, (BOULDER[0] + 40, BOULDER[1] + 30, 420), (200, 170, 70), hexc("#4a5a34"), R)          # moss on top
B.rock(S.mb(), (BOULDER[0] - 330, BOULDER[1] + 120, 0), (260, 220, 220), pick(R, PAL["rock"]), R)

# ---- the Thornwood: trees on the banks either side and in front, pines along the cliff top
trunk, leaf = S.mb(), S.mb()


def in_front_of_cliff(x, n, gap):
    return n < float(base(x)) - gap


def clear_of_floor(x, n, crown):
    """A tree beside or in front of the clearing must not hang its crown over the floor in the picture:
    keep it out past the floor's sides (x -1150..1000; the trail x -200..440)."""
    if math.hypot(x - 1420, n + 60) < 600 or math.hypot(x - BOULDER[0], n - BOULDER[1]) < 450:
        return False
    return x < -1170 - crown or x > 1020 + crown


for (x, n) in S.scatter(40, (-4200, -3400, 4200, 900), min_dist=300, spacing=380):
    cr = R.uniform(300, 430)
    if not in_front_of_cliff(x, n, 260) or not clear_of_floor(x, n, cr * 0.8):
        continue
    B.tree((trunk, leaf), S.on_ground(x, n), R.uniform(1100, 1700), cr, R, pal_leaf="leaf_dark")
for (x, n) in S.scatter(40, (-4200, -3600, 4200, 400), min_dist=520, spacing=300):
    pr = R.uniform(240, 330)
    if not in_front_of_cliff(x, n, 300) or not clear_of_floor(x, n, pr * 0.6):
        continue
    B.pine((trunk, S.mb()), S.on_ground(x, n), R.uniform(1400, 2200), pr, R)
# two big framing trees, front left and front right of the trail
# the left one casts no shadow: the late sun would lay its crown across the clearing and bury the boulder
B.tree((S.mb(shadow=False), S.mb(shadow=False)), S.on_ground(-1550, -2800), 1800, 470, R, trunk_r=95, pal_leaf="leaf_dark")
B.tree((trunk, leaf), S.on_ground(1550, -2700), 1700, 440, R, trunk_r=90, pal_leaf="leaf_dark")
xs_top = np.arange(-4200, 4200, 230.0)
for x in xs_top:
    for k in range(3):
        n = float(base(x)) + 400 + k * 420 + R.uniform(-120, 120)
        xx = x + R.uniform(-90, 90)
        if R.uniform() < 0.25:
            continue
        B.pine((trunk, S.mb()), S.on_ground(xx, n), R.uniform(1300, 2000), R.uniform(230, 320), R)
# bushes and ferns at the clearing's edge and the cliff foot
for (x, n) in S.scatter(40, (-2600, -2400, 2600, 800), min_dist=170, max_dist=700, spacing=200):
    if math.hypot(x - MX, n - FACE_Z) < 650 or (900 < x < 1600 and -1300 < n < 200):
        continue
    B.blob(S.mb(), S.on_ground(x, n, 40), (R.uniform(100, 170),) * 2 + (R.uniform(60, 110),), pick(R, PAL["leaf_dark"] + PAL["leaf"][:2]), R)
# fallen rocks at the cliff foot
for x in np.arange(-2600, 2600, 260.0):
    if abs(x - MX) < 650:
        continue
    n = float(base(x)) - 70 + R.uniform(-40, 30)
    if S.dist_at(x, n) < 160:
        continue
    B.rock(S.mb(), S.on_ground(x, n), (R.uniform(180, 380), R.uniform(150, 300), R.uniform(150, 360)), pick(R, PAL["rock"]), R)

S.sun()
S.render()

"""HM_HALL (31608) -- Bellroot Cave, Glowworm Hall, blocked out in Blender on the field's exact camera.

    blender -b -P studies/village-cave-campaign/blockout/scenes/hall.py -- [--spp 32] [--res 100]

(run.py does this with the right steps around it). Reads out/hall/cam.json and out/hall/plan.npz, and the
shapes in plans/hall.py.

What is here, south (bottom of the picture) to north (back):
  - the passage in from Cliff Hollow, low rock lips either side, daylight spilling in from behind the camera
  - a stalagmite column on the left (front piece 10) and a crystal cluster on the right (front piece 11)
  - the chamber: a violet-grey rock floor with a worn trail across it, walls rising on the left, right and
    back (the walls in FRONT of the floor are kept low, the cut-away, so they never hide it), a stalagmite
    in the middle (front piece 12), pale-blue crystal clusters glowing at the wall feet, roots threading
    out of the walls along the floor's edges, glowworms speckling the back wall high up
  - a still pool in a bay on the left (west), off the walk
  - at the back-right, the tunnel under a rock arch (front piece 13), running on into the dark
  - a ceiling the camera never sees (it keeps the light in)
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bl_block as B  # noqa: E402
from bl_block import PAL, hexc, pick  # noqa: E402

S = B.Stage("hall")
R = S.rng
PM = S.room.plan()                       # plans/hall.py: the shared shapes (TUNNEL_VIS, POOL, ...)
CAM = np.asarray(S.cam["ff9"]["pos"], float)    # FF9 (x, up, z): the camera, for the cut-away below
CX, CH, CZ = CAM[0], CAM[1], CAM[2]
mask = S.npz["mask"]
MX0, MZ0, CELL = float(S.npz["x0"]), float(S.npz["z0"]), float(S.npz["cell"])
MH, MW = mask.shape

(PCX, PCZ), (PRX, PRZ) = PM.POOL
TUN = B.PL.smooth_path(PM.TUNNEL_VIS, 10)
THW = float(PM.TUNNEL_HW)                # the walkable tunnel's half-width; the picture's tunnel runs on at it
EXTENT = (-3400, -3300, 3600, 4400)
WALL_H = 3000.0


def tunnel_dist(x, n):
    dd = np.full(np.shape(x), 1e9)
    for i in range(len(TUN) - 1):
        dd = np.minimum(dd, B.PL._point_seg_dist(x, n, TUN[i], TUN[i + 1]))
    return dd


def pool_e(x, n):
    return ((x - PCX) / PRX) ** 2 + ((n - PCZ) / PRZ) ** 2


# what the camera must see over the walls in front of it: the floor, the pool, the tunnel running on
_GX, _GN = np.meshgrid(MX0 + (np.arange(MW) + 0.5) * CELL, MZ0 + (np.arange(MH) + 0.5) * CELL)
SEEN = mask | (pool_e(_GX, _GN) < 1.1) | ((_GN > 1300) & (tunnel_dist(_GX, _GN) < THW + 20))
del _GX, _GN


def _on_floor(x, n):
    i = np.clip(((n - MZ0) / CELL).astype(int), 0, MH - 1)
    j = np.clip(((x - MX0) / CELL).astype(int), 0, MW - 1)
    return SEEN[i, j]


def cutaway(x, n):
    """The highest the ground at (x, n) may stand without hiding any floor behind it from the camera: march
    away from the camera along the ground and find the first floor cell; the ray to it is this high here."""
    vx, vz = x - CX, n - CZ
    dp = np.hypot(vx, vz)
    ux, uz = vx / np.maximum(dp, 1e-6), vz / np.maximum(dp, 1e-6)
    first = np.full(np.shape(x), np.inf)
    for s in np.arange(20.0, 3200.0, 25.0):
        hit = _on_floor(x + ux * s, n + uz * s) & ~np.isfinite(first)
        first = np.where(hit, s, first)
    allowed = CH * first / np.maximum(dp + first, 1.0)
    return np.where(np.isfinite(first), allowed * 0.82 - 30.0, np.inf)


def height(d, x, n):
    # beyond the walkmesh's north end the tunnel floor carries on into the dark between its own walls
    dt = np.where(n > 1300, np.clip(tunnel_dist(x, n) - THW, 0, None), 1e9)
    de = np.minimum(d, dt)
    rise = np.clip((de - 50) / 520.0, 0, 1) ** 0.75
    lumps = (140 * np.sin(x / 170.0 + np.cos(n / 230.0) * 2.1) * np.cos(n / 190.0 - x / 410.0)
             + 45 * np.sin(x / 61.0 + n / 77.0))
    wall = rise * WALL_H + np.clip(de - 600, 0, None) * 1.3 + lumps * np.clip((de - 80) / 200, 0, 1)
    # the front of the hall is cut away: walls stay low near the camera and grow toward the back
    wall = np.minimum(wall, np.interp(n, [-2700, -1500, -600, 300, 1100], [300, 650, 1500, 3000, 6000]) + lumps * 0.25)
    # the pool's bay: a shallow basin, a low stone rim, the wall standing back from it
    e = pool_e(x, n)
    wall = np.where(e < 2.2, wall * np.clip((e - 1.25) / 0.95, 0, 1) + 30 * np.clip(e - 0.85, 0, 1), wall)
    wall = np.where(e < 1.0, -110 * (1 - e) - 20, wall)
    cap = cutaway(x, n)
    return np.minimum(wall, np.maximum(cap, 0.0))


def colour(d, x, n):
    fl = [hexc(c) for c in PAL["cave_floor"]]
    rk = [hexc(c) for c in PAL["cave_rock"]]
    mott = 0.5 + 0.5 * np.sin(x / 83.0 + np.cos(n / 117.0) * 2.3) * np.cos(n / 71.0)
    floor = fl[0] * (1 - mott[..., None]) + fl[1] * mott[..., None]
    rock = rk[1] * (1 - mott[..., None]) + rk[2] * mott[..., None]
    # a worn trail from the passage across the chamber to the tunnel: a little paler underfoot
    trail = B.PL.smooth_path([(-70, -2300), (-40, -1500), (150, -700), (480, 150), (700, 700), (850, 1200),
                              (920, 1600)], 10)
    dtr = np.full(np.shape(x), 1e9)
    for i in range(len(trail) - 1):
        dtr = np.minimum(dtr, B.PL._point_seg_dist(x, n, trail[i], trail[i + 1]))
    worn = np.clip(1 - (dtr - 90) / 160, 0, 1)[..., None] * 0.6
    floor = floor * (1 - worn) + hexc("#8c7872") * worn
    t = np.clip((d - 30) / 120.0, 0, 1)
    tt = np.where(n > 1300, np.clip((tunnel_dist(x, n) - THW - 30) / 120, 0, 1), 1.0)
    t = np.minimum(t, tt)[..., None]
    c = floor * (1 - t) + rock * t
    # the tunnel BORE goes dark as it runs north out of the hall; the rock walls round it stay rock (a
    # blanket darkening made the region over the arch read as a black night sky)
    bore = np.clip(1 - (tunnel_dist(x, n) - THW - 60) / 360, 0, 1)
    dark = 1 - (1 - np.clip(1 - (n - 1250) / 800, 0.1, 1)) * bore
    dark = dark[..., None]
    pool = (pool_e(x, n) < 1.15)[..., None]
    c = np.where(pool, hexc("#2c2a34"), c)
    fade = np.clip(1 - (d - 500) / 1400, 0.3, 1)[..., None]       # rock far from the floor sinks into the dark
    return c * dark * fade


S.world("#05060a", 0.05)
S.ground(height, colour, step=30.0, extent=EXTENT)


def wall_pt(x, n, lift=0.0):
    return S.on_ground(x, n, lift)


def stalag(mb, pos, h, r, pal="cave_rock"):
    """A stalagmite with a closed tip (bl_block.stalagmite leaves a hole at the top)."""
    B.lathe(mb, [(r, -30), (r * 0.72, h * 0.35), (r * 0.36, h * 0.75), (r * 0.07, h)], pos, pick(R, PAL[pal]),
            segs=9, wobble=0.1, seed=int(R.integers(1e6)), close_top=True)


def dim(mb, k):
    """Scale a batch's colours: the crystals' emission, so they glow pale blue instead of clipping white."""
    mb.C = [c * k for c in mb.C]


rock_mb, root_mb = S.mb(), S.mb()
glow = S.mb("glow")

# ---- the ceiling nobody sees: it keeps the daylight and the crystal light in the hall
B.box(S.mb("vc", 0, camera=False), (100, 900, 2500), (7600, 7400, 200), hexc("#2a2430"))

# ---- the pool: still water in the bay, a few rim stones
ell = [(PCX + PRX * 1.02 * math.cos(t), PCZ + PRZ * 1.02 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 28, endpoint=False)]
B.water(S.mb("water"), ell, -28, hexc("#1f3a48"))
for k in range(11):
    t = 2 * math.pi * k / 11 + R.uniform(-0.15, 0.15)
    px, pn = PCX + PRX * 1.12 * math.cos(t), PCZ + PRZ * 1.1 * math.sin(t)
    if S.dist_at(px, pn) < 70:
        continue
    B.rock(rock_mb, wall_pt(px, pn, -10), (R.uniform(90, 170), R.uniform(80, 150), R.uniform(60, 110)), pick(R, PAL["cave_rock"]), R)

# ---- crystal clusters at the wall feet (glowing), each with a small blue light
CRYSTALS = [(-1000, -900), (-880, 1050), (-1080, -450), (1150, -950), (1180, 120), (1080, 700), (250, 1150),
            (-330, 1170), (-1050, -1400), (-40, 1190)]
for (x, n) in CRYSTALS:
    base = wall_pt(x, n, -20)
    B.rock(rock_mb, base, (220, 200, 120), pick(R, PAL["cave_rock"]), R)
    for _ in range(2):
        B.crystal(glow, (x + R.uniform(-70, 70), n + R.uniform(-60, 60), base[2]), R, h=R.uniform(240, 420), r=R.uniform(60, 90))
    S.point(f"Crystal_{x}_{n}", (x, n - 120, base[2] + 260), colour=(0.55, 0.8, 1.0), power=420.0, radius=0.6)
dim(glow, 0.16)

# ---- the right-foreground crystal cluster: front piece 11
fx, fn = PM.CRYSTALS_FRONT
fb = wall_pt(fx, fn, -20)
B.rock(S.mb("vc", 11), fb, (330, 260, 180), pick(R, PAL["cave_rock"]), R)
for k in range(5):
    B.crystal(S.mb("glow", 11), (fx + R.uniform(-110, 110), fn + R.uniform(-80, 80), fb[2] + 30), R,
              h=R.uniform(280, 460), r=R.uniform(70, 110), tilt=0.18)
dim(S.mb("glow", 11), 0.16)
S.point("CrystalFront", (fx - 80, fn + 160, fb[2] + 380), colour=(0.55, 0.8, 1.0), power=650.0, radius=0.6)

# ---- the left-foreground stalagmite column: front piece 10
lx, ln = PM.COLUMN
lb = wall_pt(lx, ln, 0)
col = S.mb("vc", 10)
stalag(col, (lx, ln, lb[2]), 800, 180)
stalag(col, (lx - 170, ln - 60, lb[2]), 560, 110)
stalag(col, (lx + 150, ln - 90, lb[2]), 380, 90)
B.rock(col, (lx, ln, lb[2] - 20), (420, 320, 160), pick(R, PAL["cave_rock"]), R)

# ---- the stalagmite in the middle of the floor: front piece 12
sx, sn = PM.STALAG
mid = S.mb("vc", 12)
stalag(mid, (sx, sn, 0), 820, 135)
stalag(mid, (sx + 85, sn + 70, 0), 430, 80)
B.rock(mid, (sx - 30, sn - 10, -20), (300, 280, 110), pick(R, PAL["cave_rock"]), R)

# ---- the tunnel mouth: a rock arch over it (front piece 13), the tunnel black beyond
az = PM.ARCH_Z
arch = S.mb("vc", 13)
# the legs stand OUTSIDE the walkable tunnel (plans/hall.py ARCH_LEGS, ~60 clear of its edges) at floor
# level, merging into the wall feet behind them, so nobody walks into a pillar
LR = float(PM.ARCH_LEG_R)
(llx, _), (rlx, _) = PM.ARCH_LEGS
for (bx, bz) in PM.ARCH_LEGS:
    B.blob(arch, (bx, bz, 380), (LR, LR, 470), pick(R, PAL["cave_rock"]), R, lump=0.12)
mx = 0.5 * (llx + rlx)
B.tube(arch, [(llx - 40, az + 20, 760), (llx + 170, az - 10, 830), (mx, az - 20, 850), (rlx - 170, az - 10, 830),
              (rlx + 40, az + 20, 760)], [150, 135, 125, 135, 150], pick(R, PAL["cave_rock"]), sides=9)
B.blob(arch, (mx, az + 40, 1090), (500, 180, 260), pick(R, PAL["cave_rock"]), R, lump=0.2)
for k in range(3):
    t = (k + 0.5) / 3
    rx = llx + LR + 40 + (rlx - llx - 2 * LR - 80) * t
    B.root(S.mb("vc", 13), [(rx - 30, az - 70, 900), (rx, az - 120, 740), (rx + 10, az - 110, 620)], R, r0=34, r1=10)

# ---- stalagmites and boulders along the wall feet, off the walk
for (x, n) in S.scatter(30, (-1700, -1500, 1700, 1800), min_dist=110, max_dist=520, spacing=210):
    if pool_e(x, n) < 1.6 or math.hypot(x - mx, n - az) < 380 or math.hypot(x - fx, n - fn) < 350 \
            or math.hypot(x - lx, n - ln) < 350 or min(math.hypot(x - bx, n - bz) for bx, bz in PM.ARCH_LEGS) < 300:
        continue
    b = wall_pt(x, n, -10)
    if R.uniform() < 0.55:
        stalag(rock_mb, b, R.uniform(280, 700), R.uniform(60, 120))
    else:
        B.rock(rock_mb, b, (R.uniform(140, 300), R.uniform(120, 260), R.uniform(90, 200)), pick(R, PAL["cave_rock"]), R)

# ---- roots: out of the wall a little way up, then threading along the floor's edge at the wall's foot
loops = sorted(S.npz["loops"], key=lambda l: -abs(B.PL._area(np.asarray(l, float))))
edge = B.PL._resample(np.asarray(loops[0], float), 70.0)   # the outer outline, floor on its left
if B.PL._area(np.asarray(loops[0], float)) < 0:
    edge = edge[::-1]
nrm = np.roll(edge, -1, 0) - np.roll(edge, 1, 0)
nrm = np.stack([nrm[:, 1], -nrm[:, 0]], -1) / np.maximum(np.linalg.norm(nrm, axis=1), 1e-6)[:, None]   # outward


def surface_path(pts, per=4, lift=22.0):
    path = B.PL.smooth_path(pts, per)
    return [(x, n, max(S.ground_at(x, n), 0.0) + lift) for x, n in path]


for k in range(9):
    i0 = int(R.integers(len(edge)))
    run = [(i0 + t) % len(edge) for t in range(int(R.integers(7, 13)))]
    if any(edge[t][1] < -1700 or math.hypot(edge[t][0] - 800, edge[t][1] - 1100) < 420 for t in run):
        continue                                       # not across the passage in, nor the tunnel mouth
    pts = [tuple(edge[run[0]] + nrm[run[0]] * 130)]    # out of the wall
    pts += [tuple(edge[t] + nrm[t] * (55 + 30 * math.sin(t * 0.9))) for t in run[1::2]]
    q = surface_path(pts)
    B.root(root_mb, q, R, r0=48, r1=14)
    for m in range(4, len(q) - 2, 5):                  # a thin side root off it
        x, n, _u = q[m]
        a = R.uniform(0, 2 * math.pi)
        B.root(root_mb, surface_path([(x, n), (x + 80 * math.cos(a), n + 80 * math.sin(a)),
                                      (x + 160 * math.cos(a + 0.5), n + 160 * math.sin(a + 0.5))], 3, 14), R, r0=20, r1=7)
dim(root_mb, 0.7)

# ---- glowworms: a scatter of tiny lights on the back and side walls, high up (where the camera sees them)
gw = S.mb("glow_soft")
for (x, n) in S.scatter(800, (-2200, -500, 2200, 2600), min_dist=250, max_dist=3000, spacing=34):
    g = S.ground_at(x, n)
    if not (650 < g < 3400) or math.hypot(x - mx, n - az) < 500 or (n > 1100 and tunnel_dist(x, n) < 900):
        continue
    s = R.uniform(10, 18)
    B.box(gw, (x, n - 12, g + 5), (s, s, s), hexc("#bdf5dc") * R.uniform(0.6, 1.2))

# ---- the cave mouth's daylight, spilling in from behind the camera; a faint cool fill so the floor reads
S.area("Daylight", (-80, -2450, 520), 900, colour=(1.0, 0.93, 0.8), power=4500.0, aim=(0.0, 0.85, -0.5))
S.area("DaylightSpill", (-80, -2650, 300), 600, colour=(1.0, 0.9, 0.76), power=2000.0, aim=(0.0, 1.0, -0.15))
S.area("CaveFill", (100, 0, 2380), 2600, colour=(0.62, 0.64, 0.9), power=900.0, aim=(0.0, 0.0, -1.0))
S.point("PoolGlow", (PCX + 100, PCZ - 200, 220), colour=(0.5, 0.78, 1.0), power=300.0, radius=0.8)
S.point("TunnelBreath", (820, 1350, 300), colour=(0.45, 0.6, 0.95), power=120.0, radius=0.5)
S.point("TunnelWalls", (920, 2300, 1500), colour=(0.55, 0.55, 0.85), power=2500.0, radius=1.0)   # the rock over the arch

S.render()

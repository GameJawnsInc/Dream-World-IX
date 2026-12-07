"""HM_ROAD (31605) -- the Old Road, blocked out in Blender on the field's exact camera.

    blender -b -P studies/village-cave-campaign/blockout/scenes/road.py -- [--spp 32] [--res 100]

(run.py does this with the right steps around it). Reads out/road/cam.json and out/road/plan.npz.

What is here, south (bottom of the picture) to north (back):
  - the rutted dirt road coming up from Hollowmere's gate (behind the camera; nothing of the village shows)
  - the open meadow: tall grass tufts, wildflowers, a few boulders, split-rail fences along the road
  - a broken-down cart on the left of the lower road, one wheel off, its load spilled (front piece 10)
  - the bend: a trodden patch, the signpost on its west edge (two boards: the village, the wood; front piece 12)
  - the road swinging back right to the Thornwood's dark tree line, where two huge trees stand either
    side of it (front piece 11) and it plunges into the wood
  - beyond: a band of dark pines, low blue hills, and sky over them
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bl_block as B  # noqa: E402
from bl_block import PAL, hexc, pick  # noqa: E402

S = B.Stage("road")
R = S.rng
PM = S.room.plan()                             # the plan module: its constants (ROAD, CART, TREES_Z ...)

TZ = PM.TREES_Z                                # the tree line, where the road enters the wood
# the road's whole course, past both ends of the walkmesh: south off the bottom edge, north into the wood
ROAD = B.PL.smooth_path([(60, -4200), (40, -3200)] + PM.ROAD[1:] + [(330, 2200), (240, 3000), (320, 4400)], 10)
ROAD_HW = PM.ROAD_HW


def road_dist(x, n):
    dd = np.full(np.shape(x), 1e9)
    for i in range(len(ROAD) - 1):
        dd = np.minimum(dd, B.PL._point_seg_dist(x, n, ROAD[i], ROAD[i + 1]))
    return dd


def forest_edge(x):
    """The tree line's z at each x: it comes forward a little at the sides, so the wood frames the meadow."""
    return TZ + 120 - 380 * np.clip((np.abs(x - 280) - 1400) / 1800.0, 0, 1) + 70 * np.sin(x / 430.0)


# ---- the land: flat on the walk, the meadow rolling gently off it, the wood floor a little higher
def height(d, x, n):
    roll = 45 * np.sin(x / 520.0 + 0.7) * np.cos(n / 610.0) + 30 * np.sin((x + n) / 330.0)
    bank = np.clip((d - 60) / 1100.0, 0, 1) ** 1.3 * 160
    wood = np.clip((n - forest_edge(x)) / 500.0, 0, 1) * 90
    return bank + wood + roll * np.clip((d - 90) / 350, 0, 1)


def colour(d, x, n):
    dirt, dirt2, dirt_dk = hexc(PAL["dirt"][0]), hexc(PAL["dirt"][2]), hexc(PAL["dirt"][3]) * 0.78
    grass, grass2 = hexc(PAL["grass"][0]), hexc(PAL["grass"][3])
    dd = road_dist(x, n)
    on_road = np.clip(1 - (dd - ROAD_HW + 80) / 60, 0, 1)        # fades out by HW-20: inside the walk ribbon
    on_walk = np.clip(1 - (d - 5) / 55.0, 0, 1)                   # the floor's dirt ends ~60 past its edge
    t = 1 - np.maximum(on_road, on_walk)                          # 0 = dirt, 1 = grass
    mott = 0.5 + 0.5 * np.sin(x / 97.0 + np.cos(n / 131.0) * 2.0)
    g = grass * (1 - mott[..., None]) + grass2 * mott[..., None]
    dr = dirt * (1 - mott[..., None] * 0.5) + dirt2 * (mott[..., None] * 0.5)
    rut = np.clip(1 - np.abs(dd - 95) / 26.0, 0, 1) * on_road      # two wheel ruts along the road
    dr = dr * (1 - rut[..., None] * 0.35) + dirt_dk * (rut[..., None] * 0.35)
    crown = np.clip(1 - dd / 40.0, 0, 1) * on_road                  # a grass strip down the road's crown
    dr = dr * (1 - crown[..., None] * 0.4) + grass2 * (crown[..., None] * 0.4)
    shade = (1.0 - 0.32 * np.clip((n - forest_edge(x) + 150) / 400.0, 0, 1)   # the wood floor is in shade
             - 0.33 * np.clip((n - TZ - 350) / 700.0, 0, 1))                 # ... and deep in, nearly dark
    return (dr * (1 - t[..., None]) + g * t[..., None]) * shade[..., None]


S.ground(height, colour, step=40.0, extent=(-4800, -3800, 4800, 6400))

trunk, leaf, prop = S.mb(), S.mb(), S.mb()


def wheel(mb, centre, axis, r, w, col, segs=14):
    """A capped cylinder about any axis (a cart wheel). ``centre`` (x, n, up), ``axis`` (x, n, up)."""
    u, v, a = B._frame(axis)
    c = np.asarray(centre, float)
    ring = [c + a * s * w / 2 + r * (math.cos(t) * u + math.sin(t) * v)
            for s in (-1, 1) for t in np.linspace(0, 2 * math.pi, segs, endpoint=False)]
    verts = ring + [c - a * w / 2, c + a * w / 2]
    quads = [(j, (j + 1) % segs, segs + (j + 1) % segs, segs + j) for j in range(segs)]
    tris = [((j + 1) % segs, j, 2 * segs) for j in range(segs)] + [(segs + j, segs + (j + 1) % segs, 2 * segs + 1)
                                                                  for j in range(segs)]
    mb.add(verts, col, tris=tris, quads=quads)
    # the hub
    B.tube(mb, [c - a * (w / 2 + 25), c + a * (w / 2 + 25)], r * 0.22, pick(R, PAL["wood_dark"]), sides=8)


# ---- the broken cart: front piece 10 (the road runs up behind it). Its bed lies along the road, tipped
# onto its left corner where the wheel came off; that wheel lies flat in the grass, the load spilled.
cart = S.mb("vc", 10)
cx, cn = PM.CART
cz = S.ground_at(cx, cn)
yaw = 100.0                                                    # the bed's long axis, shafts north, away from the road
ya = math.radians(yaw)
fx, fn = math.cos(ya), math.sin(ya)                            # along the bed
sx_, sn_ = -fn, fx                                             # across it (to its left = west-ish)
B.box(cart, (cx, cn, cz + 120), (430, 230, 40), pick(R, PAL["wood"]), yaw_deg=yaw)        # the bed
for side in (-1, 1):                                           # its side boards
    B.box(cart, (cx + sx_ * side * 105, cn + sn_ * side * 105, cz + 150), (430, 22, 110), pick(R, PAL["wood"]),
          yaw_deg=yaw)
B.box(cart, (cx + fx * 205, cn + fn * 205, cz + 150), (22, 230, 110), pick(R, PAL["wood_dark"]), yaw_deg=yaw)
# the standing wheel on the right side, the shafts resting on the ground ahead (north)
wheel(cart, (cx - sx_ * 140 - fx * 40, cn - sn_ * 140 - fn * 40, cz + 130), (sx_, sn_, 0), 130, 34,
      pick(R, PAL["wood_dark"]))
for side in (-1, 1):
    a0 = (cx + fx * 210 + sx_ * side * 80, cn + fn * 210 + sn_ * side * 80, cz + 140)
    a1 = (cx + fx * 560 + sx_ * side * 70, cn + fn * 560 + sn_ * side * 70, cz + 15)
    B.tube(cart, [a0, a1], 16, pick(R, PAL["wood_pale"]), sides=6)
# the stub where the left wheel was: the bed's left corner sags onto a block
B.box(cart, (cx + sx_ * 140 - fx * 40, cn + sn_ * 140 - fn * 40, cz), (90, 90, 110), pick(R, PAL["stone"]), yaw_deg=yaw)
# the lost wheel flat in the grass, a split sack and two crates spilled beside it
wheel(cart, (cx + sx_ * 330 + 60, cn + sn_ * 330 - 120, cz + 20), (0.15, 0.1, 1.0), 130, 30, pick(R, PAL["wood_dark"]))
B.crate(cart, (cx - 60, cn - 230, cz), R, s=120, yaw=25)
B.crate(cart, (cx + 70, cn - 260, cz), R, s=100, yaw=-10)
B.blob(cart, (cx - 190, cn - 170, cz + 45), (90, 70, 55), hexc("#c8b48a"), R)              # a sack
B.blob(cart, (cx - 270, cn - 210, cz + 25), (70, 55, 30), hexc("#d8c28c"), R)              # its grain

# ---- the two huge trees either side of the road's way into the wood: front piece 11
big = (S.mb("vc", 11), S.mb("vc", 11))
for (tx, tn), lean in ((PM.TREE_W, (-160, 40)), (PM.TREE_E, (170, 60))):
    base = S.on_ground(tx, tn)
    B.tube(big[0], [(tx, tn, base[2] - 40), (tx + lean[0] * 0.3, tn, base[2] + 900), (tx + lean[0], tn + lean[1], base[2] + 1900)],
           [125, 95, 60], pick(R, PAL["bark"]) * 0.8, sides=9)
    # flaring roots at the foot
    for k in range(5):
        a = math.radians(-10 + 200 * k / 4) + R.uniform(-0.15, 0.15)   # east, round the back, west
        B.root(big[0], [(tx + math.cos(a) * 60, tn + math.sin(a) * 60, base[2] + 120),
                        (tx + math.cos(a) * 190, tn + math.sin(a) * 190, base[2] + 10)], R, r0=45, r1=18)
    for k in range(4):
        c = (tx + lean[0] + R.uniform(-260, 260), tn + lean[1] + R.uniform(-150, 200), base[2] + R.uniform(1750, 2300))
        rr = R.uniform(430, 560)
        B.blob(big[1], c, (rr, rr * 0.9, rr * 0.7), pick(R, PAL["leaf_dark"]), R)
# a bough arching over the road between them: the way in reads as a gap in a wall of dark leaves
B.tube(big[0], [(PM.TREE_W[0] - 40, TZ, 1500), (280, TZ - 40, 1950), (PM.TREE_E[0] + 40, TZ, 1550)], [55, 40, 50],
       pick(R, PAL["bark"]) * 0.8, sides=7)
for x in (60, 280, 500):
    B.blob(big[1], (x, TZ - 20, 2100 + R.uniform(-60, 80)), (300, 260, 200), pick(R, PAL["leaf_dark"]), R)

# ---- the wood: dark pines from the tree line back, the road's corridor left open
for (x, n) in S.scatter(230, (-4800, TZ - 500, 4800, 4300), min_dist=260, spacing=270):
    if n < forest_edge(x) or (road_dist(x, n) < 330 and n < TZ + 600):
        continue
    if min(math.hypot(x - t[0], n - t[1]) for t in (PM.TREE_W, PM.TREE_E)) < 420:
        continue
    h = R.uniform(1350, 1900) - 450 * np.clip((n - TZ - 600) / 2000, 0, 1)   # lower behind: sky over the wood
    B.pine((trunk, S.mb()), S.on_ground(x, n), h, R.uniform(260, 360), R)
# a low dark canopy over the road just inside the wood: the way in is a dark mouth in the leaves
for (x, n, up, r) in ((160, TZ + 560, 1050, 330), (420, TZ + 640, 980, 300), (290, TZ + 900, 1150, 380),
                      (60, TZ + 1000, 900, 300), (520, TZ + 1050, 1000, 320)):
    B.blob(S.mb(), (x, n, S.ground_at(x, n) + up), (r, r * 0.9, r * 0.75), pick(R, PAL["leaf_dark"]) * 0.75, R)
# a few broad trees standing out of the line, and undergrowth along its foot
for (x, n) in S.scatter(14, (-4600, TZ - 900, 4600, TZ + 200), min_dist=350, spacing=650):
    if road_dist(x, n) < 520 or n > forest_edge(x) + 100:
        continue
    B.tree((trunk, leaf), S.on_ground(x, n), R.uniform(1150, 1450), R.uniform(300, 380), R, pal_leaf="leaf_dark")
for (x, n) in S.scatter(45, (-4600, TZ - 700, 4600, TZ + 150), min_dist=200, spacing=230):
    if road_dist(x, n) < 300 or abs(n - forest_edge(x)) > 380:
        continue
    B.blob(S.mb(), S.on_ground(x, n, 50), (R.uniform(140, 220), R.uniform(110, 160), R.uniform(90, 140)),
           pick(R, PAL["leaf_dark"] + PAL["leaf"][:2]), R)

# ---- the meadow's own trees: a couple at each side, so the open field is framed, not empty
for (x, n) in ((-2350, -1500), (-2700, -300), (-2050, 400), (1900, -1800), (2450, -700), (2150, 350)):
    B.tree((trunk, leaf), S.on_ground(x, n), R.uniform(1100, 1450), R.uniform(300, 400), R)

# ---- the signpost at the bend: a post and two boards, the village (back south-east) and the wood (north-east)
sign = S.mb("vc", 12)
sx, sn = PM.SIGN
sz = S.ground_at(sx, sn)
B.tube(sign, [(sx, sn, sz - 30), (sx, sn, sz + 560)], 26, pick(R, PAL["wood_dark"]), sides=6)
B.cone(sign, (sx, sn, sz + 555), 44, 60, pick(R, PAL["roof_hat"]), segs=8)               # a little hat on top
for (ang, up) in ((12, 450), (-12, 320)):                         # board centre pushed out along its pointing
    a = math.radians(ang)
    B.box(sign, (sx + math.cos(a) * 140, sn + math.sin(a) * 140, sz + up), (280, 24, 80),
          pick(R, PAL["wood_pale"]), yaw_deg=ang)
B.rock(prop, (sx - 40, sn + 70, sz), (160, 130, 90), pick(R, PAL["rock"]), R)

# ---- split-rail fences along the road (kept well off the walk, beside or behind it, never in front)
B.rail_fence(prop, [(460, -3000), (430, -2150), (200, -1560), (-170, -1000)], R)
B.rail_fence(prop, [(-1250, 80), (-830, 230), (-450, 660), (-170, 1060)], R)
B.rail_fence(prop, [(-470, -3000), (-430, -2600)], R)

# ---- boulders out in the meadow: a big one inside the bend, smaller ones about
for (x, n, s) in ((150, -850, 380), (330, -480, 200), (-1500, -1250, 300), (900, 150, 330), (1350, -1300, 260),
                  (-1650, 650, 260), (620, -2600, 180), (-1100, 900, 200)):
    B.rock(prop, S.on_ground(x, n), (s * 1.3, s, s * 0.9), pick(R, PAL["rock"]), R)

# ---- tall grass tufts and wildflowers across the meadow (off the road, low enough never to hide a foot much)
tufts = S.mb()
for (x, n) in S.scatter(260, (-4000, -3400, 4000, TZ - 50), min_dist=140, spacing=120):
    if n > forest_edge(x) - 60:
        continue
    g = S.on_ground(x, n)
    for k in range(int(R.integers(3, 6))):
        a = R.uniform(0, 2 * math.pi)
        h = R.uniform(90, 170) * (0.7 if S.dist_at(x, n) < 250 else 1.0)
        B.cone(tufts, (g[0] + math.cos(a) * 30, g[1] + math.sin(a) * 30, g[2] - 10), R.uniform(18, 30), h,
               pick(R, ["#6a7a40", "#5c6c38", "#7a8448", "#4e6034"]), segs=4,
               tip_offset=(math.cos(a) * 40, math.sin(a) * 40))
flowers = S.mb()
for (x, n) in S.scatter(420, (-4000, -3400, 4000, TZ - 100), min_dist=60, spacing=70):
    if n > forest_edge(x) - 100:
        continue
    g = S.on_ground(x, n)
    col = pick(R, ["#f0e6d0", "#e8c850", "#d88aa8", "#a890d0", "#f0b070"], jitter=0.04)
    B.blob(flowers, (g[0], g[1], g[2] + 18), (16, 16, 12), col, R, rings=3, segs=5)

# ---- beyond the wood: low blue hills, and sky above them (the land ends behind the trees)
hills = S.mb()
for (x, n, rx, rz) in ((-6500, 7600, 3200, 1300), (-2600, 8400, 3000, 1600), (1200, 7900, 2800, 1250),
                       (4800, 8600, 3400, 1700), (8200, 7600, 2600, 1200)):
    B.blob(hills, (x, n, -300), (rx, 1400, rz), pick(R, ["#4a5e5a", "#506660", "#465850"]), R, lump=0.08)

S.sun()
S.render()

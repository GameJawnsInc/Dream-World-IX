"""HG_LIFT (31700) -- the Lift Landing, blocked out in Blender on the field's exact camera (the HIGH one, pitch 48).

    blender -b -P studies/aerie-campaign/blockout/scenes/lift.py -- [--spp 32] [--res 100]

(run.py does this with the right steps around it). Reads out/lift/cam.json and out/lift/plan.npz.

What is here:
  - the promontory: a stone shelf at the foot of the cliff, on the right two-thirds of the picture
  - west of its rim and under its south edge, the cliff falls 4000 into the Mist: the left third of the picture and
    the strip along the bottom look straight down onto it
  - the jetty: timber decking out west over the drop, a gantry arm at its end, the basket hanging off it on ropes
  - the winch (front piece 11): a great wheel on an A-frame at the jetty's root, its rope running out to the gantry
  - the winch house: a squat stone hut built into the cliff on the east side, a rope store beside its door
  - the gate (front piece 10): a stone arch in the cliff at the back, and beyond it the stair cut up the rock toward
    the Cloister, with prayer-flag lines strung from the arch up the cliff
  - wind-bent pines on the cliff top, a mooring bollard, a few rocks
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hm  # noqa: E402

hm.use_our_rooms()
import bl_block as B  # noqa: E402
from bl_block import PAL, hexc, pick  # noqa: E402

S = B.Stage("lift")
R = S.rng
RIM_X = -480.0
GATE = (510.0, 760.0)
WINCH = (-250.0, -700.0)
JETTY = ((-480.0, -950.0), (-920.0, -1000.0))
MIST = -4000.0                            # the Mist's surface, far below the shelf


# ---- the land. The kit's Stage.ground() holds every walkable cell flat at 0, which would put rock under the
# jetty; this is the same mesh with the jetty's cells left to the drop.
def drop_side(x, n):
    """West of the rim, or south of the shelf's front edge: the cliff falls away."""
    return (x < RIM_X + 120) & (n < 1100) | (n < -1380)


def height(d, x, n):
    fall = MIST * np.clip((d - 30) / 220.0, 0, 1) ** 0.45                   # a near-vertical face, then the Mist
    rise = 2800 * np.clip((d - 90) / 650.0, 0, 1) ** 0.8                     # the cliff wall behind and to the east
    rise = rise + 140 * np.sin(x / 230.0) * np.cos(n / 190.0) * np.clip((d - 200) / 300, 0, 1)
    return np.where(drop_side(x, n), fall, rise)


def colour(d, x, n, h):
    stone, stone2 = hexc(PAL["stone"][0]), hexc(PAL["stone"][2])
    rock, rock2 = hexc(PAL["rock"][0]), hexc(PAL["rock"][2])
    grass = hexc(PAL["grass"][1])
    mist, mist2 = hexc("#d3d9dc"), hexc("#b9c3c8")
    mott = 0.5 + 0.5 * np.sin(x / 83.0 + np.cos(n / 117.0) * 2.0)
    flag = stone * (1 - mott[..., None]) + stone2 * mott[..., None]
    face = rock * (1 - mott[..., None]) + rock2 * mott[..., None]
    t = np.clip((d - 10) / 90.0, 0, 1)[..., None]
    c = flag * (1 - t) + face * t
    tuft = ((d > 40) & (d < 160) & (h > -200) & (mott > 0.7))[..., None]                      # grass in the lee of the rim
    c = np.where(tuft, grass, c)
    swirl = (0.5 + 0.5 * np.sin(x / 400.0 + np.sin(n / 330.0) * 1.7))[..., None]
    return np.where((h < MIST + 600)[..., None], mist * (1 - swirl) + mist2 * swirl, c)


def cliff_ground(extent, step=50.0, margin=60.0):
    npz = S.npz
    mask, dist = npz["mask"], npz["dist"]
    x0, z0, cell = float(npz["x0"]), float(npz["z0"]), float(npz["cell"])
    H, W = mask.shape
    xs = np.arange(extent[0], extent[2] + step, step)
    ns = np.arange(extent[1], extent[3] + step, step)
    X, N = np.meshgrid(xs, ns)
    D = dist[np.clip(((N - z0) / cell).astype(int), 0, H - 1), np.clip(((X - x0) / cell).astype(int), 0, W - 1)]
    on_jetty = (X < RIM_X - 20) & (N > -1150) & (N < -830)
    D = np.where(on_jetty, np.maximum(D, 600.0), D)                          # the jetty's cells are not ground
    Z = np.where((D < margin) & ~on_jetty, 0.0, height(D, X, N))
    Cc = colour(D, X, N, Z).reshape(-1, 3)
    V = np.stack([X.ravel(), N.ravel(), Z.ravel()], -1)
    nx = len(xs)
    ii, jj = np.meshgrid(np.arange(len(ns) - 1), np.arange(nx - 1), indexing="ij")
    a = (ii * nx + jj).ravel()
    S.mb("vc", 0).add(V, Cc, quads=np.stack([a, a + 1, a + nx + 1, a + nx], -1))
    S.ground_sampler = (xs, ns, Z)


cliff_ground((-9000, -9000, 7000, 12000))

# ---- the Mist: low puffs on its surface, so it reads as cloud rather than a floor
for (x, n) in S.scatter(70, (-9000, -9000, 7000, 12000), min_dist=500, spacing=700):
    if S.ground_at(x, n) > MIST + 300:
        continue
    B.blob(S.mb(), (x, n, MIST + 40), (R.uniform(500, 1100), R.uniform(400, 900), R.uniform(80, 220)),
           pick(R, ["#dfe4e6", "#c9d1d5", "#e9ecec"]), R, lump=0.3)

# ---- the jetty: decking over the drop on two raking struts, a gantry arm at its end
(ja, jb) = JETTY
B.bridge(S.mb(), ja, jb, 250, R, height=30)
for t in (0.35, 0.8):
    p = (ja[0] + (jb[0] - ja[0]) * t, ja[1] + (jb[1] - ja[1]) * t)
    for side in (-110, 110):
        B.tube(S.mb(), [(p[0], p[1] + side, 0), (RIM_X - 30, p[1] + side, -520)], 22, pick(R, PAL["wood_dark"]), sides=6)
for side in (-115, 115):                                                     # the rails
    B.post_row(S.mb(), [(ja[0] + 20, ja[1] + side), (jb[0] + 40, jb[1] + side)], R, height=230, radius=14,
               spacing=150, sharpen=False, pal="wood_dark")
GANTRY = (jb[0] - 30, jb[1], 0.0)
B.tube(S.mb(), [GANTRY, (GANTRY[0], GANTRY[1], 900)], 34, pick(R, PAL["wood_dark"]), sides=8)        # the mast
B.tube(S.mb(), [(GANTRY[0] + 60, GANTRY[1], 860), (GANTRY[0] - 330, GANTRY[1], 900)], 26, pick(R, PAL["wood"]), sides=8)
B.tube(S.mb(), [(GANTRY[0] + 40, GANTRY[1], 300), (GANTRY[0] - 220, GANTRY[1], 860)], 18, pick(R, PAL["wood"]), sides=6)

# ---- the basket, hanging off the gantry arm just above the jetty's end
BASKET = (GANTRY[0] - 270, GANTRY[1], -40.0)
B.lathe(S.mb(), [(150, 0), (175, 60), (185, 220), (190, 260)], BASKET, pick(R, PAL["thatch"]), segs=16, close_top=False)
for a in (0, 90, 180, 270):
    ox, on = 170 * math.cos(math.radians(a)), 170 * math.sin(math.radians(a))
    B.tube(S.mb(), [(BASKET[0] + ox, BASKET[1] + on, BASKET[2] + 260), (BASKET[0], BASKET[1], 880)], 4,
           pick(R, PAL["wood_pale"]), sides=4)

# ---- the winch (front piece 11): a great wheel on an A-frame, its rope out along the jetty to the gantry
winch = S.mb("vc", 11)
wx, wn = WINCH
for side in (-120, 120):
    B.tube(winch, [(wx - 120, wn + side, 0), (wx, wn + side, 520)], 26, pick(R, PAL["wood_dark"]), sides=6)
    B.tube(winch, [(wx + 120, wn + side, 0), (wx, wn + side, 520)], 26, pick(R, PAL["wood_dark"]), sides=6)
B.tube(winch, [(wx, wn - 150, 500), (wx, wn + 150, 500)], 30, pick(R, PAL["wood"]), sides=8)          # the axle
B.tube(winch, [(wx + 345 * math.cos(a), wn, 500 + 345 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 25)],
       26, pick(R, PAL["wood_pale"]), sides=6)                                                          # the rim, upright
for k in range(8):                                                                                      # spokes, in the wheel's plane
    a = k * math.pi / 4
    B.tube(winch, [(wx, wn, 500), (wx + 340 * math.cos(a), wn, 500 + 340 * math.sin(a))], 14, pick(R, PAL["wood"]), sides=4)
B.tube(winch, [(wx, wn, 500), (GANTRY[0] - 300, GANTRY[1], 880)], 6, pick(R, PAL["wood_pale"]), sides=4)  # the rope
B.box(winch, (wx + 150, wn - 160, 0), (60, 60, 380), pick(R, PAL["wood_dark"]))                        # the crank post

# ---- the winch house: built into the cliff on the east, a rope store beside its door
HX, HN = 1300.0, -420.0
B.box(S.mb(), (HX + 250, HN, -20), (620, 720, 560), pick(R, PAL["stone"]))
B.box(S.mb(), (HX + 250, HN, 540), (700, 800, 60), pick(R, PAL["rock"]))                               # the slab roof
B.box(S.mb(), (HX - 64, HN - 80, 0), (14, 170, 330), pick(R, PAL["wood_dark"]))                        # the door
for (cx, cn) in ((1130, -620), (1200, -560)):
    B.cylinder(S.mb(), (cx, cn, 0), 70, 60, pick(R, PAL["wood_pale"]), segs=12)                         # coiled rope
B.barrel(S.mb(), (1150, -260, 0), R)

# ---- the gate (front piece 10): a stone arch in the cliff, the stair climbing beyond it
gate = S.mb("vc", 10)
gx, gn = GATE
for sx in (-185, 185):
    B.box(gate, (gx + sx, gn, 0), (110, 140, 640), pick(R, PAL["stone"]))
B.box(gate, (gx, gn, 640), (520, 160, 110), pick(R, PAL["stone"]))
B.cone(gate, (gx, gn, 750), 120, 140, pick(R, PAL["roof_hat"]), segs=4)                                # a little capstone
B.box(S.mb("glow"), (gx, gn - 70, 560), (40, 20, 60), hexc("#ffcf80"))
for k in range(14):                                                                                     # the stair up the rock
    B.box(S.mb(), (gx + 15 * math.sin(k / 3), gn + 160 + k * 110, -10 + k * 120), (300, 120, 120 + 10), pick(R, PAL["stone"]))
for k in range(5):                                                                                      # prayer-flag lines up the cliff
    a = (gx - 200 + k * 60, gn, 600)
    b = (gx - 900 + k * 420, gn + 1500, 1900 + 120 * k)
    pts = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t - 180 * math.sin(math.pi * t))
           for t in np.linspace(0, 1, 9)]
    B.tube(S.mb(), pts, 3, pick(R, PAL["wood_pale"]), sides=3)
    for p in pts[1:-1]:
        B.box(S.mb(), (p[0], p[1], p[2] - 80), (60, 6, 80), pick(R, PAL["cloth_red"] + PAL["cloth_blue"] + ["#d8c070", "#e8e4d8"]))

# ---- the bollard, rocks, and wind-bent pines on the cliff top
B.cylinder(S.mb(), (150, -1250, 0), 60, 120, pick(R, PAL["wood_dark"]), segs=10)
for (x, n) in ((900, -1350), (1150, 80), (-350, 380), (700, 450)):
    r = R.uniform(90, 170)
    B.rock(S.mb(), (x, n, 0), (r, r * 0.9, r * 0.7), pick(R, PAL["rock"]), R)
for (x, n) in S.scatter(24, (-2000, 1300, 5000, 7000), min_dist=300, spacing=380):
    base = S.on_ground(x, n)
    if base[2] < 1500:
        continue
    B.pine((S.mb(), S.mb()), base, R.uniform(700, 1100), R.uniform(160, 240), R)

S.point("GateLamp", (gx, gn - 110, 560), power=120.0)
S.sun(direction=(0.55, 0.30, -0.78), energy=7.0, colour=(1.0, 0.92, 0.82), sky="#b7c3cb", sky_strength=0.7)
S.render()

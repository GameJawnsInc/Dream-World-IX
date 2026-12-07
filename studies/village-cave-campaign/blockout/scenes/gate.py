"""HM_GATE (31602) -- the North Gate, blocked out in Blender on the field's exact camera.

    blender -b -P studies/village-cave-campaign/blockout/scenes/gate.py -- [--spp 32] [--res 100]

(run.py does this with the right steps around it). Reads out/gate/cam.json and out/gate/plan.npz.

What is here, south (bottom of the picture) to north (back):
  - the lane from the square, between the corner of a hut (left) and a lantern post (right)
  - the yard: a stone trough, a woodpile and chopping stump, a barrel stack (front piece 11), the
    gatekeeper's round hut on the right with a notice board by its door
  - the palisade of sharpened logs across the back, and in it the gate arch (front piece 10) with a
    little hat roof and a hanging lantern
  - beyond: the dirt road running north into a dark pine wood
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bl_block as B  # noqa: E402
from bl_block import PAL, hexc, pick  # noqa: E402

S = B.Stage("gate")
R = S.rng
plan = S.plan
GZ = 300.0                                # the palisade line (plans/gate.py GATE_Z)


# ---- the land: flat on the walk, grassy banks rising off it; the road continues north past the walkmesh
def height(d, x, n):
    bank = np.clip((d - 60) / 900.0, 0, 1) ** 1.4 * 260
    beyond = np.where(n > GZ + 200, 60, 0)                       # the wood floor sits a little higher
    noise = 30 * np.sin(x / 310.0) * np.cos(n / 270.0)
    return bank + beyond * np.clip((d - 60) / 200, 0, 1) + noise * np.clip((d - 100) / 300, 0, 1)


ROAD = B.PL.smooth_path([(0, 300), (70, 850), (-60, 1450), (-200, 2200), (-120, 3200), (100, 4400)], 10)


def colour(d, x, n):
    dirt, dirt2 = hexc(PAL["dirt"][0]), hexc(PAL["dirt"][2])
    grass, grass2 = hexc(PAL["grass"][0]), hexc(PAL["grass"][2])
    # the road beyond the walkmesh: dirt along ROAD, 200 either side
    dd = np.full(np.shape(x), 1e9)
    for i in range(len(ROAD) - 1):
        dd = np.minimum(dd, B.PL._point_seg_dist(x, n, ROAD[i], ROAD[i + 1]))
    on_road = np.clip(1 - (dd - 170) / 60, 0, 1) * (n > 1000)
    t = np.clip((d - 20) / 110.0, 0, 1)
    t = np.minimum(t, 1 - on_road)
    mott = 0.5 + 0.5 * np.sin(x / 97.0 + np.cos(n / 131.0) * 2.0)
    g = grass * (1 - mott[..., None]) + grass2 * mott[..., None]
    dr = dirt * (1 - mott[..., None] * 0.5) + dirt2 * (mott[..., None] * 0.5)
    dark = np.where(n > GZ + 150, 0.72, 1.0)[..., None]          # the wood floor is in shade
    return (dr * (1 - t[..., None]) + g * t[..., None]) * dark


S.ground(height, colour, step=40.0, extent=(-4200, -3600, 4200, 6000))

trunk, leaf = S.mb(), S.mb()

# ---- the palisade and the gate arch: front piece 10 (a character north of it is drawn behind it)
gate = S.mb("vc", 10)
B.post_row(gate, [(-3400, GZ + 40), (-1800, GZ), (-340, GZ)], R, height=560, radius=40, spacing=105)
B.post_row(gate, [(340, GZ), (1800, GZ + 20), (3400, GZ + 60)], R, height=560, radius=40, spacing=105)
for sx in (-260, 260):                                             # the arch's two posts
    B.cylinder(gate, (sx, GZ, -30), 62, 960, pick(R, PAL["wood_dark"]), segs=10)
B.tube(gate, [(-400, GZ, 880), (0, GZ, 920), (400, GZ, 880)], 46, pick(R, PAL["wood"]), sides=8)   # crossbeam
B.cone(gate, (0, GZ, 930), 300, 380, pick(R, PAL["roof_hat"]), segs=14, tip_offset=(60, -40))    # its hat roof
B.lathe(gate, [(360, -30), (300, 30)], (0, GZ, 930), pick(R, PAL["roof_hat"]), segs=14, close_top=False)  # the brim
B.tube(gate, [(0, GZ, 880), (0, GZ, 760)], 6, pick(R, PAL["metal"]), sides=4)                  # lantern chain
B.box(S.mb("glow", 10), (0, GZ, 640), (80, 80, 120), hexc("#ffb648"))
S.point("GateLantern", (0, GZ - 60, 650), power=260.0)

# ---- the gatekeeper's hut (right) and its notice board
hut = (1450, -720, 0)
B.hut((S.mb(), S.mb(), S.mb(), S.mb("glow")), hut, 420, 640, R, door_dir_deg=180, tip_lean=(120, 60))
S.point("HutWindow", (1000, -900, 380), colour=(1.0, 0.72, 0.35), power=80.0)
for dx in (-110, 110):
    B.tube(S.mb(), [(890, -1450 + dx, -20), (890, -1450 + dx, 560)], 22, pick(R, PAL["wood_dark"]), sides=6)
B.box(S.mb(), (890, -1450, 300), (40, 320, 220), pick(R, PAL["wood_pale"]))
B.box(S.mb(), (870, -1450, 330), (10, 260, 150), hexc("#e0d6bc"))           # the posted notice

# ---- the village behind the camera: the corner of a hut (left) and a lantern post (right) by the lane
B.hut((S.mb(), S.mb(), S.mb(), S.mb("glow")), (-1650, -2300, 0), 520, 700, R, door_dir_deg=0, windows=1, tip_lean=(-90, 40))
B.lantern((S.mb(), S.mb("glow")), (420, -2250, 0), R)
S.point("LaneLantern", (490, -2250, 540), power=220.0)
B.rail_fence(S.mb(), [(330, -2650), (380, -2150), (880, -1980)], R)

# ---- the yard: trough, woodpile and stump, barrels (front piece 11)
B.box(S.mb(), (-620, -1050, 0), (300, 160, 130), pick(R, PAL["stone"]))
B.box(S.mb("vc_gloss"), (-620, -1050, 118), (250, 110, 8), hexc("#3a5a62"))
B.woodpile(S.mb(), (-1000, -520, 0), R, length=380)
B.cylinder(S.mb(), (-560, -420, 0), 90, 110, pick(R, PAL["wood"]), segs=10)
barrels = S.mb("vc", 11)
for (bx, bn) in ((520, -1900), (640, -1860), (580, -1780)):
    B.barrel(barrels, (bx, bn, 0), R)
B.crate(barrels, (470, -1790, 0), R, s=120, yaw=12)

# ---- trees: deciduous on the banks either side, a dark pine wood beyond the palisade
for (x, n) in S.scatter(26, (-4000, -3200, -1000, 250), min_dist=350, spacing=420):
    B.tree((trunk, leaf), S.on_ground(x, n), R.uniform(900, 1400), R.uniform(260, 380), R)
for (x, n) in S.scatter(22, (950, -3200, 4000, 250), min_dist=350, spacing=420):
    if math.hypot(x - hut[0], n - hut[1]) < 650 or (800 < x < 1000 and -1700 < n < -1200):
        continue
    B.tree((trunk, leaf), S.on_ground(x, n), R.uniform(900, 1400), R.uniform(260, 380), R)
def near_road(x, n, r):
    return min(math.hypot(x - p[0], n - p[1]) for p in ROAD) < r


for (x, n) in S.scatter(150, (-4200, GZ + 250, 4200, 6000), min_dist=230, spacing=260):
    if near_road(x, n, 420):
        continue
    B.pine((trunk, S.mb()), S.on_ground(x, n), R.uniform(1500, 2400), R.uniform(240, 340), R)
for (x, n) in S.scatter(30, (-3000, -2000, 3000, GZ - 60), min_dist=220, max_dist=800, spacing=220):
    B.blob(S.mb(), S.on_ground(x, n, 40), (R.uniform(90, 160),) * 2 + (R.uniform(60, 100),), pick(R, PAL["leaf"]), R)

S.sun()
S.render()

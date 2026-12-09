"""HG_FLAGSTAIR (31704) -- the Flag Stair, blocked out in Blender on the field's exact camera ("ext", pitch 28).

    blender -b -P studies/aerie-campaign/blockout/scenes/flagstair.py -- [--spp 32] [--res 100]

(run.py does this with the right steps around it). Reads out/flagstair/cam.json and out/flagstair/plan.npz.

What is here:
  - the ground from the plan's floor heights (bl_block Stage.ground): the top terrace at 700, the middle at 330, the
    path at 0, each wall standing in the middle of its wall_line or a flight's side gap. The cliff rises behind and
    west of the terraces and east of the middle one; south of the path it falls away toward the Mist
  - dressed-stone facings on the two retaining walls, and the two flights' steps with low parapets
  - the arch (in the top terrace's back wall) to the Cloister, its stair climbing on into the rock
  - the flag post (front piece 10) on the middle terrace's front edge, and prayer-flag lines across the whole picture
  - a fog net on the bank east of the middle terrace; wind-bent pines; a pine on the cliff edge (front piece 11)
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

S = B.Stage("flagstair")
R = S.rng
TOP, MID = 700.0, 330.0
ARCH = (-800.0, 1350.0)
UPPER = ((-500.0, 200.0), (-500.0, 800.0), MID, TOP)
LOWER = ((100.0, -350.0), (100.0, -950.0), MID, 0.0)
FLAGPOST = (-600.0, -600.0)
EDGE_PINE = (-970.0, -1580.0)


# ---- the land: heights are measured from the nearest floor (Stage.ground on a plan with heights)
def front(x, n):
    """South and west of the path: the cliff edge, then the drop."""
    return (n < -2250) | ((x < -950) & (n < -1350)) | ((n < -1400) & (n < -1400 - 1.12 * (x + 1000) - 150))


def height(d, x, n):
    drop = -2600 * np.clip((d - 150) / 500.0, 0, 1) ** 0.6
    cliff = 2600 * np.clip((d - 60) / 700.0, 0, 1) ** 0.8 + 120 * np.sin(x / 210.0) * np.cos(n / 170.0) * np.clip((d - 200) / 300, 0, 1)
    bank = 900 * np.clip((d - 60) / 900.0, 0, 1) ** 0.9
    behind = (n > 1100) | (x < -1050)
    return np.where(front(x, n), drop, np.where(behind, cliff, bank))


def colour(d, x, n):
    flag, flag2 = hexc(PAL["stone"][0]), hexc(PAL["stone"][2])
    rock, rock2 = hexc(PAL["rock"][0]), hexc(PAL["rock"][2])
    grass = hexc(PAL["grass"][1])
    mott = (0.5 + 0.5 * np.sin(x / 83.0 + np.cos(n / 117.0) * 2.0))[..., None]
    c_floor = flag * (1 - mott) + flag2 * mott
    c_rock = rock * (1 - mott) + rock2 * mott
    t = np.clip((d - 15) / 80.0, 0, 1)[..., None]
    c = c_floor * (1 - t) + c_rock * t
    tuft = ((d > 50) & (d < 220) & (mott[..., 0] > 0.72))[..., None]
    return np.where(tuft, grass, c)


S.ground(height=height, colour=colour, step=30.0, extent=(-4000, -4200, 4000, 6000))

# ---- the Mist: wisps rising past the cliff edge, and its surface far below
for (x, n) in S.scatter(40, (-4000, -4200, 4000, -2300), min_dist=300, spacing=450):
    B.blob(S.mb(), (x, n, R.uniform(-1400, -300)), (R.uniform(300, 700), R.uniform(200, 500), R.uniform(80, 200)),
           pick(R, ["#dfe4e6", "#c9d1d5", "#e9ecec"]), R, lump=0.3)


def wall_face(a, b, lo, hi, thick=50.0):
    """Dressed stone along a line (x, n) a->b, from height lo to hi: a retaining wall's face, block by block."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = float(np.linalg.norm(b - a))
    yaw = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
    k = max(1, int(L // 160))
    for i in range(k):
        p = a + (b - a) * (i + 0.5) / k
        B.box(S.mb(), (p[0], p[1], lo - 20), (L / k * 0.97, thick, hi - lo + 20 + R.uniform(-8, 12)),
              pick(R, PAL["stone"]), yaw_deg=yaw)
        B.box(S.mb(), (p[0], p[1], hi), (L / k * 0.97, thick + 30, 26), pick(R, PAL["rock"]), yaw_deg=yaw)   # coping


# ---- the retaining walls (each in the middle of its wall_line), broken where a flight climbs through
wall_face((-1420, 500), (-690, 500), MID, TOP)
wall_face((-310, 500), (-130, 500), MID, TOP)
wall_face((-1120, -650), (-90, -650), 0.0, MID)
wall_face((290, -650), (370, -650), 0.0, MID)


def flight(a, b, h0, h1, hw=150.0, riser=55.0):
    """Steps cut in the rock: each tread's top at the floor's height at its middle, and a low parapet each side."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    run = b - a
    L = float(np.linalg.norm(run))
    yaw = math.degrees(math.atan2(run[1], run[0]))
    side = np.array([-run[1], run[0]]) / L
    k = max(2, int(math.ceil(abs(h1 - h0) / riser)))
    lo = min(h0, h1)
    for i in range(k):
        t = (i + 0.5) / k
        p = a + run * t
        top = h0 + (h1 - h0) * t
        B.box(S.mb(), (p[0], p[1], lo - 30), (L / k * 1.02, 2 * hw + 10, top - lo + 30), pick(R, PAL["stone"]), yaw_deg=yaw)
    for s in (-1, 1):
        for i in range(k):
            t = (i + 0.5) / k
            p = a + run * t + side * s * (hw + 20)
            top = h0 + (h1 - h0) * t
            B.box(S.mb(), (p[0], p[1], lo - 30), (L / k * 1.02, 40, top - lo + 30 + 90), pick(R, PAL["rock"]), yaw_deg=yaw)


flight(*UPPER)
flight(*LOWER)

# ---- the arch to the Cloister, in the top terrace's back wall; its stair climbs on into the rock
ax, an = ARCH
for sx in (-200, 200):
    B.box(S.mb(), (ax + sx, an, TOP), (110, 140, 640), pick(R, PAL["stone"]))
B.box(S.mb(), (ax, an, TOP + 640), (540, 160, 110), pick(R, PAL["stone"]))
B.cone(S.mb(), (ax, an, TOP + 750), 120, 140, pick(R, PAL["roof_hat"]), segs=4)
B.box(S.mb("glow"), (ax, an - 70, TOP + 560), (40, 20, 60), hexc("#ffcf80"))
for k in range(12):
    B.box(S.mb(), (ax, an + 150 + k * 110, TOP - 10 + k * 115), (300, 120, 125), pick(R, PAL["stone"]))

# ---- the flag post (front piece 10), and prayer-flag lines across the whole picture
post = S.mb("vc", 10)
fx, fn = FLAGPOST
B.tube(post, [(fx, fn, MID - 20), (fx, fn, MID + 1100)], 22, pick(R, PAL["wood_dark"]), sides=8)
B.cone(post, (fx, fn, MID + 1100), 40, 70, pick(R, PAL["metal"]), segs=6)
FLAG_COLS = PAL["cloth_red"] + PAL["cloth_blue"] + ["#d8c070", "#e8e4d8", "#7da36a"]


def flag_line(a, b, sag, mb=None):
    mb = mb or S.mb()
    pts = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t - sag * math.sin(math.pi * t))
           for t in np.linspace(0, 1, 13)]
    B.tube(mb, pts, 3, pick(R, PAL["wood_pale"]), sides=3)
    for p in pts[1:-1]:
        B.box(mb, (p[0], p[1], p[2] - 85), (70, 6, 85), pick(R, FLAG_COLS), yaw_deg=R.uniform(-20, 20))


flag_line((fx, fn, MID + 1080), (-1500, 300, TOP + 900), 160)           # post -> the cliff behind the top terrace
flag_line((fx, fn, MID + 1040), (900, 200, 1500), 220)                  # post -> the bank to the east
flag_line((fx, fn, MID + 1000), (800, -1900, 700), 260)                 # post -> a pole at the path's far end
flag_line((-1900, 900, TOP + 1300), (1200, 1400, 2300), 300)            # high across the cliff, over the arch
flag_line((-1600, -1200, 900), (-300, 1100, TOP + 700), 200)            # up the west side
B.tube(S.mb(), [(800, -1900, -20), (800, -1900, 720)], 18, pick(R, PAL["wood_dark"]), sides=6)

# ---- a fog net on the bank east of the middle terrace
for sx in (0, 520):
    base = S.on_ground(650 + sx, 250)
    B.tube(S.mb(), [base, (base[0], base[1], base[2] + 700)], 16, pick(R, PAL["wood_dark"]), sides=6)
nb = S.on_ground(650, 250)
B.box(S.mb(), (910, 250, nb[2] + 220), (520, 6, 460), hexc("#c8c8bc"))

# ---- pines: wind-bent on the banks and the cliff; one on the path's cliff edge (front piece 11)
for (x, n) in S.scatter(22, (-2600, -1200, 2600, 3500), min_dist=200, spacing=360):
    base = S.on_ground(x, n)
    if base[2] < 200 or (x > -150 and n > 700):
        continue
    B.pine((S.mb(), S.mb()), base, R.uniform(650, 1000), R.uniform(150, 230), R)
edge = S.mb("vc", 11)
B.pine((edge, edge), S.on_ground(*EDGE_PINE), 760, 170, R)
for (x, n) in ((700, -1250), (-300, -2250), (-1000, 400), (250, 300)):
    r = R.uniform(80, 150)
    B.rock(S.mb(), S.on_ground(x, n), (r, r * 0.9, r * 0.7), pick(R, PAL["rock"]), R)

S.point("ArchLamp", (ax, an - 110, TOP + 560), power=120.0)
S.sun(direction=(0.55, 0.30, -0.78), energy=7.0, colour=(1.0, 0.92, 0.82), sky="#b7c3cb", sky_strength=0.7)
S.render()

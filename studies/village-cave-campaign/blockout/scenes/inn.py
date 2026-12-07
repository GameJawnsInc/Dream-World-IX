"""HM_INN (31603) -- the Lantern Inn, blocked out in Blender on the field's exact camera.

    blender -b -P studies/village-cave-campaign/blockout/scenes/inn.py -- [--spp 32] [--res 100]

(run.py does this with the right steps around it). Reads out/inn/cam.json and out/inn/plan.npz.

A cut-away round room, staged the way studies/field-painting/vivi-house/bl_room.py stages Vivi's: the
front of the wall is sawn down to a low stub so the camera sees in over it, and the front of the roof is
missing -- missing to the CAMERA only. The whole front wall and roof are still there for the light
(objects the camera does not see but the sun does), with the door cut in the wall, so daylight comes into
the room in the shape of the door. One soft fill under the roof stands in for the shaded sky; the inn
burns oil, so the hearth and two hanging lanterns are warm point lights.

What is here, round the wall from the door (all positions in the plan's room coordinates, plans/inn.py):
  - south: the door (posts sawn off with the wall, front piece 10) and a doorstep out to the square
  - east: the item shop stall -- shelves of wares under a striped awning, a counter (front pieces 14 south of the
    shopkeeper's bearing, 16 north of it: the plan's SHOP_SPLIT says why)
  - back-right: the staircase climbing the wall to a landing and a door into the hat roof; barrels under it
  - back-left: the curved inn counter (front piece 11), shelves and oil casks behind the innkeeper
  - west: the stone hearth and its chimney (the notice of rooms hangs on the landing post)
  - mid-floor: two round tables with stools (front pieces 12 near, 13 far), a rug, and the beam across the
    roof with two hanging lanterns (front piece 15)
"""
import math
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bl_block as B  # noqa: E402
from bl_block import PAL, hexc, pick  # noqa: E402

S = B.Stage("inn")
RNG = S.rng
R = S.room.plan()                         # the plan module: its constants place everything below
RF, WH, ZC = R.RF, R.WALL_H, R.ZC
DH = R.DOOR_HALF
PIECE = {"front": 10, "counter": 11, "table_near": 12, "table_far": 13, "shop": 14, "hanging": 15, "shop_n": 16}
BACK0, BACK1 = math.radians(-4.0), math.radians(184.0)    # the arc of wall and roof the camera sees

WOOD_FLOOR = ["#b98363", "#a87456", "#c4906c", "#9c6a4e", "#b07a5a", "#cc9a76", "#a47052"]
WOOD_IN = ["#a8704f", "#b57c58", "#9a6646", "#c08a62", "#8f5e42", "#b0764e"]
THATCH = "#3a2a24"
WARES = ["#b8483a", "#3f6a8a", "#d8b45a", "#5a8a5a", "#c97a3a", "#7a4a7a", "#e2d4bc", "#6a8a8a"]


def Wp(x, n, h=0.0):
    """Room coordinates (east, north, up) -> world (east, north, up)."""
    return (float(x), float(n) + ZC, float(h))


def Wa(pts):
    p = np.asarray(pts, float).copy()
    p[..., 1] += ZC
    return p


def polar(deg, r, c=(0.0, 0.0)):
    a = math.radians(deg)
    return (c[0] + r * math.cos(a), c[1] + r * math.sin(a))


def from_south(th):
    """How far round the wall an angle (radians, from east) is from the door: 0 at the door, pi at the back."""
    return np.abs(np.angle(np.exp(1j * (np.asarray(th, float) + math.pi / 2))))


def wall_height(th):
    """The sawn edge of the cut-away: a low stub across the front, climbing at the sides to the full wall."""
    th = np.asarray(th, float)
    a = from_south(th)
    rag = 0.5 + 0.5 * np.sin(th * 11.0 + 2.0 * np.cos(th * 7.3))
    stub = 105.0 + 55.0 * rag
    t = np.clip((a - 1.0) / 0.5, 0, 1)
    ramp = 150.0 + (WH - 150.0) * t ** 1.5 + 70.0 * (rag - 0.5) * (t < 1)
    return np.where(a < 1.0, stub, np.minimum(ramp, WH + 12.0))


# --------------------------------------------------------------------------- the land outside, under the floor
def height(d, x, n):
    r = np.hypot(x, n - ZC)
    outside = np.clip((d - 150) / 1400.0, 0, 1) * 140 + 25 * np.sin(x / 290.0) * np.cos(n / 330.0) * np.clip((d - 200) / 300, 0, 1)
    return np.where(r < RF + 70, -30.0, outside)


def colour(d, x, n):
    r = np.hypot(x, n - ZC)
    dirt, dirt2 = hexc(PAL["dirt"][0]), hexc(PAL["dirt"][2])
    grass, grass2 = hexc(PAL["grass"][0]), hexc(PAL["grass"][2])
    mott = (0.5 + 0.5 * np.sin(x / 97.0 + np.cos(n / 131.0) * 2.0))[..., None]
    g = grass * (1 - mott) + grass2 * mott
    dr = dirt * (1 - mott * 0.5) + dirt2 * (mott * 0.5)
    # the path from the door out into the square: dirt, widening to the south
    w = 260 + np.clip(-(n - ZC) - RF, 0, None) * 0.5
    on_path = np.clip(1 - (np.abs(x) - w) / 90.0, 0, 1) * ((n - ZC) < -RF + 40)
    near_wall = np.clip(1 - (r - RF - 60) / 160.0, 0, 1) * 0.6          # trodden dirt round the wall's foot
    t = np.clip(np.maximum(on_path, near_wall), 0, 1)[..., None]
    out = dr * t + g * (1 - t)
    return np.where((r < RF + 40)[..., None], hexc("#1c1614"), out)


S.ground(height, colour, step=40.0, extent=(-4200, -4200, 4200, 3600))

# --------------------------------------------------------------------------- the floor
f = S.mb()
w = 112.0
for n in np.arange(-RF + w / 2 - 20, RF, w):
    half = math.sqrt(max((RF + 14) ** 2 - n ** 2, 0.0))
    if half < 60:
        continue
    x = -half
    while x < half - 30:
        ln = min(RNG.uniform(430, 940), half - x)
        B.box(f, Wp(x + ln / 2, n, -16), (ln - 5, w - 5, 20), pick(RNG, WOOD_FLOOR, 1, 0.07))
        x += ln
B.lathe(S.mb(), [(0.5, -24), (RF + 60, -24)], Wp(0, 0), hexc("#1c1614"), segs=48)       # nothing shows through
# the doorstep: worn boards out over the dirt, and the sill under the door (with the front wall)
B.box(f, Wp(0, -RF - 70), (2 * DH + 70, 150, 6), hexc("#c49a78"))
B.box(f, Wp(0, -RF - 230), (2 * DH + 30, 150, 4), hexc("#b48a68"))
B.box(S.mb("vc", PIECE["front"]), Wp(0, -RF + 6, 0), (2 * DH + 10, 44, 22), hexc("#7a5238"))
# the rug in the middle of the room
B.lathe(S.mb(), [(330, 6), (300, 8), (0.5, 8)], Wp(10, -330), hexc("#a8483a"), segs=32)
B.lathe(S.mb(), [(250, 9), (0.5, 9)], Wp(10, -330), hexc("#d8b45a"), segs=32)
B.lathe(S.mb(), [(170, 10), (0.5, 10)], Wp(10, -330), hexc("#3f6a8a"), segs=32)

# --------------------------------------------------------------------------- the wall: staves, sawn at the front
n_st = 72
th = (np.arange(n_st) + 0.5) * 2 * math.pi / n_st - math.pi / 2
a = from_south(th)
keep = a > math.asin((DH + 14) / RF)
th, a = th[keep], a[keep]
hh = wall_height(th) + RNG.uniform(-8, 8, len(th))
for t_, a_, h_ in zip(th, a, hh):
    piece = PIECE["front"] if a_ < math.pi / 2 else 0
    col = pick(RNG, PAL["wood_dark"] if a_ < 1.2 else WOOD_IN, 1, 0.08)
    c = polar(math.degrees(t_), RF + 22)
    B.box(S.mb("vc", piece), Wp(c[0], c[1], -20), (2 * math.pi * (RF + 22) / n_st * RNG.uniform(0.9, 0.985), 44, h_ + 20), col,
          yaw_deg=math.degrees(t_) + 90)
ring = np.linspace(BACK0, BACK1, 60)
B.tube(S.mb(), Wa([(math.cos(t) * (RF + 12), math.sin(t) * (RF + 12), WH + 6) for t in ring]), 30, hexc("#6a4632"), sides=7)
B.tube(S.mb(), Wa([(math.cos(t) * (RF - 6), math.sin(t) * (RF - 6), 420) for t in ring[2:-2]]), 18, hexc("#b89858"), sides=6)
fr = S.mb("vc", PIECE["front"])
for sx, ph in ((-1, 320.0), (1, 220.0)):                         # the door posts, sawn off with the wall
    B.tube(fr, Wa([(sx * (DH + 26), -RF + 4, -10), (sx * (DH + 28), -RF + 4, ph)]), 36, hexc("#6a4632"), sides=8)

# --------------------------------------------------------------------------- the roof: the back half of a mage hat
prof = [(RF + 70, WH - 20), (RF * 0.82, 1150.0), (RF * 0.55, 1600.0), (RF * 0.3, 2100.0), (60.0, 2700.0)]
B.lathe(S.mb(), prof, Wp(0, 0), hexc(THATCH), segs=40, arc=(BACK0, BACK1), close_top=False)
pr = np.array(prof)
for t in np.linspace(BACK0 + 0.05, BACK1 - 0.05, 13):             # rafters
    pts = [(math.cos(t) * (r - 34), math.sin(t) * (r - 34), h) for r, h in pr[:4]]
    B.tube(S.mb(), Wa(pts), [30, 26, 22, 18],
           pick(RNG, PAL["wood_dark"]), sides=6)

# --------------------------------------------------------------------------- the light shell (seen by the light only)
sh = S.mb("vc", 0, camera=False)
ths = np.linspace(BACK1, BACK0 + 2 * math.pi, 150)               # the front arc, west round by south to east
hs = np.linspace(0, WH, 45)
v = np.array([[(math.cos(t) * (RF + 24), math.sin(t) * (RF + 24), h) for h in hs] for t in ths])
quads = []
for i in range(len(ths) - 1):
    tm = (ths[i] + ths[i + 1]) / 2
    x = (RF + 24) * math.cos(tm)
    south = math.sin(tm) < 0
    for j in range(len(hs) - 1):
        hm = (hs[j] + hs[j + 1]) / 2
        door = south and abs(x) < DH and hm < 430 + 160 * math.cos(min(abs(x) / DH, 1) * math.pi / 2)
        if not door:
            quads.append((i * len(hs) + j, (i + 1) * len(hs) + j, (i + 1) * len(hs) + j + 1, i * len(hs) + j + 1))
sh.add(Wa(v.reshape(-1, 3)), hexc("#3a2c26"), quads=quads)
shell_prof = [(RF + 150, WH - 44)] + prof
B.lathe(sh, shell_prof, Wp(0, 0), hexc(THATCH), segs=40, arc=(BACK1, BACK0 + 2 * math.pi), close_top=False)
B.lathe(sh, shell_prof[:2], Wp(0, 0), hexc(THATCH), segs=40, arc=(BACK0, BACK1), close_top=False)   # the brim round the back

# --------------------------------------------------------------------------- the inn counter (front piece 11)
cc = S.mb("vc", PIECE["counter"])
C, CR = R.COUNTER_C, R.COUNTER_R
t0, t1 = R.COUNTER_T
ts = np.linspace(t0, t1, 30)
seg = 2 * math.pi * CR * (ts[1] - ts[0]) / 360.0
for t in ts[:-1] + (ts[1] - ts[0]) / 2:
    p = polar(t, CR, C)
    B.box(cc, Wp(p[0], p[1], 0), (seg * 1.04, 2 * R.COUNTER_HALF, 240), pick(RNG, PAL["wood"], 1, 0.04), yaw_deg=t + 90)
    q = polar(t, CR + 10, C)
    B.box(cc, Wp(q[0], q[1], 240), (seg * 1.08, 2 * R.COUNTER_HALF + 40, 22), hexc("#d9a184"), yaw_deg=t + 90)
    k = polar(t, CR + R.COUNTER_HALF + 2, C)
    B.box(cc, Wp(k[0], k[1], 0), (seg * 1.04, 8, 30), hexc("#5a3a2c"), yaw_deg=t + 90)              # kick board
# on the counter: a ledger, a bell, a few oil cans and a lamp (unlit: the stone is gone)
for (t, kind) in ((-60, "book"), (-30, "bell"), (-8, "can"), (5, "can"), (-95, "can")):
    p = polar(t, CR + 5, C)
    if kind == "book":
        B.box(cc, Wp(p[0], p[1], 262), (120, 90, 18), hexc("#6a3a5a"), yaw_deg=t + 90)
    elif kind == "bell":
        B.lathe(cc, [(26, 0), (22, 30), (6, 46)], Wp(p[0], p[1], 262), hexc("#c9a85c"), segs=10)
    else:
        B.cylinder(cc, Wp(p[0], p[1], 262), 30, 70, pick(RNG, ["#5a6a6a", "#6a5a4a", "#4a5a52"]), segs=10)
        B.tube(cc, Wa([(p[0], p[1], 332), (p[0] + 20, p[1], 352)]), 7, hexc("#3a3a40"), sides=5)
# behind it: shelves on the wall with jars and cans, oil casks, a hanging key board
for k, hs_ in enumerate((260.0, 470.0, 680.0)):
    for t in np.linspace(118, 154, 8):
        p = polar(t, RF - 40)
        B.box(S.mb(), Wp(p[0], p[1], hs_), (2 * math.pi * (RF - 40) * 4.6 / 360, 80, 18), hexc("#7a5238"), yaw_deg=t + 90)
    for t in np.arange(119, 153, 3.4):
        if RNG.uniform() < 0.25:
            continue
        p = polar(t + RNG.uniform(-0.6, 0.6), RF - 45)
        r_ = RNG.uniform(18, 30)
        B.cylinder(S.mb(), Wp(p[0], p[1], hs_ + 18), r_, RNG.uniform(50, 110), pick(RNG, WARES + ["#5a6a6a"] * 3), segs=8)
for p in ((-840, 560), (-700, 900), (-930, 450)):
    B.barrel(S.mb(), Wp(p[0], p[1], 0), RNG, r=75, h=170)

# --------------------------------------------------------------------------- the staircase up the back-right wall
st = S.mb()
SA0, SA1, SH = 30.0, 102.0, 800.0                    # first tread, top tread, the landing's height
n_steps = 18
rm = (R.STAIR_IN + RF) / 2
for i in range(n_steps):
    t = SA0 + (SA1 - SA0) * (i + 0.5) / n_steps
    h = SH * (i + 1) / n_steps
    p = polar(t, rm)
    B.box(st, Wp(p[0], p[1], h - 40), (2 * math.pi * rm * (SA1 - SA0) / n_steps / 360 * 1.02, RF - R.STAIR_IN, 40),
          pick(RNG, PAL["wood_pale"], 1, 0.05), yaw_deg=t + 90)
for r_, rad in ((R.STAIR_IN + 20, 26), (RF - 20, 22)):          # the stringers under the treads
    pts = [(*polar(SA0 + (SA1 - SA0) * k / 12, r_), SH * k / 12 - 50) for k in range(13)]
    B.tube(st, Wa(pts), rad, hexc("#7a5238"), sides=6)
rail = []
for k in range(0, 13, 2):                                       # the rail on the inner edge
    t = SA0 + (SA1 - SA0) * k / 12
    h = SH * k / 12
    p = polar(t, R.STAIR_IN + 20)
    B.tube(st, Wa([(p[0], p[1], max(h - 60, -20)), (p[0], p[1], h + 300)]), 14, hexc("#6a4632"), sides=6)
    rail.append((p[0], p[1], h + 300))
B.tube(st, Wa(rail), 15, hexc("#8a5a40"), sides=6)
# the landing, its posts, the rail along it, and the door into the roof
for t in np.linspace(SA1, 121, 6)[:-1] + 1.9:
    p = polar(t, rm)
    B.box(st, Wp(p[0], p[1], SH - 40), (2 * math.pi * rm * 3.9 / 360, RF - R.STAIR_IN, 40), hexc("#c98a6c"), yaw_deg=t + 90)
for t in (104, 119):
    p = polar(t, R.STAIR_IN + 20)
    B.tube(st, Wa([(p[0], p[1], -20), (p[0], p[1], SH + 300)]), 22, hexc("#6a4632"), sides=6)
B.tube(st, Wa([(*polar(t, R.STAIR_IN + 20), SH + 300) for t in np.linspace(SA1, 120, 5)]), 15, hexc("#8a5a40"), sides=6)
dp = polar(112, RF + 10)
B.box(st, Wp(dp[0], dp[1], SH - 20), (360, 70, 620), hexc("#7a5238"), yaw_deg=112 + 90)              # the dormer frame
dq = polar(112, RF - 30)
B.box(st, Wp(dq[0], dq[1], SH), (220, 20, 420), hexc("#4c3228"), yaw_deg=112 + 90)                    # the door
B.box(S.mb("glow_soft"), Wp(*polar(112, RF - 42), SH + 470), (90, 8, 70), hexc("#ffcf5a"), yaw_deg=112 + 90)  # a lit transom
for t in (68, 78, 88, 96):                                       # barrels stored under the stair
    p = polar(t, rm + RNG.uniform(-20, 20))
    B.barrel(st, Wp(p[0], p[1], 0), RNG, r=72, h=165)
p = polar(60, rm)
B.crate(st, Wp(p[0], p[1], 0), RNG, s=140)

# --------------------------------------------------------------------------- the item shop on the east wall (front piece 14)
s0, s1 = R.SHOP


def shop_mb(t):
    """The stall's front piece for a bearing (degrees): south of the shopkeeper 14, north of him 16."""
    return S.mb("vc", PIECE["shop"] if t <= R.SHOP_SPLIT else PIECE["shop_n"])



for k, hs_ in enumerate((120.0, 330.0, 540.0, 720.0)):           # shelves on the full-height part of the wall
    for t in np.linspace(-4, 24, 6):
        p = polar(t, RF - 45)
        B.box(S.mb(), Wp(p[0], p[1], hs_), (2 * math.pi * (RF - 45) * 5.8 / 360, 90, 18), hexc("#7a5238"), yaw_deg=t + 90)
    if k < 3:
        for t in np.arange(-3, 24, 2.6):
            p = polar(t + RNG.uniform(-0.4, 0.4), RF - 50)
            if RNG.uniform() < 0.5:
                B.cylinder(S.mb(), Wp(p[0], p[1], hs_ + 18), RNG.uniform(18, 26), RNG.uniform(50, 90), pick(RNG, WARES), segs=8)
            else:
                B.box(S.mb(), Wp(p[0], p[1], hs_ + 18), (55, 45, RNG.uniform(50, 90)), pick(RNG, WARES), yaw_deg=t + 90)
for t in np.linspace(s0 + 2, s1 - 2, 14)[:-1] + (s1 - s0 - 4) / 26:  # the counter
    p = polar(t, R.SHOP_IN + 45)
    segw = 2 * math.pi * (R.SHOP_IN + 45) * (s1 - s0 - 4) / 13 / 360
    B.box(shop_mb(t), Wp(p[0], p[1], 0), (segw * 1.04, 70, 230), pick(RNG, PAL["wood"], 1, 0.04), yaw_deg=t + 90)
    q = polar(t, R.SHOP_IN + 40)
    B.box(shop_mb(t), Wp(q[0], q[1], 230), (segw * 1.08, 100, 18), hexc("#d9a184"), yaw_deg=t + 90)
for t in (-12, -2, 8, 17):                                       # wares out on the counter
    p = polar(t, R.SHOP_IN + 40)
    B.cylinder(shop_mb(t), Wp(p[0], p[1], 248), 24, 60, pick(RNG, WARES), segs=8)
    B.box(shop_mb(t + 3), Wp(*polar(t + 3, R.SHOP_IN + 40), 248), (60, 50, 40), pick(RNG, WARES), yaw_deg=t + 90)
for t in (s0 + 1.5, s1 - 1.5):                                   # the stall's front posts and the awning
    p = polar(t, R.SHOP_IN + 15)
    B.tube(shop_mb(t), Wa([(p[0], p[1], -10), (p[0], p[1], 860)]), 22, hexc("#6a4632"), sides=6)
for i, t in enumerate(np.linspace(s0 + 1, s1 - 1, 11)[:-1] + (s1 - s0 - 2) / 20):
    p_in, p_out = polar(t, RF - 30), polar(t, R.SHOP_IN - 30)
    mid = ((p_in[0] + p_out[0]) / 2, (p_in[1] + p_out[1]) / 2)
    stripe = hexc("#b8483a") if i % 2 else hexc("#e2d4bc")
    segw = 2 * math.pi * R.SHOP_IN * (s1 - s0 - 2) / 10 / 360
    sv = np.array([[*polar(t - (s1 - s0 - 2) / 20, RF - 30), 980], [*polar(t + (s1 - s0 - 2) / 20, RF - 30), 980],
                   [*polar(t + (s1 - s0 - 2) / 20, R.SHOP_IN - 40), 830], [*polar(t - (s1 - s0 - 2) / 20, R.SHOP_IN - 40), 830]])
    shop_mb(t).add(Wa(sv), stripe, quads=[(0, 1, 2, 3)])
    shop_mb(t).add(Wa(sv + np.array([0, 0, -6])), stripe * 0.6, quads=[(3, 2, 1, 0)])
# the stall's sign: a moogle-sized shield with a potion on it, on the south post
p = polar(s0 + 1.5, R.SHOP_IN - 10)
B.box(shop_mb(s0), Wp(p[0], p[1], 560), (14, 170, 150), hexc("#e3b094"), yaw_deg=s0)
B.cylinder(shop_mb(s0), Wp(p[0] - 10, p[1], 600), 26, 60, hexc("#3f6a8a"), segs=8)
# crates of stock by the low south end of the wall (the plan cuts the floor under them: CRATES)
for t, s_ in ((-30, 130), (-27, 100)):
    p = polar(t, RF - 120)
    B.crate(S.mb(), Wp(p[0], p[1], 0), RNG, s=s_)

# --------------------------------------------------------------------------- the hearth and chimney on the west wall
ha = R.HEARTH_A
hx, hn = R.HEARTH
face = ha - 180.0                                                 # the way the hearth faces: into the room
stone = S.mb()
B.lathe(stone, [(R.HEARTH_R - 10, 0), (R.HEARTH_R, 30), (R.HEARTH_R - 15, 45), (0.5, 45)], Wp(hx, hn), pick(RNG, PAL["stone"]),
        segs=24, arc=(math.radians(face - 92), math.radians(face + 92)))
fd = -20.0                                                        # the firebox turns toward the room and the camera
dv = np.array([math.cos(math.radians(fd)), math.sin(math.radians(fd))])
fb = np.array(polar(ha, RF - 90))                                 # set back into the wall: its front corners
FIREBOX_W, FIREBOX_D = 380.0, 240.0                               # stay inside the plan's HEARTH_R floor cut


def along(k):
    return fb + dv * k


B.box(stone, Wp(*fb, 40), (FIREBOX_W, FIREBOX_D, 500), pick(RNG, PAL["stone"]), yaw_deg=fd + 90)        # the firebox
B.box(stone, Wp(*along(20), 540), (FIREBOX_W + 60, FIREBOX_D + 40, 60), hexc("#857c74"), yaw_deg=fd + 90)  # the mantel
B.box(S.mb(), Wp(*along(121), 45), (250, 8, 260), hexc("#1a1210"), yaw_deg=fd + 90)                    # the opening
B.box(S.mb("glow"), Wp(*along(100), 50), (200, 40, 90), hexc("#ff8a3a"), yaw_deg=fd + 90)              # the embers
for k in range(3):
    lp = along(90) + np.array([-dv[1], dv[0]]) * (k - 1) * 60
    B.tube(S.mb(), Wa([(lp[0], lp[1], 70), (lp[0] + 30 * dv[0], lp[1] + 30 * dv[1], 100)]), 22, pick(RNG, PAL["bark"]), sides=6)
ch = polar(ha, RF - 40)
B.box(stone, Wp(ch[0], ch[1], 560), (230, 150, 1250), pick(RNG, PAL["stone"]), yaw_deg=ha + 90)         # the chimney
B.cylinder(S.mb(), Wp(*polar(ha + 14, RF - 140), 0), 100, 12, hexc("#6a4c3a"), segs=12)                 # a log basket
for k in range(4):
    lp = polar(ha + 14, RF - 140)
    B.tube(S.mb(), Wa([(lp[0] - 70, lp[1] - 40 + k * 26, 40 + (k % 2) * 40), (lp[0] + 70, lp[1] - 30 + k * 26, 40 + (k % 2) * 40)]),
           24, pick(RNG, PAL["bark"]), sides=6)

# --------------------------------------------------------------------------- the notice of rooms (on the landing's front post)
nb = polar(*R.NOTICE)
B.box(S.mb(), Wp(nb[0], nb[1] - 30, 260), (240, 16, 260), hexc("#7a5238"))
B.box(S.mb(), Wp(nb[0], nb[1] - 40, 280), (200, 4, 200), hexc("#efe6cf"))
for k in range(5):                                               # the rooms' keys on hooks under it
    B.box(S.mb(), Wp(nb[0] - 80 + k * 40, nb[1] - 40, 200), (18, 10, 40), hexc("#c9a85c"))

# --------------------------------------------------------------------------- the tables (front pieces 12, 13)
for name, (tx, tn) in R.TABLES.items():
    m = S.mb("vc", PIECE[name])
    B.lathe(m, [(70, 0), (46, 34), (38, 220), (76, 240)], Wp(tx, tn), hexc("#7a5238"), segs=12)
    B.lathe(m, [(135, 240), (145, 250), (145, 266), (0.5, 266)], Wp(tx, tn), pick(RNG, PAL["wood"], 1, 0.05), segs=24)
    for k, sa in enumerate((40, 140, 230, 320)):
        sx, sn = polar(sa + RNG.uniform(-12, 12), 210, (tx, tn))
        B.lathe(m, [(50, 150), (54, 160), (54, 176), (0.5, 176)], Wp(sx, sn), hexc("#b0764e"), segs=12)
        for la in (0.6, 2.7, 4.8):
            B.tube(m, Wa([(sx + math.cos(la) * 44, sn + math.sin(la) * 44, 0), (sx + math.cos(la) * 30, sn + math.sin(la) * 30, 156)]),
                   11, hexc("#7a5238"), sides=5)
    for k in range(3):                                           # mugs and a jug
        mx, mn = polar(RNG.uniform(0, 360), RNG.uniform(30, 90), (tx, tn))
        B.cylinder(m, Wp(mx, mn, 266), 22, 50, pick(RNG, ["#c9b58a", "#8a8a7a", "#a8583a"]), segs=8)
    B.lathe(m, [(30, 0), (44, 40), (40, 90), (20, 110), (26, 124)], Wp(tx + 20, tn - 20, 266), hexc("#b5653f"), segs=10)

# --------------------------------------------------------------------------- the beam and the hanging lanterns (front piece 15)
hp = S.mb("vc", PIECE["hanging"])
BN, BH = 100.0, 1200.0
bx = math.sqrt(max(np.interp(BH, pr[:, 1], pr[:, 0]) ** 2 - BN ** 2, 0)) + 40
B.tube(hp, Wa([(-bx, BN, BH), (0, BN, BH + 12), (bx, BN, BH)]), 32, hexc("#5a3a2c"), sides=8)
for lx in (-380.0, 380.0):
    B.tube(hp, Wa([(lx, BN, BH - 30), (lx, BN, 830)]), 6, hexc("#2c2c30"), sides=4)
    B.lathe(hp, [(10, 150), (58, 130), (66, 116)], Wp(lx, BN, 690), hexc("#3a3a40"), segs=8)          # the cap
    B.lathe(hp, [(58, 0), (62, 14), (44, 20)], Wp(lx, BN, 690), hexc("#3a3a40"), segs=8)              # the base
    B.lathe(S.mb("glow", PIECE["hanging"]), [(44, 20), (54, 66), (52, 118)], Wp(lx, BN, 690), hexc("#ffc060"), segs=8)
    S.point(f"Lantern{int(lx)}", Wp(lx, BN - 40, 740), colour=(1.0, 0.64, 0.3), power=420.0, radius=0.4)

# --------------------------------------------------------------------------- outside: the square's edge, bushes, the wood
rng = np.random.default_rng(88)
for i in range(46):                                              # bushes round the hut, none between camera and door
    ta = rng.uniform(0, 2 * math.pi)
    if from_south(ta) < 0.75:
        continue
    r_ = rng.uniform(RF + 220, RF + 900)
    x, n = math.cos(ta) * r_, math.sin(ta) * r_
    s_ = rng.uniform(140, 260)
    B.blob(S.mb(), S.on_ground(*Wp(x, n)[:2], s_ * 0.4), (s_ * 1.2, s_, s_ * 0.8), pick(rng, PAL["leaf"] + PAL["leaf_dark"]), rng)
for i in range(60):                                              # the dark wood behind and beside
    ta = rng.uniform(0, 2 * math.pi)
    if from_south(ta) < 1.0:
        continue
    r_ = rng.uniform(RF + 1100, RF + 2600)
    x, n = math.cos(ta) * r_, math.sin(ta) * r_
    B.pine((S.mb(), S.mb()), S.on_ground(*Wp(x, n)[:2]), rng.uniform(1900, 2800), rng.uniform(300, 420), rng)

# --------------------------------------------------------------------------- light
S.sun(direction=(0.38, 0.62, -0.62))       # the default's warm behind-left sun, a little lower and more
                                           # northward, so the door's daylight reaches in across the rug
S.area("Fill", Wp(0, -330, 1450), 500.0, colour=(0.86, 0.9, 1.0), power=650.0,
       aim=tuple(np.subtract(Wp(0, 250, 0), Wp(0, -330, 1450))))
fp = along(330)
S.point("Fire", Wp(fp[0], fp[1], 180), colour=(1.0, 0.48, 0.2), power=320.0, radius=0.5)
for ob in bpy.data.objects:
    if ob.type == "LIGHT" and ob.name == "Fill":
        ob.visible_camera = False
S.render()

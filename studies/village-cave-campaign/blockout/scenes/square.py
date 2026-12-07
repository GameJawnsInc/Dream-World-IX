"""HM_SQUARE (31600) -- Hollowmere Square, blocked out in Blender on the field's exact (wide) camera.

    blender -b -P studies/village-cave-campaign/blockout/scenes/square.py -- [--spp 32] [--res 100]

(run.py does this with the right steps around it). Reads out/square/cam.json and out/square/plan.npz.

What is here, south (bottom of the picture) to north (back):
  - the foreground: grass, flower beds and a low wattle fence (front piece 11) the plaza's front rim
    passes behind
  - the plaza: packed pink-tan earth, a ring of stone flags round the SHRINE in the middle (front piece
    10: a stepped round plinth, a short pillar and an EMPTY iron lantern-cage, cold), a hand water-pump
    (front piece 12), dark lantern posts on the rim (the south-east one is front piece 13)
  - the ring of round hat-roofed huts, doors shut: west, north, either side of the gate lane, east,
    south-east; a closed market stall on the east rim
  - back-left: the LANTERN INN, two storeys under a huge floppy hat, its sign hanging by the door, the
    only warm light in the square (its windows)
  - back-right: the lane to the North Gate, running away north between two huts into the trees
  - beyond: the forest hollow -- deciduous trees behind the huts, a dark pine wood rising further back
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bl_block as B  # noqa: E402
from bl_block import PAL, hexc, pick  # noqa: E402

S = B.Stage("square")
R = S.rng

# from plans/square.py
PCX, PCZ, PRX, PRZ = 0.0, -600.0, 1750.0, 1250.0
SHRINE = (0.0, -500.0)
INN = (-1650.0, 1300.0)          # the inn drum's centre; its door is on the south face, at z 600
INN_R = 700.0
GATE_END = (2100.0, 1450.0)
PUMP = (700.0, 380.0)


def on_ring(deg, out=0.0):
    a = math.radians(deg)
    return (PCX + (PRX + out) * math.cos(a), PCZ + (PRZ + out) * math.sin(a))


# the gate lane goes on past the walkmesh, north between the huts and up out of the hollow
GATE_ROAD = B.PL.smooth_path([(2080, 800), (2100, 1150), GATE_END, (2150, 2100), (2050, 2900), (2250, 4200)], 10)
# Pond Lane goes on west, off the picture
WEST_ROAD = B.PL.smooth_path([(-2050, -1180), (-2620, -1250), (-3400, -1300), (-4600, -1200)], 10)


def road_dist(x, n, path):
    dd = np.full(np.shape(x), 1e9)
    for i in range(len(path) - 1):
        dd = np.minimum(dd, B.PL._point_seg_dist(x, n, path[i], path[i + 1]))
    return dd


# ---- the land: the plaza and its ring flat; the hollow's banks rise beyond the huts
def height(d, x, n):
    roads = np.minimum(road_dist(x, n, GATE_ROAD), road_dist(x, n, WEST_ROAD))
    flat_road = np.clip((roads - 250) / 500.0, 0, 1)            # the roads climb gently, not as banks
    bank = np.clip((d - 700) / 1900.0, 0, 1) ** 1.3 * 650
    noise = 40 * np.sin(x / 330.0) * np.cos(n / 290.0)
    return bank * (0.35 + 0.65 * flat_road) + noise * np.clip((d - 500) / 400, 0, 1)


def colour(d, x, n):
    dirt, dirt2 = hexc(PAL["dirt"][0]), hexc(PAL["dirt"][2])
    grass, grass2 = hexc(PAL["grass"][0]), hexc(PAL["grass"][2])
    stone, stone2 = hexc(PAL["stone"][1]), hexc(PAL["stone"][4])
    roads = np.minimum(road_dist(x, n, GATE_ROAD), road_dist(x, n, WEST_ROAD))
    on_road = np.clip(1 - (roads - 190) / 70, 0, 1)
    t = np.clip((d - 30) / 140.0, 0, 1)                          # dirt on the floor, grass beyond
    t = np.minimum(t, 1 - on_road)
    mott = 0.5 + 0.5 * np.sin(x / 97.0 + np.cos(n / 131.0) * 2.0)
    g = grass * (1 - mott[..., None]) + grass2 * mott[..., None]
    dr = dirt * (1 - mott[..., None] * 0.5) + dirt2 * (mott[..., None] * 0.5)
    c = dr * (1 - t[..., None]) + g * t[..., None]
    # the ring of stone flags round the shrine (350..560 from its centre), with joints
    rs = np.hypot(x - SHRINE[0], n - SHRINE[1])
    ring = ((rs > 340) & (rs < 560)).astype(float)
    ang = np.arctan2(n - SHRINE[1], x - SHRINE[0])
    joint = (np.abs(np.sin(ang * 14)) < 0.08) | (np.abs(rs - 455) < 6)
    st = np.where(joint[..., None], stone * 0.62, stone * (1 - mott[..., None] * 0.4) + stone2 * (mott[..., None] * 0.4))
    c = c * (1 - ring[..., None]) + st * ring[..., None]
    # the wood floor of the hollow, beyond the huts, sits in shade
    shade = 1.0 - 0.28 * np.clip((d - 1100) / 900.0, 0, 1)
    return c * shade[..., None]


S.ground(height, colour, step=45.0, extent=(-7600, -3600, 7600, 8200))


# ---- the village's buildings
def floppy_hat(mb, base, r, h, lean, droop, col, steps=12, sides=16):
    """The mage-hat crown: a cone that leans over and droops at the tip (a tube thinning to a point)."""
    x, n, z = base
    pts, rad = [], []
    for i in range(steps + 1):
        t = i / steps
        if t <= 0.72:
            s = t / 0.72
            up, f = h * 0.9 * s, 0.5 * s * s
        else:
            s = (t - 0.72) / 0.28
            up, f = h * 0.9 + h * 0.1 * math.sin(s * math.pi / 2) - droop * h * s * s, 0.5 + 0.5 * s
        pts.append((x + lean[0] * f, n + lean[1] * f, z + up))
        rad.append(r * (1 - t) ** 0.9 + 6)
    B.tube(mb, pts, rad, col, sides=sides)


FOOT = []                                   # (x, n, radius) footprints the trees keep clear of


def mage_hut(c, r, wall_h, door_deg, hat_h=None, lean=(0, 0), droop=0.12, glow=False, windows=2,
             pal_wall="wood", door=True):
    """A round board-walled hut under a brimmed, floppy mage-hat roof. ``door_deg`` is counter-clockwise
    from east seen from above (-90 = south, toward the camera). Doors are shut; only the inn's windows glow."""
    x, n = c
    z = 0.0
    hat_h = hat_h or r * 2.5
    FOOT.append((x, n, r * 1.4))
    B.lathe(S.mb(), [(r, -20), (r * 0.97, wall_h)], (x, n, z), pick(R, PAL[pal_wall]), segs=26, wobble=0.012,
            seed=int(R.integers(1e6)))
    # vertical board seams, darker, all round
    for k in range(18):
        a = 2 * math.pi * k / 18
        B.box(S.mb(), (x + math.cos(a) * (r + 2), n + math.sin(a) * (r + 2), z), (16, 8, wall_h - 30),
              pick(R, PAL["wood_dark"]), yaw_deg=math.degrees(a) + 90)
    roof = pick(R, PAL["roof_hat"])
    B.lathe(S.mb(), [(r * 1.38, wall_h - 50), (r * 1.15, wall_h + 10), (r * 0.97, wall_h + 60), (r * 0.86, wall_h + 90)],
            (x, n, z), roof, segs=26, wobble=0.035, seed=int(R.integers(1e6)), close_top=False)
    floppy_hat(S.mb(), (x, n, z + wall_h + 70), r * 0.88, hat_h, lean, droop, roof * 1.04)
    a = math.radians(door_deg)
    dx, dn = math.cos(a), math.sin(a)
    if door:
        B.box(S.mb(), (x + dx * (r + 6), n + dn * (r + 6), z), (220, 34, 340), pick(R, PAL["wood_dark"]),
              yaw_deg=door_deg + 90)
        B.box(S.mb(), (x + dx * (r + 10), n + dn * (r + 10), z + 340), (270, 40, 40), pick(R, PAL["wood"]),
              yaw_deg=door_deg + 90)                                             # the lintel
        B.box(S.mb(), (x + dx * (r + 70), n + dn * (r + 70), z - 20), (320, 130, 40), pick(R, PAL["stone"]),
              yaw_deg=door_deg + 90)                                             # the step
    for k in range(windows):
        wa = a + math.radians((55, -55, 120, -120)[k])
        wx, wn = math.cos(wa), math.sin(wa)
        p = (x + wx * (r + 4), n + wn * (r + 4), z + wall_h * 0.48)
        if glow:
            B.box(S.mb("glow"), p, (120, 22, 130), hexc("#ffcf5a"), yaw_deg=math.degrees(wa) + 90)
        else:
            B.box(S.mb(), p, (120, 22, 130), pick(R, PAL["wood_dark"]) * 0.7, yaw_deg=math.degrees(wa) + 90)
        # a flower box under every window
        fb = (x + wx * (r + 40), n + wn * (r + 40), z + wall_h * 0.48 - 70)
        B.box(S.mb(), fb, (170, 60, 50), pick(R, PAL["wood_pale"]), yaw_deg=math.degrees(wa) + 90)
        for j in range(3):
            off = (j - 1) * 50
            B.blob(S.mb(), (fb[0] - wn * off, fb[1] + wx * off, fb[2] + 60), (34, 34, 28),
                   pick(R, ["#d86a8a", "#e8c050", "#f0e0e8", "#c84a6a"]), R)


# the LANTERN INN: two storeys, a balcony ledge between them, a huge floppy hat, its sign, warm windows
ix, inn_n = INN
FOOT.append((ix, inn_n, INN_R * 1.45))
B.lathe(S.mb(), [(INN_R, -20), (INN_R * 0.98, 620)], (ix, inn_n, 0), pick(R, PAL["wood"]), segs=32, wobble=0.01, seed=3)
B.lathe(S.mb(), [(INN_R + 70, 600), (INN_R + 70, 660), (INN_R * 0.95, 680)], (ix, inn_n, 0), pick(R, PAL["wood_dark"]),
        segs=32, close_top=False)                                                  # the ledge between the storeys
B.lathe(S.mb(), [(INN_R * 0.95, 660), (INN_R * 0.93, 1250)], (ix, inn_n, 0), pick(R, PAL["plaster"]), segs=32,
        wobble=0.01, seed=4)
for k in range(24):
    a = 2 * math.pi * k / 24
    B.box(S.mb(), (ix + math.cos(a) * (INN_R + 3), inn_n + math.sin(a) * (INN_R + 3), 0), (18, 8, 600),
          pick(R, PAL["wood_dark"]), yaw_deg=math.degrees(a) + 90)
for k in range(12):                                                                # timber posts upstairs
    a = 2 * math.pi * k / 12 + 0.13
    B.box(S.mb(), (ix + math.cos(a) * (INN_R * 0.94 + 4), inn_n + math.sin(a) * (INN_R * 0.94 + 4), 670), (40, 12, 580),
          pick(R, PAL["wood"]), yaw_deg=math.degrees(a) + 90)
inn_roof = hexc("#4e4560")
B.lathe(S.mb(), [(INN_R * 1.42, 1180), (INN_R * 1.18, 1250), (INN_R * 0.95, 1310), (INN_R * 0.85, 1340)], (ix, inn_n, 0),
        inn_roof, segs=32, wobble=0.03, seed=5, close_top=False)
floppy_hat(S.mb(), (ix, inn_n, 1320), INN_R * 0.86, 2100, (-520, 260), 0.22, inn_roof * 1.05, steps=16, sides=20)
# the double door (south face), its lintel and step
B.box(S.mb(), (ix, inn_n - INN_R - 8, 0), (320, 36, 430), pick(R, PAL["wood_dark"]))
B.box(S.mb(), (ix, inn_n - INN_R - 6, 0), (8, 40, 430), hexc("#2a1c16"))
B.box(S.mb(), (ix, inn_n - INN_R - 14, 430), (400, 46, 50), pick(R, PAL["wood"]))
B.box(S.mb(), (ix, inn_n - INN_R - 70, -20), (440, 150, 40), pick(R, PAL["stone"]))
# windows: lower storey either side of the door, upper storey all across the front -- the warm light
for deg in (-90 + 38, -90 - 38, -90 + 80, -90 - 80):
    a = math.radians(deg)
    B.box(S.mb("glow"), (ix + math.cos(a) * (INN_R + 4), inn_n + math.sin(a) * (INN_R + 4), 250), (140, 22, 170),
          hexc("#ffcf5a"), yaw_deg=deg + 90)
for deg in (-90, -90 + 34, -90 - 34, -90 + 68, -90 - 68):
    a = math.radians(deg)
    B.box(S.mb("glow"), (ix + math.cos(a) * (INN_R * 0.94 + 4), inn_n + math.sin(a) * (INN_R * 0.94 + 4), 860),
          (130, 22, 180), hexc("#ffcf5a"), yaw_deg=deg + 90)
S.point("InnGlowL", (ix - 300, inn_n - INN_R - 160, 320), colour=(1.0, 0.72, 0.36), power=180.0)
S.point("InnGlowR", (ix + 300, inn_n - INN_R - 160, 320), colour=(1.0, 0.72, 0.36), power=180.0)
S.point("InnGlowUp", (ix, inn_n - INN_R - 160, 900), colour=(1.0, 0.72, 0.36), power=160.0)
# the hanging sign: a bracket off the wall east of the door, a board on two chains
sa = math.radians(-90 + 24)
sx, sn = ix + math.cos(sa) * INN_R, inn_n + math.sin(sa) * INN_R
B.tube(S.mb(), [(sx, sn, 760), (sx + 40, sn - 260, 760)], 14, pick(R, PAL["wood_dark"]), sides=6)
for dd in (-80, 80):
    B.tube(S.mb(), [(sx + 30, sn - 200 + dd * 0.3, 760), (sx + 30, sn - 200 + dd * 0.3, 650)], 5, pick(R, PAL["metal"]), sides=4)
B.box(S.mb(), (sx + 30, sn - 200, 480), (230, 34, 170), pick(R, PAL["wood_pale"]), yaw_deg=8)
B.box(S.mb("glow_soft"), (sx + 30, sn - 220, 520), (60, 8, 80), hexc("#ffb648"))   # a painted lantern on it
# barrels and a bench by the inn
for (bx, bn) in ((-2200, 650), (-2090, 610), (-2160, 520)):
    B.barrel(S.mb(), (bx, bn, 0), R)
B.box(S.mb(), (-1150, 640, 0), (360, 90, 150), pick(R, PAL["wood"]))

# the ring of huts (doors shut)
mage_hut((-2750, -250), 450, 640, -10, lean=(-160, 90), windows=2)              # west, between the inn and the lane
mage_hut((0, 1420), 480, 660, -90, lean=(140, 120), droop=0.16, windows=2)       # north, behind the shrine
mage_hut((1250, 1300), 360, 560, -60, lean=(-130, 80), windows=1)                # west of the gate lane
mage_hut((2950, 1050), 420, 600, 180, lean=(170, 100), windows=1)                # east of the gate lane
mage_hut((2900, -300), 480, 640, 175, lean=(180, 60), droop=0.18, windows=2)     # east
mage_hut((2450, -1750), 420, 600, 150, lean=(200, -60), windows=1, pal_wall="wood_pale")   # south-east

# ---- the shrine: front piece 10. A stepped round plinth, a short pillar, an EMPTY iron lantern-cage (cold)
sh = S.mb("vc", 10)
cx, cn = SHRINE
B.lathe(sh, [(350, -10), (350, 80), (330, 95), (275, 95), (275, 170), (210, 180), (210, 195)], (cx, cn, 0),
        pick(R, ["#b4aa9c"]), segs=40)
for k in range(16):                                                                  # the plinth's block joints
    a = 2 * math.pi * k / 16
    B.box(sh, (cx + math.cos(a) * 352, cn + math.sin(a) * 352, 0), (10, 6, 80), hexc("#7c746a"), yaw_deg=math.degrees(a) + 90)
B.cylinder(sh, (cx, cn, 195), 82, 330, pick(R, ["#9c9286"]), segs=14, r_top=70)    # the pillar
B.cylinder(sh, (cx, cn, 520), 110, 40, pick(R, ["#a89e92"]), segs=14)               # its cap
iron = hexc("#3a3a40")
B.cylinder(sh, (cx, cn, 560), 125, 22, iron, segs=16)                                # the cage's base ring
for k in range(8):                                                                    # its bars, bulging
    a = 2 * math.pi * k / 8
    B.tube(sh, [(cx + math.cos(a) * 112, cn + math.sin(a) * 112, 580), (cx + math.cos(a) * 140, cn + math.sin(a) * 140, 700),
                (cx + math.cos(a) * 112, cn + math.sin(a) * 112, 820)], 9, iron, sides=5)
B.cylinder(sh, (cx, cn, 815), 128, 18, iron, segs=16)                                # the top ring
B.cone(sh, (cx, cn, 830), 150, 190, hexc("#34343a"), segs=14, tip_offset=(45, -20))  # its little hat
B.blob(sh, (cx + 45, cn - 20, 1030), (22, 22, 22), iron, R)
B.cylinder(sh, (cx, cn, 580), 60, 14, hexc("#2a2a2e"), segs=12)                      # the empty seat of the stone

# ---- the hand water-pump: front piece 12
pm = S.mb("vc", 12)
px, pn = PUMP
B.lathe(pm, [(105, -10), (105, 60), (90, 70)], (px, pn, 0), pick(R, PAL["stone"]), segs=14)
B.box(pm, (px, pn + 10, 70), (90, 90, 330), pick(R, PAL["wood"]))
B.cylinder(pm, (px, pn + 10, 400), 60, 30, pick(R, PAL["metal"]), segs=10)
B.tube(pm, [(px, pn - 30, 300), (px, pn - 110, 290), (px, pn - 130, 250)], 16, pick(R, PAL["metal"]), sides=6)   # spout
B.tube(pm, [(px + 40, pn + 10, 400), (px + 120, pn + 20, 470), (px + 220, pn + 30, 450)], 12, pick(R, PAL["metal"]), sides=6)
B.lathe(pm, [(48, 0), (55, 90)], (px - 10, pn - 150, 0), pick(R, PAL["wood"]), segs=10)                         # bucket

# ---- dark lantern posts on the rim (the stone is gone: no light in them). The south-east one is piece 13.
for deg in (-35, 0, 60, 120, 180):
    x, n = on_ring(deg, 90)
    mbs = (S.mb("vc", 13), S.mb("vc", 13)) if deg == -35 else (S.mb(), S.mb())
    B.lantern(mbs, (x, n, 0), R, lit=False)

# ---- the closed market stall on the east rim: counter, shutters down, a striped awning
stx, stn = 2150.0, -900.0
FOOT.append((stx, stn, 600))
st = S.mb()
B.box(st, (stx, stn, 0), (300, 640, 280), pick(R, PAL["wood"]))
B.box(st, (stx - 150, stn, 280), (24, 640, 300), pick(R, PAL["wood_pale"]))           # shutters closed
for k in range(5):
    B.box(st, (stx - 166, stn - 256 + k * 128, 290), (8, 10, 280), pick(R, PAL["wood_dark"]))
for (dx, dn) in ((-150, -320), (-150, 320), (150, -320), (150, 320)):
    B.tube(st, [(stx + dx, stn + dn, 0), (stx + dx, stn + dn, 760 if dx > 0 else 640)], 18, pick(R, PAL["wood_dark"]), sides=6)
for k in range(7):                                                                        # the awning, sloping west
    n0, n1 = stn - 360 + k * 720 / 7, stn - 360 + (k + 1) * 720 / 7
    col = pick(R, PAL["cloth_red"]) if k % 2 == 0 else hexc("#e8dcc4")
    st.add([(stx + 190, n0, 780), (stx + 190, n1, 780), (stx - 260, n1, 600), (stx - 260, n0, 600)], col, quads=[(0, 1, 2, 3)])
for (bx, bn) in ((2420, -620), (2500, -720)):
    B.barrel(st, (bx, bn, 0), R)
B.crate(st, (2380, -1250, 0), R, s=140)
B.crate(st, (2430, -1180, 140), R, s=110)

# ---- a woodpile by the west hut, flower beds on the rim
B.woodpile(S.mb(), (-2600, -900, 0), R, length=380)
for deg in (25, 100, 140, 300, 330):
    x, n = on_ring(deg, 230)
    if S.dist_at(x, n) < 150:
        continue
    for j in range(5):
        B.blob(S.mb(), (x + R.uniform(-140, 140), n + R.uniform(-80, 80), 20), (60, 55, 45),
               pick(R, ["#d86a8a", "#e8c050", "#f0e0e8", "#9a5ab0"] if j % 2 else PAL["leaf"]), R)

# ---- the foreground: a low wattle fence the front rim of the plaza passes behind (front piece 11),
#      with a flower bed and bushes in front of it
fence = S.mb("vc", 11)
arc = [on_ring(d, 170) for d in np.linspace(214, 262, 9)]
B.post_row(fence, arc, R, height=260, radius=26, spacing=150, sharpen=False, pal="wood_dark")
for hh in (90, 170, 240):
    B.tube(fence, [(x, n, hh) for (x, n) in arc], 16, pick(R, PAL["wood"]), sides=6)
for (x, n) in [on_ring(d, 330) for d in np.linspace(216, 260, 8)]:
    B.blob(S.mb(), (x + R.uniform(-60, 60), n + R.uniform(-40, 40), 30), (R.uniform(110, 160), R.uniform(80, 110), 90),
           pick(R, PAL["leaf"]), R)
    B.blob(S.mb(), (x + R.uniform(-80, 80), n - 60, 50), (40, 40, 34), pick(R, ["#d86a8a", "#e8c050", "#f0e0e8"]), R)
for (x, n) in S.scatter(14, (-2600, -3400, 2600, -2050), min_dist=420, spacing=380):
    B.blob(S.mb(), S.on_ground(x, n, 30), (R.uniform(100, 170),) * 2 + (R.uniform(70, 110),), pick(R, PAL["leaf"]), R)


# ---- trees: deciduous just behind and between the huts, a dark pine wood rising round the hollow
def clear_of_huts(x, n, pad=150):
    return all(math.hypot(x - fx, n - fn) > fr + pad for (fx, fn, fr) in FOOT)


def near(path, x, n, r):
    return min(math.hypot(x - p[0], n - p[1]) for p in path) < r


MASK = S.npz["mask"]
MX0, MZ0, CELL = float(S.npz["x0"]), float(S.npz["z0"]), float(S.npz["cell"])


def hides_floor(x, n, r, up=2400.0):
    """Would something r wide standing at (x, n) be IN FRONT of walkable floor (floor north of it, in its
    band)? Then it could cover a character in the plate: keep such things out of the picture."""
    H, W = MASK.shape
    j0, j1 = int((x - r - 150 - MX0) / CELL), int((x + r + 150 - MX0) / CELL)
    i0, i1 = int((n - MZ0) / CELL), int((n + up - MZ0) / CELL)
    j0, j1, i0, i1 = max(j0, 0), min(j1, W), max(i0, 0), min(i1, H)
    return j1 > j0 and i1 > i0 and bool(MASK[i0:i1, j0:j1].any())


trunk, leaf = S.mb(), S.mb()
for (x, n) in S.scatter(60, (-5200, 200, 5200, 3200), min_dist=420, spacing=380):
    if not clear_of_huts(x, n) or near(GATE_ROAD, x, n, 380) or hides_floor(x, n, 400):
        continue
    B.tree((trunk, leaf), S.on_ground(x, n), R.uniform(1000, 1500), R.uniform(280, 400), R)
for (x, n) in S.scatter(40, (-5200, -2600, 5200, 200), min_dist=700, spacing=420):
    if not clear_of_huts(x, n) or near(WEST_ROAD, x, n, 380) or abs(x) < 2700 or hides_floor(x, n, 400):
        continue
    B.tree((trunk, leaf), S.on_ground(x, n), R.uniform(1000, 1500), R.uniform(280, 400), R)
for (x, n) in S.scatter(260, (-7600, 2400, 7600, 8200), min_dist=900, spacing=280):
    if near(GATE_ROAD, x, n, 400) or not clear_of_huts(x, n):
        continue
    B.pine((trunk, S.mb()), S.on_ground(x, n), R.uniform(1600, 2500), R.uniform(250, 360), R)
for (x, n) in S.scatter(40, (-3400, -400, 3400, 1500), min_dist=200, max_dist=600, spacing=260):
    if not clear_of_huts(x, n, 40) or near(GATE_ROAD, x, n, 300):
        continue
    B.blob(S.mb(), S.on_ground(x, n, 40), (R.uniform(90, 150),) * 2 + (R.uniform(60, 100),), pick(R, PAL["leaf"]), R)

S.sun()
S.render()

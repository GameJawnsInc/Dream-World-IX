"""HM_LANE (31601) -- Pond Lane, blocked out in Blender on the field's exact camera.

    blender -b -P studies/village-cave-campaign/blockout/scenes/lane.py -- [--spp 32] [--res 100]

(run.py does this with the right steps around it). Reads out/lane/cam.json and out/lane/plan.npz.

What is here, south (bottom of the picture) to north (back):
  - front-left: the pond, reed-fringed (tall reeds only where no walk lies behind them on screen), with the
    wooden jetty running out from the north bank; its two mooring posts at the end are front piece 12
  - front-right: low grass and bushes only (anything tall there would cover the lane); a dark lantern post
    stands by the second hut, where nothing walks behind it
  - mid: the lane along the pond's north bank, in from the east edge (the square), a fingerpost at the fork,
    a washing line on the green between the lane and the side path
  - right: the Herbalist's herb garden in a stick fence (its north fence, by the side path, is front piece 11),
    and the side path round it to a second, smaller hut at the back-right
  - back, centre-left: the ELDER'S HOUSE -- the biggest hut, a tall crooked hat roof whose brim rests on two
    porch posts with a dark lantern (roof + posts + lantern = front piece 10), a round window, door south
  - left: a fish-drying rack by the Elder's yard; trees all round, dark pines behind the village
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bl_block as B  # noqa: E402
from bl_block import PAL, hexc, pick  # noqa: E402

S = B.Stage("lane")
R = S.rng
plan = S.plan

K = S.room.plan()                         # the plan module: its shapes (pond, jetty, houses, garden) are reused here
PCX, PCZ = K.POND_C
PRX, PRZ = K.POND_R
JX, JZ0, JZ1, JHW = K.JETTY_X, K.JETTY_Z0, K.JETTY_Z1, K.JETTY_HW
EX, EZ = K.ELDER_C
GX0, GZ0, GX1, GZ1 = K.GARDEN
WATER = -50.0


def pond_e(x, n):
    """The pond's normalised radius: < 1 inside the water."""
    return np.sqrt(((x - PCX) / PRX) ** 2 + ((n - PCZ) / PRZ) ** 2)


# ---- the land: flat on the walk, banks rising behind and beside it, low in front, the pond sunk front-left
def height(d, x, n):
    e = pond_e(x, n)
    front = np.where(n < -1350, 0.3, 1.0)                        # keep the front low: the lane must show
    bank = np.clip((d - 60) / 900.0, 0, 1) ** 1.4 * 280 * front
    beyond = np.where(n > 1500, 80, 0) * np.clip((d - 60) / 300, 0, 1)   # the wood floor behind, a step up
    noise = 30 * np.sin(x / 310.0) * np.cos(n / 270.0) * np.clip((d - 100) / 300, 0, 1)
    land = (bank + beyond + noise) * np.clip((e - 1.0) / 0.18, 0, 1)    # flattens to the shore
    sunk = -170 * np.clip((1.0 - e) / 0.06, 0, 1)
    return np.where(e < 1.0, sunk, land)


def colour(d, x, n):
    dirt, dirt2 = hexc(PAL["dirt"][0]), hexc(PAL["dirt"][2])
    grass, grass2 = hexc(PAL["grass"][0]), hexc(PAL["grass"][2])
    mud, soil, wet = hexc("#6a5644"), hexc("#4e3a2e"), hexc("#2c4a52")
    t = np.clip((d - 20) / 110.0, 0, 1)
    mott = 0.5 + 0.5 * np.sin(x / 97.0 + np.cos(n / 131.0) * 2.0)
    g = grass * (1 - mott[..., None]) + grass2 * mott[..., None]
    dr = dirt * (1 - mott[..., None] * 0.5) + dirt2 * (mott[..., None] * 0.5)
    c = dr * (1 - t[..., None]) + g * t[..., None]
    e = pond_e(x, n)
    shore = np.clip(1 - (e - 1.0) / 0.07, 0, 1)                   # a muddy rim round the water
    c = c * (1 - shore[..., None]) + mud * shore[..., None]
    c = np.where((e < 1.0)[..., None], wet, c)                  # the jetty's causeway reads as water
    ing = (x > GX0 + 30) & (x < GX1 - 30) & (n > GZ0 + 30) & (n < GZ1 - 30)
    c = np.where(ing[..., None], soil * (0.9 + 0.2 * mott[..., None]), c)   # the garden's dug beds
    dark = np.where(n > 1500, 0.72, 1.0)[..., None]             # the wood floor is in shade
    return c * dark


S.ground(height, colour, step=40.0, extent=(-4600, -3800, 4600, 6500))

trunk, leaf = S.mb(), S.mb()
vc = S.mb()

# ---- the pond: water, reeds, a few lily pads
B.water(S.mb("water"), [(PCX + PRX * 1.02 * math.cos(t), PCZ + PRZ * 1.02 * math.sin(t))
                        for t in np.linspace(0, 2 * math.pi, 48, endpoint=False)], WATER)
reed = S.mb()
for k in range(70):
    t = R.uniform(0, 2 * math.pi)
    x, n = PCX + PRX * math.cos(t) * R.uniform(0.93, 1.0), PCZ + PRZ * math.sin(t) * R.uniform(0.93, 1.0)
    if abs(x - JX) < 330 and n > PCZ:                            # clear of the jetty
        continue
    north_shore = n > -1700 and x > -1350                        # a character on the lane stands behind these
    h = R.uniform(90, 150) if north_shore else R.uniform(220, 380)
    for _ in range(4):
        bx, bn = x + R.uniform(-60, 60), n + R.uniform(-40, 40)
        B.cone(reed, (bx, bn, WATER - 10), R.uniform(8, 14), h * R.uniform(0.7, 1.1),
               pick(R, ["#6f7a3c", "#7e8448", "#5d6a34", "#8a8450"]), segs=5,
               tip_offset=(R.uniform(-30, 30), R.uniform(-30, 30)))
for (x, n) in ((-1150, -2050), (-300, -1900), (-900, -2350), (-350, -2300), (-1250, -1800)):
    B.blob(vc, (x, n, WATER + 2), (70, 60, 4), pick(R, ["#4f7a44", "#5a8048"]), R, lump=0.1)

# ---- the jetty: planks over the causeway, support posts in the water, mooring posts at the end (piece 12)
B.bridge(S.mb(), (JX, JZ0 - 60), (JX, JZ1 - 40), 2 * JHW + 130, R, height=8)
for z in np.arange(JZ0 - 180, JZ1 - 30, -170):
    for sx in (-1, 1):
        B.cylinder(S.mb(), (JX + sx * (JHW + 75), z, WATER - 60), 22, 140, pick(R, PAL["wood_dark"]), segs=7)
jetty = S.mb("vc", 12)
for sx in (-1, 1):
    B.cylinder(jetty, (JX + sx * 115, JZ1 - 25, WATER - 40), 30, 380, pick(R, PAL["wood_dark"]), segs=8)
    B.tube(jetty, [(JX + sx * 115, JZ1 - 25, 250), (JX + sx * 80, JZ1 - 60, 150)], 10, hexc("#c8b48a"), sides=4)  # rope

# ---- the Elder's house: the biggest hut, a tall crooked hat. Roof, porch posts and lantern = piece 10.
porch = S.mb("vc", 10)
wall_h = 760
B.hut((S.mb(), porch, S.mb(), S.mb("glow_soft")), (EX, EZ, 0), K.ELDER_R, wall_h, R, door_dir_deg=-90,
      hat_h=1150, tip_lean=(-380, 150), door=False, windows=0)
B.box(S.mb(), (K.DOOR_X, EZ - K.ELDER_R - 4, 0), (300, 30, 440), pick(R, PAL["wood_dark"]))       # door frame
B.box(S.mb(), (K.DOOR_X, EZ - K.ELDER_R - 14, 0), (230, 20, 390), hexc("#3a2620"))                  # the door
B.box(S.mb(), (K.DOOR_X + 70, EZ - K.ELDER_R - 30, 190), (24, 20, 24), pick(R, PAL["metal"]))       # its handle
B.box(S.mb(), (K.DOOR_X, K.DOOR_Z - 50, -32), (360, 120, 40), pick(R, PAL["stone"]))                # the step
wa = math.radians(-58)                                                                              # round window
wx, wn = EX + (K.ELDER_R + 6) * math.cos(wa), EZ + (K.ELDER_R + 6) * math.sin(wa)
B.blob(S.mb(), (wx, wn + 6, 400), (120, 26, 120), pick(R, PAL["wood_dark"]), R, lump=0.02, segs=16)
B.blob(S.mb("glow_soft"), (wx, wn - 10, 400), (88, 22, 88), hexc("#6a5a40"), R, lump=0.02, segs=16)  # dim: no lamp
for sx in (-1, 1):                                                                                  # porch posts
    B.tube(porch, [(K.DOOR_X + sx * K.PORCH_DX, K.PORCH_Z, -20), (K.DOOR_X + sx * K.PORCH_DX * 0.97, K.PORCH_Z + 10, 700)],
           [40, 34], pick(R, PAL["wood_dark"]), sides=8)
B.tube(porch, [(K.DOOR_X - 300, K.PORCH_Z + 15, 690), (K.DOOR_X + 300, K.PORCH_Z + 15, 690)], 28, pick(R, PAL["wood"]), sides=6)
B.tube(porch, [(K.DOOR_X + 190, K.PORCH_Z + 15, 680), (K.DOOR_X + 190, K.PORCH_Z + 15, 560)], 5, pick(R, PAL["metal"]), sides=4)
B.box(porch, (K.DOOR_X + 190, K.PORCH_Z + 15, 440), (80, 80, 120), hexc("#3c3a3e"))                # the dark lantern
B.box(porch, (K.DOOR_X + 190, K.PORCH_Z + 15, 425), (90, 90, 18), pick(R, PAL["metal"]))

# ---- the second hut, back-right, its door to the side path's end (shut)
hx, hn = K.HUT2_C
door_deg = math.degrees(math.atan2(40 - hn, 1120 - hx))
B.hut((S.mb(), S.mb(), S.mb(), S.mb("glow_soft")), (hx, hn, 0), K.HUT2_R, 620, R, door_dir_deg=door_deg,
      windows=1, tip_lean=(160, 80))
S.point("Hut2Window", (hx - 380, hn - 300, 330), colour=(1.0, 0.72, 0.35), power=40.0)

# ---- the herb garden: dug beds in a stick fence, the gate gap facing the Herbalist (west); north fence = piece 11
fence = S.mb("vc", 11)
B.post_row(S.mb(), [(GX0, GZ0), (GX1, GZ0), (GX1, GZ1)], R, height=230, radius=13, spacing=62, pal="wood_pale")
B.post_row(fence, [(GX1, GZ1), (GX0, GZ1), (GX0, -600)], R, height=230, radius=13, spacing=62, pal="wood_pale")
B.post_row(S.mb(), [(GX0, -720), (GX0, GZ0)], R, height=230, radius=13, spacing=62, pal="wood_pale")
for pts, mb in (([(GX0, GZ0, 150), (GX1, GZ0, 150), (GX1, GZ1, 150)], S.mb()),
                ([(GX1, GZ1, 150), (GX0, GZ1, 150), (GX0, -600, 150)], fence),
                ([(GX0, -720, 150), (GX0, GZ0, 150)], S.mb())):
    B.tube(mb, pts, 9, pick(R, PAL["wood_pale"]), sides=5)
for z in np.arange(GZ0 + 90, GZ1 - 60, 115):
    for x in np.arange(GX0 + 80, GX1 - 50, 68):
        col = pick(R, PAL["leaf"] + ["#7a6a9a", "#b0a050", "#5f8a4a"])
        B.blob(vc, (x + R.uniform(-12, 12), z + R.uniform(-12, 12), 30), (44, 40, R.uniform(35, 60)), col, R)

# ---- the lane's furniture: a dark lantern post, the fingerpost at the fork, a washing line, the fish rack
B.lantern((S.mb(), S.mb()), (980, 260, 0), R, lit=False)               # by the second hut; nothing walks behind it
fp = (90, -845)                                    # in the corner of the fork, off both walks
B.tube(S.mb(), [(fp[0], fp[1], -20), (fp[0], fp[1], 520)], 22, pick(R, PAL["wood_dark"]), sides=6)
B.box(S.mb(), (fp[0] + 55, fp[1], 400), (120, 26, 70), pick(R, PAL["wood_pale"]), yaw_deg=10)     # -> the square
B.box(S.mb(), (fp[0] - 50, fp[1] + 20, 320), (120, 26, 70), pick(R, PAL["wood_pale"]), yaw_deg=160)  # -> the Elder
line_a, line_b = (0.0, -560.0), (300.0, -380.0)
for (x, n) in (line_a, line_b):
    B.tube(S.mb(), [(x, n, -20), (x, n, 440)], 16, pick(R, PAL["wood_dark"]), sides=6)
B.tube(S.mb(), [(line_a[0], line_a[1], 420), ((line_a[0] + line_b[0]) / 2, (line_a[1] + line_b[1]) / 2, 395),
                (line_b[0], line_b[1], 420)], 4, hexc("#d8d0c0"), sides=4)
for k, f in enumerate((0.18, 0.4, 0.62, 0.82)):
    x = line_a[0] + (line_b[0] - line_a[0]) * f
    n = line_a[1] + (line_b[1] - line_a[1]) * f
    cols = [PAL["cloth_red"], PAL["cloth_blue"], ["#e8dcc4"], ["#8a6a9a"]][k]
    B.box(S.mb(), (x, n, 400 - 150 - 20 * (k % 2)), (95, 8, 150 + 20 * (k % 2)), pick(R, cols), yaw_deg=31)
rk = (-1330.0, 120.0)                                              # the fish rack, west of the Elder's yard
for dx in (-170, 170):
    for dn in (-50, 50):
        B.tube(S.mb(), [(rk[0] + dx, rk[1] + dn * 2, -20), (rk[0] + dx, rk[1], 330)], 12, pick(R, PAL["wood_dark"]), sides=5)
B.tube(S.mb(), [(rk[0] - 210, rk[1], 320), (rk[0] + 210, rk[1], 320)], 11, pick(R, PAL["wood"]), sides=5)
for k in range(6):
    B.blob(S.mb(), (rk[0] - 140 + k * 56, rk[1], 250), (16, 9, 52), pick(R, ["#8a9aa0", "#7a8a94", "#9aa6a8"]), R, lump=0.1)

# ---- trees: none in front of the lane (they would cover it); round the sides and behind, dark pines at the back
houses = [((EX, EZ), 900.0), (K.HUT2_C, 760.0), (((GX0 + GX1) / 2, (GZ0 + GZ1) / 2), 420.0), (rk, 320.0),
          (((line_a[0] + line_b[0]) / 2, (line_a[1] + line_b[1]) / 2), 260.0)]


def clear(x, n):
    if pond_e(x, n) < 1.15:
        return False
    return all(math.hypot(x - c[0], n - c[1]) > r for c, r in houses)


for (x, n) in S.scatter(24, (-4200, -2600, -1250, 1500), min_dist=380, spacing=420):
    if clear(x, n) and (x < -1450 or n > -300):                 # clear of the yard's walkers on screen
        B.tree((trunk, leaf), S.on_ground(x, n), R.uniform(950, 1400), R.uniform(260, 380), R)
for (x, n) in S.scatter(22, (-1200, 300, 4200, 2000), min_dist=350, spacing=420):
    if clear(x, n) and (n > 1250 or x > 1950 or x < -1150 or (-100 < x < 950 and n > 150)):
        B.tree((trunk, leaf), S.on_ground(x, n), R.uniform(950, 1500), R.uniform(260, 380), R)
for (x, n) in S.scatter(14, (1700, -1000, 4200, 400), min_dist=380, spacing=420):
    if clear(x, n):
        B.tree((trunk, leaf), S.on_ground(x, n), R.uniform(900, 1300), R.uniform(260, 360), R)
for (x, n) in S.scatter(150, (-4600, 1900, 4600, 6500), min_dist=300, spacing=260):
    if clear(x, n):
        B.pine((trunk, S.mb()), S.on_ground(x, n), R.uniform(1600, 2500), R.uniform(240, 340), R)
# low bushes and rocks: in front they stay under a character's knees
for (x, n) in S.scatter(26, (-200, -3200, 3200, -1450), min_dist=160, spacing=240):
    if clear(x, n):
        B.blob(vc, S.on_ground(x, n, 30), (R.uniform(80, 140), R.uniform(70, 120), R.uniform(40, 70)),
               pick(R, PAL["leaf"] + PAL["grass"][:2]), R)
for (x, n) in S.scatter(30, (-3000, -1450, 3200, 1400), min_dist=180, max_dist=900, spacing=230):
    if clear(x, n):
        B.blob(vc, S.on_ground(x, n, 40), (R.uniform(90, 160),) * 2 + (R.uniform(60, 100),), pick(R, PAL["leaf"]), R)
for (x, n) in ((-1500, -1450), (-260, -1480), (60, -1700), (1200, -1700)):
    if pond_e(x, n) > 1.0:
        B.rock(vc, S.on_ground(x, n), (R.uniform(140, 220), R.uniform(120, 180), 110), pick(R, PAL["rock"]), R)

S.sun()
S.render()

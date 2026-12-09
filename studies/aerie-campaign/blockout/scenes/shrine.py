"""HG_SHRINE (31706) -- the Offering Shrine, blocked out in Blender on the field's exact camera ("ext", pitch 28).

    blender -b -P studies/aerie-campaign/blockout/scenes/shrine.py -- [--spp 32] [--res 100]

(run.py does this with the right steps around it). Reads out/shrine/cam.json and out/shrine/plan.npz; the shapes come
from plans/shrine.py itself (the saddle, the face, the shelf, the cleft, the prow, the bridge).

What is here:
  - the ground (bl_block Stage.ground) from the plan's floor heights: the saddle at 400 and the path running on west off
    the picture; the massif behind, rising in strata; the Windpipe shelf (0) under the saddle's south-east face; the
    gorge east of the saddle, falling 4000 to the Mist and running back north between the massif and the far spur;
    the far spur on the right, its top stepping up away from the rim. Nothing walkable stands over open air, so no deck
  - the shrine: a roofed stone cairn on a low plinth against the cliff, the offerings (grain sacks, oil jars, a basket)
    under its little roof, prayer flags on a pole beside it and strung from the roof's ridge, snapping east
  - the bridgehead on the prow: the two anchor posts (front pieces 10 and 11), a short timber stub over the gap with
    its planks broken off, the cut walkway hanging off its end down into the gorge like a ladder, the cut hand ropes
    dangling; under the stub the pulley on its iron bracket, and the two main cables sagging low across the gap to the
    far face below the far post, the deserters' basket hanging on them near the far side
  - across the gorge, the far anchor post on the far spur's rim, cut rope ends hanging down the far face, and the
    Watch Steps climbing the far spur beyond it
  - the flight cut down the face to the shelf (a parapet on its open side, a rock fin between it and the cleft); the
    Windpipe's cleft: a dark slot splitting the face and running north in under the saddle, a stone wedged across it, a
    blue rag on a stick at its mouth
  - waxy plants in the cracks, a few rocks, small pines on the massif, the Mist below every drop
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hm  # noqa: E402

hm.use_our_rooms()
import bl_block as B  # noqa: E402
import planlib as PL  # noqa: E402
from bl_block import PAL, hexc, pick  # noqa: E402

S = B.Stage("shrine")
R = S.rng
PM = S.room.plan()                       # the plan module: the shapes the walkmesh was cut from
F = PM.F
HS = PM.H_SADDLE
MIST = -4000.0                           # the Mist's surface, below the lips (relative to the nearest floor)
TOP = 3000.0                             # how high the massif stands over the saddle
FAR_H = 450.0                            # the far spur's top at its rim
MIST_COLS = ["#dfe4e6", "#c9d1d5", "#e9ecec"]
WAXY = ["#a9b77c", "#b9c48e", "#93a86f", "#c2c79a", "#8fa47a"]
FLAG_COLS = PAL["cloth_red"] + PAL["cloth_blue"] + ["#d8c070", "#e8e4d8", "#7da36a"]
FACE_YAW = math.degrees(math.atan2(PM.FD[1], PM.FD[0]))

# ---- the land's shapes (visual only; the floors come from the plan)
SX, SN = PM.SHRINE
NICHE = PL.rect(SX - 330, PM.SHRINE_FRONT, SX + 330, 620)            # the shrine's plinth, in a niche in the cliff's foot
PATH_W = PL.rect(-9000, -960, -1370, 50)                              # the path running on west to the Long Ledge
ROCK_FLOORS = [PM.SADDLE, PM.SHELF, PATH_W, NICHE]
MASSIF_FOOT = [(-9000.0, 50.0), (-1380.0, 50.0), (-1250.0, 380.0), (SX - 330, 380.0), (SX - 330, 620.0),
               (SX + 330, 620.0), (SX + 330, 380.0), (0.0, 380.0)]
MASSIF_EAST = [(0.0, 380.0), (60.0, 1300.0), (150.0, 3200.0), (250.0, 16000.0)]
MASSIF = MASSIF_FOOT + MASSIF_EAST[1:] + [(-9000.0, 16000.0)]
FAR_RIM = [(1250.0, -2350.0), (1030.0, -1900.0), (980.0, -1450.0), (PM.FAR_RIM_X, -1100.0), (930.0, -300.0),
           (800.0, 1000.0), (650.0, 2500.0), (600.0, 16000.0)]
FAR_SPUR = FAR_RIM + [(9000.0, 16000.0), (9000.0, -2350.0)]
LIPS = [list(p) + [p[0]] for p in ROCK_FLOORS] + [FAR_RIM, MASSIF_EAST]

X0, Z0, CELL = float(S.npz["x0"]), float(S.npz["z0"]), float(S.npz["cell"])
BASE = S.npz["base"]


def base_at(x, n):
    """The ground's base under (x, n): the nearest floor's height, blended far from the floor (Stage.ground adds it)."""
    hh, ww = BASE.shape
    ci = np.clip(((np.asarray(n) - Z0) / CELL).astype(int), 0, hh - 1)
    cj = np.clip(((np.asarray(x) - X0) / CELL).astype(int), 0, ww - 1)
    return BASE[ci, cj]


def inside(x, n, polys):
    m = np.zeros(np.broadcast(x, n).shape, bool)
    for p in polys:
        m |= PL._inside_poly(x, n, p)
    return m


def dist_to(x, n, lines):
    x, n = np.asarray(x, float), np.asarray(n, float)
    best = np.full(np.broadcast(x, n).shape, np.inf)
    for line in lines:
        for a, b in zip(line[:-1], line[1:]):
            best = np.minimum(best, PL._point_seg_dist(x, n, a, b))
    return best


def stair(u, k, riser=0.6):
    """A cliff's profile on u in [0, 1]: k risers, each rising over the first ``riser`` of its step and then a ledge."""
    v = np.clip(u, 0, 1) * k
    i = np.minimum(np.floor(v), k - 1)
    f = np.clip((v - i) / riser, 0, 1)
    return (i + f * f * (3 - 2 * f)) / k


def uv(x, n):
    """(u along the face, v out of it) for points (x, n)."""
    dx, dn = np.asarray(x, float) - PM.FACE0[0], np.asarray(n, float) - PM.FACE0[1]
    return dx * PM.FD[0] + dn * PM.FD[1], dx * PM.FN[0] + dn * PM.FN[1]


def terrain(x, n):
    """The ground's ABSOLUTE height at (x, n), and which kind of ground it is (air, massif, far spur; else a floor)."""
    x, n = np.asarray(x, float), np.asarray(n, float)
    b = base_at(x, n)
    rockf = inside(x, n, ROCK_FLOORS)
    massif = inside(x, n, [MASSIF]) & ~rockf
    far = inside(x, n, [FAR_SPUR]) & ~rockf & ~massif
    air = ~(rockf | massif | far)
    wob = np.sin(x / 140.0 + np.cos(n / 95.0)) * np.cos(x / 61.0 - n / 77.0)
    s_air = dist_to(x, n, LIPS)
    drop = MIST * stair(s_air / 480.0, 6)
    drop = b + drop + 50 * wob * np.clip(s_air / 150.0, 0, 1) * np.clip((MIST - drop) / -600.0, 0, 1)
    s_m = dist_to(x, n, [MASSIF_FOOT])
    rise = HS + TOP * stair((s_m - 40.0) / 650.0, 6) + 60 * wob * np.clip((s_m - 120) / 300.0, 0, 1)
    fall = np.clip((n - 6000.0) / 1500.0, 0, 1)                         # the Heights' back, falling to the Mist again
    rise = rise * (1 - fall) + (HS + MIST) * fall
    s_f = dist_to(x, n, [FAR_RIM])
    far_h = FAR_H + 1300 * stair((s_f - 260.0) / 1400.0, 3) + 50 * wob * np.clip((s_f - 300) / 300.0, 0, 1)
    far_h = far_h * (1 - fall) + (HS + MIST) * fall
    z = np.where(air, drop, np.where(massif, rise, np.where(far, far_h, b)))
    return z, air, massif, far


def height(d, x, n):
    return terrain(x, n)[0] - base_at(x, n)


def colour(d, x, n):
    z, air, massif, far = terrain(x, n)
    stone, stone2 = hexc(PAL["stone"][0]), hexc(PAL["stone"][4])
    rock, rock2, rock3 = hexc("#77706a"), hexc("#625c57"), hexc("#8a8078")
    mist, mist2 = hexc("#cfd7dc"), hexc("#b4bfc7")
    mott = (0.5 + 0.5 * np.sin(x / 83.0 + np.cos(n / 117.0) * 2.0))[..., None]
    c_floor = stone * (1 - mott) + stone2 * mott
    band = (0.5 + 0.5 * np.sin(z / 70.0 + np.sin(x / 400.0) * 1.2))[..., None]       # strata, level across the faces
    c_rock = rock * (1 - band) + rock2 * band
    c_rock = np.where((band > 0.9) & (mott > 0.5), rock3, c_rock)
    t = np.clip((np.asarray(d) - 15) / 70.0, 0, 1)[..., None]
    c = c_floor * (1 - t) + c_rock * t
    c = np.where((far & (z > FAR_H - 30))[..., None], c_floor * 0.55 + c_rock * 0.45, c)   # the far spur's worn top
    # the Windpipe's cleft: darker the further in
    in_cleft = ((x > PM.CLEFT_X0 - 60) & (x < PM.CLEFT_X1 + 60) & (n < PM.CLEFT_END + 80)
                & (n > PM.face_z(np.clip(x, PM.CLEFT_X0, PM.CLEFT_X1)) - 40))
    dark = np.where(in_cleft, np.clip((n - PM.MOUTH[1] + 150) / (PM.CLEFT_IN + 230), 0, 1) * 0.85, 0.0)[..., None]
    c = c * (1 - dark) + hexc("#1c1a1c") * dark
    deep = np.clip((-z - 450.0) / 2100.0, 0, 0.9)[..., None]                          # the faces going down into the Mist
    swirl = (0.5 + 0.5 * np.sin(x / 400.0 + np.sin(n / 330.0) * 1.7))[..., None]
    c_mist = mist * (1 - swirl) + mist2 * swirl
    return c * (1 - deep) + c_mist * deep


S.ground(height=height, colour=colour, step=35.0, extent=(-8000, -6000, 8000, 15000))
for nm, (x, n) in (("the saddle's middle", (-550.0, -700.0)), ("the shelf", PM.P.arrivals[2][0]),
                   ("the far post's foot", PM.FAR_POST), ("the gorge under the stub", (650.0, -1070.0))):
    print(f"GROUND CHECK: {nm} at {S.ground_at(x, n):.0f}, the floor at {S.floor_at(x, n):.0f}")

# ---- the Mist: puffs on its surface far below, banks of it lapping at the foot of the faces (never near the floor)
for (x, n) in S.scatter(170, (-8000, -6000, 8000, 15000), min_dist=500, spacing=650):
    g = S.ground_at(x, n)
    if g > MIST + 900:
        continue
    B.blob(S.mb(), (x, n, g + R.uniform(-60, 160)), (R.uniform(500, 1000), R.uniform(400, 800), R.uniform(100, 230)),
           pick(R, MIST_COLS), R, lump=0.3)
for (x, n) in S.scatter(90, (-6000, -5000, 6000, 4000), min_dist=300, max_dist=3000, spacing=330):
    g = S.ground_at(x, n)
    if not (MIST - 200 < g < MIST + 1300) or not terrain(np.array(x), np.array(n))[1]:
        continue
    B.blob(S.mb(), (x, n, g + R.uniform(150, 450)), (R.uniform(350, 700), R.uniform(300, 550), R.uniform(140, 280)),
           pick(R, MIST_COLS), R, lump=0.35)

# ---- a far pinnacle, seen up the gorge
B.lathe(S.mb(), [(700, 0), (560, 1900), (420, 3700), (250, 5000), (60, 5400)], (420.0, 11500.0, MIST),
        pick(R, ["#6f7880", "#78818a"]), segs=11, wobble=0.12, seed=7, close_top=False)


# ---- the flight cut down the face to the shelf: steps, a low parapet on its open (west) side and where it runs out over
# the shelf, and the rock fin between it and the cleft
def flight(a, b, h0, h1, hw=150.0, riser=50.0):
    a, b = np.asarray(a, float), np.asarray(b, float)
    run = b - a
    L = float(np.linalg.norm(run))
    yaw = math.degrees(math.atan2(run[1], run[0]))
    k = max(2, int(math.ceil(abs(h1 - h0) / riser)))
    lo = min(h0, h1)
    for i in range(k):
        t = (i + 0.5) / k
        p = a + run * t
        top = h0 + (h1 - h0) * t
        B.box(S.mb(), (p[0], p[1], lo - 40), (L / k * 1.02, 2 * hw + 10, top - lo + 40), pick(R, PAL["stone"]), yaw_deg=yaw)
    return run / L, yaw


SD, SYAW = flight(PM.STAIR[0], PM.STAIR[1], HS, PM.H_SHELF)
SL = np.array([-SD[1], SD[0]])                           # the flight's left: toward the cleft (the drop is on its right)
L_ST = float(np.linalg.norm(np.asarray(PM.STAIR[1]) - np.asarray(PM.STAIR[0])))
for i in range(12):
    t = (i + 0.5) / 12
    p = np.asarray(PM.STAIR[0]) + SD * L_ST * t - SL * 175
    top = HS + (PM.H_SHELF - HS) * t
    B.box(S.mb(), (p[0], p[1], top - 60), (L_ST / 12 * 1.02, 40, 150), pick(R, PAL["rock"]), yaw_deg=SYAW)
for i in range(5):                                       # the east side, out over the shelf
    t = 0.5 + (i + 0.5) / 10
    p = np.asarray(PM.STAIR[0]) + SD * L_ST * t + SL * 175
    top = HS + (PM.H_SHELF - HS) * t
    B.box(S.mb(), (p[0], p[1], -20), (L_ST / 10 * 1.02, 40, top + 110), pick(R, PAL["rock"]), yaw_deg=SYAW)


def prism(mb, poly, z0, z1, col):
    """A vertical prism over a convex polygon of (x, n) points, from height z0 to z1."""
    p = np.asarray(poly, float)
    k = len(p)
    v = [(x, n, z0) for x, n in p] + [(x, n, z1) for x, n in p]
    quads = [(i, (i + 1) % k, k + (i + 1) % k, k + i) for i in range(k)]
    tris = [(k, k + i, k + i + 1) for i in range(1, k - 1)] + [(0, i + 1, i) for i in range(1, k - 1)]
    mb.add(v, col, tris=tris, quads=quads)


# the rock between the flight and the cleft: the saddle's rim standing down to the shelf
fin_a, fin_c = PM.F(310.0, -340.0), PM.F(310.0, 10.0)
prism(S.mb(), [fin_a, (PM.CLEFT_X0 - 20, fin_a[1]), (PM.CLEFT_X0 - 20, PM.face_z(PM.CLEFT_X0 - 20) - 10), fin_c], -40,
      HS + 20, pick(R, PAL["rock"]))

# ---- the Windpipe's cleft: a stone wedged across it far in, the dark beyond, a blue rag on a stick at its mouth
B.blob(S.mb(), (PM.MOUTH[0], PM.CLEFT_END - 130, HS - 40), (PM.CLEFT_HW + 80, 90, 80), pick(R, PAL["rock"]), R, lump=0.15)
B.box(S.mb(), (PM.MOUTH[0], PM.CLEFT_END + 25, -60), (2 * PM.CLEFT_HW + 80, 40, HS + 60), hexc("#0e0d0f"))
rag = F(PM.CLEFT_U + 240, 80.0)
B.tube(S.mb(), [(rag[0], rag[1], -20), (rag[0] + 10, rag[1] - 5, 330)], 10, pick(R, PAL["wood_dark"]), sides=5)
for j in range(3):                                       # blown out of the cleft by the wind coming up through it
    B.box(S.mb(), (rag[0] + 30 + j * 40, rag[1] - 25 - j * 22, 260 - j * 18), (48, 6, 56 - j * 10), pick(R, PAL["cloth_blue"]),
          yaw_deg=FACE_YAW - 50 + R.uniform(-15, 15))

# ---- the shrine: a roofed stone cairn on a low plinth in a niche at the foot of the cliff
B.box(S.mb(), (SX, SN + 40, HS - 20), (720, 520, 80), pick(R, PAL["stone"]))                         # the plinth
B.box(S.mb(), (SX, PM.SHRINE_FRONT - 20, HS - 30), (420, 120, 50), pick(R, PAL["stone"]))           # its front step
z = HS + 40
for j, r in enumerate((215, 200, 180, 165, 145, 125, 105, 85, 62)):                                  # the cairn
    hh = R.uniform(60, 80)
    B.blob(S.mb(), (SX + R.uniform(-12, 12), SN + 130 + R.uniform(-10, 10), z + hh * 0.5), (r, r * 0.85, hh * 0.55),
           pick(R, PAL["stone"]), R, lump=0.1)
    z += hh * 0.82
B.box(S.mb(), (SX, SN + 130, z - 10), (60, 50, 110), pick(R, ["#b0a090"]))                           # a standing stone on top
ROOF_LO, ROOF_HI = HS + 860, HS + 1120
posts_xy = [(SX + sx, SN + sn) for sx in (-270, 270) for sn in (-170, 260)]
for (px, pn) in posts_xy:
    B.tube(S.mb(), [(px, pn, HS + 10), (px, pn, ROOF_LO + 20)], 24, pick(R, PAL["wood_dark"]), sides=6)
for pn in (-170, 260):
    B.tube(S.mb(), [(SX - 300, SN + pn, ROOF_LO), (SX + 300, SN + pn, ROOF_LO)], 20, pick(R, PAL["wood"]), sides=6)


def slab(mb, pts, thick, col):
    """A flat slab through four (x, n, up) corners, ``thick`` deep downward: a roof pitch, a plank."""
    p = np.asarray(pts, float)
    v = np.vstack([p, p - np.array([0, 0, thick])])
    mb.add(v, col, quads=[(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)])


ridge_n = SN + 45
for front, edge_n in ((True, SN - 300), (False, SN + 390)):        # the two pitches, the ridge running east-west
    col = pick(R, ["#6a5848", "#5e4e40", "#74604e"])
    pts = [(SX - 380, edge_n, ROOF_LO), (SX + 380, edge_n, ROOF_LO), (SX + 380, ridge_n, ROOF_HI),
           (SX - 380, ridge_n, ROOF_HI)]
    slab(S.mb(), pts if front else pts[::-1], 40, col)
B.tube(S.mb(), [(SX - 400, ridge_n, ROOF_HI + 10), (SX + 400, ridge_n, ROOF_HI + 10)], 22, pick(R, PAL["wood_dark"]), sides=6)
for sx in (-1, 1):                                       # little carved finials at the ridge's ends
    B.cone(S.mb(), (SX + sx * 400, ridge_n, ROOF_HI + 20), 30, 120, pick(R, PAL["metal"]), segs=6)
# the offerings, stacked under the roof in front of the cairn
for k, (ox, on) in enumerate(((-150, -150), (-60, -165), (40, -155), (140, -150), (-110, -90), (90, -95))):
    B.blob(S.mb(), (SX + ox, SN + on, HS + 70), (60, 48, 62), pick(R, ["#c8b48a", "#bca47a", "#d4c098"]), R, lump=0.15)
for (ox, on) in ((-235, -130), (225, -140), (215, -60)):                                          # oil jars
    B.lathe(S.mb(), [(30, 0), (52, 40), (55, 90), (32, 130), (20, 150), (26, 160)], (SX + ox, SN + on, HS + 20),
            pick(R, ["#8a5a3a", "#7a4e34", "#9a6a46"]), segs=10)
B.lathe(S.mb(), [(70, 0), (85, 30), (95, 70)], (SX + 20, SN - 70, HS + 20), pick(R, PAL["thatch"]), segs=12)  # a basket
for k in range(7):
    B.blob(S.mb(), (SX + 20 + R.uniform(-45, 45), SN - 70 + R.uniform(-40, 40), HS + 95), (28, 28, 18),
           hexc("#d8c070"), R, lump=0.2)                                                               # grain in it
B.box(S.mb("glow_soft"), (SX - 60, SN - 40, HS + 80), (20, 20, 40), hexc("#ffcf80"))                 # a lamp left lit

# ---- the prayer flags: a pole against the cliff west of the shrine, lines to the roof's ridge and up the cliff
FX, FN_ = PM.FLAGPOLE
B.tube(S.mb(), [(FX, FN_, HS - 20), (FX + 30, FN_, HS + 1500)], 22, pick(R, PAL["wood_dark"]), sides=8)
B.cone(S.mb(), (FX + 30, FN_, HS + 1500), 40, 70, pick(R, PAL["metal"]), segs=6)
for j in range(4):                                       # a long streamer from the pole's top, blown east
    B.box(S.mb(), (FX + 110 + j * 120, FN_ - 10 - j * 6, HS + 1390 - j * 30), (130, 6, 70 - j * 10),
          pick(R, PAL["cloth_blue"] if j % 2 else ["#e8e4d8"]), yaw_deg=R.uniform(-12, 12))


def flag_line(a, b, sag, mb=None):
    mb = mb or S.mb()
    pts = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t - sag * math.sin(math.pi * t))
           for t in np.linspace(0, 1, 13)]
    B.tube(mb, pts, 3, pick(R, PAL["wood_pale"]), sides=3)
    for p in pts[1:-1]:
        B.box(mb, (p[0] + 25, p[1], p[2] - 85), (70, 6, 85), pick(R, FLAG_COLS), yaw_deg=R.uniform(-25, 10))


flag_line((FX + 30, FN_, HS + 1450), (SX - 400, ridge_n, ROOF_HI + 30), 140)
flag_line((SX + 400, ridge_n, ROOF_HI + 30), (-150, 900, HS + 1900), 160)
flag_line((FX + 30, FN_, HS + 1400), (-1900, 900, HS + 2300), 180)
flag_line((FX + 25, FN_, HS + 1300), (-600, 1200, HS + 2700), 220)

# ---- the bridgehead on the prow: the two posts (front pieces), the stub over the gap
PE, PMID = PM.PROW_E, PM.PROW_MID
POST_H = 560.0
for piece, (px, pn) in ((10, PM.POSTS[0]), (11, PM.POSTS[1])):
    mb = S.mb("vc", piece)
    B.tube(mb, [(px, pn, HS - 40), (px, pn, HS + POST_H)], 34, pick(R, PAL["wood_dark"]), sides=8)
    B.cone(mb, (px, pn, HS + POST_H), 40, 60, pick(R, PAL["metal"]), segs=6)
    for hh in (150, 430):                                                                          # rope lashings
        B.cylinder(mb, (px, pn, HS + hh), 40, 30, pick(R, PAL["wood_pale"]), segs=8)
    B.tube(mb, [(px, pn, HS + 430), (px + 60, pn + 5, HS + 380), (px + 80, pn + 10, HS + 250)], 6,
           pick(R, PAL["wood_pale"]), sides=4)                                                     # a cut hand-rope stub
STUB_Y = HS - 25
for (px, pn) in PM.POSTS:                                                                          # the stub's two beams
    B.box(S.mb(), ((px + PM.STUB_E) / 2, pn, STUB_Y - 70), (PM.STUB_E - px + 40, 60, 70), pick(R, PAL["wood"]))
xx = PE - 30
while xx < PM.STUB_E:                                                                              # its planks, broken off
    long = xx > PM.STUB_E - 90
    span = (PM.POSTS[1][1] - PM.POSTS[0][1]) + 90 - (R.uniform(30, 120) if long else 0)
    B.box(S.mb(), (xx, PMID[1] + R.uniform(-15, 15), STUB_Y), (56, span, 22), pick(R, PAL["wood_pale"]),
          yaw_deg=R.uniform(-6, 6) if long else R.uniform(-1.5, 1.5))
    xx += 64
# the cut walkway, hanging off the stub's end down into the gorge like a ladder, swung a little toward the face
end_x = PM.STUB_E + 10
for side, (px, pn) in zip((-1, 1), PM.POSTS):
    B.tube(S.mb(), [(end_x, pn + 10 * side, STUB_Y), (end_x + 10, pn + 20 * side, STUB_Y - 500),
                    (end_x - 10, pn + 30 * side, STUB_Y - 1000)], 8, pick(R, PAL["wood_pale"]), sides=5)
for k in range(13):
    zz = STUB_Y - 60 - k * 72
    if R.uniform() < 0.15:
        continue
    B.box(S.mb(), (end_x + R.uniform(-8, 8), PMID[1] + R.uniform(-20, 20), zz), (22, (PM.POSTS[1][1] - PM.POSTS[0][1]) + 40,
          56), pick(R, PAL["wood_pale"]), yaw_deg=R.uniform(-10, 10))
for (px, pn), length in zip(PM.POSTS, (650, 420)):                                                  # the cut hand ropes
    top = (px, pn, HS + 470)
    tip = (PM.STUB_E - 20, pn, HS + 330)
    B.tube(S.mb(), [top, ((top[0] + tip[0]) / 2, pn, HS + 380), tip, (tip[0] + 15, pn + 10, tip[2] - length)], 6,
           pick(R, PAL["wood_pale"]), sides=4)

# the pulley under the stub, on an iron bracket out of the prow's face, and the two main cables sagging across the gap
PUL = (PM.STUB_E - 60.0, PMID[1], STUB_Y - 230)
B.box(S.mb(), (PE - 20, PMID[1], STUB_Y - 300), (60, 140, 160), pick(R, PAL["metal"]))             # the bracket's plate
B.tube(S.mb(), [(PE, PMID[1], STUB_Y - 230), (PUL[0], PUL[1], PUL[2])], 14, pick(R, PAL["metal"]), sides=6)
B.tube(S.mb(), [(PUL[0] + 70 * math.cos(a), PUL[1], PUL[2] + 70 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 17)],
       16, pick(R, PAL["wood"]), sides=6)                                                          # the wheel, upright
B.box(S.mb(), (PUL[0], PUL[1], PUL[2] - 6), (12, 50, 12), pick(R, PAL["metal"]))                   # its axle
fp_ground = S.ground_at(*PM.FAR_POST)
for dn in (-45, 45):
    a = np.array([PUL[0], PUL[1] + dn, PUL[2] - 40])
    b = np.array([PM.FAR_RIM_X - 15, PM.FAR_POST[1] + dn, fp_ground - 320])
    pts = [tuple(a + (b - a) * t - np.array([0, 0, 260 * math.sin(math.pi * t)])) for t in np.linspace(0, 1, 15)]
    B.tube(S.mb(), pts, 7, pick(R, ["#3e3630"]), sides=5)
# the basket on the cables, drawn up to the far side and left there
t_bk = 0.8
bk = (PUL[0] + (PM.FAR_RIM_X - 15 - PUL[0]) * t_bk, PM.FAR_POST[1],
      PUL[2] - 40 + (fp_ground - 320 - PUL[2] + 40) * t_bk - 260 * math.sin(math.pi * t_bk) - 230)
B.tube(S.mb(), [(bk[0], bk[1], bk[2] + 110), (bk[0], bk[1], bk[2] + 230)], 4, pick(R, PAL["wood_pale"]), sides=4)
B.lathe(S.mb(), [(70, 0), (85, 50), (90, 110)], bk, pick(R, PAL["thatch"]), segs=12, close_top=False)

# ---- across the gorge: the far anchor post, its cut ropes down the far face, the Watch Steps climbing beyond
fx, fn = PM.FAR_POST
B.tube(S.mb(), [(fx, fn, fp_ground - 40), (fx + 15, fn, fp_ground + 780)], 40, pick(R, PAL["wood_dark"]), sides=8)
B.cone(S.mb(), (fx + 15, fn, fp_ground + 780), 46, 70, pick(R, PAL["metal"]), segs=6)
for hh in (200, 640):
    B.cylinder(S.mb(), (fx + 3 * hh / 200, fn, fp_ground + hh), 46, 34, pick(R, PAL["wood_pale"]), segs=8)
B.box(S.mb(), (fx + 200, fn, fp_ground - 20), (180, 220, 120), pick(R, PAL["stone"]))
for dn, length in ((-60, 700), (50, 450), (0, 900)):                                              # cut ropes down the face
    B.tube(S.mb(), [(fx, fn + dn, fp_ground + 600 - abs(dn)), (PM.FAR_RIM_X - 20, fn + dn, fp_ground + 60),
                    (PM.FAR_RIM_X - 40, fn + dn + 10, fp_ground - length)], 7, pick(R, PAL["wood_pale"]), sides=4)
st0 = np.array([fx + 180.0, fn + 120.0])
st1 = np.array([1650.0, 400.0])
ST_YAW = math.degrees(math.atan2(st1[1] - st0[1], st1[0] - st0[0]))
ST_STEP = float(np.linalg.norm(st1 - st0)) / 14
for k in range(14):                                                                                  # the Watch Steps
    p = st0 + (st1 - st0) * (k + 0.5) / 14
    B.box(S.mb(), (p[0], p[1], S.ground_at(*p) - 60), (ST_STEP * 1.05, 260, 80), pick(R, PAL["stone"]), yaw_deg=ST_YAW)

# ---- rocks, waxy plants in the cracks, small pines on the massif
for (x, n) in ((-1460, -980), (-1300, 450), (-150, 450), (1250, -1750), (1500, -600)):
    r = R.uniform(70, 130)
    B.rock(S.mb(), S.on_ground(x, n), (r, r * 0.9, r * 0.7), pick(R, PAL["rock"]), R)


def waxy(pos, size):
    x, n, z = pos
    for j in range(int(R.integers(3, 6))):
        a = R.uniform(0, 2 * math.pi)
        rr = size * R.uniform(0.35, 0.7)
        B.blob(S.mb(), (x + math.cos(a) * size * 0.5, n + math.sin(a) * size * 0.5, z + rr * 0.3), (rr, rr, rr * 0.55),
               pick(R, WAXY), R, lump=0.2)


for (x, n) in S.scatter(50, (-4000, 300, 2500, 3000), min_dist=60, max_dist=1200, spacing=180):
    m = terrain(np.array(x), np.array(n))
    if not (m[2] or m[3]):
        continue
    z = S.ground_at(x, n)
    if z > HS + 2400:
        continue
    waxy((x, n, z), R.uniform(45, 85))
for (x, n) in ((-1350, 440), (-190, 420), (-1160, -1700), (1300, -1500), (1250, -700), (1500, -1300)):
    if S.dist_at(x, n) > 40:
        waxy(S.on_ground(x, n), R.uniform(50, 80))
for k in range(6):                                       # along the foot of the face, on the shelf's back edge
    p = F(R.uniform(-20, 900), 30.0)
    if abs(uv(*p)[0] - PM.CLEFT_U) < PM.CLEFT_HW + 80 or abs(uv(*p)[0] - PM.STAIR_U) < 200:
        continue
    waxy((p[0], p[1], 0.0), R.uniform(45, 70))
for (x, n) in S.scatter(16, (-4500, 600, 3000, 4000), min_dist=380, max_dist=1800, spacing=550):
    m = terrain(np.array(x), np.array(n))
    if not (m[2] or m[3]):
        continue
    z = S.ground_at(x, n)
    if not HS + 600 < z < HS + 2600:
        continue
    B.pine((S.mb(), S.mb()), (x, n, z), R.uniform(420, 650), R.uniform(110, 170), R)

S.sun(direction=(0.55, 0.30, -0.78), energy=7.0, colour=(1.0, 0.92, 0.82), sky="#b7c3cb", sky_strength=0.7)
S.render()

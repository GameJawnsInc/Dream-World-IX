"""HG_CLOISTER (31701) -- the Cloister Terraces, blocked out in Blender on the field's exact camera ("ext_wide": pitch
28, 768 x 448, scrolling sideways).

    blender -b -P studies/aerie-campaign/blockout/scenes/cloister.py -- [--spp 32] [--res 100]

(run.py does this with the right steps around it). Reads out/cloister/cam.json and out/cloister/plan.npz.

What is here:
  - the ground from the plan's floor heights (bl_block Stage.ground): four terraces at 0, 320, 640 and 960, each wall
    standing in the middle of its wall_line or a flight's side gap. West of the terraces and in front of the lower
    court the cliff falls into the Mist; east of them and behind the high ledges the rock rises
  - dressed-stone facings on the three retaining walls, a carved water channel at the foot of each, and the three
    flights' steps with low parapets
  - the bell tower rising from the back of the high ledges out of the top of the picture, its door facing the camera
    (to the Bell Loft); prayer-flag lines strung from it down across the terraces and out to the cliffs
  - fog nets on the lips of the middle and upper courts (front pieces 10, 11), moss streaks on the wall under them
  - one of the Nine Bells in a stone frame at the upper court's west end (front piece 12)
  - the cistern on the lower court the channels drain into
  - the arch at the lower court's west end over the stair down to the Lift Landing (front piece 13), and the gate
    posts in its front edge over the stair down to the Gale Walk (front piece 14)
  - the Rain Hall's carved door in the east cliff at the upper court's end
  - the shop's stall against the upper court's wall; the empty spear rack and the jump posts on the high ledges
  - wind-bent pines leaning out of the terraces' west ends and on the rock behind and east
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

S = B.Stage("cloister")
R = S.rng
LOW, MID, UP, HIGH = 0.0, 320.0, 640.0, 960.0
W12, W23, W34, BACK = -1450.0, -650.0, 150.0, 900.0
FRONT, WEST, LIFT_X = -2300.0, -2050.0, -2100.0
TOWER_X, GALE_X, RAIN_X = 300.0, 1300.0, 2500.0
FLIGHT_A = ((-900.0, -1750.0), (-900.0, -1150.0), LOW, MID)
FLIGHT_B = ((1000.0, -950.0), (1000.0, -350.0), MID, UP)
FLIGHT_C = ((-250.0, -150.0), (-250.0, 450.0), UP, HIGH)
BELL = (-1700.0, -575.0)
CISTERN = ((1750.0, -1800.0), 190.0)
MIST_COLS = ["#dfe4e6", "#c9d1d5", "#e9ecec"]


# ---- the land: heights are measured from the nearest floor (Stage.ground on a plan with heights)
def drop_side(x, n):
    """West of the terraces (open air out to the Mist, all the way back), in front of the lower court and past its
    south-west corner: the cliff falls away."""
    return (x < -2080) | (n < FRONT + 10) | (n < -1950 - 0.875 * (x - LIFT_X) - 20)


def inside_cut(x, n):
    """The holes cut in the floor for what stands on it (the cistern, the stall, the bell frame): ground at floor level,
    not a bank rising from the floor's edge."""
    (cx, cn), cr = CISTERN
    disc = (x - cx) ** 2 + (n - cn) ** 2 < (cr + 30) ** 2
    stall = (x > 1560) & (x < 1990) & (n > -850) & (n < W23 - 10)
    bell = (x > WEST - 10) & (x < BELL[0] + 270) & (n > W23 + 10) & (n < -460)
    return disc | stall | bell


def height(d, x, n):
    drop = -3800 * np.clip((d - 40) / 520.0, 0, 1) ** 0.55
    rise = 2900 * np.clip((d - 60) / 800.0, 0, 1) ** 0.8
    rise = rise + 140 * np.sin(x / 230.0) * np.cos(n / 190.0) * np.clip((d - 200) / 300, 0, 1)
    return np.where(inside_cut(x, n), 0.0, np.where(drop_side(x, n), drop, rise))


def colour(d, x, n):
    flag, flag2 = hexc(PAL["stone"][0]), hexc(PAL["stone"][2])
    rock, rock2 = hexc(PAL["rock"][0]), hexc(PAL["rock"][2])
    grass = hexc(PAL["grass"][1])
    mist = hexc("#c9d1d5")
    mott = (0.5 + 0.5 * np.sin(x / 83.0 + np.cos(n / 117.0) * 2.0))[..., None]
    c_floor = flag * (1 - mott) + flag2 * mott
    c_rock = rock * (1 - mott) + rock2 * mott
    t = np.clip((d - 15) / 80.0, 0, 1)[..., None]
    c = c_floor * (1 - t) + c_rock * t
    tuft = ((d > 50) & (d < 220) & (mott[..., 0] > 0.72))[..., None]
    c = np.where(tuft, grass, c)
    far = (drop_side(x, n) & (d > 250))[..., None] * np.clip((d - 250) / 1400.0, 0, 0.85)[..., None]
    return c * (1 - far) + mist * far                                  # the drop fades into the Mist below


S.ground(height=height, colour=colour, step=40.0, extent=(-12000, -5200, 6500, 14000))

# ---- the Mist: its surface far below the drop, and wisps rising past the cliff edges
for (x, n) in S.scatter(140, (-12000, -6000, 3000, 14000), min_dist=600, spacing=700):
    if not drop_side(np.array(x), np.array(n)):
        continue
    B.blob(S.mb(), (x, n, S.ground_at(x, n) + R.uniform(-100, 200)), (R.uniform(500, 1000), R.uniform(400, 800),
           R.uniform(100, 240)), pick(R, MIST_COLS), R, lump=0.3)
for (x, n) in S.scatter(26, (-5000, -4200, 3500, 1500), min_dist=280, max_dist=1400, spacing=420):
    if not drop_side(np.array(x), np.array(n)):
        continue
    B.blob(S.mb(), (x, n, S.ground_at(x, n) + R.uniform(300, 1100)), (R.uniform(260, 520), R.uniform(200, 420),
           R.uniform(70, 160)), pick(R, MIST_COLS), R, lump=0.35)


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


def channel(x0, x1, z, h):
    """The carved channel at a wall's foot: a dark groove with a skin of water in it."""
    B.box(S.mb(), ((x0 + x1) / 2, z, h - 8), (x1 - x0, 46, 9), hexc("#5e5852"))
    B.box(S.mb("water"), ((x0 + x1) / 2, z, h - 2), (x1 - x0 - 10, 30, 4), pick(R, PAL["water"]))


# ---- the retaining walls (each in the middle of its wall_line), broken where a flight climbs through
for (a, b, lo, hi, gap) in (((WEST, W12), (2180, W12), LOW, MID, FLIGHT_A[0][0]),
                            ((WEST, W23), (2200, W23), MID, UP, FLIGHT_B[0][0]),
                            ((WEST, W34), (1300, W34), UP, HIGH, FLIGHT_C[0][0])):
    wall_face(a, (gap - 190, a[1]), lo, hi)
    wall_face((gap + 190, a[1]), b, lo, hi)
    channel(a[0] + 40, gap - 200, a[1] - 45, lo)
    channel(gap + 200, b[0] - 40, a[1] - 45, lo)
# the terraces' west ends over the drop: a rough stone quoin down each corner
for (n0, n1, h) in ((W12, W23, MID), (W23, W34, UP), (W34, BACK, HIGH)):
    for n in (n0 + 10, n1 - 10):
        B.box(S.mb(), (WEST - 20, n, h - 900), (90, 90, 900 + 15), pick(R, PAL["stone"]))
    for k in range(int((n1 - n0) // 160)):
        nn = n0 + 80 + k * 160
        B.box(S.mb(), (WEST - 25, nn, h - 6), (60, 150, 90 + R.uniform(-10, 20)), pick(R, PAL["stone"]))   # low parapet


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


flight(*FLIGHT_A)
flight(*FLIGHT_B)
flight(*FLIGHT_C)

# ---- the bell tower: a square stone shaft rising from the back of the high ledges, out of the top of the picture
TW = 760.0
tx, tn = TOWER_X, BACK + TW / 2
B.box(S.mb(), (tx, tn, HIGH - 40), (TW + 120, TW, 180), pick(R, PAL["stone"]))                      # the plinth
B.box(S.mb(), (tx, tn, HIGH + 140), (TW, TW, 3400), pick(R, PAL["stone"]))                         # the shaft
for k in range(1, 6):                                                                               # string courses
    B.box(S.mb(), (tx, tn, HIGH + 140 + k * 620), (TW + 50, TW + 50, 60), pick(R, PAL["roof_hat"]))
for sx in (-1, 1):                                                                                  # corner buttresses
    for sn in (-1, 1):
        B.box(S.mb(), (tx + sx * (TW / 2 + 10), tn + sn * (TW / 2 - 55), HIGH - 40), (130, 130, 1500),
              pick(R, PAL["stone"]))
# the door: a dark recess, its frame and lintel, a lamp over it
B.box(S.mb(), (tx, BACK - 6, HIGH), (300, 30, 580), hexc("#2a2420"))
for sx in (-1, 1):
    B.box(S.mb(), (tx + sx * 190, BACK - 30, HIGH), (80, 70, 620), pick(R, PAL["stone"]))
B.box(S.mb(), (tx, BACK - 30, HIGH + 620), (460, 80, 100), pick(R, PAL["stone"]))
B.cone(S.mb(), (tx, BACK - 40, HIGH + 720), 110, 120, pick(R, PAL["roof_hat"]), segs=4)
B.box(S.mb("glow"), (tx, BACK - 70, HIGH + 520), (40, 20, 60), hexc("#ffcf80"))
B.box(S.mb(), (tx, BACK - 40, HIGH - 10), (320, 60, 20), pick(R, PAL["stone"]))                    # the doorstep
# louvred belfry openings high up (above the picture: the Bell Loft)
for k in range(3):
    B.box(S.mb(), (tx - 220 + k * 220, BACK - 8, HIGH + 2700), (130, 20, 420), hexc("#2a2420"))

# ---- prayer-flag lines, strung from the tower down across the terraces and out to the cliffs
FLAG_COLS = PAL["cloth_red"] + PAL["cloth_blue"] + ["#d8c070", "#e8e4d8", "#7da36a"]


def flag_line(a, b, sag, mb=None):
    mb = mb or S.mb()
    pts = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t - sag * math.sin(math.pi * t))
           for t in np.linspace(0, 1, 17)]
    B.tube(mb, pts, 4, pick(R, PAL["wood_pale"]), sides=3)
    for p in pts[1:-1]:
        B.box(mb, (p[0], p[1], p[2] - 90), (80, 6, 90), pick(R, FLAG_COLS), yaw_deg=R.uniform(-20, 20))


TOP = HIGH + 2300
flag_line((tx - 380, BACK, TOP), (-3400, 1400, 2400), 260)                          # to the cliff, west
flag_line((tx + 380, BACK, TOP), (3600, 600, 2700), 260)                            # to the cliff, east
flag_line((tx - 200, BACK, TOP - 300), (LIFT_X + 20, -1500, 760), 420)               # down to the lift arch
flag_line((tx + 200, BACK, TOP - 300), (GALE_X + 320, FRONT - 30, 740), 520)         # down to the Gale gate post
flag_line((BELL[0], BELL[1], UP + 900), (-3000, -300, 1600), 180)                   # the bell frame -> the west cliff
flag_line((2600, -1500, 1400), (BELL[0] + 200, BELL[1], UP + 880), 360)             # the east rock -> the bell frame

# ---- the fog nets (front pieces 10, 11): frames of poles on the terrace lip, the net a lattice of cord
def fog_net(mb, x0, x1, n, h, tall=640):
    for x in np.linspace(x0, x1, 3):
        B.tube(mb, [(x, n, h - 20), (x, n, h + tall)], 16, pick(R, PAL["wood_dark"]), sides=6)
    B.tube(mb, [(x0, n, h + tall - 30), (x1, n, h + tall - 30)], 10, pick(R, PAL["wood"]), sides=5)
    lo, hi = h + 150, h + tall - 50
    for x in np.arange(x0 + 35, x1 - 20, 55):
        B.tube(mb, [(x, n, lo), (x, n, hi)], 7, hexc("#d6d6ca"), sides=3)
    for z in np.arange(lo, hi + 1, 55):
        B.tube(mb, [(x0, n, z), (x1, n, z)], 7, hexc("#d6d6ca"), sides=3)


def moss(x0, x1, n, lo, hi):
    """Green streaks down a wall face where a net drips, and a damp patch on the floor at its foot."""
    for x in np.arange(x0, x1, 45):
        top = hi - R.uniform(0, 60)
        bot = lo + R.uniform(0, (hi - lo) * 0.6)
        B.box(S.mb(), (x, n - 32, bot), (R.uniform(25, 45), 8, top - bot), pick(R, PAL["grass"] + ["#5f7a3c"]))
    B.box(S.mb(), ((x0 + x1) / 2, n - 120, lo - 4), (x1 - x0 + 60, 120, 6), hexc("#6f7258"))


fog_net(S.mb("vc", 10), -500, 0, W12 + 30, MID)
moss(-470, -10, W12, LOW, MID)
fog_net(S.mb("vc", 11), 1300, 1700, W23 + 30, UP)
moss(1330, 1680, W23, MID, UP)

# ---- the cistern the channels drain into, on the lower court's east side, and the spur channel feeding it
(cx, cn), cr = CISTERN
B.lathe(S.mb(), [(cr - 10, -10), (cr, 0), (cr, 120), (cr - 45, 120), (cr - 45, 20)], (cx, cn, 0.0), pick(R, PAL["stone"]),
        segs=24, close_top=False)
B.cylinder(S.mb("water"), (cx, cn, 0.0), cr - 46, 90, pick(R, PAL["water"]), segs=24)
B.box(S.mb(), (cx, (W12 - 70 + cn + cr) / 2, LOW - 8), (46, (W12 - 70) - (cn + cr), 9), hexc("#5e5852"))
B.box(S.mb("water"), (cx, (W12 - 70 + cn + cr) / 2, LOW - 2), (30, (W12 - 70) - (cn + cr), 4), pick(R, PAL["water"]))

# ---- one of the Nine Bells in a stone frame on the upper court's west lip (front piece 12)
bf = S.mb("vc", 12)
bx, bn = BELL
for sx in (-1, 1):
    B.box(bf, (bx + sx * 200, bn, UP - 10), (90, 90, 820), pick(R, PAL["stone"]))
B.box(bf, (bx, bn, UP + 800), (520, 110, 90), pick(R, PAL["wood_dark"]))
B.lathe(bf, [(150, -300), (140, -250), (95, -120), (70, -20), (40, 0)], (bx, bn, UP + 800), hexc("#5c7a62"),
        segs=16, close_top=False)                                                                   # the bell, green bronze
B.tube(bf, [(bx, bn, UP + 430), (bx, bn, UP + 520)], 20, hexc("#b8b0a0"), sides=6)                 # the cloth on the clapper

# ---- the arch over the stair down to the Lift Landing (front piece 13), and the stair falling away west
lg = S.mb("vc", 13)
for sn in (-1, 1):
    B.box(lg, (LIFT_X - 40, -1750 + sn * 250, -20), (100, 90, 680), pick(R, PAL["stone"]))
B.box(lg, (LIFT_X - 40, -1750, 660), (110, 600, 80), pick(R, PAL["stone"]))
B.box(lg, (LIFT_X - 40, -1750, 740), (60, 200, 60), pick(R, PAL["roof_hat"]))
B.box(S.mb("glow"), (LIFT_X + 50, -1750, 600), (20, 40, 60), hexc("#ffcf80"))
for k in range(12):
    x = LIFT_X - 140 - k * 95
    B.box(S.mb(), (x, -1750 - k * 12, -1200), (100, 360, 1195 - k * 60), pick(R, PAL["stone"]))
    B.box(S.mb(), (x, -1960 - k * 12, -1200), (100, 50, 1195 - k * 60 + 110), pick(R, PAL["rock"]))   # its parapet

# ---- the gate posts over the stair down to the Gale Walk (front piece 14), and the stair falling away south
gg = S.mb("vc", 14)
for sx in (-1, 1):
    B.box(gg, (GALE_X + sx * 320, FRONT - 30, -20), (110, 110, 420), pick(R, PAL["stone"]))
    B.cone(gg, (GALE_X + sx * 320, FRONT - 30, 400), 80, 90, pick(R, PAL["roof_hat"]), segs=4)
B.tube(gg, [(GALE_X + 320, FRONT - 30, 480), (GALE_X + 320, FRONT - 30, 760)], 12, pick(R, PAL["wood_dark"]), sides=6)
for k in range(12):
    n = FRONT - 70 - k * 95
    B.box(S.mb(), (GALE_X, n, -1200), (400, 100, 1195 - k * 60), pick(R, PAL["stone"]))
    for sx in (-1, 1):
        B.box(S.mb(), (GALE_X + sx * 230, n, -1200), (50, 100, 1195 - k * 60 + 110), pick(R, PAL["rock"]))

# ---- the Rain Hall's door, carved into the east cliff at the upper court's end
rn = -250.0
B.box(S.mb(), (RAIN_X + 210, rn - 330, UP - 40), (400, 220, 1200), pick(R, PAL["stone"]))          # the facade, south of the door
B.box(S.mb(), (RAIN_X + 210, rn + 330, UP - 40), (400, 220, 1200), pick(R, PAL["stone"]))          # north of it
B.box(S.mb(), (RAIN_X + 210, rn, UP + 650), (400, 440, 510), pick(R, PAL["stone"]))                # over it
B.box(S.mb(), (RAIN_X + 190, rn, UP - 20), (320, 440, 675), hexc("#2a2420"))                       # the dark doorway
B.box(S.mb(), (RAIN_X + 30, rn, UP + 1160), (90, 1000, 60), pick(R, PAL["rock"]))                  # the cornice
for k in range(5):                                                                                  # the rain motif: drops
    B.box(S.mb(), (RAIN_X, rn - 160 + k * 80, UP + 760 + (k % 2) * 60), (12, 30, 110), pick(R, PAL["cloth_blue"]))
B.box(S.mb("glow"), (RAIN_X + 25, rn, UP + 60), (8, 240, 24), hexc("#ffcf80"))                      # lamplight on the sill

# ---- the shop's stall against the upper court's wall: a counter, an awning, spears in a rack, crates
sx0, sx1, sn0 = 1580.0, 1970.0, -830.0
B.box(S.mb(), ((sx0 + sx1) / 2, sn0 + 30, MID), (sx1 - sx0, 60, 260), pick(R, PAL["wood"]))         # the counter
for x in (sx0 + 20, sx1 - 20):
    B.tube(S.mb(), [(x, sn0 + 20, MID), (x, sn0 + 20, MID + 640)], 18, pick(R, PAL["wood_dark"]), sides=6)
B.box(S.mb(), ((sx0 + sx1) / 2, sn0 + 90, MID + 600), (sx1 - sx0 + 80, 220, 30), pick(R, PAL["cloth_blue"]),
      yaw_deg=0.0)                                                                                  # the awning
for k in range(5):                                                                                  # spears for sale
    x = sx1 - 60 - k * 40
    B.tube(S.mb(), [(x, W23 - 30, MID), (x + 30, W23 - 20, MID + 600)], 7, pick(R, PAL["wood_pale"]), sides=4)
    B.cone(S.mb(), (x + 30, W23 - 20, MID + 600), 14, 60, pick(R, PAL["metal"]), segs=4)
for (x, n) in ((sx0 + 70, -720), (sx0 + 200, -700)):
    B.crate(S.mb(), (x, n, MID), R, s=110)
B.barrel(S.mb(), (sx1 - 70, -700, MID), R)

# ---- the high ledges: the empty spear rack against the cliff, and the stone jump posts out over the drop
rx, rn2 = -1600.0, BACK - 40
for x in (rx - 220, rx + 220):
    B.box(S.mb(), (x, rn2, HIGH - 10), (40, 40, 560), pick(R, PAL["wood_dark"]))
for hh in (180, 470):
    B.box(S.mb(), (rx, rn2 - 10, HIGH + hh), (480, 40, 36), pick(R, PAL["wood"]))
for k in range(12):                                                                                  # twelve empty pegs
    B.box(S.mb(), (rx - 200 + k * 36, rn2 - 40, HIGH + 470), (10, 50, 10), pick(R, PAL["wood_dark"]))
for (x, n, top, r) in ((-2380, 520, HIGH - 40, 110), (-2700, 260, HIGH - 160, 100), (-2960, 620, HIGH - 260, 95)):
    B.cylinder(S.mb(), (x, n, top - 2600), r, 2600, pick(R, PAL["rock"]), segs=9, r_top=r * 0.85)
    B.cylinder(S.mb(), (x, n, top - 10), r * 0.95, 20, pick(R, PAL["stone"]), segs=9)


# ---- wind-bent pines: leaning out of the terraces' west ends, and on the rock behind and east
def bent_pine(mbs, base, height, radius, lean):
    mt, ml = mbs
    x, n, z = base
    lx, ln = lean
    trunk = [(x + lx * t ** 1.7, n + ln * t ** 1.7, z + height * t) for t in (0.0, 0.25, 0.5, 0.75)]
    B.tube(mt, [(x, n, z - 40)] + trunk[1:], [radius * 0.13, radius * 0.11, radius * 0.09, radius * 0.07],
           pick(R, PAL["bark"]), sides=6)
    for t in range(3):
        f = 0.25 + 0.22 * t
        c = (x + lx * f ** 1.7, n + ln * f ** 1.7, z + height * f)
        B.cone(ml, c, radius * (1.0 - 0.25 * t), height * (0.42 - 0.06 * t), pick(R, PAL["leaf_dark"] + PAL["leaf"][:2]),
               segs=9, tip_offset=(lx * 0.45, ln * 0.45))


for (x, n, h, lean) in ((WEST - 40, W12 + 60, MID, (-420, -60)), (WEST - 40, W34 + 60, HIGH, (-380, -40)),
                        (WEST - 40, -60, UP, (-360, 40))):
    bent_pine((S.mb(), S.mb()), (x, n, h - 60), R.uniform(700, 850), R.uniform(170, 210), lean)
for (x, n) in S.scatter(40, (-3000, -2400, 5000, 4500), min_dist=260, spacing=380):
    if drop_side(np.array(x), np.array(n)) or (abs(x - TOWER_X) < 600 and n > BACK - 50) or (n < -800 and x < 2700):
        continue
    base = S.on_ground(x, n)
    bent_pine((S.mb(), S.mb()), base, R.uniform(650, 1000), R.uniform(150, 230), (R.uniform(-380, -200), R.uniform(-60, 60)))
for (x, n) in ((2300, -1900), (-1500, -2150), (2100, -700), (-1700, 870)):
    r = R.uniform(80, 140)
    B.rock(S.mb(), S.on_ground(x, n), (r, r * 0.9, r * 0.7), pick(R, PAL["rock"]), R)

S.point("TowerLamp", (tx, BACK - 120, HIGH + 520), power=140.0)
S.point("RainLamp", (RAIN_X - 60, rn, UP + 500), power=140.0)
S.point("LiftLamp", (LIFT_X + 120, -1750, 600), power=100.0)
S.sun(direction=(0.55, 0.30, -0.78), energy=7.0, colour=(1.0, 0.92, 0.82), sky="#b7c3cb", sky_strength=0.7)
S.render()

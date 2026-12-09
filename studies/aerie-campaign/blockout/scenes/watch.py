"""HG_WATCH (31709) -- the Watch Steps, blocked out in Blender on the field's exact camera ("ext", pitch 28).

    blender -b -P studies/aerie-campaign/blockout/scenes/watch.py -- [--spp 32] [--res 100]

(run.py does this with the right steps around it). Reads out/watch/cam.json and out/watch/plan.npz; the shapes come from
plans/watch.py itself, and the far side of the gorge from plans/shrine.py, moved into this room's frame by the plan's
SHRINE_SHIFT, so what stands across the gorge is what the Offering Shrine was built from.

What is here:
  - the ground (bl_block Stage.ground) from the plan's floor heights: the winch ledge (0) under the rim's front-left,
    the rim (350) along the gorge's east lip and the path running on north along it (the long way round), the top
    landing (800) and the path running on east up the spur; the spur's rock rising in strata behind them, low in the
    hollow between the rim and the top landing; the gorge down the left, falling 4000 to the Mist, and in front the
    spur's south face in broad ribbed steps, darker down every face and greying into haze
  - across the gorge (from the Shrine's plan): the saddle's edge and the prow, the massif rising behind it, the two
    near anchor posts, the stub of the cut bridge with its walkway hanging into the gorge, the pulley under the stub
  - the far anchor post on the rim's lip (front piece 10): rope lashings, the axe notches on its east side (this side)
    and the cut rope ends; the cut ropes hanging off the lip into the gorge; a sill stone where the bridge landed
  - the two main cables from the Shrine's pulley across the gorge, sagging low, over a roller at the ledge's lip to the
    WINCH: a drum on two trestles braced into the rock under the rim, the cables wound on it, capstan bars at its south
    end; the basket on the cables just off the lip; grain sacks and an oil jar waiting by the winch, a coil of rope
  - the winch flight cut down from the rim to the ledge (parapets where it stands over the ledge), and the WATCH STEPS
    climbing east from the rim into the top landing, the top landing's west wall faced in dressed stone below
  - on the top landing: the windbreak, an L of dry stone in level courses with coping slabs in its north-west corner,
    the sentry's stool and water jar in its lee; the signal-mirror post on its south side (front piece 11), the mirror
    on its yoke turned back along the Walk toward the monastery, its cover hung on a peg, a faded red pennant at the top
  - waxy plants in the cracks and on the face's ledges, rocks, wind-bent pines on the spur, the Mist below every drop
    (a soft grey, never white)
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hm  # noqa: E402

RM = hm.use_our_rooms()
import bl_block as B  # noqa: E402
import planlib as PL  # noqa: E402
from bl_block import PAL, hexc, pick  # noqa: E402

S = B.Stage("watch")
R = S.rng
PM = S.room.plan()                       # this room's plan: the shapes the walkmesh was cut from
SP = RM.Room("shrine").plan()            # the Offering Shrine's plan: the far side of the gorge
DX, DN, DH = PM.SHRINE_SHIFT
MIST = -4000.0                           # the Mist's surface below the lips (relative to the nearest floor)
MIST_COLS = ["#c9d1d5", "#bcc5cb", "#d0d6d9"]           # soft grey (the Roost's far Mist read near-white)
WAXY = ["#a9b77c", "#b9c48e", "#93a86f", "#c2c79a", "#8fa47a"]
ROPE = ["#cdb08a", "#c2a47e", "#d6bc98"]
CABLE = ["#3e3630"]
FRESH_WOOD = "#ead3ae"                                   # the axe's cuts: the wood under the weathering
FADED_RED = ["#c98a86", "#bf7d7a"]                       # Alexandrian red, faded toward pink by the wind and sun
H_LEDGE, H_RIM, H_TOP = PM.H_LEDGE, PM.H_RIM, PM.H_TOP
H_FAR = SP.H_SADDLE + DH                                 # the Shrine's saddle in this frame


def sh(pts):
    """Points of the Shrine's frame, moved into this room's."""
    return [(float(x) + DX, float(n) + DN) for x, n in pts]


# ---- the far side's shapes (the Shrine's own, moved)
SX, SN = SP.SHRINE
FAR_FLOORS = [sh(SP.SADDLE), sh(PL.rect(-9000, -960, -1370, 50)), sh(PL.rect(SX - 330, SP.SHRINE_FRONT, SX + 330, 620))]
FAR_LOW = [sh(SP.SHELF), sh(SP.CLEFT)]                   # the Windpipe shelf and its cleft (off the picture)
MASSIF_FOOT = sh([(-9000.0, 50.0), (-1380.0, 50.0), (-1250.0, 380.0), (SX - 330, 380.0), (SX - 330, 620.0),
                  (SX + 330, 620.0), (SX + 330, 380.0), (0.0, 380.0)])
MASSIF_EAST = sh([(0.0, 380.0), (60.0, 1300.0), (150.0, 3200.0), (250.0, 16000.0)])
MASSIF = MASSIF_FOOT + MASSIF_EAST[1:] + sh([(-9000.0, 16000.0)])
FAR_TOP = 3000.0                                         # how high the massif stands over the saddle

# ---- this side's shapes: the land east of the gorge's lip and north of the front drop
FRONT = [(-400.0, -2050.0), (PM.X_LEDGE_E, -2050.0), (PM.X_LEDGE_E, PM.LEDGE_N), (PM.X_WALL, -1100.0),
         (1300.0, PM.TOP_S), (2600.0, -1000.0), (9000.0, -900.0)]
WEST = list(PM.LIP[1:])                                  # the lip, south to north (its first point is the gorge's mouth)
MY_EDGE = WEST[::-1] + FRONT                             # the lip north to south, then the front east
MY_LAND = MY_EDGE + [(9000.0, 16100.0)]
PATH_N = [(-790.0, 1700.0), (-380.0, 1700.0), (-470.0, 3400.0), (-890.0, 3400.0)]   # the long way round, on north (350)
PATH_E = [(PM.TOP_E - 20.0, -50.0), (4000.0, 0.0), (4000.0, 450.0), (PM.TOP_E - 20.0, 450.0)]  # on to the gate (800)
FAR_LIPS = [list(p) + [p[0]] for p in FAR_FLOORS[:2] + FAR_LOW] + [MASSIF_EAST]
HOLLOW = (-100.0, -300.0, 700.0, 950.0)                  # between the rim and the top landing: the bank stays low
MY_WEST = WEST[::-1] + [FRONT[0]]                         # the lip on the gorge side, north to the ledge's corner

X0, Z0, CELL = float(S.npz["x0"]), float(S.npz["z0"]), float(S.npz["cell"])
BASE, DIST = S.npz["base"], S.npz["dist"]


def _cell(x, n):
    hh, ww = BASE.shape
    ci = np.clip(((np.asarray(n) - Z0) / CELL).astype(int), 0, hh - 1)
    cj = np.clip(((np.asarray(x) - X0) / CELL).astype(int), 0, ww - 1)
    return ci, cj


def base_at(x, n):
    """The ground's base under (x, n): the nearest floor's height, blended far from the floor (Stage.ground adds it)."""
    ci, cj = _cell(x, n)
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


def soft_box(x, n, box, feather):
    x0, n0, x1, n1 = box
    fx = np.clip(np.minimum(x - x0, x1 - x) / feather + 0.5, 0, 1)
    fn = np.clip(np.minimum(n - n0, n1 - n) / feather + 0.5, 0, 1)
    return fx * fn


def terrain(x, n):
    """The ground's ABSOLUTE height at (x, n), and which kind it is: (z, air, mine, far)."""
    x, n = np.asarray(x, float), np.asarray(n, float)
    b = base_at(x, n)
    ci, cj = _cell(x, n)
    d = DIST[ci, cj]
    far_fl = inside(x, n, FAR_FLOORS)
    far_lo = inside(x, n, FAR_LOW) & ~far_fl
    massif = inside(x, n, [MASSIF]) & ~far_fl & ~far_lo
    mine = inside(x, n, [MY_LAND]) & ~far_fl & ~massif
    air = ~(far_fl | far_lo | massif | mine)
    wob = np.sin(x / 140.0 + np.cos(n / 95.0)) * np.cos(x / 61.0 - n / 77.0)
    fall = np.clip((n - 8000.0) / 1800.0, 0, 1)          # the Heights' back, falling to the Mist again far behind
    # this side: banks rising in strata from the floors, low in the hollow between the rim and the top landing
    amp = 1400.0 - 1250.0 * soft_box(x, n, HOLLOW, 300.0)
    rise = b + amp * stair((d - 40.0) / 650.0, 4) + 55 * wob * np.clip((d - 150) / 300.0, 0, 1)
    rise = np.where(inside(x, n, [PATH_N]), H_RIM, np.where(inside(x, n, [PATH_E]), H_TOP, rise))
    rise = rise * (1 - fall) + (b + MIST) * fall
    # the far side: the saddle and the paths flat, the massif rising behind
    s_m = dist_to(x, n, [MASSIF_FOOT])
    rise_f = H_FAR + FAR_TOP * stair((s_m - 40.0) / 650.0, 6) + 60 * wob * np.clip((s_m - 120) / 300.0, 0, 1)
    rise_f = rise_f * (1 - fall) + (H_FAR + MIST) * fall
    # the gorge and the drop: in steps from every lip down to the Mist
    s_west = dist_to(x, n, [MY_WEST])
    s_front = dist_to(x, n, [FRONT])
    s_far = dist_to(x, n, FAR_LIPS)
    s_gorge = np.minimum(s_west, s_far)
    s_air = np.minimum(s_gorge, s_front)
    top = np.where(s_far < np.minimum(s_west, s_front), H_FAR, b)
    gorge = top + MIST * stair(s_air / 480.0, 6)
    # the spur's south face below the front lips: broad steps, ledges between them, the face ribbed and gullied
    rib = 120 * np.sin(x / 150.0 + 0.7 * np.sin(n / 210.0)) + 55 * np.sin(x / 61.0 + 1.3)
    sf = np.maximum(s_front + rib * np.clip(s_front / 250.0, 0, 1), 0)
    front = b + MIST * stair(sf / 2600.0, 5, riser=0.55)
    w = np.clip((s_gorge - s_front) / 300.0 + 0.5, 0, 1)
    drop = w * front + (1 - w) * gorge
    drop = drop + 50 * wob * np.clip(s_air / 150.0, 0, 1) * np.clip((MIST - (drop - top)) / -600.0, 0, 1)
    z = np.where(far_fl, H_FAR, np.where(far_lo, SP.H_SHELF + DH, np.where(massif, rise_f, np.where(mine, rise, drop))))
    return z, air, mine, (far_fl | far_lo | massif)


def height(d, x, n):
    return terrain(x, n)[0] - base_at(x, n)


def colour(d, x, n):
    z, air, mine, far = terrain(x, n)
    stone, stone2 = hexc(PAL["stone"][0]), hexc(PAL["stone"][4])
    rock, rock2, rock3 = hexc("#77706a"), hexc("#625c57"), hexc("#8a8078")
    mist, mist2 = hexc("#97a2aa"), hexc("#85919a")                    # haze: a soft grey
    mott = (0.5 + 0.5 * np.sin(x / 83.0 + np.cos(n / 117.0) * 2.0))[..., None]
    c_floor = stone * (1 - mott) + stone2 * mott
    band = (0.5 + 0.5 * np.sin(z / 70.0 + np.sin(x / 400.0) * 1.2))[..., None]       # strata, level across the faces
    c_rock = rock * (1 - band) + rock2 * band
    c_rock = np.where((band > 0.9) & (mott > 0.5), rock3, c_rock)
    t = np.clip((np.asarray(d) - 15) / 70.0, 0, 1)[..., None]
    c = c_floor * (1 - t) + c_rock * t
    worn = inside(x, n, FAR_FLOORS + [PATH_N, PATH_E])[..., None]                     # the paths and the far saddle
    c = np.where(worn, c_floor * 0.6 + c_rock * 0.4, c)
    # darker down every face: a vertex well below its highest neighbour is on a face, not a top
    zz = np.where(np.asarray(d) < 60, base_at(x, n), z)                              # the mesh holds the floor there
    if zz.ndim == 2:
        zp = np.pad(zz, 1, mode="edge")
        nb = np.maximum.reduce([zp[:-2, 1:-1], zp[2:, 1:-1], zp[1:-1, :-2], zp[1:-1, 2:]])
        below = np.clip((nb - zz - 60.0) / 300.0, 0, 1)[..., None]
        c = c * (1 - 0.5 * below) + hexc("#57514d") * 0.5 * below
    deep = np.clip((base_at(x, n) - z - 200.0) / 1400.0, 0, 0.8)[..., None]           # the faces going down into the Mist
    swirl = (0.5 + 0.5 * np.sin(x / 400.0 + np.sin(n / 330.0) * 1.7))[..., None]
    c_mist = mist * (1 - swirl) + mist2 * swirl
    return c * (1 - deep) + c_mist * deep


S.ground(height=height, colour=colour, step=35.0, extent=(-8000, -6000, 8000, 15000))
for nm, (x, n) in (("the rim's middle", (-200.0, -400.0)), ("the ledge", (-300.0, -1800.0)),
                   ("the top landing", (1000.0, -600.0)), ("the gorge under the cables", (-850.0, -1130.0)),
                   ("the Shrine's prow", sh([(SP.PROW_E - 100, SP.PROW_MID[1])])[0]),
                   ("the hollow behind the rim", (350.0, 200.0))):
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
# the far pinnacle the Shrine sees up the gorge
B.lathe(S.mb(), [(700, 0), (560, 1900), (420, 3700), (250, 5000), (60, 5400)],
        (sh([(420.0, 11500.0)])[0][0], sh([(420.0, 11500.0)])[0][1], MIST), pick(R, ["#6f7880", "#78818a"]), segs=11,
        wobble=0.12, seed=7, close_top=False)


def slab(mb, pts, thick, col):
    """A flat slab through four (x, n, up) corners, ``thick`` deep downward."""
    p = np.asarray(pts, float)
    v = np.vstack([p, p - np.array([0, 0, thick])])
    mb.add(v, col, quads=[(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)])


def panel(mb, centre, normal, up, w, h, thick, col):
    """A flat rectangle ``w`` x ``h`` facing ``normal``, ``up`` its upward edge direction, ``thick`` behind it."""
    c, nrm, u = (np.asarray(v, float) for v in (centre, normal, up))
    nrm = nrm / np.linalg.norm(nrm)
    u = u - nrm * np.dot(u, nrm)
    u = u / np.linalg.norm(u)
    r = np.cross(u, nrm)
    f = [c + r * sx * w / 2 + u * sy * h / 2 for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    b = [p - nrm * thick for p in f]
    mb.add(f + b, col, quads=[(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)])


def flight(a, b, h0, h1, hw, riser=50.0, col=None):
    """Steps from a at h0 to b at h1: each tread's top at the floor's height at its middle. -> (unit run, yaw)."""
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
        B.box(S.mb(), (p[0], p[1], lo - 40), (L / k * 1.02, 2 * hw + 10, top - lo + 40), col if col is not None
              else pick(R, PAL["stone"]), yaw_deg=yaw)
    return run / L, yaw


def wall_face(a, b, lo, hi, thick=50.0):
    """Dressed stone along a line (x, n) a->b, from height lo to hi, block by block, a coping on top."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = float(np.linalg.norm(b - a))
    yaw = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
    rows = max(1, int(round((hi - lo) / 90.0)))
    k = max(1, int(L // 150))
    for r in range(rows):
        z0 = lo - 20 + r * (hi - lo + 20) / rows
        zh = (hi - lo + 20) / rows
        off = 0.5 if r % 2 else 0.0
        for i in range(k + (1 if off else 0)):
            t0 = max(0.0, (i - off) / k)
            t1 = min(1.0, (i + 1 - off) / k)
            if t1 - t0 < 0.05:
                continue
            p = a + (b - a) * (t0 + t1) / 2
            B.box(S.mb(), (p[0], p[1], z0), (L * (t1 - t0) * 0.96, thick + R.uniform(-6, 6), zh * 0.95),
                  pick(R, PAL["stone"]), yaw_deg=yaw)
    B.box(S.mb(), ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, hi), (L, thick + 30, 24), pick(R, PAL["rock"]), yaw_deg=yaw)


# ---- the winch flight: cut down from the rim to the ledge; parapets where it stands out over the ledge
WA, WB = PM.WINCH_FLIGHT
WD, WYAW = flight(WA, WB, H_RIM, H_LEDGE, 130.0)
WL = np.array([-WD[1], WD[0]])
L_W = float(np.linalg.norm(np.asarray(WB) - np.asarray(WA)))
t_wall = (WA[1] - PM.LEDGE_N) / (WA[1] - WB[1])           # where it leaves the rim
for side in (-1, 1):
    for i in range(8):
        t = t_wall + (1 - t_wall) * (i + 0.5) / 8
        p = np.asarray(WA) + WD * L_W * t + WL * side * 150
        top = H_RIM + (H_LEDGE - H_RIM) * t
        B.box(S.mb(), (p[0], p[1], -30), (L_W * (1 - t_wall) / 8 * 1.02, 40, top + 30 + 95), pick(R, PAL["rock"]),
              yaw_deg=WYAW)

# ---- the Watch Steps: neat dressed treads from the rim up east into the top landing; the landing's west wall faced
SA, SB = PM.STEPS
flight(SA, SB, H_RIM, H_TOP, PM.STEPS_HW, riser=50.0, col=hexc("#a49a8c"))
z_s = PM.Z_STEPS - PM.STEPS_HW - 20.0
wall_face((PM.X_WALL, -1100.0), (PM.X_WALL, z_s), H_RIM, H_TOP)
# the flight's open south side over the rim, dressed: its blocks follow the treads up
k = 9
for i in range(k):
    t0, t1 = i / k, (i + 1) / k
    xa, xb = SA[0] + (PM.X_WALL - SA[0]) * t0, SA[0] + (PM.X_WALL - SA[0]) * t1
    top = H_RIM + (H_TOP - H_RIM) * ((xa + xb) / 2 - SA[0]) / (SB[0] - SA[0])
    B.box(S.mb(), ((xa + xb) / 2, z_s, H_RIM - 20), (xb - xa, 40, top - H_RIM + 20), pick(R, PAL["stone"]))

# ---- the far anchor post (front piece 10): lashings, the axe notches on its east side, the cut rope ends
px, pn = PM.POST
post = S.mb("vc", 10)
POST_TOP = H_RIM + 780.0
B.tube(post, [(px, pn, H_RIM - 40), (px + 15, pn, POST_TOP)], 40, pick(R, PAL["wood_dark"]), sides=8)
B.cone(post, (px + 15, pn, POST_TOP), 46, 70, pick(R, PAL["metal"]), segs=6)
for hh in (200, 640):
    B.cylinder(post, (px + 3 * hh / 200, pn, H_RIM + hh), 46, 34, pick(R, PAL["wood_pale"]), segs=8)
for hh, dn in ((300, -18), (365, 12), (430, -6), (520, 20)):                 # axe notches, on the side facing this way
    B.box(post, (px + 38 + hh / 50.0, pn + dn, H_RIM + hh), (26, 30, 44), hexc(FRESH_WOOD), yaw_deg=R.uniform(-15, 15))
for dn, droop in ((-30, 160), (25, 110), (0, 210)):                         # rope ends at the upper lashing, cut clean
    a0 = (px + 5, pn + dn, H_RIM + 640)
    a1 = (px - 70, pn + dn * 1.5, H_RIM + 640 - droop * 0.6)
    a2 = (px - 95, pn + dn * 1.7, H_RIM + 640 - droop)
    B.tube(post, [a0, a1, a2], 8, pick(R, ROPE), sides=5)
    B.cylinder(post, (a2[0], a2[1], a2[2] - 6), 9, 8, hexc("#f1e2c6"), segs=6)             # the clean cut
# the ropes the post held: cut, hanging off the lip into the gorge just north of the post (clear of the ledge)
for dn, length, out in ((70, 380, 40), (120, 640, 95), (170, 300, 60)):
    top = (PM.LIP[3][0] - 15, pn + dn, H_RIM + 40)
    B.tube(S.mb(), [(px, pn + dn * 0.4, H_RIM + 600 - dn), top, (top[0] - out * 0.6, top[1] + 10, H_RIM - length * 0.5),
                    (top[0] - out, top[1] + 15, H_RIM - length)], 8, pick(R, ROPE), sides=4)
# where the bridge's deck landed: a worn sill stone, flush with the floor
B.box(S.mb(), (PM.POST[0] + 40, pn + 140, H_RIM - 30), (200, 260, 42), pick(R, ["#a89e90"]), yaw_deg=4)

# ---- across the gorge: the Shrine's bridgehead on the prow (its plan's shapes, moved)
HS = H_FAR
PE = SP.PROW_E + DX
PMID = sh([SP.PROW_MID])[0]
POSTS_F = sh(SP.POSTS)
STUB_E = SP.STUB_E + DX
for (qx, qn) in POSTS_F:
    B.tube(S.mb(), [(qx, qn, HS - 40), (qx, qn, HS + 560)], 34, pick(R, PAL["wood_dark"]), sides=8)
    B.cone(S.mb(), (qx, qn, HS + 560), 40, 60, pick(R, PAL["metal"]), segs=6)
    for hh in (150, 430):
        B.cylinder(S.mb(), (qx, qn, HS + hh), 40, 30, pick(R, PAL["wood_pale"]), segs=8)
STUB_Y = HS - 25
for (qx, qn) in POSTS_F:
    B.box(S.mb(), ((qx + STUB_E) / 2, qn, STUB_Y - 70), (STUB_E - qx + 40, 60, 70), pick(R, PAL["wood"]))
xx = PE - 30
while xx < STUB_E:
    span = (POSTS_F[1][1] - POSTS_F[0][1]) + 90 - (R.uniform(30, 120) if xx > STUB_E - 90 else 0)
    B.box(S.mb(), (xx, PMID[1] + R.uniform(-15, 15), STUB_Y), (56, span, 22), pick(R, PAL["wood_pale"]),
          yaw_deg=R.uniform(-4, 4))
    xx += 64
end_x = STUB_E + 10
for side, (qx, qn) in zip((-1, 1), POSTS_F):                                 # the cut walkway hanging like a ladder
    B.tube(S.mb(), [(end_x, qn + 10 * side, STUB_Y), (end_x + 10, qn + 20 * side, STUB_Y - 500),
                    (end_x - 10, qn + 30 * side, STUB_Y - 1000)], 8, pick(R, PAL["wood_pale"]), sides=5)
for k in range(13):
    if R.uniform() < 0.15:
        continue
    B.box(S.mb(), (end_x + R.uniform(-8, 8), PMID[1] + R.uniform(-20, 20), STUB_Y - 60 - k * 72),
          (22, (POSTS_F[1][1] - POSTS_F[0][1]) + 40, 56), pick(R, PAL["wood_pale"]), yaw_deg=R.uniform(-10, 10))
for (qx, qn), length in zip(POSTS_F, (650, 420)):                            # the cut hand ropes
    B.tube(S.mb(), [(qx, qn, HS + 470), ((qx + STUB_E - 20) / 2, qn, HS + 380), (STUB_E - 20, qn, HS + 330),
                    (STUB_E - 5, qn + 10, HS + 330 - length)], 6, pick(R, PAL["wood_pale"]), sides=4)
PUL = np.array([STUB_E - 60.0, PMID[1], STUB_Y - 230])                      # the pulley under the stub
B.box(S.mb(), (PE - 20, PMID[1], STUB_Y - 300), (60, 140, 160), pick(R, PAL["metal"]))
B.tube(S.mb(), [(PE, PMID[1], STUB_Y - 230), tuple(PUL)], 14, pick(R, PAL["metal"]), sides=6)
B.tube(S.mb(), [(PUL[0] + 70 * math.cos(a), PUL[1], PUL[2] + 70 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 17)],
       16, pick(R, PAL["wood"]), sides=6)

# ---- the winch on the ledge, braced into the rock under the rim, the two cables wound on its drum
wx, wn = PM.WINCH
AX = 150.0                                                                   # the drum's axle height
DRUM_N0, DRUM_N1 = wn - 110.0, wn + 110.0
B.tube(S.mb(), [(wx, DRUM_N0, AX), (wx, DRUM_N1, AX)], 72, pick(R, PAL["wood"]), sides=12)
for zz in (DRUM_N0, DRUM_N1):                                                # flanges
    B.tube(S.mb(), [(wx, zz - 10, AX), (wx, zz + 10, AX)], 108, pick(R, PAL["wood_dark"]), sides=12)
CAB_N = (wn - 45.0, wn + 45.0)                                               # the two cables' windings
for cz in CAB_N:
    B.tube(S.mb(), [(wx, cz - 30, AX), (wx, cz + 30, AX)], 84, pick(R, CABLE), sides=12)
B.tube(S.mb(), [(wx, DRUM_N0 - 90, AX), (wx, DRUM_N1 + 30, AX)], 14, pick(R, PAL["metal"]), sides=6)   # the axle
for zz in (DRUM_N0 - 35, DRUM_N1 + 25):                                      # the trestles
    for sx in (-1, 1):
        B.tube(S.mb(), [(wx + sx * 120, zz, -10), (wx + sx * 20, zz, AX + 40)], 15, pick(R, PAL["wood_dark"]), sides=6)
    B.box(S.mb(), (wx, zz, AX + 30), (90, 40, 40), pick(R, PAL["wood_dark"]))
for sx in (-1, 1):                                                           # braces into the rock under the rim
    B.tube(S.mb(), [(wx + sx * 30, DRUM_N1 + 25, AX + 50), (wx + sx * 140, PM.LEDGE_N + 15, 300)], 13,
           pick(R, PAL["wood_dark"]), sides=6)
    B.box(S.mb(), (wx + sx * 140, PM.LEDGE_N + 5, 285), (40, 30, 30), pick(R, PAL["metal"]))
hub = (wx, DRUM_N0 - 80)                                                     # capstan bars in the hub at its south end
B.tube(S.mb(), [(hub[0], hub[1] - 20, AX), (hub[0], hub[1] + 20, AX)], 34, pick(R, PAL["wood_dark"]), sides=8)
for j in range(6):
    a = j * math.pi / 3 + 0.3
    B.tube(S.mb(), [(hub[0] + 30 * math.cos(a), hub[1], AX + 30 * math.sin(a)),
                    (hub[0] + 140 * math.cos(a), hub[1], AX + 140 * math.sin(a))], 9, pick(R, PAL["wood_pale"]), sides=5)
# the roller at the lip the cables run over, on two stakes
lip_x = -560.0
for zz in (wn - 110, wn + 110):
    B.tube(S.mb(), [(lip_x + 20, zz, -20), (lip_x + 20, zz, 115)], 16, pick(R, PAL["wood_dark"]), sides=6)
B.tube(S.mb(), [(lip_x + 20, wn - 120, 90), (lip_x + 20, wn + 120, 90)], 26, pick(R, PAL["wood_pale"]), sides=8)
# the two main cables: from the Shrine's pulley across the gorge, sagging low, over the roller and onto the drum
ROLL = [np.array([lip_x + 20, cz, 116.0]) for cz in CAB_N]
for dn, roll, cz in zip((-45, 45), ROLL, CAB_N):
    a = PUL + np.array([0.0, dn, -40.0])
    pts = [tuple(a + (roll - a) * t - np.array([0, 0, 240 * math.sin(math.pi * t)])) for t in np.linspace(0, 1, 17)]
    B.tube(S.mb(), pts, 7, pick(R, CABLE), sides=5)
    B.tube(S.mb(), [tuple(roll), (wx - 70, cz, AX + 45)], 7, pick(R, CABLE), sides=5)
# the basket on the cables, drawn up near this side and left there (where the Shrine's picture shows it)
t_bk = 0.66
cab = [PUL + np.array([0.0, dn, -40.0]) + (roll - PUL - np.array([0.0, dn, -40.0])) * t_bk
       - np.array([0, 0, 240 * math.sin(math.pi * t_bk)]) for dn, roll in zip((-45, 45), ROLL)]
mid = (cab[0] + cab[1]) / 2
bk = (mid[0], mid[1], mid[2] - 230)
B.tube(S.mb(), [tuple(cab[0]), (bk[0], bk[1], bk[2] + 110), tuple(cab[1])], 4, pick(R, PAL["wood_pale"]), sides=4)
B.box(S.mb(), (mid[0], mid[1], mid[2] - 20), (60, 110, 30), pick(R, PAL["metal"]))           # its trolley
B.lathe(S.mb(), [(70, 0), (85, 50), (90, 110)], bk, pick(R, PAL["thatch"]), segs=12, close_top=False)
print(f"BASKET at ({bk[0]:.0f}, {bk[1]:.0f}), its rim at {bk[2] + 110:.0f}")
# waiting by the winch: grain sacks, an oil jar, a coil of rope
for (ox, on) in ((-235, -1210), (-180, -1240), (-210, -1290), (-200, -1225)):
    B.blob(S.mb(), (ox, on, 70 if on != -1225 else 150), (62, 50, 64), pick(R, ["#c8b48a", "#bca47a", "#d4c098"]), R,
           lump=0.15)
B.lathe(S.mb(), [(30, 0), (52, 40), (55, 90), (32, 130), (20, 150), (26, 160)], (-185.0, -1340.0, -5),
        pick(R, ["#8a5a3a", "#7a4e34"]), segs=10)
for j in range(4):
    B.tube(S.mb(), [(-300 + 75 * math.cos(a), -1345 + 75 * math.sin(a), 10 + j * 14) for a in np.linspace(0, 2 * math.pi, 15)],
           10, pick(R, ROPE), sides=5)

# ---- the windbreak: an L of dry stone in the top landing's north-west corner, level courses, coping slabs on top


def dry_wall(pts, z0, courses=5, course_h=50.0, thick=100.0):
    """A dry-stone wall along a polyline of (x, n) points: level courses, every other one starting on a half stone."""
    for a, b in zip(pts[:-1], pts[1:]):
        a, b = np.asarray(a, float), np.asarray(b, float)
        L = float(np.linalg.norm(b - a))
        d = (b - a) / L
        yaw = math.degrees(math.atan2(d[1], d[0]))
        for c in range(courses):
            s0, first = 0.0, True
            while s0 < L - 20:
                ln = min(60.0 if (first and c % 2) else 120.0, L - s0)
                p = a + d * (s0 + ln / 2)
                B.box(S.mb(), (p[0], p[1], z0 - 10 + c * course_h), (ln - 6, thick - c * 4, course_h - 4),
                      pick(R, ["#a69c8e", "#9c9284", "#b0a698", "#a09686"], jitter=0.04), yaw_deg=yaw)
                s0 += ln
                first = False
        for s0 in np.arange(0.0, L - 40, 140.0):
            p = a + d * min(s0 + 70, L - 67)
            B.box(S.mb(), (p[0], p[1], z0 - 10 + courses * course_h), (134, thick + 20, 26),
                  pick(R, ["#8a8278", "#948a7e"]), yaw_deg=yaw)


dry_wall(PM.WINDBREAK, H_TOP)
B.box(S.mb(), (685.0, 250.0, H_TOP), (80, 80, 90), pick(R, PAL["wood"]))                      # the sentry's stool
B.lathe(S.mb(), [(28, 0), (45, 40), (40, 90), (20, 110)], (680.0, 170.0, H_TOP), pick(R, ["#9a6a46"]), segs=10)

# ---- the signal-mirror post (front piece 11): the mirror on its yoke turned back toward the monastery
mx, mn = PM.MIRROR
mpost = S.mb("vc", 11)
MTOP = H_TOP + 700.0
B.tube(mpost, [(mx, mn, H_TOP - 40), (mx, mn, MTOP)], 30, pick(R, PAL["wood_dark"]), sides=8)
B.cylinder(mpost, (mx, mn, H_TOP - 10), 70, 60, pick(R, PAL["stone"]), segs=8)                # its footing
face_dir = np.array([math.cos(math.radians(195.0)), math.sin(math.radians(195.0)), 0.0])     # west, back along the Walk
side_dir = np.array([-face_dir[1], face_dir[0], 0.0])
for s in (-1, 1):                                                                            # the yoke's arms
    arm = np.array([mx, mn, MTOP - 30]) + side_dir * s * 125
    B.tube(mpost, [(mx, mn, MTOP - 30), tuple(arm), tuple(arm + np.array([0, 0, 160]))], 12, pick(R, PAL["metal"]), sides=6)
tilt = math.radians(14.0)
normal = face_dir * math.cos(tilt) + np.array([0, 0, 1.0]) * math.sin(tilt)
mc = np.array([mx, mn, MTOP + 130])
panel(mpost, mc - normal * 8, normal, (0, 0, 1), 230, 230, 24, pick(R, PAL["wood_dark"]))  # its frame
panel(S.mb("vc_gloss", 11), mc + normal * 4, normal, (0, 0, 1), 196, 196, 8, hexc("#cdd6db"))  # the glass
B.tube(mpost, [tuple(mc - normal * 20 - np.array([0, 0, 140])), (mx + 10, mn - 10, H_TOP + 300)], 5, pick(R, ROPE),
       sides=4)                                                                              # the tilting cord
B.box(mpost, (mx + 12, mn - 12, H_TOP + 290), (20, 50, 14), pick(R, PAL["metal"]))           # its cleat
B.tube(mpost, [(mx + 25, mn, H_TOP + 470), (mx + 40, mn - 8, H_TOP + 340)], 30, pick(R, ["#b8ae96", "#c4b9a0"]),
       sides=6)                                                                              # the cover, hung on a peg
B.tube(mpost, [(mx, mn, MTOP), (mx, mn, MTOP + 230)], 8, pick(R, PAL["wood_dark"]), sides=5)  # the pennant staff
for j in range(4):
    B.box(mpost, (mx + 50 + j * 80, mn + 4, MTOP + 190 - j * 18), (90, 5, 56 - j * 10), pick(R, FADED_RED),
          yaw_deg=R.uniform(-8, 8))

# ---- rocks, waxy plants in the cracks, wind-bent pines on the spur


def waxy(pos, size):
    x, n, z = pos
    for j in range(int(R.integers(3, 6))):
        a = R.uniform(0, 2 * math.pi)
        rr = size * R.uniform(0.35, 0.7)
        B.blob(S.mb(), (x + math.cos(a) * size * 0.5, n + math.sin(a) * size * 0.5, z + rr * 0.3), (rr, rr, rr * 0.55),
               pick(R, WAXY), R, lump=0.2)


for (x, n) in S.scatter(60, (-1000, -2200, 3000, 3500), min_dist=60, max_dist=1100, spacing=170):
    m = terrain(np.array(x), np.array(n))
    if not m[2]:
        continue
    z = S.ground_at(x, n)
    if z > H_TOP + 1600 or z < -100:
        continue
    waxy((x, n, z), R.uniform(45, 85))
for (x, n) in S.scatter(40, (-600, -3200, 3000, -1000), min_dist=150, max_dist=1400, spacing=200):    # on the face's ledges
    z = S.ground_at(x, n)
    if not terrain(np.array(x), np.array(n))[1] or not -1300 < z - float(base_at(x, n)) < -150:
        continue
    waxy((x, n, z), R.uniform(55, 95))
for (x, n) in ((-520, 300), (-520, 900), (120, 250), (480, 450), (1380, 560), (-480, -1950), (100, -1960)):
    if S.dist_at(x, n) > 40:
        waxy(S.on_ground(x, n), R.uniform(50, 80))
for (x, n) in ((-180, 700), (300, 600), (1500, 700), (1450, -900), (-350, 1650)):
    if S.dist_at(x, n) > 60:
        r = R.uniform(70, 130)
        B.rock(S.mb(), S.on_ground(x, n), (r, r * 0.9, r * 0.7), pick(R, PAL["rock"]), R)
for (x, n) in S.scatter(18, (-1500, 300, 4000, 5000), min_dist=380, max_dist=2500, spacing=500):
    m = terrain(np.array(x), np.array(n))
    if not (m[2] or m[3]):
        continue
    z = S.ground_at(x, n)
    if not H_RIM + 500 < z < H_TOP + 1800:
        continue
    B.pine((S.mb(), S.mb()), (x, n, z), R.uniform(420, 650), R.uniform(110, 170), R)

S.sun(direction=(0.55, 0.30, -0.78), energy=7.0, colour=(1.0, 0.92, 0.82), sky="#b7c3cb", sky_strength=0.7)
S.render()

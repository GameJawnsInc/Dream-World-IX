"""HG_LEDGE (31705) -- the Long Ledge, blocked out in Blender on the field's exact camera ("ext_wide": pitch 28,
768 x 448, scrolling sideways).

    blender -b -P studies/aerie-campaign/blockout/scenes/ledge.py -- [--spp 32] [--res 100]

(run.py does this with the right steps around it). Reads out/ledge/cam.json and out/ledge/plan.npz; the shapes come
from plans/ledge.py itself (the walk's segments, the rock floors, the massif and its cleft).

What is here:
  - the ground (bl_block Stage.ground) with ``deck=``: everything that is not rock -- the open air in front of the face,
    the cleft, and the cells under the plank walk and the stringer -- is DECK, so the drop runs on under the planks
    instead of standing them on rock. The face falls 4000 to the Mist and fades into it as it goes down
  - the massif: the cliff rising behind the walk to the top of the picture, split by the cleft at the back of the bay;
    through the cleft, the Mist sea far below and beyond, and a far pinnacle
  - the plank walk: planks on two runners, joists pegged into the face, struts down to the rock below, a rope rail on
    the drop side (front piece 10) with a Burmecian rag tied to its first post
  - the collapsed section: the one surviving stringer across the cleft's mouth with broken plank stubs on it; the
    other stringer hanging down into the cleft; a plank dangling off the walk's broken end
  - the bare shelf (no rail; a sheared post stub where the bridge was anchored), waxy plants in the cracks of the face
    and along the shelves, the way-marker cairn on the east landing, small pines growing out of the cliff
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

S = B.Stage("ledge")
R = S.rng
PM = S.room.plan()                       # the plan module: the shapes the walkmesh was cut from
MIST = -4000.0                           # the Mist's surface below the shelf
TOP = 3300.0                             # how high the cliff stands over the walk
MIST_COLS = ["#dfe4e6", "#c9d1d5", "#e9ecec"]
WAXY = ["#a9b77c", "#b9c48e", "#93a86f", "#c2c79a", "#8fa47a"]

ROCK_FLOORS = [PM.A_SOLID, PM.D_QUAD, PM.E_SOLID]
MASSIFS = [PM.WEST_MASSIF, PM.EAST_MASSIF]
# the massif's faces toward the open air (its far edges are left out: they are only the mesh's border)
MASSIF_FACES = [PM.WEST_MASSIF[:6], [PM.EAST_MASSIF[i] for i in (4, 5, 6, 0, 1, 2)]]
ROCK_FACES = [[(-9000.0, -1400.0), (-1850.0, -1400.0), (-1850.0, -750.0)],          # the west landing's lip and end
              [PM.D_QUAD[3], PM.D_QUAD[0], PM.D_QUAD[1]],                           # the bare shelf's end and lip
              [(1450.0, -700.0), (1450.0, -1400.0), (9000.0, -1400.0)]]             # the east landing's end and lip


def inside(x, n, polys):
    m = np.zeros(np.broadcast(x, n).shape, bool)
    for p in polys:
        m |= PL._inside_poly(x, n, p)
    return m


def dist_to(x, n, lines):
    """Distance from each (x, n) to the nearest of a set of polylines."""
    x, n = np.asarray(x, float), np.asarray(n, float)
    best = np.full(np.broadcast(x, n).shape, np.inf)
    for line in lines:
        for a, b in zip(line[:-1], line[1:]):
            best = np.minimum(best, PL._point_seg_dist(x, n, a, b))
    return best


def is_air(x, n):
    """Open air: neither the massif nor a rock floor (the plank walk and the stringer are air with a deck over it)."""
    return ~(inside(x, n, MASSIFS) | inside(x, n, ROCK_FLOORS))


def stair(u, k, riser=0.6):
    """A cliff's profile on u in [0, 1]: k risers, each rising over the first ``riser`` of its step and then a ledge."""
    v = np.clip(u, 0, 1) * k
    i = np.minimum(np.floor(v), k - 1)
    f = np.clip((v - i) / riser, 0, 1)
    return (i + f * f * (3 - 2 * f)) / k


def cleft_weight(x, n):
    """1 inside the cleft (its walls stand sheer), 0 out in the bay and along the walk."""
    return np.clip(1 - np.abs(x + 575.0) / 650.0, 0, 1) * np.clip((n - 150.0) / 250.0, 0, 1)


def raw_height(x, n):
    """The land before Stage.ground adds the nearest floor's height: rock floors at 0, the massif stepping up in strata
    from its foot (sheer in the cleft), the open air stepping down from every lip toward the Mist."""
    x, n = np.asarray(x, float), np.asarray(n, float)
    air = is_air(x, n)
    massif = inside(x, n, MASSIFS)
    s_air = dist_to(x, n, MASSIF_FACES + ROCK_FACES)
    s_rock = dist_to(x, n, MASSIF_FACES)
    w = cleft_weight(x, n)
    wob = np.sin(x / 140.0 + np.cos(n / 95.0)) * np.cos(x / 61.0 - n / 77.0)
    drop = MIST * stair(s_air / (480.0 * (1 - w) + 260.0 * w), 6)
    drop = drop + 50 * wob * np.clip(s_air / 150.0, 0, 1) * np.clip((MIST - drop) / -600.0, 0, 1)
    rise = TOP * stair((s_rock - 40.0) / (650.0 * (1 - w) + 240.0 * w), 6)
    rise = rise + 60 * wob * np.clip((s_rock - 120) / 300.0, 0, 1)                 # the face's knuckles
    fall = np.clip((n - PM.BACK_N) / 900.0, 0, 1)                                  # behind the ridge, down again
    rise = rise * (1 - fall) + MIST * fall
    return np.where(air, drop, np.where(massif, rise, 0.0))


def height(d, x, n):
    return raw_height(x, n)


def colour(d, x, n):
    z = raw_height(x, n)
    stone, stone2 = hexc(PAL["stone"][0]), hexc(PAL["stone"][4])
    rock, rock2, rock3 = hexc("#77706a"), hexc("#625c57"), hexc("#8a8078")
    mist, mist2 = hexc("#cfd7dc"), hexc("#b4bfc7")
    mott = (0.5 + 0.5 * np.sin(x / 83.0 + np.cos(n / 117.0) * 2.0))[..., None]
    c_floor = stone * (1 - mott) + stone2 * mott
    band = (0.5 + 0.5 * np.sin(z / 70.0 + np.sin(x / 400.0) * 1.2))[..., None]       # strata, level across the face
    c_rock = rock * (1 - band) + rock2 * band
    c_rock = np.where((band > 0.9) & (mott > 0.5), rock3, c_rock)
    t = np.clip((np.asarray(d) - 15) / 70.0, 0, 1)[..., None]
    c = c_floor * (1 - t) + c_rock * t
    deep = np.clip((-z - 450.0) / 2100.0, 0, 0.9)[..., None]                          # the face going down into the Mist
    swirl = (0.5 + 0.5 * np.sin(x / 400.0 + np.sin(n / 330.0) * 1.7))[..., None]
    c_mist = mist * (1 - swirl) + mist2 * swirl
    return c * (1 - deep) + c_mist * deep


# deck = every open-air cell: under the planks and the stringer the drop runs on (the feature's first use in a render)
S.ground(height=height, colour=colour, step=35.0, extent=(-8000, -6000, 8000, 15000), deck=is_air)
for nm, (x, n) in (("the plank walk's middle", PM.PEGS), ("the stringer's middle", ((PM.C0[0] + PM.C1[0]) / 2, PM.C0[1]))):
    print(f"DECK CHECK: ground under {nm} at {S.ground_at(x, n):.0f}, the floor at {S.floor_at(x, n):.0f}")

# ---- the Mist: puffs on its surface far below, and banks of it lapping at the foot of the faces (never near the
# floor: lumps there read as snow)
for (x, n) in S.scatter(170, (-8000, -6000, 8000, 15000), min_dist=500, spacing=650):
    if S.ground_at(x, n) > MIST + 600:
        continue
    B.blob(S.mb(), (x, n, S.ground_at(x, n) + R.uniform(-60, 160)), (R.uniform(500, 1000), R.uniform(400, 800),
           R.uniform(100, 230)), pick(R, MIST_COLS), R, lump=0.3)
for (x, n) in S.scatter(90, (-6000, -4000, 6000, 3000), min_dist=250, max_dist=2500, spacing=330):
    g = S.ground_at(x, n)
    if not (MIST + 100 < g < MIST + 1300) or not is_air(np.array(x), np.array(n)):
        continue
    B.blob(S.mb(), (x, n, g + R.uniform(150, 450)), (R.uniform(350, 700), R.uniform(300, 550), R.uniform(140, 280)),
           pick(R, MIST_COLS), R, lump=0.35)

# ---- a far pinnacle, seen through the cleft
for k, (x, n, r, h) in enumerate([(-650.0, 9500.0, 650.0, 5200.0)]):
    B.lathe(S.mb(), [(r, 0), (r * 0.8, h * 0.35), (r * 0.6, h * 0.7), (r * 0.35, h * 0.95), (60, h)], (x, n, MIST - 200),
            pick(R, ["#6f7880", "#78818a"]), segs=11, wobble=0.12, seed=7 + k, close_top=False)


def floor_h(x, n):
    return S.floor_at(x, n)


def along(p0, d, t):
    return (p0[0] + d[0] * t, p0[1] + d[1] * t)


# ---- the plank walk (deck over the drop): planks on two runners, joists pegged into the face, struts below
BD, BL = PM.B_DIR, PM.B_LEFT
YAW_B = math.degrees(math.atan2(BD[1], BD[0]))
B_LEN = float(np.hypot(PM.B1[0] - PM.B0[0], PM.B1[1] - PM.B0[1]))
T_START = (-1850.0 - PM.B0[0]) / BD[0] - 40                 # where the walk leaves the west landing's rock
T_END = B_LEN - 40                                          # its broken end at the cleft
k = 0
t = T_START
while t < T_END:
    c = along(PM.B0, BD, t)
    h = floor_h(*c)
    broken = t > T_END - 230
    if broken and R.uniform() < 0.35:                       # a plank gone at the broken end
        t += 72
        continue
    yaw = YAW_B + (R.uniform(-9, 9) if broken else R.uniform(-1.5, 1.5))
    span = 2 * PM.HW_B + 30 - (R.uniform(40, 140) if broken else 0)
    B.box(S.mb(), (c[0], c[1], h - 26), (62, span, 26), pick(R, PAL["wood_pale"]), yaw_deg=yaw)
    t += 72
    k += 1
for side in (-1, 1):                                        # the runners
    for t in np.arange(T_START, T_END - 60, 180):
        c = along(PM.B0, BD, t + 90)
        c = (c[0] + BL[0] * side * 105, c[1] + BL[1] * side * 105)
        B.box(S.mb(), (c[0], c[1], floor_h(*c) - 26 - 58), (186, 46, 58), pick(R, PAL["wood"]), yaw_deg=YAW_B)
for t in np.arange(T_START + 60, T_END - 40, 260):          # joists out of the face, pegs, struts down to the rock
    c = along(PM.B0, BD, t)
    h = floor_h(*c)
    back = (c[0] + BL[0] * (PM.HW_B + 70), c[1] + BL[1] * (PM.HW_B + 70))
    front = (c[0] - BL[0] * (PM.HW_B + 20), c[1] - BL[1] * (PM.HW_B + 20))
    B.tube(S.mb(), [(back[0], back[1], h - 115), (front[0], front[1], h - 115)], 26, pick(R, PAL["wood_dark"]), sides=6)
    B.tube(S.mb(), [(front[0], front[1], h - 120), (back[0] - BL[0] * 40, back[1] - BL[1] * 40, h - 640)], 20,
           pick(R, PAL["wood_dark"]), sides=6)
    face = (c[0] + BL[0] * (PM.HW_B + 8), c[1] + BL[1] * (PM.HW_B + 8))
    for dh in (-115, -640):
        B.cylinder(S.mb(), (face[0], face[1], h + dh - 30), 34, 60, pick(R, PAL["metal"]), segs=6)    # iron-capped pegs

# the rail on the drop side (front piece 10): posts on the outer runner, two ropes, a rag on the first post
rail = S.mb("vc", 10)
(r0, r1) = PM.RAIL
r0, r1 = np.asarray(r0), np.asarray(r1)
L = float(np.linalg.norm(r1 - r0))
posts = [r0 + (r1 - r0) * f for f in np.linspace(0, 1, max(2, int(L // 230) + 1))]
for p in posts:
    h = floor_h(*p)
    B.tube(rail, [(p[0], p[1], h - 80), (p[0], p[1], h + 270)], 15, pick(R, PAL["wood_dark"]), sides=6)
for hh, sag in ((245, 26), (140, 18)):
    pts = []
    for i in range(len(posts) - 1):
        for f in np.linspace(0, 1, 5)[:-1]:
            p = posts[i] + (posts[i + 1] - posts[i]) * f
            pts.append((p[0], p[1], floor_h(*p) + hh - sag * math.sin(math.pi * f)))
    pts.append((posts[-1][0], posts[-1][1], floor_h(*posts[-1]) + hh))
    B.tube(rail, pts, 6, pick(R, PAL["wood_pale"]), sides=4)
p = posts[0]
h = floor_h(*p)
B.tube(rail, [(p[0], p[1], h + 260), (p[0] - 20, p[1] + 10, h + 470)], 12, pick(R, PAL["wood_dark"]), sides=5)
for j in range(3):                                          # a Burmecian rag, blown east along the walk
    B.box(rail, (p[0] + 40 + j * 46, p[1] + 8 + j * 12, h + 395 - j * 22), (52, 6, 60 - j * 12), pick(R, PAL["cloth_blue"]),
          yaw_deg=YAW_B + R.uniform(-15, 15))

# ---- the collapsed section: one stringer left across the cleft's mouth, plank stubs on it, the other one fallen
c0, c1 = np.asarray(PM.C0), np.asarray(PM.C1)
mid = (c0 + c1) / 2
cl = float(np.linalg.norm(c1 - c0))
B.box(S.mb(), (mid[0], mid[1], -118), (cl + 60, 190, 108), pick(R, PAL["wood"]), yaw_deg=0.0)
for xx in np.arange(c0[0] + 140, c1[0] - 120, 95):           # stubs of the planks that were nailed across it
    if R.uniform() < 0.4:
        continue
    lo, hi = R.uniform(70, 150), R.uniform(60, 170)
    B.box(S.mb(), (xx, mid[1] + (hi - lo) / 2, -14), (56, lo + hi, 18), pick(R, PAL["wood_pale"]), yaw_deg=R.uniform(-12, 12))
B.tube(S.mb(), [(PM.D0[0] - 40, 300, -100), (-430, 520, -900), (-560, 700, -1700)], 48, pick(R, PAL["wood"]), sides=4)
end = np.asarray(PM.B1) - np.asarray(BD) * 40
for dx, length in ((-30, 480), (60, 300)):                  # ropes and a plank hanging off the walk's broken end
    top = (end[0] + dx * BL[0] - BL[0] * 60, end[1] + dx * BL[1] - BL[1] * 60, -40)
    bot = (top[0] + 20, top[1] - 10, -40 - length)
    B.tube(S.mb(), [top, bot], 5, pick(R, PAL["wood_pale"]), sides=4)
B.box(S.mb(), (end[0] - BL[0] * 30, end[1] - BL[1] * 30, -40 - 480 - 260), (60, 18, 260), pick(R, PAL["wood_pale"]),
      yaw_deg=YAW_B + 20)

# the bare shelf: no rail at all; a sheared post stub where the bridge was anchored
stub = np.asarray(PM.D_QUAD[0]) + np.asarray(PM.D_DIR) * 70 + np.asarray(PM.D_LEFT) * 30
B.cylinder(S.mb(), (stub[0], stub[1], floor_h(*stub) - 10), 30, 95, pick(R, PAL["wood_dark"]), segs=7)

# ---- the cairn on the east landing: flat stones against the cliff, a stick with a blue rag
cx, cn = PM.CAIRN
base = S.ground_at(cx, cn)
z = base - 10
for j, r in enumerate((130, 115, 100, 86, 70, 54)):
    hh = R.uniform(55, 75)
    B.blob(S.mb(), (cx + R.uniform(-10, 10), cn + R.uniform(-8, 8), z + hh * 0.5), (r, r * 0.85, hh * 0.55),
           pick(R, PAL["stone"]), R, lump=0.12)
    z += hh * 0.8
B.tube(S.mb(), [(cx, cn, z - 40), (cx + 15, cn, z + 260)], 9, pick(R, PAL["wood_dark"]), sides=5)
B.box(S.mb(), (cx + 70, cn - 4, z + 170), (110, 6, 70), pick(R, PAL["cloth_blue"]), yaw_deg=10)
for (x, n) in ((2350, -680), (1600, -1330), (-2450, -720), (-2000, -730)):
    r = R.uniform(70, 140)
    B.rock(S.mb(), S.on_ground(x, n), (r, r * 0.9, r * 0.7), pick(R, PAL["rock"]), R)


# ---- waxy plants: fat pale rosettes in the cracks of the face and where the shelves meet the wall
def waxy(pos, size):
    x, n, z = pos
    for j in range(int(R.integers(3, 6))):
        a = R.uniform(0, 2 * math.pi)
        rr = size * R.uniform(0.35, 0.7)
        B.blob(S.mb(), (x + math.cos(a) * size * 0.5, n + math.sin(a) * size * 0.5, z + rr * 0.3), (rr, rr, rr * 0.55),
               pick(R, WAXY), R, lump=0.2)


for (x, n) in S.scatter(60, (-4000, -1200, 4000, 1600), min_dist=60, max_dist=900, spacing=170):
    if not inside(np.array(x), np.array(n), MASSIFS):
        continue
    z = S.ground_at(x, n)
    if z > 2600:
        continue
    waxy((x, n, z), R.uniform(45, 85))
for (x, n) in ((300, -160), (690, -250), (1100, -530), (-2300, -770), (1900, -720), (2200, -730)):
    z = S.ground_at(x, n + 60)
    waxy((x, n + 60, z), R.uniform(55, 80))
for (x, n) in S.scatter(18, (-4000, -2600, 4000, 900), min_dist=30, max_dist=260, spacing=260):
    if not is_air(np.array(x), np.array(n)):
        continue
    z = S.ground_at(x, n)
    if -900 < z < -150:
        waxy((x, n, z), R.uniform(45, 75))                  # clinging just under the lips

# ---- small pines growing out of the cliff, wind-bent away from the drop
for (x, n) in S.scatter(14, (-4500, -800, 4500, 2500), min_dist=380, max_dist=1400, spacing=600):
    if not inside(np.array(x), np.array(n), MASSIFS):
        continue
    z = S.ground_at(x, n)
    if not 700 < z < 2600:
        continue
    B.pine((S.mb(), S.mb()), (x, n, z), R.uniform(420, 650), R.uniform(110, 170), R)

S.sun(direction=(0.55, 0.30, -0.78), energy=7.0, colour=(1.0, 0.92, 0.82), sky="#b7c3cb", sky_strength=0.7)
S.render()

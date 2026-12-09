"""HG_ROOST (31708) -- the Roost, blocked out in Blender on the field's exact camera ("ext_wide": pitch 28, 768 x 448,
scrolling sideways).

    blender -b -P studies/aerie-campaign/blockout/scenes/roost.py -- [--spp 32] [--res 100]

(run.py does this with the right steps around it). Reads out/roost/cam.json and out/roost/plan.npz; the shapes come from
plans/roost.py itself (the face, the mouth and its passage, the floor's lip, the bays, the pillar, the shelf, the perch).

What is here:
  - the ground (bl_block Stage.ground) from the plan's floor heights: the Hen's floor (0) in the bowl, the shelf climbing
    east to the landing (350) and the path running on east off the picture; the buttress on the left and the nesting
    cliffs behind, rising in strata, each stratum a shelf (high over the west half, stepping down eastward); two bays in
    the cliffs' foot, a low knuckle (230) at the back-left for the red nest and a ledge (260) at the back-right for the
    pillar; in front the lip, the drop falling 4000 to the Mist; behind the low right cliff the land falls to the Mist
    sea, far off, pinnacles standing in it. Nothing walkable stands over open air, so no deck
  - the Windpipe's mouth in the buttress: a passage running back into the rock, darker the further in, a black wall at
    its end, under a rock arch at the face and the rock roofing the passage behind it (front piece 10)
  - nests on the shelves, woven from twigs and scavenged cloth (linen, sacking, Burmecian blue, a little red), the rock
    streaked white under each; the RED NEST on the knuckle at the floor's back-left, its red strips hanging down the
    knuckle's face; nests on knuckles just under the front lip; the PERCH, a spire standing up out of the gorge at the
    front-right with a nest on its top
  - the PILLAR at the back-right, and on it the Stormroc's GREAT NEST: timbers, sticks, rope, the broken rim of a lift
    basket, a Burmecian blue banner and an Alexandrian red one hanging down its front, bones and feathers in it
  - bones on the floor (a great ribcage, long bones, horned skulls, a dented helmet), big grey feathers lying about and
    hanging in the updraft over the drop, a few of the flock wheeling far off over the Mist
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

S = B.Stage("roost")
R = S.rng
PM = S.room.plan()                       # the plan module: the shapes the walkmesh was cut from
F, M = PM.F, PM.M
MIST = -4000.0                           # the Mist's surface below the lips (relative to the nearest floor)
MIST_COLS = ["#dfe4e6", "#c9d1d5", "#e9ecec"]
WAXY = ["#a9b77c", "#b9c48e", "#93a86f", "#c2c79a", "#8fa47a"]
TWIG = ["#7a6a58", "#8a7864", "#6a5a4a", "#948470", "#5e5044"]
CLOTH = ["#e8e4d8", "#d8d0bc", "#c8b48a", "#bca47a"] + PAL["cloth_blue"]
ALEX_RED = ["#b3282c", "#a02226", "#c03a34"]            # Alexandrian red: strong, not faded
BONE = ["#e6dfcf", "#d8cfbb", "#efe8da"]
FEATHER_COLS = ["#6e6c70", "#5e5a5e", "#807c80", "#585456"]
PASS_YAW = math.degrees(math.atan2(PM.PASS_OUT[1], PM.PASS_OUT[0]))
FACE_YAW = math.degrees(math.atan2(PM.FD[1], PM.FD[0]))

X0, Z0, CELL = float(S.npz["x0"]), float(S.npz["z0"]), float(S.npz["cell"])
BASE, DIST = S.npz["base"], S.npz["dist"]


def _cell(x, n):
    hh, ww = BASE.shape
    ci = np.clip(((np.asarray(n) - Z0) / CELL).astype(int), 0, hh - 1)
    cj = np.clip(((np.asarray(x) - X0) / CELL).astype(int), 0, ww - 1)
    return ci, cj


def base_at(x, n):
    """The ground's base under (x, n): the nearest floor's height (Stage.ground adds it)."""
    return BASE[_cell(x, n)]


def floor_dist(x, n):
    """How far (x, n) lies from the walkable floor (0 on it)."""
    return DIST[_cell(x, n)]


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


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def stair(u, k, riser=0.6):
    """A cliff's profile on u in [0, 1]: k risers, each rising over the first ``riser`` of its step and then a ledge."""
    v = np.clip(u, 0, 1) * k
    i = np.minimum(np.floor(v), k - 1)
    f = np.clip((v - i) / riser, 0, 1)
    return (i + f * f * (3 - 2 * f)) / k


# --------------------------------------------------------------------------- the land's shapes (visual only)
SHELF = PL.rect(PM.X_FLOOR_E - 120.0, -690.0 - PM.SHELF_HW, PM.R1[0] + 60.0, -690.0 + PM.SHELF_HW)
PATH_E = PL.rect(2300.0, -900.0, 9000.0, -380.0)         # the landing, and the path running on east to the Watch Steps
PASS_POLY = [M(60.0, -PM.PASS_HW), M(60.0, PM.PASS_HW), M(-PM.PASS_IN, PM.PASS_HW), M(-PM.PASS_IN, -PM.PASS_HW)]
ROCK_FLOORS = [PM.FLOOR, SHELF, PATH_E, PASS_POLY]
# two bays in the cliffs' foot, behind the floor's back edge: the red nest's knuckle (230) and the pillar's ledge (260)
RED_BAY = [(-1250.0, 210.0), (-1050.0, 310.0), (-750.0, 290.0), (-780.0, 900.0), (-1220.0, 910.0)]
RED_BAY_H = PM.RED_SHELF_H
PILLAR_BAY = [(550.0, 380.0), (950.0, 390.0), (1250.0, 280.0), (1400.0, -100.0), (1450.0, 1480.0), (600.0, 1440.0)]
PILLAR_BAY_H = 260.0
BAYS = [(RED_BAY, RED_BAY_H), (PILLAR_BAY, PILLAR_BAY_H)]
# the cliffs' foot: the buttress's face (round the mouth's passage), the floor's back edge and the bays, the shelf's and
# the landing's back
PASS_WALLS = [M(40.0, -PM.PASS_HW), M(-PM.PASS_IN, -PM.PASS_HW), M(-PM.PASS_IN, PM.PASS_HW), M(40.0, PM.PASS_HW)]
CLIFF_FOOT = ([F(-3800.0, PM.FACE_V), F(-700.0, PM.FACE_V)] + PASS_WALLS + PM.KNEE[2::-1]
              + [F(PM.FACE_U1 - 60.0, PM.FACE_V), (-1250.0, 210.0), (-1220.0, 910.0), (-780.0, 900.0), (-750.0, 290.0),
                 (-200.0, 330.0), (550.0, 380.0), (600.0, 1440.0), (1450.0, 1480.0), (1400.0, -100.0), (1550.0, -480.0),
                 (1560.0, -500.0), (2300.0, -500.0), (2300.0, -380.0), (9000.0, -380.0)])
CLIFF = CLIFF_FOOT + [(9000.0, 16000.0), (-9000.0, 16000.0), (-9000.0, CLIFF_FOOT[0][1])]
LIPS = [list(p) + [p[0]] for p in ROCK_FLOORS] + [CLIFF_FOOT] + [list(b) + [b[0]] for b, _h in BAYS]


def cliff_top(x, n):
    """How high the cliffs stand over their foot: the buttress and the nesting cliffs high in the west, stepping down
    east past the pillar to the low cliff behind the landing; the buttress's prow falling away toward the camera."""
    top = np.interp(x, [-3000.0, -500.0, 300.0, 1200.0, 2100.0, 3000.0], [3400.0, 3400.0, 2900.0, 1800.0, 1150.0, 1000.0])
    cap = np.interp(n, [-4500.0, -3200.0, -2400.0, -1700.0], [-1500.0, 600.0, 1900.0, 3400.0])
    return np.minimum(top, cap)


_CACHE = {}


def terrain(x, n):
    """The ground's ABSOLUTE height at (x, n), and what kind of ground it is: 0 floor, 1 cliff, 2 bay, 3 open air."""
    x, n = np.asarray(x, float), np.asarray(n, float)
    key = (x.shape, float(x.flat[0]), float(n.flat[0]), float(x.flat[-1]), float(n.flat[-1]))
    if key in _CACHE:
        return _CACHE[key]
    b = base_at(x, n)
    d = floor_dist(x, n)
    rockf = inside(x, n, ROCK_FLOORS)
    cliff = inside(x, n, [CLIFF]) & ~rockf
    bay = np.zeros(x.shape, bool)
    h_bay = np.zeros(x.shape)
    for poly, hb in BAYS:
        m = inside(x, n, [poly]) & ~rockf & ~cliff
        bay |= m
        h_bay = np.where(m, hb, h_bay)
    air = ~(rockf | cliff | bay)
    wob = np.sin(x / 140.0 + np.cos(n / 95.0)) * np.cos(x / 61.0 - n / 77.0)
    lumps = np.sin(x / 210.0 + np.sin(n / 160.0) * 1.5) * np.cos(n / 130.0 - x / 300.0)
    # the drop: in steps from every lip down to the Mist
    s_air = dist_to(x, n, LIPS)
    drop = MIST * stair(s_air / 480.0, 6)
    drop = b + drop + 50 * wob * np.clip(s_air / 150.0, 0, 1) * np.clip((MIST - drop) / -600.0, 0, 1)
    # the cliffs: strata up from their foot, each stratum a shelf (the passage's walls steeper), falling behind to the Mist
    s_c = dist_to(x, n, [CLIFF_FOOT])
    s_p = dist_to(x, n, [PASS_WALLS])
    w = np.where(s_p <= s_c + 1.0, 600.0, np.interp(x, [-2500.0, -1300.0, -700.0], [1100.0, 1100.0, 1500.0]))
    rise = cliff_top(x, n) * stair((s_c - 30.0) / w, 5, riser=0.45) + 60 * wob * np.clip((s_c - 120.0) / 300.0, 0, 1)
    # where the cliff meets a bay it rises from the bay's ledge, not from the floor
    near_bay = np.zeros(x.shape)
    for poly, hb in BAYS:
        near_bay = np.maximum(near_bay, hb * np.clip(1.0 - dist_to(x, n, [list(poly) + [poly[0]]]) / 250.0, 0, 1))
    rise = np.maximum(rise + near_bay * 0.6, near_bay) + b
    back_n = np.interp(x, [-3000.0, 0.0, 700.0, 1500.0, 2600.0], [3800.0, 3800.0, 3000.0, 2000.0, 1500.0])
    fall = smooth((n - back_n) / 900.0)
    rise = rise * (1 - fall) + (b + MIST) * fall
    # the bays: a ledge stepping up from the floor's back edge
    ledge = b + h_bay * smooth((d - 50.0) / 110.0) + 25 * lumps * smooth((d - 120.0) / 150.0)
    z = np.where(air, drop, np.where(cliff, rise, np.where(bay, ledge, b)))
    kind = np.where(air, 3, np.where(cliff, 1, np.where(bay, 2, 0)))
    _CACHE.clear()
    _CACHE[key] = (z, kind)
    return z, kind


def height(d, x, n):
    return terrain(x, n)[0] - base_at(x, n)


# --------------------------------------------------------------------------- where the nests go on the cliffs: on the
# strata's shelves (flat ground in the cliff, from a few hundred up to about 2200), so the colour can streak the rock
# white under each one before the ground is built
def on_shelf(x, n):
    zz, kk = terrain(np.array([x, x + 60, x - 60, x, x]), np.array([n, n, n, n + 60, n - 60]))
    return bool((kk == 1).all()) and float(zz.max() - zz.min()) < 45.0, float(zz[0])


CLIFF_NESTS = []                          # (x, n, z, radius, red share)
SHELF_BANDS = [(450.0, 1000.0, 5), (1000.0, 1600.0, 5), (1600.0, 2150.0, 5)]   # nests spread over the strata, not all low
for (x, n) in S.scatter(900, (-1500.0, 300.0, 2400.0, 2600.0), min_dist=150.0, max_dist=2400.0, spacing=0.0):
    if len(CLIFF_NESTS) >= 15:
        break
    ok, z = on_shelf(x, n)
    band = next((b for b in SHELF_BANDS if b[0] < z < b[1]), None)
    if not ok or band is None or sum(1 for *_a, zz, _r, _d in CLIFF_NESTS if band[0] < zz < band[1]) >= band[2]:
        continue
    if math.hypot(x - PM.PILLAR[0], n - PM.PILLAR[1]) < 700.0 and z < 1700.0:
        continue                          # not hidden behind the pillar and the great nest
    if any(math.hypot(x - a, n - c) < 420.0 for a, c, *_r in CLIFF_NESTS):
        continue
    CLIFF_NESTS.append((x, n, z, R.uniform(150.0, 250.0), 0.35 if len(CLIFF_NESTS) in (3, 9) else 0.0))
print(f"NESTS: {len(CLIFF_NESTS)} on the cliffs' shelves, heights "
      f"{', '.join(str(round(z)) for _x, _n, z, *_r in sorted(CLIFF_NESTS, key=lambda t: t[2]))}")
WHITE_SOURCES = [(x, n, z) for x, n, z, *_r in CLIFF_NESTS] + [(PM.RED_SHELF[0], PM.RED_SHELF[1] + 20, PM.RED_SHELF_H),
                                                                (PM.PILLAR[0], PM.PILLAR[1] - 200, PILLAR_BAY_H)]


def colour(d, x, n):
    z, kind = terrain(x, n)
    stone, stone2 = hexc(PAL["stone"][0]), hexc(PAL["stone"][4])
    rock, rock2, rock3 = hexc("#77706a"), hexc("#625c57"), hexc("#8a8078")
    mist, mist2 = hexc("#cfd7dc"), hexc("#b4bfc7")
    white = hexc("#e9e6dc")
    mott = (0.5 + 0.5 * np.sin(x / 83.0 + np.cos(n / 117.0) * 2.0))[..., None]
    c_floor = stone * (1 - mott) + stone2 * mott
    band = (0.5 + 0.5 * np.sin(z / 70.0 + np.sin(x / 400.0) * 1.2))[..., None]       # strata, level across the faces
    c_rock = rock * (1 - band) + rock2 * band
    c_rock = np.where((band > 0.9) & (mott > 0.5), rock3, c_rock)
    t = np.clip((np.asarray(d) - 15) / 70.0, 0, 1)[..., None]
    c = c_floor * (1 - t) + c_rock * t
    c = np.where((kind == 2)[..., None] & (t > 0.5), c_floor * 0.6 + c_rock * 0.4, c)   # the bays' worn ledges
    # the white streaks under the nests, down the cliffs' faces
    wh = np.zeros(np.shape(x))
    for (nx, nn, nz) in WHITE_SOURCES:
        wdt = 30.0 + 12.0 * np.sin(n / 60.0 + nx)
        fall = np.clip((nz - z) / 800.0, 0, 1)
        m = (np.abs(x - nx) < wdt * (1.0 - 0.6 * fall)) & (n < nn + 40.0) & (n > nn - 700.0) & (z < nz + 30.0) & (kind == 1)
        wh = np.maximum(wh, np.where(m, 0.55 * (1.0 - fall) * (0.5 + 0.5 * np.sin(x / 23.0) ** 2), 0.0))
    # splashes on the floor's back edge under the bays and the pillar
    wh = np.maximum(wh, np.where((kind == 2) & (np.sin(x / 47.0 + n / 31.0) > 0.6), 0.5, 0.0))
    c = c * (1 - wh[..., None]) + white * wh[..., None]
    # the Windpipe's passage: darker the further in
    s_in = (np.asarray(x) - PM.MOUTH_C[0]) * PM.PASS_OUT[0] + (np.asarray(n) - PM.MOUTH_C[1]) * PM.PASS_OUT[1]
    t_ac = -(np.asarray(x) - PM.MOUTH_C[0]) * PM.PASS_OUT[1] + (np.asarray(n) - PM.MOUTH_C[1]) * PM.PASS_OUT[0]
    in_pass = (s_in < 40.0) & (np.abs(t_ac) < PM.PASS_HW + 120.0) & (z < 900.0) & (s_in > -PM.PASS_IN - 300.0)
    dark = np.where(in_pass, np.clip((60.0 - s_in) / 520.0, 0, 1) * 0.85, 0.0)[..., None]
    c = c * (1 - dark) + hexc("#1c1a1c") * dark
    deep = np.clip((-z - 450.0) / 2100.0, 0, 0.9)[..., None]                          # the faces going down into the Mist
    swirl = (0.5 + 0.5 * np.sin(x / 400.0 + np.sin(n / 330.0) * 1.7))[..., None]
    c_mist = mist * (1 - swirl) + mist2 * swirl
    return c * (1 - deep) + c_mist * deep


S.ground(height=height, colour=colour, step=35.0, extent=(-8000, -6000, 8000, 15000))
for nm, (x, n) in (("the floor's middle", (0.0, -900.0)), ("the landing", (2500.0, -640.0)), ("in the passage", M(-300.0)),
                   ("the red knuckle", PM.RED_SHELF), ("the pillar's ledge", (1100.0, 900.0)),
                   ("the drop under the perch", PM.PERCH), ("the gorge under the shelf", (2000.0, -1500.0))):
    print(f"GROUND CHECK: {nm} at {S.ground_at(x, n):.0f}, the floor at {S.floor_at(x, n):.0f}")

# ---- the Mist: puffs on its surface far below, banks of it lapping at the foot of the faces (never near the floor),
# and the Mist sea far off past the low cliff on the right, pinnacles standing in it
for (x, n) in S.scatter(170, (-8000, -6000, 8000, 15000), min_dist=500, spacing=650):
    g = S.ground_at(x, n)
    if g > MIST + 700:
        continue
    B.blob(S.mb(), (x, n, g + R.uniform(-60, 160)), (R.uniform(500, 1000), R.uniform(400, 800), R.uniform(100, 230)),
           pick(R, MIST_COLS), R, lump=0.3)
for (x, n) in S.scatter(90, (-6000, -5000, 6000, 4000), min_dist=300, max_dist=3000, spacing=330):
    g = S.ground_at(x, n)
    if not (MIST + 100 < g < MIST + 1300) or terrain(np.array(x), np.array(n))[1] != 3:
        continue
    B.blob(S.mb(), (x, n, g + R.uniform(150, 450)), (R.uniform(350, 700), R.uniform(300, 550), R.uniform(140, 280)),
           pick(R, MIST_COLS), R, lump=0.35)
FAR_MIST = ["#9ba6ae", "#929ea6", "#a5afb6"]               # lit full by the sun far off: greyer than the near puffs
B.water(S.mb(), [(-40000.0, -6000.0), (40000.0, -6000.0), (40000.0, 90000.0), (-40000.0, 90000.0)], MIST - 80,
        hexc("#97a2aa"))
for k in range(80):
    x, n = R.uniform(-6000, 16000), R.uniform(14800, 40000)
    s = 1 + (n - 14000) / 9000.0
    B.blob(S.mb(), (x, n, MIST + R.uniform(-20, 120) * s), (R.uniform(600, 1200) * s, R.uniform(500, 900) * s,
           R.uniform(120, 260) * s), pick(R, FAR_MIST), R, lump=0.3)
for (x, n, top, r0) in ((6000.0, 9500.0, -900.0, 650.0), (8000.0, 13000.0, -600.0, 800.0), (9800.0, 17000.0, -1100.0, 900.0)):
    hgt = top - MIST + 200
    B.lathe(S.mb(), [(r0, 0), (r0 * 0.8, hgt * 0.35), (r0 * 0.6, hgt * 0.7), (r0 * 0.35, hgt * 0.95), (60, hgt)],
            (x, n, MIST - 200), pick(R, ["#7a838b", "#848d95"]), segs=11, wobble=0.12, seed=int(x), close_top=False)


# --------------------------------------------------------------------------- builders
def feather(mb, c, yaw, L, W, col, roll=0.0, pitch=0.0):
    """A big flat feather (vane and quill) centred on c (x, n, up), pointing along ``yaw`` degrees (from east,
    counter-clockwise seen from above); ``roll`` tips it about its own length, ``pitch`` lifts its tip."""
    ya, ro, pi = math.radians(yaw), math.radians(roll), math.radians(pitch)
    ax = np.array([math.cos(ya) * math.cos(pi), math.sin(ya) * math.cos(pi), math.sin(pi)])
    side0 = np.array([-math.sin(ya), math.cos(ya), 0.0])
    up0 = np.cross(ax, side0)
    side = side0 * math.cos(ro) + up0 * math.sin(ro)
    c = np.asarray(c, float)
    k = 9
    ts = np.linspace(-0.5, 0.5, k)
    prof = np.sin(np.pi * (ts + 0.5)) ** 0.6 * (1 - 0.35 * (ts + 0.5))       # wide near the base, to a point at the tip
    v = [c + ax * t * L for t in ts]                                             # the shaft
    v += [c + ax * t * L + side * w * W / 2 for t, w in zip(ts, prof)]          # one vane
    v += [c + ax * t * L - side * w * W / 2 for t, w in zip(ts, prof)]          # the other
    q = [(i, i + 1, k + i + 1, k + i) for i in range(k - 1)] + [(2 * k + i, 2 * k + i + 1, i + 1, i) for i in range(k - 1)]
    cols = np.array([col * (0.8 + 0.35 * (j % 3 == 0)) for j in range(3 * k)])   # barred
    mb.add(v, cols, quads=q)
    B.tube(mb, [tuple(c - ax * L * 0.62), tuple(c + ax * L * 0.45)], 7, hexc("#d8d2c8"), sides=4)


def strip(mb, top, dirn, length, width, col, sag=0.0, segs=4, yaw=None):
    """A strip of cloth hanging from ``top`` (x, n, up), falling ``length`` and blown along ``dirn`` (x, n) as it goes."""
    yaw = math.degrees(math.atan2(dirn[1], dirn[0])) + 90.0 if yaw is None else yaw
    for j in range(segs):
        f = (j + 0.5) / segs
        p = (top[0] + dirn[0] * sag * f * f, top[1] + dirn[1] * sag * f * f, top[2] - length * (j + 1) / segs)
        B.box(mb, p, (width * (1.0 - 0.15 * f), 8, length / segs * 1.08), col, yaw_deg=yaw + R.uniform(-8, 8))


def nest(mb, c, r, red=0.0, hang=0, hang_dir=(0.0, -1.0)):
    """A nest woven from twigs and scavenged cloth, centred on c (x, n, up) where it sits; ``red`` the share of its
    cloth that is Alexandrian red; ``hang`` strips trailing down over its rim toward ``hang_dir``."""
    x, n, z = c
    B.lathe(mb, [(r * 0.45, -r * 0.05), (r * 0.85, r * 0.12), (r, r * 0.32), (r * 0.92, r * 0.42), (r * 0.7, r * 0.36),
                 (r * 0.5, r * 0.2)], (x, n, z), pick(R, TWIG), segs=14, wobble=0.12, seed=int(R.integers(1e6)))
    for k in range(int(r / 9)):                                         # sticks poking out of the rim
        a = R.uniform(0, 2 * math.pi)
        a2 = a + R.uniform(-0.6, 0.6)
        B.tube(mb, [(x + math.cos(a) * r * 0.55, n + math.sin(a) * r * 0.55, z + r * R.uniform(0.2, 0.4)),
                    (x + math.cos(a2) * r * R.uniform(1.0, 1.3), n + math.sin(a2) * r * R.uniform(1.0, 1.3),
                     z + r * R.uniform(0.1, 0.5))], R.uniform(5, 9), pick(R, TWIG), sides=4)
    for k in range(max(3, int(r / 30))):                               # cloth woven round the rim
        a = R.uniform(0, 2 * math.pi)
        col = pick(R, ALEX_RED) if R.uniform() < red else pick(R, CLOTH)
        B.box(mb, (x + math.cos(a) * r * 0.93, n + math.sin(a) * r * 0.93, z + r * R.uniform(0.18, 0.3)),
              (R.uniform(0.35, 0.6) * r, 10, r * R.uniform(0.12, 0.2)), col, yaw_deg=math.degrees(a) + 90 + R.uniform(-20, 20))
    for k in range(hang):                                               # strips trailing down over the rim
        a = math.atan2(hang_dir[1], hang_dir[0]) + R.uniform(-0.7, 0.7)
        col = pick(R, ALEX_RED) if R.uniform() < red else pick(R, CLOTH)
        strip(mb, (x + math.cos(a) * r * 0.98, n + math.sin(a) * r * 0.98, z + r * 0.3), (math.cos(a), math.sin(a)),
              R.uniform(1.2, 2.2) * r, R.uniform(0.18, 0.3) * r, col, sag=r * 0.25, yaw=math.degrees(a) + 90)


def long_bone(mb, a, b, r):
    col = pick(R, BONE)
    B.tube(mb, [a, b], r, col, sides=6)
    for p in (a, b):
        B.blob(mb, p, (r * 1.9, r * 1.9, r * 1.5), col, R, lump=0.15)


def skull(mb, c, yaw, s=1.0):
    """A horned goat's skull lying on its side."""
    x, n, z = c
    col = pick(R, BONE)
    ca, sa = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    B.blob(mb, (x, n, z + 40 * s), (75 * s, 50 * s, 45 * s), col, R, lump=0.1)
    B.blob(mb, (x + ca * 80 * s, n + sa * 80 * s, z + 30 * s), (55 * s, 32 * s, 30 * s), col, R, lump=0.1)
    for side in (-1, 1):
        B.cone(mb, (x - sa * side * 35 * s, n + ca * side * 35 * s, z + 60 * s), 20 * s, 150 * s, pick(R, ["#b8ab92", "#a89a80"]),
               segs=6, tip_offset=(-ca * 110 * s - sa * side * 60 * s, -sa * 110 * s + ca * side * 60 * s))


def ribcage(mb, c, yaw, length, rib):
    """A big ribcage lying on the ground: a spine along ``yaw`` and the ribs arching up off it on both sides."""
    x, n, z = c
    ca, sa = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    sp = [(x + ca * t, n + sa * t, z + rib * 0.95 + 8 * math.sin(t / 90.0)) for t in np.linspace(-length / 2, length / 2, 7)]
    B.tube(mb, sp, 16, pick(R, BONE), sides=6)
    for k, t in enumerate(np.linspace(-length * 0.4, length * 0.4, 7)):
        rr = rib * (1.0 - 0.35 * abs(t) / length)
        for side in (-1, 1):
            if R.uniform() < 0.15:
                continue                                              # a rib gone
            pts = []
            for f in np.linspace(0, 1, 6):
                a = math.pi * 0.5 * f
                out = math.sin(a) * rr * 1.05
                pts.append((x + ca * t - sa * side * out, n + sa * t + ca * side * out, z + rib * 0.95 * math.cos(a) + 5))
            B.tube(mb, pts, 11, pick(R, BONE), sides=5)


# --------------------------------------------------------------------------- the mouth: the arch over it and the rock
# roofing its passage (front piece 10, so a walker in the passage is drawn under it, not over the buttress); seen from
# here the passage's floor runs back under the roof into the dark (a roofless slot showed its floor in daylight from
# above, and the black wall at its end as a window in the rock)
arch = S.mb("vc", 10)
ROCKC = ["#6c655f", "#5e5852", "#77706a"]
J_SW, J_NE = np.array(F(-PM.JAMB_U, -30.0)), np.array(F(PM.JAMB_U, -30.0))
for c in (J_SW, J_NE):                                             # the jambs, standing in the face
    B.lathe(arch, [(120, -40), (100, 300), (95, 600), (130, 820)], (c[0], c[1], 0), pick(R, ["#6c655f", "#625c57"]),
            segs=10, wobble=0.08, seed=int(R.integers(1e6)))
mid = (J_SW + J_NE) / 2
span = float(np.linalg.norm(J_NE - J_SW))
ROOF_LO, ROOF_HI = 800.0, 1420.0
B.box(arch, (mid[0] - PM.FN[0] * 110, mid[1] - PM.FN[1] * 110, ROOF_LO), (span + 320, 320, ROOF_HI - ROOF_LO),
      pick(R, ["#655e58"]), yaw_deg=FACE_YAW)                      # the lintel along the face
slab_c = np.array(M(-450.0))
B.box(arch, (slab_c[0], slab_c[1], ROOF_LO), (800.0, 2 * (PM.PASS_HW + 240), ROOF_HI - ROOF_LO), pick(R, ["#5e5852"]),
      yaw_deg=PASS_YAW)                                            # the roof, back over the passage into the cliff
for k in range(9):                                                 # the lintel's underside rounded down into the jambs
    f = (k - 4) / 4.0
    if abs(f) < 0.3:
        continue
    bot = ROOF_LO - 220 * f * f
    c = mid + (J_NE - J_SW) / 2 * f * 0.9
    B.rock(arch, (c[0], c[1], bot + 30), (200, 190, 220), pick(R, ROCKC), R, flat=0.9)
for k in range(9):                                                 # knobs of rock along the roof's edges and top
    f = R.uniform(-1.0, 1.0)
    c = mid + (J_NE - J_SW) / 2 * f - PM.FN * R.uniform(0, 260)
    B.rock(arch, (c[0], c[1], ROOF_HI - R.uniform(120, 200)), (R.uniform(200, 320),) * 2 + (R.uniform(150, 220),),
           pick(R, ROCKC), R, flat=0.7)
for k in range(10):                                                # and over the roof, back into the cliff
    p = M(-R.uniform(150, 800), R.uniform(-1, 1) * (PM.PASS_HW + 200))
    B.rock(arch, (p[0], p[1], ROOF_HI - R.uniform(100, 180)), (R.uniform(260, 420),) * 2 + (R.uniform(160, 240),),
           pick(R, ROCKC), R, flat=0.7)
rg = J_NE + PM.FN * 40
B.tube(S.mb(), [(rg[0], rg[1], 640), (rg[0] + 40, rg[1] - 30, 900)], 9, pick(R, PAL["wood_dark"]), sides=5)
for j in range(3):                                                 # a Burmecian rag on a stick: the way marked
    B.box(S.mb(), (rg[0] + 60 + j * 42, rg[1] - 40 - j * 10, 850 - j * 18), (48, 8, 56 - j * 10), pick(R, PAL["cloth_blue"]),
          yaw_deg=R.uniform(-15, 15))
end = np.array(M(-PM.PASS_IN - 40.0))                              # a black wall where the passage turns away
B.box(S.mb(), (end[0], end[1], -40), (60, 2 * PM.PASS_HW + 160, ROOF_LO + 60), hexc("#0e0d0f"), yaw_deg=PASS_YAW)
for k in range(5):                                                 # fallen stones along the passage's walls
    s_ = -R.uniform(120, PM.PASS_IN - 60)
    side = 1 if k % 2 else -1
    p = M(s_, side * (PM.PASS_HW + 30))
    r = R.uniform(70, 120)
    B.rock(S.mb(), (p[0], p[1], -10), (r, r * 0.9, r * 0.7), pick(R, PAL["rock"]), R)

# --------------------------------------------------------------------------- the perch: a spire up out of the gorge at the
# front-right, a nest on its top (in the plate: nothing walkable lies behind it on the canvas)
perch = S.mb()
PX, PN = PM.PERCH
ph = PM.PERCH_H - MIST
B.lathe(perch, [(560, 0), (450, ph * 0.35), (330, ph * 0.66), (230, ph * 0.86), (PM.PERCH_R, ph * 0.96),
                (PM.PERCH_R + 30, ph * 0.99), (PM.PERCH_R + 10, ph)], (PX, PN, MIST), pick(R, ["#6f6862", "#77706a"]),
        segs=12, wobble=0.1, seed=11)
for k in range(6):                                                 # knuckles of strata on its sides
    hz = R.uniform(-1500, PM.PERCH_H - 150)
    rr = float(np.interp(hz, [MIST, PM.PERCH_H], [560, PM.PERCH_R]))
    a = R.uniform(0, 2 * math.pi)
    B.rock(perch, (PX + math.cos(a) * rr * 0.8, PN + math.sin(a) * rr * 0.8, hz), (rr * 0.9, rr * 0.8, 160),
           pick(R, ["#6c655f", "#625c57"]), R, flat=0.7)
nest(perch, (PX, PN, PM.PERCH_H - 20), 230, red=0.0, hang=2)
for k in range(3):                                                 # white down the spire under it
    a = R.uniform(-2.4, -0.7)
    B.box(perch, (PX + math.cos(a) * (PM.PERCH_R + 6), PN + math.sin(a) * (PM.PERCH_R + 6), PM.PERCH_H - 420),
          (40, 8, 380), hexc("#e3dfd4"), yaw_deg=math.degrees(a) + 90)

# --------------------------------------------------------------------------- nests
for (x, n, z, r, red) in CLIFF_NESTS:
    nest(S.mb(), (x, n, z - 10), r, red=red, hang=int(R.integers(0, 3)))
for (x, n) in PM.LIP_NESTS:                                        # on knuckles standing up just under the front lip
    B.lathe(S.mb(), [(300, 0), (250, 900), (230, 1380), (190, 1480)], (x, n, -1600), pick(R, ["#6c655f", "#625c57"]),
            segs=10, wobble=0.12, seed=int(abs(x)))
    B.rock(S.mb(), (x, n, -260), (420, 380, 200), pick(R, ["#6c655f", "#625c57"]), R, flat=0.8)
    nest(S.mb(), (x, n, -100), 190, red=0.0, hang=2)
# the red nest on the knuckle at the floor's back-left: Alexandrian red in it, strips of it down the knuckle's face
RX, RN = PM.RED_SHELF
RR = 230.0
nest(S.mb(), (RX, RN, PM.RED_SHELF_H - 15), RR, red=0.75, hang=0)
for k, (dx, ln, col) in enumerate(((-120, 250, ALEX_RED), (-40, 200, PAL["cloth_blue"]), (40, 270, ALEX_RED),
                                    (120, 220, ALEX_RED), (175, 160, CLOTH[2:4]), (-180, 210, ALEX_RED))):
    top_n = RN - math.sqrt(max(RR * RR - dx * dx, 0.0)) * 0.95
    strip(S.mb(), (RX + dx, top_n, PM.RED_SHELF_H + 50), (0.05, -1.0), ln, 70, pick(R, col), sag=120, segs=4,
          yaw=R.uniform(-10, 10))
B.box(S.mb(), (RX + 50, RN - 30, PM.RED_SHELF_H + 50), (150, 120, 14), pick(R, ALEX_RED), yaw_deg=25)   # a folded piece

# ---- the pillar and the Stormroc's great nest on it
QX, QN = PM.PILLAR
QZ0 = 0.0
qh = PM.PILLAR_H - QZ0
B.lathe(S.mb(), [(PM.PILLAR_R + 40, -40), (PM.PILLAR_R - 20, qh * 0.25), (PM.PILLAR_R - 70, qh * 0.55),
                 (PM.PILLAR_R - 80, qh * 0.75), (PM.PILLAR_R - 30, qh * 0.92), (PM.PILLAR_R + 20, qh)], (QX, QN, QZ0),
        pick(R, ["#77706a", "#6f6862"]), segs=14, wobble=0.1, seed=31)
for k in range(8):
    hz = R.uniform(QZ0 + 80, PM.PILLAR_H - 120)
    a = R.uniform(-math.pi, 0.3)
    rr = PM.PILLAR_R - 40
    B.rock(S.mb(), (QX + math.cos(a) * rr * 0.85, QN + math.sin(a) * rr * 0.85, hz), (rr * 0.8, rr * 0.7, 140),
           pick(R, ["#6c655f", "#625c57", "#7a7068"]), R, flat=0.7)
for k in range(5):                                                 # white down its face under the nest
    a = R.uniform(-2.5, -0.6)
    B.box(S.mb(), (QX + math.cos(a) * (PM.PILLAR_R - 50), QN + math.sin(a) * (PM.PILLAR_R - 50), PM.PILLAR_H - 650),
          (50, 10, R.uniform(350, 600)), hexc("#e3dfd4"), yaw_deg=math.degrees(a) + 90)
GZ = PM.PILLAR_H - 40
gm = S.mb()
B.lathe(gm, [(260, -60), (470, 40), (580, 170), (560, 290), (440, 270), (300, 180)], (QX, QN, GZ), pick(R, TWIG),
        segs=18, wobble=0.14, seed=41)
for k in range(10):                                                # salvaged timbers laid across it
    a = R.uniform(0, math.pi)
    L = R.uniform(800, 1150)
    off = R.uniform(-220, 220)
    c = (QX - math.sin(a) * off, QN + math.cos(a) * off, GZ + R.uniform(170, 300))
    tilt = R.uniform(-90, 90)
    B.tube(gm, [(c[0] - math.cos(a) * L / 2, c[1] - math.sin(a) * L / 2, c[2] - tilt),
                (c[0] + math.cos(a) * L / 2, c[1] + math.sin(a) * L / 2, c[2] + tilt)], R.uniform(22, 32),
           pick(R, PAL["wood"] + PAL["wood_dark"] + ["#8a8278"]), sides=6)
for k in range(80):                                                # sticks out of the rim
    a = R.uniform(0, 2 * math.pi)
    a2 = a + R.uniform(-0.5, 0.5)
    B.tube(gm, [(QX + math.cos(a) * 380, QN + math.sin(a) * 380, GZ + R.uniform(150, 280)),
                (QX + math.cos(a2) * R.uniform(600, 760), QN + math.sin(a2) * R.uniform(600, 760), GZ + R.uniform(60, 360))],
           R.uniform(8, 14), pick(R, TWIG), sides=4)
# the broken rim of a lift basket, tipped up out of the nest's front-right, and its staves
bc = np.array([QX + 380.0, QN - 250.0, GZ + 230.0])
e1, e2 = np.array([0.94, 0.0, 0.34]), np.array([-0.1, 0.85, 0.5])
e1, e2 = e1 / np.linalg.norm(e1), e2 / np.linalg.norm(e2)
ring = [tuple(bc + 260 * (math.cos(t) * e1 + math.sin(t) * e2)) for t in np.linspace(-1.2, 2.6, 13)]
B.tube(gm, ring, 24, pick(R, PAL["thatch"]), sides=6)
for t in np.linspace(-1.0, 2.4, 6):
    p = bc + 260 * (math.cos(t) * e1 + math.sin(t) * e2)
    B.tube(gm, [tuple(p), tuple(p + np.array([0.1, -0.15, -1.0]) * R.uniform(150, 260))], 9, pick(R, PAL["thatch"]), sides=4)
# rope: a coil on the rim and an end hanging down the pillar
cc = (QX - 280.0, QN - 300.0, GZ + 260.0)
for t0 in range(3):
    B.tube(gm, [(cc[0] + 110 * math.cos(t), cc[1] + 70 * math.sin(t), cc[2] + t0 * 22) for t in np.linspace(0, 2 * math.pi, 13)],
           12, pick(R, PAL["wood_pale"]), sides=4)
B.tube(gm, [(cc[0] + 100, cc[1] - 20, cc[2]), (cc[0] + 140, cc[1] - 120, cc[2] - 200), (cc[0] + 120, cc[1] - 160, cc[2] - 650)],
       11, pick(R, PAL["wood_pale"]), sides=4)
# whole banners woven in, hanging down the front: a Burmecian blue one, and an Alexandrian red one
for (dx, col, trim, ln) in ((-230.0, PAL["cloth_blue"], "#e8e4d8", 560.0), (170.0, ALEX_RED, "#e8d8b0", 640.0)):
    top = (QX + dx, QN - 520.0, GZ + 250.0)
    strip(gm, top, (0.05, -1.0), ln, 230, pick(R, col), sag=90, segs=5, yaw=R.uniform(-6, 6))
    strip(gm, (top[0], top[1] - 6, top[2] - 40), (0.05, -1.0), ln * 0.85, 60, hexc(trim), sag=90, segs=5, yaw=R.uniform(-6, 6))
for k in range(5):                                                 # bones in it
    a = R.uniform(-2.8, -0.3)
    p = (QX + math.cos(a) * 450, QN + math.sin(a) * 450, GZ + 240)
    long_bone(gm, p, (p[0] + math.cos(a) * 230, p[1] + math.sin(a) * 230, p[2] + R.uniform(-60, 80)), 13)
for k in range(6):                                                 # her own feathers, caught in it
    a = R.uniform(-3.0, 0.0)
    feather(gm, (QX + math.cos(a) * 520, QN + math.sin(a) * 520, GZ + R.uniform(200, 320)), math.degrees(a) + R.uniform(-30, 30),
            R.uniform(420, 600), 100, pick(R, FEATHER_COLS), roll=R.uniform(-30, 30), pitch=R.uniform(-25, 10))

# --------------------------------------------------------------------------- on the floor: bones, feathers
bm = S.mb()
BX, BN = PM.BONES
ribcage(bm, (BX + 40, BN + 30, 0), 20.0, 520.0, 150.0)
skull(bm, (BX - 210, BN - 80, 0), -30.0, 1.2)
long_bone(bm, (BX + 170, BN - 150, 14), (BX + 420, BN - 60, 16), 15)
long_bone(bm, (BX - 300, BN + 120, 12), (BX - 120, BN + 210, 12), 12)
lathe_c = (BX + 260, BN + 110, 0)                                   # the dented helmet, on its side
B.lathe(bm, [(85, 0), (82, 45), (66, 90), (38, 118), (8, 126)], (lathe_c[0], lathe_c[1], -18), pick(R, PAL["metal"]),
        segs=12, wobble=0.12, seed=5)
B.box(bm, (lathe_c[0] + 20, lathe_c[1] - 70, 0), (140, 30, 22), pick(R, PAL["metal"]), yaw_deg=10)
for (x, n, yaw) in ((-1500.0, -300.0, 70.0), (300.0, 150.0, -20.0), (1200.0, -1300.0, 120.0), (-200.0, -1900.0, 10.0)):
    skull(bm, (x, n, 0), yaw, R.uniform(0.8, 1.1))
    for k in range(2):
        a = R.uniform(0, 2 * math.pi)
        p = (x + math.cos(a) * 150, n + math.sin(a) * 150, 10)
        long_bone(bm, p, (p[0] + math.cos(a + 1) * 200, p[1] + math.sin(a + 1) * 200, 10), 11)
for (x, n) in ((800.0, 700.0), (1150.0, 950.0), (-950.0, 640.0)):  # on the bays' ledges
    g = S.ground_at(x, n)
    long_bone(bm, (x, n, g + 10), (x + 180, n - 60, g + 10), 12)
fm = S.mb()
for (x, n) in S.scatter(16, (-2200, -2300, 1500, 300), min_dist=0, max_dist=1, spacing=380):
    feather(fm, (x, n, 6), R.uniform(0, 360), R.uniform(300, 560), 100, pick(R, FEATHER_COLS), roll=R.uniform(-8, 8))
for (x, n) in ((-1100.0, 420.0), (700.0, 560.0), (1250.0, 1000.0), (2600.0, -420.0)):
    feather(fm, (x, n, S.ground_at(x, n) + 8), R.uniform(0, 360), 520, 105, pick(R, FEATHER_COLS))
# hanging in the updraft over the drop: in front of the lip, and over the gorge below the shelf
for (x, n, h) in ((300.0, -2600.0, -260.0), (700.0, -2500.0, -90.0), (-200.0, -2650.0, -420.0), (1700.0, -1500.0, -150.0),
                  (2100.0, -1300.0, 60.0), (2500.0, -1500.0, -300.0), (1900.0, -1900.0, -500.0), (-900.0, -2600.0, -350.0)):
    feather(S.mb(), (x, n, h), R.uniform(0, 360), R.uniform(220, 360), 60, pick(R, FEATHER_COLS), roll=R.uniform(-60, 60),
            pitch=R.uniform(-35, 35))

# ---- a few of the flock, wheeling far off over the Mist past the low cliff on the right
for (x, n, h, yaw, span) in ((2600.0, 2500.0, 1200.0, 30.0, 380.0), (3300.0, 3600.0, 1500.0, 160.0, 420.0),
                             (2100.0, 3200.0, 1800.0, -40.0, 340.0), (3900.0, 5000.0, 1300.0, 100.0, 460.0),
                             (2900.0, 4400.0, 2300.0, 210.0, 380.0)):
    col = pick(R, ["#3e3a3c", "#46403e"])
    ca, sa = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    B.blob(S.mb(), (x, n, h), (span * 0.16, span * 0.06, span * 0.05), col, R, lump=0.1)
    for side in (-1, 1):                                            # the wings, up in a shallow V
        tip = (x - sa * side * span / 2, n + ca * side * span / 2, h + span * 0.12)
        B.tube(S.mb(), [(x, n, h), ((x + tip[0]) / 2 + ca * 20, (n + tip[1]) / 2 + sa * 20, h + span * 0.1), tip],
               [span * 0.05, span * 0.04, span * 0.01], col, sides=4)

# ---- rocks at the cliffs' foot, waxy plants in the cracks
for (x, n) in S.scatter(14, (-2400, -1500, 2900, 1400), min_dist=70, max_dist=260, spacing=380):
    if terrain(np.array(x), np.array(n))[1] == 3:
        continue
    r = R.uniform(70, 150)
    B.rock(S.mb(), S.on_ground(x, n), (r, r * 0.9, r * 0.7), pick(R, PAL["rock"]), R)


def waxy(pos, size):
    x, n, z = pos
    for j in range(int(R.integers(3, 6))):
        a = R.uniform(0, 2 * math.pi)
        rr = size * R.uniform(0.35, 0.7)
        B.blob(S.mb(), (x + math.cos(a) * size * 0.5, n + math.sin(a) * size * 0.5, z + rr * 0.3), (rr, rr, rr * 0.55),
               pick(R, WAXY), R, lump=0.2)


for (x, n) in S.scatter(24, (-3000, -2000, 3000, 2200), min_dist=80, max_dist=1400, spacing=300):
    z, k = terrain(np.array(x), np.array(n))
    if k != 1 or float(z) > 2400:
        continue
    waxy((x, n, float(z)), R.uniform(40, 75))

S.sun(direction=(0.55, 0.30, -0.78), energy=7.0, colour=(1.0, 0.92, 0.82), sky="#b7c3cb", sky_strength=0.7)
S.render()

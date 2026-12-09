"""HG_TOWER (31713) -- the Signal Tower, blocked out in Blender on the field's exact camera (the LOW one: pitch 6, distance
9000, fov 22).

    blender -b -P studies/aerie-campaign/blockout/scenes/tower.py -- [--spp 32] [--res 100]

(run.py does this with the right steps around it). Reads out/tower/cam.json and out/tower/plan.npz; the shapes come from
plans/tower.py itself, so the picture and the walkmesh cannot drift apart.

The camera stands west of the spur's tip, out over the drop, looking east along it (the plan's docstring: the picture's
left is the story's north, its right the way back to the Drill Yard). The whole room stands at the plan's FLOOR_H (-1400
below the camera's target), so the game's 224-row window is held at the canvas's bottom edge (rows 224-448) wherever the
player stands, and everything here that matters -- the band, the whole tower, the mirror, the flag heads -- lies below
row ~230 (the plan's docstring has the measurement). Every height below is F (the floor) plus a height above it.

What is here:
  - the ground (bl_block Stage.ground, on the plan's floor height): the spur's top, packed earth, a trodden path in from
    the right edge to the tower's foot and a fainter one out to the tip; whitewashed kerb stones along the lip (flat on
    the front lip, so they never stand over a walker's feet); the spur's faces falling 4000 to the Mist in broad ribbed
    steps with gullies, darker down every face; the Mist past the tip, soft grey, puffs on it; beyond the back lip a far
    sheet of Mist, a grey a little darker than the sky, hazing far off (no far puffs: seen this low they read as ice floes)
  - the TOWER, of the Thistle's own timber, the yard's height (the deck 700 up): four of the ship's frames for legs,
    splayed, on stone pads; three bays of girts and X-braces of hull planks (Alexandrian red faded to pink, some bare, a
    cream trim stripe on some); the deck on beams, a fascia of hull planks with the trim stripe; a parapet of the ship's
    bulwark on three sides, an open rail at the front where the ladder comes up; on the deck a stool, a horn, a hooded
    lantern, the lookout's chest, and a flag pole at the back-left corner (a red pennant and a hoist of signal flags)
  - the MIRROR (front piece 10, its own layer): a big round mirror in an iron-bound frame, on trunnions in a yoke on a
    turntable (the pivot), aimed back at the monastery (behind the camera, a little to the right); a toothed quadrant on
    its right side, a sighting vane on top. MIRROR_TILT tips it further up (the mechanism's other state: re-render with
    it set and cut piece 10 again)
  - the CRANK at the tower's foot: the Thistle's helm wheel, facing us on its axle in two trestles, a chain drum behind
    it, and two chains running up past the front-right leg through a sheave at the deck's corner to the quadrant
  - the LADDER up the tower's front face from the floor's back edge to the deck's front rail
  - the SIGNAL MAST at the back-left by the tip: a spar with a yard run out over the tip, two hoists of signal flags
    streaming right (red, gold, white, blue), a pennant, guy ropes, the flag locker at its foot
  - the LOGBOOK on its sloping desk under a little hood, a hooded lantern over it, the chest of old logs beside it
  - Lotte's lean-to on the right behind the path (a pent roof of hull planks, her bedroll, a brazier, a water barrel)
  - rocks and waxy plants on the land and the faces' ledges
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

S = B.Stage("tower")
R = S.rng
PM = S.room.plan()                       # this room's plan: the shapes the walkmesh was cut from
F = PM.FLOOR_H                           # the floor's height: every height below is F plus a height above the floor
MIST = -4000.0                           # the Mist's surface below the lips (below the floor)
MIST_COLS = ["#4c555d", "#48515a", "#515a62"]           # soft grey under this sun (lighter puffs read as ice or snow)
FAR_NEAR, FAR_FAR = "#465058", "#58616a"                  # the far sheet: grey near, hazing far off
WAXY = ["#a9b77c", "#b9c48e", "#93a86f", "#c2c79a", "#8fa47a"]
ROPE = ["#cdb08a", "#c2a47e", "#d6bc98"]
PINK = ["#c98a86", "#bf7d7a", "#d09a92", "#b87670", "#c4837c"]   # Alexandrian red, faded toward pink
BARE = ["#9c8c7a", "#8e7f6e", "#a89884", "#958571"]               # weathered bare planking
TRIM = "#e2d8c2"                                                 # the hull's cream trim stripe
GILT = ["#b89a5a", "#a88c50", "#c4a866"]                          # brass, gone dull
RIVET = ["#4c4744", "#57514c"]
RIB = ["#5e4a3c", "#54423a", "#665040"]                          # the ship's frames: dark, oiled
IRON = ["#3e3a38", "#474240", "#363230"]
CHAIN = ["#2f2c2b", "#383432"]
SPAR = ["#b49c7e", "#a8907a", "#bea688"]                         # a spar, bare and silvered by the wind
WHITE = ["#dcd8cc", "#d2cec2", "#e4e0d6"]                        # whitewash
CANVAS = ["#d2cab6", "#c8c0aa", "#dad2be"]
SIG = {"red": "#b0483c", "gold": "#d8c070", "white": "#e4e0d6", "blue": "#3f6a8a"}   # Alexandrian signal colours
PAGE = ["#e8e0cc", "#ded6c0"]

TX, TZ = PM.TOWER
BHW, THW = PM.BASE_HW, PM.TOP_HW
DK = F + PM.DECK                         # the deck's top
DOV = 70.0                               # the deck's overhang past the legs' tops
DHW = THW + DOV                          # the deck's half width
MIRROR_TILT = 0.0                        # degrees: tips the mirror further up (0 = aimed at the monastery)

# ---- the land: the spur's top, in the plan's frame. Its lip runs ~85 outside the floor along the front and round the tip,
# curves in to the path on the right, and runs on off the right edge toward the yard; the back lip is well behind the
# tower (from this camera the land behind the floor is a few rows only)
LAND = [(-720.0, -1985.0), (520.0, -1985.0), (930.0, -1905.0), (1130.0, -1815.0), (1350.0, -1785.0), (1800.0, -1820.0),
        (3000.0, -1900.0), (9000.0, -2100.0), (9000.0, 2600.0), (3000.0, 1700.0), (1500.0, 1250.0), (500.0, 1000.0),
        (-300.0, 900.0), (-850.0, 600.0), (-1150.0, 50.0), (-1240.0, -500.0), (-1235.0, -1100.0), (-1240.0, -1400.0),
        (-1165.0, -1720.0), (-960.0, -1945.0)]
LIP = LAND + [LAND[0]]
PATH = [(3200.0, -1450.0), (1300.0, -1375.0), (800.0, -1250.0), (300.0, -1000.0), (-100.0, -800.0), (-250.0, -700.0)]
TRACK = [(100.0, -1150.0), (-500.0, -1300.0), (-950.0, -1450.0)]          # the fainter track out to the tip

X0, Z0, CELL = float(S.npz["x0"]), float(S.npz["z0"]), float(S.npz["cell"])
DIST = S.npz["dist"]


def _cell(x, n):
    hh, ww = DIST.shape
    ci = np.clip(((np.asarray(n) - Z0) / CELL).astype(int), 0, hh - 1)
    cj = np.clip(((np.asarray(x) - X0) / CELL).astype(int), 0, ww - 1)
    return ci, cj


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


def terrain(x, n):
    """The ground's height at (x, n) ABOVE THE FLOOR (Stage.ground adds the floor's own height) and whether it is the
    spur's top (True) or the drop (False)."""
    x, n = np.asarray(x, float), np.asarray(n, float)
    land = PL._inside_poly(x, n, LAND)
    wob = np.sin(x / 140.0 + np.cos(n / 95.0)) * np.cos(x / 61.0 - n / 77.0)
    ci, cj = _cell(x, n)
    d = DIST[ci, cj]
    s = dist_to(x, n, [LIP])
    # the top: a little uneven away from the floor, rounding down a hand's breadth at the lip
    level = 16.0 * wob * np.clip((d - 220.0) / 300.0, 0, 1) - 30.0 * np.clip(1.0 - s / 70.0, 0, 1) * land
    # the drop: broad ribbed steps from the lip down to the Mist, buttresses and gullies down the faces
    rib = (110 * np.sin(x / 150.0 + 0.7 * np.sin(n / 210.0)) + 50 * np.sin(n / 61.0 + x / 90.0 + 1.3)
           + 45 * np.sin(x / 41.0 + 0.9 * np.sin(n / 73.0)))
    sf = np.maximum(s + rib * np.clip(s / 250.0, 0, 1), 0)
    drop = -30.0 + (MIST + 30.0) * stair(sf / 1400.0, 5, riser=0.7) + 45 * wob * np.clip(s / 150.0, 0, 1)
    return np.where(land, level, drop), land


def height(d, x, n):
    return terrain(x, n)[0]


def colour(d, x, n):
    z, land = terrain(x, n)
    d = np.asarray(d)
    mott = (0.5 + 0.5 * np.sin(x / 83.0 + np.cos(n / 117.0) * 2.0))[..., None]
    grain = (0.5 + 0.5 * np.sin(x / 23.0 + np.sin(n / 31.0) * 2.3) * np.cos(n / 19.0 - x / 47.0))[..., None]
    patch = (0.5 + 0.5 * np.sin(x / 330.0 + 1.1) * np.cos(n / 280.0 - 0.4))[..., None]
    # the top: packed earth, a cool grey-brown (flat ground in the sun went pale beige in earlier rooms: keep it dark)
    earth, earth2 = hexc("#544d46"), hexc("#5e564f")
    c_top = (earth * (1 - mott) + earth2 * mott) * (0.9 + 0.16 * patch) * (0.96 + 0.08 * grain)
    on_path = np.clip(1.0 - (dist_to(x, n, [PATH]) - 170.0) / 60.0, 0, 1)[..., None]
    on_track = np.clip(1.0 - (dist_to(x, n, [TRACK]) - 80.0) / 50.0, 0, 1)[..., None] * 0.6
    trod = hexc("#675a4d") * (0.92 + 0.12 * grain)
    c_top = c_top * (1 - on_path) + trod * on_path
    c_top = c_top * (1 - on_track) + trod * on_track
    foot = np.clip(1.0 - np.hypot(x - TX, n + 700.0) / 600.0, 0, 1)[..., None] * 0.35        # worn round the tower's foot
    c_top = c_top * (1 - foot) + hexc("#625547") * foot
    # the faces: strata level across them, darker the further down, hazing into the Mist at the bottom
    rock, rock2, rock3 = hexc("#58524c"), hexc("#433e3a"), hexc("#665e57")
    band = (0.5 + 0.5 * np.sin(z / 55.0 + np.sin(x / 400.0) * 1.2))[..., None] ** 1.5
    c_rock = rock * (1 - band) + rock2 * band
    c_rock = np.where((band > 0.85) & (mott > 0.5), rock3, c_rock)
    gully = np.clip(np.sin(x / 41.0 + 0.9 * np.sin(n / 73.0)) * 1.4 - 0.4, 0, 1)[..., None]   # streaks down the gullies
    c_rock = c_rock * (1 - 0.35 * gully)
    c = np.where(land[..., None], c_top, c_rock)
    if z.ndim == 2:                       # a vertex well below its highest neighbour is on a face: darker
        zp = np.pad(z, 1, mode="edge")
        nb = np.maximum.reduce([zp[:-2, 1:-1], zp[2:, 1:-1], zp[1:-1, :-2], zp[1:-1, 2:]])
        below = np.clip((nb - z - 60.0) / 300.0, 0, 1)[..., None]
        c = c * (1 - 0.45 * below) + hexc("#47423e") * 0.45 * below
    down = np.clip(-z / 700.0, 0, 1)[..., None] * (~land)[..., None]
    c = c * (1 - 0.5 * down)
    deep = np.clip((-z - 1200.0) / 2400.0, 0, 0.85)[..., None] * (~land)[..., None]
    swirl = (0.5 + 0.5 * np.sin(x / 400.0 + np.sin(n / 330.0) * 1.7))[..., None]
    c_mist = hexc(MIST_COLS[0]) * (1 - swirl) + hexc(MIST_COLS[1]) * swirl
    return c * (1 - deep) + c_mist * deep


S.ground(height=height, colour=colour, step=40.0, extent=(-7200, -6500, 7200, 20000))
for nm, (x, n) in (("the floor's middle", (0.0, -1300.0)), ("the tower's foot", (TX, TZ)), ("the crank", PM.CRANK),
                   ("the logbook", PM.LOGBOOK), ("the mast", PM.MAST), ("the back lip", (0.0, 900.0)),
                   ("past the tip", (-1700.0, -1300.0)), ("below the front lip", (0.0, -2400.0))):
    print(f"GROUND CHECK: {nm} at {S.ground_at(x, n):.0f}, the floor at {S.floor_at(x, n):.0f}")


# ---- the far sheet: the Mist from the ground mesh's far edge out to the edge of the view, greying far off
def far_sheet(z0=19990.0, z1=195000.0, half=90000.0, k=60, m=90):
    zs = z0 + (z1 - z0) * (np.linspace(0, 1, k) ** 1.6)
    xs = np.linspace(-half, half, m)
    X, Z = np.meshgrid(xs, zs)
    t = np.clip((Z - z0) / 60000.0, 0, 1) ** 0.7
    swirl = 0.5 + 0.5 * np.sin(X / 7000.0 + np.sin(Z / 9000.0) * 1.8) * np.cos(Z / 5200.0 - X / 11000.0)
    col = (hexc(FAR_NEAR)[None, None] * (1 - t[..., None]) + hexc(FAR_FAR)[None, None] * t[..., None])
    col = col * (0.93 + 0.12 * swirl[..., None])
    V = np.stack([X.ravel(), Z.ravel(), np.full(X.size, F + MIST)], -1)
    ii, jj = np.meshgrid(np.arange(k - 1), np.arange(m - 1), indexing="ij")
    a = (ii * m + jj).ravel()
    S.mb().add(V, col.reshape(-1, 3), quads=np.stack([a, a + 1, a + m + 1, a + m], -1))


far_sheet()


# ---- small builders (the camp's)
def prism(mb, outline, origin, u, v, nrm, t0, t1, col, scale=1.0, centre=(0.0, 0.0)):
    """A flat shape (``outline``: (u, v) points round it, star-shaped from ``centre``) given thickness from t0 to t1 along
    ``nrm``, in the plane through ``origin`` spanned by ``u`` and ``v``."""
    o, u, v, nrm = (np.asarray(a, float) for a in (origin, u, v, nrm))
    cu, cv = centre
    pts = [(cu + (pu - cu) * scale, cv + (pv - cv) * scale) for pu, pv in outline]
    k = len(pts)
    ring = lambda t: [o + u * pu + v * pv + nrm * t for pu, pv in pts]  # noqa: E731
    verts = ring(t0) + ring(t1) + [o + u * cu + v * cv + nrm * t0, o + u * cu + v * cv + nrm * t1]
    tris = [(i, 2 * k, (i + 1) % k) for i in range(k)] + [(k + (i + 1) % k, 2 * k + 1, k + i) for i in range(k)]
    quads = [(i, (i + 1) % k, k + (i + 1) % k, k + i) for i in range(k)]
    mb.add(verts, col, tris=tris, quads=quads)


def tbox(mb, a, b, w, t, col, up=(0.0, 0.0, 1.0)):
    """A beam of ``w`` x ``t`` section from point a to point b (x, n, up): ``w`` across ``up`` (a plank's thickness when it
    lies in a face), ``t`` in the plane of the axis and ``up`` (its visible width)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ax = b - a
    L = float(np.linalg.norm(ax))
    ax = ax / L
    upv = np.asarray(up, float)
    side = np.cross(ax, upv)
    if np.linalg.norm(side) < 1e-6:
        side = np.cross(ax, np.array([0.0, 1.0, 0.0]))
    side /= np.linalg.norm(side)
    nrm = np.cross(side, ax)
    v = []
    for p in (a, b):
        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            v.append(p + side * sx * w / 2 + nrm * sy * t / 2)
    mb.add(v, col, quads=[(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])


def circle(c, r, u, v, k=24):
    c, u, v = (np.asarray(a, float) for a in (c, u, v))
    return [tuple(c + r * (math.cos(a) * u + math.sin(a) * v)) for a in np.linspace(0, 2 * math.pi, k + 1)]


def hull_plank(mb, a, b, w, t, up=(0.0, 0.0, 1.0), stripe=None):
    """One of the Thistle's hull planks from a to b: faded red or bare, and now and then the cream trim stripe across it."""
    painted = R.uniform() < 0.6
    tbox(mb, a, b, w, t, pick(R, PINK if painted else BARE, jitter=0.08), up=up)
    if stripe if stripe is not None else R.uniform() < 0.25:
        a, b = np.asarray(a, float), np.asarray(b, float)
        s = R.uniform(0.25, 0.7)
        tbox(mb, a + (b - a) * s, a + (b - a) * (s + 0.12), w + 4, t * 0.45, hexc(TRIM) * R.uniform(0.9, 1.0), up=up)


def waxy(pos, size):
    x, n, z = pos
    for j in range(int(R.integers(3, 6))):
        a = R.uniform(0, 2 * math.pi)
        rr = size * R.uniform(0.35, 0.7)
        B.blob(S.mb(), (x + math.cos(a) * size * 0.5, n + math.sin(a) * size * 0.5, z + rr * 0.3), (rr, rr, rr * 0.55),
               pick(R, WAXY), R, lump=0.2)


# ---- the Mist past the tip is the ground's own swirl, no puffs: seen from this height they read as grey slabs or ice

# ==================================================================================================== the TOWER
# four of the Thistle's frames for legs, splayed; girts and X-braces of hull planks in three bays; the deck on beams
LEG_TOP = DK - 60.0
LEVELS = [F, F + 230.0, F + 440.0, LEG_TOP]


def leg_at(sx, sz, h):
    """Where leg (sx, sz) (each -1 or +1) stands at height h: the legs run straight from the floor to under the deck."""
    t = np.clip((h - F) / (LEG_TOP - F), 0, 1)
    hw = BHW + (THW - BHW) * t
    return (TX + sx * hw, TZ + sz * hw, h)


frame = S.mb()
for sx in (-1, 1):
    for sz in (-1, 1):
        g = S.ground_at(*leg_at(sx, sz, F)[:2])
        pts = []
        for t in np.linspace(0, 1, 6):
            p = np.asarray(leg_at(sx, sz, F + (LEG_TOP - F) * t), float)
            bow = 22.0 * math.sin(math.pi * t)                     # a ship's frame keeps a little of its curve
            pts.append((p[0] + sx * bow, p[1] + sz * bow * 0.3, (g - 40) if t == 0 else p[2]))
        B.tube(frame, pts, [38, 35, 33, 31, 30, 30], pick(R, RIB), sides=7)
        fx, fn, _ = leg_at(sx, sz, F)
        B.box(S.mb(), (fx, fn, g - 30), (150, 150, 60), pick(R, ["#7a726a", "#857c72", "#6e6760"]))   # its stone pad
        B.box(S.mb(), (fx, fn, g + 20), (84, 84, 60), pick(R, IRON))                                    # an iron shoe
# the girts round each level, and an X of hull planks in each bay of each face
FACES = [((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))]
for lv in LEVELS[1:]:
    for (c1, c2) in FACES:
        a, b = np.asarray(leg_at(*c1, lv)), np.asarray(leg_at(*c2, lv))
        out = np.array([(c1[0] + c2[0]) / 2.0, (c1[1] + c2[1]) / 2.0, 0.0]) * 24.0
        hull_plank(S.mb(), a + out, b + out, 22, 70, stripe=False)
for h0, h1 in zip(LEVELS[:-1], LEVELS[1:]):
    for (c1, c2) in FACES:
        out = np.array([(c1[0] + c2[0]) / 2.0, (c1[1] + c2[1]) / 2.0, 0.0]) * 42.0
        for (p, q) in (((c1, h0 + 35), (c2, h1 - 35)), ((c2, h0 + 35), (c1, h1 - 35))):
            a = np.asarray(leg_at(*p[0], p[1])) + out
            b = np.asarray(leg_at(*q[0], q[1])) + out
            hull_plank(S.mb(), a, b, 16, 48)
        for lvl in (h0, h1):                                       # rivets where the braces cross the legs
            for c in (c1, c2):
                pc = np.asarray(leg_at(*c, lvl), float) + out * 1.3
                B.box(S.mb(), (pc[0], pc[1], pc[2] - 7), (14, 14, 14), pick(R, RIVET))
# the deck: beams, planks of the hull fore and aft, a fascia of hull planks with the trim stripe round its edge
for sz in (-1, 1):
    B.box(S.mb(), (TX, TZ + sz * THW, LEG_TOP - 10), (2 * DHW, 60, 70), pick(R, RIB))
for sx in (-1, 1):
    B.box(S.mb(), (TX + sx * THW, TZ, LEG_TOP - 10), (60, 2 * DHW, 70), pick(R, RIB))
NP = 7
for i in range(NP):
    x = TX - DHW + (i + 0.5) * 2 * DHW / NP
    B.box(S.mb(), (x, TZ, DK - 36), (2 * DHW / NP - 6, 2 * DHW, 36), pick(R, PINK + BARE, jitter=0.07))
for (a, b) in FACES:
    pa = np.array([TX + a[0] * (DHW + 12), TZ + a[1] * (DHW + 12), DK - 80.0])
    pb = np.array([TX + b[0] * (DHW + 12), TZ + b[1] * (DHW + 12), DK - 80.0])
    tbox(S.mb(), pa, pb, 22, 90, pick(R, PINK, jitter=0.05))
    tbox(S.mb(), pa + np.array([0, 0, 14.0]), pb + np.array([0, 0, 14.0]), 26, 22, hexc(TRIM))
    for t in np.linspace(0.1, 0.9, 6):                             # rivets along it
        pr = pa + (pb - pa) * t
        out = np.array([(a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0, 0.0]) * 15.0
        B.box(S.mb(), tuple(pr + out - np.array([0, 0, 32.0])), (12, 12, 12), pick(R, RIVET))

# the parapet: a length of the ship's own bulwark on the left, back and right sides, its rail on top; an open rail at the
# front, low enough to keep clear of the mirror's lower rim
PAR_H = 230.0
for (a, b) in (((-1, -1), (-1, 1)), ((-1, 1), (1, 1)), ((1, 1), (1, -1))):
    pa = np.array([TX + a[0] * (DHW - 14), TZ + a[1] * (DHW - 14)])
    pb = np.array([TX + b[0] * (DHW - 14), TZ + b[1] * (DHW - 14)])
    L = float(np.linalg.norm(pb - pa))
    k = int(L // 70)
    stripe_h = DK + R.uniform(100, 160)
    for i in range(k):
        p = pa + (pb - pa) * (i + 0.5) / k
        hull_plank(S.mb(), (p[0], p[1], DK - 10), (p[0], p[1], DK + PAR_H + R.uniform(-15, 12)), 24, L / k - 6,
                   up=(pb[0] - pa[0], pb[1] - pa[1], 0.0), stripe=False)
    tbox(S.mb(), (pa[0], pa[1], stripe_h), (pb[0], pb[1], stripe_h), 30, 34, hexc(TRIM) * 0.96)   # the trim stripe, unbroken
    tbox(S.mb(), (pa[0], pa[1], DK + PAR_H + 8), (pb[0], pb[1], DK + PAR_H + 8), 44, 30, pick(R, PAL["wood"]))  # the rail
GAP = 170.0                                                        # the front rail stops short of the ladder's head
FZ = TZ - DHW + 14
for sx in (-1, 1):
    for x in (TX + sx * (DHW - 14), TX + sx * GAP):
        B.box(S.mb(), (x, FZ, DK - 10), (30, 30, 190), pick(R, RIB))
    for hh in (DK + 90, DK + 170):
        tbox(S.mb(), (TX + sx * (DHW - 14), FZ, hh), (TX + sx * GAP, FZ, hh), 26, 26, pick(R, PAL["wood_pale"]))
# on the deck: the lookout's chest (back-left), a stool, a horn hung on the right front post, a hooded lantern
B.box(S.mb(), (TX - 150, TZ + 200, DK), (150, 90, 120), pick(R, PINK))
B.box(S.mb(), (TX - 150, TZ + 200, DK + 120), (160, 100, 18), pick(R, IRON))
B.cylinder(S.mb(), (TX - 190, TZ - 160, DK), 45, 180, pick(R, PAL["wood"]), segs=8)
B.lathe(S.mb(), [(8, 0), (20, 55), (32, 105), (44, 130)], (TX + DHW - 26, FZ - 26, DK + 110), pick(R, GILT), segs=8,
        close_top=False)
B.box(S.mb(), (TX + 110, TZ + DHW - 45, DK + 150), (50, 50, 75), pick(R, IRON))
B.box(S.mb(), (TX + 110, TZ + DHW - 45, DK + 225), (66, 66, 22), pick(R, IRON))
# the flag pole at the back-left corner: a red pennant at its head, a hoist of signal flags on its halyard, streaming right
FPX, FPZ = TX - DHW + 26, TZ + DHW - 26
FP_TOP = DK + 560.0                       # its head stays a few rows inside the held window's top (canvas row 224)
B.tube(S.mb(), [(FPX, FPZ, DK - 20), (FPX, FPZ, FP_TOP)], [15, 10], pick(R, SPAR), sides=6)
B.cone(S.mb(), (FPX, FPZ, FP_TOP), 18, 32, pick(R, GILT), segs=6)
for j in range(6):
    w = 60.0
    B.box(S.mb(), (FPX + 34 + j * w, FPZ, FP_TOP - 70 - j * 3), (w, 6, 64 - j * 8), hexc(SIG["red"]) * R.uniform(0.85, 1.0),
          yaw_deg=R.uniform(-6, 6))
for j, (c0, c1) in enumerate((("blue", "white"), ("gold", "red"), ("white", "blue"))):
    hh = FP_TOP - 175 - j * 95
    B.box(S.mb(), (FPX + 60, FPZ, hh), (90, 6, 80), hexc(SIG[c0]), yaw_deg=R.uniform(-8, 8))
    B.box(S.mb(), (FPX + 60, FPZ - 5, hh + 20), (40, 6, 40), hexc(SIG[c1]), yaw_deg=R.uniform(-8, 8))
B.tube(S.mb(), [(FPX + 12, FPZ, FP_TOP - 30), (FPX + 15, FPZ, DK + 240)], 3, pick(R, ROPE), sides=3)

# ==================================================================================================== the MIRROR (piece 10)
# on a turntable (its pivot) in a yoke; aimed back at the monastery: behind the camera, a little to the right, and a few
# degrees up. Everything that tips with it is piece 10; the turntable and the yoke stay in the plate.
mir = S.mb("vc", 10)
glass = S.mb("vc_gloss", 10)
R_GLASS, R_OUT = 175.0, 205.0
UPV = np.array([0.0, 0.0, 1.0])
AIM = np.array([0.35, -0.94, 0.0])
AIM /= np.linalg.norm(AIM)
MU = np.cross(UPV, AIM)
MU /= np.linalg.norm(MU)                                           # the trunnions' axis: level, to the right
tilt = math.radians(8.0 + MIRROR_TILT)
MN = AIM * math.cos(tilt) + UPV * math.sin(tilt)                   # the mirror's face
MV = np.cross(MN, MU)                                              # up the mirror's face
MC = np.array([TX, TZ + 30.0, DK + 370.0])
# the turntable and the yoke (plate)
B.cylinder(S.mb(), (MC[0], MC[1], DK), 110, 40, pick(R, PAL["wood_dark"]), segs=16)
B.cylinder(S.mb(), (MC[0], MC[1], DK + 40), 118, 12, pick(R, IRON), segs=16)
YK = R_OUT + 40.0
yaw_u = math.degrees(math.atan2(MU[1], MU[0]))
tbox(S.mb(), MC - MU * (YK + 18) + np.array([0, 0, -(MC[2] - DK) + 66]),
     MC + MU * (YK + 18) + np.array([0, 0, -(MC[2] - DK) + 66]), 50, 56, pick(R, RIB))
for s in (-1, 1):
    base = MC + MU * s * YK
    tbox(S.mb(), (base[0], base[1], DK + 50), (base[0], base[1], MC[2] + 50), 46, 46, pick(R, RIB), up=tuple(AIM))
    B.box(S.mb(), (base[0], base[1], MC[2] + 40), (66, 66, 22), pick(R, IRON), yaw_deg=yaw_u)
    B.tube(mir, [tuple(MC + MU * s * (R_OUT - 8)), tuple(MC + MU * s * (YK + 50))], 18, pick(R, IRON), sides=8)   # trunnion
# the frame: an oak disc behind the glass, an iron band round it, iron straps across its back
prism(mir, [(R_OUT * math.cos(a), R_OUT * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 28, endpoint=False)], MC, MU,
      MV, MN, -38, 0, pick(R, PAL["wood_dark"]))
prism(glass, [(R_GLASS * math.cos(a), R_GLASS * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 28, endpoint=False)], MC,
      MU, MV, MN, 0, 5, hexc("#dfe3e6"))
B.tube(mir, circle(MC + MN * 3, R_OUT - 11, MU, MV, 32), 13, pick(R, IRON), sides=6)
for a in (math.radians(30), math.radians(150)):
    d = math.cos(a) * MU + math.sin(a) * MV
    tbox(mir, MC - MN * 42 - d * R_OUT * 0.95, MC - MN * 42 + d * R_OUT * 0.95, 16, 32, pick(R, IRON), up=tuple(MN))
# the sighting vane on top: a rod along the aim with a ring at its far end
top = MC + MV * (R_OUT + 8)
B.tube(mir, [tuple(top - MN * 50), tuple(top + MN * 110)], 7, pick(R, GILT), sides=5)
B.tube(mir, circle(top + MN * 110 + MV * 18, 18, MU, MV, 12), 4, pick(R, GILT), sides=4)
# the toothed quadrant on its right trunnion, outside the yoke, centred on the axis: the chains pull its two ends
QC = MC + MU * (YK + 42)
QR = 160.0
q_arc = [tuple(QC + QR * (math.cos(a) * MN + math.sin(a) * MV)) for a in np.linspace(math.radians(200), math.radians(340), 12)]
B.tube(mir, q_arc, 11, pick(R, IRON), sides=6)
for p in q_arc[1:-1]:
    p = np.asarray(p)
    B.tube(mir, [tuple(p), tuple(p + (p - QC) / QR * 18)], 5, pick(R, IRON), sides=4)   # its teeth
for p in (q_arc[0], q_arc[-1], q_arc[len(q_arc) // 2]):
    tbox(mir, QC, p, 12, 18, pick(R, IRON), up=tuple(MU))                                # its spokes
Q_FRONT, Q_BACK = np.asarray(q_arc[-1]), np.asarray(q_arc[0])

# ==================================================================================================== the LADDER
LX, LZ0 = PM.LADDER_FOOT
LZ1 = TZ - DHW - 10.0                                             # it rests on the deck's front edge
LTOP = DK + 160.0
lz_top = LZ0 + (LZ1 - LZ0) * (LTOP - F) / (DK - F)
for s in (-1, 1):
    B.tube(S.mb(), [(LX + s * 130, LZ0, S.ground_at(LX, LZ0) - 20), (LX + s * 130, lz_top, LTOP)], 15,
           pick(R, PAL["wood_pale"]), sides=6)
for hh in np.arange(F + 90.0, DK + 15, 90.0):
    zz = LZ0 + (LZ1 - LZ0) * (hh - F) / (DK - F)
    B.tube(S.mb(), [(LX - 130, zz, hh), (LX + 130, zz, hh)], 10, pick(R, PAL["wood_pale"]), sides=5)

# ==================================================================================================== the CRANK
# the Thistle's helm wheel facing us on its axle at a working height, two trestles behind it, the chain drum between them
CX, CZ = PM.CRANK
CH = F + 340.0                                                    # the axle's height
for zz in (CZ + 50.0, CZ + 210.0):                               # the trestles
    for s in (-1, 1):
        tbox(S.mb(), (CX + s * 120, zz, S.ground_at(CX, zz) - 20), (CX + s * 20, zz, CH + 40), 50, 50, pick(R, RIB),
             up=(1.0, 0.0, 0.0))
    B.box(S.mb(), (CX, zz, CH + 25), (100, 60, 50), pick(R, RIB))
B.tube(S.mb(), [(CX, CZ - 45, CH), (CX, CZ + 250, CH)], 20, pick(R, IRON), sides=8)                      # the axle
B.tube(S.mb(), [(CX, CZ + 80, CH), (CX, CZ + 180, CH)], 70, pick(R, PAL["wood"]), sides=14)              # the drum
for zz in np.linspace(CZ + 88, CZ + 172, 5):                                                            # chain on it
    B.tube(S.mb(), circle((CX, zz, CH), 73, (1, 0, 0), (0, 0, 1), 16), 6, pick(R, CHAIN), sides=4)
B.box(S.mb(), (CX + 90, CZ + 130, CH - 110), (32, 32, 110), pick(R, IRON))                              # the pawl's post
tbox(S.mb(), (CX + 90, CZ + 130, CH), (CX + 50, CZ + 130, CH + 55), 16, 16, pick(R, IRON))              # the pawl
WR = 140.0
wc = np.array([CX, CZ - 20.0, CH])
B.tube(S.mb(), circle(wc, WR, (1, 0, 0), (0, 0, 1), 28), 14, pick(R, PAL["wood"]), sides=6)              # the rim
B.tube(S.mb(), circle(wc - np.array([0, 7.0, 0]), WR, (1, 0, 0), (0, 0, 1), 28), 5, pick(R, GILT), sides=4)  # its brass band
for k in range(8):
    a = k * math.pi / 4 + math.pi / 8
    d = np.array([math.cos(a), 0.0, math.sin(a)])
    B.tube(S.mb(), [tuple(wc + d * 32), tuple(wc + d * WR)], 10, pick(R, PAL["wood_dark"]), sides=5)      # a spoke
    B.tube(S.mb(), [tuple(wc + d * (WR + 8)), tuple(wc + d * (WR + 38)), tuple(wc + d * (WR + 55))],
           [11, 14, 9], pick(R, PAL["wood"]), sides=6)                                                    # its handle
B.tube(S.mb(), [tuple(wc - np.array([0, 32.0, 0])), tuple(wc + np.array([0, 24.0, 0]))], 36, pick(R, GILT), sides=10)  # hub

# the chains: off the drum, up past the front-right leg through a sheave block under the deck's corner, to the quadrant
SHEAVE = np.array([TX + THW + 40.0, TZ - THW - 40.0, DK - 130.0])
B.box(S.mb(), tuple(SHEAVE - np.array([0, 0, 42.0])), (50, 76, 92), pick(R, RIB))
B.tube(S.mb(), circle(SHEAVE, 38, (0, 1, 0), (0, 0, 1), 12), 8, pick(R, IRON), sides=4)
for dz, q in ((-12.0, Q_FRONT), (12.0, Q_BACK)):
    a = np.array([CX, CZ + 130 + dz, CH + 73])
    b = SHEAVE + np.array([0, dz, 34.0])
    mid = (a + b) / 2 - np.array([0, 0, 20.0])                    # a little sag
    B.tube(S.mb(), [tuple(a), tuple(mid), tuple(b)], 6, pick(R, CHAIN), sides=4)
    B.tube(S.mb(), [tuple(b), tuple(q)], 6, pick(R, CHAIN), sides=4)

# ==================================================================================================== the SIGNAL MAST
MX, MZ = PM.MAST
mg = S.ground_at(MX, MZ)
M_TOP = F + 1250.0
YARD_H = F + 950.0
B.tube(S.mb(), [(MX, MZ, mg - 40), (MX, MZ, M_TOP)], [30, 19], pick(R, SPAR), sides=8)                  # the spar
B.cone(S.mb(), (MX, MZ, M_TOP), 26, 44, pick(R, GILT), segs=6)
YARD_L, YARD_R = MX - 380.0, MX + 110.0                          # the yard runs out over the tip, clear of the tower
tbox(S.mb(), (YARD_L - 20, MZ, YARD_H), (YARD_R, MZ, YARD_H), 22, 26, pick(R, SPAR))                    # the yard
B.box(S.mb(), (MX, MZ, mg - 20), (190, 190, 80), pick(R, ["#7a726a", "#857c72"]))                       # its footing
for xe in (YARD_L, YARD_R):                                                                             # lifts to the yardarms
    B.tube(S.mb(), [(MX, MZ, M_TOP - 50), (xe, MZ, YARD_H + 10)], 3, pick(R, ROPE), sides=3)
# two hoists on the yard's long arm, the flags streaming right with the wind off the tip (the story's north)
HOISTS = [(YARD_L + 20 - MX, [("red", "white"), ("gold", None), ("blue", "gold"), ("white", "red")]),
          (YARD_L + 210 - MX, [("blue", None), ("red", "gold"), ("white", "blue")])]
for dx, flags in HOISTS:
    hx = MX + dx
    B.tube(S.mb(), [(hx, MZ, YARD_H), (hx, MZ, YARD_H - 100 - len(flags) * 105)], 3, pick(R, ROPE), sides=3)
    for j, (c0, c1) in enumerate(flags):
        hh = YARD_H - 120 - j * 105
        B.box(S.mb(), (hx + 56, MZ, hh), (108, 6, 92), hexc(SIG[c0]) * R.uniform(0.9, 1.0), yaw_deg=R.uniform(-6, 6))
        if c1:
            B.box(S.mb(), (hx + 56, MZ - 5, hh + 27), (108, 6, 36), hexc(SIG[c1]), yaw_deg=R.uniform(-6, 6))
    B.tube(S.mb(), [(hx, MZ, YARD_H - 100 - len(flags) * 105), (MX + dx * 0.15, MZ, F + 220)], 3, pick(R, ROPE), sides=3)
for j in range(7):                                                                                      # the pennant
    w = 70.0
    B.box(S.mb(), (MX + 40 + j * w, MZ, M_TOP - 60 - j * 3), (w, 6, 58 - j * 7), hexc(SIG["red"]) * R.uniform(0.85, 1.0),
          yaw_deg=R.uniform(-6, 6))
for (gx, gz) in ((MX - 160, MZ - 260), (MX + 260, MZ + 380), (MX - 120, MZ + 420)):                    # guy ropes
    gz0 = S.ground_at(gx, gz)
    B.tube(S.mb(), [(MX, MZ, M_TOP - 100), (gx, gz, gz0 + 30)], 3, pick(R, ROPE), sides=3)
    B.box(S.mb(), (gx, gz, gz0 - 10), (22, 22, 54), pick(R, PAL["wood_dark"]))
# the flag locker at its foot: pigeonholes, a corner of each folded flag showing
LKX, LKZ = MX + 220.0, MZ - 20.0
B.box(S.mb(), (LKX, LKZ, mg - 10), (200, 110, 260), pick(R, PINK))
for r in range(3):
    for c in range(4):
        hx, hh = LKX - 75 + c * 50, mg + 35 + r * 70
        B.box(S.mb(), (hx, LKZ - 56, hh), (40, 6, 52), hexc("#2c2624"))
        B.box(S.mb(), (hx, LKZ - 60, hh), (34, 6, 16), hexc(SIG[("red", "gold", "white", "blue")[(r + c) % 4]]))
B.box(S.mb(), (LKX, LKZ, mg + 250), (216, 126, 20), pick(R, BARE))

# ==================================================================================================== the LOGBOOK
# a standing desk (a person is 560 tall), its top sloping toward the reader
LBX, LBZ = PM.LOGBOOK
lg = S.ground_at(LBX, LBZ)
B.box(S.mb(), (LBX, LBZ, lg - 20), (70, 70, 310), pick(R, RIB))                                         # its post
slope = math.radians(20.0)
du = np.array([1.0, 0.0, 0.0])
dv = np.array([0.0, math.cos(slope), math.sin(slope)])                                                  # up the desk, away
dn = np.cross(du, dv)
DESK = np.array([LBX, LBZ, lg + 330.0])
prism(S.mb(), [(-150, -100), (150, -100), (150, 100), (-150, 100)], DESK, du, dv, dn, -30, 0, pick(R, PAL["wood"]))
prism(S.mb(), [(-138, -84), (-5, -84), (-5, 88), (-138, 88)], DESK, du, dv, dn, 0, 11, hexc(PAGE[0]))          # the log, open
prism(S.mb(), [(5, -84), (138, -84), (138, 88), (5, 88)], DESK, du, dv, dn, 0, 11, hexc(PAGE[1]))
for k in range(6):                                                                                      # lines of her hand
    for s in (-1, 1):
        v = -66 + k * 26
        prism(S.mb(), [(s * 24, v), (s * 118, v), (s * 118, v + 5), (s * 24, v + 5)], DESK, du, dv, dn, 11, 13,
              hexc("#4a4038"))
B.box(S.mb(), (LBX + 120, LBZ + 50, lg + 320), (40, 40, 32), hexc("#2a2622"))                           # the ink pot
# its hood: two posts behind, a pent roof of hull planks out over the desk, a hooded lantern hung from it
for s in (-1, 1):
    B.box(S.mb(), (LBX + s * 190, LBZ + 170, lg - 20), (50, 50, 840), pick(R, RIB))
for i in range(5):
    xx = LBX - 225 + (i + 0.5) * 450 / 5
    hull_plank(S.mb(), (xx, LBZ + 200, lg + 820), (xx, LBZ - 220, lg + 740), 20, 450 / 5 - 4, up=(1.0, 0.0, 0.0),
               stripe=False)
B.tube(S.mb(), [(LBX - 100, LBZ - 180, lg + 750), (LBX - 100, LBZ - 180, lg + 640)], 4, pick(R, IRON), sides=3)
B.box(S.mb(), (LBX - 100, LBZ - 180, lg + 555), (56, 56, 85), pick(R, IRON))                            # the lantern, its hood
B.box(S.mb(), (LBX - 100, LBZ - 209, lg + 570), (36, 4, 46), hexc("#c8b070"))                           # its glass, unlit by day
# the chest of old logbooks beside it, iron-bound
B.box(S.mb(), (LBX + 290, LBZ + 30, lg), (240, 150, 150), pick(R, PINK))
for dx in (-90, 90):
    B.box(S.mb(), (LBX + 290 + dx, LBZ + 30, lg - 4), (20, 160, 158), pick(R, IRON))
B.box(S.mb(), (LBX + 290, LBZ + 30, lg + 150), (250, 160, 20), pick(R, BARE))

# ==================================================================================================== Lotte's lean-to
# on the right behind the path: a pent roof of hull planks on four posts, a plank back, her bedroll; a brazier, a barrel
LTX0, LTX1, LTZ0, LTZ1 = 1170.0, 1600.0, -950.0, -520.0
for (x, z, hgt) in ((LTX0, LTZ0, 520.0), (LTX1, LTZ0, 520.0), (LTX0, LTZ1, 640.0), (LTX1, LTZ1, 640.0)):
    B.box(S.mb(), (x, z, S.ground_at(x, z) - 20), (44, 44, hgt + 20), pick(R, RIB))
for i in range(5):
    xx = LTX0 - 40 + (i + 0.5) * (LTX1 - LTX0 + 80) / 5
    hull_plank(S.mb(), (xx, LTZ1 + 50, F + 660), (xx, LTZ0 - 70, F + 520), 20, (LTX1 - LTX0 + 80) / 5 - 4, up=(1.0, 0.0, 0.0))
for i in range(5):
    xx = LTX0 + (i + 0.5) * (LTX1 - LTX0) / 5
    hull_plank(S.mb(), (xx, LTZ1 + 10, F - 20), (xx, LTZ1 + 10, F + 640), 22, (LTX1 - LTX0) / 5 - 4, up=(1.0, 0.0, 0.0))
B.box(S.mb(), ((LTX0 + LTX1) / 2, LTZ1 - 110, F), (320, 130, 50), pick(R, CANVAS))                     # the bedroll
B.blob(S.mb(), ((LTX0 + LTX1) / 2 - 130, LTZ1 - 110, F + 60), (50, 60, 26), pick(R, ["#8a5a4a"]), R)      # its rolled blanket
for k in range(4):                                                                                      # firewood under the roof
    B.tube(S.mb(), [(1460.0 + k * 20, -880.0, F + 26 + (k % 2) * 26), (1460.0 + k * 20, -700.0, F + 26 + (k % 2) * 26)],
           20, pick(R, PAL["wood"]), sides=6)
BRZ = (1440.0, -1020.0)                                                                                 # before it, off the path
bg = S.ground_at(*BRZ)
for k in range(3):
    a = k * 2 * math.pi / 3
    tbox(S.mb(), (BRZ[0] + 60 * math.cos(a), BRZ[1] + 60 * math.sin(a), bg), (BRZ[0] + 34 * math.cos(a),
         BRZ[1] + 34 * math.sin(a), bg + 190), 14, 14, pick(R, IRON))
B.lathe(S.mb(), [(26, 0), (68, 34), (80, 76)], (BRZ[0], BRZ[1], bg + 175), pick(R, IRON), segs=12, close_top=False)
B.blob(S.mb("glow_soft"), (BRZ[0], BRZ[1], bg + 245), (50, 50, 18), hexc("#d86a2a"), R)
B.barrel(S.mb(), (1135.0, -760.0, S.ground_at(1135.0, -760.0)), R, r=55, h=120)

# ==================================================================================================== the kerb, rocks, plants
# whitewashed kerb stones along the lip round the tip and the front: flat on the front lip (they lie in front of anyone at
# the floor's front edge), a little taller round the tip, where they stand beside the floor, not in front of it


def along(line, step):
    out = []
    for a, b in zip(line[:-1], line[1:]):
        a, b = np.asarray(a, float), np.asarray(b, float)
        L = float(np.linalg.norm(b - a))
        for t in np.arange(0.0, L, step):
            out.append((a + (b - a) * t / L, (b - a) / L))
    return out


KERB = [(-1150.0, 50.0), (-1240.0, -500.0), (-1235.0, -1100.0), (-1240.0, -1400.0), (-1165.0, -1720.0), (-960.0, -1945.0),
        (-720.0, -1985.0), (520.0, -1985.0), (930.0, -1905.0), (1130.0, -1815.0), (1350.0, -1785.0), (1800.0, -1820.0)]
for p, d in along(KERB, 95.0):
    q = p + np.array([-d[1], d[0]]) * 38.0                        # a little in from the lip (the land is on its left)
    front = d[0] > 0.3                                            # a lip running left to right lies in front of the floor
    hh = R.uniform(9, 14) if front else R.uniform(34, 50)
    B.box(S.mb(), (q[0], q[1], S.ground_at(q[0], q[1]) - 12), (R.uniform(62, 80), R.uniform(48, 62), hh + 12),
          pick(R, WHITE), yaw_deg=math.degrees(math.atan2(d[1], d[0])) + R.uniform(-8, 8))

for (x, n, r) in ((-1050.0, 400.0, 150.0), (-700.0, 650.0, 120.0), (300.0, 750.0, 170.0), (900.0, 550.0, 130.0),
                  (1900.0, -600.0, 160.0), (2100.0, -300.0, 120.0), (650.0, 250.0, 110.0)):
    B.rock(S.mb(), S.on_ground(x, n), (r * 2, r * 1.8, r * 1.3), pick(R, PAL["rock"]), R)
KEEP_CLEAR = [(TX - BHW - 150, TZ - BHW - 150, TX + BHW + 150, TZ + BHW + 150),        # the tower
              (PM.CRANK[0] - 300, PM.CRANK[1] - 120, PM.CRANK[0] + 300, PM.CRANK[1] + 360),     # the crank
              (LBX - 280, LBZ - 280, LBX + 480, LBZ + 300),                                 # the logbook and its chest
              (LTX0 - 150, LTZ0 - 200, LTX1 + 150, LTZ1 + 120),                             # the lean-to and brazier
              (MX - 420, MZ - 400, MX + 400, MZ + 480)]                                     # the mast and its locker
for (x, n) in S.scatter(40, (-1250, -700, 2500, 1200), min_dist=160, max_dist=1400, spacing=200):
    if not PL._inside_poly(np.array([x]), np.array([n]), LAND)[0]:
        continue
    if any(a <= x <= c and b <= n <= d for a, b, c, d in KEEP_CLEAR):
        continue
    if R.uniform() < 0.6:
        waxy(S.on_ground(x, n), R.uniform(40, 65))
    else:
        r = R.uniform(45, 90)
        B.rock(S.mb(), S.on_ground(x, n), (r, r * 0.9, r * 0.7), pick(R, PAL["rock"]), R)
for (x, n) in S.scatter(50, (-2600, -3600, 3000, 3000), min_dist=120, max_dist=1600, spacing=200):     # on the faces' ledges
    z = S.ground_at(x, n) - F
    if PL._inside_poly(np.array([x]), np.array([n]), LAND)[0] or not -1800 < z < -150:
        continue
    if n < -1950 and x > -1300:                                   # the near face: this close a tuft reads as a boulder
        continue
    waxy((x, n, F + z), R.uniform(45, 75))

S.sun(direction=(0.55, 0.30, -0.78), energy=7.0, colour=(1.0, 0.92, 0.82), sky="#b7c3cb", sky_strength=0.7)
S.point("Brazier", (BRZ[0], BRZ[1], bg + 290), colour=(1.0, 0.55, 0.25), power=50.0)
S.render()

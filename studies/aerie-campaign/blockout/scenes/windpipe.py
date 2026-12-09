"""HG_WINDPIPE (31707) -- the Windpipe, blocked out in Blender on the field's exact camera ("cave", pitch 36).

    blender -b -P studies/aerie-campaign/blockout/scenes/windpipe.py -- [--spp 32] [--res 100]

(run.py does this with the right steps around it). Reads out/windpipe/cam.json and out/windpipe/plan.npz; the shapes come
from plans/windpipe.py itself (the chamber, the crack, the plank, the passages, the slots and the sun).

What is here:
  - the ground (bl_block Stage.ground): the floor at 0; the walls of the buttress rising steeply round it, cut away low
    in front so they never hide the floor; the crack across the chamber on its slant, falling away into the dark and
    splitting the walls on both sides (the open air under the plank is a deck); past the far mouth's arch, outside: the
    path running on, and beyond its edge the drop to the Mist
  - the roof the camera never sees, with slots in it, and the light shell round the cave: the sun, high in the
    south-east, falls through the slots in shafts (drawn as glow in the air) onto the plank, the lever and the frieze
  - the monks' plank across the crack, down: two heavy timbers bound with iron, hinged at the near lip; its rope runs
    from a ring at the far end up over the pulley on the hoist post at the near lip and back to the lever, hauled over
    in its socket stone (front piece 11), a blue rag tied to it
  - the frieze along the back wall, one dressed face: a procession of hooded monks with staffs walking east, bowed into
    the wind, toward a great bird with her wings spread over a row of nine bells
  - the far mouth at the back-right: a rock arch (front piece 10) with daylight in it; through it the path running on
    and, far below, the Mist (a sheet out past the ground, where the arch's rays come down on it) with pinnacles in it
  - big grey feathers blown in on the floor before the far mouth, small ones caught in the updraft over the crack; pale
    dust drifted along the floor by the wind; fallen rocks at the wall feet
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hm  # noqa: E402

hm.use_our_rooms()
import bpy  # noqa: E402
import bl_block as B  # noqa: E402
import planlib as PL  # noqa: E402
from bl_block import PAL, hexc, pick  # noqa: E402

S = B.Stage("windpipe")
R = S.rng
PM = S.room.plan()                       # the plan module: the shapes the walkmesh was cut from
CX, CH, CZ = np.asarray(S.cam["ff9"]["pos"], float)
MASK = S.npz["mask"]
X0, Z0, CELL = float(S.npz["x0"]), float(S.npz["z0"]), float(S.npz["cell"])
MH, MW = MASK.shape
LOOPS = [np.asarray(l, float) for l in S.npz["loops"]]

EXTENT = (-3400.0, -3100.0, 3400.0, 6000.0)
H_ROOF = PM.H_ROOF
WALL_H = H_ROOF + 400.0                  # the walls stand up through the roof, so no light leaks between
DEEP = -2600.0                           # the crack's floor
MIST = -4000.0                           # the Mist's surface, past the far mouth
SUN = PM.SUN
MD, MR = PM.MOUTH_D, PM.MOUTH_R          # the far passage's run (north-north-east) and its right hand
AX, AN = PM.ARCH
HW = PM.MOUTH_HW
ROCK = [hexc(c) for c in ("#77706a", "#625c57", "#6c655f", "#5a5450", "#857c74")]
STONE = [hexc(c) for c in ("#948c82", "#a0968a", "#8a8278")]
FEATHER_COLS = ["#8a8a8e", "#76747a", "#9c989c", "#6a6668"]


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def path_dist(x, n, path):
    x, n = np.asarray(x, float), np.asarray(n, float)
    best = np.full(np.broadcast(x, n).shape, np.inf)
    for a, b in zip(path[:-1], path[1:]):
        best = np.minimum(best, PL._point_seg_dist(x, n, a, b))
    return best


def along(x, n):
    """How far past the arch's line (x, n) lies, along the far passage (> 0: outside the buttress)."""
    return (np.asarray(x, float) - AX) * MD[0] + (np.asarray(n, float) - AN) * MD[1]


def lateral(x, n):
    """How far right (east) of the far passage's line (x, n) lies."""
    return (np.asarray(x, float) - AX) * MR[0] + (np.asarray(n, float) - AN) * MR[1]


# ---- the crack: the plan's own centre line, its lip a little ragged
def crack_d(x, n):
    return path_dist(x, n, PM.CRACK_PATH)


def lip(x, n):
    x, n = np.asarray(x, float), np.asarray(n, float)
    return PM.CRACK_HW + 9 * np.sin(x / 47.0 + n / 83.0) + 5 * np.sin(x / 19.0 - n / 31.0)


# ---- what the camera must see over the walls in front of it: the floor and the chamber (the crack in it)
_GX, _GN = np.meshgrid(X0 + (np.arange(MW) + 0.5) * CELL, Z0 + (np.arange(MH) + 0.5) * CELL)
SEEN = MASK | PL._inside_poly(_GX, _GN, PM.CHAMBER)
del _GX, _GN


def _seen(x, n):
    i = np.clip(((n - Z0) / CELL).astype(int), 0, MH - 1)
    j = np.clip(((x - X0) / CELL).astype(int), 0, MW - 1)
    return SEEN[i, j]


def cutaway(x, n):
    """The highest the ground at (x, n) may stand without hiding any floor behind it from the camera (HM_HALL's)."""
    vx, vz = x - CX, n - CZ
    dp = np.hypot(vx, vz)
    ux, uz = vx / np.maximum(dp, 1e-6), vz / np.maximum(dp, 1e-6)
    first = np.full(np.shape(x), np.inf)
    for s in np.arange(20.0, 3400.0, 25.0):
        hit = _seen(x + ux * s, n + uz * s) & ~np.isfinite(first)
        first = np.where(hit, s, first)
    allowed = CH * first / np.maximum(dp + first, 1.0)
    return np.where(np.isfinite(first), allowed * 0.82 - 30.0, np.inf)


def stair(u, k, riser=0.6):
    """A cliff's profile on u in [0, 1]: k risers, each rising over the first ``riser`` of its step and then a ledge."""
    v = np.clip(u, 0, 1) * k
    i = np.minimum(np.floor(v), k - 1)
    f = np.clip((v - i) / riser, 0, 1)
    return (i + f * f * (3 - 2 * f)) / k


BRANCHES = [PL.smooth_path(p, 6) for p in (
    [(-900.0, 300.0), (-980.0, 60.0), (-1120.0, -250.0), (-1090.0, -520.0)],
    [(-700.0, 140.0), (-760.0, -60.0), (-700.0, -240.0)],
    [(560.0, -230.0), (640.0, -520.0), (600.0, -820.0), (700.0, -1050.0)],
    [(980.0, -400.0), (1080.0, -640.0)],
    [(-620.0, 560.0), (-700.0, 760.0), (-660.0, 900.0)],
    [(500.0, 210.0), (560.0, 420.0), (520.0, 640.0)])]
_CACHE = {}


def terrain(d, x, n):
    """The ground's height and what it is: (h, kind) with kind 0 floor, 1 wall, 2 cut-away wall, 3 crack, 4 outside
    ledge, 5 outside drop, 6 outside cliff. Cached for the colour pass (Stage.ground calls height, then colour, on the
    same arrays)."""
    key = id(x)
    if key in _CACHE:
        return _CACHE[key]
    x, n, d = np.asarray(x, float), np.asarray(n, float), np.asarray(d, float)
    wob = np.sin(x / 170.0 + np.cos(n / 230.0) * 2.1) * np.cos(n / 190.0 - x / 410.0)
    lumps = 130 * wob + 40 * np.sin(x / 61.0 + n / 77.0)
    wall = smooth((d - 15) / 260.0) * WALL_H + lumps * smooth((d - 60) / 200.0) + np.clip(d - 600, 0, None) * 0.5
    wall = np.minimum(wall, WALL_H)
    # the cut-away: the rock near the camera stands low whatever it is in front of (taller, the camera's rays would run
    # in under the ground's edge), and nothing may hide floor behind it
    front = np.interp(n, [-3100.0, -2200.0, -1500.0, -700.0, 200.0], [220.0, 420.0, 900.0, 1900.0, WALL_H]) + lumps * 0.2
    cap = np.maximum(np.minimum(cutaway(x, n), front), 0.0)
    capped = wall > cap + 5
    wall = np.minimum(wall, cap)
    h = np.where(d < 15, 0.0, wall)
    kind = np.where(d < 15, 0, np.where(capped, 2, 1))
    # past the arch's line: outside. The path runs on north for a stretch; east of it and past its end, the drop to the
    # Mist; west of it, the Heights' cliff rising
    s, r = along(x, n), lateral(x, n)
    out = (s > 0) & (d >= 15)
    edge = np.maximum(r - (HW + 60), s - 700.0)
    drop = MIST * stair(edge / 2600.0, 5) + 60 * wob * smooth(edge / 200.0)
    cliff = smooth((-r - HW - 40) / 320.0) * WALL_H + lumps * 0.6
    ledge = (np.abs(r) < HW + 60) & (s < 700)
    h_out = np.where(ledge, 0.0, np.where(r < -(HW + 40), cliff, drop))
    k_out = np.where(ledge, 4, np.where(r < -(HW + 40), 6, 5))
    h = np.where(out, h_out, h)
    kind = np.where(out, k_out, kind)
    # the crack: through the floor and on through the walls (the buttress is split); deep and dark
    dc, li = crack_d(x, n), lip(x, n)
    t = (li - dc) / 70.0
    cr = DEEP * smooth(t) ** 0.6 + 90 * wob * smooth(t - 0.5)
    inc = (dc < li) & (s < 0)
    h = np.where(inc, np.minimum(h, cr), h)
    kind = np.where(inc, 3, kind)
    _CACHE.clear()
    _CACHE[key] = (h, kind)
    return h, kind


def height(d, x, n):
    return terrain(d, x, n)[0]


def deck(x, n):
    """The open air under the plank (and the whole crack round it): not ground."""
    return crack_d(x, n) < lip(x, n) + 40


def colour(d, x, n):
    h, kind = terrain(d, x, n)
    x, n = np.asarray(x, float), np.asarray(n, float)
    mott = (0.5 + 0.5 * np.sin(x / 83.0 + np.cos(n / 117.0) * 2.0) * np.cos(n / 71.0))[..., None]
    # the floor: dusty stone, a worn way across it, and pale dust the wind has drifted along it
    fl = STONE[0] * (1 - mott) + STONE[1] * mott
    way = PL.smooth_path([(-470, -2300), (-460, -1500), (-300, -800), (-109, -208), (109, 478), (600, 800),
                          (950, 900), (1150, 1800)], 8)
    worn = np.clip(1 - (path_dist(x, n, way) - 80) / 160.0, 0, 1)[..., None] * 0.35
    fl = fl * (1 - worn) + hexc("#b2a898") * worn
    wa = (x * -0.707 + n * -0.707)                               # along the wind (it blows south-west, out to the shrine)
    wc = (x * -0.707 + n * 0.707)                                # across it
    streak = smooth((np.sin(wc / 47.0 + 0.9 * np.sin(wa / 310.0)) - 0.55) / 0.4)
    streak = streak * (0.5 + 0.5 * np.sin(wa / 530.0 + wc / 900.0))
    on = kind == 0
    if on.any():                                                 # drifts banked against the walls
        de = np.full(x.shape, 1e9)
        pts = np.stack([x[on], n[on]], -1)
        de[on] = np.concatenate([PL._dist_to_loops(c, LOOPS) for c in np.array_split(pts, max(1, len(pts) // 2000))])
        drift = np.clip(1 - (de - 40) / 120.0, 0, 1) * 0.6
    else:
        drift = np.zeros(x.shape)
    dust = np.clip(streak * 0.45 + drift, 0, 0.8)[..., None]
    fl = fl * (1 - dust) + hexc("#c2b6a2") * dust
    hair = np.full(x.shape, np.inf)                              # hairline cracks running off the split
    for br in BRANCHES:
        hair = np.minimum(hair, path_dist(x, n, br))
    fl = fl * (1 - 0.55 * np.clip(1 - (hair - 8) / 26.0, 0, 1))[..., None]
    # rock: strata level across the faces, and the wind's scouring in long grooves
    band = (0.5 + 0.5 * np.sin(h / 85.0 + np.sin(x / 400.0) * 1.2))[..., None]
    rk = ROCK[0] * (1 - band) + ROCK[1] * band
    rk = np.where((band > 0.88) & (mott > 0.5), ROCK[4], rk)
    groove = (0.5 + 0.5 * np.sin(h / 31.0 + wob2(x, n)))[..., None]
    rk = rk * (0.86 + 0.14 * groove)
    rk = rk * np.clip(1 - h / 5200.0, 0.35, 1)[..., None]          # up toward the cut-away top, into the dark
    section = hexc("#2a2623") * (0.85 + 0.3 * mott)               # the cut-away rock in front: a dark section
    c = np.where((kind == 0)[..., None], fl, rk)
    c = np.where((kind == 2)[..., None], section, c)
    # the crack: its walls going black with depth, a pale worn lip along its edge so the floor's outline reads
    dc = crack_d(x, n)
    lipc = np.exp(-((dc - lip(x, n) - 25) / 18.0) ** 2)[..., None] * 0.25
    c = c * (1 + lipc * (kind == 0)[..., None])
    down = np.clip(1 + h / 650.0, 0.03, 1) ** 1.6
    c = np.where((kind == 3)[..., None], rk * down[..., None], c)
    # outside: the ledge's stone, the cliff's rock, the drop dissolving into the Mist
    mist = hexc("#cfd7dc") * (1 - mott) + hexc("#b4bfc7") * mott
    deep = np.clip((-h - 450.0) / 2100.0, 0, 0.92)[..., None]
    c = np.where((kind == 4)[..., None], fl, c)
    c = np.where((kind == 5)[..., None], rk * (1 - deep) + mist * deep, c)
    return c


def wob2(x, n):
    return 1.7 * np.sin(x / 260.0 + n / 340.0)


S.ground(height=height, colour=colour, step=28.0, margin=-1.0, extent=EXTENT, deck=deck)
for nm, (x, n) in (("arrival 0", PM.P.arrivals[0][0]), ("arrival 2", PM.P.arrivals[2][0]), ("the plank's middle", PM.PLANK_C),
                   ("the far ledge", tuple(np.array(PM.MOUTH[1]) + MD * 200)), ("beside the arch", (AX + MR[0] * 420, AN + MR[1] * 420))):
    print(f"GROUND CHECK: {nm} at {S.ground_at(x, n):.0f}, the floor at {S.floor_at(x, n):.0f}")


# --------------------------------------------------------------------------- helpers
def tilt_slab(mb, c, a, b, L, W, T, col):
    """A slab centred on c (x, n, up): ``L`` along the unit vector a, ``W`` along b, ``T`` along a x b."""
    c, a, b = np.asarray(c, float), np.asarray(a, float), np.asarray(b, float)
    t = np.cross(a, b)
    t = t / np.linalg.norm(t)
    v = []
    for dt in (-T / 2, T / 2):
        for (da, db) in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            v.append(c + a * da * L / 2 + b * db * W / 2 + t * dt)
    q = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    mb.add(v, col, quads=q)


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


def rag(mb, top, n=3, dirn=(-0.72, -0.69)):
    """A blue rag tied on at ``top`` (x, n, up), streaming off in the wind (south-west, out to the shrine)."""
    yaw = math.degrees(math.atan2(dirn[1], dirn[0]))
    for j in range(n):
        p = (top[0] + dirn[0] * (40 + j * 42), top[1] + dirn[1] * (40 + j * 42), top[2] - 30 - j * 16)
        B.box(mb, p, (50, 8, 58 - j * 10), pick(R, PAL["cloth_blue"]), yaw_deg=yaw + R.uniform(-15, 15))


# --------------------------------------------------------------------------- the plank, the hoist, the lever
PC, PD, PLF = np.asarray(PM.PLANK_C), PM.PLANK_DIR, PM.PLANK_LEFT
PYAW = math.degrees(math.atan2(PD[1], PD[0]))
P_TOP = 14.0
wood = [hexc(c) for c in ("#7a5e48", "#6a5040", "#83664e")]
for side in (-1, 1):                                              # two heavy timbers, side by side
    c = PC + PLF * side * 72
    B.box(S.mb(), (c[0], c[1], P_TOP - 60), (PM.PLANK_LEN + 60, 136, 60), wood[(side + 1) // 2], yaw_deg=PYAW)
for t in (-300, -110, 110, 300):                                  # iron straps across them
    c = PC + PD * t
    B.box(S.mb(), (c[0], c[1], P_TOP - 2), (26, 300, 8), hexc("#4a4a50"), yaw_deg=PYAW)
ha = np.asarray(PM.PLANK_A) - PD * 10                             # the hinge at the near end: a rod in two iron brackets
B.tube(S.mb(), [(*(ha + PLF * 175), 0.0), (*(ha - PLF * 175), 0.0)], 18, hexc("#3e3e44"), sides=8)
for side in (-1, 1):
    p = ha + PLF * side * 175
    B.box(S.mb(), (p[0], p[1], -30), (70, 70, 70), hexc("#46464c"), yaw_deg=PYAW)
RING = np.asarray(PM.PLANK_B) - PD * 40 + PLF * 120               # a ring on the far end's west edge, for the rope
B.tube(S.mb(), [(RING[0] + 26 * math.cos(a) * PD[0], RING[1] + 26 * math.cos(a) * PD[1], P_TOP + 26 + 26 * math.sin(a))
                for a in np.linspace(0, 2 * math.pi, 11)], 6, hexc("#3e3e44"), sides=5)

# the hoist post at the near lip, its pulley on a short arm toward the plank
HX, HN = PM.HOIST
POST_TOP = 880.0
B.box(S.mb(), (HX, HN, -40), (170, 170, 110), pick(R, PAL["stone"]), yaw_deg=PYAW)
B.tube(S.mb(), [(HX, HN, -20), (HX, HN, POST_TOP)], 40, wood[1], sides=8)
to_ring = RING - np.array([HX, HN])
to_ring = to_ring / np.linalg.norm(to_ring)
PUL = np.array([HX + to_ring[0] * 110, HN + to_ring[1] * 110, POST_TOP - 60])
B.tube(S.mb(), [(HX, HN, POST_TOP - 40), tuple(PUL + np.array([0, 0, 20]))], 22, wood[0], sides=6)   # the arm
B.tube(S.mb(), [tuple(PUL + np.array([to_ring[0] * 55 * math.cos(a), to_ring[1] * 55 * math.cos(a), 55 * math.sin(a)]))
                for a in np.linspace(0, 2 * math.pi, 15)], 13, hexc("#5a4636"), sides=6)               # the wheel
B.tube(S.mb(), [(HX, HN, POST_TOP), (HX, HN, POST_TOP + 30)], 46, hexc("#4a4a50"), sides=8)              # an iron cap

# the lever: hauled over in its socket stone (front piece 11); its rope up to the pulley and down to the plank's ring
LX, LN = PM.LEVER
to_h = np.array([HX - LX, HN - LN])
to_h = to_h / np.linalg.norm(to_h)
lev = S.mb("vc", 11)
B.box(lev, (LX, LN, -30), (210, 190, 170), pick(R, PAL["stone"]), yaw_deg=math.degrees(math.atan2(to_h[1], to_h[0])))
B.box(lev, (LX, LN, 135), (150, 60, 10), hexc("#2c2a2a"), yaw_deg=math.degrees(math.atan2(to_h[1], to_h[0])) + 90)  # its slot
LTOP = np.array([LX - to_h[0] * 270, LN - to_h[1] * 270, 780.0])
B.tube(lev, [(LX, LN, 110), tuple(LTOP)], [34, 26], wood[2], sides=8)
B.tube(lev, [tuple(LTOP + np.array([-to_h[1] * 90, to_h[0] * 90, 0])), tuple(LTOP - np.array([-to_h[1] * 90, to_h[0] * 90, 0]))],
       16, wood[1], sides=6)                                       # the cross-grip
COLLAR = np.array([LX, LN, 110.0]) + (LTOP - np.array([LX, LN, 110.0])) * 0.75
B.cylinder(lev, tuple(COLLAR - np.array([0, 0, 20])), 30, 40, hexc("#4a4a50"), segs=8)   # an iron collar: the rope's made fast
rag(lev, (LTOP[0], LTOP[1], LTOP[2] - 40))


def rope(a, b, sag, r=8):
    a, b = np.asarray(a, float), np.asarray(b, float)
    pts = [tuple(a + (b - a) * t - np.array([0, 0, sag * math.sin(math.pi * t)])) for t in np.linspace(0, 1, 13)]
    B.tube(S.mb(), pts, r, hexc("#8a7a5e"), sides=5)


rope(COLLAR, PUL + np.array([-to_ring[0] * 40, -to_ring[1] * 40, 50]), 60)
rope(PUL + np.array([to_ring[0] * 40, to_ring[1] * 40, 40]), (RING[0], RING[1], P_TOP + 40), 120)

# --------------------------------------------------------------------------- the frieze along the back wall
EDGE = [(800.0, 1150.0), (250.0, 1230.0), (-350.0, 1220.0), (-900.0, 1080.0)]    # the floor's back edge (plan CHAMBER)
FACE_OFF = 45.0                                                   # the dressed face stands this far into the rock


def frieze_at(x):
    """(point on the dressed face at east ``x``, its tangent eastward, its normal out into the room)."""
    pts = np.asarray(EDGE[::-1], float)                           # west to east
    i = int(np.clip(np.searchsorted(pts[:, 0], x) - 1, 0, len(pts) - 2))
    a, b = pts[i], pts[i + 1]
    t = (b - a) / np.linalg.norm(b - a)
    n_out = np.array([t[1], -t[0]])                               # into the room (south)
    p = a + t * ((x - a[0]) / t[0]) - n_out * FACE_OFF
    return p, t, n_out


panel = S.mb()
DRESSED = hexc("#928a7f")                                          # the dressed face: one stone, worn smooth
P_LO, P_HI = -30.0, 1530.0
for xa, xb in ((-930.0, -350.0), (-349.9, 250.0), (250.1, 780.0)):   # one flat face per run of the wall (a box per
    pa, t, no = frieze_at(xa)                                      # stretch would shade like a fold)
    pb, _t, _no = frieze_at(xb)
    back = -no * 140
    panel.add([(*pa, P_LO), (*pb, P_LO), (*pb, P_HI), (*pa, P_HI)], DRESSED, quads=[(0, 1, 2, 3)])
    panel.add([(*pa, P_HI), (*pb, P_HI), (*(pb + back), P_HI + 20), (*(pa + back), P_HI + 20)], DRESSED * 0.9,
              quads=[(0, 1, 2, 3)])                                # its top, back into the rock
    yaw = math.degrees(math.atan2(t[1], t[0]))
    for hh in (40, 1440):                                          # the carved border, top and bottom
        f = (pa + pb) / 2 + no * 14
        B.box(panel, (f[0], f[1], hh), (float(np.linalg.norm(pb - pa)) + 4, 30, 50), hexc("#a39a8e"), yaw_deg=yaw)
for xe in (-930.0, 780.0):                                         # its two ends, cut square into the rock
    pe, t, no = frieze_at(xe)
    panel.add([(*pe, P_LO), (*(pe - no * 140), P_LO), (*(pe - no * 140), P_HI + 20), (*pe, P_HI)], DRESSED * 0.8,
              quads=[(0, 1, 2, 3)])


def relief(x, h, theta, L, W, T=34.0, col=None):
    """A slab carved in relief on the frieze at east ``x``, height ``h``: ``theta`` degrees in the wall's plane from
    east (90 = up)."""
    p, t, no = frieze_at(x)
    th = math.radians(theta)
    a = np.array([t[0] * math.cos(th), t[1] * math.cos(th), math.sin(th)])
    b = np.array([-t[0] * math.sin(th), -t[1] * math.sin(th), math.cos(th)])
    c = np.array([p[0] + no[0] * T / 2, p[1] + no[1] * T / 2, h])
    tilt_slab(panel, c, a, b, L, W, T, col if col is not None else hexc("#aba295"))


# the procession: robed monks walking east, heads bowed, every other with a staff
for k, x in enumerate(np.linspace(-860, -420, 5)):
    p, t, no = frieze_at(x)
    robe = p - no * 30                                             # half sunk in the face
    B.cone(panel, (robe[0], robe[1], 20), 82, 560, hexc("#a9a093"), segs=10, tip_offset=(t[0] * 50, t[1] * 50))
    hood = p - no * 18 + t * 40
    B.cone(panel, (hood[0], hood[1], 430), 56, 230, hexc("#b0a79a"), segs=8,
           tip_offset=(t[0] * 85 + no[0] * 10, t[1] * 85 + no[1] * 10))   # a pointed hood, bowed into the wind
    if k % 2 == 0:
        relief(x + 105, 420, 80, 840, 20, 30, hexc("#9c9387"))     # a staff, leaning forward
    else:
        relief(x + 70, 470, 35, 200, 46, 34)                       # an arm raised to the face against the wind

# the great bird: body, head and beak, two wings of long feathers spread over the bells, a tail fanned below
BX = PM.CARVING[0]
relief(BX, 1000, 90, 380, 190, 50)                                 # the body
relief(BX, 1120, 90, 180, 250, 54)                                 # the breast
p, t, no = frieze_at(BX - 10)
B.blob(panel, (p[0] + no[0] * 45, p[1] + no[1] * 45, 1300), (72, 40, 66), hexc("#b1a89b"), R, lump=0.06)    # the head
B.cone(panel, (p[0] - 50 + no[0] * 45, p[1] + no[1] * 45, 1290), 26, 12, hexc("#b1a89b"), segs=6, tip_offset=(-90, 0))
for side in (-1, 1):
    for j, (ang, L) in enumerate(((8, 500), (20, 490), (32, 460), (44, 410), (56, 350), (68, 280))):
        th = ang if side > 0 else 180 - ang                        # right wing: an up-right fan; left wing: up-left
        ox = side * (70 + j * 6)
        dx = math.cos(math.radians(th)) * L / 2
        dy = math.sin(math.radians(th)) * L / 2
        relief(BX + ox + dx, 1150 + dy, th, L, 64, 32 + 4 * (j % 2))
    relief(BX + side * 150, 1150, 90 - side * 30, 240, 190, 38)    # the wing's root
for ang in (-112, -90, -68):                                       # the tail
    relief(BX + math.cos(math.radians(ang)) * 150, 830 + math.sin(math.radians(ang)) * 150, ang, 300, 70, 34)
# nine bells under her, hung from a carved beam
relief(BX, 470, 0, 820, 30, 30, hexc("#9c9387"))
for k in range(9):
    x = BX - 360 + k * 90
    p, t, no = frieze_at(x)
    B.lathe(panel, [(48, 0), (44, 18), (33, 60), (24, 92), (10, 104)], (p[0] + no[0] * 8, p[1] + no[1] * 8, 345),
            hexc("#a69d90"), segs=10)
    B.tube(panel, [(p[0] + no[0] * 20, p[1] + no[1] * 20, 445), (p[0] + no[0] * 20, p[1] + no[1] * 20, 470)], 8,
           hexc("#9c9387"), sides=4)

# --------------------------------------------------------------------------- the far mouth: the arch (front piece 10)
arch = S.mb("vc", 10)
for side in (-1, 1):                                               # the jambs, in the passage's walls, clear of its floor
    c = np.array([AX, AN]) + MR * side * (HW + 170)
    B.lathe(arch, [(130, -40), (110, 300), (100, 650), (135, 900)], (c[0], c[1], 0), pick(R, ["#6c655f", "#625c57"]),
            segs=10, wobble=0.08, seed=int(R.integers(1e6)))
AYAW = math.degrees(math.atan2(MR[1], MR[0]))
B.box(arch, (AX, AN, 880), (2 * HW + 620, 320, WALL_H - 880), pick(R, ["#655e58"]), yaw_deg=AYAW)   # the lintel, up into the rock
for k in range(9):                                                 # its underside rounded down into the jambs
    f = (k - 4) / 4.0
    if abs(f) < 0.3:
        continue
    bot = 880 - 230 * f * f                                        # the opening's top: 880 in the middle, 650 at the jambs
    c = np.array([AX, AN]) + MR * f * (HW + 140) - MD * 120
    B.rock(arch, (c[0], c[1], bot + 40), (220, 200, 240), pick(R, ["#6c655f", "#5e5852", "#77706a"]), R, flat=0.9)
for k in range(6):
    c = np.array([AX, AN]) + MR * R.uniform(-1, 1) * (HW + 200) - MD * 170
    B.rock(arch, (c[0], c[1], R.uniform(1100, 1900)), (R.uniform(220, 380),) * 2 + (R.uniform(200, 300),),
           pick(R, ["#6c655f", "#5e5852"]), R, flat=0.9)
rag(S.mb(), (AX - MR[0] * (HW + 60) - MD[0] * 140, AN - MR[1] * (HW + 60) - MD[1] * 140, 620))  # the way marked, Burmecian blue

# ---- past it: the Mist far below (out past the ground, to where the arch's rays come down on it), puffs on it, and
# far pinnacles standing up out of it
MIST_COLS = ["#dfe4e6", "#c9d1d5", "#e9ecec"]
B.water(S.mb(), [(-8000.0, 5900.0), (14000.0, 5900.0), (14000.0, 30000.0), (-8000.0, 30000.0)], MIST - 40, hexc("#cdd5da"))
for (x, n) in S.scatter(60, (-1500, 1800, 5000, 6000), min_dist=900, spacing=650):
    if along(x, n) < 600:
        continue
    g = S.ground_at(x, n)
    if g > MIST + 600:
        continue
    B.blob(S.mb(), (x, n, g + R.uniform(-60, 160)), (R.uniform(500, 1000), R.uniform(400, 800), R.uniform(100, 230)),
           pick(R, MIST_COLS), R, lump=0.3)
for k in range(70):
    x, n = R.uniform(-2000, 9000), R.uniform(6200, 20000)
    s = 1 + (n - 6000) / 6000.0
    B.blob(S.mb(), (x, n, MIST + R.uniform(-20, 120) * s), (R.uniform(600, 1200) * s, R.uniform(500, 900) * s, R.uniform(120, 260) * s),
           pick(R, MIST_COLS), R, lump=0.3)
for (x, n, top, r0) in ((2900.0, 11500.0, -1300.0, 800.0), (1700.0, 14000.0, -2100.0, 650.0), (4300.0, 9600.0, -2600.0, 600.0)):
    B.lathe(S.mb(), [(r0, 0), (r0 * 0.8, (top - MIST) * 0.4), (r0 * 0.55, (top - MIST) * 0.8), (r0 * 0.2, top - MIST)],
            (x, n, MIST - 50), pick(R, ["#8a949c", "#96a0a8"]), segs=10, wobble=0.12, seed=int(x), close_top=True)

# --------------------------------------------------------------------------- feathers, fallen rock
fm = S.mb()
FX, FN = PM.FEATHERS
for (dx, dn, L) in ((-120, -60, 560), (80, 70, 480), (150, -110, 420), (-30, 140, 380), (300, 260, 520)):
    feather(fm, (FX + dx, FN + dn, 6), R.uniform(200, 250), L, L * 0.2, pick(R, FEATHER_COLS), roll=R.uniform(-8, 8))
feather(fm, (1060, 1280, 6), 235, 500, 100, pick(R, FEATHER_COLS))                 # one more in the passage
for (x, n, h, yaw, rl, pt) in ((420, -10, 330, 160, 50, 25), (700, -140, 560, 60, -35, -20), (980, -190, 230, 120, 70, 10)):
    feather(S.mb(), (x, n, h), yaw, 190, 40, pick(R, FEATHER_COLS), roll=rl, pitch=pt)   # caught in the updraft

rockm = S.mb()
for (x, n) in S.scatter(40, (-2200, -700, 2200, 2000), min_dist=40, max_dist=220, spacing=260):
    if crack_d(np.array(x), np.array(n)) < PM.CRACK_HW + 120 or along(x, n) > -250:
        continue
    if n > 1000 and -1000 < x < 850:                                 # not in front of the frieze
        continue
    if math.hypot(x - HX, n - HN) < 250:
        continue
    B.rock(rockm, S.on_ground(x, n, -20), (R.uniform(150, 320), R.uniform(130, 280), R.uniform(120, 260)),
           pick(R, ["#6c655f", "#77706a", "#5e5852"]), R)
for (x, n) in S.scatter(24, (-2200, -1400, 2200, -700), min_dist=40, max_dist=200, spacing=240):
    if abs(x) < 1000 or not 40 < S.ground_at(x, n) < 800:          # the side walls of the near half only, never the
        continue                                                   # cut-away in front
    B.rock(rockm, S.on_ground(x, n, -20), (R.uniform(150, 300), R.uniform(130, 260), R.uniform(120, 240)),
           pick(R, ["#6c655f", "#77706a", "#5e5852"]), R)

# --------------------------------------------------------------------------- the light shell (seen by the light only)
shell = S.mb("vc", 0, camera=False)
holes = [PM.slot_poly(c) for c in PM.SLOTS.values()]
step = 25.0
gx = np.arange(EXTENT[0], EXTENT[2] + step, step)
gn = np.arange(EXTENT[1], EXTENT[3] + step, step)
GX, GN = np.meshgrid(gx, gn)
V = np.stack([GX.ravel(), GN.ravel(), np.full(GX.size, H_ROOF)], -1)
ii, jj = np.meshgrid(np.arange(len(gn) - 1), np.arange(len(gx) - 1), indexing="ij")
a = (ii * len(gx) + jj).ravel()
quads = np.stack([a, a + 1, a + len(gx) + 1, a + len(gx)], -1)
qx = (GX[:-1, :-1] + GX[1:, 1:]).ravel() / 2
qn = (GN[:-1, :-1] + GN[1:, 1:]).ravel() / 2
keep = along(qx, qn) < 0                                              # no roof outside the buttress
for poly in holes:
    keep &= ~PL._inside_poly(qx, qn, poly)
shell.add(V, hexc("#3a3430"), quads=quads[keep])
x0, n0, x1, n1 = EXTENT
B.box(shell, ((x0 + x1) / 2, n0 - 60, MIST), (x1 - x0 + 400, 100, H_ROOF - MIST + 100), hexc("#3a3430"))      # the front
B.box(shell, (x0 - 60, (n0 + n1) / 2, MIST), (100, n1 - n0 + 400, H_ROOF - MIST + 100), hexc("#3a3430"))      # the west
east_n1 = AN + (AX - x1) * MD[0] / MD[1]                                                                      # to the arch's line
B.box(shell, (x1 + 60, (n0 + east_n1) / 2, MIST), (100, east_n1 - n0, H_ROOF - MIST + 100), hexc("#3a3430"))  # the east

# --------------------------------------------------------------------------- the shafts: glow in the air under each slot
beam_mat = bpy.data.materials.new("beam")
beam_mat.use_nodes = True
_nt = beam_mat.node_tree
for _nd in list(_nt.nodes):
    _nt.nodes.remove(_nd)
_out = _nt.nodes.new("ShaderNodeOutputMaterial")
_tr = _nt.nodes.new("ShaderNodeBsdfTransparent")
_em = _nt.nodes.new("ShaderNodeEmission")
_vc = _nt.nodes.new("ShaderNodeVertexColor")
_vc.layer_name = "Col"
_add = _nt.nodes.new("ShaderNodeAddShader")
_nt.links.new(_vc.outputs["Color"], _em.inputs["Color"])
_em.inputs["Strength"].default_value = 1.0
_nt.links.new(_tr.outputs["BSDF"], _add.inputs[0])
_nt.links.new(_em.outputs["Emission"], _add.inputs[1])
_nt.links.new(_add.outputs["Shader"], _out.inputs["Surface"])
S.mats["beam"] = beam_mat
S.sc.cycles.transparent_max_bounces = 32

BEAM_COL = np.array([1.0, 0.9, 0.74])
BEAM_GAIN = 0.02
RINGS = [(0.0, 0.0), (0.3, 0.0), (0.48, 0.55), (0.62, 1.0), (0.93, 1.0), (1.0, 0.75)]


def hit(p):
    """Where a ray of sunlight from p (x, n, up) strikes the ground (or 250 down into the crack, past which it is dark)."""
    p = np.asarray(p, float)
    d = SUN / np.linalg.norm(SUN)
    for s in np.arange(0.0, 9000.0, 15.0):
        q = p + d * s
        g = S.ground_at(q[0], q[1])
        if q[2] <= max(g, -250.0):
            return q
    return p + d * 9000.0


beams = S.mb("beam", 0, camera=True, shadow=False)
for name, cen in PM.SLOTS.items():
    target, th = PM.SHAFTS[name]
    end = hit((cen[0], cen[1], H_ROOF))
    print(f"SHAFT {name}: aimed at {tuple(round(v) for v in target)} up {th:.0f}, strikes ({end[0]:.0f}, {end[1]:.0f}) "
          f"up {end[2]:.0f}")
    for sc, gain in ((0.7, 1.0), (1.0, 0.6), (1.45, 0.3)):
        c = np.asarray(cen, float)
        poly = [tuple(c + (np.asarray(q) - c) * sc) for q in PM.slot_poly(cen)]
        tops = [np.array([q[0], q[1], H_ROOF]) for q in poly]
        bots = [hit(t) for t in tops]
        v, col = [], []
        for f, w in RINGS:
            for t, b in zip(tops, bots):
                v.append(t + (b - t) * f)
                col.append(BEAM_COL * BEAM_GAIN * gain * w)
        quads = []
        for r in range(len(RINGS) - 1):
            for k in range(4):
                quads.append((r * 4 + k, r * 4 + (k + 1) % 4, (r + 1) * 4 + (k + 1) % 4, (r + 1) * 4 + k))
        beams.add(v, np.array(col), quads=quads)

# --------------------------------------------------------------------------- light
S.sun(direction=tuple(SUN), energy=5.5, colour=(1.0, 0.93, 0.80), sky="#b7c3cb", sky_strength=0.7)
S.area("Fill", (0.0, -1200.0, 2800.0), 4200.0, colour=(0.78, 0.84, 0.95), power=3200.0, aim=(0.0, 0.25, -1.0))
S.area("NearMouth", (PM.ENTRY[0][0], -2650.0, 500.0), 700.0, colour=(1.0, 0.93, 0.82), power=2600.0, aim=(0.0, 1.0, -0.35))
S.area("FarMouth", (AX + MD[0] * 120, AN + MD[1] * 120, 420.0), 480.0, colour=(1.0, 0.95, 0.86), power=900.0,
       aim=(-MD[0], -MD[1], -0.25))
for k, x in enumerate((-700.0, 250.0, 1100.0)):                 # pale light coming up out of the crack
    n = float(np.interp(x, PM.CRACK_PATH[:, 0], PM.CRACK_PATH[:, 1]))
    S.point(f"CrackGlow{k}", (x, n, -700.0), colour=(0.75, 0.85, 1.0), power=900.0, radius=1.0)
for ob in bpy.data.objects:
    if ob.type == "LIGHT" and ob.name != "Sun":
        ob.visible_camera = False
S.render()

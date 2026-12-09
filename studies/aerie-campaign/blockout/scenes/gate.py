"""HG_GATE (31710) -- the Spur Gate, blocked out in Blender on the field's exact camera ("ext", pitch 28).

    blender -b -P studies/aerie-campaign/blockout/scenes/gate.py -- [--spp 32] [--res 100]

(run.py does this with the right steps around it). Reads out/gate/cam.json and out/gate/plan.npz; the shapes come from
plans/gate.py itself, so the picture and the walkmesh cannot drift apart.

What is here:
  - the ground (bl_block Stage.ground) from the plan's floor heights: the path along the spur's south flank (0), running
    on west off the picture toward the Watch Steps, its ramp up onto the forecourt (300), the spur's neck; the Heights'
    shoulder rising in strata along the path's left and the forecourt's west side, on into the massif behind; through the
    gate the camp's yard on the spur's back (300); the spur's south and east faces falling 4000 to the Mist in broad
    ribbed steps, darker down every face and hazing into a soft grey
  - the PALISADE (front piece 10), built bay by bay so the epilogue's HG_GATE_E can tear bays out: the Thistle's hull
    planks set upright (Alexandrian red faded to pink, some bare, the cream trim stripe at odd heights where they were
    put back out of order), rows of rivets where they were fixed to the ribs, two walings, the ship's ribs for bay posts,
    raking shores; the west bays stand on a dry-stone wall, the rest on a rubble footing. The painted thistle on one
    plank west of the gate, the end of the ship's name beside it
  - the GATE: two tall posts and a lintel beam (in piece 10), the two leaves of ship planking standing open, swung in
    (front piece 11), the bar leaning against the palisade beside the east post, the sentry's lectern and log
  - the WATCH PLATFORM inside the palisade east of the gate (in piece 10): four posts, a deck and rail above the
    palisade's top, a pent roof, a ladder's top showing, a reed screen lashed to its windward rail, a faded pennant
  - the torn-down Alexandrian crest leaning on the dry-stone wall, face to the stone: its back to us, battens and bolts,
    a ring of red and gold showing round its rim
  - reed windbreak screens on stakes along the east lip
  - over the palisade, the camp: the Thistle's hull lying keel up on the yard, its near end stripped to the ribs (the
    palisade's planks came from there), a stovepipe, a flagpole with a faded pennant
  - rocks, waxy plants in the cracks, wind-bent pines on the shoulder, the Mist far below every drop (a soft grey)

HG_GATE_E (the epilogue, the palisade half torn down) is this scene with bays left out of BAYS (see ``bay``).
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

S = B.Stage("gate")
R = S.rng
PM = S.room.plan()                       # this room's plan: the shapes the walkmesh was cut from
H = PM.H_COURT                           # the forecourt's height (300)
PZ, GX, GHW = PM.PZ, PM.GX, PM.GATE_HW
MIST = -4000.0                           # the Mist's surface below the lips (relative to the nearest floor)
MIST_COLS = ["#9aa3a9", "#929ca3", "#a2abb0"]           # soft grey: the Watch Steps' and the Roost's read near-white
FAR_MIST = ["#7d878e", "#858f96", "#78828a"]            # the Mist sea out to the haze, under the full sun: darker still
WAXY = ["#a9b77c", "#b9c48e", "#93a86f", "#c2c79a", "#8fa47a"]
ROPE = ["#cdb08a", "#c2a47e", "#d6bc98"]
REED = ["#a8986a", "#9c8c60", "#b2a274", "#8f8058"]
PINK = ["#c98a86", "#bf7d7a", "#d09a92", "#b87670", "#c4837c"]   # Alexandrian red, faded toward pink by the wind and sun
BARE = ["#9c8c7a", "#8e7f6e", "#a89884", "#958571"]               # weathered bare planking
TRIM = "#e2d8c2"                                                 # the hull's cream trim stripe
RIVET = ["#4c4744", "#57514c"]
RIB = ["#5e4a3c", "#54423a", "#665040"]                          # the ship's frames: dark, oiled

# ---- the ramp's sides (the plan's ribbon), for the lips
_D = np.subtract(PM.RAMP_B, PM.RAMP_A)
_D = _D / np.linalg.norm(_D)
_RT = np.array([_D[1], -_D[0]])                                  # the ramp's right hand: south-east, the drop
A_SE = tuple(np.asarray(PM.RAMP_A) + _RT * PM.PATH_HW)
B_SE = tuple(np.asarray(PM.RAMP_B) + _RT * PM.PATH_HW)
B_NW = tuple(np.asarray(PM.RAMP_B) - _RT * PM.PATH_HW)
_JOIN = (PM.RAMP_A[0] + PM.PATH_HW * math.cos(math.radians(-67.5)), PM.RAMP_A[1] + PM.PATH_HW * math.sin(math.radians(-67.5)))
PATH_S, PATH_N = PM.PATH_Z - PM.PATH_HW, PM.PATH_Z + PM.PATH_HW
# where the path's north edge meets the ramp's north-west edge
_t = (PATH_N - B_NW[1]) / _D[1]
CORNER_NW = (B_NW[0] + _D[0] * _t, PATH_N)

LIP_E = 1330.0                                                   # the land's east lip (80 past the floor's: the screens)
# the land's edge, west to east along the south flank, then north up the spur's east flank to its tip and back round
LIP = [(-9000.0, PATH_S - 40.0), (PM.PATH_W - 400.0, PATH_S - 5.0), (PM.PATH_W, PATH_S), (PM.RAMP_A[0], PATH_S), _JOIN,
       A_SE, B_SE, PM.LIP_FRONT[1], (LIP_E, -1080.0), (LIP_E + 10.0, PZ - 60.0), (PM.PAL_E + 40.0, PZ),
       (1450.0, 900.0), (1550.0, 2500.0), (1650.0, 4500.0), (1700.0, 6500.0), (1550.0, 8000.0), (900.0, 8800.0),
       (-500.0, 9300.0), (-2100.0, 9600.0)]
LAND = LIP + [(-1500.0, 16000.0), (-9000.0, 16000.0)]
# the shoulder's foot: the path's north edge, the ramp's, the forecourt's west side, the palisade's west end, then north
# along the yard's west side into the massif
SH_FOOT = [(-9000.0, PATH_N), CORNER_NW, B_NW, PM.COURT[0], (-850.0, PM.COURT_N), (PM.PAL_W + 40.0, PZ),
           (-1080.0, 800.0), (-1300.0, 2000.0), (-1500.0, 3500.0), (-1800.0, 5000.0), (-2050.0, 7000.0), (-2200.0, 9400.0)]
SHOULDER = SH_FOOT + [(-1700.0, 16000.0), (-9000.0, 16000.0)]
PATH_W_EXT = [(-9000.0, PATH_S), (PM.PATH_W + 5.0, PATH_S), (PM.PATH_W + 5.0, PATH_N), (-9000.0, PATH_N)]   # on west (0)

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


def terrain(x, n):
    """The ground's ABSOLUTE height at (x, n), and which kind it is: 0 open air (the drop), 1 the shoulder's rock, 2 flat
    ground (the forecourt's margins, the yard, the path running on west)."""
    x, n = np.asarray(x, float), np.asarray(n, float)
    b = base_at(x, n)
    land = inside(x, n, [LAND])
    sh = land & inside(x, n, [SHOULDER]) & ~inside(x, n, [PATH_W_EXT])
    flat = land & ~sh
    wob = np.sin(x / 140.0 + np.cos(n / 95.0)) * np.cos(x / 61.0 - n / 77.0)
    # the shoulder: strata stepping up from its foot, and the massif behind
    s_sh = dist_to(x, n, [SH_FOOT])
    rise = (b + 950.0 * stair((s_sh - 30.0) / 750.0, 3) + 2300.0 * stair((s_sh - 1700.0) / 3200.0, 4)
            + 55.0 * wob * np.clip((s_sh - 150.0) / 300.0, 0, 1))
    # the yard and the margins: flat, a little uneven away from the floor
    ci, cj = _cell(x, n)
    d = DIST[ci, cj]
    level = b + 18.0 * wob * np.clip((d - 200.0) / 300.0, 0, 1)
    # the drop: broad ribbed steps from every lip down to the Mist
    s_lip = dist_to(x, n, [LIP])
    rib = 110 * np.sin(x / 150.0 + 0.7 * np.sin(n / 210.0)) + 50 * np.sin(n / 61.0 + x / 90.0 + 1.3)
    sf = np.maximum(s_lip + rib * np.clip(s_lip / 250.0, 0, 1), 0)
    drop = b + MIST * stair(sf / 1300.0, 5, riser=0.7)
    drop = drop + 45 * wob * np.clip(s_lip / 150.0, 0, 1)
    z = np.where(sh, rise, np.where(flat, level, drop))
    kind = np.where(sh, 1, np.where(flat, 2, 0))
    return z, kind


def height(d, x, n):
    return terrain(x, n)[0] - base_at(x, n)


def colour(d, x, n):
    z, kind = terrain(x, n)
    d = np.asarray(d)
    stone, stone2 = hexc("#756e66"), hexc("#80786e")
    rock, rock2, rock3 = hexc("#6a635d"), hexc("#58524d"), hexc("#7a7169")
    earth, earth2 = hexc("#7f7266"), hexc("#8a7b6e")
    mist, mist2 = hexc("#7a848b"), hexc("#6f7a83")                   # haze: a soft grey, never white
    mott = (0.5 + 0.5 * np.sin(x / 83.0 + np.cos(n / 117.0) * 2.0))[..., None]
    c_floor = stone * (1 - mott) + stone2 * mott
    band = (0.5 + 0.5 * np.sin(z / 70.0 + np.sin(x / 400.0) * 1.2))[..., None]       # strata, level across the faces
    c_rock = rock * (1 - band) + rock2 * band
    c_rock = np.where((band > 0.9) & (mott > 0.5), rock3, c_rock)
    t = np.clip((d - 15) / 70.0, 0, 1)[..., None]
    c_yard = earth * (1 - mott) + earth2 * mott
    c = np.where((kind == 2)[..., None], c_floor * (1 - t) + c_yard * t, c_floor * (1 - t) + c_rock * t)
    # darker down every face: a vertex well below its highest neighbour is on a face, not a top
    zz = np.where(d < 60, base_at(x, n), z)
    if zz.ndim == 2:
        zp = np.pad(zz, 1, mode="edge")
        nb = np.maximum.reduce([zp[:-2, 1:-1], zp[2:, 1:-1], zp[1:-1, :-2], zp[1:-1, 2:]])
        below = np.clip((nb - zz - 60.0) / 300.0, 0, 1)[..., None]
        c = c * (1 - 0.5 * below) + hexc("#4f4a46") * 0.5 * below
    # the drop: darker the further down, then hazing into a soft grey toward the Mist
    down = np.clip((base_at(x, n) - z) / 350.0, 0, 1)[..., None]
    c = c * (1 - 0.55 * down)
    deep = np.clip((base_at(x, n) - z - 150.0) / 1500.0, 0, 0.8)[..., None]
    swirl = (0.5 + 0.5 * np.sin(x / 400.0 + np.sin(n / 330.0) * 1.7))[..., None]
    c_mist = mist * (1 - swirl) + mist2 * swirl
    return c * (1 - deep) + c_mist * deep


S.ground(height=height, colour=colour, step=35.0, extent=(-8000, -6000, 8000, 15000))
_far = np.array([(-30000.0, 14990.0), (30000.0, 14990.0), (30000.0, 70000.0), (-30000.0, 70000.0)])
_fz = float(S.ground_at(7900.0, 14900.0))
S.mb().add([(x, n, _fz) for x, n in _far], hexc("#6f7980"), quads=[(0, 1, 2, 3)])
for nm, (x, n) in (("the forecourt's middle", (300.0, -700.0)), ("the path's foot", (-900.0, PM.PATH_Z)),
                   ("half-way up the ramp", tuple((np.asarray(PM.RAMP_A) + PM.RAMP_B) / 2)),
                   ("in the gate", (GX, PZ + 300.0)), ("the yard", (900.0, 2500.0)), ("the east lip", (1300.0, -500.0)),
                   ("the shoulder", (-1100.0, -700.0)), ("the drop in front", (500.0, -2200.0))):
    print(f"GROUND CHECK: {nm} at {S.ground_at(x, n):.0f}, the floor at {S.floor_at(x, n):.0f}")

# ---- the Mist: puffs on its surface far below, banks of it lapping at the foot of the faces (never near the floor)
for (x, n) in S.scatter(170, (-8000, -6000, 8000, 15000), min_dist=500, spacing=650):
    g = S.ground_at(x, n)
    if g > MIST + H + 700:
        continue
    B.blob(S.mb(), (x, n, g + R.uniform(-60, 160)), (R.uniform(500, 1000), R.uniform(400, 800), R.uniform(100, 230)),
           pick(R, MIST_COLS), R, lump=0.3)
for k in range(40):
    x, n = R.uniform(-2000, 26000), R.uniform(15000, 60000)
    B.blob(S.mb(), (x, n, _fz + R.uniform(-80, 60)), (R.uniform(1400, 2800), R.uniform(1000, 2000), R.uniform(120, 260)),
           pick(R, FAR_MIST), R, lump=0.25)
for (x, n) in S.scatter(80, (-6000, -5000, 7000, 9000), min_dist=300, max_dist=3500, spacing=340):
    g = S.ground_at(x, n)
    if not (MIST - 200 < g - H < MIST + 1200) or terrain(np.array(x), np.array(n))[1] != 0:
        continue
    B.blob(S.mb(), (x, n, g + R.uniform(150, 450)), (R.uniform(350, 700), R.uniform(300, 550), R.uniform(140, 280)),
           pick(R, MIST_COLS), R, lump=0.35)
for (x, n) in S.scatter(40, (-1500, -5000, 4000, 9000), min_dist=500, max_dist=2600, spacing=420):
    g = S.ground_at(x, n)
    if terrain(np.array(x), np.array(n))[1] != 0 or not -2600 < g - H < -1300:
        continue
    B.blob(S.mb(), (x, n, g + R.uniform(80, 260)), (R.uniform(280, 520), R.uniform(220, 400), R.uniform(90, 170)),
           pick(R, MIST_COLS), R, lump=0.35)


# ---- small builders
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
    """A beam of ``w`` x ``t`` section from point a to point b (x, n, up): a plank on edge, a strut, a stile."""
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


def reed_screen(mb, a, b, z0, hgt, lean=0.0):
    """A windbreak of woven reeds on stakes from a to b (x, n): reed bundles upright, two binding withies across."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = float(np.linalg.norm(b - a))
    d = (b - a) / L
    out = np.array([d[1], -d[0]])                                 # the screen's leaning side
    k = max(3, int(L // 20))
    for i in range(k):
        p = a + d * (i + 0.5) * L / k
        hh = hgt * R.uniform(0.92, 1.06)
        top = (p[0] + out[0] * lean * hh, p[1] + out[1] * lean * hh, z0 + hh)
        B.tube(mb, [(p[0], p[1], z0 - 20), top], 13, pick(R, REED, jitter=0.1), sides=4)
    for f in (0.3, 0.72):
        q0 = (a[0] + out[0] * lean * hgt * f, a[1] + out[1] * lean * hgt * f, z0 + hgt * f)
        q1 = (b[0] + out[0] * lean * hgt * f, b[1] + out[1] * lean * hgt * f, z0 + hgt * f)
        B.tube(mb, [q0, q1], 9, pick(R, ["#8a7650", "#7d6a48"]), sides=4)
    for p in (a, b, (a + b) / 2):
        B.tube(mb, [(p[0], p[1], z0 - 30), (p[0] + out[0] * lean * hgt, p[1] + out[1] * lean * hgt, z0 + hgt + 40)], 16,
               pick(R, PAL["wood_dark"]), sides=6)


# ---- the PALISADE (front piece 10): bay by bay
pal = S.mb("vc", 10)
FACE_Z = PZ - 25.0                                               # the planks' outer face
STONE_H = 420.0                                                  # the dry-stone wall under the west bays
PAL_TOP = H + 700.0


def plank(mb, x, w, h0, h1):
    """One of the Thistle's hull planks set upright: painted (faded) or bare, the trim stripe at some height, rivets in pairs
    where it was fixed to the ribs, peeled patches on the painted ones."""
    painted = R.uniform() < 0.62
    col = pick(R, PINK if painted else BARE, jitter=0.08)
    B.box(mb, (x, PZ - 10.0, h0), (w - 5, 30, h1 - h0), col)
    if R.uniform() < 0.28:                                       # the cream trim stripe, wherever this plank once ran
        s0 = R.uniform(h0 + 60, h1 - 120)
        B.box(mb, (x, FACE_Z - 2, s0), (w - 6, 4, 46), hexc(TRIM) * R.uniform(0.9, 1.0))
    if painted:
        for _ in range(int(R.integers(0, 3))):                   # peeled: bare wood under the paint
            pz = R.uniform(h0 + 40, h1 - 80)
            B.box(mb, (x + R.uniform(-w * 0.2, w * 0.2), FACE_Z - 2, pz), (w * R.uniform(0.25, 0.55), 4, R.uniform(30, 90)),
                  pick(R, BARE))
    for rz in (H + 130.0, H + 330.0, H + 560.0):                 # rivets where the ribs crossed
        if rz < h0 + 30 or rz > h1 - 30:
            continue
        for dx in (-w * 0.22, w * 0.22):
            B.box(mb, (x + dx, FACE_Z - 4, rz - 7), (13, 8, 14), pick(R, RIVET))


def rib_post(mb, x, h1):
    """A bay post: one of the ship's frames, set upright, a little curved, proud of the planks' face."""
    bow = R.uniform(-25, 25)
    B.tube(mb, [(x, FACE_Z - 30, H - 60), (x + bow, FACE_Z - 42, H + (h1 - H) * 0.5), (x, FACE_Z - 30, h1)], 42,
           pick(R, RIB), sides=6)
    B.box(mb, (x, FACE_Z - 36, h1 - 6), (70, 70, 22), pick(R, PAL["metal"]))           # an iron cap


def shore(mb, x):
    """A raking shore against a bay post: a foot stone on the forecourt's margin, the strut up to the upper waling."""
    foot = (x, PM.COURT_N + 55.0, H)
    B.rock(mb, foot, (110, 90, 70), pick(R, PAL["rock"]), R)
    B.tube(mb, [(x, PM.COURT_N + 55.0, H + 30), (x, FACE_Z - 30, H + 470)], 22, pick(R, RIB), sides=6)


def bay(mb, x0, x1, kind):
    """One bay of the palisade between two posts: planks on a dry-stone wall ("stone") or down to a rubble footing
    ("plank"), two walings across them. HG_GATE_E leaves bays out (and keeps their posts' stumps)."""
    if kind == "stone":
        dry_wall(mb, [(x0, PZ - 5.0), (x1, PZ - 5.0)], H, courses=8, course_h=STONE_H / 8, thick=90.0)
        h0 = H + STONE_H - 30
    else:
        for xx in np.arange(x0 + 40, x1 - 20, 75.0):            # the rubble footing the planks are wedged in
            r = R.uniform(55, 80)
            B.rock(mb, (xx + R.uniform(-15, 15), FACE_Z - 30.0, H - 25), (2 * r, 1.6 * r, R.uniform(110, 160)),
                   pick(R, ["#7a726a", "#857c72", "#6e6760"]), R)
        h0 = H - 60
    w = (x1 - x0) / max(1, round((x1 - x0) / 76.0))
    xs = np.arange(x0 + w / 2, x1, w)
    for xx in xs:
        plank(mb, xx, w, h0, PAL_TOP + R.uniform(-55, 40))
    for wz in ((H + 300.0, H + 610.0) if kind == "plank" else (H + 610.0,)):          # the walings, salvaged strakes
        B.box(mb, ((x0 + x1) / 2, FACE_Z - 18, wz), (x1 - x0 - 30, 26, 60), pick(R, ["#7a5e4c", "#6e5444"]))
        for xx in np.arange(x0 + 50, x1 - 30, 110.0):
            B.box(mb, (xx, FACE_Z - 33, wz + 22), (16, 8, 16), pick(R, RIVET))


def dry_wall(mb, pts, z0, courses=5, course_h=50.0, thick=100.0):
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
                B.box(mb, (p[0], p[1], z0 - 10 + c * course_h), (ln - 6, thick - c * 3, course_h - 4),
                      pick(R, ["#a69c8e", "#9c9284", "#b0a698", "#a09686"], jitter=0.04), yaw_deg=yaw)
                s0 += ln
                first = False
        for s0 in np.arange(0.0, L - 40, 140.0):
            p = a + d * min(s0 + 70, L - 67)
            B.box(mb, (p[0], p[1], z0 - 10 + courses * course_h), (134, thick + 16, 24), pick(R, ["#8a8278", "#948a7e"]),
                  yaw_deg=yaw)


W_POST, E_POST = GX - GHW, GX + GHW                              # the gate posts' middles
BAYS = [(PM.PAL_W, -725.0, "stone"), (-725.0, -450.0, "stone"), (-450.0, W_POST - PM.POST_W / 2, "plank"),
        (E_POST + PM.POST_W / 2, 930.0, "plank"), (930.0, PM.PAL_E, "plank")]
for x0, x1, kind in BAYS:
    bay(pal, x0, x1, kind)
for x in (-725.0, -450.0, 930.0, PM.PAL_E):
    rib_post(pal, x, PAL_TOP + 60.0)
for x in (-450.0, 930.0):
    shore(pal, x)
shore(pal, (E_POST + 930.0) / 2 + 60.0)
# where the west end meets the shoulder: the last planks run into the rock
B.rock(pal, (PM.PAL_W - 20.0, PZ - 30.0, H - 20), (260, 220, 300), pick(R, PAL["rock"]), R)

# the painted thistle on a plank west of the gate (the ship's emblem), and the end of its name beside it
tx = PM.THISTLE_X + 20.0
prism(pal, [(70 * math.cos(a), 70 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 16, endpoint=False)],
      (tx, FACE_Z - 6, H + 400), (1, 0, 0), (0, 0, 1), (0, -1, 0), 0, 4, hexc(TRIM))           # a cream roundel
tbox(pal, (tx, FACE_Z - 12, H + 335), (tx, FACE_Z - 12, H + 420), 9, 4, hexc("#5e7a44"), up=(0, 1, 0))   # the stem
for s in (-1, 1):
    tbox(pal, (tx, FACE_Z - 12, H + 360), (tx + s * 38, FACE_Z - 12, H + 395), 12, 4, hexc("#6a8a4c"), up=(0, 1, 0))
B.blob(pal, (tx, FACE_Z - 14, H + 418), (20, 6, 15), hexc("#5e7a44"), R, lump=0.1)              # the bract cup
B.blob(pal, (tx, FACE_Z - 16, H + 440), (24, 6, 22), hexc("#8a5a9a"), R, lump=0.15)             # the purple head
GLYPHS = {"S": [(0, 70, 40, 10), (0, 35, 40, 10), (0, 0, 40, 10), (-15, 40, 10, 40), (15, 5, 10, 40)],
          "T": [(0, 70, 40, 10), (0, 0, 10, 80)], "L": [(-15, 0, 10, 80), (0, 0, 40, 10)],
          "E": [(-15, 0, 10, 80), (0, 70, 40, 10), (0, 35, 32, 10), (0, 0, 40, 10)]}
for k, ch in enumerate("STLE"):                                                                # the end of the ship's name
    gx = tx - 78 + k * 52
    for (dx, dz, ww, hh) in GLYPHS[ch]:
        B.box(pal, (gx + dx, FACE_Z - 8, H + 190 + dz), (ww, 4, hh), hexc("#2e2a28"))

# ---- the GATE: posts and lintel (in piece 10), the leaves standing open (front piece 11)
GATE_TOP = H + 1080.0
for px in (W_POST, E_POST):
    B.box(pal, (px, PZ, H - 60), (PM.POST_W, PM.POST_W, GATE_TOP - H + 60), pick(R, RIB))
    B.box(pal, (px, PZ, GATE_TOP), (PM.POST_W + 20, PM.POST_W + 20, 26), pick(R, PAL["metal"]))
    for hz in (H + 150.0, H + 560.0):                                                        # the hinge pins' straps
        B.box(pal, (px, PZ, hz), (PM.POST_W + 12, PM.POST_W + 12, 30), pick(R, PAL["metal"]))
LINTEL_Z = H + 930.0
B.box(pal, (GX, PZ - 10, LINTEL_Z), (2 * GHW + 330, 120, 115), pick(R, ["#6e5444", "#7a5e4c"]))
for px in (W_POST, E_POST):
    B.box(pal, (px, PZ - 72, LINTEL_Z - 10), (60, 8, 135), pick(R, PAL["metal"]))           # its iron straps
for px in (GX - GHW - 140, GX + GHW + 140):                                                # braces under its ends
    tbox(pal, (px, PZ - 10, LINTEL_Z), (px - math.copysign(140, px - GX), PZ - 10, LINTEL_Z - 220), 40, 40, pick(R, RIB))
B.tube(pal, [(GX, PZ - 20, LINTEL_Z), (GX, PZ - 25, LINTEL_Z - 110)], 4, pick(R, PAL["metal"]), sides=4)   # lantern hook
B.box(pal, (GX, PZ - 25, LINTEL_Z - 210), (60, 60, 95), pick(R, PAL["metal"]))             # the gate lantern, unlit

leaves = S.mb("vc", 11)
LEAF_W = GHW - PM.POST_W / 2                                     # each leaf spans from its post to the gate's middle
LEAF_H0, LEAF_H1 = H + 15.0, H + 760.0
for side in (-1, 1):                                             # -1 the west leaf, +1 the east leaf
    hinge = np.array([GX + side * (GHW - PM.POST_W / 2), PZ + 5.0])
    ang = math.radians(PM.LEAF_SWING)
    along = np.array([-side * math.cos(ang), math.sin(ang)])     # from the hinge toward the free end
    across = np.array([along[1], -along[0]]) * -side             # the leaf's outer face (shut, it faced south)
    nplank = 4
    for i in range(nplank):
        c = hinge + along * LEAF_W * (i + 0.5) / nplank
        yaw = math.degrees(math.atan2(along[1], along[0]))
        B.box(leaves, (c[0], c[1], LEAF_H0), (LEAF_W / nplank - 4, 34, LEAF_H1 - LEAF_H0 + R.uniform(-10, 10)),
              pick(R, PINK, jitter=0.08), yaw_deg=yaw)
        for rz in (H + 130.0, H + 380.0, H + 630.0):
            for dd in (-0.22, 0.22):
                q = c + along * dd * LEAF_W / nplank + across * 19
                B.box(leaves, (q[0], q[1], rz - 7), (12, 12, 14), pick(R, RIVET))
    # two iron straps across the outer face from the hinge, and a cream trim stripe that runs on across both leaves
    for hz, col, hh in ((H + 150.0, PAL["metal"], 40), (H + 560.0, PAL["metal"], 40), (H + 470.0, [TRIM], 46)):
        a = hinge + across * 20
        b = hinge + along * LEAF_W * (0.75 if col is PAL["metal"] else 0.98) + across * 20
        tbox(leaves, (a[0], a[1], hz + hh / 2), (b[0], b[1], hz + hh / 2), 6, hh, pick(R, col), up=(0, 0, 1))
    # the bar's brackets on the inner face, at the free end
    q = hinge + along * (LEAF_W - 50) - across * 26
    B.box(leaves, (q[0], q[1], H + 380.0), (40, 26, 90), pick(R, PAL["metal"]))

# the bar, lifted out and leaned against the palisade beside the east post
bx = E_POST + PM.POST_W / 2 + 70.0
tbox(S.mb(), (bx + 60, PM.COURT_N + 35.0, H), (bx, FACE_Z - 30, H + 690), 80, 70, pick(R, ["#6e5444", "#7a5e4c"]))
# the sentry's lectern against the palisade, the log open on it, a stone on its pages against the wind
lx = E_POST + 330.0
B.tube(S.mb(), [(lx, PZ - 90, H - 10), (lx, PZ - 90, H + 360)], 20, pick(R, PAL["wood_dark"]), sides=6)
panel_c = np.array([lx, PZ - 95, H + 390])
prism(S.mb(), [(-80, -55), (80, -55), (80, 55), (-80, 55)], panel_c, (1, 0, 0), (0, math.cos(0.5), math.sin(0.5)),
      (0, -math.sin(0.5), math.cos(0.5)), 0, 20, pick(R, PAL["wood"]))
prism(S.mb(), [(-65, -42), (65, -42), (65, 42), (-65, 42)], panel_c, (1, 0, 0), (0, math.cos(0.5), math.sin(0.5)),
      (0, -math.sin(0.5), math.cos(0.5)), 20, 30, hexc("#e6dcc4"))
B.rock(S.mb(), (lx + 30, PZ - 95, H + 412), (38, 30, 26), pick(R, PAL["rock"]), R)

# ---- the WATCH PLATFORM (in piece 10): inside the palisade east of the gate, its deck and rail above the palisade
px0, px1 = PM.PLATFORM[0] - 150.0, PM.PLATFORM[0] + 150.0
pn0, pn1 = PZ + 100.0, PZ + 420.0
DECK = H + 770.0
ROOF_F, ROOF_B = DECK + 440.0, DECK + 510.0                      # its pent roof's front and back
for (x, n) in ((px0, pn0), (px1, pn0), (px0, pn1), (px1, pn1)):
    B.box(pal, (x, n, H - 30), (55, 55, (ROOF_F if n == pn0 else ROOF_B) - H + 10), pick(R, RIB))
B.box(pal, ((px0 + px1) / 2, (pn0 + pn1) / 2, DECK - 40), (px1 - px0 + 110, pn1 - pn0 + 110, 40), pick(R, PAL["wood"]))
tbox(pal, (px0, pn0 - 30, DECK - 60), (px1, pn0 - 30, DECK - 330), 26, 20, pick(R, RIB))
tbox(pal, (px1, pn0 - 30, DECK - 60), (px0, pn0 - 30, DECK - 330), 26, 20, pick(R, RIB))
RAIL = DECK + 280.0
for (a, b) in (((px0, pn0 - 50), (px1, pn0 - 50)), ((px0 - 50, pn0), (px0 - 50, pn1)), ((px1 + 50, pn0), (px1 + 50, pn1))):
    tbox(pal, (a[0], a[1], RAIL), (b[0], b[1], RAIL), 30, 30, pick(R, PAL["wood_pale"]))       # worn pale on top
    tbox(pal, (a[0], a[1], DECK + 140), (b[0], b[1], DECK + 140), 22, 22, pick(R, PAL["wood"]))
for x in np.linspace(px0, px1, 5)[1:-1]:
    B.box(pal, (x, pn0 - 50, DECK), (24, 24, 280), pick(R, PAL["wood"]))
# a pent roof against the weather, sloping down to the front, a faded pennant on a staff at its back corner
roof_pts = [(px0 - 90, pn0 - 110, ROOF_F), (px1 + 90, pn0 - 110, ROOF_F), (px1 + 90, pn1 + 70, ROOF_B),
            (px0 - 90, pn1 + 70, ROOF_B)]
rp = np.asarray(roof_pts, float)
pal.add(np.vstack([rp, rp - np.array([0, 0, 30])]), pick(R, ["#7a6252", "#6e5848"]),
        quads=[(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)])
for k in range(5):                                                                         # its planks' seams
    xx = px0 - 90 + (k + 0.5) * (px1 - px0 + 180) / 5
    tbox(pal, (xx, pn0 - 112, ROOF_F + 4), (xx, pn1 + 68, ROOF_B + 4), 8, 6, pick(R, PAL["wood_dark"]))
B.tube(pal, [(px1 + 40, pn1, ROOF_B), (px1 + 40, pn1, ROOF_B + 260)], 9, pick(R, PAL["wood_dark"]), sides=5)
for j in range(4):
    B.box(pal, (px1 + 90 + j * 80, pn1 + 4, ROOF_B + 220 - j * 16), (90, 5, 56 - j * 10), pick(R, PINK), yaw_deg=R.uniform(-8, 8))
# the ladder's top, up the inside from the yard
for sx in (-70, 70):
    B.tube(pal, [(PM.PLATFORM[0] + sx, pn1 + 120, H - 20), (PM.PLATFORM[0] + sx, pn1 + 40, DECK + 170)], 12,
           pick(R, PAL["wood_pale"]), sides=5)
for k in range(10):
    zz = H + 60 + k * 95
    if zz > DECK + 150:
        break
    f = (zz - H + 20) / (DECK + 190 - H)
    nn = pn1 + 120 - 80 * f
    B.box(pal, (PM.PLATFORM[0], nn, zz), (150, 16, 14), pick(R, PAL["wood_pale"]))
# a reed screen lashed to the windward (west) rail, and an alarm horn hung on the front rail
reed_screen(pal, (px0 - 55, pn0 + 10), (px0 - 55, pn1), DECK + 10, 330)
B.lathe(pal, [(10, 0), (24, 60), (40, 120), (52, 150)], (px1 - 60, pn0 + 60, DECK + 300), pick(R, ["#b89a5a"]), segs=8,
        close_top=False)                                                                    # the alarm horn, hung on the rail

# ---- the torn-down crest, leaning on the dry-stone wall, face to the stone: we see its back
cx = PM.CREST[0]
COPING = PZ - 5.0 - 53.0                                         # the dry-stone wall's coping, its south face
CREST_FOOT = PM.CREST[1]                                         # the crest's stone-side face at its foot
lean = math.atan2(COPING - CREST_FOOT, STONE_H)                  # it leans back to rest on the coping
cu = np.array([1.0, 0.0, 0.0])
cv = np.array([0.0, math.sin(lean), math.cos(lean)])
cn = np.array([0.0, math.cos(lean), -math.sin(lean)])            # toward the stone
SHIELD = [(0, 0), (130, 60), (205, 170), (220, 300), (220, 470), (150, 470), (110, 545), (60, 485), (0, 570), (-60, 485),
          (-110, 545), (-150, 470), (-220, 470), (-220, 300), (-205, 170), (-130, 60)]
co = np.array([cx, CREST_FOOT, H + 4])
prism(S.mb(), SHIELD, co, cu, cv, cn, -14, 0, hexc("#c9a24a"), centre=(0, 280))                   # the gold rim (face side)
prism(S.mb(), SHIELD, co, cu, cv, cn, -26, -14, hexc("#a8403a"), scale=0.95, centre=(0, 280))     # the red field
prism(S.mb(), SHIELD, co, cu, cv, cn, -40, -26, pick(R, ["#b49a7c"]), scale=0.88, centre=(0, 280))  # its back: raw boards
for vv in (150.0, 380.0):                                                                          # battens
    a = co + cu * -190 + cv * vv - cn * 53
    b = co + cu * 190 + cv * vv - cn * 53
    tbox(S.mb(), a, b, 46, 26, pick(R, ["#9a8064", "#8e765c"]), up=tuple(cn))
tbox(S.mb(), co + cu * -170 + cv * 170 - cn * 56, co + cu * 170 + cv * 370 - cn * 56, 38, 22, pick(R, ["#9a8064"]), up=tuple(cn))
for (uu, vv) in ((-150, 150), (150, 150), (-150, 380), (150, 380), (0, 470), (-90, 470), (90, 470)):
    p = co + cu * uu + cv * vv - cn * 70
    B.box(S.mb(), (p[0], p[1], p[2] - 9), (18, 14, 18), pick(R, RIVET))                         # bolts
for uu in (-80, 80):                                                                               # the torn brackets
    p = co + cu * uu + cv * 520 - cn * 44
    tbox(S.mb(), p, p + cv * 110 + cu * (uu * 0.2), 30, 10, pick(R, PAL["metal"]), up=tuple(cn))

# ---- reed windbreak screens on stakes along the east lip, leaning out a little with the wind
for (n0, n1) in ((-1020.0, -700.0), (-600.0, -300.0), (-200.0, 60.0)):
    reed_screen(S.mb(), (LIP_E - 30.0, n0), (LIP_E - 25.0, n1), H, R.uniform(250, 290), lean=0.06)

# ---- over the palisade: the camp on the spur's back (a sketch for the Drill Yard, which is not built yet). The Thistle's
# hull lies keel up, end on to the gate, its near end stripped to the ribs: the palisade's planks came from there
HULL_X, HULL_N0, HULL_N1 = -400.0, 4300.0, 7100.0                # its keel line: the near (stern) end, the far (bow) end
HULL_BEAM, HULL_H = 520.0, 780.0                                  # half its beam; how high the keel stands
yard_z = H


def hull_r(t):
    """Half the hull's beam and the keel's height at t in [0, 1] from the stern (near) to the bow (far)."""
    f = np.clip(np.sin(np.pi * (0.15 + 0.85 * np.clip(t, 0, 1))), 0, 1) ** 0.6
    return HULL_BEAM * (0.12 + 0.88 * f), HULL_H * (0.55 + 0.45 * f)


STRIP = 0.16                                                      # the stripped fraction at its near end
nk, ns = 24, 14
rings = []
for i in range(nk + 1):
    t = i / nk
    n = HULL_N0 + (HULL_N1 - HULL_N0) * t
    br, hh = hull_r(t)
    rings.append([(HULL_X - br * math.cos(math.pi * j / ns), n, yard_z - 20 + hh * math.sin(math.pi * j / ns))
                  for j in range(ns + 1)])
strake = [hexc(TRIM) if j in (2, ns - 3) else pick(R, PINK if R.uniform() < 0.75 else BARE, jitter=0.05) for j in range(ns)]
hull = S.mb()
for i in range(nk):
    if (i + 0.5) / nk < STRIP:
        continue
    for j in range(ns):
        col = pick(R, BARE) if R.uniform() < 0.1 else strake[j] * R.uniform(0.95, 1.04)
        hull.add([rings[i][j], rings[i + 1][j], rings[i + 1][j + 1], rings[i][j + 1]], col, quads=[(0, 1, 2, 3)])
i_cut = int(math.ceil(STRIP * nk))
for i in range(0, i_cut + 1):                                     # the ribs, bare where the planks came off
    B.tube(S.mb(), rings[i], 24, pick(R, RIB), sides=5)
for j in (0, ns):                                                 # the gunwales, still joining the bare ribs
    B.tube(S.mb(), [rings[i][j] for i in range(0, i_cut + 1)], 20, pick(R, RIB), sides=5)
B.tube(S.mb(), [(HULL_X, rings[i][ns // 2][1], rings[i][ns // 2][2] + 25) for i in range(nk + 1)], 34, pick(R, RIB), sides=6)
B.tube(S.mb(), [(HULL_X + 200, 5600, yard_z + HULL_H - 40), (HULL_X + 205, 5600, yard_z + HULL_H + 330)], 24,
       pick(R, PAL["metal"]), sides=6)                                                  # a stovepipe through the planking
B.box(S.mb("glow_soft"), (HULL_X + HULL_BEAM * 0.86, 4900, yard_z), (14, 160, 230), hexc("#3a2a20"))   # its door, dark
# a flagpole by the hull, its pennant faded pink
B.tube(S.mb(), [(300, 3900, yard_z - 20), (300, 3900, yard_z + 1300)], 18, pick(R, PAL["wood_dark"]), sides=6)
for j in range(5):
    B.box(S.mb(), (360 + j * 90, 3904, yard_z + 1230 - j * 20), (100, 6, 70 - j * 10), pick(R, PINK), yaw_deg=R.uniform(-8, 8))
# vegetable beds behind a dry-stone windbreak, neat as a parade ground; a washing line snapping in the wind
for k, bn in enumerate((2700.0, 3050.0, 3400.0)):
    B.box(S.mb(), (800, bn, yard_z - 10), (1000, 280, 55), pick(R, ["#a09686", "#968c7e"]))      # the kerb
    B.box(S.mb(), (800, bn, yard_z + 30), (940, 220, 30), pick(R, ["#5a4838"]))                  # the soil
    for r in (-70, 0, 70):
        B.box(S.mb(), (800, bn + r, yard_z + 55), (900, 36, 40), pick(R, ["#5f7a3e", "#6c8646", "#56703a"]))
dry_wall(S.mb(), [(240.0, 2500.0), (240.0, 3600.0), (1350.0, 3600.0)], yard_z, courses=6, course_h=50.0, thick=90.0)
for (x, n) in ((300.0, 1950.0), (1150.0, 2150.0)):
    B.tube(S.mb(), [(x, n, yard_z - 20), (x, n, yard_z + 560)], 14, pick(R, PAL["wood_dark"]), sides=5)
line = [(300.0 + 850.0 * t, 1950.0 + 200.0 * t, yard_z + 540 - 70 * math.sin(math.pi * t)) for t in np.linspace(0, 1, 9)]
B.tube(S.mb(), line, 4, pick(R, ROPE), sides=3)
for p in line[1:-1]:
    B.box(S.mb(), (p[0] + 30, p[1], p[2] - 170), (95, 6, 160), pick(R, PINK + ["#e4e0d4", "#9aa6b0", "#e4e0d4"]),
          yaw_deg=13 + R.uniform(-10, 10))


# ---- rocks, waxy plants in the cracks, wind-bent pines on the shoulder
def waxy(pos, size):
    x, n, z = pos
    for j in range(int(R.integers(3, 6))):
        a = R.uniform(0, 2 * math.pi)
        rr = size * R.uniform(0.35, 0.7)
        B.blob(S.mb(), (x + math.cos(a) * size * 0.5, n + math.sin(a) * size * 0.5, z + rr * 0.3), (rr, rr, rr * 0.55),
               pick(R, WAXY), R, lump=0.2)


for (x, n) in S.scatter(55, (-2200, -2400, 1500, 2000), min_dist=70, max_dist=1100, spacing=170):
    if terrain(np.array(x), np.array(n))[1] != 1:
        continue
    z = S.ground_at(x, n)
    if z > H + 1500:
        continue
    waxy((x, n, z), R.uniform(45, 85))
for (x, n) in S.scatter(40, (-1500, -3600, 3000, 1000), min_dist=150, max_dist=1500, spacing=200):   # on the faces' ledges
    z = S.ground_at(x, n)
    if terrain(np.array(x), np.array(n))[1] != 0 or not -1300 < z - float(base_at(x, n)) < -150:
        continue
    waxy((x, n, z), R.uniform(55, 95))
for (x, n) in ((-700.0, -1640.0), (-1050.0, -1700.0), (1150.0, -1380.0), (-200.0, -1660.0), (1290.0, 300.0)):
    if S.dist_at(x, n) > 40:
        waxy(S.on_ground(x, n), R.uniform(50, 80))
for (x, n) in ((-950.0, -500.0), (-880.0, -1250.0), (-1250.0, -1650.0), (1300.0, -1180.0)):
    if S.dist_at(x, n) > 60:
        r = R.uniform(80, 140)
        B.rock(S.mb(), S.on_ground(x, n), (r, r * 0.9, r * 0.7), pick(R, PAL["rock"]), R)
for (x, n) in S.scatter(20, (-3000, -1600, 0, 5000), min_dist=400, max_dist=3000, spacing=480):
    if terrain(np.array(x), np.array(n))[1] != 1:
        continue
    z = S.ground_at(x, n)
    if not H + 500 < z < H + 2600:
        continue
    B.pine((S.mb(), S.mb()), (x, n, z), R.uniform(420, 650), R.uniform(110, 170), R)

S.sun(direction=(0.55, 0.30, -0.78), energy=7.0, colour=(1.0, 0.92, 0.82), sky="#b7c3cb", sky_strength=0.7)
S.render()

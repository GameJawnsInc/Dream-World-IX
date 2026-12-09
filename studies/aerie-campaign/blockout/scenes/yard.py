"""HG_YARD (31711) -- the Drill Yard, blocked out in Blender on the field's exact camera ("ext_wide": pitch 28, 768 x 448,
scrolling sideways).

    blender -b -P studies/aerie-campaign/blockout/scenes/yard.py -- [--spp 32] [--res 100]

(run.py does this with the right steps around it). Reads out/yard/cam.json and out/yard/plan.npz; the shapes come from
plans/yard.py itself, so the picture and the walkmesh cannot drift apart.

What is here:
  - the ground (bl_block Stage.ground): the yard (0), swept, edged with whitewashed kerb stones along its front and its
    east side, ruts from the gate to the forge, a stone gutter along the hull; the Heights' shoulder rising in strata on
    the left, on into the massif; past the east kerb a flat strip, then the vegetable terraces climbing the spur's east rim
    (200, 400, 600) to the lip; the spur's back running on north past the yard to its tip; the drop to the Mist below
    every lip, darker down every face and hazing into a soft grey
  - the THISTLE's HULL, keel up, end on, running north up the left of the picture (its bow swung a little east, so its
    flank reads): lying on its gunwales at bow and stern, a dry-stone footing under them amidships; strake by strake (Alexandrian red
    faded to pink, some bare, the cream sheer stripe near the ground, canvas patches), so the epilogue's HG_YARD_E can
    strip it further (raise ``STRIP``); its near end stripped to the ribs, the barracks' porch, a plank bulkhead set
    back under them with the door, a lantern, boots in a row, duckboards; stones on ropes over it against the wind,
    shuttered hatches along its flank, a stovepipe smoking; the duty roster on a board at the ribs' foot; a bench by the
    porch's east corner
  - the STERN CABIN, broken off and lying canted at the front-left (rolled toward the shoulder, its west side sunk): its
    stern windows facing us, every pane cracked, one lit; the gilt transom and the start of the ship's name (THI...; the
    Spur Gate's plank carries ...STLE); the poop deck's broken taffrail, the bent stern lantern, the captain's stovepipe;
    the door cut into its east side, a fresh-timber frame round it, a plank step
  - the FORGE in the back-right corner: a stone hearth with its fire, a hood and a stone chimney (smoking), a lean-to of
    hull planks on spars, the anvil on its stump, the quench barrel, bellows, coal, a grindstone, a rack of Alexandrian
    blades and an armour stand, a sign with a sword
  - the drill ground left open in the middle; three practice dummies along the east kerb, and past them the rack where
    the spear dummies (spears lashed on, tall sacking ears) have been put away under a tarpaulin
  - the washing lines on the strip past the east kerb nearest the gate, snapping in the wind; the vegetable terraces up
    the rim, dry-stone retaining walls facing the yard, cross walls cutting them into plots, a windbreak on the crest,
    beds of cabbages, beans on canes and leeks (stepping DOWN east, each terrace's windbreak hid the next from here)
  - the drill square marked out in whitewashed pebbles; a walk of flagstones from the gate to it, branching west to the
    barracks porch and the cabin's door
  - the path north to the Signal Tower between two signal-flag poles, the camp's flagpole, stores by the hull's bow;
    the tower itself far up the picture on the spur's tip: a timber tower, its mirror on a yoke, flags
  - rocks, waxy plants, wind-bent pines on the shoulder, the Mist far below (a soft grey) and its sea to the horizon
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

S = B.Stage("yard")
R = S.rng
PM = S.room.plan()                       # this room's plan: the shapes the walkmesh was cut from
MIST = -4000.0                           # the Mist's surface below the lips
MIST_COLS = ["#76818a", "#6e7982", "#7c878f"]           # soft grey: the Spur Gate's lighter puffs still read as ice
FAR_MIST = ["#727c84", "#6e7880", "#757f87"]
WAXY = ["#a9b77c", "#b9c48e", "#93a86f", "#c2c79a", "#8fa47a"]
ROPE = ["#cdb08a", "#c2a47e", "#d6bc98"]
PINK = ["#c98a86", "#bf7d7a", "#d09a92", "#b87670", "#c4837c"]   # Alexandrian red, faded toward pink
BARE = ["#9c8c7a", "#8e7f6e", "#a89884", "#958571"]               # weathered bare planking
TRIM = "#e2d8c2"                                                 # the hull's cream trim stripe
GILT = ["#b89a5a", "#a88c50", "#c4a866"]                          # the stern's carving, its gold gone dull
RIVET = ["#4c4744", "#57514c"]
RIB = ["#5e4a3c", "#54423a", "#665040"]                          # the ship's frames: dark, oiled
CANVAS = ["#d2cab6", "#c8c0aa", "#dad2be"]                       # sailcloth
WHITE = ["#dcd8cc", "#d2cec2", "#e4e0d6"]                        # whitewash
SOIL = ["#4e4034", "#56473a", "#4a3d32"]
GREEN = ["#5f7a3e", "#6c8646", "#56703a", "#4e6a36"]
STEEL = ["#b8bcc0", "#c8ccd0", "#a8acb2"]
STONE = ["#a69c8e", "#9c9284", "#b0a698", "#a09686"]              # dry-stone walling (the Spur Gate's)

FRONT, EAST, BACK, WEST = PM.FRONT, PM.EAST, PM.BACK, PM.WEST
HX, HN0, HB, HH = PM.HULL_X, PM.HULL_N0, PM.HULL_BEAM, PM.HULL_H

# ---- the land. The spur's top is LAND (inside its lip); the shoulder rises west of SH_FOOT; the terraces step down east
LIP = [(2350.0, -6000.0), (2350.0, -2400.0), (2450.0, -1500.0), (2700.0, -400.0), (2750.0, 600.0), (2550.0, 1800.0),
       (2250.0, 3200.0), (1700.0, 4500.0), (1100.0, 5500.0), (400.0, 6250.0), (-600.0, 6650.0), (-1700.0, 6850.0),
       (-2700.0, 6950.0)]
SH_FOOT = [(-2350.0, -6000.0), (-2350.0, -2450.0), (-2650.0, -1400.0), (-2600.0, -760.0), (-1900.0, -350.0),
           (-1820.0, 600.0), (-1850.0, 2400.0), (-2100.0, 3800.0), (-2400.0, 5300.0), (-2700.0, 6950.0),
           (-3000.0, 16000.0)]
LAND = LIP + [(-3000.0, 16000.0), (-9000.0, 16000.0), (-9000.0, -6000.0)]
SHOULDER = SH_FOOT + [(-9000.0, 16000.0), (-9000.0, -6000.0)]
TER_X, TER_W = 1950.0, 280.0             # the first terrace's west edge, each terrace's width
TER_S, TER_N = -1350.0, 1100.0           # the terraces' south and north ends
TER_STEP = 200.0                         # each terrace stands this much above the last: they climb the spur's east rim
                                         # (stepping DOWN east, each windbreak hid the next terrace from this camera)
RUTS = [[(-60.0, -2800.0), (150.0, -1200.0), (650.0, 300.0), (1020.0, 1450.0)],
        [(60.0, -2800.0), (270.0, -1200.0), (770.0, 300.0), (1140.0, 1450.0)]]

X0, Z0, CELL = float(S.npz["x0"]), float(S.npz["z0"]), float(S.npz["cell"])
DIST = S.npz["dist"]


def _cell(x, n):
    hh, ww = DIST.shape
    ci = np.clip(((np.asarray(n) - Z0) / CELL).astype(int), 0, hh - 1)
    cj = np.clip(((np.asarray(x) - X0) / CELL).astype(int), 0, ww - 1)
    return ci, cj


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


def ter_level(x):
    """The terrace level east of TER_X: 200, 400, 600 (the third runs out to the lip)."""
    k = np.clip(np.floor((np.asarray(x, float) - TER_X) / TER_W), 0, 2)
    return TER_STEP * (k + 1)


def lip_x(n):
    """The east lip's x at north n (between the LIP's points)."""
    pts = [p for p in LIP if -6000 < p[1] < 4600]
    return np.interp(n, [p[1] for p in pts], [p[0] for p in pts])


def terrain(x, n):
    """The ground's height at (x, n), and which kind it is: 0 open air (the drop), 1 the shoulder's rock, 2 flat ground
    (the yard, the strips past its kerbs, the spur's back), 3 the vegetable terraces."""
    x, n = np.asarray(x, float), np.asarray(n, float)
    land = inside(x, n, [LAND])
    sh = land & inside(x, n, [SHOULDER])
    ter = land & ~sh & (x > TER_X) & (n > TER_S) & (n < TER_N)
    flat = land & ~sh & ~ter
    wob = np.sin(x / 140.0 + np.cos(n / 95.0)) * np.cos(x / 61.0 - n / 77.0)
    # the shoulder: strata stepping up from its foot, and the massif behind
    s_sh = dist_to(x, n, [SH_FOOT])
    rise = (1000.0 * stair((s_sh - 30.0) / 700.0, 3) + 2600.0 * stair((s_sh - 1600.0) / 3000.0, 4)
            + 55.0 * wob * np.clip((s_sh - 150.0) / 300.0, 0, 1))
    # the flat ground: a little uneven away from the floor, rising gently toward the spur's tip
    ci, cj = _cell(x, n)
    d = DIST[ci, cj]
    level = 18.0 * wob * np.clip((d - 200.0) / 300.0, 0, 1) + 140.0 * np.clip((n - 2600.0) / 2600.0, 0, 1)
    # the drop: broad ribbed steps from every lip down to the Mist, from the terraces' level beside them
    s_lip = dist_to(x, n, [LIP])
    rib = 110 * np.sin(x / 150.0 + 0.7 * np.sin(n / 210.0)) + 50 * np.sin(n / 61.0 + x / 90.0 + 1.3)
    sf = np.maximum(s_lip + rib * np.clip(s_lip / 250.0, 0, 1), 0)
    by_ter = np.clip((n - TER_S + 250.0) / 250.0, 0, 1) * np.clip((TER_N + 250.0 - n) / 250.0, 0, 1)
    top = ter_level(lip_x(n) - 1.0) * by_ter                      # the drop starts from the terrace at the lip
    drop = top + (MIST - top) * stair(sf / 1300.0, 5, riser=0.7) + 45 * wob * np.clip(s_lip / 150.0, 0, 1)
    z = np.where(sh, rise, np.where(ter, ter_level(x), np.where(flat, level, drop)))
    kind = np.where(sh, 1, np.where(ter, 3, np.where(flat, 2, 0)))
    return z, kind


def height(d, x, n):
    return terrain(x, n)[0]


def colour(d, x, n):
    z, kind = terrain(x, n)
    d = np.asarray(d)
    mott = (0.5 + 0.5 * np.sin(x / 83.0 + np.cos(n / 117.0) * 2.0))[..., None]
    grain = (0.5 + 0.5 * np.sin(x / 23.0 + np.sin(n / 31.0) * 2.3) * np.cos(n / 19.0 - x / 47.0))[..., None]
    # the yard: packed earth, a cool grey-brown (the Spur Gate's flat ground went pale beige in the sun), swept in long
    # arcs round the drill ground, ruts worn from the gate to the forge, dust gathered along the kerbs
    earth, earth2 = hexc("#575049"), hexc("#615952")
    c_yard = earth * (1 - mott) + earth2 * mott
    # broom strokes: fine parallel stripes whose direction wanders from patch to patch, and broad lighter and darker
    # patches where it was swept this morning and where it was not
    ang = 0.8 * np.sin(x / 800.0 + 0.3) + 0.7 * np.cos(n / 650.0)
    stroke = (0.5 + 0.5 * np.sin((x * np.cos(ang) + n * np.sin(ang)) / 16.0))[..., None]
    patch = (0.5 + 0.5 * np.sin(x / 330.0 + 1.1) * np.cos(n / 280.0 - 0.4))[..., None]
    c_yard = c_yard * (0.95 + 0.07 * stroke) * (0.9 + 0.16 * patch) * (0.97 + 0.06 * grain)
    rut = np.clip(1.0 - (dist_to(x, n, RUTS) - 8.0) / 14.0, 0, 1)[..., None] * 0.55
    c_yard = c_yard * (1 - rut) + hexc("#433d38") * rut
    edge = np.clip((d - 30.0) / 120.0, 0, 1)[..., None] * (kind == 2)[..., None]
    c_yard = c_yard * (1 - 0.25 * edge) + hexc("#6d6256") * 0.25 * edge
    # the path north: trodden, a warmer brown
    on_path = (np.abs(x - 350.0 - 0.012 * (n - 1100.0)) < 170.0) & (n > 1150.0) & (n < 5600.0)
    c_yard = np.where(on_path[..., None], hexc("#6a5d50") * (0.92 + 0.12 * grain), c_yard)
    # the shoulder's rock: strata level across the faces
    rock, rock2, rock3 = hexc("#6a635d"), hexc("#58524d"), hexc("#7a7169")
    band = (0.5 + 0.5 * np.sin(z / 70.0 + np.sin(x / 400.0) * 1.2))[..., None]
    c_rock = rock * (1 - band) + rock2 * band
    c_rock = np.where((band > 0.9) & (mott > 0.5), rock3, c_rock)
    # the terraces: dug soil between the beds (the beds are built on top)
    c_ter = hexc("#4d4239") * (0.9 + 0.2 * mott)
    c = np.where((kind == 1)[..., None], c_rock, np.where((kind == 3)[..., None], c_ter, c_yard))
    c = np.where((kind == 0)[..., None], c_rock, c)
    # darker down every face: a vertex well below its highest neighbour is on a face, not a top
    if z.ndim == 2:
        zp = np.pad(z, 1, mode="edge")
        nb = np.maximum.reduce([zp[:-2, 1:-1], zp[2:, 1:-1], zp[1:-1, :-2], zp[1:-1, 2:]])
        below = np.clip((nb - z - 60.0) / 300.0, 0, 1)[..., None]
        c = c * (1 - 0.5 * below) + hexc("#4f4a46") * 0.5 * below
    # the drop: darker the further down, then hazing into a soft grey toward the Mist
    mist, mist2 = hexc("#7a848b"), hexc("#6f7a83")
    down = np.clip(-z / 900.0, 0, 1)[..., None] * (kind == 0)[..., None]
    c = c * (1 - 0.5 * down)
    deep = np.clip((-z - 900.0) / 1800.0, 0, 0.8)[..., None] * (kind == 0)[..., None]
    swirl = (0.5 + 0.5 * np.sin(x / 400.0 + np.sin(n / 330.0) * 1.7))[..., None]
    c_mist = mist * (1 - swirl) + mist2 * swirl
    return c * (1 - deep) + c_mist * deep


S.ground(height=height, colour=colour, step=40.0, extent=(-9000, -4500, 9000, 16000))
_far = np.array([(-30000.0, 15990.0), (30000.0, 15990.0), (30000.0, 70000.0), (-30000.0, 70000.0)])
_fz = float(S.ground_at(8900.0, 15900.0))
S.mb().add([(x, n, _fz) for x, n in _far], hexc("#6f7980"), quads=[(0, 1, 2, 3)])
for nm, (x, n) in (("the drill ground", (300.0, -400.0)), ("the way in", (0.0, -2500.0)), ("by the cabin", (-1300.0, -1000.0)),
                   ("the porch", (HX, -300.0)), ("the washing strip", (2000.0, -2000.0)), ("terrace 1", (1950.0, 0.0)),
                   ("terrace 3", (2550.0, 0.0)), ("the forge", (1150.0, 1600.0)), ("the tower", PM.TOWER),
                   ("the shoulder", (-2600.0, 1000.0)), ("the drop east", (3200.0, 0.0))):
    print(f"GROUND CHECK: {nm} at {S.ground_at(x, n):.0f}, the floor at {S.floor_at(x, n):.0f}")


# ---- small builders (the Spur Gate's)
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
                      pick(R, STONE, jitter=0.04), yaw_deg=yaw)
                s0 += ln
                first = False
        for s0 in np.arange(0.0, L - 40, 140.0):
            p = a + d * min(s0 + 70, L - 67)
            B.box(mb, (p[0], p[1], z0 - 10 + courses * course_h), (134, thick + 16, 24), pick(R, ["#8a8278", "#948a7e"]),
                  yaw_deg=yaw)


GLYPHS = {"S": [(0, 70, 40, 10), (0, 35, 40, 10), (0, 0, 40, 10), (-15, 40, 10, 40), (15, 5, 10, 40)],
          "T": [(0, 70, 40, 10), (0, 0, 10, 80)], "H": [(-15, 0, 10, 80), (15, 0, 10, 80), (0, 35, 40, 10)],
          "I": [(0, 0, 10, 80), (0, 70, 30, 10), (0, 0, 30, 10)]}


# ---- the Mist: puffs on its surface far below, banks lapping at the foot of the faces (never near the floor)
for (x, n) in S.scatter(190, (-9000, -4500, 9000, 16000), min_dist=500, spacing=650):
    g = S.ground_at(x, n)
    if g > MIST + 700:
        continue
    B.blob(S.mb(), (x, n, g + R.uniform(-60, 120)), (R.uniform(600, 1100), R.uniform(450, 850), R.uniform(60, 140)),
           pick(R, MIST_COLS), R, lump=0.15)
for k in range(36):
    x, n = R.uniform(-26000, 26000), R.uniform(16000, 60000)
    B.blob(S.mb(), (x, n, _fz + R.uniform(-60, 10)), (R.uniform(1800, 3400), R.uniform(1200, 2400), R.uniform(40, 90)),
           pick(R, FAR_MIST), R, lump=0.1)
for (x, n) in S.scatter(90, (-1000, -4500, 8000, 9000), min_dist=500, max_dist=4500, spacing=380):
    g = S.ground_at(x, n)
    if not (MIST - 200 < g < MIST + 1400) or terrain(np.array(x), np.array(n))[1] != 0:
        continue
    B.blob(S.mb(), (x, n, g + R.uniform(150, 450)), (R.uniform(350, 700), R.uniform(300, 550), R.uniform(90, 180)),
           pick(R, MIST_COLS), R, lump=0.2)

# ==================================================================================================== the THISTLE's HULL
# keel up, end on to the gate (its bow swung a little east, PM.HULL_YAW), the stern (near) end stripped to the ribs. It
# lies on its gunwales at bow and stern; amidships the sheer lifts them off the ground and a dry-stone footing fills the
# gap. Built strake by strake: HG_YARD_E (the epilogue: the planks carried down to the bridge) is this scene with STRIP
# raised.
STRIP = PM.STRIP
NK, NS = 28, 16
I_CUT = int(round(STRIP * NK))                                    # the first planked ring
LEN, HYAW = PM.HULL_LEN, PM.HULL_YAW
SHEER = 170.0                                                     # how far the gunwales stand off the ground amidships


def hl(across, along, up):
    """A point in the hull's frame (across: out from the keel line, east +; along: from the stern; up) -> (x, n, up)."""
    x, n = PM.hull_at(across, along)
    return (x, n, up)


def hull_r(t):
    """Half the beam and the keel's height at t in [0, 1] from the stern (near) to the bow (far): full at the stern,
    where the cabin broke away, narrowing to the stem."""
    f = np.clip(np.sin(np.pi * (0.3 + 0.7 * np.clip(t, 0, 1))), 0, 1) ** 0.5
    return HB * (0.1 + 0.9 * f), HH * (0.5 + 0.5 * f)


def gun(t):
    return SHEER * math.sin(math.pi * min(max(t, 0.0), 1.0)) ** 1.5


def sec_up(a):
    """The hull's cross-section, keel up: how high (0..1) it stands at ``a`` across (-1 the west gunwale, +1 the east). A
    ship's bottom: a ridge at the keel, falling gently (the deadrise), then the bilge turning down into steep sides."""
    a = min(abs(a), 1.0)
    return max(1.0 - a ** 2.4, 0.0) ** 0.5 * (1.0 - 0.22 * a)


def section(j):
    """The cross-section at strake line j (0 the west gunwale, NS the east): (across in [-1, 1], up in [0, 1]); the lines
    crowd toward the gunwales, where the sides are steep."""
    a = -math.cos(math.pi * j / NS)
    return a, sec_up(a)


def hull_pt(t, j, off=0.0):
    br, hh = hull_r(t)
    a, u = section(j)
    g = gun(t)
    return hl((br + off) * a, LEN * t, -20.0 + g * (1 - u) + (hh + off) * u)


rings = [[hull_pt(i / NK, j) for j in range(NS + 1)] for i in range(NK + 1)]
hull = S.mb()
for j in range(NS):                                               # each strake runs the length in planks of a few rings
    base = hexc(TRIM) if j in (1, NS - 2) else pick(R, PINK, jitter=0.04) * (1.04 if j % 2 else 0.95)
    i = I_CUT
    while i < NK:
        run = int(R.integers(2, 6))
        col = pick(R, BARE) if (R.uniform() < 0.1 and j not in (1, NS - 2)) else base * R.uniform(0.95, 1.05)
        for ii in range(i, min(i + run, NK)):
            hull.add([rings[ii][j], rings[ii + 1][j], rings[ii + 1][j + 1], rings[ii][j + 1]], col, quads=[(0, 1, 2, 3)])
        i += run
for (i, j) in ((9, 6), (16, 9), (21, 5)):                         # canvas patched over sprung planks
    p = [np.asarray(hull_pt(t, jj, 6.0)) for t, jj in (((i - 0.6) / NK, j - 0.6), ((i + 1.4) / NK, j - 0.6),
                                                      ((i + 1.4) / NK, j + 1.5), ((i - 0.6) / NK, j + 1.5))]
    hull.add(p, pick(R, CANVAS), quads=[(0, 1, 2, 3)])
for i in range(0, I_CUT + 1):                                     # the ribs, bare where the planks came off
    B.tube(S.mb(), rings[i], 26, pick(R, RIB), sides=6)
for j in (0, NS):                                                 # the gunwales
    B.tube(S.mb(), [rings[i][j] for i in range(NK + 1)], 24, pick(R, RIB), sides=5)
B.tube(S.mb(), [np.asarray(r[NS // 2]) + (0, 0, 30) for r in rings], 40, pick(R, RIB), sides=6)   # the keel
_kb = np.asarray(rings[NK][NS // 2]) + (0, 0, 30)
B.tube(S.mb(), [_kb, hl(0, LEN + 160, 240), hl(0, LEN + 200, -20)], 36, pick(R, RIB), sides=6)  # the stem, to the ground
_ks = np.asarray(rings[0][NS // 2]) + (0, 0, 30)
B.tube(S.mb(), [_ks, np.asarray(hl(0, -90, _ks[2] - 70))], 34, pick(R, RIB), sides=6)  # the sternpost, broken short
# the dry-stone footing filling the gap under the gunwales amidships
for j, sgn in ((0, -1), (NS, 1)):
    for k in range(NK):
        t = (k + 0.5) / NK
        g = gun(t)
        if g < 25 or t < STRIP:
            continue
        p = np.asarray(hull_pt(t, j))
        for c in range(int(math.ceil(g / 45.0))):
            B.box(S.mb(), (p[0], p[1], -10 + c * 45), (LEN / NK - 6, 80 - c * 4, 42), pick(R, STONE, jitter=0.05),
                  yaw_deg=HYAW + 90.0)

# the bulkhead the barracks is shut with, set back under the ribs, the door in its middle
L_BH = LEN * I_CUT / NK + 18.0
br0, hh0 = hull_r(I_CUT / NK)
g0 = gun(I_CUT / NK)
for xb in np.arange(-br0 + 40, br0 - 20, 72.0):
    u = sec_up(xb / br0)
    top = -20.0 + g0 * (1 - u) + hh0 * u - 15
    B.box(S.mb(), hl(xb, L_BH, -10), (68, 34, max(top, 30.0)), pick(R, ["#b49a7c", "#a88e70", "#bca282"], jitter=0.06),
          yaw_deg=HYAW)
B.box(S.mb(), hl(0, L_BH - 22, 0), (250, 14, 440), hexc("#2c241f"), yaw_deg=HYAW)          # the door, open on the dark
for sx in (-1, 1):
    B.box(S.mb(), hl(sx * 140, L_BH - 26, 0), (34, 22, 470), pick(R, RIB), yaw_deg=HYAW)
B.box(S.mb(), hl(0, L_BH - 26, 470), (320, 24, 34), pick(R, RIB), yaw_deg=HYAW)
B.box(S.mb("glow"), hl(175, L_BH - 40, 500), (42, 42, 64), hexc("#ffc070"), yaw_deg=HYAW)   # the porch lantern
B.box(S.mb(), hl(175, L_BH - 40, 564), (56, 56, 14), pick(R, PAL["metal"]), yaw_deg=HYAW)
S.point("PorchLamp", hl(175, L_BH - 130, 520), power=90.0)
B.box(S.mb(), hl(-300, L_BH - 22, 300), (140, 14, 120), hexc("#2c241f"), yaw_deg=HYAW)     # a shuttered window
B.box(S.mb(), hl(-300, L_BH - 40, 425), (160, 10, 70), pick(R, PINK), yaw_deg=HYAW)
# under the ribs: duckboards to the door, boots in a row along the bulkhead, a broom, a water barrel
for k in range(6):
    B.box(S.mb(), hl(0, L_BH - 70 - k * 70, -6), (300, 52, 16), pick(R, PAL["wood_pale"]), yaw_deg=HYAW)
for xb in list(np.arange(-430, -160, 62)) + list(np.arange(230, 400, 62)):
    for dx in (-14, 14):
        B.box(S.mb(), hl(xb + dx, L_BH - 60, 0), (22, 52, 70), pick(R, ["#3e322a", "#463a30"]), yaw_deg=HYAW)
tbox(S.mb(), hl(-420, L_BH - 110, 0), hl(-400, L_BH - 40, 560), 18, 18, pick(R, PAL["wood_pale"]))
B.blob(S.mb(), hl(-420, L_BH - 112, 40), (60, 40, 70), hexc("#a89060"), R, lump=0.2)
B.barrel(S.mb(), hl(330, L_BH - 120, 0), R)

# stones on ropes thrown over the hull against the wind, shuttered hatches along its flank, the stovepipe
for t in (0.3, 0.52, 0.73, 0.9):
    line = [hull_pt(t, j, off=16.0) for j in range(NS + 1)]
    B.tube(S.mb(), line, 9, pick(R, ROPE), sides=4)
    for j, sx in ((0, -1), (NS, 1)):
        p = np.asarray(line[j])
        q = np.asarray(hl(sx * (hull_r(t)[0] + 70), LEN * t, 110))
        B.tube(S.mb(), [p, q], 8, pick(R, ROPE), sides=4)
        B.rock(S.mb(), (q[0], q[1], 0), (130, 110, 120), pick(R, PAL["rock"]), R)
_up = np.array([0.0, 0.0, 1.0])
_along = np.asarray(hl(0, 1, 0)) - np.asarray(hl(0, 0, 0))
for t in (0.36, 0.6, 0.8):
    a, b = np.asarray(hull_pt(t, 11.0, 8.0)), np.asarray(hull_pt(t, 12.4, 8.0))
    nrm = np.cross(b - a, _along)
    nrm /= np.linalg.norm(nrm)
    if nrm[2] < 0:
        nrm = -nrm
    tbox(S.mb(), a, b, 10, 150, hexc("#2a221d"), up=tuple(_along))                         # the hatch, dark
    tbox(S.mb(), b + nrm * 6, b + nrm * 110 + _up * 70, 12, 160, pick(R, BARE), up=tuple(_along))   # its shutter, propped
sp = np.asarray(hull_pt(0.44, 10.0))
B.tube(S.mb(), [sp - (0, 0, 40), sp + (0, 0, 420)], 28, pick(R, PAL["metal"]), sides=7)    # the barracks stovepipe
B.box(S.mb(), (sp[0], sp[1], sp[2] + 420), (90, 90, 24), pick(R, PAL["metal"]))
for k in range(5):
    if k < 4:
        B.blob(S.mb(), (sp[0] + 50 + k * 80, sp[1] + 40 + k * 60, sp[2] + 500 + k * 80), (34 + k * 16, 30 + k * 14, 26 + k * 10),
               pick(R, ["#c2c0ba", "#b8b6b0"]), R, lump=0.12)

# the duty roster on a board at the ribs' foot, a little pent roof over it, one name scratched out
RX, RN = PM.ROSTER
for sx in (-170, 170):
    B.tube(S.mb(), [hl(300 + sx, -60, -20), hl(300 + sx, -60, 700)], 16, pick(R, PAL["wood_dark"]), sides=6)
B.box(S.mb(), (RX, RN, 330), (400, 30, 330), pick(R, PAL["wood"]), yaw_deg=HYAW)
for dl, hz in ((-60, 700), (20, 735)):
    tbox(S.mb(), hl(70, -60 + dl, hz), hl(530, -60 + dl, hz), 60, 14, pick(R, PINK), up=(0.0, 0.0, 1.0))
for k, (px, pz) in enumerate(((-90, 420), (90, 420), (-90, 520), (90, 500))):
    B.box(S.mb(), hl(300 + px, -78, pz), (150, 6, 120 if k != 3 else 140), hexc("#e8e2d2"), yaw_deg=HYAW)
    for ln in range(5):
        B.box(S.mb(), hl(300 + px - 10, -82, pz + 18 + ln * 21), (110 - 18 * (ln % 2), 4, 6), hexc("#5a5048"), yaw_deg=HYAW)
B.box(S.mb(), hl(210, -85, 520 + 18 + 2 * 21), (140, 4, 12), hexc("#2a201c"), yaw_deg=HYAW)  # the scratched-out name
# a bench by the porch's east corner (Sir Konrad's), against the hull
for k in range(1):
    B.box(S.mb(), hl(hull_r(0.12)[0] + 80, 380, 190), (90, 300, 34), pick(R, PAL["wood"]), yaw_deg=HYAW)
    for dl in (-120, 120):
        B.box(S.mb(), hl(hull_r(0.12)[0] + 80, 380 + dl, 0), (70, 24, 190), pick(R, PAL["wood_dark"]), yaw_deg=HYAW)
    B.box(S.mb(), hl(hull_r(0.12)[0] + 80, 290, 224), (40, 40, 30), pick(R, PAL["metal"]), yaw_deg=HYAW)   # his polish tin
    B.box(S.mb(), hl(hull_r(0.12)[0] + 80, 450, 224), (80, 60, 10), hexc("#e4dccc"), yaw_deg=HYAW)        # a rag
# a stone gutter along the hull's flank, under its eave
for l in np.arange(-60.0, LEN - 250.0, 110.0):
    t = max(l, 0.0) / LEN
    gx = hull_r(t)[0] + 75.0
    B.box(S.mb(), hl(gx, l, -12), (70, 104, 18), pick(R, ["#4a4540", "#524c46"]), yaw_deg=HYAW)
    for sx in (-1, 1):
        B.box(S.mb(), hl(gx + sx * 48, l, -10), (26, 104, 30), pick(R, STONE), yaw_deg=HYAW)
# stores past the floor's back-left corner: crates, grain sacks, water butts
for (x, n, s_) in ((-100.0, 1430.0, 150), (30.0, 1450.0, 130), (-40.0, 1440.0, 120), (-20.0, 1580.0, 140)):
    B.crate(S.mb(), (x, n, 0 if s_ != 120 else 150), R, s=s_, yaw=R.uniform(-8, 8))
for (x, n) in ((-120.0, 1600.0),):
    B.barrel(S.mb(), (x, n, 0), R, r=80, h=170)
for (x, n) in ((60.0, 1640.0), (0.0, 1740.0)):
    B.blob(S.mb(), (x, n, 60), (75, 60, 70), pick(R, ["#b8a47c", "#ad9a72"]), R, lump=0.15)

# ==================================================================================================== the STERN CABIN
# broken off the stern in the crash and lying canted at the front-left: rolled toward the shoulder (its walls lean west,
# its west side sunk in the ground), turned a little; built in its own frame (u across its beam, v fore and aft, w up)
CX, CN = PM.CABIN
CW, CD = PM.CABIN_W / 2, PM.CABIN_D / 2
RL, YW = math.radians(PM.CABIN_ROLL), math.radians(PM.CABIN_YAW)
SINK = CW * math.sin(RL)
CH = 700.0                                                        # the walls' height (to the poop deck)
TUMBLE = 70.0                                                     # the sides draw in this much toward the deck


def cab(u, v, w):
    u2 = u * math.cos(RL) - w * math.sin(RL)
    w2 = u * math.sin(RL) + w * math.cos(RL) - SINK
    return (CX + u2 * math.cos(YW) - v * math.sin(YW), CN + u2 * math.sin(YW) + v * math.cos(YW), w2)


def side_u(w, sgn=1, off=0.0):
    """Where the cabin's side (east sgn=1, west -1) stands at height w, ``off`` out from it."""
    return sgn * (CW - TUMBLE * w / CH + off)


def cpanel(mb, corners, col):
    mb.add([cab(*c) for c in corners], col, quads=[(0, 1, 2, 3)])


def cslab(mb, u0, u1, v0, v1, w0, w1, col):
    """A box in the cabin's frame."""
    v = [cab(u, vv, w) for w in (w0, w1) for (u, vv) in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]
    mb.add(v, col, quads=[(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])


def on_side(mb, sgn, v0, v1, w0, w1, d0, d1, col):
    """A slab on a side wall, following its lean: from d0 to d1 out from the wall."""
    pts = [cab(side_u(w, sgn, d), vv, w) for (vv, w, d) in
           ((v0, w0, d0), (v1, w0, d0), (v1, w1, d0), (v0, w1, d0), (v0, w0, d1), (v1, w0, d1), (v1, w1, d1), (v0, w1, d1))]
    mb.add(pts, col, quads=[(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])


cabin = S.mb()
NSTR = 10
for k in range(NSTR):                                             # the sides and the stern face, strake by strake
    w0, w1 = k * CH / NSTR, (k + 1) * CH / NSTR
    col = hexc(TRIM) if k == 8 else pick(R, PINK if R.uniform() < 0.75 else BARE, jitter=0.05)
    for sgn in (-1, 1):
        cpanel(cabin, [(side_u(w0, sgn), -CD, w0), (side_u(w0, sgn), CD, w0), (side_u(w1, sgn), CD, w1),
                       (side_u(w1, sgn), -CD, w1)], col * R.uniform(0.95, 1.04))
    col2 = hexc(TRIM) if k == 3 else pick(R, PINK if R.uniform() < 0.8 else BARE, jitter=0.05)
    cpanel(cabin, [(side_u(w0, -1), -CD, w0), (side_u(w0, 1), -CD, w0), (side_u(w1, 1), -CD, w1), (side_u(w1, -1), -CD, w1)],
           col2)
# the poop deck on top, its planks fore and aft, broken off ragged at the forward edge
for uu in np.arange(-CW + TUMBLE + 30, CW - TUMBLE - 20, 64.0):
    ext = R.uniform(0, 160)
    cslab(cabin, uu - 30, uu + 30, -CD - 20, CD + ext, CH, CH + 22, pick(R, BARE + ["#b49a7c"]))
for uu in np.arange(-CW + 40, CW - 30, 75.0):                     # the side planks' broken ends, forward
    cslab(cabin, uu - 34, uu + 34, CD, CD + R.uniform(20, 170), R.uniform(0, 300), R.uniform(350, CH), pick(R, PINK + BARE))
# the stern windows: five, framed, every pane cracked, the second from the east lit
WIN_W0, WIN_W1 = 300.0, 520.0
for k, uc in enumerate(np.linspace(-360, 360, 5)):
    cslab(cabin, uc - 78, uc + 78, -CD - 14, -CD, WIN_W0 - 18, WIN_W1 + 18, pick(R, RIB))           # the frame
    lit = k == 3
    pane = hexc("#ffc878") if lit else pick(R, ["#5e6e78", "#56666f", "#67767e"])
    cslab(S.mb("glow_soft" if lit else "vc"), uc - 62, uc + 62, -CD - 18, -CD - 14, WIN_W0, WIN_W1, pane)
    cslab(cabin, uc - 5, uc + 5, -CD - 24, -CD - 16, WIN_W0, WIN_W1, pick(R, RIB))                  # the mullion
    cslab(cabin, uc - 62, uc + 62, -CD - 24, -CD - 16, (WIN_W0 + WIN_W1) / 2 - 5, (WIN_W0 + WIN_W1) / 2 + 5, pick(R, RIB))
    for _c in range(2 if not lit else 1):                                                          # the cracks
        u0, u1 = uc + R.uniform(-60, -10), uc + R.uniform(10, 60)
        w0, w1 = R.uniform(WIN_W0 + 10, WIN_W1 - 60), R.uniform(WIN_W0 + 60, WIN_W1 - 10)
        a, b = np.asarray(cab(u0, -CD - 26, w0)), np.asarray(cab(u1, -CD - 26, w1))
        mid = (a + b) / 2 + (0, 0, R.uniform(-30, 30))
        tbox(cabin, a, mid, 12, 4, hexc("#1e1a18"), up=(0.0, 1.0, 0.0))
        tbox(cabin, mid, b, 12, 4, hexc("#1e1a18"), up=(0.0, 1.0, 0.0))
S.point("CabinLamp", cab(140, -CD + 120, 420), colour=(1.0, 0.7, 0.4), power=120.0)
# the transom over the windows: a gilt band, and the name board, broken off after THI (the rest went to the palisade)
cslab(cabin, -CW + 70, CW - 70, -CD - 20, -CD, 560, 600, pick(R, GILT))
cslab(cabin, -CW + 90, 120, -CD - 18, -CD, 615, 690, pick(R, ["#3c4a5a"]))
for k, ch in enumerate("THI"):
    gu = -CW + 150 + k * 60
    for (dx, dz, ww, hh) in GLYPHS[ch]:
        cslab(cabin, gu + dx - ww / 2, gu + dx + ww / 2, -CD - 24, -CD - 18, 618 + dz * 0.8, 618 + (dz + hh) * 0.8, pick(R, GILT))
for k in range(4):                                                 # the name board's splintered end
    cslab(cabin, 120, 120 + R.uniform(15, 60), -CD - 18, -CD, 615 + k * 19, 632 + k * 19, pick(R, ["#3c4a5a", "#b49a7c"]))
cslab(cabin, -CW + 70, CW - 70, -CD - 20, -CD, 255, 285, hexc(TRIM))                              # the trim under the sill
# the taffrail round the deck's edge, broken in places, and the stern lantern bent on its bracket
for (u0, v0, u1, v1) in ((-CW + TUMBLE, -CD, CW - TUMBLE, -CD), (CW - TUMBLE, -CD, CW - TUMBLE, CD * 0.6),
                         (-CW + TUMBLE, -CD, -CW + TUMBLE, CD * 0.6)):
    L = math.hypot(u1 - u0, v1 - v0)
    for s0 in np.arange(0.0, L, 70.0):
        if R.uniform() < 0.15:
            continue
        uu, vv = u0 + (u1 - u0) * s0 / L, v0 + (v1 - v0) * s0 / L
        cslab(cabin, uu - 10, uu + 10, vv - 10, vv + 10, CH + 20, CH + 150, pick(R, PAL["wood_pale"]))
    for f0, f1 in ((0.0, 0.42), (0.58, 1.0)):                                                      # the rail, broken once
        a = cab(u0 + (u1 - u0) * f0, v0 + (v1 - v0) * f0, CH + 160)
        b = cab(u0 + (u1 - u0) * f1, v0 + (v1 - v0) * f1, CH + 160)
        tbox(cabin, a, b, 30, 24, pick(R, PAL["wood"]), up=(0.0, 0.0, 1.0))
lb = np.asarray(cab(CW - TUMBLE - 20, -CD - 20, CH + 100))
B.tube(cabin, [lb, lb + (60, -90, 40), lb + (130, -100, -30)], 10, pick(R, PAL["metal"]), sides=5)  # the bracket, bent
lp = lb + np.array([130.0, -100.0, -150.0])
lp = lp + np.array([0.0, 0.0, 60.0])
B.lathe(cabin, [(20, 0), (34, 18), (34, 70), (20, 82), (5, 105)], tuple(lp), pick(R, PAL["metal"]), segs=8)
B.box(cabin, (lp[0], lp[1], lp[2] + 22), (46, 46, 40), hexc("#8a9aa0"), yaw_deg=20)              # its glass, dull
B.cone(cabin, (lp[0], lp[1], lp[2] + 100), 14, 30, pick(R, GILT), segs=6)
sp = np.asarray(cab(-180, 120, CH + 20))
B.tube(cabin, [sp, sp + (0, 0, 360)], 22, pick(R, PAL["metal"]), sides=6)                         # the captain's stove
B.box(cabin, (sp[0], sp[1], sp[2] + 360), (70, 70, 18), pick(R, PAL["metal"]))
# the door cut into its east side: the dark opening, a frame of fresh timber, the leaf standing open inward, a step
DV = PM.DOOR_V
on_side(cabin, 1, DV - 120, DV + 120, 25, 465, 2, 6, hexc("#2a221d"))
for dv in (-140, 140):
    on_side(cabin, 1, DV + dv - 18, DV + dv + 18, 15, 490, 2, 26, pick(R, PAL["wood_pale"]))
on_side(cabin, 1, DV - 160, DV + 160, 465, 500, 2, 28, pick(R, PAL["wood_pale"]))
on_side(cabin, 1, DV + 100, DV + 118, 30, 450, -150, -2, pick(R, BARE))                            # the leaf, swung in
st = cab(side_u(0, 1, 70), DV, 0)
B.box(S.mb(), (st[0], st[1], -20), (120, 260, 60), pick(R, PAL["wood_pale"]), yaw_deg=math.degrees(YW))
# rubble banked against its sunk west side, and two shores propping it there
for k in range(8):
    p = cab(-CW - 40, -CD + k * 100, 0)
    B.rock(S.mb(), (p[0] - 40, p[1], -10), (R.uniform(140, 220), R.uniform(120, 180), R.uniform(140, 220)),
           pick(R, PAL["rock"]), R)
for vv in (-200.0, 220.0):
    a = np.asarray(cab(side_u(560, -1), vv, 560))
    tbox(S.mb(), a, a + (-420, 0, -560 - a[2] - 10), 50, 50, pick(R, RIB))

# ==================================================================================================== the FORGE
fx0, fz0, fx1, fz1 = PM.FORGE
HEARTH = (1150.0, 1620.0)
B.box(S.mb(), (HEARTH[0], HEARTH[1], -10), (480, 340, 340), pick(R, STONE))                         # the hearth
B.box(S.mb("glow"), (HEARTH[0], HEARTH[1] - 20, 330), (360, 200, 22), hexc("#ff7a30"))             # its fire
for k in range(6):
    B.blob(S.mb("glow_soft"), (HEARTH[0] + R.uniform(-140, 140), HEARTH[1] - 20 + R.uniform(-70, 70), 350),
           (40, 34, 26), hexc("#ff9a40"), R)
S.point("ForgeFire", (HEARTH[0], HEARTH[1] - 120, 520), colour=(1.0, 0.55, 0.25), power=420.0)
# the hood (a frustum of stone) and the chimney, through the lean-to's roof
hb = [(HEARTH[0] - 230, HEARTH[1] - 60), (HEARTH[0] + 230, HEARTH[1] - 60), (HEARTH[0] + 230, HEARTH[1] + 170),
      (HEARTH[0] - 230, HEARTH[1] + 170)]
ht = [(HEARTH[0] - 110, HEARTH[1] + 30), (HEARTH[0] + 110, HEARTH[1] + 30), (HEARTH[0] + 110, HEARTH[1] + 170),
      (HEARTH[0] - 110, HEARTH[1] + 170)]
S.mb().add([(x, n, 600) for x, n in hb] + [(x, n, 900) for x, n in ht], pick(R, STONE),
           quads=[(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (0, 3, 2, 1)])
B.box(S.mb(), (HEARTH[0], HEARTH[1] + 100, 330), (440, 120, 280), pick(R, STONE))
B.box(S.mb(), (HEARTH[0], HEARTH[1] + 100, 880), (220, 140, 640), pick(R, STONE))                  # the chimney
B.box(S.mb(), (HEARTH[0], HEARTH[1] + 100, 1510), (270, 190, 30), pick(R, ["#8a8278"]))
for k in range(6):
    if k < 4:
        B.blob(S.mb(), (HEARTH[0] + 40 + k * 90, HEARTH[1] + 140 + k * 50, 1600 + k * 90), (40 + k * 18, 36 + k * 15, 30 + k * 11),
               pick(R, ["#b4b2ac", "#aaa8a2"]), R, lump=0.12)
# the lean-to: hull planks on four spars, sloping to the front
for (x, n, h) in ((fx0 + 40, fz0 + 40, 720), (fx1 - 50, fz0 + 40, 720), (fx0 + 40, fz1 - 40, 960), (fx1 - 50, fz1 - 40, 960)):
    B.tube(S.mb(), [(x, n, -20), (x, n, h)], 26, pick(R, RIB), sides=6)
for x in np.arange(fx0, fx1 + 1, 74.0):
    if abs(x - HEARTH[0]) < 100:
        continue                                                   # the chimney goes up through here
    tbox(S.mb(), (x, fz0 - 20, 730 + R.uniform(-8, 8)), (x, fz1 + 20, 970), 70, 18,
         pick(R, PINK if R.uniform() < 0.7 else BARE, jitter=0.06), up=(0.0, 0.0, 1.0))
tbox(S.mb(), (fx0, fz0 + 40, 715), (fx1, fz0 + 40, 715), 40, 40, pick(R, RIB))                       # the front beam
# the sign: a board on chains under the front beam, a sword painted on it
B.box(S.mb(), (fx0 + 260, fz0 + 30, 470), (230, 20, 150), pick(R, PINK))
tbox(S.mb(), (fx0 + 180, fz0 + 18, 545), (fx0 + 330, fz0 + 18, 545), 14, 6, pick(R, STEEL), up=(0.0, 1.0, 0.0))
tbox(S.mb(), (fx0 + 330, fz0 + 18, 545), (fx0 + 360, fz0 + 18, 545), 22, 6, pick(R, GILT), up=(0.0, 1.0, 0.0))
for dx in (180, 340):
    B.tube(S.mb(), [(fx0 + dx, fz0 + 30, 620), (fx0 + dx, fz0 + 40, 700)], 4, pick(R, PAL["metal"]), sides=3)
# the anvil on its stump, the quench barrel, the bellows, the coal, the grindstone
B.cylinder(S.mb(), (920.0, 1470.0, -10), 85, 230, pick(R, PAL["bark"]), segs=10)
B.box(S.mb(), (920.0, 1470.0, 220), (200, 80, 90), hexc("#3e3e42"))
tbox(S.mb(), (1060.0, 1470.0, 240), (1130.0, 1470.0, 320), 44, 44, hexc("#3e3e42"))                # the horn
B.barrel(S.mb(), (1500.0, 1460.0, 0), R, r=95, h=190)
B.cylinder(S.mb("water"), (1500.0, 1460.0, 175), 78, 8, pick(R, PAL["water"]), segs=12)
S.mb().add([(820, 1560, 200), (820, 1760, 200), (800, 1760, 330), (800, 1560, 330)], hexc("#4a3426"), quads=[(0, 1, 2, 3)])
B.box(S.mb(), (830.0, 1660.0, 0), (180, 220, 190), pick(R, ["#4a3426", "#563e2e"]))                # the bellows
B.blob(S.mb(), (1440.0, 1760.0, 20), (170, 120, 110), hexc("#2a2826"), R, lump=0.3)               # the coal
B.cylinder(S.mb(), (1590.0, 1560.0, 150), 120, 30, hexc("#8a8478"), segs=14)                      # the grindstone (flat: seen from above)
for dz in (-60, 60):
    B.box(S.mb(), (1590.0, 1560.0 + dz, 0), (30, 30, 170), pick(R, PAL["wood_dark"]))
# the rack of blades and the armour stand at its west side
for dn in (0, 300):
    B.box(S.mb(), (fx0 + 90, 1450.0 + dn, 0), (40, 40, 520), pick(R, PAL["wood_dark"]))
for hz in (200, 480):
    B.box(S.mb(), (fx0 + 90, 1600.0, hz), (40, 340, 34), pick(R, PAL["wood"]))
for k in range(6):
    n = 1480.0 + k * 50
    tbox(S.mb(), (fx0 + 70, n, 20), (fx0 + 110, n + 10, 560), 22, 6, pick(R, STEEL), up=(1.0, 0.0, 0.0))      # a sabre
    B.box(S.mb(), (fx0 + 110, n + 10, 560), (20, 60, 18), pick(R, GILT))                          # its guard
    B.box(S.mb(), (fx0 + 112, n + 10, 578), (16, 16, 80), pick(R, ["#5a3a2c"]))                   # its grip
B.tube(S.mb(), [(fx0 + 120, 1830.0, -10), (fx0 + 120, 1830.0, 560)], 18, pick(R, PAL["wood_dark"]), sides=6)
B.blob(S.mb(), (fx0 + 120, 1830.0, 430), (110, 70, 130), pick(R, STEEL), R, lump=0.08)              # a breastplate
B.box(S.mb(), (fx0 + 120, 1790.0, 210), (170, 14, 230), pick(R, PINK))                             # a faded tabard
B.blob(S.mb(), (fx0 + 120, 1830.0, 600), (70, 70, 60), pick(R, STEEL), R, lump=0.08)               # a helmet on top

# ==================================================================================================== the DRILL SQUARE
# marked out in whitewashed pebbles set flush in the earth (the hunters' airship lands in it in HG_YARD_H), and a walk
# of flagstones from the gate to it, branching west to the barracks porch and the cabin's door
dx0, dn0, dx1, dn1 = PM.DRILL
for (a, b) in (((dx0, dn0), (dx1, dn0)), ((dx1, dn0), (dx1, dn1)), ((dx1, dn1), (dx0, dn1)), ((dx0, dn1), (dx0, dn0))):
    a, b = np.asarray(a), np.asarray(b)
    L = float(np.linalg.norm(b - a))
    yaw = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
    for s0 in np.arange(30.0, L - 20, 105.0):
        p = a + (b - a) * s0 / L
        B.box(S.mb(), (p[0], p[1], -12), (56, 26, 22), pick(R, WHITE, jitter=0.05), yaw_deg=yaw + R.uniform(-6, 6))


def walk(a, b, width=260.0, step=125.0, top=8.0):
    """Flagstones from a to b ((x, n)), laid square to the way, a hand's breadth proud of the earth."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = float(np.linalg.norm(b - a))
    yaw = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
    for s0 in np.arange(step / 2, L, step):
        p = a + (b - a) * s0 / L
        for half in ((-1,) if width < 200 else (-1, 1)):
            off = np.array([-(b - a)[1], (b - a)[0]]) / L * (width / 4) * half * (width >= 200)
            q = p + off + R.uniform(-6, 6, 2)
            B.box(S.mb(), (q[0], q[1], -12), (step - 18, width / (2 if width >= 200 else 1) - 16, top + 12),
                  pick(R, ["#8a837a", "#958d82", "#80796f"], jitter=0.05), yaw_deg=yaw + R.uniform(-4, 4))


walk((0.0, FRONT - 260.0), (0.0, dn0 - 60.0))
walk((-230.0, -1660.0), (PM.ROSTER[0] + 60.0, PM.ROSTER[1] - 400.0), width=150.0, top=6.0)   # to the barracks porch
walk((-670.0, -1240.0), (PM.P.arrivals[2][0][0] + 80.0, PM.P.arrivals[2][0][1]), width=150.0, top=4.0)   # to the cabin

# ==================================================================================================== the EAST STRIP
# whitewashed kerb stones along the yard's front and east side
KZ = FRONT - 50.0
for x in list(np.arange(WEST + 40, -250, 115.0)) + list(np.arange(260, EAST + 60, 115.0)):
    B.box(S.mb(), (x, KZ, -10), (90, 60, 55), pick(R, WHITE, jitter=0.04), yaw_deg=R.uniform(-4, 4))
for sx in (-1, 1):                                                 # the gate stones either side of the way in
    B.rock(S.mb(), (sx * 280, KZ - 20, -10), (150, 120, 110), pick(R, WHITE), R)
KX = EAST + 50.0
for n in np.arange(FRONT - 40, BACK - 20, 115.0):
    B.box(S.mb(), (KX, n, -10), (60, 90, 55), pick(R, WHITE, jitter=0.04), yaw_deg=R.uniform(-4, 4))


# three practice dummies along the east kerb, facing the yard
def dummy(x, n, helm=False, ears=False, lean=(0.0, 0.0), spear=False):
    lx, ln = lean
    top = np.array([x + lx, n + ln, 520.0])
    B.tube(S.mb(), [(x, n, -20), tuple(top)], 18, pick(R, PAL["wood_dark"]), sides=6)
    for k in range(2):                                             # its cross foot
        tbox(S.mb(), (x - 70 * (k == 0), n - 90 * (k == 1), 10), (x + 70 * (k == 0), n + 90 * (k == 1), 10), 30, 30,
             pick(R, PAL["wood"]))
    body = np.array([x, n, 0.0]) + (top - np.array([x, n, 0.0])) * 0.66
    tbox(S.mb(), body - (0, 130, 40), body + (0, 130, -40), 30, 30, pick(R, PAL["wood"]))            # the arms
    B.blob(S.mb(), tuple(body - (0, 0, 40)), (70, 80, 120), pick(R, ["#8f7f62", "#857658"]), R, lump=0.12)   # sacking
    B.blob(S.mb(), tuple(top - (0, 0, 20)), (55, 55, 60), pick(R, ["#9c8a58", "#927f50"]), R, lump=0.2)      # straw head
    if helm:
        B.lathe(S.mb(), [(66, 0), (62, 30), (44, 60), (10, 75)], tuple(top + (0, 0, 0)), pick(R, PAL["metal"]), segs=10)
    if ears:                                                       # tall sacking ears: a Burmecian's
        for s in (-1, 1):
            B.cone(S.mb(), tuple(top + (0, s * 30, 15)), 22, 210, pick(R, ["#857658", "#7c6e52"]), segs=5,
                   tip_offset=(0.0, s * 40))
    if spear:
        tbox(S.mb(), body + (-60, -40, -260), body + (60, 40, 520), 14, 14, pick(R, PAL["wood_pale"]))
        B.cone(S.mb(), tuple(body + (60, 40, 520)), 18, 70, pick(R, STEEL), segs=4)
    return body


for k, n in enumerate((-760.0, -500.0, -240.0)):
    body = dummy(1830.0, n, helm=(k == 1))
    # a red target on its chest, and a faded tabard on the last
    B.cylinder(S.mb(), (body[0] - 72, body[1], body[2] - 60), 34, 4, hexc("#b0483c"), segs=10)
    if k == 2:
        B.box(S.mb(), (body[0] - 60, body[1], body[2] - 150), (12, 120, 170), pick(R, PINK))
# the rack where the spear dummies have been put away: an A-frame, the dummies leaning in it, a tarpaulin over them
RKX, RK0, RK1 = 1870.0, 140.0, 480.0
for n in (RK0, RK1):
    for sx in (-1, 1):
        tbox(S.mb(), (RKX + sx * 80, n, -10), (RKX, n, 560), 30, 30, pick(R, PAL["wood_dark"]))
tbox(S.mb(), (RKX, RK0 - 40, 560), (RKX, RK1 + 40, 560), 32, 32, pick(R, PAL["wood"]))
for n in np.linspace(RK0 + 50, RK1 - 50, 4):
    dummy(RKX - 70.0, n, ears=True, lean=(70.0, 0.0), spear=True)
tarp = []
for k in range(9):
    v = k / 8
    a = -1 + 2 * v
    tarp.append([(RKX + a * 150, n, 610 - 300 * abs(a) ** 1.4 + 20 * math.sin(n / 50.0)) for n in np.linspace(RK0 - 60, RK1 + 60, 7)])
for i in range(8):
    for j in range(6):
        S.mb().add([tarp[i][j], tarp[i + 1][j], tarp[i + 1][j + 1], tarp[i][j + 1]], pick(R, ["#6e7462", "#646a58"]),
                   quads=[(0, 1, 2, 3)])

# the washing lines on the strip nearest the gate: two lines north-south on posts, the wash blown east
WASH = (1840.0, 2090.0)
for x in WASH:
    posts = (-2460.0, -1960.0, -1460.0)
    for n in posts:
        B.tube(S.mb(), [(x, n, -20), (x, n, 600)], 16, pick(R, PAL["wood_dark"]), sides=6)
        tbox(S.mb(), (x - 60, n, 590), (x + 60, n, 590), 20, 20, pick(R, PAL["wood"]))
    for a, b in zip(posts[:-1], posts[1:]):
        line = [(x, a + (b - a) * t, 575 - 70 * math.sin(math.pi * t)) for t in np.linspace(0, 1, 9)]
        B.tube(S.mb(), line, 4, pick(R, ROPE), sides=3)
        for p in line[1:-1]:
            if R.uniform() < 0.2:
                continue
            w = R.uniform(70, 140)
            h = R.uniform(110, 220)
            col = pick(R, PINK + PINK + WHITE + ["#9aa6b0", "#b0483c"])
            tbox(S.mb(), (p[0], p[1], p[2] - 4), (p[0] + 70, p[1], p[2] - h), w, 6, col, up=(1.0, 0.0, 0.0))
for (x, n) in ((1980.0, -1550.0),):                                # a wash basket
    B.lathe(S.mb(), [(80, 0), (95, 90), (95, 100)], (x, n, 0), pick(R, ["#a89060"]), segs=12, close_top=False)

# ==================================================================================================== the TERRACES
# three vegetable terraces climbing the spur's east rim (200, 400, 600), dry-stone retaining walls facing the yard, cross
# walls cutting them into plots against the wind, beds of cabbages, beans on canes and leeks, a windbreak on the crest
for k in range(3):
    lev = TER_STEP * (k + 1)
    x0 = TER_X + k * TER_W
    x1 = x0 + TER_W
    dry_wall(S.mb(), [(x0 + 20, TER_S + 40), (x0 + 20, TER_N)], lev - TER_STEP, courses=4, course_h=50.0, thick=70.0)
    n_s = TER_S
    while x0 + 60 > lip_x(n_s + 60) and n_s < TER_N:              # the lip cuts the upper terraces' south ends
        n_s += 50.0
    xe = min(x1, lip_x(n_s + 40) - 60)
    if xe > x0 + 60:                                               # the terrace's south end, toward the camera
        dry_wall(S.mb(), [(x0, n_s + 20), (xe, n_s + 20)], 0.0, courses=int(lev // 50), course_h=50.0, thick=70.0)
    for cn in (-450.0, 350.0):                                     # cross walls: the plots
        if cn > n_s + 200:
            xe2 = min(x1, lip_x(cn) - 60)
            dry_wall(S.mb(), [(x0 + 40, cn), (xe2, cn)], lev, courses=4, course_h=48.0, thick=60.0)
    # beds: soil strips fore and aft, between the cross walls
    for b, bx in enumerate((x0 + 100, x0 + 210)):
        if bx > lip_x(0.0) - 120:
            continue
        for (m0, m1) in ((n_s + 90, -520.0), (-380.0, 280.0), (420.0, TER_N - 60)):
            if m1 - m0 < 150 or bx > lip_x(m0) - 100:
                continue
            B.box(S.mb(), (bx, (m0 + m1) / 2, lev - 10), (80, m1 - m0, 36), pick(R, SOIL))
            kind = (k + b) % 3
            for n in np.arange(m0 + 40, m1 - 30, 80.0 if kind != 2 else 55.0):
                if kind == 0:
                    B.blob(S.mb(), (bx + R.uniform(-8, 8), n, lev + 50), (38, 38, 28), pick(R, GREEN), R, lump=0.25)
                elif kind == 1:
                    B.tube(S.mb(), [(bx, n, lev + 20), (bx, n, lev + 320)], 5, pick(R, PAL["wood_pale"]), sides=3)
                    B.blob(S.mb(), (bx, n, lev + 190), (26, 26, 100), pick(R, GREEN), R, lump=0.3)
                else:
                    for dx in (-18, 18):
                        B.tube(S.mb(), [(bx + dx, n, lev + 22), (bx + dx * 1.3, n, lev + 130)], 7,
                               pick(R, ["#7a9a5a", "#8aa868"]), sides=3)
# the windbreak along the crest, on the lip, against the wind off the Mist
crest = [(float(lip_x(n)) - 70.0, n) for n in np.arange(-850.0, TER_N + 1, 250.0)]
dry_wall(S.mb(), crest, 3 * TER_STEP, courses=6, course_h=50.0, thick=90.0)
# steps up from the strip onto the first terrace, at its south end
for k in range(4):
    B.box(S.mb(), (TER_X - 195 + k * 55, TER_S + 170, -10), (60, 130, 10 + (k + 1) * 50), pick(R, STONE))

# ==================================================================================================== the WAY NORTH
# two signal-flag poles at the head of the path, the camp's flagpole by the stores, the tower on the spur's tip
SIG = ["#b0483c", "#d8c070", "#e4e0d6", "#3f6a8a", "#c98a86"]
for px in (PM.PATH[0][0] - PM.PATH_HW - 80.0, PM.PATH[0][0] + PM.PATH_HW + 80.0):
    pn = BACK + 150.0
    B.tube(S.mb(), [(px, pn, -20), (px, pn, 1350)], 20, pick(R, PAL["wood_dark"]), sides=6)
    tbox(S.mb(), (px - 160, pn, 1260), (px + 160, pn, 1260), 22, 22, pick(R, PAL["wood"]))
    for k in range(3):
        fz = 1180 - k * 190
        c0, c1 = pick(R, SIG), pick(R, SIG)
        B.box(S.mb(), (px + 70, pn, fz - 110), (110, 6, 110), c0, yaw_deg=R.uniform(-15, 15))
        B.box(S.mb(), (px + 98, pn - 4, fz - 82), (54, 6, 54), c1, yaw_deg=R.uniform(-15, 15))
    B.tube(S.mb(), [(px + 160, pn, 1260), (px + 30, pn, 300), (px, pn, 250)], 3, pick(R, ROPE), sides=3)
FPX, FPN = -60.0, 2050.0
B.tube(S.mb(), [(FPX, FPN, -20), (FPX, FPN, 1650)], 20, pick(R, PAL["wood_dark"]), sides=6)
for j in range(6):
    B.box(S.mb(), (FPX + 60 + j * 90, FPN + 4, 1580 - j * 18), (100, 6, 90 - j * 12), pick(R, PINK), yaw_deg=R.uniform(-8, 8))
# the Signal Tower on the spur's tip: four splayed legs, bracing, a platform, its mirror on a yoke, flags
TXN = PM.TOWER
tz = float(S.ground_at(*TXN))
TOP = tz + 720.0
for sx in (-1, 1):
    for sn in (-1, 1):
        B.tube(S.mb(), [(TXN[0] + sx * 260, TXN[1] + sn * 260, tz - 30), (TXN[0] + sx * 150, TXN[1] + sn * 150, TOP)], 22,
               pick(R, PAL["wood_dark"]), sides=6)
for k in range(3):
    z0, z1 = tz + k * TOP / 3.4, tz + (k + 1) * TOP / 3.4
    for (ax, an, bx, bn) in ((-1, -1, 1, -1), (1, -1, 1, 1)):
        a = (TXN[0] + ax * 230, TXN[1] + an * 230, z0 + 30)
        b = (TXN[0] + bx * 230, TXN[1] + bn * 230, z1 - 30)
        tbox(S.mb(), a, b, 16, 16, pick(R, PAL["wood"]))
B.box(S.mb(), (TXN[0], TXN[1], TOP), (420, 420, 40), pick(R, PAL["wood"]))
for (a, b) in (((-200, -200), (200, -200)), ((200, -200), (200, 200)), ((-200, -200), (-200, 200))):
    tbox(S.mb(), (TXN[0] + a[0], TXN[1] + a[1], TOP + 160), (TXN[0] + b[0], TXN[1] + b[1], TOP + 160), 18, 18,
         pick(R, PAL["wood_pale"]))
for sx in (-1, 1):
    B.box(S.mb(), (TXN[0] + sx * 150, TXN[1], TOP + 30), (24, 24, 300), pick(R, PAL["wood_dark"]))
mc = np.array([TXN[0], TXN[1], TOP + 220])
md = np.array([-0.7, -0.7, 0.15])
md /= np.linalg.norm(md)
mu = np.cross(md, (0, 0, 1.0))
mu /= np.linalg.norm(mu)
mv = np.cross(mu, md)
prism(S.mb(), [(140 * math.cos(a), 140 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 18, endpoint=False)], mc, mu, mv,
      md, -20, 0, pick(R, PAL["wood_dark"]))
prism(S.mb("vc_gloss"), [(118 * math.cos(a), 118 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 18, endpoint=False)], mc,
      mu, mv, md, 0, 6, hexc("#d8dce0"))                           # the mirror
B.tube(S.mb(), [(TXN[0] + 170, TXN[1] + 170, TOP), (TXN[0] + 170, TXN[1] + 170, TOP + 540)], 12, pick(R, PAL["wood_dark"]), sides=5)
for k in range(4):
    B.box(S.mb(), (TXN[0] + 230, TXN[1] + 172, TOP + 490 - k * 100), (100, 6, 80), pick(R, SIG), yaw_deg=R.uniform(-15, 15))
B.box(S.mb(), (TXN[0] - 40, TXN[1] + 120, TOP + 40), (180, 140, 200), pick(R, PINK))                 # the lookout's chest


# ==================================================================================================== rocks, plants, pines
def waxy(pos, size):
    x, n, z = pos
    for j in range(int(R.integers(3, 6))):
        a = R.uniform(0, 2 * math.pi)
        rr = size * R.uniform(0.35, 0.7)
        B.blob(S.mb(), (x + math.cos(a) * size * 0.5, n + math.sin(a) * size * 0.5, z + rr * 0.3), (rr, rr, rr * 0.55),
               pick(R, WAXY), R, lump=0.2)


for (x, n) in S.scatter(60, (-3300, -2600, -1500, 4000), min_dist=60, max_dist=900, spacing=170):
    if terrain(np.array(x), np.array(n))[1] != 1:
        continue
    z = S.ground_at(x, n)
    if z > 1600:
        continue
    waxy((x, n, z), R.uniform(45, 85))
for (x, n) in S.scatter(40, (2200, -3000, 5000, 6000), min_dist=150, max_dist=1800, spacing=220):    # on the faces' ledges
    z = S.ground_at(x, n)
    if terrain(np.array(x), np.array(n))[1] != 0 or not -1600 < z < -300:
        continue
    waxy((x, n, z), R.uniform(55, 95))
for (x, n) in S.scatter(26, (-1500, 2000, 2400, 6200), min_dist=250, spacing=380):                     # the spur's back
    if terrain(np.array(x), np.array(n))[1] != 2:
        continue
    if abs(x - 350.0 - 0.012 * (n - 1100.0)) < 260 or (abs(x - TXN[0]) < 500 and abs(n - TXN[1]) < 500):
        continue
    if R.uniform() < 0.5:
        waxy(S.on_ground(x, n), R.uniform(50, 80))
    else:
        r = R.uniform(70, 130)
        B.rock(S.mb(), S.on_ground(x, n), (r, r * 0.9, r * 0.7), pick(R, PAL["rock"]), R)
for (x, n) in ((-2250.0, -2300.0), (-2450.0, -1800.0), (-1900.0, -200.0), (2300.0, -2200.0), (1750.0, 1250.0)):
    if S.dist_at(x, n) > 60:
        waxy(S.on_ground(x, n), R.uniform(50, 80))
for (x, n) in S.scatter(26, (-4500, -2000, -1800, 6000), min_dist=500, max_dist=3200, spacing=480):
    if terrain(np.array(x), np.array(n))[1] != 1:
        continue
    z = S.ground_at(x, n)
    if not 500 < z < 2800:
        continue
    B.pine((S.mb(), S.mb()), (x, n, z), R.uniform(420, 650), R.uniform(110, 170), R)

S.sun(direction=(0.55, 0.30, -0.78), energy=7.0, colour=(1.0, 0.92, 0.82), sky="#b7c3cb", sky_strength=0.7)
S.render()

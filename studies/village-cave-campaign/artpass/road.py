"""HM_ROAD (31605) -- the Old Road, the ART PASS: the blockout's room rebuilt by the Vivi's-house render route.

    blender -b --factory-startup -P studies/village-cave-campaign/artpass/road.py -- --tag art [--spp 160]
            [--res 100] [--haze 1] [--grass 1.0] [--save_blend 0]

Same camera (out/road/cam.json, checked against the engine to under a game pixel before it renders), same ground
plan (plans/road.py: the walkable floor, the doors, every spot), the same three front pieces at the same places (the
broken cart 10, the two huge trees 11, the signpost 12). Only the picture changes. Writes out/road/render_<tag>.npz;
``finish.py --room road`` turns it into the room's art.

This room is the hinge between the village and the Thornwood. It is the gate's road carried on (packed brown earth,
two ruts, a grassy crown) across an open meadow in the village's late sun, and at the back it is already the trail's
forest: the same grey-green giants, ferns and brambles, the same haze lit only where the sun comes through the
canopy, so the road goes in between the two huge trees toward shafts of light in the dark.

What changed from the blockout (scenes/road.py), and why:
  - every surface is made of its parts (blades, stalks, flowers, boards, spokes, bark, leaves), with the Vivi
    study's materials, so the picture reads as a place, not a massing model;
  - the meadow is grass in blades with seed heads, drifts of wildflowers thickest toward the gate end, lichened
    boulders sunk in it; the trodden patch at the bend is worn grass and bare earth;
  - the cart is a two-wheeled cart that lost its left wheel and sat back on its tail, the shafts up in the air,
    the load spilled out behind it; the lost wheel lies in the grass. The raised shafts are what a walker on the
    road's west edge passes behind;
  - the signpost has two arrow boards (the wood, the village), a little thatched hat of the village's kind and a
    cairn at its foot;
  - the two huge trees are the Thornwood's giants with buttress roots (turned away from the road), moss, lichen
    and ivy, joined by a bough over the road hung with moss: the way in;
  - the tree line is a mantle of brambles, ferns, foxgloves and young trees in front of the giants; behind it the
    wood lies under a canopy the camera never sees, lit by a cool fill and, through a few gaps, by the sun, which
    shows as shafts in a thin haze (as on the trail). ``--haze 0`` turns the haze off (THE PASSES RENDER: render
    the scene again with ``--tag passes --haze 0 --spp 4`` and finish with ``--passes passes``: Cycles writes the
    index and depth passes from one sample, and a ray that scattered in the haze first leaves a hole);
  - the split-rail fences are silver-grey pasture fences; the one along the upper road is broken where the
    Shepherd's flock got out; the blockout's fence stub cut by the bottom edge is gone.
THE FOLLOW-UP PASS (Fable 5.2), on the same camera, plan and front pieces: the Shepherd's fold in the east meadow
(empty, its hurdle open, hay, a trough, wool on the rails) and the track his flock trod from it to the Thornwood; two
dark way lanterns (one on the signpost's west side, in piece 12; one on a post at the wood's mouth); the wildflowers in
drifts of one kind each; the canopy's shade begins EDGE_BACK behind the tree line, so the sun strikes the wood's face
and the two giants' lower trunks; and the gate's pine belt, behind the camera and never seen, throws its shade across
the bottom of the picture (PINES).
THE GRADE sits between the village's and the trail's (the mood rooms are two Evil Forest rooms and one of Black Mage
Village), its lights pulled toward the band's light edge (this is the bright room between two dark ones): finish with
``--passes passes --warm 0.0 --warm-gain 1.2 --green-gain 0.95 --value-pos 0.35,0.4,0.5,0.7,0.85,0.9,0.9 --clarity 0.4
--stroke-clarity 0.08 --soften 1.0``. The warmth comes from the render's own light, a warm sun on the meadow and a teal
fill in the wood.
The land (height function, the road's course, the tree line) is the blockout's, copied from scenes/road.py; keep
the two in step. Nothing in the plan moved.
"""
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "blockout"))
import bl_block as BB  # noqa: E402  -- the Stage: this room's camera, plan raster and render

sys.path.insert(0, str(HERE))
import lib as A  # noqa: E402

B = A.load_vivi("bl_lib")
hexc, pick = B.hexc, B.pick
PL = BB.PL

ARGS = {"haze": 1.0, "grass": 1.0}
_argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for i in range(0, len(_argv) - 1, 2):
    k = _argv[i].lstrip("-")
    if k in ARGS:
        ARGS[k] = float(_argv[i + 1])

S = BB.Stage("road")
RNG = np.random.default_rng(31605)
K = S.room.plan()                          # the plan module: ROAD, ROAD_HW, CART, SIGN, TREE_W/E, TREES_Z
TZ = K.TREES_Z
ROAD_HW = K.ROAD_HW
# the road's whole course (scenes/road.py's): past both ends of the walkmesh, south off the bottom edge, north into the wood
ROAD = PL.smooth_path([(60, -4200), (40, -3200)] + K.ROAD[1:] + [(330, 2200), (240, 3000), (320, 4400), (200, 6000),
                                                                  (330, 8000)], 10)
SUN = B.unit(np.array([0.48, 0.42, -0.77]))      # the way sunlight travels: from behind-left of the camera (the village's)
CANOPY_UP = 2600.0                               # the wood's canopy: above the frame everywhere it matters, never seen
PIECE = {name: pid for pid, (name, _foot) in S.plan.pieces.items()}     # cart 10, trees 11, signpost 12
PROJECT, HIDES = A.occluder(S)
# the follow-up pass: the Shepherd's fold in the east meadow (empty, its hurdle open) and the track his flock trod from it
# to the Thornwood; how far behind the tree line the canopy's shade begins (the sun strikes the wood's face)
FOLD = (1000.0, -560.0)
FOLD_R = (430.0, 390.0)
FOLD_GAP = 200.0                                 # the way in faces the road (degrees counter-clockwise from east)
SHEEP = PL.smooth_path([(590, -690), (480, -640), (500, -300), (640, 120), (1000, 620), (1280, 1000), (1400, 1420)], 8)
EDGE_BACK = 320.0


def fold_in(x, n, grow=0.0):
    """1 inside the fold's fence (an ellipse), 0 outside, a soft edge 60 wide; vectorised."""
    q = np.hypot((np.asarray(x, float) - FOLD[0]) / (FOLD_R[0] + grow), (np.asarray(n, float) - FOLD[1]) / (FOLD_R[1] + grow))
    return np.clip((1.0 - q) * FOLD_R[1] / 60.0, 0, 1)


def sheep_dist(x, n):
    d = np.full(np.shape(x), 1e9)
    for i in range(len(SHEEP) - 1):
        d = np.minimum(d, PL._point_seg_dist(x, n, SHEEP[i], SHEEP[i + 1]))
    return d

MBS = {}


def mb(mat, piece=0):
    return MBS.setdefault((mat, piece), B.MB())


# --------------------------------------------------------------------------- the land (scenes/road.py's)
NPZ = S.npz
X0, Z0, CELL = float(NPZ["x0"]), float(NPZ["z0"]), float(NPZ["cell"])
DIST = NPZ["dist"]


def dist_at(x, n):
    """Distance from the walkable floor (0 on it), vectorised."""
    H, W = DIST.shape
    i = np.clip(((np.asarray(n, float) - Z0) / CELL).astype(int), 0, H - 1)
    j = np.clip(((np.asarray(x, float) - X0) / CELL).astype(int), 0, W - 1)
    return DIST[i, j]


def road_dist(x, n):
    d = np.full(np.shape(x), 1e9)
    for i in range(len(ROAD) - 1):
        d = np.minimum(d, PL._point_seg_dist(x, n, ROAD[i], ROAD[i + 1]))
    return d


def forest_edge(x):
    """The tree line's n at each x: it comes forward a little at the sides, so the wood frames the meadow."""
    return TZ + 120 - 380 * np.clip((np.abs(x - 280) - 1400) / 1800.0, 0, 1) + 70 * np.sin(np.asarray(x, float) / 430.0)


def height(d, x, n):
    """The blockout's land, unchanged: flat on the walk, the meadow rolling gently off it, the wood floor a little higher."""
    roll = 45 * np.sin(x / 520.0 + 0.7) * np.cos(n / 610.0) + 30 * np.sin((x + n) / 330.0)
    bank = np.clip((d - 60) / 1100.0, 0, 1) ** 1.3 * 160
    wood = np.clip((n - forest_edge(x)) / 500.0, 0, 1) * 90
    return np.where(d < 60, 0.0, bank + wood + roll * np.clip((d - 90) / 350, 0, 1))


GSTEP = 40.0
GXS = np.arange(-6400, 6401, GSTEP)
GNS = np.arange(-3800, 10001, GSTEP)
DIRT = ["#86684f", "#6e5a46"]                     # the gate's road: packed brown earth
TRACK = ["#7a664c", "#685842"]                    # the trail's: the same earth in the wood, darker


def build_ground():
    Xg, Ng = np.meshgrid(GXS, GNS)
    D = dist_at(Xg, Ng)
    Hh = height(D, Xg, Ng)
    RD = road_dist(Xg, Ng)
    FE = forest_edge(Xg)
    mott = B.fbm(Xg / 260.0 + 11, Ng / 260.0 + 3, 3, 61)[..., None]
    # the meadow's soil under the grass, with bare patches
    soil = hexc("#4c5830") * (1 - mott) + hexc("#5a6034") * mott
    bare = np.clip((B.fbm(Xg / 330.0 + 30, Ng / 330.0, 3, 8) - 0.6) * 5, 0, 1)[..., None]
    soil = soil * (1 - bare * 0.6) + hexc("#6a5840") * (bare * 0.6)
    # the road: packed earth, two ruts, a grassy crown, the verges grassing over
    on_road = np.clip(1 - (RD - (ROAD_HW - 25)) / 50.0, 0, 1)
    dirt = hexc(DIRT[0]) * (1 - mott) + hexc(DIRT[1]) * mott
    rut = np.clip(1 - np.abs(RD - 92.0) / 26.0, 0, 1)[..., None]
    dirt = dirt * (1 - 0.3 * rut) + hexc("#4e3e32") * (0.12 * rut)
    crown = np.clip(1 - RD / 44.0, 0, 1)[..., None]
    dirt = dirt * (1 - 0.55 * crown) + hexc("#5a6234") * (0.55 * crown)
    verge = np.clip((RD - 150.0) / 80.0, 0, 1)[..., None] * (0.5 + 0.5 * mott)
    dirt = dirt * (1 - 0.5 * verge) + soil * (0.5 * verge)
    # the trodden patch at the bend (walkable, off the road): worn grass and bare earth
    walk = np.clip(1 - (D - 5.0) / 50.0, 0, 1)
    patch = walk * (1 - on_road)
    bare2 = np.clip((B.fbm(Xg / 170.0 + 13, Ng / 170.0 + 4, 3, 44) - 0.5) * 4, 0, 1)[..., None]
    worn = hexc("#4e5230") * (1 - bare2) + hexc("#6e5a44") * bare2
    worn = worn * (1 - mott * 0.4) + hexc("#6e5c42") * (mott * 0.4)
    # the wood's floor: leaf litter over moss, darker deep in; the road goes on as the trail's track
    wood = np.clip((Ng - FE + 40.0) / 260.0, 0, 1)[..., None]
    fl = np.array([hexc(c) for c in A.FOREST_FLOOR])
    m2 = B.fbm(Xg / 380.0 + 2, Ng / 380.0 + 5, 3, 7)[..., None]
    floor = fl[0] * (1 - m2) + fl[3] * m2
    moss = np.clip((B.fbm(Xg / 520.0 + 9, Ng / 520.0 + 1, 3, 12) - 0.55) * 4, 0, 1)[..., None]
    floor = floor * (1 - moss * 0.6) + hexc(A.MOSS[0]) * (moss * 0.6)
    track = hexc(TRACK[0]) * (1 - m2 * 0.5) + hexc(TRACK[1]) * (m2 * 0.5)
    dirt = dirt * (1 - wood) + track * wood
    soil = soil * (1 - wood) + floor * wood
    r = on_road[..., None]
    col = soil * (1 - r) + dirt * r
    p = patch[..., None]
    col = col * (1 - p) + worn * p
    # the fold's floor, trodden bare by the flock, and the track they left by: worn grass, the earth showing
    fold = fold_in(Xg, Ng, -25.0)
    trod = np.clip(1 - (sheep_dist(Xg, Ng) - 30.0) / 70.0, 0, 1) * (1 - wood[..., 0]) * (1 - on_road) * (0.65 + 0.3 * mott[..., 0])
    earth = hexc("#74604a") * (1 - bare2) + hexc("#5e5236") * bare2
    f = np.maximum(fold * (0.75 + 0.25 * bare2[..., 0]), trod)[..., None]
    col = col * (1 - f) + earth * f
    col = col * (1 - 0.45 * np.clip((Ng - 2500.0) / 6000.0, 0, 1))[..., None]
    v = np.stack([Xg, Ng, Hh], -1).reshape(-1, 3)
    W, Hn = len(GXS), len(GNS)
    idx = np.arange(W * Hn).reshape(Hn, W)
    q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
    mask = np.clip(on_road + 0.55 * patch + 0.6 * fold, 0, 1)
    mb("soil").add(v, col.reshape(-1, 3), quads=q, uv=np.stack([mask.ravel(), np.zeros(mask.size)], -1), smooth=True)
    S.ground_sampler = (GXS, GNS, Hh)


def gh(x, n):
    """The ground's height (bilinear on the ground mesh), vectorised."""
    _xs, _ns, Z = S.ground_sampler
    x, n = np.asarray(x, float), np.asarray(n, float)
    fx = np.clip((x - GXS[0]) / GSTEP, 0, len(GXS) - 1.001)
    fn = np.clip((n - GNS[0]) / GSTEP, 0, len(GNS) - 1.001)
    i, j = fn.astype(int), fx.astype(int)
    u, w = fx - j, fn - i
    return Z[i, j] * (1 - u) * (1 - w) + Z[i, j + 1] * u * (1 - w) + Z[i + 1, j] * (1 - u) * w + Z[i + 1, j + 1] * u * w


def g1(x, n):
    return float(gh(x, n))


def along_road(k, lo, hi, spread, rng):
    """k points along the road between n=lo and n=hi, scattered across it by ``spread`` (an (offset, ...) sampler)."""
    t = rng.uniform(0, 1, k)
    i = np.clip((t * (len(ROAD) - 1)).astype(int), 0, len(ROAD) - 2)
    f = t * (len(ROAD) - 1) - i
    c = ROAD[i] * (1 - f[:, None]) + ROAD[i + 1] * f[:, None]
    tg = ROAD[i + 1] - ROAD[i]
    tg = tg / np.maximum(np.linalg.norm(tg, axis=1, keepdims=True), 1e-6)
    nrm = np.stack([-tg[:, 1], tg[:, 0]], -1)
    c = c + nrm * spread(len(c))[:, None]
    ok = (c[:, 1] > lo) & (c[:, 1] < hi)
    return c[ok]


# --------------------------------------------------------------------------- the road itself
def build_road():
    # grass on the crown, in short tufts
    c = along_road(5200, -3000, 2600, lambda m: RNG.normal(0, 9, m), RNG)
    c = c[B.fbm(c[:, 0] / 140.0 + 7, c[:, 1] / 140.0 + 2, 2, 17) > 0.42]
    T = len(c)
    per = 4
    ang = RNG.uniform(0, 2 * math.pi, (T, per))
    bx = (c[:, 0:1] + np.cos(ang) * RNG.uniform(0, 8, (T, per))).ravel()
    bn = (c[:, 1:2] + np.sin(ang) * RNG.uniform(0, 8, (T, per))).ravel()
    lean = np.stack([np.cos(ang).ravel(), np.sin(ang).ravel(), np.zeros(T * per)], -1) * RNG.uniform(0.3, 1.0, (T * per, 1))
    deep = np.repeat(np.clip((c[:, 1] - TZ) / 600.0, 0, 1), per)
    B.blades(mb("grass"), np.stack([bx, bn, gh(bx, bn)], -1), lean, RNG.uniform(18, 46, T * per) * (1 - 0.5 * deep),
             RNG.uniform(7, 11, T * per), np.repeat(pick(RNG, A.GRASS[:6] + ["#6f7a3c", "#7e8448"], T, 0.14), per, axis=0), RNG)
    # the verges: the meadow creeping in at both edges, short where the walk is
    c = along_road(2600, -3000, 1500, lambda m: RNG.choice([-1, 1], m) * RNG.uniform(196, 234, m), RNG)
    T = len(c)
    per = 6
    ang = RNG.uniform(0, 2 * math.pi, (T, per))
    bx = (c[:, 0:1] + np.cos(ang) * RNG.uniform(0, 18, (T, per))).ravel()
    bn = (c[:, 1:2] + np.sin(ang) * RNG.uniform(0, 18, (T, per))).ravel()
    lean = np.stack([np.cos(ang).ravel(), np.sin(ang).ravel(), np.zeros(T * per)], -1) * RNG.uniform(0.3, 1.1, (T * per, 1))
    B.blades(mb("grass"), np.stack([bx, bn, gh(bx, bn)], -1), lean, RNG.uniform(20, 55, T * per), RNG.uniform(7, 12, T * per),
             np.repeat(pick(RNG, A.GRASS + ["#6f7a3c", "#7e8448", "#8a8a4a"], T, 0.14), per, axis=0), RNG)
    # grit and pebbles, more in the ruts; a few bigger stones
    c = along_road(1900, -3000, 2600, lambda m: RNG.uniform(-200, 200, m), RNG)
    kk = len(c)
    r = np.stack([RNG.uniform(5, 14, kk), RNG.uniform(4, 11, kk), RNG.uniform(3, 6, kk)], -1)
    big = RNG.uniform(0, 1, kk) < 0.03
    r[big] *= 2.0
    B.blobs(mb("stone"), np.stack([c[:, 0], c[:, 1], gh(c[:, 0], c[:, 1]) + 2], -1), r,
            pick(RNG, ["#8a7a66", "#7a6c5a", "#968670", "#6a6052", "#a08e78"], kk, 0.1), RNG, lump=0.25, rings=4, segs=6)
    # twigs and old leaves blown onto it, more toward the wood
    c = along_road(1400, -3000, 2600, lambda m: RNG.uniform(-210, 210, m), RNG)
    c = c[RNG.uniform(0, 1, len(c)) < 0.08 + 0.92 * np.clip((c[:, 1] + 200) / 1600.0, 0, 1)]
    kk = len(c)
    yaw = RNG.uniform(0, math.pi, kk)
    Ld = np.stack([np.cos(yaw), np.sin(yaw), RNG.uniform(-0.02, 0.06, kk)], -1)
    B.planks(mb("wood"), np.stack([c[:, 0], c[:, 1], gh(c[:, 0], c[:, 1]) + 4], -1), Ld, np.cross(A.UP, Ld), RNG.uniform(20, 70, kk),
             RNG.uniform(5, 11, kk), 4, pick(RNG, ["#6a5240", "#5a4636", "#7a5e48", "#4e4032"], kk, 0.12),
             taper=RNG.uniform(0.3, 1.0, kk), rng=RNG)
    c = along_road(1500, -1200, 2600, lambda m: RNG.uniform(-220, 220, m), RNG)
    c = c[RNG.uniform(0, 1, len(c)) < np.clip((c[:, 1] + 600) / 1800.0, 0.05, 1)]
    kk = len(c)
    yaw = RNG.uniform(0, 2 * math.pi, kk)
    B.leaves(mb("leaf"), np.stack([c[:, 0], c[:, 1], gh(c[:, 0], c[:, 1]) + 5], -1),
             np.stack([np.cos(yaw), np.sin(yaw), np.zeros(kk)], -1), np.broadcast_to(A.UP, (kk, 3)) + RNG.normal(0, 0.25, (kk, 3)),
             RNG.uniform(30, 56, kk), RNG.uniform(16, 28, kk),
             pick(RNG, ["#8a7a3c", "#7a6a34", "#6a5a30", "#9a8040", "#5a5a2e"], kk, 0.12), fold=0.1)
    # the trodden patch at the bend: grass worn short and sparse
    k = 14000
    x, n = RNG.uniform(-1250, -350, k), RNG.uniform(-1100, 0, k)
    d = dist_at(x, n)
    ok = (d < 1) & (road_dist(x, n) > ROAD_HW - 10) & (B.fbm(x / 170.0 + 13, n / 170.0 + 4, 3, 44) < 0.6)
    x, n = x[ok], n[ok]
    T = len(x)
    per = 5
    ang = RNG.uniform(0, 2 * math.pi, (T, per))
    bx = (x[:, None] + np.cos(ang) * RNG.uniform(0, 14, (T, per))).ravel()
    bn = (n[:, None] + np.sin(ang) * RNG.uniform(0, 14, (T, per))).ravel()
    lean = np.stack([np.cos(ang).ravel(), np.sin(ang).ravel(), np.zeros(T * per)], -1) * RNG.uniform(0.4, 1.3, (T * per, 1))
    B.blades(mb("grass"), np.stack([bx, bn, gh(bx, bn)], -1), lean, RNG.uniform(16, 60, T * per), RNG.uniform(7, 12, T * per),
             np.repeat(pick(RNG, A.GRASS + ["#7a7e44", "#8a8448"], T, 0.14), per, axis=0), RNG)
    # on it: clover heads, little plantain rosettes, pebbles
    k = 2400
    x, n = RNG.uniform(-1250, -350, k), RNG.uniform(-1100, 0, k)
    ok = (dist_at(x, n) < 1) & (road_dist(x, n) > ROAD_HW + 10)
    x, n = x[ok], n[ok]
    sel = RNG.uniform(0, 1, len(x)) < 0.45
    B.blossom(mb("leaf"), RNG, np.stack([x[sel], n[sel], gh(x[sel], n[sel]) + RNG.uniform(14, 30, int(sel.sum()))], -1), 6.0,
              ["#ece6dc", "#e8dcd8"], per=2)
    sel = ~sel & (RNG.uniform(0, 1, len(x)) < 0.4)
    for (px, pn) in zip(x[sel], n[sel]):
        m = int(RNG.integers(4, 7))
        a = np.linspace(0, 2 * math.pi, m, endpoint=False) + RNG.uniform(0, 6)
        ax_ = np.stack([np.cos(a), np.sin(a), np.full(m, 0.15)], -1)
        B.leaves(mb("leaf"), np.broadcast_to((px, pn, g1(px, pn) + 3), (m, 3)), ax_, np.broadcast_to(A.UP, (m, 3)),
                 RNG.uniform(40, 64, m), RNG.uniform(20, 30, m), pick(RNG, A.GRASS[:5] + ["#4a5a30"], m, 0.1), fold=0.1)
    sel = RNG.uniform(0, 1, len(x)) < 0.35
    kk = int(sel.sum())
    B.blobs(mb("stone"), np.stack([x[sel], n[sel], gh(x[sel], n[sel]) + 2], -1),
            np.stack([RNG.uniform(6, 15, kk), RNG.uniform(5, 12, kk), RNG.uniform(3, 6, kk)], -1),
            pick(RNG, ["#8a7a66", "#7a6c5a", "#968670", "#6a6052"], kk, 0.1), RNG, lump=0.25, rings=4, segs=6)


# --------------------------------------------------------------------------- the broken cart (front piece 10)
AXLE = (-740.0, -2210.0)      # where the axle stands: the cart group sits round the piece's foot (plans/road.py CART)
YAW = 64.0                    # the way its shafts point in plan (degrees counter-clockwise from east): up and toward the road
WHEEL_R = 145.0


def cart_frame(pitch, roll):
    yaw = math.radians(YAW)
    return A.rot("Z", yaw) @ A.rot("Y", -math.radians(pitch)) @ A.rot("X", -math.radians(roll))


def build_cart():
    """A two-wheeled cart that lost its left wheel and sat back onto its tail: the shafts up in the air, the tailboard
    hanging open, the load spilled out behind it. The pitch is solved so that the bed's tail rests on the ground."""
    pid = PIECE["cart"]
    ax, an = AXLE
    g = g1(ax, an)
    roll = 6.0
    bed = (-250.0, 240.0, 125.0, 40.0)                       # tail x, front x, half width, floor z (local, above the axle)

    def origin_z(R):
        return g + WHEEL_R - (R @ np.array([0.0, -175.0, 0.0]))[2]

    lo, hi = 10.0, 60.0                                     # the pitch at which the tail's lowest corner meets the grass
    for _ in range(30):
        p = (lo + hi) / 2
        R = cart_frame(p, roll)
        z = origin_z(R) + min((R @ np.array([bed[0], y, bed[3] - 12]))[2] for y in (-bed[2], bed[2]))
        lo, hi = (p, hi) if z > g - 18 else (lo, p)
    R = cart_frame(lo, roll)
    fr = A.Xf(R, (ax, an, origin_z(R)))
    print(f"the cart sits back at {lo:.1f} deg; its shaft tips are {fr.p((760, 0, 20))[2] - g:.0f} up")
    w = mb("wood", pid)
    tx, fx_, hw, fz = bed
    plank_c = A.WOOD_PLANK + ["#8a6a52", "#7a5a44"]
    # the floor: boards along the bed over two bearers
    nb = 6
    for j in range(nb):
        y = -hw + (j + 0.5) * 2 * hw / nb
        B.planks(w, fr.p((tx, y, fz)), fr.d((1, 0, 0)), fr.d((0, 1, 0)), fx_ - tx + RNG.uniform(-8, 6), 2 * hw / nb * 0.94, 16,
                 A.pick_one(B, RNG, plank_c, 0.1), rng=RNG)
    for y in (-hw * 0.6, hw * 0.6):
        B.planks(w, fr.p((tx + 10, y, fz - 22)), fr.d((1, 0, 0)), fr.d((0, 1, 0)), fx_ - tx - 20, 46, 28,
                 A.pick_one(B, RNG, A.WOOD_DARK, 0.08), rng=RNG)
    # the sides: two boards each, held by stakes; the front board
    for sgn in (-1, 1):
        for k, (z0, hgt) in enumerate(((fz + 8, 62), (fz + 72, 58))):
            B.planks(w, fr.p((tx - 6, sgn * (hw + 6), z0 + hgt / 2)), fr.d((1, 0, 0)), fr.d((0, 0, 1)),
                     fx_ - tx + 12 + RNG.uniform(-6, 6),
                     hgt * 0.94, 16, A.pick_one(B, RNG, plank_c, 0.1), rng=RNG)
        for x in np.linspace(tx + 30, fx_ - 30, 4):
            B.tube(w, [fr.p((x, sgn * (hw + 18), fz - 30)), fr.p((x, sgn * (hw + 18), fz + 150))], 11,
                   A.pick_one(B, RNG, A.WOOD_DARK, 0.08), sides=5, rng=RNG)
    for k, z0 in enumerate((fz + 8, fz + 72)):
        B.planks(w, fr.p((fx_ + 4, -hw - 10, z0 + 30)), fr.d((0, 1, 0)), fr.d((0, 0, 1)), 2 * hw + 20, 56, 16,
                 A.pick_one(B, RNG, plank_c, 0.1), rng=RNG)
    # the tailboard hangs open from its hinge at the floor's tail, down onto the grass
    B.planks(w, fr.p((tx - 4, 0, fz - 6)), fr.d(A.unit_rows(np.array([-0.4, 0.0, -1.0]))), fr.d((0, 1, 0)), 118, 2 * hw - 10, 16,
             A.pick_one(B, RNG, plank_c, 0.1), rng=RNG)
    # the axle, the right wheel still on it; the left end rests on a stone where its wheel came off
    B.tube(w, [fr.p((0, -190, 0)), fr.p((0, 170, 0))], 17, hexc("#4a3a30"), sides=8, rng=RNG)
    A.cart_wheel(B, mb, RNG, fr.p((0, -172, 0)), fr.d((0, 1, 0)), WHEEL_R, piece=pid)
    stub = fr.p((0, 160, 0))
    B.blobs(mb("stone", pid), [(stub[0], stub[1], (stub[2] + g) / 2 - 18)], (70, 60, max(25.0, (stub[2] - g) / 2 + 10)),
            A.pick_one(B, RNG, A.STONE_GREY, 0.06), RNG, lump=0.22)
    # the shafts, up in the air, a little apart at the bed and closer at their tips; a ring at each end
    for sgn in (-1, 1):
        pts = [fr.p((tx + 60, sgn * 82, fz - 26)), fr.p((fx_, sgn * 80, fz - 24)), fr.p((560, sgn * 70, fz - 14)),
               fr.p((780, sgn * 62, fz - 2))]
        B.tube(w, B.smooth_path(np.array(pts), 3), np.linspace(17, 12, 10), A.pick_one(B, RNG, ["#7a5a42", "#6e5040", "#84624a"], 0.06),
               sides=7, rng=RNG)
        tip = fr.p((768, sgn * 62, fz - 2))
        B.tube(mb("metal", pid), [tip + fr.d((0, 0, -16)), tip + fr.d((0, 0, 16))], 15, hexc("#3a383c"), sides=8, cap=False, rng=RNG)
    B.tube(w, [fr.p((610, -66, fz - 8)), fr.p((610, 0, fz - 4)), fr.p((610, 66, fz - 8))], 11, hexc("#6e5040"), sides=6, rng=RNG)
    # the load spilled out of the back: sacks (one split, its grain in a fan), two crates, turnips
    back = np.array([-math.cos(math.radians(YAW)), -math.sin(math.radians(YAW))])
    side = np.array([-back[1], back[0]])
    base = np.array([ax, an]) + back * 230
    for (db, ds, sz, col) in ((0, 30, (84, 64, 40), "#c2ab7e"), (60, -110, (76, 60, 36), "#b59c70"),
                              (150, 60, (66, 54, 30), "#a89066")):
        p = base + back * db + side * ds
        B.blobs(mb("cloth", pid), [(p[0], p[1], g1(*p) + sz[2] * 0.7)], sz, hexc(col), RNG, lump=0.14)
        B.rope(mb("wood", pid), [(p[0] - 20, p[1] - 30, g1(*p) + sz[2] * 1.2), (p[0], p[1] - 40, g1(*p) + sz[2] * 1.25),
                                  (p[0] + 20, p[1] - 30, g1(*p) + sz[2] * 1.2)], 4, hexc(A.ROPE), rng=RNG)
    k = 160
    fan = base + back * RNG.uniform(60, 260, k)[:, None] + side[None, :] * RNG.normal(0, 70, k)[:, None]
    B.blobs(mb("cloth", pid), np.stack([fan[:, 0], fan[:, 1], gh(fan[:, 0], fan[:, 1]) + 3], -1), (11, 9, 5),
            pick(RNG, ["#d8c288", "#e2cc94", "#c8b078"], k, 0.06), RNG, lump=0.2, rings=3, segs=5)
    c1 = base + side * 170 + back * 10
    A.crate(B, mb, RNG, (c1[0], c1[1], g1(*c1) - 6), 112.0, yaw=0.5, piece=pid)
    c2 = base + side * 60 + back * 120
    A.crate(B, mb, RNG, (c2[0], c2[1], g1(*c2) - 10), 92.0, yaw=-0.3, piece=pid)
    k = 9
    tp = base + back * RNG.uniform(-20, 220, k)[:, None] + side[None, :] * RNG.uniform(-200, 120, k)[:, None]
    B.blobs(mb("cap", pid), np.stack([tp[:, 0], tp[:, 1], gh(tp[:, 0], tp[:, 1]) + 16], -1), (20, 20, 18),
            pick(RNG, ["#c8b4c8", "#a85a8a", "#e2d6c8"], k, 0.08), RNG, lump=0.1, rings=4, segs=6)
    # the lost wheel, flat in the grass to the cart's left, two spokes gone
    lw = np.array([ax, an]) + np.array([-math.sin(math.radians(YAW)), math.cos(math.radians(YAW))]) * 240 + back * 60
    A.cart_wheel(B, mb, RNG, (lw[0], lw[1], g1(*lw) + 24), (0.12, -0.08, 1.0), WHEEL_R, piece=pid, broken=2)
    return fr


# --------------------------------------------------------------------------- the signpost (front piece 12)
def build_signpost():
    pid = PIECE["signpost"]
    sx, sn = K.SIGN
    g = g1(sx, sn)
    w = mb("wood", pid)
    top = 600.0
    B.tube(w, [(sx, sn, g - 40), (sx + 4, sn + 2, g + top * 0.5), (sx + 8, sn + 3, g + top)], [27, 25, 23],
           A.pick_one(B, RNG, ["#6e5e4e", "#665646", "#76665a"], 0.05), sides=5, rng=RNG, smooth=False)
    # two arrow boards, both pointing east over the patch and the road (the wood high, the village low). Neither may
    # reach south of the post: a board's tip nearer the camera than the post's foot would be drawn under a reader
    for (yaw, up, ln, col) in ((16.0, 470.0, 330.0, "#b8987a"), (-3.0, 345.0, 300.0, "#a88a6e")):
        a = math.radians(yaw)
        d = np.array([math.cos(a), math.sin(a), 0.0])
        nrm = np.array([math.sin(a), -math.cos(a), 0.0])          # the face toward the camera's side
        p0 = np.array([sx, sn, g + up]) - d * 30
        c = hexc(col)
        B.planks(w, p0, d, A.UP, ln * 0.82, 82, 20, c * RNG.uniform(0.92, 1.05), rng=RNG)
        B.planks(w, p0 + d * ln * 0.82, d, A.UP, ln * 0.2, 82, 20, c * RNG.uniform(0.92, 1.05), taper=0.06, rng=RNG)
        for _ in range(int(RNG.integers(4, 7))):                  # the carved letters, dark in the board's face
            f = RNG.uniform(0.15, 0.78)
            B.planks(w, p0 + d * ln * f + nrm * 11 + A.UP * RNG.uniform(-14, 14), d, A.UP, RNG.uniform(16, 34), 8, 4, hexc("#3e2e24"),
                     rng=RNG)
        B.blobs(mb("metal", pid), [p0 + d * 30 + nrm * 12], (8, 8, 8), hexc("#3a3a40"), RNG, lump=0.05, rings=3, segs=5)
    # a little thatched hat of the village's kind on top
    s = 0.065
    hf = A.Xf(A.rot("Z", math.radians(-70.0)) @ A.rot("Y", math.radians(-4.0)), (sx + 8, sn + 3, g + top - 8))
    crown = [(0, 0, 60), (12, -8, 380), (40, -30, 640), (110, -50, 800), (210, -40, 860), (280, -20, 800)]
    A.hat(B, mb, RNG, hf, s, crown, [520, 370, 240, 140, 70, 20], piece=pid, brim=880.0, brim_inner=430.0, droop=0.32,
          band=False, fringe_front=0.3)
    # the way lantern, dark: an iron bracket on the post's west side (away from the reader and the walk), a lantern on it
    lr = np.random.default_rng(316051)
    B.tube(mb("metal", pid), B.smooth_path(np.array([(sx + 4, sn + 2, g + 520.0), (sx - 80, sn + 2, g + 575.0),
                                                     (sx - 170, sn + 2, g + 560.0)]), 4), 8, hexc("#2c2c30"), sides=5, rng=lr)
    B.tube(mb("metal", pid), [(sx + 2, sn + 2, g + 430.0), (sx - 95, sn + 2, g + 566.0)], 5, hexc("#2c2c30"), sides=4, rng=lr)
    A.dark_lantern(B, mb, lr, (sx - 168, sn + 2, g + 558.0), chain=34.0, scale=1.0, piece=pid)
    # a cairn at its foot (in the plate: it is low), and the grass grown up round it
    for (dx, dn, r) in ((-110, 40, 70), (-30, 60, 60), (-70, 100, 55), (-50, -40, 46), (-130, -20, 40)):
        B.blobs(mb("stone"), [(sx + dx, sn + dn, g + r * 0.5)], (r, r * 0.85, r * 0.7), A.pick_one(B, RNG, A.STONE_GREY, 0.08), RNG,
                lump=0.22)


# --------------------------------------------------------------------------- the two huge trees (front piece 11)
def exit_height(x, n, cap=6000.0):
    h = 1200.0
    while h < cap:
        _c, row, dep = PROJECT(x, n, h)
        if dep < 400 or row < -60:
            return h + 300
        h += 200
    return cap


def build_great_trees():
    pid = PIECE["trees"]
    (wx, wn), (ex, en) = K.TREE_W, K.TREE_E
    # their roots turn away from the road (west for the west tree, east for the east one), moss on the north
    # (their feet spread less than the wood's: the road passes close, and a foot on the walk is drawn under a walker)
    A.giant_trunk(B, mb, RNG, (wx, wn, g1(wx, wn)), 120.0, exit_height(wx, wn), piece=pid, roots=5,
                  root_arc=(math.radians(95), math.radians(265)), lichen=60, ivy=True, flare=0.6)
    A.giant_trunk(B, mb, RNG, (ex, en, g1(ex, en)), 128.0, exit_height(ex, en), piece=pid, roots=5,
                  root_arc=(math.radians(-85), math.radians(85)), lichen=70, ivy=True, flare=0.6)
    col = A.pick_one(B, RNG, A.TRUNK, 0.05)
    # a limb from each over the road, rising and crossing: the way in is a gap under them, hung with moss
    for (a, mid, b, r0) in (((wx + 60, wn - 20, 1180), (170, TZ - 120, 1500), (460, TZ - 70, 1790), 66.0),
                            ((ex - 70, en - 20, 1240), (390, TZ - 110, 1560), (90, TZ - 40, 1830), 72.0)):
        path = B.smooth_path(np.array([a, mid, b]), 8)
        B.tube(mb("bark", pid), path, np.linspace(r0, 16, len(path)), col * RNG.uniform(0.92, 1.05), sides=10, rng=RNG)
        for k in range(6):                                        # moss along its top, beards hanging under it
            p = path[int(len(path) * (0.12 + 0.13 * k))]
            B.blobs(mb("moss", pid), [p + A.UP * r0 * 0.55], (80, 55, 22), A.pick_one(B, RNG, A.MOSS), RNG, lump=0.3)
            for _ in range(int(RNG.integers(2, 5))):
                q = p + RNG.normal(0, 30, 3) * np.array([1.0, 0.5, 0.3]) - A.UP * r0 * 0.6
                ln = RNG.uniform(90, 240)
                B.tube(mb("moss", pid), [q, q - A.UP * ln * 0.5 + RNG.normal(0, 8, 3), q - A.UP * ln], [8, 5, 1.5], hexc("#6a7a48"),
                       sides=4, cap=False, rng=RNG)
    for (x, n, up, s) in ((wx - 260, wn - 80, 1700, 300), (ex + 300, en - 90, 1760, 330), (280, TZ + 60, 1880, 260),
                          (wx + 120, wn - 150, 1820, 240), (ex - 160, en - 120, 1850, 250)):
        B.leaf_cloud(mb("leaf_dark", pid), RNG, (x, n, up), (s * 1.2, s * 0.8, s * 0.55), int(s * 1.1), RNG.uniform(58, 76),
                     A.LEAF_DARK + ["#3a6a3a"], droop=0.5)
    return [(wx, wn, 300.0), (ex, en, 330.0)]


# --------------------------------------------------------------------------- the Thornwood
TRUNKS = []


def clear_of_trunks(x, n, gap):
    return all(math.hypot(x - a, n - b) > gap + r for a, b, r in TRUNKS)


def build_wood():
    rng = np.random.default_rng(3160)
    # the old giants: clustered, with clearings (a density field), sizes from young to enormous; the road's mouth open
    cand = [(rng.uniform(-5200, 5200), rng.uniform(1200, 9400)) for _ in range(5000)]
    for (x, n) in cand:
        if len(TRUNKS) > 190:
            break
        fe = float(forest_edge(x))
        if n < fe + rng.uniform(-40, 260):
            continue
        dens = B.fbm(x / 1400.0 + 3, n / 1400.0 + 8, 3, 5)
        if rng.uniform() > np.clip((dens - 0.3) * 2.2, 0.08, 1):
            continue
        if road_dist(np.array([x]), np.array([n]))[0] < (360 if n < TZ + 1400 else 230):
            continue
        r = rng.uniform(70, 170) if rng.uniform() < 0.6 else rng.uniform(170, 300)
        if n > 5000:
            r *= 1.15
        if not clear_of_trunks(x, n, r + rng.uniform(90, 300)):
            continue
        if HIDES(x, n, r * 1.3):
            continue
        TRUNKS.append((x, n, r))
        A.giant_trunk(B, mb, rng, (x, n, g1(x, n)), r, exit_height(x, n), roots=int(rng.integers(2, 5)),
                      ivy=rng.uniform() < 0.3 and n < 4000, lichen=int(30 if n < 2600 else 0))
    print(f"the wood: {len(TRUNKS)} trunks")
    # a few that lean, and two fallen
    for (x, n, lx, ln_) in ((-2300, 2600, 500, 300), (1900, 3400, -420, 260), (-800, 4300, 380, -200), (2700, 2100, -300, 400)):
        if not clear_of_trunks(x, n, 200) or HIDES(x, n, 200):
            continue
        z = g1(x, n)
        col = A.pick_one(B, rng, A.TRUNK, 0.06)
        top = exit_height(x, n)
        path = B.smooth_path(np.array([(x, n, z - 40), (x + lx * 0.25, n + ln_ * 0.25, z + top * 0.4), (x + lx, n + ln_, z + top)]), 5)
        B.tube(mb("bark"), path, np.linspace(170, 110, len(path)), col, sides=12, rng=rng)
        TRUNKS.append((x, n, 170))
    for (a, b) in (((-1700, 1900), (-700, 2350)), ((1300, 2900), (2300, 2600))):
        log = B.smooth_path(np.array([(a[0], a[1], 0.0), ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 40, 0.0), (b[0], b[1], 0.0)]), 6)
        log[:, 2] = gh(log[:, 0], log[:, 1]) + 95
        B.tube(mb("bark"), log, np.linspace(120, 90, len(log)), A.pick_one(B, rng, A.BARK_OLD, 0.06), sides=12, rng=rng)
        B.blobs(mb("moss"), log[1:-1] + (0, 0, 80), (150, 90, 30), pick(rng, A.MOSS, len(log) - 2, 0.08), rng, lump=0.3)
        for _ in range(5):
            p = log[int(rng.integers(1, len(log) - 1))] + np.array([0, -110, rng.uniform(-20, 50)])
            B.blobs(mb("cap"), [p], (50, 34, 10), A.pick_one(B, rng, ["#c8a070", "#b88a5a", "#d8b888"]), rng, lump=0.15)
    # low boughs with leaves along the tree line and inside it: the top of the picture is a ceiling of dark leaves
    for (x, n, r) in TRUNKS:
        if n > 4200 or rng.uniform() < 0.35:
            continue
        up = rng.uniform(1100, 1900) if n < 2400 else rng.uniform(1000, 1700)
        if HIDES(x, n, 520, top=up + 400, up=up - 400):
            continue
        for k in range(int(rng.integers(1, 3))):
            a = rng.uniform(0, 2 * math.pi)
            tip = np.array([x + math.cos(a) * (r * 1.6 + 420), n + math.sin(a) * (r * 1.6 + 420), up + k * 220])
            B.tube(mb("bark"), [(x, n, up - 200), (x + math.cos(a) * r * 2, n + math.sin(a) * r * 2, up), tip],
                   [r * 0.3, r * 0.18, r * 0.06], A.pick_one(B, rng, A.TRUNK), sides=7, rng=rng)
            sz = rng.uniform(260, 420)
            B.leaf_cloud(mb("leaf_dark"), rng, tip, (sz, sz * 0.85, sz * 0.5), int(sz * 1.0), rng.uniform(58, 78),
                         A.LEAF_DARK + ["#3a6a3a"], droop=0.45)
    # young trees in the mantle and the understory, so the edge is not a wall of equal columns
    for (x, n) in S.scatter(40, (-3600, TZ, 3600, TZ + 1800), min_dist=330, spacing=280):
        fe = float(forest_edge(x))
        if n < fe + 250 or not clear_of_trunks(x, n, 90) or road_dist(np.array([x]), np.array([n]))[0] < 380:
            continue
        h = rng.uniform(900, 1500)
        if HIDES(x, n, 260, top=h):
            continue
        A.tree(B, mb, rng, (x, n, g1(x, n) - 10), rng.uniform(26, 46), h, spread=0.5, clouds=2, leaf=A.LEAF_DARK,
               leaf2=A.LEAF_DARK, leaf_scale=0.6)
        TRUNKS.append((x, n, 40))
    # the far wall of the wood
    bd = B.MB()
    bd.add([(-12000, 9700, -200), (12000, 9700, -200), (12000, 9700, 6000), (-12000, 9700, 6000)], (1, 1, 1), quads=[(0, 1, 2, 3)])
    bd.build("backdrop", mat_backdrop_dark(), shadow=False)


def build_edge():
    """The Thornwood's edge: brambles (it is named for them), ferns, foxgloves, moss and stones; leaf litter inside."""
    rng = np.random.default_rng(3161)
    for (x, n) in S.scatter(60, (-3600, TZ - 700, 3800, TZ + 700), min_dist=170, spacing=230):
        fe = float(forest_edge(x))
        if abs(n - fe) > 330 or road_dist(np.array([x]), np.array([n]))[0] < 300 or not clear_of_trunks(x, n, 60):
            continue
        sz = rng.uniform(170, 290)
        if HIDES(x, n, sz, top=sz * 1.1):
            continue
        A.bramble(B, mb, rng, (x, n, g1(x, n)), sz, canes=int(rng.integers(12, 18)))
        if rng.uniform() < 0.35:                                   # a tuft of the lost flock's wool caught on the thorns
            B.blobs(mb("cloth"), [(x + rng.uniform(-80, 80), n - 60, g1(x, n) + sz * 0.6)], (14, 10, 10), hexc("#ece6da"), rng,
                    lump=0.3, rings=3, segs=5)
    for (x, n) in S.scatter(220, (-4200, TZ - 500, 4200, 5200), min_dist=140, spacing=150):
        if n < float(forest_edge(x)) - 260 or road_dist(np.array([x]), np.array([n]))[0] < 260 or not clear_of_trunks(x, n, 30):
            continue
        s = rng.uniform(150, 250)
        if HIDES(x, n, 140, top=s * 0.8):
            s = 120.0
        A.fern(B, mb, rng, (x, n, g1(x, n)), s, fronds=int(rng.integers(6, 10)))
    for (x, n) in S.scatter(26, (-3400, TZ - 500, 3600, TZ + 500), min_dist=180, spacing=200):  # foxgloves, in the light
        fe = float(forest_edge(x))
        if abs(n - fe + 120) > 260 or road_dist(np.array([x]), np.array([n]))[0] < 280:
            continue
        g = g1(x, n)
        for _ in range(int(rng.integers(1, 4))):
            px, pn = x + rng.normal(0, 40), n + rng.normal(0, 30)
            h = rng.uniform(190, 280)
            if HIDES(px, pn, 40, top=h):
                continue
            B.tube(mb("leaf"), [(px, pn, g), (px + rng.normal(0, 6), pn, g + h)], [5, 3], hexc("#4a6a34"), sides=4, cap=False, rng=rng)
            t = np.linspace(0.45, 0.95, 9)
            bells = np.stack([px + rng.normal(0, 7, 9), pn - 8 + rng.normal(0, 4, 9), g + h * t], -1)
            B.blobs(mb("leaf"), bells, (13, 11, 16), pick(rng, ["#c8649a", "#d47aaa", "#b8588c", "#e092bc"], 9, 0.06), rng, lump=0.15,
                    rings=4, segs=6)
            B.leaves(mb("leaf"), np.broadcast_to((px, pn, g + 8), (5, 3)),
                     A.unit_rows(rng.normal(0, 1, (5, 3)) * (1, 1, 0.2) + (0, 0, 0.3)), np.broadcast_to(A.UP, (5, 3)),
                     rng.uniform(70, 110, 5), rng.uniform(30, 44, 5), pick(rng, A.FERN, 5, 0.08))
    for _ in range(60):                                             # mossy stones on the wood floor
        x, n = rng.uniform(-3600, 3600), rng.uniform(TZ - 100, 5000)
        if n < float(forest_edge(x)) or road_dist(np.array([x]), np.array([n]))[0] < 260 or not clear_of_trunks(x, n, 40):
            continue
        sz = rng.uniform(140, 300)
        if HIDES(x, n, sz / 2, top=sz * 0.6):
            continue
        z = g1(x, n)
        B.blobs(mb("stone"), [(x, n, z + sz * 0.2)], (sz * 0.55, sz * 0.45, sz * 0.4),
                A.pick_one(B, rng, ["#5e5e52", "#56584a", "#6a685a"]), rng, lump=0.22)
        B.blobs(mb("moss"), [(x, n, z + sz * 0.5)], (sz * 0.42, sz * 0.36, sz * 0.12), A.pick_one(B, rng, A.MOSS), rng, lump=0.3)
    k = 6000                                                         # leaf litter on the wood floor, the track included
    x, n = rng.uniform(-4200, 4200, k), rng.uniform(TZ - 200, 5200, k)
    ok = n > forest_edge(x) - 60
    on = road_dist(x, n) < 220
    ok &= ~on | (rng.uniform(size=k) < 0.3)
    x, n = x[ok], n[ok]
    yaw = rng.uniform(0, 2 * math.pi, len(x))
    B.leaves(mb("leaf"), np.stack([x, n, gh(x, n) + 5], -1), np.stack([np.cos(yaw), np.sin(yaw), np.zeros(len(x))], -1),
             np.broadcast_to(A.UP, (len(x), 3)) + rng.normal(0, 0.25, (len(x), 3)), rng.uniform(30, 58, len(x)),
             rng.uniform(18, 30, len(x)),
             pick(rng, ["#5a5636", "#525030", "#625c3c", "#4a4a2c", "#4a4e2e", "#5e5838"], len(x), 0.12), fold=0.1)
    # hawthorn bushes in blossom along the margin, off the road's line of sight
    for (x, n) in S.scatter(16, (-3200, TZ - 900, 3400, TZ - 150), min_dist=400, spacing=420):
        fe = float(forest_edge(x))
        if n > fe - 80 or n < fe - 700:
            continue
        s = rng.uniform(130, 200)
        if HIDES(x, n, s * 1.3, top=s * 1.3):
            continue
        B.leaf_cloud(mb("leaf"), rng, (x, n, g1(x, n) + s * 0.55), (s * 1.35, s * 1.1, s * 0.75), int(s * 1.1), 52,
                     A.LEAF_DARK[:3] + A.LEAF[:3], flower=(int(s * 0.2), 7, ["#e8e2d6", "#ece6e6", "#e0d0d8"]))


# --------------------------------------------------------------------------- the meadow
STRAW = ["#8e845a", "#9a8e60", "#847a52", "#a09264"]                 # dry stalks
FLOWERS = (["#f2ece0", "#f6f2ea"], ["#f0cc44", "#e8b830"], ["#d886b8", "#c870a6"], ["#7a8ad8", "#6878c8"], ["#b070c0", "#9a5aaa"])


def build_meadow():
    def keep(x, n):
        ok = dist_at(x, n) > 18
        ok &= n < forest_edge(x) - 40
        ok &= np.hypot(x - K.SIGN[0], n - K.SIGN[1]) > 70
        ok &= fold_in(x, n, -10.0) < 0.5
        return ok

    def tall(x, n):
        t = np.clip((dist_at(x, n) - 30) / 380.0, 0.45, 1.0) * (0.6 + 0.4 * np.clip((np.asarray(n) + 2700.0) / 1600.0, 0, 1))
        return t * np.clip(sheep_dist(x, n) / 170.0, 0.28, 1.0) * (1 - 0.5 * fold_in(x, n, 110.0))
    A.grass(B, mb, RNG, (-3600, -3300, 3800, TZ + 300), keep, gh, density=1.5 * ARGS["grass"], tall=tall, weeds=0.35)
    # seed heads: straw stalks standing out of the grass, away from the walk
    k = 9000
    x, n = RNG.uniform(-3200, 3400, k), RNG.uniform(-3200, TZ + 100, k)
    d = dist_at(x, n)
    ok = keep(x, n) & (d > 140) & (B.fbm(x / 420.0 + 21, n / 420.0 + 4, 3, 31) > 0.45) & (sheep_dist(x, n) > 110)
    ok &= fold_in(x, n, 90.0) < 0.5
    x, n, d = x[ok], n[ok], d[ok]
    T = len(x)
    h = RNG.uniform(100, 190, T) * np.clip((d - 100) / 500.0, 0.55, 1.0)
    lean = np.stack([RNG.normal(0.25, 0.25, T), RNG.normal(0.1, 0.25, T), np.zeros(T)], -1)
    B.blades(mb("grass"), np.stack([x, n, gh(x, n)], -1), lean, h, RNG.uniform(4, 6, T), pick(RNG, STRAW, T, 0.1), RNG)
    head = np.stack([x + lean[:, 0] * h * 0.6, n + lean[:, 1] * h * 0.6, gh(x, n) + h * 0.93], -1)
    B.blobs(mb("grass"), head, (5, 5, 13), pick(RNG, ["#a8986a", "#9a8a5e", "#b0a072", "#8e8256"], T, 0.08), RNG,
            lump=0.2, rings=3, segs=5)
    # wildflowers in drifts, thickest toward the gate end (the bottom of the picture)
    k = 18000
    x, n = RNG.uniform(-3000, 3200, k), RNG.uniform(-3200, TZ, k)
    near = np.clip((-n + 600) / 2600.0, 0.15, 1.0)
    drift = B.fbm(x / 300.0 + 40, n / 300.0, 2, 33)
    ok = keep(x, n) & (drift > 0.5) & (RNG.uniform(0, 1, k) < near) & (sheep_dist(x, n) > 90)
    x, n = x[ok], n[ok]
    kind = RNG.choice(len(FLOWERS), len(x), p=[0.34, 0.3, 0.16, 0.1, 0.1])
    # each drift is mostly ONE kind (a broad field picks it), so a drift reads as a drift and not as confetti
    field = B.fbm(x / 640.0 + 71, n / 640.0 + 9, 2, 57)
    dom = np.digitize(field, np.quantile(field, [0.36, 0.66, 0.82, 0.91]))
    own = RNG.uniform(0, 1, len(x)) < 0.82
    kind = np.where(own, dom, kind)
    for i, cols in enumerate(FLOWERS):
        sel = kind == i
        hs = RNG.uniform(40, 100, int(sel.sum())) * tall(x[sel], n[sel])
        B.blossom(mb("leaf"), RNG, np.stack([x[sel], n[sel], gh(x[sel], n[sel]) + hs], -1), 6.0 if i != 0 else 7.0, cols, per=2)
    # boulders out in the meadow (scenes/road.py's), lichened, sunk in the grass
    for (x, n, s) in ((150, -850, 380), (330, -480, 200), (900, 150, 330), (1130, -1300, 260),
                      (-1650, 650, 260), (620, -2600, 180), (-1100, 900, 200)):
        if HIDES(x, n, s * 0.6, top=s * 0.8):
            print(f"boulder at ({x}, {n}) would stand in front of the walk; left out")
            continue
        A.boulder(B, mb, RNG, (x, n, g1(x, n)), (s * 0.62, s * 0.5, s * 0.42), lichen=int(s / 14),
                  colours=["#4e4a42", "#55504a", "#4a4640", "#58534a", "#4c4e42"], moss=0.8)
    # the pasture fences (scenes/road.py's lines): the upper one broken where the flock got out
    A.rail_fence(B, mb, RNG, [(460, -3000), (430, -2150), (200, -1560), (-170, -1000)], gh, missing={(1, 1)})
    A.rail_fence(B, mb, RNG, [(-1250, 80), (-830, 230), (-450, 660), (-170, 1060)], gh, dropped={(1, 0)}, missing={(1, 1)})


# --------------------------------------------------------------------------- the Shepherd's fold, the way lantern
def build_fold():
    """The Shepherd's fold in the east meadow: a ring of the pasture's split rails round ground trodden bare, its hurdle
    standing open toward the road, a board trough, a heap of hay, wool on the rails. Empty: the flock is gone, and the
    grass is trodden in a line from the way in round to the Thornwood (SHEEP)."""
    rng = np.random.default_rng(316052)
    cx, cn = FOLD
    ang = np.radians(np.linspace(FOLD_GAP + 24, FOLD_GAP + 336, 10))
    rr = 1 + rng.uniform(-0.05, 0.05, len(ang))
    pts = [(cx + math.cos(a) * FOLD_R[0] * r, cn + math.sin(a) * FOLD_R[1] * r) for a, r in zip(ang, rr)]
    for (x, n) in pts:
        if HIDES(x, n, 60, top=320):
            print(f"the fold's post at ({x:.0f}, {n:.0f}) would stand in front of the walk")
    A.rail_fence(B, mb, rng, pts, gh, dropped={(6, 1)})
    # the hurdle, swung open and outward from the south post of the way in
    hx, hn = pts[0]
    out = np.array([math.cos(math.radians(FOLD_GAP - 22)), math.sin(math.radians(FOLD_GAP - 22)), 0.0])
    w = mb("wood")
    g = g1(hx, hn)
    L = 330.0
    for f in (0.06, 0.5, 0.97):
        q = np.array([hx, hn, g]) + out * L * f
        B.tube(w, [q + (0, 0, -10), q + (rng.normal(0, 6), rng.normal(0, 6), 245)], [15, 13], A.pick_one(B, rng, A.RAIL, 0.08), sides=4,
               rng=rng, smooth=False)
    for hz in (45.0, 100.0, 155.0, 212.0):
        a_, b_ = np.array([hx, hn, g + hz]) + out * 6, np.array([hx, hn, g + hz + rng.uniform(-8, 8)]) + out * (L + 6)
        B.tube(w, [a_, (a_ + b_) / 2, b_], [11, 12, 10], A.pick_one(B, rng, A.RAIL, 0.1), sides=5, rng=rng, squash=0.6)
    B.tube(w, [np.array([hx, hn, g + 40]) + out * 16, np.array([hx, hn, g + 215]) + out * (L * 0.96)], 10,
           A.pick_one(B, rng, A.RAIL, 0.1), sides=5, rng=rng, squash=0.6)
    # the trough, of boards, a little water left in it
    A.trough(B, mb, rng, (cx + 150, cn + 150), (330.0, 120.0, 86.0), gh, yaw_deg=18.0, mat="wood", water=0.45,
             colours=A.WOOD_GREY + ["#8a7a66"])
    # a heap of hay against the north rails
    hc = np.array([cx - 120, cn + 250])
    k = 2600
    a, r_ = rng.uniform(0, 2 * math.pi, k), 150 * np.sqrt(rng.uniform(0, 1, k))
    bx, bn = hc[0] + np.cos(a) * r_ * 1.25, hc[1] + np.sin(a) * r_ * 0.8
    up = 95 * (1 - (r_ / 150) ** 2)
    lean = np.stack([np.cos(a), np.sin(a), np.zeros(k)], -1) * rng.uniform(0.5, 1.6, (k, 1))
    B.blobs(mb("cloth"), [(hc[0], hc[1], g1(*hc) + 30)], (165, 105, 70), hexc("#a8935c"), rng, lump=0.12)
    B.blades(mb("grass"), np.stack([bx, bn, gh(bx, bn) + up], -1), lean, rng.uniform(40, 90, k), rng.uniform(5, 8, k),
             pick(rng, ["#c8b272", "#b8a060", "#d4be80", "#a8925a", "#bca868"], k, 0.08), rng)
    # what grass is left inside: short, in patches, thicker along the rails
    k = 16000
    a, r_ = rng.uniform(0, 2 * math.pi, k), np.sqrt(rng.uniform(0, 1, k))
    x, n = cx + np.cos(a) * r_ * FOLD_R[0], cn + np.sin(a) * r_ * FOLD_R[1]
    ok = (B.fbm(x / 150.0 + 3, n / 150.0 + 17, 3, 23) + 0.45 * r_ ** 3) > 0.62
    x, n = x[ok], n[ok]
    T, per = len(x), 4
    a = rng.uniform(0, 2 * math.pi, (T, per))
    bx = (x[:, None] + np.cos(a) * rng.uniform(0, 14, (T, per))).ravel()
    bn = (n[:, None] + np.sin(a) * rng.uniform(0, 14, (T, per))).ravel()
    lean = np.stack([np.cos(a).ravel(), np.sin(a).ravel(), np.zeros(T * per)], -1) * rng.uniform(0.4, 1.3, (T * per, 1))
    B.blades(mb("grass"), np.stack([bx, bn, gh(bx, bn)], -1), lean, rng.uniform(14, 44, T * per), rng.uniform(7, 11, T * per),
             np.repeat(pick(rng, A.GRASS + ["#7a7e44", "#8a8448"], T, 0.14), per, axis=0), rng)
    # wool: tufts caught on the rails, and along the way the flock went
    wl = [(x + rng.normal(0, 20), n + rng.normal(0, 20), g1(x, n) + rng.uniform(90, 230)) for (x, n) in pts[1:-1:2]]
    for i in rng.choice(len(SHEEP) - 4, 7, replace=False) + 2:
        sx_, sn_ = SHEEP[i] + rng.normal(0, 45, 2)
        wl.append((sx_, sn_, g1(sx_, sn_) + rng.uniform(16, 40)))
    B.blobs(mb("cloth"), wl, (22, 17, 15), hexc("#ece6da"), rng, lump=0.3, rings=3, segs=5)


def build_waymark():
    """The way lantern at the Thornwood's mouth, dark like every lantern since the stone went: a bent post west of the
    road under the west giant, its arm toward the road (the trail's two are its fellows)."""
    rng = np.random.default_rng(316053)
    foot = (-300.0, 1120.0)
    for h in (300.0, 700.0):
        if HIDES(foot[0] + 150, foot[1], 70, top=h + 60, up=max(0.0, h - 330)) or HIDES(foot[0], foot[1], 40, top=700):
            print(f"the way lantern at {foot} would stand in front of the walk")
    g = g1(*foot)                                    # a hewn post, weathered grey like the rails, an iron arm, the lantern
    top = np.array([foot[0] + 10, foot[1], g + 700.0])
    B.tube(mb("wood"), [(foot[0], foot[1], g - 30), (foot[0] + 4, foot[1], g + 350), top], [24, 21, 17],
           A.pick_one(B, rng, ["#7a7064", "#70685c", "#837868"], 0.05), sides=5, rng=rng, smooth=False)
    B.lathe(mb("wood"), [(22, 0), (15, 16), (2, 30)], tuple(top - (0, 0, 2)), hexc("#857a6a"), segs=5, smooth=False)
    tip = top + np.array([165.0, -22.0, -60.0])
    B.tube(mb("metal"), B.smooth_path(np.array([top - (0, 0, 110), top + (85.0, -11.0, -42.0), tip]), 4), 8, hexc("#2c2c30"),
           sides=5, rng=rng)
    B.tube(mb("metal"), [top - (0, 0, 230), top + (95.0, -12.0, -52.0)], 5, hexc("#2c2c30"), sides=4, rng=rng)
    A.dark_lantern(B, mb, rng, tip, chain=40.0, scale=1.2)
    for (dx, dn, r) in ((-60, -30, 52), (40, -50, 40), (-10, 40, 46)):          # stones heaped at its foot
        B.blobs(mb("stone"), [(foot[0] + dx, foot[1] + dn, g1(*foot) + r * 0.4)], (r, r * 0.85, r * 0.65),
                A.pick_one(B, rng, A.STONE_GREY, 0.08), rng, lump=0.22)


# --------------------------------------------------------------------------- the canopy, the haze
def build_canopy():
    """A sheet of leaves over the wood that the camera never sees: the wood lies in its shadow, the meadow in the sun.
    Its gaps let the sun through in shafts (seen in the haze) and pools on the floor; leaf sprays round each gap and
    along the edge dapple them. The sheet is cut from the ground it shades: a cell is kept over every point of the
    wood's floor, offset back along the sun to the canopy's height."""
    rng = np.random.default_rng(3162)
    pools = [((330, 2350), 240), ((-1000, 2100), 190), ((1600, 2250), 220), ((700, 3700), 260), ((-1900, 3300), 280),
             ((2700, 3200), 260), ((-300, 5200), 320), ((-600, 1560), 110), ((1200, 1520), 100), ((-2400, 1700), 140)]
    off = -SUN[:2] * (CANOPY_UP / -SUN[2])
    step = 150.0
    gx = np.arange(-9000, 9000, step)
    gn = np.arange(-1000, 14000, step)
    X, N = np.meshgrid(gx + step / 2, gn + step / 2)
    edge = forest_edge(X) + 70 + EDGE_BACK + 90 * (B.fbm(X / 300.0 + 5, N / 300.0 + 2, 3, 19) - 0.5) * 2
    keep = N > edge
    for (c, r) in pools:
        keep &= np.hypot(X - c[0], N - c[1]) > r
    ii, jj = np.nonzero(keep)
    x0, n0 = gx[jj] + off[0], gn[ii] + off[1]
    v = np.stack([np.stack([x0, n0], -1), np.stack([x0 + step, n0], -1), np.stack([x0 + step, n0 + step], -1),
                  np.stack([x0, n0 + step], -1)], 1).reshape(-1, 2)
    v = np.hstack([v, np.full((len(v), 1), CANOPY_UP)])
    sheet = B.MB()
    sheet.add(v, hexc("#203020"), quads=np.arange(len(v)).reshape(-1, 4))
    sheet.build("canopy_sheet", MATS["gobo"], camera=False)
    spray = B.MB()
    for (c, r) in pools:
        cg = np.array(c) + off
        for _ in range(int(r / 16)):
            a, rr = rng.uniform(0, 2 * math.pi), r * rng.uniform(0.5, 1.15)
            p = np.array([cg[0] + math.cos(a) * rr, cg[1] + math.sin(a) * rr, CANOPY_UP - rng.uniform(20, 200)])
            s = rng.uniform(60, 150)
            B.leaf_cloud(spray, rng, p, (s, s, s * 0.4), int(rng.integers(5, 12)), rng.uniform(90, 160), A.LEAF, droop=0.1)
    for x in np.arange(-4000, 4400, 120):                       # the edge of the shade, ragged
        n = float(forest_edge(x)) + 40 + EDGE_BACK + rng.uniform(-60, 80)
        p = np.array([x + off[0], n + off[1], CANOPY_UP - rng.uniform(20, 260)])
        s = rng.uniform(80, 170)
        B.leaf_cloud(spray, rng, p, (s, s, s * 0.4), int(rng.integers(6, 13)), rng.uniform(90, 160), A.LEAF, droop=0.1)
    spray.build("canopy_spray", MATS["gobo"], camera=False)
    # the pine belt round the village's hollow, behind the camera (the North Gate's picture shows it from the other side):
    # the sun comes over it, so its tops throw long shade across the bottom of the picture. Never seen, only their shade.
    belt = B.MB()
    prng = np.random.default_rng(316054)
    for (x, n, h, r) in PINES:
        A.pine(B, lambda _mat, _piece=0: belt, prng, (x, n, 0.0), h, r, bare=0.3, spray=0.7)
    belt.build("pine_belt", MATS["gobo"], camera=False)
    if ARGS["haze"] > 0:                                         # forest air under the canopy, for the shafts
        air = B.MB()
        x0_, x1_, n0_, n1_, z0_, z1_ = -7000.0, 7000.0, 1520.0, 9600.0, -200.0, CANOPY_UP - 220
        cv = [(x0_, n0_, z0_), (x1_, n0_, z0_), (x1_, n1_, z0_), (x0_, n1_, z0_), (x0_, n0_, z1_), (x1_, n0_, z1_), (x1_, n1_, z1_),
              (x0_, n1_, z1_)]
        air.add(cv, (1, 1, 1), quads=[(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
        air.build("haze", A.mat_haze(B, density=0.012 * ARGS["haze"], colour=(0.74, 0.9, 0.98), anisotropy=0.0), shadow=False)


PINES = [(-300.0, -3600.0, 3000.0, 520.0), (-1100.0, -3700.0, 2600.0, 480.0), (-2600.0, -3600.0, 2400.0, 460.0),
         (300.0, -3500.0, 2400.0, 460.0), (-700.0, -3900.0, 3000.0, 520.0)]


def mat_backdrop_dark(name="backdrop_dark"):
    """The far wall of the wood (gate.py's): the Vivi backdrop's mottled emission, dark and cool."""
    m, nt, out = B._mat(name)
    L = nt.links.new
    geo = B._n(nt, "ShaderNodeNewGeometry")
    mp = B._n(nt, "ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.11, 0.11, 0.035)
    L(geo.outputs["Position"], mp.inputs["Vector"])
    nz = B._n(nt, "ShaderNodeTexNoise")
    B._inp(nz, "Scale", 1.0); B._inp(nz, "Detail", 4.0); B._inp(nz, "Roughness", 0.55)
    L(mp.outputs["Vector"], nz.inputs["Vector"])
    ramp = B._n(nt, "ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.36
    ramp.color_ramp.elements[0].color = (*hexc("#08120f"), 1)
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = (*hexc("#26423a"), 1)
    mid = ramp.color_ramp.elements.new(0.56)
    mid.color = (*hexc("#122520"), 1)
    L(nz.outputs[0], ramp.inputs[0])
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Strength"].default_value = 0.3
    L(ramp.outputs["Color"], e.inputs["Color"])
    L(e.outputs["Emission"], out.inputs["Surface"])
    return m


# --------------------------------------------------------------------------- materials, light, render
MATS = {
    "soil": A.mat_soil(B), "wood": B.mat_wood(), "stone": B.mat_rough("stone", 2.4, 0.3), "bark": B.mat_bark(),
    "leaf": B.mat_leaf("leaf", 0.3), "leaf_dark": B.mat_leaf("leaf_dark", 0.2), "grass": B.mat_leaf("grass", 0.14),
    "gobo": B.mat_leaf("gobo", 0.0), "moss": B.mat_rough("moss", 9.0, 0.35, rough=0.95, bump=0.8, bump_dist=0.02),
    "metal": B.mat_rough("metal", 6.0, 0.2, rough=0.55, bump=0.3), "cap": B.mat_rough("cap", 9.0, 0.16, rough=0.5, bump=0.2),
    "cloth": A.mat_cloth(B), "water": A.mat_water(B), "glass": A.mat_glass(B),
}


def main():
    import bpy
    build_ground()
    build_road()
    build_cart()
    build_signpost()
    TRUNKS.extend(build_great_trees())
    build_wood()
    build_edge()
    build_meadow()
    build_fold()
    build_waymark()
    for (mat, piece), m in MBS.items():
        m.build(f"{mat}_{piece}", MATS[mat], pass_index=piece)
    build_canopy()
    # the village's late sun over the meadow; a cool, green-teal fill under the wood's canopy (the trail's light)
    S.sun(direction=tuple(SUN), energy=8.5, colour=(1.0, 0.87, 0.72), sky="#9aaeb0", sky_strength=0.55)
    S.area("WoodFill", (0, 5600, CANOPY_UP - 250), 100, colour=(0.6, 0.8, 0.8), power=7000.0)
    fill = bpy.data.objects["WoodFill"]
    fill.data.shape = "RECTANGLE"
    fill.data.size, fill.data.size_y = 130.0, 82.0                 # Blender units: x -6500..6500, n 1500..9700
    if hasattr(fill.data, "spread"):
        fill.data.spread = math.radians(70.0)
    fill.visible_camera = False
    sc = bpy.context.scene
    haze = bpy.data.objects.get("haze")
    if haze is not None:                                           # the fill lights the wood, not its air: only the sun
        keep = bpy.data.collections.new("haze_unlit")              # through the gaps does, so the air shows shafts
        keep.objects.link(haze)
        fill.light_linking.receiver_collection = keep
        keep.collection_objects[0].light_linking.link_state = "EXCLUDE"
        sc.world.cycles_visibility.scatter = False
    sc.cycles.volume_step_rate = 4.0
    sc.cycles.volume_max_steps = 256
    S.render()


main()

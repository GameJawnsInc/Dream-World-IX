"""HM_SQUARE (31600) -- Hollowmere Square, the ART PASS: the blockout's room rebuilt by the Vivi's-house render route.

    blender -b --factory-startup -P studies/village-cave-campaign/artpass/square.py -- --tag art [--spp 160]
            [--res 100] [--grass 1.0] [--trees 1.0] [--save_blend 0]

Same camera (out/square/cam.json, the wide 768 x 448 scrolling one, checked against the engine to under a game pixel
before it renders), same ground plan (plans/square.py: the walkable floor, the doors, every spot), the same four front
pieces at the same places (the shrine 10, the front fence 11, the water pump 12, the south-east lantern post 13). Only
the picture changes. Writes out/square/render_<tag>.npz; ``finish.py --room square`` turns it into the room's art with
the village grade.

It is Pond Lane's and the North Gate's village: the same salmon wood, round board huts under thatched hat roofs, the
same sun from behind the camera's left broken into pools by a leaf canopy the camera never sees, the same paving and
grass and weeds; every lantern dark, only the Lantern Inn's windows lit. The village's heart, where New Game starts.

What changed from the blockout (scenes/square.py), and why:
  - every surface is made of its parts (boards, thatch strips, dressed stones, flags, grass blades, leaves), with the
    Vivi study's materials, so the picture reads as a place, not a massing model;
  - THE SHRINE (piece 10) is the story's centre and reads first: three courses of dressed stone stepping up to an
    octagonal pillar and capital, on it the iron lantern-cage, EMPTY and cold -- the stone's seat a cup with its claws
    bent open, two bars on its east side wrenched outward and one snapped; round its foot a ring of dressed flags, heaved
    and broken on the north-east side where the roots came up, two snapped roots and a churned hole there, and a furrow
    of torn paving running off north-east toward the gate lane: the way the stone was dragged, and the way on. Small
    offerings on the bottom step (candles never lit, wilted posies). A pool of sun falls on it;
  - THE HAT ROOFS have more droop and more crookedness than the blockout's straight cones (the art-pass note), each its
    own: the inn's crown has slumped over west under its own weight; the north hut's climbs in an S and flops east; the
    west hut's leans back and hooks east; the small hut by the gate lane nods forward; the far east hut's zig-zags and
    curls west; the east hut's twists away south-west. Every tip stays inside the frame;
  - THE LANTERN INN (back-left) is two storeys in tiers: the round lower drum, a thatched eave round it, and the upper
    drum standing back on the eave (jettied out, the first try, the hat's brim hid it), its hat the largest in the
    picture with patches sewn in and a crooked stovepipe; the only lit windows, warm, with flower boxes under them; its
    double door where the plan's door is; its sign, a painted lantern, on a post of its own at the foot of the path to
    the door, the arm out east (the blockout's hung before the door's walk and a walker there was drawn over it; on the
    wall under the eave, the eave's fringe hid it); barrels, a crate, a bench, dark lanterns hung from the eave's edge;
  - the plaza is old paving of the village's pink-tan flags, worn through to packed earth in patches (more toward its
    rim), leaves, thatch strips blown off the roofs and weeds in the joints; the light on it is broken into small pools
    through the canopy, not one sunlit slab;
  - the huts are the village's round board huts with their doors shut and dark windows; the south-east hut is GONE: it
    stood in the bottom third, cut by the frame's right edge (the gate's lesson: show a building properly or leave it
    out). The east hut and the west hut stand a little further in and are smaller, so the frame does not cut them and
    their brims hang before no walk (the east one's, the first try, before the gate lane's); the hut east of the gate
    lane stands further back, its brim clear of the lane's door zone;
  - the market stall on the east rim is shut: shutters down and barred, a striped awning sagging between its posts;
  - the bottom third is grass, low flowering shrubs and the fence only.
The land (height function, the roads' courses) is the blockout's, copied from scenes/square.py; keep the two in step.
Nothing in the plan moved.

THE FOLLOW-UP PASS (Fable 5.2; the README's "Follow-up pass" under Hollowmere Square). The plan, the camera and the pieces'
places as before; the first pass's random stream is kept (``ghost``), so what was not meant to change did not:
  - THE INN BURNS: its two lower windows a camera can see stand nearer the door (clear of the west hut's brim and of the
    sign), bigger, their flower boxes lower; every lit window is a deep orange pane with a paler heart under a cross of
    bars (``burn_windows``); two small lit panes in the door and a line of light under it; the window light is far
    stronger (``WARM``) and the inn's front is in leaf shade, so the wall, the step and the path before it are warm;
  - THE LIGHT is a few big shapes: one great pool on the shrine and the plaza's middle, one on each way out, the inn's
    front, the south rims and the bottom third in shade (``lib.canopy(sprinkle=)`` thins the speckle inside the pool);
    the fallen leaves drift against the rim and are thin in the middle;
  - THE WAY ON: the furrow goes on across the plaza and up the gate lane, flags thrown up along it and a length of
    root left in it; sun on the lane's mouth and on the road beyond;
  - EVERY LANTERN IS OUT, and now there are lanterns to be out: the village's way lanterns (the trail's taller post,
    the lantern a third bigger) round the rim, at the lane's mouth and up the road; the south-east one is piece 13;
  - the inn's sign is a board sawn to a lantern's shape on its own post east of the inn; the lamplighters' oil cans
    stand by the inn's door (its room is full of them);
  - the bottom third: a root has come up through the front fence's broken panel (it is the fence's piece), a lantern
    post lies where it fell, flat stones in the grass.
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

ARGS = {"grass": 1.0, "trees": 1.0}
_argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for i in range(0, len(_argv) - 1, 2):
    k = _argv[i].lstrip("-")
    if k in ARGS:
        ARGS[k] = float(_argv[i + 1])

S = BB.Stage("square")
RNG = np.random.default_rng(31600)
K = S.room.plan()                         # the plan module: the shapes the floor was cut from
PCX, PCZ, PRX, PRZ = K.PCX, K.PCZ, K.PRX, K.PRZ
SHRINE, SHRINE_R = K.SHRINE, K.SHRINE_R
INN, INN_R = (K.INN_DOOR[0], K.INN_DOOR[1] + 700.0), 700.0      # the drum whose south face is the plan's door
PUMP = (700.0, 380.0)                     # front piece 12 (plans/square.py: the walk is cut 110 round it)
SUN = B.unit(np.array([0.48, 0.42, -0.77]))      # the way sunlight travels: from behind-left of the camera (the lane's)
PIECE = {name: pid for pid, (name, _foot) in S.plan.pieces.items()}     # shrine 10, fence 11, pump 12, lamppost 13
PROJECT, HIDES = A.occluder(S)
DRAG = B.unit(np.array([0.8, 0.6]))       # the way the roots dragged the stone: north-east, toward the gate lane

# the roads go on past the walkmesh (the blockout's): the gate lane north between the huts, Pond Lane west
GATE_ROAD = PL.smooth_path([(2080, 800), (2100, 1150), K.GATE_END, (2150, 2100), (2050, 2900), (2250, 4200)], 10)
WEST_ROAD = PL.smooth_path([(-2050, -1180), (-2620, -1250), (-3400, -1300), (-4600, -1200)], 10)
# the furrow the stone left: from the plinth's north-east foot toward the gate lane, dying out
# (the follow-up: it goes on across the plaza and up the gate lane, where the first pass's stopped short on the plaza)
FURROW = PL.smooth_path([(250, -230), (470, -120), (720, -30), (960, 40), (1180, 90), (1500, -10), (1800, 130), (2010, 560),
                         (2085, 1000), (2100, 1380)], 8)

MBS = {}


def mb(mat, piece=0):
    return MBS.setdefault((mat, piece), B.MB())


def ghost(mat, piece=0):
    """A batch that is never built: a first-pass thing the follow-up took out is still 'built' into this, so the shared
    random stream runs on exactly as it did and the rest of the picture is the first pass's."""
    return B.MB()


WARM = 800.0                              # the inn's window light, the strength of one lower window's spill (W)


def burn_windows(fr, wall_r, wins, R):
    """A lit window that reads as one: a deep orange pane with a paler heart (lamps inside, not a white disc) and a cross
    of dark glazing bars over it. ``wins`` are house() rows in the frame ``fr``; ``wall_r`` the wall's radius at a height
    (None: the house's own bulge for radius R)."""
    rng = np.random.default_rng(5150)
    for (ang, hc, hw, hh, _g, _l) in wins:
        rr = (float(wall_r(hc)) if wall_r is not None else R + 46.0 * R / 640.0) + 14
        rad = np.array([math.cos(ang), math.sin(ang), 0.0])
        tg = np.array([-math.sin(ang), math.cos(ang), 0.0])
        c = np.array([math.cos(ang) * rr, math.sin(ang) * rr, hc])
        t = np.linspace(0, 2 * math.pi, 26)[:-1]
        for (f, col, off) in ((0.97, "#f08a2c", 14.0), (0.62, "#ffb450", 16.0), (0.3, "#ffe6a8", 18.0)):
            disc = c + np.cos(t)[:, None] * tg * (hw - 4) * f + np.sin(t)[:, None] * A.UP * (hh - 4) * f - A.UP * (hh * 0.12 * (1 - f)) + rad * off
            k = len(disc)
            v = np.vstack([disc, (c + rad * (off + 1) - A.UP * (hh * 0.12 * (1 - f)))[None]])
            mb("glow").add(fr.p(v), hexc(col), tris=[(i, (i + 1) % k, k) for i in range(k)])
        for d in (tg * (hw - 6), A.UP * (hh - 6)):
            B.tube(mb("wood"), fr.p([c - d + rad * 22, c + d + rad * 22]), 7, hexc("#2e1e16"), sides=5, rng=rng)


# --------------------------------------------------------------------------- the ground (scenes/square.py's land)
NPZ = S.npz
X0, Z0, CELL = float(NPZ["x0"]), float(NPZ["z0"]), float(NPZ["cell"])
DIST = NPZ["dist"]


def dist_at(x, n):
    """Distance from the walkable floor (0 on it), vectorised."""
    H, W = DIST.shape
    i = np.clip(((np.asarray(n, float) - Z0) / CELL).astype(int), 0, H - 1)
    j = np.clip(((np.asarray(x, float) - X0) / CELL).astype(int), 0, W - 1)
    return DIST[i, j]


def path_dist(x, n, path):
    dd = np.full(np.shape(x), 1e9)
    for i in range(len(path) - 1):
        dd = np.minimum(dd, PL._point_seg_dist(x, n, path[i], path[i + 1]))
    return dd


def furrow_at(x, n):
    """(distance from the furrow's line, how far along it 0..1) -- the furrow narrows and fades along its length."""
    x, n = np.asarray(x, float), np.asarray(n, float)
    best, along = np.full(np.shape(x), 1e9), np.zeros(np.shape(x))
    seg = np.linalg.norm(np.diff(FURROW, axis=0), axis=1)
    arc = np.concatenate([[0.0], np.cumsum(seg)])
    for i in range(len(FURROW) - 1):
        a, b = FURROW[i], FURROW[i + 1]
        ab = b - a
        t = np.clip(((x - a[0]) * ab[0] + (n - a[1]) * ab[1]) / max(ab @ ab, 1e-9), 0, 1)
        d = np.hypot(x - a[0] - t * ab[0], n - a[1] - t * ab[1])
        sel = d < best
        best = np.where(sel, d, best)
        along = np.where(sel, (arc[i] + t * seg[i]) / arc[-1], along)
    return best, along


def ellipse_e(x, n):
    return np.sqrt(((np.asarray(x, float) - PCX) / PRX) ** 2 + ((np.asarray(n, float) - PCZ) / PRZ) ** 2)


def height(d, x, n):
    """The blockout's land, unchanged: the plaza and its ring flat, the hollow's banks rising beyond the huts."""
    roads = np.minimum(path_dist(x, n, GATE_ROAD), path_dist(x, n, WEST_ROAD))
    flat_road = np.clip((roads - 250) / 500.0, 0, 1)
    bank = np.clip((d - 700) / 1900.0, 0, 1) ** 1.3 * 650
    noise = 40 * np.sin(x / 330.0) * np.cos(n / 290.0)
    return bank * (0.35 + 0.65 * flat_road) + noise * np.clip((d - 500) / 400, 0, 1)


GSTEP = 40.0
GXS = np.arange(-6400, 6401, GSTEP)
GNS = np.arange(-3400, 9201, GSTEP)


def build_ground():
    Xg, Ng = np.meshgrid(GXS, GNS)
    D = dist_at(Xg, Ng)
    Hh = height(D, Xg, Ng)
    Hh = np.where(D < 60, 0.0, Hh)
    roads = np.minimum(path_dist(Xg, Ng, GATE_ROAD), path_dist(Xg, Ng, WEST_ROAD))
    # the paving: the walkable floor and the two lanes on past it, a little ragged past the walk's edge (the material
    # roughens the line further), worn through to packed earth in patches, more of them toward the plaza's rim
    m = np.maximum(np.clip(0.5 + (45.0 - D) / 140.0, 0, 1), np.clip(0.5 + (190.0 - roads) / 140.0, 0, 1) * (Ng > -1500))
    e = ellipse_e(Xg, Ng)
    rim = np.clip((e - 0.72) / 0.25, 0, 1)
    worn = np.clip((B.fbm(Xg / 360.0 + 3, Ng / 360.0 + 7, 3, 17) - 0.6) * 4.0, 0, 1)
    worn = np.maximum(worn * (0.55 + 0.45 * rim), rim * np.clip((B.fbm(Xg / 220.0 + 9, Ng / 220.0 + 1, 3, 23) - 0.5) * 3.0, 0, 1))
    m = m * (1.0 - 0.75 * worn)
    rs = np.hypot(Xg - SHRINE[0], Ng - SHRINE[1])
    m = np.where(rs < 640, 0.0, m)                                  # the dressed flags round the shrine are geometry
    fd, fa = furrow_at(Xg, Ng)
    fw = 150.0 * (1 - 0.6 * fa) * np.where(fa > 0.4, 0.8, 1.0)
    inf = np.clip(1 - (fd - fw) / 40.0, 0, 1) * (rs > 330)
    m = m * (1 - inf)
    # grass soil beyond the walk (the lane's), the hollow's wood floor further out in shade
    moss = B.fbm(Xg / 420.0 + 2, Ng / 420.0 + 9, 4, 3)
    base = np.where((moss > 0.55)[..., None], hexc("#44542e"), hexc("#38462c"))
    bare = np.clip((B.fbm(Xg / 300.0 + 30, Ng / 300.0, 3, 8) - 0.6) * 5, 0, 1)[..., None]
    col = base * (1 - bare) + hexc("#946a58") * bare
    wood = np.clip((D - 1200.0) / 700.0, 0, 1)[..., None] * (Ng > 300)[..., None]
    lit = B.fbm(Xg / 260.0 + 70, Ng / 260.0 + 5, 3, 51)[..., None]
    litter = hexc("#4a3d2c") * (1 - lit) + hexc("#3a422a") * lit
    col = col * (1 - wood) + litter * wood
    # the walk's own soil (where the paving is worn through): packed earth, pink-brown, mottled
    mott = B.fbm(Xg / 160.0 + 11, Ng / 160.0 + 3, 3, 61)[..., None]
    earth = hexc("#8a6450") * (1 - mott) + hexc("#74523f") * mott
    onwalk = np.clip(1 - (np.minimum(D, roads - 150) - 20.0) / 60.0, 0, 1)[..., None]
    col = col * (1 - onwalk) + earth * onwalk
    col = np.where((rs < 640)[..., None], hexc("#3a2e26"), col)    # under the flags: the joints read dark
    churn = hexc("#4e382a") * (0.8 + 0.4 * mott)
    col = col * (1 - inf[..., None]) + churn * inf[..., None]      # the furrow: torn-up earth
    col = col * (1 - 0.24 * wood)
    v = np.stack([Xg, Ng, Hh], -1).reshape(-1, 3)
    W, Hn = len(GXS), len(GNS)
    idx = np.arange(W * Hn).reshape(Hn, W)
    q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
    uv = np.stack([m.ravel(), np.zeros(m.size)], -1)
    mb("ground").add(v, col.reshape(-1, 3), quads=q, uv=uv, smooth=True)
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


# --------------------------------------------------------------------------- the shrine (front piece 10)
def angdiff(a, b):
    return abs(math.atan2(math.sin(a - b), math.cos(a - b)))


def build_shrine():
    pid = PIECE["shrine"]
    cx, cn = SHRINE
    c = np.array([cx, cn, 0.0])
    a_drag = math.atan2(DRAG[1], DRAG[0])

    def heave(f):
        def h(a):
            k = max(0.0, 1 - angdiff(a, a_drag) / 0.55)
            return f[0] * k, f[1] * k
        return h
    st = mb("shrine", pid)
    # the dark core behind the courses: their joints read as joints, not as gaps onto the plaza
    B.lathe(mb("stone", pid), [(338, -10), (338, 80), (278, 80), (278, 160), (216, 160), (216, 238), (60, 238)], (cx, cn, 0),
            hexc("#2a2422"), segs=40)
    courses = ((248, 350, -10, 90, 18, 0.0, (16.0, 0.07)), (178, 288, 80, 172, 14, 0.11, (6.0, 0.03)), (60, 228, 164, 248, 10, 0.27, (0, 0)))
    for (r0, r1, z0, z1, n, a0, hv) in courses:
        A.stone_ring(B, mb, RNG, c, r0, r1, z0, z1, n=n, piece=pid, mat="shrine", gap=8.0, bevel=13.0, a0=a0, heave=heave(hv))
        # lichen on the faces (grey-green rosettes, a little paler than the stone) and dark weathering at their feet:
        # in a sun pool the bare dressed stone was the smoothest, palest thing in the picture
        for _ in range(int(r1 / 7)):
            a = RNG.uniform(0, 2 * math.pi)
            sz = RNG.uniform(10, 26)
            h = RNG.uniform(z0 + 10, z1 - 8)
            q = c + np.array([math.cos(a), math.sin(a), 0.0]) * (r1 + 1 - sz * 0.55) + A.UP * h
            col = A.LICHEN_ROCK if RNG.uniform() < 0.6 else ["#6a6a58", "#5e604e", "#706a5a"]
            B.blobs(mb("moss", pid), [q], (sz, sz, sz * 0.8), A.pick_one(B, RNG, col, 0.08), RNG, lump=0.35, rings=4, segs=7)
    # on the courses' tops: lichen, grit and a few fallen leaves (bare, the sunlit tops read as flat pale slabs)
    for (r0, r1, z0, z1, n, a0, hv) in courses:
        k = int(r1 / 4)
        a = RNG.uniform(0, 2 * math.pi, k)
        rr = RNG.uniform(max(r0, 0.0) + 20, r1 - 12, k)
        top = c + np.stack([np.cos(a) * rr, np.sin(a) * rr, np.full(k, z1 - 3.0)], -1)
        sz = RNG.uniform(8, 20, k)
        B.blobs(mb("moss", pid), top, np.stack([sz, sz * 0.8, sz * 0.25], -1),
                pick(RNG, A.LICHEN_ROCK + ["#6a6a58", "#5e604e", "#7a6a58"], k, 0.08), RNG, lump=0.35, rings=4, segs=6)
        kl = int(r1 / 14)
        a = RNG.uniform(0, 2 * math.pi, kl)
        rr = RNG.uniform(max(r0, 0.0) + 30, r1 - 20, kl)
        yaw = RNG.uniform(0, 2 * math.pi, kl)
        B.leaves(mb("leaf", pid), c + np.stack([np.cos(a) * rr, np.sin(a) * rr, np.full(kl, z1 + 2.0)], -1),
                 np.stack([np.cos(yaw), np.sin(yaw), np.zeros(kl)], -1), np.broadcast_to(A.UP, (kl, 3)), RNG.uniform(34, 60, kl),
                 RNG.uniform(18, 30, kl), pick(RNG, ["#b99a4a", "#a8763e", "#8a6a3c", "#6a4a2c"], kl, 0.1))
    # moss in the joints and on the steps' backs, where the sun does not come
    for _ in range(60):
        a = RNG.uniform(0.15, math.pi - 0.15)             # the north side only: toward the camera it read as a green shrub
        lvl = RNG.integers(0, 3)
        r_, z_ = ((350, 86), (288, 168), (228, 244))[lvl]
        p = (cx + math.cos(a) * (r_ - RNG.uniform(10, 50)), cn + math.sin(a) * (r_ - RNG.uniform(10, 50)), z_ + 2)
        s_ = RNG.uniform(18, 36)
        B.blobs(mb("leaf", pid), [p], (s_, s_ * 0.8, s_ * 0.3), A.pick_one(B, RNG, A.MOSS, 0.08), RNG, lump=0.3)
    # the pillar: a moulded base, a tall octagonal shaft with a carved band, a capital that flares to hold the cage
    stone = A.pick_one(B, RNG, A.SHRINE_STONE, 0.04)
    B.lathe(st, [(146, 246), (148, 262), (128, 274), (112, 292), (94, 304)], (cx, cn, 0), stone * 0.95, segs=8, smooth=False)
    B.lathe(st, [(90, 302), (86, 470), (81, 650), (76, 800)], (cx, cn, 0),
            np.array([stone * 0.78, stone * 0.9, stone * 0.97, stone]), segs=8, smooth=False)
    B.lathe(st, [(84, 548), (96, 554), (96, 606), (84, 612)], (cx, cn, 0), stone * 0.88, segs=8, smooth=False)
    for k in range(8):                                     # a boss on each face of the band: the lantern's sign, cut in
        a = math.radians(22.5) + k * math.pi / 4
        d = np.array([math.cos(a), math.sin(a), 0.0])
        A.box(st, c + d * 96 + A.UP * 580, (32, 30, 34), stone * 0.8, R=A.rot("Z", a))
    for _ in range(26):                                    # lichen and damp streaks on the shaft
        a = RNG.uniform(0, 2 * math.pi)
        h = RNG.uniform(320, 780)
        r_ = float(np.interp(h, [302, 470, 650, 800], [90, 86, 81, 76]))
        sz = RNG.uniform(8, 18)
        q = c + np.array([math.cos(a), math.sin(a), 0.0]) * (r_ + 1 - sz * 0.5) + A.UP * h
        B.blobs(mb("moss", pid), [q], (sz, sz, sz * RNG.uniform(1.0, 2.6)), A.pick_one(B, RNG, A.LICHEN_ROCK + ["#5e604e"], 0.08), RNG,
                lump=0.3, rings=4, segs=7)
    B.lathe(st, [(76, 800), (92, 812), (124, 830), (146, 852), (146, 870), (134, 878)], (cx, cn, 0), stone * 1.02, segs=8,
            smooth=False)
    # the cage, EMPTY: torn open on its east side, where the stone was pulled out
    A.lantern_cage(B, mb, RNG, (cx, cn, 878), r=132.0, h=190.0, wrenched=(0, 1), snapped=(7,), toward=(1.0, 0.12), piece=pid)


def build_shrine_ground():
    """Round the plinth: two courses of dressed flags, heaved and broken on the north-east where the roots came up, a
    churned hole and two snapped roots there, and the furrow the stone was dragged along. All flat enough to walk on
    (the walkmesh is flat; this is paint): in the plate. The offerings on its bottom step are the shrine's own (piece 10): in the
    plate they cut holes in the piece."""
    pid = PIECE["shrine"]
    cx, cn = SHRINE
    c = np.array([cx, cn, 0.0])
    a_drag = math.atan2(DRAG[1], DRAG[0])

    def heave(f):
        def h(a):
            k = max(0.0, 1 - angdiff(a, a_drag) / 0.7)
            return f[0] * k * RNG.uniform(0.4, 1.0), f[1] * k * RNG.uniform(0.3, 1.0)
        return h
    flags = A.SHRINE_STONE[:2] + A.STONE_GREY[:2]
    A.stone_ring(B, mb, RNG, c, 360, 490, -14, 10, n=22, colours=flags, gap=12.0, bevel=7.0, jitter=(3.0, 0.02),
                 heave=heave((22.0, 0.16)), skip={2, 4}, a0=-0.05)
    A.stone_ring(B, mb, RNG, c, 500, 632, -14, 8, n=30, colours=flags, gap=12.0, bevel=7.0, jitter=(3.0, 0.02),
                 heave=heave((14.0, 0.12)), skip={3, 5, 6, 28}, a0=0.04)
    # the hole by the plinth's north-east foot: churned earth, clods, two snapped roots
    hole = c + np.array([DRAG[0], DRAG[1], 0.0]) * 420
    k = 40
    p = hole + np.stack([RNG.normal(0, 70, k), RNG.normal(0, 55, k), RNG.uniform(-4, 10, k)], -1)
    r = np.stack([RNG.uniform(14, 34, k), RNG.uniform(12, 28, k), RNG.uniform(8, 16, k)], -1)
    B.blobs(mb("stone"), p, r, pick(RNG, ["#4a3428", "#5a4030", "#3e2c22", "#634634"], k, 0.08), RNG, lump=0.3, rings=4, segs=6)
    for (a_off, ln, r0) in ((-0.55, 300.0, 40.0), (0.4, 240.0, 30.0), (0.05, 170.0, 24.0)):
        a = a_drag + a_off
        d = np.array([math.cos(a), math.sin(a), 0.0])
        s0 = hole - d * 100 + A.UP * -36
        pts = [s0, s0 + d * ln * 0.4 + A.UP * 46, s0 + d * ln * 0.8 + A.UP * 52, s0 + d * ln + A.UP * 40]
        line, rad = A.root(B, mb, RNG, pts, r0, r0 * 0.7, colours=A.ROOT_BARK, knots=2, wander=0.3, rootlets=2,
                           rootlet_len=(50.0, 120.0), sides=8, per=4)
        # its broken end: pale splintered wood
        B.blobs(mb("wood"), [line[-1] + d * 6], (rad[-1] * 1.05, rad[-1] * 1.05, rad[-1] * 0.95), hexc("#d4b494"), RNG, lump=0.4)
        for _ in range(4):                                    # splinters standing off the break
            q = line[-1] + d * 8 + RNG.normal(0, rad[-1] * 0.4, 3)
            B.tube(mb("wood"), [q, q + d * RNG.uniform(20, 45) + RNG.normal(0, 8, 3)], [5, 1.5], hexc("#c8a888"), sides=4, rng=RNG)
    # the furrow: torn paving thrown up along both sides, clods and broken rootlets in it
    seg = np.linalg.norm(np.diff(FURROW, axis=0), axis=1)
    arc = np.concatenate([[0.0], np.cumsum(seg)])
    for t in np.linspace(0.04, 0.95, 26):
        a_ = t * arc[-1]
        i = int(np.clip(np.searchsorted(arc, a_) - 1, 0, len(FURROW) - 2))
        f = (a_ - arc[i]) / max(seg[i], 1e-6)
        pt = FURROW[i] * (1 - f) + FURROW[i + 1] * f
        tg = B.unit(np.append(FURROW[i + 1] - FURROW[i], 0.0))
        side = np.cross(A.UP, tg)
        half = 150.0 * (1 - 0.6 * t)
        for sgn in (-1, 1):
            if RNG.uniform() < 0.15 + 0.5 * t:
                continue
            q = np.array([pt[0], pt[1], 0.0]) + side * sgn * (half + RNG.uniform(-10, 30))
            L = B.unit(tg * RNG.uniform(-1, 1) + side * RNG.uniform(-0.6, 0.6))
            W = np.cross(A.UP, L)
            tilt = RNG.uniform(0.3, 0.6) * (1 - 0.5 * t)       # thrown up: their lit faces catch the sun
            W = B.unit(W * math.cos(tilt) + A.UP * math.sin(tilt) * sgn * np.sign(W @ side + 1e-9))
            ln = RNG.uniform(90, 150)
            B.planks(mb("stone"), q - L * ln / 2 + A.UP * 4, L, W, ln, RNG.uniform(70, 110), 18,
                     A.pick_one(B, RNG, ["#c49482", "#b88a74", "#cfa08a", "#a8806c"], 0.08), rng=RNG)
        k = 6
        cl = np.array([pt[0], pt[1], 0.0]) + np.stack([RNG.normal(0, half * 0.5, k) * side[0] + RNG.normal(0, 30, k) * tg[0],
                                                       RNG.normal(0, half * 0.5, k) * side[1] + RNG.normal(0, 30, k) * tg[1],
                                                       RNG.uniform(-2, 8, k)], -1)
        B.blobs(mb("stone"), cl, np.stack([RNG.uniform(10, 26, k)] * 2 + [RNG.uniform(6, 12, k)], -1),
                pick(RNG, ["#4a3428", "#5a4030", "#3e2c22"], k, 0.08), RNG, lump=0.3, rings=4, segs=6)
    for _ in range(7):
        t = RNG.uniform(0.05, 0.8)
        a_ = t * arc[-1]
        i = int(np.clip(np.searchsorted(arc, a_) - 1, 0, len(FURROW) - 2))
        f = (a_ - arc[i]) / max(seg[i], 1e-6)
        pt = FURROW[i] * (1 - f) + FURROW[i + 1] * f
        d = B.unit(np.array([RNG.normal(), RNG.normal(), 0.0]))
        q0 = np.array([pt[0], pt[1], 6.0])
        B.tube(mb("bark"), [q0 - d * 60, q0, q0 + d * 70 + A.UP * 6], [7, 6, 3], A.pick_one(B, RNG, A.ROOT_BARK, 0.08), sides=5, rng=RNG)
    # offerings on the bottom step, south side (toward the plaza): candles never lit, wilted posies, a little cairn
    for a in (-1.95, -1.72, -1.42, -1.2):
        p = c + np.array([math.cos(a), math.sin(a), 0.0]) * 312 + A.UP * 90
        B.lathe(mb("clay", pid), [(30, 0), (34, 8), (26, 12)], tuple(p), hexc("#9a5a3a"), segs=10)
        hgt = RNG.uniform(30, 60)
        B.lathe(mb("cap", pid), [(11, 8), (11, 8 + hgt), (3, 12 + hgt)], tuple(p), A.pick_one(B, RNG, A.WAX, 0.04), segs=8)
        B.tube(mb("metal", pid), [p + A.UP * (11 + hgt), p + A.UP * (20 + hgt)], 1.6, hexc("#2a2422"), sides=3, rng=RNG)
    for a in (-1.58, -1.05, -2.15):
        p = c + np.array([math.cos(a), math.sin(a), 0.0]) * 300 + A.UP * 92
        d = B.unit(np.array([RNG.normal(), -1.0, 0.0]))
        for j in range(5):
            stem = p + RNG.normal(0, 8, 3) * np.array([1, 1, 0])
            tip = stem + d * RNG.uniform(60, 90) + A.UP * RNG.uniform(4, 16)
            B.tube(mb("wood", pid), [stem, tip], 2.5, hexc("#6a5a3a"), sides=3, rng=RNG)     # wilted: brown stems, dried heads
            B.blobs(mb("cloth", pid), [tip], (11, 11, 8), A.pick_one(B, RNG, ["#8a5a5c", "#9a6a5a", "#7a5a4a", "#a08060"], 0.06), RNG, lump=0.3,
                    rings=3, segs=5)
    cairn = c + np.array([math.cos(-1.3), math.sin(-1.3), 0.0]) * 400
    for j, (r_, z_) in enumerate(((34, 8), (27, 30), (20, 48), (13, 62))):
        B.blobs(mb("stone", pid), [cairn + A.UP * z_ + RNG.normal(0, 4, 3) * np.array([1, 1, 0])], (r_, r_ * 0.85, r_ * 0.5),
                A.pick_one(B, RNG, A.STONE_GREY, 0.08), RNG, lump=0.15)


# --------------------------------------------------------------------------- the Lantern Inn
# two storeys in tiers: the lower drum (the plan's, its door the plan's door), a thatched eave round its top, the upper
# drum standing back from it, the great hat on that. A jettied upper storey under one brim (the first test) hid its own
# windows: from this camera the brim's front edge, 350 out, came down over the whole upper storey
INN_H1, INN_UP, INN_H2, INN_R2 = 560.0, 600.0, 380.0, 560.0     # lower storey, upper storey's foot, its height, its radius


def build_inn():
    ix, inn_n = INN
    fr = A.door_frame(INN, -90.0)
    lit, dark = "#ffd27a", "#3a3e44"
    # (the follow-up: the two lower windows a camera can see stand nearer the door, clear of the west hut's brim and of
    # the sign, and are bigger; at -44 and 44 one was behind the brim and the other behind the sign board)
    low = [(math.radians(-90 + a), 262.0, 86.0, 98.0, lit, True) for a in (-30, 36, -80, 80)]
    wall_r = A.house(B, mb, RNG, fr, INN_R, INN_H1, door=0.85, windows=low, lower=A.WOOD_PLANK,
                     upper=A.WOOD_PLANK[:3] + ["#b07a60"])
    # the door is a double door: a dark seam down its middle, a second ring
    y = -(INN_R + 18)
    B.planks(mb("wood"), fr.p((-7, y - 14, 22)), fr.d(A.UP), fr.d((1, 0, 0)), 500, 14, 6, hexc("#2a1c16"), rng=RNG)
    B.blobs(mb("metal"), [fr.p((-56, y - 34, 250))], (18, 18, 18), hexc("#b8943a"), RNG, lump=0.05)
    # the eave between the storeys, and the upper drum standing back on it
    A.eave(B, mb, RNG, (ix, inn_n, 0.0), INN_R2 - 30, INN_R + 130, 670.0, 540.0, fringe=(110.0, 190.0), front=0.8)
    # (its fringe is short over the door's path: full length, it hung in front of a walker beside the door, 8.6% of him)
    fr2 = A.door_frame(INN, -90.0, INN_UP)
    up = [(math.radians(-90 + a), 190.0, 62.0, 80.0, dark if a == 64 else lit, a != 64) for a in (-64, -32, 0, 32, 64)]
    A.house(B, mb, RNG, fr2, INN_R2, INN_H2, door=0, windows=up, footing=False, lower=A.WOOD_GREY + A.WOOD_PLANK[:1],
            upper=A.WOOD_GREY[:3] + ["#9a8f80"])
    top = INN_UP + INN_H2
    # flower boxes under the lower windows (the follow-up: lower, their flowers low; they stood before the glass)
    for (ang, hc, hw, hh, _g, _l) in low:
        a = ang                                            # local angle; the frame is the world turned by 0 (door south)
        d = np.array([math.cos(a), math.sin(a), 0.0])
        tg = np.cross(A.UP, d)
        p = np.array([ix, inn_n, hc - hh - 78]) + d * (float(wall_r(hc)) + 44)
        B.planks(mb("wood"), p - tg * 90, tg, A.UP, 180, 52, 44, A.pick_one(B, RNG, A.WOOD_DARK, 0.08), rng=RNG)
        for j in range(4):
            q = p - tg * 66 + tg * 44 * j + A.UP * 30 + d * RNG.uniform(-6, 6)
            B.leaf_cloud(mb("leaf"), RNG, q, (40, 30, 22), 16, 30, A.LEAF, flower=(3, 11, A.PINK if j % 2 else ["#f2e9d8", "#f0c84a"]))
    burn_windows(fr, wall_r, low[:2], INN_R)
    burn_windows(fr2, None, [w for w in up if w[5]], INN_R2)
    # two small lit panes in the door's leaves, and the light that comes under and between them
    wr = np.random.default_rng(6031)
    for sx in (-78, 64):
        q = fr.p((sx, y - 30, 418))
        tt = np.linspace(0, 2 * math.pi, 15)
        B.tube(mb("wood"), q + np.stack([np.cos(tt) * 31, np.full(15, -6.0), np.sin(tt) * 34], -1), 7, hexc("#3a261c"), sides=5,
               cap=False, rng=wr)
        B.blobs(mb("glow"), [q + np.array([0, -4.0, 0])], (27, 6, 30), hexc("#ffa648"), wr, lump=0.02, rings=4, segs=10)
        B.blobs(mb("glow"), [q + np.array([0, -8.0, -4])], (13, 4, 15), hexc("#ffe2a0"), wr, lump=0.02, rings=4, segs=8)
    B.planks(mb("glow"), fr.p((-150, y - 26, 20)), fr.d((1, 0, 0)), fr.d(A.UP), 300, 7, 3, hexc("#ff9a3c"), rng=wr)
    # the window light: warm spill onto the ground before the inn
    # (the follow-up: one before each window a camera sees and one low before the door, stronger, and the inn's front
    # in leaf shade, so the spill shows on the wall, the step and the path)
    for a, h, rr, pw in ((-90 - 30, 250, INN_R, WARM * 1.0), (-90 + 36, 250, INN_R, WARM * 1.0), (-90, 150, INN_R, WARM * 0.9),
                         (-90 - 32, 800, INN_R2, WARM * 0.4), (-90 + 32, 800, INN_R2, WARM * 0.4), (-90, 800, INN_R2, WARM * 0.4)):
        r = math.radians(a)
        S.point(f"InnWindow{a}_{h}", (ix + math.cos(r) * (rr + 150), inn_n + math.sin(r) * (rr + 150), h),
                colour=(1.0, 0.62, 0.26), power=pw, radius=0.5)
    # the hat: the largest in the village, its crown slumped over west under its own weight, patches sewn in, a crooked
    # stovepipe on the east; its tip stays inside the frame (the frame's top is about 1840 up over the inn)
    s = INN_R2 / 640.0
    hf = A.Xf(A.rot("X", math.radians(-5.0)) @ A.rot("Y", math.radians(2.0)), (ix, inn_n, top - 40))    # tipped back
    crown = [(0, 0, 60), (10, 15, 270), (0, 30, 450), (-70, 40, 580), (-210, 40, 665), (-390, 25, 690), (-570, 0, 650),
             (-710, -30, 555), (-800, -55, 435), (-840, -70, 310)]
    crown_r = [560, 480, 390, 300, 220, 160, 110, 70, 38, 14]

    def patch(a, t):
        d1 = np.abs(np.angle(np.exp(1j * (a - 4.6)))) < 0.35
        d2 = np.abs(np.angle(np.exp(1j * (a - 1.0)))) < 0.3
        d3 = np.abs(np.angle(np.exp(1j * (a - 3.0)))) < 0.25
        return (d1 & (t > 0.18) & (t < 0.36)) | (d2 & (t > 0.42) & (t < 0.58)) | (d3 & (t > 0.66) & (t < 0.8))
    under = A.hat(B, mb, RNG, hf, s, crown, crown_r, brim=940.0, droop=0.22, patch=patch, fringe_front=0.5,
                  patch_colours=("#9a8048", "#a88a52", "#8a7040"),
                  pipe=[(420, 150, 140), (450, 175, 360), (510, 200, 450), (500, 205, 540)])
    tip = hf.p(np.array(crown[-1], float) * s)
    print(f"inn: hat tip at canvas ({PROJECT(*tip[:2], tip[2])[0]:.0f}, {PROJECT(*tip[:2], tip[2])[1]:.0f})")
    # two dark lanterns hung from the eave's edge, south-west and south-east, clear of the walk (hung from the hat's brim,
    # the first try, they dangled into the eave's thatch)
    for a in (-148.0, -32.0):
        r = math.radians(a)
        x, n = ix + math.cos(r) * (INN_R + 120.0), inn_n + math.sin(r) * (INN_R + 120.0)
        A.dark_lantern(B, mb, RNG, (x, n, 520.0), chain=50.0, scale=1.0)
    # the inn's sign on its own post at the foot of the path to its door, the arm out east, away from the walk: on the wall
    # under the eave the fringe hid it (and the blockout's, hung before the door, stood in front of the door's walk)
    # (the follow-up: that post stood before the south-east lower window, and its painted lantern read as a yellow
    # square. The sign is build_sign()'s now, on the rim east of the inn. The first pass's is still built, into
    # nothing: ``ghost`` throws the geometry away and keeps its random draws, so everything built after it is as it was)
    sp = np.array([-1290.0, 430.0])
    g = g1(*sp)
    post = B.smooth_path(np.array([(sp[0], sp[1], g - 20), (sp[0] + 4, sp[1] - 2, g + 330), (sp[0] - 2, sp[1], g + 640)]), 4)
    B.tube(ghost("wood"), post, np.linspace(26, 20, len(post)), hexc("#6a4e3c"), sides=7, rng=RNG)
    B.lathe(ghost("wood"), [(34, 0), (28, 20), (4, 36)], (sp[0] - 2, sp[1], g + 636), hexc("#5a3a2c"), segs=8)
    B.blobs(ghost("stone"), [(sp[0], sp[1], g + 6)], (70, 60, 30), A.pick_one(B, RNG, A.STONE_GREY, 0.08), RNG, lump=0.2)
    A.hanging_sign(B, ghost, RNG, np.array([sp[0], sp[1], g + 600]), (1.0, 0.0), reach=270.0, drop=40.0, board=(220.0, 150.0))
    for k in range(5):                                       # flowers at its foot
        B.leaf_cloud(ghost("leaf"), RNG, (sp[0] + RNG.uniform(-80, 80), sp[1] + RNG.uniform(-40, 50), g + 40), (50, 40, 36), 16, 32,
                     A.LEAF, flower=(3, 10, A.PINK + ["#f2e9d8"]))
    a = math.radians(-90 + 18)                               # (the follow-up: it hung before the south-east window, at 28)
    lp = np.array([ix + math.cos(a) * (INN_R + 30), inn_n + math.sin(a) * (INN_R + 30), 500.0])
    B.tube(mb("metal"), [lp - np.array([math.cos(a), math.sin(a), 0]) * 30, lp + np.array([math.cos(a), math.sin(a), 0]) * 50], 6,
           hexc("#2e2e34"), sides=5, rng=RNG)
    A.dark_lantern(B, mb, RNG, lp + np.array([math.cos(a), math.sin(a), 0]) * 50, chain=20.0, scale=0.85)
    print("inn door lantern: hides a walker:", HIDES(lp[0] + math.cos(a) * 50, lp[1] + math.sin(a) * 50, 60.0, top=480.0, up=340.0))
    for (bx, bn) in ((-2230, 690), (-2120, 640), (-2190, 560)):
        A.barrel(B, mb, RNG, (bx, bn, g1(bx, bn)), r=62.0, h=150.0)
    A.crate(B, mb, RNG, (-2180.0, 600.0, 150.0), 92.0, yaw=0.4)
    bx, bn = -1120.0, 700.0                                  # a bench against the wall east of the door
    for sx in (-1, 1):
        B.tube(mb("wood"), [(bx + sx * 150, bn, -10), (bx + sx * 150, bn, 150)], 16, A.pick_one(B, RNG, A.WOOD_DARK, 0.06), sides=6, rng=RNG)
    B.planks(mb("wood"), (bx - 190, bn - 50, 150), (1, 0, 0), (0, 1, 0), 380, 110, 22, A.pick_one(B, RNG, A.WOOD_PLANK, 0.06), rng=RNG)
    B.blobs(mb("clay"), [(bx + 90, bn - 30, 186)], (26, 26, 34), hexc("#9a6a4a"), RNG, lump=0.08)


# --------------------------------------------------------------------------- the huts (doors shut, windows dark)
HUTS = {
    # name: (centre, radius, wall height, door deg, lower boards, upper boards, window local deg)
    "west": ((-2560.0, -80.0), 360.0, 560.0, -15.0, ["#b07a60", "#a8684f", "#c08468", "#9a6a55"], A.WOOD_GREY, (-130.0,)),
    "north": ((0.0, 1420.0), 480.0, 660.0, -68.0, A.WOOD_PLANK, A.WOOD_GREY + A.WOOD_PLANK[:2], (-140.0, -35.0)),
    "lane_w": ((1220.0, 1310.0), 340.0, 540.0, -60.0, A.WOOD_GREY + A.WOOD_PLANK[:2], ["#b9735a", "#c08468", "#b07a60"], (-130.0,)),
    "lane_e": ((2780.0, 1680.0), 420.0, 600.0, 190.0, A.WOOD_PLANK, A.WOOD_GREY, (-55.0,)),
    "east": ((2620.0, -280.0), 340.0, 560.0, -165.0, ["#c08468", "#b9735a", "#a8684f", "#d2a08c"], A.WOOD_GREY + ["#9a8f80"], (-125.0, -55.0)),
}
# each hat its own (crowns in Vivi units, world-aligned: x east, y north, z up); every tip inside the frame
HATS = {
    # the west hut's leans back and hooks east, into the picture
    "west": ([(0, 0, 60), (15, 20, 380), (50, 60, 680), (120, 110, 900), (240, 130, 1020), (380, 120, 1030), (480, 90, 950),
              (530, 60, 840)], [540, 410, 280, 180, 115, 70, 36, 12], 920.0, 0.2, 0.5, -2.0),
    # the north hut's climbs in an S and flops over east
    "north": ([(0, 0, 60), (-30, 10, 420), (-60, 30, 760), (-20, 60, 1060), (90, 80, 1260), (250, 70, 1340), (400, 40, 1290),
               (490, 10, 1160), (520, -10, 1010)], [540, 420, 300, 200, 130, 85, 52, 26, 10], 940.0, 0.2, 0.5, 3.0),
    # the small hut by the gate lane nods forward, its tip hanging toward the plaza
    "lane_w": ([(0, 0, 60), (10, -10, 380), (25, -50, 640), (40, -140, 820), (45, -270, 890), (35, -400, 850), (20, -500, 740),
                (10, -540, 620)], [540, 400, 270, 170, 105, 60, 28, 10], 900.0, 0.24, 0.45, 0.0),
    # the far east hut's zig-zags north-east, back, and curls west
    "lane_e": ([(0, 0, 60), (40, 30, 400), (110, 70, 680), (120, 90, 900), (40, 90, 1060), (-90, 70, 1120), (-230, 40, 1080),
                (-330, 10, 960), (-370, -10, 820)], [540, 420, 300, 200, 135, 85, 50, 24, 10], 920.0, 0.21, 0.5, -2.5),
    # the east hut's leans back a little, then flops over east, its tip hanging (clear of the far hut, up-left of it)
    "east": ([(0, 0, 60), (20, 10, 380), (40, 40, 660), (90, 70, 860), (200, 70, 980), (330, 50, 990), (430, 20, 900),
              (480, -5, 780), (495, -20, 660)], [540, 410, 280, 185, 120, 75, 40, 18, 8], 880.0, 0.23, 0.55, 2.0),
}


def build_huts():
    for name, (c, R, H, door_deg, lower, upper, wins) in HUTS.items():
        fr = A.door_frame(c, door_deg)
        windows = [(math.radians(w), H * 0.55, 62.0, 74.0, "#3a3e44", False) for w in wins]
        A.house(B, mb, RNG, fr, R, H, door=0.72 if R < 450 else 0.8, windows=windows, lower=lower, upper=upper)
        crown, crown_r, brim, droop, fringe, tilt = HATS[name]
        s = R / 640.0
        hf = A.Xf(A.rot("X", math.radians(-5.0)) @ A.rot("Y", math.radians(tilt)), (c[0], c[1], H - 40))   # tipped back: walls show
        pat = None
        if name in ("east", "north"):
            a0 = 2.2 if name == "east" else 5.2

            def pat(a, t, a0=a0):
                return (np.abs(np.angle(np.exp(1j * (a - a0)))) < 0.3) & (t > 0.35) & (t < 0.55)
        A.hat(B, mb, RNG, hf, s, crown, crown_r, brim=brim, droop=droop, fringe_front=fringe, patch=pat,
              patch_colours=("#9a8048", "#a88a52", "#8a7040"))
        tip = hf.p(np.array(crown[-1], float) * s)
        cx_, cy_, _d = PROJECT(tip[0], tip[1], tip[2])
        print(f"hut {name}: hat tip at canvas ({cx_:.0f}, {cy_:.0f}); hides a walker:",
              HIDES(c[0], c[1], brim * s, top=float(tip[2]) + 300.0))
        # by each door: a pot or two, a water butt on one side
        a = math.radians(door_deg)
        side = math.radians(door_deg + 38)
        A.barrel(B, mb, RNG, (c[0] + math.cos(side) * (R + 80), c[1] + math.sin(side) * (R + 80), 0.0), r=58.0, h=140.0, lid=True)
        pot = [(46, 0), (74, 32), (80, 70), (62, 108), (44, 122), (54, 134)]
        sp = math.radians(door_deg - 34)
        B.lathe(mb("clay"), pot, (c[0] + math.cos(sp) * (R + 70), c[1] + math.sin(sp) * (R + 70), 0.0), hexc("#b5653f"), segs=12)
        B.leaf_cloud(mb("leaf"), RNG, (c[0] + math.cos(sp) * (R + 70), c[1] + math.sin(sp) * (R + 70), 160.0), (52, 52, 40), 18, 34,
                     A.LEAF, flower=(3, 10, A.PINK))


# --------------------------------------------------------------------------- the pump, the fence, the lanterns, the stall
def build_pump():
    A.pump(B, mb, RNG, PUMP, g1, facing_deg=-105.0, height=380.0, piece=PIECE["pump"])


def build_fence():
    pts = [K.on_ring(d, 170) for d in np.linspace(214, 262, 9)]
    A.fence(B, mb, RNG, pts, g1, piece=PIECE["fence"], height=(220, 270), broken={(5, 0.78)})


def build_lanterns():
    """The village's lantern posts on the plaza's rim, every one dark. The south-east one is front piece 13."""
    for deg in (-35, 60, 180):                               # (120 stood beside the inn's sign post: one post too many)
        x, n = K.on_ring(deg, 90)
        a = math.radians(deg)
        out = (math.cos(a), math.sin(a))                      # the arm out over the grass, away from the walk
        pid = PIECE["lamppost"] if deg == -35 else 0
        if pid == 0 and HIDES(x, n, 60.0, top=640.0):
            print(f"lantern post at {deg} deg would hide a walker: left out")
            continue
        A.lantern_post(B, ghost, RNG, (x, n), g1, arm=out, height=600.0, piece=pid)      # (its draws kept; see ghost)
    # the follow-up: the lane's crook with its lantern a few pixels big did not say "every lantern is out" on a screen
    # this wide. The village's way lanterns (the trail's and the road's: a taller bent post, the lantern a third bigger)
    # stand round the plaza's rim where a walker is never behind them, and up the gate lane's east side: the way on.
    rng = np.random.default_rng(1313)
    spots = [(K.on_ring(-35, 90), None, PIECE["lamppost"]), (K.on_ring(40, 100), None, 0), (K.on_ring(60, 90), None, 0),
             (K.on_ring(95, 110), None, 0), (K.on_ring(180, 90), None, 0),
             ((2400.0, 420.0), (1.0, 0.25), 0), ((1950.0, 1900.0), (-1.0, 0.1), 0), ((2310.0, 2500.0), (1.0, 0.1), 0)]
    # (three up the lane's east side before the far hut's wall, the first try, read as scaffolding against it: one at
    # the lane's mouth, two on up the road beyond the door, where nobody walks)
    for (x, n), arm, pid in spots:
        if arm is None:
            a = math.atan2((n - PCZ) / PRZ, (x - PCX) / PRX)
            arm = (math.cos(a), math.sin(a))
        d = B.unit(np.array([arm[0], arm[1], 0.0]))
        lx, ln = x + d[0] * 175, n + d[1] * 175
        if pid == 0 and (HIDES(x, n, 60.0, top=790.0) or HIDES(lx, ln, 95.0, top=720.0, up=470.0)):
            print(f"way lantern at ({x:.0f}, {n:.0f}) would hide a walker: left out")
            continue
        way_lantern(rng, x, n, d, piece=pid, lean=rng.uniform(-1, 1))


def way_lantern(rng, x, n, d, *, piece=0, lean=0.0, scale=1.3):
    g = g1(x, n)
    side = np.array([-d[1], d[0], 0.0])
    offs, ups = np.array([0.0, -8, -24, 66, 175]), np.array([-20.0, 400, 660, 780, 765])
    sw = np.array([0.0, 14, 26, 30, 30]) * lean
    post = B.smooth_path(np.stack([x + offs * d[0] + sw * side[0], n + offs * d[1] + sw * side[1], g + ups], -1), 4)
    B.tube(mb("wood", piece), post, np.linspace(33, 16, len(post)), A.pick_one(B, rng, ["#6a4e3c", "#5e4636", "#74584a"], 0.05), sides=7, rng=rng)
    B.tube(mb("metal", piece), [post[-1] + A.UP * 2, post[-1] - A.UP * 16], 9, hexc("#2c2c30"), sides=5, rng=rng)      # the hook
    A.dark_lantern(B, mb, rng, post[-1] - A.UP * 6, chain=58.0, scale=scale, piece=piece)
    k = 3                                                      # stones wedged round its foot
    aa = rng.uniform(0, 2 * math.pi, k)
    B.blobs(mb("stone", piece), np.stack([x + np.cos(aa) * 34, n + np.sin(aa) * 34, np.full(k, g + 8.0)], -1),
            np.stack([rng.uniform(24, 40, k), rng.uniform(20, 32, k), rng.uniform(14, 24, k)], -1),
            B.pick(rng, A.STONE_GREY, k, 0.08), rng, lump=0.2, rings=4, segs=6)


def build_sign():
    """The inn's sign (the follow-up's): a board sawn to a lantern's shape -- a cap, a body, a foot, a ring -- its pane
    painted warm with a flame, hung from an iron arm on a post of its own on the rim east of the inn, clear of the
    windows. Both faces look north and south: the camera reads it."""
    rng = np.random.default_rng(2718)
    sp = np.array([-905.0, 700.0])
    g = g1(*sp)
    d = np.array([1.0, 0.0, 0.0])
    nrm = np.array([0.0, -1.0, 0.0])
    post = B.smooth_path(np.array([(sp[0], sp[1], g - 20), (sp[0] - 6, sp[1] - 2, g + 380), (sp[0] + 2, sp[1], g + 800)]), 4)
    B.tube(mb("wood"), post, np.linspace(30, 22, len(post)), hexc("#6a4e3c"), sides=7, rng=rng)
    B.lathe(mb("wood"), [(38, 0), (30, 22), (4, 40)], (sp[0] + 2, sp[1], g + 796), hexc("#5a3a2c"), segs=8)
    B.blobs(mb("stone"), [(sp[0], sp[1], g + 6)], (74, 62, 32), A.pick_one(B, rng, A.STONE_GREY, 0.08), rng, lump=0.2)
    arm0 = np.array([sp[0], sp[1], g + 740.0])
    tip = arm0 + d * 330
    met = mb("metal")
    B.tube(met, [arm0 - d * 30, tip], 10, hexc("#2e2e34"), sides=6, rng=rng)
    B.tube(met, B.smooth_path(np.array([arm0 - A.UP * 130, arm0 + d * 70 - A.UP * 70, arm0 + d * 150 - A.UP * 14, tip - d * 30]), 4), 6,
           hexc("#2e2e34"), sides=5, rng=rng)
    cx = arm0 + d * 185                                       # the board's top centre hangs here
    for sx in (-60, 60):
        B.tube(met, [cx + d * sx, cx + d * sx * 0.55 - A.UP * 46], 4, hexc("#3a3a40"), sides=4, rng=rng)
    top = cx - A.UP * 40
    # the lantern's outline, top down: (half-width, depth below ``top``), a board 18 thick
    prof = [(16, 0), (22, 26), (62, 44), (120, 86), (128, 104), (96, 110), (104, 290), (128, 298), (124, 322), (70, 336), (40, 356)]
    wood, dark = A.pick_one(B, rng, ["#3a2c26", "#42322a"], 0.04), hexc("#241a18")
    for (w0, z0), (w1, z1) in zip(prof[:-1], prof[1:]):
        for sgn in (-1, 1):
            v = [top + d * (-w0) - A.UP * z0 + nrm * 9 * sgn, top + d * w0 - A.UP * z0 + nrm * 9 * sgn,
                 top + d * w1 - A.UP * z1 + nrm * 9 * sgn, top + d * (-w1) - A.UP * z1 + nrm * 9 * sgn]
            mb("wood").add(np.array(v), wood, quads=[(0, 1, 2, 3) if sgn < 0 else (3, 2, 1, 0)])
        for sx in (-1, 1):
            v = [top + d * sx * w0 - A.UP * z0 - nrm * 9, top + d * sx * w0 - A.UP * z0 + nrm * 9,
                 top + d * sx * w1 - A.UP * z1 + nrm * 9, top + d * sx * w1 - A.UP * z1 - nrm * 9]
            mb("wood").add(np.array(v), dark, quads=[(0, 1, 2, 3)])
    for sgn in (-1, 1):                                       # the painted pane (four lights between dark bars) and its flame
        f = top + nrm * 11 * sgn
        for (x0, x1) in ((-88, -6), (6, 88)):
            for (za, zb, col) in ((122, 196, "#7e5420"), (206, 280, "#6e481c")):
                v = [f + d * x0 - A.UP * za, f + d * x1 - A.UP * za, f + d * x1 - A.UP * zb, f + d * x0 - A.UP * zb]
                mb("paint").add(np.array(v), hexc(col), quads=[(0, 1, 2, 3) if sgn < 0 else (3, 2, 1, 0)])
        fl = [(0, 140), (26, 196), (20, 236), (0, 262), (-20, 236), (-26, 196)]
        v = [f + nrm * 2 * sgn + d * a - A.UP * b for (a, b) in fl]
        mb("paint").add(np.array(v), hexc("#b08c50"), tris=[(0, 1, 5), (1, 2, 4), (1, 4, 5), (2, 3, 4)] if sgn < 0 else
                        [(5, 1, 0), (4, 2, 1), (5, 4, 1), (4, 3, 2)])
    print("inn sign: hides a walker:", HIDES(top[0], top[1], 140.0, top=g + 720.0, up=g + 340.0), HIDES(sp[0], sp[1], 30.0, top=g + 840.0))
    for k in range(5):                                        # flowers at its foot
        B.leaf_cloud(mb("leaf"), rng, (sp[0] + rng.uniform(-80, 80), sp[1] + rng.uniform(-40, 50), g + 40), (50, 40, 36), 16, 32,
                     A.LEAF, flower=(3, 10, A.PINK + ["#f2e9d8"]))


def build_oil():
    """The lamplighters' oil, which the inn burns (its room, 31603, is full of their cans): big cans and a drum stood by
    the wall east of the door, one tipped over and empty, and a hand-barrow's worth by the bench."""
    rng = np.random.default_rng(4040)
    for (x, n, h, r) in ((-1275, 640, 215, 66), (-1205, 612, 180, 58), (-1300, 700, 240, 74), (-1160, 650, 150, 50),
                         (-1240, 560, 130, 44), (-980, 705, 190, 62)):
        if dist_at(x, n) < 45 or HIDES(x, n, r, top=h + 60):
            print(f"oil can at ({x}, {n}) left out")
            continue
        A.oil_can(B, mb, rng, (x, n, g1(x, n)), h=float(h), r=float(r),
                  colours=["#4a2a22", "#2e4036", "#5a4626", "#33404a"] if rng.uniform() < 0.6 else ["#3e443c", "#383e38", "#44423a"])
    x, n = -1120.0, 560.0                                      # one on its side, empty: a dark mouth, no stain under it
    if dist_at(x, n) > 45 and not HIDES(x, n, 110.0, top=120.0):
        col = A.pick_one(B, rng, A.OIL_TIN, 0.06)
        ax = B.unit(np.array([0.9, -0.4, 0.0]))
        B.tube(mb("metal"), [np.array([x, n, 52.0]) - ax * 90, np.array([x, n, 52.0]) + ax * 90], 52, col, sides=10, rng=rng)
        B.blobs(mb("stone"), [np.array([x, n, 52.0]) + ax * 92], (8, 40, 40), hexc("#1a1614"), rng, lump=0.02)


def build_foreground():
    """The bottom third (the follow-up's): low things only. A root the thickness of a man's thigh has come up out of the
    grass and through the front fence where its panel is broken (it is the fence's piece, so a walker on the rim sorts
    against it as against the fence), and one of the rim's lantern posts lies where it fell, its lantern in the grass."""
    rng = np.random.default_rng(777)
    pid = PIECE["fence"]
    pts = [(-1100, -2580, -70), (-1000, -2470, 50), (-1010, -2340, 95), (-880, -2270, 30), (-860, -2150, 85), (-750, -2090, 35),
           (-770, -1990, 70), (-685, -1920, 50), (-655, -1850, -30)]
    pts = [(x, n, g1(x, n) + z) for (x, n, z) in pts]
    A.root(B, mb, rng, pts, 72.0, 34.0, colours=A.ROOT_BARK, knots=6, wander=0.5, rootlets=5, rootlet_len=(120.0, 300.0), sides=9,
           piece=pid)
    br = [(-880, -2270, 20), (-760, -2330, 60), (-640, -2290, 25), (-520, -2320, 50), (-430, -2270, -30)]     # a fork of it, east
    if not any(HIDES(x, n, 60.0, top=120.0) for (x, n, _z) in br):
        A.root(B, mb, rng, [(x, n, g1(x, n) + z) for (x, n, z) in br], 44.0, 16.0, colours=A.ROOT_BARK, knots=4, wander=0.5,
               rootlets=3, rootlet_len=(90.0, 200.0), sides=8)
    k = 16                                                    # the earth it threw up where it broke the ground
    for (cx_, cn_) in ((-1040, -2480), (-675, -1870)):
        q = np.stack([cx_ + rng.normal(0, 60, k), cn_ + rng.normal(0, 45, k), np.full(k, 0.0)], -1)
        q[:, 2] = gh(q[:, 0], q[:, 1]) + rng.uniform(-4, 12, k)
        B.blobs(mb("stone", pid), q, np.stack([rng.uniform(16, 38, k), rng.uniform(14, 30, k), rng.uniform(8, 18, k)], -1),
                B.pick(rng, ["#4a3428", "#5a4030", "#3e2c22", "#634634"], k, 0.08), rng, lump=0.3, rings=4, segs=6)
    # the fallen lantern post, south-east of the spawn in the grass
    x, n = 820.0, -2330.0
    if not HIDES(x, n, 330.0, top=150.0):
        g = g1(x, n)
        ax = B.unit(np.array([0.93, 0.36, 0.0]))
        p0 = np.array([x, n, g + 30.0])
        post = B.smooth_path(np.array([p0 - ax * 330 + A.UP * 4, p0 - ax * 90, p0 + ax * 150 + A.UP * 6, p0 + ax * 300 + A.UP * 40,
                                       p0 + ax * 360 + np.array([-0.36, 0.93, 0.0]) * 70 + A.UP * 30]), 4)
        B.tube(mb("wood"), post, np.linspace(33, 16, len(post)), hexc("#6a4e3c"), sides=7, rng=rng)
        B.blobs(mb("wood"), [post[0]], (30, 30, 26), hexc("#c8a888"), rng, lump=0.4)          # its snapped foot, pale
        lp = post[-1] + np.array([-0.36, 0.93, 0.0]) * 60
        A.dark_lantern(B, mb, rng, (lp[0], lp[1], g1(lp[0], lp[1]) + 135 * 1.3 + 14), chain=4.0, scale=1.3)
        print("fallen lantern: hides a walker:", HIDES(lp[0], lp[1], 90.0, top=200.0))
    else:
        print("fallen lantern post would hide a walker: left out")
    # flat stones in the grass, the old edging of a path nobody keeps
    for (x, n) in ((-250, -2230), (-60, -2330), (180, -2260), (1650, -2100), (-1750, -2200), (2300, -2250), (-2350, -1900)):
        if dist_at(x, n) > 150 and not HIDES(x, n, 90.0, top=60.0):
            B.blobs(mb("stone"), [(x, n, g1(x, n) + 6)], (rng.uniform(70, 110), rng.uniform(50, 80), rng.uniform(22, 34)),
                    A.pick_one(B, rng, ["#7c746a", "#8a8074", "#6e7252"], 0.08), rng, lump=0.25, rings=5, segs=8)


def build_furrow_more():
    """The furrow's second half (the follow-up's), up the gate lane: flags thrown up along it, clods, and a length of
    root the thing left behind, lying in it. Low: all of it is paint on the walk, as the first half is."""
    rng = np.random.default_rng(8642)
    seg = np.linalg.norm(np.diff(FURROW, axis=0), axis=1)
    arc = np.concatenate([[0.0], np.cumsum(seg)])
    for t in np.linspace(0.3, 0.97, 30):
        a_ = t * arc[-1]
        i = int(np.clip(np.searchsorted(arc, a_) - 1, 0, len(FURROW) - 2))
        f = (a_ - arc[i]) / max(seg[i], 1e-6)
        pt = FURROW[i] * (1 - f) + FURROW[i + 1] * f
        tg = B.unit(np.append(FURROW[i + 1] - FURROW[i], 0.0))
        side = np.cross(A.UP, tg)
        half = 120.0 * (1 - 0.6 * t)
        for sgn in (-1, 1):
            if rng.uniform() < 0.35:
                continue
            q = np.array([pt[0], pt[1], 0.0]) + side * sgn * (half + rng.uniform(-6, 26))
            L = B.unit(tg * rng.uniform(-1, 1) + side * rng.uniform(-0.6, 0.6))
            W = np.cross(A.UP, L)
            tilt = rng.uniform(0.25, 0.5)
            W = B.unit(W * math.cos(tilt) + A.UP * math.sin(tilt) * sgn * np.sign(W @ side + 1e-9))
            ln = rng.uniform(80, 130)
            B.planks(mb("stone"), q - L * ln / 2 + A.UP * 4, L, W, ln, rng.uniform(60, 95), 16,
                     A.pick_one(B, rng, ["#c49482", "#b88a74", "#cfa08a", "#a8806c"], 0.08), rng=rng)
        k = 5
        cl = np.array([pt[0], pt[1], 0.0]) + np.stack([rng.normal(0, half * 0.5, k) * side[0] + rng.normal(0, 30, k) * tg[0],
                                                       rng.normal(0, half * 0.5, k) * side[1] + rng.normal(0, 30, k) * tg[1],
                                                       rng.uniform(-2, 8, k)], -1)
        B.blobs(mb("stone"), cl, np.stack([rng.uniform(10, 24, k)] * 2 + [rng.uniform(6, 11, k)], -1),
                B.pick(rng, ["#4a3428", "#5a4030", "#3e2c22"], k, 0.08), rng, lump=0.3, rings=4, segs=6)
    pts = [(520, -100, 4), (700, -40, 16), (900, 20, 12), (1080, 70, 18), (1230, 70, 8)]
    A.root(B, mb, rng, pts, 22.0, 9.0, colours=A.ROOT_BARK, knots=3, wander=0.4, rootlets=4, rootlet_len=(60.0, 150.0), sides=7)


def build_stall():
    c = (2200.0, -930.0)
    print("stall: hides a walker:", HIDES(c[0], c[1], 170.0, top=800.0))
    A.stall(B, mb, RNG, c, 180.0, g1, width=600.0, depth=260.0)


def build_woodpile():
    A.woodpile(B, mb, RNG, (-2300.0, -620.0), gh, length=380.0, depth=150.0, rows=4, yaw_deg=-20.0)
    A.chopping_block(B, mb, RNG, (-2080.0, -480.0), gh, axe_deg=150.0)


# --------------------------------------------------------------------------- trees, bushes, the far wood
FOOT = []                                                   # (x, n, r) the trees and bushes keep clear of


def build_footprints():
    FOOT.append((INN[0], INN[1], INN_R + 300.0))
    for name, (c, R, *_rest) in HUTS.items():
        FOOT.append((c[0], c[1], R * 1.55))
    FOOT.append((2200.0, -930.0, 560.0))
    FOOT.append((-2300.0, -620.0, 330.0))


def clear(x, n, pad=150.0):
    return all(math.hypot(x - fx, n - fn) > fr + pad for (fx, fn, fr) in FOOT)


def on_gate_road(x, n, r):
    """Too near the gate road to stand: r near the square, narrow where the road bends away into the wood (open all the way
    up, its far end showed the flat backdrop through a gap)."""
    return path_dist(np.array([x]), np.array([n]), GATE_ROAD)[0] < (r if n < 2600 else 110.0)


def build_trees():
    rng = np.random.default_rng(616)
    dens = ARGS["trees"]
    # broadleaf trees behind and between the huts, kept off the walk's line of sight; sizes and shapes varied
    spots = S.scatter(int(70 * dens), (-5600, 300, 5600, 3600), min_dist=420, spacing=420)
    spots += S.scatter(int(34 * dens), (-5600, -2800, 5600, 300), min_dist=650, spacing=480)
    for (x, n) in spots:
        if not clear(x, n) or on_gate_road(x, n, 380):
            continue
        if path_dist(np.array([x]), np.array([n]), WEST_ROAD)[0] < 380 or (n < 300 and abs(x) < 2600):
            continue
        r = rng.uniform(85, 160)
        h = rng.uniform(2000, 3300)
        if HIDES(x, n, r * 2.2, top=h * 0.55):
            continue
        A.tree(B, mb, rng, (x, n, g1(x, n) - 20), r, h, spread=rng.uniform(0.75, 1.1), lichen=int(rng.uniform(30, 80)),
               ivy=rng.uniform() < 0.35, clouds=int(rng.integers(2, 5)), leaf_scale=rng.uniform(0.8, 1.05),
               leaf2=A.LEAF if rng.uniform() < 0.6 else A.LEAF_DARK)
    # the pine wood rising round the hollow, in clumps and clearings (a plantation's even rows read as one)
    for (x, n) in S.scatter(int(240 * dens), (-7400, 2300, 7400, 8800), min_dist=1000, spacing=300):
        if on_gate_road(x, n, 420) or not clear(x, n):
            continue
        if B.fbm(x / 1400.0 + 3, n / 1400.0 + 8, 2, 37) < 0.26:     # (at 0.36 a clearing at the back right showed the
            continue                                                  # hazy backdrop: the flattest patch of the picture)
        h = rng.uniform(1500, 2900)
        r = rng.uniform(200, 380)
        if HIDES(x, n, r * 0.95, top=h):
            continue
        A.pine(B, mb, rng, (x, n, g1(x, n) - 25), h, r, bare=rng.uniform(0.12, 0.38), spray=0.9 if n < 4000 else 0.55)
    for (x, n) in S.scatter(int(40 * dens), (-6000, 1800, 6000, 5000), min_dist=900, spacing=320):    # young pines
        if on_gate_road(x, n, 360) or not clear(x, n):
            continue
        h, r = rng.uniform(450, 1100), rng.uniform(110, 200)
        if HIDES(x, n, r, top=h):
            continue
        A.pine(B, mb, rng, (x, n, g1(x, n) - 10), h, r, bare=rng.uniform(0.04, 0.12), spray=1.0)
    # undergrowth on the hollow's floor and foliage between the trunks, so no gap opens onto the far wall
    for _ in range(int(130 * dens)):
        x, n = rng.uniform(-7000, 7000), rng.uniform(1500, 8500)
        if not clear(x, n, 60) or dist_at(x, n) < 500 or on_gate_road(x, n, 300):
            continue
        s_ = rng.uniform(220, 440)
        if HIDES(x, n, s_ * 1.3, top=s_ * 1.2):
            continue
        B.leaf_cloud(mb("leaf_dark"), rng, (x, n, g1(x, n) + s_ * 0.5), (s_ * 1.3, s_ * 1.1, s_ * 0.7), int(s_ * 0.8),
                     rng.uniform(80, 110), A.LEAF_DARK if rng.uniform() < 0.7 else A.LEAF)
    bd = B.MB()
    bd.add([(-14000, 10500, -200), (14000, 10500, -200), (14000, 10500, 7000), (-14000, 10500, 7000)], (1, 1, 1), quads=[(0, 1, 2, 3)])
    bd.build("backdrop", mat_backdrop_dark(), shadow=False)


def build_bushes():
    # round the rim and against the huts: fuller, flowering
    for (x, n) in S.scatter(46, (-3200, -1700, 3400, 1900), min_dist=110, max_dist=700, spacing=240):
        if not clear(x, n, -120):
            continue
        s_ = RNG.uniform(90, 150)
        if HIDES(x, n, s_ * 1.3, top=s_ * 1.15):
            continue
        B.leaf_cloud(mb("leaf_dark" if RNG.uniform() < 0.45 else "leaf"), RNG, (x, n, g1(x, n) + s_ * 0.45),
                     (s_ * 1.3, s_ * 1.1, s_ * 0.62), int(s_ * 0.9), 62, A.LEAF + A.LEAF_DARK[:2],
                     flower=(7, 12, A.PINK if RNG.uniform() < 0.6 else ["#f2e9d8", "#f0c84a"]) if RNG.uniform() < 0.4 else None)
    # the bottom third: low shrubs only, smaller leaves near the camera
    for (x, n) in S.scatter(40, (-2600, -3300, 2800, -1850), min_dist=150, spacing=300):
        s_ = RNG.uniform(70, 120) * (0.85 if n < -2400 else 1.0)
        if HIDES(x, n, s_ * 1.3, top=s_ * 1.1):
            continue
        near = n < -2300
        B.leaf_cloud(mb("leaf"), RNG, (x, n, g1(x, n) + s_ * 0.4), (s_ * 1.35, s_ * 1.1, s_ * 0.55), int(s_ * (1.6 if near else 1.0)),
                     42 if near else 56, A.LEAF + A.LEAF_DARK[:2],
                     flower=(6, 11, A.PINK if RNG.uniform() < 0.5 else ["#f2e9d8", "#f0c84a"]) if RNG.uniform() < 0.45 else None)
    # the flower strip in front of the fence
    for (x, n) in [K.on_ring(d, 300) for d in np.linspace(217, 259, 10)]:
        s_ = RNG.uniform(70, 105)
        B.leaf_cloud(mb("leaf"), RNG, (x + RNG.uniform(-50, 50), n + RNG.uniform(-30, 30), g1(x, n) + s_ * 0.4),
                     (s_ * 1.4, s_ * 1.05, s_ * 0.55), int(s_ * 1.1), 48, A.LEAF, flower=(8, 11, A.PINK + ["#f2e9d8", "#f0c84a"]))
    for (x, n, k_) in ((-2700, -400, 4), (1500, 900, 3), (-900, 900, 4), (2900, 500, 4), (-1300, -1950, 3), (1900, -1750, 4)):
        if dist_at(x, n) > 60:
            A.mushrooms(B, mb, RNG, x, n, k_, g1)


def build_grass():
    def keep(x, n):
        ok = dist_at(x, n) > 26
        for (fx, fn, fr) in [(INN[0], INN[1], INN_R + 70)] + [(c[0], c[1], R + 90) for (c, R, *_r) in HUTS.values()]:
            ok &= np.hypot(x - fx, n - fn) > fr
        ok &= ~((np.abs(x - 2200) < 420) & (np.abs(n + 930) < 420))
        ok &= np.minimum(path_dist(x, n, GATE_ROAD), path_dist(x, n, WEST_ROAD)) > 200
        return ok

    def tall(x, n):
        return np.clip((dist_at(x, n) - 30) / 380.0, 0.45, 1.0) * np.where(n < -2300, 0.8, 1.0)
    A.grass(B, mb, RNG, (-4400, -3300, 4400, 2600), keep, gh, density=ARGS["grass"], tall=tall, weeds=0.6)


def build_litter():
    """What lies on the paving: fallen leaves, thatch strips blown off the roofs, pebbles, weeds in the joints."""
    k = 3400
    x, n = RNG.uniform(-2600, 2400, k), RNG.uniform(-1900, 900, k)
    ok = (dist_at(x, n) < 40) & (np.hypot(x - SHRINE[0], n - SHRINE[1]) > 360)
    # (the follow-up: thinned toward the plaza's middle, where they lay as thick as at the rim: an even scatter of
    # leaf-sized marks over the whole paving. They drift against the rim, as leaves do)
    ok &= np.random.default_rng(31) .uniform(0, 1, k) < np.clip(0.16 + 0.9 * np.clip((ellipse_e(x, n) - 0.5) / 0.5, 0, 1) ** 1.5, 0, 1)
    x, n = x[ok], n[ok]
    yaw = RNG.uniform(0, 2 * math.pi, len(x))
    B.leaves(mb("leaf"), np.stack([x, n, gh(x, n) + 6], -1), np.stack([np.cos(yaw), np.sin(yaw), np.zeros(len(x))], -1),
             np.broadcast_to(A.UP, (len(x), 3)) + RNG.normal(0, 0.25, (len(x), 3)), RNG.uniform(34, 74, len(x)), RNG.uniform(18, 38, len(x)),
             pick(RNG, ["#b99a4a", "#a8763e", "#c9b060", "#8a6a3c", "#9aa04a", "#6a4a2c", "#7a5a34", "#5a5a2e"], len(x), 0.12))
    k = 380
    x, n = RNG.uniform(-2400, 2300, k), RNG.uniform(-1800, 800, k)
    ok = (dist_at(x, n) < 30) & (np.hypot(x - SHRINE[0], n - SHRINE[1]) > 380)
    x, n = x[ok], n[ok]
    yaw = RNG.uniform(0, math.pi, len(x))
    Ld = np.stack([np.cos(yaw), np.sin(yaw), RNG.uniform(-0.05, 0.1, len(x))], -1)
    B.planks(mb("wood"), np.stack([x, n, gh(x, n) + 8], -1), Ld, np.cross(A.UP, Ld), RNG.uniform(40, 120, len(x)),
             RNG.uniform(10, 24, len(x)), 6, pick(RNG, A.WOOD_ROOF + A.WOOD_ROOF_OLD, len(x), 0.1), taper=RNG.uniform(0.3, 1.0, len(x)),
             rng=RNG)
    # weeds in the joints, thickest toward the rim (bare, the sunlit paving is the smoothest, brightest thing in the picture)
    k = 7000
    x, n = RNG.uniform(-2700, 2400, k), RNG.uniform(-1900, 1500, k)
    d = dist_at(x, n)
    e = ellipse_e(x, n)
    ok = (d < 1) & (RNG.uniform(0, 1, k) < 0.15 + 0.5 * np.clip((e - 0.6) / 0.4, 0, 1) + 0.4 * (B.fbm(x / 300.0 + 4, n / 300.0 + 8, 2, 91) > 0.6))
    ok &= np.hypot(x - SHRINE[0], n - SHRINE[1]) > 370
    ok &= np.hypot(x - PUMP[0], n - PUMP[1]) > 120
    x, n = x[ok], n[ok]
    per = 5
    T = len(x)
    ang = RNG.uniform(0, 2 * math.pi, (T, per))
    bx = (x[:, None] + np.cos(ang) * RNG.uniform(0, 14, (T, per))).ravel()
    bn = (n[:, None] + np.sin(ang) * RNG.uniform(0, 14, (T, per))).ravel()
    lean = np.stack([np.cos(ang).ravel(), np.sin(ang).ravel(), np.zeros(T * per)], -1) * RNG.uniform(0.4, 1.2, (T * per, 1))
    B.blades(mb("grass"), np.stack([bx, bn, gh(bx, bn)], -1), lean, RNG.uniform(18, 46, T * per), RNG.uniform(6, 10, T * per),
             np.repeat(pick(RNG, A.GRASS[:6] + ["#6f7a3c", "#7e8448"], T, 0.14), per, axis=0), RNG)
    # pebbles on the walk, edging stones along it
    k = 2400
    x, n = RNG.uniform(-2700, 2400, k), RNG.uniform(-2000, 1500, k)
    d = dist_at(x, n)
    ok = ((d < 1) | ((d > 25) & (d < 90) & (RNG.uniform(0, 1, k) < 0.5))) & (np.hypot(x - SHRINE[0], n - SHRINE[1]) > 360)
    x, n, d = x[ok], n[ok], d[ok]
    big = d > 1
    r = np.where(big[:, None], np.stack([RNG.uniform(34, 70, len(x)), RNG.uniform(28, 56, len(x)), RNG.uniform(14, 28, len(x))], -1),
                 np.stack([RNG.uniform(10, 26, len(x)), RNG.uniform(9, 22, len(x)), RNG.uniform(5, 11, len(x))], -1))
    B.blobs(mb("stone"), np.stack([x, n, gh(x, n) + 3], -1), r,
            np.where(big[:, None], pick(RNG, ["#7c746a", "#8a8074", "#6e7252", "#93877a"], len(x), 0.1),
                     pick(RNG, ["#c49a84", "#b88a74", "#d2ab94", "#a8907f"], len(x), 0.1)), RNG, lump=0.22, rings=4, segs=6)


# --------------------------------------------------------------------------- materials, light, render
MATS = {
    "wood": B.mat_wood(), "stone": B.mat_rough("stone", 2.4, 0.3), "bark": B.mat_bark(),
    "leaf": B.mat_leaf("leaf", 0.3), "leaf_dark": B.mat_leaf("leaf_dark", 0.2), "grass": B.mat_leaf("grass", 0.12),
    "needle": B.mat_leaf("needle", 0.08), "gobo": B.mat_leaf("gobo", 0.0), "ground": B.mat_ground(),
    "moss": B.mat_rough("moss", 9.0, 0.35, rough=0.95, bump=0.8, bump_dist=0.02),
    "metal": B.mat_rough("metal", 6.0, 0.2, rough=0.55, bump=0.3), "clay": B.mat_rough("clay", 4.0, 0.18, rough=0.7, bump=0.3),
    "cap": B.mat_rough("cap", 9.0, 0.16, rough=0.5, bump=0.2), "glow": A.mat_vc_emit(B, "glow", 1.5),
    "paint": B.mat_rough("paint", 9.0, 0.1, rough=0.6, bump=0.15),
    "water": A.mat_water(B), "glass": A.mat_glass(B), "cloth": A.mat_cloth(B),
    "shrine": B.mat_rough("shrine", 5.5, 0.45, rough=0.9, bump=0.9, bump_dist=0.04),
}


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
    ramp.color_ramp.elements[0].color = (*hexc("#0a1614"), 1)
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = (*hexc("#36584f"), 1)
    mid = ramp.color_ramp.elements.new(0.56)
    mid.color = (*hexc("#1a332c"), 1)
    L(nz.outputs[0], ramp.inputs[0])
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Strength"].default_value = 0.4
    L(ramp.outputs["Color"], e.inputs["Color"])
    L(e.outputs["Emission"], out.inputs["Surface"])
    return m


def main():
    build_ground()
    build_footprints()
    build_shrine()
    build_shrine_ground()
    build_inn()
    build_sign()
    build_oil()
    build_huts()
    build_pump()
    build_fence()
    build_lanterns()
    build_stall()
    build_woodpile()
    build_trees()
    build_bushes()
    build_grass()
    build_litter()
    build_furrow_more()
    build_foreground()
    for (mat, piece), m in MBS.items():
        m.build(f"{mat}_{piece}", MATS[mat], pass_index=piece)
    # THE LIGHT (the follow-up's). The first pass broke the sun into twenty small pools and an even dapple between them:
    # confetti, the shrine's pool no stronger than any other, and one on the inn's door, so its windows lit nothing. Now:
    # one great pool on the shrine and the plaza's middle (the story's centre reads first), one on each way out (the
    # gate lane's mouth and on up its road; the west lane's mouth), small ones on the pump and the stall; the inn's
    # front, the rims and the bottom third in leaf shade, so the inn's windows are the light there
    pools = [((120, -520), (980, 640)), ((1960, 480), (460, 600)), ((2140, 1900), (400, 720)), ((2120, 3300), (380, 700)),
             ((-2380, -1210), (430, 230)), ((760, 330), (280, 200)), ((2250, -900), (330, 260)), ((-2620, -150), (300, 260)),
             ((-900, -2420), (420, 220)), ((950, -2400), (430, 210)), ((2600, -2300), (380, 240)), ((-2700, -2500), (360, 230)),
             ((-2300, 3700), (520, 420)), ((300, 3900), (520, 400)), ((2700, 3500), (460, 360)), ((-600, 3300), (380, 300))]
    # (the last four light a few tree crowns at the back through gaps: shaded all over, the back was the flattest band)

    def shade(x, n):
        e = max(abs(x) / 3300.0, (n - 1800.0) / 2200.0, (-3200.0 - n) / 900.0)
        if any(((x - px) / rx) ** 2 + ((n - pn) / rn) ** 2 < 1.3 for (px, pn), (rx, rn) in pools):
            return e
        if ((x + 1650.0) / 1150.0) ** 2 + ((n - 520.0) / 780.0) ** 2 < 1.0:      # before the inn
            return 2.0
        if n < -2050.0 or ellipse_e(x, n) > 1.12 and n < -700.0:                 # the bottom third; the south rims
            return 2.0
        return e

    def sprinkle(x, n):
        d = ((x - 120.0) / 980.0) ** 2 + ((n + 520.0) / 640.0) ** 2
        return 0.2 if d < 0.7 else 1.0
    A.canopy(B, np.random.default_rng(909), SUN, pools, (-6000, -4400, 6000, 7000), MATS["gobo"], edge=shade, sprinkle=sprinkle)
    S.sun(direction=tuple(SUN), energy=8.5, colour=(1.0, 0.84, 0.68), sky="#a4b0aa", sky_strength=0.5)
    S.render()


main()

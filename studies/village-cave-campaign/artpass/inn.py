"""HM_INN (31603) -- the Lantern Inn, the ART PASS: the blockout's cut-away room rebuilt by the Vivi's-house render route.

    blender -b --factory-startup -P studies/village-cave-campaign/artpass/inn.py -- --tag art [--spp 160] [--res 100]
            [--glow 1] [--save_blend 0]

Same camera (out/inn/cam.json, the "int" camera, checked against the engine to under a game pixel before it renders),
same ground plan (plans/inn.py: the walkable floor, the door, every spot), the same seven front pieces at the same places
(the front wall stub and door posts 10, the counter 11, the near table 12, the far table 13, the stall's south half 14,
the beam and its two lanterns 15, the stall's north half 16: the plan's SHOP_SPLIT says why the stall is two). Only the
picture changes. Writes out/inn/render_<tag>.npz; ``finish.py --room inn`` turns it into the room's art.

It is staged as Vivi's room is (studies/field-painting/vivi-house/bl_room.py) and as the blockout stages it: the front of
the wall sawn down to a low stub so the camera sees in over it, the front wall and the front of the roof still there for
the LIGHT (seen by no camera), with the door and the inn's south windows cut in them, so the daylight comes in their shape.

THE STORY. The lamp-stone has gone dark; the village outside is unlit and the lamplighters light it by hand with oil.
The inn burns oil: it is the warm heart of a dark village. Every room upstairs is stacked with the lamplighters' oil cans
(the Innkeeper), and so is the landing, the space under the stair and the floor by the door; the village's lanterns hang
in the nook under the landing waiting to be filled. The daylight from the door and the windows is pale and thin; the warm
light is the inn's own: the hearth, the two lanterns on the beam, a lamp on the counter, on the stall and on a table.

IT IS THE INSIDE OF THE BUILDING THE SQUARE SHOWS (artpass/square.py build_inn): the same upright salmon boards with the
same rope band round them, the wall in the outside's two tiers (the lower storey's boards, a plate where the upper storey
starts, the upper boards above it darker with lamp smoke); the double door, its leaves standing open (outward since the
follow-up), sawn off as the posts are, and a flower box under each of the two front windows on the stub's outside face; the hearth's chimney going out as the crooked stovepipe the hat
shows on its east side (the hearth is on the west wall: the pipe crosses the back of the roof to get there); the stair up
to the upper storey. The windows: every one the square shows is in the south half of the drum, which the cut-away saws
off, so they are in the light shell, where they are outside, and come in as light (the two at the drum's sides, -10 and
-170 degrees, would stand on the wall the camera sees: the west one is where the hearth's chimney is, the east one behind
the stall's south post at the frame's edge, so both are left as wall). Round the back, which the square's camera never
sees, the same two kinds (a square window of the lower storey, a round one of the upper) look out on the dark wood.

THE FOLLOW-UP PASS (Fable 5.2; the README's *Lantern Inn*, its follow-up part). The light is pools round lamps and the
roof falls off into the dark (the beam lanterns halved and shaded from above, the low lamps stronger, the front outside
in leaf shade with the door's light on the step); the hearth is random-coursed fieldstone turned toward the camera, its
fire's light inside it (``rubble``); the roof's straw runs long between a few purlins under nineteen rafters; the double
door stands open OUTWARD either side of the doorstep; the two front lower windows and their flower boxes are where the
square's follow-up moved them (30 degrees west and 36 east of the door, a fifth bigger: ``LOW_WINDOWS``), and the
lamplighters' cans stand by the wall east of the door as on the square; the stall has a lit lantern under its awning
and a half door across its south end, which the Shopkeeper stands behind as the camera sees him.

``--glow 0`` renders the same scene without the two lanterns' halos (their glass, flames and light stay): finish.py
``--unlit`` makes the halos additive light layers at the beam's depth, so a walker behind a lantern, over whom the
lantern itself is drawn (piece 15), has its glow drawn over him too (see the README, *Lantern Inn*).
"""
import json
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
hexc, pick, unit = B.hexc, B.pick, B.unit
UP = A.UP

ARGS = {"grass": 1.0, "glow": 1.0, "sun": 1.0, "fill": 1.0, "lamps": 1.0}
_argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for i in range(0, len(_argv) - 1, 2):
    k = _argv[i].lstrip("-")
    if k in ARGS:
        ARGS[k] = float(_argv[i + 1])
GLOW = ARGS["glow"] > 0

S = BB.Stage("inn")
RNG = np.random.default_rng(31603)
R = S.room.plan()                         # the plan module: its constants place everything below
RF, WH, ZC, DH = R.RF, R.WALL_H, R.ZC, R.DOOR_HALF
PIECE = {name: pid for pid, (name, _foot) in S.plan.pieces.items()}
PROJECT, HIDES = A.occluder(S)
CENTRE = np.array([0.0, ZC, 0.0])
BACK0, BACK1 = math.radians(-4.0), math.radians(184.0)    # the arc of wall and roof the camera sees
ROOF = [(RF + 70, WH - 20), (RF * 0.82, 1150.0), (RF * 0.55, 1600.0), (RF * 0.3, 2100.0), (60.0, 2700.0)]   # the blockout's
PR = np.array(ROOF)
STOREY, ROPE_H = 600.0, 420.0             # where the upper storey's boards start; the rope band (the outside's, inside)
SUN = B.unit(np.array([0.48, 0.42, -0.77]))      # the square's sun: from the south-west, so the door's light falls north-east
CAM = np.array([S.cam["ff9"]["pos"][0], S.cam["ff9"]["pos"][2], S.cam["ff9"]["pos"][1]])    # (east, north, up)

MBS = {}


def mb(mat, piece=0):
    return MBS.setdefault((mat, piece), B.MB())


def Wp(x, n, h=0.0):
    """Room coordinates (east, north, up) -> world."""
    return np.array([float(x), float(n) + ZC, float(h)])


def Wa(pts):
    p = np.array(pts, float)
    p[..., 1] += ZC
    return p


def polar(deg, r, c=(0.0, 0.0)):
    a = math.radians(deg)
    return (c[0] + r * math.cos(a), c[1] + r * math.sin(a))


def radial(deg):
    a = math.radians(deg)
    return np.array([math.cos(a), math.sin(a), 0.0]), np.array([-math.sin(a), math.cos(a), 0.0])


def roof_r(h):
    return float(np.interp(h, PR[:, 1], PR[:, 0]))


def hides(x, n, r, top, up=0.0):
    """The occluder test in room coordinates."""
    return HIDES(x, n + ZC, r, top=top, up=up)


# --------------------------------------------------------------------------- outside: the square's ground at the door
def height(d, x, n):
    """The blockout's land, unchanged: under the floor, and a gentle rise beyond the wall."""
    r = np.hypot(x, n - ZC)
    outside = np.clip((d - 150) / 1400.0, 0, 1) * 140 + 25 * np.sin(x / 290.0) * np.cos(n / 330.0) * np.clip((d - 200) / 300, 0, 1)
    return np.where(r < RF + 70, -30.0, outside)


GSTEP = 40.0
GXS = np.arange(-4200, 4201, GSTEP)
GNS = np.arange(-4200, 3601, GSTEP)
NPZ = S.npz
X0, Z0, CELL = float(NPZ["x0"]), float(NPZ["z0"]), float(NPZ["cell"])
DIST = NPZ["dist"]


def dist_at(x, n):
    H, W = DIST.shape
    i = np.clip(((np.asarray(n, float) - Z0) / CELL).astype(int), 0, H - 1)
    j = np.clip(((np.asarray(x, float) - X0) / CELL).astype(int), 0, W - 1)
    return DIST[i, j]


def build_ground():
    """The square at the inn's door: its paving on the path out from the doorstep (worn through to earth in patches), the
    trodden earth round the wall's foot, grass beyond, the wood's floor further out in shade."""
    Xg, Ng = np.meshgrid(GXS, GNS)
    D = dist_at(Xg, Ng)
    Hh = height(D, Xg, Ng)
    rr = np.hypot(Xg, Ng - ZC)
    nn = Ng - ZC                                              # room north
    w = 300 + np.clip(-nn - RF, 0, None) * 0.55
    # (the follow-up: the paving was one even band across the bottom. Its edge is ragged now, grass and earth biting
    # into it, and it is worn through to earth in more places)
    rag_ = (B.fbm(Xg / 170.0 + 21, Ng / 170.0 + 5, 3, 41) - 0.5) * 260.0
    path = np.clip(0.5 + (w - 40 - np.abs(Xg) + rag_) / 110.0, 0, 1) * (nn < -RF + 30)
    worn = np.clip((B.fbm(Xg / 260.0 + 3, Ng / 260.0 + 7, 3, 17) - 0.52) * 4.0, 0, 1)
    m = path * (1 - 0.7 * worn)
    moss = B.fbm(Xg / 420.0 + 2, Ng / 420.0 + 9, 4, 3)
    base = np.where((moss > 0.55)[..., None], hexc("#44542e"), hexc("#38462c"))
    bare = np.clip((B.fbm(Xg / 300.0 + 30, Ng / 300.0, 3, 8) - 0.6) * 5, 0, 1)[..., None]
    col = base * (1 - bare) + hexc("#946a58") * bare
    mott = B.fbm(Xg / 160.0 + 11, Ng / 160.0 + 3, 3, 61)[..., None]
    earth = hexc("#8a6450") * (1 - mott) + hexc("#74523f") * mott
    trod = np.clip(1 - (rr - RF - 80) / 170.0, 0, 1)[..., None] * 0.8
    trod = np.maximum(trod, path[..., None])
    col = col * (1 - trod) + earth * trod
    far = np.clip((rr - 2100.0) / 900.0, 0, 1)[..., None]
    col = col * (1 - 0.6 * far)
    col = np.where((rr < RF + 40)[..., None], hexc("#1c1614"), col)
    v = np.stack([Xg, Ng, Hh], -1).reshape(-1, 3)
    Wn, Hn = len(GXS), len(GNS)
    idx = np.arange(Wn * Hn).reshape(Hn, Wn)
    q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
    mb("ground").add(v, col.reshape(-1, 3), quads=q, uv=np.stack([m.ravel(), np.zeros(m.size)], -1), smooth=True)
    S.ground_sampler = (GXS, GNS, Hh)


def gh(x, n):
    _xs, _ns, Z = S.ground_sampler
    x, n = np.asarray(x, float), np.asarray(n, float)
    fx = np.clip((x - GXS[0]) / GSTEP, 0, len(GXS) - 1.001)
    fn = np.clip((n - GNS[0]) / GSTEP, 0, len(GNS) - 1.001)
    i, j = fn.astype(int), fx.astype(int)
    u, w = fx - j, fn - i
    return Z[i, j] * (1 - u) * (1 - w) + Z[i, j + 1] * u * (1 - w) + Z[i + 1, j] * (1 - u) * w + Z[i + 1, j + 1] * u * w


def build_outside():
    """Round the inn: the doorstep and the outside's two step stones, its footing stones, grass and a few flowers along the
    wall's foot (low: the bottom of the picture keeps to grass), and the wood round the back and the top corners."""
    # the doorstep: worn boards out over the path
    f = mb("wood")
    for k, (n0, wd) in enumerate(((-RF - 70, 2 * DH + 70), (-RF - 175, 2 * DH + 40))):
        xs = np.linspace(-wd / 2, wd / 2, 6)[:-1] + wd / 10
        B.planks(f, Wa([(x, n0 - 52, -14 - 4 * k) for x in xs]), (0, 1, 0), (1, 0, 0), 104, wd / 5 - 6, 18,
                 pick(RNG, ["#c49a78", "#b48a68", "#a87c5e", "#bc9070"], 5, 0.06), rng=RNG)
    # footing stones round the outside of the wall (house(footing=True)'s, at this wall's size)
    a = np.linspace(0, 2 * math.pi, 120, endpoint=False) + RNG.uniform(-0.02, 0.02, 120)
    a = a[A.from_south(a) > math.asin((DH + 60) / RF)]
    c = np.stack([np.cos(a) * (RF + 76), np.sin(a) * (RF + 76), RNG.uniform(-36, -20, len(a))], -1)
    r = np.stack([RNG.uniform(55, 85, len(a)), RNG.uniform(45, 65, len(a)), RNG.uniform(34, 56, len(a))], -1)
    B.blobs(mb("stone"), Wa(c), r, pick(RNG, A.STONE_GREY, len(a), 0.1) * 0.85, RNG, lump=0.2)
    # grass beyond the trodden earth, low near the camera
    def keep(x, n):
        rr_ = np.hypot(x, n - ZC)
        on_path = (np.abs(x) < 330 + np.clip(-(n - ZC) - RF, 0, None) * 0.55) & ((n - ZC) < -RF + 30)
        return (rr_ > RF + 190) & ~on_path

    def tall(x, n):
        return np.where(n - ZC < -RF - 200, 0.34, 0.6)
    A.grass(B, mb, RNG, (-3200, -2800 + ZC, 3200, 2200 + ZC), keep, gh, density=ARGS["grass"], tall=tall, weeds=0.6)
    # flowers and low shrubs along the wall's foot, either side of the door, and mushrooms
    for deg in list(np.linspace(-150, -116, 4)) + list(np.linspace(-64, -30, 4)):
        x, n = polar(deg + RNG.uniform(-3, 3), RF + 200)
        s_ = RNG.uniform(40, 60)
        B.leaf_cloud(mb("leaf"), RNG, Wp(x, n, float(gh(x, n + ZC)) + s_ * 0.35), (s_ * 1.3, s_ * 1.0, s_ * 0.5), int(s_ * 0.9), 44,
                     A.LEAF + A.LEAF_DARK[:2], flower=(6, 10, A.PINK if RNG.uniform() < 0.5 else ["#f2e9d8", "#f0c84a"]))
    for (x, n, k_) in ((-900, -1500, 4), (950, -1450, 3)):
        A.mushrooms(B, mb, RNG, x, n + ZC, k_, lambda x_, n_: float(gh(x_, n_)))
    # the wood: trunks and foliage round the back and the sides, none between the camera and the room
    rng = np.random.default_rng(88)
    for _ in range(22):
        ta = rng.uniform(0, 2 * math.pi)
        if A.from_south(ta) < 0.95:
            continue
        tr = rng.uniform(2000, 3300)
        base = Wp(math.cos(ta) * tr, math.sin(ta) * tr, -40.0)
        lean = rng.normal(0, 90, 2)
        rad = rng.uniform(170, 290)
        pts = B.smooth_path(np.array([base, base + (lean[0] * 0.3, lean[1] * 0.3, 1100), base + (lean[0], lean[1], 2800),
                                      base + (lean[0] * 1.8, lean[1] * 1.8, 5200)]), 4)
        B.tube(mb("bark"), pts, rad * np.linspace(1.5, 0.75, len(pts)), A.pick_one(B, rng, A.BARK, 0.06) * 0.7, sides=10, rng=rng)
    for _ in range(80):
        ta = rng.uniform(0, 2 * math.pi)
        if A.from_south(ta) < 1.1:
            continue
        tr = rng.uniform(1500, 3200)
        s2 = rng.uniform(360, 620)
        B.leaf_cloud(mb("leaf_dark"), rng, Wp(math.cos(ta) * tr, math.sin(ta) * tr, rng.uniform(300, 3600)), (s2 * 1.3, s2 * 1.1, s2 * 0.7),
                     int(s2 * 0.7), rng.uniform(90, 125), A.LEAF_DARK, droop=0.45)
    for _ in range(26):                                      # bushes round the wall, behind and beside (seen through the windows)
        ta = rng.uniform(0, 2 * math.pi)
        if A.from_south(ta) < 1.5:
            continue
        tr = rng.uniform(RF + 260, RF + 900)
        s_ = rng.uniform(150, 280)
        x, n = math.cos(ta) * tr, math.sin(ta) * tr
        B.leaf_cloud(mb("leaf_dark" if rng.uniform() < 0.6 else "leaf"), rng, Wp(x, n, s_ * 0.45), (s_ * 1.2, s_, s_ * 0.75), int(s_ * 0.8),
                     70, A.LEAF_DARK + A.LEAF[:2])
    build_doorway_outside()
    bd = B.MB()
    B.lathe(bd, [(4300, -300), (4300, 7000)], tuple(CENTRE), (1, 1, 1), segs=40)
    bd.build("backdrop", mat_backdrop_dark(), shadow=False)


def build_doorway_outside():
    """Before the door (the follow-up's): what the square's follow-up put there, and what makes the bottom of the picture
    the square at the inn's door and not a band of paving. The lamplighters' oil stands by the wall east of the door, as
    the square has it: cans and a drum, one on its side, empty (front piece 10: they stand between the camera and a
    walker inside the stub). Fallen leaves lie drifted against the wall's foot and along the path's edges, thin in its
    middle, as on the square."""
    pid = PIECE["front"]
    rng = np.random.default_rng(4040)
    # (at the square's sizes, 130 to 240 tall, this near the camera they were the biggest things in the picture and hid
    # the door's east leaf: they are the inside's cans, a little bigger, and stand east of the leaf)
    for (deg, r_, h, r) in ((-68.0, 1262, 150, 44), (-64.5, 1290, 118, 36), (-62.0, 1352, 168, 50), (-60.0, 1268, 132, 40),
                            (-57.0, 1300, 110, 34), (-57.5, 1385, 142, 44)):
        x, n = polar(deg, r_)
        A.oil_can(B, mb, rng, Wp(x, n, float(gh(x, n + ZC))), h=float(h), r=float(r), piece=pid)
    x, n = polar(-66.0, 1440)                                    # one on its side, empty: a dark mouth
    col = A.pick_one(B, rng, A.OIL_TIN, 0.06)
    ax = unit(np.array([0.9, -0.4, 0.0]))
    c = Wp(x, n, float(gh(x, n + ZC)) + 36.0)
    B.tube(mb("metal", pid), [c - ax * 62, c + ax * 62], 38, col, sides=10, rng=rng)
    B.blobs(mb("stone", pid), [c + ax * 64], (6, 28, 28), hexc("#1a1614"), rng, lump=0.02)
    # fallen leaves
    k = 520
    lx = rng.uniform(-1500, 1500, k)
    ln = rng.uniform(-RF - 1700, -RF - 60, k)
    w = 300 + np.clip(-ln - RF, 0, None) * 0.55
    edge = np.exp(-((np.abs(lx) - w) / 170.0) ** 2) + np.exp(-((np.hypot(lx, ln) - RF - 150) / 90.0) ** 2)
    ok = (rng.uniform(0, 1, k) < 0.12 + 0.88 * np.clip(edge, 0, 1)) & (np.hypot(lx, ln) > RF + 80) & ~((np.abs(lx) < 150) & (ln > -RF - 400))
    lx, ln = lx[ok], ln[ok]
    k = len(lx)
    a = rng.uniform(0, 2 * math.pi, k)
    base = np.stack([lx, ln + ZC, gh(lx, ln + ZC) + 5.0], -1)
    axis = np.stack([np.cos(a), np.sin(a), rng.uniform(-0.05, 0.25, k)], -1)
    nrm = unit(np.stack([rng.normal(0, 0.25, k), rng.normal(0, 0.25, k), np.ones(k)], -1))
    B.leaves(mb("leaf"), base, unit(axis), nrm, rng.uniform(34, 62, k), rng.uniform(20, 34, k),
             pick(rng, ["#b08a3a", "#c49a44", "#9a6a30", "#8a5a2c", "#a8803a", "#7a6a34", "#c8a850"], k, 0.08))


# --------------------------------------------------------------------------- the room: floor, wall, roof, light shell
def build_floor():
    """Boards east-west, worn paler where feet go (the door to the counter and the stall, round the tables), darker by the
    walls; the dark under them; the braided rug in the middle (the blockout's, its rings)."""
    f = mb("wood")
    w = 112.0
    for n in np.arange(-RF + w / 2 - 20, RF, w):
        half = math.sqrt(max((RF + 14) ** 2 - n ** 2, 0.0))
        if half < 60:
            continue
        x = -half
        while x < half - 30:
            ln = min(RNG.uniform(430, 940), half - x)
            cx = x + ln / 2
            r_ = math.hypot(cx, n)
            wear = math.exp(-((abs(cx) - 0.0) / 380.0) ** 2) * (n < 300) + 0.6 * math.exp(-(math.hypot(cx - 500, n + 100) / 420.0) ** 2) \
                + 0.6 * math.exp(-(math.hypot(cx + 380, n - 300) / 380.0) ** 2)
            tone = (0.86 + 0.16 * min(wear, 1.0)) * (1.0 - 0.18 * np.clip((r_ - 700) / 380.0, 0, 1))
            col = A.pick_one(B, RNG, ["#b98363", "#a87456", "#c4906c", "#9c6a4e", "#b07a5a", "#cc9a76", "#a47052"], 0.07) * tone
            B.planks(f, Wp(x + 2.5, n, -10), (1, 0, 0), (0, 1, 0), ln - 5, w - 5, 20, col, segs=1, rng=RNG)
            x += ln
    B.lathe(mb("stone"), [(0.5, -24), (RF + 60, -24)], tuple(CENTRE), hexc("#1c1614"), segs=48)
    # the rug: braided rings, a fringe of tufts
    x, n, r = 10.0, -330.0, 320.0
    cl = mb("cloth")
    for r0, r1, cc in ((0.5, 60, "#d8b45a"), (60, 130, "#a8402f"), (130, 190, "#e2d4bc"), (190, 250, "#3f6a8a"), (250, r, "#a8402f")):
        rings = max(2, int((r1 - r0) / 22))
        for k in range(rings):
            ra, rb = r0 + (r1 - r0) * k / rings, r0 + (r1 - r0) * (k + 1) / rings
            B.lathe(cl, [(max(ra, 0.5), 4), ((ra + rb) / 2, 7), (rb, 4)], tuple(Wp(x, n)), hexc(cc) * (0.94 + 0.12 * (k % 2)), segs=40)
    a = np.linspace(0, 2 * math.pi, 110, endpoint=False)
    base = np.stack([x + np.cos(a) * r, n + np.sin(a) * r, np.full(len(a), 4.0)], -1)
    d = np.stack([np.cos(a), np.sin(a), np.zeros(len(a))], -1)
    B.planks(cl, Wa(base), d, np.cross(UP, d), RNG.uniform(18, 30, len(a)), 9, 3, hexc("#e2d4bc"), rng=RNG)


LOW_WINDOWS = (-120.0, -54.0)             # the two front lower windows, where the square's follow-up has them (30 W, 36 E of the door)
WINDOWS_BACK = [(47.0, 470.0, 78.0, 92.0, "square"), (68.0, 742.0, 60.0, 60.0, "round")]   # bearing, centre h, half-w, half-h


def build_wall():
    wins = WINDOWS_BACK
    openings = [(deg, hw + 8, hc - hh - 6, hc + hh + 6) for (deg, hc, hw, hh, _k) in wins]
    upper = ["#93604a", "#8a5a48", "#9a6a52", "#865a46", "#7a5040"]           # the same boards, darkened by lamp smoke
    outer = ["#9a6a55", "#8a5a4a", "#a8684f", "#8b8378", "#7a5a4a"]          # the stub's outside face, weathered
    A.cutaway_wall(B, mb, RNG, CENTRE, RF, WH, DH, front_piece=PIECE["front"], staves=72, inner=A.WOOD_PLANK, outer=outer,
                   storey=STOREY, upper=upper, openings=openings)
    # the dark outside of the wall round the back, the plate along its top, the plate at the upper storey, the rope band
    B.lathe(mb("stone"), [(RF + 46, -20), (RF + 46, WH)], tuple(CENTRE), hexc("#241c1a"), segs=40, arc=(BACK0, BACK1))
    B.tube(mb("wood"), Wa(_ring(RF + 12, WH + 6, BACK0, BACK1, 60)), 30, hexc("#6a4632"), sides=7, rng=RNG)
    B.tube(mb("wood"), Wa(_ring(RF - 4, STOREY, BACK0 + 0.25, BACK1 - 0.25, 60)), 20, hexc("#5a3a2c"), sides=6, rng=RNG)
    for t in np.linspace(BACK0 + 0.3, BACK1 - 0.3, 17):        # the upper floor's joist ends along the plate
        rd, tg = radial(math.degrees(t))
        B.planks(mb("wood"), Wp(0, 0, 0) + rd * (RF - 30) + UP * (STOREY - 22) - tg * 20, tg, UP, 40, 44, 50, A.pick_one(B, RNG, A.WOOD_DARK, 0.06), rng=RNG)
    for (t0, t1) in [(BACK0 + 0.03, BACK1 - 0.03)]:              # the rope band
        B.rope(mb("wood"), Wa(_ring(RF - 8, ROPE_H, t0, t1, 70) + np.array([0, 0, 1]) * 6 * np.sin(np.linspace(t0, t1, 70) * 5)[:, None]),
               24, hexc(A.ROPE), rng=RNG)
    for (deg, hc, hw, hh, kind) in wins:
        window(deg, hc, hw, hh, kind)


def _ring(r, h, a0, a1, n=48):
    a = np.linspace(a0, a1, n)
    return np.stack([np.cos(a) * r, np.sin(a) * r, np.full(n, float(h))], -1)


def window(deg, hc, hw, hh, kind):
    """A window seen from inside: its frame (round or square), a sill, the glazing bars, the outdoor light beyond."""
    rd, tg = radial(deg)
    c = Wp(0, 0, hc) + rd * (RF - 2)
    w = mb("wood")
    if kind == "round":
        t = np.linspace(0, 2 * math.pi, 26)
        ring = c[None, :] + np.cos(t)[:, None] * tg * hw + np.sin(t)[:, None] * UP * hh
        B.tube(w, ring, 22, hexc("#4a3226"), sides=7, cap=False, rng=RNG)
        B.tube(w, ring + rd * 30, 16, hexc("#3a281e"), sides=6, cap=False, rng=RNG)          # its depth through the wall
        for d in (tg * hw, UP * hh):
            B.tube(w, [c - d, c + d], 8, hexc("#4a3226"), sides=5, rng=RNG)
    else:
        for (p, q, rad) in ((c - tg * hw - UP * hh, c - tg * hw + UP * hh, 18), (c + tg * hw - UP * hh, c + tg * hw + UP * hh, 18),
                            (c - tg * (hw + 20) + UP * hh, c + tg * (hw + 20) + UP * hh, 22)):
            B.tube(w, [p, q], rad, hexc("#4a3226"), sides=6, rng=RNG)
        B.planks(w, c - tg * (hw + 34) - UP * (hh + 12) - rd * 30, tg, rd, 2 * hw + 68, 70, 20, hexc("#5a3a2c"), rng=RNG)   # the sill
        for d in (tg * hw, UP * hh):
            B.tube(w, [c - d, c + d], 7, hexc("#4a3226"), sides=5, rng=RNG)
        # its shutters, open back against the wall inside
        for sgn in (-1, 1):
            p0 = c + tg * sgn * (hw + 26) - UP * hh - rd * 14
            B.planks(w, p0, UP, tg * sgn, 2 * hh, hw * 0.95, 14, A.pick_one(B, RNG, A.WOOD_PLANK, 0.08), rng=RNG)
            B.planks(w, p0 + UP * hh * 0.5 - rd * 8, tg * sgn, UP, hw * 0.9, 20, 8, hexc("#3a2a22"), rng=RNG)


def build_shell():
    """The front of the wall and roof for the light only: the door and the inn's south windows cut in it where the square
    shows them (square.py build_inn: four lower ones at -120, -54, -170 and -10 degrees, the upper storey's round ones at
    -154, -122, -90, -58 and -26), and the back windows' holes through the dark outside of the wall."""
    # (the follow-up: the square's follow-up moved its two front lower windows to 30 degrees west and 36 east of the door
    # and made every lower one a fifth bigger; the light comes in where the outside now has them)
    holes = [(d, 380.0, 91.0, 110.0) for d in LOW_WINDOWS + (-170.0, -10.0)] + [(d, 760.0, 60.0, 60.0) for d in (-154.0, -122.0, -90.0, -58.0, -26.0)]
    sh = B.MB()
    A.cutaway_shell(B, sh, CENTRE, RF, WH, DH, ROOF, holes=holes, door_h=430.0)
    sh.build("light_shell", MATS["stone"], camera=False)


def build_roof():
    # (the follow-up: a batten every 105 over short straw read as a lattice over a third of the picture. Now the straw
    # runs long down the slope between three purlins, dark and close in colour, and the rafters are the roof's drawing:
    # more of them, paler than the straw, so they read as beams fanning up into the dark)
    A.thatch_inside(B, mb, RNG, CENTRE, ROOF, strips=2.1, rafters=19, battens=330.0,
                    colours=("#2e211b", "#35261e", "#2a1e19", "#3a2a20"), rafter_cols=["#6a4632", "#5e3e2e", "#74503a"])
    # what hangs from the rafters at the back, high (bundles of herbs drying, a string of onions): clear of every walker
    for (deg, h, cols) in ((150, 1080, A.LEAF), (138, 1120, ["#8a8a4a", "#a09a52", "#6f7a40"]), (62, 1110, ["#b08a4a", "#9a7a3a", "#c9a85c"]),
                           (48, 1070, A.LEAF), (130, 1180, ["#a8583a", "#b5653f", "#8a4a32"])):
        x, n = polar(deg, roof_r(h + 120) - 70)
        top = Wp(x, n, h + 120)
        B.tube(mb("wood"), [top, top - UP * 110], 3, hexc("#c9b58a"), sides=4, rng=RNG)
        B.leaf_cloud(mb("leaf"), RNG, top - UP * 170, (44, 44, 80), 40, 46, cols, droop=1.3)


def build_beam():
    """Front piece 15: the beam across the room under the roof, the two lanterns hung from it (lit: the inn burns oil), and
    a bundle of herbs and a coil of wick on its hooks. Returns the lanterns' glass centres."""
    pid = PIECE["hanging"]
    BN, BH = 100.0, 1200.0
    bx = math.sqrt(max(roof_r(BH) ** 2 - BN ** 2, 0)) + 40
    B.tube(mb("wood", pid), B.smooth_path(Wa([(-bx, BN, BH), (-bx / 2, BN + 6, BH + 8), (0, BN - 4, BH + 4), (bx / 2, BN + 4, BH + 10), (bx, BN, BH)]), 4),
           34, A.pick_one(B, RNG, ["#5a3a2c", "#63402f"], 0.05), sides=9, rng=RNG)
    glass = []
    for lx in (-380.0, 380.0):
        hook = Wp(lx, BN, BH - 34)
        B.tube(mb("metal", pid), [hook, hook - UP * 30 + np.array([0, -12, 0])], 7, hexc("#2c2c30"), sides=4, rng=RNG)
        g = A.dark_lantern(B, mb, RNG, hook - UP * 30, chain=250.0, scale=1.15, piece=pid, glass="lamp_glass", glass_col="#e8661a", flame="flame")
        glass.append(g)
        # (the follow-up: the glass hid its flame and the lantern was one flat pale block. The pane is deep orange now
        # with a paler heart toward the camera, as the square's lit windows are: a flame behind glass)
        tc = unit(CAM - g)
        for (f, col, off) in ((1.0, "#ff9a38", 50.0), (0.55, "#ffd080", 56.0)):
            B.blobs(mb("pane", pid), [g + tc * off * 1.15 - UP * 6], (32 * f, 12 * f, 42 * f), hexc(col), RNG, lump=0.02, rings=4, segs=8)
    for (lx, kind) in ((-130.0, "herbs"), (170.0, "herbs")):
        hook = Wp(lx, BN, BH - 34)
        if kind == "herbs":
            B.tube(mb("wood", pid), [hook, hook - UP * 90], 3, hexc("#c9b58a"), sides=4, rng=RNG)
            B.leaf_cloud(mb("leaf", pid), RNG, hook - UP * 150, (40, 40, 74), 36, 44, ["#8a8a4a", "#a09a52", "#6f7a40"], droop=1.3)
        else:                                                   # a coil of lamp wick on a peg
            t = np.linspace(0, 6 * math.pi, 60)
            coil = hook - UP * 70 + np.stack([np.cos(t) * 34, np.full(60, -10.0), np.sin(t) * 34 + t * 1.2], -1) * np.array([1, 1, 1])
            B.tube(mb("cloth", pid), coil, 5, hexc("#e2d4bc"), sides=4, cap=False, rng=RNG)
    return glass


# --------------------------------------------------------------------------- the inn counter (front piece 11)
def build_counter():
    pid = PIECE["counter"]
    C, CR = R.COUNTER_C, R.COUNTER_R
    t0, t1 = R.COUNTER_T
    ts = np.linspace(t0, t1, 34)
    w = mb("wood", pid)
    for t in ts[:-1] + (ts[1] - ts[0]) / 2:                   # the front: upright boards over a dark core
        rd, tg = radial(t)
        p = Wp(*polar(t, CR + R.COUNTER_HALF, C))
        seg = 2 * math.pi * (CR + R.COUNTER_HALF) * (ts[1] - ts[0]) / 360.0
        B.planks(w, p - UP * 10, UP, tg, 250, seg * 0.94, 16, A.pick_one(B, RNG, A.WOOD_PLANK, 0.08), rng=RNG)
    B.lathe(mb("stone", pid), [(CR + R.COUNTER_HALF - 10, 0), (CR + R.COUNTER_HALF - 10, 240)], tuple(Wp(*C)), hexc("#2a1c16"), segs=34,
            arc=(math.radians(t0), math.radians(t1)))
    B.lathe(mb("stone", pid), [(CR - R.COUNTER_HALF, 0), (CR - R.COUNTER_HALF, 240)], tuple(Wp(*C)), hexc("#2a1c16"), segs=34,
            arc=(math.radians(t0), math.radians(t1)))
    # the top: a thick board with a rounded front edge, the kick board, a moulding under the top, two carved lanterns
    B.lathe(w, [(CR - R.COUNTER_HALF + 2, 236), (CR + R.COUNTER_HALF + 22, 236), (CR + R.COUNTER_HALF + 30, 248), (CR + R.COUNTER_HALF + 22, 262),
                (CR - R.COUNTER_HALF + 2, 262)], tuple(Wp(*C)), hexc("#b07a56"), segs=40, arc=(math.radians(t0 - 1), math.radians(t1 + 1)))
    B.lathe(w, [(CR + R.COUNTER_HALF + 4, 0), (CR + R.COUNTER_HALF + 10, 8), (CR + R.COUNTER_HALF + 10, 34), (CR + R.COUNTER_HALF + 4, 36)],
            tuple(Wp(*C)), hexc("#4a3226"), segs=40, arc=(math.radians(t0), math.radians(t1)))
    B.lathe(w, [(CR + R.COUNTER_HALF + 4, 214), (CR + R.COUNTER_HALF + 14, 222), (CR + R.COUNTER_HALF + 4, 230)],
            tuple(Wp(*C)), hexc("#5a3a2c"), segs=40, arc=(math.radians(t0), math.radians(t1)))
    for t in (-80.0, 0.0):                                    # a lantern carved in a panel on the front, the inn's sign
        rd, tg = radial(t)
        p = Wp(*polar(t, CR + R.COUNTER_HALF + 10, C), 130)
        B.planks(w, p - tg * 50 - UP * 50, tg, UP, 100, 100, 6, hexc("#7a4c36"), rng=RNG)
        B.planks(w, p - tg * 18 - UP * 30 + rd * 4, UP, tg, 56, 36, 4, hexc("#d8a24a"), rng=RNG)
        B.planks(w, p - tg * 26 + UP * 28 + rd * 4, tg, UP, 52, 14, 4, hexc("#3a2a22"), rng=RNG)
    top = 262.0
    # on it: the ledger open, the bell, the lit lamp (the Innkeeper is at -45 deg about the counter's centre), cans of oil
    p = Wp(*polar(-62, CR + 8, C), top)
    rd, tg = radial(-62 + 90)
    for s in (-1, 1):
        B.planks(mb("paper", pid), p + tg * s * 34 - rd * 50 + UP * 4, rd, unit(tg + UP * 0.06 * s), 100, 64, 6, hexc("#efe6cf"), rng=RNG)
    B.planks(mb("cloth", pid), p - rd * 54 - tg * 70 + UP * 1, rd, tg, 108, 140, 4, hexc("#6a3a5a"), rng=RNG)
    p = Wp(*polar(-28, CR + 10, C), top)
    B.lathe(mb("metal", pid), [(28, 0), (24, 26), (10, 40), (4, 50)], tuple(p), hexc("#c9a85c"), segs=12, close_top=True)
    lamps = [A.oil_lamp(B, mb, RNG, Wp(*polar(-6, CR + 4, C), top), scale=1.0, piece=pid)]
    for (t, hh) in ((14, 110), (21, 95), (-104, 120), (-96, 90)):
        A.oil_can(B, mb, RNG, Wp(*polar(t, CR + RNG.uniform(-10, 10), C), top), h=hh, r=30, piece=pid)
    p = Wp(*polar(-40, CR - 20, C), top)
    for k in range(3):                                        # a little stack of brass room keys on their tags
        B.planks(mb("metal", pid), p + np.array([k * 14 - 14, k * 8, 2 + k * 3]), unit((1, 0.3 * k, 0)), (0, 1, 0), 46, 10, 4, hexc("#b8943a"), rng=RNG)
    return lamps


def build_behind_counter():
    """The wall behind the Innkeeper: shelves of jars and bottles and oil cans, an oil cask on its cradle with a tap, the
    board of the rooms' keys (every hook full: no room is free)."""
    for k, hs_ in enumerate((260.0, 470.0)):
        for t in np.linspace(118, 154, 7):
            rd, tg = radial(t)
            p = Wp(0, 0, hs_) + rd * (RF - 40)
            B.planks(mb("wood"), p - tg * 48, tg, -rd, 100, 84, 18, hexc("#7a5238"), rng=RNG)
        for t in np.linspace(120, 152, 4):
            rd, tg = radial(t)
            B.tube(mb("wood"), [Wp(0, 0, hs_ - 10) + rd * (RF - 6), Wp(0, 0, hs_ - 70) + rd * (RF - 6), Wp(0, 0, hs_ - 10) + rd * (RF - 70)],
                   8, hexc("#5a3a2c"), sides=5, rng=RNG)                  # brackets
        for t0 in np.arange(118.5, 153, 4.5):
            rd, tg = radial(t0)
            p0 = Wp(0, 0, hs_ + 9) + rd * (RF - 82)
            A.shelf_wares(B, mb, RNG, p0, tg, rd, 2 * math.pi * (RF - 60) * 4.3 / 360, depth=60, cans=0.3)
    # the key board, high on the wall over the shelves: two rows of hooks, every one with its key
    rd, tg = radial(136)
    p = Wp(0, 0, 640) + rd * (RF - 14)
    B.planks(mb("wood"), p - tg * 120 - UP * 70, tg, UP, 240, 150, 14, hexc("#6a4632"), rng=RNG)
    for row in range(2):
        for k in range(6):
            q = p - tg * 95 + tg * k * 38 - UP * (25 + row * 60) - rd * 10
            B.tube(mb("metal"), [q, q - rd * 14], 2.5, hexc("#2c2c30"), sides=4, rng=RNG)
            B.planks(mb("metal"), q - rd * 12 - UP * 2, -UP, tg, 34, 8, 3, hexc("#b8943a"), rng=RNG)
            B.planks(mb("paper"), q - rd * 13 - UP * 34, -UP, tg, 16, 14, 2, hexc("#d8c8a8"), rng=RNG)
    # an oil cask on its cradle in the alcove behind the counter, its tap toward the Innkeeper, a pan under it
    C = R.COUNTER_C
    u = np.array([math.cos(math.radians(-105)), math.sin(math.radians(-105)), 0.0])      # from the alcove's centre out
    tg = np.cross(UP, u)
    c = Wp(C[0], C[1]) + u * 200 + UP * 300
    for s_ in (-1, 1):                                          # the cradle: two trestles
        q = c + u * s_ * 60 - UP * 300
        for sg in (-1, 1):
            B.tube(mb("wood"), [q + tg * sg * 70, q + tg * sg * 30 + UP * 230], 10, hexc("#5a3a2c"), sides=5, rng=RNG)
        B.planks(mb("wood"), q + UP * 200 - tg * 80, tg, u, 160, 30, 20, hexc("#5a3a2c"), rng=RNG)
    k = 14
    for j in range(k):
        a = j * 2 * math.pi / k
        d = math.cos(a) * UP + math.sin(a) * tg
        B.planks(mb("wood"), c + d * 76 - u * 100, u, np.cross(u, d), 200, 36, 10, A.pick_one(B, RNG, ["#8a5a40", "#93624a", "#7e5038"], 0.06), rng=RNG)
    for f_ in (-70.0, 70.0):
        ring = [c + u * f_ + (math.cos(t) * UP + math.sin(t) * tg) * 80 for t in np.linspace(0, 2 * math.pi, 21)]
        B.tube(mb("metal"), ring, 5, hexc("#3a3a40"), sides=4, cap=False, rng=RNG)
    for e in (-1, 1):                                           # its heads
        B.tube(mb("wood"), [c + u * e * 92, c + u * e * 98], 74, hexc("#7e5038"), sides=14, rng=RNG)
    B.tube(mb("metal"), [c + u * 100 - UP * 30, c + u * 128 - UP * 30, c + u * 134 - UP * 60], 7, hexc("#b8943a"), sides=5, rng=RNG)
    B.lathe(mb("metal"), [(40, 0), (44, 18), (40, 20)], tuple(c + u * 134 - UP * 300), hexc("#4a4850"), segs=12)


# --------------------------------------------------------------------------- the stair, the landing, the door upstairs
SA0, SA1, SH = 30.0, 102.0, 800.0


def build_stair():
    n_steps = 18
    rm = (R.STAIR_IN + RF) / 2
    depth = RF - R.STAIR_IN
    st = mb("wood")
    for i in range(n_steps):
        t = SA0 + (SA1 - SA0) * (i + 0.5) / n_steps
        h = SH * (i + 1) / n_steps
        rd, tg = radial(t)
        wdt = 2 * math.pi * rm * (SA1 - SA0) / n_steps / 360 * 1.04
        p = Wp(0, 0, h - 34) + rd * R.STAIR_IN - tg * wdt / 2
        for j in range(2):                                    # each tread two boards, worn paler at the front
            B.planks(st, p + rd * (depth / 2 * j), tg, rd, wdt, depth / 2 - 6, 30, A.pick_one(B, RNG, ["#c08a62", "#b07a56", "#c99a74"], 0.06) * (1.08 if j == 0 else 0.95), rng=RNG)
        if i:                                                 # the riser under it
            B.planks(st, p + rd * 6 - UP * (SH / n_steps - 30), tg, UP, wdt, SH / n_steps - 30, 10, hexc("#4a3226"), rng=RNG)
    for r_, rad in ((R.STAIR_IN + 20, 26), (RF - 20, 22)):          # the stringers
        pts = Wa([(*polar(SA0 + (SA1 - SA0) * k / 12, r_), SH * k / 12 - 50) for k in range(13)])
        B.tube(st, pts, rad, hexc("#6a4632"), sides=6, rng=RNG)
    rail = []
    for k in range(0, 13):                                     # balusters on the inner edge, a rail on them
        t = SA0 + (SA1 - SA0) * k / 12
        h = SH * k / 12
        x, n = polar(t, R.STAIR_IN + 20)
        B.tube(st, Wa([(x, n, max(h - 40, -20)), (x, n, h + 300)]), 12 if k % 3 else 17, hexc("#6a4632"), sides=6, rng=RNG)
        rail.append((x, n, h + 300))
    B.tube(st, B.smooth_path(Wa(rail), 3), 15, hexc("#8a5a40"), sides=6, rng=RNG)
    # the landing: boards, its two posts to the floor, the rail along it
    for t in np.linspace(SA1, 121, 6)[:-1] + 1.9:
        rd, tg = radial(t)
        wdt = 2 * math.pi * rm * 3.9 / 360
        B.planks(st, Wp(0, 0, SH - 34) + rd * R.STAIR_IN - tg * wdt / 2, tg, rd, wdt * 1.04, depth, 30, A.pick_one(B, RNG, ["#c08a62", "#b07a56"], 0.06), rng=RNG)
    for t in (104, 119):
        x, n = polar(t, R.STAIR_IN + 20)
        B.tube(st, Wa([(x, n, -20), (x, n, SH + 300)]), 22, hexc("#6a4632"), sides=7, rng=RNG)
        B.blobs(st, [Wp(x, n, SH + 318)], (26, 26, 22), hexc("#6a4632"), RNG, lump=0.05)
    B.tube(st, Wa([(*polar(t, R.STAIR_IN + 20), SH + 300) for t in np.linspace(SA1, 120, 5)]), 15, hexc("#8a5a40"), sides=6, rng=RNG)
    B.tube(st, Wa([(*polar(t, R.STAIR_IN + 20), SH + 150) for t in np.linspace(SA1, 120, 5)]), 10, hexc("#8a5a40"), sides=6, rng=RNG)
    # the joists under the landing, the lanterns waiting there to be filled
    for t in np.linspace(104, 119, 4):
        rd, _tg = radial(t)
        B.planks(st, Wp(0, 0, SH - 90) + rd * R.STAIR_IN - _tg * 18, rd, _tg, depth, 36, 56, hexc("#5a3a2c"), rng=RNG)
    for t in np.linspace(106.5, 117.5, 4):
        x, n = polar(t + RNG.uniform(-0.8, 0.8), RNG.uniform(940, 1010))
        A.dark_lantern(B, mb, RNG, Wp(x, n, SH - 118), chain=RNG.uniform(30, 120), scale=0.85)
    # the door into the upper storey (the inn's rooms): its frame, the door ajar, lamplight and oil cans inside
    rd, tg = radial(112)
    dc = Wp(0, 0, SH) + rd * (RF + 6)
    B.planks(st, dc - tg * 140 - rd * 10, UP, tg, 520, 30, 50, hexc("#4c3228"), rng=RNG)
    B.planks(st, dc + tg * 110 - rd * 10, UP, tg, 520, 30, 50, hexc("#4c3228"), rng=RNG)
    B.planks(st, dc - tg * 150 + UP * 510 - rd * 10, tg, UP, 300, 34, 54, hexc("#4c3228"), rng=RNG)
    hinge = dc + tg * 108 - rd * 4
    swing = unit(-tg * math.cos(1.1) - rd * math.sin(1.1))      # open inward into the room upstairs, about 63 degrees
    B.planks(st, hinge, UP, swing, 490, 200, 16, A.pick_one(B, RNG, A.WOOD_PLANK, 0.06), rng=RNG)
    # behind it: the room upstairs (a dark box, lamplit), stacked with cans
    room = mb("stone")
    A.box(room, dc + rd * 260 + UP * 260, (520, 520, 540), hexc("#3a2820"), R=A.rot("Z", math.radians(112 + 90)))
    for j in range(3):
        for k in range(3):
            A.oil_can(B, mb, RNG, dc + rd * (120 + 70 * j) + tg * (-90 + 70 * k), h=110, r=30)
            A.oil_can(B, mb, RNG, dc + rd * (120 + 70 * j) + tg * (-90 + 70 * k) + UP * 124, h=110, r=30)
    S.point("Upstairs", tuple(dc + rd * 220 + UP * 330), colour=(1.0, 0.66, 0.32), power=420.0 * ARGS["lamps"], radius=0.3)
    # oil cans stacked along the landing's wall side, and a few left on the treads on the way up
    for t in np.linspace(103.5, 108.5, 3):
        for (rr_, hh) in ((1030, 0), (1030, 124), (975, 0)):
            x, n = polar(t, rr_)
            A.oil_can(B, mb, RNG, Wp(x, n, SH - 4 + hh), h=110, r=30)
    for i in (5, 9, 12, 15):
        t = SA0 + (SA1 - SA0) * (i + 0.5) / n_steps
        x, n = polar(t, RF - 55)
        A.oil_can(B, mb, RNG, Wp(x, n, SH * (i + 1) / n_steps - 4), h=105, r=28)


def build_under_stair():
    """Under the stair, the lamplighters' store: barrels, crates, rows of oil cans, a cask with a tap over a drip pan, a
    funnel, the long lighting poles leant in the corner by the landing's post, a short ladder."""
    rm = (R.STAIR_IN + RF) / 2
    for t in (70, 80, 90):
        x, n = polar(t + RNG.uniform(-2, 2), rm + RNG.uniform(-20, 20))
        A.barrel(B, mb, RNG, Wp(x, n, 0), r=70.0, h=165.0)
    x, n = polar(97, rm)
    A.barrel(B, mb, RNG, Wp(x, n, 0), r=64.0, h=150.0)
    x, n = polar(60, rm + 10)
    A.crate(B, mb, RNG, Wp(x, n, 0), 140.0, yaw=math.radians(60 + 90))
    A.crate(B, mb, RNG, Wp(x, n, 140), 104.0, yaw=math.radians(60 + 75))
    for t in np.arange(36, 56, 4.2):                                  # rows of cans at the stair's low end
        for rr_ in (930, 1010):
            x, n = polar(t + RNG.uniform(-0.6, 0.6), rr_)
            A.oil_can(B, mb, RNG, Wp(x, n, 0), h=RNG.uniform(105, 125), r=32)
    for t in (40.0, 47.0):
        x, n = polar(t, 1010)
        A.oil_can(B, mb, RNG, Wp(x, n, 124), h=105, r=30)
    # the funnel and a drip pan by the barrels
    x, n = polar(74, 900)
    B.lathe(mb("metal"), [(42, 0), (46, 10), (40, 14)], tuple(Wp(x, n, 0)), hexc("#4a4850"), segs=12)
    x, n = polar(84, 930)
    B.lathe(mb("metal"), [(6, 165), (8, 200), (46, 250), (48, 256)], tuple(Wp(x, n, 0)), hexc("#5a5c64"), segs=12)
    # the lighting poles, leant against the wall by the landing's back post
    for k in range(4):
        x, n = polar(100.5 + k * 1.1, 1050)
        foot = Wp(x, n - 0, 0) + np.array([RNG.uniform(-10, 10), -80 + k * 6, 0])
        top = Wp(*polar(101 + k * 1.3, 1066), 760 + RNG.uniform(-40, 40))
        B.tube(mb("wood"), [foot, top], 9, A.pick_one(B, RNG, ["#8a6a4a", "#7a5a3c"], 0.06), sides=5, rng=RNG)
        B.tube(mb("metal"), [top, top + unit(top - foot) * 40, top + unit(top - foot) * 40 + np.array([14, -10, -18])], 4, hexc("#2c2c30"), sides=4, rng=RNG)


# --------------------------------------------------------------------------- the notice of rooms
def build_notice():
    nx, nn = polar(*R.NOTICE)
    p = Wp(nx, nn - 34, 330)
    w = mb("wood")
    B.planks(w, p - np.array([120, 0, 130]), (1, 0, 0), (0, 0, 1), 240, 260, 16, hexc("#7a5238"), rng=RNG)
    B.planks(w, p - np.array([130, 8, 138]), (1, 0, 0), (0, 0, 1), 260, 18, 14, hexc("#4c3228"), rng=RNG)
    B.planks(w, p - np.array([130, 8, -124]), (1, 0, 0), (0, 0, 1), 260, 18, 14, hexc("#4c3228"), rng=RNG)
    B.planks(mb("paper"), p - np.array([96, 10, 104]) , unit((1, 0, 0.03)), (0, 0, 1), 192, 200, 3, hexc("#efe6cf"), rng=RNG)
    for k in range(6):                                          # the rooms, every line struck through
        y = 70 - k * 30
        B.planks(mb("metal"), p - np.array([80, 13, -y]), (1, 0, 0), (0, 0, 1), RNG.uniform(90, 150), 5, 1.5, hexc("#3a3030"), rng=RNG)
        B.planks(mb("cloth"), p - np.array([84, 14, -y]), unit((1, 0, 0.06)), (0, 0, 1), 160, 4, 1.5, hexc("#8a2a20"), rng=RNG)
    B.blobs(mb("metal"), [p - np.array([0, 12, -112])], (8, 5, 8), hexc("#8a7a6a"), RNG, lump=0.05)


# --------------------------------------------------------------------------- the item shop on the east wall (14 south, 16 north)
def shop_piece(t):
    return PIECE["shop"] if t <= R.SHOP_SPLIT else PIECE["shop_n"]


def build_shop():
    s0, s1 = R.SHOP
    # the shelves on the full-height wall behind the stall, full: potions, phoenix downs, antidotes, drops, screens
    for k, hs_ in enumerate((120.0, 330.0, 540.0, 720.0)):
        for t in np.linspace(-3, 23, 5):
            rd, tg = radial(t)
            B.planks(mb("wood"), Wp(0, 0, hs_) + rd * (RF - 45) - tg * 55, tg, -rd, 110, 90, 18, hexc("#7a5238"), rng=RNG)
        if k < 3:
            for t0 in np.arange(-3.5, 23, 6.0):
                rd, tg = radial(t0)
                shop_shelf(Wp(0, 0, hs_ + 9) + rd * (RF - 66), tg, 2 * math.pi * (RF - 70) * 5.6 / 360)
    for t in np.linspace(s0 + 2, s1 - 2, 14)[:-1] + (s1 - s0 - 4) / 26:  # the counter: upright boards, its top board
        rd, tg = radial(t)
        segw = 2 * math.pi * (R.SHOP_IN + 45) * (s1 - s0 - 4) / 13 / 360
        p = Wp(*polar(t, R.SHOP_IN + 10))
        B.planks(mb("wood", shop_piece(t)), p - tg * segw / 2 - UP * 10, tg, UP, segw, 240, 16, A.pick_one(B, RNG, ["#93624a", "#8a5a40", "#9a6a55"], 0.06), rng=RNG)
        A.box(mb("stone", shop_piece(t)), Wp(*polar(t, R.SHOP_IN + 36), 115), (segw, 52, 230), hexc("#2a1c16"), R=A.rot("Z", math.radians(t + 90)))
        B.planks(mb("wood", shop_piece(t)), Wp(*polar(t, R.SHOP_IN + 27), 230) - tg * segw * 0.53, tg, rd, segw * 1.06, 74, 20,
                 A.pick_one(B, RNG, ["#d2a47c", "#c89a72", "#dab088"], 0.04), rng=RNG)
        # (the follow-up: the top's back edge ran under the Shopkeeper, who stands 926 out: it reached 910 and reaches 884
        # now, so there is an aisle between the counter and the shelves for him to stand in; and it is paler, a top)
        # (its top's front edge where the blockout's was, 790 out: 30 further into the room, it stood before a walker at the
        # stall's south end, where piece 14, whose foot is beyond him, is drawn under him)
    lamps = []
    # (the follow-up: the lamp stood exactly where the Shopkeeper is; it is at the stall's south end now, and the top before
    # him is clear but for a cloth laid over it and down the front, the shop's colours)
    for (t, kind) in ((-19, "lamp"), (-13, "potion"), (-8, "down"), (9, "box"), (14, "potion"), (20, "drops")):
        p = Wp(*polar(t, R.SHOP_IN + 27), 242)
        pc = shop_piece(t)
        if kind == "lamp":
            lamps.append(A.oil_lamp(B, mb, RNG, p, scale=0.9, piece=pc))
        elif kind == "potion":
            for j in range(3):
                q = p + np.array([RNG.uniform(-20, 20), RNG.uniform(-40, 40), 0])
                potion(q, pc)
        elif kind == "down":
            down(p, pc)
        elif kind == "drops":
            for j in range(4):
                B.lathe(mb("glass", pc), [(9, 0), (10, 20), (5, 28), (4, 40)], tuple(p + np.array([j * 18 - 27, RNG.uniform(-10, 10), 0])),
                        hexc("#5aa0c8"), segs=8)
        else:
            A.box(mb("wood", pc), p + UP * 24, (70, 54, 48), A.pick_one(B, RNG, A.WOOD_PLANK, 0.06), R=A.rot("Z", math.radians(t + 80)))
    # (the follow-up, after its frames in the game: the camera looks north straight up the aisle between the counter and
    # the shelves, so the Shopkeeper stood in full view to his feet BESIDE his counter, not behind it. The stall's south
    # end is closed now by a half door, the way he gets in and out: boards 330 high with two ledges and a brace, a ledge
    # board along its top. From the camera he stands behind it to the belt. It is 290 south of him and not nearer: the
    # engine draws an NPC over any layer that is less than about 45 depth units nearer than his feet (a counter's return
    # 85 south of him, the first try, came out with its top over his chest and his legs over its boards). Piece 14, the
    # stall's south half; all of it inside the plan's cut)
    pc = PIECE["shop"]
    RN, RX0, RX1, RH = -250.0, R.SHOP_IN + 58.0, RF - 74.0, 330.0     # the half door: room north, from, to (east), height
    nb = 4
    bw = (RX1 - RX0) / nb
    for j in range(nb):
        B.planks(mb("wood", pc), Wp(RX0 + bw * (j + 0.5), RN, -10), UP, (1, 0, 0), RH + RNG.uniform(-6, 6), bw - 4, 16,
                 A.pick_one(B, RNG, ["#a06a4c", "#935e44", "#aa7252"], 0.06), rng=RNG)
    for hb in (60.0, RH - 70.0):
        B.planks(mb("wood", pc), Wp(RX0 + 2, RN - 13, hb), (1, 0, 0), (0, 0, 1), RX1 - RX0 - 4, 32, 10, hexc("#6a4632"), rng=RNG)
    p0, p1 = Wp(RX0 + 8, RN - 13, 78), Wp(RX1 - 8, RN - 13, RH - 88)
    B.planks(mb("wood", pc), p0, unit(p1 - p0), unit(np.cross((0, -1, 0), unit(p1 - p0))), float(np.linalg.norm(p1 - p0)), 28, 9, hexc("#74503a"), rng=RNG)
    B.planks(mb("wood", pc), Wp(RX0 - 8, RN - 6, RH + 4), (1, 0, 0), (0, 1, 0), RX1 - RX0 + 16, 44, 14, hexc("#d2a47c"), rng=RNG)     # its ledge
    for hb in (60.0, RH - 70.0):                                    # its hinges, on the shelves' side; a latch on the counter's
        B.planks(mb("metal", pc), Wp(RX1 - 70, RN - 19, hb), (1, 0, 0), (0, 0, 1), 70, 12, 4, hexc("#26262a"), rng=RNG)
    B.blobs(mb("metal", pc), [Wp(RX0 + 14, RN - 20, RH - 110)], (10, 6, 10), hexc("#c9a24a"), RNG, lump=0.05)
    rd, tg = radial(-2.0)
    pc = shop_piece(-2.0)
    cw = 124.0
    for (r0, h0, L_, ln_, col) in ((R.SHOP_IN + 60, 243.0, -rd, 76.0, "#3f6a8a"), (R.SHOP_IN - 20, 245.0, -UP, 140.0, "#3f6a8a")):
        B.planks(mb("cloth", pc), Wp(*polar(-2.0, r0), h0), L_, tg, ln_, cw, 5, hexc(col), rng=RNG)
    B.planks(mb("cloth", pc), Wp(*polar(-2.0, R.SHOP_IN - 23), 245.0 - 106), -UP, tg, 24, cw, 4, hexc("#e2d4bc"), rng=RNG)     # its border
    # (the follow-up: the stall was the darkest corner of the room. A lit lantern hangs under the awning's front rail over
    # the counter, north of the Shopkeeper: the top, the wares and the floor before the stall are in its light)
    lx_, ln_ = polar(9.0, R.SHOP_IN + 16)
    pc = shop_piece(9.0)
    g = A.dark_lantern(B, mb, RNG, Wp(lx_, ln_, 852.0), chain=40.0, scale=0.8, piece=pc, glass="lamp_glass", glass_col="#e8661a", flame="flame")
    tc = unit(CAM - g)
    for (f, col, off) in ((1.0, "#ff9a38", 50.0), (0.55, "#ffd080", 56.0)):
        B.blobs(mb("pane", pc), [g + tc * off * 0.8 - UP * 4], (22 * f, 9 * f, 30 * f), hexc(col), RNG, lump=0.02, rings=4, segs=8)
    S.stall_lantern = g
    for t in (s0 + 1.5, s1 - 1.5):                                # the stall's front posts and the awning
        x, n = polar(t, R.SHOP_IN + 15)
        B.tube(mb("wood", shop_piece(t)), Wa([(x, n, -10), (x, n + 2, 420), (x, n, 860)]), 22, hexc("#6a4632"), sides=7, rng=RNG)
    m = 10
    for i, t in enumerate(np.linspace(s0 + 1, s1 - 1, m + 1)[:-1] + (s1 - s0 - 2) / (2 * m)):
        half = (s1 - s0 - 2) / (2 * m)
        stripe = hexc("#a8483a") if i % 2 else hexc("#ded2b8")
        sag = 26 * math.sin(math.pi * (i + 0.5) / m)
        sv = Wa([[*polar(t - half, RF - 30), 980], [*polar(t + half, RF - 30), 980],
                 [*polar(t + half, R.SHOP_IN - 40), 830 - sag], [*polar(t - half, R.SHOP_IN - 40), 830 - sag]])
        pc = shop_piece(t)
        mb("cloth", pc).add(sv, stripe, quads=[(0, 1, 2, 3)])
        mb("cloth", pc).add(sv - np.array([0, 0, 6]), stripe * 0.6, quads=[(3, 2, 1, 0)])
        mid = (sv[2] + sv[3]) / 2 - UP * 40                            # its scallop
        mb("cloth", pc).add(np.vstack([sv[3], sv[2], mid]), stripe * 0.96, tris=[(0, 1, 2)])
    # the stall's sign on its south post: a shield with a potion painted on it
    x, n = polar(s0 + 1.5, R.SHOP_IN - 10)
    pc = shop_piece(s0)
    B.planks(mb("wood", pc), Wp(x - 4, n - 80, 500), (0, 1, 0), (0, 0, 1), 160, 140, 14, hexc("#d8a888"), rng=RNG)
    B.planks(mb("wood", pc), Wp(x - 12, n - 30, 520), (0, 1, 0), (0, 0, 1), 60, 80, 4, hexc("#3f7a8a"), rng=RNG)
    B.planks(mb("wood", pc), Wp(x - 12, n - 12, 600), (0, 1, 0), (0, 0, 1), 24, 30, 4, hexc("#3f7a8a"), rng=RNG)
    # crates of stock by the low south end of the wall (the plan cuts the floor under them: CRATES)
    for t, s_ in ((-30, 130), (-27, 100)):
        x, n = polar(t, RF - 120)
        A.crate(B, mb, RNG, Wp(x, n, 0), float(s_), yaw=math.radians(t + RNG.uniform(-8, 8)))
    x, n = polar(-34, RF - 110)
    A.oil_can(B, mb, RNG, Wp(x, n, 130), h=105, r=30)
    return lamps


def potion(q, piece=0):
    B.lathe(mb("glass", piece), [(14, 0), (22, 10), (22, 34), (10, 48), (7, 64)], tuple(q), hexc("#3f8aa0"), segs=10)
    B.lathe(mb("wood", piece), [(8, 62), (8, 74)], tuple(q), hexc("#a8805a"), segs=6, close_top=True)


def down(q, piece=0):
    """Phoenix downs: a pot of orange-red feathers."""
    B.lathe(mb("clay", piece), [(20, 0), (28, 26), (22, 50), (24, 56)], tuple(q), hexc("#7a5a4a"), segs=10)
    for j in range(6):
        a = RNG.uniform(0, 2 * math.pi)
        d = unit(np.array([math.cos(a) * 0.4, math.sin(a) * 0.4, 1.0]))
        B.leaves(mb("cloth", piece), [q + UP * 50], [d], [unit(np.cross(d, np.array([0.0, 0.0, 1.0])) + np.array([0, 0, 0.01]))],
                 [RNG.uniform(60, 90)], [26], [A.pick_one(B, RNG, ["#e0602a", "#d8402a", "#f08a3a"], 0.06)])


def shop_shelf(p0, along, length):
    u = 14.0
    while u < length - 30:
        kind = RNG.uniform()
        c = p0 + along * u
        if kind < 0.42:
            potion(c + along * 22)
            u += 50
        elif kind < 0.56:
            down(c + along * 28)
            u += 62
        elif kind < 0.72:                                          # antidotes: green vials in a rack
            for j in range(3):
                B.lathe(mb("glass"), [(10, 0), (11, 34), (6, 44)], tuple(c + along * (14 + j * 22)), hexc("#5a9a4a"), segs=8)
            u += 76
        elif kind < 0.88:                                          # echo screens: small bundles in paper
            A.box(mb("paper"), c + along * 30 + UP * 18, (56, 44, 36), A.pick_one(B, RNG, A.PAPER + ["#c9b58a"], 0.06),
                  R=A.rot("Z", math.atan2(along[1], along[0]) + RNG.normal(0, 0.1)))
            u += 66
        else:
            u += 40


# --------------------------------------------------------------------------- the hearth and its chimney on the west wall
# cool greys: under the fire's light a warm grey stone came out brown, as wood
FIELDSTONE = ["#8c8e90", "#7c8086", "#9a9a98", "#8e8c88", "#74787e", "#a09e98", "#6c7076", "#94969a", "#84868a"]


def rubble(m, origin, ex, nrm, w, h, *, lo=(62.0, 52.0), hi=(125.0, 98.0), keep=None, soot=None, depth=(12.0, 28.0), joint=8.0,
           colours=FIELDSTONE):
    """A face of fieldstone, random-coursed (the follow-up's hearth: even courses of equal blocks read as brick): the
    rectangle ``w`` by ``h`` from ``origin`` along ``ex`` and up, facing ``nrm``, is split again and again at random into
    stones between ``lo`` and ``hi`` (width, height), each a block a little out of true, standing out of the face by its
    own amount, a dark joint between them. ``keep(u, z)`` False leaves a stone out (an opening); ``soot(u, z)`` 0..1
    blackens it (over a fire's mouth)."""
    ex, nrm = unit(np.asarray(ex, float)), unit(np.asarray(nrm, float))
    hand = 1.0 if np.cross(ex, -nrm)[2] > 0 else -1.0
    Rz = np.stack([ex * hand, -nrm, UP], -1)                  # local x along the face, local y into the wall, z up
    rects = [(0.0, 0.0, float(w), float(h))]
    done = []
    while rects:
        (x0, z0, x1, z1) = rects.pop()
        dw, dh = x1 - x0, z1 - z0
        if dw > hi[0] or (dw > 2 * lo[0] and dw / lo[0] > dh / lo[1] and RNG.uniform() < 0.75):
            c = x0 + dw * RNG.uniform(0.35, 0.65)
            rects += [(x0, z0, c, z1), (c, z0, x1, z1)]
        elif dh > hi[1] or (dh > 2 * lo[1] and RNG.uniform() < 0.7):
            c = z0 + dh * RNG.uniform(0.35, 0.65)
            rects += [(x0, z0, x1, c), (x0, c, x1, z1)]
        else:
            done.append((x0, z0, x1, z1))
    for (x0, z0, x1, z1) in done:
        u, z = (x0 + x1) / 2, (z0 + z1) / 2
        if keep is not None and not keep(u, z):
            continue
        d = RNG.uniform(*depth)
        col = A.pick_one(B, RNG, list(colours), 0.09) * RNG.uniform(0.86, 1.08)
        if soot is not None:
            col = col * (1.0 - 0.72 * float(np.clip(soot(u, z), 0, 1)))
        tilt = A.rot("Y", RNG.normal(0, 0.02)) @ A.rot("X", RNG.normal(0, 0.025)) @ A.rot("Z", RNG.normal(0, 0.015))
        A.box(m, np.asarray(origin, float) + ex * u + UP * z + nrm * (d / 2 - 14), (x1 - x0 - joint, d + 28, z1 - z0 - joint), col, R=Rz @ tilt)


def build_hearth():
    """A stone hearth set into the west wall (the plan's HEARTH cut): a firebox of fieldstone turned toward the room and
    the camera, an arch of wedge stones over its mouth, sooted above it, a fire of logs on a bed of embers, a kettle on
    its crane, a timber mantel with jars and a clock; its stone chimney up the wall to the wall's top, and from there the
    iron stovepipe across the back of the roof to the hat's east side, where the square sees it come out. A flagged apron
    on the floor, a basket of logs, the fire irons. Returns the fire's spot.

    (The follow-up: the first pass's was seven even courses of equal blocks, which read as brick, and it faced east, so
    the camera saw its mouth side-on as a pale blank. It is random-coursed fieldstone now, turned 14 degrees further
    toward the camera, its mouth wider and black with soot, the fire in it bigger.)"""
    ha = R.HEARTH_A
    hx, hn = R.HEARTH
    fd = -34.0                                                     # the firebox turns toward the room and the camera
    dv = np.array([math.cos(math.radians(fd)), math.sin(math.radians(fd)), 0.0])
    side = np.array([-dv[1], dv[0], 0.0])
    fb = Wp(*polar(ha, RF - 90))
    FW, FD, FH = 380.0, 240.0, 560.0
    OW, OH = 130.0, 250.0                                          # the mouth: half-width, height of its arch's crown
    # the apron: flags in a half-round
    inward = math.radians(ha - 180.0)                              # the half of the apron inside the room
    skip = {i for i in range(14) if abs(math.atan2(math.sin(2 * math.pi * (i + 0.5) / 14 - inward), math.cos(2 * math.pi * (i + 0.5) / 14 - inward))) > 1.75}
    A.stone_ring(B, mb, RNG, Wp(hx, hn), 60.0, R.HEARTH_R - 6, -6, 10, n=14, colours=FIELDSTONE, gap=10.0, bevel=6.0, jitter=(3.0, 0.02), skip=skip)
    # the firebox: a dark core, hollow behind the mouth
    Rz = A.rot("Z", math.radians(fd + 90))                         # local x = across the hearth (side), local y = -dv
    A.box(mb("stone"), fb - dv * 60 + UP * FH / 2, (FW, 120, FH), hexc("#120e0c"), R=Rz)            # the back, sooted
    for sgn in (-1, 1):                                            # the cheeks either side of the mouth
        A.box(mb("stone"), fb + dv * 60 + side * sgn * (OW + (FW / 2 - OW) / 2) + UP * FH / 2, (FW / 2 - OW, 120, FH), hexc("#1c1614"), R=Rz)
    A.box(mb("stone"), fb + dv * 60 + UP * (OH + (FH - OH) / 2 + 10), (FW, 120, FH - OH - 20), hexc("#1c1614"), R=Rz)   # over the mouth
    A.box(mb("stone"), fb + dv * 60 + UP * 18, (FW, 120, 36), hexc("#2a2422"), R=Rz)                # its floor
    front = fb + dv * (FD / 2)

    def arch_h(u):
        return 36 + (OH - 36) * math.sqrt(max(1 - (u / OW) ** 2, 0.0)) if abs(u) < OW else 0.0

    PW, PH = FW / 2 - OW - 2, OH + 44.0                           # the piers either side of the mouth, the panel over it
    rubble(mb("shrine"), front - side * FW / 2, side, dv, PW, PH, lo=(60.0, 50.0), hi=(90.0, 105.0), soot=lambda u, z: 0.2 + 0.3 * u / PW)
    rubble(mb("shrine"), front + side * (FW / 2 - PW), side, dv, PW, PH, lo=(60.0, 50.0), hi=(90.0, 105.0), soot=lambda u, z: 0.5 - 0.3 * u / PW)
    rubble(mb("shrine"), front - side * FW / 2 + UP * PH, side, dv, FW, FH - 6 - PH,
           soot=lambda u, z: (1 - abs(u - FW / 2) / 240.0) * float(np.clip(1.1 - z / 240.0, 0, 1)))
    for u in np.linspace(-OW, OW, 13)[:-1] + OW / 12:              # the spandrels behind the arch stones, black with soot
        z0 = arch_h(u) + 6
        if PH + 6 - z0 > 8:
            A.box(mb("shrine"), front + side * u + UP * (z0 + PH + 6) / 2 - dv * 8, (OW / 6 + 2, 30, PH + 6 - z0), hexc("#2a2420") * RNG.uniform(0.8, 1.1), R=Rz)
    # the south cheek, which the camera sees, and the north one
    rubble(mb("shrine"), front - side * FW / 2 - dv * (FD - 10), dv, -side, FD - 10, FH - 6, soot=lambda u, z: 0.15)
    rubble(mb("shrine"), front + side * FW / 2, -dv, side, FD - 10, FH - 6, soot=lambda u, z: 0.15)
    # the arch: wedge stones round the mouth, a bigger keystone
    k = 11
    for i in range(k):
        t = math.pi * (i + 0.5) / k
        u, z = (OW + 27) * math.cos(t), 36 + (OH - 36 + 27) * math.sin(t)
        key = i == k // 2
        col = A.pick_one(B, RNG, ["#a09482", "#948a7c", "#a89a86"], 0.06) * (0.5 if key else RNG.uniform(0.45, 0.62))
        A.box(mb("shrine"), front + side * u + UP * z + dv * 14, (62 if key else 54, 70, 74 if key else 56), col,
              R=Rz @ A.rot("Y", math.pi / 2 - t) @ A.rot("X", RNG.normal(0, 0.04)))
    # the mantel: a timber beam with things on it
    mant = fb + dv * (FD / 2 + 34) + UP * (FH + 4)
    B.planks(mb("wood"), mant - side * (FW / 2 + 46) - dv * 44, side, dv, FW + 92, 120, 38, hexc("#5a3a2c"), rng=RNG)
    for sgn in (-1, 1):                                            # its corbels
        A.box(mb("shrine"), front + side * sgn * (FW / 2 - 40) + UP * (FH - 40) + dv * 30, (60, 60, 50), A.pick_one(B, RNG, FIELDSTONE, 0.06), R=Rz)
    for (u, kind) in ((-160, "jar"), (-98, "jar"), (-20, "clock"), (86, "can"), (154, "candle")):
        q = mant + side * u - dv * 6 + UP * 19
        if kind == "jar":
            B.lathe(mb("clay"), [(18, 0), (24, 20), (20, 46), (12, 52)], tuple(q), A.pick_one(B, RNG, ["#b5653f", "#6a8a8a", "#c9b58a"], 0.08), segs=10)
        elif kind == "clock":
            A.box(mb("wood"), q + UP * 50, (70, 40, 100), hexc("#6a4632"), R=Rz)
            B.lathe(mb("paper"), [(0.5, 0), (24, 0)], tuple(q + UP * 66 + dv * 22), hexc("#efe6cf"), segs=12)
        elif kind == "can":
            A.oil_can(B, mb, RNG, q, h=90, r=26)
        else:
            B.lathe(mb("clay"), [(16, 0), (18, 6), (6, 10)], tuple(q), hexc("#8a7a4a"), segs=8)
            B.lathe(mb("paper"), [(7, 8), (7, 60), (5, 64)], tuple(q), hexc("#e8dcc4"), segs=6, close_top=True)
    # the chimney breast: fieldstone up the wall to its top, narrower than the hearth
    ch = Wp(*polar(ha, RF - 40))
    rd, tg = radial(ha)
    CW, C0, C1 = 250.0, FH + 20, 990.0
    A.box(mb("stone"), ch - rd * 10 + UP * (C0 + C1) / 2, (CW, 170, C1 - C0), hexc("#1c1614"), R=A.rot("Z", math.radians(ha + 90)))
    cf = ch - rd * 95                                              # its face toward the room
    rubble(mb("shrine"), cf - tg * CW / 2 + UP * C0, tg, -rd, CW, C1 - C0, soot=lambda u, z: 0.3 * (1 - z / (C1 - C0)), depth=(12.0, 30.0))
    rubble(mb("shrine"), cf - tg * CW / 2 + rd * 170 + UP * C0, -rd, -tg, 170, C1 - C0, soot=lambda u, z: 0.2, depth=(12.0, 30.0))
    # the fire: logs on a bed of embers, flames (gold at the root), a kettle on its crane
    fire = fb + dv * 56
    for k_ in range(5):
        a = math.radians(fd) + math.pi / 2 + (k_ - 2) * 0.42
        d = np.array([math.cos(a), math.sin(a), 0.0])
        B.tube(mb("bark"), [fire + d * 84 + UP * 50, fire - d * 84 + UP * (60 + 14 * (k_ % 2))], 22, hexc("#2e221c"), sides=7, rng=RNG)
    k = 60
    a, rr = RNG.uniform(0, 2 * math.pi, k), RNG.uniform(0, 100, k)
    eb = fire[None, :] + side[None, :] * (np.cos(a) * rr)[:, None] + dv[None, :] * (np.sin(a) * rr * 0.5 + 20)[:, None] + UP[None, :] * 44.0
    B.blobs(mb("ember"), eb, (11, 11, 8), pick(RNG, ["#ff5a10", "#ff8a2a", "#e04a10", "#ffb040"], k, 0.1), RNG, lump=0.3, rings=3, segs=5)
    for j in range(9):
        u = RNG.uniform(-92, 92)
        h = RNG.uniform(120, 215) * (1.0 - 0.35 * abs(u) / 92.0)
        c = fire + side * u + UP * 58 + dv * RNG.uniform(-10, 30)
        lean = side * (-u * 0.3) + dv * RNG.normal(0, 6)
        pts = [c, c + lean * 0.3 + UP * h * 0.35, c + lean * 0.8 + UP * h * 0.75 + RNG.normal(0, 5, 3), c + lean + UP * h]
        rad = [RNG.uniform(24, 34), RNG.uniform(18, 26), 10, 1.0]
        cols = np.array([hexc("#ffd070"), hexc("#ff9a28"), hexc("#f0601a"), hexc("#c8401a")])
        B.tube(mb("fire"), B.smooth_path(np.array(pts), 3), np.interp(np.linspace(0, 1, 10), [0, 0.33, 0.66, 1], rad),
               np.array([cols[min(int(i / 3.3), 3)] for i in range(10)]), sides=7, rng=RNG)
    kt = front + side * (OW + 20) + dv * 66 + UP * 12              # the kettle, off the fire, on the apron by the mouth
    B.lathe(mb("metal"), [(30, 0), (46, 14), (48, 44), (30, 60), (14, 64)], tuple(kt), hexc("#3a3836"), segs=12)
    B.tube(mb("metal"), [kt + dv * 40 + UP * 40, kt + dv * 78 + UP * 62], 5, hexc("#3a3836"), sides=5, rng=RNG)          # its spout
    hd = [kt + UP * 62 + side * 26 * math.cos(t) + UP * 34 * math.sin(t) for t in np.linspace(0, math.pi, 7)]
    B.tube(mb("metal"), hd, 3.5, hexc("#2c2c30"), sides=4, cap=False, rng=RNG)
    # a basket of logs and the fire irons on the apron's south side
    lb = Wp(*polar(ha + 14, RF - 120))
    B.lathe(mb("wood"), [(60, 0), (78, 70), (84, 110)], tuple(lb), hexc("#8a6a4a"), segs=14)
    for j in range(5):
        d = unit(np.array([0.9, 0.4, 0.0]) + RNG.normal(0, 0.05, 3) * np.array([1, 1, 0]))
        q = lb + UP * (90 + (j % 2) * 30) + np.array([0, (j - 2) * 22, 0])
        bk = A.pick_one(B, RNG, A.BARK, 0.06)
        B.tube(mb("bark"), [q - d * 70, q + d * 70, q + d * 72], 22, np.array([bk, bk, hexc("#d2b08a")]), sides=7, rng=RNG)
    for j in range(3):
        q = front - side * (FW / 2 + 16) + dv * 30 - dv * j * 14
        B.tube(mb("metal"), [q, q + UP * 260 - side * 10], 4, hexc("#2c2c30"), sides=4, rng=RNG)
    corners = [front + side * s * FW / 2 + dv * 40 for s in (-1, 1)]
    print("hearth: front corners from the plan's cut centre:", [round(float(np.hypot(c[0] - hx, c[1] - ZC - hn))) for c in corners], "of", R.HEARTH_R)
    print("hearth: the log basket hides a walker:", hides(*polar(ha + 14, RF - 120), 90, 110))
    S.fire_dir = dv
    return fire


def build_stovepipe():
    """The iron stovepipe from the chimney's top, round the back of the roof under the thatch, held up by wires from the
    rafters, to the hat's east side (about 20 degrees, where the square sees the crooked pipe come out of the thatch)."""
    path = [Wa([(*polar(R.HEARTH_A, RF - 40), 930)])[0], Wa([(*polar(R.HEARTH_A, RF - 120), 1010)])[0]]
    for (deg, h) in ((178, 1080), (160, 1130), (135, 1170), (110, 1200), (85, 1230), (60, 1250), (40, 1280), (26, 1320)):
        path.append(Wa([(*polar(deg, roof_r(h) - 110), h)])[0])
    path.append(Wa([(*polar(22, roof_r(1420) - 30), 1420)])[0])
    path.append(Wa([(*polar(21, roof_r(1500) + 60), 1500)])[0])
    pp = B.smooth_path(np.array(path), 5)
    B.tube(mb("metal"), pp, 30, hexc("#2a2422"), sides=10, rng=RNG)     # (the follow-up: thinner, sooted; it was the brightest cool thing in the roof)
    for f in np.linspace(0.12, 0.85, 7):                             # its joints and the wires that hold it
        k = int(f * (len(pp) - 1))
        tg_ = unit(pp[min(k + 1, len(pp) - 1)] - pp[k])
        q = pp[k]
        ring = [q + (math.cos(t) * unit(np.cross(tg_, UP)) + math.sin(t) * unit(np.cross(tg_, np.cross(tg_, UP)))) * 34
                for t in np.linspace(0, 2 * math.pi, 13)]
        B.tube(mb("metal"), ring, 6, hexc("#2a2830"), sides=4, cap=False, rng=RNG)
        r_ = math.hypot(q[0], q[1] - ZC)
        up = q + UP * 200
        up_r = roof_r(q[2] + 200) - 40
        up = np.array([q[0] * up_r / r_, (q[1] - ZC) * up_r / r_ + ZC, q[2] + 200])
        B.tube(mb("metal"), [q + UP * 40, up], 2.5, hexc("#2c2c30"), sides=4, rng=RNG)
    B.lathe(mb("thatch"), [(90, 0), (70, 16)], tuple(pp[-6]), hexc("#3a2a22"), segs=12)


# --------------------------------------------------------------------------- tables (12 near, 13 far)
def build_tables():
    lamps = []
    for name, (tx, tn) in R.TABLES.items():
        pid = PIECE[name]
        w = mb("wood", pid)
        B.lathe(w, [(74, 0), (50, 34), (40, 200), (80, 236)], tuple(Wp(tx, tn)), hexc("#6a4632"), segs=12)
        top = 262.0
        k = 7
        for j in range(k):                                       # a top of boards, round, in a rim
            u = -140 + (j + 0.5) * 280 / k
            half = math.sqrt(max(141 ** 2 - u ** 2, 1))
            B.planks(w, Wp(tx + u, tn - half, top - 22), (0, 1, 0), (1, 0, 0), 2 * half, 280 / k - 3, 24, A.pick_one(B, RNG, ["#a8704f", "#b57c58", "#9a6646"], 0.06), rng=RNG)
        B.lathe(w, [(140, top - 26), (150, top - 22), (150, top - 2), (140, top + 2)], tuple(Wp(tx, tn)), hexc("#7a4c36"), segs=40)
        for sa in (40, 140, 230, 320):                           # stools
            sx, sn = polar(sa + RNG.uniform(-12, 12), 210, (tx, tn))
            B.lathe(w, [(52, 150), (56, 160), (56, 176), (0.5, 178)], tuple(Wp(sx, sn)), hexc("#b0764e"), segs=12)
            for la in (0.6, 2.7, 4.8):
                B.tube(w, Wa([(sx + math.cos(la) * 46, sn + math.sin(la) * 46, 0), (sx + math.cos(la) * 30, sn + math.sin(la) * 30, 156)]), 11,
                       hexc("#6a4632"), sides=5, rng=RNG)
        for j in range(3):                                       # mugs and a jug
            mx, mn = polar(RNG.uniform(0, 360), RNG.uniform(50, 100), (tx, tn))
            B.lathe(mb("clay", pid), [(22, 0), (24, 6), (24, 50), (26, 52)], tuple(Wp(mx, mn, top)), A.pick_one(B, RNG, ["#c9b58a", "#8a8a7a", "#a8583a"], 0.06), segs=10)
        B.lathe(mb("clay", pid), [(30, 0), (44, 40), (40, 90), (20, 110), (26, 124)], tuple(Wp(tx + 30, tn + 10, top)), hexc("#b5653f"), segs=10)
        if name == "table_far":                                   # the far table: a lit lamp
            lamps.append(A.oil_lamp(B, mb, RNG, Wp(tx - 50, tn - 20, top), scale=0.85, piece=pid))
        else:                                                     # the near one: bread on a board, a plate
            B.planks(mb("wood", pid), Wp(tx - 90, tn - 30, top + 2), unit((1, 0.2, 0)), unit((-0.2, 1, 0)), 120, 70, 8, hexc("#c08a62"), rng=RNG)
            B.blobs(mb("clay", pid), [Wp(tx - 34, tn - 18, top + 30)], (40, 28, 24), hexc("#c8904a"), RNG, lump=0.08)
            B.lathe(mb("clay", pid), [(0.5, 0), (40, 2), (46, 8)], tuple(Wp(tx + 40, tn - 70, top)), hexc("#e2d4bc"), segs=14)
    return lamps


# --------------------------------------------------------------------------- the front: door, cans by the door, flower boxes
def build_front():
    """Front piece 10 besides the stub: the door posts (the outside's dark frame, sawn), the sill, the double door's two
    leaves open back against the stub and sawn with it, a crowd of oil cans inside the stub either side of the door, and
    on the stub's outside face a flower box under each of the two front windows (the square's)."""
    pid = PIECE["front"]
    fr = mb("wood", pid)
    B.planks(fr, Wp(-DH - 5, -RF + 6, -6), (1, 0, 0), (0, 1, 0), 2 * DH + 10, 50, 26, hexc("#7a5238"), rng=RNG)
    for sx, ph in ((-1, 330.0), (1, 230.0)):
        B.tube(fr, Wa([(sx * (DH + 26), -RF + 4, -10), (sx * (DH + 28), -RF + 4, ph * 0.6), (sx * (DH + 26), -RF + 4, ph)]), 36,
               hexc("#6a4632"), sides=8, rng=RNG)
        B.lathe(fr, [(37, ph - 4), (28, ph + 10), (16, ph + 16)], tuple(Wp(sx * (DH + 26), -RF + 4)), hexc("#c08a62"), segs=8)   # the saw cut
    # the double door's leaves
    # (the follow-up: folded back against the stub's inner face they were two dark slabs behind it, which read as crates,
    # and the camera saw only their tops. They stand open OUTWARD now, splayed either side of the doorstep, off the walk,
    # where the camera sees their inside faces whole and the light from the door falls on them: the outside's boards, two
    # ledges and a brace across each, long strap hinges from the post, a brass ring on each, the bolt on the west one;
    # sawn off as the posts are, the cut pale)
    for sx, hgt in ((-1, 300.0), (1, 236.0)):
        hinge = np.array([sx * (DH + 30), -RF - 34, 0.0])
        d = unit(np.array([sx * 0.62, -0.78, 0.0]))
        nin = np.array([-sx * 0.78, -0.62, 0.0])                  # the leaf's inside face looks at the path and the camera
        for j in range(4):
            q = Wp(*(hinge + d * (j * 47 + 27))[:2], -4)
            hj = hgt + RNG.uniform(-14, 14) - 12 * j
            B.planks(fr, q, UP, d, hj, 45, 16, A.pick_one(B, RNG, ["#b47a58", "#a66e50", "#bd8460", "#9c684a"], 0.06), rng=RNG)
            B.planks(fr, q + UP * (hj + 1), d, nin, 45, 16, 3, hexc("#e8c09c"), rng=RNG)          # the saw cut, pale
        for hb in (56.0, hgt - 80.0):                             # the ledges, and the brace between them
            B.planks(fr, Wp(*(hinge + d * 6)[:2], hb) + nin * 12, d, UP, 184, 34, 12, hexc("#6a4632"), rng=RNG)
        p0, p1 = Wp(*(hinge + d * 14)[:2], 76) + nin * 12, Wp(*(hinge + d * 180)[:2], hgt - 98) + nin * 12
        B.planks(fr, p0, unit(p1 - p0), unit(np.cross(nin, unit(p1 - p0))), float(np.linalg.norm(p1 - p0)), 30, 11, hexc("#74503a"), rng=RNG)
        for hb in (56.0, hgt - 80.0):                             # strap hinges over the ledges, their eyes on the post
            B.planks(mb("metal", pid), Wp(*(hinge + d * 2)[:2], hb) + nin * 20, d, UP, 150, 13, 5, hexc("#26262a"), rng=RNG)
            B.blobs(mb("metal", pid), [Wp(*(hinge + d * 4)[:2], hb) + nin * 22], (11, 11, 16), hexc("#26262a"), RNG, lump=0.05)
        rc = Wp(*(hinge + d * 150)[:2], 150) + nin * 22
        ring = [rc + (math.cos(t) * d + math.sin(t) * UP) * 22 for t in np.linspace(0, 2 * math.pi, 13)]
        B.tube(mb("metal", pid), ring, 4.5, hexc("#c9a24a"), sides=4, cap=False, rng=RNG)
        B.blobs(mb("metal", pid), [rc + UP * 22], (9, 9, 9), hexc("#c9a24a"), RNG, lump=0.05)
        if sx < 0:                                                # the bolt
            B.tube(mb("metal", pid), [Wp(*(hinge + d * 120)[:2], 206) + nin * 20, Wp(*(hinge + d * 196)[:2], 206) + nin * 20], 6, hexc("#26262a"), sides=5, rng=RNG)
        tip = hinge + d * 195
        print(f"door leaf {sx:+d}: hinge x {hinge[0]:.0f}, tip ({tip[0]:.0f}, {tip[1]:.0f}); hides a walker: {hides(*(hinge + d * 100)[:2], 100, hgt)}")
    # oil cans inside the stub either side of the door (the lamplighters take them from here)
    for (a0, a1) in ((-140.0, -112.0), (-70.0, -40.0)):
        for j, t in enumerate(np.arange(a0, a1, 4.6)):          # one row along the wall, some stacked two high (a second
            x, n = polar(t + RNG.uniform(-0.8, 0.8), RF - 50 + RNG.uniform(-4, 4))     # row would stand on the walk's edge)
            hh = RNG.uniform(100, 124)
            A.oil_can(B, mb, RNG, Wp(x, n, 0), h=hh, r=30, piece=pid)
            if j % 3 == 1:
                A.oil_can(B, mb, RNG, Wp(x, n, hh * 0.96), h=RNG.uniform(90, 110), r=28, piece=pid)
    # flower boxes on the outside face under the two front windows (where the square's follow-up has them, low, their
    # flowers low)
    for deg in LOW_WINDOWS:
        rd, tg = radial(deg)
        p = Wp(0, 0, 58) + rd * (RF + 66)
        B.planks(fr, p - tg * 110, tg, UP, 220, 54, 50, A.pick_one(B, RNG, A.WOOD_DARK, 0.08), rng=RNG)
        for j in range(5):
            q = p - tg * 80 + tg * 40 * j + UP * 52 + rd * RNG.uniform(-4, 8)
            B.leaf_cloud(mb("leaf", pid), RNG, q, (38, 28, 22), 14, 28, A.LEAF, flower=(3, 10, A.PINK if j % 2 else ["#f2e9d8", "#f0c84a"]))


# --------------------------------------------------------------------------- the west side: firewood in the bay, pegs
def build_west():
    """The bay behind the chimney (off the walk): split firewood stacked to the wall's height."""
    for k in range(4):
        t = 160 + k * 3.6
        rd, tg = radial(t)
        for row in range(5):
            q = Wp(0, 0, 40 + row * 70) + rd * (RF - 90)
            bk = A.pick_one(B, RNG, A.BARK, 0.06)
            B.tube(mb("bark"), [q - rd * 70, q + rd * 50, q + rd * 52], 32, np.array([bk, bk, hexc("#d2b08a")]), sides=7, rng=RNG)


# --------------------------------------------------------------------------- materials, light, render
def mat_backdrop_dark(name="backdrop_dark"):
    m = B.mat_backdrop(name)
    for nd_ in m.node_tree.nodes:
        if nd_.type == "EMISSION":
            nd_.inputs["Strength"].default_value = 0.12
    return m


MATS = {
    "wood": B.mat_wood(), "stone": B.mat_rough("stone", 2.4, 0.3), "bark": B.mat_bark(),
    "leaf": B.mat_leaf("leaf", 0.3), "leaf_dark": B.mat_leaf("leaf_dark", 0.2), "grass": B.mat_leaf("grass", 0.12),
    "gobo": B.mat_leaf("gobo", 0.0), "ground": B.mat_ground(),
    "moss": B.mat_rough("moss", 9.0, 0.35, rough=0.95, bump=0.8, bump_dist=0.02),
    "metal": B.mat_rough("metal", 6.0, 0.2, rough=0.5, bump=0.3), "clay": B.mat_rough("clay", 4.0, 0.18, rough=0.7, bump=0.3),
    "cap": B.mat_rough("cap", 9.0, 0.16, rough=0.5, bump=0.2), "glass": A.mat_glass(B), "cloth": A.mat_cloth(B),
    "paper": B.mat_rough("paper", 9.0, 0.08, rough=0.9, bump=0.1, bump_dist=0.01),
    "thatch": B.mat_rough("thatch", 7.0, 0.4, rough=0.95, bump=0.9),
    "shrine": B.mat_rough("shrine", 5.5, 0.4, rough=0.9, bump=0.9, bump_dist=0.04),
    "flame": A.mat_vc_emit(B, "flame", 3.0), "ember": A.mat_vc_emit(B, "ember", 1.8), "lamp_glass": A.mat_vc_emit(B, "lamp_glass", 1.0),
    "pane": A.mat_vc_emit(B, "pane", 1.5), "fire": A.mat_vc_emit(B, "fire", 1.1),
    "halo": A.mat_halo(B, "halo", colour=(1.0, 0.66, 0.32), strength=0.55, power=2.4),
}


def main():
    import bpy
    build_ground()
    build_outside()
    build_floor()
    build_wall()
    build_roof()
    glass = build_beam()
    lamps = build_counter()
    build_behind_counter()
    build_stair()
    build_under_stair()
    build_notice()
    lamps += build_shop()
    fire = build_hearth()
    build_stovepipe()
    lamps += build_tables()
    build_front()
    build_west()
    if GLOW:                                                    # the lanterns' halos, seen by the camera only
        for g in glass:
            A.halo_disc(mb("halo"), g, 180.0, CAM - g)
    for (mat, piece), m in MBS.items():
        ob = m.build(f"{mat}_{piece}", MATS[mat], pass_index=piece, shadow=mat not in ("halo", "fire", "ember"))
        if mat == "halo" and ob is not None:
            ob.visible_diffuse = ob.visible_glossy = ob.visible_transmission = ob.visible_volume_scatter = False
    bpy.context.view_layer.pass_alpha_threshold = 0.5
    build_shell()
    # leaves overhead outside, unseen: they break the low sun into pools, at the door and the windows too
    rng = np.random.default_rng(909)
    cmb = B.MB()
    for _ in range(120):
        gx, gn = rng.uniform(-3400, 3400), rng.uniform(-4800, 2600)
        h = rng.uniform(1600, 2600)
        ctr = np.array([gx, gn + ZC, 0.0]) - SUN * (h / -SUN[2])
        ctr[2] = h
        s2 = rng.uniform(220, 420)
        B.leaf_cloud(cmb, rng, ctr, (s2 * 1.25, s2 * 1.25, s2 * 0.5), int(rng.uniform(26, 44)), rng.uniform(190, 280), A.LEAF, droop=0.1)
    # (the follow-up: the inn's front is in leaf shade, as the square's follow-up has it, so the light on the doorstep and
    # the path is the inn's own, out through its door)
    for gx in np.arange(-1500, 1501, 300.0):
        for gn in np.arange(-3100, -700, 300.0):
            x, n = gx + rng.uniform(-90, 90), gn + rng.uniform(-90, 90)
            if rng.uniform() < 0.1:
                continue
            h = rng.uniform(1700, 2500)
            ctr = np.array([x, n + ZC, 0.0]) - SUN * (h / -SUN[2])
            ctr[2] = h
            s2 = rng.uniform(300, 430)
            B.leaf_cloud(cmb, rng, ctr, (s2 * 1.25, s2 * 1.25, s2 * 0.5), int(rng.uniform(34, 50)), rng.uniform(210, 290), A.LEAF, droop=0.1)
    cmb.build("canopy", MATS["gobo"], camera=False)
    # (the follow-up: the lanterns lit the roof's underside as strongly as the floor, and the value match then set the roof
    # at the walls' value. Each has a shade over it that no camera sees, as a lantern's cap is wider than its glass: the
    # light goes down and out, and the roof falls off into the dark)
    shd = B.MB()
    for g in glass:
        B.lathe(shd, [(0.5, 150.0), (330.0, 96.0)], tuple(g), hexc("#1a1412"), segs=24)
    shd.build("lantern_shades", MATS["stone"], camera=False)
    # light: the square's sun, low and thin through the canopy; a dim cool sky; the inn's own oil light
    # (at the square's 8.5, and at 5, the sunlit paving at the door was the brightest thing in the picture, brighter than any
    # lamp: the inn must be the light in a dark village)
    S.sun(direction=tuple(SUN), energy=3.0 * ARGS["sun"], colour=(1.0, 0.86, 0.72), sky="#8a9a98", sky_strength=0.45)
    S.area("Fill", tuple(Wp(0, -330, 1450)), 500.0, colour=(0.8, 0.86, 1.0), power=35.0 * ARGS["fill"],
           aim=tuple(np.subtract(Wp(0, 250, 0), Wp(0, -330, 1450))))
    L = ARGS["lamps"]
    for i, g in enumerate(glass):
        S.point(f"Lantern{i}", tuple(g), colour=(1.0, 0.64, 0.3), power=400.0 * L, radius=0.35)
    # (the follow-up: the fire's light stood before the mouth and bleached the arch, the kettle and the flames to one pale
    # blob. It is inside the firebox now: the mouth glows, its stones are dark against it, and the light fans out of it
    # over the apron and the floor)
    S.point("Fire", tuple(fire + UP * 110),
            colour=(1.0, 0.46, 0.16), power=340.0 * L, radius=0.4)
    S.point("FireLow", tuple(fire + UP * 36 + S.fire_dir * 190),
            colour=(1.0, 0.42, 0.14), power=70.0 * L, radius=0.4)
    S.point("StallLantern", tuple(S.stall_lantern), colour=(1.0, 0.64, 0.3), power=420.0 * L, radius=0.3)
    for i, p in enumerate(lamps):
        S.point(f"Lamp{i}", tuple(p + UP * 10), colour=(1.0, 0.66, 0.34), power=260.0 * L, radius=0.2)
    S.area("DoorSpill", tuple(Wp(0, -RF + 30, 330)), 300.0, colour=(1.0, 0.6, 0.26), power=55.0 * L,
           aim=tuple(np.array([0.0, -1.0, -0.6])))
    for ob in bpy.data.objects:
        if ob.type == "LIGHT" and ob.name in ("Fill", "DoorSpill"):
            ob.visible_camera = False
    out = S.room.out
    lights = {f"lantern{i}": {"at": [float(g[0]), float(g[1]), float(g[2])], "reach": [140.0, 260.0], "foot": [float(g[0]), 100.0 + ZC - 8.0]}
              for i, g in enumerate(glass)}
    (out / "lights.json").write_text(json.dumps(lights, indent=1), encoding="utf-8")
    S.render()


main()

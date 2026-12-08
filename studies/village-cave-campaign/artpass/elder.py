"""HM_ELDER (31604) -- the Elder's House, the ART PASS: the blockout's cut-away room rebuilt by the Vivi's-house render route.

    blender -b --factory-startup -P studies/village-cave-campaign/artpass/elder.py -- --tag art [--spp 160] [--res 100]
            [--lamps 1] [--save_blend 0]

Same camera (out/elder/cam.json, the "int" camera, checked against the engine to under a game pixel before it renders),
same ground plan (plans/elder.py: the walkable floor, the door, every spot), the same five front pieces at the same places
(the front wall stub and door posts 10, the collar beam with its dark lantern and herbs 11, the cradle 12, the hearth 13,
the desk 14). Only the picture changes. Writes out/elder/render_<tag>.npz; ``finish.py --room elder`` turns it into the
room's art.

It is staged as Vivi's room is (studies/field-painting/vivi-house/bl_room.py) and as the blockout stages it: the front of
the wall sawn down to a low stub so the camera sees in over it, the front wall and the front of the roof still there for
the LIGHT (seen by no camera), with the door and the house's south-east window cut in them.

THE STORY. The village's light, the lamp-stone, rested here whenever the Elder borrowed it from the shrine, and the roots
took it. The cradle in the middle of the floor is the picture's centre: carved rootwood on a twisted stem, its bowl
blackened inside where the warm stone sat, an old velvet cushion with the stone's round hollow still pressed into it, its
carved fingers curling up round nothing -- the seat the Root Chamber's lamp-stone fits (``lib.carved_cradle``: sized for the
lair's stone, its fingers and braided rim the carved, cared-for counterpart of the throne's woven bowl). Behind it on
screen the round window glows with the dusk, where the stone would have hung in the picture. The house is dim and cold
for it: the hearth cold (grey ash, charred logs, the pot hung cold), the lantern on the beam dark, the only warm light the
candle on the desk and the late sun lying in at the door and on the Elder's cot. An old scholar's house: shelves of books
either side of the window, the desk heaped with maps of the cave, notes on the stone pinned over it, a spyglass on the
window's sill pointed north.

IT IS THE INSIDE OF THE HOUSE POND LANE SHOWS (artpass/lane.py build_elder): the same upright boards in the outside's two
tiers (the salmon lower boards, a rope belt, the grey upper boards), the stub's outside face the lower boards' salmon on
its footing stones; the door's dark frame, sawn with the stub; the window the lane
shows east of the door (-48 degrees) is in the sawn-off front, so it is in the light shell, where it is outside, and comes
in as the patch of late sun on the cot; the hat's crooked stovepipe, which leaves the roof on its east side (24 degrees),
is the hearth's flue: an iron hood at the hearth's back, the pipe up the west wall and round the back of the roof under
the thatch to where the lane sees it come out. Outside the door, the paving of the lane's yard and its two clay pots east of
the door (kept low: the bottom of the picture is the yard).

THE FOLLOW-UP PASS (Fable 5.2; the README's "Follow-up pass" under Elder's House). The room was an even warm peach: it is
the hour after sunset now, dim and blue, and three lights tell the story: the dusk in at the round window in one cool
beam, laying the window's round and cross on the floor beside the empty cradle; the one candle on the desk, on a
candlestick, with a halo; the last of the sun at the door. The window is the dusk itself (an ember behind the wood's black
line); the floor is old grey-brown boards; the roof long straw under rafters, falling off into the dark; the yard and the
wood in the evening's shade. Outside the door, Pond Lane's house after its own follow-up: the door's leaf open outward,
the porch posts sawn low (the vine on the east one), the barrel, the firewood with its ends out. lib.py is untouched.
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

ARGS = {"grass": 1.0, "lamps": 1.0, "sun": 1.0, "fill": 1.0, "window": 1.0}
_argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for i in range(0, len(_argv) - 1, 2):
    k = _argv[i].lstrip("-")
    if k in ARGS:
        ARGS[k] = float(_argv[i + 1])
LIT = ARGS["lamps"] > 0

S = BB.Stage("elder")
RNG = np.random.default_rng(31604)
K = S.room.plan()                         # the plan module: its constants place everything below
RF, ZC, DH = K.R, K.ZC, K.DOOR_HALF
WH = 880.0                                # the wall's height (the blockout's, Vivi's room's)
BELT = 0.47 * WH                          # where the lower boards end (lane.py's house: belt = 0.47 H), and the rope belt
PIECE = {name: pid for pid, (name, _foot) in S.plan.pieces.items()}     # front 10, hanging 11, cradle 12, hearth 13, desk 14
PROJECT, HIDES = A.occluder(S)
CENTRE = np.array([0.0, ZC, 0.0])
BACK0, BACK1 = math.radians(-4.0), math.radians(184.0)    # the arc of wall and roof the camera sees
ROOF = [(RF + 70, WH - 20), (RF * 0.82, 1150.0), (RF * 0.55, 1600.0), (RF * 0.3, 2100.0), (60.0, 2700.0)]   # the blockout's
PR = np.array(ROOF)
WIN_DEG, WIN_H, WIN_R = 90.0, 530.0, 215.0          # the round window in the back wall, between the shelves: behind the
#                                                     cradle on screen, its glow shows through where the stone was
SE_WIN = (-48.0, 490.0, 150.0, 150.0)               # the lane's window east of the door (lane.py: -48 deg), in the light shell
PIPE_OUT = 24.0                                     # where the stovepipe leaves the roof (lane.py's hat pipe, at 24 deg)
SUN = unit(np.array([0.094, 0.894, -0.438]))       # late, low (26 deg), from behind the camera a little to its left
CAM = np.array([S.cam["ff9"]["pos"][0], S.cam["ff9"]["pos"][2], S.cam["ff9"]["pos"][1]])    # (east, north, up)
DESK_DEG, DESK_R, DESK_HL, DESK_HW, DESK_TOP = 170.0, 760.0, 185.0, 95.0, 300.0             # in the plan's desk band
INNER_LOW = ["#93624e", "#86584a", "#9e6a52", "#7c5244", "#8e5e4a"]   # the lane's salmon boards, inside: no sun, old smoke
INNER_UP = ["#766a60", "#6a6058", "#80746a", "#625a54", "#73665c"]    # the grey upper boards
DUSK_LEAF = ["#1f3c2e", "#1c4040", "#1a3430", "#254a36", "#16302a"]     # (the follow-up) the wood round the house at dusk: the first
#                                                                         pass's sunlit green was the picture's strongest colour
DUSK_AZ = math.radians(15.0)                                  # ... from a little west of north, so its pool lies beside the cradle
DUSK_DIR = unit(np.array([math.sin(DUSK_AZ) * math.cos(math.radians(29.0)), -math.cos(DUSK_AZ) * math.cos(math.radians(29.0)),
                          -math.sin(math.radians(29.0))]))


def in_beam(x, n, half):
    """Is a thing at room (x, n), ``half`` wide, in the way of the dusk's beam on its way to the round window?"""
    return n > 600 and abs(x + (n - RF) * math.tan(DUSK_AZ)) < half   # the dusk's light in at the round window
OUTER = A.WOOD_PLANK                                                   # the stub's outside face: the lane's lower boards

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


# --------------------------------------------------------------------------- outside: Pond Lane's yard at the door
def height(d, x, n):
    """Under the floor, and a gentle rise beyond the wall (the inn's land, the blockout's flat ground)."""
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
    """The lane's yard before the door: its paving on the path out from the doorstep (worn through to earth in patches),
    the trodden earth round the wall's foot, grass beyond, the wood's floor further out in shade."""
    Xg, Ng = np.meshgrid(GXS, GNS)
    D = dist_at(Xg, Ng)
    Hh = height(D, Xg, Ng)
    rr = np.hypot(Xg, Ng - ZC)
    nn = Ng - ZC
    w = 280 + np.clip(-nn - RF, 0, None) * 0.5
    path = np.clip(0.5 + (w - np.abs(Xg)) / 140.0, 0, 1) * (nn < -RF + 30)
    worn = np.clip((B.fbm(Xg / 300.0 + 3, Ng / 300.0 + 7, 3, 17) - 0.58) * 4.0, 0, 1)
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
    """Round the house: the doorstep, the footing stones round the wall (``house``'s), grass
    beyond the trodden earth, low near the camera, a few flowers along the wall, and the wood round the back."""
    f = mb("wood")
    xs = np.linspace(-DH - 30, DH + 30, 6)[:-1] + (2 * DH + 60) / 10
    B.planks(f, Wa([(x, -RF - 120, -12) for x in xs]), (0, 1, 0), (1, 0, 0), 110, (2 * DH + 60) / 5 - 6, 18,
             pick(RNG, ["#c49a78", "#b48a68", "#a87c5e", "#bc9070"], 5, 0.06), rng=RNG)          # the doorstep: worn boards
    a = np.linspace(0, 2 * math.pi, 120, endpoint=False) + RNG.uniform(-0.02, 0.02, 120)
    a = a[A._from_door(a) > math.asin((DH + 60) / RF)]
    c = np.stack([np.cos(a) * (RF + 76), np.sin(a) * (RF + 76), RNG.uniform(-36, -20, len(a))], -1)
    r = np.stack([RNG.uniform(55, 85, len(a)), RNG.uniform(45, 65, len(a)), RNG.uniform(34, 56, len(a))], -1)
    B.blobs(mb("stone"), Wa(c), r, pick(RNG, A.STONE_GREY, len(a), 0.1) * 0.85, RNG, lump=0.2)

    def keep(x, n):
        rr_ = np.hypot(x, n - ZC)
        on_path = (np.abs(x) < 310 + np.clip(-(n - ZC) - RF, 0, None) * 0.5) & ((n - ZC) < -RF + 30)
        return (rr_ > RF + 190) & ~on_path

    def tall(x, n):
        return np.where(n - ZC < -RF - 200, 0.34, 0.6)
    A.grass(B, mb, RNG, (-3200, -2800 + ZC, 3200, 2200 + ZC), keep, gh, density=ARGS["grass"], tall=tall, weeds=0.6)
    for deg in list(np.linspace(-156, -136, 3)) + list(np.linspace(-34, -18, 3)):
        x, n = polar(deg + RNG.uniform(-3, 3), RF + 210)
        s_ = RNG.uniform(40, 58)
        B.leaf_cloud(mb("leaf"), RNG, Wp(x, n, float(gh(x, n + ZC)) + s_ * 0.35), (s_ * 1.3, s_ * 1.0, s_ * 0.5), int(s_ * 0.9), 44,
                     A.LEAF + A.LEAF_DARK[:2], flower=(6, 10, A.PINK if RNG.uniform() < 0.5 else ["#f2e9d8", "#f0c84a"]))
    for (x, n, k_) in ((-1000, -1500, 4), (1020, -1420, 3)):
        A.mushrooms(B, mb, RNG, x, n + ZC, k_, lambda x_, n_: float(gh(x_, n_)))
    rng = np.random.default_rng(88)
    for _ in range(22):                                       # the wood: none between the camera and the room
        ta = rng.uniform(0, 2 * math.pi)
        if A._from_door(ta) < 0.95:
            continue
        tr = rng.uniform(2000, 3300)
        if in_beam(math.cos(ta) * tr, math.sin(ta) * tr, 700):     # (the follow-up) none due north: the dusk comes in at the
            continue                                              # round window from there (hidden behind the roof anyway)
        base = Wp(math.cos(ta) * tr, math.sin(ta) * tr, -40.0)
        lean = rng.normal(0, 90, 2)
        rad = rng.uniform(170, 290)
        pts = B.smooth_path(np.array([base, base + (lean[0] * 0.3, lean[1] * 0.3, 1100), base + (lean[0], lean[1], 2800),
                                      base + (lean[0] * 1.8, lean[1] * 1.8, 5200)]), 4)
        B.tube(mb("bark"), pts, rad * np.linspace(1.5, 0.75, len(pts)), A.pick_one(B, rng, A.BARK, 0.06) * np.array([0.2, 0.24, 0.3]), sides=10, rng=rng)
    for _ in range(80):
        ta = rng.uniform(0, 2 * math.pi)
        if A._from_door(ta) < 1.1:
            continue
        tr = rng.uniform(1500, 3200)
        s2 = rng.uniform(360, 620)
        ch_ = rng.uniform(300, 3600)
        if in_beam(math.cos(ta) * tr, math.sin(ta) * tr, s2 * 1.3 + 280) and abs(ch_ - (WIN_H + (tr - RF) * 0.554)) < s2 * 0.7 + 280:
            continue                                              # (the follow-up) not in the dusk's beam (in_beam)
        B.leaf_cloud(mb("leaf_dark"), rng, Wp(math.cos(ta) * tr, math.sin(ta) * tr, ch_), (s2 * 1.3, s2 * 1.1, s2 * 0.7),
                     int(s2 * 0.7), rng.uniform(90, 125), DUSK_LEAF, droop=0.45)
    for _ in range(26):
        ta = rng.uniform(0, 2 * math.pi)
        if A._from_door(ta) < 1.5:
            continue
        tr = rng.uniform(RF + 260, RF + 900)
        s_ = rng.uniform(150, 280)
        x, n = math.cos(ta) * tr, math.sin(ta) * tr
        B.leaf_cloud(mb("leaf_dark" if rng.uniform() < 0.6 else "leaf"), rng, Wp(x, n, s_ * 0.45), (s_ * 1.2, s_, s_ * 0.75), int(s_ * 0.8),
                     70, DUSK_LEAF)
    rng2 = np.random.default_rng(1604)                           # (the follow-up) a far wall of leaves behind the wood: the bare
    for _ in range(90):                                          # backdrop showed between the trees as a flat pale patch
        ta = rng2.uniform(0, 2 * math.pi)
        tr, ch_, s2 = rng2.uniform(3300, 4000), rng2.uniform(900, 5200), rng2.uniform(520, 820)
        if A._from_door(ta) < 1.0 or in_beam(math.cos(ta) * tr, math.sin(ta) * tr, 1300):
            continue
        B.leaf_cloud(mb("leaf_dark"), rng2, Wp(math.cos(ta) * tr, math.sin(ta) * tr, ch_), (s2 * 1.3, s2 * 1.1, s2 * 0.8), int(s2 * 0.6),
                     rng2.uniform(110, 150), DUSK_LEAF, droop=0.45)
    bd = B.MB()
    B.lathe(bd, [(4300, -300), (4300, 7000)], tuple(CENTRE), (1, 1, 1), segs=40)
    bd.build("backdrop", mat_backdrop_dark(), shadow=False)


# --------------------------------------------------------------------------- the room: floor, wall, window, roof
def build_floor():
    """Boards east-west, worn paler where feet go (the door to the cradle, to the desk, to the cot), darker by the walls; the
    dark under them; the braided rug round the cradle; a sheet or two fallen from the desk."""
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
            wear = math.exp(-(cx / 300.0) ** 2) * (n < 0) + 0.6 * math.exp(-(math.hypot(cx + 420, n - 120) / 380.0) ** 2) \
                + 0.5 * math.exp(-(math.hypot(cx - 480, n + 60) / 340.0) ** 2)
            tone = (0.84 + 0.16 * min(wear, 1.0)) * (1.0 - 0.22 * np.clip((r_ - 650) / 380.0, 0, 1))
            col = A.pick_one(B, RNG, ["#7c6052", "#70564a", "#846656", "#685246", "#765a4e", "#8a6c5c", "#6e564a"], 0.07) * tone    # (the follow-up: old grey-brown
            # boards; the first pass's were the palest, warmest thing in the room, and the grade made the floor its light)
            B.planks(f, Wp(x + 2.5, n, -10), (1, 0, 0), (0, 1, 0), ln - 5, w - 5, 20, col, segs=1, rng=RNG)
            x += ln
    B.lathe(mb("stone"), [(0.5, -24), (RF + 60, -24)], tuple(CENTRE), hexc("#1c1614"), segs=48)
    # the rug round the cradle: braided rings, old and dulled, a fringe of tufts
    x, n, r = float(K.CRADLE[0]), float(K.CRADLE[1]), 330.0
    cl = mb("cloth")
    for r0, r1, cc in ((0.5, 120, "#2c343c"), (120, 165, "#6a5c40"), (165, 225, "#48302c"), (225, 270, "#7e7868"), (270, r, "#343a40")):   # (the follow-up: duller)
        rings = max(2, int((r1 - r0) / 22))
        for k in range(rings):
            ra, rb = r0 + (r1 - r0) * k / rings, r0 + (r1 - r0) * (k + 1) / rings
            B.lathe(cl, [(max(ra, 0.5), 4), ((ra + rb) / 2, 7), (rb, 4)], tuple(Wp(x, n)), hexc(cc) * (0.92 + 0.12 * (k % 2)), segs=48)
    a = np.linspace(0, 2 * math.pi, 120, endpoint=False)
    base = np.stack([x + np.cos(a) * r, n + np.sin(a) * r, np.full(len(a), 4.0)], -1)
    d = np.stack([np.cos(a), np.sin(a), np.zeros(len(a))], -1)
    B.planks(cl, Wa(base), d, np.cross(UP, d), RNG.uniform(18, 30, len(a)), 9, 3, hexc("#8e8268"), rng=RNG)
    # sheets fallen from the desk, flat on the boards by its front
    for (deg, rr, yaw) in ((174.0, 590.0, -0.6),):
        px, pn = polar(deg, rr)
        Ld = np.array([math.cos(yaw), math.sin(yaw), 0.0])
        B.planks(mb("paper"), Wp(px, pn, 2) - Ld * 70, Ld, np.cross(UP, Ld), 140, 100, 2, A.pick_one(B, RNG, A.PAPER_OLD, 0.06) * 0.6, rng=RNG)


def build_wall():
    """The outside's boards, inside: the lower salmon tier up to the belt, the grey tier above it, the rope belt between
    (the lane's house); sawn along the cut-away's edge, the round window's hole in the back. The plate along the top, and
    the dark outside of the wall behind the boards (with the window's hole in it)."""
    A.room_wall(B, mb, RNG, CENTRE, RF, WH, DH, front_piece=PIECE["front"], staves=72, lower=INNER_LOW, upper=INNER_UP, outer=OUTER,
                belt=BELT, openings=[(WIN_DEG, WIN_H, WIN_R + 16, WIN_R + 16)])
    # the dark outside of the wall round the back, a hole for the window
    ths = np.linspace(BACK0, BACK1, 90)
    hs = np.linspace(-20, WH, 40)
    rr = RF + 46
    v = np.array([[(math.cos(t) * rr, math.sin(t) * rr + ZC, h) for h in hs] for t in ths])
    quads = []
    for i in range(len(ths) - 1):
        tm = (ths[i] + ths[i + 1]) / 2
        da = math.atan2(math.sin(tm - math.radians(WIN_DEG)), math.cos(tm - math.radians(WIN_DEG))) * RF
        for j in range(len(hs) - 1):
            hm = (hs[j] + hs[j + 1]) / 2
            if (da / (WIN_R + 20)) ** 2 + ((hm - WIN_H) / (WIN_R + 20)) ** 2 < 1.0:
                continue
            quads.append((i * len(hs) + j, (i + 1) * len(hs) + j, (i + 1) * len(hs) + j + 1, i * len(hs) + j + 1))
    mb("stone").add(v.reshape(-1, 3), hexc("#241c1a"), quads=quads)
    B.tube(mb("wood"), Wa(_ring(RF + 12, WH + 6, BACK0, BACK1, 60)), 30, hexc("#5a3a2c"), sides=7, rng=RNG)
    # the rope belt (the outside's, at the same height), round the visible wall but across the window
    wa = math.radians(WIN_DEG) - (WIN_R + 30) / RF
    wb = math.radians(WIN_DEG) + (WIN_R + 30) / RF
    for (t0, t1) in ((BACK0 + 0.03, wa), (wb, BACK1 - 0.03)):
        tt = np.linspace(t0, t1, 50)
        ring = _ring(RF - 8, BELT, t0, t1, 50) + np.array([0, 0, 1.0]) * (6 * np.sin(tt * 5))[:, None]
        B.rope(mb("wood"), Wa(ring), 22, hexc(A.ROPE), rng=RNG)


def _ring(r, h, a0, a1, n=48):
    a = np.linspace(a0, a1, n)
    return np.stack([np.cos(a) * r, np.sin(a) * r, np.full(n, float(h))], -1)


def build_window():
    """The round window in the back wall: a heavy frame, its reveal through the wall, a cross of glazing bars, old bubbled
    glass glowing with the dusk outside (cool above, warm low down); a deep sill, and on it the Elder's spyglass on its
    little stand, pointed north up the road, a jar of dried flowers, a candle stub never relit."""
    rd, tg = radial(WIN_DEG)
    c = Wp(0, 0, WIN_H) + rd * (RF - 4)
    w = mb("wood")
    t = np.linspace(0, 2 * math.pi, 37)
    ring = c[None, :] + np.cos(t)[:, None] * tg * WIN_R + np.sin(t)[:, None] * UP * WIN_R
    B.tube(w, ring, 26, hexc("#4a3226"), sides=8, cap=False, rng=RNG)
    B.tube(w, ring + rd * 34, 18, hexc("#2e2018"), sides=6, cap=False, rng=RNG)
    for d in (tg * WIN_R, UP * WIN_R):
        B.tube(w, [c - d + rd * 18, c + d + rd * 18], 11, hexc("#3e2a20"), sides=6, rng=RNG)
    # the pane, a disc of old glass a little behind the bars: emissive
    # (the follow-up: it was a blank pale disc. It is the dusk now: the last ember of the day low down behind the black
    # line of the Thornwood, rose over it, the blue of the coming night at the top; a fine mesh, so the tree line is
    # drawn in its colours)
    k, nr = 96, 22
    ang = np.linspace(0, 2 * math.pi, k, endpoint=False)
    ctr = c + rd * 26
    rim = (np.cos(ang)[:, None] * tg + np.sin(ang)[:, None] * UP) * (WIN_R - 6)
    V = np.vstack([ctr[None, :]] + [ctr[None, :] + rim * f for f in np.linspace(0, 1, nr + 1)[1:]])
    z = (V[:, 2] - (WIN_H - WIN_R)) / (2 * WIN_R)
    u = ((V - ctr) @ tg) / WIN_R
    lo, mid, hi = hexc("#ff9a48"), hexc("#a8648c"), hexc("#3c4e94")
    col = np.where((z < 0.42)[:, None], lo + (mid - lo) * np.clip((z - 0.12) / 0.3, 0, 1)[:, None],
                   mid + (hi - mid) * np.clip((z - 0.42) / 0.5, 0, 1)[:, None])
    col = col * (1.0 + 0.9 * np.exp(-((z - 0.2) / 0.1) ** 2))[:, None]            # the ember band over the trees
    line = 0.15 + 0.05 * np.sin(u * 7.0 + 1.0) + 0.035 * np.sin(u * 17.0) + 0.03 * np.sin(u * 31.0 + 2.0)
    for (tu, tw, th) in ((-0.55, 0.05, 0.62), (0.32, 0.035, 0.5), (0.7, 0.06, 0.74)):     # three near trunks, and their heads
        line = np.maximum(line, np.where(np.abs(u - tu) < tw, th, 0.0))
        line = np.maximum(line, th - 0.02 - ((u - tu) / 0.2) ** 2 * 0.5 + 0.03 * np.sin(u * 40.0))
    col = np.where((z < line)[:, None], hexc("#10121c"), col)
    tris = [(0, 1 + j, 1 + (j + 1) % k) for j in range(k)]
    quads = []
    for r_ in range(nr - 1):
        a0_, a1_ = 1 + r_ * k, 1 + (r_ + 1) * k
        quads += [(a0_ + j, a1_ + j, a1_ + (j + 1) % k, a0_ + (j + 1) % k) for j in range(k)]
    mb("pane").add(V, col, tris=tris, quads=quads, uv=np.stack([V[:, 0] / 40.0, V[:, 2] / 40.0], -1))
    # the sill, deep, and what is on it
    sill_h = WIN_H - WIN_R - 24
    B.planks(w, Wp(0, 0, sill_h) + rd * (RF - 44) - tg * (WIN_R + 70), tg, rd, 2 * WIN_R + 140, 90, 30, hexc("#7a5238"), rng=RNG)
    top = sill_h + 15                                                 # (its front edge stays behind the walk's reach, RF - 92)
    sp = Wp(0, 0, top) + rd * (RF - 50) + tg * 70                    # the spyglass on its stand, toward the window
    for la in (0.4, 2.5, 4.6):
        d = np.array([math.cos(la), math.sin(la), 0.0])
        B.tube(mb("metal"), [sp + d * 34, sp + UP * 70], 3, hexc("#3a3028"), sides=4, rng=RNG)
    aim = unit(rd + UP * 0.22 - tg * 0.15)
    glass_c = sp + UP * 76
    B.tube(mb("metal"), [glass_c - aim * 110, glass_c + aim * 40], [15, 13], A.pick_one(B, RNG, A.GILT, 0.05), sides=10, rng=RNG)
    B.tube(mb("metal"), [glass_c + aim * 40, glass_c + aim * 120], [20, 22], A.pick_one(B, RNG, A.GILT, 0.05) * 0.85, sides=10, rng=RNG)
    jp = Wp(0, 0, top) + rd * (RF - 50) - tg * 120
    B.lathe(mb("clay"), [(20, 0), (26, 24), (24, 70), (15, 86), (17, 94)], tuple(jp), hexc("#6a7250"), segs=12)
    for j in range(7):
        tip = jp + UP * (94 + RNG.uniform(40, 110)) + RNG.normal(0, 26, 3) * np.array([1, 1, 0])
        B.tube(mb("wood"), [jp + UP * 90, tip], 2.5, hexc("#6a5a3a"), sides=3, rng=RNG)
        B.blobs(mb("cloth"), [tip], (11, 11, 9), A.pick_one(B, RNG, ["#8a6a5a", "#9a7a4a", "#7a6a6a", "#a08a60"], 0.06), RNG, lump=0.3,
                rings=3, segs=5)
    A.candle(B, mb, RNG, Wp(0, 0, top) + rd * (RF - 50) - tg * 190, h=42.0, r=13.0, lit=False, dish=True, drips=4)


def build_shell():
    """The front of the wall and roof for the light only: the door and the lane's south-east window cut in it."""
    sh = B.MB()
    A.room_shell(B, sh, CENTRE, RF, WH, DH, ROOF, holes=[SE_WIN], door_h=440.0)
    sh.build("light_shell", MATS["stone"], camera=False)


def build_roof():
    """The hat's underside: its lining, rafters, battens, the straw's ends (lib.roof_inside)."""
    # (the follow-up: a batten every 105 over short straw read as a lattice over a third of the picture, as light as the
    # floor. The straw runs long down the slope between a few purlins now, dark and close in colour, under more rafters,
    # a little paler than it and greyer than the inn's: beams fanning up into the dark)
    A.roof_inside(B, mb, RNG, CENTRE, ROOF, strips=2.1, rafters=19, battens=330.0,
                  colours=("#262224", "#2c2628", "#222024", "#302a2a"), rafter_cols=["#4e4642", "#46403e", "#565048"])


def build_stovepipe():
    """The hearth's flue: from the iron hood at its back, along the west wall low (under the wall's sawn edge) to where the
    wall stands whole, up it, and round the back of the roof under the thatch, held up by wires from the rafters, to the
    hat's east side, where Pond Lane sees the crooked stovepipe come out of the thatch."""
    path = [Wa([(*polar(*p_), h)])[0] for (p_, h) in (((203, RF - 40), 300), ((199, RF - 36), 385), ((194, RF - 34), 470),
                                                         ((190, RF - 34), 600), ((187, RF - 34), 760), ((185, RF - 50), 900))]
    for (deg, h) in ((180, 1050), (172, 1200), (160, 1330), (140, 1420), (115, 1460), (90, 1470), (65, 1460), (45, 1440)):
        path.append(Wa([(*polar(deg, roof_r(h) - 120), h)])[0])
    path.append(Wa([(*polar(PIPE_OUT + 4, roof_r(1440) - 40), 1440)])[0])
    path.append(Wa([(*polar(PIPE_OUT, roof_r(1460) + 70), 1470)])[0])
    pp = B.smooth_path(np.array(path), 5)
    B.tube(mb("stone"), pp, 19, hexc("#211f24"), sides=10, rng=RNG)       # (the follow-up: thinner and sooted; it was a
    #                                                                        wide pale-grey snake across the roof)
    for f in np.linspace(0.06, 0.92, 9):                             # its joints, and the brackets and wires that hold it
        k = int(f * (len(pp) - 1))
        tg_ = unit(pp[min(k + 1, len(pp) - 1)] - pp[k])
        q = pp[k]
        n1 = unit(np.cross(tg_, UP)) if abs(tg_ @ UP) < 0.95 else np.array([1.0, 0, 0])
        n2 = unit(np.cross(tg_, n1))
        ring = [q + (math.cos(s) * n1 + math.sin(s) * n2) * 23 for s in np.linspace(0, 2 * math.pi, 13)]
        B.tube(mb("metal"), ring, 5, hexc("#2a2830"), sides=4, cap=False, rng=RNG)
        if q[2] > 950:
            r_ = math.hypot(q[0], q[1] - ZC)
            up_r = roof_r(q[2] + 200) - 40
            top = np.array([q[0] * up_r / r_, (q[1] - ZC) * up_r / r_ + ZC, q[2] + 200])
            B.tube(mb("metal"), [q + UP * 36, top], 2.5, hexc("#2c2c30"), sides=4, rng=RNG)
    B.lathe(mb("thatch"), [(80, 0), (62, 16)], tuple(pp[-4]), hexc("#3a2a22"), segs=12)
    # the hood: a cone of beaten iron over the hearth's back edge, against the wall north of the middle of its back (from
    # the camera the wall straight behind the hearth is to its LEFT: a hood there stood in front of half the ring)
    hc = Wp(*polar(203, RF - 40), 0)
    B.lathe(mb("metal", PIECE["hearth"]), [(84, 150), (64, 190), (40, 240), (28, 275), (27, 300)], tuple(hc),
            np.array([hexc("#4a4650"), hexc("#524e58"), hexc("#4e4a54"), hexc("#3e3a44"), hexc("#3a3640")]), segs=18)
    B.tube(mb("metal", PIECE["hearth"]), Wa(_ring(83, 152, 0, 2 * math.pi, 25)) + (hc - CENTRE) * np.array([1, 1, 0]),
           5, hexc("#3a3640"), sides=5, cap=False, rng=RNG)
    print("stovepipe: hides a walker:", hides(*polar(196, RF - 34), 50, 620, up=330))


def build_beam():
    """Front piece 11: the collar beam across the room under the roof (the blockout's), the lantern hung from it dark (the
    lamp-stone lit it), bundles of herbs drying on its hooks. Returns the lantern glass's centre."""
    pid = PIECE["hanging"]
    BN, BH = -60.0, 1150.0
    bx = math.sqrt(max(roof_r(BH) ** 2 - BN ** 2, 0)) + 30
    B.tube(mb("wood", pid), B.smooth_path(Wa([(-bx, BN, BH), (-bx / 2, BN + 6, BH + 12), (0, BN - 4, BH + 8), (bx / 2, BN + 4, BH + 10), (bx, BN, BH)]), 4),
           30, A.pick_one(B, RNG, ["#5a3a2c", "#63402f"], 0.05), sides=9, rng=RNG)
    hook = Wp(270.0, BN, BH - 30)
    B.tube(mb("metal", pid), [hook, hook - UP * 26], 7, hexc("#2c2c30"), sides=4, rng=RNG)
    g = A.dark_lantern(B, mb, RNG, hook - UP * 26, chain=150.0, scale=1.35, piece=pid, glass="glass", glass_col="#3a2c22")
    # (the follow-up: five fresh green bunches hung before the shelves and beside the window, and the dark lantern was
    # lost among them. Three, dried to straw and dull sage, out at the beam's ends; the lantern is a little bigger and
    # hangs alone)
    for (hx, drop, cols) in ((-560, 150, ["#6f6a48", "#7a7450", "#5e5c40"]), (-440, 200, ["#8a7a52", "#96865a", "#7a6c48"]),
                             (580, 150, ["#8a7448", "#7a683e", "#9a8450"])):
        top = Wp(hx, BN, BH - 28)
        B.tube(mb("wood", pid), [top, top - UP * drop], 3, hexc("#a8987a"), sides=4, rng=RNG)
        B.leaf_cloud(mb("leaf", pid), RNG, top - UP * (drop + 60), (38, 38, 70), 36, 40, cols, droop=1.3)
    return g


# --------------------------------------------------------------------------- the cradle (front piece 12)
def build_cradle():
    """Front piece 12: the empty carved cradle (lib.carved_cradle), and the Elder's polishing cloth over its foot."""
    pid = PIECE["cradle"]
    x, n, _r = K.CRADLE
    stone = A.carved_cradle(B, mb, RNG, Wp(x, n, 0.0), stone_r=200.0, rim_r=148.0, rim_h=470.0, piece=pid)
    print(f"cradle: the stone's empty seat at {stone.round(0)}; canvas {np.round(PROJECT(stone[0], stone[1], stone[2])[:2], 1)}")
    return stone


# --------------------------------------------------------------------------- the Elder's things
def build_shelves():
    """Bookshelves round the back wall either side of the window (the plan's SHELF_ARCS), and on their tops rolled charts,
    stacks of books, a brass orrery."""
    depth, H = K.SHELF_DEPTH, 820.0
    levels = [20.0, 200.0, 380.0, 560.0, 740.0]
    for (a0, a1) in K.SHELF_ARCS:
        A.round_bookcase(B, mb, RNG, CENTRE, a0, a1, RF, depth, H, levels, seg_deg=9.0)
    rm = RF - 14 - depth / 2
    for (deg, kind) in ((34, "rolls"), (48, "books"), (62, "rolls"), (114, "orrery"), (128, "rolls"), (142, "books")):
        rd, tg = radial(deg)
        q = Wp(0, 0, H + 11) + rd * rm
        if kind == "rolls":
            for j in range(3):
                d = unit(tg + rd * RNG.normal(0, 0.08))
                z = 18 + j * 26 + (j == 2) * 4
                B.tube(mb("paper"), [q - d * 80 + tg * (j - 1) * 8 + UP * z, q + d * 80 + UP * z], 15, A.pick_one(B, RNG, A.PAPER_OLD, 0.06), sides=8, rng=RNG)
        elif kind == "books":
            hh = 0.0
            for j in range(3):
                bt = RNG.uniform(18, 26)
                Ld = unit(tg + rd * RNG.normal(0, 0.1))
                B.planks(mb("cloth"), q + UP * (hh + bt / 2) - Ld * 60, Ld, np.cross(UP, Ld), 120, 88, bt, A.pick_one(B, RNG, A.BOOK_COLS, 0.08), rng=RNG)
                hh += bt
        else:                                                         # a little orrery: a ball on a stand inside two rings
            B.lathe(mb("metal"), [(34, 0), (30, 10), (8, 20), (6, 60)], tuple(q), A.pick_one(B, RNG, A.GILT, 0.05), segs=10, close_top=True)
            ctr = q + UP * 120
            B.blobs(mb("clay"), [ctr], (26, 26, 26), hexc("#3a5a6a"), RNG, lump=0.02)
            for tilt in (0.35, -0.5):
                t = np.linspace(0, 2 * math.pi, 25)
                e1, e2 = tg, unit(UP * math.cos(tilt) + rd * math.sin(tilt))
                ring = [ctr + (math.cos(s) * e1 + math.sin(s) * e2) * 58 for s in t]
                B.tube(mb("metal"), ring, 3, A.pick_one(B, RNG, A.GILT, 0.05), sides=4, cap=False, rng=RNG)


def build_desk():
    """Front piece 14: the desk against the west-back wall (in the plan's desk band), heaped with maps of Bellroot Cave and
    notes; an open book, an inkpot and quill, a lens; the lit candle (the room's one warm light); the Elder's high-backed
    chair at its north end, a shawl over its back; his notes on the stone pinned to the wall over it. Returns the flame."""
    pid = PIECE["desk"]
    rd, tg = radial(DESK_DEG)                     # rd: out to the wall; tg: along the wall, toward its south end (184 deg)
    c = Wp(*polar(DESK_DEG, DESK_R), 0)
    w = mb("wood", pid)
    dark = hexc("#5a3a2c")
    yaw = A.rot("Z", math.radians(DESK_DEG + 90))
    A.box(w, c + UP * (DESK_TOP - 15), (2 * DESK_HL, 2 * DESK_HW, 30), hexc("#6e4a34"), R=yaw)
    A.box(w, c + UP * (DESK_TOP - 44) - rd * (DESK_HW - 8), (2 * DESK_HL - 30, 14, 40), dark, R=yaw)           # its apron
    for sl in (-1, 1):
        for sw in (-1, 1):
            p = c + tg * sl * (DESK_HL - 22) + rd * sw * (DESK_HW - 18)
            A.box(w, p + UP * (DESK_TOP - 30) / 2, (32, 32, DESK_TOP - 30), dark, R=yaw)
    p = c + tg * (DESK_HL - 75)                                         # a cabinet of drawers under the south end
    A.box(w, p + UP * 125, (120, 2 * DESK_HW - 26, 250), hexc("#7a5238"), R=yaw)
    for k in range(3):
        A.box(mb("metal", pid), p - rd * (DESK_HW - 12) + UP * (50 + k * 75), (14, 6, 6), A.pick_one(B, RNG, A.GILT, 0.05), R=yaw)
    top = A.map_heap(B, mb, RNG, c + tg * -10 + rd * 8, tg, rd, DESK_HL - 30, DESK_HW - 16, DESK_TOP, sheets=18, rolls=5, piece=pid)
    # the open book, at the front, toward the room
    bk = c - rd * 30 - tg * 70 + UP * (top + 4)
    Lb = unit(tg * math.cos(0.25) - rd * math.sin(0.25))
    for s in (-1, 1):
        Wb = np.cross(UP, Lb)
        B.planks(mb("paper", pid), bk + Wb * s * 46 - Lb * 60, Lb, unit(Wb * s + UP * 0.12), 120, 86, 8, hexc("#e8dcc0"), rng=RNG)
    B.planks(mb("cloth", pid), bk - Lb * 64 + UP * -6, Lb, np.cross(UP, Lb), 128, 190, 6, hexc("#4a2a30"), rng=RNG)
    ip = c + tg * 60 - rd * 50 + UP * DESK_TOP                          # the inkpot and its quill
    B.lathe(mb("clay", pid), [(20, 0), (24, 10), (22, 30), (12, 38), (13, 44)], tuple(ip + UP * (top - DESK_TOP)), hexc("#1e2430"), segs=10)
    qd = unit(rd * 0.3 + UP + tg * 0.4)
    B.tube(mb("paper", pid), [ip + UP * (top - DESK_TOP + 30), ip + UP * (top - DESK_TOP + 30) + qd * 150], [3, 1.5], hexc("#d8d0c0"), sides=4, rng=RNG)
    B.leaves(mb("paper", pid), ip + UP * (top - DESK_TOP + 30) + qd * 60, qd, unit(np.cross(qd, rd)), 110, 26, hexc("#e2dcd0"), fold=0.1)
    lp = c - tg * 120 + rd * 10 + UP * (top + 4)                        # a reading lens
    B.lathe(mb("metal", pid), [(30, 0), (32, 4), (30, 8)], tuple(lp), A.pick_one(B, RNG, A.GILT, 0.05), segs=16)
    B.tube(mb("wood", pid), [lp + tg * 30, lp + tg * 90], 5, dark, sides=5, rng=RNG)
    # the candle, lit, at the back of the desk against the wall
    cp = c + rd * 52 + tg * 40 + UP * top
    # (the follow-up: its flame was a few pixels and it had no glow. It stands on a brass candlestick now, a thick
    # candle burnt half down, its flame a tall one, and a halo round it that only the camera sees)
    g_ = A.pick_one(B, RNG, A.GILT, 0.05)
    B.lathe(mb("metal", pid), [(0.5, 0), (46, 0), (50, 8), (30, 16), (12, 26), (10, 70), (17, 82), (10, 94), (10, 130), (34, 140), (38, 148), (16, 150)],
            tuple(cp), g_, segs=14)
    cp = cp + UP * 148
    A.candle(B, mb, RNG, cp, h=96.0, r=18.0, lit=False, piece=pid, drips=8, dish=False)
    flame = cp + UP * 130
    if LIT:
        B.lathe(mb("flame", pid), [(4, 102), (10, 114), (9, 130), (4, 148), (0.5, 166)], tuple(cp), hexc("#ffdc90"), segs=10)
        A.halo_disc(mb("halo"), flame, 230.0, CAM - flame)
    # the chair at the north end, turned toward the desk, a shawl over its back
    ch = Wp(*polar(DESK_DEG - DESK_HL / DESK_R * 180 / math.pi - 6, DESK_R - 40), 0)
    fwd = unit(c - ch)                                                  # it faces the desk
    sd = np.cross(UP, fwd)
    cw = mb("wood", pid)
    for (a_, b_) in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        p = ch + fwd * a_ * 70 + sd * b_ * 70
        B.tube(cw, [p, p + UP * 220], 11, dark, sides=6, rng=RNG)
    A.box(cw, ch + UP * 230, (160, 160, 24), hexc("#7a5238"), R=A.rot("Z", math.atan2(fwd[1], fwd[0])))
    for b_ in (-1, 1):
        p = ch - fwd * 70 + sd * b_ * 70
        B.tube(cw, [p + UP * 230, p + UP * 560 - fwd * 20], 12, dark, sides=6, rng=RNG)
    for hh in (360.0, 450.0, 540.0):
        B.tube(cw, [ch - fwd * (70 + (hh - 230) * 0.06) - sd * 70 + UP * hh, ch - fwd * (70 + (hh - 230) * 0.06) + sd * 70 + UP * hh], 8, dark, sides=5, rng=RNG)
    sh = ch - fwd * 86 + UP * 520
    B.planks(mb("cloth", pid), sh - sd * 80, sd, unit(-UP * 0.9 - fwd * 0.4), 160, 210, 8, hexc("#4a5a6a"), bow=0.08, segs=3, rng=RNG)
    print("desk chair: hides a walker:", hides(*polar(DESK_DEG - DESK_HL / DESK_R * 180 / math.pi - 6, DESK_R - 40), 110, 560))
    # his notes on the stone and maps of the cave, pinned to the wall over the desk
    for (deg, hh, ww, hw_, kind) in ((158, 640, 180, 140, "cave"), (166, 520, 130, 100, "stone"), (171, 700, 120, 150, "stone"),
                                     (177, 560, 150, 120, "cave"), (181, 700, 110, 90, "notes"), (162, 760, 100, 80, "notes")):
        r2, t2 = radial(deg)
        pc = Wp(0, 0, hh) + r2 * (RF - 6)
        Lp = unit(t2 + UP * RNG.normal(0, 0.05))
        B.planks(mb("paper"), pc - Lp * ww / 2, Lp, unit(np.cross(r2, Lp) * -1), ww, hw_, 3, A.pick_one(B, RNG, A.PAPER_OLD, 0.06), rng=RNG)
        Up_ = unit(np.cross(Lp, r2))
        if kind == "stone":                                          # a ring drawn round and round, the stone
            for s in np.linspace(0, 2 * math.pi, 14, endpoint=False):
                q0 = pc - r2 * 3 + (Lp * math.cos(s) + Up_ * math.sin(s)) * 30
                q1 = pc - r2 * 3 + (Lp * math.cos(s + 0.5) + Up_ * math.sin(s + 0.5)) * 30
                B.tube(mb("paper"), [q0, q1], 2.2, hexc("#3a2a26"), sides=3, cap=False, rng=RNG)
        else:                                                        # lines: passages, or a hand's notes
            for j in range(5 if kind == "cave" else 6):
                if kind == "cave":
                    q = pc - r2 * 3 + Lp * RNG.uniform(-ww * 0.35, ww * 0.25) + Up_ * RNG.uniform(-hw_ * 0.3, hw_ * 0.3)
                    pts = [q]
                    d = unit(Lp * RNG.normal() + Up_ * RNG.normal())
                    for _ in range(3):
                        d = unit(d + (Lp * RNG.normal() + Up_ * RNG.normal()) * 0.5)
                        pts.append(pts[-1] + d * 22)
                    B.tube(mb("paper"), pts, 2.2, hexc("#3a2a26"), sides=3, cap=False, rng=RNG)
                else:
                    q = pc - r2 * 3 + Up_ * (hw_ * 0.3 - j * hw_ * 0.12) - Lp * ww * 0.35
                    B.tube(mb("paper"), [q, q + Lp * ww * RNG.uniform(0.4, 0.7)], 1.8, hexc("#3a2a26"), sides=3, cap=False, rng=RNG)
    return flame


def build_hearth():
    """Front piece 13: the round stone hearth, cold (lib.cold_hearth): grey ash, charred logs, the pot hung cold on its
    tripod (low and to the south-west, as the blockout keeps it: anything tall here hides the desk). The woodbox beside it,
    its logs unburnt. (The iron hood at its back and the flue: build_stovepipe.)"""
    pid = PIECE["hearth"]
    deg, r, rad = K.HEARTH
    c = Wp(*polar(deg, r), 0)
    A.cold_hearth(B, mb, RNG, c, rad, piece=pid, tripod=(-35.0, -45.0), tripod_h=380.0, pot_h=150.0)
    p = Wp(*polar(190.0, 830.0), 0)                                     # the woodbox against the wall
    rd, tg = radial(190.0)
    A.box(mb("wood", pid), p + UP * 70, (120, 170, 140), hexc("#6a4632"), R=A.rot("Z", math.radians(190.0)))
    for k in range(6):
        q = p + UP * (150 + (k // 3) * 34) + tg * (-50 + (k % 3) * 50) + rd * RNG.uniform(-6, 6)
        bk = A.pick_one(B, RNG, A.BARK, 0.06)
        B.tube(mb("bark", pid), [q - rd * 70, q + rd * 70, q + rd * 72], 22, np.array([bk, bk, hexc("#d2b08a")]), sides=7, rng=RNG)
    print("woodbox: hides a walker:", hides(*polar(190.0, 830.0), 110, 220))


def build_cot():
    """The Elder's cot along the east wall (the plan's COT): a low frame (a tall head would stand in front of a walker by the
    shelves' corner), a straw mattress, a quilt of dull squares, a pillow, a blanket folded at the foot, a book left open
    face-down; over it on the wall, pegs with his hat and a satchel, and a little shelf."""
    deg, r, hl, hw = K.COT
    rd, tg = radial(deg)                                                # tg: foot (south) -> head (north)
    c = Wp(*polar(deg, r), 0)
    w = mb("wood")
    frame = hexc("#6e4a34")
    yaw = A.rot("Z", math.radians(deg + 90))
    for s in (-1, 1):
        A.box(w, c + rd * s * (hw - 14) + UP * 110, (2 * hl, 26, 70), frame, R=yaw)
    for end, hh in ((1, 220.0), (-1, 170.0)):
        # the head's room-side corner cut back and its post left off: a walker between the cot's head and the shelves
        # stands right behind that corner, and the plate draws it under him
        cut = 40.0 if end == 1 else 0.0
        A.box(w, c + tg * end * (hl - 12) + rd * cut / 2 + UP * hh / 2, (2 * hw - cut, 26, hh), hexc("#7a5238"), R=A.rot("Z", math.radians(deg)))
        for s in ((1,) if end == 1 else (-1, 1)):
            q = c + tg * end * (hl - 12) + rd * s * (hw - 6)
            B.tube(w, [q, q + UP * (hh + 30)], 18, frame, sides=7, rng=RNG)
            B.blobs(w, [q + UP * (hh + 40)], (21, 21, 18), frame, RNG, lump=0.06)
    A.box(mb("cloth"), c + UP * 165, (2 * hl - 40, 2 * hw - 30, 70), hexc("#b8ac8c"), R=yaw)               # the mattress
    quilt = ["#6a3a32", "#3e5266", "#8a7448", "#4e5e44", "#7a5a3a", "#5a4256", "#a89a80"]
    qn, qm = 6, 3
    lq, wq = (2 * hl - 200) / qn, (2 * hw - 16) / qm
    for i in range(qn):
        for j in range(qm):
            cc = c + tg * (-hl + 40 + lq * (i + 0.5)) + rd * (-hw + 8 + wq * (j + 0.5)) + UP * (202 + RNG.uniform(0, 4))
            B.planks(mb("cloth"), cc - tg * (lq - 3) / 2, tg, rd, lq - 3, wq - 3, 8, A.pick_one(B, RNG, quilt, 0.07), rng=RNG)
    cc = c + tg * (-hl + 40 + lq * (np.arange(qn) + 0.5))[:, None] - rd * (hw + 4) + UP * 150     # over the room side
    B.planks(mb("cloth"), cc - tg * (lq - 3) / 2, tg, UP, lq - 3, 104, 8, pick(RNG, quilt, qn, 0.07), rng=RNG)
    B.blobs(mb("cloth"), [c + tg * (hl - 100) + UP * 222], (60, 90, 26), hexc("#d8d0bc"), RNG, lump=0.08)        # the pillow
    B.blobs(mb("cloth"), [c - tg * (hl - 70) + UP * 216], (60, 110, 22), hexc("#5a4a3e"), RNG, lump=0.12)        # the blanket
    bk = c + tg * 20 - rd * 20 + UP * 214                                # a book, open, face-down
    Lb = unit(tg * math.cos(0.5) + rd * math.sin(0.5))
    Wb = np.cross(UP, Lb)
    for s in (-1, 1):
        B.planks(mb("cloth"), bk + Wb * s * 30 - Lb * 50, Lb, unit(Wb * s - UP * 0.35), 100, 64, 10, hexc("#2a4652"), rng=RNG)
    # pegs over the cot: his hat on one, a satchel on the other (a robe hung under the hat read as somebody standing there)
    for (pdeg, hh) in ((0.0, 600.0), (17.0, 650.0)):
        r2, t2 = radial(pdeg)
        q = Wp(0, 0, hh) + r2 * (RF - 14)
        B.tube(w, [q, q - r2 * 50 + UP * 10], 9, hexc("#8a5a40"), sides=5, rng=RNG)
        if pdeg < 10:
            B.tube(mb("cloth"), [q - r2 * 40 + UP * 4, q - r2 * 50 - t2 * 40 - UP * 90, q - r2 * 50 + t2 * 40 - UP * 90, q - r2 * 40 + UP * 4],
                   4, hexc("#5a3e2a"), sides=4, cap=False, rng=RNG)                                         # the satchel's strap
            B.blobs(mb("cloth"), [q - r2 * 52 - UP * 150], (70, 26, 60), hexc("#6a4a32"), RNG, lump=0.08)    # the satchel
        else:
            hat = q - r2 * 56 - UP * 70
            B.lathe(mb("cloth"), [(130, 0), (100, 12), (60, 36), (44, 140), (26, 230), (6, 300)], tuple(hat), hexc("#3e3a52"), segs=14,
                    wobble=0.1, seed=5)
            B.lathe(mb("cloth"), [(61, 36), (63, 52)], tuple(hat), hexc("#8a7448"), segs=14)
    r2, t2 = radial(-6.0)
    sp = Wp(0, 0, 760) + r2 * (RF - 40)
    B.planks(w, sp - t2 * 120, t2, r2, 240, 70, 16, hexc("#7a5238"), rng=RNG)
    B.lathe(mb("clay"), [(18, 0), (26, 20), (24, 60), (14, 74)], tuple(sp - t2 * 60 + UP * 8), hexc("#8a4a32"), segs=10)
    B.lathe(mb("clay"), [(16, 0), (20, 6), (20, 44)], tuple(sp + t2 * 40 + UP * 8), hexc("#c2b494"), segs=10)
    print("cot: its north end hides a walker:", hides(*polar(deg + hl / r * 180 / math.pi, r), hw, 290))


# --------------------------------------------------------------------------- the front: the door, the stub's outside
def build_front():
    """Front piece 10 besides the stub: the sill, the door posts (the outside's dark frame, sawn); outside the stub, the
    lane's two clay pots east of the door, low. The door's leaf is left out, as the game's cut-aways leave theirs (standing
    open against the stub's inner face, sawn with it, it read as a black hole by the doorway)."""
    pid = PIECE["front"]
    fr = mb("wood", pid)
    B.planks(fr, Wp(-DH - 5, -RF + 6, -6), (1, 0, 0), (0, 1, 0), 2 * DH + 10, 50, 26, hexc("#6a4632"), rng=RNG)
    for sx, ph in ((-1, 320.0), (1, 240.0)):
        B.tube(fr, Wa([(sx * (DH + 26), -RF + 4, -10), (sx * (DH + 28), -RF + 4, ph * 0.6), (sx * (DH + 26), -RF + 4, ph)]), 36,
               hexc("#5a3a2c"), sides=8, rng=RNG)
        B.lathe(fr, [(37, ph - 4), (28, ph + 10), (16, ph + 16)], tuple(Wp(sx * (DH + 26), -RF + 4)), hexc("#b08a62"), segs=8)   # the saw cut
    # outside the stub: two clay pots east of the door (the lane's, by its barrel), low (its firewood west of the door, as
    # logs lying across the stub's foot, read as a stair: left out)
    pot = [(46, 0), (74, 32), (80, 70), (62, 108), (44, 122), (54, 134)]
    for (deg, rr, s) in ((-59.0, RF + 205, 1.0), (-66.0, RF + 170, 0.72)):
        x, n = polar(deg, rr)
        B.lathe(mb("clay", pid), [(p * s, h * s) for p, h in pot], tuple(Wp(x, n, -26)), hexc("#8a5a44") * (0.9 + 0.2 * s), segs=12)
    # ---- the follow-up: Pond Lane's outside of this house after ITS follow-up (lane.py build_elder), as far as a cut-away
    # shows it. The door's one leaf stands open outward on the west post, off the walk, sawn off with the posts: the
    # camera sees its inside face (the outside's boards, two ledges and a brace, strap hinges, an iron ring). The porch's
    # two posts stand either side of the doorstep, sawn low (the brim, the beam and the dark lantern hung from its west
    # end are above the cut), the flowering vine round the foot of the east one only. The barrel east of the door, by the
    # pots. The firewood west of the door, stacked against the wall with its sawn ends out (lying across the stub's foot
    # it read as a stair, the first pass: the ends face the camera now, pale rounds in three rows).
    hinge = np.array([-(DH + 30), -RF - 34, 0.0])
    d = unit(np.array([-0.97, -0.24, 0.0]))
    nin = np.array([0.24, -0.97, 0.0])                             # the leaf's inside face looks at the path and the camera
    hgt = 300.0
    for j in range(6):
        q = Wp(*(hinge + d * (j * 46 + 27))[:2], -4)
        hj = hgt + RNG.uniform(-14, 14) - 14 * j
        B.planks(fr, q, UP, d, hj, 44, 16, A.pick_one(B, RNG, ["#a8684f", "#9a6a55", "#b07a60", "#8a5a4a"], 0.06), rng=RNG)
        B.planks(fr, q + UP * (hj + 1), d, nin, 44, 16, 3, hexc("#e0b894"), rng=RNG)                # the saw cut, pale
    for hb in (56.0, hgt - 110.0):
        B.planks(fr, Wp(*(hinge + d * 6)[:2], hb) + nin * 12, d, UP, 270, 34, 12, hexc("#5a3a2c"), rng=RNG)
        B.planks(mb("metal", pid), Wp(*(hinge + d * 2)[:2], hb) + nin * 20, d, UP, 190, 13, 5, hexc("#26262a"), rng=RNG)
        B.blobs(mb("metal", pid), [Wp(*(hinge + d * 4)[:2], hb) + nin * 22], (11, 11, 16), hexc("#26262a"), RNG, lump=0.05)
    p0, p1 = Wp(*(hinge + d * 14)[:2], 76) + nin * 12, Wp(*(hinge + d * 262)[:2], hgt - 128) + nin * 12
    B.planks(fr, p0, unit(p1 - p0), unit(np.cross(nin, unit(p1 - p0))), float(np.linalg.norm(p1 - p0)), 30, 11, hexc("#63402f"), rng=RNG)
    rc = Wp(*(hinge + d * 232)[:2], 130) + nin * 22
    B.tube(mb("metal", pid), [rc + (math.cos(t) * d + math.sin(t) * UP) * 24 for t in np.linspace(0, 2 * math.pi, 13)], 4.5,
           hexc("#2c2c30"), sides=4, cap=False, rng=RNG)
    print("door leaf: tip", (hinge + d * 280)[:2].round(0), "hides a walker:", hides(*(hinge + d * 140)[:2], 140, hgt))
    for sx, ph in ((-1, 250.0), (1, 190.0)):                      # the porch posts (lane.py: DOOR_X -/+ 250, 210 before the wall)
        x, n = sx * 250.0, -RF - 210.0
        z0 = float(gh(x, n + ZC))
        B.tube(fr, Wa([(x, n, z0 - 20), (x + sx * 4, n + 3, z0 + ph * 0.5), (x + sx * 2, n + 6, z0 + ph)]), 40, hexc("#5a3a2c"), sides=8, rng=RNG)
        B.lathe(fr, [(41, ph - 4), (30, ph + 10), (16, ph + 16)], tuple(Wp(x + sx * 2, n + 6, z0)), hexc("#b08a62"), segs=8)
        B.blobs(mb("stone", pid), [Wp(x, n, z0 + 6)], (70, 64, 30), A.pick_one(B, RNG, A.STONE_GREY, 0.08), RNG, lump=0.15)
        if sx > 0:
            for k_ in range(4):
                c_ = Wp(x + 18, n, z0 + ph * (k_ + 0.5) / 4.6) + RNG.normal(0, 12, 3)
                B.leaf_cloud(mb("leaf", pid), RNG, c_, (50, 46, 52), 16, 46, ["#4a6a3c", "#567644", "#3e5c36", "#466238"],
                             flower=(2, 9, ["#b8507a", "#c46a8c"]) if k_ > 1 else None)
        print(f"porch post {sx:+d}: hides a walker: {hides(x, n, 45, ph)}")
    bx, bn = polar(-50.0, RF + 150)                               # the barrel (lane.py: at -52 deg, 130 off the wall)
    bc = np.array([hexc(c_) for c_ in ("#7a5038", "#83583f", "#8a5e44", "#83583f", "#7a5038", "#a07a58")])
    B.lathe(mb("wood", pid), [(80, 0), (100, 52), (106, 112), (100, 170), (84, 220), (76, 224)], tuple(Wp(bx, bn, float(gh(bx, bn + ZC)) - 8)), bc,
            segs=14, close_top=True)
    for hb in (50.0, 172.0):
        a_ = np.linspace(0, 2 * math.pi, 25)
        B.tube(mb("metal", pid), Wa(np.stack([bx + np.cos(a_) * 103, bn + np.sin(a_) * 103, np.full(25, hb + float(gh(bx, bn + ZC)) - 8)], -1)), 7,
               hexc("#2e2e34"), sides=5, cap=False, rng=RNG)
    print("barrel: hides a walker:", hides(bx, bn, 106, 224))
    for row, cnt in enumerate((5, 4, 3)):                         # the firewood (lane.py: three rows at -128 deg, ends out)
        for i in range(cnt):
            a_ = math.radians(-131 - row * 1.2 + i * 4.6) + RNG.uniform(-0.008, 0.008)
            r0 = RF + 84
            c_ = np.array([r0 * math.cos(a_), r0 * math.sin(a_), 30 + row * 62.0 + float(gh(r0 * math.cos(a_), r0 * math.sin(a_) + ZC))])
            do = np.array([math.cos(a_), math.sin(a_), 0.0])
            bk = A.pick_one(B, RNG, A.BARK, 0.06)
            ln = RNG.uniform(110, 150)
            B.tube(mb("bark", pid), Wa([c_, c_ + do * ln * 0.5, c_ + do * (ln - 3), c_ + do * ln]), RNG.uniform(30, 36),
                   np.array([bk, bk, bk, A.pick_one(B, RNG, A.LOG_CUT, 0.06)]), sides=8, rng=RNG)
    print("firewood: hides a walker:", hides(*polar(-128.0, RF + 150), 130, 200))


# --------------------------------------------------------------------------- materials, light, render
def mat_backdrop_dark(name="backdrop_dark"):
    m = B.mat_backdrop(name)
    for nd_ in m.node_tree.nodes:
        if nd_.type == "EMISSION":
            nd_.inputs["Strength"].default_value = 0.035
        if nd_.type == "VALTORGB":                                  # (the follow-up) the far wood at dusk: darker and blue
            for el in nd_.color_ramp.elements:
                c_ = el.color
                el.color = (c_[0] * 0.3, c_[1] * 0.42, c_[2] * 0.8, 1.0)
    return m


def mat_pane(name="pane", strength=1.6):
    """Old bubbled glass with the dusk behind it: the vertex colour, emitting, mottled."""
    m, nt, out = B._mat(name)
    L = nt.links.new
    col = B._n(nt, "ShaderNodeAttribute", attribute_name="Col")
    geo = B._n(nt, "ShaderNodeNewGeometry")
    nz = B._n(nt, "ShaderNodeTexNoise")
    B._inp(nz, "Scale", 18.0); B._inp(nz, "Detail", 3.0)
    L(geo.outputs["Position"], nz.inputs["Vector"])
    r = B._n(nt, "ShaderNodeMapRange")
    B._inp(r, "From Min", 0.3); B._inp(r, "From Max", 0.7); B._inp(r, "To Min", 0.82); B._inp(r, "To Max", 1.1)
    L(nz.outputs[0], r.inputs["Value"])
    mix = B._n(nt, "ShaderNodeVectorMath", operation="SCALE")
    L(col.outputs["Color"], mix.inputs[0]); L(r.outputs["Result"], mix.inputs["Scale"])
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Strength"].default_value = strength
    L(mix.outputs["Vector"], e.inputs["Color"])
    L(e.outputs["Emission"], out.inputs["Surface"])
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
    "carved": B.mat_rough("carved", 3.0, 0.16, rough=0.42, bump=0.25, bump_dist=0.01),
    "velvet": A.mat_velvet(B), "wax": B.mat_rough("wax", 6.0, 0.06, rough=0.55, bump=0.05),
    "flame": A.mat_vc_glow(B, "flame", 6.0), "pane": mat_pane(strength=0.85 * ARGS["window"]),
    "halo": A.mat_halo(B, colour=(1.0, 0.6, 0.24), strength=0.38 * ARGS["lamps"], power=2.6),
}


def main():
    import bpy
    build_ground()
    build_outside()
    build_floor()
    build_wall()
    build_window()
    build_roof()
    build_stovepipe()
    build_beam()
    stone = build_cradle()
    build_shelves()
    flame = build_desk()
    build_hearth()
    build_cot()
    build_front()
    for (mat, piece), m in MBS.items():
        ob = m.build(f"{mat}_{piece}", MATS[mat], pass_index=piece, shadow=mat not in ("halo", "flame", "pane"))
        if mat == "halo" and ob is not None:
            ob.visible_diffuse = ob.visible_glossy = ob.visible_transmission = ob.visible_volume_scatter = False
    bpy.context.view_layer.pass_alpha_threshold = 0.5
    build_shell()
    # leaves overhead outside, unseen: the yard lies in their shade but for a few pools (sunlit, it was the brightest thing in
    # the picture); none over the line of the sun through the doorway
    rng = np.random.default_rng(909)
    cmb = B.MB()
    for _ in range(230):
        gx, gn = rng.uniform(-3400, 3400), rng.uniform(-4800, 2600)
        h = rng.uniform(1600, 2600)
        if abs(gx - 150) < 220 and -RF - 250 < gn < 320:          # its shadow would fall in the door's shaft
            continue
        ctr = np.array([gx, gn + ZC, 0.0]) - SUN * (h / -SUN[2])
        ctr[2] = h
        s2 = rng.uniform(220, 420)
        B.leaf_cloud(cmb, rng, ctr, (s2 * 1.25, s2 * 1.25, s2 * 0.5), int(rng.uniform(26, 44)), rng.uniform(190, 280), A.LEAF, droop=0.1)
    # (the follow-up: a second layer over the whole yard but the door's line: the yard and the wood are in the evening's
    # shade, and the one shaft of late sun is the door's)
    for gx in np.arange(-3300, 3301, 330.0):
        for gn in np.arange(-3300, 900, 330.0):
            x, n = gx + rng.uniform(-100, 100), gn + rng.uniform(-100, 100)
            if (abs(x - 150) < 620 and -RF - 900 < n < 420) or (abs(x - 650) < 480 and -1100 < n < 100) or rng.uniform() < 0.12:
                continue
            h = rng.uniform(1700, 2500)
            ctr = np.array([x, n + ZC, 0.0]) - SUN * (h / -SUN[2])
            ctr[2] = h
            s2 = rng.uniform(300, 430)
            B.leaf_cloud(cmb, rng, ctr, (s2 * 1.25, s2 * 1.25, s2 * 0.5), int(rng.uniform(34, 50)), rng.uniform(210, 290), A.LEAF, droop=0.1)
    cmb.build("canopy", MATS["gobo"], camera=False)
    # the hat's brim over the door and the yard's near side (the lane's hat: its brim reaches well past the porch), unseen:
    # the sky does not light the paving at the door, and the low sun still comes in under it
    bm = B.MB()
    B.lathe(bm, [(RF + 60, WH - 10), (RF + 470, WH - 40)], tuple(CENTRE), hexc("#1a1412"), segs=40,
            arc=(math.radians(-175.0), math.radians(-5.0)))
    # ... and two unseen screens behind the house, either side of the dusk's beam: the low sun does not reach the wood at the
    # back (a trunk in the top corner, sunlit, was the picture's strongest orange)
    for (x0_, x1_) in ((-5000.0, -750.0), (450.0, 5000.0)):
        bm.add(Wa([(x0_, 1350.0, -200.0), (x1_, 1350.0, -200.0), (x1_, 1350.0, 7000.0), (x0_, 1350.0, 7000.0)]), hexc("#1a1412"), quads=[(0, 1, 2, 3)])
    for (x0_, x1_) in ((-5000.0, -950.0), (760.0, 5000.0)):           # ... nor the trunks out at the sides
        bm.add(Wa([(x0_, -1700.0, 300.0), (x1_, -1700.0, 300.0), (x1_, -1700.0, 7000.0), (x0_, -1700.0, 7000.0)]), hexc("#1a1412"), quads=[(0, 1, 2, 3)])
    bm.build("brim", MATS["stone"], camera=False)
    # light. (The follow-up: the room was an even warm peach, the sun at the door its strongest light. Now it is the
    # hour after: the room is dim and blue, and three lights tell the story. The DUSK comes in at the round window in
    # one cool beam (a far spot a little west of north, 29 degrees up, no wider than the window), lays the window's round and its
    # cross on the floor before the cradle, and the empty cradle's shadow, fingers and all, reaches down the room toward
    # the door. The CANDLE on the desk is the only lamp lit: a small warm pool on the maps and the wall. The last of the
    # SUN, low and orange, lies in at the door and through the south-east window onto the cot. Nothing lights the roof.)
    S.sun(direction=tuple(SUN), energy=2.6 * ARGS["sun"], colour=(1.0, 0.7, 0.44), sky="#3c5a9c", sky_strength=2.2)
    S.area("Fill", tuple(Wp(0, -330, 1450)), 500.0, colour=(0.3, 0.5, 1.0), power=55.0 * ARGS["fill"],
           aim=tuple(np.subtract(Wp(0, 250, 0), Wp(0, -330, 1450))))
    wc = Wp(0, RF, WIN_H)
    dist = 7000.0
    sd_ = bpy.data.lights.new("Dusk", "SPOT")
    sd_.energy, sd_.color = 300000.0 * ARGS["window"], (0.45, 0.62, 1.0)
    sd_.spot_size, sd_.spot_blend, sd_.shadow_soft_size = math.radians(2 * math.degrees(math.atan((WIN_R + 90) / dist))), 0.3, 0.6
    so_ = bpy.data.objects.new("Dusk", sd_)
    so_.location = tuple(float(v) * BB.SCALE for v in (wc - DUSK_DIR * dist))
    from mathutils import Vector
    so_.rotation_euler = Vector(tuple(-DUSK_DIR)).to_track_quat("Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(so_)
    gpos = Wp(0, RF - 70, WIN_H + 60)                           # the window's own soft glow on what stands before it
    S.area("DuskGlow", tuple(gpos), 300.0, colour=(0.6, 0.72, 1.0), power=150.0 * ARGS["window"],
           aim=tuple(np.subtract(Wp(0, 120, 560), gpos)))
    if LIT:
        S.point("Candle", tuple(flame + UP * 6), colour=(1.0, 0.58, 0.26), power=72.0, radius=0.1)
    for ob in bpy.data.objects:
        if ob.type == "LIGHT" and ob.data.type == "AREA":
            ob.visible_camera = False
    out = S.room.out
    lights = {"candle": {"at": [float(flame[0]), float(flame[1]), float(flame[2])], "reach": [150.0, 300.0],
                         "foot": [float(flame[0]), float(flame[1])]}}
    (out / "lights.json").write_text(json.dumps(lights, indent=1), encoding="utf-8")
    print("stone's seat:", stone.round(0), "flame:", np.asarray(flame).round(0))
    S.render()


main()

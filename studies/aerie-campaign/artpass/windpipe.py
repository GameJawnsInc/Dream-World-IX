"""HG_WINDPIPE (31707): the art pass for the Windpipe (P4), the campaign's first CAVE (camera 'cave': pitch 36, the roof
cut away).

    py studies/aerie-campaign/artpass/art.py render --room windpipe
    py studies/aerie-campaign/artpass/art.py finish --room windpipe <the options in the README's section>
    py studies/aerie-campaign/artpass/art.py shaft  --room windpipe        (the three shafts' layers: no render)

Run by Blender through art.py (and by ``art.py dry`` with no Blender). It builds the room on the blockout's Stage: the
same camera and the same plan (blockout/plans/windpipe.py: the chamber, the crack, the plank, the passages, the markers),
so the walkmesh, the doors and every marker stay where they are and only the picture changes. Writes
out/windpipe/render_<tag>.npz and out/windpipe/shafts.json.

Read first: brief/windpipe.md and ARTPASS.md (*Found on the Windpipe*).

THE GAME'S WINDOW (``art.py window``): the canvas is 384 wide, so every column is always shown; the rows are 224 of 448.
From the carving's look-at zone the window's top row is 27 and from the procession's 31: on the back wall that is 1,400
up, so THE FRIEZE IS UNDER 1,300 (the blockout's bird reached 1,500 and lost its wings). The hoist post is 720 tall, not
880: its top stood in front of the leading monk's cloak. (That was the blockout's floor. THE CRACK IS
NOW 1,160 ACROSS, on the owner's word, and the hoist stands east of the plank, 1,100 tall: its top is row 151, under the
bells.)

What the brief ranks, and where it is:
  1. THE FRIEZE (build_frieze): one dressed face along the back wall, CARVED AS A HEIGHT FIELD (a grid 5 apart; every
     figure a polygon stamped into it, so the relief is real and a shaft rakes it): five hooded monks with staffs walking
     east, cloak hems and hood tips blown FORWARD (the wind behind them), and before them the great bird, in profile to
     them (her beak to the west), wings spread wide and low, and under the wings nine bells hung from a beam, the middle
     one larger. The stone is darker in the cuts; lichen; worn.
  2. THE ROCK (build_walls, build_land): cave limestone in thin unequal beds with master joints (kit.cliff on
     kit.gale_strata), darker than the path's, damp at its feet; pale flowstone down the north-west wall, drip-stone
     under the brow over the procession. The walls nearer the camera are cut away low: their sawn tops are dark.
  3. THE CRACK (build_crack): sharp lips (the floor's edge is the face's own line), its north wall dropping in beds
     into the dark, lit from below, cold lavender; grit and small feathers rising along it east of the plank.
  4. THE PLANK AND THE LEVER (build_plank; front pieces 12 and 11): two iron-bound timbers, one newer, worn pale down
     the middle, a strap hinge at the near lip; the pale rope from the ring over the sheave on the hoist post to the
     lever in its socket stone; the blue rag on the lever's handle.
  5. THE NEAR FLOOR (floor_colour): wind-laid grit in ripples that all run round the far mouth, a drift-tail behind
     every stone pointing at the far mouth, a cracked offering bowl; the empty sooted lamp niches (build_niches).
  6. THE FAR MOUTH (build_mouth, front piece 10): squared jambs with a worn hooded figure on each, a rough rock arch;
     beyond, washed out, the path's pale ledge, the Mist and the pale shape of a pinnacle.
  7. THE FEATHERS (build_feathers): kit.feather, large and flat before the far mouth, one broken across; small ones
     on the floor, in the shafts and over the crack.

THE LIGHT. No lamps. The cave is a shell the light cannot leak into (build_shell): a lid 1,700 up with THREE SLOTS in it
and a box round everything. The campaign's one sun (its compass direction as everywhere, raised the 10 degrees a room
may: 61 up) comes through the slots and nowhere else, and lands on the bird, on the plank and on the lever; the three
slots are parallel fissures (their long side square to the light's run, which is 11 degrees off the plank's own line).
What the sun lands on is in the plate; THE GLOW IN THE AIR IS THREE LAYERS (kit.shaft_spec -> out/windpipe/shafts.json
-> ``art.py shaft``). The far mouth is daylight (a light the opening's size at the passage's outer end, and what lies
beyond it shines by itself); the way in gets a breath of the cleft's cool shade; the crack glows from below. The room's
own level is one wide cool cone from under the lid and a weak light from the missing front.

Options, for tests: ``--fill`` scales the room's own two lights (``--top``, ``--front`` each alone), ``--mouth`` the far
mouth's daylight, ``--entry`` the way in's, ``--crack`` the glow from below, ``--sun`` the sun (1 = the outdoor rooms'
5.8), ``--out`` how bright the view beyond the far mouth is, ``--flat 1`` puts every front piece in the plate (to
prove the audit can fail).

THE STRONGER PASS (README, *The Windpipe*): ``--slab`` square slabs on every face, ``--lip`` the land under the floor's
edge, ``--slots`` the lid cut along the slots, ``--ring`` squared ring stones, ``--beyond`` the Mist low and a pinnacle
in the far mouth (``--pal``, ``--pla``, ``--ptop``, ``--plo``, ``--pr``), ``--drip`` uneven drip-stone, ``--flow`` the
flowstone in rills; each 0 gives the fourth pass's back. ``--entry_v``, ``--side_v``, ``--side_r`` darken and flatten
the way in's wall and the two side walls.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "blockout"))
import hm  # noqa: E402

RM = hm.use_our_rooms()            # our rooms.py is ``rooms``; the village's blockout folder is importable
import bl_block as BB  # noqa: E402  -- the Stage: this room's camera, plan raster and render

sys.path.insert(0, str(HERE))
import kit as K  # noqa: E402
import weather  # noqa: E402
import ringstones  # noqa: E402  -- the arch's ring, the Roost's too

A, B = K.A, K.B
PL = BB.PL
hexc, pick = B.hexc, B.pick
UP = K.UP
sm = K.smooth

ARGS = {"sawn": 0.13, "cool": 0.55, "fill": 0.8, "top": 1.0, "front": 1.0, "bounce": 1.0, "mouth": 1.0, "entry": 1.0, "crack": 1.0, "sun": 1.0, "out": 1.0, "flat": 0.0,
        "sun_r": 0.88, "sun_g": 0.92, "vapour": 0.04, "vbank": 800.0, "vgap": 0.5,
        "vthin": 1.0, "vstep": 50.0, "vlong": 1.7,
        # the stronger pass (each 0 gives the fourth pass's back): square slabs, the land under the floor's edge, slots cut
        # clean, squared ring stones, a pinnacle seen through the far mouth, short dark drip-stone, the way in's wall dark
        "slab": 1.0, "lip": 1.0, "slots": 1.0, "ring": 1.0, "beyond": 1.0, "drip": 1.0, "flow": 1.0, "entry_v": 0.34, "side_v": 0.5, "side_r": 0.5,
        "pal": 7500.0, "pla": -280.0, "ptop": -2250.0, "plo": -3000.0, "pr": 200.0}
_argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for _i in range(0, len(_argv) - 1, 2):
    if _argv[_i].lstrip("-") in ARGS:
        ARGS[_argv[_i].lstrip("-")] = float(_argv[_i + 1])

S = BB.Stage("windpipe")
PLN = S.room.plan()                 # the plan module: the shapes the walkmesh was cut from
PIECE = {name: pid for pid, (name, _foot) in S.plan.pieces.items()}       # arch 10, lever 11, hoist 12
CX, CH, CZ = np.asarray(S.cam["ff9"]["pos"], float)
MASK, DIST = S.npz["mask"], S.npz["dist"]
X0, Z0, CELL = float(S.npz["x0"]), float(S.npz["z0"]), float(S.npz["cell"])
MH, MW = MASK.shape
LOOPS = [np.asarray(l, float) for l in S.npz["loops"]]
MD, MR = np.asarray(PLN.MOUTH_D, float), np.asarray(PLN.MOUTH_R, float)   # the far passage's run and its right hand
AX, AN = PLN.ARCH
HW = float(PLN.MOUTH_HW)
CHW = float(PLN.CRACK_HW)
CHAMBER = np.asarray(PLN.CHAMBER, float)
LID = 1400.0                        # the roof the camera never sees: the slots are in it
WALL_TOP = 1400.0                   # THE ROOF IS SAWN AWAY AT THE LID: the faces end there and the rock behind them is a dark cut
#                                     (row 0 is 1,650 up the back wall: the cut is the picture's top 27 rows there). Taller, the walls
#                                     stood up into the open sun over the lid, and the west wall stood in the lever's beam
MOUTH_PT = np.array([950.0, 900.0])  # where the far passage leaves the chamber: the wind runs to it
SUN_LIFT = 10.0
_el = math.atan2(-K.SUN[2], math.hypot(K.SUN[0], K.SUN[1])) + math.radians(SUN_LIFT)
SUN_DIR = np.array([float(K.WIND[0] * math.cos(_el)), float(K.WIND[1] * math.cos(_el)), -math.sin(_el)])     # the way the sunlight travels
RUN = np.array([K.WIND[0], K.WIND[1]], float)                # the light's run in plan
ACROSS = np.array([-RUN[1], RUN[0]])                         # square to it: a slot's long side
MBS = {}

# the frieze: the dressed face's ends (east), its heights, the bird's middle
F_U0, F_U1 = -1015.0, 742.0
F_TOP = 1345.0
BIRD_U = 230.0
MONKS = [(-935.0, 0.97, True), (-823.0, 1.03, False), (-711.0, 0.95, True), (-599.0, 1.0, False), (-487.0, 1.02, True)]
POST_TOP = 960.0
P_TOP = 14.0                        # the plank's top over the floor

# what the sun lands on: (the spot (x, n, up), the slot's half length along ACROSS, its half width along RUN)
LEAN = K.unit(np.array([-0.28, -0.96]))        # the lever is hauled over this way (away from the hoist and up the light), 205 at its top
_LV = np.asarray(PLN.LEVER, float)
SHAFTS = {
    "shaft_bird": ((BIRD_U + 20.0, 1262.0, 860.0), 90.0, 80.0),
    "shaft_plank": ((float(PLN.PLANK_C[0]), float(PLN.PLANK_C[1]), 0.0), 150.0, 100.0),
    # the lever's: between the socket stone and where the handle's top would land, so the whole lever stands in it
    "shaft_lever": ((float(_LV[0] + RUN[0] * 108.0 - ACROSS[0] * 106.0), float(_LV[1] + RUN[1] * 108.0 - ACROSS[1] * 106.0), 0.0), 150.0, 120.0),
}
SHAFT_GAIN = {"shaft_bird": 0.085, "shaft_plank": 0.04, "shaft_lever": 0.03}      # (a wide beam is a long sight line through lit air)
SHAFT_FOOT = {"shaft_bird": (BIRD_U, 1150.0), "shaft_plank": (-100.0, -640.0), "shaft_lever": (300.0, -1340.0)}


def mb(mat, piece=0):
    return MBS.setdefault((mat, 0 if ARGS["flat"] > 0 else piece), B.MB())


def rs(k):
    """A random stream of its own for each thing: changing one leaves the others where they were."""
    return np.random.default_rng(317070 + k)


def dk(colours, f):
    """A list of hex colours, each scaled by ``f`` (for the builders that take hex strings)."""
    out = []
    for c in colours:
        v = np.clip(hexc(c) * f, 0, 1) ** (1 / 2.2)
        out.append("#%02x%02x%02x" % tuple(int(round(float(x) * 255)) for x in v))
    return out


CAVE_ROCK = dk(K.LIME_BEDS, 0.62)       # the same limestone, out of the sun and damp
SAWN = hexc("#38363c")


def crack_d(x, n):
    return K.path_dist(x, n, PLN.CRACK_PATH)


def along(x, n):
    """How far past the arch's line (x, n) lies, along the far passage (> 0: beyond the arch)."""
    return (np.asarray(x, float) - AX) * MD[0] + (np.asarray(n, float) - AN) * MD[1]


def lateral(x, n):
    return (np.asarray(x, float) - AX) * MR[0] + (np.asarray(n, float) - AN) * MR[1]


def in_chamber(x, n, grow=0.0):
    return K._poly_sd(x, n, CHAMBER)[0] > -grow


def flow(x, n):
    """The wind's run on the floor at (x, n): to the far mouth (unit vectors, (..., 2))."""
    v = np.stack([MOUTH_PT[0] - np.asarray(x, float), MOUTH_PT[1] - np.asarray(n, float)], -1)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-6)


# --------------------------------------------------------------------------- the cut-away (the blockout's)
_GX, _GN = np.meshgrid(X0 + (np.arange(MW) + 0.5) * CELL, Z0 + (np.arange(MH) + 0.5) * CELL)
SEEN = MASK | PL._inside_poly(_GX, _GN, PLN.CHAMBER)
del _GX, _GN


def _cell(a, x, n):
    i = np.clip(((np.asarray(n, float) - Z0) / CELL).astype(int), 0, MH - 1)
    j = np.clip(((np.asarray(x, float) - X0) / CELL).astype(int), 0, MW - 1)
    return a[i, j]


def cutaway(x, n):
    """The highest the rock at (x, n) may stand without hiding any floor behind it from the camera."""
    x, n = np.asarray(x, float), np.asarray(n, float)
    vx, vz = x - CX, n - CZ
    dp = np.hypot(vx, vz)
    ux, uz = vx / np.maximum(dp, 1e-6), vz / np.maximum(dp, 1e-6)
    first = np.full(np.shape(x), np.inf)
    for s in np.arange(20.0, 3400.0, 25.0):
        hit = _cell(SEEN, x + ux * s, n + uz * s) & ~np.isfinite(first)
        first = np.where(hit, s, first)
    with np.errstate(invalid="ignore"):
        allowed = CH * first / np.maximum(dp + first, 1.0)
    return np.where(np.isfinite(first), allowed * 0.82 - 30.0, np.inf)


def cap(x, n):
    """How high the rock stands at (x, n): the walls step down toward the camera, and hide no floor."""
    x, n = np.asarray(x, float), np.asarray(n, float)
    front = np.interp(n, [-3100.0, -2200.0, -1500.0, -700.0, 200.0], [220.0, 420.0, 900.0, 1900.0, WALL_TOP])
    return np.clip(np.minimum(cutaway(x, n), front), 0.0, WALL_TOP)


# --------------------------------------------------------------------------- the lines the faces stand on
def _zf():
    """The dressed face's plan line: the floor's back edge, its two corners eased, 50 into the rock. -> north(east)."""
    xs = np.arange(-1300.0, 1100.0, 10.0)
    z = np.interp(xs, [-900.0, -350.0, 250.0, 800.0], [1080.0, 1220.0, 1230.0, 1150.0])
    z = np.where(xs < -900.0, 1080.0 + (xs + 900.0) * 0.2545, z)
    z = np.where(xs > 800.0, 1150.0 + (xs - 800.0) * -0.1455, z)
    k = np.exp(-0.5 * (np.arange(-18, 19) / 6.0) ** 2)
    zs = np.convolve(np.pad(z, 18, mode="edge"), k / k.sum(), mode="valid")
    return xs, zs + 50.0


_FX, _FZ = _zf()


def face_n(u):
    return np.interp(u, _FX, _FZ)


def face_out(u):
    """The way the dressed face looks at east ``u`` (plan unit vectors, into the room)."""
    u = np.asarray(u, float)
    dz = (face_n(u + 5.0) - face_n(u - 5.0)) / 10.0
    t = np.stack([np.ones_like(dz), dz], -1)
    t = t / np.linalg.norm(t, axis=-1, keepdims=True)
    return np.stack([t[..., 1], -t[..., 0]], -1)


# counter-clockwise round the room, the room on the line's left; the cut-away walls nearer the camera have none
NW_WALL = [(F_U0 - 2.0, float(face_n(F_U0)) - 16.0), (-1130.0, 925.0), (-1270.0, 735.0)]
W_WALL = [(-1392.0, -470.0), (-1300.0, -700.0), (-1238.0, -905.0)]
# (the scale pass: this line went in and out by 118 round two niches that are gone; its low sawn top crossed itself in the
# hollows and showed the dark behind it: torn sheets and holes in the picture's bottom-left corner)
ENTRY_W = [(-716.0, -1560.0), (-722.0, -1660.0), (-742.0, -1800.0), (-728.0, -1960.0), (-744.0, -2120.0), (-732.0, -2300.0), (-736.0, -2470.0)]
E_WALL = [(1340.0, 245.0), (1287.0, 662.0), (1262.0, 900.0), (1362.0, 1080.0), (1424.0, 1200.0), (1444.0, 1350.0)]
COR_W = [(F_U1 - 3.0, float(face_n(F_U1)) - 46.0), (700.0, 1372.0), (690.0, 1470.0)]
SKINS = [NW_WALL, W_WALL, ENTRY_W, E_WALL, COR_W, [(F_U0, float(face_n(F_U0))), (-350.0, 1270.0), (250.0, 1280.0), (F_U1, float(face_n(F_U1)))]]


def skin(x, n):
    """1 where a face stands in front of the land (the land starts further back there), 0 where the land is cut away."""
    d = np.full(np.shape(x), 1e9)
    for line in SKINS:
        d = np.minimum(d, K.path_dist(x, n, np.asarray(line, float)))
    return sm(np.clip(1.0 - (d - 260.0) / 160.0, 0, 1))


BED = dict(band=(55.0, 250.0), out=(-22.0, 30.0), joint=(500.0, 1800.0), unjointed=1.0, joint_depth=10.0, joint_width=9.0, soft=0.3, flutes=0.35,
           flute_depth=18.0, cracks=0.8, crack_depth=34.0, crack_step=14.0, proud=0.08, proud_out=(10.0, 24.0), sheer=0.4, rain=1.0, tones=0.12)
FACES = {}
SLAB = ARGS["slab"] > 0
FINE = 9.0 if SLAB else 18.0          # (thin beds want a fine mesh: at 18 a square parting is not drawn)


def slabs(st, notch=12.0, cut=34.0, bevel=5.0, rough=9.0):
    """SQUARE SLABS (the stronger pass; the Roost's ``SlabBeds.offset``, copied, not imported). The village's profile
    makes every thin bed a rounded roll: the crack's north wall, the side walls and the arch's face were stacks of
    lilac pillows in the game. This takes that profile out whole and gives each bed a square face with a narrow dark
    parting ``notch`` high and ``cut`` deep at its foot, a small ``bevel`` at its top, less ``rough``; a proud bed keeps
    its proud with a square top. The same beds, joints, proud beds, flutes and cracks at the same heights (nothing more
    is drawn from any stream), so nothing else moves. ``--slab 0`` gives the rolls back."""
    if not SLAB:
        return st
    base = type(st)

    class Slabs(base):
        def offset(self, X, H):
            X, H = np.broadcast_arrays(np.asarray(X, float), np.asarray(H, float))
            o = K.GaleStrata.offset(self, X, H)
            k, p = self.bed(X, H)
            fb = B.fbm
            ledge = np.maximum(self.ledge_floor + 0.9 * fb(X / 420.0 + self.seed, k * 3.1, 2, 13), 0)
            o = o + np.where(self.soft[k], 80.0, 42.0) * ledge * (1 - sm(p / 0.24))
            o = o + 18.0 * sm((p - 0.82) / 0.18)
            o = o - 26.0 * (1.0 - self.sheer) * (0.5 - p)
            sw = fb(X / 110.0 + self.seed, H / 110.0, 4, 77) - 0.5
            o = o - 30.0 * sw + rough * sw
            if self.proud.any():
                pr = self.proud[k] * self._there(X, k) * sm(p / 0.07)
                o = o + pr * 0.45 * (sm((p - 0.6) / 0.4) - sm((p - 0.9) / 0.1))
            th = (self.beds[k + 1] - self.beds[k])
            return o - cut * (1 - sm(p * th / notch)) - bevel * sm((p - 0.9) / 0.1)
    st.__class__ = Slabs
    return st


def smooth_top(top, keep_under=True):
    """A face's top along its own line, eased (a running minimum over 9 points, then a blur): ``cap`` comes from a ray
    march and steps along a wall, and a face's top edge is drawn in rows, so a top that climbs in steps is a saw. Never
    higher than ``top`` (no floor is hidden that was not)."""
    def f(x, n):
        v = np.asarray(top(x, n), float)
        if v.ndim == 0 or v.size < 12:
            return v
        p = np.pad(v, 4, mode="edge")
        mn = np.min(np.stack([p[i:i + len(v)] for i in range(9)]), 0)
        k = np.exp(-0.5 * (np.arange(-8, 9) / 3.0) ** 2)
        bl = np.convolve(np.pad(mn, 8, mode="edge"), k / k.sum(), mode="valid")
        return np.minimum(v, bl) if keep_under else bl
    return f


def length_of(line):
    p = np.asarray(line, float)
    return float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum())


def shelf(face, top, back=250.0, colour=None):
    """A face's sawn top, running back from its top edge to the land behind it: where a wall is cut away low the camera
    looks down on it."""
    P, Nn = face.line, face.nrm
    tp = np.asarray(top(P[:, 0], P[:, 1]), float)
    ks = np.arange(0, len(P), 2)
    edge = np.array([face.at(float(face.s[k]), float(tp[k]) - 1.0)[0] for k in ks])
    inner = edge.copy()
    inner[:, :2] -= Nn[ks] * back
    c = SAWN * (0.85 + 0.3 * B.fbm(edge[:, 0] / 300.0, edge[:, 1] / 300.0, 2, 11))[:, None] if colour is None else colour
    K.quad_grid(mb("dark"), np.stack([edge, inner], 0), np.stack([c, c], 0), flip=True)
    K.quad_grid(mb("dark"), np.stack([edge, inner], 0), np.stack([c, c], 0))


def rim(face, top, back=330.0, rows=9):
    """(The scale pass) A low wall's sawn top, ONE SHEET from the face's top edge back to where the land stands at its own
    height: ``shelf`` ran back level, square to a line that turned, so it crossed itself and stood over or under the land
    behind it by up to 90 (torn edges, and holes between)."""
    P, Nn = face.line, face.nrm
    tp = np.asarray(top(P[:, 0], P[:, 1]), float)
    ks = np.unique(np.concatenate([np.arange(0, len(P), 2), [len(P) - 1]]))
    edge = np.array([face.at(float(face.s[k]), float(tp[k]) - 1.0)[0] for k in ks])
    nn = np.stack([np.convolve(np.pad(Nn[ks][:, i], 6, mode="edge"), np.ones(13) / 13.0, mode="valid") for i in range(2)], -1)
    nn /= np.linalg.norm(nn, axis=1, keepdims=True)
    V = np.zeros((rows, len(ks), 3))
    for i, t in enumerate(np.linspace(0, 1, rows)):
        V[i, :, :2] = edge[:, :2] - nn * back * t
        far = land_top(V[i, :, 0], V[i, :, 1]) + 3.0
        V[i, :, 2] = edge[:, 2] * (1 - sm(t)) + far * sm(t) + 14.0 * math.sin(math.pi * t) * (B.fbm(V[i, :, 0] / 90.0, V[i, :, 1] / 90.0, 2, 31) - 0.5)
    C = land_colour(V[..., 0], V[..., 1], V[..., 2])
    K.quad_grid(mb("dark"), V, C)
    K.quad_grid(mb("dark"), V, C, flip=True)


def build_walls():
    def wall(name, k, line, side="left", top=None, foot=-12.0, piece=0, keep=None, value=0.66, bed=None, **kw):
        tp = top or (lambda x, n: cap(x, n))
        st = slabs(K.gale_strata(rs(k), WALL_TOP + 40.0, length_of(line) + 200.0, z0=foot, **(bed or BED)))
        opt = dict(batter=0.05, relief=28.0, facets=(380.0, 1000.0), corner=26.0, lichen=0.12, streaks=0.8, step=FINE)
        opt.update(kw)
        f = K.cliff(mb, rs(k + 40), line, foot, tp, side=side, st=st, value=value, keep=keep, piece=piece, **opt)
        FACES[name] = f
        return f
    # (the stronger pass) the side walls a step darker: in the game they were the palest rock in the picture, crumpled
    # paper either side of the frieze and the far mouth, which the brief wants the brightest things
    side = ARGS["side_v"] if SLAB else 1.0
    sr = ARGS["side_r"] if SLAB else 1.0                        # (and flatter: seen along them, their big planes were boards)
    # the north-west wall in THICK beds cut by master joints: seen nearly square-on under the light from above, its thin
    # beds were a shelf of pale boards (the README's "reads as slabs")
    thick = dict(BED, band=(170.0, 480.0), cracks=2.0, unjointed=0.7) if SLAB else None
    wall("nw", 1, NW_WALL, relief=30.0 * sr, value=0.66 * side, bed=thick)
    # the two walls whose tops climb toward the camera's cut-away: on a finer mesh, their tops eased (a climbing top
    # drawn in rows 18 high was a saw)
    climb = 6.0 if SLAB else 18.0
    wtop = smooth_top(cap) if SLAB else cap
    w = wall("w", 2, W_WALL, top=wtop, relief=18.0, facets=(200.0, 500.0), corner=14.0, step=climb)
    shelf(w, wtop)
    # the way in's wall a little under the cut-away. (The scale pass: its top a line through the lowest the cut-away
    # allows every 130 along it, rising from nothing at its north end: taken point by point it was a torn edge)
    kn = np.arange(-2600.0, -1400.0, 130.0)
    wx = np.interp(kn, *np.array(sorted((q[1], q[0]) for q in ENTRY_W)).T)
    lows = np.array([0.8 * float(np.min(cap(wx[k] + np.zeros(9), kn[k] + np.linspace(-130.0, 130.0, 9)))) for k in range(len(kn))])
    low = lambda x, n: np.interp(np.asarray(n, float), kn, lows) * (0.1 + 0.9 * sm((-1560.0 - np.asarray(n, float)) / 260.0))
    # (the stronger pass) the way in's wall dark: seen from above in the game its lit face was a heap of pale crumpled
    # stone in the bottom-left corner
    e = wall("entry", 3, ENTRY_W, top=low, relief=10.0, facets=(200.0, 500.0), corner=10.0, batter=0.04, step=climb, pin_top=60.0,
             value=ARGS["entry_v"] if SLAB else 0.66)
    rim(e, low)
    wall("east", 5, E_WALL, relief=26.0 * sr, value=0.66 * side)
    wall("cor_w", 6, COR_W, side="right", relief=10.0, corner=10.0)
    # the brow over the dressed face: the cave's own rock, standing 36 out over it (its foot hides the face's top edge)
    us = np.linspace(F_U1 + 30.0, F_U0 - 30.0, 60)
    o = face_out(us)
    brow = [(float(u + oo[0] * 36.0), float(face_n(u) + oo[1] * 36.0)) for u, oo in zip(us, o)]
    wall("brow", 7, brow, foot=F_TOP - 12.0, batter=0.0, relief=22.0, corner=20.0)
    # drip-stone under the brow, over the procession (not over the bird: her head is 110 under it)
    # (the stronger pass) shorter, stouter and the rock's own grey: white and tapering, in a row, they read in the game
    # as a row of teeth or icicles over the monks
    drip = ARGS["drip"] > 0
    calc = dk(["#b9b4a8", "#aaa59a", "#c4bfb2"], 0.45 if drip else 0.8)
    r = rs(20)
    # (and unequal: two dropped, the rest from a stub to a long one, so they are a cluster, not a row of teeth; the two
    # dropped are still drawn, and thrown away, so the stream lands where it did)
    grow = (1.15, 0.4, 0.8, 0.0, 1.0, 0.3, 0.0, 0.6) if drip else (1.0,) * 8
    for u, gr in zip((-930.0, -872.0, -790.0, -742.0, -655.0, -560.0, -430.0, -388.0), grow):
        oo = face_out(np.array([u]))[0]
        ln = float(r.uniform(90.0, 250.0))
        ln, wd = (ln * 0.55 * max(gr, 0.3), ln * 0.12 * max(gr, 0.3) + 22.0) if drip else (ln, ln * 0.12 + 10.0)
        tmp = B.MB()                                                 # (the 'rock' material reads uv as "gone into the Mist": a lathe's own uv glows)
        A.dripstone(B, lambda _m, _p=0: tmp, r, (u + oo[0] * 52.0 + r.uniform(-12, 12), float(face_n(u)) + oo[1] * 52.0, F_TOP + 6.0), ln, wd,
                    down=True, colours=CAVE_ROCK, calcite=calc)
        if gr <= 0:
            continue
        mb("rock").add(np.concatenate(tmp.V), np.concatenate(tmp.C), tris=np.concatenate(tmp.T) if tmp.T else None,
                       quads=np.concatenate(tmp.Q) if tmp.Q else None, smooth=True)


def build_flowstone():
    """Pale flowstone down the north-west wall: a tongue of calcite in ripples, wider downward, ending in a skirt."""
    f = FACES["nw"]
    r = rs(21)
    for (s0, top, bot, w0, w1) in ((330.0, 1380.0, 30.0, 60.0, 120.0), (395.0, 1000.0, 330.0, 26.0, 46.0)):
        hs = np.linspace(top, bot, 40)
        ws = np.linspace(-1.0, 1.0, 13)
        V = np.zeros((len(hs), len(ws), 3))
        C = np.zeros((len(hs), len(ws), 3))
        for i, h in enumerate(hs):
            t = i / (len(hs) - 1.0)
            half = w0 + (w1 - w0) * t ** 1.3
            for j, wv in enumerate(ws):
                ss = s0 + wv * half + 16.0 * math.sin(h / 170.0)
                if ARGS["flow"] > 0:
                    # (the stronger pass) IN RILLS DOWN IT, NOT RIPPLES ACROSS: ripples 145 apart up a tongue seen from
                    # this far read in the game as a stack of pale slabs; flowstone runs down in rounded rills, and a
                    # tone under the old so it is a pale tongue on the wall, not the brightest stone there
                    rill = math.cos(wv * math.pi * 2.5 + 0.6 * math.sin(h / 260.0))
                    bulge = (1 - wv * wv) * (16.0 + 26.0 * t) * (0.86 + 0.14 * math.sin(h / 140.0)) + 7.0 * rill * (1 - wv * wv) + 3.0
                    V[i, j] = f.at(ss, h, out=bulge)[0]
                    C[i, j] = hexc("#b9b5a9") * (0.52 + 0.16 * (1 - wv * wv) + 0.05 * rill) * (0.92 + 0.08 * r.uniform())
                    continue
                bulge = (1 - wv * wv) * (16.0 + 26.0 * t) * (0.8 + 0.4 * math.sin(h / 23.0 + 2 * wv)) + 3.0
                V[i, j] = f.at(ss, h, out=bulge)[0]
                C[i, j] = hexc("#b9b5a9") * (0.62 + 0.2 * (1 - wv * wv) + 0.08 * math.sin(h / 23.0 + 2 * wv)) * (0.9 + 0.1 * r.uniform())
        K.quad_grid(mb("rock"), V, C)


# --------------------------------------------------------------------------- the crack
def _lip(sign):
    """A lip of the crack in plan: the plan's centre line moved ``sign`` x (its half width less 2 to 22, ragged)."""
    p = np.asarray(PLN.CRACK_PATH, float)
    seg = np.linalg.norm(np.diff(p, axis=0), axis=1)
    arc = np.concatenate([[0.0], np.cumsum(seg)])
    t = np.arange(0.0, arc[-1], 20.0)
    q = np.stack([np.interp(t, arc, p[:, 0]), np.interp(t, arc, p[:, 1])], -1)
    T = np.gradient(q, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    left = np.stack([-T[:, 1], T[:, 0]], -1)
    off = CHW - 12.0 + 6.0 * np.sin(t / 47.0 + sign) + 4.0 * np.sin(t / 19.0 + 2.0 * sign)
    return q + left * (sign * off)[:, None]


def build_crack():
    """The crack's north wall (the one the camera sees): hanging from the floor's lip across the chamber, and on through
    both walls as the split in the buttress. Returns the two lips' lines (the floors' edges)."""
    ln, ls = _lip(1.0), _lip(-1.0)

    def top(x, n):
        return np.where(in_chamber(x, n, 34.0), -1.0, np.minimum(cap(x, n), WALL_TOP))
    # (the stronger pass) in square slabs, on a mesh of 9: in the game its thin beds were rounded lilac rolls, the
    # largest thing in every frame
    st = slabs(K.gale_strata(rs(8), WALL_TOP + 1340.0, length_of(ln) + 200.0, z0=-1300.0, **dict(BED, proud=0.3, proud_out=(18.0, 46.0), flutes=0.15)))
    tmp = B.MB()
    f = K.cliff(lambda _m, _p=0: tmp, rs(48), [tuple(p) for p in ln], -1300.0, top, side="right", hang=True, st=st, batter=0.05, relief=20.0,
                facets=(200.0, 520.0), corner=20.0, lichen=0.0, streaks=0.4, value=0.6, pin=80.0, shade=(-30.0, -900.0, 0.7), step=FINE)
    FACES["crack"] = f
    # INTO THE DARK: under the lip the rock keeps its beds for a man's height and is blue-black by 700 down (the camera sees 800
    # of it over the near lip); in the split through the walls it is gone a few steps in
    V = np.concatenate(tmp.V).astype(float)
    C = np.concatenate(tmp.C).astype(float)
    inside = in_chamber(V[:, 0], V[:, 1], 34.0)
    deep = np.clip(1.0 + (V[:, 2] + 14.0) / 600.0, 0.02, 1.0) ** 2.0
    gone = np.clip(1.0 - (-K._poly_sd(V[:, 0], V[:, 1], CHAMBER)[0] - 30.0) / 320.0, 0.04, 1.0) ** 1.5
    C = C * np.where(inside, deep, gone * np.clip(1.0 + (V[:, 2] + 20.0) / 720.0, 0.05, 1.0) ** 0.5)[:, None]
    mb("rock").add(V, C, quads=np.concatenate(tmp.Q), uv=np.concatenate(tmp.UV), smooth=True)
    # nothing shows under it: a dark sheet far down, wider than the picture
    # (the stronger pass: it stops short of the far mouth, where the Mist now lies lower than it; every sight line into
    # the crack ends on its north wall, which hangs to -1,300, well south of 1,300)
    nmax = 1300.0 if ARGS["beyond"] > 0 else 14000.0
    mb("dark").add([(-9000.0, -3400.0, -1600.0), (9000.0, -3400.0, -1600.0), (9000.0, nmax, -1600.0), (-9000.0, nmax, -1600.0)], hexc("#050507"),
                   quads=[(0, 1, 2, 3)])
    if ARGS["beyond"] > 0:                  # (and on beyond it, under the Mist and the pinnacle's foot: sight lines over the walls' tops end on it)
        mb("dark").add([(-9000.0, nmax, -3500.0), (9000.0, nmax, -3500.0), (9000.0, 30000.0, -3500.0), (-9000.0, 30000.0, -3500.0)], hexc("#050507"),
                       quads=[(0, 1, 2, 3)])
    # FAR DOWN, THE MIST: vapour against the wall's foot where the camera's lowest sight lines end, glowing a little by
    # itself (it is lit from outside the buttress). Vapour, in lumps and banks: never a level sheet (that is water)
    # (third polish pass) In BANKS with dark between, lower and dimmer: one unbroken band read in the game as a lilac
    # shelf the crack bottomed out on, not a glimmer far down
    # (fourth polish pass) In the game the dense lumps (each 0.8 opaque at its middle) read as soft pale STONES lying in
    # the crack: a bank is now many thin lumps ('mist_thin'), drawn out east-west and flat, overlapping, so no one lump
    # has an outline of its own (--vthin 0 --vstep 85 --vlong 1 gives the third pass's banks back)
    r = rs(24)
    cp = np.asarray(PLN.CRACK_PATH, float)
    pts = []
    for x in np.arange(-1500.0, 1500.0, ARGS["vstep"]):
        zc = float(np.interp(x, cp[:, 0], cp[:, 1]))
        jx, jn, jz = r.uniform(-30, 30), r.uniform(260.0, 600.0), r.uniform(-960.0, -690.0)
        bank = 0.5 + 0.5 * math.cos(2.0 * math.pi * (x + 140.0) / ARGS["vbank"])
        if bank < ARGS["vgap"]:
            continue
        pts.append((x + jx, zc + jn, jz - 160.0 * (1.0 - bank)))
    if ARGS["vthin"] > 0.5:
        K.mist_wisps(mb, r, pts, size=(120.0, 250.0), shape=(ARGS["vlong"], 0.75, 0.32), mat="mist_thin",
                     colour=hexc("#7f7fb4") * ARGS["vapour"] * ARGS["crack"])
    else:
        K.mist_wisps(mb, r, pts, size=(120.0, 250.0), colour=hexc("#7f7fb4") * ARGS["vapour"] * ARGS["crack"])
    return f.line, ls


def build_updraft():
    """What the wind carries up the crack east of the plank: grit along its north wall, small feathers turning."""
    r = rs(22)
    m = mb("cloth")
    cp = np.asarray(PLN.CRACK_PATH, float)
    for _ in range(70):
        x = float(r.uniform(380.0, 1000.0))
        zc = float(np.interp(x, cp[:, 0], cp[:, 1]))
        p = np.array([x, zc + r.uniform(400.0, 575.0), r.uniform(-520.0, 80.0)])
        sz = float(r.uniform(4.0, 9.0))
        a, b = K.unit(r.normal(0, 1, 3)) * sz, K.unit(r.normal(0, 1, 3)) * sz
        m.add([p - a, p + b, p + a, p - b], hexc("#c9c3b4") * r.uniform(0.5, 0.9), quads=[(0, 1, 2, 3)])
    for (x, dn, h, ln, yaw) in ((470.0, 420.0, -60.0, 120.0, 0.6), (640.0, 500.0, 40.0, 100.0, 2.4), (820.0, 380.0, -180.0, 130.0, 4.0), (930.0, 520.0, 60.0, 90.0, 1.2),
                                (560.0, 300.0, -300.0, 110.0, 5.1), (700.0, 200.0, -420.0, 120.0, 3.0)):
        zc = float(np.interp(x, cp[:, 0], cp[:, 1]))
        at = np.array([x, zc + dn, h])
        K.feather(mb, r, at, at + np.array([math.cos(yaw) * ln * 0.8, math.sin(yaw) * ln * 0.5, ln * 0.45]), width=0.3)


# --------------------------------------------------------------------------- the floor
WAY = PL.smooth_path([(-470, -2400), (-470, -1500), (-320, -1050), tuple(PLN.PLANK_A), tuple(PLN.PLANK_B), (560, 860), (950, 900), (1150, 1800)], 8)
BRANCHES = [PL.smooth_path(p, 6) for p in (
    [(-900.0, -500.0), (-960.0, -700.0), (-1060.0, -900.0), (-1040.0, -1100.0)], [(-560.0, -540.0), (-600.0, -740.0), (-540.0, -900.0)],
    [(620.0, -790.0), (680.0, -960.0), (640.0, -1140.0)], [(-620.0, 650.0), (-700.0, 800.0), (-660.0, 930.0)], [(480.0, 500.0), (540.0, 660.0), (500.0, 800.0)])]
# stones on the floor, each with a drift-tail behind it: (x, n, half size, high). Low: nobody is hidden by one
STONES = [(-760.0, -1180.0, 46.0, 20.0), (-180.0, -1240.0, 40.0, 18.0), (60.0, -1100.0, 52.0, 22.0), (760.0, -1110.0, 44.0, 18.0), (-1010.0, -700.0, 50.0, 22.0),
          (-560.0, -800.0, 36.0, 16.0), (560.0, -900.0, 34.0, 14.0), (-640.0, -1540.0, 36.0, 16.0), (-1000.0, 830.0, 44.0, 20.0), (-420.0, 780.0, 34.0, 14.0),
          (420.0, 660.0, 38.0, 16.0), (-560.0, -1930.0, 30.0, 14.0), (-150.0, 900.0, 30.0, 14.0)]
BOWL = (-900.0, -760.0)
TAILS = [(x, n, 5.5 * s, 0.9 * s) for (x, n, s, _h) in STONES] + [(BOWL[0], BOWL[1], 300.0, 52.0), (PLN.LEVER[0], PLN.LEVER[1], 430.0, 95.0),
                                                                    (PLN.HOIST[0], PLN.HOIST[1], 300.0, 70.0)]
GRIT = hexc("#b5ae9e")


def floor_colour(X, N):
    """-> (colour, how deep in a joint, how much grit lies there)."""
    way = K.path_dist(X, N, WAY)
    worn = 0.75 * sm(np.clip(1.25 - way / 130.0, 0, 1))
    c, g = K.limestone_floor(X, N, worn=worn, pale=0.12, joints=0.75, seed=17, turn=14.0)
    c = c * 0.6 * (0.88 + 0.24 * B.fbm(X / 210.0 + 5.0, N / 210.0, 3, 29))[..., None]
    # grit the wind has laid: ripples that run round the far mouth (square to the wind's run), in patches, thinner on the way
    rm = np.hypot(X - MOUTH_PT[0], N - MOUTH_PT[1])
    patch = np.clip(2.0 * B.fbm(X / 520.0 + 3.0, N / 520.0 + 8.0, 3, 19) - 0.62, 0, 1) * (1 - 0.7 * worn / 0.75)
    rip = sm(np.clip((np.sin(rm / 15.0 + 2.2 * B.fbm(X / 330.0, N / 330.0 + 2.0, 2, 7)) + 0.1) / 0.8, 0, 1)) * patch
    # drifts banked against the walls
    on = _cell(MASK, X, N)
    de = np.full(np.shape(X), 1e9)
    if on.any():
        pts = np.stack([X[on], N[on]], -1)
        de[on] = np.concatenate([PL._dist_to_loops(q, LOOPS) for q in np.array_split(pts, max(1, len(pts) // 2000))])
    dcr = crack_d(X, N)
    drift = np.where(on, np.clip(1 - (de - 30.0) / 130.0, 0, 1), 1.0) * np.clip((dcr - CHW - 60.0) / 80.0, 0, 1) * (0.5 + 0.7 * B.fbm(X / 160.0, N / 160.0 + 4.0, 2, 13))
    # a drift-tail behind every stone, pointing at the far mouth
    tail = np.zeros(np.shape(X))
    for (bx, bn, ln, wd) in TAILS:
        near = (np.abs(X - bx) < ln + 80.0) & (np.abs(N - bn) < ln + 80.0)
        if not near.any():
            continue
        fl = flow(np.array(bx), np.array(bn))
        a = (X[near] - bx) * fl[0] + (N[near] - bn) * fl[1]
        w = -(X[near] - bx) * fl[1] + (N[near] - bn) * fl[0]
        m = np.clip(a / ln, 0, 1)
        t = (a > 0) * (1 - m) ** 1.1 * np.exp(-(w / (wd * (0.35 + 0.65 * (1 - m)))) ** 2)
        tail[near] = np.maximum(tail[near], t)
    grit = np.clip(0.55 * rip + 0.7 * drift + 0.85 * tail, 0, 0.9)
    c = K.lerp(c, GRIT * 0.66, grit[..., None])
    hair = np.full(np.shape(X), np.inf)
    for br in BRANCHES:
        hair = np.minimum(hair, K.path_dist(X, N, br))
    c = c * (1 - 0.5 * np.clip(1 - (hair - 6.0) / 22.0, 0, 1))[..., None]
    # the crack's lips: worn pale, so the floor's edge reads in the dark
    c = c * (1 + 0.3 * np.exp(-((dcr - CHW - 22.0) / 20.0) ** 2))[..., None]
    return c, g, grit


def build_floor(lip_n, lip_s):
    def z(X, N):
        _c, g, grit = floor_colour(X, N)
        return -8.0 * g + 3.5 * grit + 5.0 * (B.fbm(X / 300.0, N / 300.0, 2, 3) - 0.5) - 2.0

    def colr(X, N):
        return floor_colour(X, N)[0]
    kn = (lip_n[:, 0] > -1700.0) & (lip_n[:, 0] < 1700.0)
    ks = (lip_s[:, 0] > -1700.0) & (lip_s[:, 0] < 1700.0)
    north = [tuple(p) for p in lip_n[kn]] + [(1700.0, 1960.0), (-1700.0, 1960.0)]
    south = [tuple(p) for p in lip_s[ks]] + [(1700.0, -1750.0), (-150.0, -1750.0), (-150.0, -2460.0), (-900.0, -2460.0), (-900.0, -1750.0), (-1700.0, -1750.0)]
    K.plan_floor(mb, north, z, colr, step=12.5)
    K.plan_floor(mb, south, z, colr, step=12.5)


def build_stones():
    r = rs(23)
    for (x, n, s, h) in STONES:
        A.rock_block(B, mb, r, (x, n, h * 0.35), (s, s * r.uniform(0.6, 0.9), h), colours=CAVE_ROCK, cuts=8, flat_top=0.8, mat="rock")
    # bigger blocks at the feet of the walls the camera sees (off the walkable floor)
    feet = [(-1075.0, 955.0), (-1195.0, 838.0), (1322.0, 330.0), (1290.0, 540.0), (1250.0, 742.0), (-1330.0, -590.0)]
    K.rubble(mb, r, [(x, n, -8.0) for x, n in feet], size=(44.0, 100.0))
    K.dampen([mb("rock")], lambda x, n, up: np.clip(1 - up / 420.0, 0, 1) ** 1.2 * (up > 30.0) * (0.4 + 0.9 * B.fbm((x + n) / 300.0, up / 240.0, 3, 5)),
             strength=0.5)
    # the offering bowl: the monks' stone, shallow, cracked across, a chip out of its rim
    c = hexc(K.MONK_STONE[1]) * 0.8
    B.lathe(mb("dressed"), [(30.0, 0.0), (52.0, 10.0), (62.0, 34.0), (58.0, 40.0), (50.0, 38.0), (40.0, 20.0), (0.0, 14.0)], (BOWL[0], BOWL[1], -2.0), c, segs=18)
    B.tube(mb("dark"), [(BOWL[0] - 60.0, BOWL[1] - 20.0, 30.0), (BOWL[0] - 8.0, BOWL[1] + 4.0, 16.0), (BOWL[0] + 61.0, BOWL[1] + 16.0, 39.0)], 2.6, hexc("#131214"),
           sides=4)
    B.blobs(mb("dark"), [(BOWL[0] + 40.0, BOWL[1] - 44.0, 38.0)], (15.0, 12.0, 9.0), hexc("#1a181a"), r, lump=0.2)


# --------------------------------------------------------------------------- the land outside the floor
_LAND = {}
LAND_X, LAND_N = np.arange(-2400.0, 2412.0, 12.0), np.arange(-3200.0, 2912.0, 12.0)


def land_top(X, N):
    """How high the sawn rock stands behind the faces: the cut-away's height, a little uneven. (The scale pass) ``cap`` comes
    from a ray march and jumps where a sight line just misses the floor: drawn on this grid the jump was a stair of dark
    triangles. West of the way in it is the lowest of the cells within 36, eased: never higher than it was, so no floor
    is hidden that was not (along the west wall it stays as it was: there it hides that wall's cut foot)."""
    if not _LAND:
        GX, GN = np.meshgrid(LAND_X, LAND_N)
        cp = cap(GX, GN)
        h = np.maximum(cp + 60.0 * (B.fbm(GX / 420.0, GN / 420.0, 3, 5) - 0.5) * np.clip(cp / 600.0, 0, 1), 0.0)
        h0 = h
        for ax in (0, 1):
            pad = [(3, 3) if a == ax else (0, 0) for a in (0, 1)]
            q = np.pad(h, pad, mode="edge")
            h = np.min(np.stack([np.take(q, np.arange(k, k + h.shape[ax]), axis=ax) for k in range(7)]), 0)
        w = np.exp(-0.5 * (np.arange(-3, 4) / 1.5) ** 2)
        for ax in (0, 1):
            pad = [(3, 3) if a == ax else (0, 0) for a in (0, 1)]
            q = np.pad(h, pad, mode="edge")
            h = sum(wk * np.take(q, np.arange(k, k + h.shape[ax]), axis=ax) for k, wk in enumerate(w / w.sum()))
        _LAND["h"] = K.lerp(h0, h, sm(np.clip((-1330.0 - GN) / 200.0, 0, 1)) * sm(np.clip((-500.0 - GX) / 100.0, 0, 1)))
    h = _LAND["h"]
    fx = np.clip((np.asarray(X, float) - LAND_X[0]) / 12.0, 0, len(LAND_X) - 1.001)
    fn_ = np.clip((np.asarray(N, float) - LAND_N[0]) / 12.0, 0, len(LAND_N) - 1.001)
    i, j = fn_.astype(int), fx.astype(int)
    a, b = fn_ - i, fx - j
    return (h[i, j] * (1 - b) + h[i, j + 1] * b) * (1 - a) + (h[i + 1, j] * (1 - b) + h[i + 1, j + 1] * b) * a


def land_colour(X, N, H):
    C = SAWN * (0.8 + 0.4 * B.fbm(X / 380.0 + 9.0, N / 380.0, 3, 41))[..., None] * (0.9 + 0.2 * B.fbm(X / 60.0, N / 60.0 + 3.0, 2, 43))[..., None]
    # (the seventh pass: SAWN's violet, lit by the room's blue light, was a bright navy slab over a third of the picture. Rock cut
    # through is nearly black and has no colour of its own; ``--sawn 1`` the old)
    k = ARGS["sawn"]
    C = C * k if k >= 1.0 else K.lerp(C, np.array([0.06, 0.056, 0.058]) * (C.mean(-1, keepdims=True) / float(np.mean(SAWN))), 0.75) * k
    return C * np.clip(1.15 - H / 5200.0, 0.5, 1.15)[..., None]


def build_land():
    """The rock round the cave, where no face stands in front of it: cut away toward the camera, its sawn top dark."""
    gs = 12.0
    xs = np.arange(-2400.0, 2400.0 + gs, gs)
    ns = np.arange(-3200.0, 2900.0 + gs, gs)
    X, N = np.meshgrid(xs, ns)
    D = _cell(DIST, X, N)
    dc = crack_d(X, N)
    sk = skin(X, N)
    d0 = 26.0 + 160.0 * sk
    H = np.minimum(sm(np.clip((D - d0) / 34.0, 0, 1)) * WALL_TOP, land_top(X, N))
    if ARGS["lip"] > 0:
        # (the stronger pass) WHERE THE LAND LIES FLAT IT LIES UNDER THE FLOOR: at 0 it stood a hair over the floor (which
        # is at -2 or so) for 30 past the walkable edge, and ended where its quads were dropped, on a grid 12 apart: in
        # the game a row of dark teeth along the near floor's south lip. Now the floor shows up to where the land rises
        H = np.where(H < 4.0, -24.0, H)
    s_, l_ = along(X, N), lateral(X, N)
    gone = (dc < CHW + 30.0) | ((s_ > -70.0) & (np.abs(l_) < HW + 24.0)) | ((s_ > 330.0) & (l_ > -(HW + 60.0))) | (D < np.maximum(d0 - 30.0, 8.0))
    # (the scale pass) and none over the way in's own floor where it runs on out of the picture: it rose there and hid the
    # bottom rows of the passage behind a ragged blue edge
    gone |= (N < -2150.0) & (np.abs(X + 480.0) < 235.0)
    C = land_colour(X, N, H)
    nx = len(xs)
    ii, jj = np.meshgrid(np.arange(len(ns) - 1), np.arange(nx - 1), indexing="ij")
    a = (ii * nx + jj).ravel()
    q = np.stack([a, a + 1, a + nx + 1, a + nx], -1)
    g = gone.ravel()
    keep = ~(g[q[:, 0]] | g[q[:, 1]] | g[q[:, 2]] | g[q[:, 3]])
    A.add_quads(mb("dark"), np.stack([X, N, H], -1).reshape(-1, 3), C.reshape(-1, 3), q[keep])


# --------------------------------------------------------------------------- the frieze
def build_frieze():
    us = np.arange(F_U0, F_U1 + 0.1, 5.0)
    vs = np.arange(-20.0, F_TOP + 0.1, 5.0)
    U, V = np.meshgrid(us, vs)
    Rl = np.zeros(U.shape)

    def stamp(poly, h, edge=5.0, cut=False):
        p = np.asarray(poly, float)
        j0, j1 = np.searchsorted(us, [p[:, 0].min() - 12.0, p[:, 0].max() + 12.0])
        i0, i1 = np.searchsorted(vs, [p[:, 1].min() - 12.0, p[:, 1].max() + 12.0])
        if j1 <= j0 or i1 <= i0:
            return
        sd = K._poly_sd(U[i0:i1, j0:j1], V[i0:i1, j0:j1], p)[0]
        m = sm(np.clip(sd / edge + 0.5, 0, 1))
        sub = Rl[i0:i1, j0:j1]
        sub[...] = sub * (1 - h * m) if cut else np.maximum(sub, h * m)

    def groove(a, b, width=6.0, depth=0.6):
        a, b = np.asarray(a, float), np.asarray(b, float)
        t = K.unit(b - a)
        s = np.array([-t[1], t[0]]) * width / 2
        stamp([a - s, b - s, b + s, a + s], depth, edge=3.0, cut=True)

    def disc(c, r, n=14):
        th = np.linspace(0, 2 * math.pi, n, endpoint=False)
        return [(c[0] + r * math.cos(t), c[1] + r * math.sin(t)) for t in th]

    # ---- the procession: hooded monks walking east, the wind behind them (hems and hood tips blown forward)
    base = 152.0
    for (u0, sc, staff) in MONKS:
        def Pm(pts):
            return [(u0 + x * sc, base + y * sc) for x, y in pts]
        stamp(Pm([(-62, 0), (92, 0), (128, 34), (88, 180), (60, 380), (50, 426), (-40, 430), (-60, 280), (-70, 110)]), 11.0)       # the cloak
        stamp(Pm([(-50, 408), (-62, 476), (-36, 548), (15, 576), (66, 560), (150, 584), (92, 516), (74, 455), (56, 414)]), 14.0)   # the hood, its tip forward
        stamp(Pm([(30, 446), (62, 444), (70, 508), (38, 518)]), 0.85, edge=3.0, cut=True)                                           # its dark opening
        groove(Pm([(4, 396)])[0], Pm([(66, 60)])[0], 6.0, 0.55)                                                                    # folds, blown forward
        if staff:
            stamp(Pm([(100, 0), (115, 0), (108, 650), (95, 650)]), 10.0, edge=3.0)
            stamp(Pm([(44, 322), (106, 338), (106, 368), (46, 362)]), 13.0)                                                        # the sleeve to the staff
        else:
            stamp(Pm([(30, 300), (84, 346), (72, 378), (22, 340)]), 13.0)                                                          # hands in the sleeves
    # ---- the great bird: in profile to them, wings spread wide and low
    bx = BIRD_U
    for side in (-1.0, 1.0):
        ts = np.linspace(0.0, 1.0, 12)
        ex = bx + side * (78.0 + 404.0 * ts)
        ey = 1034.0 + 66.0 * np.sin(math.pi * 0.9 * ts) - 332.0 * ts ** 1.8                       # the wing's leading edge
        for k in range(10):                                                                          # the feathers hanging from it
            t = 0.04 + 0.96 * k / 9.0
            rx, ry = float(np.interp(t, ts, ex)), float(np.interp(t, ts, ey))
            tilt = math.radians(4.0 + 34.0 * t)
            d = np.array([side * math.sin(tilt), -math.cos(tilt)])
            ln = (ry - (626.0 + 34.0 * (1 - t))) / math.cos(tilt)
            T = np.array([math.cos(tilt), side * math.sin(tilt)]) * side
            root, tip = np.array([rx, ry - 14.0]), np.array([rx, ry - 14.0]) + d * ln
            stamp([root - T * 27.0, root + T * 27.0, tip + T * 21.0 - d * 20.0, tip, tip - T * 21.0 - d * 20.0], 11.0 + 2.5 * (k % 2), edge=4.0)
            groove(root + T * 27.0, tip + T * 22.0 - d * 14.0, 5.0, 0.6)
        arm = [(float(x), float(y) + 24.0) for x, y in zip(ex, ey)] + [(float(x), float(y) - 30.0) for x, y in zip(ex[::-1], ey[::-1])]
        stamp(arm, 16.0)                                                                             # the wing's arm
    stamp([(bx - 95, 1012), (bx - 118, 900), (bx - 100, 762), (bx - 56, 668), (bx, 640), (bx + 56, 668), (bx + 100, 762), (bx + 118, 900), (bx + 95, 1012),
           (bx + 40, 1064), (bx - 40, 1064)], 15.0)                                                 # the body
    for kk, yy in enumerate((960.0, 880.0, 800.0, 730.0)):                                           # breast feathers: scallops
        for xx in np.arange(-70.0 + 20.0 * (kk % 2), 71.0, 40.0):
            groove((bx + xx - 16.0, yy + 10.0), (bx + xx, yy - 8.0), 4.0, 0.4)
            groove((bx + xx, yy - 8.0), (bx + xx + 16.0, yy + 10.0), 4.0, 0.4)
    stamp(disc((bx - 22.0, 1130.0), 66.0), 16.0)                                                     # the head
    stamp([(bx - 70, 1166), (bx - 150, 1156), (bx - 206, 1122), (bx - 224, 1076), (bx - 196, 1096), (bx - 150, 1106), (bx - 72, 1100)], 16.0)   # the hooked beak
    groove((bx - 84.0, 1130.0), (bx - 190.0, 1112.0), 4.0, 0.5)
    stamp(disc((bx - 40.0, 1142.0), 10.0, 10), 0.85, edge=3.0, cut=True)                             # the eye
    for ang in (-24.0, 0.0, 24.0):                                                                   # the tail
        d = np.array([math.sin(math.radians(ang)), -math.cos(math.radians(ang))])
        T = np.array([d[1], -d[0]])
        r0, t0 = np.array([bx, 660.0]), np.array([bx, 660.0]) + d * 88.0
        stamp([r0 - T * 20.0, r0 + T * 20.0, t0 + T * 26.0, t0 + d * 10.0, t0 - T * 26.0], 12.0, edge=4.0)
    # ---- nine bells in a row under her, hung from a beam: the middle one larger
    stamp([(bx - 432, 530), (bx + 432, 530), (bx + 432, 556), (bx - 432, 556)], 12.0, edge=4.0)
    for k in range(9):
        cu = bx + (k - 4) * 98.0
        w, hh = (106.0, 152.0) if k == 4 else (70.0, 108.0)
        top = 531.0
        stamp([(cu - 0.16 * w, top), (cu - 0.22 * w, top - 0.3 * hh), (cu - 0.36 * w, top - 0.7 * hh), (cu - 0.5 * w, top - 0.94 * hh), (cu - 0.5 * w, top - hh),
               (cu + 0.5 * w, top - hh), (cu + 0.5 * w, top - 0.94 * hh), (cu + 0.36 * w, top - 0.7 * hh), (cu + 0.22 * w, top - 0.3 * hh), (cu + 0.16 * w, top)],
              14.0, edge=4.0)
        groove((cu - 0.44 * w, top - 0.84 * hh), (cu + 0.44 * w, top - 0.84 * hh), 4.0, 0.45)
        stamp(disc((cu, top - hh - 11.0), 9.0, 10), 10.0, edge=3.0)                                  # the clapper
    # ---- worn: shallower in patches, pitted; then the frame it is cut in
    wear = np.clip(0.5 + 0.75 * B.fbm(U / 210.0 + 3.0, V / 210.0, 3, 61), 0.5, 1.0)
    Rl = Rl * wear - 1.6 * np.clip(B.fbm(U / 13.0, V / 13.0 + 7.0, 2, 67) - 0.6, 0, 1) * 4.0
    field = sm(np.clip((V - 118.0) / 8.0, 0, 1)) * sm(np.clip((1298.0 - V) / 8.0, 0, 1))
    frame = np.where(V < 120.0, 10.0, 8.0) + 7.0 * (np.exp(-((V - 134.0) / 11.0) ** 2) + np.exp(-((V - 1306.0) / 11.0) ** 2))
    out = frame * (1 - field) + np.exp(-((V - 134.0) / 11.0) ** 2) * 7.0 * field + Rl * field
    # colour: the monks' stone out of the sun; darker in the cuts and round every outline; lichen
    stone = hexc(K.MONK_STONE[1]) * 0.7
    gy, gx = np.gradient(Rl, 5.0)
    edge_ = np.clip(np.hypot(gx, gy) / 1.3, 0, 1) * field
    lift = np.clip(Rl / 12.0, 0, 1.3) * field
    C = stone[None, None, :] * ((0.7 + 0.34 * lift) * (1 - 0.5 * edge_) * (0.9 + 0.2 * B.fbm(U / 150.0, V / 150.0 + 9.0, 3, 71)))[..., None]
    C = C * (0.94 + 0.12 * B.fbm(U / 22.0, V / 22.0, 2, 73))[..., None]
    lich = np.clip((B.fbm(U / 170.0 + 11.0, V / 170.0 + 2.0, 3, 79) - 0.63) * 9.0, 0, 1) * 0.5
    C = K.lerp(C, hexc(K.LICHEN_GREY) * 0.7, lich[..., None])
    C = C * (1 - 0.3 * np.clip(1 - V / 260.0, 0, 1) * B.fbm(U / 120.0, V / 90.0, 2, 83))[..., None]          # damp at its foot
    o = face_out(U)
    P = np.stack([U + o[..., 0] * out, face_n(U) + o[..., 1] * out, V], -1)
    K.quad_grid(mb("dressed"), P, C, flip=True)
    # its two ends, cut square into the rock
    for u in (F_U0, F_U1):
        oo = face_out(np.array([u]))[0]
        a = np.array([u, float(face_n(u))])
        b = a - oo * 150.0
        mb("dressed").add([(a[0] + oo[0] * 10, a[1] + oo[1] * 10, -20.0), (b[0], b[1], -20.0), (b[0], b[1], F_TOP), (a[0] + oo[0] * 10, a[1] + oo[1] * 10, F_TOP)],
                          stone * 0.6, quads=[(0, 1, 2, 3), (3, 2, 1, 0)])


# --------------------------------------------------------------------------- the plank, the hoist (12), the lever (11)
def build_plank():
    PC, PD, PLF = np.asarray(PLN.PLANK_C, float), np.asarray(PLN.PLANK_DIR, float), np.asarray(PLN.PLANK_LEFT, float)
    Rm = np.stack([np.append(PLF, 0.0), np.append(PD, 0.0), UP], -1)
    r = rs(30)
    L = float(PLN.PLANK_LEN) + 60.0
    iron = hexc(K.IRON[0]) * 1.25
    old, new = hexc(K.GREY_TIMBER[1]) * 0.9, hexc(K.NEW_BOARD[1]) * 0.8
    for side, colr in ((1.0, old), (-1.0, new)):                      # two heavy timbers; the east one is the newer
        nk = 13
        c = PC + PLF * side * 74.0
        pts = [np.append(c + PD * t, P_TOP - 40.0) for t in np.linspace(-L / 2, L / 2, nk)]
        K.timber(mb("wood"), np.array(pts), 142.0, 80.0, colr * np.array([r.uniform(0.92, 1.08) for _ in range(nk)])[:, None], rng=r)
    # worn pale down the middle, where everyone has walked
    ts = np.linspace(-L / 2 + 30.0, L / 2 - 30.0, 30)
    ws = np.array([-70.0, -36.0, 0.0, 36.0, 70.0])
    V = np.array([[np.append(PC + PD * t + PLF * (w + 9.0 * math.sin(t / 90.0)), P_TOP + 1.2) for w in ws] for t in ts])
    Cw = np.array([[K.lerp(old if w > 0 else new, hexc(K.HAND_WORN[0]) * 0.92, 0.75 * (1 - abs(w) / 70.0) * (0.7 + 0.3 * math.sin(t / 60.0) ** 2)) for w in ws]
                   for t in ts])
    K.quad_grid(mb("wood"), V, Cw)
    for t in np.array([-0.45, -0.3, -0.14, 0.02, 0.18, 0.33, 0.46]) * L:   # iron straps across them
        c = PC + PD * t
        A.box(mb("metal"), (c[0], c[1], P_TOP + 1.0), (300.0, 28.0, 8.0), iron, R=Rm)
    # the hinge at the near lip: a rod through two iron-shod stones, and a strap from it up each timber
    ha = np.asarray(PLN.PLANK_A, float) - PD * 26.0
    B.tube(mb("metal"), [np.append(ha + PLF * 196.0, 10.0), np.append(ha - PLF * 196.0, 10.0)], 15.0, iron, sides=8)
    for side in (-1.0, 1.0):
        p = ha + PLF * side * 190.0
        A.box(mb("dressed"), (p[0], p[1], 6.0), (74.0, 96.0, 52.0), hexc(K.MONK_STONE[3]) * 0.78, R=Rm)
        A.box(mb("metal"), (p[0], p[1], 34.0), (80.0, 30.0, 8.0), iron, R=Rm)
        c = ha + PLF * side * 74.0 + PD * 112.0
        A.box(mb("metal"), (c[0], c[1], P_TOP + 1.5), (40.0, 230.0, 9.0), iron * 0.9, R=Rm)
    ring = np.asarray(PLN.PLANK_B, float) - PD * 44.0 - PLF * 118.0   # the ring on the far end's east edge (the hoist's side)
    A.box(mb("metal"), (ring[0], ring[1], P_TOP + 2.0), (44.0, 44.0, 8.0), iron, R=Rm)
    B.tube(mb("metal"), [(ring[0] + 24.0 * math.cos(a) * PD[0], ring[1] + 24.0 * math.cos(a) * PD[1], P_TOP + 26.0 + 24.0 * math.sin(a))
                         for a in np.linspace(0, 2 * math.pi, 13)], 5.5, iron, sides=5)
    # ---- the hoist post at the near lip (front piece 12): its sheave on a short arm toward the ring
    p12 = PIECE["hoist"]
    hx, hn = PLN.HOIST
    A.box(mb("dressed", p12), (hx, hn, 14.0), (150.0, 150.0, 76.0), hexc(K.MONK_STONE[0]) * 0.78, R=Rm)
    post = hexc(K.OLD_POST[1]) * 0.86
    B.tube(mb("wood", p12), [(hx, hn, 0.0), (hx, hn, POST_TOP)], [37.0, 31.0], post, sides=10, rng=r)
    B.tube(mb("metal", p12), [(hx, hn, POST_TOP - 4.0), (hx, hn, POST_TOP + 22.0)], 36.0, iron, sides=10)
    for h in (150.0, POST_TOP - 150.0):
        B.tube(mb("metal", p12), [(hx, hn, h), (hx, hn, h + 26.0)], 39.0, iron * 0.9, sides=10)
    to_ring = K.unit(ring - np.array([hx, hn]))
    out3 = np.array([to_ring[0], to_ring[1], 0.0])
    pul = K.pulley(mb, r, np.array([hx, hn, POST_TOP - 70.0]) + out3 * 33.0, to_ring, run=to_ring, reach=84.0, wheel=50.0, thick=24.0, plate=(56.0, 110.0),
                   grease=False, piece=p12)
    # ---- the lever, hauled over in its socket stone (front piece 11: all of it, so the mechanism can swap it)
    p11 = PIECE["lever"]
    lx, ln_ = PLN.LEVER
    to_h = LEAN * -1.0                                           # the socket's slot lies along the lever's swing
    Rl = np.stack([np.append(to_h, 0.0), np.array([-to_h[1], to_h[0], 0.0]), UP], -1)
    A.box(mb("dressed", p11), (lx, ln_, 44.0), (210.0, 180.0, 152.0), hexc(K.MONK_STONE[2]) * 0.8, R=Rl)
    A.box(mb("dark", p11), (lx, ln_, 121.0), (150.0, 56.0, 4.0), hexc("#121113"), R=Rl)                 # its slot
    ltop = np.array([lx + LEAN[0] * 205.0, ln_ + LEAN[1] * 205.0, 565.0])      # (the scale pass: its grip was 780 up, over anybody's reach; a person is 530)
    l0 = np.array([lx, ln_, 96.0])
    K.timber(mb("wood", p11), np.array([l0, l0 + (ltop - l0) * 0.5, ltop]), [56.0, 48.0, 40.0], [48.0, 42.0, 36.0],
             np.array([hexc(K.GREY_TIMBER[2]) * 0.9, hexc(K.GREY_TIMBER[0]), hexc(K.HAND_WORN[1]) * 0.95]), rng=r)
    side = np.array([-LEAN[1], LEAN[0], 0.0])
    grip = K.lerp(hexc(K.HAND_WORN[0]), hexc(K.GREY_TIMBER[2]), 0.5) * 0.95     # (HAND_WORN alone read as a yellow bar in the shaft)
    B.tube(mb("wood", p11), [ltop + side * 84.0, ltop - side * 84.0], 15.0, grip, sides=7)       # the cross-grip
    collar = l0 + (ltop - l0) * 0.7
    ax = K.unit(ltop - l0)
    B.tube(mb("metal", p11), [collar - ax * 18.0, collar + ax * 18.0], 34.0, iron, sides=8)
    fl = flow(np.array(lx), np.array(ln_))
    K.blue_rag(mb, rs(31), ltop - ax * 52.0 + UP * 4.0, length=210.0, width=44.0, wind=np.array([fl[0], fl[1], 0.0]), tails=2, piece=p11)
    # ---- the rope: made fast at the lever's collar, over the sheave, down to the ring. Pale, the monks'
    K.rope_run(mb, rs(32), [collar + UP * 30.0, pul["top"] - out3 * 30.0], r=7.5, sag=0.07, piece=p12)
    K.rope_run(mb, rs(33), [pul["top"] + out3 * 30.0, np.array([ring[0], ring[1], P_TOP + 46.0])], r=7.5, sag=0.1, piece=p12)
    K.rope_lashing(mb, rs(34), np.array([hx, hn, POST_TOP - 240.0]), 35.0, turns=5, piece=p12)
    return {"ltop": ltop, "ring": ring, "pulley": pul["hub"]}


# --------------------------------------------------------------------------- the lamp niches: empty, sooted
def build_niches():
    """The monks' lamp niches on the north-west wall, by the procession: each a squared stone let into the rock with a
    pointed hole in it, nothing in the hole, and soot up the stone over it. (The way in's wall had two more, at
    ("entry", 215, 300) and ("entry", 590, 250): seen from above on its low top they were pale boxes and a black hole,
    a jumble in the bottom-left corner, so the second polish pass dropped them.)"""
    spots = [("nw", 70.0, 330.0), ("nw", 205.0, 330.0)]
    r = rs(35)
    for name, s, h in spots:
        f = FACES[name]
        p, nrm = f.at(s, h, out=0.0)
        right = np.cross(UP, nrm)
        Rm = np.stack([right, nrm, UP], -1)
        c = pick(r, K.MONK_STONE, 1, 0.03)[0] * 0.56
        A.box(mb("dressed"), p - nrm * 6.0 + UP * 34.0, (124.0, 60.0, 250.0), c, R=Rm)
        f0 = p + nrm * 25.0
        prof = [(-32.0, -66.0), (32.0, -66.0), (34.0, 4.0), (22.0, 36.0), (0.0, 56.0), (-22.0, 36.0), (-34.0, 4.0)]
        V = [f0 + right * x + UP * y for x, y in prof] + [f0]
        mb("dark").add(V, hexc("#0c0b0c"), tris=[(k, (k + 1) % 7, 7) for k in range(7)])
        mb("dressed").add([f0 + right * -48.0 + UP * -68.0 + nrm * 5.0, f0 + right * 48.0 + UP * -68.0 + nrm * 5.0, f0 + right * 48.0 + UP * -84.0 + nrm * 5.0,
                           f0 + right * -48.0 + UP * -84.0 + nrm * 5.0], c * 1.12, quads=[(0, 1, 2, 3)])                                   # its sill
        # soot: a stain up the stone over the hole, darkest at the hole's head and gone by the stone's top
        soot = [(-26.0, 30.0), (0.0, 54.0), (26.0, 30.0), (40.0, 90.0), (22.0, 150.0), (-14.0, 156.0), (-40.0, 96.0)]
        Vs = [f0 + nrm * 0.6 + right * x + UP * y for x, y in soot] + [f0 + nrm * 0.6 + UP * 92.0]
        cs = np.array([c * 0.3, c * 0.22, c * 0.3, c * 0.8, c * 0.92, c * 0.92, c * 0.8, c * 0.5])
        mb("dressed").add(Vs, cs, tris=[(k, (k + 1) % 7, 7) for k in range(7)], smooth=True)


# --------------------------------------------------------------------------- the far mouth (front piece 10) and beyond
O_MID, O_HW, O_HH = 540.0, 205.0, 330.0      # the opening: straight sides to 540, then half an ellipse 205 across and 330 high


JAMB_TOP = 610.0                             # the jambs' four courses end here, and the ring's first stones stand on them


def build_ring(a0, p10):
    """(The scale pass) THE ARCH IN RING STONES THAT ARE WEDGES (ringstones.py; the Roost's mouth has the same), standing on
    the jambs' tops. The stronger pass's were eleven square boxes turned to the curve: they met at the opening and stood
    25 to 60 apart at their backs, a cog's teeth, with the first of each side hanging 70 off the jamb."""
    ringstones.arch_ring(mb("dressed", p10), rs(39), a0, MR, -MD, O_HW - 6.0, O_MID, O_HH - 6.0, start=JAMB_TOP, front=112.0, back=70.0,
                         colours=[hexc(c) for c in CAVE_ROCK], value=0.98)


def build_beyond(m, at):
    """(The stronger pass) WHAT THE FAR MOUTH LOOKS OUT ON. The camera looks down through the opening 20 degrees and
    more: past the path's ledge every sight line ends on the Mist, never on sky, and at -900 the Mist ended them all
    within 4,800, so the pinnacle 4,300 out and 620 to the side was never in the opening (the opening showed plain
    pale light). The Mist lies lower (3,000 down) and what stands
    out of it 7,500 out is on the sight line through the opening's upper third, washed out, darker than the Mist round it."""
    near, far = hexc("#bcbacb"), hexc("#d9d7e4")
    lo = ARGS["plo"]
    m.add([at(150.0, -HW - 60.0, lo), at(150.0, 7000.0, lo), at(16000.0, 9000.0, lo), at(16000.0, -5000.0, lo)],
          np.array([near, near, far, far]), quads=[(0, 1, 2, 3)], smooth=True)
    # (the scale pass) A CLIFF ACROSS THE GORGE, NOT A PINNACLE: a column alone in a doorway reads as somebody standing in it
    # (the lathe with its round crown was a hooded ghost; the kit's bedded pinnacle in its place, a figure with a crown;
    # square buttresses, each in beds of its own, a town of towers). One wall, its beds running level right through it, its
    # top stepping down to the east at two of them, so the Mist lies open past it; its foot goes into the Mist
    r = rs(40)
    beds = np.concatenate([[ARGS["ptop"] + 60.0], ARGS["ptop"] + 60.0 - np.cumsum(r.uniform(34.0, 96.0, 24))])
    beds = beds[beds > lo - 120.0]
    tones = r.uniform(0.88, 1.08, len(beds))
    la = np.arange(-1900.0, 900.0, 20.0)
    f = la + 130.0 * (B.fbm(la / 210.0, np.zeros(len(la)), 3, 7) - 0.5)
    want = np.interp(f, [-1900.0, -560.0, -500.0, -170.0, -120.0, 60.0, 380.0], [ARGS["ptop"], ARGS["ptop"] - 30.0, ARGS["ptop"] - 170.0, ARGS["ptop"] - 230.0, ARGS["ptop"] - 390.0, ARGS["ptop"] - 450.0, lo - 100.0])
    hs = np.sort(np.concatenate([beds, beds[:-1] - 9.0, np.arange(lo - 100.0, ARGS["ptop"] + 60.0, 24.0)]))
    k = np.clip(np.searchsorted(-beds, -hs, side="right") - 1, 0, len(beds) - 1)               # the bed each row lies in
    part = np.clip(1.0 - (hs - np.append(beds, lo - 200.0)[k + 1]) / 14.0, 0, 1)                # the dark line at its foot
    face_ = 90.0 * (B.fbm(la / 260.0 + 4.0, np.zeros(len(la)) + 2.0, 3, 9) - 0.5)
    V, C = np.zeros((len(hs), len(la), 3)), np.zeros((len(hs), len(la), 3))
    slope = np.gradient(face_, 20.0)
    for i, h in enumerate(hs):
        zz = np.minimum(h, want)                                   # over its top the rows run back as its top
        backs = np.maximum(h - want, 0.0) * 5.0
        col_ = hexc("#696781") * float(tones[k[i]]) * (1.0 - 0.28 * float(part[i])) * (1.0 - 0.9 * np.clip(slope, -0.25, 0.25))[:, None]
        col_ = np.where((h > want)[:, None], hexc("#918fa8"), col_)
        C[i] = K.lerp(np.broadcast_to(near, col_.shape), col_, sm(np.clip((zz - lo - 40.0) / 520.0, 0, 1))[:, None])
        for j, l_ in enumerate(la):
            V[i, j] = at(ARGS["pal"] + face_[j] + backs[j] + 16.0 * float(tones[k[i]] - 1.0) * 5.0, l_, zz[j])
    K.quad_grid(m, V, C)
    K.quad_grid(m, V, C, flip=True)


def build_mouth():
    p10 = PIECE["arch"]
    a0 = np.array([AX, AN])

    def opening(x, n, h):
        lat = np.abs(lateral(x, n))
        # (the scale pass: cut 24 wider than the opening the stones make, so the cut's own ragged edge is behind them)
        w = np.where(h < 540.0, 229.0, 229.0 * np.sqrt(np.clip(1 - ((h - 540.0) / 354.0) ** 2, 0, 1)))
        return ~((lat < w) & (h < 894.0))
    st = slabs(K.gale_strata(rs(9), WALL_TOP + 40.0, 1400.0, z0=-12.0, **BED))
    K.cliff(mb, rs(49), [tuple(a0 + MR * 600.0), tuple(a0 - MR * 600.0)], -12.0, WALL_TOP, side="left", st=st, batter=0.02, relief=26.0, facets=(200.0, 520.0),
            corner=10.0, lichen=0.1, streaks=0.8, value=0.7, keep=opening, piece=p10, step=FINE)
    Rm = np.stack([np.append(MR, 0.0), np.append(MD, 0.0), UP], -1)
    r = rs(36)
    for side in (-1.0, 1.0):                                         # the monks' squared jambs, a worn figure on each
        c = a0 + MR * side * 272.0 - MD * 46.0
        z = -10.0
        for k in range(4):
            hh = (170.0, 150.0, 160.0, 140.0)[k]
            A.box(mb("dressed", p10), (c[0] + r.uniform(-4, 4) * MR[0], c[1] + r.uniform(-4, 4) * MR[1], z + hh / 2), (134.0 - 4.0 * k, 150.0, hh - 5.0),
                  pick(r, K.MONK_STONE, 1, 0.03)[0] * 0.8, R=Rm)
            z += hh
        o = np.append(c - MD * 77.0, 150.0)
        K._hooded(mb("dressed", p10), o, np.append(MR, 0.0), UP, np.append(-MD, 0.0), 104.0, 330.0, hexc(K.MONK_STONE[4]) * 0.86, rel=7.0)
        # (the scale pass) the jamb runs back through the wall: past its back the daylight showed in slivers beside it
        c = a0 + MR * side * 270.0 + MD * 62.0
        A.box(mb("dressed", p10), (c[0], c[1], JAMB_TOP / 2 - 8.0), (124.0, 74.0, JAMB_TOP + 4.0), hexc(K.MONK_STONE[1]) * 0.62, R=Rm)
    ring = ARGS["ring"] > 0
    for th in np.linspace(math.radians(8.0), math.radians(172.0), 13):     # the rough arch: the cave's own blocks round the opening's head
        c = a0 + MR * 240.0 * math.cos(th) - MD * 34.0
        # (with the stronger pass's ring stones these are drawn and thrown away, so the stream lands where it did)
        A.rock_block(B, (lambda _m, _p=0: B.MB()) if ring else mb, r, (c[0], c[1], 556.0 + 350.0 * math.sin(th)), (50.0, 62.0, 42.0), piece=p10,
                     colours=CAVE_ROCK, cuts=9, flat_top=0.9, mat="rock")
    if ring:
        build_ring(a0, p10)
    # ---- beyond: washed out. The path's ledge in the sun, the Mist below it, the pale shape of a pinnacle
    m = mb("daylit")
    led = hexc("#e2e3eb")                                      # (was f1ece0: it read cream through the opening)

    def at(al, la, up):
        p = a0 + MD * al + MR * la
        return (p[0], p[1], up)
    m.add([at(290.0, -HW - 40.0, 3.0), at(290.0, HW + 40.0, 3.0), at(760.0, HW - 10.0, 3.0), at(900.0, 40.0, 3.0), at(840.0, -HW - 40.0, 3.0)],
          np.array([led * 0.86, led * 0.86, led, led, led]), tris=[(0, 1, 2), (0, 2, 3), (0, 3, 4)], smooth=True)
    near, far = hexc("#bcbacb"), hexc("#d9d7e4")
    if ARGS["beyond"] > 0:
        build_beyond(m, at)
    else:
        m.add([at(150.0, -HW - 60.0, -900.0), at(150.0, 7000.0, -900.0), at(12000.0, 9000.0, -900.0), at(12000.0, -3000.0, -900.0)],
              np.array([near, near, far, far]), quads=[(0, 1, 2, 3)], smooth=True)
        B.lathe(m, [(330.0, 0.0), (290.0, 500.0), (230.0, 1000.0), (200.0, 1350.0), (110.0, 1600.0), (0.0, 1720.0)], at(4300.0, 620.0, -920.0), hexc("#8d8ca7"),
                segs=14, wobble=0.16, seed=5)
    # over all of it, at the height the roof is sawn at: a dark cut (without it the Mist shows over the walls' tops)
    wt = WALL_TOP - 1.0
    mb("dark").add([at(-30.0, -1500.0, wt), at(-30.0, 2600.0, wt), at(12500.0, 9500.0, wt), at(12500.0, -3500.0, wt)], hexc("#050507"), quads=[(0, 1, 2, 3)])
    # a grey feather on the sill, and one more in the passage
    K.feather(mb, r, at(-170.0, 60.0, 5.0), at(140.0, -40.0, 5.0), width=0.22, cup=0.04)


def build_feathers():
    """The Stormroc's feathers, blown in: large ones flat before the far mouth (one broken across), small ones about."""
    r = rs(37)
    fx, fn = PLN.FEATHERS
    for (dx, dn, ln, yaw) in ((-190.0, -120.0, 500.0, 200.0), (120.0, 60.0, 430.0, 246.0), (300.0, -210.0, 380.0, 172.0), (330.0, 250.0, 460.0, 228.0)):
        ya = math.radians(yaw + r.uniform(-8, 8))
        a = np.array([fx + dx, fn + dn, 5.0])
        K.feather(mb, r, a, a + np.array([math.cos(ya), math.sin(ya), 0.0]) * ln, width=0.19, cup=0.035)
    a = np.array([fx - 250.0, fn + 200.0, 5.0])                   # the broken one: two halves, at an angle
    K.feather(mb, r, a, a + np.array([-190.0, -90.0, 0.0]), width=0.3, cup=0.03)
    b = a + np.array([-196.0, -96.0, 0.0])
    K.feather(mb, r, b + np.array([-8.0, 10.0, 0.0]), b + np.array([-150.0, 110.0, 0.0]), width=0.34, cup=0.03)
    for (x, n, ln, yaw) in ((380.0, 620.0, 130.0, 30.0), (200.0, 820.0, 110.0, 150.0), (-240.0, 780.0, 120.0, 80.0), (640.0, 540.0, 140.0, 200.0),
                            (-520.0, -720.0, 120.0, 60.0), (160.0, -930.0, 110.0, 310.0), (-900.0, -1000.0, 130.0, 20.0), (900.0, -1010.0, 120.0, 100.0),
                            (-520.0, -1800.0, 110.0, 70.0), (-1090.0, 800.0, 120.0, 330.0)):
        ya = math.radians(yaw)
        a = np.array([x, n, 4.0])
        K.feather(mb, r, a, a + np.array([math.cos(ya), math.sin(ya), 0.0]) * ln, width=0.28, cup=0.03)
    # one or two small ones turning in each shaft
    for name, ts in (("shaft_bird", (0.62,)), ("shaft_plank", (0.18, 0.29))):      # (over the crack or the wall: one over floor hides a walker)
        (tx, tn, th), _hl, _hw = SHAFTS[name]
        for t in ts:
            p = np.array([tx, tn, th]) - SUN_DIR * (LID - th) / -SUN_DIR[2] * t + np.array([r.uniform(-50, 50), r.uniform(-30, 30), 0.0])
            d = K.unit(r.normal(0, 1, 3))
            K.feather(mb, r, p, p + d * 84.0, width=0.32, cup=0.12)


# --------------------------------------------------------------------------- what the light alone sees; the lights
def slot_of(name):
    """A slot's four corners in the lid, round the point the light for ``name``'s spot passes through."""
    (tx, tn, th), hl, hw = SHAFTS[name]
    c = np.array([tx, tn]) - SUN_DIR[:2] * (LID - th) / -SUN_DIR[2]
    return [c - ACROSS * hl - RUN * hw, c + ACROSS * hl - RUN * hw, c + ACROSS * hl + RUN * hw, c - ACROSS * hl + RUN * hw]


def build_shell():
    sh = S.mb("vc", 0, camera=False)
    c = hexc("#3a3632")
    x0, n0, x1, n1 = -2500.0, -3300.0, 2500.0, 2300.0
    if ARGS["slots"] > 0:
        # (the stronger pass) THE SLOTS CUT CLEAN: the lid was a grid 25 apart on the compass with the cells inside a slot
        # dropped, so each slot's edge was a stair, and the sun drew it on the floor: in the game the lever's patch had
        # a stepped edge. Now the lid's grid runs along the slots (ACROSS and RUN) and has a line on every slot edge
        corners = np.array([(x0, n0), (x1, n0), (x1, n1), (x0, n1)])
        pa, pr_ = corners @ ACROSS, corners @ RUN
        ga, gr = set(np.arange(pa.min() - 100.0, pa.max() + 200.0, 100.0)), set(np.arange(pr_.min() - 100.0, pr_.max() + 200.0, 100.0))
        boxes = []
        for name in SHAFTS:
            sl = np.asarray(slot_of(name))
            sa, sr = sl @ ACROSS, sl @ RUN
            boxes.append((sa.min(), sa.max(), sr.min(), sr.max()))
            ga |= {float(sa.min()), float(sa.max())}
            gr |= {float(sr.min()), float(sr.max())}
        ga, gr = np.array(sorted(ga)), np.array(sorted(gr))
        GA, GR = np.meshgrid(ga, gr)
        P = GA[..., None] * ACROSS + GR[..., None] * RUN
        V = np.concatenate([P.reshape(-1, 2), np.full((GA.size, 1), LID + 3.0)], -1)
        ii, jj = np.meshgrid(np.arange(len(gr) - 1), np.arange(len(ga) - 1), indexing="ij")
        a = (ii * len(ga) + jj).ravel()
        quads = np.stack([a, a + 1, a + len(ga) + 1, a + len(ga)], -1)
        qa = (GA[:-1, :-1] + GA[1:, 1:]).ravel() / 2
        qr = (GR[:-1, :-1] + GR[1:, 1:]).ravel() / 2
        keep = np.ones(len(qa), bool)
        for (a0_, a1_, r0_, r1_) in boxes:
            keep &= ~((qa > a0_) & (qa < a1_) & (qr > r0_) & (qr < r1_))
        sh.add(V, c, quads=quads[keep])
    else:
        step = 25.0
        gx, gn = np.arange(x0, x1 + step, step), np.arange(n0, n1 + step, step)
        GX, GN = np.meshgrid(gx, gn)
        V = np.stack([GX.ravel(), GN.ravel(), np.full(GX.size, LID + 3.0)], -1)
        ii, jj = np.meshgrid(np.arange(len(gn) - 1), np.arange(len(gx) - 1), indexing="ij")
        a = (ii * len(gx) + jj).ravel()
        quads = np.stack([a, a + 1, a + len(gx) + 1, a + len(gx)], -1)
        qx = (GX[:-1, :-1] + GX[1:, 1:]).ravel() / 2
        qn = (GN[:-1, :-1] + GN[1:, 1:]).ravel() / 2
        keep = np.ones(len(qx), bool)
        for name in SHAFTS:
            keep &= ~PL._inside_poly(qx, qn, [tuple(p) for p in slot_of(name)])
        sh.add(V, c, quads=quads[keep])
    K.sun_screen(sh, ("x", x0), (n0, -1100.0), (n1, LID))
    K.sun_screen(sh, ("x", x1), (n0, -1100.0), (n1, LID))
    K.sun_screen(sh, ("n", n0), (x0, -1100.0), (x1, LID))
    K.sun_screen(sh, ("n", n1), (x0, -1100.0), (x1, LID))


def down_light(name, at, size, power, colour, aim=(0.0, 0.0, -1.0), size_y=None):
    """A soft light the camera does not see, shining ``aim``: ``size`` square, or ``size`` wide by ``size_y``."""
    import bpy
    from mathutils import Vector
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy, ld.color, ld.size = power, colour, size * B.SCALE
    if size_y is not None:
        ld.shape, ld.size_y = "RECTANGLE", size_y * B.SCALE
    ob = bpy.data.objects.new(name, ld)
    ob.location = tuple(float(v) * B.SCALE for v in at)
    ob.rotation_euler = Vector(tuple(-np.asarray(aim, float))).to_track_quat("Z", "Y").to_euler()
    ob.visible_camera = False
    S.sc.collection.objects.link(ob)
    return ob


def top_light(name, at, power, colour, angle, blend=0.7, radius=450.0, aim=(0.0, 0.0, -1.0)):
    """A soft cone of light the camera does not see, shining ``aim`` (straight down by default): its edge climbs the
    walls and fades, so the walls are darker upward (the Rain Hall's)."""
    import bpy
    from mathutils import Vector
    ld = bpy.data.lights.new(name, "SPOT")
    ld.energy, ld.color, ld.spot_size, ld.spot_blend, ld.shadow_soft_size = power, colour, math.radians(angle), blend, radius * B.SCALE
    ob = bpy.data.objects.new(name, ld)
    ob.location = tuple(float(v) * B.SCALE for v in at)
    ob.rotation_euler = Vector(tuple(-np.asarray(aim, float))).to_track_quat("Z", "Y").to_euler()
    ob.visible_camera = False
    S.sc.collection.objects.link(ob)
    return ob


# the daylight's colour, the slots' and the far mouth's alike: near neutral, so that the limestone and the timber it
# lands on (warm in themselves) come out pale grey, not cream (the polish pass: at (0.96, 0.98, 1.0) the plank's patch
# was f3efdd), and the shafts still read as sunlight (the second polish pass: at (0.78, 0.86, 1.0) the whole cave read blue)
SUN_COLOUR = (ARGS["sun_r"], ARGS["sun_g"], 1.0)


def build_lights():
    K.sunlight(S, energy=5.8 * ARGS["sun"], lift=SUN_LIFT, colour=SUN_COLOUR)      # daylight, not lamplight: paler than the outdoor rooms'
    fill = ARGS["fill"]
    cool = tuple(K.lerp(np.array([0.40, 0.56, 1.0]), np.array([0.82, 0.88, 1.0]), ARGS["cool"]))      # (0.40, 0.56, 1.0) until the seventh pass:
                                                               # the limestone came out slate blue; ``--cool 0``
    #                                   # the room's own light is what makes the limestone blue-black
    top_light("FillTop", (-100.0, -250.0, LID - 60.0), 5200.0 * ARGS["top"] * fill, cool, 118.0, blend=0.85)
    down_light("FillFront", (0.0, -2500.0, 1000.0), 2400.0, 190.0 * ARGS["front"] * fill, cool, aim=(0.0, 0.6, -0.8), size_y=900.0)
    # what the floor throws back up the walls: a light the floor's size just over it, shining UP. It lights no floor; the
    # walls' feet and the frieze's lower half take most of it and their tops little (the Rain Hall's)
    down_light("Bounce", (0.0, 0.0, 150.0), 2300.0, 600.0 * ARGS["bounce"] * fill, cool, aim=(0.0, 0.0, 1.0), size_y=2300.0)
    # the far mouth: daylight, the opening's size, at the passage's outer end
    e = np.asarray(PLN.MOUTH[1], float) + MD * 60.0
    K.arch_light(S, "FarMouth", (e[0], e[1], 400.0), (-MD[0], -MD[1]), 2 * HW, 760.0, power=1500.0 * ARGS["mouth"], colour=SUN_COLOUR, back=0.0)
    # the way in: the cleft's cool shade, a breath of it
    K.arch_light(S, "WayIn", (PLN.ENTRY[0][0], -2640.0, 300.0), (0.0, 1.0), 400.0, 520.0, power=40.0 * ARGS["entry"], colour=(0.72, 0.82, 1.0), back=0.0)
    # the crack: cold lavender from far below (the Mist under the buttress, lit from outside)
    cp = np.asarray(PLN.CRACK_PATH, float)
    for k, x in enumerate((-1250.0, -750.0, -250.0, 250.0, 750.0, 1250.0)):
        n = float(np.interp(x, cp[:, 0], cp[:, 1]))
        S.point(f"CrackGlow{k}", (x, n + 60.0, -1250.0), colour=(0.5, 0.52, 1.0), power=900.0 * ARGS["crack"], radius=2.5)
    import bpy
    for ob in bpy.data.objects:
        if ob.type == "LIGHT" and ob.name != "Sun":
            ob.visible_camera = False


def main():
    build_walls()
    build_flowstone()
    lip_n, lip_s = build_crack()
    build_stones()                         # (its damp tints the rock built so far: the walls' feet)
    build_floor(lip_n, lip_s)
    build_land()
    build_frieze()
    got = build_plank()
    build_niches()
    build_mouth()
    build_feathers()
    build_updraft()
    build_shell()
    MATS = K.materials()
    MATS.update(K.interior_materials())
    MATS["daylit"] = A.mat_vc_emit(B, "daylit", 1.0 * ARGS["out"])
    weather.age(MATS, moss=0.0, lichen=0.3)
    K.build(MBS, MATS)
    build_lights()
    specs = {}
    for name, ((tx, tn, th), _hl, _hw) in SHAFTS.items():
        mouth = [(float(p[0]), float(p[1]), LID) for p in slot_of(name)]
        length = (LID - th) / -SUN_DIR[2] + 140.0
        specs[name] = K.shaft_spec(mouth, SUN_DIR, length=length, gain=SHAFT_GAIN[name], ref=60.0, edge=16.0, fade=420.0, streak=0.5, foot=SHAFT_FOOT[name], colour="#eef1ff",
                                   seed=3 + len(specs))
        c = np.mean(np.asarray(mouth), 0)
        print(f"SLOT {name}: in the lid at ({c[0]:.0f}, {c[1]:.0f}), over the floor: {bool(in_chamber(np.array(c[0]), np.array(c[1])))}; "
              f"lands at ({tx:.0f}, {tn:.0f}) up {th:.0f}")
    (S.room.out / "shafts.json").write_text(json.dumps(specs, indent=1), encoding="utf-8")
    (S.room.out / "lights.json").write_text("{}", encoding="utf-8")
    print("WHERE: lever top (%.0f, %.0f, %.0f), ring (%.0f, %.0f), sheave (%.0f, %.0f, %.0f)" % (*got["ltop"], *got["ring"], *got["pulley"]))
    S.sc.cycles.transparent_max_bounces = 32       # (fourth polish pass) the vapour's thin lumps overlap many deep
    S.render()


main()

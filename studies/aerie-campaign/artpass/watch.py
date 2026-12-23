"""HG_WATCH (31709) -- the Watch Steps, the ART PASS: the far side of the cut bridge, where the deserters' hand shows.

    py studies/aerie-campaign/artpass/art.py window --room watch --walk 10             (what the game shows from where)
    py studies/aerie-campaign/artpass/art.py dry    --room watch --scale 2 --npz       (no Blender: the composition)
    py studies/aerie-campaign/artpass/art.py render --room watch --spp 48 --res 50 --tag half [-- --cloud 0 --fill 0]
    py studies/aerie-campaign/artpass/art.py render --room watch                       (the final: no lamp, one render)

The camera is ``ext_wide`` (out/watch/cam.json: pitch 28, 768 x 448; the game shows 398 by 224 of it, following the
walker), the ground plan is plans/watch.py (the rim 350, the winch ledge 0, the top landing 800, two flights, two
doors, the Sentry, four look-at spots, two markers, the anchor post and the mirror post as front pieces 10 and 11).
Only the picture changes.

ONE GORGE, TWO ROOMS. The gorge is artpass/gorge.py, which the Offering Shrine's scene calls too. THIS ROOM HAS ITS
OWN LAY OF IT (the owner, 2026-12-10: each room draws the other side deeper into its own picture):
``os.environ["HG_GORGE_LAY"] = "watch"`` is set below BEFORE gorge.py is imported, and the module lays the Shrine's side
700 west and 1,800 north of the plans' narrow lay (``gorge.WIDER_WATCH``): north-WEST of this room's post, across a gap
of 1,153 (2.06 persons; ``gorge.gap()``). This room's own side is where its plan has it, to the unit. The module draws
all the ROCK of both sides, both bridgeheads (the far post with its axe notches and cut ropes is THIS room's front
piece 10), the deserters' winch, roller, cables, basket and load, and the Mist. THIS FILE is what only this room has:
  - across the gorge: the Shrine's roof and cairn in its niche, as a stand-in (its flight and cleft stay closed: they
    lie at canvas columns 60 to 150, and the game's window never shows a column under 103)
  - the wide canvas's east end: the high wall, the top landing's floor and its lip run on east (``build_east``)
  - the long flight's twelve treads and kerb (through ``far_rock(steps=)``) and both flights' whitewash (the brief, item 2)
  - the windbreak and the sentry's things (item 4), the signal mirror (item 5, front piece 11), the whitewashed kerb
    stones (item 6), the thistles (item 7), the rim's lichen and the chips under the notches (items 1, 9)
  - the light: the campaign's sun, ONE cloud's shadow on the big cliff at the bottom right, two soft fills

THE SUN (STYLE.md fixes its compass direction: it travels east-north-east, 51 degrees high; ``gorge.SUN_LIFT``):
  - the rim, the anchor post, both flights' treads, the ledge and the top landing are in the sun, all of them
  - THE WINCH LEDGE IS NOT HALF IN THE RIM'S SHADE (the brief asks it): the rim's face over it looks south and its
    shadow falls east-north-east, behind it. Nothing stands south-west of the ledge but the gorge
  - the big cliff under the top landing looks south: the sun rakes it (three tenths of its light); the cloud's shadow
    lies on it from a little under the lip down, and it cools and pales into the open Mist by the module's fade
  - the gorge's west wall (the Shrine's side) looks east: shade. The Shrine's prow top and saddle are lit
  - the windbreak's back leg looks south (raked), its west leg's outside looks west (lit square)

THE STRONGER PASS (one final). The Shrine's side across the gorge (its prow, lower shelf and massif) and this side's
rim face and bank in square slabs, as the Shrine's own stronger pass draws them (``gorge.near_rock``/``far_rock``
``faces=``); the slabs' flutes a third as deep (the sun rakes the south faces: 17 deep they were rows of dark ribs);
the far lip's turns cut over 14, not rounded over 46 (the winch ledge's chamfer read as a round column); the Mist in
swells (``gorge.mist(sea=)``, the Shrine's settings); the floors' joints plainer, their bleach halved and a weathered
tone in patches (``gorge.stone_floor``, through ``far_rock``/``far_east`` ``floor=``). ``-- --near 0 --flute 1 --corner
0 --form 0 --floor 0`` gives back the fourth pass's picture.
"""
import json
import math
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "blockout"))
import hm  # noqa: E402

RM = hm.use_our_rooms()
import bl_block as BB  # noqa: E402

sys.path.insert(0, str(HERE))
import kit as K  # noqa: E402
import weather  # noqa: E402

os.environ["HG_GORGE_LAY"] = "watch"          # THIS ROOM'S OWN LAY of the gorge (gorge.py: WIDER_WATCH), chosen before the import
import gorge as GG  # noqa: E402

A, B = K.A, K.B
hexc, pick = B.hexc, B.pick
UP = K.UP

ARGS = {"mist": 0.0, "cloud": 1.0, "fill": 1.0, "sky": 1.0, "red": 2.4, "grey": 0.35, "glint": 0.6, "lee": 0.15, "rope": 0.0, "gorge": 1.18, "hard": 1.0, "fine": 1.0, "wall": 1.0, "slab": 1.0,
        # the stronger pass (0 gives back the fourth pass's): the Shrine's side and this side's rim and bank in square
        # slabs, the Mist in swells, the floors' joints plainer, the winch ledge's corners cut, not rounded
        "near": 1.0, "form": 1.0, "floor": 1.0, "corner": 1.0, "flute": 0.3}
_argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for _i in range(0, len(_argv) - 1, 2):
    if _argv[_i].lstrip("-") in ARGS:
        ARGS[_argv[_i].lstrip("-")] = float(_argv[_i + 1])

S = BB.Stage("watch")
PLN = S.room.plan()
PIECE = {name: pid for pid, (name, _foot) in S.plan.pieces.items()}
MIST_VALUE = ARGS["mist"] or GG.MIST_VALUE
H0, HR, HT = float(PLN.H_LEDGE), float(PLN.H_RIM), float(PLN.H_TOP)          # the ledge 0, the rim 350, the top landing 800
_el = math.atan2(-K.SUN[2], math.hypot(K.SUN[0], K.SUN[1])) + math.radians(GG.SUN_LIFT)
SUN_DIR = (float(K.WIND[0] * math.cos(_el)), float(K.WIND[1] * math.cos(_el)), -math.sin(_el))
MBS = {}


def mb(mat, piece=0):
    return MBS.setdefault((mat, piece), B.MB())


G = GG.Gorge(mb, view="watch", pieces={"far_post": PIECE["anchor"]})

_F = S.cam["ff9"]
_POS, _RT, _VT, _FW = (np.array(_F[k], float) for k in ("pos", "right", "vertical", "forward"))


def where(name, p, shrine=False):
    """Print where a point lands on this room's canvas (``shrine``: the point is in the Shrine's frame)."""
    q = G.to_scene(np.asarray(p, float)) if shrine else np.asarray(p, float)
    rel = np.array([q[0] - _POS[0], q[2] - _POS[1], q[1] - _POS[2]])
    t = rel @ _FW
    c = S.cam["range"][0] / 2.0 + S.cam["proj"] * (rel @ _RT) / t
    r = S.cam["range"][1] / 2.0 - S.cam["proj"] * S.cam["k"] * (rel @ _VT) / t
    print(f"AT {name}: ({q[0]:.0f}, {q[1]:.0f}, {q[2]:.0f}) -> column {c:.0f}, row {r:.0f}")


def W(p):
    """A plan point of this room in the module's frame (the Shrine's)."""
    return GG.from_watch(p)


# --------------------------------------------------------------------------- across the gorge: the Shrine, as a stand-in
def build_shrine_far():
    """The Shrine's roof on its four posts over the cairn, in its niche (artpass/shrine.py builds the real one, with
    its bell, offerings and lamp: from here it is 12 game pixels across and in the window from arrival 1 only)."""
    rng = np.random.default_rng(317091)
    G._pale = GG.NEAR_PALE
    try:
        sh = G.shrine_roof(rng)
        where("the Shrine's roof tip", sh["tip"], shrine=True)
    finally:
        G._pale = 0.0


# BEDS, NOT BLOCKS (ARTPASS.md, *Found on the Offering Shrine*): thin unequal beds, no bed with joints of its own, a
# master joint to 1,700 of face. The high wall behind the top landing fills the top of every frame from the watch, and
# the hanging cliff under it is the brief's "bottom right": both take it (the Shrine's own view keeps the module's)
THIN = dict(unjointed=1.0, band=(45.0, 210.0), cracks=0.6)
THIN_HANG = dict(unjointed=1.0, band=(50.0, 230.0), cracks=0.6, proud=0.2)


class HardBeds(K.GaleStrata):
    """THIN BEDS ARE HARD (the polish; the Roost's ``HardBeds``, ARTPASS.md: *thin beds want a hard profile and a fine
    mesh*). The village's bed has a foot weathered back by 42 to 80, a top worn round by 18 and a swell of 30 across
    it: on a bed 50 to 230 thick that is the whole bed, so the hanging cliffs were stacks of pillows. This takes
    ``ARGS["hard"]`` of those back out (the foot keeps a third of its undercut: the dark line under each bed). The same
    beds at the same heights as ``kit.gale_strata`` gives for the same stream: nothing that sits on a bed moves."""

    def offset(self, X, H):
        X, H = np.broadcast_arrays(np.asarray(X, float), np.asarray(H, float))
        o = super().offset(X, H)
        w = ARGS["hard"]
        if w <= 0:
            return o
        k, p = self.bed(X, H)
        ledge = np.maximum(self.ledge_floor + 0.9 * B.fbm(X / 420.0 + self.seed, k * 3.1, 2, 13), 0)
        o = o + w * 0.67 * np.where(self.soft[k], 80.0, 42.0) * ledge * (1 - K.smooth(p / 0.24))
        o = o + w * 18.0 * K.smooth((p - 0.82) / 0.18)
        return o - w * 0.75 * 30.0 * (B.fbm(X / 110.0 + self.seed, H / 110.0, 4, 77) - 0.5)


class SlabBeds(HardBeds):
    """SQUARE SLABS (the fourth polish pass; the Roost's ``SlabBeds``, copied, not imported). Hard beds still keep a
    third of the village's undercut over the bed's lower quarter and a proud bed's top worn back over its upper 40%:
    at game size the hanging lip under the top landing's kerbs and the high wall's thinner beds read as rounded rolls.
    This takes the village's profile out whole: each bed a square face, a narrow dark parting ``notch`` high and
    ``cut`` deep at its foot, a small ``bevel`` at its top, less ``rough``; a proud bed keeps its proud with a square
    top. The same beds, joints, proud beds, flutes and cracks at the same heights (nothing more is drawn from any
    stream). ``slab 0`` gives the hard beds back."""
    notch, cut, bevel, rough = 12.0, 34.0, 5.0, 9.0

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        # THE FLUTES SHALLOWER (the stronger pass): the sun rakes this room's south faces, and a fluted bed's grooves 17
        # deep came out in the game as a row of dark upright ribs, pillows again (the bank over the rim path, the lip
        # under the top landing's kerbs). The same beds fluted, the same widths; ``flute 1`` gives back 17
        self.flute_depth = self.flute_depth * ARGS["flute"]

    def offset(self, X, H):
        if ARGS["slab"] <= 0 or ARGS["hard"] <= 0:
            return super().offset(X, H)
        X, H = np.broadcast_arrays(np.asarray(X, float), np.asarray(H, float))
        o = K.GaleStrata.offset(self, X, H)
        k, p = self.bed(X, H)
        fb, sm = B.fbm, K.smooth
        # the village's profile, out whole (Strata.offset's terms, less what GaleStrata's ``sheer`` already took)
        ledge = np.maximum(self.ledge_floor + 0.9 * fb(X / 420.0 + self.seed, k * 3.1, 2, 13), 0)
        o = o + np.where(self.soft[k], 80.0, 42.0) * ledge * (1 - sm(p / 0.24))
        o = o + 18.0 * sm((p - 0.82) / 0.18)
        o = o - 26.0 * (1.0 - self.sheer) * (0.5 - p)
        sw = fb(X / 110.0 + self.seed, H / 110.0, 4, 77) - 0.5
        o = o - 30.0 * sw + self.rough * sw
        # a proud bed's worn-back top, square: its bevel only in the top tenth
        if self.proud.any():
            pr = self.proud[k] * self._there(X, k) * sm(p / 0.07)
            o = o + pr * 0.45 * (sm((p - 0.6) / 0.4) - sm((p - 0.9) / 0.1))
        # the parting: square, narrow, dark at each bed's foot
        th = (self.beds[k + 1] - self.beds[k])
        return o - self.cut * (1 - sm(p * th / self.notch)) - self.bevel * sm((p - 0.9) / 0.1)


# the hanging faces this room sees (the big cliff under the top landing, its run east, the winch ledge's pillar and
# the lip along the gorge): hard beds on a mesh of 9 (at 18 a parting is a gradient 36 high). The Shrine draws the far
# lip's face with the module's default: the same beds at the same heights, so the two rooms agree where the beds lie
HARD = dict(beds=SlabBeds, step=9.0 if ARGS["fine"] > 0 else 18.0)    # (the fourth polish: square slabs; ``slab 0`` = hard beds)
# THE HIGH WALL TOO (the second polish pass): the standing face behind the top landing, the top of every frame from
# the watch, kept the village's beds on a mesh of 18 (soft rounded pillows over the windbreak). The same hard beds and
# the same mesh; the same beds at the same heights. ``wall 0`` gives the old face back
HARD_WALL = HARD if ARGS["wall"] > 0 else {}

# --------------------------------------------------------------------------- the stronger pass
# THE SHRINE'S SIDE IN SQUARE SLABS, as the Shrine's own stronger pass draws it (its prow's face, the lower shelf's
# faces and the massif: in this room's frames from the rim and the winch ledge they were the last rounded rolls on
# the canvas, a stack of pale pillows down the left); this side's rim face over the ledge and the bank behind the rim
# path the same. ``near 0`` gives the fourth pass's back
NEAR_FACES = {k: HARD for k in ("near", "se", "massif")} if ARGS["near"] > 0 else None
FAR_FACES = {k: HARD for k in ("rim", "bank")} if ARGS["near"] > 0 else None
# THE WINCH LEDGE'S CORNERS CUT (the far lip's line is rounded over 46 at every turn: the ledge's chamfer between two
# such turns read in the game as a round column under the winch). Over 14 the chamfer is a flat face between two arrises.
# The floor follows the face's lip; the walkmesh is not touched (it is the plan's corners). ``corner 0`` gives back 46
HANG = dict(HARD, corner=14.0) if ARGS["corner"] > 0 else HARD
# THE MIST IN SWELLS (the Shrine's stronger pass's own settings, so both rooms draw one sea): calm for 70 round a foot,
# deeper swells with the level lowered so it meets the rock where it did, the puffs' tops and creases stronger, larger
SEA = dict(crease=0.65, top=0.4, form=0.85, puff=(650.0, 260.0), swell=170.0, foot=70.0) if ARGS["form"] > 0 else None
# THE FLOORS (the rim, the ledge, the top landing and its run east): large, pale and flat at the game's size (the check's
# flat 4-by-4 blocks). The joints plainer, the bleach halved, a weathered tone in patches (``gorge.stone_floor``)
FLOOR = dict(joints=1.6, pale=0.5, mottle=0.22) if ARGS["floor"] > 0 else None


def top_floor(X, N, h=None):
    """The top landing's floor as ``far_east`` draws it (this file's runs east and the cutting's strip)."""
    if h is not None:
        return h - 10.0 * GG.stone_floor(X, N, FLOOR, seed=61, joints=0.9)[1]
    return GG.stone_floor(X, N, FLOOR, seed=61, pale=0.4, joints=0.9)[0]


# --------------------------------------------------------------------------- the wide canvas's east end
def build_east():
    """What the wide canvas sees east of the module's plain east part (it was laid out for 384 columns): the high
    wall behind the top landing running on east, the top landing's floor going on up the spur, and its lip hanging
    to the Mist. Plain: the path goes on to the Spur Gate."""
    G._standing("high_e", 71, [W((2960.0, 990.0)), W((3050.0, 1000.0)), W((4200.0, 1180.0)), W((5900.0, 1420.0))], GG.BANK - 10.0, GG.TOP, benches=(1560.0,),
                bench_w=(80.0, 200.0), strata=THIN, **HARD_WALL)
    G._hanging("east_e", 72, [W((2900.0, -250.0)), W((4300.0, -210.0)), W((5900.0, -120.0))], lambda x, n: np.full(np.shape(x), GG.H_TOP), strata=THIN_HANG, **HARD)
    K.plan_floor(G.mb, [W((2990.0, -246.0)), W((4300.0, -206.0)), W((5900.0, -116.0)), W((5900.0, 1600.0)), W((2990.0, 1150.0))],
                 lambda X, N: top_floor(X, N, GG.H_TOP), top_floor, step=25.0)
    # the top landing's floor behind the module's (the high wall stands back north as it goes east, and the module's
    # floor stops at 800 north: a sight line passed between them)
    K.plan_floor(G.mb, [W((1800.0, 650.0)), W((3100.0, 650.0)), W((3100.0, 1250.0)), W((1800.0, 1000.0))],
                 lambda X, N: top_floor(X, N, GG.H_TOP - 3.0), top_floor, step=25.0)
    # a backstop far behind everything, in far air's colour: whatever sight line still passes the land ends on it
    A.box(mb("rock"), (0.0, 9000.0, 2000.0), (40000.0, 100.0, 14000.0), np.asarray(K.FAR_AIR, float) * 0.8)


# --------------------------------------------------------------------------- the two flights
STEPS_K, FLIGHT_K = 9, 6          # (the scale pass: 12 treads were 37 a rise beside a person of 530; 9 are 50) the long flight's treads (this room's own: LONG), and kit.rock_steps' count for the winch flight's rise of 350
LONG = dict(steps=STEPS_K, kerb="blocks", kerb_size=(38.0, 16.0), drop=6.0)


def paint(rng, at, along, length, width=17.0, piece=0, face=None):
    """A stroke of whitewash: flat paint ``length`` long along the plan direction ``along``, ``width`` wide, lying on a
    tread (``face`` None) or on an upright face that looks along ``face`` (a plan direction): then ``width`` is its
    height. (``kit.whitewash_dab``'s lumps read at the game's size as white pebbles lying on the steps.)"""
    a = K.unit(np.array([along[0], along[1], 0.0]))
    c = pick(rng, K.WHITEWASH, 1, 0.03)[0]
    at = np.asarray(at, float)
    if face is None:
        R = np.stack([a, np.cross(UP, a), UP], -1)
        A.box(mb("whitewash", piece), at + UP * 0.5, (length, width * rng.uniform(0.8, 1.2), 1.0), c, R=R)
    else:
        f = K.unit(np.array([face[0], face[1], 0.0]))
        R = np.stack([a, f, UP], -1)
        A.box(mb("whitewash", piece), at + f * 1.2, (length, 2.4, width * rng.uniform(0.8, 1.2)), c, R=R)


def nosing(rng, mid, along, width, z, piece=0, riser=None, stroke=18.0):
    """One nosing dabbed white: three or four strokes of unequal length along it, gaps between (a hand with a brush,
    not a ruled line); ``riser`` a plan direction: the same again on the riser under it."""
    a = K.unit(np.array([along[0], along[1], 0.0]))
    u = -width / 2 + rng.uniform(4.0, 16.0)
    while u < width / 2 - 20.0:
        ln = min(float(rng.uniform(46.0, 92.0)), width / 2 - u)
        q = np.array([mid[0], mid[1], z]) + np.append(a[:2], 0.0) * (u + ln / 2)
        paint(rng, q, a, ln, stroke, piece)
        if riser is not None:
            paint(rng, q + np.array([riser[0], riser[1], 0.0]) * 9.0 - UP * 10.0, a, ln * 0.9, 15.0, piece, face=riser)
        u += ln + rng.uniform(10.0, 26.0)


def build_flights():
    """THE STEPS (the brief, item 2). The module cuts both flights; THE LONG FLIGHT IS CUT HERE IN TWELVE TREADS, NOT
    SEVEN (``far_rock(steps=LONG)``: at seven, 128 deep and seen side-on, it read as four or five slabs), dressed, with
    the kit's low kerb blocks each side, the whole flight 6 under the walkmesh's ramp (a tread then stands at most 13
    over a walker's feet at its low end: at 26 the audit counted the tread's own top as standing over him). THE
    WHITEWASH: every nosing in brush strokes on the tread, and a stroke on the flank's south face under each nosing,
    where the sun rakes and white shows; the winch flight's nosings on tread and riser."""
    rng = np.random.default_rng(317092)
    (ax, an), (bx, _bn) = PLN.STEPS
    hw = float(PLN.STEPS_HW)
    going = (bx - ax) / STEPS_K
    tops = HR + (HT - HR) * (np.arange(STEPS_K) + 0.5) / STEPS_K - LONG["drop"]
    n_s = an - hw
    for i in range(STEPS_K):
        x0 = ax + i * going
        if x0 > PLN.X_WALL - 10.0:
            nosing(rng, (x0 + 9.0, an + 50.0), (0.0, 1.0), 190.0, float(tops[i]), stroke=13.0)        # (in the cutting: the tread's north 190)
            continue
        nosing(rng, (x0 + 9.0, an), (0.0, 1.0), 2 * hw - 16.0, float(tops[i]), stroke=13.0)
        paint(rng, (x0 + 16.0, n_s - LONG["kerb_size"][0] - 4.5, float(tops[i]) - 15.0), (1.0, 0.0), 26.0, 22.0, face=(0.0, -1.0))
    # THE CUTTING'S SOUTH EDGE IS A FRONT PIECE (12, the audit: 12 spots, up to 11% of a walker): from the top landing's
    # west wall on the flight is cut into the landing, and the landing's floor south of it hides the legs of whoever
    # climbs there. The same floor again, 2 over the module's, in the piece's pass: a strip 200 wide along the edge
    # (THE FOLLOW-UP: at 90 the audit's last spot, 2.1%, was the landing's floor SOUTH of the strip, plate, 200 nearer the
    # camera than the shins of a walker on the cutting's first tread: read from the render's index and depth, not a tread)
    pc = PIECE["cutting"]
    K.plan_floor(lambda m, _p=0: G.mb(m, pc), [W((PLN.X_WALL - 2.0, n_s - 200.0)), W((bx + 2.0, n_s - 200.0)), W((bx + 2.0, n_s + 8.0)), W((PLN.X_WALL - 2.0, n_s + 8.0))],      # (8 past the cutting wall's top: its fringe was left in the plate)
                 lambda X, N: top_floor(X, N, GG.H_TOP + 2.0), top_floor, step=16.0)
    # ... and the top landing's west wall ends at the cutting's mouth: its corner stood over the shins of a walker on the
    # steps just west of it (5 spots, 3 to 6%). Two dressed quoins there, proud of the rock, in the same piece
    qx = float(PLN.X_WALL) + 2.0
    K.stones(mb("dressed", pc), [(qx, n_s - 47.0, HT - 122.0), (qx, n_s - 47.0, HT - 39.0)], [(92.0, 50.0, 84.0), (90.0, 46.0, 82.0)], [math.pi / 2, math.pi / 2],
             pick(rng, K.DRY_STONE, 2, 0.04), rng, chip=0.08)
    if weather.ON:
        # (the seventh pass) THE CUTTING'S NORTH SIDE, FACED. The module's wall stands 40 back under the landing's floor, and that
        # floor's edge is cut on a grid: behind the last treads there was a ragged black slot. Two courses of dressed blocks flush
        # with the opening, the upper one's tops a hair over the floor's edge
        rf, x0, length = np.random.default_rng(317096), float(PLN.X_WALL), float(bx - PLN.X_WALL)
        for z0, z1, count in ((HT - 158.0, HT - 70.0, 2), (HT - 69.0, HT + 2.0, 3)):
            w = length / count
            K.stones(mb("dressed"), [(x0 + w * (k + 0.5), an + hw + 24.0, (z0 + z1) / 2) for k in range(count)], [(w - 3.0, 52.0, z1 - z0)] * count, 0.0,
                     pick(rf, K.DRY_STONE, count, 0.04), rf, chip=0.02)
    # THE WINCH FLIGHT'S WEST SIDE: the rim's face over the ledge stops a hand short of the flight's flank (a cliff's
    # line is drawn in at its ends) and the far air showed through, a pale strip from the rim to the ledge. Rock behind it
    wfx = float(PLN.WINCH_FLIGHT[0][0]) - 130.0
    A.box(mb("rock"), (wfx - 28.0, float(PLN.LEDGE_N) + 90.0, H0 + 172.0), (60.0, 120.0, 346.0), hexc("#8a8378"))
    # the winch flight: from the ledge (south) up north to the rim; the camera looks at its risers
    (fx, fn0), (_fx, fn1) = PLN.WINCH_FLIGHT[1], PLN.WINCH_FLIGHT[0]
    g2 = (fn1 - fn0) / FLIGHT_K
    t2 = H0 + (HR - H0) * (np.arange(FLIGHT_K) + 0.5) / FLIGHT_K
    for i in range(FLIGHT_K):
        nosing(rng, (fx, fn0 + i * g2 + 10.0), (1.0, 0.0), 236.0, float(t2[i]), riser=(0.0, -1.0))
    # the lip where the basket docks: the ledge's west lip south of the roller, in strokes (they load it at night)
    for n in (-1480.0, -1580.0, -1680.0, -1770.0):
        x = float(np.interp(n, [-1800.0, -1350.0], [-520.0, -570.0]))
        paint(rng, (x + 20.0, n, H0), (-0.11, 1.0), float(rng.uniform(50.0, 76.0)), 20.0)


# --------------------------------------------------------------------------- the top landing: the watch
WALL_TOP = HT + 300.0          # lower than the sentry's shoulder


def build_watch():
    """THE WINDBREAK (item 4): dry stone, an L on the plan's lines, every course level, a cap course; in its lee, hard
    against the back leg (inside the 80 the audit leaves along a cut), the sentry's stool squared to the wall, a horn
    on a peg, a tabard on two more with the darker square on its chest, the fire-pot cold. THE KERB STONES (item 6)
    begin here: along the top landing's lips and on east either side of the path. THE THISTLES (item 7)."""
    rng = np.random.default_rng(317093)
    wb = [tuple(map(float, p)) for p in PLN.WINDBREAK]
    # (two walls: the west leg 70 thick with its east face 11 inside the plan's cut: at 92 on the cut's line its inner
    # edge stood over the elbow of a walker beside it, the audit's one spot at 2.3%)
    # THE FOLLOW-UP: 300 high, not 410 (a dark doorway with the sentry in black inside it): low courses of stones of
    # very unequal length under a pale coping that stands well proud, each a wall's stream of its own
    rw = np.random.default_rng(3170933)
    K.dry_wall(mb, rw, [(wb[0][0] - 4.0, wb[0][1]), (wb[0][0] - 4.0, wb[1][1] + 20.0)], HT - 10.0, WALL_TOP, thick=70.0, course=36.0, stone=(55.0, 230.0), cap=30.0,
               cap_over=12.0, batter=0.05)
    K.dry_wall(mb, rw, [(wb[0][0] - 39.0, wb[1][1]), wb[2]], HT - 10.0, WALL_TOP, thick=92.0, course=36.0, stone=(55.0, 230.0), cap=30.0, cap_over=14.0, batter=0.05)
    face_n = wb[1][1] - 47.0                                                      # the back leg's south face
    # the stool: out of the wall's corner where the camera sees it, by the sentry, squared to the west leg (FRONT PIECE
    # 13: it stands on open floor)
    K.stool(mb, rw, (706.0, 318.0, HT), height=180.0, r=50.0, piece=PIECE["stool"])
    K.horn_on_peg(mb, rw, (716.0, face_n - 2.0, HT + 236.0), (0.0, -1.0), length=190.0)
    for x in (778.0, 898.0):
        B.tube(mb("wood"), [np.array([x, face_n + 6.0, HT + 276.0]), np.array([x, face_n - 30.0, HT + 280.0])], 6.0, pick(rw, K.POLE, 1, 0.05)[0] * 0.8, sides=5, rng=rw)
    K.tabard(mb, rw, (778.0, face_n - 24.0, HT + 274.0), (898.0, face_n - 24.0, HT + 274.0), drop=236.0)
    K.brazier(mb, rw, (1052.0, face_n - 60.0, HT), h=118.0, r=50.0, lit=False)
    # the kerb stones: the south lip, the lip's turn north-east, the west wall's top (the drop over the rim), and on
    # east either side of the path up the spur
    top_s, top_n, top_e, xw = float(PLN.TOP_S), float(PLN.TOP_N), float(PLN.TOP_E), float(PLN.X_WALL)
    low = (86.0, 56.0, 40.0)
    K.white_kerb(mb, rng, [(xw + 60.0, top_s + 26.0), (1290.0, top_s + 26.0), (top_e - 30.0, -262.0)], z=HT, spacing=128.0, size=low)
    K.white_kerb(mb, rng, [(xw + 28.0, top_s + 110.0), (xw + 28.0, PLN.Z_STEPS - PLN.STEPS_HW - 190.0)], z=HT, spacing=128.0, size=low)
    K.white_kerb(mb, rng, [(top_e + 40.0, -215.0), (2700.0, -190.0), (4300.0, -150.0)], z=HT, spacing=128.0, size=low)
    K.white_kerb(mb, rng, [(1150.0, top_n - 20.0), (top_e, top_n - 60.0), (2700.0, 330.0), (4300.0, 380.0)], z=HT, spacing=128.0, size=low)
    # the thistles: at the windbreak's two ends and behind it, and in numbers either side of the path going east
    r2 = np.random.default_rng(3170931)
    near_wall = [(wb[0][0] + 4.0, wb[0][1] - 44.0, HT), (wb[2][0] + 36.0, wb[2][1] - 8.0, HT), (wb[2][0] + 96.0, wb[2][1] + 22.0, HT), (xw + 14.0, 60.0, HT)]
    K.thistles(mb, r2, near_wall, size=(150.0, 215.0))
    far = []
    for _k in range(26):
        x = float(r2.uniform(top_e + 60.0, 3300.0))
        if r2.uniform() < 0.6:
            far.append((x, float(r2.uniform(400.0, 640.0)) + 0.03 * (x - top_e), HT - 4.0))
        else:
            far.append((x, float(r2.uniform(-236.0, -222.0)) + 0.02 * (x - top_e), HT - 4.0))
    far += [(1210.0, 640.0, HT), (1330.0, 655.0, HT), (1420.0, 630.0, HT)]              # behind the floor's back edge, east of the wall's end
    K.thistles(mb, r2, far, size=(150.0, 250.0))
    K.tufts(mb, r2, [(x + r2.uniform(-60, 60), n + r2.uniform(-20, 30), z) for (x, n, z) in far[::2]], size=(40.0, 80.0))


def build_mirror():
    """THE SIGNAL MIRROR (item 5; front piece 11): on the plan's spot, its head turned three quarters to the viewer
    (it looks back south-west along the Walk), the glass in the sun, a small red pennant on a staff behind it: THIS
    ROOM'S ONE FRESH RED. THE POST IS 800 TALL: at 560 the head stood across the chest and face of whoever arrives from
    the Spur Gate (arrival 2 is 580 north of the post and in its column: the head covers a walker there from 308 under
    its own foot up); at 800 its foot is over his hair. The pennant flies from a staff on the yoke's east arm, beside
    the glass and no higher than its top (tied to the post under the head it lay across that walker's face; over the
    head the frame from the mirror's look-at spot, rows 35 on, cut it). IT GLOWS (``kit.signal_mirror(glow=)``): lit, it
    is edge-on to the sun and came out of the grade near black."""
    rng = np.random.default_rng(317094)
    mx, mn_ = PLN.MIRROR
    m = K.signal_mirror(mb, rng, (float(mx), float(mn_), HT), height=800.0, aim=(-0.5, -0.87), tilt=12.0, size=(200.0, 230.0), pennant=(230.0, 68.0), staff=12.0, staff_side=140.0, glow=True, grey=ARGS["grey"],
                        red=ARGS["red"], glint=ARGS["glint"], piece=PIECE["mirror"])
    where("the mirror's glass", m["centre"])
    where("the pennant's staff head", m["top"])


# --------------------------------------------------------------------------- the rim
def build_rim():
    """THE RIM'S ROCK (item 9): bare, worn by old feet and by nobody lately: lichen has started on it, off the worn
    way and thickest toward the bank. And under the notches (item 1): the axe's chips, pale, still lying east of the
    post where they fell."""
    rng = np.random.default_rng(317095)
    way = [(-590.0, 1700.0), (-600.0, 600.0), (-480.0, -300.0), (-400.0, -900.0), (-100.0, -400.0)]
    C, R, Cc = [], [], []
    och, gry = hexc(K.LICHEN_OCHRE), hexc(K.LICHEN_GREY)
    tries = 0
    while len(C) < 90 and tries < 4000:
        tries += 1
        x, n = float(rng.uniform(-760.0, 520.0)), float(rng.uniform(-1120.0, 1650.0))
        if not bool(GG._inside(np.array([x]), np.array([n]), PLN.RIM)[0]):
            continue
        d = float(K.path_dist(np.array([x]), np.array([n]), way)[0])
        if d < 150.0 or rng.uniform() > min(1.0, d / 520.0):
            continue
        if (abs(n - PLN.Z_STEPS) < 240.0 and x > -160.0) or (abs(x - 20.0) < 190.0 and n < -840.0):       # the long flight's foot, the winch flight's cutting
            continue
        k = int(rng.integers(1, 4))
        for _j in range(k):
            C.append((x + rng.normal(0, 26), n + rng.normal(0, 26), HR - 3.0))
            R.append(float(rng.uniform(12.0, 34.0)))
            Cc.append(K.lerp(och if rng.uniform() < 0.3 else gry, hexc("#b9b2a5"), 0.5) * rng.uniform(0.9, 1.06))
    K.pads(mb("moss"), np.array(C), np.array(R), 1.6, UP, np.array(Cc), rng, lump=0.4, rings=3, segs=8)
    px, pn = PLN.POST
    chips = np.array([(px + 64.0 + abs(rng.normal(0, 46)), pn + rng.normal(0, 44), HR - 1.0) for _ in range(22)])
    K.pads(mb("wood"), chips, rng.uniform(5.0, 12.0, len(chips)), 2.0, UP, pick(rng, K.HAND_WORN, len(chips), 0.05) * 1.08, rng, lump=0.5, rings=3, segs=6)
    # ONE CUT ROPE WHERE THIS CAMERA SEES ITS END (the follow-up, item 5; the module's two hang down a face that looks
    # away): from the post's lower lashing off its south-west side, over the lip south of the post, hanging 190 in the
    # open against the gorge's dark, cut square
    if ARGS["rope"] > 0:
        a0 = np.array([px - 40.0, pn - 22.0, HR + 162.0])
        over = np.array([px - 96.0, pn - 70.0, HR + 6.0])
        K.rope_run(mb, rng, [a0, (a0 + over) / 2 - UP * 30.0, over], r=7.0, piece=PIECE["anchor"])
        K.cut_rope(mb, rng, over + np.array([-16.0, -4.0, -20.0]), 190.0, r=7.5, wind=(-0.6, -0.3, 0.0), sway=0.05, clean=True, lead=[over, over + np.array([-12.0, -3.0, -4.0])])
    # the path's plant in the joints of the gorge's face and the bank, none on a floor
    far, bank = G.faces["far"], G.faces["bank"]
    for (face, x, n, h, size, spike) in ((far, -560.0, -500.0, HR - 190.0, 54.0, 0.0), (far, -640.0, 300.0, HR - 260.0, 50.0, 100.0),
                                         (bank, -150.0, 200.0, HR + 230.0, 52.0, 0.0)):
        sx, sn = W((x, n))
        q, nn = GG.on_face(face, sx, sn, h - GG.SHIFT[2])
        K.waxy_rosette(G.mb, rng, q, nn + UP * 0.45, size=size, spike=spike)


# --------------------------------------------------------------------------- the light
def build_lights():
    K.sunlight(S, lift=GG.SUN_LIFT)
    if ARGS["cloud"] > 0:
        # ONE cloud's shadow, on the big cliff under the top landing (the brief: the bottom right, the blockout's
        # weakest part). On a wall that looks south the ellipse is sheared by the sun: a point of the wall z up lies
        # 0.385 (z + 250) north of its middle, so it is full from 180 up (620 under the lip) down, fades out to the lip,
        # and the top landing's floor is outside it; the ledge is outside it; its west edge fades over the rim's
        # south-east corner (east of 350): a cloud's edge, with lit rock round it
        K.cloud_shadow([(1300.0, -1069.0, -200.0, 520.0, 300.0, 0.85 * ARGS["cloud"])], sun=SUN_DIR, edge=0.45, ragged=0.22)
    if ARGS["fill"] > 0:
        # the faces that look east and south-east over the open Mist (the ledge's east lip, the cliff's turns): one
        # soft light in the Mist's colour from out over it, low
        S.area("MistFill", (1300.0, -3300.0, -800.0), 1500.0, colour=(0.84, 0.86, 1.0), power=1000.0 * ARGS["fill"], aim=(-0.35, 0.7, 0.62))
    if ARGS["lee"] > 0:
        # THE WINDBREAK'S LEE is in the west leg's shadow (the wall stands between the sun and the sentry as it stands
        # between her and the wind). What lights a lee: the open sky over it and the sunlit floor before it. One soft
        # light for each, small, over the lee only: pale blue from above and south, warm from low before it
        S.area("LeeSky", (860.0, 150.0, HT + 900.0), 500.0, colour=(0.8, 0.88, 1.0), power=1500.0 * ARGS["lee"], aim=(-0.1, 0.38, -0.92))
        S.area("LeeBounce", (880.0, 60.0, HT + 40.0), 420.0, colour=(1.0, 0.9, 0.76), power=500.0 * ARGS["lee"], aim=(-0.15, 0.9, 0.4))
    if ARGS["sky"] > 0:
        # the gorge takes little sky: a weak blue light from high in it, looking down (the Shrine's own)
        p = G.to_scene(np.array([GG.FAR_POST[0] - 600.0, GG.FAR_POST[1] + 1300.0, 1900.0]))
        S.area("GorgeSky", tuple(float(v) for v in p), 800.0, colour=(0.5, 0.62, 1.0), power=2600.0 * ARGS["sky"], aim=(0.0, 0.0, -1.0))


def main():
    # (the scale pass: the Shrine's flight and the Windpipe's mouth, drawn as that room draws them. They were closed here,
    # and the shelf under the saddle had no way down to it and no door)
    G.near_rock(faces=NEAR_FACES)
    G.flight()
    # the top landing's south-west corner: its low west wall ended over the rim in a hanging rag of the mesh. A square pier
    xw, ns = GG.X_WALL, GG.from_watch((0.0, float(GG.WP.TOP_S)))[1]
    # of the bed's blocks stands over it (inside the kerb's line; the rim's floor runs 50 on in front of it)
    rng, edges = G.rng(95), np.array([GG.H_RIM - 14.0, GG.H_RIM + 132.0, GG.H_RIM + 226.0, GG.H_RIM + 352.0, GG.H_TOP - 4.0])
    K.stones(G.mb("rock", PIECE["pier"]), [(xw - 14.0 + rng.uniform(-4, 4), ns + 34.0 + rng.uniform(-5, 5), (a + b) / 2) for a, b in zip(edges[:-1], edges[1:])],
             [(142.0 + rng.uniform(-6, 8), 168.0 + rng.uniform(-6, 8), b - a - 5.0) for a, b in zip(edges[:-1], edges[1:])], rng.normal(0, 0.02, 4),
             pick(rng, K.LIME_BEDS, 4, 0.04), rng, chip=0.05, top=1.04)
    G.cleft(beds=SlabBeds)
    G.far_rock(high=THIN, steps=LONG, hang=HANG, high_face=HARD_WALL, faces=FAR_FACES, floor=FLOOR)
    # (the hanging cliff's first 60 lie inside the winch flight's east side: at the rim's height they were a block of
    # the terrace standing in the stair, the owner's "terrace peeking out"; there the face tops at the ledge)
    G.far_east(east=THIN_HANG, top=lambda x, n: np.where(np.asarray(x, float) < GG.X_LEDGE_E + 1.0, GG.H_LEDGE, GG.east_top(x, n)), hang=HANG, floor=FLOOR)
    build_east()
    G.near_bridge()
    G.far_bridge(notches=((0.72, -0.69), 230.0, 420.0, 7))      # on the side away from the gorge, turned to where this camera sees them
    G.rigging(basket_at=0.9)                  # the basket just off this room's lip (the brief, item 3)
    G.mist(value=MIST_VALUE, gorge=ARGS["gorge"], sea=SEA)
    build_shrine_far()
    build_flights()
    build_watch()
    build_mirror()
    build_rim()
    P = G.parts
    where("the Shrine's south post (its foot)", (GG.POSTS[0][0], GG.POSTS[0][1], GG.HS), shrine=True)
    where("the Shrine's north post (its head)", P["posts"][1]["head"], shrine=True)
    where("the stub's end", P["stub"]["at"](P["stub"]["length"], 0.0, 0.0), shrine=True)
    where("the pulley's hub", P["pulley"]["hub"], shrine=True)
    where("the winch's head", P["winch"]["hub"], shrine=True)
    where("the basket's spreader", P["basket"]["spreader"][0], shrine=True)
    where("the far post's head", P["far_post"]["head"], shrine=True)
    print("THE GAP in this room's lay: %.0f from the stub's end to this side's lip (a person is %.0f); the bridge's span %.0f" % (GG.gap()[0], K.PERSON, GG.gap()[1]))
    MATS = GG.materials(K.materials(), MIST_VALUE)
    weather.age(MATS)
    K.build(MBS, MATS)
    build_lights()
    (S.room.out / "lights.json").write_text(json.dumps({}, indent=1), encoding="utf-8")
    S.render()


main()

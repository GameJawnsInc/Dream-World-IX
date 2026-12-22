"""HG_LEDGE (31705) -- the Long Ledge, the ART PASS: a shelf along a cliff with nothing under it. THE TEST OF THE CLIFF.

    py studies/aerie-campaign/artpass/art.py render --room ledge [--spp 160] [--res 100] [--cloud 1] [--fill 1]
    py studies/aerie-campaign/artpass/art.py dry    --room ledge --scale 4 --npz        (no Blender: the composition)
    py studies/aerie-campaign/artpass/art.py window --room ledge --walk 14              (what the game shows from where)

Same camera (out/ledge/cam.json: "ext_wide", pitch 28, 768 x 448, the game shows 398 x 224 of it), same ground plan
(plans/ledge.py: the west landing at 200, the plank walk down to 0, the stringer over the cleft, the bare shelf up to the
east landing at 300, both doors, the four look-at spots, the two jump markers). Only the picture changes. No lamps.

THE GAME'S WINDOW DECIDED THE COMPOSITION (``art.py window``; the README has the table). From anywhere on this floor
the game shows canvas rows 69 to 362 and no others. So:
  - THE MIST CANNOT BE "THE BOTTOM OF THE PICTURE, FAR BELOW". The lowest row the game ever shows (353, from the west
    landing's lip) looks at the face 600 under that lip, and 1,300 under the planks in the bay behind it; a sea 4,000
    down is 160 rows under the canvas. What the game CAN show is the face going into the Mist: so the rock goes into
    the Mist's own colour by canvas row (FADE_ROWS: all of it by row 346, whatever its height) and by depth (FADE_Z),
    a bank of the Mist lies in the bay and in the cleft's floor at NEAR (its swells are seen in the cleft under the
    stringer, rows 250 to 300, and at the bottom of the frame from the west landing), and the open sea at FAR is seen
    only through the cleft's notch, 18,000 and more away
  - THE CLEFT'S TOP is where the game can see it: a notch over a sill of jammed rock 1,800 behind the stringer, canvas
    rows 76 to 140, with the far Mist going into the sky's colour and one far pinnacle in it. (This camera's horizon is
    88 rows above the canvas: no pixel of this picture is sky. The notch's top is the far Mist paling to the horizon's
    colour, the nearest honest thing.)
  - nothing the brief ranks is drawn above row 80 or below row 345

THE LAND. The plan's floor is untouched; the rock round it is drawn again:
  - the cliff is ONE sheer face and THE SHELF IS ONE BED STANDING PROUD OF IT (kit.shelf_profile): under the lip the bed's
    own edge, then the face 140 to 240 further back, in the bed's real shadow (the campaign's sun rakes a south face: 200
    of overhang is 500 of shadow). "With nothing under it"
  - the upper walls stand on the floor's back edge in the path's bedding (kit.gale_strata: beds of unequal thickness,
    proud beds that overhang, master joints, flutes in patches, rain stains). East of the cleft ONE SHEER WALL along
    the bare shelf (it looks south-west: the brightest wall, and where the cloud's shadow lies) and behind the east
    landing. West of the cleft THE MASSIF STANDS BACK ON A TERRACE (THE SUN, below): a low wall behind the west
    landing and the plank walk (640 high: 440 over the landing), the terrace on it, the high wall along the terrace's
    back, and a tower of the full cliff by the cleft, its south-west flank standing on the terrace
  - the cleft runs straight away from the camera (its axis is the sight line), so both walls show, and its head is the
    sill with the notch over it

THE SUN (STYLE.md fixes its compass direction; this room lowers it 8 degrees of the 10 it may). The brief says "sun from
the lower left on a south-facing cliff: the whole face is lit" and "the light stays on the plank walk, on the broken
bridge's pale wood". But the plank walk runs north-east along a wall that looks SOUTH-EAST, and the sun travels
east-north-east: that wall looks away from the sun, and at the cliff's full height it throws its shadow across the
whole walk, the cleft's mouth and the bridge (the first test renders: everything west of the cleft in shade, lit only
by the fill). A ray to the walk's middle climbs 2.7 for each unit it goes in behind the wall's foot. So the west massif
is a low wall with a terrace on it: the ray clears the low wall's top and passes over the terrace, the high wall
stands along the terrace's back running east-west (it looks south: lit, raked), and the rays to the walk and the bridge
travel away from it. What is left in shade is the low wall itself (the lit planks and rail stand against it) and a
strip of the deck along its foot. Nothing of the floor moved.

THE BRIEF (brief/ledge.md) in its own order:
  1. the rock: above
  2. the drop: the faces under the lips in the bed's shadow, then into the Mist's colour; a pinnacle standing out of
     the bank in the bay under the plank walk's first third; a wisp climbing the west landing's east face beside it
  3. the cleft: blue-black, its walls going into the Mist's colour AS A GORGE HOLDS IT (deeper and bluer: the rock
     material's second fade colour), the bank of Mist in its floor, the notch at its top
  4. the fallen bridge (kit.broken_span, hanging_timber, dangling_plank): the north stringer still across with the
     stubs of the boards on it under the walkable strip; the south one hanging into the cleft by its last peg from the
     shelf's prow; a plank dangling from the plank walk's broken end; claw scores across the last boards and the
     stubs (kit.claw_scores); one grey feather lying on a pale board (kit.feather)
  5. the plank walk (kit.plank_walk): sloping from 200 to 0, boards on runners on joists driven into the bay's wall,
     struts raking back under the shelf bed, an iron-capped peg in the wall over each joist; four newer boards; the
     rope rail on the drop side (front piece 10, kit.rope_rail), the blue rag on its first post
  6. the bare shelf: the bed's own surface, clean, grit along the wall's foot (kit.grit) and nothing else
  7. the waxy plants (kit.waxy_rosette) in the joints of the east wall, the look-at one the largest; cushion tufts on
     the high ledges
  8. the cairn on a rock bench behind the east landing's floor, a stick in its top, the blue rag streaming
  and what the birds leave (kit.bird_lime): under the terrace's lip on the low wall behind the plank walk, on the
  tower, and under three beds' feet inside the cloud's shadow (white on sunlit limestone does not show)

THE STRONGER PASS (one final). In the game's frames the cleft's head read as A STAIR climbing to a pass (the sill's face,
its beds lit on top and dark under, between the ledges on both walls): it goes into the gorge's deep Mist now just under
its saddle, as do the cleft's walls toward its head and the whole slot below DEEP_Z (head_fade, head_where: the slot runs
down blue from the notch to the frame's foot). Every face of the path's bedding takes slabs() (square beds, square
master joints with planar piers; the rain stains a little longer and darker): the east wall and the tower read as rolls
and stacked pillows. The bank in the bay is in swells (FOOT_R, SEA_SWELL, SEA), held plain where it sinks into the slot
and in front of its mouth. ``--slab 0 --form 0 --sill 0 --rain 0`` gives back the fourth pass's.

THE FADE IS SET PER VERTEX AFTER kit.cliff HAS BUILT A FACE (``lower_face``): the kit's ``cliff(mist=)`` fades by height
alone, and here a lip near the camera must be gone by the same canvas row as the bay's wall 1,000 further off. The
face is built into a batch of its own, its uv (which glow, how far gone) written from each vertex's canvas row, depth
and place in the cleft, and then added to the scene's rock. Nothing in the kit's cliff is changed.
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

A, B = K.A, K.B
hexc, pick = B.hexc, B.pick
UP = K.UP
sm = K.smooth

ARGS = {"cloud": 1.0, "fill": 1.0, "mist": 0.0, "lime": 1.0, "sun": -8.0, "cleft": 1.0,
        # the stronger pass (0 gives back the fourth pass's): the rock in square slabs, the bank in swells, the cleft's head
        # gone into its Mist (no stair), the rain stains as runs (``rain`` scales them: 1 is the stronger pass's)
        "slab": 1.0, "form": 1.0, "sill": 1.0, "rain": 1.0}
_argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for _i in range(0, len(_argv) - 1, 2):
    if _argv[_i].lstrip("-") in ARGS:
        ARGS[_argv[_i].lstrip("-")] = float(_argv[_i + 1])

S = BB.Stage("ledge")
PLN = S.room.plan()                 # the plan module
PL_ = PLN.P
PIECE = {name: pid for pid, (name, _foot) in S.plan.pieces.items()}
HW, HE = PLN.H_WEST, PLN.H_EAST     # the two landings: 200 and 300; the stringer is 0
EYE, EYE_UP = (0.0, -5032.0), 2676.0
TOP = 2500.0                        # the upper walls' top: over the canvas's top row everywhere
TERR = 640.0                        # the west massif's terrace: one bed's top, level, 440 over the west landing
FOOT = -1750.0                      # the lower faces' foot: under the bank of Mist
NEAR, SWELL = -1350.0, 90.0         # the bank of Mist in the bay (sunk SINK into the cleft: sink_of)
FAR, FAR_SWELL = -4000.0, 340.0     # the open sea, seen only through the cleft's notch
MIST_VALUE = ARGS["mist"] or 0.93   # the Mist's colour, scaled so that this room's grade lands it on the palette's (measured)
FADE_ROWS = (345.0, 385.0)          # rock is itself above the first canvas row and wholly the Mist's colour from the second (302, 342 until the
                                    # seventh pass, which paints the cloud over it: gone that soon it was a flat pale band under each lip)
FADE_EAST = 12.0                    # ... and that many rows sooner east of the cleft (the east landing's window ends 25 rows higher)
FADE_Z = (-520.0, -1180.0)          # and by depth: itself above the first height, the Mist's from the second
OVER = 5.0                          # how far a floor laps the lip of the face below it
LAP = 30.0                          # the rock under the planks' back ends
LEDGE_B, LEDGE_C = 92.0, 50.0       # how far the upper wall's foot stands behind the lip: along the bay, in the cleft
SUN_LIFT = ARGS["sun"]              # the sun this many degrees lower (of the 10 a room may): it rakes a south face less, and a lip's shadow is shorter
_el = math.atan2(-K.SUN[2], math.hypot(K.SUN[0], K.SUN[1])) + math.radians(SUN_LIFT)
SUN_DIR = (float(K.WIND[0] * math.cos(_el)), float(K.WIND[1] * math.cos(_el)), -math.sin(_el))     # the way this room's sunlight travels
MBS = {}
FACES = {}


def mb(mat, piece=0):
    return MBS.setdefault((mat, piece), B.MB())


def floor_h(x, n):
    """The plan's own floor height (its ramps run on past the floor: the rock beside the walk takes them too)."""
    return np.asarray(PL_.height(np.asarray(x, float), np.asarray(n, float)), float)


_F = S.cam["ff9"]
_POS, _RT, _VT, _FW = (np.array(_F[k], float) for k in ("pos", "right", "vertical", "forward"))


def canvas(x, n, up):
    """World points -> (canvas column, canvas row), in game pixels (the room's own camera)."""
    rel = np.stack([np.asarray(x, float) - _POS[0], np.asarray(up, float) - _POS[1], np.asarray(n, float) - _POS[2]], -1)
    t = rel @ _FW
    return S.cam["range"][0] / 2.0 + S.cam["proj"] * (rel @ _RT) / t, S.cam["range"][1] / 2.0 - S.cam["proj"] * S.cam["k"] * (rel @ _VT) / t


# --------------------------------------------------------------------------- the land's lines (plan)
BD, BL = np.asarray(PLN.B_DIR, float), np.asarray(PLN.B_LEFT, float)       # along the plank walk; to its left (the wall)
DD, DL = np.asarray(PLN.D_DIR, float), np.asarray(PLN.D_LEFT, float)       # along the bare shelf; to its left (the wall)
B_LEN = float(np.hypot(PLN.B1[0] - PLN.B0[0], PLN.B1[1] - PLN.B0[1]))
DQ = [np.asarray(p, float) for p in PLN.D_QUAD]                             # the shelf: SW-west, SW-east, NE-east, NE-west
# the cleft: its axis is the camera's own sight line through the middle of its mouth, so both its walls show
CN = np.array([300.0, 600.0, 900.0, 1300.0, 1800.0, 2050.0])
CHW = np.array([445.0, 350.0, 270.0, 215.0, 175.0, 160.0])                 # its half width at the lips' level


def cleft_axis(n):
    return -565.0 - 0.106 * (np.asarray(n, float) - 300.0)


CW = [(float(cleft_axis(n) - hw), float(n)) for n, hw in zip(CN[1:], CHW[1:])]          # the west lip inside the cleft
CE = [(float(cleft_axis(n) + hw), float(n)) for n, hw in zip(CN[1:], CHW[1:])]          # the east lip
# the WEST lip, walked from the picture's left edge east along the landing's front, north up its east end, north-east
# under the planks' back ends, and north up the cleft's west wall past the sill: the drop is on its right all the way
LIPW = [(-3600.0, -1400.0), (-1850.0, -1400.0), (-1850.0, -800.0), (-990.0, 279.0)] + CW + [(-1010.0, 2500.0)]
# the EAST lip, walked from behind the sill south down the cleft's east wall, round the shelf's prow, along the shelf's
# front, down the east landing's west end and off east: the drop on its right
LIPE = [(-520.0, 2500.0)] + CE[::-1] + [(-123.0, 319.0), (float(DQ[0][0]), float(DQ[0][1])), (1462.0, -985.0), (1450.0, -1400.0), (3600.0, -1400.0)]
# the upper walls' feet: behind the landings' floors, a ledge's width behind the lips along the bay and in the cleft
_b0, _b1 = np.asarray(PLN.B_NW_A, float) + BL * (LEDGE_B - LAP), np.asarray(PLN.B_NW_END, float) + BL * (LEDGE_B - LAP)
UPW_BASE = [(-3600.0, -750.0), (-1980.0, -750.0), (float(_b0[0]), float(_b0[1])), (float(_b1[0]), float(_b1[1]))] + \
           [(x - LEDGE_C, n) for x, n in CW] + [(-1060.0, 2500.0)]
# THE WEST MASSIF STANDS BACK ON A TERRACE (see the header, THE SUN): a low wall on the old foot line as far as the
# tower's nose PN, the terrace on its top, the high wall along the terrace's back, and the TOWER: the full height of the
# cliff from PN to the cleft and up it, its south-west flank standing on the terrace
A_P = 900.0                                                                # how far along the bay's wall the tower's nose is
PN = _b0 + BD * A_P
LOW_W = [(-3600.0, -750.0), (-2900.0, -762.0), (-2400.0, -744.0), (-1980.0, -750.0), (float(_b0[0]), float(_b0[1])), tuple(PN + BD * 60.0),
         tuple(PN + BD * 60.0 + BL * 220.0)]                               # its end turns into the tower
HIGH_N = 140.0
_fl = PN + BL * ((HIGH_N - PN[1]) / BL[1])                                 # where the high wall's foot meets the tower's flank
HIGH_W = [(-3600.0, 172.0), (-2900.0, 124.0), (-2200.0, 166.0), (-1700.0, 134.0), (float(_fl[0]) + 200.0, HIGH_N), tuple(PN + BD * 450.0 + BL * 300.0)]
TOWER = [tuple(PN + BL * 1150.0), tuple(PN), (float(_b1[0]), float(_b1[1]))] + [(x - LEDGE_C, n) for x, n in CW] + \
        [(-1060.0, 2500.0), (-1300.0, 2900.0), (-2400.0, 3300.0)]
_d3, _d2 = DQ[3] + DL * 26.0, DQ[2] + DL * 26.0
UPE_BASE = [(-470.0, 2500.0)] + [(x + LEDGE_C, n) for x, n in CE[::-1]] + [(float(_d3[0]), float(_d3[1])), (float(_d2[0]), float(_d2[1])),
            (1700.0, -640.0), (1770.0, -556.0), (2060.0, -540.0), (2230.0, -610.0), (2480.0, -660.0), (3600.0, -680.0)]
UPE = [(1500.0, 3300.0), (-300.0, 2900.0)] + UPE_BASE
# the sill at the cleft's head: jammed rock from wall to wall, its top a saddle; over it the notch
SILL = [(-1090.0, 2012.0), (-900.0, 1976.0), (-750.0, 1960.0), (-600.0, 1976.0), (-410.0, 2012.0)]
# THE CAIRN IS DRAWN 300 EAST OF THE PLAN'S MARKER (the look-at zone is in front of the marker and the camera looks north:
# a player who stands in the zone's middle to press stood in front of the whole cairn, the stick and the rag behind
# the prompt over his head; the walk's frame showed it). The art pass drew it 118 east, inside the zone's east half,
# and he still covered it (his cloak is about 40 game pixels wide, 285 of plan); the third polish pass put it 300 east,
# just past the zone's east end: at his right shoulder from the zone's middle, against the lit wall east of the pier's
# shaded side. The marker and the zone are the plan's, untouched
CAIRN = (float(PLN.CAIRN[0]) + 300.0, float(PLN.CAIRN[1]) - 10.0)
# where feet go
WAYS = [[(-3600.0, -1080.0), (-2000.0, -1050.0)], [(float(PLN.D0[0]), float(PLN.D0[1])), (float(PLN.D1[0]), float(PLN.D1[1])), (2000.0, -1050.0), (3600.0, -1050.0)]]


def sill_top(x, n=None):
    # (the scale pass: its horns stood 300 over its middle, two black teeth in a V against the pale sea; now 90)
    return 150.0 + 90.0 * np.clip(np.abs(np.asarray(x, float) + 750.0) / 270.0, 0, 1) ** 1.6


def ways(X, N, width=150.0, core=50.0):
    d = np.minimum.reduce([K.path_dist(X, N, w) for w in WAYS])
    return np.clip(1 - (d - core) / width, 0, 1) * (0.6 + 0.8 * B.fbm(X / 210.0, N / 210.0 + 7, 2, 23))


def length_of(line):
    p = np.asarray(line, float)
    return float(np.sum(np.linalg.norm(np.diff(p, axis=0), axis=1)))


def s_near(face, x, n):
    return float(face.s[int(np.argmin(np.hypot(face.line[:, 0] - x, face.line[:, 1] - n)))])


def on_face(face, x, n, h, out=3.0):
    """The point on ``face`` nearest plan (x, n) at height ``h``, and the way the face looks there."""
    return face.at(s_near(face, x, n), h, out=out)


# --------------------------------------------------------------------------- going into the Mist (per vertex)
def gorge_of(V):
    """0 out in the open, 1 inside the cleft: there the Mist is in shade (STYLE.md: in gorges, hex 8e90ad)."""
    x, n = V[:, 0], V[:, 1]
    hw = np.interp(n, CN, CHW)
    return sm((n - 130.0) / 380.0) * sm(1.0 - (np.abs(x - cleft_axis(n)) - (hw + 80.0)) / 180.0)


def fade_of(V):
    """How far gone into the Mist's colour a point of the rock is: by its canvas row (so every lip, near or far, is gone
    by the same row of the picture) and by its depth."""
    _c, row = canvas(V[:, 0], V[:, 1], V[:, 2])
    by_row = sm((row - (FADE_ROWS[0] - FADE_EAST * sm((V[:, 0] - 200.0) / 900.0))) / (FADE_ROWS[1] - FADE_ROWS[0]))
    by_z = sm((FADE_Z[0] - V[:, 2]) / (FADE_Z[0] - FADE_Z[1]))
    return np.maximum(by_row, by_z)


# THE CLEFT'S HEAD (the stronger pass). In the game the sill's face, beds lit on top and dark under, stood in the slot from
# the stringer's row up to its saddle, and with the ledges along both walls it read as A STAIR climbing the cleft to a
# pass: a floor, so no depth. Now the sill is rock only just under its saddle and gone into the gorge's Mist below
# (HEAD_FADE under its top), and the cleft's walls toward its head go into it sooner too (HEAD_Z, from n HEAD_N on), so
# the slot runs on down into blue haze to its far end. ``--sill 0`` gives back the fourth pass's.
HEAD_FADE = (90.0, 480.0)            # the sill: itself to this far under its saddle, the Mist's from this far
HEAD_N = (900.0, 1500.0)             # the cleft's walls: from the first plan north on, fully from the second ...
HEAD_Z = (-160.0, -760.0)            # ... itself above the first height, the Mist's from the second
# and there it goes into the Mist a gorge holds, all the way (STYLE.md's hex 8e90ad), not a quarter of the way as the rest
# of the cleft does: at a quarter the slot's head was a pale corridor and the cleft no longer the picture's dark. The
# rock's second fade colour is that deep Mist, and everywhere else uv.x is a HEAD_K'th of what it was (the same colour:
# the mix is linear)
HEAD_K = 4.0 if ARGS["sill"] > 0 else 1.0


def head_fade(V):
    """How far gone into the Mist's colour a point is at the cleft's head (0 everywhere else, and with ``--sill 0``)."""
    if ARGS["sill"] <= 0:
        return np.zeros(len(V))
    x, n, z = V[:, 0], V[:, 1], V[:, 2]
    sill = sm((sill_top(x) - HEAD_FADE[0] - z) / (HEAD_FADE[1] - HEAD_FADE[0])) * sm((n - 1880.0) / 60.0)
    walls = sm((n - HEAD_N[0]) / (HEAD_N[1] - HEAD_N[0])) * sm((HEAD_Z[0] - z) / (HEAD_Z[0] - HEAD_Z[1])) * gorge_of(V)
    return np.maximum(sill, walls)


HEAD_DEEP = (-250.0, -1100.0)        # at the head the deep Mist's colour from the first height down to the second
DEEP_Z = (-1500.0, -2200.0)          # and anywhere in the cleft, from the first height down to the second (the slot's floor)


def head_where(V):
    """0..1: how much of the cleft's head, or of its depths, a point is in (its fade colour the gorge's deep Mist there:
    with the head alone deep, the sunk bank in the slot was deep far off and pale near, and read as a floor)."""
    if ARGS["sill"] <= 0:
        return np.zeros(len(V))
    head = np.maximum(sm((V[:, 1] - 1880.0) / 60.0), sm((V[:, 1] - HEAD_N[0]) / (HEAD_N[1] - HEAD_N[0])))
    # (at the head deeper as it goes down, from the rest of the cleft's colour where the rock goes into it: all of a piece,
    # the slot's head was one flat blue between its walls, a river in a gorge)
    head = head * sm((HEAD_DEEP[0] - V[:, 2]) / (HEAD_DEEP[0] - HEAD_DEEP[1]))
    deep = sm((DEEP_Z[0] - V[:, 2]) / (DEEP_Z[0] - DEEP_Z[1]))
    return np.maximum(head, deep) * gorge_of(V)


def gorge_uv(V, g=None):
    """uv.x of the rock: which fade colour (see HEAD_K)."""
    return np.maximum((gorge_of(V) if g is None else g) / HEAD_K, head_where(V)) * (1.0 - rise_of(V))


# (the scale pass: the slot's deep Mist ended on the bay's pale bank in a level line and two upright ones, a dark box standing
# in the Mist. The deep colour goes up into the bay's before it gets there, by the canvas row, so the slot has no foot)
RISE_ROWS = (262.0, 340.0)


def rise_of(V):
    """0..1: how far the cleft's deep Mist has gone back into the bay's colour, by the canvas row (0 above the bridge)."""
    _c, row = canvas(V[:, 0], V[:, 1], V[:, 2])
    return sm((row - RISE_ROWS[0]) / (RISE_ROWS[1] - RISE_ROWS[0]))


def lower_face(rng, line, top, **kw):
    """A face HANGING under a lip (kit.cliff), its shelf bed standing proud (kit.shelf_profile), and its going into the
    Mist written per vertex (see the header)."""
    corner, step = kw.pop("corner", 46.0), 18.0
    prof = K.shelf_profile(line, top, bed=kw.pop("bed", 118.0), back=kw.pop("back", (140.0, 240.0)), step=step, corner=corner, seed=int(rng.integers(99)))
    st = K.gale_strata(rng, HE - FOOT, length_of(line), z0=FOOT, profile=prof, proud=0.14, proud_out=(26.0, 60.0), flutes=0.3, out=(-20.0, 26.0),
                       band=(130.0, 420.0), rain=0.9, joint=(320.0, 1500.0), unjointed=0.3, joint_depth=16.0, joint_width=11.0, soft=0.25, cracks=1.8,
                       crack_step=30.0, sheer=0.8)
    st = slab_if(st)
    tmp = B.MB()
    f = K.cliff(lambda _m, _p=0: tmp, rng, line, FOOT, top, side="right", hang=True, st=st, batter=0.03, relief=22.0, facets=(300.0, 800.0), corner=corner,
                step=step, pin=42.0, lichen=0.12, streaks=0.6, shade=(60.0, -560.0, 0.55), **kw)
    V = np.concatenate(tmp.V).astype(float)
    if weather.ON and callable(top):
        # (the seventh pass) where the lip climbs, the face's rows ended in steps that stood out of the floor, a little saw
        V[:, 2] = np.minimum(V[:, 2], np.asarray(top(V[:, 0], V[:, 1]), float) - 2.0)
    mb("rock").add(V, np.concatenate(tmp.C), quads=np.concatenate(tmp.Q), uv=np.stack([gorge_uv(V), np.maximum(fade_of(V), head_fade(V))], -1), smooth=True)
    f.st = st
    return f


# --------------------------------------------------------------------------- the stronger pass: the rock in square slabs
# In the game every face read as ROUNDED ROLLS (the east wall over the bare shelf a stack of pillows, the tower the same):
# under kit.gale_strata's own beds is the village's profile, each bed leaning back, undercut over its lower quarter and
# worn round on top. slabs() keeps the same beds, joints, colours, proud beds, flutes, master joints and profile (nothing
# more is drawn from any stream) and makes each bed's face square: a narrow dark parting at its foot, a small bevel at its
# top. (The Flag Stair's slabs(), copied, not imported, with the path's cliff's own terms kept; ``--slab 0`` the rolls.)
# Its rain stains run longer and darker (``--rain 0`` as before): the brief's dark runs from the ledges were faint stains.
RAIN_DARK, RAIN_LONG = 0.32 + 0.18 * ARGS["rain"], 1.0 + 0.7 * ARGS["rain"]


PIER = 300.0                          # how far a pier's step is held flat beside its master joint (slabs())


def slabs(st, notch=0.1, cut=34.0, bevel=8.0, rough=12.0):
    base = type(st)

    class Slabs(base):
        def offset(self, X, H):
            X, H = np.broadcast_arrays(np.asarray(X, float), np.asarray(H, float))
            k, p = self.bed(X, H)
            fb = self.B.fbm
            o = self.out[k] - cut * (1 - sm(p / notch)) - bevel * sm((p - 0.9) / 0.1)
            jd, blk, dep = self._joints(X, H, k, p)
            o = o + blk - self.jd * dep * np.clip(1 - jd / self.jw, 0, 1) ** 1.5
            o = o + rough * (fb(X / 110.0 + self.seed, H / 110.0, 4, 77) - 0.5) + 4.0 * (fb(X / 33.0, H / 33.0 + self.seed, 2, 5) - 0.5)
            # (GaleStrata's own, after the village's: the proud beds, the flutes, the master joints, the profile)
            if self.proud.any():
                o = o + self.proud[k] * self._there(X, k) * A.smoothstep(p / 0.07) * (1 - 0.45 * A.smoothstep((p - 0.6) / 0.4))
            if self.fluted.any():
                o = o - self.flute_depth * self._flute(X, H, k, p)
            for (x0, h0, h1, lean, w, dep_, stp) in self._cracks:
                dx = X - x0 - lean * (H - 0.5 * (h0 + h1)) - 12.0 * np.sin(H / 170.0 + x0)
                win = A.smoothstep((H - h0) / 70.0) * A.smoothstep((h1 - H) / 70.0)
                # (a square groove, and the pier beside it a PLANE standing proud, its step held flat for PIER and then let
                # go: GaleStrata's groove is a round V and its step falls away evenly over 520, so each block between two
                # master joints was a slope, a pillow in the raking light: the tower read as stacked boulders)
                o = o - dep_ * np.clip(1.6 * (1 - np.abs(dx) / w), 0, 1) ** 0.7 * win \
                    + stp * np.tanh(dx / 12.0) * np.clip(1 - np.maximum(np.abs(dx) - PIER, 0) / 260.0, 0, 1) * win
            if self.profile is not None:
                o = o + self.profile(X, H + self.z0)
            return o

        def colour(self, X, H):
            X, H = np.broadcast_arrays(np.asarray(X, float), np.asarray(H, float))
            c = A.Strata.colour(self, X, H)
            k, p = self.bed(X, H)
            if self.fluted.any():
                c = c * (1 - 0.2 * self._flute(X, H, k, p))[..., None]
            for (x0, h0, h1, lean, w, dep_, stp) in self._cracks:
                dx = X - x0 - lean * (H - 0.5 * (h0 + h1)) - 12.0 * np.sin(H / 170.0 + x0)
                c = c * (1 - 0.34 * np.clip(1 - np.abs(dx) / (w * 0.8), 0, 1) * A.smoothstep((H - h0) / 70.0) * A.smoothstep((h1 - H) / 70.0))[..., None]
            if self._rain:
                stain = np.zeros(X.shape)
                wob = 12.0 * np.sin(H / 130.0)
                for (x0, kb, w, ln, a) in self._rain:
                    top = float(self.floor_of(kb, np.array([x0]))[0])
                    ln = ln * RAIN_LONG
                    m = (np.clip(1 - np.abs(X - x0 - wob) / w, 0, 1) * A.smoothstep((top - H) / 26.0) * np.clip(1 - (top - H) / ln, 0, 1)
                         * float(self._there(np.array([x0]), np.array([kb]))[0] > 0.25))
                    stain = np.maximum(stain, a * m)
                c = c * (1 - RAIN_DARK * stain)[..., None] + K.col("rock_shade") * (0.08 * stain)[..., None]
            return c
    st.__class__ = Slabs
    return st


def slab_if(st):
    """slabs() when the stronger pass's rock is on (``--slab 0`` gives back the fourth pass's rolls)."""
    return slabs(st) if ARGS["slab"] > 0 else st


def rounded(line, step, corner, side):
    """A line as kit.cliff rounds it, and the way a face on it looks (cliff's own arithmetic)."""
    P, _s = K._round_line(line, step, corner)
    T = np.gradient(P, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
    return P, np.stack([-T[:, 1], T[:, 0]], -1) * (1.0 if side == "left" else -1.0)


SILL_AIR = 0.42                       # how far gone into the gorge's Mist the sill is at its nearest


def put(tmp, mat, uv, value=1.0, piece=0):
    """A batch built aside, into the scene's own with a uv written from its vertices."""
    V = np.concatenate(tmp.V).astype(float)
    kw = dict(quads=np.concatenate(tmp.Q)) if tmp.Q else {}
    if tmp.T:
        kw["tris"] = np.concatenate(tmp.T)
    mb(mat, piece).add(V, np.concatenate(tmp.C).astype(float) * value, uv=uv(V), smooth=True, **kw)


# --------------------------------------------------------------------------- the faces
def build_faces():
    def rng(k):                                               # a stream to each face: changing one leaves the others as they were
        return np.random.default_rng(31705100 + k)

    def foot(x, n):
        return floor_h(x, n) - 14.0
    # ---- under the lips: the shelf's bed, the face in its shadow, the Mist
    FACES["loww"] = lower_face(rng(1), LIPW, floor_h)
    FACES["lowe"] = lower_face(rng(2), LIPE, floor_h)
    # ---- the upper walls. West: the low wall, the terrace on it, the high wall behind, the tower by the cleft
    BED = dict(band=(150.0, 520.0), out=(-24.0, 32.0), joint=(320.0, 1500.0), unjointed=0.3, joint_depth=16.0, joint_width=11.0, soft=0.25, flutes=0.42,
               flute_depth=22.0, cracks=2.2, crack_depth=50.0, crack_step=48.0, proud=0.2, sheer=0.8, rain=1.3, tones=0.14)
    Pa, Na = rounded(LOW_W, 18.0, 44.0, "right")
    fa = foot(Pa[:, 0], Pa[:, 1])
    BAT_A = 0.1
    sta = K.gale_strata(rng(13), TERR - float(fa.min()) + 20.0, length_of(LOW_W), z0=float(fa.min()), proud_out=(30.0, 60.0), **dict(BED, band=(110.0, 300.0), cracks=1.7, crack_step=14.0, crack_depth=22.0))
    sta = slab_if(sta)
    FACES["upw"] = K.cliff(mb, rng(3), LOW_W, foot, TERR, side="right", batter=BAT_A, relief=64.0, facets=(280.0, 860.0), corner=44.0, st=sta, lichen=0.12,
                           streaks=1.1, pin_top=54.0)
    FACES["upw"].st = sta
    # the high wall's beds keep the kit's hairline joints (the art pass jointed them 30 deep every 260 to 1000 against
    # "three plain slabs", and in the game the wall read as dressed blocks, a built wall: the fourth polish pass); its
    # relief is the master joints' piers, more of them
    stb = K.gale_strata(rng(16), TOP - TERR + 34.0, length_of(HIGH_W), z0=TERR - 14.0, proud_out=(40.0, 84.0), **dict(BED, crack_step=34.0, cracks=4.2,
                                  flutes=0.6, flute_depth=26.0))
    stb = slab_if(stb)
    FACES["uph"] = K.cliff(mb, rng(6), HIGH_W, TERR - 14.0, TOP, side="right", batter=0.12, benches=(1560.0,), bench_w=(80.0, 210.0), relief=112.0,
                           facets=(280.0, 860.0), corner=44.0, st=stb, lichen=0.12, streaks=1.1)
    FACES["uph"].st = stb

    def foot_c(x, n):                                         # the tower stands on the terrace along its flank, on the ledges elsewhere
        u = (x - PN[0]) * BL[0] + (n - PN[1]) * BL[1]
        v = (x - PN[0]) * BD[0] + (n - PN[1]) * BD[1]
        return K.lerp(foot(x, n), TERR - 14.0, sm((u - 30.0) / 40.0) * (v < 25.0))
    stc = slab_if(K.gale_strata(rng(17), TOP + 14.0, length_of(TOWER), z0=-14.0, proud_out=(40.0, 84.0), **BED))
    FACES["tower"] = K.cliff(mb, rng(7), TOWER, foot_c, TOP, side="right", batter=0.12, benches=(1820.0,), bench_w=(80.0, 200.0), relief=70.0,
                             facets=(320.0, 900.0), corner=96.0, st=stc, lichen=0.12, streaks=1.1)
    FACES["tower"].st = stc
    # the terrace: from the low wall's top edge back under the high wall's foot and the tower's flank
    v_a = (Pa[:, 0] - PN[0]) * BD[0] + (Pa[:, 1] - PN[1]) * BD[1]
    edge = (Pa - Na * (BAT_A * (TERR - fa) - OVER)[:, None])[v_a <= 55.0]

    def q(v, u):
        return tuple(PN + BD * v + BL * u)
    poly = [tuple(e) for e in edge] + [q(110.0, 150.0), q(110.0, 420.0), (-3600.0, 330.0)]

    def terr_col(X, N):                                       # (clean, as the bare shelf: see build_floors)
        _c, g = K.limestone_floor(X, N, pale=0.5, joints=0.8, seed=29, turn=9.0)
        c = K.lerp(K.floor_colour(X, N), K.col("rock_crack") * 1.3, (0.55 * g)[..., None])
        back = np.clip(1 - (K.path_dist(X, N, HIGH_W) - 10.0) / 70.0, 0, 1) * (0.4 + 0.9 * B.fbm(X / 19.0, N / 19.0 + 5, 2, 41))
        return c * (1 - 0.2 * np.clip(back, 0, 1))[..., None], g
    K.plan_floor(mb, poly, lambda X, N: TERR - 3.0 - 9.0 * terr_col(X, N)[1] + 10.0 * (B.fbm(X / 260.0, N / 260.0, 2, 53) - 0.5),
                 lambda X, N: terr_col(X, N)[0], step=16.0, mat="paving", uv=lambda X, N: np.zeros(np.shape(X) + (2,)))
    ste = slab_if(K.gale_strata(rng(14), TOP + 14.0, length_of(UPE), z0=-14.0, proud_out=(40.0, 84.0), **BED))
    FACES["upe"] = K.cliff(mb, rng(4), UPE, foot, TOP, side="right", batter=0.12, benches=(700.0, 1480.0), bench_w=(80.0, 210.0), relief=104.0,
                           facets=(300.0, 900.0), corner=44.0, st=ste, lichen=0.1, streaks=1.1)
    FACES["upe"].st = ste
    # ---- the sill at the cleft's head (a standing face from the Mist's bank up to a saddle; the notch is over it)
    P, Nn = rounded(SILL, 18.0, 60.0, "right")
    tp = sill_top(P[:, 0])
    bat = 0.07
    tmp = B.MB()
    sts = slab_if(K.gale_strata(rng(15), 500.0 - FOOT, length_of(SILL), z0=FOOT, proud=0.1, flutes=0.0, joint=(300.0, 900.0), unjointed=0.5, joint_depth=16.0, joint_width=11.0, band=(150.0, 420.0), cracks=3.0, sheer=0.6))
    K.cliff(lambda _m, _p=0: tmp, rng(5), SILL, FOOT, lambda x, n: tp, side="right", batter=bat, relief=40.0, facets=(160.0, 420.0), corner=60.0, st=sts,
            lichen=0.0, streaks=0.3, pin_top=70.0)
    V = np.concatenate(tmp.V).astype(float)
    # (the scale pass: it is 7,000 from the camera and in the gorge's shade: some of the Mist's air lies before all of it.
    # With none it was the blackest thing in the picture, at its far end)
    air = np.maximum(np.maximum(fade_of(V), head_fade(V)), SILL_AIR)
    mb("rock").add(V, np.concatenate(tmp.C), quads=np.concatenate(tmp.Q), uv=np.stack([np.maximum(gorge_uv(V), 0.6), air], -1), smooth=True)
    edge = P - Nn * (bat * (tp - FOOT) - OVER)[:, None]
    back = edge + np.array([0.0, 620.0])
    K.plan_floor(mb, [tuple(p) for p in edge] + [tuple(p) for p in back[::-1]], lambda X, N: sill_top(X) - 6.0 + 26.0 * (B.fbm(X / 90.0, N / 90.0, 2, 3) - 0.5),
                 lambda X, N: K.limestone_floor(X, N, seed=43, joints=1.0)[0] * 0.8, step=25.0,
                 uv=lambda X, N: np.stack([np.full(np.shape(X), 0.6), np.full(np.shape(X), SILL_AIR)], -1))
    rs = np.random.default_rng(317051)
    tmp = B.MB()
    K.rubble(lambda _m, _p=0: tmp, rs, [(x, 2030.0 + rs.uniform(0, 120), float(sill_top(x)) - 10.0) for x in (-900.0, -820.0, -700.0, -640.0, -560.0)], size=(46.0, 110.0))
    put(tmp, "rock", lambda V: np.stack([np.full(len(V), 0.6), np.full(len(V), SILL_AIR)], -1))


# --------------------------------------------------------------------------- the floors
def build_floors():
    loww, lowe = FACES["loww"], FACES["lowe"]

    def wall_dist(X, N):
        return np.minimum(K.path_dist(X, N, UPW_BASE), K.path_dist(X, N, UPE_BASE))

    # ---- west: the landing, the ledge under the planks' back ends, the ledge up the cleft's west wall
    # (the bare shelf's clean bed, as the east: in 'rock' its broad mottle came out of the paint-over as dark blotches)
    def west(X, N):
        w = ways(X, N)
        _c, g = K.limestone_floor(X, N, worn=w, seed=7, turn=16.0, joints=0.9)
        c = K.lerp(K.floor_colour(X, N, worn=w), K.col("rock_crack") * 1.3, (0.55 * g)[..., None])
        gr = np.clip(1 - (wall_dist(X, N) - 12.0) / 66.0, 0, 1) * (0.45 + 0.9 * B.fbm(X / 17.0 + 3, N / 17.0, 2, 37))      # grit and dust at the wall's foot
        return c * (1 - 0.2 * np.clip(gr, 0, 1))[..., None], g

    def west_z(X, N):
        under = sm((X + 1890.0) / 70.0)                           # east of the landing the rock is a board and a runner under the walk
        north = sm((N - 250.0) / 200.0)
        return floor_h(X, N) - 34.0 * under * (1 - north) - 22.0 * north - 10.0 * west(X, N)[1]
    poly = [tuple(p) for p in (loww.line + OVER * loww.nrm)] + [tuple(p) for p in K.offset_line(UPW_BASE, 130.0)[::-1]]
    K.plan_floor(mb, poly, west_z, lambda X, N: west(X, N)[0], step=12.5, mat="paving",
                 uv=lambda X, N: np.stack([np.zeros(np.shape(X)), 0.6 * np.clip(ways(X, N), 0, 1)], -1))

    # ---- east: the ledge down the cleft's east wall, the bare shelf (clean), the east landing
    # (the bare shelf is CLEAN: the kit's terrace colour in 'paving', unpaved, with the bed's own joints darkened into it.
    # The bare bed's colour in 'rock' is mottled: right for the west landing, where the Flag Stair's path comes in)
    def east(X, N):
        w = ways(X, N)
        _c, g = K.limestone_floor(X, N, worn=w, seed=19, turn=-22.0, joints=0.6)
        c = K.lerp(K.floor_colour(X, N, worn=w), K.col("rock_crack") * 1.3, (0.55 * g)[..., None])
        gr = np.clip(1 - (wall_dist(X, N) - 12.0) / 66.0, 0, 1) * (0.45 + 0.9 * B.fbm(X / 17.0 + 3, N / 17.0, 2, 37))
        return c * (1 - 0.2 * np.clip(gr, 0, 1))[..., None], g

    def east_z(X, N):
        north = sm((N - 380.0) / 160.0)
        return floor_h(X, N) - 22.0 * north - 9.0 * east(X, N)[1]
    poly = [tuple(p) for p in (lowe.line + OVER * lowe.nrm)] + [tuple(p) for p in K.offset_line(UPE_BASE, 130.0)[::-1]]
    K.plan_floor(mb, poly, east_z, lambda X, N: east(X, N)[0], step=12.5, mat="paving",
                 uv=lambda X, N: np.stack([np.zeros(np.shape(X)), 0.6 * np.clip(ways(X, N), 0, 1)], -1))


# --------------------------------------------------------------------------- the plank walk, its rail
def bay_face(x, n):
    """The wall behind the plank walk at plan (x, n): the low wall, or past its nose the tower."""
    return FACES["tower"] if (x - PN[0]) * BD[0] + (n - PN[1]) * BD[1] > 30.0 else FACES["upw"]


def wall_at(p, h):
    """The bay's wall at plan point ``p`` and height ``h`` (kit.plank_walk's pegs and struts): the wall over the deck,
    the face under the shelf bed below it."""
    f = bay_face(p[0], p[1]) if h >= float(floor_h(p[0], p[1])) - 8.0 else FACES["loww"]
    return f.at(s_near(f, p[0], p[1]), h)


# each strut its own (depth, shift along, kept): five alike read as a row of zigzags; the fourth snapped by what broke
# the bridge, its lower peg still in the wall
STRUTS = [(1.0, 0.0, 1.0), (0.78, 45.0, 1.0), (1.18, -40.0, 1.0), (0.92, 30.0, 0.42), (1.08, -25.0, 1.0)]


def build_walk():
    rng = np.random.default_rng(317052)
    G = K.plank_walk(mb, rng, PLN.B0, PLN.B1, PLN.HW_B, floor_h, start=150.0, end=B_LEN - 36.0, new=(0.2, 0.235, 0.47, 0.71), split=0.3, broken=250.0,
                     joist=250.0, wall=wall_at, struts=STRUTS)
    # the rope rail on the drop side (front piece 10): light posts, two ropes; its first post taller, the blue rag on it
    r0, r1 = np.asarray(PLN.RAIL[0], float), np.asarray(PLN.RAIL[1], float)
    p10 = PIECE["rail"]
    pts = [(float(p[0]), float(p[1]), float(floor_h(p[0], p[1]))) for p in (r0 + (r1 - r0) * t for t in np.linspace(0, 1, 9))]
    K.rope_rail(mb, rng, pts, height=292.0, spacing=228.0, ropes=(0.5, 0.92), post=(14.0, 10.0), sag=0.06, piece=p10)
    f0 = np.array(pts[0])
    B.tube(mb("wood", p10), [f0 - UP * 26, f0 + UP * 250 + (4.0, 2.0, 0.0), f0 + UP * 478 + (10.0, 5.0, 0.0)], [17.0, 14.0, 10.0], pick(rng, K.POLE, 1, 0.05)[0] * 0.92, sides=7,
           rng=rng)
    K.blue_rag(mb, rng, f0 + UP * 420 + (9.0, 4.0, 0.0), length=205.0, width=38.0, piece=p10)
    return G


# --------------------------------------------------------------------------- the fallen bridge
def left_deck(span):
    r = np.random.default_rng(317061)
    at, al, lf, L = span["at"], span["along"], span["left"], span["length"]
    w = mb("wood")
    ts = np.linspace(-60.0, L + 60.0, 11)
    bc = pick(r, K.OLD_BOARD, 1, 0.04)[0] * 0.9
    K.timber(w, [at(t, -40.0, -22.0 - 56.0) for t in ts], 86.0, 112.0, bc[None, :] * np.linspace(0.94, 1.06, 11)[:, None], rng=r)
    P0, Ln, Cl, Wd, Lv, Wv = [], [], [], [], [], []
    for k, s in enumerate(np.arange(38.0, L - 20.0, 73.0)):
        if k in (5, 6, 9):                                       # gone: two together, and one
            continue
        yaw = r.normal(0, 0.012)
        ac = lf * math.cos(yaw) + al * math.sin(yaw)
        c = pick(r, K.OLD_BOARD, 1, 0.05)[0] * r.uniform(0.92, 1.06)
        o, f = at(s, 0.0, -11.0 + r.uniform(-1.5, 2.0)), r.uniform(0.35, 0.65)
        north, south = 138.0 + r.uniform(-4.0, 4.0), r.uniform(88.0, 108.0)       # (the stringer's south edge is at 83)
        for dw, wd, short in ((-(1 - f) * 35.0, f * 70.0, 0.0), (f * 35.0, (1 - f) * 70.0, r.uniform(6.0, 22.0))):      # split along the grain, the two halves tight
            P0.append(o - ac * (south - short) + al * dw)
            Ln.append(north + south - short)
            Cl.append(c)
            Wd.append(wd)
            Lv.append(ac)
            Wv.append(al)
    B.planks(w, np.array(P0), np.array(Lv), np.array(Wv), np.array(Ln), np.array(Wd), 22.0, np.array(Cl), taper=1.0, rng=r)


def build_bridge(G):
    rng = np.random.default_rng(317053)
    c0, c1 = np.asarray(PLN.C0, float), np.asarray(PLN.C1, float)
    # the stringer that is left: the NORTH one, under the walkable strip's south half; the stubs of the boards on it
    # reach north nearly whole and south snapped (the south stringer tore them as it went)
    # (the scale pass) THE BOARDS THAT ARE LEFT ARE BOARDS. The kit's stubs were each two tongues up to 70 apart in length,
    # starting halfway over the stringer, with gaps between: from the camera a row of loose pickets, a torn edge. The
    # kit's are drawn and thrown away (its draws and its ``at`` are used below); the deck that is left is whole boards 70
    # wide laid tight, nailed over the stringer and past it, sawn to one line on the north, split off short on the
    # south, with two gaps where boards are gone. Its own rng
    span = K.broken_span(lambda _m, _p=0, _t=B.MB(): _t, rng, (c0[0] - 30.0, c0[1]), (c1[0] + 20.0, c1[1]), 0.0, beam=(86.0, 112.0), side=40.0, left=(108.0, 150.0), right=(46.0, 128.0),
                         keep=0.66)
    left_deck(span)
    # the south stringer: hanging into the cleft by its last peg, from the shelf's prow
    lowe = FACES["lowe"]
    peg, _n = on_face(lowe, float(DQ[0][0]) - 6.0, float(DQ[0][1]) - 4.0, -52.0, out=30.0)
    K.hanging_timber(mb, rng, peg, (-575.0, 135.0, -905.0), size=(80.0, 98.0), rope=190.0)
    # a plank dangling off the plank walk's broken end
    K.dangling_plank(mb, rng, G["at"](B_LEN - 60.0, -PLN.HW_B + 20.0, -64.0), cord=130.0, length=255.0, width=66.0, swing=17.0, turn=58.0)
    # two sheared post stubs where the bridge was anchored on the shelf's prow, and the peg holes' iron
    # (north of the walkable strip, on the cleft's ledge, and a short one at the prow's south corner: a stub ON the way
    # would stand in the plate with walkers drawn over it)
    for (x, n, tall) in ((-150.0, 356.0, 88.0), (float(DQ[0][0]) + 20.0, float(DQ[0][1]) + 16.0, 34.0)):
        p = np.array([x, n, float(floor_h(x, n)) - (22.0 if n > 330.0 else 0.0)])
        B.tube(mb("wood"), [p - UP * 12, p + UP * tall * 0.67 + (3.0, 2.0, 0.0), p + UP * tall + (9.0, -5.0, 0.0)], [19.0, 18.0, 9.0],
               pick(rng, K.OLD_BOARD, 1, 0.05)[0] * 0.86, sides=7, rng=rng)
    # THE BREAK WAS NOT ROT: deep parallel scores across the last boards of the plank walk and across the stubs
    K.claw_scores(mb, rng, G["at"](B_LEN - 330.0, -24.0, 0.0), -BL * 0.82 + BD * 0.57, z=lambda X, N: floor_h(X, N), count=3, length=250.0, gap=32.0,
                  width=14.0)
    K.claw_scores(mb, rng, span["at"](236.0, 40.0, 1.0), np.array([0.5, 0.87]), count=3, length=170.0, gap=27.0, width=13.0)
    # one grey feather, on a pale board by the scores
    s_new = max(s for s, new in G["boards"] if new)
    # (across the boards, not along one: a thing that crosses the planks' lines is seen; on the newest board, the palest)
    # (and FLAT: its tip 28 off the deck was a thing standing in the plate, and the audit flagged the three spots behind it)
    q = G["at"](s_new - 70.0, -64.0, 5.0)
    K.feather(mb, rng, q, q + np.array([BD[0], BD[1], 0.0]) * 178.0 - np.array([BL[0], BL[1], 0.0]) * 44.0 + UP * 4.0, width=0.3, cup=0.06)
    return span


# --------------------------------------------------------------------------- the cairn, grit, a keeper's leavings
def build_things():
    rng = np.random.default_rng(317054)
    # the cairn: flat stones stacked chest-high on a bench of rock behind the east landing's floor, a stick in its top
    cz = float(floor_h(*CAIRN))
    top = K.cairn(mb, rng, (CAIRN[0], CAIRN[1], cz), height=330.0, r=108.0, rag=False)
    tip = top + np.array([16.0, 4.0, 250.0])
    B.tube(mb("wood"), [top - UP * 70, top + UP * 100 + (6.0, 2.0, 0.0), tip], [9.0, 8.0, 5.5], pick(rng, K.POLE, 1, 0.05)[0] * 0.86, sides=6, rng=rng)
    # the rag streams ALONG the wall (east-south-east, the wall's own line here), knotted under the stick's tip: on the
    # campaign's wind it streamed north-east into the wall 60 behind, its tails were cut to a wedge at the knot, and
    # the wedge with its shadow on the wall read as an axe's head on a handle (the fourth polish pass)
    K.blue_rag(mb, rng, tip - UP * 64, length=215.0, width=38.0, wind=np.array([0.92, -0.38, 0.0]))
    K.rubble(mb, rng, [(CAIRN[0] - 190.0, CAIRN[1] + 26.0, cz), (CAIRN[0] + 172.0, CAIRN[1] + 40.0, cz)], size=(24.0, 44.0))
    # grit along the walls' feet: the bare shelf has nothing else on it
    upw, upe = FACES["upw"], FACES["upe"]
    for face, x0, x1 in ((upe, -90.0, 3000.0), (upw, -3000.0, -1960.0)):
        m = (face.line[:, 0] > x0) & (face.line[:, 0] < x1) & (face.line[:, 1] < 420.0)
        ss = face.s[m][::3]
        pts = [face.at(s, float(floor_h(*face.line[int(np.argmin(np.abs(face.s - s)))])) + 6.0, out=10.0)[0] for s in ss]
        pts = [(p[0], p[1], float(floor_h(p[0], p[1])) - 2.0) for p in pts]
        K.grit(mb, rng, pts, width=52.0, per=0.085, size=(4.0, 15.0))
    # the terrace: nothing but a few fallen blocks at the high wall's foot (the game shows it, nobody reaches it)
    K.rubble(mb, rng, [(-2700.0, 96.0, TERR - 6.0), (-2110.0, 120.0, TERR - 6.0), (-2040.0, 60.0, TERR - 6.0), (-1640.0, 84.0, TERR - 6.0)], size=(30.0, 74.0))
    # the west landing: two spare boards left against the wall's foot (somebody used to keep this path)
    w = mb("wood")
    for k, (x, ln) in enumerate(((-2420.0, 330.0), (-2392.0, 292.0))):
        p, nn = on_face(upw, x, -750.0, HW + 6.0 + 20.0 * k, out=22.0 + 30.0 * k)
        B.planks(w, [p + np.array([-ln / 2, 0.0, 0.0])], [np.array([1.0, 0.03 * k, 0.02])], [np.array([0.0, -0.5, 0.86])], [ln], [70.0], [22.0],
                 [pick(rng, K.OLD_BOARD, 1, 0.05)[0] * (0.96 - 0.06 * k)], rng=rng)


# --------------------------------------------------------------------------- plants, and what the birds leave
def build_life():
    rng = np.random.default_rng(317055)
    upw, uph, tower, upe, loww, lowe = (FACES[k] for k in ("upw", "uph", "tower", "upe", "loww", "lowe"))
    # the waxy rosettes, in the joints of the east wall above the bare shelf; the look-at one the largest
    px, pn = PLN.PLANT
    spots = [(px + 150.0, 250.0, 104.0, 230.0), (px - 430.0, 350.0, 60.0, 130.0), (px + 610.0, 430.0, 66.0, 150.0), (px - 690.0, 190.0, 44.0, 0.0),
             (px + 300.0, 700.0, 50.0, 0.0)]
    for (x, dh, size, spike) in spots:
        s = s_near(upe, x, float(np.interp(x, [DQ[3][0], DQ[2][0]], [DQ[3][1], DQ[2][1]])) + 30.0)
        fl = float(floor_h(*upe.line[int(np.argmin(np.abs(upe.s - s)))]))
        p, nn = upe.at(s, fl + dh, out=3.0)
        K.waxy_rosette(mb, rng, p, nn + UP * 0.45, size=size, spike=spike)
    # a few on the bay's wall above the planks, and two under the lips
    for (face, x, n, dh, size, spike) in ((upw, -1640.0, -500.0, 270.0, 58.0, 120.0), (tower, -1150.0, 190.0, 640.0, 50.0, 0.0),
                                          (upw, -2300.0, -750.0, 250.0, 54.0, 110.0)):
        p, nn = on_face(face, x, n, float(floor_h(x, n)) + dh)
        K.waxy_rosette(mb, rng, p, nn + UP * 0.45, size=size, spike=spike)
    for (face, x, n, dh) in ((lowe, 520.0, -420.0, -150.0), (loww, -2300.0, -1400.0, -160.0)):
        p, nn = on_face(face, x, n, float(floor_h(x, n)) + dh)
        K.waxy_rosette(mb, rng, p, nn + UP * 0.3, size=48.0, spike=0.0)
    # cushion tufts on the high ledges: a few, greyer than the kit's (on pale lit rock its own read as limes)
    grey_green = ["#8f937f", "#888c79", "#979b87", "#82867a"]
    for face in (uph, tower, upe):
        for j in range(len(face.benches)):
            for s in np.arange(200.0, face.s[-1] - 200.0, 420.0):
                p = face.ledge(j, s + rng.uniform(-120, 120), inset=rng.uniform(0.3, 0.7))
                if p is None or rng.uniform() < 0.45 or p[1] > 900.0:
                    continue
                K.cushions(mb, rng, [p + (rng.uniform(-30, 30), rng.uniform(-10, 10), 0) for _ in range(int(rng.integers(1, 3)))], size=(13.0, 27.0), colours=grey_green)
    # WHAT THE BIRDS LEAVE: white streaks under the perches on the proud beds' lips. White on sunlit limestone hardly
    # shows: the perches are on the bay's wall (it looks away from the sun) and under the cloud's shadow on the east wall
    if ARGS["lime"] > 0:
        # under the terrace's lip, on the low wall behind the plank walk: the perches are the lip itself
        m = (upw.line[:, 0] > -1800.0) & (upw.line[:, 0] < float(PN[0]) - 40.0) & (upw.line[:, 1] > -700.0)
        s0, s1 = float(upw.s[m].min()), float(upw.s[m].max())
        for f in (0.1, 0.34, 0.5, 0.74, 0.92):
            K.bird_lime(mb, rng, upw, s0 + (s1 - s0) * f + rng.uniform(-40, 40), TERR - 5.0, spread=rng.uniform(50, 90), count=(4, 8), length=(100.0, 300.0),
                        width=(10.0, 20.0))
        for face, lo, hi, zr, want in ((tower, -1290.0, -1060.0, (700.0, 1500.0), 2), (upe, 250.0, 1250.0, (620.0, 1500.0), 4)):
            m = (face.line[:, 0] > lo) & (face.line[:, 0] < hi) & (face.line[:, 1] < 360.0)
            if not m.any():
                continue
            lips = face.st.proud_lips(float(face.s[m].min()), float(face.s[m].max()), zr[0], zr[1], least=0.3, every=120.0)
            rng.shuffle(lips)
            took = []
            for (x, h, _pr) in lips:
                if len(took) >= want or any(abs(x - tx) < 260.0 and abs(h - th) < 200.0 for tx, th in took):
                    continue
                took.append((x, h))
                K.bird_lime(mb, rng, face, x, h + 4.0, spread=74.0, count=(4, 7), length=(110.0, 330.0), width=(10.0, 20.0))
        # and under three beds' feet on the east wall, where the cloud's shadow lies
        for x, want in ((420.0, 1010.0), (700.0, 800.0), (1000.0, 1180.0)):
            n = float(np.interp(x, [DQ[3][0], DQ[2][0]], [DQ[3][1], DQ[2][1]])) + 30.0
            h = float(upe.st.beds[int(np.argmin(np.abs(upe.st.beds + upe.st.z0 - want)))] + upe.st.z0)
            K.bird_lime(mb, rng, upe, s_near(upe, x, n), h + 4.0, spread=70.0, count=(4, 7), length=(110.0, 300.0), width=(10.0, 20.0))


# --------------------------------------------------------------------------- the Mist
SINK = 1100.0                                         # how far the bank sinks into the cleft from its mouth (the gap reads deep)


def sink_of(x, n):
    """0 out in the bay, 1 in the cleft: how much of SINK the bank takes at plan (x, n). From under the bridge's
    south edge north, between the lips: the bank at NEAR under the stringer was a floor a plank's length down."""
    x, n = np.asarray(x, float), np.asarray(n, float)
    hw = np.interp(n, CN, CHW)
    # (its edges ragged: straight ones, the light bay bank against the gorge's darker Mist behind its rim, drew a square
    # in the frame from the west landing's lip)
    rag = B.fbm(x / 340.0, n / 340.0 + 3.0, 2, 67) - 0.5
    return sm((n + 650.0 + 360.0 * rag) / 1250.0) * sm(1.0 - (np.abs(x - cleft_axis(n)) - (hw + 60.0) + 220.0 * rag) / 650.0)


# THE STRONGER PASS: the bank (puffs 520 and 230, crease 0.2, top 0.05, form 0.2, calm for 150 round every 300 of both
# lower faces' feet) was one flat lavender field in the bay in the game's frames from the west landing: the calm round
# the feet covered most of what the window shows, and what was left had no form. Calm for less round each foot, deeper
# swells (the level lowered so that it meets the rock where it did) and the puffs' sunward tops and lee creases stronger
# and larger (the Flag Stair's, whose bank is seen from as far); ``--form 0`` gives back the fourth pass's
FOOT_R = 70.0 if ARGS["form"] > 0 else 150.0
SEA_SWELL = 105.0 if ARGS["form"] > 0 else SWELL
# (the scale pass: in the picture those puffs, 260 to 650 across with creases as sharp as cracks, were banks of snow and
# boulders of it: wider swells, two thirds of the height, half the
# light and shade on them (finish's clarity doubles it), and every edge let go (soft()))
SEA = (dict(crease=0.42, top=0.2, form=0.42, puff=(1500.0, 620.0)) if ARGS["form"] > 0 else
       dict(crease=0.2, top=0.05, form=0.2, puff=(520.0, 230.0)))
PIN_BAY = ((-1330.0, -880.0), -140.0, 165.0)          # the pinnacle that stood in the bay (build_mist): (plan), its top, its radius at the foot
PIN_FAR = ((-2060.0, 15000.0), FAR + 1200.0, 330.0)   # (its top at canvas row 92: 16 rows inside the window from the stringer)   # the far one, in the notch


def soft(a, ku, kv):
    """A grid's array (rows, columns, ...) let go over ``ku`` rows and ``kv`` columns (a triangle's weights, its ends held)."""
    for axis, k in ((0, ku), (1, kv)):
        w = np.convolve(np.ones(k), np.ones(k)) / k ** 2
        pad = [(0, 0)] * a.ndim
        pad[axis] = (k - 1, k - 1)
        a = np.apply_along_axis(lambda q: np.convolve(q, w, mode="valid"), axis, np.pad(a, pad, mode="edge"))
    return a


def build_mist():
    rng = np.random.default_rng(317056)
    V_ = MIST_VALUE
    # ---- the bank in the bay and in the cleft's floor: small puffs (it is seen from 6,000 off), deeper and bluer inside
    # the cleft (STYLE.md: in gorges). Built into a batch of its own so the gorge's tint can be written into its colours
    feet = []
    for key in ("loww", "lowe"):
        f = FACES[key]
        for sv in np.arange(0.0, float(f.s[-1]), 300.0):
            q, _n = f.at(sv, NEAR + 1.75 * SWELL)
            if -2700.0 < q[0] < 2700.0:
                feet.append((float(q[0]), float(q[1]), FOOT_R))
    tmp = B.MB()
    sea = K.mist_sea(lambda _m, _p=0: tmp, rng, NEAR - 1.5 * (SEA_SWELL - SWELL), (-4400.0, -2700.0, 4400.0, 2150.0), eye=EYE, swell=SEA_SWELL, step=45.0,
                     feet=feet, towers=[(-640.0, 1250.0, 240.0, 130.0)], value=V_, **SEA)
    V = np.concatenate(tmp.V).astype(float)
    sk = sink_of(V[:, 0], V[:, 1])
    C = np.concatenate(tmp.C).astype(float)
    if ARGS["form"] > 0:
        cols = len(np.arange(-4400.0, 4400.0 + 45.0, 45.0))
        V[:, 2] = soft(V[:, 2].reshape(-1, cols), 5, 5).ravel()
        C = soft(C.reshape(-1, cols, 3), 4, 5).reshape(-1, 3)
        # (where it sinks into the cleft, and in front of the slot's mouth, it is held plain and low: the stronger swells'
        # lit tops, in the slot and across its foot, were a pale rim across the slot's foot again, the second polish
        # pass's square)
        x, n = V[:, 0], V[:, 1]
        mouth = sm(1.0 - (np.abs(x - cleft_axis(n)) - (np.interp(n, CN, CHW) + 150.0)) / 500.0) * sm((n + 1700.0) / 800.0)
        hold = np.maximum(mouth, sk)
        V[:, 2] = K.lerp(V[:, 2], sea["foot"], hold)
        C = K.lerp(C, np.broadcast_to(K.col("mist") * V_, C.shape), hold[:, None])
    V[:, 2] -= SINK * sk
    # (the gorge's tint goes with the sinking too: the bank darkens as it goes down, so its rim, seen against the deep
    # Mist behind it, is not a light edge round a dark square)
    g = np.maximum(gorge_of(V), sk ** 0.6)[:, None]
    # (and toward the cleft's head all the way into the gorge's deep Mist, as the rock there goes: head_where)
    tint = K.lerp(np.ones(3), K.col("mist_deep") / K.col("mist"), (0.25 + 0.75 * head_where(V))[:, None])
    g = g * (1.0 - rise_of(V))[:, None]
    mb("mist").add(V, C * (1 - g) + C * tint * g, quads=np.concatenate(tmp.Q), smooth=True)
    # ---- the open sea, through the notch: a level floor of cloud going into the sky's colour at the horizon (this
    # camera's horizon is above the canvas: the notch's top is the far Mist, 27,000 off)
    K.far_mist(mb, rng, FAR, (-13000.0, 2150.0, 9000.0, 58000.0), eye=EYE, swell=FAR_SWELL, feet=[(PIN_FAR[0][0], PIN_FAR[0][1], 2.0 * PIN_FAR[2])],
               cell=(4200.0, 7000.0), crease=0.3, top=0.2, thin=(16000.0, 42000.0), far=(19000.0, 30000.0), pale=0.9, haze="#b4c6d8", step=260.0, value=V_)
    # ---- one far pinnacle in the notch, cool and pale
    (x, n), top, r = PIN_FAR
    K.pinnacle(mb, rng, (x, n, FAR - 300.0), top, r, taper=0.2, sides=6, far=0.72, mist=K.mist_fade(FAR, FAR_SWELL, over=900.0), lean=(60.0, 0.0), segs=24,
               ledges=0.7, crown=0.15, beds=0.7, vapour=False, mat="rock_far")
    # (the scale pass: NO STACK IN THE BAY. The kit's pinnacle, 330 across, 1,200 high and waisted, was a robed figure standing in
    # the Mist. Stumps of the path's own beds in its place were a mason's drum, a hollow tooth and a barrel: alone in the Mist,
    # with nothing by it to size it, a small stack is always some object. It is drawn and thrown away, for the stream)
    (x, n), top, r = PIN_BAY
    K.pinnacle(lambda _m, _p=0, _t=B.MB(): _t, rng, (x, n, NEAR - 300.0), top, r, taper=0.16, sides=5, far=0.15, mist=(top - 500.0, top - 740.0), lean=(34.0, 10.0),
               segs=26, ledges=0.5, crown=0.0, beds=0.7, vapour=False, mat="rock_far")
    # ---- a wisp climbing the west landing's east face, under the planks (no walker can be behind it)
    loww = FACES["loww"]
    # (its top over the rows where the rock is still itself: a wisp against rock already gone into the Mist's colour is
    # not seen; narrow, or it is a patch of snow on the face)
    a, _n = on_face(loww, -1850.0, -1080.0, -1150.0, out=140.0)
    b, _n = on_face(loww, -1850.0, -950.0, -190.0, out=64.0)
    K.mist_climb(mb, rng, a, b, width=112.0, steps=10, colour=K.col("mist") * V_)
    # ---- the faces under the cleft's lips and the sill go on down past FOOT where the bank has sunk: plain sheets, all
    # of them gone into the Mist's colour (uv.y 1), from inside the faces' own feet
    lo, hi = FOOT + 80.0, NEAR - SINK - 900.0
    VV, QQ = [], []

    def sheet(P):
        P = np.asarray(P, float)
        k = len(VV) and sum(len(v) for v in VV)
        top = np.c_[P[:, 0], P[:, 1], np.full(len(P), lo)]
        bot = np.c_[P[:, 0], P[:, 1], np.full(len(P), hi)]
        VV.append(np.concatenate([top, bot]))
        m = len(P)
        QQ.append(np.array([(k + i, k + i + 1, k + m + i + 1, k + m + i) for i in range(m - 1)]))
    for key in ("loww", "lowe"):
        f = FACES[key]
        ss = np.arange(0.0, float(f.s[-1]), 20.0)
        P = np.array([f.at(sv, lo)[0][:2] for sv in ss])
        keep = sink_of(P[:, 0], P[:, 1]) > 0.0
        if keep.any():
            i0, i1 = int(np.argmax(keep)), len(keep) - int(np.argmax(keep[::-1]))
            sheet(P[max(i0 - 2, 0):min(i1 + 2, len(P))])
    Ps, _Ns = rounded(SILL, 18.0, 60.0, "right")
    sheet(np.concatenate([[(-1200.0, 2060.0)], Ps, [(-300.0, 2060.0)]]))
    V = np.concatenate(VV)
    mb("rock").add(V, np.full((len(V), 3), 0.5), quads=np.concatenate(QQ), uv=np.stack([gorge_uv(V, np.maximum(gorge_of(V), sink_of(V[:, 0], V[:, 1]))), np.ones(len(V))], -1),
                   smooth=False)


# the Mist in the cleft: a quarter of the way to its deep colour (the cleft's own shade does the rest: at three quarters
# the bank under the stringer was hex 737389 in the game's frame, and STYLE.md's Mist in a gorge is 8e90ad)
GORGE_TINT = K.lerp(np.ones(3), K.col("mist_deep") / K.col("mist"), 0.25)


def main():
    build_faces()
    build_floors()
    G = build_walk()
    build_bridge(G)
    build_things()
    build_life()
    if weather.ON:                                            # the seventh pass: grass and stones in the crack at each wall's foot
        G_ = weather.growth
        G_.along(K, mb, 3170501, FACES["upe"], floor_h, every=130.0, grass=0.62, cushion=0.18, stone=0.2, keep=lambda x, n: x > -60.0 and n < 40.0)
        G_.along(K, mb, 3170502, FACES["upw"], floor_h, every=130.0, grass=0.6, cushion=0.2, stone=0.2)
        G_.along(K, mb, 3170503, FACES["uph"], TERR, every=110.0, grass=0.6, cushion=0.25, stone=0.15)
    build_mist()
    MATS = K.materials()
    # this room's rock goes into the Mist as this room draws it, and inside the cleft into the Mist a gorge holds (uv.x)
    MATS["rock"] = K.mat_limestone("rock", mist=K.col("mist") * MIST_VALUE, far=K.col("mist") * MIST_VALUE * K.lerp(np.ones(3), K.col("mist_deep") / K.col("mist"), 0.25 * HEAD_K))
    MATS["rock_far"] = K.mat_limestone("rock_far", mist=K.col("mist") * MIST_VALUE, far=K.FAR_AIR * MIST_VALUE)
    weather.age(MATS)
    K.build(MBS, MATS)
    K.sunlight(S, lift=SUN_LIFT)
    if ARGS["cloud"] > 0:
        # ONE large cloud shadow across the east wall above the bare shelf: its middle 1,350 over the shelf, soft to the
        # shelf's own level, so the shelf, the bridge and the cairn stay in the sun
        c, _n = on_face(FACES["upe"], 640.0, -106.0, 1160.0)
        K.cloud_shadow([(float(c[0]), float(c[1]), float(c[2]), 520.0, 520.0, 0.9 * ARGS["cloud"])], sun=SUN_DIR, edge=0.45, ragged=0.22)
    if ARGS["fill"] > 0:
        # the bay's wall looks south-east, away from the sun: lit by the sky alone it is a flat dark. The Mist below is
        # a great pale floor: one soft light in its colour from out over the bay, low, looking up at that wall
        S.area("MistFill", (-620.0, -1250.0, -700.0), 1500.0, colour=(0.84, 0.86, 1.0), power=2600.0 * ARGS["fill"], aim=(-0.62, 0.52, 0.59))
    if ARGS["cleft"] > 0:
        # the cleft is 2,500 deep and takes almost no sky: its dark was neutral. A weak blue light from high in the slot,
        # looking down it: blue-black, as the brief has it
        S.area("CleftSky", (-640.0, 1050.0, 2100.0), 700.0, colour=(0.5, 0.62, 1.0), power=2600.0 * ARGS["cleft"], aim=(0.0, 0.0, -1.0))
    (S.room.out / "lights.json").write_text(json.dumps({}, indent=1), encoding="utf-8")
    S.sc.cycles.transparent_max_bounces = 32                  # the wisp is lumps behind lumps (kit.mist_climb; the stronger pass)
    S.render()


main()

"""HG_ROOST (31708) -- the Roost, the ART PASS: the Stormroc's ground. WHERE THE RED LAW TURNS.

    py studies/aerie-campaign/artpass/art.py render --room roost [--spp 160] [--res 100] [--cloud 1] [--fill 1]
    py studies/aerie-campaign/artpass/art.py dry    --room roost --scale 4 --npz        (no Blender: the composition)
    py studies/aerie-campaign/artpass/art.py window --room roost --walk 14              (what the game shows from where)
    blender -b --factory-startup -P artpass/roost.py -- --battle 1      (battle_arena.py: the scene SAVED for the
                                                                         Stormroc's battle map, out/stormroc_battle/)

Same camera (out/roost/cam.json: "ext_wide", pitch 28, 768 x 448, the game shows 398 x 224 of it), same ground plan
(plans/roost.py: the Hen's floor at 0, the mouth's passage, the shelf climbing east to the landing at 350, both doors,
the four look-at spots, the Stormroc's marker). Only the picture changes; one front piece is added (11, the ribcage).
No lamps. Nothing in kit.py is changed or added: the nests, the bones and the cloth are this scene's own.

THE GAME'S WINDOW (``art.py window``; the README has the table): rows 65 to 447 from somewhere, never rows 0 to 64.
From the floor's middle the window's top is row 117 to 135: about 1,000 over the floor at the back cliffs. So:
  - THE GREAT NEST'S PILLAR IS 820 HIGH, NOT THE PLAN'S 1,100 (plans/roost.py: PILLAR_H; the plan is not edited). At
    1,100 the nest's rim was canvas row 60: over the window from everywhere. At 820 the whole nest is in the window from
    its look-at spot, and its banners hang into the window from the Stormroc's marker
  - THE RED NEST IS DRAWN 160 EAST AND 140 SOUTH OF THE PLAN'S RED_SHELF, on the same step: east of the look-at zone, so
    the player's body does not cover it, and low enough to be in the window from the Windpipe's arrival
  - the cliffs are built 1,900 high and no more is spent above row 65

THE SUN IS THE CAMPAIGN'S, UNTILTED, AND IT DECIDED THE LAND (it travels east-north-east, 51 degrees up):
  - THE BUTTRESS (the Windpipe's rock, on the left) looks south-east, away from the sun: its face is in shade and it
    throws its shadow over the floor's west third (the brief: the party steps out of the cave into shade)
  - THE NOTCH. A sheer buttress shades the red nest too. The buttress ends 840 along its face from the mouth; past
    that it is a low shoulder stepping down (1,200, 900, 600) to the red nest's step, under the plane of the rays that
    reach the nest: the sun comes through the notch and lies on the red nest and its hanging cloth, and the look-at
    spot before it is just inside the shoulder's shadow (the brief: "just at the shadow's edge")
  - the back cliffs look south and are raked (a third of the floor's light); the bay's west wall is cut back on the
    slant the rays travel, so the pillar, the great nest and its two banners stand in full sun
  - WHAT THE SUN CANNOT DO: "the wall above the shelf in shade". That wall looks south and nothing stands between it
    and the sun. It is in ONE CLOUD'S SHADOW (STYLE.md allows it), placed on the wall, the shelf itself left lit

THE BRIEF (brief/roost.md) in its own order:
  1. the cliffs (kit.cliff, kit.gale_strata): beds, two benches of shelves, a nest on a shelf, old grey and new white
     under each (kit.bird_lime twice), a splash on the shelf
  2. the nests (``nest``): twigs laid round a bowl, cloth woven round the rim (undyed, sacking, Burmecian blue), flag
     lines hanging under three of them (kit.flag_fallen), blue washing. RED IN TWO ONLY
  3. the red nest: red strips woven through it, one long piece hanging down the step's face east of the look-at zone
  4. the great nest on its pillar: timbers, the lift basket's broken rim, the blue banner and the red, bones,
     feathers, the pink hull plank with its cream stripe
  5. the floor: bare bed, paler than the cliffs; claw scores fanning from the landing spot, a dust hollow, the ribcage
     (front piece 11) with the spear, the helmet and a horned skull beside it, long bones lying flat, grit in their lee
  6. the feathers: a person long, FLAT on the floor; none in the air
  7. the shelf to the east: the hanging cliff dark under it, fallen stones along its outer edge
  8. the mouth: the monks' squared jambs and a rough rock arch (as artpass/windpipe.py draws its far mouth), the
     buttress's beds over it (front piece 10: the face round and over the opening)
  9. the Mist in the gorge's head at the front right, a spire with a nest standing out of it (its top 450 UNDER the
     floor and 700 from any lip: nobody steps to it); the far sea over the low cliff at the top right, a far pinnacle,
     three birds as specks
THE RED (the palette's fresh red) GLOWS a little ('pane', as the Watch Steps' pennant): cloth that hangs on a face
looking south is lit at a third, and the grade took it to a dark brown. Measured in the README.
"""
import json
import math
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
import ringstones  # noqa: E402  -- the arch's ring, the Windpipe's far mouth's too

A, B = K.A, K.B
hexc, pick = B.hexc, B.pick
UP = K.UP
sm = K.smooth

BATTLE = "--battle" in sys.argv     # the Stormroc's battle map (battle_arena.py): the same scene saved, not rendered
RED_FIELD = 0.9                     # (the polish: the grade lifted the red to c81f22 at 1.0, a fifth over the palette; the battle map keeps 1.0)
ARGS = {"cloud": 1.0, "fill": 0.4, "mist": 0.0, "red": 1.0 if BATTLE else RED_FIELD, "grey": 0.2, "lime": 1.0, "flat": 0.0, "far": 0.0, "pin": 0.7, "gorge": 1.0, "bay": 1.0, "wisp": 1.0, "hard": 1.0, "part": 1.0, "fine": 1.0, "knee": 1.0, "weave": 1.0, "slab": 1.0, "back": 1.0, "ring": 1.0, "blocks": 1.0, "bounce": 1.0, "hang": 1.0, "perch": 1.0}
_argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for _i in range(0, len(_argv) - 1, 2):
    if _argv[_i].lstrip("-") in ARGS:
        ARGS[_argv[_i].lstrip("-")] = float(_argv[_i + 1])

S = BB.Stage("roost")
PLN = S.room.plan()
PL_ = PLN.P
PIECE = {name: pid for pid, (name, _foot) in S.plan.pieces.items()}
P10 = 0 if ARGS["flat"] else PIECE["mouth"]
P11 = 0 if ARGS["flat"] else PIECE.get("ribs", 0)
EYE = (0.0, -5032.0)
HE = float(PLN.H_EAST)
TALL = 2750.0                       # the buttress: over the camera's own height, so no sight line passes over it
TOPW = 1900.0                       # the back cliffs in the west: over the canvas's top row
FOOT = -2500.0                      # the hanging faces' foot: under the Mist
NEAR, SWELL = -2100.0, 90.0         # the Mist in the gorge's head at the front right
FAR, FAR_SWELL = -4000.0, 340.0     # the open sea, over the low cliff at the top right
MIST_VALUE = ARGS["mist"] or 0.86     # the bank in the gorge's head (at 0.93 its median was hex d8d4e8: over the band)
FAR_VALUE = ARGS["far"] or 0.7       # the far sea (at 0.93 with the kit's haze its median was hex e0e0f5: white)
STEP_H, BAY_H = float(PLN.RED_SHELF_H), 260.0
PILLAR_TOP = 820.0                  # (the plan's PILLAR_H is 1,100: see the header)
OVER = 5.0
SUN_DIR = tuple(float(v) for v in np.asarray(K.SUN, float) / np.linalg.norm(K.SUN))
SUNH = np.asarray(K.WIND[:2], float)          # the way the light travels over the ground
RED = K.lerp(hexc(K.ALX_RED), np.full(3, float(hexc(K.ALX_RED) @ np.array([0.2126, 0.7152, 0.0722]))), ARGS["grey"]) * ARGS["red"]
MBS = {}
FACES = {}


def mb(mat, piece=0):
    return MBS.setdefault((mat, piece), B.MB())


def floor_h(x, n):
    return np.asarray(PL_.height(np.asarray(x, float), np.asarray(n, float)), float)


_F = S.cam["ff9"]
_POS, _RT, _VT, _FW = (np.array(_F[k], float) for k in ("pos", "right", "vertical", "forward"))


def where(name, p):
    rel = np.array([p[0] - _POS[0], p[2] - _POS[1], p[1] - _POS[2]])
    t = rel @ _FW
    c = S.cam["range"][0] / 2.0 + S.cam["proj"] * (rel @ _RT) / t
    r = S.cam["range"][1] / 2.0 - S.cam["proj"] * S.cam["k"] * (rel @ _VT) / t
    print(f"AT {name}: ({p[0]:.0f}, {p[1]:.0f}, {p[2]:.0f}) -> column {c:.0f}, row {r:.0f}")


# --------------------------------------------------------------------------- the land's lines
MC, FD, FN = np.asarray(PLN.MOUTH_C, float), np.asarray(PLN.FD, float), np.asarray(PLN.FN, float)
PO = np.asarray(PLN.PASS_OUT, float)
FD3, FN3 = np.append(FD, 0.0), np.append(FN, 0.0)


def F(u, v=0.0):
    p = MC + FD * u + FN * v
    return (float(p[0]), float(p[1]))


def UV(x, n):
    dx, dn = np.asarray(x, float) - MC[0], np.asarray(n, float) - MC[1]
    return dx * FD[0] + dn * FD[1], dx * FN[0] + dn * FN[1]


M = PLN.M
W0, ARCH_S, ARCH_R = 205.0, 540.0, 330.0     # the opening: its half width, where the arch springs, the arch's rise (the Windpipe's far mouth)
U_END = 840.0                                # the tall buttress ends here along its face; past it the shoulder
# THE NOTCH: the rays that reach the red nest (PP: a point low on its step's face). Rock up-sun of it stays under them
PP = np.array([-800.0, 400.0])
NEST_R = (-840.0, 520.0)                     # the red nest, on its step (see the header)
QX, QN = float(PLN.PILLAR[0]), float(PLN.PILLAR[1])
RIBS = (-540.0, -1215.0)                     # the ribcage: north-east of the bones' look-at zone (front piece 11)
PERCH = (2150.0, -1650.0, -450.0)            # the spire in the gorge's head, and its top


NOTCH = 0.9


def gap_h(x, n):
    """The shoulder and the notch's floor: steps of 300 under the plane of the rays to the red nest (the rays climb 1.25;
    the steps 0.9: at 1.15 the hanging cloth was still in the shoulder's shadow, by a ray cast through the scene's meshes)."""
    d = (PP[0] - np.asarray(x, float)) * SUNH[0] + (PP[1] - np.asarray(n, float)) * SUNH[1]
    return np.where(NOTCH * d < 600.0, STEP_H, np.clip(300.0 * np.floor(NOTCH * d / 300.0), STEP_H, 1500.0))


def inside(x, n, poly):
    x, n = np.asarray(x, float), np.asarray(n, float)
    m = np.zeros(np.broadcast(x, n).shape, bool)
    p = np.asarray(poly, float)
    for (x0, n0), (x1, n1) in zip(p, np.roll(p, -1, axis=0)):
        c = ((n0 > n) != (n1 > n)) & (x < (x1 - x0) * (n - n0) / (n1 - n0 + 1e-12) + x0)
        m ^= c
    return m


_nw = PP + 330.0 * np.array([-SUNH[1], SUNH[0]])                         # the notch's north wall: a line the rays travel along
NW0, NW1, NW2 = tuple(_nw - SUNH * 2300.0), tuple(_nw - SUNH * 600.0), tuple(_nw - SUNH * 150.0)
STEP_FRONT = [(-1250.0, 210.0), (-1050.0, 310.0), (-750.0, 290.0), (-520.0, 305.0)]
STEPGAP = [F(U_END, -6.0), F(1470.0, -6.0)] + STEP_FRONT + [(-470.0, 320.0), (-470.0, 800.0), NW2, NW1, NW0]
BAY_FRONT = [(150.0, 350.0), (550.0, 380.0), (950.0, 390.0), (1250.0, 280.0), (1400.0, -100.0), (1500.0, -400.0)]
BAYP = BAY_FRONT + [(1520.0, 1480.0), (640.0, 1400.0), (600.0, 730.0)]
# the back cliffs' foot, west to east: the notch's north wall, behind the red step, along the floor's back, the bay's
# west wall ON THE SLANT THE RAYS TRAVEL, round the bay, down its east wall, behind the shelf and the landing
BACKL = [NW0, NW1, NW2, (-500.0, 760.0), (-470.0, 330.0), (-200.0, 338.0), (150.0, 358.0), (620.0, 720.0), (660.0, 1350.0), (1480.0, 1420.0), (1500.0, -380.0),
         (1575.0, -500.0), (2250.0, -500.0), (2380.0, -380.0), (3800.0, -380.0)]
LIP_A = [F(-700.0, -60.0), F(-700.0, PLN.FACE_V)] + [tuple(map(float, p)) for p in PLN.LIP] + [(1640.0, -884.0)]
LIP_B = [(1480.0, -925.0), (1600.0, -884.0), (2300.0, -900.0), (3800.0, -900.0)]


def ground_h(x, n):
    """What the cliffs stand on: the floor, the red step and the notch's steps, the pillar's ledge."""
    x, n = np.asarray(x, float), np.asarray(n, float)
    return np.where(inside(x, n, STEPGAP), gap_h(x, n), np.where(inside(x, n, BAYP), BAY_H, floor_h(x, n)))


def top_back(x, n=None):
    return np.interp(np.asarray(x, float), [-3000.0, 100.0, 600.0, 1500.0, 1700.0, 2100.0, 3800.0], [TOPW, TOPW, 1300.0, 1200.0, 1100.0, 1000.0, 950.0])


def length_of(line):
    p = np.asarray(line, float)
    return float(np.sum(np.linalg.norm(np.diff(p, axis=0), axis=1)))


def s_near(face, x, n):
    return float(face.s[int(np.argmin(np.hypot(face.line[:, 0] - x, face.line[:, 1] - n)))])


BED = dict(band=(150.0, 520.0), out=(-24.0, 32.0), joint=(320.0, 1500.0), unjointed=0.3, joint_depth=16.0, joint_width=11.0, soft=0.25, flutes=0.42,
           flute_depth=22.0, cracks=2.2, crack_depth=50.0, crack_step=34.0, proud=0.2, sheer=0.8, rain=1.3, tones=0.14)
# BEDS, NOT BLOCKS (the follow-up; ARTPASS.md, the Offering Shrine's block): thin unequal beds, no bed with joints of its
# own, a master joint to 1,700 of face
THIN = dict(unjointed=1.0, band=(45.0, 210.0), cracks=0.6)
THIN_HANG = dict(unjointed=1.0, band=(50.0, 230.0), cracks=0.6, proud=0.2)
BED.update(THIN)


class HardBeds(K.GaleStrata):
    """THIN BEDS ARE HARD (the second follow-up). The village's bed has a foot weathered back by 42 to 80, a top worn round
    by 18 and a swell of 30 across it: right on a bed 300 thick, and on one of 45 to 210 they are the whole bed, so the
    sunlit walls were stacks of pillows. This takes ``hard`` of those back out (the foot keeps a third of its undercut:
    the dark line under each bed), from ``hard_from`` along the face on (None: all of it). The same beds at the same
    heights as ``kit.gale_strata`` gives for the same stream: no bench, nest or wash moves. The scene's own; kit.py is
    not touched."""
    hard, hard_from = 0.0, None

    def offset(self, X, H):
        X, H = np.broadcast_arrays(np.asarray(X, float), np.asarray(H, float))
        o = super().offset(X, H)
        if self.hard <= 0:
            return o
        k, p = self.bed(X, H)
        w = self.hard * (1.0 if self.hard_from is None else sm((X - self.hard_from) / 150.0))
        ledge = np.maximum(self.ledge_floor + 0.9 * B.fbm(X / 420.0 + self.seed, k * 3.1, 2, 13), 0)
        o = o + w * 0.67 * np.where(self.soft[k], 80.0, 42.0) * ledge * (1 - sm(p / 0.24))
        o = o + w * 18.0 * sm((p - 0.82) / 0.18)
        return o - w * 0.75 * 30.0 * (B.fbm(X / 110.0 + self.seed, H / 110.0, 4, 77) - 0.5)


def hard_strata(rng, height, length, hard_from=None, **kw):
    st = HardBeds(rng, height, length, **kw)
    st.hard, st.hard_from = ARGS["hard"], hard_from
    return st


class SlabBeds(HardBeds):
    """SQUARE SLABS (the fourth polish pass, for the shoulder and the knee: the Flag Stair's ``slabs()``). Hard beds
    still keep a third of the village's undercut, smoothed over the bed's lower quarter, the last fifth of its lean,
    and a proud bed's top worn back over its upper 40%: on the shoulder's steps, seen from the floor, each bed was a
    rounded roll. This takes the village's profile out whole and gives each bed a square face with a narrow dark
    parting ``notch`` high and ``cut`` deep at its foot, a small ``bevel`` at its top, less ``rough``; a proud bed
    keeps its proud with a square top. The same beds, joints, proud beds, flutes and cracks at the same heights (nothing
    more is drawn from any stream), so no nest, rubble or wash moves. ``slab 0`` gives the hard beds back."""
    notch, cut, bevel, rough = 12.0, 34.0, 5.0, 9.0

    def offset(self, X, H):
        if ARGS["slab"] <= 0:
            return super().offset(X, H)
        X, H = np.broadcast_arrays(np.asarray(X, float), np.asarray(H, float))
        o = K.GaleStrata.offset(self, X, H)
        k, p = self.bed(X, H)
        fb = B.fbm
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


def slab_strata(rng, height, length, hard_from=None, **kw):
    st = SlabBeds(rng, height, length, **kw)
    st.hard, st.hard_from = ARGS["hard"], hard_from
    return st


# THE MOUTH IN HARD BEDS TOO (the second polish pass): the knee beside the mouth was left soft when the shoulder went
# hard, and the buttress either side of the opening was the village's beds on a mesh of 18: stacked pillows beside the
# shoulder's ruled partings. The same beds at the same heights; ``knee 0`` gives the old faces back
MOUTH_STRATA = hard_strata if ARGS["knee"] > 0 else (lambda rng, height, length, **kw: K.gale_strata(rng, height, length, **kw))
MOUTH_STEP = 9.0 if ARGS["knee"] > 0 and ARGS["fine"] > 0 else 18.0

# THE BACK CLIFFS, THE PILLAR AND THE TWO LOW FACES IN SQUARE SLABS TOO (the stronger pass). The knee and the shoulder
# went to slabs in the fourth polish pass; in the game the cliffs behind the great nest and along the shelf, the pillar's
# drum and the curved low face before it were still stacks of rounded rolls (``roost-event-great_nest.png``). The same
# beds at the same heights, the same draws: no bench, nest or wash moves. The pillar and the low faces (a mesh of 18
# till now) on a mesh of 9 as the back face. ``back 0`` gives the hard beds and the soft low faces back
BACK_STRATA = slab_strata if ARGS["back"] > 0 else hard_strata
LOW_STRATA = slab_strata if ARGS["back"] > 0 else (lambda rng, height, length, **kw: K.gale_strata(rng, height, length, **kw))
BACK_STEP = 9.0 if ARGS["back"] > 0 else 18.0


CLIFF_VALUE = 0.88                           # the cliffs a little under the floor (the brief: the floor paler than the cliffs)
FADE = K.mist_fade(NEAR, SWELL, over=150.0)  # rock is rock to 150 over the Mist's surface (the owner: a drop reads as deep)
GORGE_ADJ = np.array([0.91, 0.91, 0.87])     # the gorge's Mist came out of the grade hex 9c9fc7 for STYLE.md's 8e90ad: less blue, a little darker


def opening(x, n, h):
    u, _v = UV(x, n)
    # (the scale pass: cut 24 wider than the opening the stones make, so the cut's own ragged edge is behind them)
    w = np.where(h < ARCH_S, W0 + 24.0, (W0 + 24.0) * np.sqrt(np.clip(1 - ((h - ARCH_S) / (ARCH_R + 24.0)) ** 2, 0, 1)))
    return (np.abs(u) < w) & (h < ARCH_S + ARCH_R + 24.0)


def in_piece(x, n, h, u1=230.0):
    """What of the buttress's face is front piece 10: round and over the opening (whoever is in the passage is behind it)."""
    u, _v = UV(x, n)
    return (u > -470.0) & (u < u1) & (h < 1450.0)


def in_knee(x, n, h):
    """... and the knee's flank and front beside the mouth: sheer, it stands before the passage's north-east side (the
    audit: up to a quarter of a walker there)."""
    return in_piece(x, n, h, u1=520.0)


# --------------------------------------------------------------------------- the faces
def build_faces():
    def rng(k):
        return np.random.default_rng(31708100 + k)

    def foot(x, n):
        return ground_h(x, n) - 14.0

    # ---- under the lips: the floor's own bed standing proud, the face in its shadow, darker and bluer with depth
    # (in TWO faces: the lip is level as far as the shelf's foot; along the shelf it climbs, and a face's top edge is drawn in
    # rows as high as its step: at 18 the shelf's outer edge was sawn in teeth. The shelf's own face has a step of 6)
    # (the stronger pass: in square slabs too, the level lip's face on a mesh of 9; in the game the faces under the
    # floor's front lip were thick rounded rolls from every spot on its south half. ``hang 0`` gives them back)
    for name, line, step, k in (("low", LIP_A, 9.0 if ARGS["hang"] > 0 else 18.0, 1), ("lowe", LIP_B, 6.0, 9)):
        prof = K.shelf_profile(line, floor_h, bed=118.0, back=(140.0, 240.0), step=step, corner=46.0, seed=4 + k)
        st = (slab_strata if ARGS["hang"] > 0 else K.gale_strata)(rng(10 + k), HE - FOOT, length_of(line), z0=FOOT, profile=prof, proud_out=(26.0, 60.0), flutes=0.3, out=(-20.0, 26.0), rain=0.9,
                           joint=(320.0, 1500.0), joint_depth=16.0, joint_width=11.0, soft=0.25, crack_step=30.0, sheer=0.8, **THIN_HANG)
        FACES[name] = K.cliff(mb, rng(k), line, FOOT, floor_h, side="right", hang=True, st=st, batter=0.03, relief=22.0, facets=(300.0, 800.0), corner=46.0, step=step,
                              pin=42.0, lichen=0.1, streaks=0.6, shade=(40.0, -1700.0, 0.8), mist=FADE, value=CLIFF_VALUE)
    # ---- the buttress, south-west of the mouth: sheer, in shade; beyond the floor's corner it stands in the Mist
    swl = [F(-1750.0), F(-W0 + 6.0)]

    def foot_sw(x, n):
        u, _v = UV(x, n)
        return np.where(u > -330.0, -14.0, FOOT)           # (it runs on past the floor's corner, behind the lip's face, which is cut back 240
        #                                                     under the lip; the scale pass: 100 was not enough, and the gap showed a torn strip)
    for piece, keep in ((0, lambda x, n, h: ~in_piece(x, n, h)), (P10, in_piece)):
        st = MOUTH_STRATA(rng(12), TALL - FOOT + 20.0, length_of(swl), z0=FOOT, proud_out=(40.0, 84.0), **BED)
        f = K.cliff(mb, rng(2), swl, foot_sw, TALL, side="right", batter=0.05, relief=70.0, facets=(300.0, 800.0),
                    corner=30.0, st=st, lichen=0.1, streaks=1.0, mist=FADE, shade=(-40.0, -1300.0, 0.5), value=CLIFF_VALUE, keep=keep, piece=piece,
                    step=MOUTH_STEP)
    f.st = st
    FACES["sw"] = f
    # ---- over the opening (the same face: front piece 10 to 1,450, the plate above)
    lin = [F(-360.0), F(360.0)]
    for piece, keep in ((P10, lambda x, n, h: ~opening(x, n, h) & in_piece(x, n, h) & (np.abs(UV(x, n)[0]) < W0 + 45.0)),
                        (0, lambda x, n, h: (h >= 1450.0) & (np.abs(UV(x, n)[0]) < W0 + 45.0))):
        st = MOUTH_STRATA(rng(13), TALL + 20.0, length_of(lin), z0=-14.0, proud_out=(40.0, 84.0), **dict(BED, cracks=0.0))
        K.cliff(mb, rng(3), lin, -14.0, TALL, side="right", batter=0.05, relief=20.0, facets=(300.0, 800.0), corner=10.0, st=st, lichen=0.1, streaks=1.0,
                value=CLIFF_VALUE, keep=keep, piece=piece, step=MOUTH_STEP)
    # ---- north-east of the mouth: the passage's north-east wall running out into the knee, the knee's front, the
    # face on to U_END at its full height, then THE SHOULDER stepping down to the red step
    nel = [M(-660.0, PLN.PASS_HW), M(187.0, PLN.PASS_HW), F(500.0, 226.0), F(818.0, 26.0), F(1480.0, 26.0)]

    def top_ne(x, n):
        u, v = UV(x, n)                                        # (inside the rock the passage's wall stops at its roof: at full height it
        return np.where(v < -260.0, 900.0, np.where(u < U_END, TALL, gap_h(x, n)))   # stood in the notch's rays, by the ray cast)
    for piece, keep in ((0, lambda x, n, h: ~in_knee(x, n, h)), (P10, in_knee)):
        st = slab_strata(rng(14), TALL + 20.0, length_of(nel), hard_from=None if ARGS["knee"] > 0 else length_of(nel[:4]) + 100.0, z0=-14.0,
                         proud_out=(40.0, 84.0), **BED)   # (hard: the shoulder only, till the second polish: the knee too;
        #                                                   the fourth polish: square slabs, SlabBeds; ``slab 0`` = hard beds)
        FACES["ne"] = K.cliff(mb, rng(4), nel, -14.0, top_ne, side="right", batter=0.05, relief=60.0, facets=(280.0, 700.0),
                              corner=40.0, st=st, lichen=0.1, streaks=1.0, value=CLIFF_VALUE, keep=keep, piece=piece,
                              step=9.0 if ARGS["fine"] > 0 else 18.0)   # (the polish: the shoulder's beds, as the back face's; both pieces, so no seam)
    FACES["ne"].st = st
    # ---- the back cliffs: one line from the notch's north wall to the east edge, two benches of shelves
    st = BACK_STRATA(rng(15), TOPW + 40.0, length_of(BACKL), z0=-14.0, proud_out=(40.0, 84.0), **BED)
    bat = 0.1
    fb = K.cliff(held("back"), rng(5), BACKL, foot, top_back, side="right", batter=bat, benches=(600.0, 1120.0), bench_w=(130.0, 260.0), relief=96.0, facets=(300.0, 900.0),
                 corner=60.0, st=st, lichen=0.12, streaks=1.1, value=CLIFF_VALUE, step=9.0 if ARGS["fine"] > 0 else 18.0)
    fb.st = st
    FACES["back"] = fb
    # the land on top of them: from the faces' own top edge back; behind the low east cliff it ends 1,000 back, and
    # the far Mist is seen over it
    tp = top_back(fb.line[:, 0])
    rows = np.clip(np.searchsorted(fb.hs, tp) - 1, 0, len(fb.hs) - 1)
    edge = fb.line + fb.nrm * (fb.off[rows, np.arange(len(tp))] + OVER)[:, None]
    poly = [tuple(p) for p in edge[::3]] + [(3800.0, 820.0), (1750.0, 640.0), (1640.0, 1900.0), (-3200.0, 1900.0)]
    # (the scale pass) behind the bay's west wall it climbs 600 in 500 to the west: seen along its own plane it was two grey
    # see-through streaks across the sea at the picture's top. It falls away to the north there, out of sight
    def fall(X, N):
        w = sm(np.clip((X - 70.0) / 60.0, 0, 1)) * sm(np.clip((780.0 - X) / 120.0, 0, 1))
        return w * 0.9 * np.maximum(N - np.interp(X, [150.0, 620.0], [420.0, 800.0]), 0.0)
    K.plan_floor(mb, poly, lambda X, N: top_back(X) - fall(X, N) - 3.0 - 9.0 * K.limestone_floor(X, N, seed=29, joints=0.8)[1],
                 lambda X, N: K.limestone_floor(X, N, pale=0.3, joints=0.8, seed=29, turn=9.0)[0] * CLIFF_VALUE, step=25.0)
    # ---- the red step's face and the pillar ledge's (low faces on the floor's back edge), and their tops
    stf = STEP_FRONT + [(-462.0, 318.0)]
    st = LOW_STRATA(rng(16), STEP_H + 30.0, length_of(stf), z0=-14.0, **dict(BED, band=(70.0, 150.0), cracks=1.2, crack_step=14.0, crack_depth=20.0, proud=0.0, flutes=0.0))
    FACES["step"] = K.cliff(held("step"), rng(6), stf, -14.0, STEP_H, side="right", batter=0.06, relief=26.0, facets=(160.0, 420.0), corner=40.0, st=st, lichen=0.05, streaks=0.4,
                            pin_top=40.0, value=CLIFF_VALUE, step=BACK_STEP)
    st = LOW_STRATA(rng(17), BAY_H + 30.0, length_of(BAY_FRONT), z0=-14.0, **dict(BED, band=(70.0, 150.0), cracks=1.2, crack_step=14.0, crack_depth=20.0, proud=0.0, flutes=0.0))
    FACES["bay"] = K.cliff(mb, rng(7), BAY_FRONT, -14.0, BAY_H, side="right", batter=0.06, relief=26.0, facets=(160.0, 420.0), corner=50.0, st=st, lichen=0.05,
                           streaks=0.4, pin_top=40.0, value=CLIFF_VALUE, step=BACK_STEP)

    def ledge_col(X, N):
        c, g = K.limestone_floor(X, N, pale=0.35, joints=0.8, seed=37, turn=-12.0)
        return c * CLIFF_VALUE, g
    for name, poly, hfn in (("step", STEPGAP, gap_h), ("bay", BAYP, lambda X, N: np.full(np.shape(X), BAY_H))):
        f = FACES[name]
        e = f.line - f.nrm * (0.06 * ((STEP_H if name == "step" else BAY_H) + 14.0) - OVER)
        k = len(STEP_FRONT) if name == "step" else len(BAY_FRONT)
        body = (poly[:2] if name == "step" else []) + [tuple(p) for p in e[::2]] + poly[(2 + k if name == "step" else k):]
        K.plan_floor(mb, body, lambda X, N, hfn=hfn: hfn(X, N) - 2.0 - 12.0 * ledge_col(X, N)[1] + 22.0 * (B.fbm(X / 70.0, N / 70.0 + 5, 3, 61) - 0.5),
                     lambda X, N: ledge_col(X, N)[0] * (0.82 + 0.3 * B.fbm(X / 45.0 + 2, N / 45.0, 3, 67))[..., None], step=14.0)
    # ---- the pillar: the same beds, round (a face on a closed line), and its top
    ang = np.radians(np.arange(-200.0, 215.0, 24.0))
    ring = [(QX + 292.0 * math.cos(a) * (1.0 + 0.1 * math.sin(3 * a)), QN + 280.0 * math.sin(a) * (1.0 + 0.08 * math.cos(2 * a))) for a in ang]
    st = BACK_STRATA(rng(18), PILLAR_TOP - BAY_H + 40.0, length_of(ring), z0=BAY_H - 14.0, proud_out=(26.0, 54.0), **dict(BED, band=(90.0, 240.0), cracks=3.0, crack_step=22.0))
    FACES["pillar"] = K.cliff(held("pillar"), rng(8), ring, BAY_H - 14.0, PILLAR_TOP, side="right", batter=0.045, relief=30.0, facets=(140.0, 300.0), corner=60.0, st=st, lichen=0.1,
                              streaks=1.2, value=CLIFF_VALUE, step=BACK_STEP)
    FACES["pillar"].st = st
    for nm in ("back", "step", "pillar"):
        FACES[nm].name = nm
    mb("stone").add([(QX - 320.0, QN - 320.0, PILLAR_TOP - 6.0), (QX + 320.0, QN - 320.0, PILLAR_TOP - 6.0), (QX + 320.0, QN + 320.0, PILLAR_TOP - 6.0),
                    (QX - 320.0, QN + 320.0, PILLAR_TOP - 6.0)], hexc("#8d877b"), quads=[(0, 1, 2, 3)])
    # ---- what only the light sees: the buttress's top (its faces are sheets: without it the sun shone into the
    # passage and through the rock onto the notch). South of the notch only
    a, b = np.array(F(-4500.0)), np.array(F(U_END))
    mb("dark").add([(a[0], a[1], TALL), (b[0], b[1], TALL), tuple(np.append(b - SUNH * 5200.0, TALL)), tuple(np.append(np.array(F(-4500.0, -4200.0)), TALL))],
                   hexc("#0a0a0c"), quads=[(0, 1, 2, 3)])
    # (the scale pass: a box and a short face of beds stood in the floor's south-west corner, filling a gap between the
    # lip's face and the buttress's; seen end-on it was a torn strip of plates. The buttress's own face runs on there now)
    # THE SHOULDER'S STEP TOPS, BROKEN (the follow-up: flat pale shelves with ruled edges): fallen blocks along each step's
    # lip and foot
    rr = np.random.default_rng(31708190)
    pts = []
    for _ in range(46):
        u, v = rr.uniform(U_END + 10.0, 1460.0), -rr.uniform(-6.0, 230.0) * rr.uniform(0.3, 1.0)
        x, n = F(u, v)
        pts.append((x, n, float(gap_h(x, n)) - 6.0))
    if ARGS["blocks"] > 0:
        fallen(rr, pts, size=(34.0, 105.0))
    else:
        K.rubble(mb, rr, pts, size=(34.0, 105.0))
    # the notch's risers (they look east-north-east, away from the camera, but a sight line passed under each step)
    perp = np.array([-SUNH[1], SUNH[0]])
    yaw = math.atan2(perp[1], perp[0])
    Rr = np.array([[math.cos(yaw), -math.sin(yaw), 0.0], [math.sin(yaw), math.cos(yaw), 0.0], [0.0, 0.0, 1.0]])
    v_pp = float(UV(PP[0], PP[1])[1])
    for k in range(2, 6):
        d = 300.0 * k / NOTCH
        l0, l1 = max(-330.0, (v_pp - 0.52 * d) / 0.854 + 90.0), 345.0      # from the shoulder's face (or the notch's south edge) to its north wall
        c = PP - SUNH * (d + 45.0) + perp * (l0 + l1) / 2
        lo = STEP_H if k == 2 else 300.0 * (k - 1)
        A.box(mb("stone"), (c[0], c[1], (lo + 300.0 * k) / 2 - 10.0), (l1 - l0, 120.0, 300.0 * k - lo + 20.0), hexc("#8d877b") * CLIFF_VALUE, R=Rr)


# --------------------------------------------------------------------------- the floor
MARK = np.array([300.0, -700.0])             # the plan's marker ``stormroc``: where she lands


def build_floor():
    low = FACES["low"]

    def col(X, N):
        c, g = K.limestone_floor(X, N, pale=0.3, joints=0.8, seed=8, turn=14.0)
        r = np.hypot(X - MARK[0], N - MARK[1])
        dust = sm(1.0 - (r - 120.0) / 260.0) * (0.55 + 0.6 * B.fbm(X / 90.0, N / 90.0 + 3, 2, 17))
        c = K.lerp(c, hexc("#d6cfc0"), (0.55 * np.clip(dust, 0, 1))[..., None])
        g = g * (1 - 0.8 * np.clip(dust, 0, 1))
        # the passage: darker the further in
        s_in = (X - MC[0]) * PO[0] + (N - MC[1]) * PO[1]
        t_ac = -(X - MC[0]) * PO[1] + (N - MC[1]) * PO[0]
        dark = np.where((np.abs(t_ac) < PLN.PASS_HW + 60.0) & (s_in < 60.0), np.clip((60.0 - s_in) / 380.0, 0, 1) * 0.9, 0.0)
        return c * (1 - dark)[..., None], g, np.clip(dust, 0, 1)

    def z(X, N):
        _c, g, dust = col(X, N)
        r = np.hypot(X - MARK[0], N - MARK[1])
        return floor_h(X, N) - 10.0 * g - 13.0 * sm(1.0 - r / 330.0)
    lowe = FACES["lowe"]
    lip = [tuple(p) for p in (low.line + OVER * low.nrm) if p[0] < 1590.0] + [tuple(p) for p in (lowe.line + OVER * lowe.nrm)[::3] if p[0] > 1606.0]
    poly = lip + [(3800.0, 1750.0), tuple(np.array(F(1500.0, -900.0)) + (0.0, 1200.0)), F(1500.0, -900.0), F(-700.0, -900.0)]
    K.plan_floor(mb, poly, z, lambda X, N: col(X, N)[0], step=12.5)


# --------------------------------------------------------------------------- the mouth (front piece 10)
JAMB_TOP = 610.0                             # the jambs' four courses end here, and the ring's first stones stand on them


def build_ring():
    """THE ARCH IN RING STONES THAT ARE WEDGES (the scale pass; ringstones.py, and the Windpipe's far mouth, this mouth's
    twin, has the same), standing on the jambs' tops. The stronger pass's were eleven square boxes turned to the curve:
    they met at the opening and stood 25 to 60 apart at their backs, a cog's teeth, with the first of each side hanging
    70 off the jamb. Their own rng: nothing else moves."""
    ringstones.arch_ring(mb("dressed", P10), np.random.default_rng(3170839), MC, FD, FN, W0 - 6.0, ARCH_S, ARCH_R - 6.0, start=JAMB_TOP, front=88.0, back=70.0,
                         colours=[hexc(c) for c in K.LIME_BEDS], value=0.82)


def _srgb(lin):
    lin = np.clip(np.asarray(lin, float), 0, 1)
    c = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055)
    return "#%02x%02x%02x" % tuple(int(round(v * 255)) for v in c)


FALLEN_GREYS = [_srgb(hexc(c) * 0.82 * CLIFF_VALUE) for c in K.LIME_BEDS]     # (linear: as the faces' value)


def fallen(rng, pts, size=(34.0, 105.0)):
    """(The stronger pass) FALLEN SLABS, NOT LUMPS: the shoulder's step tops broken by squarish pieces of its own beds,
    flat on top, a few planes chipped off each. ``kit.rubble`` draws the village's ``rock_block`` round (squareness 4,
    nine cuts): on the slab face's steps, from the floor, they were pale pillows (``roost-event-red_nest.png``). Clean
    boxes read as a castellated wall (the first test), so the same ``rock_block`` near square (10), a bedding plane
    across its top, five cuts, a smaller chip, in the cliff's own greys a little darker (a sunlit facet came out of the
    grade white). Scene-local (``kit.rubble`` is shared); the same points, the same sizes drawn first. ``blocks 0``
    gives the lumps back."""
    for p in pts:
        sz = rng.uniform(*size)
        A.rock_block(B, mb, rng, (p[0], p[1], p[2] + sz * 0.22), (sz * 0.85, sz * 0.85 * rng.uniform(0.6, 1.0), sz * rng.uniform(0.35, 0.55)),
                     colours=FALLEN_GREYS, mat="rock", cuts=5, chip=0.05, flat_top=0.6, box=10.0)


def build_mouth():
    r = np.random.default_rng(317081)
    Rm = np.stack([FD3, FN3, UP], -1)
    for side in (-1.0, 1.0):                                         # the monks' squared jambs, a worn figure on each
        c = MC + FD * side * (W0 + 67.0) + FN * 22.0
        zz = -10.0
        for k in range(4):
            hh = (170.0, 150.0, 160.0, 140.0)[k]
            A.box(mb("dressed", P10), (c[0] + r.uniform(-4, 4) * FD[0], c[1] + r.uniform(-4, 4) * FD[1], zz + hh / 2), (134.0 - 4.0 * k, 150.0, hh - 5.0),
                  pick(r, K.MONK_STONE, 1, 0.03)[0] * 0.92, R=Rm)
            zz += hh
        o = np.append(c + FN * 77.0, 150.0)
        K._hooded(mb("dressed", P10), o, FD3, UP, FN3, 104.0, 330.0, hexc(K.MONK_STONE[4]) * 0.9, rel=7.0)
    ring = ARGS["ring"] > 0
    for th in np.linspace(math.radians(8.0), math.radians(172.0), 13):     # the rough arch: the cliff's own blocks round the opening's head
        c = MC + FD * (W0 + 35.0) * math.cos(th) + FN * 30.0
        # (with the stronger pass's ring stones these are drawn and thrown away, so the stream lands where it did)
        A.rock_block(B, (lambda _m, _p=0: B.MB()) if ring else mb, r, (c[0], c[1], ARCH_S + 16.0 + (ARCH_R + 20.0) * math.sin(th)), (50.0, 62.0, 42.0),
                     piece=P10, colours=K.LIME_BEDS, cuts=9, flat_top=0.9, mat="rock")
    if ring:
        build_ring()
    # inside: the dark where the passage turns away
    e = np.array(M(-PLN.PASS_IN - 70.0))
    yaw = math.atan2(PO[1], PO[0])
    Rp = np.array([[math.cos(yaw), -math.sin(yaw), 0.0], [math.sin(yaw), math.cos(yaw), 0.0], [0.0, 0.0, 1.0]])
    A.box(mb("dark"), (e[0], e[1], 430.0), (60.0, 2 * PLN.PASS_HW + 300.0, 900.0), hexc("#060608"), R=Rp)
    c = np.array(M(-500.0))                                          # its roof (the light sees it; the camera does not)
    A.box(mb("dark"), (c[0], c[1], 905.0), (780.0, 2 * PLN.PASS_HW + 200.0, 30.0), hexc("#060608"), R=Rp)
    # (the scale pass) and over the rock round the passage: past that roof's edge the sun lay on the passage's north-east
    # wall, a pale flame in the dark of the mouth, and on the floor's end
    # (in two: west of the mouth it starts further back, or its corner stands out of the buttress's face)
    for u0, u1, v0 in ((-300.0, 420.0, -70.0), (-850.0, -300.0, -420.0)):
        mb("dark").add([(*F(u0, v0), 925.0), (*F(u1, v0), 925.0), (*F(u1, -1500.0), 925.0), (*F(u0, -1500.0), 925.0)], hexc("#060608"), quads=[(0, 1, 2, 3)])
    # a grey feather blown out of the passage, flat on the sill (the Windpipe has its fellow inside)
    a, b = M(70.0, -70.0), M(330.0, 120.0)
    K.feather(mb, r, (a[0], a[1], 4.0), (b[0], b[1], 5.0), width=0.22, cup=0.04)


# --------------------------------------------------------------------------- cloth, nests
TWIG = ["#a39683", "#8f8472", "#b3a792", "#7f7464", "#c2b6a0", "#a89c88"]
FADED = [K.lerp(hexc(c), hexc("#e6e0d2"), 0.45) for c in ("#2f6fb0", "#e0a83a", "#7fa06a")]


def hang(rng, top0, top1, drop, colour, *, mat="cloth", piece=0, out=None, wind=0.12, folds=2.0, tails=False, nu=9, nv=9):
    """A piece of cloth hanging from the edge top0 -> top1 by ``drop``: in folds, its foot carried a little downwind,
    ``tails`` cuts its foot in a swallowtail. Its folds are painted into its colour (the red glows: it has no shading
    of its own)."""
    top0, top1 = np.asarray(top0, float), np.asarray(top1, float)
    e = top1 - top0
    nf = K.unit(np.cross(e, -UP)) if out is None else K.unit(np.asarray(out, float))
    u, v = np.meshgrid(np.linspace(0, 1, nu), np.linspace(0, 1, nv))
    ph = rng.uniform(0, 6)
    fold = np.sin(u * math.pi * 2 * folds + ph)
    dr = drop * (1.0 + 0.05 * np.sin(u * 7 + ph)) * (1.0 - (0.22 * np.abs(u - 0.5) * 2 if not tails else -0.0))
    if tails:
        dr = dr * (0.8 + 0.4 * np.abs(u - 0.5))
    V = (top0 + e * u[..., None] - UP * (dr * v)[..., None] + nf * (6.0 + 0.045 * drop * fold * v)[..., None]
         + np.append(SUNH, 0.0) * (drop * wind * v ** 2)[..., None])
    C = np.asarray(colour, float) * ((0.8 + 0.22 * (0.5 + 0.5 * fold)) * (1.0 - 0.1 * v))[..., None]
    K.quad_grid(mb(mat, piece), V, C)


def nest(rng, c, r, cloth, *, red=0.0, piece=0, twigs=None, strips=None, rags=0, rag_dir=(0.0, -1.0)):
    """A nest of twigs, rope ends and cloth sitting at c (x, n, up), ``r`` across its rim: a bowl, twigs laid round it as
    chords, strips of cloth woven round the rim (``cloth`` a list of linear colours; ``red`` the share that is
    Alexandrian red, which glows a little), ``rags`` pieces hanging over the rim toward ``rag_dir``."""
    x, n, z = c
    w = mb("wood", piece)
    B.lathe(w, [(r * 0.5, -r * 0.05), (r * 0.9, r * 0.1), (r, r * 0.26), (r * 0.94, r * 0.38), (r * 0.7, r * 0.3), (r * 0.45, r * 0.13), (r * 0.02, r * 0.1)],
            (x, n, z), pick(rng, TWIG, 1, 0.04)[0] * 0.9, segs=18, wobble=0.1, seed=int(rng.integers(1e6)))
    K.pads(w, [(x, n, z + r * 0.13)], r * 0.5, r * 0.04, UP, hexc("#4f4840"), rng, lump=0.15, rings=4, segs=10)
    for _ in range(int(r * 0.75) if twigs is None else twigs):
        a = rng.uniform(0, 2 * math.pi)
        rad = r * rng.uniform(0.6, 1.02)
        t = a + math.pi / 2 + rng.normal(0, 0.45)
        ln = r * rng.uniform(0.45, 1.05)
        h = z + r * (0.1 + 0.3 * (rad / r - 0.55) / 0.45) + rng.uniform(-0.04, 0.08) * r
        m_ = np.array([x + math.cos(a) * rad, n + math.sin(a) * rad, h])
        d = np.array([math.cos(t), math.sin(t), rng.uniform(-0.18, 0.22)])
        B.tube(w, [m_ - d * ln / 2, m_ + (m_ - np.array([x, n, h])) * 0.05, m_ + d * ln / 2], rng.uniform(0.022, 0.04) * r, pick(rng, TWIG, 1, 0.06)[0], sides=4, rng=rng)
    for _ in range(int(4 + r / 34) if strips is None else strips):         # cloth woven round the rim
        a0, span = rng.uniform(0, 2 * math.pi), rng.uniform(0.35, 0.95)
        rad, h = r * rng.uniform(0.9, 1.02), z + r * rng.uniform(0.2, 0.4)
        aa = a0 + np.linspace(0, span, 7)
        pts = np.stack([x + np.cos(aa) * rad * (1 + 0.03 * np.sin(aa * 9)), n + np.sin(aa) * rad * (1 + 0.03 * np.sin(aa * 9)), h + r * 0.04 * np.sin(aa * 5 + a0)], -1)
        is_red = rng.uniform() < red
        colr = RED * rng.uniform(0.82, 1.05) if is_red else np.asarray(cloth[int(rng.integers(len(cloth)))], float) * rng.uniform(0.92, 1.05)
        K.ribbon(mb("pane" if is_red else "cloth", piece), pts, r * rng.uniform(0.1, 0.17), UP * 0.85 + np.array([math.cos(a0), math.sin(a0), 0.0]) * 0.5, colr)
    base = math.atan2(rag_dir[1], rag_dir[0])
    for _ in range(rags):
        a = base + rng.uniform(-0.8, 0.8)
        wdt = r * rng.uniform(0.22, 0.4)
        p = np.array([x + math.cos(a) * r * 1.0, n + math.sin(a) * r * 1.0, z + r * 0.34])
        tng = np.array([-math.sin(a), math.cos(a), 0.0])
        is_red = rng.uniform() < red
        colr = RED if is_red else np.asarray(cloth[int(rng.integers(len(cloth)))], float)
        hang(rng, p - tng * wdt / 2, p + tng * wdt / 2, r * rng.uniform(0.6, 1.2), colr, mat="pane" if is_red else "cloth", piece=piece,
             out=(math.cos(a), math.sin(a), 0.0), nu=5, nv=6, folds=1.0)


HELD, WASH = {}, {}


def held(name):
    """A face built into a batch of its own and kept back: the lime is PAINTED INTO ITS ROCK (``paint_lime``) before it
    joins the scene."""
    HELD[name] = B.MB()
    return lambda _m, _p=0: HELD[name]


def lime(rng, face, s, h, spread=90.0, big=1.0):
    """What is under a nest's shelf, noted for ``paint_lime``: where along the face, from what height, how wide, how long."""
    if ARGS["lime"] > 0:
        WASH.setdefault(face.name, []).append((float(s), float(h), float(spread), 520.0 * big, float(rng.uniform(0, 90))))


def paint_lime():
    """THE LIME IS A WASH IN THE ROCK'S OWN COLOUR, NOT A THING ON IT (the follow-up: strips laid on the face, whatever
    their shape, had feet with points and an edge, and read in the game's frames as icicles). Each held face's vertices
    take it: widest and whitest at the shelf's lip, running down in soft streaks a mesh column or two wide, thinning to
    nothing over a length that differs from column to column; under it, wider and longer, the old stain gone grey. No
    geometry: it has no thickness, no edge and no foot."""
    white, grey = (hexc("#d6d1c4") if weather.ON else hexc("#ffffff") * 1.12), hexc("#7d7973")     # (the seventh pass: at 1.12 it was a glare) (the palette's off-white painted into lit limestone was not seen at all: brighter, on a darker old stain)
    for name, tmp in HELD.items():
        face = FACES[name]
        V = np.concatenate(tmp.V).astype(float)
        C = np.concatenate(tmp.C).astype(float)
        if WASH.get(name):
            sv = np.empty(len(V))
            for i0 in range(0, len(V), 20000):                       # each vertex's place along the face: its nearest line point's
                d2 = (V[i0:i0 + 20000, None, 0] - face.line[None, :, 0]) ** 2 + (V[i0:i0 + 20000, None, 1] - face.line[None, :, 1]) ** 2
                sv[i0:i0 + 20000] = face.s[np.argmin(d2, axis=1)]
            for (s0, h0, w, ln, ph) in WASH[name]:
                dx = (sv - s0) / (1.3 * w)
                dh = h0 - V[:, 2]
                near = (np.abs(dx) < 3.2) & (dh > -30.0) & (dh < 1.7 * ln)
                if not near.any():
                    continue
                x_, d_ = sv[near], dh[near]
                top = sm((d_ + 12.0) / 30.0)
                run = 0.35 + 0.65 * B.fbm(x_ / 26.0 + ph, np.zeros(len(x_)) + ph, 2, 5)                  # column by column
                reach = ln * (0.45 + 0.8 * B.fbm(x_ / 60.0 + ph + 9, np.zeros(len(x_)) + 2.0, 3, 11))      # how far each column runs
                new = np.exp(-0.8 * dx[near] ** 2) * top * np.clip(1.0 - d_ / reach, 0, 1) ** 1.1 * run
                old = np.exp(-0.55 * dx[near] ** 2) * top * np.clip(1.0 - d_ / (1.6 * reach), 0, 1) ** 1.2 * (0.5 + 0.5 * B.fbm(x_ / 40.0 + ph + 3, d_ / 500.0, 2, 7))
                c = K.lerp(C[near], grey, (0.6 * np.clip(1.6 * old, 0, 1))[:, None])
                C[near] = K.lerp(c, white, np.clip((2.2 if weather.ON else 3.6) * new, 0, 0.8 if weather.ON else 1)[:, None])
        kw = dict(quads=np.concatenate(tmp.Q)) if tmp.Q else {}
        if tmp.T:
            kw["tris"] = np.concatenate(tmp.T)
        mb("rock").add(V, C, uv=np.concatenate(tmp.UV), smooth=True, **kw)


def splash(rng, at, r, n=12):
    pts = np.array([(at[0] + rng.normal(0, r * 0.5), at[1] + rng.normal(0, r * 0.35), at[2] + 1.5) for _ in range(n)])
    K.pads(mb("whitewash"), pts, rng.uniform(9.0, 30.0, n), 1.4, UP, hexc(K.BIRD_LIME) * 0.97, rng, lump=0.45, rings=3, segs=7)


PLAIN = None


def build_nests():
    global PLAIN
    rng = np.random.default_rng(317082)
    PLAIN = [hexc(c) for c in K.UNDYED + K.SACKING + K.BLEACHED] + [hexc(c) for c in K.BLUE_CLOTH[:2]]
    back, sw, ne = FACES["back"], FACES["sw"], FACES["ne"]
    spots = [(back, -330.0, 335.0, 0, 172.0, True), (back, 30.0, 350.0, 1, 160.0, False), (back, 380.0, 540.0, 0, 150.0, False), (back, 1140.0, 1420.0, 1, 170.0, True),
             (back, 1500.0, 500.0, 0, 150.0, False), (back, 1900.0, -500.0, 0, 165.0, True), (back, 2700.0, -380.0, 1, 150.0, False), (back, -800.0, 740.0, 1, 165.0, False),
             (back, -1500.0, 396.0, 0, 150.0, False)]
    for (face, x, n, j, r, flags) in spots:
        s = s_near(face, x, n)
        p = None
        for jj in (j, 1 - j) if len(face.benches) > 1 else (0,):
            for ds in (0.0, 90.0, -90.0, 180.0, -180.0):
                p = face.ledge(jj, s + ds, inset=0.5)
                # (the stronger pass: on the low east cliff the upper bench lies over the face's own top, 983 there:
                # the nest at (2696, -218) hung 170 over the land with its shadow apart from it, in the east arrival's
                # frame. A bench over the top is no shelf. ``perch 0`` gives the floating nest back)
                if p is not None and ARGS["perch"] > 0 and face is back and p[2] > float(top_back(p[0])) - 30.0:
                    p = None
                if p is not None:
                    s += ds
                    break
            if p is not None:
                break
        if p is None:
            print(f"NEST: no shelf at ({x:.0f}, {n:.0f})")
            continue
        nrm = face.at(s, p[2])[1]
        nest(rng, (p[0], p[1], p[2] - 6.0), r, PLAIN, rags=int(rng.integers(0, 3)), rag_dir=(nrm[0], nrm[1]))
        lime(rng, face, s, p[2] - 10.0, spread=r * 0.6)
        splash(rng, p + nrm * r * 0.3, r)
        where(f"nest on {'the back cliff' if face is back else 'the buttress'}", p)
        if flags:                                                     # a length of prayer-flag line, hanging down the face under it
            pts = [face.at(s + t, p[2] - 30.0 - 18.0 * abs(t) / 100.0, out=6.0)[0] for t in np.linspace(-r * 0.6, r * 1.9, 6)]
            K.flag_fallen(mb, rng, pts, normal=nrm + UP * 0.15, lift=5.0, flag=84.0, gap=128.0, fade=0.55, caught=0.3)
    # ---- THE RED NEST, on its step; its long piece down the step's face, east of the look-at zone
    rx, rn = NEST_R
    nest(rng, (rx, rn, STEP_H - 8.0), 205.0, PLAIN, red=0.6, twigs=190, strips=14)
    if ARGS["weave"] > 0:             # (the third polish: the rim's red strips lay under the twigs or behind the bowl: from
        wr = np.random.default_rng(31708)     # the floor the nest read as twigs. Red woven over and under the twigs on
        r_, z_ = 205.0, STEP_H - 8.0          # the side the camera sees; its own rng, so nothing else in the scene moves)
        ac = math.atan2(EYE[1] - rn, EYE[0] - rx)
        for k in range(int(round(5 * ARGS["weave"]))):
            a0 = ac + (k - 2) * 0.5 + wr.uniform(-0.18, 0.18) - 0.35
            span, ph = wr.uniform(0.5, 0.8), np.linspace(0, 3 * math.pi, 9) + wr.uniform(0, 3)
            aa = a0 + np.linspace(0, span, 9)
            rad = r_ * (1.03 + 0.03 * np.sin(ph))                # round the bowl's outer wall, in and out of the twigs
            hh = z_ + r_ * (0.28 + 0.05 * k / 4 + 0.04 * np.sin(ph))
            pts = np.stack([rx + np.cos(aa) * rad, rn + np.sin(aa) * rad, hh], -1)
            K.ribbon(mb("pane"), pts, r_ * wr.uniform(0.16, 0.2), UP * 0.85 + np.array([math.cos(a0 + span / 2), math.sin(a0 + span / 2), 0.0]) * 0.5,
                     RED * wr.uniform(0.88, 1.0))
    stp = FACES["step"]
    s0 = s_near(stp, -742.0, 292.0)
    a, na = stp.at(s0 - 46.0, STEP_H + 4.0, out=16.0)
    b, _n = stp.at(s0 + 46.0, STEP_H + 4.0, out=16.0)
    back_a, back_b = a + np.array([-30.0, 150.0, 40.0]), b + np.array([-30.0, 150.0, 40.0])
    K.quad_grid(mb("pane"), np.array([[back_a, back_b], [a + UP * 4.0, b + UP * 4.0]]), np.broadcast_to(RED * 0.95, (2, 2, 3)))     # from the nest over the lip
    hang(rng, a, b, 214.0, RED, mat="pane", out=na, wind=0.1, folds=1.5, tails=True)
    where("the red piece's foot", a - UP * 214.0)
    for (dx, dr, colr) in ((-150.0, 120.0, PLAIN[9]), (120.0, 96.0, PLAIN[4]), (-262.0, 150.0, RED * 0.92)):
        q, nq = stp.at(s0 + dx, STEP_H + 4.0, out=14.0)
        q2 = stp.at(s0 + dx + 44.0, STEP_H + 4.0, out=14.0)[0]
        hang(rng, q, q2, dr, colr, mat="pane" if colr is not PLAIN[9] and colr is not PLAIN[4] else "cloth", out=nq, nu=5, nv=6, folds=1.0)
    lime(rng, stp, s0 - 330.0, STEP_H - 6.0, spread=70.0, big=0.4)
    where("the red nest", (rx, rn, STEP_H + 60.0))
    # ---- the spire's nest
    px, pn, pz = PERCH
    nest(rng, (px, pn, pz - 4.0), 150.0, PLAIN, rags=1)
    where("the spire's nest", PERCH)


# --------------------------------------------------------------------------- the great nest
def build_great():
    rng = np.random.default_rng(317083)
    w = mb("wood")
    R0, gz = 500.0, PILLAR_TOP - 30.0
    # (its three rags hang over the NORTH rim, out of sight: toward the camera they hung down the pillar's front, and over
    # the west rim one of them hung before the blue banner)
    nest(rng, (QX, QN, gz), R0, PLAIN, twigs=520, strips=20, rags=3, rag_dir=(-0.6, -0.8) if ARGS["part"] <= 0 else (-0.5, 0.87))
    for k in range(16):                                               # timbers as thick as a leg, laid round and across
        a = rng.uniform(0, 2 * math.pi)
        t = a + math.pi / 2 + rng.normal(0, 0.35)
        rad, ln = R0 * rng.uniform(0.55, 0.95), rng.uniform(700.0, 1150.0)
        m_ = np.array([QX + math.cos(a) * rad, QN + math.sin(a) * rad, gz + R0 * rng.uniform(0.2, 0.42)])
        d = np.array([math.cos(t), math.sin(t), rng.uniform(-0.12, 0.16)])
        colr = pick(rng, K.SILVER + K.SHIP_TIMBER + K.OLD_POST, 1, 0.05)[0]
        if k % 3 == 0:
            K.timber(w, [m_ - d * ln / 2, m_ + d * ln / 2], 62.0, 70.0, colr, rng=rng)
        else:
            B.tube(w, [m_ - d * ln / 2, m_, m_ + d * ln / 2], rng.uniform(28.0, 38.0), colr, sides=7, rng=rng)
    # the pink hull plank with its cream stripe, wedged across the front of the weave, its face up to the sun and the camera
    p0, p1 = np.array([QX - 330.0, QN - 330.0, gz + 190.0]), np.array([QX + 330.0, QN - 430.0, gz + 300.0])
    nrm = K.unit(np.array([-0.2, -0.62, 0.76]))
    K.timber(mb("paint"), [p0, p1], 170.0, 16.0, pick(rng, K.HULL_PINK, 1, 0.03)[0], up=nrm, rng=rng)
    wd = K.unit(np.cross(K.unit(p1 - p0), nrm))
    K.timber(mb("paint"), [p0 + wd * 40.0 + nrm * 6.0, p1 + wd * 40.0 + nrm * 6.0], 42.0, 6.0, pick(rng, K.CREAM, 1, 0.02)[0], up=nrm, rng=rng)
    where("the hull plank", (p0 + p1) / 2)
    # the broken rim of a lift basket, tipped up out of the nest's east side
    bc = np.array([QX + 330.0, QN - 150.0, gz + 250.0])
    e1, e2 = K.unit(np.array([0.9, -0.2, 0.36])), K.unit(np.array([0.1, 0.8, 0.55]))
    wk = pick(rng, K.WICKER, 3, 0.04)
    for rr, zz in ((210.0, 0.0), (196.0, -50.0), (180.0, -100.0)):
        ring = [tuple(bc + rr * (math.cos(t) * e1 + math.sin(t) * e2) - np.cross(e1, e2) * zz) for t in np.linspace(-1.3, 2.9, 15)]
        B.tube(w, ring, 16.0 if zz == 0.0 else 8.0, wk[0] if zz == 0.0 else wk[1], sides=6, rng=rng)
    for t in np.linspace(-1.2, 2.8, 11):
        p = bc + 205.0 * (math.cos(t) * e1 + math.sin(t) * e2)
        B.tube(w, [tuple(p), tuple(p + np.cross(e1, e2) * rng.uniform(110.0, 190.0))], 6.0, wk[2], sides=4, rng=rng)
    # the banners: Burmecian blue over its south-west edge (the sun on it), Alexandrian red over its south-east (it glows),
    # PARTED AND SHORT (the follow-up: side by side and 600 long they hid the pillar; now it stands between them)
    # (the second follow-up: the red at -58 still hung over the pillar's east third; at -46 its west edge is the pillar's
    # east edge, and it hangs 70 further behind the floor's back edge)
    for a_deg, colr, mat, wdt, drop in ((-140.0, None, "cloth", 230.0, 430.0), (-58.0 if ARGS["part"] <= 0 else -46.0, RED, "pane", 226.0 if ARGS["part"] <= 0 else 256.0, 480.0)):
        a = math.radians(a_deg)
        p = np.array([QX + math.cos(a) * R0 * 0.97, QN + math.sin(a) * R0 * 0.97, gz + R0 * 0.36])
        tng = np.array([-math.sin(a), math.cos(a), 0.0])
        outv = np.array([math.cos(a), math.sin(a), 0.0])
        B.tube(w, [p - tng * (wdt / 2 + 20.0) + UP * 4.0, p + tng * (wdt / 2 + 20.0) + UP * 4.0], 9.0, pick(rng, K.POLE, 1, 0.05)[0], sides=5, rng=rng)
        if colr is None:
            hang(rng, p - tng * wdt / 2, p + tng * wdt / 2, drop, hexc(K.BLUE_CLOTH[0]) * 1.25, out=outv, folds=2.0, tails=True, nu=13, nv=12)
            hang(rng, p - tng * 24.0 + outv * 3.0, p + tng * 24.0 + outv * 3.0, drop * 0.84, hexc("#e3dccb"), out=outv, folds=0.5, nu=4, nv=8, wind=0.118)
        else:
            hang(rng, p - tng * wdt / 2, p + tng * wdt / 2, drop, colr, mat=mat, out=outv, folds=2.0, tails=True, nu=13, nv=12)
        where("a banner's head", p)
    for k in range(5):                                                # bones in it
        a = rng.uniform(-2.9, -0.2)
        p = np.array([QX + math.cos(a) * R0 * 0.8, QN + math.sin(a) * R0 * 0.8, gz + R0 * 0.42])
        long_bone(rng, p, p + np.array([math.cos(a + 0.9), math.sin(a + 0.9), 0.1]) * 240.0, 13.0, w=mb("cloth"))
    for k in range(7):                                                # her own feathers, caught in the rim
        a = rng.uniform(-3.1, 0.3)
        p = np.array([QX + math.cos(a) * R0 * 0.9, QN + math.sin(a) * R0 * 0.9, gz + R0 * 0.36])
        K.feather(mb, rng, p, p + np.array([math.cos(a + rng.normal(0, 0.5)), math.sin(a + rng.normal(0, 0.5)), rng.uniform(0.1, 0.5)]) * rng.uniform(420.0, 560.0),
                  width=0.2, cup=0.1)
    # white down the pillar under the rim
    pil = FACES["pillar"]
    for f in (0.3, 0.42, 0.52, 0.64):
        lime(rng, pil, float(pil.s[-1]) * f, PILLAR_TOP - 40.0, spread=60.0, big=0.9)
    where("the great nest's rim", (QX, QN - R0, gz + R0 * 0.38))
    where("the great nest's top", (QX, QN, gz + R0 * 0.5))


# --------------------------------------------------------------------------- bones, the spear, the helmet, feathers, scores
BONE = ["#e6dfcf", "#d8cfbb", "#efe8da", "#dcd4c2"]


def long_bone(rng, a, b, r, w=None, piece=0):
    w = w or mb("cloth", piece)
    a, b = np.asarray(a, float), np.asarray(b, float)
    c = pick(rng, BONE, 1, 0.04)[0]
    B.tube(w, [a, (a + b) / 2, b], [r * 1.15, r * 0.8, r * 1.15], c, sides=6, rng=rng)
    B.blobs(w, [a, b], (r * 1.7, r * 1.5, r * 1.2), c, rng, lump=0.14)


def skull(rng, at, yaw, s=1.0, piece=0):
    """A horned beast's skull lying on the ground: the brain case, the long face, two horns swept back."""
    w = mb("cloth", piece)
    x, n, z = at
    ca, sa = math.cos(yaw), math.sin(yaw)
    c = pick(rng, BONE, 1, 0.03)[0]
    B.blobs(w, [(x, n, z + 34 * s), (x + ca * 74 * s, n + sa * 74 * s, z + 24 * s)], np.array([(66 * s, 46 * s, 38 * s), (52 * s, 30 * s, 24 * s)]), c, rng, lump=0.1)
    for side in (-1.0, 1.0):
        o = np.array([x - sa * side * 30 * s, n + ca * side * 30 * s, z + 52 * s])
        tip = o + np.array([-ca * 120 - sa * side * 80, -sa * 120 + ca * side * 80, 26.0]) * s
        mid = (o + tip) / 2 + np.array([-sa * side * 26, ca * side * 26, 24.0]) * s
        B.tube(w, [o, mid, tip], [17 * s, 12 * s, 3 * s], hexc("#b3a78f"), sides=6, rng=rng)


def build_bones():
    rng = np.random.default_rng(317084)
    # ---- THE RIBCAGE (front piece 11): a spine and nine pairs of ribs standing off it, north-east of the look-at zone;
    # beside it, in the same piece, the horned skull, THE DENTED HELMET and (flat) THE SPEAR with its rag of blue
    w = mb("cloth", P11)
    x, n = RIBS
    yaw = math.radians(14.0)
    ca, sa = math.cos(yaw), math.sin(yaw)
    L, rib = 640.0, 178.0
    sp = [(x + ca * t, n + sa * t, rib * 0.94 + 9 * math.sin(t / 90.0)) for t in np.linspace(-L / 2, L / 2, 9)]
    B.tube(w, sp, 17.0, pick(rng, BONE, 1, 0.03)[0], sides=6, rng=rng)
    for k, t in enumerate(np.linspace(-L * 0.42, L * 0.42, 9)):
        rr = rib * (1.0 - 0.3 * abs(t) / L)
        for side in (-1, 1):
            if (k, side) in ((2, 1), (6, -1)):
                continue                                              # a rib gone
            pts = []
            for f in np.linspace(0, 1, 7):
                a = math.pi * 0.5 * f
                o = math.sin(a) * rr * 1.02
                pts.append((x + ca * t - sa * side * o, n + sa * t + ca * side * o, rib * 0.94 * math.cos(a) + 5))
            B.tube(w, pts, [12.0, 12.0, 11.0, 10.0, 9.0, 8.0, 6.0], pick(rng, BONE, 1, 0.04)[0], sides=5, rng=rng)
    skull(rng, (x - 430.0, n - 30.0, 0.0), math.radians(200.0), 1.25, piece=P11)
    hx, hn = x + 420.0, n - 70.0                                      # the helmet: a kettle hat, dented, rusting, on its brim
    rust = K.lerp(hexc("#6b6d74"), hexc(K.RUST), 0.3)
    B.lathe(mb("metal", P11), [(74.0, 0.0), (77.0, 6.0), (55.0, 10.0), (54.0, 38.0), (44.0, 62.0), (24.0, 77.0), (1.0, 82.0)], (hx, hn, 0.0), rust * 1.25, segs=16,
            wobble=0.13, seed=5)
    K.pads(mb("metal", P11), [(hx - 20.0, hn - 40.0, 46.0)], 17.0, 2.0, (-0.3, -0.8, 0.5), hexc(K.RUST) * 1.2, rng, lump=0.3)
    a, b = np.array([x - 250.0, n - 285.0, 8.0]), np.array([x + 470.0, n - 215.0, 8.0])      # the spear, lying before the ribs
    B.tube(mb("wood", P11), [a, (a + b) / 2 + UP * 1.0, b], 8.0, pick(rng, K.OLD_POST, 1, 0.03)[0], sides=6, rng=rng)
    d = K.unit(b - a)
    sd = np.array([-d[1], d[0], 0.0])
    K.quad_grid(mb("metal", P11), np.array([[b - d * 4.0 + UP * 2, b - d * 4.0 + UP * 2], [b + d * 50.0 - sd * 22.0 + UP * 2, b + d * 50.0 + sd * 22.0 + UP * 2],
                                             [b + d * 150.0 + UP * 2, b + d * 150.0 + UP * 2]]), np.broadcast_to(hexc("#7d8188"), (3, 2, 3)))
    blue = pick(rng, K.BLUE_CLOTH, 1, 0.04)[0]                       # its rag of blue, blown flat along the rock
    for k, (ang, ln) in enumerate(((0.25, 150.0), (0.75, 118.0))):
        dv = np.array([math.cos(ang), math.sin(ang), 0.0])
        t = np.linspace(0, 1, 6)
        pts = (b - d * 40.0 + UP * 14.0) + dv * (ln * t)[:, None] + UP * (-8.0 * t + 5.0 * np.sin(t * 7 + k))[:, None]
        K.ribbon(mb("cloth", P11), pts, 30.0, np.array([-dv[1], dv[0], 0.35]), blue * (1.0 - 0.1 * k), taper=0.7)
    where("the ribcage", (x, n, rib))
    where("the helmet", (hx, hn, 60.0))
    # ---- flat on the open floor: long bones only (nothing here stands over an ankle); the skulls lie at the cliffs' feet
    for (bx, bn, yw, ln) in ((-1480.0, -420.0, 0.6, 230.0), (-60.0, -1830.0, 2.4, 260.0), (1120.0, -1260.0, 1.2, 240.0), (640.0, -260.0, 0.2, 210.0),
                             (-930.0, -1640.0, 2.0, 250.0), (-180.0, -1010.0, 1.0, 220.0), (980.0, -330.0, 2.7, 200.0)):
        a = np.array([bx, bn, 9.0])
        b = a + np.array([math.cos(yw), math.sin(yw), 0.0]) * ln
        long_bone(rng, a, b, 9.0)
        K.grit(mb, rng, [tuple(b + (26.0, 30.0, -8.0)), tuple(a + (26.0, 30.0, -8.0))], width=44.0, per=0.12, size=(4.0, 11.0))
    for (sx, sn, yw, s) in ((300.0, 318.0, 4.2, 1.0), (-1180.0, 180.0, 5.2, 0.9), (1475.0, -190.0, 3.4, 1.05), (1020.0, 470.0, 4.6, 0.9), (-700.0, 430.0, 4.9, 0.85)):
        skull(rng, (sx, sn, float(ground_h(sx, sn))), yw, s)
    for (bx, bn) in ((800.0, 520.0), (1150.0, 560.0), (-960.0, 400.0)):
        g = float(ground_h(bx, bn))
        long_bone(rng, (bx, bn, g + 10.0), (bx + 190.0, bn - 40.0, g + 10.0), 11.0)
    # ---- THE CLAW SCORES, fanning from where she lands, and deep
    for a_deg in (200.0, 262.0, 318.0):
        a = math.radians(a_deg)
        at = (MARK[0] + math.cos(a) * 430.0, MARK[1] + math.sin(a) * 430.0, 0.0)
        K.claw_scores(mb, rng, at, (math.cos(a), math.sin(a)), z=lambda X, N: floor_h(X, N) - 6.0, count=3, length=500.0, gap=74.0, width=27.0, lift=7.0, rim="#e3dccb")
    # ---- THE FEATHERS: a person long, flat on the floor (cup 0.04, 4 off the rock), none in the air
    for (fx, fn, yw, ln) in ((-1250.0, -1250.0, 0.5, 560.0), (-300.0, -520.0, 2.6, 540.0), (520.0, -1340.0, 1.9, 590.0), (980.0, -900.0, 0.2, 520.0), (-720.0, -110.0, 1.2, 500.0),
                             (120.0, -1980.0, 2.9, 540.0), (1260.0, -420.0, 2.2, 500.0), (-1560.0, -1750.0, 0.9, 520.0), (640.0, 160.0, 0.4, 480.0), (2050.0, -760.0, 0.1, 470.0),
                             (-200.0, 120.0, 2.0, 460.0)):
        g = float(floor_h(fx, fn))
        tip = (fx + math.cos(yw) * ln, fn + math.sin(yw) * ln)
        K.feather(mb, rng, (fx, fn, g + 4.0), (tip[0], tip[1], float(floor_h(*tip)) + 5.0), width=0.2, cup=0.04)
    for (fx, fn, yw) in ((-640.0, 600.0, 0.3), (1180.0, 700.0, 2.5)):
        g = float(ground_h(fx, fn))
        K.feather(mb, rng, (fx, fn, g + 4.0), (fx + math.cos(yw) * 470.0, fn + math.sin(yw) * 470.0, g + 5.0), width=0.2, cup=0.04)
    # ---- and three of the flock's, small, turning in the updraft OVER THE GORGE'S HEAD, under the floor's level (the look-at
    # there says feathers hang in the wind; none is over floor, and none across the front lip, where the blockout's
    # seemed to carry the player)
    for (fx, fn, fz, yw) in ((1760.0, -1420.0, -260.0, 0.7), (1930.0, -1190.0, -520.0, 2.3), (1640.0, -1800.0, -420.0, 4.0)):
        d3 = np.array([math.cos(yw), math.sin(yw), 0.5])
        K.feather(mb, rng, (fx, fn, fz), tuple(np.array([fx, fn, fz]) + d3 * 150.0), width=0.26, cup=0.16)
    # ---- the shelf's outer edge: a line of fallen stones, low (nobody stands south of them)
    pts = [(xx + rng.uniform(-30, 30), -872.0 + rng.uniform(-6, 8), float(floor_h(xx, -872.0)) - 4.0) for xx in np.arange(1640.0, 2950.0, 74.0)]
    K.rubble(mb, rng, pts, size=(14.0, 34.0))
    # ---- grit along the cliffs' feet
    back = FACES["back"]
    m = (back.line[:, 0] > -460.0) & (back.line[:, 0] < 3000.0) & (back.line[:, 1] < 600.0)
    for seg in (np.nonzero(m & (back.line[:, 0] < 200.0))[0], np.nonzero(m & (back.line[:, 0] > 1560.0))[0]):
        if len(seg) > 4:
            pts = [(float(q[0]), float(q[1]), float(floor_h(q[0], q[1])) - 2.0) for q in (back.at(float(back.s[i]), float(floor_h(*back.line[i])) + 6.0, out=10.0)[0] for i in seg[::3])]
            K.grit(mb, rng, pts, width=56.0, per=0.085, size=(4.0, 15.0))
    # ---- a few tufts on the high shelves, grey-green (the only plants)
    grey_green = ["#8f937f", "#888c79", "#979b87", "#82867a"]
    for s in np.arange(300.0, float(back.s[-1]) - 300.0, 560.0):
        p = back.ledge(1, s + rng.uniform(-150, 150), inset=rng.uniform(0.3, 0.7))
        if p is not None and rng.uniform() < 0.6:
            K.cushions(mb, rng, [p + (rng.uniform(-30, 30), rng.uniform(-10, 10), 0) for _ in range(2)], size=(13.0, 26.0), colours=grey_green)


# --------------------------------------------------------------------------- the Mist, the spire, the far sea
PIN_FAR = ((7600.0, 17000.0), FAR + 1320.0, 360.0)
PIN_FAR2 = ((15500.0, 26000.0), FAR + 1500.0, 520.0)


def spire(px, pn, pz):
    r = np.random.default_rng(3170871)
    foot = NEAR - 300.0
    corners = np.radians(np.array([-206.0, -158.0, -112.0, -62.0, -14.0, 38.0, 88.0, 128.0, 154.0]))     # seven unequal sides; its seam at the back
    rad = np.array([306.0, 330.0, 286.0, 322.0, 296.0, 318.0, 300.0, 296.0, 306.0])
    ring = [(px + q * math.cos(a), pn + q * math.sin(a)) for a, q in zip(corners, rad)]
    st = slab_strata(r, pz - foot + 40.0, length_of(ring), z0=foot, proud_out=(16.0, 34.0), **dict(BED, band=(60.0, 190.0), cracks=1.0, crack_step=12.0, joint=(200.0, 700.0), unjointed=0.4))
    f = K.cliff(mb, r, ring, foot, pz, side="right", batter=0.085, relief=16.0, facets=(160.0, 320.0), corner=14.0, st=st, lichen=0.12, streaks=1.0, mist=FADE, value=CLIFF_VALUE * 0.94, step=9.0)
    top = [tuple(f.at(float(s), pz - 2.0)[0][:2]) for s in f.s[:-1:2]]
    K.plan_floor(mb, top, pz - 3.0, lambda X, N: K.limestone_floor(X, N, seed=11, joints=0.5)[0] * CLIFF_VALUE, step=14.0)


def build_mist():
    rng = np.random.default_rng(317085)
    V_ = MIST_VALUE
    low = FACES["low"]
    px, pn, pz = PERCH
    feet = [(px, pn, 300.0)]
    for fc in (low, FACES["lowe"]):
        for sv in np.arange(0.0, float(fc.s[-1]), 300.0):
            q, _n = fc.at(sv, NEAR + 1.75 * SWELL)
            feet.append((float(q[0]), float(q[1]), 150.0))
    tmp = B.MB()
    K.mist_sea(lambda _m, _p=0: tmp, rng, NEAR, (-5200.0, -3600.0, 5200.0, -300.0), eye=EYE, swell=SWELL, puff=(520.0, 230.0), step=45.0, feet=feet,
               towers=[(2900.0, -1700.0, 260.0, 150.0)], crease=0.2, top=0.05, form=0.2, value=V_)
    # BETWEEN THE WALLS IT IS THE GORGE'S COLOUR (STYLE.md: hex 8e90ad; a pale bank under a lip read in the game's frame as
    # a floor a person down): by distance north of the open side, over 900 (the Watch Steps' rule for an open side)
    V = np.concatenate(tmp.V).astype(float)
    C = np.concatenate(tmp.C).astype(float)
    g = (ARGS["gorge"] * sm((V[:, 1] + 2500.0) / 900.0))[:, None]
    mb("mist").add(V, C * (1 - g) + C * (K.col("mist_deep") * GORGE_ADJ / K.col("mist"))[None, :] * g, quads=np.concatenate(tmp.Q), smooth=True)
    # vapour against the rock where the lowest sight lines end (a spot each, not a row: the Drill Yard's rule), in the
    # gorge's own colour: the Mist's edge is banks, never a level floor's line
    if ARGS["wisp"] > 0:
        K.mist_wisps(mb, rng, [(1700.0, -1030.0, NEAR + 150.0), (2200.0, -1060.0, NEAR + 190.0), (2700.0, -1050.0, NEAR + 140.0), (1480.0, -1420.0, NEAR + 120.0),
                               (1300.0, -1700.0, NEAR + 110.0)], size=(230.0, 430.0), colour=K.col("mist_deep") * GORGE_ADJ * V_)
    # the spire: the same rock, standing out of the Mist in the gorge's head
    # (the scale pass: the kit's pinnacle was a smooth pale drum with a skirt; it is drawn and thrown away, so the stream lands
    # where it did, and the spire is a face on a closed line in the pillar's square slabs, leaning in as it rises)
    K.pinnacle(lambda _m, _p=0, _t=B.MB(): _t, rng, (px, pn, NEAR - 300.0), pz, 300.0, taper=0.5, sides=6, far=0.0, mist=FADE, lean=(20.0, 10.0), segs=30, ledges=0.5, crown=0.0, beds=0.7,
               vapour=False, flat_top=True)
    spire(px, pn, pz)
    # the open sea, over the low cliff at the top right
    K.far_mist(mb, rng, FAR, (-30000.0, 1900.0, 42000.0, 72000.0), eye=EYE, swell=FAR_SWELL,
               feet=[(PIN_FAR[0][0], PIN_FAR[0][1], 2.0 * PIN_FAR[2]), (PIN_FAR2[0][0], PIN_FAR2[0][1], 2.0 * PIN_FAR2[2])],
               cell=(4200.0, 7000.0), crease=0.3, top=0.2, thin=(16000.0, 42000.0), far=(19000.0, 30000.0), pale=0.6, haze="#b9b7ca", step=260.0, value=FAR_VALUE)
    for (x, n), top, r in (PIN_FAR, PIN_FAR2):
        tmp = B.MB()                                                  # (a facet that looks at the sun came out of the grade white: the Long Ledge's)
        K.pinnacle(lambda _m, _p=0: tmp, rng, (x, n, FAR - 300.0), top, r * 0.8, taper=0.5, sides=6, far=0.8, mist=K.mist_fade(FAR, FAR_SWELL, over=900.0), lean=(60.0, 0.0),
                   segs=24, ledges=0.7, crown=0.6, beds=0.7, vapour=False, mat="rock_far")
        kw = dict(quads=np.concatenate(tmp.Q)) if tmp.Q else {}
        if tmp.T:
            kw["tris"] = np.concatenate(tmp.T)
        mb("rock_far").add(np.concatenate(tmp.V), np.concatenate(tmp.C) * ARGS["pin"], uv=np.concatenate(tmp.UV), smooth=True, **kw)
        where("a far pinnacle's top", (x, n, top))
    # three of the flock, far off over the sea: specks
    for (x, n, h, yaw, span) in ((6500.0, 12000.0, -1750.0, 0.5, 210.0), (9400.0, 14000.0, -2250.0, 2.8, 230.0), (5300.0, 10500.0, -1300.0, 1.4, 190.0)):
        c = hexc("#4b4a55")
        o = np.array([x, n, h])
        fw, sd = np.array([math.cos(yaw), math.sin(yaw), 0.0]), np.array([-math.sin(yaw), math.cos(yaw), 0.0])
        B.tube(mb("cloth"), [o - fw * span * 0.14, o + fw * span * 0.14], span * 0.035, c, sides=4)
        for side in (-1.0, 1.0):
            B.tube(mb("cloth"), [o, o + sd * side * span * 0.25 + UP * span * 0.07, o + sd * side * span * 0.5 + UP * span * 0.02], [span * 0.04, span * 0.035, span * 0.01], c, sides=4)
        where("a bird", o)


def main():
    build_faces()
    build_floor()
    build_mouth()
    build_nests()
    build_great()
    build_bones()
    if not BATTLE:                  # the arena draws its own sky and Mist all round (battle_arena.py)
        build_mist()
    paint_lime()
    if weather.ON and not BATTLE:                             # the seventh pass: the bare plateau behind the shelf, at the picture's upper right
        weather.growth.scatter(K, mb, 3170801, [(1800.0, -330.0), (3650.0, -600.0), (3750.0, 780.0), (1850.0, 600.0)], lambda x, n: top_back(np.array([x])),
                               stones=26, tufts=46, cushions=16, size=(34.0, 150.0))
    MATS = K.materials()
    deep = K.lerp(K.col("mist"), K.col("mist_deep") * GORGE_ADJ, ARGS["gorge"])
    MATS["rock"] = K.mat_limestone("rock", mist=deep * MIST_VALUE, far=deep * MIST_VALUE)
    # (the scale pass: a far pinnacle's foot goes into the FAR sea: at the gorge's MIST_VALUE it was a third lighter than the
    # sea round it, a white bell standing on the water)
    MATS["rock_far"] = K.mat_limestone("rock_far", mist=K.col("mist") * FAR_VALUE * 0.92, far=K.FAR_AIR * FAR_VALUE * 0.8)
    weather.age(MATS)
    K.build(MBS, MATS)
    K.sunlight(S)
    if ARGS["bounce"] > 0:
        S.sc.cycles.transparent_max_bounces = 32              # the gorge's wisps are lumps behind lumps (the stronger pass)
    if ARGS["cloud"] > 0:
        # ONE cloud's shadow, ON THE WALL ABOVE THE SHELF (the header: what the sun cannot do). A wall point z up lies
        # 0.385 (z - 350) north of the ellipse's middle: nothing on the shelf's own floor, full from 270 over it up
        K.cloud_shadow([(2380.0, -95.0, 350.0, 900.0, 300.0, 0.85 * ARGS["cloud"]), (2750.0, 300.0, 1000.0, 1100.0, 450.0, 0.7 * ARGS["cloud"])], sun=SUN_DIR, edge=0.45, ragged=0.22)
    if ARGS["fill"] > 0:
        # the buttress's face looks away from the sun over a pale sunlit floor: one soft light from low over the floor,
        # in the floor's own colour cooled, looking up at it (lit by the sky alone such a face is a hole)
        S.area("FloorFill", (-900.0, -1500.0, 260.0), 1500.0, colour=(0.9, 0.91, 1.0), power=2400.0 * ARGS["fill"], aim=(-0.8, 0.46, 0.38))
    if ARGS["bay"] > 0:
        # the pillar's bay behind the banners lies in the nest's own shadow: lit by the sky alone it was a black hole
        # beside the red banner. The open sky over it, as one soft light
        S.area("BaySky", (1250.0, 760.0, 1700.0), 700.0, colour=(0.8, 0.88, 1.0), power=1500.0 * ARGS["bay"], aim=(0.0, 0.15, -1.0))
    if BATTLE:
        import bpy
        S.build_meshes()
        out = S.room.out.parent / "stormroc_battle"
        out.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "scene_battle.blend"))
        faces = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
        print(f"battle scene: {len(bpy.data.objects)} objects, {faces} faces -> {out / 'scene_battle.blend'}")
        for o in bpy.data.objects:
            if o.type == "MESH":
                print(f"  {o.name}: {len(o.data.polygons)} faces, uv {[u.name for u in o.data.uv_layers]}, mats {[m.name for m in o.data.materials]}")
        return
    (S.room.out / "lights.json").write_text(json.dumps({}, indent=1), encoding="utf-8")
    S.render()


main()

"""HG_GATE (31710) -- the Spur Gate, the ART PASS: a wall made of the ship that stranded them, across the only way in.

    py studies/aerie-campaign/artpass/art.py window --room gate --walk 14            (what the game shows from where)
    py studies/aerie-campaign/artpass/art.py dry    --room gate --scale 4 --npz      (no Blender: the composition)
    py studies/aerie-campaign/artpass/art.py render --room gate [--spp 160] [--res 100] [-- --cloud 1 --bounce 1 ...]

Same camera (out/gate/cam.json: "ext", pitch 28, 384 x 448; the game shows 224 rows of it, following the walker), same
ground plan (plans/gate.py: the path at 0, the ramp, the forecourt at 300, the passage through the gate, both doors, the
sentry, four look-at spots, two markers, the palisade as front piece 10 and the leaves as front piece 11). Only the
picture changes. No lamp: one render. Nothing in kit.py is changed or added.

THE VALUES THE EPILOGUE ROOM (HG_GATE_E) CHANGES are the first block below: BAYS_OUT (the palisade's sections taken
down: the posts stay), STACKS (their planks stacked), CREST ('leaning', 'face' or None), SUN_DIR and SUN (dawn from the
east), WARM, CAMP_STRIP (the hull over the wall, stripped further).

THE GAME'S WINDOW DECIDED THE PICTURE (``art.py window``; the README has the table). Rows 0 to 29 are never shown. The
palisade's top is canvas row 121. From the ramp's head (where the sentry sees the party) the window's top is row 120:
the wall and nothing over it. From the forecourt's middle it is row 93; from the wall's foot, the look-at spots and the
gateway, rows 63 to 71. So "the camp over the palisade" is canvas rows 63 to 121, and on a camera pitched 28 degrees
down those rows are the yard's GROUND from 2,150 to 5,400 north of the wall, seen from above.

THE CAMP IS THE DRILL YARD'S, AT ITS REAL PLACE AND SIZE: plans/yard.py's own numbers and the kit's own builders, the
Yard's frame laid door to door on this one (``CAMP``: the Yard's way out at its -2650 is this room's passage end at 600,
its x = 0 is this room's gate axis). Built in the Yard's frame through a batch that moves it here and takes its colours
a fifth and more into the air's (``Camp``), so the wall reads in front of it. What that puts in the window:
  - the hull, keel up, its stripped ribs toward the gate: rows 51 to 110 over the wall's west half
  - the stern cabin, left of the wall's west end, over the shoulder's rock: its head row with "THI" (the wall has
    "STLE"), its poop and stovepipe; its windows are behind the rock
  - the drill square's pebbles, the roster board, the sword dummies, the forge's foot (rows 63 to 76)
  - the vegetable terraces' north end at the canvas's right edge, rows 45 to 70
AND WHAT IT PUTS OUTSIDE IT: the Signal Tower stands 8,300 north of the wall, and its foot is canvas row 27, its deck
off the canvas's top: the game never shows it from this room. It is built where it stands and nothing is spent on it.
The forge's smoke and the Yard's two signal pennants are over the canvas's top too. A far thing comes down the canvas
only by coming nearer or standing lower (ARTPASS.md, the Bell Loft): to show the tower the camp would have to be drawn
7,000 nearer than it is.

THE BRIEF (brief/gate.md) in its own order:
  1. the camp over the palisade: above
  2. the planks: kit.hull_planks set on end (pink, each plank's piece of the cream stripe at its own height, rivet rows
     with rust tears, bare silvered ones); the ship's name board fixed across the bay west of the gate as its rail: the
     painted thistle and "STLE" in the stern's cream letters (kit.lettering, kit.painted_thistle)
  3. the posts and shores: kit.rib (dark, curved, bolted); the west sections on a dry-stone wall laid level
     (kit.dry_wall), the rest on a rubble footing; the gate's posts and lintel heavy timber with ship's knees
  4. the crest: a wooden shield leaning on the dry-stone wall, its back to us: boards, two battens, the two iron
     hooks; a finger of red and of gold round its rim; thistles grown up before it
  5. the watch platform: reed hurdles (kit.windbreak) lashed to its west rail and the west half of its front rail, a
     horn, a ladder's head, THE ROOM'S ONE FRESH RED CLOTH: the signal pennant, low on its pole so the window shows it
  6. whitewash: kerb stones along the ramp's drop side and round the forecourt's lip, the gate posts' feet, the bar's
     ends
  7. the forecourt: swept earth over rock (the 'earth' material's broom arcs), the lectern with its open log squared to
     the wall, a boot-scraper; reed windbreaks along the east lip
  8. the left slope: bare bedded rock in two tiers, tufts and thistles, no pines
  9. the Mist: this camera sees it only past the forecourt's south-east corner, at the foot of the yard's own flank

THE SUN IS THE CAMPAIGN'S (it travels east-north-east, 51 degrees up) AND IT DECIDED THE LAND WEST OF THE FORECOURT:
  - the shoulder's second tier comes forward to the forecourt's north-west corner as a knob 1,000 over the floor: its
    shadow lies on the wall's west sections and on the crest (the brief: "the crest stands in shade"), and ends short
    of the name board
  - the wall looks south: the sun rakes it (three tenths of its light). The east leaf, swung in, looks west-south-west
    into the sun; the west leaf looks away from it
  - WHAT THE SUN CANNOT DO: "the light gathers on the gateway". Nothing shades the forecourt's east half. One cloud's
    shadow lies on the forecourt's south-east and on the cliff under it (STYLE.md allows it); the gateway is left lit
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
import planlib as PL  # noqa: E402

sys.path.insert(0, str(HERE))
import kit as K  # noqa: E402
import weather  # noqa: E402

A, B = K.A, K.B
hexc, pick = B.hexc, B.pick
UP = K.UP
sm = K.smooth

# =========================================================================== THE VALUES THE EPILOGUE ROOM CHANGES
BAYS_OUT = ()                       # the palisade's sections taken down, by their number in BAYS (0 the westmost). HG_GATE_E:
                                    # about half of them, e.g. (2, 3): the posts and the dry-stone wall stay
STACKS = []                         # [(x, n, yaw degrees, count)]: their planks stacked for the bridge (kit.plank_stack)
CREST = "leaning"                   # 'leaning' (its back to us), 'face' (turned face out) or None (gone)
SUN_LIFT = -8.0                     # degrees the campaign's sun is raised (+) or lowered (-), 10 at most. Lowered: the ridge's
                                    # shadow reaches across the crest (at the campaign's 51 degrees it covered its west half only)
SUN_DIR = None                      # None = the campaign's sun. HG_GATE_E: dawn, e.g. (-0.90, 0.25, -0.36)
SUN = dict(energy=5.8, colour=(1.0, 0.94, 0.85), sky="#9db0f0", sky_strength=0.7)
WARM = K.SPUR_WARM                  # the room's grade (finish --warm): the kit takes it back out of the Mist. Change the two together
CAMP_STRIP = None                   # the share of the hull stripped to its ribs; None = the Yard's plan (0.16)
# one cloud's shadow [(x, n, up, rx, rn, strength)]: the forecourt's south-east and the cliff under it; the second spot,
# set at the front cliff's own height, is the same cloud's reach over one bed the corner's shadow and the lip left lit
# (a warm trapezoid in the game's frame from the path; third polish pass). It falls on nothing walkable
CLOUDS = [(950.0, -1300.0, 300.0, 720.0, 520.0, 0.55), (720.0, -1380.0, -430.0, 330.0, 170.0, 0.75)]

ARGS = {"flags": 1.0, "swing": -1.0, "cloud": 1.0, "bounce": 1.2, "fill": 0.5, "red": 1.8, "grey": 0.35, "rim": 0.36, "hard": 1.0, "camp": 0.38, "paint": 1.25, "knob": 1200.0, "flat": 0.0, "lift": -99.0, "slab": 1.0, "cliffslab": 1.0, "reeds": 1.0, "near": 0.3}
_argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for _i in range(0, len(_argv) - 1, 2):
    if _argv[_i].lstrip("-") in ARGS:
        ARGS[_argv[_i].lstrip("-")] = float(_argv[_i + 1])

S = BB.Stage("gate")
PM = S.room.plan()
YP = RM.room("yard").plan()         # the Drill Yard's plan: the camp over the wall is drawn from it
PIECE = {name: pid for pid, (name, _foot) in S.plan.pieces.items()}
P10 = 0 if ARGS["flat"] else PIECE["palisade"]
P11 = 0 if ARGS["flat"] else PIECE["leaves"]
H = float(PM.H_COURT)               # the forecourt (300); the path is 0
PZ, GX, GHW, POST_W = float(PM.PZ), float(PM.GX), float(PM.GATE_HW), float(PM.POST_W)
EYE = (0.0, -5032.0)
MIST = -3700.0                      # the Mist's surface: 4,000 under the yard, as the Yard has it
CAMP = np.array([GX, PM.PASS_N - (-2650.0), H])      # the Yard's frame laid on this one, door to door: (250, 3250, 300)
OVER = 5.0
MIST_VALUE = 1.3                    # the Mist and the rock gone into it, both: this picture shows the Mist only in its bottom right corner, where the
                                    # grade (its vignette too) left the kit's own Mist at hex a09fb4 in the game's frame, under its band
MBS = {}
FACES = {}


def mb(mat, piece=0):
    return MBS.setdefault((mat, piece), B.MB())


_F = S.cam["ff9"]
_POS, _RT, _VT, _FW = (np.array(_F[k], float) for k in ("pos", "right", "vertical", "forward"))


def where(name, p):
    rel = np.array([p[0] - _POS[0], p[2] - _POS[1], p[1] - _POS[2]])
    t = rel @ _FW
    c = S.cam["range"][0] / 2.0 + S.cam["proj"] * (rel @ _RT) / t
    r = S.cam["range"][1] / 2.0 - S.cam["proj"] * S.cam["k"] * (rel @ _VT) / t
    print(f"AT {name}: ({p[0]:.0f}, {p[1]:.0f}, {p[2]:.0f}) -> column {c:.0f}, row {r:.0f}")


def fh(x, n):
    """The floor's height by the plan's own rule: 0 along the path, the ramp climbing north-east to 300 at its head,
    300 on the forecourt (the forecourt's south-west edge is the line where the ramp reaches 300)."""
    return H * np.clip((np.asarray(x, float) + np.asarray(n, float) + 2600.0) / 1000.0, 0.0, 1.0)


def inside(x, n, poly):
    return PL._inside_poly(np.asarray(x, float), np.asarray(n, float), poly)


def length_of(line):
    p = np.asarray(line, float)
    return float(np.sum(np.linalg.norm(np.diff(p, axis=0), axis=1)))


def nearest_on(line, x, n):
    """The nearest point of a plan polyline to each (x, n)."""
    x, n = np.asarray(x, float), np.asarray(n, float)
    best, bx, bn = np.full(x.shape, np.inf), np.zeros(x.shape), np.zeros(x.shape)
    for (ax, an), (cx, cn) in zip(line[:-1], line[1:]):
        dx, dn = cx - ax, cn - an
        t = np.clip(((x - ax) * dx + (n - an) * dn) / (dx * dx + dn * dn), 0, 1)
        qx, qn = ax + t * dx, an + t * dn
        d = np.hypot(x - qx, n - qn)
        m = d < best
        best, bx, bn = np.where(m, d, best), np.where(m, qx, bx), np.where(m, qn, bn)
    return bx, bn


NEAR_N = (float(PM.PASS_N), float(PM.PZ) + 2150.0)   # the passage's end; where the view over the wall's top begins


def camp_far(x, n):
    """How far gone into the air a spot behind the wall is (this room's frame): a fifth at the wall, more with distance.
    THE STRONGER PASS: the ground framed by the gate is the yard's own, a few paces in, and it came out of the grade
    snow-white lavender while the Yard's own picture has it tan: ``near`` of the wall's share at the passage's end, the
    whole share by the first ground seen over the wall's top (``NEAR_N``), so the camp over the wall is as it was.
    ``near 1`` gives the old."""
    x, n = np.asarray(x, float), np.asarray(n, float)
    d = np.hypot(x - EYE[0], n - EYE[1])
    k = ARGS["near"] + (1.0 - ARGS["near"]) * sm((n - NEAR_N[0]) / (NEAR_N[1] - NEAR_N[0]))
    return ARGS["camp"] * k + 0.42 * np.clip((d - 7200.0) / 8000.0, 0, 1)


AIR = np.asarray(K.FAR_AIR, float) * (K.unwarm(WARM) if WARM else 1.0)


class Camp:
    """A batch that takes what the kit builds in THE YARD'S frame, moves it to this room's and takes its colour into
    the air's by distance (the brief: the camp paler and lower in contrast than the wall)."""

    def __init__(self, m, pale):
        self._m, self._pale = m, pale

    def add(self, v, col, *a, **kw):
        v = np.asarray(v, float).reshape(-1, 3) + CAMP
        c = np.asarray(col, float)
        if self._pale:
            if c.ndim == 1:
                c = np.broadcast_to(c[None, :3], (len(v), 3))
            c = c[:, :3] + (AIR[None, :] - c[:, :3]) * camp_far(v[:, 0], v[:, 1])[:, None]
        return self._m.add(v, c, *a, **kw)

    def __getattr__(self, name):
        return getattr(self._m, name)


def cmb(mat, piece=0):
    return Camp(mb(mat, 0), mat not in ("rock", "earth", "mist", "mist_wisp", "mist_thin", "smoke"))


def far_y(x, n):
    """camp_far for a point in the Yard's frame (what kit.cliff(far=) is given there)."""
    return camp_far(np.asarray(x, float) + CAMP[0], np.asarray(n, float) + CAMP[1])


# --------------------------------------------------------------------------- the land's lines (this room's frame)
_D = np.subtract(PM.RAMP_B, PM.RAMP_A)
_D = _D / np.linalg.norm(_D)
_RT2 = np.array([_D[1], -_D[0]])                                  # the ramp's right hand: south-east, the drop
A_SE = tuple(np.asarray(PM.RAMP_A) + _RT2 * PM.PATH_HW)
B_SE = tuple(np.asarray(PM.RAMP_B) + _RT2 * PM.PATH_HW)
B_NW = tuple(np.asarray(PM.RAMP_B) - _RT2 * PM.PATH_HW)
PATH_S, PATH_N = PM.PATH_Z - PM.PATH_HW, PM.PATH_Z + PM.PATH_HW
_JOIN = (PM.RAMP_A[0] + PM.PATH_HW * math.cos(math.radians(-67.5)), PM.RAMP_A[1] + PM.PATH_HW * math.sin(math.radians(-67.5)))
CORNER_NW = (B_NW[0] + _D[0] * (PATH_N - B_NW[1]) / _D[1], PATH_N)
EDGE = 45.0                         # the land's lip stands this far outside the floor's edge: the kerb stones' strip
# the lip in front: the path's south edge, the ramp's drop side, the forecourt's front and east lips (the floor's own
# edge moved EDGE out), to the wall's east end
LIP_F = [(-2600.0, PATH_S - EDGE), (PM.RAMP_A[0] + 10.0, PATH_S - EDGE), (A_SE[0] + 28.0, A_SE[1] - 36.0), (B_SE[0] + 30.0, B_SE[1] - 34.0),
         (1010.0, -1420.0 - EDGE), (1250.0 + EDGE + 30.0, -1110.0), (1335.0, 40.0), (1350.0, 175.0)]
# the spur's east flank behind the wall: out to the Yard's own lip (the Yard's picture shows ground this far east), and on
# round the tip as the Yard has it
LIP_E = [(1310.0, 120.0), (1372.0, 150.0), (2180.0, 470.0), (2400.0, 850.0), (2640.0, 1350.0)]
LIP_N = [(2640.0, 1350.0), (2700.0, 1750.0), (2950.0, 2850.0), (3000.0, 3850.0), (2800.0, 5050.0), (2500.0, 6450.0), (1950.0, 7750.0), (1350.0, 8750.0),
         (650.0, 9500.0), (-350.0, 9900.0), (-1450.0, 10100.0), (-2450.0, 10200.0)]
# the shoulder's first tier (430 over the floor it stands on): the path's north edge, the ramp's left side for its first
# 170, then BACK from the floor: the nose between the ramp's head and the forecourt's west corner, and a strip 110 and
# more wide along the forecourt's west side, stay bare low rock (a tier standing on the plan's own line there stood
# between the camera and whoever walks the forecourt's west edge: the dry run's audit, 46% of a walker)
SH1 = [(-2600.0, PATH_N), CORNER_NW, (-630.0, -1668.0), (-640.0, -1560.0), (-800.0, -1330.0), (-760.0, -1000.0), (-840.0, -500.0), (-920.0, -200.0), (-1070.0, 150.0), (-1090.0, 240.0)]
# its second tier (1,300: the Yard's own second tier): along the path 520 back; THE KNOB at the forecourt's north-west
# corner; the knob's back face behind the wall's west end; then the Yard's second tier north
T1, T2, TA, LOW2 = 430.0, float(ARGS["knob"]), 730.0, 900.0
_SHA = [(-2100.0, 800.0), (-2400.0, 1850.0), (-2350.0, 2490.0), (-1650.0, 2900.0), (-1570.0, 3850.0), (-1600.0, 5650.0), (-1850.0, 7050.0), (-2150.0, 8550.0),
        (-2450.0, 10200.0)]                                       # the Yard's first tier's foot (its SH_A), here
_SHB = [tuple(p) for p in K.offset_line(_SHA, 520.0)]
SH2 = [(-2600.0, -1240.0), (-1500.0, -1240.0), (-1150.0, -1120.0), (-900.0, -900.0), (-930.0, -500.0), (-990.0, -200.0), (-1130.0, 150.0), (-1500.0, 440.0),
       (-2050.0, 760.0), (-2560.0, 1000.0)] + [p for p in _SHB if p[1] > 1500.0]
SHA = [(-2040.0, 730.0)] + _SHA


def shelf1(x, n):
    """The first tier's top: 430 over the floor beside it (the ramp's own slope along the ramp)."""
    return fh(x, n) + T1


def top2(x, n):
    """The second tier's top: 900 (600 over the forecourt), and 1,300 on THE RIDGE at the forecourt's north-west corner
    (what throws the crest's shade: no wider than it need be, so the stern cabin shows over the rock west and north of
    it) and from the Yard's own second tier on (west of -2500), which is 1,300 in that room."""
    x, n = np.asarray(x, float), np.asarray(n, float)
    ridge = sm((x + 1320.0) / 110.0) * sm((-40.0 - n) / 150.0) * sm((n + 900.0) / 150.0)
    return LOW2 + (T2 - LOW2) * np.maximum(ridge, sm((-2500.0 - x) / 120.0))


def yard_z(x, n):
    """The camp's ground (this room's frame): the forecourt's level, rising a little toward the tip (the Yard's)."""
    return H + 140.0 * np.clip((np.asarray(n, float) - CAMP[1] - 2600.0) / 2600.0, 0, 1)


# --------------------------------------------------------------------------- the beds
THIN = dict(unjointed=1.0, band=(45.0, 210.0), cracks=0.6)
THIN_HANG = dict(unjointed=1.0, band=(50.0, 230.0), cracks=0.6, proud=0.2)
BED = dict(out=(-24.0, 32.0), joint=(320.0, 1500.0), joint_depth=16.0, joint_width=11.0, soft=0.25, flutes=0.42, flute_depth=22.0, crack_depth=50.0,
           crack_step=34.0, proud=0.2, sheer=0.8, rain=1.3, tones=0.14)
BED.update(THIN)


class HardBeds(K.GaleStrata):
    """THIN BEDS ARE HARD (the Roost's second follow-up, copied: ``roost.py: HardBeds``). The village's bed has a foot
    weathered back by 42 to 80, a top worn round by 18 and a swell of 30 whatever its thickness: on beds 45 to 210 thick
    that is the whole bed, and a sunlit wall is a stack of pillows. ``hard`` of the three is taken back out."""
    hard = 0.0

    def offset(self, X, Hh):
        X, Hh = np.broadcast_arrays(np.asarray(X, float), np.asarray(Hh, float))
        o = super().offset(X, Hh)
        if self.hard <= 0:
            return o
        k, p = self.bed(X, Hh)
        w = self.hard
        ledge = np.maximum(self.ledge_floor + 0.9 * B.fbm(X / 420.0 + self.seed, k * 3.1, 2, 13), 0)
        o = o + w * 0.67 * np.where(self.soft[k], 80.0, 42.0) * ledge * (1 - sm(p / 0.24))
        o = o + w * 18.0 * sm((p - 0.82) / 0.18)
        return o - w * 0.75 * 30.0 * (B.fbm(X / 110.0 + self.seed, Hh / 110.0, 4, 77) - 0.5)


def hard_strata(rng, height, length, **kw):
    st = HardBeds(rng, height, length, **kw)
    st.hard = ARGS["hard"]
    return st


class SlabBeds(HardBeds):
    """SQUARE SLABS (the fourth polish pass, for the shoulder's two tiers; the Roost's ``SlabBeds``, copied, not
    imported). Hard beds still keep a third of the village's undercut over the bed's lower quarter and a proud bed's top
    worn back over its upper 40%: at the game's size the first tier beside the path and the ramp read as three or four
    stacked rounded rolls. This takes the village's profile out whole: each bed a square face, a narrow dark parting
    ``notch`` high and ``cut`` deep at its foot, a small ``bevel`` at its top, less ``rough``; a proud bed keeps its
    proud with a square top. The same beds, joints, proud beds, flutes and cracks at the same heights (nothing more is
    drawn from any stream), so no stone, tuft or thistle moves. ``slab 0`` gives the hard beds back."""
    notch, cut, bevel, rough = 12.0, 34.0, 5.0, 9.0

    def offset(self, X, Hh):
        if ARGS["slab"] <= 0 or self.hard <= 0:
            return super().offset(X, Hh)
        X, Hh = np.broadcast_arrays(np.asarray(X, float), np.asarray(Hh, float))
        o = K.GaleStrata.offset(self, X, Hh)
        k, p = self.bed(X, Hh)
        fb = B.fbm
        # the village's profile, out whole (Strata.offset's terms, less what GaleStrata's ``sheer`` already took)
        ledge = np.maximum(self.ledge_floor + 0.9 * fb(X / 420.0 + self.seed, k * 3.1, 2, 13), 0)
        o = o + np.where(self.soft[k], 80.0, 42.0) * ledge * (1 - sm(p / 0.24))
        o = o + 18.0 * sm((p - 0.82) / 0.18)
        o = o - 26.0 * (1.0 - self.sheer) * (0.5 - p)
        sw = fb(X / 110.0 + self.seed, Hh / 110.0, 4, 77) - 0.5
        o = o - 30.0 * sw + self.rough * sw
        # a proud bed's worn-back top, square: its bevel only in the top tenth
        if self.proud.any():
            pr = self.proud[k] * self._there(X, k) * sm(p / 0.07)
            o = o + pr * 0.45 * (sm((p - 0.6) / 0.4) - sm((p - 0.9) / 0.1))
        # the parting: square, narrow, dark at each bed's foot
        th = (self.beds[k + 1] - self.beds[k])
        return o - self.cut * (1 - sm(p * th / self.notch)) - self.bevel * sm((p - 0.9) / 0.1)


def slab_strata(rng, height, length, **kw):
    st = SlabBeds(rng, height, length, **kw)
    st.hard = ARGS["hard"]
    return st


def cliff_strata(rng, height, length, **kw):
    """THE STRONGER PASS: the cliff under the lips (the front, its deep hem, the east and north flanks) in square slabs
    too. Hard beds still read at game size as a stack of rounded rolls along the forecourt's front (the largest
    surface in the frame from the path and in the bottom of every forecourt frame). The same beds from the same
    stream (``SlabBeds`` draws nothing more), so the cloud's second spot, the kerb and the Mist stay where they were.
    ``cliffslab 0`` gives the hard beds back."""
    return (slab_strata if ARGS["cliffslab"] > 0 else hard_strata)(rng, height, length, **kw)


def top_edge(face, top):
    """A standing face's own top edge in plan (its line moved back by what it leans), OVER past it: a shelf's lip."""
    tp = np.broadcast_to(np.asarray(top(face.line[:, 0], face.line[:, 1]) if callable(top) else top, float), (len(face.line),))
    rows = np.clip(np.searchsorted(face.hs, tp) - 1, 0, len(face.hs) - 1)
    return face.line + face.nrm * (face.off[rows, np.arange(len(tp))] + OVER)[:, None]


def rock_far(x, n):
    d = np.hypot(np.asarray(x, float) - EYE[0], np.asarray(n, float) - EYE[1])
    return 0.6 * np.clip((d - 6600.0) / 9000.0, 0, 1) ** 0.9


CLIFF_VALUE = 0.9
# THE SCALE PASS. The two tiers' tops ran on the face's own relief (joints 16 to 50 deep cut to the very rim) and the shelf
# laid on them could not follow: a rim torn like cloth, with saw teeth. The relief comes in over this much under each rim now
RIM = (70.0, 110.0)
# and THE FORECOURT'S CORNER: under the lip's bed the face stands back 140 to 240, more than its corners are round (46), so
# at the two corners of the front the sheet folded through itself, a crumpled crease from the lip to the picture's foot.
# The face is left out there and a BUTTRESS of the same beds stands in its place, 100 back from the lip, square-cornered
BUTTRESS = [(900.0, -980.0), (770.0, -1340.0), (965.0, -1365.0), (1227.0, -1069.0), (1236.0, -760.0), (1080.0, -700.0)]
BUTT_TOP = 205.0                    # inside the lip's own bed (its underside is about 182)


def buttress(mb, rng):
    """The front's corner under the lip (``BUTTRESS``, plan points; its seam at the back, inside the rock)."""
    a, b = np.asarray(BUTTRESS[-1]), np.asarray(BUTTRESS[0])
    ring = [tuple((a + b) / 2)] + BUTTRESS + [tuple((a + b) / 2)]
    st = cliff_strata(rng, BUTT_TOP + 2100.0, length_of(ring), z0=-2100.0, joint=(320.0, 1500.0), joint_depth=16.0, joint_width=11.0, soft=0.25, crack_step=30.0,
                      sheer=0.8, flutes=0.0, out=(-14.0, 18.0), rain=0.9, **dict(THIN_HANG, band=(60.0, 230.0), proud=0.0, cracks=0.2))
    K.cliff(mb, rng, ring, -2100.0, BUTT_TOP, side="right", st=st, batter=0.012, relief=12.0, facets=(260.0, 600.0), corner=12.0, step=9.0, lichen=0.1, streaks=0.6,
            shade=(H - 40.0, -1500.0, 0.8), value=CLIFF_VALUE)


def off_corner(x, n, h):
    """What the front's face keeps: everything but the corner the buttress stands in, under the lip's bed."""
    return ~((h < 172.0) & (x > 830.0) & (n < -800.0))
# the shoulder's shelf tops (not its faces): the Spur's grade warms limestone to the swept earth's sand, and the
# tops lie in the sun beside the forecourt; a little darker and a little cooler, they read as rock beside the earth
SHELF_TINT = np.array([0.80, 0.83, 0.90])


def build_faces():
    def rng(k):
        return np.random.default_rng(31710100 + k)
    # ---- under the lips: the floor's own bed standing proud, the face under it in the bed's shadow, darker and bluer
    # with depth (the canvas's bottom row is 1,100 under the forecourt's lip: the Mist is not seen under it)
    prof = K.shelf_profile(LIP_F, fh, bed=118.0, back=(140.0, 240.0), step=9.0, corner=46.0, seed=5)
    st = cliff_strata(rng(10), H + 1700.0, length_of(LIP_F), z0=-1700.0, profile=prof, proud_out=(26.0, 60.0), flutes=0.3, out=(-20.0, 26.0), rain=0.9,
                     joint=(320.0, 1500.0), joint_depth=16.0, joint_width=11.0, soft=0.25, crack_step=30.0, sheer=0.8, **THIN_HANG)
    FACES["front"] = K.cliff(mb, rng(1), LIP_F, -1700.0, fh, side="right", hang=True, st=st, batter=0.03, relief=22.0, facets=(300.0, 800.0), corner=46.0, step=9.0,
                             pin=42.0, lichen=0.1, streaks=0.6, shade=(H - 40.0, -1500.0, 0.8), value=CLIFF_VALUE, keep=off_corner)
    buttress(mb, rng(18))
    # ... and under THAT face's hem, round the forecourt's south-east corner and along its east side, the same rock on down
    # to the Mist (past that corner the camera looks under a face 1,700 deep, and the Mist's light showed there as a
    # white sliver: 0 on ``art.py seams``)
    # (the scale pass: its line stood outside the face it goes on from, and its hem curled out past the corner like a lifted
    # sheet: inside the buttress now)
    deep = [(560.0, -1400.0), (930.0, -1330.0), (1190.0, -1045.0), (1205.0, 40.0), (1230.0, 170.0)]
    st = cliff_strata(rng(17), 2700.0, length_of(deep), z0=MIST - 400.0, proud_out=(26.0, 60.0), flutes=0.3, out=(-20.0, 26.0), rain=0.9, joint=(320.0, 1500.0),
                     joint_depth=16.0, joint_width=11.0, soft=0.25, crack_step=30.0, sheer=0.8, **THIN_HANG)
    K.cliff(mb, rng(7), deep, MIST - 400.0, -1420.0, side="right", hang=True, st=st, batter=0.05, relief=40.0, facets=(300.0, 900.0), corner=60.0, step=26.0, pin=42.0,
            lichen=0.0, streaks=0.4, shade=(H - 40.0, -1500.0, 0.8), mist=K.mist_fade(MIST, 340.0, over=300.0), value=CLIFF_VALUE)
    # ---- the spur's east flank behind the wall's east end: it stands in the open Mist. Rock nearly to the Mist's surface
    fade = K.mist_fade(MIST, 340.0, over=300.0)
    for name, line, step, k in (("east", LIP_E, 14.0, 2), ("north", LIP_N, 44.0, 3)):
        st = cliff_strata(rng(10 + k), H + 4200.0, length_of(line), z0=MIST - 400.0, proud_out=(26.0, 60.0), flutes=0.3, out=(-20.0, 26.0), rain=0.9,
                         joint=(320.0, 1500.0), joint_depth=16.0, joint_width=11.0, soft=0.25, crack_step=30.0, sheer=0.8, **THIN_HANG)
        FACES[name] = K.cliff(mb, rng(k), line, MIST - 400.0, lambda x, n: yard_z(x, n) - 2.0, side="right", hang=True, st=st, batter=0.05, relief=40.0,
                              facets=(300.0, 900.0), corner=60.0, step=step, pin=42.0, lichen=0.1, streaks=0.6, shade=(H - 40.0, MIST + 500.0, 0.8), mist=fade,
                              value=CLIFF_VALUE, far=rock_far)
    # plain rock behind the ends where two faces meet (a cliff's line is drawn in at its ends: far air shows through)
    A.box(mb("stone"), (1385.0, 190.0, -900.0), (130.0, 130.0, 2400.0), hexc("#6f7388"))
    A.box(mb("stone"), (2640.0, 1420.0, -900.0), (160.0, 160.0, 2400.0), hexc("#6f7388"))
    # ---- the shoulder's first tier
    # (the fourth polish: square slabs on both tiers, ``SlabBeds``; ``slab 0`` = hard beds)
    st = slab_strata(rng(14), T1 + H + 40.0, length_of(SH1), z0=-14.0, proud_out=(30.0, 64.0), **dict(BED, band=(30.0, 120.0), out=(-34.0, 40.0), proud=0.3, tones=0.2, cracks=0.25, crack_step=12.0))
    f1 = K.cliff(mb, rng(4), SH1, lambda x, n: fh(x, n) - 14.0, lambda x, n: fh(x, n) + T1, side="right", batter=0.1, relief=30.0, facets=(260.0, 700.0), corner=10.0,
                 st=st, step=9.0, lichen=0.3, streaks=0.9, value=CLIFF_VALUE, pin_top=RIM[0])
    FACES["sh1"] = f1
    e1 = top_edge(f1, lambda x, n: fh(x, n) + T1)

    def shelf_col(seed, pale=0.3):
        return lambda X, N: K.limestone_floor(X, N, pale=pale, joints=0.8, seed=seed, turn=9.0)[0] * CLIFF_VALUE * SHELF_TINT
    poly = [tuple(p) for p in e1[::3]] + [(-1120.0, 300.0), (-1040.0, -20.0), (-930.0, -260.0), (-800.0, -740.0), (-1210.0, -960.0), (-1560.0, -1140.0), (-2600.0, -1140.0)]
    K.plan_floor(mb, poly, lambda X, N: shelf1(X, N) - 3.0 - 9.0 * K.limestone_floor(X, N, seed=29, joints=0.8)[1], shelf_col(29), step=20.0)
    # ---- its second tier, the knob and the Yard's second tier behind it: one face

    def foot2(x, n):
        x, n = np.asarray(x, float), np.asarray(n, float)
        return np.where(n < 160.0, shelf1(x, n) - 14.0, np.where(x > -2070.0, H - 14.0, TA - 14.0))
    st = slab_strata(rng(15), T2 + 60.0, length_of(SH2), z0=0.0, proud_out=(30.0, 64.0), **BED)
    kw2 = dict(side="right", batter=0.07, relief=60.0, facets=(280.0, 800.0), corner=70.0, st=st, step=12.0, lichen=0.25, streaks=1.0, value=CLIFF_VALUE, far=rock_far)
    f2 = K.cliff(mb, rng(5), SH2, foot2, top2, pin_top=RIM[1], **kw2)
    FACES["sh2"] = f2
    e2 = top_edge(f2, top2)
    e2_old = top_edge(K.cliff(lambda *_a: B.MB(), rng(5), SH2, foot2, top2, **kw2), top2)      # what the plants on it were chosen by
    poly = [tuple(p) for p in e2[::3]] + [(-6500.0, 10700.0), (-6500.0, -1300.0)]
    K.plan_floor(mb, poly, lambda X, N: top2(X, N) - 3.0 - 9.0 * K.limestone_floor(X, N, seed=31, joints=0.8)[1], lambda X, N: shelf_col(31, 0.15)(X, N) * 0.8, step=25.0, uv=lambda X, N: np.stack([(rock_far(X, N) > 0).astype(float), rock_far(X, N)], -1))
    # ---- the Yard's first tier (its SH_A), from the knob's back face north
    st = K.strata(rng(16), TA + 40.0, length_of(SHA))
    fa = K.cliff(mb, rng(6), SHA, lambda x, n: yard_z(x, n) - 14.0, TA, side="right", batter=0.14, benches=(530.0,), bench_w=(50.0, 130.0), relief=55.0,
                 facets=(260.0, 700.0), corner=120.0, st=st, lichen=0.35, streaks=0.5, pin_top=110.0, far=camp_far)
    FACES["sha"] = fa
    ea = top_edge(fa, TA)
    poly = [tuple(p) for p in ea[::3]] + [(-3300.0, 10300.0), (-3300.0, 900.0), (-2300.0, 640.0)]
    K.plan_floor(mb, poly, lambda X, N: TA - 3.0 + 0.0 * X, shelf_col(33, 0.3), step=40.0,
                 uv=lambda X, N: np.stack([np.ones(np.shape(X)), camp_far(X, N)], -1))
    # a backstop far behind everything, in far air's colour: whatever sight line still passes the land ends on it
    A.box(mb("rock"), (0.0, 30000.0, 3000.0), (120000.0, 100.0, 30000.0), np.asarray(K.FAR_AIR, float) * 0.85)
    # fallen blocks, tufts, thistles and cushions on the shelves and at the tiers' feet; no pines
    rr = np.random.default_rng(31710190)
    pts = []
    for _ in range(400):
        x, n = float(rr.uniform(-2300.0, -640.0)), float(rr.uniform(-1700.0, 120.0))
        d1 = float(np.hypot(*np.subtract(nearest_on(SH1, np.array(x), np.array(n)), (x, n))))
        d2 = float(np.hypot(*np.subtract(nearest_on(SH2, np.array(x), np.array(n)), (x, n))))
        left1 = not bool(inside(x, n, SH1 + [(2000.0, 240.0), (2000.0, -4000.0), (-2600.0, -4000.0)]))
        left2 = bool(inside(x, n, SH2[:10] + [(-6000.0, 1000.0), (-6000.0, -1240.0)]))
        if left1 and not left2 and d1 > 90.0 and d2 > 70.0:
            pts.append((x, n, float(shelf1(np.array(x), np.array(n))) - 2.0))
    pts = np.array(pts[:120])
    k = len(pts)
    if k:
        K.tufts(mb, rr, pts[: k // 2], size=(45.0, 95.0))
        K.thistles(mb, rr, pts[k // 2: k // 2 + k // 9], size=(140.0, 220.0))
        K.rubble(mb, rr, pts[k // 2 + k // 5: k // 2 + k // 5 + 18], size=(30.0, 80.0))
        K.cushions(mb, rr, pts[k // 2 + k // 5 + 18:], size=(16.0, 36.0))
    top = np.array([(x_, n_, float(top2(x_, n_)) - 2.0) for x_, n_ in zip(rr.uniform(-2300.0, -1150.0, 44), rr.uniform(-1150.0, 600.0, 44))])
    top = np.array([p for p in top if bool(inside(p[0], p[1], [tuple(q) for q in e2_old[::6]] + [(-6500.0, 10700.0), (-6500.0, -1300.0)]))
                    and float(np.hypot(*np.subtract(nearest_on(SH2, np.array(p[0]), np.array(p[1])), (p[0], p[1])))) > 190.0])
    if len(top):
        K.tufts(mb, rr, top[::2], size=(45.0, 95.0))
        K.rubble(mb, rr, top[1::4], size=(34.0, 90.0))
        K.thistles(mb, rr, top[3::4], size=(150.0, 230.0))
    # the knob's top (the ridge over the crest): its own stream, so nothing else moves. Bare, it was one pale slab
    rk = np.random.default_rng(31710191)
    knob = np.array([(x_, n_, float(top2(x_, n_)) - 2.0) for x_, n_ in zip(rk.uniform(-1480.0, -960.0, 60), rk.uniform(-900.0, -60.0, 60))])
    knob = np.array([p for p in knob if bool(inside(p[0], p[1], [tuple(q) for q in e2_old[::6]] + [(-6500.0, 10700.0), (-6500.0, -1300.0)]))
                     and float(np.hypot(*np.subtract(nearest_on(SH2, np.array(p[0]), np.array(p[1])), (p[0], p[1])))) > 110.0])
    if len(knob):
        K.tufts(mb, rk, knob[::3], size=(40.0, 85.0))
        K.cushions(mb, rk, knob[1::8], size=(14.0, 26.0))
        K.rubble(mb, rk, knob[2::5], size=(28.0, 70.0))
        K.thistles(mb, rk, knob[4::9], size=(140.0, 210.0))
    # at the first tier's foot along the forecourt's west side and the nose (off the floor: inside the audit's inset)
    mg = [(-640.0, -1150.0), (-700.0, -1420.0), (-560.0, -1500.0), (-650.0, -820.0), (-750.0, -640.0), (-800.0, -380.0), (-470.0, -1330.0), (-610.0, -1290.0)]
    K.rubble(mb, rr, [(x, n, float(fh(x, n)) - 4.0) for x, n in mg], size=(22.0, 46.0))
    K.tufts(mb, rr, [(x + 40.0, n + 30.0, float(fh(x + 40.0, n + 30.0))) for x, n in mg[::2]], size=(36.0, 70.0))


# --------------------------------------------------------------------------- the floor
WAYS = [[(-900.0, PM.PATH_Z), tuple(PM.RAMP_A), tuple(PM.RAMP_B), (60.0, -1100.0), (GX, -300.0), (GX, 600.0)], [(GX, -300.0), (700.0, -330.0)],
        [(GX - 200.0, -300.0), (-650.0, -230.0)], [(700.0, -330.0), (1080.0, -250.0)]]


def build_floor():
    """The path and the ramp: the bare bed. The forecourt: swept earth over the same rock, the broom's arcs, paler where
    feet go (the ramp's head to the gateway, along the wall's foot), rock showing through toward the lip."""
    f = FACES["front"]
    lip = [tuple(p) for p in (f.line + OVER * f.nrm)[::2]]
    poly = lip + [(1352.0, 168.0), (-1150.0, 168.0), (-1150.0, -1000.0), (-900.0, -1650.0), (-2600.0, -1650.0)]

    def parts(X, N):
        court = sm((X + N + 1720.0) / 180.0)
        rock, g = K.limestone_floor(X, N, pale=0.4, joints=0.9, seed=11, turn=14.0)
        n1 = B.fbm(X / 210.0, N / 210.0 + 7, 2, 23)
        ways = np.minimum.reduce([K.path_dist(X, N, w) for w in WAYS])
        worn = np.clip(1 - (ways - 60.0) / 170.0, 0, 1) * (0.45 + 0.7 * n1)
        d_lip = K.path_dist(X, N, LIP_F)
        dust = np.clip(1 - np.minimum(K.path_dist(X, N, SH1), PM.COURT_N + 20.0 - N + 0 * X) / 120.0, 0, 1) * 0.8
        earth = K.swept_colour(X, N, worn=np.clip(worn, 0, 1), dust=np.clip(dust, 0, 1))
        bare = np.clip(sm(1 - (d_lip - 60.0) / 240.0) * (0.35 + 1.1 * B.fbm(X / 150.0 + 3, N / 150.0, 3, 31)), 0, 1) * court     # rock through the earth
        e = court * (1 - bare)
        col = K.lerp(rock * 0.96, earth, e[..., None])
        return col, g * (1 - e), e * (1 - np.clip(worn * 1.5, 0, 1))

    K.plan_floor(mb, poly, lambda X, N: fh(X, N) - 9.0 * parts(X, N)[1], lambda X, N: parts(X, N)[0], step=12.5, mat="earth",
                 uv=lambda X, N: np.stack([parts(X, N)[2], np.zeros(np.shape(X))], -1))


# --------------------------------------------------------------------------- small builders
def prism(m, outline, origin, u, v, nrm, t0, t1, col, scale=1.0, centre=(0.0, 0.0)):
    """A flat shape (``outline``: (u, v) points round it, star-shaped from ``centre``) given thickness from t0 to t1 along
    ``nrm``, in the plane through ``origin`` spanned by ``u`` and ``v`` (the blockout's)."""
    o, u, v, nrm = (np.asarray(a, float) for a in (origin, u, v, nrm))
    cu, cv = centre
    pts = [(cu + (pu - cu) * scale, cv + (pv - cv) * scale) for pu, pv in outline]
    k = len(pts)
    ring = lambda t: [o + u * pu + v * pv + nrm * t for pu, pv in pts]  # noqa: E731
    verts = ring(t0) + ring(t1) + [o + u * cu + v * cv + nrm * t0, o + u * cu + v * cv + nrm * t1]
    tris = [(i, 2 * k, (i + 1) % k) for i in range(k)] + [(k + (i + 1) % k, 2 * k + 1, k + i) for i in range(k)]
    quads = [(i, (i + 1) % k, k + (i + 1) % k, k + i) for i in range(k)]
    m.add(verts, col, tris=tris, quads=quads)


def wash(m, centre, size, rng, R=None):
    A.box(m, centre, size, pick(rng, K.WHITEWASH, 1, 0.03)[0], R=R)


def bolts(piece, pts, rng, r=9.0):
    pts = np.asarray(pts, float).reshape(-1, 3)
    B.blobs(mb("metal", piece), pts, (r, r, r), pick(rng, K.IRON, len(pts), 0.08), rng, lump=0.1, rings=4, segs=6)


def hurdle(rng, a, b, base, height, piece=0, lean=0.04, stake=66.0, course=17.0, shade=(0.86, 1.04), sink=None):
    """A WOVEN REED HURDLE from plan point ``a`` to ``b``, standing on ``base``, ``height`` high (the brief, item 5: the
    blockout's reed screen read as a picket fence, and so does ``kit.windbreak`` nearer than the Yard sees it: upright
    reeds a game pixel wide with gaps). Stakes every ``stake``; between them COURSES of reed bundles ``course`` high
    laid level and woven before and behind alternate stakes, each course starting on the other side (a basket's
    weave: at the game's size, level lines broken at the stakes); a ragged fringe of reed ends along the top. The
    reed is the kit's, a third of its yellow out (the Spur's grade took it to a cane yellow). ``shade`` = a course's
    bottom and top edges' tone: far off (the platform, third polish pass) the default's stripe made every course a
    ladder's rung; there it is near flat and the courses finer. The scene's own. ``sink`` (a throwaway mesh) draws
    the same random numbers and builds nothing the picture keeps (the stronger pass: the reeds are the kit's now)."""
    def M(mat):
        return sink if sink is not None else mb(mat, piece)
    a2, b2 = np.asarray(a, float), np.asarray(b, float)
    L = float(np.linalg.norm(b2 - a2))
    dd = (b2 - a2) / L
    al = np.array([dd[0], dd[1], 0.0])
    side = np.cross(UP, al)
    tilt = K.unit(UP + np.asarray(K.WIND, float) * lean)
    ns = max(2, int(round(L / stake)))
    gap = L / ns
    o = np.array([a2[0], a2[1], float(base)])
    for i in range(ns + 1):
        q = o + al * gap * i
        B.tube(M("wood"), [q - UP * 16.0, q + tilt * (height + 24.0)], [9.0, 6.0], pick(rng, K.SILVER, 1, 0.06)[0] * 0.78, sides=5, rng=rng)
    reed = np.array([K.lerp(hexc(c), np.full(3, float(hexc(c).mean())), 0.3) for c in K.REED])
    u = np.linspace(0.0, L, ns * 8 + 1)
    nc = int((height - 8.0) / course)
    for k in range(nc):
        z0, z1 = 8.0 + k * course, 8.0 + (k + 1) * course - 0.8
        ph = math.pi * (u / gap) + (math.pi if k % 2 else 0.0)
        off = 4.0 * np.sin(ph)
        tone = reed[int(rng.integers(len(reed)))] * rng.uniform(0.98, 1.24)
        row = o[None, :] + al[None, :] * u[:, None] + side[None, :] * off[:, None]
        V = np.stack([row + tilt[None, :] * z0, row + tilt[None, :] * z1], 1)
        C = tone[None, None, :] * (0.84 + 0.16 * (0.5 + 0.5 * np.sin(ph)))[:, None, None] * np.array(shade, float)[None, :, None]
        K.quad_grid(M("rope"), V, C)
    # a sheet inside the weave: nothing shows through it. It is reed in the stakes' shade, not a dark backing (third polish
    # pass): where a course passes behind a stake the sheet is what shows, and at 0.62 of the darkest reed the weave read
    # as a lattice of dark holes, darkest on the platform
    sheet = reed.mean(0) * 0.8
    for sgn in (-1.0, 1.0):
        q0, q1 = o + side * 0.5 * sgn, o + al * L + side * 0.5 * sgn
        M("rope").add([q0 + tilt * 8.0, q1 + tilt * 8.0, q1 + tilt * (8.0 + nc * course), q0 + tilt * (8.0 + nc * course)], sheet,
                              quads=[(0, 1, 2, 3)] if sgn < 0 else [(3, 2, 1, 0)])
    kf = max(6, int(L / 7.0))
    s_ = rng.uniform(0.0, L, kf)
    p0 = o[None, :] + al[None, :] * s_[:, None] + tilt[None, :] * (8.0 + nc * course - 4.0)
    B.planks(M("rope"), p0, tilt[None, :] + rng.normal(0, 0.1, (kf, 3)), al, rng.uniform(8.0, 44.0, kf), 5.0, 2.5,
             reed[rng.integers(len(reed), size=kf)] * rng.uniform(0.82, 1.08, (kf, 1)), rng=rng)


def red_cloth():
    """The palette's fresh red for cloth that GLOWS ('pane'): mixed ``grey`` toward its own grey, times ``red`` (the
    Roost's recipe: the grade scales saturation hard; measured in the README)."""
    c = hexc(K.ALX_RED)
    return K.lerp(c, np.full(3, float(c @ np.array([0.2126, 0.7152, 0.0722]))), ARGS["grey"]) * ARGS["red"]


# --------------------------------------------------------------------------- the palisade (front piece 10)
FACE_N = PZ - 25.0                  # the planks' outer face
PAL_TOP = H + 700.0
STONE_TOP = H + 420.0               # the dry-stone wall under the west sections
W_POST, E_POST = GX - GHW, GX + GHW
BAYS = [(PM.PAL_W, -725.0, "stone"), (-725.0, -450.0, "stone"), (-450.0, W_POST - POST_W / 2, "plank"), (E_POST + POST_W / 2, 930.0, "plank"),
        (930.0, PM.PAL_E, "plank")]
# the wall's paint: the kit's hull pink, a quarter lighter (the wall looks south and the sun only rakes it: the Yard's
# hull takes 1.3 for the same reason, kit.upturned_hull(light=))
WALL_PINK = ["#%02x%02x%02x" % tuple(int(min(255, round(255 * (1.055 * v ** (1 / 2.4) - 0.055)))) for v in np.clip(hexc(c) * ARGS["paint"], 0, 1)) for c in K.HULL_PINK]
BOARD = (-600.0, -182.0, H + 440.0, 168.0)       # the name board: from, to, its foot, its width


def build_palisade():
    """THE WALL (the brief, items 2 and 3), SECTION BY SECTION (``BAYS``; ``BAYS_OUT`` leaves sections' planks out and
    keeps their posts, shores, footing and the dry-stone wall: the epilogue). Hull planks on end, each with its piece of
    the cream stripe at its own height (kit.hull_planks(upright=True, stripe='wander')), their tops uneven; the ship's
    ribs for posts, proud of the planks, bolted; a rib for a shore at three posts, on a foot stone."""
    r0 = np.random.default_rng(317101)
    K.dry_wall(mb, r0, [(PM.PAL_W + 10.0, PZ - 5.0), (-450.0, PZ - 5.0)], H - 12.0, STONE_TOP, thick=100.0, course=42.0, stone=(60.0, 210.0), cap=28.0, cap_over=12.0,
               piece=P10)
    for k, (x0, x1, kind) in enumerate(BAYS):
        rng = np.random.default_rng(3171010 + k)
        if kind == "plank":                                          # the rubble footing the planks are wedged in
            xs = np.arange(x0 + 30.0, x1 - 20.0, 62.0)
            K.rubble(mb, rng, [(x + rng.uniform(-12, 12), FACE_N - 26.0 + rng.uniform(-8, 8), H - 12.0) for x in xs], size=(34.0, 62.0), piece=P10)
        if k in BAYS_OUT:
            continue
        h0 = STONE_TOP - 26.0 if kind == "stone" else H - 50.0
        K.hull_planks(mb, rng, (x0 + 4.0, FACE_N + 14.0, h0), (1.0, 0.0, 0.0), UP, x1 - x0 - 8.0, PAL_TOP - h0, upright=True, plank=138.0, stripe="wander",
                      stripe_w=40.0, bare=0.2, rivets=300.0, rust=0.5, ragged=46.0, colours=WALL_PINK, piece=P10)
    for k, (x, head) in enumerate(((-725.0, 1.0), (-450.0, -1.0), (930.0, 1.0), (PM.PAL_E - 10.0, -1.0))):
        rng = np.random.default_rng(3171020 + k)
        pts = K.rib(mb, rng, (x, FACE_N - 20.0, H - 40.0), PAL_TOP + 90.0 - H, reach=44.0, heading=(head, 0.0), w=46.0, t=84.0, piece=P10)   # (proud by 43: at 66 each post's shadow lay 120 wide on the planks east of it)
        bolts(P10, [pts[j] + np.array([0.0, -26.0, 0.0]) for j in (3, 6, 8)], rng)
        A.box(mb("metal", P10), pts[-1] + UP * 6.0, (76.0, 74.0, 16.0), pick(rng, K.IRON, 1, 0.05)[0])
    for k, x in enumerate((1150.0, PM.PAL_E - 10.0)):                  # the shores: ribs again, on a foot stone on the forecourt's margin
        rng = np.random.default_rng(3171030 + k)                     # (east of the gate: west of it they stood before the name board)
        foot = (x - 40.0, PM.COURT_N + 52.0, H - 6.0)
        K.stones(mb("dressed", P10), [(foot[0], foot[1], H + 12.0)], (96.0, 80.0, 40.0), 0.0, pick(rng, K.DRY_STONE, 1, 0.05), rng, chip=0.1)
        K.rib(mb, rng, (foot[0], foot[1], H + 24.0), 430.0, reach=FACE_N - 30.0 - foot[1], heading=(0.0, 1.0), w=44.0, t=58.0, piece=P10)
    # where the west end meets the knob: fallen blocks against the planks' foot
    K.rubble(mb, r0, [(PM.PAL_W + 30.0, FACE_N - 30.0, STONE_TOP + 10.0)], size=(60.0, 110.0), piece=P10)
    # ---- THE NAME BOARD (the look-at plank): the stern's own board, fixed across the section west of the gate as its
    # rail, over the rib post: bare silvered wood at its ends, the painted thistle and "STLE" in the stern's cream block
    # letters (the cabin's head row, over the wall's west end, keeps the thistle and "THI")
    if 2 not in BAYS_OUT:
        x0, x1, z0, wd = BOARD
        rng = np.random.default_rng(317104)
        n_b = FACE_N - 60.0                                          # proud of the rib posts
        K.hull_planks(mb, rng, (x0, n_b + 14.0, z0), (1.0, 0.0, 0.0), UP, x1 - x0, wd, upright=False, plank=wd, run=(2000.0, 2100.0), stripe=None, bare=0.0, rivets=None,
                      piece=P10)
        bolts(P10, [(x, n_b - 4.0, z0 + f * wd) for x in (x0 + 22.0, -450.0, x1 - 30.0) for f in (0.09, 0.91)], rng, r=7.0)
        K.painted_thistle(mb, rng, (x0 + 62.0, n_b - 1.0, z0 + 22.0), (1.0, 0.0, 0.0), UP, 128.0, piece=P10)
        # (second polish pass) no flaking and a little smaller: at the game's size a flaked cell broke the L's foot into
        # a stop and the E's foot off ("STL.F"), and at 86 the E ran to the board's end against the post
        run = K.lettering(mb, rng, "STLE", (x0 + 112.0, n_b - 1.0, z0 + 43.0), (1.0, 0.0, 0.0), UP, 80.0, wear=0.0, piece=P10)
        where("the name board's S", (x0 + 112.0, n_b, z0 + 85.0))
        where("the name board's E", (x0 + 112.0 + run, n_b, z0 + 85.0))
    for d in STACKS:
        K.plank_stack(mb, r0, (d[0], d[1], H), yaw=d[2], count=d[3])


GATE_TOP = H + 1080.0
LINTEL_Z = H + 930.0
LEAF_H0, LEAF_H1 = H + 15.0, H + 760.0


def build_gate():
    """THE GATE: two heavy posts (the keel's timber, iron-strapped, their feet whitewashed) and a lintel on ship's knees,
    a lantern under it, in piece 10. THE LEAVES (front piece 11), standing open, swung in: hull planks on end, the cream
    stripe running on across both (these were kept in their order), iron straps, the bar's brackets."""
    rng = np.random.default_rng(317105)
    wood = mb("wood", P10)
    for px in (W_POST, E_POST):
        c = pick(rng, K.RIB, 1, 0.05)[0]
        K.timber(wood, [(px, PZ, H - 60.0), (px, PZ, GATE_TOP)], POST_W, POST_W, c, rng=rng)
        A.box(mb("metal", P10), (px, PZ, GATE_TOP + 10.0), (POST_W + 22.0, POST_W + 22.0, 22.0), pick(rng, K.IRON, 1, 0.05)[0])
        for hz in (H + 190.0, H + 600.0):
            A.box(mb("metal", P10), (px, PZ, hz), (POST_W + 10.0, POST_W + 10.0, 30.0), pick(rng, K.IRON, 1, 0.05)[0])
        wash(mb("whitewash", P10), (px, PZ, H + 56.0), (POST_W + 6.0, POST_W + 6.0, 112.0), rng)
    K.timber(wood, [(GX - GHW - 170.0, PZ - 6.0, LINTEL_Z + 58.0), (GX + GHW + 170.0, PZ - 6.0, LINTEL_Z + 58.0)], 120.0, 116.0, pick(rng, K.RIB, 1, 0.05)[0] * 1.08, rng=rng)
    for px in (W_POST, E_POST):
        A.box(mb("metal", P10), (px, PZ - 68.0, LINTEL_Z + 58.0), (60.0, 8.0, 136.0), pick(rng, K.IRON, 1, 0.05)[0])
        s = 1.0 if px < GX else -1.0                                 # a ship's knee under each end of the lintel
        K.rib(mb, rng, (px + s * (POST_W / 2 + 4.0), PZ - 8.0, LINTEL_Z - 250.0), 250.0, reach=170.0, heading=(s, 0.0), w=40.0, t=52.0, piece=P10)
    K.iron_lantern(mb, rng, (GX, PZ - 30.0, LINTEL_Z - 190.0), hang=(GX, PZ - 30.0, LINTEL_Z), piece=P10)
    # ---- the leaves
    lw = GHW - POST_W / 2
    ang = math.radians(ARGS["swing"] if ARGS["swing"] >= 0 else PM.LEAF_SWING)      # ``swing``: degrees from shut, for the pictures of the gate opening
    for side in (-1.0, 1.0):                                         # -1 the west leaf, +1 the east
        r = np.random.default_rng(3171060 + int(side))
        hinge = np.array([GX + side * (GHW - POST_W / 2), PZ + 5.0])
        along = np.array([-side * math.cos(ang), math.sin(ang)])    # from the hinge to the free end
        free = hinge + along * lw
        o, al = (hinge, along) if side < 0 else (free, -along)       # the outer face looks along (al x up): into the gateway
        out = np.array([al[1], -al[0]])
        K.hull_planks(mb, r, (o[0], o[1], LEAF_H0), (al[0], al[1], 0.0), UP, lw, LEAF_H1 - LEAF_H0, upright=True, plank=lw / 3.0, stripe="line", stripe_at=0.6,
                      stripe_w=42.0, bare=0.0, rivets=250.0, rust=0.4, ragged=7.0, thick=22.0, piece=P11)
        for hz in (H + 150.0, H + 560.0):                            # iron straps from the hinge, on both faces
            for sgn, off in ((1.0, 24.0), (-1.0, 2.0)):
                a3 = np.array([hinge[0] + out[0] * off * sgn, hinge[1] + out[1] * off * sgn, hz])
                b3 = a3 + np.array([along[0], along[1], 0.0]) * lw * 0.8
                K.timber(mb("metal", P11), [a3, b3], 34.0, 5.0, pick(r, K.IRON, 1, 0.05)[0], up=(out[0], out[1], 0.0))
        q = free - along * 46.0 - out * 8.0                           # the bar's bracket, on the inner face
        A.box(mb("metal", P11), (q[0], q[1], H + 380.0), (26.0, 26.0, 90.0), pick(r, K.IRON, 1, 0.05)[0])
        wash(mb("whitewash", P11), (free[0] + out[0] * 12.0, free[1] + out[1] * 12.0, LEAF_H0 + 40.0), (30.0, 30.0, 80.0), r)
    # ---- the bar, lifted out and leaned by the east post, its ends dabbed white (in the plate: north of the floor's edge)
    bx = E_POST + POST_W / 2 + 64.0
    a, b = np.array([bx + 30.0, PM.COURT_N + 36.0, H]), np.array([bx - 6.0, FACE_N - 34.0, H + 690.0])
    K.timber(mb("wood", P10), [a, b], 74.0, 64.0, pick(rng, K.SHIP_TIMBER, 1, 0.05)[0], rng=rng)
    d = K.unit(b - a)
    Rb = np.stack([np.cross(np.array([0.0, 1.0, 0.0]), d), np.cross(d, np.cross(np.array([0.0, 1.0, 0.0]), d)), d], -1)
    for t in (34.0, float(np.linalg.norm(b - a)) - 34.0):
        wash(mb("whitewash", P10), a + d * t, (78.0, 68.0, 64.0), rng, R=Rb)


# --------------------------------------------------------------------------- the watch platform (in piece 10)
PX0, PX1 = PM.PLATFORM[0] - 150.0, PM.PLATFORM[0] + 150.0
PN0, PN1 = PZ + 100.0, PZ + 420.0
DECK = H + 720.0                    # 20 over the wall's top
RAIL = DECK + 262.0
PENNANT_HEAD = H + 1040.0           # low: at 1,090 over the floor and more the game's window cuts it from every spot


def build_platform():
    """THE WATCH PLATFORM (the brief, item 5), inside the wall east of the gate: four ribs for posts, a deck 20 over the
    wall's top, a rail; REED HURDLES lashed to its windward rails (the whole west rail, and the west half of the front
    rail, so they face the camera), frayed along the top; the horn on the front rail's east post; the ladder's head at
    the back; and the signal pennant, the room's one fresh red cloth, streaming east from a short pole at the south-east
    corner. No roof (the blockout's stood over the window)."""
    rng = np.random.default_rng(317107)
    wood = mb("wood", P10)
    for (x, n, hd) in ((PX0, PN0, 1.0), (PX1, PN0, -1.0), (PX0, PN1, 1.0), (PX1, PN1, -1.0)):
        K.rib(mb, rng, (x, n, H - 30.0), RAIL + 30.0 - H, reach=26.0, heading=(hd, 0.0), w=50.0, t=60.0, piece=P10)
    for x in np.arange(PX0 - 46.0, PX1 + 47.0, 56.0):                # the deck's boards, their ends toward us
        K.timber(wood, [(x, PN0 - 60.0, DECK - 14.0), (x, PN1 + 50.0, DECK - 14.0)], 52.0, 28.0, pick(rng, K.OLD_BOARD, 1, 0.06)[0], rng=rng)
    K.timber(wood, [(PX0 - 60.0, PN0 - 50.0, DECK - 54.0), (PX1 + 60.0, PN0 - 50.0, DECK - 54.0)], 30.0, 56.0, pick(rng, K.RIB, 1, 0.05)[0], rng=rng)
    rails = (((PX0 - 40.0, PN0 - 46.0), (PX1 + 40.0, PN0 - 46.0)), ((PX0 - 40.0, PN0 - 46.0), (PX0 - 40.0, PN1 + 30.0)), ((PX1 + 40.0, PN0 - 46.0), (PX1 + 40.0, PN1 + 30.0)))
    for (a, b) in rails:
        K.timber(wood, [(a[0], a[1], RAIL), (b[0], b[1], RAIL)], 30.0, 26.0, pick(rng, K.HAND_WORN, 1, 0.05)[0], rng=rng)
        K.timber(wood, [(a[0], a[1], DECK + 130.0), (b[0], b[1], DECK + 130.0)], 22.0, 20.0, pick(rng, K.SHIP_TIMBER, 1, 0.05)[0], rng=rng)
    for x in (PX0 + 110.0, PX1 - 110.0):
        K.timber(wood, [(x, PN0 - 46.0, DECK), (x, PN0 - 46.0, RAIL)], 24.0, 24.0, pick(rng, K.SHIP_TIMBER, 1, 0.05)[0], rng=rng)
    # the hurdles: the west rail, and the front rail's west half
    # (the stronger pass) THE YARD'S OWN REED SCREENS (kit.windbreak): the woven courses read in the game as a lattice,
    # paler and greyer than the Yard's. The old hurdles still draw their numbers (into a throwaway), so the ladder,
    # the horn and the pennant keep their stream; ``reeds 0`` gives the woven hurdles back
    pl = ((PX0 - 52.0, PN1 + 20.0), (PX0 - 52.0, PN0 - 56.0), 54.0 + 12.0), ((PX0 - 44.0, PN0 - 60.0), (PX0 + 118.0, PN0 - 60.0), 54.0)
    rw = np.random.default_rng(317107221)
    for (a, b, st_) in pl:
        if ARGS["reeds"] > 0:
            hurdle(rng, a, b, DECK + 4.0, 318.0, piece=P10, lean=0.03, stake=st_, course=10.0, shade=(0.96, 1.0), sink=B.MB())
            K.windbreak(mb, rw, a, b, DECK + 4.0, height=300.0, bay=180.0, lean=0.03, piece=P10)
        else:
            hurdle(rng, a, b, DECK + 4.0, 318.0, piece=P10, lean=0.03, stake=st_, course=10.0, shade=(0.96, 1.0))
    for (x, n) in ((PX0 - 44.0, PN0 - 56.0), (PX0 + 112.0, PN0 - 56.0)):          # tarred lashings to the rail
        K.rope_lashing(mb, rng, (x, n, RAIL - 6.0), 24.0, turns=4, rope=5.0, colour=hexc(K.TAR[0]), piece=P10)
    K.horn_on_peg(mb, rng, (PX1 - 104.0, PN0 - 62.0, RAIL - 24.0), (0.0, -1.0), length=190.0, piece=P10)
    for sx in (-70.0, 70.0):                                         # the ladder's head, up the inside from the yard
        B.tube(wood, [(PM.PLATFORM[0] + sx, PN1 + 130.0, H - 20.0), (PM.PLATFORM[0] + sx, PN1 + 44.0, DECK + 190.0)], 12.0, pick(rng, K.SPAR, 1, 0.05)[0], sides=5, rng=rng)
    for zz in np.arange(H + 80.0, DECK + 150.0, 92.0):
        f = (zz - H + 20.0) / (DECK + 210.0 - H)
        A.box(wood, (PM.PLATFORM[0], PN1 + 130.0 - 86.0 * f, zz), (150.0, 16.0, 14.0), pick(rng, K.SPAR, 1, 0.05)[0])
    # ---- the pennant: a spar lashed to the south-east post, a long swallowtail streaming downwind. IT GLOWS ('pane'):
    # the wind blows the way the light travels, so a lit pennant is edge-on to the sun and comes out of the grade near black
    foot = np.array([PX1 + 44.0, PN0 - 50.0, DECK + 30.0])
    head = np.array([foot[0] + 6.0, foot[1], PENNANT_HEAD])
    B.tube(wood, [foot, head], [13.0, 9.0], pick(rng, K.SPAR, 1, 0.05)[0], sides=6, rng=rng)
    K.rope_lashing(mb, rng, (foot[0], foot[1], RAIL - 30.0), 22.0, turns=4, rope=5.0, colour=hexc(K.TAR[0]), piece=P10)
    w = K.unit(np.array([0.94, 0.34, 0.0]))                          # the wind's, turned a little so the camera sees its side
    length, hoist = 350.0, 92.0
    s = np.linspace(0, 1, 15)
    ph = 1.7
    side = np.cross(UP, w)
    ctr = (head - UP * (hoist * 0.5 + 10.0) + w * (length * s)[:, None] - UP * (0.13 * length * s ** 1.6)[:, None]
           + UP * (length * 0.03 * np.sin(s * 9 + ph) * s)[:, None] + side * (length * 0.05 * np.sin(s * 7 + ph + 1.3) * s)[:, None])
    hh = hoist * 0.5 * (1 - 0.45 * s)
    fork = np.clip((s - 0.6) / 0.4, 0, 1)
    red = red_cloth()
    cols = red[None, :] * (0.92 + 0.1 * np.cos(s * 9 + ph))[:, None]
    for sg in (1.0, -1.0):
        V = np.stack([ctr + UP * (sg * hh * 0.62 * fork)[:, None], ctr + UP * (sg * hh * (1 - 0.35 * fork))[:, None]], 1)
        # (``flags 0``: the picture flags.py patches from, without the cloth, all else the same)
        K.quad_grid(mb("pane", P10) if ARGS["flags"] > 0 else B.MB(), V, np.repeat(cols[:, None, :], 2, axis=1))
    where("the pennant's hoist", head - UP * 50.0)
    where("the pennant's tip", ctr[-1])
    where("the platform's deck, front", (PM.PLATFORM[0], PN0 - 50.0, DECK))
    where("the hurdle's top", (PX0 + 40.0, PN0 - 60.0, DECK + 320.0))


# --------------------------------------------------------------------------- the crest
SHIELD = [(0, 0), (130, 60), (205, 170), (220, 300), (220, 470), (150, 470), (110, 545), (60, 485), (0, 570), (-60, 485),
          (-110, 545), (-150, 470), (-220, 470), (-220, 300), (-205, 170), (-130, 60)]
CREST_X = -760.0                    # 110 west of the plan's spot: the player at the look-at spot stands before its east edge


def build_crest():
    """THE CREST (the brief, item 4): Alexandria's shield, taken down and stood against the dry-stone wall FACE TO THE
    STONE: bare boards, two battens, the two iron hooks it hung by; a finger of red and a finger of gold show round its
    rim (the face's own layers, each a little larger than the boards behind). Thistles have grown up before it.
    ``CREST`` 'face' turns it round (the epilogue); None leaves it out."""
    if CREST is None:
        return
    rng = np.random.default_rng(317108)
    coping = PZ - 5.0 - 62.0
    foot_n = PM.COURT_N + 44.0
    lean = math.atan2(coping - foot_n, STONE_TOP + 20.0 - H)
    cu = np.array([1.0, 0.0, 0.0])
    cv = np.array([0.0, math.sin(lean), math.cos(lean)])
    cn = np.array([0.0, math.cos(lean), -math.sin(lean)])            # toward the stone
    co = np.array([CREST_X, foot_n, H + 4.0])
    back = CREST != "face"
    rim = mb("pane" if ARGS["rim"] > 0 else "paint")
    g = 0.5 * ARGS["rim"] if ARGS["rim"] > 0 else 1.0
    rr_ = red_cloth() * (1.2 * ARGS["rim"] / ARGS["red"] if ARGS["rim"] > 0 else 1.0 / ARGS["red"])                 # in the knob's shade a lit red is a brown: the rim glows a little
    t = (lambda a, b_: (a, b_)) if back else (lambda a, b_: (-b_ - 44.0, -a - 44.0))
    prism(rim, SHIELD, co, cu, cv, cn, *t(-13.0, 0.0), hexc("#c9a24a") * g, centre=(0, 280))                      # the gold rim
    prism(rim, SHIELD, co, cu, cv, cn, *t(-26.0, -13.0), rr_, scale=0.955, centre=(0, 280))            # the red field's edge
    boards = pick(rng, K.SILVER, 1, 0.04)[0] * 1.2
    prism(mb("wood"), SHIELD, co, cu, cv, cn, *t(-44.0, -26.0), boards, scale=0.91, centre=(0, 280))                 # its back: bare boards
    if not back:
        return
    R = np.stack([cu, -cn, cv], -1)
    for uu in (-150.0, -75.0, 0.0, 75.0, 150.0):                      # the joints between its boards
        v0, v1 = 60.0 + abs(uu) * 0.5, 470.0 - abs(uu) * 0.1
        A.box(mb("dark"), co + cu * uu + cv * (v0 + v1) / 2 - cn * 44.6, (5.0, 2.0, v1 - v0), hexc("#3a332d"), R=R)
    for vv in (160.0, 390.0):                                         # two battens
        K.timber(mb("wood"), [co + cu * -172.0 + cv * vv - cn * 56.0, co + cu * 172.0 + cv * vv - cn * 56.0], 44.0, 24.0, pick(rng, K.SHIP_TIMBER, 1, 0.05)[0],
                 up=tuple(-cn), rng=rng)
        bolts(0, [co + cu * uu + cv * vv - cn * 70.0 for uu in (-150.0, -75.0, 0.0, 75.0, 150.0)], rng, r=7.0)
    for uu in (-84.0, 84.0):                                          # the hooks it hung by
        p = co + cu * uu + cv * 500.0 - cn * 50.0
        K.timber(mb("metal"), [p, p + cv * 96.0, p + cv * 110.0 + cn * 34.0], 26.0, 9.0, pick(rng, K.IRON, 1, 0.05)[0], up=tuple(-cn))
    K.thistles(mb, rng, [(CREST_X - 236.0, foot_n - 30.0, H), (CREST_X - 150.0, foot_n - 44.0, H), (CREST_X + 228.0, foot_n - 34.0, H), (CREST_X + 80.0, foot_n - 46.0, H),
                         (CREST_X - 40.0, foot_n - 50.0, H)], size=(150.0, 250.0))
    K.tufts(mb, rng, [(CREST_X - 190.0, foot_n - 40.0, H), (CREST_X + 150.0, foot_n - 44.0, H), (CREST_X + 20.0, foot_n - 30.0, H)], size=(50.0, 90.0))
    where("the crest's top", co + cv * 570.0)


# --------------------------------------------------------------------------- the forecourt's things
def build_court():
    """Soldiers, still (the brief, items 6 and 7): whitewashed kerb stones along the ramp's drop side and round the
    forecourt's lip, low, on the strip between the floor's edge and the lip; the sentry's lectern squared to the wall,
    its log open, a stone on the page; a boot-scraper by the gateway; reed windbreaks along the east lip; tufts and
    thistles at the wall's foot."""
    rng = np.random.default_rng(317109)
    low = (84.0, 54.0, 38.0)
    f = FACES["front"]
    line = f.line - f.nrm * 24.0
    keep = [tuple(p) for p in line if p[0] > PM.RAMP_A[0] + 60.0 and p[1] < -40.0]
    K.white_kerb(mb, rng, keep, z=lambda x, n: float(fh(x, n)) - 2.0, spacing=124.0, size=low)
    # the lectern (north of the floor's edge, against the wall's foot east of the gate). Its board 290 up (the scale pass: at 341 it was
    # at the sentry's shoulder)
    lx, ln = 900.0, PM.COURT_N + 60.0
    wood = mb("wood")
    for sx in (-66.0, 66.0):
        K.timber(wood, [(lx + sx, ln, H - 10.0), (lx + sx, ln, H + 268.0)], 26.0, 26.0, pick(rng, K.SHIP_TIMBER, 1, 0.05)[0], rng=rng)
    K.timber(wood, [(lx - 66.0, ln, H + 120.0), (lx + 66.0, ln, H + 120.0)], 20.0, 20.0, pick(rng, K.SHIP_TIMBER, 1, 0.05)[0], rng=rng)
    A.box(wood, (lx, ln - 6.0, H + 280.0), (196.0, 132.0, 22.0), pick(rng, K.SILVER, 1, 0.04)[0])
    top = K.open_ledger(mb, rng, (lx - 6.0, ln - 8.0, H + 291.0), size=(164.0, 112.0), yaw=0.0, rows=9)
    K.rubble(mb, rng, [(lx + 48.0, ln + 2.0, float(np.asarray(top).reshape(-1)[-1]) if np.ndim(top) else H + 306.0)], size=(15.0, 21.0))
    where("the log", (lx, ln, H + 295.0))
    # the boot-scraper: an iron blade between two stubs, left of the gateway
    sxp = W_POST - 150.0
    for dx in (-40.0, 40.0):
        A.box(mb("metal"), (sxp + dx, PM.COURT_N + 40.0, H + 26.0), (12.0, 16.0, 56.0), pick(rng, K.IRON, 1, 0.05)[0])
    A.box(mb("metal"), (sxp, PM.COURT_N + 40.0, H + 44.0), (80.0, 5.0, 26.0), pick(rng, K.IRON, 1, 0.05)[0])
    # reed windbreaks on the east lip's strip, the same hurdles
    # (the stronger pass: the Yard's own reed screens, kit.windbreak, as on the platform; the old hurdles' numbers drawn
    # into a throwaway, so the thistles and tufts at the wall's foot keep their stream)
    rw = np.random.default_rng(317109221)
    for (n0, n1) in ((-1010.0, -690.0), (-590.0, -280.0), (-180.0, 30.0)):
        hh = float(rng.uniform(250.0, 285.0))
        if ARGS["reeds"] > 0:
            hurdle(rng, (1304.0, n0), (1309.0, n1), H - 2.0, hh, lean=0.06, stake=78.0, sink=B.MB())
            # drawn north to south, so its rails and posts' frame is on the lip's far side and the camera sees the reeds
            K.windbreak(mb, rw, (1309.0, n1), (1304.0, n0), H - 2.0, height=hh, bay=400.0, lean=0.06)
        else:
            hurdle(rng, (1304.0, n0), (1309.0, n1), H - 2.0, hh, lean=0.06, stake=78.0)
    # at the wall's foot, north of the floor's edge
    K.thistles(mb, rng, [(-250.0, PM.COURT_N + 70.0, H), (1010.0, PM.COURT_N + 74.0, H), (1250.0, PM.COURT_N + 80.0, H), (-520.0, PM.COURT_N + 76.0, H)], size=(140.0, 220.0))
    K.tufts(mb, rng, [(x, PM.COURT_N + 60.0 + rng.uniform(0, 30), H) for x in (-960.0, -480.0, -300.0, -210.0, 700.0, 960.0, 1100.0, 1200.0, 1290.0)], size=(40.0, 85.0))


# =========================================================================== THE CAMP (the Yard's frame, through ``cmb``)
Y_FRONT, Y_EAST, Y_BACK, Y_WEST = YP.FRONT, YP.EAST, YP.BACK, YP.WEST
TER_X, TER_W, TER_STEP = 1950.0, 275.0, 200.0                            # the Yard's terraces (artpass/yard.py's own numbers)
TER_S, TER_N = -1350.0, 1100.0
Y_HEARTH = (1300.0, 1640.0)
# the scale pass's sizes (artpass/yard.py's CABIN_DOOR, HULL_DOOR, TAFFRAIL, FORGE_LOW: the two rooms draw one camp)
CABIN_DOOR, HULL_DOOR, TAFFRAIL, FORGE_LOW = (300.0, 620.0), (300.0, 620.0), 300.0, 60.0
DR = YP.DRILL
TRACK = (DR[0] + 215.0, DR[1] + 215.0, DR[2] - 215.0, DR[3] - 215.0)
YP_RUT = [(0, -2760), (30, -2100), (330, -1700), (1150, -1540), (1450, -1300), (1490, -200), (1470, 700), (1300, 1150), (1190, 1340)]   # artpass/yard.py's RUT
Y_LIP = [(2350.0, -6000.0), (2350.0, -2400.0), (2450.0, -1500.0), (2700.0, -400.0), (2750.0, 600.0), (2550.0, 1800.0), (2250.0, 3200.0), (1700.0, 4500.0)]
HULL_STRIP = YP.STRIP if CAMP_STRIP is None else CAMP_STRIP


def ter_z(x, n):
    return TER_STEP * (np.clip(np.floor((np.asarray(x, float) - TER_X - 1e-3) / TER_W), 0, 2) + 1)


def y_lip_x(n):
    return np.interp(n, [p[1] for p in Y_LIP], [p[0] for p in Y_LIP])


def y_ground(x, n):
    return 140.0 * float(np.clip((n - 2600.0) / 2600.0, 0, 1))


def rect_dist(X, N, r):
    dx = np.maximum.reduce([r[0] - X, np.zeros_like(X), X - r[2]])
    dn = np.maximum.reduce([r[1] - N, np.zeros_like(N), N - r[3]])
    ins = np.minimum.reduce([X - r[0], r[2] - X, N - r[1], r[3] - N])
    return np.where((dx == 0) & (dn == 0), ins, np.hypot(dx, dn))


def build_camp_ground():
    """The yard's swept earth behind the wall, to the spur's own lips (this room's frame: its edge is the east flank's
    line), the march's worn rectangle inside the drill square, the walks; then, in the Yard's frame, the square's
    pebbles, the kerb stones and the terraces' tops."""
    rng = np.random.default_rng(317110)
    fe, fnn = FACES["east"], FACES["north"]
    lip = [tuple(p) for p in (fe.line + OVER * fe.nrm)[::2] if p[1] > 150.0] + [tuple(p) for p in (fnn.line + OVER * fnn.nrm)[::2]]
    west = [(-2600.0, 10300.0), (-2300.0, 8550.0), (-2000.0, 7050.0), (-1750.0, 5650.0), (-1720.0, 3850.0), (-1800.0, 2960.0), (-2500.0, 2600.0), (-2560.0, 1850.0),
            (-2260.0, 800.0), (-2150.0, 640.0), (-1560.0, 330.0), (-1150.0, 60.0), (-1150.0, 120.0)]
    poly = [(1300.0, 120.0)] + lip + west
    ways = [[(0, -2760), (0, -1430)], [(0, -1720), (-520, -1150), YP.hull_at(0.0, YP.PORCH - 140.0), YP.hull_at(0.0, 60.0)],
            [(1110, 460), (1150, 1000), (1160, 1290)], [(280, 470), (340, 1100), (360, 2750), (330, 4000), (250, 5050)]]

    def parts(X, N):
        Xy, Ny = X - CAMP[0], N - CAMP[1]
        n1 = B.fbm(Xy / 210.0, Ny / 210.0 + 7, 2, 23)
        track = np.clip(1 - (rect_dist(Xy, Ny, TRACK) - 60.0) / 70.0, 0, 1) * (0.68 + 0.34 * n1)
        way = np.clip(1 - (np.minimum.reduce([K.path_dist(Xy, Ny, w) for w in ways]) - 55.0) / 150.0, 0, 1) * (0.45 + 0.7 * n1)
        insq = ((Xy > DR[0]) & (Xy < DR[2]) & (Ny > DR[1]) & (Ny < DR[3])) * 0.16
        worn = np.clip(np.maximum.reduce([track, 0.8 * way, insq]), 0, 1)
        off = np.clip((np.maximum.reduce([Y_WEST - Xy, Xy - Y_EAST, Ny - 2800.0, 0 * Xy]) / 500.0), 0, 1)
        col = K.swept_colour(Xy, Ny, worn=worn)
        col = K.lerp(col, hexc("#a9a193") * (0.88 + 0.24 * B.fbm(Xy / 70.0 + 5, Ny / 70.0, 3, 17))[..., None], (0.5 * off)[..., None])
        return col, (1 - off) * (1 - np.clip(worn * 1.5, 0, 1))

    K.plan_floor(mb, poly, lambda X, N: yard_z(X, N) - 3.0, lambda X, N: parts(X, N)[0], step=40.0, mat="earth",
                 uv=lambda X, N: np.stack([parts(X, N)[1], camp_far(X, N)], -1))
    # the drill square's edge in whitewashed pebbles; the kerb stones round the yard, along the walk from the gate, up
    # the tower path (artpass/yard.py: build_ground)
    K.white_kerb(cmb, rng, [(DR[0], DR[1]), (DR[2], DR[1]), (DR[2], DR[3]), (DR[0], DR[3]), (DR[0], DR[1])], spacing=86.0, size=(46.0, 28.0, 16.0), sink=0.4)
    K.white_kerb(cmb, rng, [(Y_EAST + 50, Y_FRONT - 50), (Y_EAST + 50, Y_BACK + 30)], start=115.0)
    K.white_kerb(cmb, rng, [(Y_WEST - 55, Y_FRONT - 50), (Y_WEST - 55, YP.CAB_W_EDGE[1] - 40)], start=115.0)
    K.white_kerb(cmb, rng, [(YP.FLANK_N[0] + 70, Y_BACK + 55), (95, Y_BACK + 55)])
    for sx in (-1, 1):
        K.white_kerb(cmb, rng, [(340 + sx * 250, Y_BACK + 140), (358 + sx * 250, 2750), (330 + sx * 250, 4000), (255 + sx * 250, 4900)],
                     z=lambda x, n: y_ground(x, n), size=(84.0, 58.0, 52.0))
    # (second polish pass) THE YARD'S OWN WHEEL RUTS AND THE LOW KERB ALONG ITS WALK FROM THE GATE (artpass/yard.py:
    # build_ground, its numbers): through the gate the ground was one plain pale sheet. Own streams, so nothing else moves.
    # The ruts lie flush (just over the camp floor's level) and fade in from where the Yard starts them; the kerb only north
    # of the passage's end (off the walkable floor)
    rr = np.random.default_rng(31711021)
    path = B.smooth_path(np.array(YP_RUT, float), 8)
    for d in (-62.0, 62.0):
        p = K.offset_line(path, d)
        t = K.unit(np.gradient(p, axis=0))
        ac = np.stack([-t[:, 1], t[:, 0], np.zeros(len(p))], -1)
        P3 = np.stack([p[:, 0], p[:, 1], np.full(len(p), -1.6)], -1)
        V = np.stack([P3 - ac * 10.0, P3 + ac * 10.0], 1)
        ground = K.swept_colour(p[:, 0], p[:, 1], worn=np.full(len(p), 0.7))
        rut = K.lerp(hexc(K.EARTH[1]), hexc(K.EARTH_DARK), rr.uniform(0.55, 0.7))
        a = sm((p[:, 1] - YP_RUT[0][1]) / 200.0)[:, None]
        C = np.repeat((ground + (rut[None, :] - ground) * a)[:, None, :], 2, 1)
        far = camp_far(V[..., 0] + CAMP[0], V[..., 1] + CAMP[1])
        K.quad_grid(cmb("earth"), V, C, uv=np.stack([np.zeros_like(far), far], -1))
    for sx in (-1, 1):
        K.white_kerb(cmb, rr, [(sx * 168, Y_FRONT + 20), (sx * 168, -1790)], size=(50.0, 34.0, 24.0), sink=0.35,
                     keep=lambda x, n: n + CAMP[1] > PM.PASS_N + 90.0)
    # the terraces' tops and their dry-stone walls, the beds as rows of green, reed hurdles on the crest
    for k in range(3):
        lev = TER_STEP * (k + 1)
        x0 = TER_X + k * TER_W
        x1 = x0 + TER_W if k < 2 else 3000.0
        cmb("earth").add([(x0, TER_S, lev), (x1, TER_S, lev), (x1, TER_N, lev), (x0, TER_N, lev)], hexc("#6b5d50"), quads=[(0, 1, 2, 3)],
                         uv=[(0.0, 0.3)] * 4)
        K.dry_wall(cmb, rng, [(x0 + 38, TER_S if k < 2 else -1230.0), (x0 + 38, TER_N)], lev - TER_STEP, lev + 24.0, thick=76.0)
        for b, bx in enumerate((x0 + 128, x0 + 218) if k < 2 else (x0 + 118,)):
            for j, (m0, m1) in enumerate(((TER_S + 100 if k < 2 else -980.0, -510.0), (-390.0, 290.0), (410.0, TER_N - 50))):
                ns = np.arange(m0 + 40, m1 - 30, 70.0)
                Pp = np.stack([np.full(len(ns), bx), ns, np.full(len(ns), lev + 40.0)], -1)
                B.blobs(cmb("leaf"), Pp, (34, 34, 30 if (k + b + j) % 3 else 60), pick(rng, ["#7d9168", "#869a70", "#8aa58a", "#94ad90"], len(ns), 0.08), rng, lump=0.22,
                        rings=5, segs=8)
    K.dry_wall(cmb, rng, [(TER_X, TER_S + 38), (TER_X + TER_W + 40, TER_S + 38)], 0.0, TER_STEP + 24.0, thick=76.0)
    crest = [(float(y_lip_x(n)) - 70.0, n) for n in (-1280.0, -700.0, -100.0, 500.0, 1060.0)]
    for a, b in zip(crest[:-1], crest[1:]):
        K.windbreak(cmb, rng, a, b, ter_z, height=330.0)


def build_camp():
    """The Drill Yard's own things, by the kit's own builders with the Yard's own numbers and random streams
    (artpass/yard.py: build_hull, build_cabin, build_forge, build_east, build_north), in the Yard's frame."""
    # ---- the hull, keel up, its stripped ribs toward the gate; the roster board at their foot
    rng = np.random.default_rng(317114)
    Hh = K.upturned_hull(cmb, rng, (YP.HULL_X, YP.HULL_N0), yaw=YP.HULL_YAW, length=YP.HULL_LEN, beam=YP.HULL_BEAM, height=YP.HULL_H, strip=HULL_STRIP, light=1.3,
                         stripe_row=2, door=HULL_DOOR)
    Rm = A.rot("Z", Hh.yaw)
    wood = cmb("wood")
    ra, rl = 300.0, -60.0
    for sx in (-150, 150):
        K.timber(wood, [Hh.at(ra + sx, rl, -20), Hh.at(ra + sx, rl, 520)], 26.0, 26.0, pick(rng, K.SHIP_TIMBER, 1, 0.05)[0], up=Hh.ey, rng=rng)
    A.box(wood, Hh.at(ra, rl, 372), (300, 22, 250), hexc("#3f3a35"), R=Rm)
    A.box(wood, Hh.at(ra, rl, 506), (330, 34, 20), pick(rng, K.SHIP_TIMBER, 1, 0.05)[0], R=Rm)
    where("the hull's stern, the keel", np.asarray(Hh.at(0.0, 0.0, YP.HULL_H), float) + CAMP)
    where("the hull's bow", np.asarray(Hh.at(0.0, YP.HULL_LEN, 300.0), float) + CAMP)
    # ---- the stern cabin
    rng = np.random.default_rng(317115)
    C = K.stern_cabin(cmb, rng, YP.CABIN, yaw=YP.CABIN_YAW, roll=YP.CABIN_ROLL, width=YP.CABIN_W, depth=YP.CABIN_D, door_v=YP.DOOR_V, door=CABIN_DOOR, rail=TAFFRAIL)
    where("the cabin's stern, its head row", np.asarray(C["p"](0.0, -YP.CABIN_D / 2, 600.0), float) + CAMP)
    # ---- the forge (cold here: its fire is the Yard's lamp, and nothing of it would show from this side but a spark)
    rng = np.random.default_rng(317116)
    K.forge_shed(cmb, rng, YP.FORGE, hearth=Y_HEARTH, lit=False, low=FORGE_LOW, snug=True)
    # ---- past the east kerb: the washing lines, the sword dummies
    rng = np.random.default_rng(317117)
    for (n, x1, kinds) in ((-2220.0, 2310.0, ("tabard", "tabard", "shirt", "tabard")), (-1870.0, 2320.0, ("tabard", "shirt", "tabard", "tabard")),
                           (-1520.0, 2330.0, ("tabard", "tabard", "tabard", "shirt"))):
        for (x, nn) in ((1752.0, n), (x1, n - 270.0)):
            B.tube(wood, [(x, nn, -20), (x, nn, 640)], [15, 11], pick(rng, K.SPAR, 1, 0.05)[0], sides=6, rng=rng)
            K.whitewash_band(cmb, rng, (x, nn, 0.0), 14.0, 120.0)
        # (the scale pass: grown soldiers' tabards, the Yard's own; the old ones still draw their numbers)
        K.uniform_line(lambda *_a: B.MB(), rng, (1752.0, n, 606.0), (x1, n - 270.0, 606.0), gap=34.0, first=0, kinds=kinds, width=(120.0, 112.0))
        K.uniform_line(cmb, np.random.default_rng(int(3171170 - n)), (1752.0, n, 606.0), (x1, n - 270.0, 606.0), gap=30.0, first=0, kinds=kinds, width=(160.0, 150.0))
    for n in (-760.0, -500.0, -240.0):
        x = 1832.0
        top = np.array([x + rng.uniform(-28, 34), n + rng.uniform(-22, 22), 500.0])
        B.tube(wood, [(x, n, -20), tuple(top)], 17.0, pick(rng, K.RIB, 1, 0.05)[0], sides=6, rng=rng)
        body = np.array([x, n, 0.0]) + (top - np.array([x, n, 0.0])) * 0.62
        straw = pick(rng, ["#a89c7e", "#9e9274", "#b2a688"], 1, 0.06)[0]
        B.blobs(cmb("rope"), [body - (0, 0, 40)], (60, 74, 150), straw * 0.9, rng, lump=0.22, rings=7, segs=9)
        B.blobs(cmb("rope"), [top - (0, 0, 16)], (46, 46, 54), straw, rng, lump=0.25, rings=5, segs=8)
    # ---- the way north: the two signal poles (their pennants are over this canvas's top), the stores, the tower
    rng = np.random.default_rng(317119)
    for px in (YP.PATH[0][0] - YP.PATH_HW - 80.0, YP.PATH[0][0] + YP.PATH_HW + 80.0):
        K.signal_pennant(cmb, rng, (px, Y_BACK + 150.0, 0.0), height=1350.0, length=500.0)
    for (x, n, s_, z) in ((-190.0, 1470.0, 150, 0), (-40.0, 1480.0, 140, 0), (-190.0, 1630.0, 150, 0), (-180.0, 1480.0, 120, 150)):
        A.crate(B, cmb, rng, (x, n, z), float(s_), yaw=0.0, colours=K.SHIP_TIMBER + K.SILVER)
    tz = y_ground(*YP.TOWER)
    K.signal_tower(cmb, rng, (YP.TOWER[0], YP.TOWER[1], tz), front=(-1.0, 0.0), far=0.3)
    where("the Signal Tower's foot", np.array([YP.TOWER[0], YP.TOWER[1], tz]) + CAMP)
    where("the Signal Tower's deck", np.array([YP.TOWER[0], YP.TOWER[1], tz + 700.0]) + CAMP)
    # ---- thistles and tufts along the yard's edges
    rng = np.random.default_rng(317120)
    th = [(rng.uniform(-1850, -1560), rng.uniform(-200, 1900), 0.0) for _ in range(12)] + [(rng.uniform(640, 2300), rng.uniform(1950, 3300), 0.0) for _ in range(16)] \
        + [(rng.uniform(-420, 70), rng.uniform(1830, 3000), 0.0) for _ in range(10)] + [(rng.uniform(-2300, -1400), rng.uniform(-2900, -2500), 0.0) for _ in range(8)]
    K.thistles(cmb, rng, th, size=(140.0, 250.0))
    K.tufts(cmb, rng, [(x + rng.uniform(-60, 60), n + rng.uniform(-60, 60), z) for x, n, z in th], size=(40.0, 90.0))


def build_mist():
    """The open Mist, 4,000 under the yard: this camera sees it only past the forecourt's south-east corner, at the
    foot of the spur's east flank, and over the canvas's top (never shown)."""
    rng = np.random.default_rng(317121)
    feet = []
    for name in ("east", "north"):
        fc = FACES[name]
        for sv in np.arange(0.0, float(fc.s[-1]), 500.0):
            q, _n = fc.at(sv, MIST + 500.0)
            feet.append((float(q[0]), float(q[1]), 500.0))
    K.mist_sea(mb, rng, MIST, (-9000.0, -9000.0, 46000.0, 62000.0), eye=EYE, feet=feet, puff=(3800.0, 1600.0), crease=0.25, top=0.08, form=0.25, value=MIST_VALUE,
               towers=[(15000, 16000, 4200, 1100)])


def main():
    build_faces()
    build_floor()
    build_palisade()
    build_gate()
    build_platform()
    build_crest()
    build_court()
    build_camp_ground()
    build_camp()
    build_mist()
    where("the wall's top, west", (-600.0, FACE_N, PAL_TOP))
    where("the lintel's top", (GX, PZ, LINTEL_Z + 116.0))
    where("the knob's lip by the crest", (-900.0, -100.0, T2))
    MATS = K.materials(warm=WARM)
    air = K.unwarm(WARM) if WARM else 1.0
    MATS["rock"] = K.mat_limestone("rock", mist=K.col("mist") * air * MIST_VALUE, far=np.asarray(K.FAR_AIR, float) * air)
    weather.age(MATS)
    K.build(MBS, MATS)
    if SUN_DIR is None:
        sun = K.sunlight(S, lift=SUN_LIFT if ARGS["lift"] < -90 else ARGS["lift"], **SUN)
    else:
        sun = K.unit(np.asarray(SUN_DIR, float))
        S.sun(direction=tuple(sun), **SUN)
    if ARGS["bounce"] > 0:
        K.ground_bounce(S, energy=ARGS["bounce"], sun=sun)
    if ARGS["cloud"] > 0 and CLOUDS:
        K.cloud_shadow([(x, n, up, rx, rn, s * ARGS["cloud"]) for (x, n, up, rx, rn, s) in CLOUDS], sun=tuple(sun), edge=0.6)
    if ARGS["fill"] > 0:
        # THE SUNLIT FORECOURT'S LIGHT THROWN BACK AT THE WALL: the wall looks south and the sun only rakes it; what
        # lights a wall over pale swept earth is the earth. One soft warm light, low, before the wall, looking at it
        S.area("CourtBounce", (GX, -560.0, H + 40.0), 1900.0, colour=(1.0, 0.9, 0.76), power=1100.0 * ARGS["fill"], aim=(0.0, 0.93, 0.36))
        if weather.ON:
            # (the seventh pass) and not on the earth itself: so near the ground, its own plane was a straight line across the
            # forecourt, light on one side of it and dark on the other
            import bpy
            lamp, lit = bpy.data.objects["CourtBounce"], bpy.data.collections.new("CourtBounceLights")
            for ob in bpy.data.objects:
                if ob.type == "MESH" and not ob.name.startswith("earth"):
                    lit.objects.link(ob)
            lamp.light_linking.receiver_collection = lit
    (S.room.out / "lights.json").write_text(json.dumps({}, indent=1), encoding="utf-8")
    S.sc.cycles.transparent_max_bounces = 32                  # the camp's stovepipe smoke is lumps behind lumps (the stronger pass)
    S.render()


main()

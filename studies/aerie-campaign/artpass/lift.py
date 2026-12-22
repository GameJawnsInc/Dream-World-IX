"""HG_LIFT (31700) -- the Lift Landing, the ART PASS: the first screen of the campaign, and its first look at the Mist.

    py studies/aerie-campaign/artpass/art.py render --room lift [--spp 160] [--res 100] [--lamps 0] [--cloud 1]

Same camera (out/lift/cam.json: the campaign's HIGH one, pitch 48, checked against the engine before it renders), same
ground plan (plans/lift.py: the promontory, the jetty, the way into the arch, both people, the winch's spot). Only the
picture changes. Writes out/lift/render_<tag>.npz and out/lift/lights.json; ``art.py finish --room lift --unlit unlit``
turns the lamps-on / lamps-out pair into the room's art.

The brief (brief/lift.md) in its own order:
  1. THE DROP, the left third: the cliff under the rim falling away in ledges (kit.cliff, hanging, seen from above: its
     ledges' tops are what this camera sees), going down into shade and blue and then into the Mist; the lift's rope
     dropping from the basket until it is too thin to see (kit.drop_rope); two pinnacles' tops far below; the Mist in
     swells (kit.mist_sea) with one tower of vapour (kit.mist_tower) rising out from the cliff under the basket; two
     thin wisps under the jetty's end
  2. the floor, from above: the monks' big uneven flagstones (kit.flagstones), worn along the way from the jetty to the
     gate, puddles in the sunk ones (kit.pool_sheet), a drain cut from the back wall's foot to the west lip
     (kit.channel), coils of pale rope, counterweight stones with iron rings (kit.counterweights)
  3. the winch house: the WHEEL (front piece 11, kit.winch) stands where the plan has it, at the jetty's root, open, on
     its trestle, so its shadow lies across the floor; BEHIND IT IN THE PICTURE, in the back wall, is the old winch bay
     (kit.rock_bay: the monks' square frame cut into the cliff, beyond the floor's north edge), the great drum the
     rope is kept on inside it (kit.rope_drum), and the rope's tail lying along the floor's west edge from the wheel's
     barrel to that drum (kit.rope_run). See WHERE THE WINCH HOUSE IS below
  4. the gate (front piece 10): the kit's Burmecian door in a gate front in an alcove of the cliff, bell 5 hanging in
     its arch with the clapper tied, the lamp niche over the point (the room's one lamp: ``--lamps 0`` renders it out),
     a fish-scale cap with a teardrop finial; prayer flags from the finial in four colours and no red: one line out
     over the floor to the east cliff, one up the cliff above the gate, one up to the left
  5. the faded banner (kit.banner): long, bleached almost white, a ghost of blue in its folds and a faint bell, hung
     from a pole that stands out of the back wall above the winch bay, turned to the south-west (flat on that wall it
     was grey: the wall looks south and the sun rakes along it)
  6. the rock: limestone in beds and joints, damp-dark low down, moss and fern along the left lip, cushion plants in
     the cracks; no green stripes

WHERE THE WINCH HOUSE IS. The brief asks for a stone shed or a rock-cut bay behind the wheel, with the drum inside,
without touching the walkable floor. The wheel's own footprint is a disc 300 across in the middle of walkable floor: a
shed that fits it is a sentry box behind a wheel 620 across, and it would stand in the wheel's shadow's way (the brief's
own light: "the wheel throws the room's best shadow across the floor: keep it, sharper"). The cliff the plan cuts its
winch house into is on the EAST, and a front that faces west there is edge-on to this camera (13 degrees off its plane).
So: the wheel keeps its place and its shadow; the bay is cut into the back wall where this camera sees a face square
on, straight above the wheel in the picture, 1,300 behind it; the wheel's barrel holds a few turns (a windlass grips its
rope, it does not store it) and the tail runs back along the floor's edge to the drum in the bay. The plan's east
building stays as the keeper's hut (a lean-to against the east cliff, seen as a tiled roof at the picture's edge) and
its front step as the landing's store (front piece 13).

WHAT THE AUDIT DECIDED (occlusion.py on the blockout): the winch's crank post stood in front of Old Pell, the gate's
lamp in front of whoever stands in the arch, and the jetty's near rail in front of whoever walks the jetty. Here the
jetty has a rope rail on its far side only and a toe timber on the near one; the gantry and the basket are front piece
12; the store's goods are front piece 13.

THE MIST is the picture's subject on the left: its surface 4,000 below the landing (the plan's figure), seen from
10,000 to 16,000 off. Read kit.mist_sea and ARTPASS.md (*The Mist from above*) before changing any of it, and measure
it after every change: ``art.py mist --room lift --below -3570``. MIST_VALUE scales it, the rock's fade and every wisp
together; the final measures median hex b8b5c7, lightest twentieth hex d4d1e2 away from silhouettes, graded with
``--vignette 0.0`` (the vignette greys a Mist that lies along the picture's edge: ARTPASS.md). It was 0.965 while the
puddles glowed; lit as the stone is they are darker, and the same sea then measured five levels lower.

THE FOLLOW-UP (the review of the first pass): the tower of vapour is kit.mist_tower's edge-less lumps, lower and whole
in the picture (the first was a heap of snowballs); the puddles' sheet follows the water's own outline, varies in tone
and is lit (they were stepped slabs of one glowing colour); the bollard's flag is dry and the big puddle lies in the
next flag east; the bollard's loose end is one curve. Everything else is built from the same random numbers as before
(the first tower's and the first rope end's are still drawn, into nothing), so the first pass's lamps-on render still
gives the lamp's light and the front pieces' cut: ``--lamps 0`` alone was rendered again.

THE POLISH PASS: a sunk flag is wet-dark only round its water (WET_RING; the whole flag dark read from above as a dark
tile) and the water a step greyer (POOL_TONE). Again ``--lamps 0`` alone was rendered; depth and index unchanged.

THE SECOND POLISH PASS: the way is paler (``wear`` 0.24, was 0.13: colour only, the joints and levels as they were),
and the two pinnacles are broad columns broken flat at the top (they read as a chess piece and a hooded figure).

THE STRONGER PASS (a new lamps pair, then the lamps-out render once more): the lip's and the back wall's beds are square
slabs with a dark parting (``slabs()``: the village's profile drew rolls and pillows), and the cliff under the rim cools
further toward the shade (LIP_SHADE); the sea's puffs have their tops and creases (SEA) and are held calm for one
radius round each pinnacle, not two (PIN_CALM: the middle of the Mist the gate shows was one flat field); the winch bay
is wider and taller with a bigger drum, Old Pell's bedroll is Burmecian blue with a blanket on it, and two blue blankets
lie on the store's step; the two wisps under the jetty are each two long lumps along the wind (one lump read as a pale
disc on the bluer rock). ``--slab 0 --form 0 --bay 0 --calm 2`` gives back the fourth pass's rock, sea and bay.

THE SCALE PASS (a person is 530): the keeper's hut stands 800 to its eave with a door 320 by 660 (512, and 220 by 428);
the gate is 80 higher, so bell 5 hangs clear of a hat, and no wall runs across its doorway; the jetty's rail 345, the
basket's rim at the waist; the store's stones lie on their step; the cliff is grooved where the lift goes down (chute():
the rope ran into a ledge); the pinnacles' tops are flat beds with blocks on them (broken_top()).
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

ARGS = {"cloud": 1.0, "lamps": 1.0, "tower": 0.0,      # (--tower 1: the tower of vapour; the seventh pass paints the Mist as cloud and needs none)
        "slab": 1.0, "form": 1.0, "bay": 1.0, "puff": 1.0, "calm": 1.0}          # the stronger pass: 0 gives back the fourth pass's rock, Mist, bay
_argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for _i in range(0, len(_argv) - 1, 2):
    if _argv[_i].lstrip("-") in ARGS:
        ARGS[_argv[_i].lstrip("-")] = float(_argv[_i + 1])
LAMPS = ARGS["lamps"] > 0

S = BB.Stage("lift")
PLN = S.room.plan()                 # the plan module
GATE, WINCH = PLN.GATE, PLN.WINCH
PIECE = {name: pid for pid, (name, _foot) in S.plan.pieces.items()}
MIST, SWELL = -4000.0, 250.0        # the Mist: its surface 4,000 below the landing
MIST_VALUE = 0.99                    # its colour, scaled so that this room's grade lands it on the palette's (measured)
EYE = (0.0, -3814.0)                # the camera's plan position
EYE_UP = 4236.0                     # and its height
OVER = 5.0                          # how far a floor laps the lip of the face below it (so no sight line passes between them)
BED = -12.0                         # the bare rock round the paving: a flag's thickness under it
DECK = 4.0                          # the jetty's boards
LAMP = 700.0                        # the gate lamp's light
SUN_LIFT = -9.0                     # the sun 9 degrees lower (of the 10 a room may): the wheel's shadow is a third longer
LIP_SHADE = 0.85 if ARGS["slab"] > 0 else 0.6   # how far the cliff under the rim cools toward the shade (the stronger pass: 0.6 went grey-lavender, not blue)
CLIFF_FADE = 2300.0                 # the cliff under the rim is rock down to 1,250 below it, and then goes into the Mist's colour
BAY = (-350.0, 420.0, 640.0, 400.0)   # the winch bay: its middle (east), width, height, depth
if ARGS["bay"] > 0:
    BAY = (-330.0, 500.0, 720.0, 400.0)   # the stronger pass: it was 46 game pixels wide, the drum a striped cylinder in a dark square
BANNER_X, BANNER_TOP, BANNER_W, BANNER_L = -405.0, 1670.0, 236.0, 830.0   # the banner's pole (where it leaves the wall), the cloth's head, its size  #                    # the banner, on the wall east of the bay
GATE_W, GATE_H = 420.0, 880.0       # the gate's opening (the scale pass: 800 hung bell 5's lip at 587, on the hat of whoever goes in)
GATE_TOP = 1150.0                   # its front's top (80 up with it)
GX0, GX1, GN = 232.0, 788.0, 768.0  # the gate front: its two ends and its plane
HUT = (1328.0, -735.0, -150.0)      # the keeper's hut: its west wall's plane, its south and north ends
HUT_H, HUT_RIDGE = 800.0, 1070.0    # its eave and its roof's head (the scale pass: 512 and 780, the eave under a person's 530)
DOCK = (1004.0, -696.0, 1316.0, -154.0, 44.0)    # the store's step: its box and its height
BOLLARD = (150.0, -1250.0)          # the mooring bollard (the plan's third hole in the floor)
# which flags hold water (kit.flagstones): none that a thing stands on (the bollard stood in the middle of the biggest
# puddle, the wheel's bed stone in another) and none the floor's outline or the store's step cuts (a puddle cut by an
# outline has a straight edge); the big one is the flag EAST of the bollard's, out in the sun, and a small one lies in
# the north-east. The hash's own third, under the way from the wheel to the gate, is in the wheel's shadow
DRY = [BOLLARD, (-250.0, -700.0), (1100.0, -650.0), (-250.0, -1380.0)]
SUNK = [(623.0, -1179.0), (700.0, 60.0)]
PUDDLE = (10.0, 170.0, 170.0)       # the water's edge in a sunk flag: this far in, up to this much more, wandering this wide
WET_RING = (50.0, 0.1)              # a sunk flag is wet-dark within this of its water, and this much of that elsewhere (the polish: the whole flag dark read as a dark tile)
POOL_TONE = dict(shallow="#8e95a2", deep="#737d93", glint="#cdd3de")   # the water (the polish: kit's #858b9b..#5f6a86 graded to a navy cut-out)
MBS = {}
_el = math.atan2(-K.SUN[2], math.hypot(K.SUN[0], K.SUN[1])) + math.radians(SUN_LIFT)
SUN_DIR = (float(K.WIND[0] * math.cos(_el)), float(K.WIND[1] * math.cos(_el)), -math.sin(_el))     # the way this room's sunlight travels (kit.sunlight's)


def mb(mat, piece=0):
    return MBS.setdefault((mat, piece), B.MB())


# --------------------------------------------------------------------------- the land's lines (plan)
# the lip, walked from under the massif's south-west corner south along the west rim, round the promontory's front, and
# east under the east cliff: the drop is on its right
LIP = [(-1010.0, 4600.0), (-800.0, 1500.0), (-716.0, 760.0), (-696.0, 330.0), (-612.0, -90.0), (-590.0, -500.0), (-596.0, -900.0),
       (-578.0, -1260.0), (-520.0, -1450.0), (-380.0, -1525.0), (0.0, -1520.0), (500.0, -1575.0), (950.0, -1628.0), (1500.0, -1660.0),
       (2300.0, -1650.0), (3400.0, -1500.0)]
# the massif: its west face (which this camera never sees: it closes the corner), the back wall with the gate's alcove,
# the north-east face, and the east cliff down past the hut: one face, looking to its right
WALL = [(-760.0, 1180.0), (-718.0, 760.0), (-704.0, 640.0), (-640.0, 596.0), (-200.0, 592.0), (226.0, 592.0), (232.0, 800.0), (790.0, 800.0),
        (796.0, 612.0), (826.0, 622.0), (1272.0, 172.0), (1352.0, 60.0), (1402.0, -120.0), (1412.0, -760.0), (1424.0, -1250.0),
        (1530.0, -1720.0), (1800.0, -2600.0)]
# the paving: the walkable floor and 24 more, run in under the walls; a notch where the jetty's boards begin
PAVE = [(-474.0, -1424.0), (914.0, -1580.0), (1012.0, -1570.0), (1012.0, -1400.0), (1130.0, -1400.0), (1130.0, -1205.0), (1252.0, -1205.0),
        (1252.0, -1010.0), (1342.0, -1010.0), (1342.0, -900.0), (1520.0, -880.0), (1520.0, -100.0), (1400.0, 200.0), (900.0, 700.0),
        (800.0, 720.0), (800.0, 810.0), (224.0, 810.0), (224.0, 700.0), (-172.0, 700.0), (-172.0, 566.0), (-236.0, 566.0), (-236.0, 440.0),
        (-326.0, 440.0), (-326.0, 262.0), (-416.0, 262.0), (-416.0, 82.0), (-506.0, 82.0), (-506.0, -96.0),
        (-540.0, -806.0), (-500.0, -818.0), (-500.0, -1092.0), (-528.0, -1104.0)]
JETTY = ((-500.0, -952.0), (-920.0, -1000.0))
# where feet go (the flags are paler there and their joints full of grit)
WAYS = [[(-480.0, -955.0), (-170.0, -1010.0), (70.0, -760.0), (330.0, -200.0), (470.0, 300.0), (508.0, 760.0)],
        [(330.0, -200.0), (720.0, -330.0), (960.0, -430.0)]]
DRAIN = [(110.0, 566.0), (-90.0, 300.0), (-320.0, -40.0), (-476.0, -250.0), (-592.0, -322.0)]
FACES = {}
SHAFT = (-1000.0, 330.0, 420.0, -905.0)   # the lift's way down the cliff (chute()): its middle (north), half as wide as it is kept clear, the width it closes over, its back (east)
GREY_GREEN = ["#8b9478", "#848d74", "#939c80", "#7d876e"]    # the kit's cushion green, greyer still: on pale rock under this grade its own read as limes


def ways(X, N, width=190.0, core=60.0):
    d = np.minimum.reduce([K.path_dist(X, N, w) for w in WAYS])
    return np.clip(1 - (d - core) / width, 0, 1) * (0.6 + 0.8 * B.fbm(X / 210.0, N / 210.0 + 7, 2, 23))


def s_near(face, x, n):
    return float(face.s[int(np.argmin(np.hypot(face.line[:, 0] - x, face.line[:, 1] - n)))])


def anchor(face, x, n, h, out=10.0):
    return face.at(s_near(face, x, n), h, out=out)[0]


def wall_n(x, h, n=592.0):
    """How far south the back wall's rock stands at east ``x``, height ``h`` (its relief moves it)."""
    return float(anchor(FACES["wall"], x, n, h, out=0.0)[1])


def chute(V):
    """The groove the lift runs in (the scale pass). The cliff stands further out as it falls, and its third ledge
    reached under the basket: the lift's rope ran into rock 1,810 below the landing, and ended on a joint like a hook.
    Points of the cliff (x, n, up) under the rim are held back east of ``SHAFT``'s line in the basket's way."""
    V = np.array(V, float)
    c, half, fade, back = SHAFT
    w = 1 - sm((np.abs(V[..., 1] - c) - half) / fade)
    past = np.clip(back - V[..., 0], 0, None)
    V[..., 0] += w * past * 0.96
    return V


def in_shade(build, up):
    """``build(mb)`` with its colours taken toward the shade and the Mist as the cliff's own are at height ``up``: a
    fallen stone on a ledge 1,000 down was drawn in the rim's sunny stone and hung on the dark cliff like a lamp."""
    tmp = {}
    build(lambda m, p=0: tmp.setdefault((m, p), B.MB()))
    t = LIP_SHADE * float(sm((-150.0 - up) / 1150.0))
    zr, zm = K.mist_fade(MIST, SWELL, over=CLIFF_FADE)
    air = float(sm((zr - up) / (zr - zm)))
    far = K.lerp(K.col("rock_shade") * 0.9, K.col("mist") * MIST_VALUE, air)
    for (m, p), t_ in tmp.items():
        t_.C = [(c * (1 - max(t, air)) + far * max(t, air)).astype(np.float32) for c in t_.C]
        dst = mb(m, p)
        off = dst.n
        dst.V += t_.V; dst.C += t_.C; dst.UV += t_.UV
        dst.T += [q + off for q in t_.T]; dst.Q += [q + off for q in t_.Q]; dst.Ts += t_.Ts; dst.Qs += t_.Qs
        dst.n += t_.n


# --------------------------------------------------------------------------- the faces
def slabs(st, notch=0.08, cut=40.0, bevel=6.0, rough=10.0):
    """The same bedding (the same beds, joints and colours: nothing more is drawn from its stream) with each bed's face
    square: no lean back, no undercut swelling over its lower quarter, no worn round top, only a narrow ``notch`` (share
    of the bed) ``cut`` deep at its foot and a small ``bevel`` at its top, and less ``rough``. Seen from this camera the
    village's profile made every bed a rounded roll, the back wall a stack of pillows and the front lip soft rounded
    ledges. (The Flag Stair's ``slabs()``, copied, not imported; the stronger pass. ``--slab 0`` gives the rolls back.)"""
    if ARGS["slab"] <= 0:
        return st
    base = type(st)

    class Slabs(base):
        def offset(self, X, H):
            X, H = np.broadcast_arrays(np.asarray(X, float), np.asarray(H, float))
            k, p = self.bed(X, H)
            fb = self.B.fbm
            o = self.out[k] - cut * (1 - sm(p / notch)) - bevel * sm((p - 0.9) / 0.1)
            jd, blk, dep = self._joints(X, H, k, p)
            o = o + blk - self.jd * dep * np.clip(1 - jd / self.jw, 0, 1) ** 1.5
            return o + rough * (fb(X / 110.0 + self.seed, H / 110.0, 4, 77) - 0.5) + 4.0 * (fb(X / 33.0, H / 33.0 + self.seed, 2, 5) - 0.5)
    st.__class__ = Slabs
    return st


def build_faces():
    def rng(k):                                               # a stream to each face: changing one leaves the others as they were
        return np.random.default_rng(31700100 + k)
    mist = K.mist_fade(MIST, SWELL, over=CLIFF_FADE)
    # below the rim: the lip, ledge under ledge, down into shade and blue, and into the Mist. This camera stands east of
    # the west rim and looks north: of that stretch it sees the LEDGES' TOPS, each lower one further out
    st = slabs(K.strata(rng(11), 4500.0, 13000.0, band=(120.0, 340.0), out=(-50.0, 70.0)))
    tmp = B.MB()
    FACES["lip"] = K.cliff(lambda _m, _p=0: tmp, rng(1), LIP, MIST - 420.0, BED, side="right", hang=True, batter=0.15, benches=(-380.0, -1000.0, -1800.0),
                           bench_w=(120.0, 330.0), relief=70.0, facets=(300.0, 800.0), corner=46.0, st=st, shade=(-150.0, -1300.0, LIP_SHADE),
                           mist=mist, lichen=0.3, streaks=0.6, pin=120.0)
    mb("rock").add(chute(np.concatenate(tmp.V)), np.concatenate(tmp.C), quads=np.concatenate(tmp.Q), uv=np.concatenate(tmp.UV), smooth=bool(np.concatenate(tmp.Qs)[0]))

    def no_openings(x, n, h):                                 # the bay, the gate front and the hut stand in the rock's place
        bay = (x > BAY[0] - BAY[1] / 2 + 6.0) & (x < BAY[0] + BAY[1] / 2 - 6.0) & (n < 900.0) & (n > 400.0) & (h < BAY[2] - 6.0)
        gate = (x > GX0 + 6.0) & (x < GX1 - 6.0) & (n > 700.0) & (h < GATE_TOP)
        hut = (x > 1200.0) & (n > HUT[1] + 8.0) & (n < HUT[2] - 8.0) & (h < HUT_H + 8.0) & (x < 1560.0)
        return ~(bay | gate | hut)
    stw = slabs(K.strata(rng(12), 2500.0, 8000.0, band=(120.0, 330.0), out=(-34.0, 46.0)))
    FACES["wall"] = K.cliff(mb, rng(2), WALL, BED - 2.0, 2450.0, side="right", batter=0.14, benches=(1760.0,), bench_w=(110.0, 260.0),
                            relief=46.0, facets=(330.0, 880.0), corner=60.0, st=stw, lichen=0.45, streaks=0.7, keep=no_openings)


# --------------------------------------------------------------------------- the floors
def damp_at(X, N):
    """Where the landing is wet: along the back wall's foot, along the drain, toward the west rim (the Mist's breath)."""
    w = 0.9 * np.clip((N - 250.0) / 300.0, 0, 1)
    w = np.maximum(w, 0.8 * np.clip(1 - (K.path_dist(X, N, DRAIN) - 30.0) / 90.0, 0, 1))
    w = np.maximum(w, 0.55 * np.clip(1 - (X + 560.0) / 260.0, 0, 1))
    return np.clip(w * (0.55 + 0.8 * B.fbm(X / 170.0 + 4, N / 170.0, 3, 19)), 0, 1)


def flags(X, N):
    wr = ways(X, N)
    gr = B.fbm(X / 160.0 + 11, N / 160.0, 3, 29)
    grime = np.clip(0.3 + (gr - 0.5) * 3.0, 0, 1) * (1 - wr)                  # off the way the flags are duller: the way reads as the pale one
    return K.flagstones(X, N, size=(440.0, 310.0), worn=wr, wear=0.24, damp=0.75 * damp_at(X, N), grime=grime, low=0.11, dry=DRY, sunk=SUNK,
                        puddle=PUDDLE, turn=-7.0, seed=5, wet_ring=WET_RING)


def water(X, N):
    """Where water lies (over a half): the sunk flags' own pools, kept inside the paving, off the store's step and clear of
    the winch's bed stone. Each limit is a FIELD that falls through a half, folded in by a minimum: smooth, but where
    one bites it still cuts the water along the limit's own line, straight or round. None bites now: the flags that
    hold water are whole ones no limit reaches (DRY, SUNK)."""
    dock = [(DOCK[0], DOCK[1]), (DOCK[2], DOCK[1]), (DOCK[2], DOCK[3]), (DOCK[0], DOCK[3])]
    return np.minimum.reduce([flags(X, N)[3], (in_poly(X, N, PAVE) - 36.0) / 12.0, (-in_poly(X, N, dock) - 26.0) / 12.0,
                              (np.hypot(X - WINCH[0], N - WINCH[1]) - 176.0) / 12.0])


def pave_z(X, N):
    _c, g, rise, _p = flags(X, N)
    flat = np.clip(1 - (K.path_dist(X, N, DRAIN) - 45.0) / 25.0, 0, 1)        # level where the drain is cut (its stones lie on it)
    return (rise - 9.0 * g) * (1 - flat)


def in_poly(X, N, poly):
    sd, _px, _pn = K._poly_sd(X, N, np.asarray(poly, float))
    return sd


def build_floors():
    lipf, wall = FACES["lip"], FACES["wall"]
    # ---- the bare bed, out to the lips and in under the walls: the margin the monks did not pave
    s0, s1 = s_near(lipf, -704.0, 640.0), s_near(lipf, 1500.0, -1660.0)
    m = (lipf.s >= s0) & (lipf.s <= s1)
    edge = [tuple(p) for p in (lipf.line[m] + OVER * lipf.nrm[m])]
    under = K.offset_line(WALL[2:16], 170.0)
    bed = edge + [tuple(p) for p in under[::-1]]
    FACES["bed"] = bed

    def bed_colour(X, N):
        damp = np.clip(0.9 * damp_at(X, N) + 0.5 * np.clip(1 - K.path_dist(X, N, [tuple(p) for p in lipf.line[m]]) / 150.0, 0, 1), 0, 1)
        return K.limestone_floor(X, N, damp=0.8 * damp, seed=17, turn=24.0, joints=0.95)

    K.plan_floor(mb, bed, lambda X, N: BED - 10.0 * bed_colour(X, N)[1], lambda X, N: bed_colour(X, N)[0], step=20.0)
    # ---- the monks' flags
    K.plan_floor(mb, PAVE, pave_z, lambda X, N: flags(X, N)[0], step=12.5, mat="paving", uv=lambda X, N: np.zeros(np.shape(X) + (2,)))
    K.pool_sheet(mb, water, pave_z, (-560.0, -1600.0, 1340.0, 600.0), step=6.0, lift=2.5, sun=SUN_DIR, **POOL_TONE)


# --------------------------------------------------------------------------- the jetty, the gantry, the basket, the rope down
def build_jetty():
    rng = np.random.default_rng(317001)
    lipf = FACES["lip"]
    feet = [(0.36, anchor(lipf, -596.0, -975.0, -300.0, out=6.0)), (0.84, anchor(lipf, -596.0, -975.0, -620.0, out=6.0))]
    J = K.plank_jetty(mb, rng, JETTY[0], JETTY[1], 130.0, DECK, struts=feet, root=0.0)
    # a rope rail on the far side only (the near one would stand in front of whoever walks the jetty)
    K.rope_rail(mb, rng, [J["at"](0.3, 118.0, 0.0), J["at"](0.99, 118.0, 0.0)], height=345.0, spacing=150.0)
    p12 = PIECE["gantry"]
    foot = J["at"](1.0, 0.0, 0.0) + np.array([-22.0, 0.0, -DECK])
    K.timber(mb("wood", p12), [J["at"](1.0, -150.0, -30.0) + (-22.0, 0, 0), J["at"](1.0, 150.0, -30.0) + (-22.0, 0, 0)], 46.0, 52.0, pick(rng, K.GREY_TIMBER, 1, 0.04)[0] * 0.8)
    G = K.gantry(mb, rng, foot, height=880.0, reach=215.0, heading=(-1.0, 0.0), piece=p12)
    head = G["head"]
    ring = head - UP * 290.0
    K.rope_run(mb, rng, [head - UP * 30.0, ring], r=6.0, piece=p12)
    under = K.lift_basket(mb, rng, (head[0], head[1], -64.0), ring, r=190.0, h=320.0, piece=p12)       # (the scale pass: its rim at a rider's waist, was at the thigh)
    # the lift's rope, below its basket: straight down until it is too thin to see
    K.drop_rope(mb, rng, under, 3350.0, r=6.5)
    return G


# --------------------------------------------------------------------------- the winch (front piece 11) and its rope
def build_winch(G):
    rng = np.random.default_rng(317002)
    p11 = PIECE["winch"]
    at = (WINCH[0], WINCH[1] - 96.0, 0.0)
    A.box(mb("dressed"), (WINCH[0], WINCH[1] - 6.0, -2.0), (214.0, 250.0, 26.0), pick(rng, K.MONK_STONE, 1, 0.04)[0] * 0.94)       # its bed stone
    W = K.winch(mb, rng, at, r=305.0, hub=468.0, face=(0.0, -1.0), barrel=(88.0, 110.0), splay=88.0, piece=p11)
    # the lift's rope: from the barrel's top out over the jetty to the gantry's sheave
    K.rope_run(mb, rng, [W["lead"], G["head"] + UP * 30.0], r=6.2, sag=0.03, piece=p11)
    # its tail: down behind the barrel and along the floor's west edge to the drum in the bay (it lies on the floor: a decal)
    t = W["tail"]
    K.rope_run(mb, rng, [(t[0], t[1]), (-372.0, -560.0), (-398.0, -330.0), (-452.0, -150.0), (-464.0, 78.0)], lie=3.0)
    K.rope_run(mb, rng, [(-464.0, 84.0), (-456.0, 200.0), (-430.0, 330.0), (-382.0, 470.0), (BAY[0] - 20.0, 600.0)], lie=BED)
    return W


# --------------------------------------------------------------------------- the winch bay, the drum, the banner
def bedroll_blue(rng, pos, *, length, r, yaw):
    """kit.bedroll in Burmecian blue, with a folded blanket of a paler blue laid across it (the kit's own picks its
    colour from undyed, blue and green: here it came out undyed). Draws what kit.bedroll draws, in its order."""
    d = np.array([math.cos(yaw), math.sin(yaw), 0.0])
    p = np.asarray(pos, float) + UP * r
    B.pick(rng, K.UNDYED + K.BLUE_CLOTH[:2] + ["#7f9a6e"], 1, 0.06)
    c = hexc(K.BLUE_CLOTH[1]) * 0.95
    B.tube(mb("cloth"), [p - d * length / 2, p, p + d * length / 2], [r, r * 1.04, r], c, sides=10, rng=rng)
    for f in (-0.3, 0.3):
        B.tube(mb("rope"), [p + d * (length * f - 5), p + d * (length * f + 5)], r * 1.05, K.col("rope_pale") * 0.8, sides=10, cap=False)
    side = np.cross(UP, d)
    q = np.asarray(pos, float) + side * (r * 2.4)
    R = np.stack([d, side, UP], -1)
    A.box(mb("cloth"), q + UP * 10.0, (length * 0.62, r * 2.3, 20.0), hexc(K.BLUE_CLOTH[2]) * 1.05, R=R)
    A.box(mb("cloth"), q + UP * 26.0 + d * 8.0, (length * 0.58, r * 2.1, 12.0), hexc(K.BLUE_CLOTH[3]) * 1.1, R=R)


def build_bay():
    rng = np.random.default_rng(317003)
    x0, x1 = BAY[0] - BAY[1] / 2, BAY[0] + BAY[1] / 2
    n = min(wall_n(x, h) for x in np.linspace(x0 - 80.0, x1 + 80.0, 9) for h in (60.0, 330.0, 600.0, 720.0)) - 4.0     # the frame stands clear of the rock
    bay = K.rock_bay(mb, rng, (BAY[0], n, BED + 12.0), (0.0, -1.0), BAY[1], BAY[2], BAY[3], back=150.0)
    if ARGS["bay"] > 0:
        K.rope_drum(mb, rng, bay["at"](10.0, 150.0, 225.0), (1.0, 0.0), r=140.0, length=330.0, ground=BED + 12.0)
        K.rope_coil(mb, rng, bay["at"](-170.0, 50.0, 0.0), r=66.0, turns=4, layers=3)
        # Old Pell's bed is in the bay's mouth, beside the drum: Burmecian blue (the brief: "a refugee's bedroll by the
        # winch, Burmecian blue cloth"; the kit's pick came out undyed, a pale stub), and his blanket folded on it
        bedroll_blue(rng, bay["at"](175.0, 46.0, 0.0), yaw=0.3, length=200.0, r=40.0)
    else:
        K.rope_drum(mb, rng, bay["at"](20.0, 165.0, 205.0), (1.0, 0.0), r=118.0, length=270.0, ground=BED + 12.0)
        K.rope_coil(mb, rng, bay["at"](-140.0, 48.0, 0.0), r=62.0, turns=4, layers=3)
        # Old Pell's bed is in the bay's mouth, beside the drum
        K.bedroll(mb, rng, bay["at"](150.0, 40.0, 0.0), yaw=0.35, length=150.0, r=34.0)
    # the banner: bleached, a ghost of blue, a faint bell. It hangs from a long pole that stands out of the wall above the
    # bay, turned to the south-west. The back wall looks south: the sun rakes along it, and a cloth flat on it was grey
    # (the first two tries). Turned so, the cloth takes the sun square on, this camera still sees its face at seven
    # tenths of its width, and its shadow lies along the wall toward the gate. The wall leans back, so the pole is long:
    # the cloth must hang clear of the rock at its foot, and its foot is 840 up, over the head of anyone under it
    face = K.unit(np.array([-1.0, -1.0, 0.0]))
    along = np.array([-face[1], face[0], 0.0])                # the pole's way out of the wall (south-east)
    foot_h, root_h = BANNER_TOP - BANNER_L, BANNER_TOP + 34.0
    root = np.array([BANNER_X, wall_n(BANNER_X, root_h) + 30.0, root_h])
    rock = min(wall_n(BANNER_X + dx, h) for dx in (120.0, 220.0, 320.0) for h in np.linspace(foot_h - 60.0, root_h, 6))    # the rock's southmost, where the cloth hangs
    d0 = max(50.0, (root[1] - (rock - 36.0)) / abs(along[1]))
    head = root + along * (d0 + BANNER_W / 2) - UP * 34.0
    pc = pick(rng, K.POLE, 1, 0.04)[0] * 0.8
    span = d0 + BANNER_W + 46.0
    tip = root + along * span + UP * 46.0
    B.tube(mb("wood"), [root, tip], [17.0, 9.0], pc, sides=7, rng=rng)
    hb = root_h - 330.0
    B.tube(mb("wood"), [root + along * (0.5 * span) + UP * 20.0, (BANNER_X + 50.0, wall_n(BANNER_X + 50.0, hb) + 24.0, hb)], 9.0, pc * 0.9, sides=6, rng=rng)
    B.blobs(mb("metal"), [tip], (13.0, 13.0, 13.0), hexc(K.IRON[0]) * 1.3, rng, lump=0.05, rings=5, segs=8)
    K.banner(mb, rng, head, BANNER_W, BANNER_L, face=(face[0], face[1]), swing=5.0, ghost_amount=0.9,
             cords=[head - along * (BANNER_W / 2) + UP * 40.0, head + along * (BANNER_W / 2) + UP * 50.0])
    return bay


# --------------------------------------------------------------------------- the gate (front piece 10), bell 5, the lamp
def build_gate():
    rng = np.random.default_rng(317004)
    p = PIECE["gate"]
    x0, x1, n = GX0, GX1, GN
    top = GATE_TOP
    bs = pick(rng, K.BUR_STONE, 1, 0.03)[0]
    A.box(mb("dressed", p), ((x0 + x1) / 2, n + 110.0, top / 2 - 10.0), (x1 - x0 + 24.0, 216.0, top + 20.0), bs * 0.9)
    K.masonry(mb, rng, (x0, n), (x1, n), 150.0, top, age="bur", piece=p)
    # (the scale pass: the monks' plinth ran on across the opening, a wall 170 high in the doorway with a coping on it, and
    # the arch's jambs hide all the rest of it. Its random numbers are still drawn, into nothing)
    K.masonry(lambda _m, _p=0: B.MB(), rng, (x0 - 14.0, n - 16.0), (x1 + 14.0, n - 16.0), -10.0, 150.0, course=(74.0, 84.0), lichen=0.6, piece=p)
    pick(rng, K.MONK_STONE, 1, 0.04)
    fr = K.bur_door(mb, rng, (GATE[0], n - 18.0, 0.0), (0.0, -1.0), width=GATE_W, height=GATE_H, open_deg=72.0, lamp=False, piece=p)
    # bell 5, the lift gate's bell: in the arch's head, its clapper tied
    K.bell(mb, rng, (GATE[0], n - 46.0, GATE_H - 14.0), mouth=184.0, piece=p)
    # the lamp: a stream of its own, so the two renders of a lamps pair differ by the lamp alone (ARTPASS.md)
    flame = K.lamp_niche(mb, np.random.default_rng(3170041), (GATE[0], n - 4.0, GATE_H + 104.0), (0.0, -1.0), w=100.0, h=128.0, lit=LAMPS, piece=p)
    K.scallop_coping(mb, rng, (x0 - 16.0, n - 2.0), (x1 + 16.0, n - 2.0), top, lobe=72.0, proud=32.0, back=190.0, piece=p)
    K.tile_cap(mb, rng, ((x0 + x1) / 2, n + 72.0, top - 4.0), (310.0, 150.0), 200.0, box=5.0, scale=38.0, piece=p)
    return flame, np.array([(x0 + x1) / 2, n + 72.0, top + 196.0])


def build_flags(cap):
    rng = np.random.default_rng(317005)
    wall = FACES["wall"]
    hd = cap + UP * 40.0
    FLAG = dict(flag=104.0, gap=138.0)
    # from the cap's finial. This camera looks DOWN on a flag: lifted by the wind it lies near level, and from above that
    # is its whole square, whichever way its cord runs (on a low camera a cord across the picture shows flags edge-on).
    # One line runs out south-east over the floor to the east cliff above the hut, far over every head; one climbs the
    # cliff above the gate; one goes up to the left, behind the banner's pole
    K.flag_line(mb, rng, hd - UP * 4.0, anchor(wall, 1410.0, -110.0, 1180.0), sag=0.07, belly=0.05, swing=(58.0, 80.0), **FLAG)
    K.flag_line(mb, rng, anchor(wall, 330.0, 800.0, 2080.0), hd + UP * 5.0, sag=0.05, belly=0.05, swing=(56.0, 80.0), **FLAG)
    K.flag_line(mb, rng, anchor(wall, -110.0, 592.0, 1960.0), hd, sag=0.07, belly=0.05, swing=(58.0, 82.0), **FLAG)


# --------------------------------------------------------------------------- the keeper's hut, the store (front piece 13)
def build_east():
    rng = np.random.default_rng(317006)
    xw, ns, nn = HUT
    # (the scale pass: its walls were 500 high under an eave at 512, its door 220 by 428: a person is 530. On a stream of
    # its own, so the store and all after it keep theirs)
    hr = np.random.default_rng(3170062)
    for a, b in (((xw, nn), (xw, ns)), ((xw - 2.0, ns), (xw + 470.0, ns))):
        K.masonry(lambda _m, _p=0: B.MB(), rng, a, b, -8.0, 500.0, lichen=0.5)
        K.masonry(mb, hr, a, b, -8.0, HUT_H - 12.0, lichen=0.5)                                     # its west wall, its south end
    stone = pick(rng, K.MONK_STONE, 1, 0.04)[0]
    A.box(mb("dressed"), (xw + 240.0, (ns + nn) / 2, HUT_H / 2 - 14.0), (470.0, nn - ns - 10.0, HUT_H - 12.0), stone * 0.85)
    mb("dressed").add([(xw, ns - 1.0, HUT_H - 14.0), (xw + 470.0, ns - 1.0, HUT_H - 14.0), (xw + 470.0, ns - 1.0, HUT_RIDGE - 10.0)], stone * 0.9, tris=[(0, 1, 2)])
    K.tile_roof(mb, rng, (xw + 480.0, nn + 14.0), (xw + 480.0, ns - 14.0), HUT_RIDGE, HUT_H, 500.0, scale=48.0)
    # its door: grey boards in the monks' square frame, shut
    wood = pick(rng, K.GREY_TIMBER, 6, 0.06)
    dn, dw, d0, d1 = -480.0, 320.0, DOCK[4], DOCK[4] + 660.0       # its middle (north), its width, from the step up to 660 over it
    for i in range(7):
        A.box(mb("wood"), (xw - 7.0, dn - dw / 2 + dw / 7 * (i + 0.5), (d0 + d1) / 2), (12.0, dw / 7 - 3.0, d1 - d0), wood[i % 5] * (0.86 - 0.04 * (i // 5)))
    for hb in (0.24, 0.76):
        A.box(mb("wood"), (xw - 12.0, dn, d0 + hb * (d1 - d0)), (10.0, dw - 16.0, 36.0), wood[5] * 0.7)
    A.box(mb("dressed"), (xw - 10.0, dn, d1 + 30.0), (40.0, dw + 100.0, 60.0), stone * 1.02)
    for sg in (-1, 1):
        A.box(mb("dressed"), (xw - 10.0, dn + sg * (dw / 2 + 22.0), (d0 + d1) / 2), (40.0, 44.0, d1 - d0), stone * 0.98)
    # the store: the hut's front step, and what the lift needs kept dry
    p = PIECE["store"]
    x0, n0, x1, n1, h = DOCK
    K.masonry(mb, rng, (x0, n1), (x0, n0), -8.0, h - 4.0, course=(44.0, 52.0), lichen=0.4)
    K.masonry(mb, rng, (x0, n0), (x1, n0), -8.0, h - 4.0, course=(44.0, 52.0), lichen=0.4)
    K.plan_floor(mb, [(x0 - 6.0, n0 - 6.0), (x1 + 12.0, n0 - 6.0), (x1 + 12.0, n1 + 6.0), (x0 - 6.0, n1 + 6.0)],
                 lambda X, N: h + 0.6 * pave_z(X, N), lambda X, N: flags(X + 3000.0, N)[0] * 1.02, step=12.5, mat="paving",
                 uv=lambda X, N: np.zeros(np.shape(X) + (2,)))
    # (the scale pass: the row of stones is 400 long and stood 92 out over the step's south end, on air; the row now lies
    # on the step, and the coils and the jar make room for it)
    K.counterweights(mb, rng, (x0 + 90.0, n0 + 228.0, h), 5, yaw=math.pi / 2, piece=p)
    K.rope_coil(mb, rng, (x0 + 226.0, n0 + 170.0, h), r=80.0, turns=5, layers=3, piece=p)
    K.rope_coil(mb, rng, (x0 + 86.0, n0 + 490.0, h), r=56.0, turns=4, layers=2, piece=p)
    K.jar(mb, rng, (x0 + 232.0, n1 - 58.0, h), h=150.0, lid=True, piece=p)
    if ARGS["bay"] > 0:
        # the stronger pass: blankets of Burmecian blue folded on the step, kept dry for whoever comes up in the basket
        # (the opening frame had no colour but the hut's roof and the basket's rag). A stream of its own
        g = np.random.default_rng(3170061)
        R = np.stack([K.unit(np.array([0.97, 0.24, 0.0])), K.unit(np.array([-0.24, 0.97, 0.0])), UP], -1)
        z = h
        for i, (w, d, t) in enumerate(((156.0, 120.0, 18.0), (144.0, 110.0, 16.0))):
            c = hexc(K.BLUE_CLOTH[(i + 2) % 4]) * g.uniform(1.25, 1.4)      # sun-faded a little: at the kit's own blue it read as a navy box
            A.box(mb("cloth", p), (x1 - 96.0 + g.uniform(-8, 8), n1 - 190.0 + g.uniform(-8, 8), z + t / 2), (w, d, t), c, R=R)
            z += t


# --------------------------------------------------------------------------- what lies about: rope, weights, the bollard, the drain
def build_floor_things():
    rng = np.random.default_rng(317007)
    # on the bare rock north-west of the paving, by the winch's tail: the counterweight stones and coils of rope
    K.counterweights(mb, rng, (-508.0, 170.0, BED), 5, yaw=1.1)
    K.counterweight(mb, rng, (-560.0, 20.0, BED), yaw=0.4)
    K.rope_coil(mb, rng, (-560.0, 330.0, BED), r=88.0, turns=5, layers=3)
    K.rope_coil(mb, rng, (-430.0, 470.0, BED), r=70.0, turns=4, layers=2)
    K.rope_coil(mb, rng, (-545.0, -160.0, BED), r=60.0, turns=4, layers=2)
    # the mooring bollard: a low worn stone post, a ring, a coil round its foot
    bx, bn = BOLLARD
    c = pick(rng, K.MONK_STONE, 1, 0.04)[0]
    # (the scale pass: its base stone was 150 across under a coil 152 across: one corner stuck out, a torn triangle)
    A.box(mb("dressed"), (bx, bn, 2.0), (108.0, 108.0, 22.0), c * 0.92, R=np.stack([K.unit(np.array([0.92, 0.38, 0.0])), K.unit(np.array([-0.38, 0.92, 0.0])), UP], -1))
    B.lathe(mb("dressed"), [(47.0, 8.0), (45.0, 78.0), (52.0, 84.0), (52.0, 100.0), (34.0, 108.0)], (bx, bn, 0.0),
            np.array([c * f for f in (0.7, 0.78, 0.6, 0.6, 0.66)]), segs=8, wobble=0.03, seed=7, close_top=True)
    K.rope_coil(mb, rng, (bx, bn, 13.0), r=76.0, turns=2, layers=2)
    # its loose end lies off it in one slack curve. (The first was ``rope_run(lie=)``, which wanders: on a rope this short
    # that drew a zigzag, a white squiggle. Its random numbers are still drawn, into nothing, so that the drain and the
    # moss this stream draws next are as they were: the lamps-on render is the first pass's.)
    K.rope_run(lambda _m, _p=0: B.MB(), rng, [(bx + 70.0, bn - 20.0), (bx + 140.0, bn - 62.0), (bx + 215.0, bn - 74.0)], lie=3.0)
    end = B.smooth_path(np.array([(bx + 60.0, bn - 46.0, 9.3), (bx + 108.0, bn - 86.0, 9.3), (bx + 178.0, bn - 98.0, 9.3), (bx + 240.0, bn - 74.0, 9.3),
                                  (bx + 276.0, bn - 28.0, 9.3)]), 8)
    B.tube(mb("rope"), end, 7.0, K.PALE_ROPE, sides=5, cap=False, rng=np.random.default_rng(3170071))
    # the drain: cut from the back wall's foot across the flags to the west lip, a spout stone over the edge
    P = B.smooth_path(np.array([(x, n, 0.0) for x, n in DRAIN]), 8)
    onfloor = in_poly(P[:, 0], P[:, 1], PAVE) > 0
    P[:, 2] = np.where(onfloor, 1.0, BED + 1.0)
    K.channel(mb, rng, P[onfloor], width=44.0, moss=0.5, ferns=0.0)
    K.channel(mb, rng, P[~onfloor], width=44.0, moss=0.9, ferns=0.0)
    lipf = FACES["lip"]
    A.box(mb("dressed"), (DRAIN[-1][0] - 22.0, DRAIN[-1][1] - 12.0, BED - 6.0), (120.0, 64.0, 26.0), pick(rng, K.MONK_STONE, 1, 0.04)[0] * 0.9,
          R=np.stack([K.unit(np.array([-0.85, -0.52, 0.0])), K.unit(np.array([0.52, -0.85, 0.0])), UP], -1))
    q, nn = lipf.at(s_near(lipf, DRAIN[-1][0], DRAIN[-1][1]), -60.0, out=4.0)
    K.water_fall(mb, rng, (DRAIN[-1][0] - 74.0, DRAIN[-1][1] - 44.0, BED - 12.0), 260.0, width=8.0)
    for dz, ln, wd in ((-20.0, 420.0, 150.0), (-380.0, 300.0, 200.0)):
        q, nn = lipf.at(s_near(lipf, DRAIN[-1][0], DRAIN[-1][1]) + rng.uniform(-20, 20), BED + dz, out=4.0)
        K.moss_streak(mb, rng, tuple(q), ln, wd, (nn[0], nn[1]), density=1.1)


# --------------------------------------------------------------------------- moss and fern at the lip, cushions, pines, rubble
def build_plants():
    rng = np.random.default_rng(317008)
    lipf, wall = FACES["lip"], FACES["wall"]
    # the left lip: moss in the cracks all along it, fern where the rock is wettest (it marks where the water is)
    s0, s1 = s_near(lipf, -696.0, 330.0), s_near(lipf, -520.0, -1450.0)
    for sa in np.arange(s0, s1, 150.0):
        if abs(float(np.interp(sa + 75.0, lipf.s, lipf.line[:, 1])) + 962.0) < 190.0:
            continue                                          # not under the jetty's boards
        a = np.array([np.interp(sa, lipf.s, lipf.line[:, i]) for i in range(2)])
        b = np.array([np.interp(sa + 150.0, lipf.s, lipf.line[:, i]) for i in range(2)])
        ina = np.array([np.interp(sa + 75.0, lipf.s, lipf.nrm[:, i]) for i in range(2)]) * -1.0
        off = rng.uniform(16.0, 44.0)
        K.moss_line(mb, rng, [(a[0] + ina[0] * off, a[1] + ina[1] * off, BED), (b[0] + ina[0] * off, b[1] + ina[1] * off, BED)], width=34.0,
                    density=rng.uniform(0.9, 1.7), ferns=rng.uniform(0.7, 1.9), fern_size=(30.0, 58.0))
        q, nn = lipf.at(sa + rng.uniform(20, 130), BED - rng.uniform(20, 90), out=4.0)
        K.moss_streak(mb, rng, tuple(q), float(rng.uniform(150, 380)), float(rng.uniform(70, 150)), (nn[0], nn[1]), density=1.0)
    # the front lip: moss only (nothing that stands up on the floor's bottom edge)
    for sa in np.arange(s1, s_near(lipf, 1300.0, -1650.0), 210.0):
        q, nn = lipf.at(sa + rng.uniform(0, 150), BED - rng.uniform(10, 60), out=4.0)
        K.moss_streak(mb, rng, tuple(q), float(rng.uniform(120, 300)), float(rng.uniform(60, 130)), (nn[0], nn[1]), density=0.8)
    # cushion plants in the bare rock's joints (none on the flags); fallen blocks at the walls' feet
    cx, cn = rng.uniform(-700.0, 1500.0, 900), rng.uniform(-1650.0, 620.0, 900)
    ok = (in_poly(cx, cn, PAVE) < -26.0) & (in_poly(cx, cn, FACES["bed"]) > 30.0) & (K.path_dist(cx, cn, WALL) > 60.0)
    ok &= (K.limestone_floor(cx, cn, seed=17, turn=24.0, joints=0.95)[1] > 0.3) | (rng.uniform(size=900) < 0.1)
    pick_ = rng.uniform(size=900) < 0.8
    pts = [(x, n, BED) for x, n in zip(cx[ok & pick_], cn[ok & pick_])]
    rub = [(x, n, BED) for x, n in zip(cx[ok & ~pick_], cn[ok & ~pick_])]
    K.cushions(mb, rng, pts[::2], size=(9.0, 20.0), colours=GREY_GREEN)
    K.rubble(mb, rng, rub[::2], size=(20.0, 46.0))
    none = lambda _m, _p=0: B.MB()  # noqa: E731
    K.rubble(mb, rng, [(1262.0, 196.0, 0.0), (1352.0, 20.0, 0.0), (1368.0, -830.0, BED), (1392.0, -990.0, BED), (1300.0, -1210.0, BED), (1180.0, -1420.0, BED),
                       (-236.0, 520.0, BED), (742.0, 652.0, 0.0)], size=(26.0, 58.0))
    # the wall's ledges: cushions, a dwarf pine or two, bent east
    L = wall.s[-1]
    for j in range(len(wall.benches)):
        for s in np.arange(900.0, L - 900.0, 160.0):
            p = wall.ledge(j, s + rng.uniform(-50, 50), inset=rng.uniform(0.25, 0.7))
            if p is None:
                continue
            u = rng.uniform()
            if u < 0.18:
                K.cushions(mb, rng, [p + (rng.uniform(-40, 40), rng.uniform(-20, 20), 0) for _ in range(int(rng.integers(1, 3)))], size=(13.0, 30.0), colours=GREY_GREEN)
            elif u < 0.34 and (p[0] < 150.0 or p[0] > 900.0):
                # (the scale pass: none on the north-east ledge. Its boughs grew into the rock behind, and the two trunks that
                # were left stood in the frame's corner like a pair of tusks. Their random numbers are still drawn)
                K.bent_pine(mb if p[0] < 150.0 else none, rng, p, rng.uniform(220, 330), lean=rng.uniform(0.6, 0.85), boughs=int(rng.integers(4, 6)))
            elif u < 0.6:
                K.rubble(mb, rng, [p], size=(26.0, 56.0))
    for j in range(len(lipf.benches)):
        for s in np.arange(s_near(lipf, -716.0, 760.0), s_near(lipf, 1400.0, -1650.0), 190.0):
            p = lipf.ledge(j, s + rng.uniform(-60, 60), inset=rng.uniform(0.3, 0.7))
            if p is None or rng.uniform() < 0.72:
                continue
            p = chute(p)
            if rng.uniform() < 0.45:
                in_shade(lambda m_: K.cushions(m_, rng, [p + (rng.uniform(-30, 30), rng.uniform(-30, 30), 0)], size=(14.0, 28.0), colours=GREY_GREEN), p[2])
            else:
                in_shade(lambda m_: K.rubble(m_, rng, [p + (rng.uniform(-30, 30), rng.uniform(-30, 30), 0)], size=(20.0, 44.0)), p[2])


# --------------------------------------------------------------------------- the Mist, the pinnacles, the tower of vapour, the wisps
# how far round each pinnacle the sea is held calm, in its radii (the stronger pass: at 2, calm for 1,650 round each, the
# middle of the Mist that the gate shows, where both pinnacles stand, was one flat field with no swell in it)
PIN_CALM = ARGS["calm"]
PINS = [((-2760.0, 3750.0), -2550.0, 330.0, 0.5), ((-2900.0, 6300.0), -2350.0, 300.0, 0.85)]
# the tower of vapour: it stands in the swells out from the cliff, west of the jetty's end, and leans with the wind toward
# the cliff; its head is 2,100 below the deck, under the basket in the picture, and the whole of it is in the picture
TOWER_FOOT = (-2150.0, -560.0, -3800.0)
TOWER_RISE, TOWER_LEAN, TOWER_R = 1700.0, 680.0, 270.0
# the sea's tones (kit.mist_sea): the fourth pass's 0.3 / 0.14 / 0.4 drew a quiet pale field whose swells could not be
# found at game size (the Mist read faint); the stronger pass gives the puffs their sunward tops and lee creases
SEA = (dict(crease=0.55, top=0.28, form=0.6, puff=(1000.0 * ARGS["puff"], 430.0 * ARGS["puff"])) if ARGS["form"] > 0 else
       dict(crease=0.3, top=0.14, form=0.4, puff=(1000.0, 430.0)))
TOWER = dict(core=8, flank=14, small=16, wisps=3, veil=3, haze=4, body=0.15, crest=0.3, lee=0.03)     # kit.mist_tower


def _first_tower_draws(rng):
    """The random numbers the first tower of vapour drew (eight piled lumps and two veils: the review took it down as a
    heap of snowballs). They are still drawn, into nothing, so that what this stream draws next, the wisps under the
    jetty, is as it was."""
    for _ in range(8):
        rng.uniform(0.88, 1.14), rng.normal(0, 1), rng.normal(0, 1), rng.uniform(0.85, 1.05), rng.integers(999)
    for _ in range(2):
        K.mist_wisps(lambda _m, _p=0: B.MB(), rng, [(0.0, 0.0, 0.0)], size=(100.0, 100.0), shape=(1.0, 1.0, 1.0), mat="mist_thin")


def broken_top(x, n, top, r, far, mist):
    """The top of a pinnacle as a bed that broke: two blocks of the same rock lying on its flat head, off its middle. (The
    scale pass: kit.pinnacle's ``crown`` closes its broken ring with one fan of triangles to a point in the middle: from
    this high camera the nearer pinnacle was a cut pie.)"""
    g = np.random.default_rng(int(abs(x)) + 31700)
    for k, (dx, dn, rr, up, sd) in enumerate(((-0.10, 0.10, 0.50, 0.40, 4), (0.24, -0.16, 0.30, 0.16, 5))):
        K.pinnacle(mb, g, (x + dx * r, n + dn * r, top - 60.0), top + up * r, rr * r, taper=0.94, sides=sd, flat_top=True, far=far, mist=mist, segs=32, vapour=False)


def crag(x, n, top, r, far, mist, lean):
    """A pinnacle for a camera that looks down on it (the seventh pass: one round column with a flat head, seen from above,
    was a chess piece however its head was broken): half a dozen squared columns of the same beds stood together, each broken
    off at its own height, the tallest off the middle."""
    g = np.random.default_rng(int(abs(x) + abs(n)))
    for dx, dn, rr, down, sd in ((0.06, 0.16, 0.50, 0.0, 5), (0.46, -0.16, 0.42, 0.85, 4), (-0.44, 0.02, 0.44, 0.5, 5), (0.24, 0.56, 0.36, 1.25, 4), (-0.16, -0.50, 0.40, 1.5, 4),
                                 (-0.56, 0.5, 0.30, 1.9, 5), (0.5, -0.62, 0.26, 2.0, 5)):
        K.pinnacle(mb, g, (x + dx * r, n + dn * r, MIST - 400.0), top - down * r, rr * r, taper=0.82, sides=sd, flat_top=True, far=far, mist=mist,
                   lean=(lean[0] * g.uniform(0.6, 1.2), lean[1] * g.uniform(0.6, 1.2)), segs=28, vapour=False, ledges=0.7, beds=0.8)


def build_mist():
    rng = np.random.default_rng(317009)
    lipf = FACES["lip"]
    mist = K.mist_fade(MIST, SWELL, over=700.0)
    zs = MIST + 1.75 * SWELL
    feet = []
    for sv in np.arange(0.0, float(lipf.s[-1]), 420.0):       # where the rock goes in: along the cliff's foot
        q, _n = lipf.at(sv, zs)
        feet.append((float(q[0]), float(q[1]), 260.0))
    feet += [(x, n, PIN_CALM * r) for (x, n), _t, r, _f in PINS]
    wh = K.unit(np.array([K.WIND[0], K.WIND[1], 0.0]))
    t_foot = np.array(TOWER_FOOT)
    t_top = t_foot + wh * TOWER_LEAN + UP * TOWER_RISE
    K.mist_sea(mb, rng, MIST, (-9500.0, -4200.0, 3600.0, 15500.0), eye=EYE, swell=SWELL, step=120.0, feet=feet,
               towers=[(-4200.0, 3400.0, 1500.0, 500.0), (-2600.0, 9000.0, 2200.0, 700.0)],
               sun=SUN_DIR, value=MIST_VALUE, **SEA)
    # (the second polish: taper 0.3, ledges 0.8, crown 0.6 and a ring of vapour round each foot drew a narrow neck under a
    # pointed top on a round white base: from the gate they read as a chess piece and a hooded figure. Now a broad
    # column broken flat at its top, the sea's own feet (above) its meeting with the Mist; the vapour's numbers are
    # still drawn, into nothing, so the wisps under the jetty are as they were)
    for (x, n), top, r, far in PINS:
        lean = (rng.uniform(40, 110), rng.uniform(-60, 60))
        g = np.random.default_rng(0)
        g.bit_generator.state = rng.bit_generator.state             # its own copy of the stream: the column's beds and faces as they were
        kw = dict(taper=0.7, sides=5, far=far, mist=mist, lean=lean, segs=40, vapour=False, ledges=0.5, beds=0.7)
        K.pinnacle(lambda _m, _p=0: B.MB(), rng, (x, n, MIST - 400.0), top, r, crown=0.4, **kw)
        if weather.ON:
            crag(x, n, top, 1.15 * r, far, mist, lean)
        else:
            K.pinnacle(mb, g, (x, n, MIST - 400.0), top - 0.3 * r, r, flat_top=True, **kw)
            broken_top(x + lean[0], n + lean[1], top - 0.3 * r, r * 0.7, far, mist)
        K.mist_foot(lambda _m, _p=0: B.MB(), rng, (x, n, mist[1]), r)
    # the tower of vapour (kit.mist_tower): soft lumps of three sizes with no outline, up a leaning axis out of the swells
    # (no mound under it: a mound's lee side is a dark band beside the tower); its head is torn into wisps drawn off
    # downwind, toward the cliff. Its own random stream
    _first_tower_draws(rng)
    if ARGS["tower"] > 0:
        K.mist_tower(mb, np.random.default_rng(3170091), t_foot, t_top, TOWER_R, wind=K.WIND, eye=(EYE[0], EYE[1], EYE_UP),
                     sun=SUN_DIR, value=MIST_VALUE, **TOWER)
    # wisps round the jetty's end: two, thin, under its boards and in front of the cliff, where no walker can be behind
    # one. In the Mist's colour AS THIS ROOM DRAWS IT (the kit's own, unscaled, is darker than the scaled sea behind
    # it: the first wisps here were grey streaks)
    # (the stronger pass: each was one lump 90 to 140 across, and once the cliff behind went blue it read in the opening
    # frame as a pale disc on the rock. Now each is two long lumps drawn out along the wind, the second a little
    # higher downwind: a soft streak lifted off the Mist, not a disc; three thin ones read as a wiggle)
    wc = K.lerp(K.col("mist"), K.col("mist_top"), 0.1) * MIST_VALUE
    wd = np.array([K.WIND[0], K.WIND[1], 0.0])
    # (the scale pass: the second lay half inside the cliff, which cut it off along a hard edge: 360 further out)
    for at in ((-1040.0, -1060.0, -150.0), (-1260.0, -1330.0, -560.0)):
        row = [np.array(at) + wd * (90.0 * (i - 0.5)) + UP * (25.0 * i) for i in range(2)]
        K.mist_wisps(mb, rng, row, size=(105.0, 135.0), shape=(1.0, 0.5, 0.34), colour=wc, mat="mist_thin")


def main():
    build_faces()
    build_floors()
    G = build_jetty()
    build_winch(G)
    build_bay()
    flame, cap = build_gate()
    build_flags(cap)
    build_east()
    build_floor_things()
    build_plants()
    build_mist()
    MATS = K.materials()
    MATS["puddle"] = K.mat_puddle()
    if MIST_VALUE != 1.0:
        MATS["rock"] = K.mat_limestone("rock", mist=K.col("mist") * MIST_VALUE)      # rock fades to the Mist as this room draws it
    weather.age(MATS)
    K.build(MBS, MATS)
    K.sunlight(S, lift=SUN_LIFT)
    if ARGS["cloud"] > 0:
        # one cloud's shadow over the gate and the cliff above it (the lamp then shows, and the light is left on the wheel,
        # the jetty and Old Pell); a lighter one over the east cliff and the store
        K.cloud_shadow([(560.0, 880.0, 700.0, 380.0, 460.0, 0.62 * ARGS["cloud"]), (1750.0, -500.0, 300.0, 500.0, 800.0, 0.4 * ARGS["cloud"])], sun=SUN_DIR)
    if LAMPS:
        S.point("GateLamp", tuple(np.asarray(flame, float) + np.array([0.0, -95.0, -24.0])), colour=(1.0, 0.6, 0.28), power=LAMP)
    # the gate's lamp is the one lamp: its light layer's spot, its reach on the ground, and the ground spot that gives the
    # layer its depth. The gate is a FRONT PIECE (a walker goes in under its arch), cut into slices each at its own depth,
    # and its lit parts stand 800 to 1,100 up: as near the camera as floor far south of it. The light's layer must lie
    # nearer than those slices or they cover it, so its spot is a floor spot south of the winch
    lights = {"gate": {"at": [float(v) for v in flame], "reach": [300.0, 520.0], "foot": [GATE[0], -660.0]}}
    (S.room.out / "lights.json").write_text(json.dumps(lights, indent=1), encoding="utf-8")
    S.sc.cycles.transparent_max_bounces = 32                  # the tower of vapour is lumps behind lumps (kit.mist_tower)
    S.render()


main()

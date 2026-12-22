"""HG_BELLLOFT (31703): the art pass for the Bell Loft (M4), the first INTERIOR and the first room that looks OUT.

    py studies/aerie-campaign/artpass/art.py render --room bellloft                          (the lamps on)
    py studies/aerie-campaign/artpass/art.py render --room bellloft --tag unlit -- --lamps 0   (the lamps out: the plate)

Run by Blender through art.py. It builds the room on the blockout's Stage: the same camera, the same plan
(blockout/plans/bellloft.py: the floor at 330, the well under the bell, the stair, the arches, the front pieces), so
the walkmesh, the doors and every marker stay where they are and only the picture changes. Writes
out/bellloft/render_<tag>.npz and out/bellloft/lights.json; ``art.py finish --room bellloft --unlit unlit`` paints the
plate from the lamps-out render and cuts the candle's and the stair lamp's light into two additive layers.

Read first: brief/bellloft.md (the ranked list) and ARTPASS.md (*Found on the Bell Loft*). What the brief ranks, and where it is:
  1. THE VIEW (build_view): the picture is all below the horizon (the horizon is 75 rows above its top), so the arches
     show the Mist from 31,000 out and what stands in it. THE FOLLOW-UP'S VIEW. The game's window is 224 rows centred
     on the walker's feet raised 324 (ARTPASS.md, *The game's window*): it never shows canvas rows 0 to 23, and from the
     telescope's zone its top is row 38 to 47. The first pass drew the tower in rows 28 to 46 and the game cut it. Now
     everything stands nearer and lower: three steps of the Gale Walk's cliffs going away up to the right
     (kit.far_crags: a broken outline, gullied walls, an uneven top; 26,000 to 35,500 from the camera), each paler and
     nearer the Mist's colour than the one in front; the Spur last in the right-hand arch (far_crags again,
     its top level where the tower stands; since the second polish pass as dark as the second step, so the tower
     stands on rock and does not float), 35,300 to 39,600 out, with the Signal Tower on its near tip, 36,300 from
     the camera (kit.far_signal_tower: canvas rows 63 to 85; the mirror turned back at the monastery; one red pennant,
     THE ONLY RED IN THE PICTURE); two ghosts of crags beyond, in the middle arch. The Mist is kit.far_mist: a level
     floor with broad swells painted on it, fainter and paler with distance; no puffs (the stronger pass shades each
     swell as a roll, ``relief``: a pale front over a lavender trough). No sky and so no cumulus: none
     can be seen from this camera. ``--smoke 0.8`` draws a thread of smoke behind the tower: it does not read at game
     size and is off.
     MIST_VALUE scales the Mist, the rock's fade and the smoke together: measure after any change
     (``art.py mist --room bellloft --below -7700``). It is 0.31 (0.29 before the stronger pass) where an outdoor room's is near 1: here the view is
     the brightest fifteenth of the picture and the grade's value match gives a picture's brightest tenth 66 and up
     (ARTPASS.md, *The value match and a bright view*). It was 0.38 in the first pass: the follow-up's Mist has no
     dark lees and the room has no sun patches to outrank it, and 0.38 came out at median hex cecbe5. The final
     measured median hex c2bed5, lightest twentieth hex e0ddf3 (the stronger pass's: c0bcd3, dcd7ec), graded with ``--soften 0.5 --value-pos
     0.5,0.5,0.5,0.5,0.5,0,0.1`` and the Cloister's other options.
     THE PENNANT is ALX_RED 0.68 of the way to its own grey at ``--red`` 0.51 (``--grey 0.68``): this room's grade
     scales saturation hard, and ALX_RED itself (``--grey 0 --red 0.38``, the follow-up's plate) came out at the
     gamut's edge (median hex a10406, where the palette's red is hex b3262a). The polish pass's lamps-out final has it.
  2. THE GREAT BELL (build_bell): kit.great_bell at the plan's size (600 across the mouth, not STYLE.md's 900: at 900 it
     would hang over walkable floor at head height and cover half the middle arch), silenced: the clapper drawn to
     the camera's side and bound in blue, tied to a ring on the lip, the strip's two ends hanging into the well.
  3. the telescope, its stool, the tally scratched under the right arch's sill (build_corner; kit.hand_tally: eighteen
     days in two wandering lines, each group of five 6 game pixels wide so that its cross stroke reads at game size)
  4. the ledger open on the desk, the filled ones under it, the pen, the candle (build_corner; the desk is front piece 13)
  5. the scrap chimes on their pole inside the south-west arch (build_chimes; front piece 15)
  6. the stone: kit.arcade_wall (Burmecian ashlar, scalloped arch-heads, a raindrop on each keystone, sills with lichen)
  7. the boards (kit.board_floor: each board its own piece), the rain stain under the west arches, one rug, blue and saffron
  8. her bed (front piece 14), the grey cloak on its peg, the clay cup

THE SUN. The campaign's sun travels east-north-east (STYLE.md), so it cannot come in at the three back arches and lie
toward the viewer, as the brief asks: those arches look north. It comes in at the two WEST arches (lowered the 10
degrees a room may, to 41 degrees up). The first pass let it across the room: one beam lit the curb's top, the bound
clapper and a hand of the bell's lower flank, and it read as light coming OUT of the bell (the arch that threw it is
behind the bell, and the patch's outline was the bell's shadow). THE FOLLOW-UP STOPS IT AT THE WALL (build_shell,
``--sunstop``): outside each west arch, 900 up-sun, stands a screen that only the light sees, cut to the rays that
would pass the wall's inner face. The sun stands on each west arch's own sill and north reveal, to within some 22 of
their inner edges, and nowhere inside the room: no patch on the boards, the curb or the bell. Under the back arches
the sky lays soft pools.

THE LIGHT is the sun, the sky at each of the six arches (kit.arch_light: nothing else lights the room; the walls are
shells with real reveals, the lid and the sawn-away front wall are there for the light only) and a weak cool fill
where the front wall is missing. With ``--lamps 1`` the candle and the stair lamp are lit.

Other options, for tests: ``--mist <value>`` another MIST_VALUE, ``--view 0`` the room without the far view, ``--sky``
and ``--fill`` scale the arches' sky light and the three fills, ``--sunstop 0`` the first pass's sun, ``--red`` the
pennant's strength and ``--grey`` how far it is mixed to its own grey, ``--smoke`` the thread behind the tower,
``--spurfar`` and ``--spurair`` the Spur's ``far`` and ``air`` (the follow-up's 0.78 and 0.3: a pale smudge under the tower).

THE FINALS. The first pass: the lamps-on render, and the lamps-out one twice (the second with a dark sheet behind the
shaft's courses, where the camera saw the sky through a joint, the rug 4 higher and the candle's reach drawn in to
330). THE FOLLOW-UP rendered both again from this one scene: the tally lies inside the candle's layer, so the first
pair's layer carried the candle's light on the old scratches. The plate, the two light layers and the front pieces
are all from this pair; ``art.py seams`` counts 0 on both. THE STRONGER PASS rendered the pair again (the candle, the
east arch's sky and the telescope are inside the candle's layer): the Mist's swells, the cliffs' faces, the telescope
aimed at the tower's mirror, the candle 260 (was 150), the west arches' sky 1.8 times and the fills 0.75, so the bell is lit
from the west. Seams 0 on both; the piece index is the old pair's on every pixel.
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

ARGS = {"lamps": 1.0, "view": 1.0, "mist": 0.0, "sky": 1.0, "fill": 0.75, "red": 0.51, "grey": 0.68, "smoke": 0.0, "sunstop": 1.0, "spurfar": 0.5, "spurair": 1.0,
        # the stronger pass: the Mist's swells shaded as rolls (``relief``, ``ridge``, ``crease``, ``mtop``, ``faint``, ``pale``, ``cellx``,
        # ``celln``, ``band``: kit.far_mist's), the cliffs' beds, gullies and east walls darker (``beds``, ``shade``) and the near steps
        # less gone to the air (``near``); the candle brighter and the east arch's sky weaker beside it; the west arches' sky stronger
        # and the fills weaker, so the bell is lit from the west and shaded east; ``sunin`` 1 lets the sun in at the south-west arch
        # again (tested and left out: it lit the curb, the well's far inside and the bell's lip, light from the well)
        "relief": 0.7, "ridge": 0.6, "crease": 1.5, "mtop": 0.9, "faint": 0.6, "pale": 0.35, "cellx": 1900.0, "celln": 2300.0, "band": 1.5,
        "beds": 0.45, "shade": 0.8, "near": 0.12, "candle": 260.0, "section": 0.3, "cut": 0.2, "east": 0.6, "west": 1.8, "sunin": 0.0, "suntop": 0.0}
_argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for _i in range(0, len(_argv) - 1, 2):
    if _argv[_i].lstrip("-") in ARGS:
        ARGS[_argv[_i].lstrip("-")] = float(_argv[_i + 1])
LAMPS = ARGS["lamps"] > 0

S = BB.Stage("bellloft")
PLN = S.room.plan()                 # the plan module: the shared shapes
PIECE = {name: pid for pid, (name, _foot) in S.plan.pieces.items()}
F = PLN.FLOOR_H
FRONT, BACK, WEST, EAST, T = PLN.FRONT, PLN.BACK, PLN.WEST, PLN.EAST, PLN.WALL_T
SILL, CROWN = F + PLN.SILL, F + PLN.CROWN
BX, BN = PLN.BELL
WALL_TOP = 2300.0                   # the walls run off the top of the picture; the lid (light only) lies on them
SAWN = FRONT - 1.0                  # the plane the front wall is sawn at
EYE, EYE_UP = (0.0, -4008.7), 2043.2
MIST, SWELL = -8400.0, 340.0        # the Mist: the Cloister's court is some 4,400 below the loft and the Mist 4,000 below that
MIST_VALUE = ARGS["mist"] or 0.31   # its colour, scaled so that this room's grade lands it on the palette's (measured: 0.38 in the
#                                     first pass; the follow-up took the sun off the curb and the bell, so less of the room outranks the Mist)
SUN_LIFT = -10.0                    # the sun 10 degrees lower (all a room may): the patches reach a third further in
BEAM = F + PLN.BEAM_H               # the tie beam's underside
(SAX, _SAN), (SBX, _SBN) = PLN.STAIR                    # the stair's head (at the floor) and foot (at 0), along x
STAIR_N, STAIR_HW = (SAWN + 1.0 + PLN.WELL[3]) / 2, (PLN.WELL[3] - SAWN - 1.0) / 2     # drawn from the sawn plane to the well's back wall
STEPS, LOW_X, LOW_STEPS = 5, -1160.0, 3                 # the flight's treads; it goes on down west to LOW_X in three more
MONK_TOP = 60.0                     # the monks' base ends here; the Burmecians' tower stands on it
TELESCOPE = PLN.TELESCOPE
SPUR_TOWER = (4610.0, 32000.0)      # the Signal Tower, on the Spur's near tip: 36,000 from the camera (the follow-up)
SPUR_TOP = -6700.0
TELESCOPE_AIM = (SPUR_TOWER[0], SPUR_TOWER[1], SPUR_TOP + 1070.0)   # at the tower's mirror (the stronger pass: until then it
#                                              pointed at the first pass's tower, 3.4 degrees above this one)
MBS = {}
_el = math.atan2(-K.SUN[2], math.hypot(K.SUN[0], K.SUN[1])) + math.radians(SUN_LIFT)
SUN_DIR = (float(K.WIND[0] * math.cos(_el)), float(K.WIND[1] * math.cos(_el)), -math.sin(_el))     # the way this room's sunlight travels


def mb(mat, piece=0):
    return MBS.setdefault((mat, piece), B.MB())


def none(_mat, _piece=0):
    """A batch nobody builds: what is drawn into it takes its share of the random stream and is not in the picture."""
    return B.MB()


def stair_h(x):
    """The stair's ramp at x (the walkmesh's), carried on down past its foot."""
    return F * (x - SBX) / (SAX - SBX)


def tread_top(x):
    """The top of the tread under x (kit.stair: a tread's top is the ramp's height at its middle); the floor from x = 0."""
    if x >= 0.0:
        return F
    if x >= SBX:
        run = (SAX - SBX) / STEPS
        return F * (min(int((x - SBX) / run), STEPS - 1) + 0.5) / STEPS
    run, h0 = (SBX - LOW_X) / LOW_STEPS, stair_h(LOW_X)
    return h0 - h0 * (min(max(int((x - LOW_X) / run), 0), LOW_STEPS - 1) + 0.5) / LOW_STEPS


# --------------------------------------------------------------------------- the boards
def floor_tone(X, N):
    """What multiplies the boards' colour: the rain's dark stain inside the west arches and under the back sills, the
    ways she walks worn pale, grime along the walls' feet."""
    n1 = B.fbm(X / 170.0 + 3, N / 170.0 + 5, 3, 11)

    def stain(nc, hw, reach):
        return sm(np.clip(1.3 - np.hypot((X - WEST) / reach, (N - nc) / hw) + 0.6 * (n1 - 0.5), 0, 1))
    wet = np.maximum(0.46 * stain(-1160.0, 240.0, 330.0), 0.3 * stain(-360.0, 230.0, 250.0))
    wet = np.maximum(wet, 0.26 * sm(np.clip(1.0 - (EAST - X) / 190.0 + 0.5 * (n1 - 0.5), 0, 1)) * sm(np.clip(1.4 - np.abs(N + 360.0) / 200.0, 0, 1)))
    for cx in (-560.0, 0.0, 560.0):
        wet = np.maximum(wet, 0.2 * sm(np.clip(1.0 - (BACK - N) / 130.0 + 0.5 * (n1 - 0.5), 0, 1)) * sm(np.clip(1.3 - np.abs(X - cx) / 210.0, 0, 1)))
    worn = np.zeros(np.shape(X))
    for (x, n, r) in ((400.0, -20.0, 130.0), (690.0, -130.0, 110.0), (610.0, -660.0, 100.0), (-470.0, -1050.0, 110.0)):
        worn = np.maximum(worn, sm(np.clip(1.25 - np.hypot(X - x, N - n) / r, 0, 1)))
    way = np.minimum(K.path_dist(X, N, [(200.0, -1700.0), (160.0, -1150.0), (380.0, -380.0), (400.0, -60.0)]),
                     K.path_dist(X, N, [(380.0, -380.0), (640.0, -200.0)]))
    worn = np.maximum(worn, 0.6 * sm(np.clip(1.2 - way / 105.0 + 0.5 * (n1 - 0.5), 0, 1)))
    edge = np.minimum(np.minimum(X - WEST, EAST - X), BACK - N)
    grime = 0.1 * sm(np.clip(1.0 - edge / 70.0, 0, 1))
    t = (1.0 - wet - grime) * (1.0 + 0.15 * worn * (1.0 - wet * 2.0).clip(0, 1))
    return t[..., None] * (1.0 - wet[..., None] * np.array([0.16, 0.06, 0.0]))


def build_floor():
    rng = np.random.default_rng(317031)
    th = np.linspace(0, 2 * math.pi, 49)[:-1]
    hole = np.stack([BX + 286.0 * np.cos(th), BN + 286.0 * np.sin(th)], -1)
    kw = dict(along=(0.0, 1.0), board=95.0, run=(620.0, 1400.0), tone=floor_tone)
    # east of the stair well, from the sawn front to the back wall; and north of the well, round the opening under the bell
    joints = K.board_floor(mb, rng, [(0.0, FRONT), (EAST + 12, FRONT), (EAST + 12, BACK + 12), (0.0, BACK + 12)], F, **kw)
    K.board_floor(mb, rng, [(WEST - 12, PLN.WELL[3]), (0.0, PLN.WELL[3]), (0.0, BACK + 12), (WEST - 12, BACK + 12)], F, holes=[hole], **kw)
    # the trimmer at the stair's head: the well's east edge, down to the top tread
    A.box(mb("wood"), (-3.0, (FRONT + PLN.WELL[3]) / 2, F - 18.0), (12.0, PLN.WELL[3] - FRONT, 44.0), pick(rng, K.GREY_BOARDS, 1, 0.04)[0] * 0.92)
    return joints


# --------------------------------------------------------------------------- the walls: Burmecian ashlar, open in arches
def build_walls():
    rng = np.random.default_rng(317032)
    kw = dict(thick=T, age="bur", course=(96.0, 126.0), block=(170.0, 330.0))
    back = K.arcade_wall(mb, rng, (WEST - T, BACK), (EAST + T, BACK), F - 8.0, WALL_TOP, [(c - (WEST - T), w) for c, w in PLN.ARCHES_BACK],
                         SILL, CROWN, lichen=0.7, **kw)
    west = K.arcade_wall(mb, rng, (WEST, FRONT), (WEST, BACK + 2.0), F - 8.0, WALL_TOP, [(c - FRONT, w) for c, w in PLN.ARCHES_WEST],
                         SILL, CROWN, lichen=0.9, lobe=0.0, **kw)
    east = K.arcade_wall(mb, rng, (EAST, BACK + 2.0), (EAST, FRONT), F - 8.0, WALL_TOP, [(BACK + 2.0 - c, w) for c, w in PLN.ARCHES_EAST],
                         SILL, CROWN, lichen=0.5, lobe=0.0, **kw)
    # (the scale pass: THE SIDE WALLS' ARCHES HAVE PLAIN HEADS. The scallop hangs 20 into the opening; the back arches show it
    # face on, but the side walls are seen edge on, and there the hanging lobes cut the sunlit reveal behind them into a
    # torn, toothed edge. And the sills' rolled edges are closed with a flat stone disc: ``arcade_wall`` caps the roll with a
    # smooth-shaded fan, which came out black from this camera, an open pipe at each sill's near end)
    for fr in west + east:
        for sg in (-1.0, 1.0):
            e = np.asarray(fr["c"], float) + np.asarray(fr["right"], float) * sg * (fr["w"] + 35.8) + np.asarray(fr["out"], float) * 26.0 - UP * 46.0 * 0.42
            th = np.linspace(0.0, 2 * math.pi, 13)[:-1]
            V = e + np.asarray(fr["out"], float) * (20.6 * np.cos(th))[:, None] + UP * (20.6 * np.sin(th))[:, None]
            mb("dressed").add(V, hexc(K.BUR_STONE[0]) * 0.98, tris=[(0, q, q + 1) for q in range(1, 11)], smooth=False)
    # the roof's tie beam over the bell, wall to wall, on a stone corbel at each end
    oak = hexc("#5c5148")
    K.timber(mb("wood"), [(WEST - 20.0, BN, BEAM + 95.0), (EAST + 20.0, BN, BEAM + 95.0)], 170.0, 190.0, oak * rng.uniform(0.9, 1.05), rng=rng)
    for sx in (-1, 1):
        A.box(mb("dressed"), (sx * (EAST - 34.0), BN, BEAM - 44.0), (68.0, 230.0, 88.0), pick(rng, K.BUR_STONE, 1, 0.04)[0])
    # the tally: the days she has counted, scratched in the stone under the right-hand arch's sill, by the telescope
    # (the follow-up: the first, fifteen equal clusters in a grid, read as a lattice; now a few large uneven ones, by a hand)
    K.hand_tally(mb, np.random.default_rng(3170322), (450.0, BACK - 8.0, SILL - 44.0), np.array([1.0, 0.0, 0.0]), UP, np.array([0.0, -1.0, 0.0]),
                 rows=((5, 5), (5, 3)), size=(100.0, 84.0), gap=30.0, lead=30.0, stroke=3.6, colour="#dfe3e4")
    return back, west, east


# --------------------------------------------------------------------------- the well under the bell, the bell
def build_bell():
    rng = np.random.default_rng(317033)
    p = PIECE["bell"]
    # the shaft: courses of the same stone going down into the dark
    for k in range(6):
        z1 = F - 12.0 - k * 104.0
        f = 0.92 - 0.14 * k                                   # darker course by course
        deep = ["#%02x%02x%02x" % tuple(int(int(c_[i:i + 2], 16) * f) for i in (1, 3, 5)) for c_ in K.BUR_STONE]
        A.stone_ring(B, mb, rng, (BX, BN, 0.0), 270.0, 330.0, z1 - 104.0, z1, n=13, colours=deep, mat="dressed", gap=5.0, bevel=3.0,
                     jitter=(1.5, 0.004), a0=0.24 * k)
    # the dark behind the courses' joints (a joint is a real gap 5 wide: between the hanging ends of the blue strip the
    # camera looked down the shaft, out through one and at the sky: 65 render pixels with no surface)
    B.lathe(mb("dark"), [(331.0, F - 645.0), (331.0, F - 11.0)], (BX, BN, 0.0), hexc("#15161c"), segs=40)
    th = np.linspace(0, 2 * math.pi, 33)[:-1]
    disc = np.vstack([np.stack([BX + 332.0 * np.cos(th), BN + 332.0 * np.sin(th), np.full(32, F - 640.0)], -1), [[BX, BN, F - 640.0]]])
    mb("dark").add(disc, hexc("#0c0d12"), tris=[(k, (k + 1) % 32, 32) for k in range(32)])
    # the curb round the opening, and the kerb from it to the west wall with the old bell rope coiled on it
    A.stone_ring(B, mb, rng, (BX, BN, 0.0), 262.0, 346.0, F - 10.0, F + 90.0, n=14, colours=K.BUR_STONE, piece=p, mat="dressed", gap=6.0, bevel=10.0,
                 jitter=(3.0, 0.01))
    for (n0, n1) in ((BN - 205.0, BN - 12.0), (BN + 12.0, BN + 205.0)):
        A.box(mb("dressed", p), ((WEST - 12.0 + BX - 230.0) / 2, (n0 + n1) / 2, F + 33.0), (BX - 230.0 - WEST + 12.0, n1 - n0 - 5.0, 70.0),
              pick(rng, K.BUR_STONE, 1, 0.04)[0] * 0.97)
    K.rope_coil(mb, np.random.default_rng(3170331), (WEST + 62.0, BN - 150.0, F + 68.0), r=50.0, rope=6.5, turns=4, layers=3, piece=p)
    G = K.great_bell(mb, rng, (BX, BN, F + PLN.BELL_LIP), mouth=2 * PLN.BELL_R, height=PLN.BELL_TOP - PLN.BELL_LIP, tie=-70.0,
                     tails=(540.0, 450.0), hang_to=BEAM, piece=p)
    return G


# --------------------------------------------------------------------------- the tower stair, its well, the rail
def build_stair():
    rng = np.random.default_rng(317034)
    K.stair(mb, rng, (SBX, STAIR_N), (SAX, STAIR_N), 0.0, F, STAIR_HW, steps=STEPS, base=-440.0, cheek=None, age="monk")
    K.stair(mb, rng, (LOW_X, STAIR_N), (SBX, STAIR_N), stair_h(LOW_X), 0.0, STAIR_HW, steps=LOW_STEPS, base=-440.0, cheek=None, age="monk")
    # the well's back wall, under the floor's edge: the monks' stone below, the Burmecians' above
    wn = PLN.WELL[3]
    K.masonry(mb, rng, (LOW_X - 10.0, wn), (0.0, wn), -440.0, MONK_TOP, age="monk", lichen=0.2)
    K.masonry(mb, rng, (LOW_X - 10.0, wn), (0.0, wn), MONK_TOP, F - 9.0, age="bur", course=(84.0, 100.0), block=(170.0, 330.0), proud=5.0, bevel=4.0,
              lichen=0.0)
    # the lamp on the stair: a Burmecian lamp in a niche in that wall (its flame in a stream of its own)
    flame = K.lamp_niche(mb, np.random.default_rng(3170341), (-610.0, wn, 148.0), (0.0, -1.0), w=104.0, h=132.0, lit=LAMPS)
    # the rail along the well's back edge (front piece 11): a sole plate on the floor's edge, pegged posts, a newel. Its top
    # is 345 over the floor (the scale pass: it was 284, a person's thigh, over a drop of 330)
    p = PIECE["rail"]
    A.box(mb("wood", p), ((WEST + 0.0) / 2, wn + 13.0, F + 11.0), (0.0 - WEST + 8.0, 30.0, 24.0), pick(rng, K.POLE, 1, 0.05)[0] * 0.8)
    K.pegged_rail(mb, rng, (WEST + 26.0, wn + 13.0), (-30.0, wn + 13.0), F + 22.0, height=323.0, spacing=150.0, rails=(0.48,), piece=p)
    return flame


# --------------------------------------------------------------------------- the section at the sawn front (piece 10)
def build_section(joints):
    rng = np.random.default_rng(317035)
    p = PIECE["front"]
    run, lrun = (SAX - SBX) / STEPS, (SBX - LOW_X) / LOW_STEPS
    cuts = [LOW_X + j * lrun for j in range(1, LOW_STEPS + 1)] + [SBX + i * run for i in range(1, STEPS)]
    brk = [x - (LOW_X - 10.0) for x in cuts if x < -1.0]

    def top(s):
        return tread_top(LOW_X - 10.0 + s)
    a, b0, b1 = (LOW_X - 10.0, SAWN), (0.0, SAWN), (-LOW_X + 10.0, SAWN)
    K.sawn_face(none, rng, a, b0, -440.0, MONK_TOP, top=top, breaks=brk, age="monk", shade=0.56, piece=p)
    K.sawn_face(none, rng, a, b0, MONK_TOP, F, top=top, breaks=brk, age="monk", course=(84.0, 100.0), shade=0.5, piece=p)
    K.sawn_face(none, rng, b0, b1, -440.0, MONK_TOP, age="monk", shade=0.56, piece=p)
    K.sawn_face(none, rng, b0, b1, MONK_TOP, F - 94.0, age="monk", course=(84.0, 100.0), shade=0.5, piece=p)
    # ONE FACE FROM SIDE TO SIDE (the scale pass). It was built in two halves that met at x = 0, the stair's head, each with
    # course lines, stones and tones of its own (the four calls above, drawn into nothing now): a hard upright line down
    # the middle of the picture where every course stopped and changed. The courses run through now
    r1 = np.random.default_rng(3170351)
    # (the seventh pass) WHAT THE ROOM IS CUT FROM IS DARK, as in the original rooms: lit by the sky's blue it was a violet
    # wall over a third of the picture, and the brightest thing under the floor. ``--cut 1`` gives it back
    cut = ARGS["cut"]

    def top1(s_):
        return min(top(s_), F) if LOW_X - 10.0 + s_ < 0.0 else F - 94.0
    K.sawn_face(mb, r1, a, b1, -440.0, MONK_TOP, top=lambda s_: min(top1(s_), MONK_TOP), breaks=brk + [-LOW_X + 10.0], age="monk", shade=0.56 * cut, piece=p)
    K.sawn_face(mb, r1, a, b1, MONK_TOP, F, top=top1, breaks=brk + [-LOW_X + 10.0], age="monk", course=(84.0, 100.0), shade=0.53 * cut, piece=p)
    # the floor in section: the boards' ends on a wall plate
    A.box(mb("wood", p), ((0.0 + b1[0]) / 2, SAWN + 11.0, F - 59.5), (b1[0], 24.0, 71.0), hexc("#6d6258") * rng.uniform(0.95, 1.05) * (0.3 + 0.7 * cut))
    ends = ["#a9a092", "#9f9688", "#b2a99b", "#978e81"]
    js = list(joints) + [b1[0]]
    for xa, xb in zip(js[:-1], js[1:]):
        if xb - xa > 6.0:
            A.box(mb("wood", p), ((xa + xb) / 2, SAWN + 11.0, F - 12.5), (xb - xa - 4.0, 24.0, 23.0), pick(rng, ends, 1, 0.05)[0])


# --------------------------------------------------------------------------- Ondine's corner
def build_corner():
    rng = np.random.default_rng(317036)
    pd, pb = PIECE["desk"], PIECE["bed"]
    x0, x1, n0, n1 = PLN.TABLE
    top = K.plank_desk(mb, rng, (x0 + 8.0, n0 + 8.0, min(x1, EAST) - 6.0, n1 - 8.0), F, height=300.0, piece=pd)
    K.open_ledger(mb, rng, (772.0, -655.0, top), size=(226.0, 150.0), yaw=-math.pi / 2, piece=pd)
    K.book_stack(mb, rng, (780.0, -515.0, top), 3, yaw=0.2, piece=pd)                    # filled ledgers, at the desk's end
    K.book_stack(mb, rng, (790.0, -600.0, F), 5, size=(150.0, 108.0, 34.0), yaw=1.45, piece=pd)   # and the pile under it
    K.book_stack(mb, rng, (775.0, -745.0, F), 3, size=(150.0, 108.0, 34.0), yaw=1.7, piece=pd)
    B.lathe(mb("clay", pd), [(13.0, 0.0), (17.0, 8.0), (18.0, 30.0), (12.0, 36.0), (9.0, 36.0)], (828.0, -742.0, top), hexc("#3b3f4a"), segs=10)   # the ink
    B.tube(mb("cloth", pd), [(818.0, -700.0, top + 3.0), (842.0, -662.0, top + 9.0)], [1.4, 3.2], hexc("#d9d2be"), sides=5)                  # the pen
    B.lathe(mb("clay", pd), [(15.0, 0.0), (20.0, 6.0), (23.0, 40.0), (25.0, 48.0), (21.0, 48.0), (18.0, 8.0)], (733.0, -545.0, top), pick(rng, K.CLAY, 1, 0.04)[0], segs=12)   # the cup
    flame = A.candle(B, mb, np.random.default_rng(3170361), (752.0, -812.0, top), h=84.0, r=11.0, lit=LAMPS, piece=pd)
    # 550 long (the scale pass; it was 480, and she is 530 tall): its foot toward the front wall, which the saw took, 34 off it
    K.plank_bed(mb, rng, (PLN.COT[0] + 10.0, FRONT + 34.0, min(PLN.COT[1], EAST) - 8.0, PLN.COT[3] + 34.0), F, height=200.0, piece=pb)
    # the rug: one, Burmecian, blue and saffron (the blockout's two were brick red)
    K.rug(mb, np.random.default_rng(3170362), (250.0, -1250.0), (560.0, 380.0), yaw=0.05, z=F + 4.0)   # (at F two cupped boards came through it)
    # the telescope in the right-hand arch, pointed at the Spur's tower; its stool; her cloak on a peg between the arches
    # (its yoke 410 up, was 490: the eyepiece was 511 over the floor and a person's eye is at 400; now it is at 431)
    aim = np.array(TELESCOPE_AIM) - np.array([TELESCOPE[0], TELESCOPE[1], F + 410.0])
    K.telescope(mb, np.random.default_rng(3170363), (TELESCOPE[0], TELESCOPE[1], F), aim, head=410.0, length=440.0)
    K.stool(mb, rng, (772.0, 78.0, F))
    K.cloak_on_peg(mb, np.random.default_rng(3170364), (280.0, BACK, F + 690.0), (0.0, -1.0), length=370.0, width=138.0,
                   colours=["#a4a7ad", "#9a9da3", "#aeb1b7"])
    return flame


def build_chimes():
    rng = np.random.default_rng(317037)
    p = PIECE["chimes"]
    a, b = np.array([WEST + 54.0, -1262.0, F + 1010.0]), np.array([WEST + 54.0, -992.0, F + 1010.0])
    for q in (a, b):                                         # the pole's two brackets from the wall
        K.timber(mb("wood", p), [q + np.array([-56.0, 0.0, 0.0]), q + np.array([6.0, 0.0, 0.0])], 22.0, 26.0, pick(rng, K.POLE, 1, 0.05)[0] * 0.8, rng=rng)
    K.scrap_chimes(mb, rng, a, b, count=7, drop=(100.0, 240.0), size=(60.0, 104.0), sway=9.0, piece=p)


# --------------------------------------------------------------------------- THE VIEW
# Sight lines through a back arch leave the camera between 0.317 down per unit out (the outer sill's edge) and 0.135 (the
# inner crown's): a thing D out is seen only between 2043 - 0.317 D and 2043 - 0.135 D up, and the further it is the
# higher it stands in the arch. The middle arch shows what lies within 0.045 D of north, the right-hand one from 0.087 D
# to 0.170 D east of it.
# THE GAME'S WINDOW (the follow-up): it shows 224 rows whose top is about 155 above the walker's feet, so never rows 0 to
# 21, and from the telescope's zone its top is row 38 to 48. Everything the view must show stands below row 60: the
# tower 36,000 from the camera (rows 64 to 85), and the steps of cliff NEARER than it, each lower in the arch and each
# darker and bluer than the one behind it (``far`` rises and ``air`` falls step by step; the Spur is the palest).
# Each step: (outline, top, far, air, far_crags' other arguments). The Mist's surface is seen from 31,300 out: the two
# nearest steps' feet are under the sill.
COOL = (0.76, 0.8, 0.95)                # far rock in the sun: cooler than the limestone near to, so blue stays its largest channel
CRAGS = [
    ([(-5200.0, 26200.0), (-5600.0, 23800.0), (-4300.0, 22300.0), (-2600.0, 21800.0), (-1300.0, 21900.0), (-450.0, 22400.0), (-150.0, 23200.0),
      (-400.0, 24200.0), (-1300.0, 25100.0), (-3000.0, 25900.0)], -5300.0, 0.60, 1.00, dict(rough=0.14, drop=0.55, lean=(0.4, 0.0), step=100.0, tone=tuple(0.85 * t_ for t_ in COOL))),
    ([(900.0, 29200.0), (-200.0, 29300.0), (-900.0, 28500.0), (-1100.0, 27300.0), (-700.0, 26300.0), (100.0, 25800.0), (800.0, 26100.0),
      (1100.0, 27000.0), (1200.0, 28200.0)], -5750.0, 0.64, 1.00, dict(rough=0.2, drop=0.55, lean=(-0.2, 0.1))),
    ([(2300.0, 31500.0), (1300.0, 31400.0), (500.0, 30700.0), (200.0, 29700.0), (400.0, 28900.0), (1100.0, 28500.0), (1900.0, 28700.0),
      (2400.0, 29500.0), (2500.0, 30600.0)], -6150.0, 0.76, 0.55, dict(rough=0.2, drop=0.5, lean=(0.25, 0.0))),
]
SPUR = [(5600.0, 35600.0), (4900.0, 35300.0), (4250.0, 34300.0), (3950.0, 33200.0), (3900.0, 32300.0), (4050.0, 31600.0), (4450.0, 31250.0),
        (4900.0, 31300.0), (5250.0, 31800.0), (5450.0, 32700.0), (5800.0, 33800.0), (6150.0, 34900.0)]
SPUR_AIR = (ARGS["spurfar"], ARGS["spurair"])   # the Spur's ``far`` and ``air``: the second polish pass's 0.5 and 1.0 (the
#                                                 follow-up's 0.78 and 0.3 left a pale smudge under the tower: it floated)
# two ghosts beyond, in the middle arch: (centre, half sizes, top, far, air)
GHOSTS = [((-350.0, 38500.0), (520.0, 800.0), -6450.0, 0.9, 0.15), ((850.0, 43200.0), (480.0, 900.0), -6700.0, 0.92, 0.1)]

# the pennant's colour: ALX_RED, ``--grey`` of the way to its own grey (0 = ALX_RED itself; the plate has 0.68)
_RED = B.hexc(K.ALX_RED)
PENNANT = _RED + (float(_RED @ np.array([0.2126, 0.7152, 0.0722])) - _RED) * ARGS["grey"]


def build_view():
    rng = np.random.default_rng(317038)
    V = MIST_VALUE
    feet = []
    for i, (outline, top, far, air, kw) in enumerate(CRAGS):
        c = K.far_crags(mb, np.random.default_rng(3170393 + i), outline, MIST, top, far=far - ARGS["near"] * (1.0 - i / 3.0), air=air, swell=SWELL,
                        over=0.3 * (top - MIST), value=V, beds=ARGS["beds"], shade=ARGS["shade"], **{"tone": COOL, **kw})
        feet.extend(c["feet"])
    c = K.far_crags(mb, np.random.default_rng(3170397), SPUR, MIST, SPUR_TOP, far=SPUR_AIR[0], air=SPUR_AIR[1], swell=SWELL, over=350.0,
                    rough=0.12, drop=0.35, lean=(0.1, 0.3), flat=[(SPUR_TOWER[0], SPUR_TOWER[1], 520.0)], tone=COOL, value=V,
                    beds=ARGS["beds"], shade=ARGS["shade"])
    feet.extend(c["feet"])
    for j, ((x, n), (hx_, hn_), top, far, air) in enumerate(GHOSTS):
        ring = [(x + hx_ * math.cos(t_), n + hn_ * math.sin(t_)) for t_ in np.linspace(0, 2 * math.pi, 9)[:-1]]
        c = K.far_crags(mb, np.random.default_rng(3170387 + j), ring, MIST, top, far=far, air=air, swell=SWELL, over=450.0, rough=0.25, drop=0.5,
                        wall=(150.0, 360.0), tone=COOL, value=V)
        feet.extend(c["feet"])
    # the Signal Tower on the Spur's near tip, its highest ground: the mirror turned back at the monastery, the one red
    # pennant in the palette's red (``red`` 1 came out of the grade pure red)
    at = np.array([SPUR_TOWER[0], SPUR_TOWER[1], SPUR_TOP])
    back = K.unit(np.array([EYE[0] - at[0], EYE[1] - at[1], 0.0]))
    tw = K.far_signal_tower(mb, np.random.default_rng(3170389), at, front=(-1.0, 0.0), aim=(back[0], back[1]), far=0.3, thick=1.7,
                            pennant=(440.0, 120.0), glint=42.0, red=ARGS["red"], glass="#8f9db8", cloth=PENNANT)
    if ARGS["smoke"] > 0:                                               # a thread from the camp behind the tower, a little darker than the Mist
        K.smoke(mb, np.random.default_rng(3170390), (SPUR_TOWER[0] + 620.0, SPUR_TOWER[1] + 1500.0, SPUR_TOP - 120.0), length=1300.0, size=46.0,
                rise=0.5, lumps=9, colour=K.col("mist") * V * ARGS["smoke"])
    K.far_mist(mb, rng, MIST, (-17000.0, 19000.0, 17000.0, 90000.0), eye=EYE, swell=SWELL, feet=feet, cell=(ARGS["cellx"], ARGS["celln"]), band=ARGS["band"], crease=ARGS["crease"],
               top=ARGS["mtop"], pale=ARGS["pale"], faint=ARGS["faint"], haze="#e0ddec", thin=(34000.0, 70000.0), far=(31000.0, 62000.0), value=V,
               relief=ARGS["relief"], ridge=ARGS["ridge"])
    return tw


# --------------------------------------------------------------------------- what the light alone sees
def build_shell():
    """The lid, the sawn-away front wall and an awning over the section: seen by the light, not by the camera. The sun
    travels north-east: without the front wall it would come in over the camera's shoulder."""
    sh = S.mb("vc", 0, camera=False)
    c = hexc("#3a3632")
    z1 = WALL_TOP + 2.0
    x0, x1 = WEST - T - 150.0, EAST + T + 150.0
    sh.add([(x0, FRONT - 10.0, z1), (x1, FRONT - 10.0, z1), (x1, BACK + T + 10.0, z1), (x0, BACK + T + 10.0, z1)], c, quads=[(0, 1, 2, 3)])
    n = FRONT - 0.5
    sh.add([(0.0, n, F), (x1, n, F), (x1, n, z1), (0.0, n, z1)], c, quads=[(0, 1, 2, 3)])
    run, lrun = (SAX - SBX) / STEPS, (SBX - LOW_X) / LOW_STEPS
    xs = [x0, LOW_X] + [LOW_X + j * lrun for j in range(1, LOW_STEPS + 1)] + [SBX + i * run for i in range(1, STEPS)] + [0.0]
    for xa, xb in zip(xs[:-1], xs[1:]):
        if xb - xa > 1.0:
            lo = tread_top(0.5 * (xa + xb)) if xa >= LOW_X else stair_h(LOW_X)
            sh.add([(xa, n, lo), (xb, n, lo), (xb, n, z1), (xa, n, z1)], c, quads=[(0, 1, 2, 3)])
    sh.add([(-2600.0, FRONT - 2700.0, F + 1.0), (1700.0, FRONT - 2700.0, F + 1.0), (1700.0, n, F + 1.0), (-2600.0, n, F + 1.0)], c, quads=[(0, 1, 2, 3)])
    # the stair goes on down under the west wall: that passage's end and its ceiling (the sun stood on the lowest treads)
    wn, xe = PLN.WELL[3], LOW_X - 12.0
    sh.add([(xe, n, -460.0), (xe, wn, -460.0), (xe, wn, F), (xe, n, F)], c, quads=[(0, 1, 2, 3)])
    sh.add([(xe, n, F - 8.0), (WEST, n, F - 8.0), (WEST, wn, F - 8.0), (xe, wn, F - 8.0)], c, quads=[(0, 1, 2, 3)])
    # THE SUN STOPS AT THE WEST WALL (the follow-up). Its two beams through the west arches met the bell: the lit curb,
    # the sliver of floor east of it, the spot on the bell's flank and the patch seen under its lip all had the bell's
    # shadow for an outline and read as light coming out of the bell. A screen for each arch, 900 up-sun of the wall's
    # outer face and seen by the light alone, takes exactly the rays that would pass INTO the room (across the wall's 300
    # they shift 163 north and fall 297, so: the opening's south 217 of its width, from 297 above the sill): the sun still
    # stands on each arch's sill and on its north reveal, and on nothing inside. 22 of margin: the sun's edge is 16 soft.
    if ARGS["sunstop"] > 0:
        sd = np.array(SUN_DIR)
        dn, dz, m, up_sun = T * sd[1] / sd[0], T * -sd[2] / sd[0], 22.0, 900.0
        for i, (cn, hw) in enumerate(PLN.ARCHES_WEST):
            na, nb, za, zb = cn - hw - 80.0, cn + hw - dn + m, SILL + dz - m, CROWN + 200.0
            if i == 0 and ARGS["sunin"] > 0:
                if ARGS["suntop"] <= 0:
                    continue
                za = F + ARGS["suntop"] + dz          # the south-west arch lets in only its rays from under ``suntop`` at the inner face
            q = [tuple(np.array([WEST - T, n_, z_]) - sd * up_sun) for n_, z_ in ((na, za), (nb, za), (nb, zb), (na, zb))]
            sh.add(q, c, quads=[(0, 1, 2, 3)])


def build_lights(flame_candle, flame_stair):
    K.sunlight(S, lift=SUN_LIFT)
    sky, fill = ARGS["sky"], ARGS["fill"]
    zc, hh = (SILL + CROWN) / 2, CROWN - SILL
    cool, warm = (0.88, 0.93, 1.0), (1.0, 0.95, 0.86)
    for i, (c, w) in enumerate(PLN.ARCHES_BACK):                      # the north sky, at the three back arches
        K.arch_light(S, f"SkyBack{i}", (c, BACK + T, zc), (0.0, -1.0), 2 * w, hh, power=260.0 * sky, colour=cool)
    for i, (c, w) in enumerate(PLN.ARCHES_WEST):                      # the sky round the sun, at the two west arches
        K.arch_light(S, f"SkyWest{i}", (WEST - T, c, zc), (1.0, 0.0), 2 * w, hh, power=330.0 * sky * ARGS["west"], colour=warm)
    for i, (c, w) in enumerate(PLN.ARCHES_EAST):
        K.arch_light(S, f"SkyEast{i}", (EAST + T, c, zc), (-1.0, 0.0), 2 * w, hh, power=210.0 * sky * ARGS["east"], colour=cool)
    # where the front wall is missing: a weak cool light the size of that wall, so the near half is soft shade, not black;
    # the same for the stair's well; and one from the south, under the awning, on the sawn section
    K.arch_light(S, "FillRoom", (0.0, FRONT + 4.0, F + 720.0), (0.0, 1.0), 1650.0, 1380.0, power=260.0 * fill, colour=(0.9, 0.93, 1.0), back=0.0)
    K.arch_light(S, "FillWell", (-570.0, FRONT + 4.0, 110.0), (0.0, 1.0), 1120.0, 420.0, power=60.0 * fill, colour=(0.9, 0.93, 1.0), back=0.0)
    K.arch_light(S, "FillFront", (0.0, FRONT - 1700.0, -60.0), (0.0, 1.0), 3000.0, 700.0, power=380.0 * fill * ARGS["section"], colour=(1.0, 0.95, 0.87), back=0.0)
    if LAMPS:
        S.point("Candle", tuple(np.asarray(flame_candle, float) + np.array([0.0, 0.0, 6.0])), colour=(1.0, 0.56, 0.24), power=ARGS["candle"], radius=0.25)
        S.point("StairLamp", tuple(np.asarray(flame_stair, float) + np.array([0.0, -42.0, 8.0])), colour=(1.0, 0.6, 0.28), power=46.0, radius=0.3)


def main():
    joints = build_floor()
    build_walls()
    build_bell()
    flame_stair = build_stair()
    build_section(joints)
    flame_candle = build_corner()
    build_chimes()
    if ARGS["view"] > 0:
        build_view()
    build_shell()
    MATS = K.materials()
    MATS.update(K.interior_materials())
    if MIST_VALUE != 1.0:
        MATS["rock"] = K.mat_limestone("rock", mist=K.col("mist") * MIST_VALUE, far=K.FAR_AIR * MIST_VALUE)
    weather.age(MATS, moss=0.0, lichen=0.2, cracks=0.5)
    K.build(MBS, MATS)
    build_lights(flame_candle, flame_stair)
    # the two lights: each one's spot (the mask is cut round it and round the floor under it), its reach, and the floor
    # spot that gives its layer its depth: the floor's front edge, nearer than every front piece's lit part (the desk the
    # candle stands on is front piece 13, cut into slices each at its own depth, and the rail over the stair lamp is 11)
    lights = {"candle": {"at": [float(v) for v in flame_candle], "reach": [200.0, 330.0], "foot": [640.0, FRONT + 20.0]},
              "stair": {"at": [float(v) for v in flame_stair], "reach": [250.0, 560.0], "foot": [110.0, FRONT + 20.0]}}
    (S.room.out / "lights.json").write_text(json.dumps(lights, indent=1), encoding="utf-8")
    S.render()


main()

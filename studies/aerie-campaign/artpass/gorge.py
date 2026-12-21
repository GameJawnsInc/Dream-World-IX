"""THE GORGE OF THE CUT BRIDGE -- what the Offering Shrine (P3, 31706) and the Watch Steps (P6, 31709) both draw.

ONE GORGE, TWO ROOMS (brief/shrine.md, brief/watch.md). Both scenes build the gorge by calling this module, so the far
side the Shrine looks at is the side the Watch Steps stands on, and the prow the Watch Steps looks back at is the one
the Shrine's battle is fought on. Nothing in here is placed by eye: every line is one of the two ground plans' own
(blockout/plans/shrine.py, blockout/plans/watch.py), read through the plan modules.

THE FRAME. Everything in this file is in THE SHRINE'S plan frame (east, north, up). The Watch Steps' plan gives the
shift between the two (``plans/watch.py: SHRINE_SHIFT`` = (-1550, +100, -100): a Shrine point plus that is the same
point in the Watch Steps' frame). A scene makes one ``Gorge``:

    G = gorge.Gorge(mb, view="shrine")                 # artpass/shrine.py: no shift
    G = gorge.Gorge(mb, view="watch")                  # artpass/watch.py: every vertex moved by SHRINE_SHIFT

``mb`` is the scene's own ``mb(material, piece)``; the Gorge hands the kit's builders a batch that adds the shift to
every vertex it is given, so the same calls, with the same random streams, make the same rock in either frame. What a
builder RETURNS (a ``Face``, a point) is in the Shrine's frame: ``G.to_scene(p)`` moves a point into the scene's.
A light, a cloud's shadow and a light layer are the scene's own: give them ``G.to_scene`` points.

WHAT IT HOLDS (each a method; a scene calls the ones it wants, in this order):
    G.near_rock()       THIS side's rock: the one lip that runs round the saddle's south-west edge, the lower shelf, the
                        prow, the saddle's east edge and on north up the gorge, hanging to the Mist (``near``); the
                        face between the shelf and the saddle (``se``: the flight's and the cleft's openings left
                        out); the massif behind the saddle with the SHRINE'S NICHE in it and its east face up the gorge
                        (``massif``); the saddle's floor (the old court, half gone) and the shelf's
    G.far_rock()        THE FAR side's: the gorge's east wall hanging under the rim and round the winch ledge
                        (``far``), the rim's face over the ledge (``rim``), the bank that rises behind the rim and its
                        high wall (``bank``, ``high``), the gorge's head, the Watch Steps' long flight (dressed, bare),
                        and the rim's, the ledge's and the path's floors as plain limestone
    G.far_east()        the Watch Steps' own east part, plain: the rim's front lip and the top landing's (``east``),
                        the top landing's west wall, its floor, the winch flight as plain cut steps. NOT SEEN FROM THE
                        SHRINE: the Watch Steps' pass may redraw it
    G.near_bridge()     the two carved anchor posts (the Shrine's front pieces 10 and 11), the stub of the deck, the
                        deck hanging into the gorge, the cut hand-ropes, the pulley on its bracket under the stub
    G.far_bridge()      the far anchor post (the Watch Steps' front piece 10) with its axe notches on the east side,
                        its cut ropes down the gorge face, the sill stone flush in the rim
    G.rigging()         the deserters': the capstan winch on the ledge, the roller at the lip, the two tarred cables
                        across to the pulley, the basket on them, tonight's sacks, jar and coil by the winch
    G.mist()            the Mist in the gorge's floor and under every lip

THE BRIDGE IS ONE SWITCH (the Shrine's brief, its last line: the epilogue room rebuilds the bridge): ``Gorge(bridge=)``.
'cut' is built. 'rebuilt' is NOT BUILT YET and raises: it replaces, in ``near_bridge`` and ``far_bridge`` only, the
stub, the hanging deck and the cut ropes by a whole deck in pink ship's planks on tarred rope between the same four
posts, landing on the sill stone (``plans/watch.py: bridge_end``). Nothing else in this file knows the bridge is cut.

WHAT THE OTHER ROOM MUST NOT CHANGE WITHOUT RE-RENDERING THE FIRST: any line, height, random stream or builder's
argument in ``near_rock``, ``far_rock``, ``near_bridge``, ``far_bridge``, ``rigging`` and ``mist``. ADD to them (a new
keyword that defaults to what is here, a new method) and both pictures stay true.

THE SUN on the gorge (STYLE.md fixes its compass direction: it travels east-north-east, 51 degrees high; both rooms use
``SUN_LIFT``, so both draw the same shadows):
  - the saddle, the prow's top, the rim, the winch ledge and the far bank's west face are in the sun
  - the gorge's EAST wall (it looks west) is lit square-on from its rim down to where the saddle's and the prow's
    shadow lies on it (about 950 under the rim at the bridge line), and north of n = 800 it is in the massif's shadow
  - the gorge's WEST wall, the prow's east end and the massif's east face look away from the sun: shade
  - the pulley and the hanging deck below the stub are in the prow's shadow, against the Mist
"""
import math
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "blockout"))
import hm  # noqa: E402

RM = hm.use_our_rooms()
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import kit as K  # noqa: E402

A, B = K.A, K.B
UP = K.UP
sm = K.smooth
SP = RM.Room("shrine").plan()          # the Shrine's plan: this side
WP = RM.Room("watch").plan()           # the Watch Steps' plan: the far side
# THE GORGE'S WIDTH IS A NUMBER THE PICTURE DRAWS FROM, NOT A FLOOR: neither plan's walkmesh, marker or door knows how
# far apart the two rooms are. ``WIDER`` (east, north, up) moves the far side that much further off than the plans'
# SHRINE_SHIFT has it, in BOTH rooms' pictures. At (0, 0, 0), the plans' gorge, it was 670 from the prow's end to the
# far lip: 1.2 times a standing person, and with the plan's stub 520 of air. THE OWNER, on the first test picture: too
# narrow to believe, somebody could jump it; AT LEAST TWO PERSONS. (350, 1500, 0) makes it 1,180 from the stub's end to
# the nearest rock of the far side (the winch ledge's corner), 2.1 persons, and the bridge's span 1,840. (At 400 east
# the Shrine's right edge cut the winch's wheel in half.) WHY NORTH AS
# WELL AS EAST: the Shrine's canvas ends 1,381 east of its middle at the bridge's old line, so a far side moved east
# alone leaves the picture; moved deeper into it (north) it stays in every frame of the saddle, and the bridge runs
# north-east. WHAT IT COSTS: the Watch Steps' picture no longer holds the Shrine's prow, posts and stub (they are below
# its left corner, and its game window never reaches them at any canvas width). Change it and BOTH rooms are drawn again.
# plans/watch.py's own SHRINE_SHIFT and plans/shrine.py's FAR_POST, FAR_RIM_X and STUB_E are the blockout's and are
# out by this much: fold it into them when the Watch Steps' pass takes its plan up.
WIDER_SHRINE = np.array([350.0, 1500.0, 0.0])
# EACH ROOM DRAWS THE OTHER SIDE DEEPER INTO ITS OWN PICTURE (the owner, 2026-12-10). No one lay two persons wide puts
# each room's bridgehead inside the other's game window, so the Shrine keeps the lay above (the far side north-EAST
# of its prow) and THE WATCH STEPS HAS ITS OWN: the Shrine's side 700 west and 1,800 north of where the plans' narrow
# lay has it, north-WEST of the Watch Steps' post. In this module's frame (the Shrine's) that is the far side 700 east
# and 1,800 south. Each picture is consistent in itself; the bridge's angle differs between the two.
# Found by a scan on the wide canvas (768: ``ext_wide``): the gap wants about 1,150 east-west whatever the north offset
# (this side's lip runs north-south), and the Shrine's posts come 25 columns inside the game's window from the anchor
# event only from 1,800 north on (at 1,000 north they were 5 inside); from 2,100 the posts' heads leave that window's
# top. The posts stand above the winch ledge's window (rows 169 on) in every lay that has them inside its columns.
# THE LAY IS CHOSEN BEFORE THIS MODULE IS IMPORTED (every line below hangs on it): a scene that draws the Watch Steps'
# view sets os.environ["HG_GORGE_LAY"] = "watch" first (artpass/watch.py). The default is the Shrine's, and with it
# the module computes exactly what it did before the second lay existed.
WIDER_WATCH = np.array([700.0, -1800.0, 0.0])
LAY = os.environ.get("HG_GORGE_LAY", "shrine")
if LAY not in ("shrine", "watch"):
    raise ValueError(f"HG_GORGE_LAY is {LAY!r}: 'shrine' or 'watch'")
WIDER = WIDER_WATCH if LAY == "watch" else WIDER_SHRINE
SHIFT = np.asarray(WP.SHRINE_SHIFT, float) - WIDER      # a Shrine point + SHIFT = the same point in the Watch Steps' frame

# --------------------------------------------------------------------------- heights (the Shrine's frame)
HS, H_SHELF = float(SP.H_SADDLE), float(SP.H_SHELF)                       # the saddle 400, the Windpipe's shelf 0
H_RIM, H_LEDGE, H_TOP = (float(h) - SHIFT[2] for h in (WP.H_RIM, WP.H_LEDGE, WP.H_TOP))    # 450, 100, 900
TOP = 2200.0                           # the massif's top: over the top row of either picture
BANK = 940.0                           # the far bank's top: the hollow's level, a little over the top landing
FOOT = -1750.0                         # every hanging face's foot: under the Mist
NEAR, SWELL = -1350.0, 90.0            # the bank of Mist in the gorge's floor
FADE_Z = (-520.0, -1180.0)             # IN THE OPEN rock is itself above the first height and wholly the Mist's colour from the second
SURF = NEAR + K._FOOT * SWELL          # the Mist's surface where rock stands in it (-1215: 1,615 under the saddle)
# BETWEEN THE GORGE'S WALLS (``in_gorge``) the rock stays rock nearly to that surface, and goes darker and bluer as it
# goes down (STYLE.md: the Mist is the floor of the gorge, in shade, and the gorge's walls go blue as they go down).
# With the open sea's fade there (from 920 under the saddle) the lower 700 of both walls was drawn in the Mist's own
# colour and the walls went PALER downward: the gorge read as a pale trench two posts deep with a floor in it.
LAP = (25.0, 250.0)                    # ... wholly the Mist's colour from this far above SURF: the least, and where a bank laps up the wall
RISE = (120.0, 190.0)                  # ... and itself this much higher again (the soft edge of the vapour on the wall)
DEEP_Z = (320.0, -1050.0)              # the walls' own colour is taken down from the first height to the second
DEEP_TO = np.array([0.40, 0.46, 0.70])  # ... to this share of itself (darker, and blue least of all)
SUN_LIFT = 0.0                         # the sun's height for BOTH rooms (degrees; a room may lower it by 10 at most)
OVER = 5.0                             # how far a floor laps the lip of the face below it
FLIGHT_HW = 168.0                      # the flight's cutting: 18 wider each side than the plan's walkable strip (150), so its west wall hides no walker's legs
MIST_VALUE = 0.93                      # the Mist's colour scaled so the path's grade lands it on the palette's (the Long Ledge's)
# THE MIST BETWEEN THE WALLS is STYLE.md's gorge colour (the palette's deep Mist, hex 8e90ad, in the game's frame): its
# body as a vertex colour, the creases of its puffs and their tops as shares of that (the tops stay under the open
# Mist's body). The open sea outside the walls keeps the campaign's band.
GORGE_BODY = K.col("mist_deep") * 1.08
GORGE_CREASE = np.array([0.64, 0.67, 0.78])
GORGE_PUFF = np.array([1.20, 1.19, 1.15])

F = SP.F
FD, FN, FACE0 = np.asarray(SP.FD, float), np.asarray(SP.FN, float), np.asarray(SP.FACE0, float)
PS, PN, PE = float(SP.PROW_S), float(SP.PROW_N), float(SP.PROW_E)
PMID = np.array([PE, (PS + PN) / 2])


def from_watch(p):
    """A plan point of the Watch Steps' plan in the Shrine's frame."""
    return (float(p[0]) - SHIFT[0], float(p[1]) - SHIFT[1])


def fu(x, n):
    """How far along the south-east face (plans/shrine.py: F(u, v))."""
    return (np.asarray(x, float) - FACE0[0]) * FD[0] + (np.asarray(n, float) - FACE0[1]) * FD[1]


def fv(x, n):
    """How far out of the south-east face, into the air."""
    return (np.asarray(x, float) - FACE0[0]) * FN[0] + (np.asarray(n, float) - FACE0[1]) * FN[1]


# --------------------------------------------------------------------------- the land's lines (plan; the Shrine's frame)
LF = from_watch(WP.LIP[-2])                              # the far lip's last plan point north (650, 2500 at the plans' shift)
HEAD = (LF[0] - 400.0, LF[1] + 1060.0)                   # the gorge's head: where its two lips meet
# (the scale pass: the wall between the flight's cutting and the drop was 22 thick, a sheet with a torn end. The lip is
# drawn 60 further out than the plan's floor there, so it is a wall of rock 82 thick)
LIP_U = -100.0
# THIS SIDE'S LIP, walked with the drop on the right: the path's lip in from the Long Ledge, the saddle's front-left
# lip, down the lower shelf's west end, along its front, back up its east end, the face's last stretch to the prow,
# round the prow, north up the saddle's east edge and on under the massif to the gorge's head
# this side's lip north of the saddle's back, on its way to the head: the Shrine's lay has it as its finals drew it; any
# other lay bows it the same way between the saddle's back and its own head
if LAY == "shrine":
    UP1, UP2 = (60.0, 1300.0), (150.0, 3200.0)
else:
    _a, _h = np.array([5.0, 470.0]), np.array([HEAD[0], HEAD[1] - 80.0])
    UP1, UP2 = tuple(map(float, _a + 0.35 * (_h - _a) + (-50.0, 0.0))), tuple(map(float, _a + 0.72 * (_h - _a) + (-60.0, 0.0)))
NEAR_LIP = [(-3600.0, -1000.0), (-1500.0, -962.0), (-1380.0, -950.0), (-1100.0, -1600.0), F(LIP_U, -320.0), F(LIP_U, 0.0), F(LIP_U, 700.0),
            F(930.0, 700.0), F(930.0, 0.0), SP.K, (PE, PS), (PE, PN), (-20.0, PN), (-80.0, -620.0), (-20.0, 0.0), (0.0, 380.0), (5.0, 470.0),
            UP1, UP2, (HEAD[0], HEAD[1] - 80.0), (HEAD[0] + 170.0, HEAD[1]), (HEAD[0] + 510.0, HEAD[1] + 100.0)]
# THE MASSIF's foot, walked with the face on the right: in from the west (it looks south-south-east there, 18 degrees
# off the sun's way: lit at a grazing angle, so it throws no shadow on the saddle; a wall along the plan's own back
# edge looked east of south and shaded the shrine), along the saddle's back a ledge's width behind the floor (the flag
# pole stands on that ledge), up the gorge and round its head
NICHE = (-1030.0, -90.0, 440.0, 1340.0)                # the shrine's niche in it: from east, to east, its depth, its top (up)
BACK_N = 470.0
# the shrine under it, as both rooms draw it (the scale pass: a third larger; the niche 90 higher and 60 wider with it)
SHRINE_N, SHRINE_HALF = 328.0, (335.0, 196.0)
SHRINE_SIZE = dict(plinth=60.0, step=None, posts=420.0, post=(22.0, 18.0), inset=40.0, cap=205.0, scale=44.0, finial=36.0)
MASSIF = [(-3600.0, -360.0), (-1250.0, 392.0), (-1200.0, BACK_N), (5.0, BACK_N), UP1, UP2, (HEAD[0] - 80.0, HEAD[1] + 140.0),
          (HEAD[0] + 170.0, HEAD[1] + 440.0), (HEAD[0] + 650.0, HEAD[1] + 590.0), (HEAD[0] + 1250.0, HEAD[1] + 440.0)]
# THE FAR LIP (plans/watch.py: LIP, the ledge, the rim), walked with the drop on the right: south down the gorge from
# its head, past the bridge line, round the winch ledge's three lips, and a little way up the rim's front for a lap
FAR_LIP = [(LF[0] - 610.0, LF[1] + 1260.0), (LF[0] - 320.0, LF[1] + 1070.0), (LF[0] - 90.0, LF[1] + 900.0)] + [from_watch(p) for p in WP.LIP[::-1][1:5]] + \
          [from_watch(p) for p in (WP.LEDGE[0], WP.LEDGE[5], WP.LEDGE[4], WP.LEDGE[3], WP.LEDGE[2], WP.LEDGE[1])] + [from_watch((WP.X_LEDGE_E, WP.LEDGE_N + 90.0))]
# THE GORGE'S TWO WALLS, each from its south end north to the head: this side's from the prow's south-east corner, the
# far side's from the winch ledge's south-west corner. ``in_gorge`` is built on them (and on nothing else of the lay)
GORGE_W = [tuple(map(float, q)) for q in NEAR_LIP[NEAR_LIP.index((PE, PS)):]]
GORGE_E = [tuple(map(float, q)) for q in FAR_LIP[:11]][::-1]
LEDGE = [from_watch(p) for p in WP.LEDGE]
RIM = [from_watch(p) for p in WP.RIM]
TOPL = [from_watch(p) for p in WP.TOP]
X_WALL = from_watch((WP.X_WALL, 0.0))[0]                # the top landing's west wall: 2100
LEDGE_N = from_watch((0.0, WP.LEDGE_N))[1]              # the rim's face over the ledge: -1250
X_LEDGE_E = from_watch((WP.X_LEDGE_E, 0.0))[0]          # the ledge's east lip: 1700
Z_BANK = from_watch((0.0, WP.Z_BANK))[1]                # the bank behind the Watch Steps: -330
# the far bank behind the rim's path (it looks west and south: lit), from the gorge's head south, then east behind the
# Watch Steps; and the high wall behind its top, standing back
FAR_BANK = [(LF[0] - 400.0, LF[1] + 1430.0), (LF[0] - 200.0, LF[1] + 1480.0), (LF[0] + 150.0, LF[1] + 1350.0), (LF[0] + 330.0, LF[1] + 800.0), (LF[0] + 430.0, LF[1] + 100.0)] + \
           [from_watch(p) for p in (WP.RIM[5], WP.RIM[6], WP.RIM[7], WP.RIM[8])] + [(X_WALL + 40.0, Z_BANK)]
FAR_HIGH = [(p[0] + WIDER[0], p[1] + WIDER[1]) for p in ((1250.0, 4250.0), (1400.0, 3800.0), (1620.0, 2600.0), (1760.0, 1500.0), (1850.0, 760.0), (2150.0, 570.0),
                                                           (3400.0, 570.0), (4600.0, 900.0))]
# the rim's front lip and the top landing's (the Watch Steps' own east part)
FAR_EAST = [(X_LEDGE_E - 60.0, LEDGE_N - 2.0), (X_LEDGE_E, LEDGE_N), RIM[10], TOPL[0], TOPL[1], TOPL[2], (4600.0 + WIDER[0], TOPL[2][1])]
WINCH = from_watch(WP.WINCH)                             # the drum's middle
FAR_POST = from_watch(WP.POST)                           # (the Shrine plan's own FAR_POST is the same point at the plans' shift)
POSTS = [(float(p[0]), float(p[1])) for p in SP.POSTS]   # the near anchor posts, south and north
STUB_OUT = 70.0                                          # the stub: 70 out along the bridge, not the plan's 150
SILL = (FAR_POST[0] + 40.0, FAR_POST[1] + 140.0)         # the sill stone where the deck landed (plans/watch.py: bridge_end is beside it)
WINCH_FLIGHT = [from_watch(p) for p in WP.WINCH_FLIGHT]  # from the rim (its first point) down to the ledge
STEPS = [from_watch(p) for p in WP.STEPS]                # the Watch Steps: from the rim up east
# where feet go on the saddle (the court's wear): in from the Long Ledge to the shrine, to the prow, to the flight
WAYS = [[(-3600.0, -640.0), (-1380.0, -600.0), (-900.0, -520.0), (-560.0, -60.0)], [(-900.0, -520.0), (-300.0, -860.0), (90.0, -1070.0), (250.0, -1070.0)],
        [(-900.0, -520.0), (-760.0, -1300.0), tuple(F(150.0, -300.0))]]


def gap():
    """(the least distance from the stub's end to the far lip's plan line, the bridge's span from the prow to the far post)."""
    bd = K.unit(np.array([FAR_POST[0] - PMID[0], FAR_POST[1] - PMID[1]]))
    end = PMID + bd * STUB_OUT
    d = float(K.path_dist(np.array([end[0]]), np.array([end[1]]), FAR_LIP)[0])
    return d, float(np.hypot(FAR_POST[0] - PMID[0], FAR_POST[1] - PMID[1]))


def near_top(x, n):
    """This side's lip's height: the shelf's along the shelf's three lips, the saddle's everywhere else."""
    return np.where((fv(x, n) > 22.0) & (fu(x, n) > LIP_U - 50.0) & (fu(x, n) < 960.0), H_SHELF, HS)


def far_top(x, n):
    """The far lip's height: the rim's north of the ledge, the ledge's round the ledge."""
    x, n = np.asarray(x, float), np.asarray(n, float)
    return np.where((n > LEDGE_N + 5.0) & (x < X_LEDGE_E - 200.0), H_RIM, H_LEDGE)


def east_top(x, n):
    return np.where(np.asarray(x, float) > X_WALL - 4.0, H_TOP, H_RIM)


def length_of(line):
    p = np.asarray(line, float)
    return float(np.sum(np.linalg.norm(np.diff(p, axis=0), axis=1)))


def s_near(face, x, n):
    """The distance along ``face`` of its point nearest plan (x, n)."""
    return float(face.s[int(np.argmin(np.hypot(face.line[:, 0] - x, face.line[:, 1] - n)))])


def on_face(face, x, n, h, out=3.0):
    """The point on ``face`` nearest plan (x, n) at height ``h``, and the way the face looks there."""
    return face.at(s_near(face, x, n), h, out=out)


def stone_floor(X, N, floor=None, **kw):
    """``kit.limestone_floor(X, N, **kw)`` with ``floor``'s changes (None = exactly that call: the Shrine's floors).
    ``floor``: 'joints' and 'pale' scale those keywords; 'mottle' adds a weathered tone in patches 50 and 170 across
    (that share of the colour, up and down); any other key ('rows', 'cross') replaces. The Watch Steps' stronger pass:
    its large pale floors were flat at the game's size."""
    if not floor:
        return K.limestone_floor(X, N, **kw)
    f = dict(floor)
    mottle = float(f.pop("mottle", 0.0))
    for key, base in (("joints", 1.0), ("pale", 0.0)):
        if key in f:
            kw[key] = kw.get(key, base) * float(f.pop(key))
    kw.update(f)
    c, g = K.limestone_floor(X, N, **kw)
    if mottle:
        X, N = np.asarray(X, float), np.asarray(N, float)
        t = (B.fbm(X / 50.0 + 3.1, N / 50.0, 3, 71) - 0.5) + 0.7 * (B.fbm(X / 170.0, N / 170.0 + 1.7, 2, 73) - 0.5)
        c = c * (1.0 + mottle * t)[..., None]
    return c, g


def _inside(x, n, poly):
    """Whether plan points lie inside a polygon (even-odd)."""
    P = np.asarray(poly, float)
    x, n = np.asarray(x, float), np.asarray(n, float)
    hit = np.zeros(x.shape, bool)
    for i in range(len(P)):
        (ax, an), (bx, bn) = P[i], P[(i + 1) % len(P)]
        if an == bn:
            continue
        cross = ((an > n) != (bn > n)) & (x < ax + (n - an) * (bx - ax) / (bn - an))
        hit ^= cross
    return hit


def in_gorge(V):
    """0 in the open, 1 BETWEEN THE GORGE'S TWO WALLS, the walls' own faces included: from the head south, under the
    bridge, to the line from the prow's south-east corner to the winch ledge's south-west corner, and blended out over
    the 500 south of there (so the prow's south face, the lower shelf and the far side's south faces are the open's).
    There the Mist is in shade (STYLE.md: in gorges) and rock stays rock down to it (``fade_of``, ``deep_of``)."""
    x, n = np.asarray(V[:, 0], float), np.asarray(V[:, 1], float)
    a, b = np.asarray(GORGE_W[0]), np.asarray(GORGE_E[0])
    poly = [tuple(q) for q in GORGE_W] + [tuple(q) for q in GORGE_E[::-1]]
    d = np.minimum(K.path_dist(x, n, GORGE_W), K.path_dist(x, n, GORGE_E))
    walls = np.where(_inside(x, n, poly), 1.0, sm((330.0 - d) / 170.0))          # the faces stand on the lines, give or take their relief
    ab = (b - a) / np.linalg.norm(b - a)
    north = (x - a[0]) * -ab[1] + (n - a[1]) * ab[0]                             # how far north of the closing line
    if LAY == "watch":
        # THE WATCH STEPS' LAY ONLY (the owner, on its finals: "greyish meets whitish and there's a jagged boundary
        # between the two"). In this lay the closing line is 2,100 long and lies across the open view. South of it a
        # point is outside the walls' polygon, so ``walls`` fell from 1 to 0 ON the line, vertex by vertex of the sea's
        # grid: a saw-toothed edge between the gorge's Mist and the open one, and the blend below never ran. Here the
        # strip south of the line counts as between the walls, and the gorge's colour goes out over 900 (to 600 south of the line:
        # over 1,500 the open Mist seen from the winch ledge measured a2a2bb, under its band)
        ln = float(np.linalg.norm(b - a))
        along = (x - a[0]) * ab[0] + (n - a[1]) * ab[1]
        strip = sm((along + 300.0) / 300.0) * sm((ln + 300.0 - along) / 300.0)
        walls = np.where(north < 0.0, np.maximum(walls, strip), walls)
        return walls * sm((north + 600.0) / 900.0)
    return walls * sm((north + 350.0) / 500.0)


def _to_line(V, line):
    """Each point's nearest point of a plan line (a dense one: a face's own rounded lip)."""
    L = np.asarray(line, float)[::3, :2]
    V = np.asarray(V, float)
    out = np.empty((len(V), 2))
    for i in range(0, len(V), 4000):
        d = (V[i:i + 4000, None, 0] - L[None, :, 0]) ** 2 + (V[i:i + 4000, None, 1] - L[None, :, 1]) ** 2
        out[i:i + 4000] = L[np.argmin(d, 1)]
    return out


def _lap(V):
    """0..1: how high the Mist laps up the gorge's wall at a point of it (banks, 400 to 900 long)."""
    x, n = np.asarray(V[:, 0], float), np.asarray(V[:, 1], float)
    return np.clip(1.9 * B.fbm(x / 430.0 + 3.1, n / 430.0 + 7.7, 3, 177) - 0.45, 0.0, 1.0) ** 1.4


def fade_of(V, g=None):
    """How far gone into the Mist's colour a point of the rock is: by its height, and by where it stands (so both
    rooms' pictures fade the same rock the same way). In the open: ``FADE_Z``, the path's long pale fade. Between the
    gorge's walls: rock down to ``RISE`` above where the Mist laps the wall (``LAP``: 25 to 250 above its surface, in
    banks), so the vapour has a soft uneven edge on the wall and no level line. ``g``: ``in_gorge`` for these points
    if the caller has a better one than their own places give (a face gives its LIP's: a proud bed stands 60 nearer
    the gorge than the bed under it, and where the mask falls off round a corner each bed took its own share of the
    gorge's treatment: dark blue blocks on a pale face)."""
    g, lap = (in_gorge(V) if g is None else g), _lap(V)
    z1 = SURF + LAP[0] + (LAP[1] - LAP[0]) * lap
    z0 = z1 + RISE[0] + (RISE[1] - RISE[0]) * lap
    z0, z1 = FADE_Z[0] * (1 - g) + z0 * g, FADE_Z[1] * (1 - g) + z1 * g
    return sm((z0 - V[:, 2]) / (z0 - z1))


def deep_of(V, g=None):
    """What the rock's own colour is multiplied by between the gorge's walls: 1 at the lips, ``DEEP_TO`` at the bottom
    (darker and bluer with depth; 1 everywhere in the open)."""
    d = sm((DEEP_Z[0] - V[:, 2]) / (DEEP_Z[0] - DEEP_Z[1])) * (in_gorge(V) if g is None else g)
    return 1.0 - d[:, None] * (1.0 - DEEP_TO[None, :])


class _Shifted:
    """A batch that moves every vertex it is given by the Gorge's shift."""

    def __init__(self, m, shift, pale=0.0):
        self._m, self._s, self._pale = m, shift, float(pale)

    def add(self, v, *a, **kw):
        if self._pale > 0.0 and a:                             # the other side, paler with distance (its colours toward far air)
            c = np.asarray(a[0], float)
            a = (c + (np.asarray(K.FAR_AIR, float) - c) * self._pale,) + tuple(a[1:])      # (a single colour stays a single colour)
        return self._m.add(np.asarray(v, float) + self._s, *a, **kw)

    def __getattr__(self, name):
        return getattr(self._m, name)


# the walls' bedding: the Long Ledge's (its README, *For the rest of the path*) MADE OF BEDS, NOT BLOCKS. With that
# room's thick beds (150 to 520) and a joint every 420 to 1,800 in more than half of them, this room's first test drew
# the massif as a wall of squared blocks 400 by 250 with a dark groove round each: cyclopean masonry. Here the beds are
# thinner and of very unequal thickness (70 to 340: many level lines), five beds in six run unjointed, the joints that
# are left are shallow, and the master joints are half as many and step the face by 12, not 24 to 48
BED = dict(band=(70.0, 340.0), out=(-24.0, 32.0), joint=(700.0, 2600.0), unjointed=0.85, joint_depth=8.0, joint_width=9.0, soft=0.3, flutes=0.5,
           flute_depth=20.0, cracks=1.0, crack_depth=40.0, crack_step=12.0, proud=0.22, sheer=0.8, rain=1.3, tones=0.12)
HANG = dict(proud=0.14, proud_out=(26.0, 60.0), flutes=0.3, out=(-20.0, 26.0), band=(90.0, 360.0), rain=0.9, joint=(700.0, 2400.0), unjointed=0.8,
            joint_depth=8.0, joint_width=9.0, soft=0.25, cracks=1.0, crack_step=14.0, sheer=0.8)


NEAR_PALE = 0.22       # in the Watch Steps' view the Shrine's side is the far side: its colours this far toward far air


def _other_side(fn):
    """A part of the SHRINE'S side: in the Watch Steps' view it stands across the gorge, a little paler with distance
    (in the Shrine's own view nothing changes)."""
    def run(self, *a, **kw):
        self._pale = NEAR_PALE if self.view == "watch" else 0.0
        try:
            return fn(self, *a, **kw)
        finally:
            self._pale = 0.0
    run.__doc__, run.__name__ = fn.__doc__, fn.__name__
    return run


class Gorge:
    """The gorge as one scene draws it (the module's docstring has the whole of it).

    ``mb``      the scene's ``mb(material, piece)``
    ``view``    'shrine' (no shift; the near posts are that room's front pieces) or 'watch' (every vertex moved by
                ``SHIFT``; the far post is that room's front piece; the Shrine's side paler). It must be the lay the
                module was imported with (``LAY``, from os.environ["HG_GORGE_LAY"]): each room has its own
    ``pieces``  {'post_s', 'post_n', 'far_post'} -> the pass index each post is drawn in (0 = in the plate): the
                scene's own, from its plan's ``P.piece`` list
    ``bridge``  'cut' (built) or 'rebuilt' (the epilogue: not built yet)
    ``seed``    the random streams' root: do not change it, both pictures hang on it
    After ``near_rock`` and ``far_rock``: ``G.faces`` {'near', 'se', 'massif', 'far', 'rim', 'bank', 'high', 'east'...}."""

    def __init__(self, mb, view="shrine", pieces=None, bridge="cut", seed=31706900):
        if bridge != "cut":
            raise NotImplementedError("the rebuilt bridge (HG_SHRINE_E) is not built yet: see gorge.py's docstring for what it replaces")
        if view != LAY:
            raise ValueError(f"Gorge(view={view!r}) but the module was imported with the {LAY!r} lay: set os.environ['HG_GORGE_LAY'] before importing gorge")
        self.view, self.bridge, self.seed = view, bridge, int(seed)
        self.shift = np.zeros(3) if view == "shrine" else SHIFT.copy()
        self._pale = 0.0                                       # set while the OTHER room's side is being built in the Watch Steps' view
        self._scene_mb, self._cache = mb, {}
        self.pieces = dict(post_s=0, post_n=0, far_post=0)
        self.pieces.update(pieces or {})
        self.faces, self.parts = {}, {}
        self.eye = (0.0 - self.shift[0], -5032.0 - self.shift[1])     # the scene's camera, in the Shrine's frame (plan)

    # ---- plumbing
    def mb(self, mat, piece=0):
        key = (mat, piece, self._pale)
        if key not in self._cache:
            self._cache[key] = _Shifted(self._scene_mb(mat, piece), self.shift, self._pale)
        return self._cache[key]

    def to_scene(self, p):
        """A point (x, n, up) or a plan point (x, n) of the Shrine's frame, in the scene's."""
        p = np.asarray(p, float)
        return p + self.shift[:len(p)]

    def rng(self, k):
        """A stream to each part: changing one leaves the others as they were."""
        return np.random.default_rng(self.seed + k)

    def _hanging(self, key, k, line, top, *, step=18.0, beds=None, **kw):
        """A face hanging under a lip down to the Mist, its going into the Mist written per vertex by height. ``step``
        the face's mesh spacing; ``beds`` a callable in ``kit.gale_strata``'s place (None = it: the Shrine's finals). The
        Watch Steps' polish gives its own hanging faces hard beds on a finer mesh (``watch.py: HardBeds``)."""
        rng = self.rng(k)
        st = (beds or K.gale_strata)(rng, HS + 60.0 - FOOT if key == "near" else H_TOP + 60.0 - FOOT, length_of(line), z0=FOOT,
                                     **dict(HANG, **(kw.pop("strata", None) or {})))
        tmp = B.MB()
        f = K.cliff(lambda _m, _p=0: tmp, rng, line, FOOT, top, side="right", hang=True, st=st, batter=0.03, relief=kw.pop("relief", 26.0),
                    facets=(300.0, 800.0), corner=kw.pop("corner", 46.0), step=step, pin=42.0, lichen=0.12, streaks=0.6, shade=(260.0, -620.0, 0.5), **kw)
        V = np.concatenate(tmp.V).astype(float)
        g = in_gorge(np.column_stack([_to_line(V, f.line), V[:, 2]]))          # the lip's own share of the gorge, for every bed under it
        self.mb("rock").add(V, np.concatenate(tmp.C).astype(float) * deep_of(V, g), quads=np.concatenate(tmp.Q), uv=np.stack([g, fade_of(V, g)], -1), smooth=True)
        f.st = st
        self.faces[key] = f
        return f

    def _standing(self, key, k, line, foot, top, *, strata=None, beds=None, **kw):
        """A face standing on its foot. ``beds`` a callable in ``kit.gale_strata``'s place (None = it: the Shrine's
        finals); the Watch Steps' second polish gives its high wall hard beds (``watch.py: HardBeds``)."""
        rng = self.rng(k)
        lo = float(np.min(foot(np.asarray(line, float)[:, 0], np.asarray(line, float)[:, 1]))) if callable(foot) else float(foot)
        hi = float(top) if not callable(top) else TOP
        st = (beds or K.gale_strata)(rng, hi - lo + 30.0, length_of(line), z0=lo - 14.0, proud_out=(40.0, 84.0), **dict(BED, **(strata or {})))
        args = dict(side="right", batter=0.12, relief=104.0, facets=(300.0, 900.0), corner=44.0, lichen=0.1, streaks=1.1)
        args.update(kw)
        f = K.cliff(self.mb, rng, line, (lambda x, n: foot(x, n) - 14.0) if callable(foot) else foot - 14.0, top, st=st, **args)
        f.st = st
        self.faces[key] = f
        return f

    # ---- THIS SIDE
    @_other_side
    def near_rock(self, *, court=True, cuts=True, faces=None):
        """This side's rock and floors (see the module's docstring). ``court`` False leaves the saddle's floor plain
        limestone. ``cuts`` False leaves the flight's cutting and the cleft's mouth CLOSED (plain face, whole floor):
        the Shrine's scene builds its flight and its cleft into those openings; the Watch Steps' own lay sees that
        face from across the gorge and, until its pass draws them from this module, must not see holes there.
        ``faces``: {'near' | 'se' | 'massif': keywords over that face's ``_hanging``/``_standing`` call, e.g. ``beds``,
        ``step``} (None = as the Shrine's fourth pass drew them; the Shrine's stronger pass: square slabs)."""
        self._cuts = bool(cuts)
        fk = faces or {}
        near = self._hanging("near", 1, NEAR_LIP, near_top, **fk.get("near", {}))
        # the face between the shelf and the saddle: the flight's cutting and the cleft's mouth are left open (the
        # Shrine's scene builds both: neither is seen from the far side)
        u0, u1 = SP.STAIR_U - FLIGHT_HW, SP.STAIR_U + FLIGHT_HW

        def keep_se(x, n, h):
            u = fu(x, n)
            lean = 0.1 * np.clip(h, 0.0, HS)                  # the cleft's walls lean back: its mouth is 80 wider at the saddle than at the shelf
            return ~(((x > SP.CLEFT_X0 - lean + 5.0) & (x < SP.CLEFT_X1 + lean - 5.0)) | ((u > u0) & (u < u1)))
        self._standing("se", 2, [F(LIP_U - 30.0), F(1040.0)], H_SHELF, HS, batter=0.08, relief=30.0, facets=(240.0, 600.0), pin_top=40.0, keep=keep_se if cuts else None,
                       strata=dict(band=(90.0, 240.0), crack_step=14.0, flutes=0.2), **fk.get("se", {}))
        # the massif, with the shrine's niche: a rock shelter 880 wide, 340 to 440 deep and 550 (at its sides) to 850
        # high, cut back under beds that stay flush over it. 327 of overhang shade a back 850 high under this sun (the rays fall 2.6 for each unit
        # they go in), so the shrine's roof stands sunlit against a wall that is dark by its own shape
        P, s = K._round_line(MASSIF, 18.0, 44.0)
        i0 = int(np.argmin(np.hypot(P[:, 0] - NICHE[0], P[:, 1] - BACK_N)))
        i1 = int(np.argmin(np.hypot(P[:, 0] - NICHE[1], P[:, 1] - BACK_N)))
        s0, s1 = float(s[i0]), float(s[i1])

        def niche(X, H):
            # (not a doorway: its head is an arch, lowest at the sides and ragged; its jambs lean in and wander; no edge is ruled)
            u = (X - (s0 + s1) / 2) / ((s1 - s0) / 2)
            head = NICHE[3] - 300.0 * np.abs(u) ** 2.2 + 46.0 * (2 * B.fbm(X / 170.0, np.zeros(np.shape(X)) + 1.7, 2, 73) - 1)
            lean = 0.07 * (H - HS)
            wob = 34.0 * np.sin(H / 150.0 + 1.3)
            inside = sm((X - (s0 + lean + wob)) / 60.0) * sm(((s1 - lean + 0.7 * wob) - X) / 60.0) * sm((head - H) / 40.0)
            back = NICHE[2] * (0.8 + 0.2 * B.fbm(X / 260.0, H / 300.0, 2, 71)) * (0.78 + 0.22 * (1 - np.clip(u, -1, 1) ** 2))
            return -back * inside
        # THE MASSIF HAS ITS OWN BEDDING: thinner beds (45 to 210), NO bed carries its own joints, and a master joint to
        # 1,700 of face. With BED's (70 to 340, one bed in seven jointed, a master joint to 1,000) this wall, which fills
        # the top of every frame from the saddle, was three courses of great blocks in brick bond in the first finals:
        # built, the fault the Long Ledge's high wall was sent on with. The third final mended it
        self._standing("massif", 3, MASSIF, HS - 12.0, TOP, benches=(1380.0, 1800.0), bench_w=(70.0, 180.0), relief=74.0, facets=(380.0, 1250.0),
                       strata=dict(profile=niche, unjointed=1.0, band=(45.0, 210.0), cracks=0.6), **fk.get("massif", {}))
        self.parts["niche"] = dict(x0=NICHE[0], x1=NICHE[1], mouth=BACK_N, back=BACK_N + NICHE[2], top=NICHE[3])
        self._near_floors(court)
        return self.faces

    # ---- THIS SIDE: what a person goes by (the scale pass)
    @_other_side
    def outcrop(self, k, outline, foot, top, *, beds=None, step=9.0, piece=0, batter=0.03, relief=10.0, corner=16.0, under=None, value=1.0, strata=None):
        """A block of the bedrock standing by itself: a ring of the cliff's own beds round ``outline`` (plan points,
        CLOCKWISE seen from above, the first one at the back, where the ring's seam is), its top the bed, bare; ``under``
        a colour for its underside (a slab lying across two others), None = it stands on the ground."""
        rng = self.rng(k)
        o = [tuple(map(float, p)) for p in outline]
        a, b = np.asarray(o[-1]), np.asarray(o[0])
        ring = [tuple((a + b) / 2)] + o + [tuple((a + b) / 2)]
        st = (beds or K.gale_strata)(rng, top - foot + 30.0, length_of(ring), z0=foot, **dict(BED, **dict(dict(band=(70.0, 190.0), flutes=0.0, crack_step=8.0, proud=0.15), **(strata or {}))))
        f = K.cliff(self.mb, rng, ring, foot, top, side="left", st=st, batter=batter, relief=relief, facets=(140.0, 320.0), corner=corner, step=step, lichen=0.12,
                    streaks=0.5, value=value, piece=piece)
        hi = [tuple(f.at(s, top)[0][:2] + 3.0 * f.at(s, top)[1][:2]) for s in f.s[:-1]]
        c0 = B.pick(rng, K.LIME_BEDS, 1, 0.03)[0] * 1.02 * value
        K.plan_floor(self.mb, hi, lambda X, N: top - 2.0 + 9.0 * (B.fbm(X / 70.0 + k, N / 70.0, 2, 61) - 0.5),
                     lambda X, N: c0 * (0.92 + 0.16 * B.fbm(X / 90.0, N / 90.0 + k, 3, 19))[..., None], step=12.5, piece=piece)
        if under is not None:
            lo = [tuple(f.at(s, foot)[0][:2]) for s in f.s[:-1]]
            K.plan_floor(self.mb, lo, foot, np.asarray(under, float), step=25.0, piece=piece)
        return f

    @_other_side
    def flight(self, *, piece=0):
        """The flight cut down the face to the Windpipe's shelf (the Shrine's brief, item 7: lit treads, shaded risers):
        the monks' old steps, rough, worn up the middle; its upper 300 a cutting in the saddle, its lower 400 standing
        on the shelf. Eight treads (the scale pass: six were 67 a rise, more than STYLE.md's 55 to 65). (18 wider each side than the plan's walkable strip: the audit found the cutting's west wall over
        the legs of whoever climbs along it.)"""
        K.rock_steps(self.mb, np.random.default_rng(317061), SP.STAIR[1], SP.STAIR[0], H_SHELF, HS, FLIGHT_HW, steps=8, dress=0.15, wear=0.75, stripe=0.4, kerb=None, cut_to=HS,
                     cut_from=380.0)
        # the end of the wall on its west side, where the drop's lip and the face come together: a pier of the bed, square
        rng, um = self.rng(94), (LIP_U + float(SP.STAIR_U) - FLIGHT_HW) / 2
        edges = np.array([-14.0, 96.0, 176.0, 282.0, 352.0, HS + 6.0])
        mid = [F(um + rng.uniform(-3, 3), -16.0 + rng.uniform(-6, 6)) for _ in edges[1:]]
        K.stones(self.mb("rock", piece), [(q[0], q[1], (h0 + h1) / 2) for q, h0, h1 in zip(mid, edges[:-1], edges[1:])],
                 [(96.0 + rng.uniform(-4, 6), 132.0 + rng.uniform(-10, 10), h1 - h0 - 5.0) for h0, h1 in zip(edges[:-1], edges[1:])],
                 float(np.arctan2(FD[1], FD[0])) + rng.normal(0, 0.03, len(mid)), B.pick(rng, K.LIME_BEDS, len(mid), 0.04), rng, chip=0.07, top=1.05)

    @_other_side
    def cleft(self, *, beds=None, piece=0):
        """THE WINDPIPE'S MOUTH: a slot running due north into the saddle from the face, its walls in the face's own beds
        going dark as they go in, its floor the shelf's bed, and over it THE BROW (the scale pass): an outcrop each side
        of it standing up through the saddle's rim and a slab wedged across them, its underside ``SP.BROW_H`` over the
        shelf. The saddle is 400 over the shelf and a person is 530, so without the brow whoever stood in the mouth stood
        a head taller than it, before a black slot with no top. ``piece`` the brow's pass index."""
        rng = np.random.default_rng(317062)
        black = B.hexc("#020203")        # (at #15161a the sky's fill made the slot a saturated blue panel in the game's frame)
        x0, x1, mid = float(SP.CLEFT_X0), float(SP.CLEFT_X1), float(SP.MOUTH[0])
        far_n = float(SP.CLEFT_END) + 150.0

        def dark(n):
            """How far gone into the dark, by how far in (the brief: black a few steps in)."""
            return sm((np.asarray(n, float) - (float(SP.MOUTH[1]) + 30.0)) / 300.0)
        for line in ([(x0, float(SP.face_z(x0)) - 30.0), (x0, far_n)], [(x1, far_n), (x1, float(SP.face_z(x1)) - 30.0)]):
            st = (beds or K.gale_strata)(rng, HS - H_SHELF + 30.0, far_n - float(SP.face_z(x0)), z0=H_SHELF - 14.0,
                                         **dict(BED, band=(90.0, 240.0), crack_step=10.0, flutes=0.2, proud=0.1))
            tmp = B.MB()
            K.cliff(lambda _m, _p=0: tmp, rng, line, H_SHELF - 14.0, HS, side="right", st=st, batter=0.1, relief=12.0, facets=(160.0, 380.0), corner=10.0, lichen=0.05,
                    streaks=0.8, pin_top=30.0)
            V, C = np.concatenate(tmp.V).astype(float), np.concatenate(tmp.C).astype(float)
            d = dark(V[:, 1])[:, None]
            self.mb("rock").add(V, C * (1 - d) + black * d, quads=np.concatenate(tmp.Q), uv=np.concatenate(tmp.UV), smooth=True)

        def floor_col(X, N):
            c, g = K.limestone_floor(X, N, seed=7, turn=16.0, pale=0.1, joints=0.9)
            d = dark(N)[..., None]
            return (c * 0.9) * (1 - d) + black * d, g
        K.plan_floor(self.mb, [(x0 - 12.0, float(SP.face_z(x0)) - 70.0), (x1 + 12.0, float(SP.face_z(x1)) - 70.0), (x1 + 12.0, far_n), (x0 - 12.0, far_n)],
                     lambda X, N: H_SHELF - 2.0 - 9.0 * floor_col(X, N)[1], lambda X, N: floor_col(X, N)[0], step=12.5)
        # the Windpipe: nothing behind the slot's end but the dark; and dark over the slot behind the slab, so no sight
        # line comes down through the open saddle
        A.box(self.mb("dark"), (mid, far_n + 30.0, 180.0), (x1 - x0 + 76.0, 30.0, 400.0), black)
        # the brow's two feet, from the shelf up; the west one stands a little lower, as a bed breaks
        bw, be = [tuple(p) for p in SP.BROW_W], [tuple(p) for p in SP.BROW_E]
        lintel = float(H_SHELF + SP.BROW_H)
        self.outcrop(91, [bw[3], bw[0], bw[1], bw[2]], H_SHELF - 14.0, lintel + 12.0, beds=beds, piece=piece)
        self.outcrop(92, [be[3], be[0], be[1], be[2]], H_SHELF - 14.0, lintel + 8.0, beds=beds, piece=piece)
        # the slab across them, one bed of the cliff, lying a little out of the face's line
        p0, p1 = np.array([x0 - 128.0, float(SP.face_z(x0 - 128.0))]), np.array([x1 + 118.0, float(SP.face_z(x1 + 118.0))])
        d = K.unit(p1 - p0)
        out = np.array([d[1], -d[0]])
        q = [p0 - out * 150.0, p0 + out * 6.0 + d * 24.0, p0 + (p1 - p0) * 0.45 + out * 34.0, p1 + out * 16.0, p1 - out * 118.0 - d * 20.0]
        self.outcrop(93, [q[4], q[3], q[2], q[1], q[0]], lintel, lintel + 118.0, beds=beds, piece=piece, batter=0.05, relief=14.0, under=black * 2.0,
                     strata=dict(band=(50.0, 74.0), proud=0.0))
        return {"lintel": lintel, "slab": (p0, p1), "mid": np.array([mid, float(SP.MOUTH[1]), lintel])}

    @_other_side
    def shrine_roof(self, rng):
        """THE SHRINE's plinth, posts, roof and cairn, at the size both rooms draw it (the scale pass: a person of 530
        looks in under its eave; before, the eave stood at the shoulder and the offerings at the shin)."""
        sh = K.roofed_shrine(self.mb, rng, (float(SP.SHRINE[0]), SHRINE_N, HS), SHRINE_HALF, **SHRINE_SIZE)
        K.cairn(self.mb, rng, sh["at"](0.0, 84.0), height=275.0, r=104.0, rag=False, colours=K.MONK_STONE)
        return sh

    def court_colour(self, X, N, court=True):
        """The saddle's floor: (colour for 'paving' with uv.x 0, its height below the saddle's level, how worn)."""
        worn = np.clip(1 - (np.minimum.reduce([K.path_dist(X, N, w) for w in WAYS]) - 60.0) / 190.0, 0, 1) * (0.6 + 0.8 * B.fbm(X / 210.0, N / 210.0 + 7, 2, 23))
        worn = np.clip(worn, 0, 1)
        # the bare bed: the path's limestone, its joints darkened into the terrace's clean colour (the Long Ledge's shelf)
        _c, g0 = K.limestone_floor(X, N, worn=worn, seed=19, turn=-22.0, joints=0.7)
        bare = K.lerp(K.floor_colour(X, N, worn=worn), K.col("rock_crack") * 1.3, (0.5 * g0)[..., None]) * 0.94
        zb = -14.0 - 9.0 * g0 + 8.0 * (B.fbm(X / 240.0, N / 240.0 + 3, 2, 61) - 0.5)
        if not court:
            return bare * 0.93, zb, worn
        sx, sn = SP.SHRINE[0], SP.SHRINE_FRONT

        def keep(xc, nc):
            d = np.hypot((xc - sx) * 0.8, nc - sn + 150.0)              # from the shrine's front
            k = 1.0 - sm((d - 420.0) / 760.0)
            k = k * (1.0 - 0.8 * sm((xc + 260.0) / 330.0))              # gone toward the prow
            k = k * (0.55 + 0.9 * B.fbm(xc / 700.0 + 3.0, nc / 700.0, 2, 47))   # in patches
            return np.clip(k * 1.25, 0, 1)
        c, g, rise, there = K.old_court(X, N, keep, size=(400.0, 290.0), turn=4.0, worn=worn, tones=0.08, seed=11)
        t = there[..., None]
        return K.lerp(bare, c, t) * 0.93, K.lerp(zb, rise - 6.0 * g, there), worn

    def _near_floors(self, court):
        near, se, massif = self.faces["near"], self.faces["se"], self.faces["massif"]
        lip = near.line + OVER * near.nrm
        tops = near_top(near.line[:, 0], near.line[:, 1])
        i_a = int(np.argmin(np.hypot(near.line[:, 0] - F(LIP_U, 0.0)[0], near.line[:, 1] - F(LIP_U, 0.0)[1])))      # where the lip goes down to the shelf
        i_b = int(np.argmin(np.hypot(near.line[:, 0] - F(930.0, 0.0)[0], near.line[:, 1] - F(930.0, 0.0)[1])))      # and comes back up
        i_c = int(np.argmin(np.hypot(near.line[:, 0] - (HEAD[0] + 170.0), near.line[:, 1] - HEAD[1])))                # the gorge's head
        # the saddle: the lip from the west to the shelf's corner, the face's top edge, the lip on round the prow and north
        se_top = se.line - se.nrm * (0.08 * (HS - H_SHELF) - OVER)
        back = K.offset_line(MASSIF[:8], 150.0)                    # 150 under the massif's foot
        deep = [(p[0] - 0.0, p[1]) for p in back[::-1]]
        u_se = fu(se.line[:, 0], se.line[:, 1])
        poly = [tuple(p) for p in lip[:i_a]] + [tuple(p) for p in se_top[(u_se > LIP_U + 4.0) & (u_se < 925.0)]] + [tuple(p) for p in lip[i_b + 2:i_c]] + deep
        nb = self.parts["niche"]
        cut = SP.CLEFT_X0 - 40.0, SP.CLEFT_X1 + 40.0
        holes = [[(cut[0], float(SP.face_z(cut[0])) - 60.0), (cut[1], float(SP.face_z(cut[1])) - 60.0), (cut[1], SP.CLEFT_END + 40.0), (cut[0], SP.CLEFT_END + 40.0)],
                 [F(SP.STAIR_U - FLIGHT_HW, -300.0), F(SP.STAIR_U + FLIGHT_HW, -300.0), F(SP.STAIR_U + FLIGHT_HW, 40.0), F(SP.STAIR_U - FLIGHT_HW, 40.0)]]

        def col_z(X, N):
            c, z, w = self.court_colour(X, N, court)
            # grit and dust along the wall's foot, and the niche's floor: the bed, bare
            wd = K.path_dist(X, N, MASSIF)
            gr = np.clip(1 - (wd - 12.0) / 70.0, 0, 1) * (0.45 + 0.9 * B.fbm(X / 17.0 + 3, N / 17.0, 2, 37))
            return c * (1 - 0.2 * np.clip(gr, 0, 1))[..., None], z, w
        K.plan_floor(self.mb, poly, lambda X, N: HS + col_z(X, N)[1], lambda X, N: col_z(X, N)[0], holes=holes if self._cuts else [], step=12.5, mat="paving",
                     uv=lambda X, N: np.stack([np.zeros(np.shape(X)), 0.6 * col_z(X, N)[2]], -1))
        # the niche's floor (under the overhang, behind the massif's foot line)
        K.plan_floor(self.mb, [(nb["x0"] - 60.0, nb["mouth"] - 30.0), (nb["x1"] + 60.0, nb["mouth"] - 30.0), (nb["x1"] + 60.0, nb["back"] + 120.0),
                               (nb["x0"] - 60.0, nb["back"] + 120.0)],
                     lambda X, N: HS - 16.0 + 10.0 * (B.fbm(X / 200.0, N / 200.0, 2, 53) - 0.5), lambda X, N: K.limestone_floor(X, N, seed=43, joints=0.9)[0] * 0.9,
                     step=25.0)
        # the lower shelf: bare bed, a little damp and dark along the face's foot
        shelf = [tuple(p) for p in lip[i_a + 2:i_b - 1]] + [F(960.0, -130.0), F(LIP_U - 30.0, -130.0)]

        def shelf_col(X, N):
            w = np.clip(1 - (K.path_dist(X, N, [F(150.0, 400.0), F(520.0, 330.0), F(830.0, 260.0)]) - 50.0) / 150.0, 0, 1)
            c, g = K.limestone_floor(X, N, worn=w, seed=7, turn=16.0, pale=0.2, joints=0.9)
            ft = np.clip(1 - (fv(X, N) - 10.0) / 80.0, 0, 1) * (0.5 + 0.8 * B.fbm(X / 19.0, N / 19.0 + 5, 2, 41))
            return c * (1 - 0.2 * np.clip(ft, 0, 1))[..., None], g
        K.plan_floor(self.mb, shelf, lambda X, N: H_SHELF - 10.0 * shelf_col(X, N)[1], lambda X, N: shelf_col(X, N)[0], step=12.5)

    # ---- THE FAR SIDE
    def far_rock(self, *, high=None, steps=None, hang=None, high_face=None, faces=None, floor=None):
        """The far side's rock and plain floors (see the module's docstring). ``high``: bedding arguments over ``BED``
        for the high wall behind the bank (None = as the Shrine's finals drew it; the Watch Steps' frames from its top
        landing are half this wall, and it gives the massif's thin unjointed beds). ``steps``: arguments over the long
        flight's ``kit.rock_steps`` call (None = as the Shrine's finals drew its foot), and 'drop': how far under the
        walkmesh's ramp the whole flight is cut (the Watch Steps: more, thinner treads, a kerb). ``hang``: keywords over
        the far lip's hanging face's ``_hanging`` call (None = as the Shrine's finals drew it; the Watch Steps' polish: its
        hard beds on a finer mesh, the same beds at the same heights). ``high_face``: keywords over the high wall's
        ``_standing`` call (None = as the Shrine's finals drew it; the Watch Steps' second polish: ``beds``, ``step``).
        ``faces``: {'rim' | 'bank': keywords over that face's ``_standing`` call} (None = as the Shrine's fourth pass drew
        them; the Shrine's stronger pass: square slabs). ``floor``: ``stone_floor``'s changes for the rim's, the
        ledge's and the bank top's floors (None = as the Shrine draws them; the Watch Steps' stronger pass: plainer joints, a weathered tone)."""
        fk = faces or {}
        far = self._hanging("far", 11, FAR_LIP, far_top, **(hang or {}))
        # the rim's face over the winch ledge, as far east as the winch flight's cutting
        fl = WINCH_FLIGHT[0][0] - 130.0                           # the winch flight's west side
        self._standing("rim", 12, [(FAR_LIP[7][0] - 60.0, LEDGE_N), (fl + 4.0, LEDGE_N)], H_LEDGE, H_RIM, batter=0.06, relief=26.0, facets=(240.0, 600.0),
                       pin_top=40.0, strata=dict(band=(90.0, 240.0), crack_step=14.0, flutes=0.2), **fk.get("rim", {}))
        bank = self._standing("bank", 13, FAR_BANK, H_RIM, BANK, batter=0.14, relief=70.0, pin_top=50.0, strata=dict(band=(110.0, 300.0), crack_step=14.0),
                              **fk.get("bank", {}))
        self._standing("high", 14, FAR_HIGH, BANK - 10.0, TOP, benches=(1560.0,), bench_w=(80.0, 200.0), strata=high, **(high_face or {}))
        # the Watch Steps: the long flight climbing east from the rim (its first treads are at the Shrine's right edge:
        # the brief's "a post, a stair, and a gorge between"). Dressed and swept; the deserters' whitewash on its
        # nosings and its kerb are the Watch Steps' pass's to add
        skw = dict(steps or {})
        sdrop = float(skw.pop("drop", 0.0))
        K.rock_steps(self.mb, self.rng(15), STEPS[0], STEPS[1], H_RIM - sdrop, H_TOP - sdrop, float(WP.STEPS_HW),
                     **dict(dict(dress=0.9, wear=0.4, kerb=None, cut_to=H_TOP, cut_from=X_WALL - STEPS[0][0] - 20.0), **skw))
        # the floors, plain: the path along the lip from the gorge's head to the rim, the rim, the ledge, the bank's top
        lip = far.line + OVER * far.nrm
        tops = far_top(far.line[:, 0], far.line[:, 1])
        k_r = np.nonzero(tops > H_LEDGE + 1.0)[0]
        rim_edge = [tuple(p) for p in lip[k_r[0]:k_r[-1] + 1]]
        rim_face = self.faces["rim"]
        rim_top = rim_face.line - rim_face.nrm * (0.06 * (H_RIM - H_LEDGE) - OVER)
        inner = K.offset_line(FAR_BANK, 150.0)                    # under the bank's foot
        # the winch flight's cutting is left out of the rim's floor
        wf0, wf1 = WINCH_FLIGHT
        hole = [(wf0[0] - 130.0, LEDGE_N - 40.0), (wf0[0] + 130.0, LEDGE_N - 40.0), (wf0[0] + 130.0, wf0[1]), (wf0[0] - 130.0, wf0[1])]
        poly = rim_edge + [tuple(p) for p in rim_top[1:]] + [(X_LEDGE_E + OVER, LEDGE_N - 3.0), (X_WALL + 60.0, RIM[10][1] - 3.0), (X_WALL + 60.0, Z_BANK + 150.0)] + \
               [tuple(p) for p in inner[::-1]]

        def rim_col(X, N):
            way = [(p[0] + WIDER[0], p[1] + WIDER[1]) for p in ((600.0, 3300.0), (700.0, 2300.0), (860.0, 1000.0), (1010.0, -200.0), (1130.0, -960.0), (1560.0, -620.0))]
            w = np.clip(1 - (K.path_dist(X, N, way) - 50.0) / 170.0, 0, 1)
            c, g = stone_floor(X, N, floor, worn=0.6 * w, seed=31, turn=12.0, pale=0.35, joints=0.9)
            return c, g
        K.plan_floor(self.mb, poly, lambda X, N: H_RIM - 10.0 * rim_col(X, N)[1], lambda X, N: rim_col(X, N)[0], holes=[hole], step=16.0)
        k_l = np.nonzero(tops < H_LEDGE + 1.0)[0]
        ledge = [tuple(p) for p in lip[k_l[0] + 1:k_l[-1] - 3]] + [(X_LEDGE_E + OVER, LEDGE_N + 110.0), (FAR_LIP[7][0] - 20.0, LEDGE_N + 110.0)]

        def ledge_col(X, N):
            c, g = stone_floor(X, N, floor, seed=37, turn=-8.0, pale=0.3, joints=0.9)
            ft = np.clip(1 - (LEDGE_N - N - 8.0) / 70.0, 0, 1) * (0.5 + 0.8 * B.fbm(X / 19.0, N / 19.0 + 5, 2, 43))
            return c * (1 - 0.18 * np.clip(ft, 0, 1))[..., None], g
        K.plan_floor(self.mb, ledge, lambda X, N: H_LEDGE - 10.0 * ledge_col(X, N)[1], lambda X, N: ledge_col(X, N)[0], step=16.0)
        # the bank's top (the hollow's level) back under the high wall, and the gorge's head behind both lips
        bank_top = bank.line - bank.nrm * (0.14 * (BANK - H_RIM) - OVER)
        K.plan_floor(self.mb, [tuple(p) for p in bank_top] + [tuple(p) for p in K.offset_line(FAR_HIGH[:6], 150.0)[::-1]],
                     lambda X, N: BANK - 4.0 + 12.0 * (B.fbm(X / 260.0, N / 260.0, 2, 57) - 0.5), lambda X, N: stone_floor(X, N, floor, seed=41, joints=0.8, pale=0.4)[0],
                     step=25.0)
        K.plan_floor(self.mb, [(HEAD[0] + dx, HEAD[1] + dn) for dx, dn in ((-130.0, -140.0), (470.0, -300.0), (870.0, -260.0), (750.0, 640.0), (-150.0, 590.0))],
                     lambda X, N: (HS + H_RIM) / 2 - 8.0 + 14.0 * (B.fbm(X / 200.0, N / 200.0, 2, 59) - 0.5), lambda X, N: K.limestone_floor(X, N, seed=47, joints=0.8)[0] * 0.92,
                     step=25.0)
        return self.faces

    def far_east(self, *, east=None, top=None, hang=None, floor=None):
        """The Watch Steps' own east part, PLAIN (not seen from the Shrine: that room's pass may redraw all of it): the
        rim's front lip and the top landing's hanging to the Mist, the top landing's west wall over the rim, the top
        landing's floor, and the winch flight as plain cut steps. ``east``: bedding arguments over ``HANG`` for the big
        hanging face (the Watch Steps' brief: built in beds and joints); ``top``: that face's top as a function (x, n),
        ``east_top`` when None; ``hang``: more keywords over its ``_hanging`` call (``step``, ``beds``); ``floor``:
        ``stone_floor``'s changes for the top landing's floor (None = as before)."""
        self._hanging("east", 21, FAR_EAST, east_top if top is None else top, strata=east, **(hang or {}))
        s0, s1 = STEPS

        def keep_w(x, n, h):
            return ~((np.abs(n - s0[1]) < float(WP.STEPS_HW) + 4.0) & (h > H_RIM + (H_TOP - H_RIM) * (X_WALL - s0[0]) / (s1[0] - s0[0]) - 30.0))
        self._standing("topw", 22, [(X_WALL, RIM[10][1] - 30.0), (X_WALL, Z_BANK + 60.0)], H_RIM, H_TOP, side="left", batter=0.05, relief=22.0, facets=(240.0, 600.0),
                       pin_top=40.0, keep=keep_w, strata=dict(band=(90.0, 240.0), crack_step=14.0, flutes=0.2))
        east = self.faces["east"]
        lip = east.line + OVER * east.nrm
        k_t = np.nonzero(east_top(east.line[:, 0], east.line[:, 1]) > H_RIM + 1.0)[0]
        top_n = from_watch((0.0, WP.TOP_N))[1]
        hole = [(X_WALL - 10.0, s0[1] - WP.STEPS_HW), (s1[0], s0[1] - WP.STEPS_HW), (s1[0], s0[1] + WP.STEPS_HW), (X_WALL - 10.0, s0[1] + WP.STEPS_HW)]
        K.plan_floor(self.mb, [tuple(p) for p in lip[k_t[0] + 2:]] + [(4600.0 + WIDER[0], top_n + 200.0), (X_WALL + 0.05 * (H_TOP - H_RIM) - OVER, top_n + 200.0),
                               (X_WALL + 0.05 * (H_TOP - H_RIM) - OVER, RIM[10][1])],
                     lambda X, N: H_TOP - 10.0 * stone_floor(X, N, floor, seed=61, joints=0.9)[1], lambda X, N: stone_floor(X, N, floor, seed=61, pale=0.4, joints=0.9)[0],
                     holes=[hole], step=16.0)
        # the winch flight (ledge -> rim): plain steps cut in the rock (the Watch Steps themselves are in far_rock)
        K.rock_steps(self.mb, self.rng(24), WINCH_FLIGHT[1], WINCH_FLIGHT[0], H_LEDGE, H_RIM, 130.0, dress=0.4, wear=0.5, kerb=None, cut_to=H_RIM,
                     cut_from=LEDGE_N - WINCH_FLIGHT[1][1] - 20.0)
        return self.faces

    # ---- THE BRIDGE, this side
    @_other_side
    def near_bridge(self, *, post_height=(560.0, 640.0)):
        """The Shrine's bridgehead (its brief, item 5): the two anchor posts the monks carved (``kit.carved_post``: a
        bird's head on each, looking out east over the gorge, in profile to both cameras; pale lashings), the stub of the deck with its broken planks,
        the deck hanging into the gorge like a ladder from the stub's end, the two cut hand-ropes fallen across the
        stub and trailing off it, and UNDER the stub the iron pulley on its bracket, its wheel black with grease.
        ``post_height`` (south, north): from the Shrine's camera the two posts stand one behind the other, and at one
        height their two heads were one post with two heads; the far one is the taller.
        Returns {'posts': [south, north] (``carved_post``'s), 'stub', 'pulley' (``kit.pulley``'s: 'top' and 'bottom'
        are where the cables leave it), 'deck_ends'}."""
        rng = self.rng(31)
        mb = self.mb
        bd = K.unit(np.array([FAR_POST[0] - PMID[0], FAR_POST[1] - PMID[1]]))      # along the bridge
        posts = []
        for key, (x, n), ph in zip(("post_s", "post_n"), POSTS, post_height):
            posts.append(K.carved_post(mb, rng, (x, n, HS), ph, r=(44.0, 40.0), beak=(1.0, -0.2), piece=self.pieces[key]))
        hw = (POSTS[1][1] - POSTS[0][1]) / 2 - 26.0
        stub = K.bridge_stub(mb, rng, tuple(PMID), tuple(PMID + bd * STUB_OUT), hw, HS - 4.0, broken=50.0, root=64.0, keep=0.55)
        e0 = stub["at"](stub["length"], -hw, -22.0)
        e1 = stub["at"](stub["length"], hw, -22.0)
        ends = K.hanging_walkway(mb, rng, e0, e1, 960.0, keep=0.74, swing=(110.0, 46.0), twist=58.0, step=86.0)
        # the cut hand-ropes: each still fast to its post's upper lashing, fallen down the post, lying across the stub
        # (a rope on the floor is a decal) and trailing off its end, cut clean
        for j, (p, (x, n), ln) in enumerate(zip(posts, POSTS, (640.0, 430.0))):
            side = -1.0 if j == 0 else 1.0
            a = p["at"](0.76 * post_height[j]) + np.array([p["r"](0.76 * post_height[j]) + 6.0, 0.0, 0.0])
            K.rope_run(mb, rng, [a, a + np.array([16.0, 4.0 * side, -210.0]), np.array([x + 58.0, n + 8.0 * side, HS + 12.0])], r=6.0, piece=self.pieces["post_s" if j == 0 else "post_n"])
            lie = [np.array([x + 58.0, n + 8.0 * side, HS + 5.0]), stub["at"](40.0, side * (hw - 24.0), 6.0), stub["at"](stub["length"] - 30.0, side * (hw - 6.0), 6.0)]
            K.rope_run(mb, rng, lie, r=6.0)
            K.cut_rope(mb, rng, stub["at"](stub["length"] + 14.0, side * (hw + 2.0), -30.0), ln, r=6.0, sway=0.16, lead=[lie[-1], stub["at"](stub["length"] + 6.0, side * (hw - 2.0), 4.0)])
        # the pulley, under the bridgehead: its bracket bolted into the prow's east face under the lip, below the south
        # post and south of the stub's beams (the deck hangs from the stub's end: a wheel under the stub's middle stood
        # inside it), its wheel in the plane of the cables' run to the winch: a camera that looks north sees its whole
        # round face, and the Shrine's look-at spot on the shelf is right under it
        near = self.faces.get("near")
        pn = PS + 44.0
        root = on_face(near, PE, pn, HS - 255.0, out=2.0)[0] if near is not None else np.array([PE, pn, HS - 255.0])
        roll = self._roller_mid()
        run = K.unit(np.array([roll[0] - (root[0] + 64.0), roll[1] - root[1]]))
        pul = K.pulley(mb, rng, root, (1.0, 0.0), run=tuple(run), reach=64.0, wheel=66.0, thick=30.0)
        # the camp's rope made fast to the monks' timber: a dark lashing round the stub's beam over the bracket
        K.rope_lashing(mb, rng, stub["at"](46.0, -(hw - 46.5), -61.0), 52.0, turns=5, rope=6.0, axis=(bd[0], bd[1], 0.0), colour=K.col("rope_tar"), tail=70.0)
        self.parts.update(posts=posts, stub=stub, pulley=pul, deck_ends=ends)
        return self.parts

    # ---- THE BRIDGE, the far side
    def far_bridge(self, *, post_height=600.0, notches=((1.0, 0.1), 250.0, 400.0, 6)):
        """The Watch Steps' bridge end (its brief, item 1): the far anchor post, the near ones' twin (the bird looks
        back west over the gorge), a cluster of AXE NOTCHES on its east face at chest height, its two ropes cut
        square below them and hanging down the gorge's face; and the sill stone flush in the rim where the deck landed.
        ``notches``: ``carved_post``'s (plan direction, low, high, count); the default is the Shrine's finals' (due east: the
        Watch Steps' camera looks north along that face and turns them a little toward itself).
        Returns {'far_post': ``carved_post``'s}."""
        rng = self.rng(41)
        mb = self.mb
        pc = self.pieces["far_post"]
        bd = K.unit(np.array([PMID[0] - FAR_POST[0], PMID[1] - FAR_POST[1]]))      # back along the bridge
        post = K.carved_post(mb, rng, (FAR_POST[0], FAR_POST[1], H_RIM), post_height, r=(44.0, 40.0), beak=(-1.0, -0.2), notches=notches, piece=pc)
        far = self.faces.get("far")
        for f, ln, dn in ((0.27, 520.0, -30.0), (0.76, 380.0, 34.0)):
            a = post["at"](f * post_height) + np.array([-post["r"](f * post_height) - 6.0, dn * 0.3, 0.0])
            lipx = float(np.interp(FAR_POST[1] + dn, [-1250.0, -1100.0, -300.0], [990.0, 1000.0, 930.0])) if far is None else float(on_face(far, FAR_POST[0] - 80.0, FAR_POST[1] + dn, H_RIM - 2.0)[0][0])
            over = np.array([lipx - 10.0, FAR_POST[1] + dn, H_RIM + 8.0])
            K.rope_run(mb, rng, [a, (a + over) / 2 - UP * 0.25 * (a[2] - over[2]), over + np.array([22.0, 0.0, 2.0])], r=6.5, piece=pc)
            K.cut_rope(mb, rng, over + np.array([-26.0, 0.0, -24.0]), ln, r=6.5, wind=(-0.5, 0.3, 0.0), sway=0.04, clean=True, lead=[over + np.array([22.0, 0.0, 2.0]), over])
        # the sill stone: one dressed slab let into the rim, flush, worn hollow by the deck's end
        K.stones(mb("dressed"), [(SILL[0], SILL[1], H_RIM - 17.0)], [(200.0, 260.0, 40.0)], [0.07], B.pick(rng, K.MONK_STONE, 1, 0.04) * 0.97, rng, chip=0.06, top=1.06)
        self.parts["far_post"] = post
        return self.parts

    # ---- THE DESERTERS' RIGGING
    def _roller_mid(self):
        far = self.faces.get("far")
        x = float(on_face(far, FAR_LIP[8][0], WINCH[1], H_LEDGE - 2.0)[0][0]) if far is not None else 985.0
        return np.array([x + 26.0, WINCH[1], H_LEDGE])

    def rigging(self, *, basket_at=0.72, sag=0.2, span_tag=None):
        """The deserters' cableway (the Watch Steps' brief, item 3; the Shrine's, item 1): the *Thistle*'s capstan as
        a winch on the ledge (``kit.capstan_winch``: its drum's axle north-south as the plan has it, its head and bars
        at the south end, toward both cameras), shored into the rock under the rim; the roller at the lip; THE TWO
        TARRED CABLES: one loop, over the pulley under the Shrine's stub and back, wound on the drum; the basket
        (``kit.plank_basket``) on the upper cable ``basket_at`` of the way across from the pulley (near the far
        side); and by the winch tonight's load: two grain sacks, an oil jar sealed with wax, a coil of dark rope.
        ``span_tag``: None (as the Shrine's finals before its fourth polish, and the Watch Steps) or a suffix that the two
        cables' spans across the gorge and the basket put on their material names (``rope`` -> ``rope<tag>``, and the
        basket's ``paint``, ``wood``, ``metal``, ``cloth``), so the scene can keep them from throwing shadows: the
        Shrine's fourth polish (from the lower shelf the basket's and the cables' shadows were navy blocks and lines on
        the far ledge's sunlit foot). Needs ``near_bridge`` (the pulley) first. Returns the parts."""
        rng = self.rng(51)
        mb = self.mb
        smb = mb if span_tag is None else (lambda mat, piece=0: self.mb(mat + span_tag, piece))
        shore = [np.array([WINCH[0] + sx * 170.0, LEDGE_N + 8.0, H_LEDGE + 330.0]) for sx in (-1.0, 1.0)]
        w = K.capstan_winch(mb, rng, (WINCH[0], WINCH[1], H_LEDGE), axis=(0.0, 1.0), drum=(72.0, 176.0), axle=150.0, head=-1.0, bars=6, bar=140.0, cables=(-45.0, 45.0),
                            brace_to=[None, None])
        for sx, q in zip((-1.0, 1.0), shore):                     # the shores from the north trestle's head into the rock under the rim
            K.timber(mb("wood"), [np.array([WINCH[0] + sx * 30.0, WINCH[1] + 70.0, H_LEDGE + 190.0]), q], 24.0, 28.0, B.pick(rng, K.RIB, 1, 0.05)[0] * 0.9, rng=rng)
            A.box(mb("metal"), q, (38.0, 30.0, 30.0), B.pick(rng, K.IRON, 1, 0.05)[0])
        rm = self._roller_mid()
        top = K.cable_roller(mb, rng, (rm[0], rm[1] - 112.0), (rm[0], rm[1] + 112.0), H_LEDGE, r=26.0, stake=118.0)
        pul = self.parts.get("pulley")
        rolls = [np.array([rm[0], rm[1] + dn, top + 6.0]) for dn in (-45.0, 45.0)]
        cab = []
        if pul is not None:
            for key, roll, lead in zip(("bottom", "top"), rolls, w["lead"]):
                a = np.asarray(pul[key], float)
                cab.append(K.tarred_rope(smb, rng, a, roll, sag=sag * (0.8 if key == "bottom" else 1.0), r=6.5))
                K.tarred_rope(mb, rng, roll, lead, sag=0.02, r=6.5)
            # the loop round the wheel: the rope's turn over the sheave, on the side away from the winch
            hub, ax, rn = pul["hub"], pul["axis"], np.array([pul["run"][0], pul["run"][1], 0.0])
            ang = np.linspace(math.pi / 2, 3 * math.pi / 2, 11)
            B.tube(mb("rope"), hub + (np.cos(ang)[:, None] * rn + np.sin(ang)[:, None] * UP) * 72.0, 6.5, B.pick(rng, K.TAR, 1, 0.05)[0], sides=5, cap=False, rng=rng)
            # the basket, on the upper cable
            up_ = np.asarray(cab[1], float)
            arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(up_, axis=0), axis=1))])
            run = K.unit(np.array([rolls[1][0] - pul["top"][0], rolls[1][1] - pul["top"][1]]))
            hang = [np.array([np.interp(basket_at * arc[-1] + d, arc, up_[:, i]) for i in range(3)]) for d in (-136.0, 136.0)]
            mid = (hang[0] + hang[1]) / 2
            bk = K.plank_basket(smb, rng, (mid[0], mid[1], min(hang[0][2], hang[1][2]) - 36.0 - 130.0 - 120.0), size=(210.0, 150.0, 120.0), yaw=math.atan2(run[1], run[0]),
                                spreader=(1.3, 130.0), hang=hang, pink=0.45)
            self.parts["basket"] = bk
        # tonight's load, at the ledge's back by the winch (inside the plan's cut: nobody walks there)
        sack = []
        for (dx, dn, yaw, lying) in ((165.0, 62.0, 0.25, False), (232.0, 44.0, -0.2, False)):
            sack.append(K.grain_sack(mb, rng, (WINCH[0] + dx, WINCH[1] + dn, H_LEDGE), size=(112.0, 84.0, 142.0), yaw=yaw, lying=lying))
        K.sealed_jar(mb, rng, (WINCH[0] + 215.0, WINCH[1] - 40.0, H_LEDGE), h=150.0)
        tar = B.pick(rng, K.TAR, 1, 0.05)[0]
        for j in range(4):                                       # a coil of dark rope
            B.tube(mb("rope"), K._ring_pts((WINCH[0] + 118.0, WINCH[1] - 86.0, H_LEDGE + 9.0 + 13.0 * j), UP, 62.0 - 3.0 * j, 17), 8.5, tar * (0.9 + 0.05 * j), sides=5,
                   cap=False, rng=rng)
        self.parts.update(winch=w, roller=rolls, cables=cab)
        return self.parts

    # ---- THE MIST
    def mist(self, *, value=MIST_VALUE, wisp=False, banks=True, gorge=1.0, sea=None):
        """The Mist in the gorge's floor and under every lip: ONE sea at ``NEAR`` (small puffs: it is seen from 6,000
        off). IN THE OPEN it is the campaign's Mist, held level and plain where each face goes into it (the faces fade
        by height: ``FADE_Z``). BETWEEN THE GORGE'S WALLS (``in_gorge``) it is the gorge's Mist: STYLE.md's deep colour
        (``GORGE_BODY``), the same puffs drawn stronger (``GORGE_CREASE``, ``GORGE_PUFF``: a level dark surface
        between two walls is a canal), held plain only in a hand's breadth at each wall's foot, and ``banks``: mounds
        of it standing against both walls' feet. ``wisp`` True adds ``kit.mist_climb``'s plume up the gorge's east
        wall (the Shrine's brief, item 6). ``gorge`` scales the gorge's Mist alone (each room's grade lands it a little
        differently: the Watch Steps gives 1.1). ``sea``: {'crease', 'top', 'form', 'puff', 'swell', 'foot'} over the
        open sea's ``kit.mist_sea`` settings and the calm radius round a face's foot in the open (None = as the Shrine's
        fourth pass drew it: 0.2, 0.05, 0.2, (520, 230), ``SWELL``, 150); a deeper ``swell`` lowers the level so the
        surface meets the rock where it did. Needs the faces. Returns ``kit.mist_sea``'s."""
        rng = self.rng(61)
        sk = dict(sea or {})
        foot_r = float(sk.pop("foot", 150.0))
        swell = float(sk.pop("swell", SWELL))
        level = NEAR - K._FOOT * (swell - SWELL)
        puff = tuple(sk.pop("puff", (520.0, 230.0)))
        open_sea = dict(dict(crease=0.2, top=0.05, form=0.2), **sk)
        feet = []
        for key in ("near", "far", "east"):
            f = self.faces.get(key)
            if f is None:
                continue
            for sv in np.arange(0.0, float(f.s[-1]), 300.0):
                q, _n = f.at(sv, NEAR + 1.75 * SWELL)
                if -3400.0 < q[0] < 4400.0 + WIDER[0]:
                    g = float(in_gorge(np.asarray(q, float)[None, :])[0])
                    feet.append((float(q[0]), float(q[1]), foot_r - (foot_r - 45.0) * g))
        # the banks: mounds 160 to 280 across and 90 to 210 high, their middles 150 out from a wall's foot, at uneven
        # steps along both walls (drawn from a stream of their own, so the same banks stand in both rooms)
        towers = []
        if banks:
            rb = np.random.default_rng(self.seed + 6161)
            for line, side in ((GORGE_W, 1.0), (GORGE_E, -1.0)):                # walked north, the gorge is on this side's right and the far side's left
                P, sl = K._round_line(line, 40.0, 60.0)
                at = float(rb.uniform(150.0, 500.0))
                while at < sl[-1] - 300.0:
                    i = int(np.searchsorted(sl, at))
                    t = K.unit(np.append(P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)], 0.0))[:2]
                    out = np.array([t[1], -t[0]]) * side                       # into the gorge
                    c = P[i] + out * float(rb.uniform(120.0, 190.0))
                    towers.append((float(c[0]), float(c[1]), float(rb.uniform(160.0, 280.0)), float(rb.uniform(90.0, 210.0))))
                    at += float(rb.uniform(420.0, 1100.0))
        box = (-4600.0, -3400.0, 5000.0 + WIDER[0], 4300.0 + WIDER[1])
        if LAY == "watch":                                     # (its wide canvas sees further east, and its own lay puts the sea's south edge under its picture's foot)
            box = (-4600.0, -5200.0, 7200.0 + WIDER[0], 4300.0)
        kw = dict(eye=self.eye, swell=swell, puff=puff, step=45.0, feet=feet, towers=towers)
        state = rng.bit_generator.state
        tmp = B.MB()
        out = K.mist_sea(lambda _m, _p=0: tmp, rng, level, box, value=value, **open_sea, **kw)                       # the open sea, as the path draws it
        rng.bit_generator.state = state
        full = B.MB()
        K.mist_sea(lambda _m, _p=0: full, rng, level, box, crease=1.0, top=1.0, form=0.55, value=1.0, **kw)             # the SAME surface, its tones at full range
        V = np.concatenate(tmp.V).astype(float)
        C = np.concatenate(tmp.C).astype(float)
        m, dp, tp = K.col("mist"), K.col("mist_deep"), K.col("mist_top")
        d = np.concatenate(full.C).astype(float) - m[None, :]
        t_dn = np.clip(d @ (dp - m) / float((dp - m) @ (dp - m)), 0.0, 1.0)[:, None]      # how far a point is into a crease
        t_up = np.clip(d @ (tp - m) / float((tp - m) @ (tp - m)), 0.0, 1.0)[:, None]      # and onto a puff's top
        Cg = GORGE_BODY[None, :] * (1.0 + (GORGE_CREASE[None, :] - 1.0) * t_dn + (GORGE_PUFF[None, :] - 1.0) * t_up)
        Cg = np.minimum(Cg * gorge, 0.94 * value * m[None, :])                            # nowhere lighter than the open Mist
        g = in_gorge(V)[:, None]
        self.mb("mist").add(V, C * (1 - g) + Cg * g, quads=np.concatenate(tmp.Q), smooth=True)
        far = self.faces.get("far")
        if wisp and far is not None:
            wa, wb = (FAR_LIP[3][0] * 0.4 + FAR_LIP[4][0] * 0.6, FAR_LIP[3][1] * 0.4 + FAR_LIP[4][1] * 0.6), (FAR_LIP[3][0] * 0.34 + FAR_LIP[4][0] * 0.66, FAR_LIP[3][1] * 0.34 + FAR_LIP[4][1] * 0.66)
            a, _n = on_face(far, wa[0], wa[1], -1180.0, out=150.0)
            b, _n = on_face(far, wb[0], wb[1], -330.0, out=70.0)
            K.mist_climb(self.mb, rng, a, b, width=120.0, steps=10, colour=K.col("mist") * value)
        return out


def materials(MATS, value=MIST_VALUE):
    """The scene's material table with the gorge's rock in it: rock that goes into the Mist as the gorge draws it, and
    between the gorge's walls into the Mist a gorge holds (uv.x of 'rock'). Both scenes call it on ``K.materials()``."""
    MATS["rock"] = K.mat_limestone("rock", mist=K.col("mist") * value, far=GORGE_BODY)
    return MATS

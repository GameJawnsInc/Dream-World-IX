"""HG_ROOST (31708) -- Highgale Heights, the Roost. The ground plan.

The Gale Walk's way round comes out of the Windpipe here, on the far side of the buttress: the nesting cliffs of the
Stormroc, the giant bird the Burmecians call "the Wind's Mother" and the soldiers "Big Hen". Seen from the south
(camera "ext_wide", pitch 28, 768 x 448, scrolling sideways), a BOWL under the cliffs, open to the drop in front:

  - the BUTTRESS on the left, its face running diagonally from the front-left corner up into the back, facing south-east;
    low in it the Windpipe's MOUTH, a dark passage into the rock under a rock arch (front piece 10; to_windpipe). The
    passage runs in north-west, near the camera's line of sight; you come out of it into the bowl's front-left corner,
    the bowl opening to your north-east;
  - the HEN'S FLOOR (0), a broad floor of bare rock in the bowl, open ground for the bird battles and for the Stormroc,
    who lands in front of her nest (the marker ``stormroc``). Bones lie about on it; feathers;
  - the NESTING CLIFFS behind it, rising in shelves to the top of the picture, a nest on every shelf, the rock streaked
    white under them. Low on the back-left, on a knuckle of rock at the floor's edge, a nest woven with ALEXANDRIAN RED
    cloth among the blue and the sacking (the logic pass's clue). Out of the cliff at the back-right stands a PILLAR,
    and on it the Stormroc's GREAT NEST, timber and rope and whole banners woven in, a wrecked lift basket among them;
  - the front LIP over the drop, nests on knuckles just under it; the wind comes straight up the face, feathers hang in
    it. Out in the gorge at the front-right a PERCH, a spire standing up out of the drop with a nest on its top (in the
    plate: no floor lies behind it on the canvas. On the front-left lip, where it was first, its top covered the floor
    up to canvas row 300 and arrival 1 with it);
  - on the right the cliff steps down and the floor runs out along its foot: a rock shelf climbing east (0 -> 350) to
    the EAST LANDING (350), where the path goes on to the Watch Steps (to_watch, off the right edge). Below it the
    gorge's head falls away; past the low cliff behind it, the Mist sea far off.

(east, north) world units; north is into the picture, the camera is south. Camera "ext_wide": canvas row 447 is z
-2690, row 400 z -2330, row 300 z -1265, row 224 z 0, row 200 z +540; at z -1270 the picture is x -2800..+2800
wide, at z 0 x -3480..+3480. The mouth is about column 110, row 290; the floor lies rows ~210-400; the great nest about
column 480, rows 60-95; the east landing columns ~680-760, rows ~210-245.

The scene reads the shapes below (the face, the mouth, the floor's lip, the pillar, the shelf, the nests) through this
module, so the picture and the walkmesh cannot drift apart.
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hm  # noqa: E402

hm.use_our_rooms()
import planlib as L  # noqa: E402

P = L.Plan("roost")
P.notes = [
    "The Stormroc's nesting cliffs: a bowl of bare rock under shelves of nests, her great nest on a pillar; bones, feathers.",
    "Bird battles and the Stormroc herself on the open floor; the Windpipe's mouth on the left, the way east to the Watch Steps.",
]

H_FLOOR, H_EAST = 0.0, 350.0

# ---- the buttress's face: a straight line through the mouth, running north-north-east (60 degrees north of east) from
# the front-left corner up to the back cliffs. A point on it is F(u, v) = MOUTH_C + u * FD + v * FN: u along the face
# (north-east positive), v out of it into the bowl (south-east; negative = into the rock).
MOUTH_C = np.array([-2050.0, -1125.0])                   # the mouth's middle, on the face line
FD = np.array([math.cos(math.radians(60.0)), math.sin(math.radians(60.0))])
FN = np.array([FD[1], -FD[0]])                           # out of the face: south-east (yaw -30)


def F(u, v=0.0):
    p = MOUTH_C + FD * u + FN * v
    return (float(p[0]), float(p[1]))


FACE_U0, FACE_U1 = -1350.0, 1400.0                       # the face's two ends: off the front-left, at the back cliffs

# ---- the mouth: a passage into the rock under the arch, running in north-west, along the camera's line of sight within
# about 17 degrees (the line from the camera to the mouth runs 118 degrees from east, the passage 135), so its floor
# shows between its walls back to the dark and a walker in it is hidden by the arch, not drawn over a wall of the plate.
# Square to the face it would run in west-north-west and its own near wall would hide it: the passage meets the face a
# little askew, as a natural cave does. You come out of it heading south-east and turn into the bowl.
PASS_OUT = np.array([math.cos(math.radians(-45.0)), math.sin(math.radians(-45.0))])   # out of the mouth: south-east
PASS_HW = 190.0                                          # the passage's floor: 380 wide (the opening is ~520 between jambs)
PASS_IN = 600.0                                          # how far in the walkable floor runs (the door fires long before)


def M(s, t=0.0):
    """A point s out of the mouth along its passage (negative = in), t to the passage's left (north-east)."""
    p = MOUTH_C + PASS_OUT * s + np.array([-PASS_OUT[1], PASS_OUT[0]]) * t
    return (float(p[0]), float(p[1]))


PASS = [M(40.0), M(-PASS_IN)]
JAMB_U = 300.0                                           # the arch's two jambs stand on the face line at F(-+JAMB_U)

# ---- the HEN'S FLOOR (0), counter-clockwise from the front-left corner at the face
FACE_V = 30.0                                            # the floor stops this far out from the face
LIP = [(-1700.0, -2050.0), (-1000.0, -2250.0), (-200.0, -2330.0), (600.0, -2200.0), (1150.0, -1850.0),
       (1450.0, -1350.0), (1550.0, -900.0)]              # the front lip over the drop, west to east, to the shelf's foot
X_FLOOR_E = 1550.0                                       # the floor reaches no further east (the shelf's ramp starts here)
BACK = [(1550.0, -480.0), (1400.0, -100.0), (1250.0, 280.0), (950.0, 390.0), (550.0, 380.0), (-200.0, 330.0),
        (-750.0, 290.0), (-1050.0, 310.0), (-1250.0, 210.0)]   # the cliffs' foot, east to west
# the face north-east of the mouth comes out in a KNEE of rock over the arch's north-east jamb, its side running out along
# the passage's north-east wall: the arch is a front piece whose depth is the mouth's, so anyone standing deeper than the
# mouth and on its pixels is drawn behind it, and the knee keeps the floor (and so everyone on it) clear of that jamb
KNEE = [F(820.0, FACE_V), F(500.0, 230.0), M(187.0, PASS_HW), M(40.0, PASS_HW)]
FLOOR = [F(-700.0, FACE_V)] + LIP + BACK + [F(FACE_U1 - 60.0, FACE_V)] + KNEE + [M(40.0, -PASS_HW)]
P.terrace(FLOOR, H_FLOOR)
P.walk.ribbon(PASS, PASS_HW, smooth=False)               # the mouth's passage (0)

# ---- the shelf climbing east along the foot of the cliff, and the east landing (350)
R0, R1 = (X_FLOOR_E + 10.0, -690.0), (2300.0, -690.0)    # the ramp: from the floor's east edge to the landing
SHELF_HW = 190.0
X_EAST = 2850.0                                          # the landing's east edge (the door; the path goes on)
E_POLY = [(2300.0, -900.0), (X_EAST, -900.0), (X_EAST, -380.0), (2300.0, -380.0)]
P.walk.ribbon([(X_FLOOR_E - 120.0, -690.0), (R1[0] + 60.0, -690.0)], SHELF_HW, smooth=False)
P.walk.poly(E_POLY)
# the ramp is given over everything east of the floor: before R0 it holds 0, beyond R1 it holds 350
P.ramp(R0, R1, H_FLOOR, H_EAST, pts=L.rect(X_FLOOR_E - 400.0, -3000.0, 9000.0, 1500.0))

# ---- what is solid around the floor (the scene's ground; everything else is open air over the Mist)
PILLAR = (950.0, 860.0)                                  # the great nest's pillar, standing in a bay of the back cliff
PILLAR_R, PILLAR_H = 330.0, 1100.0                       # its foot's radius, the height of its top (the nest on it)
RED_SHELF = (-1000.0, 660.0)                             # the red nest, on a knuckle of rock at the floor's back-left
RED_SHELF_H = 230.0
PERCH = (1950.0, -2150.0)                                # the spire standing up out of the gorge at the front-right
PERCH_R, PERCH_H = 170.0, 560.0
LIP_NESTS = [(-480.0, -2450.0), (1400.0, -1760.0)]       # nests on knuckles just under the lip, their rims at the floor
BACK_N = 3600.0                                          # the cliffs' back: behind them the land falls to the Mist again

# ---- doors
# into the mouth: the walk-out edge is the passage's far end in the rock; the zone runs back to 150 in from the face
_IN = -PASS_OUT                                          # the passage's way in (north-west)
_RT = np.array([_IN[1], -_IN[0]])                        # its right hand
_E = np.array(M(-PASS_IN - 60.0))
_W = PASS_HW + 20.0
_DEPTH = PASS_IN + 60.0 - 150.0
P.exit("to_windpipe", [tuple(_E + _RT * _W), tuple(_E - _RT * _W), tuple(_E - _RT * _W - _IN * _DEPTH),
                       tuple(_E + _RT * _W - _IN * _DEPTH)])
P.exit("to_watch", L.door_zone("east", -640, 220, 260)(X_EAST))

# ---- arrivals: 0 = the default spawn (debug warp), then one per door that leads here
P.arrival(0, (-1000.0, -900.0), L.FACE["east"])          # the floor's west half, the bowl ahead
P.arrival(1, M(340.0), 176)                              # just out of the mouth, facing east-north-east into the bowl
P.arrival(2, (2400.0, -640.0), L.FACE["west"])           # back from the Watch Steps, on the landing, facing the bowl

# ---- logic zones and spots (what they do is in the field.toml)
RED_NEST_SPOT = (-1000.0, 140.0)                         # before the red nest's knuckle
P.event("red_nest", L.rect(-1150.0, 50.0, -850.0, 240.0))
BONES = (-650.0, -1450.0)                                # a scatter of bones on the floor
P.event("bones", L.rect(BONES[0] - 150.0, BONES[1] - 130.0, BONES[0] + 150.0, BONES[1] + 130.0))
NEST_SPOT = (950.0, 220.0)                               # at the pillar's foot, the great nest overhead
P.event("great_nest", L.rect(780.0, 120.0, 1120.0, 320.0))
UPDRAFT = (560.0, -2030.0)                               # the front lip: the wind up the face, feathers hanging in it
P.event("updraft", L.rect(400.0, -2130.0, 720.0, -1930.0))

# for the logic pass: where the Stormroc lands, in front of her nest on the open floor
P.marker("stormroc", (300.0, -700.0))

# ---- what a character can stand behind: pass index -> (name, the ground spot that gives its depth)
P.piece(10, "mouth", F(0.0, 0.0))                        # the arch over the mouth and the rock roofing its passage
P.piece(11, "ribs", (-540.0, -1215.0))                   # the art pass's: the big ribcage, the skull, the helmet and the spear beside it

if __name__ == "__main__":
    v, t, loops = P.walkmesh()
    print(len(v), "verts", len(t), "tris")
    print("face", [tuple(round(c) for c in F(u)) for u in (FACE_U0, 0.0, FACE_U1)],
          "arrival 1", tuple(round(c) for c in P.arrivals[1][0]),
          "mouth zone", [tuple(round(c) for c in q) for q in P.exits["to_windpipe"]])
    for w in P.check(loops, v, t):
        print("WARNING", w)

"""HG_SHRINE (31706) -- Highgale Heights, the Offering Shrine. The ground plan.

The Gale Walk's third stretch: a rocky saddle where the path comes to the gorge the bridge used to cross. Seen from the
south (camera "ext", pitch 28), the path comes in from the Long Ledge at the left edge onto the SADDLE (400), a broad
neck of rock below the Heights' cliff:

  - the SHRINE at the back of the saddle, against the cliff: a roofed stone cairn, the offerings stacked under its
    little roof, prayer flags snapping on a pole beside it;
  - the PROW, a squared spur of the saddle jutting east over the gorge, where the bridge was anchored: the two anchor
    posts stand (front pieces 10 and 11) and a short timber stub of the bridge runs out over the gap, its walkway and
    rails cut off at the end and hanging down into the gorge. Across the gap, on the far spur, the FAR ANCHOR POST, and
    the Watch Steps climbing on beyond it. The cut bridge is NOT a door (it becomes one only in the epilogue room
    HG_SHRINE_E). The two main cables were left: they run from a pulley hidden under the stub, sagging low across the
    gap to the far side's foot (the deserters' basket; the logic pass's `cable_found`);
  - the saddle's SOUTH-EAST FACE, from its front-left corner up to the prow: below it, 400 down, the WINDPIPE SHELF
    (0), reached by a flight cut down the face at its south-west end; over the shelf a cleft splits the face and runs
    due north in under the saddle, a stone wedged across it: the Windpipe's mouth (to_windpipe), going into the dark.

The saddle is left open for the scenes the logic pass stages here (the standoff, Commander Eisenhild at the cut
bridge): the markers ``burmecians``, ``deserters`` and ``boss`` say where the parties stand. Nobody stands here in the
blockout.

(east, north) world units; north is into the picture, the camera is south. The saddle lies about canvas rows 170-300
on the left two-thirds; the face runs diagonally from the saddle's front-left corner (column ~75, row ~310) up to the
prow (columns ~190-240, rows ~230-260); the shelf is in the bottom middle (rows ~290-405); the far post stands about
column 330 across the gorge, which runs down the picture's right middle.

The scene reads the shapes below (the face, the prow, the shelf, the cleft, the bridge) through this module, so the
picture and the walkmesh cannot drift apart.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hm  # noqa: E402

hm.use_our_rooms()
import planlib as L  # noqa: E402

P = L.Plan("shrine")
P.notes = [
    "The offering shrine on a rocky saddle, at the gorge the cut bridge used to cross; the far anchor post across it.",
    "The Windpipe's cleft opens below the saddle; the standoff and the final boss are staged here later.",
]

H_SADDLE, H_SHELF = 400.0, 0.0

# ---- the south-east face: a straight line from the saddle's front-left corner up to the prow, the shelf below it.
# A point on it is F(u, v) = FACE0 + u * FD + v * FN: u along the face from its front-left end, v out of it into the
# air (negative = into the saddle).
FACE0 = np.array([-743.0, -1950.0])
FD = np.array([0.7328, 0.6804])
FD = FD / np.linalg.norm(FD)                            # about 43 degrees north of east
FN = np.array([FD[1], -FD[0]])                          # out of the face: south-east
FACE_LEN = 1000.0


def F(u, v=0.0):
    p = FACE0 + FD * u + FN * v
    return (float(p[0]), float(p[1]))


def face_quad(u0, u1, v0, v1):
    return [F(u0, v0), F(u1, v0), F(u1, v1), F(u0, v1)]


K = F(FACE_LEN)                                          # where the face meets the prow's south side
PROW_E = 330.0                                           # the prow's east end (the bridgehead edge)
PROW_S, PROW_N = K[1], K[1] + 400.0                      # its south and north sides
PROW_MID = (PROW_E, (PROW_S + PROW_N) / 2)

# ---- the floors
SADDLE = [F(-40.0), K,                                   # the face, from the stair's west wall to the prow
          (PROW_E, PROW_S), (PROW_E, PROW_N),            # the prow: its south side, its east end over the gorge
          (-20.0, PROW_N), (-80.0, -620.0),              # its north side, back to the saddle's east edge
          (-20.0, 0.0), (0.0, 380.0),                    # the east edge over the gorge, up to the cliff
          (-1250.0, 380.0), (-1380.0, 50.0),             # the back, along the foot of the cliff
          (-1380.0, -950.0),                             # the west edge (the path in from the Long Ledge)
          (-1100.0, -1600.0), F(-40.0, -320.0)]          # the saddle's front-left lip over the drop, to the stair
SHELF = face_quad(-40.0, 930.0, 0.0, 700.0)              # the Windpipe shelf, under the face (deep enough to walk off the flight)
P.terrace(SADDLE, H_SADDLE)
P.terrace(SHELF, H_SHELF)
P.wall_line([F(-200.0), F(FACE_LEN + 30.0)])             # the face between them

# the Windpipe's cleft: a slot splitting the face over the middle of the shelf and running due north in under the
# saddle, straight away from the camera, so its floor and its dark end show (a slot running square into the face, north
# west, was hidden behind its own south-west wall and a walker in it was drawn over the rock). The notch in the saddle
# is 40 wider each side than the slot's floor, so its walls stand between the two heights.
# (THE SCALE PASS: a person is 530 to the hat's tip and the saddle is only 400 over the shelf, so whoever stood in this
# mouth stood a head taller than it. The slot is 60 wider, east only, and a BROW of rock stands over it on the saddle's
# rim: two outcrops, one on each side, and a slab wedged across them, its underside BROW_H over the shelf.)
CLEFT_U, CLEFT_HW, CLEFT_IN = 600.4, 170.0, 420.0         # (420 in, not 520: the saddle must keep a way 230 wide past its end to the prow)
BROW_H = 620.0                                           # the clear height of the Windpipe's mouth
MOUTH = F(CLEFT_U)                                       # where the slot's middle meets the face
CLEFT_X0, CLEFT_X1 = MOUTH[0] - CLEFT_HW, MOUTH[0] + CLEFT_HW
CLEFT_END = MOUTH[1] + CLEFT_IN                          # its north end, in under the saddle


def face_z(x):
    """The face's north coordinate at east ``x``."""
    return FACE0[1] + (np.asarray(x, float) - FACE0[0]) * FD[1] / FD[0]


P.walk.cut_poly([(CLEFT_X0 - 40, face_z(CLEFT_X0 - 40) + 20), (CLEFT_X1 + 40, face_z(CLEFT_X1 + 40) + 20),
                 (CLEFT_X1 + 40, CLEFT_END + 40), (CLEFT_X0 - 40, CLEFT_END + 40)])
CLEFT = [(CLEFT_X0, face_z(CLEFT_X0) - 60), (CLEFT_X1, face_z(CLEFT_X1) - 60), (CLEFT_X1, CLEFT_END),
         (CLEFT_X0, CLEFT_END)]                          # its floor, run out past the face onto the shelf
P.terrace(CLEFT, H_SHELF)

# the brow's two feet: the west one on the rim of rock between the flight and the cleft (never floor), the east one on
# the corner between the cleft and the prow (cut out of the saddle's floor here)
BROW_W = [(CLEFT_X0, face_z(CLEFT_X0) - 50.0), F(323.0, 24.0), F(323.0, -250.0), (CLEFT_X0, face_z(CLEFT_X0) + 300.0)]
BROW_E = [(35.0, -1318.0), (CLEFT_X1, face_z(CLEFT_X1) - 50.0), (CLEFT_X1, face_z(CLEFT_X1) + 200.0), (35.0, -1150.0)]
P.walk.cut_poly([(CLEFT_X1 + 20, face_z(CLEFT_X1) + 40), (65.0, face_z(65.0) + 20), (65.0, -1120.0), (CLEFT_X1 + 20, -1120.0)])

# the flight down the face, at the shelf's south-west end; the rim between it and the cleft is rock, not floor
RIM_ROCK = [F(320.0, -330.0), (CLEFT_X0 - 40, F(320.0, -330.0)[1]), (CLEFT_X0 - 40, face_z(CLEFT_X0 - 40) + 20),
            F(320.0, 25.0)]
P.walk.cut_poly(RIM_ROCK)
STAIR_U = 150.0
STAIR = (F(STAIR_U, -300.0), F(STAIR_U, 400.0))
P.stair(STAIR[0], STAIR[1], H_SADDLE, H_SHELF, 150)

# the shrine: a roofed stone cairn against the cliff at the back of the saddle; nobody walks under its roof
SHRINE = (-550.0, 330.0)                                 # the cairn's centre
SHRINE_FRONT = 130.0                                     # its roof's front edge
P.walk.cut_poly(L.rect(SHRINE[0] - 380, SHRINE_FRONT, SHRINE[0] + 340, 600))   # (east only to the plinth: the strip by the gorge must stay 200 wide, at 160 a walker who squeezes in cannot turn back)
FLAGPOLE = (-1100.0, 430.0)                              # the prayer-flag pole, against the cliff west of the shrine

# ---- the bridge: from the prow's east end across the gorge to the far anchor post (none of it walkable). What is left
# at the near end is the two anchor posts and a short timber stub over the gap (to STUB_E), its walkway and rails cut
# off at the end and hanging down into the gorge: hung from the stub, clear of the rock, so they show from this camera
# (anything hanging straight down the prow's east face would be hidden behind the prow itself).
FAR_RIM_X = 1000.0                                       # the far spur's rim at the bridge
FAR_POST = (1080.0, -1100.0)
STUB_E = PROW_E + 150.0
BRIDGE_DIR = np.asarray(FAR_POST) - np.asarray(PROW_MID)
BRIDGE_LEN = float(np.linalg.norm(BRIDGE_DIR))
BRIDGE_DIR = BRIDGE_DIR / BRIDGE_LEN
POSTS = [(PROW_E - 80.0, PROW_S + 90.0), (PROW_E - 80.0, PROW_N - 90.0)]   # the near anchor posts, south and north
for p in POSTS:
    P.walk.cut_disc(p, 60)
# the prow's south corner, between the brow's east foot and the south post, is 125 wide: a walker squeezed in and could not
# turn back (the walk of 2026-12-21), so it is no floor
P.walk.cut_poly(L.rect(0, PROW_S - 20, PROW_E + 10, PROW_S + 125))

# ---- doors
P.exit("to_ledge", L.door_zone("west", -600, 300, 330)(-1380))
# into the cleft, from a little way in to its end (no wider than its notch, so the saddle's rim beside it cannot fire it)
P.exit("to_windpipe", L.door_zone("north", MOUTH[0], CLEFT_HW + 30, CLEFT_END + 60 - (MOUTH[1] + 190))(CLEFT_END + 60))

# ---- arrivals: 0 = the default spawn (debug warp), then one per door that leads here
P.arrival(0, (-550, -700), L.FACE["east"])               # the saddle's middle, looking toward the cut bridge
P.arrival(1, (-900, -600), L.FACE["east"])               # in off the Long Ledge's path
P.arrival(2, (MOUTH[0] + 150, MOUTH[1] - 300), L.FACE["south"])   # out of the Windpipe's cleft onto the shelf

# ---- logic zones and spots (what they do is in the field.toml)
P.event("offerings", L.rect(SHRINE[0] - 150, SHRINE_FRONT - 250, SHRINE[0] + 150, SHRINE_FRONT - 40))
P.event("flags", L.rect(FLAGPOLE[0] - 130, 130, FLAGPOLE[0] + 130, 330))
BRIDGE_SPOT = (PROW_E - 240.0, PROW_MID[1])              # on the prow, behind the anchor posts
P.event("bridge", L.rect(BRIDGE_SPOT[0] - 110, BRIDGE_SPOT[1] - 110, BRIDGE_SPOT[0] + 110, BRIDGE_SPOT[1] + 110))
PULLEY_SPOT = F(830.0, 260.0)                            # the shelf's north-east end, under the prow
P.event("pulley", L.rect(PULLEY_SPOT[0] - 110, PULLEY_SPOT[1] - 110, PULLEY_SPOT[0] + 110, PULLEY_SPOT[1] + 110))

# for the logic pass: where the parties stand in the standoff, and the boss at the cut bridge
P.marker("burmecians", (-1000, -1050))                   # in off the Long Ledge, the shrine at their backs
P.marker("deserters", (-200, -750))                      # up off the cable, the prow behind them
P.marker("boss", (PROW_E - 260.0, PROW_MID[1] + 30))     # Commander Eisenhild at the cut bridge

# ---- what a character can stand behind: pass index -> (name, the ground spot that gives its depth). The two anchor
# posts stand one behind the other on screen, so each is its own piece.
P.piece(10, "post_s", POSTS[0])
P.piece(11, "post_n", POSTS[1])
# (the art pass: the blue rag on its stick at the cleft's mouth stands on the rim of rock between the flight and the
# cleft, and whoever stands on the saddle north of it is behind it)
RAG = (-566.0, -1640.0)
P.piece(12, "rag", (-590.0, -1790.0))         # (the scale pass: its stick stands on the brow, so it sorts with it)
# (the scale pass: the brow over the Windpipe's mouth stands before whoever is in the slot and whoever is on the saddle
# behind it)
P.piece(13, "brow", (-590.0, -1790.0))
P.piece(14, "pier", F(-60.0, 50.0))                      # the squared end of the wall on the flight's west side

if __name__ == "__main__":
    v, t, loops = P.walkmesh()
    print(len(v), "verts", len(t), "tris")
    print("K", tuple(round(c) for c in K), "bridge", round(BRIDGE_LEN), "stair", [tuple(round(c) for c in p) for p in STAIR])
    print("arrival 2", tuple(round(c) for c in P.arrivals[2][0]), "pulley", tuple(round(c) for c in PULLEY_SPOT))
    for w in P.check(loops, v, t):
        print("WARNING", w)

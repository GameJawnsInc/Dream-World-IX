"""HG_BELLLOFT (31703) -- Highgale Heights, the Bell Loft. The ground plan.

The top of the Cloister's bell tower, where Mother Ondine, the Abbess, lives beside the great wind bell. The loft is
open on three sides: round arches in the back wall and in both side walls let the wind through to the bell. Through the
back arches the camera looks out and down over the sea of Mist to the far spur, the deserters' end of the Heights,
which Ondine has watched for years: the spur stands in the east back arch, where her telescope points and where she
stands. The great bell hangs in its timber frame left of the middle, over a round opening in the floor (its clapper
tied off with cloth); her ledger of offerings lies on a table against the east wall, her cot is in the front east
corner, and wind chimes of old armour scraps hang in the west arches.

A CUT-AWAY on the "int" camera, like the Rain Hall, but the front wall is sawn away flush with the floor's front edge:
the camera sees the floor and the stair in section. This room's camera looks out the way Ondine does, over the Mist
toward the spur; the tower stair comes up at the front.

THE DOOR to the Cloister (to_cloister) is the head of the tower stair, in the floor at the front: the stair runs down
WEST along the inside of the front wall, open to the camera where the wall is sawn, and on down into the dark at the
front-west corner. You leave by walking down it (its zone covers the lower part) and arrive at its head, on the floor
east of it, facing into the loft. You came up from the Cloister's tower door, below and in front of the loft.

FLOOR HEIGHT: the loft's floor stands at 330 and the stair runs down from it to 0 (the walk check reads the engine's
height as a size, so the floor is raised rather than the stair sunk below 0).

(east, north) world units; north is into the picture, the camera is south. Camera "int" (pitch 27, 384 x 448). The
floor stands at 330, which lifts it some 40 rows up the picture, so the room sits further toward the camera than the Rain
Hall: the back wall's foot (z 150) is canvas row ~177, the floor's front (z -1850) row ~342; the canvas shows the back
wall up to about 1270 above the floor, so the back arches (sill 300, crown 1150) fill the top third. The canvas is only
+-800 wide at the front, so the floor's front corners are cut on the slant.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hm  # noqa: E402

hm.use_our_rooms()
import planlib as L  # noqa: E402

P = L.Plan("bellloft")
P.notes = [
    "The top of the bell tower: Mother Ondine's loft beside the great wind bell, open arches on three sides.",
    "Through the back arches, far across the Mist: the spur, the deserters' end, which she has watched for years.",
    "One door: the tower stair down to the Cloister, in the floor at the front.",
]

# ---- the loft's shape (the scene reads these too, so the art and the walkmesh are cut from the same numbers)
FLOOR_H = 330.0                   # the loft's floor; the stair runs down from it to 0
WEST, EAST = -850.0, 850.0        # the side walls' inner faces
BACK = 150.0                      # the back wall's inner face
FRONT = -1850.0                   # the floor's front edge: the sawn front wall stands beyond it
CHAMFER = 760.0, -1600.0          # the front corners cut on the slant: x at the front, z at the side wall
WALL_T = 300.0                    # the walls' thickness
# the arches: (centre along the wall, half width); sill and crown heights above the floor (round-topped)
ARCHES_BACK = ((-560.0, 200.0), (0.0, 200.0), (560.0, 200.0))
ARCHES_WEST = ((-1160.0, 190.0), (-360.0, 190.0))
ARCHES_EAST = ((-360.0, 190.0),)
SILL, CROWN = 300.0, 1150.0

# the tower stair: from its head on the floor (a, at the floor's height) down west to b (at 0), along the inside of the
# front wall; its well is cut out of the floor's front-west corner, and its steps run on down past b into the dark
STAIR = ((60.0, -1680.0), (-700.0, -1680.0))
STAIR_HW = 130.0
WELL = (WEST - 60, FRONT - 60, 0.0, -1530.0)      # the stair well, cut from the floor (x0, z0, x1, z1)

# the great wind bell, hung from the roof's tie beam
BELL = (-480.0, -600.0)           # its centre
BELL_R = 300.0                    # its mouth's radius
BELL_LIP, BELL_TOP = 470.0, 1100.0   # its lip and crown above the floor
WELL_R = 330.0                    # the round opening under it, ringed by a low curb (cut from the walk)
BEAM_H = 1330.0                   # the tie beam's underside, above the floor (it spans wall to wall over the bell)

# Ondine's corner, on the east side
TELESCOPE = (700.0, 60.0)         # on its tripod in the east back arch, pointed out at the spur
TABLE = (EAST - 160.0, EAST + 20.0, -860.0, -460.0)   # her table against the east wall: (x0, x1, z0, z1)
COT = (EAST - 260.0, EAST + 20.0, -1800.0, -1300.0)   # her cot in the front east corner

# ---- the walkable floor
FLOOR = [(-CHAMFER[0], FRONT), (CHAMFER[0], FRONT), (EAST, CHAMFER[1]), (EAST, BACK), (WEST, BACK), (WEST, CHAMFER[1])]
P.terrace(FLOOR, FLOOR_H)
P.walk.cut_poly(L.rect(*WELL))                                          # the stair well
P.walk.cut_disc(BELL, WELL_R)                                           # the opening under the bell
P.walk.cut_poly(L.rect(WEST - 60, BELL[1] - 200, BELL[0], BELL[1] + 200))   # and its curb, out to the west wall
P.walk.cut_disc(TELESCOPE, 90)                                          # the telescope's tripod
P.walk.cut_poly(L.rect(TABLE[0], TABLE[2], TABLE[1], TABLE[3]))         # her table
P.walk.cut_poly(L.rect(COT[0], COT[2], COT[1], COT[3]))                 # her cot
P.stair(STAIR[0], STAIR[1], FLOOR_H, 0.0, STAIR_HW)                     # the tower stair, down to the Cloister

# ---- the door: a zone over the stair's lower part (the walk-out edge, at the stair's foot, first)
P.exit("to_cloister", L.door_zone("west", STAIR[0][1], 150, 220)(STAIR[1][0]))

# ---- arrivals: 0 = the default spawn (debug warp), 1 = up the stair from the Cloister
P.arrival(0, (150.0, -1150.0), L.FACE["north"])      # the floor's middle, facing the bell and the arches
P.arrival(1, (330.0, -1650.0), L.FACE["north"])      # at the stair's head, just up from it, facing into the loft

# ---- people
P.npc("Ondine", (400.0, -20.0), L.FACE["north"])     # in the east back arch, looking out at the spur

# ---- logic zones (what they do is in the field.toml)
P.event("bell", L.rect(-600.0, -1120.0, -360.0, -980.0))         # in front of the bell, facing north (clear of the rail)
P.event("telescope", L.rect(660.0, -320.0, 830.0, -150.0))        # behind the telescope, facing north: ~400 from
#   Ondine (at 215 a press there was answered by her, not the telescope)
P.event("ledger", L.rect(470.0, -780.0, 690.0, -540.0))           # at her table, facing east
P.event("chimes", L.rect(-850.0, -1150.0, -620.0, -950.0))       # under the chimes in the west arch, facing west
#   (the bell and chimes zones sit just north of the rail: a player standing behind it is half hidden by its pixels)

# ---- what a character can stand behind: pass index -> (name, the ground spot that gives its depth)
P.piece(10, "front", (0.0, FRONT - 60))              # the section at the sawn front: the floor's edge, the steps' profile
P.piece(11, "rail", (-400.0, WELL[3]))               # the low parapet along the stair well's back edge
P.piece(12, "bell", BELL)                             # the bell, its frame, the curb round the opening
# added by the art pass (the audit on the blockout: the table stood in front of whoever is at the telescope's spot, the
# cot's head in front of whoever stands north of it; the chimes hang in the air over floor one can walk)
P.piece(13, "desk", ((TABLE[0] + TABLE[1]) / 2 - 10.0, TABLE[2]))    # her table and what lies on it
P.piece(14, "bed", ((COT[0] + COT[1]) / 2 - 10.0, COT[2]))           # her cot
P.piece(15, "chimes", (-760.0, -1125.0))                              # the scrap chimes on their pole in the south-west arch

if __name__ == "__main__":
    v, t, loops = P.walkmesh()
    print(len(v), "verts", len(t), "tris")
    for w in P.check(loops, v, t):
        print("WARNING", w)

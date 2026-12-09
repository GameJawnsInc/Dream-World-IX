"""HG_RAINHALL (31702) -- Highgale Heights, the Rain Hall. The ground plan.

The old monks' hall, carved into the rock east of the Cloister's upper court, now the refugees' dormitory. It is built
round the rain-shrine: a long stone basin in the middle of the floor, under a timber trough on two stone posts that
drips a line of water along its length, fed by a chute from a spout in the back wall (the fog nets' water, run down
through the rock). Old Burmecians sit in the drip to feel rain again. Above the spout the monks' old carved wheel has
the Burmecian rain motif cut over it. Sleeping alcoves in the back and east walls hold the refugees' bedrolls; a few
puddles on the floor are kept on purpose; the wind moans through a high slot window in the west wall, and the evening
light that comes through it falls on the floor in front of the basin, where the Elder sits.

A CUT-AWAY on the "int" camera, carved rock instead of Black Lantern's round huts: the front of the hall (the rock
south of the floor, the west wall south of the passage, the passage's south side) is sawn down to a low stub so the
camera sees in, and the ceiling is there for the light only.

THE DOOR to the Cloister (to_cloister) is on the WEST side: the passage from the Cloister's carved door runs in from
the left edge of the picture, through the west wall, at the hall's front-middle. A door cut in the west wall proper
would be a sliver here (a wall seen almost edge-on from this camera: some 13 pixels wide), so the passage is sawn open
along its south side like the front, and its floor runs off the left edge of the picture: you walk west, off the
left, to leave, and arrive walking east. Its zone lies across the passage's floor beyond the wall.

(east, north) world units; north is into the picture, the camera is south. Camera "int" (pitch 27, 384 x 448): the
back wall's foot (z 600) is canvas row ~192, z 0 row 224, the floor's front (z -1750) row ~383; the canvas is about
+-1215 wide at the passage (z -600) and +-900 at the front, so the front corners are cut on the slant.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hm  # noqa: E402

hm.use_our_rooms()
import planlib as L  # noqa: E402

P = L.Plan("rainhall")
P.notes = [
    "The old monks' hall, now the refugees' dormitory, built round the rain-shrine: old Burmecians sit in the drip.",
    "The rest point (a bedroll laid ready in an east alcove); a quiet scene with Freya later (the logic pass).",
    "One door: the passage west to the Cloister's upper court.",
]

# ---- the hall's shape (the scene reads these too, so the art and the walkmesh are cut from the same numbers)
FRONT = -1750.0                   # the floor's front edge: the sawn stub stands beyond it
CHAMFER = ((-800.0, -1450.0), (810.0, -1400.0))   # the front corners are cut on the slant, (x at the front, z at the
                                                  # side wall): the canvas is only +-900 wide at the front
BACK = 600.0                      # the back wall's inner face
WEST = -880.0                     # the west wall's inner face
EAST = 900.0                      # the east wall's inner face
RAMP_E = (-1400.0, -700.0)        # the east wall's sawn edge climbs from the stub (at the first z) to full height (the
                                  # second); the west wall is the stub as far as the passage, full height north of it
STUB_H = 110.0                    # the sawn stub's height
WALL_H = 2600.0                   # the walls run off the top of the picture; the ceiling (light only) sits on them
PASS = (-800.0, -400.0)           # the passage to the Cloister: its south and north sides (z)
PASS_END = (-1130.0, -1230.0)     # where its floor ends at its south and north sides: the picture's left edge
PASS_H = 820.0                    # the passage's ceiling (light only): the Cloister's daylight comes in under it

# the rain-shrine
BASIN = (-500.0, -160.0, 500.0, 160.0)       # the basin's outer rim (x0, z0, x1, z1); rim 110 high
BASIN_CUT = 40.0                             # the floor stops this far short of the rim
POSTS = ((-560.0, 0.0), (560.0, 0.0))        # the trough's two stone posts, at the basin's ends
TROUGH_H = 860.0                             # the trough's underside; drips fall from it into the basin
SPOUT = (0.0, BACK, 990.0)                   # the spout in the back wall the chute runs from (x, z, up)
CARVING = (0.0, 1270.0, 240.0)               # the carved wheel over the spout, on the back wall: (x, up, radius)

# the alcoves: (centre along the wall, half its width). The back wall's are x; the east and west walls' are z
ALCOVES_BACK = ((-660.0, 110.0), (-360.0, 110.0), (360.0, 110.0), (660.0, 110.0))
ALCOVES_EAST = ((-800.0, 150.0), (-350.0, 150.0), (100.0, 150.0))
ALCOVES_WEST = ((360.0, 150.0),)
ALCOVE = (140.0, 720.0, 260.0)               # the sleeping shelf's top, the arch's top, how deep it goes in

SLOT = (-280.0, 120.0, 860.0, 1060.0)        # the slot window in the west wall: (z0, z1, bottom, top); the
SUN = (0.60, -0.30, -0.74)                   # evening light through it (from the west-north-west) falls in front of
                                             # the basin, on the Elder (the basin itself hides the floor behind it)
PUDDLES = (((-450.0, -1400.0), 120.0), ((230.0, -1120.0), 90.0), ((-130.0, -700.0), 70.0), ((560.0, -420.0), 60.0))

# ---- the walkable floor
FLOOR = [(CHAMFER[0][0], FRONT), (CHAMFER[1][0], FRONT), (EAST, CHAMFER[1][1]), (EAST, BACK), (WEST, BACK),
         (WEST, CHAMFER[0][1])]
P.walk.poly(FLOOR)
PASSAGE = [(PASS_END[0], PASS[0]), (WEST + 20, PASS[0]), (WEST + 20, PASS[1]), (PASS_END[1], PASS[1])]
P.walk.poly(PASSAGE)                                                   # the passage, out to the left edge
P.walk.cut_poly(L.rect(BASIN[0] - BASIN_CUT, BASIN[1] - BASIN_CUT, BASIN[2] + BASIN_CUT, BASIN[3] + BASIN_CUT))
for p in POSTS:
    P.walk.cut_disc(p, 110)                                            # the trough's posts, just past the basin's ends

# ---- the door: a zone across the passage's floor, west of the wall (the walk-out edge first)
P.exit("to_cloister", L.door_zone("west", (PASS[0] + PASS[1]) / 2, 200, 280)(PASS_END[1]))

# ---- arrivals: 0 = the default spawn (debug warp), 1 = in from the Cloister
P.arrival(0, (0.0, -1300.0), L.FACE["north"])          # the front middle, facing the rain-shrine
P.arrival(1, (-640.0, -600.0), L.FACE["east"])         # just inside the passage's mouth, walking in

# ---- people
P.npc("Elder", (-150.0, -360.0), L.FACE["north"])       # at the basin's south rim, his face up to the drip, in
                                                        # the light from the slot
P.npc("Weaver", (640.0, -800.0), L.FACE["east"])        # airing a bedroll at the first east alcove
P.npc("Child", (-330.0, -1200.0), 24)                   # by the big puddle, looking down into it (south-west)

# ---- logic zones (what they do is in the field.toml)
P.event("rain_basin", L.rect(120.0, -440.0, 400.0, -250.0))     # south of the basin, facing north into the drip
P.event("carving", L.rect(-200.0, 270.0, 200.0, 540.0))         # behind the basin, under the carving
P.event("slot_window", L.rect(-860.0, -260.0, -620.0, 80.0))    # under the slot window, facing west
P.event("bedroll", L.rect(640.0, -500.0, 900.0, -200.0))        # the middle east alcove: a bedroll laid ready

# ---- what a character can stand behind: pass index -> (name, the ground spot that gives its depth)
P.piece(10, "front", (0.0, FRONT - 60))                 # the sawn stub: the front, the west wall's foot, the passage's side
P.piece(11, "shrine", (0.0, BASIN[1]))                  # the basin, its posts, the trough and its drips

if __name__ == "__main__":
    v, t, loops = P.walkmesh()
    print(len(v), "verts", len(t), "tris")
    for w in P.check(loops, v, t):
        print("WARNING", w)

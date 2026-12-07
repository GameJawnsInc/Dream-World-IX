"""HM_LANE (31601) -- Hollowmere, Pond Lane. The ground plan.

West of the square. The lane comes in from the square at the EAST edge of the picture (right, mid-depth),
runs west along the north bank of a reed-fringed pond that fills the front-left of the picture, and bends
north up to the ELDER'S HOUSE at the back (centre-left): the biggest hut in the village, a crooked tall hat
roof, a porch on two posts with a dark lantern, its door facing south. A little wooden jetty sticks out
south from the bank into the pond, where the Fisher sits. On the right a side path climbs past the
Herbalist's fenced herb garden to one more hut at the back-right (decoration: its door stays shut).

(east, north) world units; north is into the picture, the camera is south. Camera preset "ext": the bottom
canvas row is z ~ -2700, row 250 is z ~ -500, row 200 is z ~ +540. The east edge of the canvas at z -1300
is x ~ 1390, at z -1520 x ~ 1325: the lane's square end sits at x 1320.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import planlib as L  # noqa: E402

P = L.Plan("lane")
P.notes = [
    "Pond Lane: the quiet west end of the village, the Elder's house at its end.",
    "The Fisher on the jetty: the fish stopped biting when the lamp-stone went dark (lit again after stone_returned).",
    "The Herbalist by her garden points the player to the Elder's house.",
]

# the shapes the scene re-uses (keep scenes/lane.py in step)
EAST_X = 1320.0                   # the lane's square end on the east edge of the picture
LANE_Z = -1300.0                  # where the lane leaves for the square
POND_C, POND_R = (-700.0, -2200.0), (980.0, 780.0)   # the pond: an ellipse, north bank at z ~ -1420
JETTY_X, JETTY_Z0, JETTY_Z1, JETTY_HW = -650.0, -1180.0, -1930.0, 140.0  # bank end, tip, half-width
ELDER_C, ELDER_R = (-520.0, 860.0), 560.0            # the Elder's house: its south wall at z ~ 300
DOOR_X, DOOR_Z = -520.0, 290.0                        # the doorstep under the porch
PORCH_Z, PORCH_DX = 90.0, 250.0                       # the porch posts (DOOR_X -/+ PORCH_DX, PORCH_Z): they hold the hat brim
GARDEN = (800.0, -930.0, 1300.0, -470.0)              # the herb garden's fence (x0, z0, x1, z1)
HUT2_C, HUT2_R = (1450.0, 640.0), 420.0               # the back-right hut

# ---- the walkable floor
# the lane: in from the east edge, west along the pond's north bank, then north to the Elder's yard
P.walk.ribbon([(EAST_X, LANE_Z), (900, -1260), (350, -1130), (-250, -1060), (-700, -980), (-880, -720),
               (-760, -380)], 210)
P.walk.poly([(-1060, -560), (-280, -560), (-180, -260), (-300, -20), (-760, -20), (-1020, -250)])  # the yard
P.walk.ribbon([(DOOR_X, -200), (DOOR_X, DOOR_Z)], 190)                                  # up onto the doorstep
P.walk.ribbon([(JETTY_X, JETTY_Z0), (JETTY_X, JETTY_Z1)], JETTY_HW)                      # the jetty
# the side path: off the lane, up past the garden gate, round the garden's north side to the second hut
P.walk.ribbon([(300, -1120), (430, -760), (600, -330), (900, -230), (1120, 40)], 190, caps=(False, True))
P.walk.disc((500, -640), 270)                                                           # by the garden gate
P.walk.cut_disc((DOOR_X - PORCH_DX, PORCH_Z), 60)                                       # the porch posts
P.walk.cut_disc((DOOR_X + PORCH_DX, PORCH_Z), 60)

# ---- doors
P.exit("to_square", L.door_zone("east", LANE_Z, 220, 330)(EAST_X))
P.exit("to_elder", L.door_zone("north", DOOR_X, 170, 300)(DOOR_Z))

# ---- arrivals: 0 = the default spawn (New Game / debug warp), then one per door that leads here
P.arrival(0, (150, -1110), L.FACE["west"])             # mid-lane
P.arrival(1, (830, -1250), L.FACE["west"])             # in from the square at the east end
P.arrival(2, (DOOR_X, -250), L.FACE["south"])          # out of the Elder's door, below the porch

# ---- people
P.npc("Fisher", (JETTY_X, -1780), L.FACE["south"])     # at the jetty's end, line in the water
P.npc("Fisher_lit", (JETTY_X, -1450), L.FACE["east"])  # after stone_returned: up the jetty, showing his catch
P.npc("Herbalist", (560, -660), 32)                    # at her garden gate, facing south-west to the lane

# ---- logic zones (what they do is in the field.toml)
P.event("signpost", L.rect(-30, -1060, 210, -900))      # press: the fingerpost on the corner where the side path leaves
P.event("hut_door", L.rect(1000, -50, 1260, 200))      # press: the back-right hut's shut door, at the side path's end

# ---- what a character can stand behind: pass index -> (name, the ground spot that gives its depth)
P.piece(10, "porch", (DOOR_X, PORCH_Z))                # the porch posts and roof over the doorstep
P.piece(11, "fence", (1050, GARDEN[3]))                # the garden's north fence, by the side path
P.piece(12, "jetty", (JETTY_X, JETTY_Z1))              # the mooring posts at the jetty's end

if __name__ == "__main__":
    v, t, loops = P.walkmesh()
    print(len(v), "verts", len(t), "tris")
    for w in P.check(loops, v, t):
        print("WARNING", w)

"""HM_GATE (31602) -- Hollowmere, the North Gate. The ground plan.

The lane comes up from the square at the bottom of the picture into a small yard. On the right stands the
gatekeeper's hut; across the back runs the village palisade, and in it the gate arch, through which a dirt
road leaves north into the dark wood. Until the Elder has asked you to go (flag elder_quest), the
gatekeeper stands IN the arch and the way is shut by his body, not by an invisible wall; afterwards he
stands aside in the yard.

(east, north) world units; north is into the picture, the camera is south. Camera preset "ext": the bottom
canvas row is z ~ -2700, row 250 is z ~ -500, row 200 is z ~ +540.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import planlib as L  # noqa: E402

P = L.Plan("gate")
P.notes = [
    "The village's north gate: the only way out of Hollowmere into the world.",
    "The gatekeeper blocks the arch until the Elder has given the quest (elder_quest); then he stands aside.",
    "A notice board by the gatehouse can be read (press).",
]

GATE_Z = 300.0                    # the palisade line and the arch
POST_X = 260.0                    # the arch's two posts, either side of the road

# ---- the walkable floor
P.walk.ribbon([(-150, -2650), (-110, -2300), (-40, -1900)], 320)                 # the lane up from the square
P.walk.poly([(-950, -1950), (700, -1950), (900, -1200), (850, -300), (-700, -250), (-1050, -1000)])  # the yard
P.walk.ribbon([(0, -500), (0, GATE_Z), (70, 850), (-60, 1450)], 210)            # through the arch, onto the road
P.walk.cut_disc((-POST_X, GATE_Z), 75)                                           # the arch posts
P.walk.cut_disc((POST_X, GATE_Z), 75)
P.walk.cut_poly(L.rect(-770, -1130, -470, -970))                                 # the stone trough
P.walk.cut_disc((560, -1880), 150)                                               # the barrels

# ---- doors
P.exit("to_square", L.door_zone("south", -150, 320, 330)(-2650))
P.exit("to_road", L.door_zone("north", -60, 230, 320)(1500))

# ---- arrivals: 0 = the default spawn (New Game / debug warp), then one per door that leads here
P.arrival(0, (-100, -1500), L.FACE["north"])
P.arrival(1, (-120, -1950), L.FACE["north"])            # up the lane from the square
P.arrival(2, (-20, 760), L.FACE["south"])               # back in through the arch from the road

# ---- people
P.npc("Gatekeeper", (0, 110), L.FACE["south"])          # in the arch: the way is shut (until elder_quest)
P.npc("Gatekeeper_aside", (420, -520), L.FACE["west"])  # in the yard once the Elder has spoken
P.npc("Woodcutter", (-660, -640), L.FACE["east"])       # by the woodpile

# ---- logic zones (what they do is in the field.toml)
P.event("notice_board", L.rect(480, -1600, 760, -1300))

# ---- what a character can stand behind: pass index -> (name, the ground spot that gives its depth)
P.piece(10, "gate", (0, GATE_Z))
P.piece(11, "barrels", (560, -1880))

if __name__ == "__main__":
    import numpy as np
    v, t, loops = P.walkmesh()
    print(len(v), "verts", len(t), "tris")
    for w in P.check(loops, v, t):
        print("WARNING", w)

"""HG_LIFT (31700) -- Highgale Heights, the Lift Landing. The ground plan.

The first room of the campaign. Freya and Steiner ride the basket lift up out of the Mist: the basket hangs
off a timber jetty that pokes out west over the drop, and the jetty runs back onto a stone promontory at the
foot of the cliff. Old Pell's winch stands at the jetty's root. A stone winch house is cut into the cliff on
the east side, and at the back a gate arch opens on the stair that climbs to the Cloister of Nine Bells.

The camera is the campaign's HIGH one (rooms.py "high": pitch 48): it looks down past the promontory, so the
left third of the picture and the strip under the south rim show the cliff falling away into the Mist.

(east, north) world units; north is into the picture, the camera is south. Camera "high": canvas row 162 is
the gate (z ~ +900), row 224 is z 0, the south rim is near row 360 (z ~ -1450); the Mist lies 4000 below.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hm  # noqa: E402

hm.use_our_rooms()
import planlib as L  # noqa: E402

P = L.Plan("lift")
P.notes = [
    "The basket lift up out of the Mist: the only way onto Highgale Heights.",
    "Old Pell turns the winch; the Burmecian sentry at the gate crosses spears at Steiner's armour.",
    "The winch can be looked at (press); the lift does not go back down.",
]

RIM_X = -480.0                     # the promontory's west rim (the cliff edge), roughly
GATE = (510.0, 760.0)              # the arch in the cliff at the back
WINCH = (-250.0, -700.0)           # the winch frame, at the jetty's root

# ---- the walkable floor
P.walk.poly([(-450, -1400), (900, -1550), (1300, -900), (1250, 150), (800, 600), (-150, 560),
             (RIM_X, -100), (-520, -850)])                                    # the promontory
P.walk.ribbon([(-480, -950), (-920, -1000)], 130, smooth=False)               # the jetty out over the drop
P.walk.ribbon([(GATE[0] - 10, 450), (GATE[0], 960)], 150, smooth=False)       # into the arch
P.walk.cut_disc(WINCH, 150)                                                   # the winch frame
P.walk.cut_poly(L.rect(1000, -700, 1320, -150))                               # the winch house's front step and rope store
P.walk.cut_disc((150, -1250), 110)                                            # a mooring bollard

# ---- doors
P.exit("to_cloister", L.door_zone("north", GATE[0], 150, 300)(960))

# ---- arrivals: 0 = the default spawn (New Game / debug warp: off the basket), then one per door that leads here
P.arrival(0, (-760, -985), L.FACE["east"])             # stepping off the basket onto the jetty
P.arrival(1, (GATE[0], 400), L.FACE["south"])           # back down the stair through the arch

# ---- people
P.npc("Old_Pell", (-60, -930), L.FACE["west"])          # at the winch's crank, watching the basket
P.npc("Sentry", (280, 360), L.FACE["south"])            # beside the way to the arch, not in it

# ---- logic zones (what they do is in the field.toml)
P.event("winch", L.rect(-420, -950, -90, -860))         # in front of the winch frame

# ---- what a character can stand behind: pass index -> (name, the ground spot that gives its depth)
P.piece(10, "gate", GATE)
P.piece(11, "winch", WINCH)
# the art pass's (artpass/lift.py): what stands in front of floor there
P.piece(12, "gantry", (-942.0, -1000.0))   # the mast at the jetty's end, its jib and the basket hung from it
P.piece(13, "store", (1160.0, -425.0))     # the hut's front step: rope, counterweight stones, jars

if __name__ == "__main__":
    import numpy as np
    v, t, loops = P.walkmesh()
    print(len(v), "verts", len(t), "tris")
    for w in P.check(loops, v, t):
        print("WARNING", w)

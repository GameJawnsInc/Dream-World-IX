"""HM_HALL (31608) -- Bellroot Cave, Glowworm Hall. The ground plan.

You come in from Cliff Hollow at the bottom of the picture: a short rock passage, daylight behind you,
opens into a big round chamber. Violet-grey walls rise on the left, right and back; pale-blue crystals
glow at their feet and glowworms speckle the back wall high up. A still pool lies in a bay on the left
(west) side, off the walk. A stalagmite stands in the middle of the floor. At the back-right (north-east)
a tunnel runs under a rock arch, deeper into the cave (the Root Stair). In the back-left corner, in a
nook, a chest.

(east, north) world units; north is into the picture, the camera is south. Camera preset "cave" (pitch
36): the bottom canvas row is z ~ -2200, row 250 is z ~ -380, row 160 is z ~ +1180; half-width ~1050 at
the bottom, ~1350 at z 0.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import planlib as L  # noqa: E402

P = L.Plan("hall")
P.notes = [
    "The first cave room: a big chamber lit by daylight from the mouth behind you and by glowing crystals.",
    "Random battles here (Ice Cavern's Flan / Cave Imp scene).",
    "A chest (Phoenix Down) waits in the back-left nook; the way on is the tunnel at the back-right.",
]

# the shapes the scene reuses (scenes/hall.py imports these)
ENTRY = [(-80, -2200), (-60, -1800), (0, -1400)]                  # the passage in from the cave mouth
# the south-west and south-east corners stay clear of the two foreground pieces (no walkable pocket hidden
# behind them); the north-east corner stands back from the arch's west leg
CHAMBER = [(-250, -1450), (300, -1480), (720, -1230), (1000, -800), (1050, -100), (950, 450),
           (700, 640), (300, 850), (-200, 1000), (-650, 950), (-850, 650), (-760, 300), (-700, -100),
           (-760, -600), (-720, -1000), (-460, -1340)]
TUNNEL = [(640, 640), (800, 1000), (880, 1450)]                    # walkable, ends at the exit
TUNNEL_HW = 140                                                    # its half-width: the arch's legs stand outside it
TUNNEL_VIS = [(640, 640), (800, 1000), (880, 1450), (940, 1900), (900, 2400)]   # the picture runs on, into the dark
POOL = ((-1090, 230), (230, 400))                                  # centre, (east, north) radii: off the walk
ARCH_Z = 1000                                                      # the rock arch over the tunnel mouth
ARCH_LEGS = ((460, ARCH_Z), (1140, ARCH_Z))                        # leg centres, radius ARCH_LEG_R: off the walk
ARCH_LEG_R = 130
STALAG = (380, -300)                                               # the stalagmite in the middle of the floor
STALAG_CUT = 190                                                   # clears its rock base and second spire
COLUMN = (-760, -1620)                                             # the left-foreground stalagmite column
CRYSTALS_FRONT = (820, -1660)                                      # the right-foreground crystal cluster
CHEST = (-460, 760)

# ---- the walkable floor
P.walk.ribbon(ENTRY, 260)
P.walk.poly(CHAMBER)
P.walk.ribbon(TUNNEL, TUNNEL_HW)
P.walk.cut_disc(STALAG, STALAG_CUT)

# ---- doors
P.exit("to_mouth", L.door_zone("south", -80, 260, 330)(-2200))
P.exit("to_depths", L.door_zone("north", 880, 200, 330)(1450))

# ---- arrivals: 0 = the default spawn (New Game / debug warp), then one per door that leads here
P.arrival(0, (-50, -1620), L.FACE["north"])
P.arrival(1, (-50, -1620), L.FACE["north"])          # in from Cliff Hollow, daylight at your back
P.arrival(2, (785, 960), 32)                         # just inside the tunnel mouth, under the arch, facing south-west

# ---- things the field.toml places
P.marker("chest", CHEST)

# ---- what a character can stand behind: pass index -> (name, the ground spot that gives its depth)
P.piece(10, "column", COLUMN)                 # a stalagmite column in the left foreground
P.piece(11, "crystals", CRYSTALS_FRONT)                # a crystal cluster in the right foreground
P.piece(12, "stalagmite", STALAG)                    # the stalagmite in the middle of the floor
P.piece(13, "arch", (800, ARCH_Z))                   # the rock arch over the tunnel mouth

if __name__ == "__main__":
    v, t, loops = P.walkmesh()
    print(len(v), "verts", len(t), "tris")
    for w in P.check(loops, v, t):
        print("WARNING", w)

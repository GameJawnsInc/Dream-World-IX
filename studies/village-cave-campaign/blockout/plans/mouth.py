"""HM_MOUTH (31607) -- Thornwood, Cliff Hollow. The ground plan.

The Thornwood trail comes up from the bottom of the picture out of the trees into a clearing at the foot of
a tall grey cliff that fills the back of the picture. In the cliff, a little left of centre, is the mouth of
Bellroot Cave: a dark arch with roots dangling over it and snaking out of it across the ground. On the right
of the clearing an old campfire ring and a fallen log make a camp: the save moogle waits there (the last save
before the boss), and a lost hunter warms himself at the fire. After the Root Warden is down (boss_down) the
hunter has packed up and waits by the trail, ready to go home.

(east, north) world units; north is into the picture, the camera is south. Camera preset "ext": the bottom
canvas row is z ~ -2700, row 250 is z ~ -500, row 200 is z ~ +540, row 160 is z ~ +1670.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import planlib as L  # noqa: E402

P = L.Plan("mouth")
P.notes = [
    "The cave mouth: the end of the Thornwood trail and the way into Bellroot Cave.",
    "The camp on the right holds the last save point before the boss (a save moogle by the campfire).",
    "A lost hunter by the fire warns of something big below and a bell-like humming (the lamp-stone).",
]

MX = -220.0                       # the cave mouth's centre line (a little left of centre)
FACE_Z = 860.0                    # the cliff face at the mouth: the arch's front lip stands here
FIRE = (560.0, -820.0)            # the campfire ring
FIRE_R = 150.0
LOG_X = 1090.0                    # the fallen log lies north-south just east of the floor's edge
BOULDER = (-1120.0, -1450.0)      # a big mossy boulder biting into the clearing's west edge
SAVE = (720.0, -330.0)            # the save moogle
SAVE_ZONE = L.rect(560, -500, 880, -170)   # its press area: copied into hm_mouth.field.toml [[savepoint]]

# ---- the walkable floor
P.walk.ribbon([(120, -2650), (90, -2300), (30, -1850)], 320)                    # the trail up from the wood
P.walk.poly([(-1000, -1950), (900, -1950), (1000, -1350), (1000, -200), (700, 380),
             (MX + 200, 520), (MX - 260, 520), (-1000, 150), (-1150, -900)])       # the clearing
P.walk.ribbon([(MX, 300), (MX, 900), (MX - 10, 1250)], 220)                       # into the mouth
P.walk.cut_disc(FIRE, FIRE_R)                                                     # the campfire ring
P.walk.cut_disc(BOULDER, 230)                                                     # the boulder

# ---- doors
P.exit("to_trail", L.door_zone("south", 120, 320, 330)(-2650))
P.exit("to_hall", L.door_zone("north", MX - 10, 230, 320)(1250))

# ---- arrivals: 0 = the default spawn (New Game / debug warp), then one per door that leads here
P.arrival(0, (-80, -1350), L.FACE["north"])
P.arrival(1, (60, -1950), L.FACE["north"])              # up the trail out of the trees
P.arrival(2, (MX, 520), L.FACE["south"])                # back out of the cave mouth

# ---- people
P.npc("Lost Hunter", (290, -770), L.FACE["east"])       # warming himself at the fire (until boss_down)
P.npc("Lost Hunter_leaving", (-560, -1620), L.FACE["east"])  # packed up by the trail once the Warden is down

# ---- logic zones (what they do is in the field.toml)
P.event("roots", L.rect(-1000, -330, -700, -30))        # a thick root breaking the ground on the left: examine
P.marker("save", SAVE)                                  # the save moogle ([[savepoint]] pos)

# ---- what a character can stand behind: pass index -> (name, the ground spot that gives its depth)
P.piece(10, "mouth", (MX, FACE_Z))                      # the arch's rock lip and its curtain of hanging roots
P.piece(11, "boulder", BOULDER)                         # the boulder: walk up the west edge and pass behind it

if __name__ == "__main__":
    v, t, loops = P.walkmesh()
    print(len(v), "verts", len(t), "tris")
    for w in P.check(loops, v, t):
        print("WARNING", w)

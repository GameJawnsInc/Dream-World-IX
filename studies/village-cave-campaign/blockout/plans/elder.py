"""HM_ELDER (31604) -- the Elder's house. The ground plan.

One round room under a hat roof, seen CUT-AWAY the way Vivi's room is (studies/field-painting/vivi-house/
plan_room.py): the front of the wall is sawn to a low stub so the camera sees in over it, the door due
south toward the camera. It is the Elder's study: bookshelves round the back wall either side of a big
round window, a desk heaped with maps and a candle (west-back), a cold hearth (west), a cot (east wall),
and in the middle of the floor an empty carved CRADLE on a stand -- where the lamp-stone rests when the
Elder borrows it from the shrine. The Elder stands by his desk; his apprentice by the cot.

(east, north) world units; north is into the picture, the camera is south. Camera preset "int" (Vivi's
room camera): the bottom canvas row is z ~ -2150, row 250 is z ~ -400. The room is Vivi's room's size and
centre, so the floor sits in the middle rows.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import planlib as L  # noqa: E402

P = L.Plan("elder")
P.notes = [
    "The Elder's house: the quest giver. Talk to the Elder: he tells of the roots and the lamp-stone and asks "
    "you to bring it back (elder_quest). Come home carrying it (stone_taken) and on entry he crosses the room "
    "to you (to 'greet') and takes it (stone_returned), with a reward; the screen fades and the room comes back "
    "lit-again, the Elder at ease by his hearth.",
    "The empty carved cradle in the middle of the floor can be looked at (press).",
]

ZC = -650.0                       # the room's centre (world z); the same framing as Vivi's room
R = 920.0                         # the wall's inner face
DOOR_HALF = 175.0                 # half the doorway
STEP_OUT = 300.0                  # how far the doorstep runs south of the wall (the exit zone is on it)


def W(x, n):
    """Room coordinates (east, north of the room's centre) -> world (x, z)."""
    return (float(x), float(n) + ZC)


def polar(deg, r):
    """A room point at ``deg`` (0 = east, 90 = north/back, 180 = west) and radius ``r``."""
    a = math.radians(deg)
    return (r * math.cos(a), r * math.sin(a))


# ---- what stands on the floor (room coordinates). The scene reads these too, so the art and the
# walkmesh are cut from the same numbers. Everything big stands against the wall, so the floor between
# is one open room with no pocket too narrow to stand in.
CRADLE = (0.0, 120.0, 105.0)                  # (x, n, radius of its stand's foot): mid-floor
DESK = (168.0, 760.0, 220.0, 100.0)           # (deg round the wall, r of its middle, half-length, half-width)
HEARTH = (210.0, 720.0, 180.0)                # (deg, r, radius): a round stone hearth, cold
COT = (8.0, 760.0, 250.0, 125.0)              # (deg, r, half-length, half-width): along the east wall
SHELF_ARCS = ((27.0, 74.0), (106.0, 150.0))   # the bookshelves round the back wall (degrees), either side
SHELF_DEPTH = 140.0                           # of the round window at 90
WINDOW_DEG = 90.0
# the floor each takes, as bands along the wall: (from deg, to deg, inner radius)
BANDS = [
    (-12.0, 27.0, 620.0),                     # the cot
    (SHELF_ARCS[0][0], SHELF_ARCS[0][1], R - 14 - SHELF_DEPTH),
    (SHELF_ARCS[1][0], SHELF_ARCS[1][1], R - 14 - SHELF_DEPTH),
    (150.0, 186.0, 640.0),                    # the desk
    (186.0, 226.0, 660.0),                    # behind and round the hearth
]


def band(a0, a1, r_in, step=4.0):
    """A wall band as a polygon in WORLD coords: from ``a0`` to ``a1`` degrees, ``r_in`` out past the wall."""
    n = max(2, int(abs(a1 - a0) / step) + 1)
    angs = [a0 + (a1 - a0) * i / (n - 1) for i in range(n)]
    return [W(*polar(a, R + 60)) for a in angs] + [W(*polar(a, r_in)) for a in reversed(angs)]


def at(deg, r):
    return polar(deg, r)


# ---- the walkable floor: the round room, the doorstep through the doorway, minus the furniture
P.walk.disc(W(0, 0), R - 14)
P.walk.poly([W(-DOOR_HALF, -R - STEP_OUT), W(DOOR_HALF, -R - STEP_OUT), W(DOOR_HALF, -R + 40), W(-DOOR_HALF, -R + 40)])
for a0, a1, r_in in BANDS:
    P.walk.cut_poly(band(a0, a1, r_in))
P.walk.cut_disc(W(*at(HEARTH[0], HEARTH[1])), HEARTH[2] + 20)
P.walk.cut_disc(W(*CRADLE[:2]), CRADLE[2] + 20)

# ---- the door: a zone across the doorstep, beyond the wall
P.exit("to_lane", L.door_zone("south", 0, DOOR_HALF, 250)(ZC - R - STEP_OUT))

# ---- arrivals: just inside the door, looking into the room (0 = the default spawn, 1 = from the lane)
P.arrival(0, W(0, -R + 270), L.FACE["north"])
P.arrival(1, W(0, -R + 240), L.FACE["north"])

# ---- people
# The Elder is one man in three places, one per story state (the field.toml gates the rows so exactly one
# ever stands): at his desk over the maps until he has asked you (Elder); at the round window watching the
# north while you are away (Elder_waiting); by the cold hearth, at ease, once the stone is home (Elder_home).
# Three spots, not one: rows on one spot read as a jam to every checker, gated or not.
P.npc("Elder", W(-410, 220), L.FACE["south"])           # by the desk, turned to the door
P.npc("Elder_waiting", W(-300, 560), L.FACE["south"])  # beside the round window (clear of the cradle on screen)
P.npc("Elder_home", W(-300, -200), L.FACE["south"])    # by the hearth
P.npc("Apprentice", W(400, -330), L.FACE["west"])      # by the foot of the cot, until the stone is home
P.npc("Apprentice_after", W(350, 420), L.FACE["south"])   # at the east shelves, after

# ---- logic zones (what they do is in the field.toml)
# ONE zone and one row: its line holds in every story state. (A second, flag-gated row on the same zone would
# overlap it, and the engine answers only the first region that contains the player.)
P.event("cradle_look", L.rect(-150, ZC + 120 - 270, 150, ZC + 120 - 125))   # stand at the cradle's front, press

# ---- spots the field.toml / art pass use
P.marker("cradle", W(*CRADLE[:2]))
P.marker("desk", W(*at(DESK[0], DESK[1])))
P.marker("hearth", W(*at(HEARTH[0], HEARTH[1])))
P.marker("window", W(*polar(WINDOW_DEG, R)))
# where the waiting Elder walks to meet you in the hand-over scene: open floor south-west of the cradle, ~340
# in front of the door arrivals (he stops well short of the player) and ~240 from Elder_home's spot (that row
# is never standing during the scene, but the cutscene checker reads every row as present)
P.marker("greet", W(-120, -360))

# ---- what a character can stand behind: pass index -> (name, the ground spot that gives its depth)
P.piece(10, "front", W(0, -R))                          # the wall stub and the door posts
P.piece(11, "hanging", W(0, -60))                      # the beam overhead, its dark lantern and herbs
P.piece(12, "cradle", W(*CRADLE[:2]))                  # mid-floor: one can walk round behind it
P.piece(13, "hearth", W(*at(HEARTH[0], HEARTH[1])))    # its tripod and pot stand past a walker north of it
P.piece(14, "desk", W(*at(DESK[0], DESK[1] - 60)))     # its near edge; a walker by its north end is behind it

if __name__ == "__main__":
    v, t, loops = P.walkmesh()
    print(len(v), "verts", len(t), "tris")
    for w in P.check(loops, v, t):
        print("WARNING", w)

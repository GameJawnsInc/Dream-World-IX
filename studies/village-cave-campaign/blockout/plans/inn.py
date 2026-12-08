"""HM_INN (31603) -- the Lantern Inn. The ground plan.

A cut-away round room, the same kind of picture as the room inside Vivi's house
(studies/field-painting/vivi-house/plan_room.py): the front of the wall is sawn down to a low stub so the
camera sees in, the front of the roof is gone. The door is due south in that front wall; a doorstep runs out
from it into the square, and the way out is a zone across the doorstep beyond the wall.

Round the wall, counter-clockwise from the door (the camera's view: the right wall, the back, the left):
  - the right (east) wall: the item shop -- a stall of shelves under an awning, a counter in front, the
    shopkeeper between the two
  - the back-right: the staircase, climbing the wall from the east to a landing at the back (upstairs, the
    rooms in the hat roof); barrels stored beneath it
  - the back-left: the inn's curved counter, bowing out into the room from the north-west wall, the
    innkeeper behind it, oil cans and casks on the shelves behind him
  - the left (west) wall: the hearth and its chimney; the save moogle stands by the hearth. The notice of
    rooms hangs on the landing's front post, over the nook between the counter and the stair
  - mid-floor: two round tables with stools, a lamplighter standing between the counter and the hearth
Two lanterns hang from a beam across the roof (the inn burns oil: the lamp-stone is gone).

Room coordinates (east, north) with the room's centre at the origin, then W() puts the centre at world
z = ZC, as the Vivi room does, so the floor sits in the middle rows of the "int" camera.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import planlib as L  # noqa: E402

ZC = -600.0                     # world z of the room's centre
RF = 1080.0                     # the inner face of the round wall
WALL_H = 880.0
DOOR_HALF = 190.0               # half the doorway
STEP_OUT = RF + 340.0           # how far south of the centre the doorstep (and the walkmesh) runs

# what stands on the floor (room coordinates)
COUNTER_C = (-760.0, 760.0)     # the inn counter is an arc round this point on the north-west wall ...
COUNTER_R = 420.0               # ... at this radius (centre line), from the west wall round to the back wall
COUNTER_T = (-122.0, 32.0)      # its span, degrees about COUNTER_C (0 = east, 90 = north)
COUNTER_HALF = 45.0             # half its depth
STAIR = (26.0, 120.0)           # the staircase's span round the wall, degrees about the room's centre
                                # (it runs on from the shop and its landing reaches over the counter's end)
STAIR_IN = 870.0                # its inner edge (it runs from here out to the wall)
SHOP = (-24.0, 26.0)            # the shop stall's span round the east wall
SHOP_IN = 820.0                 # the front of its counter
SHOP_SPLIT = 2.5                # the stall is two front pieces, split at the shopkeeper's bearing: the south half
                                # (14) stands in front of him; the north half (16) stands in front of nobody at
                                # the counter -- perspective draws it leftward over a walker west of the stall,
                                # so its depth spot is its own north end, not mid-stall
CRATES = (-40.0, -23.0, 860.0)  # stock crates by the low south end of the east wall: (from, to deg, inner radius)
HEARTH_A = 190.0                # the hearth, set into the west wall: a half-round of stone centred ON the
HEARTH = (1075.0 * math.cos(math.radians(HEARTH_A)), 1075.0 * math.sin(math.radians(HEARTH_A)))
HEARTH_R = 330.0                # wall, so its edge meets the wall square (no sliver of floor between); wide
                                # enough to take the firebox's front corners (scenes/inn.py: FIREBOX_*)
TABLES = {"table_far": (120.0, 330.0), "table_near": (420.0, -420.0)}
TABLE_CUT = 270.0               # a table and its ring of stools
NOTICE = (104.0, 890.0)         # the notice of rooms: a board on the landing's front post (degrees, radius about
                                # the centre), facing the camera; read from the nook between counter and stair.
                                # Not on the west wall: from this camera the chimney hides it.
WEST_BAY = (150.0, 206.0)       # the west wall between the counter and the hearth: not walkable, because the
WEST_BAY_IN = 760.0             # chimney hides it from the camera (a walker there would draw over the chimney)

INNKEEPER = (-523.0, 523.0)     # behind the counter, ~135 beyond the floor's edge (talk reach is ~190)
SHOPKEEPER = (925.0, 40.0)      # behind the shop counter
LAMPLIGHTER = (-650.0, -130.0)  # by the hearth, north of the save moogle (was (-520, 60): due south of the Innkeeper, hiding him)
SAVE = (-620.0, -470.0)         # the save moogle, by the hearth
ARRIVE = (0.0, -800.0)          # just inside the door


def W(p):
    """Room coordinates -> world (x, z)."""
    return (float(p[0]), float(p[1]) + ZC)


def polar(deg, r, c=(0.0, 0.0)):
    a = math.radians(deg)
    return (c[0] + r * math.cos(a), c[1] + r * math.sin(a))


def sector(a0, a1, r0, r1, n=24, c=(0.0, 0.0)):
    """An annular sector (degrees, radii) as a polygon, in room coordinates."""
    outer = [polar(a0 + (a1 - a0) * i / n, r1, c) for i in range(n + 1)]
    inner = [polar(a1 - (a1 - a0) * i / n, r0, c) for i in range(n + 1)]
    return outer + inner


def Wpoly(pts):
    return [W(p) for p in pts]


P = L.Plan("inn")
P.notes = [
    "The Lantern Inn, off the square: the innkeeper (rooms full), the item shop and a save moogle.",
    "A cut-away round room on the 'int' camera; the door is due south, the doorstep leads back to the square.",
]

# ---- the walkable floor: the round room, the doorway and the doorstep, minus what stands on it
P.walk.disc(W((0, 0)), RF - 12)
P.walk.poly(Wpoly(L.rect(-DOOR_HALF, -STEP_OUT, DOOR_HALF, -RF + 80)))
P.walk.cut_disc(W(COUNTER_C), COUNTER_R + COUNTER_HALF + 10)           # the counter and the alcove behind it
P.walk.cut_poly(Wpoly(sector(STAIR[0], STAIR[1], STAIR_IN, RF + 200)))  # the staircase
P.walk.cut_poly(Wpoly(sector(SHOP[0], SHOP[1], SHOP_IN, RF + 200)))     # the shop stall
P.walk.cut_poly(Wpoly(sector(CRATES[0], CRATES[1], CRATES[2], RF + 200)))   # the crates of stock south of it
P.walk.cut_disc(W(HEARTH), HEARTH_R)                                    # the hearth
P.walk.cut_poly(Wpoly(sector(WEST_BAY[0], WEST_BAY[1], WEST_BAY_IN, RF + 200)))   # the bay behind the chimney
for name, c in TABLES.items():
    P.walk.cut_disc(W(c), TABLE_CUT)

# ---- the door: a zone across the doorstep, outside the wall (the walk-out edge first)
P.exit("to_square", L.door_zone("south", 0.0, DOOR_HALF, 300.0)(W((0, -STEP_OUT))[1]))

# ---- arrivals: 0 = the default spawn, 1 = in from the square
P.arrival(0, W(ARRIVE), L.FACE["north"])
P.arrival(1, W(ARRIVE), L.FACE["north"])

# ---- people
P.npc("Innkeeper", W(INNKEEPER), 224)                  # faces south-east, out over the counter at the room
P.npc("Shopkeeper", W(SHOPKEEPER), L.FACE["west"])
P.npc("Lamplighter", W(LAMPLIGHTER), L.FACE["east"])
# the two behind counters stand on islands of walkmesh of their own: off the floor the engine would move them
# (in-game, both were reset to one spot on the open floor, drawn inside each other)
P.island(W(INNKEEPER), 70, "the Innkeeper, behind the counter")
P.island(W(SHOPKEEPER), 70, "the Shopkeeper, behind the stall")

# ---- logic zones and spots (what they do is in the field.toml)
_nx, _nn = polar(*NOTICE)
P.event("notice", Wpoly(L.rect(_nx - 130, _nn - 300, _nx + 150, _nn - 40)))   # the floor in front of the board
P.marker("save", W(SAVE))                              # the [[savepoint]] moogle (zone: SAVE_ZONE below)
SAVE_ZONE = Wpoly(L.rect(SAVE[0] - 210, SAVE[1] - 210, SAVE[0] + 210, SAVE[1] + 210))
# The [[savepoint]] is NOT joined by name (scene.toml has no savepoint rows): HM_INN/hm_inn.field.toml carries a hand
# copy of SAVE_ZONE and W(SAVE). Check the copy here, so moving the moogle cannot silently strand it.
try:
    import tomllib
    _ft = Path(__file__).resolve().parents[2] / "HM_INN" / "hm_inn.field.toml"
    _sp = tomllib.loads(_ft.read_text(encoding="utf-8"))["savepoint"][0]
    if [tuple(map(float, q)) for q in _sp["zone"]] != [tuple(q) for q in SAVE_ZONE] or tuple(map(float, _sp["pos"])) != W(SAVE):
        print(f"WARNING inn: hm_inn.field.toml [[savepoint]] is stale -- zone should be "
              f"{[[round(c) for c in q] for q in SAVE_ZONE]}, pos {[round(c) for c in W(SAVE)]}")
except (ImportError, OSError, KeyError, IndexError):
    pass

# ---- what a character can stand behind: pass index -> (name, the ground spot that gives its depth)
P.piece(10, "front", W((0, -RF)))                      # the sawn-off front wall and the door posts
P.piece(11, "counter", W((-560, 505)))                 # the inn counter (the innkeeper, at n 523, is behind it)
P.piece(12, "table_near", W(TABLES["table_near"]))
P.piece(13, "table_far", W(TABLES["table_far"]))
P.piece(14, "shop", W((850, -40)))                     # the stall's south half (the shopkeeper is behind it)
P.piece(16, "shop_n", W(polar(SHOP[1], SHOP_IN + 15)))  # its north half, by its north post: walkers along the
                                                       # frontage draw over it
P.piece(15, "hanging", W((0, 100)))                    # the roof beam and its two lanterns

if __name__ == "__main__":
    v, t, loops = P.walkmesh()
    print(len(v), "verts", len(t), "tris")
    for w in P.check(loops, v, t):
        print("WARNING", w)

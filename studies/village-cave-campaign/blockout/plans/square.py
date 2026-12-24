"""HM_SQUARE (31600) -- Hollowmere Square. The ground plan. THE CAMPAIGN STARTS HERE (entrance 0).

The heart of the village: a broad round plaza of packed pink-tan earth in a forest hollow, ringed by
round hat-roofed huts. In the middle stands the lamp-stone SHRINE -- a round stone plinth with an empty
iron lantern-cage on a short pillar, where the stone sat until the roots took it. Walk all round it.

  - back-left (north-west): the Lantern Inn, the biggest building, its door facing south (to_inn)
  - back-right (north-east): a lane running north between two huts, out of sight (to_gate)
  - west edge (left): a lane leaving west to Pond Lane (to_lane), running right off the picture
  - the front (south) edge of the plaza passes behind a low wattle fence (front piece 11)

(east, north) world units; north is into the picture, the camera is south. Camera preset "ext_wide"
(768 x 448, pans sideways): the bottom canvas row is z ~ -2700, row 250 is z ~ -500, row 200 is z ~ +540;
the canvas's left edge is x ~ -2810 at z -1250 and x ~ -3270 at z -400.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import planlib as L  # noqa: E402

P = L.Plan("square")
P.notes = [
    "Hollowmere's heart and the campaign's first screen (New Game lands at entrance 0, facing the shrine).",
    "The empty shrine says what is wrong before anyone speaks: the lamp-stone is gone, the lanterns are dark.",
    "Three ways on: the Lantern Inn (back-left), Pond Lane and the Elder (west), the North Gate lane (back-right).",
    "After stone_returned the shrine reads lit (the art pass owes a lit variant of the cage), and the story ends there.",
]

# the plaza: an ellipse, wider than deep (the wide camera shows far more x than z)
PCX, PCZ = 0.0, -600.0             # plaza centre
PRX, PRZ = 1750.0, 1250.0          # plaza radii: x -1750..1750, z -1850..650
SHRINE = (0.0, -500.0)             # the lamp-stone shrine's centre
SHRINE_R = 350.0                   # its plinth
INN_DOOR = (-1650.0, 600.0)        # the Lantern Inn's door (south face of a 700-radius drum at z 1300)
GATE_END = (2100.0, 1450.0)        # the north end of the gate lane
WEST_END = (-2620.0, -1250.0)      # the west lane's end, at the canvas's left edge


def ellipse(cx, cz, rx, rz, n=48):
    return [(cx + rx * math.cos(2 * math.pi * k / n), cz + rz * math.sin(2 * math.pi * k / n)) for k in range(n)]


def on_ring(deg, out=0.0):
    """A point on the plaza's rim at angle ``deg`` (counter-clockwise from east), ``out`` beyond it."""
    a = math.radians(deg)
    return (PCX + (PRX + out) * math.cos(a), PCZ + (PRZ + out) * math.sin(a))


# ---- the walkable floor
P.walk.poly(ellipse(PCX, PCZ, PRX, PRZ))                                                     # the plaza
P.walk.ribbon([(-1150, -350), (-1550, 120), (-1650, 380), INN_DOOR], 320)                                # up to the inn door
P.walk.ribbon([(1050, -350), (1850, 150), (2080, 800), (2100, 1150), GATE_END], 260)                     # the gate lane, north-east
P.walk.ribbon([(-1450, -950), (-2050, -1180), WEST_END], 260)                              # the west lane to Pond Lane
P.walk.cut_disc(SHRINE, SHRINE_R)                                                           # the shrine's plinth
P.walk.cut_disc((700, 380), 110)                                                            # the hand water-pump

# ---- doors
P.exit("to_inn", L.door_zone("north", INN_DOOR[0], 210, 280)(INN_DOOR[1]))
P.exit("to_gate", L.door_zone("north", GATE_END[0], 260, 320)(GATE_END[1]))
P.exit("to_lane", L.door_zone("west", WEST_END[1], 260, 330)(WEST_END[0]))

# ---- arrivals: 0 = New Game / default spawn, then one per door that leads here (rooms.py)
P.arrival(0, (0, -1500), L.FACE["north"])                 # south-centre of the plaza, facing the shrine
P.arrival(1, (-2120, -1220), L.FACE["east"])              # in from Pond Lane, at the west end
P.arrival(2, (2060, 860), L.FACE["south"])                # down the lane from the North Gate
P.arrival(3, (-1610, 150), L.FACE["south"])               # out of the inn door

# ---- people
P.npc("Shrine Keeper", (-640, -760), 224)                 # by the shrine, facing south-east (toward the plaza)
P.npc("Lamplighter", (1250, -1150), 224)                  # by the dark lantern post at the plaza's south-east rim
P.npc("Child", (330, 230), L.FACE["east"])                # playing by the water-pump
# once the stone is home (stone_returned) the two grown-ups stand elsewhere, with new lines
P.npc("Shrine Keeper_lit", (640, -760), 80)               # admiring the lit cage from its east side, facing it (west-north-west)
P.npc("Lamplighter_lit", (950, -150), L.FACE["south"])    # off duty, idling on the plaza

# ---- logic zones: the shrine reads two ways from the same spot (field.toml gates them on stone_returned): while the
# stone is gone a look at the empty cage, and once it is home the scene that ends the story
SHRINE_ZONE = L.rect(-260, -1150, 260, -860)              # the plaza in front of the plinth's south face
P.event("shrine_dark", SHRINE_ZONE)
# A [[cutscene]] is NOT joined by name (scene.toml has no rows for it): HM_SQUARE/hm_square.field.toml carries a hand copy
# of SHRINE_ZONE as the ending's trigger. Check the copy here, so moving the shrine cannot silently strand the ending.
try:
    import tomllib
    _ft = Path(__file__).resolve().parents[2] / "HM_SQUARE" / "hm_square.field.toml"
    _end = [c for c in tomllib.loads(_ft.read_text(encoding="utf-8"))["cutscene"] if c.get("then_warp") == "end"][0]
    if [tuple(map(float, q)) for q in _end["trigger"]["zone"]] != [tuple(q) for q in SHRINE_ZONE]:
        print(f"WARNING square: the ending's zone in hm_square.field.toml is stale -- it should be "
              f"{[[round(c) for c in q] for q in SHRINE_ZONE]}")
except (ImportError, OSError, KeyError, IndexError):
    pass

# ---- set dressing whose spot the logic does not need (the piece below records it)
LAMP_POST = on_ring(-35, 90)                              # the Lamplighter's dark lantern, on the south-east rim

# ---- what a character can stand behind: pass index -> (name, the ground spot that gives its depth)
P.piece(10, "shrine", SHRINE)
P.piece(11, "fence", on_ring(238, 170))                   # the low wattle fence the plaza's front rim passes behind
P.piece(12, "pump", (700, 380))                            # the hand water-pump, standing on the plaza
P.piece(13, "lamppost", LAMP_POST)                         # the south-east lantern post (in front of the rim)

if __name__ == "__main__":
    v, t, loops = P.walkmesh()
    print(len(v), "verts", len(t), "tris")
    for w in P.check(loops, v, t):
        print("WARNING", w)

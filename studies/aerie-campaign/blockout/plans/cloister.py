"""HG_CLOISTER (31701) -- Highgale Heights, the Cloister Terraces. The ground plan.

The hub of the Cloister of Nine Bells: an old monastery's courtyard cut into the cliff in four terraces, each a long
band across the wide picture, stepping up away from the camera to the bell tower at the back. Flights cut in the rock
join them, zigzagging west, east, west. West of the terraces and in front of the lowest one the cliff falls into the
Mist; east and behind them the rock rises, and the Rain Hall is carved into it.

  - the LOWER COURT (0), at the front: the stair down to the Lift Landing leaves by an arch at its west end (to_lift);
    the stair down to the Gale Walk leaves through gate posts in its front edge (to_flagstair). A child plays at
    Dragon Knight jumps; a fog net on the lip above drips into a carved channel at the foot of the wall, and the
    channels drain into a round cistern at the east end.
  - the MIDDLE COURT (320): Mobell the save moogle (west), a refugee mother, the shop's stall against the next wall
    (east: Burmecian goods, spears).
  - the UPPER COURT (640): one of the Nine Bells in a stone frame at its west end; at its east end the Rain Hall's
    door, carved into the cliff (to_rainhall). A second fog net on its lip.
  - the HIGH LEDGES (960), at the back: Sir Corvin drills a young knight beside the empty spear rack; stone jump
    posts stand out over the drop to the west. The bell tower rises from its back edge, its door facing the camera
    (to_bellloft): the Bell Loft is at the top, above the picture.

(east, north) world units; north is into the picture, the camera is south. Camera "ext_wide" (pitch 28, 768 x 448,
scrolls sideways): the lower court lies about canvas rows 395-290, the middle court 280-225, the upper court
190-150, the high ledges 125-100; the floor spans columns ~50-750.

A tall thing on a terrace's lip is a front piece, and from this camera it covers the floor of the terraces behind
and above it: the bell frame on the upper court hides a strip of the high ledges. Nobody is placed to stand in such
a strip (the people, arrivals, the save moogle and the walk's spots were each checked against the front pieces'
painted pixels after the render); move a person or a piece and check again.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hm  # noqa: E402

hm.use_our_rooms()
import planlib as L  # noqa: E402

P = L.Plan("cloister")
P.notes = [
    "The hub of the Bells: four terraces round the bell tower, the shop, Mobell the save moogle, Sir Corvin.",
    "Four doors: down to the Lift Landing (west), down to the Gale Walk (front), the Rain Hall (east, upper "
    "court), the Bell Loft (the tower, at the top).",
]

LOW, MID, UP, HIGH = 0.0, 320.0, 640.0, 960.0
W12, W23, W34, BACK = -1450.0, -650.0, 150.0, 900.0      # the three walls (z) and the high ledges' back edge
FRONT = -2300.0                                          # the lower court's front edge (the cliff)
WEST = -2050.0                                           # the upper three terraces' west ends (the drop)
LIFT_X = -2100.0                                         # the lower court's west end: the arch down to the lift
TOWER_X = 300.0                                          # the bell tower's door (its front face is at z = BACK)
GALE_X = 1300.0                                          # the gate posts down to the Gale Walk
RAIN_X = 2500.0                                          # the Rain Hall's door, in the east cliff
FLIGHT_A = ((-900.0, -1750.0), (-900.0, -1150.0))        # lower court -> middle court (west)
FLIGHT_B = ((1000.0, -950.0), (1000.0, -350.0))          # middle court -> upper court (east)
FLIGHT_C = ((-250.0, -150.0), (-250.0, 450.0))           # upper court -> high ledges (centre-west)

# ---- the floors (each lower one runs up to the foot of the wall above it)
P.terrace([(LIFT_X, -1950), (-1700, FRONT), (2150, FRONT), (2150, W12), (-1950, W12), (LIFT_X, -1550)], LOW)
P.terrace([(WEST, W12), (2200, W12), (2200, W23), (WEST, W23)], MID)
P.terrace([(WEST, W23), (RAIN_X, W23), (RAIN_X, W34), (WEST, W34)], UP)
P.terrace([(WEST, W34), (1300, W34), (1300, BACK), (WEST, BACK)], HIGH)
P.wall_line([(-2150, W12), (2200, W12)])
P.wall_line([(-2100, W23), (2250, W23)])
P.wall_line([(-2100, W34), (1350, W34)])
P.stair(FLIGHT_A[0], FLIGHT_A[1], LOW, MID, 150)
P.stair(FLIGHT_B[0], FLIGHT_B[1], MID, UP, 150)
P.stair(FLIGHT_C[0], FLIGHT_C[1], UP, HIGH, 150)

# ---- what stands on the floor
STALL = L.rect(1580, -830, 1970, W23)                    # the shop's stall, against the upper court's wall
BELL = (-1700.0, -575.0)                                 # the bell frame on the upper court's west lip
CISTERN = ((1750.0, -1800.0), 190.0)                     # the cistern the channels drain into, on the lower court
P.walk.cut_poly(STALL)
P.walk.cut_poly(L.rect(WEST - 50, W23, BELL[0] + 250, -480))
P.walk.cut_disc(*CISTERN)

# ---- doors
P.exit("to_lift", L.door_zone("west", -1750, 200, 280)(LIFT_X))
P.exit("to_flagstair", L.door_zone("south", GALE_X, 200, 280)(FRONT))
P.exit("to_rainhall", L.door_zone("east", -250, 200, 280)(RAIN_X))
P.exit("to_bellloft", L.door_zone("north", TOWER_X, 170, 250)(BACK))

# ---- arrivals: 0 = the default spawn (debug warp), then one per door that leads here
P.arrival(0, (300, -1900), L.FACE["north"])              # the lower court's middle, facing up the terraces
P.arrival(1, (-1600, -1750), L.FACE["east"])             # up the stair from the Lift Landing, through the arch
P.arrival(2, (2050, -250), L.FACE["west"])               # out of the Rain Hall
P.arrival(3, (TOWER_X, 420), L.FACE["south"])            # down the tower stair from the Bell Loft
P.arrival(4, (GALE_X, -1830), L.FACE["north"])           # up the stair from the Flag Stair, between the gate posts

# ---- people (Mobell the save moogle is a [[savepoint]], placed by the marker "save" and SAVE_ZONE below)
P.npc("Child", (750, -1700), L.FACE["west"])             # the lower court: playing at Dragon Knight jumps
P.npc("Mother", (250, -1280), L.FACE["south"])           # the middle court, near its lip, watching the child below
P.npc("Shopkeeper", (1775, -1030), L.FACE["south"])      # in front of the stall
P.npc("Corvin", (-1250, 650), L.FACE["west"])            # the high ledges, beside the empty spear rack
P.npc("Trainee", (-1450, 330), L.FACE["west"])           # a young knight, facing the jump posts (east of the
                                                         # strip the bell frame hides)

# ---- logic zones and spots (what they do is in the field.toml)
P.event("fognet", L.rect(-420, -1720, -80, -1540))      # the lower court, under the fog net on the lip above
P.event("bell", L.rect(BELL[0] + 250, -470, BELL[0] + 500, -280))   # the upper court, beside the bell frame (east)
P.event("spear_rack", L.rect(-1760, 560, -1440, 760))    # the high ledges, in front of the empty rack
SAVE = (-1500.0, -1000.0)                                # Mobell, on the middle court's west side
P.marker("save", SAVE)
SAVE_ZONE = L.rect(SAVE[0] - 210, SAVE[1] - 210, SAVE[0] + 210, SAVE[1] + 210)
# The [[savepoint]] is NOT joined by name (scene.toml has no savepoint rows): HG_CLOISTER/hg_cloister.field.toml carries
# a hand copy of SAVE_ZONE and SAVE. Check the copy here, so moving the moogle cannot silently strand it.
try:
    import tomllib
    _ft = Path(__file__).resolve().parents[2] / "HG_CLOISTER" / "hg_cloister.field.toml"
    _sp = tomllib.loads(_ft.read_text(encoding="utf-8"))["savepoint"][0]
    if [tuple(map(float, q)) for q in _sp["zone"]] != [tuple(map(float, q)) for q in SAVE_ZONE] \
            or tuple(map(float, _sp["pos"])) != SAVE:
        print(f"WARNING cloister: hg_cloister.field.toml [[savepoint]] is stale -- zone should be "
              f"{[[round(c) for c in q] for q in SAVE_ZONE]}, pos {[round(c) for c in SAVE]}")
except (ImportError, OSError, KeyError, IndexError):
    pass

# ---- what a character can stand behind: pass index -> (name, the ground spot that gives its depth)
P.piece(10, "fognet_lo", (-250, W12 + 30))               # the fog net on the middle court's lip
P.piece(11, "fognet_hi", (1500, W23 + 30))               # the fog net on the upper court's lip
P.piece(12, "bellframe", BELL)                           # the bell frame on the upper court's west lip
P.piece(13, "liftgate", (LIFT_X + 20, -1750))            # the arch over the stair down to the lift
P.piece(14, "galegate", (GALE_X, FRONT + 10))            # the gate posts over the stair down to the Gale Walk
# The art pass's pieces (artpass/cloister.py): what the occlusion audit found standing or strung in front of floor.
# The blockout scene draws none of them (its flag lines and its stall are in the plate).
P.piece(15, "stall", (1775, W23 - 50))                   # the shop's stall: its awning stands above the upper court's lip
P.piece(16, "cistern", CISTERN[0])                       # the cistern's rim and the jars round it
P.piece(17, "flags_bell", (-100, W23 + 30))              # the flag line from the bell frame along the upper court's lip to its net
P.piece(18, "flags_mid", (820, -1125))                   # the flag line from the lower fog net across to the stall
P.piece(19, "flags_rain", (2150, W23 + 60))              # the flag line from the upper fog net to the Rain Hall's front
P.piece(20, "washing", (470, W23 - 60))                  # the washing on the middle court: its line stands above the upper court's lip (the scale pass)

if __name__ == "__main__":
    v, t, loops = P.walkmesh()
    print(len(v), "verts", len(t), "tris")
    for w in P.check(loops, v, t):
        print("WARNING", w)

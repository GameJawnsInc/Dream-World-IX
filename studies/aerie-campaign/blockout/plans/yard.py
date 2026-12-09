"""HG_YARD (31711) -- Thistle Spur, the Drill Yard. The ground plan.

The deserters' camp on the back of Thistle Spur, through the Spur Gate: a swept yard, neat as a parade ground, made
of a wrecked ship. Their small Alexandrian transport, the *Thistle*, crash-landed here and cannot fly down: its hull
lies keel up as the barracks, its stern cabin broke off in the crash and is the captain's quarters, and the planks
of the hull's near end went into the palisade at the gate. Seen from the south (camera "ext_wide", pitch 28, 768 x
448, scrolling sideways), one level (0) all over:

  - the WAY IN from the gate up the bottom edge in the middle (to_gate; arrival 1 just inside it, facing north into
    the yard), through a kerb of whitewashed stones that edges the yard along its front and its east side;
  - on the left the SHOULDER of the Heights rising in strata, and against its foot the wreck: the STERN CABIN at the
    front-left, broken off and lying canted (its west side sunk, its walls leaning away from the yard), its stern
    windows facing us, cracked, a door cut into its east side (to_cabin; arrival 2 just outside it, facing east into
    the yard); behind it the HULL, keel up, end on to the gate and running north up the picture, its near (south) end
    stripped to the ribs: the ribs are the barracks' porch, a plank bulkhead with the door set back under them, the
    duty roster on a board at their foot; its bow swung a little east of north, so its flank shows. Sir Konrad by the
    porch's east corner;
  - in the middle the DRILL GROUND, swept and open, its square marked out in whitewashed pebbles (in HG_YARD_H the
    hunters' airship lands in it: marker "airship"), a flagstone walk up to it from the gate; two soldiers drill at
    the practice dummies along the east kerb, a corporal behind them calling the time;
  - on the right, past the east kerb, VEGETABLE TERRACES climbing the spur's east rim behind dry-stone walls, a
    windbreak along the crest, the washing lines on the flat strip in front of them nearest the gate (the one-armed
    soldier there), the dummies and the rack of spear dummies put away further up; beyond the lip the Mist;
  - at the back the FORGE in the right corner (Sergeant Margit before it), and the PATH to the Signal Tower leaving
    north up the middle between two signal-flag poles (to_tower; arrival 3 just inside it, facing back down into the
    yard); the tower stands on the spur's tip far up the picture;
  - Mothie the save moogle right of the way in.

The Spur Gate's render (its camp sketch over the palisade) has the same arrangement -- the hull keel up, end on, left
of the gate's axis, its stripped ribs toward the gate; the beds and the washing line right of the axis -- on a
narrower spur, with the hull further back: the ext_wide yard needs the room's whole width. This plan's x = 0 is the
gate's axis (the Gate plan's GX).

(east, north) world units; north is into the picture, the camera is south. Canvas: the front kerb on row ~408, z 0
on row 224, the back edge (z 1300) on row ~172, the tower path's end (z 2750) on row ~131; the floor spans columns
~24-673 at the front.

Nothing on the open floor stands tall: everything a walker could pass behind (the cabin, the hull, the forge, the
dummies, the flag poles) stands past the floor's edge, so the blockout needed no front piece. THE ART PASS ADDS ONE
(10, "mothie"): Mothie's mail barrel with its awning and pennant, on the front kerb's line right of the way in. It
stands south of the floor's front edge, so every walker it overlaps on screen is behind it.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hm  # noqa: E402

hm.use_our_rooms()
import planlib as L  # noqa: E402

P = L.Plan("yard")
P.notes = [
    "The deserters' hub on Thistle Spur: the barracks in the Thistle's overturned hull, the captain's quarters in its "
    "broken-off stern cabin, the forge (Sergeant Margit's shop), Mothie the save moogle, the drill ground.",
    "Three doors: back to the Spur Gate (the bottom edge), the Captain's Quarters (the cabin's door), the Signal "
    "Tower (the path north). In HG_YARD_H the hunters' airship lands on the drill ground (marker airship).",
]

# ---- the floor's edges (one level, 0)
FRONT = -2400.0                  # the front kerb
EAST = 1650.0                    # the east kerb; past it the dummies, the rack, the washing lines, then the terraces
BACK = 1300.0                    # the back edge: the forge's front, the foot of the spur's back beyond
WEST = -2050.0                   # the front-left, below the cabin

# ---- the wreck (the scene builds it from these)
HULL_X, HULL_N0 = -1100.0, -500.0                        # the keel's line starts here, at the stern (near) end
HULL_LEN, HULL_YAW = 2800.0, -14.0       # its length; its bow swung a little east of north (clockwise seen from above):
                                         # still end on to the gate, its east flank turned enough to the camera to read
HULL_BEAM, HULL_H = 520.0, 780.0                         # half the beam at the gunwales; the keel's height
STRIP = 0.16                                             # the fraction stripped to the ribs at the near end
FLANK = HULL_BEAM + 130.0        # the floor's edge along the hull's east side: this far out from its keel line
PORCH = -120.0                   # the floor's edge before the ribs, this far short of the stern (the roster board between)


def hull_at(across, along):
    """A ground point in the hull's own frame (across: out from its keel line, east +; along: from the stern) -> (x, z)."""
    a = math.radians(HULL_YAW)
    return (HULL_X + across * math.cos(a) - along * math.sin(a), HULL_N0 + across * math.sin(a) + along * math.cos(a))


HULL_N1 = hull_at(0.0, HULL_LEN)[1]                      # the bow's end
CABIN = (-2000.0, -1050.0)       # the stern cabin's middle: 1000 across its beam, 700 fore and aft
CABIN_W, CABIN_D = 1000.0, 700.0
CABIN_YAW = -10.0                # turned a little clockwise (seen from above): its stern face a touch toward the west
CABIN_ROLL = 12.0                # rolled over toward the shoulder: its walls lean west, its west side sunk in the ground
E_BASE = CABIN_W / 2 * math.cos(math.radians(CABIN_ROLL))   # how far east of its middle its east wall meets the ground
DOOR_V = 40.0                    # the door cut into its east side, this far north of the side's middle


def cabin_pt(u, v):
    """A ground point in the cabin's own frame (u across its beam, east; v fore and aft, north) -> (x, z)."""
    a = math.radians(CABIN_YAW)
    return (CABIN[0] + u * math.cos(a) - v * math.sin(a), CABIN[1] + u * math.sin(a) + v * math.cos(a))


CAB_NE = cabin_pt(E_BASE + 20.0, CABIN_D / 2 + 30.0)     # the floor's edge round the cabin's east side and stern
CAB_SE = cabin_pt(E_BASE + 20.0, -CABIN_D / 2 - 20.0)
CAB_SW = cabin_pt(-CABIN_W / 2 - 100.0, -CABIN_D / 2 - 20.0)
CAB_FACE = int(round((270.0 - CABIN_YAW) / 360.0 * 256.0)) % 256   # the facing byte out of its door (east, turned)

# ---- the way to the tower, the forge
PATH = [(340.0, 1100.0), (360.0, 2750.0)]
PATH_HW = 200.0
FORGE = (700.0, 1350.0, 1650.0, 1900.0)                  # x0, z0, x1, z1: the forge's footprint, past the back edge
TOWER = (250.0, 5200.0)                                  # the Signal Tower on the spur's tip (drawn far off)

# the stern line runs on west of the cabin's corner to the floor's west edge
_t = (WEST - CAB_SE[0]) / (CAB_SW[0] - CAB_SE[0])
CAB_W_EDGE = (WEST, CAB_SE[1] + (CAB_SW[1] - CAB_SE[1]) * _t)
_l = (BACK - HULL_N0 - FLANK * math.sin(math.radians(HULL_YAW))) / math.cos(math.radians(HULL_YAW))
FLANK_N = hull_at(FLANK, _l)                             # where the flank's edge meets the back edge
FLANK_S = hull_at(FLANK, PORCH)                          # the porch's east corner
PORCH_W = hull_at(-280.0, PORCH)                         # the porch edge's west end, by the cabin
YARD = [(WEST, FRONT), (EAST, FRONT), (EAST, BACK), FLANK_N, FLANK_S, PORCH_W, CAB_NE, CAB_SE, CAB_W_EDGE]
P.walk.poly(YARD)
P.walk.poly(L.rect(-200.0, -2650.0, 200.0, FRONT + 40.0))          # the way out to the gate, through the kerb
P.walk.ribbon(PATH, PATH_HW, smooth=False)                         # the path north to the tower

# ---- doors
P.exit("to_gate", L.door_zone("south", 0.0, 200, 280)(-2650.0))     # back down to the Spur Gate
P.exit("to_cabin", [cabin_pt(E_BASE + 20.0, DOOR_V + 150.0), cabin_pt(E_BASE + 20.0, DOOR_V - 150.0),
                    cabin_pt(E_BASE + 270.0, DOOR_V - 150.0), cabin_pt(E_BASE + 270.0, DOOR_V + 150.0)])  # its door
P.exit("to_tower", L.door_zone("north", PATH[1][0], PATH_HW, 280)(PATH[1][1]))   # up the path to the tower

# ---- arrivals: 0 = the default spawn (debug warp), then one per door that leads here
P.arrival(0, (300.0, -1500.0), L.FACE["north"])          # the front of the drill ground, the yard ahead
P.arrival(1, (0.0, -2050.0), L.FACE["north"])            # in from the Spur Gate, facing up the yard
P.arrival(2, cabin_pt(E_BASE + 440.0, DOOR_V), CAB_FACE)   # out of the Captain's Quarters, facing into the yard
P.arrival(3, (350.0, 2250.0), L.FACE["south"])           # back down the path from the Signal Tower

# ---- people (Mothie the save moogle is a [[savepoint]], placed by the marker "save" and SAVE_ZONE below)
P.npc("Margit", (1100.0, 1050.0), L.FACE["south"])       # Sergeant Margit before her forge
P.npc("Konrad", (-150.0, -350.0), L.FACE["south"])       # Sir Konrad by the porch's east corner, polishing his helmet
P.npc("DrillA", (1180.0, -760.0), L.FACE["east"])        # two soldiers at the dummies along the east kerb, staggered:
P.npc("DrillB", (980.0, -240.0), L.FACE["east"])         # side by side at one x, this camera stacked them into one
P.npc("Corporal", (650.0, -500.0), L.FACE["east"])       # calling the time behind them
P.npc("OneArm", (1350.0, -1800.0), L.FACE["east"])       # at the washing lines: the arm the Stormroc took

# ---- logic zones and spots (what they do is in the field.toml): each well clear of every person, so a press there is
# answered by the event
P.event("stern_windows", L.rect(-2000.0, -1700.0, -1800.0, -1500.0))   # before the cabin's stern windows, facing north
ROSTER = hull_at(300.0, -60.0)                           # the roster board, at the ribs' foot
P.event("roster", L.rect(ROSTER[0] - 100, ROSTER[1] - 320, ROSTER[0] + 100, ROSTER[1] - 120))   # before it, facing north
HULL_SPOT = hull_at(FLANK + 110.0, 1100.0)               # along the hull's flank, facing it (west, a little north)
P.event("hull", [hull_at(FLANK + 10, 1000.0), hull_at(FLANK + 210, 1000.0), hull_at(FLANK + 210, 1200.0),
                 hull_at(FLANK + 10, 1200.0)])
P.event("spear_rack", L.rect(1450.0, 200.0, 1650.0, 400.0))             # at the east kerb before the rack, facing east
P.event("terraces", L.rect(1450.0, -1250.0, 1650.0, -1050.0))           # at the east kerb over the beds, facing east
DRILL = (-250.0, -1350.0, 1300.0, 650.0)                # the drill square, marked out in whitewashed pebbles
P.marker("airship", ((DRILL[0] + DRILL[2]) / 2, (DRILL[1] + DRILL[3]) / 2))   # its middle: the hunters land here (HG_YARD_H)
P.marker("forge", (1150.0, 1200.0))                      # on the floor before the hearth (the shop is the logic pass's)
P.marker("barracks", hull_at(0.0, PORCH - 140.0))       # on the floor before the porch, the barracks door behind it
SAVE = (850.0, -2000.0)                                  # Mothie, right of the way in
P.marker("save", SAVE)
SAVE_ZONE = L.rect(SAVE[0] - 210, SAVE[1] - 210, SAVE[0] + 210, SAVE[1] + 210)
# The [[savepoint]] is NOT joined by name (scene.toml has no savepoint rows): HG_YARD/hg_yard.field.toml carries a hand
# copy of SAVE_ZONE and SAVE. Check the copy here, so moving the moogle cannot silently strand it.
try:
    import tomllib
    _ft = Path(__file__).resolve().parents[2] / "HG_YARD" / "hg_yard.field.toml"
    _sp = tomllib.loads(_ft.read_text(encoding="utf-8"))["savepoint"][0]
    if [tuple(map(float, q)) for q in _sp["zone"]] != [tuple(map(float, q)) for q in SAVE_ZONE] \
            or tuple(map(float, _sp["pos"])) != SAVE:
        print(f"WARNING yard: hg_yard.field.toml [[savepoint]] is stale -- zone should be "
              f"{[[round(c) for c in q] for q in SAVE_ZONE]}, pos {[round(c) for c in SAVE]}")
except (ImportError, OSError, KeyError, IndexError):
    pass

# ---- what a character can stand behind: pass index -> (name, the ground spot that gives its depth). The art pass's.
MOTHIE = (1080.0, -2445.0)       # Mothie's mail barrel, on the front kerb's line: south of every walker
P.piece(10, "mothie", MOTHIE)

if __name__ == "__main__":
    v, t, loops = P.walkmesh()
    print(len(v), "verts", len(t), "tris")
    for w in P.check(loops, v, t):
        print("WARNING", w)

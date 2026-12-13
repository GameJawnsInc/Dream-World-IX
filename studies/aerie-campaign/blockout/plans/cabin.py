"""HG_CABIN (31712) -- Thistle Spur, the Captain's Quarters. The ground plan.

The stern cabin of the *Thistle*, broken off the ship in the crash and lying canted at the front-left of the Drill Yard
(plans/yard.py: CABIN, CABIN_ROLL): Captain Hilde Arnholt's quarters, and the room of the campaign's quiet turn. Here
she turns down Garnet's pardon, admits she marched on Burmecia, and orders the peace signal: Freya and she stand face
to face before the map table (markers "hilde_talk", "freya_talk") and keep still for the whole conversation; Steiner's
pardon scroll ends up on the table, unopened (marker "pardon"). In the epilogue the orders are burned in the stove (an
NPC and prop state, no new room).

THE CABIN AS THE DRILL YARD BUILT IT, and how this room keeps it. The stern lies ROLLED 12 degrees over toward the
shoulder of the Heights to the west: its walls lean west, its west side is sunk in the ground. Its five stern windows
face south, every pane cracked, the second from the east lit (her lamp); THI... on the transom; its door is cut into its
EAST side, a little north of the side's middle. Inside, the crew laid a LEVEL DECK over the tilted sole, so the walkable
floor is flat (height 0) and everything else shows the tilt: the walls, the beams and the bulkhead's planking lean 12
degrees, the fixed furniture (her bunk, her desk) is rolled with the hull and propped level, and what the crew set up
since (the stove and its pipe, the lamp on its chain, the map table on wedges) stands plumb against it.

The camera stands where the yard's did, SOUTH of the stern looking north, so the stern windows are the cut-away near
wall: sawn down to a low stub (the stern's outer face, the cream trim stripe slanting into it), the windows kept for the
light only. Their light is what shows them: five cracked panes of daylight falling north across the deck onto the
table, the talk spots and the bulkhead. The door stays east (the right of the picture), the side you walked to in the
yard: the east wall is sawn to the stub from the stern past the door, so the doorway is a gap in a low wall with its
fresh-timber posts sawn off, and rises to full height only at the back-right corner. (A full-height east wall would lean
over anyone near it, and from this camera it would hide them.)

SCALE. The yard's cabin is 1000 across and 700 fore and aft, drawn small for the yard's camera (its door is 440 high;
a person is 560). The inside keeps its proportions at 1.75 times that size (K below): 1750 across the beam at the old
sole, 1200 between the stern windows and the forward bulkhead, the deckhead 1225 up the hull. It is still the smallest
room of the campaign, and the furniture packs it.

What stands where, looking in from the stern (the camera):
  - the BACK WALL is the cabin's forward bulkhead (the ship broke off just forward of it): its planks run level in the
    hull and so lean 12 degrees in the picture; two planks the crash sprang, patched with new boards nailed on level; in
    the middle the paler outline where the Alexandrian crest hung (it leans face to the stone at the Spur Gate now); her
    BUNK, built against the bulkhead's west half under the low side of the deckhead, a lamp hanging plumb over it from
    the deck beam; her WRITING DESK at its east end, the iron-bound box of her orders on it, unburned;
  - in the middle the MAP TABLE, the Burmecia campaign map still pinned to it (the city, the march routes, pins), her
    chair behind it, facing the stern windows;
  - on the WEST WALL (left, leaning out, well seen) the STOVE on its slate with the pipe plumb up through the deckhead
    and the wall leaning away from it, the sword rack with one sword, the sea chest at the front;
  - the EAST WALL (right) with the door (to_yard; arrival 1 just inside it facing west);
  - Hilde stands at the front by the second window from the east (hers, the lit one in the yard), looking out of it.

(east, north) world units; north is into the picture, the camera is south. Room coordinates (x, v) put the cabin's
middle at v = 0; W() moves it to world z = ZC. Camera "int" (pitch 27, 384 x 448): the stern's inner face (z -1800) is
canvas row ~389 (the walk's front edge, 40 in, row ~384), the bulkhead's foot (z -600) row ~264, the bulkhead's top row
~100 on the east side and ~150 on the west (the deckhead is tilted); the canvas is only about +-900 wide at the stern, so
the floor's front corners sit at its edges. Above the bulkhead the picture shows the outside: the poop deck's planks
broken off forward, and the shoulder of the Heights behind the wreck.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hm  # noqa: E402

hm.use_our_rooms()
import planlib as L  # noqa: E402

P = L.Plan("cabin")
P.notes = [
    "The Thistle's stern cabin, Captain Hilde Arnholt's quarters: the confession, the pardon refused, the peace signal.",
    "A cut-away on the int camera looking in from the stern: the windows are the sawn near wall, seen by their light.",
    "One door: east, back out to the Drill Yard by the cabin's side door.",
]

K = 1.75                          # the yard's cabin (plans/yard.py: CABIN_W 1000, CABIN_D 700, 700 high) -> this room
ZC = -1200.0                      # world z of the cabin's middle (v = 0)

# ---- the hull, rolled: a frame of its own (u across the beam, east +; v fore and aft, north +; w up the hull from the
# old sole), rolled ROLL degrees toward the west. The scene builds the walls, the bulkhead, the windows, the bunk and the
# desk in it; the crew's deck is level at world height 0.
ROLL = 12.0                       # plans/yard.py CABIN_ROLL
HW = 500.0 * K                    # half the beam at the old sole
WH = 700.0 * K                    # the hull's height, old sole to deckhead
TUMBLE = 70.0 * K                 # the sides draw in this much toward the deckhead (plans/yard.py's scene: TUMBLE)
SOLE = -50.0                      # the old sole's east foot: the crew's deck stands this far above it
_c, _s = math.cos(math.radians(ROLL)), math.sin(math.radians(ROLL))
XC = 850.0 - HW * _c              # chosen so the east wall's foot (u = HW, w = 0) is at x 850, height SOLE
HC = SOLE - HW * _s


def side_u(w, sgn=1, off=0.0):
    """Where the hull's side (east sgn=1, west -1) stands at hull height w, ``off`` out from its inner face."""
    return sgn * (HW - TUMBLE * w / WH + off)


def hull(u, v, w):
    """A point in the hull's frame -> world (x, z, up)."""
    return (XC + u * _c - w * _s, ZC + v, HC + u * _s + w * _c)


def hull_w_at(u, up):
    """The hull height w at which the line of constant u reaches world height ``up``."""
    return (up - HC - u * _s) / _c


def side_at(sgn, up):
    """Where the hull's side (east 1, west -1) meets world height ``up``: (x, w)."""
    w = up                                                # solve u = side_u(w), HC + u*s + w*c = up, by iteration
    for _ in range(8):
        w = hull_w_at(side_u(w, sgn), up)
    return hull(side_u(w, sgn), 0.0, w)[0], w


EAST_FOOT = side_at(1, 0.0)[0]    # ~834: the east wall's inner face at the deck
WEST_FOOT = side_at(-1, 0.0)[0]   # ~-908: the west wall's inner face at the deck
STERN, BULK = -600.0, 600.0       # the stern's and the forward bulkhead's inner faces (v)
DECKHEAD_E = hull(side_u(WH, 1), 0.0, WH)[2]     # ~1120 up at the east wall
DECKHEAD_W = hull(side_u(WH, -1), 0.0, WH)[2]    # ~810 up at the west wall

# ---- the stern windows (hull frame): five, the second from the east the lit one in the yard (index 3, west to east)
WIN_U = [k * 180.0 * K for k in (-2, -1, 0, 1, 2)]   # their middles across the stern (plans/yard.py's scene: +-360)
WIN_HALF = 62.0 * K               # half the glazed opening
WIN_W = (300.0 * K, 520.0 * K)    # sill and head, up the hull
LIT = 3

# ---- the door, in the east side (hull frame): its middle a little north of the side's middle (plans/yard.py DOOR_V)
DOOR_V = 40.0 * K
DOOR_HALF = 120.0 * K             # half the opening between the posts
DOOR_TOP = 465.0 * K              # the opening's head, up the hull
EAST_CUT = (300.0, 450.0)         # the east wall is the stub as far north as the first v, full height from the second

# ---- what stands on the deck (room coordinates: x east, v north of the middle)
TABLE = (-350.0, -60.0, 250.0, 280.0)        # the map table's top (x0, v0, x1, v1)
TABLE_H = 290.0
BUNK = (-905.0, 390.0, -330.0, 600.0)        # the bunk against the bulkhead's west half
DESK = (280.0, 430.0, 640.0, 600.0)          # the writing desk against its east end
CREST = (-30.0, 600.0)                       # the crest's outline on the bulkhead: its middle (x, up)
STOVE = (-905.0, -40.0, -700.0, 200.0)       # the stove on the west wall (x0, v0, x1, v1), its pipe up from the middle
CHEST = (-905.0, -590.0, -700.0, -460.0)     # the sea chest at the front-left
RACK = (-420.0, -120.0)                      # the sword rack on the west wall (v span)


def W(p):
    """Room coordinates -> world (x, z)."""
    return (float(p[0]), float(p[1]) + ZC)


def Wrect(x0, v0, x1, v1):
    return [W(q) for q in L.rect(x0, v0, x1, v1)]


# ---- the walkable floor: the deck between the walls, out through the doorway onto the step, minus the furniture
EAST = 800.0                      # the walk's east edge: short of the sawn stub's inner face (~796 at its top)
WEST = -905.0
OUT = 965.0                       # the step outside the door: the floor runs out to here (the canvas's right edge)
P.walk.poly(Wrect(WEST, STERN + 40.0, EAST, BULK))      # the stern's sawn stub hides the deck's first 40 or so
P.walk.poly(Wrect(EAST - 20.0, DOOR_V - DOOR_HALF + 30.0, OUT, DOOR_V + DOOR_HALF - 30.0))   # the doorway and the step
P.walk.cut_poly(Wrect(TABLE[0] - 40, TABLE[1] - 40, TABLE[2] + 40, BULK + 20))   # the table, her chair, the old door
P.walk.cut_poly(Wrect(WEST - 20, BUNK[1] - 30, BUNK[2] + 40, BULK + 20))         # the bunk
P.walk.cut_poly(Wrect(DESK[0] - 30, DESK[1] - 30, EAST + 20, BULK + 20))         # the desk and its stool
P.walk.cut_poly(Wrect(WEST - 20, STOVE[1] - 30, STOVE[2] + 40, BUNK[1]))         # the stove and its slate
P.walk.cut_poly(Wrect(WEST - 20, CHEST[1] - 30, CHEST[2] + 30, CHEST[3] + 30))   # the sea chest

# ---- the door: a zone across the doorway, from the wall's line out onto the step (the walk-out edge first)
P.exit("to_yard", [W(q) for q in L.door_zone("east", DOOR_V, DOOR_HALF - 40.0, OUT - 840.0)(OUT)])

# ---- arrivals: 0 = the default spawn (debug warp), 1 = in from the Drill Yard by the door
P.arrival(0, W((-150.0, -330.0)), L.FACE["north"])     # the front, facing the table
P.arrival(1, W((560.0, DOOR_V)), L.FACE["west"])       # just inside the door, facing into the cabin

# ---- people
P.npc("Hilde", W((230.0, -400.0)), L.FACE["south"])    # at the second window from the east, looking out of it

# ---- logic zones and spots (what they do is in the field.toml): each well clear of Hilde and of each other
P.event("map_table", Wrect(-360.0, -260.0, -120.0, -120.0))      # before the table's west half, facing north
P.event("orders_box", Wrect(300.0, 230.0, 560.0, 370.0))         # before the desk, facing north
P.event("stern_windows", Wrect(-600.0, -540.0, -380.0, -400.0))  # at the stern, facing south
P.event("stove", Wrect(-680.0, -20.0, -470.0, 180.0))            # before the stove, facing west
P.marker("hilde_talk", W((-30.0, -200.0)))             # the confession: Hilde here facing east (192) ...
P.marker("freya_talk", W((230.0, -200.0)))             # ... Freya here facing west (64), the table behind them
P.marker("pardon", W((175.0, 10.0)))                   # on the table: where Steiner's pardon will lie, unopened

# ---- what a character can stand behind: pass index -> (name, the ground spot that gives its depth)
P.piece(10, "front", W((0.0, STERN - 60.0)))            # the sawn stern, the east wall's stub, the door posts' stubs
P.piece(11, "table", W(((TABLE[0] + TABLE[2]) / 2, (TABLE[1] + TABLE[3]) / 2)))   # the map table and her chair
P.piece(12, "chest", W(((CHEST[0] + CHEST[2]) / 2, (CHEST[1] + CHEST[3]) / 2)))   # the sea chest and the helmet on it (the art pass)

if __name__ == "__main__":
    v, t, loops = P.walkmesh()
    print(len(v), "verts", len(t), "tris")
    print(f"walls at the deck: west {WEST_FOOT:.0f}, east {EAST_FOOT:.0f}; deckhead {DECKHEAD_W:.0f} (west) to "
          f"{DECKHEAD_E:.0f} (east)")
    for w in P.check(loops, v, t):
        print("WARNING", w)

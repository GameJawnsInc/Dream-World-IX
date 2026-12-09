"""HG_TOWER (31713) -- Thistle Spur, the Signal Tower. The ground plan.

The tip of Thistle Spur, past the Drill Yard: the camp's lookout. A timber tower of the *Thistle*'s own timber (four
of the ship's frames for legs, splayed, braced with hull planks, Alexandrian red faded to pink) with a lookout deck on
top, and on the deck A BIG SIGNAL MIRROR on a pivot in an iron-bound frame, worked by chains from a crank at the
tower's foot (the ship's own helm wheel). Lotte, the lookout, sends the peace signal to the monastery with it (story row
6), and later spots the hunters' airship coming up out of the Mist (row 8). A signal mast flies Alexandrian signal
colours at the spur's very tip; her logbook of every Burmecian light seen at night stands on a desk at the tower's foot.

THE CAMERA is the campaign's LOW one (rooms.py "low": pitch 6, distance 9000, fov 22), the owner's pick: near the
ground, looking across, far back with a long lens. The walkable floor is a band low in the frame (canvas rows ~232-295),
walked mostly side to side, and the tower rises up the rest of it to the flag at row ~20. Depth is squeezed: 3000 of
floor from the tower's foot to the front lip spans only ~63 rows, and a person is 63 rows tall at the back of the band
and 100 at its front.

THE ROOM IS TURNED. In this plan, as in every room, +z (north) is into the picture and x (east) to the right; the
camera looks along +z. But here the camera stands WEST of the tip, out over the drop, looking EAST along the spur's
tip: so the picture's LEFT is the story's north (the tip, ending in air: where the airship will come up), its RIGHT is
the story's south (the spur's back running on to the Drill Yard: to_yard), the BACK is the story's east (the spur's
east lip, then the Mist sea to the horizon), and the monastery lies behind the camera, west and a little south across
the gorge. The mirror is aimed at it, and so faces the camera (a little to the right). The facing bytes below are the
plan's (0 = toward the camera, 64 = left, 128 = into the picture, 192 = right).

What stands where:
  - the FLOOR (one level, 0): the spur's top from the tip on the left to the right edge, between the tower's foot at
    the back (z -750) and the front lip (z -3820), where the spur's west face drops toward the Mist; on the right the
    lip curves in and the floor narrows to the PATH from the yard (to_yard at the right edge; arrival 1 just inside it
    facing left, along the band);
  - the TOWER at the back, left of the middle (TOWER), its front legs ~230 behind the floor's edge; the LADDER up its
    front face, its foot on the floor's back edge (marker ladder_bottom before it; ladder_top on the deck, off the
    floor: the [[ladder]] is the logic pass's); the deck at DECK (1000), not walkable;
  - the CRANK right of the ladder at the tower's front-right leg (CRANK: the helm wheel on its frame, the chains
    running up the tower to the mirror's pivot; marker mirror_crank before it: the [[mechanism]] is the logic pass's);
  - the LOGBOOK on its desk further right (event logbook), Lotte between it and the crank but well before them;
  - the SIGNAL MAST at the back-left by the tip (event flags before it); the VIEW from the tip's lip (event view,
    facing left over the Mist; marker airship_rises on the tip's edge, where the airship will come up beyond it);
  - the MIRROR seen from below: an event out on the floor before the tower, looking up at it.

Canvas (the low camera): the tower's front legs (z -520) stand on row ~230, the floor's back edge (z -750) is row ~233,
its front lip (z -3820) row ~295; the floor spans columns ~47-376; ground at z 0 is ~9.1 units a column, at z -3800 ~5.3.
Up the tower: the deck's front edge row ~121, the mirror rows ~38-94, the flag's head row ~22. THE SCREEN SHOWS ONLY
ABOUT 224 OF THE 448 ROWS and follows the player (the check room's frames): from the floor it shows rows ~90-360, so the
deck is at the screen's top edge from the tower's foot and the mirror is above it; the climb (or a pan in a scene) shows
the top. Nothing stands on the floor and everything tall stands behind it, so a walker is never behind anything: the only
front piece is the MIRROR (piece 10), kept separable so a tilted state can be its own layer (the scene's MIRROR_TILT).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hm  # noqa: E402

hm.use_our_rooms()
import planlib as L  # noqa: E402

P = L.Plan("tower")
P.notes = [
    "The tip of Thistle Spur: the camp's signal tower, its big mirror on a pivot worked from a crank at the foot, a "
    "signal mast in Alexandrian colours, Lotte the lookout and her logbook of every Burmecian light seen at night.",
    "One door: back along the spur's path to the Drill Yard (the right edge). Lotte sends the peace signal here, and "
    "later sees the hunters' airship rise out of the Mist beyond the tip (marker airship_rises).",
]

# ---- the tower (the scene builds it from these)
TOWER = (-200.0, -100.0)         # the tower's middle (x, z): left of the picture's middle, behind the floor
BASE_HW, TOP_HW = 420.0, 250.0   # half its width at the ground (the legs splayed) and at the deck
DECK = 1000.0                    # the deck's top: nearly two people up (the yard drew it 720 high)
LADDER_FOOT = (TOWER[0], -730.0)  # the ladder's feet, on the floor's back edge
CRANK = (420.0, -680.0)          # the helm wheel (its plane faces us), its frame behind it beside the front-right leg
LOGBOOK = (850.0, -600.0)        # the log desk
MAST = (-880.0, -420.0)          # the signal mast, at the back-left by the tip

# ---- the walkable floor (one level, 0)
BACK = -750.0                    # its back edge, along the tower's foot
FRONT = -3820.0                  # its front edge, the spur's west lip
RIGHT = 1150.0                   # the right edge: the path's end, just inside the canvas
PATH_Z = (-2850.0, -1950.0)      # the path's front and back edges at the right edge
FLOOR = [
    (-560.0, FRONT), (300.0, FRONT),                      # the front lip
    (700.0, -3400.0), (950.0, -2920.0), (RIGHT, PATH_Z[0]),  # the lip curving in to the path's front side
    (RIGHT, PATH_Z[1]), (950.0, -1900.0),                 # the path's back, the lookout's stores behind it
    (950.0, BACK),                                        # the back edge's right end
    (-700.0, BACK),                                       # the back edge, along the tower's foot
    (-850.0, -1000.0), (-930.0, -1500.0), (-950.0, -2150.0),   # the tip, rounding off on the left
    (-900.0, -2900.0), (-760.0, -3500.0),
]
P.walk.poly(FLOOR)

# ---- doors
P.exit("to_yard", L.door_zone("east", sum(PATH_Z) / 2, 420, 250)(RIGHT))   # along the path back to the Drill Yard

# ---- arrivals: 0 = the default spawn (debug warp), then one per door that leads here
P.arrival(0, (100.0, -2750.0), L.FACE["north"])          # the middle of the floor, the tower ahead
P.arrival(1, (680.0, -2400.0), L.FACE["west"])           # in from the yard along the path, facing along the band

# ---- people
P.npc("Lotte", (550.0, -1350.0), L.FACE["south"])        # the lookout, at the tower's foot between the crank and her log

# ---- logic zones and spots (what they do is in the field.toml): each well clear of each other and of Lotte, so a press
# there is answered by its own event
P.event("logbook", L.rect(LOGBOOK[0] - 100, -1050.0, LOGBOOK[0] + 100, -850.0))   # before the log desk, facing it
P.event("flags", L.rect(-780.0, -1100.0, -580.0, -900.0))                         # before the mast, facing it
P.event("mirror", L.rect(TOWER[0] - 100, -2300.0, TOWER[0] + 100, -2100.0))       # out before the tower, looking up
P.event("view", L.rect(-860.0, -2500.0, -660.0, -2300.0))                         # on the tip, facing left over the Mist
P.marker("ladder_bottom", (LADDER_FOOT[0], -900.0))      # on the floor at the ladder's foot ([[ladder]] bottom)
P.marker("ladder_top", (TOWER[0], -300.0))                # on the deck at the ladder's head, DECK up: OFF the floor
P.marker("mirror_crank", (CRANK[0], -900.0))             # before the helm wheel ([[mechanism]]: the mirror's pivot)
P.marker("lotte_top", (TOWER[0] + 200.0, -280.0))         # on the deck beside the mirror: OFF the floor
P.marker("airship_rises", (-850.0, -1950.0))             # the tip's edge: the hunters' airship comes up beyond it

# ---- what a character can stand behind: pass index -> (name, the ground spot that gives its depth). The mirror stands
# behind everything walkable; it is a piece so that it is its own layer (a tilted state can replace it)
P.piece(10, "mirror", TOWER)

if __name__ == "__main__":
    v, t, loops = P.walkmesh()
    print(len(v), "verts", len(t), "tris")
    for w in P.check(loops, v, t):
        print("WARNING", w)

"""HG_TOWER (31713) -- Thistle Spur, the Signal Tower. The ground plan.

The tip of Thistle Spur, past the Drill Yard: the camp's lookout. A timber tower of the *Thistle*'s own timber (four
of the ship's frames for legs, splayed, braced with hull planks, Alexandrian red faded to pink) with a lookout deck on
top, and on the deck A BIG SIGNAL MIRROR on a pivot in an iron-bound frame, worked by chains from a crank at the
tower's foot (the ship's own helm wheel). Lotte, the lookout, sends the peace signal to the monastery with it (story row
6), and later spots the hunters' airship coming up out of the Mist (row 8). A signal mast flies Alexandrian signal
colours at the spur's very tip; her logbook of every Burmecian light seen at night stands on a desk at the tower's foot.

THE CAMERA is the campaign's LOW one (rooms.py "low": pitch 6, distance 9000, fov 22), the owner's pick: near the
ground, looking across, far back with a long lens, the tower rising up the frame.

THE SCREEN IS NOT THE CANVAS. The game shows a window 224 canvas rows tall (of 448) that follows the player, centred on
a point ~300 above his feet, and stops at the canvas's edges (measured off the first build's frames by matching them to
the plate: from the floor it showed rows 86-310 at the tower's foot and 122-346 at the front lip). The first build stood
the floor at 0, the band at rows 233-295 and the mirror at rows 38-94: from anywhere on the floor the window stopped at
the deck, and the mirror, the room's signature, was never on screen. So THE WHOLE ROOM STANDS LOWER (FLOOR_H, -1400
below the camera's target; the camera does not move) and the band is shallower: the floor lies at rows ~382-426, low
enough that wherever the player stands the window is held at the canvas's bottom edge (rows 224-448, the same frame from
everywhere on the floor), and the tower is the yard's height (deck at 700), so all of it, the mirror and the flag heads
too, stands below row 230: on screen the whole time. The cost: the window never reaches the horizon (row 127), so the
tower stands against the Mist sea far below, not the sky; the canvas above row 224 is seen only from the deck (the
climb). The front edge stays ~22 rows off the canvas's bottom; the floor's front is ~4000 from the camera, far from the
~1500 where the low-camera check saw the player clipped.

THE ROOM IS TURNED. In this plan, as in every room, +z (north) is into the picture and x (east) to the right; the
camera looks along +z. But here the camera stands WEST of the tip, out over the drop, looking EAST along the spur's
tip: so the picture's LEFT is the story's north (the tip, ending in air: where the airship will come up), its RIGHT is
the story's south (the spur's back running on to the Drill Yard: to_yard), the BACK is the story's east (the spur's
east lip, then the Mist sea), and the monastery lies behind the camera, west and a little south across the gorge. The
mirror is aimed at it, and so faces the camera (a little to the right). The facing bytes below are the plan's (0 =
toward the camera, 64 = left, 128 = into the picture, 192 = right).

What stands where:
  - the FLOOR (one level, FLOOR_H): the spur's top from the tip on the left to the right edge, between the tower's foot
    at the back (z -650) and the front lip (z -1900), where the spur's west face drops toward the Mist; on the right the
    lip curves in and the floor narrows to the PATH from the yard (to_yard at the right edge; arrival 1 just inside it
    facing left, along the band);
  - the TOWER at the back, left of the middle (TOWER), its front legs ~120 behind the floor's edge; the LADDER up its
    front face, its foot on the floor's back edge (marker ladder_bottom before it; ladder_top on the deck, off the
    floor: the [[ladder]] is the logic pass's); the deck DECK (700) above the floor, not walkable;
  - the CRANK right of the ladder at the tower's front-right leg (CRANK: the helm wheel on its frame, the chains
    running up the tower to the mirror's pivot; marker mirror_crank before it: the [[mechanism]] is the logic pass's);
  - the LOGBOOK on its desk further right (event logbook), Lotte between it and the crank but well before them;
  - the SIGNAL MAST at the back-left by the tip (event flags before it); the VIEW from the tip's lip (event view,
    facing left over the Mist; marker airship_rises on the tip's edge, where the airship will come up beyond it);
  - the MIRROR seen from below: an event out on the floor before the tower, looking up at it.

Canvas: the floor's back edge (z -650) row ~382, its front lip (z -1900) row ~426, columns ~45-364; the tower's foot row
~368, its deck's front edge ~304, the mirror rows ~233-280, the flag heads ~234 (the deck's pole) and ~239 (the mast).
Walked in the game, every frame's window sat at rows 224-448, from the tip, the front lip, the path and the ladder's foot. Nothing stands on the floor and everything tall
stands behind it, so a walker is never behind anything: the only front piece is the MIRROR (piece 10), kept separable so
a tilted state can be its own layer (the scene's MIRROR_TILT).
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

FLOOR_H = -1400.0                # the floor's height: the room stands low so the screen holds the whole tower (above)

# ---- the tower (the scene builds it from these; heights above the floor)
TOWER = (-250.0, -150.0)         # the tower's middle (x, z): left of the picture's middle, behind the floor
BASE_HW, TOP_HW = 380.0, 230.0   # half its width at the ground (the legs splayed) and at the deck
DECK = 700.0                     # the deck's top above the floor (the yard drew it 720)
LADDER_FOOT = (TOWER[0], -640.0)  # the ladder's feet, on the floor's back edge
CRANK = (330.0, -590.0)          # the helm wheel (its plane faces us), its frame behind it beside the front-right leg
LOGBOOK = (800.0, -540.0)        # the log desk
MAST = (-1000.0, -330.0)         # the signal mast, at the back-left by the tip

# ---- the walkable floor (one level, FLOOR_H)
BACK = -650.0                    # its back edge, along the tower's foot
FRONT = -1900.0                  # its front edge, the spur's west lip
RIGHT = 1300.0                   # the right edge: the path's end, just inside the canvas
PATH_Z = (-1700.0, -1050.0)      # the path's front and back edges at the right edge
FLOOR = [
    (-650.0, FRONT), (500.0, FRONT),                      # the front lip
    (900.0, -1820.0), (1100.0, -1730.0), (RIGHT, PATH_Z[0]),  # the lip curving in to the path's front side
    (RIGHT, PATH_Z[1]), (1100.0, -1000.0),                # the path's back, the lookout's lean-to behind it
    (1100.0, BACK),                                       # the back edge's right end
    (-800.0, BACK),                                       # the back edge, along the tower's foot
    (-1000.0, -800.0), (-1120.0, -1100.0), (-1150.0, -1400.0),   # the tip, rounding off on the left
    (-1080.0, -1700.0), (-900.0, -1870.0),
]
P.walk.poly(FLOOR)
P.level(L.rect(-9000.0, -9000.0, 9000.0, 9000.0), FLOOR_H)   # everything stands at FLOOR_H, on the floor and off it

# ---- doors
P.exit("to_yard", L.door_zone("east", sum(PATH_Z) / 2, 300, 250)(RIGHT))   # along the path back to the Drill Yard

# ---- arrivals: 0 = the default spawn (debug warp), then one per door that leads here
P.arrival(0, (150.0, -1500.0), L.FACE["north"])          # the middle of the floor, the tower ahead
P.arrival(1, (820.0, -1375.0), L.FACE["west"])           # in from the yard along the path, facing along the band

# ---- people
P.npc("Lotte", (480.0, -1250.0), L.FACE["south"])        # the lookout, at the tower's foot between the crank and her log

# ---- logic zones and spots (what they do is in the field.toml): each well clear of each other and of Lotte, so a press
# there is answered by its own event
P.event("logbook", L.rect(LOGBOOK[0] - 100, -1000.0, LOGBOOK[0] + 100, -800.0))   # before the log desk, facing it
P.event("flags", L.rect(-850.0, -1000.0, -650.0, -800.0))                         # before the mast, facing it
P.event("mirror", L.rect(TOWER[0] - 100, -1500.0, TOWER[0] + 100, -1300.0))       # out before the tower, looking up
P.event("view", L.rect(-1050.0, -1550.0, -850.0, -1350.0))                        # on the tip, facing left over the Mist
P.marker("ladder_bottom", (LADDER_FOOT[0], -800.0))      # on the floor at the ladder's foot ([[ladder]] bottom)
P.marker("ladder_top", (TOWER[0], -380.0))               # on the deck at the ladder's head, DECK up: OFF the floor
P.marker("mirror_crank", (CRANK[0], -800.0))             # before the helm wheel ([[mechanism]]: the mirror's pivot)
P.marker("lotte_top", (TOWER[0] + 190.0, -330.0))        # on the deck beside the mirror: OFF the floor
P.marker("airship_rises", (-1030.0, -1150.0))            # the tip's edge: the hunters' airship comes up beyond it

# ---- what a character can stand behind: pass index -> (name, the ground spot that gives its depth). The mirror stands
# behind everything walkable; it is a piece so that it is its own layer (a tilted state can replace it)
P.piece(10, "mirror", TOWER)

if __name__ == "__main__":
    v, t, loops = P.walkmesh()
    print(len(v), "verts", len(t), "tris")
    for w in P.check(loops, v, t):
        print("WARNING", w)

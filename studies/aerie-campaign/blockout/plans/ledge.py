"""HG_LEDGE (31705) -- Highgale Heights, the Long Ledge. The ground plan.

The first stretch of the Gale Walk past the Bells: a shelf along the cliff's south face, high over the Mist. Seen from
out over the drop, the path runs round a shallow bay in the face, front-left to back-middle to front-right:

  - the WEST LANDING (200), a rock shelf where the path comes in from the Flag Stair (to_flagstair, off the left edge);
  - the PLANK WALK, down from 200 to 0: planks pegged into the face where there is no shelf, over open air (the scene's
    ``Stage.ground(deck=...)`` leaves the drop running on under them), a rope rail on the drop side (front piece 10);
  - the COLLAPSED SECTION at the back of the bay (0): a cleft splits the cliff from top to bottom, and the walk's bridge
    across its mouth has fallen. One stringer survives; the walkable floor runs across on it (a narrow strip) so the
    blockout floor is one piece. The jump over the gap is the logic pass's: the markers ``jump_west`` and ``jump_east``
    stand at the two sides. Through the cleft: the Mist sea, far below and beyond;
  - the BARE SHELF, up from 0 to 300: a natural shelf, narrow, with no handrail at all; waxy plants in the cracks;
  - the EAST LANDING (300), a wider shelf with a way-marker cairn; the path runs on to the Offering Shrine (to_shrine,
    off the right edge).

(east, north) world units; north is into the picture, the camera is south. Camera "ext_wide" (pitch 28, 768 x 448,
scrolls sideways): the landings lie about canvas rows 245-300 at columns ~10-150 (west) and ~600-760 (east), the
collapsed section near row 205 in the middle; above the walk the cliff fills the picture, below it the face falls away
into the Mist.

The scene reads the shapes below (A_POLY, B0/B1, the massif polygons, ...) through this module, so the picture and the
walkmesh cannot drift apart.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hm  # noqa: E402

hm.use_our_rooms()
import planlib as L  # noqa: E402

P = L.Plan("ledge")
P.notes = [
    "The Gale Walk's first stretch: a shelf along the cliff face over the Mist, plank walks pegged into the rock.",
    "A collapsed section over a cleft (the logic pass's [[jump]]), a stretch with no handrail; the first battles.",
]

H_WEST, H_GAP, H_EAST = 200.0, 0.0, 300.0
X_WEST, X_EAST = -2550.0, 2550.0                          # the floor's two ends (the doors)


def _seg(a, b, hw):
    """A straight walk segment a -> b, ``hw`` either side: (unit direction, unit left normal, its four corners)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    left = np.array([-d[1], d[0]])                       # 90 degrees counter-clockwise: the north-ish side
    return d, left, [tuple(a - left * hw), tuple(b - left * hw), tuple(b + left * hw), tuple(a + left * hw)]


# ---- the walk, west to east
A_POLY = L.rect(X_WEST, -1400, -1850, -750)              # the west landing (rock, 200)
B0, B1, HW_B = (-2000.0, -1050.0), (-900.0, 200.0), 150.0  # the plank walk (deck, 200 -> 0)
C0, C1, HW_C = (-960.0, 190.0), (-140.0, 190.0), 125.0     # the surviving stringer across the cleft's mouth (0)
D0, D1, HW_D = (-200.0, 190.0), (1550.0, -850.0), 150.0    # the bare shelf, no handrail (rock, 0 -> 300)
E_POLY = L.rect(1450, -1400, X_EAST, -700)                # the east landing (rock, 300)

B_DIR, B_LEFT, B_QUAD = _seg(B0, B1, HW_B)
D_DIR, D_LEFT, D_QUAD = _seg(D0, D1, HW_D)

P.walk.poly(A_POLY)
P.walk.ribbon([B0, B1], HW_B, smooth=False)
P.walk.ribbon([C0, C1], HW_C, smooth=False)
P.walk.ribbon([D0, D1], HW_D, smooth=False)
P.walk.poly(E_POLY)

# ---- heights. Each ramp is given over a polygon (planlib: h0 before a, h1 beyond b), with a and b placed so the whole
# landing it starts or ends on lies on the level side of the ramp's line: the west landing stays 200 to its corner, the
# east landing 300 to its corner, and the stringer between (no shape) stays 0.
def _clear_point(a, b, corners, before):
    """The point on a->b whose perpendicular just clears ``corners``: all of them before it (``before``) or beyond."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    t = [float(np.dot(np.asarray(c, float) - a, d)) for c in corners]
    return tuple(a + d * (max(t) if before else min(t)))


A_CORNERS = [(-1850.0, -750.0), (-1850.0, -1400.0)]
E_CORNERS = [(1450.0, -700.0), (1450.0, -1400.0)]
B_RAMP = (_clear_point(B0, B1, A_CORNERS, before=True), B1)
D_RAMP = (D0, _clear_point(D0, D1, E_CORNERS, before=False))
P.ramp(*B_RAMP, H_WEST, H_GAP, pts=L.rect(-7000, -3000, -820, 1500))
P.ramp(*D_RAMP, H_GAP, H_EAST, pts=L.rect(-260, -3000, 7000, 1500))

# ---- what is solid (the scene's ground: everything else is open air over the Mist). The rock floors run on past the
# doors (the path goes on), the massif's foot follows the back of each landing and shelf, and the back (north-west)
# edge of the plank walk: the planks hang off the face. The cleft splits it between the plank walk and the bare shelf.
def _at(p, q, n=None, x=None):
    """The point on the line p -> q at north ``n`` (or east ``x``)."""
    p, q = np.asarray(p, float), np.asarray(q, float)
    s = (n - p[1]) / (q[1] - p[1]) if n is not None else (x - p[0]) / (q[0] - p[0])
    return tuple(p + s * (q - p))


A_SOLID = L.rect(-9000, -1400, -1850, -750)
E_SOLID = L.rect(1450, -1400, 9000, -700)
B_NW_END = B_QUAD[2]                                      # the plank walk's back corner at the cleft
B_NW_A = _at(B_QUAD[3], B_QUAD[2], n=-750.0)              # where that back edge meets the west landing's back
D_NE_START = D_QUAD[3]                                    # the bare shelf's back corner at the cleft
D_NE_E = _at(D_QUAD[3], D_QUAD[2], n=-700.0)              # where its back edge meets the east landing's
WEST_MASSIF = [(-9000.0, -750.0), B_NW_A, B_NW_END, (-930.0, 1300.0), (-860.0, 3400.0), (-860.0, 16000.0),
               (-9000.0, 16000.0)]
EAST_MASSIF = [D_NE_START, D_NE_E, (9000.0, -700.0), (9000.0, 16000.0), (-320.0, 16000.0), (-320.0, 3400.0),
               (-230.0, 1300.0)]
BACK_N = 3400.0                                           # the ridge's back: behind it the cliff falls to the Mist again

# ---- doors (both run off the picture's edges, where the path goes on)
P.exit("to_flagstair", L.door_zone("west", -1075, 230, 280)(X_WEST))
P.exit("to_shrine", L.door_zone("east", -1050, 230, 280)(X_EAST))

# ---- arrivals: 0 = the default spawn (debug warp), then one per door that leads here
P.arrival(0, (-2050, -1140), L.FACE["east"])           # in front of the rail (front piece 10), clear of its flag post
P.arrival(1, (-2090, -1030), L.FACE["east"])            # off the Flag Stair's path, facing along the ledge
P.arrival(2, (2100, -1050), L.FACE["west"])             # back from the Offering Shrine

# ---- logic zones and spots (what they do is in the field.toml)
PEGS = (-1505.0, -487.0)                                 # half-way along the plank walk
P.event("pegs", L.rect(PEGS[0] - 110, PEGS[1] - 100, PEGS[0] + 110, PEGS[1] + 100))
PLANT = (690.0, -335.0)                                  # half-way along the bare shelf, the plants in the crack above
P.event("waxy_plant", L.rect(PLANT[0] - 110, PLANT[1] - 100, PLANT[0] + 110, PLANT[1] + 100))
CAIRN = (1850.0, -630.0)                                 # the way-marker cairn, against the cliff at the landing's back
P.event("cairn", L.rect(CAIRN[0] - 120, -930, CAIRN[0] + 120, -770))
P.event("mist", L.rect(-2160, -1320, -1940, -1210))      # the west landing's front lip: looking down into the Mist
P.marker("jump_west", tuple(np.asarray(B1) - B_DIR * 160))   # the plank walk's broken end
P.marker("jump_east", tuple(np.asarray(D0) + D_DIR * 160))   # the bare shelf's end at the cleft

# ---- what a character can stand behind: pass index -> (name, the ground spot that gives its depth). The rail runs
# the drop side of the plank walk; its depth is its NEAREST end's, so anyone on the planks (all behind it) sorts behind.
RAIL = (tuple(np.asarray(_at(B_QUAD[0], B_QUAD[1], x=-1850.0)) + B_LEFT * 25),     # from the landing's corner
        tuple(np.asarray(B_QUAD[1]) + B_LEFT * 25 - B_DIR * 120))                 # to just short of the broken end
P.piece(10, "rail", (RAIL[0][0], RAIL[0][1] - 30))

if __name__ == "__main__":
    v, t, loops = P.walkmesh()
    print(len(v), "verts", len(t), "tris")
    print("B ramp", [tuple(round(c) for c in p) for p in B_RAMP], "D ramp", [tuple(round(c) for c in p) for p in D_RAMP])
    print("rail", [tuple(round(c) for c in p) for p in RAIL], "B_NW_A", tuple(round(c) for c in B_NW_A),
          "D_NE_E", tuple(round(c) for c in D_NE_E))
    for w in P.check(loops, v, t):
        print("WARNING", w)

"""HG_WATCH (31709) -- Highgale Heights, the Watch Steps. The ground plan.

The last stretch of the Gale Walk: the far side of the gorge the Offering Shrine looks across, where the path climbs
toward the deserters' garrison on Thistle Spur. Seen from the south (camera "ext", pitch 28), the gorge runs down the
left of the picture, and across it, at the left edge, the Shrine's prow with its two anchor posts and the stub of the
cut bridge. On this side, three levels stepping up from the front-left to the back-right:

  - the RIM (350), the gorge's east lip: the BRIDGE END, where the bridge used to land. Its far anchor post stands on
    the lip (front piece 10), its ropes cut clean from this side and hanging into the gorge; the floor beside it is
    left open for the rebuilt bridge of the epilogue (the marker ``bridge_end``). The long way round comes in along the
    lip from the back-left, from the Roost round the gorge's head (to_roost, off the back);
  - the WINCH LEDGE (0), a shelf under the rim's front-left, reached by a flight cut down from the rim: the deserters'
    winch, braced into the rock under the rim, the bridge's two main cables wound on its drum and running off west
    across the gorge, low, to the pulley under the Shrine's stub; the basket drawn up on them just off the lip (the
    marker ``basket``). Where the escape by cable starts;
  - the WATCH STEPS, a long straight flight of dressed steps climbing east from the rim's middle, side-on to the camera,
    the bank rising behind them, into the TOP LANDING (800), the watch: a windbreak of dry stone in its north-west
    corner, an L laid as neat as a parade ground, the sentry in its lee by her stool; the signal-mirror post on its
    south side (front piece 11), the mirror turned back along the Walk toward the monastery. The path goes on east up
    the spur to the Spur Gate (to_gate, off the right edge).

The gorge's lip here is the Shrine plan's FAR_RIM moved into this room's frame (SHRINE_SHIFT): the far post, the lip
and the Shrine's prow sit where the Shrine's own picture puts them, so the two sides of the gorge agree. The cables come
in to the ledge a little south of the bridge line (the Shrine draws them ending under the far post): the ledge cannot
lie on the bridge line, or the post's cut ropes would hang onto it.

(east, north) world units; north is into the picture, the camera is south. Camera "ext" (pitch 28): the ledge lies
about canvas rows 285-365 at columns ~110-210, the rim rows 180-260 (the path up the left to row ~130), the top landing
rows 125-200 at the right; the Shrine's prow is at the left edge, column ~20-50, row ~245.

The scene reads the shapes below through this module, so the picture and the walkmesh cannot drift apart.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hm  # noqa: E402

hm.use_our_rooms()
import planlib as L  # noqa: E402

P = L.Plan("watch")
P.notes = [
    "The far side of the cut bridge: its anchor post, cut from this side; the deserters' cable winch on a ledge below.",
    "The Watch Steps climb to the watch (a windbreak, the sentry, the signal mirror) and on toward the Spur Gate.",
]

H_LEDGE, H_RIM, H_TOP = 0.0, 350.0, 800.0

# ---- the Shrine's frame -> this room's: (east, north, up). The Shrine's far rim at the bridge (its FAR_RIM_X, FAR_POST
# north) lands on this room's lip at the bridge line, its far rim's top (450 there) on this rim (350).
SHRINE_SHIFT = (-1550.0, 100.0, -100.0)

# the gorge's east lip (this side), south to north: the Shrine plan's FAR_RIM points, moved
LIP = [(-300.0, -2250.0), (-520.0, -1800.0), (-570.0, -1350.0), (-550.0, -1000.0), (-620.0, -200.0),
       (-750.0, 1100.0), (-900.0, 2600.0), (-950.0, 16100.0)]
Z_BRIDGE = -1000.0                                       # the bridge line (the Shrine's FAR_POST north, moved)
POST = (-470.0, Z_BRIDGE)                                # the far anchor post (the Shrine's FAR_POST, moved)

# ---- the floors
LEDGE_N = -1150.0                                        # the ledge's north wall: the foot of the rim's face
X_LEDGE_E = 150.0                                        # its east lip over the drop
LEDGE = [(-560.0, LEDGE_N), (X_LEDGE_E, LEDGE_N), (X_LEDGE_E, -2050.0), (-400.0, -2050.0), (-520.0, -1800.0),
         (-570.0, -1350.0)]
X_WALL = 550.0                                           # the top landing's west wall over the rim
Z_STEPS = -400.0                                         # the Watch Steps' middle line
STEPS_HW = 150.0
Z_BANK = Z_STEPS + STEPS_HW + 20.0                       # the steps' north side: the bank rises behind it
RIM = [(-560.0, LEDGE_N), (-550.0, -1000.0), (-620.0, -200.0), (-750.0, 1100.0), (-790.0, 1700.0),   # the lip
       (-380.0, 1700.0), (-300.0, 1050.0), (-200.0, 300.0),                                         # the path's east side
       (-120.0, Z_BANK), (X_WALL, Z_BANK),                                                         # the bank behind
       (X_WALL, -1100.0), (X_LEDGE_E, LEDGE_N)]                                                     # the front lip
TOP_S, TOP_N, TOP_E = -1050.0, 600.0, 1450.0
TOP = [(X_WALL, TOP_S), (1300.0, TOP_S), (TOP_E, -250.0), (TOP_E, TOP_N), (X_WALL, TOP_N)]
P.terrace(LEDGE, H_LEDGE)
P.terrace(RIM, H_RIM)
P.terrace(TOP, H_TOP)
P.wall_line([(-600.0, LEDGE_N), (X_LEDGE_E + 40.0, LEDGE_N)])          # the rim's face over the ledge
P.wall_line([(X_WALL, -1150.0), (X_WALL, TOP_N + 50.0)])               # the top landing's west wall over the rim

# the winch flight: cut down from the rim into the ledge along its east lip, heading south (toward the camera)
WINCH_FLIGHT = ((20.0, -900.0), (20.0, -1600.0))
P.stair(WINCH_FLIGHT[0], WINCH_FLIGHT[1], H_RIM, H_LEDGE, 130)
# the Watch Steps: from the rim up east into the top landing, side-on to the camera; the bank rises behind them, so
# nobody stands behind the part that stands free on the rim
STEPS = ((-100.0, Z_STEPS), (800.0, Z_STEPS))
P.stair(STEPS[0], STEPS[1], H_RIM, H_TOP, STEPS_HW)

# the winch, braced into the rock at the ledge's back-left, and its cables' run west to the lip: nobody walks there
WINCH = (-400.0, -1275.0)                                # the drum's middle (its axis runs north-south)
P.walk.cut_poly(L.rect(-600.0, -1400.0, -150.0, LEDGE_N + 10.0))
# the far anchor post on the lip, and the signal-mirror post on the top landing's south side
P.walk.cut_disc(POST, 60)
MIRROR = (850.0, -880.0)
P.walk.cut_disc(MIRROR, 60)
# the windbreak in the top landing's north-west corner, an L of dry stone: a short leg along the west edge (over the
# hollow toward the gorge) and a long one along the back, face-on to the camera
WB_CORNER = (600.0, TOP_N - 30.0)
WINDBREAK = [(600.0, 150.0), WB_CORNER, (1100.0, TOP_N - 30.0)]
P.walk.cut_poly(L.rect(X_WALL - 20.0, 130.0, 650.0, TOP_N + 20.0))
P.walk.cut_poly(L.rect(600.0, TOP_N - 80.0, 1120.0, TOP_N + 20.0))

# ---- doors
P.exit("to_roost", L.door_zone("north", -585, 180, 280)(1700))         # the path along the lip, off the back
P.exit("to_gate", L.door_zone("east", 50, 200, 250)(TOP_E))            # on up the spur, off the right edge

# ---- arrivals: 0 = the default spawn (debug warp), then one per door that leads here
P.arrival(0, (-350.0, -450.0), L.FACE["west"])           # the rim's middle, looking across the gorge
P.arrival(1, (-590.0, 1250.0), L.FACE["south"])          # in off the long way round, the bridge end ahead
P.arrival(2, (1050.0, -300.0), L.FACE["west"])           # back from the Spur Gate, facing down the steps

# ---- people
P.npc("Sentry", (780.0, 200.0), L.FACE["west"])          # in the windbreak's lee by her stool, watching the gorge

# ---- logic zones and spots (what they do is in the field.toml)
ANCHOR_SPOT = (-320.0, Z_BRIDGE)                         # beside the post, east of it
P.event("anchor", L.rect(-400.0, Z_BRIDGE - 100.0, -240.0, Z_BRIDGE + 100.0))
WINCH_SPOT = (-330.0, -1490.0)                           # at the crank, south of the drum
P.event("winch", L.rect(-420.0, -1560.0, -240.0, -1420.0))
WINDBREAK_SPOT = (960.0, 430.0)                          # before its back leg, clear of the sentry and the mirror post
P.event("windbreak", L.rect(880.0, 350.0, 1040.0, 510.0))
MIRROR_SPOT = (700.0, MIRROR[1])                         # west of the mirror post
P.event("mirror", L.rect(620.0, MIRROR[1] - 100.0, 780.0, MIRROR[1] + 100.0))

# for the logic pass: where the rebuilt bridge lands in the epilogue, and where the basket docks at the ledge's lip
P.marker("bridge_end", (-400.0, Z_BRIDGE + 140.0))
P.marker("basket", (-440.0, -1500.0))

# ---- what a character can stand behind: pass index -> (name, the ground spot that gives its depth)
P.piece(10, "anchor", POST)
P.piece(11, "mirror", MIRROR)
# (the art pass, the audit: from the top landing's west wall on the Watch Steps are a cutting, and the top landing's floor
# along the cutting's south edge stands between the camera and the legs of whoever climbs there)
P.piece(12, "cutting", (675.0, Z_STEPS - STEPS_HW - 6.0))
# (the art pass's follow-up: the sentry's stool, out on the floor by the windbreak's west leg where the camera sees it)
P.piece(13, "stool", (706.0, 318.0))
# (the scale pass: the squared blocks at the top landing's south-west corner, over the rim)
P.piece(14, "pier", (X_WALL - 60.0, TOP_S - 50.0))

if __name__ == "__main__":
    v, t, loops = P.walkmesh()
    print(len(v), "verts", len(t), "tris")
    for w in P.check(loops, v, t):
        print("WARNING", w)

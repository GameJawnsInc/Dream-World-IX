"""HM_DEPTHS (31609) -- Bellroot Cave, the Root Stair. The ground plan.

The cave drops away into a chasm here. From the tunnel in the back wall (the way back up to Glowworm
Hall) a ledge of rock and giant roots snakes DOWN the picture toward the camera in three switchbacks:
west along the back wall, east across the chasm (its middle a ROOT BRIDGE -- a single huge root is the
floor over the gap), back west, then down to a low tunnel at the bottom-left that leads on to the Root
Chamber. From the third switchback a root spur runs south to a root-island with a chest. Everything off
the walk falls away into the dark; the cave wall rises at the back.

(east, north) world units; north is into the picture, the camera is south. Camera preset "cave" (pitch
36): the bottom canvas row is z ~ -2200, row 250 is z ~ -380, row 160 is z ~ +1180; half-width ~1050 at
the bottom row, ~1600 at z 0, ~2000 at z +1600.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import planlib as L  # noqa: E402

P = L.Plan("depths")
P.notes = [
    "The Root Stair: a winding ledge of rock and giant roots over a dark chasm, from the hall's tunnel at the",
    "back down to the low tunnel to the Root Chamber at the front-left. Its middle switchback crosses the gap",
    "on a root bridge; a root spur off the last switchback ends at an island with a chest (Ether).",
    "Random battles (scene 22). No people.",
]

HW = 220.0                        # the ledge half-width: 440 wide, the player's centre keeps 80 off each side
TUNNEL_N = (480.0, 1880.0)        # the hall tunnel: where the floor ends in the back wall
TUNNEL_S_X = -560.0               # the low tunnel to the Root Chamber, on the bottom edge
BOTTOM = -2190.0                  # the floor runs off the bottom canvas row here

# the legs' centre lines (z): the back ledge, the bridge leg, the low leg
Z1, Z2, Z3 = 1240.0, 250.0, -820.0
BRIDGE = (-330.0, 330.0)          # leg 2's x span that is a root over the gap (the scene drops the ground under it)
ISLAND = (640.0, -1640.0)         # the root-island with the chest
ISLAND_R = 290.0

# ---- the walkable floor
P.walk.ribbon([TUNNEL_N, (480, 1500), (430, Z1 + 20)], HW)                          # out of the hall tunnel
P.walk.disc((430, Z1), 300)                                                        # the landing below it
P.walk.ribbon([(500, Z1), (-200, Z1 + 30), (-850, Z1 - 20)], HW, caps=(True, True))  # leg 1: west along the back wall
P.walk.ribbon([(-850, Z1 - 20), (-1020, 900), (-1000, 520), (-820, Z2)], HW, caps=(True, True))  # the west turn, down
P.walk.ribbon([(-820, Z2), (0, Z2 + 10), (820, Z2)], HW, caps=(True, True))        # leg 2: east, over the root bridge
P.walk.ribbon([(820, Z2), (1000, -20), (980, -430), (780, Z3)], HW, caps=(True, True))  # the east turn, down
P.walk.ribbon([(780, Z3), (100, Z3 - 20), (-560, Z3 + 10)], HW, caps=(True, True))  # leg 3: west, low over the chasm
P.walk.ribbon([(-560, Z3 + 10), (-700, -1150), (-620, -1600), (TUNNEL_S_X, BOTTOM)], HW,
              caps=(True, False))                                                   # down to the low tunnel
P.walk.ribbon([(560, Z3 - 60), (640, -1150), ISLAND], 210, caps=(True, True))       # the root spur, south
P.walk.disc(ISLAND, ISLAND_R)                                                      # the root-island

# ---- doors
P.exit("to_hall", L.door_zone("north", TUNNEL_N[0], 230, 320)(TUNNEL_N[1]))
P.exit("to_lair", L.door_zone("south", TUNNEL_S_X, 240, 330)(BOTTOM))

# ---- arrivals: 0 = the default spawn (New Game / debug warp), then one per door that leads here
P.arrival(0, (430, 1300), L.FACE["south"])
P.arrival(1, (450, 1380), L.FACE["south"])           # out of the hall tunnel, onto the landing
P.arrival(2, (-640, -1480), L.FACE["north"])          # just in from the low tunnel from the Root Chamber

# ---- things the field.toml places by name
P.marker("chest", (ISLAND[0], ISLAND[1] - 60))          # on the root-island; COPIED by hand into the field.toml [[chest]] pos
#   (a [[chest]] has no name, so it cannot join this marker): move ISLAND -> update hm_depths.field.toml too

# ---- what a character can stand behind: pass index -> (name, the ground spot that gives its depth)
P.piece(10, "tunnel", (TUNNEL_S_X, -2300))            # the low rock arch over the way to the Root Chamber
P.piece(11, "column", (980, -2000))                   # a root-wrapped stalactite column, right foreground

if __name__ == "__main__":
    v, t, loops = P.walkmesh()
    print(len(v), "verts", len(t), "tris")
    for w in P.check(loops, v, t):
        print("WARNING", w)

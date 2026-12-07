"""HM_TRAIL (31606) -- Thornwood Trail. The ground plan.

A dark old forest, seen on the WIDE scrolling camera (768 x 448, the view pans sideways). The trail comes in
at the bottom-left from the Old Road, winds up and right between giant trunks (two of them stand in the
FOREGROUND, and the trail passes behind them), and crosses a creek that runs north-south through the middle
of the picture on a log bridge -- the only crossing: the walkable floor over the water is the bridge deck
and nothing else. On the far bank the trail forks: a short spur runs off to the right and back to a mossy
hollow with a chest; the trail itself climbs to the back-right and leaves north between two leaning trunks
toward Cliff Hollow.

(east, north) world units; north is into the picture, the camera is south. Camera preset "ext_wide": the
bottom canvas row is z ~ -2700, row 250 is z ~ -500, row 165 is z ~ +1500; the canvas is ~4400 wide at
the bottom and ~6400 at row 250.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import planlib as L  # noqa: E402

P = L.Plan("trail")
P.notes = [
    "The forest between the Old Road and the cave: the first room with random battles (Goblin, Fang).",
    "The creek splits the picture in two; the log bridge is the only way across.",
    "A side spur to a mossy hollow holds a chest (Hi-Potion), out of the way of the through route.",
    "The trail leaves north-east between two leaning trunks toward Cliff Hollow and the cave.",
]

BRIDGE_Z = -820.0                 # the bridge's centre line (it runs west-east, straight across the creek)
BRIDGE_X = 560.0                  # the deck runs from -BRIDGE_X to +BRIDGE_X; the creek's banks are at ~+-330
BRIDGE_HW = 200.0                 # the walkable half-width ON the deck (the deck art is wider: 600)
HOLLOW = (2750.0, 450.0)          # the mossy hollow at the end of the spur
HOLLOW_R = 420.0

# the creek's centre line, south to north (the scene reads it to cut the channel and lay the water)
CREEK = [(60, -3400), (-40, -2400), (40, -1500), (0, -820), (-60, -100), (60, 700), (-40, 1600), (80, 2800), (0, 4600)]

# ---- the walkable floor
# west of the creek: up from the road at the bottom-left, curling right to the bridge's west end
P.walk.ribbon([(-1750, -2650), (-1700, -2250), (-1520, -1750), (-1180, -1300), (-850, -930), (-690, -835), (-560, BRIDGE_Z)], 280)
# the log bridge: the only walkable floor over the water
P.walk.ribbon([(-BRIDGE_X - 40, BRIDGE_Z), (BRIDGE_X + 40, BRIDGE_Z)], BRIDGE_HW, smooth=False)
# east of the creek: up and right to the fork, then on to the back-right and out between the leaning trunks
P.walk.ribbon([(560, BRIDGE_Z), (700, -812), (930, -680), (1230, -380), (1420, 60), (1620, 600), (1830, 1100), (1950, 1550)], 270)
# the spur to the mossy hollow, and the hollow itself
P.walk.ribbon([(1330, -120), (1850, 120), (2400, 330)], 220)
P.walk.disc(HOLLOW, HOLLOW_R)

# ---- doors
P.exit("to_road", L.door_zone("south", -1750, 300, 330)(-2650))
P.exit("to_mouth", L.door_zone("north", 1950, 290, 330)(1550))

# ---- arrivals: 0 = the default spawn (New Game / debug warp) = arrival 1
P.arrival(0, (-1580, -1980), 160)                    # just inside from the road, facing up the trail (north-east)
P.arrival(1, (-1580, -1980), 160)
P.arrival(2, (1790, 920), 32)                        # back down from Cliff Hollow, facing south-west

# ---- spots the field.toml uses
P.marker("chest", (2880, 640))                       # at the back of the mossy hollow

# ---- what a character can stand behind: pass index -> (name, the ground spot that gives its depth)
P.piece(10, "trunk_w", (-900, -2150))                # the giant foreground trunk left of centre
P.piece(11, "trunk_e", (470, -2050))                 # the giant foreground trunk right of the creek
P.piece(12, "rail", (0, BRIDGE_Z - 300))             # the bridge's near (south) rail
P.piece(13, "arch", (1950, 1470))                    # the two leaning trunks at the north-east way out

if __name__ == "__main__":
    v, t, loops = P.walkmesh()
    print(len(v), "verts", len(t), "tris")
    for w in P.check(loops, v, t):
        print("WARNING", w)

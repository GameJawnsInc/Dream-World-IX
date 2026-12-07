"""HM_DEPTHS (31609) -- Bellroot Cave, the Root Stair, blocked out in Blender on the field's exact camera.

    blender -b -P studies/village-cave-campaign/blockout/scenes/depths.py -- [--spp 32] [--res 100]

(run.py does this with the right steps around it). Reads out/depths/cam.json and out/depths/plan.npz.

What is here, back (top of the picture) to front (bottom):
  - the cave's back wall, rising out of the dark, and in it the tunnel mouth up to Glowworm Hall (a rock
    lintel over a slot whose floor runs on into black)
  - the ledge: a landing under the tunnel, then west along the back wall, down past the west wall, east
    across the chasm on a ROOT BRIDGE (one huge root is the floor over the gap), down the east turn, west
    again low over the chasm, and down to the bottom-left
  - a root spur from the last switchback, south over the gap to a rock island wrapped in roots: the chest
  - everything off the ledge falls away steeply into a chasm that fades to black
  - foreground: the low rock arch of the tunnel on to the Root Chamber, bottom-left, roots hanging from its
    lintel (front piece 10); a root-wrapped stalactite column at the right edge (front piece 11)
Light: no sun. Blue crystal clusters on the rock beside the ledge and glowing pods on the roots, and a
faint cool fill from above so the floor reads.
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bl_block as B  # noqa: E402
from bl_block import PAL, hexc, pick  # noqa: E402

S = B.Stage("depths")
R = S.rng

# from plans/depths.py
Z2, Z3 = 250.0, -820.0
BRIDGE_X = 330.0                      # leg 2's root-bridge span is |x| < this
TUNNEL_N_X = 480.0                    # the hall tunnel's slot through the back wall
ISLAND = (640.0, -1640.0)
SPUR_N = (-1330.0, -1060.0)           # the spur's gap (z), between the low leg and the island
ARCH_Z = -2300.0                      # the low tunnel's arch, just below the bottom canvas row (bottom-left)
LANE_X = -560.0                       # the way out under it (plans/depths.py TUNNEL_S_X)
DEEP = -3600.0                        # the chasm floor


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def wall_z(x):
    """Where the back wall leaves the ledge level (z), a little ragged."""
    return 1500 + 70 * np.sin(x / 260.0) + 40 * np.cos(x / 120.0)


def west_x(n):
    """Where the west wall leaves the ledge level (x), by z."""
    return np.interp(n, [-2600, -1200, -500, 0, 4000], [-950, -950, -1000, -1330, -1330])


def gaps(x, n):
    """1 where the floor is a ROOT over the gap (the rock under it is gone), 0 elsewhere."""
    bridge = (1 - smooth((np.abs(x) - BRIDGE_X) / 90.0)) * (np.abs(n - Z2) < 430)
    spur = (1 - smooth((np.abs(x - 610) - 300) / 60.0)) * smooth((n - SPUR_N[0]) / 40.0) * smooth((SPUR_N[1] - n) / 40.0)
    return np.maximum(bridge, spur)


def lane(x):
    """1 in the way out to the Root Chamber (between the arch's posts), 0 outside it."""
    return 1 - smooth((np.abs(x - LANE_X) - 290) / 60.0)


def height(d, x, n):
    noise = 80 * np.sin(x / 170.0 + n / 240.0) * np.cos(n / 150.0 - x / 310.0) + 35 * np.sin(x / 61.0 + n / 47.0)
    rough = smooth((d - 25) / 120.0)
    # the chasm: every ledge edge is a cliff, steep and deep
    h = DEEP * np.clip((d - 25) / 260.0, 0, 1) ** 0.55 + noise * rough
    NEG = -1e9
    # the back wall, with the hall tunnel's slot cut through it (its floor runs on into the dark)
    wz = wall_z(x)
    slot_open = 1 - smooth((np.abs(x - TUNNEL_N_X) - 190) / 90.0)
    slot_open = slot_open * (n < 2250)
    back = 5200 * np.clip((n - wz) / 600.0, 0, 1) ** 0.65 * (1 - slot_open) + noise * 1.5
    h = np.maximum(h, np.where(n > wz, back, NEG))
    # the west wall, closing in toward the bottom-left
    xw = west_x(n)
    west = 5200 * np.clip((xw - x) / 600.0, 0, 1) ** 0.65 + noise * 1.5
    h = np.maximum(h, np.where(x < xw, west, NEG))
    # a rock shoulder right of the way out (the arch's right post stands on it), dropping into the chasm east
    sh = 520 * smooth((-1760 - n) / 200.0) * smooth((60 - x) / 160.0) * smooth((d - 25) / 80.0) + noise * 0.5
    sh = sh * (1 - lane(x))                               # ... but never in the way out itself
    h = np.maximum(h, np.where((n < -1700) & (x < 120), sh, NEG))
    # the way out runs on, flat, under the arch and off the bottom of the picture (not into the chasm)
    h = np.where((lane(x) > 0.5) & (n < -2150), np.maximum(h, 0.0), h)
    # the walk is flat at 0 ...
    h = np.where(d < 25, 0.0, h)
    # ... except where a root carries it over the gap: no rock there at all
    g = gaps(x, n)
    h = h * (1 - g) + (DEEP + noise) * g
    return h


def colour(d, x, n):
    hh = height(d, x, n)
    floor = hexc("#6e5a50")
    floor2 = hexc("#5e4e48")
    rock, rock2 = hexc(PAL["cave_rock"][1]), hexc(PAL["cave_rock"][3])
    mott = 0.5 + 0.5 * np.sin(x / 93.0 + np.cos(n / 127.0) * 2.3)
    fl = floor * (1 - mott[..., None]) + floor2 * mott[..., None]
    rk = rock * (1 - mott[..., None]) + rock2 * mott[..., None]
    t = smooth((d - 10) / 50.0)
    c = fl * (1 - t[..., None]) + rk * t[..., None]
    # a pale worn lip along the ledge edge, so the walk's outline reads against the drop
    lip = np.exp(-((d - 18) / 14.0) ** 2) * 0.35
    c = c * (1 + lip[..., None])
    # down the cliffs into black; up the walls into gloom
    down = np.clip(1 + hh / 600.0, 0.0, 1) ** 2.2
    up = np.clip(1 - hh / 4000.0, 0.18, 1)
    f = np.where(hh < 0, down, up)
    # the low tunnel's throat: the floor runs into shadow under the arch, so the way out reads as a door
    throat = 1 - 0.85 * smooth((-1930 - n) / 330.0) * lane(x)
    return c * (f * throat)[..., None]


# margin < 0: the height function owns the walk too (0 on it, but the CHASM under the root spans)
S.ground(height, colour, step=30.0, margin=-1.0, extent=(-3200, -3400, 3200, 5200))


def dist(x, n):
    return S.dist_at(x, n)


rootm = S.mb()
glow_root = S.mb("glow_soft")
glow_cry = S.mb("glow_soft")
rockm = S.mb()


def pods(path, k, r=26):
    """Glowing pods along a root (x, n, up) path."""
    path = np.asarray(path, float)
    for t in np.linspace(0.1, 0.9, k):
        i = t * (len(path) - 1)
        a, b = path[int(i)], path[min(int(i) + 1, len(path) - 1)]
        p = a + (b - a) * (i - int(i))
        off = R.uniform(-1, 1, 3) * np.array([40, 40, 30])
        B.blob(glow_root, tuple(p + off), (r, r, r * 0.8), hexc("#cfe27a") * R.uniform(0.8, 1.1), R)


# ---- the ROOT BRIDGE: one giant root spans leg 2's gap, its crown flush with the walk
bridge_path = [(-900, Z2 + 40, -400), (-450, Z2 + 10, -292), (0, Z2 + 5, -262), (450, Z2 - 5, -292), (900, Z2 - 30, -410)]
B.tube(rootm, bridge_path, [360, 300, 270, 300, 360], pick(R, PAL["root"]), sides=14)
# lesser roots braided along it, below the walking crown
B.root(rootm, [(-850, Z2 - 260, -500), (-300, Z2 - 280, -300), (200, Z2 - 270, -330), (800, Z2 - 220, -650)], R, r0=110, r1=60)
B.root(rootm, [(-800, Z2 + 300, -600), (-200, Z2 + 290, -320), (350, Z2 + 300, -380), (850, Z2 + 260, -700)], R, r0=100, r1=50)
for side in (-1, 1):                                   # tendrils hanging off it into the dark
    for k in range(5):
        x0 = R.uniform(-280, 280)
        B.root(rootm, [(x0, Z2 + side * 300, -320), (x0 + R.uniform(-60, 60), Z2 + side * 330, -900),
                       (x0 + R.uniform(-90, 90), Z2 + side * 300, -1500 - R.uniform(0, 600))], R, r0=34, r1=10)
pods([(-450, Z2 - 300, -260), (0, Z2 - 320, -250), (450, Z2 - 300, -270)], 4)
pods([(-450, Z2 + 320, -250), (0, Z2 + 330, -240), (450, Z2 + 320, -260)], 3)

# ---- the ROOT SPUR: a root from the low leg down to the island, and roots wrapping the island's rock
spur_path = [(560, -760, -520), (590, -1000, -330), (640, -1200, -320), (650, -1420, -360), (660, -1640, -600)]
B.tube(rootm, spur_path, [320, 330, 320, 330, 380], pick(R, PAL["root"]), sides=12)
pods([(520, -1050, -250), (560, -1250, -240)], 3)
pods([(760, -1050, -250), (780, -1250, -250)], 2)
for k in range(9):                                     # roots clutching the island pillar
    a = 2 * math.pi * k / 9 + R.uniform(-0.2, 0.2)
    r0 = 300
    B.root(rootm, [(ISLAND[0] + math.cos(a) * (r0 + 25), ISLAND[1] + math.sin(a) * (r0 + 25), -50),
                   (ISLAND[0] + math.cos(a) * (r0 + 40), ISLAND[1] + math.sin(a) * (r0 + 40), -300),
                   (ISLAND[0] + math.cos(a + 0.3) * (r0 + 90), ISLAND[1] + math.sin(a + 0.3) * (r0 + 90), -1200),
                   (ISLAND[0] + math.cos(a + 0.5) * (r0 + 40), ISLAND[1] + math.sin(a + 0.5) * (r0 + 40), -2400)],
           R, r0=70, r1=30)

# ---- roots down the back wall and the west wall, out of the rock and into the dark
for (x0, n0) in ((-700, 1560), (-150, 1600), (850, 1580), (1350, 1560), (-1540, 900), (-1420, 300), (1700, 1600)):
    top = S.on_ground(x0, n0 + 250)
    pts = [(top[0], top[1], top[2] + 300), (x0 + R.uniform(-80, 80), n0 + 40, 250), (x0 + R.uniform(-120, 120), n0 - 20, 30)]
    if dist(x0, n0 - 60) > 100:                       # this one hangs over the drop: let it go down
        pts.append((x0 + R.uniform(-150, 150), n0 - 100, -1800))
    B.root(rootm, pts, R, r0=90, r1=36)
    pods(pts, 2, r=22)

# ---- the hall tunnel: a rock lintel over the slot, a black throat behind
B.box(rockm, (TUNNEL_N_X, 2080, 700), (560, 400, 3800), pick(R, PAL["cave_rock"]))
for k in range(7):                                     # break up the block over the mouth
    B.rock(rockm, (TUNNEL_N_X + R.uniform(-260, 260), 1890 + R.uniform(0, 60), 700 + k * 420),
           (R.uniform(300, 520), 220, R.uniform(260, 420)), pick(R, PAL["cave_rock"]), R)
B.box(S.mb(), (TUNNEL_N_X, 2240, -50), (520, 40, 900), hexc("#050407"))
for sx in (-1, 1):                                     # roots framing the mouth
    B.root(rootm, [(TUNNEL_N_X + sx * 320, 1900, 1400), (TUNNEL_N_X + sx * 300, 1860, 600),
                   (TUNNEL_N_X + sx * 250, 1830, 40)], R, r0=80, r1=40)
S.point("HallTunnel", (TUNNEL_N_X, 2300, 300), colour=(0.55, 0.75, 1.0), power=120.0)

# ---- crystals: on rock beside the ledge, never on the walk
CRY = [(-350, 1580), (1000, 1590), (-1360, 640), (-1150, -700), (-60, -1980), (870, -1830), (1250, 300), (40, 1560)]
for (x, n) in CRY:
    g = S.ground_at(x, n)
    B.crystal(glow_cry, (x, n, g), R, h=R.uniform(220, 340), r=70)
    power = 450.0 if g < 400 and n > -1800 else 180.0    # high on a wall, or by the arch: softer
    S.point(f"Crystal_{x}_{n}", (x, n - 220, g + 300), colour=(0.45, 0.7, 1.0), power=power)
# root-glow lights over the bridge and the spur
# (kept low and close over the crowns, so the gaps under the roots stay black)
S.point("BridgeGlowS", (0, Z2 - 300, 260), colour=(0.8, 0.95, 0.45), power=260.0)
S.point("BridgeGlowN", (0, Z2 + 320, 220), colour=(0.8, 0.95, 0.45), power=160.0)
S.point("SpurGlow", (650, -1200, 260), colour=(0.8, 0.95, 0.45), power=300.0)

# stalagmites and boulders on the rock, off the walk -- only north of z -1300: anything further front stands
# in front of the way out (the plate is behind every character, so a player would be drawn over it)
for (x, n) in S.scatter(18, (-2200, -1300, 2400, 1700), min_dist=120, max_dist=260, spacing=320):
    if S.ground_at(x, n) > -120:
        B.stalagmite(rockm, S.on_ground(x, n), R, h=R.uniform(250, 520), r=R.uniform(70, 120))
for (x, n) in S.scatter(14, (-2200, -1300, 2400, 1700), min_dist=80, max_dist=200, spacing=300):
    if S.ground_at(x, n) > -80:
        B.rock(rockm, S.on_ground(x, n), (R.uniform(140, 260),) * 2 + (R.uniform(100, 180),), pick(R, PAL["cave_rock"]), R)
# stalactites hanging into view from the dark ceiling at the back
for k in range(10):
    x = R.uniform(-1800, 2200)
    n = R.uniform(1900, 3200)
    h = R.uniform(900, 1800)
    B.lathe(rockm, [(R.uniform(110, 180), 0), (60, -h * 0.6), (6, -h)], (x, n, 4200), pick(R, PAL["cave_rock"]), segs=8,
            wobble=0.1, close_top=False)

# ---- front piece 10: the low tunnel's rock arch over the way out (bottom-left), roots hanging from it
arch = S.mb("vc", 10)
archr = S.mb("vc", 10)
for (px, r) in ((-880, 130), (-235, 110)):
    B.lathe(arch, [(r * 1.25, -40), (r, 260), (r * 0.9, 520), (r * 1.1, 600)], (px, ARCH_Z, 0), pick(R, PAL["cave_rock"]),
            segs=10, wobble=0.08)
B.tube(arch, [(-1000, ARCH_Z, 560), (-760, ARCH_Z - 10, 640), (-560, ARCH_Z - 15, 660), (-350, ARCH_Z - 10, 640),
              (-150, ARCH_Z, 560)], [110, 95, 90, 95, 110], pick(R, PAL["cave_rock"]), sides=9)
for k in range(8):                                      # the root curtain hanging from it
    x = -780 + k * 62 + R.uniform(-15, 15)
    B.root(archr, [(x, ARCH_Z - 80, 600), (x + R.uniform(-25, 25), ARCH_Z - 95, R.uniform(470, 530))], R, r0=18, r1=8)
S.point("ArchGlow", (-560, ARCH_Z + 650, 260), colour=(0.8, 0.95, 0.45), power=120.0)   # the approach, not the throat

# ---- front piece 11: a root-wrapped stalactite column at the right edge of the foreground
col = S.mb("vc", 11)
CX, CN = 980.0, -2000.0
B.lathe(col, [(260, DEEP), (190, -1500), (140, 0), (120, 1500), (150, 3000), (230, 5200)], (CX, CN, 0),
        pick(R, PAL["cave_rock"]), segs=12, wobble=0.08, close_top=False)
for k in range(3):
    pts = []
    for j in range(14):
        a = k * 2.1 + j * 0.7
        zz = 3800 - j * 520
        rr = 170 + 30 * math.sin(j)
        pts.append((CX + math.cos(a) * rr, CN + math.sin(a) * rr, zz))
    B.tube(col, pts, np.linspace(55, 35, len(pts)), pick(R, PAL["root"]), sides=7)

# ---- light: no sun. A dark world, and a faint cool fill from above-front so the floor reads
S.world("#06070b", 0.2)
S.area("Fill", (-600, -2600, 7000), 5000, colour=(0.62, 0.68, 0.9), power=7000.0, aim=(0.1, 0.5, -1.0))
S.render()

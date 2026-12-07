"""HM_LAIR (31610) -- Bellroot Cave, the Root Chamber, blocked out in Blender on the field's exact camera.

    blender -b -P studies/village-cave-campaign/blockout/scenes/lair.py -- [--spp 32] [--res 100]

(run.py does this with the right steps around it). Reads out/lair/cam.json and out/lair/plan.npz.

What is here, south (bottom of the picture) to north (back):
  - the low tunnel up from the Root Stair, between rock banks, and over it where it opens into the chamber
    a thick ROOT ARCH (front piece 10: a character north of it is drawn behind it)
  - the round chamber floored with packed earth; two low root knuckles hump out of the wall's foot into notches
    in the floor (left-back, right-front), each kept inside its hole and under ~80 tall (no front piece needed)
  - its walls: violet-black rock climbing steeply into the dark, webbed with thick roots
  - at the back, the THRONE of braided roots, and cradled in it the LAMP-STONE: a big gold-amber orb, the
    room's main light (a strong warm point light inside it). Everything far from it falls to violet-black.
The Root Warden (the boss NPC) is a model the engine draws; it stands on the floor before the throne.

With `--battle 1` (battle_arena.py) the SAME chamber is dressed as the boss's battle map instead and saved,
unrendered, to out/lair_battle/scene_battle.blend. A battle camera stands on the floor and looks every way,
where the field camera looks down from the south, so in that mode: the wall stands full height all round
(the field keeps the front a low lip), the roots ride the wall down into the floor and are smooth and
grooved, roots creep out over the floor's rim, spikes and rubble stand at the wall's foot, and a canopy of
great roots closes the dark overhead. Every battle-only line is under `if BATTLE`; the field picture's
build is untouched (same shapes, same random draws).
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bl_block as B  # noqa: E402
from bl_block import PAL, hexc, pick  # noqa: E402

S = B.Stage("lair")
R = S.rng
plan = S.plan
CX, CZ, CR = 0.0, -150.0, 1150.0          # the chamber disc (plans/lair.py)
TX, TZ = 0.0, 1020.0                       # the throne (plans/lair.py THRONE)
ARCH_Z = -1420.0                           # the root arch (plans/lair.py ARCH_Z)
ORB = (TX, TZ - 20, 640.0)                 # the lamp-stone, cradled in the throne
ORB_R = 200.0
KNUCKLES = S.room.plan().KNUCKLES          # (east, north, hole radius): the root knuckles' holes in the floor
DARK_ROOT = ["#3c2c2c", "#34272a", "#43312e"]   # the wall roots, far from the stone: violet-black brown
BATTLE = "--battle" in sys.argv            # the battle map's dressing (see the module docstring)


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


# ---- the land: the floor flat; outside it the cave wall rises steeply into the dark. Toward the camera
# (the front rim and the tunnel banks) it stays a low lip, or it would hide the floor.
def height(d, x, n):
    wall = np.clip((d - 60) / 520.0, 0, 1) ** 0.6 * 2600
    front = 1.0 if BATTLE else 0.11 + 0.89 * smooth((n + 1250) / 1150.0)
    lump = 90 * np.sin(x / 230.0 + n / 410.0) * np.cos(n / 190.0 - x / 520.0)
    h = wall * front + lump * np.clip((d - 90) / 250, 0, 1)
    # inside the chamber's circle the plan's holes (the root knuckles, the throne's nest) are low mounds,
    # not walls: cap the rise there, blending back to the wall just past the rim
    rr = np.hypot(x - CX, n - CZ)
    cap = 20 + np.clip(d, 0, 200) * 0.2 + np.clip((rr - (CR - 40)) / 120.0, 0, 1) * 1e5
    # the throne's nest stays a low earth mound for the throne to stand on
    tr = np.hypot(x - TX, n - TZ)
    cap = np.minimum(cap, 60 + np.clip((tr - 300) / 150.0, 0, 1) * 1e5)
    return np.minimum(h, cap)


def colour(d, x, n):
    earth, earth2 = hexc("#6e5a50"), hexc("#5a4840")              # packed earth, pink-brown
    rock = np.array([hexc(c) for c in PAL["cave_rock"]]) * 0.62   # violet-black: the walls sink into the dark
    mott = 0.5 + 0.5 * np.sin(x / 83.0 + np.cos(n / 117.0) * 2.0)
    fl = earth * (1 - mott[..., None]) + earth2 * mott[..., None]
    k = ((np.floor(x / 170.0) + np.floor(n / 150.0)) % len(rock)).astype(int)
    rk = rock[k] * (0.85 + 0.15 * mott[..., None])
    t = np.clip((d - 15) / 120.0, 0, 1)[..., None]
    return fl * (1 - t) + rk * t


if BATTLE:
    # roots and stones as objects of their own (the bake gives each kind its own surface and texture), and a
    # finer ground: a 40-unit grid tears on a wall that climbs 780 in 70
    S.mats["bark"], S.mats["stone"] = B._mat_vc("bark", rough=0.8), B._mat_vc("stone", rough=0.9)
    S.ground(height, colour, step=24.0, extent=(CX - 1850, CZ - 1850, CX + 1850, CZ + 1850))
    roots, rock = S.mb("bark"), S.mb("stone")
else:
    S.ground(height, colour, step=40.0)
    roots = S.mb()
    rock = S.mb()


def chaikin(pts, n=1):
    """Corner-cutting: a polyline's corners rounded off (the ends stay put)."""
    p = np.asarray(pts, float)
    for _ in range(n):
        q = [p[0]]
        for a, b in zip(p[:-1], p[1:]):
            q += [0.75 * a + 0.25 * b, 0.25 * a + 0.75 * b]
        q.append(p[-1])
        p = np.asarray(q)
    return p


def bark(mb, pts, radii, col, sides=9, n=1):
    """Battle only. A root as a smooth tube with lengthwise grooves (each side its own shade)."""
    p = chaikin(pts, n)
    r = np.interp(np.linspace(0, 1, len(p)), np.linspace(0, 1, len(radii)), radii)
    streak = 1.0 + 0.2 * np.sin(np.arange(sides) * 2.3 + R.uniform(0, 6.28))
    cols = np.asarray(col, float)[None, None, :] * streak[None, :, None] * np.ones((len(p), 1, 1))
    B.tube(mb, p, r, cols.reshape(-1, 3), sides=sides)


def root(mb, pts, rng, r0=60, r1=20):
    """B.root; in the battle map, the smooth grooved kind."""
    if not BATTLE:
        return B.root(mb, pts, rng, r0=r0, r1=r1)
    bark(mb, pts, [r0, r1], pick(rng, PAL["root"]))


def wall_point(theta, d, lift=0.0, cx=CX, cz=CZ, r0=CR):
    """A point on the cave wall: angle ``theta`` around the chamber, ``d`` out from the floor's edge."""
    x, n = cx + (r0 + d) * math.cos(theta), cz + (r0 + d) * math.sin(theta)
    return S.on_ground(x, n, lift)


# ---- the root web on the walls: thick roots climbing out of the floor's edge up into the dark, and
# cross-roots binding them. Angles are measured from east, counter-clockwise (pi/2 = the back).
def dark_root(mb, pts, r0, r1):
    """A wall root: B.root's tube in the dark palette (the lamp-stone's light dies before the walls)."""
    pts = np.asarray(pts, float)
    if BATTLE:
        return bark(mb, pts, [r0, r1], pick(R, DARK_ROOT))
    B.tube(mb, pts, np.linspace(r0, r1, len(pts)), pick(R, DARK_ROOT), sides=7)


CLIMB_D = (-45, 15, 50, 80, 115, 160, 215, 280, 350, 430, 510, 575)


def climber(th, sway, wig, r0, tip=0.3, reach=None):
    """Battle only. A wall root that RIDES the wall (its centreline on the rock, so it stands half out of it)
    from a flared foot sunk in the floor's edge to a tip that dives back into the rock. The field's roots are
    straight chords from 50 outside the floor, which is right from above and reads from the floor as drapes
    hanging off the wall, ending in mid-air."""
    ds = CLIMB_D[:reach or len(CLIMB_D)]
    pts, rad = [], []
    for i, d in enumerate(ds):
        f = i / (len(ds) - 1)
        r = r0 * (1 - (1 - tip) * f) * (1.55 if i == 0 else 1.25 if i == 1 else 1.0)
        x, n, z = wall_point(th + sway * f + wig * math.sin(f * 7.0), d, lift=r * 0.5)
        if i == 0:
            z = -25.0
        if i == len(ds) - 1:
            z -= 2.5 * r
        pts.append((x, n, z))
        rad.append(r)
    bark(roots, pts, rad, pick(R, DARK_ROOT))


climbers = []
for k in range(30):
    th = -0.45 + (math.pi + 0.9) * k / 29 + R.uniform(-0.05, 0.05)           # round the sides and back
    if abs(th - math.pi / 2) < 0.24:                                            # the throne owns the back
        continue
    sway = R.uniform(-0.18, 0.18)
    wig = R.uniform(-0.07, 0.07)                                                # a root snakes; a trunk does not
    # the foot starts 50 OUT from the floor's edge, so no root lies over the walkable rim
    pts = [wall_point(th + sway * f + wig * math.sin(f * 7.0), d, lift=25)
           for f, d in ((0.0, 50), (0.2, 130), (0.4, 220), (0.6, 320), (0.8, 450), (1.0, 640))]
    r0 = R.uniform(40, 70)
    if BATTLE:
        climber(th, sway, wig, r0)
    else:
        dark_root(roots, pts, r0, r0 * 0.3)
    climbers.append(th + sway)
for band_d in (160, 330, 520):                                                   # the cross-roots
    for k in range(len(climbers) - 1):
        if R.uniform() < 0.25:
            continue
        a, b = climbers[k], climbers[k + 1]
        if BATTLE:                               # riding the wall like the climbers, not a chord through it
            r, j0, j1 = R.uniform(24, 36), R.uniform(-40, 40), R.uniform(-40, 40)
            pts = [wall_point(a + (b - a) * f, band_d + j0 + (j1 - j0) * f + 30 * math.sin(f * math.pi), lift=r * 0.5)
                   for f in np.linspace(-0.08, 1.08, 7)]
            bark(roots, pts, [r, r * 0.8], pick(R, DARK_ROOT), sides=7)
            continue
        pts = [wall_point(a + (b - a) * f, band_d + R.uniform(-40, 40), lift=20) for f in (0.0, 0.5, 1.0)]
        dark_root(roots, pts, R.uniform(30, 45), R.uniform(22, 32))
# a few great roots dropping from above the back wall, out of the dark
for th in (1.05, 1.3, 1.85, 2.1):
    top = wall_point(th, 700, lift=600)
    mid = wall_point(th + 0.05, 380, lift=250)
    low = wall_point(th + 0.08, 60, lift=10)
    dark_root(roots, [top, mid, low], 95, 45)

# ---- the two root knuckles: low humps of root at the wall's foot, in the notches the plan cuts for them. Every
# root stays INSIDE its hole (feet at most hole radius - 15 out, counting the tube's radius) and under ~80 tall,
# so nothing painted stands on walkable floor and no floor lies behind anything a player could be hidden by.
for (kx, kn, kr) in KNUCKLES:
    out = math.atan2(kn - CZ, kx - CX)                                          # from the chamber centre, outward
    for j, a in enumerate((out + 1.2, out + 1.9, out + 2.6)):                   # arcs across the notch
        r0 = 34 - 3 * j
        sp = kr - r0 - 15                                                       # foot distance from the centre
        dx, dn = math.cos(a) * sp, math.sin(a) * sp
        peak = 46 - 4 * j                                                       # centreline; top = peak + r0 < 80
        B.tube(roots, [(kx - dx, kn - dn, -30), (kx - dx * 0.45, kn - dn * 0.45, peak), (kx + dx * 0.45, kn + dn * 0.45, peak - 6),
                       (kx + dx, kn + dn, -30)], [r0, r0 * 0.95, r0 * 0.85, r0 * 0.7], pick(R, DARK_ROOT), sides=7)
    B.rock(rock, (kx, kn, -10), (kr * 1.2, kr * 1.1, 90), np.array(pick(R, PAL["cave_rock"])) * 0.7, R)

# ---- the throne: a tall braided back of roots against the wall, two arms curling forward into a bowl, and in
# the bowl the lamp-stone -- big, gold-amber, clear of anything in front of it (the room's one real light)
for s_ in range(6):                                                              # the back: braided, rising
    ph = 2 * math.pi * s_ / 6
    pts = []
    for i in range(10):
        t = i / 9
        r = 210 - 90 * t
        a = ph + t * 2.6
        pts.append((TX + r * math.cos(a) * 1.3, TZ + 230 + r * math.sin(a) * 0.6, -40 + t * 1700))
    root(roots, pts, R, r0=105, r1=55)
for side in (-1, 1):                                                             # the arms, curling into the bowl
    for k, (dz, lift) in enumerate(((0, 0), (60, 90))):
        root(roots, [(TX + side * 560, TZ + 160 + dz, -40), (TX + side * 470, TZ + 40 + dz, 250 + lift),
                       (TX + side * 300, TZ - 60 + dz, 430 + lift), (TX + side * 120, TZ - 70 + dz, 420 + lift * 0.5)],
               R, r0=100 - 25 * k, r1=60 - 15 * k)
    root(roots, [(TX + side * 230, TZ + 140, 1350), (TX + side * 330, TZ + 100, 900), (TX + side * 260, TZ + 10, 560)],
           R, r0=70, r1=35)                                                      # tendrils hanging over it
B.lathe(roots, [(40, 300), (170, 360), (250, 450), (270, 500)], (ORB[0], ORB[1], 0), pick(R, PAL["root"]),
        segs=14, wobble=0.12, seed=5, close_top=False)                           # the bowl
for s_ in range(5):                                                              # the bowl's fingers, below the
    a = 2 * math.pi * s_ / 5 + 0.3                                               # orb's equator only
    root(roots, [(ORB[0] + 230 * math.cos(a), ORB[1] + 230 * math.sin(a), 470),
                   (ORB[0] + 225 * math.cos(a + 0.25), ORB[1] + 225 * math.sin(a + 0.25), ORB[2] - 40)], R, r0=38, r1=16)
B.blob(S.mb("glow"), ORB, (ORB_R, ORB_R, ORB_R * 0.95), hexc("#ffc45a"), R, lump=0.03, rings=10, segs=18)
S.point("LampStone", (ORB[0], ORB[1] - ORB_R - 60, ORB[2]), colour=(1.0, 0.72, 0.34), power=7500.0, radius=1.2)
S.point("LampStoneFloor", (ORB[0], ORB[1] - 520, 300), colour=(1.0, 0.70, 0.36), power=1400.0, radius=1.5)

# ---- the tunnel: rock banks either side, and the ROOT ARCH (front piece 10) where it opens out
for side in (-1, 1):
    for j in range(5):
        n = -2250 + j * 210 + R.uniform(-40, 40)
        x = side * (430 + R.uniform(0, 140))
        B.rock(rock, (x, n, S.ground_at(x, n) - 30), (R.uniform(260, 380), R.uniform(220, 320), R.uniform(160, 260)),
               pick(R, PAL["cave_rock"]), R)
arch = S.mb("bark" if BATTLE else "vc", 10)
for strand, (w, h, r) in enumerate(((380, 600, 80), (350, 660, 52), (410, 560, 48))):
    lean = (strand - 1) * 45
    pts = [(-w, ARCH_Z + lean, -40), (-w * 0.95, ARCH_Z + lean, h * 0.55), (-w * 0.6, ARCH_Z + lean * 0.5, h * 0.92),
           (0, ARCH_Z, h), (w * 0.6, ARCH_Z - lean * 0.5, h * 0.92), (w * 0.95, ARCH_Z - lean, h * 0.55), (w, ARCH_Z - lean, -40)]
    xs = B.PL.smooth_path([(p[0], p[2]) for p in pts], 6)                   # smooth in the (east, up) plane
    ns = np.interp(np.linspace(0, 1, len(xs)), np.linspace(0, 1, len(pts)), [p[1] for p in pts])
    B.tube(arch, np.column_stack([xs[:, 0], ns, xs[:, 1]]), r, pick(R, PAL["root"]), sides=8)
for side in (-1, 1):                                                              # its feet, splayed into the ground
    for j in range(3):
        a = R.uniform(-0.8, 0.8) + (0 if side > 0 else math.pi)
        root(arch, [(side * 380, ARCH_Z, 80), (side * 380 + math.cos(a) * 200, ARCH_Z + math.sin(a) * 200, -30)], R, r0=60, r1=30)
# a faint cool light down the tunnel, so the way out reads as a way out
S.point("TunnelGlow", (0, -2300, 420), colour=(0.55, 0.6, 1.0), power=700.0, radius=1.0)

# ---- a few dim violet crystals in the wall roots (the Glowworm Hall's light, almost spent here)
CRYSTALS = [(-0.3, 120), (0.25, 200), (2.9, 160), (3.45, 120)]
if BATTLE:                                  # more of them, and brighter: the walls' only colour but the lamp's
    CRYSTALS += [(0.78, 250), (2.42, 230), (-0.85, 170), (4.0, 190), (1.18, 430), (1.98, 410)]
crystal_at = []
for (th, d) in CRYSTALS:
    p = wall_point(th, d, lift=0)
    B.crystal(S.mb("glow_soft"), p, R, h=220, r=55)
    S.point(f"Crystal{th:.1f}", (p[0], p[1], p[2] + 180), colour=(0.55, 0.6, 1.0), power=420.0 if BATTLE else 160.0)
    crystal_at.append([p[0], p[1], p[2] + 110])

# ---- light: no sun. A violet-black ambient, and the lamp-stone does the rest.
S.world("#1c1626", 0.18)
# (the battle map takes more of it: seen from the floor, the lamp alone paints every surface the same amber, and
# the violet from above is what tells a root's top from its side and the far floor from the near)
S.area("VioletFill", (0, -1200, 3200), 2400, colour=(0.62, 0.55, 0.85), power=900.0 if BATTLE else 240.0,
       aim=(0, 0.35, -1))


# =========================================================================== the battle map's own dressing
def dress_for_battle():
    import json

    import bpy

    SIDES = (-0.45, math.pi + 0.45)             # the wall's sweep, east round the back to west (the tunnel is south)

    def off_throne(th):
        return abs(th - math.pi / 2) > 0.42


    # lesser roots between the great ones
    for k in range(18):
        th = R.uniform(*SIDES)
        if off_throne(th):
            climber(th, R.uniform(-0.25, 0.25), R.uniform(-0.1, 0.1), R.uniform(20, 32), tip=0.25,
                    reach=int(R.integers(7, len(CLIMB_D) + 1)))
    # roots creeping from the wall's foot out over the floor's rim. The fight is inside ~550 of the centre (the party
    # 290 south of it, the boss 165 north, at the map's scale); nothing here comes within 680
    for k in range(30):
        th = R.uniform(-0.6, math.pi + 0.6)
        L, r0, bend = R.uniform(170, 470), R.uniform(24, 46), R.uniform(-0.25, 0.25)
        if not off_throne(th):
            continue
        pts, rad = [], []
        for f in (0.0, 0.12, 0.3, 0.5, 0.7, 0.88, 1.0):
            a = th + bend * f + 0.05 * math.sin(f * 9 + k)
            rr = CR + 55 - (L + 55) * f
            r = r0 * (1 - 0.92 * f)
            x, n = CX + rr * math.cos(a), CZ + rr * math.sin(a)
            pts.append((x, n, S.ground_at(x, n) + r * 0.3))
            rad.append(r)
        bark(roots, pts, rad, pick(R, DARK_ROOT), sides=8)
    # spikes and rubble at the wall's foot
    def spike(x, n, h, r):
        """A stalagmite: a broad foot drawn up into a slender point (B.stalagmite is nearly a straight cone,
        which from the floor is a traffic cone)."""
        col = np.array(pick(R, PAL["cave_rock"])) * 0.72
        B.lathe(rock, [(r, -30), (r * 0.78, h * 0.07), (r * 0.5, h * 0.28), (r * 0.31, h * 0.58), (r * 0.15, h * 0.85),
                       (4, h)], (x, n, 0.0), col, segs=9, wobble=0.2, seed=int(R.integers(1e6)), close_top=False)

    for k in range(11):                          # in clumps: one tall, one or two short beside it
        th, rr = R.uniform(-0.6, math.pi + 0.6), CR + R.uniform(-70, 15)
        h, r = R.uniform(190, 430), R.uniform(55, 95)
        if not off_throne(th):
            continue
        x, n = CX + rr * math.cos(th), CZ + rr * math.sin(th)
        spike(x, n, h, r)
        for j in range(int(R.integers(1, 3))):
            a, d = R.uniform(0, 6.28), r * R.uniform(1.0, 1.6)
            spike(x + d * math.cos(a), n + d * math.sin(a), h * R.uniform(0.25, 0.55), r * R.uniform(0.5, 0.75))
    for k in range(22):
        th, rr = R.uniform(-0.8, math.pi + 0.8), CR + R.uniform(-150, 0)
        size = (R.uniform(60, 150), R.uniform(60, 150), R.uniform(50, 110))
        col = np.array(pick(R, PAL["cave_rock"])) * 0.8
        if off_throne(th):
            B.rock(rock, (CX + rr * math.cos(th), CZ + rr * math.sin(th), -8.0), size, col, R)
    # the canopy: great roots from the wall tops to a knot over the chamber, and tendrils hanging from them. All
    # of it above 2000 (the walls top out at 2600): no camera goes there, the ones that look up see it
    HUB = (CX, CZ + 150.0, 3450.0)
    for k in range(9):
        th = -math.pi / 2 + math.pi / 9 + 2 * math.pi * k / 9 + R.uniform(-0.06, 0.06)   # none over the tunnel
        sw = R.uniform(-0.35, 0.35)
        pts = []
        for f, rad_, z in ((0.0, 1640, 2480), (0.25, 1420, 2900), (0.5, 1050, 3180), (0.75, 600, 3360), (1.0, 140, 3440)):
            a = th + sw * f
            pts.append((HUB[0] + rad_ * math.cos(a), HUB[1] - 150 * (1 - f) + rad_ * math.sin(a), z + R.uniform(-60, 60)))
        bark(roots, pts, [170, 150, 125, 105, 90], pick(R, DARK_ROOT), n=2)
        for j in range(2):
            i = int(R.integers(1, 4))
            f = R.uniform(0.2, 0.8)
            top = np.asarray(pts[i]) * (1 - f) + np.asarray(pts[i + 1]) * f
            drop = R.uniform(450, min(1100.0, top[2] - 2050.0))
            bark(roots, [top, top + (R.uniform(-60, 60), R.uniform(-60, 60), -drop * 0.5),
                         top + (R.uniform(-90, 90), R.uniform(-90, 90), -drop)], [30, 20, 3], pick(R, DARK_ROOT), sides=6)
    B.blob(roots, HUB, (340, 340, 230), np.array(pick(R, DARK_ROOT)), R, lump=0.2, rings=7, segs=12)

    S.build_meshes()
    out = S.room.out.parent / "lair_battle"
    out.mkdir(parents=True, exist_ok=True)
    (out / "scene.json").write_text(json.dumps({"centre": [CX, CZ], "radius": CR, "orb": list(ORB), "orb_r": ORB_R,
                                                "crystals": crystal_at}), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "scene_battle.blend"))
    faces = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
    print(f"battle scene: {len(bpy.data.objects)} objects, {faces} faces -> {out / 'scene_battle.blend'}")


if BATTLE:
    dress_for_battle()
else:
    S.render()

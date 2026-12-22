"""HG_YARD (31711) -- the Drill Yard, the ART PASS: the deserters' camp, built out of the ship that stranded them.

    py studies/aerie-campaign/artpass/art.py render --room yard [--spp 160] [--res 100] [--lamps 0] [--cloud 1] [--strip 0.16]

Same camera (out/yard/cam.json, checked against the engine before it renders), same ground plan (plans/yard.py: one
level, the three doors, every person and spot). Only the picture changes. Writes out/yard/render_<tag>.npz and
out/yard/lights.json; ``art.py finish --room yard --unlit unlit`` turns the lamps-on / lamps-out pair into the room's art.

THE VALUES THE LATER ROOMS CHANGE are the first block below (SUN_*, BOUNCE, FIRE, CLOUDS, WARM, HULL_LIGHT, STRIP, STACKS,
EXTRA): HG_YARD_H is this scene under flat grey light with the hunters' airship on the drill square; HG_YARD_E is this
scene at dawn with the hull's planks coming off and stacked. Neither is built here. (Tried once at ``--strip 0.5`` with
two stacks: the hull stands as ribs for half its length, the bulkhead and the hatches move with it.)

The brief (brief/yard.md) in its own order:
  1. the hull: kit.upturned_hull (the Spur's kit, made here): keel up, the planks in rows along its length, the cream
     stripe an unbroken line along the turn of the bilge, rivets and rust, the keel a dark spine down into the stem,
     hatches, a stovepipe smoking east, stones on tarred ropes, a dry-stone footing under the gunwales; its stern end
     stripped to the ribs as the barracks' porch, a plank bulkhead with the door under them
  2. the stern cabin: kit.stern_cabin, rolled 12 degrees toward the shoulder: the painted thistle and "THI" in cream
     block letters on its head row (bare boards where the rest of the name was), five windows with every pane cracked,
     the second from the east a warmer pane, a shallow broken gallery rail under them, the door in the east side with a
     whitewashed step
  3. the ground: swept earth with the broom's arcs (the 'earth' material), wheel ruts from the gate round the drill
     square to the forge (nobody carts across the square), the square's edge in whitewashed pebbles and a rectangle
     worn pale inside it; whitewashed kerb stones round the yard, along the walk from the gate and up the tower path
  4. the washing: three tarred lines ACROSS the view east of the kerb (cloth on a line that runs toward the camera is
     seen edge-on), each turned 25 degrees so the cloth faces the sun too; tabards faded to pink with the darker square
     on the chest, undyed shirts, streaming east
  5. the terraces: three steps up the east rim behind dry-stone walls laid level, the rim's own rock at their south end,
     cabbages, beans on stakes, a netted bed, reed hurdles on the crest
  6. the forge: kit.forge_shed: a lean-to of ribs and re-set planks (their stripes wander), a stone hearth and chimney,
     the fire (the one lamp: ``--lamps 0`` renders it cold; lights.json gives finish its light layer), anvil, quench tub,
     bellows, blades on a rack and beside them mended pots and a ploughshare
  7. the sword-dummies, straw, hacked and lopsided; the spear dummies put away in a rack under a lashed tarpaulin, their
     long ears just showing
  8. the roster board at the ribs' foot: ruled lines, chalk, one line scraped back to bare wood
  9. Sir Konrad's corner: a bench against the hull, a polish tin and rags, a cuirass on a stand with a bare square
 10. Mothie's place (front piece 10): a barrel with a letter slot, a little striped awning, a pennant on a stick
 11. the Signal Tower beyond the forge: kit.signal_tower, from the Tower's own plan, pale with distance
 12. the shoulder in beds (kit.cliff in three tiers, each shelf's outer half in the sun and the faces in shade), bare
     rock, tufts and thistles thick along the yard's edges, no pines; the Mist beyond the east rim and the north
     (lavender: the kit takes the Spur's warm grade back out of it, kit.materials(warm=)), the Heights' face running on
     north of the spur, its great beds faint lines, going into the Mist over 4,000 of height; two far pinnacles, stepped
     and broken-topped

THE LIGHT. The sun is the campaign's, from the west-south-west: it is BEHIND the shoulder and on the far side of the hull,
so this camera sees the shaded side of both. Three things answer that, each a named value below: the sun raised 8
degrees (it reaches further down the hull's east half and the tiers' shelves), kit.ground_bounce (the sunlit yard's warm
light thrown back into steep lee faces: the hull's flank, the tiers' faces), and the hull's paint a third lighter than
the kit's (HULL_LIGHT).

RED: the hull and the cloth are pink. The only fresh red is the two pennants on the tower path's poles (and the tiny one
on the tower's pole, far off). The blockout's red targets on the dummies are gone.

WHAT THE AUDIT DECIDED (occlusion.py on the blockout): the only thing drawn in front of floor was the west pole's flags
over the tower path. The pennants here fly from the poles' heads, 1,200 up, which clears the path's far end on screen.
Everything tall stands past the floor's edge, as the plan says. Mothie's barrel is the one new thing near the floor, on
the front kerb's line south of every walker: a front piece. On the art the audit flagged one thing, the cabin's stern
gallery: the floor runs 20 from the stern, and a gallery 150 deep stood in front of a walker there. It is 76 deep now
(kit.stern_cabin(gallery=)), and the audit flags nothing.

THE STRONGER PASS (one lamps pair; ``-- --pave 0 --sea 0 --red 0`` gives back the fourth pass's picture, less the smoke's
transparent bounces): the spur's top behind the camp in limestone breaking through the soil (build_pavement), the two
pennants' red glowing (red_cloth: 'pane', the Gate's recipe), the Mist in swells with its calm held only where the rock
goes in (SEA_FEET, SEA).
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "blockout"))
import hm  # noqa: E402

RM = hm.use_our_rooms()            # our rooms.py is ``rooms``; the village's blockout folder is importable
import bl_block as BB  # noqa: E402  -- the Stage: this room's camera, plan raster and render
import planlib as PL  # noqa: E402

sys.path.insert(0, str(HERE))
import kit as K  # noqa: E402
import weather  # noqa: E402

A, B = K.A, K.B
hexc, pick = B.hexc, B.pick
UP = K.UP

# =========================================================================== THE VALUES THE LATER ROOMS CHANGE
SUN_LIFT = 8.0                      # degrees the campaign's sun is raised (+) or lowered (-), 10 at most. Raised: the
                                    # camera sees the hull's EAST half, which this sun (from the west-south-west) only
                                    # grazes; higher, it lights the hull's bottom down to the turn of the bilge
SUN_DIR = None                      # None = the campaign's one sun (kit.sunlight). HG_YARD_E: the way dawn light travels,
                                    # (east, north, up), e.g. (-0.90, 0.25, -0.36): low in the east, shadows long to the west
SUN = dict(energy=5.8, colour=(1.0, 0.94, 0.85), sky="#9db0f0", sky_strength=0.7)   # HG_YARD_H: energy ~0.6, a grey sky ~1.6
FIRE = 90.0                         # the forge fire's light (the one lamp): in this sun it shows only inside its shed
BOUNCE = 2.4                        # kit.ground_bounce: the sunlit yard's light thrown back into the hull's shaded flank
                                    # (0 = none: HG_YARD_H's flat grey light has no bounce)
# cloud shadows [(x, n, up, rx, rn, strength)]: one across the front third, the plain swept earth by the way in (the
# party arrives in shade and sees the square and the hull in sun); one high on the shoulder, the large surface
CLOUDS = [(-600.0, -2760.0, 0.0, 1900.0, 700.0, 0.62), (-3900.0, 2900.0, 1000.0, 1400.0, 2300.0, 0.5)]
WARM = K.SPUR_WARM                  # the room's grade, what finish is given as --warm: the kit takes it back out of the Mist
                                    # and of far rock (kit.materials(warm=)), so they come out lavender. Change the two together
HULL_LIGHT = 1.3                    # kit.upturned_hull(light=): the paint's own colour, raised for the half the sun grazes
STRIP = None                        # the share of the hull stripped to the ribs; None = the plan's (0.16). HG_YARD_E raises it
STACKS = []                         # [(x, n, yaw degrees, count)]: hull planks taken off and stacked (HG_YARD_E)
EXTRA = None                        # a function (mb, S) -> None that adds one more piece (HG_YARD_H: the airship)

ARGS = {"flags": 1.0, "cloud": 1.0, "lamps": 1.0, "strip": -1.0, "slab": 1.0,
        # the stronger pass (0 gives back the fourth pass's picture): the spur's top behind the camp in limestone breaking
        # through ("pave"), the Mist in swells with smaller calm round the rock's feet ("sea"), the two pennants' red glowing
        # (the Gate's recipe: 'pane', ALX_RED mixed "grey" toward its own grey, times "red"; "red" 0 = the lit cloth)
        "pave": 1.0, "sea": 1.0, "red": 3.8, "grey": 0.35}
_argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for _i in range(0, len(_argv) - 1, 2):
    if _argv[_i].lstrip("-") in ARGS:
        ARGS[_argv[_i].lstrip("-")] = float(_argv[_i + 1])
LAMPS = ARGS["lamps"] > 0

S = BB.Stage("yard")
PM = S.room.plan()                  # the plan module
PIECE = {name: pid for pid, (name, _foot) in S.plan.pieces.items()}
FRONT, EAST, BACK, WEST = PM.FRONT, PM.EAST, PM.BACK, PM.WEST
HULL_STRIP = PM.STRIP if (STRIP is None and ARGS["strip"] < 0) else (ARGS["strip"] if ARGS["strip"] >= 0 else STRIP)
MIST = -4000.0
EYE = (0.0, -5032.0)                # the camera's plan position
MBS = {}


def mb(mat, piece=0):
    return MBS.setdefault((mat, piece), B.MB())


# --------------------------------------------------------------------------- the land
NPZ = S.npz
X0, Z0, CELL = float(NPZ["x0"]), float(NPZ["z0"]), float(NPZ["cell"])
DIST = NPZ["dist"]
EDGE = np.zeros(DIST.shape, np.float32)       # filled in main(): the distance INTO the floor from its edge

# the spur's lip (the blockout's), walked from the front-right round the tip: the Mist is on its right
LIP = [(2350.0, -6000.0), (2350.0, -2400.0), (2450.0, -1500.0), (2700.0, -400.0), (2750.0, 600.0), (2550.0, 1800.0),
       (2250.0, 3200.0), (1700.0, 4500.0), (1100.0, 5500.0), (400.0, 6250.0), (-600.0, 6650.0), (-1700.0, 6850.0),
       (-2700.0, 6950.0)]
# the shoulder's foot (the blockout's), walked north: the yard is on its right. Then the Heights' east face running on
# north of the spur, standing in the Mist
SH_A = [(-2350.0, -3400.0), (-2350.0, -2450.0), (-2650.0, -1400.0), (-2600.0, -760.0), (-1900.0, -350.0), (-1820.0, 600.0),
        (-1850.0, 2400.0), (-2100.0, 3800.0), (-2400.0, 5300.0), (-2700.0, 6950.0)]
SH_FAR = [(-2700.0, 6950.0), (-3000.0, 16000.0), (-3300.0, 30000.0), (-3600.0, 50000.0)]   # its end is above the picture
FAR_FADE = 4200.0                                                        # the height over which that face goes into the Mist
SH_ALL = SH_A + SH_FAR[1:]
SH_B = [tuple(p) for p in K.offset_line(SH_ALL, 520.0)]                  # the second tier's foot: far enough back that the
                                                                         # first shelf's outer half is in the sun (the tier above
                                                                         # it throws a shadow 340 long), not a lit hairline
SH_C = [(-3950.0, -3400.0), (-3950.0, -2000.0), (-4100.0, -900.0), (-3600.0, 200.0), (-3450.0, 1500.0), (-3500.0, 2800.0),
        (-3750.0, 4200.0), (-4050.0, 5600.0), (-4350.0, 7200.0), (-4650.0, 16000.0), (-4950.0, 30000.0), (-5250.0, 50000.0)]
A_TOP, B_TOP, C_TOP = 430.0, 1000.0, 2500.0                              # the tiers' tops (the third runs off the picture)
A_BAT, B_BAT, C_BAT = 0.14, 0.14, 0.14
FAR_BAT = A_BAT * (A_TOP + 14.0) / (A_TOP + 4400.0)                     # the far face's lean: its top edge is the near tier's
_W = [(-14000.0, 50000.0), (-14000.0, -3400.0)]
PA, PB, PC = SH_ALL + _W, SH_B + _W, SH_C + _W
LAND = LIP + [(-3000.0, 16000.0), (-14000.0, 16000.0), (-14000.0, -6000.0)]
TER_X, TER_W, TER_STEP = 1950.0, 275.0, 200.0                            # the terraces: the first one's west edge, their width, their rise
TER_S, TER_N = -1350.0, 1100.0
# THE SCALE PASS (a person is 530 to the hat's tip, a moogle about 300). THE GATE DRAWS THE SAME: change them there too
CABIN_DOOR = (300.0, 620.0)         # the captain's door, clear (kit.stern_cabin(door=)): it was 244 x 450
HULL_DOOR = (300.0, 620.0)          # the barracks' (kit.upturned_hull(door=)): it was 244 x 442
TAFFRAIL = 300.0                    # the rail round the poop deck: it was 150, a person's knee
FORGE_LOW = 60.0                    # the hearth, the bellows and the anvil this much lower: the hearth's top 280, the anvil's 270
RUT = [(0, -2760), (30, -2100), (330, -1700), (1150, -1540), (1450, -1300), (1490, -200), (1470, 700), (1300, 1150), (1190, 1340)]
DR = PM.DRILL                                                           # the drill square (x0, n0, x1, n1)
TRACK = (DR[0] + 215.0, DR[1] + 215.0, DR[2] - 215.0, DR[3] - 215.0)     # the middle of the worn rectangle inside it
BARRACKS = PM.hull_at(0.0, PM.PORCH - 140.0)
ARR2 = PM.P.arrivals[2][0]
WAYS = [[(0, -2760), (0, -1430)], [(0, -1720), (-520, -1150), BARRACKS, PM.hull_at(0.0, 60.0)],
        [(-160, -1600), (-700, -1300), tuple(ARR2), PM.cabin_pt(PM.E_BASE + 40.0, PM.DOOR_V)],
        [(1110, 460), (1150, 1000), (1160, 1290)], [(280, 470), (340, 1100), (360, 2750), (330, 4000), (250, 5050)]]
HEARTH = (1300.0, 1640.0)                                               # east of the blockout's: clear of the east pole's pennant
TOWER = PM.TOWER


def _ij(x, n):
    H, W = DIST.shape
    return (np.clip(((np.asarray(n, float) - Z0) / CELL).astype(int), 0, H - 1),
            np.clip(((np.asarray(x, float) - X0) / CELL).astype(int), 0, W - 1))


def dist_at(x, n):
    i, j = _ij(x, n)
    return DIST[i, j]


def edge_at(x, n):
    i, j = _ij(x, n)
    return EDGE[i, j]


def edge_distance():
    """The distance into the walkable floor from its edge, on the plan's raster (the Cloister's chamfer)."""
    m = np.asarray(NPZ["mask"], bool)
    d = np.where(m, 1e6, 0.0).astype(np.float32)
    for _ in range(2):
        for ax in (0, 1):
            for sh in (1, -1):
                for k in range(1, 16):
                    d = np.minimum(d, np.roll(d, sh * k, axis=ax) + k * CELL)
    return d


def inside(x, n, poly):
    return PL._inside_poly(np.asarray(x, float), np.asarray(n, float), poly)


def far_of(x, n):
    """How far gone into the air a spot is, by its distance from the camera (the tower about 0.3, the Heights north of
    the spur 0.5 and more)."""
    d = np.hypot(np.asarray(x, float) - EYE[0], np.asarray(n, float) - EYE[1])
    return 0.85 * np.clip((d - 6500.0) / 11000.0, 0, 1) ** 0.9


def far_heights(x, n):
    """The Heights north of the spur (kit.cliff(far=)): four fifths the air's colour where the spur ends, more beyond."""
    d = np.hypot(np.asarray(x, float) - EYE[0], np.asarray(n, float) - EYE[1])
    return 0.8 + 0.12 * np.clip((d - 12000.0) / 16000.0, 0, 1)


def far_rock(x, n):
    """The shoulder's upper tiers and its shelves, which run on north past the spur's end: far_of beside the spur,
    far_heights beyond it."""
    return np.maximum(far_of(x, n), far_heights(x, n) * K.smooth((np.asarray(n, float) - 6300.0) / 1900.0))


def lip_x(n):
    pts = [p for p in LIP if -6000 < p[1] < 4600]
    return np.interp(n, [p[1] for p in pts], [p[0] for p in pts])


def ter_z(x, n):
    """The terrace's height at (x, n) inside the terraced stretch of the rim (200, 400, 600 going east)."""
    return TER_STEP * (np.clip(np.floor((np.asarray(x, float) - TER_X - 1e-3) / TER_W), 0, 2) + 1)


def ground_z(x, n):
    """The spur's top away from the camp: it rises a little toward the tip."""
    return 140.0 * float(np.clip((n - 2600.0) / 2600.0, 0, 1))


def rect_dist(X, N, r):
    dx = np.maximum.reduce([r[0] - X, np.zeros_like(X), X - r[2]])
    dn = np.maximum.reduce([r[1] - N, np.zeros_like(N), N - r[3]])
    ins = np.minimum.reduce([X - r[0], r[2] - X, N - r[1], r[3] - N])
    return np.where((dx == 0) & (dn == 0), ins, np.hypot(dx, dn))


def ground_patch(xs, ns):
    X, N = np.meshgrid(xs, ns)
    land = inside(X, N, LAND)
    keep = (land | (K.path_dist(X, N, LIP) < 45.0)) & ~(inside(X, N, PA) & (K.path_dist(X, N, SH_ALL) > 170.0))
    D = dist_at(X, N)
    on = D < 1.0
    ter = land & (X > TER_X) & (N > TER_S) & (N < TER_N)
    lev = np.where(ter, np.clip(np.floor((X - TER_X - 1e-3) / TER_W), 0, 2) + 1, 0).astype(int)
    camp = (X > -2500) & (X < 2360) & (N > -2800) & (N < 2000)
    wob = B.fbm(X / 260.0 + 3, N / 260.0, 3, 11) - 0.5
    Z = np.where(camp, 0.0, 30.0 * wob) + 140.0 * np.clip((N - 2600.0) / 2600.0, 0, 1)
    Z = np.where(lev > 0, TER_STEP * lev, Z)
    # where feet go: the worn rectangle the march has made, the walks; no broom arcs there
    n1 = B.fbm(X / 210.0, N / 210.0 + 7, 2, 23)
    # the march's line palest, with a ragged outer edge, and everything inside it worn smooth too: a ring round a
    # centre of broom-swept earth read as a mat laid on the square
    n2 = B.fbm(X / 120.0 + 11, N / 120.0, 3, 29) - 0.5
    track = np.clip(1 - (rect_dist(X, N, TRACK) - 60.0 - 50.0 * n2) / 100.0, 0, 1) * (0.68 + 0.34 * n1)
    tin = (X > TRACK[0]) & (X < TRACK[2]) & (N > TRACK[1]) & (N < TRACK[3])
    fill = tin * (0.5 + 0.3 * n1)
    ways = np.minimum.reduce([K.path_dist(X, N, w) for w in WAYS])
    way = np.clip(1 - (ways - 55.0) / 150.0, 0, 1) * (0.45 + 0.7 * n1)
    insq = ((X > DR[0]) & (X < DR[2]) & (N > DR[1]) & (N < DR[3])) * 0.16
    worn = np.clip(np.maximum.reduce([track, fill, 0.8 * way, insq]), 0, 1)
    edge = edge_at(X, N)
    dust = np.where(on, np.clip(1 - (edge - 15.0) / 120.0, 0, 1), 0.75 * np.clip(1 - D / 260.0, 0, 1))
    ha = (X - PM.HULL_X) * math.cos(math.radians(PM.HULL_YAW)) + (N - PM.HULL_N0) * math.sin(math.radians(PM.HULL_YAW))
    hl = -(X - PM.HULL_X) * math.sin(math.radians(PM.HULL_YAW)) + (N - PM.HULL_N0) * math.cos(math.radians(PM.HULL_YAW))
    porch = (np.abs(ha) < PM.HULL_BEAM) & (hl > -80) & (hl < HULL_STRIP * PM.HULL_LEN + 40)
    dark = np.where(lev > 0, 0.8, 0.0) + 0.3 * porch
    col = K.swept_colour(X, N, worn=worn, dust=dust, dark=dark)
    off = np.clip(D / 500.0, 0, 1) * (lev == 0)
    grit = B.fbm(X / 70.0 + 5, N / 70.0, 3, 17)
    col = K.lerp(col, hexc("#a9a193") * (0.88 + 0.24 * grit)[..., None], (0.5 * off)[..., None])
    swept = np.where(on, 1.0, np.clip(1 - D / 70.0, 0, 1)) * (1 - np.clip(worn * 1.5, 0, 1))
    V = np.stack([X, N, Z], -1).reshape(-1, 3)
    W_, Hn = len(xs), len(ns)
    idx = np.arange(W_ * Hn).reshape(Hn, W_)
    q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1)
    kq = keep[:-1, :-1] & keep[:-1, 1:] & keep[1:, 1:] & keep[1:, :-1]
    kq &= (lev[:-1, :-1] == lev[:-1, 1:]) & (lev[:-1, :-1] == lev[1:, 1:]) & (lev[:-1, :-1] == lev[1:, :-1])
    A.add_quads(mb("earth"), V, col.reshape(-1, 3), q[kq], uv=np.stack([swept.ravel(), far_of(X, N).ravel()], -1), smooth=True)


def build_ground():
    rng = np.random.default_rng(317110)
    ground_patch(np.arange(-2800.0, 2851.0, 25.0), np.arange(-2800.0, 2101.0, 25.0))
    ground_patch(np.arange(-3000.0, 2901.0, 50.0), np.arange(2100.0, 7151.0, 50.0))
    # the wheel ruts: from the gate, round the drill square (nobody carts across it), to the forge
    path = B.smooth_path(np.array(RUT, float), 8)
    for d in (-62.0, 62.0):
        p = K.offset_line(path, d)
        t = K.unit(np.gradient(p, axis=0))
        ac = np.stack([-t[:, 1], t[:, 0], np.zeros(len(p))], -1)
        K.ribbon(mb("earth"), np.stack([p[:, 0], p[:, 1], np.full(len(p), 1.4)], -1), 20.0, ac, K.lerp(hexc(K.EARTH[1]), hexc(K.EARTH_DARK), rng.uniform(0.55, 0.7)))
    # the drill square's edge: whitewashed pebbles set flush
    K.white_kerb(mb, rng, [(DR[0], DR[1]), (DR[2], DR[1]), (DR[2], DR[3]), (DR[0], DR[3]), (DR[0], DR[1])], spacing=86.0, size=(46.0, 28.0, 16.0),
                 sink=0.4)
    # whitewashed kerb stones: the yard's front (a gap at the way in, and one for Mothie's barrel), its east and west
    # sides, its back; low ones along the walk from the gate; up the tower path, evenly spaced
    K.white_kerb(mb, rng, [(WEST - 60, FRONT - 50), (EAST + 50, FRONT - 50)], keep=lambda x, n: abs(x) > 390 and abs(x - PM.MOTHIE[0]) > 95)
    K.white_kerb(mb, rng, [(EAST + 50, FRONT - 50), (EAST + 50, BACK + 30)], start=115.0)
    K.white_kerb(mb, rng, [(WEST - 55, FRONT - 50), (WEST - 55, PM.CAB_W_EDGE[1] - 40)], start=115.0)
    K.white_kerb(mb, rng, [(PM.FLANK_N[0] + 70, BACK + 55), (95, BACK + 55)])
    for sx in (-1, 1):
        K.white_kerb(mb, rng, [(sx * 300, FRONT - 50), (sx * 300, FRONT - 51)], spacing=5.0, start=0.0, size=(130.0, 100.0, 58.0))   # the gate stones
        K.white_kerb(mb, rng, [(sx * 168, FRONT + 20), (sx * 168, -1790)], size=(50.0, 34.0, 24.0), sink=0.35)
    for sx in (-1, 1):
        K.white_kerb(mb, rng, [(340 + sx * 250, BACK + 140), (358 + sx * 250, 2750), (330 + sx * 250, 4000), (255 + sx * 250, 4900)],
                     z=lambda x, n: ground_z(x, n), size=(84.0, 58.0, 52.0))


def build_far_heights():
    """The Heights' east face running on north of the spur, standing in the Mist: the same limestone, pale and cool with
    distance. Its beds are thicker than the near tiers' and level, with few joints and little relief (the camera looks
    ALONG this face: only its great beds show, as lines running to the vanishing point, and every wobble or facet is a
    dab across them); all of it is four fifths and more the air's colour (far_heights), its partings kept as faint lines
    (far_beds); it goes into the Mist over FAR_FADE of height, so from the camera it pales northward into it.
    WHAT IT WAS FIRST: a white bank with dark creases. That was not this face but the vapour put along its foot (see
    build_mist); behind it the face was the near tiers' rock at far_of's 0.5 to 0.85, a flat grey with no beds."""
    rng = np.random.default_rng(317113)
    step = 100.0
    st = K.strata(rng, A_TOP - MIST + 400.0, float(K._round_line(SH_FAR, step, 300.0)[1][-1]), band=(300.0, 760.0), joint=(2500.0, 7000.0),
                  unjointed=0.85, out=(-60.0, 80.0), joint_depth=70.0, joint_width=48.0, warp=10.0, pinch=18.0)
    K.cliff(mb, rng, SH_FAR, MIST - 400.0, A_TOP, side="right", batter=FAR_BAT, st=st, benches=(-1400.0, -2700.0), bench_w=(150.0, 420.0),
            relief=140.0, facets=(2500.0, 6000.0), corner=300.0, step=step, lichen=0.0, streaks=0.0,
            mist=K.mist_fade(MIST, over=FAR_FADE), pin_top=260.0, far=far_heights, far_beds=1.0)


def slabs(st, notch=24.0, cut=55.0, bevel=10.0, rough=9.0, foot=120.0):
    """SQUARE SLABS (the fourth polish pass, for the shoulder's three tiers; the Flag Stair's ``slabs()``, copied, not
    imported, with the parting ``notch`` in units as the Roost's and the Gate's). The village's bed profile leans each
    bed back, swells its undercut over its lower quarter and wears its top round: at the game's size the tiers read as
    stacked rounded rolls. This gives each bed a square face, a narrow dark parting ``notch`` high and ``cut`` deep at
    its foot, a small ``bevel`` at its top, less ``rough``. The same beds, joints and colours (nothing more is drawn from
    its stream), so the benches, the shelves and their plants stay where they were. The parting and the bevel come in
    over the face's lowest ``foot`` units: cut in at the second tier's foot, the face stood back off the first shelf's
    back edge and the sky showed through along it. ``slab 0`` gives the old beds back."""
    if ARGS["slab"] <= 0:
        return st
    base = type(st)

    class Slabs(base):
        def offset(self, X, H):
            X, H = np.broadcast_arrays(np.asarray(X, float), np.asarray(H, float))
            k, p = self.bed(X, H)
            fb = self.B.fbm
            th = self.beds[k + 1] - self.beds[k]
            o = self.out[k] - (cut * (1 - K.smooth(p * th / notch)) + bevel * K.smooth((p - 0.9) / 0.1)) * K.smooth(H / foot)
            jd, blk, dep = self._joints(X, H, k, p)
            o = o + blk - self.jd * dep * np.clip(1 - jd / self.jw, 0, 1) ** 1.5
            return o + rough * (fb(X / 110.0 + self.seed, H / 110.0, 4, 77) - 0.5) + 4.0 * (fb(X / 33.0, H / 33.0 + self.seed, 2, 5) - 0.5)
    st.__class__ = Slabs
    return st


def tier_strata(rng, line, foot, top, step, corner, **kw):
    """The bedding ``K.cliff`` would make for this tier from ``rng`` (its first draw), made here so it can be squared."""
    return slabs(K.strata(rng, top - foot, float(K._round_line(line, step, corner)[1][-1])), **kw)


def build_shoulder():
    """The Heights' shoulder: three tiers of bedded limestone stepping back (never steeper overall than the sun is
    high, so it throws no shadow across the cabin and the hull), each tier's top a bare shelf; and north of the spur the
    same face standing in the Mist, pale with distance."""
    rng = np.random.default_rng(317111)
    # (the fourth polish: each tier in square slabs, ``slabs()``; the bedding is made from the same stream at the same
    # point K.cliff would have made it, so ``slab 0`` is the picture before it)
    K.cliff(mb, rng, SH_A, -14.0, A_TOP, side="right", batter=A_BAT, benches=(230.0,), bench_w=(50.0, 130.0), relief=55.0,
            facets=(260.0, 700.0), corner=120.0, lichen=0.35, streaks=0.5, pin_top=110.0, far=far_of,
            st=tier_strata(rng, SH_A, -14.0, A_TOP, 18.0, 120.0, notch=22.0))
    # The Heights' face north of the spur is build_far_heights' (its own stream of random numbers). The first picture built
    # it here, from this stream: the same draws are taken and thrown away, so the two tiers and the shelves' plants below
    # are the ones that picture had
    K.cliff(lambda *_a: B.MB(), rng, SH_FAR, MIST - 400.0, A_TOP, side="right", batter=FAR_BAT, benches=(-1400.0, -2700.0), bench_w=(150.0, 420.0),
            relief=420.0, facets=(900.0, 2600.0), corner=300.0, step=60.0, lichen=0.0, streaks=0.3, mist=K.mist_fade(MIST), pin_top=260.0, far=far_of)
    build_far_heights()
    K.cliff(mb, rng, SH_B, A_TOP - 14.0, B_TOP, side="right", batter=B_BAT, benches=(720.0,), bench_w=(60.0, 170.0), relief=80.0,
            facets=(320.0, 900.0), corner=140.0, step=22.0, lichen=0.3, streaks=0.6, pin_top=140.0, far=far_rock,
            st=tier_strata(rng, SH_B, A_TOP - 14.0, B_TOP, 22.0, 140.0, notch=26.0))
    K.cliff(mb, rng, SH_C, B_TOP - 14.0, C_TOP, side="right", batter=C_BAT, benches=(1480.0, 1980.0), bench_w=(120.0, 300.0), relief=110.0,
            facets=(420.0, 1200.0), corner=220.0, step=30.0, lichen=0.25, streaks=0.6, far=far_rock,
            st=tier_strata(rng, SH_C, B_TOP - 14.0, C_TOP, 30.0, 220.0, notch=36.0))
    # the shelves: bare rock tops, a little uneven. First each shelf's lip, a strip from the face's top edge back (the
    # grids below are coarse and stop short of it in steps)
    def shelf_colour(X, N):
        m = B.fbm(X / 260.0 + 9, N / 260.0, 3, 5)[..., None]
        return K.lerp(hexc(K.LIME_BEDS[0]), hexc(K.LIME_BEDS[3]), m) * (0.92 + 0.16 * B.fbm(X / 60.0, N / 60.0 + 3, 2, 9))[..., None]
    for (line, step, corner, z, back) in ((SH_A, 18.0, 120.0, A_TOP, A_BAT * (A_TOP + 14.0)), (SH_FAR, 60.0, 300.0, A_TOP, A_BAT * (A_TOP + 14.0)),
                                          (SH_B, 22.0, 140.0, B_TOP, B_BAT * (B_TOP - A_TOP + 14.0))):
        P, _s = K._round_line(line, step, corner)
        T = np.gradient(P, axis=0)
        T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
        Nl = np.stack([-T[:, 1], T[:, 0]], -1)                       # to the left of the line: back from the face
        ds = np.array([back - 16.0, back + 80.0, back + (260.0 if step < 50 else 460.0)])
        X = P[:, None, 0] + Nl[:, None, 0] * ds[None, :]
        N = P[:, None, 1] + Nl[:, None, 1] * ds[None, :]
        fr = far_rock(X, N)
        K.quad_grid(mb("rock"), np.stack([X, N, np.full(X.shape, z + 2.0)], -1), shelf_colour(X, N), uv=np.stack([(fr > 0).astype(float), fr], -1))
    for (xs, ns) in ((np.arange(-5400.0, -1700.0, 50.0), np.arange(-3400.0, 8001.0, 50.0)),
                     (np.arange(-6600.0, -2400.0, 200.0), np.arange(8000.0, 50001.0, 200.0))):
        X, N = np.meshgrid(xs, ns)
        dA, dB, dC = (K.path_dist(X, N, ln) for ln in (SH_ALL, SH_B, SH_C))
        inA, inB, inC = (inside(X, N, pg) for pg in (PA, PB, PC))
        shA = inA & (dA > A_BAT * A_TOP - 14) & ~(inB & (dB > 120))
        shB = inB & (dB > B_BAT * (B_TOP - A_TOP) - 14) & ~(inC & (dC > 150))
        tier = np.where(shA, 1, np.where(shB, 2, 0))
        Z = np.where(tier == 1, A_TOP, B_TOP) + 18.0 * (B.fbm(X / 300.0, N / 300.0 + 2, 3, 7) - 0.5) * 2 * np.clip(np.minimum(dA, dB) / 200.0, 0.15, 1)
        col = shelf_colour(X, N)
        fr = far_rock(X, N)
        V = np.stack([X, N, Z], -1).reshape(-1, 3)
        W_, Hn = len(xs), len(ns)
        idx = np.arange(W_ * Hn).reshape(Hn, W_)
        q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1)
        kq = (tier[:-1, :-1] > 0) & (tier[:-1, :-1] == tier[:-1, 1:]) & (tier[:-1, :-1] == tier[1:, 1:]) & (tier[:-1, :-1] == tier[1:, :-1])
        A.add_quads(mb("rock"), V, col.reshape(-1, 3), q[kq], uv=np.stack([(fr > 0).astype(float).ravel(), fr.ravel()], -1), smooth=True)
    # fallen blocks at the first tier's foot and on the shelves; tufts and thistles in the cracks; no pines
    feet = [(-2420, -1900), (-2700, -1150), (-2560, -600), (-2150, -330), (-1900, 150), (-1880, 900), (-1900, 1700), (-1960, 2700)]
    K.rubble(mb, rng, [(x + rng.uniform(-30, 60), n, 0.0) for x, n in feet], size=(40.0, 95.0))
    sh_pts = []
    for _ in range(260):
        x, n = rng.uniform(-4400, -1950), rng.uniform(-1500, 6500)
        dA, dB = float(K.path_dist(x, n, SH_ALL)), float(K.path_dist(x, n, SH_B))
        if inside(x, n, PA) and not inside(x, n, PB) and dA > 90 and dB > 60:
            sh_pts.append((x, n, A_TOP + 4))
        elif inside(x, n, PB) and not inside(x, n, PC) and dB > 110 and float(K.path_dist(x, n, SH_C)) > 80:
            sh_pts.append((x, n, B_TOP + 4))
    sh_pts = np.array(sh_pts)
    k = len(sh_pts)
    K.tufts(mb, rng, sh_pts[: k // 2], size=(45.0, 95.0))
    K.thistles(mb, rng, sh_pts[k // 2: k // 2 + k // 5], size=(150.0, 250.0))
    K.rubble(mb, rng, sh_pts[k // 2 + k // 5: k // 2 + k // 5 + 22], size=(34.0, 80.0))
    K.cushions(mb, rng, sh_pts[k // 2 + k // 5 + 22:], size=(16.0, 36.0))


def build_lip():
    """The drop below the spur's lip, and the east rim's own rock where the terraces end."""
    rng = np.random.default_rng(317112)
    line = [p for p in LIP if p[1] > -3500] if LIP[0][1] > -3500 else [(2350.0, -3400.0)] + [p for p in LIP if p[1] > -3400]

    def top(x, n):
        return np.where((n > TER_S) & (n < TER_N) & (x > 2000), ter_z(x - 30.0, n), 0.0) + 140.0 * np.clip((n - 2600.0) / 2600.0, 0, 1) - 2.0
    K.cliff(mb, rng, line, MIST - 400.0, top, side="right", hang=True, batter=0.12, benches=(-500.0, -1300.0, -2300.0), bench_w=(80.0, 260.0),
            relief=90.0, facets=(400.0, 1100.0), corner=120.0, step=40.0, shade=(-40.0, -900.0, 0.5), mist=K.mist_fade(MIST), lichen=0.2,
            streaks=0.4, far=far_of)
    # the rim's rock at the terraces' south end, facing the camera: the second and third steps are cut into it
    x1 = float(lip_x(TER_S)) + 30.0
    K.cliff(mb, rng, [(TER_X + TER_W, TER_S), (x1, TER_S)], -14.0, 2 * TER_STEP + 4.0,
            side="right", batter=0.05, relief=30.0, facets=(160.0, 380.0), corner=20.0, lichen=0.4, streaks=0.4, pin_top=90.0,
            st=K.strata(rng, 640.0, 600.0, out=(-22.0, 28.0), band=(90.0, 200.0)))


def build_terraces():
    """Three steps up the east rim behind dry-stone walls laid level: the one lush green on this side of the cliff."""
    rng = np.random.default_rng(317113)
    for k in range(3):
        lev = TER_STEP * (k + 1)
        x0 = TER_X + k * TER_W
        K.dry_wall(mb, rng, [(x0 + 38, TER_S if k < 2 else -1230.0), (x0 + 38, TER_N)], lev - TER_STEP, lev + 24.0, thick=76.0)
    K.dry_wall(mb, rng, [(TER_X, TER_S + 38), (TER_X + TER_W + 40, TER_S + 38)], 0.0, TER_STEP + 24.0, thick=76.0)
    # steps up from the strip onto the first terrace, at its south end; their nosings dabbed white
    for k in range(4):
        c = (TER_X - 188 + k * 70, TER_S + 200, 25.0 * (k + 1))
        K.stones(mb("dressed"), [c], (76, 170, 50.0 * (k + 1)), 0.0, pick(rng, K.DRY_STONE, 1, 0.05), rng, chip=0.04)
        K.whitewash_dab(mb, rng, (c[0] - 28, c[1], 50.0 * (k + 1) + 1), UP, 40.0)
    green = ["#7d9168", "#869a70", "#74885f", "#8fa27a"]
    cab = ["#8aa58a", "#7f9c84", "#94ad90"]
    for k in range(3):
        lev = TER_STEP * (k + 1)
        x0 = TER_X + k * TER_W
        for cn in ((-450.0, 350.0) if k < 2 else ()):                # low cross walls: the plots
            K.dry_wall(mb, rng, [(x0 + 90, cn), (x0 + TER_W - 6, cn)], lev, lev + 84.0, thick=56.0, course=40.0, cap=18.0)
        for b, bx in enumerate((x0 + 128, x0 + 218) if k < 2 else (x0 + 118,)):
            for j, (m0, m1) in enumerate(((TER_S + 100 if k < 2 else -980.0, -510.0), (-390.0, 290.0), (410.0, TER_N - 50))):
                A.box(mb("clay"), (bx, (m0 + m1) / 2, lev + 6), (74, m1 - m0, 18), hexc("#5b4d42"))
                kind = (k + b + j) % 3
                ns = np.arange(m0 + 40, m1 - 30, 78.0 if kind == 0 else 62.0)
                if kind == 0:                                        # cabbages
                    P = np.stack([bx + rng.uniform(-8, 8, len(ns)), ns, np.full(len(ns), lev + 34.0)], -1)
                    B.blobs(mb("leaf"), P, (36, 36, 26), pick(rng, cab, len(ns), 0.08), rng, lump=0.22, rings=5, segs=8)
                    B.blobs(mb("leaf"), P + UP * 14, (22, 22, 20), pick(rng, cab, len(ns), 0.06) * 1.15, rng, lump=0.15, rings=4, segs=7)
                    if k == 0 and j == 1:                            # this bed is netted against the birds: hoops and a net
                        for n in ns[::2]:
                            th = np.linspace(0, math.pi, 7)
                            B.tube(mb("wood"), np.stack([bx + np.cos(th) * 52, np.full(7, n), lev + 4 + np.sin(th) * 84], -1), 3.2, pick(rng, K.SPAR, 1, 0.05)[0], sides=4, cap=False)
                        for a in np.linspace(0.12, math.pi - 0.12, 6):
                            B.tube(mb("cloth"), [(bx + math.cos(a) * 52, m0 + 30, lev + 4 + math.sin(a) * 84), (bx + math.cos(a) * 52, m1 - 30, lev + 4 + math.sin(a) * 84)],
                                   1.6, hexc("#d8d6cc"), sides=3, cap=False)
                elif kind == 1:                                      # beans on stakes: crossed pairs and a ridge pole, the
                    # leaves climbing each stake in loose clumps with gaps, so the stakes show (one long blob per stake
                    # read as a row of little cypresses)
                    for n in ns:
                        for sg in (1.0, -1.0):
                            s0 = np.array([bx + sg * 34, n + rng.uniform(-6, 6), lev + 8])
                            s1 = np.array([bx - sg * 16 + rng.uniform(-5, 5), n + rng.uniform(-6, 6), lev + 312 + rng.uniform(-14, 14)])
                            B.tube(mb("wood"), [s0, s1], 3.6, pick(rng, K.SPAR, 1, 0.06)[0], sides=4, rng=rng)
                            ts = np.sort(rng.uniform(0.12, 0.86, 4))[rng.uniform(0, 1, 4) > 0.22]
                            if len(ts):
                                P = s0[None, :] + (s1 - s0)[None, :] * ts[:, None] + np.stack([rng.uniform(-9, 9, len(ts)), rng.uniform(-12, 12, len(ts)), np.zeros(len(ts))], -1)
                                B.blobs(mb("leaf"), P, (19, 19, 24), pick(rng, green, len(ts), 0.12), rng, lump=0.4, rings=5, segs=7)
                    B.tube(mb("wood"), [(bx, ns[0] - 30, lev + 276), (bx, ns[-1] + 30, lev + 276)], 3.4, pick(rng, K.SPAR, 1, 0.06)[0], sides=4, rng=rng)
                else:                                                # leeks
                    P = np.stack([bx + rng.uniform(-14, 14, len(ns) * 2), np.repeat(ns, 2) + rng.uniform(-10, 10, len(ns) * 2), np.full(len(ns) * 2, lev + 14.0)], -1)
                    K.tufts(mb, rng, P, size=(80.0, 130.0), blades=6, colours=["#7f9a70", "#8aa57a", "#74906a"])
    # reed hurdles on the crest
    crest = [(float(lip_x(n)) - 70.0, n) for n in (-1280.0, -700.0, -100.0, 500.0, 1060.0)]
    for a, b in zip(crest[:-1], crest[1:]):
        K.windbreak(mb, rng, a, b, ter_z, height=330.0)


def build_hull():
    rng = np.random.default_rng(317114)
    H = K.upturned_hull(mb, rng, (PM.HULL_X, PM.HULL_N0), yaw=PM.HULL_YAW, length=PM.HULL_LEN, beam=PM.HULL_BEAM, height=PM.HULL_H, strip=HULL_STRIP, light=HULL_LIGHT, stripe_row=2, door=HULL_DOOR)
    Rm = A.rot("Z", H.yaw)
    wood = mb("wood")
    bh = H.bulkhead
    # under the ribs: duckboards to the door, boots in a row along the bulkhead, a broom, a water barrel, a lantern
    if bh > 250:
        ks = np.arange(60.0, bh - 40, 72.0)
        B.planks(wood, np.array([H.at(-150, s, 6) for s in ks]), H.ex, H.ey, 300.0, 54.0, 14.0, pick(rng, K.SILVER + K.SHIP_TIMBER, len(ks), 0.07), rng=rng)
        boots = [H.at(x + dx, bh - 60, 46) for x in list(np.arange(-420, -170, 62.0)) + list(np.arange(230, 400, 62.0)) for dx in (-17, 17)]
        K.stones(mb("clay"), boots, (28, 78, 92), H.yaw, hexc("#3a302a"), rng, chip=0.08, top=1.0)
        B.tube(wood, [H.at(-410, bh - 90, 0), H.at(-396, bh - 34, 540)], 7.0, pick(rng, K.SPAR, 1, 0.05)[0], sides=5, rng=rng)
        B.blobs(mb("rope"), [H.at(-412, bh - 96, 36)], (50, 30, 44), hexc("#a89468"), rng, lump=0.25)
        A.barrel(B, mb, rng, H.at(330, bh - 120, 0), r=70.0, h=170.0, colours=K.SHIP_TIMBER + K.SILVER)
        rib_top = H.surf(190.0 / H.length, 0.62, -80.0)[0]
        K.iron_lantern(mb, rng, rib_top - UP * 250, hang=rib_top)
    # the first frame's feet dabbed white: a post they must find in the dark
    for q in (0.0, 1.0):
        for hq in (0.03, 0.06, 0.09):
            p, nn = H.surf(0.0, abs(q - hq), 0.0)
            K.whitewash_dab(mb, rng, p - H.ey * 26, -H.ey, 44.0)
    # the duty roster on a board at the ribs' foot (low, so the ribs show over it): ruled lines, names in chalk, one line
    # scraped back to bare wood
    ra, rl = 300.0, -60.0
    for sx in (-150, 150):
        K.timber(wood, [H.at(ra + sx, rl, -20), H.at(ra + sx, rl, 520)], 26.0, 26.0, pick(rng, K.SHIP_TIMBER, 1, 0.05)[0], up=H.ey, rng=rng)
    A.box(wood, H.at(ra, rl, 372), (300, 22, 250), hexc("#3f3a35"), R=Rm)
    A.box(wood, H.at(ra, rl, 506), (330, 34, 20), pick(rng, K.SHIP_TIMBER, 1, 0.05)[0], R=Rm)
    chalk = hexc("#d9d6cc")
    cl = mb("cloth")
    for r in range(7):
        z = 468.0 - r * 32.0
        o = H.at(ra, rl - 12.5, z)
        if r == 3:                                                   # the name scraped off: bare wood
            cl.add([o - H.ex * 136 - UP * 11, o + H.ex * 50 - UP * 11, o + H.ex * 50 + UP * 11, o - H.ex * 136 + UP * 11], hexc("#b6a688"), quads=[(0, 1, 2, 3)])
            continue
        cl.add([o - H.ex * 140 - UP * 15, o + H.ex * 140 - UP * 15, o + H.ex * 140 - UP * 13.4, o - H.ex * 140 - UP * 13.4], chalk * 0.55, quads=[(0, 1, 2, 3)])
        x = -134.0
        for wlen in (rng.uniform(60, 120), rng.uniform(24, 56), rng.uniform(30, 60)):
            cl.add([o + H.ex * x - UP * 7, o + H.ex * (x + wlen) - UP * 7, o + H.ex * (x + wlen) + UP * 7, o + H.ex * x + UP * 7], chalk * rng.uniform(0.8, 1.0), quads=[(0, 1, 2, 3)])
            x += wlen + rng.uniform(18, 32)
    # Sir Konrad's corner: a bench against the hull's east side, a polish tin and rags, an old cuirass on a stand with a
    # bare square where a crest was unscrewed
    bx = H.half_beam(0.14) + 78.0
    B.planks(wood, [H.at(bx - 26, 250, 172), H.at(bx + 26, 250, 172)], H.ey, H.ex, 300.0, 48.0, 16.0, pick(rng, K.SILVER, 2, 0.05), rng=rng)
    for dl in (20, 280):
        A.box(wood, H.at(bx, 250 + dl, 84), (86, 26, 166), pick(rng, K.RIB, 1, 0.05)[0], R=Rm)
    B.lathe(mb("metal"), [(20, 0), (22, 30), (20, 34)], tuple(H.at(bx, 330, 180)), hexc("#7a7d82"), segs=10, close_top=True)
    B.blobs(mb("cloth"), [H.at(bx + 6, 440, 188), H.at(bx - 14, 480, 186)], (34, 24, 7), pick(rng, K.UNDYED, 2, 0.05), rng, lump=0.25)
    sp = H.at(bx + 14, 640, 0)
    B.tube(wood, [sp - UP * 20, sp + UP * 520], 13.0, pick(rng, K.RIB, 1, 0.05)[0], sides=6, rng=rng)
    K.timber(wood, [sp + UP * 430 - H.ey * 120, sp + UP * 430 + H.ey * 120], 24.0, 24.0, pick(rng, K.RIB, 1, 0.05)[0], rng=rng)
    # the cuirass: a breastplate's shape (the skirt flared, the waist in, the chest out, the neck narrow), not a barrel's;
    # the bare square where the crest was faces the camera (it faced east, edge-on to this camera, and never showed)
    B.lathe(mb("metal"), [(42, 0), (34, 24), (40, 60), (52, 104), (48, 128), (28, 146)], tuple(sp + UP * 268), hexc("#767b82"), segs=12, close_top=True)
    B.tube(mb("metal"), [sp + UP * 266 + H.ex * 2, sp + UP * 296], 44.0, hexc("#5f6368"), sides=12)        # the fauld's band, darker
    B.blobs(mb("metal"), [sp + UP * 400 + H.ey * sy for sy in (-62, 62)], (26, 30, 20), hexc("#7d8188"), rng, lump=0.05, rings=5, segs=8)
    to_eye = np.array([EYE[0] - sp[0], EYE[1] - sp[1], 0.0])
    to_eye /= np.linalg.norm(to_eye)
    tang = np.cross(UP, to_eye)
    sq = sp + UP * 368 + to_eye * 54.0
    mb("metal").add([sq + tang * su + UP * sz for su, sz in ((-27, -24), (27, -24), (27, 24), (-27, 24))], hexc("#d6d8da"), quads=[(0, 1, 2, 3)])
    for d in STACKS:
        K.plank_stack(mb, rng, (d[0], d[1], 0.0), yaw=d[2], count=d[3])
    return H


def build_cabin():
    rng = np.random.default_rng(317115)
    C = K.stern_cabin(mb, rng, PM.CABIN, yaw=PM.CABIN_YAW, roll=PM.CABIN_ROLL, width=PM.CABIN_W, depth=PM.CABIN_D, door_v=PM.DOOR_V, door=CABIN_DOOR, rail=TAFFRAIL)
    # rubble banked against its sunk west side
    for k in range(8):
        p = C["p"](-PM.CABIN_W / 2 - 70, -PM.CABIN_D / 2 + 40 + k * 90, 150)
        K.rubble(mb, rng, [(p[0], p[1], 0.0)], size=(60.0, 110.0))
    return C


def build_forge():
    """kit.forge_shed: a lean-to of ribs and re-set planks, a stone hearth and chimney, the fire: the one lamp in the room."""
    rng = np.random.default_rng(317116)
    at = K.forge_shed(mb, rng, PM.FORGE, hearth=HEARTH, lit=LAMPS, low=FORGE_LOW, snug=True)
    if LAMPS:
        S.point("ForgeFire", tuple(at), colour=(1.0, 0.45, 0.16), power=FIRE)
    return at


def build_east():
    """Past the east kerb: the washing lines, the sword-dummies, the rack where the spear dummies are put away."""
    rng = np.random.default_rng(317117)
    wood = mb("wood")
    # three tarred lines ACROSS the view (cloth on a line that runs toward the camera is seen edge-on), each turned a
    # little so the cloth faces the sun as well; posts with a crosshead, their feet whitewashed
    for (n, x1, kinds) in ((-2220.0, 2310.0, ("tabard", "tabard", "shirt", "tabard")), (-1870.0, 2320.0, ("tabard", "shirt", "tabard", "tabard")),
                           (-1520.0, 2330.0, ("tabard", "tabard", "tabard", "shirt"))):
        for (x, nn) in ((1752.0, n), (x1, n - 270.0)):
            B.tube(wood, [(x, nn, -20), (x, nn, 640)], [15, 11], pick(rng, K.SPAR, 1, 0.05)[0], sides=6, rng=rng)
            K.timber(wood, [(x - 40, nn + 18, 622), (x + 40, nn - 18, 622)], 16.0, 16.0, pick(rng, K.SPAR, 1, 0.05)[0], rng=rng)
            K.whitewash_band(mb, rng, (x, nn, 0.0), 14.0, 120.0)
        # (the scale pass: a soldier's tabard is 160 across and 260 long; four to a line, they were 120 across, a child's.
        # The old ones still draw their numbers, so the dummies and the rack keep their stream)
        K.uniform_line(lambda *_a: B.MB(), rng, (1752.0, n, 606.0), (x1, n - 270.0, 606.0), gap=34.0, first=0, kinds=kinds, width=(120.0, 112.0))
        K.uniform_line(mb, np.random.default_rng(int(3171170 - n)), (1752.0, n, 606.0), (x1, n - 270.0, 606.0), gap=30.0, first=0, kinds=kinds, width=(160.0, 150.0))
    K.basket(mb, rng, (1960.0, -1700.0, 0.0), h=84.0, r=70.0, full=hexc("#d6ccba"))
    # three straw sword-dummies along the kerb: used, hacked, lopsided
    for k, n in enumerate((-760.0, -500.0, -240.0)):
        x = 1832.0
        lx, ln = rng.uniform(-28, 34), rng.uniform(-22, 22)
        top = np.array([x + lx, n + ln, 500.0 + rng.uniform(-20, 20)])
        B.tube(wood, [(x, n, -20), tuple(top)], 17.0, pick(rng, K.RIB, 1, 0.05)[0], sides=6, rng=rng)
        for a in (0.0, math.pi / 2):
            K.timber(wood, [(x - 80 * math.cos(a), n - 80 * math.sin(a), 12), (x + 80 * math.cos(a), n + 80 * math.sin(a), 12)], 26.0, 24.0, pick(rng, K.RIB, 1, 0.05)[0], rng=rng)
        body = np.array([x, n, 0.0]) + (top - np.array([x, n, 0.0])) * 0.62
        drop = rng.uniform(-40, 40)
        B.tube(wood, [body + (0, -130, 30 + drop), body + (0, 130, 30 - drop)], 13.0, pick(rng, K.RIB, 1, 0.05)[0], sides=5, rng=rng)
        straw = pick(rng, ["#b4a074", "#aa966a", "#bcaa80"], 1, 0.06)[0]   # straw, not khaki (the first, #a89c7e..., graded olive)
        B.blobs(mb("rope"), [body - (0, 0, 40)], (60, 74, 150), straw * 0.9, rng, lump=0.22, rings=7, segs=9)
        B.blobs(mb("rope"), [top - (0, 0, 16)], (46, 46, 54), straw, rng, lump=0.25, rings=5, segs=8)
        for zz in (-70.0, 20.0):                                     # tarred lashings
            B.tube(mb("rope"), [body + (0, 0, zz - 6), body + (0, 0, zz + 6)], 68.0, hexc(K.TAR[0]), sides=9, cap=False)
        K.tufts(mb, rng, [body + (-66, rng.uniform(-40, 40), -40), body + (-60, rng.uniform(-50, 50), 40)], size=(50.0, 80.0), blades=7, colours=["#b4a074", "#bcaa80"],
                wind=(-1, 0, -0.6))                                 # straw hanging out of the cuts
    # the rack: an A-frame, the spear dummies leaning in it under a lashed tarpaulin, their long ears just showing
    rkx, rk0, rk1 = 1872.0, 130.0, 490.0
    for n in (rk0, rk1):
        for sx in (-1, 1):
            K.timber(wood, [(rkx + sx * 96, n, -10), (rkx, n, 560)], 28.0, 28.0, pick(rng, K.RIB, 1, 0.05)[0], up=(0, 1, 0), rng=rng)
    K.timber(wood, [(rkx, rk0 - 40, 566), (rkx, rk1 + 40, 566)], 30.0, 30.0, pick(rng, K.RIB, 1, 0.05)[0], rng=rng)
    tarp = pick(rng, ["#7c806c", "#727664", "#868a74"], 1, 0.04)[0]
    aa = np.linspace(-1, 1, 11)
    nn_ = np.linspace(rk0 - 70, rk1 + 70, 9)
    AA, NN = np.meshgrid(aa, nn_, indexing="ij")
    V = np.stack([rkx + AA * 168, NN, 606 - 330 * np.abs(AA) ** 1.5 + 16 * np.sin(NN / 46.0) * (1 - np.abs(AA))], -1)
    K.quad_grid(mb("cloth"), V, tarp * (0.9 + 0.14 * B.fbm(AA * 3 + 2, NN / 90.0, 2, 3))[..., None])
    for n in (rk0 + 20, (rk0 + rk1) / 2, rk1 - 20):                  # the lashings over it
        B.tube(mb("rope"), np.stack([rkx + aa * 172, np.full(11, n), 612 - 330 * np.abs(aa) ** 1.5], -1), 4.5, hexc(K.TAR[0]), sides=4, cap=False)
    ear = pick(rng, ["#8f8266", "#857859"], 1, 0.05)[0]
    for n in np.linspace(rk0 + 60, rk1 - 60, 4):
        for s in (-1, 1):
            B.tube(mb("rope"), [(rkx - 20, n + s * 26, 600), (rkx - 26, n + s * 44, 700), (rkx - 30, n + s * 56, 790)], [20, 15, 4], ear, sides=5)
        B.tube(wood, [(rkx - 120, n + 6, 30), (rkx + 30, n + 6, 720)], 6.0, pick(rng, K.SPAR, 1, 0.05)[0], sides=4, rng=rng)       # a spear shaft, its head wrapped
        B.blobs(mb("cloth"), [(rkx + 36, n + 6, 750)], (14, 14, 40), pick(rng, K.UNDYED, 1, 0.05)[0] * 0.85, rng, lump=0.1)


def build_mothie():
    """Mothie's place (front piece 10): a barrel with a letter slot, a little striped awning, a moogle's pennant on a stick."""
    # (the scale pass: a moogle is about 300 tall here and the awning hung at 206 to 262, over his nose. Its hem's points
    # are 318 up now, its back 420, its posts wider apart; the barrel is his counter, 170)
    rng = np.random.default_rng(317118)
    p = PIECE["mothie"]
    x, n = PM.MOTHIE
    A.barrel(B, mb, rng, (x, n, 0.0), r=70.0, h=170.0, piece=p, colours=K.SHIP_TIMBER + K.SILVER)
    B.lathe(mb("wood", p), [(62, 0), (62, 10)], (x, n, 160.0), hexc("#a98d6a"), segs=14, close_top=True)      # its head, his counter: seen from above now
    mb("dark", p).add([(x - 38, n - 70, 108), (x + 38, n - 70, 108), (x + 38, n - 68, 122), (x - 38, n - 68, 122)], hexc("#141210"), quads=[(0, 1, 2, 3)])   # the slot
    mb("bronze", p).add([(x - 45, n - 69.5, 101), (x + 45, n - 69.5, 101), (x + 45, n - 69.5, 129), (x - 45, n - 69.5, 129)], hexc(K.PAL["brass"]), quads=[(0, 1, 2, 3)])
    for sx in (-1, 1):
        B.tube(mb("wood", p), [(x + sx * 116, n + 38, -10), (x + sx * 118, n + 38, 422)], 9.0, pick(rng, K.SPAR, 1, 0.05)[0], sides=6, rng=rng)
        B.tube(mb("wood", p), [(x + sx * 117, n + 38, 300), (x + sx * 117, n - 84, 348)], 5.0, pick(rng, K.SPAR, 1, 0.05)[0], sides=5, rng=rng)      # the stay that holds its front up
    cols = (hexc("#3f6f9a"), hexc("#e6dfd0"))
    for i in range(6):                                               # the awning: blue and undyed stripes, sloping to the front
        u0, u1 = -128 + i * 256 / 6, -128 + (i + 1) * 256 / 6
        mb("cloth", p).add([(x + u0, n + 44, 420), (x + u1, n + 44, 420), (x + u1, n - 88, 352), (x + u0, n - 88, 352)], cols[i % 2] * rng.uniform(0.95, 1.05), quads=[(0, 1, 2, 3)])
        mb("cloth", p).add([(x + u0, n - 88, 352), (x + u1, n - 88, 352), ((x + u0 + x + u1) / 2, n - 90, 318)], cols[i % 2] * 0.92, tris=[(0, 1, 2)])
    B.tube(mb("wood", p), [(x + 134, n + 34, 0), (x + 144, n + 34, 520)], 5.5, pick(rng, K.SPAR, 1, 0.05)[0], sides=5, rng=rng)
    s = np.linspace(0, 1, 6)
    ctr = np.array([x + 144, n + 34, 492.0]) + K.WIND * (140 * s)[:, None] - UP * (22 * s ** 1.5)[:, None]
    K.quad_grid(mb("cloth", p), np.stack([ctr - UP * (28 * (1 - s))[:, None], ctr + UP * (28 * (1 - s))[:, None]], 1), hexc("#e8d88e"))   # pale yellow: a moogle's, not the army's (saffron in this shade graded to a red-brown)


def red_cloth():
    """The palette's fresh red for cloth that GLOWS ('pane'), the Gate's and the Roost's recipe: mixed ``grey`` toward its
    own grey, times ``red``. Lit, as the kit's 'cloth', the pennants streamed edge-on to the sun and the warm grade took
    them to the gamut's edge at a dark crimson (median #550004 in the plate, #560107 in the walk's frames)."""
    c = hexc(K.ALX_RED)
    return K.lerp(c, np.full(3, float(c @ np.array([0.2126, 0.7152, 0.0722]))), ARGS["grey"]) * ARGS["red"]


def build_north():
    """The way north: the two signal poles with the room's only fresh red, the stores, the tower on the spur's tip."""
    rng = np.random.default_rng(317119)
    glow = ARGS["red"] > 0
    pmb = (lambda mat, piece=0: mb("pane" if mat == "cloth" else mat, piece)) if glow else mb
    if ARGS["flags"] <= 0:              # the plate flags.py patches from: the poles and ropes without their cloth, all else the same
        bare, pmb = pmb, lambda mat, piece=0: B.MB() if mat == "cloth" else bare(mat, piece)
    for px in (PM.PATH[0][0] - PM.PATH_HW - 80.0, PM.PATH[0][0] + PM.PATH_HW + 80.0):
        K.signal_pennant(pmb, rng, (px, BACK + 150.0, 0.0), height=1350.0, length=500.0, colour=red_cloth() if glow else None)
    # stores past the floor's back-left corner, squared up: crates, a water butt, sacks
    for (x, n, s_, z) in ((-190.0, 1470.0, 150, 0), (-40.0, 1480.0, 140, 0), (-190.0, 1630.0, 150, 0), (-180.0, 1480.0, 120, 150)):
        A.crate(B, mb, rng, (x, n, z), float(s_), yaw=0.0, colours=K.SHIP_TIMBER + K.SILVER)
    A.barrel(B, mb, rng, (-30.0, 1650.0, 0.0), r=78.0, h=170.0, colours=K.SHIP_TIMBER + K.SILVER)
    B.blobs(mb("cloth"), [(-200.0, 1790.0, 50.0), (-90.0, 1800.0, 50.0), (-146.0, 1796.0, 128.0)], (74, 56, 52), pick(rng, ["#b8aa88", "#ad9f7e"], 3, 0.05), rng, lump=0.14)
    tz = ground_z(*TOWER)
    K.signal_tower(mb, rng, (TOWER[0], TOWER[1], tz), front=(-1.0, 0.0), far=0.3)
    K.white_kerb(mb, rng, [(TOWER[0] - 600, TOWER[1] - 560), (TOWER[0] + 560, TOWER[1] - 560), (TOWER[0] + 560, TOWER[1] + 560)], z=tz, size=(84.0, 58.0, 52.0))


def build_plants(H):
    """Bare rock, tufts, thistles thick along the yard's edges (none on the floor, none south of its front edge), no pines."""
    rng = np.random.default_rng(317120)

    def clear(x, n, d=70.0):
        if float(dist_at(x, n)) < d:
            return False
        ha = (x - PM.HULL_X) * H.ex[0] + (n - PM.HULL_N0) * H.ex[1]
        hl = (x - PM.HULL_X) * H.ey[0] + (n - PM.HULL_N0) * H.ey[1]
        if abs(ha) < PM.HULL_BEAM + 110 and -160 < hl < PM.HULL_LEN + 140:
            return False
        fx0, fz0, fx1, fz1 = PM.FORGE
        if fx0 - 80 < x < fx1 + 60 and fz0 - 40 < n < fz1 + 60:
            return False
        c = np.array([x - PM.CABIN[0], n - PM.CABIN[1]])
        if abs(c[0]) < PM.CABIN_W / 2 + 120 and abs(c[1]) < PM.CABIN_D / 2 + 120:
            return False
        if abs(x - 350.0) < 300 and n > BACK:                        # the tower path and its kerbs
            return False
        return bool(inside(x, n, LAND)) and not bool(inside(x, n, PA))
    boxes = [((-2330, -2380, -2125, -1450), 9, 8), ((-2560, -640, -1650, -230), 12, 8), ((-1850, -200, -1560, 1900), 14, 10),
             ((-420, 1830, 70, 3000), 12, 12), ((640, 1950, 2400, 3300), 18, 18), ((2330, -2380, 2440, -1450), 6, 6),
             ((1715, 560, 1930, 1300), 8, 6), ((1715, -1330, 1790, -880), 4, 3), ((-1700, 2700, 1900, 6400), 26, 50),
             ((1700, 1340, 2600, 1950), 10, 8), ((-2300, 2600, -400, 4400), 16, 20)]
    th, tf = [], []
    for (x0, n0, x1, n1), kt, kf in boxes:
        for lst, k in ((th, kt), (tf, kf)):
            for _ in range(k * 4):
                if k <= 0:
                    break
                x, n = rng.uniform(x0, x1), rng.uniform(n0, n1)
                if clear(x, n) and x < float(lip_x(n)) - 40:
                    z = TER_STEP * 0 + (ground_z(x, n) if n > 2000 else 0.0)
                    lst.append((x, n, z))
                    k -= 1
    K.thistles(mb, rng, th, size=(140.0, 250.0))
    K.tufts(mb, rng, tf, size=(40.0, 90.0))
    K.rubble(mb, rng, [(x, n, z) for x, n, z in th[::9]], size=(24.0, 60.0))


PAVE_TURN = 18.0                    # the joints' run, degrees north of east (kit.limestone_floor's ``turn``)


def build_pavement(H):
    """THE SPUR'S TOP BEHIND THE CAMP (the stronger pass): the bed it stands on breaking through the thin soil in patches,
    low flat-topped slabs (clints) split along two sets of joints, the main set ``PAVE_TURN`` off east-west, with soil
    and the thistles between them. At the game's size that ground was a flat beige field with thistles spaced over it
    like a planted crop, from every frame that looks north. Off the camp only (the floor, the hull, the cabin, the forge,
    the stores, the tower path and the tower's own kerbed square are kept clear), past the shoulder's foot and short of
    the lip. Its own stream of random numbers: nothing else moves. ``pave 0`` leaves it out."""
    if ARGS["pave"] <= 0:
        return
    rng = np.random.default_rng(317122)
    th = math.radians(PAVE_TURN)
    ex, en = np.array([math.cos(th), math.sin(th)]), np.array([-math.sin(th), math.cos(th)])

    def clear(x, n):
        if float(dist_at(x, n)) < 160.0:
            return False
        ha = (x - PM.HULL_X) * H.ex[0] + (n - PM.HULL_N0) * H.ex[1]
        hl = (x - PM.HULL_X) * H.ey[0] + (n - PM.HULL_N0) * H.ey[1]
        if abs(ha) < PM.HULL_BEAM + 200 and -260 < hl < PM.HULL_LEN + 260:
            return False
        fx0, fz0, fx1, fz1 = PM.FORGE
        if fx0 - 200 < x < fx1 + 160 and fz0 - 80 < n < fz1 + 180:
            return False
        if -330 < x < 140 and 1350 < n < 1950:                      # the stores
            return False
        if abs(x - 350.0) < 400 and n > BACK:                       # the tower path and its kerbs
            return False
        if abs(x - TOWER[0]) < 760 and abs(n - TOWER[1]) < 760:      # the tower's kerbed square
            return False
        if x > float(lip_x(n)) - 160 or n > 6300:                   # short of the lip
            return False
        return bool(inside(x, n, LAND)) and not bool(inside(x, n, PA)) and float(K.path_dist(x, n, SH_ALL)) > 140.0
    tmp = B.MB()
    centres, sizes, yaws, cols = [], [], [], []
    step = 250.0
    for gx in np.arange(-2600.0, 2600.0, step):
        for gn in np.arange(1500.0, 6400.0, step):
            x, n = gx + rng.uniform(-90, 90), gn + rng.uniform(-90, 90)
            patch = float(B.fbm(np.array([x / 1500.0 + 4.0]), np.array([n / 1500.0]), 3, 41)[0])
            keep = rng.uniform(0, 1) < np.clip((patch - 0.45) * 3.0, 0, 1)
            if not keep or not clear(x, n):
                continue
            along, across, high = rng.uniform(200, 470), rng.uniform(170, 400), rng.uniform(46, 90)
            z = ground_z(x, n) - high / 2 + rng.uniform(6, 28)                                       # its top 6-28 proud
            centres.append((x, n, z))
            sizes.append((along, across, high))
            yaws.append(th + (math.pi / 2 if rng.uniform(0, 1) < 0.3 else 0.0) + math.radians(rng.normal(0, 12)))   # a third split along the cross joints
            cols.append(pick(rng, K.LIME_BEDS[2:], 1, 0.05)[0] * 0.9)       # weathered: a tone under the shelves' rock
    if not centres:
        return
    K.stones(tmp, centres, sizes, yaws, np.array(cols), rng, chip=0.14, top=1.0)
    V = np.concatenate(tmp.V)
    fr = far_of(V[:, 0], V[:, 1])
    mb("rock").add(V, np.concatenate(tmp.C), quads=np.concatenate(tmp.Q), uv=np.stack([(fr > 0).astype(float), fr], -1))
    # loose flakes broken off the slabs' edges, and tufts in the joints between them
    sp = [(c[0] + rng.uniform(-260, 260), c[1] + rng.uniform(-200, 200)) for c in centres[::3]]
    sp = [(x, n) for x, n in sp if clear(x, n)]
    K.rubble(mb, rng, [(x, n, ground_z(x, n)) for x, n in sp], size=(26.0, 70.0))
    tp = []
    for c, sz in zip(centres[::2], sizes[::2]):
        p = np.array(c[:2]) + ex * rng.choice([-1.0, 1.0]) * (0.5 * sz[0] + 20.0) + en * rng.uniform(-0.4, 0.4) * sz[1]
        if clear(*p):
            tp.append((p[0], p[1], ground_z(*p)))
    K.tufts(mb, rng, tp, size=(40.0, 90.0))


# where rock stands in the Mist (x, n, radius): the far pinnacles, the Heights' face north of the spur, the tip
# two far pinnacles, unlike in size and distance (three evenly spaced read as a row): ((x, n), top, radius, far)
FAR = [((5600.0, 12500.0), -900.0, 600.0, 0.8), ((10600.0, 21500.0), -1600.0, 760.0, 0.88)]
FEET = ([(x, n, 2.2 * r) for (x, n), _t, r, _f in FAR]
        + [(-2400.0, n, 1100.0) for n in np.arange(8000.0, 50001.0, 2400.0)] + [(-1200.0, 7400.0, 1000.0), (300.0, 6900.0, 900.0), (1500.0, 5700.0, 900.0)])
# THE MIST IN SWELLS (the stronger pass; ``sea 0`` gives back the fourth pass's). The calm round each foot (held level and
# plain out to its radius, fading over 1.5 radii more) was 1,100 round points 300 to 1,200 out from the far face and 900
# to 1,000 round the tip's: together a plain band 2,500 and more wide right behind the Signal Tower. Here each foot is
# held only where the rock goes in (the far face's foot 400 out from its line, the tip's where its lip's cliff meets
# the Mist), and the puffs' tops, creases and sunward sides are drawn stronger, as the Shrine's and the Watch Steps'
_FACE_X = lambda n: float(np.interp(n, [p[1] for p in SH_FAR], [p[0] for p in SH_FAR]))   # noqa: E731
SEA_FEET = ([(x, n, 1.5 * r) for (x, n), _t, r, _f in FAR]
            + [(_FACE_X(n) + 400.0, n, 700.0) for n in np.arange(8000.0, 50001.0, 2400.0)]
            + [(-1200.0, 7400.0, 600.0), (300.0, 6900.0, 450.0), (1500.0, 5700.0, 550.0)])
SEA = dict(crease=0.65, top=0.4, form=0.7)


def build_mist():
    rng = np.random.default_rng(317121)
    sea = ARGS["sea"] > 0
    K.mist_sea(mb, rng, MIST, (-7000.0, -9000.0, 46000.0, 62000.0), eye=EYE, feet=SEA_FEET if sea else FEET, puff=(3800.0, 1600.0),
               towers=[(7000, 6000, 2600, 500), (15000, 16000, 4200, 1100), (6000, 30000, 5000, 1400), (24000, 9000, 4000, 1000)],
               **(SEA if sea else {}))
    # (No vapour along the far Heights' foot. The first picture had a ring of lumps every 1,500 along it, 174 lumps up to
    # 2,300 across: seen end-on they stood in front of the face as one white bank, and where a sight line crossed more
    # than four of them it came out dark. The face has no line where it goes in without them: build_far_heights' fade
    # and mist_sea's feet see to that.)
    mist = K.mist_fade(MIST)
    for (x, n), top, r, far in FAR:
        K.pinnacle(mb, rng, (x, n, MIST - 400.0), top, r, taper=0.5, sides=5, far=far, mist=mist, lean=(rng.uniform(-60, 120), 0.0), segs=40,
                   ledges=0.65, crown=0.9, beds=0.7)


def main():
    EDGE[:] = edge_distance()
    build_ground()
    build_shoulder()
    build_lip()
    build_terraces()
    H = build_hull()
    build_cabin()
    fire = build_forge()
    build_east()
    build_mothie()
    build_north()
    build_plants(H)
    build_pavement(H)
    build_mist()
    if EXTRA is not None:
        EXTRA(mb, S)
    MATS = K.materials(warm=WARM)
    weather.age(MATS)
    K.build(MBS, MATS)
    if SUN_DIR is None:
        sun = K.sunlight(S, lift=SUN_LIFT, **SUN)
    else:
        sun = K.unit(np.asarray(SUN_DIR, float))
        S.sun(direction=tuple(sun), **SUN)
    if BOUNCE > 0:
        K.ground_bounce(S, energy=BOUNCE, sun=sun)
    if ARGS["cloud"] > 0 and CLOUDS:
        K.cloud_shadow([(x, n, up, rx, rn, s * ARGS["cloud"]) for (x, n, up, rx, rn, s) in CLOUDS], sun=tuple(sun))
    # the forge's fire is the one lamp: its light layer's spot, its reach on the ground, the ground spot that gives the
    # layer its depth (the hearth's front: every walker is nearer the camera than that, and is not lit by the layer)
    lights = {"forge": {"at": [float(v) for v in fire], "reach": [330.0, 620.0], "foot": [HEARTH[0], HEARTH[1] - 190.0]}}
    (S.room.out / "lights.json").write_text(json.dumps(lights, indent=1), encoding="utf-8")
    S.sc.cycles.transparent_max_bounces = 32                  # the stovepipes' and the chimney's smoke are lumps behind lumps (the stronger pass)
    S.render()


main()

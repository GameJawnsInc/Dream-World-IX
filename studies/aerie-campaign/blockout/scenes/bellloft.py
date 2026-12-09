"""HG_BELLLOFT (31703) -- the Bell Loft, blocked out in Blender on the field's exact camera ("int", pitch 27).

    blender -b -P studies/aerie-campaign/blockout/scenes/bellloft.py -- [--spp 32] [--res 100]

(run.py does this with the right steps around it). Reads out/bellloft/cam.json and out/bellloft/plan.npz, and the
shapes in plans/bellloft.py.

The top of the bell tower, seen CUT-AWAY: the front wall is sawn away flush with the floor's front edge, so the camera
sees the floor and the stair in section (front piece 10: the boards' ends, the joists, the masonry under them, and the
stair's steps in profile). Everything sawn away is still there for the LIGHT (camera-invisible), with a lid over the
room, so the daylight comes in where the loft lets it: through the open arches, the sun slanting in at the west ones.

What is here:
  - floorboards over the loft's floor (at 330), the stair well cut out of its front-west corner
  - the walls in dressed stone, open in round arches: three in the back wall, two in the west, one in the east, each
    with a sill and a ring of arch stones
  - THE VIEW through the back arches, the room's point: far below, the sea of Mist fading into the haze; on the left
    and in the middle the cliffs of the Gale Walk running away along the Heights, and in the east arch, across a gap,
    the far spur rising out of the Mist with the deserters' camp on it (the palisade, the overturned hull, the signal
    tower at its tip, a red flag, smoke); a few of the Stormroc's birds over the Mist
  - the great wind bell (front piece 12), hung from the roof's tie beam over a round opening in the floor ringed by a
    curb: green bronze with the Burmecian rain cut round it, its clapper bound with strips of cloth to two rings in the
    curb
  - the tower stair down to the Cloister, along the inside of the front wall, open where the wall is sawn, going on
    down into the west wall at its foot; a timber rail along the well's back edge (front piece 11); a lamp on the
    well's back wall and a warm light coming up from below
  - Ondine's corner: the telescope on its tripod in the east back arch, aimed out at the spur; her table with the
    ledger of offerings, the older ledgers and a candle; her cot in the front east corner; a prayer mat at the arch
  - wind chimes of armour scraps in the west arches; the rain sign carved on the back wall's piers

The far view sits on numbers taken through the camera: everything past the arches is 12000 or more away and far
below (the sightline through a back arch's sill meets the Mist ~28000 out; the crown's, ~70000), so the arches show
no sky, only the Mist and what rises from it. finish.py's exposure lifts a lit surface of albedo 0.5 to near white:
the cliffs are kept dark (far_col) or they vanish into the Mist (the first render's lesson).

Weak, left for the art pass (the blockout stopped at its three render rounds):
  - the floor stands at 330, which lifts it ~40 rows up the picture: the bottom quarter is the section under the floor,
    a plain masonry face (and the stair's profile on the left); a richer cut (the tower's inside below) would use it
  - the Mist is a flat bright sheet with faceted puffs; the ridge crags are lumpy columns; the camp on the spur reads
    (palisade, hull, tower, red flag, smoke) but its tower is a few pixels
  - the west wall, seen nearly edge-on, is a busy strip of arch stones and courses at the left edge
  - Ondine was moved 100 west after the render (a press at the telescope was answered by her): she now stands at
    the left edge of her painted prayer mat (at 480, -80)
  - the timber rail along the stair well is a front piece: a player standing just north of it is half behind it (the
    bell and chimes zones sit clear of it)
  - scale: this loft is 1700 x 2000 inside; the Cloister draws its tower 760 wide outside (the brief can widen the
    tower's top there, or a belfry stage that oversails the shaft)
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hm  # noqa: E402

hm.use_our_rooms()
import bl_block as B  # noqa: E402
from bl_block import PAL, hexc, pick  # noqa: E402

S = B.Stage("bellloft")
R = S.rng
PM = S.room.plan()                       # plans/bellloft.py: the shared shapes
F = PM.FLOOR_H
FRONT, BACK, WEST, EAST, T = PM.FRONT, PM.BACK, PM.WEST, PM.EAST, PM.WALL_T
SILL, CROWN = PM.SILL, PM.CROWN
(AX, AZ), (BX, _BZ) = PM.STAIR
STAIR_Z, HW = AZ, PM.STAIR_HW
BXc, BZc = PM.BELL
PIECE = {"front": 10, "rail": 11, "bell": 12}
WALL_TOP = 2000.0                        # the walls run off the top of the picture; the lid (light only) sits on them
MIST = -8000.0                           # the Mist's surface: the Cloister's lower court is ~4400 below the loft
                                         # floor and the Lift Landing's drop 4000 below that

SECTION = ["#4a4440", "#44403c", "#504a44"]           # sawn stone: the cut surfaces
CLOTH = ["#7a5a8a", "#5a7a6a", "#8a6a4a", "#6a7a9a", "#9a8a6a", "#a8584a", "#5a6a8a", "#8a7a5a"]
BLUE = ["#4a7ea8", "#3f6a8a", "#5a8ab0"]
BOARDS = ["#8a6a50", "#7e5f48", "#94735a", "#866650", "#7a5c44"]
HAZE = hexc("#a9b5be")                   # the far air: everything out past the arches fades toward it
BRONZE = "#5c7a62"


def stair_h(x):
    """The stair's height at x (its ramp from the plan, carried on down past its foot into the dark)."""
    return F * (np.asarray(x, float) - BX) / (AX - BX)


def hazed(col, x, n, k=1.0):
    """A colour seen from far away: faded toward the haze with distance from the camera."""
    d = math.hypot(x, n + 4000.0)
    t = min(max((d - 8000.0) / 42000.0, 0.0), 0.55) * k
    return np.asarray(col, float) * (1 - t) + HAZE * t


# --------------------------------------------------------------------------- the ground
NPZ = S.npz
GX0, GZ0, GC = float(NPZ["x0"]), float(NPZ["z0"]), float(NPZ["cell"])
GH, GW = NPZ["mask"].shape


def base_at(x, n):
    """The ground's base under (x, n): what Stage.ground adds to ``height`` (the nearest floor's height)."""
    ci = np.clip(((n - GZ0) / GC).astype(int), 0, GH - 1)
    cj = np.clip(((x - GX0) / GC).astype(int), 0, GW - 1)
    return NPZ["base"][ci, cj]


def target(d, x, n):
    """The ground's absolute height off the floor (on it, Stage.ground keeps the floor's own height)."""
    t = np.full(np.shape(x), F)                                          # under the walls
    t = np.where(n < FRONT - 5, -700.0, t)                               # the sawn front: the section stands here
    well = (x < 0) & (n < PM.WELL[3]) & (n > FRONT - 20)                 # the stair well, past the stair's foot
    t = np.where(well, stair_h(x), t)
    t = np.where(np.hypot(x - BXc, n - BZc) < PM.WELL_R - 60, -1500.0, t)   # the opening under the bell
    return t


def height(d, x, n):
    return target(d, x, n) - base_at(x, n)


def colour(d, x, n):
    gap = hexc("#3a2e26")
    sec, sec2 = hexc(SECTION[0]), hexc(SECTION[2])
    mott = (0.5 + 0.5 * np.sin(x / 71.0 + np.cos(n / 97.0) * 2.0))[..., None]
    c = sec * (1 - mott) + sec2 * mott
    fade = np.clip((n - (FRONT - 700)) / 600.0, 0.35, 1.0)[..., None]   # darker toward the camera
    c = c * fade
    return np.where((d < 10)[..., None], gap, c)


S.ground(height=height, colour=colour, step=30.0, margin=10.0, extent=(WEST - T - 40, FRONT - 1400, EAST + T + 40, BACK + T + 40))

# --------------------------------------------------------------------------- floorboards
fl = S.mb()


def on_floor(x, n):
    if x < PM.WELL[2] + 10 and n < PM.WELL[3] + 10:
        return False                                                    # the stair well
    if math.hypot(x - BXc, n - BZc) < PM.WELL_R + 25:
        return False                                                    # the bell's opening and curb
    if x < BXc and abs(n - BZc) < 200:
        return False                                                    # its kerb, out to the west wall
    return True


BW = 150.0
x = WEST
while x < EAST - 1:
    w = min(BW, EAST - x)
    n = FRONT - R.uniform(0, 500)
    col = pick(R, BOARDS, 1, 0.05)
    while n < BACK:
        L = R.uniform(500, 1100)
        a, b = max(n, FRONT), min(n + L, BACK)
        # lay it in short lengths where it meets a hole, so the hole's edge stays clean
        k = max(1, int((b - a) // 60))
        run = None
        for i in range(k):
            s0, s1 = a + (b - a) * i / k, a + (b - a) * (i + 1) / k
            ok = on_floor(x + w / 2, s0) and on_floor(x + w / 2, s1) and on_floor(x + 10, (s0 + s1) / 2) \
                and on_floor(x + w - 10, (s0 + s1) / 2)
            if ok:
                run = [run[0], s1] if run else [s0, s1]
            elif run:
                B.box(fl, (x + w / 2, (run[0] + run[1]) / 2, F - 20), (w - 8, run[1] - run[0] - 8, 22), col)
                run = None
        if run:
            B.box(fl, (x + w / 2, (run[0] + run[1]) / 2, F - 20), (w - 8, run[1] - run[0] - 8, 22), col)
        n += L
        col = pick(R, BOARDS, 1, 0.05)
    x += w

# --------------------------------------------------------------------------- the walls, open in round arches
COURSE, BLOCK = 170.0, 300.0
STONES = [pick(R, PAL["stone"], 1, 0.035) for _ in range(97)]


def stone_at(t, k, wall):
    """The colour of the block at position ``t`` along a wall, course ``k`` (joints staggered course to course)."""
    b = int(math.floor((t + (k % 2) * BLOCK / 2) / BLOCK))
    return STONES[(b * 31 + k * 17 + wall * 7) % len(STONES)]


def wbox(mb, along, fixed, out, t0, t1, d0, d1, h0, h1, col):
    """A box in a wall's own frame: t0..t1 along it, d0..d1 deep from its inner face (``out`` the way out), h0..h1 up."""
    dc = fixed + out * (d0 + d1) / 2
    if along == "x":
        B.box(mb, ((t0 + t1) / 2, dc, h0), (t1 - t0, d1 - d0, h1 - h0), col)
    else:
        B.box(mb, (dc, (t0 + t1) / 2, h0), (d1 - d0, t1 - t0, h1 - h0), col)


def wpt(along, fixed, out, t, d, h):
    return (t, fixed + out * d, h) if along == "x" else (fixed + out * d, t, h)


def hexa(mb, c8, col):
    mb.add(c8, col, quads=[(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])


def arched_wall(along, fixed, out, a0, a1, arches, wall, thick=T):
    """A straight wall from a0 to a1, its inner face at ``fixed``, open in round arches ((centre, half width): the sill
    at SILL, the crown at CROWN above the floor). Laid course by course in blocks; through an arch's head the courses
    are cut at the curve, and a ring of arch stones round the head covers the stepped edge."""
    mb = S.mb()
    hw = arches[0][1] if arches else 0.0
    spring = CROWN - hw
    edges = [-400.0] + [k * COURSE for k in range(1, int(WALL_TOP // COURSE) + 1)] + [WALL_TOP]
    if arches:
        edges += [SILL, spring] + list(np.linspace(spring, CROWN, 8))
    edges = sorted(set(round(e, 1) for e in edges if e <= WALL_TOP))
    for h0, h1 in zip(edges[:-1], edges[1:]):
        if h1 - h0 < 1:
            continue
        k = int(math.floor((h0 + 0.5) / COURSE))
        sh = (k % 2) * BLOCK / 2
        holes = []
        for c, w in arches:
            if h0 >= SILL - 0.5 and h1 <= CROWN + 0.5:
                half = w if h1 <= spring + 0.5 else math.sqrt(max(w * w - (h0 - spring) ** 2, 0.0))
                if half > 1:
                    holes.append((c - half, c + half))
        segs, t = [], a0
        for u0, u1 in sorted(holes):
            segs.append((t, u0))
            t = u1
        segs.append((t, a1))
        for s0, s1 in segs:
            if s1 - s0 < 1:
                continue
            joints = [s0] + [b * BLOCK - sh for b in range(int(math.floor((s0 + sh) / BLOCK)) + 1,
                                                         int(math.floor((s1 + sh) / BLOCK)) + 1)
                             if s0 + 1 < b * BLOCK - sh < s1 - 1] + [s1]
            for e0, e1 in zip(joints[:-1], joints[1:]):
                wbox(mb, along, fixed, out, e0, e1, 0, thick, F + h0, F + h1, stone_at((e0 + e1) / 2, k, wall))
    trim = S.mb()
    for c, w in arches:
        wbox(trim, along, fixed, out, c - w - 25, c + w + 25, -22, thick + 15, F + SILL - 40, F + SILL + 8,
             hexc("#b4a998"))                                                            # the sill
        n = 9
        for i in range(n):                                                              # the arch stones
            a_, b_ = math.pi * i / n, math.pi * (i + 1) / n
            r0, r1 = w - 4, w + 80
            pts = []
            for d in (-8, 60):
                for (r, ang) in ((r0, a_), (r0, b_), (r1, b_), (r1, a_)):
                    pts.append(wpt(along, fixed, out, c + r * math.cos(ang), d, F + spring + r * math.sin(ang)))
            hexa(trim, pts, pick(R, ["#b0a596", "#a89c8c", "#b8ad9c"], 1, 0.03))
        for s in (-1, 1):                                                                # the impost blocks
            wbox(trim, along, fixed, out, c + s * w - 30 if s < 0 else c + s * w - 10,
                 c + s * w + 10 if s < 0 else c + s * w + 30, -16, 70, F + spring - 50, F + spring, hexc("#a89c8c"))


arched_wall("x", BACK, +1, WEST - T, EAST + T, PM.ARCHES_BACK, 0)                     # the back wall
arched_wall("z", WEST, -1, FRONT, BACK, PM.ARCHES_WEST, 1)                            # the west wall
arched_wall("z", EAST, +1, FRONT, BACK, PM.ARCHES_EAST, 2)                            # the east wall
# the rain sign, cut down the back wall's two piers
for px in (-280.0, 280.0):
    for k in range(6):
        B.blob(S.mb(), (px + (k % 2) * 18 - 9, BACK - 8, F + 520 + k * 70), (12, 8, 26), pick(R, BLUE), R, lump=0.05)

# --------------------------------------------------------------------------- the roof's tie beam (the bell hangs from it)
beam = S.mb()
B.box(beam, (0, BZc, F + PM.BEAM_H), (2 * (EAST + T), 260, 230), pick(R, PAL["wood_dark"]))
for s in (-1, 1):
    B.box(beam, (s * (EAST + 40), BZc, F + PM.BEAM_H - 160), (120, 300, 160), hexc("#a69c8e"))      # stone corbels

# --------------------------------------------------------------------------- the great wind bell (front piece 12)
bl = S.mb("vc", PIECE["bell"])
glossy = S.mb("vc_gloss", PIECE["bell"])
Rb, lip, top = PM.BELL_R, F + PM.BELL_LIP, F + PM.BELL_TOP
hgt = top - lip
prof = [(1.0, 0.0), (1.03, 0.04), (0.97, 0.11), (0.86, 0.28), (0.76, 0.5), (0.70, 0.7), (0.67, 0.84), (0.6, 0.93),
        (0.42, 0.98), (0.12, 1.0)]
B.lathe(glossy, [(Rb * r, hgt * h) for r, h in prof], (BXc, BZc, lip), hexc(BRONZE), segs=28)
for hh, rr in ((0.06, 1.02), (0.72, 0.71)):                                                       # raised bands
    B.lathe(glossy, [(Rb * rr + 10, hgt * hh - 14), (Rb * rr + 16, hgt * hh), (Rb * rr + 10, hgt * hh + 14)],
            (BXc, BZc, lip), hexc("#6e8c72"), segs=28, close_top=False)
for j in range(9):                                                                                 # the rain, cut round
    a = math.radians(-90 + (j - 4) * 17)                                                           # its front
    for k in range(3):
        rr = Rb * (0.83 - k * 0.04) + 6
        B.blob(bl, (BXc + rr * math.cos(a), BZc + rr * math.sin(a), lip + hgt * (0.3 + k * 0.12) + (j % 2) * 20),
               (11, 9, 24), pick(R, BLUE), R, lump=0.05)
B.box(bl, (BXc, BZc, top - 10), (300, 160, 120), pick(R, PAL["wood_dark"]))                      # the headstock
for s in (-1, 1):                                                                                  # iron straps
    B.box(bl, (BXc + s * 150, BZc, top + 60), (30, 190, F + PM.BEAM_H + 40 - top - 60), hexc("#3a3a40"))
B.tube(bl, [(BXc, BZc, lip + 60), (BXc, BZc, lip - 120)], 14, hexc("#3a3a40"), sides=6)            # the clapper
B.blob(bl, (BXc, BZc, lip - 150), (58, 58, 60), hexc("#4a4a50"), R, lump=0.04)
B.blob(bl, (BXc, BZc, lip - 130), (84, 80, 70), hexc("#e8e2d0"), R, lump=0.22)                    # bound in cloth,
for j, a_ in enumerate((-115, -60, 0, 60, 120, 180)):                                              # strips tied out to
    ar = math.radians(a_ - 90)                                                                      # the lip all round
    col = hexc("#a8584a") if j == 1 else hexc(("#e8e2d0", "#d8d0bc")[j % 2])
    B.tube(bl, [(BXc + 70 * math.cos(ar), BZc + 70 * math.sin(ar), lip - 110),
                (BXc + (Rb - 20) * math.cos(ar), BZc + (Rb - 20) * math.sin(ar), lip + 4)], 12, col, sides=3)
# the curb round the opening, and its kerb out to the west wall
B.lathe(bl, [(PM.WELL_R - 50, -20), (PM.WELL_R - 50, 90), (PM.WELL_R + 30, 90), (PM.WELL_R + 30, -20)],
        (BXc, BZc, F), pick(R, PAL["stone"]), segs=32, close_top=False)
KX1 = BXc - PM.WELL_R + 50                                                                         # the kerb, from
B.box(bl, ((WEST - 60 + KX1) / 2, BZc, F - 20), (KX1 - WEST + 60, 400, 110), pick(R, PAL["stone"]))  # the wall to the curb
B.cylinder(S.mb(), (BXc, BZc, F - 1500), PM.WELL_R - 45, 1475, hexc("#1c1816"), segs=24)            # the shaft below

# --------------------------------------------------------------------------- the tower stair (to the Cloister)
st = S.mb()
run = (AX - (WEST - 40))
k = int(math.ceil(run / 125.0))
for i in range(k):
    x0 = AX - run * i / k
    x1 = AX - run * (i + 1) / k
    topy = float(stair_h((x0 + x1) / 2))
    B.box(st, ((x0 + x1) / 2, (FRONT - 40 + PM.WELL[3]) / 2, -700), (abs(x1 - x0) + 4, PM.WELL[3] - FRONT + 40, topy + 700),
          pick(R, PAL["stone"], 1, 0.04))
    B.box(st, ((x0 + x1) / 2, STAIR_Z, topy - 6), (abs(x1 - x0) + 4, 2 * HW + 20, 10), hexc("#b8ad9c"))   # the nosing
# the well's back face (the floor's edge), down to the stair
for x0 in np.arange(WEST, 0.0, 200.0):
    x1 = min(x0 + 200, 0.0)
    B.box(S.mb(), ((x0 + x1) / 2, PM.WELL[3], -320), (x1 - x0, 40, F + 320), stone_at((x0 + x1) / 2, 1, 3))
# a timber rail along it (front piece 11): posts, a top rail, a newel at its end
rail = S.mb("vc", PIECE["rail"])
RZ = PM.WELL[3] + 12
for x_ in np.linspace(WEST + 40, -50.0, 6):
    B.box(rail, (x_, RZ, F - 10), (34, 34, 270), pick(R, PAL["wood_dark"]))
B.tube(rail, [(WEST, RZ, F + 255), (-50, RZ, F + 255)], 16, pick(R, PAL["wood"]), sides=6)
B.tube(rail, [(WEST, RZ, F + 130), (-50, RZ, F + 130)], 10, pick(R, PAL["wood"]), sides=5)
B.box(rail, (-50, RZ, F - 10), (60, 60, 320), pick(R, PAL["wood_dark"]))
B.cone(rail, (-50, RZ, F + 310), 40, 50, pick(R, PAL["wood_dark"]), segs=4)
# a lamp in a bracket on the well's back wall, over the middle of the flight
LX = -330.0
B.tube(S.mb(), [(LX, PM.WELL[3] - 20, F - 90), (LX, PM.WELL[3] - 80, F - 90)], 9, hexc("#3a3a40"), sides=5)
B.lathe(S.mb(), [(10, -30), (32, -6), (28, 0)], (LX, PM.WELL[3] - 80, F - 90), hexc("#5a4a3a"), segs=8)
B.lathe(S.mb("glow"), [(13, 0), (5, 34)], (LX, PM.WELL[3] - 80, F - 90), hexc("#ffb648"), segs=6)
S.point("StairLamp", (LX, PM.WELL[3] - 140, F - 40), colour=(1.0, 0.62, 0.3), power=320.0, radius=0.3)
# the way on down: the stair turns into the west wall at its foot, a dark doorway under a lintel, lit from below
B.box(S.mb(), (WEST + 3, STAIR_Z, -500), (8, 2 * HW + 10, 680), hexc("#1c1816"))
B.box(S.mb(), (WEST + 8, STAIR_Z, 180), (20, 2 * HW + 90, 70), hexc("#a69c8e"))
S.point("StairGlow", (WEST + 60, STAIR_Z, -150), colour=(1.0, 0.62, 0.3), power=260.0, radius=0.3)

# --------------------------------------------------------------------------- the section (front piece 10)
# the front wall is sawn away flush with the floor's front edge: east of the stair the cut shows the boards' ends, the
# joists' ends under them and the masonry below; along the stair, the steps in profile (their boxes reach the cut)
front = S.mb("vc", PIECE["front"])
SX0 = AX + 10
B.box(front, ((SX0 + EAST + T) / 2, FRONT - 25, F - 160), (EAST + T - SX0, 30, 140), hexc("#5a4436"))  # under the boards
for x_ in np.arange(SX0 + 60, EAST + T, 230.0):
    B.box(front, (x_, FRONT - 44, F - 150), (110, 8, 120), hexc("#7a5a44"))                          # the joists' ends
for x0 in np.arange(SX0, EAST + T, 150.0):
    B.box(front, (x0 + 75, FRONT - 25, F - 24), (146, 30, 26), pick(R, BOARDS, 1, 0.05))            # the boards' ends
for k, h0 in enumerate(np.arange(-700.0, F - 160, COURSE)):
    h1 = min(h0 + COURSE, F - 160)
    sh_ = (k % 2) * BLOCK / 2
    for x0 in np.arange(SX0 - sh_, EAST + T, BLOCK):
        xa, xb = max(x0, SX0), min(x0 + BLOCK, EAST + T)
        if xb - xa > 1:
            B.box(front, ((xa + xb) / 2, FRONT - 25, h0), (xb - xa - 6, 30, h1 - h0 - 6), stone_at((xa + xb) / 2, k, 4) * 0.8)

# --------------------------------------------------------------------------- Ondine's corner
# the telescope on its tripod in the east back arch, aimed out at the spur
tx, tz = PM.TELESCOPE
for a in (90, 210, 330):
    ar = math.radians(a)
    B.tube(S.mb(), [(tx + 110 * math.cos(ar), tz + 110 * math.sin(ar), F), (tx, tz, F + 600)], 10,
           pick(R, PAL["wood_dark"]), sides=5)
aim = np.array([0.118, 0.993, 0.06])
p0 = np.array([tx, tz, F + 640]) - aim * 200
p1 = np.array([tx, tz, F + 640]) + aim * 260
B.tube(S.mb("vc_gloss"), [p0, p1], [22, 30], hexc("#b08d4a"), sides=10)
for f_ in (0.15, 0.55, 0.9):
    q = p0 + (p1 - p0) * f_
    B.tube(S.mb(), [q - aim * 12, q + aim * 12], 34, pick(R, BLUE), sides=10)                     # rain-blue bands
B.tube(S.mb("vc_gloss"), [p0 - aim * 60, p0], 14, hexc("#8a6a3a"), sides=8)                       # the eyepiece
# her table, the ledger open on it, the older ledgers, ink, a candle
x0, x1, z0, z1 = PM.TABLE
B.box(S.mb(), ((x0 + x1) / 2 - 10, (z0 + z1) / 2, F + 270), (x1 - x0 - 40, z1 - z0, 30), pick(R, PAL["wood"]))
for lx in (x0 + 25, x1 - 45):
    for lz in (z0 + 25, z1 - 25):
        B.box(S.mb(), (lx, lz, F), (36, 36, 272), pick(R, PAL["wood_dark"]))
tc = ((x0 + x1) / 2 - 20, (z0 + z1) / 2)
for s in (-1, 1):                                                                                  # the open ledger
    B.box(S.mb(), (tc[0] - 10, tc[1] + s * 62, F + 300), (100, 120, 14), hexc("#e8e0c8"), yaw_deg=s * 4)
B.box(S.mb(), (tc[0] - 10, tc[1], F + 300), (106, 250, 8), hexc("#6a3a2a"))
for k in range(3):                                                                                 # the older ones
    B.box(S.mb(), (tc[0] + 10, z1 - 70, F + 300 + k * 34), (110, 90, 32), pick(R, ["#6a3a2a", "#4a3a5a", "#5a4a2a"]),
          yaw_deg=R.uniform(-8, 8))
B.cylinder(S.mb(), (tc[0] + 20, z0 + 60, F + 300), 16, 30, hexc("#2a2a30"), segs=8)                # ink
B.tube(S.mb(), [(tc[0] + 20, z0 + 60, F + 320), (tc[0] - 10, z0 + 90, F + 400)], 3, hexc("#e8e4d8"), sides=3)
B.cylinder(S.mb(), (tc[0] + 30, z0 + 140, F + 300), 26, 14, hexc("#8a6a3a"), segs=8)               # the candle
B.cylinder(S.mb(), (tc[0] + 30, z0 + 140, F + 314), 10, 50, hexc("#efe6cc"), segs=8)
B.lathe(S.mb("glow"), [(6, 0), (2, 22)], (tc[0] + 30, z0 + 140, F + 364), hexc("#ffb648"), segs=6)
S.point("Candle", (tc[0] - 20, z0 + 140, F + 430), colour=(1.0, 0.62, 0.3), power=110.0, radius=0.2)
# her cot in the front east corner: a low frame, a straw pallet, a blanket, a pillow, a chest at its foot
x0, x1, z0, z1 = PM.COT
B.box(S.mb(), ((x0 + x1) / 2, (z0 + z1) / 2, F), (x1 - x0 - 40, z1 - z0 - 20, 120), pick(R, PAL["wood_dark"]))
B.box(S.mb(), ((x0 + x1) / 2, (z0 + z1) / 2, F + 120), (x1 - x0 - 70, z1 - z0 - 50, 40), hexc("#c8b48a"))
B.box(S.mb(), ((x0 + x1) / 2 - 6, (z0 + z1) / 2 - 60, F + 150), (x1 - x0 - 50, z1 - z0 - 190, 30), hexc("#5a6a8a"))
B.blob(S.mb(), ((x0 + x1) / 2, z1 - 80, F + 180), (90, 50, 30), hexc("#e2d4bc"), R, lump=0.1)
B.box(S.mb(), ((x0 + x1) / 2, z0 - 80, F), (180, 120, 140), pick(R, PAL["wood"]))
# prayer mats: hers at the east arch, and one in the middle of the floor
B.box(S.mb(), (480, -80, F + 2), (300, 200, 6), hexc("#4a6a8a"))
B.box(S.mb(), (480, -80, F + 4), (260, 160, 6), hexc("#6a8ab0"))
B.box(S.mb(), (250, -1250, F + 2), (520, 360, 6), hexc("#8a4a3a"))
B.box(S.mb(), (250, -1250, F + 4), (460, 300, 6), hexc("#a8684a"))

# --------------------------------------------------------------------------- wind chimes of armour scraps
SCRAP = ["#6a6a70", "#7a7468", "#8a8478", "#7a5a48", "#5a5a60"]


def chimes(along, fixed, out, c, d=150.0, n=7):
    """A rod across an arch at its spring, cords hanging from it, a scrap of armour on each."""
    a = wpt(along, fixed, out, c - 150, d, F + CROWN - 200)
    b = wpt(along, fixed, out, c + 150, d, F + CROWN - 200)
    B.tube(S.mb(), [a, b], 8, pick(R, PAL["wood_dark"]), sides=5)
    for i in range(n):
        t = c - 130 + 260 * i / (n - 1)
        ln = R.uniform(180, 380)
        p = wpt(along, fixed, out, t, d, F + CROWN - 200)
        q = wpt(along, fixed, out, t, d, F + CROWN - 200 - ln)
        B.tube(S.mb(), [p, q], 3, hexc("#d8d0bc"), sides=3)
        B.box(S.mb("vc_gloss"), (q[0], q[1], q[2] - 80), (46 if along == "x" else 10, 10 if along == "x" else 46, 80),
              pick(R, SCRAP), yaw_deg=R.uniform(-25, 25))


for c, _w in PM.ARCHES_WEST:
    chimes("z", WEST, -1, c)
chimes("x", BACK, +1, PM.ARCHES_BACK[0][0])

# --------------------------------------------------------------------------- THE VIEW: the Mist, the Heights, the spur
far = S.mb()
# the sea of Mist far below, fading into the haze
us = np.linspace(0, 1, 44)
zs = 1500.0 + 170000.0 * us ** 2
xsm = np.linspace(-100000.0, 100000.0, 41)
V, Cc = [], []
for zz in zs:
    for xx in xsm:
        mott = 0.5 + 0.5 * math.sin(xx / 3100.0 + math.cos(zz / 4300.0) * 2.0)
        base = hexc("#bfc8ce") * (1 - mott * 0.3) + hexc("#aeb8c0") * mott * 0.3
        V.append((xx, zz, MIST))
        Cc.append(hazed(base, xx, zz, 0.9))
nx = len(xsm)
quads = [(i * nx + j, i * nx + j + 1, (i + 1) * nx + j + 1, (i + 1) * nx + j) for i in range(len(zs) - 1) for j in range(nx - 1)]
far.add(np.array(V), np.array(Cc), quads=quads)
for _ in range(60):                                                         # soft puffs on its surface
    zz = R.uniform(9000, 80000)
    xx = R.uniform(-0.6, 0.6) * zz
    r = R.uniform(1500, 4500) * (zz / 30000) ** 0.5
    B.blob(far, (xx, zz, MIST + r * 0.08), (r, r * 0.7, r * 0.16),
           hazed(pick(R, ["#cdd4d8", "#c4ccd2", "#d2d8dc"]), xx, zz, 0.9), R, lump=0.3)


CRAG_HAZE, MIST_HAZE = hexc("#6f7c88"), hexc("#b0bac2")


def far_col(col, x, n, k=1.0):
    """Rock or timber seen far off: darkened, hazed toward a blue-grey, and the farthest on into the Mist's colour.
    (finish.py's exposure lifts a lit surface of albedo 0.5 to near white: the cliffs must sit well below the Mist.)"""
    d = math.hypot(x, n + 4000.0)
    t = min(max((d - 8000.0) / 40000.0, 0.0), 0.5) * k
    c = np.asarray(col, float) * 0.6 * (1 - t) + CRAG_HAZE * t
    u = min(max((d - 35000.0) / 30000.0, 0.0), 0.6)
    return c * (1 - u) + MIST_HAZE * u


def crag(x, z, r, top, seed, col=None, lean=(0.0, 0.0)):
    """A cliff rising out of the Mist: a lumpy column, narrowing to its top, hazed by distance."""
    rng = np.random.default_rng(seed)
    c = far_col(pick(rng, PAL["rock"]) if col is None else col, x, z)
    prof = [(r * 1.25, MIST - 1200), (r * 1.1, MIST + 600), (r, (MIST + top) / 2), (r * 0.9, top - 900),
            (r * 0.72, top - 250), (r * 0.45, top), (r * 0.08, top + 60)]
    B.lathe(far, prof, (x, z, 0.0), c, segs=14, wobble=0.16, seed=seed)
    for k in range(3):
        a = rng.uniform(0, 2 * math.pi)
        B.blob(far, (x + math.cos(a) * r * 0.5 + lean[0], z + math.sin(a) * r * 0.5 + lean[1], top - rng.uniform(300, 900)),
               (r * 0.55, r * 0.5, min(r * 0.5, rng.uniform(500, 900))), far_col(pick(rng, PAL["rock"]), x, z), rng,
               lump=0.25)


# the Gale Walk's cliffs, running away along the Heights from the left into the middle, dropping toward the gap
RIDGE = [(-17000, 10000, 2600, -1900), (-12500, 12500, 2200, -2400), (-8800, 14200, 1900, -2800),
         (-5600, 15200, 1500, -3000), (-3200, 15800, 1100, -3200), (-1000, 16300, 800, -3350),
         (300, 16800, 700, -3600), (1150, 17400, 600, -3950), (9000, 32000, 3000, -3800),
         # far off, low in the haze on the Mist's horizon
         (-16000, 40000, 5000, -5500), (-6000, 48000, 5000, -6200), (4000, 56000, 6000, -6500), (14000, 50000, 5000, -6000)]
for i, (x_, z_, r_, t_) in enumerate(RIDGE):
    crag(x_, z_, r_, t_, 700 + i)

# THE FAR SPUR, across the gap, in the east arch: the deserters' camp on its back, the signal tower at its tip
SPX, SPZ, SPT = 3500.0, 23500.0, -4300.0
crag(SPX, SPZ, 650, SPT, 801)
crag(SPX + 450, SPZ + 1500, 800, SPT - 500, 802)
crag(SPX - 700, SPZ - 400, 420, SPT - 150, 803)
camp = S.mb()
B.box(camp, (SPX - 60, SPZ - 100, SPT - 200), (1100, 1100, 230), far_col(hexc("#7a7068"), SPX, SPZ))     # its flat back
B.box(camp, (SPX - 700, SPZ - 400, SPT - 350), (700, 600, 220), far_col(hexc("#7a7068"), SPX, SPZ))      # and its tip
for k in range(8):                                                         # the palisade across its near end
    B.box(camp, (SPX - 500 + k * 125, SPZ - 600 + k * 20, SPT - 20), (90, 90, 320 + R.uniform(-40, 40)),
          far_col(hexc("#a08060"), SPX, SPZ, 0.5))
B.tube(camp, [(SPX - 420, SPZ + 150, SPT + 40), (SPX + 380, SPZ + 380, SPT + 40)], [210, 250],
       far_col(hexc("#4a3428"), SPX, SPZ, 0.4), sides=10)                         # the Thistle's overturned hull
B.box(camp, (SPX - 20, SPZ + 265, SPT + 240), (900, 30, 30), far_col(hexc("#8a6a3a"), SPX, SPZ, 0.4), yaw_deg=15)  # its keel
tw = (SPX - 760, SPZ - 380)                                                # the signal tower at the tip
for sx_ in (-70, 70):
    for sz_ in (-70, 70):
        B.tube(camp, [(tw[0] + sx_ * 1.6, tw[1] + sz_ * 1.6, SPT - 140), (tw[0] + sx_, tw[1] + sz_, SPT + 1050)], 20,
               far_col(hexc("#6a4a38"), SPX, SPZ, 0.4), sides=5)
B.box(camp, (tw[0], tw[1], SPT + 1050), (300, 300, 60), far_col(hexc("#6a4a38"), SPX, SPZ, 0.4))
B.box(S.mb("glow"), (tw[0] - 40, tw[1] - 120, SPT + 1110), (90, 20, 90), hexc("#fff2d0"))           # the mirror
B.tube(camp, [(tw[0] + 100, tw[1], SPT + 1050), (tw[0] + 100, tw[1], SPT + 1500)], 10, hexc("#5a4a3a"), sides=4)
B.box(camp, (tw[0] + 200, tw[1], SPT + 1330), (200, 12, 150), hexc("#b8483a"))                        # Alexandrian red
for k in range(4):                                                                                    # smoke
    B.blob(camp, (SPX + 150 + k * 120, SPZ + 350 + k * 60, SPT + 260 + k * 260), (90 + k * 30, 90 + k * 30, 100 + k * 25),
           hazed(hexc("#b8b8b4"), SPX, SPZ, 0.5), R, lump=0.3)

# a few of the Stormroc's birds, wheeling over the Mist in the gap
for k in range(6):
    bx_, bz_, bh_ = R.uniform(-1500, 2500), R.uniform(11000, 16000), R.uniform(-3400, -2200)
    for s in (-1, 1):
        B.tube(far, [(bx_, bz_, bh_), (bx_ + s * 150, bz_, bh_ + 50)], 16, hexc("#3a3a40"), sides=3)

# --------------------------------------------------------------------------- the light shell (seen by the light only)
shell = S.mb("vc", 0, camera=False)
SH = hexc("#3a3430")
B.box(shell, (0, (FRONT + BACK) / 2, F + WALL_TOP), (2 * (EAST + T) + 200, BACK - FRONT + 2 * T + 400, 120), SH)   # the lid
for x0 in np.arange(-(EAST + T) - 100, EAST + T + 100, 125.0):                                              # the front
    lo = F if x0 > AX else float(stair_h(x0 + 125.0)) + 15
    B.box(shell, (x0 + 62.5, FRONT - T / 2 - 10, lo), (125, T, F + WALL_TOP - lo), SH)
B.box(shell, (0, FRONT - 900, F + 600), (6000, 1200, 40), SH)                                                   # shade the sawn front

# --------------------------------------------------------------------------- light
S.sun(direction=(0.55, 0.30, -0.78), energy=7.0, colour=(1.0, 0.92, 0.82), sky="#b7c3cb", sky_strength=0.7)
S.area("Fill", (0, -900, F + 1800), 2200.0, colour=(0.9, 0.92, 1.0), power=3000.0, aim=(0, 0.3, -1))
S.area("Front", (0, FRONT - 1600, -500), 2600.0, colour=(0.8, 0.84, 0.9), power=500.0, aim=(0, 1, 0.3))
import bpy  # noqa: E402

for ob in bpy.data.objects:
    if ob.type == "LIGHT" and ob.name in ("Fill", "Front"):
        ob.visible_camera = False
S.render()

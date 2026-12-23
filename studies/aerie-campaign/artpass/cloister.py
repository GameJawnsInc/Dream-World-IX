"""HG_CLOISTER (31701) -- the Cloister Terraces, the ART PASS: the Burmecians' home under the bell tower.

    py studies/aerie-campaign/artpass/art.py render --room cloister [--spp 160] [--res 100] [--cloud 1]

Same camera (out/cloister/cam.json, checked against the engine before it renders), same ground plan (plans/cloister.py:
the four terraces at 0, 320, 640 and 960, the three flights, the doors, every spot). Only the picture changes. Writes
out/cloister/render_<tag>.npz; ``art.py finish --room cloister`` turns it into the room's art.

The brief (brief/cloister.md) in its own order:
  1. the fog nets (front pieces 10, 11): the kit's nets, each with its gutter and spout
  2. the water's route: the upper net's spout -> the stepped runnel down the east cheek of the flight beside it -> a rill
     across the middle court -> a spout over its lip -> the channel at the foot of the lower wall -> the cistern. The lower
     net's spout falls into the same channel. A third channel drains the upper court's back wall into the runnel's head.
     Moss and fern follow the water and grow nowhere else
  3. the walls: the monks' squared blocks (their frieze of hooded figures in one course of the lower wall), the Burmecians'
     scalloped coping on top, dwarf pines in the joints, all bent east
  4. each terrace's use: the arrival court, cistern and gates; the long net, washing and bedding; the stall, and on the
     upper court's back edge the jars, baskets and cooking place; the training ledge, the spear rack, the tower's door
  5. five of the Nine Bells: 2 in its frame (12), 3 and 4 in niches each side of the tower's door, 5 in the lift gate's
     head (13), 6 on the gale gate's east post (14)
  6. the flags: two lines from the tower to the cliffs (high, over rock: in the plate) and three lower ones that cross in
     front of floor, each its own front piece (17, 18, 19). No red
  7. the Mist on the left: the kit's cloud sea, glowing and unshadowed; three far pinnacles, the jump posts and two pine
     stacks standing IN it (each fades to the Mist's own colour above where it goes in: FEET, kit.mist_fade), vapour
     round their feet, two plumes climbing the west face
  8. the spear rack, a dozen pegs, two spears, a blue strip on each empty peg
  9. the shop (front piece 15): a blue scalloped awning, spears, wrapped goods, a brass scale
 10. the tower's foot: the monks' square work, the Burmecian door cut into it, their bluer stone above

WHAT THE AUDIT DECIDED (occlusion.py on the blockout): everything strung or roofed in the air in front of floor is a front
piece (the three low flag lines, the stall); the cistern's rim hides the feet of a walker behind it, so it is one too
(16); the copings stand 12 above the floor behind them and no more; nothing stands on the front lip but the gate posts;
the west parapet and the pines stand beyond the floor's west end, where no walker can be behind them on screen.
The land is the blockout's (scenes/cloister.py) with its sloped banks made cliffs: a low rock shelf east of the lower and
middle courts (it must stay under the sight line to the Rain Hall's front), tall faces behind and east of the upper two.
The Rain Hall's front is turned 15 degrees toward the camera so its door reads; its door zone has not moved.
"""
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "blockout"))
import hm  # noqa: E402

RM = hm.use_our_rooms()            # our rooms.py is ``rooms``; the village's blockout folder is importable
import bl_block as BB  # noqa: E402  -- the Stage: this room's camera, plan raster and render

sys.path.insert(0, str(HERE))
import kit as K  # noqa: E402
import weather  # noqa: E402

A, B = K.A, K.B
hexc, pick = B.hexc, B.pick
UP = K.UP
sm = K.smooth

# the stronger pass's changes, each with a switch that gives back the fourth pass's (``--slab 0 --form 0 --bell 0 --frieze 0``)
ARGS = {"cloud": 1.0, "slab": 1.0, "form": 1.0, "bell": 1.0, "frieze": 1.0}
_argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for _i in range(0, len(_argv) - 1, 2):
    if _argv[_i].lstrip("-") in ARGS:
        ARGS[_argv[_i].lstrip("-")] = float(_argv[_i + 1])

S = BB.Stage("cloister")
PLN = S.room.plan()                 # the plan module
LOW, MID, UPC, HIGH = PLN.LOW, PLN.MID, PLN.UP, PLN.HIGH
W12, W23, W34, BACK = PLN.W12, PLN.W23, PLN.W34, PLN.BACK
FRONT, WEST, LIFT_X = PLN.FRONT, PLN.WEST, PLN.LIFT_X
TOWER_X, GALE_X, RAIN_X = PLN.TOWER_X, PLN.GALE_X, PLN.RAIN_X
FLIGHTS = ((PLN.FLIGHT_A, LOW, MID), (PLN.FLIGHT_B, MID, UPC), (PLN.FLIGHT_C, UPC, HIGH))
BELL, CISTERN = PLN.BELL, PLN.CISTERN
PIECE = {name: pid for pid, (name, _foot) in S.plan.pieces.items()}
SHELF = 660.0                        # the rock shelf east of the lower and middle courts
MIST = -3400.0
MBS = {}


def mb(mat, piece=0):
    return MBS.setdefault((mat, piece), B.MB())


def none(_mat, _piece=0):
    """Where a builder draws into nothing: what it built is built anew elsewhere, and its stream goes on as it was."""
    return B.MB()


# --------------------------------------------------------------------------- the land
NPZ = S.npz
X0, Z0, CELL = float(NPZ["x0"]), float(NPZ["z0"]), float(NPZ["cell"])
DIST, BASE = NPZ["dist"], NPZ["base"]
EDGE = np.zeros(DIST.shape, np.float32)       # filled in main(): the distance INTO the floor from its edge


def _ij(x, n):
    H, W = DIST.shape
    return (np.clip(((np.asarray(n, float) - Z0) / CELL).astype(int), 0, H - 1),
            np.clip(((np.asarray(x, float) - X0) / CELL).astype(int), 0, W - 1))


def dist_at(x, n):
    i, j = _ij(x, n)
    return DIST[i, j]


def base_at(x, n):
    i, j = _ij(x, n)
    return BASE[i, j]


def drop_side(x, n):
    """West of the terraces, in front of the lower court and past its south-west corner: the cliff falls away."""
    return (x < -2080) | (n < FRONT + 10) | (n < -1950 - 0.875 * (x - LIFT_X) - 20)


# the water's route (plan lines on their floors)
CH_LOW = [(125.0, -1505.0), (1750.0, -1505.0), (1750.0, -1612.0)]                 # the lower court: the wall's foot, to the cistern
CH_MID = [(1178.0, -975.0), (1178.0, -1440.0)]                                    # the middle court: from the runnel to its lip
CH_UP = [(-40.0, 97.0), (1178.0, 97.0), (1178.0, -335.0)]                         # the upper court: the back wall's foot, to the runnel
NET_LO = ((-640.0, W12 + 30), (60.0, W12 + 30))                                   # front piece 10, on the middle court's lip
NET_HI = ((1250.0, W23 + 30), (1750.0, W23 + 30))                                 # front piece 11, on the upper court's lip
RUNNEL_X = 1175.0                                                                 # the east cheek of the flight to the upper court


def damp_at(X, N):
    d = np.minimum.reduce([K.path_dist(X, N, c) for c in (CH_LOW, CH_MID, CH_UP)])
    m = np.clip(1 - (d - 26) / 75.0, 0, 1) * 0.85
    for (a, b) in (NET_LO, NET_HI):
        m = np.maximum(m, 0.7 * ((X > a[0] - 30) & (X < b[0] + 30) & (N > a[1] - 30) & (N < a[1] + 70)))
    (cx, cn), cr = CISTERN
    m = np.maximum(m, 0.7 * np.clip(1 - (np.hypot(X - cx, N - cn) - cr - 10) / 110.0, 0, 1))
    return m * (0.75 + 0.5 * B.fbm(X / 130.0 + 4, N / 130.0, 2, 19))


# where feet go: the ways between the gates, the flights and the doors (the floor is paler along them)
WAYS = [[(-2050, -1750), (-900, -1790), (1300, -2250)], [(-900, -1790), (-900, -1100), (1000, -990), (1000, -310), (2460, -250)],
        [(1000, -310), (-250, -190), (-250, 480), (300, 860)], [(-900, -1100), (-1400, -1000)], [(-250, 480), (-1500, 620)],
        [(1000, -990), (1775, -1050)]]


def edge_at(x, n):
    """How far a floor spot is from the floor's edge (a wall's foot, a lip): corners and wall feet gather dust."""
    i, j = _ij(x, n)
    return EDGE[i, j]


GSTEP = 25.0
GXS = np.arange(-2200.0, 2951.0, GSTEP)
GNS = np.arange(-2425.0, 1251.0, GSTEP)


def build_ground():
    Xg, Ng = np.meshgrid(GXS, GNS)
    D = dist_at(Xg, Ng)
    Hh = base_at(Xg, Ng).astype(float)
    (cx, cn), cr = CISTERN
    stall = (Xg > 1570) & (Xg < 1980) & (Ng > -840) & (Ng < W23 + 30)
    bellr = (Xg < BELL[0] + 260) & (Ng > W23 - 5) & (Ng < -470)
    cis = np.hypot(Xg - cx, Ng - cn) < cr + 20
    Hh[stall], Hh[bellr], Hh[cis] = MID, UPC, LOW
    for wall in (W12, W23, W34):                                  # a node on a wall's line takes the lower floor's height:
        r = int(round((wall - GNS[0]) / GSTEP))                  # the step is then just behind the wall's face
        Hh[r] = np.minimum(Hh[r - 1], Hh[r + 1])
    shelf = (Xg > 2345) & (Ng < -690) & (D > 60)
    Hh[shelf] = (SHELF + 26 * (B.fbm(Xg / 260.0, Ng / 260.0, 3, 3) - 0.5) * 2 + 0.06 * (Xg - 2300))[shelf]
    keep = ((D <= 300) & ~drop_side(Xg, Ng)) | (D <= 30) | stall | bellr | cis | shelf
    for ((a, b), _h0, _h1) in FLIGHTS:                            # the flights are built as steps (kit.stair)
        keep &= ~((np.abs(Xg - a[0]) < 199) & (Ng > a[1] + 1) & (Ng < b[1] - 1))
    pav = np.clip(1 - (D - 25) / 30.0, 0, 1)
    pav = np.where(stall | bellr, 1.0, pav)
    ways = np.minimum.reduce([K.path_dist(Xg, Ng, w) for w in WAYS])
    worn = np.clip(1 - (ways - 60) / 190.0, 0, 1) * (0.6 + 0.8 * B.fbm(Xg / 210.0, Ng / 210.0 + 7, 2, 23))
    gr = B.fbm(Xg / 160.0 + 11, Ng / 160.0, 3, 29)
    grime = np.clip((gr - 0.5) * 3.0, 0, 1) * (1 - worn) + 0.6 * np.clip(1 - (edge_at(Xg, Ng) - 20) / 110.0, 0, 1)
    col = K.floor_colour(Xg, Ng, damp=damp_at(Xg, Ng) * pav, worn=worn, grime=grime)
    rock = K.lerp(hexc("#bcb5a7"), hexc("#a49c91"), B.fbm(Xg / 300.0 + 9, Ng / 300.0, 3, 5)[..., None])
    col = K.lerp(rock, col, pav[..., None])
    V = np.stack([Xg, Ng, Hh], -1).reshape(-1, 3)
    W, Hn = len(GXS), len(GNS)
    idx = np.arange(W * Hn).reshape(Hn, W)
    q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1)
    kq = keep[:-1, :-1] & keep[:-1, 1:] & keep[1:, 1:] & keep[1:, :-1]
    A.add_quads(mb("paving"), V, col.reshape(-1, 3), q[kq], uv=np.stack([pav.ravel(), (0.6 * np.clip(worn, 0, 1)).ravel()], -1), smooth=True)


def edge_distance():
    """The distance into the walkable floor from its edge, on the plan's raster (a brute-force two-pass chamfer in numpy)."""
    m = np.asarray(NPZ["mask"], bool)
    d = np.where(m, 1e6, 0.0).astype(np.float32)
    for _ in range(2):
        for ax in (0, 1):
            for sh in (1, -1):
                for k in range(1, 14):                          # reach 13 cells = 130 units
                    d = np.minimum(d, np.roll(d, sh * k, axis=ax) + k * CELL)
    return d


def s_near(face, x, n):
    return float(face.s[int(np.argmin(np.hypot(face.line[:, 0] - x, face.line[:, 1] - n)))])


def slabs(st, notch=0.08, cut=40.0, bevel=6.0, rough=10.0):
    """The same bedding (the same beds, joints and colours: nothing more is drawn from its stream) with each bed's face
    square: no lean back, no undercut swelling over its lower quarter, no worn round top, only a narrow ``notch`` (share
    of the bed) ``cut`` deep at its foot and a small ``bevel`` at its top, and less ``rough``. With the village's profile
    the back wall read in the game as stacked pillows and the lip under the lower court as rounded rolls. (The Lift
    Landing's ``slabs()``, copied, not imported; the stronger pass. ``--slab 0`` gives the rolls back.)"""
    if ARGS["slab"] <= 0:
        return st
    base = type(st)

    class Slabs(base):
        def offset(self, X, H):
            X, H = np.broadcast_arrays(np.asarray(X, float), np.asarray(H, float))
            k, p = self.bed(X, H)
            fb = self.B.fbm
            o = self.out[k] - cut * (1 - sm(p / notch)) - bevel * sm((p - 0.9) / 0.1)
            jd, blk, dep = self._joints(X, H, k, p)
            o = o + blk - self.jd * dep * np.clip(1 - jd / self.jw, 0, 1) ** 1.5
            return o + rough * (fb(X / 110.0 + self.seed, H / 110.0, 4, 77) - 0.5) + 4.0 * (fb(X / 33.0, H / 33.0 + self.seed, 2, 5) - 0.5)
    st.__class__ = Slabs
    return st


def own_strata(rng, line, foot, top, corner, step=18.0):
    """The bedding ``kit.cliff`` would make for itself from ``rng`` (the same call at the same point of the stream), so a
    face that took the default can be given ``slabs()`` with every later draw as it was."""
    P, s = K._round_line(line, step, corner)
    ft = np.asarray(foot(P[:, 0], P[:, 1]) if callable(foot) else foot, float)
    tp = np.asarray(top(P[:, 0], P[:, 1]) if callable(top) else top, float)
    return K.strata(rng, float(np.max(tp)) - float(np.min(ft)), float(s[-1]))


def build_cliffs():
    rng = np.random.default_rng(317011)
    # the low face east of the lower and middle courts, up to the shelf
    K.cliff(mb, rng, [(2285, -2480), (2285, -700)], lambda x, n: np.where(n < W12, LOW, MID) - 12.0,
            SHELF + 24, side="left", batter=0.10, relief=42.0, facets=(240.0, 700.0), corner=40.0, lichen=0.5, streaks=0.7, pin_top=150.0,
            st=slabs(K.strata(rng, 720.0, 1900.0, out=(-26.0, 32.0), band=(110.0, 260.0))))
    # the tall faces: east of the shelf, behind the Rain Hall's front, north of the upper court, behind the high ledges.
    # (The stronger pass: square slabs, slabs(). In the game the wall over the tower's foot was a stack of pillows)
    line = [(2800, -2480), (2800, -760), (2880, -600), (2690, 150), (2570, 310), (1500, 320), (1480, 1070), (-2110, 1070)]
    foot2 = lambda x, n: np.where((n > 500) & (x < 1700), HIGH, np.where(n < -700, SHELF, UPC)) - 12.0  # noqa: E731
    f2 = K.cliff(mb, rng, line, foot2, 3000.0,
                 side="left", batter=0.15, benches=(1620.0, 2330.0), bench_w=(120.0, 300.0), relief=85.0, facets=(340.0, 900.0),
                 corner=110.0, lichen=0.45, streaks=0.6, st=slabs(own_strata(rng, line, foot2, 3000.0, 110.0)))
    # below the lower court's lip: the south-west face in the sun, the front face, cooling toward the Mist
    line3 = [(-2135, -1480), (-2135, -1975), (-1722, -2335), (2305, -2335)]
    K.cliff(mb, rng, line3, MIST + 420.0, -4.0, side="right", hang=True,
            batter=0.12, benches=(-420.0, -980.0), bench_w=(60.0, 180.0), relief=65.0, facets=(300.0, 800.0), corner=50.0,
            shade=(-40.0, -900.0, 0.5), mist=K.mist_fade(MIST), lichen=0.3, streaks=0.5,
            st=slabs(own_strata(rng, line3, MIST + 420.0, -4.0, 50.0)))
    # the lower court's edge: a course of the monks' stone on the natural lip
    K.masonry(mb, rng, (-2128, -1972), (-1716, -2333), -82.0, -2.0, course=(76.0, 84.0), lichen=0.4)
    K.masonry(mb, rng, (-1716, -2333), (2305, -2333), -82.0, -2.0, course=(76.0, 84.0), lichen=0.4)
    K.kerb(mb, rng, (-2128, -1972), (-1716, -2333), LOW + 2.0, inner=70.0, outer=6.0)
    K.kerb(mb, rng, (-1716, -2333), (2305, -2333), LOW + 2.0, inner=64.0, outer=6.0)
    # (the scale pass: 76 in radius it hung 39 out over the wall's corner, a melted lip)
    B.lathe(mb("dressed"), [(47.0, -10.0), (47.0, 2.5)], (-1716.0, -2296.0, LOW), hexc("#c0b9ab"), segs=18, close_top=True)   # the corner's slab
    return f2


# --------------------------------------------------------------------------- the walls of two ages, the flights
def _figure(mb_, o, right, up, out, w, h, colour, rel=5.0):
    """One of the monks' worn hooded figures for the lower wall's frieze (the stronger pass; drawn in place of
    ``kit._hooded`` for this room only, which draws nothing from the stream). The kit's is a pointed hood over sloped
    shoulders in the block's own colour: at the game's size, 10 pixels high, the frieze read as a row of carved points.
    Here each figure stands in a sunk panel a third darker, the hood is round over a head on square shoulders, the
    robe widens to its foot, and the face is a deeper shadow: a lighter figure on dark ground."""
    if ARGS["frieze"] <= 0:
        return K._hooded_kit(mb_, o, right, up, out, w, h, colour, rel)
    pw = 0.62 * w                                                # the panel: as wide as the figure's slot, sunk into the block
    pv = [o - right * pw + out * 0.6, o + right * pw + out * 0.6, o + right * pw + up * 1.02 * h + out * 0.6, o - right * pw + up * 1.02 * h + out * 0.6]
    mb_.add(pv, colour * 0.66, quads=[(0, 1, 2, 3)], smooth=False)
    prof = np.array([(-0.44, 0.0), (-0.40, 0.36), (-0.36, 0.55), (-0.24, 0.62), (-0.24, 0.72), (-0.2, 0.84), (-0.11, 0.94), (0.0, 0.97),
                     (0.11, 0.94), (0.2, 0.84), (0.24, 0.72), (0.24, 0.62), (0.36, 0.55), (0.40, 0.36), (0.44, 0.0)])
    P = o + right * (prof[:, 0:1] * w) + up * (prof[:, 1:2] * h)
    k = len(P)
    rr = rel * 1.6
    v = np.vstack([P + out * rr, P, [o + up * 0.45 * h + out * rr]])
    mb_.add(v, colour * 1.04, tris=[(i, i + 1, 2 * k) for i in range(k - 1)], quads=[(k + i, k + i + 1, i + 1, i) for i in range(k - 1)],
            smooth=False)
    f = o + up * 0.78 * h + out * (rr + 1.0)                     # the face, deep in the hood
    mb_.add([f - right * 0.12 * w, f - up * 0.12 * h, f + right * 0.12 * w, f + up * 0.1 * h], colour * 0.45, quads=[(0, 1, 2, 3)])


def build_walls():
    rng = np.random.default_rng(317012)
    if not hasattr(K, "_hooded_kit"):
        K._hooded_kit = K._hooded
    K._hooded = _figure                                          # the frieze's figures (kit.masonry draws them through this name)
    walls = ((W12, LOW, MID, -2085.0, 2305.0, PLN.FLIGHT_A[0][0]), (W23, MID, UPC, -2085.0, 2330.0, PLN.FLIGHT_B[0][0]),
             (W34, UPC, HIGH, -2085.0, 1485.0, PLN.FLIGHT_C[0][0]))
    wet = {W12: [(NET_LO[0][0] - 40, NET_LO[1][0] + 30, 1.0), (60.0, 190.0, 1.0), (RUNNEL_X - 60, RUNNEL_X + 60, 1.0)],
           W23: [(NET_HI[0][0] - 40, NET_HI[1][0] + 40, 1.0)], W34: [(350.0, 460.0, 1.0)]}
    for (wn, lo, hi, x0, x1, gx) in walls:
        n = wn - 8.0
        for (xa, xb) in ((x0, gx - 200.0), (gx + 200.0, x1)):
            damp = [(max(a, xa) - xa, min(b, xb) - xa, s) for (a, b, s) in wet[wn] if b > xa and a < xb]
            carve = (1, 60.0, xb - xa - 60.0) if wn == W12 else None      # the monks' frieze, in the lower wall
            K.masonry(mb, rng, (xa, n), (xb, n), lo - 6.0, hi - 16.0, damp=damp, carve=carve)
            K.scallop_coping(mb, rng, (xa, n), (xb, n), hi + 12.0, back=36.0)
    # moss down the faces where water runs over them
    for (x, wn, hi, ln, w) in ((-590, W12, MID, 210, 60), (-450, W12, MID, 300, 130), (-300, W12, MID, 150, 60), (-170, W12, MID, 280, 140),
                               (-40, W12, MID, 190, 70), (125, W12, MID, 300, 70), (RUNNEL_X, W12, MID, 300, 80), (1300, W23, UPC, 250, 90),
                               (1440, W23, UPC, 280, 130), (1560, W23, UPC, 180, 70), (405, W34, HIGH, 300, 70)):
        K.moss_streak(mb, rng, (x, wn - 24.0, hi - 62.0), ln, w, (0.0, -1.0), density=1.3)
    # dwarf pines in the joints, every one bent east, none standing above its wall's lip
    for (x, wn, lo) in ((-1560, W12, LOW), (1420, W12, LOW), (-1180, W23, MID), (520, W34, UPC), (-1320, W34, UPC)):
        K.bent_pine(mb, rng, (x, wn - 20.0, lo + rng.uniform(90, 130)), rng.uniform(120, 150), lean=0.9, boughs=3)
    for ((a, b), h0, h1) in FLIGHTS:
        K.stair(mb, rng, a, b, h0, h1, 150.0, cheek=(50.0, 44.0), cheek_cap=h1 + 12.0, base=h0 - 40.0)
    # the stair down to the Gale Walk (south, toward the camera) and the one down to the lift (west)
    K.stair(mb, rng, (GALE_X, -3080.0), (GALE_X, FRONT - 34.0), -470.0, 0.0, 200.0, cheek=(50.0, 44.0), base=-1500.0)
    # its cheeks one stone each (third polish pass): on the 1500 deep base, a cheek block per step read as a fluted block
    K.stair(mb, rng, (LIFT_X - 820.0, -1750.0), (LIFT_X - 36.0, -1750.0), -520.0, 0.0, 170.0, cheek=(46.0, 44.0), base=-1500.0,
            one_cheek=True)
    # and that one stone's south flank (1,000 of it in the picture's corner, a blank brown sheet) laid in the monks' courses
    # (the scale pass): a wall of them as wide as the flight, less the blocks that would stand over its stepped top
    tmp, x0, x1, k = B.MB(), LIFT_X - 820.0, LIFT_X - 36.0, 8
    K.masonry(lambda _m, _p=0: tmp, np.random.default_rng(3170121), (x0, -1967.0), (x1, -1967.0), -1500.0, 60.0, course=(96.0, 140.0), block=(150.0, 330.0), lichen=0.0)
    V, C = tmp.V[1].reshape(-1, 8, 3), tmp.C[1].reshape(-1, 8, 3)
    step = np.clip(((V[..., 0].min(1) - x0) / (x1 - x0) * k + 0.02).astype(int), 0, k - 1)
    V, C = V[(ok := V[..., 2].max(1) < -520.0 + 520.0 * (step + 0.5) / k + 44.0)], C[ok]
    face = np.array([(4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    mb("dressed").add(V.reshape(-1, 3), C.reshape(-1, 3), quads=(face[None] + 8 * np.arange(len(V))[:, None, None]).reshape(-1, 4), smooth=False)


# --------------------------------------------------------------------------- the water: nets, runnel, channels, cistern
def build_water():
    rng = np.random.default_rng(317013)
    # the nets' falls are drawn here, 16 wide (the kit's 5 was a hairline at the game's size: second polish pass)
    for (a, b), z, end, to, fall, key in ((NET_LO, MID, "b", (125.0, W12 - 52.0), 345.0, "fognet_lo"),
                                          (NET_HI, UPC, "a", (RUNNEL_X + 3, W23 + 6.0), 140.0, "fognet_hi")):
        out = K.fog_net(mb, rng, a, b, z, bays=2, spout=end, spout_to=to, fall=0.0, piece=PIECE[key])
        K.water_fall(mb, rng, out["mouth"] - UP * 4, fall, width=16.0, piece=PIECE[key])
    for (a, b), z in ((NET_LO, MID), (NET_HI, UPC)):               # moss and fern at each net's foot
        K.moss_line(mb, rng, [(a[0], a[1] + 26, z), (b[0], b[1] + 26, z)], width=34.0, density=1.4, ferns=0.5, fern_size=(34.0, 56.0))
    # the stepped runnel down the east cheek of the flight to the upper court (its basins sit on the cheek's own steps)
    K.runnel(mb, rng, (RUNNEL_X, -350.0, 692.0), (RUNNEL_X, -950.0, 372.0), steps=5, width=50.0)
    K.channel(mb, rng, [(x, n, UPC) for (x, n) in CH_UP], width=60.0, moss=0.7, ferns=0.25)     # 60, not the kit's 46: the
    K.channel(mb, rng, [(x, n, MID) for (x, n) in CH_MID], width=60.0, moss=0.8, ferns=0.3)     # water's own line reads
    K.channel(mb, rng, [(x, n, LOW) for (x, n) in CH_LOW], width=60.0, moss=0.8, ferns=0.3)
    # the spouts: out of the high ledges' wall into the upper channel; over the middle court's lip into the lower one
    bs = B.pick(rng, K.BUR_STONE, 1, 0.04)[0]
    for (x, wn, z, fall) in ((405.0, W34, HIGH - 120.0, 108.0), (RUNNEL_X, W12, MID - 6.0, 300.0)):
        A.box(mb("dressed"), (x, wn - 46.0, z), (44.0, 76.0, 30.0), bs)
        K.water_fall(mb, rng, (x, wn - 86.0, z - 6.0), fall, width=18.0)
    # the cistern: the monks' ring, full and dark, a dipper, jars round it (front piece: its rim hides a walker's feet)
    p = PIECE["cistern"]
    (cx, cn), cr = CISTERN
    A.stone_ring(B, mb, rng, (cx, cn, LOW), cr - 50.0, cr, -10.0, 108.0, n=14, colours=K.MONK_STONE, piece=p, mat="dressed",
                 jitter=(3.0, 0.008))
    th = np.linspace(0, 2 * math.pi, 25)[:-1]
    disc = np.vstack([[(cx, cn, 92.0)], np.stack([cx + np.cos(th) * (cr - 46), cn + np.sin(th) * (cr - 46), np.full(24, 92.0)], -1)])
    mb("water", p).add(disc, hexc("#22343c"), tris=[(0, 1 + k, 1 + (k + 1) % 24) for k in range(24)])
    B.tube(mb("wood", p), [(cx - 120, cn - 150, 104), (cx + 60, cn + 30, 150)], 7.0, pick(rng, K.POLE, 1, 0.05)[0], sides=5)   # the dipper
    B.lathe(mb("bronze", p), [(4, 0), (26, 10), (30, 30)], (cx + 70, cn + 38, 130), hexc("#b08a3a"), segs=10)
    for (dx, dn, h, lid) in ((-232, -70, 150, True), (-190, -160, 118, False), (-75, -235, 132, True), (238, -40, 126, False)):
        K.jar(mb, rng, (cx + dx, cn + dn, LOW), h=h, lid=lid, piece=p)
    ang = np.linspace(math.radians(20), math.radians(160), 9)
    K.moss_line(mb, rng, [(cx + math.cos(a) * (cr + 14), cn + math.sin(a) * (cr + 14), LOW) for a in ang], width=20.0, density=1.6, ferns=0.4,
                fern_size=(30.0, 50.0))


# --------------------------------------------------------------------------- the tower's foot, the Rain Hall's front
def build_tower():
    rng = np.random.default_rng(317014)
    tx, tn, hw = TOWER_X, BACK + 30.0, 580.0
    A.box(mb("dressed"), (tx, tn + 420.0, HIGH + 900.0), (2 * hw - 20, 820.0, 2200.0), hexc("#a49c91"))            # its body
    K.masonry(mb, rng, (tx - hw, tn), (tx + hw, tn), HIGH - 20.0, HIGH + 880.0, course=(96.0, 132.0), block=(130.0, 280.0), lichen=0.5)
    # its plinth. (The scale pass: it ran on across the doorway, a wall 170 high in the opening of the tower's door. Now it
    # stops at the door's jambs; its first random numbers are still drawn, into nothing)
    K.masonry(none, rng, (tx - hw - 40, tn - 38.0), (tx + hw + 40, tn - 38.0), HIGH - 20.0, HIGH + 150.0, course=(80.0, 90.0), lichen=0.6)
    pc = pick(rng, K.MONK_STONE, 1, 0.04)[0] * 1.06
    pr = np.random.default_rng(3170141)
    for xa, xb in ((tx - hw - 40, tx - 215.0), (tx + 215.0, tx + hw + 40)):
        K.masonry(mb, pr, (xa, tn - 38.0), (xb, tn - 38.0), HIGH - 20.0, HIGH + 150.0, course=(80.0, 90.0), lichen=0.6)
        A.box(mb("dressed"), ((xa + xb) / 2, tn - 10.0, HIGH + 160.0), (xb - xa, 64.0, 22.0), pc)
    # the Burmecians' work over the monks': the string course, their bluer stone above it, the door, the bell niches
    K.scallop_coping(mb, rng, (tx - hw, tn), (tx + hw, tn), HIGH + 880.0, lobe=74.0, proud=30.0, back=10.0)
    K.masonry(mb, rng, (tx - hw + 30, tn + 4.0), (tx + hw - 30, tn + 4.0), HIGH + 880.0, HIGH + 1700.0, age="bur")
    # (24 out from the wall, not 12: the wall's lichen stood through the dark of the doorway, white specks in it)
    K.bur_door(mb, rng, (tx, tn - 24.0, HIGH), (0.0, -1.0), width=400.0, height=680.0, open_deg=72.0, lamp=False)
    K.lamp_niche(mb, rng, (tx, tn - 4.0, HIGH + 902.0), (0.0, -1.0))
    for sx, _nr in ((-1, 3), (1, 4)):                               # bells 3 and 4
        c = (tx + sx * 385.0, tn - 4.0, HIGH + 270.0)
        K.keel_arch(mb, rng, c, (0.0, -1.0), 290.0, 430.0, jamb=42.0, depth=60.0, fill=hexc("#191b24"))
        A.box(mb("dressed"), (c[0], c[1] - 40.0, c[2] - 14.0), (380.0, 110.0, 28.0), pick(rng, K.BUR_STONE, 1, 0.04)[0] * 1.05)
        K.bell(mb, rng, (c[0], tn - 62.0, c[2] + 410.0), mouth=236.0)
    # a few cushion plants along the plinth's foot, a jar and a bedroll by the door
    K.cushions(mb, rng, [(tx + dx, tn - 62.0, HIGH) for dx in (-560, -470, 300, 520, 585)], size=(14.0, 30.0))
    K.jar(mb, rng, (tx + 300.0, tn - 80.0, HIGH), h=128.0, lid=True)
    K.bedroll(mb, rng, (tx - 330.0, tn - 84.0, HIGH), yaw=0.2)


RAIN_C = (2605.0, -250.0)                                            # the door's middle on the Rain Hall's front
RAIN_OUT = (-math.cos(math.radians(15.0)), -math.sin(math.radians(15.0)))


def build_rainhall():
    rng = np.random.default_rng(317015)
    out = np.array([RAIN_OUT[0], RAIN_OUT[1], 0.0])
    al = np.cross(UP, out)                                           # to the viewer's right (south-south-east)
    c = np.array([RAIN_C[0], RAIN_C[1], 0.0])
    a, b = c - al * 390.0, c + al * 390.0
    top = UPC + 1160.0
    Rm = np.stack([al, out, UP], -1)
    A.box(mb("dressed"), c - out * 170.0 + UP * (UPC + 560.0), (780.0, 330.0, 1230.0), B.pick(rng, K.BUR_STONE, 1, 0.03)[0] * 0.9, R=Rm)
    K.masonry(mb, rng, a[:2], b[:2], UPC - 20.0, top, age="bur")
    K.scallop_coping(mb, rng, (a - al * 30)[:2], (b + al * 30)[:2], top + 34.0, lobe=86.0, proud=44.0, back=120.0)
    fr = K.bur_door(mb, rng, c + out * 8.0 + UP * UPC, RAIN_OUT, width=420.0, height=720.0, open_deg=74.0)
    for sx in (-1, 1):                                              # pilasters, each with a teardrop finial
        pc = c + al * sx * 363.0 + out * 26.0                       # (the scale pass: at 345 and 70 wide they cut into the arch's shoulders)
        A.box(mb("dressed"), pc + UP * (UPC + 500.0), (54.0, 52.0, 1040.0), B.pick(rng, K.BUR_STONE, 1, 0.04)[0] * 1.06, R=Rm)
    # the rain: a row of carved drops over the door, in their darker blue stone
    dk = hexc("#5d7684")
    lamp_top = UPC + 720.0 + 91.0 + 55.0 + 190.0
    for k in range(7):
        u = (k - 3) / 3.0
        p = c + al * u * 250.0 + out * 12.0 + UP * (lamp_top + 30.0 - 60.0 * abs(u) + (18.0 if k % 2 else 0.0))
        K.pads(mb("dressed"), [p], 22.0, 7.0, out, dk * (0.9 + 0.1 * (k % 2)), rng, lump=0.05, rings=5, segs=8)
        mb("dressed").add([p + UP * 20, p - al * 12 + UP * 2, p + UP * 62 + out * 3, p + al * 12 + UP * 2], dk * 0.95, quads=[(0, 1, 2, 3)])
    # the porch: what the people have left by their door
    K.basket(mb, rng, tuple(c + al * 300.0 + out * 70.0 + UP * UPC), full=hexc("#c8b27a"))
    K.jar(mb, rng, tuple(c - al * 300.0 + out * 64.0 + UP * UPC), h=140.0)
    return fr


# --------------------------------------------------------------------------- the bells' frame and gates
def build_bells():
    rng = np.random.default_rng(317016)
    K.bell_frame(mb, rng, (BELL[0], BELL[1], UPC), span=400.0, height=820.0, mouth=300.0, piece=PIECE["bellframe"])   # bell 2
    # the lift gate (bell 5 in its head): the kit's keel arch, free-standing, a little tile roof on it
    p = PIECE["liftgate"]
    g = (LIFT_X - 40.0, -1750.0, LOW)
    # (the scale pass: 860 high, was 820, and the bell 184 across the mouth, as the Lift Landing hangs the same bell 5, was
    # 200: its lip is 655 over the step, clear of a hat; it was 596, its clapper 560, over people of 530)
    K.keel_arch(mb, rng, g, (1.0, 0.0), 440.0, 860.0, jamb=86.0, depth=46.0, reveal=120.0, fill_to=1000.0, piece=p)   # open: the Mist shows through
    K.tile_cap(mb, rng, (g[0] - 36.0, g[1], 995.0), (84.0, 320.0), 150.0, box=6.0, scale=30.0, piece=p)
    # bell 5 hangs in the band's east face, not 30 behind the wall's: this camera sees the gate from the south-east along
    # its opening, and in the game the north jamb's reveal hid all but the bell's west edge (the stronger pass)
    K.bell(mb, rng, (g[0] + (36.0 if ARGS["bell"] > 0 else -30.0), g[1], 853.0), mouth=184.0, piece=p)
    # the gale gate (bell 6 on its east post): two posts of the monks' stone under the Burmecians' caps
    p = PIECE["galegate"]
    for sx in (-1, 1):
        x, n = GALE_X + sx * 320.0, FRONT - 30.0
        z = -30.0
        while z < 430.0:
            h = rng.uniform(96, 128)
            A.box(mb("dressed", p), (x, n, z + h / 2), (112.0 + rng.uniform(-6, 6), 112.0 + rng.uniform(-6, 6), h - 3),
                  pick(rng, K.MONK_STONE, 1, 0.07)[0])
            z += h
        K.tile_cap(mb, rng, (x, n, z - 2.0), 86.0, 170.0, box=5.0, scale=20.0, piece=p)
    x, n = GALE_X + 320.0, FRONT - 30.0
    pole = pick(rng, K.POLE, 1, 0.05)[0]
    # (its gallows stands on the post's east side: west of it, the bell hung in front of the cistern on screen)
    B.tube(mb("wood", p), [(x + 64, n, 60), (x + 64, n, 760)], [14, 11], pole, sides=7, rng=rng)
    B.tube(mb("wood", p), [(x + 64, n, 742), (x + 250, n, 742)], 10.0, pole * 0.95, sides=6, rng=rng)
    B.tube(mb("wood", p), [(x + 64, n, 610), (x + 190, n, 738)], 7.0, pole * 0.9, sides=5, rng=rng)
    for zz in (150.0, 380.0):
        B.tube(mb("rope", p), [(x + 64, n, zz - 10), (x + 64, n, zz + 10)], 17.0, K.col("rope_pale") * 0.8, sides=7, cap=False)
    K.bell(mb, rng, (x + 232.0, n, 733.0), mouth=210.0, piece=p)


# --------------------------------------------------------------------------- the shop, the spear rack, refugee life
def build_stall():
    rng = np.random.default_rng(317017)
    p = PIECE["stall"]
    x0, x1, n0, n1, z = 1596.0, 1956.0, -818.0, -672.0, MID
    w = mb("wood", p)
    A.box(mb("stone", p), ((x0 + x1) / 2, n0 + 50, z + 131), (x1 - x0 - 12, 86, 262), hexc("#2a1c16"))
    xs = np.arange(x0 + 26, x1 - 10, 56)
    B.planks(w, np.stack([xs, np.full(len(xs), n0), np.full(len(xs), z)], -1), UP, (1, 0, 0), 270 + rng.uniform(-8, 6, len(xs)), 52, 14,
             pick(rng, K.POLE + A.WOOD_GREY, len(xs), 0.08), rng=rng)
    B.planks(w, (x0 - 22, n0 + 34, z + 282), (1, 0, 0), (0, 1, 0), x1 - x0 + 44, 128, 18, pick(rng, K.POLE, 1, 0.05)[0] * 0.92, rng=rng)
    tops = {}
    for sx, x in ((-1, x0 - 6), (1, x1 + 6)):
        # a low awning, over the goods and not over people: its back edge stands 180 above the upper court behind it. (The
        # first one stood 370 above: from the Rain Hall's door the player arrived with his legs behind it, seen in the game.)
        # Its front edge 470, not 430, and shallower scallops: the camera's 28 degrees saw the goods only under the lobes
        # (second polish pass; the back edge has not moved)
        # THE SCALE PASS: a person is 530, and the awning hung at 390 to 500: over the wares, at a customer's chin. Its west
        # end now stands 580 in front and 615 behind, clear of whoever sells there, and it falls to the east, 485 and the
        # same 500 behind: only that corner is in front of the Rain Hall's door in the picture. Its sag and its scallops are less
        for sn, (n, h) in ((-1, (n0 - 8, 580.0 if sx < 0 else 485.0)), (1, (n1, 615.0 if sx < 0 else 500.0))):
            B.tube(w, [(x, n, z - 20), (x, n, z + h + 26)], [16, 13], pick(rng, K.POLE, 1, 0.06)[0] * 0.85, sides=7, rng=rng)
            tops[(sx, sn)] = np.array([x, n, z + h])
    pick(rng, K.POLE, 1, 0.06)                                     # (the flag line's own pole stood here: the awning's front post is as tall now)
    B.tube(B.MB(), [(x0 - 6, n0 - 8, z + 400), (x0 - 6, n0 - 8, z + 628)], [12, 9], hexc("#808080"), sides=6, rng=rng)
    # the awning: Burmecian blue in two tones, sagging between its posts, its front edge cut in scallops
    k, blues = 10, (hexc(K.PAL["bur_blue"]), hexc("#3d74a6"))
    for i in range(k):
        f0, f1 = i / k, (i + 1) / k
        V = []
        for fy in np.linspace(0, 1, 6):
            for f in (f0, f1):
                back = tops[(-1, 1)] * (1 - f) + tops[(1, 1)] * f
                front = tops[(-1, -1)] * (1 - f) + tops[(1, -1)] * f
                V.append(back * (1 - fy) + front * fy + np.array([0, -24 * fy, 0]) - UP * 22 * math.sin(math.pi * f) * (0.35 + fy))
        V = np.array(V)
        c = blues[i % 2] * rng.uniform(0.94, 1.05)
        mb("cloth", p).add(V, c, quads=[(j * 2, j * 2 + 1, j * 2 + 3, j * 2 + 2) for j in range(5)])
        e = V[-2:]
        th = np.linspace(0, math.pi, 6)
        lobe = (e[0] + e[1]) / 2 + (e[1] - e[0])[None, :] * (-np.cos(th) / 2)[:, None] - UP * (np.sin(th) * 26)[:, None]
        mb("cloth", p).add(np.vstack([lobe, [(e[0] + e[1]) / 2]]), c * 0.95, tris=[(j, j + 1, 6) for j in range(5)])
    # on the counter: wrapped goods, a brass scale; against the wall: spears for sale
    top = z + 300                                                  # (the counter: 286 before the scale pass)
    for (dx, r, cc) in ((40, (42, 30, 24), "#d9cfb6"), (118, (30, 26, 30), "#7f9a6e"), (190, (46, 30, 20), "#35689a"), (250, (26, 24, 26), "#c8b27a")):
        B.blobs(mb("cloth", p), [(x0 + dx, n0 + 40, top + r[2] * 0.6)], r, hexc(cc), rng, lump=0.12)
    sx_ = x1 - 52
    brass = hexc(K.PAL["brass"])
    B.tube(mb("bronze", p), [(sx_, n0 + 40, top), (sx_, n0 + 40, top + 96)], 4.5, brass, sides=5)
    B.tube(mb("bronze", p), [(sx_ - 46, n0 + 40, top + 90), (sx_ + 46, n0 + 40, top + 96)], 3.5, brass, sides=5)
    for d, zz in ((-46, 90), (46, 96)):
        B.tube(mb("bronze", p), [(sx_ + d, n0 + 40, top + zz), (sx_ + d, n0 + 40, top + zz - 52)], 1.4, brass * 0.8, sides=3, cap=False)
        B.lathe(mb("bronze", p), [(3, 0), (24, 5), (27, 12)], (sx_ + d, n0 + 40, top + zz - 60), brass, segs=10)
    for kk in range(4):                                             # spears for sale, leaning on the wall beside the stall
        x = x1 + 34 + kk * 30
        B.tube(w, [(x, n1 - 30, z), (x + 14, n1 + 6, z + 610)], 6.5, pick(rng, K.POLE, 1, 0.06)[0], sides=5, rng=rng)
        B.lathe(mb("metal", p), [(2, -8), (13, 0), (9, 24), (1, 64)], (x + 15, n1 + 7, z + 612), hexc("#8f949c"), segs=6)
    K.basket(mb, rng, (x0 + 44, n1 - 44, z), full=hexc("#b89a6a"), piece=p)
    A.crate(B, mb, rng, (x0 + 160, n1 - 50, z), 96.0, yaw=0.2, piece=p, colours=K.POLE)
    K.jar(mb, rng, (x0 + 262, n1 - 46, z), h=120.0, piece=p)


def build_rack():
    """The spear rack beside Sir Corvin's ledge: room for a dozen, holding two, a blue strip tied to each empty peg."""
    rng = np.random.default_rng(317018)
    xc, n, z = -1600.0, BACK - 36.0, HIGH
    w = mb("wood")
    wood = pick(rng, K.PINE_BARK, 1, 0.05)[0] * 1.15
    for x in (xc - 420, xc + 420):
        B.tube(w, [(x, n, z - 20), (x, n, z + 590)], [20, 17], wood, sides=7, rng=rng)
    for hh in (190.0, 500.0):
        B.planks(w, (xc - 446, n - 14, z + hh), (1, 0, 0), UP, 892, 46, 22, wood * 1.08, rng=rng)
    for k in range(12):
        x = xc - 385 + k * 70
        B.tube(w, [(x, n - 22, z + 505), (x, n - 62, z + 512)], 6.0, wood * 0.9, sides=5, rng=rng)
        if k in (4, 9):                                              # the two spears left
            B.tube(w, [(x + 18, n - 70, z), (x + 20, n - 40, z + 640)], 7.0, pick(rng, K.POLE, 1, 0.05)[0], sides=5, rng=rng)
            B.lathe(mb("metal"), [(2, -8), (14, 0), (9, 26), (1, 70)], (x + 20, n - 40, z + 642), hexc("#8f949c"), segs=6)
        else:
            K.blue_rag(mb, rng, (x, n - 60, z + 508), length=170.0, width=36.0, tails=1)   # 120 x 24 was a thin line at game size


def build_life(f2):
    """What people who fled with what they could carry have set down: washing and bedding on the middle court, jars,
    baskets and a cooking place along the upper court's back edge (behind every walker), bedrolls by the walls."""
    rng = np.random.default_rng(317019)
    # the washing: a line along the upper court's wall, behind anyone on the middle court. (The scale pass: it hung at 286,
    # a person's hip, to stay under the upper court's lip; now at 335, his shoulder (higher, it ran into the flags), and since its cloths stand in front
    # of that court's edge it is a front piece, 20)
    zl, p = MID + 335.0, PIECE["washing"]
    for x in (150.0, 790.0):
        B.tube(mb("wood", p), [(x, W23 - 96, MID - 10), (x, W23 - 40, zl + 14)], 8.5, pick(rng, K.POLE, 1, 0.05)[0], sides=5, rng=rng)
    K.washing(mb, rng, (150.0, W23 - 46, zl), (790.0, W23 - 46, zl - 6), piece=p)
    # bedding aired on the middle court's wall
    K.drape(mb, rng, (300.0, W12 - 34.0), (1040.0, W12 - 34.0), MID + 12.0, (0.0, -1.0))
    # the upper court's back edge, east of the high ledges: jars, baskets, a cooking place, bedrolls, a child's toy spear
    n = W34 + 62.0
    for (x, dn, h, lid) in ((1560, 0, 150, True), (1640, 26, 118, False), (1705, -4, 132, True), (2260, 10, 140, False), (2330, 34, 112, True)):
        K.jar(mb, rng, (x, n + dn, UPC), h=h, lid=lid)
    K.basket(mb, rng, (1800.0, n + 20, UPC), full=hexc("#8fa35a"))
    K.basket(mb, rng, (2170.0, n + 6, UPC), r=54.0, h=76.0)
    K.bedroll(mb, rng, (1450.0, n + 30, UPC), yaw=0.15)
    K.bedroll(mb, rng, (1440.0, n + 34, UPC + 80.0), yaw=-0.1, length=170.0, r=36.0)
    hx, hn = 1985.0, n + 30.0                                       # the cooking place: stones, ash, a blackened pot, a wisp of smoke
    A.stone_ring(B, mb, rng, (hx, hn, UPC), 44.0, 84.0, -6.0, 34.0, n=9, colours=K.MONK_STONE, mat="dressed", jitter=(6.0, 0.05))
    B.blobs(mb("clay"), [(hx, hn, UPC + 8)], (46, 46, 10), hexc("#8d8a86"), rng, lump=0.15)
    B.lathe(mb("metal"), [(20, 0), (40, 14), (44, 44), (36, 62), (40, 68)], (hx, hn, UPC + 30), hexc("#2c2a2a"), segs=12, close_top=True)
    sm = np.array([(hx, hn, UPC + 130.0)]) + K.WIND * np.array([[0.0], [90.0], [200.0], [330.0]]) + UP * np.array([[0.0], [70.0], [120.0], [150.0]])
    B.blobs(mb("mist_wisp"), sm, np.array([(30, 26, 34), (48, 40, 44), (70, 56, 52), (90, 70, 56)]), hexc("#c9c9d0") * 0.8, rng, lump=0.15, rings=7, segs=10)
    B.tube(mb("wood"), [(1880.0, n - 6, UPC), (1898.0, n + 44, UPC + 300)], 5.0, pick(rng, K.POLE, 1, 0.05)[0], sides=5, rng=rng)   # the toy spear
    # the Child's game on the lower court: chalk rings to jump between, as the Dragon Knights jump the posts
    chalk = hexc("#e6e2d8")
    th = np.linspace(0, 2 * math.pi, 25)
    for (x, n_, r) in ((520, -1760, 62), (700, -1840, 56), (880, -1750, 66), (1040, -1850, 58)):
        ring = np.stack([x + np.cos(th) * r * (1 + 0.06 * np.sin(3 * th)), n_ + np.sin(th) * r, np.full(25, LOW + 1.2)], -1)
        K.ribbon(mb("cloth"), ring, 9.0, np.stack([np.cos(th), np.sin(th), np.zeros(25)], -1), chalk)
    # cushion plants in the cracks at the walls' feet (none on open floor)
    pts = []
    for (wn, z, x0, x1) in ((W12, LOW, -2000, -1150), (W23, MID, -1400, 800), (W34, UPC, -1900, -500), (BACK + 30, HIGH, -2000, -350)):
        for x in rng.uniform(x0, x1, int((x1 - x0) / 170)):
            pts.append((x, wn - 30.0 - rng.uniform(0, 10), z))
    K.cushions(mb, rng, pts, size=(11.0, 24.0))


# --------------------------------------------------------------------------- the west: parapets, stacks, pines, the Mist
def build_west():
    rng = np.random.default_rng(317020)
    for (z, n0, n1) in ((MID, W12 + 30.0, W23 - 44.0), (UPC, W23 + 30.0, W34 - 44.0), (HIGH, W34 + 30.0, BACK + 150.0)):
        # (the scale pass: 345 to the top of its coping, was 300: a parapet is 330 to 360)
        K.masonry(none, rng, (WEST - 14.0, n0), (WEST - 14.0, n1), z - 4.0, z + 276.0, course=(84.0, 100.0), lichen=0.5)
        K.masonry(mb, np.random.default_rng(3170200 + int(z)), (WEST - 14.0, n0), (WEST - 14.0, n1), z - 4.0, z + 321.0, course=(84.0, 100.0), lichen=0.5)
        A.box(mb("dressed"), (WEST - 44.0, (n0 + n1) / 2, z + 148.0), (58.0, n1 - n0, 345.0), hexc("#a49c91"))
        A.box(mb("dressed"), (WEST - 38.0, (n0 + n1) / 2, z + 333.0), (84.0, n1 - n0 + 12, 24.0), pick(rng, K.MONK_STONE, 1, 0.04)[0] * 1.05)
    mist = K.mist_fade(MIST)             # every rock that stands in the Mist is the Mist's own colour where it goes in
    # the jump posts off the training ledge: natural stacks with dressed tops
    for (x, n, top, r) in ((-2380, 520, HIGH - 40, 120), (-2700, 260, HIGH - 160, 112), (-2960, 620, HIGH - 260, 108)):
        K.pinnacle(mb, rng, (x, n, MIST - 300.0), top - 22.0, r * 1.5, taper=0.62, flat_top=True, sides=7, mist=mist)
        B.lathe(mb("dressed"), [(r * 0.86, -24), (r * 0.9, 0), (r * 0.84, 4)], (x, n, top), pick(rng, K.MONK_STONE, 1, 0.05)[0] * 1.08, segs=14,
                close_top=True)
    # two stacks standing off the west face, a bent pine on each: dark against the Mist
    for (x, n, top, h) in ((-2545, -1330, MID + 40, 520), (-2540, -930, UPC + 40, 540)):
        K.pinnacle(mb, rng, (x, n, MIST - 300.0), top, 340.0, taper=0.3, sides=5, mist=mist, lean=(40.0, 0.0), ledges=0.5, beds=0.8)   # beds + ledges: polish pass
        K.bent_pine(mb, rng, (x + 40, n, top - 60.0), h, lean=0.45, boughs=5)
        K.cushions(mb, rng, [(x + 40 + dx, n + dn, top - 30.0) for dx, dn in ((-60, -30), (50, 40), (-20, 60))], size=(18.0, 34.0))


# where rock stands in the Mist (x, n, radius): the far pinnacles, the jump posts, the two pine stacks, the west and
# south-west faces' feet. mist_sea holds its surface level and plain there, and each rock fades to that colour above it
# (the stronger pass: calm for 1.1 radii round each far pinnacle, not 2.2; with the fade's 1.5 more, the 2.2 held the
# whole middle of the Mist this picture shows level and plain, as on the Lift Landing)
CALM = 1.1 if ARGS["form"] > 0 else 2.2
FAR = [((-11500.0, 16000.0), -700.0, 540.0, 0.82), ((-10650.0, 16900.0), -1650.0, 300.0, 0.84), ((-13000.0, 24000.0), -1500.0, 620.0, 0.88)]
FEET = ([(x, n, CALM * r) for (x, n), _t, r, _f in FAR]
        + [(-2500.0, -1900.0, 650.0), (-2550.0, -1100.0, 600.0), (-2600.0, -300.0, 600.0), (-2700.0, 450.0, 600.0)])
# the sea's tones (kit.mist_sea). The fourth pass's were the kit's defaults (crease 0.5, top 0.25, form 0.45, the air's
# haze from 12,000 to 46,000): seen 15,000 to 40,000 off, more than half of each puff's tone went into the haze and the
# Mist read as a quiet lavender field (away from silhouettes its darkest and lightest twentieths were hex aaa8bc and
# hex cbc8d9). The stronger pass gives the puffs their sunward tops and lee creases and holds the haze further off
SEA = (dict(crease=0.75, top=0.45, form=0.9, far=(20000.0, 60000.0), puff=(6000.0, 2500.0)) if ARGS["form"] > 0 else dict(puff=(4800.0, 2000.0)))


def build_mist():
    rng = np.random.default_rng(317021)
    K.mist_sea(mb, rng, MIST, (-38000.0, -8000.0, 5000.0, 50000.0), eye=(0.0, -5032.0), feet=FEET,
               towers=[(-9000, 3000, 2600, 500), (-17000, 15000, 4200, 1100), (-13000, 30000, 5000, 1500), (-25000, 9000, 4000, 1000)], **SEA)
    # three FAR pinnacles (a pair and one further off): mostly the colour of far rock in the air, sunk in the Mist with vapour round their feet
    mist = K.mist_fade(MIST)
    for (x, n), top, r, far in FAR:
        K.pinnacle(mb, rng, (x, n, MIST - 400.0), top, r, taper=0.3, sides=5, far=far, mist=mist, lean=(rng.uniform(40, 140), 0.0), segs=24)
    # the wind lifts the Mist up the west face: a plume beside the upper court's parapet, another up the windward side of
    # the southern pine stack (both beyond the floor's west end: no walker can stand behind them on screen).
    # The first stood at the northern stack's own x and climbed to 520 over the upper court, in front of the stack:
    # in the game a white pillar behind its pine (polish pass). Now it stays east of the stack and tops out under the
    # upper court, a wisp against the cliff under the parapet.
    K.mist_climb(mb, rng, (-2330.0, -560.0, MIST + 500.0), (-2230.0, -540.0, UPC - 150.0), width=250.0)
    K.mist_climb(mb, rng, (-2980.0, -1300.0, MIST + 500.0), (-2840.0, -1280.0, MID - 200.0), width=230.0, steps=8)


# --------------------------------------------------------------------------- the cliffs' ledges; the flags
def build_ledges(f2):
    rng = np.random.default_rng(317022)
    L = f2.s[-1]
    for j in range(len(f2.benches)):
        for s in np.arange(120.0, L - 100.0, 150.0):
            p = f2.ledge(j, s + rng.uniform(-50, 50), inset=rng.uniform(0.25, 0.7))
            if p is None:
                continue
            u = rng.uniform()
            if u < 0.5:
                K.cushions(mb, rng, [p + (rng.uniform(-40, 40), rng.uniform(-20, 20), 0) for _ in range(int(rng.integers(1, 4)))], size=(16.0, 38.0))
            elif u < 0.68 and j == 0:
                K.bent_pine(mb, rng, p, rng.uniform(230, 380), lean=rng.uniform(0.6, 0.85), boughs=int(rng.integers(4, 6)))
            elif u < 0.8:
                K.rubble(mb, rng, [p], size=(28.0, 60.0))
    # the shelf east of the lower courts: bare rock, cushions, one pine, fallen blocks
    pts = [(rng.uniform(2360, 2760), rng.uniform(-2300, -760)) for _ in range(26)]
    K.cushions(mb, rng, [(x, n, SHELF + 0.06 * (x - 2300) + 6) for x, n in pts[:18]], size=(18.0, 40.0))
    K.rubble(mb, rng, [(x, n, SHELF + 0.06 * (x - 2300)) for x, n in pts[18:]], size=(30.0, 80.0))
    K.bent_pine(mb, rng, (2560.0, -1250.0, SHELF + 10.0), 430.0, lean=0.6, boughs=4)
    K.bent_pine(mb, rng, (2470.0, -1980.0, SHELF + 6.0), 330.0, lean=0.6, boughs=4)
    # the skirt of bare rock at the cliffs' feet: fallen blocks, cushions
    K.rubble(mb, rng, [(-1050, BACK + 110, HIGH), (-420, BACK + 96, HIGH), (1120, BACK + 100, HIGH), (2440, W34 + 120, UPC),
                       (1420, W34 + 130, UPC)], size=(26.0, 56.0))


def build_flags(f2):
    rng = np.random.default_rng(317023)
    tx, tn = TOWER_X, BACK + 30.0
    # from the tower to the cliffs: high, over rock all the way (no floor lies behind them on screen): in the plate
    pe, _n = f2.at(s_near(f2, 2250.0, 320.0), 1790.0, out=12.0)
    K.flag_line(mb, rng, (tx + 585.0, tn - 12.0, HIGH + 770.0), pe, sag=0.07, belly=0.05)
    pw, _n = f2.at(s_near(f2, -1900.0, 1070.0), 1650.0, out=12.0)
    K.flag_line(mb, rng, pw, (tx - 585.0, tn - 12.0, HIGH + 770.0), sag=0.06, belly=0.04)
    # the low lines cross in front of floor: each its own front piece, cut in depth slices
    # (the bell frame's line runs east along the upper court's lip: a line that runs toward the camera shows its flags edge on)
    K.flag_line(mb, rng, (BELL[0] + 215.0, BELL[1], UPC + 905.0), (NET_HI[0][0], NET_HI[0][1], UPC + 705.0), sag=0.065, belly=0.03,
                piece=PIECE["flags_bell"])
    K.flag_line(mb, rng, (NET_LO[1][0], NET_LO[1][1], MID + 705.0), (1590.0, -826.0, MID + 600.0), sag=0.05, belly=0.05,
                piece=PIECE["flags_mid"])
    K.flag_line(mb, rng, (NET_HI[1][0], NET_HI[1][1], UPC + 705.0), (2610.0, -560.0, UPC + 880.0), sag=0.06, belly=0.04,
                piece=PIECE["flags_rain"])


def main():
    EDGE[:] = edge_distance()
    build_ground()
    f2 = build_cliffs()
    build_walls()
    build_water()
    build_tower()
    build_rainhall()
    build_bells()
    build_stall()
    build_rack()
    build_life(f2)
    build_west()
    build_mist()
    build_ledges(f2)
    build_flags(f2)
    MATS = K.materials()
    weather.age(MATS)
    K.build(MBS, MATS)
    K.sunlight(S)
    if ARGS["cloud"] > 0:
        # a cloud's shadow across the top-left (the training ledge and the upper wall), so the light gathers on the two
        # middle terraces; a lighter one high on the east cliff, the largest lit surface in the picture
        K.cloud_shadow([(-1250.0, 540.0, HIGH, 1350.0, 720.0, 0.72 * ARGS["cloud"]), (2700.0, 500.0, 2000.0, 1000.0, 800.0, 0.5 * ARGS["cloud"])])
    S.sc.cycles.transparent_max_bounces = 32                  # the plumes and the hearth's smoke are lumps behind lumps (the stronger pass)
    S.render()


main()

"""HM_GATE (31602) -- the North Gate, the ART PASS: the blockout's room rebuilt by the Vivi's-house render route.

    blender -b --factory-startup -P studies/village-cave-campaign/artpass/gate.py -- --tag art [--spp 160]
            [--res 100] [--grass 1.0] [--save_blend 0]

Same camera (out/gate/cam.json, checked against the engine to under a game pixel before it renders), same
ground plan (plans/gate.py: the walkable floor, the doors, every spot), the same two front pieces at the same
places (the palisade with its arch 10, the barrel stack 11). Only the picture changes. Writes
out/gate/render_<tag>.npz; ``finish.py --room gate`` turns it into the room's art with the village grade.

It is the same village as Pond Lane next door: the same salmon wood, thatched hat roofs with droop and a
crooked crown, the same sun through a leaf canopy in pools, the same flagstones; every lantern dark.

What changed from the blockout (scenes/gate.py), and why:
  - every surface is made of its parts (logs, boards, staves, thatch strips, grass blades, needles, stones),
    with the Vivi study's materials, so the picture reads as a place, not a massing model;
  - the palisade is sharpened logs with hewn points, rails lashed across its inside face; the arch is two
    great posts, braces and a crossbeam under a little thatched hat whose crown flops east, its lantern dark;
  - the gatekeeper's hut has its door on the yard and its hat flopping west into the picture; it stands 110 east
    of the blockout's, because its brim's fringe hung over the yard. The notice board stands by it, turned
    toward the yard and the camera, papers pinned on;
  - outside, the paving stops at the gate: a dirt road with two ruts and a grassy crown runs into a wood of
    pines, darker and cooler than the yard (it lies in the canopy's shade but for a fleck or two);
  - the yard is old paving, dense fallen leaves and weeds in the joints (bare, the sunlit paving was the
    smoothest and brightest part of the picture); the trough is of dark boards (pale stone read near white);
  - moved, because the blockout drew them in the plate IN FRONT of walkable floor (a character walking
    behind them was drawn over them; ``occlusion.py`` found them): the lantern post went from the front of
    the yard to its south-east corner, off the walk's line of sight, and its rail fence is gone; the notice
    board stepped back east and turned; the chopping stump, which stood on the walkable floor, went to the
    woodpile off the walk. The hut behind the camera's left is gone (only its brim came into the frame, as a
    ragged fan of thatch). Decoration only: nothing in the plan moved.
"""
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "blockout"))
import bl_block as BB  # noqa: E402  -- the Stage: this room's camera, plan raster and render

sys.path.insert(0, str(HERE))
import lib as A  # noqa: E402

B = A.load_vivi("bl_lib")
hexc, pick = B.hexc, B.pick
PL = BB.PL

ARGS = {"grass": 1.0}
_argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for i in range(0, len(_argv) - 1, 2):
    k = _argv[i].lstrip("-")
    if k in ARGS:
        ARGS[k] = float(_argv[i + 1])

S = BB.Stage("gate")
RNG = np.random.default_rng(31602)
K = S.room.plan()                         # the plan module: the shapes the floor was cut from
GZ, PX = K.GATE_Z, K.POST_X               # the palisade line (300) and the arch posts (+-260)
HUT, HUT_R, HUT_H = (1560.0, -700.0), 420.0, 640.0          # the gatekeeper's hut (scenes/gate.py's, 110 east: its
                                                              # hat's fringe must not hang over the yard)
BARRELS = (560.0, -1880.0)                # front piece 11 (plans/gate.py; the walk is cut 150 round it)
SUN = B.unit(np.array([0.48, 0.42, -0.77]))      # the way sunlight travels: from behind-left of the camera (the lane's)
PIECE = {name: pid for pid, (name, _foot) in S.plan.pieces.items()}     # gate 10, barrels 11
# the dirt track: from the yard's top through the arch along the blockout's road into the wood
TRACK = PL.smooth_path([(0, -460), (0, GZ), (70, 850), (-60, 1450), (-200, 2200), (-120, 3200), (100, 4400), (40, 5600)], 10)
PROJECT, HIDES = A.occluder(S)

MBS = {}


def mb(mat, piece=0):
    return MBS.setdefault((mat, piece), B.MB())


# --------------------------------------------------------------------------- the ground (scenes/gate.py's land)
NPZ = S.npz
X0, Z0, CELL = float(NPZ["x0"]), float(NPZ["z0"]), float(NPZ["cell"])
DIST = NPZ["dist"]


def dist_at(x, n):
    """Distance from the walkable floor (0 on it), vectorised."""
    H, W = DIST.shape
    i = np.clip(((np.asarray(n, float) - Z0) / CELL).astype(int), 0, H - 1)
    j = np.clip(((np.asarray(x, float) - X0) / CELL).astype(int), 0, W - 1)
    return DIST[i, j]


def track_dist(x, n):
    d = np.full(np.shape(x), 1e9)
    for i in range(len(TRACK) - 1):
        d = np.minimum(d, PL._point_seg_dist(x, n, TRACK[i], TRACK[i + 1]))
    return d


def height(d, x, n):
    """The blockout's land, unchanged: flat on the walk, grassy banks rising off it, the wood floor a little higher."""
    bank = np.clip((d - 60) / 900.0, 0, 1) ** 1.4 * 260
    beyond = np.where(n > GZ + 200, 60, 0)
    noise = 30 * np.sin(x / 310.0) * np.cos(n / 270.0)
    land = bank + beyond * np.clip((d - 60) / 200, 0, 1) + noise * np.clip((d - 100) / 300, 0, 1)
    return np.where(d < 60, 0.0, land)


GSTEP = 40.0
GXS = np.arange(-4600, 4601, GSTEP)
GNS = np.arange(-3800, 7601, GSTEP)


def build_ground():
    Xg, Ng = np.meshgrid(GXS, GNS)
    D = dist_at(Xg, Ng)
    Hh = height(D, Xg, Ng)
    # the paving: the yard and the lane, a little ragged past the walk's edge; it stops short of the gate
    m = np.clip(0.5 + (45.0 - D) / 140.0, 0, 1) * np.clip((-330.0 - Ng) / 160.0, 0, 1)
    moss = B.fbm(Xg / 420.0 + 2, Ng / 420.0 + 9, 4, 3)
    base = np.where((moss > 0.55)[..., None], hexc("#44542e"), hexc("#38462c"))
    bare = np.clip((B.fbm(Xg / 300.0 + 30, Ng / 300.0, 3, 8) - 0.6) * 5, 0, 1)[..., None]
    col = base * (1 - bare) + hexc("#946a58") * bare
    # beyond the palisade: the wood floor, old needles and moss
    wood = np.clip((Ng - GZ - 30) / 220.0, 0, 1)[..., None]
    lit = B.fbm(Xg / 260.0 + 70, Ng / 260.0 + 5, 3, 51)[..., None]
    litter = hexc("#4a3d2c") * (1 - lit) + hexc("#3a422a") * lit
    col = col * (1 - wood) + litter * wood
    # the dirt track: packed brown earth, two ruts, a grassy crown; cooler and darker than the village's paving
    T = track_dist(Xg, Ng)
    tr = (np.clip(1 - (T - 175.0) / 60.0, 0, 1) * np.clip((Ng + 520.0) / 140.0, 0, 1))[..., None]
    mott = B.fbm(Xg / 180.0 + 11, Ng / 180.0 + 3, 3, 61)[..., None]
    dirt = hexc("#86684f") * (1 - mott) + hexc("#6e5a46") * mott
    rut = np.clip(1 - np.abs(T - 66.0) / 22.0, 0, 1)[..., None] * np.clip((Ng - GZ + 100) / 200.0, 0, 1)[..., None]
    dirt = dirt * (1 - 0.32 * rut)
    crown = np.clip(1 - T / 26.0, 0, 1)[..., None] * np.clip((Ng - 700.0) / 400.0, 0, 1)[..., None]
    dirt = dirt * (1 - crown) + hexc("#566034") * crown
    col = col * (1 - tr) + dirt * tr
    col = col * (1 - 0.22 * wood)                                  # the wood's floor lies in shade
    v = np.stack([Xg, Ng, Hh], -1).reshape(-1, 3)
    W, Hn = len(GXS), len(GNS)
    idx = np.arange(W * Hn).reshape(Hn, W)
    q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
    uv = np.stack([m.ravel(), np.zeros(m.size)], -1)
    mb("ground").add(v, col.reshape(-1, 3), quads=q, uv=uv, smooth=True)
    S.ground_sampler = (GXS, GNS, Hh)


def gh(x, n):
    """The ground's height (bilinear on the ground mesh), vectorised."""
    _xs, _ns, Z = S.ground_sampler
    x, n = np.asarray(x, float), np.asarray(n, float)
    fx = np.clip((x - GXS[0]) / GSTEP, 0, len(GXS) - 1.001)
    fn = np.clip((n - GNS[0]) / GSTEP, 0, len(GNS) - 1.001)
    i, j = fn.astype(int), fx.astype(int)
    u, w = fx - j, fn - i
    return Z[i, j] * (1 - u) * (1 - w) + Z[i, j + 1] * u * (1 - w) + Z[i + 1, j] * (1 - u) * w + Z[i + 1, j + 1] * u * w


def g1(x, n):
    return float(gh(x, n))


# --------------------------------------------------------------------------- the palisade and the arch (front piece 10)
def build_palisade():
    pid = PIECE["gate"]
    A.palisade(B, mb, RNG, [(-3400, GZ + 40), (-1800, GZ), (-345, GZ)], g1, piece=pid, spacing=86.0)
    A.palisade(B, mb, RNG, [(345, GZ), (1800, GZ + 20), (3400, GZ + 60)], g1, piece=pid, spacing=86.0)
    w = mb("wood", pid)
    post_c = ["#6e4c3a", "#634434", "#77523f"]
    beam_z = 1000.0
    for sx in (-1, 1):                                       # the two great posts, a little splayed
        x = sx * PX
        path = B.smooth_path([(x, GZ, -40), (x + sx * 4, GZ + 3, 500), (x + sx * 2, GZ, beam_z + 50)], 4)
        col = A.pick_one(B, RNG, post_c, 0.06)
        cc = np.array([col * (0.62 + 0.38 * min(1.0, k_ / (len(path) * 0.35))) for k_ in range(len(path))])
        B.tube(w, path, np.linspace(68, 60, len(path)), cc, sides=12, rng=RNG)
        B.blobs(mb("stone", pid), [(x + sx * 10, GZ - 30, 8), (x - sx * 50, GZ + 50, 4)], [(95, 80, 40), (70, 60, 30)],
                pick(RNG, A.STONE, 2, 0.08), RNG, lump=0.2)
        # a knee brace from the post up to the beam
        B.tube(w, [(x, GZ - 8, 760), (x - sx * 70, GZ - 8, 880), (x - sx * 140, GZ - 8, beam_z - 18)], [19, 18, 17],
               A.pick_one(B, RNG, A.WOOD_PLANK, 0.06), sides=7, rng=RNG)
        for hb in (beam_z - 30, 760.0):                      # rope lashings where the brace and the beam meet the post
            a = np.linspace(0, 2 * math.pi * 2.2, 30)
            ring = np.stack([x + 72 * np.cos(a), GZ + 72 * np.sin(a), hb - 30 + a * 4.0], -1)
            B.rope(w, ring, 9, hexc(A.ROPE), rng=RNG)
    # the crossbeam: a log with pale cut ends, sagging a little
    cut = A.pick_one(B, RNG, A.LOG_CUT, 0.06)
    bc = A.pick_one(B, RNG, post_c, 0.06) * 1.05
    beam = np.array([(-440, GZ, beam_z + 4), (-436, GZ, beam_z + 4), (0, GZ - 4, beam_z - 10), (436, GZ, beam_z + 6),
                     (440, GZ, beam_z + 6)])
    B.tube(w, beam, [42, 42, 40, 42, 42], np.array([cut, bc, bc, bc, cut]), sides=10, rng=RNG)
    # the little thatched hat on the arch, its crown crooked and flopping east, toward the hut
    s = 0.46
    hf = A.Xf(A.rot("Z", 0.0) @ A.rot("Y", math.radians(-3.0)), (0.0, GZ, beam_z + 30))
    crown = [(0, 0, 60), (20, -10, 380), (85, -25, 640), (200, -30, 820), (340, -20, 900), (460, 0, 870), (520, 20, 780),
             (540, 30, 680)]
    A.hat(B, mb, RNG, hf, s, crown, [530, 380, 250, 150, 92, 48, 22, 9], piece=pid, brim=900.0, brim_inner=470.0,
          droop=0.3, fringe_front=0.5)
    # its lantern, dark: the stone that lit it is gone
    A.dark_lantern(B, mb, RNG, (0.0, GZ - 6, beam_z - 40), chain=110.0, scale=1.05, piece=pid)


# --------------------------------------------------------------------------- the houses
def build_hut():
    """The gatekeeper's round hut on the right: its door on the yard, a lit window, a hat flopping west."""
    door = 200.0                                            # on the yard, turned a little toward the camera
    fr = A.door_frame(HUT, door)
    win = math.radians(158.0 - (door + 90.0))               # world 158 deg (beside the door, on the yard) in its frame
    A.house(B, mb, RNG, fr, HUT_R, HUT_H, door=0.72, windows=[(win, 300.0, 62.0, 74.0, "#ffd27a", True)],
            lower=["#b07a60", "#a8684f", "#c08468", "#9a6a55"], upper=A.WOOD_GREY + A.WOOD_PLANK[:2])
    s = HUT_R / 640.0
    # the hat's front (its shorter fringe and its knot, local -y) faces west, over the yard: local (x, y) is world
    # (y, -x), so the crown's westward lean is along local -y
    hf = A.Xf(A.rot("Z", math.radians(-90.0)) @ A.rot("Y", math.radians(-3.0)), (HUT[0], HUT[1], HUT_H - 40))
    crown = [(0, 0, 60), (-8, -15, 420), (-20, -60, 720), (-30, -150, 920), (-35, -280, 1020), (-30, -400, 1000),
             (-20, -470, 900), (-10, -500, 780)]

    def patch(a, t):
        d1 = np.abs(np.angle(np.exp(1j * (a - 3.6)))) < 0.32
        return d1 & (t > 0.3) & (t < 0.52)
    A.hat(B, mb, RNG, hf, s, crown, [540, 410, 280, 175, 112, 64, 32, 11], brim=840.0, droop=0.22, patch=patch, fringe_front=0.5,
          patch_colours=("#9a8048", "#a88a52", "#8a7040"))
    a = math.radians(158.0)
    S.point("HutWindow", (HUT[0] + math.cos(a) * (HUT_R + 70), HUT[1] + math.sin(a) * (HUT_R + 70), 280.0),
            colour=(1.0, 0.72, 0.36), power=60.0, radius=0.5)
    # a water butt north of the door
    A.barrel(B, mb, RNG, (HUT[0] + (HUT_R + 70) * math.cos(math.radians(128)), HUT[1] + (HUT_R + 70) * math.sin(math.radians(128)),
                          0.0), r=72.0, h=170.0, lid=True)
    A.notice_board(B, mb, RNG, (1000.0, -1700.0), 228.0, g1, width=300.0, height=470.0, board=250.0, papers=6, roof=False)


# --------------------------------------------------------------------------- the yard
def build_barrels():
    """Front piece 11: three barrels, a crate on one, a sack in the gap, all inside the walk's cut (150 round it)."""
    pid = PIECE["barrels"]
    bx, bn = BARRELS
    for (dx, dn, r, h) in ((-60, -45, 60, 150), (62, -32, 60, 156), (0, 70, 58, 146)):
        A.barrel(B, mb, RNG, (bx + dx, bn + dn, g1(bx + dx, bn + dn)), r=r, h=h, piece=pid)
    A.crate(B, mb, RNG, (bx + 60, bn - 34, g1(bx + 62, bn - 32) + 156), 96.0, yaw=0.35, piece=pid)
    c = np.array([bx - 82, bn + 34, g1(bx - 82, bn + 34) + 52])
    B.blobs(mb("cloth", pid), [c], (52, 44, 66), hexc("#b89a6a"), RNG, lump=0.12)
    B.blobs(mb("cloth", pid), [c + (6, -4, 64)], (26, 24, 22), hexc("#a88a5a"), RNG, lump=0.12)       # its tied neck
    B.rope(mb("wood", pid), [c + (-24, -18, 58), c + (0, -30, 60), c + (24, -18, 58)], 5, hexc(A.ROPE), rng=RNG)


def build_yard():
    # the trough: low, of dark boards (pale stone in the sun read near white), in the walk's cut (-770..-470, -1130..-970)
    A.trough(B, mb, RNG, (-620.0, -1050.0), (296.0, 156.0, 84.0), g1, mat="wood", colours=A.WOOD_GREY + A.WOOD_DARK)
    for _ in range(7):                                      # leaves floating on its water
        p = np.array([-620 + RNG.uniform(-100, 100), -1050 + RNG.uniform(-40, 40), 84 * 0.78 + 2])
        a = RNG.uniform(0, 2 * math.pi)
        B.leaves(mb("leaf"), p, (math.cos(a), math.sin(a), 0), A.UP, RNG.uniform(40, 60), RNG.uniform(22, 30),
                 pick(RNG, ["#b99a4a", "#a8763e", "#8a6a3c"], 1, 0.1)[0], fold=0.05)
    B.lathe(mb("wood"), [(40, 0), (46, 40), (44, 80), (38, 84)], (-1095.0, -1185.0, g1(-1095, -1185)),
            np.array([hexc(c) for c in ("#8a5a40", "#93624a", "#9a6a55", "#8a5a40")]), segs=12, close_top=False)   # a bucket
    for (x, n) in ((-790, -985), (-455, -1135), (-480, -965)):
        B.blobs(mb("leaf"), [(x, n, 6)], (60, 46, 18), pick(RNG, ["#4c6234", "#56703a"], 1)[0], RNG, lump=0.3)   # moss
    # the woodpile and the chopping block, off the walk to the west (the Woodcutter stands by them)
    A.woodpile(B, mb, RNG, (-1120.0, -560.0), gh, length=400.0, depth=150.0, rows=4, yaw_deg=-12.0)
    A.chopping_block(B, mb, RNG, (-960.0, -330.0), gh, axe_deg=10.0)
    for _ in range(6):                                      # a few billets thrown down by the block
        x, n = -900 + RNG.uniform(-200, 120), -360 + RNG.uniform(-200, 60)
        if dist_at(x, n) < 40:
            continue
        a = RNG.uniform(0, math.pi)
        d = np.array([math.cos(a), math.sin(a), 0.0])
        p = np.array([x, n, g1(x, n) + 28])
        B.tube(mb("bark"), [p - d * 70, p, p + d * 70], 28, np.array([hexc("#e2b894"), pick(RNG, A.BARK, 1)[0], hexc("#e2b894")]),
               sides=5, rng=RNG, smooth=False)
    # the dark lantern post, at the yard's south-east corner, its arm out over the bank
    A.lantern_post(B, mb, RNG, (930.0, -2520.0), g1, arm=(-0.45, -0.9), height=600.0)
    # a horn hung on the arch's east post (the gatekeeper's)
    hx, hn = PX + 70, GZ - 50
    horn = B.smooth_path([(hx, hn, 520), (hx + 30, hn - 20, 470), (hx + 40, hn - 30, 400), (hx + 20, hn - 30, 350)], 5)
    B.tube(mb("clay", PIECE["gate"]), horn, np.linspace(9, 30, len(horn)), hexc("#d8c4a0"), sides=8, rng=RNG)
    B.tube(mb("wood", PIECE["gate"]), [(PX + 40, GZ - 40, 600), (hx, hn, 525), (hx + 20, hn - 30, 360)], 3, hexc(A.ROPE),
           sides=4, cap=False, rng=RNG)


# --------------------------------------------------------------------------- trees, bushes, the wood
def clear_of_buildings(x, n):
    return math.hypot(x - HUT[0], n - HUT[1]) > HUT_R + 380


def build_trees():
    # broadleaf trees on the banks either side of the yard (the village's), kept off the walk's line of sight. None
    # nearer the camera than n -1500: the camera stands high, and a crown near it fills the frame with giant leaves
    spots = S.scatter(16, (-4200, -1500, -1150, GZ - 80), min_dist=330, spacing=520)
    spots += S.scatter(14, (1900, -1600, 4200, GZ - 80), min_dist=330, spacing=520)
    for (x, n) in spots:
        if not clear_of_buildings(x, n):
            continue
        r = RNG.uniform(90, 130)
        h = RNG.uniform(2300, 3200)
        if HIDES(x, n, r * 2.2, top=h * 0.55):
            continue
        A.tree(B, mb, RNG, (x, n, g1(x, n) - 20), r, h, spread=0.85, lichen=50, ivy=RNG.uniform() < 0.5)
    # the pine wood outside the palisade
    rng = np.random.default_rng(902)
    for (x, n) in S.scatter(230, (-4000, GZ + 160, 4000, 7000), min_dist=140, spacing=300):
        h = rng.uniform(1700, 2800)
        r = rng.uniform(220, 340)
        if n < 2600 and track_dist(np.array([x]), np.array([n]))[0] < r + 90:
            continue                                           # the road stays open, then bends away into the wood
        if HIDES(x, n, r * 0.95, top=h):
            continue
        A.pine(B, mb, rng, (x, n, g1(x, n) - 25), h, r, bare=rng.uniform(0.18, 0.34), spray=1.0 if n < 3200 else 0.6)
    for (x, n) in S.scatter(70, (-3400, GZ + 200, 3400, 2600), min_dist=160, spacing=260):     # young pines between
        h = rng.uniform(500, 1150)                                                             # the old ones
        r = rng.uniform(120, 200)
        if track_dist(np.array([x]), np.array([n]))[0] < r + 120 or HIDES(x, n, r, top=h):
            continue
        A.pine(B, mb, rng, (x, n, g1(x, n) - 10), h, r, bare=rng.uniform(0.05, 0.15), spray=1.1)
    bd = B.MB()                                                # the far wall of the wood
    bd.add([(-9000, 7400, -200), (9000, 7400, -200), (9000, 7400, 6000), (-9000, 7400, 6000)], (1, 1, 1), quads=[(0, 1, 2, 3)])
    bd.build("backdrop", mat_backdrop_dark(), shadow=False)


def build_undergrowth():
    # bushes along the palisade's inside foot (the arch kept clear) and round the yard's edges
    for (x, n) in S.scatter(34, (-3400, -900, 3400, GZ - 50), min_dist=70, max_dist=900, spacing=230):
        if abs(x) < 560 or not clear_of_buildings(x, n):
            continue
        s = RNG.uniform(95, 150)
        if HIDES(x, n, s * 1.3, top=s * 1.15):
            continue
        B.leaf_cloud(mb("leaf_dark" if RNG.uniform() < 0.45 else "leaf"), RNG, (x, n, g1(x, n) + s * 0.45),
                     (s * 1.3, s * 1.1, s * 0.62), int(s * 0.9), 64, A.LEAF + A.LEAF_DARK[:2],
                     flower=(7, 12, A.PINK) if RNG.uniform() < 0.3 else None)
    for (x, n) in S.scatter(30, (-3000, -2500, 3000, -900), min_dist=90, max_dist=1100, spacing=240):
        if not clear_of_buildings(x, n) or (n < -2000 and abs(x) < 700):
            continue
        s = RNG.uniform(90, 140) * (0.8 if n < -2000 else 1.0)
        if HIDES(x, n, s * 1.3, top=s * 1.1):
            continue
        near = n < -1900                                    # smaller leaves near the camera
        B.leaf_cloud(mb("leaf"), RNG, (x, n, g1(x, n) + s * 0.45), (s * 1.3, s * 1.1, s * 0.6), int(s * (1.6 if near else 0.9)),
                     44 if near else 62,
                     A.LEAF + A.LEAF_DARK[:2], flower=(6, 12, A.PINK) if RNG.uniform() < 0.3 else None)
    # the wood's floor: ferns, a fallen trunk, mossy stones, dead twigs, cones
    for (x, n) in S.scatter(150, (-3400, GZ + 110, 3400, 4200), min_dist=40, spacing=160):
        if track_dist(np.array([x]), np.array([n]))[0] < 205:
            continue
        sz = RNG.uniform(120, 210)
        if HIDES(x, n, sz, top=sz * 0.8):
            continue
        A.fern(B, mb, RNG, (x, n, g1(x, n) + 4), sz, fronds=int(RNG.integers(6, 10)))
    log = B.smooth_path([(-1450, 1500, 0), (-900, 1720, 0), (-420, 2000, 0)], 6)
    log[:, 2] = gh(log[:, 0], log[:, 1]) + 55
    B.tube(mb("bark"), log, np.linspace(62, 46, len(log)), pick(RNG, A.BARK_OLD, 1)[0], sides=10, rng=RNG)
    B.blobs(mb("leaf"), log[1:-1] + (0, 0, 46), (90, 70, 24), pick(RNG, A.MOSS, len(log) - 2, 0.08), RNG, lump=0.3)
    for _ in range(40):
        x, n = RNG.uniform(-2600, 2600), RNG.uniform(GZ + 100, 3200)
        if track_dist(np.array([x]), np.array([n]))[0] < 230:
            continue
        r = RNG.uniform(50, 120)
        if HIDES(x, n, r, top=r):
            continue
        B.blobs(mb("stone"), [(x, n, g1(x, n) - 10)], (r, r * 0.8, r * 0.55), pick(RNG, ["#6e6a5c", "#62604f", "#757060"], 1, 0.08)[0],
                RNG, lump=0.25)
        B.blobs(mb("leaf"), [(x, n, g1(x, n) + r * 0.4)], (r * 0.8, r * 0.7, r * 0.2), pick(RNG, A.MOSS, 1, 0.08)[0], RNG, lump=0.3)
    k = 500
    x, n = RNG.uniform(-2600, 2600, k), RNG.uniform(GZ + 80, 3000, k)
    yaw = RNG.uniform(0, math.pi, k)
    Ld = np.stack([np.cos(yaw), np.sin(yaw), RNG.uniform(-0.05, 0.1, k)], -1)
    B.planks(mb("wood"), np.stack([x, n, gh(x, n) + 6], -1), Ld, np.cross(A.UP, Ld), RNG.uniform(40, 130, k), RNG.uniform(6, 14, k), 6,
             pick(RNG, ["#5a4636", "#4e3e30", "#6a5240"], k, 0.1), taper=RNG.uniform(0.3, 1.0, k), rng=RNG)
    # on the road out: fallen needles and twigs, cones, grit, a few stones, so the track is not one flat brown
    k = 900
    t = RNG.uniform(0, 1, k)
    i = np.clip((t * (len(TRACK) - 1)).astype(int), 0, len(TRACK) - 2)
    f = t * (len(TRACK) - 1) - i
    c = TRACK[i] * (1 - f[:, None]) + TRACK[i + 1] * f[:, None]
    ok = (c[:, 1] > GZ - 120) & (c[:, 1] < 3400)
    c = c[ok] + RNG.normal(0, 85, (int(ok.sum()), 2))
    kk = len(c)
    yaw = RNG.uniform(0, math.pi, kk)
    Ld = np.stack([np.cos(yaw), np.sin(yaw), RNG.uniform(-0.02, 0.06, kk)], -1)
    B.planks(mb("wood"), np.stack([c[:, 0], c[:, 1], gh(c[:, 0], c[:, 1]) + 4], -1), Ld, np.cross(A.UP, Ld), RNG.uniform(20, 70, kk),
             RNG.uniform(5, 11, kk), 4, pick(RNG, ["#6a5240", "#5a4636", "#7a5e48", "#4e4032", "#8a6c50"], kk, 0.12),
             taper=RNG.uniform(0.3, 1.0, kk), rng=RNG)
    r = np.stack([RNG.uniform(9, 24, kk), RNG.uniform(8, 20, kk), RNG.uniform(5, 10, kk)], -1)
    B.blobs(mb("stone"), np.stack([c[:, 0] + RNG.normal(0, 40, kk), c[:, 1] + RNG.normal(0, 40, kk), gh(c[:, 0], c[:, 1]) + 2], -1), r,
            pick(RNG, ["#8a7a66", "#7a6c5a", "#968670", "#6a6052"], kk, 0.1), RNG, lump=0.25, rings=4, segs=6)
    k = 260
    x, n = RNG.uniform(-2600, 2600, k), RNG.uniform(GZ + 80, 3000, k)
    B.blobs(mb("bark"), np.stack([x, n, gh(x, n) + 12], -1), (12, 12, 20), pick(RNG, ["#6a4a34", "#5a3e2c", "#76543a"], k, 0.1), RNG,
            lump=0.2, rings=4, segs=6)
    # mushrooms by the woodpile and the hut
    for (x, n, k_) in ((-1350, -760, 5), (1050, -300, 4), (-1250, -1700, 4), (1250, -1900, 3)):
        if dist_at(x, n) > 60:
            A.mushrooms(B, mb, RNG, x, n, k_, g1)


def build_grass():
    def keep(x, n):
        ok = dist_at(x, n) > 26
        ok &= np.hypot(x - HUT[0], n - HUT[1]) > HUT_R + 90
        ok &= ~((np.abs(x - BARRELS[0]) < 170) & (np.abs(n - BARRELS[1]) < 170))
        ok &= (n < GZ - 70) | ((n < GZ + 900) & (track_dist(x, n) < 260) & (track_dist(x, n) > 175))
        return ok

    def tall(x, n):
        return np.clip((dist_at(x, n) - 30) / 380.0, 0.45, 1.0)
    A.grass(B, mb, RNG, (-3600, -3700, 3600, GZ + 900), keep, gh, density=ARGS["grass"], tall=tall)
    # fallen leaves and thatch on the yard and the lane: dense, small, some dark (a big sunlit paving with nothing on it
    # was the picture's smoothest and brightest part)
    k = 1600
    x, n = RNG.uniform(-1150, 1000, k), RNG.uniform(-2700, -200, k)
    yaw = RNG.uniform(0, 2 * math.pi, k)
    B.leaves(mb("leaf"), np.stack([x, n, gh(x, n) + 6], -1), np.stack([np.cos(yaw), np.sin(yaw), np.zeros(k)], -1),
             np.broadcast_to(A.UP, (k, 3)) + RNG.normal(0, 0.25, (k, 3)), RNG.uniform(34, 74, k), RNG.uniform(18, 38, k),
             pick(RNG, ["#b99a4a", "#a8763e", "#c9b060", "#8a6a3c", "#9aa04a", "#6a4a2c", "#7a5a34", "#5a5a2e"], k, 0.12))
    # weeds in the paving's joints, thickest toward the walk's edges
    k = 2600
    x, n = RNG.uniform(-1150, 1000, k), RNG.uniform(-2700, -340, k)
    d = dist_at(x, n)
    ok = (d < 1) & (RNG.uniform(0, 1, k) < 0.25 + 0.75 * (B.fbm(x / 300.0 + 4, n / 300.0 + 8, 2, 91) > 0.55))
    ok &= ~((x > -790) & (x < -450) & (n > -1150) & (n < -950))
    x, n = x[ok], n[ok]
    per = 5
    T = len(x)
    ang = RNG.uniform(0, 2 * math.pi, (T, per))
    bx = (x[:, None] + np.cos(ang) * RNG.uniform(0, 14, (T, per))).ravel()
    bn = (n[:, None] + np.sin(ang) * RNG.uniform(0, 14, (T, per))).ravel()
    lean = np.stack([np.cos(ang).ravel(), np.sin(ang).ravel(), np.zeros(T * per)], -1) * RNG.uniform(0.4, 1.2, (T * per, 1))
    B.blades(mb("grass"), np.stack([bx, bn, gh(bx, bn)], -1), lean, RNG.uniform(18, 46, T * per), RNG.uniform(6, 10, T * per),
             np.repeat(pick(RNG, A.GRASS[:6] + ["#6f7a3c", "#7e8448"], T, 0.14), per, axis=0), RNG)
    # more little flowers in the grass at the front, white, yellow and pink, in knots
    k = 420
    x, n = RNG.uniform(-1600, 1600, k), RNG.uniform(-3000, -1300, k)
    ok = (dist_at(x, n) > 40) & (B.fbm(x / 260.0 + 13, n / 260.0 + 2, 2, 77) > 0.5)
    x, n = x[ok], n[ok]
    for cols in (["#f2e9d8", "#f4f0e6"], ["#f0c84a", "#e8b83a"], ["#e86aa0", "#d84a8a"]):
        sel = RNG.uniform(0, 1, len(x)) < 0.34
        B.blossom(mb("leaf"), RNG, np.stack([x[sel], n[sel], gh(x[sel], n[sel]) + RNG.uniform(40, 80, int(sel.sum()))], -1), 9.0,
                  cols, per=3)
    k = 110
    x, n = RNG.uniform(-1000, 900, k), RNG.uniform(-2600, -300, k)
    yaw = RNG.uniform(0, math.pi, k)
    Ld = np.stack([np.cos(yaw), np.sin(yaw), RNG.uniform(-0.05, 0.1, k)], -1)
    B.planks(mb("wood"), np.stack([x, n, gh(x, n) + 8], -1), Ld, np.cross(A.UP, Ld), RNG.uniform(40, 110, k), RNG.uniform(10, 24, k), 6,
             pick(RNG, A.WOOD_ROOF + A.WOOD_ROOF_OLD, k, 0.1), taper=RNG.uniform(0.3, 1.0, k), rng=RNG)
    # pebbles on the walk, edging stones along it; on the track, grit and a few stones
    k = 1100
    x, n = RNG.uniform(-1200, 1100, k), RNG.uniform(-2700, 1400, k)
    d = dist_at(x, n)
    ok = (d < 1) | ((d > 25) & (d < 90) & (RNG.uniform(0, 1, k) < 0.5) & (n < GZ - 80))
    ok &= ~((np.abs(x - BARRELS[0]) < 160) & (np.abs(n - BARRELS[1]) < 160))
    x, n, d = x[ok], n[ok], d[ok]
    big = d > 1
    r = np.where(big[:, None], np.stack([RNG.uniform(34, 70, len(x)), RNG.uniform(28, 56, len(x)), RNG.uniform(14, 28, len(x))], -1),
                 np.stack([RNG.uniform(10, 26, len(x)), RNG.uniform(9, 22, len(x)), RNG.uniform(5, 11, len(x))], -1))
    onroad = (n > -420)[:, None]
    small = np.where(onroad, pick(RNG, ["#8a7a66", "#7a6c5a", "#968670"], len(x), 0.1),
                     pick(RNG, ["#c49a84", "#b88a74", "#d2ab94", "#a8907f"], len(x), 0.1))
    B.blobs(mb("stone"), np.stack([x, n, gh(x, n) + 3], -1), r,
            np.where(big[:, None], pick(RNG, ["#7c746a", "#8a8074", "#6e7252", "#93877a"], len(x), 0.1), small), RNG,
            lump=0.22, rings=4, segs=6)


# --------------------------------------------------------------------------- materials, light, render
MATS = {
    "wood": B.mat_wood(), "stone": B.mat_rough("stone", 2.4, 0.3), "bark": B.mat_bark(),
    "leaf": B.mat_leaf("leaf", 0.3), "leaf_dark": B.mat_leaf("leaf_dark", 0.2), "grass": B.mat_leaf("grass", 0.12),
    "needle": B.mat_leaf("needle", 0.08), "gobo": B.mat_leaf("gobo", 0.0), "ground": B.mat_ground(),
    "moss": B.mat_rough("moss", 9.0, 0.35, rough=0.95, bump=0.8, bump_dist=0.02),
    "metal": B.mat_rough("metal", 6.0, 0.2, rough=0.55, bump=0.3), "clay": B.mat_rough("clay", 4.0, 0.18, rough=0.7, bump=0.3),
    "cap": B.mat_rough("cap", 9.0, 0.16, rough=0.5, bump=0.2), "glow": B.mat_emit("glow", "#ffcf5a", 5.0),
    "water": A.mat_water(B), "glass": A.mat_glass(B), "cloth": A.mat_cloth(B),
}


def mat_backdrop_dark(name="backdrop_dark"):
    """The far wall of the pine wood: the Vivi backdrop's mottled emission, darker and cooler (the road leaves into
    the wood's dark, not toward a bright gap)."""
    m, nt, out = B._mat(name)
    L = nt.links.new
    geo = B._n(nt, "ShaderNodeNewGeometry")
    mp = B._n(nt, "ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.11, 0.11, 0.035)
    L(geo.outputs["Position"], mp.inputs["Vector"])
    nz = B._n(nt, "ShaderNodeTexNoise")
    B._inp(nz, "Scale", 1.0); B._inp(nz, "Detail", 4.0); B._inp(nz, "Roughness", 0.55)
    L(mp.outputs["Vector"], nz.inputs["Vector"])
    ramp = B._n(nt, "ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.36
    ramp.color_ramp.elements[0].color = (*hexc("#0a1614"), 1)
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = (*hexc("#36584f"), 1)
    mid = ramp.color_ramp.elements.new(0.56)
    mid.color = (*hexc("#1a332c"), 1)
    L(nz.outputs[0], ramp.inputs[0])
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Strength"].default_value = 0.4
    L(ramp.outputs["Color"], e.inputs["Color"])
    L(e.outputs["Emission"], out.inputs["Surface"])
    return m


def main():
    build_ground()
    build_palisade()
    build_hut()
    build_barrels()
    build_yard()
    build_trees()
    build_undergrowth()
    build_grass()
    for (mat, piece), m in MBS.items():
        m.build(f"{mat}_{piece}", MATS[mat], pass_index=piece)
    pools = [((-150, -1480), (360, 220)), ((330, -1050), (220, 160)), ((-320, -820), (200, 150)), ((-120, -2400), (440, 280)),
             ((140, -380), (300, 170)), ((90, 470), (150, 140)), ((40, 820), (190, 160)),
             ((1150, -950), (300, 300)), ((-1150, -600), (300, 240)), ((900, -2200), (300, 240)), ((520, -800), (260, 200))]
    A.canopy(B, np.random.default_rng(909), SUN, pools, (-3800, -4200, 3800, 7400), MATS["gobo"],
             edge=lambda x, n: max(abs(x) / 2100.0, (n - 900.0) / 1000.0, (-3200.0 - n) / 900.0))
    S.sun(direction=tuple(SUN), energy=8.5, colour=(1.0, 0.84, 0.68), sky="#a4b0aa", sky_strength=0.5)
    S.render()


main()

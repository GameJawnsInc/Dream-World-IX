"""HM_LANE (31601) -- Pond Lane, the ART PASS: the blockout's room rebuilt by the Vivi's-house render route.

    blender -b --factory-startup -P studies/village-cave-campaign/artpass/lane.py -- --tag art [--spp 160]
            [--res 100] [--grass 1.0] [--save_blend 0]

Same camera (out/lane/cam.json, checked against the engine to under a game pixel before it renders), same
ground plan (plans/lane.py: the walkable floor, the doors, every spot), same front pieces at the same places.
Only the picture changes. Writes out/lane/render_<tag>.npz; ``finish.py`` turns it into the room's art.

What changed from the blockout (scenes/lane.py), and why:
  - every surface is made of its parts: boards, thatch strips, grass blades, leaves, flagstones; the Vivi
    study's materials give them grain, so the picture reads as a place, not a massing model;
  - the hat roofs are thatched in salmon wood strips the way the village's are (not smooth purple cones),
    the Elder's crown climbs crooked and flops west, hut 2's flops the other way (the art-pass note: "more
    droop and more crookedness");
  - the light comes through a leaf canopy, in pools on the lane, the yard, the pond and the garden, and
    the edges of the picture fall into leaf shade: the dappled forest light of the village rooms;
  - the washing line moved from behind the fingerpost (the two read as one tangle) to the green between
    the two houses.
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

ARGS = {"grass": 1.0}
_argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for i in range(0, len(_argv) - 1, 2):
    k = _argv[i].lstrip("-")
    if k in ARGS:
        ARGS[k] = float(_argv[i + 1])

S = BB.Stage("lane")
RNG = np.random.default_rng(31601)
K = S.room.plan()                         # the plan module: the shapes the floor was cut from
PCX, PCZ = K.POND_C
PRX, PRZ = K.POND_R
JX, JZ0, JZ1, JHW = K.JETTY_X, K.JETTY_Z0, K.JETTY_Z1, K.JETTY_HW
EX, EZ = K.ELDER_C
GX0, GZ0, GX1, GZ1 = K.GARDEN
HX, HN = K.HUT2_C
WATER = -50.0
SUN = B.unit(np.array([0.48, 0.42, -0.77]))      # the way sunlight travels: from behind-left of the camera
PIECE = {name: pid for pid, (name, _foot) in S.plan.pieces.items()}     # porch 10, fence 11, jetty 12

MBS = {}


def mb(mat, piece=0):
    return MBS.setdefault((mat, piece), B.MB())


# --------------------------------------------------------------------------- the ground
NPZ = S.npz
X0, Z0, CELL = float(NPZ["x0"]), float(NPZ["z0"]), float(NPZ["cell"])
DIST = NPZ["dist"]


def dist_at(x, n):
    """Distance from the walkable floor (0 on it), vectorised."""
    H, W = DIST.shape
    i = np.clip(((np.asarray(n, float) - Z0) / CELL).astype(int), 0, H - 1)
    j = np.clip(((np.asarray(x, float) - X0) / CELL).astype(int), 0, W - 1)
    return DIST[i, j]


def pond_e(x, n):
    return np.sqrt(((np.asarray(x, float) - PCX) / PRX) ** 2 + ((np.asarray(n, float) - PCZ) / PRZ) ** 2)


def height(d, x, n):
    """The blockout's land (scenes/lane.py), except that under the jetty the pond stays a pond."""
    e = pond_e(x, n)
    front = np.where(n < -1350, 0.3, 1.0)
    bank = np.clip((d - 60) / 900.0, 0, 1) ** 1.4 * 280 * front
    beyond = np.where(n > 1500, 80, 0) * np.clip((d - 60) / 300, 0, 1)
    noise = 30 * np.sin(x / 310.0) * np.cos(n / 270.0) * np.clip((d - 100) / 300, 0, 1)
    land = (bank + beyond + noise) * np.clip((e - 1.0) / 0.18, 0, 1)
    land = np.where(d < 60, 0.0, land)
    sunk = -170 * np.clip((1.0 - e) / 0.06, 0, 1)
    return np.where(e < 1.0, sunk, land)


def in_garden(x, n, m=0.0):
    return (x > GX0 + m) & (x < GX1 - m) & (n > GZ0 + m) & (n < GZ1 - m)


GSTEP = 40.0
GXS = np.arange(-4600, 4601, GSTEP)
GNS = np.arange(-3800, 6501, GSTEP)


def build_ground():
    Xg, Ng = np.meshgrid(GXS, GNS)
    D = dist_at(Xg, Ng)
    Hh = height(D, Xg, Ng)
    # the path: the walkable floor, a little ragged past its edge (the material roughens the line further)
    m = np.clip(0.5 + (45.0 - D) / 140.0, 0, 1) * (pond_e(Xg, Ng) > 1.0)
    moss = B.fbm(Xg / 420.0 + 2, Ng / 420.0 + 9, 4, 3)
    base = np.where((moss > 0.55)[..., None], hexc("#44542e"), hexc("#38462c"))
    earth = hexc("#946a58")
    bare = np.clip((B.fbm(Xg / 300.0 + 30, Ng / 300.0, 3, 8) - 0.6) * 5, 0, 1)[..., None]
    col = base * (1 - bare) + earth * bare
    e = pond_e(Xg, Ng)
    shore = np.clip(1 - (e - 1.0) / 0.09, 0, 1)[..., None]
    col = col * (1 - shore) + hexc("#5a4636") * shore              # a muddy rim round the water
    col = np.where((e < 1.0)[..., None], hexc("#1e2a22"), col)      # the pond's bed, seen through nothing
    rows = 0.5 + 0.5 * np.cos((Ng - GZ0) / 115.0 * 2 * math.pi)
    soil = hexc("#4e3a2e") * (0.75 + 0.35 * rows)[..., None]
    col = np.where(in_garden(Xg, Ng, 25)[..., None], soil, col)     # the herb garden's dug beds, in rows
    col = col * np.where(Ng > 1500, 0.78, 1.0)[..., None]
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


# --------------------------------------------------------------------------- the pond and the jetty
def build_pond():
    t = np.linspace(0, 2 * math.pi, 72, endpoint=False)
    rim = np.stack([PCX + PRX * 1.03 * np.cos(t), PCZ + PRZ * 1.03 * np.sin(t), np.full(len(t), WATER)], -1)
    v = np.vstack([rim, [(PCX, PCZ, WATER)]])
    k = len(rim)
    mb("water").add(v, (1, 1, 1), tris=[(i, (i + 1) % k, k) for i in range(k)])
    # lily pads, clear of the jetty
    pads = []
    while len(pads) < 22:
        a, r = RNG.uniform(0, 2 * math.pi), RNG.uniform(0.2, 0.88) ** 0.5
        x, n = PCX + PRX * r * math.cos(a), PCZ + PRZ * r * math.sin(a)
        if abs(x - JX) < 300 and n > JZ1 - 200:
            continue
        if all(math.hypot(x - p, n - q) > 150 for p, q in pads):
            pads.append((x, n))
    for (x, n) in list(pads):                          # little rafts of them
        for _ in range(RNG.integers(0, 3)):
            pads.append((x + RNG.uniform(-140, 140), n + RNG.uniform(-100, 100)))
    A.lily_pads(B, mb, RNG, [p for p in pads if pond_e(*p) < 0.95], WATER)
    # what floats on still water: duckweed in drifts toward the banks, and fallen leaves. A painted pond is never
    # one flat colour (the check marked the bare water as the picture's largest flat area)
    k = 9000
    x, n = RNG.uniform(PCX - PRX, PCX + PRX, k), RNG.uniform(PCZ - PRZ, PCZ + PRZ, k)
    e = pond_e(x, n)
    drift = B.fbm(x / 260.0 + 5, n / 260.0 + 3, 3, 71)
    ok = (e < 0.98) & (RNG.uniform(0, 1, k) < np.clip((drift - 0.42) * 3.0 + (e - 0.6) * 1.6, 0, 1))
    ok &= ~((np.abs(x - JX) < JHW + 80) & (n > JZ1 - 60))
    x, n = x[ok], n[ok]
    r = RNG.uniform(6, 14, len(x))
    B.blobs(mb("leaf"), np.stack([x, n, np.full(len(x), WATER + 1.5)], -1), np.stack([r, r * 0.9, np.full(len(x), 1.5)], -1),
            pick(RNG, ["#5a7a34", "#6a8a3a", "#4a6a2e", "#7a9a48"], len(x), 0.1), RNG, lump=0.2, rings=3, segs=6)
    k = 220
    x, n = RNG.uniform(PCX - PRX, PCX + PRX, k), RNG.uniform(PCZ - PRZ, PCZ + PRZ, k)
    ok = (pond_e(x, n) < 0.96) & ~((np.abs(x - JX) < JHW + 80) & (n > JZ1 - 60))
    x, n = x[ok], n[ok]
    yaw = RNG.uniform(0, 2 * math.pi, len(x))
    B.leaves(mb("leaf"), np.stack([x, n, np.full(len(x), WATER + 2)], -1),
             np.stack([np.cos(yaw), np.sin(yaw), np.zeros(len(x))], -1), np.broadcast_to(A.UP, (len(x), 3)),
             RNG.uniform(40, 80, len(x)), RNG.uniform(22, 40, len(x)),
             pick(RNG, ["#b99a4a", "#a8763e", "#c9b060", "#8a6a3c"], len(x), 0.1), fold=0.05)
    # reeds and cattails round the rim. Their tips must stay under the feet of anyone on the lane behind them
    # on screen: at this camera a thing h tall at depth n reaches the screen row of the ground at n + h / 0.53
    for _ in range(95):
        a = RNG.uniform(0, 2 * math.pi)
        x, n = PCX + PRX * math.cos(a) * RNG.uniform(0.9, 1.02), PCZ + PRZ * math.sin(a) * RNG.uniform(0.9, 1.02)
        if abs(x - JX) < 330 and n > PCZ:
            continue
        hmax = 380.0 if x < -1150 else max(90.0, (-1290.0 - n) * 0.5)
        h = min(RNG.uniform(220, 380), hmax)
        cnt = int(RNG.integers(6, 14))
        bx, bn = x + RNG.normal(0, 45, cnt), n + RNG.normal(0, 32, cnt)
        lean = np.stack([RNG.normal(0, 0.35, cnt), RNG.normal(-0.15, 0.3, cnt), np.zeros(cnt)], -1)
        B.blades(mb("grass"), np.stack([bx, bn, np.full(cnt, WATER - 8)], -1), lean, h * RNG.uniform(0.6, 1.1, cnt),
                 RNG.uniform(10, 18, cnt), pick(RNG, ["#6f7a3c", "#7e8448", "#5d6a34", "#8a8450", "#56602e"], cnt, 0.08), RNG)
        if h > 180 and RNG.uniform() < 0.6:
            for _ in range(RNG.integers(1, 3)):
                cx, cn = x + RNG.normal(0, 30), n + RNG.normal(0, 25)
                top = WATER + h * RNG.uniform(0.75, 0.95)
                B.tube(mb("bark"), [(cx, cn, WATER - 5), (cx + 8, cn, top - 60), (cx + 12, cn, top)], [6, 5, 4],
                       hexc("#5d6a34"), sides=4, rng=RNG)
                B.tube(mb("bark"), [(cx + 12, cn, top - 42), (cx + 13, cn, top + 6)], 10, hexc("#5a3826"), sides=6, rng=RNG)
                B.tube(mb("bark"), [(cx + 13, cn, top + 6), (cx + 14, cn, top + 40)], 2.5, hexc("#6a7a3c"), sides=4, rng=RNG)
    # stones along the bank
    for _ in range(34):
        a = RNG.uniform(0, 2 * math.pi)
        x, n = PCX + PRX * 1.04 * math.cos(a), PCZ + PRZ * 1.04 * math.sin(a)
        if abs(x - JX) < 260 and n > PCZ:
            continue
        r = RNG.uniform(40, 110)
        B.blobs(mb("stone"), [(x, n, g1(x, n) - 6)], (r, r * 0.8, r * 0.45), pick(RNG, A.STONE, 1, 0.1)[0], RNG, lump=0.22)


def build_jetty():
    w = mb("wood")
    z = JZ0 - 60.0
    boards = []
    while z > JZ1 - 70:
        boards.append(z)
        z -= RNG.uniform(58, 66)
    half = JHW + 65
    for z in boards:
        x0 = JX - half + RNG.uniform(-14, 10)
        ln = 2 * half + RNG.uniform(-16, 24)
        tilt = RNG.uniform(-0.03, 0.03)
        B.planks(w, (x0, z, 2.0 + RNG.uniform(-2, 2)), B.unit((1.0, tilt, RNG.uniform(-0.01, 0.01))), (0, 1, 0), ln,
                 RNG.uniform(50, 58), 20, pick(RNG, A.WOOD_PLANK + A.WOOD_GREY, 1, 0.08)[0], rng=RNG)
    for sx in (-1, 1):                                  # stringers under the boards
        B.tube(w, [(JX + sx * (half - 50), JZ0 - 40, -16), (JX + sx * (half - 50), JZ1 - 60, -16)], 20,
               pick(RNG, A.WOOD_DARK, 1)[0], sides=6, rng=RNG)
    for z in np.arange(JZ0 - 180, JZ1 - 30, -170):    # legs down into the water
        for sx in (-1, 1):
            x = JX + sx * (half + 10)
            B.tube(w, [(x, z, -170), (x + RNG.uniform(-8, 8), z, 0), (x, z, 30)], [24, 23, 22],
                   pick(RNG, A.WOOD_DARK, 1)[0], sides=7, rng=RNG)
    jet = mb("wood", PIECE["jetty"])                   # the two mooring posts at its end: front piece 12
    for sx in (-1, 1):
        x, n = JX + sx * 115, JZ1 - 25
        lean = sx * 10
        B.tube(jet, [(x, n, -120), (x + lean * 0.5, n, 150), (x + lean, n - 4, 340)], [32, 30, 27], hexc("#5a3a2c"),
               sides=8, rng=RNG)
        B.blobs(jet, [(x + lean, n - 4, 344)], (30, 30, 14), hexc("#6a4632"), RNG, lump=0.08)
        a = np.linspace(0, 2 * math.pi * 2.6, 40)          # a rope coiled round the post
        coil = np.stack([x + lean * 0.75 + 36 * np.cos(a), n + 36 * np.sin(a), 230 + a * 4.5], -1)
        B.rope(jet, coil, 10, hexc("#c8b48a"), rng=RNG)
    B.rope(jet, B.smooth_path([(JX - 115 + 5, JZ1 - 40, 250), (JX, JZ1 - 60, 200), (JX + 115 + 5, JZ1 - 40, 250)], 6), 8,
           hexc("#b8a47a"), rng=RNG)


# --------------------------------------------------------------------------- the houses
def build_elder():
    fr = A.door_frame((EX, EZ), -90.0)
    H = 760.0
    A.house(B, mb, RNG, fr, K.ELDER_R, H, door=0.85,
            windows=[(math.radians(-48), 420.0, 118.0, 118.0, "#3a3e44", False)],
            lower=A.WOOD_PLANK, upper=A.WOOD_GREY + A.WOOD_PLANK[:2])
    s = K.ELDER_R / 640.0
    hf = A.Xf(A.rot("Z", 0.0) @ A.rot("Y", math.radians(3.5)), (EX, EZ, H - 40))
    # a crooked crown: up, leaning west, and its tip flopped over low enough to be in the picture
    crown = [(0, 0, 60), (-20, 20, 400), (-90, 55, 700), (-220, 90, 900), (-400, 110, 1000), (-560, 115, 960),
             (-660, 110, 840), (-700, 100, 700)]
    crown_r = [540, 410, 280, 175, 112, 64, 32, 11]

    def patch(a, t):
        d1 = np.abs(np.angle(np.exp(1j * (a - 4.4)))) < 0.3
        d2 = np.abs(np.angle(np.exp(1j * (a - 1.2)))) < 0.25
        return (d1 & (t > 0.22) & (t < 0.45)) | (d2 & (t > 0.55) & (t < 0.7))
    under = A.hat(B, mb, RNG, hf, s, crown, crown_r, piece=PIECE["porch"], brim=1000.0, droop=0.27, patch=patch,
                  patch_colours=("#9a8048", "#a88a52", "#8a7040"),
                  pipe=[(400, 180, 200), (440, 215, 520), (500, 245, 740), (480, 258, 880)])
    # the porch: two posts holding up the brim, a beam, a dark lantern, a flowering vine (front piece 10)
    pc = mb("wood", PIECE["porch"])
    tops = []
    for sx in (-1, 1):
        x, n = K.DOOR_X + sx * K.PORCH_DX, K.PORCH_Z
        top = under(x, n) + 6
        pts = B.smooth_path([(x, n, -20), (x + sx * 6, n + 4, top * 0.5), (x + sx * 2, n + 8, top)], 4)
        B.tube(pc, pts, np.linspace(40, 33, len(pts)), hexc("#5a3a2c"), sides=8, rng=RNG)
        B.blobs(mb("stone", PIECE["porch"]), [(x, n, 10)], (70, 64, 34), pick(RNG, A.STONE, 1)[0], RNG, lump=0.15)
        tops.append(np.array([x + sx * 2, n + 8, top]))
    beam_z = min(t[2] for t in tops) - 24
    B.tube(pc, [(tops[0][0] - 60, tops[0][1], beam_z), ((tops[0][0] + tops[1][0]) / 2, tops[0][1] + 4, beam_z - 10),
                (tops[1][0] + 60, tops[1][1], beam_z)], 26, hexc("#6a4632"), sides=7, rng=RNG)
    lx, ln_ = K.DOOR_X + 175, K.PORCH_Z + 10
    B.tube(mb("metal", PIECE["porch"]), [(lx, ln_, beam_z - 20), (lx, ln_, beam_z - 110)], 5, hexc("#2c2c30"), sides=4, rng=RNG)
    lc = (lx, ln_, beam_z - 300)
    B.lathe(mb("metal", PIECE["porch"]), [(8, 180), (60, 160), (72, 145)], lc, hexc("#3a3a40"), segs=8)
    B.lathe(mb("metal", PIECE["porch"]), [(62, 0), (66, 14), (48, 22)], lc, hexc("#3a3a40"), segs=8)
    B.lathe(mb("glass", PIECE["porch"]), [(48, 22), (60, 80), (58, 145)], lc, hexc("#3a2c22"), segs=8)   # dark: no flame
    for a in np.linspace(0, 2 * math.pi, 4, endpoint=False) + 0.4:
        d = np.array([math.cos(a), math.sin(a), 0]) * 63
        B.tube(mb("metal", PIECE["porch"]), [np.array(lc) + d + A.UP * 18, np.array(lc) + d + A.UP * 150], 5,
               hexc("#2c2c30"), sides=4, rng=RNG)
    for t in tops:                                   # a vine up each post, flowering
        for k in range(7):
            f = (k + 0.5) / 7
            c = np.array([t[0], t[1], 0.0]) + A.UP * (t[2] * f) + RNG.normal(0, 18, 3)
            B.leaf_cloud(mb("leaf", PIECE["porch"]), RNG, c, (70, 60, 70), 22, 58, A.LEAF,
                         flower=(3, 13, A.PINK) if k > 2 else None)
    # by the door: a barrel, clay pots and firewood against the wall
    bx, bn = EX + 690 * math.cos(math.radians(-52)), EZ + 690 * math.sin(math.radians(-52))
    bc = np.array([hexc(c) for c in ("#8a5a40", "#93624a", "#9a6a55", "#93624a", "#8a5a40", "#b98a66")])
    B.lathe(mb("wood"), [(84, 0), (106, 55), (113, 118), (106, 180), (88, 232), (80, 236)], (bx, bn, 0), bc, segs=14,
            close_top=True)
    for hb in (54.0, 182.0):
        a = np.linspace(0, 2 * math.pi, 25)
        ring = np.stack([bx + np.cos(a) * 109, bn + np.sin(a) * 109, np.full(len(a), hb)], -1)
        B.tube(mb("metal"), ring, 8, hexc("#3a3a40"), sides=5, cap=False, rng=RNG)
    pot = [(56, 0), (90, 38), (98, 84), (75, 132), (54, 150), (66, 164)]
    B.lathe(mb("clay"), pot, (bx + 170, bn - 70, 0), hexc("#b5653f"), segs=12)
    B.lathe(mb("clay"), [(r * 0.7, h * 0.7) for r, h in pot], (bx + 95, bn - 150, 0), hexc("#a8583a"), segs=12)
    for row, cnt in enumerate((5, 4, 3)):                 # firewood, west of the door against the wall
        for i in range(cnt):
            a = math.radians(-128 - row * 1.5 + i * 5.6) + RNG.uniform(-0.01, 0.01)
            c = np.array([EX + 640 * math.cos(a), EZ + 640 * math.sin(a), 44 + row * 78])
            d = np.array([-math.cos(a), -math.sin(a), 0.0])
            bk = pick(RNG, A.BARK, 1)[0]
            ln = RNG.uniform(120, 160)
            B.tube(mb("wood"), [c - d * 40, c + d * ln * 0.5, c + d * ln], RNG.uniform(36, 44),
                   np.array([hexc("#d2b08a"), bk, bk]), sides=8, rng=RNG)


def build_hut2():
    door_deg = math.degrees(math.atan2(40 - HN, 1120 - HX))
    fr = A.door_frame((HX, HN), door_deg)
    H = 620.0
    A.house(B, mb, RNG, fr, K.HUT2_R, H, door=0.72,
            windows=[(math.radians(-132), 340.0, 74.0, 86.0, "#ffd27a", True)],
            lower=["#b07a60", "#a8684f", "#c08468", "#d2a08c"], upper=A.WOOD_GREY)
    s = K.HUT2_R / 640.0
    hf = A.Xf(A.rot("Z", math.radians(door_deg) + math.pi / 2) @ A.rot("X", math.radians(-5)), (HX, HN, H - 40))
    # flopped back toward the north-west, into the picture (east, it would leave the frame)
    crown = [(0, 0, 60), (-10, 15, 420), (-40, 60, 740), (-100, 140, 930), (-170, 230, 1000), (-220, 300, 960), (-240, 330, 860)]
    A.hat(B, mb, RNG, hf, s, crown, [540, 400, 262, 156, 96, 50, 12], brim=960.0, droop=0.26)
    wl = fr.p((math.cos(math.radians(-132)) * 300, math.sin(math.radians(-132)) * 300, 340))
    S.point("Hut2Window", tuple(wl), colour=(1.0, 0.72, 0.36), power=150.0, radius=0.5)


# --------------------------------------------------------------------------- the garden, the lane's furniture
def build_garden():
    north = [(GX1, GZ1)] + [(x, GZ1 + RNG.uniform(-8, 8)) for x in np.linspace(GX1 - 125, GX0 + 125, 3)] + [(GX0, GZ1), (GX0, -600)]
    rest = [(GX0, -720), (GX0, GZ0)] + [(x, GZ0) for x in np.linspace(GX0 + 125, GX1 - 125, 3)] + [(GX1, GZ0), (GX1, -700), (GX1, GZ1)]
    A.fence(B, mb, RNG, north, g1, piece=PIECE["fence"], height=(250, 300))
    A.fence(B, mb, RNG, rest, g1, height=(250, 300), broken={(3, 0.78)})
    rows = np.arange(GZ0 + 95, GZ1 - 50, 115)
    kinds = [(A.LEAF, None), (["#8a9a6a", "#7a8a5e", "#9aa874"], None), (A.LEAF_DARK, (3, 10, ["#8a6aa8", "#a07ac0"])),
             (A.LEAF, (2, 9, ["#f0c84a", "#e8b83a"]))]
    for ri, z in enumerate(rows):
        leaf, flower = kinds[ri % len(kinds)]
        for x in np.arange(GX0 + 85, GX1 - 50, 70):
            c = (x + RNG.uniform(-10, 10), z + RNG.uniform(-10, 10), 34)
            r = RNG.uniform(40, 54)
            B.leaf_cloud(mb("leaf"), RNG, c, (r, r * 0.9, min(r, 46)), 26, 46, leaf, flower=flower)
    B.lathe(mb("metal"), [(46, 0), (50, 60), (44, 110), (20, 118)], (GX1 - 90, GZ0 + 40, 0), hexc("#6a7880"), segs=12)


def build_lane_things():
    # the fingerpost on the corner where the side path leaves
    fx, fn = 90.0, -845.0
    w = mb("wood")
    B.tube(w, [(fx, fn, -20), (fx - 4, fn + 2, 300), (fx - 6, fn + 4, 545)], [24, 22, 20], hexc("#6a4e3c"), sides=7, rng=RNG)
    B.lathe(w, [(40, 0), (34, 22), (4, 40)], (fx - 6, fn + 4, 540), hexc("#5a3a2c"), segs=8)
    for (hb, d, col) in ((440.0, B.unit((1.0, -0.12, 0.04)), "#c49a74"), (345.0, B.unit((-0.75, 0.62, -0.05)), "#b98a66")):
        start = np.array([fx, fn, hb]) - d * 30
        B.planks(w, start, d, A.UP, 200, 66, 14, hexc(col), rng=RNG)
        tip = start + d * 200
        B.planks(w, tip, d, A.UP, 46, 66, 14, hexc(col), taper=0.05, rng=RNG)          # the point of the arrow
        B.planks(mb("stone"), start + d * 40 - np.cross(d, A.UP) * 9, d, A.UP, 110, 10, 4, hexc("#3a2a22"), rng=RNG)
    # the washing line, on the green between the two houses
    la, lb = np.array([330.0, 400.0]), np.array([760.0, 470.0])
    for p in (la, lb):
        B.tube(w, [(p[0], p[1], g1(*p) - 20), (p[0] + 4, p[1], g1(*p) + 460)], [18, 16], hexc("#6a4e3c"), sides=6, rng=RNG)
    za, zb = g1(*la) + 440, g1(*lb) + 440
    line = B.smooth_path([(la[0], la[1], za), ((la[0] + lb[0]) / 2, (la[1] + lb[1]) / 2, (za + zb) / 2 - 34), (lb[0], lb[1], zb)], 8)
    B.rope(w, line, 4, hexc("#d8d0c0"), rng=RNG)
    d = B.unit(np.array([lb[0] - la[0], lb[1] - la[1], 0.0]))
    for k, f in enumerate((0.16, 0.36, 0.56, 0.78)):
        p = line[int(f * (len(line) - 1))]
        hgt = RNG.uniform(150, 210)
        B.planks(mb("cloth"), p - d * 44 + A.UP * 4, -A.UP + d * RNG.uniform(-0.05, 0.05), d, hgt, RNG.uniform(84, 104), 5,
                 pick(RNG, [A.CLOTH[k % len(A.CLOTH)]], 1, 0.05)[0], bow=RNG.uniform(-0.04, 0.04), segs=3, rng=RNG)
    # the fish-drying rack west of the Elder's yard
    rx, rn = -1330.0, 120.0
    for dx in (-170, 170):
        for dn in (-50, 50):
            B.tube(w, [(rx + dx, rn + dn * 2, g1(rx + dx, rn + dn * 2) - 20), (rx + dx, rn, g1(rx, rn) + 330)], 12,
                   pick(RNG, A.WOOD_DARK, 1)[0], sides=6, rng=RNG)
    B.tube(w, [(rx - 220, rn, g1(rx, rn) + 320), (rx + 220, rn, g1(rx, rn) + 320)], 11, hexc("#7a5a4c"), sides=6, rng=RNG)
    for k in range(7):
        c = np.array([rx - 150 + k * 50, rn, g1(rx, rn) + 255])
        B.blobs(mb("stone"), [c], (14, 8, 50), pick(RNG, ["#5e6a70", "#56646c", "#6a7476"], 1)[0], RNG, lump=0.08)
        B.leaves(mb("leaf"), c - A.UP * 48, -A.UP, (0, -1, 0), 34, 30, hexc("#4e5a60"), fold=0.05)
        B.tube(mb("stone"), [c + A.UP * 46, c + A.UP * 66], 3, hexc("#b8a47a"), sides=4, rng=RNG)
    # a dark lantern on a bent post by hut 2 (every lantern in the village is out)
    px, pn = 980.0, 260.0
    post = B.smooth_path([(px, pn, -20), (px + 6, pn - 4, 330), (px + 20, pn - 10, 540), (px - 60, pn - 16, 630),
                          (px - 150, pn - 20, 620)], 4)
    B.tube(w, post, np.linspace(30, 15, len(post)), hexc("#6a4e3c"), sides=7, rng=RNG)
    hang = np.array([px - 150, pn - 20, 620.0])
    B.tube(mb("metal"), [hang, hang - A.UP * 70], 5, hexc("#2c2c30"), sides=4, rng=RNG)
    lc = (hang[0], hang[1], hang[2] - 205)
    B.lathe(mb("metal"), [(8, 135), (50, 120), (60, 108)], lc, hexc("#3a3a40"), segs=8)
    B.lathe(mb("metal"), [(52, 0), (56, 12), (40, 18)], lc, hexc("#3a3a40"), segs=8)
    B.lathe(mb("glass"), [(40, 18), (50, 60), (48, 108)], lc, hexc("#3a2c22"), segs=8)
    # mushrooms
    for (x, n, k) in ((-1300, -1150, 5), (1500, -1180, 4), (-1180, -380, 4), (180, 200, 3), (1250, 330, 4), (-200, 1450, 5)):
        if dist_at(x, n) > 60:
            A.mushrooms(B, mb, RNG, x, n, k, g1)


# --------------------------------------------------------------------------- trees, bushes, the far forest
def clear(x, n, houses=((EX, EZ, 820.0), (HX, HN, 700.0), ((GX0 + GX1) / 2, (GZ0 + GZ1) / 2, 420.0),
                         (-1330.0, 120.0, 330.0), (545.0, 435.0, 280.0))):
    if pond_e(x, n) < 1.18:
        return False
    return all(math.hypot(x - c0, n - c1) > r for c0, c1, r in houses)


def build_trees():
    spots = []
    for (x, n) in S.scatter(22, (-4200, -2600, -1250, 1500), min_dist=380, spacing=560):
        if clear(x, n) and (x < -1650 or n > 300):
            spots.append((x, n))
    for (x, n) in S.scatter(22, (-1200, 300, 4200, 2200), min_dist=350, spacing=560):
        if clear(x, n) and (n > 1650 or x > 2000 or x < -1250):
            spots.append((x, n))
    for (x, n) in S.scatter(12, (1700, -1000, 4200, 400), min_dist=380, spacing=520):
        if clear(x, n):
            spots.append((x, n))
    for (x, n) in S.scatter(40, (-4600, 2200, 4600, 5200), min_dist=300, spacing=560):
        if clear(x, n):
            spots.append((x, n))
    for (x, n) in spots:
        r = RNG.uniform(100, 170) * (1.3 if n > 2200 else 1.0)
        A.tree(B, mb, RNG, (x, n, g1(x, n) - 20), r, RNG.uniform(2200, 3200), spread=0.85 if n < 2200 else 1.0)
    # bushes: low in front of the lane, fuller beside and behind it
    for (x, n) in S.scatter(24, (-200, -3200, 3200, -1450), min_dist=160, spacing=260):
        if clear(x, n):
            s = RNG.uniform(90, 140)
            B.leaf_cloud(mb("leaf"), RNG, (x, n, g1(x, n) + s * 0.45), (s * 1.3, s * 1.1, s * 0.6), int(s * 0.9), 62,
                         A.LEAF + A.LEAF_DARK[:2], flower=(6, 12, A.PINK) if RNG.uniform() < 0.3 else None)
    for (x, n) in S.scatter(30, (-3000, -1450, 3200, 1600), min_dist=180, max_dist=900, spacing=250):
        if clear(x, n):
            s = RNG.uniform(120, 200)
            B.leaf_cloud(mb("leaf_dark" if RNG.uniform() < 0.5 else "leaf"), RNG, (x, n, g1(x, n) + s * 0.5),
                         (s * 1.3, s * 1.1, s * 0.75), int(s * 0.9), 72, A.LEAF_DARK + A.LEAF[:3],
                         flower=(8, 13, A.PINK) if RNG.uniform() < 0.25 else None)
    # the forest behind: undergrowth on the floor and foliage at mid height between the trunks, so no gap in
    # the back of the picture opens onto the far wall (the Vivi house's forest does the same)
    rng = np.random.default_rng(77)
    for _ in range(60):
        x, n = rng.uniform(-3400, 3400), rng.uniform(1500, 4800)
        if not clear(x, n):
            continue
        s_ = rng.uniform(240, 480)
        B.leaf_cloud(mb("leaf_dark"), rng, (x, n, g1(x, n) + s_ * 0.55), (s_ * 1.3, s_ * 1.1, s_ * 0.75), int(s_ * 0.9),
                     rng.uniform(80, 110), A.LEAF_DARK if rng.uniform() < 0.7 else A.LEAF)
    for _ in range(55):
        x, n = rng.uniform(-3400, 3400), rng.uniform(2000, 5000)
        s_ = rng.uniform(280, 540)
        B.leaf_cloud(mb("leaf_dark" if rng.uniform() < 0.75 else "leaf"), rng, (x, n, rng.uniform(800, 2300)),
                     (s_ * 1.3, s_, s_ * 0.6), int(s_ * 0.8), rng.uniform(85, 115), A.LEAF_DARK + A.LEAF[:2], droop=0.5)
    bd = B.MB()                                         # the far wall of forest
    bd.add([(-9000, 5600, -200), (9000, 5600, -200), (9000, 5600, 5600), (-9000, 5600, 5600)], (1, 1, 1),
           quads=[(0, 1, 2, 3)])
    bd.build("backdrop", MATS["backdrop"], shadow=False)


def build_grass():
    def keep(x, n):
        ok = (pond_e(x, n) > 1.06) & (dist_at(x, n) > 26)
        ok &= np.hypot(x - EX, n - EZ) > K.ELDER_R + 90
        ok &= np.hypot(x - HX, n - HN) > K.HUT2_R + 80
        ok &= ~in_garden(x, n, -40)
        return ok

    def tall(x, n):
        return np.clip((dist_at(x, n) - 30) / 380.0, 0.45, 1.0)
    A.grass(B, mb, RNG, (-3400, -3700, 3400, 4400), keep, gh, density=ARGS["grass"], tall=tall)
    # fallen leaves and thatch on the lane and the yard
    k = 650
    x, n = RNG.uniform(-1600, 1500, k), RNG.uniform(-1500, 450, k)
    ok = (pond_e(x, n) > 1.02) & (np.hypot(x - EX, n - EZ) > K.ELDER_R + 60)
    x, n = x[ok], n[ok]
    yaw = RNG.uniform(0, 2 * math.pi, len(x))
    B.leaves(mb("leaf"), np.stack([x, n, gh(x, n) + 6], -1), np.stack([np.cos(yaw), np.sin(yaw), np.zeros(len(x))], -1),
             np.broadcast_to(A.UP, (len(x), 3)) + RNG.normal(0, 0.25, (len(x), 3)), RNG.uniform(46, 86, len(x)),
             RNG.uniform(24, 44, len(x)), pick(RNG, ["#b99a4a", "#a8763e", "#c9b060", "#8a6a3c", "#9aa04a"], len(x), 0.1))
    k = 260
    x, n = RNG.uniform(-1300, 1300, k), RNG.uniform(-1400, 400, k)
    ok = (pond_e(x, n) > 1.02) & (np.hypot(x - EX, n - EZ) > K.ELDER_R + 60)
    x, n = x[ok], n[ok]
    yaw = RNG.uniform(0, math.pi, len(x))
    Ld = np.stack([np.cos(yaw), np.sin(yaw), RNG.uniform(-0.05, 0.1, len(x))], -1)
    B.planks(mb("wood"), np.stack([x, n, gh(x, n) + 8], -1), Ld, np.cross(A.UP, Ld), RNG.uniform(60, 170, len(x)),
             RNG.uniform(12, 30, len(x)), 7, pick(RNG, A.WOOD_ROOF + A.WOOD_ROOF_OLD, len(x), 0.1),
             taper=RNG.uniform(0.3, 1.0, len(x)), rng=RNG)
    # pebbles and edging stones on the path
    k = 900
    x, n = RNG.uniform(-1400, 1400, k), RNG.uniform(-1450, 450, k)
    d = dist_at(x, n)
    ok = (pond_e(x, n) > 1.02) & ((d < 1) | ((d > 25) & (d < 90) & (RNG.uniform(0, 1, k) < 0.5)))
    x, n, d = x[ok], n[ok], d[ok]
    big = d > 1
    r = np.where(big[:, None], np.stack([RNG.uniform(34, 70, len(x)), RNG.uniform(28, 56, len(x)), RNG.uniform(14, 28, len(x))], -1),
                 np.stack([RNG.uniform(10, 26, len(x)), RNG.uniform(9, 22, len(x)), RNG.uniform(5, 11, len(x))], -1))
    B.blobs(mb("stone"), np.stack([x, n, gh(x, n) + 3], -1), r,
            np.where(big[:, None], pick(RNG, ["#7c746a", "#8a8074", "#6e7252", "#93877a"], len(x), 0.1),
                     pick(RNG, ["#c49a84", "#b88a74", "#d2ab94", "#a8907f"], len(x), 0.1)), RNG, lump=0.22, rings=4, segs=6)


# --------------------------------------------------------------------------- materials, light, render
MATS = {
    "wood": B.mat_wood(), "stone": B.mat_rough("stone", 2.4, 0.3), "bark": B.mat_bark(),
    "leaf": B.mat_leaf("leaf", 0.3), "leaf_dark": B.mat_leaf("leaf_dark", 0.2), "grass": B.mat_leaf("grass", 0.12),
    "gobo": B.mat_leaf("gobo", 0.0), "ground": B.mat_ground(),
    "metal": B.mat_rough("metal", 6.0, 0.2, rough=0.55, bump=0.3), "clay": B.mat_rough("clay", 4.0, 0.18, rough=0.7, bump=0.3),
    "cap": B.mat_rough("cap", 9.0, 0.16, rough=0.5, bump=0.2), "glow": B.mat_emit("glow", "#ffcf5a", 5.0),
    "backdrop": B.mat_backdrop(), "water": A.mat_water(B), "glass": A.mat_glass(B), "cloth": A.mat_cloth(B),
}


def main():
    build_ground()
    build_pond()
    build_jetty()
    build_elder()
    build_hut2()
    build_garden()
    build_lane_things()
    build_trees()
    build_grass()
    for (mat, piece), m in MBS.items():
        m.build(f"{mat}_{piece}", MATS[mat], pass_index=piece)
    pools = [((250, -1150), (1050, 400)), ((-620, -330), (560, 440)), ((-650, -2000), (820, 540)),
             ((950, -350), (540, 460)), ((520, 450), (440, 300)), ((-1400, -900), (360, 300)), ((-520, 420), (420, 260)),
             ((1300, -1900), (520, 420))]
    A.canopy(B, np.random.default_rng(909), SUN, pools, (-3800, -4200, 3800, 5000), MATS["gobo"],
             edge=lambda x, n: max(abs(x) / 2150.0, (n - 1500.0) / 2200.0, (-3100.0 - n) / 900.0))
    S.sun(direction=tuple(SUN), energy=8.5, colour=(1.0, 0.84, 0.68), sky="#a4b0aa", sky_strength=0.5)
    S.render()


main()

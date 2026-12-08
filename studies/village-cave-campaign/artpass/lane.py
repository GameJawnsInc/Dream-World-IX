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

The follow-up pass (Fable 5.2), on the same camera, plan and front pieces:
  - the pond is open dark water again (duckweed only in drifts along its banks), its reeds low where they stand in
    the bottom of the picture; the Fisher's boat lies upturned on the east bank with his creels, oars and a bucket:
    the fish stopped biting when the lamp-stone went dark;
  - hut 2's window is dark (only the inn is lit in this village), its lantern hangs dark by its door;
  - the Elder's hat is tipped back so the two tiers of boards and the rope belt show, the porch lantern hangs outside
    the east post, not in the door's opening, and the vines keep off the door;
  - what the occlusion audit found is moved or cut (the fingerpost's east arrow, bushes before the walk, the garden's
    west fence, now part of front piece 11); every bush is tested against the walk as it is placed;
  - the paving is worn through to earth in patches, weeds in its joints; the trunks carry lichen and ivy; the bottom
    of the picture and its right edge fall into leaf shade.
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
PROJECT, HIDES = A.occluder(S)            # would a thing in the plate stand before a walker on screen?

MBS = {}


def mb(mat, piece=0):
    return MBS.setdefault((mat, piece), B.MB())


# --------------------------------------------------------------------------- the ground
NPZ = S.npz
X0, Z0, CELL = float(NPZ["x0"]), float(NPZ["z0"]), float(NPZ["cell"])
DIST = NPZ["dist"]
_e = NPZ["mask"] > 0                      # how far inside the walk (to 240): erosions, Blender has no scipy
DIN = np.zeros(_e.shape)
for _ in range(int(240 / CELL) + 1):
    DIN += _e * CELL
    _e = _e & np.roll(_e, 1, 0) & np.roll(_e, -1, 0) & np.roll(_e, 1, 1) & np.roll(_e, -1, 1)


def dist_at(x, n):
    """Distance from the walkable floor (0 on it), vectorised."""
    H, W = DIST.shape
    i = np.clip(((np.asarray(n, float) - Z0) / CELL).astype(int), 0, H - 1)
    j = np.clip(((np.asarray(x, float) - X0) / CELL).astype(int), 0, W - 1)
    return DIST[i, j]


def dist_in(x, n):
    """How far inside the walkable floor a point is (0 off it)."""
    H, W = DIN.shape
    i = np.clip(((np.asarray(n, float) - Z0) / CELL).astype(int), 0, H - 1)
    j = np.clip(((np.asarray(x, float) - X0) / CELL).astype(int), 0, W - 1)
    return DIN[i, j]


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
    # old paving, worn through to packed earth in patches (the square's), more of them toward the walk's edges
    worn = np.clip((B.fbm(Xg / 360.0 + 3, Ng / 360.0 + 7, 3, 17) - 0.58) * 4.0, 0, 1)
    rimw = np.clip(1 - dist_in(Xg, Ng) / 150.0, 0, 1)
    worn = np.maximum(worn, rimw * np.clip((B.fbm(Xg / 220.0 + 9, Ng / 220.0 + 1, 3, 23) - 0.45) * 3.0, 0, 1))
    m = m * (1.0 - 0.75 * worn)
    moss = B.fbm(Xg / 420.0 + 2, Ng / 420.0 + 9, 4, 3)
    base = np.where((moss > 0.55)[..., None], hexc("#44542e"), hexc("#38462c"))
    earth = hexc("#946a58")
    bare = np.clip((B.fbm(Xg / 300.0 + 30, Ng / 300.0, 3, 8) - 0.6) * 5, 0, 1)[..., None]
    col = base * (1 - bare) + earth * bare
    mott = B.fbm(Xg / 160.0 + 11, Ng / 160.0 + 3, 3, 61)[..., None]
    packed = hexc("#8a6450") * (1 - mott) + hexc("#74523f") * mott       # the walk's own soil where the paving is gone
    onwalk = np.clip(1 - (D - 20.0) / 60.0, 0, 1)[..., None]
    col = col * (1 - onwalk) + packed * onwalk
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
    while len(pads) < 30:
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
    # (follow-up: in drifts along the banks only. From bank to bank it read as a lawn, not as water)
    # and a thin scatter of flecks over the open water: bare, it was one flat dark sheet at game size
    ok = (e < 0.98) & (RNG.uniform(0, 1, k) < np.maximum(np.clip((drift - 0.5) * 2.5, 0, 1) * np.clip((e - 0.7) / 0.2, 0, 1),
                                                         0.11 * np.clip((drift - 0.3) * 4.0, 0, 1)))
    ok &= ~((np.abs(x - JX) < JHW + 80) & (n > JZ1 - 60))
    x, n = x[ok], n[ok]
    r = RNG.uniform(6, 14, len(x))
    B.blobs(mb("leaf"), np.stack([x, n, np.full(len(x), WATER + 1.5)], -1), np.stack([r, r * 0.9, np.full(len(x), 1.5)], -1),
            pick(RNG, ["#5a7a34", "#6a8a3a", "#4a6a2e", "#7a9a48"], len(x), 0.1), RNG, lump=0.2, rings=3, segs=6)
    k = 240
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
        if n < -1850 and x > -1150:                   # the bottom of the picture: low sedge, no tall cattails
            hmax = min(hmax, 150.0)
            if RNG.uniform() < 0.45:
                continue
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
    # tipped back (the square's huts'): the wall's two tiers of boards and its rope belt show under the brim
    hf = A.Xf(A.rot("X", math.radians(-5.0)) @ A.rot("Y", math.radians(3.5)), (EX, EZ, H - 40))
    # a crooked crown: up, leaning west, and its tip flopped over low enough to be in the picture
    crown = [(0, 0, 60), (-20, 20, 390), (-90, 55, 670), (-220, 90, 850), (-400, 110, 940), (-560, 115, 900),
             (-660, 110, 790), (-700, 100, 660)]
    crown_r = [540, 410, 280, 175, 112, 64, 32, 11]

    def patch(a, t):
        d1 = np.abs(np.angle(np.exp(1j * (a - 4.4)))) < 0.3
        d2 = np.abs(np.angle(np.exp(1j * (a - 1.2)))) < 0.25
        return (d1 & (t > 0.22) & (t < 0.45)) | (d2 & (t > 0.55) & (t < 0.7))
    print("elder hat: the crown's highest canvas row", min(PROJECT(*hf.p(np.array(c, float) * s))[1] for c in crown))
    under = A.hat(B, mb, RNG, hf, s, crown, crown_r, piece=PIECE["porch"], brim=1000.0, droop=0.27, patch=patch,
                  patch_colours=("#9a8048", "#a88a52", "#8a7040"), fringe_front=0.55,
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
    # the porch's dark lantern (the village's, lib.dark_lantern) hangs from the beam's west end, outside the post, against
    # the wall's pale upper boards: in the door's opening, the first pass's, it hid the door the player is looking for
    # (and off the east end, the first try, the vine and the window behind it swallowed it)
    A.dark_lantern(B, mb, RNG, (tops[0][0] - 56, tops[0][1], beam_z - 16), chain=70.0, scale=1.15, piece=PIECE["porch"])
    for ti, t in enumerate(tops):                    # a flowering vine up the east post only
        for k in range(7):
            if ti == 0:
                continue
            f = (k + 0.5) / 7
            out = np.array([1.0, 0.0, 0.0]) * 16                            # it leans away from the door
            c = np.array([t[0], t[1], 0.0]) + A.UP * (t[2] * f) + out + RNG.normal(0, 14, 3)
            B.leaf_cloud(mb("leaf", PIECE["porch"]), RNG, c, (56, 50, 62), 18, 52, A.LEAF,
                         flower=(3, 12, A.PINK) if k > 2 else None)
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
            windows=[(math.radians(-132), 340.0, 74.0, 86.0, "#3a3e44", False)],     # dark: only the inn is lit
            lower=["#b07a60", "#a8684f", "#c08468", "#d2a08c"], upper=A.WOOD_GREY)
    s = K.HUT2_R / 640.0
    hf = A.Xf(A.rot("Z", math.radians(door_deg) + math.pi / 2) @ A.rot("X", math.radians(-5)), (HX, HN, H - 40))
    # flopped back toward the north-west, into the picture (east, it would leave the frame)
    crown = [(0, 0, 60), (-10, 15, 420), (-40, 60, 740), (-100, 140, 930), (-170, 230, 1000), (-220, 300, 960), (-240, 330, 860)]
    A.hat(B, mb, RNG, hf, s, crown, [540, 400, 262, 156, 96, 50, 12], brim=960.0, droop=0.26)
    # by its door: a water butt and a pot of flowers (the square's huts')
    for deg, kind in ((door_deg + 40, "butt"), (door_deg - 36, "pot")):
        a = math.radians(deg)
        q = (HX + math.cos(a) * (K.HUT2_R + 80), HN + math.sin(a) * (K.HUT2_R + 80))
        if HIDES(q[0], q[1], 60, top=260.0):
            print("hut 2:", kind, "would stand before the walk: left out")
            continue
        if kind == "butt":
            A.barrel(B, mb, RNG, (q[0], q[1], g1(*q)), r=58.0, h=140.0, lid=True)
        else:
            B.lathe(mb("clay"), [(46, 0), (74, 32), (80, 70), (62, 108), (44, 122), (54, 134)], (q[0], q[1], g1(*q)),
                    hexc("#b5653f"), segs=12)
            B.leaf_cloud(mb("leaf"), RNG, (q[0], q[1], g1(*q) + 160.0), (52, 52, 40), 18, 34, A.LEAF, flower=(3, 10, A.PINK))


# --------------------------------------------------------------------------- the garden, the lane's furniture
def build_garden():
    # (follow-up: lower, as the square's fence, so the herbs show over it; and the west run below the gate is in the
    # piece too: in the plate its posts stood before a walker on the path north of the garden, the audit found)
    north = [(GX1, GZ1)] + [(x, GZ1 + RNG.uniform(-8, 8)) for x in np.linspace(GX1 - 125, GX0 + 125, 3)] + [(GX0, GZ1), (GX0, -600)]
    west = [(GX0, -720), (GX0, -830), (GX0, GZ0)]
    rest = [(GX0, GZ0)] + [(x, GZ0) for x in np.linspace(GX0 + 125, GX1 - 125, 3)] + [(GX1, GZ0), (GX1, -700), (GX1, GZ1)]
    A.fence(B, mb, RNG, north, g1, piece=PIECE["fence"], height=(205, 250))
    A.fence(B, mb, RNG, west, g1, piece=PIECE["fence"], height=(205, 250))
    A.fence(B, mb, RNG, rest, g1, height=(205, 250), broken={(2, 0.78)})
    rows = np.arange(GZ0 + 95, GZ1 - 50, 115)
    kinds = [(A.LEAF, (4, 12, ["#f2e9d8", "#f4f0e6"])), (["#8fa890", "#7f9a86", "#9cb49a"], None),
             (A.LEAF_DARK, (6, 13, ["#8a6aa8", "#a07ac0"])), (A.LEAF, (5, 12, ["#f0c84a", "#e8b83a"]))]
    for ri, z in enumerate(rows):
        leaf, flower = kinds[ri % len(kinds)]
        for x in np.arange(GX0 + 85, GX1 - 50, 70):
            r = RNG.uniform(44, 58)
            tall = 1.0 + 0.5 * (ri % 2)                     # every other row stands higher: sage, then beans
            c = (x + RNG.uniform(-10, 10), z + RNG.uniform(-10, 10), 30 + 24 * tall)
            B.leaf_cloud(mb("leaf"), RNG, c, (r, r * 0.9, min(r, 46) * tall), 26, 44, leaf, flower=flower)
    B.lathe(mb("metal"), [(46, 0), (50, 60), (44, 110), (20, 118)], (GX1 - 90, GZ0 + 40, 0), hexc("#6a7880"), segs=12)


def build_lane_things():
    # the fingerpost on the corner where the side path leaves
    fx, fn = 70.0, -845.0                              # (follow-up: 20 west, its east arrow shorter: it hung before the side path)
    w = mb("wood")
    B.tube(w, [(fx, fn, -20), (fx - 4, fn + 2, 300), (fx - 6, fn + 4, 545)], [24, 22, 20], hexc("#6a4e3c"), sides=7, rng=RNG)
    B.lathe(w, [(40, 0), (34, 22), (4, 40)], (fx - 6, fn + 4, 540), hexc("#5a3a2c"), segs=8)
    for (hb, d, col, ln_) in ((440.0, B.unit((1.0, -0.12, 0.04)), "#c49a74", 128.0),
                              (345.0, B.unit((-0.75, 0.62, -0.05)), "#b98a66", 200.0)):
        start = np.array([fx, fn, hb]) - d * 30
        B.planks(w, start, d, A.UP, ln_, 66, 14, hexc(col), rng=RNG)
        tip = start + d * ln_
        B.planks(w, tip, d, A.UP, 46, 66, 14, hexc(col), taper=0.05, rng=RNG)          # the point of the arrow
        B.planks(mb("stone"), start + d * 40 - np.cross(d, A.UP) * 9, d, A.UP, ln_ * 0.55, 10, 4, hexc("#3a2a22"), rng=RNG)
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
    px, pn = 930.0, 250.0                               # (follow-up: clear of the washing line, its arm toward the door)
    print("lantern post hides a walker:", HIDES(px, pn, 40, top=640.0), HIDES(px + 150, pn, 60, top=640.0, up=380.0))
    A.lantern_post(B, mb, RNG, (px, pn), g1, arm=(1.0, -0.1), height=600.0)
    # mushrooms
    for (x, n, k) in ((-1300, -1150, 5), (1500, -1180, 4), (-1330, -420, 4), (180, 200, 3), (1250, 330, 4), (-200, 1450, 5)):
        if dist_at(x, n) > 60:
            A.mushrooms(B, mb, RNG, x, n, k, g1, spread=70)


# --------------------------------------------------------------------------- the pond's east bank: the Fisher's idle gear
def build_bank():
    """The fish stopped biting when the lamp-stone went dark: the boat is out of the water, keel up on two logs, the
    oars shipped against it, the creels empty beside it. All of it low (the bottom third of the picture) and tested
    against the walk."""
    w = mb("wood")
    cx, cn = BOAT
    g = g1(cx, cn)
    yaw = math.radians(24.0)
    Rz = A.rot("Z", yaw)
    L, beam, depth = 300.0, 112.0, 132.0           # half-length, half-beam, the keel's height when upturned

    def W(p):
        return np.asarray(p, float) @ Rz.T + np.array([cx, cn, g + 16.0])
    ts = np.linspace(-1, 1, 23)
    ph = np.linspace(0, math.pi, 15)
    b = beam * (1 - np.clip(ts, 0, 1) ** 2.3) ** 0.62 * (0.78 + 0.22 * (1 + np.clip(ts, -1, 0)))
    d = depth * (1 - 0.3 * np.clip(ts, 0, 1) ** 3) * (0.9 + 0.1 * (1 + np.clip(ts, -1, 0)))
    sheer = 26.0 * ts ** 2                          # the gunwale's sweep: upturned, bow and stern stand off the ground
    V = np.stack([np.broadcast_to((ts * L)[:, None], (len(ts), len(ph))), b[:, None] * np.cos(ph)[None, :],
                  sheer[:, None] * (1 - np.sin(ph))[None, :] + d[:, None] * np.sin(ph)[None, :] ** 0.6], -1)
    # clinker-built: seven strakes a side, each its own strip (flat-shaded, a dark lap under its upper edge), the two
    # by the gunwale in old teal paint worn back to the wood, the rest tarred, darkest along the keel
    nph = len(ph)
    for j in range(nph - 1):
        side = min(j, nph - 2 - j)                                          # 0 at the gunwale ... 6 at the keel
        if side < 2:
            base = pick(RNG, ["#4f7670", "#5a807a", "#466a66"], 1, 0.05)[0]
            wornw = pick(RNG, A.WOOD_GREY, 1, 0.05)[0]
            f = np.clip((B.fbm(ts * 3.1 + j, ts * 0 + j * 1.7, 3, 40 + j) - 0.42) * 3.5, 0, 1)[:, None]
            col = base * (1 - f) + wornw * f
        else:
            col = np.broadcast_to(pick(RNG, ["#4e4038", "#584840", "#463a34", "#5e4e42"], 1, 0.05)[0] * (1.0 - 0.07 * (side - 2)),
                                  (len(ts), 3)) * RNG.uniform(0.92, 1.08, (len(ts), 1))
        lo, hi = (j, j + 1) if j < nph // 2 else (j + 1, j)                 # lo = the edge nearer the gunwale
        strip = np.stack([V[:, lo] * np.array([1, 1.035, 1.0]), V[:, hi]], 1)       # the lower edge stands proud: the lap
        cc = np.stack([col * 0.7, col], 1)
        ii = np.arange(len(ts) * 2).reshape(len(ts), 2)
        q = np.stack([ii[:-1, 0], ii[:-1, 1], ii[1:, 1], ii[1:, 0]], -1)
        w.add(W(strip.reshape(-1, 3)), cc.reshape(-1, 3), quads=q, smooth=False)
    st = V[0]                                                               # the transom
    cen = st.mean(0)
    w.add(W(np.vstack([st, cen[None]])), hexc("#6a5a50"), tris=[(i, i + 1, len(st)) for i in range(len(st) - 1)])
    keel = V[:, len(ph) // 2]
    for i in range(len(ts) - 1):                                            # the keel: a board on edge, a skeg aft
        hk = 16.0 + 26.0 * max(0.0, -ts[i] - 0.3)
        a0, a1 = W(keel[i] + np.array([0, 0, hk * 0.5 - 2])), W(keel[i + 1] + np.array([0, 0, hk * 0.5 - 2]))
        B.planks(w, a0, a1 - a0, A.UP, float(np.linalg.norm(a1 - a0)) + 2, hk, 12, hexc("#6a5648"), rng=RNG)
    for j in (0, len(ph) - 1):                                              # the gunwales' rubbing strakes, bare wood
        B.tube(w, W(V[:, j] * np.array([1, 1.05, 1.0])), 9.0, hexc("#a08064"), sides=6, rng=RNG)
    for tt in (-0.55, 0.5):                                                 # the two logs it lies on
        c0, c1 = W((tt * L, -beam - 50, -4.0)), W((tt * L, beam + 50, -4.0))
        B.tube(mb("bark"), [c0, (c0 + c1) / 2, c1], 22.0, pick(RNG, A.BARK, 1)[0], sides=8, rng=RNG)
    # the oars, shipped against its side
    for k, off in enumerate((-40.0, 60.0)):
        a0, a1 = W((off - 210, -beam - 78 - k * 16, -6.0)), W((off + 150, -beam * 0.82, depth * 0.52))
        B.tube(w, [a0, (a0 + a1) / 2, a1], [9, 10, 11], hexc("#b08a6a"), sides=6, rng=RNG)
        dv = B.unit(a0 - a1)
        B.planks(w, a0 - dv * 6, dv, np.cross(dv, A.UP), 120, 44, 7, hexc("#9a7a5e"), taper=0.75, rng=RNG)
    # creels: wicker baskets, empty, one on its side; a coil of rope
    for (ox, on, tip) in ((-360.0, -150.0, False), (-420.0, -30.0, False), (-470.0, -170.0, True)):
        p = W((ox, on, -16.0))
        p[2] = g1(p[0], p[1])
        prof = [(30, 0), (44, 26), (48, 58), (40, 84), (30, 92)]
        if tip:
            ax = np.array([math.cos(yaw + 1.9), math.sin(yaw + 1.9), 0.12])
            pts = [p + A.UP * 42 + ax * h for (_r, h) in prof]
            B.tube(mb("clay"), pts, [r for (r, _h) in prof], hexc("#8a6e44"), sides=10, rng=RNG)
            B.tube(mb("stone"), [pts[-1] - ax * 6, pts[-1] + ax * 2], 27, hexc("#2a2018"), sides=10, rng=RNG)
        else:
            B.lathe(mb("clay"), prof, tuple(p), np.array([hexc(c) for c in ("#8a6e44", "#9a7c50", "#80643e", "#927448", "#846a42")]),
                    segs=12)
            B.lathe(mb("stone"), [(0.5, 86), (29, 90)], tuple(p), hexc("#2a2018"), segs=12)
        for hb in (22.0, 62.0):
            if not tip:
                a = np.linspace(0, 2 * math.pi, 21)
                rr = 45 if hb < 40 else 47
                B.tube(mb("clay"), np.stack([p[0] + np.cos(a) * rr, p[1] + np.sin(a) * rr, np.full(len(a), p[2] + hb)], -1), 3.2,
                       hexc("#5e4630"), sides=4, cap=False, rng=RNG)
    p = W((330.0, -beam - 120, -16.0))
    p[2] = g1(p[0], p[1])
    a = np.linspace(0, 2 * math.pi * 4.2, 70)
    B.rope(w, np.stack([p[0] + (58 - a * 1.2) * np.cos(a), p[1] + (58 - a * 1.2) * np.sin(a), p[2] + 8 + a * 1.1], -1), 7,
           hexc("#b8a47a"), rng=RNG)
    bk = W((-300.0, beam + 120.0, -16.0))                                   # his bucket
    A.barrel(B, mb, RNG, (bk[0], bk[1], g1(bk[0], bk[1])), r=40.0, h=74.0, lid=False,
             colours=("#9a8f80", "#8b8378", "#a8684f", "#77706a"))
    print("boat hides a walker:", HIDES(cx, cn, 330.0, top=g + 170.0))
    # two old mooring stakes in the shallows off the bank, a rope still on one
    for (x, n, h) in ((300.0, -1960.0, 120.0), (230.0, -2110.0, 90.0)):
        if pond_e(x, n) < 1.0:
            B.tube(w, [(x, n, WATER - 80), (x + 5, n, WATER + h * 0.6), (x + 9, n - 3, WATER + h)], [15, 14, 12],
                   pick(RNG, A.WOOD_DARK, 1)[0], sides=7, rng=RNG)
            print("mooring stake hides a walker:", HIDES(x, n, 16, top=WATER + h))


# --------------------------------------------------------------------------- trees, bushes, the far forest
def clear(x, n, houses=((EX, EZ, 820.0), (HX, HN, 700.0), ((GX0 + GX1) / 2, (GZ0 + GZ1) / 2, 420.0),
                         (-1330.0, 120.0, 330.0), (545.0, 435.0, 280.0))):
    if pond_e(x, n) < 1.18:
        return False
    return all(math.hypot(x - c0, n - c1) > r for c0, c1, r in houses)


BOAT = (640.0, -1990.0)                    # the upturned boat on the pond's east bank


def near_boat(x, n, r=520.0):
    return math.hypot(x - BOAT[0], (n - BOAT[1]) * 1.3) < r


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
    for ti, (x, n) in enumerate(spots):
        r = RNG.uniform(100, 170) * (1.3 if n > 2200 else 1.0)
        h = RNG.uniform(2200, 3200)
        # each tree grows from its own seed, so changing one leaves the rest (and everything placed after) as it was.
        # The trees round the two hats keep their boughs to themselves (only the crown, above the frame): a bough's
        # leaves before a hat's flopped tip hid the silhouettes the room is known by. Near ones have smaller leaves.
        tr = np.random.default_rng(4100 + ti)
        by_hat = math.hypot(x + 1100.0, n - 950.0) < 1500.0 or math.hypot(x - 1350.0, n - 900.0) < 1300.0
        A.tree(B, mb, tr, (x, n, g1(x, n) - 20), r, h, spread=0.85 if n < 2200 else 1.0, clouds=0 if by_hat else 3,
               lichen=int(tr.uniform(40, 90)) if n < 2600 else 0, ivy=(n < 2600 and tr.uniform() < 0.5),
               leaf_scale=0.8 if n < 1300 else 1.0)
    # bushes: low in front of the lane, fuller beside and behind it
    for (x, n) in S.scatter(24, (-200, -3200, 3200, -1450), min_dist=160, spacing=260):
        if clear(x, n) and not near_boat(x, n):
            s = RNG.uniform(70, 115) * (0.85 if n < -2300 else 1.0)      # the bottom third: low shrubs only
            if HIDES(x, n, s * 1.3, top=s * 1.1):
                continue
            near = n < -2300                               # smaller leaves near the camera (the square's)
            B.leaf_cloud(mb("leaf"), RNG, (x, n, g1(x, n) + s * 0.45), (s * 1.3, s * 1.1, s * 0.6), int(s * (1.6 if near else 0.9)),
                         42 if near else 56,
                         A.LEAF + A.LEAF_DARK[:2], flower=(6, 12, A.PINK) if RNG.uniform() < 0.3 else None)
    for (x, n) in S.scatter(30, (-3000, -1450, 3200, 1600), min_dist=180, max_dist=900, spacing=250):
        if clear(x, n):
            s = RNG.uniform(120, 200)
            if HIDES(x, n, s * 1.35, top=s * 1.3):
                continue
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
        t = np.clip((dist_at(x, n) - 30) / 380.0, 0.45, 1.0) * np.where(n < -2300, 0.8, 1.0)
        return t * np.clip(np.hypot(x - BOAT[0], (n - BOAT[1]) * 1.3) / 420.0, 0.35, 1.0)      # trodden round the boat
    A.grass(B, mb, RNG, (-3400, -3700, 3400, 4400), keep, gh, density=ARGS["grass"], tall=tall, weeds=0.6)
    # weeds in the paving's joints, thickest toward its edges (the square's)
    k = 5200
    x, n = RNG.uniform(-1500, 1500, k), RNG.uniform(-2000, 450, k)
    di = dist_in(x, n)
    ok = (di > 0) & ~((np.abs(x - JX) < JHW + 70) & (n < JZ0 - 40))             # not on the jetty's boards
    ok &= RNG.uniform(0, 1, k) < 0.12 + 0.5 * np.clip(1 - di / 130.0, 0, 1) + 0.4 * (B.fbm(x / 300.0 + 4, n / 300.0 + 8, 2, 91) > 0.6)
    x, n = x[ok], n[ok]
    per, T = 5, len(x)
    ang = RNG.uniform(0, 2 * math.pi, (T, per))
    bx = (x[:, None] + np.cos(ang) * RNG.uniform(0, 14, (T, per))).ravel()
    bn = (n[:, None] + np.sin(ang) * RNG.uniform(0, 14, (T, per))).ravel()
    lean = np.stack([np.cos(ang).ravel(), np.sin(ang).ravel(), np.zeros(T * per)], -1) * RNG.uniform(0.4, 1.2, (T * per, 1))
    B.blades(mb("grass"), np.stack([bx, bn, gh(bx, bn)], -1), lean, RNG.uniform(18, 46, T * per), RNG.uniform(6, 10, T * per),
             np.repeat(pick(RNG, A.GRASS[:6] + ["#6f7a3c", "#7e8448"], T, 0.14), per, axis=0), RNG)
    # fallen leaves and thatch on the lane and the yard
    k = 650
    x, n = RNG.uniform(-1600, 1500, k), RNG.uniform(-1500, 450, k)
    ok = (pond_e(x, n) > 1.02) & (np.hypot(x - EX, n - EZ) > K.ELDER_R + 60)
    x, n = x[ok], n[ok]
    yaw = RNG.uniform(0, 2 * math.pi, len(x))
    B.leaves(mb("leaf"), np.stack([x, n, gh(x, n) + 6], -1), np.stack([np.cos(yaw), np.sin(yaw), np.zeros(len(x))], -1),
             np.broadcast_to(A.UP, (len(x), 3)) + RNG.normal(0, 0.25, (len(x), 3)), RNG.uniform(46, 86, len(x)),
             RNG.uniform(24, 44, len(x)),
             pick(RNG, ["#b99a4a", "#a8763e", "#c9b060", "#8a6a3c", "#9aa04a", "#6a4a2c", "#7a5a34", "#5a5a2e"], len(x), 0.1))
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
    "moss": B.mat_rough("moss", 9.0, 0.35, rough=0.95, bump=0.8, bump_dist=0.02),
    "metal": B.mat_rough("metal", 6.0, 0.2, rough=0.55, bump=0.3), "clay": B.mat_rough("clay", 4.0, 0.18, rough=0.7, bump=0.3),
    "cap": B.mat_rough("cap", 9.0, 0.16, rough=0.5, bump=0.2), "glow": B.mat_emit("glow", "#ffcf5a", 5.0),
    "backdrop": B.mat_backdrop(), "water": A.mat_water(B, ripple=0.6, ripple_scale=9.0, colours=("#0c1a15", "#223020"), murk_scale=0.9), "glass": A.mat_glass(B), "cloth": A.mat_cloth(B),
}


def main():
    build_ground()
    build_pond()
    build_jetty()
    build_elder()
    build_hut2()
    build_garden()
    build_lane_things()
    build_bank()
    build_trees()
    build_grass()
    for (mat, piece), m in MBS.items():
        m.build(f"{mat}_{piece}", MATS[mat], pass_index=piece)
    # the sun's pools (follow-up): the lane, the Elder's yard up to his door, the jetty's end, the garden, the Elder's
    # hat, and a small one on the upturned boat. The front grass, the pond's south half and the picture's right edge are
    # in leaf shade now: the brightest things were at the bottom, where nothing happens
    pools = [((200, -1150), (1000, 380)), ((-640, -320), (620, 500)), ((-640, -1720), (470, 300)),
             ((950, -400), (500, 420)), ((520, 450), (330, 230)), ((-520, 420), (420, 260)),
             ((BOAT[0] - 40, BOAT[1] + 20), (340, 210))]
    A.canopy(B, np.random.default_rng(909), SUN, pools, (-3800, -4200, 3800, 5000), MATS["gobo"],
             edge=lambda x, n: max(abs(x) / 2150.0, (n - 1500.0) / 2200.0, (-1950.0 - n) / 420.0,
                                   (x - 900.0) / 500.0 if n < -1500 else 0.0))
    S.sun(direction=tuple(SUN), energy=8.5, colour=(1.0, 0.84, 0.68), sky="#a4b0aa", sky_strength=0.5)
    S.render()


main()

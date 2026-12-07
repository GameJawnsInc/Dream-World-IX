"""HM_HALL (31608) -- Bellroot Cave, Glowworm Hall, the ART PASS.

    blender -b --factory-startup -P studies/village-cave-campaign/artpass/hall.py -- --tag art [--spp 192]
            [--res 100] [--save_blend 0]

Same camera, same ground plan (plans/hall.py), the same four front pieces in the same places; only the
picture changes. Writes out/hall/render_<tag>.npz; ``finish.py --room hall`` makes the room's art from it.

What changed from the blockout (scenes/hall.py), and why:
  - the rock is rock: strata in warped bands up the walls, a network of cracks, damp gloss low down, and the
    walls fluted and crusted with ledges, so the chamber has a surface to light (the blockout's smooth walls
    took the light as one gradient);
  - dripstone: fluted stalagmites pale at the tip, and stalactites hanging from bulges high on the back wall,
    where the blockout's cones stood on the slopes pointing up and read as floating;
  - crystals are six-sided prisms in clusters, glossy and lit from within;
  - the glowworms hang on silk threads from the lit rock in clusters, with a faint teal wash on the rock
    round them (the art-pass note: the blockout's bare dots on the black tunnel area read as a night sky);
  - roots climb DOWN the walls from above and run along the wall feet (Bellroot Cave), and hang from the arch;
  - the pool has a calcite rim, and the floor carries gravel and stones.
The land itself (its walls, the cut-away in front, the pool's bay, the tunnel running on) is the blockout's,
copied from scenes/hall.py with only finer flutes added on the walls; keep the two in step.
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

S = BB.Stage("hall")
RNG = np.random.default_rng(31608)
PM = S.room.plan()
PL = BB.PL
CAM = np.asarray(S.cam["ff9"]["pos"], float)
CX, CH, CZ = CAM[0], CAM[1], CAM[2]
mask = S.npz["mask"]
MX0, MZ0, CELL = float(S.npz["x0"]), float(S.npz["z0"]), float(S.npz["cell"])
MH, MW = mask.shape
DIST = S.npz["dist"]
(PCX, PCZ), (PRX, PRZ) = PM.POOL
TUN = PL.smooth_path(PM.TUNNEL_VIS, 10)
THW = float(PM.TUNNEL_HW)
EXTENT = (-3400, -3300, 3600, 4400)
WALL_H = 3000.0
PIECE = {name: pid for pid, (name, _foot) in S.plan.pieces.items()}     # column 10, crystals 11, stalagmite 12, arch 13
MBS = {}


def mb(mat, piece=0):
    return MBS.setdefault((mat, piece), B.MB())


# --------------------------------------------------------------------------- the land (from scenes/hall.py)
def tunnel_dist(x, n):
    dd = np.full(np.shape(x), 1e9)
    for i in range(len(TUN) - 1):
        dd = np.minimum(dd, PL._point_seg_dist(x, n, TUN[i], TUN[i + 1]))
    return dd


def pool_e(x, n):
    return ((x - PCX) / PRX) ** 2 + ((n - PCZ) / PRZ) ** 2


_GX, _GN = np.meshgrid(MX0 + (np.arange(MW) + 0.5) * CELL, MZ0 + (np.arange(MH) + 0.5) * CELL)
SEEN = mask | (pool_e(_GX, _GN) < 1.1) | ((_GN > 1300) & (tunnel_dist(_GX, _GN) < THW + 20))
del _GX, _GN


def _on_floor(x, n):
    i = np.clip(((n - MZ0) / CELL).astype(int), 0, MH - 1)
    j = np.clip(((x - MX0) / CELL).astype(int), 0, MW - 1)
    return SEEN[i, j]


def cutaway(x, n):
    """The highest the ground at (x, n) may stand without hiding any floor behind it from the camera."""
    vx, vz = x - CX, n - CZ
    dp = np.hypot(vx, vz)
    ux, uz = vx / np.maximum(dp, 1e-6), vz / np.maximum(dp, 1e-6)
    first = np.full(np.shape(x), np.inf)
    for s in np.arange(20.0, 3200.0, 25.0):
        hit = _on_floor(x + ux * s, n + uz * s) & ~np.isfinite(first)
        first = np.where(hit, s, first)
    allowed = CH * first / np.maximum(dp + first, 1.0)
    return np.where(np.isfinite(first), allowed * 0.82 - 30.0, np.inf)


def dist_at(x, n):
    i = np.clip(((np.asarray(n, float) - MZ0) / CELL).astype(int), 0, MH - 1)
    j = np.clip(((np.asarray(x, float) - MX0) / CELL).astype(int), 0, MW - 1)
    return DIST[i, j]


def edge_dist(x, n):
    """Distance from the floor, counting the tunnel's picture beyond the walkmesh as floor."""
    d = dist_at(x, n)
    dt = np.where(np.asarray(n) > 1300, np.clip(tunnel_dist(x, n) - THW, 0, None), 1e9)
    return np.minimum(d, dt)


def height(x, n):
    de = edge_dist(x, n)
    rise = np.clip((de - 50) / 520.0, 0, 1) ** 0.75
    lumps = (140 * np.sin(x / 170.0 + np.cos(n / 230.0) * 2.1) * np.cos(n / 190.0 - x / 410.0)
             + 45 * np.sin(x / 61.0 + n / 77.0))
    # the art pass's one addition: flutes and crusts, the wall's own surface (on a steep wall a height change
    # is a sideways bulge, so these read as vertical ribs)
    flutes = (55 * np.sin(x / 47.0 + np.cos(n / 39.0) * 2.2) + 38 * np.sin(n / 43.0 - x / 71.0)
              + 70 * (B.fbm(x / 260.0 + 3, n / 260.0 + 9, 4, 17) - 0.5))
    wall = (rise * WALL_H + np.clip(de - 600, 0, None) * 1.3 + lumps * np.clip((de - 80) / 200, 0, 1)
            + flutes * np.clip((de - 70) / 220, 0, 1))
    wall = np.minimum(wall, np.interp(n, [-2700, -1500, -600, 300, 1100], [300, 650, 1500, 3000, 6000]) + lumps * 0.25)
    e = pool_e(x, n)
    wall = np.where(e < 2.2, wall * np.clip((e - 1.25) / 0.95, 0, 1) + 30 * np.clip(e - 0.85, 0, 1), wall)
    wall = np.where(e < 1.0, -110 * (1 - e) - 20, wall)
    return np.minimum(wall, np.maximum(cutaway(x, n), 0.0))


TRAIL = PL.smooth_path([(-70, -2300), (-40, -1500), (150, -700), (480, 150), (700, 700), (850, 1200), (920, 1600)], 10)


def colour(x, n, de, Hh):
    fl = [hexc(c) for c in A.CAVE_FLOOR]
    rk = [hexc(c) for c in A.CAVE_ROCK]
    mott = 0.5 + 0.5 * np.sin(x / 83.0 + np.cos(n / 117.0) * 2.3) * np.cos(n / 71.0)
    big = B.fbm(x / 600.0 + 1, n / 600.0 + 4, 3, 5)[..., None]
    floor = fl[0] * (1 - mott[..., None]) + fl[1] * mott[..., None]
    rock = (rk[1] * (1 - big) + rk[3] * big) * (0.9 + 0.2 * mott[..., None])
    # damp: a green-grey bloom low on the walls; dry rock goes paler and greyer higher up
    low = np.clip(1 - (Hh - 40) / 500.0, 0, 1)[..., None] * (de > 60)[..., None]
    rock = rock * (1 - low * 0.35) + hexc("#3a4440") * low * 0.35
    high = np.clip((Hh - 900) / 1800.0, 0, 1)[..., None]
    rock = rock * (1 - high * 0.3) + hexc("#6a6472") * high * 0.3
    dtr = np.full(np.shape(x), 1e9)
    for i in range(len(TRAIL) - 1):
        dtr = np.minimum(dtr, PL._point_seg_dist(x, n, TRAIL[i], TRAIL[i + 1]))
    worn = np.clip(1 - (dtr - 90) / 160, 0, 1)[..., None] * 0.55
    floor = floor * (1 - worn) + hexc("#8c7872") * worn
    t = np.clip((de - 30) / 120.0, 0, 1)[..., None]
    c = floor * (1 - t) + rock * t
    bore = np.clip(1 - (tunnel_dist(x, n) - THW - 60) / 360, 0, 1)
    dark = (1 - (1 - np.clip(1 - (n - 1250) / 800, 0.1, 1)) * bore)[..., None]
    c = np.where((pool_e(x, n) < 1.15)[..., None], hexc("#2c2a34"), c)
    fade = np.clip(1 - (de - 500) / 1400, 0.3, 1)[..., None]
    return c * dark * fade


GSTEP = 22.0
GXS = np.arange(EXTENT[0], EXTENT[2] + GSTEP, GSTEP)
GNS = np.arange(EXTENT[1], EXTENT[3] + GSTEP, GSTEP)


def build_ground():
    Xg, Ng = np.meshgrid(GXS, GNS)
    Hh = height(Xg, Ng)
    de = edge_dist(Xg, Ng)
    col = colour(Xg, Ng, de, Hh)
    flo = np.clip(1 - (de - 10) / 60.0, 0, 1)
    v = np.stack([Xg, Ng, Hh], -1).reshape(-1, 3)
    W, Hn = len(GXS), len(GNS)
    idx = np.arange(W * Hn).reshape(Hn, W)
    q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
    mb("cave").add(v, col.reshape(-1, 3), quads=q, uv=np.stack([flo.ravel(), np.zeros(flo.size)], -1), smooth=True)
    S.ground_sampler = (GXS, GNS, Hh)


def gh(x, n):
    _xs, _ns, Z = S.ground_sampler
    x, n = np.asarray(x, float), np.asarray(n, float)
    fx = np.clip((x - GXS[0]) / GSTEP, 0, len(GXS) - 1.001)
    fn = np.clip((n - GNS[0]) / GSTEP, 0, len(GNS) - 1.001)
    i, j = fn.astype(int), fx.astype(int)
    u, w = fx - j, fn - i
    return Z[i, j] * (1 - u) * (1 - w) + Z[i, j + 1] * u * (1 - w) + Z[i + 1, j] * (1 - u) * w + Z[i + 1, j + 1] * u * w


def g1(x, n):
    return float(gh(x, n))


def outward(x, n, step=30.0):
    """The way out of the rock at (x, n): horizontal, downhill (toward the floor)."""
    gx = (gh(x + step, n) - gh(x - step, n)) / (2 * step)
    gn = (gh(x, n + step) - gh(x, n - step)) / (2 * step)
    v = -np.stack([gx, gn], -1)
    v = v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-6)
    return np.concatenate([v, np.zeros(v.shape[:-1] + (1,))], -1)


def fits(x, n, top):
    """True where something this tall can stand at (x, n) without hiding any floor from the camera."""
    return top < float(cutaway(np.array([x]), np.array([n]))[0]) - 20


# --------------------------------------------------------------------------- dressing
AX, AZ = 0.5 * (PM.ARCH_LEGS[0][0] + PM.ARCH_LEGS[1][0]), PM.ARCH_Z
FX, FN = PM.CRYSTALS_FRONT
LX, LN = PM.COLUMN
SX, SN = PM.STALAG


def clear_of_pieces(x, n, r=350.0):
    return (math.hypot(x - AX, n - AZ) > r + 30 and math.hypot(x - FX, n - FN) > r and math.hypot(x - LX, n - LN) > r
            and min(math.hypot(x - bx, n - bz) for bx, bz in PM.ARCH_LEGS) > r - 50 and pool_e(x, n) > 1.6)


def build_crags():
    """Ledges and crusts on the walls: lumpy outcrops half sunk into the rock."""
    for (x, n) in S.scatter(140, (-2800, -2200, 2800, 3200), min_dist=180, max_dist=1700, spacing=150):
        if not clear_of_pieces(x, n, 260):
            continue
        r = RNG.uniform(90, 300)
        z = g1(x, n)
        o = outward(np.array([x]), np.array([n]))[0]
        c = np.array([x, n, z]) - o * r * 0.35
        if not fits(x, n, z + r * 0.4):
            continue
        B.blobs(mb("rock"), [c], (r, r * 0.8, r * RNG.uniform(0.35, 0.7)),
                pick(RNG, A.CAVE_ROCK, 1, 0.08)[0] * RNG.uniform(0.8, 1.1), RNG, lump=0.28, rings=5, segs=9)


def build_dripstone():
    # stalagmites at the wall feet, off the walk
    for (x, n) in S.scatter(40, (-1700, -1500, 1700, 1800), min_dist=110, max_dist=320, spacing=190):
        if not clear_of_pieces(x, n) or g1(x, n) > 160:                  # the true foot of the wall, not up its face
            continue
        h, r = RNG.uniform(260, 680), RNG.uniform(55, 115)
        z = g1(x, n) - 10
        if not fits(x, n, z + h):
            h = min(h, float(cutaway(np.array([x]), np.array([n]))[0]) - z - 30)
            if h < 120:
                continue
        A.dripstone(B, mb, RNG, (x, n, z), h, r, knobs=int(h / 110))
        if RNG.uniform() < 0.5:                                         # a smaller one beside it
            a = RNG.uniform(0, 2 * math.pi)
            A.dripstone(B, mb, RNG, (x + math.cos(a) * r * 1.3, n + math.sin(a) * r * 1.3, z), h * RNG.uniform(0.3, 0.6),
                        r * 0.6)
    # stalactites from bulges high on the walls the camera looks at (the back and the far sides)
    for (x, n) in S.scatter(34, (-2400, -400, 2400, 3000), min_dist=450, max_dist=2600, spacing=320):
        z = g1(x, n)
        if not (900 < z < 3600) or (n > 1150 and tunnel_dist(x, n) < 260):
            continue
        o = outward(np.array([x]), np.array([n]))[0]
        r = RNG.uniform(60, 140)
        c = np.array([x, n, z]) + o * r * 0.6
        B.blobs(mb("rock"), [c - o * r * 0.4], (r * 2.6, r * 2.0, r * 0.7), pick(RNG, A.CAVE_ROCK, 1, 0.06)[0], RNG, lump=0.3,
                rings=5, segs=10)
        for k in range(RNG.integers(3, 7)):
            d = c + np.array([RNG.uniform(-r, r) * 1.8, RNG.uniform(-r, r) * 0.8, -r * 0.45]) + o * RNG.uniform(-r * 0.3, r * 0.6)
            A.dripstone(B, mb, RNG, d, RNG.uniform(140, 520) * (1.0 if k == 0 else 0.6), r * RNG.uniform(0.35, 0.6), down=True)


# the blockout's spots, less (1080, 700): slid to the wall's foot it stood in the tunnel mouth, where you walk
CRYSTAL_SPOTS = [(-1000, -900), (-880, 1050), (-1080, -450), (1150, -950), (1180, 120), (250, 1150),
                 (-330, 1170), (-1050, -1400), (-40, 1190)]


def to_wall_foot(x, n, want=70.0):
    """Slide a spot toward the chamber's middle until it is ``want`` from the floor: the foot of the wall."""
    for _ in range(60):
        if dist_at(x, n) <= want:
            break
        d = np.array([100.0 - x, -100.0 - n])
        x, n = (np.array([x, n]) + d / np.linalg.norm(d) * 20.0)
    return float(x), float(n)


def build_crystals():
    for (x0, n0) in CRYSTAL_SPOTS:
        x, n = to_wall_foot(x0, n0)
        z = g1(x, n) - 20
        B.blobs(mb("rock"), [(x, n, z)], (200, 180, 90), pick(RNG, A.CAVE_ROCK, 1)[0], RNG, lump=0.25)
        for _ in range(3):
            A.crystals(B, mb, RNG, (x + RNG.uniform(-80, 80), n + RNG.uniform(-60, 60), z + 30), int(RNG.integers(3, 7)),
                       RNG.uniform(220, 400))
        S.point(f"Crystal_{x0}_{n0}", (x, n - 140, z + 280), colour=(0.45, 0.75, 1.0), power=750.0, radius=0.6)
    # small ones scattered in the wall's cracks
    for (x, n) in S.scatter(26, (-2000, -1400, 2000, 2400), min_dist=200, max_dist=1400, spacing=260):
        if not clear_of_pieces(x, n, 250):
            continue
        z = g1(x, n)
        if not fits(x, n, z + 120):
            continue
        A.crystals(B, mb, RNG, (x, n, z - 10), int(RNG.integers(2, 5)), RNG.uniform(80, 160), spread=0.8)


def build_glowworms():
    """Clusters on the lit rock high up, on threads; a faint teal wash on the rock round each cluster."""
    spots = []
    for (x, n) in S.scatter(60, (-2000, -900, 2000, 2200), min_dist=260, max_dist=1400, spacing=300):
        z = g1(x, n)
        if not (350 < z < 1700) or math.hypot(x - AX, n - AZ) < 420 or (n > 1100 and tunnel_dist(x, n) < 700)                 or not fits(x, n, z):
            continue
        spots.append((x, n))
    for (x, n) in spots:
        k = int(RNG.integers(26, 52))
        xs, ns = x + RNG.normal(0, 170, k), n + RNG.normal(0, 100, k)
        zs = gh(xs, ns) + RNG.uniform(-60, 0, k)
        A.glowworms(B, mb, RNG, np.stack([xs, ns, zs], -1), outward(xs, ns))
    for i, (x, n) in enumerate(spots[::3]):
        S.point(f"Glowworms{i}", (x, n - 200, g1(x, n) - 80), colour=(0.5, 0.95, 0.82), power=240.0, radius=1.5)
    # under the arch: a curtain of them in the tunnel mouth's dark
    k = 16
    xs = RNG.uniform(PM.ARCH_LEGS[0][0] + 120, PM.ARCH_LEGS[1][0] - 120, k)
    ns = np.full(k, AZ - 60.0) + RNG.uniform(-40, 60, k)
    A.glowworms(B, mb, RNG, np.stack([xs, ns, RNG.uniform(700, 800, k)], -1),
                np.broadcast_to(np.array([0.0, -1.0, 0.0]), (k, 3)), piece=PIECE["arch"])


def build_pool():
    t = np.linspace(0, 2 * math.pi, 48, endpoint=False)
    rim = np.stack([PCX + PRX * 1.02 * np.cos(t), PCZ + PRZ * 1.02 * np.sin(t), np.full(len(t), -28.0)], -1)
    v = np.vstack([rim, [(PCX, PCZ, -28.0)]])
    k = len(rim)
    mb("water").add(v, (1, 1, 1), tris=[(i, (i + 1) % k, k) for i in range(k)])
    for kk in range(26):                                             # a pale calcite rim, lumps of it
        a = 2 * math.pi * kk / 26 + RNG.uniform(-0.08, 0.08)
        px, pn = PCX + PRX * 1.06 * math.cos(a), PCZ + PRZ * 1.04 * math.sin(a)
        if dist_at(px, pn) < 60:
            continue
        r = RNG.uniform(50, 110)
        B.blobs(mb("rock"), [(px, pn, -18)], (r, r * 0.8, r * 0.35), pick(RNG, A.CALCITE, 1, 0.06)[0], RNG, lump=0.2)
    A.crystals(B, mb, RNG, (PCX - 120, PCZ + 230, g1(PCX - 120, PCZ + 230) - 10), 5, 260)
    S.point("PoolGlow", (PCX + 100, PCZ - 200, 220), colour=(0.5, 0.78, 1.0), power=320.0, radius=0.8)


def wall_roots():
    """Roots coming down the walls from above and running along the wall feet (it is Bellroot Cave)."""
    loops = sorted(S.npz["loops"], key=lambda l: -abs(PL._area(np.asarray(l, float))))
    edge = PL._resample(np.asarray(loops[0], float), 70.0)
    if PL._area(np.asarray(loops[0], float)) < 0:
        edge = edge[::-1]
    nrm = np.roll(edge, -1, 0) - np.roll(edge, 1, 0)
    nrm = np.stack([nrm[:, 1], -nrm[:, 0]], -1) / np.maximum(np.linalg.norm(nrm, axis=1), 1e-6)[:, None]
    roots = 0
    tries = 0
    while roots < 6 and tries < 80:
        tries += 1
        i0 = int(RNG.integers(len(edge)))
        p, o = edge[i0], nrm[i0]
        if p[1] < -1200 or math.hypot(p[0] - AX, p[1] - AZ) < 500 or pool_e(*p) < 2.0:
            continue
        # from high on the wall down to its foot, hugging the rock, then a short run along the foot
        ds = [760, 560, 400, 270, 160, 80]
        pts = []
        for j, d in enumerate(ds):
            q = p + o * d + np.array([-o[1], o[0]]) * (70 * math.sin(j * 1.1 + i0))
            pts.append((q[0], q[1], g1(*q) + 30))
        run = [(i0 + t) % len(edge) for t in range(1, int(RNG.integers(4, 9)))]
        for t in run:
            q = edge[t] + nrm[t] * 60
            pts.append((q[0], q[1], max(g1(*q), 0.0) + 22))
        if any(not fits(x, n, z + 40) for x, n, z in pts):
            continue
        path = B.smooth_path(np.array(pts), 4)
        path[:, :2] += np.stack([np.sin(np.arange(len(path)) * 0.9 + i0), np.cos(np.arange(len(path)) * 0.7 + i0)], -1) * 34
        r0 = RNG.uniform(30, 52)
        B.tube(mb("bark"), path, r0 * (0.35 + 0.65 * np.linspace(1, 0, len(path)) ** 0.7), pick(RNG, A.ROOT, 1)[0], sides=8,
               rng=RNG)
        for m in range(3, len(path) - 4, 7):                  # side roots, splaying over the rock
            q = path[m]
            a_ = RNG.uniform(0, 2 * math.pi)
            tip = q + np.array([math.cos(a_), math.sin(a_), -0.6]) * RNG.uniform(120, 260)
            mid = (q + tip) / 2 + RNG.normal(0, 25, 3)
            br = [q, mid, tip]
            br = [(bx, bn, max(bz, g1(bx, bn) + 14)) for bx, bn, bz in br]
            B.tube(mb("bark"), B.smooth_path(np.array(br), 3), np.linspace(r0 * 0.45, 3, 7), pick(RNG, A.ROOT, 1)[0],
                   sides=6, rng=RNG)
        roots += 1


# --------------------------------------------------------------------------- the four front pieces
def build_pieces():
    # 10: the left-foreground stalagmite column
    z = g1(LX, LN)
    for (dx, dn, h, r) in ((0, 0, 820, 185), (-170, -60, 560, 115), (150, -90, 380, 92), (60, 120, 300, 70)):
        A.dripstone(B, mb, RNG, (LX + dx, LN + dn, z - 10), h, r, piece=PIECE["column"], flutes=0.24, knobs=int(h / 70))
    B.blobs(mb("rock", PIECE["column"]), [(LX, LN, z - 30)], (420, 320, 140), pick(RNG, A.CAVE_ROCK, 1)[0], RNG, lump=0.25)
    # 11: the right-foreground crystal cluster
    z = g1(FX, FN) - 20
    B.blobs(mb("rock", PIECE["crystals"]), [(FX, FN, z)], (330, 260, 150), pick(RNG, A.CAVE_ROCK, 1)[0], RNG, lump=0.25)
    for _ in range(4):
        A.crystals(B, mb, RNG, (FX + RNG.uniform(-110, 110), FN + RNG.uniform(-80, 80), z + 40), int(RNG.integers(4, 7)),
                   RNG.uniform(320, 500), spread=0.45, piece=PIECE["crystals"])
    S.point("CrystalFront", (FX - 80, FN + 160, z + 400), colour=(0.5, 0.78, 1.0), power=700.0, radius=0.6)
    # 12: the stalagmite in the middle of the floor
    A.dripstone(B, mb, RNG, (SX, SN, -10), 840, 140, piece=PIECE["stalagmite"], flutes=0.24, knobs=12)
    A.dripstone(B, mb, RNG, (SX + 85, SN + 70, -10), 430, 82, piece=PIECE["stalagmite"], knobs=5)
    A.dripstone(B, mb, RNG, (SX - 90, SN + 40, -10), 210, 60, piece=PIECE["stalagmite"])
    B.blobs(mb("rock", PIECE["stalagmite"]), [(SX - 30, SN - 10, -40)], (270, 250, 80), pick(RNG, A.CAVE_ROCK, 1)[0], RNG,
            lump=0.3, rings=6, segs=14)
    # 13: the rock arch over the tunnel mouth, roots hanging from it
    arch = PIECE["arch"]
    LR = float(PM.ARCH_LEG_R)
    (llx, _), (rlx, _) = PM.ARCH_LEGS
    for (bx, bz) in PM.ARCH_LEGS:
        B.blobs(mb("rock", arch), [(bx, bz, 380)], (LR, LR, 480), pick(RNG, A.CAVE_ROCK, 1)[0], RNG, lump=0.14, rings=7, segs=10)
        B.blobs(mb("rock", arch), [(bx, bz - 30, 120)], (LR * 1.2, LR * 1.1, 160), pick(RNG, A.CAVE_ROCK, 1)[0], RNG, lump=0.2)
    span = B.smooth_path(np.array([(llx - 40, AZ + 20, 760), (llx + 170, AZ - 10, 830), (AX, AZ - 20, 850),
                                   (rlx - 170, AZ - 10, 830), (rlx + 40, AZ + 20, 760)]), 5)
    B.tube(mb("rock", arch), span, np.interp(np.linspace(0, 1, len(span)), [0, 0.25, 0.5, 0.75, 1], [150, 135, 125, 135, 150]),
           pick(RNG, A.CAVE_ROCK, 1)[0], sides=12, rng=RNG)
    B.blobs(mb("rock", arch), [(AX, AZ + 40, 1090)], (500, 180, 260), pick(RNG, A.CAVE_ROCK, 1)[0], RNG, lump=0.2)
    for t, ln, sw in ((0.18, 380, -70), (0.47, 180, 50), (0.8, 290, 90)):        # three roots, unlike lengths
        rx = llx + LR + 40 + (rlx - llx - 2 * LR - 80) * t
        B.tube(mb("bark", arch), B.smooth_path(np.array([(rx - 30, AZ - 60, 880), (rx + sw * 0.5, AZ - 120, 780 - ln * 0.4),
                                                          (rx + sw, AZ - 112, 770 - ln)]), 4),
               np.linspace(34, 4, 9), pick(RNG, A.ROOT, 1)[0], sides=6, rng=RNG)


def build_floor():
    """Gravel and stones on the floor; bigger stones where it meets the walls."""
    k = 420
    x, n = RNG.uniform(-1200, 1300, k), RNG.uniform(-2300, 1500, k)
    d = dist_at(x, n)
    ok = (d < 1) & (pool_e(x, n) > 1.2) & (np.hypot(x - SX, n - SN) > 200)
    x, n = x[ok], n[ok]
    r = RNG.uniform(6, 16, len(x))
    B.blobs(mb("rock"), np.stack([x, n, gh(x, n) + 1], -1), np.stack([r, r * 0.85, r * 0.4], -1),
            pick(RNG, A.CAVE_FLOOR, len(x), 0.1) * 0.88, RNG, lump=0.25, rings=3, segs=6)
    k = 600
    x, n = RNG.uniform(-1500, 1500, k), RNG.uniform(-2400, 1600, k)
    d = dist_at(x, n)
    ok = (d > 20) & (d < 160) & (pool_e(x, n) > 1.3) & (gh(x, n) < 90)    # where the floor meets the wall, not on it
    x, n = x[ok], n[ok]
    keep = [i for i in range(len(x)) if fits(x[i], n[i], g1(x[i], n[i]) + 60)]
    x, n = x[keep], n[keep]
    r = RNG.uniform(25, 75, len(x))
    B.blobs(mb("rock"), np.stack([x, n, gh(x, n)], -1), np.stack([r, r * 0.8, r * 0.55], -1),
            pick(RNG, A.CAVE_ROCK, len(x), 0.1), RNG, lump=0.25, rings=4, segs=7)


# --------------------------------------------------------------------------- materials, light, render
MATS = {
    "cave": A.mat_cave(B), "rock": A.mat_cave(B, "rock", floor_mask=False), "crystal": A.mat_crystal(B), "bark": B.mat_bark(), "water": A.mat_water(B),
    "glowworm": B.mat_emit("glowworm", A.GLOWWORM, 14.0), "silk": B.mat_rough("silk", 4.0, 0.1, rough=0.4, bump=0.0),
}


def main():
    S.world("#05060a", 0.05)
    build_ground()
    build_crags()
    build_dripstone()
    build_crystals()
    build_glowworms()
    build_pool()
    wall_roots()
    build_pieces()
    build_floor()
    for (mat, piece), m in MBS.items():
        m.build(f"{mat}_{piece}", MATS[mat], pass_index=piece)
    ceil = B.MB()                                    # the ceiling nobody sees: it keeps the light in the hall
    ceil.add([(-3700, -2800, 2600), (3900, -2800, 2600), (3900, 4600, 2600), (-3700, 4600, 2600)], hexc("#2a2430"),
             quads=[(3, 2, 1, 0)])
    ceil.build("ceiling", MATS["cave"], camera=False)
    S.area("Daylight", (-80, -2450, 520), 900, colour=(1.0, 0.95, 0.88), power=4500.0, aim=(0.0, 0.85, -0.5))
    S.area("DaylightSpill", (-80, -2650, 300), 600, colour=(1.0, 0.9, 0.76), power=2000.0, aim=(0.0, 1.0, -0.15))
    S.area("CaveFill", (100, 0, 2380), 2600, colour=(0.62, 0.64, 0.9), power=150.0, aim=(0.0, 0.0, -1.0))
    S.point("TunnelBreath", (820, 1350, 300), colour=(0.45, 0.6, 0.95), power=120.0, radius=0.5)
    S.point("TunnelWalls", (920, 2300, 1500), colour=(0.55, 0.55, 0.85), power=2500.0, radius=1.0)
    S.render()


main()

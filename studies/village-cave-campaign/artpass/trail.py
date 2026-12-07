"""HM_TRAIL (31606) -- Thornwood Trail, the ART PASS (the wide, scrolling forest screen).

    blender -b --factory-startup -P studies/village-cave-campaign/artpass/trail.py -- --tag art [--spp 128]
            [--res 100] [--haze 1] [--save_blend 0]

Same camera, same ground plan (plans/trail.py), the same four front pieces in the same places; only the
picture changes. Writes out/trail/render_<tag>.npz; ``finish.py --room trail`` makes the room's art from it.

What changed from the blockout (scenes/trail.py), and why:
  - the giant trunks have bark, buttress roots, moss at their feet and ivy climbing them;
  - the forest floor is leaf litter over moss and bare soil, the trail packed earth with roots across it;
  - ferns are fronds of leaflets, the thorn brakes are bramble canes arching back to the ground with thorns,
    leaves and dark berries (the blockout's spiked lumps read as hedgehogs);
  - the creek has moss-capped stones, the bridge log sills and planks, the hollow a fallen log with shelf
    fungi and the pale glowing mushrooms;
  - the sun comes down in SHAFTS: a thin haze under the canopy lights up where the canopy's gaps let the
    sun through (the art-pass note: "shafts of low sun through the Thornwood canopy"). The fill light is
    light-linked off the haze and the world sky is not seen by volume scattering, or the haze is an even
    fog. ``--haze 0`` turns it off, ``--sky_haze 1`` lets the sky light it;
  - the light is cold (a pale sun, a teal shade): the mood rooms are the Evil Forest's, blue-green with no
    warm hues, and a warm render graded cold still checks warm. Finish with ``--passes passes --warm -0.6
    --warm-gain 1.0 --green-gain 1.1 --sat-bias 30 --haze 0.2 --clarity 1.0 --stroke-clarity 0.35 --soften 0.5``.
THE PASSES RENDER: render the scene a second time with ``--tag passes --haze 0 --spp 4``. Cycles writes the
object-index and depth passes from one sample, so a ray that scattered in the haze first leaves index 0, and
front pieces cut from the hazy render are half holes (Zidane showed through the trunk as a stipple).
The land, the creek's course, the canopy's gaps and the occlusion rule (nothing in the plate may stand in
front of a walkable spot on screen: ``hides_walk``) are the blockout's, copied from scenes/trail.py; keep
the two in step.
"""
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "blockout"))
import bl_block as BB  # noqa: E402

sys.path.insert(0, str(HERE))
import lib as A  # noqa: E402

B = A.load_vivi("bl_lib")
hexc, pick = B.hexc, B.pick

ARGS = {"haze": 1.0, "sky_haze": 0.0}
_argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for i in range(0, len(_argv) - 1, 2):
    if _argv[i].lstrip("-") in ARGS:
        ARGS[_argv[i].lstrip("-")] = float(_argv[i + 1])

S = BB.Stage("trail")
RNG = np.random.default_rng(31606)
PL = BB.PL
plan = S.plan
PM = S.room.plan()
BZ, BX = PM.BRIDGE_Z, PM.BRIDGE_X
HOLLOW = PM.HOLLOW
CREEK = PL.smooth_path(PM.CREEK, 10)
SUN = B.unit(np.array([0.48, 0.42, -0.77]))
CANOPY_UP = 4300.0
PIECE = {name: pid for pid, (name, _foot) in plan.pieces.items()}     # trunk_w 10, trunk_e 11, rail 12, arch 13
DIRT = ["#7a664c", "#706046", "#857052", "#685842"]          # packed earth, brown (the blockout's read pink)
STONE_DARK = ["#5e5e52", "#56584a", "#6a685a", "#4e5246"]    # wet, shaded stone (the village's pale stone shone like snow)
TRUNK = ["#44473d", "#3c4038", "#4a4d42", "#383c34"]               # grey-green old bark (olive-brown read warm)
LICHEN = ["#4a5240", "#454e3d", "#505844", "#424a3a"]   # just greener than the bark: texture, not spots
DECK = ["#6e6252", "#645848", "#76685a", "#5c5244"]                # grey-brown: grey boards went icy blue under the
                                                                  # cool grade, brown ones checked warm
LITTER = ["#5a5636", "#525030", "#625c3c", "#4a4a2c", "#4a4e2e", "#5e5838"]   # old leaves, olive
MUD = ["#4a3f34", "#40362d"]
MBS = {}


def mb(mat, piece=0):
    return MBS.setdefault((mat, piece), B.MB())


# --------------------------------------------------------------------------- the camera's occlusion test
_c = S.cam
_pos = np.array(_c["ff9"]["pos"])
_R = np.array([_c["ff9"]["right"], _c["ff9"]["vertical"], _c["ff9"]["forward"]])
_RW, _RH = _c["range"]


def project(x, n, up):
    v = _R @ (np.array([x, up, n], float) - _pos)
    return _RW / 2 + _c["proj"] * v[0] / v[2], _RH / 2 - _c["proj"] * _c["k"] * v[1] / v[2], v[2]


_err = max(max(abs(project(p["world"][0], p["world"][2], p["world"][1])[0] - p["canvas"][0]),
               abs(project(p["world"][0], p["world"][2], p["world"][1])[1] - p["canvas"][1])) for p in _c["check"])
assert _err < 0.5, f"the occlusion projector disagrees with the camera by {_err:.2f} px"
_mask = S.npz["mask"]
_x0, _z0, _cell = float(S.npz["x0"]), float(S.npz["z0"]), float(S.npz["cell"])
_ii, _jj = np.nonzero(_mask[::5, ::5])
_wx = _x0 + (_jj * 5 + 0.5) * _cell
_wn = _z0 + (_ii * 5 + 0.5) * _cell
_V = (_R @ (np.stack([_wx, np.zeros_like(_wx), _wn], -1) - _pos).T)
_Vh = (_R @ (np.stack([_wx, np.full_like(_wx, 600.0), _wn], -1) - _pos).T)
W_COL = _RW / 2 + _c["proj"] * _V[0] / _V[2]
W_FOOT = _RH / 2 - _c["proj"] * _c["k"] * _V[1] / _V[2]
W_HEAD = _RH / 2 - _c["proj"] * _c["k"] * _Vh[1] / _Vh[2]
W_DEP = _V[2]
W_HALF = _c["proj"] * 70 / W_DEP


def hides_walk(x, n, r, top=6000.0, up=0.0):
    """Would a thing r wide standing at (x, n) and rising to ``top`` cover a walker who is BEHIND it?"""
    c, rb, dep = project(x, n, up)
    _c2, rt, dtop = project(x, n, top)
    if dtop < 60 or rt > rb:
        rt = -1e9
    rpx = _c["proj"] * r / dep
    hit = (W_DEP > dep + 40) & (np.abs(W_COL - c) < rpx + W_HALF) & (W_HEAD < rb) & (W_FOOT > rt)
    return bool(hit.any())


# --------------------------------------------------------------------------- the land (from scenes/trail.py)
def creek_dist(x, n):
    d = np.full(np.shape(x), 1e9)
    for i in range(len(CREEK) - 1):
        d = np.minimum(d, PL._point_seg_dist(x, n, CREEK[i], CREEK[i + 1]))
    return d


ROAD_N = PL.smooth_path([(1950, 1550), (2060, 2200), (1960, 3000), (2150, 4200), (2050, 5600)], 10)
ROAD_S = PL.smooth_path([(-1750, -2650), (-1790, -3100), (-1720, -3800)], 6)


def track_dist(x, n):
    d = np.full(np.shape(x), 1e9)
    for path in (ROAD_N, ROAD_S):
        for i in range(len(path) - 1):
            d = np.minimum(d, PL._point_seg_dist(x, n, path[i], path[i + 1]))
    return d


DISTF = S.npz["dist"]


def dist_at(x, n):
    H, W = DISTF.shape
    i = np.clip(((np.asarray(n, float) - _z0) / _cell).astype(int), 0, H - 1)
    j = np.clip(((np.asarray(x, float) - _x0) / _cell).astype(int), 0, W - 1)
    return DISTF[i, j]


def height(d, x, n):
    cd = creek_dist(x, n)
    forest = np.clip((d - 60) / 800.0, 0, 1) ** 1.2 * 230
    forest = forest + 45 * np.sin(x / 330.0) * np.cos(n / 280.0) * np.clip((d - 120) / 300, 0, 1)
    forest = forest * np.clip(1 - (260 - track_dist(x, n)) / 200, 0.25, 1)
    s = np.clip((cd - 300) / 260.0, 0, 1)
    bed = -300 * np.clip((340 - cd) / 140.0, 0, 1)
    return np.where(d < 60, 0.0, forest) * s + bed


GSTEP = 40.0
GXS = np.arange(-9000, 9001, GSTEP)
GNS = np.arange(-3800, 10501, GSTEP)


def build_ground():
    Xg, Ng = np.meshgrid(GXS, GNS)
    D = dist_at(Xg, Ng)
    Hh = height(D, Xg, Ng)
    mott = B.fbm(Xg / 380.0 + 2, Ng / 380.0 + 5, 3, 7)[..., None]
    fl = np.array([hexc(c) for c in A.FOREST_FLOOR])
    floor = fl[0] * (1 - mott) + fl[3] * mott
    moss = np.clip((B.fbm(Xg / 520.0 + 9, Ng / 520.0 + 1, 3, 12) - 0.55) * 4, 0, 1)[..., None]
    floor = floor * (1 - moss * 0.6) + hexc(A.MOSS[0]) * moss * 0.6
    dr = hexc(DIRT[0]) * (1 - mott * 0.5) + hexc(DIRT[3]) * (mott * 0.5)
    hol = np.clip(1 - (np.hypot(Xg - HOLLOW[0], Ng - HOLLOW[1]) - 250) / 250.0, 0, 1)[..., None]
    dr = dr * (1 - 0.45 * hol) + hexc(A.MOSS[0]) * (0.45 * hol)
    on_track = np.clip(1 - (track_dist(Xg, Ng) - 170) / 70, 0, 1)
    walk = np.clip(1 - (D - 20) / 100.0, 0, 1)
    t = np.maximum(walk, on_track)
    col = floor * (1 - t[..., None]) + dr * t[..., None]
    cd = creek_dist(Xg, Ng)
    bank = np.clip(1 - (cd - 250) / 120.0, 0, 1)[..., None]
    col = col * (1 - bank) + hexc(MUD[0]) * bank
    far = np.clip((Ng - 2500) / 6000.0, 0, 1)[..., None]
    col = col * (1 - 0.55 * far)
    v = np.stack([Xg, Ng, Hh], -1).reshape(-1, 3)
    W, Hn = len(GXS), len(GNS)
    idx = np.arange(W * Hn).reshape(Hn, W)
    q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
    mb("soil").add(v, col.reshape(-1, 3), quads=q, uv=np.stack([t.ravel(), np.zeros(t.size)], -1), smooth=True)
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


# --------------------------------------------------------------------------- the creek and the bridge
def build_creek():
    t = np.gradient(CREEK, axis=0)
    t = t / np.linalg.norm(t, axis=1)[:, None]
    nrm = np.stack([-t[:, 1], t[:, 0]], -1) * 265
    v = np.concatenate([np.hstack([CREEK - nrm, np.full((len(CREEK), 1), -170.0)]),
                        np.hstack([CREEK + nrm, np.full((len(CREEK), 1), -170.0)])])
    m = len(CREEK)
    mb("water").add(v, (1, 1, 1), quads=[(i, i + 1, m + i + 1, m + i) for i in range(m - 1)])
    for _ in range(150):                                      # stones on the banks and in the shallows
        i = int(RNG.integers(0, len(CREEK) - 1))
        p = CREEK[i] + (CREEK[i + 1] - CREEK[i]) * RNG.uniform()
        q = (p[0] + RNG.choice([-1, 1]) * RNG.uniform(150, 330), p[1])
        if abs(q[1] - BZ) < 380 or q[1] > 7000:
            continue
        sz = RNG.uniform(50, 170)
        if hides_walk(q[0], q[1], sz / 2, top=sz):
            continue
        z = max(g1(*q), -175.0)
        B.blobs(mb("stone"), [(q[0], q[1], z + sz * 0.15)], (sz * 0.6, sz * 0.5, sz * 0.38), pick(RNG, STONE_DARK, 1)[0], RNG,
                lump=0.22)
        if sz > 90 and RNG.uniform() < 0.6:                   # a moss cap
            B.blobs(mb("moss"), [(q[0], q[1], z + sz * 0.42)], (sz * 0.42, sz * 0.36, sz * 0.12), pick(RNG, A.MOSS, 1)[0], RNG,
                    lump=0.3)
    for _ in range(36):                                       # ferns over the banks
        i = int(RNG.integers(0, len(CREEK) - 1))
        p = CREEK[i] + (CREEK[i + 1] - CREEK[i]) * RNG.uniform()
        q = (p[0] + RNG.choice([-1, 1]) * RNG.uniform(330, 520), p[1])
        if abs(q[1] - BZ) < 420 or q[1] > 6000 or hides_walk(q[0], q[1], 150, top=140):
            continue
        A.fern(B, mb, RNG, (q[0], q[1], g1(*q)), RNG.uniform(160, 240))


def build_bridge():
    for side in (-1, 1):                                      # the sill logs
        B.tube(mb("bark"), [(-BX - 140, BZ + side * 250, -60), (0, BZ + side * 255, -55), (BX + 140, BZ + side * 250, -60)],
               80, pick(RNG, A.BARK, 1)[0], sides=12, rng=RNG)
        B.blobs(mb("moss"), [(RNG.uniform(-BX, BX), BZ + side * 250, 10)], (160, 70, 25), pick(RNG, A.MOSS, 1)[0], RNG,
                lump=0.3)
    x = -BX - 60.0
    while x < BX + 60:                                        # the deck: planks across, uneven
        w = RNG.uniform(56, 72)
        B.planks(mb("wood"), (x + w / 2, BZ - 300 + RNG.uniform(-10, 10), 18 + RNG.uniform(-3, 3)),
                 B.unit((RNG.uniform(-0.03, 0.03), 1.0, RNG.uniform(-0.01, 0.01))), (1, 0, 0), 600 + RNG.uniform(-20, 20), w - 6,
                 20, pick(RNG, DECK, 1, 0.08)[0], rng=RNG)
        x += w
    for piece, zz in ((0, BZ + 290), (PIECE["rail"], BZ - 290)):   # the rails; the near one is front piece 12
        xs = np.linspace(-BX + 20, BX - 20, 5)
        for xx in xs:
            B.tube(mb("bark", piece), [(xx, zz, -40), (xx + RNG.uniform(-8, 8), zz, 330)], [30, 26], pick(RNG, A.BARK, 1)[0],
                   sides=7, rng=RNG)
            B.blobs(mb("bark", piece), [(xx, zz, 332)], (28, 28, 14), pick(RNG, A.BARK, 1)[0], RNG, lump=0.1)
        for hb in (270.0, 140.0):
            line = np.array([(xs[0], zz, hb), (0, zz, hb - 12), (xs[-1], zz, hb)])
            B.tube(mb("bark", piece), B.smooth_path(line, 4), 22 if hb > 200 else 17, pick(RNG, A.BARK, 1)[0],
                   sides=7, rng=RNG)
            for xx in xs:                                     # the lashings
                B.blobs(mb("wood", piece), [(xx, zz, hb)], (34, 34, 24), hexc("#8a7a5a"), RNG, lump=0.15, rings=4, segs=6)


# --------------------------------------------------------------------------- the old trees
def exit_height(x, n, cap=6000.0):
    h = 1200.0
    while h < cap:
        _c2, row, dep = project(x, n, h)
        if dep < 400 or row < -60:
            return h + 300
        h += 200
    return cap


def giant_trunk(x, n, r, *, piece=0, h=None, roots=4, ivy=True):
    z = g1(x, n)
    h = exit_height(x, n) if h is None else h
    col = pick(RNG, TRUNK, 1, 0.06)[0]
    prof = [(r * 1.8, -60), (r * 1.35, 90), (r * 1.08, 300), (r * 1.0, h * 0.35), (r * 0.94, h * 0.65), (r * 0.88, h)]
    B.lathe(mb("bark", piece), prof, (x, n, z), np.array([col * 0.9, col, col, col * 1.05, col, col * 0.95]), segs=18,
            wobble=0.08, seed=int(RNG.integers(1e6)))
    ph = np.array([p[1] for p in prof])
    pr = np.array([p[0] for p in prof])
    k = int(RNG.integers(40, 60)) if piece else 0
    for _ in range(k):                                         # lichen in patches up the two foreground trunks,
        hh = RNG.uniform(120, min(h, 3000))                    # so a trunk in shade is not one flat slab (pale
                                                               # patches on every trunk read as falling leaves)
        a = RNG.uniform(0, 2 * math.pi)
        rr = float(np.interp(hh, ph, pr))
        sz = rr * RNG.uniform(0.08, 0.18)                      # sunk into the bark: a patch, not a lump
        lich = RNG.uniform() < 0.85
        B.blobs(mb("moss", piece), [(x + math.cos(a) * rr * 0.93, n + math.sin(a) * rr * 0.93, z + hh)],
                (sz, sz, sz * RNG.uniform(1.5, 3.0)), pick(RNG, LICHEN if lich else A.MOSS, 1)[0], RNG, lump=0.35)
    for _ in range(roots):                                     # buttress roots, flaring into the floor
        a = RNG.uniform(0, 2 * math.pi)
        L = r * RNG.uniform(2.0, 3.4)
        pts = [(x + math.cos(a) * r * 0.85, n + math.sin(a) * r * 0.85, z + r * 1.1),
               (x + math.cos(a) * L * 0.55, n + math.sin(a) * L * 0.55, z + r * 0.3),
               (x + math.cos(a) * L, n + math.sin(a) * L, z - 30)]
        B.tube(mb("bark", piece), B.smooth_path(np.array(pts), 4), np.linspace(r * 0.42, r * 0.06, 9),
               col * RNG.uniform(0.85, 1.05), sides=8, rng=RNG)
    for _ in range(int(RNG.integers(3, 7))):                   # moss at the foot, on the shaded side
        a = RNG.uniform(0.6, 2.6)
        rr = r * RNG.uniform(1.0, 1.5)
        B.blobs(mb("moss", piece), [(x + math.cos(a) * rr, n + math.sin(a) * rr, z + RNG.uniform(0, r * 0.9))],
                (r * 0.45, r * 0.35, r * 0.3), pick(RNG, A.MOSS, 1)[0], RNG, lump=0.3)
    if ivy:                                                   # ivy climbing a spiral up the trunk
        a0 = RNG.uniform(0, 2 * math.pi)
        top = min(h, RNG.uniform(1400, 2800))
        st = np.linspace(40, top, 24)
        sa = a0 + st / 900.0 + np.cumsum(RNG.normal(0, 0.05, len(st)))
        rr = r * 1.01 + 6
        stem = np.stack([x + np.cos(sa) * rr, n + np.sin(sa) * rr, z + st], -1)
        B.tube(mb("bark", piece), stem, np.linspace(9, 3, len(st)), hexc("#3a3428"), sides=4, cap=False, rng=RNG)
        k = int(RNG.integers(90, 160))
        hh = RNG.uniform(40, top, k)
        a = a0 + hh / 900.0 + np.interp(hh, st, sa - a0 - st / 900.0) + RNG.normal(0, 0.12, k)
        pos = np.stack([x + np.cos(a) * rr, n + np.sin(a) * rr, z + hh], -1)
        out = np.stack([np.cos(a), np.sin(a), np.zeros(k)], -1)
        B.leaves(mb("leaf", piece), pos, B.unit(out * 0.5 - A.UP * 0.6 + RNG.normal(0, 0.35, (k, 3))), out,
                 RNG.uniform(32, 52, k), RNG.uniform(26, 40, k), pick(RNG, A.LEAF_DARK + ["#3a6a3a"], k, 0.1))


TRUNKS = []


def clear_of_trunks(x, n, gap):
    return all(math.hypot(x - a, n - b) > gap + r for a, b, r in TRUNKS)


def build_trees():
    giant_trunk(*plan.pieces[10][1], 130, piece=PIECE["trunk_w"])
    giant_trunk(*plan.pieces[11][1], 135, piece=PIECE["trunk_e"])
    arch = PIECE["arch"]                                     # the two leaning trunks of the way out
    for (bx, bn), top in (((1530, 1560), (2300, 1650, 1500)), ((2380, 1540), (1600, 1680, 1600))):
        col = pick(RNG, TRUNK, 1)[0]
        gz = g1(bx, bn)
        B.lathe(mb("bark", arch), [(260, -60), (190, 80), (150, 260)], (bx, bn, gz), col, segs=14, wobble=0.07)
        mid = ((bx * 2 + top[0]) / 3, (bn * 2 + top[1]) / 3, top[2] * 0.4)
        path = B.smooth_path(np.array([(bx, bn, gz + 200), mid, top, (top[0] * 2 - mid[0], top[1] + 60, top[2] * 1.4)]), 5)
        B.tube(mb("bark", arch), path, np.interp(np.linspace(0, 1, len(path)), [0, 0.33, 0.66, 1], [150, 130, 95, 70]), col,
               sides=12, rng=RNG)
        for k in range(4):                                    # moss on their upper sides, hanging moss below
            p = path[int(len(path) * (0.3 + 0.15 * k))]
            B.blobs(mb("moss", arch), [p + A.UP * 90], (130, 90, 40), pick(RNG, A.MOSS, 1)[0], RNG, lump=0.3)
            for _ in range(3):
                q = p + RNG.normal(0, 50, 3)
                ln = RNG.uniform(120, 300)
                B.tube(mb("moss", arch), [q, q - A.UP * ln * 0.5 + RNG.normal(0, 10, 3), q - A.UP * ln], [9, 6, 2],
                       hexc("#6a7a48"), sides=4, cap=False, rng=RNG)
    B.blobs(mb("moss", arch), [(1950, 1660, 1020)], (260, 160, 120), pick(RNG, A.MOSS, 1)[0], RNG, lump=0.3)
    TRUNKS.extend([(1530, 1560, 260), (2380, 1540, 260)] + [(p[0], p[1], 300) for p in (plan.pieces[10][1], plan.pieces[11][1])])
    for (x, n) in S.scatter(420, (-8000, -3400, 8000, 9500), min_dist=330, spacing=330):
        if creek_dist(x, n) < 420 or math.hypot(x - 1980, n - 2150) < 950:
            continue
        r = RNG.uniform(110, 260) if n < 5000 else RNG.uniform(150, 320)
        if not clear_of_trunks(x, n, r + 60) or hides_walk(x, n, r * 1.3):
            continue
        TRUNKS.append((x, n, r))
        giant_trunk(x, n, r, roots=int(RNG.integers(2, 5)), ivy=RNG.uniform() < 0.35 and n < 4000)
    for (x, n, r) in TRUNKS[4:]:                              # low boughs with leaves, high behind the walk
        if n < 1900 or RNG.uniform() < 0.45:
            continue
        up = RNG.uniform(1300, 2600)
        if hides_walk(x, n, 520, top=up + 400, up=up - 400):
            continue
        for k in range(int(RNG.integers(1, 3))):
            a = RNG.uniform(0, 2 * math.pi)
            tip = np.array([x + math.cos(a) * (r * 1.6 + 500), n + math.sin(a) * (r * 1.6 + 500), up + k * 260])
            B.tube(mb("bark"), [(x, n, up - 200), (x + math.cos(a) * r * 2, n + math.sin(a) * r * 2, up), tip],
                   [r * 0.3, r * 0.18, r * 0.06], pick(RNG, TRUNK, 1)[0], sides=7, rng=RNG)
            sz = RNG.uniform(300, 480)
            B.leaf_cloud(mb("leaf_dark"), RNG, tip, (sz, sz * 0.85, sz * 0.5), int(sz * 0.6), RNG.uniform(90, 120),
                         A.LEAF_DARK + ["#3a6a3a"], droop=0.45)


def build_undergrowth():
    for (x, n) in S.scatter(240, (-6000, -3200, 6500, 6000), min_dist=140, max_dist=1400, spacing=180):
        if creek_dist(x, n) < 330 or not clear_of_trunks(x, n, 40):
            continue
        s = RNG.uniform(150, 260)
        if hides_walk(x, n, 140, top=s * 0.8):
            s = 130.0
        A.fern(B, mb, RNG, (x, n, g1(x, n)), s, fronds=int(RNG.integers(6, 10)))
    for (x, n) in S.scatter(50, (-6000, -3200, 6500, 6000), min_dist=220, max_dist=1500, spacing=320):
        if creek_dist(x, n) < 380 or not clear_of_trunks(x, n, 80):
            continue
        sz = RNG.uniform(180, 300)
        if hides_walk(x, n, sz, top=sz * 1.1):
            continue
        A.bramble(B, mb, RNG, (x, n, g1(x, n)), sz, canes=int(RNG.integers(12, 18)))
    for (x, n) in S.scatter(30, (-6000, -3200, 6500, 6000), min_dist=200, max_dist=1600, spacing=500):
        if creek_dist(x, n) < 380 or not clear_of_trunks(x, n, 60):
            continue
        sz = RNG.uniform(180, 340)
        if hides_walk(x, n, sz / 2, top=sz * 0.6):
            continue
        z = g1(x, n)
        B.blobs(mb("stone"), [(x, n, z + sz * 0.2)], (sz * 0.55, sz * 0.45, sz * 0.4), pick(RNG, STONE_DARK, 1)[0], RNG, lump=0.22)
        B.blobs(mb("moss"), [(x, n, z + sz * 0.5)], (sz * 0.42, sz * 0.36, sz * 0.12), pick(RNG, A.MOSS, 1)[0], RNG, lump=0.3)
    # leaf litter on the floor, the trail included
    k = 7000
    x, n = RNG.uniform(-4500, 4500, k), RNG.uniform(-3200, 4000, k)
    on_walk = (dist_at(x, n) < 40) | (track_dist(x, n) < 200)
    ok = (creek_dist(x, n) > 300) & (~on_walk | (RNG.uniform(size=k) < 0.3))   # a few on the walk: dark leaves on
    x, n = x[ok], n[ok]                                                         # sunlit earth read as holes
    yaw = RNG.uniform(0, 2 * math.pi, len(x))
    B.leaves(mb("leaf"), np.stack([x, n, gh(x, n) + 5], -1), np.stack([np.cos(yaw), np.sin(yaw), np.zeros(len(x))], -1),
             np.broadcast_to(A.UP, (len(x), 3)) + RNG.normal(0, 0.25, (len(x), 3)), RNG.uniform(30, 58, len(x)),
             RNG.uniform(18, 30, len(x)), pick(RNG, LITTER, len(x), 0.12),
             fold=0.1)
    # roots across the trail, low and flat (the walk stays flat: they are paint, not steps)
    for (px, pn) in ((-1600, -2000), (-1300, -1500), (1050, -520), (1500, 300), (1750, 850)):
        a = RNG.uniform(-0.55, 0.55)                          # across the screen: one running into the picture
                                                              # stood up, pale in the sun, like a figure
        d = np.array([math.cos(a), math.sin(a)])
        side = np.array([-d[1], d[0]])
        t = np.linspace(-1, 1, 8)
        wig = np.cumsum(RNG.normal(0, 18, len(t)))
        wig -= wig.mean()
        pts = np.stack([px + d[0] * 420 * t + side[0] * wig, pn + d[1] * 420 * t + side[1] * wig,
                        np.array([-14, 2, 10, 0, 8, 12, 0, -12])], -1)
        col = pick(RNG, A.BARK_OLD, 1)[0] * 0.85
        path = B.smooth_path(pts, 4)
        B.tube(mb("bark"), path, np.linspace(36, 12, len(path)) * (1 + 0.25 * np.sin(np.arange(len(path)))), col, sides=8,
               rng=RNG, squash=0.7)
        k = int(RNG.integers(2, len(path) - 4))                # a side root
        q = path[k]
        tip = q + np.array([side[0] * 220 + d[0] * 120, side[1] * 220 + d[1] * 120, -16])
        B.tube(mb("bark"), B.smooth_path(np.array([q, (q + tip) / 2 + np.array([0, 0, 10]), tip]), 3), np.linspace(18, 5, 7),
               col, sides=6, rng=RNG, squash=0.7)


def build_hollow():
    hx, hn = HOLLOW
    for k in range(14):
        a = math.radians(-60 + k * 19)
        rr = PM.HOLLOW_R + RNG.uniform(140, 260)
        x, n = hx + math.cos(a) * rr, hn + math.sin(a) * rr
        if hides_walk(x, n, 150, top=150):
            continue
        B.blobs(mb("moss"), [(x, n, g1(x, n) + 20)], (RNG.uniform(150, 260), RNG.uniform(150, 240), RNG.uniform(60, 110)),
                pick(RNG, A.MOSS, 1)[0], RNG, lump=0.28)
        if RNG.uniform() < 0.6:
            A.fern(B, mb, RNG, (x, n, g1(x, n) + 40), RNG.uniform(160, 220))
    log = B.smooth_path(np.array([(hx - 600, hn + 620, 40), (hx, hn + 600, 70), (hx + 520, hn + 560, 90)]), 5)
    B.tube(mb("bark"), log, np.linspace(150, 120, len(log)), pick(RNG, A.BARK_OLD, 1)[0], sides=14, rng=RNG)
    B.blobs(mb("moss"), [(hx - 100, hn + 600, 210)], (420, 140, 50), pick(RNG, A.MOSS, 1)[0], RNG, lump=0.3)
    for _ in range(6):                                        # shelf fungi on the log's flank
        p = log[int(RNG.integers(1, len(log) - 1))] + np.array([0, -150, RNG.uniform(-30, 60)])
        B.blobs(mb("cap"), [p], (60, 40, 12), pick(RNG, ["#c8a070", "#b88a5a", "#d8b888"], 1)[0], RNG, lump=0.15)
    if not hides_walk(hx + 560, hn - 120, 180, top=260):
        B.blobs(mb("stone"), [(hx + 560, hn - 120, g1(hx + 560, hn - 120) + 80)], (190, 160, 150), pick(RNG, STONE_DARK, 1)[0], RNG,
                lump=0.22)
    for k in range(7):                                        # the pale glowing mushrooms by the log
        x, n = hx - 420 + k * 140 + RNG.uniform(-40, 40), hn + 450 + RNG.uniform(-40, 40)
        z = g1(x, n)
        h = RNG.uniform(50, 90)
        B.lathe(mb("stone"), [(12, 0), (9, h * 0.6), (8, h)], (x, n, z), hexc("#e8dcc4"), segs=6)
        B.lathe(mb("glow"), [(30, h - 4), (34, h + 4), (24, h + 16), (2, h + 22)], (x, n, z), hexc("#cfe8b0"), segs=8)
    S.point("HollowGlow", (hx - 100, hn + 380, 140), colour=(0.75, 0.95, 0.6), power=120.0, radius=1.0)


def build_canopy():
    """The blockout's canopy sheet (light only) with its gaps over the trail, and leaf sprays round the gaps so
    the pools of sun are dappled at their edges."""
    pools = [((-1450, -1650), 330), ((-150, BZ), 300), ((1300, -150), 320), (HOLLOW, 360), ((1880, 1150), 300),
             ((-3200, 600), 380), ((3600, 2600), 420), ((-900, 3400), 360)]
    off = -SUN[:2] * (CANOPY_UP / -SUN[2])
    gaps = [(np.array(g) + off, r) for g, r in pools]
    step = 150.0
    gx = np.arange(-16000, 16000, step)
    gn = np.arange(-12000, 16000, step)
    X, N = np.meshgrid(gx, gn)
    keep = np.ones_like(X, bool)
    for (c, r) in gaps:
        keep &= np.hypot(X + step / 2 - c[0], N + step / 2 - c[1]) > r
    ii, jj = np.nonzero(keep)
    x0, n0 = gx[jj], gn[ii]
    v = np.stack([np.stack([x0, n0], -1), np.stack([x0 + step, n0], -1), np.stack([x0 + step, n0 + step], -1),
                  np.stack([x0, n0 + step], -1)], 1).reshape(-1, 2)
    v = np.hstack([v, np.full((len(v), 1), CANOPY_UP)])
    sheet = B.MB()
    sheet.add(v, hexc("#203020"), quads=np.arange(len(v)).reshape(-1, 4))
    sheet.build("canopy_sheet", MATS["gobo"], camera=False)
    spray = B.MB()
    for (c, r) in gaps:
        for _ in range(int(r / 18)):
            a, rr = RNG.uniform(0, 2 * math.pi), r * RNG.uniform(0.5, 1.15)
            p = np.array([c[0] + math.cos(a) * rr, c[1] + math.sin(a) * rr, CANOPY_UP - RNG.uniform(20, 200)])
            s = RNG.uniform(60, 150)
            B.leaf_cloud(spray, RNG, p, (s, s, s * 0.4), int(RNG.integers(5, 12)), RNG.uniform(90, 160), A.LEAF, droop=0.1)
    spray.build("canopy_spray", MATS["gobo"], camera=False)
    if ARGS["haze"] > 0:                                      # forest air, for the shafts
        air = B.MB()
        x0, x1, n0, n1, z0, z1 = -7000.0, 7000.0, -3600.0, 7000.0, -200.0, CANOPY_UP - 250
        cv = [(x0, n0, z0), (x1, n0, z0), (x1, n1, z0), (x0, n1, z0), (x0, n0, z1), (x1, n0, z1), (x1, n1, z1), (x0, n1, z1)]
        air.add(cv, (1, 1, 1), quads=[(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
        air.build("haze", A.mat_haze(B, density=0.012 * ARGS["haze"], colour=(0.78, 0.9, 0.95), anisotropy=0.0), shadow=False)


# --------------------------------------------------------------------------- materials, light, render
MATS = {
    "soil": A.mat_soil(B), "bark": B.mat_bark(), "wood": B.mat_wood(), "stone": B.mat_rough("stone", 2.4, 0.3),
    "moss": B.mat_rough("moss", 9.0, 0.35, rough=0.95, bump=0.8, bump_dist=0.02), "leaf": B.mat_leaf("leaf", 0.3),
    "leaf_dark": B.mat_leaf("leaf_dark", 0.2), "gobo": B.mat_leaf("gobo", 0.0), "water": A.mat_water(B),
    "cap": B.mat_rough("cap", 9.0, 0.16, rough=0.5, bump=0.2), "glow": B.mat_emit("glow", "#cfe8b0", 3.0),
}


def main():
    import bpy
    build_ground()
    build_creek()
    build_bridge()
    build_trees()
    build_undergrowth()
    build_hollow()
    for (mat, piece), m in MBS.items():
        m.build(f"{mat}_{piece}", MATS[mat], pass_index=piece)
    build_canopy()
    S.sun(direction=tuple(SUN), energy=9.0, colour=(0.92, 0.95, 0.86), sky="#56767a", sky_strength=0.6)   # a pale sun, a
    # teal shade: the Thornwood is graded toward the Evil Forest's cold blue-green (the mood rooms), not the village's gold
    S.area("CanopyFill", (0, 1500, CANOPY_UP - 300), 16000, colour=(0.55, 0.78, 0.86), power=140000.0)
    sc = bpy.context.scene
    haze = bpy.data.objects.get("haze")
    if haze is not None:                                      # the fill lights the forest, not its air: only the
        fill = bpy.data.objects["CanopyFill"]                 # sun through the gaps does, so the air shows shafts
        keep = bpy.data.collections.new("haze_unlit")
        keep.objects.link(haze)
        fill.light_linking.receiver_collection = keep
        keep.collection_objects[0].light_linking.link_state = "EXCLUDE"
        sc.world.cycles_visibility.scatter = bool(ARGS["sky_haze"])
    sc.cycles.volume_step_rate = 4.0                          # a coarse march: the haze is thin and smooth
    sc.cycles.volume_max_steps = 256
    S.render()


main()

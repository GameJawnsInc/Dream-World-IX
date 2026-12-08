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
THE FOLLOW-UP PASS (Fable 5.2), on the same camera, plan and front pieces:
  - the trunks are fluted and buttressed (ridges of bark down each lathe), some with a broken stub and a burl, and a
    far trunk fades into the forest's air, so the wall of trunks is layers (they were smooth pipes of one dark);
  - layered rock, Cliff Hollow's, comes out of the ground east of the way out and rises behind the mossy hollow
    (``build_scarp``: lib's ``Strata``, blocks at its foot, roots down its face, lone blocks beside the east trail);
  - what people left (``build_props``): the last of the Old Road's rail fence at the west door, two of the village's
    way lanterns, dark, at the bridge and at the way out, and a fallen giant in the fern bank below the east trail;
  - the Evil Forest's pale mushrooms in clusters; the roots across the trail are lib's ``root`` near the earth's value;
  - the sun is weaker and a little warmer (the pools were clipped sky-blue blots under the cold grade), two pools
    stand among the west trunks, one on the rock, one on the fallen giant, one on the trail beyond the leaning trunks;
  - what stands beside the walk is tested as wide and as tall as it really is, on the ground it stands on (``hw``).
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
MIST = "#587270"                                                  # what a far trunk fades to: the forest's air
PALE_CAP = ["#6c746c", "#767c70", "#646e68", "#7c8076", "#70746c"]   # the Evil Forest's pale mushrooms (a paler, bluer
                                                                     # cap went electric blue under the cool grade)
RAIL_OLD = ["#6c6a5c", "#626456", "#747060", "#5a5c50"]          # the Old Road's split rails, gone green-grey in the shade
ROOT_COL = ["#5a5040", "#52493b", "#625844", "#4c4538"]          # a root in the trail: near the earth's value, not black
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

# the scarp: a low face of layered rock (Cliff Hollow's) that comes out of the ground beside the way out and rises
# eastward behind the mossy hollow. All of it is north of every walkable spot, so it hides no walker.
_sc = PL.smooth_path([(2230, 2150), (2400, 1720), (2700, 1400), (3100, 1250), (3700, 1140), (4400, 900), (5300, 450)], 14)
_sa = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(_sc, axis=0), axis=1))])
SC_ARC = np.arange(0.0, _sa[-1], 28.0)
SC_LINE = np.stack([np.interp(SC_ARC, _sa, _sc[:, 0]), np.interp(SC_ARC, _sa, _sc[:, 1])], -1)
_t = np.gradient(SC_LINE, axis=0)
_t /= np.linalg.norm(_t, axis=1)[:, None]
SC_NRM = np.stack([_t[:, 1], -_t[:, 0]], -1)                      # the way the face looks: south-west, at the camera
SC_BACK = 0.14                                                    # it leans back this much per unit up


def scarp_top(s):
    s = np.asarray(s, float)
    return 240 + 980 * A.smoothstep(s / 1500.0) + 160 * (B.fbm(s / 600.0 + 3, np.zeros_like(s) + 7, 3, 21) - 0.5)         + 60 * np.sin(s / 170.0)


def scarp_lift(x, n):
    """How high the ground stands at (x, n) if it is on top of the scarp (behind its face), else 0; and how far behind."""
    d = np.hypot(SC_LINE[:, 0] - x, SC_LINE[:, 1] - n)
    k = int(np.argmin(d))
    back = -float((x - SC_LINE[k, 0]) * SC_NRM[k, 0] + (n - SC_LINE[k, 1]) * SC_NRM[k, 1])
    if back < -40 or (k in (0, len(SC_ARC) - 1) and d[k] > 200):
        return 0.0, back
    return float(scarp_top(SC_ARC[k])) + 60.0, back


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
    col = col * (1 - 0.4 * far) + hexc(MIST) * (0.22 * far)      # the far floor goes into the air, not into black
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


def hw(x, n, r, top):
    """``hides_walk`` for a thing standing on the ground at (x, n), ``top`` tall (the ground rises off the walk)."""
    return hides_walk(x, n, r, top=g1(x, n) + top)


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
        if hw(q[0], q[1], sz * 0.7, sz):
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
        if abs(q[1] - BZ) < 420 or q[1] > 6000 or hw(q[0], q[1], 190, 190):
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
    z = g1(x, n) + scarp_lift(x, n)[0]
    h = exit_height(x, n) if h is None else h
    col = pick(RNG, TRUNK, 1, 0.06)[0]
    mist = float(np.clip((n - 1200) / 5200.0, 0, 0.62))        # a far trunk fades into the forest's air: layers,
    col = col * (1 - mist) + hexc(MIST) * mist                 # not one wall of the same dark
    prof = [(r * 1.8, -60), (r * 1.35, 90), (r * 1.08, 300), (r * 1.0, h * 0.35), (r * 0.94, h * 0.65), (r * 0.88, h)]
    B.lathe(mb("bark", piece), prof, (x, n, z), np.array([col * 0.9, col, col, col * 1.05, col, col * 0.95]), segs=18,
            wobble=0.08, seed=int(RNG.integers(1e6)))
    ph = np.array([p[1] for p in prof])
    pr = np.array([p[0] for p in prof])
    nf = int(RNG.integers(7, 11))                              # flutes: ridges of bark that run down the trunk and
    for i in range(nf):                                        # flare into the floor as buttresses (a smooth lathe
        a = 2 * math.pi * i / nf + RNG.normal(0, 0.14)         # is a pipe)
        top = h if piece else h * RNG.uniform(0.4, 1.0)
        fh = np.array([-50.0, 70, 240, 620, max(top * 0.5, 700), max(top, 900)])
        fr = np.interp(fh, ph, pr) * np.array([1.0 + 0.16 * (1 if piece else RNG.uniform(0.6, 1.6)), 1.06, 1.0, 0.96, 0.95, 0.93])
        tw = a + RNG.normal(0, 0.05) * fh / 1000.0
        pts = B.smooth_path(np.stack([x + np.cos(tw) * fr, n + np.sin(tw) * fr, z + fh], -1), 3)
        rad = np.interp(np.linspace(0, 1, len(pts)), [0, 0.12, 0.3, 0.6, 1], np.array([0.36, 0.26, 0.19, 0.15, 0.07]) * r)
        B.tube(mb("bark", piece), pts, rad, col * RNG.uniform(0.92, 1.22), sides=6, rng=RNG)
    for _ in range(0 if piece else int(RNG.integers(0, 3))):   # a broken stub or two, and a burl
        hh = RNG.uniform(500, min(h, 2600))
        a = RNG.uniform(0, 2 * math.pi)
        rr = float(np.interp(hh, ph, pr))
        d = np.array([math.cos(a), math.sin(a), RNG.uniform(0.25, 0.7)])
        p0 = np.array([x + math.cos(a) * rr * 0.8, n + math.sin(a) * rr * 0.8, z + hh])
        ln = r * RNG.uniform(0.8, 1.9)
        if not hides_walk(x + math.cos(a) * (rr + ln), n + math.sin(a) * (rr + ln), 60, top=hh + ln, up=hh - 80):
            B.tube(mb("bark"), [p0, p0 + d * ln * 0.6, p0 + d * ln + RNG.normal(0, 14, 3)], [r * 0.24, r * 0.17, r * 0.11],
                   col * RNG.uniform(0.85, 1.1), sides=7, rng=RNG)
        B.blobs(mb("bark"), [p0 + d * 20 - A.UP * RNG.uniform(200, 700)], (r * 0.3, r * 0.3, r * 0.36), col * 1.05, RNG, lump=0.3)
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
ROCKS = []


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
        lift, back = scarp_lift(x, n)
        if (lift and back < r * 1.9 + 120) or (not lift and -back < r * 2.0 + 260 and back > -900
                                              and np.hypot(SC_LINE[:, 0] - x, SC_LINE[:, 1] - n).min() < r * 2.0 + 260):
            continue                                          # not in the rock's face, and not hard against its foot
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


def pale_mushrooms(x, n, k, spread=90.0, size=1.0, lift=None):
    """The Evil Forest's pale mushrooms, in a cluster (not lit: the hollow's are the ones that glow)."""
    for _ in range(k):
        px, pn = x + RNG.normal(0, spread), n + RNG.normal(0, spread * 0.7)
        r, h = RNG.uniform(18, 38) * size, RNG.uniform(34, 84) * size
        if lift is None and (dist_at(px, pn) < 30 or hw(px, pn, r + 20, h + r)):
            continue
        z = g1(px, pn) if lift is None else lift
        B.lathe(mb("stone"), [(r * 0.28, -6), (r * 0.2, h * 0.6), (r * 0.18, h)], (px, pn, z), hexc("#7e867e"), segs=6)
        B.lathe(mb("cap"), [(r * 0.95, h - 6), (r, h + r * 0.1), (r * 0.75, h + r * 0.36), (r * 0.35, h + r * 0.6),
                            (0.5, h + r * 0.68)], (px, pn, z), pick(RNG, PALE_CAP, 1, 0.05)[0], segs=9)


def build_scarp():
    """Layered rock, Cliff Hollow's: a face that comes out of the ground east of the way out and rises behind the
    mossy hollow, blocks fallen at its foot, roots of the trees on top creeping down it; and lone blocks standing
    out of the forest floor beside the east trail, more of them toward the cave end."""
    st = A.Strata(B, RNG, 1700, x0=-300.0, x1=float(SC_ARC[-1]) + 300, band=(110.0, 400.0), joint=(240.0, 800.0),
                  pinch=45.0, ledge_floor=0.1)
    K, R = len(SC_ARC), 64
    g0 = np.array([g1(x, n) for x, n in SC_LINE])
    top = scarp_top(SC_ARC)
    fr = np.linspace(0, 1, R)
    Hh = (g0 - 80)[None, :] + fr[:, None] * (top - g0 + 80)[None, :]
    S2 = np.broadcast_to(SC_ARC[None, :], Hh.shape)

    def face(s_, h_, k_):
        return st.offset(s_, h_) - SC_BACK * (h_ - g0[k_])

    off = face(S2, Hh, np.arange(K)[None, :]) - 70 * A.smoothstep((fr[:, None] - 0.9) / 0.1)   # its lip worn round
    V = np.stack([SC_LINE[None, :, 0] + SC_NRM[None, :, 0] * off, SC_LINE[None, :, 1] + SC_NRM[None, :, 1] * off, Hh], -1)
    C = st.colour(S2, Hh)
    kb, pb = st.bed(S2, Hh)
    mossc = np.array([hexc(c) for c in A.CLIFF_MOSS])
    m = np.clip((B.fbm(S2 / 300.0 + 4, Hh / 160.0 + 2, 3, 17) - 0.42) * 3, 0, 1) * (0.3 + 0.7 * A.smoothstep((pb - 0.7) / 0.3))
    m = np.maximum(m, 0.9 * A.smoothstep((fr[:, None] - 0.86) / 0.14) * np.ones_like(Hh))     # moss over the lip,
    m = np.maximum(m, 0.7 * (1 - A.smoothstep((Hh - g0[None, :]) / 170.0)))                    # and at its foot
    C = C * (1 - m[..., None]) + mossc[kb % len(mossc)] * m[..., None]
    i, j = np.meshgrid(np.arange(R - 1), np.arange(K - 1), indexing="ij")
    a = (i * K + j).ravel()
    A.add_quads(mb("cliff"), V.reshape(-1, 3), C.reshape(-1, 3), np.stack([a, a + 1, a + K + 1, a + K], -1), smooth=True)
    back = np.array([120.0, 500.0, 1800.0])                   # the ground on top of it
    rise = np.array([60.0, 110.0, 170.0])
    capv = np.concatenate([V[-1][None], np.stack([SC_LINE[None, :, 0] - SC_NRM[None, :, 0] * back[:, None],
                                                  SC_LINE[None, :, 1] - SC_NRM[None, :, 1] * back[:, None],
                                                  top[None, :] + rise[:, None]], -1)])
    fl = np.array([hexc(c) for c in A.FOREST_FLOOR])
    mt = B.fbm(capv[..., 0] / 380.0 + 2, capv[..., 1] / 380.0 + 5, 3, 7)[..., None]
    capc = (fl[0] * (1 - mt) + fl[3] * mt) * 0.5 + hexc(A.MOSS[0]) * 0.5
    i, j = np.meshgrid(np.arange(3), np.arange(K - 1), indexing="ij")
    a = (i * K + j).ravel()
    mb("soil").add(capv.reshape(-1, 3), capc.reshape(-1, 3), quads=np.stack([a, a + 1, a + K + 1, a + K], -1),
                   uv=np.zeros((capv.shape[0] * K, 2)), smooth=True)
    for k in range(4, K - 4, 3):                              # ferns and hanging moss along the lip
        if RNG.uniform() < 0.45:
            q = SC_LINE[k] - SC_NRM[k] * RNG.uniform(20, 110)
            A.fern(B, mb, RNG, (q[0], q[1], top[k] + 30), RNG.uniform(150, 240))
        if RNG.uniform() < 0.5:
            q = np.array([*(SC_LINE[k] + SC_NRM[k] * (off[-4, k] + 8)), Hh[-4, k]])
            ln = RNG.uniform(90, 300)
            B.tube(mb("moss"), [q, q - A.UP * ln * 0.5 + RNG.normal(0, 8, 3), q - A.UP * ln], [10, 6, 2],
                   hexc("#5a6e46"), sides=4, cap=False, rng=RNG)

    def kk(s_):
        return int(np.clip(s_ / 28.0, 0, K - 1))

    for _ in range(8):                                        # roots of the trees on top, down over the face
        s0, drift = RNG.uniform(450, min(SC_ARC[-1] - 300, 3400)), RNG.normal(0, 0.3)
        k = kk(s0)
        pts = [(SC_LINE[k, 0] - SC_NRM[k, 0] * 220, SC_LINE[k, 1] - SC_NRM[k, 1] * 220, top[k] + 100),
               (SC_LINE[k, 0] - SC_NRM[k, 0] * 30, SC_LINE[k, 1] - SC_NRM[k, 1] * 30, top[k] + 45)]
        for f in np.linspace(0.86, 0.02, 9):
            k2 = kk(s0 + drift * (1 - f) * 900 + RNG.normal(0, 22))
            hh = g0[k2] + f * (top[k2] - g0[k2])
            o = float(face(np.array([SC_ARC[k2]]), np.array([hh]), np.array([k2]))[0]) + 20
            pts.append((SC_LINE[k2, 0] + SC_NRM[k2, 0] * o, SC_LINE[k2, 1] + SC_NRM[k2, 1] * o, hh))
        A.root(B, mb, RNG, pts, RNG.uniform(36, 68), 9.0, knots=5, wander=0.2, rootlets=3, rootlet_len=(120.0, 320.0),
               normal=(SC_NRM[k, 0], SC_NRM[k, 1], 0.25))
    for _ in range(30):                                       # blocks fallen at its foot
        k = kk(RNG.uniform(60, min(SC_ARC[-1], 3700)))
        out = RNG.uniform(110, 520)
        x, n = SC_LINE[k] + SC_NRM[k] * out
        sz = RNG.uniform(70, 230) * (1.2 - out / 900.0)
        if dist_at(x, n) < sz * 1.3 + 70 or hw(x, n, sz * 1.3, sz * 1.7) or (abs(n - 1050) < 280 and 2050 < x < 3400) \
                or not clear_of_trunks(x, n, sz):
            continue
        ROCKS.append((x, n, sz * 1.2))
        A.rock_block(B, mb, RNG, (x, n, g1(x, n) + sz * 0.42), (sz * RNG.uniform(0.9, 1.4), sz * RNG.uniform(0.7, 1.0),
                     sz * RNG.uniform(0.55, 0.85)), cuts=int(RNG.integers(9, 13)), flat_top=0.8, moss=RNG.uniform(0.3, 0.8))
    for (x, n) in S.scatter(70, (350, -1500, 4300, 2700), min_dist=170, max_dist=1000, spacing=340):
        if RNG.uniform() > np.clip((x - 100) / 2600.0, 0.15, 0.85) or creek_dist(x, n) < 400 or not clear_of_trunks(x, n, 120) \
                or math.hypot(x - 1900, n + 1900) < 800 or scarp_lift(x, n)[0]:
            continue
        sz = RNG.uniform(100, 240)
        if hw(x, n, sz * 1.5, sz * 1.8):
            sz = 75.0
            if hw(x, n, sz * 1.5, sz * 1.8):
                continue
        ROCKS.append((x, n, sz * 1.4))
        for b in range(int(RNG.integers(1, 4))):              # a bed or two standing out of the floor, split in blocks
            f = 1.0 if b == 0 else RNG.uniform(0.45, 0.7)
            q = (x + (0 if b == 0 else RNG.normal(0, sz * 0.7)), n + (0 if b == 0 else RNG.normal(0, sz * 0.4)))
            if b and (dist_at(*q) < sz * f * 1.5 + 80 or hw(q[0], q[1], sz * f * 1.5, sz * f * 1.8)):
                continue                                      # (one rolled onto the hollow's floor, the audit found)
            A.rock_block(B, mb, RNG, (q[0], q[1], g1(*q) + sz * f * 0.36), (sz * f * RNG.uniform(1.0, 1.5), sz * f * RNG.uniform(0.7, 1.0),
                         sz * f * RNG.uniform(0.5, 0.8)), cuts=int(RNG.integers(9, 13)), flat_top=0.78, moss=RNG.uniform(0.35, 0.85))
    TRUNKS.extend(ROCKS)                                      # the undergrowth keeps off them, as off the trunks


def build_props():
    """What people left: the last lengths of the Old Road's fence where the trail comes in, two of the village's way
    lanterns (dark: the lamp-stone is gone), and a giant come down long ago in the fern bank below the east trail."""
    A.rail_fence(B, mb, RNG, [(-2150, -2300), (-2050, -1800), (-1750, -1300), (-1560, -960)], gh, colours=RAIL_OLD,
                 dropped={(1, 1)}, missing={(2, 0), (2, 1)})
    for (x, n) in ((-1900, -1050), (-2300, -1500), (-2450, -900)):
        if clear_of_trunks(x, n, 160) and not hw(x, n, 190, 240):
            A.boulder(B, mb, RNG, (x, n, g1(x, n)), (175, 140, 130), colours=STONE_DARK, lichen=8, moss=0.95)
            TRUNKS.append((x, n, 180))
            break
    for (x, n), arm in (((-760, -430), (1.0, -0.25)), ((2430, 1150), (-1.0, -0.2))):
        print("lantern post", (x, n), "clear of trunks:", clear_of_trunks(x, n, 40), "hides:", hw(x, n, 60, 860), hw(x + arm[0] * 190, n + arm[1] * 190, 90, 860))
        g = g1(x, n)                                          # lib.lantern_post, taller and its lantern half as big again:
        d = B.unit(np.array([arm[0], arm[1], 0.0]))           # at this camera's distance the lane's was a hair
        offs, ups = np.array([0.0, -8, -26, 70, 190]), np.array([-20.0, 420, 700, 830, 815])
        post = B.smooth_path(np.stack([x + offs * d[0], n + offs * d[1], g + ups], -1), 4)
        B.tube(mb("wood"), post, np.linspace(34, 17, len(post)), hexc("#5c5446"), sides=7, rng=RNG)
        A.dark_lantern(B, mb, RNG, post[-1] - A.UP * 4, chain=60.0, scale=1.2)
        B.blobs(mb("moss"), [(x, n, g1(x, n) + 10)], (70, 60, 30), pick(RNG, A.MOSS, 1)[0], RNG, lump=0.3)
        TRUNKS.append((x, n, 60))
    line = np.array([(1230, -2340), (1800, -2060), (2390, -1730)], float)       # the fallen giant
    z = np.array([g1(*q) for q in line]) + np.array([70.0, 95.0, 80.0])
    log = B.smooth_path(np.hstack([line, z[:, None]]), 6)
    print("fallen log hides a walker:", [hw(q[0], q[1], 150, 240) for q in log[::4]])
    rad = np.linspace(128, 96, len(log)) * (1 + 0.06 * np.sin(np.arange(len(log)) * 1.7))
    B.tube(mb("bark"), log, rad, pick(RNG, A.BARK_OLD, 1)[0] * 0.9, sides=16, rng=RNG)
    for q, r_ in ((log[0], 128), (log[-1], 96)):              # its broken ends: pale heartwood, hollow at the middle
        B.blobs(mb("wood"), [q], (r_ * 0.8, r_ * 0.8, r_ * 0.8), hexc("#7a705a"), RNG, lump=0.2)
    for k in range(3, len(log) - 2, 3):                       # moss along its back, a stub, ferns against it
        B.blobs(mb("moss"), [log[k] + A.UP * rad[k] * 0.8], (RNG.uniform(120, 220), 75, 28), pick(RNG, A.MOSS, 1)[0], RNG,
                lump=0.3)
    st0 = log[len(log) // 2]
    B.tube(mb("bark"), [st0, st0 + np.array([-60, 90, 190]), st0 + np.array([-90, 120, 300])], [50, 36, 22],
           pick(RNG, A.BARK_OLD, 1)[0], sides=7, rng=RNG)
    for _ in range(9):                                        # shelf fungi and pale mushrooms on it and under it
        k = int(RNG.integers(1, len(log) - 1))
        B.blobs(mb("cap"), [log[k] + np.array([RNG.uniform(-20, 20), -rad[k] * 0.9, RNG.uniform(-40, 50)])], (62, 42, 12),
                pick(RNG, PALE_CAP, 1)[0], RNG, lump=0.15)
    pale_mushrooms(1560, -2330, 5, spread=120)
    pale_mushrooms(2200, -1990, 4, spread=110)
    TRUNKS.extend([(q[0], q[1], 150) for q in log[::2]])
    near = [(x, n, r) for (x, n, r) in TRUNKS[4:] if r > 100 and n < 2600 and dist_at(x, n) < 900]
    for i in RNG.permutation(len(near))[:7]:                 # pale mushrooms at some trunks' feet, on the camera's side
        x, n, r = near[int(i)]
        a = RNG.uniform(-2.6, -0.5)
        pale_mushrooms(x + math.cos(a) * r * 1.7, n + math.sin(a) * r * 1.7, int(RNG.integers(3, 7)), spread=70)


def build_undergrowth():
    for (x, n) in S.scatter(240, (-6000, -3200, 6500, 6000), min_dist=140, max_dist=1400, spacing=180):
        if creek_dist(x, n) < 330 or not clear_of_trunks(x, n, 40):
            continue
        s = RNG.uniform(150, 260)
        if hw(x, n, s * 0.9, s * 0.8):
            s = 120.0
            if hw(x, n, s * 0.9, s * 0.8):
                continue
        A.fern(B, mb, RNG, (x, n, g1(x, n)), s, fronds=int(RNG.integers(6, 10)))
    for (x, n) in S.scatter(50, (-6000, -3200, 6500, 6000), min_dist=220, max_dist=1500, spacing=320):
        if creek_dist(x, n) < 380 or not clear_of_trunks(x, n, 80):
            continue
        sz = RNG.uniform(180, 300)
        if hw(x, n, sz * 1.35, sz * 1.5):                    # its canes arch out past its size
            continue
        A.bramble(B, mb, RNG, (x, n, g1(x, n)), sz, canes=int(RNG.integers(12, 18)))
    for (x, n) in S.scatter(30, (-6000, -3200, 6500, 6000), min_dist=200, max_dist=1600, spacing=500):
        if creek_dist(x, n) < 380 or not clear_of_trunks(x, n, 60):
            continue
        sz = RNG.uniform(180, 340)
        if hw(x, n, sz * 0.7, sz * 0.8):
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
        # the follow-up pass: a knotted root near the earth's own value, half sunk, with side roots (the first pass's
        # dark, even tubes read as snakes lying on the trail)
        pts[:, 2] -= 10
        A.root(B, mb, RNG, pts, 36, 7, colours=ROOT_COL, knots=5, wander=0.3, rootlets=3, rootlet_len=(110.0, 260.0), squash=0.6,
               sides=8)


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
    S.point("HollowGlow", (hx - 100, hn + 380, 140), colour=(0.75, 0.95, 0.6), power=60.0, radius=1.0)
    pale_mushrooms(hx + 380, hn + 520, 6, spread=90, size=1.2)
    pale_mushrooms(hx - 560, hn + 470, 5, spread=80)


def build_canopy():
    """The blockout's canopy sheet (light only) with its gaps over the trail, and leaf sprays round the gaps so
    the pools of sun are dappled at their edges."""
    pools = [((-1450, -1650), 330), ((-150, BZ), 300), ((1300, -150), 320), (HOLLOW, 360), ((1880, 1150), 300),
             ((-3200, 600), 380), ((-900, 3400), 360),
             # the follow-up pass: the first pass's pool at (3600, 2600) is gone (its shaft crossed a leaning trunk of the
             # way out and bleached it); one on the fallen giant in the fern bank, one on the rock behind the hollow,
             # one on the trail beyond the leaning trunks, where the way on goes
             ((2050, -1800), 300), ((3250, 1330), 360), ((2010, 2750), 300),
             # and two among the trunks west of the creek: the west screen's wall of trunks was one dark
             ((-1700, 500), 300), ((-2600, 1700), 340)]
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
    "cap": B.mat_rough("cap", 9.0, 0.16, rough=0.5, bump=0.2), "glow": B.mat_emit("glow", "#cfe8b0", 1.3),
    "cliff": A.mat_cave(B, "cliff", floor_mask=False), "metal": B.mat_rough("metal", 6.0, 0.2, rough=0.55, bump=0.3),
    "glass": A.mat_glass(B),
}


def main():
    import bpy
    build_ground()
    build_creek()
    build_bridge()
    build_trees()
    build_scarp()
    build_props()
    build_undergrowth()
    build_hollow()
    for (mat, piece), m in MBS.items():
        m.build(f"{mat}_{piece}", MATS[mat], pass_index=piece)
    build_canopy()
    S.sun(direction=tuple(SUN), energy=7.5, colour=(1.0, 0.95, 0.8), sky="#56767a", sky_strength=0.6)   # a pale sun, a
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

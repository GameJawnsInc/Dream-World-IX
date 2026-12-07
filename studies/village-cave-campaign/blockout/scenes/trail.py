"""HM_TRAIL (31606) -- Thornwood Trail, blocked out in Blender on the field's exact (wide, scrolling) camera.

    blender -b -P studies/village-cave-campaign/blockout/scenes/trail.py -- [--spp 32] [--res 100]

(run.py does this with the right steps around it). Reads out/trail/cam.json and out/trail/plan.npz.

What is here, left to right (the picture is 768 wide and the view pans across it):
  - bottom-left: the trail in from the Old Road, between thorn brakes, passing BEHIND a giant foreground
    trunk (front piece 10, "trunk_w")
  - the middle: a creek running north-south through the whole picture in a cut channel, and the log bridge
    over it (its near rail is front piece 12, "rail"); the bridge deck is the only floor over the water
  - right of the creek: a second giant foreground trunk the trail passes behind (front piece 11, "trunk_e"),
    the fork, the spur to a mossy hollow (the chest's spot) at the far right
  - back-right: the trail leaving north between two leaning trunks (front piece 13, "arch")
  - everywhere else: big old trunks rising out of the top of the picture, ferns, thorn brakes, boulders.
    The canopy is ABOVE the picture: a light-only sheet with a few gaps, so the sun comes down in shafts
    (pools on the trail at the entry, the bridge, the fork, the hollow and the way out) and the rest is shade.

Plate trunks are placed only where they cannot stand in FRONT of a walkable spot on screen (the walker
would be drawn over a trunk that should hide them): ``hides_walk`` projects through the field camera and
rejects them. Anything that does stand in front of the walk is a front piece.
"""
import math
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bl_block as B  # noqa: E402
from bl_block import PAL, hexc, pick  # noqa: E402

S = B.Stage("trail")
R = S.rng
plan = S.plan
PM = S.room.plan()                        # the plan module, for its constants
BZ, BX = PM.BRIDGE_Z, PM.BRIDGE_X
HOLLOW = PM.HOLLOW
CREEK = B.PL.smooth_path(PM.CREEK, 10)
SUN = np.array([0.48, 0.42, -0.77])
SUN = SUN / np.linalg.norm(SUN)
CANOPY_UP = 4300.0                        # the light-only canopy sheet

PAL["floor"] = ["#3a4229", "#424a2c", "#353d27", "#4a4f30"]          # leaf litter and moss in shade
PAL["moss"] = ["#55693a", "#4d6236", "#5f7440"]
PAL["thorn"] = ["#4a2f2a", "#3e2824", "#563530"]
PAL["mud"] = ["#4a3f34", "#40362d"]
PAL["bark_old"] = ["#4c4636", "#433f31", "#55503e", "#3d3a2e"]


# ---- the field camera, for the occlusion test (validated against cam.json's own check points)
_c = S.cam
_pos = np.array(_c["ff9"]["pos"])
_R = np.array([_c["ff9"]["right"], _c["ff9"]["vertical"], _c["ff9"]["forward"]])
_RW, _RH = _c["range"]


def project(x, n, up):
    """(east, north, up) -> (canvas col, canvas row, depth along the view)."""
    v = _R @ (np.array([x, up, n], float) - _pos)
    return _RW / 2 + _c["proj"] * v[0] / v[2], _RH / 2 - _c["proj"] * _c["k"] * v[1] / v[2], v[2]


_err = max(max(abs(project(p["world"][0], p["world"][2], p["world"][1])[0] - p["canvas"][0]),
               abs(project(p["world"][0], p["world"][2], p["world"][1])[1] - p["canvas"][1])) for p in _c["check"])
assert _err < 0.5, f"the occlusion projector disagrees with the camera by {_err:.2f} px"

# every walkable spot (50-unit grid), its feet and head on the canvas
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
    if dtop < 60 or rt > rb:            # its top passes the camera: it covers everything above its base
        rt = -1e9
    rpx = _c["proj"] * r / dep
    hit = (W_DEP > dep + 40) & (np.abs(W_COL - c) < rpx + W_HALF) & (W_HEAD < rb) & (W_FOOT > rt)
    return bool(hit.any())


def creek_dist(x, n):
    d = np.full(np.shape(x), 1e9)
    for i in range(len(CREEK) - 1):
        d = np.minimum(d, B.PL._point_seg_dist(x, n, CREEK[i], CREEK[i + 1]))
    return d


ROAD_N = B.PL.smooth_path([(1950, 1550), (2060, 2200), (1960, 3000), (2150, 4200), (2050, 5600)], 10)
ROAD_S = B.PL.smooth_path([(-1750, -2650), (-1790, -3100), (-1720, -3800)], 6)


def track_dist(x, n):
    d = np.full(np.shape(x), 1e9)
    for path in (ROAD_N, ROAD_S):
        for i in range(len(path) - 1):
            d = np.minimum(d, B.PL._point_seg_dist(x, n, path[i], path[i + 1]))
    return d


# ---- the land: flat on the walk, a forest floor rising softly off it, the creek cut through the middle
def height(d, x, n):
    cd = creek_dist(x, n)
    forest = np.clip((d - 60) / 800.0, 0, 1) ** 1.2 * 230
    forest = forest + 45 * np.sin(x / 330.0) * np.cos(n / 280.0) * np.clip((d - 120) / 300, 0, 1)
    forest = forest * np.clip(1 - (260 - track_dist(x, n)) / 200, 0.25, 1)   # the trail beyond, worn down
    s = np.clip((cd - 300) / 260.0, 0, 1)            # 0 in the channel, 1 out on the forest floor
    bed = -300 * np.clip((340 - cd) / 140.0, 0, 1)
    return forest * s + bed


def colour(d, x, n):
    dirt, dirt2 = hexc(PAL["dirt"][0]), hexc(PAL["dirt"][3])
    fl, fl2 = hexc(PAL["floor"][0]), hexc(PAL["floor"][3])
    moss = hexc(PAL["moss"][0])
    mud = hexc(PAL["mud"][0])
    mott = 0.5 + 0.5 * np.sin(x / 91.0 + np.cos(n / 127.0) * 2.0)
    g = fl * (1 - mott[..., None]) + fl2 * mott[..., None]
    dr = dirt * (1 - mott[..., None] * 0.5) + dirt2 * (mott[..., None] * 0.5)
    # the hollow is mossy underfoot, still readably a floor
    hol = np.clip(1 - (np.hypot(x - HOLLOW[0], n - HOLLOW[1]) - 250) / 250.0, 0, 1)[..., None]
    dr = dr * (1 - 0.45 * hol) + moss * (0.45 * hol)
    on_track = np.clip(1 - (track_dist(x, n) - 170) / 70, 0, 1) * (np.hypot(x - 1950, n - 1550) < 9000)
    t = np.clip((d - 20) / 100.0, 0, 1)
    t = np.minimum(t, 1 - on_track)
    out = dr * (1 - t[..., None]) + g * t[..., None]
    cd = creek_dist(x, n)
    bank = np.clip(1 - (cd - 250) / 120.0, 0, 1)[..., None]
    out = out * (1 - bank) + mud * bank
    far = np.clip((n - 2500) / 6000.0, 0, 1)[..., None]      # the wood darkens into the distance
    return out * (1 - 0.55 * far)


S.ground(height, colour, step=50.0, extent=(-9000, -3800, 9000, 10500))

# ---- the creek: water in the channel, stones on its banks
water = S.mb("water")
_t = np.gradient(CREEK, axis=0)
_t = _t / np.linalg.norm(_t, axis=1)[:, None]
_nrm = np.stack([-_t[:, 1], _t[:, 0]], -1) * 265
_wv = np.concatenate([np.hstack([CREEK - _nrm, np.full((len(CREEK), 1), -170.0)]),
                      np.hstack([CREEK + _nrm, np.full((len(CREEK), 1), -170.0)])])
_m = len(CREEK)
_wc = hexc("#2a4448")[None, :] * (1 - 0.5 * np.clip((np.concatenate([CREEK[:, 1]] * 2) - 2500) / 6000, 0, 1))[:, None]
water.add(_wv, _wc, quads=[(i, i + 1, _m + i + 1, _m + i) for i in range(_m - 1)])
stones = S.mb()
for k in range(70):
    i = int(R.integers(0, len(CREEK) - 1))
    p = CREEK[i] + (CREEK[i + 1] - CREEK[i]) * R.uniform()
    side = R.choice([-1, 1])
    q = (p[0] + side * R.uniform(230, 330), p[1])
    if abs(q[1] - BZ) < 380 or q[1] > 7000:
        continue
    sz = R.uniform(70, 170)
    if hides_walk(q[0], q[1], sz / 2, top=sz):
        continue
    B.rock(stones, (q[0], q[1], -170), (sz, sz * R.uniform(0.7, 1.2), sz * 0.8), pick(R, PAL["rock"]), R)

# ---- the log bridge: two sill logs, a plank deck 600 wide (the walk on it is 400), rails
bridge = S.mb()
for side in (-1, 1):
    B.tube(bridge, [(-BX - 140, BZ + side * 250, -60), (BX + 140, BZ + side * 250, -60)], 80, pick(R, PAL["bark"]), sides=9)
B.bridge(bridge, (-BX - 60, BZ), (BX + 60, BZ), 600, R, height=22)
rail_n, rail_s = S.mb(), S.mb("vc", 12)
for mbr, zz in ((rail_n, BZ + 290), (rail_s, BZ - 290)):
    xs = np.linspace(-BX + 20, BX - 20, 5)
    for xx in xs:
        B.cylinder(mbr, (xx, zz, -40), 28, 330, pick(R, PAL["bark"]), segs=7)
    B.tube(mbr, [(xs[0], zz, 270), (xs[-1], zz, 270)], 26, pick(R, PAL["wood"]), sides=7)
    B.tube(mbr, [(xs[0], zz, 140), (xs[-1], zz, 140)], 20, pick(R, PAL["wood"]), sides=7)


# ---- giant trunks: a flared base, roots, a trunk rising out of the top of the picture
def exit_height(x, n, cap=6000.0):
    """How tall a trunk at (x, n) must be to leave the top of the picture (and no taller: a trunk that
    reaches past the camera's own plane balloons in perspective)."""
    h = 1200.0
    while h < cap:
        _c2, row, dep = project(x, n, h)
        if dep < 400 or row < -60:
            return h + 300
        h += 200
    return cap


def giant_trunk(mb, x, n, r, h=None, roots=4, lean=(0.0, 0.0), pal="bark_old"):
    z = S.ground_at(x, n)
    h = exit_height(x, n) if h is None else h
    col = pick(R, PAL[pal])
    prof = [(r * 1.75, -60), (r * 1.3, 90), (r * 1.05, 300), (r, 900), (r * 0.9, h)]
    B.lathe(mb, prof, (x, n, z), col, segs=14, wobble=0.06, seed=int(R.integers(1e6)), close_top=False)
    for k in range(roots):
        a = R.uniform(0, 2 * math.pi)
        L = r * R.uniform(2.0, 3.2)
        pts = [(x + math.cos(a) * r * 0.9, n + math.sin(a) * r * 0.9, z + 120),
               (x + math.cos(a) * L * 0.6, n + math.sin(a) * L * 0.6, z + 40),
               (x + math.cos(a) * L, n + math.sin(a) * L, z - 30)]
        B.tube(mb, pts, [r * 0.38, r * 0.22, r * 0.08], col * R.uniform(0.85, 1.05), sides=7)


# the two foreground giants the trail passes behind
giant_trunk(S.mb("vc", 10), *plan.pieces[10][1], 130, roots=4)
giant_trunk(S.mb("vc", 11), *plan.pieces[11][1], 135, roots=4)

# the two leaning trunks of the way out (front piece 13): they cross above the trail
arch = S.mb("vc", 13)
for (bx, bn), top in (((1530, 1560), (2300, 1650, 1500)), ((2380, 1540), (1600, 1680, 1600))):
    col = pick(R, PAL["bark_old"])
    gz = S.ground_at(bx, bn)
    B.lathe(arch, [(260, -60), (190, 80), (150, 260)], (bx, bn, gz), col, segs=12, wobble=0.06, close_top=False)
    mid = ((bx * 2 + top[0]) / 3, (bn * 2 + top[1]) / 3, top[2] * 0.4)
    B.tube(arch, [(bx, bn, gz + 200), mid, top, (top[0] * 2 - mid[0], top[1] + 60, top[2] * 1.4)], [150, 130, 95, 70],
           col, sides=9)
B.blob(arch, (1950, 1660, 1020), (260, 160, 120), pick(R, PAL["moss"]), R)            # moss where they cross

# plate trunks: the old wood all round, never in front of a walkable spot
trunk_mb = S.mb()
trunks = [(1530, 1560, 260), (2380, 1540, 260)]


def clear_of_trunks(x, n, gap):
    return all(math.hypot(x - a, n - b) > gap + r for a, b, r in trunks)


for p in (plan.pieces[10][1], plan.pieces[11][1]):
    trunks.append((p[0], p[1], 300))
for (x, n) in S.scatter(420, (-8000, -3400, 8000, 9500), min_dist=330, spacing=330):
    if creek_dist(x, n) < 420 or math.hypot(x - 1980, n - 2150) < 950:   # keep the way out open and dark
        continue
    r = R.uniform(110, 260) if n < 5000 else R.uniform(150, 320)
    if not clear_of_trunks(x, n, r + 60):
        continue
    if hides_walk(x, n, r * 1.3):
        continue
    trunks.append((x, n, r))
    giant_trunk(trunk_mb, x, n, r, roots=int(R.integers(2, 5)))

# low boughs and hanging moss on trunks well behind the walk (they read at the top of the picture)
bough = S.mb()
for (x, n, r) in trunks[4:]:
    if n < 1900 or R.uniform() < 0.45:
        continue
    up = R.uniform(1300, 2600)
    if hides_walk(x, n, 520, top=up + 400, up=up - 400):
        continue
    for k in range(int(R.integers(1, 3))):
        a = R.uniform(0, 2 * math.pi)
        c = (x + math.cos(a) * r * 1.6, n + math.sin(a) * r * 1.6, up + k * 260)
        B.blob(bough, c, (R.uniform(260, 460), R.uniform(220, 360), R.uniform(140, 220)),
               pick(R, PAL["leaf_dark"] + PAL["moss"][:1]), R)

# ---- undergrowth: ferns along the trail, thorn brakes (Thornwood), boulders
ferns = S.mb()
for (x, n) in S.scatter(260, (-6000, -3200, 6500, 6000), min_dist=140, max_dist=1400, spacing=170):
    if creek_dist(x, n) < 330 or not clear_of_trunks(x, n, 40):
        continue
    h = R.uniform(60, 120)
    if h > 90 and hides_walk(x, n, 120, top=h):
        h = 80
    B.blob(ferns, S.on_ground(x, n, h * 0.3), (R.uniform(110, 190), R.uniform(110, 190), h),
           pick(R, PAL["leaf_dark"] + PAL["leaf"][:2] + PAL["moss"]), R, lump=0.3)

thorn = S.mb()
for (x, n) in S.scatter(55, (-6000, -3200, 6500, 6000), min_dist=220, max_dist=1500, spacing=320):
    if creek_dist(x, n) < 380 or not clear_of_trunks(x, n, 80):
        continue
    sz = R.uniform(160, 300)
    if hides_walk(x, n, sz, top=sz * 1.1):
        continue
    base = S.on_ground(x, n, sz * 0.35)
    B.blob(thorn, base, (sz, sz * 0.9, sz * 0.6), pick(R, PAL["thorn"]), R, lump=0.35)
    for k in range(9):
        a, b = R.uniform(0, 2 * math.pi), R.uniform(0.2, 1.2)
        d = np.array([math.cos(a) * math.cos(b), math.sin(a) * math.cos(b), math.sin(b)])
        tip = np.array(base) + d * sz * R.uniform(1.0, 1.4)
        B.tube(thorn, [np.array(base) + d * sz * 0.5, tip], [18, 3], pick(R, PAL["thorn"]), sides=4)

rocks = S.mb()
for (x, n) in S.scatter(30, (-6000, -3200, 6500, 6000), min_dist=200, max_dist=1600, spacing=500):
    if creek_dist(x, n) < 380 or not clear_of_trunks(x, n, 60):
        continue
    sz = R.uniform(180, 340)
    if hides_walk(x, n, sz / 2, top=sz * 0.6):
        continue
    B.rock(rocks, S.on_ground(x, n), (sz, sz * 0.8, sz * 0.7), pick(R, PAL["rock"]), R)
    B.blob(rocks, S.on_ground(x, n, sz * 0.42), (sz * 0.42, sz * 0.36, sz * 0.12), pick(R, PAL["moss"]), R)

# ---- the mossy hollow: moss mounds round the rim, a boulder, a fallen log at its back
hol = S.mb()
hx, hn = HOLLOW
for k in range(14):
    a = math.radians(-60 + k * 19)
    rr = PM.HOLLOW_R + R.uniform(140, 260)
    x, n = hx + math.cos(a) * rr, hn + math.sin(a) * rr
    if hides_walk(x, n, 150, top=150):
        continue
    B.blob(hol, S.on_ground(x, n, 30), (R.uniform(150, 260), R.uniform(150, 240), R.uniform(70, 130)),
           pick(R, PAL["moss"]), R, lump=0.25)
B.tube(hol, [(hx - 600, hn + 620, 40), (hx + 520, hn + 560, 90)], [150, 120], pick(R, PAL["bark_old"]), sides=10)
B.blob(hol, (hx - 100, hn + 600, 230), (420, 140, 60), pick(R, PAL["moss"]), R)
if not hides_walk(hx + 560, hn - 120, 180, top=260):
    B.rock(hol, S.on_ground(hx + 560, hn - 120), (360, 300, 300), pick(R, PAL["rock"]), R)
for k in range(5):                                         # little pale mushrooms by the log
    x, n = hx - 400 + k * 170 + R.uniform(-40, 40), hn + 470 + R.uniform(-30, 30)
    B.cylinder(hol, S.on_ground(x, n), 14, 70, hexc("#e8dcc4"), segs=6)
    B.blob(S.mb("glow_soft"), S.on_ground(x, n, 80), (40, 40, 20), hexc("#cfe8b0"), R)


# ---- the sun: a light-only canopy sheet with a few gaps, so it falls in shafts on the trail
POOLS = [((-1450, -1650), 330), ((-150, BZ), 300), ((1300, -150), 320), (HOLLOW, 360), ((1880, 1150), 300),
         ((-3200, 600), 380), ((3600, 2600), 420), ((-900, 3400), 360)]
off = -SUN[:2] * (CANOPY_UP / -SUN[2])                  # from a lit ground spot up to its gap in the canopy
gaps = [(np.array(g) + off, r) for g, r in POOLS]
canopy = S.mb("vc", 0, camera=False)
step = 150.0
gx = np.arange(-16000, 16000, step)
gn = np.arange(-12000, 16000, step)
X, N = np.meshgrid(gx, gn)
keep = np.ones_like(X, bool)
for (c, r) in gaps:
    keep &= np.hypot(X + step / 2 - c[0], N + step / 2 - c[1]) > r
ii, jj = np.nonzero(keep)
v = []
for i, j in zip(ii.tolist(), jj.tolist()):
    x, n = gx[j], gn[i]
    v += [(x, n, CANOPY_UP), (x + step, n, CANOPY_UP), (x + step, n + step, CANOPY_UP), (x, n + step, CANOPY_UP)]
v = np.array(v)
canopy.add(v, hexc("#203020"), quads=np.arange(len(v)).reshape(-1, 4))

# (no visible shafts in the blockout: see-through beams rising toward the camera filled the frame;
# the light pools on the ground carry the idea, and the art pass can paint the shafts)

S.sun(energy=9.0, sky="#6c7a6a", sky_strength=0.6)
# under the canopy: a dim green-grey fill so the shade still reads
S.area("CanopyFill", (0, 1500, CANOPY_UP - 300), 16000, colour=(0.72, 0.85, 0.74), power=140000.0)
S.render()

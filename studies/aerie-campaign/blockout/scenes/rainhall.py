"""HG_RAINHALL (31702) -- the Rain Hall, blocked out in Blender on the field's exact camera ("int", pitch 27).

    blender -b -P studies/aerie-campaign/blockout/scenes/rainhall.py -- [--spp 32] [--res 100]

(run.py does this with the right steps around it). Reads out/rainhall/cam.json and out/rainhall/plan.npz, and the
shapes in plans/rainhall.py.

A hall carved in the rock, seen CUT-AWAY: the rock in front of the floor is sawn down to a low stub (front piece 10),
and so are the west wall south of the passage and the passage's south side; the east wall's sawn edge climbs from the
stub to full height. Everything sawn away is still there for the LIGHT (camera-invisible), with a lid over the whole
room, so the daylight comes in only where the hall lets it: through the slot window high in the west wall, and along
the passage from the Cloister. Oil lamps on the piers and a soft fill do the rest.

What is here:
  - flagstones over the floor, out along the passage to the left edge of the picture (to the Cloister)
  - the rain-shrine in the middle (front piece 11): a long stone basin, a timber trough over it on two stone posts,
    a line of drips falling from the trough into the basin, the chute that feeds it from a spout in the back wall
  - over the spout, the monks' old carved wheel with the Burmecian rain motif (blue drops) cut down across it
  - the monks' sleeping alcoves, round-arched, four in the back wall, three in the east and one in the west, a
    refugee's bedroll on each shelf (the middle east one laid ready for a guest, its blanket folded)
  - the slot window high in the west wall, cloth ribbons under it blown in by the wind; the light through it falls
    on the floor in front of the basin, by the Elder (the slot climbs through the wall along the light, plan SUN)
  - puddles on the floor, each kept in a ring of pebbles

Weak, left for the art pass (the blockout stopped at its three render rounds):
  - the light-only rock over the passage reaches 120 into the hall (x to WEST + 120) and shades the floor at the
    passage's mouth in two dark bands; it should end at WEST
  - the walls over the alcoves' arches are laid slice by slice, not in blocks, so they show thin vertical stripes
  - the window light is a faint patch; the slot reads by its ribbons more than by its light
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

S = B.Stage("rainhall")
R = S.rng
PM = S.room.plan()                       # plans/rainhall.py: the shared shapes
FRONT, BACK, WEST, EAST = PM.FRONT, PM.BACK, PM.WEST, PM.EAST
STUB, WALL_H = PM.STUB_H, PM.WALL_H
PASS, PASS_H = PM.PASS, PM.PASS_H
SHELF, ARCH, DEPTH = PM.ALCOVE
PIECE = {"front": 10, "shrine": 11}
FAR_W = -1900.0                          # how far west the passage (and its rock) is built, off the picture

FLAG = ["#aaa092", "#b4a898", "#a09688", "#ada395", "#9a9084", "#b8ad9c"]
SECTION = ["#4a4440", "#44403c", "#504a44"]           # sawn rock and wall: the cut surfaces
CLOTH = ["#7a5a8a", "#5a7a6a", "#8a6a4a", "#6a7a9a", "#9a8a6a", "#a8584a", "#5a6a8a", "#8a7a5a"]
BLUE = ["#4a7ea8", "#3f6a8a", "#5a8ab0"]


def wall_col():
    return pick(R, PAL["stone"], 1, 0.05)


# --------------------------------------------------------------------------- the ground
def ramp_e(n):
    """The east wall's (and the rock beyond it) sawn height at depth n."""
    t = np.clip((n - PM.RAMP_E[0]) / (PM.RAMP_E[1] - PM.RAMP_E[0]), 0, 1)
    return STUB + (WALL_H - STUB) * t ** 1.3


def in_passage(x, n):
    return (n > PASS[0]) & (n < PASS[1]) & (x < WEST + 40)


def height(d, x, n):
    out = np.where(x > EAST + 40, ramp_e(n), STUB)
    return np.where(in_passage(x, n), 0.0, out)


def colour(d, x, n):
    mortar = hexc("#4c4640")
    sec, sec2 = hexc(SECTION[0]), hexc(SECTION[2])
    mott = (0.5 + 0.5 * np.sin(x / 71.0 + np.cos(n / 97.0) * 2.0))[..., None]
    c = sec * (1 - mott) + sec2 * mott
    fade = np.clip((n - (FRONT - 650)) / 600.0, 0.35, 1.0)[..., None]          # darker toward the camera
    c = c * fade
    floor = ((d < 60) | in_passage(x, n))[..., None]
    return np.where(floor, mortar, c)


S.ground(height=height, colour=colour, step=30.0, extent=(-2400, -3000, 2400, 1600))

# --------------------------------------------------------------------------- flagstones
fl = S.mb()


def flag_rows(x0, x1, n0, n1, keep):
    n = n0
    while n < n1:
        h = R.uniform(170, 250)
        x = x0 - R.uniform(0, 200)
        while x < x1:
            w = R.uniform(200, 380)
            cx, cn = x + w / 2, n + h / 2
            if keep(cx, cn):
                B.box(fl, (cx, cn, -20), (w - 10, h - 10, 22), pick(R, FLAG, 1, 0.05))
            x += w
        n += h


bx0, bn0, bx1, bn1 = PM.BASIN
flag_rows(WEST - 60, EAST + 60, FRONT - 80, BACK + 40,
          lambda x, n: not (bx0 - 20 < x < bx1 + 20 and bn0 - 20 < n < bn1 + 20))
flag_rows(FAR_W, WEST, PASS[0] - 20, PASS[1] + 20, lambda x, n: True)


# --------------------------------------------------------------------------- the sawn stub (front piece 10)
front = S.mb("vc", PIECE["front"])
OUTLINE = [(PM.CHAMFER[1][0], FRONT), (EAST, PM.CHAMFER[1][1])]                   # the right chamfer
STUB_RUN = [(FAR_W, PASS[0]), (WEST, PASS[0]), (WEST, PM.CHAMFER[0][1]), (PM.CHAMFER[0][0], FRONT),
            (PM.CHAMFER[1][0], FRONT), (EAST, PM.CHAMFER[1][1])]                   # passage side -> front -> chamfer


def ring(a, b, thick=90.0, lo=-10.0, hi=STUB, mb=front, col=None, seg=150.0, rag=18.0, off=0.0):
    """Wall courses standing just OUTSIDE the floor edge a->b (the floor runs counter-clockwise, so outside is to the
    right of a->b), ``off`` beyond it: each block's top ragged, the cut through a dressed wall."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    L = float(np.linalg.norm(d))
    u = d / L
    out = np.array([u[1], -u[0]])
    yaw = math.degrees(math.atan2(d[1], d[0]))
    k = max(1, int(round(L / seg)))
    for i in range(k):
        p = a + d * (i + 0.5) / k + out * (off + thick / 2)
        top = hi + R.uniform(-rag, rag)
        B.box(mb, (p[0], p[1], lo), (L / k + 6, thick, top - lo), col if col is not None else wall_col(), yaw_deg=yaw)
        B.box(mb, (p[0], p[1], top), (L / k + 6, thick * 0.7, 6), pick(R, SECTION), yaw_deg=yaw)   # the cut face


for a, b in zip(STUB_RUN[:-1], STUB_RUN[1:]):
    ring(a, b)

# --------------------------------------------------------------------------- the walls, with the monks' alcoves


COURSE, BLOCK = 170.0, 310.0                                     # the masonry: course height, block length
STONES = [pick(R, PAL["stone"], 1, 0.035) for _ in range(97)]


def stone_at(t, k, wall):
    """The colour of the block at position ``t`` along a wall, course ``k`` (joints staggered course to course)."""
    b = int(math.floor((t + (k % 2) * BLOCK / 2) / BLOCK))
    return STONES[(b * 31 + k * 17 + wall * 7) % len(STONES)]


def wall_run(along, fixed, out, a0, a1, thick, top, niches=(), hole=None, step=40.0, mb=None, wall=0):
    """A straight wall, its inner face at ``fixed`` (z for a wall running along x, x for one running along z), ``out``
    (+1/-1) the way into the rock, from ``a0`` to ``a1``, ``thick`` deep, ``top(t)`` high. ``niches``: (centre, half
    width) round-arched sleeping alcoves (the plan's ALCOVE: shelf, arch top, depth). ``hole``: (t0, t1, h0, h1) a slot
    right through, splayed up along the sun so the light can come in. Plain stretches are laid in masonry blocks
    (COURSE x BLOCK, joints staggered); alcoves and the slot are cut slice by slice (``step``)."""
    mb = mb or S.mb()

    def box(t0, t1, d0, d1, h0, h1, c):
        dc = fixed + out * (d0 + d1) / 2
        if along == "x":
            B.box(mb, ((t0 + t1) / 2, dc, h0), (t1 - t0, d1 - d0, h1 - h0), c)
        else:
            B.box(mb, (dc, (t0 + t1) / 2, h0), (d1 - d0, t1 - t0, h1 - h0), c)

    def put(t0, t1, d0, d1, h0, h1, c=None):
        """Wall from t0 to t1 along, d0 to d1 deep, h0 to h1 up: course by course, block by block (or one colour c)."""
        if h1 - h0 < 1 or d1 - d0 < 1:
            return
        if c is not None:
            box(t0, t1, d0, d1, h0, h1, c)
            return
        hh = h0
        while hh < h1 - 0.5:
            k = int(math.floor((max(hh, 0.0) + 0.5) / COURSE))
            top_ = min(h1, (k + 1) * COURSE)
            sh_ = (k % 2) * BLOCK / 2
            edges = [t0] + [b * BLOCK - sh_ for b in range(int(math.floor((t0 + sh_) / BLOCK)) + 1,
                                                          int(math.floor((t1 + sh_) / BLOCK)) + 1)
                            if t0 + 1 < b * BLOCK - sh_ < t1 - 1] + [t1]
            for e0, e1 in zip(edges[:-1], edges[1:]):
                box(e0, e1, d0, d1, hh, top_, stone_at((e0 + e1) / 2, k, wall))
            hh = top_

    span = None                                                                     # a plain stretch, not yet laid
    t = a0
    while t < a1 - 1:
        w = min(step, a1 - t)
        tm = t + w / 2
        h = float(top(tm))
        niche = next(((c, hw) for c, hw in niches if abs(tm - c) < hw), None)
        slot = hole and hole[0] <= tm <= hole[1]
        if not niche and not slot and span and abs(span[2] - h) < 1:
            span[1] = t + w
            t += w
            continue
        if span:
            put(span[0], span[1], 0, thick, -10, span[2])
            span = None
        if niche:
            c, hw = niche
            arch = ARCH - hw + math.sqrt(max(hw * hw - (tm - c) ** 2, 0.0))
            put(t, t + w, 0, DEPTH, -10, SHELF, pick(R, PAL["stone"], 1, 0.03) * 0.92)   # the sleeping shelf
            put(t, t + w, DEPTH, thick, -10, h)                                         # the alcove's back
            put(t, t + w, 0, DEPTH, arch, h)                                            # over the arch
        elif slot:
            h0, h1 = hole[2], hole[3]
            layers = max(4, int(thick / 25))
            for k in range(layers):                                                    # the slot climbs toward
                d0, d1 = thick * k / layers, thick * (k + 1) / layers                  # the sun
                lift = (d0 + d1) / 2 * (-PM.SUN[2]) / PM.SUN[0]
                put(t, t + w, d0, d1, -10, h0 + lift)
                put(t, t + w, d0, d1, h1 + lift, h)
        else:
            span = [t, t + w, h]
        t += w
    if span:
        put(span[0], span[1], 0, thick, -10, span[2])
    # a plinth course along the foot, broken by the alcoves
    cuts = sorted((c - hw - 5, c + hw + 5) for c, hw in niches)
    starts = [a0] + [e for _s, e in cuts]
    ends = [s_ for s_, _e in cuts] + [a1]
    for p0, p1 in zip(starts, ends):
        p0, p1 = max(p0, a0), min(p1, a1)
        if p1 - p0 > 1:
            box(p0, p1, -16, 0, -10, 60, hexc("#857c72"))


full = lambda t: WALL_H  # noqa: E731
wall_run("x", BACK, +1, WEST - 120, EAST + 400, 400.0, full, niches=PM.ALCOVES_BACK, wall=0)      # the back wall
wall_run("z", EAST, +1, PM.CHAMFER[1][1] - 60, BACK, 400.0,
         lambda t: ramp_e(t) + (R.uniform(-15, 15) if ramp_e(t) < WALL_H - 1 else 0.0),
         niches=PM.ALCOVES_EAST, wall=1)                                                          # the east wall
wall_run("z", WEST, -1, PASS[1] + 120, BACK, 300.0, full, niches=PM.ALCOVES_WEST,
         hole=(PM.SLOT[0], PM.SLOT[1], PM.SLOT[2], PM.SLOT[3]), wall=2)                           # the west wall
# the passage's north side: dressed stone up to its (sawn) ceiling, the rock above it seen in section
wall_run("x", PASS[1], +1, FAR_W, WEST, 120.0, lambda t: PASS_H, wall=3)
B.box(S.mb(), ((FAR_W + WEST) / 2, PASS[1] + 60, PASS_H), (WEST - FAR_W, 120, WALL_H - PASS_H), pick(R, SECTION))
B.box(S.mb(), ((FAR_W + WEST) / 2, PASS[1] + 2, PASS_H - 30), (WEST - FAR_W, 12, 40), hexc("#6e665e"))  # the cut line
B.box(S.mb(), (WEST - 20, PASS[1] + 40, -10), (70, 110, PASS_H + 40), hexc("#b8ad9c"))           # the mouth's jamb
for k in range(4):                                                                               # the rain sign on it
    B.blob(S.mb(), (WEST + 20, PASS[1] + 40, 560 + k * 52), (10, 8, 20), pick(R, BLUE), R, lump=0.05)

# --------------------------------------------------------------------------- the rain-shrine (front piece 11)
sh = S.mb("vc", PIECE["shrine"])
wet = S.mb("vc_gloss", PIECE["shrine"])
drip = S.mb("vc_gloss", PIECE["shrine"])
RIM = 70.0
for (x0, n0, x1, n1) in ((bx0, bn0, bx1, bn0 + RIM), (bx0, bn1 - RIM, bx1, bn1),
                         (bx0, bn0 + RIM, bx0 + RIM, bn1 - RIM), (bx1 - RIM, bn0 + RIM, bx1, bn1 - RIM)):
    k = max(1, int((x1 - x0) // 170))
    for i in range(k):                                                    # the rim, block by block
        xa, xb = x0 + (x1 - x0) * i / k, x0 + (x1 - x0) * (i + 1) / k
        B.box(sh, ((xa + xb) / 2, (n0 + n1) / 2, -10), (xb - xa - 4, n1 - n0, 120), pick(R, PAL["stone"], 1, 0.04))
B.box(sh, ((bx0 + bx1) / 2, (bn0 + bn1) / 2, -10), (bx1 - bx0 - 2 * RIM, bn1 - bn0 - 2 * RIM, 30), hexc("#5a5650"))
B.water(wet, [(bx0 + RIM, bn0 + RIM), (bx1 - RIM, bn0 + RIM), (bx1 - RIM, bn1 - RIM), (bx0 + RIM, bn1 - RIM)], 82,
        hexc("#3d6e7e"))
for px, pn in PM.POSTS:                                                   # the trough's posts
    B.box(sh, (px, pn, -10), (110, 110, PM.TROUGH_H + 10), pick(R, PAL["stone"], 1, 0.04))
    B.box(sh, (px, pn, PM.TROUGH_H - 40), (150, 150, 40), hexc("#a69c8e"))
TR = (bx0 - 120, bx1 + 120)                                               # the trough: a timber channel on the posts
B.box(sh, (0, 0, PM.TROUGH_H), (TR[1] - TR[0], 100, 18), pick(R, PAL["wood_dark"]))
for s in (-1, 1):
    B.box(sh, (0, s * 44, PM.TROUGH_H), (TR[1] - TR[0], 12, 80), hexc("#6a4a38"))
for x in (TR[0] + 6, TR[1] - 6):
    B.box(sh, (x, 0, PM.TROUGH_H), (12, 100, 80), pick(R, PAL["wood"]))
# the chute from the spout down to the trough's middle
sx, sn, sh_ = PM.SPOUT
B.tube(sh, [(sx, sn - 100, sh_ + 10), (sx, 30, PM.TROUGH_H + 70)], 24, pick(R, PAL["wood"]), sides=6)
# the line of drips: every few inches along the trough, drops falling into the basin, rings where they land
for x in np.arange(bx0 + RIM + 40, bx1 - RIM - 20, 62):
    xs = x + R.uniform(-8, 8)
    for k in range(4):
        h = R.uniform(120, PM.TROUGH_H - 30)
        B.blob(drip, (xs, R.uniform(-6, 6), h), (6, 6, 26), hexc("#d8eaf2"), R, lump=0.05)
    B.tube(drip, [(xs, 0, PM.TROUGH_H - 10), (xs, 0, PM.TROUGH_H - 60)], 4, hexc("#d8eaf2"), sides=4)
    B.lathe(drip, [(18, 83), (26, 84), (30, 83)], (xs, R.uniform(-20, 20), 0), hexc("#9ab8c4"), segs=10, close_top=False)
# cushions on the south rim, where the old ones sit in the drip
for x in (-330, -170, 140):
    B.box(sh, (x, bn0 + RIM / 2, 110), (110, 70, 24), pick(R, CLOTH), yaw_deg=R.uniform(-8, 8))
for x in (-260, 300):                                                     # cups left on the rim
    B.cylinder(sh, (x, bn1 - RIM / 2, 110), 20, 44, pick(R, ["#b5653f", "#9a8a6a", "#c9b58a"]), segs=8)

# --------------------------------------------------------------------------- the back wall: the spout and the carving
B.box(S.mb(), (sx, sn - 60, sh_ - 70), (120, 120, 90), hexc("#a09688"))             # the spout
B.box(S.mb(), (sx, sn - 125, sh_ - 30), (70, 20, 40), hexc("#6a625a"))              # its lip
cx, cu, cr = PM.CARVING


def wall_disc(mb, c, z_face, r, thick, col, segs=28):
    """A disc standing out of the back wall (facing the camera, -z): centre (x, up), radius r, ``thick`` proud."""
    v = [(c[0], z_face - thick, c[1])]
    for j in range(segs):
        a = 2 * math.pi * j / segs
        v.append((c[0] + r * math.cos(a), z_face - thick, c[1] + r * math.sin(a)))
    for j in range(segs):
        a = 2 * math.pi * j / segs
        v.append((c[0] + r * math.cos(a), z_face, c[1] + r * math.sin(a)))
    tris = [(0, 1 + (j + 1) % segs, 1 + j) for j in range(segs)]
    quads = [(1 + j, 1 + (j + 1) % segs, 1 + segs + (j + 1) % segs, 1 + segs + j) for j in range(segs)]
    mb.add(v, col, tris=tris, quads=quads)


cv = S.mb()
wall_disc(cv, (cx, cu), BACK, cr, 16, hexc("#b4a998"))                              # the monks' wheel, worn
wall_disc(cv, (cx, cu), BACK - 16, cr - 34, 8, hexc("#988e80"))
wall_disc(cv, (cx, cu), BACK - 16, 52, 24, hexc("#b8ad9c"))
for j in range(8):
    a = 2 * math.pi * (j + 0.5) / 8
    B.tube(cv, [(cx + 52 * math.cos(a), BACK - 30, cu + 52 * math.sin(a)),
                (cx + (cr - 40) * math.cos(a), BACK - 30, cu + (cr - 40) * math.sin(a))], 12, hexc("#aca190"), sides=4)
for i, x in enumerate(np.linspace(cx - 190, cx + 190, 6)):                          # the Burmecian rain, cut over it
    for k in range(8):
        u = cu + cr + 60 - k * 82 - (i % 2) * 40
        B.blob(cv, (x, BACK - 44, u), (13, 9, 30), pick(R, BLUE), R, lump=0.05)

# --------------------------------------------------------------------------- bedrolls on the alcoves' shelves


def bedroll(along, fixed, out, c, hw, ready=False):
    """A refugee's bedroll on an alcove's shelf: a pad, the blanket rolled at its head, a bundle at its foot."""
    m = S.mb()
    dmid = fixed + out * DEPTH * 0.5
    L = 2 * hw - 40
    col = pick(R, CLOTH)

    def at(t, d=0.0):
        return (t, dmid + out * d) if along == "x" else (dmid + out * d, t)

    def size(lt, ld, h):
        return (lt, ld, h) if along == "x" else (ld, lt, h)
    p = at(c)
    B.box(m, (p[0], p[1], SHELF), size(L, DEPTH - 70, 26), col)
    head = c - out * (L / 2 - 40) if along == "z" else c + (L / 2 - 40)
    a, b = at(head, -(DEPTH / 2 - 50)), at(head, DEPTH / 2 - 50)
    B.tube(m, [(a[0], a[1], SHELF + 60), (b[0], b[1], SHELF + 60)], 38, col * 0.8, sides=8)
    foot = c - (L / 2 - 50) if along == "x" else c + out * (L / 2 - 50)
    q = at(foot)
    if ready:
        B.box(m, (q[0], q[1], SHELF + 26), size(80, DEPTH - 110, 40), hexc("#e2d4bc"))   # the guest's blanket, folded
    else:
        B.blob(m, (q[0], q[1], SHELF + 70), (55, 50, 45), pick(R, CLOTH + ["#6a5a4a"]), R, lump=0.25)


for c, hw in PM.ALCOVES_BACK:
    bedroll("x", BACK, +1, c, hw)
for i, (c, hw) in enumerate(PM.ALCOVES_EAST):
    bedroll("z", EAST, +1, c, hw, ready=(i == 1))
for c, hw in PM.ALCOVES_WEST:
    bedroll("z", WEST, -1, c, hw)
gc, ghw = PM.ALCOVES_EAST[1]                                              # a lamp left lit in the guest's alcove
gl = (EAST + 60, gc + ghw - 45, SHELF)
B.lathe(S.mb(), [(10, 0), (30, 20), (26, 34)], gl, hexc("#5a4a3a"), segs=8)
B.lathe(S.mb("glow"), [(10, 34), (4, 64)], gl, hexc("#ffb648"), segs=6)
S.point("GuestLamp", (EAST + 20, gc + ghw - 60, SHELF + 140), colour=(1.0, 0.62, 0.3), power=70.0, radius=0.2)

# --------------------------------------------------------------------------- the slot window: wind ribbons under it
z0, z1, sl0, sl1 = PM.SLOT
for z in np.linspace(z0 + 60, z1 - 60, 4):
    pts = [(WEST + 4, z, sl0 - 20)]
    for k in range(1, 6):
        pts.append((WEST + 4 + k * 38, z + R.uniform(-10, 10) + k * 6, sl0 - 20 - k * 22 - k * k * 3))
    B.tube(S.mb(), pts, 9, pick(R, PAL["cloth_red"] + PAL["cloth_blue"] + ["#d8c070", "#e8e4d8"]), sides=3)
B.box(S.mb(), (WEST - 4, (z0 + z1) / 2, sl0 - 30), (24, z1 - z0 + 40, 30), hexc("#857c72"))        # the sill

# --------------------------------------------------------------------------- puddles, kept in rings of pebbles
pw = S.mb("water")
for (px, pn), pr in PM.PUDDLES:
    B.lathe(pw, [(pr, 3), (0.5, 3)], (px, pn, 0), hexc("#46606a"), segs=14, wobble=0.18, seed=int(abs(px) + abs(pn)))
    for a in np.linspace(0, 2 * math.pi, int(pr / 9), endpoint=False):
        rr = pr + 18 + R.uniform(-4, 6)
        B.blob(S.mb(), (px + rr * math.cos(a), pn + rr * math.sin(a), 8), (13, 11, 9), pick(R, PAL["stone"]), R)

# --------------------------------------------------------------------------- the refugees' things along the walls
B.lathe(S.mb(), [(28, 0), (42, 36), (38, 100), (20, 128), (24, 142)], (850, 550, 0), hexc("#9a6a4a"), segs=10)
B.lathe(S.mb(), [(30, 0), (46, 40), (40, 110), (22, 140), (26, 156)], (-830, 555, 0), hexc("#b5653f"), segs=10)
B.blob(S.mb(), (-835, 160, 45), (40, 50, 45), pick(R, CLOTH), R, lump=0.25)              # a bundle by the west alcove

# --------------------------------------------------------------------------- the lamps (oil, in brackets on the piers)
LAMPS = [("x", BACK, -510.0), ("x", BACK, 510.0), ("z", EAST, -575.0), ("z", EAST, -125.0), ("z", WEST, 0.0 - 330.0)]
for along, fixed, t in LAMPS:
    inward = -1 if fixed in (BACK, EAST) else 1
    if along == "x":
        p0, p1 = (t, fixed, 640), (t, fixed + inward * 60, 640)
    else:
        p0, p1 = (fixed, t, 640), (fixed + inward * 60, t, 640)
    B.tube(S.mb(), [p0, p1], 10, hexc("#3a3a40"), sides=5)
    B.lathe(S.mb(), [(10, -30), (34, -6), (30, 0)], p1, hexc("#5a4a3a"), segs=8)
    B.lathe(S.mb("glow"), [(14, 0), (6, 36)], p1, hexc("#ffb648"), segs=6)
    q = (p1[0] + (inward * 40 if along == "z" else 0), p1[1] + (inward * 40 if along == "x" else 0), 700)
    S.point(f"Lamp{int(t)}", q, colour=(1.0, 0.62, 0.3), power=260.0, radius=0.3)

# --------------------------------------------------------------------------- the light shell (seen by the light only)
shell = S.mb("vc", 0, camera=False)
B.box(shell, (350, -900, WALL_H), (4500, 4600, 100), hexc("#3a3430"))                       # the lid over everything
for a, b in zip(STUB_RUN[1:-1], STUB_RUN[2:]):                                               # the sawn walls, whole
    ring(a, b, thick=100, lo=-10, hi=WALL_H, mb=shell, col=hexc("#3a3430"), seg=400.0, rag=0.0, off=100.0)
for a_, c, b_ in zip(STUB_RUN[:-2], STUB_RUN[1:-1], STUB_RUN[2:]):                         # close the corners: a post
    n1 = np.array([c[1] - a_[1], a_[0] - c[0]]) / math.dist(a_, c)                           # out past each, on the
    n2 = np.array([b_[1] - c[1], c[0] - b_[0]]) / math.dist(c, b_)                           # bisector, where the two
    nb = (n1 + n2) / np.linalg.norm(n1 + n2)                                                 # offset runs part
    B.cylinder(shell, (c[0] + nb[0] * 150, c[1] + nb[1] * 150, -10), 115, WALL_H + 10, hexc("#3a3430"), segs=10)
B.box(shell, (0, -2900, 420), (6000, 2000, 40), hexc("#3a3430"))                             # shade the sawn front
B.box(shell, ((FAR_W + WEST) / 2, PASS[0] - 150, -10), (WEST - FAR_W, 100, WALL_H + 10), hexc("#3a3430"))  # passage S
B.box(shell, ((FAR_W + WEST) / 2 + 60, (PASS[0] + PASS[1]) / 2, PASS_H),
      (WEST - FAR_W + 120, PASS[1] - PASS[0], WALL_H - PASS_H), hexc("#3a3430"))             # the rock over the passage
B.box(shell, (EAST + 205, (PM.RAMP_E[0] + PM.RAMP_E[1]) / 2 - 100, -10), (400, PM.RAMP_E[1] - PM.RAMP_E[0] + 400, WALL_H),
      hexc("#3a3430"))                                                                       # the east wall, unsawn

# --------------------------------------------------------------------------- light
S.sun(direction=PM.SUN, energy=3.2, colour=(1.0, 0.86, 0.68), sky="#b7c3cb", sky_strength=0.7)
S.area("Front", (0, -2250, 380), 2600.0, colour=(0.8, 0.84, 0.9), power=220.0, aim=(0, 0, -1))   # the sawn rock, dim
S.area("Fill", (0, -500, 2300), 2200.0, colour=(0.9, 0.92, 1.0), power=2600.0, aim=(0, 0.25, -1))
S.area("Passage", (FAR_W + 60, (PASS[0] + PASS[1]) / 2, 600), 400.0, colour=(1.0, 0.9, 0.78), power=320.0,
       aim=(1, 0, -0.6))
import bpy  # noqa: E402

for ob in bpy.data.objects:
    if ob.type == "LIGHT" and ob.name in ("Fill", "Passage", "Front"):
        ob.visible_camera = False
S.render()

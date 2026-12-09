"""HG_CABIN (31712) -- the Captain's Quarters, blocked out in Blender on the field's exact camera ("int", pitch 27).

    blender -b -P studies/aerie-campaign/blockout/scenes/cabin.py -- [--spp 32] [--res 100]

(run.py does this with the right steps around it). Reads out/cabin/cam.json and out/cabin/plan.npz, and the shapes in
plans/cabin.py (the hull's rolled frame: PM.hull, PM.side_u, PM.side_at).

The *Thistle*'s stern cabin seen CUT-AWAY from the stern, the way the Drill Yard's camera sees the wreck: the stern wall is
sawn down to a low stub and the east wall to the same stub as far as the door (front piece 10); the west wall's sawn
edge climbs at the front corner to full height, and the east wall's at the back corner. Everything sawn away is still
there for the LIGHT (camera-invisible), with a lid over the whole room, so the day comes in only where the cabin lets
it: through the five stern windows, cracked, and the door. The hull is ROLLED 12 degrees west: the walls, the beams, the
bulkhead's planking and the bunk fixed to them lean; the crew's deck is level, and what the crew set up since (the
stove and its pipe, the lamp on its chain, the map table on its wedges, her desk) stands plumb. The sun is the room's
own (as the Rain Hall's is): a morning sun from the south-south-east, high enough that the five windows' light, every
pane's cracks in it, falls on the open deck between the stern and the table, where Hilde and Freya will stand.

What is here:
  - the crew's level deck of hull planks, faded red and bare, laid fore and aft
  - the stern stub: the stern's outer face (faded red strakes, the cream trim stripe slanting into it on the west side)
    sawn level; the east wall's stub, the door's fresh-timber posts sawn off with it, the threshold, the step outside
  - the forward bulkhead (the back wall): panelling leaning with the roll, a dado rail, two sprung planks patched with
    new boards; the paler outline of the Alexandrian crest over the table, its bolt holes and two torn brackets
  - the map table (front piece 11): the Burmecia campaign map pinned to it (the city, three march routes in red, the
    pins), dividers and weights; wedges under its west legs; her chair behind it
  - her bunk against the bulkhead's west half, fixed to the hull and so tilted, the mattress propped level on a folded
    blanket, a shelf over it whose books have all slid to its low end; boots by it, her coat on a peg; a lamp hanging
    plumb over it from the one deck beam (a beam over the table hid the crest's outline)
  - her writing desk at the bulkhead's east end (level, the crew's), the iron-bound box of her orders on it, the log
    open, an inkwell; a lamp on a bracket over it
  - on the west wall the stove on its slate, burning low, the pipe plumb up through the tilted deckhead; the sword rack,
    one sword in it; the sea chest at the front, her helmet on it
  - over the bulkhead the deckhead in section and the poop deck's planks broken off ragged forward; behind the wreck the
    shoulder of the Heights rising in strata; rubble banked against the sunk west side

Weak, left for the art pass (five render rounds: two of them went to finding the ground z-fighting the deck, below):
  - the shoulder behind the wreck fills the top third of the picture and reads as grey curtains, not strata; a darker,
    quieter backdrop (or the yard's hull beyond) would keep the eye in the room
  - the stern windows show only by their light on the deck: their frames are sawn away with the stern, so the picture
    has no window glass itself (the yard's render has the outside of them)
  - the one sword on the rack lies too close to the west wall to read; the helmet on the chest is a plain dome
  - Stage.ground's margin holds the ground at the floor's height under the walk: here it is passed 0, or the ground's
    surface at 0 z-fights the deck's planks (the first renders' faceted, then black, floor)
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

S = B.Stage("cabin")
R = S.rng
PM = S.room.plan()                       # plans/cabin.py: the shared shapes
ZC = PM.ZC
HW, WH, STERN, BULK = PM.HW, PM.WH, PM.STERN, PM.BULK
hull, side_u, side_at = PM.hull, PM.side_u, PM.side_at
PIECE = {"front": 10, "table": 11}

PINK = ["#c98a86", "#bf7d7a", "#d09a92", "#b87670", "#c4837c"]   # Alexandrian red, faded toward pink (the yard's)
BARE = ["#9c8c7a", "#8e7f6e", "#a89884", "#958571"]               # weathered bare planking
TRIM = "#e2d8c2"                                                 # the hull's cream trim stripe
GILT = ["#b89a5a", "#a88c50", "#c4a866"]
RIB = ["#5e4a3c", "#54423a", "#665040"]                          # the ship's frames: dark, oiled
PANEL = ["#b8916c", "#c29a74", "#ad8763", "#bd956f"]             # the cabin's panelling: warm, oiled
PANEL_DARK = ["#8a6448", "#7e5a40"]
SECTION = ["#3e3029", "#46362d"]                                  # sawn timber: the cut faces
IRON = ["#3a3a3e", "#44444a", "#333338"]
PARCH = "#d9c9a2"
CLOTH_RED = ["#9a3a34", "#a8443a"]
STUB = 95.0                              # the saw cut's height above the deck (ragged a little)
EAST_FULL = PM.side_at(1, 0.0)[1]        # hull height where the east side meets the deck
DECK_W = PM.side_at(-1, 0.0)[1]          # ... and the west side


def Wp(x, v, h=0.0):
    """Room coordinates (x, v, up) -> world (x, n, up)."""
    return (float(x), float(v) + ZC, float(h))


def tbox(mb, a, b, w, t, col, up=(0.0, 0.0, 1.0)):
    """A beam of ``w`` x ``t`` section from point a to point b (x, n, up) (the yard's)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ax = b - a
    L = float(np.linalg.norm(ax))
    ax = ax / L
    upv = np.asarray(up, float)
    side = np.cross(ax, upv)
    if np.linalg.norm(side) < 1e-6:
        side = np.cross(ax, np.array([0.0, 1.0, 0.0]))
    side /= np.linalg.norm(side)
    nrm = np.cross(side, ax)
    v = []
    for p in (a, b):
        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            v.append(p + side * sx * w / 2 + nrm * sy * t / 2)
    mb.add(v, col, quads=[(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])


def hslab(mb, u0, u1, v0, v1, w0, w1, col):
    """A box in the hull's rolled frame."""
    v = [hull(u, vv, w) for w in (w0, w1) for (u, vv) in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]
    mb.add(v, col, quads=[(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])


def on_side(mb, sgn, v0, v1, w0, w1, d0, d1, col):
    """A slab on a side wall following its lean, from d0 to d1 out from its inner face (negative: into the room)."""
    pts = [hull(side_u(w, sgn, d), vv, w) for (vv, w, d) in
           ((v0, w0, d0), (v1, w0, d0), (v1, w1, d0), (v0, w1, d0), (v0, w0, d1), (v1, w0, d1), (v1, w1, d1), (v0, w1, d1))]
    mb.add(pts, col, quads=[(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])


def wbox(mb, x0, v0, x1, v1, h0, h1, col, yaw=0.0):
    """A level box in room coordinates."""
    B.box(mb, Wp((x0 + x1) / 2, (v0 + v1) / 2, h0), (x1 - x0, v1 - v0, h1 - h0), col, yaw_deg=yaw)


def prism(mb, outline, origin, u, v, nrm, t0, t1, col, scale=1.0, centre=(0.0, 0.0)):
    """A flat shape (``outline``: (u, v) points round it, star-shaped from ``centre``) given thickness from t0 to t1 along
    ``nrm``, in the plane through ``origin`` spanned by ``u`` and ``v`` (the Spur Gate's)."""
    o, u, v, nrm = (np.asarray(a, float) for a in (origin, u, v, nrm))
    cu, cv = centre
    pts = [(cu + (pu - cu) * scale, cv + (pv - cv) * scale) for pu, pv in outline]
    k = len(pts)
    ring = lambda t: [o + u * pu + v * pv + nrm * t for pu, pv in pts]  # noqa: E731
    verts = ring(t0) + ring(t1) + [o + u * cu + v * cv + nrm * t0, o + u * cu + v * cv + nrm * t1]
    tris = [(i, 2 * k, (i + 1) % k) for i in range(k)] + [(k + (i + 1) % k, 2 * k + 1, k + i) for i in range(k)]
    quads = [(i, (i + 1) % k, k + (i + 1) % k, k + i) for i in range(k)]
    mb.add(verts, col, tris=tris, quads=quads)


def up_at(x, v, w):
    """World height of the hull's level-w surface (the deckhead, a beam's underside) over world x."""
    rl = math.radians(PM.ROLL)
    return hull((x - PM.XC + w * math.sin(rl)) / math.cos(rl), v, w)[2]


def rag(t, amp=18.0, seed=0.0):
    """A ragged saw line: a deterministic wobble along t."""
    return amp * (np.sin(t / 37.0 + seed) * 0.6 + np.sin(t / 13.0 + 2.1 * seed) * 0.4)


# --------------------------------------------------------------------------- the ground: the yard's earth, the shoulder
FOOT = (-1000.0, 930.0, STERN - 90.0, BULK + 120.0)   # the wreck's footprint (x0, x1, v0, v1): held at the deck's height


def height(d, x, n):
    v = n - ZC
    wob = np.sin(x / 140.0 + np.cos(n / 95.0)) * np.cos(x / 61.0 - n / 77.0)
    out = -50.0 + 14.0 * wob
    # the shoulder of the Heights behind the wreck, in strata, higher to the west; and the rubble banked on its sunk side
    s = np.clip((v - (BULK + 380.0) - 0.45 * np.clip(x + 600.0, None, 0) + 90.0 * wob) / 1500.0, 0, 1)
    k = np.minimum(np.floor(s * 5), 4)
    f = np.clip((s * 5 - k) / 0.3, 0, 1)
    strata = (k + f * f * (3 - 2 * f)) / 5
    west = np.clip((-x - 1200.0) / 900.0, 0, 1)
    out = out + strata * (2300.0 + 900.0 * np.clip(-x / 2000.0, 0, 1)) + 60.0 * wob * (s > 0) + west * 700.0
    bank = np.clip(1.0 - np.abs(x + 1080.0) / 260.0, 0, 1) * (np.abs(v) < BULK + 100) * 260.0
    out = out + bank
    inside = (x > FOOT[0]) & (x < FOOT[1]) & (v > FOOT[2]) & (v < FOOT[3])
    return np.where(inside, -40.0, out)


def colour(d, x, n):
    v = n - ZC
    z = height(d, x, n)
    mott = (0.5 + 0.5 * np.sin(x / 83.0 + np.cos(n / 117.0) * 2.0))[..., None]
    earth = hexc("#575049") * (1 - mott) + hexc("#615952") * mott
    band = (0.5 + 0.5 * np.sin(z / 70.0 + np.sin(x / 400.0) * 1.2))[..., None]
    rock = hexc("#332f2c") * (1 - band) + hexc("#2a2724") * band
    rocky = ((z > 60.0) | (x < -1150.0))[..., None]
    c = np.where(rocky, rock, earth)
    if z.ndim == 2:                                  # darker down every face (the yard's): below its highest neighbour
        zp = np.pad(z, 1, mode="edge")
        nb = np.maximum.reduce([zp[:-2, 1:-1], zp[2:, 1:-1], zp[1:-1, :-2], zp[1:-1, 2:]])
        below = np.clip((nb - z - 30.0) / 150.0, 0, 1)[..., None]
        c = c * (1 - 0.45 * below) + hexc("#2e2a27") * 0.45 * below
    inside = ((x > FOOT[0]) & (x < FOOT[1]) & (v > FOOT[2]) & (v < FOOT[3]))[..., None]
    return np.where(inside, hexc("#241c18"), c)


S.ground(height=height, colour=colour, step=30.0, extent=(-3600, ZC - 1500, 3600, ZC + 4600), margin=0.0)
# (margin 0: the ground is NOT held at the floor's height under the walk; the deck of planks is the floor here, and
# a ground at 0 would z-fight its tops)
for k in range(14):                                                     # rubble against the sunk west side
    vv = STERN - 60 + k * 95.0 + R.uniform(-30, 30)
    B.rock(S.mb(), (R.uniform(-1150, -1010), vv + ZC, R.uniform(-30, 120)),
           (R.uniform(150, 260), R.uniform(120, 200), R.uniform(160, 260)), pick(R, PAL["rock"]), R)
for (x, v) in ((-500.0, -800.0), (200.0, -880.0), (650.0, -760.0), (1100.0, -300.0)):       # stones in the yard
    B.rock(S.mb(), (x, v + ZC, -50.0), (R.uniform(50, 90), R.uniform(40, 70), R.uniform(30, 50)), pick(R, PAL["rock"]), R)

# --------------------------------------------------------------------------- the crew's deck: hull planks, fore and aft
deck = S.mb()
x = PM.WEST_FOOT - 30.0
while x < PM.EAST_FOOT + 20:
    w = R.uniform(95, 130)
    v = STERN - 20 - R.uniform(0, 400)
    while v < BULK + 10:
        ln = R.uniform(500, 1100)
        a, b = max(v, STERN - 20), min(v + ln, BULK + 10)
        if b - a > 40:
            col = pick(R, PINK, jitter=0.05) * 0.9 if R.uniform() < 0.35 else pick(R, BARE + ["#b49a7c"], jitter=0.06)
            wbox(deck, x + 3, a + 3, x + w - 3, b - 3, -24, 0, col)
        v += ln
    x += w
for (x, v) in ((-380.0, -380.0), (420.0, -120.0), (-120.0, 470.0)):                  # a few seams of pitch, nails
    wbox(deck, x - 40, v - 3, x + 40, v + 3, 0, 1, hexc("#2c2420"))
# the doorway's threshold and the step outside: a landing of planks on blocks, a step down to the yard
DV, DH = PM.DOOR_V, PM.DOOR_HALF
wbox(deck, PM.EAST_FOOT - 30, DV - DH, PM.EAST_FOOT + 80, DV + DH, -30, 8, hexc("#c9a585"))
for k, v0 in enumerate(np.arange(DV - DH - 30, DV + DH + 30, 120.0)):
    wbox(deck, PM.EAST_FOOT + 80, v0 + 3, PM.EAST_FOOT + 300, v0 + 117, -26, 0, pick(R, PAL["wood_pale"], jitter=0.05))
wbox(deck, PM.EAST_FOOT + 300, DV - DH - 30, PM.EAST_FOOT + 420, DV + DH + 30, -50, -24, pick(R, PAL["wood_pale"]))

# --------------------------------------------------------------------------- the hull's sides
STRAKE = WH / 10.0                       # the strakes' width up the hull (the yard's 10)


def strake_col(k, sgn):
    return hexc("#d7c9ae") if k == 6 else pick(R, PANEL, jitter=0.04) * (0.96 if (k + (sgn > 0)) % 2 else 1.03)


def cut_west(v):
    """The west wall's sawn top (world height): the stub at the stern, climbing to full by 350 in."""
    t = np.clip((v - STERN) / 350.0, 0, 1)
    return STUB + rag(v, 12, 1.0) + (PM.DECKHEAD_W + 200 - STUB) * t ** 1.4


def cut_east(v):
    """The east wall's sawn top: the stub as far as EAST_CUT[0], full height from EAST_CUT[1]."""
    t = np.clip((v - PM.EAST_CUT[0]) / (PM.EAST_CUT[1] - PM.EAST_CUT[0]), 0, 1)
    return STUB + rag(v, 12, 2.0) + (PM.DECKHEAD_E + 200 - STUB) * t ** 1.3


def in_door(v):
    return DV - DH - 18 < v < DV + DH + 18


def side_wall(sgn, cut, step=40.0):
    """One side: its panelling strake by strake up from the deck to the saw cut (or the deckhead), the cut's section, and
    the frames standing proud of it every few feet. The east side leaves the doorway open."""
    w_deck = side_at(sgn, -10.0)[1]

    def mb_at(v):
        return S.mb("vc", PIECE["front"] if (sgn > 0 and v < PM.EAST_CUT[0]) else 0)
    for v in np.arange(STERN - 70, BULK, step):
        vm = v + step / 2
        if sgn > 0 and in_door(vm):
            continue
        mb = mb_at(vm)
        h_top = min(float(cut(vm)), 5000.0)
        w_top = min(side_at(sgn, h_top)[1], WH)
        sawn = w_top < WH - 1
        for k in range(10):
            a, b = max(k * STRAKE, w_deck), min((k + 1) * STRAKE, w_top)
            if b - a < 1:
                continue
            col = strake_col(k, sgn)
            mb.add([hull(side_u(a, sgn), v, a), hull(side_u(a, sgn), v + step, a), hull(side_u(b, sgn), v + step, b),
                    hull(side_u(b, sgn), v, b)], col, quads=[(0, 1, 2, 3)])
        if sawn:                                       # the cut: the wall's thickness seen from above
            on_side(mb, sgn, v, v + step, w_top - 4, w_top, 0, 80, pick(R, SECTION))
            on_side(mb, sgn, v, v + step, w_top - 60, w_top - 4, 50, 80, pick(R, PINK, jitter=0.05))
    # the frames, proud of the panelling, and a dado rail
    for v in np.arange(STERN + 120, BULK - 60, 240.0):
        if sgn > 0 and in_door(v + 15):
            continue
        w_top = min(side_at(sgn, float(cut(v + 15)))[1], WH)
        on_side(mb_at(v + 15), sgn, v, v + 36, w_deck, w_top - 2, -16, 0, pick(R, RIB))
    for v in np.arange(STERN - 70, BULK, step):
        vm = v + step / 2
        if sgn > 0 and in_door(vm):
            continue
        w_top = min(side_at(sgn, float(cut(vm)))[1], WH)
        if w_top > 560:
            on_side(mb_at(vm), sgn, v, v + step, 500, 540, -12, 0, pick(R, PANEL_DARK))


side_wall(-1, cut_west)
side_wall(1, cut_east)
# the door's posts: fresh timber (the crew cut this door), sawn off with the wall, a little proud of the stub. The south
# post stands in front of anyone in the doorway (front piece 10); the north one behind them (the plate: in piece 10 it
# was drawn over the walker in the doorway, the first in-game walk's frame of spot 5)
for s_ in (-1, 1):
    door = S.mb("vc", PIECE["front"] if s_ < 0 else 0)
    v0 = DV + s_ * (DH + 18)
    w_top = side_at(1, STUB + 90.0 + 40 * s_)[1]
    on_side(door, 1, v0 - 18, v0 + 18, EAST_FULL - 20, w_top, -12, 90, pick(R, ["#d8b48c", "#cfa982"]))
    on_side(door, 1, v0 - 18, v0 + 18, w_top - 4, w_top, -12, 90, pick(R, SECTION))

# --------------------------------------------------------------------------- the stern stub (front piece 10)
front = S.mb("vc", PIECE["front"])
OUTER = STERN - 70.0                     # the stern's outer face
for u in np.arange(-HW - 60, HW + 60, 35.0):
    um = u + 17.5
    cut = STUB + rag(um, 16, 0.4)
    w_lo = PM.hull_w_at(um, -90.0)
    w_cut = PM.hull_w_at(um, cut)
    for k in range(10):
        a, b = max(k * STRAKE, w_lo), min((k + 1) * STRAKE, w_cut)
        if b - a < 1:
            continue
        col = hexc(TRIM) if k == 3 else (pick(R, PINK, jitter=0.04) if (k * 7 + int(um // 140)) % 5 else pick(R, BARE))
        front.add([hull(u, OUTER, a), hull(u + 35, OUTER, a), hull(u + 35, OUTER, b), hull(u, OUTER, b)], col,
                  quads=[(0, 1, 2, 3)])
    # the trim under the sills (the yard's, at 255-285 up the stern), where the cut reaches it
    a, b = max(255 * PM.K, w_lo), min(285 * PM.K, w_cut)
    if b - a > 1:
        front.add([hull(u, OUTER - 3, a), hull(u + 35, OUTER - 3, a), hull(u + 35, OUTER - 3, b), hull(u, OUTER - 3, b)],
                  hexc(TRIM), quads=[(0, 1, 2, 3)])
    hslab(front, u, u + 35, OUTER, STERN, w_cut - 4, w_cut, pick(R, SECTION))            # the saw cut
    hslab(front, u, u + 35, STERN - 20, STERN, PM.hull_w_at(um, 0.0), w_cut - 4, pick(R, PANEL))   # the inner lining
# the stern's corner posts, sawn off a little higher than the stub
for s_ in (-1, 1):
    u0 = s_ * HW - (40 if s_ > 0 else 0)
    um = u0 + 20
    hslab(front, u0, u0 + 40, OUTER - 10, STERN + 30, PM.hull_w_at(um, -90.0), PM.hull_w_at(um, STUB + 60), pick(R, RIB))

# --------------------------------------------------------------------------- the forward bulkhead (the back wall)
bh = S.mb()
for k in range(12):
    a, b = k * WH / 12, (k + 1) * WH / 12
    col = pick(R, PANEL, jitter=0.04) * (0.95 if k % 2 else 1.03)
    bh.add([hull(side_u(a, -1), BULK, a), hull(side_u(a, 1), BULK, a), hull(side_u(b, 1), BULK, b),
            hull(side_u(b, -1), BULK, b)], col, quads=[(0, 1, 2, 3)])
for u in np.arange(-HW + 150, HW - 100, 260.0):                       # its posts, upright in the hull's frame
    hslab(bh, u, u + 34, BULK - 14, BULK, 0, WH - 10, pick(R, RIB))
hslab(bh, -HW - 50, HW + 50, BULK - 16, BULK, 500, 540, pick(R, PANEL_DARK))   # the dado rail
hslab(bh, -HW - 50, HW + 50, BULK - 40, BULK, WH - 70, WH, pick(R, RIB))       # the beam along its head
# two planks sprung in the crash, patched with new boards nailed on level (the crew's work)
for (x0, h0, ww) in ((180.0, 470.0, 260.0), (-560.0, 700.0, 220.0)):
    wbox(bh, x0, BULK - 10, x0 + ww, BULK - 2, h0, h0 + 50, hexc("#dcc09a"))
    for xx in (x0 + 12, x0 + ww - 12):
        wbox(bh, xx - 4, BULK - 13, xx + 4, BULK - 10, h0 + 21, h0 + 29, hexc("#2a2a2e"))
# the crest's outline: paler, unfaded wood where it hung, its bolt holes, two torn brackets (it leans at the Spur Gate)
SHIELD = [(0, 0), (130, 60), (205, 170), (220, 300), (220, 470), (150, 470), (110, 545), (60, 485), (0, 570), (-60, 485),
          (-110, 545), (-150, 470), (-220, 470), (-220, 300), (-205, 170), (-130, 60)]
cu_ = np.array([math.cos(math.radians(PM.ROLL)), 0.0, math.sin(math.radians(PM.ROLL))])   # across the hull, rolled
cv_ = np.array([-math.sin(math.radians(PM.ROLL)), 0.0, math.cos(math.radians(PM.ROLL))])  # up the hull, rolled
cu_ = np.array([cu_[0], 0.0, cu_[2]])
cn_ = np.array([0.0, -1.0, 0.0])
CRS = 0.82
cx, cup = PM.CREST
corg = np.array([cx, BULK + ZC, cup]) - cv_ * 285 * CRS
prism(bh, SHIELD, corg, cu_, cv_, cn_, 0, 2.0, hexc("#d4ae86"), scale=CRS, centre=(0, 0))
prism(bh, SHIELD, corg, cu_, cv_, cn_, 2.0, 3.0, hexc("#c7a07a"), scale=CRS * 0.93, centre=(0, 285))
for (uu, vv) in ((-150, 150), (150, 150), (-150, 380), (150, 380), (0, 470), (-90, 470), (90, 470)):
    p = corg + cu_ * uu * CRS + cv_ * vv * CRS + cn_ * 3
    B.box(bh, (p[0], p[1], p[2] - 8), (16, 4, 16), hexc("#2c2622"))
for uu in (-80, 80):
    p = corg + cu_ * uu * CRS + cv_ * 520 * CRS
    tbox(bh, p, p + cn_ * 70 + cv_ * 20, 30, 10, pick(R, PAL["metal"]), up=tuple(cv_))
    tbox(bh, p + cn_ * 70 + cv_ * 20, p + cn_ * 80 - cv_ * 20 + cu_ * 14, 30, 10, pick(R, PAL["metal"]), up=tuple(cv_))

# --------------------------------------------------------------------------- over the bulkhead: the deckhead in section,
# the poop deck's planks broken off ragged forward, the stovepipe through it
top = S.mb()
for u in np.arange(-HW - 80, HW + 60, 64.0):
    ext = R.uniform(30, 230)
    hslab(top, u + 2, u + 62, BULK - 60, BULK + ext, WH + 30, WH + 54, pick(R, BARE + ["#b49a7c"]))
hslab(top, -HW - 80, HW + 60, BULK - 60, BULK + 20, WH, WH + 30, pick(R, SECTION))
for u in (-HW + 40, HW - 60):                                       # the side planks' broken ends
    for k in range(5):
        hslab(top, u, u + 30, BULK, BULK + R.uniform(40, 200), WH - k * 150 - 120, WH - k * 150, pick(R, PINK + BARE))

# --------------------------------------------------------------------------- deck beams under the deckhead (plain: high
# over everyone), the lamp's beam over the table; their east ends sawn with the cut-away
beams = S.mb()
for vb, u_end in ((430.0, HW),):
    u1 = min(u_end, side_u(WH - 60, 1))
    hslab(beams, side_u(WH - 60, -1, 30), u1, vb - 30, vb + 30, WH - 70, WH, pick(R, RIB))
    if u_end < HW:
        hslab(beams, u1 - 4, u1, vb - 30, vb + 30, WH - 70, WH, pick(R, SECTION))

# --------------------------------------------------------------------------- the map table (front piece 11)
tb = S.mb("vc", PIECE["table"])
X0, V0, X1, V1 = PM.TABLE
TH = PM.TABLE_H
wbox(tb, X0, V0, X1, V1, TH - 34, TH, hexc("#7a5238"))
wbox(tb, X0 + 30, V0 + 30, X1 - 30, V1 - 30, TH - 110, TH - 34, hexc("#6a4632"))          # the apron
for (lx, lv) in ((X0 + 45, V0 + 45), (X1 - 45, V0 + 45), (X0 + 45, V1 - 45), (X1 - 45, V1 - 45)):
    wedge = 14.0 if lx < 0 else 0.0                                   # the deck is not quite level: wedges on the west
    B.lathe(tb, [(34, wedge), (26, wedge + 40), (22, TH - 120), (30, TH - 40)], Wp(lx, lv), hexc("#6a4632"), segs=8)
    if wedge:
        tb.add([Wp(lx - 50, lv - 30, 0), Wp(lx + 50, lv - 30, 0), Wp(lx + 50, lv + 30, 0), Wp(lx - 50, lv + 30, 0),
                Wp(lx - 50, lv - 30, 4), Wp(lx + 50, lv - 30, wedge + 2), Wp(lx + 50, lv + 30, wedge + 2),
                Wp(lx - 50, lv + 30, 4)], hexc("#d8b48c"),
               quads=[(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
# the Burmecia campaign map, pinned at its corners
MX0, MV0, MX1, MV1 = X0 + 30, V0 + 35, X1 - 140, V1 - 25
wbox(tb, MX0, MV0, MX1, MV1, TH, TH + 3, hexc(PARCH))
ink = hexc("#4a3a30")
cxm, cvm = MX0 + (MX1 - MX0) * 0.32, MV0 + (MV1 - MV0) * 0.66                       # the city, drawn in the north-west
for k in range(14):
    a = 2 * math.pi * k / 14
    wbox(tb, cxm + 70 * math.cos(a) - 9, cvm + 55 * math.sin(a) - 9, cxm + 70 * math.cos(a) + 9,
         cvm + 55 * math.sin(a) + 9, TH + 3, TH + 5, ink)
for (dx, dv, ww, hh) in ((-20, -10, 30, 22), (14, 8, 22, 30), (-6, 20, 18, 18), (24, -20, 16, 16)):
    wbox(tb, cxm + dx, cvm + dv, cxm + dx + ww, cvm + dv + hh, TH + 3, TH + 6, ink)
red = hexc("#a83a32")
for s0, wig in ((0.15, 30.0), (0.5, -25.0), (0.85, 18.0)):                           # the march routes, in red
    p0 = np.array([MX0 + (MX1 - MX0) * (0.55 + 0.4 * s0), MV0 + 10.0])
    pts = []
    for t in np.linspace(0, 1, 7):
        p = p0 + (np.array([cxm, cvm]) - p0) * t * 0.82 + np.array([wig * math.sin(t * math.pi), 0])
        pts.append(Wp(p[0], p[1], TH + 5))
    B.tube(tb, pts, 5, red, sides=4)
    q = pts[-1]
    B.cone(tb, (q[0], q[1], TH + 3), 14, 6, red, segs=3)
for k in range(13):                                                                    # the pins
    px = R.uniform(MX0 + 30, MX1 - 30)
    pv = R.uniform(MV0 + 20, MV1 - 20)
    B.tube(tb, [Wp(px, pv, TH + 3), Wp(px, pv, TH + 30)], 2.5, hexc("#9a9aa0"), sides=4)
    B.blob(tb, Wp(px, pv, TH + 32), (8, 8, 8), pick(R, ["#a83a32", "#3f6a8a", "#2c2c30", "#c9a24a"]), R, lump=0.0)
for (px, pv) in ((MX0, MV0), (MX1, MV0), (MX0, MV1), (MX1, MV1)):                     # weights on its corners
    wbox(tb, px - 18, pv - 18, px + 18, pv + 18, TH + 3, TH + 26, pick(R, IRON))
B.tube(tb, [Wp(MX1 - 90, MV0 + 60, TH + 6), Wp(MX1 - 40, MV0 + 140, TH + 30), Wp(MX1 - 10, MV0 + 70, TH + 6)], 4,
       hexc("#c9a24a"), sides=4)                                                       # dividers
B.cylinder(tb, Wp(X1 - 70, V1 - 60, TH), 22, 40, hexc("#2c2c30"), segs=8)              # an inkwell
# her chair behind the table, facing the stern windows
ch = S.mb("vc", PIECE["table"])
CX, CV = -50.0, V1 + 80.0
wbox(ch, CX - 110, CV - 90, CX + 110, CV + 90, 230, 262, hexc("#6a4632"))
for (lx, lv) in ((CX - 90, CV - 70), (CX + 90, CV - 70), (CX - 90, CV + 70), (CX + 90, CV + 70)):
    wbox(ch, lx - 14, lv - 14, lx + 14, lv + 14, 0, 230, hexc("#5a3a2c"))
wbox(ch, CX - 110, CV + 70, CX + 110, CV + 90, 262, 470, hexc("#6a4632"))
wbox(ch, CX - 80, CV + 64, CX + 80, CV + 70, 300, 450, pick(R, CLOTH_RED))
# the lamp, hanging plumb from the beam over her bunk (the beam leans; the chain does not)
lx, lv = -540.0, 430.0
beam_h = up_at(lx, lv, WH - 70)
lamp = S.mb()
B.tube(lamp, [Wp(lx, lv, beam_h), Wp(lx, lv, 760)], 5, hexc("#2c2c30"), sides=4)
B.lathe(lamp, [(8, 760), (46, 735), (52, 722)], Wp(lx, lv), hexc("#3a3a40"), segs=8)
B.lathe(lamp, [(46, 600), (50, 612), (34, 620)], Wp(lx, lv), hexc("#3a3a40"), segs=8)
B.lathe(S.mb("glow"), [(34, 620), (44, 660), (42, 720)], Wp(lx, lv), hexc("#ffc060"), segs=8)
S.point("BunkLamp", Wp(lx, lv - 60, 640), colour=(1.0, 0.66, 0.34), power=260.0, radius=0.25)

# --------------------------------------------------------------------------- her bunk, fixed to the hull (tilted)
bk = S.mb()
BX0, BV0, BX1, BV1 = PM.BUNK
u_e = (BX1 - PM.XC) / math.cos(math.radians(PM.ROLL))                # its east end, across the hull
u_w = side_u(300, -1)
w_base = PM.hull_w_at(u_e, -10.0)                                     # its east foot stands on the deck
hslab(bk, u_w, u_e, BV0, BV0 + 30, w_base, w_base + 400, pick(R, PANEL_DARK))          # the lee board
hslab(bk, u_e - 30, u_e, BV0, BULK, w_base, w_base + 520, pick(R, PANEL_DARK))         # the foot board
hslab(bk, u_w, u_e, BV0 + 30, BULK, w_base + 230, w_base + 250, hexc("#6a4632"))       # the bed board
# the mattress, propped LEVEL on a folded blanket at the low (west) end
p_e = np.array(hull(u_e - 40, BV0 + 120, w_base + 250))
mat_h = p_e[2]
west_x = hull(u_w, BV0, w_base + 250)[0]
wbox(bk, west_x + 20, BV0 + 40, p_e[0], BULK - 20, mat_h, mat_h + 70, hexc("#cfc2a6"))
low_h = hull(u_w + 120, BV0, w_base + 250)[2]
wbox(bk, west_x + 30, BV0 + 50, west_x + 300, BULK - 30, low_h, mat_h, pick(R, CLOTH_RED))   # the folded blanket
wbox(bk, p_e[0] - 190, BV0 + 50, p_e[0] - 20, BULK - 30, mat_h + 70, mat_h + 110, pick(R, CLOTH_RED))  # blanket, squared
B.blob(bk, Wp(west_x + 140, BV0 + 120 - ZC + ZC, mat_h + 100), (80, 60, 35), hexc("#e2d8c8"), R, lump=0.08)
# the shelf over it (fixed, tilted): every book has slid to its low end
sh_w = w_base + 820
hslab(bk, u_w, u_e, BULK - 110, BULK, sh_w, sh_w + 20, hexc("#6a4632"))
bx = 0.0
for k in range(9):
    th_ = R.uniform(28, 46)
    hgt = R.uniform(120, 170)
    hslab(bk, u_w + 10 + bx, u_w + 10 + bx + th_, BULK - 100, BULK - 10, sh_w + 20, sh_w + 20 + hgt,
          pick(R, ["#7a3a32", "#3f5a6a", "#5a4a32", "#6a5a3a", "#2c3a2c"]))
    bx += th_ + 2
# boots under the bunk's foot, her coat on a peg at its end
for k in range(2):
    wbox(S.mb(), BX1 + 30 + k * 70, BV0 - 120, BX1 + 85 + k * 70, BV0 - 20, 0, 160, hexc("#3a2c24"))
peg = np.array(hull(u_e + 60, BULK - 10, w_base + 760))
B.tube(S.mb(), [tuple(peg), tuple(peg + (0, -60, 0))], 8, hexc("#3a2c24"), sides=4)
S.mb().add([peg + (-70, -40, -10), peg + (70, -40, -10), peg + (110, -30, -620), peg + (-110, -30, -620)],
           pick(R, CLOTH_RED), quads=[(0, 1, 2, 3)])                                     # her coat, hung plumb

# --------------------------------------------------------------------------- her writing desk (level: the crew's)
dk = S.mb()
DX0, DV0, DX1, DV1 = PM.DESK
DH_ = 300.0
wbox(dk, DX0, DV0, DX1, DV1, DH_ - 30, DH_, hexc("#7a5238"))
wbox(dk, DX0 + 10, DV0 + 20, DX0 + 120, DV1, 0, DH_ - 30, hexc("#6a4632"))          # a pedestal of drawers
for k in range(3):
    wbox(dk, DX0 + 12, DV0 + 16, DX0 + 118, DV0 + 20, 20 + k * 85, 90 + k * 85, hexc("#8a6448"))
wbox(dk, DX1 - 40, DV0 + 20, DX1 - 10, DV1, 0, DH_ - 30, hexc("#6a4632"))
wbox(dk, DX0 + 150, DV0 - 60, DX0 + 270, DV0 + 60, 200, 230, hexc("#6a4632"))       # the stool
for (lx, lv) in ((DX0 + 160, DV0 - 50), (DX0 + 260, DV0 - 50), (DX0 + 160, DV0 + 50), (DX0 + 260, DV0 + 50)):
    wbox(dk, lx - 8, lv - 8, lx + 8, lv + 8, 0, 200, hexc("#5a3a2c"))
# the box of her orders: iron-bound, its seal broken, shut
OB = (DX0 + 150, DV0 + 40, DX0 + 330, DV0 + 150)
wbox(dk, OB[0], OB[1], OB[2], OB[3], DH_, DH_ + 100, hexc("#4c3228"))
for xx in (OB[0] + 25, OB[2] - 25):
    wbox(dk, xx - 7, OB[1] - 3, xx + 7, OB[3] + 3, DH_, DH_ + 104, pick(R, IRON))
wbox(dk, (OB[0] + OB[2]) / 2 - 14, OB[1] - 6, (OB[0] + OB[2]) / 2 + 14, OB[1], DH_ + 50, DH_ + 85, hexc("#c9a24a"))
B.blob(dk, Wp((OB[0] + OB[2]) / 2 + 40, (OB[1] + OB[3]) / 2, DH_ + 102), (20, 20, 5), hexc("#a8302a"), R, lump=0.3)
wbox(dk, DX0 + 360, DV0 + 30, DX0 + 540, DV0 + 140, DH_, DH_ + 14, hexc("#e2d8c2"), yaw=-6)   # the log, open
wbox(dk, DX0 + 448, DV0 + 30, DX0 + 452, DV0 + 140, DH_ + 14, DH_ + 16, hexc("#6a5a4a"), yaw=-6)
B.cylinder(dk, Wp(DX1 - 60, DV1 - 50, DH_), 18, 34, hexc("#2c2c30"), segs=8)          # inkwell
B.tube(dk, [Wp(DX1 - 60, DV1 - 50, DH_ + 34), Wp(DX1 - 100, DV1 - 80, DH_ + 120)], 3, hexc("#e8e4d8"), sides=3)
# a rack of rolled charts over it, and a lamp on a bracket (a ship's gimballed lamp: it hangs true)
for k in range(5):
    B.tube(dk, [Wp(DX0 + 60 + k * 50, BULK - 30, 760), Wp(DX0 + 60 + k * 50, BULK - 140, 760)], 20,
           pick(R, [PARCH, "#cbb890", "#e0d2ae"]), sides=6)
wbox(dk, DX0 + 30, BULK - 160, DX0 + 330, BULK - 20, 720, 735, hexc("#6a4632"))
bl = (DX1 - 80, BULK - 20, 640)
B.tube(dk, [Wp(*bl), Wp(bl[0], bl[1] - 110, bl[2]), Wp(bl[0], bl[1] - 110, bl[2] - 40)], 7, pick(R, IRON), sides=4)
B.lathe(dk, [(26, -40), (30, -56)], Wp(bl[0], bl[1] - 110, bl[2]), pick(R, IRON), segs=8)
B.lathe(S.mb("glow"), [(18, -150), (24, -110), (20, -60)], Wp(bl[0], bl[1] - 110, bl[2]), hexc("#ffc060"), segs=8)
B.lathe(dk, [(26, -160), (28, -150)], Wp(bl[0], bl[1] - 110, bl[2]), pick(R, IRON), segs=8)
S.point("DeskLamp", Wp(bl[0], bl[1] - 140, bl[2] - 120), colour=(1.0, 0.64, 0.32), power=110.0, radius=0.2)

# --------------------------------------------------------------------------- the stove (west wall), its pipe plumb
sv = S.mb()
SX0, SV0, SX1, SV1 = PM.STOVE
scx, scv = (SX0 + SX1) / 2 + 20, (SV0 + SV1) / 2
wbox(sv, SX0 + 10, SV0, SX1 + 20, SV1, 0, 22, hexc("#4a4c52"))                       # the slate
wbox(sv, scx - 90, scv - 110, scx + 90, scv + 110, 22, 60, pick(R, IRON))             # the plinth
wbox(sv, scx - 80, scv - 100, scx + 80, scv + 100, 60, 400, pick(R, IRON))            # the firebox
wbox(sv, scx - 95, scv - 115, scx + 95, scv + 115, 400, 425, hexc("#2c2c30"))         # the top plate
wbox(sv, scx + 78, scv - 50, scx + 84, scv + 50, 110, 220, hexc("#2c2c30"))           # the door, its grate glowing
wbox(S.mb("glow_soft"), scx + 84, scv - 40, scx + 86, scv + 40, 120, 150, hexc("#ff7a30"))
wbox(S.mb("glow_soft"), scx + 84, scv - 40, scx + 86, scv + 40, 165, 175, hexc("#ff7a30"))
B.cylinder(sv, Wp(scx + 20, scv + 40, 425), 34, 70, hexc("#5a5a5e"), segs=8)          # a kettle
B.tube(sv, [Wp(scx + 50, scv + 40, 460), Wp(scx + 80, scv + 40, 480)], 6, hexc("#5a5a5e"), sides=4)
px_, pv_ = scx - 50, scv - 30
dh = up_at(px_, pv_, WH)
B.tube(sv, [Wp(px_, pv_, 425), Wp(px_, pv_, dh + 330)], 26, hexc("#3a3a40"), sides=8)
B.box(sv, Wp(px_, pv_, dh + 330), (80, 80, 18), hexc("#3a3a40"))
B.cylinder(sv, Wp(px_, pv_, dh - 40), 48, 60, hexc("#5a5a5e"), segs=10)               # the collar at the deckhead
B.cylinder(sv, Wp(scx + 150, scv + 130, 0), 50, 130, hexc("#3a3a40"), segs=8)        # the coal scuttle
B.blob(sv, Wp(scx + 150, scv + 130, 130), (40, 40, 18), hexc("#1c1c1e"), R, lump=0.4)
S.point("Stove", Wp(scx + 160, scv, 160), colour=(1.0, 0.45, 0.18), power=60.0, radius=0.2)

# --------------------------------------------------------------------------- the sword rack (west wall): one sword
rk = S.mb()
RV0, RV1 = PM.RACK
w_r0, w_r1 = side_at(-1, 300.0)[1], side_at(-1, 720.0)[1]
on_side(rk, -1, RV0, RV1, w_r0, w_r1, -30, -4, hexc("#6a4632"))
for k, vv in enumerate(np.linspace(RV0 + 30, RV1 - 30, 4)):
    for wh in (w_r0 + 80, w_r1 - 90):
        on_side(rk, -1, vv - 8, vv + 8, wh, wh + 16, -110, -30, hexc("#4c3228"))
# the one sword, lying on the top row of pegs along the wall: the blade forward, the hilt aft
ws = w_r1 - 90 + 30
blade = [np.array(hull(side_u(ws, -1, -70), vv, ws)) for vv in (RV0 + 10, RV1 - 70)]
tbox(rk, blade[0], blade[1], 30, 6, hexc("#c8ccd0"), up=(1.0, 0.0, 0.0))
tbox(rk, blade[1], np.array(hull(side_u(ws, -1, -70), RV1 + 40, ws)), 18, 18, hexc("#4c3228"), up=(1.0, 0.0, 0.0))
gd = np.array(hull(side_u(ws, -1, -70), RV1 - 70, ws))
tbox(rk, gd + (0, 0, -45), gd + (0, 0, 45), 14, 14, hexc("#c9a24a"))

# --------------------------------------------------------------------------- the sea chest (front-left), her helmet on it
cs = S.mb()
CX0, CV0, CX1, CV1 = PM.CHEST
wbox(cs, CX0 + 20, CV0 + 5, CX1, CV1 - 5, 0, 150, hexc("#5a3a2c"))
wbox(cs, CX0 + 15, CV0, CX1 + 5, CV1, 150, 175, hexc("#6a4632"))
for xx in (CX0 + 40, CX1 - 20):
    wbox(cs, xx - 6, CV0 - 2, xx + 6, CV1 + 2, 0, 178, pick(R, IRON))
B.tube(cs, [Wp(CX1 + 2, CV0 + 40, 110), Wp(CX1 + 20, (CV0 + CV1) / 2, 80), Wp(CX1 + 2, CV1 - 40, 110)], 6,
       hexc("#c2a47e"), sides=4)                                                       # its rope handle
hc = Wp((CX0 + CX1) / 2 + 10, (CV0 + CV1) / 2, 175)
B.lathe(cs, [(50, 0), (52, 8), (46, 44), (32, 72), (6, 84)], hc, hexc("#8a9096"), segs=12)   # the helmet
B.tube(cs, [(hc[0], hc[1] - 14, hc[2] + 80), (hc[0], hc[1] + 36, hc[2] + 104), (hc[0], hc[1] + 80, hc[2] + 64)],
       9, pick(R, CLOTH_RED), sides=5)                                                 # its plume

# --------------------------------------------------------------------------- the light shell (seen by the light only)
shell = S.mb("vc", 0, camera=False)
dark = hexc("#3a3430")
# the deckhead over the whole cabin, in the hull's frame
hslab(shell, -HW - 200, HW + 200, STERN - 200, BULK + 200, WH, WH + 30, dark)
# the stern wall above the stub, the five windows cut through it, their mullions and every pane's cracks
win_lo, win_hi = PM.WIN_W
edges = [-HW - 200]
for uc in PM.WIN_U:
    edges += [uc - PM.WIN_HALF, uc + PM.WIN_HALF]
edges.append(HW + 200)
for u in np.arange(-HW - 200, HW + 200, 35.0):
    hslab(shell, u, u + 35, OUTER - 10, STERN + 10, PM.hull_w_at(u + 17.5, STUB + 30.0), win_lo, dark)
hslab(shell, -HW - 200, HW + 200, OUTER - 10, STERN + 10, win_hi, WH + 20, dark)
for a, b in zip(edges[0::2], edges[1::2]):
    hslab(shell, a, b, OUTER - 10, STERN + 10, win_lo - 5, win_hi + 5, dark)
for k, uc in enumerate(PM.WIN_U):
    mid = (win_lo + win_hi) / 2
    hslab(shell, uc - 8, uc + 8, OUTER + 20, OUTER + 34, win_lo, win_hi, dark)                 # the mullion
    hslab(shell, uc - PM.WIN_HALF, uc + PM.WIN_HALF, OUTER + 20, OUTER + 34, mid - 8, mid + 8, dark)   # the transom bar
    for _c in range(3):                                                                         # the cracks
        u0, u1 = uc + R.uniform(-PM.WIN_HALF, -10), uc + R.uniform(10, PM.WIN_HALF)
        w0, w1 = R.uniform(win_lo + 10, win_hi - 80), R.uniform(win_lo + 80, win_hi - 10)
        p0, p1 = np.array(hull(u0, OUTER + 26, w0)), np.array(hull(u1, OUTER + 26, w1))
        m = (p0 + p1) / 2 + np.array([0, 0, R.uniform(-40, 40)])
        tbox(shell, p0, m, 7, 4, dark, up=(0.0, 1.0, 0.0))
        tbox(shell, m, p1, 7, 4, dark, up=(0.0, 1.0, 0.0))
# the sides, whole: the east wall with its door, the west wall's sawn front
for v in np.arange(STERN - 80, BULK + 80, 40.0):
    if not in_door(v + 20):
        on_side(shell, 1, v, v + 40, -40, WH + 20, 20, 100, dark)
    else:
        on_side(shell, 1, v, v + 40, PM.DOOR_TOP, WH + 20, 20, 100, dark)
    if v < STERN + 400:
        on_side(shell, -1, v, v + 40, DECK_W - 40, WH + 20, 20, 100, dark)

# --------------------------------------------------------------------------- light
SUN = (-0.25, 0.62, -0.74)               # the morning sun, from the south-south-east, high enough that the windows' light
S.sun(direction=SUN, energy=6.0, colour=(1.0, 0.9, 0.76), sky="#b7c3cb", sky_strength=0.7)   # falls on the open deck
S.area("Fill", Wp(-50, 0, 740), 1400.0, colour=(0.92, 0.9, 0.88), power=2200.0, aim=(0, 0.15, -1))
S.area("Front", Wp(0, STERN - 900, 500), 2400.0, colour=(0.85, 0.88, 0.95), power=260.0, aim=(0, 0.3, -1))
import bpy  # noqa: E402

for ob in bpy.data.objects:
    if ob.type == "LIGHT" and ob.name in ("Fill", "Front"):
        ob.visible_camera = False
S.render()

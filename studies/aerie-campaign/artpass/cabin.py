"""HG_CABIN (31712) -- the Captain's Quarters: the art pass, on the field's exact camera ("int", pitch 27).

    py studies/aerie-campaign/artpass/art.py render --room cabin                             (the stove's fire on)
    py studies/aerie-campaign/artpass/art.py render --room cabin --tag unlit -- --lamps 0    (the fire out: the plate)
    py studies/aerie-campaign/artpass/art.py finish --room cabin --unlit unlit ...           (README: the options)

The *Thistle*'s stern cabin (brief/cabin.md), cut away from the stern as the blockout cut it (plans/cabin.py: the hull's
rolled frame, the floor, the markers; nothing of the plan is changed). The hull is rolled 12 degrees west: the walls, the
bulkhead's planking and posts, the bunk and its shelf lean; the crew's deck is level and so is everything she set down
(the map table on wedges, the desk, the stove and its pipe, the mattress on shims); the lamp's chain and her coat hang
plumb.

THE GAME'S WINDOW (art.py window --room cabin): rows 0 to 125 of the canvas are never shown; from the two speakers' spots
it shows rows 178 to 401. So the CREST'S OUTLINE is drawn lower and smaller than the blockout's (the bulkhead from 240 to
553 up: rows 189 to 232), west of her chair, which is moved to the table's east half: it is whole in the confession's
frame. The deck beam, the knees and the deckhead are above every frame but the orders box's and are plain.

THE LIGHT. The campaign's ONE SUN (kit.sunlight), lowered its 10 degrees. It travels east-north-east, so through windows
that look south it goes 0.55 north for every 1.0 east and 1.0 down: FOUR of the five windows throw a patch on the deck,
each a parallelogram leaning to the right, in a row that climbs to the east with the hull's roll, between the stern and
the table; THE FIFTH (the east one) falls on the inside of the east wall, which is sawn away, and is not in the picture.
The stern wall, the lid and the sawn walls are all there for the light alone (the shell), each window with its glazing
bars and every pane's cracks (bars 16 and cracks 15 wide: the sun's half-shadow is 14 at the deck).
STAND-INS, each seen by the light alone or not seen: a sheet over the yard south of the stern with a soft light under
it (that ground would be in the sun; it is drawn in shade to keep the eye in the room); the sky at each window and at
the door (kit.arch_light); a warm soft light under the lid, a cool one the size of the missing stern wall, and one over
the deck shining up (what the patches throw back); the rock behind the wreck glows a plain shade blue by itself ('pane').
The stove's fire is the room's one lamp: ``--lamps 0`` renders it out, and finish cuts its light into a layer.
The five windows' beams are layers too (out/cabin/shafts.json; ``art.py shaft --room cabin`` after every finish).

THE FINALS: the lamps-on render, and the lamps-out one twice. The second lamps-out render changed only things outside
the stove's reach and no front piece (the lanterns' panes, the door's leaf, the east wall's climbing cut, the knees),
each on a stream of its own with the first final's draws from R burned, so the pair is still one scene. The polish
pass's fourth final, lamps-out again, changed the door's leaf alone (``--leaf 0.22 --lgrey 0.33``: the weathered pink). The second polish pass's
fifth final, lamps-out again, weathered the stern stub's outer planks after their draws (``--spgrey 0.4 --ssil 0.6
--sval 0.85``: the paint greyer, the bare wood's columns toward one silver) and took the leaf down to match
(``--leaf 0.19 --lgrey 0.45``); the stub's colour is not its cut, and the stub is 750 from the stove. The third polish
pass made the helmet on the sea chest a helmet, not a second kettle (``--helm 0.42``: steel, a flared rim, a dark T of
eye slit and face opening toward the camera; ``--helm 0`` is the old dome), with no draws from R; it is on a front piece
(12) inside the stove's reach, so it took a new lamps pair (the sixth and seventh finals). The fourth polish pass drew
the map's city standing, towers with scalloped eaves and pointed spires (``--city 1``; ``--city 0 --curl 13 --cfall 16``
is the old map), curled the vellum more and set its ink on the curl (``--red`` 1.52 keeps the ink's measured red); one
draw from R per tower as per roof, on front piece 11, so a new lamps pair (the eighth and ninth finals).
THE STRONGER PASS, a new lamps pair (the tenth and eleventh finals): the shoulder behind the wreck in slabs (``--slabs``,
its own stream), the stove's fire stronger (``--stove 2.5 --grate 1.0``, and finish ``--glow-gain 1.8``), the yard's daylight
on the threshold (``--door 4``), the yard's stones greyed after their draws (``--stones 0.55``).
THE RED is ink and wax: ``--red`` and ``--grey`` (the routes), ``--seal`` and ``--sgrey`` (the wax): README.
"""
import copy
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "blockout"))
import hm  # noqa: E402

RM = hm.use_our_rooms()
import bl_block as BB  # noqa: E402

sys.path.insert(0, str(HERE))
import kit as K  # noqa: E402
import weather  # noqa: E402

A, B = K.A, K.B
hexc = B.hexc
UP = K.UP

ARGS = {"lamps": 1.0, "sun": 1.0, "top": 1.0, "front": 1.0, "bounce": 1.0, "sky": 1.0, "door": 4.0, "out": 1.0, "stove": 2.5,
        "red": 1.52, "grey": 0.34, "seal": 1.36, "sgrey": 0.1, "lift": -10.0, "beam": 1.0, "leaf": 0.19, "lgrey": 0.45,
        "spgrey": 0.4, "ssil": 0.6, "sval": 0.85, "helm": 0.42,
        "city": 1.0, "curl": 24.0, "cfall": 22.0, "slabs": 1.0, "stones": 0.55, "grate": 1.0, "wall": 0.42}
# (the stronger pass: ``--slabs 0 --stones 1 --grate 0.62 --stove 1 --door 1`` is the scene before it)
_argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for _i in range(0, len(_argv) - 1, 2):
    if _argv[_i].lstrip("-") in ARGS:
        ARGS[_argv[_i].lstrip("-")] = float(_argv[_i + 1])
LAMPS = ARGS["lamps"] > 0

S = BB.Stage("cabin")
R = np.random.default_rng(31712)
PM = S.room.plan()
ZC = PM.ZC
HW, WH, STERN, BULK = PM.HW, PM.WH, PM.STERN, PM.BULK
hull, side_u, side_at = PM.hull, PM.side_u, PM.side_at
PIECE = {"front": 10, "table": 11, "chest": 12}
RL = math.radians(PM.ROLL)
EU = np.array([math.cos(RL), 0.0, math.sin(RL)])        # across the hull, east (x, n, up)
EW = np.array([-math.sin(RL), 0.0, math.cos(RL)])       # up the hull
MBS = {}
BOXQ = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]

PANEL = ["#9a7654", "#a37d5a", "#8f6c4c", "#a8825e", "#96724f"]      # the cabin's panelling: warm, oiled, dim
PANEL_DARK = ["#6e5038", "#664a34"]
RIBC = ["#54412f", "#4c3a2c", "#5c4734"]                             # the ship's frames inside: dark, oiled
SECTION = ["#3e3029", "#46362d"]                                      # sawn timber: the cut faces
DECK = ["#a08a70", "#94806a", "#a8927a", "#8c7862", "#9c866c", "#a48e74", "#98836b"]
FRESH = ["#c9b08a", "#c2a982", "#d0b792"]                             # the crew's new timber
TABLEW = ["#6e4c34", "#66462f", "#74523a"]
STEEL = "#b9bec6"
SLATE = "#4c5058"
VELLUM = "#d8cba8"
INK_RED = hexc(K.PAL["alx_red"])


def red_of(gain, grey):
    """The palette's fresh red times ``gain``, mixed ``grey`` of the way to its own grey (the grade takes a pure red in a
    brown room to the gamut's edge: ARTPASS.md, the Bell Loft's pennant)."""
    c = INK_RED * gain
    return c * (1 - grey) + float(c @ np.array([0.2126, 0.7152, 0.0722])) * grey

STUB = 95.0
OUTER = STERN - 70.0
EAST_FULL = side_at(1, 0.0)[1]
DECK_W = side_at(-1, 0.0)[1]
DV, DH = PM.DOOR_V, PM.DOOR_HALF
CREST_X, CREST_LO, CREST_S = -160.0, 240.0, 0.55      # the outline's middle (x), its point's height, its scale (see the head)
CHAIR_X = 130.0


def mb(mat, piece=0):
    return MBS.setdefault((mat, piece), B.MB())


def pk(cols, j=0.05):
    return B.pick(R, list(cols), 1, j)[0]


def Wp(x, v, h=0.0):
    return np.array([float(x), float(v) + ZC, float(h)])


def H(u, v, w):
    return np.array(hull(u, v, w), float)


def wbox(m, x0, v0, x1, v1, h0, h1, col, yaw=0.0):
    A.box(m, Wp((x0 + x1) / 2, (v0 + v1) / 2, (h0 + h1) / 2), (x1 - x0, v1 - v0, h1 - h0), col, R=A.rot("Z", math.radians(yaw)) if yaw else None)


def hslab(m, u0, u1, v0, v1, w0, w1, col):
    m.add([H(u, vv, w) for w in (w0, w1) for (u, vv) in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))], col, quads=BOXQ)


def on_side(m, sgn, v0, v1, w0, w1, d0, d1, col):
    pts = [H(side_u(w, sgn, d), vv, w) for (vv, w, d) in
           ((v0, w0, d0), (v1, w0, d0), (v1, w1, d0), (v0, w1, d0), (v0, w0, d1), (v1, w0, d1), (v1, w1, d1), (v0, w1, d1))]
    m.add(pts, col, quads=BOXQ)


def tbox(m, a, b, w, t, col, up=(0.0, 0.0, 1.0)):
    K.timber(m, [np.asarray(a, float), np.asarray(b, float)], w, t, np.asarray(col, float), up=np.asarray(up, float), rng=R)


def up_at(x, w):
    """World height of the hull's level-w surface (the deckhead, a beam's underside) over world x."""
    return hull((x - PM.XC + w * math.sin(RL)) / math.cos(RL), 0.0, w)[2]


def stood_in(old, new, *a):
    """Draw ``new`` where ``old`` was drawn, every random number after it unchanged (the scale pass): ``old`` draws from
    the room's stream into nothing, ``new`` from a copy of the stream taken before it."""
    global MBS
    twin, keep = copy.deepcopy(R.bit_generator.state), MBS
    MBS = {}
    old(*a)
    after, MBS = R.bit_generator.state, keep
    R.bit_generator.state = twin
    out = new(*a)
    R.bit_generator.state = after
    return out


def quad8(m, f, a, b, wa0, wa1, wb0, wb1, d0, d1, col):
    """A box between ``a`` and ``b`` along a wall whose foot and top may slope: ``f(t, w, d)`` -> a point."""
    m.add([f(t, w, d) for d in (d0, d1) for (t, w) in ((a, wa0), (b, wb0), (b, wb1), (a, wa1))], col, quads=BOXQ)


def sawn(t, amp=5.0, seed=0.0):
    """A SAWN EDGE's height (the scale pass). ``rag``, sampled every 35 or 40 units, jumped up to 25 from one piece to the
    next: a row of loose blocks. A saw leaves one line that wanders a little, and here and there a plank's end split off
    along its grain: a clean notch as long as the split."""
    t = np.asarray(t, float)
    y = amp * (0.7 * np.sin(t / 160.0 + seed) + 0.3 * np.sin(t / 61.0 + 2.1 * seed))
    c = (t / 430.0 + 0.37 * seed) % 1.0
    return y - 15.0 * np.clip((c - 0.80) / 0.02, 0, 1) * np.clip((0.97 - c) / 0.12, 0, 1)


def rag(t, amp=18.0, seed=0.0):
    return amp * (np.sin(t / 37.0 + seed) * 0.6 + np.sin(t / 13.0 + 2.1 * seed) * 0.4)


def sheet(m, pfun, us, ws, cfun, smooth=True):
    """A sheet over a grid (us x ws): ``pfun`` (U, W) -> (..., 3) points, ``cfun`` (U, W) -> (..., 3) colours."""
    UU, WW = np.meshgrid(np.asarray(us, float), np.asarray(ws, float), indexing="ij")
    V, C = pfun(UU, WW), cfun(UU, WW)
    nu, nw = UU.shape
    idx = np.arange(nu * nw).reshape(nu, nw)
    q = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).reshape(-1, 4)
    A.add_quads(m, V.reshape(-1, 3), C.reshape(-1, 3), q, smooth=smooth)


def fan(m, pts, col):
    """A flat convex shape through ``pts`` (K, 3)."""
    pts = [np.asarray(p, float) for p in pts]
    c = np.mean(pts, axis=0)
    m.add(pts + [c], col, tris=[(i, (i + 1) % len(pts), len(pts)) for i in range(len(pts))])


# --------------------------------------------------------------------------- outside: the yard's earth, the rock behind
def build_outside():
    e0, e1 = hexc(K.EARTH[0]), hexc(K.EARTH[1])

    def ecol(X, N):
        t = (0.5 + 0.5 * np.sin(X / 83.0 + np.cos(N / 117.0) * 2.0))[..., None]
        return (e0 * (1 - t) + e1 * t) * (0.78 + 0.44 * B.fbm(X / 70.0, N / 70.0, 4, 5))[..., None]
    K.plan_floor(mb, [(-2700, ZC - 2300), (2700, ZC - 2300), (2700, ZC + 1500), (-2700, ZC + 1500)], -50.0, ecol, step=22.0, mat="clay")
    for (x, v, s_) in ((-520.0, -830.0, 60.0), (230.0, -900.0, 46.0), (690.0, -790.0, 54.0), (1150.0, -320.0, 70.0), (1020.0, 420.0, 90.0)):
        BB.rock(mb("clay"), (x, v + ZC, -50.0), (s_ * 1.5, s_, s_ * 0.7), pk(K.DRY_STONE) * 0.8 * ARGS["stones"], R)
    for k in range(10):                                                   # rubble banked against the sunk west side
        BB.rock(mb("clay"), (R.uniform(-1160, -1040), STERN - 60 + k * 130.0 + ZC, R.uniform(-30, 110)),
                (R.uniform(150, 260), R.uniform(120, 200), R.uniform(160, 260)), pk(K.DRY_STONE) * 0.7, R)
    # the shoulder of the Heights behind the wreck: in shade, blue, low in contrast, plain. It glows by itself ('pane'),
    # so no light of the room's or the sun's reaches it; faint level beds, nothing else. (Rows 0 to 125 are never shown.)
    lo, hi = hexc("#4d5268"), hexc("#5a6078")

    def rcol(X, Z):
        zb = Z + 60.0 * np.sin(X / 900.0)
        bed = 0.5 + 0.5 * np.sin(zb / 95.0)
        part = np.clip(1.0 - np.abs(((zb / 190.0) % 1.0) - 0.5) * 14.0, 0, 1)                 # a parting every 190, a line
        joint = np.clip(1.0 - np.abs((((X + 37.0 * np.floor(zb / 190.0)) / 430.0) % 1.0) - 0.5) * 30.0, 0, 1)
        t = (0.36 + 0.05 * B.fbm(X / 400.0, Z / 60.0, 3, 9)) * (1.0 - 0.3 * part) * (1.0 - 0.22 * joint)
        return (lo * (1 - bed[..., None]) + hi * bed[..., None]) * t[..., None]

    # (the stronger pass) THE SHOULDER IN SQUARE SLABS. The rock above read in the game as big rounded bricks: one bed
    # every 190, a joint every 430 stepped 37 a bed (a running bond), each line 27 wide and soft (the sheet's vertices
    # were 15 apart, and its colour is theirs). Now beds of uneven thickness (95 to 240), slabs of uneven length (260 to
    # 820) on each, each slab its own value, partings and joints 6 to 8 wide and sharp, the top of a bed a lit shelf where
    # the bed above steps back and shaded where it overhangs, and a few joints that run through several beds. Same blues,
    # same plainness (every mark within a sixth of the old range). The sheet is 4 by 5 apart where the canvas shows it
    # (x -1420 to 1420, up to 1700: the projection), 15 by 12 beyond. Its own stream; no draw from R. ``--slabs 0``: the old.
    rs = np.random.default_rng(317123)
    nbed = 40
    edges = np.concatenate([[-400.0], -400.0 + np.cumsum(rs.uniform(95.0, 240.0, nbed))])
    b_len, b_off = rs.uniform(260.0, 820.0, nbed), rs.uniform(0.0, 5000.0, nbed)
    b_val, b_mix = rs.uniform(0.93, 1.06, nbed), rs.uniform(0.0, 1.0, nbed)
    shelf = rs.uniform(0.0, 1.0, nbed + 1) < 0.5
    masters = rs.uniform(-1500.0, 1500.0, 7)
    m_lo, m_hi = rs.uniform(0, nbed - 4, 7).astype(int), rs.integers(2, 5, 7)

    b_lean = rs.uniform(-0.35, 0.35, nbed)

    def rcol_slabs(X, Z):
        zb = Z + 45.0 * np.sin(X / 900.0) + 14.0 * np.sin(X / 310.0 + 1.3) + 34.0 * (B.fbm(X / 260.0, Z / 520.0, 2, 4) - 0.5)
        k = np.clip(np.searchsorted(edges, zb) - 1, 0, nbed - 1)
        fz, hz = zb - edges[k], edges[k + 1] - zb
        xs = (X + b_off[k] + b_lean[k] * fz) / b_len[k]
        xs = xs + 0.16 * np.sin(xs * 2.3 + k * 1.7)
        j = np.floor(xs)
        jd = np.minimum(xs - j, j + 1.0 - xs) * b_len[k]
        hsh = B._hash(j.astype(np.int64) + 1000, k.astype(np.int64), 31712)
        joint = np.clip(1.0 - (jd - 3.0) / 3.0, 0, 1)
        part = np.clip(1.0 - (fz - 4.0) / 4.0, 0, 1)
        sh_ = shelf[k + 1]
        top_lit = np.where(sh_, np.clip(1.0 - (hz - 2.0) / 12.0, 0, 1), 0.0)
        top_dark = np.where(sh_, 0.0, np.clip(1.0 - hz / 26.0, 0, 1))
        mj = np.zeros_like(X)
        for mx, a, n in zip(masters, m_lo, m_hi):
            on = (k >= a) & (k < a + n)
            xm = mx + 30.0 * np.sin(Z / 140.0 + mx)
            mj = np.maximum(mj, on * np.clip(1.0 - (np.abs(X - xm) - 3.0) / 3.0, 0, 1))
        t = (0.36 * b_val[k] * (0.95 + 0.1 * hsh) * (0.96 + 0.06 * B.fbm(X / 260.0, Z / 90.0, 3, 9) + 0.04 * B.fbm(X / 45.0, Z / 380.0, 2, 6))
             * (1.0 - 0.3 * np.maximum(joint, 0.8 * mj)) * (1.0 - 0.34 * part) * (1.0 + 0.16 * top_lit) * (1.0 - 0.14 * top_dark))
        if ARGS["wall"] < 1.0:
            # (the seventh pass: even blue slabs with a dark line round each were a cartoon of a wall over a third of the picture.
            # Darker, the lines half gone, and the face of the stone broken up; ``--wall 1`` gives them back)
            t = t / ((1.0 - 0.3 * np.maximum(joint, 0.8 * mj)) * (1.0 - 0.34 * part)) * (1.0 - 0.18 * np.maximum(joint, 0.8 * mj)) * (1.0 - 0.24 * part)
            t = t * ARGS["wall"] * (0.55 + 0.9 * B.fbm(X / 210.0 + 3, Z / 130.0, 4, 17)) * (0.78 + 0.44 * B.fbm(X / 34.0, Z / 24.0 + 5, 3, 23))
        bm = (0.5 * b_mix[k] + 0.5 * hsh)[..., None]
        return (lo * (1 - bm) + hi * bm) * t[..., None]
    nb = ZC + BULK + 420.0
    if ARGS["slabs"] > 0:
        us = np.concatenate([np.linspace(-3200, -1435, 116), np.arange(-1420, 1420.1, 4.0), np.linspace(1435, 3200, 116)])
        ws = np.concatenate([np.arange(-80, 1700.1, 5.0), np.linspace(1712, 3600, 154)])
        cfun = rcol_slabs
    else:
        us, ws, cfun = np.linspace(-3200, 3200, 420), np.linspace(-80, 3600, 300), rcol
    sheet(mb("pane"), lambda X, Z: np.stack([X, np.full_like(X, nb) + 0.12 * (Z - 600.0), Z], -1), us, ws, cfun)


# --------------------------------------------------------------------------- the crew's deck, the threshold, the step
def build_deck():
    cols = DECK + ["#b39a8c"]                                              # one board in eight keeps a little of the hull's pink

    def tone(X, N):
        v = N - ZC
        worn = np.exp(-((v + 200.0) / 260.0) ** 2) * np.exp(-((X - 100.0) / 520.0) ** 2)      # the way worn pale before the table
        return 0.93 + 0.12 * worn
    K.board_floor(mb, R, [(PM.WEST_FOOT - 30, STERN - 20 + ZC), (PM.EAST_FOOT + 20, STERN - 20 + ZC), (PM.EAST_FOOT + 20, BULK + 10 + ZC),
                          (PM.WEST_FOOT - 30, BULK + 10 + ZC)], 0.0, along=(0.0, 1.0), board=118.0, run=(520.0, 1100.0), colours=cols, tone=tone)
    w = mb("wood")
    # the sill: a worn pale board across the doorway, proud of the deck; the landing outside on blocks; a step down
    wbox(w, PM.EAST_FOOT - 34, DV - DH, PM.EAST_FOOT + 84, DV + DH, -30, 10, hexc("#b39d7e"))
    wbox(w, PM.EAST_FOOT - 30, DV - DH + 20, PM.EAST_FOOT + 80, DV + DH - 20, 10, 11.5, hexc("#c4b08e"))       # worn in the middle
    for v0 in np.arange(DV - DH - 30, DV + DH + 30, 120.0):
        wbox(w, PM.EAST_FOOT + 84, v0 + 3, PM.EAST_FOOT + 300, v0 + 117, -26, 0, pk(K.SILVER))
    wbox(w, PM.EAST_FOOT + 300, DV - DH - 30, PM.EAST_FOOT + 420, DV + DH + 30, -50, -24, pk(K.SILVER))
    wbox(mb("whitewash"), PM.EAST_FOOT + 404, DV - DH - 30, PM.EAST_FOOT + 421, DV + DH + 30, -49, -23, pk(K.WHITEWASH))   # the nosing, dabbed white


# --------------------------------------------------------------------------- the hull's sides
STRAKE = WH / 10.0


def cut_west(v):
    t = np.clip((v - STERN) / 350.0, 0, 1)
    return STUB + rag(v, 12, 1.0) + (PM.DECKHEAD_W + 200 - STUB) * t ** 1.4


def cut_east(v):
    t = np.clip((v - PM.EAST_CUT[0]) / (PM.EAST_CUT[1] - PM.EAST_CUT[0]), 0, 1)
    return STUB + rag(v, 12, 2.0) + (PM.DECKHEAD_E + 200 - STUB) * t ** 1.3


def in_door(v):
    return DV - DH - 18 < v < DV + DH + 18


def side_wall(sgn, cut, step=40.0):
    w_deck = side_at(sgn, -10.0)[1]
    cols = [pk(PANEL, 0.04) * (0.94 if k % 2 else 1.03) for k in range(10)]

    def pc(v):
        return PIECE["front"] if (sgn > 0 and v < PM.EAST_CUT[0]) else 0
    for v in np.arange(STERN - 70, BULK, step):
        vm = v + step / 2
        if sgn > 0 and in_door(vm):
            continue
        m, dk = mb("wood", pc(vm)), mb("dark", pc(vm))
        h_top = min(float(cut(vm)), 5000.0)
        w_top = min(side_at(sgn, h_top)[1], WH)
        sawn = w_top < WH - 1
        dk.add([H(side_u(w_deck, sgn, 3), v, w_deck), H(side_u(w_deck, sgn, 3), v + step, w_deck), H(side_u(w_top, sgn, 3), v + step, w_top),
                H(side_u(w_top, sgn, 3), v, w_top)], hexc("#1c1612"), quads=[(0, 1, 2, 3)])
        for k in range(10):
            a, b = max(k * STRAKE + 2.5, w_deck), min((k + 1) * STRAKE - 2.5, w_top)
            if b - a < 1:
                continue
            c = cols[k] * R.uniform(0.95, 1.05)
            m.add([H(side_u(a, sgn), v, a), H(side_u(a, sgn), v + step, a), H(side_u(b, sgn), v + step, b), H(side_u(b, sgn), v, b)], c,
                  quads=[(0, 1, 2, 3)])
        if sawn:                                       # the cut: the wall's thickness seen from above, the outer skin's pink
            on_side(m, sgn, v, v + step, w_top - 4, w_top, 0, 80, pk(SECTION))
            on_side(mb("paint", pc(vm)), sgn, v, v + step, max(w_top - 60, w_deck), w_top - 4, 50, 80, pk(K.HULL_PINK))
    for v in np.arange(STERN + 120, BULK - 60, 240.0):                    # the frames, proud of the panelling
        if sgn > 0 and in_door(v + 15):
            continue
        w_top = min(side_at(sgn, float(cut(v + 15)))[1], WH)
        on_side(mb("wood", pc(v + 15)), sgn, v, v + 40, w_deck, w_top - 2, -20, 0, pk(RIBC))
    for v in np.arange(STERN - 70, BULK, step):                           # a rail along the side, where the wall stands that high
        vm = v + step / 2
        if sgn > 0 and in_door(vm):
            continue
        if min(side_at(sgn, float(cut(vm)))[1], WH) > 560:
            on_side(mb("wood", pc(vm)), sgn, v, v + step, 505, 540, -12, 0, pk(PANEL_DARK))


def smooth_cut(sgn):
    """The side's sawn line as one line (``sawn``), the climb to full height at the back as it was."""
    def cut(v):
        if sgn < 0:
            t = np.clip((v - STERN) / 350.0, 0, 1)
            return STUB + sawn(v, 5.0, 1.0) + (PM.DECKHEAD_W + 200 - STUB) * t ** 1.4
        t = np.clip((v - PM.EAST_CUT[0]) / (PM.EAST_CUT[1] - PM.EAST_CUT[0]), 0, 1)
        return STUB + sawn(v, 5.0, 2.0) + (PM.DECKHEAD_E + 200 - STUB) * t ** 1.3
    return cut


def side_wall_sawn(sgn, _cut, step=40.0):
    """``side_wall`` with its sawn top a line that runs through from piece to piece (the scale pass)."""
    cut = smooth_cut(sgn)
    w_deck = side_at(sgn, -10.0)[1]
    cols = [pk(PANEL, 0.04) * (0.94 if k % 2 else 1.03) for k in range(10)]

    def pc(v):
        return PIECE["front"] if (sgn > 0 and v < PM.EAST_CUT[0]) else 0
    for v in np.arange(STERN - 70, BULK, step):
        vm = v + step / 2
        if sgn > 0 and in_door(vm):
            continue
        m, dk = mb("wood", pc(vm)), mb("dark", pc(vm))
        wa, wb = (min(side_at(sgn, min(float(cut(q)), 5000.0))[1], WH) for q in (v, v + step))
        w_top = max(wa, wb)

        def top_at(k):                                                    # the strake's top at the piece's two ends
            hi = (k + 1) * STRAKE - 2.5
            return min(hi, wa), min(hi, wb)
        sawn = min(wa, wb) < WH - 1                        # (the last piece of the climb too: its top goes from the cut to the roof)
        dk.add([H(side_u(w_deck, sgn, 3), v, w_deck), H(side_u(w_deck, sgn, 3), v + step, w_deck), H(side_u(wb, sgn, 3), v + step, wb),
                H(side_u(wa, sgn, 3), v, wa)], hexc("#1c1612"), quads=[(0, 1, 2, 3)])
        for k in range(10):
            a, b = max(k * STRAKE + 2.5, w_deck), min((k + 1) * STRAKE - 2.5, w_top)
            if b - a < 1:
                continue
            c = cols[k] * R.uniform(0.95, 1.05)
            ta, tb = (max(q, a) for q in top_at(k))
            m.add([H(side_u(a, sgn), v, a), H(side_u(a, sgn), v + step, a), H(side_u(tb, sgn), v + step, tb), H(side_u(ta, sgn), v, ta)], c,
                  quads=[(0, 1, 2, 3)])
        if sawn:                                       # the cut: the wall's thickness seen from above, the outer skin's pink
            f = lambda t, w, d: H(side_u(w, sgn, d), t, w)                # noqa: E731
            quad8(m, f, v, v + step, wa - 4, wa, wb - 4, wb, 0, 80, pk(SECTION, 0.02))
            quad8(mb("paint", pc(vm)), f, v, v + step, max(wa - 60, w_deck), wa - 4, max(wb - 60, w_deck), wb - 4, 50, 80, pk(K.HULL_PINK))
            if abs(wb - wa) > 15:                          # where it climbs, the wall's thickness under the cut, solid
                quad8(m, f, v, v + step, min(wa, wb) - 60, wa - 4, min(wa, wb) - 60, wb - 4, 2, 50, hexc(PANEL[0]))
    for v in np.arange(STERN + 120, BULK - 60, 240.0):                    # the frames, proud of the panelling
        if sgn > 0 and in_door(v + 15):
            continue
        w_top = min(side_at(sgn, float(cut(v + 15)))[1], WH)
        on_side(mb("wood", pc(v + 15)), sgn, v, v + 40, w_deck, w_top - 2, -20, 0, pk(RIBC))
    for v in np.arange(STERN - 70, BULK, step):                           # a rail along the side, where the wall stands that high
        vm = v + step / 2
        if sgn > 0 and in_door(vm):
            continue
        if min(side_at(sgn, float(cut(vm)))[1], WH) > 560:
            on_side(mb("wood", pc(vm)), sgn, v, v + step, 505, 540, -12, 0, pk(PANEL_DARK))


def build_sides():
    stood_in(side_wall, side_wall_sawn, -1, cut_west)
    stood_in(side_wall, side_wall_sawn, 1, cut_east)
    # the doorway: a frame of the crew's fresh timber, sawn off with the wall, a little proud of the stub. The south post
    # stands in front of anyone in the doorway (front piece 10), the north one behind (the plate)
    for s_ in (-1, 1):
        m = mb("wood", PIECE["front"] if s_ < 0 else 0)
        v0 = DV + s_ * (DH + 18)
        w_top = side_at(1, STUB + 90.0 + 40 * s_)[1]
        on_side(m, 1, v0 - 20, v0 + 20, EAST_FULL - 20, w_top, -14, 92, pk(FRESH) * 0.78)
        on_side(m, 1, v0 - 20, v0 + 20, w_top - 4, w_top, -14, 92, pk(SECTION) * 1.5)
    # the leaf, swung right out and hooked back against the outer planking north of the doorway, as the Drill Yard draws
    # it (it is outside the room: drawn whole, its painted side to the wall and so to this camera): four of the hull's
    # planks on end, the cream stripe across them, a brass hook. It stands against the shell's east wall, where no light
    # of the room's reaches: it glows by itself ('pane'), in the yard's shade
    # (the scale pass: ONE OF A PAIR, half the doorway wide, as the Yard's door now is; the south one is cut away with
    # the wall it is folded against)
    v0, v1 = DV + DH + 50, DV + DH + 50 + DH - 10
    lw0, lw1 = EAST_FULL + 30, PM.DOOR_TOP - 20
    r2 = np.random.default_rng(317121)
    for _ in range(6):
        pk(FRESH)                                      # (the first final's leaf drew these from R: the pair must stay one scene)
    for k, va in enumerate(np.linspace(v0, v1, 5)[:-1]):
        c = B.pick(r2, [K.PAL["alx_pink"], "#d49a90", "#cf948a"], 1, 0.04)[0] * ARGS["leaf"]
        c = c * (1 - ARGS["lgrey"]) + float(c @ np.array([0.2126, 0.7152, 0.0722])) * ARGS["lgrey"]   # (the polish pass: was 0.15, ungreyed)
        on_side(mb("pane"), 1, va + 3, va + (v1 - v0) / 4 - 3, lw0, lw1, 102, 116, c)
        ws_ = lw0 + (lw1 - lw0) * 0.72
        on_side(mb("pane"), 1, va + 3, va + (v1 - v0) / 4 - 3, ws_, ws_ + 44, 100, 102, B.pick(r2, K.CREAM, 1, 0.02)[0] * 0.17)
    on_side(mb("brass"), 1, v0 + 30, v0 + 46, 330, 346, 80, 120, pk(K.BRASS) * 0.8)
    # THE EAST WALL'S CLIMBING CUT, made a slope: side_wall saws it in strips 40 wide, and where the cut climbs 320 a strip
    # their tops stood out as four dark blocks beside the door (the first walk). Each strip is filled up to the next one's
    # height in five (the third final; its own stream)
    vs = [v for v in np.arange(STERN - 70, BULK, 40.0) if PM.EAST_CUT[0] - 12 <= v < PM.EAST_CUT[1]]
    for v in vs:
        wa = min(side_at(1, float(cut_east(v + 20.0)))[1], WH)
        wb = min(side_at(1, float(cut_east(v + 60.0)))[1], WH)
        # (the scale pass: ``side_wall_sawn`` makes the climb a slope itself, so these steps are not drawn)


# --------------------------------------------------------------------------- the stern stub (front piece 10)
SILVER_MEAN = np.mean([hexc(c_) for c_ in K.SILVER], axis=0)


def stub_weather(c, bare):
    """The stub's outer planks, weathered (the second polish pass): the pink ``--spgrey`` of the way to its own grey, the
    bare wood ``--ssil`` of the way to the silver's mean (its columns read as stripes), both times ``--sval``."""
    if bare:
        c = c * (1 - ARGS["ssil"]) + SILVER_MEAN * ARGS["ssil"]
    else:
        c = c * (1 - ARGS["spgrey"]) + float(c @ np.array([0.2126, 0.7152, 0.0722])) * ARGS["spgrey"]
    return c * ARGS["sval"]


def build_stern():
    paint, wood = mb("paint", PIECE["front"]), mb("wood", PIECE["front"])
    pinks = [pk([K.PAL["alx_pink"], "#d49a90", "#dba296"], 0.04) for _ in range(10)]
    for u in np.arange(-HW - 60, HW + 60, 35.0):
        um = u + 17.5
        cut = STUB + rag(um, 16, 0.4)
        w_lo, w_cut = PM.hull_w_at(um, -90.0), PM.hull_w_at(um, cut)
        for k in range(10):
            a, b = max(k * STRAKE + 2, w_lo), min((k + 1) * STRAKE - 2, w_cut)
            if b - a < 1:
                continue
            bare = ((k * 5 + int(um // 420) * 3) % 7) in (0, 3)
            c = (pk(K.SILVER, 0.03) if bare else pinks[k] * R.uniform(0.96, 1.04))
            c = stub_weather(c, bare)                  # (the second polish pass: after the draws, so the stream is held)
            paint.add([H(u, OUTER, a), H(u + 35, OUTER, a), H(u + 35, OUTER, b), H(u, OUTER, b)], c, quads=[(0, 1, 2, 3)])
        a, b = max(255 * PM.K, w_lo), min(285 * PM.K, w_cut)                   # the cream trim under the sills
        if b - a > 1:
            paint.add([H(u, OUTER - 3, a), H(u + 35, OUTER - 3, a), H(u + 35, OUTER - 3, b), H(u, OUTER - 3, b)], pk(K.CREAM, 0.02), quads=[(0, 1, 2, 3)])
        hslab(wood, u, u + 35, OUTER + 1, STERN, w_cut - 4, w_cut, pk(SECTION, 0.02) * 1.25)                       # the saw cut
        hslab(wood, u, u + 35, STERN - 20, STERN, PM.hull_w_at(um, 0.0), w_cut - 4, pk(PANEL, 0.03))   # the inner lining
        mb("dark", PIECE["front"]).add([H(u, OUTER + 2, w_lo), H(u + 35, OUTER + 2, w_lo), H(u + 35, OUTER + 2, w_cut - 2), H(u, OUTER + 2, w_cut - 2)],
                                       hexc("#1c1612"), quads=[(0, 1, 2, 3)])
    for s_ in (-1, 1):                                                         # the corner posts, sawn a little higher
        u0 = s_ * HW - (40 if s_ > 0 else 0)
        hslab(wood, u0, u0 + 40, OUTER - 10, STERN + 30, PM.hull_w_at(u0 + 20, -90.0), PM.hull_w_at(u0 + 20, STUB + 60), pk(RIBC))


def build_stern_sawn():
    """``build_stern`` with its sawn top one line (the scale pass): each 35-wide piece took one height of its own, up to 25
    off its neighbour's, and the cut read as a row of loose blocks along the foot of every frame."""
    paint, wood = mb("paint", PIECE["front"]), mb("wood", PIECE["front"])
    pinks = [pk([K.PAL["alx_pink"], "#d49a90", "#dba296"], 0.04) for _ in range(10)]
    for u in np.arange(-HW - 60, HW + 60, 35.0):
        um = u + 17.5
        w_lo = PM.hull_w_at(um, -90.0)
        wa, wb = (float(PM.hull_w_at(q, STUB + sawn(q, 5.0, 0.4))) for q in (u, u + 35))
        w_cut = max(wa, wb)
        for k in range(10):
            a, b = max(k * STRAKE + 2, w_lo), min((k + 1) * STRAKE - 2, w_cut)
            if b - a < 1:
                continue
            bare = ((k * 5 + int(um // 420) * 3) % 7) in (0, 3)
            c = (pk(K.SILVER, 0.03) if bare else pinks[k] * R.uniform(0.96, 1.04))
            c = stub_weather(c, bare)                  # (the second polish pass: after the draws, so the stream is held)
            la, lb = PM.hull_w_at(u, -90.0), PM.hull_w_at(u + 35, -90.0)
            hi = (k + 1) * STRAKE - 2
            ta, tb = max(min(hi, wa), a), max(min(hi, wb), a)
            paint.add([H(u, OUTER, max(a, min(la, ta))), H(u + 35, OUTER, max(k * STRAKE + 2, min(lb, tb))), H(u + 35, OUTER, tb), H(u, OUTER, ta)], c, quads=[(0, 1, 2, 3)])
        a, b = max(255 * PM.K, w_lo), min(285 * PM.K, w_cut)                   # the cream trim under the sills
        if b - a > 1:
            ta, tb = max(min(285 * PM.K, wa), a), max(min(285 * PM.K, wb), a)
            paint.add([H(u, OUTER - 3, a), H(u + 35, OUTER - 3, a), H(u + 35, OUTER - 3, tb), H(u, OUTER - 3, ta)], pk(K.CREAM, 0.02), quads=[(0, 1, 2, 3)])
        f = lambda t, w, d: H(t, d, w)                                 # noqa: E731
        quad8(wood, f, u, u + 35, wa - 4, wa, wb - 4, wb, OUTER + 1, STERN, pk(SECTION, 0.02) * 1.25)                # the saw cut
        d0 = float(PM.hull_w_at(um, 0.0))
        quad8(wood, f, u, u + 35, d0, wa - 4, d0, wb - 4, STERN - 20, STERN, pk(PANEL, 0.03))   # the inner lining
        mb("dark", PIECE["front"]).add([H(u, OUTER + 2, w_lo), H(u + 35, OUTER + 2, w_lo), H(u + 35, OUTER + 2, wb - 2), H(u, OUTER + 2, wa - 2)],
                                       hexc("#1c1612"), quads=[(0, 1, 2, 3)])
    for s_ in (-1, 1):                                                         # the corner posts, sawn a little higher
        u0 = s_ * HW - (40 if s_ > 0 else 0)
        hslab(wood, u0, u0 + 40, OUTER - 10, STERN + 30, PM.hull_w_at(u0 + 20, -90.0), PM.hull_w_at(u0 + 20, STUB + 60), pk(RIBC))


# --------------------------------------------------------------------------- the forward bulkhead, the crest's outline
SHIELD = [(0, 0), (130, 60), (205, 170), (220, 300), (220, 470), (150, 470), (110, 545), (60, 485), (0, 570), (-60, 485),
          (-110, 545), (-150, 470), (-220, 470), (-220, 300), (-205, 170), (-130, 60)]


def crest_frame():
    """The outline's point on the bulkhead, in the hull's frame (u, w)."""
    w = (CREST_LO - PM.HC) / math.cos(RL)
    for _ in range(6):
        u = (CREST_X - PM.XC + w * math.sin(RL)) / math.cos(RL)
        w = PM.hull_w_at(u, CREST_LO)
    return u, w


def build_bulkhead():
    rows = 12
    rh = WH / rows
    ws = np.unique(np.concatenate([[k * rh, k * rh + 3.0, (k + 1) * rh - 3.0] + list(np.linspace(k * rh + 3.0, (k + 1) * rh - 3.0, 20)) for k in range(rows)]))
    ss = np.linspace(0.0, 1.0, 380)
    base = np.array([pk(PANEL, 0.05) for _ in range(rows * 6)]).reshape(rows, 6, 3)
    shift = R.uniform(0, 1, rows)
    cu, cw = crest_frame()
    pale = hexc("#c9a276")

    def P(Sx, Wx):
        U = side_u(Wx, -1) + (side_u(Wx, 1) - side_u(Wx, -1)) * Sx
        return np.stack([PM.XC + U * math.cos(RL) - Wx * math.sin(RL), np.full_like(U, ZC + BULK), PM.HC + U * math.sin(RL) + Wx * math.cos(RL)], -1)

    def C(Sx, Wx):
        U = side_u(Wx, -1) + (side_u(Wx, 1) - side_u(Wx, -1)) * Sx
        k = np.clip((Wx / rh).astype(int), 0, rows - 1)
        f = Wx / rh - k
        j = np.clip(((U + HW) / 640.0 + shift[k]).astype(int), 0, 5)
        c = base[k, j] * (0.9 + 0.2 * B.fbm(U / 230.0 + 3.0 * k, Wx / 26.0, 3, 21))[..., None]
        butt = np.abs(((U + HW) / 640.0 + shift[k]) % 1.0 - 0.5) > 0.494
        joint = (f < 0.045) | (f > 0.955) | butt
        sd = K._poly_sd((U - cu) / CREST_S, (Wx - cw) / CREST_S, SHIELD)[0] * CREST_S
        inside = np.clip(sd / 3.0 + 0.5, 0, 1)[..., None]
        c = c * (1 - inside) + (pale * (0.96 + 0.08 * B.fbm(U / 200.0, Wx / 24.0, 3, 5))[..., None]) * inside
        rim = (np.abs(sd) < 4.5)[..., None]                               # the line of dust and old varnish round where it hung
        c = np.where(rim, c * 0.72, c)
        return np.where(joint[..., None], c * 0.42, c)
    sheet(mb("wood"), P, ss, ws, C)
    for (uu, vv) in ((-150, 150), (150, 150), (-150, 400), (150, 400)):   # its four screw holes
        p = H(cu + uu * CREST_S, BULK - 1.5, cw + vv * CREST_S)
        A.box(mb("dark"), p, (15, 3, 15), hexc("#120e0c"))
    w = mb("wood")
    for u in (-HW + 150, -440.0, cu - 175.0, cu + 175.0, 430.0, 700.0):   # its posts, upright in the hull and so leaning
        hslab(w, u, u + 36, BULK - 16, BULK, 0, WH - 10, pk(RIBC))
    hslab(w, -HW - 50, HW + 50, BULK - 44, BULK, WH - 80, WH, pk(RIBC))   # the beam along its head
    # two planks sprung in the crash, patched with new boards nailed on LEVEL (the crew's work: level against the lean)
    for (x0, h0, ww) in ((30.0, 560.0, 220.0), (560.0, 520.0, 200.0)):
        wbox(w, x0, BULK - 12, x0 + ww, BULK - 2, h0, h0 + 52, pk(FRESH))
        for xx in (x0 + 14, x0 + ww - 14):
            wbox(mb("metal"), xx - 4, BULK - 15, xx + 4, BULK - 12, h0 + 22, h0 + 30, hexc("#2a2a2e"))
    # over it: the deckhead in section, the poop deck's planks broken off ragged forward (above every frame: plain)
    for u in np.arange(-HW - 80, HW + 60, 64.0):
        # (the scale pass: each plank ran 30 to 230 past the bulkhead on a draw of its own, a row of black teeth against
        # the rock. They broke together: one edge that wanders, each end a little off its neighbour's, split at a slant)
        q = R.uniform(30, 230)
        e0 = 105.0 + 34.0 * math.sin(u / 310.0 + 0.8) + 0.14 * (q - 130.0)
        w.add([H(uu, vv, ww) for ww in (WH + 30, WH + 54) for (uu, vv) in ((u + 1, BULK - 60), (u + 63, BULK - 60), (u + 63, BULK + e0 - 9), (u + 1, BULK + e0 + 9))],
              pk(K.SILVER) * 0.8, quads=BOXQ)
    hslab(w, -HW - 80, HW + 60, BULK - 60, BULK + 20, WH, WH + 30, pk(SECTION))
    # the heavy deck beam overhead and its knees (the lamp hangs from it)
    vb = 430.0
    hslab(w, side_u(WH - 90, -1, 30), side_u(WH - 90, 1), vb - 40, vb + 40, WH - 95, WH, pk(RIBC))
    for sgn in (-1, 1):
        for k in range(12):                                               # (the scale pass: one curved timber, not twelve steps)
            t0, t1 = k / 12.0, (k + 1) / 12.0
            lo_, hi_ = WH - 95 - 300 * t1, WH - 95 - 300 * t0
            in_ = [-24.0 - 196.0 * (1 - t) ** 1.7 for t in (t1, t0)]
            w.add([H(side_u(ww, sgn, dd), vv, ww) for vv in (vb - 22, vb + 22) for (ww, dd) in ((lo_, in_[0]), (lo_, 0.0), (hi_, 0.0), (hi_, in_[1]))],
                  hexc(RIBC[0]), quads=BOXQ)
    for _ in range(10):
        pk(RIBC)                                       # (the first final's knees, five steps a side, drew these from R)


# --------------------------------------------------------------------------- the map table (front piece 11), her chair
def build_table():
    P11 = PIECE["table"]
    w, cl, mt = mb("wood", P11), mb("cloth", P11), mb("metal", P11)
    X0, V0, X1, V1 = PM.TABLE
    TH = PM.TABLE_H
    for k in range(3):                                                    # the top: three boards
        v0 = V0 + (V1 - V0) * k / 3
        wbox(w, X0, v0 + 1.5, X1, v0 + (V1 - V0) / 3 - 1.5, TH - 34, TH, pk(TABLEW))
    wbox(w, X0 + 30, V0 + 30, X1 - 30, V1 - 30, TH - 110, TH - 34, pk(TABLEW) * 0.85)
    for (lx, lv) in ((X0 + 45, V0 + 45), (X1 - 45, V0 + 45), (X0 + 45, V1 - 45), (X1 - 45, V1 - 45)):
        wedge = 16.0 if lx < 0 else 0.0
        B.lathe(w, [(34, wedge), (27, wedge + 40), (23, TH - 120), (30, TH - 40)], tuple(Wp(lx, lv)), pk(TABLEW) * 0.85, segs=8)
        if wedge:                                                         # the wedges under its west legs: fresh, pale
            w.add([Wp(lx - 62, lv - 34, 0), Wp(lx + 54, lv - 34, 0), Wp(lx + 54, lv + 34, 0), Wp(lx - 62, lv + 34, 0),
                   Wp(lx - 62, lv - 34, 4), Wp(lx + 54, lv - 34, wedge + 3), Wp(lx + 54, lv + 34, wedge + 3), Wp(lx - 62, lv + 34, 4)], pk(FRESH), quads=BOXQ)
    # THE MAP: vellum pinned at its corners with ship's tacks, its edges curled between them
    MX0, MV0, MX1, MV1 = X0 + 26, V0 + 30, X1 - 150, V1 - 22
    vel = hexc(VELLUM)
    OLD = ARGS["city"] <= 0          # the third pass's map (with --curl 13 --cfall 16): its ink, pins and tacks at fixed heights

    def lift(Xm, Vm):
        ex = np.minimum(Xm - MX0, MX1 - Xm)
        ev = np.minimum(Vm - MV0, MV1 - Vm)
        mid_x = np.sin(np.pi * np.clip((Xm - MX0) / (MX1 - MX0), 0.0, 1.0)) ** 0.5
        mid_v = np.sin(np.pi * np.clip((Vm - MV0) / (MV1 - MV0), 0.0, 1.0)) ** 0.5
        c = ARGS["curl"]
        return c * np.exp(-ev / ARGS["cfall"]) * mid_x + c * np.exp(-ex / ARGS["cfall"]) * mid_v

    def on_map(x, v, h_old, dz):
        """A point on the vellum: the old fixed height, or ``dz`` over the curled sheet (the curl lifts its edges)."""
        return Wp(x, v, h_old) if OLD else Wp(x, v, TH + 1.2 + float(lift(x, v)) + dz)

    def MPt(Xm, Vm):
        return np.stack([Xm, Vm + ZC, TH + 1.2 + lift(Xm, Vm)], -1)

    def MC(Xm, Vm):
        ex = np.minimum(np.minimum(Xm - MX0, MX1 - Xm), np.minimum(Vm - MV0, MV1 - Vm))
        return vel * (0.9 + 0.12 * B.fbm(Xm / 120.0, Vm / 120.0, 3, 3) - 0.1 * np.exp(-ex / 10.0))[..., None]
    sheet(cl, MPt, np.linspace(MX0, MX1, 40), np.linspace(MV0, MV1, 28), MC)
    for (px, pv) in ((MX0 + 9, MV0 + 9), (MX1 - 9, MV0 + 9), (MX0 + 9, MV1 - 9), (MX1 - 9, MV1 - 9)):
        BB.cylinder(mt, tuple(on_map(px, pv, TH + 1, -3.0)), 8, 4, hexc("#2c2c30"), segs=8)
    zi = TH + 3.0
    # Burmecia, in blue-grey: its wall, and the scalloped roofs inside it
    cxm, cvm = MX0 + (MX1 - MX0) * 0.27, MV0 + (MV1 - MV0) * 0.64
    blue, blue_d = hexc("#5f7890"), hexc("#44586c")
    ring = [(cxm + 78 * math.cos(a), cvm + 60 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 15)]
    for (a, b) in zip(ring[:-1], ring[1:]):
        tbox(cl, on_map(a[0], a[1], zi, 1.8), on_map(b[0], b[1], zi, 1.8), 7.0, 1.0, blue_d)
    if OLD:
        for (dx, dv, r) in ((-34, -20, 20), (4, -26, 22), (38, -14, 19), (-44, 12, 18), (-8, 8, 24), (30, 16, 20), (-20, 36, 17), (14, 40, 16)):
            arc = [Wp(cxm + dx + r * math.cos(a), cvm + dv + r * 0.9 * math.sin(a), zi + 0.6) for a in np.linspace(0, math.pi, 7)]
            fan(cl, arc, blue * R.uniform(0.9, 1.08))
    else:
        # THE CITY DRAWN STANDING (the fourth polish pass): a skyline of towers in elevation, the map's north their up,
        # inside the wall: each a plain shaft, a scalloped eave wider than it, and a tall pointed spire; the palace's the
        # tallest, in the middle, over the wall. Pointed, not round: eight rounded roofs on a foreshortened table read
        # as waves, and domes as a hill. One draw from R per tower, as the eight roofs drew: the stream after is the same.
        base = cvm - 44.0
        towers = ((-48, 9, 56), (-36, 10, 84), (-24, 10, 66), (-12, 11, 100), (0, 15, 132), (13, 11, 94), (25, 10, 72), (37, 9, 52))
        for k, (dx, tw, th) in enumerate(towers):
            col = blue * R.uniform(0.9, 1.08)
            dz = 2.0 + 0.1 * k
            xc, tb = cxm + dx, base + th * 0.58
            fan(cl, [on_map(xc - tw / 2, base, 0, dz), on_map(xc + tw / 2, base, 0, dz), on_map(xc + tw / 2, tb, 0, dz),
                     on_map(xc - tw / 2, tb, 0, dz)], col * 0.84)
            eave = [on_map(xc - tw * 0.8 + 1.6 * tw * (1 - math.cos(t)) / 2, tb - th * 0.04 + th * 0.1 * math.sin(t), 0, dz + 0.04)
                    for t in np.linspace(0, math.pi, 7)]
            fan(cl, eave, col * 0.62)
            fan(cl, [on_map(xc - tw * 0.6, tb + th * 0.03, 0, dz + 0.08), on_map(xc + tw * 0.6, tb + th * 0.03, 0, dz + 0.08),
                     on_map(xc, base + th, 0, dz + 0.08)], col * 0.62)
    # three march routes in red ink, converging on it; an arrowhead on each
    for s0, wig in ((0.05, 34.0), (0.5, -28.0), (0.98, 22.0)):
        p0 = np.array([MX0 + (MX1 - MX0) * (0.5 + 0.44 * s0), MV0 + 16.0 + 70.0 * s0 * s0])
        tgt = np.array([cxm + 74.0, cvm - 30.0 + 44.0 * s0])
        pts = []
        for t in np.linspace(0, 1, 9):
            p = p0 + (tgt - p0) * t + np.array([0.0, wig * math.sin(t * math.pi)])
            pts.append(on_map(p[0], p[1], zi + 1.0, 3.2))
        for a, b in zip(pts[:-1], pts[1:]):
            tbox(cl, a, b + (b - a) * 0.08, 16.0, 1.0, red_of(ARGS["red"], ARGS["grey"]))
        d = K.unit(pts[-1] - pts[-2])
        n = np.array([-d[1], d[0], 0.0])
        cl.add([pts[-1] + n * 17, pts[-1] - n * 17, pts[-1] + d * 30], red_of(ARGS["red"], ARGS["grey"]), tris=[(0, 1, 2)])
    # pins along the routes (no red among them: the red is the ink), a pair of dividers left lying
    for k, (fx, fv) in enumerate(((0.52, 0.2), (0.44, 0.38), (0.62, 0.48), (0.74, 0.3), (0.86, 0.5), (0.9, 0.22), (0.36, 0.5))):
        px, pv = MX0 + (MX1 - MX0) * fx, MV0 + (MV1 - MV0) * fv
        B.tube(mt, [on_map(px, pv, TH + 2, 0.8), on_map(px, pv, TH + 26, 24.8)], 2.4, hexc("#9a9aa0"), sides=4)
        BB.blob(cl, tuple(on_map(px, pv, TH + 29, 27.8)), (9, 9, 9), hexc(["#2f5f8f", "#e6e0d0", "#c59a3a", "#26262a"][k % 4]), R, lump=0.0)
    br = mb("brass", P11)
    hinge = on_map(MX1 - 120, MV0 + 150, TH + 9, 7.8)
    for tip in (on_map(MX1 - 60, MV0 + 60, TH + 5, 3.8), on_map(MX1 - 24, MV0 + 96, TH + 5, 3.8)):
        B.tube(br, [hinge, tip], [5.0, 2.5], pk(K.BRASS), sides=5)
    BB.cylinder(br, tuple(hinge - UP * 4), 8, 9, pk(K.BRASS), segs=8)
    # her chair behind the table's east half, facing the stern windows: plain, a leather seat
    CX, CV = CHAIR_X, V1 + 84.0
    # (the scale pass: its seat was 268 up, over the table's own underside and a person's hip; 186 now, its back 440)
    wbox(w, CX - 108, CV - 88, CX + 108, CV + 88, 154, 180, pk(TABLEW))
    wbox(mb("cloth", P11), CX - 92, CV - 76, CX + 92, CV + 70, 180, 186, hexc("#4c392c"))
    for (lx, lv) in ((CX - 90, CV - 70), (CX + 90, CV - 70), (CX - 90, CV + 70), (CX + 90, CV + 70)):
        wbox(w, lx - 14, lv - 14, lx + 14, lv + 14, 0, 440 if lv > CV else 154, pk(TABLEW) * 0.85)
    for h0 in (290, 376):
        wbox(w, CX - 90, CV + 62, CX + 90, CV + 78, h0, h0 + 50, pk(TABLEW))


# --------------------------------------------------------------------------- her bunk, fixed to the hull (tilted)
BUNK_LOW = 90.0


def build_bunk():
    w, cl = mb("wood"), mb("cloth")
    BX0, BV0, BX1, BV1 = PM.BUNK
    u_e = (BX1 - PM.XC) / math.cos(RL)
    u_w = side_u(300, -1)
    w_base = PM.hull_w_at(u_e, -10.0)
    w_books = w_base + 700
    w_base -= BUNK_LOW                                                                      # (the scale pass: its mattress was 320 up)
    hslab(w, u_w, u_e, BV0, BV0 + 30, w_base, w_base + 330, pk(PANEL_DARK) * 1.15)          # the lee board
    hslab(w, u_w, u_e, BV0 - 2, BV0 + 32, w_base + 330, w_base + 348, pk(RIBC))            # its rail
    hslab(w, u_e - 30, u_e, BV0, BULK, w_base, w_base + 480, pk(PANEL_DARK) * 1.1)         # the foot board
    hslab(w, u_w, u_e, BV0 + 30, BULK, w_base + 230, w_base + 250, pk(TABLEW))              # the bed board
    # the mattress SHIMMED LEVEL: a stack of the crew's blocks under its low (west) end
    p_e = H(u_e - 40, BV0 + 120, w_base + 250)
    mat_h = float(p_e[2]) + 4
    west_x = float(H(u_w, BV0, w_base + 250)[0])
    low_h = float(H(u_w + 60, BV0, w_base + 250)[2])
    for k, hh in enumerate(np.arange(low_h, mat_h - 1, 28.0)):
        wbox(w, west_x + 24 + 8 * k, BV0 + 40, west_x + 150 + 60 * k, BV0 + 90, hh, min(hh + 26, mat_h), pk(FRESH))
    wbox(w, west_x + 20, BV0 + 38, p_e[0], BULK - 20, mat_h, mat_h + 10, pk(FRESH) * 0.9)   # a level board on the shims
    tick = pk(K.TICKING)
    wbox(cl, west_x + 20, BV0 + 40, p_e[0], BULK - 22, mat_h + 10, mat_h + 66, tick)
    # the grey blanket, tucked tight with military corners; a hand of sheet turned back; the pillow squared to it
    grey = hexc("#7b7e86")
    hx = west_x + 20 + 150
    wbox(cl, hx, BV0 + 36, p_e[0] + 4, BULK - 18, mat_h + 20, mat_h + 72, grey)
    wbox(cl, hx - 36, BV0 + 38, hx, BULK - 20, mat_h + 64, mat_h + 73, hexc("#dcd6c6"))
    for vv in (BV0 + 36, BULK - 20):                                                         # the corners' folds, drawn as a darker tuck
        cl.add([Wp(p_e[0] + 4.5, vv, mat_h + 20), Wp(p_e[0] + 4.5, vv + (60 if vv < BULK - 100 else -60), mat_h + 20), Wp(p_e[0] + 4.5, vv, mat_h + 72)],
               grey * 0.7, tris=[(0, 1, 2)])
    wbox(cl, west_x + 34, BV0 + 62, west_x + 150, BULK - 44, mat_h + 66, mat_h + 96, hexc("#e2dccc"))
    # the shelf over it (fixed, tilted): every book has slid to its low end and been left there
    sh_w = w_books
    hslab(w, u_w + 40, u_e, BULK - 112, BULK, sh_w, sh_w + 20, pk(TABLEW))
    hslab(w, u_w + 40, u_w + 56, BULK - 112, BULK, sh_w + 20, sh_w + 120, pk(TABLEW))       # its low end's stop
    bx = 0.0
    for k in range(9):
        th_, hgt = R.uniform(28, 46), R.uniform(120, 170)
        lean = 0.0 if k < 7 else (k - 6) * 26.0
        c = pk(K.BOOK_COVERS, 0.06)
        cl.add([H(u_w + 58 + bx + du + (lean if top else 0.0), vv, sh_w + 20 + (hgt if top else 0.0)) for top in (0, 1)
                for (du, vv) in ((0, BULK - 100), (th_, BULK - 100), (th_, BULK - 12), (0, BULK - 12))], c, quads=BOXQ)
        bx += th_ + 2 + (lean and 18.0)
    # her boots, squared to the deck, by the bunk's foot
    for k in range(2):
        wbox(mb("cloth"), BX1 + 34 + k * 74, BV0 - 118, BX1 + 88 + k * 74, BV0 - 22, 0, 60, hexc("#30261f"))
        wbox(mb("cloth"), BX1 + 36 + k * 74, BV0 - 70, BX1 + 86 + k * 74, BV0 - 22, 60, 170, hexc("#30261f"))
    # the lamp over the bunk: its chain hangs PLUMB from the leaning beam (unlit by day)
    lx, lv = -470.0, 430.0
    hook = Wp(lx, lv, up_at(lx, WH - 95))
    K.iron_lantern(mb, R, Wp(lx, lv, 560.0), size=74.0, hang=hook)
    B.tube(mb("metal"), [hook, Wp(lx, lv, 700.0)], 4.0, hexc("#2c2c30"), sides=4)
    # her coat on a peg on the bulkhead between her chair and the desk: it hangs plumb beside a post that leans
    K.cloak_on_peg(mb, np.random.default_rng(5), Wp(262.0, BULK - 16, 640.0), (0.0, -1.0), length=330.0, width=150.0, colours=[SLATE, "#454952"])
    # THE SWORD: one, oiled, on a rack with two pegs on the bulkhead over the bunk, level (hers, squared to the deck). The
    # plan's rack is on the west wall, which leans out of the canvas at that height: there it was a hilt at the picture's edge
    sx0, sx1, sh_ = -850.0, -590.0, 500.0
    wbox(w, sx0 - 20, BULK - 26, sx1 + 60, BULK - 14, sh_ - 34, sh_ + 34, pk(TABLEW) * 1.15)
    for xx in (sx0 + 40, sx1 - 10):
        wbox(w, xx - 9, BULK - 84, xx + 9, BULK - 26, sh_ - 14, sh_ + 4, pk(RIBC))
    a, b = Wp(sx0, BULK - 66, sh_ + 14), Wp(sx1, BULK - 66, sh_ + 14)
    K.timber(mb("brass"), [a, b], 30.0, 5.0, hexc(STEEL), up=np.array([0.0, -1.0, 0.25]), rng=R)       # the blade, its flat to the room
    hilt = Wp(sx1 + 92, BULK - 66, sh_ + 14)
    K.timber(w, [b, hilt], 18.0, 18.0, hexc("#3c2c22"), up=np.array([0.0, -1.0, 0.0]), rng=R)
    K.timber(mb("brass"), [b - UP * 42, b + UP * 42], 12.0, 14.0, pk(K.BRASS), up=np.array([0.0, 1.0, 0.0]), rng=R)   # the guard
    BB.blob(mb("brass"), tuple(hilt + np.array([8.0, 0, 0])), (14, 14, 14), pk(K.BRASS), R, lump=0.0)


# --------------------------------------------------------------------------- her writing desk, the box of her orders
def build_desk():
    w, mt = mb("wood"), mb("metal")
    DX0, DV0, DX1, DV1 = PM.DESK
    DT = 300.0
    for k in range(2):
        wbox(w, DX0, DV0 + k * 85 + 1, DX1, DV0 + (k + 1) * 85 - 1, DT - 30, DT, pk(TABLEW) * 1.1)
    wbox(w, DX0 + 10, DV0 + 20, DX0 + 120, DV1, 0, DT - 30, pk(TABLEW))                    # a pedestal of drawers
    for k in range(3):
        wbox(w, DX0 + 14, DV0 + 15, DX0 + 116, DV0 + 20, 22 + k * 85, 92 + k * 85, pk(TABLEW) * 1.25)
        wbox(mb("brass"), DX0 + 58, DV0 + 11, DX0 + 72, DV0 + 15, 52 + k * 85, 62 + k * 85, pk(K.BRASS) * 0.8)
    wbox(w, DX1 - 40, DV0 + 20, DX1 - 10, DV1, 0, DT - 30, pk(TABLEW))
    K.stool(mb, R, Wp(DX0 + 215, DV0 - 60, 0.0), height=180.0, r=58.0, colours=TABLEW)
    # THE BOX OF HER ORDERS: iron-bound, shut, a broken seal of red wax on its hasp
    OB = (DX0 + 150, DV0 + 36, DX0 + 340, DV0 + 150)
    wbox(w, OB[0], OB[1], OB[2], OB[3], DT, DT + 92, hexc("#5a3c2c"))
    wbox(w, OB[0] - 3, OB[1] - 3, OB[2] + 3, OB[3] + 3, DT + 92, DT + 116, hexc("#553828"))            # the lid
    for xx in (OB[0] + 26, OB[2] - 26):
        wbox(mt, xx - 8, OB[1] - 6, xx + 8, OB[3] + 6, DT, DT + 119, pk(K.IRON) * 1.2)
    for xx in (OB[0], OB[2]):
        wbox(mt, xx - 4, OB[1] - 5, xx + 4, OB[3] + 5, DT, DT + 118, pk(K.IRON) * 1.2)
    mx = (OB[0] + OB[2]) / 2
    wbox(mt, mx - 15, OB[1] - 8, mx + 15, OB[1] - 3, DT + 52, DT + 112, pk(K.IRON) * 1.4)             # the hasp
    red = red_of(ARGS["seal"], ARGS["sgrey"])
    wx = mb("wax")
    for (a0, a1, dx, dz) in ((0.5 * math.pi, 1.5 * math.pi, -2.5, 0.0), (-0.5 * math.pi, 0.5 * math.pi, 3.5, -6.0)):       # the seal, broken in two
        arc = [Wp(mx + dx + 21.0 * math.cos(a), OB[1] - 11.0, DT + 64 + dz + 21.0 * math.sin(a)) for a in np.linspace(a0, a1, 7)]
        fan(wx, arc[::-1], red)
    # the log, shut and squared to the desk's edge; an inkwell, a pen
    K.book(mb, R, Wp(DX0 + 70, DV0 + 80, DT), size=(150.0, 110.0, 34.0), cover="#3e4a5a")
    BB.cylinder(mt, tuple(Wp(DX0 + 40, DV1 - 40, DT)), 17, 30, hexc("#26262a"), segs=8)
    B.tube(mb("cloth"), [Wp(DX0 + 40, DV1 - 40, DT + 30), Wp(DX0 + 4, DV1 - 70, DT + 120)], 3.0, hexc("#e8e4d8"), sides=3)
    # a rack of rolled charts over it, and a lamp on a bracket, hanging true (unlit by day)
    for k in range(5):
        B.tube(mb("cloth"), [Wp(DX0 + 50 + k * 48, BULK - 26, 700 + 4 * (k % 2)), Wp(DX0 + 50 + k * 48, BULK - 150, 700 + 4 * (k % 2))], 20.0,
               pk([VELLUM, "#cbb890", "#d6c8a2"], 0.03), sides=7)
    wbox(w, DX0 + 16, BULK - 160, DX0 + 280, BULK - 18, 660, 676, pk(TABLEW))
    bl = Wp(DX1 - 70, BULK - 20, 640)
    B.tube(mt, [bl, bl + np.array([0, -110.0, 0]), bl + np.array([0, -110.0, -24.0])], 6.0, pk(K.IRON), sides=4)
    K.iron_lantern(mb, R, bl + np.array([0, -110.0, -150.0]), size=58.0, hang=bl + np.array([0, -110.0, -24.0]))


# --------------------------------------------------------------------------- the stove, the sword, the sea chest
STOVE_H = 310.0                     # its top (the scale pass: it was 414, over a person's shoulders, the kettle at the chin)


def build_stove():
    mt = mb("metal")
    SX0, SV0, SX1, SV1 = PM.STOVE
    scx, scv = (SX0 + SX1) / 2 + 20, (SV0 + SV1) / 2
    iron = pk(K.IRON) * 1.25
    wbox(mb("dressed"), SX0 + 6, SV0 - 4, SX1 + 70, SV1 + 4, 0, 20, hexc("#5a5f6a"))                 # the slate under it
    for (lx, lv) in ((scx - 70, scv - 90), (scx + 70, scv - 90), (scx - 70, scv + 90), (scx + 70, scv + 90)):
        wbox(mt, lx - 11, lv - 11, lx + 11, lv + 11, 20, 70, iron * 0.9)                              # its feet
    wbox(mt, scx - 88, scv - 108, scx + 88, scv + 108, 70, STOVE_H - 24, iron)                        # the firebox
    wbox(mt, scx - 100, scv - 120, scx + 100, scv + 120, STOVE_H - 24, STOVE_H, iron * 0.8)           # the top plate
    for hh in (84.0, STOVE_H - 64.0):                                                                 # its bands
        wbox(mt, scx - 91, scv - 111, scx + 91, scv + 111, hh, hh + 16, iron * 0.75)
    wbox(mt, scx + 88, scv - 58, scx + 96, scv + 58, 96, 236, iron * 0.7)                             # the door, its grate
    gl = mb("flame" if LAMPS else "dark")
    for hh in (124.0, 152.0, 180.0):
        wbox(gl, scx + 96, scv - 42, scx + 98, scv + 42, hh, hh + 13, hexc("#ff8a3a") * (ARGS["grate"] if LAMPS else 0.06))
    wbox(mt, scx + 96, scv - 6, scx + 106, scv + 6, 204, 222, pk(K.BRASS) * 0.7)                      # its latch
    B.lathe(mt, [(40, 0), (46, 18), (42, 52), (26, 66), (10, 70)], tuple(Wp(scx + 24, scv + 48, STOVE_H)), hexc("#4c4d54"), segs=12, close_top=True)   # a kettle
    B.tube(mt, [Wp(scx + 62, scv + 48, STOVE_H + 32), Wp(scx + 92, scv + 48, STOVE_H + 58)], [8.0, 5.0], hexc("#6e6f76"), sides=5)
    B.tube(mt, [Wp(scx - 4, scv + 48, STOVE_H + 60), Wp(scx + 24, scv + 48, STOVE_H + 92), Wp(scx + 52, scv + 48, STOVE_H + 60)], 3.5, hexc("#3a3a40"), sides=4)
    # the pipe: PLUMB, up through the leaning deckhead, the wall leaning away from it
    px_, pv_ = scx - 46, scv - 30
    dh = up_at(px_, WH)
    stood_in(lambda: K.stovepipe(mb, R, Wp(px_, pv_, 414), dh + 330 - 414, r=27.0, cowl=False, plume=0.0),
             lambda: K.stovepipe(mb, R, Wp(px_, pv_, STOVE_H), dh + 330 - STOVE_H, r=27.0, cowl=False, plume=0.0))
    BB.cylinder(mt, tuple(Wp(px_, pv_, dh - 46)), 50, 60, iron * 0.9, segs=10)                        # the collar at the deckhead
    # the coal scuttle
    B.lathe(mt, [(40, 0), (52, 110), (56, 124)], tuple(Wp(scx + 150, scv + 150, 0)), iron, segs=10)
    BB.blob(mb("dark"), tuple(Wp(scx + 150, scv + 150, 112)), (44, 44, 16), hexc("#141416"), R, lump=0.4)
    return Wp(scx + 170, scv, 130.0), (scx + 210.0, scv - 230.0 + ZC)


def build_rack_chest():
    w, mt = mb("wood"), mb("metal")
    # the sea chest at the front-left, squared to the deck; her helmet on it, no plume
    CX0, CV0, CX1, CV1 = PM.CHEST
    P12 = PIECE["chest"]
    wc, mtc = mb("wood", P12), mb("metal", P12)
    wbox(wc, CX0 + 20, CV0 + 5, CX1, CV1 - 5, 0, 150, hexc("#5a3e2e"))
    wbox(wc, CX0 + 15, CV0, CX1 + 5, CV1, 150, 174, hexc("#64462f"))
    for xx in (CX0 + 44, CX1 - 22):
        wbox(mtc, xx - 7, CV0 - 2, xx + 7, CV1 + 2, 0, 177, pk(K.IRON) * 1.2)
    K.tarred_rope(mb, R, Wp(CX1 + 2, CV0 + 36, 112), Wp(CX1 + 2, CV1 - 36, 112), sag=0.3, r=6.0, piece=P12)
    hc = Wp((CX0 + CX1) / 2 + 10, (CV0 + CV1) / 2, 174)
    if ARGS["helm"] <= 0:                          # the art pass's helmet: a dark dome with a comb, read in the game as a kettle
        B.lathe(mb("clay", P12), [(50, 0), (53, 8), (47, 44), (33, 72), (7, 86), (0.5, 88)], tuple(hc), hexc("#3a3e46"), segs=12)
        wbox(mb("clay", P12), hc[0] - 4, hc[1] - ZC - 50, hc[0] + 4, hc[1] - ZC + 50, 174 + 60, 174 + 96, hexc("#33363d"))      # its comb
        return
    # (the third polish pass) her helmet, not a second kettle: steel paler than the stove's iron, a flared rim, a dark T
    # of eye slit and face opening toward the stern (the camera), the comb laid flat over the crown. No draws from R.
    steel = hexc("#8e8a86") * ARGS["helm"]
    prof = [(57, 0), (55, 5), (49, 13), (48, 44), (34, 72), (7, 86), (0.5, 88)]
    B.lathe(mtc, prof, tuple(hc), steel, segs=16)
    slit = hexc("#121316")
    eye = [hc + np.array([49.0 * math.cos(t), 49.0 * math.sin(t), 46.0]) for t in np.radians(np.linspace(-130, -50, 9))]
    B.tube(mtc, eye, 5.5, slit, sides=6)                                                                    # the eye slit
    B.tube(mtc, [hc + np.array([0.0, -49.0, 44.0]), hc + np.array([0.0, -49.5, 28.0]), hc + np.array([0.0, -50.0, 14.0])],
           6.5, slit, sides=6)                                                                              # the face opening
    arc_ = [(41, 58), (34, 72), (20, 81), (7, 86)]
    crest = ([hc + np.array([0.0, -(r + 3.0), h + 1.0]) for (r, h) in arc_] + [hc + np.array([0.0, 0.0, 91.0])]
             + [hc + np.array([0.0, r + 3.0, h + 1.0]) for (r, h) in arc_[::-1] + [(48, 44)]])
    B.tube(mtc, crest, 6.0, steel * 0.8, sides=6)                                                           # the comb, flat over the crown


# --------------------------------------------------------------------------- the shell: seen by the light alone
def build_shell():
    sh = S.mb("vc", 0, camera=False)
    dark = hexc("#3a3430")
    hslab(sh, -HW - 260, HW + 260, STERN - 38, BULK + 700, WH + 70, WH + 90, dark)                   # the lid, over the poop's planks too (it stops at the
    #                                                                                                   glass: 260 of overhang took the windows' upper halves)
    hslab(sh, -HW - 260, HW + 260, BULK + 680, BULK + 700, -400, WH + 90, dark)                      # ... and closed behind them
    win_lo, win_hi = PM.WIN_W
    vg = STERN - 34.0                                                                                 # the glass's plane: a thin wall (6)
    edges = [-HW - 260]
    for uc in PM.WIN_U:
        edges += [uc - PM.WIN_HALF, uc + PM.WIN_HALF]
    edges.append(HW + 260)
    for u in np.arange(-HW - 260, HW + 260, 35.0):
        hslab(sh, u, u + 35, vg - 3, vg + 3, PM.hull_w_at(u + 17.5, STUB - 8.0), win_lo, dark)
    hslab(sh, -HW - 260, HW + 260, vg - 3, vg + 3, win_hi, WH + 80, dark)
    for a, b in zip(edges[0::2], edges[1::2]):
        hslab(sh, a, b, vg - 3, vg + 3, win_lo - 5, win_hi + 5, dark)
    rc = np.random.default_rng(77)
    mouths = []
    for k, uc in enumerate(PM.WIN_U):
        hslab(sh, uc - 8, uc + 8, vg - 3, vg + 3, win_lo, win_hi, dark)                               # the mullion
        for f in (1 / 3, 2 / 3):
            wq = win_lo + (win_hi - win_lo) * f
            hslab(sh, uc - PM.WIN_HALF, uc + PM.WIN_HALF, vg - 3, vg + 3, wq - 7, wq + 7, dark)       # the glazing bars
        for _c in range(3):                                                                           # every pane cracked
            u0, u1 = uc + rc.uniform(-PM.WIN_HALF, -20), uc + rc.uniform(20, PM.WIN_HALF)
            w0, w1 = rc.uniform(win_lo + 10, win_hi - 120), rc.uniform(win_lo + 120, win_hi - 10)
            if rc.uniform() < 0.5:
                w0, w1 = w1, w0
            p0, p1 = H(u0, vg, w0), H(u1, vg, w1)
            m_ = (p0 + p1) / 2 + EW * rc.uniform(-60, 60) + EU * rc.uniform(-30, 30)
            for a, b in ((p0, m_), (m_, p1)):
                ax = K.unit(b - a)
                cr = np.cross(ax, np.array([0.0, 1.0, 0.0])) * 7.5
                nn = np.array([0.0, 2.0, 0.0])
                sh.add([q + s1 * cr + s2 * nn for q in (a - ax * 4, b + ax * 4) for (s1, s2) in ((-1, -1), (1, -1), (1, 1), (-1, 1))], dark, quads=BOXQ)
        mouths.append([H(uc - PM.WIN_HALF, vg, win_lo), H(uc + PM.WIN_HALF, vg, win_lo), H(uc + PM.WIN_HALF, vg, win_hi), H(uc - PM.WIN_HALF, vg, win_hi)])
    for v in np.arange(STERN - 100, BULK + 80, 40.0):                                                 # the sides, whole
        if not in_door(v + 20):
            on_side(sh, 1, v, v + 40, -40, WH + 80, 20, 100, dark)
        else:
            on_side(sh, 1, v, v + 40, PM.DOOR_TOP, WH + 80, 20, 100, dark)
        if v < STERN + 400:
            on_side(sh, -1, v, v + 40, DECK_W - 60, WH + 80, 20, 100, dark)
    # THE YARD SOUTH OF THE STERN, DRAWN IN SHADE: a sheet just under the stub's top (below every ray that reaches a
    # window) from the stern out past the picture's foot; a soft light under it lights that ground by itself
    z = STUB - 12.0
    sh.add([(-2700, ZC + OUTER - 2400, z), (2700, ZC + OUTER - 2400, z), (2700, ZC + OUTER - 6, z), (-2700, ZC + OUTER - 6, z)], dark, quads=[(0, 1, 2, 3)])
    return mouths


def build_lights(stove_at):
    sd = K.sunlight(S, energy=5.8 * ARGS["sun"], lift=ARGS["lift"])
    win_lo, win_hi = PM.WIN_W
    cool, warm = (0.8, 0.88, 1.0), (1.0, 0.9, 0.8)
    for k, uc in enumerate(PM.WIN_U):                                       # the sky at each stern window
        c = H(uc, STERN - 34.0, (win_lo + win_hi) / 2)
        K.arch_light(S, f"SkyWin{k}", tuple(c), (0.0, 1.0), 2 * PM.WIN_HALF, (win_hi - win_lo) * 0.95, power=34.0 * ARGS["sky"], colour=cool, back=30.0)
    # the yard's daylight at the door (the cabin's own shade lies on the step: it is the sky's)
    K.arch_light(S, "Door", (PM.EAST_FOOT + 60.0, DV + ZC, 330.0), (-1.0, 0.0), 2 * DH, 600.0, power=55.0 * ARGS["door"], colour=(0.86, 0.92, 1.0), back=0.0)
    # the room's own level: warm, from under the lid; the missing stern wall, cool and weak; what the deck throws back up
    K.arch_light(S, "FillTop", (0.0, ZC + 40.0, 900.0), (0.0, 1.0), 1300.0, 900.0, power=0.0, colour=warm, back=0.0)       # (placed below: it shines down)
    _aim("FillTop", (0.0, ZC + 40.0, 860.0), (0.0, 0.12, -1.0), 300.0 * ARGS["top"])
    K.arch_light(S, "FillFront", (0.0, ZC + STERN - 30.0, 560.0), (0.0, 1.0), 1700.0, 700.0, power=120.0 * ARGS["front"], colour=cool, back=0.0)
    K.arch_light(S, "Bounce", (120.0, ZC - 330.0, 30.0), (0.0, 1.0), 1300.0, 420.0, power=0.0, colour=(0.84, 0.9, 1.0), back=0.0)
    _aim("Bounce", (120.0, ZC - 330.0, 30.0), (0.0, 0.25, 1.0), 130.0 * ARGS["bounce"])
    # the yard south of the stern, under its sheet: soft, cool, by itself
    K.arch_light(S, "OutFront", (0.0, ZC + OUTER - 600.0, STUB - 20.0), (0.0, 1.0), 3600.0, 1100.0, power=0.0, colour=(0.8, 0.86, 1.0), back=0.0)
    _aim("OutFront", (0.0, ZC + OUTER - 600.0, STUB - 20.0), (0.0, 0.0, -1.0), 520.0 * ARGS["out"])
    K.arch_light(S, "OutStub", (0.0, ZC + OUTER - 900.0, 20.0), (0.0, 1.0), 2400.0, 120.0, power=110.0 * ARGS["out"], colour=(1.0, 0.92, 0.84), back=0.0)
    if LAMPS:
        S.point("Stove", tuple(stove_at), colour=(1.0, 0.42, 0.14), power=46.0 * ARGS["stove"], radius=0.25)
    return sd


def _aim(name, pos, aim, power):
    """Turn a light made by kit.arch_light (which shines level) to shine along ``aim``, at ``pos``."""
    import bpy
    from mathutils import Vector
    ob = bpy.data.objects.get(name)
    if ob is None or not hasattr(ob, "data"):
        return
    ob.location = tuple(float(v) * B.SCALE for v in pos)
    ob.rotation_euler = Vector(tuple(-np.asarray(aim, float))).to_track_quat("Z", "Y").to_euler()
    ob.data.energy = power


def main():
    build_outside()
    build_deck()
    build_sides()
    stood_in(build_stern, build_stern_sawn)
    build_bulkhead()
    build_table()
    build_bunk()
    build_desk()
    stove_at, stove_foot = build_stove()
    build_rack_chest()
    mouths = build_shell()
    MATS = K.materials(warm=0.0)
    MATS.update(K.interior_materials())
    MATS["flame"] = A.mat_vc_emit(B, "flame", 2.2)
    # the lanterns are out: their horn panes dull (the kit's 'glass' shone cream in the first walk and read as lit)
    MATS["glass"] = B.mat_rough("glass", 6.0, 0.1, rough=0.85, bump=0.1)
    for key_ in [k_ for k_ in MBS if k_[0] == "glass"]:
        MBS[key_].C = [c * 0.45 for c in MBS[key_].C]
    weather.age(MATS, moss=0.0, lichen=0.0, cracks=0.0, grain=0.45)      # (at full strength the deck under the lamps was frayed)
    K.build(MBS, MATS)
    sd = build_lights(stove_at)
    # THE WINDOWS' BEAMS, as layers (art.py shaft, after every finish): the dust in each beam, from the glass to the deck.
    # They are how the picture shows five windows it cannot show: the FIFTH's beam is here too, as far as the east wall
    # it falls on. One depth for all: the deck's front edge (every walker is behind a beam or in it)
    spec = {}
    for k, q in enumerate(mouths):
        spec[f"beam{k}"] = K.shaft_spec(q, sd, length=1400.0 if k < 4 else 470.0, colour="#fff1da", gain=0.04 * ARGS["beam"], ref=60.0, edge=9.0, fade=30.0,
                                        streak=0.4, foot=(0.0, ZC + STERN + 30.0), seed=11 + k)
    (S.room.out / "shafts.json").write_text(json.dumps(spec, indent=1), encoding="utf-8")
    lights = {"stove": {"at": [float(v) for v in stove_at], "reach": [170.0, 430.0], "foot": [float(stove_foot[0]), float(stove_foot[1])]}}
    (S.room.out / "lights.json").write_text(json.dumps(lights, indent=1), encoding="utf-8")
    S.render()


main()

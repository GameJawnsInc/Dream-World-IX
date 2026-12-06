"""The room inside Vivi's house, built and rendered in Blender on its field's exact camera.

    blender -b -P studies/field-painting/vivi-house/bl_room.py -- [--res 100] [--spp 160] [--lamps 1] [--tag final]

Writes out/interior/render_<tag>.npz, as bl_scene.py does for the outside. Run ``cam_export.py --room room``
first. The ground plan is plan_room.py: where the wall, the door and each piece of furniture stand, which the
walkmesh is cut from too.

How the picture is staged. It is a cut-away, the way the game draws the village's huts from inside: the
front of the wall is sawn down to a low stub so the camera sees in over it, and the front of the roof is
missing. Missing to the CAMERA only. The whole front wall and roof are still there for the light (objects the
camera does not see but the sun does), with the door and the hat's two eye windows cut in them, so daylight
comes into the room the way it would: one bright arch from the doorway and two ovals from the eyes.

Positions are (east, north, up) in room coordinates: the room's centre at the origin, the door due south.
"""
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bl_lib as B
import bl_scene as S  # the outside: its materials, palettes, camera and render setup
import plan_room as R
from bl_lib import MB, hexc, pick, unit

OUT = HERE / "out" / "interior"
ARGS = S.ARGS
RNG = np.random.default_rng(31521)
UP = np.array([0.0, 0.0, 1.0])
RF, WH = R.R_FLOOR, R.WALL_H
ROOM = np.array([0.0, R.ZC, 0.0])          # room coordinates -> world

PIECE = {"front": 10, "hanging": 11}       # what a character can stand behind; finish.py cuts these out
SUN = unit(np.array([0.28, 0.74, -0.61]))  # the way sunlight travels: in through the door, a little eastward

WOOD_IN = ["#a8704f", "#b57c58", "#9a6646", "#c08a62", "#8f5e42", "#b0764e", "#a06a4a"]
WOOD_FLOOR = ["#b98363", "#a87456", "#c4906c", "#9c6a4e", "#b07a5a", "#cc9a76", "#a47052"]
QUILT = ["#b8483a", "#3f6a8a", "#d8b45a", "#5a8a5a", "#c97a3a", "#7a4a7a", "#e2d4bc"]
BOOKS = ["#8a3a2c", "#2f5a6a", "#b98a3a", "#4a6a3a", "#6a3a5a", "#c9b58a", "#3a3a52", "#a85a2a", "#d8cdb4"]
THATCH = ["#5a4034", "#6a4a3a", "#4c362c", "#74523e"]

MBS = {}


def mb(mat, piece=0):
    return MBS.setdefault((mat, piece), MB())


def W(v):
    """Room coordinates -> world."""
    return np.asarray(v, float) + ROOM


def box(m, c, L, Wd, lx, wy, tz, col, **kw):
    """A board or block: centre c, ``lx`` long along L, ``wy`` wide along Wd, ``tz`` thick along L x Wd."""
    L = unit(np.asarray(L, float))
    B.planks(m, W(np.asarray(c, float) - L * lx / 2.0), L, Wd, lx, wy, tz, col, rng=RNG, **kw)


def ring(r, h, a0, a1, n=48):
    a = np.linspace(a0, a1, n)
    return np.stack([np.cos(a) * r, np.sin(a) * r, np.full(n, float(h))], -1)


def from_south(th):
    """How far round the wall an angle is from the door, in radians (0 at the door, pi at the back)."""
    return np.abs(np.angle(np.exp(1j * (np.asarray(th, float) + math.pi / 2))))


BACK0, BACK1 = math.radians(-4.0), math.radians(184.0)      # the arc of wall the camera sees at full height


# --------------------------------------------------------------------------- the shell
def wall_height(th):
    """The sawn edge of the cut-away: a low stub across the front, climbing at the sides to the full wall."""
    a = from_south(th)
    rag = B.vnoise(np.asarray(th) * 11.0, np.zeros_like(a), 7)
    stub = 105.0 + 55.0 * rag
    t = np.clip((a - 1.0) / 0.5, 0, 1)
    ramp = 150.0 + (WH - 150.0) * t ** 1.5 + 70.0 * (rag - 0.5) * (t < 1)
    return np.where(a < 1.0, stub, np.minimum(ramp, WH + 12.0))


def build_floor():
    f = mb("wood")
    w = 112.0
    for n in np.arange(-RF + w / 2 - 20, RF, w):
        half = math.sqrt(max((RF + 14) ** 2 - n ** 2, 0.0))
        if half < 60:
            continue
        x = -half
        while x < half - 30:
            ln = min(RNG.uniform(430, 940), half - x)
            box(f, (x + ln / 2, n, -10), (1, 0, 0), (0, 1, 0), ln - 5, w - 5, 20, pick(RNG, WOOD_FLOOR, 1, 0.07)[0], segs=1)
            x += ln
    B.lathe(mb("stone"), [(0.5, -24), (RF + 60, -24)], W((0, 0, 0)), hexc("#1c1614"), segs=48)     # nothing shows through the gaps
    # the doorstep: one worn board across the doorway, and the sill under it
    box(f, (0, -RF - 62, -12), (1, 0, 0), (0, 1, 0), 2 * R.DOOR_HALF + 60, 150, 22, hexc("#c49a78"), segs=1)
    box(mb("wood", PIECE["front"]), (0, -RF + 6, 6), (1, 0, 0), (0, 1, 0), 2 * R.DOOR_HALF + 10, 44, 26, hexc("#7a5238"), segs=1)


def build_wall():
    n_st = 60
    th = (np.arange(n_st) + 0.5) * 2 * math.pi / n_st - math.pi / 2
    a = from_south(th)
    keep = a > math.asin((R.DOOR_HALF + 14) / RF)
    th, a = th[keep], a[keep]
    h = wall_height(th) + RNG.uniform(-8, 8, len(th))
    rad = np.stack([np.cos(th), np.sin(th), np.zeros(len(th))], -1)
    tg = np.stack([-np.sin(th), np.cos(th), np.zeros(len(th))], -1)
    width = 2 * math.pi * (RF + 22) / n_st * RNG.uniform(0.9, 0.985, len(th))
    blue = pick(RNG, S.PAINT_BLUE, len(th), 0.14)
    wood = pick(RNG, WOOD_IN, len(th), 0.09)
    col = np.where((a < 1.27)[:, None], blue, wood)             # the camera sees the outside of the front staves
    for sel, piece in ((a < math.pi / 2, PIECE["front"]), (a >= math.pi / 2, 0)):
        if sel.any():
            B.planks(mb("wood", piece), W(rad[sel] * (RF + 22) - UP * 20), UP, tg[sel], h[sel] + 20, width[sel], 44, col[sel],
                     segs=2, rng=RNG)
    # the dark outside of the wall, the plate along its top, and a rope dado as outside
    B.lathe(mb("stone"), [(RF + 46, -20), (RF + 46, WH)], W((0, 0, 0)), hexc("#241c1a"), segs=40, arc=(BACK0, BACK1))
    B.tube(mb("wood"), W(ring(RF + 12, WH + 6, BACK0, BACK1, 60)), 30, hexc("#6a4632"), sides=7, rng=RNG)
    B.rope(mb("wood"), W(ring(RF - 6, 410, BACK0 + 0.03, BACK1 - 0.03, 70)), 20, hexc("#b89858"), rng=RNG)
    # door posts, sawn off with the wall. The door leaf is left out, as the game's own cut-aways leave theirs.
    fr = mb("wood", PIECE["front"])
    for sx, hh in ((-1, 300.0), (1, 205.0)):
        B.tube(fr, W([(sx * (R.DOOR_HALF + 26), -RF + 4, -10), (sx * (R.DOOR_HALF + 28), -RF + 4, hh * 0.6),
                      (sx * (R.DOOR_HALF + 26), -RF + 4, hh)]), 36, hexc("#6a4632"), sides=8, rng=RNG)


def build_roof():
    prof = [(RF + 70, WH - 20), (RF * 0.82, 1150.0), (RF * 0.55, 1600.0), (RF * 0.3, 2100.0), (60.0, 2700.0)]
    B.lathe(mb("thatch"), prof, W((0, 0, 0)), hexc("#3a2a24"), segs=40, arc=(BACK0, BACK1))
    pr = np.array(prof)
    w = mb("wood")
    for th in np.linspace(BACK0 + 0.05, BACK1 - 0.05, 13):       # rafters
        pts = np.array([(math.cos(th) * (r - 34), math.sin(th) * (r - 34), h) for r, h in pr[:4]])
        sp = B.smooth_path(pts, 3)
        B.tube(w, W(sp), np.linspace(30, 20, len(sp)), pick(RNG, S.WOOD_DARK, 1)[0], sides=6, rng=RNG)
    for h in np.arange(WH + 70, 2100, 105.0):                    # battens the thatch is tied to
        r = float(np.interp(h, pr[:, 1], pr[:, 0])) - 22
        B.tube(w, W(ring(r, h, BACK0, BACK1, 44)), 10, pick(RNG, THATCH, 1, 0.08)[0] * 1.35, sides=5, cap=False, rng=RNG)
    # the collar beam across the hat, with the lantern and the drying herbs hung from it
    hp = mb("wood", PIECE["hanging"])
    y, hb = -50.0, 1150.0
    B.tube(hp, W([(-705, y, hb), (-240, y, hb + 14), (240, y, hb + 8), (705, y, hb)]), 29, hexc("#5a3a2c"), sides=8, rng=RNG)
    lx = 0.0
    hm = mb("metal", PIECE["hanging"])
    B.tube(hm, W([(lx, y, hb - 30), (lx, y, 850)]), 5, hexc("#2c2c30"), sides=4, rng=RNG)
    lc = W((lx, y, 690))
    B.lathe(hm, [(8, 150), (52, 132), (62, 118)], lc, hexc("#3a3a40"), segs=8)
    B.lathe(hm, [(54, 0), (58, 12), (42, 18)], lc, hexc("#3a3a40"), segs=8)
    B.lathe(mb("lamp", PIECE["hanging"]), [(42, 18), (52, 64), (50, 118)], lc, hexc("#ffc060"), segs=8)
    for a in np.linspace(0, 2 * math.pi, 4, endpoint=False) + 0.4:
        d = np.array([math.cos(a), math.sin(a), 0]) * 55
        B.tube(hm, [lc + d + UP * 14, lc + d + UP * 120], 5, hexc("#2c2c30"), sides=4, rng=RNG)
    for hx, drop, cols in ((-520, 150, S.LEAF), (-380, 190, ["#8a8a4a", "#a09a52", "#6f7a40"]), (400, 170, S.LEAF),
                           (545, 140, ["#b08a4a", "#9a7a3a", "#c9a85c"])):
        B.tube(hp, W([(hx, y, hb - 30), (hx, y, hb - drop)]), 3, hexc("#c9b58a"), sides=4, rng=RNG)
        B.leaf_cloud(mb("leaf", PIECE["hanging"]), RNG, W((hx, y, hb - drop - 70)), (44, 44, 80), 46, 46, cols, droop=1.3)


def build_light_shell():
    """What the camera does not see but the light does: the front of the wall above the sawn edge, with the
    door and the two eye windows open in it, and the front of the roof."""
    sh = MB()
    ths = np.linspace(BACK1, BACK0 + 2 * math.pi, 150)           # the front arc, west round by south to east
    hs = np.linspace(0, WH, 45)
    v = np.array([[(math.cos(t) * (RF + 24), math.sin(t) * (RF + 24), h) for h in hs] for t in ths])
    quads = []
    for i in range(len(ths) - 1):
        tm = (ths[i] + ths[i + 1]) / 2
        x = (RF + 24) * math.cos(tm)                             # east of the door's middle
        d = math.atan2(x, -(RF + 24) * math.sin(tm))             # angle round the wall from the door, signed
        for j in range(len(hs) - 1):
            hm = (hs[j] + hs[j + 1]) / 2
            door = abs(x) < R.DOOR_HALF and hm < 470 + 210 * math.cos(min(abs(x) / R.DOOR_HALF, 1) * math.pi / 2)
            eye = any(((d - e) * RF / 104.0) ** 2 + ((hm - 505.0) / 120.0) ** 2 < 1 for e in (-0.63, 0.63))
            if not (door or eye):
                quads.append((i * len(hs) + j, (i + 1) * len(hs) + j, (i + 1) * len(hs) + j + 1, i * len(hs) + j + 1))
    sh.add(W(v.reshape(-1, 3)), hexc("#3a2c26"), quads=quads)
    prof = [(RF + 150, WH - 44), (RF + 70, WH - 20), (RF * 0.82, 1150.0), (RF * 0.55, 1600.0), (RF * 0.3, 2100.0), (60.0, 2700.0)]
    B.lathe(sh, prof, W((0, 0, 0)), hexc("#3a2a24"), segs=40, arc=(BACK1, BACK0 + 2 * math.pi))
    B.lathe(sh, prof[:2], W((0, 0, 0)), hexc("#3a2a24"), segs=40, arc=(BACK0, BACK1))       # the brim round the back
    sh.build("light_shell", S.MATS["thatch"], camera=False)


# --------------------------------------------------------------------------- furniture
def build_stove():
    _k, x, n, _r = R.THINGS["stove"]
    m = mb("metal")
    B.lathe(mb("stone"), [(235, 0), (238, 16), (226, 24)], W((x, n, 0)), pick(RNG, S.STONE, 1)[0], segs=22, wobble=0.04, close_top=True)
    for a in np.linspace(0, 2 * math.pi, 12, endpoint=False):
        B.blobs(mb("stone"), W((x + math.cos(a) * 232, n + math.sin(a) * 232, 14)), (48, 36, 22), pick(RNG, S.STONE, 1, 0.1)[0], RNG, lump=0.2)
    iron = hexc("#35343a")
    for a in (0.5, 2.6, 4.7):
        B.tube(m, W([(x + math.cos(a) * 92, n + math.sin(a) * 92, 20), (x + math.cos(a) * 80, n + math.sin(a) * 80, 80)]), 15, iron, sides=6, rng=RNG)
    B.lathe(m, [(84, 70), (126, 100), (150, 190), (148, 300), (118, 392), (66, 420)], W((x, n, 0)), iron, segs=18)
    B.lathe(m, [(120, 392), (128, 404), (60, 428)], W((x, n, 0)), hexc("#45444a"), segs=18)
    door = math.atan2(-n - 100, -x)                              # the fire door faces the middle of the room
    B.lathe(mb("glow"), [(151, 178), (153, 232), (151, 286)], W((x, n, 0)), hexc("#ff9a3a"), segs=7, arc=(door - 0.3, door + 0.3))
    for hh in (170.0, 232.0, 294.0):
        B.tube(m, W(ring(154, hh, door - 0.36, door + 0.36, 8) + np.array([x, n, 0])), 7, hexc("#22222a"), sides=4, rng=RNG)
    for da in (-0.36, 0.0, 0.36):
        d = np.array([math.cos(door + da), math.sin(door + da), 0]) * 154
        B.tube(m, W([np.array([x, n, 170]) + d, np.array([x, n, 294]) + d]), 6, hexc("#22222a"), sides=4, rng=RNG)
    pipe = [(x, n, 415), (x, n, 760), (x - 30, n + 20, 1010), (x - 90, n + 70, 1320), (x - 120, n + 110, 1700)]
    B.tube(m, W(B.smooth_path(pipe, 4)), 50, hexc("#3c3b42"), sides=10, rng=RNG)
    B.lathe(m, [(46, 0), (62, 10), (66, 60), (40, 84), (16, 90)], W((x + 34, n - 30, 428)), hexc("#5a5c64"), segs=12)   # the kettle
    B.tube(m, W([(x + 96, n - 30, 470), (x + 126, n - 34, 505), (x + 150, n - 36, 512)]), [10, 8, 6], hexc("#5a5c64"), sides=5, rng=RNG)
    for i in range(5):                                           # split logs waiting on the hearth
        row, k = divmod(i, 3)
        c = np.array([x + 150 + k * 4, n - 150 + k * 70 + row * 35, 62 + row * 66])
        d = unit(np.array([0.92, 0.38, 0.0]) + RNG.normal(0, 0.04, 3) * np.array([1, 1, 0]))
        bk = pick(RNG, S.BARK, 1)[0]
        B.tube(mb("bark"), W([c - d * 60, c + d * 60, c + d * 62]), RNG.uniform(30, 37), np.array([bk, bk, hexc("#d2b08a")]), sides=7, rng=RNG)


def build_bookshelf():
    _k, x, n, hl, hw, deg = R.THINGS["bookshelf"]
    a = math.radians(deg)
    L, Wd = np.array([math.cos(a), math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0])    # Wd points at the wall
    c = np.array([x, n, 0.0])
    w = mb("wood")
    H = 660.0
    dark = hexc("#6a4632")
    box(w, c + Wd * (hw - 8) + UP * H / 2, L, UP, 2 * hl, H, 14, hexc("#4a3226"), segs=1)        # the back
    for s in (-1, 1):
        box(w, c + L * s * (hl - 12) + UP * H / 2, UP, Wd, H, 2 * hw, 24, dark, segs=1)
    shelves = [30.0, 190.0, 345.0, 495.0, 645.0]
    for hh in shelves:
        box(w, c + UP * hh, L, Wd, 2 * hl - 10, 2 * hw + 6, 22, pick(RNG, WOOD_IN, 1, 0.05)[0], segs=1)
    for si, hh in enumerate(shelves[:-1]):
        u = -hl + 34
        while u < hl - 40:
            kind = RNG.uniform()
            if kind < 0.72:                                      # a run of books
                bw = RNG.uniform(18, 40)
                bh = RNG.uniform(88, 132)
                lean = RNG.normal(0, 0.03) if RNG.uniform() < 0.85 else 0.22
                up2 = unit(UP + L * lean)
                box(mb("cloth"), c + L * u + UP * (hh + 11 + bh / 2) - Wd * RNG.uniform(4, 16), up2, Wd, bh, 2 * hw - 34, bw,
                    pick(RNG, BOOKS, 1, 0.08)[0], segs=1)
                u += bw + 3
            elif kind < 0.88:                                    # a jar or a flask
                r = RNG.uniform(22, 34)
                B.lathe(mb("clay"), [(r * 0.7, 0), (r, r * 0.6), (r, r * 1.6), (r * 0.5, r * 2.2), (r * 0.56, r * 2.5)],
                        W(c + L * (u + r) + UP * (hh + 11) - Wd * 10), pick(RNG, ["#6a8a8a", "#a8583a", "#7a8a5a", "#c9b58a"], 1, 0.08)[0], segs=10)
                u += 2 * r + 8
            else:
                u += RNG.uniform(30, 70)
    # on top: a stack of books and a small plant
    box(mb("cloth"), c - L * 80 + UP * (H + 22), L, Wd, 130, 86, 26, hexc("#8a3a2c"), segs=1)
    box(mb("cloth"), c - L * 74 + UP * (H + 46), L, Wd, 112, 80, 22, hexc("#2f5a6a"), segs=1)
    B.lathe(mb("clay"), [(34, 0), (46, 50), (40, 56)], W(c + L * 95 + UP * (H + 11)), hexc("#b5653f"), segs=10)
    B.leaf_cloud(mb("leaf"), RNG, W(c + L * 95 + UP * (H + 110)), (60, 60, 60), 40, 52, S.LEAF, droop=0.2)


def build_table():
    _k, x, n, r = R.THINGS["table"]
    w = mb("wood")
    B.lathe(w, [(70, 0), (46, 34), (38, 200), (76, 236)], W((x, n, 0)), hexc("#7a5238"), segs=12)
    B.lathe(w, [(r - 6, 236), (r, 246), (r, 262)], W((x, n, 0)), np.array([hexc("#8a5a40"), hexc("#a8704f"), hexc("#c08a62")]),
            segs=26, close_top=True)
    top = 262.0
    # the candle in its dish, a book left open, a stack, an inkpot and a mug
    cx, cn = x - 60, n + 40
    B.lathe(mb("metal"), [(46, 0), (52, 6), (40, 10)], W((cx, cn, top)), hexc("#8a7a4a"), segs=12)
    B.lathe(mb("paper"), [(15, 8), (15, 96), (11, 100)], W((cx, cn, top)), hexc("#efe6cf"), segs=8, close_top=True)
    B.blobs(mb("lamp"), W((cx, cn, top + 124)), (9, 9, 22), hexc("#ffd070"), RNG, lump=0.05)
    for s in (-1, 1):
        box(mb("paper"), (x + 60 + s * 30, n - 60, top + 9 + 2), unit((1, 0.25, s * 0.06)), (-0.25, 1, 0), 60, 84, 8, hexc("#efe6cf"), segs=1)
    box(mb("cloth"), (x + 60, n - 60, top + 3), unit((1, 0.25, 0)), (-0.25, 1, 0), 128, 92, 6, hexc("#6a3a5a"), segs=1)
    for i, cc in enumerate(("#2f5a6a", "#b98a3a", "#8a3a2c")):
        box(mb("cloth"), (x + 40 + 4 * i, n + 88, top + 12 + 24 * i), unit((1, -0.2 + 0.15 * i, 0)), unit((0.2, 1, 0)), 104 - 8 * i, 76, 22,
            hexc(cc), segs=1)
    B.lathe(mb("clay"), [(18, 0), (22, 10), (22, 30), (12, 36)], W((x - 100, n - 50, top)), hexc("#2a2a34"), segs=8)
    B.lathe(mb("clay"), [(22, 0), (26, 8), (26, 56), (28, 60)], W((x - 20, n - 112, top)), hexc("#c9b58a"), segs=10)
    # the stool, pulled a little way out
    sx, sn, sr = R.STOOL
    B.lathe(w, [(sr - 6, 158), (sr, 166), (sr, 182)], W((sx, sn, 0)), hexc("#b0764e"), segs=14, close_top=True)
    for a in (0.6, 2.7, 4.8):
        B.tube(w, W([(sx + math.cos(a) * 52, sn + math.sin(a) * 52, 0), (sx + math.cos(a) * 34, sn + math.sin(a) * 34, 160)]), 13,
               hexc("#7a5238"), sides=6, rng=RNG)


def build_bed():
    _k, x, n, hl, hw, deg = R.THINGS["bed"]
    a = math.radians(deg)
    L, Wd = np.array([math.cos(a), math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0])    # L runs foot to head
    c = np.array([x, n, 0.0])
    w = mb("wood")
    frame = hexc("#7a5238")
    for s in (-1, 1):
        box(w, c + Wd * s * (hw - 12) + UP * 96, L, UP, 2 * hl, 88, 26, frame, segs=1)           # side rails
    for end, hh in ((1, 330.0), (-1, 190.0)):                    # the headboard and the lower footboard
        box(w, c + L * end * (hl - 12) + UP * hh / 2, Wd, UP, 2 * hw, hh, 26, hexc("#8a5a40"), segs=1)
        for s in (-1, 1):
            B.tube(w, W([c + L * end * (hl - 12) + Wd * s * (hw - 6), c + L * end * (hl - 12) + Wd * s * (hw - 6) + UP * (hh + 40)]), 22,
                   frame, sides=7, rng=RNG)
            B.blobs(w, W(c + L * end * (hl - 12) + Wd * s * (hw - 6) + UP * (hh + 56)), (27, 27, 24), frame, RNG, lump=0.06)
    box(mb("cloth"), c + UP * 150, L, Wd, 2 * hl - 50, 2 * hw - 34, 70, hexc("#e2d8c4"), segs=1)   # the mattress
    # the quilt: squares of whatever cloth there was
    qn, qm = 5, 4
    lq, wq = (2 * hl - 190) / qn, (2 * hw - 16) / qm
    for i in range(qn):
        for j in range(qm):
            cc = c + L * (-hl + 40 + lq * (i + 0.5)) + Wd * (-hw + 8 + wq * (j + 0.5)) + UP * (190 + RNG.uniform(0, 4))
            box(mb("cloth"), cc, L, Wd, lq - 3, wq - 3, 10, pick(RNG, QUILT, 1, 0.07)[0], segs=1)
    cc = c + L * (-hl + 40 + lq * (np.arange(qn) + 0.5))[:, None] - Wd * (hw + 4) + UP * 140     # where it hangs over the room side
    B.planks(mb("cloth"), W(cc - L * (lq - 3) / 2), L, UP, lq - 3, 96, 8, pick(RNG, QUILT, qn, 0.07), rng=RNG)
    B.blobs(mb("cloth"), W(c + L * (hl - 110) + UP * 212), (96, 62, 30), hexc("#efe8d8"), RNG, lump=0.08)   # the pillow
    B.blobs(mb("cloth"), W(c + L * (hl - 250) - Wd * 20 + UP * 206), (60, 110, 20), hexc("#3f6a8a"), RNG, lump=0.12)   # a folded blanket


def build_chest():
    _k, x, n, hl, hw, deg = R.THINGS["chest"]
    a = math.radians(deg)
    L, Wd = np.array([math.cos(a), math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0])
    c = np.array([x, n, 0.0])
    w = mb("wood")
    box(w, c + UP * 66, L, Wd, 2 * hl, 2 * hw, 132, hexc("#8a5a40"), segs=1)
    lid = [c - L * hl + UP * 140, c + L * hl + UP * 140]
    B.tube(w, W(lid), hw, hexc("#93624a"), sides=10, squash=0.42, rng=RNG)
    for s in (-0.62, 0.62):
        B.tube(mb("metal"), W([c + L * s * hl - L * 9 + UP * 142, c + L * s * hl + L * 9 + UP * 142]), hw + 4, hexc("#3a3a40"), sides=10, squash=0.44, rng=RNG)
        box(mb("metal"), c + L * s * hl + UP * 66, L, Wd, 18, 2 * hw + 6, 134, hexc("#3a3a40"), segs=1)
    B.blobs(mb("metal"), W(c - Wd * (hw + 4) + UP * 120), (16, 10, 20), hexc("#b8943a"), RNG, lump=0.05)


def build_west_side():
    w = mb("wood")
    # the wash tub, with a broom leaned in the corner behind it
    _k, x, n, r = R.THINGS["tub"]
    bc = np.array([hexc(c) for c in ("#8a5a40", "#93624a", "#9a6a55", "#93624a")])
    B.lathe(w, [(r - 14, 0), (r - 2, 70), (r, 150), (r - 4, 205)], W((x, n, 0)), bc, segs=16)
    B.lathe(mb("stone"), [(0.5, 150), (r - 8, 150)], W((x, n, 0)), hexc("#3a5a66"), segs=16)
    for hb in (48.0, 168.0):
        B.tube(mb("metal"), W(ring(r + 1, hb, 0, 2 * math.pi, 25) + np.array([x, n, 0])), 8, hexc("#3a3a40"), sides=5, cap=False, rng=RNG)
    bx, bn = x - 105, n + 150
    B.tube(w, W([(bx + 30, bn - 50, 20), (bx - 20, bn + 20, 620)]), 11, hexc("#b98a5c"), sides=6, rng=RNG)
    d = unit(np.array([50.0, -70.0, -600.0]))
    base = np.array([bx + 30, bn - 50, 130.0])
    k = 26
    off = RNG.normal(0, 15, (k, 3))
    B.planks(w, W(base + off), unit(d + RNG.normal(0, 0.1, (k, 3))), (1, 0, 0), RNG.uniform(105, 135, k), 9, 7, pick(RNG, ["#c9a85c", "#b89850"], k, 0.08), rng=RNG)
    # the big jar by the door, where the staff lives
    _k, x, n, r = R.THINGS["pot"]
    fr = mb("clay", PIECE["front"])
    B.lathe(fr, [(r * 0.62, 0), (r, 60), (r * 1.04, 130), (r * 0.8, 200), (r * 0.56, 232), (r * 0.66, 250)], W((x, n, 0)), hexc("#a8583a"), segs=14)
    fw = mb("wood", PIECE["front"])
    B.tube(fw, W([(x + 10, n, 60), (x + 34, n + 12, 420), (x + 60, n + 26, 760)]), [15, 14, 13], hexc("#7a5a4c"), sides=6, rng=RNG)
    B.tube(fw, W(B.smooth_path([(x + 60, n + 26, 760), (x + 74, n + 30, 850), (x + 30, n + 20, 905), (x - 18, n + 6, 860), (x + 4, n + 12, 800)], 4)),
           13, hexc("#7a5a4c"), sides=6, rng=RNG)
    B.blobs(mb("cap", PIECE["front"]), W((x + 28, n + 18, 848)), (24, 24, 24), hexc("#5ab0d0"), RNG, lump=0.06)        # the stone in the staff's crook
    B.tube(fw, W([(x - 30, n - 10, 60), (x - 70, n - 30, 520)]), 9, hexc("#c9b58a"), sides=5, rng=RNG)
    # pegs on the west wall: the spare hat and a coat
    th = math.radians(163.0)
    rad, tg = np.array([math.cos(th), math.sin(th), 0]), np.array([-math.sin(th), math.cos(th), 0])
    p = rad * (RF - 14)
    box(w, p + UP * 560, tg, UP, 330, 44, 16, hexc("#6a4632"), segs=1)
    for s in (-110.0, 0.0, 110.0):
        B.tube(w, W([p + tg * s + UP * 560, p + tg * s - rad * 46 + UP * 572]), 9, hexc("#8a5a40"), sides=5, rng=RNG)
    hat = p + tg * 110 - rad * 60 + UP * 520
    cl = mb("cloth")
    B.lathe(cl, [(150, 0), (120, 14), (70, 40), (52, 150), (30, 250), (8, 330)], W(hat), hexc("#c9a24a"), segs=14, wobble=0.1, seed=3)
    B.lathe(cl, [(71, 40), (73, 58)], W(hat), hexc("#6a4632"), segs=14)
    coat = p - tg * 60 - rad * 44
    B.blobs(cl, W(coat + UP * 400), (86, 34, 150), hexc("#4a6a9a"), RNG, lump=0.08)
    B.blobs(cl, W(coat + UP * 500), (60, 30, 44), hexc("#e2d8c4"), RNG, lump=0.08)
    # things pinned to the back wall: drawings, and a little shelf of keepsakes
    for (deg, hh, ww, hw_, cc) in ((52, 600, 96, 120, "#efe6cf"), (61, 520, 80, 64, "#e6d8b8"), (44, 500, 70, 90, "#efe6cf"),
                                    (122, 720, 110, 84, "#e6d8b8"), (134, 640, 76, 100, "#efe6cf")):
        t2 = math.radians(deg)
        rd, tt = np.array([math.cos(t2), math.sin(t2), 0]), np.array([-math.sin(t2), math.cos(t2), 0])
        box(mb("paper"), rd * (RF - 6) + UP * hh, unit(tt + UP * RNG.normal(0, 0.06)), UP, ww, hw_, 4, hexc(cc), segs=1)
    t2 = math.radians(33.0)
    rd, tt = np.array([math.cos(t2), math.sin(t2), 0]), np.array([-math.sin(t2), math.cos(t2), 0])
    sp = rd * (RF - 40)
    box(w, sp + UP * 640, tt, rd, 250, 70, 16, hexc("#8a5a40"), segs=1)
    for s, cc, rr in ((-80, "#6a8a8a", 24), (-20, "#b5653f", 30), (50, "#c9b58a", 20), (95, "#7a8a5a", 26)):
        B.lathe(mb("clay"), [(rr * 0.7, 0), (rr, rr * 0.7), (rr * 0.9, rr * 1.7), (rr * 0.5, rr * 2.2)], W(sp + tt * s + UP * 648), hexc(cc), segs=10)


def build_rug():
    x, n, r = R.RUG
    cl = mb("cloth")
    for r0, r1, cc in ((0.5, 70, "#d8b45a"), (70, 150, "#a8402f"), (150, 215, "#e2d4bc"), (215, 290, "#3f6a8a"), (290, r, "#a8402f")):
        B.lathe(cl, [(r0, 4), (r1, 4)], W((x, n, 0)), hexc(cc), segs=40)
    a = np.linspace(0, 2 * math.pi, 120, endpoint=False)
    base = np.stack([x + np.cos(a) * r, n + np.sin(a) * r, np.full(len(a), 4.0)], -1)
    d = np.stack([np.cos(a), np.sin(a), np.zeros(len(a))], -1)
    B.planks(cl, W(base), d, np.cross(UP, d), RNG.uniform(20, 34, len(a)), 9, 3, hexc("#e2d4bc"), rng=RNG)


# --------------------------------------------------------------------------- outside the cut
def build_outside():
    xs = np.arange(-4400, 4401, 100.0)
    ns = np.arange(-5200, 4201, 100.0)
    X, N = np.meshgrid(xs, ns)
    moss = B.fbm(X / 420.0 + 2, N / 420.0 + 9, 4, 3)
    yard = np.clip(1.0 - (np.hypot(X, N + 250) - 1500.0) / 500.0, 0, 1)
    bare = np.clip((B.fbm(X / 300.0 + 30, N / 300.0, 3, 8) - 0.5 + 0.35 * yard) * 5, 0, 1)[..., None]
    col = np.where((moss > 0.55)[..., None], hexc("#44542e"), hexc("#38462c")) * (1 - bare) + hexc("#946a58") * bare
    col = col * (1.0 - 0.72 * np.clip((np.hypot(X, N) - 1900.0) / 900.0, 0, 1))[..., None]        # the forest floor goes dark
    v = np.stack([X, N, np.full(X.shape, -26.0)], -1).reshape(-1, 3)
    Wn, Hn = len(xs), len(ns)
    idx = np.arange(Wn * Hn).reshape(Hn, Wn)
    q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
    mb("ground").add(W(v), col.reshape(-1, 3), quads=q, smooth=True)
    # the deck round the door, as outside
    nd = 30
    half = math.radians(84.0)
    a = -math.pi / 2 + np.linspace(-half, half, nd) + RNG.uniform(-0.012, 0.012, nd)
    rad = np.stack([np.cos(a), np.sin(a), np.zeros(nd)], -1)
    r0 = RF + 62
    ln = 400 + RNG.uniform(-70, 60, nd)
    step = 2 * half / (nd - 1)
    B.planks(mb("wood"), W(rad * r0 - UP * 16), rad, np.cross(UP, rad), ln, r0 * step * 0.93, 22, pick(RNG, S.WOOD_PLANK, nd, 0.1),
             taper=(r0 + ln) / r0, segs=2, rng=RNG)
    # grass beyond the deck and along the walls
    k = 26000
    x, n = RNG.uniform(-2900, 2900, k), RNG.uniform(-3600, 1600, k)
    r = np.hypot(x, n)
    ang = np.abs(np.angle(np.exp(1j * (np.arctan2(n, x) + math.pi / 2))))
    keep = (r > RF + 90) & ~((r < RF + 500) & (ang < half + 0.05)) & (B.fbm(x / 520.0, n / 520.0, 3, 21) > 0.36)
    x, n = x[keep], n[keep]
    per = 6
    T = len(x)
    aa = RNG.uniform(0, 2 * math.pi, (T, per))
    rr = RNG.uniform(0, 34, (T, per))
    bx, bn = (x[:, None] + np.cos(aa) * rr).ravel(), (n[:, None] + np.sin(aa) * rr).ravel()
    lean = np.stack([np.cos(aa).ravel(), np.sin(aa).ravel(), np.zeros(T * per)], -1) * RNG.uniform(0.25, 1.0, (T * per, 1))
    tone = np.repeat(pick(RNG, S.GRASS, T, 0.14), per, axis=0) * RNG.uniform(0.85, 1.12, (T * per, 1))
    B.blades(mb("grass"), W(np.stack([bx, bn, np.full(len(bx), -28.0)], -1)), lean, RNG.uniform(55, 120, T * per), RNG.uniform(8, 16, T * per), tone, RNG)
    # bushes against the walls either side, and the forest's dark behind everything
    rng = np.random.default_rng(88)
    for (bxx, bnn, s) in ((-1500, 250, 420), (-1750, -500, 360), (1500, 150, 430), (1800, -600, 350), (-1300, 950, 460), (1350, 1000, 470),
                          (-2200, 500, 520), (2300, 300, 520), (-1650, -1500, 300), (1700, -1700, 320)):
        B.leaf_cloud(mb("leaf_dark" if rng.uniform() < 0.6 else "leaf"), rng, W((bxx, bnn, s * 0.45)), (s * 1.2, s, s * 0.75), int(s * 0.9), 85,
                     S.LEAF_DARK + S.LEAF[:2], flower=(10, 13, S.PINK) if rng.uniform() < 0.4 else None)
    for (mx, mn, kk) in ((-1250, -1250, 5), (1180, -1380, 4), (420, -1560, 3), (-560, -1650, 4)):
        for _ in range(kk):
            px, pn = mx + rng.normal(0, 70), mn + rng.normal(0, 50)
            r1, h1 = rng.uniform(26, 48), rng.uniform(55, 105)
            B.lathe(mb("stone"), [(r1 * 0.3, 0), (r1 * 0.2, h1)], W((px, pn, -26)), hexc("#e2d4bc"), segs=8)
            B.lathe(mb("cap"), [(r1 * 0.9, h1 - 6), (r1, h1 + r1 * 0.08), (r1 * 0.8, h1 + r1 * 0.34), (r1 * 0.42, h1 + r1 * 0.6), (0.5, h1 + r1 * 0.7)],
                    W((px, pn, -26)), pick(rng, S.CAP, 1, 0.08)[0], segs=10)
    # the forest round the house: trunks, and foliage high and low, so no gap behind the roof is empty
    for i in range(26):
        ta = rng.uniform(0, 2 * math.pi)
        tr = rng.uniform(2300, 3500)
        if from_south(ta) < 0.9:
            continue                                             # not between the camera and the room
        base = np.array([math.cos(ta) * tr, math.sin(ta) * tr, -40.0])
        lean = rng.normal(0, 90, 2)
        r = rng.uniform(210, 330)
        pts = B.smooth_path([base, base + (lean[0] * 0.3, lean[1] * 0.3, 1100), base + (lean[0], lean[1], 2800),
                             base + (lean[0] * 1.8, lean[1] * 1.8, 5200)], 4)
        B.tube(mb("bark"), W(pts), r * np.linspace(1.5, 0.75, len(pts)), pick(rng, S.BARK, len(pts), 0.06) * 0.7, sides=10, rng=rng)
    for i in range(70):
        ta = rng.uniform(0, 2 * math.pi)
        tr = rng.uniform(1700, 3300)
        if from_south(ta) < 0.75:
            continue
        s2 = rng.uniform(380, 640)
        B.leaf_cloud(mb("leaf_dark"), rng, W((math.cos(ta) * tr, math.sin(ta) * tr, rng.uniform(300, 3600))), (s2 * 1.3, s2 * 1.1, s2 * 0.7),
                     int(s2 * 0.7), rng.uniform(90, 125), S.LEAF_DARK, droop=0.45)
    bd = MB()
    B.lathe(bd, [(4300, -300), (4300, 7000)], W((0, 0, 0)), (1, 1, 1), segs=40)
    dark = B.mat_backdrop("backdrop_dark")
    for nd_ in dark.node_tree.nodes:
        if nd_.type == "EMISSION":
            nd_.inputs["Strength"].default_value = 0.13
    bd.build("backdrop", dark, shadow=False)
    # leaves overhead outside, unseen: they dapple the yard. None over the way the sun comes in at the door.
    c = MB()
    for _ in range(90):
        gx, gn = rng.uniform(-3200, 3200), rng.uniform(-4600, -1000)
        if abs(gx) < 1500 and gn > -2700:
            continue
        h = rng.uniform(1500, 2600)
        ctr = np.array([gx, gn, 0.0]) - SUN * (h / -SUN[2])
        s2 = rng.uniform(240, 420)
        B.leaf_cloud(c, rng, W(ctr), (s2 * 1.25, s2 * 1.25, s2 * 0.5), int(rng.uniform(26, 44)), rng.uniform(190, 280), S.LEAF, droop=0.1)
    c.build("canopy", S.MATS["gobo"], camera=False)


# --------------------------------------------------------------------------- light
def setup_light(sc):
    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy = 9.5
    sun.color = (1.0, 0.84, 0.66)
    sun.angle = math.radians(1.2)
    ob = bpy.data.objects.new("Sun", sun)
    sc.collection.objects.link(ob)
    from mathutils import Vector
    ob.rotation_euler = Vector(-SUN).to_track_quat("Z", "Y").to_euler()
    w = bpy.data.worlds.new("World")
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (*hexc("#a4b0aa"), 1.0)
    bg.inputs["Strength"].default_value = 0.5
    sc.world = w
    # The room's own daylight. A cut-away has no front wall to the eye, and the eye expects to see into it:
    # one broad soft light high under the front of the roof, the colour of a shaded sky. Part of the plate.
    fill = bpy.data.lights.new("Fill", "AREA")
    fill.shape = "DISK"
    fill.size = 5.0
    fill.energy = float(ARGS.get("fill", 450.0))
    fill.color = (0.86, 0.9, 1.0)
    fo = bpy.data.objects.new("Fill", fill)
    pos = W((0, -330, 1380))                                     # up under the front of the roof
    fo.location = tuple(float(v) * B.SCALE for v in pos)
    fo.rotation_euler = Vector(tuple(pos - W((0, 250, 0)))).to_track_quat("Z", "Y").to_euler()
    fo.visible_camera = False
    sc.collection.objects.link(fo)
    if int(ARGS["lamps"]):
        _k, tx, tn, _r = R.THINGS["table"]
        _k, sx, sn, _r = R.THINGS["stove"]
        d = unit(np.array([-sx, -sn - 100, 0.0]))
        for name, pos, col, power, rad in (
                ("Candle", (tx - 60, tn + 40, 262 + 150), (1.0, 0.66, 0.3), 150.0, 0.25),
                ("Lantern", (0, -50, 640), (1.0, 0.64, 0.3), 260.0, 0.4),
                ("Fire", tuple(np.array([sx, sn, 232.0]) + d * 190), (1.0, 0.48, 0.2), 170.0, 0.5)):
            ld = bpy.data.lights.new(name, "POINT")
            ld.energy, ld.color, ld.shadow_soft_size = power, col, rad
            lo = bpy.data.objects.new(name, ld)
            lo.location = tuple(float(v) * B.SCALE for v in W(pos))
            sc.collection.objects.link(lo)


def main():
    sc = S.setup_scene()
    S.MATS.update({"cloth": B.mat_rough("cloth", 16.0, 0.14, rough=0.95, bump=0.25, bump_dist=0.01),
                   "paper": B.mat_rough("paper", 9.0, 0.08, rough=0.9, bump=0.1, bump_dist=0.01),
                   "thatch": B.mat_rough("thatch", 7.0, 0.4, rough=0.95, bump=0.9)})
    build_floor()
    build_wall()
    build_roof()
    build_stove()
    build_bookshelf()
    build_table()
    build_bed()
    build_chest()
    build_west_side()
    build_rug()
    build_outside()
    for (mat, piece), m in MBS.items():
        m.build(f"{mat}_{piece}", S.MATS[mat], pass_index=piece)
    build_light_shell()
    S.CAM = json.loads((OUT / "cam.json").read_text(encoding="utf-8"))
    S.setup_camera(sc)
    setup_light(sc)
    S.setup_render(sc)
    S.render_and_save(sc, OUT)


if __name__ == "__main__":
    main()

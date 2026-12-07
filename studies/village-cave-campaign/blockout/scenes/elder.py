"""HM_ELDER (31604) -- the Elder's house, blocked out in Blender on the field's exact camera.

    blender -b -P studies/village-cave-campaign/blockout/scenes/elder.py -- [--spp 32] [--res 100]

(run.py does this with the right steps around it). Reads out/elder/cam.json and out/elder/plan.npz.

A CUT-AWAY round room, staged the way Vivi's room is (studies/field-painting/vivi-house/bl_room.py): the
front of the wall is sawn to a low stub so the camera sees in over it (front piece 10), and the front half
of the wall and the hat roof are still there for the LIGHT only (camera-invisible), with the doorway open
in them, so the late sun comes in through the door as one bright shaft. What is here, round the wall:

  - the door due south (toward the camera): sawn door posts, a sill, a worn doorstep and a little deck
  - east: the Elder's cot along the wall
  - the back wall: bookshelves either side of a big ROUND WINDOW (a dusk-sky pane, a soft light in)
  - west-back: the desk heaped with maps and a lit candle, a chair behind it (front piece 14)
  - west: a round stone hearth, COLD -- ash, charred logs, a pot hung cold on a tripod (front piece 13)
  - mid-floor, on a round rug: the empty carved CRADLE on its stand, where the lamp-stone rests (front piece 12)
  - overhead: the collar beam with a dark lantern (east of the window, off the cradle) and drying herbs (front piece 11)

Room coordinates (east, north of the room's centre) come from plans/elder.py; up is world units.
"""
import math
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bl_block as B  # noqa: E402
from bl_block import PAL, hexc, pick  # noqa: E402

S = B.Stage("elder")
RNG = S.rng
PM = S.room.plan()                         # the plan module: its constants (ZC, R, DESK, ...)
ZC, R, DOOR_HALF = PM.ZC, PM.R, PM.DOOR_HALF
WH = 880.0                                 # wall height, as Vivi's room
PIECE = {"front": 10, "hanging": 11, "cradle": 12, "hearth": 13, "desk": 14}

WOOD_IN = ["#a8704f", "#b57c58", "#9a6646", "#c08a62", "#8f5e42", "#b0764e", "#a06a4a"]
WOOD_FLOOR = ["#b98363", "#a87456", "#c4906c", "#9c6a4e", "#b07a5a", "#cc9a76", "#a47052"]
BOOKS = ["#8a3a2c", "#2f5a6a", "#b98a3a", "#4a6a3a", "#6a3a5a", "#c9b58a", "#3a3a52", "#a85a2a", "#d8cdb4"]
PAPER = ["#efe6cf", "#e6d8b8", "#d9c9a3", "#efe2c4"]
ROOF_IN = "#3c3240"                        # the underside of the hat


def Wp(x, n, up=0.0):
    """Room coordinates -> world (east, north, up)."""
    return (float(x), float(n) + ZC, float(up))


def polar(deg, r):
    a = math.radians(deg)
    return (r * math.cos(a), r * math.sin(a))


def from_south(th):
    """How far round the wall an angle (radians, 0 = east) is from the door: 0 at the door, pi at the back."""
    return abs(math.atan2(math.sin(th + math.pi / 2), math.cos(th + math.pi / 2)))


BACK0, BACK1 = math.radians(-4.0), math.radians(184.0)      # the arc of wall the camera sees whole


def wall_height(th):
    """The sawn edge of the cut-away: a low stub across the front, climbing at the sides to the full wall."""
    a = from_south(th)
    rag = 0.5 + 0.5 * math.sin(th * 11.0) * math.cos(th * 7.0)
    if a < 1.0:
        return 110.0 + 50.0 * rag
    t = min((a - 1.0) / 0.5, 1.0)
    return min(150.0 + (WH - 150.0) * t ** 1.5 + (60.0 * (rag - 0.5) if t < 1 else 0.0), WH + 12.0)


# --------------------------------------------------------------------------- outside the cut
def build_outside():
    """Flat ground round the house (dirt yard by the door, grass beyond, darkening), a little deck at the door,
    bushes and a dark wood behind -- all that shows round the hat and below the stub."""
    xs = np.arange(-4400, 4401, 100.0)
    ns = np.arange(-5200, 4201, 100.0)
    X, N = np.meshgrid(xs, ns)
    yard = np.clip(1.0 - (np.hypot(X, N + 700) - 900.0) / 600.0, 0, 1)[..., None]
    mott = (0.5 + 0.5 * np.sin(X / 170.0 + np.cos(N / 230.0) * 2.0))[..., None]
    grass = hexc(PAL["grass"][0]) * (1 - mott) + hexc(PAL["grass"][2]) * mott
    col = grass * (1 - yard) + hexc(PAL["dirt"][1]) * yard
    col = col * (1.0 - 0.6 * np.clip((np.hypot(X, N) - 2000.0) / 1200.0, 0, 1))[..., None]
    v = np.stack([X, N + ZC, np.full(X.shape, -26.0)], -1).reshape(-1, 3)
    nx = len(xs)
    ii, jj = np.meshgrid(np.arange(len(ns) - 1), np.arange(nx - 1), indexing="ij")
    a = (ii * nx + jj).ravel()
    S.mb().add(v, col.reshape(-1, 3), quads=np.stack([a, a + 1, a + nx + 1, a + nx], -1))
    # the deck round the door: boards radiating from the wall
    deck = S.mb()
    for k in range(26):
        th = math.radians(-90.0 + (k - 12.5) * 6.2)
        r0, ln = R + 60, 380 + RNG.uniform(-60, 50)
        c = polar(math.degrees(th), r0 + ln / 2)
        B.box(deck, Wp(c[0], c[1], -30), (ln, 2 * math.pi * (r0 + ln / 2) / 58 * 0.9, 20),
              pick(RNG, PAL["wood"]), yaw_deg=math.degrees(th))
    # bushes against the wall either side, and the wood behind the house
    for (bx, bn, s) in ((-1450, 150, 380), (-1700, -500, 330), (1450, 100, 400), (1750, -600, 340),
                        (-1300, 900, 440), (1300, 950, 450), (-1250, -1300, 280), (1300, -1350, 300)):
        B.blob(S.mb(), Wp(bx, bn, s * 0.4), (s * 1.2, s, s * 0.7), pick(RNG, PAL["leaf"] + PAL["leaf_dark"]), RNG)
    trunk, leaf = S.mb(), S.mb()
    for _ in range(140):
        th = RNG.uniform(0, 2 * math.pi)
        if from_south(th) < 0.95:
            continue
        r = RNG.uniform(1900, 4200)
        x, n = r * math.cos(th), r * math.sin(th)
        if RNG.uniform() < 0.6:
            B.pine((trunk, leaf), Wp(x, n, -26), RNG.uniform(2200, 3600), RNG.uniform(300, 460), RNG)
        else:
            B.tree((trunk, leaf), Wp(x, n, -26), RNG.uniform(1600, 2600), RNG.uniform(380, 560), RNG, pal_leaf="leaf_dark")


# --------------------------------------------------------------------------- the shell
def build_floor():
    f = S.mb()
    w = 112.0
    for n in np.arange(-R + w / 2 - 20, R, w):
        half = math.sqrt(max((R + 14) ** 2 - n ** 2, 0.0))
        if half < 60:
            continue
        x = -half
        while x < half - 30:
            ln = min(RNG.uniform(430, 940), half - x)
            B.box(f, Wp(x + ln / 2, n, -20), (ln - 6, w - 6, 20), pick(RNG, WOOD_FLOOR, 1, 0.07))
            x += ln
    B.lathe(S.mb(), [(0.5, -24), (R + 60, -24)], Wp(0, 0), hexc("#1c1614"), segs=48)      # nothing shows through
    # the doorstep: one worn board across the doorway, the sill under the door (front piece), a mat inside
    B.box(f, Wp(0, -R - 70, -22), (2 * DOOR_HALF + 60, 150, 22), hexc("#c49a78"))
    B.box(S.mb("vc", PIECE["front"]), Wp(0, -R + 6, -4), (2 * DOOR_HALF + 10, 44, 26), hexc("#7a5238"))
    B.box(f, Wp(0, -R + 160, 0), (300, 170, 6), hexc("#7a3a30"))
    B.box(f, Wp(0, -R + 160, 1), (250, 120, 6), hexc("#b8783a"))


def build_wall():
    n_st = 64
    win_r, win_h = 215.0, 560.0                       # the round window: radius, centre height
    for i in range(n_st):
        th = (i + 0.5) * 2 * math.pi / n_st - math.pi / 2
        if from_south(th) < math.asin((DOOR_HALF + 14) / R):
            continue                                  # the doorway
        a = from_south(th)
        h = wall_height(th) + RNG.uniform(-8, 8)
        width = 2 * math.pi * (R + 22) / n_st * RNG.uniform(0.9, 0.98)
        piece = PIECE["front"] if a < math.pi / 2 else 0
        # the camera sees the OUTSIDE of the front stub: the village's salmon boards; inside, darker wood
        col = pick(RNG, PAL["wood"] if a < 1.2 else WOOD_IN, 1, 0.08)
        cx, cn = polar(math.degrees(th), R + 22)
        dx = cx                                       # across the back wall, east of the window's middle
        spans = [(0.0, h)]
        if cn > 0 and abs(dx) < win_r:                # cut the round window out of the back staves
            hh = math.sqrt(win_r ** 2 - dx ** 2)
            spans = [(0.0, win_h - hh), (win_h + hh, h)]
        for z0, z1 in spans:
            if z1 - z0 > 4:
                B.box(S.mb("vc", piece), Wp(cx, cn, z0 - 20), (width, 44, z1 - z0 + 20), col,
                      yaw_deg=math.degrees(th) + 90)
    # the plate along the top of the full wall and a rope dado, as in Vivi's room
    ring_top = [Wp(*polar(math.degrees(t), R + 12), WH + 6) for t in np.linspace(BACK0, BACK1, 60)]
    B.tube(S.mb(), ring_top, 30, hexc("#6a4632"), sides=7)
    for t0, t1 in ((BACK0 + 0.25, math.radians(74.0)), (math.radians(106.0), BACK1 - 0.25)):     # not across the window
        ring_mid = [Wp(*polar(math.degrees(t), R - 6), 410) for t in np.linspace(t0, t1, 30)]
        B.tube(S.mb(), ring_mid, 18, hexc("#b89858"), sides=6)
    # the dark outside of the back wall
    wa0, wa1 = math.radians(76.0), math.radians(104.0)          # leave the window's hole open in it
    for prof, arc in (([(R + 48, -20), (R + 48, WH)], (BACK0, wa0)), ([(R + 48, -20), (R + 48, WH)], (wa1, BACK1)),
                      ([(R + 48, -20), (R + 48, win_h - win_r - 10)], (wa0, wa1)), ([(R + 48, win_h + win_r + 10), (R + 48, WH)], (wa0, wa1))):
        B.lathe(S.mb(), prof, Wp(0, 0), hexc("#3a2a22"), segs=12, arc=arc, close_top=False)
    # the round window: a frame ring, mullions, and a pale pane that glows a little (the day outside)
    wc = Wp(0, R + 22, win_h)
    ring = [(wc[0] + win_r * math.cos(t), wc[1], wc[2] + win_r * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 33)]
    B.tube(S.mb(), ring, 26, hexc("#5a3a2c"), sides=6)
    B.tube(S.mb(), [(wc[0] - win_r, wc[1], wc[2]), (wc[0] + win_r, wc[1], wc[2])], 14, hexc("#5a3a2c"), sides=5)
    B.tube(S.mb(), [(wc[0], wc[1], wc[2] - win_r), (wc[0], wc[1], wc[2] + win_r)], 14, hexc("#5a3a2c"), sides=5)
    # the pane: an emissive DUSK SKY, not a white hole -- cool blue-grey above, a warm low glow at the bottom.
    # Kept dark in the vertex colour: emission x2 and the finish exposure lift it to a pale sky, not past white.
    angs = np.linspace(0, 2 * math.pi, 24, endpoint=False)
    pane = [(wc[0] + (win_r - 4) * math.cos(t), wc[1] + 10, wc[2] + (win_r - 4) * math.sin(t)) for t in angs]
    sky_hi, sky_lo = hexc("#5f7190"), hexc("#8a6a5e")
    pane_col = [0.5 * (sky_hi + sky_lo)] + [sky_lo + (sky_hi - sky_lo) * (0.5 + 0.5 * math.sin(t)) for t in angs]
    S.mb("glow_soft", camera=True, shadow=False).add([(wc[0], wc[1] + 10, wc[2])] + pane, np.array(pane_col),
                                                     tris=[(0, 1 + k, 1 + (k + 1) % 24) for k in range(24)])
    B.box(S.mb(), Wp(0, R - 40, win_h - win_r - 30), (2 * win_r + 60, 110, 26), hexc("#8a5a40"))   # the sill inside
    # door posts, sawn off with the wall (the door leaf is left out, as the game's cut-aways leave theirs)
    fr = S.mb("vc", PIECE["front"])
    for sx, hh in ((-1, 300.0), (1, 220.0)):
        B.tube(fr, [Wp(sx * (DOOR_HALF + 26), -R + 4, -10), Wp(sx * (DOOR_HALF + 28), -R + 4, hh)], 36, hexc("#6a4632"), sides=8)


def build_roof():
    prof = [(R + 70, WH - 20), (R * 0.82, 1150.0), (R * 0.55, 1600.0), (R * 0.3, 2100.0), (60.0, 2700.0)]
    B.lathe(S.mb(), prof, Wp(0, 0), hexc(ROOF_IN), segs=40, arc=(BACK0, BACK1), close_top=False)
    pr = np.array(prof)
    for th in np.linspace(BACK0 + 0.05, BACK1 - 0.05, 13):                       # rafters
        pts = [Wp(math.cos(th) * (r - 34), math.sin(th) * (r - 34), h) for r, h in pr[:4]]
        B.tube(S.mb(), pts, 26, pick(RNG, PAL["wood_dark"]), sides=6)
    for h in np.arange(WH + 90, 2100, 130.0):                                     # battens
        r = float(np.interp(h, pr[:, 1], pr[:, 0])) - 22
        B.tube(S.mb(), [Wp(*polar(math.degrees(t), r), h) for t in np.linspace(BACK0, BACK1, 40)], 10, hexc("#5a4652"), sides=5)
    # the collar beam overhead (front piece 11): a dark lantern -- the lamp-stone lit it -- and drying herbs
    hp = S.mb("vc", PIECE["hanging"])
    y, hb = -60.0, 1150.0
    B.tube(hp, [Wp(-735, y, hb), Wp(-240, y, hb + 14), Wp(240, y, hb + 8), Wp(735, y, hb)], 29, hexc("#5a3a2c"), sides=8)
    lx, lz = 270.0, 860.0                         # east of the window, clear of the cradle's silhouette
    B.tube(hp, [Wp(lx, y, hb - 30), Wp(lx, y, lz + 150)], 5, hexc("#2c2c30"), sides=4)
    B.lathe(hp, [(8, 150), (52, 132), (62, 118)], Wp(lx, y, lz), hexc("#3a3a40"), segs=8)
    B.lathe(hp, [(54, 0), (58, 12), (42, 18)], Wp(lx, y, lz), hexc("#3a3a40"), segs=8)
    B.lathe(hp, [(42, 18), (52, 64), (50, 118)], Wp(lx, y, lz), hexc("#56606a"), segs=8)      # cold, dark glass
    for hx, drop, cols in ((-520, 150, PAL["leaf"]), (-400, 200, ["#8a8a4a", "#a09a52"]), (440, 170, PAL["leaf"]),
                           (560, 140, ["#b08a4a", "#9a7a3a"])):
        B.tube(hp, [Wp(hx, y, hb - 30), Wp(hx, y, hb - drop)], 3, hexc("#c9b58a"), sides=4)
        B.blob(hp, Wp(hx, y, hb - drop - 70), (44, 44, 85), pick(RNG, cols), RNG, lump=0.3)


def build_light_shell():
    """What the camera does not see but the light does: the front of the wall above the sawn edge, the doorway
    open in it, and the front of the roof."""
    sh = S.mb("vc", 0, camera=False)
    ths = np.linspace(BACK1, BACK0 + 2 * math.pi, 120)
    hs = np.linspace(0, WH, 36)
    v = np.array([[Wp(math.cos(t) * (R + 24), math.sin(t) * (R + 24), h) for h in hs] for t in ths])
    quads = []
    for i in range(len(ths) - 1):
        tm = (ths[i] + ths[i + 1]) / 2
        x = (R + 24) * math.cos(tm)
        south = math.sin(tm) < 0
        for j in range(len(hs) - 1):
            hm = (hs[j] + hs[j + 1]) / 2
            door = south and abs(x) < DOOR_HALF and hm < 470 + 200 * math.cos(min(abs(x) / DOOR_HALF, 1) * math.pi / 2)
            if not door:
                quads.append((i * len(hs) + j, (i + 1) * len(hs) + j, (i + 1) * len(hs) + j + 1, i * len(hs) + j + 1))
    sh.add(v.reshape(-1, 3), hexc("#3a2c26"), quads=quads)
    prof = [(R + 150, WH - 44), (R + 70, WH - 20), (R * 0.82, 1150.0), (R * 0.55, 1600.0), (R * 0.3, 2100.0), (60.0, 2700.0)]
    B.lathe(sh, prof, Wp(0, 0), hexc("#3a2a24"), segs=40, arc=(BACK1, BACK0 + 2 * math.pi), close_top=False)
    B.lathe(sh, prof[:2], Wp(0, 0), hexc("#3a2a24"), segs=40, arc=(BACK0, BACK1), close_top=False)


# --------------------------------------------------------------------------- the Elder's things
def build_shelves():
    """Bookshelves standing along the back wall, either side of the window."""
    depth = PM.SHELF_DEPTH
    H = 820.0
    levels = [20.0, 200.0, 380.0, 560.0, 740.0]
    for a0, a1 in PM.SHELF_ARCS:
        nseg = max(2, int((a1 - a0) / 9.0))
        for k in range(nseg):
            s0 = a0 + (a1 - a0) * k / nseg
            s1 = a0 + (a1 - a0) * (k + 1) / nseg
            sm = (s0 + s1) / 2
            r_mid = R - 14 - depth / 2
            seg_len = math.radians(s1 - s0) * r_mid
            yaw = sm + 90
            back = polar(sm, R - 10)
            B.box(S.mb(), Wp(*back, 0), (seg_len + 8, 16, H), hexc("#4a3226"), yaw_deg=yaw)
            for edge in (s0, s1):
                p = polar(edge, r_mid)
                B.box(S.mb(), Wp(*p, 0), (24, depth, H + 20), hexc("#6a4632"), yaw_deg=edge + 90)
            for lv in levels:
                p = polar(sm, r_mid)
                B.box(S.mb(), Wp(*p, lv), (seg_len, depth, 22), pick(RNG, WOOD_IN, 1, 0.05), yaw_deg=yaw)
            for lv in levels[:-1]:                    # books, a jar now and then
                u = -seg_len / 2 + 20
                while u < seg_len / 2 - 30:
                    th = math.radians(sm) + u / r_mid
                    p = polar(math.degrees(th), r_mid + 6)
                    if RNG.uniform() < 0.82:
                        bw, bh = RNG.uniform(22, 44), RNG.uniform(95, 150)
                        B.box(S.mb(), Wp(*p, lv + 22), (bw, depth - 36, bh), pick(RNG, BOOKS, 1, 0.08),
                              yaw_deg=math.degrees(th) + 90 + RNG.normal(0, 3))
                        u += bw + 4
                    else:
                        rr = RNG.uniform(24, 34)
                        B.lathe(S.mb(), [(rr * 0.7, 0), (rr, rr * 0.6), (rr, rr * 1.7), (rr * 0.5, rr * 2.3)], Wp(*p, lv + 22),
                                pick(RNG, ["#6a8a8a", "#a8583a", "#7a8a5a", "#c9b58a"]), segs=10)
                        u += 2 * rr + 10
    # rolled charts stacked on top of the shelves
    for a in (40.0, 55.0, 120.0, 138.0):
        p = polar(a, R - 70)
        for k in range(3):
            B.tube(S.mb(), [Wp(p[0] - 70, p[1], H + 40 + k * 30), Wp(p[0] + 70, p[1] + 10, H + 40 + k * 30)], 16,
                   pick(RNG, PAPER), sides=6)


def build_desk():
    """The desk against the west-back wall, heaped with maps; a lit candle; the Elder's chair behind it."""
    deg, r, hl, hw = PM.DESK
    c = np.array(polar(deg, r))
    L_ = np.array([-math.sin(math.radians(deg)), math.cos(math.radians(deg))])      # along the wall (tangent)
    Wd = np.array([math.cos(math.radians(deg)), math.sin(math.radians(deg))])       # out toward the wall
    yaw = deg + 90
    m = S.mb("vc", PIECE["desk"])
    top = 300.0
    B.box(m, Wp(*c, top - 30), (2 * hl, 2 * hw, 30), hexc("#7a5238"), yaw_deg=yaw)
    for sl in (-1, 1):
        for sw in (-1, 1):
            p = c + L_ * sl * (hl - 24) + Wd * sw * (hw - 20)
            B.box(m, Wp(*p, 0), (34, 34, top - 30), hexc("#5a3a2c"), yaw_deg=yaw)
    # a drawer cabinet under the near end
    p = c + L_ * (-hl + 70)
    B.box(m, Wp(*p, 0), (130, 2 * hw - 20, top - 40), hexc("#8a5a40"), yaw_deg=yaw)
    # the heap: maps every which way, a few rolled, a weight on one, an open book
    for k in range(9):
        p = c + L_ * RNG.uniform(-hl + 40, hl - 60) + Wd * RNG.uniform(-hw + 30, hw - 30)
        B.box(m, Wp(*p, top + 2 + k * 3), (RNG.uniform(110, 170), RNG.uniform(80, 120), 4), pick(RNG, PAPER, 1, 0.05),
              yaw_deg=yaw + RNG.uniform(-35, 35))
    for k in range(4):
        p = c + L_ * RNG.uniform(-hl + 60, hl - 40) + Wd * RNG.uniform(-hw + 30, hw - 20)
        d = L_ * 80
        B.tube(m, [Wp(*(p - d), top + 40 + k * 4), Wp(*(p + d), top + 40 + k * 4)], 15, pick(RNG, PAPER), sides=6)
    p = c + L_ * (hl - 80) - Wd * 20
    B.box(m, Wp(*p, top + 30), (150, 110, 14), hexc("#6a3a5a"), yaw_deg=yaw + 10)                 # the open book
    B.box(m, Wp(*p, top + 44), (140, 100, 4), hexc("#efe6cf"), yaw_deg=yaw + 10)
    # the candle, lit: a dish, a stub, a flame (the room's one warm light)
    cp = c + L_ * (hl - 40) + Wd * 40
    B.lathe(m, [(40, 0), (46, 6), (34, 10)], Wp(*cp, top), hexc("#8a7a4a"), segs=12)
    B.cylinder(m, Wp(*cp, top + 8), 14, 90, hexc("#efe6cf"), segs=8)
    B.blob(S.mb("glow", PIECE["desk"]), Wp(*cp, top + 120), (10, 10, 24), hexc("#ffd070"), RNG, lump=0.05)
    S.point("Candle", Wp(*(cp - Wd * 60), top + 170), colour=(1.0, 0.66, 0.3), power=140.0, radius=0.25)
    # maps pinned on the wall above the desk
    for k, (da, hh) in enumerate(((-8, 640), (2, 700), (9, 600), (-1, 520))):
        p = polar(deg + da, R - 8)
        B.box(S.mb(), Wp(*p, hh), (RNG.uniform(120, 190), 6, RNG.uniform(100, 150)), pick(RNG, PAPER, 1, 0.05),
              yaw_deg=deg + da + 90 + RNG.uniform(-6, 6))


def build_hearth():
    """A round stone hearth, open, with a pot on a tripod over it. Cold: grey ash, charred logs."""
    deg, r, rad = PM.HEARTH
    c = polar(deg, r)
    m = S.mb("vc", PIECE["hearth"])
    B.lathe(m, [(rad, 0), (rad + 4, 40), (rad - 10, 52)], Wp(*c), pick(RNG, PAL["stone"]), segs=20, wobble=0.04, seed=7)
    for a in np.linspace(0, 2 * math.pi, 14, endpoint=False):
        B.blob(m, Wp(c[0] + math.cos(a) * (rad - 12), c[1] + math.sin(a) * (rad - 12), 60), (46, 38, 30),
               pick(RNG, PAL["stone"]), RNG, lump=0.2)
    B.lathe(m, [(0.5, 54), (rad - 40, 54)], Wp(*c), hexc("#8a8682"), segs=18)                        # ash
    for k in range(3):
        a = RNG.uniform(0, math.pi)
        d = np.array([math.cos(a), math.sin(a)]) * 80
        B.tube(m, [Wp(*(np.array(c) - d), 75 + k * 22), Wp(*(np.array(c) + d), 75 + k * 22)], 24, hexc("#2a2420"), sides=6)
    for a in (0.6, 2.7, 4.8):                                                                        # the iron grate
        B.tube(m, [Wp(c[0] + math.cos(a) * 70, c[1] + math.sin(a) * 70, 54), Wp(c[0] + math.cos(a) * 60, c[1] + math.sin(a) * 60, 120)],
               10, hexc("#35343a"), sides=5)
    # a tripod over it with the kettle-pot hung cold (kept LOW and to the south-west: anything tall here hides the desk)
    tc = (c[0] - 35.0, c[1] - 45.0)                # south-west of the hearth's middle: in front of the desk on screen, not over it
    tip = (tc[0], tc[1], 400)
    for a in (0.3, 2.4, 4.5):
        B.tube(m, [Wp(tc[0] + math.cos(a) * (rad - 50), tc[1] + math.sin(a) * (rad - 50), 50), Wp(*tip)], 12, hexc("#35343a"), sides=5)
    B.tube(m, [Wp(*tip), Wp(tc[0], tc[1], 290)], 4, hexc("#2c2c30"), sides=4)
    B.lathe(m, [(24, 0), (56, 24), (66, 70), (56, 115), (42, 124)], Wp(tc[0], tc[1], 165), hexc("#2e2e34"), segs=14)
    # a woodbox beside it against the wall, the logs unburnt
    p = polar(190.0, 830.0)
    B.box(m, Wp(*p, 0), (160, 120, 140), hexc("#7a5238"), yaw_deg=190.0 + 90)
    for k in range(4):
        B.tube(m, [Wp(p[0] - 10, p[1] - 70 + k * 30, 150 + (k % 2) * 30), Wp(p[0] + 10, p[1] - 70 + k * 30, 150 + (k % 2) * 30)], 22,
               pick(RNG, PAL["bark"]), sides=6)


def build_cot():
    """The Elder's cot along the east wall, head to the north."""
    deg, r, hl, hw = PM.COT
    c = np.array(polar(deg, r))
    L_ = np.array([-math.sin(math.radians(deg)), math.cos(math.radians(deg))])      # foot -> head (north)
    yaw = deg + 90
    m = S.mb()
    for sw in (-1, 1):
        Wd = np.array([math.cos(math.radians(deg)), math.sin(math.radians(deg))])
        B.box(m, Wp(*(c + Wd * sw * (hw - 12)), 70), (2 * hl, 26, 80), hexc("#7a5238"), yaw_deg=yaw)
    for end, hh in ((1, 360.0), (-1, 200.0)):
        B.box(m, Wp(*(c + L_ * end * (hl - 12)), 0), (26, 2 * hw, hh), hexc("#8a5a40"), yaw_deg=yaw)
    B.box(m, Wp(*c, 110), (2 * hl - 40, 2 * hw - 30, 70), hexc("#e2d8c4"), yaw_deg=yaw)          # mattress
    B.box(m, Wp(*(c - L_ * 50), 176), (2 * hl - 170, 2 * hw - 10, 16), hexc("#4a5a7a"), yaw_deg=yaw)  # a dark quilt
    B.blob(m, Wp(*(c + L_ * (hl - 90)), 200), (60, 90, 26), hexc("#efe8d8"), RNG, lump=0.08)    # the pillow


def build_cradle():
    """The empty carved cradle on its stand, on a round rug in the middle of the floor (front piece 12)."""
    x, n, rad = PM.CRADLE
    c = Wp(x, n)
    for r0, r1, cc in ((0.5, 130, "#3f6a8a"), (130, 230, "#d8b45a"), (230, 300, "#7a3a30"), (300, 340, "#d8b45a")):
        B.lathe(S.mb(), [(r0, 3), (r1, 3)], c, hexc(cc), segs=40)
    m = S.mb("vc", PIECE["cradle"])
    root = PAL["root"]
    B.lathe(m, [(rad, 0), (rad + 4, 20), (70, 70), (42, 200), (40, 260), (60, 300)], c, pick(RNG, root), segs=12, wobble=0.06, seed=11)
    # the bowl: open at the top, dark and empty inside
    B.lathe(m, [(60, 300), (150, 340), (185, 410), (190, 470), (175, 490)], c, pick(RNG, root), segs=16, wobble=0.05, seed=12, close_top=False)
    B.lathe(m, [(0.5, 360), (150, 380)], c, hexc("#2a1e1a"), segs=16)
    # carved root-fingers curling up round the rim, the way roots hold a stone
    for k in range(6):
        a = 2 * math.pi * k / 6 + 0.3
        pts = [(c[0] + math.cos(a) * 175, c[1] + math.sin(a) * 175, 470), (c[0] + math.cos(a) * 205, c[1] + math.sin(a) * 205, 560),
               (c[0] + math.cos(a + 0.25) * 150, c[1] + math.sin(a + 0.25) * 150, 640)]
        B.root(m, pts, RNG, r0=26, r1=10)
    # roots braided down the stand into the floor
    for k in range(4):
        a = 2 * math.pi * k / 4
        B.root(m, [(c[0] + math.cos(a) * 60, c[1] + math.sin(a) * 60, 300), (c[0] + math.cos(a) * 75, c[1] + math.sin(a) * 75, 150),
                   (c[0] + math.cos(a) * 125, c[1] + math.sin(a) * 125, 5)], RNG, r0=22, r1=14)


def build_lights():
    # the late sun, in through the doorway and a little eastward, as in Vivi's room
    S.sun(direction=(0.28, 0.74, -0.61), energy=9.0)
    # the room's own daylight: one broad soft light high under the front of the roof (camera-invisible)
    pos = Wp(0, -330, 1380)
    S.area("Fill", pos, 500.0, colour=(0.86, 0.9, 1.0), power=420.0, aim=tuple(np.subtract(Wp(0, 250, 0), pos)))
    # the round window's daylight, cool, falling in onto the floor before the shelves
    wpos = Wp(0, R + 160, 620)
    S.area("Window", wpos, 380.0, colour=(0.8, 0.9, 1.0), power=260.0, aim=tuple(np.subtract(Wp(0, 100, 0), wpos)))
    for ob in bpy.data.objects:
        if ob.type == "LIGHT" and ob.data.type == "AREA":
            ob.visible_camera = False


build_outside()
build_floor()
build_wall()
build_roof()
build_light_shell()
build_shelves()
build_desk()
build_hearth()
build_cot()
build_cradle()
build_lights()
S.render()

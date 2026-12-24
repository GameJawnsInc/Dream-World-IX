"""The brass bed, twice: at the start with its quilt thrown back and its lamp lit, at the end with somebody in it."""
from __future__ import annotations

import numpy as np

import colour as K
import kit
import layout as L

ZB = -1500.0                                 # the bed's middle
HALF = 430.0
FLOOR_FRONT, FLOOR_BACK = -2440.0, -560.0


def box(st, name, lo, hi, mat, r=6.0):
    """A box with its edges broken."""
    lo, hi = np.minimum(lo, hi).astype(float), np.maximum(lo, hi).astype(float)
    r = min(r, *((hi - lo) / 2.05))
    P, F = [], []
    # each face inset by r, joined by chamfers: a cube cut by its edges
    c = (lo + hi) / 2
    h = (hi - lo) / 2
    for ax in range(3):
        for sg in (-1, 1):
            a, b = (ax + 1) % 3, (ax + 2) % 3
            if sg < 0:
                a, b = b, a
            base = len(P)
            for (i, j) in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                p = np.zeros(3)
                p[ax], p[a], p[b] = sg * h[ax], i * (h[a] - r), j * (h[b] - r)
                P.append(c + p)
            F.append((base, base + 1, base + 2, base + 3))
    P = np.array(P)
    # chamfers and corners from the convex hull are simplest
    from scipy.spatial import ConvexHull
    hull = ConvexHull(P)
    tri = hull.simplices.copy()
    n = hull.equations[:, :3]
    q = P[tri]
    flip = np.einsum("ij,ij->i", np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), n) < 0
    tri[flip] = tri[flip][:, ::-1]
    return st.mesh(name, P, tri, mat, smooth=False)


KNOB = [(0, 118), (22, 112), (40, 96), (50, 74), (50, 58), (40, 36), (26, 24), (20, 18), (30, 12), (34, 4), (30, -4), (24, -10)]


def post(st, name, x, z, y0, y1, mat, r=24.0, k=1.0):
    pr = [(r, y1 - y0), (r, 90), (r * 1.5, 80), (r * 1.7, 66), (r * 1.5, 52), (r * 1.05, 40), (r * 1.2, 20), (r * 1.5, 0)]
    mid = (y1 - y0) * .5
    pr = pr[:1] + [(r, mid + 40), (r * 1.4, mid + 26), (r * 1.55, mid), (r * 1.4, mid - 26), (r, mid - 40)] + pr[1:]
    st.lathe(name, pr, (x, y0, z), mat, 28)
    st.lathe(name + "k", [(a * k, b * k) for a, b in KNOB], (x, y1 + 8, z), mat, 32)


def pillow(st, name, c, half, mat, turn=0.0, lean=0.0, dent=None, seed=0):
    """A stuffed square: fat in the middle, thin and wavy at the seam."""
    n = 60
    a = np.linspace(-1, 1, n)
    U, V = np.meshgrid(a, a, indexing="ij")
    r = np.clip((1 - np.abs(U) ** 3.2) * (1 - np.abs(V) ** 3.2), 0, 1) ** 0.44
    pinch = 1 - 0.09 * (1 - np.abs(V)) * np.abs(U) ** 6 - 0.0
    wr = 0.05 * kit.vnoise(np.stack([U * 1.3, V * 1.3], -1), seed, 3)
    out = []
    for sg in (1, -1):
        h = r * (1 + wr) * half[1]
        if dent is not None and sg > 0:
            h = h - half[1] * 1.05 * np.exp(-(((U - dent[0]) / .42) ** 2 + ((V - dent[1]) / .40) ** 2)) * r
        X, Y, Z = U * half[0] * pinch, sg * h, V * half[2] * (1 - 0.09 * (1 - np.abs(U)) * np.abs(V) ** 6)
        ca, sa = np.cos(lean), np.sin(lean)
        X, Y = X * ca - Y * sa, X * sa + Y * ca
        ct, s2 = np.cos(turn), np.sin(turn)
        X, Z = X * ct - Z * s2, X * s2 + Z * ct
        P = np.stack([X, Y, Z], -1) + np.asarray(c, float)
        out.append(st.grid(f"{name}{sg}", P if sg > 0 else P[::-1], mat))
    return out


def braid(w=768, seed=3):
    """A rag rug: rings of plaited strips, every one another colour."""
    y, x = np.mgrid[0:w, 0:w] / (w - 1.0) * 2 - 1
    r, a = np.hypot(x, y), np.arctan2(y, x)
    n = 9
    q = r * n + a / 6.28318 * 1.0
    k = np.floor(q)
    f = q - k
    h = np.array([300, 262, 84, 330, 200, 300, 60, 250, 320, 84, 280, 300])[k.astype(int) % 12]
    pl = np.sin(a * (k + 1) * 9 + np.where(f > .5, 1.6, 0) * 2)
    Lm = np.where(k % 3 == 2, .78, .50) + .07 * pl
    rgb = K.oklch(Lm, np.full(w * w, .11).reshape(w, w), h) * (0.55 + 0.45 * np.clip(np.sin(f * np.pi) * 2.2, 0, 1))[..., None]
    return rgb, (r < 1).astype(np.float32), np.sin(f * np.pi) * .6 + .2 * pl + .2


def build(st, side, lit, sleeper):
    sg, head = side["sign"], side["head"]
    X = lambda u: head + sg * u                               # noqa: E731
    nm = "L" if sg > 0 else "R"
    brass = kit.metal("brass" + nm, K.oklch(.80, .125, 84), .24, .18, .45)
    planks = [kit.wood(f"plank{nm}{k}", K.oklch(.66 + .06 * (k % 3), .085, 66 - 6 * k), K.oklch(.46 + .05 * (k % 3), .075, 52), 2.2, 0) for k in range(3)]
    dark = kit.wood("dark" + nm, K.oklch(.36, .05, 50), K.oklch(.20, .04, 45), 1.2, 0)
    linen = kit.cloth("linen" + nm, K.oklch(.93, .022, 90), weave=.12, sheen=.25, mottling=.03)
    rng = np.random.default_rng(5 if sg > 0 else 6)
    # ---- a scrap of bedroom floor: boards that end anyhow
    z, k = FLOOR_FRONT, 0
    while z < FLOOR_BACK:
        w = rng.uniform(118, 150)
        fr = (z - FLOOR_FRONT) / (FLOOR_BACK - FLOOR_FRONT)
        u1 = 1640 + rng.uniform(-90, 330) - 260 * abs(fr - .45)
        cut = u1 - rng.uniform(500, 900)
        y = rng.uniform(-3, 3)
        drop = rng.uniform(0, 1) < .18
        box(st, f"plank{nm}_{k}a", (X(-1100), y - 44, z + 4), (X(cut), y, z + w - 7), planks[k % 3], 9)
        if not (drop and fr < .2):
            box(st, f"plank{nm}_{k}b", (X(cut + 5), y - 44, z + 4), (X(u1), y + 1, z + w - 7), planks[(k + 1) % 3], 9)
        z += w
        k += 1
    for u in (-700, -60, 560, 1180):
        box(st, f"joist{nm}{u}", (X(u), -190, FLOOR_FRONT + 26), (X(u + 90), -46, FLOOR_BACK - 60), dark, 8)
    # ---- the rug
    rgb, al, fine = braid()
    rug = kit.cloth("rug" + nm, img=kit.image("rug" + nm, rgb, True, al), bump=kit.image("rugf" + nm, fine, False), clip=True, weave=.3)
    n = 40
    a, b = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, n), indexing="ij")
    P = np.stack([X(830) + sg * a * 470, 12 + 0 * a, -2205 + b * 168], -1)
    st.grid("rug" + nm, P, rug, np.stack([(a + 1) / 2, (b + 1) / 2], -1))
    # ---- frame, mattress, sheet
    for v in (-1, 1):
        box(st, f"rail{nm}{v}", (X(0), 118, ZB + v * 405 - 14), (X(1590), 178, ZB + v * 405 + 14), brass, 10)
    tick = np.zeros((64, 512, 3))
    s = (np.arange(512) // 16) % 4
    tick[:] = np.where((s == 0)[None, :, None], K.oklch(.45, .10, 270), K.oklch(.88, .02, 90))
    mattress = kit.cloth("mattress" + nm, img=kit.image("tick" + nm, tick), weave=.15, sheen=.2)
    q = np.linspace(0, 1, 40)
    yy = 178 + (385 - 178) * q
    prof = 14 * np.sin(q * np.pi) ** .5
    for v in (-1, 1):
        PP = np.stack([np.stack([np.full(60, 0.) + X(20 + 1550 * t), np.full(60, 0.) + y, np.full(60, ZB + v * (400 + p))], -1)[0]
                       for y, p in zip(yy, prof) for t in np.linspace(0, 1, 60)]).reshape(40, 60, 3)
        st.grid(f"mattress{nm}{v}", PP if (v < 0) == (sg > 0) else PP[::-1], mattress)
    uu, vv = np.meshgrid(np.linspace(-24, 640, 90), np.linspace(-1, 1, 90), indexing="ij")
    over = np.clip(np.abs(vv) - .86, 0, 1) / .14
    yy = 391 - 150 * over ** 1.5 + 5 * kit.vnoise(np.stack([uu / 260, vv * 2], -1), 4, 3)
    zz = ZB + np.sign(vv) * (np.minimum(np.abs(vv), .86) / .86 * 418 + 16 * np.sqrt(np.clip(over, 0, 1)))
    P = np.stack([X(uu), yy, zz], -1)
    st.grid("sheet" + nm, P if sg < 0 else P[::-1], linen)
    # ---- head: posts, bows, spindles; foot: two short posts, and nothing between them, so the quilt can go
    for v in (-1, 1):
        post(st, f"head{nm}{v}", X(-30), ZB + v * 446, 0, 940, brass, 25, 1.05)
        post(st, f"foot{nm}{v}", X(1604), ZB + v * 468, 0, 500, brass, 23, .95)
    t = np.linspace(0, np.pi, 50)
    for r0, y0, rise in ((13, 900, 210), (10, 760, 190), (12, 470, 0)):
        C = np.stack([np.full(50, X(-30)), y0 + rise * np.sin(t), ZB - 446 * np.cos(t)], -1)
        st.tube(f"bow{nm}{y0}", C, r0, brass, 12)
    for v in np.linspace(-.78, .78, 7):
        top = 760 + 190 * np.sqrt(1 - v * v)
        st.tube(f"spindle{nm}{v:.1f}", [(X(-30), 470, ZB + v * 446), (X(-30), top, ZB + v * 446)], 8, brass, 10)
        st.lathe(f"bead{nm}{v:.1f}", [(0, 20), (14, 12), (19, 0), (14, -12), (0, -20)], (X(-30), 640, ZB + v * 446), brass, 16)
    # ---- pillows
    pil = kit.cloth("pillow" + nm, K.oklch(.95, .015, 95), weave=.10, sheen=.3, mottling=.025)
    dent = (.05, .02) if lit else None
    pillow(st, f"pilB{nm}", (X(150), 466, ZB + 205), (185, 84, 205), pil, turn=.06, lean=sg * -.42, seed=2)
    pillow(st, f"pilF{nm}", (X(165), 462, ZB - 208), (185, 84, 205), pil, turn=-.08, lean=sg * -.36, dent=dent, seed=3)
    # ---- the night table behind the bed, its lamp
    tz = ZB + 760
    du = 0.0 if lit else -150.0                                  # in the last bed's picture it stands clear of the eye
    X = lambda u: head + sg * (u + du)                           # noqa: E731
    cab = kit.wood("cab" + nm, K.oklch(.52, .09, 55), K.oklch(.30, .07, 45), .8, 1)
    box(st, "cab" + nm, (X(250), 60, tz - 130), (X(610), 470, tz + 130), cab, 12)
    box(st, "cabtop" + nm, (X(232), 470, tz - 150), (X(628), 500, tz + 150), cab, 10)
    lx = X(415)
    st.lathe("lampfoot" + nm, [(0, 150), (9, 150), (9, 118), (24, 104), (40, 74), (30, 40), (22, 28), (60, 16), (66, 0)], (lx, 500, tz), brass, 40)
    a = np.linspace(0, 2 * np.pi, 96, endpoint=False)
    rows = np.linspace(0, 1, 14)
    pleat = 1 + .025 * np.sign(np.sin(a * 24)) * np.abs(np.sin(a * 24)) ** .5
    P = np.stack([np.stack([lx + (78 + 62 * (1 - k)) * pleat * np.cos(a), np.full(96, 640 + 175 * k), tz + (78 + 62 * (1 - k)) * pleat * np.sin(a)], -1)
                  for k in rows[::-1]])
    if lit:
        shade = kit.Nodes("shade" + nm)
        shade.set(Base_Color=kit.rgba(K.oklch(.88, .10, 80)), Roughness=.9, Emission_Color=kit.rgba(K.oklch(.86, .13, 74)), Emission_Strength=.95)
        st.grid("shade" + nm, P, shade.m, wrap=True)
        st.point((lx, 700, tz - 40), (1.0, .62, .26), 13.0, 60)
        st.point((X(330), 760, ZB - 60), (1.0, .62, .26), 9.0, 120)
    else:
        st.grid("shade" + nm, P, kit.cloth("shade" + nm, K.oklch(.50, .05, 280), weave=.2), wrap=True)
    glassy = kit.glass("tumbler" + nm, (.92, .97, 1.0))
    st.lathe("tumbler" + nm, [(30, 96), (28, 92), (24, 8), (0, 8), (0, 0), (27, 0), (33, 96), (30, 96)], (X(530), 500, tz - 60), glassy, 32)
    X = lambda u: head + sg * u                                  # noqa: E731
    # ---- somebody is under the bed
    import hats
    look = kit.glow("undereye" + nm, K.oklch(.90, .17, 98), 4.0)
    for k, (c, rx, ry) in enumerate(eyes_under(side)):
        st.grid(f"undereye{nm}{k}", hats.lens(c, rx, ry, 6.0), look, wrap=True)
    # ---- the dreamer's hat, on the post of the bed they are asleep in
    if sleeper:
        hats.dreamers_hat(st, np.array([X(-30), 1010, ZB - 446]))
    # ---- slippers, side by side at the first bed
    if lit:
        felt = kit.cloth("slipper", K.oklch(.60, .13, 250), weave=.4, sheen=.6)
        import sdf
        for k, (u, zz, tw) in enumerate([(700, -2230, .25), (800, -2195, .10)]):
            c = np.array([X(u), 12, zz])
            d = np.array([np.sin(tw), 0, -np.cos(tw)])
            def f(P, c=c, d=d):
                sole = sdf.capsule(P * [1, 1.9, 1], (c - d * 52) * [1, 1.9, 1] + [0, 30, 0], (c + d * 46) * [1, 1.9, 1] + [0, 30, 0], 30, 37)
                toe = sdf.capsule(P, c + d * 14 + [0, 28, 0], c + d * 50 + [0, 26, 0], 34, 30)
                hole = sdf.ball(P, c - d * 30 + np.array([0, 66, 0]), (30, 46, 44))
                return np.maximum(sdf.melt(sole / 1.4, toe, 14), -hole)
            P, F = sdf.mesh(f, c + [-110, -10, -110], c + [110, 90, 110], 5)
            st.mesh(f"slipper{k}", P, F, felt)


def eyes_under(side):
    """Two pairs of eyes in the dark under the bed: middle, half width, half height."""
    sg, head = side["sign"], side["head"]
    out = []
    for u, y, s in ((905, 66, 20), (1262, 50, 14)):
        for k in (-1, 1):
            out.append((np.array([head + sg * u + k * s * 1.5, y, ZB - 385]), s * .8, s))
    return out

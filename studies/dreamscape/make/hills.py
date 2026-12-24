"""The country behind the road: hills that are stuffed and stitched, a village that lives under hats, reels like factory chimneys.
Paler and calmer than the road; it belongs to the sky's colours, not to the road's."""
from __future__ import annotations

import sys

import numpy as np

import colour as K
import kit
import layout as L

BOX = L.extent(L.FOLLOW["hills"], wide=460)
U = L.PX


def crest(c, k):
    """Row of the k-th ridge's top at a column (0 the farthest)."""
    c = np.asarray(c, float)
    base = [247, 262, 283, 312][k]
    a = [9, 12, 12, 10][k]
    r = base - a * np.sin(c / [83, 104, 131, 97][k] + k * 1.7) - a * .55 * np.sin(c / [41, 57, 49, 61][k] + k)
    low = np.clip((c - 1560) / 260, 0, 1)                        # under the eye the country sinks away
    low = low * low * (3 - 2 * low)
    return r + low * [70, 78, 84, 90][k] * np.clip((1990 - c) / 120, .72, 1)


def hue_at(c, k):
    return np.interp(c, [250, 560, 860, 1130, 1400, 1700, 2050], [268, 300, 330, 292, 230, 262, 272]) + [0, -10, 14, -16][k]


def at(c, k, up=0.0, out=0.0):
    """A point of ridge k's crest."""
    return np.array([(c - L.W / 2) * U, (L.H / 2 - crest(c, k)) * U + up, -(k * 900.0) - out])


def ridge(st, k):
    x0, y0, x1, y1 = BOX
    c = np.arange(x0 - 6, x1 + 6, 1.6)
    top = (L.H / 2 - crest(c, k)) * U
    low = (L.H / 2 - y1 - 60) * U
    n = 150
    t = np.linspace(0, 1, n)[:, None]                             # 0 behind the crest, going over it and down in front
    R = 420.0
    ang = np.clip(t * 5.2, 0, 1) * np.pi * .62
    y = top[None] - R * .55 * (1 - np.sin(np.pi * .5 - np.pi * .0 + 0 * ang)) - R * .55 * (1 - np.cos(ang - .5)) * 1.0
    z = -(k * 900.0) - R * np.sin(ang - .5) * .9
    dn = np.clip((t - 1 / 5.2) / (1 - 1 / 5.2), 0, 1)
    y = y - dn * np.maximum(0, (y[int(n / 5.2) + 1][None] - low)) * np.ones_like(top)[None]
    z = z - dn * 500
    X = np.repeat(((c - L.W / 2) * U)[None], n, 0)
    # quilting: stripes that run down the hill and curve, stitched across
    run = np.cumsum(np.concatenate([np.zeros((1, len(c))), np.hypot(np.diff(y, axis=0), np.diff(z * np.ones_like(y), axis=0))]), 0)
    a = X / 300.0 + .55 * np.sin(run / 520 + k) + .5 * np.sin(X / 900.0 + k * 2)
    b = run / 330.0 + .35 * np.sin(X / 420.0 + k)
    fa, fb = np.abs(a - np.round(a)), np.abs(b - np.round(b))
    puff = 44 * (np.clip(fa * 2, 0, 1) ** .45) * (np.clip(fb * 2, 0, 1) ** .35)
    y2, z2 = y + puff * .55, z - puff * .8
    P = np.stack([X, y2, z2 * np.ones_like(X)], -1)
    rng = np.random.default_rng(20 + k)
    ia, ib = np.floor(a).astype(int), np.floor(b).astype(int)
    r = np.sin(ia * 12.99 + ib * 78.2 * 0 + k * 4) * 43758.5
    r = r - np.floor(r)
    CC = np.repeat(c[None], n, 0)
    Lm = np.array([.50, .46, .42, .36])[k] + .10 * (ia % 2) + .04 * (r - .5) - .16 * np.clip((run - 700) / 2600, 0, 1)
    H = hue_at(CC, k) + 26 * (r - .5)
    rgb = K.oklch(np.clip(Lm, 0, 1), np.full(CC.shape, .095), H)
    rgb = rgb * (.62 + .38 * np.clip(np.minimum(fa * 300, fb * 330) / 16, 0, 1))[..., None]
    uv = np.stack(np.meshgrid(np.linspace(0, 1, len(c)), np.linspace(1, 0, n)), -1)
    m = kit.cloth(f"hill{k}", img=kit.image(f"hill{k}", rgb), weave=.18, scale=16, sheen=.45, mottling=.08)
    st.grid(f"hill{k}", P, m, uv)


def house(st, c, k, w, h, hue, seed, up=0.0):
    """A house with a hat for a roof: round felt walls, a door, two lit windows, a crooked chimney of a point."""
    p = at(c, k, -40 + up, 60)
    rng = np.random.default_rng(seed)
    wall = kit.cloth(f"wall{seed}", K.oklch(.74, .06, hue), weave=.3, sheen=.4, mottling=.12)
    st.lathe(f"wall{seed}", [(w * .92, h), (w, h * .5), (w * .94, 0)], p, wall, 40)
    import hats
    rgb, fine = hats.cap_picture(["spiral", "patch", "dots"][seed % 3], hue, seed, 384, 288)
    cap = kit.cloth(f"roof{seed}", img=kit.image(f"roof{seed}", rgb), weave=.25, sheen=.35)
    q = np.linspace(0, 1, 44)
    a = np.linspace(0, 2 * np.pi, 60, endpoint=False)
    lean = rng.uniform(-.35, .35)
    R, crown = w * 1.62, h * 1.5
    rows = []
    for s in q:
        if s < .36:
            t = 1 - s / .36
            rad = w * .80 + (R - w * .80) * t
            rows.append(p + [0, h * .93, 0] + np.stack([rad * np.cos(a), -.16 * R * t ** 1.5 + .06 * R * t * np.sin(2 * a + seed), rad * np.sin(a)], -1))
        else:
            t = (s - .36) / .64
            b = np.clip((t - .42) / .58, 0, 1) ** 1.6
            rad = w * .80 * ((1 - t) ** .85 * .98 + .02)
            rows.append(p + [lean * crown * (.1 * t + 1.0 * b), h * .93 + crown * (t - .28 * b), 0] + np.stack([rad * np.cos(a), 0 * a, rad * np.sin(a)], -1))
    st.grid(f"roof{seed}", np.array(rows), cap, np.stack(np.meshgrid(a / (2 * np.pi), q), -1), wrap=True)
    lit = kit.glow(f"lit{seed}", K.oklch(.86, .14, 82), 3.2)
    dark = kit.plain(f"door{seed}", K.oklch(.30, .07, 300), .8)
    for m, (x, y, rx, ry, mt) in enumerate(((-.42, .50, .17, .15, lit), (.42, .50, .17, .15, lit), (0, .26, .20, .27, dark))):
        n = 26
        t = np.linspace(0, 2 * np.pi, n, endpoint=False)
        k2 = np.linspace(0, 1, 5)[:, None]
        X = x * w + k2 * rx * w * np.cos(t)
        Y = y * h + k2 * ry * h * np.sin(t)
        Z = -np.sqrt(np.clip((w * 1.02) ** 2 - X * X, 0, None)) - 3
        st.grid(f"win{seed}{m}", p + np.stack([X, Y, Z], -1), mt, wrap=True)


def build(st):
    import sewing
    for k in range(4):
        ridge(st, k)
    for n, (c, k, w, h, hue, up) in enumerate([(690, 1, 128, 190, 66, 0), (742, 0, 104, 160, 330, 0), (790, 1, 146, 220, 84, 0), (840, 0, 112, 170, 300, 0),
                                           (884, 1, 118, 180, 52, 0), (642, 0, 92, 140, 320, 0), (930, 0, 92, 140, 76, 0)]):
        house(st, c, k, w, h, hue, 60 + n, up)
    wood = kit.wood("reel", K.oklch(.74, .07, 72), K.oklch(.62, .075, 64), .8, 1)
    for n, (c, k, tall, r, hue) in enumerate([(1062, 0, 620, 150, 205), (1108, 0, 900, 172, 340), (1160, 1, 520, 140, 88), (1214, 0, 760, 160, 262), (1262, 1, 430, 128, 160)]):
        sewing.spool(st, f"reel{n}", at(c, k, -90, 40), (0, 1, 0), tall, r, hue, wood)
    steel = kit.metal("pinsteel", K.oklch(.85, .02, 250), .2, .1, .7)
    for n, (c, k, tall, r, hue) in enumerate([(392, 1, 420, 60, 88), (430, 0, 560, 70, 340), (470, 1, 360, 52, 205), (1376, 1, 520, 66, 48), (1416, 0, 640, 78, 300),
                                              (1452, 1, 430, 58, 205), (1500, 0, 540, 66, 330), (560, 0, 190, 40, 60)]):
        p = at(c, k, 0, 40)
        st.tube(f"hp{n}", np.linspace(p - [0, 60, 0], p + [r * .4, tall - r, 0], 8), 11, steel, 10)
        g = kit.Nodes(f"hh{n}")
        cc = K.oklch(.70, .13, hue)
        g.set(Base_Color=kit.rgba(cc), Roughness=.12, Coat_Weight=.8, Emission_Color=kit.rgba(cc), Emission_Strength=.35)
        st.lathe(f"hhb{n}", [(r * np.sin(t), r * np.cos(t)) for t in np.linspace(.001, np.pi - .001, 20)], p + [r * .4, tall, 0], g.m, 28)


def stage():
    st = kit.Stage("hills")
    st.flat_camera(*BOX, pitch=9.0)
    st.sky((.60, .58, .86), (.34, .30, .52), 0.6)
    st.sun((-0.62, 0.66, -0.42), (1.0, .92, .86), 2.4, 7)
    st.sun((0.55, 0.45, 0.70), (.80, .55, 1.0), 1.5, 14)
    return st


if __name__ == "__main__":
    st = stage()
    build(st)
    st.render("t", int(sys.argv[2]), float(sys.argv[1]))

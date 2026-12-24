"""The quilt: what is printed and pieced where. Pure numpy, no Blender: ``pattern`` answers for any points of the cloth.

A point is (x, T): the world x it lies at and T, how far across the cloth it is from the road's centre line, back positive;
past the front edge T simply goes on down the hanging part. ``pattern`` gives its colour, the distance to the nearest seam
(for the puff between seams) and whether there is cloth at all.

The blocks are real ones, in the order one falls asleep: Ohio Star on the bed, Drunkard's Path among the hats, Tumbling
Blocks in the sewing things, Flying Geese toward the hand, Kaleidoscope under the eye.
"""
from __future__ import annotations

import numpy as np

import colour as K
import layout as L

# swirls: the lattice turns round these points (x, z, reach, turn in radians); the hats' feet, filled in by hats.py's list
SWIRLS = []

_xs = np.linspace(L.xw(-20), L.xw(L.W + 20), 6001)
_hs = L.UP(_xs) + L.bed_lift(_xs)
_arc = np.concatenate([[0], np.cumsum(np.hypot(np.diff(_xs), np.diff(_hs)))])
_arc -= np.interp(0, _xs, _arc)


def arc(x):
    """Length along the cloth, so that a patch on the way down from the bed is as long as one on the level."""
    return np.interp(x, _xs, _arc).astype(np.float32)


def h2(i, j, s=0):
    """A stable random number 0..1 for a cell."""
    n = (np.asarray(i, np.int64) * 374761393 + np.asarray(j, np.int64) * 668265263 + s * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    n = ((n ^ (n >> 15)) * 2246822519) & 0xFFFFFFFF
    return (((n ^ (n >> 16)) & 0xFFFFF) / 1048575.0).astype(np.float32)


def bump(c, a, b, soft):
    """1 between the columns a and b, 0 outside, soft edges."""
    return (np.clip((c - a) / soft + 0.5, 0, 1) * np.clip((b - c) / soft + 0.5, 0, 1)).astype(np.float32)


# ---------------------------------------------------------------- blocks: (tone, seam distance, cell id i, cell id j)
def _edge(u, size):
    """Distance to the nearest line of a grid with spacing ``size``."""
    f = np.abs((u / size) - np.round(u / size)) * size
    return f


def star(X, T, m=250.0):
    """Ohio Star: nine squares, the four middle-edge ones cut in quarters; blocks parted by a cream strip."""
    c = 3 * m
    i, j = np.floor(X / c), np.floor(T / c + 0.5)
    u, v = X / m - 3 * i, T / m + 1.5 - 3 * j                   # 0..3 inside the block
    a, b = np.clip(np.floor(u), 0, 2), np.clip(np.floor(v), 0, 2)
    p, q = u - a - 0.5, v - b - 0.5                             # -0.5..0.5 inside a square
    mid = (a == 1) & (b == 1)
    side = ((a == 1) ^ (b == 1))
    vert = np.abs(q) > np.abs(p)                                # top and bottom quarters
    outward = np.where(a == 1, vert, ~vert)
    tone = np.where(mid, 2, np.where(side, np.where(outward, 0, 2), 0))
    alt = ((i + j) % 2 == 0)
    tone = np.where(alt, tone, np.where(tone == 2, 5, 1))
    d = np.minimum(0.5 - np.abs(p), 0.5 - np.abs(q)) * m
    d = np.where(side, np.minimum(d, np.abs(np.abs(p) - np.abs(q)) * m * 0.707), d)
    return tone, d, i * 3 + a, j * 3 + b


_DP = np.array([[0, 1, 2, 3, 0, 1, 2, 3], [3, 0, 1, 2, 3, 0, 1, 2], [2, 3, 0, 1, 2, 3, 0, 1], [1, 2, 3, 0, 1, 2, 3, 0]])


def drunkard(X, T, m=250.0):
    """Drunkard's Path: a quarter circle in each square, turned so that the curves wander."""
    i, j = np.floor(X / m), np.floor(T / m)
    u, v = X / m - i, T / m - j
    k = _DP[(j.astype(int) // 1) % 4, i.astype(int) % 8]
    u, v = np.where((k == 1) | (k == 2), 1 - u, u), np.where((k == 2) | (k == 3), 1 - v, v)
    r = np.hypot(u, v)
    odd = ((i + j) % 2 == 0)
    inside = r < 0.68
    tone = np.where(inside ^ odd, 0, 2)
    d = np.minimum(np.minimum(np.minimum(u, 1 - u), np.minimum(v, 1 - v)), np.abs(r - 0.68)) * m
    return tone, d, i, j


def blocks(X, T, m=190.0):
    """Tumbling Blocks: rhombs in three values that read as cubes, now standing out, now hollow."""
    h = m * 0.8660254
    # hexagon centres
    yy = T / (1.5 * m)
    j0 = np.round(yy)
    best = None
    for dj in (-1, 0, 1):
        jj = j0 + dj
        off = np.where(jj % 2 == 0, 0.0, h)
        ii = np.round((X - off) / (2 * h))
        px, py = X - off - ii * 2 * h, T - jj * 1.5 * m
        r = px * px + py * py
        if best is None:
            best = [r, px, py, ii, jj]
        else:
            t = r < best[0]
            best = [np.where(t, r, best[0]), np.where(t, px, best[1]), np.where(t, py, best[2]), np.where(t, ii, best[3]),
                    np.where(t, jj, best[4])]
    _, px, py, ii, jj = best
    a = np.degrees(np.arctan2(py, px)) % 360
    face = np.where((a >= 30) & (a < 150), 0, np.where((a >= 150) & (a < 270), 1, 2))   # top, left, right
    tone = np.choose(face, [2, 0, 1])
    # distance to the three spokes and to the hexagon's rim
    d = np.full(px.shape, 1e9, np.float32)
    for deg in (30, 150, 270):
        cx, sy = np.cos(np.radians(deg)), np.sin(np.radians(deg))
        along = px * cx + py * sy
        d = np.where(along > 0, np.minimum(d, np.abs(-px * sy + py * cx)), d)
    rim = np.full(px.shape, 1e9, np.float32)
    for deg in (0, 60, 120, 180, 240, 300):
        rim = np.minimum(rim, h - (px * np.cos(np.radians(deg)) + py * np.sin(np.radians(deg))))
    return tone, np.minimum(d, rim), ii * 3 + face, jj


def geese(X, T, m=250.0):
    """Flying Geese: rows of triangles, all of them going the same way."""
    a = m * 0.5
    i, j = np.floor(X / a), np.floor(T / m)
    u, v = X / a - i, T / m - j - 0.5                           # u 0..1 along, v -0.5..0.5 across
    tip = 0.5 * (1 - u)                                         # broad behind, sharp ahead: they fly to the right
    inside = np.abs(v) < tip
    row = (j % 2 == 0)
    tone = np.where(inside, np.where(row, 2, 3), np.where(row, 1, 0))
    d = np.minimum(np.abs(np.abs(v) - tip) * m * 0.89, np.minimum(np.minimum(u, 1 - u) * a, (0.5 - np.abs(v)) * m))
    return tone, d, i, j


def kaleido(X, T, m=500.0):
    """Kaleidoscope: eight wedges round every crossing."""
    i, j = np.round(X / m), np.round(T / m)
    u, v = X / m - i, T / m - j
    a = np.degrees(np.arctan2(v, u)) + 22.5
    k = np.floor(a / 45.0) % 8
    corner = (np.abs(u) + np.abs(v)) > 0.71
    alt = ((i + j) % 2 == 0)
    tone = np.where(corner, 5, np.where((k % 2 == 0) ^ alt, 0, 3))
    inner = np.hypot(u, v) < 0.2
    tone = np.where(inner & ~corner, np.where((k % 2 == 0) ^ alt, 2, 1), tone)
    f = a / 45.0 - np.round(a / 45.0)
    r = np.hypot(u, v)
    d = np.minimum(np.abs(np.sin(np.radians(f * 45))) * r, np.minimum(0.5 - np.abs(u), 0.5 - np.abs(v)))
    d = np.minimum(d, np.abs(np.abs(u) + np.abs(v) - 0.71) * 0.707)
    d = np.minimum(d, np.abs(r - 0.2))
    return tone, d * m, i * 8 + k, j


# ---------------------------------------------------------------- where the cloth bends the pattern
def warp(x, T):
    """(x, T) -> the pattern's own coordinates. Nothing on the bed; more and more after it."""
    c = L.cw(x).astype(np.float32)
    X, Y = arc(x), np.asarray(T, np.float32)
    z = (L.ZC(x) + T).astype(np.float32)
    for (sx, sz, reach, turn) in SWIRLS:
        dx, dz = x - sx, z - sz
        near = np.abs(dx) < 3 * reach
        if not near.any():
            continue
        k = turn * np.exp(-(dx * dx + dz * dz) / (reach * reach))
        ca, sa = np.cos(k) - 1, np.sin(k)
        X, Y = X + np.where(near, dx * ca - dz * sa, 0), Y + np.where(near, dx * sa + dz * ca, 0)
    w = np.interp(c, [430, 620, 900, 1150, 1400, 1760, 1850, 2010, 2080], [0, .8, 1, .45, .3, .5, 1.1, .9, 0]).astype(np.float32)
    X = X + w * (85 * np.sin(T / 210.0 + x / 640.0) + 55 * np.sin(x / 330.0 - T / 420.0))
    Y = Y + w * (95 * np.sin(x / 410.0) + 60 * np.sin(x / 187.0 + T / 330.0))
    # the hand gathers the cloth: near the pinch there is more of it, and its lines run there
    dx, dz = x - L.PINCH["x"], z - L.PINCH["z"]
    r = np.hypot(dx, dz)
    g = 1.9 * np.exp(-r / 260.0) + 0.35 * np.exp(-r / 800.0)
    X, Y = X + dx * g, Y + dz * g
    return X.astype(np.float32), Y.astype(np.float32), c


#        name       from  to    the lattice's turn (degrees)
ZONES = [("star", -60, 455, 0.0), ("drunkard", 455, 985, 0.0), ("blocks", 985, 1405, 0.0), ("geese", 1405, 1800, 0.0),
         ("kaleido", 1800, 2072, 0.0), ("star", 2072, 2400, 0.0)]
_FN = dict(star=star, drunkard=drunkard, blocks=blocks, geese=geese, kaleido=kaleido)
_CELL = dict(star=250.0, drunkard=250.0, blocks=330.0, geese=250.0, kaleido=250.0)


def pieces(x, T):
    """(tone, seam distance, cell i, cell j, pattern coordinates, column) for points of the cloth."""
    X, Y, c = warp(x, T)
    tone = np.zeros(X.shape, np.int8)
    d = np.zeros(X.shape, np.float32)
    ci, cj = np.zeros(X.shape, np.int32), np.zeros(X.shape, np.int32)
    done = np.zeros(X.shape, bool)
    # which block a point belongs to is settled by whole patches, so one pattern runs out into the next patch by patch
    for n, (name, a, b, _turn) in enumerate(ZONES):
        m = _CELL[name]
        qi, qj = np.floor(X / m), np.floor(Y / m)
        jit = (h2(qi, qj, 17) - 0.5) * 84.0
        lim = b if n == len(ZONES) - 1 else b
        take = ~done & (c + jit < lim)
        if not take.any():
            continue
        XX, YY = X[take], Y[take]
        if name == "star" and n > 0:                             # the last bed is the first one in the mirror
            XX = -XX
        t, dd, i, j = _FN[name](XX, YY)
        # a patch of the last pattern that sticks out into this one has a seam too
        tone[take], d[take], ci[take], cj[take] = t, dd, i + 1000 * n, j
        done |= take
    return tone, d, ci, cj, X, Y, c


# ---------------------------------------------------------------- colour
def tones(c, i, j):
    """The six cloths a place has, as (L, chroma, hue) rows chosen by tone; every patch a little off, like dyed cloth."""
    h, ch = K.road_hue(c), K.road_chroma(c)
    r1, r2, r3 = h2(i, j, 1), h2(i, j, 2), h2(i, j, 3)
    #            main      deep       light     warm side  cold side  cream
    Ls = np.array([.585, .455, .765, .640, .560, .905], np.float32)
    Cs = np.array([1.18, 1.14, .82, 1.20, 1.16, .22], np.float32)
    Hs = np.array([0, -14, 16, 40, -40, 0], np.float32)
    return Ls, Cs, Hs, h, ch, r1, r2, r3


def HUE_OF(c, h):
    return np.mod(h, 360)


def paint(tone, i, j, X, Y, c, cell=250.0):
    """sRGB for the pieces, with their prints."""
    Ls, Cs, Hs, h, ch, r1, r2, r3 = tones(c, i, j)
    t = tone.astype(int)
    swap = r3 < 0.14                                             # now and then a neighbour's cloth: it was a scrap quilt once
    t = np.where(swap & (t == 0), 3, np.where(swap & (t == 1), 4, t))
    # yellow cloth has to be lighter than blue to look like a colour at all; dark yellow is only brown
    yellow = np.exp(-(((HUE_OF(c, h) - 88) / 44.0) ** 2)) * np.where(t == 5, 0, 1)
    LL = Ls[t] + (r1 - 0.5) * 0.045 + yellow * np.array([.115, .125, .07, .06, .10, 0], np.float32)[t]
    CC = Cs[t] * ch * (0.90 + 0.2 * r2)
    HH = h + Hs[t] + (r2 - 0.5) * 16
    HH = np.where(t == 5, 88 + (h - 88) * 0.0, HH)
    # prints: 0 plain, 1 dots, 2 stripes, 3 checks, 4 waves, 5 rings; repeats of 60 units and more, so they stay countable
    kind = np.floor(r2 * 7.99).astype(int)
    p = np.zeros(X.shape, np.float32)
    a, b = X / 62.0, Y / 62.0
    dots = np.hypot(a - np.floor(a) - .5, b - np.floor(b) - .5)
    p = np.where(kind == 1, np.clip((0.27 - dots) * 9, 0, 1), p)
    p = np.where(kind == 2, np.clip(np.sin(a * np.pi) * 3 + .5, 0, 1), p)
    p = np.where(kind == 3, ((np.floor(a) + np.floor(b)) % 2).astype(np.float32), p)
    p = np.where(kind == 4, np.clip(np.sin((b + .35 * np.sin(a * 2.2)) * np.pi) * 3 + .5, 0, 1), p)
    p = np.where(kind == 5, np.clip(np.sin(np.hypot(X % cell - cell / 2, Y % cell - cell / 2) / 13.0) * 3 + .5, 0, 1), p)
    sign = np.where(r1 > 0.5, 1.0, -1.0)
    amt = np.where(t == 5, .035, .062)
    LL = LL + p * sign * amt
    HH = HH + p * 14 * sign
    return K.oklch(LL.clip(0, 1), CC, HH)


def pattern(x, T):
    """(sRGB, seam distance, pattern coordinates, column) at points of the cloth."""
    x, T = np.asarray(x, np.float32), np.asarray(T, np.float32)
    tone, d, i, j, X, Y, c = pieces(x, T)
    return paint(tone, i, j, X, Y, c), d, X, Y, c


def seam_distance(x, T):
    return pieces(np.asarray(x, np.float32), np.asarray(T, np.float32))[1]


if __name__ == "__main__":
    from PIL import Image
    import sys
    step = float(sys.argv[1]) if len(sys.argv) > 1 else 4.0
    x = np.arange(L.xw(0), L.xw(L.W), step, dtype=np.float32)
    T = np.arange(950, -1500, -step, dtype=np.float32)
    XX, TT = np.meshgrid(x, T)
    rgb, d, X, Y, c = pattern(XX, TT)
    puff = 0.62 + 0.38 * (1 - np.exp(-d / 22.0))
    lines = np.where((TT < L.BACK(XX)) & (TT > -L.FRONT(XX)), 1.0, 0.6)
    im = Image.fromarray(((rgb * puff[..., None] * lines[..., None]).clip(0, 1) * 255).astype(np.uint8))
    out = L.OUT / "quilt_flat.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out)
    print(im.size, out)

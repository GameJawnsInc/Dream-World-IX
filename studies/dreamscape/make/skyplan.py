"""The sky as numbers: a sheet of tie-dyed cloth, a moon that is a button, a spiral, and the cut that turns out to be an eye.

Everything here is in the cloth layer's own canvas pixels. The dyes are one phase field, ``phase``; the game shows it as
three pictures laid over each other whose brightness goes up and down a third of a turn apart, and the sum of the three is
a wave that travels: 3p + 1.5q cos(phase - wt). The colours really flow, with three pictures and no film.
"""
from __future__ import annotations

import numpy as np

import colour as K
import layout as L

BOX = L.extent(L.FOLLOW["cloth"], wide=460)                     # x0, y0, x1, y1 of the layer
MOON = (806, 184, 33)                                           # col, row, radius
SPIRAL = (1042, 204)
EYE = (1482, 197, 165, 55, 45)                                  # col, row, half width, height above, height below
CUT = 150                                                       # how far the cut runs on to the left of the eye
SCISSORS = (1236, 203)                                          # their pivot
STARS = [(612, 134, 8), (655, 205, 6), (700, 128, 7), (731, 226, 6), (846, 134, 6), (598, 238, 5), (670, 262, 6), (866, 246, 6), (1110, 150, 7),
         (1130, 250, 5), (1088, 268, 6), (980, 148, 6), (1010, 262, 5), (770, 248, 5)]
HAT = [(850, 206, 8), (875, 200, 6), (896, 190, 6), (903, 166, 7), (922, 143, 9), (920, 175, 6), (926, 194, 6), (950, 200, 6), (980, 211, 8)]


def lids(x):
    """The eye's upper and lower edge over the column (rows above the middle are positive), 0 where it is shut; and the cut."""
    ec, _, a, up, lo = EYE
    t = np.clip((x - ec) / a, -1, 1)
    u = up * np.clip(1 - np.abs(t) ** 2.1, 0, 1) ** .86
    d = lo * np.clip(1 - np.abs(t) ** 2.0, 0, 1) ** .96
    s = np.clip((x - (ec - a - CUT)) / CUT, 0, 1)
    cut = np.where((x > ec - a - CUT) & (x < ec), 5.4 * s ** .8 * (1 + .18 * np.sin(x / 9.0)), 0)
    return np.maximum(u, cut * 1.05), np.maximum(d, cut * .85)


def grids(scale):
    x0, y0, x1, y1 = BOX
    w, h = int((x1 - x0) * scale), int((y1 - y0) * scale)
    c = x0 + (np.arange(w) + .5) / scale
    r = y0 + (np.arange(h) + .5) / scale
    return np.meshgrid(c, r)


def opening(C, R):
    """1 where the cloth is cut away, and the distance to its edge in px (positive on the cloth)."""
    from scipy.ndimage import distance_transform_edt as edt
    u, d = lids(C)
    y = EYE[1] - R
    inside = (y < u) & (y > -d) & (u + d > .3)
    s = abs(C[0, 1] - C[0, 0])
    return inside, (edt(~inside) - edt(inside)) * s


def phase(C, R):
    """The dyes' phase in radians: rings that come from the moon, a spiral, ovals that go into the eye."""
    from kit import vnoise
    p = np.stack([C / 150.0, R / 150.0], -1)
    wx, wy = 9 * vnoise(p, 21, 3), 9 * vnoise(p, 22, 3)
    x, y = C + wx, R + wy
    rm = np.hypot(x - MOON[0], y - MOON[1])
    ang = np.arctan2(y - MOON[1], x - MOON[0])
    f = 10.0 * np.log(rm + 26) + 9.5 * (1 - np.exp(-rm / 150.0))
    sx, sy = x - SPIRAL[0], (y - SPIRAL[1]) * 1.12
    rs, a = np.hypot(sx, sy), np.arctan2(sy, sx)
    f = f + 5 * a - 11.5 * np.log(rs + 6) - rs / 70.0
    z = ((x - EYE[0]) + 1j * (y - EYE[1]) * 1.35) / (EYE[2] * .92)
    w = np.sqrt(z - 1) * np.sqrt(z + 1)
    e = np.maximum(np.abs(z + w), np.abs(z - w))
    f = f - 11.0 * np.log(e + 1e-6) - 4.2 * e
    # the pleats of a cloth that was tied before it was dyed
    ring = lambda an, k, q: np.stack([np.cos(an) * k, np.sin(an) * k, q], -1)        # noqa: E731  (closes on itself)
    f = f + .55 * vnoise(ring(a, 2.4, np.log(rs + 9) * 1.2), 31, 2) * np.exp(-rs / 190)
    f = f + .55 * vnoise(ring(ang, 2.8, np.log(rm + 9)), 32, 2) * np.exp(-rm / 150)
    return f


def slope(f, step):
    """The phase's gradient in radians a px. The spiral's angle jumps by whole turns on one line; a wave does not notice."""
    e = np.exp(1j * f)
    gy, gx = np.gradient(e)
    return (gx * np.conj(e)).imag / step, (gy * np.conj(e)).imag / step


#      col     the dye's middle colour, and the two it swings between (L, chroma, hue)
_DYES = [(560, (.26, .10, 275), (.50, .15, 262), (.38, .15, 310)),
         (760, (.28, .11, 278), (.56, .15, 252), (.42, .17, 318)),
         (960, (.36, .15, 325), (.66, .19, 345), (.50, .17, 285)),
         (1120, (.38, .15, 305), (.62, .16, 330), (.56, .15, 262)),
         (1270, (.42, .11, 235), (.70, .12, 200), (.52, .16, 295)),
         (1480, (.40, .09, 190), (.72, .13, 165), (.50, .13, 250)),
         (1620, (.32, .10, 235), (.58, .13, 200), (.44, .15, 290)),
         (1760, (.26, .10, 275), (.50, .15, 250), (.38, .15, 310))]


def dyes(C):
    """The wave's three vectors at each column, as sRGB: (middle, cosine part, sine part). A channel's swing never exceeds half
    its middle, or the three pictures would have to be darker than black somewhere."""
    c = np.array([d[0] for d in _DYES], float)
    mid, a, b = (np.array([K.oklch(*d[k]) for d in _DYES]) for k in (1, 2, 3))
    lerp = lambda q: np.stack([np.interp(C, c, q[:, k]) for k in range(3)], -1)        # noqa: E731
    M, A, B = lerp(mid), lerp(a), lerp(b)
    mean = (A + B + M) / 3 * 1.0
    p, q = A - mean, (B - M) * .62
    swing = np.sqrt(p * p + q * q)
    k = np.minimum(1, .5 * mean / np.maximum(swing, 1e-4))
    return mean, p * k, q * k


def wave(C, R, f=None):
    """The three pictures (without the cloth's shading): each >= 0, to be shown at brightness 1 + cos(wt - k 120 deg)."""
    f = phase(C, R) if f is None else f
    m, p, q = dyes(C)
    out = []
    for k in range(3):
        s = f - k * 2 * np.pi / 3
        out.append((m / 3 + (2 / 3) * (p * np.cos(s)[..., None] + q * np.sin(s)[..., None])).clip(0, 1).astype(np.float32))
    return out


def shown(pictures, t):
    """What the game shows at the moment t (0..1 of a round)."""
    return sum(p * (1 + np.cos(2 * np.pi * (t - k / 3))) for k, p in enumerate(pictures))


if __name__ == "__main__":
    from PIL import Image
    C, R = grids(1.0)
    f = phase(C, R)
    w = wave(C, R, f)
    ins, d = opening(C, R)
    rows = []
    for t in (0, .33):
        im = shown(w, t)
        im = np.where(ins[..., None], np.array([.95, .93, .85]), im)
        rows.append(im)
    a = (np.concatenate(rows).clip(0, 1) * 255).astype(np.uint8)
    Image.fromarray(a).save(L.OUT / "skyplan_test.png")
    print(BOX, a.shape)

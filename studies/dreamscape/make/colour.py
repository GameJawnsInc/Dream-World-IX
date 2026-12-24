"""Colour: every hue in the dream is chosen in OKLCH, where equal numbers look equally light, and turned into sRGB here.

``road(col)`` is the panorama's colour law: the hue goes once round the wheel from the first bed to the last. Pure red
is left out of it on purpose: the only red thing in the picture is the thread.
"""
from __future__ import annotations

import numpy as np


def oklch(L, Ch, h):
    """Lightness 0..1, chroma, hue in degrees (arrays welcome) -> sRGB 0..1. Out-of-gamut colours lose chroma, not hue."""
    L, Ch, h = np.broadcast_arrays(np.asarray(L, np.float32), np.asarray(Ch, np.float32), np.asarray(h, np.float32))
    rgb = _lin(L, Ch, h)
    lo, hi = np.zeros_like(L), np.ones_like(L)
    bad = (rgb.min(-1) < -1e-4) | (rgb.max(-1) > 1.0001)
    if bad.any():
        for _ in range(9):
            mid = (lo + hi) / 2
            r = _lin(L, Ch * mid, h)
            ok = (r.min(-1) >= -1e-4) & (r.max(-1) <= 1.0001)
            lo, hi = np.where(ok, mid, lo), np.where(ok, hi, mid)
        rgb = np.where(bad[..., None], _lin(L, Ch * lo, h), rgb)
    return to_srgb(rgb.clip(0, 1))


def _lin(L, Ch, h):
    a, b = Ch * np.cos(np.radians(h)), Ch * np.sin(np.radians(h))
    l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return np.stack([4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
                     -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
                     -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s], -1).astype(np.float32)


def to_oklab(srgb):
    c = to_linear(np.asarray(srgb, np.float32))
    l = np.cbrt(0.4122214708 * c[..., 0] + 0.5363325363 * c[..., 1] + 0.0514459929 * c[..., 2])
    m = np.cbrt(0.2119034982 * c[..., 0] + 0.6806995451 * c[..., 1] + 0.1073969566 * c[..., 2])
    s = np.cbrt(0.0883024619 * c[..., 0] + 0.2817188376 * c[..., 1] + 0.6299787005 * c[..., 2])
    return np.stack([0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
                     1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
                     0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s], -1)


def to_srgb(c):
    c = np.clip(c, 0, None)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.power(c, 1 / 2.4) - 0.055).astype(np.float32)


def to_linear(c):
    c = np.asarray(c, np.float32)
    return np.where(c <= 0.04045, c / 12.92, np.power((c + 0.055) / 1.055, 2.4)).astype(np.float32)


# canvas column -> the road's hue: violet, blue, teal, green, gold, orange, coral, pink, magenta, violet
_HUE = np.array([(0, 300), (300, 292), (430, 280), (600, 252), (780, 222), (940, 196), (1060, 168), (1180, 142),
                 (1300, 116), (1400, 95), (1520, 76), (1640, 60), (1760, 42), (1850, 20), (1950, -8), (2060, -36),
                 (2160, -56), (2304, -60)], float)
_CHR = np.array([(0, .125), (430, .135), (700, .125), (1100, .125), (1400, .13), (1640, .145), (1790, .125), (1900, .13),
                 (2060, .15), (2304, .125)], float)


def road_hue(col):
    return np.interp(col, _HUE[:, 0], _HUE[:, 1])


def road_chroma(col):
    return np.interp(col, _CHR[:, 0], _CHR[:, 1])


THREAD = tuple(oklch(0.55, 0.22, 25).tolist())            # the one red thing
CREAM = tuple(oklch(0.93, 0.03, 88).tolist())
GOLD = tuple(oklch(0.78, 0.14, 84).tolist())
NIGHT = tuple(oklch(0.20, 0.07, 285).tolist())

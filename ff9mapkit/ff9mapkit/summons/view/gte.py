r"""THE INTEGER GTE -- the special-effect plugin's own projection, as a pure reference.

The plugin is a PS1 geometry kernel: it projects every vertex with the GTE's fixed-point ``RTPS`` and
hands Memoria already-projected screen primitives. Every view gate (studies/summon-viewing-export) scores
a written camera or pose against THIS arithmetic, not against a float pinhole, because the integer pipeline
is what put each primitive where it is.

THE ARITHMETIC (measured against the plugin's own primitives: 99.0% of 2,771,621 creature primitives of 17
summon casts reproduce exactly with the floor division below; an OFY+1 control falls to 0-3%):

* matrices are fixed point, ``4096 = 1.0``; a 3x3 rotation is 9 signed words, a translation 3 integers;
* a bone is composed into the view first: ``LR = (M.R @ B.R) >> 12``, ``LT = ((M.R @ B.t) >> 12) + M.t``;
* ``RTPS``: ``MAC = (LR @ v + (LT << 12)) >> 12``; ``IR = clamp(MAC, -0x8000, 0x7FFF)``;
  ``SZ = clamp(MAC.z, 0, 0xFFFF)``; ``q = min((H << 16) // SZ, 0x1FFFF)`` (``0x1FFFF`` when ``SZ == 0``);
  ``SX = clamp(OFX + ((IR.x * q) >> 16), -1024, 1023)``, likewise ``SY`` with ``OFY``.

``>>`` is an arithmetic (floor) shift, as Python's is. ``OFX/OFY`` were 160/120 on every frame of all 18
creature casts measured, on a 320x240 PSX plane of which Memoria shows the top 320x220. ``H`` is the focal
distance in screen pixels (what ``summon-rescore`` edits).

:func:`pinhole` is the float camera a viewer can carry (``yfov = 2 * atan(120 / H)``, 4:3). It agrees with
:func:`rtps` to about a pixel on ordinary frames; it cannot follow the GTE's saturation near the camera
(``q`` clamps), its +-1024 screen clamp, or its always-floor truncation. Pure functions; no I/O.
"""
from __future__ import annotations

import math
from typing import Sequence, Tuple

__all__ = [
    "ONE", "SCREEN_W", "SCREEN_H", "VISIBLE_H", "OFX", "OFY",
    "matrix_from_words", "compose", "divide", "rtps", "project", "pinhole", "yfov",
]

ONE = 4096                       # fixed-point 1.0
SCREEN_W, SCREEN_H = 320, 240    # the PSX plane the plugin projects onto
VISIBLE_H = 220                  # the rows Memoria shows (the top 320x220)
OFX, OFY = 160, 120              # the screen offsets the plugin installs (constant on every frame measured)

Mat3 = Sequence[Sequence[int]]
Vec3 = Sequence[int]


def matrix_from_words(words: Sequence[int]) -> Tuple[Tuple[Tuple[int, int, int], ...], Tuple[int, int, int]]:
    """The 12-number matrix the plugin stores (9 rotation words, row-major, then 3 translation integers)
    -> ``(R, t)``."""
    if len(words) != 12:
        raise ValueError(f"a GTE matrix is 12 numbers (9 rotation + 3 translation), got {len(words)}")
    r = tuple(tuple(int(words[3 * i + j]) for j in range(3)) for i in range(3))
    return r, (int(words[9]), int(words[10]), int(words[11]))


def compose(mr: Mat3, mt: Vec3, br: Mat3, bt: Vec3):
    """A bone's world matrix composed into the view: ``(LR, LT)`` with the plugin's ``>> 12`` truncation."""
    lr = tuple(tuple(sum(mr[i][k] * br[k][j] for k in range(3)) >> 12 for j in range(3)) for i in range(3))
    lt = tuple((sum(mr[i][k] * bt[k] for k in range(3)) >> 12) + mt[i] for i in range(3))
    return lr, lt


def _clamp(v: int, lo: int, hi: int) -> int:
    return lo if v < lo else hi if v > hi else v


def divide(h: int, sz: int) -> int:
    """The perspective factor ``q``: ``(H << 16) // SZ`` FLOOR division (the GTE's own rounded "UNR" divide
    matched fewer primitives: 98.17% against 99.24% on Ramuh), saturating at ``0x1FFFF``, which is also what
    ``SZ <= 0`` gives."""
    return min((int(h) << 16) // sz, 0x1FFFF) if sz > 0 else 0x1FFFF


def rtps(lr: Mat3, lt: Vec3, v: Vec3, h: int, ofx: int = OFX, ofy: int = OFY) -> Tuple[int, int, int]:
    """One vertex through the GTE: ``(SX, SY, MAC.z)`` -- screen pixels and the unclamped view depth."""
    mac = [(sum(lr[i][k] * v[k] for k in range(3)) + (lt[i] << 12)) >> 12 for i in range(3)]
    ir0, ir1 = _clamp(mac[0], -0x8000, 0x7FFF), _clamp(mac[1], -0x8000, 0x7FFF)
    q = divide(h, _clamp(mac[2], 0, 0xFFFF))
    sx = _clamp(((ir0 * q) >> 16) + ofx, -1024, 1023)
    sy = _clamp(((ir1 * q) >> 16) + ofy, -1024, 1023)
    return sx, sy, mac[2]


def project(m_words: Sequence[int], h: int, v: Vec3, *, bone_words: Sequence[int] = None,
            ofx: int = OFX, ofy: int = OFY) -> Tuple[int, int, int]:
    """Convenience: a view matrix (12 words), H and a vertex (in the bone's space when ``bone_words`` -- the
    bone's 12-word world matrix -- is given, else in world space) -> ``(SX, SY, MAC.z)``."""
    mr, mt = matrix_from_words(m_words)
    if bone_words is None:
        br, bt = ((ONE, 0, 0), (0, ONE, 0), (0, 0, ONE)), (0, 0, 0)
    else:
        br, bt = matrix_from_words(bone_words)
    lr, lt = compose(mr, mt, br, bt)
    return rtps(lr, lt, v, h, ofx, ofy)


def pinhole(m_words: Sequence[int], h: float, v: Sequence[float], *, ofx: float = OFX,
            ofy: float = OFY) -> Tuple[float, float, float]:
    """The float pinhole a viewer camera reproduces: world point -> ``(sx, sy, depth)`` with the view
    rotation taken as ``R / 4096`` and no truncation or clamping."""
    mr, mt = matrix_from_words(m_words)
    x, y, z = (sum(mr[i][k] * v[k] for k in range(3)) / ONE + mt[i] for i in range(3))
    if z <= 0:
        return float("nan"), float("nan"), z
    return ofx + x * h / z, ofy + y * h / z, z


def yfov(h: float, half_height: float = SCREEN_H / 2) -> float:
    """The vertical field of view (radians) of focal distance ``h`` on the 240-row plane."""
    return 2.0 * math.atan(half_height / float(h))

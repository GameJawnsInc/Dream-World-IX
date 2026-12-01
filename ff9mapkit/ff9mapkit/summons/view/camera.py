r"""THE CAST CAMERA -- the plugin's per-frame view matrix and focal distance as a glTF camera, view frame.

The plugin projects with the GTE (``summons.view.gte``): camera space ``c = R w + t`` (x right, y down,
z forward; ``R`` = the 9 rotation words / 4096, ``t`` = the 3 translation integers), then
``sx = OFX + c.x * H / c.z``. A glTF camera looks down its local -Z with +Y up, so its local coordinates
are ``g = Rx c`` (``Rx = diag(1,-1,-1)``). In the view frame (``frame.py``: ``p = Rx w * s``) that gives

* position ``C = view_point(-R^-1 t)`` -- the EXACT optical centre, solved with the raw fp12 ``R``;
* rotation ``Q = polar(Rx R Rx)^T`` -- the nearest proper rotation to ``Rx R^T Rx`` (``R`` is fp12 and not
  quite orthonormal; the polar factor is the closest rotation, and since ``C`` is exact the residual is
  an angle, not a drift that grows with distance -- 0.23 px measured, against 248 px at p99 for a camera
  re-anchored at the creature);
* ``yfov = 2 atan(120 / H)`` on the 320x240 plane (aspect 4:3; Memoria shows its top 220 rows).

``det Q = +1``: an ordinary camera, no mirror (the legacy negate-Y frame needed a det -1 camera).

Degenerate frames are HELD: a view matrix that is all zero, not invertible, or MIRRORED (``det R`` below
+0.5; every stock frame measured is +0.9967..+0.9996, and Ark ef381 f422 is all zero) repeats the previous
frame's camera and is listed in ``notes`` -- a mirrored matrix has no proper camera, and writing one anyway
would put the scene behind it. Keys are one per plugin frame, on strictly
increasing frames (``frame.strict_frames``: the plugin repeats its last frameIndex). Pure Python.
"""
from __future__ import annotations

import math
from typing import List, Optional, Sequence, Tuple

from . import frame as F
from . import gte

__all__ = ["CameraKey", "native_camera", "camera_track", "quat_from_matrix", "matrix_from_quat", "polar"]

Mat = List[List[float]]


def _det(m: Sequence[Sequence[float]]) -> float:
    return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
            + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))


def _inv(m: Sequence[Sequence[float]]) -> Mat:
    d = _det(m)
    c = [[m[(j + 1) % 3][(i + 1) % 3] * m[(j + 2) % 3][(i + 2) % 3]
          - m[(j + 1) % 3][(i + 2) % 3] * m[(j + 2) % 3][(i + 1) % 3] for j in range(3)] for i in range(3)]
    return [[c[i][j] / d for j in range(3)] for i in range(3)]


def _t(m: Sequence[Sequence[float]]) -> Mat:
    return [[m[j][i] for j in range(3)] for i in range(3)]


def polar(m: Sequence[Sequence[float]], iterations: int = 12) -> Mat:
    """The orthogonal polar factor of a near-orthogonal 3x3 (Newton: ``Q <- (Q + Q^-T) / 2``) -- the
    rotation closest to ``m`` in the Frobenius sense (what an SVD's ``U V^T`` gives)."""
    q = [list(r) for r in m]
    for _ in range(iterations):
        it = _t(_inv(q))
        q = [[(q[i][j] + it[i][j]) / 2.0 for j in range(3)] for i in range(3)]
    return q


def quat_from_matrix(m: Sequence[Sequence[float]]) -> List[float]:
    """A proper rotation matrix -> unit quaternion ``(x, y, z, w)``."""
    tr = m[0][0] + m[1][1] + m[2][2]
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2
        q = [(m[2][1] - m[1][2]) / s, (m[0][2] - m[2][0]) / s, (m[1][0] - m[0][1]) / s, 0.25 * s]
    else:
        i = max(range(3), key=lambda k: m[k][k])
        j, k = (i + 1) % 3, (i + 2) % 3
        s = math.sqrt(max(1e-30, 1.0 + m[i][i] - m[j][j] - m[k][k])) * 2
        q = [0.0, 0.0, 0.0, 0.0]
        q[i] = 0.25 * s
        q[j] = (m[j][i] + m[i][j]) / s
        q[k] = (m[k][i] + m[i][k]) / s
        q[3] = (m[k][j] - m[j][k]) / s
    n = math.sqrt(sum(c * c for c in q))
    return [c / n for c in q]


def matrix_from_quat(q: Sequence[float]) -> Mat:
    x, y, z, w = q
    return [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]


class CameraKey(tuple):
    """``(frame, translation[3], rotation xyzw[4], yfov, H)``."""
    __slots__ = ()

    def __new__(cls, frame, translation, rotation, yfov, h):
        return super().__new__(cls, (frame, translation, rotation, yfov, h))

    frame = property(lambda s: s[0])
    translation = property(lambda s: s[1])
    rotation = property(lambda s: s[2])
    yfov = property(lambda s: s[3])
    H = property(lambda s: s[4])


def native_camera(m_words: Sequence[int], h: int, s: float = F.SCALE) -> Optional[Tuple[List[float], List[float], float]]:
    """One frame's ``(translation, rotation, yfov)`` in the view frame, or None for a degenerate matrix."""
    mr, mt = gte.matrix_from_words(m_words)
    r = [[v / gte.ONE for v in row] for row in mr]
    if _det(r) < 0.5 or h <= 0:                                # zero, singular, or mirrored: no proper camera
        return None
    ri = _inv(r)
    centre = [-sum(ri[i][k] * mt[k] for k in range(3)) for i in range(3)]
    sg = (1.0, -1.0, -1.0)
    rxrrx = [[sg[i] * r[i][j] * sg[j] for j in range(3)] for i in range(3)]
    q = _t(polar(rxrrx))
    if _det(q) < 0.5:                                          # cannot happen for det r > 0; never write a mirror
        return None
    return F.view_point(centre, s), quat_from_matrix(q), gte.yfov(h)


def camera_track(rows: Sequence[dict], s: float = F.SCALE) -> Tuple[List[CameraKey], List[str]]:
    """``(keys, notes)`` for a capture's camera rows: one key per strictly increasing frame, degenerate
    frames holding the previous camera (each noted)."""
    keys: List[CameraKey] = []
    notes: List[str] = []
    prev = None
    held = []
    for _row_i, f in F.strict_frames([r["frame"] for r in rows]):
        r = rows[_row_i]
        cam = native_camera(r["M"], r["H"], s)
        if cam is None:
            held.append(f)
            if prev is None:
                continue                                       # nothing to hold yet: the key is skipped
            cam = prev
        prev = cam
        keys.append(CameraKey(f, cam[0], cam[1], cam[2], r["H"]))
    if held:
        notes.append("held the previous camera on %d frame(s) with a degenerate or mirrored view matrix: %s"
                     % (len(held), held[:12]))
    offs = {(r["OFX"], r["OFY"]) for r in rows}
    if offs != {(gte.OFX, gte.OFY)}:
        notes.append("the screen offsets are not always (160, 120): %s -- the camera is centred, so those "
                     "frames are off by the difference" % sorted(offs))
    return keys, notes

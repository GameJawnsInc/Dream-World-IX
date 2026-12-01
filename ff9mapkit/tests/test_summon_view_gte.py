"""The integer GTE reference (``summons.view.gte``): the plugin's own fixed-point projection, checked on
hand-computed values, its floor/clamp edges, and against the float pinhole a viewer camera carries.

Synthetic numbers only; no container, no plugin.
"""
from __future__ import annotations

import math

import pytest

from ff9mapkit.summons.view import gte as Q

IDENT = [Q.ONE, 0, 0, 0, Q.ONE, 0, 0, 0, Q.ONE, 0, 0, 0]


def _rot_words(yaw, pitch, t=(0, 0, 0)):
    """A rotation (yaw about y, then pitch about x) as the plugin stores it: rounded fp12 words + t."""
    cy, sy, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
    ry = [[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]
    rx = [[1, 0, 0], [0, cp, -sp], [0, sp, cp]]
    r = [[sum(rx[i][k] * ry[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    return [round(r[i][j] * Q.ONE) for i in range(3) for j in range(3)] + list(t)


def test_a_hand_computed_vertex():
    # q = (500 << 16) // 1000 = 32768; 100*q >> 16 = 50; 50*q >> 16 = 25
    assert Q.project(IDENT, 500, (100, 50, 1000)) == (210, 145, 1000)


def test_the_shift_floors_toward_minus_infinity():
    # -101 * 32768 >> 16 == floor(-50.5) == -51 (a truncating division would give -50)
    sx, _sy, _z = Q.project(IDENT, 500, (-101, 0, 1000))
    assert sx == Q.OFX - 51


def test_q_saturates_near_the_camera_and_the_screen_clamps():
    # SZ = 1: q clamps to 0x1FFFF instead of H << 16
    sx, _, sz = Q.project(IDENT, 500, (1, 0, 1))
    assert sz == 1 and sx == Q.OFX + ((1 * 0x1FFFF) >> 16)
    # a point far off-axis pins to the +-1024 screen clamp
    sx, sy, _ = Q.project(IDENT, 500, (30000, -30000, 100))
    assert (sx, sy) == (1023, -1024)
    # behind the camera plane: SZ clamps to 0 and q to 0x1FFFF (a q of 0 would leave SX at OFX);
    # MAC.z is still reported unclamped
    assert Q.project(IDENT, 500, (1, 0, -50)) == (Q.OFX + 1, Q.OFY, -50)


def test_divide_is_a_floor_division_that_saturates():
    # (420 << 16) / 999 = 27552.67: floor 27552, where the GTE's rounded "UNR" divide gives 27553
    assert Q.divide(420, 999) == 27552
    assert Q.divide(1, 1) == 65536 and Q.divide(2, 1) == 0x1FFFF       # saturation
    assert Q.divide(500, 0) == 0x1FFFF and Q.divide(500, -3) == 0x1FFFF


def test_compose_floors_like_the_plugin():
    # two rotations that do not commute (Rx 30 deg, Ry 30 deg + t), with negative products that do not
    # divide by 4096: -1774 and -8 are floors of x.5 values, so rounding, truncation toward zero and the
    # swapped order B*M each give a different answer (checked when these numbers were chosen)
    a = [4096, 0, 0, 0, 3547, -2048, 0, 2048, 3547, 0, 0, 0]
    b = [3547, 0, 2048, 0, 4096, 0, -2048, 0, 3547, 5, -7, 3]
    lr, lt = Q.compose(*Q.matrix_from_words(a), *Q.matrix_from_words(b))
    assert lr == ((3547, 0, 2048), (1024, 3547, -1774), (-1774, 2048, 3071))
    assert lt == (5, -8, -1)
    # a bone-space vertex is moved by the bone before the view
    assert Q.project(IDENT, 500, (0, 0, 1000), bone_words=IDENT[:9] + [0, 0, 1000]) == (160, 120, 2000)


def test_the_mac_floors_like_the_plugin():
    # MAC = (4095 * v + (t << 12)) >> 12 with v = (-3, 5, 1): floor (-3, 4, 1000); rounding would give
    # (-3, 5, 1001) and truncation toward zero (-2, 4, 1000) -- each moves SX, SY or SZ
    lr = ((4095, 0, 0), (0, 4095, 0), (0, 0, 4095))
    assert Q.rtps(lr, (0, 0, 1000), (-3, 5, 1), 420) == (158, 121, 1000)


def test_matrix_from_words_wants_twelve_numbers():
    with pytest.raises(ValueError):
        Q.matrix_from_words([1, 2, 3])


def test_the_float_pinhole_agrees_with_the_integer_gte_to_about_a_pixel():
    m = _rot_words(0.7, -0.3, t=(150, -80, 3000))
    errs = []
    for x in range(-2000, 2001, 400):
        for y in range(-1500, 1501, 500):
            for z in range(-2000, 6001, 2000):
                isx, isy, iz = Q.project(m, 420, (x, y, z))
                if iz < 500 or not (-1024 < isx < 1023 and -1024 < isy < 1023):
                    continue
                fsx, fsy, _ = Q.pinhole(m, 420, (x, y, z))
                errs.append(max(abs(fsx - isx), abs(fsy - isy)))
    assert len(errs) > 100
    assert max(errs) < 2.0 and sorted(errs)[len(errs) // 2] < 1.0
    # control: the transposed rotation (a camera-from-world / world-from-camera mix-up) is far off
    mt = [m[3 * j + i] for i in range(3) for j in range(3)] + m[9:]
    bad = [abs(Q.pinhole(mt, 420, (x, 0, 2000))[0] - Q.project(m, 420, (x, 0, 2000))[0])
           for x in range(-2000, 2001, 400)]
    assert max(bad) > 20


def test_yfov_of_the_240_row_plane():
    assert math.degrees(Q.yfov(120)) == pytest.approx(90.0)
    assert math.degrees(Q.yfov(256)) == pytest.approx(2 * math.degrees(math.atan(120 / 256)))

"""The red thread. It is tied to the first bed and to the last, and it is the only red thing in between."""
from __future__ import annotations

import numpy as np

import bed
import colour as K
import hand
import hats
import kit
import layout as L
import road
import sewing

R = 13.5


def lying(pts, n):
    """A line that lies on the quilt through (col, T) points."""
    q = kit.spline(np.array([[float(L.xw(c)), float(L.ZC(L.xw(c))) + t, 0] for c, t in pts]), n)
    x, z = q[:, 0], q[:, 1]
    y = L.height(x, z) + road.relief(x, z - L.ZC(x)) + R * .8
    from scipy.ndimage import gaussian_filter1d
    y = np.maximum(gaussian_filter1d(y, 2.0), y - 3)
    return np.stack([x, y, z], 1)


def hang(a, b, sag, n):
    t = np.linspace(0, 1, n)[:, None]
    return a + (b - a) * t - np.array([0, 1.0, 0]) * sag * 4 * t * (1 - t)


def around(c, d, r, turns, n, rise=0.0, start=0.0):
    d = d / np.linalg.norm(d)
    e1 = np.cross(d, [0, 0, 1.0]) if abs(d[2]) < .9 else np.cross(d, [0, 1.0, 0])
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(d, e1)
    t = np.linspace(0, 1, n)
    a = start + t * turns * 2 * np.pi
    return c + (e1[None] * np.cos(a)[:, None] + e2[None] * np.sin(a)[:, None]) * r + d[None] * (t - .5)[:, None] * rise


def ends():
    zl = bed.ZB - 468
    a = np.array([L.BED_L["head"] + 1604, 452.0, zl])
    b = np.array([L.BED_R["head"] - 1604, 452.0, zl])
    return a, b


def bow(st, mat, c, right, up, out, s=1.0, r=9.0):
    """A bow tied at c: two loops, two ends."""
    t = np.linspace(0, 2 * np.pi, 60)
    for sg in (-1, 1):
        lp = c + np.outer(sg * (np.sin(t / 2) ** 1.3) * 78 * s * np.cos((t - np.pi) * .16), right) + \
            np.outer(np.sin(t) * 30 * s + np.sin(t / 2) * 26 * s, up) + np.outer(np.sin(t / 2) * 10 * s, out)
        st.tube("bowloop", lp, r, mat, 10)
        q = np.linspace(0, 1, 30)
        en = c + np.outer(sg * (q * 40 + 14 * np.sin(q * 5)) * s, right) - np.outer(q * 118 * s, up) + np.outer(10 * np.sin(q * 3) * s, out)
        st.tube("bowend", en, r, mat, 10)
    st.lathe("bowknot", [(0, 16 * s), (13 * s, 9 * s), (17 * s, 0), (13 * s, -9 * s), (0, -16 * s)], c, mat, 20)


def path():
    """The whole way in pieces that each stay a smooth line."""
    a, b = ends()
    B = hats.HATS[1]
    stem = hats.foot(B)
    eye = sewing.eye_of_needle()
    fc, fd, fr = hand.ring_place()
    out = []
    first = lying([(338, -330), (372, -250), (430, -60), (486, 60), (530, 210), (580, 330), (622, 470)], 220)
    out.append(np.concatenate([hang(a + [14, -10, 0], first[0], 60, 30)[:-1], first]))
    w = around(stem + [0, 150, 0], np.array([0, 1.0, 0]), B[4] * 1.16, 2.0, 160, 70, start=2.6)
    out.append(np.concatenate([hang(first[-1], w[0], 20, 16)[:-1], w]))
    second = lying([(690, 505), (724, 210), (780, 90), (850, 150), (920, 40), (985, -110), (1040, -40), (1066, 160)], 340)
    out.append(np.concatenate([hang(w[-1], second[0], 26, 18)[:-1], second]))
    up = hang(second[-1], eye + [0, 0, -20], 130, 70)
    down0 = lying([(1196, 180), (1240, 60), (1290, -60), (1340, -40), (1420, 60), (1500, 200), (1545, 330)], 260)
    down = hang(eye + [0, 0, 20], down0[0], 170, 70)
    out.append(np.concatenate([up, down[1:-1], down0]))
    rg = around(fc, fd, fr * 1.07, 2.0, 90, 34, start=1.0)
    out.append(np.concatenate([hang(down0[-1], rg[0], 60, 40)[:-1], rg]))
    # from the finger through the air to the last bed: long slack loops in front of the sky
    p = [fc + fd * -fr * .2 + [fr * .7, 0, -fr * .8], L.unproject(1700, 212, -1300), L.unproject(1772, 236, -1500), L.unproject(1838, 214, -1500),
         L.unproject(1902, 232, -1500), L.unproject(1966, 206, -1600), b + [-18, 6, -14]]
    out.append(kit.spline(np.array(p), 300))
    return out


def build(st):
    red = kit.cloth("thread", K.THREAD, weave=.5, scale=60, sheen=.35, rough=.6, mottling=.05, tint=(1.0, .75, .7))
    for k, C in enumerate(path()):
        n = np.linalg.norm(np.diff(C, axis=0), axis=1).sum()
        C = kit.spline(C, max(40, int(n / 11)))
        st.tube(f"red{k}", C, R, red, 12, twist=n / 105.0, squash=.72)
    a, b = ends()
    for c in (a, b):
        st.tube("redring", around(c, np.array([0, 1.0, 0]), 33, 2.5, 80, 34), 10, red, 10)
        bow(st, red, c + [0, 6, -36], np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), np.array([0, 0, -1.0]), .8)
    fc, fd, fr = hand.ring_place()
    out = np.array([-.2, .35, -.92])
    right = np.cross(out, [0, 1.0, 0])
    bow(st, red, fc + out * fr * 1.08, right / np.linalg.norm(right), np.array([0, 1.0, 0]), out, 1.15, 10)
    # under the last quilt it goes in: a last end, from the post to the one asleep
    e = L.BED_R["head"]
    pts = np.stack([np.linspace(b[0] + 30, e - 960, 70), np.zeros(70), bed.ZB - 400 + 330 * np.linspace(0, 1, 70) ** 1.2 + 40 * np.sin(np.linspace(0, 7, 70))], 1)
    pts[:, 1] = L.height(pts[:, 0], pts[:, 2]) + road.relief(pts[:, 0], pts[:, 2] - L.ZC(pts[:, 0])) + R * .7
    st.tube("redlast", np.concatenate([hang(b + [20, 0, 0], pts[0], 24, 12)[:-1], pts]), R, red, 12, twist=9, squash=.72)

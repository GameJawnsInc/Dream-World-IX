"""What the road is losing: patches that come off its edges and go up, getting smaller, to where the eye is."""
from __future__ import annotations

import numpy as np

import colour as K
import kit
import layout as L
import quilt as Q

GOAL = (1958, 196)                           # where on the canvas they all go (the eye, as one sees it from the road's middle there)


def patch_picture(seed, col):
    n = 128
    v, u = np.mgrid[0:n, 0:n] / (n - 1.0)
    X, Y = u * 250 + 250 * (seed * 7 % 40), v * 250 + 250 * (seed * 13 % 40)
    t = np.full((n, n), [0, 2, 3, 5, 1, 3, 2, 4][seed % 8])
    i, j = np.full((n, n), seed * 31 % 97), np.full((n, n), seed * 17 % 89)
    c = np.full((n, n), float(col), np.float32)
    rgb = Q.paint(t, i, j, X, Y, c)
    d = np.minimum(np.minimum(u, 1 - u), np.minimum(v, 1 - v)) * 250
    st = np.clip(1 - np.abs(d - 26) / 5, 0, 1) * (np.sin((X + Y) / 7.0) > -.2)
    rgb = rgb * (.6 + .4 * np.clip(d / 9, 0, 1))[..., None]
    rgb = rgb + (np.array(K.CREAM) - rgb) * (st * .7)[..., None]
    return rgb


#          col    T    up   size  turn  tilt (x, z)
STILL = [(1842, 402, 60, 215, .3, (-.5, .35)), (1886, 470, 120, 205, 1.1, (.25, .7)), (1928, 418, 78, 210, 2.0, (.6, .25)), (1962, 492, 165, 190, .7, (-.2, .9)),
         (1996, 430, 95, 200, 1.6, (.4, .5)), (1868, -486, -70, 215, .5, (.5, -.5)), (1922, -520, -190, 200, 1.4, (-.5, -.7)), (1970, -470, -110, 205, .2, (.35, -.9))]


def sheet(c, size, nrm, turn, curl, n=15):
    nrm = np.asarray(nrm, float) / np.linalg.norm(nrm)
    e = np.array([1.0, 0, 0]) if abs(nrm[0]) < .9 else np.array([0, 1.0, 0])
    e1 = e - nrm * (e @ nrm)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(nrm, e1)
    a, b = e1 * np.cos(turn) + e2 * np.sin(turn), e2 * np.cos(turn) - e1 * np.sin(turn)
    u, v = np.meshgrid(np.linspace(-.5, .5, n), np.linspace(-.5, .5, n), indexing="ij")
    puff = .055 * (1 - np.exp(-np.minimum(.5 - np.abs(u), .5 - np.abs(v)) * 14))
    h = curl * (u * u - .08) + curl * .5 * u * v
    return c + size * (u[..., None] * a + v[..., None] * b), (h, puff, nrm, size), np.stack([u + .5, v + .5], -1)


def build(st):
    mats = []
    for k in range(16):
        col = 1790 + 17 * k
        mats.append(kit.cloth(f"loose{k}", img=kit.image(f"loose{k}", patch_picture(k, col)), weave=.2, sheen=.35, mottling=.05, translucent=.25))
    rng = np.random.default_rng(8)
    th = kit.cloth("holding", K.CREAM, weave=.3, sheen=.3)
    for k, (col, T, up, size, turn, tl) in enumerate(STILL):
        c = L.at(col, T, up)
        P, (h, puff, nr, size), uv = sheet(c, size, (tl[0], 1.0, -tl[1] - .5), turn, rng.uniform(-1.3, 1.3))
        m = mats[(k * 5) % 16]
        st.grid(f"loose{k}a", P + nr * ((h + puff) * size)[..., None], m, uv)
        st.grid(f"loose{k}b", (P + nr * ((h - puff) * size)[..., None])[::-1], m, uv[::-1])
        # it still hangs by a stitch or two
        a = P[7, 7] + nr * (h[7, 7] * size)
        for j in range(2):
            corner = P[0 if j else 14, 0]
            b = L.at(col + (j * 2 - 1) * 9, (L.BACK(L.xw(col)) - 60) if T > 0 else -(L.FRONT(L.xw(col)) - 60), 4)
            mid = (corner + b) / 2 + [0, -26 - 10 * j, 0]
            st.tube(f"holding{k}{j}", kit.spline([corner, mid, b], 20), 2.6, th, 6)

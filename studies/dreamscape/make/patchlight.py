"""The quilt comes alive: which patch every texel belongs to, and the moment at which that patch is brightest.

Three pictures that swing a third of a turn apart add up to ``light * (1 + cos(phase - time) / 2)`` for ANY picture of phases
(``skyplan``). Here every patch of the quilt has one phase, and the blocks do what they were always drawn to do:

    Drunkard's Path   the light wanders through the bent lattice, round the hats
    Tumbling Blocks   it goes round the three faces of every cube, so the cubes stand out, turn hollow, stand out
    Flying Geese      it runs from goose to goose: they fly to the hand and past it
    Kaleidoscope      it goes round the eight wedges, one block this way, its neighbours that way
    Ohio Star         the first bed lies still. The last one breathes, all of it at once

Red, green and blue do not come at the same moment, so a patch changes its colour and not only its brightness.
"""
from __future__ import annotations

import numpy as np

import hats
import layout as L
import quilt as Q
import road

TAU = 2 * np.pi
TURN = np.array([-.17, .02, .20]) * TAU                         # how much later green and blue come than red


def cloth(x, y, z):
    """World points on the quilt -> (x, T) of the cloth: on the lying part, and down the hanging part by its folds."""
    x, y, z = (np.asarray(a, float) for a in (x, y, z))
    T = z - L.ZC(x)
    hang = T < -L.FRONT(x) - 2
    a, b = x[hang], y[hang]
    u = a.copy()
    for _ in range(5):
        down = np.clip(L.height(u, L.ZC(u) - L.FRONT(u)) - road.ROLL - b, 0, None)
        k = np.clip(down / 420.0, 0, 1)
        u = a + .42 * road.fold_depth(u) * (.18 + .82 * k ** .8) * np.cos(road.fold_phase(u)) * k
    down = np.clip(L.height(u, L.ZC(u) - L.FRONT(u)) - road.ROLL - b, 0, None)
    x = x.copy()
    x[hang] = u
    T[hang] = -L.FRONT(u) - down - road.ROLL * np.pi / 2
    return x, T


def phases(x, T):
    """(phase, how strongly the patch joins in) for points of the cloth."""
    if not Q.SWIRLS:
        Q.SWIRLS[:] = hats.swirls()
    tone, d, i, j, X, Y, c = Q.pieces(x.astype(np.float32), T.astype(np.float32))
    zone, i = np.floor_divide(i + 200, 1000), (i + 200) % 1000 - 200
    p, a = np.zeros(x.shape, np.float32), np.zeros(x.shape, np.float32)
    own = Q.h2(i, j, 5)                                          # a patch of its own mind
    # Drunkard's Path
    m = zone == 1
    p[m] = TAU * (i[m] / 6.0 - j[m] / 5.0 + .30 * (tone[m] == 2) + .10 * own[m])
    a[m] = np.interp(c[m], [455, 620, 985], [.35, .72, .92])
    # Tumbling Blocks: 0 top, 1 left, 2 right
    m = zone == 2
    face, ii = np.mod(i[m], 3), np.floor_divide(i[m], 3)
    p[m] = TAU * (np.choose(face, [0, 1 / 3, 2 / 3]) + ii / 11.0 + j[m] / 9.0)
    a[m] = 1.0
    # Flying Geese
    m = zone == 3
    goose = np.isin(tone[m], (2, 3))
    p[m] = TAU * (i[m] / 8.0 + .42 * ~goose + .12 * (np.mod(j[m], 2)))
    a[m] = np.where(goose, 1.0, .8)
    # Kaleidoscope
    m = zone == 4
    k, bi = np.mod(i[m], 8), np.floor_divide(i[m], 8)
    way = np.where((bi + j[m]) % 2 == 0, 1.0, -1.0)
    p[m] = TAU * (way * k / 8.0 + .5 * np.isin(tone[m], (1, 2)) + .25 * (tone[m] == 5) + .13 * bi)
    a[m] = 1.0
    # the last bed
    m = zone == 5
    p[m] = TAU * .08 * own[m]
    a[m] = .45
    return p, a, dict(tone=tone, zone=zone, d=d, c=c)


if __name__ == "__main__":
    from PIL import Image
    s = 1.75
    w, h = int(L.W * s), int(L.H * s)
    P = np.load(L.OUT / "F_w_pos.npy", mmap_mode="r")
    r, c = (((np.arange(n) + .5) * m / n).astype(int) for n, m in zip((h, w), P.shape[:2]))
    P = np.asarray(P[r])[:, c]
    import json
    nm = {int(k): v for k, v in json.load(open(L.OUT / "F_names.json")).items()}
    on = np.isin(P[..., 3].astype(int), [k for k, v in nm.items() if v == "quilt"])
    x, T = cloth(P[on][:, 0], P[on][:, 1], P[on][:, 2])
    ph, a, more = phases(x, T)
    im = np.zeros((h, w, 3), np.float32)
    rgb, *_ = Q.pattern(x, T)
    im[on] = rgb
    im2 = np.zeros((h, w, 3), np.float32)
    im2[on] = (.5 + .5 * np.cos(ph[:, None] + TAU * np.array([0, 1 / 3, 2 / 3]))) * a[:, None]
    for n, q in (("patch_a", im), ("patch_b", im2)):
        Image.fromarray((q.clip(0, 1) * 255).astype(np.uint8)).save(L.OUT / f"{n}.png")
    print(x.size, "texels of quilt")

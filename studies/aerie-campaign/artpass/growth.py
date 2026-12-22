"""Plants and loose stones for the rooms that wear the weather (weather.py puts these in the kit's place).

    bent_pine   needles in sprays along the twigs, thin and many; the kit's pads are broad leaves laid flat, and at the game's
                size the pines read as laurel
    cushions    a low mound of small leaves with a little grass in it; the kit's are smooth balls, and read as limes
    rubble      stones broken along flat faces; the kit's are lumps, and the pale ones read as eggs or loaves

Each takes the kit's own arguments. It first lets the kit's builder draw into nothing, so every random number after it is the
one the room had before and nothing else in the picture moves; what it draws itself comes from a stream of its own, made from
the place it stands at (a room built twice, for the lamps, is the same twice)."""
import math

import numpy as np


def _own(p, salt):
    q = np.asarray(p, float).reshape(-1)[:3]
    return np.random.default_rng([int(abs(v) * 8) % 1000003 for v in q] + [salt])


def _nothing(B):
    bins = {}

    def mb(mat, piece=0):
        return bins.setdefault((mat, piece), B.MB())
    return mb


def install(K):
    """Put the three builders in the kit's place, once."""
    if getattr(K, "GROWN", False):
        return
    K.GROWN = True
    B, UP, unit = K.B, K.UP, K.unit
    kit_pine, kit_cushions, kit_rubble = K.bent_pine, K.cushions, K.rubble

    def bent_pine(mb, rng, base, height, *, wind=K.WIND, lean=0.7, boughs=5, piece=0, needle="needle", bark="bark"):
        pads = []

        class Ear:                                              # hears where the kit puts its pads, and keeps them back
            def __init__(self, to):
                self.to = to

            def __getattr__(self, name):
                return getattr(self.to, name)

        def hear(mat, p=0):
            if mat != needle:
                return mb(mat, p)
            return B.MB()
        keep = B.leaves

        def leaves(m, pos, ax, nrm, ln, wd, cl, fold=0.22):
            pads.append((np.asarray(pos, float), np.asarray(ax, float), np.asarray(ln, float), np.asarray(cl, float)))
        B.leaves = leaves
        try:
            kit_pine(hear, rng, base, height, wind=wind, lean=lean, boughs=boughs, piece=piece, needle=needle, bark=bark)
        finally:
            B.leaves = keep
        r = _own(base, 71)
        for pos, ax, ln, cl in pads:
            k = len(pos)
            n = 9                                               # a spray: needles standing out round the end of a twig
            a = np.repeat(ax, n, axis=0)
            out = unit(a + r.normal(0, 0.62, (k * n, 3)) + UP * 0.22)
            at = np.repeat(pos, n, axis=0) + a * (np.repeat(ln, n) * r.uniform(-0.5, 0.35, k * n))[:, None]
            L = np.repeat(ln, n) * r.uniform(0.38, 0.72, k * n)
            c = np.repeat(cl, n, axis=0) * r.uniform(0.72, 1.3, (k * n, 1)) * np.array([1.12, 1.04, 0.86])
            keep(mb(needle, piece), at, out, UP + r.normal(0, 0.5, (k * n, 3)), L, L * 0.12 + 1.6, c, fold=0.1)
            # and the twigs that carry them
            tw = r.permutation(k)[: max(6, k // 7)]
            for i in tw:
                B.tube(mb(bark, piece), [pos[i] - ax[i] * ln[i] * 1.6 - UP * 5, pos[i] + ax[i] * ln[i] * 0.2], [2.6, 1.0], B.hexc("#6b5a49"), sides=4, cap=False, rng=r)

    def cushions(mb, rng, pts, size=(16.0, 44.0), *, colours=K.CUSHION_COLS, piece=0, mat="moss"):
        kit_cushions(_nothing(B), rng, pts, size, colours=colours, piece=piece, mat=mat)
        pts = np.asarray(pts, float).reshape(-1, 3)
        for p in pts:
            r = _own(p, 73)
            s = r.uniform(*size) * 1.15
            m = int(r.integers(2, 5))
            c = p + np.stack([r.normal(0, s * 0.6, m), r.normal(0, s * 0.42, m), np.full(m, s * 0.06)], -1)
            rad = s * r.uniform(0.5, 0.95, m)
            green = B.pick(r, list(colours), m, 0.1) * np.array([0.72, 0.74, 0.62])
            B.blobs(mb(mat, piece), c, np.stack([rad, rad * 0.9, rad * 0.34], -1), green, r, lump=0.3, rings=5, segs=9)
            k = int(12 + s * 0.8)                               # small leaves all over it
            a = r.uniform(0, 2 * math.pi, k)
            q = np.sqrt(r.uniform(0, 1, k))
            i = r.integers(0, m, k)
            ps = c[i] + np.stack([np.cos(a) * q * rad[i], np.sin(a) * q * rad[i] * 0.9, 0.34 * rad[i] * np.sqrt(1 - q * q * 0.9)], -1)
            ax = unit(np.stack([np.cos(a) * q, np.sin(a) * q, 0.75 + 0.4 * (1 - q)], -1) + r.normal(0, 0.25, (k, 3)))
            ln = s * r.uniform(0.28, 0.5, k)
            col = B.pick(r, list(colours), k, 0.16) * np.array([0.92, 0.95, 0.72])
            B.leaves(mb("leaf", piece), ps, ax, UP + r.normal(0, 0.5, (k, 3)), ln, ln * 0.42, col, fold=0.25)
            g = int(r.integers(5, 11))                          # and grass standing out of it, leaning with the wind
            b = p + np.stack([r.normal(0, s * 0.6, g), r.normal(0, s * 0.4, g), np.zeros(g)], -1)
            h = s * r.uniform(1.1, 2.3, g)
            le = K.WIND[None] * r.uniform(0.25, 0.75, (g, 1)) + r.normal(0, 0.3, (g, 3)) * np.array([1, 1, 0])
            B.blades(mb("leaf", piece), b, le, h, h * 0.06 + 1.8, B.pick(r, ["#a9a274", "#98965f", "#8a9160", "#b7ab80"], g, 0.1), r)

    def rubble(mb, rng, pts, size=(30.0, 90.0), *, moss=0.0, mat="rock", piece=0):
        kit_rubble(_nothing(B), rng, pts, size, moss=moss, mat=mat, piece=piece)
        pts = np.asarray(pts, float).reshape(-1, 3)
        sv, (tr, qd) = B._sphere(7, 12)
        for p in pts:
            r = _own(p, 79)
            s = r.uniform(*size)
            v = sv * np.array([1.0, r.uniform(0.6, 0.95), r.uniform(0.48, 0.75)]) * r.uniform(0.94, 1.06, (len(sv), 1))
            for _ in range(int(r.integers(7, 11))):             # cut by flat faces, each a little way in
                d = unit(r.normal(0, 1, 3) * np.array([1, 1, 0.8]))
                reach = (v @ d).max() * r.uniform(0.55, 0.82)
                over = np.maximum(v @ d - reach, 0.0)
                v = v - d * over[:, None]
            yaw = r.uniform(0, 2 * math.pi)
            R = np.array([[math.cos(yaw), -math.sin(yaw), 0], [math.sin(yaw), math.cos(yaw), 0], [0, 0, 1.0]])
            w = (v * s) @ R.T + p + UP * s * 0.3
            c = B.pick(r, K.LIME_BEDS, 1, 0.07)[0] * r.uniform(0.86, 1.0)
            B.MB.add(mb(mat, piece), w, c, tris=tr, quads=qd, uv=np.zeros((len(w), 2)), smooth=False)

    K.bent_pine, K.cushions, K.rubble = bent_pine, cushions, rubble

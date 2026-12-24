"""Soft bodies: capsules and balls melted together, turned into a mesh. Points in world units."""
import numpy as np
from skimage.measure import marching_cubes


def capsule(P, a, b, ra, rb=None):
    a, b = np.asarray(a, float), np.asarray(b, float)
    rb = ra if rb is None else rb
    d = b - a
    t = np.clip(((P - a) @ d) / max(d @ d, 1e-9), 0, 1)
    return np.linalg.norm(P - (a + t[..., None] * d), axis=-1) - (ra + (rb - ra) * t)


def ball(P, c, r):
    r = np.broadcast_to(np.asarray(r, float), (3,))
    q = (P - np.asarray(c, float)) / r
    k = np.linalg.norm(q, axis=-1)
    return (k - 1) * r.min()


def melt(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def mesh(f, lo, hi, step):
    """The surface f = 0 inside the box lo..hi: (points, triangles). ``f`` takes (n, 3) points."""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    ax = [np.arange(lo[k], hi[k] + step, step) for k in range(3)]
    n = [len(a) for a in ax]
    vol = np.empty(n, np.float32)
    Y, Z = np.meshgrid(ax[1], ax[2], indexing="ij")
    for i, x in enumerate(ax[0]):
        vol[i] = f(np.stack([np.full(Y.shape, x), Y, Z], -1).reshape(-1, 3)).reshape(Y.shape)
    v, t, _, _ = marching_cubes(vol, 0.0)
    return v * step + lo, t[:, ::-1]

"""The front pieces: whatever somebody can stand behind is cut out of the plate once more and laid in front of them.

    python3 cut.py            -> out/pieces.npz + out/pieces.json (where, how deep), out/pieces.png (a look at them)

For every texel the position pass says which object is there and how deep. ``behind`` says how deep the farthest person can be who
shows at that place (every spot the floor lets a leader's middle reach, a body as tall and wide as the biggest who walk here).
Nearer than that, and it has to be a front piece. The engine compares a person's own depth with one depth a piece, so an object
is cut into slices, each as deep as ``BIN``; a slice runs a little way under the next nearer one, so no line shows between them.
"""
from __future__ import annotations

import json

import numpy as np
from scipy import ndimage

import floor
import layout as L

BIN = 22.0                                                      # engine depth a slice (4 world units each)
LOW = 60.0                                                      # what lies lower than this on the floor is stepped over
MARGIN = 5.0
Q = 2                                                           # the walkers are drawn at Q texels a game px
SKIP = ("quilt", "turned", "button", "plank", "joist", "rug", "slipper", "undereye", "holding", "pil")      # flat, or hanging below, or soft


def names():
    return {int(k): v for k, v in json.load(open(L.OUT / "F_names.json")).items()}


def where():
    """World point and object of every texel of the art (4 a game px, 1792 rows)."""
    w = np.load(L.OUT / "F_w_pos.npy", mmap_mode="r")
    rows = ((np.arange(L.H * L.S) + .5) * w.shape[0] / (L.H * L.S)).astype(int)
    return np.asarray(w[rows])


def behind(step=3):
    """The engine depth of the farthest person who can show at each pixel (0 where nobody can), at Q texels a game px."""
    x, z, mid, _ = floor.region()
    d = np.zeros((L.H * Q, L.W * Q), np.float32)
    iz, ix = np.nonzero(mid)
    k = (iz % step == 0) & (ix % step == 0)
    X, Z = x[ix[k]], z[iz[k]]
    Y = floor.height(X, Z)
    c0, r0, d0 = L.canvas(X, Y, Z)
    c1, r1, d1 = L.canvas(X, Y + L.PERSON, Z)
    half = L.WIDE / 2 / L.PX
    a, b = np.floor((c0 - half) * Q).astype(int), np.ceil((c0 + half) * Q).astype(int)
    t, u = np.floor(r1 * Q).astype(int), np.ceil(r0 * Q).astype(int)
    for i in range(len(X)):
        y0, y1, x0, x1 = max(t[i], 0), min(u[i], d.shape[0]), max(a[i], 0), min(b[i], d.shape[1])
        if y1 <= y0 or x1 <= x0:
            continue
        f = np.clip(((np.arange(y0, y1) + .5) / Q - r0[i]) / (r1[i] - r0[i]), 0, 1)
        q = (d0[i] + (d1[i] - d0[i]) * f)[:, None]
        np.maximum(d[y0:y1, x0:x1], q, out=d[y0:y1, x0:x1])
    return d


def need(w, far, nm):
    """Which texels must be a front piece, and every texel's depth."""
    ids = w[..., 3].astype(np.int32)
    dep = np.full(ids.shape, 9999.0, np.float32)
    on = ids > 0
    P = w[on]
    dep[on] = L.canvas(P[:, 0], P[:, 1], P[:, 2])[2]
    up = np.zeros(ids.shape, np.float32)
    up[on] = P[:, 1] - L.height(P[:, 0], P[:, 2])
    skip = np.array([k for k, v in nm.items() if v.startswith(SKIP)])
    F = np.repeat(np.repeat(far, L.S // Q, 0), L.S // Q, 1)
    m = on & (up > LOW) & (dep < F - MARGIN) & ~np.isin(ids, skip)
    return m, dep, ids, F


def tidy(m, ids):
    """Drop specks; close pinholes inside one object."""
    lab, n = ndimage.label(m, np.ones((3, 3)))
    size = np.bincount(lab.ravel())
    m = m & (size[lab] >= 120)
    c = ndimage.binary_closing(np.pad(m, 3), iterations=2)[3:-3, 3:-3]
    return m | (c & (ids > 0) & (ndimage.maximum_filter(ids * m, 3) == ids))


def slices(m, dep):
    """[(z, y0, y1, x0, x1, alpha uint8)], nearest last: one slice a depth and a place."""
    out = []
    b = np.where(m, np.floor(dep / BIN), -1).astype(np.int32)
    for k in np.unique(b[m]):
        own = b == k
        # it goes on a little under whatever is nearer
        wide = own | (ndimage.binary_dilation(own, iterations=4) & m & (b < k))
        # things close to each other share a picture; far apart ones get their own
        lab, n = ndimage.label(ndimage.binary_dilation(own, np.ones((3, 3)), iterations=14))
        boxes = ndimage.find_objects(lab)
        parts = [[s[0].start, s[0].stop, s[1].start, s[1].stop, [i + 1]] for i, s in enumerate(boxes)]
        parts = merge(parts)
        for y0, y1, x0, x1, who in parts:
            keep = np.isin(lab[y0:y1, x0:x1], who)
            a = (wide[y0:y1, x0:x1] & keep)
            if own[y0:y1, x0:x1][keep].sum() < 60:
                continue
            soft = ndimage.gaussian_filter(np.pad(a, 6).astype(np.float32), .55)
            ys, xs = np.nonzero(soft > .004)
            oy, ox = y0 - 6 + ys.min(), x0 - 6 + xs.min()
            soft = soft[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
            d = dep[y0:y1, x0:x1][own[y0:y1, x0:x1] & keep]
            out.append(dict(z=float(np.median(d)), lo=float(d.min()), hi=float(d.max()), y=int(oy), x=int(ox), a=(soft * 255 + .5).astype(np.uint8)))
    out.sort(key=lambda p: -p["z"])
    return out


def merge(parts, waste=110000):
    """Join pictures of one depth while the empty texels it costs stay few."""
    parts = [p[:] for p in parts]
    while len(parts) > 1:
        best = None
        for i in range(len(parts)):
            for j in range(i):
                a, b = parts[i], parts[j]
                y0, y1, x0, x1 = min(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), max(a[3], b[3])
                if x1 - x0 > 3600:
                    continue
                w = (y1 - y0) * (x1 - x0) - (a[1] - a[0]) * (a[3] - a[2]) - (b[1] - b[0]) * (b[3] - b[2])
                if best is None or w < best[0]:
                    best = (w, i, j, [y0, y1, x0, x1, a[4] + b[4]])
        if best is None or best[0] > waste:
            break
        _, i, j, p = best
        parts = [q for n, q in enumerate(parts) if n not in (i, j)] + [p]
    return parts


if __name__ == "__main__":
    nm = names()
    w = where()
    far = behind()
    m, dep, ids, F = need(w, far, nm)
    m = tidy(m, ids)
    ps = slices(m, dep)
    who = np.unique(ids[m])
    json.dump([int(k) for k in who if k], open(L.OUT / "fronts.json", "w"))
    print("objects:", " ".join(nm[k] for k in who if k))
    area = sum(p["a"].size for p in ps)
    print(f"{len(ps)} pieces, {area * 4 / 1e6:.1f} MB as textures; depths {min(p['z'] for p in ps):.0f}..{max(p['z'] for p in ps):.0f}")
    np.savez_compressed(L.OUT / "pieces.npz", **{f"p{k}": p["a"] for k, p in enumerate(ps)})
    json.dump([{q: p[q] for q in ("z", "lo", "hi", "x", "y")} for p in ps], open(L.OUT / "pieces.json", "w"))
    np.save(L.OUT / "need.npy", m)
    from PIL import Image
    im = np.zeros(m.shape + (3,), np.uint8)
    im[ids > 0] = 60
    im[F > 0] = im[F > 0] + 30
    rng = np.random.default_rng(1)
    for p in ps:
        a = p["a"][..., None] / 255.0
        s = np.s_[max(p["y"], 0):p["y"] + a.shape[0], max(p["x"], 0):p["x"] + a.shape[1]]
        t = im[s]
        a = a[max(-p["y"], 0):, max(-p["x"], 0):][:t.shape[0], :t.shape[1]]
        im[s] = (t * (1 - a) + rng.uniform(80, 255, 3) * a).astype(np.uint8)
    Image.fromarray(im[::2, ::2]).save(L.OUT / "pieces.png")

"""Where the dreamer can walk: the cloth that is really there, less what stands on it, less every corner too tight for a person.

    python3 floor.py            -> DR_COUNTERPANE/walkmesh.obj, out/floor.png (from above, north up)

The mesh is made from the same numbers as the picture (``layout``, ``road.torn``, the hats' and the sewing things' tables). A
player's middle stays 80 units inside the mesh, so the mesh runs 20 past the cloth: feet come to 60 from its edge.
"""
from __future__ import annotations

import sys

import numpy as np
from scipy import ndimage
from scipy.spatial import Delaunay

import hats
import layout as L
import quilt as Q
import road
import sewing

G = 10.0                                                        # the grid's step, world units
REACH, PAST = 80.0, 20.0                                        # the engine keeps the leader's middle this far in; the mesh's overhang
X0, X1 = L.BED_L["head"] + 330.0, L.BED_R["head"] - 330.0        # from pillow to pillow
Z0, Z1 = -2900.0, -640.0
SPAWN = (L.BED_L["head"] + 640.0, -1700.0)
STAND = 125.0                                                   # the ground under the mage, a disc of its own: closed when a hat grows there


def grid():
    x, z = np.arange(X0 - 120, X1 + 120, G), np.arange(Z0, Z1, G)
    return x, z, *np.meshgrid(x, z)


def solids():
    """Everything that stands in the way: ("disc", x, z, r) or ("bar", x0, z0, x1, z1, r) or ("oval", x, z, rx, rz) or ("box", x0, z0, x1, z1)."""
    out = []
    for h in hats.HATS:
        x, _, z = hats.foot(h)
        rs, R, brim = h[4], h[3], hats.brim_height(h) - .2 * h[3]
        r = 1.95 * rs if brim > 345 else .72 * R if brim > 300 else .85 * R        # one walks under a brim that is higher than a hat
        out.append(("disc", x, z, r))
    for col, T, tall, r, _ in sewing.SPOOLS:
        p = L.at(col, T)
        out.append(("disc", p[0], p[2], r * 1.02))
    col, T, ln, r, _ = sewing.FALLEN
    p = L.at(col, T)
    d = np.array([.97, -.22]) * ln / 2
    out.append(("bar", p[0] - d[0], p[2] - d[1], p[0] + d[0], p[2] + d[1], r * .95))
    col, T, tall, r = sewing.THIMBLE
    p = L.at(col, T)
    out.append(("disc", p[0], p[2], r * 1.08))
    a, b = sewing.NEEDLE_FOOT, sewing.NEEDLE_TOP
    q = a + (b - a) * (430.0 / (b - a)[1])
    out.append(("bar", a[0], a[2], q[0], q[2], 42))
    for col, T, *_ in sewing.PINS:
        p = L.at(col, T)
        out.append(("disc", p[0], p[2], 30))
    out.append(("oval", L.HOLE["x"], L.HOLE["z"], L.HOLE["rx"] * 1.10, L.HOLE["rz"] * 1.12))
    out.append(("disc", L.PINCH["x"], L.PINCH["z"], 330))
    s = L.SLEEPER
    out.append(("box", s["x"] - 400, s["z"] - 196, X1 + 200, Z1))
    return out


def blocked(X, Z, things):
    m = np.zeros(X.shape, bool)
    for t in things:
        k, a = t[0], t[1:]
        if k == "disc":
            m |= np.hypot(X - a[0], Z - a[1]) < a[2]
        elif k == "oval":
            m |= np.hypot((X - a[0]) / a[2], (Z - a[1]) / a[3]) < 1
        elif k == "box":
            m |= (X > a[0]) & (X < a[2]) & (Z > a[1]) & (Z < a[3])
        else:
            p, d = np.array(a[:2]), np.array(a[2:4]) - np.array(a[:2])
            u = np.clip(((X - p[0]) * d[0] + (Z - p[1]) * d[1]) / (d @ d), 0, 1)
            m |= np.hypot(X - p[0] - u * d[0], Z - p[1] - u * d[1]) < a[4]
    return m


def cloth(X, Z):
    """True where the quilt lies."""
    Q.SWIRLS[:] = hats.swirls()
    T = Z - L.ZC(X)
    _, d, i, j, _, _, c = Q.pieces(X.astype(np.float32), T.astype(np.float32))
    there = road.torn(X, T, d, i, j, c) > .5
    return there & (T < L.BACK(X)) & (T > -L.FRONT(X)) & (X > X0 - 20) & (X < X1 + 20)


def region():
    x, z, X, Z = grid()
    free = cloth(X, Z) & ~blocked(X, Z, solids())
    free = ndimage.binary_opening(free, iterations=2)
    edt = lambda m: ndimage.distance_transform_edt(m) * G                          # noqa: E731
    mid = edt(np.pad(free, 1))[1:-1, 1:-1] > REACH - PAST                           # where a leader's middle may be
    lab, _ = ndimage.label(mid)
    here = lab[int((SPAWN[1] - z[0]) / G), int((SPAWN[0] - x[0]) / G)]
    assert here, "the spawn stands in something"
    mid = lab == here
    # a corner a person could step into but not walk through: smooth it away
    mid = ndimage.binary_opening(mid, structure=np.hypot(*np.mgrid[-3:4, -3:4]) <= 3.2) & mid
    lab, _ = ndimage.label(mid)
    mid = lab == lab[int((SPAWN[1] - z[0]) / G), int((SPAWN[0] - x[0]) / G)]
    return x, z, mid, REACH - edt(~mid)                                             # > 0 inside the mesh


def rings():
    """The buttons lie on the quilt; one steps up on them."""
    out = []
    for col, T, r, _ in sewing.BUTTONS:
        p = L.at(col, T)
        out.append((p[0], p[2], r))
    return out


def height(x, z):
    y = np.asarray(L.height(x, z), float)
    for bx, bz, r in rings():
        d = np.hypot(np.asarray(x) - bx, np.asarray(z) - bz)
        y = y + 24 * np.clip((r * 1.10 - d) / (r * .16), 0, 1)
    return y


def outline(x, z, f, tol=11.0, longest=300.0):
    from skimage.measure import approximate_polygon, find_contours
    out = []
    for c in find_contours(f, 0.0):
        if len(c) < 12:
            continue
        p = np.stack([x[0] + c[:, 1] * G, z[0] + c[:, 0] * G], 1)
        q = approximate_polygon(p, tol)
        if len(q) < 4:
            continue
        pts = []
        for a, b in zip(q[:-1], q[1:]):
            n = max(1, int(np.ceil(np.linalg.norm(b - a) / longest)))
            pts += [a + (b - a) * k / n for k in range(n)]
        out.append(np.array(pts))
    return out


def mesh(x, z, f, mid, off=8.0):
    """Vertices (x, z) and triangles: the outlines' own edges are kept, and points are added until no triangle is more than
    ``off`` units above or below the ground."""
    from skimage.measure import points_in_poly
    lines = outline(x, z, f)
    deep = ndimage.distance_transform_edt(mid) * G
    far = lambda P, m=deep: ndimage.map_coordinates(m, [(P[:, 1] - z[0]) / G, (P[:, 0] - x[0]) / G], order=1, mode="nearest")    # noqa: E731
    step = 420.0
    gx, gz = np.meshgrid(np.arange(x[0], x[-1], step), np.arange(z[0], z[-1], step * .87))
    gx[1::2] += step / 2
    inner = np.stack([gx.ravel(), gz.ravel()], 1)
    inner = inner[far(inner) > 70]
    for bx, bz, r in rings():
        inner = inner[np.hypot(inner[:, 0] - bx, inner[:, 1] - bz) > r * 1.10 + 70]
        rim = [np.array([[bx, bz]])]
        for rr, n in ((r * .94, 9), (r * 1.10, 9)):
            a = (np.arange(n) + (.5 if rr > r else 0)) / n * 2 * np.pi
            q = np.stack([bx + rr * np.cos(a), bz + rr * np.sin(a)], 1)
            rim.append(q[far(q, f) > 25])
        inner = np.concatenate([inner] + rim)
    p = hats.foot(hats.MAGE)[[0, 2]]
    a = np.arange(10) / 10 * 2 * np.pi
    inner = inner[np.hypot(*(inner - p).T) > STAND + 90]
    inner = np.concatenate([inner, p[None], p + STAND * np.stack([np.cos(a), np.sin(a)], 1)])
    for turn in range(60):
        V = np.concatenate(lines + [inner])
        tri = Delaunay(V)
        have = {tuple(sorted((a, b))) for t in tri.simplices for a, b in ((t[0], t[1]), (t[1], t[2]), (t[0], t[2]))}
        o, bad, new = 0, 0, []
        for ln in lines:
            n = len(ln)
            q = []
            for k in range(n):
                q.append(ln[k])
                if tuple(sorted((o + k, o + (k + 1) % n))) not in have:
                    q.append((ln[k] + ln[(k + 1) % n]) / 2)
                    bad += 1
            new.append(np.array(q))
            o += n
        lines = new
        if bad:
            continue
        # keep what lies inside the outlines (even-odd, by the triangle's middle)
        c = V[tri.simplices].mean(1)
        odd = np.zeros(len(c), int)
        for ln in lines:
            odd += points_in_poly(c, ln)
        F = tri.simplices[odd % 2 == 1]
        # the ground between the corners: a point where it is most wrong, a few at a time and never two close together
        W = np.array([[1, 1, 1], [2, 1, 1], [1, 2, 1], [1, 1, 2], [0, 1, 1], [1, 0, 1], [1, 1, 0]], float)
        W /= W.sum(1, keepdims=True)
        Y = height(V[:, 0], V[:, 1])
        P = np.einsum("kc,tcd->tkd", W, V[F])
        err = np.abs(height(P[..., 0], P[..., 1]) - np.einsum("kc,tc->tk", W, Y[F]))
        k = err.argmax(1)
        e = err[np.arange(len(F)), k]
        add = []
        for t in np.argsort(-e):
            if e[t] <= off or len(add) >= 30:
                break
            q = P[t, k[t]]
            if far(q[None])[0] > 0 and np.hypot(*(q - p)) > STAND + 40 and all(np.hypot(*(q - a)) > 90 for a in add) and np.hypot(*(V - q).T).min() > 45:
                add.append(q)
        if not add:
            break
        inner = np.concatenate([inner, add])
    assert not bad, "an outline that will not close"
    a, b, d = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    area = np.abs((b[:, 0] - a[:, 0]) * (d[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (d[:, 0] - a[:, 0])) / 2
    F = F[area > 40]
    print(f"ground off by {e.max():.0f} at most, {np.percentile(e, 95):.0f} for 95 of 100 triangles, after {turn + 1} turns")
    used = np.unique(F)
    new = np.full(len(V), -1)
    new[used] = np.arange(len(used))
    return V[used], new[F], lines


def write(V, F, path):
    y = height(V[:, 0], V[:, 1])
    w = ["# DR_COUNTERPANE: the walkable floor, written by studies/dreamscape/make/floor.py. World units; y is the height negated.", "o road"]
    w += [f"v {a:.1f} {-h:.1f} {b:.1f}" for (a, b), h in zip(V, y)]
    for t in F:
        p, q, r = V[t]
        if (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]) > 0:
            t = t[::-1]
        w.append("f " + " ".join(str(k + 1) for k in t))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(w) + "\n", encoding="utf-8")


def picture(x, z, mid, f, V, F, path, k=5.0):
    from PIL import Image, ImageDraw
    X, Z = np.meshgrid(x, z)
    a = np.full(X.shape + (3,), 26, np.uint8)
    a[cloth(X, Z)] = (92, 74, 120)
    a[f > 0] = (120, 110, 160)
    a[mid] = (170, 190, 170)
    a[blocked(X, Z, solids())] = (190, 90, 80)
    im = Image.fromarray(a[::-1]).resize((int(len(x) * G / k), int(len(z) * G / k)))
    d = ImageDraw.Draw(im)
    s = lambda p: ((p[0] - x[0]) / k, im.height - (p[1] - z[0]) / k)                # noqa: E731
    for t in F:
        q = [s(V[i]) for i in t]
        d.line(q + q[:1], fill=(30, 30, 50))
    p = s(SPAWN)
    d.ellipse([p[0] - 16, p[1] - 16, p[0] + 16, p[1] + 16], outline=(255, 240, 120), width=3)
    im.save(path)
    return im


if __name__ == "__main__":
    x, z, mid, f = region()
    V, F, lines = mesh(x, z, f, mid)
    write(V, F, L.ROOM / "walkmesh.obj")
    im = picture(x, z, mid, f, V, F, L.OUT / "floor.png")
    print(f"{len(V)} vertices, {len(F)} triangles, {len(lines)} outlines; {im.size}")

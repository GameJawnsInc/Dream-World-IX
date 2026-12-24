"""What one sees through the hole in the quilt: another quilt, far below, and somebody who walks on it.

    python3 below.py         -> out/below.npz, out/below.json, out/below.png   (finish.py and puppets.py first)

It is this very road, a quarter of its size, seen where the walk began: whoever looks down has just come along it. It goes along
with the view nearly half as far as the view itself moves, so it lies deep. The one down there comes from the left, stops in the
middle, looks up, and goes on; standing and walking are three films in step, because one film can only move or stand.
"""
from __future__ import annotations

import json

import numpy as np
from PIL import Image
from scipy import ndimage

import colour as K
import layout as L

S = L.S
FAR = 4                                                         # how much smaller
FOLLOW = [.45, .20]
BOX = (1147, 291, 1415, 337)                                    # canvas px, for a view in the middle of its scroll; make/checks.py proves it shows in the hole only
ROW = 230                                                       # the road's canvas row at its upper edge
ROUND = 360                                                     # ticks from one coming to the next
SPEED = .5                                                      # px a tick
ENTER, STOP = 92.0, 132.0                                       # px from the picture's left edge
STAND = 116                                                     # ticks
FEET = 318                                                      # the row of the road's middle there


def deep(rgb, hazy=.30):
    """Far down: less contrast, and the blue of the depth over it."""
    haze = np.array(K.oklch(.34, .10, 272), np.float32)
    v = rgb.mean(-1, keepdims=True)
    return np.clip((rgb * .94 + v * .06) * (1 - hazy) + haze * hazy, 0, 1)


def quilt():
    x0, y0, x1, y1 = BOX
    a = np.load(L.OUT / "A_whole.npy", mmap_mode="r")
    q = np.asarray(a[ROW * S:(ROW + (y1 - y0) * FAR) * S, 0:(x1 - x0) * FAR * S]).astype(np.float32) / 255
    h, w = q.shape[0] // FAR, q.shape[1] // FAR
    al = q[..., 3:]
    q = np.concatenate([q[..., :3] * al, al], -1).reshape(h, FAR, w, FAR, 4).mean((1, 3))
    night = np.array(K.oklch(.25, .10, 285), np.float32)
    rgb = q[..., :3] + night * (1 - q[..., 3:])
    rgb = np.stack([ndimage.gaussian_filter(rgb[..., k], .55) for k in range(3)], -1)
    return np.dstack([deep(rgb), np.ones((h, w), np.float32)])


def small(d, key):
    """A doll's picture (puppets.py) at the size it has down there -> straight alpha, and where its feet are, texels."""
    s = float(d["scale"])
    a = d[key].astype(np.float32) / 255
    k = S / FAR / s
    p = np.concatenate([a[..., :3] * a[..., 3:], a[..., 3:]], -1)
    w, h = round(a.shape[1] * k), round(a.shape[0] * k)
    p = np.stack([np.asarray(Image.fromarray(p[..., c], "F").resize((w, h), Image.BOX)) for c in range(4)], -1)
    al = p[..., 3:]
    rgb = np.where(al > 1e-3, p[..., :3] / np.maximum(al, 1e-3), 0)
    lit = (rgb[..., 0] > .8) & (rgb[..., 1] > .75) & (rgb[..., 2] < .85)                  # the eyes stay as bright as they are
    rgb = np.where(lit[..., None], rgb, deep(rgb * 1.08, .16))
    return np.concatenate([rgb, np.clip(al * 1.15, 0, 1)], -1), (d["foot"][0] * s * k, d["foot"][1] * s * k)


def films():
    """-> [(name, pictures, order, x, y, drift)]; two ticks a picture."""
    d = np.load(L.OUT / "puppet_dreamer.npz")
    w = [small(d, f"w204_{i}") for i in (1, 5)]
    here = [small(d, "s0"), small(d, "u0")]
    fx, fy = w[0][1]
    y = (FEET - ROW) / FAR - fy / S
    t1 = round((STOP - ENTER) / SPEED)
    t2 = t1 + STAND
    n = ROUND // 2
    step = lambda i: (i // 4) % 2                                                         # noqa: E731
    left = STOP - fx / S
    out = [("below_come", [p for p, _ in w], [step(i) if 2 * i < t1 else None for i in range(n)], left - t1 * SPEED, y),
           ("below_look", [p for p, _ in here], [None if not t1 <= 2 * i < t2 else (1 if t1 + 14 <= 2 * i < t2 - 16 else 0) for i in range(n)], left, y),
           ("below_go", [p for p, _ in w], [step(i) if t2 <= 2 * i < t2 + 100 else None for i in range(n)], left - t2 * SPEED, y)]
    return [(a, b, c, x + BOX[0], yy + BOX[1], None if a == "below_look" else dict(to=[round(ROUND * SPEED), 0], period=ROUND, shape="run")) for a, b, c, x, yy in out]


if __name__ == "__main__":
    q = quilt()
    out, row = {"quilt": q}, []
    for name, pics, order, x, y, drift in films():
        # the picture starts on a whole px: move it inside its own frame by what is left over
        X, Y = int(np.floor(x)), int(np.floor(y))
        dx, dy = (x - X) * S, (y - Y) * S
        ims = []
        for p in pics:
            pad = np.pad(p, ((0, S), (0, S), (0, 0)))
            assoc = np.concatenate([pad[..., :3] * pad[..., 3:], pad[..., 3:]], -1)
            assoc = np.stack([ndimage.shift(assoc[..., c], (dy, dx), order=1) for c in range(4)], -1)
            ims.append(np.concatenate([np.where(assoc[..., 3:] > 1e-3, assoc[..., :3] / np.maximum(assoc[..., 3:], 1e-3), 0), assoc[..., 3:]], -1).clip(0, 1))
        out[name] = np.stack(ims).astype(np.float32)
        row.append(dict(name=name, order=order, x=X, y=Y, drift=drift))
    np.savez(L.OUT / "below.npz", **out)
    json.dump(dict(films=row, box=BOX, follow=FOLLOW), open(L.OUT / "below.json", "w"))
    see = q[..., :3].copy()
    for name, k, at in (("below_come", 0, 60), ("below_look", 1, 0), ("below_go", 1, 236)):
        r = next(r for r in row if r["name"] == name)
        x, y = r["x"] - BOX[0] + (at * SPEED if r["drift"] else 0), r["y"] - BOX[1]
        p = out[name][k]
        a, b = int(x * S), int(y * S)
        s = see[b:b + p.shape[0], a:a + p.shape[1]]
        p = p[:s.shape[0], :s.shape[1]]
        s[:] = s * (1 - p[..., 3:]) + p[..., :3] * p[..., 3:]
    Image.fromarray((see * 255).astype(np.uint8)).resize((see.shape[1] * 2, see.shape[0] * 2), Image.LANCZOS).save(L.OUT / "below.png")
    print({r["name"]: (r["x"], r["y"], out[r["name"]].shape) for r in row}, q.shape)

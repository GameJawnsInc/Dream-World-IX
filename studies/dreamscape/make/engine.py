"""What the game shows, without the game: layers with their depth, blend, parallax and tint, seen through its 398 x 224 window.

The rules are read from the engine's source (BGSCENE_DEF, EventEngine's tile operations, the FieldMap shaders), so this is a
model of it, not proof: a layer stands at its drawn place moved by ``follow`` of the view's way from the middle; a normal layer
covers by its alpha; an additive one is added after its color was multiplied by its tint; a smaller z lies in front.
"""
from __future__ import annotations

import numpy as np
from PIL import Image

import layout as L


class Layer:
    """``img``: float32 HxWx4, straight alpha (a normal layer) or HxWx3 (an additive one)."""

    def __init__(self, name, img, x, y, w, h, z, follow=0.0, add=False, tint=None, when=None, move=None):
        self.name, self.x, self.y, self.w, self.h, self.z = name, float(x), float(y), float(w), float(h), float(z)
        self.follow = (follow, follow) if np.isscalar(follow) else follow
        self.add, self.tint, self.when, self.move = add, tint, when, move
        img = np.asarray(img, np.float32)
        if not add:
            img = np.concatenate([img[..., :3] * img[..., 3:4], img[..., 3:4]], -1)
        self.bands = [Image.fromarray(img[..., k], "F") for k in range(img.shape[-1])]
        self.sx, self.sy = img.shape[1] / self.w, img.shape[0] / self.h

    def window(self, left, top, t, scale, size):
        """This layer's part of the window at ``scale`` picture px a game px, or None."""
        if self.when is not None and not self.when(t):
            return None
        l0, t0 = L.rest()
        dx, dy = (left - l0) * self.follow[0], (top - t0) * self.follow[1]
        if self.move is not None:
            mx, my = self.move(t)
            dx, dy = dx + mx, dy + my
        x, y = self.x + dx - left, self.y + dy - top                # its top left corner in the window
        W, H = size
        a, b = max(0, int(np.floor(x * scale))), max(0, int(np.floor(y * scale)))
        c, d = min(int(W * scale), int(np.ceil((x + self.w) * scale))), min(int(H * scale), int(np.ceil((y + self.h) * scale)))
        if c <= a or d <= b:
            return None
        k, m = self.sx / scale, self.sy / scale
        data = (k, 0, (a - x * scale) * k, 0, m, (b - y * scale) * m)
        near = k > 1.6                                              # shown much smaller than drawn: shrink first, or it glitters
        out = []
        for im in self.bands:
            if near:
                im = _smaller(im, k)
                kk = im.width / self.w / scale
                mm = im.height / self.h / scale
                q = (kk, 0, (a - x * scale) * kk, 0, mm, (b - y * scale) * mm)
            else:
                q = data
            out.append(np.asarray(im.transform((c - a, d - b), Image.AFFINE, q, Image.BILINEAR), np.float32))
        return (a, b, c, d), np.stack(out, -1)


_SMALL = {}


def _smaller(im, k):
    key = (id(im), round(k, 2))
    if key not in _SMALL:
        _SMALL[key] = (im, im.resize((max(1, int(im.width / k * 1.25)), max(1, int(im.height / k * 1.25))), Image.LANCZOS))
    return _SMALL[key][1]


def show(layers, left, top, t=0.0, scale=3.0, size=L.WINDOW, people=(), clear=(0, 0, 0)):
    """The window as float32 RGB. ``people``: (z, fn(canvas, left, top, scale)) that draw themselves at their depth."""
    W, H = size
    out = np.zeros((int(H * scale), int(W * scale), 3), np.float32) + np.asarray(clear, np.float32)
    todo = [(l.z, 0, i, l) for i, l in enumerate(layers)] + [(p[0], 1, i, p) for i, p in enumerate(people)]
    for z, kind, _, l in sorted(todo, key=lambda q: (-q[0], q[1], q[2])):
        if kind:
            l[1](out, left, top, scale)
            continue
        r = l.window(left, top, t, scale, size)
        if r is None:
            continue
        (a, b, c, d), im = r
        if l.add:
            k = np.asarray(l.tint(t) if l.tint else 1.0, np.float32)
            out[b:d, a:c] = np.minimum(1, out[b:d, a:c] + im * k)
        else:
            col = im[..., :3] * (np.asarray(l.tint(t), np.float32) if l.tint else 1.0)
            al = im[..., 3:4]
            out[b:d, a:c] = np.minimum(1, out[b:d, a:c] * (1 - al) + col)
    return out


def view_for(col, T=0.0):
    """The window's (left, top) for the dreamer standing at a column of the road."""
    p = L.at(col, T)
    ax, ay, _ = L.canvas(p[0], p[1] + L.AIM, p[2])
    return L.view_top_left(float(ax), float(ay))


def save(a, path):
    Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).save(path)

#!/usr/bin/env python3
"""Repaint a picture in brush strokes: coarse first, finer where the coarse pass missed.

    from strokes import paint
    painted, plan = paint(picture, index)            # picture: (h, w, 3) floats 0..1
    again, _ = paint(other_picture, index, plan)     # the SAME strokes, colours from the other picture

The method is Hertzmann's "Painterly rendering with curved brush strokes of multiple sizes" (1998). The
canvas starts as a toned ground. Each layer has a brush radius; it compares the canvas with the picture
blurred to that brush's size, and wherever a cell of the grid is too far off it starts a stroke at the
worst pixel. A stroke takes ONE colour from the blurred picture where it starts and runs ALONG the forms
(at right angles to the local change in value), bending as they bend, until the canvas already matches the
picture better than the stroke's colour would. Big brushes block the picture in; small ones only land
where detail needs them, so quiet areas keep broad marks and busy ones get fine marks.

Three things here are not in the paper, and each is what a field background needs:

    groups   ``index`` marks the front pieces (the cut-outs the player walks behind). Every piece is
             painted on its own canvas and laid back through its own mask, so no stroke crosses a
             silhouette and the cut-outs still fit the plate exactly.
    replay   the plan (where every stroke goes) can be laid again over a second picture. The lamps-lit
             and lamps-out renders get identical strokes, so their difference is still only the light.
    jitter   each stroke's colour is nudged a little, as a loaded brush varies; the nudge is part of the plan.

Only numpy, scipy and Pillow. Strokes are drawn at twice the size and averaged down, for soft edges.
"""

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

SS = 2                                    # strokes are drawn at this multiple of the picture's size

#: radius and step in picture pixels (4 = one game pixel on a 4x canvas). ``err`` is how far a grid cell
#: may sit from the picture, on a 0..255 colour distance, before it earns a stroke; None = every cell.
#: ``vary`` scales the colour nudge: most on the brushes about a game pixel wide, where broken colour shows.
LAYERS = (
    {"radius": 12.0, "err": None, "min": 2, "max": 6, "step": 1.0, "vary": 1.0},
    {"radius": 7.0, "err": 15.0, "min": 2, "max": 7, "step": 1.0, "vary": 1.2},
    {"radius": 4.0, "err": 13.0, "min": 2, "max": 8, "step": 1.0, "vary": 1.3},
    {"radius": 2.5, "err": 12.0, "min": 2, "max": 8, "step": 1.2, "vary": 0.8},
    {"radius": 1.5, "err": 16.0, "min": 1, "max": 7, "step": 1.6, "vary": 0.2},
)


def _lum(a):
    return 0.30 * a[..., 0] + 0.59 * a[..., 1] + 0.11 * a[..., 2]


def _blur(a, sigma):
    if a.ndim == 2:
        return ndimage.gaussian_filter(a, sigma)
    return np.stack([ndimage.gaussian_filter(a[..., c], sigma) for c in range(a.shape[2])], -1)


# --------------------------------------------------------------------------- groups
def make_groups(index, piece_ids, min_pixels=200):
    """The picture split into paint groups: 0 is everything that is not a front piece, then one per piece.
    Returns ``(group map, [(x0, y0, x1, y1) per group])``; a piece's box has room for the widest brush."""
    h, w = index.shape
    group = np.zeros((h, w), np.int16)
    boxes = [(0, 0, w, h)]
    pad = int(LAYERS[0]["radius"] * 4) + 8
    for pid in piece_ids:
        m = index == pid
        if m.sum() < min_pixels:
            continue
        ys, xs = np.nonzero(m)
        group[m] = len(boxes)
        boxes.append((max(0, int(xs.min()) - pad), max(0, int(ys.min()) - pad),
                      min(w, int(xs.max()) + pad + 1), min(h, int(ys.max()) + pad + 1)))
    return group, boxes


def reference(src, group, boxes, sigma):
    """The picture blurred to one brush size, WITHOUT letting colour run across a piece's silhouette:
    each group is blurred on its own (its outside does not count) and laid back through its mask."""
    def one(img, m):
        mf = m.astype(np.float32)
        den = np.maximum(ndimage.gaussian_filter(mf, sigma), 1e-4)
        return _blur(img * mf[..., None], sigma) / den[..., None]
    out = one(src, group == 0)
    for g, (x0, y0, x1, y1) in enumerate(boxes):
        if g == 0:
            continue
        m = group[y0:y1, x0:x1] == g
        out[y0:y1, x0:x1][m] = one(src[y0:y1, x0:x1], m)[m]
    return out


# --------------------------------------------------------------------------- which way the brush runs
def tangent_field(src):
    """A unit direction per pixel, along the forms. It is the structure tensor's quiet axis, gathered at
    three sizes: a plank's own grain decides on the plank, and where a surface is plain the nearest strong
    edge decides, the way a painter follows a contour across the flat beside it."""
    v = ndimage.gaussian_filter(_lum(src).astype(np.float32), 1.4)
    gx = ndimage.sobel(v, axis=1)
    gy = ndimage.sobel(v, axis=0)
    jxx = jxy = jyy = 0.0
    for sigma, wgt in ((2.5, 1.0), (9.0, 0.5), (34.0, 0.25)):
        jxx = jxx + ndimage.gaussian_filter(gx * gx, sigma) * wgt
        jxy = jxy + ndimage.gaussian_filter(gx * gy, sigma) * wgt
        jyy = jyy + ndimage.gaussian_filter(gy * gy, sigma) * wgt
    theta = 0.5 * np.arctan2(2 * jxy, jxx - jyy)          # the direction of strongest change
    return (-np.sin(theta)).astype(np.float32), np.cos(theta).astype(np.float32)


# --------------------------------------------------------------------------- planning one layer
def _starts(ref, canvas, group, layer, rng, forced):
    """Where this layer's strokes begin: the worst pixel of every grid cell that is too far off."""
    h, w = group.shape
    g = max(2, int(round(layer["radius"])))
    hh, ww = h // g * g, w // g * g
    diff = np.sqrt(((ref - canvas) ** 2).sum(-1)) * 255.0
    cells = diff[:hh, :ww].reshape(hh // g, g, ww // g, g).transpose(0, 2, 1, 3).reshape(hh // g, ww // g, g * g)
    worst = cells.argmax(-1)
    if forced:
        worst = rng.integers(0, g * g, worst.shape)       # the blocking-in layer: anywhere in the cell
        keep = np.ones(worst.shape, bool)
    else:
        keep = cells.mean(-1) > layer["err"]
    cy, cx = np.nonzero(keep)
    k = worst[cy, cx]
    return (cx * g + k % g).astype(np.float32), (cy * g + k // g).astype(np.float32)


def _paths(x0, y0, ref, canvas, group, field, layer, rng, curve=0.6):
    """Run every stroke of a layer at once. Returns ``(points (n, max + 1, 2), count per stroke)``."""
    h, w = group.shape
    tx, ty = field
    n = len(x0)
    step = layer["radius"] * layer["step"]
    pts = np.zeros((n, layer["max"] + 1, 2), np.float32)
    pts[:, 0, 0], pts[:, 0, 1] = x0, y0
    count = np.ones(n, np.int32)
    x, y = x0.copy(), y0.copy()
    xi, yi = x0.astype(np.int32), y0.astype(np.int32)
    colour = ref[yi, xi]
    g0 = group[yi, xi]
    alive = np.ones(n, bool)
    sign = np.where(rng.random(n) < 0.5, -1.0, 1.0).astype(np.float32)
    ldx = tx[yi, xi] * sign
    ldy = ty[yi, xi] * sign
    for i in range(1, layer["max"] + 1):
        if i > layer["min"]:
            # stop where the canvas is already nearer the picture than this stroke's colour would be
            here = ref[yi, xi]
            alive &= ((here - canvas[yi, xi]) ** 2).sum(-1) >= ((here - colour) ** 2).sum(-1)
        dx, dy = tx[yi, xi], ty[yi, xi]
        flip = np.where(dx * ldx + dy * ldy < 0, -1.0, 1.0)
        dx = curve * dx * flip + (1 - curve) * ldx
        dy = curve * dy * flip + (1 - curve) * ldy
        norm = np.maximum(np.hypot(dx, dy), 1e-6)
        dx, dy = dx / norm, dy / norm
        nx, ny = x + step * dx, y + step * dy
        alive &= (nx >= 0) & (nx <= w - 1) & (ny >= 0) & (ny <= h - 1)
        nxi = np.clip(np.rint(nx), 0, w - 1).astype(np.int32)
        nyi = np.clip(np.rint(ny), 0, h - 1).astype(np.int32)
        alive &= group[nyi, nxi] == g0                    # a stroke never leaves its own piece
        if not alive.any():
            break
        x, y = np.where(alive, nx, x), np.where(alive, ny, y)
        xi, yi = np.where(alive, nxi, xi), np.where(alive, nyi, yi)
        pts[alive, i, 0], pts[alive, i, 1] = nx[alive], ny[alive]
        count[alive] = i + 1
        ldx, ldy = dx, dy
    return pts, count


# --------------------------------------------------------------------------- putting paint down
class _Canvases:
    """One drawing surface per group, at SS times the size; a piece's surface covers only its box."""

    def __init__(self, ground, group, boxes):
        self.group, self.boxes = group, boxes
        g8 = (np.clip(ground, 0, 1) * 255 + 0.5).astype(np.uint8)
        self.ims = []
        for (x0, y0, x1, y1) in boxes:
            im = Image.fromarray(g8[y0:y1, x0:x1], "RGB").resize(((x1 - x0) * SS, (y1 - y0) * SS), Image.BILINEAR)
            self.ims.append(im)
        self.draws = [ImageDraw.Draw(im) for im in self.ims]
        # a piece is laid back through its mask, softened by under a pixel so its edge is not a staircase
        self.masks = [None] + [np.clip(ndimage.gaussian_filter((group[y0:y1, x0:x1] == g).astype(np.float32), 0.6), 0, 1)
                               for g, (x0, y0, x1, y1) in enumerate(boxes) if g > 0]

    def lay(self, pts, count, groups, colours, radius, order):
        off = np.array([[b[0], b[1]] for b in self.boxes], np.float32)
        p = ((pts - off[groups][:, None, :] + 0.5) * SS).tolist()
        cols = [tuple(c) for c in (np.clip(colours, 0, 1) * 255 + 0.5).astype(np.uint8).tolist()]
        r = radius * SS
        width = max(1, int(round(2 * r)))
        cnt, grp = count.tolist(), groups.tolist()
        for j in order.tolist():
            d, c, q, k = self.draws[grp[j]], cols[j], p[j], cnt[j]
            (ax, ay), (bx, by) = q[0], q[k - 1]
            if k > 1:
                d.line([tuple(t) for t in q[:k]], fill=c, width=width, joint="curve")
                d.ellipse((bx - r, by - r, bx + r, by + r), fill=c)
            d.ellipse((ax - r, ay - r, ax + r, ay + r), fill=c)

    def flatten(self):
        """All the groups as one picture at the picture's own size (floats 0..1)."""
        def down(im):
            return np.asarray(im.resize((im.width // SS, im.height // SS), Image.BOX), np.float32) / 255.0
        out = down(self.ims[0])
        for g, (x0, y0, x1, y1) in enumerate(self.boxes):
            if g == 0:
                continue
            m = self.masks[g][..., None]
            out[y0:y1, x0:x1] = out[y0:y1, x0:x1] * (1 - m) + down(self.ims[g]) * m
        return out


def paint(src, index, plan=None, piece_ids=(), layers=LAYERS, seed=31520, jitter=0.05, say=None):
    """Repaint ``src`` in strokes. Returns ``(picture, plan)``; give the plan back with another picture of
    the same scene to lay the very same strokes with that picture's colours."""
    src = np.clip(np.asarray(src, np.float32), 0, 1)
    rng = np.random.default_rng(seed)
    if plan is None:
        group, boxes = make_groups(index, piece_ids)
        plan = {"group": group, "boxes": boxes, "field": tangent_field(src), "layers": []}
        planning = True
    else:
        group, boxes = plan["group"], plan["boxes"]
        planning = False
    cv = _Canvases(reference(src, group, boxes, layers[0]["radius"] * 1.5), group, boxes)
    canvas = cv.flatten() if planning else None
    total = 0
    for li, layer in enumerate(layers):
        ref = reference(src, group, boxes, max(0.6, layer["radius"] * 0.5))
        if planning:
            x0, y0 = _starts(ref, canvas, group, layer, rng, layer["err"] is None)
            pts, count = _paths(x0, y0, ref, canvas, group, plan["field"], layer, rng)
            n = len(x0)
            j = jitter * layer.get("vary", 1.0)             # value first, then a smaller drift in hue
            nudge = (1 + np.clip(rng.normal(0, j, (n, 1)), -2.4 * j, 2.4 * j)
                     + rng.normal(0, j * 0.45, (n, 3))).astype(np.float32)
            plan["layers"].append({"pts": pts, "count": count, "nudge": nudge, "order": rng.permutation(n)})
        rec = plan["layers"][li]
        pts, count = rec["pts"], rec["count"]
        xi, yi = pts[:, 0, 0].astype(np.int32), pts[:, 0, 1].astype(np.int32)
        cv.lay(pts, count, group[yi, xi].astype(np.int32), ref[yi, xi] * rec["nudge"], layer["radius"], rec["order"])
        total += len(count)
        if say:
            say(f"  brush {layer['radius']:4.1f} px: {len(count):7d} strokes, mean {count.mean():.1f} points")
        if planning and li + 1 < len(layers):
            canvas = cv.flatten()
    if say:
        say(f"  {total} strokes in all")
    return cv.flatten(), plan


def main():
    import argparse
    import time
    from pathlib import Path
    ap = argparse.ArgumentParser(description="repaint any picture in strokes (no pieces): a quick look")
    ap.add_argument("picture")
    ap.add_argument("out")
    a = ap.parse_args()
    src = np.asarray(Image.open(a.picture).convert("RGB"), np.float32) / 255.0
    t = time.time()
    out, _ = paint(src, np.zeros(src.shape[:2], int), say=print)
    Image.fromarray((out * 255 + 0.5).astype(np.uint8), "RGB").save(Path(a.out))
    print(f"wrote {a.out} in {time.time() - t:.0f} s")


if __name__ == "__main__":
    main()

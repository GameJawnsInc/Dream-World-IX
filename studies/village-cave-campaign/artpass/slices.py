"""Depth slices: a front piece cut into layers by its own depth, so a walker is sorted against it part by part.

A front piece used to be ONE layer at ONE depth, its foot's. The engine depth-tests a character per vertex, and the
camera looks down: a point h up is nearer the camera than the floor under it (by h * sin(pitch) / 4 kit depth units).
So a walker's head, 440 up, is 65 units nearer than his feet at pitch 36, and stood less than about 320 behind a
piece's foot his head and chest were drawn in front of the piece's single plane. The real object's upper part is
nearer the camera too; one flat layer cannot say so.

Here the piece's pixels are grouped by the depth the render's own depth pass gives them, in steps of ``step`` kit
depth units, and each group becomes its own layer at its own depth. An upright object comes out as bands
across the screen, each a little nearer than the one below; an arch comes out as its legs' bands and its lintel; a
piece all at one depth stays one layer. No walker can be drawn wrongly by more than half a step.

    pure:   depth_slices(mask, z, step)  ->  [(slice_mask, z_int), ...]   nearest first
            clean_depth(mask, z)         ->  z with lone outliers taken out (a masked 5x5 median)
            split_sparse(mask)           ->  a slice that fills little of its box (a ring, an arc), as tighter parts
            step_for(pitch_deg, height)  ->  the depth step that ``height`` world units of height make at this pitch

No Blender and no game install: numpy and scipy only (tests: ff9mapkit/tests/test_artpass_depth_slices.py).
"""
import math

import numpy as np
from scipy import ndimage


def step_for(pitch_deg, height):
    """The kit depth step that ``height`` world units of HEIGHT make at a camera pitched ``pitch_deg`` down: the depth
    is the view distance / 4, and a point h up is h * sin(pitch) nearer along the view."""
    return height * math.sin(math.radians(pitch_deg)) / 4.0


def clean_depth(mask, z, size=5):
    """``z`` over ``mask`` with lone outliers removed: each pixel takes the median of a ``size`` window round it, in
    which every pixel outside the piece, and the piece's outermost two, are first filled from the nearest pixel well
    inside it (so the edge is pulled neither toward whatever lies behind the piece nor toward a bad edge pixel). A
    depth pass is one sample a pixel, so a silhouette pixel can carry the depth of the thing behind; left in, each
    would put a speck in a far slice. Where the piece is too thin to have an inside, its own pixels are the fill."""
    mask = np.asarray(mask, bool)
    z = np.asarray(z, np.float32)
    if not mask.any():
        return z
    inside = ndimage.binary_erosion(mask, iterations=2)
    thin = mask & ~ndimage.binary_dilation(inside, iterations=4)       # parts with no inside keep their own depth
    src = inside | thin
    _d, (iy, ix) = ndimage.distance_transform_edt(~src, return_indices=True)
    filled = np.where(mask & ~src, z, z[iy, ix])                       # an edge pixel keeps its vote; the outside has none
    return np.where(mask, ndimage.median_filter(filled, size=size, mode="nearest"), z)


def depth_slices(mask, z, step, min_px=64, overlap=2):
    """Cut ``mask`` into slices by depth: ``[(slice_mask, z_int), ...]``, the nearest slice first.

    ``z`` is the depth of every pixel (the engine's layer depth units; only ``mask``'s pixels are read) and ``step``
    the depth one slice may span. Pixels are binned ``floor((z - z_near) / step)``; a bin with fewer than ``min_px``
    pixels joins the nearest bin that has enough (so a few stray pixels never make a layer); each slice's depth is
    the middle of its bin, rounded (the engine's layer depth is an integer), so no pixel of an unmerged bin is more
    than half a step from its layer. Two slices that round to the same
    depth are one. Every pixel of ``mask`` is in exactly one slice BEFORE the overlap; then each slice is grown
    ``overlap`` pixels into its neighbours (never outside ``mask``), so the bilinear edge between two slices is covered
    twice and no hairline of a walker shows between them.

    ``step <= 0`` or an empty mask: one slice (the whole mask) at its median depth, or none."""
    mask = np.asarray(mask, bool)
    if not mask.any():
        return []
    zz = np.asarray(z, np.float64)[mask]
    if step <= 0:
        return [(mask.copy(), int(round(float(np.median(zz)))))]
    bins = np.floor((zz - zz.min()) / float(step)).astype(int)
    counts = np.bincount(bins)
    big = np.nonzero(counts >= min_px)[0]
    if len(big) == 0:
        big = np.array([int(np.argmax(counts))])
    # every bin -> the nearest bin with enough pixels (ties go to the nearer bin)
    to = big[np.abs(np.arange(len(counts))[:, None] - big[None, :]).argmin(1)]
    bins = to[bins]
    depth_of = {int(b): int(round(float(zz.min() + (b + 0.5) * step))) for b in big}
    label = np.full(mask.shape, -1, int)
    label[mask] = [depth_of[int(b)] for b in bins]            # slices that round to one depth merge here
    out = []
    for zi in sorted(set(depth_of.values())):
        m = label == zi
        if overlap > 0:
            m = ndimage.binary_dilation(m, iterations=overlap) & mask
        out.append((m, zi))
    return out


def _box(mask):
    ys, xs = np.nonzero(mask)
    return (ys.max() - ys.min() + 1) * (xs.max() - xs.min() + 1)


def split_sparse(mask, fill=0.2, min_side=320, overlap=2, cuts=2):
    """A slice as parts whose boxes are tighter: ``[mask, ...]``. A layer's texture is its bounding box, and a slice that
    is a long arc (a round wall's) or a diagonal (a leaning rail's) fills little of it. While a part fills less than
    ``fill`` of its box and the box's longer side is over ``min_side`` pixels, it is cut in two across that side, at the
    middle, each half grown ``overlap`` pixels over the cut (inside the slice), as two slices overlap. The cut is kept
    only if the parts' boxes together are under three-quarters of the uncut box (a closed ring gains nothing: its
    halves' boxes are its own box's halves). A part that is dense or small comes back whole. At most ``cuts`` cuts
    deep (4 parts): every part is one more layer, so the defaults cut only where a big box is four-fifths empty."""
    mask = np.asarray(mask, bool)
    ys, xs = np.nonzero(mask)
    if len(ys) == 0:
        return []
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    h, w = y1 - y0, x1 - x0
    if cuts <= 0 or max(h, w) <= min_side or len(ys) >= fill * h * w:
        return [mask]
    a, b = np.zeros_like(mask), np.zeros_like(mask)
    if w >= h:
        mid = x0 + w // 2
        a[:, :mid + overlap], b[:, mid - overlap:] = mask[:, :mid + overlap], mask[:, mid - overlap:]
    else:
        mid = y0 + h // 2
        a[:mid + overlap], b[mid - overlap:] = mask[:mid + overlap], mask[mid - overlap:]
    parts = split_sparse(a, fill, min_side, overlap, cuts - 1) + split_sparse(b, fill, min_side, overlap, cuts - 1)
    return parts if sum(_box(p) for p in parts) < 0.75 * h * w else [mask]

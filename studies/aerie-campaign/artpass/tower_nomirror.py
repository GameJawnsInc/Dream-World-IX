#!/usr/bin/env python3
"""The Signal Tower's mirror-less plate, carried onto a new plate without a second render.

    py studies/aerie-campaign/artpass/tower_nomirror.py <old plate.png> <old plate_nomirror.png> [--out HG_TOWER/art/plate_nomirror.png]

``plate_nomirror.png`` (the plate the logic pass puts under a tilted mirror layer) was its own render and its own
finish, so its strokes differ from the plate's by a few levels everywhere. When the plate is re-rendered for a change
away from the mirror (the polish pass: the smoke and the worn track), this makes the new mirror-less plate from
the NEW plate everywhere but where the mirror is: there it keeps the old mirror-less pixels. Where the mirror is =
where the old pair differ by more than ``--thr`` levels, inside a box round the deck, grown by ``--grow`` and
feathered by ``--feather`` pixels. Prints how many pixels it took and how far the kept part lies from anything the
new plate changed (it must not overlap the change: re-render the pair if it does)."""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

HERE = Path(__file__).resolve().parent
ART = HERE.parent / "HG_TOWER" / "art"
BOX = (480, 880, 880, 1240)          # x0, y0, x1, y1 on the 1536 x 1792 plate: the deck, the mirror and its yoke


def rgb(p):
    return np.asarray(Image.open(p).convert("RGB"), float)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("old_plate")
    ap.add_argument("old_nomirror")
    ap.add_argument("--plate", default=str(ART / "plate.png"))
    ap.add_argument("--out", default=str(ART / "plate_nomirror.png"))
    ap.add_argument("--thr", type=float, default=40.0)
    ap.add_argument("--grow", type=int, default=8)
    ap.add_argument("--feather", type=float, default=3.0)
    a = ap.parse_args()
    old, oldn, new = rgb(a.old_plate), rgb(a.old_nomirror), rgb(a.plate)
    assert old.shape == oldn.shape == new.shape, "the three plates must be the same size"
    m = np.abs(old - oldn).max(-1) > a.thr
    box = np.zeros_like(m)
    x0, y0, x1, y1 = BOX
    box[y0:y1, x0:x1] = True
    m &= box
    m = ndimage.binary_closing(m, iterations=4)
    m = ndimage.binary_fill_holes(m)
    m = ndimage.binary_dilation(m, iterations=a.grow)
    w = np.clip(ndimage.gaussian_filter(m.astype(float), a.feather), 0, 1)
    w = np.maximum(w, m * 1.0)
    out = new * (1 - w[..., None]) + oldn * w[..., None]
    Image.fromarray(np.clip(np.rint(out), 0, 255).astype(np.uint8)).save(a.out)
    changed = np.abs(new - old).max(-1) > a.thr
    dist = ndimage.distance_transform_edt(~changed)
    kept = w > 0.01
    print(f"kept {int(kept.sum())} old mirror-less pixels ({int(m.sum())} whole); the nearest pixel the new plate changed "
          f"by more than {a.thr:.0f} levels is {dist[kept].min():.0f} px from them; {int((changed & kept).sum())} overlap")
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()

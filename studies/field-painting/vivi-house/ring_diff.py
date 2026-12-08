"""Compare two ``ring_check.py`` runs' frames: where did the picture change, outside the characters?

    py studies/field-painting/vivi-house/ring_diff.py <before run dir> <after run dir>

For each frame (vivi-spawn, vivi-door) it masks the characters (Zidane, and Vivi idling on his doorstep, the only
things that move between two runs: an unchanged rerun differs by 0 pixels outside them) and prints every screen
column where a pixel moved by more than 24 levels of 255 (summed over RGB), with the canvas x it lands on. A 1-px
line down a piece's far edge shows as one column at that edge's canvas x, as tall as the piece's opaque edge.

Works at any window size: the field is pillarboxed at 24/1280 of the frame's width on each side, so one game px
is (width - 2 * that) / 384 screen px across (3.21 at 1280x720, 4.81 at 1920x1080).
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

# the characters at the two spots, in a 1280x720 frame (scaled with the frame's width)
CHARACTERS = {"vivi-spawn": [(440, 330, 600, 600), (600, 0, 720, 100)], "vivi-door": [(600, 250, 740, 500)]}


def load(run, name):
    return np.asarray(Image.open(Path(run) / "shots" / f"{name}.png").convert("RGB")).astype(np.int16)


def main():
    before, after = sys.argv[1], sys.argv[2]
    for name, boxes in CHARACTERS.items():
        b, a = load(before, name), load(after, name)
        if b.shape != a.shape:
            sys.exit(f"{name}: the runs' frames differ in size ({b.shape[1]}x{b.shape[0]} vs {a.shape[1]}x{a.shape[0]})")
        h, w = b.shape[:2]
        k = w / 1280
        x0 = w * 24 / 1280
        game_px = (w - 2 * x0) / 384
        d = np.abs(b - a).sum(-1)
        for (bx0, by0, bx1, by1) in boxes:
            d[int(by0 * k):int(by1 * k), int(bx0 * k):int(bx1 * k)] = 0
        moved = d > 24
        print(f"{name} ({w}x{h}): {int(moved.sum())} pixels moved outside the characters")
        for c in np.nonzero(moved.sum(0))[0]:
            ys = np.nonzero(moved[:, c])[0]
            print(f"   col {c} (canvas x {(c - x0) / game_px:.2f}): {len(ys)} px, rows {ys.min()}-{ys.max()}, "
                  f"mean change {d[moved[:, c], c].mean():.0f}")


if __name__ == "__main__":
    main()

r"""CONTACT SHEETS OF A `so-part` CAST -- the stock control over the mark, matched by time.

    py part_cast_sheets.py <casts dir>                  # ...\so-part-casts\<vehicle>\casts\<date>
    py part_cast_sheets.py <casts dir> --from 5.0 --to 9.0 --cols 6
    py part_cast_sheets.py <casts dir> --diff           # and how far each matched pair differs

`<casts dir>` holds `stock\` and `mark\`, each a harness run's frames and its `*.shots.json` (every
frame's seconds since the command was committed).  The two casts are separate launches, so no frame of
one is the same instant of the other: each mark frame is paired with the stock frame nearest in time.
Writes, beside the two folders:

    sheet-mark.png                 the mark cast, every frame of the window, in order
    sheet-stock-over-mark.png      pairs: the control above, the mark below

`--diff` prints, for every pair, the share of pixels whose colour differs by more than a threshold.  It
is a number to sort frames by, not a verdict: two launches differ in particles, in camera shake and in
who acted when, so stock against stock is not zero either.  The frames are for the owner to read.

Reads and writes the given folder only (frames captured from the game: SCRATCH, never the repo).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import List, Tuple


def shots(d: Path) -> List[Tuple[float, Path]]:
    idx = next(d.glob("*.shots.json"))
    doc = json.loads(idx.read_text(encoding="utf-8"))
    return [(s["t"], d / s["name"]) for s in doc["shots"] if (d / s["name"]).exists()]


def nearest(rows: List[Tuple[float, Path]], t: float) -> Tuple[float, Path]:
    return min(rows, key=lambda r: abs(r[0] - t))


def main(argv=None) -> int:
    from PIL import Image, ImageDraw
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("casts")
    ap.add_argument("--from", dest="t0", type=float, default=0.0)
    ap.add_argument("--to", dest="t1", type=float, default=1e9)
    ap.add_argument("--cols", type=int, default=6)
    ap.add_argument("--scale", type=int, default=3, help="shrink each frame by this factor")
    ap.add_argument("--tag", default="", help="suffix for the sheet names (a second window of one cast)")
    ap.add_argument("--diff", action="store_true")
    a = ap.parse_args(argv)
    root = Path(a.casts)
    stock, mark = shots(root / "stock"), shots(root / "mark")
    win = [r for r in mark if a.t0 <= r[0] <= a.t1]
    if not win:
        raise SystemExit("no mark frame between %.1f and %.1f s" % (a.t0, a.t1))
    w, h = Image.open(win[0][1]).size
    tw, th = w // a.scale, h // a.scale
    rows = (len(win) + a.cols - 1) // a.cols

    def tile(t: float, p: Path, label: str):
        im = Image.open(p).convert("RGB").resize((tw, th))
        ImageDraw.Draw(im).text((6, 4), "%s %s  %.2f s" % (label, p.stem[-3:], t), fill=(255, 255, 0))
        return im

    one = Image.new("RGB", (tw * a.cols, th * rows))
    two = Image.new("RGB", (tw * a.cols, th * rows * 2))
    for i, (t, p) in enumerate(win):
        x, y = (i % a.cols) * tw, i // a.cols
        one.paste(tile(t, p, "mark"), (x, y * th))
        ts, ps = nearest(stock, t)
        two.paste(tile(ts, ps, "stock"), (x, y * 2 * th))
        two.paste(tile(t, p, "mark"), (x, (y * 2 + 1) * th))
        if a.diff:
            import numpy as np
            da = np.asarray(Image.open(ps).convert("RGB"), np.int16)
            db = np.asarray(Image.open(p).convert("RGB"), np.int16)
            far = (np.abs(da - db).max(-1) > 48)
            print("mark %s (%.2f s) vs stock %s (%.2f s): %.1f%% of pixels differ"
                  % (p.stem[-3:], t, ps.stem[-3:], ts, 100.0 * far.mean()))
    suffix = ("-" + a.tag) if a.tag else ""
    one.save(root / ("sheet-mark%s.png" % suffix))
    two.save(root / ("sheet-stock-over-mark%s.png" % suffix))
    print("%d mark frame(s), %.2f to %.2f s -> %s" % (len(win), win[0][0], win[-1][0], root))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

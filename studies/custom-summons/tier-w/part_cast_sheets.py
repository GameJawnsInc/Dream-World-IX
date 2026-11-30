r"""CONTACT SHEETS OF A `so-part` CAST -- the stock control over the mark, matched by time.

    py part_cast_sheets.py <casts dir>                  # ...\so-part-casts\<vehicle>\casts\<date>
    py part_cast_sheets.py <casts dir> --from 5.0 --to 9.0 --cols 6
    py part_cast_sheets.py <casts dir> --diff           # and how far each matched pair differs
    py part_cast_sheets.py <casts dir> --rows stock,reskin,composed    # three casts, one change each

`<casts dir>` holds `stock\` and `mark\`, each a harness run's frames and its `*.shots.json` (every
frame's seconds since the command was committed).  The two casts are separate launches, so no frame of
one is the same instant of the other: each mark frame is paired with the stock frame nearest in time.
Writes, beside the two folders:

    sheet-mark.png                 the mark cast, every frame of the window, in order
    sheet-stock-over-mark.png      pairs: the control above, the mark below

`--diff` prints, for every pair, the share of pixels whose colour differs by more than a threshold.  It
is a number to sort frames by, not a verdict: two launches differ in particles, in camera shake and in
who acted when, so stock against stock is not zero either.  The frames are for the owner to read.

`--rows a,b,...` names the run folders, top row first (default `stock,mark`).  The LAST one sets the
columns -- one per frame of it in the window -- and every row above it is the frame of that run nearest
in time.  The sheets are then `sheet-<last>.png` and `sheet-<a>-over-<b>-....png`, and `--diff` is the
last run against the one above it.

`--lag name=seconds,...` is for launches whose effect did not start the same time after the command
(another unit acted first): that run's frames are read as that many seconds EARLIER, so every row is on
the first row's clock.  The label on a tile is the frame's own time, as captured.

Reads and writes the given folder only (frames captured from the game: SCRATCH, never the repo).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import List, Tuple


def shots(d: Path, lag: float = 0.0) -> List[Tuple[float, Path]]:
    """``[(seconds on the sheet's clock, frame)]``: the frame's own time less the run's ``lag``."""
    idx = next(d.glob("*.shots.json"))
    doc = json.loads(idx.read_text(encoding="utf-8"))
    return [(s["t"] - lag, d / s["name"]) for s in doc["shots"] if (d / s["name"]).exists()]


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
    ap.add_argument("--rows", default="stock,mark",
                    help="the run folders, top row first; the last one sets the columns")
    ap.add_argument("--lag", default="",
                    help="name=seconds,...: read that run's frames as this much earlier")
    a = ap.parse_args(argv)
    root = Path(a.casts)
    names = [n for n in a.rows.split(",") if n]
    if len(names) < 2:
        raise SystemExit("--rows names at least two run folders")
    lags = {}
    for part in filter(None, a.lag.split(",")):
        name, _, sec = part.partition("=")
        if name not in names:
            raise SystemExit("--lag names %r, which is not one of --rows %s" % (name, names))
        lags[name] = float(sec)
    last = names[-1]
    above = [(n, shots(root / n, lags.get(n, 0.0))) for n in names[:-1]]
    mark = shots(root / last, lags.get(last, 0.0))
    win = [r for r in mark if a.t0 <= r[0] <= a.t1]
    if not win:
        raise SystemExit("no %s frame between %.1f and %.1f s" % (last, a.t0, a.t1))
    w, h = Image.open(win[0][1]).size
    tw, th = w // a.scale, h // a.scale
    rows = (len(win) + a.cols - 1) // a.cols

    def tile(t: float, p: Path, label: str):
        im = Image.open(p).convert("RGB").resize((tw, th))
        ImageDraw.Draw(im).text((6, 4), "%s %s  %.2f s" % (label, p.stem[-3:], t + lags.get(label, 0.0)),
                                fill=(255, 255, 0))
        return im

    deep = len(names)
    one = Image.new("RGB", (tw * a.cols, th * rows))
    two = Image.new("RGB", (tw * a.cols, th * rows * deep))
    for i, (t, p) in enumerate(win):
        x, y = (i % a.cols) * tw, i // a.cols
        one.paste(tile(t, p, last), (x, y * th))
        for k, (name, frames) in enumerate(above):
            ts, ps = nearest(frames, t)
            two.paste(tile(ts, ps, name), (x, (y * deep + k) * th))
        two.paste(tile(t, p, last), (x, (y * deep + deep - 1) * th))
        if a.diff:
            import numpy as np
            da = np.asarray(Image.open(ps).convert("RGB"), np.int16)
            db = np.asarray(Image.open(p).convert("RGB"), np.int16)
            far = (np.abs(da - db).max(-1) > 48)
            print("%s %s (%.2f s) vs %s %s (%.2f s): %.1f%% of pixels differ"
                  % (last, p.stem[-3:], t, above[-1][0], ps.stem[-3:], ts, 100.0 * far.mean()))
    suffix = ("-" + a.tag) if a.tag else ""
    one.save(root / ("sheet-%s%s.png" % (last, suffix)))
    two.save(root / ("sheet-%s%s.png" % ("-over-".join(names), suffix)))
    print("%d %s frame(s), %.2f to %.2f s -> %s" % (len(win), last, win[0][0], win[-1][0], root))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

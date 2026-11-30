r"""HOW MUCH WIDER IS ONE CAST'S FRAME THAN ANOTHER'S -- measured on the captured frames.

    py cast_scale_fit.py <casts dir> --pair reskin,composed --lag reskin=0.45,composed=2.55
    py cast_scale_fit.py <casts dir> --pair stock,reskin --windows 5-11.5,14.5-20,20-26

`<casts dir>` holds one folder per run, each a harness run's frames and its `*.shots.json` (the layout
`part_cast_sheets.py` reads; `--lag` is that tool's, and means the same).  For every frame of the second
run it takes the first run's frame nearest in time and finds the scale about the frame centre that
maps the first onto the second best: the first frame is shrunk or grown by s, and the two are
correlated over a central window above the party's status box.  A camera edit that only moves the
focal distance from H0 to H1 predicts s = H1 / H0.

It is a number from pictures of two separate launches, so it is noisy: the particles are not the same
particles, and a pair is up to 0.15 s apart.  Pairs that correlate under 0.5 at their best scale are
dropped, and the report is the median and quartiles of the rest per window.  The probe log's own focal
distance is the measurement (`phoenix_compose_score.py`); this says the frames agree with it.

Reads the given folder and writes nothing.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

W, H = 320, 180
#: rows of the shrunk frame kept: the party's status box sits under them and never scales
KEEP = int(H * 0.70)
WINDOWS = "5-11.5,11.5-14.5,14.5-20,20-26,26-32.5"


def shots(d: Path, lag: float):
    doc = json.loads(next(d.glob("*.shots.json")).read_text(encoding="utf-8"))
    return [(s["t"] - lag, d / s["name"]) for s in doc["shots"] if (d / s["name"]).exists()]


def fit(ref, other):
    """``(best correlation, the scale it is at)`` mapping grey frame ``ref`` onto ``other``."""
    import numpy as np
    from PIL import Image
    best = (-2.0, None)
    for s in np.arange(0.55, 1.301, 0.0125):
        w, h = max(2, int(round(W * s))), max(2, int(round(H * s)))
        small = np.asarray(Image.fromarray(ref).resize((w, h), Image.BILINEAR), np.float32)
        a = np.full((H, W), np.nan, np.float32)
        x0, y0 = (W - w) // 2, (H - h) // 2
        sx0, sy0, dx0, dy0 = max(0, -x0), max(0, -y0), max(0, x0), max(0, y0)
        cw, ch = min(W - dx0, w - sx0), min(H - dy0, h - sy0)
        a[dy0:dy0 + ch, dx0:dx0 + cw] = small[sy0:sy0 + ch, sx0:sx0 + cw]
        a, b = a[:KEEP], other[:KEEP]
        m = ~np.isnan(a)
        m[:, : W // 8] = False
        m[:, -W // 8:] = False
        m[: H // 12] = False
        if m.sum() < 2000 or a[m].std() < 4 or b[m].std() < 4:
            continue
        c = float(np.corrcoef(a[m], b[m])[0, 1])
        if c > best[0]:
            best = (c, float(s))
    return best


def main(argv=None) -> int:
    import numpy as np
    from PIL import Image
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("casts")
    ap.add_argument("--pair", required=True, help="a,b: the scale that maps a frame of run a onto run b's")
    ap.add_argument("--lag", default="", help="name=seconds,...: read that run's frames as this much earlier")
    ap.add_argument("--windows", default=WINDOWS, help="lo-hi,... in seconds on the first run's clock")
    a = ap.parse_args(argv)
    root = Path(a.casts)
    ref_name, other_name = a.pair.split(",")
    lags = {n: float(s) for n, _, s in (p.partition("=") for p in a.lag.split(",") if p)}

    def grey(p):
        return np.asarray(Image.open(p).convert("L").resize((W, H), Image.BILINEAR), np.float32)

    ref, oth = shots(root / ref_name, lags.get(ref_name, 0.0)), shots(root / other_name, lags.get(other_name, 0.0))
    print("%s -> %s: the scale that maps a %s frame onto the %s frame of the same moment"
          % (ref_name, other_name, ref_name, other_name))
    for win in a.windows.split(","):
        lo, hi = (float(x) for x in win.split("-"))
        got = []
        for t, p in oth:
            if not lo <= t <= hi:
                continue
            tr, pr = min(ref, key=lambda r: abs(r[0] - t))
            if abs(tr - t) > 0.15:
                continue
            c, s = fit(grey(pr), grey(p))
            if s is not None and c > 0.5:
                got.append(s)
        if got:
            print("  %5.1f - %5.1f s: %2d pairs; scale median %.3f, quartiles %.3f - %.3f"
                  % (lo, hi, len(got), np.median(got), np.percentile(got, 25), np.percentile(got, 75)))
        else:
            print("  %5.1f - %5.1f s: no pair fit" % (lo, hi))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

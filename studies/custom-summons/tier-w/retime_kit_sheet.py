r"""SIDE BY SIDE: a stock cast and a retimed cast of the same summon, lined up on the effect's clock.

    py retime_kit_sheet.py <stock run> <retimed run> --ticks -12 --out <folder>

Each run folder is a harness run (`retime_kit_cast.py`): `shots\*.png` and `*.shots.json` (every
frame's seconds since the command was committed).  The two casts are separate launches, so the
effect starts a slightly different time after the command in each, and no frame of one is the same
instant as a frame of the other.

THE ALIGNMENT IS MEASURED, NOT ASSUMED.  Every frame is shrunk to a grey thumbnail (the party's
status box masked out) and every stock frame is correlated with every retimed frame.  A retime makes
the retimed cast equal to stock until the phase ends (one time offset, P) and equal to stock N ticks
earlier after it (another, D).  The tool fits P, D and the stock time the cast switches from one to
the other, and prints them.  D - P is the retime as the pictures show it; at 15 ticks a second a
retime of N ticks predicts N / 15 seconds.  If the two disagree, the sheet is still written and the
disagreement is printed first.

Writes into ``--out``:

    sheet-entrance.png   the stock cast above, the retimed cast below, at the SAME moment of the
                         effect (offset P), from the first lit frame to a little past the stock cut:
                         the retimed row reaches the next shot first
    sheet-after.png      pairs at the same moment of the CINEMATIC (offset D), the rest of the
                         effect, about one a second: after the phase they should show the same thing
    sheet-fit.txt        the fit and every pair's correlation

The frames are stock-derived pictures: the output folder must be under SCRATCH, never the repo.  The
correlations are for lining the casts up, not a verdict on the look; two launches differ in
particles and in camera shake.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

TICKS_PER_SECOND = 15.0
THUMB = (64, 36)
TILE = (384, 216)
#: offsets searched, seconds (retimed time = stock time + offset)
OFFSETS = np.round(np.arange(-4.0, 4.0001, 0.02), 2)


def _refuse_repo(p: Path) -> Path:
    p = p.resolve()
    for anc in (p, *p.parents):
        if (anc / ".git").exists():
            raise SystemExit("refusing to write stock-derived frames under a git checkout: %s" % p)
    return p


def load_run(d: Path):
    js = sorted(d.glob("*.shots.json"))
    if len(js) != 1:
        raise SystemExit("%s: expected one *.shots.json, found %d" % (d, len(js)))
    shots = json.loads(js[0].read_text(encoding="utf-8"))["shots"]
    t = np.array([s["t"] for s in shots], dtype=float)
    paths = [d / "shots" / s["name"] for s in shots]
    return t, paths


def thumb(path: Path) -> np.ndarray:
    im = Image.open(path).convert("L").resize(THUMB, Image.BILINEAR)
    a = np.asarray(im, dtype=float)
    h, w = a.shape
    a = a.copy()
    a[int(h * 0.74):, int(w * 0.45):] = np.nan          # the party's status box never moves
    return a


def corr_matrix(A, B) -> np.ndarray:
    def flat(xs):
        m = np.stack([x.ravel() for x in xs])
        ok = ~np.isnan(m[0])
        m = m[:, ok]
        m = m - m.mean(axis=1, keepdims=True)
        n = np.linalg.norm(m, axis=1, keepdims=True)
        return m / np.where(n == 0, 1, n), n.ravel()
    a, na = flat(A)
    b, nb = flat(B)
    c = a @ b.T
    c[na < 1e-6, :] = 0                                    # a black frame correlates with nothing
    c[:, nb < 1e-6] = 0
    return c


def nearest(ts: np.ndarray, t: float) -> int:
    return int(np.argmin(np.abs(ts - t)))


def fit(ts, te, C, lit):
    """``(P, D, split index, V)``: offsets before and after the switch, maximising summed correlation
    over the lit stock frames.  V[i, k] is stock frame i's correlation at offset OFFSETS[k]."""
    V = np.zeros((len(ts), len(OFFSETS)))
    for i, t in enumerate(ts):
        for k, o in enumerate(OFFSETS):
            j = nearest(te, t + o)
            V[i, k] = C[i, j] if abs(te[j] - (t + o)) < 0.2 else 0.0
    V[~lit, :] = 0.0
    pre = np.cumsum(V, axis=0)
    tot = pre[-1]
    best = (-1e9, 0, 0, 0)
    for s in range(1, len(ts)):
        left = pre[s - 1]                                  # frames 0..s-1 use P
        right = tot - left                                 # frames s.. use D
        kp, kd = int(np.argmax(left)), int(np.argmax(right))
        score = left[kp] + right[kd]
        if score > best[0]:
            best = (score, kp, kd, s)
    _score, kp, kd, s = best
    return float(OFFSETS[kp]), float(OFFSETS[kd]), s, V


def tile(path: Path, label: str) -> Image.Image:
    im = Image.open(path).convert("RGB").resize(TILE, Image.BILINEAR)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, TILE[0], 16], fill=(0, 0, 0))
    d.text((4, 3), label, fill=(255, 255, 255))
    return im


def sheet(pairs, cols: int, title: str) -> Image.Image:
    rows = (len(pairs) + cols - 1) // cols
    pad, head = 6, 24
    W = cols * (TILE[0] + pad) + pad
    H = head + rows * (2 * TILE[1] + 3 * pad) + pad
    out = Image.new("RGB", (W, H), (24, 24, 24))
    d = ImageDraw.Draw(out)
    d.text((pad, 6), title, fill=(230, 230, 230))
    for n, (top, bottom) in enumerate(pairs):
        r, c = divmod(n, cols)
        x = pad + c * (TILE[0] + pad)
        y = head + r * (2 * TILE[1] + 3 * pad)
        out.paste(top, (x, y))
        out.paste(bottom, (x, y + TILE[1] + pad))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("stock", type=Path)
    ap.add_argument("retimed", type=Path)
    ap.add_argument("--ticks", type=int, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--cols", type=int, default=7)
    ap.add_argument("--after-every", type=float, default=1.0,
                    help="seconds between pairs on the after sheet")
    ap.add_argument("--lead", type=float, default=6.0,
                    help="seconds before the switch the entrance sheet starts (default 6)")
    a = ap.parse_args(argv)
    out = _refuse_repo(a.out)
    out.mkdir(parents=True, exist_ok=True)

    ts, ps = load_run(a.stock)
    te, pe = load_run(a.retimed)
    A = [thumb(p) for p in ps]
    B = [thumb(p) for p in pe]
    lit = np.array([np.nanmean(x) > 12 for x in A])        # skip black frames (fades, the battle cut)
    C = corr_matrix(A, B)
    P, D, s, V = fit(ts, te, C, lit)
    want = a.ticks / TICKS_PER_SECOND
    # The pictures cannot place a moment more finely than the frames are spaced: each run's frames
    # are about a third of a second apart, so P and D are each known to about half of that and their
    # difference to about one spacing.  (A first version held D - P to 0.15 s, which is finer than the
    # instrument, and called a good fit a disagreement.)
    spacing = max(float(np.median(np.diff(ts))), float(np.median(np.diff(te))))
    lines = ["stock    %s (%d frames)" % (a.stock, len(ts)),
             "retimed  %s (%d frames)" % (a.retimed, len(te)),
             "",
             "fit: retimed time = stock time + P until stock %.2f s, + D after it" % ts[s],
             "  P = %+.2f s, D = %+.2f s, D - P = %+.2f s; a retime of %+d ticks predicts %+.2f s"
             % (P, D, D - P, a.ticks, want),
             "  %s (the frames are %.2f s apart, so the pictures resolve no finer than that)"
             % ("AGREES within one frame spacing" if abs((D - P) - want) <= spacing else
                "DISAGREES by more than one frame spacing -- read the sheets with care", spacing),
             ""]
    kp = int(np.argmin(np.abs(OFFSETS - P)))
    kd = int(np.argmin(np.abs(OFFSETS - D)))
    pre = [V[i, kp] for i in range(s) if lit[i]]
    post = [V[i, kd] for i in range(s, len(ts)) if lit[i]]
    lines.append("mean correlation: before the switch %.3f over %d lit frames, after %.3f over %d"
                 % (np.mean(pre) if pre else 0, len(pre), np.mean(post) if post else 0, len(post)))

    # the entrance: same EFFECT moment, from --lead seconds before the switch to 2 s past it (the
    # party's chant before the summon is the same in both and only takes room)
    first = int(np.argmax(lit))
    ent = [i for i in range(first, len(ts)) if ts[s] - a.lead <= ts[i] <= ts[s] + 2.0]
    pairs = []
    for i in ent:
        j = nearest(te, ts[i] + P)
        pairs.append((tile(ps[i], "stock %.2f s" % ts[i]),
                      tile(pe[j], "retimed %+d: %.2f s" % (a.ticks, te[j]))))
    sheet(pairs, a.cols, "THE ENTRANCE, at the same moment of the effect (retimed = stock %+.2f s). "
          "Top: stock. Bottom: retimed %+d ticks." % (P, a.ticks)).save(out / "sheet-entrance.png")

    # the rest: same moment of the CINEMATIC
    pairs, last = [], -1e9
    lines.append("")
    lines.append("after-sheet pairs (stock t -> retimed t, correlation):")
    for i in range(s, len(ts)):
        if not lit[i] or ts[i] - last < a.after_every:
            continue
        j = nearest(te, ts[i] + D)
        last = ts[i]
        pairs.append((tile(ps[i], "stock %.2f s" % ts[i]),
                      tile(pe[j], "retimed %+d: %.2f s" % (a.ticks, te[j]))))
        lines.append("  %6.2f -> %6.2f  %.3f" % (ts[i], te[j], C[i, j]))
    sheet(pairs, a.cols, "AFTER THE ENTRANCE, at the same moment of the cinematic (retimed = stock "
          "%+.2f s). Top: stock. Bottom: retimed %+d ticks." % (D, a.ticks)).save(out / "sheet-after.png")
    (out / "sheet-fit.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:8]))
    print("wrote %s, %s" % (out / "sheet-entrance.png", out / "sheet-after.png"))
    return 0


if __name__ == "__main__":
    sys.exit(main())

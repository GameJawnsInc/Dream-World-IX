"""Judge the frames pennant_bench.py took: which of the eight pictures is on screen in each, and is it ever none or many?

    py studies/drawn-motion/bench/read_frames.py <the run's folder>       # .harness-runs/<stamp>-pennant_bench

Each frame's patch of screen is compared with what the room must look like there with picture 0..7, with no pennant, and
with all eight at once (a loop that never started), all three made from the room's own art by preview_pennant.composite.
Brightness is fitted first, so a frame in a fade still reads, down to where it is called dim: look at those yourself. ``--self-test`` judges made-up frames with known answers.
Stock's flags (field 851) have no such pictures here. Their frames are only compared with each other: where the patch of
screen changes, a new picture has come up. The speed is counted from the times the frames were written.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import preview_pennant as P  # noqa: E402

ART = P.ROOM / "art"                                     # the scratch copy has the same art
BOX = (97, 230, 139, 249)                                # the patch and a little round it, canvas px
VIEW_TOP = 224                                           # the canvas row at the top of the screen in this room


def expected():
    """{name: the room's patch as an array, canvas px x4} for each picture, for none, and for all at once."""
    bare = Image.open(ART / "plate.png").convert("RGB")
    pics = [Image.open(ART / f"pennant_{k}.png").convert("RGBA") for k in range(P.N)]
    many = pics[0].copy()
    for p in pics[1:]:
        many.alpha_composite(p)
    clear = Image.new("RGBA", pics[0].size, (0, 0, 0, 0))
    want = {**{str(k): p for k, p in enumerate(pics)}, "none": clear, "all": many}
    crop = tuple(v * P.K for v in BOX)
    return {k: P.composite(bare, p).convert("RGB").crop(crop) for k, p in want.items()}


def patch(im, dx=0.0, dy=0.0):
    """The patch of a screen frame: 224 canvas rows fill the height, and the canvas is centred across the width."""
    s = im.height / 224
    x0 = im.width / 2 + (BOX[0] - 192 + dx) * s
    y0 = (BOX[1] - VIEW_TOP + dy) * s
    size = ((BOX[2] - BOX[0]) * 4, (BOX[3] - BOX[1]) * 4)
    return im.transform(size, Image.AFFINE, (s / 4, 0, x0, 0, s / 4, y0), Image.BILINEAR)


def misfit(got, want):
    """How far apart two patches are once brightness and tint are fitted (0 = the same picture, 1 = unrelated)."""
    out = []
    for c in range(3):
        g, w = got[..., c].ravel(), want[..., c].ravel()
        g, w = g - g.mean(), w - w.mean()
        k = (g @ w) / max(w @ w, 1e-9)
        out.append(((g - k * w) ** 2).sum() / max((g ** 2).sum(), 1e-9))
    return float(np.mean(out))


def judge(arr, want):
    if arr.mean() < 4 or arr.std() < 1.5:
        return "black", 0.0, 1.0
    fits = sorted((misfit(arr, w), k) for k, w in want.items())
    if fits[0][0] > 0.7:                                 # the last steps of a fade: too dark to tell the shapes apart
        return "dim", fits[0][0], fits[1][0]
    return fits[0][1], fits[0][0], fits[1][0]


def align(im, want):
    """Where the room really sits on the screen: the small shift that fits best, over every picture."""
    best = min((misfit(np.asarray(patch(im, dx, dy), float), w), dx, dy) for dx in np.arange(-3, 3.01, 0.5)
               for dy in np.arange(-3, 3.01, 0.5) for w in want.values())
    return best


def runs(seq):
    out = []
    for v in seq:
        if out and out[-1][0] == v:
            out[-1][1] += 1
        else:
            out.append([v, 1])
    return out


def self_test():
    want = {k: np.asarray(v, float) for k, v in expected().items()}
    rng, bad = np.random.default_rng(1), []
    for k, w in want.items():
        got = judge(np.clip(w * 0.35 + rng.normal(0, 1.5, w.shape), 0, 255), want)
        if got[0] != k:
            bad.append((k, got))
    if judge(np.zeros_like(want["0"]), want)[0] != "black":
        bad.append("black")
    print("self-test:", "PASS" if not bad else f"FAIL {bad}")
    return not bad


def series(folder, tag):
    fs = [(int(m.group(1)), f) for f in folder.rglob("*.png") if (m := re.fullmatch(rf"{tag}-(\d+)", f.stem))]
    return [f for _k, f in sorted(fs)]


def clock(fs):
    """When each frame was written, in seconds. The game's own clock runs on real time, so this is its time too."""
    return [f.stat().st_mtime for f in fs]


def skips(fs, names, scale):
    """Steps of more than one picture that the pause between two frames does not explain (15 pictures a second)."""
    t, bad = clock(fs), []
    for i in range(1, len(names)):
        if names[i].isdigit() and names[i - 1].isdigit():
            step, room = (int(names[i]) - int(names[i - 1])) % P.N, (t[i] - t[i - 1]) * scale * 15
            if step > room + 1.2:
                bad.append(f"{fs[i].stem}: {step} pictures in the time of {room:.1f}")
    return bad


def stock_flags(folder, scale=0.2):
    """851's red flags: when does the patch they are on change, and after how many changes does it look the same again?"""
    fs, t = series(folder, "stock"), clock(series(folder, "stock"))
    ims = [Image.open(f).convert("RGB") for f in fs]
    w, h = ims[0].size
    a = np.array([np.asarray(im.crop((int(w * .905), int(h * .39), int(w * .99), int(h * .45))), float) for im in ims])
    apart = np.array([np.abs(b - c).mean() for b, c in zip(a[1:], a)])
    cut = apart.max() / 5                                # the same picture twice is nearly nothing; a new one is a lot
    first = [0] + [i + 1 for i, d in enumerate(apart) if d > cut]
    pics = a[first]
    far = np.array([[np.abs(x - y).mean() for y in pics] for x in pics])
    same = {n: float(np.mean([far[i, i + n] for i in range(len(pics) - n)])) for n in range(1, min(13, len(pics) - 2))}
    turn = next((n for n in sorted(same) if same[n] < cut), None)
    rate = (len(first) - 2) / (t[first[-1]] - t[first[1]]) / scale
    print(f"\nstock, field 851: {len(fs)} frames, {len(first)} pictures shown, the same again after {turn}, "
          f"{rate:.2f} pictures a second (rate 128 is 15)")
    print("   how far from the picture n later: " + "  ".join(f"{n}:{v:.1f}" for n, v in same.items()) + f"   (cut {cut:.1f})")
    return {"frames": len(fs), "pictures": len(first), "again_after": turn, "speed": rate, "apart": same, "cut": cut}


def main(folder):
    folder = Path(folder)
    if series(folder, "stock"):
        (folder / "stock.json").write_text(json.dumps(stock_flags(folder), indent=1), encoding="utf-8")
        return
    want = {k: np.asarray(v, float) for k, v in expected().items()}
    room = Image.open(next(folder.rglob("room.png"))).convert("RGB")
    fit, dx, dy = align(room, want)
    print(f"screen {room.size}, the room sits {dx:+.1f}, {dy:+.1f} canvas px off centre (misfit {fit:.3f})")
    report = {"screen": room.size, "shift": [dx, dy], "fit": fit}
    for tag in ("loop", "entry", "reload", "back", "after", "speed"):
        fs = series(folder, tag)
        if not fs:
            continue
        got = [judge(np.asarray(patch(Image.open(f).convert("RGB"), dx, dy), float), want) for f in fs]
        names = [g[0] for g in got]
        r = runs(names)
        steps = Counter((int(b[0]) - int(a[0])) % P.N for a, b in zip(r, r[1:]) if a[0].isdigit() and b[0].isdigit())
        report[tag] = {"frames": len(fs), "seen": Counter(names), "runs": r, "steps": steps,
                       "worst_fit": max((g[1] for g in got), default=0), "least_margin": min(g[2] - g[1] for g in got)}
        print(f"\n{tag}: {len(fs)} frames  " + " ".join(f"{k}x{n}" for k, n in r))
        print(f"   seen {dict(Counter(names))}   steps forward {dict(steps)}   worst misfit {report[tag]['worst_fit']:.3f}"
              f"   least margin {report[tag]['least_margin']:.3f}")
        scale = 1.0 if tag == "speed" else 0.2           # pennant_bench.SLOW
        report[tag]["skips"] = skips(fs, names, scale)
        print(f"   pictures skipped: {report[tag]['skips'] or 'none'}")
        if tag in ("loop", "reload", "after", "speed"):
            t = clock(fs)
            report[tag]["speed"] = sum(k * n for k, n in steps.items()) / (t[-1] - t[0]) / scale
            print(f"   {report[tag]['speed']:.2f} pictures a second (rate 128 is 15)")
    (folder / "pennant.json").write_text(json.dumps(report, indent=1), encoding="utf-8")


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        sys.exit(0 if self_test() else 1)
    main(sys.argv[1])

"""Judge the frames pennant_bench.py took: which picture of each group of flags is up in each, and is it ever none or many?

    py studies/drawn-motion/bench/read_frames.py <the run's folder> [--room HG_TOWER]   # or HG_YARD; .harness-runs/<stamp>-pennant_bench

The room's own rows say which groups it has. For each, the patch of screen is compared with what the room must look like
there with picture 0..7 up, with none, and with all eight at once (a loop that never started), all made from the room's own
art. All the groups of a room start in the same tick at the same rate, so all of them show the same number.
Brightness is fitted first, so a frame in a fade still reads, down to where it is called dim: look at those yourself.
``--self-test`` judges made-up frames with known answers, for both rooms.
Stock's flags (field 851, stock_flags.py) have no such pictures here. Their frames are only compared with each other: where the
patch of screen changes, a new picture has come up. The speed is counted from the times the frames were written.
"""
import argparse
import json
import re
import sys
import tomllib
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops
from scipy.signal import fftconvolve

HERE = Path(__file__).resolve().parent
ROOMS = HERE.parents[1] / "aerie-campaign"
K, N, ROWS = 4, 8, 224                                   # picture px a game px; pictures; the rows of the canvas a screen shows


class Room:
    def __init__(self, name):
        self.dir = ROOMS / name
        read = lambda kind: tomllib.loads((self.dir / f"{name.lower()}.{kind}.toml").read_text(encoding="utf-8"))
        self.layers = read("scene")["layers"]
        self.groups = {r["name"]: r for r in read("field").get("tile_animation", [])}
        self.want = {}                                   # group -> {"0".."7", "none", "all": its patch, 4 px a game px}
        whole = {k: self.canvas([k]) for k in range(N)} | {"none": self.canvas([]), "all": self.canvas(range(N))}
        self.gray = np.asarray(whole[0].convert("L").resize((whole[0].width // K, whole[0].height // K), Image.BOX), float)
        for g in self.groups:
            x, y, w, h = self.box(g)
            self.want[g] = {str(k): np.asarray(im.crop((x * K, y * K, (x + w) * K, (y + h) * K)), float) for k, im in whole.items()}

    def box(self, g):
        r = self.groups[g]
        return (*r["position"], *r["size"])

    def canvas(self, up):
        """The room as the game stacks it, back to front, light layers added, with the pictures ``up`` of every group."""
        rows = [(la["z"], la["image"], la.get("position", (0, 0)), "Abr_1" in la.get("shader", "")) for la in self.layers]
        rows += [(r["z"], r["images"][k], r["position"], False) for r in self.groups.values() for k in up]
        im = None
        for _z, path, (x, y), light in sorted(rows, key=lambda t: -t[0]):
            p = Image.open(self.dir / path).convert("RGBA")
            if im is None:
                im = Image.new("RGB", p.size)
            box = (x * K, y * K, x * K + p.width, y * K + p.height)
            if light:
                im.paste(ImageChops.add(im.crop(box), p.convert("RGB")), box[:2])
            else:
                im.paste(p, box[:2], p)
        return im

    def view(self, im):
        """Which canvas px the screen's top left corner shows (the camera scrolls in some rooms): by matching the whole screen."""
        s = im.height / ROWS
        small = np.asarray(im.convert("L").resize((round(im.width / s), ROWS), Image.BOX), float)
        bars = np.nonzero(small.mean(0) > 2)[0]          # a narrow room has black bars at the sides
        x0, small = bars[0] + 2, small[4:-4, bars[0] + 2:bars[-1] - 1]
        small = small - small.mean()
        c = self.gray
        num = fftconvolve(c - c.mean(), small[::-1, ::-1], mode="valid")
        one = np.ones_like(small)
        var = fftconvolve(c ** 2, one, mode="valid") - fftconvolve(c, one, mode="valid") ** 2 / one.size
        score = num / np.sqrt(np.maximum(var, 1e-6) * (small ** 2).sum())
        y, x = np.unravel_index(int(score.argmax()), score.shape)
        return float(x - x0), float(y - 4), float(score.max())

    def patch(self, im, g, at):
        x, y, w, h = self.box(g)
        s = im.height / ROWS
        return np.asarray(im.transform((w * K, h * K), Image.AFFINE, (s / K, 0, (x - at[0]) * s, 0, s / K, (y - at[1]) * s),
                                       Image.BILINEAR), float)

    def align(self, im):
        """The view, then the part of a pixel that fits the flags best."""
        x, y, score = self.view(im)
        g = next(iter(self.groups))
        best = min((misfit(self.patch(im, g, (x + dx, y + dy)), w), x + dx, y + dy) for dx in np.arange(-1.5, 1.51, 0.25)
                   for dy in np.arange(-1.5, 1.51, 0.25) for w in self.want[g].values())
        return best[1], best[2], best[0], score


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


def runs(seq):
    out = []
    for v in seq:
        if out and out[-1][0] == v:
            out[-1][1] += 1
        else:
            out.append([v, 1])
    return out


def self_test():
    rng, bad = np.random.default_rng(1), []
    for name in ("HG_TOWER", "HG_YARD"):
        room = Room(name)
        for g, want in room.want.items():
            for k, w in want.items():
                got = judge(np.clip(w * 0.35 + rng.normal(0, 1.5, w.shape), 0, 255), want)
                if got[0] != k:
                    bad.append((name, g, k, got))
        if room.groups:                                  # and a whole made-up screen, 3 up, scrolled to a known place
            im = room.canvas([3])
            x, y = (im.width - 384 * K) // 2 // K, 40 if name == "HG_YARD" else im.height // K - ROWS
            screen = im.crop((x * K, y * K, x * K + 384 * K, (y + ROWS) * K)).resize((1234, 720), Image.BILINEAR)
            ax, ay, fit, _score = room.align(screen)
            seen = {g: judge(room.patch(screen, g, (ax, ay)), w)[0] for g, w in room.want.items()}
            if set(seen.values()) != {"3"} or abs(ax - x) > 0.6 or abs(ay - y) > 0.6:
                bad.append((name, "screen", (x, y), (ax, ay), seen))
    # the clock: 60 frames 0.3 picture apart, one written very late, is no slip; a picture left out half way is one
    fs, t = [Path(f"made-{i:03d}.png") for i in range(60)], [i * 0.1 + (0.4 if i == 20 else 0) for i in range(60)]
    good, gone = [[str(int(i * 0.3 + (d if i >= 30 else 0)) % N) for i in range(60)] for d in (0, 1)]
    if skips(fs, good, 0.2, t) or len(skips(fs, gone, 0.2, t)) != 1:
        bad.append(("clock", skips(fs, good, 0.2, t), skips(fs, gone, 0.2, t)))
    print("self-test:", "PASS" if not bad else f"FAIL {bad}")
    return not bad


def series(folder, tag):
    fs = [(int(m.group(1)), f) for f in folder.rglob("*.png") if (m := re.fullmatch(rf"{tag}-(\d+)", f.stem))]
    return [f for _k, f in sorted(fs)]


def clock(fs):
    """When each frame was written, in seconds. The game's own clock runs on real time, so this is its time too."""
    return [f.stat().st_mtime for f in fs]


def skips(fs, names, scale, t=None):
    """Where the flags' clock slips: pictures counted against 15 a second, over each stretch of frames that can be read. A
    picture left out or held too long moves every later frame off the line; a file written late moves only itself."""
    t, bad, k = clock(fs) if t is None else t, [], 0
    while k < len(names):
        e = k
        while e < len(names) and names[e].isdigit():
            e += 1
        if e - k >= 16:
            n = [int(v) for v in names[k:e]]
            count = np.cumsum([0] + [(b - a) % N for a, b in zip(n, n[1:])])
            off = count - (np.array(t[k:e]) - t[k]) * scale * 15
            for i in range(8, len(off) - 7):
                slip = np.median(off[i:i + 8]) - np.median(off[i - 8:i])
                if abs(slip) > 0.75 and not (bad and bad[-1][0] > i - 8):
                    bad.append((i, f"{fs[k + i].stem}: {slip:+.1f}"))
        k = max(e, k + 1)
    return [b[1] for b in bad]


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


def main(folder, name):
    folder = Path(folder)
    if series(folder, "stock"):
        (folder / "stock.json").write_text(json.dumps(stock_flags(folder), indent=1), encoding="utf-8")
        return
    room = Room(name)
    still = Image.open(next(folder.rglob("room.png"))).convert("RGB")
    x, y, fit, score = room.align(still)
    print(f"{name}: screen {still.size}, its corner at canvas px {x:.2f}, {y:.2f} (whole screen {score:.3f}, flags' misfit {fit:.3f})")
    report = {"room": name, "screen": still.size, "corner": [x, y], "fit": fit}
    for tag in ("loop", "entry", "reload", "back", "after", "speed"):
        fs = series(folder, tag)
        if not fs:
            continue
        scale = 1.0 if tag == "speed" else 0.2           # pennant_bench.SLOW
        ims = [Image.open(f).convert("RGB") for f in fs]
        all_names, report[tag] = {}, {"frames": len(fs)}
        print(f"\n{tag}: {len(fs)} frames")
        for g, want in room.want.items():
            got = [judge(room.patch(im, g, (x, y)), want) for im in ims]
            names = all_names[g] = [v[0] for v in got]
            r = runs(names)
            steps = Counter((int(b[0]) - int(a[0])) % N for a, b in zip(r, r[1:]) if a[0].isdigit() and b[0].isdigit())
            t = clock(fs)
            row = report[tag][g] = {"seen": Counter(names), "runs": r, "steps": steps, "skips": skips(fs, names, scale),
                                    "worst_fit": max((v[1] for v in got if v[0] not in ("dim", "black")), default=0),
                                    "least_margin": min((v[2] - v[1] for v in got if v[0] not in ("dim", "black")), default=0)}
            text = f"   {g:10} pictures {len([k for k in Counter(names) if k.isdigit()])}  none {names.count('none')}  all {names.count('all')}" \
                   f"  dim {names.count('dim')}  black {names.count('black')}  slips {row['skips'] or 'none'}" \
                   f"  worst misfit {row['worst_fit']:.2f}  least margin {row['least_margin']:.3f}"
            if tag in ("loop", "reload", "after", "speed"):
                row["speed"] = sum(k * n for k, n in steps.items()) / (t[-1] - t[0]) / scale
                text += f"  {row['speed']:.2f} a second (rate 128 is 15)"
            print(text)
        read = [set(v) - {"dim", "black"} for v in zip(*all_names.values())]
        apart = [fs[i].stem for i, v in enumerate(read) if len(v) > 1]
        report[tag]["not_together"] = apart
        print("   " + " ".join(f"{k}x{n}" for k, n in runs(next(iter(all_names.values())))))
        if len(all_names) > 1:
            print(f"   groups showing different numbers in one frame: {len(apart)} {apart[:6]}")
    (folder / "pennant.json").write_text(json.dumps(report, indent=1), encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("folder", nargs="?")
    ap.add_argument("--room", default="HG_TOWER")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        sys.exit(0 if self_test() else 1)
    main(a.folder, a.room)

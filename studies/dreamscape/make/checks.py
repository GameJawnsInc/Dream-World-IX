"""What can be proved without the game, on the files that ship: python3 checks.py   (about a minute; every line says what it found)

    files     no more overlays than the engine can count, a clear ring round every picture, sizes
    cover     wherever the view can go, in either night, some layer covers every pixel of the window
    hole      the quilt below shows through the hole in the road and nowhere else
    edges     no layer that is nearer than the road ever shows where it was cut off
    whole     the parts laid over each other, all lights at rest, are the picture they were taken from
    occlusion for everybody who can stand anywhere: what is nearer than they are lies in front of them, the rest behind
    zones     whoever has walked up against the edge of the ground beside a thing to look at stands in its zone
"""
from __future__ import annotations

import json
import sys

import numpy as np
from PIL import Image

import cut
import finish as FI
import floor
import layout as L
import play
import spots

bad = []


def say(ok, text):
    print(("ok    " if ok else "WRONG ") + text, flush=True)
    if not ok:
        bad.append(text)


def files():
    rows = json.load(open(L.OUT / "stack.json"))
    names = [n for r in rows for n in sorted(set(r["images"]))]
    say(len(names) <= 256, f"files: {len(names)} overlays, 256 at most")
    big, open_, total = [], [], 0
    for r in rows:
        for n in set(r["images"]):
            a = np.asarray(Image.open(L.ART / n))
            total += a.nbytes
            if max(a.shape[:2]) > 4096:
                big.append(n)
            k = int(np.ceil(a.shape[1] / r["w"]))
            rim = np.ones(a.shape[:2], bool)
            rim[k:-k, k:-k] = False
            if (a[rim][:, :3].any() if r["add"] else a[rim][:, 3].any()):
                open_.append(n)
    say(not big, f"files: none wider or higher than 4096 {big}")
    say(not open_, f"files: every picture has its clear ring {open_[:6]}")
    size = sum((L.ART / n).stat().st_size for n in set(names))
    say(size < 40e6 and total < 300e6, f"files: {size / 1e6:.1f} MB packed, {total / 1e6:.0f} MB as textures")


def views(f):
    """Every window the view can show: the dreamer anywhere on the road, and the scenes' ways between the marks."""
    x, z, mid, _ = floor.region()
    iz, ix = np.nonzero(mid)
    X, Z = x[ix], z[iz]
    c, r, _ = L.canvas(X, floor.height(X, Z) + L.AIM, Z)
    lt = [L.view_top_left(a, b) for a, b in zip(np.round(c / 12) * 12, np.round(r / 6) * 6)]
    way = [("last", spots.BESIDE["col"], spots.BESIDE["T"])] + [next(m for m in spots.MARKS if m[0] == n) for n in ("the_crest", "the_hats", "first_bed")]
    pts = []
    for _, col, T in way:
        px, pz = spots.ground(col, T)
        pts.append(f.view(px, float(L.height(px, pz)), pz))
    for a, b in zip(pts[:-1], pts[1:]):
        for t in np.linspace(0, 1, 40):
            lt.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    lt = np.unique(np.round(np.array(lt)), axis=0)
    # of every column only the highest and the lowest view: whatever lies between shows no more
    keep = []
    for k in np.unique(np.round(lt[:, 0] / 12)):
        q = lt[np.round(lt[:, 0] / 12) == k]
        keep += [tuple(q[q[:, 1].argmin()]), tuple(q[q[:, 1].argmax()])]
    return sorted(set(keep))


def windows():
    f = play.Field(1.0)
    v = views(f)
    print(f"      {len(v)} windows, left {min(a for a, _ in v):.0f}..{max(a for a, _ in v):.0f}, top {min(b for _, b in v):.0f}..{max(b for _, b in v):.0f}")
    worst, holes = [0.0, None], 0
    x0, x1 = (float(L.cw(L.HOLE["x"] + s * (L.HOLE["rx"] + 90))) for s in (-1, 1))
    names = [s["name"] for s in f.stack if s["name"].startswith("below")]
    out, seen = 0, 0
    for left, top in v:
        for night in (0, 1):
            a, b = (f.draw(left, top, 0, night, clear=c) for c in (0.0, 1.0))
            d = float(np.abs(a - b).max())
            if d > worst[0]:
                worst = [d, (left, top, night)]
        if left + L.WINDOW[0] > x0 - 220 and left < x1 + 220:
            a, b = (f.draw(left, top, 150, 0, skip=k) for k in ((), names))
            ys, xs = np.nonzero(np.abs(a - b).max(-1) > .02)
            seen += len(xs) > 0
            out += int(((xs + left < x0) | (xs + left > x1)).sum())
    say(worst[0] < .02, f"cover: at most {worst[0]:.3f} of what lies behind everything shows, at {worst[1]}")
    say(out == 0 and seen > 10, f"hole: the quilt below shows in {seen} windows, {out} pixels of it outside columns {x0:.0f}..{x1:.0f}")
    # the nearest layers: their upper and lower ends
    ends = []
    for s in f.stack:
        if s["z"] < 600 and not s["pics"][0].add:
            for left, top in v:
                for tick in range(0, 720, 24):
                    x, y = f.placed(s, left, top, tick)
                    w, h = s["pics"][0].w, s["pics"][0].h
                    if x < L.WINDOW[0] and x + w > 0 and y < L.WINDOW[1]:
                        if "lash" in s["name"] and y > 0:
                            ends.append((s["name"], left, top, y))
                        if ("rail" in s["name"] or s["name"] == "near_hat") and y + h < L.WINDOW[1]:
                            ends.append((s["name"], left, top, y + h))
    say(not ends, f"edges: the lashes begin above the window and the rails and the hat end below it {ends[:3]}")


def whole():
    """One game px at a time (the mean of its texels): the rims of the front pieces and the soft lights differ by a texel, as meant."""
    f = play.Field(L.S)
    want = np.load(L.OUT / "A_whole.npy", mmap_mode="r")
    near = [s["name"] for s in f.stack if s["z"] < 600]
    S, W, H = L.S, *L.WINDOW
    small = lambda a: a.reshape(H, S, W, S, -1).mean((1, 3))                              # noqa: E731
    D = np.zeros((L.H, L.W), np.float32)
    # what lit things spill round them is laid over the whole picture, it is no part of it
    d = np.load(L.OUT / "A_lights.npz")
    glow = FI.to(sum(d[f"glow{k}"].astype(np.float32) for k in range(3)), L.W, L.H)
    for left in [*range(0, L.W - W, W), L.W - W]:
        for top in (0, L.H - H):
            b = np.asarray(want[top * S:(top + H) * S, left * S:(left + W) * S]).astype(np.float32) / 255
            a = f.draw(left, top, 0, 0, skip=near, rest=True)
            on = small(b[..., 3:])[..., 0] > .999
            D[top:top + H, left:left + W] = np.abs(small(a) - np.minimum(1, small(b[..., :3]) + glow[top:top + H, left:left + W])).max(-1) * on
    save = (np.clip(D * 4, 0, 1) * 255).astype(np.uint8)
    Image.fromarray(save).save(L.OUT / "check_whole.png")
    m = D > 0
    say(np.mean(D[m]) < .02 and (D[m] > .10).mean() < 1e-2,
        f"whole: a game px is {np.mean(D[m]):.4f} off on average, {(D[m] > .10).mean():.2%} of them more than 0.10, the farthest {D.max():.2f} at row, column {np.unravel_index(D.argmax(), D.shape)}")
    cut_ = [round(L.W * k / 6) for k in range(1, 6)]
    seam = np.concatenate([D[:, c - 1:c + 9][m[:, c - 1:c + 9]] for c in cut_]).mean()
    side = np.concatenate([D[:, c + d:c + d + 10][m[:, c + d:c + d + 10]] for c in cut_ for d in (-24, 22)]).mean()
    say(seam < side * 1.6 + .002, f"whole: where two pictures of the road meet it is {seam:.4f} off, beside that {side:.4f}")


def fronts():
    """The depth of the nearest front piece at every place of the picture, two texels a game px (9999 = none there)."""
    zmin = np.full((L.H * 2, L.W * 2), 9999.0, np.float32)
    M = np.load(L.OUT / "pieces.npz")
    for k, p in enumerate(json.load(open(L.OUT / "pieces.json"))):
        m = M[f"p{k}"]
        full = np.zeros((L.H * 4 + 64, L.W * 4 + 64), bool)
        y, x = max(p["y"], 0), max(p["x"], 0)
        m = m[y - p["y"]:, x - p["x"]:]
        full[y:y + m.shape[0], x:x + m.shape[1]] = m > 127
        q = full[:L.H * 4, :L.W * 4][::2, ::2]
        zmin[q] = np.minimum(zmin[q], p["z"])
    return zmin


def occlusion(step=9):
    nm = cut.names()
    w = cut.where()[::2, ::2]                                    # two texels a game px
    ids = w[..., 3].astype(int)
    on = ids > 0
    dep = np.full(ids.shape, 9999.0, np.float32)
    P = w[on]
    dep[on] = L.canvas(P[:, 0], P[:, 1], P[:, 2])[2]
    up = np.zeros(ids.shape, np.float32)
    up[on] = P[:, 1] - L.height(P[:, 0], P[:, 2])
    flat = np.isin(ids, [k for k, v in nm.items() if v.startswith(cut.SKIP)])
    zmin = fronts()
    x, z, mid, _ = floor.region()
    iz, ix = np.nonzero(mid)
    k = (iz % step == 0) & (ix % step == 0)
    over = under = area = 0
    worst = (0, None)
    for X, Z in zip(x[ix[k]], z[iz[k]]):
        Y = float(floor.height(X, Z))
        for tall, wide in ((350, 180),):
            (c, r, d0), (_, r1, d1) = (tuple(float(v) for v in L.canvas(X, Y + h, Z)) for h in (0, tall))
            half = wide / 2 / L.PX
            a, b, t, u = int((c - half) * 2), int((c + half) * 2), int(r1 * 2), int(r * 2)
            s = np.s_[max(t, 0):u, max(a, 0):b]
            n = dep[s].shape[0]
            d = (d0 + (d1 - d0) * np.clip(((np.arange(max(t, 0), max(t, 0) + n) + .5) / 2 - r) / (r1 - r), 0, 1))[:, None]
            nearer = on[s] & ~flat[s] & (up[s] > cut.LOW) & (dep[s] < d - 14)
            front = zmin[s] < d
            wrong1, wrong2 = nearer & ~front, front & on[s] & (dep[s] > d + 14)
            over, under, area = over + wrong1.sum(), under + wrong2.sum(), area + d.size * dep[s].shape[1]
            e = (wrong1.sum() + wrong2.sum()) / max(1, dep[s].size)
            if e > worst[0]:
                worst = (e, (round(float(c)), round(float(Z))))
    say(over / area < 2e-3 and under / area < 4e-3, f"occlusion: {int(k.sum())} places to stand; {over / area:.3%} of a person is drawn over something nearer, {under / area:.3%} "
        f"hidden by something farther; the worst place {worst[0]:.1%} at column {worst[1][0]}, z {worst[1][1]}")


def zones():
    g = floor.region()
    rows = [(r[0], spots.strip(r, g, 90)) for r in spots.LOOK + [spots.LIE_DOWN]]
    left = [f"{n} leaves {max(w):.0f} units free" for n, w in rows if max(w) > 10]
    say(not left, f"zones: {len(rows)} of them, " + (", ".join(left) or "none leaves a strip") + " along the edge")


if __name__ == "__main__":
    for name in sys.argv[1:] or ("files", "windows", "whole", "occlusion", "zones"):
        globals()[name]()
    print("all as it should be" if not bad else f"{len(bad)} WRONG")
    sys.exit(bool(bad))

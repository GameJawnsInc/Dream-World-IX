"""The field as the game's window would show it, read from the files that ship and from nothing else.

    python3 play.py --at 560 --t 3 6 --night 0 --out ../out/play.png        windows, one under the other
    python3 play.py --tour                                                 every arrival, look-at and person, both nights

Which picture is on, where a layer stands and how bright it is come from the kit's own modules (tile_animation, layer_motion), the
view from its camera, so a mistake in the toml shows here as it would there. What is modelled and not measured is written in
engine.py. Ticks are the game's, 30 a second.
"""
from __future__ import annotations

import argparse
import json

import cv2
import numpy as np
from PIL import Image

import layout as L

from ff9mapkit import build                                      # noqa: E402  (layout puts the kit on the path)
from ff9mapkit.content import layer_motion as LM, tile_animation as TA

FIELD = L.ROOM / f"{L.KEY}.field.toml"
WIN = L.WINDOW


class Pic:
    """One overlay: its picture, premultiplied, already at the scale it is shown in."""

    def __init__(self, path, size, scale, add):
        a = np.asarray(Image.open(path).convert("RGBA"), np.float32) / 255
        self.add = add
        self.w, self.h = size
        rgb = a[..., :3] if add else a[..., :3] * a[..., 3:]
        a = rgb if add else np.dstack([rgb, a[..., 3]])
        w, h = max(1, round(self.w * scale)), max(1, round(self.h * scale))
        way = cv2.INTER_AREA if w < a.shape[1] else cv2.INTER_LINEAR
        self.a = cv2.resize(a, (w, h), interpolation=way)


class Film:
    def __init__(self, t, first):
        self.frames, self.rate, self.start, self.once, self.first = t.frames, t.rate, t.start, t.once, first

    def at(self, tick):
        return self.frames[(self.start + tick * self.rate // 256) % len(self.frames)]


class Field:
    """``night``: 0 all awake, 1 all asleep. ``draw(left, top, tick)`` -> float32 RGB of the window."""

    def __init__(self, scale=3.0, path=FIELD):
        self.project = build.FieldProject.load(path)
        raw = self.raw = self.project.raw
        self.cam = build.resolve_camera(self.project)
        self.scale = scale
        room = self.project.base_dir if hasattr(self.project, "base_dir") else path.parent
        self.stack = []                                          # (z, order, picture or [pictures], motion, film, name)
        motions = {m.where: m for m in LM.resolve_rows(raw)}
        n = 0
        for i, r in enumerate(raw["layers"]):
            add = str(r.get("shader", "")).endswith("Abr_1")
            self.stack.append(dict(z=r["z"], i=n, pics=[Pic(room / r["image"], r["size"], scale, add)], film=None, at=tuple(r["position"]),
                                   motion=motions.get(LM.layer_name(r, i)), name=r["image"].split("/")[-1]))
            n += 1
        for t in TA.resolve(raw):
            add = str(t.shader or "").endswith("Abr_1")
            self.stack.append(dict(z=t.z, i=n, pics=[Pic(room / p, t.size, scale, add) for p in t.art], film=Film(t, n), at=t.position,
                                   motion=motions.get(f"[[tile_animation]] {t.name!r}"), name=t.name))
            n += len(t.art)
        self.count = n
        self.stack.sort(key=lambda s: (-s["z"], s["i"]))
        m = raw["mechanism"][0]
        self.sleeping = set(m["show"])
        self.shutter = m["anim"][0]["name"]
        lo = self.cam.viewport
        self.middle = ((lo[0] + lo[1]) / 2 - WIN[0] / 2, (lo[2] + lo[3]) / 2 - WIN[1] / 2)

    def view(self, x, y, z):
        """The window's (left, top) for a leader whose feet are at a world point."""
        ax, ay, _ = L.canvas(x, y + L.AIM, z)
        return L.view_top_left(float(ax), float(ay))

    def placed(self, s, left, top, tick):
        """The layer's top left corner in the window, px."""
        m = s["motion"]
        x, y = s["at"]
        if m is not None:
            x, y = LM.place_at(m, tick)
            dx, dy = LM.shift_at(m, (left - self.middle[0], top - self.middle[1]))
            x, y = x + dx, y + dy
        return x - left, y - top

    def draw(self, left, top, tick=0, night=0, people=(), shut=None, skip=()):
        """``people``: (z, picture premultiplied RGBA at ``scale``, x, y of its top left corner on the canvas).
        ``shut``: which picture of the eye's last film shows (0 none .. 3); by default what the night says."""
        S = self.scale
        W, H = round(WIN[0] * S), round(WIN[1] * S)
        out = np.zeros((H, W, 3), np.float32)
        todo = [(s["z"], s["i"], s) for s in self.stack] + [(p[0], 1e6 + k, p) for k, p in enumerate(people)]
        for z, i, s in sorted(todo, key=lambda q: (-q[0], q[1])):
            if not isinstance(s, dict):
                self.lay(out, s[1], (s[2] - left) * S, (s[3] - top) * S, False, None)
                continue
            if s["name"] in skip or (s["name"] in self.sleeping and not night):
                continue
            f = s["film"]
            if f is None:
                p = s["pics"][0]
            elif s["name"] == self.shutter:
                p = s["pics"][f.frames[(3 if night else 0) if shut is None else shut]]
            else:
                p = s["pics"][f.at(tick)]
            x, y = self.placed(s, left, top, tick)
            if x > WIN[0] or y > WIN[1] or x + p.w < 0 or y + p.h < 0:
                continue
            m = s["motion"]
            k = np.array(LM.tint_at(m.tint, tick), np.float32) / 128 if m is not None and m.tint else None
            self.lay(out, p.a, x * S, y * S, p.add, k)
        return out

    @staticmethod
    def lay(out, a, x, y, add, k):
        H, W = out.shape[:2]
        h, w = a.shape[:2]
        x0, y0 = int(np.floor(x)), int(np.floor(y))
        fx, fy = x - x0, y - y0
        c0, c1, r0, r1 = max(0, x0), min(W, x0 + w + 1), max(0, y0), min(H, y0 + h + 1)
        if c1 <= c0 or r1 <= r0:
            return
        if fx < 1e-3 and fy < 1e-3:
            c1, r1 = min(c1, x0 + w), min(r1, y0 + h)
            if c1 <= c0 or r1 <= r0:
                return
            q = a[r0 - y0:r1 - y0, c0 - x0:c1 - x0]
        else:
            M = np.array([[1, 0, x0 + fx - c0], [0, 1, y0 + fy - r0]], np.float32)
            q = cv2.warpAffine(a, M, (c1 - c0, r1 - r0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        o = out[r0:r1, c0:c1]
        if add:
            o += q * k if k is not None else q
            np.minimum(o, 1, out=o)
        else:
            al = q[..., 3:]
            rgb = q[..., :3] * k if k is not None else q[..., :3]
            o *= 1 - al
            o += rgb
            np.minimum(o, 1, out=o)


# ---------------------------------------------------------------- somebody to stand there (a flat doll: size and place only)
def doll(tall, wide, scale, colour):
    """A plain upright figure, feet at the picture's bottom middle; ``tall`` and ``wide`` in game px."""
    k = 4
    w, h = int(wide * scale * k), int(tall * scale * k)
    im = np.zeros((h, w, 4), np.float32)
    yy, xx = np.mgrid[0:h, 0:w]
    u, v = (xx - w / 2 + .5) / (w / 2), yy / h
    body = (np.abs(u) < .42 + .40 * np.clip((v - .42) / .5, 0, 1)) & (v > .42) & (v < .95)
    head = (u / .55) ** 2 + ((v - .33) / .13) ** 2 < 1
    cap = (np.abs(u) < .75 * np.clip(v / .27, 0, 1) ** .8) & (v < .27)
    feet = (np.abs(np.abs(u) - .33) < .22) & (v > .93)
    c = np.array(colour, np.float32)
    for m, q in ((feet, c * .35), (body, c), (head, np.array([.93, .80, .66])), (cap, c * .75 + .12)):
        im[m, :3], im[m, 3] = q, 1
    im[..., :3] *= (.80 + .25 * (1 - v))[..., None] * im[..., 3:]
    return cv2.resize(im, (max(1, int(wide * scale)), max(1, int(tall * scale))), interpolation=cv2.INTER_AREA)


def stand(field, x, z, height_w=350, wide_w=230, colour=(.30, .36, .72)):
    """A person at a world point, for ``Field.draw``."""
    y = float(L.height(x, z))
    c, r, depth = (float(v) for v in L.canvas(x, y, z))
    _, r2, _ = (float(v) for v in L.canvas(x, y + height_w, z))
    tall = r - r2
    im = doll(tall, wide_w / L.PX, field.scale, colour)
    return depth, im, c - im.shape[1] / field.scale / 2, r - im.shape[0] / field.scale


COLOURS = {"vivi": (.30, .36, .72), "black_mage": (.55, .38, .20), "quina": (.90, .82, .80)}


def people(field, night, at=None):
    """The dreamer at (x, z), and whoever is there in that night."""
    import spots
    out = [] if at is None else [stand(field, *at)]
    for n, who, col, T, face, when, tall in spots.PEOPLE:
        if when is None or when == night:
            out.append(stand(field, *spots.ground(col, T), tall, 330 if who == "quina" else 230, COLOURS[who]))
    return out


def window(field, col, T=0.0, tick=0, night=0, folk=True, xz=None, **kw):
    x, z = xz if xz is not None else L.at(col, T)[[0, 2]]
    left, top = field.view(x, float(L.height(x, z)), z)
    return field.draw(left, top, tick, night, people(field, night, (x, z)) if folk else (), **kw), (left, top)


def eight(a):
    return a if a.dtype == np.uint8 else (np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)


def save(a, path):
    Image.fromarray(eight(a)).save(path)


def tour(field, out, cols=2):
    """One sheet a night: the window at every arrival, person and look-at."""
    import spots
    where = [("spawn", spots.SPAWN["col"], spots.SPAWN["T"])] + [(n, (a + b) / 2, (c + d) / 2) for n, a, b, c, d, _ in spots.LOOK]
    where += [("crest", 1602, 0), (spots.LIE_DOWN[0], sum(spots.LIE_DOWN[1:3]) / 2, sum(spots.LIE_DOWN[3:]) / 2)]
    where.sort(key=lambda w: w[1])
    for night in (0, 1):
        ims = []
        for k, (n, c, T) in enumerate(where):
            im, at = window(field, c, T, 97 * k + 40, night)
            im = np.ascontiguousarray(eight(im))
            cv2.putText(im, f"{n}  col {c:.0f}  window {at[0]:.0f},{at[1]:.0f}", (6, 16), cv2.FONT_HERSHEY_SIMPLEX, .45, (255, 255, 255), 1, cv2.LINE_AA)
            ims.append(im)
        while len(ims) % cols:
            ims.append(np.zeros_like(ims[0]))
        save(np.vstack([np.hstack(ims[k:k + cols]) for k in range(0, len(ims), cols)]), out / f"tour_{night}.png")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--at", type=float, nargs="*", default=[214])
    ap.add_argument("--T", type=float, default=0)
    ap.add_argument("--t", type=float, nargs="*", default=[0], help="seconds")
    ap.add_argument("--night", type=int, default=0)
    ap.add_argument("--scale", type=float, default=3)
    ap.add_argument("--nobody", action="store_true")
    ap.add_argument("--tour", action="store_true")
    ap.add_argument("--out", default=str(L.OUT / "play.png"))
    a = ap.parse_args()
    f = Field(a.scale)
    print(f"{f.count} overlays")
    if a.tour:
        tour(f, L.OUT)
    else:
        save(np.vstack([np.hstack([window(f, c, a.T, round(t * 30), a.night, not a.nobody)[0] for t in a.t]) for c in a.at]), a.out)

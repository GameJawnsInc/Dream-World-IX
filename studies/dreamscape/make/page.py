"""Everything the showcase page shows, taken from the field's own files: python3 page.py [field] [pictures] [film]

    field      out/page/field.json and sheet-*.webp: every layer with its place, depth, motion and film; the floor, the dolls, the texts
    pictures   out/page/*.webp: the road as one ribbon, the ring, the two nights, how it was made (needs clay.npz, see clay.py), the layers apart
    film       out/page/walk.mp4 and tune.mp3, from film.py and music.py

The page itself is ../page/index.html with ../page/field.js, the player; ``field`` copies both. Motion and timing are written out
tick by tick with the kit's own functions, so the player has no rule of its own that could differ (``pagetest.py`` compares them).
"""
from __future__ import annotations

import base64
import json
import shutil
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image

from scipy import ndimage

import checks
import floor
import layout as L
import play
import spots

from ff9mapkit import build                                      # noqa: E402
from ff9mapkit.content import layer_motion as LM, tile_animation as TA

DST = L.OUT / "page"
SRC = L.STUDY / "page"
SHEET, GUTTER = 4096, 4
#             the picture's name starts with ...: texels a game px in the sharp set; the small set (telephones) has less
DENSITY = [(("glow",), .75), (("light", "pulse"), 1.5), (("near", "stream"), 1.6), (("sky_dye",), 2.0), (("hills",), 2.2),
           (("sky_", "scissors", "sheep", "eye_"), 3.0), (("",), 4.0)]
SETS = dict(full=1.0, small=.6)


# the outline of each thing to look at, for whoever clicks on it: canvas px, at the place it was drawn; what lies behind the road also has
# its share of the view's way. ``foot``: where it stands on the ground, if one can be on more than one side of it.
SKY = .6015625
THINGS = dict(
    lamp=dict(poly=[(156, 178), (194, 178), (216, 210), (212, 244), (152, 244), (150, 210)]),
    under_bed=dict(poly=[(120, 304), (262, 304), (262, 327), (120, 327)]),
    sheep=dict(poly=[(770, 166), (786, 148), (826, 148), (842, 166), (842, 202), (826, 219), (786, 219), (770, 202)], par=SKY),
    hats=dict(poly=[(612, 246), (640, 208), (686, 196), (694, 230), (722, 242), (712, 256), (686, 262), (692, 298), (640, 298), (648, 258)]),
    near_hat=dict(poly=[(916, 330), (936, 306), (950, 310), (962, 328), (952, 352), (928, 352)], foot=(938, 348)),
    tape=dict(poly=[(1056, 262), (1090, 244), (1128, 244), (1174, 256), (1172, 270), (1128, 262), (1090, 262), (1058, 278)]),
    button=dict(poly=[(1142, 326), (1152, 312), (1172, 312), (1180, 326), (1172, 338), (1150, 338)], foot=(1161, 326)),
    needle=dict(poly=[(1120, 176), (1124, 166), (1138, 174), (1202, 284), (1186, 290)]),
    thimble=dict(poly=[(1242, 292), (1290, 292), (1282, 342), (1250, 342)], foot=(1266, 336)),
    hole=dict(poly=[(1350, 318), (1366, 306), (1410, 304), (1426, 316), (1408, 332), (1370, 334)], foot=(1386, 320)),
    hand=dict(poly=[(1580, 110), (1606, 92), (1684, 104), (1812, 4), (1848, 34), (1700, 140), (1664, 192), (1590, 198), (1578, 150)]),
    squares=dict(poly=[(1812, 268), (1880, 256), (1964, 256), (1966, 284), (1920, 300), (1812, 292)]),
    eye=dict(poly=[(1322, 196), (1400, 160), (1470, 140), (1560, 146), (1650, 196), (1560, 238), (1470, 248), (1400, 238)], par=SKY),
    post=dict(poly=[(2212, 194), (2256, 188), (2292, 236), (2262, 252), (2220, 248)]))
SLEEPER = [(2098, 236), (2150, 228), (2180, 224), (2236, 262), (2234, 300), (2168, 300), (2150, 262), (2098, 260)]


def under(col, row):
    """The spot of ground that is drawn at a place of the canvas."""
    x, z = np.meshgrid(np.arange(-8800, 8801, 20.0), np.arange(-2900, -640, 20.0))
    c, r, _ = L.canvas(x, floor.height(x, z), z)
    i = np.argmin((c - col) ** 2 + (r - row) ** 2)
    return [int(x.flat[i]), int(z.flat[i])]


def stands(every=16):
    """Good places to stand, one for each ``every`` columns: where the figure is seen whole, not close to an edge or to somebody, near the middle."""
    x, z, mid, _ = floor.region()
    wide = ndimage.distance_transform_edt(np.pad(mid, 1))[1:-1, 1:-1] * floor.G
    keep = [spots.ground(*p[2:4]) for p in spots.PEOPLE]
    zmin = checks.fronts()
    best = {}
    for j, i in zip(*np.nonzero(wide[::4, ::4] >= 60)):
        X, Z = float(x[i * 4]), float(z[j * 4])
        if min(np.hypot(X - a, Z - b) for a, b in keep) < 260:
            continue
        Y = float(floor.height(X, Z))
        (c, r, d), (_, r1, _) = (tuple(float(v) for v in L.canvas(X, Y + h, Z)) for h in (0, 350))
        half = 90 / L.PX
        hid = (zmin[max(0, int(r1 * 2)):int(r * 2), max(0, int((c - half) * 2)):int((c + half) * 2)] < d).mean()
        miss = hid * 12 + abs(Z - L.at(c, 0)[2]) / 500 + (wide[j * 4, i * 4] < 100) * .3
        k = int(c // every)
        if k not in best or miss < best[k][0]:
            best[k] = (miss, hid, round(c), round(X), round(Z))
    out = [best[k] for k in sorted(best)]
    print(f"{len(out)} places to be put down at, columns {out[0][2]}..{out[-1][2]}; the worst hidden {max(b[1] for b in out):.0%} at {max(out, key=lambda b: b[1])[2]}")
    return [[b[2], b[3], b[4]] for b in out if b[1] < .35]


def density(name):
    return next(d for keys, d in DENSITY if name.startswith(keys))


def shrink(a, k):
    """Smaller by ``k``, averaged with its alpha."""
    w, h = max(1, round(a.shape[1] * k)), max(1, round(a.shape[0] * k))
    p = a.astype(np.float32) / 255
    p[..., :3] *= p[..., 3:]
    p = cv2.resize(p, (w, h), interpolation=cv2.INTER_AREA)
    p[..., :3] = np.where(p[..., 3:] > 1e-4, p[..., :3] / np.maximum(p[..., 3:], 1e-4), 0)
    return (np.clip(p, 0, 1) * 255 + .5).astype(np.uint8)


class Pictures:
    """Every picture once, cut to what is in it: straight RGBA, how many texels a game px, where it sits in its layer (px)."""

    def __init__(self):
        self.rows, self.of = [], {}

    def add(self, key, a, dens, want, off=(0.0, 0.0), add=False):
        if key in self.of:
            return self.of[key]
        m = (a[..., :3].max(-1) if add else a[..., 3]) > 0
        if not m.any():
            self.of[key] = -1
            return -1
        r, c = np.nonzero(m.any(1))[0], np.nonzero(m.any(0))[0]
        y0, y1, x0, x1 = max(0, r[0] - 1), min(a.shape[0], r[-1] + 2), max(0, c[0] - 1), min(a.shape[1], c[-1] + 2)
        a = a[y0:y1, x0:x1].copy()
        if add:
            a[..., 3] = 255
        self.rows.append(dict(a=a, d=dens, want=want, box=(off[0] + x0 / dens[0], off[1] + y0 / dens[1], (x1 - x0) / dens[0], (y1 - y0) / dens[1])))
        self.of[key] = len(self.rows) - 1
        return self.of[key]


def pack(sizes):
    """Skyline: (w, h) of each picture -> (sheet, x, y) of each, and the height of every sheet."""
    order = sorted(range(len(sizes)), key=lambda i: (-sizes[i][1], -sizes[i][0]))
    sheets, at = [], [None] * len(sizes)
    for i in order:
        w, h = sizes[i][0] + 2 * GUTTER, sizes[i][1] + 2 * GUTTER
        assert w <= SHEET and h <= SHEET, sizes[i]
        for n in range(len(sheets) + 1):
            if n == len(sheets):
                sheets.append(np.zeros(SHEET, int))
            sky = sheets[n]
            top = np.lib.stride_tricks.sliding_window_view(sky, w).max(1)
            x = int(top.argmin())
            if top[x] + h <= SHEET:
                at[i] = (n, x + GUTTER, int(top[x]) + GUTTER)
                sky[x:x + w] = top[x] + h
                break
    return at, [int(s.max()) for s in sheets]


def sheets(pics, name, k):
    small = []
    for r in pics.rows:
        q = min(1.0, r["want"] * k / r["d"][0])
        small.append(r["a"] if q > .999 else shrink(r["a"], q))
    at, high = pack([(a.shape[1], a.shape[0]) for a in small])
    out = [np.zeros((h, SHEET, 4), np.uint8) for h in high]
    for a, (n, x, y) in zip(small, at):
        out[n][y:y + a.shape[0], x:x + a.shape[1]] = a
    files = []
    for n, a in enumerate(out):
        p = DST / f"sheet-{name}-{n}.webp"
        Image.fromarray(a).save(p, quality=88, alpha_quality=90, method=6)
        files.append([p.name, SHEET, a.shape[0], p.stat().st_size])
    return files, [[n, x, y, a.shape[1], a.shape[0]] for a, (n, x, y) in zip(small, at)]


def tables(m, tints):
    """A layer's tint and drift, tick by tick, as the kit's own functions give them."""
    out = {}
    if m is None:
        return out
    if m.parallax:
        out["par"] = [v / LM.UNIT for v in m.parallax]
    if m.tint:
        t = [list(LM.tint_at(m.tint, n)) for n in range(m.tint.period or 1)]
        key = json.dumps(t)
        out["tint"] = tints.setdefault(key, len(tints))
    if m.drift:
        x, y = m.position
        out["drift"] = [[int(q[0] - x), int(q[1] - y)] for q in (LM.place_at(m, n) for n in range(m.drift.period))]
        out["runs"] = int(m.drift.shape == "run")
    return out


def lines(t):
    return t.split("\n")


def field():
    project = build.FieldProject.load(play.FIELD)
    raw = project.raw
    room = play.FIELD.parent
    motions = {m.where: m for m in LM.resolve_rows(raw)}
    pics, tints, rows, n = Pictures(), {}, [], 0

    def picture(path, size, add):
        im = Image.open(room / path)
        a = np.asarray(im.convert("RGBA"))
        name = path.split("/")[-1][:-4]
        return pics.add(path, a, (im.width / size[0], im.height / size[1]), density(name), add=add)

    asleep = set(raw["mechanism"][0]["show"])
    shutter = raw["mechanism"][0]["anim"][0]["name"]
    for i, r in enumerate(raw["layers"]):
        add = str(r.get("shader", "")).endswith("Abr_1")
        name = r["image"].split("/")[-1]
        rows.append(dict(n=name[:-4], z=r["z"], i=n, at=list(r["position"]), size=list(r["size"]), pics=[picture(r["image"], r["size"], add)], add=int(add),
                         **({"asleep": 1} if name in asleep else {}), **tables(motions.get(LM.layer_name(r, i)), tints)))
        n += 1
    for t in TA.resolve(raw):
        add = str(t.shader or "").endswith("Abr_1")
        q = dict(n=t.name, z=t.z, i=n, at=list(t.position), size=list(t.size), pics=[picture(p, t.size, add) for p in t.art], add=int(add),
                 **tables(motions.get(f"[[tile_animation]] {t.name!r}"), tints))
        q["shutter" if t.name == shutter else "film"] = list(t.frames)
        if t.name != shutter:
            q["rate"], q["start"] = t.rate, t.start
        rows.append(q)
        n += len(t.art)
    rows.sort(key=lambda s: (-s["z"], s["i"]))

    # the dolls, cut to their feet, and the soft shadow under them
    dolls = {}
    for who in ("dreamer", "mage", "cook"):
        d = np.load(L.OUT / f"puppet_{who}.npz")
        s, foot = float(d["scale"]), d["foot"]
        dolls[who] = {}
        for k in d.files:
            if k not in ("foot", "scale"):
                dolls[who][k] = pics.add(f"{who} {k}", d[k], (s, s), 4.5, off=(-float(foot[0]), -float(foot[1])))
    yy, xx = np.mgrid[-32:32, -64:64].astype(np.float32) + .5
    sh = np.zeros((64, 128, 4), np.uint8)
    sh[..., 3] = np.clip(np.clip(1 - np.hypot(xx / 64, yy / 32), 0, 1) * 1.5, 0, 1) ** 1.2 * .42 * 255 + .5
    shadow = pics.add("shadow", sh, (64.0, 64.0), 64.0, off=(-1.0, -.5))

    for p in DST.glob("sheet-*.webp"):
        p.unlink()
    sets = {}
    for name, k in SETS.items():
        files, uv = sheets(pics, name, k)
        sets[name] = dict(files=files, uv=uv)
        print(f"{name}: {len(files)} sheets, {sum(f[3] for f in files) / 1e6:.2f} MB, {sum(f[1] * f[2] for f in files) * 4 / 1e6:.0f} MB as textures")

    # the camera, the floor's height, where one can stand
    (r0, r1, r2), t = L.CAM.Rf(), L.CAM.t
    cam = dict(m=[[*map(float, r), float(v)] for r, v in zip((r0, r1, r2), t)], proj=L.PROJ, depth=L.DEPTH_OFFSET, canvas=[L.W, L.H], window=list(L.WINDOW), aim=L.AIM)
    x = np.arange(-8960, 8961, 40)
    up = [round(float(v), 1) for v in L.UP(x) + L.bed_lift(x)]
    land = dict(x0=int(x[0]), step=40, up=up, pinch=[L.PINCH["x"], L.PINCH["z"], L.PINCH["up"], .30 * L.PINCH["reach"]], buttons=[[round(float(v), 1) for v in b] for b in floor.rings()])
    gx, gz, mid, _ = floor.region()
    k = 3
    m = mid[::k, ::k]
    ground = dict(x0=float(gx[0]), z0=float(gz[0]), step=float(gx[1] - gx[0]) * k, nx=m.shape[1], nz=m.shape[0],
                  bits=base64.b64encode(np.packbits(m.astype(np.uint8).ravel(), bitorder="little").tobytes()).decode())

    # who and what is there, and what is said: the logic file's own words
    say = {}
    for c in raw["cutscene"]:
        who = (c.get("trigger") or {}).get("npc") if isinstance(c.get("trigger"), dict) else None
        if who:
            say[who] = lines(next(s["say"] for s in c["steps"] if "say" in s))
    who = {row[0]: row for row in spots.PEOPLE}
    people = [dict(name=p["name"], doll=play.WHO[who[p["name"]][1]], x=p["pos"][0], z=p["pos"][1], face=p["face"], tall=who[p["name"]][6], night=who[p["name"]][5],
                   say=lines(p["dialogue"]), **({"later": say[p["name"]]} if p["name"] in say else {})) for p in raw["npc"]]
    thing = lambda q: {**q, **({"foot": under(*q["foot"])} if "foot" in q else {})}                 # noqa: E731
    looks = [dict(name=e["name"], zone=e["zone"], say=lines(e["message"]), face=spots.FACE.get(e["name"], 128), **thing(THINGS[e["name"]])) for e in raw["event"]]
    scenes = [c for c in raw["cutscene"]]
    hat = next(c for c in scenes if isinstance(c.get("trigger"), dict) and "zone" in c["trigger"])
    first, down, awake = (c for c in scenes if "trigger" not in c)
    ch = raw["choice"][0]
    spoken = lambda c: lines(next(s["say"] for s in c["steps"] if "say" in s))                      # noqa: E731
    way = [[s["camera"], s["frames"]] if "camera" in s else ["wait", s["wait"]] for s in down["steps"] if "camera" in s or "wait" in s]
    story = dict(spawn=[*raw["player"]["spawn"], raw["player"]["face"]], beside=[*raw["player"]["arrival"][0]["pos"], raw["player"]["arrival"][0]["face"]],
                 first=spoken(first), slept=spoken(down), woke=spoken(awake), way=way, marks={m["name"]: m["pos"] for m in raw["marker"]},
                 hat=dict(zone=hat["trigger"]["zone"], say=spoken(hat), stand=spots.ground(*spots.PEOPLE[0][2:4])),
                 bed=dict(zone=ch["zone"], poly=SLEEPER, say=lines(ch["prompt"]), options=[ch["options"][0]["text"], ch["options"][-1]["text"]]))

    data = dict(name=raw["field"]["title"], overlays=n, cam=cam, middle=list(play.Field(.25).middle), land=land, ground=ground, stands=stands(), tints=[json.loads(k) for k in tints],
                boxes=[[round(v, 3) for v in r["box"]] for r in pics.rows], sets=sets, dolls=dolls, shadow=shadow, people=people, looks=looks, story=story)
    out = json.dumps(data, separators=(",", ":"))[:-1] + ',"layers":[\n' + ",\n".join(json.dumps(r, separators=(",", ":")) for r in rows) + "\n]}\n"
    (DST / "field.json").write_text(out)
    print(f"field.json: {len(out) / 1e3:.0f} KB, {len(rows)} rows, {len(pics.rows)} pictures, {len(tints)} tints, ground {m.shape[1]} x {m.shape[0]}")
    for p in SRC.glob("*"):
        if p.is_file():
            shutil.copy(p, DST / p.name)


def ribbon(night, scale=2.5, cols=(0, L.W), people=(), tick=40):
    """The road and all that stands on it, without the skies: straight RGBA, ``scale`` texels a game px. Light that falls beside the
    road (the halo of a lit pin) keeps an alpha of its own, as a light would have on whatever lies behind the picture."""
    f = play.Field(scale)
    W, H = round((cols[1] - cols[0]) * scale), round(L.H * scale)
    rgb, al = np.zeros((H, W, 3), np.float32), np.zeros((H, W, 1), np.float32)
    todo = [(s["z"], s["i"], s) for s in f.stack] + [(p[0], 1e6 + k, p) for k, p in enumerate(q for w in people for q in play.stand(f, **w))]
    for z, i, s in sorted(todo, key=lambda q: (-q[0], q[1])):
        if isinstance(s, dict):
            m = s["motion"]
            if (m is not None and m.parallax) or (s["name"] in f.sleeping and not night) or s["name"] == f.shutter:
                continue
            p = s["pics"][s["film"].at(tick)] if s["film"] else s["pics"][0]
            a, (x, y), add = p.a, s["at"], p.add
            k = np.array(LM.tint_at(m.tint, tick), np.float32) / 128 if m is not None and m.tint else 1.0
        else:
            a, x, y, add, k = s[1], s[2], s[3], False, 1.0
        x, y = round((x - cols[0]) * scale), round(y * scale)
        c0, c1, r0, r1 = max(0, x), min(W, x + a.shape[1]), max(0, y), min(H, y + a.shape[0])
        if c1 <= c0 or r1 <= r0:
            continue
        q = a[r0 - y:r1 - y, c0 - x:c1 - x]
        o, t = rgb[r0:r1, c0:c1], al[r0:r1, c0:c1]
        if add:
            q = q * k
            o += q
            np.minimum(o, 1, out=o)
            np.maximum(t, o.max(-1, keepdims=True) * (t < 1), out=t)
        else:
            o *= 1 - q[..., 3:]
            o += q[..., :3] * k
            t *= 1 - q[..., 3:]
            t += q[..., 3:]
    out = np.dstack([np.where(al > 1e-3, rgb / np.maximum(al, 1e-3), 0), al])
    return (out.clip(0, 1) * 255 + .5).astype(np.uint8)


SLEEVE = dict(low=(1693.0, 115.0), end=(1826.0, 24.0), wide=(27.0, 33.0), pairs=81.5)      # its middle line on the canvas, px; four pairs of stripes


def longer_sleeve(rib, scale, rows=190):
    """The ribbon with ``rows`` more above it and the arm going on through them: its last four pairs of stripes again and again, each
    time a little wider, as the sleeve itself widens. Within every copy the lean of the stripes and the outline ease from what
    they are at its one end into what they are at the other, so the joins do not show."""
    up = np.zeros((round(rows * scale),) + rib.shape[1:], np.uint8)
    a = np.vstack([up, rib]).astype(np.float32) / 255
    a[..., :3] *= a[..., 3:]
    low, end = np.array(SLEEVE["low"]), np.array(SLEEVE["end"])
    way = end - low
    long = np.hypot(*way)
    way /= long
    far = SLEEVE["wide"][1] / ((SLEEVE["wide"][1] - SLEEVE["wide"][0]) / long)                 # from the point where a cone so wide would end
    tip = end - way * far

    def pick(u, v):
        x, y = u * way[0] - v * way[1] + tip[0], u * way[1] + v * way[0] + tip[1] + rows
        return cv2.remap(a, (x * scale - .5).astype(np.float32), (y * scale - .5).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)

    cut = far - 9.0                                                                          # inside its last black stripe
    step = np.log(cut / (cut - SLEEVE["pairs"]))
    foot = cut * np.exp(-step)
    # its outline at both ends, and how much further on the stripes stand at the lower one, line by line across it
    side = np.arange(-34, 34, .1, np.float32)
    edges = []
    for u in (foot, cut):
        q = pick(np.full((1, side.size), u, np.float32), side[None] * u / cut)[0, :, 3] > .5
        edges.append((side[q].min(), side[q].max()))
    t = np.linspace(0, 1, 41, dtype=np.float32)
    du = np.arange(-14, 14, .1, np.float32)
    lum = lambda u, v: pick(u, v)[..., :3].mean(-1)                                             # noqa: E731
    v0, v1 = (np.interp(t, [0, 1], e).astype(np.float32) for e in edges)
    k = foot / cut
    here = lum((cut + du[None]).repeat(t.size, 0).astype(np.float32), v1[:, None].repeat(du.size, 1))
    tries = np.arange(-24, 24.1, .25)
    there = np.stack([lum((foot + du[None] * k + d).repeat(t.size, 0).astype(np.float32), v0[:, None].repeat(du.size, 1) * k) for d in tries])
    miss = ((there - here) ** 2)[:, 3:-3].mean(-1)                                             # (try, line)
    lag = np.zeros(miss.shape[1])
    mid = len(lag) // 2
    near = np.abs(tries) < 11
    lag[mid] = tries[near][miss[near, mid].argmin()]
    for way_on in (range(mid + 1, len(lag)), range(mid - 1, -1, -1)):                          # from the middle outwards, a stripe followed and not swapped
        was = lag[mid]
        for i in way_on:
            near = np.abs(tries - was) < 2.1
            was = lag[i] = tries[near][miss[near, i].argmin()]
    lag = np.interp(t, t[3:-3], np.convolve(np.pad(lag, 4, mode="edge"), np.ones(9) / 9, "valid"))
    print("the stripes lean by", np.round(lag[::8], 1), "px; outline", np.round(edges, 1).tolist())

    x0, x1 = 1700, min(L.W, 2140)
    yy, xx = np.mgrid[0:round((rows + 60) * scale), round(x0 * scale):round(x1 * scale)].astype(np.float32)
    X, Y = (xx + .5) / scale - tip[0], (yy + .5) / scale - rows - tip[1]
    u, v = X * way[0] + Y * way[1], X * -way[1] + Y * way[0]                                   # along it and across, from the tip
    n = np.ceil(np.maximum(np.log(np.maximum(u, 1) / cut), 0) / step)
    g = np.exp(-n * step)
    w = (u * g - foot) / (cut - foot)                                                          # 0 at a copy's lower end, 1 at its upper
    V = v * cut / np.maximum(u, 1)                                                              # across it, as at the cut
    (l0, h0), (l1, h1) = edges
    q = (V - l1) / (h1 - l1)                                                                    # its place between the outlines of the upper end
    vv = ((l0 + q * (h0 - l0)) * (1 - w) + V * w) * (u * g / cut)
    uu = u * g + np.interp(q.clip(0, 1), t, lag).astype(np.float32) * (1 - w)
    new = pick(uu, vv)
    on = ((n > 0) & (np.abs(V) < 40))[..., None]
    part = a[0:yy.shape[0], round(x0 * scale):round(x1 * scale)]
    part[:] = np.where(on, new, part)
    al = a[..., 3:]
    return (np.dstack([np.where(al > 1e-3, a[..., :3] / np.maximum(al, 1e-3), 0), al]).clip(0, 1) * 255 + .5).astype(np.uint8)


def ring(rib, scale, R0=440.0, line=310.0, reach=20.0, above=0):
    """The road bent round until its two beds stand side by side, first bed to the right of twelve o'clock, on clockwise. Drawn so
    that every place keeps its shape (a log-polar map); ``line`` is the row that keeps its size, ``R0`` its radius in texels. ``above``:
    rows the ribbon has over the canvas; ``reach``: the highest row that is drawn."""
    k = L.W / (2 * np.pi)                                             # game px a radian on that line
    out, inn = R0 * np.exp((line - reach) / k), R0 * np.exp((line - L.H) / k)
    n = int(np.ceil(out)) + 2
    yy, xx = np.mgrid[-n:n, -n:n].astype(np.float32) + .5
    r = np.hypot(xx, yy)
    ang = np.mod(np.arctan2(xx, -yy), 2 * np.pi)                       # 0 at the top, clockwise
    col = ang * k
    row = line - k * np.log(np.maximum(r, 1) / R0)
    p = rib.astype(np.float32) / 255
    p[..., :3] *= p[..., 3:]
    p = np.concatenate([p[:, -8:], p, p[:, :8]], 1)                    # the seam: a texel on either side comes from the other end
    q = np.zeros((2 * n, 2 * n, 4), np.float32)
    level = [p]
    while level[-1].shape[0] > 200:
        level.append(cv2.resize(level[-1], None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA))
    per = scale * k / np.maximum(r, 1)                                 # source texels a drawn one: from the level that has about as many
    want = np.clip(np.log2(np.maximum(per, 1e-3)), 0, len(level) - 1)
    for i, a in enumerate(level):
        m = np.clip(1 - np.abs(want - i), 0, 1)
        if not (m > 0).any():
            continue
        s = scale / 2 ** i
        g = cv2.remap(a, (col * s + 8 / 2 ** i - .5).astype(np.float32), ((row + above) * s - .5).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        q += g * m[..., None]
    q[(r > out) | (r < inn - 1)] = 0
    al = q[..., 3:]
    return (np.dstack([np.where(al > 1e-3, q[..., :3] / np.maximum(al, 1e-3), 0), al]).clip(0, 1) * 255 + .5).astype(np.uint8), n


def wide(f, box, view, tick=0, night=0, shut=None, people=(), near=True):
    """Any part of the canvas (``box`` px), its layers standing as they do when the window's corner is at ``view``: float RGB."""
    S, (x0, y0, x1, y1), (left, top) = f.scale, box, view
    out = np.zeros((round((y1 - y0) * S), round((x1 - x0) * S), 3), np.float32)
    todo = [(s["z"], s["i"], s) for s in f.stack] + [(p[0], 1e6 + k, p) for k, p in enumerate(q for w in people for q in play.stand(f, **w))]
    for z, i, s in sorted(todo, key=lambda q: (-q[0], q[1])):
        if not isinstance(s, dict):
            f.lay(out, s[1], (s[2] - x0) * S, (s[3] - y0) * S, False, None)
            continue
        if (s["name"] in f.sleeping and not night) or (not near and s["name"].startswith("near")):
            continue
        p = s["pics"][0] if s["film"] is None else s["pics"][s["film"].frames[(3 if night else 0) if shut is None else shut] if s["name"] == f.shutter else s["film"].at(tick)]
        x, y = f.placed(s, left, top, tick)
        m = s["motion"]
        k = np.array(LM.tint_at(m.tint, tick), np.float32) / 128 if m is not None and m.tint else None
        f.lay(out, p.a, (x + left - x0) * S, (y + top - y0) * S, p.add, k)
    return out


MADE = dict(rows=(60, 388), cuts=(620, 812, 1072, 1237, 1520, 1860), view=(1470.0, 102.0))        # canvas columns where one stage of the work gives way to the next
GROUND = dict(floor=(38, 32, 120), clay=(18, 104, 114), raw=(58, 26, 74), cut=(26, 14, 58))


def stages():
    """One stretch of the road, made as it goes: the floor alone, the shapes, the render, its slices by depth, the finished field."""
    import cut
    import finish
    from scipy import ndimage
    S, (r0, r1), c = L.S, MADE["rows"], MADE["cuts"]
    H = (r1 - r0) * S
    over = lambda rgb, al, g: rgb * al + np.array(GROUND[g], np.float32) / 255 * (1 - al)                 # noqa: E731
    parts = []
    # 1 the floor: the walkmesh's own triangles
    V, F = [], []
    for ln in open(play.FIELD.parent / "walkmesh.obj"):
        q = ln.split()
        if q and q[0] == "v":
            V.append([float(q[1]), -float(q[2]), float(q[3])])
        elif q and q[0] == "f":
            F.append([int(v.split("/")[0]) - 1 for v in q[1:]])
    V = np.array(V)
    p = np.stack(L.canvas(V[:, 0], V[:, 1], V[:, 2])[:2], -1)
    a = np.full((H, (c[1] - c[0]) * S, 3), GROUND["floor"], np.uint8)
    q = np.round((p - (c[0], r0)) * S * 16).astype(np.int32)
    for t in F:
        cv2.fillPoly(a, [q[t]], (66, 62, 178), cv2.LINE_AA, 4)
    for t in F:
        cv2.polylines(a, [q[t]], True, (250, 240, 218), 3, cv2.LINE_AA, 4)
    parts.append(a.astype(np.float32) / 255)
    # 2 the shapes, all in one pale stuff (clay.py)
    d = np.load(L.OUT / "clay.npz")
    x0, y0 = d["box"][:2]
    q = d["a"][(r0 - y0) * S:(r0 - y0) * S + H, (c[1] - x0) * S:(c[2] - x0) * S].astype(np.float32)
    al = q[..., 3:].clip(0, 1)
    parts.append(over(np.clip(q[..., :3] / np.maximum(al, 1e-3) * 1.15, 0, 1) ** (1 / 2.2), al, "clay"))
    # 3 the render as it left Blender
    b0, b1 = r0 * S * 15 / 14, r1 * S * 15 / 14
    raw = [np.asarray(np.load(L.OUT / f"F_{n}.npy", mmap_mode="r")[int(b0):int(np.ceil(b1)), c[2] * S:c[3] * S]).astype(np.float32) for n in ("key", "sky")]
    key, sky = (finish.tame(v, H) for v in raw)
    parts.append(over(finish.base(key, sky), key[..., 3:].clip(0, 1), "raw"))
    # 4 its slices by depth: a colour a slice, strong where a piece was cut out to stand in front of people
    w = np.load(L.OUT / "F_w_pos.npy", mmap_mode="r")
    rows = ((np.arange(r0 * S, r1 * S) + .5) * w.shape[0] / (L.H * S)).astype(int)
    w = np.asarray(w[rows])[:, c[3] * S:c[4] * S]
    on = w[..., 3] > 0
    dep = np.zeros(on.shape, np.float32)
    dep[on] = L.canvas(w[on][:, 0], w[on][:, 1], w[on][:, 2])[2]
    n = np.floor(dep / cut.BIN)
    hue = (n * .137) % 1.0
    col = cv2.cvtColor(np.dstack([hue * 360, np.full_like(hue, .62), np.full_like(hue, 1.0)]).astype(np.float32), cv2.COLOR_HSV2RGB)
    fr = np.zeros(on.shape, np.float32)
    for r in play.build.FieldProject.load(play.FIELD).raw["layers"]:
        if "/front_" in r["image"]:
            im = np.asarray(Image.open(play.FIELD.parent / r["image"]).convert("RGBA"))[..., 3].astype(np.float32) / 255
            x, y = (r["position"][0] - c[3]) * S, (r["position"][1] - r0) * S
            a0, a1, b0, b1 = max(0, y), min(fr.shape[0], y + im.shape[0]), max(0, x), min(fr.shape[1], x + im.shape[1])
            if a1 > a0 and b1 > b0:
                np.maximum(fr[a0:a1, b0:b1], im[a0 - y:a1 - y, b0 - x:b1 - x], out=fr[a0:a1, b0:b1])
    art = np.load(L.OUT / "A_whole.npy", mmap_mode="r")[r0 * S:r1 * S, c[3] * S:c[4] * S].astype(np.float32) / 255
    v = art[..., :3] @ np.array([.3, .59, .11], np.float32)
    lit = np.clip(.28 + 1.05 * v, 0, 1)[..., None]
    k = np.clip(fr, 0, 1)[..., None]
    grey = np.array([.46, .40, .74], np.float32)
    line = ((n != ndimage.grey_erosion(n, 5)) & on)[..., None]                                         # where one slice ends
    parts.append(over(np.where(line, .95, 1) * lit * (col * k + grey * (1 - k)) * (1 - .45 * line * (1 - k)), art[..., 3:], "cut"))
    # 5 the field
    f = play.Field(float(S))
    parts.append(wide(f, (c[4], r0, c[5], r1), MADE["view"], tick=640, near=False))
    out = np.hstack(parts)
    return (out.clip(0, 1) * 255 + .5).astype(np.uint8), [round((x - c[0]) / (c[-1] - c[0]) * 100, 3) for x in c[1:-1]]


NIGHTS = dict(eye=((1880, 60), (1755, 150, 2055, 340)), hats=((690, -120), (540, 190, 840, 380)), thimble=((1240, -120), (1125, 195, 1425, 385)))    # where one stands, what is shown
RING = (583, 801, 2331, 2380)                                                                      # what is kept of it, texels; its middle is at 1700, 1700
APART = dict(col=905, T=120, tick=211, face=52, size=(2800, 1576))


def save(name, a, width=None, q=86):
    im = Image.fromarray(a) if isinstance(a, np.ndarray) else a
    if width and width != im.width:
        im = Image.fromarray(shrink(np.asarray(im.convert("RGBA")), width / im.width)) if im.mode == "RGBA" else im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    im.save(DST / name, quality=q, method=6)
    print(f"{name}: {im.width} x {im.height}, {(DST / name).stat().st_size / 1e3:.0f} KB")


def pictures():
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(3) as ex:
        for r in [ex.submit(f) for f in (_roads, _nights, _made)]:
            r.result()
    apart()


def _roads():
    rib = [ribbon(n) for n in (0, 1)]
    save("ribbon.webp", rib[0], 2880)
    save("ribbon-asleep.webp", rib[1], 2880)
    a, n = ring(longer_sleeve(rib[0], 2.5), 2.5, above=190, reach=-185)
    x0, y0, x1, y1 = RING
    save("ring.webp", a[y0:y1, x0:x1])


def _nights():
    f = play.Field(3.2)
    for name, ((col, T), box) in NIGHTS.items():
        x, z = spots.ground(col, T)
        v = f.view(x, float(L.height(x, z)), z)
        for n in (0, 1):
            who = [dict(x=spots.ground(c, t)[0], z=spots.ground(c, t)[1], who=play.WHO[w], face=a) for _, w, c, t, a, when, _ in spots.PEOPLE if when in (None, n)]
            save(f"{name}-{('awake', 'asleep')[n]}.webp", play.eight(wide(f, box, v, 300, n, people=who, near=False)))
    # the picture that stands there until the player has loaded, and the button moon out of the sky
    x, z = spots.ground(spots.SPAWN["col"], spots.SPAWN["T"])
    v = f.view(x, float(L.height(x, z)), z)
    save("stage.webp", play.eight(f.draw(*v, 0, 0, play.people(f, 0, (x, z), spots.SPAWN["face"]))), q=80)
    sky = Image.open(play.FIELD.parent / "art" / "sky_cloth.png").convert("RGBA")
    k = sky.width / 1212
    c, r = 260.0 * k, 124.0 * k
    a = np.asarray(sky).astype(np.float32)
    lit = a[..., :3].max(-1) > 70
    yy, xx = np.mgrid[:a.shape[0], :a.shape[1]]
    near = lit & (np.hypot(xx - c, yy - r) < 40 * k)
    c, r, R = xx[near].mean(), yy[near].mean(), np.sqrt(near.sum() / np.pi)
    n = int(R + 3)
    a = a[int(r) - n:int(r) + n, int(c) - n:int(c) + n].copy()
    yy, xx = np.mgrid[:a.shape[0], :a.shape[1]] + .5
    a[..., 3] = 255 * np.clip(R - 1.2 - np.hypot(xx - n - (c - int(c)), yy - n - (r - int(r))), 0, 1)
    save("button.webp", a.astype(np.uint8), q=92)


def _made():
    a, cuts = stages()
    save("made.webp", a, 2976)
    print("its joins at", cuts, "percent")


def apart():
    """The layers of one window, each at its own distance: drawn by the page's own player over black and over white, which gives
    what is see-through."""
    import pagetest
    x, z = spots.ground(APART["col"], APART["T"])
    f = play.Field(.25)
    left, top = f.view(x, float(L.height(x, z)), z)
    job = dict(tick=APART["tick"], left=left, top=top, asleep=False, shut=0, apart=1, small=.5, size=APART["size"], people=pagetest.folk(0) + [dict(doll="dreamer", x=x, z=z, face=APART["face"])])
    b, w = (np.asarray(im.convert("RGB")).astype(np.float32) / 255 for im in pagetest.stills([dict(job, ground=[0, 0, 0]), dict(job, ground=[1, 1, 1])]))
    al = np.clip(1 - (w - b).min(-1, keepdims=True), 0, 1)
    al = np.maximum(al, b.max(-1, keepdims=True))
    a = np.dstack([np.where(al > 1e-3, b / np.maximum(al, 1e-3), 0), al]).clip(0, 1)
    on = al[..., 0] > .02
    r, c = np.nonzero(on.any(1))[0], np.nonzero(on.any(0))[0]
    save("apart.webp", (a[r[0]:r[-1] + 1, c[0]:c[-1] + 1] * 255 + .5).astype(np.uint8))


def film():
    DST.mkdir(parents=True, exist_ok=True)
    shutil.copy(L.OUT / "counterpane.mp4", DST / "walk.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "33", "-i", str(L.OUT / "counterpane.mp4"), "-frames:v", "1", str(L.OUT / "poster.png")], check=True)
    save("poster.webp", Image.open(L.OUT / "poster.png").convert("RGB"), q=84)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(L.OUT / "music.wav"), "-c:a", "libmp3lame", "-b:a", "160k", "-map_metadata", "-1", str(DST / "tune.mp3")], check=True)
    print({p.name: f"{p.stat().st_size / 1e6:.1f} MB" for p in (DST / "walk.mp4", DST / "tune.mp3")})


if __name__ == "__main__":
    DST.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[1:] or ("field", "pictures", "film"):
        globals()[name]()

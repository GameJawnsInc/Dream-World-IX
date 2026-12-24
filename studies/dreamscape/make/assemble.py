"""Everything the renders made -> the PNGs the game loads and out/stack.json, one row a layer or film: where, how deep, how it moves.

    python3 assemble.py           (finish.py, cut.py, near.py and the four films first)

Three things every picture needs, done here and nowhere else (``put``): it covers whole canvas px, because the engine places it by
whole ones; a ring one px wide round it is clear, because the engine's textures repeat and would draw the far edge there; and the
colour goes on a little outside its edge, or the edge would mix with black.
"""
from __future__ import annotations

import json
import math
import shutil
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image
from scipy import ndimage

import colour as K
import finish as FI
import iris
import layout as L
import near as NE
import skylayers
import skyplan as SP

TMP = L.OUT / "art"
ROWS, JOBS = [], []
CLOTH, IRIS, HILLS = L.FOLLOW["cloth"], L.FOLLOW["iris"], L.FOLLOW["hills"]
# ticks a round; a field may have eight different ones
DYE_T, IRIS_T, HAT_T = 240, 120, 360
#          how deep each kind of layer lies (a smaller number is nearer; the people stand at 1,075 to 1,430)
Z = dict(ball=4000, iris=3999, pupil=3996, cloth=3990, dye=3989, lids=3985, sleep=3984, scissors=3980, sheep=3978, hills=3920, windows=3919, below=3915,
         stream=3910, plate=3905, breath=3898, under=3897, under_shut=3896, light=3895, pulse=3892, glow=3889, near=480)


def f32(a):
    a = np.asarray(a)
    return a.astype(np.float32) / 255 if a.dtype == np.uint8 else a.astype(np.float32)


def write(job):
    path, a = job
    Image.fromarray(a, "RGBA").save(path, optimize=True)
    return path, a.nbytes


def bleed(a, n=7):
    """The colour goes on ``n`` texels past the edge; beyond that there is none (it packs better)."""
    on = a[..., 3] > .5
    if not on.any() or on.all():
        return a
    d, i = ndimage.distance_transform_edt(~on, return_indices=True)
    far = a[..., :3][i[0], i[1]]
    soft = a[..., 3] > .02
    rgb = np.where(((d > 0) & (d <= n) & ~soft)[..., None], far, a[..., :3])
    rgb[(d > n) & ~soft] = 0
    return np.concatenate([rgb, a[..., 3:4]], -1)


def frame(a, x, y, s, box=None, thr=.012):
    """Crop to what is there, on whole canvas px, with the clear ring. ``x, y``: canvas px of the first texel (whole ones);
    ``s`` texels a px. -> (picture RGBA float, x, y, w, h)"""
    whole = 1
    while abs(whole * s - round(whole * s)) > 1e-6:              # 2.5 texels a px: two px at a time
        whole += 1
    if box is None:
        m = a[..., 3] > thr if a.shape[-1] == 4 else a.max(-1) > thr
        ys, xs = np.nonzero(m.any(1))[0], np.nonzero(m.any(0))[0]
        box = (xs[0], ys[0], xs[-1] + 1, ys[-1] + 1)
    x0, y0 = math.floor(box[0] / s) - 1, math.floor(box[1] / s) - 1
    x1, y1 = math.ceil(box[2] / s) + 1, math.ceil(box[3] / s) + 1
    x1, y1 = x0 + -(-(x1 - x0) // whole) * whole, y0 + -(-(y1 - y0) // whole) * whole
    w, h = round((x1 - x0) * s), round((y1 - y0) * s)
    out = np.zeros((h, w, 4), np.float32)
    ox, oy = round(x0 * s), round(y0 * s)
    a0, b0, a1, b1 = max(ox, 0), max(oy, 0), min(ox + w, a.shape[1]), min(oy + h, a.shape[0])
    q = a[b0:b1, a0:a1]
    out[b0 - oy:b1 - oy, a0 - ox:a1 - ox, :3] = q[..., :3]
    out[b0 - oy:b1 - oy, a0 - ox:a1 - ox, 3] = q[..., 3] if a.shape[-1] == 4 else 1
    k = math.ceil(s)
    ring = np.zeros((h, w), bool)
    ring[k:h - k, k:w - k] = True
    out[..., 3] *= ring
    if a.shape[-1] == 3:
        out[~ring] = 0
    return out, int(x + x0), int(y + y0), int(x1 - x0), int(y1 - y0)


def keep(name, a, light=False):
    """Queue one picture for writing."""
    if not light:
        a = bleed(a)
    JOBS.append((str(TMP / f"{name}.png"), (a.clip(0, 1) * 255 + .5).astype(np.uint8)))
    return f"{name}.png"


def put(name, a, x, y, s, z, add=False, what="", **kw):
    """One still layer. ``a``: straight alpha, or RGB that is added."""
    im, X, Y, w, h = frame(f32(a), x, y, s)
    ROWS.append(dict(kind="layer", name=name, images=[keep(name, im, add)], x=X, y=Y, w=w, h=h, z=int(z), add=add, what=what, **kw))
    return ROWS[-1]


def film(name, pics, x, y, s, z, order, rate=128, what="", **kw):
    """One moving picture. ``order``: which picture each step shows; None is nothing (a small clear picture)."""
    m = np.max([p[..., 3].max(-1) for p in map(np.asarray, pics)], 0), np.max([p[..., 3].max(0) for p in map(np.asarray, pics)], 0)
    t = 3 if np.asarray(pics[0]).dtype == np.uint8 else .012
    ys, xs = np.nonzero(m[0] > t)[0], np.nonzero(m[1] > t)[0]
    box = (xs[0], ys[0], xs[-1] + 1, ys[-1] + 1)
    names = []
    for k, p in enumerate(pics):
        im, X, Y, w, h = frame(f32(p), x, y, s, box)
        names.append(keep(f"{name}_{k:02d}", im))
    if None in order:
        blank = f"{name}_none.png"
        JOBS.append((str(TMP / blank), np.zeros((h, w, 4), np.uint8)))
    ROWS.append(dict(kind="film", name=name, images=[blank if k is None else names[k] for k in order], x=X, y=Y, w=w, h=h, z=int(z),
                     rate=rate, add=False, what=what, **kw))
    return ROWS[-1]


def wave(period, k):
    """Three pictures whose brightness goes up and down a third of a turn apart: k = 0, 1, 2."""
    return dict(swing=127, period=period, phase=[0, .6667, .3333][k])


# ---------------------------------------------------------------- the sky
def sky(whole):
    s = 2.5
    bk, ba = iris.back(s)
    put("sky_ball", np.dstack([bk, ba]), *iris.BOX[:2], s, Z["ball"], parallax=IRIS, what="the ball of the eye, behind the cut in the cloth")
    x0, y0 = iris.iris_box()[:2]
    for k, f in enumerate(iris.flow(4.0)):
        put(f"sky_iris_{k}", f, x0, y0, 4.0, Z["iris"] - k, add=True, parallax=IRIS, tint=wave(IRIS_T, k), what="the iris runs outward: a third of its light")
    r = whole[96 * 4:330 * 4, 58 * 4:338 * 4].astype(np.float32) / 255
    room = r[..., :3] * r[..., 3:] + np.array(K.oklch(.20, .08, 300), np.float32) * (1 - r[..., 3:])
    pr, pa = iris.pupil(4.0, room)
    put("sky_pupil", np.dstack([pr, pa]), x0, y0, 4.0, Z["pupil"], parallax=IRIS, what="the pupil, and in it the bed you came from")
    still, al, dyes = skylayers.cloth()
    x0, y0, x1, y1 = SP.BOX
    s = still.shape[1] / (x1 - x0)
    put("sky_cloth", np.dstack([still, al]), x0, y0, s, Z["cloth"], parallax=CLOTH, what="the sky: what is sewn on it, and the cut")
    w, h = int((x1 - x0) * 2.5), int((y1 - y0) * 2.5)
    for k in range(3):
        put(f"sky_dye_{k}", FI.to(dyes[k], w, h), x0, y0, 2.5, Z["dye"] - k, add=True, parallax=CLOTH, tint=wave(DYE_T, k), what="the sky's dyes run: a third of their light")


def get(name):
    d = np.load(L.OUT / f"film_{name}.npz")
    return d["frames"], [int(v) for v in d["box"]], float(d["scale"])


def films():
    none = [None]
    p, b, s = get("lids")
    slow = [0, 0, 1, 1, 2, 2, 2, 2, 1, 1, 0, 0]
    quick = [0, 1, 2, 2, 1, 0]
    film("eye_blink", list(p), b[0], b[1], s, Z["lids"], none * 92 + slow + none * 70 + quick + none * 5 + quick + none * 49, parallax=CLOTH,
         what="the eye in the sky blinks")
    film("eye_sleep", list(p), b[0], b[1], s, Z["sleep"], [None, 0, 1, 2], parallax=CLOTH, once=True, what="and shuts, when somebody lies down")
    p, b, s = get("scissors")
    snip = [1, 2, 3, 4, 5, 6, 6, 7, 0]
    film("scissors", list(p), b[0], b[1], s, Z["scissors"], [0] * 58 + snip + [0] * 3 + snip + [0] * 40 + snip, parallax=CLOTH, what="the scissors are still cutting")
    # the sheep go a long way and are small: every stretch of the way is a film of its own with a small picture, all in step
    p, b, s = get("sheep")
    n, part, wait = len(p), 6, 92
    for j, a in enumerate(range(0, n, part)):
        some = range(a, min(a + part, n))
        film(f"sheep_{j}", [p[k] for k in some], b[0], b[1], s, Z["sheep"], [(k - a) if k in some else None for k in range(n + wait)], parallax=CLOTH,
             what="a sheep goes over the moon")
    p, b, s = get("stream")
    film("stream", list(p), b[0], b[1], s, Z["stream"], list(range(len(p))), parallax=IRIS, what="the road's patches go round into the eye")


def hills():
    import hills as H
    a = np.load(L.OUT / "hills_t.npy").astype(np.float32)
    al = a[..., 3:4].clip(0, 1)
    rgb = K.to_srgb((a[..., :3] / np.maximum(al, 1e-3)).clip(0, 1))
    s = a.shape[1] / (H.BOX[2] - H.BOX[0])
    put("hills", np.concatenate([rgb, al], -1), H.BOX[0], H.BOX[1], s, Z["hills"], parallax=HILLS, what="folds of the bedclothes, far off")
    lit = (rgb[..., 0] > .70) & (rgb[..., 1] > .56) & (rgb[..., 0] - rgb[..., 2] > .24) & (al[..., 0] > .9)
    lab, n = ndimage.label(lit)                                   # the houses' windows are the only round, evenly yellow things there
    size = ndimage.sum(lit, lab, range(1, n + 1))
    ok = [i + 1 for i, b in enumerate(ndimage.find_objects(lab)) if size[i] > 40 and size[i] > .68 * (b[0].stop - b[0].start) * (b[1].stop - b[1].start)]
    m = ndimage.gaussian_filter(ndimage.binary_dilation(np.isin(lab, ok), iterations=2).astype(np.float32), .6)
    dark = np.broadcast_to(np.array(K.oklch(.27, .055, 292), np.float32), rgb.shape)
    put("asleep_windows", np.dstack([dark, m]), H.BOX[0], H.BOX[1], s, Z["windows"], night=True, parallax=HILLS, what="in the night when all is asleep")
    print("  windows:", len(ok))


def below():
    """Down in the hole there is another quilt, and somebody walks on it (below.py)."""
    d, q = np.load(L.OUT / "below.npz"), json.load(open(L.OUT / "below.json"))
    put("below_quilt", d["quilt"], *q["box"][:2], L.S, Z["below"], parallax=q["follow"], what="through the hole in the road: the same road, far below")
    for k, f in enumerate(q["films"]):
        film(f["name"], list(d[f["name"]]), f["x"], f["y"], L.S, Z["below"] - 1 - k, f["order"], parallax=q["follow"], drift=f["drift"],
             what="and somebody who comes along it, stops, looks up, and goes on")


# ---------------------------------------------------------------- the plate and its lights
TILES = 6


def plate():
    """The road, in six pictures that lie a little over each other: the left one fades out over the right one, which is full there."""
    a = np.load(L.OUT / "A_plate.npy", mmap_mode="r")
    S = L.S
    cut = [round(L.W * k / TILES) for k in range(TILES + 1)]
    for k in range(TILES):
        x0, x1 = max(0, cut[k] - 2), min(L.W, cut[k + 1] + 9)
        q = f32(np.asarray(a[:, x0 * S:x1 * S]))
        if k < TILES - 1:
            c = x0 + (np.arange(q.shape[1]) + .5) / S
            q[..., 3] *= 1 - FI.smooth((c - cut[k + 1] - 1.5) / 6)[None]
        im, X, Y, w, h = frame(q, x0, 0, S)
        ROWS.append(dict(kind="layer", name=f"plate_{k}", images=[keep(f"plate_{k}", im)], x=X, y=Y, w=w, h=h, z=Z["plate"] - TILES + 1 + k, add=False,
                         what=f"the road, part {k + 1} of {TILES}"))


def lights():
    d = np.load(L.OUT / "A_lights.npz")
    for n, s, t, what in (("light", FI.LIGHT_S, FI.LIGHT_T, "the patches of the road change their light, each in its own time: a third of it"),
                          ("pulse", FI.PULSE_S, FI.PULSE_T, "light runs along the red thread: a third of it"),
                          ("glow", FI.GLOW_S, FI.GLOW_T, "what the lamp, the pins and the thimble spill: a third of it")):
        for k in range(3):
            put(f"{n}_{k}", d[f"{n}{k}"], 0, 0, s, Z[n] - k, add=True, tint=wave(t, k), what=what)


# ---------------------------------------------------------------- the pieces in front
def pieces():
    """-> [(z, x, y, alpha)] in the art's texels; each piece's colour is the plate's, its rim's taken from just inside."""
    a = np.load(L.OUT / "A_piece.npy", mmap_mode="r")
    P = json.load(open(L.OUT / "pieces.json"))
    M = np.load(L.OUT / "pieces.npz")
    S, out = L.S, []
    for k, p in enumerate(P):
        m = M[f"p{k}"].astype(np.float32) / 255
        H, W = m.shape
        y0, x0, y1, x1 = max(p["y"], 0), max(p["x"], 0), min(p["y"] + H, a.shape[0]), min(p["x"] + W, a.shape[1])
        q = f32(np.asarray(a[y0:y1, x0:x1]))
        m = m[y0 - p["y"]:y1 - p["y"], x0 - p["x"]:x1 - p["x"]]
        inner = ndimage.binary_erosion(m > .5, iterations=1)
        if inner.any():
            d, i = ndimage.distance_transform_edt(~inner, return_indices=True)
            rgb = np.where(((d > 0) & (d < 3))[..., None], q[..., :3][i[0], i[1]], q[..., :3])
        else:
            rgb = q[..., :3]
        # onto the canvas px grid
        X, Y = x0 // S, y0 // S
        full = np.zeros((-(-y1 // S) * S - Y * S, -(-x1 // S) * S - X * S, 4), np.float32)
        full[y0 - Y * S:y1 - Y * S, x0 - X * S:x1 - X * S] = np.dstack([rgb, m])
        put(f"front_{k:02d}", full, X, Y, S, round(p["z"]), what=f"in front of whoever stands farther off than {round(p['z'])}")
        out.append((round(p["z"]), x0, y0, m))
    return out


def front_of(ps, m, ox, oy, least=12):
    """The depth just before every piece that has something where ``m`` (texels of the art, its corner at ox, oy) is."""
    zs = []
    H, W = m.shape
    for z, x, y, a in ps:
        y0, y1, x0, x1 = max(y, oy), min(y + a.shape[0], oy + H), max(x, ox), min(x + a.shape[1], ox + W)
        if y1 > y0 and x1 > x0 and ((a[y0 - y:y1 - y, x0 - x:x1 - x] > .3) & m[y0 - oy:y1 - oy, x0 - ox:x1 - ox]).sum() >= least:
            zs.append(z)
    return min(zs) - 1 if zs else None


def near_pulses(ps):
    """The thread's light where the thread hangs in front of somebody: one film of light a stretch, each at the thread's own depth."""
    d = np.load(L.OUT / "A_lights.npz")
    pics = [d[f"pulse_near{k}"].astype(np.float32) for k in range(3)]
    s = FI.PULSE_S
    on = np.max(pics, 0).max(-1) > .012
    lab, n = ndimage.label(ndimage.binary_dilation(on, iterations=9))
    ids = np.load(L.OUT / "F_w_pos.npy", mmap_mode="r")
    names = {int(k): v for k, v in json.load(open(L.OUT / "F_names.json")).items()}
    red = [k for k, v in names.items() if v.startswith(FI.THREAD)]
    by_z = {}
    for i, b in enumerate(ndimage.find_objects(lab)):
        m = (lab[b] == i + 1) & on[b]
        if m.sum() < 30:
            continue
        # which pieces are thread there
        x0, y0, x1, y1 = (int(v / s) for v in (b[1].start, b[0].start, b[1].stop, b[0].stop))
        r = ((np.arange(y0 * 4, y1 * 4 + 4) + .5) * ids.shape[0] / (L.H * 4)).astype(int).clip(0, ids.shape[0] - 1)
        q = np.isin(np.asarray(ids[r[0]:r[-1] + 1, x0 * 4:x1 * 4 + 4, 3])[r - r[0]].astype(int), red)
        z = front_of(ps, q, x0 * 4, y0 * 4)
        if z is not None:
            by_z.setdefault(z, []).append((b, m))
    for j, (z, some) in enumerate(sorted(by_z.items())):
        for k in range(3):
            a = np.zeros_like(pics[k])
            for b, m in some:
                a[b] += pics[k][b] * m[..., None]
            put(f"pulse_near_{j}_{k}", a, 0, 0, s, z - k, add=True, tint=wave(FI.PULSE_T, k), what="and along it where it hangs in front of you")


def blinks(ps):
    """Whoever looks out from under a hat or a bed blinks, each in their own time; in the night when all is asleep their eyes stay shut."""
    a = np.load(L.OUT / "A_small.npz")
    where = json.load(open(L.OUT / "A_small.json"))
    who = [("hat0", ["hat0"], 97, 20), ("hat1", ["hat1"], 131, 77), ("hat3", ["hat3"], 113, 48), ("hat4", ["hat4"], 89, 61), ("hat5", ["hat5"], 121, 9),
           ("bed_first", ["bedL0", "bedL1"], 139, 100), ("bed_last", ["bedR0", "bedR1"], 127, 33)]
    S = L.S
    for name, parts, n, at in who:
        b = np.array([where[k] for k in parts])
        x0, y0, x1, y1 = b[:, 0].min(), b[:, 1].min(), b[:, 2].max(), b[:, 3].max()
        pics = []
        for t in ("half", "shut"):
            q = np.zeros(((y1 - y0) * S, (x1 - x0) * S, 4), np.float32)
            for k in parts:
                w = where[k]
                q[(w[1] - y0) * S:(w[3] - y0) * S, (w[0] - x0) * S:(w[2] - x0) * S] = f32(a[f"{k}_{t}"])
            pics.append(q)
        z = front_of(ps, np.max([q[..., 3] for q in pics], 0) > .3, x0 * S, y0 * S) if name.startswith("hat") else Z["under"]
        order = [None] * n
        order[at:at + 4] = [0, 1, 1, 0]
        film(f"blink_{name}", pics, int(x0), int(y0), S, z, order, what="somebody blinks")
        put(f"asleep_{name}", pics[1], int(x0), int(y0), S, z - 1 if name.startswith("hat") else Z["under_shut"], night=True, what="in the night when all is asleep")


def asleep(ps):
    """One hat more than there was, and the thimble without its night."""
    import hats
    a = np.load(L.OUT / "A_night.npz")
    where = json.load(open(L.OUT / "A_night.json"))
    x, y, z = hats.foot(hats.MAGE)
    S = L.S
    put("asleep_shade", a["shade"], *where["shade"][:2], S, Z["under_shut"], night=True, what="the shadow of the hat that was not there before")
    put("asleep_hat", a["hat"], *where["hat"][:2], S, round(float(L.canvas(x, y, z)[2])), night=True, what="the hat that was not there before")
    b = where["thimble"]
    m = np.asarray(a["thimble"])[..., 3] > 90
    put("asleep_thimble", a["thimble"], *b[:2], S, front_of(ps, m, b[0] * S, b[1] * S), night=True, what="the thimble, drunk empty")


def breath():
    a = np.load(L.OUT / "A_small.npz")
    x, y = json.load(open(L.OUT / "A_small.json"))["breath"][:2]
    pics = [a[f"breath_{k}"] for k in range(8)]
    t = np.arange(68) / 68                                        # two ticks each: four and a half seconds, in quicker than out
    up = np.where(t < .40, FI.smooth(t / .40), np.where(t < .48, 1, 1 - FI.smooth((t - .48) / .42)))
    film("breath", pics, x, y, L.S, Z["breath"], [int(round(v)) for v in up * 7], what="somebody small breathes under the last quilt")


def nearest():
    a = np.load(L.OUT / "near.npz")
    drift = dict(hat=dict(to=[0, 86], period=HAT_T, phase=.35), lash_first=dict(to=[0, -9], period=DYE_T), lash_last=dict(to=[0, 14], period=DYE_T))
    what = dict(rail_first="the foot rail of the one who looks", rail_last="the same rail, the lamp out", lash_first="and their lashes", lash_last="and their lashes, heavier",
                hat="this one does not look at the road", discs="pins, too near to be more than light")
    for k, r in enumerate(json.load(open(L.OUT / "near.json"))):
        im = a[r["name"]]
        if r["name"] == "hat_shut":                              # it is highest in the 117th step of its own rise and fall
            order = [None] * (HAT_T // 2)
            for i in (99, 100, 123, 124, 128, 129):
                order[i] = 0
            film("near_hat_blink", [im], round(r["x"]), round(r["y"]), NE.S, Z["near"] - 5 * k, order, parallax=[NE.F, 1.0], drift=drift["hat"],
                 what="and blinks, in both nights: it is the one that never sleeps")
            continue
        put("near_" + r["name"], im, round(r["x"]), round(r["y"]), NE.S, Z["near"] - 5 * k, add=bool(r.get("add")), parallax=[NE.F, 1.0], drift=drift.get(r["name"]),
            what=what[r["name"]])


if __name__ == "__main__":
    whole = np.load(L.OUT / "A_whole.npy", mmap_mode="r")
    shutil.rmtree(TMP, ignore_errors=True)
    TMP.mkdir(parents=True)
    sky(whole)
    films()
    hills()
    below()
    plate()
    breath()
    lights()
    ps = pieces()
    near_pulses(ps)
    blinks(ps)
    asleep(ps)
    nearest()
    with Pool(4) as pool:
        raw = dict(pool.imap_unordered(write, JOBS, chunksize=4))
    for r in ROWS:
        for k in [k for k, v in r.items() if v is None]:
            del r[k]
    ROWS.sort(key=lambda r: -r["z"])
    json.dump(ROWS, open(L.OUT / "stack.json", "w"), indent=1)
    many = sum(len(set(r["images"])) for r in ROWS)
    png = {p: (TMP / p.split("/")[-1]).stat().st_size for p in raw}
    print(f"{len(ROWS)} rows, {many} overlays (256 at most), {len(raw)} PNGs: {sum(png.values()) / 1e6:.1f} MB packed, {sum(raw.values()) / 1e6:.0f} MB as textures")
    group = {}
    for p in raw:
        n = p.split("/")[-1].split("_")[0]
        g = group.setdefault(n, [0, 0, 0])
        g[0] += 1
        g[1] += png[p] / 1e6
        g[2] += raw[p] / 1e6
    for n, (c, a, b) in sorted(group.items(), key=lambda q: -q[1][1]):
        print(f"  {n:9s} {c:3d}  {a:6.2f} MB  {b:6.1f} MB")

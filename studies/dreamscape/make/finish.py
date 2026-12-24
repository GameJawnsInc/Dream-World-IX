"""From the plate's renders to the pictures the game lays over each other.

    python3 finish.py          full size: out/A_*.npy, out/A_*.npz
    python3 finish.py test     the same from the 1.5x test renders (out/AT_*), for tuning; without the small moving places

The picture that stands still on the screen would be ``whole``: the lamp's light, the light that falls from the sky, the glow
round what shines. The game shows it in parts, so that it can move:

    plate    what never changes
    light    three pictures of what the quilt's patches have to give. Their brightness goes up and down a third of a turn apart,
             and every patch has its own moment (patchlight.py)
    pulse    three for the red thread, a quicker wave that runs from the first bed to the last; three more for the parts of it
             that hang in front of somebody
    glow     three for what the lit things spill round them, each at its own time

``plate + light + pulse + glow`` is ``whole`` when all of them are at rest. A thing somebody can stand behind is laid in front of
them a second time (cut.py), and the moving lights lie behind that: such things keep the light's middle value, all over.

A character's shadow takes a fixed amount off whatever was drawn before it, and whether that is before or after the lights turns
with the way they face (FieldMapActor.ForcedNonCullingMesh gives its bounds a middle that turns with them). So the plate under the
lights keeps enough for a shadow to be seen on it: ``FLOOR``.
"""
from __future__ import annotations

import json
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

import colour as K
import kit
import layout as L

SKYLIGHT = np.array([.62, .40, .86], np.float32)                # the colour of the light that falls from the sky
LIGHT_S, PULSE_S, GLOW_S = 1.75, 1.25, 1.0                      # texels a game px of the three kinds of light
LIGHT_T, PULSE_T, GLOW_T = 192, 84, 150                         # ticks a round (30 a second)
FLOOR = .20                                                     # what the plate keeps under the moving light, where it has as much
WAVE = 1500.0                                                   # the thread's wave, world units from one bright place to the next
THREAD = ("redring", "redlast", "bowloop", "bowend", "bowknot", "red0", "red1", "red2", "red3", "red4", "red5")
TAU = 2 * np.pi


def lum(a):
    return a[..., 0] * .2126 + a[..., 1] * .7152 + a[..., 2] * .0722


def to(a, w, h):
    """Any float picture at another size."""
    a = np.asarray(a, np.float32)
    if a.ndim == 2:
        return np.asarray(Image.fromarray(a, "F").resize((w, h), Image.BOX if w < a.shape[1] else Image.BILINEAR))
    return np.stack([to(a[..., k], w, h) for k in range(a.shape[-1])], -1)


def blur(a, s):
    if a.ndim == 2:
        return ndimage.gaussian_filter(a, s)
    return np.stack([ndimage.gaussian_filter(a[..., k], s) for k in range(a.shape[-1])], -1)


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- one texel's colour
def base(key, sky):
    """Render pictures (linear, associated alpha) -> sRGB with straight alpha."""
    al = np.maximum(key[..., 3:4], 1e-3)
    return K.to_srgb((key[..., :3] / al + sky[..., :3] / al * SKYLIGHT).clip(0, 1))


def grade(rgb, C):
    """The colour of one texel by where it stands: a function of nothing else, so that a small picture of a place (an eye that
    shuts, somebody breathing) gets the very colours the whole plate has there."""
    v = lum(rgb)[..., None]
    # shade cool, light a breath warm; at the first bed, where the lamp is lit, less of the first
    lamp = smooth((420 - C) / 240)[..., None]
    t = smooth((v - .22) / .5)
    cold, warm = np.array([.95, .955, 1.10], np.float32), np.array([1.03, 1.0, .945], np.float32)
    out = rgb * ((1 - t) * (1 + (cold - 1) * (1 - .8 * lamp)) + t * warm)
    # the last bed: the lamp is out. Blue, and darker; not the thread, never the thread
    last = smooth((C - 1985) / 110)[..., None]
    night = np.array([.70, .80, 1.06], np.float32)
    red = np.clip((out[..., :1] - out[..., 1:].max(-1, keepdims=True)) * 4 - .4, 0, 1)
    out = out * (1 - last * (1 - red * .75)) + out * night * .90 * last * (1 - red * .75)
    # the colours grow as one walks: quiet at the bed, full under the eye, tired at the end
    sat = np.interp(C, [0, 330, 640, 1500, 1900, 2060, 2304], [.96, 1.0, 1.06, 1.10, 1.12, .92, .88])[..., None]
    v = lum(out)[..., None]
    dark = np.clip(v / .15, 0, 1)
    sat = sat * (.62 + .38 * dark * dark * (3 - 2 * dark))                                     # a gap is dark, not blue
    out = v + (out - v) * sat
    # a curve with a soft shoulder: deeper middle darks, no burnt whites
    out = np.clip(out, 0, 1.2)
    return np.clip(out - .055 * np.sin((out.clip(0, 1) - .06) * TAU) * (out < 1) - .035 * smooth((out - .80) / .3), 0, 1).astype(np.float32)


def guided(v, r, eps):
    """An edge-keeping smooth of ``v`` (He's guided filter, the picture its own guide): steps larger than about the root of ``eps``
    stay, all else is smoothed over ``r`` texels. Large radii are worked out at a quarter size. (Highgale's finish has the same.)"""
    h, w = v.shape
    k = 4 if r >= 16 else 1
    q = to(v, w // k, h // k) if k > 1 else v
    box = lambda a: ndimage.uniform_filter(a, 2 * max(1, r // k) + 1, mode="nearest")     # noqa: E731
    m = box(q)
    c = box(q * q) - m * m
    a = c / (c + eps)
    a, b = box(a), box(m * (1 - a))
    return (to(a, w, h) * v + to(b, w, h)) if k > 1 else a * v + b


def form(v, s):
    """A little more contrast at the size of a fold, and at a game pixel's. ``v`` is a picture's light."""
    near = guided(v, max(2, int(3 * s)), .004)
    big = near + (near - guided(near, max(8, int(15 * s)), .02)) * .30
    crisp = (v - ndimage.gaussian_filter(v, .55 * s)) * .35
    return np.clip(big + (v - near) + crisp, 0, 1)


def develop(key, sky, C, s):
    """Render pictures at the canvas's rows -> (the graded picture sRGB, alpha)."""
    al = key[..., 3].clip(0, 1)
    m = grade(base(key, sky), C)
    v = lum(m)
    v2 = form(np.where(al > .5, v, ndimage.gaussian_filter(v, 2)), s)
    return (m * ((v2 + .01) / (v + .01))[..., None]).clip(0, 1), al


# ---------------------------------------------------------------- the plate's renders
def tame(a, rows):
    """A render at the canvas's rows, highlights cut at white."""
    return kit.squeeze(np.concatenate([np.minimum(a[..., :3], a[..., 3:4]), a[..., 3:4]], -1), rows).clip(0, None)


class Plate:
    def __init__(self, test=False):
        self.test = test
        self.raw = {n: np.load(L.OUT / f"{'plate_t' if test else 'F'}_{n}.npy", mmap_mode="r") for n in ("key", "sky")}
        key, sky = (np.asarray(self.raw[n]).astype(np.float32) for n in ("key", "sky"))
        w = np.load(L.OUT / "F_w_pos.npy", mmap_mode="r")
        self.s = s = key.shape[1] / L.W
        h = int(round(L.H * s))
        r, c = (((np.arange(n) + .5) * m / n).astype(int) for n, m in zip((h, key.shape[1]), w.shape[:2]))
        self.w = np.asarray(w[r])[:, c] if test else np.asarray(w[r])
        self.ids = self.w[..., 3].astype(np.int32)
        self.names = {int(k): v for k, v in json.load(open(L.OUT / "F_names.json")).items()}
        self.hot = to(np.clip(key[..., :3], 0, 8), int(L.W * GLOW_S), int(L.H * GLOW_S))        # brighter than white, for the glow
        self.key, self.sky = tame(key, h), tame(sky, h)
        self.C = np.repeat(((np.arange(key.shape[1]) + .5) / s).astype(np.float32)[None], h, 0)

    def of(self, *starts):
        """Where objects whose names begin so are."""
        return np.isin(self.ids, [k for k, v in self.names.items() if v.startswith(starts)])

    def small(self, a, w, h):
        """A full-size picture at a smaller one's texels, no mixing."""
        r = ((np.arange(h) + .5) * a.shape[0] / h).astype(int)
        c = ((np.arange(w) + .5) * a.shape[1] / w).astype(int)
        return a[r][:, c]

    def patch(self, key, sky, box, room=(48, 42)):
        """A small render of one place (``box`` in canvas px) set into the big one and developed with it: (picture, alpha,
        (row, column) of its first texel). It covers whole canvas px round the box, ``room`` more on every side."""
        S = L.S
        x0, x1 = max(0, box[0] - room[0]), min(L.W, box[2] + room[0])
        y0, y1 = max(0, (box[1] - room[1]) // 14 * 14), min(L.H, -(-(box[3] + room[1]) // 14) * 14)     # 14 rows are 60 rendered ones
        r0, r1 = y0 // 14 * 60, y1 // 14 * 60
        out = []
        at = None
        for n, a in (("key", key), ("sky", sky)):
            b = np.asarray(self.raw[n][r0:r1, x0 * S:x1 * S]).astype(np.float32)
            a = np.asarray(a, np.float32)
            if at is None:                                       # which of its rows is the box's first is settled by looking
                cx = (box[0] - x0) * S
                cy = box[1] * S * 15 / 14 - r0
                tries = []
                for dy in range(int(cy) - 2, int(cy) + 4):
                    d = np.abs(b[dy:dy + a.shape[0], cx:cx + a.shape[1], :3].clip(0, 1) - a[..., :3].clip(0, 1)).mean(-1)
                    tries.append((float(np.median(d[:4])) + float(np.median(d[-4:])) + float(np.median(d)), dy))
                at = min(tries)
            b[at[1]:at[1] + a.shape[0], cx:cx + a.shape[1]] = a
            out.append(tame(b, (y1 - y0) * S))
        C = np.repeat(((np.arange(x0 * S, x1 * S) + .5) / S).astype(np.float32)[None], (y1 - y0) * S, 0)
        m, al = develop(out[0], out[1], C, S)
        return m, al, (y0 * S, x0 * S)


def fronts(p):
    """Everything that is an object with a front piece somewhere (its whole body keeps the steady light)."""
    who = json.load(open(L.OUT / "fronts.json"))
    return np.isin(p.ids, [k for k in who if not p.names[k].startswith(THREAD)])


# ---------------------------------------------------------------- the moving lights
def three(rest, ph, much):
    """Three pictures that rest at ``rest`` and swing by ``much`` of it (up to a half), brightest at the phase ``ph``."""
    return [(rest / 3 * (1 + 2 * much * np.cos(ph - k * TAU / 3))).astype(np.float32) for k in range(3)]


def glow(p):
    """The light that lit things spill: (at rest, three pictures), sRGB to add, at ``GLOW_S`` texels a px."""
    h, w = p.hot.shape[:2]
    rng = np.random.default_rng(3)
    g, gc, gs = (np.zeros((h, w, 3), np.float32) for _ in range(3))
    #    who, how much, (size px, share), how much of it swings
    for who, amount, sizes, much in ((("shadeL",), .60, ((3, .5), (11, .5), (34, .75)), .14),
                                     (("pinhead",), .55, ((2, .6), (6, .5), (15, .25)), .46),
                                     (("night",), .60, ((2, .6), (8, .6), (20, .3)), .40),
                                     (("gills",), .22, ((2, .5), (7, .6)), .42)):
        lit = np.zeros((h, w, 3), np.float32)
        c = np.zeros((h, w), np.float32)
        s = np.zeros((h, w), np.float32)
        for k in [k for k, v in p.names.items() if v.startswith(who)]:
            m = p.ids == k
            if not m.any():
                continue
            m = to(m.astype(np.float32), w, h)
            f = rng.uniform(0, TAU)
            lit += np.minimum(p.hot, 1.6) * m[..., None]
            on = m > 0
            c[on], s[on] = much * np.cos(f), much * np.sin(f)
        for sg, q in sizes:
            q = amount * q * (sg ** .55)
            for a, b in ((g, lit), (gc, lit * c[..., None]), (gs, lit * s[..., None])):
                a += blur(b, sg * GLOW_S) * q
    G = K.to_srgb((1 - np.exp(-g)) * .55).clip(0, 1) * .8        # never burns out
    k = G / np.maximum(g, 1e-5)
    out = [(k * (g / 3 + (gc * np.cos(j * TAU / 3) + gs * np.sin(j * TAU / 3)) * 2 / 3)).clip(0, 1).astype(np.float32) for j in range(3)]
    return G, out


def patch_light(p, m, mask):
    """Three pictures of the quilt's light, every patch with its own moment, and what they add up to at rest."""
    import patchlight as PL
    w, h = int(L.W * LIGHT_S), int(L.H * LIGHT_S)
    k = max(3, int(round(p.s * .8)) | 1)
    e = np.stack([ndimage.minimum_filter(m[..., c], k) for c in range(3)], -1)              # inside the seams, not across them
    e, cover = to(e, w, h), to(mask, w, h)
    on = cover > .01
    near = ndimage.distance_transform_edt(~p.small(p.of("quilt"), w, h), return_distances=False, return_indices=True)
    q = p.small(p.w[..., :3], w, h)[near[0][on], near[1][on]]
    x, T = PL.cloth(q[:, 0], q[:, 1], q[:, 2])
    ph, amp, _ = PL.phases(x, T)
    give = np.clip(np.minimum(.72 * e[on], e[on] - FLOOR), .28 * e[on], .46) * (amp * cover[on])[:, None]
    rest = np.zeros((h, w, 3), np.float32)
    rest[on] = give
    out = [np.zeros((h, w, 3), np.float32) for _ in range(3)]
    for a, b in zip(out, three(give, ph[:, None] + PL.TURN, .5)):
        a[on] = b
    return out, rest


def thread_way():
    """Points of the red thread and how far each is along it: a tree to ask."""
    import thread
    from scipy.spatial import cKDTree
    P = np.concatenate([kit.spline(p, max(60, int(np.linalg.norm(np.diff(p, axis=0), axis=1).sum() / 14))) for p in thread.path()])
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    b = thread.ends()[1]                                         # its last end, on the quilt of the last bed
    e = np.array([[b[0] + 40 + 700 * t, 400, b[2] + 70 + 330 * t] for t in np.linspace(0, 1, 40)])
    P, s = np.concatenate([P, e]), np.concatenate([s, s[-1] + 30 + 770 * np.linspace(0, 1, 40)])
    return cKDTree(P), s


def nearest_point(p, m, w, h):
    """For every texel of a smaller picture the world point of the nearest texel of ``m``."""
    k = max(1, int(p.s / PULSE_S / 2))
    mm = p.small(ndimage.maximum_filter(m, 2 * k + 1), w, h)
    src = ndimage.distance_transform_edt(~m, return_distances=False, return_indices=True)
    q = p.w[..., :3][p.small(src[0], w, h), p.small(src[1], w, h)]
    i = ndimage.distance_transform_edt(~mm, return_distances=False, return_indices=True)
    return q[i[0], i[1]]


# ---------------------------------------------------------------- the whole
def whole(p):
    """Everything there is to see of the plate, at rest, and its parts."""
    s = p.s
    big = lambda a: to(a, p.C.shape[1], p.C.shape[0])                                    # noqa: E731
    m, al = develop(p.key, p.sky, p.C, s)
    front = fronts(p)
    soft = ndimage.gaussian_filter(front.astype(np.float32), .4 * s)

    # ---- the glow: on the front things it is part of them
    G, glows = glow(p)
    lo = 1 - to(soft, G.shape[1], G.shape[0])[..., None]
    bake = big(G) * soft[..., None] * .85
    m = 1 - (1 - m) * (1 - bake)
    glows = [g * lo for g in glows]

    # ---- the thread
    red = p.of(*THREAD)
    tm = ndimage.gaussian_filter(red.astype(np.float32), .35 * s) * (al > .5)
    w, h = int(L.W * PULSE_S), int(L.H * PULSE_S)
    line = to(m * tm[..., None], w, h)
    halo = blur(to(tm, w, h), 2.6 * PULSE_S)
    line = line * .88 + halo[..., None] * np.array([.30, .045, .02], np.float32)
    tree, way = thread_way()
    ys, xs = np.nonzero(halo > .004)
    _, i = tree.query(nearest_point(p, red, w, h)[ys, xs])
    pw = np.zeros((h, w, 1), np.float32)
    pw[ys, xs, 0] = way[i] / WAVE * TAU
    need = np.load(L.OUT / "need.npy")                           # the parts of it that hang in front of somebody
    hang = ndimage.binary_dilation(p.small(need, red.shape[1], red.shape[0]) & red, iterations=max(1, int(1.2 * s)))
    hang = blur(to(hang.astype(np.float32), w, h), .8)[..., None]
    far, near = three(line * (1 - hang), pw, .5), three(line * hang, pw, .5)

    # ---- the quilt's patches
    cloth = p.of("quilt") & ~front & ~ndimage.binary_dilation(red, iterations=max(1, int(s / 2)))
    cm = ndimage.gaussian_filter(cloth.astype(np.float32), .3 * s) * (al > .98)
    lights, rest = patch_light(p, m, cm)

    less = big(rest) + big(line)
    plate = m - less
    print("  short of light on", f"{(plate.min(-1) < -.02)[al > .9].mean():.4f}", "of the plate")
    return dict(whole=m, plate=plate.clip(0, 1), alpha=al, light=lights, pulse=far, pulse_near=near, glow=glows, less=less, bake=bake,
                near_less=big(line * hang))


def u8(a):
    return (np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)


def eyes_and_breath(p, r):
    """The small moving places: every pair of eyes half shut and shut, the sleeper from breathed out to breathed in. A picture is
    clear wherever it shows nothing new. Eyes under a hat lie in front of the hat's own front pieces, so they are the whole
    picture; what lies behind the lights has the lights' share taken out like the plate."""
    import final
    out, where = {}, {}
    ims = {t: np.load(L.OUT / f"F_eyes_{t}.npz") for t in ("half", "shut")}
    S = L.S
    for name, box in final.eye_boxes():
        y, x = np.s_[box[1] * S:box[3] * S], np.s_[box[0] * S:box[2] * S]
        for t in ("half", "shut"):
            m, al, (oy, ox) = p.patch(ims[t][f"{name}_key"], ims[t][f"{name}_sky"], box)
            m = m[y.start - oy:y.stop - oy, x.start - ox:x.stop - ox]
            m = 1 - (1 - m) * (1 - r["bake"][y, x])
            d = np.abs(m - r["whole"][y, x]).max(-1)
            hot = ndimage.binary_dilation(ndimage.binary_opening(d > .10, iterations=1), iterations=5)
            a = np.clip(ndimage.gaussian_filter(hot.astype(np.float32), 1.6) * 1.3, 0, 1)
            if name.startswith("bed"):
                m = m - r["less"][y, x]
            out[f"{name}_{t}"] = u8(np.dstack([m, a]))
        where[name] = [int(v) for v in box]
        print(f"  {name}: changed {hot.mean():.2f} of its box")
    b = np.load(L.OUT / "F_breath.npz")
    box = [int(v) for v in b["box"]]
    y, x = np.s_[box[1] * S:box[3] * S], np.s_[box[0] * S:box[2] * S]
    pics = []
    for k in range(len(b["key"])):
        m, al, (oy, ox) = p.patch(b["key"][k], b["sky"][k], box)
        pics.append(m[y.start - oy:y.stop - oy, x.start - ox:x.stop - ox])
    d = np.max([np.abs(q - pics[0]).max(-1) for q in pics], 0)
    hot = ndimage.binary_dilation(ndimage.binary_opening(ndimage.gaussian_filter(d, 1) > .045, iterations=2), iterations=10)
    a = np.clip(ndimage.gaussian_filter(hot.astype(np.float32), 5) * 1.2 - .1, 0, 1) * (r["alpha"][y, x] > .98)
    for k, q in enumerate(pics):
        out[f"breath_{k}"] = u8(np.dstack([q - r["less"][y, x], a]))
    where["breath"] = box
    print(f"  the sleeper moves {hot.mean():.2f} of the box; at rest the pictures differ from the plate by {np.abs(pics[0] - r['whole'][y, x])[a > .5].mean():.4f}")
    np.savez(L.OUT / "A_small.npz", **out)
    json.dump(where, open(L.OUT / "A_small.json", "w"))


def asleep(p, r):
    """What the night changes in which all is asleep (final.py night): one hat more, in front of whoever stands behind it, with its
    shadow on the quilt by itself; and the thimble, which somebody has drunk empty, in front of the thimble's own front pieces."""
    a = np.load(L.OUT / "F_night.npz")
    S, out, where = L.S, {}, {}
    for n in ("hat", "thimble"):
        box = [int(v) for v in a[f"{n}_box"]]
        y, x = np.s_[box[1] * S:box[3] * S], np.s_[box[0] * S:box[2] * S]
        m, al, (oy, ox) = p.patch(a[f"{n}_key"], a[f"{n}_sky"], box)
        m = m[y.start - oy:y.stop - oy, x.start - ox:x.stop - ox]
        d = np.abs(m - r["whole"][y, x]).max(-1) * (r["alpha"][y, x] > .9)
        hot = ndimage.binary_dilation(ndimage.binary_opening(ndimage.gaussian_filter(d, .8) > .055, iterations=2), iterations=6)
        if n == "thimble":
            out[n] = u8(np.dstack([m, np.clip(ndimage.gaussian_filter(hot.astype(np.float32), 2) * 1.2 - .1, 0, 1)]))
        else:
            it = to(a["hat_id"].astype(np.float32), m.shape[1], m.shape[0]) > .5
            it = ndimage.binary_closing(it, iterations=1)
            i = ndimage.distance_transform_edt(~ndimage.binary_erosion(it, iterations=1), return_distances=False, return_indices=True)
            rim = it & ~ndimage.binary_erosion(it, iterations=2) | ndimage.binary_dilation(it, iterations=3) & ~it
            c = np.where(rim[..., None], m[i[0], i[1]], m)
            out[n] = u8(np.dstack([c, ndimage.gaussian_filter(it.astype(np.float32), .55)]))
            i = ndimage.distance_transform_edt(ndimage.binary_dilation(it, iterations=3), return_distances=False, return_indices=True)
            shade = (m - r["less"][y, x])[i[0], i[1]]            # it goes on under the hat
            s = np.clip(ndimage.gaussian_filter((hot | it).astype(np.float32), 3) * 1.2 - .1, 0, 1) * (r["alpha"][y, x] > .98)
            out["shade"], where["shade"] = u8(np.dstack([shade, s])), box
        where[n] = box
        print(f"  {n}: changed {hot.mean():.2f} of its box")
    np.savez(L.OUT / "A_night.npz", **out)
    json.dump(where, open(L.OUT / "A_night.json", "w"))


if __name__ == "__main__":
    test = "test" in sys.argv
    p = Plate(test)
    r = whole(p)
    tag = "AT" if test else "A"
    piece = (r["whole"] - r["near_less"]).clip(0, 1)              # what the front pieces are cut from: their thread is lit by its own pulses
    for k, a in (("whole", r["whole"]), ("plate", r["plate"]), ("piece", piece)):
        np.save(L.OUT / f"{tag}_{k}.npy", u8(np.concatenate([a, r["alpha"][..., None]], -1)))
    np.savez(L.OUT / f"{tag}_lights.npz", **{f"{n}{k}": a.astype(np.float16) for n in ("light", "pulse", "pulse_near", "glow") for k, a in enumerate(r[n])})
    for n in ("light", "pulse", "pulse_near", "glow"):
        print(f"  {n}: brightest {max(a.max() for a in r[n]):.2f}")
    if not test:
        eyes_and_breath(p, r)
        asleep(p, r)

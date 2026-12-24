"""The things in the sky that move, a picture at a time, the way a cloth world has to: films.py <name> <scale> <spp> [every nth picture]

    stream     the road's patches go round and round into the eye          (the eye's layer)
    sheep      they jump over the button moon, and each of them is thirteen (the cloth)
    scissors   they are still cutting                                        (the cloth)
    lids       the eye shuts                                                 (the cloth)
"""
from __future__ import annotations

import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

import colour as K
import iris
import kit
import layout as L
import loose
import sdf
import sky
import skyplan as S

U = L.PX


def straight(a):
    """A render -> sRGB with straight alpha."""
    al = a[..., 3:4].clip(0, 1)
    return np.concatenate([K.to_srgb((a[..., :3] / np.maximum(al, 1e-4)).clip(0, 1)), al], -1).astype(np.float32)


def shadow(im, scale, dx, dy, blur, dark):
    """The thing's shadow on what is behind it."""
    a = ndimage.shift(im[..., 3], (dy * scale, dx * scale), order=1)
    a = ndimage.gaussian_filter(a, blur * scale) * dark
    al = im[..., 3] + a * (1 - im[..., 3])
    rgb = im[..., :3] * (im[..., 3] / np.maximum(al, 1e-4))[..., None]
    return np.concatenate([np.where((al > .002)[..., None], rgb, np.array([.05, .02, .10])), al[..., None]], -1).astype(np.float32)


def keep(name, ims, box, scale):
    f = np.stack([(im.clip(0, 1) * 255 + .5).astype(np.uint8) for im in ims])
    np.savez_compressed(L.OUT / f"film_{name}.npz", frames=f, box=np.array(box, float), scale=scale)
    print(name, f.shape, box, flush=True)


# ---------------------------------------------------------------- the stream
ARMS, PLACES, ROUND, STREAM_N = 2, 12, 4, 40
STREAM_BOX = tuple(int(v) for v in (round(iris.CENTRE[0]) - 176, round(iris.CENTRE[1]) - 104, round(iris.CENTRE[0]) + 176, round(iris.CENTRE[1]) + 96))


def on_way(t, arm):
    """Where a patch is at t (0 off the road, 1 in the pupil), px from the eye's middle (y up), and its size."""
    r = 168 * (1 - t) ** 1.18
    a = np.radians([232, 52][arm]) - 2 * np.pi * 1.22 * t ** .86
    x, y = r * np.cos(a) * 1.0, r * np.sin(a) * .62
    size = (25 * (1 - t) ** .80 + 1.4) * np.clip(t / .05, 0, 1) * np.clip((1 - t) / .05, 0, 1)
    return x + 5 * np.sin(t * 17 + arm), y + 4 * np.sin(t * 23 + 2 * arm), size


def stream(scale, spp, every=1):
    st = sky.stage("stream", STREAM_BOX)
    st.sun((0.55, 0.42, 0.78), (.70, .80, 1.0), 1.6, 12)
    st.sun((0.30, 0.10, -0.95), (1.0, .90, .85), 1.3, 20)
    mats = []
    for k in range(ARMS * ROUND):
        n = [3, 11, 6, 14, 1, 9, 4, 12][k]
        mats.append(kit.cloth(f"p{k}", img=kit.image(f"p{k}", loose.patch_picture(n, 1800 + 26 * k)), weave=.2, sheen=.35, mottling=.05, translucent=.3))
    out = []
    for f in range(0, STREAM_N, every):
        st.clear()
        for arm in range(ARMS):
            for j in range(-ROUND, PLACES):
                t = (j + ROUND * f / STREAM_N) / PLACES + arm * .5 / PLACES
                if not 0 < t < 1:
                    continue
                c = j % ROUND
                x, y, size = on_way(t, arm)
                if size < .5:
                    continue
                w = 2 * np.pi * (t * [2.0, -1.6, 2.4, -2.1][c] + c * .27)
                nrm = (.75 * np.sin(w), .62 * np.cos(w * .8 + arm), -1.0)
                P, (h, puff, nr, sz), uv = loose.sheet(np.array([(iris.CENTRE[0] + x - L.W / 2) * U, (L.H / 2 - iris.CENTRE[1] + y) * U, -400 - 900 * (1 - t)]),
                                                       size * U, nrm, w * .5 + c, .9 * np.sin(w * 1.3 + c))
                m = mats[arm * ROUND + c]
                st.grid("a", P + nr * ((h + puff) * sz)[..., None], m, uv)
                st.grid("b", (P + nr * ((h - puff) * sz)[..., None])[::-1], m, uv[::-1])
        out.append(straight(st.render("f", spp, scale, save=False)))
    return out, STREAM_BOX


# ---------------------------------------------------------------- the sheep
SHEEP_N = 34
SHEEP_BOX = (686, 118, 938, 262)
_FROM, _TOP, _TO = (912, 268), (S.MOON[0] + 2, S.MOON[1] - S.MOON[2] - 13), (706, 268)


def leap(p):
    """Its way over the moon: layer px, and which way it is tipped (radians, up is positive)."""
    x = _FROM[0] + (_TO[0] - _FROM[0]) * p
    q = (p - .5) * 2
    h = 1 - np.abs(q) ** 2.0
    y = _FROM[1] + (_TOP[1] - _FROM[1]) * h
    slope = np.arctan2((_FROM[1] - _TOP[1]) * -2 * q * 2, abs(_TO[0] - _FROM[0]))
    return x, y, slope * .62


def number(s):
    im = Image.new("RGB", (192, 144), tuple(int(v * 255) for v in K.oklch(.80, .13, 82)))
    d = ImageDraw.Draw(im)
    import sewing
    f = ImageFont.truetype(sewing.FONT, 118)
    w = d.textlength(s, font=f)
    d.text((96 - w / 2, 2), s, font=f, fill=tuple(int(v * 255) for v in K.oklch(.22, .07, 290)))
    for k in range(12):
        for e in (((k * 16 + 3, 7), (k * 16 + 12, 7)), ((k * 16 + 3, 137), (k * 16 + 12, 137))):
            d.line(e, fill=tuple(int(v * 255) for v in K.CREAM), width=5)
    return np.asarray(im, np.float32) / 255


def sheep_shape(st, p, x, y, tip, m):
    """A stuffed one, 24 px long, going to the left."""
    k = U * 1.16
    ca, sa = np.cos(tip), np.sin(tip)
    # model axes: x forward (left on the screen), y up, z toward the viewer; in px
    M = np.array([[-ca, sa, 0], [sa, ca, 0], [0, 0, -1.0]])
    st.turn = (M, np.array([(x - L.W / 2) * U, (L.H / 2 - y) * U, -300.0]))
    rng = np.random.default_rng(2)
    balls = [(a, b, c, r) for a, b, c, r in zip(rng.uniform(-9, 8, 26), rng.uniform(-4.2, 4.6, 26), rng.uniform(-4, 4, 26), rng.uniform(2.9, 4.4, 26))]

    def wool(P):
        d = None
        for a, b, c, r in balls:
            q = np.linalg.norm(P - np.array([a, b, c]) * k, axis=-1) - r * k
            d = q if d is None else sdf.melt(d, q, 1.1 * k)
        return d
    V, F = sdf.mesh(wool, np.array([-15, -10, -10.0]) * k, np.array([14, 11, 10.0]) * k, .62 * k)
    st.mesh("wool", V, F, m["wool"])
    head = lambda P: sdf.melt(sdf.capsule(P, np.array([11, 4.2, 0]) * k, np.array([16.0, 2.0, 0]) * k, 3.3 * k, 2.2 * k),
                              np.minimum(sdf.capsule(P, np.array([11, 6, -2]) * k, np.array([8.4, 5.2, -5.4]) * k, 1.2 * k, .8 * k),
                                         sdf.capsule(P, np.array([11, 6, 2]) * k, np.array([8.4, 5.2, 5.4]) * k, 1.2 * k, .8 * k)), .8 * k)     # noqa: E731
    V, F = sdf.mesh(head, np.array([5, -3, -8.0]) * k, np.array([20, 10, 8.0]) * k, .45 * k)
    st.mesh("head", V, F, m["dark"])
    for sz in (1,):                                              # the eye is a sleepy stitch
        q = np.linspace(-1, 1, 12)
        st.tube("lid", np.stack([13.2 + 1.1 * q, 4.0 - .7 * (1 - q * q), np.full(12, 3.15 - .15 * abs(1))], -1) * k * [1, 1, sz], .28 * k, m["cream"], 6)
    out = np.clip(1 - p * 1.0, 0, 1)
    for lx, front in ((7.5, True), (5.0, True), (-6.0, False), (-8.5, False)):
        far = lx in (5.0, -8.5)
        a = (1.05 - 1.55 * out if front else -1.25 * out - .05) + (.18 if far else -.05)      # front legs reach out as it comes down
        a = a if front else -(.95 - 1.1 * p) + (.15 if far else 0)
        z = (2.6 if not far else -2.6)
        a0 = np.array([lx, -4.5, z])
        a1 = a0 + 5.0 * np.array([np.sin(a), -np.cos(a), 0])
        a2 = a1 + 4.2 * np.array([np.sin(a * .6 - (.5 if front else -.2)), -np.cos(a * .6), 0])
        C = kit.spline(np.array([a0, a1, a2]) * k, 14)
        st.tube("leg", C, 1.25 * k, m["dark"], 10)
    tail = np.array([[-12.5, 2, 0], [-15, 3.6, 0], [-16.2, 3.0, 0]]) * k
    st.tube("tail", kit.spline(tail, 10), 1.6 * k, m["wool"], 10)
    # its number, sewn on
    u, v = np.meshgrid(np.linspace(-1, 1, 14), np.linspace(1, -1, 10))
    X, Y = u * 6.6 - 1.0, v * 4.9 + .2
    Z = 8.9 - .9 * u * u - .7 * v * v + .10 * np.sin(u * 5)
    P = np.stack([X, Y, Z], -1) * k
    st.grid("num", P[:, ::-1], m["num"], np.stack([(u + 1) / 2, (v + 1) / 2], -1))
    st.turn = None


def sheep(scale, spp, every=1):
    st = sky.stage("sheep", SHEEP_BOX)
    st.sun((0.55, 0.42, 0.78), (.65, .60, 1.0), 1.8, 12)
    m = dict(wool=kit.cloth("wool", K.oklch(.93, .025, 85), weave=1.0, scale=9, sheen=.7, mottling=.05), dark=kit.cloth("dark", K.oklch(.30, .07, 300), weave=.4, sheen=.5),
             cream=kit.plain("cream", K.CREAM), num=kit.cloth("num", img=kit.image("num", number("13")), weave=.15, sheen=.2, mottling=.02))
    out = []
    for f in range(0, SHEEP_N, every):
        st.clear()
        p = (f + .5) / SHEEP_N
        x, y, tip = leap(p)
        sheep_shape(st, p, x, y, tip, m)
        out.append(shadow(straight(st.render("f", spp, scale, save=False)), scale, 7, 9, 2.2, .42))
    return out, SHEEP_BOX


# ---------------------------------------------------------------- scissors and lids
SCISSOR_BOX = (1130, 132, 1354, 282)
OPEN = [3.0, 5.5, 8.5, 11.5, 14.5, 16.5, 17.5, 10.0]             # half the angle between the blades


def scissors(scale, spp, every=1):
    st = sky.stage("scissors", SCISSOR_BOX)
    out = []
    for d in OPEN[::every]:
        st.clear()
        sky.scissors(st, d)
        out.append(shadow(straight(st.render("f", spp, scale, save=False)), scale, 6, 9, 2.6, .5))
    return out, SCISSOR_BOX


LIDS_BOX = (S.EYE[0] - 200, S.EYE[1] - 90, S.EYE[0] + 200, S.EYE[1] + 90)
LIDS = [.62, .26, .0]                                            # how far it is still open


def lids(scale, spp, every=1):
    out = []
    C, R = np.meshgrid(LIDS_BOX[0] + (np.arange(int(400 * scale)) + .5) / scale, LIDS_BOX[1] + (np.arange(int(180 * scale)) + .5) / scale)
    ins, dist = S.opening(C, R)
    in_eye = np.clip(-dist * scale / 2 + .8, 0, 1) * np.clip((C - (S.EYE[0] - S.EYE[2] - 2)) / 3, 0, 1)
    for o in LIDS[::every]:
        st = sky.lids_stage(o)
        im = straight(st.render("f", spp, scale, save=False))
        # above the eye's edge only the lashes show: the lid itself slides under the cloth
        w = st.where("lid", scale)
        own = np.isin(w[..., 3], [k for k, n in st.names.items() if not n.startswith("lid")])       # rims and lashes show anywhere
        al = im[..., 3] * np.where(ndimage.binary_dilation(own), 1, in_eye)
        im = np.concatenate([im[..., :3], al[..., None]], -1)
        out.append(im)
    return out, LIDS_BOX


FILMS = dict(stream=stream, sheep=sheep, scissors=scissors, lids=lids)

if __name__ == "__main__":
    name, scale, spp = sys.argv[1], float(sys.argv[2]), int(sys.argv[3])
    every = int(sys.argv[4]) if len(sys.argv) > 4 else 1
    ims, box = FILMS[name](scale, spp, every)
    keep(name + ("" if every == 1 else "_t"), ims, box, scale)

"""Stand-ins: three cloth dolls for whoever stands on the road in a picture that is not the game's, and for the one far below.

    python3 puppets.py [spp] [who ...]    -> out/puppet_<who>.npz, out/puppets.png

In the game the characters are the game's own models. These are not copies of them: they are sewn from the same cloth as this
field (the hats' ruff, the hats' patches), as tall as the people they stand for. Every picture is the view of the field's own
camera with the feet at the picture's bottom middle.
"""
from __future__ import annotations

import math
import sys

import numpy as np
from PIL import Image

import colour as K
import hats
import kit
import layout as L

S = 6.0                                                         # texels a game px, on the road's middle line
AT = L.at(1152, 0)
BOX = (-34, -62, 34, 8)                                         # px round the feet
STEPS = 8                                                       # pictures of two steps


def turned(face):
    """The matrix that turns a doll built looking at the camera (-z) to a facing byte (0 south, 64 west, 128 north, 192 east)."""
    t = face / 256 * 2 * math.pi
    return np.array([[math.cos(t), 0, math.sin(t)], [0, 1, 0], [-math.sin(t), 0, math.cos(t)]])


def ball(c, rx, ry, rz, n=20, m=30):
    return hats.lens(c, rx, ry, rz, n, m)


def cap(st, name, at, R, crown, seed, hue=74, style="plain", lean=(-.35, .55), nod=0.0, about=None):
    """A pointed hat with a soft brim, turned up in front so that one sees the eyes from above, its tip fallen over; ``nod``
    turns it back about the point ``about`` (radians)."""
    n, sides = 80, 96
    a = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    rh = .44 * R
    P = np.zeros((n, sides, 3))
    q = np.linspace(0, 1, n)
    for i, s in enumerate(q):
        if s <= .36:
            k = 1 - s / .36
            rad = rh + (R - rh) * k * (1 + .05 * np.sin(2 * a + seed) + .03 * np.sin(5 * a))
            y = -.20 * R * k ** 1.6 * (1 + .30 * np.sin(2 * a + 2.2 + seed)) + .04 * R * k * np.sin(3 * a)
            y = y + .40 * R * k ** 1.7 * np.clip(-np.sin(a), 0, 1) ** 1.3
            P[i] = np.stack([rad * np.cos(a), y, rad * np.sin(a)], -1)
        else:
            k = (s - .36) / .64
            bend = np.clip((k - .38) / .62, 0, 1) ** 1.6
            rad = rh * ((1 - k) ** .82 * .98 + .02) * (1 + .05 * np.sin(2 * a + 3 * k))
            rad = rad * (1 + .09 * np.sin(k * 24 + 1.1 * np.sin(a)) * np.exp(-((k - .45) / .2) ** 2))
            P[i] = np.stack([rad * np.cos(a) + lean[0] * crown * (.1 * k + bend), crown * (k - .36 * bend) + 0 * a, rad * np.sin(a) + lean[1] * crown * bend], -1)
    c, s_ = math.cos(nod), math.sin(nod)
    o = np.asarray(at, float) if about is None else np.asarray(about, float)
    P = P + np.asarray(at, float) - o
    P = np.stack([P[..., 0], P[..., 1] * c - P[..., 2] * s_, P[..., 2] * c + P[..., 1] * s_], -1) + o
    rgb, fine = hats.cap_picture(style, hue, seed, 768, 576)
    mat = kit.cloth(f"{name}cap", img=kit.image(f"{name}cap", rgb), bump=kit.image(f"{name}capf", fine, False), weave=.3, scale=60, sheen=.4, mottling=.12)
    st.grid(f"{name}cap", P, mat, np.stack([np.repeat((a / (2 * np.pi))[None], n, 0), np.repeat(q[:, None], sides, 1)], -1), wrap=True)


def ruff(st, name, y, r, wide, mat):
    a, k = np.linspace(0, 2 * np.pi, 132, endpoint=False), np.linspace(0, 1, 12)[:, None]
    rr = r + k * wide * (1 + .12 * np.sin(a * 11)[None])
    yy = y - k ** 1.5 * .62 * wide + .20 * wide * k * np.sin(a * 11 + .8)[None]
    st.grid(f"{name}ruff", np.stack([rr * np.cos(a), yy + 0 * rr, rr * np.sin(a)], -1), mat, wrap=True)


def gown(st, name, prof, mat, folds=7, deep=.07, sway=0.0):
    """A coat turned from (radius, height) rows, with folds that open toward the hem; ``sway`` swings the hem forward and back."""
    a = np.linspace(0, 2 * np.pi, 110, endpoint=False)
    p = np.array(prof, float)
    t = np.linspace(0, 1, 60)
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    r, y = np.interp(t * s[-1], s, p[:, 0]), np.interp(t * s[-1], s, p[:, 1])
    k = (p[:, 1].max() - y) / np.ptp(p[:, 1])
    rad = r[:, None] * (1 + deep * k[:, None] * np.sin(folds * a + 1.3)[None])
    P = np.stack([rad * np.cos(a), np.repeat(y[:, None], 110, 1), rad * np.sin(a) + sway * k[:, None] ** 2], -1)
    st.grid(f"{name}gown", P, mat, wrap=True)


def face(st, name, c, r, eye, e, m, nod=0.0):
    """A dark head with two lights in it, turned back by ``nod``."""
    st.grid(f"{name}head", ball(c, *r), m["dark"], wrap=True)
    co, si = math.cos(nod), math.sin(nod)
    x, y, z = eye
    for g in (-1, 1):
        st.grid(f"{name}eye{g}", ball(c + np.array([g * x, y * co - z * si, z * co + y * si]), *e), m["eye"], wrap=True)


def limb(st, name, a, b, c, r0, r1, mat):
    t = np.linspace(0, 1, 16)[:, None]
    a, b, c = (np.asarray(v, float) for v in (a, b, c))
    st.tube(name, (1 - t) ** 2 * a + 2 * t * (1 - t) * b + t * t * c, np.linspace(r0, r1, 16), mat, 18)


def stuffs():
    o = K.oklch
    return dict(blue=kit.cloth("blue", o(.47, .12, 262), weave=.35, scale=60, sheen=.5), night=kit.cloth("night", o(.40, .07, 205), weave=.35, scale=60, sheen=.5),
                cream=kit.cloth("cream", o(.92, .035, 88), weave=.3, scale=60, sheen=.45), dark=kit.cloth("dark", o(.10, .03, 300), weave=.15, scale=60, sheen=.12),
                plum=kit.cloth("plum", o(.46, .09, 320), weave=.35, scale=60, sheen=.4), boot=kit.cloth("boot", o(.42, .07, 58), weave=.2, scale=60, sheen=.3),
                white=kit.cloth("white", o(.95, .012, 95), weave=.3, scale=60, sheen=.5), skin=kit.cloth("skin", o(.86, .05, 45), weave=.2, scale=60, sheen=.4),
                tongue=kit.plain("tongue", o(.68, .17, 8), .35, coat=.4), band=kit.cloth("band", o(.55, .12, 230), weave=.3, scale=60),
                eye=kit.glow("eye", o(.92, .15, 98), 5.0), bead=kit.plain("bead", o(.16, .02, 300), .15, coat=1.0),
                button=kit.plain("button", o(.80, .12, 80), .3, coat=.6), steel=kit.metal("steel", o(.86, .02, 250), .2, .1, .6))


def dreamer(st, m, w=None, up=0.0):
    """The small one: 350 to the hat's highest. ``w``: how far through two steps (None: standing), ``up``: looking up, 0..1."""
    s, bob = (0, 0) if w is None else (math.sin(2 * math.pi * w), 7 * abs(math.cos(2 * math.pi * w)))
    b = np.array([0, bob, 0])
    for g, k in ((-1, s), (1, -s)):
        f = np.array([g * 27, 15 + (0 if w is None else 14 * max(0, math.cos(2 * math.pi * w) * -g)), -44 * k])
        limb(st, f"leg{g}", (g * 24, 92 + bob, 0), (g * 27, 58, -26 * k - 6), f + [0, 10, 6], 21, 17, m["plum"])
        st.grid(f"boot{g}", ball(f + [0, 0, -8], 22, 17, 34), m["boot"], wrap=True)
        h = np.array([g * 74, 108 + bob, 40 * k - 14])
        limb(st, f"arm{g}", (g * 40, 178 + bob, 0), (g * 72, 156 + bob, 10 * k), h + [0, 14, 0], 23, 19, m["blue"])
        st.grid(f"cuff{g}", ball(h + [0, 12, 0], 21, 9, 21), m["cream"], wrap=True)
        st.grid(f"hand{g}", ball(h, 15, 16, 16), m["boot"], wrap=True)
    gown(st, "d", [(20, 204 + bob), (38, 196 + bob), (50, 172 + bob), (60, 138 + bob), (74, 100 + bob), (86, 72 + bob), (80, 68 + bob), (50, 78 + bob)], m["blue"], sway=-9 * s)
    for k, y in enumerate((158, 128, 99)):
        r = np.interp(y, [99, 138, 172], [77, 61, 51])
        st.grid(f"button{k}", ball((0, y + bob, -r - 1), 8.5, 8.5, 4), m["button"], wrap=True)
    ruff(st, "d", 206 + bob, 30, 40, m["cream"])
    c = np.array([0, 234.0, 0]) + b
    face(st, "d", c, (50, 47, 48), (20, -7, -45), (12, 16, 7), m, .52 * up)
    cap(st, "d", c + [0, 24, 6], 112, 132, 77, nod=.16 + .52 * up, about=c)


def mage(st, m, w=None, up=0.0):
    """The tall one among the hats: 480. The hat is the one that stands there when he does not."""
    for g in (-1, 1):
        st.grid(f"boot{g}", ball((g * 32, 16, -16), 26, 18, 38), m["boot"], wrap=True)
        h = np.array([g * 70, 168, -34])
        limb(st, f"arm{g}", (g * 46, 282, 0), (g * 84, 232, 2), h + [0, 16, 0], 27, 22, m["night"])
        st.grid(f"hand{g}", ball(h, 18, 20, 19), m["boot"], wrap=True)
    gown(st, "m", [(22, 312), (44, 302), (58, 270), (62, 220), (72, 140), (92, 40), (86, 34), (50, 44)], m["night"], folds=8, deep=.09)
    st.lathe("belt", [(64, 206), (69, 204), (69, 190), (65, 188)], (0, 0, 0), m["boot"], 60)
    st.grid("buckle", ball((0, 197, -69), 13, 11, 4), m["button"], wrap=True)
    ruff(st, "m", 316, 32, 50, m["cream"])
    c = np.array([0, 344.0, 0])
    face(st, "m", c, (54, 51, 52), (21, -7, -49), (12.5, 17, 7), m)
    cap(st, "m", c + [0, 26, 6], 146, 172, 22, lean=(.42, .30), nod=.17, about=c)


def cook(st, m, w=None, up=0.0):
    """Round, white, and hungry: 455."""
    for g in (-1, 1):
        st.grid(f"boot{g}", ball((g * 54, 16, -20), 36, 19, 46), m["boot"], wrap=True)
        h = np.array([g * 128, 150, -58])
        limb(st, f"arm{g}", (g * 72, 262, 0), (g * 150, 214, -6), h + [0, 14, 8], 34, 27, m["white"])
        st.grid(f"hand{g}", ball(h, 22, 22, 22), m["skin"], wrap=True)
    gown(st, "c", [(30, 300), (66, 286), (100, 246), (128, 190), (140, 130), (134, 74), (118, 34), (108, 30), (60, 44)], m["white"], folds=6, deep=.06)
    st.lathe("apron", [(131, 178), (136, 176), (144, 150), (143, 146)], (0, 0, 0), m["band"], 70)
    ruff(st, "c", 304, 44, 46, m["cream"])
    c = np.array([0, 338.0, 0])
    st.grid("head", ball(c, 70, 58, 64), m["skin"], wrap=True)
    for g in (-1, 1):
        st.grid(f"eye{g}", ball((g * 25, 358, -56), 8, 10, 6), m["bead"], wrap=True)
        st.grid(f"cheek{g}", ball((g * 42, 336, -48), 13, 9, 5), m["tongue"], wrap=True)
    t = np.linspace(0, 1, 18)[:, None]
    a, b, d = np.array([0, 312, -54.0]), np.array([0, 304, -104.0]), np.array([10, 214, -112.0])
    P = (1 - t) ** 2 * a + 2 * t * (1 - t) * b + t * t * d
    st.tube("tongue", P, 11 + 8 * np.sin(np.pi * np.clip(t[:, 0] * .8 + .1, 0, 1)) - 6 * (t[:, 0] > .93), m["tongue"], 20)
    st.lathe("hatband", [(50, 372), (54, 374), (54, 398), (50, 400)], (0, 0, 6), m["band"], 60)
    a = np.linspace(0, 2 * np.pi, 90, endpoint=False)
    pr = np.array([(50, 396), (66, 402), (80, 418), (78, 440), (56, 454), (2, 458)], float)
    q = np.linspace(0, len(pr) - 1, 36)
    r, y = np.interp(q, range(len(pr)), pr[:, 0]), np.interp(q, range(len(pr)), pr[:, 1])
    st.grid("puff", np.stack([r[:, None] * (1 + .07 * np.sin(9 * a))[None] * np.cos(a), np.repeat(y[:, None], 90, 1), r[:, None] * (1 + .07 * np.sin(9 * a))[None] * np.sin(a) + 6], -1),
            m["white"], wrap=True)
    x, z = 128, -60                                              # a fork as long as an arm
    st.tube("fork", np.array([[x, 60, z], [x, 300, z]], float), 5, m["steel"], 12)
    for g in (-1, 0, 1):
        st.tube(f"tine{g}", np.array([[x, 296, z], [x + g * 14, 312, z], [x + g * 14, 356, z]], float), 3.4, m["steel"], 10)


#          who       builder   facings, each with the steps it is needed in: "w" two steps, "s" standing, "u" looking up
DOLLS = dict(dreamer=(dreamer, {204: "wsu", 52: "ws", 0: "swu", 128: "suw", 224: "sw", 160: "suw", 32: "suw", 96: "sw", 164: "s"}),
             mage=(mage, {24: "s", 52: "s", 204: "s"}),
             cook=(cook, {206: "s", 52: "s", 24: "s"}))


def shoot(st, build, face, w, up, spp):
    st.clear()
    st.turn = (turned(face), AT)
    build(st, st.stuff, w, up)
    st.turn = None
    c, r, _ = (float(v) for v in L.canvas(*AT))
    box = (int(c) + BOX[0], int(r) + BOX[1], int(c) + BOX[2], int(r) + BOX[3])
    a = st.render("puppet", spp, S, box=box, save=False)
    al = a[..., 3:4].clip(0, 1)
    rgb = K.to_srgb((a[..., :3] / np.maximum(al, 1e-3)).clip(0, 1))
    return (np.concatenate([rgb, al], -1).clip(0, 1) * 255 + .5).astype(np.uint8), (c - box[0], r - box[1])


def stage():
    st = kit.Stage("puppets")
    st.sky((.60, .58, .88), (.34, .34, .46), .62)
    st.sun((-0.62, 0.70, -0.62), (1.0, .93, .82), 3.0, 6)
    st.sun((0.60, 0.42, 0.80), (1.0, .55, .88), 2.2, 12)
    st.stuff = stuffs()
    return st


if __name__ == "__main__":
    spp = int(sys.argv[1]) if len(sys.argv) > 1 else 24
    who = sys.argv[2:] or list(DOLLS)
    st = stage()
    sheet = []
    for n in who:
        build, faces = DOLLS[n]
        out, row = {}, []
        for f, kinds in faces.items():
            for k in kinds:
                for i in range(STEPS if k == "w" else 1):
                    a, foot = shoot(st, build, f, i / STEPS if k == "w" else None, 1.0 if k == "u" else 0.0, spp)
                    out[f"{k}{f}" + (f"_{i}" if k == "w" else "")] = a
                    row.append(a)
        np.savez_compressed(L.OUT / f"puppet_{n}.npz", foot=np.array(foot), scale=S, **out)
        print(n, len(row), row[0].shape, flush=True)
        while len(row) % 12:
            row.append(np.zeros_like(row[0]))
        sheet += [np.hstack(row[k:k + 12]) for k in range(0, len(row), 12)]
    a = np.vstack(sheet).astype(np.float32) / 255
    g = np.array([.40, .36, .52], np.float32)
    Image.fromarray(((a[..., :3] * a[..., 3:] + g * (1 - a[..., 3:])) * 255).astype(np.uint8)).save(L.OUT / "puppets.png")

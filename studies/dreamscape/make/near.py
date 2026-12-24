"""What is nearer than the road: out of focus, at the window's edges, and it slides past faster than the road does.

    python3 near.py [spp]      -> out/near.npz (float32 pictures, straight alpha), out/near.json (where), out/near.png

Whoever looks at all this lies in a bed too. At both ends of the walk their own foot rail stands in the lower corners and their
own lashes hang into the picture, a little lower at the end. Halfway something in a hat looks up over the lower edge; it does not
look at the road. A few pins are so near that only their light is left.

These layers go along with the view's way up and down (parallax [near, 1]), so each keeps its height in the window; across it
runs ahead of the road.
"""
from __future__ import annotations

import json
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

import colour as K
import engine as E
import kit
import layout as L

F = L.FOLLOW["near"]
S = 1.5                                                         # texels a game px: they are blurred
MID = (L.W / 2, L.H / 2)
U = L.PX


def place(col, x, y):
    """The canvas place of what shall stand at (x, y) of the window when the dreamer is at ``col``."""
    left, _ = E.view_for(col)
    l0, t0 = L.rest()
    return x + left - (left - l0) * F, y + t0


def soft(a, sigma):
    """Out of focus: associated alpha in, straight alpha out."""
    s = sigma * S
    p = np.stack([ndimage.gaussian_filter(a[..., k], s, mode="constant") for k in range(4)], -1)
    al = p[..., 3:4]
    return np.concatenate([np.where(al > 1e-4, p[..., :3] / np.maximum(al, 1e-4), 0), al], -1).astype(np.float32).clip(0, 1)


def stage(name, x0, y0, x1, y1):
    """A flat camera that shows px x0..x1 across and y0..y1 down, 0,0 in the canvas's middle."""
    st = kit.Stage(name)
    st.flat_camera(MID[0] + x0, MID[1] + y0, MID[0] + x1, MID[1] + y1, pitch=0.0)
    return st


def display(a):
    """A render (linear, associated) -> sRGB values, still associated."""
    al = a[..., 3:4].clip(0, 1)
    return np.concatenate([K.to_srgb((a[..., :3] / np.maximum(al, 1e-4)).clip(0, 1)) * al, al], -1)


# ---------------------------------------------------------------- the foot rail
RAIL = (-212, -66, 212, 30)                                     # px round the window's lower edge (row 224 is 0)


def turn_sky(st):
    """The kit's sky mirrors its bright end from below (from a bright quilt, that is right). Here the light comes from above."""
    for n in st.world.node_tree.nodes:
        if n.type == "MAPPING":
            n.inputs["Rotation"].default_value = (0, -np.pi / 2, 0)


def rail(lit, spp):
    st = stage("rail", *RAIL)
    if lit:
        st.sky((.40, .30, .50), (.10, .07, .14), .5, 1.6)
        st.area((-20 * U, 260 * U, 40 * U), (0, -10 * U, 0), 300 * U, (1.0, .66, .32), 5200)
    else:
        st.sky((.34, .34, .62), (.08, .07, .16), .5, 1.6)
        st.area((-120 * U, 260 * U, 40 * U), (0, -10 * U, 0), 300 * U, (.60, .66, 1.0), 3600)
        st.area((160 * U, 120 * U, 260 * U), (100, -10 * U, 0), 120 * U, (1.0, .45, .75), 900)
    turn_sky(st)
    brass = kit.metal("brass", K.oklch(.80, .125, 84), .22, .0, .45)
    for sg in (-1, 1):
        x = sg * 183 * U
        t = np.linspace(0, np.pi, 40)
        r = 17.5 * U
        ball = [(r * np.sin(v), -36 * U + r * np.cos(v)) for v in t]
        neck = [(5 * U, -54 * U), (9.5 * U, -56 * U), (9.5 * U, -59 * U), (6 * U, -61 * U), (6 * U, -66 * U), (11 * U, -69 * U), (11 * U, -73 * U), (7 * U, -76 * U), (7 * U, -130 * U)]
        prof = [(a, y + 72 * U) for a, y in ball[:-2] + neck]
        st.lathe(f"post{sg}", prof, (x, 0, 0), brass, 72)
        # the bow between the two posts hangs through: only its ends are in the picture
        q = np.linspace(0, 1, 40)
        bx = x - sg * q * 120 * U
        by = (2 - 62 * q ** .8) * U
        st.tube(f"bow{sg}", np.stack([bx, by, 0 * q - 6 * U], -1), 5.2 * U, brass, 20)
        st.tube(f"rod{sg}", np.stack([x - sg * np.array([26, 26.0]) * U, np.array([-4, -60.0]) * U, [0, 0]], -1), 3.0 * U, brass, 16)
    a = display(st.render("rail", spp, S, save=False))
    a[..., :3] *= .78 if lit else .66
    return soft(a, 2.3)


# ---------------------------------------------------------------- the lashes
LASH = (640, 24, 84)                                            # how wide, how much of it above the window's edge, how much below


def lashes(low, seed):
    """The upper lid of whoever is looking: a dark rim, bent like a brow, and its lashes. ``low``: how far it hangs down. It is as
    wide as the window and runs out to nothing beyond it, so no end of it is ever seen when it slides away."""
    w, over, below = LASH
    h = over + below
    q = 4
    k = S * q / 2
    im = Image.new("L", (int(w * k), int(h * k)), 0)
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(seed)

    def rim(x):
        v = np.abs(x - w / 2) / 199.0
        out = np.clip((v - 1.0) / .52, 0, 1)
        return over + (low + 20 * np.minimum(v, 1.15) ** 2.2) * (1 - out * out * (3 - 2 * out)) - (over + 6) * out
    x = np.linspace(0, w, 220)
    d.polygon([(a * k, b * k) for a, b in zip(x, rim(x))] + [(w * k, -20), (0, -20)], fill=255)
    n = 44
    for j in range(n):
        px = (j + .5 + rng.uniform(-.25, .25)) / n * w
        v = (px - w / 2) / 199.0
        py = float(rim(px)) - 3
        ln = (24 + 11 * min(abs(v), 1.2)) * rng.uniform(.8, 1.15)
        t = np.linspace(0, 1, 14)
        lx = px + v * ln * (.35 * t + .75 * t ** 2) + rng.uniform(-3, 3) * t
        ly = py + ln * (t - .30 * t ** 2.4)
        for a, s, e in zip(t[:-1], zip(lx[:-1], ly[:-1]), zip(lx[1:], ly[1:])):
            r = (2.9 * (1 - a) ** .8 + .5) * k / 2
            d.line([(s[0] * k, s[1] * k), (e[0] * k, e[1] * k)], fill=255, width=max(1, int(r * 2)))
            d.ellipse((e[0] * k - r, e[1] * k - r, e[0] * k + r, e[1] * k + r), fill=255)
    al = np.asarray(im.resize((int(w * S), int(h * S)), Image.BOX), np.float32) / 255 * .90
    col = np.array(K.oklch(.17, .07, 300), np.float32)
    a = np.concatenate([col * al[..., None], al[..., None]], -1)
    a = np.pad(a, ((40, 0), (0, 0), (0, 0)), mode="edge")         # nothing ends at the picture's upper edge
    return soft(a, 1.9)[40:]


# ---------------------------------------------------------------- somebody in a hat
HAT = (-110, -62, 110, 72)                                      # px round the middle of its brim


def hat(spp):
    """The one in the hat, and a patch of it with the eyes shut, to blink with. It blinks in both nights: it is the one that never
    sleeps, for it does not look at the road but at whoever looks at all this."""
    import bpy
    import hats
    st = stage("nearhat", *HAT)
    st.sky((.30, .42, .62), (.06, .10, .16), .45, 1.2)
    st.area((60 * U, 160 * U, 320 * U), (0, 0, 0), 240 * U, (.42, .74, 1.0), 5200)            # the road's light, behind it
    st.area((-220 * U, 60 * U, -160 * U), (0, 0, 0), 160 * U, (.75, .45, 1.0), 900)
    h = (1152, 0, 470, 400, 128, 300, "patch", (.42, -.10), True)
    share, hats.brim_height = hats.brim_height, lambda h: .61 * h[2]          # more face, less hat
    c = hats.foot(h)
    m = hats.materials()
    m["eye"] = kit.glow("eye", K.oklch(.90, .17, 98), 7.0)
    k = 98 * U / 400.0
    st.turn = (np.eye(3) * k, np.array([0, -hats.brim_height(h) * k, 0]) - c * k)
    hats.hat(st, h, 31, m)
    st.turn, hats.brim_height = None, share
    a = soft(display(st.render("nearhat", spp, S, save=False)), 1.5)
    for ob in [o for o in bpy.data.objects if o.name.startswith("eye")]:
        bpy.data.objects.remove(ob)
    b = soft(display(st.render("nearhat", spp, S, save=False)), 1.5)
    new = np.abs(a[..., :3] - b[..., :3]).max(-1) * (b[..., 3] > .98) > .02
    b[..., 3] = np.clip(ndimage.gaussian_filter(ndimage.binary_dilation(new, iterations=4).astype(np.float32), 1.5) * 1.3, 0, 1)
    return a, b


# ---------------------------------------------------------------- the light of pins that are too near
#        x     y    radius  hue   how bright        (px of the window when the dreamer is at column PINS_AT)
PINS_AT = 1250
DISCS = [(30, 206, 17, 340, .34), (86, 217, 24, 196, .30), (150, 211, 13, 84, .36), (262, 219, 27, 60, .26), (322, 204, 15, 320, .34),
         (366, 214, 21, 205, .28), (214, 226, 16, 350, .30), (404, 224, 18, 90, .30)]


def discs():
    """Light only (it is added): every disc even and a little brighter at its rim, as a lens makes them."""
    x0, y0 = -10, 166
    w, h = 450, 58
    C, R = np.meshgrid(x0 + (np.arange(int(w * S)) + .5) / S, y0 + (np.arange(int(h * S)) + .5) / S)
    out = np.zeros(C.shape + (3,), np.float32)
    for x, y, r, hue, q in DISCS:
        d = np.hypot(C - x, R - y)
        m = np.clip((r - d) / 1.6 + .5, 0, 1)
        out += (m * (.62 + .38 * (d / r).clip(0, 1) ** 6) * q)[..., None] * np.array(K.oklch(.80, .16, hue), np.float32)
    edge = np.clip((R - y0) / 6, 0, 1) * np.clip((C - x0) / 6, 0, 1) * np.clip((x0 + w - C) / 6, 0, 1)
    return (out * edge[..., None]).clip(0, 1), (x0, y0, w, h)


# ---------------------------------------------------------------- all of it
def build(spp=48):
    out, row = {}, []

    def add(name, im, x, y, **kw):
        out[name] = im
        row.append(dict(name=name, x=round(float(x), 2), y=round(float(y), 2), w=im.shape[1] / S, h=im.shape[0] / S, **kw))
    for name, lit, col, low in (("first", True, 100, 2), ("last", False, 2200, 9)):
        im = rail(lit, spp)
        x, y = place(col, L.WINDOW[0] / 2 + RAIL[0], 224 + RAIL[1])
        add(f"rail_{name}", im, x, y)
        im = lashes(low, 5 if lit else 8)
        x, y = place(col, L.WINDOW[0] / 2 - LASH[0] / 2, -LASH[1])
        add(f"lash_{name}", im, x, y)
    x, y = place(876, 226 + HAT[0], 181 + HAT[1])               # a little to the right of whoever has come to look at it
    for name, im in zip(("hat", "hat_shut"), hat(spp)):
        add(name, im, x, y)
    im, (x0, y0, w, h) = discs()
    x, y = place(PINS_AT, x0, y0)
    add("discs", im, x, y, add=True)
    np.savez(L.OUT / "near.npz", **out)
    json.dump(row, open(L.OUT / "near.json", "w"), indent=1)
    return out, row


if __name__ == "__main__":
    out, row = build(int(sys.argv[1]) if len(sys.argv) > 1 else 48)
    w = max(a.shape[1] for a in out.values())
    ims = []
    for n, a in out.items():
        g = np.array([.42, .36, .55], np.float32)
        q = g * .5 + a if a.shape[-1] == 3 else a[..., :3] * a[..., 3:] + g * (1 - a[..., 3:])
        ims.append(np.pad(q, ((2, 2), (0, w - a.shape[1]), (0, 0))))
        print(n, a.shape, f"{a.nbytes / 4e6:.2f} MB")
    E.save(np.concatenate(ims), L.OUT / "near.png")

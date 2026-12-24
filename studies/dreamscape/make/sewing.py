"""The sewing things: a needle as tall as a tower, spools, a thimble full of night, buttons, pins that glow, a tape measure."""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import colour as K
import kit
import layout as L
import sdf

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"

# the needle: where it enters the quilt, where its eye is
NEEDLE_FOOT = L.at(1206, 430, -60)
NEEDLE_TOP = L.at(1128, 520, 1190)
#         col    T    tall  r    hue  (thread)
SPOOLS = [(1034, 455, 600, 215, 338), (1304, 500, 720, 235, 300)]
FALLEN = (1092, -470, 300, 118, 88)                        # the one on its side: col, T, long, r, hue
THIMBLE = (1262, -395, 330, 165)
#          col    T    r    hue
BUTTONS = [(1086, 60, 165, 88), (1160, -235, 120, 338), (1322, 95, 145, 210), (1010, -300, 95, 60)]
#        col    T   tall  r   hue
PINS = [(1352, 455, 560, 60, 48), (1376, 520, 800, 74, 205), (1398, 430, 460, 54, 330), (1424, 500, 690, 66, 88), (1448, 420, 520, 58, 300),
        (1330, 560, 900, 70, 335), (1216, -520, 330, 44, 205), (1336, -515, 300, 42, 48), (1440, -470, 310, 42, 330)]
#        points of the tape's line: col, T, up; and how far it is turned over
TAPE = [(1000, 640, 40, 0), (1052, 600, 210, .10), (1105, 575, 330, .30), (1160, 600, 260, .55), (1215, 575, 330, .85), (1262, 600, 210, 1.0),
        (1330, 640, 60, 1.0)]


def unit(v):
    return np.asarray(v, float) / np.linalg.norm(v)


def needle(st):
    ax = unit(NEEDLE_TOP - NEEDLE_FOOT)
    ln = np.linalg.norm(NEEDLE_TOP - NEEDLE_FOOT)
    side = unit(np.cross(ax, [0, 0, 1.0]))
    steel = kit.metal("steel", K.oklch(.86, .02, 250), .16, .10, .72)
    t = np.linspace(0, 1, 90)
    r = 13 + 21 * t ** .8
    st.tube("needle", NEEDLE_FOOT + ax * (ln * (t * .82))[:, None], r, steel, 28, ends=False)
    # the head, with its eye cut through (one looks through it from the front)
    c = NEEDLE_FOOT + ax * ln * .9

    def f(P):
        d = P - c
        u, s, w = d @ ax, d @ side, d @ np.cross(ax, side)
        k = np.clip(np.abs(u) / (ln * .115), 0, 1)
        body = np.hypot(s / (1 + .55 * (1 - k ** 2)), w) - (33.0 - 14 * np.clip((u / (ln * .1)), 0, 1) ** 2)
        body = np.maximum(body, np.abs(u) - ln * .105)
        slot = np.hypot(np.maximum(np.abs(u - 6) - 82, 0), s) - 19.0
        return np.maximum(body, -slot)
    P, F = sdf.mesh(f, c - 190, c + 190, 5.0)
    st.mesh("needlehead", P, F, steel)


def eye_of_needle():
    ax = unit(NEEDLE_TOP - NEEDLE_FOOT)
    return NEEDLE_FOOT + ax * np.linalg.norm(NEEDLE_TOP - NEEDLE_FOOT) * .9


def thread_cloth(name, hue, L0=.60, C0=.17):
    """Thread wound round and round: fine ridges in the picture and in the relief."""
    h, w = 1024, 256
    v = (np.arange(h) + .5) / h
    u = (np.arange(w) + .5) / w
    V, U = np.meshgrid(v, u, indexing="ij")
    n = 34
    L0 = L0 + .19 * np.exp(-((hue - 90) / 34.0) ** 2)            # yellow is only yellow when it is light
    f = (V * n + U * 1.0) % 1
    rng = np.random.default_rng(int(hue))
    tone = rng.uniform(-.05, .05, n + 2)[np.floor(V * n + U).astype(int)]
    ridge = np.sin(f * np.pi) ** .7
    fib = .5 + .5 * np.sin(U * 6.283 * 60 + V * n * 9)
    rgb = K.oklch(np.clip(L0 + tone + .05 * (fib - .5), 0, 1), np.full(U.shape, C0), hue + tone * 160) * (.45 + .55 * ridge)[..., None]
    return kit.cloth(name, img=kit.image(name, rgb), bump=kit.image(name + "f", ridge * .8 + fib * .2, False), weave=.1, sheen=.6, rough=.6, mottling=.05)


def spool(st, name, base, axis, tall, r, hue, wood):
    ax = unit(axis)
    f = tall * .13
    fl = [(0, tall), (r * .22, tall), (r * .24, tall - 6), (r * .90, tall - 6), (r * .98, tall - 16), (r, tall - f * .5), (r * .95, tall - f), (r * .5, tall - f - 14)]
    fb = [(r * .5, f + 14), (r * .95, f), (r, f * .5), (r * .98, 12), (r * .90, 0), (0, 0)]
    st.lathe(name + "top", fl, base, wood, 72, axis)
    st.lathe(name + "bot", fb, base, wood, 72, axis)
    # the hole through the middle
    st.lathe(name + "hole", [(0, tall + 1.5), (r * .17, tall + 1.5)], base, kit.plain(name + "dark", (.05, .03, .06), .9), 32, axis)
    q = np.linspace(0, 1, 80)
    belly = r * (.74 + .07 * np.sin(q * np.pi))
    ph = q * 34 * 2 * np.pi
    pr = [(b + 3.2 * np.sin(p), f + (tall - 2 * f) * (1 - k)) for b, p, k in zip(belly, ph, q)]
    st.lathe(name + "thread", pr, base, thread_cloth(name, hue), 72, axis)
    return base + ax * tall


def button(st, name, c, r, hue, k=0):
    pr = [(0, 14), (r * .60, 14), (r * .70, 17), (r * .78, 27), (r * .88, 31), (r * .97, 24), (r, 12), (r * .97, 2), (r * .9, 0)]
    st.lathe(name, pr, c, kit.plain(name, K.oklch(.70, .15, hue), .22, spec=.6, coat=.6, sss=.12), 72)
    dark = kit.plain(name + "h", K.oklch(.14, .04, 300), .9)
    th = kit.cloth(name + "t", K.oklch(.90, .05, 95), weave=.3)
    off = r * .23
    for a in range(4):
        an = np.pi / 4 + a * np.pi / 2 + k
        p = np.asarray(c) + [off * 1.35 * np.cos(an), 14.6, off * 1.35 * np.sin(an)]
        st.lathe(f"{name}h{a}", [(0, .4), (r * .125, .4), (r * .135, 0)], p, dark, 24)
    for a in range(2):
        an = np.pi / 4 + a * np.pi / 2 + k
        d = np.array([np.cos(an), 0, np.sin(an)]) * off * 1.35
        t = np.linspace(-1, 1, 24)[:, None]
        for s in (-1, 1):
            st.tube(f"{name}t{a}{s}", np.asarray(c) + d * t + [0, 16, 0] + np.array([0, 13.0, 0]) * np.sqrt(np.clip(1 - t ** 2, 0, 1)) +
                    np.cross(d / off, [0, 1, 0]) * s * 4.4, 4.6, th, 8)


def thimble(st):
    col, T, tall, r = THIMBLE
    c = L.at(col, T, 4)
    pr = [(r * .84, tall - 3), (r * 1.06, tall - 4), (r * 1.10, tall - 14), (r * 1.06, tall - 26), (r * .985, tall - 32), (r * .93, tall * .5), (r * .82, 40), (r * .66, 12), (r * .4, 2), (0, 0)]
    h, w = 512, 1024
    y, x = np.mgrid[0:h, 0:w]
    row = np.floor(y / 26.0)
    dx, dy = ((x + 13 * (row % 2)) % 26) - 13, (y % 26) - 13
    dim = np.clip(1 - np.hypot(dx, dy) / 8.5, 0, 1)
    dim = dim * ((y > 110) & (y < 470))
    m = kit.metal("silver", K.oklch(.88, .02, 260), .22, .12, .6)
    nt = m.node_tree
    tc, tex, bp = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeBump")
    tex.image = kit.image("dimples", 1 - dim, False)
    bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = 1.0, .08
    nt.links.new(tc.outputs["UV"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])
    st.lathe("thimble", pr, c, m, 96)
    st.lathe("thimblein", [(r * .90, tall - 64), (r * .92, tall - 30), (r * .96, tall - 3), (r * 1.0, tall - 3)], c, kit.metal("silverin", K.oklch(.60, .04, 280), .35), 96)
    # what is in it: a night with stars, right up to the brim
    n = 512
    y, x = np.mgrid[0:n, 0:n] / (n - 1.0) * 2 - 1
    rr, a = np.hypot(x, y), np.arctan2(y, x)
    sw = np.sin(a * 2 + rr * 9 + kit.vnoise(np.stack([x, y], -1) * 1.3, 8, 4) * 2.2)
    rgb = K.oklch(np.clip(.26 + .20 * np.clip(sw, 0, 1) ** 2 + .10 * (1 - rr), 0, 1), .16, 268 + 50 * sw)
    rng = np.random.default_rng(12)
    for k in range(46):
        q, t = np.sqrt(rng.uniform(0, .9)), rng.uniform(0, 6.283)
        d = np.hypot(x - q * np.cos(t), y - q * np.sin(t))
        rgb = np.maximum(rgb, (np.clip(1 - d / rng.uniform(.014, .034), 0, 1) ** .6)[..., None] * np.array([1, .97, .86]))
    g = kit.Nodes("night")
    tc, tex = g.add("TexCoord"), g.add("TexImage", image=kit.image("nightsky", rgb))
    g.link(tc.outputs["UV"], tex.inputs["Vector"])
    g.link(tex.outputs["Color"], g.b.inputs["Base Color"])
    g.link(tex.outputs["Color"], g.b.inputs["Emission Color"])
    g.set(Emission_Strength=1.7, Roughness=.05, Coat_Weight=.8)
    q = np.linspace(0, 1, 24)
    a = np.linspace(0, 2 * np.pi, 64, endpoint=False)
    R = r * .93
    P = np.stack([np.stack([k * R * np.cos(a), np.full(64, tall - 40.0) + 5 * np.sin(k * 15), k * R * np.sin(a)], -1) for k in q]) + c
    uv = np.stack([np.stack([.5 + .5 * k * np.cos(a), .5 + .5 * k * np.sin(a)], -1) for k in q])
    F = []
    idx = np.arange(24 * 64).reshape(24, 64)
    nx = np.roll(idx, -1, 1)
    F = np.stack([idx[:-1].ravel(), nx[:-1].ravel(), nx[1:].ravel(), idx[1:].ravel()], 1)
    st.mesh("night", P.reshape(-1, 3), F[:, ::-1], g.m, uv.reshape(-1, 2))
    st.point(c + [0, tall + 60, 0], (.45, .55, 1.0), 1.1, 90)


def pins(st):
    steel = kit.metal("pinsteel", K.oklch(.85, .02, 250), .2, .1, .7)
    for k, (col, T, tall, r, hue) in enumerate(PINS):
        rng = np.random.default_rng(40 + k)
        lean = rng.uniform(-.10, .10)
        p0, p1 = L.at(col, T, -30), L.at(col, T, tall - r) + np.array([lean * tall, 0, rng.uniform(-.05, .05) * tall])
        st.tube(f"pin{k}", np.linspace(p0, p1, 12), 9.5, steel, 12)
        n = kit.Nodes(f"head{k}")
        c = K.oklch(.72, .17, hue)
        n.set(Base_Color=kit.rgba(c), Roughness=.05, Transmission_Weight=.55, IOR=1.4, Coat_Weight=1.0, Emission_Color=kit.rgba(c), Emission_Strength=.75)
        st.lathe(f"pinhead{k}", [(r * np.sin(t), r * np.cos(t)) for t in np.linspace(0.001, np.pi - .001, 28)], p1 + [0, r * .8, 0], n.m, 40)
        st.lathe(f"pincollar{k}", [(8, 16), (15, 12), (16, 0), (8, -6)], p1 - [0, r * .12, 0], steel, 20)
        st.point(p1 + [0, r * .8, -r * 1.5], tuple(c), .30 * (r / 60) ** 2, r * .7)


def pin_heads():
    out = []
    for k, (col, T, tall, r, hue) in enumerate(PINS):
        rng = np.random.default_rng(40 + k)
        lean = rng.uniform(-.10, .10)
        p1 = L.at(col, T, tall - r) + np.array([lean * tall, 0, rng.uniform(-.05, .05) * tall])
        out.append((p1 + [0, r * .8, 0], r, hue))
    return out


def tape(st):
    """It counts up to thirteen and then goes on being thirteen. Half-way it turns itself over."""
    pts = np.array([L.at(c, T, u) for c, T, u, _ in TAPE])
    C = kit.spline(pts, 260)
    turn = np.interp(np.linspace(0, 1, 260), np.linspace(0, 1, len(TAPE)), [t[3] for t in TAPE]) * np.pi
    turn = turn + .16 * np.sin(np.linspace(0, 14, 260))
    ln = np.linalg.norm(np.diff(C, axis=0), axis=1).sum()
    wide = 118.0
    n = int(ln / 128)
    ph = 118
    pw = ph * 128 // 118
    img = Image.new("RGB", (pw * n, ph), tuple(int(v * 255) for v in K.oklch(.90, .09, 98)))
    d = ImageDraw.Draw(img)
    big = ImageFont.truetype(FONT, 78)
    ink = tuple(int(v * 255) for v in K.oklch(.25, .06, 290))
    for k in range(n):
        s = str(min(13, 9 + k))
        w = d.textlength(s, font=big)
        d.text((pw * k + pw * .54 - w / 2, 14), s, font=big, fill=ink)
        for q in range(8):
            d.line([(pw * k + q * pw / 8, 0), (pw * k + q * pw / 8, 40 if q == 0 else 24 if q == 4 else 14)], fill=ink, width=5 if q == 0 else 3)
    a = np.asarray(img, np.float32) / 255
    m = kit.cloth("tape", img=kit.image("tape", np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize((pw * n * 2, ph * 2), Image.LANCZOS), np.float32) / 255),
                  weave=.18, sheen=.1, mottling=.05, rough=.6)
    T = np.gradient(C, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    up = np.array([0, 1.0, 0]) - T * T[:, 1:2]
    up /= np.linalg.norm(up, axis=1, keepdims=True)
    sd = np.cross(T, up)
    w = up * np.cos(turn)[:, None] + sd * np.sin(turn)[:, None]
    v = np.linspace(.5, -.5, 9)
    P = C[None] + w[None] * (v * wide)[:, None, None]
    uv = np.stack(np.meshgrid(np.linspace(0, 1, 260), np.linspace(1, 0, 9)), -1)
    st.grid("tape", P, m, uv)


def build(st):
    wood = kit.wood("spoolwood", K.oklch(.82, .085, 74), K.oklch(.70, .09, 64), .8, 1)
    needle(st)
    for k, (col, T, tall, r, hue) in enumerate(SPOOLS):
        spool(st, f"spool{k}", L.at(col, T, 0), (0, 1, 0), tall, r, hue, wood)
    col, T, ln, r, hue = FALLEN
    c = L.at(col, T, r)
    spool(st, "spool9", c - np.array([ln / 2 * .97, 0, -ln / 2 * .22]), (.97, 0, -.22), ln, r, hue, wood)
    for k, (col, T, r, hue) in enumerate(BUTTONS):
        button(st, f"button{k}", L.at(col, T, 8), r, hue, k * .5)
    thimble(st)
    pins(st)
    tape(st)

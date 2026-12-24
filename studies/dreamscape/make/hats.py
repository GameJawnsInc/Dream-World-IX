"""The hat patch: mushrooms whose caps are pointed hats and whose rings are collars. Something looks out from under them."""
from __future__ import annotations

import math

import numpy as np

import colour as K
import kit
import layout as L

#        col    T     tall  brim  stem  hue  style      lean  eyes   (T: from the road's middle, back positive)
HATS = [(536, 560, 860, 330, 74, 66, "spiral", (-.30, .10), True),
        (648, 705, 1090, 430, 92, 84, "patch", (.34, .05), True),
        (764, 520, 760, 290, 66, 330, "dots", (-.22, -.1), False),
        (872, 620, 980, 385, 84, 58, "spiral", (.30, .10), True),
        (590, -520, 560, 235, 52, 300, "patch", (.25, -.1), True),
        (806, -560, 640, 262, 58, 80, "dots", (-.28, -.05), True),
        (706, 40, 330, 140, 32, 48, "spiral", (.2, 0), False),
        (944, -420, 430, 180, 42, 318, "spiral", (.24, 0), False),
        (492, 235, 300, 128, 28, 320, "dots", (-.2, 0), False),
        (955, 420, 380, 158, 36, 72, "patch", (-.25, 0), False),
        (560, 330, 210, 92, 20, 84, "dots", (.2, 0), False),
        (690, 470, 250, 104, 24, 340, "patch", (-.2, 0), False),
        (728, 300, 160, 72, 17, 62, "spiral", (.2, 0), False),
        (820, 350, 230, 98, 22, 84, "dots", (.15, 0), False),
        (905, 380, 180, 80, 18, 300, "spiral", (-.2, 0), False),
        (628, -360, 200, 88, 20, 70, "spiral", (-.15, 0), False),
        (846, -395, 240, 100, 23, 56, "patch", (.2, 0), False),
        (548, -430, 150, 66, 15, 88, "dots", (.1, 0), False),
        (772, -420, 140, 62, 14, 330, "spiral", (.1, 0), False),
        (470, -300, 190, 84, 19, 76, "spiral", (.2, 0), False),
        (978, -120, 170, 74, 17, 64, "dots", (.1, 0), False)]
# Where somebody stands who says good morning to them. In the night when all is asleep nobody stands there, and one hat more grows:
# final.py draws it by itself, floor.py keeps the ground under it apart, so that it can be closed.
MAGE = (796, 140, 430, 176, 40, 74, "plain", (.32, -.04), True)


def foot(h):
    x = float(L.xw(h[0]))
    z = float(L.ZC(x)) + h[1]
    return np.array([x, float(L.height(x, z)), z])


def swirls():
    """The quilt's pattern turns round the bigger stems."""
    out = []
    for k, h in enumerate(HATS):
        if h[2] >= 330:
            p = foot(h)
            out.append((p[0], p[2], 180 + 0.42 * h[2], (1 if k % 2 else -1) * (0.7 + 0.0009 * h[2])))
    return out


def brim_height(h):
    return 0.49 * h[2]


def cap_picture(style, hue, seed, w=1024, h=768):
    """The hat's cloth, unrolled: u round it, v from the brim's edge (0) over the crown's foot (0.36) to the tip (1)."""
    rng = np.random.default_rng(seed)
    v, u = np.meshgrid((np.arange(h) + .5) / h, (np.arange(w) + .5) / w, indexing="ij")
    v = 1 - v
    dark = (hue > 250) & (hue < 345)
    La, Lb = (.42, .70) if dark else (.74, .50)
    ha, hb = hue, (hue + 48) if dark else (hue - 40)
    Ca, Cb = .13, .14
    if style == "spiral":
        n = 5
        f = (u * n + v * 6.5 + 0.10 * np.sin(v * 21 + u * 6.28)) % 1.0
        hb, Lb, Cb = 300, .36, .11                                # plum: never red, that is the thread's
        s = np.clip((np.abs(f - .5) - .22) * 26 + .5, 0, 1)
        d = np.abs(np.abs(f - .5) - .22) * 200
    elif style == "dots":
        s = np.zeros_like(u)
        d = np.full_like(u, 99.0)
        for r in range(7):
            vv = 0.06 + r * 0.135
            n = max(3, int(round(11 * (1 - vv * .8))))
            for k in range(n):
                cu, cv = (k + .5 * (r % 2) + rng.uniform(-.12, .12)) / n, vv + rng.uniform(-.02, .02)
                size = rng.uniform(.040, .064) * (1 - .35 * vv)
                du = (np.abs(((u - cu + .5) % 1) - .5)) * 1.55 * (1.15 - vv)
                q = np.hypot(du, (v - cv) * 1.25) / size
                s = np.maximum(s, np.clip((1 - q) * 9, 0, 1))
                d = np.minimum(d, np.abs(q - 1) * 30)
        hb, Lb, Cb = 92, .90, .05
    elif style == "plain":
        s = np.zeros_like(u)
        d = np.abs(((u * 1.0 + v * 1.6) % 1.0) - .5) * 420        # one long seam winds up it
        for cu, cv, su, sv, tw in ((.74, .56, .055, .075, .3), (.60, .78, .07, .05, -.2), (.80, .16, .05, .06, .1)):
            x = (u - cu) * np.cos(tw) + (v - cv) * np.sin(tw)
            y = (v - cv) * np.cos(tw) - (u - cu) * np.sin(tw)
            e = np.minimum(su - np.abs(x), sv - np.abs(y)) * 420
            s = np.maximum(s, np.clip(e, 0, 1))
            d = np.minimum(d, np.abs(e))
        La, Ca, ha, Lb, Cb, hb = .70, .095, 76, .55, .09, 52
    else:
        cu, cv = np.floor(u * 9), np.floor(v * 7)
        r = np.sin(cu * 12.9898 + cv * 78.233 + seed) * 43758.5453
        r = r - np.floor(r)
        s = (r > .55).astype(float)
        fu, fv = np.abs(u * 9 - np.round(u * 9)) / 9 * 1000, np.abs(v * 7 - np.round(v * 7)) / 7 * 700
        d = np.minimum(fu, fv)
        hb = np.where(r > .8, hue + 62, 318 if not dark else hue - 34)
        Lb = np.where(r > .8, .62, Lb)
    Lm = La + (Lb - La) * s
    Cm = Ca + (Cb - Ca) * s
    Hm = ha + (hb - ha) * s
    # the band round the crown's foot, and the brim's rim
    band = np.clip((0.034 - np.abs(v - 0.395)) * 220, 0, 1)
    rim = np.clip((0.022 - v) * 220, 0, 1)
    Lm = Lm + (.30 - Lm) * band + (.34 - Lm) * rim * .9
    Cm = Cm + (.09 - Cm) * band
    Hm = Hm + (np.where(dark, 60, 295) - Hm) * band
    # it has been out in all weathers: paler toward the bend, darker in the creases
    n1 = kit.vnoise(np.stack([np.cos(u * 6.283) * 1.3, np.sin(u * 6.283) * 1.3, v * 4], -1), seed, 4)
    Lm = Lm + 0.035 * n1
    rgb = K.oklch(np.clip(Lm, 0, 1), np.clip(Cm, 0, .3), Hm)
    stitch = np.clip(1 - np.abs(d - 9) / 3.0, 0, 1) * (np.sin((u * 1000 + v * 700) / 4.2) > -.2)
    rgb = rgb * (0.72 + 0.28 * np.clip(d / 4, 0, 1))[..., None]
    rgb = rgb + (np.array(K.CREAM) - rgb) * (stitch * .55)[..., None]
    fine = np.clip(d / 6, 0, 1) * .6 + stitch * .4
    return rgb, fine


def hat(st, h, seed, mats):
    col, T, tall, R, rs, hue, style, lean, eyes = h
    base = foot(h)
    rng = np.random.default_rng(seed)
    by = brim_height(h)
    # ---- the stem: a soft pale foot, dark where a face would be
    n = 40
    t = np.linspace(-0.06, 1.0, n)
    sway = np.array([lean[0] * .22 * R, 0, lean[1] * .22 * R])
    C = base + np.stack([t * 0, t * by, t * 0], 1) + sway * (np.clip(t, 0, 1)[:, None] ** 1.6)
    r = rs * (1.42 - 1.15 * t + 0.85 * t * t) * (1 + .03 * np.sin(t * 17 + seed))
    st.tube(f"stem{seed}", C, r, mats["stem"], sides=28, ends=False)
    top = C[-1]
    # ---- the collar (the mushroom's ring): a frilled skirt round the stem
    a = np.linspace(0, 2 * np.pi, 120, endpoint=False)
    k = np.linspace(0, 1, 12)
    cy = 0.42 * by
    cc = base + sway * (0.42 ** 1.6) + np.array([0, cy, 0])
    rr = rs * 1.02 + k[:, None] * (0.95 * rs) * (1 + .10 * np.sin(a * 11 + seed)[None])
    yy = -k[:, None] ** 1.5 * 0.85 * rs + 0.16 * rs * k[:, None] * np.sin(a * 11 + seed + .8)[None]
    P = cc + np.stack([rr * np.cos(a), yy + 0 * rr, rr * np.sin(a)], -1)
    st.grid(f"collar{seed}", P, mats["collar"], wrap=True)
    # ---- the cap: brim, crown, crooked tip, all one skin
    ax_n = 84
    q = np.linspace(0, 1, ax_n)                                  # along the hat's cloth: 0 rim, .36 crown's foot, 1 tip
    sides = 120
    a = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    f0 = 0.36
    crown = tall - by
    rh = 0.47 * R                                                # the crown's foot
    d0 = np.array([lean[0], 0, lean[1]])
    ph = rng.uniform(0, 6.28, 6)
    Pc = np.zeros((ax_n, sides, 3))
    for m, s in enumerate(q):
        if s <= f0:
            k = 1 - s / f0                                       # 1 at the rim, 0 at the crown
            rad = rh + (R - rh) * k * (1 + .05 * np.sin(3 * a + ph[0]) + .03 * np.sin(5 * a + ph[1]))
            droop = -0.12 * R * k ** 1.7 + 0.085 * R * k ** 1.4 * np.sin(2 * a + ph[2]) + .045 * R * k * np.sin(3 * a + ph[3])
            cen = top + np.array([0, 0.02 * R, 0])
            Pc[m] = cen + np.stack([rad * np.cos(a), droop, rad * np.sin(a)], -1)
        else:
            k = (s - f0) / (1 - f0)                              # 0 crown's foot, 1 tip
            up = k * crown * (1 - .10 * k * k)
            bend = np.clip((k - .40) / .60, 0, 1) ** 1.7
            off = d0 * (crown * (.16 * k + 1.15 * bend)) + np.array([0, -crown * .30 * bend ** 1.6, 0])
            rad = rh * ((1 - k) ** .86 * .985 + .015) * (1 + .045 * np.sin(2 * a + ph[4] + 3 * k) + .03 * np.sin(4 * a + ph[5]))
            crease = 1 + .075 * np.sin(k * 24 + 1.1 * np.sin(a + ph[1])) * np.exp(-((k - .47) / .17) ** 2) * 1.5
            tilt = np.array([d0[0], 0, d0[2]]) * 1.35 * bend
            ax = np.array([0, 1.0, 0]) + tilt * 1.6
            ax /= np.linalg.norm(ax)
            e1 = np.array([1.0, 0, 0]) - ax * ax[0]
            e1 /= np.linalg.norm(e1)
            e2 = np.cross(e1, ax)
            Pc[m] = top + np.array([0, .02 * R + up, 0]) + off + (rad * crease)[:, None] * (np.cos(a)[:, None] * e1 + np.sin(a)[:, None] * e2)
    Pc = tip_back(Pc, top)
    big = tall > 420
    rgb, fine = cap_picture(style, hue, seed, *((1024, 768) if big else (384, 288)))
    mat = kit.cloth(f"cap{seed}", img=kit.image(f"cap{seed}", rgb), bump=kit.image(f"capf{seed}", fine, False), weave=.3, scale=26,
                    sheen=.35, mottling=.12)
    v = np.repeat(q[:, None], sides, 1)
    u = np.repeat((a / (2 * np.pi))[None], ax_n, 0)
    st.grid(f"cap{seed}", Pc, mat, np.stack([u, v], -1), wrap=True)
    # ---- the gills under the brim, lit from inside
    kk = np.linspace(0, 1, 16)
    ga = np.linspace(0, 2 * np.pi, 480, endpoint=False)
    nf = 30
    saw = np.abs(((ga * nf / (2 * np.pi)) % 1) - .5) * 2
    G = np.zeros((16, 480, 3))
    for m, k in enumerate(kk):
        rad = rs * 1.0 + (R * .955 - rs) * k * (1 + (.05 * np.sin(3 * ga + ph[0]) + .03 * np.sin(5 * ga + ph[1])) * k)
        t2 = np.clip((rad - rh) / (R - rh), 0, 1)
        droop = -0.12 * R * t2 ** 1.7 + 0.085 * R * t2 ** 1.4 * np.sin(2 * ga + ph[2]) + .045 * R * t2 * np.sin(3 * ga + ph[3])
        deep = (.12 * R * np.sin(np.pi * np.clip(k, 0, 1)) ** .7) * saw + 8
        G[m] = top + np.stack([rad * np.cos(ga), droop - deep + .02 * R, rad * np.sin(ga)], -1)
    st.grid(f"gills{seed}", tip_back(G, top), mats["gills"], wrap=True)
    # ---- the light under it, and the eyes in the dark of it
    if tall > 300:
        st.point(top + np.array([0, -.30 * R, 0]), (1.0, .62, .25), 5.0e-3 * R * R * .30, radius=.16 * R)
    if eyes:
        for k, (e, rx, ry) in enumerate(eyes_at(h)):
            st.grid(f"eye{seed}_{k}", lens(e, rx, ry, rs * .20), mats["eye"], wrap=True)


def tip_back(P, c, deg=15.0):
    d = P - c
    ca, sa = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return c + np.stack([d[..., 0], d[..., 1] * ca - d[..., 2] * sa, d[..., 2] * ca + d[..., 1] * sa], -1)


def eyes_at(h):
    """Where a hat's two eyes are, and their half width and half height."""
    col, T, tall, R, rs, hue, style, lean, eyes = h
    by, t = brim_height(h), 0.60
    c = foot(h) + np.array([lean[0], 0, lean[1]]) * .22 * R * t ** 1.6 + np.array([0, t * by, 0])
    r = rs * (1.42 - 1.15 * t + 0.85 * t * t)
    return [(c + np.array([sx * rs * .47, 0, -r * .93]), rs * .33, rs * .43) for sx in (-1, 1)]


def lens(c, rx, ry, rz, n=18, m=28):
    t = np.linspace(0, np.pi, n)
    a = np.linspace(0, 2 * np.pi, m, endpoint=False)
    return np.asarray(c) + np.stack([rx * np.sin(t)[:, None] * np.cos(a)[None], ry * np.cos(t)[:, None] + 0 * a[None],
                                     rz * np.sin(t)[:, None] * np.sin(a)[None]], -1)


def dreamers_hat(st, at):
    """A tall old hat the colour of straw, mended twice, hung on a bedpost by its crown. Everybody knows whose it is."""
    n, sides = 90, 120
    a = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    R, crown = 262.0, 560.0
    rh = .43 * R
    q = np.linspace(0, 1, n)
    P = np.zeros((n, sides, 3))
    for m, s in enumerate(q):
        if s <= .36:
            k = 1 - s / .36
            rad = rh + (R - rh) * k * (1 + .06 * np.sin(2 * a + .7) + .035 * np.sin(5 * a))
            y = -.30 * R * k ** 1.5 * (1 + .30 * np.sin(2 * a + 2.2)) + .05 * R * k * np.sin(3 * a)
            P[m] = np.stack([rad * np.cos(a), y, rad * np.sin(a)], -1)
        else:
            k = (s - .36) / .64
            bend = np.clip((k - .36) / .64, 0, 1) ** 1.6
            rad = rh * ((1 - k) ** .80 * .98 + .02) * (1 + .05 * np.sin(2 * a + 3 * k))
            rad = rad * (1 + .10 * np.sin(k * 26 + 1.1 * np.sin(a)) * np.exp(-((k - .45) / .2) ** 2))
            P[m] = np.stack([rad * np.cos(a) - crown * (.05 * k + .46 * bend), crown * (k - .34 * bend) + 0 * a, rad * np.sin(a)], -1)
    rgb, fine = cap_picture("plain", 74, 77, 1024, 768)
    mat = kit.cloth("myhat", img=kit.image("myhat", rgb), bump=kit.image("myhatf", fine, False), weave=.4, scale=30, sheen=.4, mottling=.14)
    t = math.radians(13)
    old, st.turn = st.turn, (np.array([[math.cos(t), -math.sin(t), 0], [math.sin(t), math.cos(t), 0], [0, 0, 1.0]]), np.asarray(at, float))
    st.grid("myhat", P, mat, np.stack([np.repeat((a / (2 * np.pi))[None], n, 0), np.repeat(q[:, None], sides, 1)], -1), wrap=True)
    st.turn = old


def materials():
    n = kit.Nodes("stem")
    n.set(Roughness=.8, Subsurface_Weight=.15, Subsurface_Scale=.25, Specular_IOR_Level=.2)
    tc = n.add("TexCoord")
    sx = n.add("SeparateXYZ")
    n.link(tc.outputs["UV"], sx.inputs[0])
    cr = n.add("ValToRGB")
    e = cr.color_ramp.elements
    e[0].position, e[1].position = .56, .84
    e[0].color, e[1].color = kit.rgba(K.oklch(.12, .05, 300)), kit.rgba(K.oklch(.86, .05, 85))
    m = cr.color_ramp.elements.new(.68)
    m.color = kit.rgba(K.oklch(.45, .09, 320))
    n.link(sx.outputs["Y"], cr.inputs["Fac"])
    no = n.add("TexNoise", noise_dimensions="3D")
    no.inputs["Scale"].default_value = 5.0
    mp = n.add("Mapping")
    mp.inputs["Scale"].default_value = (2.2, 2.2, .25)
    n.link(tc.outputs["Object"], mp.inputs["Vector"])
    n.link(mp.outputs[0], no.inputs["Vector"])
    bp = n.add("Bump")
    bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = .5, .06
    n.link(no.outputs["Fac"], bp.inputs["Height"])
    n.link(bp.outputs["Normal"], n.b.inputs["Normal"])
    n.link(cr.outputs["Color"], n.b.inputs["Base Color"])
    g = kit.Nodes("gills")
    g.set(Base_Color=kit.rgba(K.oklch(.72, .15, 62)), Roughness=.7, Emission_Color=kit.rgba(K.oklch(.75, .17, 62)), Emission_Strength=.55)
    return {"stem": n.m, "gills": g.m, "collar": kit.cloth("collar", K.oklch(.90, .04, 90), weave=.2, sheen=.4),
            "eye": kit.glow("eye", K.oklch(.90, .17, 98), 5.0)}


def build(st):
    m = materials()
    for k, h in enumerate(HATS):
        hat(st, h, k + 1, m)


if __name__ == "__main__":
    import sys
    import quilt as Q
    Q.SWIRLS[:] = swirls()
    import road
    st = kit.Stage("hats")
    st.sky((.52, .50, .80), (.20, .30, .42), 0.5)
    st.sun((-0.62, 0.70, -0.42), (1.0, .93, .82), 3.0, 5)
    st.sun((0.55, 0.40, 0.80), (1.0, .45, .85), 2.0, 12)
    road.build(st, 22.0, 2.5)
    build(st)
    a = st.render("t", int(sys.argv[2]) if len(sys.argv) > 2 else 24, float(sys.argv[1]) if len(sys.argv) > 1 else 2.0, box=(440, 130, 1000, 420))

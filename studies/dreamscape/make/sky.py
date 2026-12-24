"""The cloth sky in Cycles: the sheet in plain white (its light and shade carry the dyes), its hem, lashes, stars, moon, scissors,
and the lids for the blink. Every picture is drawn from the front, so a canvas px of the layer is ``layout.PX`` world units."""
from __future__ import annotations

import sys

import numpy as np
from scipy import ndimage

import colour as K
import kit
import layout as L
import skyplan as S

U = L.PX


def world(C, R, out=0.0):
    """Layer px (and ``out`` px toward the viewer) -> world."""
    C, R, out = np.broadcast_arrays(np.asarray(C, float), np.asarray(R, float), np.asarray(out, float))
    return np.stack([(C - L.W / 2) * U, (L.H / 2 - R) * U, -out * U], -1)


FACE = np.array([[1.0, 0, 0], [0, 0, 1.0], [0, -1.0, 0]])      # a thing that stood up (y) now faces the viewer (-z)


def stage(name, box=S.BOX):
    st = kit.Stage(name)
    st.flat_camera(*box, pitch=0.0)
    st.sky((.70, .70, .86), (.36, .36, .52), 0.55, 1.2)
    st.sun((-0.62, 0.62, -0.50), (1.0, .97, .92), 2.7, 6)
    return st


def relief(C, R):
    """The quilting: soft ridges that follow the dyes, a sag between the pins, the edge of the cut standing up."""
    f = S.phase(C, R)
    g = np.hypot(*S.slope(f, abs(C[0, 1] - C[0, 0])))              # radians a px
    d = np.abs(((f / np.pi) % 1) - .5) * 2                        # 1 on a stitched line, 0 between two
    width = np.clip(np.pi / np.maximum(g, .02), 3, 60)            # px between two lines
    h = np.clip((width - 3.2) * .15, 0, 4.2) * (1 - d ** 5) ** .5      # where the lines crowd (the spiral's heart) it lies flat
    sag = 7 * kit.vnoise(np.stack([C / 230, R / 230], -1), 5, 2)
    ins, dist = S.opening(C, R)
    # round the eye the cloth lies over something round
    q = ((C - S.EYE[0]) / (S.EYE[2] * 1.18)) ** 2 + ((R - S.EYE[1]) / 84.0) ** 2
    ball = 26 * np.sqrt(np.clip(1.25 - q, 0, 1))
    lip = 5.5 * np.exp(-np.clip(dist, 0, 99) / 6.0)
    return h + sag + ball + lip, d, ins, dist


def running_stitch(s, w, h, over=2):
    """The seams' thread, 0..1, on the sheet's picture at ``s`` px a px: even stitches laid along each fold, as a hand sews them."""
    from PIL import Image, ImageDraw
    from skimage.measure import find_contours
    x0, y0, x1, y1 = S.BOX
    C, R = np.meshgrid(np.arange(x0 - 4, x1 + 5, 1.0), np.arange(y0 - 4, y1 + 5, 1.0))
    im = Image.new("L", (w * over, h * over), 0)
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(8)
    k = s * over
    spiral = np.array([S.SPIRAL[0] - x0 + 4, S.SPIRAL[1] - y0 + 4])
    for q in find_contours(np.sin(S.phase(C, R)), 0.0):
        q = q[:, ::-1]                                             # col, row from the corner
        if len(q) < 12:
            continue
        run = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
        u = np.arange(0, run[-1], .4)
        q = np.stack([np.interp(u, run, q[:, i]) for i in (0, 1)], -1)
        if len(q) > 25:                                            # the grid's steps out of the curve
            q = np.stack([ndimage.gaussian_filter1d(q[:, i], 4, mode="nearest") for i in (0, 1)], -1)
        at = rng.uniform(0, 4)
        while at < u[-1] - 3:
            ln, gap = rng.uniform(3.3, 4.3), rng.uniform(2.1, 2.7)
            a, b = int(at / .4), min(int((at + ln) / .4), len(q) - 1)
            part = q[a:b + 1]
            if len(part) > 2 and np.hypot(*(part.mean(0) - spiral)) > 11:
                t = part[-1] - part[0]
                nrm = np.array([-t[1], t[0]]) / max(np.hypot(*t), 1e-6)
                pts = part + nrm * rng.uniform(-.22, .22)
                d.line([tuple(p * k) for p in pts], fill=255, width=int(round(.92 * k)), joint="curve")
                for e in (pts[0], pts[-1]):
                    r = .46 * k
                    d.ellipse([e[0] * k - r, e[1] * k - r, e[0] * k + r, e[1] * k + r], fill=255)
            at += ln + gap
    return np.asarray(im.resize((w, h), Image.LANCZOS), np.float32) / 255


def cloth_sheet(st, step=.8):
    x0, y0, x1, y1 = S.BOX
    c, r = np.arange(x0 - 4, x1 + 4 + step, step), np.arange(y0 - 4, y1 + 4 + step, step)
    C, R = np.meshgrid(c, r)
    h, d, _, _ = relief(C, R)
    # the picture: white, with the stitches' own dimples as fine relief and the opening cut out
    s = 4.0
    c2, r2 = x0 - 4 + (np.arange(int((x1 - x0 + 8) * s)) + .5) / s, y0 - 4 + (np.arange(int((y1 - y0 + 8) * s)) + .5) / s
    C2, R2 = np.meshgrid(c2, r2)
    f = S.phase(C2, R2)
    gx, gy = S.slope(f, 1 / s)
    g = np.maximum(np.hypot(gx, gy), .02)
    off = (((f / np.pi + .5) % 1) - .5) * np.pi / g               # px from the nearest line
    dash = running_stitch(s, len(c2), len(r2))
    fine = np.clip(np.abs(off) / 2.2, 0, 1) * .55 + dash * .45
    ins, dist = S.opening(C2, R2)
    al = np.clip(dist * s / 1.5 + .5, 0, 1)
    alb = np.full(C2.shape + (3,), .82, np.float32) * (1 - .25 * np.clip(1 - np.abs(off) / 1.3, 0, 1) * (1 - dash))[..., None]
    np.save(L.OUT / "sky_stitch.npy", dash.astype(np.float16))
    m = kit.cloth("sheet", img=kit.image("sheet", alb, True, al), bump=kit.image("sheetf", fine, False), weave=.10, scale=22, sheen=.15,
                  mottling=.0, clip=True)
    uv = np.stack([(C - (x0 - 4)) / (x1 - x0 + 8), 1 - (R - (y0 - 4)) / (y1 - y0 + 8)], -1)
    return st.grid("sheet", world(C, R, h), m, uv)


def edge_line(which, n=260):
    ec, er, a, up, lo = S.EYE
    x = np.linspace(ec - a - (S.CUT if which else S.CUT), ec + a, n)
    u, d = S.lids(x)
    r = er - u if which else er + d
    h = np.array([relief_at(cx, cr) for cx, cr in zip(x, r)])
    return x, r, h


_CACHE = {}


def relief_at(c, r):
    if "f" not in _CACHE:
        from scipy.interpolate import RegularGridInterpolator
        x0, y0, x1, y1 = S.BOX
        cc, rr = np.arange(x0, x1, 1.0), np.arange(y0, y1, 1.0)
        C, R = np.meshgrid(cc, rr)
        _CACHE["f"] = RegularGridInterpolator((rr, cc), relief(C, R)[0], bounds_error=False, fill_value=0.0)
    return float(_CACHE["f"]((r, c)))


def hem_and_lashes(st):
    gold = kit.cloth("hem", K.oklch(.80, .13, 82), weave=.5, scale=50, sheen=.4, rough=.55, mottling=.08)
    lash = kit.cloth("lash", K.oklch(.24, .10, 300), weave=.4, scale=50, sheen=.5, rough=.6)
    rng = np.random.default_rng(3)
    for up in (True, False):
        x, r, h = edge_line(up)
        C = kit.spline(world(x, r, h + 1.0), 420)
        cut = np.clip((C[:, 0] / U + L.W / 2 - (S.EYE[0] - S.EYE[2])) / 30, 0, 1)
        st.tube(f"hem{up}", C, (1.0 + 1.35 * cut) * U, gold, 12, twist=70, squash=.8)
        ec, er, a, bu, bl = S.EYE
        n = 27 if up else 19
        for k in range(n):
            t = -0.93 + 1.88 * k / (n - 1) + rng.uniform(-.015, .015)
            cx = ec + a * t
            u, d = S.lids(np.array([cx]))
            cr = er - u[0] if up else er + d[0]
            ln = ((25 + 15 * (t * .5 + .5) ** 1.5) * (1 - .35 * abs(t) ** 4) if up else 11 + 6 * rng.uniform(0, 1)) * (1.0 if k % 3 else .72) * rng.uniform(.86, 1.12)
            q = np.linspace(0, 1, 18)
            lean = t * 1.25 + .12 + (.16 if k % 3 == 1 else -.10 if k % 3 == 2 else 0) + rng.uniform(-.09, .09)      # they stick together in threes
            way = np.array([lean, 1.0]) / np.hypot(lean, 1.0)
            sx = cx + way[0] * ln * q + (t * 9 + 2.5) * q ** 2.4
            sr = cr - (1 if up else -1) * (way[1] * ln * q + (4.5 if up else 2) * q ** 2.4)
            z = relief_at(cx, cr) + 2.2 + 11 * np.sin(q * np.pi * .62) * (1 if up else .5)
            z = np.maximum(z, [relief_at(a1, b1) + 1.0 for a1, b1 in zip(sx, sr)])
            st.tube(f"lash{up}{k}", world(sx, sr, z), (1.6 * (1 - .84 * q ** 1.2) + .16) * U, lash, 8)
    # loose ends where the scissors have just been
    for k in range(9):
        cx = S.EYE[0] - S.EYE[2] - S.CUT + 10 + k * 15 + rng.uniform(-4, 4)
        u, d = S.lids(np.array([cx]))
        up = k % 2 == 0
        cr = S.EYE[1] - u[0] if up else S.EYE[1] + d[0]
        q = np.linspace(0, 1, 12)
        ln = rng.uniform(4, 8)
        st.tube(f"end{k}", world(cx + ln * .7 * q + 1.2 * np.sin(q * 6 + k), cr + (.6 if up else -.6) * ln * q, relief_at(cx, cr) + 1.5 + 2 * np.sin(q * 3)),
                .42 * U, gold, 6)


def star(st, c, r, size, mat, turn=0.0, name="star"):
    """A stuffed five-pointed star sewn on."""
    n = 60
    a = np.linspace(0, 2 * np.pi, 10 * 12, endpoint=False)
    k = np.linspace(0, 1, 14)
    seg = np.abs(((a / (2 * np.pi) * 5) % 1) - .5) * 2             # 1 at a point, 0 between two
    rad = size * (.47 + .53 * seg ** 1.15)
    q = k[:, None]
    X = c + rad * q * np.sin(a + turn + np.pi)
    Y = r - rad * q * np.cos(a + turn + np.pi) * -1
    H = relief_at(c, r) + .3 + size * .30 * np.sqrt(np.clip(1 - q ** 2.6, 0, 1)) + 0 * X
    st.grid(name, world(X, Y, H)[::-1], mat, wrap=True)


def moon(st):
    import sewing
    c, r, size = S.MOON
    st.turn = (FACE, world(c, r, relief_at(c, r) + 1.0))
    rad = size * U
    pr = [(0, .10), (.55, .10), (.66, .12), (.76, .19), (.87, .215), (.96, .165), (1.0, .08), (.96, 0), (.8, 0)]
    pearl = kit.plain("pearl", K.oklch(.93, .035, 92), .20, spec=.6, coat=.8, sss=.25, emit=.32)
    st.lathe("moon", [(a * rad, b * rad) for a, b in pr], (0, 0, 0), pearl, 96)
    dark = kit.plain("moonhole", K.oklch(.22, .07, 285), .9)
    th = kit.cloth("moonthread", K.oklch(.80, .13, 82), weave=.4)
    off = .24 * rad * 1.35
    for a in range(4):
        an = np.pi / 4 + a * np.pi / 2 + .25
        st.lathe(f"mh{a}", [(0, 2), (rad * .115, 2), (rad * .13, 0)], (off * np.cos(an), .102 * rad, off * np.sin(an)), dark, 28)
    for a in range(2):
        an = np.pi / 4 + a * np.pi / 2 + .25
        d = np.array([np.cos(an), 0, np.sin(an)])
        t = np.linspace(-1, 1, 30)[:, None]
        for s in (-1, 1):
            st.tube(f"mt{a}{s}", d * off * t + [0, .11 * rad, 0] + np.array([0, .10 * rad, 0]) * np.sqrt(np.clip(1 - t ** 2, 0, 1)) +
                    np.cross(d, [0, 1, 0]) * s * .032 * rad, .034 * rad, th, 10)
    st.turn = None


def stars(st):
    gold = kit.cloth("stargold", K.oklch(.86, .12, 88), weave=.2, sheen=.7, rough=.5)
    silver = kit.cloth("starpale", K.oklch(.93, .03, 260), weave=.2, sheen=.7, rough=.5)
    for k, (c, r, s) in enumerate(S.STARS + S.HAT):
        star(st, c, r, s * 1.15, gold if k % 3 or k >= len(S.STARS) else silver, k * .7, f"star{k}")
    # the stars that make a hat are joined with running stitches
    th = kit.cloth("starthread", K.oklch(.90, .06, 90), weave=.3)
    H = {k: S.HAT[k][:2] for k in range(9)}
    for a, b in ((0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 7), (7, 8), (2, 6)):
        p, q = np.array(H[a], float), np.array(H[b], float)
        ln = np.linalg.norm(q - p)
        d = (q - p) / ln
        t = S.HAT[a][2] * 1.2
        while t < ln - S.HAT[b][2] * 1.2 - 1.5:
            u = np.linspace(t, min(t + 3.4, ln), 7)
            P = p + d * u[:, None]
            st.tube("dash", world(P[:, 0], P[:, 1], [relief_at(*v) + .5 + .5 * np.sin(k / 6 * np.pi) for k, v in enumerate(P)]), .55 * U, th, 6)
            t += 5.6


def scissors(st, deg):
    """Open by ``deg`` each side; the points go to the left, the way they are cutting."""
    steel = kit.metal("blade", K.oklch(.90, .015, 250), .20, .10, .75)
    grip = kit.plain("grip", K.oklch(.72, .15, 200), .25, spec=.6, coat=.7)
    c, r = S.SCISSORS
    z = 34.0
    for sg in (-1, 1):
        a = np.radians(deg) * sg
        def put(x, y, h):                                     # noqa: E306
            """x to the right along the blade's line, y up, in px round the pivot."""
            return world(c + x * np.cos(a) - y * np.sin(a), r - (x * np.sin(a) + y * np.cos(a)), h)
        # blade: a long thin wedge, its edge on the inside
        t = np.linspace(0, 1, 40)
        x = 6 - 92 * t
        wide = 9.2 * (1 - t ** 2.6) ** .8 + .25
        inner, outer = -1.2 * sg * (1 - t), sg * wide
        zz = z + sg * 1.6
        rows = [put(x, inner, zz - 1.0), put(x, inner + (outer - inner) * .12, zz + .6), put(x, inner + (outer - inner) * .55, zz + 1.7), put(x, outer, zz + .8), put(x, outer, zz - 1.0)]
        P = np.array(rows)
        st.grid(f"blade{sg}", P if sg > 0 else P[::-1], steel)
        # shank and bow; the bow of the upper blade is below: scissors cross
        q = np.linspace(0, 1, 40)
        sx, sy = 4 + 44 * q, sg * (1.5 + 9 * q ** 1.6)
        st.tube(f"shank{sg}", put(sx, sy, zz + .5), (4.6 - 1.2 * q) * U, steel, 16, squash=.7)
        b = np.linspace(0, 2 * np.pi, 80, endpoint=False)
        bx, by = 70 + 25 * np.cos(b), sg * (20 + 15.5 * np.sin(b))
        st.tube(f"bow{sg}", put(bx, by, zz + .5), 4.4 * U, grip, 18, closed=True, ends=False, squash=.85)
    st.turn = (FACE, world(c, r, z + 3.5))
    st.lathe("screw", [(0, 2.2 * U), (4.6 * U, 1.6 * U), (5.4 * U, 0)], (0, 0, 0), kit.metal("screw", K.GOLD, .25), 32)
    st.turn = None


def lid_picture(w=1600, h=520):
    """What is painted and sewn on the lid: v 0 at its edge. Teal at the lashes, plum above, rows of stitches, a few small stars."""
    v, u = np.meshgrid(1 - (np.arange(h) + .5) / h, (np.arange(w) + .5) / w, indexing="ij")
    x = u * 2 - 1
    hue = np.interp(v, [0, .22, .55, 1], [205, 245, 300, 330])
    Lm = np.interp(v, [0, .10, .30, .7, 1], [.56, .60, .50, .42, .36]) + .05 * np.cos(x * 2)
    rgb = K.oklch(Lm, np.interp(v, [0, .3, 1], [.12, .15, .13]), hue)
    fine = np.full(v.shape, .5)
    for k in range(1, 7):                                        # crescents, like a shell
        c = .115 * k * (1 - .10 * x * x)
        d = np.abs(v - c) * h
        dash = np.clip(np.sin(u * w * 2 * np.pi / 26.0 + k * 2) * 4 + 1.4, 0, 1)
        t = np.clip(1.9 - d / 1.6, 0, 1) * dash
        rgb = rgb * (1 - .35 * np.clip(1 - d / 9, 0, 1))[..., None]
        rgb = rgb + (np.array(K.oklch(.84, .11, 86)) - rgb) * (t * .85)[..., None]
        fine = fine - .4 * np.clip(1 - d / 10, 0, 1) + .3 * t
    ray = np.abs(((x * 11 * (1 + .25 * v)) % 1) - .5) * 2
    fine = fine - .25 * np.clip((ray - .86) / .14, 0, 1)
    rgb = rgb * (1 - .22 * np.clip((ray - .86) / .14, 0, 1))[..., None]
    return rgb.clip(0, 1), fine.clip(0, 1)


def lids_stage(openness):
    """The two lids, down to ``openness`` (1 open, 0 shut): cloth over a ball, inside the eye's outline."""
    st = stage("lids", (S.EYE[0] - 200, S.EYE[1] - 90, S.EYE[0] + 200, S.EYE[1] + 90))
    ec, er, a, up, lo = S.EYE
    pic, fine = lid_picture()
    satin = kit.cloth("lid", img=kit.image("lid", pic), bump=kit.image("lidf", fine, False), weave=.10, sheen=.7, rough=.55, mottling=.05, tint=(1, .8, 1))
    shade = kit.cloth("lash", K.oklch(.24, .10, 300), weave=.4, scale=50, sheen=.5, rough=.6)
    gold = kit.cloth("hem", K.oklch(.80, .13, 82), weave=.5, scale=50, sheen=.4, rough=.55, mottling=.08)
    meet = -.30 * lo                                             # where they meet, px above the middle
    x = np.linspace(-1, 1, 240)
    U0, D0 = up * np.clip(1 - np.abs(x) ** 2.1, 0, 1) ** .86, -lo * np.clip(1 - x ** 2, 0, 1) ** .96
    shut = meet * np.clip(1 - x ** 2, 0, 1) ** .9
    for sg, E0 in ((1, U0), (-1, D0)):
        rim = shut + (E0 - shut) * openness
        k = np.linspace(0, 1, 60)[:, None]
        Y = (E0 + sg * 14) * (1 - k) + rim * k
        ball = 24 * np.sqrt(np.clip(1.2 - x[None] ** 2 - (Y / 74) ** 2, 0, 1)) - 14
        fold = 1.1 * np.sin(k * 9.0 + .8 * np.cos(x * 2)[None]) * (1 - k) * (1 if sg > 0 else .5)
        P = world(ec + a * 1.02 * x[None] + 0 * Y, er - Y, ball + fold)
        # the lid's own picture stays with the lid: the part that shows is its lower end, always the same
        full = np.abs((E0 + sg * 14) - shut) + 1e-6
        v = 1 - np.abs(Y - rim[None]) / full.max()
        uv = np.stack([np.repeat((x[None] + 1) / 2, 60, 0), 1 - v if sg > 0 else (1 - v) * .5], -1)
        st.grid(f"lid{sg}", P if sg > 0 else P[::-1], satin, uv if sg > 0 else uv[::-1])
        c = kit.spline(world(ec + a * 1.02 * x, er - rim, ball[-1] + .8), 200)
        st.tube(f"rim{sg}", c, 1.7 * U, gold, 12, twist=40, squash=.8)
        n = 25 if sg > 0 else 17
        for m in range(n):
            t = -.88 + 1.76 * m / (n - 1)
            j = int((t + 1) / 2 * 239)
            ln = (20 + 9 * (t * .5 + .5)) if sg > 0 else 11
            q = np.linspace(0, 1, 14)
            down = -1 if sg > 0 else 1
            wy = (1 - 1.7 * openness) if sg > 0 else 1.0           # the upper lashes swing from down to up as it opens
            P = world(ec + a * 1.02 * x[j] + t * ln * .7 * q, er - (rim[j] + (down * wy if sg > 0 else -1) * ln * q * .85), ball[-1, j] + 2 + 8 * np.sin(q * 2.0))
            st.tube(f"l{sg}{m}", P, (1.25 * (1 - .8 * q) + .15) * U, shade, 8)
    return st


if __name__ == "__main__":
    what, sc, spp = sys.argv[1], float(sys.argv[2]), int(sys.argv[3])
    if what == "sheet":
        st = stage("sky")
        cloth_sheet(st, .8 if sc > 1.5 else 1.4)
        hem_and_lashes(st)
        st.render("sheet", spp, sc)
    elif what == "things":                                       # moon and stars alone, with the sheet's shadow under them
        st = stage("sky")
        cloth_sheet(st, .8 if sc > 1.5 else 1.4)
        hem_and_lashes(st)
        moon(st)
        stars(st)
        st.render("things", spp, sc)
        st.where("things", sc)
        import json
        json.dump({k: v for k, v in st.names.items()}, open(L.OUT / "sky_names.json", "w"))

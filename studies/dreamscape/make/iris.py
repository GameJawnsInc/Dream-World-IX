"""What is behind the cut: the white of an eye in satin, veins in silk, an iris in satin stitch whose colours run, and in the pupil a
small lit room. All of it drawn with numbers; one layer px is ``S`` texels."""
from __future__ import annotations

import numpy as np

import colour as K
import kit
import layout as L
import skyplan as SP

# the eye looks where the dreamer walks: its layer follows the view more than the cloth does, and stands straight at column 1700
LOOK_AT = 1700.0
CENTRE = (SP.EYE[0] - (L.FOLLOW["iris"] - L.FOLLOW["cloth"]) * (LOOK_AT - (L.W - L.WINDOW[0]) / 2), SP.EYE[1] - 2.0)
RADIUS, PUPIL = 47.0, 16.5
BOX = (1036, 112, 1660, 286)                                    # layer px: x0, y0, x1, y1


def grids(s, box=BOX):
    x0, y0, x1, y1 = box
    return np.meshgrid(x0 + (np.arange(int((x1 - x0) * s)) + .5) / s, y0 + (np.arange(int((y1 - y0) * s)) + .5) / s)


def veins(C, R, s):
    """Silk threads that branch from the eye's corners toward the iris."""
    from PIL import Image, ImageDraw
    h, w = C.shape
    q = 2
    im = [Image.new("L", (w * q, h * q), 0) for _ in range(2)]
    dr = [ImageDraw.Draw(i) for i in im]
    rng = np.random.default_rng(11)

    def grow(p, a, ln, wd, side, depth):
        pts = [p]
        for _ in range(int(ln / 2.2)):
            a += rng.normal(0, .16)
            tx, ty = CENTRE[0] - p[0], CENTRE[1] - p[1]
            want = np.arctan2(ty, tx)
            a += .05 * np.sin(want - a)
            p = (p[0] + 2.2 * np.cos(a), p[1] + 2.2 * np.sin(a))
            if np.hypot(CENTRE[0] - p[0], CENTRE[1] - p[1]) < RADIUS + 7:
                break
            pts.append(p)
            if depth < 2 and rng.uniform() < .055:
                grow(p, a + rng.choice([-1, 1]) * rng.uniform(.4, .9), ln * .5, wd * .68, side, depth + 1)
        if len(pts) > 2:
            dr[side].line([((x - BOX[0]) * s * q, (y - BOX[1]) * s * q) for x, y in pts], fill=255, width=max(1, int(round(wd * s * q))), joint="curve")
    for k in range(10):
        sd = k % 2
        x = CENTRE[0] + (1 if sd else -1) * rng.uniform(150, 205)
        y = CENTRE[1] + rng.uniform(-52, 52)
        grow((x, y), np.pi if sd else 0.0, rng.uniform(70, 150), rng.uniform(.8, 1.35), k % 2, 0)
    return [np.asarray(i.resize((w, h), Image.LANCZOS), np.float32) / 255 for i in im]


def back(s=3.0):
    """The eyeball without its iris's colours: (sRGB, alpha)."""
    C, R = grids(s)
    x, y = C - CENTRE[0], R - CENTRE[1]
    r, a = np.hypot(x, y), np.arctan2(y, x)
    # satin on a ball: the threads run round it like the lines of a globe, the light comes from the upper left, the sky's own
    # colours lie in its shade
    nx, ny = np.clip(x / 236, -.98, .98), np.clip(y / 104, -.98, .98)
    nz = np.sqrt(np.clip(1 - nx * nx - ny * ny, .02, 1))
    li = np.clip((-.46 * nx - .56 * ny + .69 * nz) * .72 + .28, 0, 1)
    lat = y / np.sqrt(np.clip(1 - (x / 330) ** 2, .05, 1))
    th = .5 + .5 * np.sin(lat * 2 * np.pi / 1.7 + .7 * np.sin(C / 11.0))
    sheen = np.exp(-((lat + 25 + 6 * np.sin(x / 50)) / 11.0) ** 2) * np.exp(-((x + 46) / 120.0) ** 2)
    Lw = np.clip(.50 + .45 * li ** .9 + .030 * (th - .5) + .05 * sheen, 0, .985)
    shade = 1 - li
    low = np.clip(ny * 1.3 + .5, 0, 1)
    low = (low * low * (3 - 2 * low))[..., None]
    white = K.oklch(Lw, .022 + .085 * shade ** 1.5, 92.0 + 0 * x)
    cool = K.oklch(Lw * .98, .03 + .10 * shade ** 1.3, 312.0 + 0 * x) * (1 - low) + K.oklch(Lw * .98, .03 + .09 * shade ** 1.3, 206.0 + 0 * x) * low
    m = np.clip(shade * 1.7 - .25, 0, 1)[..., None]
    white = white * (1 - m) + cool * m
    pink = np.exp(-((np.abs(x) - 205) / 60) ** 2) * .55
    white = white + (K.oklch(.72, .11, 350) - white) * pink[..., None]
    v = veins(C, R, s)
    for k, hue in enumerate((205, 345)):
        white = white + (K.oklch(.62, .14, hue) - white) * (v[k] * .60)[..., None]
    # left of the eyeball: the inside of the sky, dark, with a few stars, for the narrow end of the cut
    n = kit.vnoise(np.stack([C / 60, R / 60], -1), 41, 4)
    void = K.oklch(np.clip(.17 + .05 * n, 0, 1), .08, 290 + 25 * n)
    rng = np.random.default_rng(6)
    for _ in range(70):
        cx, cy = rng.uniform(BOX[0], CENTRE[0] - 190), rng.uniform(170, 224)
        void = np.maximum(void, (np.clip(1 - np.hypot(C - cx, R - cy) / rng.uniform(.5, 1.3), 0, 1) ** .7)[..., None] * np.array([1, .95, .8]))
    e = np.clip((x + 212 + 6 * np.sin(R / 7)) / 12, 0, 1)[..., None]
    rgb = void * (1 - e) + white * e * (1 - .55 * np.clip(1 - (x + 206) / 34, 0, 1) * (x > -212))[..., None]
    # the iris's bed: near black, so that the running colours are all one sees; its rim a dark ring
    i = np.clip((RADIUS + 1.6 - r) * s / 2 + .5, 0, 1)[..., None]
    rgb = rgb * (1 - i) + K.oklch(.17, .06, 290) * i
    glow = np.exp(-np.clip(r - RADIUS, 0, None) / 5.0)[..., None] * (1 - i)
    rgb = rgb * (1 - .46 * glow)
    return rgb.clip(0, 1), np.ones(C.shape, np.float32)


def iris_box():
    k = int(np.ceil(RADIUS + 3))
    x, y = int(round(CENTRE[0])), int(round(CENTRE[1]))
    return (x - k, y - k, x + k, y + k)


def flow(s=4.0):
    """The iris's three pictures: twelve petals that open for ever, drawn in thread."""
    C, R = grids(s, iris_box())
    x, y = C - CENTRE[0], R - CENTRE[1]
    r, a = np.hypot(x, y), np.arctan2(y, x)
    q = np.clip((r - PUPIL) / (RADIUS - PUPIL), 0, 1.2)
    fold = np.abs(((a * 6 / np.pi) % 2) - 1)                      # 0..1..0 twelve times: the kaleidoscope's mirrors
    f = -(10.5 * q ** .85) + 2.6 * np.cos(fold * np.pi) * np.sin(q * np.pi) + 1.5 * np.cos(fold * np.pi * 2 + q * 7)
    f = -f
    inside = np.clip((RADIUS - r) * s / 2 + .5, 0, 1) * np.clip((r - PUPIL + 2) * s / 2 + .5, 0, 1)
    # satin stitch: threads that run outward, split in two rows
    row = (q > .52 + .10 * np.sin(a * 24)).astype(float)
    n = 150
    t = np.abs((((a + row * .02) * n / (2 * np.pi)) % 1) - .5) * 2
    thread = .62 + .38 * np.clip(1.25 - t ** 3, 0, 1)
    gap = 1 - .35 * np.exp(-((q - .52 - .10 * np.sin(a * 24)) / .03) ** 2)
    limb = (1 - .72 * np.clip((q - .80) / .2, 0, 1) ** 1.5) * (.55 + .45 * np.clip(q / .16, 0, 1))
    shade = inside * thread * gap * limb
    lo, hi, sd = K.oklch(.40, .15, 300), K.oklch(.86, .16, 88), K.oklch(.66, .20, 350)
    lo2, hi2, sd2 = K.oklch(.36, .13, 280), K.oklch(.80, .14, 185), K.oklch(.62, .17, 255)
    m = np.clip(q, 0, 1)[..., None]
    L0, H0, S0 = lo * (1 - m) + lo2 * m, hi * (1 - m) + hi2 * m, sd * (1 - m) + sd2 * m
    mean = (L0 + H0 + S0) / 3 * 1.12
    p, z = (H0 - L0) / 2, (S0 - mean) * .8
    sw = np.sqrt(p * p + z * z)
    k = np.minimum(1, .5 * mean / np.maximum(sw, 1e-4))
    p, z = p * k, z * k
    out = []
    for j in range(3):
        w = f - j * 2 * np.pi / 3
        out.append(((mean / 3 + (2 / 3) * (p * np.cos(w)[..., None] + z * np.sin(w)[..., None])) * shade[..., None]).clip(0, 1).astype(np.float32))
    return out


def pupil(s=4.0, room=None):
    """The pupil, over the running colours: dark, and in it a small lit room with a bed. ``room``: a picture to put there."""
    C, R = grids(s, iris_box())
    x, y = C - CENTRE[0], R - CENTRE[1]
    r = np.hypot(x, y)
    al = np.clip((PUPIL + .6 * np.sin(np.arctan2(y, x) * 12) - r) * s / 2 + .5, 0, 1)
    rgb = np.zeros(C.shape + (3,), np.float32) + K.oklch(.11, .04, 290)
    if room is not None:
        from PIL import Image
        w, h = 25.0, 25.0 * room.shape[0] / room.shape[1]
        im = np.asarray(Image.fromarray((room.clip(0, 1) * 255).astype(np.uint8)).resize((int(w * s), int(h * s)), Image.LANCZOS), np.float32) / 255
        cx, cy = C.shape[1] // 2, C.shape[0] // 2 + int(1.5 * s)
        Y0, X0 = cy - im.shape[0] // 2, cx - im.shape[1] // 2
        yy, xx = np.mgrid[0:im.shape[0], 0:im.shape[1]]
        soft = np.clip(1.25 - np.hypot((xx / im.shape[1] - .5) * 2, (yy / im.shape[0] - .5) * 2), 0, .35)[..., None] / .35
        rgb[Y0:Y0 + im.shape[0], X0:X0 + im.shape[1]] = rgb[Y0:Y0 + im.shape[0], X0:X0 + im.shape[1]] * (1 - soft) + im * soft
    # the shine of a wet eye: a window with four panes
    for wx in (0, 1):
        for wy in (0, 1):
            cx, cy = -19.5 + wx * 8.4, -22.5 + wy * 8.0
            d = np.maximum(np.abs(x + .12 * y - cx) - 3.4, np.abs(y - .10 * x - cy) - 3.2)
            k = np.clip(-d * s / 2 + .5, 0, 1) * (.92 if wx + wy < 2 else .7)
            rgb = rgb * (1 - k[..., None]) + np.array([1.0, .98, .93]) * k[..., None]
            al = np.maximum(al, k)
    return rgb.clip(0, 1), al


if __name__ == "__main__":
    from PIL import Image
    s = 3.0
    rgb, _ = back(s)
    fl = flow(s)
    pr, pa = pupil(s)
    x0, y0, x1, y1 = iris_box()
    out = []
    for t in (0, .33):
        im = rgb.copy()
        X, Y = int((x0 - BOX[0]) * s), int((y0 - BOX[1]) * s)
        h, w = pa.shape
        sub = im[Y:Y + h, X:X + w] + SP.shown(fl, t)
        im[Y:Y + h, X:X + w] = sub.clip(0, 1) * (1 - pa[..., None]) + pr * pa[..., None]
        out.append(im[60:-60, 500:1500])
    Image.fromarray((np.concatenate(out) * 255).astype(np.uint8)).save(L.OUT / "iris_test.png")

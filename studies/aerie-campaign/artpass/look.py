"""The finish of Highgale's rooms since the seventh pass: ``art.py finish --look 2`` (README, *The finish and the weather*).

The village's finish (studies/village-cave-campaign/artpass/finish.py, and the Vivi study's ``develop`` under it) repaints a
render in brush strokes and pulls its values onto the mood rooms' band with one curve, three times over. On this campaign's
pale stone that did harm: the curve is steep where most of the picture's values lie, so a grain nobody would see became the
strongest thing on a floor; the strokes then drew that grain as short curling worms, the Mist as whirls of coloured dashes,
and the sharpening gave every joint a navy line. The original rooms have none of it: natural stone, soft light, smooth cloud.

This keeps that finish's order, its mood band, its warmth, its lamps, its cut into front pieces and every option of it that
still means something, and changes how the picture is made:

    values    the picture is split into its broad light and shade and its fine grain. The curve moves the broad part only
              and never steeper than ``--slope``; the grain keeps about its own strength (``--grain``)
    form      a little contrast at the size of a stone (``--form``), with no halo, and at a game pixel's (``--crisp``)
    colour    as before; sunlight a breath warm and shade a breath blue (``--split``), cloth and tiles and plants fuller than the
              stone (``--accent``); the darkest tones lose part of their colour (``--navy``), so a gap is dark and not blue
    air       ``--sea level,height,scale,gain``: the Mist is painted as a sea of cloud where the render's own depth says it lies,
              and lies softly against the rock; several seas stand with a ``/`` between them (``sea`` below has the rest of what each
              takes). ``--air near,far,amount``: far things pale a little
    holes     a pixel or two where the scene does not quite close takes its neighbours' colour (``close``)
    light     ``--bloom``: bright places spill a little light round them
    surface   no strokes. ``--smooth``: a little edge-keeping smoothing, the last of a render's hardness
    twins     ``--like <tag>`` grades this render with the very curves the finish of <tag> settled on: the same room without its
              flags, with its doors half open, without its mirror, comes out the same everywhere but there
    a test    ``--flat 1`` writes out/<key>/flat_<tag>.png and nothing else

``develop`` takes the place of the Vivi study's in the village's finish; nothing else of that file changes.
"""
import json

import numpy as np
from PIL import Image
from scipy import ndimage

PS = (2, 10, 25, 50, 75, 90, 98)
OPTIONS = {"slope": 2.2, "grain": 1.0, "form": 0.3, "bloom": 0.2, "navy": 0.5, "sea": "", "air": "", "smooth": 0.0, "split": 0.35, "accent": 0.35,
           "crisp": 0.3, "like": ""}
SET = dict(OPTIONS)
FLAT = False                                   # --flat 1: write out/<key>/flat_<tag>.png and stop (a test leaves the room's art alone)
ROOM = None                                    # the room being finished (its camera, for the air): art.py puts it here


# --------------------------------------------------------------------------- tools
def _box(a, r):
    return ndimage.uniform_filter(a, 2 * r + 1, mode="nearest")


def _to(a, w, h):
    return np.asarray(Image.fromarray(a.astype(np.float32), "F").resize((w, h), Image.BILINEAR))


def guided(v, r, eps):
    """An edge-keeping smooth of ``v`` (He's guided filter, the picture its own guide): steps larger than about the root of
    ``eps`` stay where they are, all else is smoothed over ``r`` pixels. Large radii are worked out at a quarter size."""
    h, w = v.shape
    s = 4 if r >= 16 else 1
    q = v[:h // s * s, :w // s * s].reshape(h // s, s, w // s, s).mean((1, 3)) if s > 1 else v
    k = max(1, r // s)
    m = _box(q, k)
    c = _box(q * q, k) - m * m
    a = c / (c + eps)
    b = m * (1 - a)
    a, b = _box(a, k), _box(b, k)
    if s > 1:
        a, b = _to(a, w, h), _to(b, w, h)
    return a * v + b


def noise(x, y, octaves=4, seed=0):
    """Soft value noise 0..1 at any points (the kit's ``fbm`` without Blender)."""
    def h(i, j, s):
        n = (i * 374761393 + j * 668265263 + s * 1442695041) & 0xFFFFFFFF
        n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
        return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0
    tot, amp, norm = 0.0, 1.0, 0.0
    for o in range(octaves):
        X, Y = x * 2 ** o, y * 2 ** o
        xi, yi = np.floor(X).astype(np.int64), np.floor(Y).astype(np.int64)
        u, v = X - xi, Y - yi
        u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
        a, b, c, d = h(xi, yi, seed + o), h(xi + 1, yi, seed + o), h(xi, yi + 1, seed + o), h(xi + 1, yi + 1, seed + o)
        tot = tot + amp * (a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v)
        norm += amp
        amp *= 0.5
    return tot / norm


# --------------------------------------------------------------------------- values
def value_curve(base, targets, slope):
    """The one curve that takes the broad values' percentiles toward the mood band, no steeper than ``slope`` and with no
    corner in it, exact at the median."""
    b = base[::3, ::3].ravel()
    lit = b[b > 0.03]                                         # what a room is cut away from (black, or nearly) is not part of the picture's light
    cur = np.percentile(lit if len(lit) > 0.3 * len(b) else b, PS)
    want = np.array([sum(targets[f"v{p:02d}"]["mood"]) / 200.0 for p in PS])
    xs = np.concatenate([[0.0], cur, [1.0]])
    ys = np.concatenate([[max(0.0, want[0] - 0.05)], want, [min(1.0, want[-1] + 0.08)]])
    xs = np.maximum.accumulate(xs + np.arange(len(xs)) * 1e-4)
    X = np.linspace(0, 1, 513)
    d = np.diff(np.interp(X, xs, ys)) * 512
    d = np.clip(ndimage.gaussian_filter1d(d, 14, mode="nearest"), 0.15, slope)
    Y = np.concatenate([[0.0], np.cumsum(d) / 512])
    Y += want[3] - np.interp(cur[3], X, Y)
    return X, np.clip(Y, 0, 1)


def grade_values(VF, img, targets, form=True, curve=None):
    """``img`` with its broad values on the band. Returns ``(picture, curve)``; a ``curve`` given is used as it is."""
    v = VF.lum(img)
    base = guided(v, max(8, int(40 * min(img.shape[1], 1536) / 1536.0)), 0.0025)
    X, Y = curve if curve is not None else value_curve(base, targets, SET["slope"])
    slope = np.interp(base, X, np.gradient(Y, X))
    out = np.interp(base, X, Y) + (v - base) * np.clip(slope, 0.6, 1.35) * SET["grain"]
    if form and SET["form"] > 0:
        near = guided(out, 12, 0.004)
        out = out + (near - guided(near, 60, 0.02)) * SET["form"]
    out = np.clip(out, 0, 1)
    pic = img * ((out + 0.006) / (v + 0.006))[..., None]
    return (pic / np.maximum(pic.max(-1, keepdims=True), 1.0)).clip(0, 1), (X, Y)


# --------------------------------------------------------------------------- colour
def quiet_darks(VF, img, amount):
    """The darkest tones lose ``amount`` of their colour: a joint, a doorway's inside, the shade under a step."""
    v = VF.lum(img)[..., None]
    t = np.clip(v / 0.17, 0, 1)
    k = (1 - amount) + amount * t * t * (3 - 2 * t)
    return (v + (img - v) * k).clip(0, 1)


def split(VF, img, amount):
    """Sunlight a little warm, shade a little blue-violet, each pixel's value kept: what sun and sky do to pale stone."""
    v = VF.lum(img)
    t = np.clip((v - 0.3) / 0.45, 0, 1)
    t = (t * t * (3 - 2 * t))[..., None]
    cold, warm = np.array([0.93, 0.965, 1.13]), np.array([1.045, 1.0, 0.915])
    out = img * ((1 - t) * (1 + (cold - 1) * amount) + t * (1 + (warm - 1) * amount))
    return (out * (v / np.maximum(VF.lum(out), 1e-4))[..., None]).clip(0, 1)


def accents(VF, img, amount):
    """What has a colour gets more of it; what is stone stays stone. (One scale for the whole picture is set by the stone, which is
    most of it, and left the cloth, the tiles and the plants duller than the original rooms' .)"""
    v = VF.lum(img)[..., None]
    s = (VF.hsb_s(img) / 100.0)[..., None]
    r, g, b = img[..., 0:1], img[..., 1:2], img[..., 2:3]
    stone = np.clip((r - b) / np.maximum(r, 1e-3) * 4, 0, 1) * np.clip((g - b) / np.maximum(r - b, 1e-3) * 2.4 - 0.2, 0, 1)      # sunlit stone and earth: red over green over blue
    t = np.clip((s - 0.2 - 0.28 * stone) / 0.3, 0, 1) * np.clip(v / 0.12, 0, 1)
    k = 1 + amount * t * t * (3 - 2 * t)
    out = v + (img - v) * k
    return (out / np.maximum(out.max(-1, keepdims=True), 1.0)).clip(0, 1)


# --------------------------------------------------------------------------- air
def _world(depth):
    """Each pixel's place in the world (east, north, up), at half the picture's size, from the render's depth."""
    cam = json.loads((ROOM.out / "cam.json").read_text(encoding="utf-8"))
    h, w = depth.shape
    H, W = h // 2, w // 2
    z = np.where(np.isfinite(depth) & (depth < 1e8), depth, np.nan)[:H * 2:2, :W * 2:2] / cam["scale"]
    b = cam["blender"]
    loc = np.array(b["location"], float) / cam["scale"]
    F, R, V = (np.array(b[k], float) for k in ("forward", "right", "vertical"))
    gw, gh = cam["range"]
    r = ((np.arange(W) + 0.5) * gw / W - gw / 2.0) / cam["proj"]
    v = (gh / 2.0 - (np.arange(H) + 0.5) * gh / H) / (cam["proj"] * cam["k"])
    D = F[None, None, :] + r[None, :, None] * R[None, None, :] + v[:, None, None] * V[None, None, :]
    return loc[None, None, :] + z[..., None] * D, z


WARP, FALL, SLOPE, HOLLOW = 0.35, 0.62, 0.12, 2.2          # how far the cloud's heads are drawn out of round; how much each smaller size
                                                          # keeps of the last; the weight of the sun's side; of the hollows


def billow(x, n, foot, octaves=6, seed=0):
    """A cloud's top seen from above, about 0..1: round heads with creases between them, big ones carrying small ones. ``foot``
    is how much of the ground (in the units of x, n) one pixel covers: a head smaller than that is left out, so the far sea is
    smooth and does not flicker."""
    wx, wn = noise(x * 0.9 + 7.1, n * 0.9, 3, seed + 50) - 0.5, noise(x * 0.9, n * 0.9 + 4.3, 3, seed + 60) - 0.5
    x, n = x + WARP * wx, n + WARP * wn
    tot, norm, amp, f = 0.0, 0.0, 1.0, 1.0
    ca, sa = 0.8, 0.6                                              # each size turned from the last: noise has a grain along its axes
    for o in range(octaves):
        keep = np.clip(1.6 - 3.0 * foot * f, 0, 1)                # an octave goes as its heads near two pixels
        v = np.abs(2.0 * noise(x * f + 13.7 * o, n * f - 9.1 * o, 1, seed + o) - 1.0)
        v = 1.0 - (1.0 - np.minimum(v, 1.0)) ** 2                 # round on top, a crease at the bottom
        tot = tot + amp * (keep * v + (1 - keep) * 0.62)
        norm += amp
        amp *= FALL
        f *= 2.07
        x, n = ca * x - sa * n, sa * x + ca * n
    return tot / norm


def sea(VF, img, depth, spec):
    """THE MIST AS A SEA OF CLOUD: ``--sea level,height,scale,gain[,thick[,quiet[,keep[,from[,to[,low]]]]]]``. The render gives where it lies and its broad
    light (blue in a gorge, pale in the open); its form is painted here, in the ground's own perspective: heads ``height`` high
    and about ``scale`` across, lit from the sun's side, standing on ``level`` (the Mist's own level in the scene). It lies against
    rock softly, up to ``thick`` above the cloud's top there (height by default), so no puff cuts a cliff in a hard line. ``gain``
    how strong the light and shade is (0.3); ``quiet`` how far off, in world units, it goes calm (0: nowhere); ``keep`` how much of the scene's own puffs shows
    through (0: none; the Watch Steps' are good ones). ``from``, ``to``: only what lies that far from the camera (a room that shows
    a bank close under it and the open sea far below gives two, with a ``/`` between). ``low``: and nothing of the scene that lies
    lower than this (a bank in the head of a cleft, over a deeper sea already painted: without it the cleft's two sides stood as
    straight lines in the sea in front of them)."""
    p = [float(v) for v in spec.split(",")]
    level, high, scale, gain = p[:4]
    thick = p[4] if len(p) > 4 and p[4] > 0 else high
    quiet = p[5] if len(p) > 5 else 0.0
    keep = p[6] if len(p) > 6 else 0.0
    here, there = p[7] if len(p) > 7 else 0.0, p[8] if len(p) > 8 else 1e12
    P, z = _world(depth)
    H, W = z.shape
    h, w = img.shape[:2]
    cam = json.loads((ROOM.out / "cam.json").read_text(encoding="utf-8"))
    b = cam["blender"]
    loc = np.array(b["location"], float) / cam["scale"]
    F, R, V = (np.array(b[k], float) for k in ("forward", "right", "vertical"))
    gw, gh = cam["range"]
    r = ((np.arange(W) + 0.5) * gw / W - gw / 2.0) / cam["proj"]
    v = (gh / 2.0 - (np.arange(H) + 0.5) * gh / H) / (cam["proj"] * cam["k"])
    D = F[None, None, :] + r[None, :, None] * R[None, None, :] + v[:, None, None] * V[None, None, :]
    down = np.minimum(D[..., 2], -0.004)
    up = np.where(np.isfinite(P[..., 2]), P[..., 2], -1e9)
    dist = np.nan_to_num(z, nan=1e11)
    up = np.where((dist >= here) & (dist < there), up, 1e9)              # (out of its reach: as if it stood high above it)
    surface = up < level + 1.6 * high                                    # the Mist, and rock that has gone into it
    if surface.mean() < 0.002:
        return img
    near = ndimage.binary_dilation(up < level + high + thick * 1.1, iterations=6)      # worked out where it can be seen, no further
    pix = gw / W / cam["proj"]                                           # what a pixel covers, along the ground and across it

    def at(t, dx, dn, dz):
        return (loc[0] + dx * t) / scale, (loc[1] + dn * t) / scale, np.sqrt((t * pix) * (t * pix / np.maximum(-dz, 0.02))) / scale
    # what is smooth is worked out on every second pixel each way: where the sight line meets the big heads' tops, and the slope
    # of those toward the sun
    few = ndimage.binary_dilation(near, iterations=3)[::2, ::2]
    d3 = [D[::2, ::2, 0][few], D[::2, ::2, 1][few], down[::2, ::2][few]]
    t = (level + 0.6 * high - loc[2]) / d3[2]
    for _ in range(4):
        x, n, foot = at(t, *d3)
        t = 0.5 * t + 0.5 * (level + high * billow(x, n, foot, 2) - loc[2]) / d3[2]
    x, n, foot = at(t, *d3)
    d = np.maximum(0.05, 1.5 * foot)
    q = np.hypot(0.55, 0.30)
    rise = (billow(x + 0.55 / q * d, n + 0.30 / q * d, foot, 4) - billow(x - 0.55 / q * d, n - 0.30 / q * d, foot, 4)) / (2 * d)     # rising away from the sun: lit
    wide = SLOPE * rise + 0.7 * (noise(x * 0.33 + 5.0, n * 0.33, 2, 91) - 0.5)
    T, G = (level + 0.6 * high - loc[2]) / down[::2, ::2], np.zeros(few.shape)
    T[few], G[few] = t, wide
    t, wide = _to(T, W, H)[near], _to(G, W, H)[near]
    x, n, foot = at(t, D[..., 0][near], D[..., 1][near], down[near])
    cc = billow(x, n, foot)
    l = wide + HOLLOW * (cc - 0.6)
    if quiet > 0:
        l = l * np.clip(1.25 - t / quiet, 0.12, 1)
    lit, c = np.zeros((H, W)), np.full((H, W), 0.6)
    lit[near], c[near] = l, cc
    lit = np.tanh(ndimage.gaussian_filter(lit, 0.8) * 1.2)
    small = np.stack([_to(img[..., k], W, H) for k in range(3)], -1)
    pure = (up < level + 0.9 * high).astype(np.float32)
    col, wgt = 0.0, 0.0
    for sg, k in ((26.0, 1.0), (90.0, 0.06), (260.0, 0.003)):
        wgt = wgt + k * ndimage.gaussian_filter(pure, sg)
        col = col + k * np.stack([ndimage.gaussian_filter(small[..., q] * pure, sg) for q in range(3)], -1)
    body = col / np.maximum(wgt, 1e-6)[..., None]
    # its hue is the palette's lavender whatever the grade did to it (STYLE.md: body #c9c6d8, deep #8e90ad, sunlit top #e9e6ee)
    # (and never nearly white: there is no light left to paint with, and the open sea of a sunny room came out as cotton)
    v = VF.lum(body)[..., None]
    low = np.where(v > 0.72, 0.72 + 0.35 * (v - 0.72), v)
    body, v = body * low / np.maximum(v, 1e-6), low
    q = np.clip((v - 0.35) / 0.4, 0, 1)
    hue = (1 - q) * np.array([0.557, 0.565, 0.678]) / 0.575 + q * np.array([0.788, 0.776, 0.847]) / 0.788
    body = 0.3 * body + 0.7 * v * (1 + 1.2 * (hue - 1))      # (a little stronger: the light and shade painted on it takes some away)
    k = lit[..., None]
    room = 1.0 - body                                                    # a light goes part of the way to white, a dark part of the way down
    cloud = np.where(k > 0, body + k * gain * 1.1 * room * np.array([1.0, 0.985, 0.95]), body * (1 + k * gain * np.array([1.0, 0.95, 0.72])))
    if keep > 0:
        own = VF.lum(small)[..., None]
        own = own * ((1 - np.clip((own - 0.35) / 0.4, 0, 1)) * np.array([0.557, 0.565, 0.678]) / 0.575 + np.clip((own - 0.35) / 0.4, 0, 1) * np.array([0.788, 0.776, 0.847]) / 0.788)
        m = (keep * ndimage.gaussian_filter(pure, 2.0) * pure)[..., None]
        cloud = cloud * (1 - m) + own.clip(0, 1) * m
    top = level + high * c
    a = np.clip((top + thick - up) / thick, 0, 1)
    a = a * a * (3 - 2 * a)
    # what is thin (smoke, a wisp) has the Mist's depth on some pixels and its own on their neighbours: painted pixel by pixel it
    # was sand. There the share of them says how thin it is, and that much of the cloud shows; a rope keeps its line
    b = a > 0.5
    odd = ndimage.uniform_filter((b != ndimage.median_filter(b, 3)).astype(np.float32), 11)
    if odd.max() > 0.05:
        thin = ndimage.gaussian_filter(np.clip((odd - 0.04) / 0.08, 0, 1), 3.0)
        solid = ndimage.binary_dilation(ndimage.binary_erosion(a < 0.05, iterations=2), iterations=2)
        a = np.where(solid, a, a * (1 - thin) + ndimage.gaussian_filter(a, 5.0) * thin)
    if len(p) > 9:
        f = np.clip((up - p[9]) / 250.0, 0, 1)
        a = a * f * f * (3 - 2 * f)
    a = ndimage.gaussian_filter(a, 0.8)
    a = _to(a, w, h)[..., None]
    cloud = np.stack([_to(cloud[..., q], w, h) for q in range(3)], -1)
    return (img * (1 - a) + cloud * a).clip(0, 1)


def air(VF, img, depth):
    """Far things pale a little toward the sky's light: ``--air near,far,amount[,r,g,b]`` in world units from the camera."""
    p = [float(v) for v in str(SET["air"]).split(",")]
    near, far, amount = p[:3]
    colr = np.array(p[3:6]) if len(p) >= 6 else np.array([0.71, 0.71, 0.80])
    cam = json.loads((ROOM.out / "cam.json").read_text(encoding="utf-8"))
    z = np.where(np.isfinite(depth), depth, 1e9) / cam["scale"]
    a = (np.clip((z - near) / (far - near), 0, 1) ** 1.2 * amount)[..., None]
    return img * (1 - a) + colr * a


# --------------------------------------------------------------------------- light
def bloom(VF, img, amount, start=0.62):
    """Bright places spill light round them, near and far."""
    h, w = img.shape[:2]
    hi = (np.clip((VF.lum(img) - start) / (1 - start), 0, 1) ** 1.5)[..., None] * img
    hi = np.stack([_to(hi[..., c], w // 4, h // 4) for c in range(3)], -1)
    k = w / 1536.0 if w <= 1536 else 1.0
    g = sum(np.stack([ndimage.gaussian_filter(hi[..., c], s * k) for c in range(3)], -1) * q for s, q in ((2.5, 0.45), (8.0, 0.33), (24.0, 0.22)))
    g = np.stack([_to(g[..., c], w, h) for c in range(3)], -1) * np.array([1.03, 1.0, 0.95]) * amount
    return 1 - (1 - img) * (1 - np.clip(g, 0, 1))


# --------------------------------------------------------------------------- the whole of it
def close(lin, depth, most=40):
    """Where two pieces of a scene do not quite meet, a pixel or two shows what is behind the world: a light fleck at the foot of a dark
    wall. A hole that small takes the colour and the depth of what stands round it. (``art.py seams`` counts them; none, nothing is done.)"""
    lab, n = ndimage.label(~(depth < 1e8), structure=np.ones((3, 3)))
    if not n:
        return lin, depth
    size = np.bincount(lab.ravel())
    size[0] = most + 1
    hole = (size <= most)[lab]
    if not hole.any():
        return lin, depth
    edge = ndimage.binary_dilation(hole, iterations=2)        # the render's own filter has mixed the hole into what is next to it
    keep = (~edge).astype(np.float32)
    w = ndimage.gaussian_filter(keep, 2.0) + 1e-6
    lin, depth = lin.copy(), depth.copy()
    for c in range(3):
        lin[..., c] = np.where(edge, ndimage.gaussian_filter(lin[..., c] * keep, 2.0) / w, lin[..., c])
    i = ndimage.distance_transform_edt(hole, return_distances=False, return_indices=True)
    depth[hole] = depth[i[0][hole], i[1][hole]]
    print(f"    closed {int(hole.sum())} open pixels")
    return lin, depth


def develop(VF, lin, depth, brief, a, index=None, frozen=None):
    """One render -> one picture. The same call and the same return as the Vivi study's ``develop``."""
    tg = brief["targets"]
    old = {}
    if SET["like"]:
        with np.load(ROOM.out / f"look_{SET['like']}.npz") as z:
            old = {k: z[k] for k in z.files}
    lin, depth = close(lin, depth)
    img = np.clip(VF.tone(lin, a.exposure), 0, 1)
    if a.haze > 0:
        img = VF.haze(img, depth, a.haze_near, a.haze_far, (0.36, 0.52, 0.47), a.haze)
    if a.vignette > 0:
        img = VF.vignette(img, a.vignette)
    img = VF.split_tone(img, (1.0 + a.warm, 1.0, 1.0 - a.warm * 1.6), (1.0 + a.warm * 0.15, 1.0, 1.0 - a.warm * 0.1))
    img, c1 = grade_values(VF, img, tg, curve=old.get("c1"))
    if SET["split"] > 0:
        img = split(VF, img, SET["split"])
    img, sat = VF.saturation_to(img, sum(tg["s50"]["mood"]) / 2 + a.sat_bias, warm_gain=a.warm_gain, green_gain=a.green_gain,
                                k=float(old["sat"]) if old else None)
    if SET["accent"] > 0:
        img = accents(VF, img, SET["accent"])
    if SET["navy"] > 0:
        img = quiet_darks(VF, img, SET["navy"])
    if SET["air"]:
        img = air(VF, img, depth)
    for spec in [q for q in str(SET["sea"]).split("/") if q.strip()]:
        img = sea(VF, img, depth, spec)
    if SET["smooth"] > 0:
        img = img * (1 - SET["smooth"]) + VF.kuwahara(img, max(2, int(round(3 * img.shape[1] / 1536.0)) if img.shape[1] < 1536 else 3)) * SET["smooth"]
    if SET["bloom"] > 0:
        img = bloom(VF, img, SET["bloom"])
    img, c2 = grade_values(VF, img, tg, form=False, curve=old.get("c2"))      # where the values stand after all that, put on the band once more
    if SET["crisp"] > 0:                                      # and an edge a game pixel wide, on the value alone: no coloured line
        v = VF.lum(img)
        fine = v - ndimage.gaussian_filter(v, 3.2 * min(img.shape[1], 1536) / 1536.0)
        nv = np.clip(v + np.clip(fine, -0.12, 0.12) * SET["crisp"], 0, 1)
        img = img * ((nv + 0.006) / (v + 0.006))[..., None]
        img = img / np.maximum(img.max(-1, keepdims=True), 1.0)
    tag = getattr(a, "tag", None)
    if tag and not old:
        np.savez(ROOM.out / f"look_{tag}.npz", c1=np.array(c1), c2=np.array(c2), sat=sat)
    return np.clip(img, 0, 1), {}


def only_flat(save):
    """``save`` for a test: the picture is written and the finish ends there, before anything is cut."""
    def run(img, path):
        save(img, path)
        print("wrote", path, "(--flat 1: the room's art is not touched)")
        raise SystemExit(0)
    return run


def take(argv):
    """This file's options out of ``argv`` (the village's finish does not know them); True when ``--look 2`` was asked."""
    global FLAT
    on = False
    for name in ("look", "flat", *OPTIONS):
        flag = "--" + name
        while flag in argv:
            i = argv.index(flag)
            val = argv[i + 1]
            del argv[i:i + 2]
            if name == "look":
                on = float(val) >= 2
            elif name == "flat":
                FLAT = float(val) > 0
            else:
                SET[name] = val if isinstance(OPTIONS[name], str) else float(val)
    return on

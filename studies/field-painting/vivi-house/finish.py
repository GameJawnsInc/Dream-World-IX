#!/usr/bin/env python3
"""The paint-over: a raw Blender render -> the finished picture and its field layers.

    py studies/field-painting/vivi-house/finish.py [--room house|room] [--tag final] [--unlit nolamp]

Stages, in the order the painting guide gives them (GUIDE.md section 5):
    values   exposure and a tone curve, then the value percentiles are pulled onto the mood rooms' band
    light    distance haze from the depth pass, and darker frame edges
    colour   warm lights over quieter shadows, saturation to the mood band
    surface  the picture is repainted in brush strokes (strokes.py), coarse to fine, along the forms; the
             render's own drawing is then let back through along its strongest edges
Then the layers the engine needs: the plate, one hard-edged front piece per occluder, and the lamp glow
as an additive layer. Numbers come from the room's paint_brief/brief.json (brief.py); check.py judges the
result. ``--room`` picks the picture: the outside of the house (default) or the room inside (rooms.py).
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage, signal

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rooms
import strokes

ROOM = rooms.from_argv(sys.argv)
OUT = ROOM.out
PIECES = ROOM.pieces


def lum(rgb):
    return 0.30 * rgb[..., 0] + 0.59 * rgb[..., 1] + 0.11 * rgb[..., 2]


def to_srgb(x):
    x = np.clip(x, 0, None)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - 0.055)


def squeeze(a, mode):
    """Back from the square-pixel render (15/14 as many rows) to the engine's canvas rows."""
    h, w = a.shape[:2]
    nh = h * 14 // 15
    if a.ndim == 2:
        return np.asarray(Image.fromarray(a.astype(np.float32), "F").resize((w, nh), mode))
    return np.stack([np.asarray(Image.fromarray(a[..., c].astype(np.float32), "F").resize((w, nh), mode))
                     for c in range(a.shape[2])], -1)


def load(tag):
    d = np.load(OUT / f"render_{tag}.npz")
    return (squeeze(d["rgb"], Image.LANCZOS).clip(0, None), np.round(squeeze(d["index"], Image.NEAREST)).astype(int),
            squeeze(d["depth"], Image.BILINEAR))


# --------------------------------------------------------------------------- values
def tone(lin, exposure):
    """Scene-linear -> display 0..1, with a soft shoulder so sunlit wood does not clip to white."""
    x = lin * exposure
    x = x * (1 + x / 9.0) / (1 + x)                      # Reinhard with a white point of 3
    return to_srgb(x)


def match_values(img, targets, strength=1.0, curve=None, block=1):
    """Pull the picture's value percentiles onto the middle of the mood band: one tone curve, colour kept.
    Returns ``(picture, curve)``; pass the curve back in to give a second picture the very same treatment.
    ``block`` measures the percentiles on the picture averaged down by that much (4 = at game size, which
    is where check.py reads them: brush strokes change what an average of 16 pixels comes to)."""
    v = lum(img) * 100
    if curve is None:
        ps = [2, 10, 25, 50, 75, 90, 98]
        h, w = v.shape[0] // block * block, v.shape[1] // block * block
        cur = np.percentile(v[:h, :w].reshape(h // block, block, w // block, block).mean(axis=(1, 3)), ps)
        want = np.array([sum(targets[f"v{p:02d}"]["mood"]) / 2 for p in ps])
        xs = np.concatenate([[0.0], cur, [100.0]])
        ys = np.concatenate([[max(0.0, want[0] - 6)], want, [min(100.0, want[-1] + 9)]])
        curve = (np.maximum.accumulate(xs + np.arange(len(xs)) * 1e-4), ys)
    nv = np.interp(v, curve[0], curve[1])
    nv = v + (nv - v) * strength
    out = img * ((nv + 0.6) / (v + 0.6))[..., None]
    hi = np.maximum(out.max(-1, keepdims=True), 1.0)       # a lifted value must not clip into a new colour
    return (out / hi).clip(0, 1), curve


# --------------------------------------------------------------------------- light
def haze(img, depth, near, far, colour, amount):
    f = np.clip((depth - near) / (far - near), 0, 1) ** 1.3 * amount
    return img * (1 - f[..., None]) + np.array(colour) * f[..., None]


def vignette(img, amount):
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.hypot((xx - w / 2) / (w / 2), (yy - h * 0.48) / (h / 2))
    return img * (1 - amount * np.clip(r - 0.55, 0, 1) ** 1.6)[..., None]


# --------------------------------------------------------------------------- colour
def warmth(img):
    """0..1 per pixel: 1 where the hue is rose-to-yellow (wood, earth, flowers), 0 where it is green or blue."""
    r, g, b = img[..., 0], img[..., 1], img[..., 2]
    mx, mn = img.max(-1), img.min(-1)
    d = np.maximum(mx - mn, 1e-6)
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60.0
    dist = np.abs(((h - 20.0 + 180.0) % 360.0) - 180.0)          # degrees from orange
    return np.clip((95.0 - dist) / 40.0, 0, 1)


def saturate(img, k, shadow_k=None, warm_gain=1.0, green_gain=1.0):
    """Scale colourfulness by k. ``shadow_k`` (if given) applies in the darks, blending to k by mid value;
    the gains favour warm hues over green ones, which is the balance the village rooms measure."""
    g = lum(img)[..., None]
    if shadow_k is not None:
        t = np.clip((g - 0.12) / 0.3, 0, 1)
        k = shadow_k * (1 - t) + k * t
    w = warmth(img)[..., None]
    k = k * (warm_gain * w + green_gain * (1 - w))
    return (g + (img - g) * k).clip(0, 1)


def saturation_to(img, want, shadow_ratio=0.8, warm_gain=1.3, green_gain=0.8, k=None):
    """Find the scale that lands the picture's typical saturation (as check.py measures it) on ``want``.
    Returns ``(picture, k)``; pass ``k`` back in to reuse the scale."""
    if k is None:
        lo, hi = 0.2, 1.8
        for _ in range(14):
            k = (lo + hi) / 2
            t = saturate(img[::3, ::3], k, k * shadow_ratio, warm_gain, green_gain)
            s = np.median(hsb_s(t)[lum(t) > 0.15])
            lo, hi = (k, hi) if s < want else (lo, k)
    return saturate(img, k, k * shadow_ratio, warm_gain, green_gain), k


def split_tone(img, light=(1.06, 1.0, 0.9), shadow=(1.0, 1.0, 1.0), pivot=0.42):
    """Warm the lights, leave the shadows nearly neutral: what the mood rooms measure."""
    v = lum(img)
    t = np.clip((v - pivot * 0.5) / (1 - pivot * 0.5), 0, 1)[..., None]
    g = np.array(shadow) * (1 - t) + np.array(light) * t
    out = img * g
    return (out * (lum(img) / np.maximum(lum(out), 1e-4))[..., None]).clip(0, 1)


def hsb_s(img):
    mx, mn = img.max(-1), img.min(-1)
    return np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0) * 100


# --------------------------------------------------------------------------- surface
def kuwahara(img, radius=6, sectors=8, q=8.0):
    """Generalised Kuwahara: each pixel takes the mean of whichever nearby wedge is calmest. It flattens
    grain into strokes and keeps edges, which is most of what makes a render read as painted."""
    r = int(radius)
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1].astype(np.float32)
    rad = np.hypot(xx, yy)
    ang = np.arctan2(yy, xx)
    gauss = np.exp(-(rad ** 2) / (2 * (r / 2.2) ** 2)) * (rad <= r)
    num = np.zeros(img.shape, np.float32)
    den = np.zeros(img.shape[:2], np.float32)
    im = img.astype(np.float32)
    sq = (im * im).sum(-1)
    for i in range(sectors):
        a0 = 2 * math.pi * i / sectors
        d = np.abs(np.angle(np.exp(1j * (ang - a0))))
        wedge = np.clip(1.0 - (d - math.pi / sectors) / (math.pi / sectors * 0.6), 0, 1)
        k = gauss * wedge
        k[r, r] = gauss[r, r]
        k = (k / k.sum()).astype(np.float32)
        m = np.stack([signal.fftconvolve(np.pad(im[..., c], r, mode="reflect"), k, mode="valid") for c in range(3)], -1)
        s2 = signal.fftconvolve(np.pad(sq, r, mode="reflect"), k, mode="valid") - (m * m).sum(-1)
        w = 1.0 / (1.0 + (np.sqrt(np.clip(s2, 0, None)) * 255.0) ** q * 1e-6)
        w = np.maximum(w, 1e-12)
        num += m * w[..., None]
        den += w
    return (num / den[..., None]).clip(0, 1)


def sharpen(img, sigma, amount):
    blur = np.stack([ndimage.gaussian_filter(img[..., c], sigma) for c in range(3)], -1)
    return (img + (img - blur) * amount).clip(0, 1)


def drawing(img, lo=0.05, hi=0.22):
    """0..1 per pixel: 1 on the picture's strongest edges (a silhouette, a plank's gap, a crack), 0 on its
    surfaces. Strokes are let go there so the drawing under the paint stays as sharp as the render made it."""
    v = ndimage.gaussian_filter(lum(img).astype(np.float32), 0.9)
    g = np.hypot(ndimage.sobel(v, axis=1), ndimage.sobel(v, axis=0)) / 4.0
    e = np.clip((g - lo) / (hi - lo), 0, 1)
    return ndimage.gaussian_filter(ndimage.maximum_filter(e, 3), 1.0)


# --------------------------------------------------------------------------- the whole pass
def develop(lin, depth, brief, a, index=None, frozen=None):
    """One render -> one picture. Returns ``(picture, frozen)``: the curves and scale it settled on. Give
    ``frozen`` to a second render (the lamps-out one) so the two differ only by what the lamps added."""
    fz = dict(frozen or {})
    img = tone(lin, a.exposure)
    img = haze(img, depth, a.haze_near, a.haze_far, (0.36, 0.52, 0.47), a.haze)
    img = vignette(img, a.vignette)
    if a.paint > 0 and a.strokes <= 0:
        k = kuwahara(img, a.radius)
        img = img * (1 - a.paint) + k * a.paint
    img = split_tone(img, (1.0 + a.warm, 1.0, 1.0 - a.warm * 1.6), (1.0 + a.warm * 0.15, 1.0, 1.0 - a.warm * 0.1))
    tg = brief["targets"]
    img, fz["c1"] = match_values(img, tg, a.match, fz.get("c1"))
    img, fz["k"] = saturation_to(img, sum(tg["s50"]["mood"]) / 2 + a.sat_bias, warm_gain=a.warm_gain,
                                 green_gain=a.green_gain, k=fz.get("k"))
    img, fz["c2"] = match_values(img, tg, a.match, fz.get("c2"))
    img = sharpen(img, 3.2, a.clarity)                 # contrast at the scale of one game pixel
    img = sharpen(img, 1.1, a.sharpen)
    if a.strokes > 0:
        painted, fz["plan"] = strokes.paint(img, index, fz.get("plan"), piece_ids=tuple(PIECES),
                                            jitter=a.jitter, say=print)
        if "keep" not in fz:
            # How much of the render shows through the paint, per pixel. A little everywhere; more along
            # its strongest edges (the drawing); and more wherever the strokes came out lighter or darker
            # than the render by a visible amount: the small darks between grass blades and under things,
            # and the small lights, which are the accents a painter puts in last with a fine brush.
            miss = np.abs(lum(img) - lum(painted))
            accent = ndimage.gaussian_filter(np.clip((miss - a.accent_from) / 0.07, 0, 1), 0.7)
            fz["keep"] = np.maximum.reduce([np.full(accent.shape, 1 - a.strokes, np.float32),
                                            a.strokes * a.edges * drawing(img), a.accents * accent])
        img = painted + (img - painted) * fz["keep"][..., None]
        img = sharpen(img, 3.2, a.stroke_clarity)      # the edge of one stroke against the next
        if a.soften > 0:                               # a drawn stroke's edge is harder than a brushed one
            img = np.stack([ndimage.gaussian_filter(img[..., c], a.soften) for c in range(3)], -1)
    img, fz["c3"] = match_values(img, tg, 1.0, fz.get("c3"), block=4)
    return img, fz


def save(img, path):
    Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--room", default="house", help="which picture: house (the outside) or room (the inside)")
    ap.add_argument("--tag", default="final", help="the render with the lamps lit")
    ap.add_argument("--unlit", default=None, help="the same render with the lamps out (splits off the glow layer)")
    ap.add_argument("--exposure", type=float, default=2.4)
    ap.add_argument("--strokes", type=float, default=0.9, help="how much of the picture is brush strokes")
    ap.add_argument("--edges", type=float, default=0.7, help="how much the render's edges show through them")
    ap.add_argument("--accents", type=float, default=0.85, help="how much its small darks and lights show")
    ap.add_argument("--accent-from", dest="accent_from", type=float, default=0.03,
                    help="how far (value, 0..1) a stroke must miss the render to count as a lost accent")
    ap.add_argument("--jitter", type=float, default=0.05, help="how much one stroke's colour varies")
    ap.add_argument("--stroke-clarity", dest="stroke_clarity", type=float, default=0.25)
    ap.add_argument("--soften", type=float, default=0.6, help="final blur of the strokes, canvas pixels")
    ap.add_argument("--paint", type=float, default=0.55, help="smoothing, used only when --strokes is 0")
    ap.add_argument("--radius", type=int, default=5)
    ap.add_argument("--warm", type=float, default=0.10)
    ap.add_argument("--match", type=float, default=0.85)
    ap.add_argument("--haze", type=float, default=0.15)
    ap.add_argument("--haze-near", dest="haze_near", type=float, default=68.0)
    ap.add_argument("--haze-far", dest="haze_far", type=float, default=118.0)
    ap.add_argument("--vignette", type=float, default=0.4)
    ap.add_argument("--sharpen", type=float, default=0.0)
    ap.add_argument("--clarity", type=float, default=0.85)
    ap.add_argument("--sat-bias", dest="sat_bias", type=float, default=4.5)
    ap.add_argument("--warm-gain", dest="warm_gain", type=float, default=1.7)
    ap.add_argument("--green-gain", dest="green_gain", type=float, default=0.78)
    ap.add_argument("--name", default=None)
    a = ap.parse_args()
    brief = json.loads((OUT / "paint_brief" / "brief.json").read_text(encoding="utf-8"))
    lin, index, depth = load(a.tag)
    name = a.name or a.tag
    scale = lin.shape[1] / 1536.0
    a.radius = max(2, int(round(a.radius * scale)))
    a.haze_near, a.haze_far = a.haze_near, a.haze_far
    img, frozen = develop(lin, depth, brief, a, index)
    save(img, OUT / f"flat_{name}.png")
    print("wrote", OUT / f"flat_{name}.png", img.shape[1], "x", img.shape[0])
    if lin.shape[1] != 1536:
        return
    art = ROOM.art
    art.mkdir(exist_ok=True)
    plate = img
    if a.unlit:
        lin0, _i, _d = load(a.unlit)
        plate, _ = develop(lin0, depth, brief, a, index, frozen)
        glow = np.clip(img - plate, 0, 1)
        # Two renders never agree to the last grain, and the engine ADDS every pixel of this layer. Keep
        # only light that holds together over an area (a lamp's spill), not the scattered differences.
        near = ndimage.gaussian_filter(glow.max(-1), 14.0) > 3.0 / 255.0
        near = ndimage.gaussian_filter(ndimage.binary_dilation(near, iterations=8).astype(np.float32), 6.0)
        glow = np.stack([ndimage.gaussian_filter(glow[..., c], 2.5) for c in range(3)], -1) * near[..., None]
        glow[glow.max(-1) < 2 / 255.0] = 0
        save(glow, art / "light.png")
        save(np.clip(plate + glow, 0, 1), OUT / f"flat_{name}.png")
        touched = glow.max(-1) > 4 / 255
        print(f"light layer: touches {touched.mean() * 100:.1f}% of the picture, adds "
              f"{(lum(glow)[touched].mean() * 100 if touched.any() else 0):.1f} value points there")
    save(plate, art / "plate.png")
    meta = {}
    p8 = (np.clip(plate, 0, 1) * 255 + 0.5).astype(np.uint8)
    for pid, pname in PIECES.items():
        m = index == pid
        if m.sum() < 200:
            continue
        ys, xs = np.nonzero(m)
        # the box, a little generous, on whole game pixels (4 canvas px)
        x0, y0 = max(0, (xs.min() - 12) // 4 * 4), max(0, (ys.min() - 12) // 4 * 4)
        x1, y1 = min(m.shape[1], -(-(xs.max() + 13) // 4) * 4), min(m.shape[0], -(-(ys.max() + 13) // 4) * 4)
        # Hard alpha; but keep the plate's own colour in a band outside the edge. The engine samples these
        # textures bilinearly, so the edge blends toward whatever colour sits under the transparent side.
        bleed = ndimage.binary_dilation(m, iterations=10)
        rgb = np.where(bleed[..., None], p8, 0)
        rgba = np.dstack([rgb, (m * 255).astype(np.uint8)])[y0:y1, x0:x1]
        # a clear ring one game px (4 texels) wide all round: the engine loads each layer's PNG as one texture with
        # Unity's defaults (bilinear, wrap mode REPEAT), so an edge texel blends with the OPPOSITE edge's, and a
        # piece the frame cuts (opaque there) drew a 1-px line down its far side. `ff9mapkit lint` warns about it.
        rgba[:4, :, 3] = 0; rgba[-4:, :, 3] = 0; rgba[:, :4, 3] = 0; rgba[:, -4:, 3] = 0
        Image.fromarray(rgba, "RGBA").save(art / f"front_{pname}.png")
        meta[pname] = {"pixels": int(m.sum()), "position": [int(x0) // 4, int(y0) // 4],
                       "size": [int(x1 - x0) // 4, int(y1 - y0) // 4]}
    (OUT / "pieces.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print("front pieces:", ", ".join(f"{k} {v['size'][0]}x{v['size'][1]} at {v['position']}" for k, v in meta.items()))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Shared measurements for the field-painting study: what a real room's picture is made of, as numbers
a painter can read back in Photoshop.

Units, chosen so each number can be checked in the paint program:
    value       luminosity 0..100 (0.30 R + 0.59 G + 0.11 B). In Photoshop: a black fill layer on top set
                to blend mode Color shows exactly this as grey; the Info panel then reads R = G = B.
    saturation  the S of the HSB colour picker, 0..100
    hue         the H of the HSB colour picker, 0..360
The pixels are the ones the INSTALL shows (:func:`load_room`): a mod's upscaled atlas when one is
active, the base game's otherwise. Statistics are taken at the game's LOGICAL resolution (one canvas
pixel of the camera's range), where the design lives, except ``fine_detail``, which looks below it.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for p in (ROOT / "ff9mapkit", HERE.parent / "field-art-pastiche"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

VALUE_PCTS = (2, 10, 25, 50, 75, 90, 98)
HUE_BINS = 12                      # 30 degrees each, bin 0 centred on red
HUE_NAMES = ("red", "orange", "yellow", "lime", "green", "teal", "cyan", "azure", "blue", "violet",
             "magenta", "rose")
BLEND_NAMES = {0: "average", 1: "add", 2: "subtract", 3: "add quarter"}


# --------------------------------------------------------------------------- colour
def value(rgb):
    """Luminosity 0..100 of an (..., 3) array of 0..255 colour."""
    rgb = np.asarray(rgb, np.float32)
    return (0.30 * rgb[..., 0] + 0.59 * rgb[..., 1] + 0.11 * rgb[..., 2]) / 2.55


def hsb(rgb):
    """Photoshop's HSB of an (..., 3) array: hue 0..360, saturation 0..100, brightness 0..100."""
    rgb = np.asarray(rgb, np.float32) / 255.0
    mx, mn = rgb.max(-1), rgb.min(-1)
    d = mx - mn
    s = np.where(mx > 0, d / np.maximum(mx, 1e-6), 0.0)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    dd = np.maximum(d, 1e-6)
    h = np.where(mx == r, ((g - b) / dd) % 6, np.where(mx == g, (b - r) / dd + 2, (r - g) / dd + 4))
    h = np.where(d > 0, h * 60.0, 0.0)
    return h, s * 100.0, mx * 100.0


def palette(px, n=8):
    """The picture's ``n`` main colours (median cut), most common first: [(hex, share), ...]."""
    from PIL import Image
    px = np.asarray(px, np.uint8).reshape(-1, 3)
    if len(px) < n:
        return []
    im = Image.fromarray(px.reshape(1, -1, 3), "RGB").quantize(n, method=Image.Quantize.MEDIANCUT)
    idx = np.asarray(im).reshape(-1)
    pal = np.asarray(im.getpalette()[:n * 3], np.uint8).reshape(-1, 3)
    cnt = np.bincount(idx, minlength=n)[:len(pal)]
    order = np.argsort(-cnt)
    return [("#%02x%02x%02x" % tuple(int(v) for v in pal[i]), round(float(cnt[i]) / len(px), 3))
            for i in order if cnt[i]]


def accents(px, n=4):
    """The picture's small colours that are NOT its main hue: saturated, lit pixels outside the two
    strongest hue families, as ``n`` colours. Median cut over the whole picture never finds these;
    they are too small a share."""
    px = np.asarray(px, np.float32).reshape(-1, 3)
    h, s, _b = hsb(px)
    v = value(px)
    ok = (v > 25) & (s > 35)
    if ok.sum() < 400:
        return []
    bins = np.floor(((h + 15.0) % 360.0) / 30.0).astype(int)
    hist = np.bincount(bins[ok], weights=(s[ok] * v[ok]), minlength=HUE_BINS)
    main = set(int(i) for i in np.argsort(-hist)[:2])
    for m in list(main):                                 # and their neighbours: orange owns red and yellow
        main |= {(m - 1) % HUE_BINS, (m + 1) % HUE_BINS}
    sel = ok & ~np.isin(bins, list(main))
    if sel.sum() < 60:
        return []
    return palette(px[sel].clip(0, 255).astype(np.uint8), n)


def fine_detail(full_rgb, k):
    """Value detail finer than one game pixel, in a picture ``k`` canvas pixels per game pixel: what is
    left after the picture is averaged down to game size and smoothly scaled back up."""
    from PIL import Image
    v = value(np.asarray(full_rgb, np.float32)[..., :3])
    h, w = v.shape[0] // k * k, v.shape[1] // k * k
    v = v[:h, :w]
    small = v.reshape(h // k, k, w // k, k).mean(axis=(1, 3))
    back = np.asarray(Image.fromarray(small.astype(np.float32), "F").resize((w, h), Image.BILINEAR))
    return round(float(np.abs(v - back).mean()), 2)


def to_game_size(rgba, k):
    """Average a canvas-size picture down to game size: ``(rgb float (h, w, 3), mask)``."""
    a = np.asarray(rgba, np.float32)
    h, w = a.shape[0] // k * k, a.shape[1] // k * k
    a = a[:h, :w]
    if a.shape[2] == 4:
        alpha = a[..., 3:4] / 255.0
        num = (a[..., :3] * alpha).reshape(h // k, k, w // k, k, 3).sum(axis=(1, 3))
        den = alpha.reshape(h // k, k, w // k, k, 1).sum(axis=(1, 3))
        return num / np.maximum(den, 1e-6), den[..., 0] > (k * k * 0.5)
    return a.reshape(h // k, k, w // k, k, 3).mean(axis=(1, 3)), np.ones((h // k, w // k), bool)


# --------------------------------------------------------------------------- one picture's numbers
def picture_stats(rgb, mask=None) -> dict:
    """Everything the guide quotes about one picture. ``rgb`` is (h, w, 3) 0..255 at logical
    resolution; ``mask`` marks the pixels that hold art (default: all)."""
    rgb = np.asarray(rgb, np.float32)
    h, w = rgb.shape[:2]
    mask = np.ones((h, w), bool) if mask is None else np.asarray(mask, bool)
    n = int(mask.sum())
    if n < 256:
        return {"pixels": n}
    px = rgb[mask]
    v = value(px)
    hue, sat, _bri = hsb(px)
    out = {"pixels": n, "coverage": round(n / float(h * w), 3)}
    for p, q in zip(VALUE_PCTS, np.percentile(v, VALUE_PCTS)):
        out[f"v{p:02d}"] = round(float(q), 1)
    out["dark_share"] = round(float((v < 10).mean()), 3)       # near black
    out["bright_share"] = round(float((v > 80).mean()), 3)     # near white
    lit = v > 15                                                # saturation is noise in the darks
    if lit.sum() > 64:
        out["s50"], out["s90"] = (round(float(x), 1) for x in np.percentile(sat[lit], (50, 90)))
        wgt = (sat[lit] / 100.0) * (v[lit] / 100.0)
        bins = np.floor(((hue[lit] + 15.0) % 360.0) / 30.0).astype(int)
        hist = np.bincount(bins, weights=wgt, minlength=HUE_BINS)[:HUE_BINS]
        tot = float(hist.sum()) or 1.0
        out["hues"] = [round(float(x) / tot, 3) for x in hist]
        out["warm_share"] = round(float(hist[[11, 0, 1, 2]].sum()) / tot, 3)   # rose..yellow
    # colour temperature of the lights against the shadows: R minus B, in value points
    q25, q75 = np.percentile(v, (25, 75))
    temp = (px[:, 0] - px[:, 2]) / 2.55
    hi, lo = v >= q75, (v <= q25) & (v > 4)
    if hi.sum() > 32 and lo.sum() > 32:
        out["temp_light"] = round(float(temp[hi].mean()), 1)
        out["temp_shadow"] = round(float(temp[lo].mean()), 1)
        out["sat_light"] = round(float(sat[hi].mean()), 1)
        out["sat_shadow"] = round(float(sat[lo].mean()), 1)
    # detail: value steps between neighbouring pixels
    vv = np.where(mask, value(rgb), np.nan)
    dx = np.abs(vv[:, 1:] - vv[:, :-1])
    dy = np.abs(vv[1:, :] - vv[:-1, :])
    steps = np.concatenate([dx[np.isfinite(dx)], dy[np.isfinite(dy)]])
    if len(steps):
        out["step_mean"] = round(float(steps.mean()), 2)
        out["hard_edge_share"] = round(float((steps > 8).mean()), 3)
        out["soft_share"] = round(float((steps < 1).mean()), 3)
    # detail that lives at one pixel: what a 2x2 average removes
    h2, w2 = h // 2 * 2, w // 2 * 2
    blk = vv[:h2, :w2].reshape(h2 // 2, 2, w2 // 2, 2)
    ok = np.isfinite(blk).all(axis=(1, 3))
    if ok.sum() > 64:
        out["pixel_detail"] = round(float(np.nanstd(blk, axis=(1, 3))[ok].mean()), 2)
    # how much of the picture is flat: 4x4 blocks with almost no value change
    h4, w4 = h // 4 * 4, w // 4 * 4
    blk = vv[:h4, :w4].reshape(h4 // 4, 4, w4 // 4, 4)
    ok = np.isfinite(blk).all(axis=(1, 3))
    if ok.sum() > 16:
        out["flat_share"] = round(float((np.nanstd(blk, axis=(1, 3))[ok] < 1.5).mean()), 3)
    out["palette"] = palette(px.clip(0, 255).astype(np.uint8))
    return out


# --------------------------------------------------------------------------- a real room, with its lights
def load_room(tok, stock=False):
    """A real room with the pixels the INSTALL shows: the highest-priority mod's atlas (Moguri, when it
    is active) at the active tile size, else the base game's. ``f["art"]`` says which ("installed" or
    "stock"), ``f["k"]`` is art pixels per game pixel. ``stock=True`` forces the base atlas."""
    import io

    import censuslib as L
    import ff9mapkit.extract as X
    from ff9mapkit.scene import bgs
    from PIL import Image
    mod = None
    if not stock:
        f = L.load_field(tok, pixels=False)
        try:
            mod = X._mod_field_atlas(f["folder"])
        except Exception:                                # noqa: BLE001 - an unreadable mod atlas falls back to stock
            mod = None
    if mod is None:
        f = L.load_field(tok, pixels=True)
        f["art"], f["k"] = "stock", (f["ts"] or 16) // 16
        return f
    atlas = Image.open(io.BytesIO(mod)).convert("RGBA")
    ts = X._active_tilesize(None)
    h, overlays = bgs.parse_overlays(f["data"])          # afresh: resolving twice would double the sprites
    bgs.resolve_sprites(f["data"], overlays, atlas.size[0], ts)
    f["overlays"] = overlays
    sox, soy, soz = h.bounds[2], h.bounds[3], h.bounds[0]
    tiles = []
    for i, o in enumerate(f["overlays"]):
        for s in o.sprites:
            tiles.append((i, o.camNdx, sox + o.orgX + s.offX, soy + o.orgY + s.offY,
                          soz + o.orgZ + s.depth, int(s.trans), int(s.alpha), s.atlasX, s.atlasY))
    f.update(tiles=tiles, atlas=np.asarray(atlas), atlas_size=atlas.size, ts=ts, art="installed", k=ts // 16)
    return f


def room_arrays(f, camndx=0, full=False):
    """``(plate, lit, mask, light)`` for one camera of a room from :func:`load_room`.

    ``plate`` is the opaque art alone; ``lit`` is what the player sees once the blended light and shadow
    tiles are applied; ``light`` is a per-pixel record of which blend modes touched it (bit per mode).
    At game size by default (each tile averaged to 16 x 16); ``full=True`` keeps the art's own pixels,
    ``f["k"]`` per game pixel. Animated layers are left out of the light pass: their frames share one
    place and would stack."""
    ts = f["ts"]
    k = (ts // 16) if full else 1
    side = 16 * k
    w, h = f["canvas"][camndx]
    W, H = w * k, h * k
    rgb = np.zeros((H, W, 3), np.float32)
    mask = np.zeros((H, W), bool)
    light = np.zeros((H, W), np.uint8)
    atlas = f["atlas"]

    def cell(t):
        c = atlas[t[8]:t[8] + ts, t[7]:t[7] + ts]
        if c.shape[0] != ts or c.shape[1] != ts:
            return None
        c = c.astype(np.float32)
        return c if full else c.reshape(16, ts // 16, 16, ts // 16, 4).mean(axis=(1, 3))

    def place(t):
        x, y = t[2] * k, t[3] * k
        x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + side), min(H, y + side)
        if x1 <= x0 or y1 <= y0:
            return None
        c = cell(t)
        if c is None:
            return None
        return x0, y0, x1, y1, c[y0 - y:y1 - y, x0 - x:x1 - x]

    tiles = sorted((t for t in f["tiles"] if t[1] == camndx and t[0] in f["visible"]), key=lambda t: -t[4])
    for t in tiles:                                    # opaque first: the plate
        if t[5]:
            continue
        r = place(t)
        if r is None:
            continue
        x0, y0, x1, y1, sub = r
        op = sub[..., 3] > 127
        rgb[y0:y1, x0:x1][op] = sub[..., :3][op]
        mask[y0:y1, x0:x1] |= op
    plate = rgb.copy()
    for t in tiles:                                    # then the blends, far to near
        if not t[5] or t[0] in f["anim"]:
            continue
        r = place(t)
        if r is None:
            continue
        x0, y0, x1, y1, sub = r
        op = sub[..., 3] > 127
        dst = rgb[y0:y1, x0:x1]
        src = sub[..., :3]
        mode = t[6]
        res = {0: (dst + src) / 2.0, 1: dst + src, 2: dst - src, 3: dst + src / 4.0}[mode]
        dst[op] = res.clip(0, 255)[op]
        light[y0:y1, x0:x1][op] |= (1 << mode)
    return plate, rgb, mask, light


def light_stats(f, plate, lit, mask, light, camndx=0) -> dict:
    """What the blended layers do to this room."""
    tiles = [t for t in f["tiles"] if t[1] == camndx and t[5] and t[0] in f["visible"] and t[0] not in f["anim"]]
    out = {"tiles": len(tiles), "modes": {}}
    for m in range(4):
        k = sum(1 for t in tiles if t[6] == m)
        if k:
            out["modes"][BLEND_NAMES[m]] = k
    anim = sum(1 for t in f["tiles"] if t[1] == camndx and t[5] and t[0] in f["anim"])
    out["animated_tiles"] = anim
    touched = (light > 0) & mask
    n = int(mask.sum()) or 1
    out["area_share"] = round(float(touched.sum()) / n, 3)
    if touched.sum() > 64:
        dv = value(lit[touched]) - value(plate[touched])
        out["value_change_mean"] = round(float(dv.mean()), 1)
        out["value_change_p90"] = round(float(np.percentile(np.abs(dv), 90)), 1)
        for m in (1, 2):
            sel = ((light & (1 << m)) > 0) & mask
            if sel.sum() > 64:
                d = np.abs(lit[sel] - plate[sel]).mean(0)
                out[f"{BLEND_NAMES[m]}_colour"] = "#%02x%02x%02x" % tuple(int(x) for x in d.clip(0, 255))
    return out

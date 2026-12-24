"""From the renders of the sky to the pictures the game lays over each other. Everything that is cloth goes black in the still layer
and gives its light and shade to the three dye pictures; what is sewn on it stays as rendered."""
from __future__ import annotations

import numpy as np
from PIL import Image
from scipy import ndimage

import colour as K
import iris
import layout as L
import skyplan as S


def lum(a):
    return a[..., 0] * .2126 + a[..., 1] * .7152 + a[..., 2] * .0722


def size(a, w, h):
    a = np.asarray(a, np.float32)
    if a.ndim == 2:
        return np.asarray(Image.fromarray(a, "F").resize((w, h), Image.LANCZOS if a.shape[1] > w else Image.BICUBIC))
    return np.stack([size(a[..., k], w, h) for k in range(a.shape[-1])], -1)


def cloth(render="sky_things.npy", pos="sky_things_pos.npy"):
    """(still picture sRGB, alpha, [three dyes sRGB]) at the render's own size."""
    a = np.load(L.OUT / render).astype(np.float32)
    ids = np.load(L.OUT / pos)[..., 3]
    import json
    names = json.load(open(L.OUT / "sky_names.json"))
    sheet = [int(k) for k, v in names.items() if v == "sheet"]
    on = np.isin(ids, sheet)
    h, w = ids.shape
    s = w / (S.BOX[2] - S.BOX[0])
    soft = ndimage.gaussian_filter(on.astype(np.float32), .55)     # the numbers have no half pixels, the render has
    al = a[..., 3].clip(0, 1)
    rgb = a[..., :3] / np.maximum(al, 1e-3)[..., None]
    y = lum(rgb)
    ref = np.median(y[on & (al > .9)])
    shade = np.clip(y / ref, 0, 3.2) ** (1 / 2.2)
    shade = .10 + .90 * np.clip(shade, 0, 1.36) ** 1.35             # deeper folds than daylight gives
    C, R = S.grids(s)
    f = S.phase(C, R)
    # the light of the dream: the sky is brightest round its things and falls off to the top and the bottom
    fall = 1 - .34 * np.clip((R - 262) / 110, 0, 1) - .30 * np.clip((118 - R) / 60, 0, 1)
    ins, dist = S.opening(C, R)
    under = 1 - .55 * np.exp(-np.clip(dist, 0, 99) / 5.0) * 0
    m = (soft * al * shade * fall * under)[..., None]
    dyes = [(p * m).clip(0, 1).astype(np.float32) for p in S.wave(C, R, f)]
    still = K.to_srgb(rgb.clip(0, 1)) * (1 - soft)[..., None]
    stitch = np.load(L.OUT / "sky_stitch.npy").astype(np.float32)
    st = size(stitch, int(stitch.shape[1] / 4 * s), int(stitch.shape[0] / 4 * s))
    o = int(round(4 * s))
    st = st[o:o + h, o:o + w]
    if st.shape == soft.shape:                                     # the running stitches are gold thread, not cloth
        st = (st * soft * (al > .5)).clip(0, 1)[..., None] * .62
        still = still * (1 - st) + np.array(K.oklch(.84, .10, 88)) * shade[..., None].clip(0, 1.1) * st
        dyes = [d * (1 - st) for d in dyes]
    # inside the eye's edge the lids throw a shadow on the ball
    sh = np.where(ins, np.exp(dist / 9.0) * np.where(R < S.EYE[1], .74, .40), 0) * (C > S.EYE[0] - S.EYE[2] - 6)
    sh = sh + np.where(ins & (C <= S.EYE[0] - S.EYE[2] - 6), .35, 0)
    alpha = np.maximum(al, sh.clip(0, 1) * (1 - al))
    still = np.where((al < .02)[..., None], np.array(K.oklch(.16, .07, 300)), still)
    return still.clip(0, 1), alpha, dyes


if __name__ == "__main__":
    still, al, dy = cloth()
    s = still.shape[1] / (S.BOX[2] - S.BOX[0])
    out = []
    bk, _ = iris.back(s)
    fl, (pr, pa) = iris.flow(s), iris.pupil(s)
    for t, look in ((.0, 1414), (.4, 1880)):
        eye = bk.copy()
        X, Y = int((iris.iris_box()[0] - iris.BOX[0]) * s), int((iris.iris_box()[1] - iris.BOX[1]) * s)
        h, w = pa.shape
        q = (eye[Y:Y + h, X:X + w] + S.shown(fl, t * 2)).clip(0, 1)
        eye[Y:Y + h, X:X + w] = q * (1 - pa[..., None]) + pr * pa[..., None]
        im = np.zeros_like(still)
        dx = int(((iris.BOX[0] - S.BOX[0]) + (L.FOLLOW["iris"] - L.FOLLOW["cloth"]) * (look - (L.W - L.WINDOW[0]) / 2)) * s)
        dy0 = int((iris.BOX[1] - S.BOX[1]) * s)
        ww = min(eye.shape[1], im.shape[1] - dx)
        im[dy0:dy0 + eye.shape[0], dx:dx + ww] = eye[:, :ww]
        im = im * (1 - al[..., None]) + still * al[..., None]
        im = (im + S.shown(dy, t)).clip(0, 1)
        out.append(im)
    a = np.concatenate(out)
    im = Image.fromarray((a * 255).astype(np.uint8))
    im.resize((im.width * 2 // 3, im.height * 2 // 3), Image.LANCZOS).save(L.OUT / "sky_test.png")
    print(a.shape)

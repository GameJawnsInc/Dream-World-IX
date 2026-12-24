"""A rough look at the whole through the game's window, from the test renders: rough.py out.png scale col[:time] ..."""
import sys

import numpy as np

import colour as K
import engine as E
import hills
import iris
import kit
import layout as L
import skylayers
import skyplan as S


def layers(plate="plate_t.npy", with_hills=True):
    out = []
    still, al, dy = skylayers.cloth()
    x0, y0, x1, y1 = S.BOX
    q = lambda k: (lambda t: 1 + np.cos(2 * np.pi * (t - k / 3)))                    # noqa: E731
    out.append(E.Layer("cloth", np.dstack([still, al]), x0, y0, x1 - x0, y1 - y0, 3990, L.FOLLOW["cloth"]))
    for k in range(3):
        out.append(E.Layer(f"dye{k}", dy[k], x0, y0, x1 - x0, y1 - y0, 3989 - k, L.FOLLOW["cloth"], add=True, tint=q(k)))
    bk, ba = iris.back(2.0)
    a, b, c, d = iris.BOX
    out.append(E.Layer("ball", np.dstack([bk, ba]), a, b, c - a, d - b, 4000, L.FOLLOW["iris"]))
    a, b, c, d = iris.iris_box()
    for k, f in enumerate(iris.flow(4.0)):
        r = lambda t, k=k: 1 + np.cos(2 * np.pi * (2 * t - k / 3))                   # noqa: E731
        out.append(E.Layer(f"iris{k}", f, a, b, c - a, d - b, 3999 - k, L.FOLLOW["iris"], add=True, tint=r))
    pr, pa = iris.pupil(4.0)
    out.append(E.Layer("pupil", np.dstack([pr, pa]), a, b, c - a, d - b, 3996, L.FOLLOW["iris"]))
    if with_hills:
        h = np.load(L.OUT / "hills_t.npy").astype(np.float32)
        al = h[..., 3:4].clip(0, 1)
        rgb = K.to_srgb((h[..., :3] / np.maximum(al, 1e-3)).clip(0, 1))
        a, b, c, d = hills.BOX
        out.append(E.Layer("hills", np.concatenate([rgb, al], -1), a, b, c - a, d - b, 3920, L.FOLLOW["hills"]))
    p = np.load(L.OUT / plate).astype(np.float32)
    al = p[..., 3:4].clip(0, 1)
    rgb = K.to_srgb((p[..., :3] / np.maximum(al, 1e-3)).clip(0, 1))
    out.append(E.Layer("plate", np.concatenate([rgb, al], -1), 0, 0, L.W, L.H, 3900))
    return out


if __name__ == "__main__":
    ls = layers()
    sc = float(sys.argv[2])
    ims = []
    for a in sys.argv[3:]:
        c, t = (a.split(":") + ["0"])[:2]
        l, tp = E.view_for(float(c))
        ims.append(E.show(ls, l, tp, float(t), sc))
    n = 2 if len(ims) > 1 else 1
    while len(ims) % n:
        ims.append(np.zeros_like(ims[0]))
    pad = lambda i: np.pad(i, ((3, 3), (3, 3), (0, 0)))                              # noqa: E731
    E.save(np.concatenate([np.concatenate([pad(i) for i in ims[k:k + n]], 1) for k in range(0, len(ims), n)]), sys.argv[1])

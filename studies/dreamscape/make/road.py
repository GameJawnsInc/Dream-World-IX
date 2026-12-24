"""The road: one quilt, 19,000 units long, off one bed and onto the other. Its cloth, its folds and its ragged end."""
from __future__ import annotations

import numpy as np

import colour as K
import kit
import layout as L
import quilt as Q

ROLL = 34.0                                  # the radius the cloth bends over its front edge with
X0, X1 = L.QUILT                             # from the turned-down end on one bed to the one on the other
T_TOP, T_LOW = 1010.0, -1640.0               # the cloth across, as far as the texture goes


def fall_length(x):
    """How far the cloth hangs down in front. Short at the beds (their legs show), ragged under the eye."""
    c = L.cw(x)
    base = np.interp(c, [0, 285, 330, 420, 700, 1000, 1400, 1602, 1800, 1900, 2000, 2030, 2304],
                     [250, 250, 300, 470, 560, 520, 540, 640, 520, 430, 300, 250, 250])
    wob = np.interp(c, [0, 330, 480, 1800, 1900, 2000, 2060], [0, .1, 1, 1, 1.7, .6, 0])
    return base + wob * (42 * np.sin(x / 520.0 + 1.0) + 26 * np.sin(x / 231.0) + 20 * np.sin(x / 1130.0 + 2.0))


def fold_phase(x):
    """The hanging folds: about 330 units apart, never evenly."""
    xs = np.linspace(X0, X1, 4000)
    lam = 330 * (1 + 0.30 * np.sin(xs / 700.0) + 0.18 * np.sin(xs / 273.0 + 1))
    ph = np.concatenate([[0], np.cumsum(np.diff(xs) / lam[1:])]) * 2 * np.pi
    return np.interp(x, xs, ph)


def fold_depth(x):
    c = L.cw(x)
    return np.interp(c, [0, 290, 360, 480, 1450, 1602, 1750, 2000, 2030, 2304], [20, 20, 46, 78, 84, 110, 84, 60, 20, 20])


def relief(x, T):
    """The small shape of the lying cloth on top of ``layout.height``: puffs between the seams, slack, the pull of the hand."""
    d = Q.seam_distance(x, T)
    z = L.ZC(x) + T
    puff = 17.0 * (1 - np.exp(-d / 30.0)) - 9.0
    slack = 7.0 * np.sin(x / 260.0 + 1.3 * np.sin(z / 330.0)) * np.sin(z / 240.0 + x / 900.0)
    dx, dz = x - L.PINCH["x"], z - L.PINCH["z"]
    r = np.hypot(dx, dz)
    a = np.arctan2(dz, dx)
    rays = np.maximum(0, np.cos(a * 17 + 0.5 * np.sin(a * 5))) ** 1.5 - 0.35
    pull = 46 * rays * np.exp(-((r - 330) / 380.0) ** 2) * np.clip(r / 120.0, 0, 1)
    nx, nz = x - L.xw(1206), T - 430.0                            # where the needle goes in, the cloth is pulled up round it
    nr = np.hypot(nx, nz)
    crater = 52 * np.exp(-np.clip(nr - 24, 0, None) / 36.0) * (1 + .22 * np.sin(np.arctan2(nz, nx) * 7))
    return puff + slack + pull + crater + L.lump(x, z)


def surface(x, s):
    """Points of the cloth. ``s`` runs across it: 0 at the back edge, 1 at the front bend, on to 2 at the hem."""
    x, s = np.broadcast_arrays(np.asarray(x, float), np.asarray(s, float))
    back, front, zc = L.BACK(x), L.FRONT(x), L.ZC(x)
    top = np.clip(s, 0, 1)
    T = back - top * (back + front)
    z = zc + T
    h = L.height(x, z)
    r = relief(x, T)
    edge = np.clip((back - T) / 40.0, 0, 1)                       # the back edge rolls under
    y = h + r * np.sqrt(edge) - ROLL * (1 - np.sqrt(np.clip(1 - (1 - edge) ** 2, 0, 1)))
    # over the front edge and down
    f = np.clip(s - 1, 0, None)
    ln = fall_length(x)
    run = f * (ln + ROLL * 1.57)
    a = np.clip(run / ROLL, 0, np.pi / 2)
    down = np.clip(run - ROLL * np.pi / 2, 0, None)
    k = np.clip(down / 420.0, 0, 1.3)
    ph = fold_phase(x)
    out = fold_depth(x) * (0.18 + 0.82 * np.clip(k, 0, 1) ** 0.8)
    wave = 0.5 + 0.5 * np.sin(ph + 0.4 * np.sin(ph * 0.37 + 2.0 * k))
    fold = out * (wave ** 0.75) + 14 * k * np.sin(ph * 2.0 + 1.0)
    hang = f > 0
    zf = -ROLL * np.sin(a) - np.where(hang, fold * np.clip(run / 90.0, 0, 1), 0) - np.where(hang, r * np.clip(run / 60.0, 0, 1), 0)
    z = z + np.where(hang, zf, 0)
    y = np.where(hang, h + r * (1 - np.clip(run / 60.0, 0, 1)) - ROLL * (1 - np.cos(a)) - down, y)
    xx = x - np.where(hang, 0.42 * out * np.cos(ph) * np.clip(k, 0, 1), 0)
    TT = np.where(hang, -front - run, T)
    return np.stack([xx, y, z], -1), TT


def _uv(x, T):
    return np.stack([(x - X0) / (X1 - X0), 1 - (T_TOP - T) / (T_TOP - T_LOW)], -1)


def torn(x, T, d, i, j, c):
    """Which pieces are gone: the hole, and the road's edges coming apart under the eye. 1 = cloth, 0 = nothing."""
    keep = np.ones(x.shape, np.float32)
    z = L.ZC(x) + T
    a = np.arctan2((z - L.HOLE["z"]) / L.HOLE["rz"], (x - L.HOLE["x"]) / L.HOLE["rx"])
    r = np.hypot((x - L.HOLE["x"]) / L.HOLE["rx"], (z - L.HOLE["z"]) / L.HOLE["rz"])
    rim = 1.0 + 0.10 * np.sin(a * 5 + 1) + 0.07 * np.sin(a * 11) + 0.04 * np.sin(a * 23)
    keep = np.minimum(keep, np.clip((r - rim) * 40, 0, 1))
    # whole patches leave from the edges inward, most of them about two thirds of the way along
    gone = np.interp(c, [1770, 1850, 1930, 1985, 2020], [0, .55, 1.0, .5, 0])
    side = np.where(T > 0, (T - L.BACK(x)) + 190, (-T - L.FRONT(x)) + 170)      # > 0 near an edge or past it
    p = gone * np.clip((side + 40) / 260.0, 0, 1) * 1.05
    miss = Q.h2(i, j, 77) < p
    keep = np.where(miss, 0.0, keep)
    return keep.astype(np.float32)


def textures(step=1.25, cols=1500):
    """The cloth's picture (sRGB), its fine relief (stitches) and where it is torn away."""
    nx, ny = int((X1 - X0) / step), int((T_TOP - T_LOW) / step)
    T = (T_TOP - (np.arange(ny) + 0.5) * step).astype(np.float32)
    rgb = np.zeros((ny, nx, 3), np.float32)
    fine = np.zeros((ny, nx), np.float32)
    alpha = np.ones((ny, nx), np.float32)
    for a in range(0, nx, cols):
        xs = (X0 + (np.arange(a, min(nx, a + cols)) + 0.5) * step).astype(np.float32)
        XX, TT = np.meshgrid(xs, T)
        tone, d, i, j, X, Y, c = Q.pieces(XX, TT)
        col = Q.paint(tone, i, j, X, Y, c)
        # seams a little darker (dirt and shade), a running stitch beside them
        col = col * (0.70 + 0.30 * np.clip(d / 9.0, 0, 1))[..., None]
        dash = np.clip(np.sin((X + Y) * 2 * np.pi / 46.0) * 4 + 1.6, 0, 1)
        st = np.clip(1 - np.abs(d - 30.0) / 3.4, 0, 1) * dash
        thread = np.array(K.CREAM) * 0.97
        col = col + (thread - col) * (st * 0.62)[..., None]
        # wear: paler where feet go, along the middle
        walk = np.exp(-(TT / 260.0) ** 2) * (0.5 + 0.5 * np.sin(XX / 310.0 + np.sin(TT / 90.0)))
        lab = col + (np.array([0.93, 0.90, 0.84]) - col) * (walk * 0.09)[..., None]
        # the hem's binding
        front = -L.FRONT(XX) - fall_length(XX) - ROLL * 1.57
        hem = np.clip((46 - np.abs(TT - front - 0)) / 6.0, 0, 1)
        bind = K.oklch(np.full(c.shape, .80), np.full(c.shape, .115), np.where((c > 2050) | (c < 430), 84, K.road_hue(c) + 60))
        lab = lab + (bind * (0.86 + 0.14 * np.clip(np.sin(XX * 2 * np.pi / 64) * 3, 0, 1))[..., None] - lab) * hem[..., None]
        rgb[:, a:a + cols] = lab
        fine[:, a:a + cols] = np.clip(d / 10.0, 0, 1) * 0.55 + st * 0.45
        alpha[:, a:a + cols] = torn(XX, TT, d, i, j, c)
    return rgb.clip(0, 1), fine.clip(0, 1), alpha


def build(st, step_x=11.0, tex=1.25):
    x = np.arange(X0, X1, step_x)
    s = np.concatenate([np.linspace(0, 0.03, 5)[:-1], np.linspace(0.03, 0.97, 132), np.linspace(0.97, 1.0, 5)[1:],
                        1 + np.linspace(0, 0.16, 9)[1:], 1 + np.linspace(0.16, 1.0, 46)[1:]])
    XX, SS = np.meshgrid(x, s)
    P, T = surface(XX, SS)
    rgb, fine, alpha = textures(tex)
    a = kit.image("quilt", rgb, True, alpha)
    b = kit.image("quilt_fine", fine, False)
    mat = kit.cloth("quilt", img=a, bump=b, weave=0.22, scale=30.0, sheen=0.28, mottling=0.09, clip=True)
    ob = st.grid("quilt", P, mat, _uv(XX, T))
    lining = kit.cloth("lining", K.oklch(.86, .07, 350), weave=.2, sheen=.4, mottling=.05)
    turned(st, X0 + 4, 1, lining, lambda v: 150 + 330 * np.clip(.62 - v, 0, 1) ** 1.2)       # thrown back in a hurry, at the front
    turned(st, X1 - 4, -1, lining, lambda v: 150 + 0 * v)                                     # folded down neatly
    return ob


def turned(st, x0, sg, mat, reach):
    """The end of the quilt laid back over itself, showing its lining. ``reach(v)``: how far, v 0 at the front, 1 at the back."""
    s = np.linspace(0, 1, 70)
    v = np.linspace(-0.16, 1.0, 90)
    S, V = np.meshgrid(s, v, indexing="ij")
    R = 26.0
    run = S * (reach(np.clip(V, 0, 1)) + np.pi * R)
    a = np.clip(run / R, 0, np.pi)
    flat = np.clip(run - np.pi * R, 0, None)
    x = x0 - sg * R * np.sin(a) + sg * flat
    z0 = L.ZC(x0) - L.FRONT(x0) + np.clip(V, 0, 1) * (L.BACK(x0) + L.FRONT(x0))
    over = np.clip(-V, 0, 1) / 0.16                              # it hangs over the front a little too
    y = L.height(np.full(x.shape, x0), z0) - 4 + R * (1 - np.cos(a)) + 9 * np.sin(np.pi * np.clip(flat / 160.0, 0, 1)) + 5 * np.sin(V * 21 + flat / 40)
    y = y - over * 150 * np.clip(flat / 90 + .3, 0, 1)
    z = z0 - 34 * np.sqrt(np.clip(over, 0, 1))
    P = np.stack([x, y, z], -1)
    st.grid(f"turned{sg}", P if sg > 0 else P[::-1], mat)


if __name__ == "__main__":
    import sys
    st = kit.Stage("road")
    st.sky((.52, .50, .80), (.20, .30, .42), 0.55)
    st.sun((-0.62, 0.70, -0.42), (1.0, .93, .82), 3.2, 5)
    st.sun((0.55, 0.40, 0.80), (.55, .75, 1.0), 1.3, 12)
    build(st, 22.0, 2.5)
    sc = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
    a = st.render("t", 16, sc)
    w = st.where("t", sc)
    ys, xs = np.nonzero(w[..., 3])
    k = np.random.default_rng(0).choice(len(ys), 4000)
    cx, cy, _ = L.canvas(w[ys[k], xs[k], 0], w[ys[k], xs[k], 1], w[ys[k], xs[k], 2])
    ex, ey = cx - (xs[k] + .5) / sc, cy - (ys[k] + .5) / sc * 14 / 15
    print("camera check, game px: x", np.abs(ex).max(), "y", np.abs(ey).max())

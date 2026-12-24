"""The hand that lifts the quilt: an empty white glove as big as a house, a frill, a striped sleeve that goes up out of the picture."""
from __future__ import annotations

import numpy as np

import colour as K
import kit
import layout as L
import sdf

K0 = 0.77
P0 = np.array([L.PINCH["x"], float(L.height(L.PINCH["x"], L.PINCH["z"])) + 6, L.PINCH["z"] + 6])


def J(x, y, z=0.0):
    return P0 + np.array([x, y, z]) * K0


# finger by finger, from the knuckle to the tip; the last number of each is the radius there
INDEX = [(330, 650, 10, 96), (70, 520, 0, 90), (-34, 262, 6, 78), (4, 46, 22, 58)]
THUMB = [(640, 420, -90, 120), (410, 262, -96, 100), (196, 150, -60, 88), (34, 40, -26, 60)]
MIDDLE = [(356, 768, 70, 98), (66, 756, 80, 92), (-118, 640, 74, 82), (-206, 486, 66, 62)]
RING = [(410, 868, 130, 94), (140, 930, 150, 88), (-60, 880, 150, 78), (-190, 780, 144, 60)]
LITTLE = [(486, 938, 186, 84), (280, 1058, 214, 76), (118, 1098, 220, 68), (-14, 1078, 216, 52)]
WRIST = (850, 872, 60)


def field(P):
    d = None
    for f in (INDEX, MIDDLE, RING, LITTLE, THUMB):
        part = None
        for a, b in zip(f[:-1], f[1:]):
            c = sdf.capsule(P, J(*a[:3]), J(*b[:3]), a[3] * K0, b[3] * K0)
            part = c if part is None else sdf.melt(part, c, 26)
        d = part if d is None else np.minimum(d, part) if f is not THUMB else sdf.melt(d, part, 16)
    palm = None
    for a, b, r in (((360, 690, 40), (770, 760, 40), 168), ((470, 860, 130), (800, 860, 80), 158), ((600, 520, -30), (800, 780, 20), 158),
                    ((420, 760, 70), (640, 620, 0), 168)):
        c = sdf.capsule(P, J(*a), J(*b), r * K0, (r - 14) * K0)
        palm = c if palm is None else sdf.melt(palm, c, 60)
    d = sdf.melt(d, palm, 44)
    wr = sdf.capsule(P, J(740, 780, 40), J(980, 1000, 70), 178 * K0, 170 * K0)
    return sdf.melt(d, wr, 70)


def on_skin(p, d, reach=700.0):
    """From p along d until the glove's surface is met."""
    d = d / np.linalg.norm(d)
    t = 0.0
    for _ in range(90):
        v = float(field((p + d * t)[None])[0])
        if abs(v) < .5 or t > reach:
            break
        t += v * .8
    return p + d * t


def build(st):
    white = kit.cloth("glove", K.oklch(.955, .012, 95), weave=.12, sheen=.35, mottling=.025, rough=.8, tint=(.85, .9, 1.0))
    P, F = sdf.mesh(field, J(-330, -40, -270), J(1010, 1200, 380), 9.0)
    st.mesh("glove", P, F, white)
    grey = kit.cloth("glovestitch", K.oklch(.62, .05, 285), weave=.2)
    # the three darts on its back and a seam down the two fingers one sees best: short stitches lying on the cloth
    toward = np.array([0, .42, -.9])
    lines = [[(330, 720, 0), (470, 770, 0), (640, 830, 0)], [(330, 800, 0), (480, 850, 0), (640, 890, 0)], [(400, 640, 0), (520, 690, 0), (660, 760, 0)]]
    for n, ln in enumerate(lines):
        C = kit.spline(np.array([J(*p) for p in ln]), 13)
        C = np.array([on_skin(c + toward * 520, -toward) for c in C])
        C = kit.spline(C, 60)
        st.tube(f"dart{n}", C + toward * 2, 6.5 * np.sin(np.linspace(.25, np.pi - .25, 60)) + 1.5, grey, 10)
    # the frill, the button, the sleeve
    ax = J(*WRIST) * 0 + (J(1000, 1020, 72) - J(760, 798, 42))
    ax /= np.linalg.norm(ax)
    c0 = J(846, 878, 54)
    a = np.linspace(0, 2 * np.pi, 220, endpoint=False)
    for n, (off, r0, r1, back) in enumerate(((0, 168, 300, -96), (36, 172, 262, -70))):
        k = np.linspace(0, 1, 14)[:, None]
        fr = np.sin(a * 15 + n)[None]
        rad = (r0 + (r1 - r0) * k) * K0
        along = (off + back * k ** 1.3 + 34 * k * fr) * K0
        e1 = np.array([0, 0, 1.0]) - ax * ax[2]
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(ax, e1)
        aa = a[None] + .035 * k * np.cos(a * 15 + n)[None]
        P = c0 + ax * along[..., None] + e1 * (rad * np.cos(aa))[..., None] + e2 * (rad * np.sin(aa))[..., None]
        st.grid(f"frill{n}", P, white, wrap=True)
    n = 60
    t = np.linspace(0, 1, n)
    C = c0 + ax * (t * 1250)[:, None] + np.array([1.0, .25, .3]) * (t[:, None] ** 2) * 220
    h, w = 1024, 256
    v = (np.arange(h) + .5) / h
    u = (np.arange(w) + .5) / w
    V, U = np.meshgrid(v, u, indexing="ij")
    f = (V * 13 + .16 * np.sin(U * 6.283 * 2 + V * 9)) % 1
    s = np.clip((np.abs(f - .5) - .25) * 40 + .5, 0, 1)[..., None]
    rgb = K.oklch(.22, .09, 290) * (1 - s) + K.oklch(.93, .03, 92) * s
    sleeve = kit.cloth("sleeve", img=kit.image("sleeve", rgb), weave=.3, sheen=.5)
    st.tube("sleeve", C, (172 + 60 * t + 10 * np.sin(t * 40)) * K0, sleeve, 60, ends=False)
    # the tuft of quilt it holds
    a = np.linspace(0, 2 * np.pi, 160, endpoint=False)
    k = np.linspace(0, 1, 26)
    tuft = []
    for q in k:
        r = 26 + 92 * q ** 1.25
        ru = 1 + (.10 + .34 * q) * np.sin(a * 6 + 1.5 * np.sin(a)) + .10 * q * np.sin(a * 11)
        tuft.append(np.stack([r * ru * np.cos(a) * 1.1, np.full(160, -40 + 170 * q) + 26 * q * np.sin(a * 6 + 1.2), r * ru * np.sin(a) * .8], -1))
    import quilt as Q
    U, V = np.meshgrid(a / 6.283 * 900, k * 260)
    rgb, d, *_ = Q.pattern(np.full((128, 512), L.PINCH["x"]) + np.linspace(-900, 900, 512)[None], np.linspace(-700, -300, 128)[:, None] + np.zeros((1, 512)))
    st.grid("tuft", np.array(tuft) + P0 + np.array([-8, 0, 0]), kit.cloth("tuft", img=kit.image("tuft", rgb), sheen=.4, weave=.25), wrap=True)


def ring_place():
    """Where the reminder is tied: the middle of the forefinger's first bone, its direction and its radius."""
    a, b = J(*INDEX[0][:3]), J(*INDEX[1][:3])
    c = a + (b - a) * .62
    d = (b - a) / np.linalg.norm(b - a)
    return c, d, (INDEX[0][3] * .38 + INDEX[1][3] * .62) * K0

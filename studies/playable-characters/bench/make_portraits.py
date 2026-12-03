"""Paint the Odd Jobs Guild menu portraits (132x190, the stock face size) -- original art drawn with PIL
primitives, no game bytes (the Boletta approach: the script is the source of truth).

    py studies/playable-characters/bench/make_portraits.py      -> art/{pell,grumbol,kestrel}.png

Each face is drawn at 4x and downsampled with LANCZOS, so the edges anti-alias.
"""
from __future__ import annotations

import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

W, H = 132, 190
S = 4                                   # supersample factor
OUT = Path(__file__).resolve().parent / "art"


def canvas(top, bottom):
    """A vertical-gradient background at S x the final size."""
    img = Image.new("RGBA", (W * S, H * S))
    d = ImageDraw.Draw(img)
    for y in range(H * S):
        t = y / (H * S - 1)
        c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)) + (255,)
        d.line([(0, y), (W * S, y)], fill=c)
    return img, d


def P(*xy):
    """Scale final-pixel coordinates to the supersampled canvas."""
    return [v * S for v in xy]


def ell(d, cx, cy, rx, ry, fill, outline=None, width=0):
    d.ellipse(P(cx - rx, cy - ry, cx + rx, cy + ry), fill=fill, outline=outline, width=width * S)


def poly(d, pts, fill, outline=None, width=0):
    d.polygon([(x * S, y * S) for x, y in pts], fill=fill, outline=outline)
    if outline and width:
        d.line([(x * S, y * S) for x, y in pts + pts[:1]], fill=outline, width=width * S)


def line(d, pts, fill, width):
    d.line([(x * S, y * S) for x, y in pts], fill=fill, width=int(width * S), joint="curve")


def finish(img, name):
    img = img.resize((W, H), Image.LANCZOS)
    OUT.mkdir(parents=True, exist_ok=True)
    img.save(OUT / f"{name}.png")
    return OUT / f"{name}.png"


# ---------------------------------------------------------------------------------------------------------
def pell():
    """A marsh courier in a heron-crested cap, satchel strap across the chest, reeds behind."""
    img, d = canvas((150, 205, 210), (60, 120, 125))
    rnd = random.Random(26)
    for _ in range(18):                                      # reeds
        x = rnd.uniform(0, W)
        h = rnd.uniform(60, 120)
        line(d, [(x, H), (x + rnd.uniform(-6, 6), H - h)], (70, 110, 70, 255), 2.2)
        ell(d, x + rnd.uniform(-6, 6), H - h, 2.2, 7, (110, 80, 45, 255))
    # shoulders + coat
    poly(d, [(14, 190), (24, 150), (66, 136), (108, 150), (118, 190)], (40, 70, 110, 255))
    poly(d, [(56, 140), (76, 140), (72, 190), (60, 190)], (230, 225, 210, 255))          # shirt
    line(d, [(30, 150), (100, 190)], (120, 80, 40, 255), 7)                                 # satchel strap
    ell(d, 92, 180, 4, 4, (210, 180, 60, 255))                                               # buckle
    # neck + face
    poly(d, [(58, 118), (74, 118), (73, 140), (59, 140)], (225, 180, 140, 255))
    ell(d, 66, 98, 25, 30, (232, 190, 150, 255))
    ell(d, 42, 100, 5, 8, (225, 175, 135, 255))                                              # ear
    # eyes + brows + smile
    for ex in (56, 76):
        ell(d, ex, 98, 4.5, 3.6, (255, 255, 255, 255))
        ell(d, ex + 1, 98, 2.2, 2.6, (40, 70, 80, 255))
        line(d, [(ex - 5, 91), (ex + 5, 89)], (90, 60, 35, 255), 1.6)
    line(d, [(58, 114), (66, 118), (75, 114)], (150, 80, 70, 255), 1.6)
    for fx, fy in ((52, 106), (80, 106), (55, 108), (77, 108)):                              # freckles
        ell(d, fx, fy, 0.9, 0.9, (190, 120, 90, 255))
    # the heron cap: a pale crown with a long yellow beak brim and a dark crest feather
    poly(d, [(38, 82), (44, 62), (66, 52), (90, 60), (96, 82)], (235, 238, 240, 255), (120, 130, 140, 255), 1)
    poly(d, [(90, 74), (128, 66), (92, 82)], (235, 190, 50, 255), (150, 110, 20, 255), 1)    # beak brim
    ell(d, 80, 66, 3, 3, (30, 30, 35, 255))                                                  # the heron's eye
    line(d, [(54, 56), (40, 34), (30, 26)], (60, 70, 90, 255), 3)                           # crest feather
    line(d, [(58, 55), (50, 36), (44, 30)], (80, 95, 120, 255), 2)
    # a sealed letter tucked in the cap band
    poly(d, [(40, 76), (54, 72), (56, 82), (42, 86)], (245, 235, 200, 255), (150, 130, 90, 255), 1)
    ell(d, 48, 79, 2.2, 2.2, (180, 40, 40, 255))
    return finish(img, "pell")


# ---------------------------------------------------------------------------------------------------------
def grumbol():
    """A round, lumpy swamp gourmand with a leaf on top, holding a steaming teacup."""
    img, d = canvas((95, 120, 70), (40, 60, 40))
    rnd = random.Random(40)
    for _ in range(40):                                      # bog bubbles
        x, y, r = rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(1, 4)
        ell(d, x, y, r, r, None, (140, 170, 110, 160), 1)
    # body: a big soft gourd
    ell(d, 66, 150, 52, 50, (120, 160, 90, 255))
    ell(d, 66, 162, 34, 30, (165, 195, 130, 255))                                            # belly
    # head lumps
    ell(d, 66, 92, 44, 40, (130, 170, 95, 255))
    ell(d, 38, 84, 14, 14, (130, 170, 95, 255))
    ell(d, 94, 82, 12, 12, (130, 170, 95, 255))
    for wx, wy in ((50, 70), (84, 104), (40, 100), (90, 70)):                                # warts
        ell(d, wx, wy, 3, 3, (105, 140, 75, 255))
    # leaf hat
    poly(d, [(60, 54), (80, 30), (104, 26), (90, 46)], (70, 140, 60, 255), (40, 90, 40, 255), 1)
    line(d, [(66, 52), (96, 30)], (40, 90, 40, 255), 1.2)
    line(d, [(64, 56), (62, 48)], (80, 60, 30, 255), 2)
    # big friendly eyes + wide grin
    for ex in (50, 82):
        ell(d, ex, 88, 11, 12, (250, 250, 235, 255))
        ell(d, ex + 2, 90, 5.5, 6.5, (60, 40, 20, 255))
        ell(d, ex + 4, 87, 1.8, 1.8, (255, 255, 255, 255))
    d.arc(P(42, 92, 90, 124), start=20, end=160, fill=(70, 50, 30, 255), width=3 * S)
    ell(d, 66, 120, 7, 3, (190, 80, 80, 255))                                                # tongue
    # the teacup, held up in two stubby hands
    ell(d, 66, 150, 22, 6, (250, 250, 250, 255))                                             # rim
    poly(d, [(44, 150), (88, 150), (82, 170), (50, 170)], (245, 245, 240, 255), (170, 170, 160, 255), 1)
    ell(d, 66, 150, 19, 4, (170, 110, 60, 255))                                              # tea
    d.arc(P(84, 152, 98, 166), start=270, end=90, fill=(220, 220, 215, 255), width=2 * S)    # handle
    ell(d, 44, 162, 8, 7, (120, 160, 90, 255))
    ell(d, 88, 162, 8, 7, (120, 160, 90, 255))
    for k, sx in enumerate((58, 66, 74)):                                                    # steam
        pts = [(sx + 3 * math.sin((t + k) * 0.9), 144 - t * 5) for t in range(7)]
        line(d, pts, (240, 240, 240, 180), 1.6)
    return finish(img, "grumbol")


# ---------------------------------------------------------------------------------------------------------
def kestrel():
    """A sharp debt collector: slicked hair, a monocle, a high collar, a ledger and a coin."""
    img, d = canvas((120, 40, 50), (45, 15, 25))
    for y in range(0, H, 12):                                 # faint ledger lines
        line(d, [(0, y), (W, y)], (150, 70, 80, 70), 0.8)
    # coat + high collar
    poly(d, [(8, 190), (20, 146), (66, 132), (112, 146), (124, 190)], (30, 30, 40, 255))
    poly(d, [(36, 150), (58, 124), (66, 146)], (60, 60, 75, 255))
    poly(d, [(96, 150), (74, 124), (66, 146)], (60, 60, 75, 255))
    poly(d, [(60, 140), (72, 140), (70, 170), (62, 170)], (235, 230, 225, 255))             # shirt
    poly(d, [(62, 142), (70, 142), (68, 160), (64, 160)], (140, 20, 30, 255))               # tie
    # neck + long face
    poly(d, [(58, 116), (74, 116), (73, 136), (59, 136)], (220, 200, 185, 255))
    poly(d, [(42, 80), (90, 80), (86, 112), (66, 128), (46, 112)], (228, 210, 195, 255))
    ell(d, 66, 84, 24, 22, (228, 210, 195, 255))
    # slicked hair with a sharp widow's peak
    poly(d, [(40, 84), (42, 62), (66, 54), (92, 62), (92, 84), (80, 70), (66, 78), (52, 70)], (25, 25, 30, 255))
    line(d, [(48, 66), (84, 62)], (70, 70, 85, 255), 1)
    # narrowed eyes, one behind a gold monocle with a chain
    for ex in (56, 77):
        ell(d, ex, 92, 4.5, 2.4, (255, 255, 255, 255))
        ell(d, ex + 1, 92, 2, 2.2, (70, 110, 60, 255))
        line(d, [(ex - 6, 86), (ex + 5, 88)], (25, 25, 30, 255), 1.8)
    ell(d, 77, 92, 8, 8, None, (220, 180, 60, 255), 2)
    line(d, [(84, 96), (92, 120), (88, 140)], (220, 180, 60, 255), 1)
    # thin knowing smile + a long nose
    line(d, [(64, 92), (61, 106), (66, 107)], (180, 150, 135, 255), 1.4)
    line(d, [(58, 115), (66, 117), (76, 112)], (120, 60, 60, 255), 1.6)
    # the ledger, held up, with a coin on top
    poly(d, [(16, 176), (52, 160), (60, 190), (22, 190)], (90, 50, 30, 255), (40, 20, 10, 255), 1)
    line(d, [(22, 180), (52, 167)], (230, 215, 170, 255), 1.2)
    line(d, [(24, 185), (54, 172)], (230, 215, 170, 255), 1.2)
    ell(d, 40, 166, 7, 7, (235, 195, 70, 255), (150, 110, 20, 255), 1)
    ell(d, 40, 166, 3, 3, None, (150, 110, 20, 255), 1)
    return finish(img, "kestrel")


if __name__ == "__main__":
    for fn in (pell, grumbol, kestrel):
        print(fn())

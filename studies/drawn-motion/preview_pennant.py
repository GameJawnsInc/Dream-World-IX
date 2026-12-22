"""How the Signal Tower's red pennant is cut out of the painting and made to wave, and a MOCK of it to judge a wave by.

``clean`` and ``frames`` are what ../aerie-campaign/artpass/tower_pennant.py puts into the room. Run by itself this changes
no room: it writes GIFs to the folder you name. It was made before any kit work, to see whether the flag can be taken out of the
plate without a re-render (a patch of Mist over it), whether a small loop of whole-flag pictures reads as cloth, and which
of stock's rates suits it.

    py studies/drawn-motion/preview_pennant.py <output folder> <a plate.png with the pennant painted in it>

The room's own plate no longer has it. The last that does: `git show 90e975073:studies/aerie-campaign/HG_TOWER/art/plate.png`.

pennant_speeds.gif : the same 8 pictures held 2, 3 and 4 ticks each (rate 128, the game's commonest; 86; 64)
pennant_room.gif   : the room as the screen frames it, at the game's rate
pictures/          : what a [[tile_animation]] row would ship -- pennant_0..7.png, the plate without the painted
                     pennant (plate_nopennant.png), and the row itself (row.toml)
The GIFs run at the game's 30 ticks a second (30, 30, 40 ms).
"""
import math
import sys
import tomllib
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOM = Path(__file__).resolve().parents[1] / "aerie-campaign" / "HG_TOWER"
K = 4                                   # picture pixels per game pixel
N = 8                                   # pictures in the loop
BOX = (396, 928, 548, 988)              # the pictures' shared box, picture px, on whole game pixels
Z = 3990                                # just in front of the plate (4000)
PATCH = (396, 930, 533, 986)            # what the Mist is laid over: the painted pennant and its halo, up to the pole's outline
CLOTH = (944, 988)                      # the rows where the patch's pole side is cloth and halo, not Mist
POLE = 539                              # where the pole's own paint starts
HOIST, LENGTH = 537.0, 124.0            # the pole's edge and the pennant's length, picture px
WAVE = 6.5                              # tower.py flag()'s own wave number along the cloth
LIFT = 2.6 * K                          # the swing at the tip, up and down each way (see PLAN.md, the sideways ripple)


def composite(plate, picture):
    """The room as the game stacks it, with ``plate`` for its plate and one ``picture`` of the pennant at its depth:
    every layer back to front, the light layers added."""
    scene = tomllib.loads((ROOM / "hg_tower.scene.toml").read_text(encoding="utf-8"))
    im = Image.new("RGB", (384 * K, 448 * K))
    rows = scene["layers"] + [{"image": picture, "position": [BOX[0] // K, BOX[1] // K], "z": Z}]
    for la in sorted(rows, key=lambda la: -la["z"]):
        p = la["image"]
        p = plate if p == "art/plate.png" else p if isinstance(p, Image.Image) else Image.open(ROOM / p)
        p = p.convert("RGBA")
        x, y = (v * K for v in la.get("position", (0, 0)))
        if "Abr_1" in la.get("shader", ""):
            box = (x, y, x + p.width, y + p.height)
            im.paste(ImageChops.add(im.crop(box), p.convert("RGB")), box[:2])
        else:
            im.paste(p, (x, y), p)
    return im


def cloth(im):
    """The painted pennant alone: its pixels, and a soft mask that leaves the painter's pale halo out."""
    a = np.asarray(im.crop(BOX), float)
    red = np.clip((a[..., 0] - np.maximum(a[..., 1], a[..., 2]) - 45.0) / 45.0, 0, 1)
    return a, red


def clean(im):
    """The picture without the pennant: the Mist just above it laid over it, and the difference at the patch's edges
    (left, top, bottom, and the pole's side above the cloth) spread smoothly across it, so no edge shows. The strip of
    painted cloth between the patch and the pole stays: the pictures always cover it."""
    x0, y0, x1, y1 = PATCH
    a, h = np.asarray(im, float), y1 - y0
    dst, src = a[y0:y1, x0:x1], a[y0 - h:y0, x0:x1]
    d = dst - src
    f = np.zeros_like(d)
    f[0], f[-1], f[:, 0], f[:, -1] = d[0], d[-1], d[:, 0], d[:, -1]
    r0, r1 = CLOTH[0] - y0, min(CLOTH[1] - y0, h - 1)
    for _ in range(4000):
        f[r0:r1, -1] = f[r0:r1, -2]
        f[1:-1, 1:-1] = (f[:-2, 1:-1] + f[2:, 1:-1] + f[1:-1, :-2] + f[1:-1, 2:]) / 4
    out = a.copy()
    out[y0:y1, x0:x1] = src + f
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def frames(im):
    """N pictures of the pennant, one whole wave apart from first to last + 1: (RGBA image) each, all in BOX."""
    a, red = cloth(im)
    h, w = red.shape
    # the cloth runs one game pixel over the pole, so no pale sliver shows between; its last clean column is carried there
    # (the paint within a few pixels of the pole has the painter's flecks in it)
    hoist = int(HOIST) - BOX[0] - 8
    red = red.copy()
    red[:, hoist:] = red[:, hoist:hoist + 1]
    a = a.copy()
    a[:, hoist:] = a[:, hoist:hoist + 1]
    # colour carried past the mask's edge, so a soft edge never picks up Mist or halo
    core = red > 0.95
    col = np.where(core[..., None], a, 0)
    cols = col.sum(0) / np.maximum(core.sum(0), 1)[:, None]
    good = np.flatnonzero(core.sum(0) > 0)
    cols = np.stack([np.interp(np.arange(w), good, cols[good, c]) for c in range(3)], 1)
    body = np.where(core[..., None], a, cols[None])
    out = []
    X, Y = np.meshgrid(np.arange(w, dtype=float), np.arange(h, dtype=float))
    s = np.clip((HOIST - BOX[0] - X) / LENGTH, 0, 1.15)
    for k in range(N):
        ph = 2 * math.pi * k / N
        wave = np.sin(s * WAVE - ph)                    # MINUS: the wave runs from the pole to the tip
        sy = Y + LIFT * s * wave
        sx = X - 1.6 * K * s * np.sin(s * WAVE - ph + 0.6)
        ix, iy = np.clip(sx, 0, w - 1.001), np.clip(sy, 0, h - 1.001)
        x0, y0 = ix.astype(int), iy.astype(int)
        fx, fy = (ix - x0)[..., None], (iy - y0)[..., None]

        def take(g):
            return ((g[y0, x0] * (1 - fx) + g[y0, x0 + 1] * fx) * (1 - fy)
                    + (g[y0 + 1, x0] * (1 - fx) + g[y0 + 1, x0 + 1] * fx) * fy)
        rgb = take(body) * (1.0 + 0.16 * np.sin(s * WAVE - ph + 1.3) * np.clip(s * 3, 0, 1))[..., None]
        al = take(red[..., None])[..., 0]
        al[:4], al[-4:], al[:, :4], al[:, POLE + 3 - BOX[0]:] = 0, 0, 0, 0   # one clear game pixel round the art (the texture wraps)
        out.append(Image.fromarray(np.dstack([np.clip(rgb, 0, 255), al * 255]).astype(np.uint8), "RGBA"))
    return out


def save(path, ims):
    pal = ims[0].quantize(255, method=Image.Quantize.MAXCOVERAGE)     # keeps the small flags' colours
    ims = [i.quantize(palette=pal, dither=Image.Dither.NONE) for i in ims]
    ims[0].save(path, save_all=True, append_images=ims[1:], loop=0,
                duration=[(30, 30, 40)[i % 3] for i in range(len(ims))])
    print(path, ims[0].size, f"{Path(path).stat().st_size / 1024:.0f} KB")


def main(out, painted):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    plate = Image.open(painted).convert("RGB")
    bare, fr = clean(plate), frames(plate)
    ship = out / "pictures"
    ship.mkdir(exist_ok=True)
    bare.save(ship / "plate_nopennant.png")
    for k, im in enumerate(fr):
        im.save(ship / f"pennant_{k}.png")
    names = ", ".join(f'"art/pennant_{k}.png"' for k in range(N))
    (ship / "row.toml").write_text(
        f'[[tile_animation]]\nname = "pennant"\nimages = [{names}]\n'
        f"position = [{BOX[0] // K}, {BOX[1] // K}]\nsize = [{(BOX[2] - BOX[0]) // K}, {(BOX[3] - BOX[1]) // K}]\n"
        f"z = {Z}\n", encoding="utf-8")
    pics = [composite(bare, im) for im in fr]
    sheet = Image.new("RGB", (4 * 300, 2 * 180))
    for k, p in enumerate(pics):
        sheet.paste(p.crop((370, 896, 570, 1016)).resize((300, 180), Image.LANCZOS), (k % 4 * 300, k // 4 * 180))
    sheet.save(out / "pennant_frames.png")
    crop = (330, 896, 650, 1096)
    small = [p.crop(crop).resize((400, 250), Image.LANCZOS) for p in pics]
    ims = []
    for t in range(96):                                 # 96 ticks: whole loops of all three
        im = Image.new("RGB", (1220, 280), "#1c1c22")
        d = ImageDraw.Draw(im)
        for j, hold in enumerate((2, 3, 4)):
            im.paste(small[t // hold % N], (j * 410, 30))
            rate = {2: "rate 128 (the game's commonest)", 3: "rate 86", 4: "rate 64"}[hold]
            d.text((j * 410 + 8, 9), f"{rate}: {hold} ticks a picture, {30 / hold:g} a second", fill="#e8e4da")
        ims.append(im)
    save(out / "pennant_speeds.gif", ims)
    view = (0, 224 * K, 384 * K, 448 * K)
    big = [p.crop(view).resize((960, 560), Image.LANCZOS) for p in pics]
    save(out / "pennant_room.gif", [big[t // 2 % N] for t in range(48)])


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])

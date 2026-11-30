r"""TIER W / the author's pass -- repaint the three exported pages `ramuh_author_reskin.toml` reads.

The art is decoded stock art and stays in SCRATCH; this script only stamps plain shapes onto it, so
the edit can be rebuilt from the committed specs.  It holds no stock byte.

    py author_pass_art.py scenery     # after `export-art --ef 186 --art-lane paint --out <ROOT>/art`
    py author_pass_art.py creature    # after the re-export `--from` the recoloured build, into <ROOT>/art-recoloured

    ROOT = C:/gd/SCRATCH/summon-format/author-pass/ef186  (or `--root`)

`scenery` stamps the two indexed cells in place:

  cell.s0.x448_y256   an 8-texel checker of the row's brightest and darkest used opaque entries
                      over texels x 24..103, y 40..103
  cell.s0.x640_y256   8-texel diagonal stripes of the same two kinds of entry over x 8..103, y 8..103,
                      which is inside the scroll blit's source band (VRAM (640,256) 56x112)

`creature` paints the robe page's RGBA render (`tex.part4.paint.png`): a white zigzag bolt, a white
square frame and a black square inside it.  It must be the render re-exported from the recoloured
build, because the same spec recolours that page's palette.

The shapes only have to be plainly different from stock and plainly deliberate.  Stamping a page
that already carries its stamp writes the same page again.
"""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

ROOT = Path("C:/gd/SCRATCH/summon-format/author-pass/ef186")
BOLT = [(20, 60), (60, 60), (44, 84), (84, 84), (40, 124), (52, 94), (18, 94)]


def _extremes(im, lo_index: int, hi_index: int):
    """The brightest and darkest palette entries the page USES, among indices lo..hi-1."""
    pal = im.getpalette()
    used = Counter(im.tobytes())

    def lum(i):
        r, g, b = pal[3 * i:3 * i + 3]
        return 0.299 * r + 0.587 * g + 0.114 * b

    cand = [i for i in used if lo_index <= i < hi_index]
    return max(cand, key=lum), min(cand, key=lum)


def scenery(root: Path) -> None:
    from PIL import Image
    # (448,256): entries 0 and 184..255 are the cutout word, so the stamp stays among 1..183
    p = root / "art" / "cell.s0.x448_y256.png"
    im = Image.open(p)
    hi, lo = _extremes(im, 1, 184)
    px = im.load()
    for y in range(40, 104):
        for x in range(24, 104):
            px[x, y] = hi if ((x - 24) // 8 + (y - 40) // 8) % 2 == 0 else lo
    im.save(p)
    print("%s: checker of entries %d / %d" % (p.name, hi, lo))

    # (640,256): entries 196..255 are the cutout word, and 0 is this page's own dark ground
    p = root / "art" / "cell.s0.x640_y256.png"
    im = Image.open(p)
    hi, lo = _extremes(im, 1, 196)
    px = im.load()
    for y in range(8, 104):
        for x in range(8, 104):
            px[x, y] = hi if ((x + y) // 8) % 2 == 0 else lo
    im.save(p)
    print("%s: stripes of entries %d / %d" % (p.name, hi, lo))


def creature(root: Path) -> None:
    from PIL import Image, ImageDraw
    p = root / "art-recoloured" / "tex.part4.paint.png"
    im = Image.open(p).convert("RGBA")
    d = ImageDraw.Draw(im)
    d.polygon(BOLT, fill=(255, 255, 255, 255))
    d.rectangle([92, 70, 120, 98], outline=(255, 255, 255, 255), width=3)
    d.rectangle([100, 78, 112, 90], fill=(0, 0, 0, 255))
    im.save(p)
    print("%s: bolt and framed square" % p.name)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("what", choices=("scenery", "creature"))
    ap.add_argument("--root", default=str(ROOT))
    a = ap.parse_args(argv)
    (scenery if a.what == "scenery" else creature)(Path(a.root))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

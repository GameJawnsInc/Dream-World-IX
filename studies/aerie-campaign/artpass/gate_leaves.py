#!/usr/bin/env python3
"""The Spur Gate's doors opening: four pictures of the gateway, cut from the room painted with its leaves in four places.

    for d in 0 17.5 35 52.5:                                                     (0 = shut; 70 is the painted, open gate)
        py studies/aerie-campaign/artpass/art.py render --room gate --tag leaf<d without its point> -- --swing <d>
        py studies/aerie-campaign/artpass/art.py finish --room gate --tag leaf<...> <the room's options (README)>
        (copy HG_GATE/art/plate.png to out/gate/plate_leaf<...>.png, then `git checkout` the room: finish writes over it)
    py studies/aerie-campaign/artpass/gate_leaves.py                             # writes art/gate_0.png to _3.png, prints the rows
    ... --look DIR      write nothing in the room: only a sheet to judge by, in DIR
    ... --into DIR      write the pictures there: a scratch copy of the room (studies/drawn-motion/bench/gate_bench.py)

As the stock game draws a door: opaque pictures of the whole gateway, one layer, one depth. The posts, the lintel, its knees
and the lantern are the palisade's own slices and stand in front of them, so the pictures reach in under those and only
their foot, on the trodden earth before the sill, is blended into the plate. The depth is the open leaves' far end: behind
every slice of the palisade, in front of the plate. Nobody can be north of the gate while it is shut, so one depth is enough.

The fifth picture is the room as it is: the open leaves (front_leaves__*.png), which people walk between.
To be run again after every new finish of the room. Why it is made this way: studies/drawn-motion/PLAN.md."""
import argparse
import sys
import tomllib
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

HERE = Path(__file__).resolve().parent
ROOM = HERE.parent / "HG_GATE"
OUT = HERE.parent / "out" / "gate"
POSES = ("leaf0", "leaf175", "leaf35", "leaf525")
K = 4                                                       # picture pixels a game pixel
# the gateway, picture px: down the middle of the posts, along the lintel's middle, and the foot a little before the sill
WEST, EAST, TOP, FOOT = 716, 1044, 352, 772
BLEND = 14                                                  # the foot's blend, picture px


def load(path):
    if not path.is_file():
        sys.exit(f"{path} is not there: see this file's head for how it is painted")
    return np.asarray(Image.open(path).convert("RGB"), float)


def slices():
    """What the room's front pieces draw over the pictures: their coverage, and the farthest of them in the gateway."""
    rows = tomllib.loads((ROOM / "hg_gate.scene.toml").read_text(encoding="utf-8"))["layers"]
    over, leaves, far, deep = np.zeros((1792, 1536)), np.zeros((1792, 1536)), 0, 0
    for r in rows:
        name = Path(r["image"]).name
        if not name.startswith("front_"):
            continue
        a = np.asarray(Image.open(ROOM / r["image"]).convert("RGBA"), float)[..., 3] / 255
        x, y = (v * K for v in r["position"])
        x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + a.shape[1], 1536), min(y + a.shape[0], 1792)
        a = a[y0 - y:y1 - y, x0 - x:x1 - x]
        if name.startswith("front_leaves"):
            leaves[y0:y1, x0:x1] = np.maximum(leaves[y0:y1, x0:x1], a)
            deep = max(deep, r["z"])
        else:
            over[y0:y1, x0:x1] = np.maximum(over[y0:y1, x0:x1], a)
            inside = np.zeros_like(over, bool)
            inside[y0:y1, x0:x1] = a > 0.5
            if inside[TOP:FOOT, WEST:EAST].any():
                far = max(far, r["z"])
    return over, leaves, far, deep


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--look", type=Path)
    ap.add_argument("--into", type=Path, default=ROOM / "art", help="another folder for the pictures (a scratch copy's)")
    a = ap.parse_args()
    plate = load(ROOM / "art" / "plate.png")
    poses = [load(OUT / f"plate_{t}.png") for t in POSES]
    over, leaves, far, deep = slices()
    if far >= deep:
        sys.exit(f"a slice of the palisade in the gateway lies at {far}, not in front of the leaves' {deep}")

    cover = np.zeros((1792, 1536))
    cover[TOP:FOOT, WEST:EAST] = 1
    cover[FOOT - BLEND:FOOT] *= np.linspace(1, 0, BLEND + 2)[1:-1, None]
    # everything that is not the same in the open picture has to be inside: the open leaves, and what each pose changes
    out = (leaves > 0.02) & (cover < 1) & (over < 0.98)
    if out.any():
        sys.exit(f"{int(out.sum())} px of the painted open leaves would show round the pictures")
    ring = np.zeros_like(cover, bool)
    ring[TOP - 24:FOOT + 24, WEST - 24:EAST + 24] = True
    ring &= (cover == 0) & (over < 0.5)
    for t, p in zip(POSES, poses):
        d = np.abs(p - plate).mean(-1)
        d = ndimage.uniform_filter(d, 9)
        print(f"{t}: the foot's row differs from the plate by {d[FOOT - 4:FOOT, WEST:EAST][over[FOOT - 4:FOOT, WEST:EAST] < 0.5].mean():.1f}, "
              f"just outside by {d[ring].mean():.1f} at most {d[ring].max():.1f} (of 255)")

    x0, y0 = WEST // K - 1, TOP // K - 1                    # one clear game pixel round every picture (the texture wraps)
    x1, y1 = -(-EAST // K) + 1, -(-FOOT // K) + 1
    box = (slice(y0 * K, y1 * K), slice(x0 * K, x1 * K))
    alpha = np.round(cover[box] * 255).astype("uint8")
    ims = [Image.fromarray(np.dstack([np.round(p[box]).astype("uint8"), alpha])) for p in poses]
    if a.look:
        a.look.mkdir(parents=True, exist_ok=True)
        base = Image.open(ROOM / "art" / "plate.png").convert("RGB")
        fronts = tomllib.loads((ROOM / "hg_gate.scene.toml").read_text(encoding="utf-8"))["layers"]
        fronts = sorted((r for r in fronts if "front_palisade" in r["image"]), key=lambda r: -r["z"])
        sheet = Image.new("RGB", (5 * 560, 620))
        for i, im in enumerate(ims + [None]):
            s = base.convert("RGBA")
            if im is not None:
                s.alpha_composite(im, (x0 * K, y0 * K))
            for r in fronts:
                f = Image.open(ROOM / r["image"]).convert("RGBA")
                x, y = (v * K for v in r["position"])
                s.alpha_composite(f, (max(x, 0), max(y, 0)), (max(-x, 0), max(-y, 0)))
            sheet.paste(s.convert("RGB").crop((600, 250, 1160, 870)), (i * 560, 0))
        sheet.save(a.look / "gate_leaves.png")
        print(a.look / "gate_leaves.png")
        return
    for i, im in enumerate(ims):
        im.save(a.into / f"gate_{i}.png", optimize=True)
    print(f'[[tile_animation]]\nname = "gate"\nimages = [{", ".join(chr(34) + f"art/gate_{i}.png" + chr(34) for i in range(len(ims)))}]\n'
          f"position = [{x0}, {y0}]\nsize = [{x1 - x0}, {y1 - y0}]\nz = {deep}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""The Signal Tower's red pennant, taken out of the painting and cut into the eight pictures the game plays.

    py studies/aerie-campaign/artpass/tower_pennant.py             # after `art.py finish` (and tower_nomirror.py, if run)
    py studies/aerie-campaign/artpass/tower_pennant.py --look DIR  # write nothing in the room: only the pictures to judge by, in DIR

`finish` paints the pennant into the plate. This reads it from there, writes ``art/pennant_0.png`` to ``pennant_7.png`` (one
whole wave, in the shared box of the room's ``[[tile_animation]]`` row, which is in hg_tower.field.toml), and lays Mist over the
painted one in ``plate.png`` and ``plate_nomirror.png``. Run it once after every new finish. A plate with no pennant in it is
refused, so a second run changes nothing. How it is cut, and why it waves the way it does: studies/drawn-motion/PLAN.md and
preview_pennant.py, whose functions this uses."""
import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ART = HERE.parent / "HG_TOWER" / "art"
sys.path.insert(0, str(HERE.parents[1] / "drawn-motion"))
import preview_pennant as P  # noqa: E402

PLATES = ("plate.png", "plate_nomirror.png")


def painted(im):
    """Where the painted pennant is, picture px (x0, y0, x1, y1), and how many pixels of it; None when it is not there."""
    red = P.cloth(im)[1] > 0.9
    red[:, int(P.HOIST) - 4 - P.BOX[0]:] = False         # up to the pole: its own paint has red flecks in it
    if red.sum() < 1000:
        return None
    ys, xs = np.nonzero(red)
    return (int(xs.min()) + P.BOX[0], int(ys.min()) + P.BOX[1], int(xs.max()) + P.BOX[0], int(ys.max()) + P.BOX[1]), int(red.sum())


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--look", metavar="DIR", help="write only the pictures to judge by, here, and leave the room alone")
    ap.add_argument("--bare", help="the room's plate painted without its flags (final.py: out/tower/plate_noflags.png): what is behind the pennant is taken "
                                   "from it. Without: Mist is drawn across, row by row, and behind a painted cloud that shows")
    a = ap.parse_args()
    plates = {n: Image.open(ART / n).convert("RGB") for n in PLATES}
    for n, im in plates.items():
        at = painted(im)
        if at is None:
            sys.exit(f"{n} has no painted pennant: nothing done (this runs once, after a new finish)")
        (x0, y0, x1, y1), count = at
        print(f"{n}: the painted pennant is at {x0}-{x1}, {y0}-{y1}, {count} pixels")
        if x0 < P.PATCH[0] + 4 or y0 < P.PATCH[1] + 4 or y1 > P.PATCH[3] - 4:
            sys.exit(f"{n}: the pennant no longer fits the patch {P.PATCH} laid over it: set BOX, PATCH, POLE and HOIST in preview_pennant.py")
    if a.bare:
        import flags as FL
        cloth, behind = FL.Flag(tuple(P.BOX), int(P.HOIST), -1, 0.0), Image.open(a.bare).convert("RGB")
        bare = {n: FL.out_of_plate(im, [cloth], behind) for n, im in plates.items()}
    else:
        bare = {n: P.clean(im) for n, im in plates.items()}
    pics = P.frames(plates["plate.png"])
    low = max(int(np.nonzero(np.asarray(p)[..., 3].any(1))[0].max()) for p in pics) + P.BOX[1]
    print(f"the wave's lowest painted row is {low}, the box ends at {P.BOX[3]}")
    if a.look:
        out = Path(a.look)
        out.mkdir(parents=True, exist_ok=True)
        rooms = [P.composite(bare["plate.png"], p) for p in pics]
        crop, sheet = (370, 880, 610, 1040), Image.new("RGB", (4 * 480, 3 * 320))
        for k, im in enumerate([plates["plate.png"], bare["plate.png"], bare["plate_nomirror.png"], None, *rooms]):
            if im is not None:
                sheet.paste(im.crop(crop).resize((480, 320), Image.LANCZOS), (k % 4 * 480, k // 4 * 320))
        sheet.save(out / "tower_pennant.png")
        print(out / "tower_pennant.png")
        return
    for n, im in bare.items():
        im.save(ART / n)
    for k, p in enumerate(pics):
        p.save(ART / f"pennant_{k}.png")
    print(f"wrote {len(pics)} pictures and {len(bare)} plates in {ART}")


if __name__ == "__main__":
    main()

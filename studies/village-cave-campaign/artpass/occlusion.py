#!/usr/bin/env python3
"""Find what the PLATE draws under a character that should be in front of him: the occlusion audit.

    py studies/village-cave-campaign/artpass/occlusion.py --room gate --tag art [--passes passes]

The engine draws the plate behind every character and a front piece over a character whose depth is beyond
the piece's foot. So anything in the plate that stands between the camera and a walkable spot on screen
(a lantern post, a tall fern, a fence on the near side of the yard) is drawn UNDER the character who walks
behind it: Zidane walks "through" it. A harness frame catches that only if a walk happens to pass there.

This reads the render's own depth and object-index passes. For a character standing on every walkable spot
(a box 520 tall and 110 wide, the plan's mask every 40 units, his feet at the plan's floor height there), it counts the pixels inside his box where:
  - the plate (index 0) is nearer the camera than he is (by more than 60 units): drawn under him, wrongly;
  - a front piece is nearer than he is but its foot is beyond him: the piece is drawn under him, wrongly.
    (Only a piece kept as ONE layer at its foot's depth: a piece cut into depth slices, out/<key>/pieces.json's
    ``slices``, is drawn at the depths this same pass gives it.)
It prints the spots with the most such pixels and writes out/<key>/occlusion_<tag>.png: the flat picture
(or the render) with the offending pixels in red and the spots they hide in yellow.

Calibrated on the gate's blockout render, which it must fail: the blockout's lantern post and rail fence
stand in front of the yard's east side.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "blockout"))
import rooms as RM  # noqa: E402
import planlib as PL  # noqa: E402

TALL, HALF, MARGIN, STEP = 520.0, 55.0, 60.0, 40.0


def ndimage_erode(mask, n):
    from scipy import ndimage
    return ndimage.binary_erosion(mask, iterations=max(n, 1))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--room", required=True)
    ap.add_argument("--tag", default="art")
    ap.add_argument("--passes", default=None, help="take the index and depth from render_<PASSES>.npz (no haze)")
    ap.add_argument("--top", type=int, default=12)
    ap.add_argument("--inset", type=float, default=0.0,
                    help="check only spots at least this far inside the walkmesh (80 = where the engine lets a walker's "
                         "centre go; 0 = every walkable spot, as before)")
    a = ap.parse_args(argv)
    room = RM.Room(a.room)
    c = json.loads((room.out / "cam.json").read_text(encoding="utf-8"))
    pos = np.array(c["ff9"]["pos"])
    R = np.array([c["ff9"]["right"], c["ff9"]["vertical"], c["ff9"]["forward"]])
    rw, rh = c["range"]
    fy = c["ff9"]["forward"][1]                               # the depth gained per unit up (negative: looking down)

    def project(x, n, up):
        v = (R @ (np.stack([np.asarray(x, float), np.broadcast_to(up, np.shape(x)).astype(float),
                            np.asarray(n, float)], -1) - pos).T)
        return rw / 2 + c["proj"] * v[0] / v[2], rh / 2 - c["proj"] * c["k"] * v[1] / v[2], v[2]

    d = np.load(room.out / f"render_{a.tag}.npz")
    q = np.load(room.out / f"render_{a.passes}.npz") if a.passes else d
    idx, dep = q["index"], q["depth"] * 100.0                 # Blender units -> world units (planar depth)
    H, W = idx.shape
    s = W / (rw * 4.0)                                        # render pixels per canvas pixel / 4
    rows = H / (rh * 4.0 * s)                                 # the render's 15/14 rows
    npz = PL.load_npz(room.out / "plan.npz")
    mask, x0, z0, cell = npz["mask"], float(npz["x0"]), float(npz["z0"]), float(npz["cell"])
    if a.inset > 0:                                           # the engine keeps a walker's centre 80 inside the edge
        mask = ndimage_erode(mask, int(round(a.inset / cell)))
    k = int(STEP / cell)
    ii, jj = np.nonzero(mask[::k, ::k])
    wx, wn = x0 + (jj * k + 0.5) * cell, z0 + (ii * k + 0.5) * cell
    plan = room.plan().P
    up = np.asarray(plan.floor_height(wx, wn), float)        # he stands at the plan's floor height there (0 on a flat plan)
    col, foot, z = project(wx, wn, up)
    _c, head, _z = project(wx, wn, up + TALL)
    half = c["proj"] * HALF / z
    feet = {pid: project(np.array([f[0]]), np.array([f[1]]), np.asarray(plan.floor_height(f[0], f[1]), float))[2][0]
            for pid, (_n, f) in plan.pieces.items()}
    # a piece cut into depth slices (finish.py) is drawn at the depths this same pass gives it: never under him wrongly
    pj = room.out / "pieces.json"
    cut = json.loads(pj.read_text(encoding="utf-8")) if pj.is_file() else {}
    feet = {pid: fz for pid, fz in feet.items() if "slices" not in cut.get(room.plan().P.pieces[pid][0], {})}
    bad = np.zeros((H, W), bool)
    hit = np.zeros(len(wx), int)
    for i in range(len(wx)):
        c0, c1 = int((col[i] - half[i]) * 4 * s), int((col[i] + half[i]) * 4 * s) + 1
        r0, r1 = int(head[i] * 4 * s * rows), int((foot[i] - 1.5) * 4 * s * rows)
        c0, c1, r0, r1 = max(c0, 0), min(c1, W), max(r0, 0), min(r1, H)
        if c1 <= c0 or r1 <= r0:
            continue
        bi, bd = idx[r0:r1, c0:c1].astype(int), dep[r0:r1, c0:c1]
        # his own depth at each row: the camera looks down, so a point higher up his body is nearer the camera
        h = TALL * np.clip((foot[i] - np.arange(r0, r1) / (4 * s * rows)) / max(foot[i] - head[i], 1e-6), 0, 1)
        nearer = bd < (z[i] + fy * h)[:, None] - MARGIN
        wrong = nearer & (bi == 0)
        for pid, fz in feet.items():
            if fz > z[i]:                                     # the piece is drawn under him
                wrong |= nearer & (bi == pid)
        hit[i] = int(wrong.sum())
        bad[r0:r1, c0:c1] |= wrong
    area = np.maximum((2 * half) * (foot - head) * (4 * s) ** 2 * rows, 1)
    frac = hit / area
    order = np.argsort(-frac)
    flagged = frac > 0.02
    print(f"{room.key} ({a.tag}): {len(wx)} walkable spots checked, {int(flagged.sum())} with more than 2% of a "
          f"character hidden by something drawn under him; {int(bad.sum())} offending render pixels")
    for i in order[:a.top]:
        if frac[i] <= 0.0:
            break
        print(f"  ({wx[i]:6.0f}, {wn[i]:6.0f})  {100 * frac[i]:5.1f}% of the character  ({hit[i]} px)")
    flat = room.out / f"flat_{a.tag}.png"
    if flat.is_file():
        img = np.asarray(Image.open(flat).convert("RGB").resize((W, H)), float) / 255.0
    else:
        img = np.clip(d["rgb"], 0, 1) ** (1 / 2.2)
    img = img * 0.55
    img[bad] = (1.0, 0.1, 0.1)
    for i in np.nonzero(flagged)[0]:
        r, cc = int(foot[i] * 4 * s * rows), int(col[i] * 4 * s)
        img[max(r - 3, 0):r + 3, max(cc - 3, 0):cc + 3] = (1.0, 0.9, 0.1)
    out = room.out / f"occlusion_{a.tag}.png"
    Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).save(out)
    print("wrote", out)
    return int(flagged.sum())


if __name__ == "__main__":
    main()

"""The lamp-stone back in the shrine's cage: HM_SQUARE/art/light_shrine.png, which the square shows once the stone is home.

    python studies/village-cave-campaign/artpass/square_light.py [--sheet before_after.png]

No render. The picture is the committed one (the plate and the shrine's depth slices), and this writes what the stone's light
adds to it, as an additive layer like the Lantern Inn's (``light_<name>.png``, shader Abr_1): the stone itself in the seat that
lib.lantern_cage left empty, its light on the iron round it, and a soft halo. A slice nearer than the stone covers it, so the
front bars stand dark before it. The [[mechanism]] ``shrine_light`` in hm_square.field.toml shows the layer by the flag
``stone_returned``. wire.py keeps the layer's row (box and depth) from the committed scene.toml; after a change of the box
here, change it there. Colours: the stone of the Root Chamber (lib.mat_orb).
"""
import argparse
import sys
import tomllib
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "blockout"))
sys.path.insert(0, str(HERE.parents[2] / "ff9mapkit"))
import rooms as RM  # noqa: E402
from ff9mapkit.scene import cam as C  # noqa: E402

BOX = (344, 100, 82, 84)                # the layer, in game px: x, y, w, h (black at its edge)
K = 4                                   # texels per game px
SHRINE = (0.0, -500.0)                  # plans/square.py's SHRINE
CAGE, BAR_TOP = 878.0, 190.0            # lib.lantern_cage's base height, and its h
R = 66.0                                # the stone: it rests on the seat's rim (56 across the middle, 84 above the base) under the cap
UP = CAGE + 84.0 + (R * R - 56.0 * 56.0) ** 0.5
HEART, MID, RIM = (1.0, 0.95, 0.76), (1.0, 0.74, 0.32), (0.93, 0.43, 0.11)
LIGHT = np.array([1.0, 0.70, 0.34])     # what it throws on the iron
AIR = np.array([1.0, 0.64, 0.27])       # the halo


def picture(art, layers, box):
    """The room's own picture inside ``box``, and the depth of the shrine's slice that shows at each texel (inf: the plate)."""
    x, y, w, h = (v * K for v in box)
    pic = np.asarray(Image.open(art / "plate.png").convert("RGB").crop((x, y, x + w, y + h)), float) / 255
    dep = np.full(pic.shape[:2], np.inf)
    slices = []
    for row in sorted((r for r in layers if "front_" in r["image"]), key=lambda r: -r["z"]):          # far to near
        im = Image.new("RGBA", (w, h))
        im.paste(Image.open(art.parent / row["image"]).convert("RGBA"), (row["position"][0] * K - x, row["position"][1] * K - y))
        a = np.asarray(im, float) / 255
        if not a[..., 3].any():
            continue
        pic = pic * (1 - a[..., 3:]) + a[..., :3] * a[..., 3:]
        dep = np.where(a[..., 3] > 0.5, row["z"], dep)
        slices.append((row["z"], a[..., 3]))
    return pic, dep, slices


def spots(cam, dep, box):
    """Where each texel's surface stands in the world, from its canvas px and its slice's depth (cam.project run backwards)."""
    v, u = np.mgrid[0:box[3] * K, 0:box[2] * K]
    cx, cy = box[0] + (u + 0.5) / K, box[1] + (v + 0.5) / K
    far = (np.where(np.isfinite(dep), dep, 1e5) - cam.depthOffset) * 4
    r = np.stack([(cx - cam.centerOffset[0] - cam.range[0] / 2) * far / cam.proj,
                  (cy - cam.centerOffset[1] - cam.range[1] / 2) * far / cam.proj, far], -1)
    M = np.array(cam.Rf(), float)
    M[:, 1] *= -1                                           # the engine flips y before it turns
    return (r - np.array(cam.t, float)) @ np.linalg.inv(M).T


def stone_light(cam, pic, dep, slices, box):
    """What the stone adds to ``pic``: (h, w, 3), 0..1."""
    at = np.array([SHRINE[0], UP, SHRINE[1]])
    u0, v0 = C.to_canvas(tuple(at), cam)
    rad = C.to_canvas((at[0] + R, at[1], at[2]), cam)[0] - u0
    v, u = np.mgrid[0:box[3] * K, 0:box[2] * K]
    dx, dy = box[0] + (u + 0.5) / K - u0, box[1] + (v + 0.5) / K - v0
    dist = np.hypot(dx, dy)
    # the iron round it: nearer is brighter. What shows us its outside gets little of it (the cap, the front bars), and so
    # does what the tray shades (the brackets and the pillar); what the sun lights already takes less
    P = spots(cam, dep, box)
    d = np.linalg.norm(P - at, axis=-1)
    here = np.isfinite(dep) & (d < 420)
    height, nearer = P[..., 1] - CAGE, dep < C.depth(tuple(at), cam)
    faces = np.select([height > BAR_TOP + 14, height < 4, height < 34, nearer], [0.0, 0.08, 1.0, 0.22], 1.0)
    lit = pic * (1.15 - pic).clip(0) * (np.where(here, faces * 2.6 / (1 + (d / 88.0) ** 2), 0.0))[..., None] * LIGHT
    # the air: a tight glow and a wide one, gone at the box's edge
    edge = np.clip(np.minimum.reduce([u, v, box[2] * K - 1 - u, box[3] * K - 1 - v]) / K / 12.0, 0, 1)
    air = (0.36 * np.exp(-((dist / rad - 0.8).clip(0) / 0.9) ** 2) + 0.24 * np.exp(-(dist / rad / 2.7) ** 2)) * edge * edge * (3 - 2 * edge)
    add = lit * edge[..., None] + air[..., None] * AIR
    # the stone: a clean sphere, pale at the heart and ember at the rim, behind whatever stands nearer
    m = np.sqrt((1 - (dist / rad) ** 2).clip(0))
    c = np.where(m[..., None] > 0.62, np.array(MID) + (np.array(HEART) - MID) * ((m - 0.62) / 0.38)[..., None],
                 np.array(RIM) + (np.array(MID) - RIM) * (m / 0.62)[..., None])
    front = np.zeros(dep.shape)
    for z, a in slices:
        if z < C.depth((at[0], at[1], at[2] - R * 0.6), cam):
            front = 1 - (1 - front) * (1 - a)
    front = np.asarray(Image.fromarray((front * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(7)), float) / 255    # no slivers
    cover = ((rad - dist) * K + 0.5).clip(0, 1) * (1 - front)
    add = add * (1 - cover[..., None] * 0.75) + (c - pic).clip(0) * cover[..., None]
    add[[0, -1]] = 0
    add[:, [0, -1]] = 0
    return add.clip(0, 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sheet", help="also write the cage without and with the light, side by side")
    a = ap.parse_args()
    room = RM.Room("square")
    layers = tomllib.loads(room.scene_toml.read_text(encoding="utf-8"))["layers"]
    pic, dep, slices = picture(room.art, layers, BOX)
    add = stone_light(room.kit_camera(), pic, dep, slices, BOX)
    out = room.art / "light_shrine.png"
    Image.fromarray((add * 255 + 0.5).astype(np.uint8), "RGB").save(out, optimize=True)
    print(f"{out.name}: position = {list(BOX[:2])}, size = {list(BOX[2:])}, z = {min(z for z, _a in slices) - 1}")
    if a.sheet:
        both = np.concatenate([pic, np.ones((pic.shape[0], 8, 3)), (pic + add).clip(0, 1)], 1)
        im = Image.fromarray((both * 255 + 0.5).astype(np.uint8), "RGB")
        im.resize((im.width * 2, im.height * 2), Image.LANCZOS).save(a.sheet)


if __name__ == "__main__":
    main()

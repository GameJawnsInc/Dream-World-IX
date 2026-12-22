#!/usr/bin/env python3
"""A room's flags, taken out of its painting and cut into the pictures the game plays.

    py studies/aerie-campaign/artpass/flags.py --room tower                       # after `art.py finish` (and tower_nomirror.py, if run)
    py studies/aerie-campaign/artpass/flags.py --room yard --bare <a plate.png>   # after `art.py finish`; --bare: see below. Also gate, shrine
    ... --look DIR      write nothing in the room: only a sheet to judge by, in DIR

`finish` paints the flags into the plate. This reads them from there, writes eight pictures a group (``art/<group>_0.png`` to
``_7.png``, one whole wave, the box of the room's ``[[tile_animation]]`` row, printed at the end), and takes the painted ones
out of the plate. Run it once after every new finish: a plate with no flags in it is refused, so a second run changes nothing.
As in the stock game a group is one patch with all its flags, and every flag in it has its own moment of the wave.

What is left behind a flag. Where only Mist is behind (all of the tower's) the Mist beside it is drawn across. Elsewhere there
is timber, the camp or a rock floor behind, so the room is painted once more without the cloth and patched from that:

    py studies/aerie-campaign/artpass/art.py render --room yard --tag noflags --lamps 0 --flags 0        (shrine the same; gate without --lamps 0)
    py studies/aerie-campaign/artpass/art.py finish --room yard --tag noflags <the room's options, without --unlit>
    (keep that plate.png aside, then `git checkout` the room's art: finish writes over it)

A flag on a front piece (the Gate's pennant on the palisade, the Shrine's rag on its stick) is taken out of the piece's slices
too. One layer at one depth is enough for each: nobody can be seen where the Gate's hangs, and at the front of the rag's own
depth every walker sorts right but for a sliver of a head from 7 of 1,800 places. The rag's knot stays on the stick as painted.

Why a flag waves the way it does: studies/drawn-motion/PLAN.md. The tower's red pennant has a script of its own,
tower_pennant.py (cut the way the owner saw it and said "Looks right"): run that one first, then this."""
import argparse
import math
import sys
import tomllib
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "drawn-motion"))
import preview_pennant as P  # noqa: E402

K, N = P.K, P.N                         # picture pixels a game pixel; pictures in the loop
LUM = np.array([0.299, 0.587, 0.114])


class Flag:
    """One painted flag. ``box``: a loose box round its cloth, picture px. ``hoist``: the column where it is made fast.
    ``way``: +1 it streams right of it, -1 left. ``at``: its moment of the wave, radians. ``waves``: radians of wave along
    it. ``lift``, ``slip``: how far its free end goes up and down, and along, picture px each way. ``dye``: "red", "blue", or
    "code" for the square signal flags of any colour."""

    def __init__(self, box, hoist, way, at, waves=6.5, lift=10.4, slip=6.4, shade=0.16, dye="red"):
        self.box, self.hoist, self.way, self.at, self.dye = box, hoist, way, at, dye
        self.waves, self.lift, self.slip, self.shade = waves, lift, slip, shade


def code(box, hoist, at):
    return Flag(box, hoist, -1, at, waves=3.4, lift=4.6, slip=2.6, shade=0.13, dye="code")


ROOMS = {
    "tower": {"dir": "HG_TOWER", "plates": ("plate.png", "plate_nomirror.png"), "groups": {
        "deckflags": [code((404, 988, 446, 1024), 442, 0.0), code((402, 1022, 446, 1058), 443, 2.3),
                      code((400, 1055, 446, 1092), 443, 4.4)],
        "mastflags": [code((99, 1118, 149, 1169), 147, 1.1), code((102, 1167, 150, 1211), 148, 3.6),
                      code((105, 1210, 151, 1255), 149, 5.5), code((100, 1254, 152, 1296), 150, 2.4),
                      code((192, 1122, 232, 1168), 231, 4.7), code((194, 1168, 232, 1212), 231, 0.6),
                      code((186, 1210, 232, 1255), 231, 2.9)]}},
    "yard": {"dir": "HG_YARD", "plates": ("plate.png",), "groups": {
        "pennants": [Flag((1562, 200, 1744, 262), 1565, 1, 0.0, lift=11.0, slip=6.0),
                     Flag((1784, 200, 1940, 262), 1787, 1, 2.6, lift=11.0, slip=6.0)]}},
    "gate": {"dir": "HG_GATE", "plates": ("plate.png",), "slices": "front_palisade__*.png", "z": 1862, "groups": {
        "pennant": [Flag((1380, 322, 1526, 378), 1385, 1, 0.0, lift=11.0, slip=6.0)]}},
    "shrine": {"dir": "HG_SHRINE", "plates": ("plate.png",), "slices": "front_rag__*.png", "z": 1494, "groups": {
        "rag": [Flag((396, 816, 512, 868), 410, 1, 0.0, waves=5.2, lift=8.0, slip=5.0, dye="blue")]}},
}


def cloth(im, fl):
    """Where the flag's cloth is, 0 to 1, over its box: strong colour (red, yellow, the white flags' cream) or the deep blue;
    neither Mist, nor the painter's pale halo, nor a grey rope, nor timber."""
    x0, y0, x1, y1 = fl.box
    a = np.asarray(im, float)[y0:y1, x0:x1]
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    if fl.dye == "red":                 # the pennants, over pink timber too: long tails with a notch between, kept as they are
        m = r - np.maximum(g, b) > 62
    elif fl.dye == "blue":              # the rag; what is left of its hoist is the knot, which stays
        m = b - r > 45
        m[:, :fl.hoist - x0] = False
    else:
        m = ndimage.binary_opening((r - b > 34) | ((b - r > 22) & (a @ LUM < 105)), iterations=1)
    lab, n = ndimage.label(ndimage.binary_dilation(m, iterations=1))
    if n > 1:                           # only the flag itself: the largest piece, and what nearly touches it
        size = ndimage.sum(m, lab, range(1, n + 1))
        m &= lab == 1 + int(np.argmax(size))
    if fl.dye != "code":
        return a, m
    # a square flag is whole cloth: the paint is pale where two colours of a flag meet; and no wisps of the brush past its edge
    g = np.pad(m, 6)
    g = ndimage.binary_fill_holes(ndimage.binary_closing(g, iterations=4))
    return a, ndimage.binary_opening(g, iterations=3)[6:-6, 6:-6]


def pictures(im, flags):
    """The group's pictures and its box in game px."""
    pad = 12
    gx0 = (min(f.box[0] for f in flags) - pad) // K
    gy0 = (min(f.box[1] for f in flags) - pad) // K
    gx1 = min(-(-(max(f.box[2] for f in flags) + pad) // K), im.width // K)       # never past the canvas
    gy1 = min(-(-(max(f.box[3] for f in flags) + pad) // K), im.height // K)
    H, W = (gy1 - gy0) * K, (gx1 - gx0) * K
    out = [np.zeros((H, W, 4)) for _ in range(N)]
    for fl in flags:
        a, m = cloth(im, fl)
        x0, y0 = fl.box[0] - gx0 * K, fl.box[1] - gy0 * K
        full, body = np.zeros((H, W)), np.zeros((H, W, 3))
        full[y0:y0 + m.shape[0], x0:x0 + m.shape[1]] = m
        body[y0:y0 + m.shape[0], x0:x0 + m.shape[1]] = a
        # its own colour carried past its edge, from a little inside it, so an edge never picks up Mist or halo
        core = ndimage.binary_erosion(full > 0, iterations=2)
        near = ndimage.distance_transform_edt(~core, return_distances=False, return_indices=True)
        body = np.where(core[..., None], body, body[near[0], near[1]])
        soft = np.clip(ndimage.gaussian_filter(full, 0.7 if fl.dye == "code" else 1.1), 0, 1)
        X, Y = np.meshgrid(np.arange(W, dtype=float), np.arange(H, dtype=float))
        hoist = fl.hoist - gx0 * K
        xs = np.nonzero(full.any(0))[0]
        length = float(max(hoist - xs.min(), xs.max() - hoist))
        s = np.clip((X - hoist) * fl.way / length, 0, 1.15)
        for k in range(N):
            ph = 2 * math.pi * k / N + fl.at
            sy = Y + fl.lift * s * np.sin(s * fl.waves - ph)                    # MINUS: the wave runs from the hoist to the end
            sx = X + fl.way * fl.slip * s * np.sin(s * fl.waves - ph + 0.6)
            at = [np.clip(sy, 0, H - 1), np.clip(sx, 0, W - 1)]
            rgb = np.stack([ndimage.map_coordinates(body[..., c], at, order=1) for c in range(3)], -1)
            rgb *= (1.0 + fl.shade * np.sin(s * fl.waves - ph + 1.3) * np.clip(s * 3, 0, 1))[..., None]
            al = ndimage.map_coordinates(soft, at, order=1)
            o = out[k]                                                          # flags of a group do not cover each other much
            keep = al[..., None]
            o[..., :3] = o[..., :3] * (1 - keep) + np.clip(rgb, 0, 255) * keep
            o[..., 3] = o[..., 3] * (1 - al) + al
    ims = []
    for o in out:
        al = o[..., 3].copy()
        rgb = o[..., :3] / np.maximum(al, 1e-6)[..., None]
        edge = max(al[:K].max(), al[-K:].max(), al[:, :K].max(), al[:, -K:].max())
        assert edge < 0.02, "a flag reaches the edge of its box: one clear game pixel must stay round it (the texture wraps)"
        ims.append(Image.fromarray(np.dstack([np.clip(rgb, 0, 255), al * 255]).round().astype(np.uint8), "RGBA"))
    return ims, (gx0, gy0, gx1 - gx0, gy1 - gy0)


def out_of_plate(im, flags, bare=None):
    """The plate without the flags. With ``bare`` (the room painted without the cloth): from that, feathered in. Without: the
    Mist on either side of the flag drawn across it, row by row, so the swells run on behind it."""
    a = np.asarray(im, float).copy()
    for fl in flags:
        _a, m = cloth(im, fl)
        x0, y0, x1, y1 = fl.box
        g = 14
        X0, Y0, X1, Y1 = x0 - g, y0 - g, min(x1 + g, im.width), min(y1 + g, im.height)
        full = np.zeros((Y1 - Y0, X1 - X0), bool)
        full[g:g + m.shape[0], g:g + m.shape[1]] = m
        w = ndimage.binary_dilation(full, iterations=8)                         # the cloth and the painter's halo round it
        cols = (np.arange(X0, X1) - fl.hoist) * fl.way
        w[:, cols < 3] = False                                                  # the pole's or the rope's own paint stays
        if bare is not None:
            new = np.asarray(bare, float)[Y0:Y1, X0:X1]
            soft = np.clip(ndimage.gaussian_filter(ndimage.binary_dilation(w, iterations=2).astype(float), 2.0), 0, 1)
            soft[:, cols < 0] = 0
        else:
            now = np.asarray(im, float)[Y0:Y1, X0:X1]
            free, tied = (slice(0, 5), slice(-7, -1)) if fl.way < 0 else (slice(-5, None), slice(1, 7))
            e0, e1 = now[:, free].mean(1), now[:, tied].mean(1)
            # past the hoist there can be a spar or a rope: a row that is not Mist there takes the free side's Mist alone
            other = (now[:, tied].min((1, 2)) < 135) | (np.ptp(e1, axis=1) > 34)
            other = ndimage.binary_dilation(other, iterations=4)
            e1 = np.where(other[:, None], e0, e1)
            e0, e1 = ndimage.gaussian_filter1d(e0, 1.0, axis=0), ndimage.gaussian_filter1d(e1, 1.0, axis=0)
            t = np.linspace(0, 1, X1 - X0)[None, :, None]
            if fl.way > 0:
                e0, e1 = e1, e0
            new = e0[:, None] * (1 - t) + e1[:, None] * t
            soft = np.clip(ndimage.gaussian_filter(w.astype(float), 1.5), 0, 1)
            soft[:, cols < 2] = 0
        a[Y0:Y1, X0:X1] = a[Y0:Y1, X0:X1] * (1 - soft[..., None]) + new * soft[..., None]
    return Image.fromarray(np.clip(a, 0, 255).round().astype(np.uint8))


def out_of_slice(im, at, flags, plate):
    """A front slice (``im``, its corner ``at`` in picture px) without the cloth: those pixels let the picture behind show.
    The pole's own side, and a dark lashing over the cloth's corner, stay."""
    a = np.asarray(im.convert("RGBA")).copy()
    for fl in flags:
        _a, m = cloth(plate, fl)
        big = np.zeros((plate.height, plate.width), bool)
        big[fl.box[1]:fl.box[3], fl.box[0]:fl.box[2]] = m
        big = ndimage.binary_dilation(big, iterations=4)
        cols = (np.arange(plate.width) - fl.hoist) * fl.way
        big[:, cols < 3] = False
        near = big & (cols < 10)[None]
        big &= ~(near & (np.asarray(plate, float) @ LUM < 45))
        a[..., 3][big[at[1]:at[1] + a.shape[0], at[0]:at[0] + a.shape[1]]] = 0
    return Image.fromarray(a, "RGBA")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--room", required=True, choices=sorted(ROOMS))
    ap.add_argument("--bare", help="the room's plate painted without the cloth (every room but the tower)")
    ap.add_argument("--look", metavar="DIR", help="write only the sheet to judge by, here, and leave the room alone")
    a = ap.parse_args()
    room = ROOMS[a.room]
    art = HERE.parent / room["dir"] / "art"
    if a.room != "tower" and not a.bare:
        ap.error("there is more than Mist behind this room's flags: --bare <the plate painted with --flags 0>")
    bare = Image.open(a.bare).convert("RGB") if a.bare else None
    plates = {n: Image.open(art / n).convert("RGB") for n in room["plates"]}
    for n, im in plates.items():
        for g, flags in room["groups"].items():
            for i, fl in enumerate(flags):
                m = cloth(im, fl)[1]
                w, h = fl.box[2] - fl.box[0], fl.box[3] - fl.box[1]
                if m.sum() < 0.3 * w * h:
                    sys.exit(f"{n}: no flag where {g} {i} should be ({int(m.sum())} px of cloth): nothing done. This runs once, after a "
                             "new finish; if the flags have moved, set their boxes in ROOMS")
    cut = {g: pictures(plates["plate.png"], flags) for g, flags in room["groups"].items()}
    everything = [f for flags in room["groups"].values() for f in flags]
    out = {n: out_of_plate(im, everything, bare) for n, im in plates.items()}
    scene = tomllib.loads(next((HERE.parent / room["dir"]).glob("*.scene.toml")).read_text(encoding="utf-8"))["layers"]
    corner = {Path(la["image"]).name: [v * K for v in la.get("position", (0, 0))] for la in scene}
    for f in sorted(art.glob(room["slices"])) if "slices" in room else ():
        was = Image.open(f)
        now = out_of_slice(was, corner[f.name], everything, plates["plate.png"])
        gone = int((np.asarray(was.convert("RGBA"))[..., 3] != np.asarray(now)[..., 3]).sum())
        if gone:
            print(f"{f.name}: {gone} px of cloth taken out")
            out[f.name] = now
    if a.look:
        d = Path(a.look)
        d.mkdir(parents=True, exist_ok=True)
        for g, (pics, box) in cut.items():
            x0, y0 = box[0] * K - 40, box[1] * K - 40
            x1, y1 = x0 + box[2] * K + 80, y0 + box[3] * K + 80
            rows = [plates["plate.png"], out["plate.png"], out[room["plates"][-1]]]
            for p in pics:
                im = out["plate.png"].copy()
                im.paste(p, (box[0] * K, box[1] * K), p)
                rows.append(im)
            z = 2 if x1 - x0 > 300 else 3
            sheet = Image.new("RGB", (4 * ((x1 - x0) * z + 6), 3 * ((y1 - y0) * z + 6)))
            for i, im in enumerate(rows):
                i += i > 2
                sheet.paste(im.crop((x0, y0, x1, y1)).resize(((x1 - x0) * z, (y1 - y0) * z), Image.LANCZOS),
                            (i % 4 * ((x1 - x0) * z + 6), i // 4 * ((y1 - y0) * z + 6)))
            sheet.save(d / f"{a.room}_{g}.png")
            print(d / f"{a.room}_{g}.png", sheet.size)
    else:
        for n, im in out.items():
            im.save(art / n)
        for g, (pics, box) in cut.items():
            for k, p in enumerate(pics):
                p.save(art / f"{g}_{k}.png")
    for g, (pics, box) in cut.items():
        print(f'{g}: position = [{box[0]}, {box[1]}]   size = [{box[2]}, {box[3]}]   z = {room.get("z", 3990)}')


if __name__ == "__main__":
    main()

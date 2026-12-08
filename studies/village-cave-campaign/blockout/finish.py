#!/usr/bin/env python3
"""A blockout render -> the room's plate and front pieces.

    py studies/village-cave-campaign/blockout/finish.py --room gate [--tag blockout] [--exposure 2.2]

Reads out/<key>/render_<tag>.npz (bl_block.Stage.render), squeezes the square-pixel render back to the
engine's 14/15 rows, tones it (exposure, a gentle S-curve, a little warmth), and writes:

    <ROOM>/art/plate.png            the whole picture: everything a character walks in front of
    <ROOM>/art/front_<name>.png     one hard-edged piece per front-piece pass index (plan.pieces)
    out/<key>/pieces.json           each piece's canvas box in game pixels (wire.py reads it)
    out/<key>/flat_<tag>.png        the picture, for overlays

No brush strokes and no lamp-glow layer: those belong to the art pass (studies/field-painting/vivi-house
finish.py does both). The cut is the same one that study uses, so its pieces line up the same way.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rooms as RM  # noqa: E402


def to_srgb(x):
    x = np.clip(x, 0, None)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - 0.055)


def squeeze(a, mode):
    """From the square-pixel render (15/14 as many rows) to the engine's canvas rows."""
    h, w = a.shape[:2]
    nh = h * 14 // 15
    if a.ndim == 2:
        return np.asarray(Image.fromarray(a.astype(np.float32), "F").resize((w, nh), mode))
    return np.stack([np.asarray(Image.fromarray(a[..., c].astype(np.float32), "F").resize((w, nh), mode))
                     for c in range(a.shape[2])], -1)


def tone(lin, exposure, warm):
    x = lin * exposure
    x = x / (1.0 + 0.35 * x)                          # soft shoulder: lamps and crystals do not clip flat
    s = to_srgb(x)
    s = s + 0.12 * (s - 0.5) * (1 - np.abs(2 * s - 1))  # gentle S
    s[..., 0] *= 1 + warm
    s[..., 2] *= 1 - warm * 0.8
    return np.clip(s, 0, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--room", required=True)
    ap.add_argument("--tag", default="blockout")
    ap.add_argument("--exposure", type=float, default=1.5)
    ap.add_argument("--warm", type=float, default=0.03)
    a = ap.parse_args()
    room = RM.Room(a.room)
    d = np.load(room.out / f"render_{a.tag}.npz")
    lin = squeeze(d["rgb"], Image.LANCZOS).clip(0, None)
    index = np.round(squeeze(d["index"], Image.NEAREST)).astype(int)
    img = tone(lin, a.exposure, a.warm)
    p8 = (img * 255 + 0.5).astype(np.uint8)
    room.out.mkdir(parents=True, exist_ok=True)
    Image.fromarray(p8, "RGB").save(room.out / f"flat_{a.tag}.png")
    rw, rh = room.range
    if img.shape[1] != rw * 4 or img.shape[0] != rh * 4:
        print(f"render is {img.shape[1]}x{img.shape[0]}, not the full {rw * 4}x{rh * 4}: wrote the flat picture only")
        return
    room.art.mkdir(parents=True, exist_ok=True)
    Image.fromarray(p8, "RGB").save(room.art / "plate.png")
    plan = room.plan().P
    meta = {}
    for f in room.art.glob("front_*.png"):            # pieces from an older plan must not linger
        f.unlink()
    for pid, (pname, _foot) in sorted(plan.pieces.items()):
        m = index == pid
        if m.sum() < 200:
            print(f"front piece {pname} (index {pid}) is not in the picture ({int(m.sum())} px); skipped")
            continue
        ys, xs = np.nonzero(m)
        x0, y0 = max(0, (xs.min() - 12) // 4 * 4), max(0, (ys.min() - 12) // 4 * 4)
        x1, y1 = min(m.shape[1], -(-(xs.max() + 13) // 4) * 4), min(m.shape[0], -(-(ys.max() + 13) // 4) * 4)
        # hard alpha, with the plate's own colour bled outside the edge (the engine samples bilinearly)
        bleed = ndimage.binary_dilation(m, iterations=10)
        rgb = np.where(bleed[..., None], p8, 0)
        rgba = np.dstack([rgb, (m * 255).astype(np.uint8)])[y0:y1, x0:x1]
        # a clear ring one game px (4 texels) wide all round: the engine loads each layer's PNG as one texture with
        # Unity's defaults (bilinear, wrap mode REPEAT; AssetManager.LoadTextureGeneric sets neither), so an edge texel
        # blends with the OPPOSITE edge's: a piece the frame cuts (opaque there) drew a 1-px line down its far side
        rgba[:4, :, 3] = 0; rgba[-4:, :, 3] = 0; rgba[:, :4, 3] = 0; rgba[:, -4:, 3] = 0
        Image.fromarray(rgba, "RGBA").save(room.art / f"front_{pname}.png")
        meta[pname] = {"index": pid, "pixels": int(m.sum()), "position": [int(x0) // 4, int(y0) // 4],
                       "size": [int(x1 - x0) // 4, int(y1 - y0) // 4]}
    (room.out / "pieces.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(f"{room.key}: plate {rw * 4}x{rh * 4}; front pieces: "
          + (", ".join(f"{k} {v['size'][0]}x{v['size'][1]} at {v['position']}" for k, v in meta.items()) or "none"))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Calibration probe for the field-art census: ONE field, rendered from the BASE atlas with the same
cell math the census uses, so the instrument can be read before it is trusted.

    py studies/field-art-pastiche/probe.py <field token> [more tokens]

Writes out/probe_<folder>.png (the composite) and out/probe_<folder>_pieces.png (near pieces tinted).
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "ff9mapkit"))
sys.path.insert(0, str(HERE))

import censuslib as L  # noqa: E402


def main(argv):
    out = HERE / "out"
    out.mkdir(exist_ok=True)
    for tok in argv:
        f = L.load_field(tok, pixels=True)
        print(f"{f['folder']}: atlas {f['atlas_size']} ts={f['ts']} sprites={f['n_sprites']} "
              f"overlays={len(f['overlays'])} cams={len(f['cams'])} canvas={f['canvas']}")
        for i, c in enumerate(f["camdesc"]):
            print(f"  cam{i}: {c}")
        img = L.composite(f, cam=0)
        img.save(out / f"probe_{f['folder']}.png")
        pieces = L.pieces(f)
        print(f"  pieces: {len(pieces)}  prop-like: {sum(1 for p in pieces if p['prop'])}")
        for p in sorted(pieces, key=lambda p: -p["tiles"])[:12]:
            print("   ", {k: p[k] for k in ("ov", "z", "tiles", "bbox", "blend", "prop", "under_cov",
                                             "under_same", "active", "kind")})
        L.piece_overlay_image(f, pieces).save(out / f"probe_{f['folder']}_pieces.png")
        L.plate_image(f, pieces).save(out / f"probe_{f['folder']}_plate.png")


if __name__ == "__main__":
    main(sys.argv[1:])

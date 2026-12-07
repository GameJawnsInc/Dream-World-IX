#!/usr/bin/env python3
"""Quick look at a raw render: out/render_<tag>.npz -> out/peek_<tag>.png (plain tone curve, no paint pass)."""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
tag = sys.argv[1] if len(sys.argv) > 1 else "final"
exposure = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
d = np.load(HERE / "out" / f"render_{tag}.npz")
rgb = np.clip(d["rgb"] * exposure, 0, None)
rgb = rgb / (1 + rgb * 0.35)                       # soft shoulder
srgb = np.where(rgb <= 0.0031308, rgb * 12.92, 1.055 * np.clip(rgb, 0, None) ** (1 / 2.4) - 0.055)
im = Image.fromarray((np.clip(srgb, 0, 1) * 255).astype(np.uint8), "RGB")
im = im.resize((im.width, im.height * 14 // 15), Image.LANCZOS)     # back to the engine's 14/15 rows
im.save(HERE / "out" / f"peek_{tag}.png")
v = (0.30 * srgb[..., 0] + 0.59 * srgb[..., 1] + 0.11 * srgb[..., 2]) * 100
print(im.size, "value pcts 10/50/90:", [round(float(x), 1) for x in np.percentile(v, (10, 50, 90))],
      "index values:", sorted(set(np.unique(np.round(d["index"])).astype(int).tolist()))[:20])

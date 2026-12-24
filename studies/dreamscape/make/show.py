"""Look at a render: python3 show.py <name>.npy out.png [x0 y0 x1 y1] [gain]  (rows are squeezed to the canvas's)."""
import sys
import numpy as np
from PIL import Image
import colour as K
import layout as L
a = np.load(L.OUT / sys.argv[1]).astype(np.float32)
im = K.to_srgb((a[..., :3] * float(sys.argv[7]) if len(sys.argv) > 7 else a[..., :3]).clip(0, 1)) + (1 - a[..., 3:4].clip(0, 1)) * np.array([.20, .13, .30])
im = Image.fromarray((im.clip(0, 1) * 255).astype(np.uint8))
im = im.resize((im.width, round(im.height * 14 / 15)), Image.LANCZOS)
if len(sys.argv) > 6 and sys.argv[3] != "-":
    im = im.crop([int(v) for v in sys.argv[3:7]])
im.save(sys.argv[2]); print(im.size)

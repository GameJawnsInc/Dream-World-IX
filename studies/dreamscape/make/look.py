"""look.py out.png a.npy [b.npy] [zoom]: a render as a picture (b, the light from the sky, is added in a plain pink)."""
import sys

import numpy as np
from PIL import Image

import colour as K

z = float(sys.argv[-1]) if sys.argv[-1].replace(".", "").isdigit() else 1.0
fs = [a for a in sys.argv[2:] if a.endswith(".npy")]
a = np.load(fs[0]).astype(np.float32)
rgb = a[..., :3]
for f in fs[1:]:
    rgb = rgb + np.load(f).astype(np.float32)[..., :3] * np.array([.75, .42, .95])
al = a[..., 3:4].clip(0, 1)
im = K.to_srgb(rgb.clip(0, 1)) + (1 - al) * np.array([.22, .16, .34])
im = Image.fromarray((im.clip(0, 1) * 255).astype(np.uint8))
im = im.resize((int(im.width * z), int(im.height * z * 14 / 15)), Image.LANCZOS)
im.save(sys.argv[1])
print(im.size)

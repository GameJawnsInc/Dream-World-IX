"""Cut a wide render into stacked strips to look at: python3 strip.py <name>.npy out.png <rows> [gain]"""
import sys
import numpy as np
from PIL import Image
import colour as K
import layout as L
a = np.load(L.OUT / sys.argv[1]).astype(np.float32)
g = float(sys.argv[4]) if len(sys.argv) > 4 else 1.0
im = K.to_srgb((a[..., :3] * g).clip(0, 1)) + (1 - a[..., 3:4].clip(0, 1)) * np.array([.20, .13, .30])
im = Image.fromarray((im.clip(0, 1) * 255).astype(np.uint8))
im = im.resize((im.width, round(im.height * 14 / 15)), Image.LANCZOS)
n = int(sys.argv[3]); w = im.width // n
s = im.height / 448
top, bot = int(70 * s), int(430 * s)
o = Image.new("RGB", (w, (bot - top) * n))
for k in range(n):
    o.paste(im.crop((k * w, top, (k + 1) * w, bot)), (0, k * (bot - top)))
o.save(sys.argv[2]); print(o.size)

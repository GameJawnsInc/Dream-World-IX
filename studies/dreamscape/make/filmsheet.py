"""filmsheet.py out.png film [film ...]: a film's pictures side by side over a middling ground."""
import sys
import numpy as np
from PIL import Image
import layout as L
rows = []
for n in sys.argv[2:]:
    f = np.load(L.OUT / f"film_{n}.npz")["frames"].astype(np.float32) / 255
    g = np.array([.45, .33, .62])
    ims = [i[..., :3] * i[..., 3:] + g * (1 - i[..., 3:]) for i in f]
    k = 4 if ims[0].shape[1] < 700 else 2
    while len(ims) % k:
        ims.append(ims[-1] * 0)
    rows += [np.concatenate(ims[a:a + k], 1) for a in range(0, len(ims), k)]
w = max(r.shape[1] for r in rows)
a = np.concatenate([np.pad(r, ((0, 4), (0, w - r.shape[1]), (0, 0))) for r in rows])
im = Image.fromarray((a * 255).astype(np.uint8))
if im.width > 1700:
    im = im.resize((1700, im.height * 1700 // im.width), Image.LANCZOS)
im.save(sys.argv[1]); print(im.size)

"""Draw tall_room's test picture: coloured bands every 64 canvas rows, each labelled with its row number,
under the paint template's floor grid and walkmesh outline. A frame of the game then says which rows of the
896-row canvas are on screen. Run paint-template for tall_room first (it writes art/paint_template_*.png).

    py studies/aerie-campaign/checks/make_tall_art.py                  # art/tall_test.png (the tall room)
    py studies/aerie-campaign/checks/make_tall_art.py --art art_low    # art_low/test.png (any room's template)
"""
import json
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

_name = sys.argv[sys.argv.index("--art") + 1] if "--art" in sys.argv else "art"
ART = Path(__file__).resolve().parent / _name
OUT_NAME = "tall_test.png" if _name == "art" else "test.png"
W, H = json.loads((ART / "paint_template.manifest.json").read_text(encoding="utf-8"))["canvas_size"]
S = 4                                   # the kit's layer images are 4x the canvas
img = Image.new("RGBA", (W, H), (0, 0, 0, 255))
d = ImageDraw.Draw(img)
try:
    font = ImageFont.truetype("arialbd.ttf", 30 * S)
except OSError:
    font = ImageFont.load_default()
colours = [(150, 40, 40), (40, 110, 150), (60, 140, 60), (150, 120, 30), (110, 50, 140), (40, 130, 120), (140, 70, 30)]
for i, row in enumerate(range(0, H // S, 64)):
    d.rectangle([0, row * S, W, (row + 64) * S], fill=colours[i % len(colours)] + (255,))
    for x in (8 * S, 250 * S):
        d.text((x, row * S + 14 * S), f"{row}", fill=(255, 255, 255, 255), font=font)
for name in ("paint_template_grid.png", "paint_template_walkmesh.png"):
    over = Image.open(ART / name).convert("RGBA")
    a = over.getchannel("A").point(lambda v: 255 if v > 20 else 0)
    ink = Image.new("RGBA", over.size, (255, 255, 255, 255) if "grid" in name else (255, 230, 0, 255))
    img.paste(ink, (0, 0), a)
img.save(ART / OUT_NAME)
print("wrote", ART / OUT_NAME, img.size)

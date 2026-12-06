#!/usr/bin/env python3
"""Side by side at game size: the finished picture between real Black Mage Village rooms.

    py studies/field-painting/vivi-house/make_sheet.py [--room house|room]

Writes the room's out/compare_game_size.png (each picture averaged down to game pixels, shown doubled) and
out/vivi_house_game_size.png (the picture alone, as a 384 x 448 game shows it). The comparison holds game
art, so it stays in out/, which is not committed.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import paintlib as P
import rooms

ROOM = rooms.from_argv(sys.argv)
ROOMS = ROOM.mood


def main():
    flat = np.asarray(Image.open(ROOM.out / "flat_final.png").convert("RGB"))
    mine, _ = P.to_game_size(flat, 4)
    tiles = [("Vivi's house, inside (this study)" if ROOM.key == "room" else "Vivi's house (this study)", mine)]
    for tok in ROOMS:
        f = P.load_room(tok)
        _plate, lit, _mask, _light = P.room_arrays(f, 0)
        tiles.append((f["folder"].split("_", 2)[2], lit))
    Image.fromarray(mine.clip(0, 255).astype(np.uint8), "RGB").save(ROOM.out / "vivi_house_game_size.png")
    h = 448
    ims = []
    for name, a in tiles:
        im = Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGB")
        if im.height > h:
            top = (im.height - h) // 2
            im = im.crop((0, top, im.width, top + h))
        ims.append((name, im.resize((im.width * 2, im.height * 2), Image.NEAREST)))
    W = sum(im.width for _, im in ims) + 8 * (len(ims) + 1)
    sheet = Image.new("RGB", (W, h * 2 + 44), (24, 24, 24))
    dr = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("arial.ttf", 18)
    except OSError:
        font = ImageFont.load_default()
    x = 8
    for name, im in ims:
        sheet.paste(im, (x, 36))
        dr.text((x + 2, 8), name, fill=(235, 235, 235), font=font)
        x += im.width + 8
    sheet.save(ROOM.out / "compare_game_size.png")
    print("wrote", ROOM.out / "compare_game_size.png", sheet.size)


if __name__ == "__main__":
    main()

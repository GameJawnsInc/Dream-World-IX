#!/usr/bin/env python3
"""The whole campaign on two pictures: every room's blockout, and the map of its doors.

    py studies/village-cave-campaign/blockout/sheet.py

Writes out/sheet_rooms.png (each room at a readable size, labelled, in the order of play: with its people if
artpass/people.py has drawn them, else the overlay) and out/map.png (the rooms as boxes, laid out roughly as the
world is, with every door and the entrance it lands on). The map is drawn from rooms.py, so it shows the topology
the build will ship. Another zone that borrows this file (its blockout/hm.py sheet) gets the first picture only:
the boxes' places are the village's.
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rooms as RM  # noqa: E402

# where each room sits on the map (column, row): north is up, as in the world
MAP_POS = {
    "lair": (1, 0), "depths": (2, 0), "hall": (3, 0),
    "trail": (2, 1), "mouth": (3, 1),
    "road": (2, 2),
    "elder": (0, 3), "inn": (1, 3), "gate": (2, 3),
    "lane": (0, 4), "square": (1.5, 4),
}
KIND_COL = {"exterior": (88, 120, 70), "interior": (150, 104, 74), "cave": (92, 78, 112)}


def sheet():
    tiles = []
    for k in RM.ORDER:
        r = RM.Room(k)
        src = next((r.out / n for n in ("people.png", "overlay.png", "flat_blockout.png") if (r.out / n).is_file()), None)
        if src is None:
            continue
        im = Image.open(src).convert("RGB")
        h = 520
        im = im.resize((int(im.width * h / im.height), h), Image.LANCZOS)
        tiles.append((r, im))
    if not tiles:
        print("no renders yet")
        return
    cols = 4
    pad, cap = 12, 26
    rows_ = [tiles[i:i + cols] for i in range(0, len(tiles), cols)]
    W = max(sum(t[1].width for t in row) + pad * (len(row) + 1) for row in rows_)
    H = len(rows_) * (520 + cap + pad) + pad
    out = Image.new("RGB", (W, H), (22, 22, 26))
    dr = ImageDraw.Draw(out)
    y = pad
    for row in rows_:
        x = pad
        for r, im in row:
            out.paste(im, (x, y + cap))
            dr.text((x, y + 6), f"{r.id} {r.name}  {r.title}  ({r.kind}, {r.camera_preset})", fill=(235, 235, 235))
            x += im.width + pad
        y += 520 + cap + pad
    out.save(RM.OUT / "sheet_rooms.png")
    print("wrote", RM.OUT / "sheet_rooms.png", out.size)


def world_map():
    bw, bh, gx, gy = 250, 110, 120, 90
    W = 4 * bw + 5 * gx
    H = 5 * bh + 6 * gy
    im = Image.new("RGB", (W, H), (24, 26, 30))
    dr = ImageDraw.Draw(im)

    def box(k):
        c, r = MAP_POS[k]
        x0 = gx + c * (bw + gx)
        y0 = gy + r * (bh + gy)
        return x0, y0, x0 + bw, y0 + bh
    drawn = set()
    labels = []
    for k, row in RM.ROOMS.items():
        for ex, (dst, ent) in row["exits"].items():
            pair = tuple(sorted((k, dst)))
            a, b = box(k), box(dst)
            ca = ((a[0] + a[2]) / 2, (a[1] + a[3]) / 2)
            cb = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
            if pair not in drawn:
                dr.line([ca, cb], fill=(200, 170, 110), width=3)
                drawn.add(pair)
            # the label sits just outside the source box, on the line
            t = 0.0
            while t < 1 and a[0] <= ca[0] + (cb[0] - ca[0]) * t <= a[2] and a[1] <= ca[1] + (cb[1] - ca[1]) * t <= a[3]:
                t += 0.01
            t += 0.04
            p = (ca[0] + (cb[0] - ca[0]) * t, ca[1] + (cb[1] - ca[1]) * t)
            if abs(cb[1] - ca[1]) < 1:     # a level door: the two ends' labels go above and below the line
                p = (p[0], p[1] + (-10 if cb[0] < ca[0] else 10))
            labels.append((p, f"{ex} -> e{ent}", cb[0] < ca[0] - 1))
    for k in RM.ORDER:
        r = RM.Room(k)
        x0, y0, x1, y1 = box(k)
        dr.rectangle([x0, y0, x1, y1], fill=KIND_COL[r.kind], outline=(230, 230, 230), width=2)
        dr.text((x0 + 8, y0 + 8), f"{r.id} {r.name}", fill=(255, 255, 255))
        dr.text((x0 + 8, y0 + 28), r.title, fill=(240, 240, 240))
        dr.text((x0 + 8, y0 + 48), f"{r.kind}, camera {r.camera_preset}", fill=(220, 220, 220))
        if k == "square":
            dr.text((x0 + 8, y0 + 70), "NEW GAME starts here", fill=(255, 230, 120))
    for (px, py), text, leftward in labels:
        tw = dr.textlength(text)
        if leftward:                       # a door going left: the text ends at the point, not starts
            px -= tw
        dr.rectangle([px - 2, py - 7, px + tw + 2, py + 7], fill=(24, 26, 30))
        dr.text((px, py - 6), text, fill=(240, 220, 170))
    dr.text((10, 10), "Hollowmere: rooms and doors (north is up; 'exit->eN' = the door and the entrance it lands on)", fill=(230, 230, 230))
    im.save(RM.OUT / "map.png")
    print("wrote", RM.OUT / "map.png")


if __name__ == "__main__":
    RM.OUT.mkdir(parents=True, exist_ok=True)
    if set(RM.ROOMS) <= set(MAP_POS):
        world_map()
    sheet()

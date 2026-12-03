"""Read the Party menu's bench grid from a 1280x720 screenshot: which of its 8 cells hold a portrait, and which one
holds a given portrait (art/<name>.png). The grid publishes no cursor label, so pixels are the readout.

    py bench_cells.py SHOT.png [SHOT.png ...]      # print each shot's occupied cells and the Kestrel match

Calibrated on the s171 runs (studies/playable-characters/REVIEW.md): an empty cell is flat grey, a portrait is not;
the template match is the mean absolute difference against the painted portrait, both scaled to one size.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageStat

HERE = Path(__file__).resolve().parent
# portrait boxes at 1280x720 (left, top, right, bottom), row-major: 4 columns x 2 rows, inset from the cell borders
COLS = (634, 758, 881, 1005)
ROWS = (336, 490)
W, H = 80, 118
OCCUPIED_STD = 18.0          # an empty cell's channel std is a few units; a portrait's is tens
MATCH_MAX = 40.0             # mean |diff| per channel (0-255) for "this cell IS that portrait"


def cells(shot) -> list[Image.Image]:
    img = Image.open(shot).convert("RGB")
    if img.size != (1280, 720):
        img = img.resize((1280, 720))
    return [img.crop((x, y, x + W, y + H)) for y in ROWS for x in COLS]


def occupied(cell: Image.Image) -> bool:
    return max(ImageStat.Stat(cell).stddev) > OCCUPIED_STD


def match(cell: Image.Image, portrait: Image.Image) -> float:
    a = cell.resize((40, 59))
    b = portrait.convert("RGB").resize((40, 59))
    return sum(ImageStat.Stat(ImageChops.difference(a, b)).mean) / 3


def read(shot, name: str = "kestrel") -> dict:
    """{"occupied": [cell indices], "scores": {cell: diff}, "match": cell index or None} for portrait `name`."""
    portrait = Image.open(HERE / "art" / f"{name}.png")
    cs = cells(shot)
    occ = [i for i, c in enumerate(cs) if occupied(c)]
    scores = {i: round(match(cs[i], portrait), 1) for i in occ}
    best = min(scores, key=scores.get) if scores else None
    return {"occupied": occ, "scores": scores, "match": best if best is not None and scores[best] <= MATCH_MAX else None}


if __name__ == "__main__":
    for p in sys.argv[1:]:
        print(p, read(p))

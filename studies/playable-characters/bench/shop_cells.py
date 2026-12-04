"""Read a weapon shop's avatar row from 1280x720 screenshots: which portrait (art/<name>.png) sits in which slot.
The row publishes no cursor label, so pixels are the readout (like bench_cells.py for the Party menu).

    py shop_cells.py NAME SHOT.png [SHOT.png ...]   # print each shot's slot scores for portrait NAME

Calibrated on the first shop run (studies/playable-characters/REVIEW.md): each avatar is the whole 132x190 portrait
drawn at 86x124, at a 116-pixel pitch from (191, 453). Eight boxes span the panel; a box with no avatar is flat panel
grey (channel std about 4 against 27+). Box and template are both cut INSET pixels in from the avatar's edge, so the
match compares the same part of the picture.

The shop DIMS the avatar of anyone who cannot equip the highlighted item, letting the panel show through, so a plain
pixel difference moves with who can equip what (Iviv's own art scored 31.6 against a wrong-portrait floor of 47.2).
The score is therefore the normalised correlation per channel, which a dimming cannot move: on the calibration shots
every portrait scored 0.993 or more against its own avatar, dimmed or not, and 0.30 or less against any other.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageStat

HERE = Path(__file__).resolve().parent
X0, Y0, AW, AH, PITCH, INSET = 191, 453, 86, 124, 116, 4    # an avatar's box at 1280x720, and the cut inside it
SLOTS = tuple((X0 + PITCH * k + INSET, Y0 + INSET, X0 + PITCH * k + AW - INSET, Y0 + AH - INSET) for k in range(8))
OCCUPIED_STD = 18.0
MATCH_MIN = 0.8              # correlation for "this slot IS that portrait"
SIZE = (39, 58)


def slots(shot) -> list[Image.Image]:
    img = Image.open(shot).convert("RGB")
    if img.size != (1280, 720):
        img = img.resize((1280, 720))
    return [img.crop(box) for box in SLOTS]


def occupied(cell: Image.Image) -> bool:
    return max(ImageStat.Stat(cell).stddev) > OCCUPIED_STD


def _zscores(img: Image.Image) -> list[float]:
    data = img.convert("RGB").resize(SIZE).tobytes()
    out: list[float] = []
    for c in range(3):
        ch = data[c::3]
        mean = sum(ch) / len(ch)
        sd = (sum((v - mean) ** 2 for v in ch) / len(ch)) ** 0.5 or 1.0
        out += [(v - mean) / sd for v in ch]
    return out


def match(cell: Image.Image, portrait: Image.Image) -> float:
    """Normalised correlation (-1..1) between a slot and the same inset part of a portrait."""
    w, h = portrait.size
    fx, fy = INSET / AW, INSET / AH
    cut = portrait.convert("RGB").crop((round(w * fx), round(h * fy), round(w * (1 - fx)), round(h * (1 - fy))))
    a, b = _zscores(cell), _zscores(cut)
    return sum(x * y for x, y in zip(a, b)) / len(a)


def read(shot, name: str) -> dict:
    """{"occupied": [slot indices], "scores": {slot: correlation}, "match": slot index or None} for portrait `name`."""
    portrait = Image.open(HERE / "art" / f"{name}.png")
    cs = slots(shot)
    occ = [i for i, c in enumerate(cs) if occupied(c)]
    scores = {i: round(match(cs[i], portrait), 3) for i in occ}
    best = max(scores, key=scores.get) if scores else None
    return {"occupied": occ, "scores": scores, "match": best if best is not None and scores[best] >= MATCH_MIN else None}


def read_any(shots, name: str) -> dict:
    """The best of `read` over several shots of one row (before and after a scroll)."""
    reads = [read(s, name) for s in shots]
    hits = [r for r in reads if r["match"] is not None]
    return max(hits, key=lambda r: r["scores"][r["match"]]) if hits else (reads[0] if reads else {"match": None})


if __name__ == "__main__":
    for p in sys.argv[2:]:
        print(p, read(p, sys.argv[1]))

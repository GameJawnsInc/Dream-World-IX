#!/usr/bin/env python3
"""Contact sheets that let a person CHECK the census's labels by eye (written to the gitignored out/).

    py studies/field-art-pastiche/sheets.py pairs      # same-view pairs, one sheet per kind
    py studies/field-art-pastiche/sheets.py props      # 40 random occluder pieces, cut out, in context
    py studies/field-art-pastiche/sheets.py reuse      # the top different-view field pairs that share tiles
"""
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "ff9mapkit"))
sys.path.insert(0, str(HERE))
OUT = HERE / "out"

from PIL import Image, ImageDraw  # noqa: E402


def _fit(im, box):
    im = im.copy()
    im.thumbnail(box, Image.LANCZOS)
    return im


def _sheet(cells, cols, cell, path, labels=None):
    rows = (len(cells) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell[0], rows * (cell[1] + 12)), (24, 24, 24))
    dr = ImageDraw.Draw(sheet)
    for i, im in enumerate(cells):
        x, y = (i % cols) * cell[0], (i // cols) * (cell[1] + 12)
        if im is not None:
            sheet.paste(_fit(im, (cell[0] - 4, cell[1])), (x + 2, y + 12))
        if labels:
            dr.text((x + 3, y), labels[i][:int(cell[0] / 6)], fill=(230, 230, 230))
    sheet.save(path)
    print("wrote", path)


def _comp(folder):
    p = OUT / "comp" / f"{folder}.png"
    return Image.open(p).convert("RGB") if p.is_file() else None


def pairs():
    rows = json.loads((OUT / "report.json").read_text(encoding="utf-8"))["state_pairs"]["rows"]
    for kind in sorted({r["kind"] for r in rows}):
        ex = [r for r in rows if r["kind"] == kind]
        random.Random(1).shuffle(ex)
        cells, labels = [], []
        for r in ex[:8]:
            for k in ("a", "b"):
                cells.append(_comp(r[k]))
                labels.append(r[k].split("_", 2)[2] + (f" s={r.get('same')} g={r.get('struct')}" if k == "b" else ""))
        _sheet(cells, 4, (300, 300), OUT / f"sheet_pairs_{kind}.png", labels)


def reuse():
    rows = json.loads((OUT / "report.json").read_text(encoding="utf-8"))["tiles"]["top_diff_view"]
    seen, cells, labels = set(), [], []
    for a, b, c, frac, _sv, sz in rows:  # noqa: B007
        za = a.split("_")[2]
        if (za, sz) in seen and len(cells) < 40:
            continue
        seen.add((za, sz))
        for k in (a, b):
            cells.append(_comp(k))
            labels.append(k.split("_", 2)[2] + f" {c}t")
        if len(cells) >= 24:
            break
    _sheet(cells, 4, (300, 300), OUT / "sheet_reuse.png", labels)


def props(n=40):
    import numpy as np
    import censuslib as L
    d = json.loads((OUT / "census.json").read_text(encoding="utf-8"))["fields"]
    allp = [(f, i) for f, rec in sorted(d.items()) for i, p in enumerate(rec["pieces"]) if p["prop"] and p["cam"] == 0]
    rnd = random.Random(7)
    rnd.shuffle(allp)
    cells, labels = [], []
    cache = {}
    for folder, i in allp[:n]:
        if folder not in cache:
            f = L.load_field(folder, pixels=True)
            cache[folder] = (f, L.pieces(f))
        f, ps = cache[folder]
        p = ps[i]
        rgb, _ = L._composite_arrays(f, 0)
        h, w = rgb.shape[:2]
        dim = rgb * 0.35
        cut = np.zeros((h, w, 3), np.float32)
        m = np.zeros((h, w), bool)
        for t in sorted(p["_tiles"], key=lambda t: -t[4]):
            L._blit(f, t, cut, m)
        dim[m] = cut[m]
        b = p["bbox"]
        pad = 40
        box = (max(0, b[0] - pad), max(0, b[1] - pad), min(w, b[2] + pad), min(h, b[3] + pad))
        im = Image.fromarray(dim.clip(0, 255).astype(np.uint8), "RGB").crop(box)
        cells.append(im.resize((im.width * 2, im.height * 2), Image.NEAREST))
        labels.append(folder.split("_", 2)[2][:18] + f" {p['tiles']}t")
    _sheet(cells, 8, (200, 200), OUT / "sheet_props.png", labels)


def walk_overlay(f, img, scale=1):
    """Draw the walkmesh outline (as the camera sees it) on a composite of camera 0."""
    from ff9mapkit.scene import cam as C
    pf = C.canvas_projector(f["cams"][0])
    dr = ImageDraw.Draw(img)
    s = f["samples"]
    if s:
        for a, b, c in s["tris"]:
            pts = [tuple(v * scale for v in pf(*s["verts"][i])) for i in (a, b, c)]
            dr.polygon(pts, outline=(0, 255, 255))
    return img


def targets(n=8):
    """The top target rooms from out/targets.json with their walkmesh drawn, to choose a bench by eye."""
    import censuslib as L
    rows = json.loads((OUT / "targets.json").read_text(encoding="utf-8"))
    cells, labels = [], []
    for cnt, folder, pitch, hpx, _don in rows[:n]:
        f = L.load_field(folder, pixels=True)
        cells.append(walk_overlay(f, L.composite(f)))
        labels.append(f"{folder.split('_', 2)[2]} p{pitch} h{hpx} n{cnt}")
    _sheet(cells, 4, (400, 400), OUT / "sheet_targets.png", labels)


def donors(target, n=48):
    """Object-candidate pieces from the target's donor rooms, cut out, each labelled folder#piece."""
    import numpy as np
    import censuslib as L
    rows = json.loads((OUT / "targets.json").read_text(encoding="utf-8"))
    don = next(r[4] for r in rows if target in r[1])
    d = json.loads((OUT / "census.json").read_text(encoding="utf-8"))["fields"]
    cells, labels = [], []
    for folder, _n, dp, ratio in don:
        f = L.load_field(folder, pixels=True)
        ps = L.pieces(f)
        rgb, _ = L._composite_arrays(f, 0)
        h, w = rgb.shape[:2]
        for i, p in enumerate(ps):
            b = p["bbox"]
            if not (p["prop"] and p["cam"] == 0 and b[0] > 0 and b[1] > 0 and b[2] < w and b[3] < h
                    and p["tiles"] >= 6 and (p["opaque_px"] or 0) / (p["tiles"] * 256.0) < 0.85):
                continue
            dim = rgb * 0.3
            cut = np.zeros((h, w, 3), np.float32)
            m = np.zeros((h, w), bool)
            for t in sorted(p["_tiles"], key=lambda t: -t[4]):
                L._blit(f, t, cut, m)
            dim[m] = cut[m]
            pad = 24
            box = (max(0, b[0] - pad), max(0, b[1] - pad), min(w, b[2] + pad), min(h, b[3] + pad))
            im = Image.fromarray(dim.clip(0, 255).astype(np.uint8), "RGB").crop(box)
            cells.append(im.resize((im.width * 2, im.height * 2), Image.NEAREST))
            labels.append(f"{folder.split('_', 2)[2][:16]}#{i} x{ratio}")
    _sheet(cells[:n], 8, (200, 200), OUT / f"sheet_donors_{target}.png", labels[:n])


if __name__ == "__main__":
    cmd = {"pairs": pairs, "props": props, "reuse": reuse, "targets": targets, "donors": donors}[sys.argv[1]]
    cmd(*sys.argv[2:])

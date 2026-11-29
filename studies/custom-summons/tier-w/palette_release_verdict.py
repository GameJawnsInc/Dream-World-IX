"""TIER W / W6b-3i -- read a cast for WHO DREW THROUGH ONE CLUT, in the probe log and in the frames.

`channel_d_verdict.py` asks at which depth the game's draws read a cell.  This is its sibling for a palette
question: which pages did the game's draws read THROUGH one CLUT cell, and were the pairs a multi-part
`so` record names drawn as the record says.  Two halves, either alone or together:

    py palette_release_verdict.py --log <sfxmeshprobe.log> --ef 424 --clut 48,244 \
        --expect-page 640,256 --expect-bpp 4 --drawn 448,256,8,0,248 --drawn 704,256,8,0,247
    py palette_release_verdict.py --frames <run>/shots --label odin-mark --control <stock run>/shots \
        --control-label odin-stock

THE LOG HALF.  One UVR row per textured mesh per frame carries the primitives' own tpage and CLUT words
(s77).  A polygon row (src P or M) names its page; a sprite row (src S) carries the CLUT but not the page
(the -1 sentinel), so it is counted apart and never attributed.
    HOLDS      every polygon row through the CLUT reads the expected page at the expected depth, no sprite
               row carries the CLUT, and every --drawn pair appears;
    REFUTED    a polygon row reads another page or depth through the CLUT;
    UNDECIDED  the expected read is there but a sprite row carries the CLUT too, or a --drawn pair is
               missing (the record's model was not drawn in this cast -- the log cannot speak for it).

THE FRAME HALF.  Counts the cast mark's hue class (green: `palette_release_prerun.green_mask`) in every
captured frame, in order.  A battle is not a black stage: the bench's cave is partly in this class on every
frame, so the count means nothing alone.  With --control the same class is counted in a STOCK cast's frames
and the stock cast's own greenest frame is the floor: a frame "shows the mark" only above FLOOR_MARGIN
times that.  It says which frames show the mark, that no frame before the first of them does, and writes a
contact sheet from just before the first.  WHICH surface the green sits on is read from that sheet by eye --
this half counts, it does not locate.

Output is counts, frame numbers and page coordinates: no texel, palette or geometry byte is printed.
Exit code: 0 HOLDS (or no expectation), 1 REFUTED, 2 UNDECIDED.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

from channel_d_verdict import DEPTHS, decode_clut, decode_tpage, read_casts   # noqa: E402

HOLDS, REFUTED, UNDECIDED = "HOLDS", "REFUTED", "UNDECIDED"


def pairs(rows: list[dict]) -> tuple[dict, dict]:
    """(polygon pairs, sprite cluts): ``(page, bpp, clut) -> {frames, prims, keys}`` and
    ``clut -> {frames, prims}`` for the rows whose page the log does not carry."""
    poly: dict = defaultdict(lambda: {"frames": set(), "prims": 0, "keys": set()})
    sprt: dict = defaultdict(lambda: {"frames": set(), "prims": 0})
    for r in rows:
        if r["tpage"] < 0:
            s = sprt[decode_clut(r["clut"])]
            s["frames"].add(r["frame"])
            s["prims"] += r["prims"]
            continue
        t = decode_tpage(r["tpage"])
        if t["tp"] not in DEPTHS:
            continue
        bpp = DEPTHS[t["tp"]][0]
        p = poly[((t["tx"] * 64, t["ty"] * 256), bpp, decode_clut(r["clut"]) if bpp != 15 else None)]
        p["frames"].add(r["frame"])
        p["prims"] += r["prims"]
        p["keys"].add(r["key"])
    return poly, sprt


def judge(poly: dict, sprt: dict, clut: tuple, page: tuple, bpp: int, drawn: list[tuple]) -> tuple[str, str]:
    through = {k: v for k, v in poly.items() if k[2] == clut}
    want = {k: v for k, v in through.items() if k[0] == page and k[1] == bpp}
    other = {k: v for k, v in through.items() if k not in want}
    said = f"CLUT {clut} on page {page} at {bpp}bpp"
    if other:
        return REFUTED, "a polygon mesh reads through the CLUT on " + ", ".join(
            f"page {k[0]} at {k[1]}bpp ({len(v['frames'])} frames)" for k, v in sorted(other.items()))
    if not want:
        return REFUTED, f"no polygon mesh reads {said}"
    n = sum(len(v["frames"]) for v in want.values())
    fr = sorted(set().union(*(v["frames"] for v in want.values())))
    missing = [d for d in drawn if (d[0], d[1], d[2]) not in poly]
    if clut in sprt:
        return UNDECIDED, (f"{said} on {n} frame-rows {[fr[0], fr[-1]]}, but {len(sprt[clut]['frames'])} frame(s) of "
                           "sprite rows carry the CLUT too, and a sprite row names no page")
    if missing:
        return UNDECIDED, (f"{said} on {n} frame-rows {[fr[0], fr[-1]]} and nowhere else, but the record's pair(s) "
                           + ", ".join(f"page {d[0]} at {d[1]}bpp through {d[2]}" for d in missing)
                           + " were not drawn in this cast")
    return HOLDS, (f"{said} on {n} frame-rows {[fr[0], fr[-1]]}; no polygon mesh reads through it on any other page "
                   f"or depth, no sprite row carries it, and all {len(drawn)} record pair(s) were drawn as named")


def log_half(a) -> int:
    clut = tuple(int(v) for v in a.clut.split(","))
    page = tuple(int(v) for v in a.expect_page.split(",")) if a.expect_page else None
    drawn = []
    for d in a.drawn or ():
        v = [int(x) for x in d.split(",")]
        drawn.append(((v[0], v[1]), v[2], (v[3], v[4])))
    casts = [c for c in read_casts(Path(a.log), a.ef) if c]
    if not casts:
        print(f"no UVR rows for effect {a.ef} in {a.log}: the cast did not draw, or CapturePrims was off")
        return 1
    worst, report = 0, []
    for i, rows in enumerate(casts):
        poly, sprt = pairs(rows)
        frames = sorted({r["frame"] for r in rows})
        print(f"ef{a.ef:03d} cast {i + 1}/{len(casts)}: {len(rows)} UVR rows over {len(frames)} frames "
              f"[{frames[0]}, {frames[-1]}]; {len(poly)} (page, depth, CLUT) pairs drawn by polygons, "
              f"{len(sprt)} CLUT(s) by sprites")
        for (pg, bpp, cl), v in sorted(poly.items(), key=lambda kv: (kv[0][2] or (-1, -1), kv[0][0], kv[0][1])):
            fs = sorted(v["frames"])
            mark = "  <-- the CLUT under test" if cl == clut else ""
            print(f"  polygons page {pg} @{bpp:>2}bpp through {cl}: {len(fs)} frames [{fs[0]}, {fs[-1]}], "
                  f"{v['prims']} prims, {len(v['keys'])} mesh key(s){mark}")
        for cl, v in sorted(sprt.items()):
            fs = sorted(v["frames"])
            mark = "  <-- the CLUT under test" if cl == clut else ""
            print(f"  sprites  (page not logged) through {cl}: {len(fs)} frames [{fs[0]}, {fs[-1]}], "
                  f"{v['prims']} prims{mark}")
        res = {"uvr_rows": len(rows), "frame_span": [frames[0], frames[-1]],
               "polygons": [{"page": list(k[0]), "bpp": k[1], "clut": list(k[2]) if k[2] else None,
                             "frames": len(v["frames"]), "span": [min(v["frames"]), max(v["frames"])],
                             "prims": v["prims"]} for k, v in sorted(poly.items(), key=str)],
               "sprites": [{"clut": list(k), "frames": len(v["frames"]), "prims": v["prims"]}
                           for k, v in sorted(sprt.items())]}
        if page is not None:
            verdict, why = judge(poly, sprt, clut, page, a.expect_bpp, drawn)
            res["verdict"], res["why"] = verdict, why
            print(f"  {verdict}: {why}")
            if verdict == REFUTED:
                worst = 1
            elif verdict == UNDECIDED and worst == 0:
                worst = 2
        report.append(res)
    if a.json:
        Path(a.json).write_text(json.dumps({"effect": a.ef, "clut": list(clut), "casts": report}, indent=1),
                                encoding="utf-8")
    return worst


# --------------------------------------------------------------------------- the frame half
def _green_counts(shots: Path, label: str) -> list[tuple[str, int, int]]:
    import numpy as np
    from PIL import Image
    from palette_release_prerun import green_mask
    out = []
    for p in sorted(shots.glob(f"{label}-[0-9][0-9][0-9].png")):
        im = np.asarray(Image.open(p).convert("RGB"), np.uint8)
        out.append((p.name, int(green_mask(im).sum()), im.shape[0] * im.shape[1]))
    return out


#: a frame shows the mark above this many times the stock cast's own greenest frame
FLOOR_MARGIN = 1.25


def mark_frames(counts: list[int], control: list[int] | None, pixels: int) -> tuple[int, list[int]]:
    """(floor, indices of the frames that show the mark).  With a control the floor is FLOOR_MARGIN times its
    greenest frame; without one it is 0.05 % of the frame, which only means something on a black stage."""
    floor = int(FLOOR_MARGIN * max(control)) if control else max(50, pixels // 2000)
    return floor, [i for i, g in enumerate(counts) if g > floor]


def frame_half(a) -> int:
    from PIL import Image
    shots = Path(a.frames)
    rows = _green_counts(shots, a.label)
    if not rows:
        print(f"no frames named {a.label}-NNN.png in {shots}")
        return 1
    crow = _green_counts(Path(a.control), a.control_label or a.label) if a.control else []
    ctl = [g for _n, g, _t in crow]
    counts = [g for _n, g, _t in rows]
    floor, green = mark_frames(counts, ctl or None, rows[0][2])
    print(f"{a.label}: {len(rows)} frames, {rows[0][2]} px each")
    print(f"  green px per frame: {counts}")
    if ctl:
        print(f"  control ({a.control_label or a.label}, stock): {len(ctl)} frames, green px per frame "
              f"{min(ctl)}..{max(ctl)} -- the stage's own green; the floor is {FLOOR_MARGIN} x its peak = {floor}")
    else:
        print(f"  NO CONTROL: the floor is 0.05 % of the frame ({floor} px), which a lit stage clears by itself")
    if green:
        peak = max(rows, key=lambda r: r[1])
        before = max(counts[:green[0]]) if green[0] else 0
        print(f"  the mark shows on {len(green)} frame(s), {rows[green[0]][0]} .. {rows[green[-1]][0]}; "
              f"peak {peak[1]} px ({100.0 * peak[1] / peak[2]:.1f}% of the frame, "
              f"{peak[1] / max(1, max(ctl) if ctl else 1):.1f} x the control's peak) on {peak[0]}; "
              f"the {green[0]} frame(s) before the first stay at or under {before} px")
    else:
        print("  NO frame is above the floor: the mark did not reach the screen")
    ctl_total = sum(ctl) if ctl else None
    if green and a.sheet:
        lo = max(0, green[0] - 3)
        picks = list(range(lo, min(len(rows), lo + 12)))
        ims = [Image.open(shots / rows[i][0]).convert("RGB") for i in picks]
        w, h = ims[0].size
        tw, th = w // 2, h // 2
        cols = 4
        sheet = Image.new("RGB", (cols * tw, ((len(ims) + cols - 1) // cols) * th))
        for j, im in enumerate(ims):
            sheet.paste(im.resize((tw, th)), ((j % cols) * tw, (j // cols) * th))
        sheet.save(a.sheet)
        print(f"  sheet of {rows[picks[0]][0]} .. {rows[picks[-1]][0]} -> {a.sheet}")
    if a.json:
        Path(a.json).write_text(json.dumps(
            {"label": a.label, "floor": floor, "frames": [{"name": n, "green": g} for n, g, _t in rows],
             "green_frames": [rows[i][0] for i in green], "control_green_px": ctl_total}, indent=1), encoding="utf-8")
    return 0 if green else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--log")
    ap.add_argument("--ef", type=int)
    ap.add_argument("--clut", help="x,y of the CLUT cell under test, e.g. 48,244")
    ap.add_argument("--expect-page", help="the page origin the offline run says reads through it, e.g. 640,256")
    ap.add_argument("--expect-bpp", type=int, choices=(4, 8))
    ap.add_argument("--drawn", action="append",
                    help="a record pair that must be drawn: pagex,pagey,bpp,clutx,cluty (repeatable)")
    ap.add_argument("--frames", help="a run's shots folder")
    ap.add_argument("--label", help="the cast's frame label (<label>-NNN.png)")
    ap.add_argument("--control", help="a STOCK run's shots folder")
    ap.add_argument("--control-label")
    ap.add_argument("--sheet", help="write a contact sheet here (SCRATCH)")
    ap.add_argument("--json", help="write the full result here")
    a = ap.parse_args(argv)
    if a.log:
        if a.ef is None or not a.clut:
            ap.error("--log needs --ef and --clut")
        if a.expect_page and not a.expect_bpp:
            ap.error("--expect-page needs --expect-bpp")
        return log_half(a)
    if a.frames:
        if not a.label:
            ap.error("--frames needs --label")
        return frame_half(a)
    ap.error("give --log or --frames")
    return 2


if __name__ == "__main__":
    sys.exit(main())

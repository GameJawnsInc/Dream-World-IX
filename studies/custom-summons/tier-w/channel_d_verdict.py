"""TIER W / CHANNEL D -- read a cast's SFX probe log for the depth the GAME's draws read one VRAM cell at.

The draw census (`summons/draw_census.py`) is headless: it says which page, depth and CLUT each of an
effect's draws reads, from the plugin run outside the game.  The s77 probe logs the same three facts from
inside a real cast: one UVR row per textured mesh per frame, carrying the primitives' own tpage word, CLUT
word and u,v range.  This reads those rows and answers, for one effect and one 64x128 VRAM cell:

    at which depth(s) and through which CLUT(s) did the game's draws read this cell, and on how many frames?

    py channel_d_verdict.py --log <sfxmeshprobe.log> --ef 179 --cell 576,384 --expect-bpp 8 --expect-clut 0,245
    py channel_d_verdict.py --log <sfxmeshprobe.log> --ef 226 --cell 576,384 --expect-bpp 4 --expect-clut 0,244

A UVR row is a BOUND -- the min/max of u and v over every primitive of one mesh key on one frame -- so a row
"touches" a cell when that rectangle overlaps it and is "inside" when the rectangle lies wholly within it.
A mesh key is a whole page and CLUT, so a page drawn across several cells is one mesh whose bound is inside
none of them: a touching row says the cell is within what that mesh read, not that a vertex landed in it.
What a log CAN settle is the other direction -- if no mesh at any other depth has a bound reaching the cell,
nothing the game drew read those bytes another way.  That is the rule `judge` applies (HOLDS / REFUTED /
UNDECIDED); whether the bytes reach the SCREEN is the frames' question, not this file's.
SPRT rows carry no tpage of their own (the -1 sentinel) and are counted apart, never attributed.

Exit code with --expect-*: 0 HOLDS on every cast, 1 any REFUTED, 2 UNDECIDED; 0 with no expectation.
Output is counts and frame numbers: no texel, palette or geometry byte of the container is printed.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

CELL_W, CELL_H = 64, 128
#: tp (tpage bits 7-8) -> (bits per texel, texels per VRAM halfword)
DEPTHS = {0: (4, 4), 1: (8, 2), 2: (15, 1)}


def decode_tpage(tpage: int) -> dict:
    """The s76 header's own decode: tx = page X in 64-px units, ty = page Y in 256-px units, tp = depth."""
    return {"tx": tpage & 15, "ty": (tpage >> 4) & 1, "abr": (tpage >> 5) & 3, "tp": (tpage >> 7) & 3}


def decode_clut(clut: int) -> tuple[int, int]:
    """A PSX CLUT word: x in 16-px units in the low six bits, y in the nine above."""
    return (clut & 0x3F) * 16, (clut >> 6) & 0x1FF


def vram_rect(tpage: int, u0: int, u1: int, v0: int, v1: int) -> tuple[int, int, int, int] | None:
    """The VRAM halfword rectangle (x0, y0, x1, y1 inclusive) a u,v range reads on a page, or None for a
    reserved depth."""
    t = decode_tpage(tpage)
    if t["tp"] not in DEPTHS:
        return None
    per = DEPTHS[t["tp"]][1]
    return (t["tx"] * 64 + u0 // per, t["ty"] * 256 + v0, t["tx"] * 64 + u1 // per, t["ty"] * 256 + v1)


def read_casts(log: Path, effect: int) -> list[list[dict]]:
    """The UVR rows of one effect, split into casts: a frame number that goes backwards starts a new one
    (the same rule `headless/raster.py read_probe_log` uses)."""
    casts: list[list[dict]] = []
    cur: list[dict] | None = None
    last = -1
    eff = str(effect)
    with open(log, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if not line.startswith(("UVR,", "MESH,")):
                continue
            p = line.rstrip("\n").split(",")
            if len(p) < 6 or p[1] != eff:
                continue
            frame = int(p[2])
            if cur is None or frame < last:
                cur = []
                casts.append(cur)
            last = frame
            if p[0] != "UVR" or len(p) < 13:
                continue
            cur.append({"frame": frame, "key": p[4].upper(), "src": p[5], "prims": int(p[6]),
                        "u0": int(p[7]), "u1": int(p[8]), "v0": int(p[9]), "v1": int(p[10]),
                        "tpage": int(p[11]), "clut": int(p[12])})
    return casts


def score(rows: list[dict], cell: tuple[int, int]) -> dict:
    cx, cy = cell
    x1, y1 = cx + CELL_W - 1, cy + CELL_H - 1
    groups: dict = defaultdict(lambda: {"touch_frames": set(), "inside_frames": set(), "prims_inside": 0,
                                        "keys": set()})
    sprt = 0
    frames = set()
    for r in rows:
        frames.add(r["frame"])
        if r["tpage"] < 0:
            sprt += 1
            continue
        rect = vram_rect(r["tpage"], r["u0"], r["u1"], r["v0"], r["v1"])
        if rect is None:
            continue
        ax0, ay0, ax1, ay1 = rect
        if ax1 < cx or ax0 > x1 or ay1 < cy or ay0 > y1:
            continue
        bpp = DEPTHS[decode_tpage(r["tpage"])["tp"]][0]
        g = groups[(bpp, decode_clut(r["clut"]) if bpp != 15 else None)]
        g["touch_frames"].add(r["frame"])
        g["keys"].add(r["key"])
        if ax0 >= cx and ax1 <= x1 and ay0 >= cy and ay1 <= y1:
            g["inside_frames"].add(r["frame"])
            g["prims_inside"] += r["prims"]
    out = []
    for (bpp, clut), g in sorted(groups.items(), key=lambda kv: (-len(kv[1]["inside_frames"]), kv[0][0])):
        ins, tch = sorted(g["inside_frames"]), sorted(g["touch_frames"])
        out.append({"bpp": bpp, "clut": list(clut) if clut else None,
                    "inside_frames": len(ins), "inside_span": [ins[0], ins[-1]] if ins else None,
                    "touch_frames": len(tch), "touch_span": [tch[0], tch[-1]] if tch else None,
                    "prims_inside": g["prims_inside"], "mesh_keys": sorted(g["keys"])})
    return {"uvr_rows": len(rows), "frames_with_uvr": len(frames),
            "frame_span": [min(frames), max(frames)] if frames else None, "sprt_rows": sprt, "reads": out}


HOLDS, REFUTED, UNDECIDED = "HOLDS", "REFUTED", "UNDECIDED"


def judge(result: dict, bpp: int, clut: tuple[int, int] | None) -> tuple[str, str]:
    """HOLDS: some mesh's bound reaches the cell at the expected depth (and CLUT), and no mesh's bound reaches
    it at another depth -- so nothing the game drew can have read these bytes any other way.
    REFUTED: no mesh reaches the cell at the expected depth, or a mesh wholly INSIDE the cell reads it at another.
    UNDECIDED: the expected read is there, and a mesh at another depth has a bound that overlaps the cell without
    lying inside it (a bound cannot say whether that mesh read this cell or only its neighbours)."""
    want = [g for g in result["reads"] if g["bpp"] == bpp and (clut is None or g["clut"] == list(clut))]
    other = [g for g in result["reads"] if g["bpp"] != bpp]
    said = f"{bpp}bpp" + (f" through CLUT {clut}" if clut else "")
    if not want:
        return REFUTED, f"no draw's u,v bound reaches the cell at {said}"
    proven_other = [g for g in other if g["inside_frames"]]
    if proven_other:
        return REFUTED, "a draw inside the cell reads it at " + ", ".join(
            f"{g['bpp']}bpp ({g['inside_frames']} frames)" for g in proven_other)
    n = sum(g["touch_frames"] for g in want)
    span = [min(g["touch_span"][0] for g in want), max(g["touch_span"][1] for g in want)]
    if other:
        return UNDECIDED, (f"read at {said} on {n} frame(s) {span}, but a bound at "
                           + ", ".join(f"{g['bpp']}bpp" for g in other) + " also overlaps the cell")
    return HOLDS, f"read at {said} on {n} frame(s) {span}; no draw's bound reaches the cell at any other depth"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--log", required=True)
    ap.add_argument("--ef", type=int, required=True)
    ap.add_argument("--cell", required=True, help="the cell's VRAM origin, e.g. 576,384")
    ap.add_argument("--expect-bpp", type=int, choices=(4, 8, 15))
    ap.add_argument("--expect-clut", help="x,y of the CLUT the census names, e.g. 0,245")
    ap.add_argument("--json", help="write the full result here")
    a = ap.parse_args(argv)
    cell = tuple(int(v) for v in a.cell.split(","))
    clut = tuple(int(v) for v in a.expect_clut.split(",")) if a.expect_clut else None
    casts = read_casts(Path(a.log), a.ef)
    casts = [c for c in casts if c]
    if not casts:
        print(f"no UVR rows for effect {a.ef} in {a.log}: the cast did not draw, or CapturePrims was off")
        return 1
    worst = 0
    report = []
    for i, rows in enumerate(casts):
        res = score(rows, cell)
        print(f"ef{a.ef:03d} cast {i + 1}/{len(casts)}: {res['uvr_rows']} UVR rows over {res['frames_with_uvr']} frames "
              f"{res['frame_span']}, {res['sprt_rows']} SPRT rows not attributed")
        for g in res["reads"]:
            print(f"  cell {cell} read at {g['bpp']:>2}bpp clut {g['clut']}: inside on {g['inside_frames']} frames "
                  f"{g['inside_span']}, touching on {g['touch_frames']} {g['touch_span']}, "
                  f"{g['prims_inside']} prims inside, keys {g['mesh_keys']}")
        if not res["reads"]:
            print(f"  cell {cell}: no textured mesh's u,v bound reaches it")
        if a.expect_bpp:
            verdict, why = judge(res, a.expect_bpp, clut)
            res["expect"] = {"bpp": a.expect_bpp, "clut": list(clut) if clut else None, "verdict": verdict, "why": why}
            print(f"  {verdict}: {why}")
            if verdict == REFUTED or (verdict == UNDECIDED and worst == 0):
                worst = 1 if verdict == REFUTED else 2
        report.append(res)
    if a.json:
        Path(a.json).write_text(json.dumps({"effect": a.ef, "cell": list(cell), "casts": report}, indent=1),
                                encoding="utf-8")
    return worst


if __name__ == "__main__":
    sys.exit(main())

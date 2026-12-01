r"""THE OWNER'S BLIND HANDEDNESS CHECK (viewing plan R3) -- five frames of a cast, each beside its mirror.

    py studies\summon-viewing-export\chirality.py make  [--ef 227] [--frames 180,220,260,300,380]
    py studies\summon-viewing-export\chirality.py reveal --picks X,Y,?,X,Y

``make`` renders the frames of the WRITTEN cast through its own camera in Blender 5.1
(``blender_cast_render.py``), and lays each beside its left-right mirror in a random order, labelled X and Y,
into one sheet PNG. The order is drawn from the OS's randomness and sealed in ``answer.json`` beside the
sheet, which this script does not print. The owner watches the cast in the game (frame f is f/15 s after
the summon's effect starts) and picks, for each pair, the side that matches -- or ``?`` when it cannot
tell. ``reveal`` reads the picks against the seal: every pick on the unmirrored side confirms the view
frame's handedness (five frames: a guess confirms 1 time in 32); a ``?`` makes the check INCONCLUSIVE, never
confirmed; ANY pick on the mirror means STOP -- the frame is one function (``summons/view/frame.py``), fix
it and re-run the R2-R3 gates.

``make`` refuses a frame the written cast does not show the creature on (its flight scale is 0), and one
whose render is too close to its own mirror to tell apart (mean difference under 5/255 per channel;
measured on Bahamut: empty frames 0.3-0.4, drawn frames 12-46).

Everything here is derived from a stock container and stays local: the sheet and the seal are written
under C:\gd\SCRATCH (never the repo).
"""
from __future__ import annotations

import argparse
import json
import secrets
import subprocess
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO / "ff9mapkit"))
import ff9mapkit  # noqa: E402

assert Path(ff9mapkit.__file__).resolve().is_relative_to(_REPO), ff9mapkit.__file__

OUT = Path(r"C:\gd\SCRATCH\summon-transplant\viewing-probe\chirality")
BLENDER = Path(r"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe")
GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY IX")
#: a render closer than this to its own mirror (mean abs difference per channel, of 255) cannot be told apart
MIN_MIRROR_DIFF = 5.0


def make(ef: int, frames, glb=None) -> int:
    from PIL import Image, ImageChops, ImageDraw, ImageOps, ImageStat
    from ff9mapkit.summons.view import cast
    if glb is None:
        cap_path, _cap, _r = cast.capture_effect(ef, game=GAME, out=OUT / ("ef%03d_capture" % ef))
        glb = cast.export_cast(cap_path)["glb"]
    work = OUT / ("ef%03d" % ef)
    renders = work / "renders"
    cp = subprocess.run([str(BLENDER), "-b", "--factory-startup", "--python-exit-code", "1", "--python",
                         str(Path(__file__).with_name("blender_cast_render.py")), "--", str(glb), str(renders),
                         ",".join(str(f) for f in frames), str(_REPO / "ff9mapkit" / "blender")],
                        capture_output=True, text=True, timeout=1800)
    if cp.returncode != 0:
        print("Blender failed:", (cp.stderr or cp.stdout)[-800:])
        return 1
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import gate_creature as GC
    W = GC.Written(glb)
    for f in frames:
        if f not in W.key_of or not W.shown(W.key_of[f]):
            print("refused: the cast does not show the creature on frame %d" % f)
            return 2
        img = Image.open(renders / ("frame_%04d.png" % f)).convert("RGB")
        diff = sum(ImageStat.Stat(ImageChops.difference(img, ImageOps.mirror(img))).mean) / 3
        if diff < MIN_MIRROR_DIFF:
            print("refused: frame %d is too close to its own mirror (%.1f/255) to tell them apart" % (f, diff))
            return 2
    tiles, answer = [], {}
    for f in frames:
        img = Image.open(renders / ("frame_%04d.png" % f)).convert("RGB")
        mirror = ImageOps.mirror(img)
        true_side = "X" if secrets.randbelow(2) == 0 else "Y"
        x, y = (img, mirror) if true_side == "X" else (mirror, img)
        answer[str(f)] = true_side
        w, h = img.size
        tile = Image.new("RGB", (2 * w + 30, h + 50), (24, 24, 28))
        tile.paste(x, (0, 50))
        tile.paste(y, (w + 30, 50))
        d = ImageDraw.Draw(tile)
        d.text((10, 10), "frame %d  (%.1f s into the effect)" % (f, f / 15.0), fill=(230, 230, 230))
        d.text((w // 2, 30), "X", fill=(255, 220, 120))
        d.text((w + 30 + w // 2, 30), "Y", fill=(255, 220, 120))
        tiles.append(tile)
    sheet = Image.new("RGB", (tiles[0].width, sum(t.height for t in tiles) + 20 * (len(tiles) - 1)), (12, 12, 14))
    yy = 0
    for t in tiles:
        sheet.paste(t, (0, yy))
        yy += t.height + 20
    sheet_path = work / ("ef%03d_handedness_sheet.png" % ef)
    sheet.save(sheet_path)
    (work / "answer.json").write_text(json.dumps({"ef": ef, "frames": frames, "unmirrored_side": answer}),
                                      encoding="utf-8")
    print("sheet:", sheet_path)
    print("sealed answer:", work / "answer.json", "(not printed)")
    return 0


def reveal(ef: int, picks) -> int:
    seal = json.loads((OUT / ("ef%03d" % ef) / "answer.json").read_text(encoding="utf-8"))
    frames = seal["frames"]
    picks = [p.strip().upper() for p in picks]
    if len(picks) != len(frames) or any(p not in ("X", "Y", "?") for p in picks):
        print("one pick per frame, each X, Y or ?: %d frames, picks %s" % (len(frames), picks))
        return 2
    verdicts = []
    for f, p in zip(frames, picks):
        v = None if p == "?" else p == seal["unmirrored_side"][str(f)]
        verdicts.append(v)
        print("frame %d: picked %s -> %s" % (f, p, "cannot tell" if v is None else
                                            "the cast (unmirrored)" if v else "THE MIRROR"))
    if any(v is False for v in verdicts):
        print("STOP: a pick matched the mirror -- fix summons/view/frame.py and re-run the R2-R3 gates")
        return 1
    if any(v is None for v in verdicts):
        print("INCONCLUSIVE: not every frame could be told -- the handedness is NOT confirmed")
        return 3
    print("HANDEDNESS CONFIRMED on %d frames: the view frame matches the game" % len(frames))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make")
    m.add_argument("--ef", type=int, default=227)
    m.add_argument("--frames", default="180,220,260,300,380")
    m.add_argument("--glb", default=None, help="an already written cast .glb (default: capture + export)")
    r = sub.add_parser("reveal")
    r.add_argument("--ef", type=int, default=227)
    r.add_argument("--picks", required=True, help="X, Y or ? (cannot tell) per frame, comma separated")
    a = ap.parse_args(argv)
    if a.cmd == "make":
        return make(a.ef, [int(x) for x in a.frames.split(",")], a.glb)
    return reveal(a.ef, [p.strip() for p in a.picks.split(",")])


if __name__ == "__main__":
    sys.exit(main())

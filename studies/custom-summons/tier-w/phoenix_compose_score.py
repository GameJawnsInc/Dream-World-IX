r"""TIER W / tutorial 14's own example -- hold the three Phoenix casts' probe logs to `AUTHOR-PASS.md` 13.1.

    py phoenix_compose_score.py --stock <log> --reskin <log> --composed <log> \
        --headless-stock <frames.csv> --headless-composed <frames.csv>

Three casts of bench row "Stock Phoenix" (ef211), one change each: stock, `phoenix_reskin.toml` alone,
and `phoenix_rescore_composed.toml` (the camera edit composed on that reskin).  The prediction was
written before the first launch.  This reads what the probe logged and says, check by check, whether
it held.  The two `--headless-*` files are `headless/sfx_host.py run --ef 211 ... --frames-csv`, of the
stock container and of the composed build: the focal distance the plugin itself installs, frame by
frame, which is what the eased frames are held to.

What a probe log can say here, and what it cannot:

  PSXCAM rows   the native view matrix and the focal distance H on every frame -- the camera edit is
                one number in that column, so the camera half is scored in full
  UVR rows      which page, depth and palette each textured mesh read on each frame -- so the log says
                WHICH palettes a cast read and when, and nothing about what colours they held.  The
                recolour itself is the frames' question.

Exit 0 only if every check holds.  Output is frame numbers and counts; no byte of the container.
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

import channel_d_verdict as V                                    # noqa: E402

EFFECT = 211
#: the frame the effect's own camera installs on, the focal keyframe's first eased frame, and the frame
#: its ease ends on (shot A, local frame 87, duration 40) -- all as the stock cast of 2026-11-28 logged them
CAMERA_ON, EASE_FIRST, EASE_LAST = 47, 133, 172
BATTLE_H, OPEN_H, STOCK_H, EDIT_H = 300, 512, 384, 288
#: the palettes `phoenix_reskin.toml` changes a byte of, as VRAM CLUT cells
RECOLOURED = ((0, 242), (0, 243), (0, 245), (0, 247), (0, 248), (32, 244), (80, 244), (112, 244),
              (144, 244), (160, 244), (176, 244))
#: how far a read window or the hand-back may sit from the control's, in effect frames
SLACK = 2


def camera(log: Path) -> dict:
    """``{frame: (H, the twelve matrix words)}`` of the effect's PSXCAM rows.  A frame logged more than
    once has to agree with itself."""
    out: dict = {}
    want = "PSXCAM,%d," % EFFECT
    with open(log, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if not line.startswith(want):
                continue
            p = line.rstrip("\n").split(",")
            row = (int(p[17]), tuple(int(x) for x in p[3:15]))
            f = int(p[2])
            if out.setdefault(f, row) != row:
                raise SystemExit("%s: frame %d carries two different PSXCAM rows" % (log.name, f))
    return out


def groups(log: Path) -> dict:
    """``{(source, depth, CLUT cell, page): [first frame, last frame, frames, primitives]}`` over the one
    cast the log holds.  A sprite row carries no page of its own."""
    casts = [c for c in V.read_casts(log, EFFECT) if c]
    if len(casts) != 1:
        raise SystemExit("%s: %d casts of ef%03d, expected one" % (log.name, len(casts), EFFECT))
    acc: dict = defaultdict(lambda: [set(), 0])
    for r in casts[0]:
        if r["tpage"] < 0:
            key = ("sprite", None, V.decode_clut(r["clut"]), None)
        else:
            t = V.decode_tpage(r["tpage"])
            bpp = V.DEPTHS.get(t["tp"], (None,))[0]
            key = ("poly", bpp, V.decode_clut(r["clut"]) if bpp != 15 else None,
                   (t["tx"] * 64, t["ty"] * 256))
        acc[key][0].add(r["frame"])
        acc[key][1] += r["prims"]
    return {k: [min(f), max(f), len(f), n] for k, (f, n) in acc.items()}


def headless(path: Path) -> dict:
    with open(path, newline="") as fh:
        return {int(r["frame"]): int(r["H"]) for r in csv.DictReader(fh)}


def hand_back(cam: dict) -> int:
    """The first frame after the ease on which the battle's own camera is back (H = 300)."""
    late = [f for f in sorted(cam) if f > EASE_LAST and cam[f][0] == BATTLE_H]
    return late[0] if late else max(cam) + 1


def _wrong(cam: dict, want, lo: int, hi: int) -> list:
    """The logged frames in lo..hi whose H is not ``want(frame)``."""
    return [(f, cam[f][0], want(f)) for f in sorted(cam) if lo <= f <= hi and cam[f][0] != want(f)]


def checks(stock: Path, reskin: Path, composed: Path, hs: dict, hc: dict) -> list:
    cs, cr, cc = camera(stock), camera(reskin), camera(composed)
    gs, gr, gc = groups(stock), groups(reskin), groups(composed)
    hb_s, hb_r, hb_c = hand_back(cs), hand_back(cr), hand_back(cc)
    rows = []

    def stock_h(f):
        return OPEN_H if f < EASE_FIRST else hs[f] if f < EASE_LAST else STOCK_H

    def edit_h(f):
        return OPEN_H if f < EASE_FIRST else hc[f] if f < EASE_LAST else EDIT_H

    bad = _wrong(cs, stock_h, CAMERA_ON, hb_s - 1) + _wrong(cs, lambda f: BATTLE_H, min(cs), CAMERA_ON - 1)
    rows.append(("K1", "the stock control's focal distance is the table's: 300, 512, the ease, 384, 300",
                 not bad, "%d frames logged f%d-f%d, hand-back f%d; %d off%s"
                 % (len(cs), min(cs), max(cs), hb_s, len(bad), (" " + str(bad[:4])) if bad else "")))

    both = [f for f in sorted(cs) if f in cr and CAMERA_ON <= f < min(hb_s, hb_r)]
    bad = [(f, cs[f][0], cr[f][0]) for f in both if cs[f][0] != cr[f][0]]
    rows.append(("K2", "THE RESKIN ALONE frames as stock does on every frame",
                 not bad and abs(hb_r - hb_s) <= SLACK and len(both) > 300,
                 "%d frames compared, %d differ; hand-back f%d (control f%d)%s"
                 % (len(both), len(bad), hb_r, hb_s, (" " + str(bad[:4])) if bad else "")))

    bad = _wrong(cc, edit_h, CAMERA_ON, hb_c - 1) + _wrong(cc, lambda f: BATTLE_H, min(cc), CAMERA_ON - 1)
    eased = [f for f in sorted(cc) if EASE_FIRST <= f < EASE_LAST]
    held = [f for f in sorted(cc) if EASE_LAST <= f < hb_c]
    rows.append(("K3", "THE COMPOSITION's focal distance is the predicted one on every frame",
                 not bad and abs(hb_c - hb_s) <= SLACK and len(eased) >= 30 and len(held) > 200,
                 "512 to f%d; %d eased frames equal the headless composed run's; 288 on %d frames "
                 "f%d-f%d; hand-back f%d (control f%d); %d off%s"
                 % (EASE_FIRST - 1, len(eased), len(held), EASE_LAST, hb_c - 1, hb_c, hb_s, len(bad),
                    (" " + str(bad[:4])) if bad else "")))

    lower = [f for f in sorted(cc) if f in cs and EASE_FIRST <= f < min(hb_s, hb_c)]
    not_lower = [f for f in lower if not cc[f][0] < cs[f][0]]
    early = [f for f in sorted(cc) if f in cs and f < EASE_FIRST and cc[f][0] != cs[f][0]]
    rows.append(("K4", "the composition is wider than stock from f133 to the hand-back, and nowhere else",
                 not not_lower and not early and len(lower) > 250,
                 "lower than the control's on %d of %d frames f%d-f%d; %d frame(s) before f%d differ"
                 % (len(lower) - len(not_lower), len(lower), EASE_FIRST, min(hb_s, hb_c) - 1, len(early),
                    EASE_FIRST)))

    # K5 AS PREDICTED asked for the view matrix equal on every frame (95% in this file's first
    # version), and MISSED: 314 of 343.  The control pair says the prediction was wrong, not the
    # edit: stock against the reskin alone -- the SAME camera bytes -- differs on 33 of 343 too
    # (translation on 33, rotation on 10 of them).  The matrix is not constant from one launch to the
    # next.  So the composition is held to that band: it may differ from the control on no more
    # frames than the control pair does, half as many again, in rotation and in translation.
    def pose_diff(a, b, hb):
        fr = [f for f in sorted(a) if f in b and CAMERA_ON <= f < hb]
        return (fr, [f for f in fr if a[f][1][:9] != b[f][1][:9]],
                [f for f in fr if a[f][1][9:] != b[f][1][9:]])

    pose, rot, shift = pose_diff(cc, cs, min(hb_s, hb_c))
    _fr, rot0, shift0 = pose_diff(cr, cs, min(hb_s, hb_r))
    rows.append(("K5", "the camera edit moved no pose: the view matrix differs from the control's no "
                       "oftener than two casts of one camera do",
                 len(rot) * 2 <= max(len(rot0), 2) * 3 and len(shift) * 2 <= max(len(shift0), 2) * 3
                 and len(pose) > 300,
                 "%d frames: rotation differs on %d, translation on %d (the control pair, stock against "
                 "the reskin alone: rotation %d, translation %d)"
                 % (len(pose), len(rot), len(shift), len(rot0), len(shift0))))

    rows.append(("K6", "all three casts read the same (depth, palette, page) groups and sprite palettes",
                 set(gs) == set(gr) == set(gc),
                 "control %d, reskin alone %d, composition %d; only in one: %s"
                 % (len(gs), len(gr), len(gc),
                    sorted(map(str, (set(gs) ^ set(gr)) | (set(gs) ^ set(gc)))) or "none")))

    read = sorted(k for k in gs if k[2] in RECOLOURED)
    unread = sorted(set(RECOLOURED) - {k[2] for k in gs})
    off = [(k, gs[k][:2], gr[k][:2]) for k in read if k in gr
           and (abs(gs[k][0] - gr[k][0]) > SLACK or abs(gs[k][1] - gr[k][1]) > SLACK)]
    rows.append(("K7", "each recoloured palette is read where the control reads it (the reskin alone)",
                 not off and all(k in gr for k in read),
                 "%d recoloured palettes read in %d groups, %d outside %d frames of the control's "
                 "window; never read: %s%s" % (len({k[2] for k in read}), len(read), len(off), SLACK,
                                             unread or "none", (" " + str(off[:3])) if off else "")))
    return rows, (gs, gr, gc), (cs, cr, cc)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    for name in ("stock", "reskin", "composed", "headless-stock", "headless-composed"):
        ap.add_argument("--" + name, required=True)
    ap.add_argument("--table", action="store_true", help="also print every group's window in each cast")
    a = ap.parse_args(argv)
    rows, (gs, gr, gc), _cams = checks(Path(a.stock), Path(a.reskin), Path(a.composed),
                                       headless(Path(a.headless_stock)),
                                       headless(Path(a.headless_composed)))
    for gid, title, ok, detail in rows:
        print("%s  %s %s" % ("HOLDS " if ok else "MISSES", gid, title))
        print("        %s" % detail)
    if a.table:
        print("\n  group (source, depth, palette, page)             control        reskin alone   composition")
        for k in sorted(set(gs) | set(gr) | set(gc), key=lambda k: (k[0], str(k[2]), str(k[3]))):
            def w(g):
                return "f%d-f%d (%d)" % tuple(g[k][:3]) if k in g else "--"
            mark = " *" if k[2] in RECOLOURED else "  "
            print("  %s%-44s %-14s %-14s %s" % (mark, "%s %s %s %s" % k, w(gs), w(gr), w(gc)))
        print("  * a palette the reskin changes")
    print("=" * 72)
    print("%d/%d checks hold" % (sum(1 for r in rows if r[2]), len(rows)))
    return 0 if all(r[2] for r in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())

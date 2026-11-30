r"""TIER W / the kit retime -- hold two casts' probe logs to the engine's own prediction.

    py retime_kit_cast_score.py --stock <log> --edit <log> --ticks N \
        --headless-stock <frames.csv> --headless-edit <frames.csv>

Two casts of bench row "Stock Bahamut" (ef227): stock, and one retime of the entrance phase deployed
with `ff9mapkit summon-retime deploy`.  The prediction is the headless effect host's: the two
`--headless-*` files are the per-frame tables `retime_kit_headless.py` writes for the stock container
and for the retimed build (`stock.pinned.frames.csv`, `retimed.pinned.frames.csv`).  They were made
before the first launch.

What a probe log can say here: its PSXCAM rows carry the projection distance H on every frame of the
effect, by the effect's own frame number.  A retime moves WHEN each camera install lands, so the
camera half of a retime is scored in full.  Whether the creature's entrance LOOKS right at the new
length is the frames' question and the owner's.

    K1  the stock cast's H is the headless stock run's on every logged frame (the instrument, held
        to a cast before it judges one)
    K2  the retimed cast's H is the headless RETIMED run's on every logged frame
    K3  every H change after the cut lands N frames later than in the stock cast, and none before it
        moved
    K4  the retimed cast really is a different cast: its log disagrees with the STOCK prediction
        (a scorer that passed both could not have failed)

Exit 0 only if every check holds.  Output is frame numbers and counts; no byte of the container.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

EFFECT = 227
#: the battle camera's own projection distance; a frame logged with it is before the effect's first
#: install or after its hand-back, where the host (which has no battle camera) reads something else
BATTLE_H = 300


def camera(log: Path) -> dict:
    """``{frame: H}`` of the effect's PSXCAM rows.  A frame logged twice has to agree with itself."""
    out: dict = {}
    want = "PSXCAM,%d," % EFFECT
    with open(log, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if not line.startswith(want):
                continue
            p = line.rstrip("\n").split(",")
            f, h = int(p[2]), int(p[17])
            if out.setdefault(f, h) != h:
                raise SystemExit("%s: frame %d carries two different PSXCAM rows" % (log.name, f))
    return out


def headless(path: Path) -> dict:
    with open(path, encoding="utf-8", newline="") as fh:
        return {int(r["frame"]): int(r["H"]) for r in csv.DictReader(fh)}


def effect_frames(cam: dict, pred: dict) -> list:
    """The logged frames the effect's own camera owns: from its first install to its hand-back."""
    own = sorted(f for f in cam if f in pred and cam[f] != BATTLE_H)
    return own


def changes(cam: dict, frames: list) -> list:
    return [(f, cam[f]) for prev, f in zip(frames, frames[1:]) if cam[f] != cam[prev]]


def score(stock: Path, edit: Path, hs: dict, he: dict, n: int) -> list:
    cs, ce = camera(stock), camera(edit)
    rows = []
    fs = effect_frames(cs, hs)
    bad = [f for f in fs if cs[f] != hs[f]]
    rows.append(("K1", "the stock cast's H is the headless stock run's on every logged frame",
                 bool(fs) and not bad,
                 "%d frames f%s-f%s, %d differ%s" % (len(fs), fs[0] if fs else "-", fs[-1] if fs else "-",
                                                   len(bad), (" (first f%d)" % bad[0]) if bad else "")))
    fe = effect_frames(ce, he)
    bad = [f for f in fe if ce[f] != he[f]]
    rows.append(("K2", "the retimed cast's H is the headless RETIMED run's on every logged frame",
                 bool(fe) and not bad,
                 "%d frames f%s-f%s, %d differ%s" % (len(fe), fe[0] if fe else "-", fe[-1] if fe else "-",
                                                   len(bad), (" (first f%d)" % bad[0]) if bad else "")))
    chs, che = changes(cs, fs), changes(ce, fe)
    first_moved = next((i for i, (a, b) in enumerate(zip(chs, che)) if a != b), None)
    want = [(f + n if first_moved is not None and i >= first_moved else f, h)
            for i, (f, h) in enumerate(chs)]
    rows.append(("K3", "every H change after the cut lands N frames later, none before moved",
                 che == want and first_moved is not None,
                 "stock %s -> retimed %s (N = %+d; %s of %d moved)"
                 % (chs, che, n, (len(chs) - first_moved) if first_moved is not None else 0, len(chs))))
    wrong = [f for f in fe if f in hs and ce[f] != hs[f]]
    rows.append(("K4", "the retimed cast disagrees with the STOCK prediction (the scorer can fail)",
                 bool(wrong), "%d of %d logged frames differ from the stock run" % (len(wrong), len(fe))))
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--stock", required=True, type=Path)
    ap.add_argument("--edit", required=True, type=Path)
    ap.add_argument("--headless-stock", required=True, type=Path)
    ap.add_argument("--headless-edit", required=True, type=Path)
    ap.add_argument("--ticks", required=True, type=int)
    a = ap.parse_args(argv)
    rows = score(a.stock, a.edit, headless(a.headless_stock), headless(a.headless_edit), a.ticks)
    for key, title, ok, detail in rows:
        print("[%s] %s %s\n       %s" % ("PASS" if ok else "FAIL", key, title, detail))
    passed = sum(1 for r in rows if r[2])
    print("\n%d of %d checks hold" % (passed, len(rows)))
    return 0 if passed == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())

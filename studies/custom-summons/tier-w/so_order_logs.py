r"""THE ORDER CLAUSE, HELD TO THE GAME -- what the archived in-game probe logs say about part byte and entry.

    py so_order_logs.py                    # every archived log that holds a cast of a multi-part container
    py so_order_logs.py --log <one log>

``so_order.py`` asks the plugin, headless.  This asks the GAME's own draws, from logs that already exist:
the s77 probe's UVR rows, one per textured mesh key per frame, each with the key's tpage and CLUT, how many
primitives fed it, and the min and max of their u and v bytes.  No cast is made here and no plugin runs.

WHAT A ROW CAN SAY.  A multi-part record names P pairs.  A row whose (tpage, CLUT) is entry k's pair is a
draw made WITH entry k.  The order clause says which of the model's faces made it: under a reading
"part p draws with entry pi(p)" they are the faces whose part byte is ``pi^-1(k)``, with their stored UV
corners moved by a second pair.  The model's faces are in the container, so each reading predicts what
the row's bound can be:

* THE BOX TEST.  Take the pair off the row's bound.  The faces of the predicted part that lie wholly inside
  that box must reach all four of its edges -- a bound is a min and a max of drawn corners, so whichever
  faces drew it lie inside it and touch every side.  A reading whose part has no such faces did not draw
  the row.
* THE COUNT.  The row's primitive count cannot exceed the faces inside the box (reported, not scored: a
  model can be drawn more than once a frame).

Scored two ways.  PER ROW: do the faces of the part with the row's own entry index fit it, and do the
faces of ANY OTHER part fit it (with either candidate second pair).  PER READING: identity against every
other permutation of the entries, with the second pair taken from the entry (the two arrays indexed
alike) or from the part (indexed apart).  A permutation that leaves an entry in place fits that entry's
rows as identity does, so the per-row count is the sharper one.

AND THE FRAME CHECK, beside it.  The headless run labels every primitive with the entry it was drawn with
(``so_order.py``'s sentinels).  Where a log's row and the headless run's primitives of that entry on that
frame have the same count and the same bound, the game drew what the plugin emitted headless.  The
headless stage has no battle camera and stands its actors at the origin, so a clipped frame can differ;
the box test does not depend on it.

ONLY ISOLATED PAIRS ARE SCORED.  A row is a key's bound, and a key is a pair: if anything else in the
container draws with entry k's pair, the row pools both and is no witness.  A pair is isolated when every
primitive the headless stock run emits with it is that entry's (the sentinel run says so).

Reads `C:\gd\SCRATCH\summon-format` only: the corpus, the archived logs and ``so_order.py run``'s output.
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

import so_order as SO                                            # noqa: E402
import channel_d_verdict as CV                                   # noqa: E402

LOGS = SO.CORPUS / "repaint-w6b" / "capture-logs"
OUT = SO.OUT / "logs.json"


def effects_with_uvr(log: Path) -> Counter:
    n: Counter = Counter()
    with open(log, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if line.startswith("UVR,"):
                n[int(line.split(",", 2)[1])] += 1
    return n


def _box_fit(faces: Sequence[SO.Face], box: Tuple[int, int, int, int]) -> Tuple[bool, int]:
    """Do the faces lying wholly inside ``box`` (u0, u1, v0, v1) reach all four of its edges?"""
    u0, u1, v0, v1 = box
    if u0 > u1 or v0 > v1:
        return False, 0
    lo_u = lo_v = 1 << 30
    hi_u = hi_v = -1
    n = 0
    for f in faces:
        us, vs = f.uv[0::2], f.uv[1::2]
        if min(us) >= u0 and max(us) <= u1 and min(vs) >= v0 and max(vs) <= v1:
            n += 1
            lo_u, hi_u = min(lo_u, min(us)), max(hi_u, max(us))
            lo_v, hi_v = min(lo_v, min(vs)), max(hi_v, max(vs))
    return (n > 0 and (lo_u, hi_u, lo_v, hi_v) == box), n


def box_twins(faces: Dict[int, list]) -> List[Tuple[int, int]]:
    """Pairs of parts whose faces fill the SAME stored u,v rectangle.  The box test cannot tell such
    parts apart: whatever row one part's faces fit, the other's fit too, under the same second pair.
    It is a blind spot of the test, not a reading -- identity fits those rows as well."""
    box = {}
    for p, fs in faces.items():
        us = [u for f in fs for u in f.uv[0::2]]
        vs = [v for f in fs for v in f.uv[1::2]]
        if us:
            box[p] = (min(us), max(us), min(vs), max(vs))
    return [(p, q) for p in sorted(box) for q in sorted(box) if p < q and box[p] == box[q]]


def readings(P: int) -> List[Tuple[Tuple[int, ...], str]]:
    """Every reading scored: ``(pi, which second pair)``.  ``pi[p]`` is the entry part ``p`` draws with."""
    out = []
    for pi in itertools.permutations(range(P)):
        out.append((pi, "entry"))
        if pi != tuple(range(P)):
            out.append((pi, "part"))                            # the same thing as "entry" under identity
    return out


def headless_frames(ef: int, roll: int = 0) -> Tuple[dict, dict, dict]:
    """From ``so_order.py run``: per (record, entry) the stock-part-byte primitives by frame and tpage,
    the stock stream's pair counts, and the sentinel map."""
    import numpy as np
    d = SO.out_dir(roll) / ("ef%03d" % ef)
    stock = json.loads((d / "stock.json").read_text(encoding="utf-8"))
    arr = np.load(str(d / "sent.npy"))
    blob = SO.corpus()[ef].read_bytes()
    recs = SO.records(blob, ef)
    _b, sent, back = SO.edit(blob, recs)
    by: Dict[Tuple[int, int], dict] = defaultdict(dict)
    for w, (i, k) in sent.items():
        sub = arr[arr[:, 3] == w]
        if not sub.shape[0]:
            continue
        tri = np.isin(sub[:, 1], [0x24, 0x34])
        for f in np.unique(sub[:, 0]).tolist():
            for tp in np.unique(sub[sub[:, 0] == f][:, 2]).tolist():
                m = (sub[:, 0] == f) & (sub[:, 2] == tp)
                s, t = sub[m], tri[m]
                us = np.concatenate([s[:, 4], s[:, 6], s[:, 8], s[~t, 10]])
                vs = np.concatenate([s[:, 5], s[:, 7], s[:, 9], s[~t, 11]])
                by[(i, k)][(f, tp & SO.TPAGE_MASK)] = by[(i, k)].get((f, tp & SO.TPAGE_MASK), [])
                by[(i, k)][(f, tp & SO.TPAGE_MASK)].append(
                    (int(s.shape[0]), int(us.min()), int(us.max()), int(vs.min()), int(vs.max())))
    # the same key can be drawn under two ABR variants of one tpage: pool them, as the masked join does
    pooled: Dict[Tuple[int, int], dict] = {}
    for key, frames in by.items():
        pooled[key] = {fk: (sum(x[0] for x in v), min(x[1] for x in v), max(x[2] for x in v),
                            min(x[3] for x in v), max(x[4] for x in v)) for fk, v in frames.items()}
    own = {(i, k): int((arr[:, 3] == w).sum()) for w, (i, k) in sent.items()}
    return pooled, stock["pairs"], own


def check(log: Path, ef: int, roll: int = 0) -> List[dict]:
    blob = SO.corpus()[ef].read_bytes()
    recs = SO.records(blob, ef)
    head, stock_pairs, own = headless_frames(ef, roll)
    casts = CV.read_casts(log, ef)
    out = []
    for i, r in enumerate(recs):
        faces = defaultdict(list)
        for f in r.faces:
            faces[f.part].append(f)
        for ci, cast in enumerate(casts):
            if not cast:
                continue
            ent = []
            for k, (tp, cw) in enumerate(r.parts):
                pair = (tp & SO.TPAGE_MASK, cw)
                in_stock = stock_pairs.get("%d,%d" % pair, 0)
                isolated = in_stock > 0 and in_stock == own.get((i, k), 0)
                rows = sorted({(x["frame"], x["key"], x["prims"], x["u0"], x["u1"], x["v0"], x["v1"])
                               for x in cast if x["src"] == "P"
                               and (x["tpage"] & SO.TPAGE_MASK, x["clut"]) == pair})
                ent.append({"entry": k, "pair": "%#x,%#x" % pair, "isolated": isolated, "rows": rows,
                            "headless_prims": own.get((i, k), 0), "stock_prims_with_pair": in_stock})
            scored = [e for e in ent if e["isolated"] and e["rows"]]
            if not scored:
                out.append({"log": log.name, "ef": ef, "cast": ci, "record": "%#x" % r.at, "P": r.P, "rows": 0,
                            "entries": [{k: v for k, v in e.items() if k != "rows"} | {"rows": len(e["rows"])}
                                        for e in ent]})
                continue
            score: Counter = Counter()
            n_rows = 0
            count_ok = 0
            other_part = 0
            exact = Counter()
            for e in scored:
                k = e["entry"]
                per_frame = defaultdict(list)
                for row in e["rows"]:
                    per_frame[row[0]].append(row)
                for row in e["rows"]:
                    n_rows += 1
                    # PER ROW: can any OTHER part's faces have drawn it, under either second pair?
                    foreign = False
                    for p2 in range(r.P):
                        if p2 == k:
                            continue
                        for a, b in {r.second[k], r.second[p2]}:
                            box = ((row[3] - a) & 0xFF, (row[4] - a) & 0xFF, (row[5] - b) & 0xFF, (row[6] - b) & 0xFF)
                            foreign = foreign or _box_fit(faces.get(p2, ()), box)[0]
                    other_part += int(foreign)
                    for pi, mode in readings(r.P):
                        p = pi.index(k)                         # the part this reading says drew entry k
                        a, b = r.second[k] if mode == "entry" else r.second[p]
                        box = ((row[3] - a) & 0xFF, (row[4] - a) & 0xFF, (row[5] - b) & 0xFF, (row[6] - b) & 0xFF)
                        ok, inside = _box_fit(faces.get(p, ()), box)
                        if ok:
                            score[(pi, mode)] += 1
                            if pi == tuple(range(r.P)):
                                count_ok += int(row[2] <= inside)
                # the frame check: the log's rows of this pair on a frame, pooled, against headless
                hf = head.get((i, k), {})
                for f, rows_f in per_frame.items():
                    g = (sum(x[2] for x in rows_f), min(x[3] for x in rows_f), max(x[4] for x in rows_f),
                         min(x[5] for x in rows_f), max(x[6] for x in rows_f))
                    h = hf.get((f, r.parts[k][0] & SO.TPAGE_MASK))
                    exact["frames"] += 1
                    exact["bound_equal"] += int(h is not None and h[1:] == g[1:])
                    exact["bound_and_count_equal"] += int(h is not None and h == g)
                    exact["absent_headless"] += int(h is None)
            ident = (tuple(range(r.P)), "entry")
            others = {k: v for k, v in score.items() if k != ident}
            best = max(others.items(), key=lambda kv: kv[1]) if others else (None, 0)
            out.append({
                "log": log.name, "ef": ef, "cast": ci, "record": "%#x" % r.at, "P": r.P, "rows": n_rows,
                "entries": [{k: v for k, v in e.items() if k != "rows"} | {"rows": len(e["rows"])} for e in ent],
                "identity": score[ident], "identity_count_consistent": count_ok,
                "other_part": other_part, "box_twins": [list(t) for t in box_twins(faces)],
                "reversed": score[(tuple(reversed(range(r.P))), "entry")],
                "best_other": best[1],
                "best_other_reading": ("%s, second pair by %s" % (list(best[0][0]), best[0][1])) if best[0] else None,
                "frames": dict(exact)})
    return out


def run(logs: Optional[Sequence[Path]] = None, roll: int = 0) -> dict:
    have = {int(p.parent.name[2:5]) for p in SO.out_dir(roll).glob("ef[0-9][0-9][0-9]/sent.npy")}
    multi = set(SO.all_records())
    rows = []
    seen = []
    for log in (logs or sorted(LOGS.glob("*.log"))):
        effs = effects_with_uvr(log)
        hit = sorted(set(effs) & multi)
        seen.append({"log": log.name, "uvr_effects": sorted(effs), "multi_part": hit})
        for ef in hit:
            if ef not in have:
                raise SystemExit("no headless run for ef%03d: run `py so_order.py run` first" % ef)
            rows += check(log, ef, roll)
    scored = [r for r in rows if r["rows"]]
    tot = {
        "logs": len(seen), "logs_with_a_multi_part_cast": sum(1 for s in seen if s["multi_part"]),
        "containers": sorted({r["ef"] for r in scored}),
        "records": len({(r["ef"], r["record"]) for r in scored}),
        "casts": len({(r["log"], r["ef"], r["cast"]) for r in scored}),
        "rows": sum(r["rows"] for r in scored),
        "identity": sum(r["identity"] for r in scored),
        "other_part": sum(r["other_part"] for r in scored),
        # ...of those, the rows in a record with no twin parts: a real other-part fit, were there one
        "other_part_outside_twins": sum(r["other_part"] for r in scored if not r["box_twins"]),
        "box_twin_records": sorted({"ef%03d %s" % (r["ef"], r["record"]) for r in scored if r["box_twins"]}),
        "reversed": sum(r["reversed"] for r in scored),
        "best_other": sum(r["best_other"] for r in scored),
        "frames": sum(r["frames"].get("frames", 0) for r in scored),
        "frames_bound_equal": sum(r["frames"].get("bound_equal", 0) for r in scored),
        "frames_bound_and_count_equal": sum(r["frames"].get("bound_and_count_equal", 0) for r in scored),
        "unscored": [{"log": r["log"], "ef": r["ef"], "cast": r["cast"], "record": r["record"],
                      "why": "; ".join("entry %d: %s" % (e["entry"], "pooled pair" if not e["isolated"] else "no row")
                                       for e in r["entries"])} for r in rows if not r["rows"]],
    }
    rep = {"totals": tot, "logs": seen, "rows": rows}
    if logs is None:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(rep, indent=1), encoding="utf-8")
    return rep


def _print(rep: dict) -> None:
    for r in rep["rows"]:
        if not r["rows"]:
            continue
        fr = r["frames"]
        print("%-52s ef%03d cast %d  %s P=%d  %4d rows: own part fits %4d, another part fits %4d | readings: "
              "reversed %4d, best other %4d (%s) | frames %d, bound = headless on %d, bound and count on %d"
              % (r["log"][:52], r["ef"], r["cast"], r["record"], r["P"], r["rows"], r["identity"], r["other_part"],
                 r["reversed"], r["best_other"], r["best_other_reading"], fr.get("frames", 0),
                 fr.get("bound_equal", 0), fr.get("bound_and_count_equal", 0)))
    t = rep["totals"]
    for u in t["unscored"]:
        print("  not scored: %s ef%03d cast %d %s (%s)" % (u["log"][:52], u["ef"], u["cast"], u["record"], u["why"]))
    print("%d logs, %d hold a cast of a multi-part container; scored: containers %s, %d records, %d casts"
          % (t["logs"], t["logs_with_a_multi_part_cast"], t["containers"], t["records"], t["casts"]))
    print("  THE BOX TEST: %d rows; the faces of the entry's own part fit %d, the faces of any other part fit %d; "
          "as readings: reversed %d, the best other reading per record %d"
          % (t["rows"], t["identity"], t["other_part"], t["reversed"], t["best_other"]))
    if t["box_twin_records"]:
        print("    ...of the other-part fits, %d are outside a record whose parts fill the same u,v rectangle (%s): "
              "there the box cannot tell the parts apart" % (t["other_part_outside_twins"],
                                                             ", ".join(t["box_twin_records"])))
    print("  THE FRAME CHECK: %d key-frames; the bound equals the headless run's on %d, bound and count on %d"
          % (t["frames"], t["frames_bound_equal"], t["frames_bound_and_count_equal"]))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--log", default=None)
    ap.add_argument("--roll", type=int, default=0)
    a = ap.parse_args(argv)
    rep = run([Path(a.log)] if a.log else None, roll=a.roll)
    _print(rep)
    return 0


if __name__ == "__main__":
    sys.exit(main())

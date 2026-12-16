"""Rung C42: where can a NEW beach go on the stock map -- ``world.beachscan`` run over every disc-1 block.

    py studies/overworld-editor/c42/beach_census.py [--jobs 8] [--blocks 9,17;10,18] [--out DIR]
    py studies/overworld-editor/c42/beach_census.py --summarize DIR

THE BUILDERS ARE THE ORACLE: the census is the kit's own scan (``ff9mapkit.world.beachscan.scan_block``, the scan the
World tab's Add a beach card reads), every try kept. Each span is spelled as the exact ``world-transplant --in-place``
command (``--virgin-mint ...:landable`` alone = shape A, or on a ``--bank-lower`` along its chord = shape B), built by
the CLI's builder and judged by the CLI's ``morph_in_place`` dry run on stock with ``graft=True``.

A passing site is classed by what the engine must do for it:

- ``direct``: every emitted part is already on the block (any engine with patch s34);
- ``graft``: it emits a part the block's prefab lacks (Beach1/Sea1/Sea2 on a cliff coast): the ``Graft.txt``
  sidecar makes the engine host it (patch s178).

FIRST RUN (before the kit scan, without ``:landable`` or grafting; it classed the missing-part passes ``divert`` /
``blocked`` and judged them by a hand copy of the frame rule): 44 clean distinct sites over 215 coastal blocks.

Writes ``<out>/candidates.jsonl`` (every try) and ``<out>/summary.json``.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
KIT = ROOT / "ff9mapkit"
sys.path.insert(0, str(KIT))
import ff9mapkit  # noqa: E402
assert Path(ff9mapkit.__file__).resolve().is_relative_to(KIT.resolve()), ff9mapkit.__file__


def census_block(block):
    from ff9mapkit.world import beachscan as BS
    t0 = time.time()
    try:
        rows = BS.scan_block(*block, ok_only=False)
    except Exception as e:  # noqa: BLE001
        return [{"block": list(block), "error": " ".join(str(e).split())[:240]}]
    for r in rows:
        if r.get("ok"):
            r["class"] = "graft" if r.get("grafted") else "direct"
    return rows + [{"block": list(block), "done": True, "secs": round(time.time() - t0, 1)}]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 4) - 2))
    ap.add_argument("--blocks", default=None, help="'x,y;x,y' (default: every disc-1 block)")
    ap.add_argument("--out", default=str(HERE / "census"))
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    from ff9mapkit.world.extract import list_blocks
    if a.blocks:
        blocks = [tuple(int(v) for v in s.split(",")) for s in a.blocks.split(";")]
    else:
        blocks = sorted({(b[0], b[1]) for b in list_blocks(disc=1)})
    print(f"{len(blocks)} blocks; jobs {a.jobs}", flush=True)
    t0 = time.time()
    done = 0
    with (out / "candidates.jsonl").open("w", encoding="utf-8") as fh:
        if a.jobs > 1:
            import multiprocessing as mp
            with mp.get_context("spawn").Pool(a.jobs) as pool:
                for rows in pool.imap_unordered(census_block, blocks):
                    for r in rows:
                        fh.write(json.dumps(r) + "\n")
                    fh.flush()
                    done += 1
                    if done % 20 == 0:
                        print(f"  {done}/{len(blocks)} blocks, {time.time() - t0:.0f}s", flush=True)
        else:
            for b in blocks:
                for r in census_block(b):
                    fh.write(json.dumps(r) + "\n")
                fh.flush()
    summarize(out, time.time() - t0)


def summarize(out, secs=None):
    rows = [json.loads(line) for line in (out / "candidates.jsonl").open(encoding="utf-8")]
    tries = [r for r in rows if "ok" in r]
    oks = [r for r in tries if r["ok"]]
    by_block = defaultdict(Counter)
    for r in oks:
        by_block[tuple(r["block"])][f"{r['shape']}:{r['class']}"] += 1
    sites = defaultdict(list)            # a block's DISTINCT sites: passing spans that share no shore point
    for r in sorted(oks, key=lambda r: (-r["L"], r["s"])):
        mine = sites[tuple(r["block"])]
        if not any(abs(r["s"] - s) < (r["L"] + L) / 2 for s, L, _c in mine):
            mine.append((r["s"], r["L"], r["class"]))
    why = Counter()
    for r in tries:
        if not r["ok"]:
            w = (r.get("why") or "").split("; ")[-1]
            why[w.split(":")[0][:40] + ":" + ":".join(w.split(":")[1:2])[:70]] += 1
    distinct = [c for v in sites.values() for _s, _L, c in v]
    summary = dict(
        secs=secs, blocks=len({tuple(r["block"]) for r in rows if r.get("done")}),
        errors=[r for r in rows if "error" in r], tries=len(tries), passes=len(oks),
        passes_by=dict(Counter(f"{r['shape']}:{r['class']}" for r in oks)),
        distinct_sites=len(distinct), distinct_by=dict(Counter(distinct)),
        ground=dict(Counter(r.get("ground") for r in oks)),
        blocks_with_passes={f"{k[0]},{k[1]}": dict(v) for k, v in sorted(by_block.items())},
        top_refusals=why.most_common(25),
    )
    (out / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("blocks", "tries", "passes", "passes_by", "distinct_sites",
                                              "distinct_by", "ground")}, indent=1))
    print(f"blocks with passes: {len(by_block)}")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--summarize":
        summarize(Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "census")
    else:
        main()

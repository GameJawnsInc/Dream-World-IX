"""Where a whole-map step's history costs go (C37's triage): draft.begin_step / commit_step / abort_step over all 480
cells, each part timed on its own, on a fresh draft of the live folder made under out/perf/step/ (nothing touches the
install). Each measurement is repeated and the min kept.

  list      draft._cell_files over every cell, both discs
  stat      os.stat of every file listed
  read      every file's bytes
  sha       sha256 of every file's bytes (in memory)
  tree      the bytes written as one file each under a fresh folder (what begin_step's _snap does today)
  pack      the same bytes written into ONE file (a candidate)
  begin / commit / abort   the real functions, a sink-sized write in between (one cell's Terrain rewritten)

    py studies/overworld-editor/perf/step_anatomy.py [reps]      -> out/perf/step/anatomy.json
"""
import hashlib
import json
import os
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jobs_common as J  # noqa: E402

OUT = J.WT / "studies" / "overworld-editor" / "out" / "perf" / "step"


def best(fn, reps):
    ts = []
    for _ in range(reps):
        t = time.perf_counter()
        fn()
        ts.append(time.perf_counter() - t)
    return round(min(ts), 3), [round(t, 3) for t in ts]


def main():
    from ff9mapkit.world import draft as D
    reps = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    OUT.mkdir(parents=True, exist_ok=True)
    root = OUT / "draft"
    if root.exists():
        shutil.rmtree(root)
    draft = D.ensure_draft(J.SOURCE, game=J.GAME, root=root)
    cells = D.all_cells()
    discs = D.draft_discs(draft)
    files = D._cell_files(draft, cells, discs)
    blobs = {rel: p.read_bytes() for rel, p in files.items()}
    res = {"files": len(files), "mb": round(sum(map(len, blobs.values())) / 2 ** 20, 1)}
    res["list"] = best(lambda: D._cell_files(draft, cells, discs), reps)
    res["stat"] = best(lambda: [os.stat(p) for p in files.values()], reps)
    res["read"] = best(lambda: [p.read_bytes() for p in files.values()], reps)
    res["sha"] = best(lambda: [hashlib.sha256(b).hexdigest() for b in blobs.values()], reps)

    def tree():
        dest = OUT / "tree"
        if dest.exists():
            shutil.rmtree(dest)
        made = set()
        for rel, b in sorted(blobs.items()):
            q = dest / rel
            if q.parent not in made:
                q.parent.mkdir(parents=True, exist_ok=True)
                made.add(q.parent)
            q.write_bytes(b)
    res["tree"] = best(tree, reps)
    res["tree_rmtree"] = best(lambda: (tree(), shutil.rmtree(OUT / "tree")) and None, 1)

    def pack():
        with open(OUT / "pack.bin", "wb") as f:
            for rel, b in sorted(blobs.items()):
                f.write(b)
    res["pack"] = best(pack, reps)
    probe = next(rel for rel in sorted(files) if rel.endswith("Terrain.ff9mesh"))

    def step():
        D.begin_step(draft, cells)
        p = draft / probe
        p.write_bytes(p.read_bytes())                     # a sink-sized write: one cell's Terrain, new mtime
        return p
    t = time.perf_counter()
    D.begin_step(draft, cells)
    res["begin"] = round(time.perf_counter() - t, 3)
    (draft / probe).write_bytes((draft / probe).read_bytes())
    t = time.perf_counter()
    D.commit_step(draft, {"verb": "probe"}, "probe")
    res["commit"] = round(time.perf_counter() - t, 3)
    D.begin_step(draft, cells)
    (draft / probe).write_bytes((draft / probe).read_bytes() + b"x")
    t = time.perf_counter()
    D.abort_step(draft)
    res["abort"] = round(time.perf_counter() - t, 3)
    (OUT / "anatomy.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    for k, v in res.items():
        print(f"{k:12s} {v}")
    shutil.rmtree(root, ignore_errors=True)
    shutil.rmtree(OUT / "tree", ignore_errors=True)
    (OUT / "pack.bin").unlink(missing_ok=True)


if __name__ == "__main__":
    main()

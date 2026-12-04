"""Lane island: the island card's jobs timed, old package (git BASE, out/perf/island/oldpkg) against this worktree's,
run as the card runs them (``python -m ff9mapkit --game G world-island ...`` from each side's kit folder, each in a
fresh blank-world draft under out/perf/island/time/), one at a time. Each pair's printed text and report JSON are
compared, and an Accept's written draft tree too (the ledger's utc/argv aside).

    py studies/overworld-editor/perf/island_timing.py [case ...]     -> out/perf/island/timing.json
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import island_identity as II  # noqa: E402

sys.path.insert(0, str(II.NEW_KIT))
import ff9mapkit  # noqa: E402

assert Path(ff9mapkit.__file__).resolve().is_relative_to(II.NEW_KIT.resolve()), ff9mapkit.__file__

B9 = ["--target-disc", "9", "--all-sea-target"]
CASES = {
    "island-r72-check": (dict(center=(800.0, -672.0), seed=17.0, radius=72.0), True, 2),
    "island-r72-accept": (dict(center=(800.0, -672.0), seed=17.0, radius=72.0), False, 2),
    "bigC-600-check": (dict(center=None, seed=5.0, sketch=II.big_c(600.0)), True, 1),
    "bigC-600-accept": (dict(center=None, seed=5.0, sketch=II.big_c(600.0)), False, 1),
}


def env(side):
    e = dict(os.environ)
    e.pop("PYTHONPATH", None)
    e.pop("PYTHONDONTWRITEBYTECODE", None)
    e["PYTHONPYCACHEPREFIX"] = str(II.OUT / "pycache" / ("cli-" + side))
    return e


def one(side, case, rep):
    from ff9mapkit.world import draft as D, islandedit as IE
    kw, dry, _reps = CASES[case]
    root = II.OUT / "time" / side / f"{case}-{rep}"
    if root.exists():
        shutil.rmtree(root)
    draft = D.ensure_draft(II.SOURCE, game=II.GAME, root=root, disc=9)
    assert Path(draft).resolve().is_relative_to(II.OUT.resolve()), draft
    rep_json = root / "report.json"
    kw = dict(kw)
    center = kw.pop("center")
    argv = [sys.executable, "-m", "ff9mapkit", "--game", str(II.GAME)] + \
        [str(a) for a in IE.command(draft, center, dry_run=dry, **kw)] + B9 + ["--report-json", str(rep_json)]
    kit = II.OLD_KIT if side == "old" else II.NEW_KIT
    t = time.perf_counter()
    r = subprocess.run(argv, cwd=str(kit), env=env(side), capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    wall = time.perf_counter() - t
    text = r.stdout.replace(str(draft), "<draft>")
    report = None
    if rep_json.exists():                                # each run writes its own draft: its path taken out
        raw = rep_json.read_text(encoding="utf-8")
        for form in (str(draft), json.dumps(str(draft))[1:-1], Path(draft).as_posix()):
            raw = raw.replace(form, "<draft>")
        report = raw
    files = II._tree(Path(draft)) if not dry else None
    return {"wall": wall, "rc": r.returncode, "text": text, "stderr": r.stderr[-1500:], "report": report,
            "files": files}


def main():
    II.ensure_old()
    cases = sys.argv[1:] or list(CASES)
    out = {}
    for case in cases:
        reps = CASES[case][2]
        rows = {"old": [], "new": []}
        for rep in range(reps):
            for side in ("old", "new"):
                rows[side].append(one(side, case, rep))
                print(f"{case:20s} {side} rep{rep}: {rows[side][-1]['wall']:6.1f}s rc={rows[side][-1]['rc']}",
                      flush=True)
        o, n = rows["old"][-1], rows["new"][-1]
        same = {"text": o["text"] == n["text"], "rc": o["rc"] == n["rc"],
                "report": o["report"] is not None and o["report"] == n["report"],
                "files": o["files"] == n["files"]}
        out[case] = {"old_s": [round(r["wall"], 2) for r in rows["old"]],
                     "new_s": [round(r["wall"], 2) for r in rows["new"]],
                     "old_min": round(min(r["wall"] for r in rows["old"]), 2),
                     "new_min": round(min(r["wall"] for r in rows["new"]), 2),
                     "same": same, "rc": [o["rc"], n["rc"]],
                     "files_written": None if o["files"] is None else len(o["files"]),
                     "tail": n["text"][-300:], "stderr_new": n["stderr"][-300:]}
        print(json.dumps({case: {k: out[case][k] for k in ("old_min", "new_min", "same", "rc")}}), flush=True)
    (II.OUT / "timing.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

"""Lane jobs on a BLANK WORLD (9013): the cards C33 and C34 proved there, replayed in build order into a fresh draft by
each card's own command (``<verb>edit.command`` + the card's blank arguments), each Check timed N times and its Accept
once, each in a fresh subprocess as the card runs it. The hill and the island prefabs have no lawful spot on the game's
own world today (the hill is a minted-land verb; the island prefabs need a free 3x3 of open ocean), so this is where
they are measured.

  island    r72 seed 17 at C31's centre (C33's)            mountain  massif 0,0 at (832, -692)     (C33's)
  forest    canopy 15,15 at (760, -664)          (C33's)   hill      4.2 / 18 at (804, -636)       (C33's)
  carry     donor 7,17 onto cell (16, 10)        (C33's)   prefab    meadow-grove-isle at (4, 4); crystal-reef
                                                                     turned 90 at (20, 15)  (C34's prefabs)

Nothing touches the install: the draft is made under out/perf/jobs/blank/ and every argv targets it.

    py studies/overworld-editor/perf/jobs_blank.py N        -> out/perf/jobs/blank.json
"""
import json
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jobs_common as J  # noqa: E402
from jobs_wall import job_env  # noqa: E402

B9 = ["--target-disc", "9"]
SEA = ["--all-sea-target"]
CENTRE = (800.0, -672.0)


def steps(draft):
    from ff9mapkit.world import (forestedit as FE, hilledit as HE, islandedit as IE, mountainedit as ME,
                                 prefabedit as PE, transplantedit as TE)
    ol = ME.outline("0,0", game=J.GAME)
    return [
        ("island", lambda dry: IE.command(draft, CENTRE, seed=17.0, radius=72.0, dry_run=dry) + B9 + SEA),
        ("mountain", lambda dry: ME.command(draft, (832.0, -692.0), "0,0", reach=ME.reach_for(ol.r_rim), dry_run=dry)
         + B9),
        ("forest", lambda dry: FE.command(draft, (760.0, -664.0), (15, 15), dry_run=dry) + B9),
        ("hill", lambda dry: HE.command(draft, (804.0, -636.0), dry_run=dry, height=4.2, radius=18.0) + B9),
        ("carry", lambda dry: TE.command(draft, (16, 10), (7, 17), dry_run=dry) + B9 + SEA),
        ("prefab", lambda dry: PE.command(draft, "meadow-grove-isle", (4, 4), dry_run=dry) + B9),
        ("prefab-turned", lambda dry: PE.command(draft, "crystal-reef", (20, 15), dry_run=dry, turn=90) + B9),
    ]


def run(argv, report):
    full = J.prefix() + [str(a) for a in argv] + ["--report-json", str(report)]
    t = time.perf_counter()
    r = subprocess.run(full, cwd=str(J.kit_cwd()), env=job_env(), capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    w = time.perf_counter() - t
    try:
        v = json.loads(Path(report).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        v = {}
    return w, r, v


def main():
    from ff9mapkit.world import draft as D
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    root = J.OUT / "blank"
    if root.exists():
        shutil.rmtree(root)
    t = time.perf_counter()
    draft = D.ensure_draft(J.SOURCE, game=J.GAME, root=root, disc=9)
    res = {"ensure_draft_s": round(time.perf_counter() - t, 3), "draft": str(draft), "steps": {}}
    tmp = Path(tempfile.mkdtemp(prefix="jobs_blank_"))
    for name, cmd in steps(draft):
        rec = {"checks": [], "argv": [str(a) for a in cmd(True)]}
        for i in range(n):
            w, r, v = run(cmd(True), tmp / f"{name}-check{i}.json")
            rec["checks"].append({"s": round(w, 3), "rc": r.returncode, "ok": v.get("ok"),
                                  "refused": (v.get("refused") or {}).get("message", "")[:200]})
            print(f"{name:14s} check {i}: {w:6.2f}s rc={r.returncode} ok={v.get('ok')} "
                  f"{(v.get('refused') or {}).get('message', '')[:120]}", flush=True)
        if not any(c["ok"] for c in rec["checks"]):
            res["steps"][name] = rec
            continue
        w, r, v = run(cmd(False), tmp / f"{name}-accept.json")
        rec["accept"] = {"s": round(w, 3), "rc": r.returncode, "ok": v.get("ok"), "written": len(v.get("written") or [])}
        print(f"{name:14s} ACCEPT : {w:6.2f}s rc={r.returncode} ok={v.get('ok')} written={rec['accept']['written']}",
              flush=True)
        rec["check_min"] = min(c["s"] for c in rec["checks"])
        rec["check_median"] = statistics.median(c["s"] for c in rec["checks"])
        res["steps"][name] = rec
    (J.OUT / "blank.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    for name, rec in res["steps"].items():
        print(f"{name:14s} check min {rec.get('check_min', float('nan')):6.2f}  accept "
              f"{(rec.get('accept') or {}).get('s', float('nan')):6.2f}  written {(rec.get('accept') or {}).get('written')}")


if __name__ == "__main__":
    main()

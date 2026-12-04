"""Lane jobs, profiles of the worst offenders (the triage after jobs_wall / jobs_accept / jobs_blank): each case run
as the card runs it, under cProfile, in its OWN fresh blank-world draft (an Accept writes), one at a time.

  prefab-check / prefab-accept     world-prefab meadow-grove-isle --cell 4,4 --target-disc 9   (12.8 / 23.6 s)
  island-check / island-accept     world-island r72 seed 17 at (800, -672), blank world        (4.3 / 9.5 s)
  bigc-check / bigc-accept         a drawn C ~380u across (C35's shape at R 203), blank world   (scale)

    py studies/overworld-editor/perf/jobs_profile.py [case ...]   -> out/perf/jobs/prof/<case>.prof + .txt
"""
import io
import json
import math
import pstats
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jobs_common as J  # noqa: E402
from jobs_wall import job_env  # noqa: E402

PROF = J.OUT / "prof"
B9 = ["--target-disc", "9"]


def big_c(r=203.0, cx=800.0, cz=-560.0, n=14):
    m = n // 2
    out = [(cx + r * math.cos(math.radians(30 + 300 * k / (m - 1))),
            cz + 0.8 * r * math.sin(math.radians(30 + 300 * k / (m - 1)))) for k in range(m)]
    inner = [(cx + 0.5 * r * math.cos(math.radians(330 - 300 * k / (m - 1))),
              cz + 0.4 * r * math.sin(math.radians(330 - 300 * k / (m - 1)))) for k in range(m)]
    return [(round(x * 2) / 2, round(z * 2) / 2) for x, z in out + inner]


def argv_for(case, draft):
    from ff9mapkit.world import islandedit as IE, prefabedit as PE
    kind, what = case.rsplit("-", 1)
    dry = what == "check"
    if kind == "prefab":
        return PE.command(draft, "meadow-grove-isle", (4, 4), dry_run=dry) + B9
    if kind == "island":
        return IE.command(draft, (800.0, -672.0), seed=17.0, radius=72.0, dry_run=dry) + B9 + ["--all-sea-target"]
    if kind == "bigc":
        return IE.command(draft, None, seed=5.0, sketch=big_c(), dry_run=dry) + B9 + ["--all-sea-target"]
    raise KeyError(case)


def main():
    from ff9mapkit.world import draft as D
    cases = sys.argv[1:] or ["prefab-check", "prefab-accept", "island-check", "island-accept", "bigc-check",
                             "bigc-accept"]
    PROF.mkdir(parents=True, exist_ok=True)
    out = {}
    for case in cases:
        root = J.OUT / "profdraft" / case
        if root.exists():
            shutil.rmtree(root)
        draft = D.ensure_draft(J.SOURCE, game=J.GAME, root=root, disc=9)
        rep = PROF / f"{case}.json"
        prof = PROF / f"{case}.prof"
        argv = [sys.executable, "-m", "cProfile", "-o", str(prof), "-m", "ff9mapkit", "--game", str(J.GAME)] + \
               [str(a) for a in argv_for(case, draft)] + ["--report-json", str(rep)]
        t = time.perf_counter()
        r = subprocess.run(argv, cwd=str(J.kit_cwd()), env=job_env(), capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        wall = time.perf_counter() - t
        v = json.loads(rep.read_text(encoding="utf-8")) if rep.exists() else {}
        s = io.StringIO()
        st = pstats.Stats(str(prof), stream=s)
        st.sort_stats("cumulative").print_stats(60)
        s.write("\n\n======== by tottime ========\n")
        st.sort_stats("tottime").print_stats(45)
        (PROF / f"{case}.txt").write_text(f"{case}: wall {wall:.1f} s (profiled), rc {r.returncode}, ok {v.get('ok')}, "
                                          f"written {len(v.get('written') or [])}\nargv: {argv[6:]}\n\n"
                                          + s.getvalue() + "\n\n======== stdout tail ========\n"
                                          + r.stdout[-4000:] + "\n" + r.stderr[-2000:], encoding="utf-8")
        out[case] = {"wall_profiled": round(wall, 1), "rc": r.returncode, "ok": v.get("ok"),
                     "written": len(v.get("written") or [])}
        print(f"{case:14s} {wall:6.1f}s rc={r.returncode} ok={v.get('ok')} written={out[case]['written']}", flush=True)
        shutil.rmtree(root, ignore_errors=True)
    (PROF / "summary.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

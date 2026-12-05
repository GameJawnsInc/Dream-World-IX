"""A sink Accept on a WARM draft, by part (C37's triage). jobs_accept.py makes a fresh draft for every run, so each of
its Accepts was the first to open the draft's files: on this machine real-time scanning makes every first open slow
(3.4 s over the 1,102 files), and that is what its 4 s begin_step measured. In the Workspace a draft is made once and
read whole by the 3D view, so here every file is read once first, as the view does, and then the card's sequence runs:

  check     the card's Check job (world-sink --dry-run)
  begin     draft.begin_step over all 480 cells (SinkTool._step_cells)
  call1/2   the Accept's two jobs: disc 1, then the disc-4 replay
  commit    draft.commit_step

``--profile`` runs call1 and call2 under cProfile (out/perf/step/sink_call{1,2}.txt).

    py studies/overworld-editor/perf/sink_anatomy.py [runs] [--profile]     -> out/perf/step/sink.json
"""
import io
import json
import pstats
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jobs_common as J  # noqa: E402
from jobs_wall import job_env  # noqa: E402

OUT = J.WT / "studies" / "overworld-editor" / "out" / "perf" / "step"
AT = ("495.116", "-293.767")                             # jobs spots.json: the sink's lawful island


def run(argv, prof=None):
    pre = [sys.executable] + (["-m", "cProfile", "-o", str(prof)] if prof else []) + ["-m", "ff9mapkit", "--game",
                                                                                      str(J.GAME)]
    t = time.perf_counter()
    r = subprocess.run(pre + [str(a) for a in argv], cwd=str(J.kit_cwd()), env=job_env(), capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    return time.perf_counter() - t, r


def main():
    from ff9mapkit.world import draft as D
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    runs = int(args[0]) if args else 2
    profile = "--profile" in sys.argv
    OUT.mkdir(parents=True, exist_ok=True)
    res = []
    for i in range(runs):
        root = OUT / f"sink{i}"
        if root.exists():
            shutil.rmtree(root)
        d = D.ensure_draft(J.SOURCE, game=J.GAME, root=root)
        t = time.perf_counter()
        for p in D._cell_files(d, D.all_cells(), D.draft_discs(d)).values():
            p.read_bytes()                               # the 3D view's first draw reads every mesh
        rec = {"warm_read": round(time.perf_counter() - t, 2)}
        tmp = Path(tempfile.mkdtemp(prefix="sink_anat_"))
        w, r = run(["world-sink", "--mod-folder", d, "--at", *AT, "--dry-run", "--report-json", tmp / "c.json"])
        rec["check"] = round(w, 2)
        t = time.perf_counter()
        D.begin_step(d, D.all_cells())
        rec["begin"] = round(time.perf_counter() - t, 2)
        for k, extra in enumerate(([], ["--disc", "4", "--skip-mirror"]), 1):
            prof = OUT / f"sink_call{k}.prof" if profile and i == 0 else None
            w, r = run(["world-sink", "--mod-folder", d, "--at", *AT, *extra, "--report-json", tmp / f"a{k}.json"],
                       prof)
            rec[f"call{k}"] = round(w, 2)
            rec[f"rc{k}"] = r.returncode
            if prof:
                s = io.StringIO()
                st = pstats.Stats(str(prof), stream=s)
                st.sort_stats("cumulative").print_stats(45)
                st.sort_stats("tottime").print_stats(25)
                (OUT / f"sink_call{k}.txt").write_text(s.getvalue(), encoding="utf-8")
        t = time.perf_counter()
        D.commit_step(d, {"perf": "sink"}, "perf sink")
        rec["commit"] = round(time.perf_counter() - t, 2)
        res.append(rec)
        print(rec, flush=True)
        shutil.rmtree(root, ignore_errors=True)
    (OUT / "sink.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

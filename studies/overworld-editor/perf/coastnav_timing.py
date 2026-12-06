"""Lane coastnav: OLD vs NEW wall time of the World tab's slow jobs, measured the card's way -- each case's argv made by
the card's own ``<verb>edit.command`` (``jobs_profile.argv_for``), run as a fresh ``python -m ff9mapkit`` subprocess in
its OWN fresh blank-world draft (an Accept writes), one at a time, old and new interleaved, min of N.

OLD = the base commit's package (``git archive``, extracted under out/perf/coastnav/oldkit/), NEW = this worktree's.
The subprocess's cwd picks the package (``-m`` puts the cwd first on sys.path); each kit's ``ff9mapkit.__file__`` is
asserted before timing.

    python studies/overworld-editor/perf/coastnav_timing.py N [case ...]   -> out/perf/coastnav/timing.json
      cases: island-accept prefab-check (default), island-check, prefab-accept, bigc-check, bigc-accept
"""
from __future__ import annotations

import io
import json
import shutil
import subprocess
import sys
import tarfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import coastnav_common as C  # noqa: E402
import jobs_common as J  # noqa: E402
from jobs_profile import argv_for  # noqa: E402
from jobs_wall import job_env  # noqa: E402

TIMING = C.OUT / "timing"


def old_kit() -> Path:
    """The base commit's ff9mapkit package, extracted once."""
    root = C.guard(C.OUT / "oldkit")
    kit = root / "ff9mapkit"
    if not (kit / "ff9mapkit" / "__init__.py").exists():
        if root.exists():
            shutil.rmtree(root)
        data = subprocess.check_output(["git", "-C", str(C.REPO), "archive", "--format=tar", C.BASE,
                                        "ff9mapkit/ff9mapkit"])
        with tarfile.open(fileobj=io.BytesIO(data)) as tf:
            tf.extractall(root, filter="data")
    return kit


def which_pkg(cwd: Path) -> str:
    return subprocess.check_output([sys.executable, "-c", "import ff9mapkit; print(ff9mapkit.__file__)"],
                                   cwd=str(cwd), env=job_env(), text=True).strip()


def run_case(case: str, kit_cwd: Path, tag: str, i: int) -> dict:
    from ff9mapkit.world import draft as D
    root = C.guard(TIMING / f"{case}-{tag}-{i}")
    if root.exists():
        shutil.rmtree(root)
    draft = D.ensure_draft(C.SOURCE, game=C.GAME, root=root, disc=9)
    rep = root / "report.json"
    argv = [sys.executable, "-m", "ff9mapkit", "--game", str(C.GAME)] + [str(a) for a in argv_for(case, draft)] + \
           ["--report-json", str(rep)]
    t = time.perf_counter()
    r = subprocess.run(argv, cwd=str(kit_cwd), env=job_env(), capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    wall = time.perf_counter() - t
    v = json.loads(rep.read_text(encoding="utf-8")) if rep.exists() else {}
    shutil.rmtree(root, ignore_errors=True)
    return {"s": round(wall, 3), "rc": r.returncode, "ok": v.get("ok"), "written": len(v.get("written") or []),
            "tail": (r.stdout[-300:] + r.stderr[-300:]) if r.returncode else ""}


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    cases = sys.argv[2:] or ["island-accept", "prefab-check"]
    kits = {"old": old_kit(), "new": C.KIT}
    pk = {tag: which_pkg(cwd) for tag, cwd in kits.items()}
    assert Path(pk["old"]).resolve().is_relative_to(kits["old"].resolve()), pk
    assert Path(pk["new"]).resolve().is_relative_to(C.KIT.resolve()), pk
    print(f"old pkg {pk['old']}\nnew pkg {pk['new']}", flush=True)
    TIMING.mkdir(parents=True, exist_ok=True)
    res = {"packages": pk, "n": n, "cases": {}}
    for case in cases:
        rec = {"old": [], "new": []}
        for tag in ("old", "new"):                       # one warm-up each: the pycache prefix tree filled
            w = run_case(case, kits[tag], tag, 99)
            print(f"{case:14s} {tag} warm-up {w['s']:7.2f}s rc={w['rc']} ok={w['ok']}", flush=True)
        for i in range(n):
            for tag in ("old", "new"):
                row = run_case(case, kits[tag], tag, i)
                rec[tag].append(row)
                print(f"{case:14s} {tag} run {i}: {row['s']:7.2f}s rc={row['rc']} ok={row['ok']} "
                      f"written={row['written']} {row['tail'][:200]}", flush=True)
        for tag in ("old", "new"):
            rec[f"{tag}_min"] = min(r["s"] for r in rec[tag])
        rec["speedup"] = round(rec["old_min"] / rec["new_min"], 2)
        res["cases"][case] = rec
        print(f"{case:14s} old min {rec['old_min']:.2f}s  new min {rec['new_min']:.2f}s  x{rec['speedup']}", flush=True)
    C.save("timing.json", res)


if __name__ == "__main__":
    main()

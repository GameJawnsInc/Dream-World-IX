"""The two speedup lanes TOGETHER, held to the code before them: whole card chains, Accept after Accept, as the World
tab runs them (``python -m ff9mapkit <verb>`` in a fresh subprocess, the argv each card's own ``command()`` builds).

Each lane proved its own file against the base with the other lane's file left at the base. The two meet in an
Accept: the island mint writes the sea parts the coast-nav stamp then reads, and a prefab runs both twice. So here
the OLD package (``git archive`` of BASE) and this worktree's run the same chains, one side after the other, in the
SAME draft folder (rebuilt fresh for each side, so every path in an argv or a ledger row is the same), and after
every step the whole draft is digested (``coastnav_common.tree_digest``: every file's bytes, the ledger row by row
without its wall-clock ``utc``, ``.bak-<time>`` parks by content, the manifest without its ``at`` times; draft.json,
which holds the draft's own making time, is compared without it) along with the step's exit code, its report JSON
and its printed text.

  blank    world 9013: island r72, mountain, forest, hill, carry, prefab meadow-grove-isle, crystal-reef turned 90,
           then a cliffs-refuse restamp of the whole disc            (jobs_blank's chain, every step accepted)
  bigc     world 9013: a drawn C ~380u (keep_order) then a cliffs-refuse restamp
  disc1    a draft of the live folder: island seed 266 at (288, -352), carry (3, 5) from (7, 17), the sink at
           (495, -294) on discs 1 and 4, then a cliffs-refuse restamp of disc 1 (which mirrors to disc 4)

Nothing is written under the install; drafts live under out/perf/lanes/.

Three things differ between the sides on every run and are taken out before comparing, nothing else: the random
temp folder a prefab stages in (``ff9-prefab-<random>``), the folder a coast-nav stamp parks its backups in (beside
each package, with the time), and the draft's own file times in draft.json (the draft is made afresh for each side).

    py studies/overworld-editor/perf/lanes_identity.py [chain ...] [--base REV]     -> out/perf/lanes/result.json
    py studies/overworld-editor/perf/lanes_identity.py --compare       (re-judge the last run's sides.json)
    py studies/overworld-editor/perf/lanes_identity.py --break         (each BREAKS mutant must DIFFER: breaks.json)
    ... [--base REV]                   (the OLD package's commit; default this lane's own base, rung C38's 6f88c45b)
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jobs_common as J  # noqa: E402
import coastnav_common as C  # noqa: E402
from jobs_profile import big_c  # noqa: E402

BASE = "ae42dd7e"
OUT = J.WT / "studies" / "overworld-editor" / "out" / "perf" / "lanes"
OLD_ROOT = OUT / "oldpkg"
OLD_KIT = OLD_ROOT / "ff9mapkit"
NEW_KIT = J.KIT
B9 = ["--target-disc", "9"]
SEA = ["--all-sea-target"]


def old_kit() -> Path:
    stamp = OLD_ROOT / "BASE"                            # the commit the old package was archived from (``--base``)
    if not (OLD_KIT / "ff9mapkit" / "__init__.py").exists() or not stamp.is_file() \
            or stamp.read_text().strip() != BASE:
        if OLD_ROOT.exists():
            shutil.rmtree(OLD_ROOT)
        OLD_ROOT.mkdir(parents=True, exist_ok=True)
        tar = OUT / "oldpkg.tar"
        with open(tar, "wb") as f:
            subprocess.run(["git", "-C", str(J.WT), "archive", BASE, "ff9mapkit/ff9mapkit"], stdout=f, check=True)
        subprocess.run(["tar", "-xf", str(tar), "-C", str(OLD_ROOT)], check=True)
        tar.unlink()
        stamp.write_text(BASE)
    return OLD_KIT


def env():
    e = dict(os.environ)
    e["PYTHONDONTWRITEBYTECODE"] = "1"                   # nothing written into either package
    e.pop("PYTHONPYCACHEPREFIX", None)
    return e


def pin(kit: Path):
    """The package a ``python -m ff9mapkit`` run from ``kit`` imports: asserted to be that kit's."""
    r = subprocess.run([sys.executable, "-c", "import ff9mapkit; print(ff9mapkit.__file__)"], cwd=str(kit),
                       env=env(), capture_output=True, text=True, check=True)
    got = Path(r.stdout.strip()).resolve()
    assert got.is_relative_to(kit.resolve()), (kit, got)
    return str(got)


def chains():
    """{name: (disc, [(step, argv tail builder(draft, report))])}"""
    from ff9mapkit.world import (forestedit as FE, hilledit as HE, islandedit as IE, mountainedit as ME,
                                 prefabedit as PE, sinkedit as SE, transplantedit as TE)
    ol = ME.outline("0,0", game=J.GAME)
    restamp = lambda disc: (lambda d, rep: ["world-coastnav", "--mod-folder", str(d), "--disc", str(disc),  # noqa
                                            "--policy", "cliffs-refuse"])
    sink = SE.commands if hasattr(SE, "commands") else None
    return {
        "blank": (9, [
            ("island", lambda d, rep: IE.command(d, (800.0, -672.0), seed=17.0, radius=72.0, dry_run=False,
                                                 report=rep) + B9 + SEA),
            ("mountain", lambda d, rep: ME.command(d, (832.0, -692.0), "0,0", reach=ME.reach_for(ol.r_rim),
                                                   dry_run=False, report=rep) + B9),
            ("forest", lambda d, rep: FE.command(d, (760.0, -664.0), (15, 15), dry_run=False, report=rep) + B9),
            ("hill", lambda d, rep: HE.command(d, (804.0, -636.0), dry_run=False, height=4.2, radius=18.0,
                                               report=rep) + B9),
            ("carry", lambda d, rep: TE.command(d, (16, 10), (7, 17), dry_run=False, report=rep) + B9 + SEA),
            ("prefab", lambda d, rep: PE.command(d, "meadow-grove-isle", (4, 4), dry_run=False, report=rep) + B9),
            ("prefab-turned", lambda d, rep: PE.command(d, "crystal-reef", (20, 15), dry_run=False, turn=90,
                                                        report=rep) + B9),
            ("restamp", restamp(9)),
        ]),
        "bigc": (9, [
            ("bigc", lambda d, rep: IE.command(d, None, seed=5.0, sketch=big_c(), dry_run=False, report=rep)
             + B9 + SEA),
            ("restamp", restamp(9)),
        ]),
        "disc1": (1, [
            ("island", lambda d, rep: IE.command(d, (288.0, -352.0), seed=266.0, dry_run=False, report=rep)),
            ("carry", lambda d, rep: TE.command(d, (3, 5), (7, 17), rot=90, dry_run=False, report=rep)),
            ("sink-d1", lambda d, rep: ["world-sink", "--mod-folder", str(d), "--at", "495.116", "-293.767",
                                        "--report-json", str(rep)]),
            ("sink-d4", lambda d, rep: ["world-sink", "--mod-folder", str(d), "--at", "495.116", "-293.767",
                                        "--disc", "4", "--skip-mirror", "--report-json", str(rep)]),
            ("restamp", restamp(1)),
        ]),
    }


def _draft_json(p: Path) -> str:
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "unreadable"
    return json.dumps({k: v for k, v in d.items() if k not in ("made", "made_utc", "utc", "at")}, sort_keys=True)


_TIMES = re.compile(r"\b\d+(\.\d+)?\s?(s|ms|sec|seconds)\b")


def _stamp_parks(kit: Path) -> set:
    """The coast-nav stamp's backup folders where a run from ``kit`` parks them (coastnav.stamp: the checkout's
    backups/, else the working folder's)."""
    return {p for d in (kit.parent / "backups", kit / "backups") if d.is_dir() for p in d.glob("coastnav-disc*-*")}


def side(name: str, kit: Path, which: list) -> dict:
    parks0 = _stamp_parks(kit)
    try:
        return _side(name, kit, which)
    finally:                                             # a restamp's parks hold only these scratch drafts' bytes
        for p in _stamp_parks(kit) - parks0:
            shutil.rmtree(p, ignore_errors=True)


def _side(name: str, kit: Path, which: list) -> dict:
    from ff9mapkit.world import draft as D
    out = {"kit": pin(kit), "chains": {}}
    for chain, (disc, steps) in chains().items():
        if which and chain not in which:
            continue
        root = OUT / "drafts" / chain
        C.guard(root)
        if root.exists():
            shutil.rmtree(root)
        draft = D.ensure_draft(J.SOURCE, game=J.GAME, root=root, disc=disc) if disc == 9 else \
            D.ensure_draft(J.SOURCE, game=J.GAME, root=root)
        rows = []
        for step, build in steps:
            rep = OUT / "reports" / f"{chain}-{step}.json"
            rep.parent.mkdir(parents=True, exist_ok=True)
            rep.unlink(missing_ok=True)
            argv = [sys.executable, "-m", "ff9mapkit", "--game", str(J.GAME)] + [str(a) for a in build(draft, rep)]
            t = time.perf_counter()
            r = subprocess.run(argv, cwd=str(kit), env=env(), capture_output=True, text=True, encoding="utf-8",
                               errors="replace")
            wall = time.perf_counter() - t
            report = rep.read_text(encoding="utf-8") if rep.exists() else ""
            tree = C.tree_digest(draft, skip=("draft.json",))
            rows.append({"step": step, "rc": r.returncode, "s": round(wall, 2),
                         "report": C.canon(report, roots=(draft, root)),
                         "stdout": C.canon(_TIMES.sub("<t>", r.stdout), roots=(draft, root)),
                         "draft_json": _draft_json(draft / "draft.json"),
                         "files": len(tree), "tree": tree})
            print(f"  [{name}] {chain:6s} {step:14s} rc={r.returncode} {wall:6.1f}s files={len(tree)}", flush=True)
        out["chains"][chain] = rows
        shutil.rmtree(root, ignore_errors=True)
    return out


_TMP = re.compile(r"ff9-prefab-[A-Za-z0-9_]+")
_BACKUP = re.compile(r"originals backed up to [^\s'\"]*?coastnav-disc(\d+)-\d{8}-\d{6}")
_NS = re.compile(r"\b\d{16,20}\b")


def incidental(k: str, v: str) -> str:
    """``v`` with what differs between two runs of the SAME code taken out (see the module's docstring)."""
    if k in ("stdout", "report"):
        return _BACKUP.sub(r"<backups>/coastnav-disc\1-<time>", _TMP.sub("ff9-prefab-<tmp>", v))
    if k == "draft_json":
        return _NS.sub("<mtime_ns>", v)
    return v


def compare(old: dict, new: dict) -> dict:
    res = {}
    for chain, orows in old["chains"].items():
        nrows = new["chains"][chain]
        rec = []
        for o, n in zip(orows, nrows):
            diff = [k for k in ("rc", "report", "stdout", "draft_json", "tree")
                    if incidental(k, o[k]) != incidental(k, n[k])]
            files = []
            if "tree" in diff:
                files = sorted(k for k in set(o["tree"]) | set(n["tree"]) if o["tree"].get(k) != n["tree"].get(k))
            rec.append({"step": o["step"], "equal": not diff, "differs": diff, "files_differ": files[:20],
                        "files": o["files"], "rc": o["rc"], "old_s": o["s"], "new_s": n["s"]})
        res[chain] = rec
    return res


#: THE HARNESS MUST BE ABLE TO FAIL: one deliberate break per lane, each a one-token slip a real edit could make,
#: applied to a copy of this worktree's package. ``--break`` runs the bigc chain on each broken copy and the result
#: must DIFFER from the old package's run (sides.json) -- a harness that calls those equal proves nothing.
BREAKS = {
    "island-cover-skips-first-row": ("world/island.py", "rows = ((k, cover[k]) for k in ks)",
                                     "rows = ((k, cover[k]) for k in list(ks)[1:])"),
    "coastnav-one-ring-short": ("world/coastnav.py", "return int((r + 1e-6) // self.size) + 1",
                                "return int((r + 1e-6) // self.size)"),
}


def broken_kit(name: str) -> Path:
    rel, old, new = BREAKS[name]
    root = OUT / "broken" / name
    if root.exists():
        shutil.rmtree(root)
    shutil.copytree(NEW_KIT / "ff9mapkit", root / "ff9mapkit", ignore=shutil.ignore_patterns("__pycache__"))
    f = root / "ff9mapkit" / rel
    src = f.read_text(encoding="utf-8")
    assert src.count(old) == 1, (name, src.count(old))
    f.write_text(src.replace(old, new), encoding="utf-8")
    return root


def breaks():
    d = json.loads((OUT / "sides.json").read_text(encoding="utf-8"))
    old = {"chains": {"bigc": d["old"]["chains"]["bigc"]}}
    res = {}
    for name in BREAKS:
        got = side(f"break:{name}", broken_kit(name), ["bigc"])
        rows = compare(old, got)["bigc"]
        res[name] = {"caught": not all(r["equal"] for r in rows), "rows": rows}
        print(f"BREAK {name}: {'CAUGHT' if res[name]['caught'] else 'MISSED'} "
              f"{[(r['step'], r['differs'], r['files_differ'][:2]) for r in rows]}", flush=True)
        shutil.rmtree(OUT / "broken" / name, ignore_errors=True)
    (OUT / "breaks.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


def main():
    global BASE
    which = sys.argv[1:]
    if "--base" in which:                                # the OLD package's commit (rung C38 ran it at 6f88c45b)
        k = which.index("--base")
        BASE = which[k + 1]
        which = which[:k] + which[k + 2:]
    OUT.mkdir(parents=True, exist_ok=True)
    if which == ["--break"]:
        return breaks()
    if which == ["--compare"]:
        d = json.loads((OUT / "sides.json").read_text(encoding="utf-8"))
        old, new = d["old"], d["new"]
        src0 = src1 = json.loads((OUT / "result.json").read_text(encoding="utf-8")).get("source_unchanged")
    else:
        src0 = C.tree_digest(J.SOURCE)
        old = side("old", old_kit(), which)
        new = side("new", NEW_KIT, which)
        src1 = C.tree_digest(J.SOURCE)
    cmp_ = compare(old, new)
    allq = all(r["equal"] for rows in cmp_.values() for r in rows)
    (OUT / "result.json").write_text(json.dumps({"base": BASE, "old_kit": old["kit"], "new_kit": new["kit"],
                                                 "source_unchanged": src0 == src1, "all_equal": allq,
                                                 "chains": cmp_}, indent=1), encoding="utf-8")
    (OUT / "sides.json").write_text(json.dumps({"old": old, "new": new}, indent=1), encoding="utf-8")
    for chain, rows in cmp_.items():
        for r in rows:
            print(f"{chain:6s} {r['step']:14s} {'EQUAL' if r['equal'] else 'DIFFER ' + ','.join(r['differs'])} "
                  f"rc={r['rc']} files={r['files']} old {r['old_s']:6.1f}s new {r['new_s']:6.1f}s "
                  f"{r['files_differ'][:3] if r['files_differ'] else ''}")
    print(f"ALL EQUAL: {allq}   live folder unchanged: {src0 == src1}")


if __name__ == "__main__":
    main()

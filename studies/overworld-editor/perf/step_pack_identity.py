"""Lane P (C37): the pending step's snapshot as ONE pack file, held to the package before it on real data, and timed.

THE IDENTITY. The OLD package (``git archive`` of BASE, extracted under out/) and this worktree's run the same chain,
each side in its OWN process with its package first on sys.path (``ff9mapkit.__file__`` asserted), one after the
other, in the SAME draft folder (made afresh for each side, so every path in an argv or a ledger row is the same).
The draft is made from a FROZEN copy of the live folder's world trees (copied once, under out/; the live folder and
the install are only read), so a deploy by another session mid-run cannot split the sides. The chain is what the
World tab does, as it does it: a card's Accept is ``begin_step(the card's cells)``, the card's own job(s)
(``python -m ff9mapkit`` from the side's kit dir, the argv each card's ``command()`` builds), then ``commit_step``,
or ``abort_step`` when the job refused; a recipe row (Open..., an edit's put-back) is ``begin_step(row_cells)``,
``world-fuse`` on the one row, commit or abort. In between: an abort of a half write, undo, redo, an edit put back
(replayed where it can be, composed again where not) and finished, a step deleted, an edit cancelled, every step
undone and redone.

After EVERY operation the whole draft is digested -- every world file, the ledger row by row without its wall-clock
``utc``, history.json without its ``utc`` stamps, every committed ``history/<n>/`` file, ``.bak-<time>`` parks by
content -- and compared old vs new, with the job's exit code, its printed text and its report. Left out, and only
these: the pending folder (the format this lane changes; digested apart, shown, not compared), draft.json's own
making time and copy mtimes (the draft is made afresh per side), an undone step's folder-name time suffix
(``history/0002-<ns>``). Directories are listed apart (an empty directory holds no bytes; the old trim left the
untouched cells' emptied row folders in each committed step's ``before/``).

  disc1   a draft of the live folder (discs 1 and 4): the sink card (all 480 cells, discs 1 then 4), the carry
          card, the terrain card (discs 1 then 4), undo, undo, redo, an abort of a half write, a refused sink, a hill
          row, a carry row and a terrain row composed by world-fuse, an edit of the carry card's step put back and
          finished, a step deleted, an edit cancelled, every step undone and redone

CROSS-VERSION (``--xver``; the review of lane P): a pending folder outlives the kit that wrote it, so each package is
handed the OTHER's -- BACKWARD, every pending state the old package can leave, finished by old vs new (must be the
same bytes, back as before the step); DOWNGRADE, a packed pending step the new package left, met by the old package
(must REFUSE and hold the draft, never drop the step with its half write left in it). See XV below.

    py studies/overworld-editor/perf/step_pack_identity.py                -> out/perf/steppack/result.json
    py studies/overworld-editor/perf/step_pack_identity.py --compare      (re-judge the last run's sides.json)
    py studies/overworld-editor/perf/step_pack_identity.py --break        (the BREAK mutant must DIFFER)
    py studies/overworld-editor/perf/step_pack_identity.py --xver         -> out/perf/steppack/xver.json
    py studies/overworld-editor/perf/step_pack_identity.py --xver-break   (XV_BREAK must DIFFER; the lane's first
                                                                            cut must be DROPPED by the old package)
    py studies/overworld-editor/perf/step_pack_identity.py --timing [N]   (begin/commit/abort and a sink Accept,
                                                                            old/new back to back, N rounds)

Nothing is written under the install: every folder is made under this worktree's out/perf/steppack/.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

BASE = "d81349fd"
WT = Path(__file__).resolve().parents[3]
NEW_KIT = WT / "ff9mapkit"
GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY IX")
LIVE = GAME / "FF9CustomMap-world"
OUT = WT / "studies" / "overworld-editor" / "out" / "perf" / "steppack"
OLD_KIT = OUT / "oldpkg" / "ff9mapkit"
FROZEN = OUT / "source" / "FF9CustomMap-world"
LEDGER = ".ff9world.jsonl"

#: THE HARNESS MUST BE ABLE TO FAIL: one deliberate one-token break of the new draft.py (``--break`` runs the chain on
#: a broken copy of this worktree's package; it must DIFFER from the old package's run in sides.json). A dropped
#: ``not``: a packed step's take-back reads the images of the files that did NOT move, so the ones a half write moved
#: stay moved -- silently, nothing raises.
BREAK = ("world/draft.py", "if not _unmoved(Path(draft) / rel, stat.get(rel), at)])",
         "if _unmoved(Path(draft) / rel, stat.get(rel), at)])")


def guard(p) -> Path:
    p = Path(p)
    try:
        p.resolve().relative_to(GAME.resolve())
    except ValueError:
        return p
    raise AssertionError(f"refusing to write under the install: {p}")


# ---------------------------------------------------------------- the two packages, the frozen source
def old_kit() -> Path:
    if not (OLD_KIT / "ff9mapkit" / "__init__.py").exists():
        OLD_KIT.parent.mkdir(parents=True, exist_ok=True)
        tar = OUT / "oldpkg.tar"
        with open(tar, "wb") as f:
            subprocess.run(["git", "-C", str(WT), "archive", BASE, "ff9mapkit/ff9mapkit"], stdout=f, check=True)
        subprocess.run(["tar", "-xf", str(tar), "-C", str(OLD_KIT.parent)], check=True)
        tar.unlink()
    return OLD_KIT


def freeze() -> Path:
    """The live folder's world trees (discs 1 and 4, no backups) and its ledger, copied once: what ensure_draft
    copies from it. Named as the live folder, so a draft of it stands in for that folder in the stack reads."""
    if (FROZEN / "FF9_Data").is_dir():
        return FROZEN
    guard(FROZEN)
    tmp = FROZEN.with_name(FROZEN.name + ".making")
    if tmp.exists():
        shutil.rmtree(tmp)
    for d in (1, 4):
        src = LIVE / "FF9_Data" / "WorldMap" / f"Disc{d}"
        shutil.copytree(src, tmp / "FF9_Data" / "WorldMap" / f"Disc{d}",
                        ignore=lambda _dir, names: [n for n in names if ".bak-" in n])
    if (LIVE / LEDGER).is_file():
        shutil.copy2(LIVE / LEDGER, tmp / LEDGER)
    tmp.rename(FROZEN)
    return FROZEN


def live_digest() -> str:
    """The live folder, stat'ed and hashed (it must be the same after the run: nothing here writes it)."""
    h = hashlib.sha256()
    for p in sorted(LIVE.rglob("*")):
        if p.is_file():
            h.update(p.relative_to(LIVE).as_posix().encode() + hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()


# ---------------------------------------------------------------- the digest
_BAK = re.compile(r"^(?P<base>.+)\.bak-\d{8}-\d{6}(?:-\d+)?$")
_NSDIR = re.compile(r"(history/\d{4})-\d+")
_TIMES = re.compile(r"\b\d+(\.\d+)?\s?(s|ms|sec|seconds)\b")
_BAKNAME = re.compile(r"\.bak-\d{8}-\d{6}(-\d+)?")
_TMP = re.compile(r"ff9-prefab-[A-Za-z0-9_]+")
_PARK = re.compile(r"coastnav-disc(\d+)-\d{8}-\d{6}")


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _no(obj, keys):
    if isinstance(obj, dict):
        return {k: _no(v, keys) for k, v in obj.items() if k not in keys}
    if isinstance(obj, list):
        return [_no(v, keys) for v in obj]
    return obj


def _ledger(data: bytes) -> bytes:
    out = []
    for line in data.decode("utf-8").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            out.append(line)
            continue
        out.append(json.dumps(_no(row, {"utc"})) if isinstance(row, dict) else line)
    return "\n".join(out).encode()


def digest(d: Path) -> dict:
    """``files``: rel -> sha over every file of the draft but the pending folder (stamps taken out as the module
    docstring says); ``dirs``: every directory but the pending folder's; ``pending``: the pending folder's files."""
    files, baks, dirs, pend = {}, {}, [], {}
    for p in sorted(Path(d).rglob("*")):
        rel = p.relative_to(d).as_posix()
        crel = _NSDIR.sub(r"\1-<ns>", rel)
        if rel == "history/pending" or rel.startswith("history/pending/"):
            if p.is_file():
                pend[rel[len("history/pending/"):]] = p.stat().st_size
            continue
        if p.is_dir():
            dirs.append(crel)
            continue
        data = p.read_bytes()
        m = _BAK.match(p.name)
        if m:
            baks.setdefault(f"{Path(crel).parent.as_posix()}/{m['base']}.bak-*", []).append(_sha(data))
            continue
        if rel == "draft.json":
            meta = json.loads(data)
            data = json.dumps({"source": Path(meta["source"]).name, "discs": meta.get("discs"),
                               "manifest": {k: v[:2] for k, v in meta["manifest"].items()}}, sort_keys=True).encode()
        elif rel == "history.json":
            data = _NSDIR.sub(r"\1-<ns>", json.dumps(_no(json.loads(data), {"utc"}), sort_keys=True)).encode()
        elif p.name == LEDGER:
            data = _ledger(data)
        elif p.name == "world_manifest.json":
            data = json.dumps(_no(json.loads(data), {"at"}), sort_keys=True).encode()
        files[crel] = _sha(data)
    files.update({k: sorted(v) for k, v in baks.items()})
    return {"files": files, "dirs": dirs, "pending": pend}


def canon_text(s: str, roots) -> str:
    s = _PARK.sub(r"coastnav-disc\1-<time>", _TMP.sub("ff9-prefab-<tmp>", _BAKNAME.sub(".bak-<time>", s)))
    s = _TIMES.sub("<t>", s)
    for i, r in enumerate(roots):
        for form in {str(r), str(Path(r).resolve()), str(r).replace("\\", "/"), str(r).replace("\\", "\\\\")}:
            s = s.replace(form, f"<ROOT{i}>")
    return s


# ---------------------------------------------------------------- one side (its own process)
def _parks(kit: Path) -> set:
    return {p for d in (kit.parent / "backups", kit / "backups") if d.is_dir() for p in d.glob("coastnav-disc*-*")}


def job_env(kit: Path, tag: str) -> dict:
    """A job as the card runs it, bytecode cached (into a prefix tree under out/: nothing written into a package),
    its cache under out/ (each side its own, both cold at the start)."""
    e = dict(os.environ)
    e.pop("PYTHONDONTWRITEBYTECODE", None)
    e["PYTHONPYCACHEPREFIX"] = str(OUT / "pycache" / tag)
    e["FF9MAPKIT_DATA"] = str(OUT / "cache" / tag)
    return e


class Side:
    def __init__(self, kit: Path, tag: str):
        self.kit, self.tag = Path(kit), tag

    def job(self, argv):
        """One ``python -m ff9mapkit`` job as a card starts it: ``(rc, printed text)``."""
        r = subprocess.run([sys.executable, "-m", "ff9mapkit", "--game", str(GAME)] + [str(a) for a in argv],
                           cwd=str(self.kit), env=job_env(self.kit, self.tag), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", check=False)
        return r.returncode, r.stdout + r.stderr


def run_chain(kit: Path, tag: str, out_json: Path, *, root_name="disc1"):
    """The chain (module docstring), in this process, against this process's package; a row of results after every
    operation into ``out_json``."""
    import ff9mapkit
    assert Path(ff9mapkit.__file__).resolve().is_relative_to(Path(kit).resolve()), (ff9mapkit.__file__, kit)
    from ff9mapkit.world import draft as D
    from ff9mapkit.world import recipe as RC
    from ff9mapkit.world import sinkedit as SE
    from ff9mapkit.world import terrainedit as TR
    from ff9mapkit.world import transplantedit as TE
    assert Path(D.__file__).resolve().is_relative_to(Path(kit).resolve()), D.__file__
    side = Side(kit, tag)
    root = guard(OUT / "drafts" / root_name)
    if root.exists():
        shutil.rmtree(root)
    d = D.ensure_draft(FROZEN, game=GAME, root=root)
    reps = guard(OUT / "reports")
    reps.mkdir(parents=True, exist_ok=True)
    rows = []

    def record(op, **extra):
        g = digest(d)
        h = D.history(d)
        rows.append({"op": op, **extra, "cursor": h["cursor"], "steps": len(h["steps"]), **g})
        print(f"  [{tag}] {op:34s} cursor={h['cursor']} steps={len(h['steps'])} files={len(g['files'])} "
              f"pending={len(g['pending'])} {extra.get('rcs', '')}", flush=True)

    def run_calls(name, calls):
        """A card's calls: the first's verdict decides whether the rest run (the card's ``step``)."""
        out = []
        for k, argv in enumerate(calls):
            rep = next((Path(argv[i + 1]) for i, a in enumerate(argv) if a == "--report-json"), None)
            rc, text = side.job(argv)
            report = rep.read_text(encoding="utf-8") if rep is not None and rep.exists() else ""
            out.append({"rc": rc, "text": canon_text(text, (d, root, reps)),
                        "report": canon_text(report, (d, root, reps))})
            record(f"{name}: job {k + 1}", rcs=[rc])
            try:
                ok = json.loads(report).get("ok") if report else rc == 0
            except ValueError:
                ok = False
            if not ok:
                break
        return out

    def card(name, cells, calls, key):
        """A card's Accept: snapshot, the job(s), then the step recorded -- or taken back when the first refused."""
        for p in reps.glob("*.json"):
            p.unlink()
        D.begin_step(d, cells)
        record(f"{name}: begin")
        jobs = run_calls(name, calls)
        first = jobs[0]
        try:
            ok = json.loads(first["report"]).get("ok") if first["report"] else first["rc"] == 0
        except ValueError:
            ok = False
        if ok:
            D.commit_step(d, RC.row_for(list(key)), RC.label(RC.row_for(list(key))))
        else:
            D.abort_step(d)
        record(f"{name}: {'commit' if ok else 'abort'}", jobs=jobs)
        return ok

    def fuse_row(name, row):
        """A recipe row as Open... and an edit's put-back compose it: world-fuse on the one row."""
        D.begin_step(d, RC.row_cells(row))
        record(f"{name}: begin")
        toml = reps / "row.toml"
        toml.write_text(RC.dumps_one(dict(row)), encoding="utf-8")
        rc, text = side.job(["world-fuse", str(toml), "--mod-folder", str(d), "--allow-overwrite"])
        if rc == 0:
            new = D.commit_step(d, row, RC.label(row))
        else:
            D.abort_step(d)
            new = None
        record(f"{name}: {'commit' if rc == 0 else 'abort'}",
               jobs=[{"rc": rc, "text": canon_text(text, (d, root, reps))}])
        return new

    def put_back(e, new):
        """The steps after an edited (or deleted) one back on top, as the recipe bar does."""
        dirty = D.dirty_after(set(), e["lifted"][0], new)
        for s in e["lifted"][1:e["applied"]]:
            if not RC.replay_window(s) & dirty and D.replay(d, s):
                record(f"put back {s['label']}: replayed")
                continue
            got = fuse_row(f"put back {s['label']}", s["row"])
            if got is None:
                D.cancel_edit(d)
                record("edit: cancelled (a put-back refused)")
                return
            dirty = D.dirty_after(dirty, s, got)
        D.finish_edit(d)
        record("edit: finished")

    def chain():
        record("draft made")
        rep, rep4 = reps / "verdict.json", reps / "verdict4.json"
        sink_at = (495.116, -293.767)                    # the lanes chain's lawful sink
        card("sink card", D.all_cells(), SE.commands(d, sink_at, report=rep, report4=rep4),
             SE.command("-", sink_at, dry_run=False))
        card("carry card", [(3, 5)], [TE.command(d, (3, 5), (7, 17), rot=90, dry_run=False, report=rep)],
             TE.command("-", (3, 5), (7, 17), rot=90, dry_run=False))
        t_at = (1136.0, -380.0)                          # c25's site
        t_kw = {"op": "raise", "radius": 14.0, "amount": 4.0}
        t_row = RC.row_for(TR.command("-", t_at, dry_run=False, **t_kw))
        card("terrain card", RC.row_cells(t_row), TR.commands(d, t_at, report=rep, report4=rep4, **t_kw),
             TR.command("-", t_at, dry_run=False, **t_kw))
        D.undo(d)
        record("undo")
        D.undo(d)
        record("undo")
        D.redo(d)
        record("redo")
        D.begin_step(d, D.all_cells())                   # a verb that died half way: three kinds of write
        record("half write: begin")
        files = D._cell_files(d, D.all_cells(), D.draft_discs(d))
        terr = sorted(r for r in files if r.endswith("Terrain.ff9mesh") and "/Disc1/" in r)
        p = d / terr[len(terr) // 2]
        p.write_bytes(p.read_bytes() + b"half")
        (d / terr[len(terr) // 3]).unlink()
        new = d / "FF9_Data/WorldMap/Disc1/0_1/r0/Block[5][0] Sea1.ff9mesh"
        new.parent.mkdir(parents=True, exist_ok=True)
        new.write_bytes(b"F9WM half a sea")
        record("half write: written")
        D.abort_step(d)
        record("half write: abort")
        card("sink card, nowhere", D.all_cells(), SE.commands(d, (100.0, -100.0), report=rep, report4=rep4),
             SE.command("-", (100.0, -100.0), dry_run=False))
        fuse_row("hill row", {"table": "hill", "center": [80.0, -472.0]})
        fuse_row("carry row", RC.row_for(TE.command("-", (4, 5), (7, 17), rot=180, dry_run=False)))
        fuse_row("terrain row", RC.row_for(TR.command("-", (1100.0, -420.0), dry_run=False, op="lower", radius=10.0,
                                                      amount=2.0)))
        steps = D.history(d)["steps"]
        k = next((i for i, s in enumerate(steps) if s["row"].get("table") == "transplant"), None)
        if k is not None:                                # the carry card's step edited: turned 270, the rest put back
            e = D.begin_edit(d, k)
            record("edit carry: open")
            if card("edit carry: the new shape", [(3, 5)],
                    [TE.command(d, (3, 5), (7, 17), rot=270, dry_run=False, report=rep)],
                    TE.command("-", (3, 5), (7, 17), rot=270, dry_run=False)):
                put_back(e, D.history(d)["steps"][k])
            else:
                D.cancel_edit(d)
                record("edit carry: cancelled (the new shape refused)")
        steps = D.history(d)["steps"]
        if len(steps) >= 2:                              # the first step deleted, the rest put back
            e = D.begin_edit(d, 0)
            record("delete step 1: open")
            put_back(e, None)
        if D.history(d)["cursor"]:
            D.begin_edit(d, 0)
            record("cancel: open")
            D.cancel_edit(d)
            record("cancel: cancelled")
        while D.history(d)["cursor"]:
            D.undo(d)
            record("undo all")
        while D.history(d)["cursor"] < len(D.history(d)["steps"]):
            D.redo(d)
            record("redo all")

    try:
        chain()
    except Exception as err:  # noqa: BLE001     (a side that dies is a difference: its rows end there)
        rows.append({"op": f"<died: {type(err).__name__}: {err}>", "cursor": -1, "steps": -1, "files": {},
                     "dirs": [], "pending": {}})
        print(f"  [{tag}] DIED: {type(err).__name__}: {err}", flush=True)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps({"kit": str(Path(ff9mapkit.__file__).resolve()), "rows": rows}, indent=1),
                        encoding="utf-8")
    shutil.rmtree(root, ignore_errors=True)


def side(kit: Path, tag: str) -> dict:
    """One side in its own process: this file, run with ``kit`` first on sys.path."""
    out = OUT / f"side-{tag}.json"
    out.unlink(missing_ok=True)
    parks0 = _parks(kit)
    env = dict(os.environ)
    env["PYTHONPATH"] = str(kit)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    try:
        subprocess.run([sys.executable, str(Path(__file__).resolve()), "--side", str(kit), tag, str(out)], env=env,
                       check=False)
    finally:
        for p in _parks(kit) - parks0:
            shutil.rmtree(p, ignore_errors=True)
    return json.loads(out.read_text(encoding="utf-8"))


def compare(old: dict, new: dict) -> list:
    res = []
    for o, n in zip(old["rows"], new["rows"]):
        files = sorted(k for k in set(o["files"]) | set(n["files"]) if o["files"].get(k) != n["files"].get(k))
        jobs = o.get("jobs") != n.get("jobs")
        res.append({"op": o["op"], "same_op": o["op"] == n["op"], "equal": not files and not jobs and
                    o["op"] == n["op"] and o["cursor"] == n["cursor"] and o["steps"] == n["steps"],
                    "files_differ": files[:12], "n_files_differ": len(files), "jobs_differ": jobs,
                    "files": len(o["files"]), "cursor": n["cursor"],
                    "dirs_only_old": len(set(o["dirs"]) - set(n["dirs"])),
                    "dirs_only_new": len(set(n["dirs"]) - set(o["dirs"])),
                    "pending_old": len(o["pending"]), "pending_new": len(n["pending"]),
                    "pack_new": "before.pack" in n["pending"]})
    if len(old["rows"]) != len(new["rows"]):
        res.append({"op": "<row count>", "equal": False, "old": len(old["rows"]), "new": len(new["rows"])})
    return res


def report(cmp_: list, extra: dict) -> bool:
    allq = all(r["equal"] for r in cmp_)
    for r in cmp_:
        if r["op"] == "<row count>":
            print(f"ROW COUNT DIFFERS old {r['old']} new {r['new']}")
            continue
        print(f"{r['op']:36s} {'EQUAL' if r['equal'] else 'DIFFER'} files={r['files']} cursor={r['cursor']} "
              f"pending old/new={r['pending_old']}/{r['pending_new']}{' (pack)' if r['pack_new'] else ''} "
              f"empty-dirs old-only={r['dirs_only_old']} new-only={r['dirs_only_new']} "
              f"{r['files_differ'][:3] if r['files_differ'] else ''}{' JOBS' if r['jobs_differ'] else ''}")
    (OUT / "result.json").write_text(json.dumps({"base": BASE, **extra, "all_equal": allq, "ops": cmp_}, indent=1),
                                     encoding="utf-8")
    print(f"ALL EQUAL: {allq} over {len(cmp_)} operations   {extra}")
    return allq


def broken_kit() -> Path:
    rel, old, new = BREAK
    root = guard(OUT / "broken" / "ff9mapkit")
    if root.exists():
        shutil.rmtree(root)
    shutil.copytree(NEW_KIT / "ff9mapkit", root / "ff9mapkit", ignore=shutil.ignore_patterns("__pycache__"))
    f = root / "ff9mapkit" / rel
    src = f.read_bytes()
    assert src.count(old.encode()) == 1, src.count(old.encode())
    f.write_bytes(src.replace(old.encode(), new.encode()))
    return root


# ---------------------------------------------------------------- timing (each side its own process, back to back)
def run_timing(kit: Path, tag: str, out_json: Path, reps: int):
    """begin/commit/abort over all 480 cells and over one cell on a warm draft (every file read once first, as the
    3D view's first draw does, and last written a minute before), a cold abort (a draft copied this instant: every
    file young, so every image is read back), and a sink Accept's share (begin + its two jobs + commit)."""
    import ff9mapkit
    assert Path(ff9mapkit.__file__).resolve().is_relative_to(Path(kit).resolve()), ff9mapkit.__file__
    from ff9mapkit.world import draft as D
    from ff9mapkit.world import sinkedit as SE
    side = Side(kit, tag)
    root = guard(OUT / "timing" / tag)
    if root.exists():
        shutil.rmtree(root)
    res = {"kit": str(Path(ff9mapkit.__file__).resolve())}

    def fresh():
        if root.exists():
            shutil.rmtree(root)
        return D.ensure_draft(FROZEN, game=GAME, root=root)

    def warm(d, age=True):
        t = time.perf_counter()
        for p in D._cell_files(d, D.all_cells(), D.draft_discs(d)).values():
            p.read_bytes()
        if age:
            then = time.time_ns() - 60 * 10 ** 9
            for p in (d / "FF9_Data").rglob("*"):
                if p.is_file():
                    os.utime(p, ns=(then, then))
        return time.perf_counter() - t

    def timed(fn):
        t = time.perf_counter()
        fn()
        return time.perf_counter() - t

    d = fresh()
    res["files"] = len(D._cell_files(d, D.all_cells(), D.draft_discs(d)))
    res["cold_read"] = round(warm(d, age=False), 3)
    res["abort_young"] = []                          # every file young (racy): every image read back and rewritten
    for _ in range(2):
        for p in (d / "FF9_Data").rglob("*"):
            if p.is_file():
                os.utime(p, None)                    # (written this instant, as a draft just copied)
        D.begin_step(d, D.all_cells())
        res["abort_young"].append(round(timed(lambda: D.abort_step(d)), 3))
    d = fresh()                                      # (the abort above rewrote every file: a fresh, warm draft)
    warm(d)
    probe = min(r for r in D._cell_files(d, D.all_cells(), D.draft_discs(d)) if r.endswith("Terrain.ff9mesh"))
    cell = D._parse_rel(probe)[1]
    for name, cells in (("all", D.all_cells()), ("one", [cell])):
        b, c, a = [], [], []
        for i in range(reps):
            p = d / probe
            b.append(timed(lambda cells=cells: D.begin_step(d, cells)))
            data = p.read_bytes()
            p.write_bytes(data[:-1] + bytes([data[-1] ^ 0xFF]))       # a sink-sized write: one cell's Terrain
            c.append(timed(lambda name=name: D.commit_step(d, {"perf": name}, f"perf {name}")))
            then = time.time_ns() - 60 * 10 ** 9
            os.utime(p, ns=(then, then))             # (old again: the next begin trusts its stat, as in use)
        for i in range(reps):
            p = d / probe
            D.begin_step(d, cells)
            p.write_bytes(p.read_bytes() + b"x")
            a.append(timed(lambda: D.abort_step(d)))
            then = time.time_ns() - 60 * 10 ** 9
            os.utime(p, ns=(then, then))
        res[name] = {"begin": [round(x, 4) for x in b], "commit": [round(x, 4) for x in c],
                     "abort": [round(x, 4) for x in a]}
        print(f"  [{tag}] {name}: begin {min(b):.4f} commit {min(c):.4f} abort {min(a):.4f}", flush=True)
    # a sink Accept, as the card runs it: begin(all), the two jobs, commit
    d = fresh()
    warm(d)
    side.job(["world-sink", "--help"])               # (the job's bytecode cached, as on the user's machine)
    at = (495.116, -293.767)
    rep, rep4 = OUT / "timing" / f"{tag}-v.json", OUT / "timing" / f"{tag}-v4.json"
    acc = {}
    acc["begin"] = timed(lambda: D.begin_step(d, D.all_cells()))
    for k, argv in enumerate(SE.commands(d, at, report=rep, report4=rep4), 1):
        t = time.perf_counter()
        rc, _text = side.job(argv)
        acc[f"call{k}"] = time.perf_counter() - t
        acc[f"rc{k}"] = rc
    acc["commit"] = timed(lambda: D.commit_step(d, {"perf": "sink"}, "perf sink"))
    acc["total"] = acc["begin"] + acc["call1"] + acc["call2"] + acc["commit"]
    acc["snapshot_share"] = (acc["begin"] + acc["commit"]) / acc["total"]
    res["sink_accept"] = {k: round(v, 3) if isinstance(v, float) else v for k, v in acc.items()}
    print(f"  [{tag}] sink accept {res['sink_accept']}", flush=True)
    out_json.write_text(json.dumps(res, indent=1), encoding="utf-8")
    shutil.rmtree(root, ignore_errors=True)


def timing(rounds: int):
    old, new = old_kit(), NEW_KIT
    runs = {"old": [], "new": []}
    for r in range(rounds):                          # back to back, alternating, each a fresh process
        for tag, kit in (("old", old), ("new", new)):
            out = OUT / f"timing-{tag}-{r}.json"
            env = dict(os.environ)
            env["PYTHONPATH"] = str(kit)
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            subprocess.run([sys.executable, str(Path(__file__).resolve()), "--timing-side", str(kit), tag, str(out),
                            "5"], env=env, check=True)
            runs[tag].append(json.loads(out.read_text(encoding="utf-8")))
    summary = {}
    for tag, rs in runs.items():
        s = {"files": rs[0]["files"], "cold_read": min(x["cold_read"] for x in rs),
             "abort_young": min(min(x["abort_young"]) for x in rs)}
        for name in ("all", "one"):
            for op in ("begin", "commit", "abort"):
                s[f"{name}.{op}"] = round(min(min(x[name][op]) for x in rs), 4)
        for k in ("begin", "call1", "call2", "commit", "total", "snapshot_share"):
            s[f"sink.{k}"] = round(min(x["sink_accept"][k] for x in rs), 3)
        s["sink.rcs"] = sorted({(x["sink_accept"]["rc1"], x["sink_accept"]["rc2"]) for x in rs})
        summary[tag] = s
    (OUT / "timing.json").write_text(json.dumps({"rounds": rounds, "summary": summary, "runs": runs}, indent=1),
                                     encoding="utf-8")
    for k in summary["old"]:
        print(f"{k:22s} old {summary['old'][k]!s:>14s}   new {summary['new'][k]!s:>14s}")


# ---------------------------------------------------------------- CROSS-VERSION: a pending step handed between packages
#: The pending folder is the one thing on disk this lane changes, and a draft outlives the kit that wrote it (drafts
#: live in a checkout's cache whatever branch it holds; a merge can be reverted). Each side its own process
#: (``ff9mapkit.__file__`` asserted), on copies of one draft of the frozen source:
#:   BACKWARD   the OLD package leaves each pending state of XV_BACKWARD; the draft is copied twice, the OLD package
#:              finishes one and the NEW the other: every file and directory, each op's exception and the world after
#:              each op must be the same, and the world back as it was before the step.
#:   DOWNGRADE  the NEW package commits a whole-map step, then leaves a whole-map (packed) step pending in each shape
#:              of XV_DOWNGRADE; the OLD package then runs every entry that finishes a pending step first
#:              (XV_OLD_OPS): each must REFUSE and leave every file of the draft as it was -- HELD, never the step
#:              dropped with its half write left in the draft (the review's finding) -- and the NEW package then
#:              takes the step back, the world as it was before it.
#: ``--xver-break``: BACKWARD with XV_BREAK (one token: the old-format take-back's racy-clean predicate inverted) must
#: DIFFER, and DOWNGRADE with the lane's first cut (FIRST_CUT, the code the review read) must be DROPPED.
XV = OUT / "xver"
XV_ROW = {"table": "harness", "note": "xver"}
XV_BACKWARD = ["abort", "begin", "undo", "r41", "r54", "abortcut", "crash", "young", "committed"]
XV_DOWNGRADE = ["half write", "commit refused", "take-back owed"]
XV_OLD_OPS = ["abort_step", "begin_step", "undo", "redo", "begin_edit", "cancel_edit", "promote"]
XV_BREAK = ("world/draft.py", "unmoved=lambda rel, p: _unmoved(p, stat.get(rel), at))",
            "unmoved=lambda rel, p: not _unmoved(p, stat.get(rel), at))")
FIRST_CUT = "fc56074a"


class XvCrash(BaseException):
    """The process dying mid-commit: no handler runs."""


def _archive(rev: str, dest: Path) -> Path:
    if not (dest / "ff9mapkit" / "__init__.py").exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        tar = dest.parent / f"{rev}.tar"
        with open(tar, "wb") as f:
            subprocess.run(["git", "-C", str(WT), "archive", rev, "ff9mapkit/ff9mapkit"], stdout=f, check=True)
        subprocess.run(["tar", "-xf", str(tar), "-C", str(dest.parent)], check=True)
        tar.unlink()
    return dest


def _xv_load(kit: Path):
    import ff9mapkit
    assert Path(ff9mapkit.__file__).resolve().is_relative_to(Path(kit).resolve()), (ff9mapkit.__file__, kit)
    from ff9mapkit.world import draft as D
    assert Path(D.__file__).resolve().is_relative_to(Path(kit).resolve()), D.__file__
    return D


def _xv_world(d: Path) -> dict:
    """The world files and the ledger: what a step writes."""
    out = {p.relative_to(d).as_posix(): _sha(p.read_bytes()) for p in sorted((d / "FF9_Data").rglob("*"))
           if p.is_file()}
    led = d / LEDGER
    out[LEDGER] = _sha(led.read_bytes()) if led.is_file() else None
    return out


def _xv_tree(d: Path) -> dict:
    """Every file (by content) and directory of the draft, the pending folder and the history included."""
    files, dirs = {}, []
    for p in sorted(Path(d).rglob("*")):
        rel = p.relative_to(d).as_posix()
        if p.is_dir():
            dirs.append(rel)
        else:
            files[rel] = _sha(p.read_bytes())
    return {"files": files, "dirs": dirs}


def _xv_writes(d: Path, D, tag: str) -> dict:
    """A whole-map step's writes on real files: every 9th (A) or 5th (half) disc-1 Terrain and its disc-4 twin, an
    Object deleted, a Donor.txt sidecar rewritten, a Sea1 added where a cell has none."""
    files = D._cell_files(d, D.all_cells(), D.draft_discs(d))
    terr = sorted(r for r in files if "/Disc1/" in r and r.endswith(" Terrain.ff9mesh"))
    objs = sorted(r for r in files if "/Disc1/" in r and r.endswith(" Object.ff9mesh"))
    donors = sorted(r for r in files if "/Disc1/" in r and r.endswith(" Donor.txt"))
    start, stride = {"A": (0, 9), "half": (1, 5)}[tag]
    w = {}
    for r in terr[start::stride]:
        w[r] = (d / r).read_bytes() + f" edit {tag}".encode()
        r4 = r.replace("/Disc1/", "/Disc4/", 1)
        if r4 in files:
            w[r4] = (d / r4).read_bytes() + f" edit4 {tag}".encode()
    if objs:
        w[objs[(start * 7 + 3) % len(objs)]] = None
    if donors:
        r = donors[(start * 5 + 2) % len(donors)]
        w[r] = (d / r).read_bytes() + f"\n# {tag}".encode()
    for r in terr[start + 1:]:
        sea = r.replace(" Terrain.ff9mesh", " Sea1.ff9mesh")
        if sea not in files and sea not in w:
            w[sea] = f"F9WM a new sea {tag}".encode()
            break
    return w


def _xv_write(d: Path, D, tag: str) -> None:
    for rel, data in sorted(_xv_writes(d, D, tag).items()):
        p = d / rel
        if data is None:
            p.unlink()
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
    with open(d / LEDGER, "a", encoding="utf-8", newline="\n") as f:   # a verb ledgers what it wrote
        f.write(json.dumps({"pipeline": "harness", "label": tag}) + "\n")


def _xv_patch(obj, name, new):
    old = getattr(obj, name)
    setattr(obj, name, new)
    return lambda: setattr(obj, name, old)


def _xv_fail(D, d: Path, how: set) -> list:
    """Patches making the next history call fail as ``how`` says: ``history`` (its write refused), ``back`` (the
    rename back to pending refused), ``restore2`` (the disk refuses world writes after two), ``restore`` (a take-back's
    restore refused before it writes), ``crash`` (the process dies at the commit's rename). The undo list back."""
    P = type(Path(d))
    undo = []
    real_retry = D._retry
    undo.append(_xv_patch(D, "_retry", lambda fn, **k: real_retry(fn, wait=0)))
    if "history" in how:
        def refused(*a, **k):
            raise PermissionError(13, "history write refused (harness)")
        undo.append(_xv_patch(D, "_write_history", refused))
    if "back" in how:
        real_rn = P.rename

        def rn(self, target, _real=real_rn):
            if Path(target).name == "pending":
                raise PermissionError(13, "rename back refused (harness)")
            return _real(self, target)
        undo.append(_xv_patch(P, "rename", rn))
    if "crash" in how:
        def rn2(self, target):
            raise XvCrash("died at the rename")
        undo.append(_xv_patch(P, "rename", rn2))
    if "restore2" in how:
        real_wb, n = P.write_bytes, {"k": 0}

        def wb(self, data, _real=real_wb):
            if str(self).startswith(str(d / "FF9_Data")):
                n["k"] += 1
                if n["k"] > 2:                          # two files written back, then the disk refuses
                    raise PermissionError(13, "refused write (harness)")
            return _real(self, data)
        undo.append(_xv_patch(P, "write_bytes", wb))
    if "restore" in how:
        def rs(*a, **k):
            raise PermissionError(32, "in use (harness)")
        undo.append(_xv_patch(D, "_restore", rs))
    return undo


def _xv_run(fn):
    try:
        fn()
    except BaseException as e:  # noqa: BLE001     (a crash is the scenario's own)
        return f"{type(e).__name__}: {e}"
    return None


def xv_side(kit: Path, verb: str, scenario: str, d: Path, out_json: Path) -> None:
    D = _xv_load(kit)
    d = guard(Path(d))
    res = {"kit": str(Path(D.__file__).resolve())}
    clean = lambda s: s and s.replace(str(d), "<D>").replace(str(d).replace("\\", "/"), "<D>")   # noqa: E731
    if verb == "old-prep":                           # BACKWARD: the OLD package leaves ``scenario``
        sc = scenario
        if sc == "young":                            # every file written this instant: no stat is trusted
            for p in (d / "FF9_Data").rglob("*"):
                if p.is_file():
                    os.utime(p, None)
        res["expect"] = _xv_world(d)
        if sc in ("undo", "committed"):
            D.begin_step(d, D.all_cells())
            _xv_write(d, D, "A")
            D.commit_step(d, XV_ROW, "A")
            if sc == "undo":
                D.begin_step(d, D.all_cells())
                _xv_write(d, D, "half")
        else:
            D.begin_step(d, D.all_cells())
            _xv_write(d, D, "half" if sc in ("abort", "begin", "abortcut", "young") else "A")
            how = {"r41": {"history"}, "r54": {"history", "back", "restore2"}, "abortcut": {"restore2"},
                   "crash": {"crash"}}.get(sc, set())
            undo = _xv_fail(D, d, how) if how else []
            try:
                if sc in ("r41", "r54", "crash"):
                    res["prep_exc"] = _xv_run(lambda: D.commit_step(d, XV_ROW, "A"))
                elif sc == "abortcut":
                    res["prep_exc"] = _xv_run(lambda: D.abort_step(d))
            finally:
                for u in reversed(undo):
                    u()
        res["left"] = sorted(p.relative_to(d).as_posix() for p in (d / "history").rglob("*")
                             if p.is_file() and "/FF9_Data/" not in p.as_posix())
    elif verb == "finish":                           # BACKWARD: a package finishes it
        ops = {"begin": [("begin_step one cell (F2)", lambda: D.begin_step(d, [(0, 5)])),
                         ("abort_step", lambda: D.abort_step(d))],
               "undo": [("undo (F2 first)", lambda: D.undo(d))],
               "committed": [("undo", lambda: D.undo(d)), ("redo", lambda: D.redo(d)), ("undo", lambda: D.undo(d))]}
        res["ops"] = []
        for name, fn in ops.get(scenario, [("abort_step", lambda: D.abort_step(d)),
                                           ("begin_step all, abort_step", lambda: (D.begin_step(d, D.all_cells()),
                                                                                   D.abort_step(d)))]):
            exc = clean(_xv_run(fn))
            res["ops"].append({"op": name, "exc": exc, "world": _xv_world(d), "cursor": D.history(d)["cursor"]})
        res["tree"] = _xv_tree(d)
    elif verb == "new-prep":                         # DOWNGRADE: the NEW package leaves a packed step pending
        D.begin_step(d, D.all_cells())
        _xv_write(d, D, "A")
        D.commit_step(d, XV_ROW, "A")
        res["expect"] = _xv_world(d)
        D.begin_step(d, D.all_cells())
        res["packed"] = (d / "history" / "pending" / "before.pack").is_file()
        _xv_write(d, D, "half")
        how = {"commit refused": {"history"}, "take-back owed": {"history", "back", "restore"}}.get(scenario, set())
        if how:
            undo = _xv_fail(D, d, how)
            try:
                res["prep_exc"] = _xv_run(lambda: D.commit_step(d, XV_ROW, "half"))
            finally:
                for u in reversed(undo):
                    u()
        res["left"] = sorted(p.relative_to(d).as_posix() for p in (d / "history").rglob("*")
                             if p.is_file() and "/FF9_Data/" not in p.as_posix())
        res["half"] = _xv_world(d)
    elif verb == "old-ops":                          # DOWNGRADE: the OLD package meets it
        ops = {"abort_step": lambda: D.abort_step(d), "begin_step": lambda: D.begin_step(d, [(0, 5)]),
               "undo": lambda: D.undo(d), "redo": lambda: D.redo(d), "begin_edit": lambda: D.begin_edit(d, 0),
               "cancel_edit": lambda: D.cancel_edit(d),
               "promote": lambda: D.promote(d, game=XV / "no-game", log=lambda *a: None)}
        res["ops"] = []
        for name in XV_OLD_OPS:
            t0 = _xv_tree(d)
            exc = clean(_xv_run(ops[name]))
            t1 = _xv_tree(d)
            res["ops"].append({"op": name, "exc": exc, "held": exc is not None and t0 == t1,
                               "changed": sorted(k for k in set(t0["files"]) | set(t1["files"])
                                                 if t0["files"].get(k) != t1["files"].get(k))[:6]})
        res["world"] = _xv_world(d)
    elif verb == "new-finish":                       # DOWNGRADE: the NEW package takes it back
        res["exc"] = clean(_xv_run(lambda: D.abort_step(d)))
        res["world"] = _xv_world(d)
        res["history"] = sorted(p.name for p in (d / "history").iterdir())
    Path(out_json).write_text(json.dumps(res, indent=1), encoding="utf-8")


def _xv_call(kit: Path, verb: str, scenario: str, d: Path, tag: str) -> dict:
    out = XV / "sides" / f"{re.sub(r'[^a-z0-9]+', '-', scenario)}-{verb}-{tag}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.unlink(missing_ok=True)
    env = dict(os.environ, PYTHONPATH=str(kit), PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--xv-side", str(kit), verb, scenario, str(d),
                        str(out)], env=env, capture_output=True, text=True, check=False)
    if r.returncode != 0 or not out.is_file():       # (a side that dies is a difference, said as such)
        return {"died": (r.stdout + r.stderr)[-2000:]}
    return json.loads(out.read_text(encoding="utf-8"))


def _xv_seed() -> Path:
    """One draft of the frozen source (made by the OLD package), every world file last written an hour ago."""
    root = guard(XV / "seed")
    d = root / f"{FROZEN.name}.draft"
    if not (d / "draft.json").is_file():
        if root.exists():
            shutil.rmtree(root)
        env = dict(os.environ, PYTHONPATH=str(old_kit()), PYTHONDONTWRITEBYTECODE="1")
        subprocess.run([sys.executable, "-c", "import sys; from pathlib import Path; "
                        "from ff9mapkit.world import draft as D; "
                        f"D.ensure_draft(Path(r'{FROZEN}'), game=Path(r'{GAME}'), root=Path(r'{root}'))"],
                       env=env, check=True)
        then = time.time_ns() - 3600 * 10 ** 9
        for p in (d / "FF9_Data").rglob("*"):
            if p.is_file():
                os.utime(p, ns=(then, then))
    return d


def xver(new: Path, first_cut: bool = False) -> dict:
    """BACKWARD and DOWNGRADE (above), ``new`` as the new package; their verdicts."""
    old = old_kit()
    seed = _xv_seed()
    print(f"seed {seed}: {len(_xv_world(seed)) - 1} world files   old={old}   new={new}", flush=True)
    verdicts = {}
    for sc in XV_BACKWARD:
        base = guard(XV / "backward" / sc)
        if base.exists():
            shutil.rmtree(base)
        prep = base / "prep" / seed.name
        shutil.copytree(seed, prep)
        p = _xv_call(old, "old-prep", sc, prep, "old")
        res = {}
        for tag, kit in (("old", old), ("new", new)):
            d = base / tag / seed.name
            shutil.copytree(prep, d)
            res[tag] = _xv_call(kit, "finish", sc, d, tag)
        a, b = res["old"], res["new"]
        if "died" in p or "died" in a or "died" in b:
            verdicts[f"backward {sc}"] = False
            print(f"backward {sc:10s} DIED {p.get('died') or a.get('died') or b.get('died')}")
            continue
        files = sorted(k for k in set(a["tree"]["files"]) | set(b["tree"]["files"])
                       if a["tree"]["files"].get(k) != b["tree"]["files"].get(k))
        dirs = sorted(set(a["tree"]["dirs"]) ^ set(b["tree"]["dirs"]))
        ops = [(x["op"], x["exc"], x["world"] == y["world"], x["cursor"] == y["cursor"], y["exc"])
               for x, y in zip(a["ops"], b["ops"])]
        same = not files and not dirs and len(a["ops"]) == len(b["ops"]) and all(
            o[1] == o[4] and o[2] and o[3] for o in ops)
        back = {t: res[t]["ops"][-1]["world"] == p["expect"] for t in res}
        verdicts[f"backward {sc}"] = same and back["old"] and back["new"]
        print(f"backward {sc:10s} {'EQUAL' if same else 'DIFFER'}  back as before the step old/new="
              f"{back['old']}/{back['new']}  prep_exc={p.get('prep_exc')!r}  left="
              f"{[x for x in p['left'] if '/before/' not in x and '/after/' not in x]}", flush=True)
        print(f"                    ops={[(o[0], o[1]) for o in ops]}"
              + (f" new_exc={[o[4] for o in ops]}" if any(o[1] != o[4] for o in ops) else "")
              + (f" files differ {len(files)} {files[:3]} dirs differ {len(dirs)} {dirs[:3]}" if not same else ""),
              flush=True)
    for shape in XV_DOWNGRADE:
        base = guard(XV / "downgrade" / re.sub(r"[^a-z0-9]+", "-", shape))
        if base.exists():
            shutil.rmtree(base)
        d = base / seed.name
        shutil.copytree(seed, d)
        p = _xv_call(new, "new-prep", shape, d, "new")
        o = _xv_call(old, "old-ops", shape, d, "old") if "died" not in p else p
        n = _xv_call(new, "new-finish", shape, d, "new") if "died" not in o else o
        if "died" in n:
            verdicts[f"downgrade {shape}"] = False
            print(f"downgrade {shape:15s} DIED {n['died']}")
            continue
        held = all(x["held"] for x in o["ops"])
        left = sorted(k for k in set(p["expect"]) | set(o["world"]) if p["expect"].get(k) != o["world"].get(k))
        back = n["world"] == p["expect"]
        verdicts[f"downgrade {shape}"] = held and back
        print(f"downgrade {shape:15s} {'HELD' if held else 'DROPPED'} by the old package; then taken back by the "
              f"new: {back}  packed={p['packed']} prep_exc={p.get('prep_exc')!r}  left="
              f"{[x for x in p['left'] if '/before/' not in x and '/after/' not in x]}", flush=True)
        for x in o["ops"]:
            print(f"                    old {x['op']:12s} {'held' if x['held'] else 'NOT HELD'}  exc={x['exc']!r}"
                  + (f"  changed={x['changed']}" if x["changed"] else ""), flush=True)
        if not held:
            print(f"                    after the old package: {len(left)} file(s) not as before the step, the half "
                  f"write's {left[:4]}", flush=True)
    allq = all(verdicts.values())
    print(f"XVER: {'ALL HELD AND EQUAL' if allq else 'NOT ALL'}  {verdicts}", flush=True)
    return {"old_kit": str(old), "new_kit": str(new), "first_cut": first_cut, "all": allq, "verdicts": verdicts}


def xver_break() -> dict:
    """XV_BREAK in a copy of the new package (BACKWARD must DIFFER), and the lane's first cut as the new package
    (DOWNGRADE must be DROPPED): the cross-version checks can fail."""
    rel, a, b = XV_BREAK
    broken = guard(XV / "broken" / "ff9mapkit")
    if broken.exists():
        shutil.rmtree(broken)
    shutil.copytree(NEW_KIT / "ff9mapkit", broken / "ff9mapkit", ignore=shutil.ignore_patterns("__pycache__"))
    f = broken / "ff9mapkit" / rel
    src = f.read_bytes()
    assert src.count(a.encode()) == 1, src.count(a.encode())
    f.write_bytes(src.replace(a.encode(), b.encode()))
    print(f"XV_BREAK {a!r} -> {b!r}", flush=True)
    r1 = xver(broken)
    back = {k: v for k, v in r1["verdicts"].items() if k.startswith("backward")}
    print(f"XV_BREAK: {'CAUGHT' if not all(back.values()) else 'MISSED'}  "
          f"({sum(not v for v in back.values())} of {len(back)} backward scenarios DIFFER)", flush=True)
    first = _archive(FIRST_CUT, XV / "firstcut" / "ff9mapkit")
    print(f"FIRST CUT {FIRST_CUT} as the new package", flush=True)
    r2 = xver(first, first_cut=True)
    down = {k: v for k, v in r2["verdicts"].items() if k.startswith("downgrade")}
    print(f"FIRST CUT: {'CAUGHT' if not any(down.values()) else 'MISSED'}  "
          f"({sum(not v for v in down.values())} of {len(down)} downgrade shapes DROPPED)", flush=True)
    shutil.rmtree(XV / "broken", ignore_errors=True)
    return {"xv_break": {"break": XV_BREAK, "caught": not all(back.values()), **r1},
            "first_cut": {"rev": FIRST_CUT, "caught": not any(down.values()), **r2}}


def main():
    args = sys.argv[1:]
    if args[:1] == ["--side"]:
        return run_chain(Path(args[1]), args[2], Path(args[3]))
    if args[:1] == ["--xv-side"]:
        return xv_side(Path(args[1]), args[2], args[3], Path(args[4]), Path(args[5]))
    if args[:1] == ["--timing-side"]:
        return run_timing(Path(args[1]), args[2], Path(args[3]), int(args[4]))
    OUT.mkdir(parents=True, exist_ok=True)
    freeze()
    if args[:1] == ["--timing"]:
        return timing(int(args[1]) if len(args) > 1 else 3)
    if args == ["--xver"]:
        live0 = live_digest()
        r = xver(NEW_KIT)
        r["live_folder_unchanged"] = live_digest() == live0
        (OUT / "xver.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
        print(f"live folder unchanged: {r['live_folder_unchanged']}")
        return
    if args == ["--xver-break"]:
        r = xver_break()
        (OUT / "xver-break.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
        return
    if args == ["--compare"]:
        d = json.loads((OUT / "sides.json").read_text(encoding="utf-8"))
        live = d.get("live_folder_unchanged")
        return report(compare(d["old"], d["new"]), {"old_kit": d["old"]["kit"], "new_kit": d["new"]["kit"],
                                                    "live_folder_unchanged": live})
    if args == ["--break"]:
        d = json.loads((OUT / "sides.json").read_text(encoding="utf-8"))
        got = side(broken_kit(), "broken")
        cmp_ = compare(d["old"], got)
        caught = not all(r["equal"] for r in cmp_)
        (OUT / "break.json").write_text(json.dumps({"break": BREAK, "caught": caught, "ops": cmp_}, indent=1),
                                        encoding="utf-8")
        for r in cmp_:
            if not r["equal"]:
                print(f"  {r['op']:36s} DIFFER {r.get('files_differ', [])[:3]}")
        print(f"BREAK {BREAK[1]!r} -> {BREAK[2]!r}: {'CAUGHT' if caught else 'MISSED'}")
        shutil.rmtree(OUT / "broken", ignore_errors=True)
        return
    live0 = live_digest()
    old = side(old_kit(), "old")
    new = side(NEW_KIT, "new")
    live1 = live_digest()
    (OUT / "sides.json").write_text(json.dumps({"old": old, "new": new, "live_folder_unchanged": live0 == live1},
                                               indent=1), encoding="utf-8")
    report(compare(old, new), {"old_kit": old["kit"], "new_kit": new["kit"], "live_folder_unchanged": live0 == live1})


if __name__ == "__main__":
    main()

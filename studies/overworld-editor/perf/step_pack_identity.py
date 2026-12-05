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

    py studies/overworld-editor/perf/step_pack_identity.py                -> out/perf/steppack/result.json
    py studies/overworld-editor/perf/step_pack_identity.py --compare      (re-judge the last run's sides.json)
    py studies/overworld-editor/perf/step_pack_identity.py --break        (the BREAK mutant must DIFFER)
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


def main():
    args = sys.argv[1:]
    if args[:1] == ["--side"]:
        return run_chain(Path(args[1]), args[2], Path(args[3]))
    if args[:1] == ["--timing-side"]:
        return run_timing(Path(args[1]), args[2], Path(args[3]), int(args[4]))
    OUT.mkdir(parents=True, exist_ok=True)
    freeze()
    if args[:1] == ["--timing"]:
        return timing(int(args[1]) if len(args) > 1 else 3)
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

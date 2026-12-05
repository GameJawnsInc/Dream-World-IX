"""S1, THE STOCK CACHE, held to the code before it (d81349fd) on the real install: every answer, every job, every byte.

The old package is ``git archive d81349fd ff9mapkit/ff9mapkit`` extracted under out/perf/stock/oldpkg (with the
checkout's pyproject.toml beside it, so it runs as a checkout like this worktree's: its data and cache dirs are its
own, never the user's). Every side runs in its own process from its own kit dir, ``ff9mapkit.__file__`` asserted.
The new package runs in up to three states of its pack (``<kit>/.ff9mapkit-cache/worldstock/*.pack``):

  off   FF9MAPKIT_NO_STOCK_CACHE=1: only the decoder split is new
  cold  the pack deleted before EVERY job (each job is the bundle's own path, then writes the pack)
  warm  the pack written once and read once (Defender's first open paid) before the runs

  reads    every part of discs 1 and 4 at lods 0_1 and 0_2 -- every block of the 24x20 grid, every part name the
           bundle carries (and its capitalised spelling, and two names it never carries), each read's fingerprint
           (the BlockMesh repr, raw bytes included, plus every channel value's float64 bits) or its exception --
           and every container scan (_real_parts, list_object_blocks, list_coastal_donors both ways, block_parts,
           list_blocks; lods 0_1, 0_2 and '0_1|') by repr, under two pinned PYTHONHASHSEEDs, so a set's ORDER is
           compared too; then disc 9's refusal. old vs off/cold/warm.            -> out/perf/stock/reads.json
  jobs     every World-tab card's Check and Accept (jobs_common: the argv the card's own command() builds, at the
           recorded spots), each on a fresh copy of ONE draft snapshot, by exit code, report, stdout, stderr and
           the whole draft tree after it. old vs cold and warm.                  -> out/perf/stock/jobs.json
  census   the same jobs, warm, through a -c wrapper that runs the package's __main__ and says whether UnityPy
           was imported                                                          -> out/perf/stock/census.json
  chains   lanes_identity's three chains (blank, bigc, disc1), Accept after Accept, old vs cold and warm
                                                                                 -> out/perf/stock/chains.json
  timing   each card's Check and Accept, old vs warm, back to back, N runs, as the card runs them (a fresh
           ``python -m ff9mapkit`` from the kit dir, bytecode cached: jobs_wall.job_env), drafts warmed by one
           whole read first; and the one-time cold cost: the priming job, the first job after it, a warm one
                                                                                 -> out/perf/stock/timing.json
  break    THE HARNESS MUST BE ABLE TO FAIL: a one-token break in a copy of the new package, warm; ``reads`` and
           one card's jobs must DIFFER from the old package                      -> out/perf/stock/breaks.json

    py studies/overworld-editor/perf/stock_cache_identity.py reads|jobs|census|chains|timing [N]|break

Nothing is written under the install or its live mod folder: drafts and reports live under out/perf/.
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
import jobs_common as J  # noqa: E402
import coastnav_common as C  # noqa: E402
from jobs_wall import job_env  # noqa: E402

BASE = "d81349fd"
OUT = C.guard(J.WT / "studies" / "overworld-editor" / "out" / "perf" / "stock")
OLD_ROOT = OUT / "oldpkg"
OLD_KIT = OLD_ROOT / "ff9mapkit"
NEW_KIT = J.KIT
SNAP = OUT / "snapshot"
SEEDS = ("0", "4242")
CARDS = ["forest", "carry", "island", "mountain", "terrain", "sink", "coast", "hill", "river"]


def old_kit() -> Path:
    if not (OLD_KIT / "ff9mapkit" / "__init__.py").exists():
        OLD_ROOT.mkdir(parents=True, exist_ok=True)
        tar = OUT / "oldpkg.tar"
        with open(tar, "wb") as f:
            subprocess.run(["git", "-C", str(J.WT), "archive", BASE, "ff9mapkit/ff9mapkit", "ff9mapkit/pyproject.toml"],
                           stdout=f, check=True)
        subprocess.run(["tar", "-xf", str(tar), "-C", str(OLD_ROOT)], check=True)
        tar.unlink()
    assert (OLD_KIT / "pyproject.toml").is_file()
    return OLD_KIT


def pack_dir(kit: Path) -> Path:
    return kit / ".ff9mapkit-cache" / "worldstock"


def packs(kit: Path) -> list:
    d = pack_dir(kit)
    return sorted(d.glob("*.pack")) if d.is_dir() else []


def env_for(state: str, *, seed=None, timing=False) -> dict:
    """``state``: old | off | cold | warm. Every run gets the card's own environment (jobs_wall.job_env: bytecode
    written to a prefix tree under out/perf/jobs, never into either package), so a job does not compile the
    package each time; ``timing`` is kept for the call sites that say so."""
    e = job_env()
    e.pop("FF9MAPKIT_DATA", None)
    e.pop("FF9MAPKIT_NO_STOCK_CACHE", None)
    if state == "off":
        e["FF9MAPKIT_NO_STOCK_CACHE"] = "1"
    if seed is not None:
        e["PYTHONHASHSEED"] = seed
    return e


def pin(kit: Path) -> str:
    r = subprocess.run([sys.executable, "-c", "import ff9mapkit; print(ff9mapkit.__file__)"], cwd=str(kit),
                       env=env_for("old"), capture_output=True, text=True, check=True)
    got = Path(r.stdout.strip()).resolve()
    assert got.is_relative_to(kit.resolve()), (kit, got)
    return str(got)


def clear(kit: Path):
    shutil.rmtree(pack_dir(kit), ignore_errors=True)


def prime(kit: Path):
    """The pack written by the package's own slow path, then read once whole (Defender's first open)."""
    if not packs(kit):
        subprocess.run([sys.executable, "-c", "from ff9mapkit.world import extract as X; "
                        f"X._worldmap_env(1, game={str(J.GAME)!r})"], cwd=str(kit), env=env_for("warm"), check=True)
    ps = packs(kit)
    assert len(ps) == 1, ps
    ps[0].read_bytes()
    return ps[0]


def set_state(kit: Path, state: str):
    if state == "cold":
        clear(kit)
    elif state == "warm":
        prime(kit)


# ============================================================================ reads
READS = r'''
import hashlib, json, struct, sys, time
from pathlib import Path
import ff9mapkit
kit, out, game, scans_only = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4] == "1"
assert Path(ff9mapkit.__file__).resolve().is_relative_to(kit.resolve()), ff9mapkit.__file__
from ff9mapkit.world import extract as X
from ff9mapkit.world import discmirror as DM

def fp(bm):
    h = hashlib.sha256(repr(bm).encode("utf-8", "surrogatepass"))
    for ci in sorted(bm.chan_arrays):
        for row in bm.chan_arrays[ci]:
            h.update(struct.pack("<%dd" % len(row), *row))
    h.update(repr([type(s).__name__ for s in bm.submeshes]).encode())
    h.update(repr({ci: (type(v).__name__, [type(n).__name__ for n in v]) for ci, v in bm.channels.items()}).encode())
    return h.hexdigest()

def ans(fn):
    try:
        return fn()
    except Exception as e:
        return ["EXC", type(e).__name__, str(e)]

res = {"kit": ff9mapkit.__file__, "env": {}, "scans": {}, "reads": {}}
t0 = time.perf_counter()
for d in (1, 4):
    res["env"][str(d)] = type(X._worldmap_env(d, game=game)).__name__
for d in (1, 4):
    for lod in ("0_1", "0_2", "0_1|"):
        k = f"{d}|{lod}"
        res["scans"]["real_parts|" + k] = ans(lambda: repr(DM._real_parts(d, lod, game=game)))
        res["scans"]["objects|" + k] = ans(lambda: repr(X.list_object_blocks(disc=d, lod=lod, game=game)))
        res["scans"]["blocks|" + k] = ans(lambda: repr(X.list_blocks(disc=d, lod=lod, game=game)))
        res["scans"]["parts|" + k] = ans(lambda: repr(X.block_parts(disc=d, lod=lod, game=game)))
        for beach in (True, False):
            res["scans"][f"donors{int(beach)}|" + k] = ans(lambda: repr(X.list_coastal_donors(
                disc=d, lod=lod, game=game, beach_only=beach)))
if not scans_only:
    names = set()
    for d in (1, 4):
        for lod in ("0_1", "0_2"):
            for ps in X.block_parts(disc=d, lod=lod, game=game).values():
                names |= set(ps)
    names = sorted(names) + ["Terrain", "Sea4F", "sea", "riverjoints"]
    res["names"] = names
    n_ok = 0
    for d in (1, 4):
        for lod in ("0_1", "0_2"):
            for y in range(20):
                for x in range(24):
                    for part in names:
                        r = ans(lambda: fp(X.read_block(x, y, disc=d, lod=lod, part=part, game=game)))
                        n_ok += isinstance(r, str)
                        res["reads"][f"{d}|{lod}|{x}|{y}|{part}"] = r
    res["n_reads"], res["n_decoded"] = len(res["reads"]), n_ok
res["unitypy_before_disc9"] = "UnityPy" in sys.modules
res["wall"] = round(time.perf_counter() - t0, 2)
res["disc9"] = ans(lambda: repr(X._worldmap_env(9, game=game)))
out.write_text(json.dumps(res), encoding="utf-8")
'''


def run_reads(kit: Path, state: str, seed: str, scans_only: bool, tag: str) -> dict:
    out = OUT / "reads" / f"{tag}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.unlink(missing_ok=True)
    set_state(kit, state)
    t = time.perf_counter()
    r = subprocess.run([sys.executable, "-c", READS, str(kit), str(out), str(J.GAME), "1" if scans_only else "0"],
                       cwd=str(kit), env=env_for(state, seed=seed), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if not out.exists():
        raise RuntimeError(f"{tag}: {r.stderr[-3000:]}")
    got = json.loads(out.read_text(encoding="utf-8"))
    print(f"  reads {tag:24s} {time.perf_counter() - t:6.1f}s env={got['env']} reads={got.get('n_reads')} "
          f"decoded={got.get('n_decoded')} unitypy={got['unitypy_before_disc9']} packs={len(packs(kit))}", flush=True)
    return got


def cmp_reads(a: dict, b: dict) -> dict:
    keys = ("scans", "reads", "disc9", "names", "n_reads", "n_decoded")
    diff = {}
    for k in keys:
        va, vb = a.get(k), b.get(k)
        if isinstance(va, dict) and isinstance(vb, dict):
            bad = sorted(x for x in set(va) | set(vb) if va.get(x) != vb.get(x))
            if bad:
                diff[k] = bad[:20] + ([f"... {len(bad)} in all"] if len(bad) > 20 else [])
        elif va != vb:
            diff[k] = [repr(va)[:300], repr(vb)[:300]]
    return diff


def reads(kit_new=NEW_KIT, states=("off", "cold", "warm"), tag="", seeds=SEEDS):
    old = old_kit()
    res = {"base": BASE, "old_kit": pin(old), "new_kit": pin(kit_new), "runs": {}}
    for seed in seeds:
        full = seed == seeds[0]
        o = run_reads(old, "old", seed, not full, f"old-{seed}")
        for st in states:
            n = run_reads(kit_new, st, seed, not full, f"{tag}{st}-{seed}")
            d = cmp_reads(o, n)
            res["runs"][f"{st}-{seed}"] = {"equal": not d, "diff": d, "new_env": n["env"],
                                           "new_unitypy_before_disc9": n["unitypy_before_disc9"],
                                           "n_reads": n.get("n_reads"), "n_decoded": n.get("n_decoded"),
                                           "old_wall": o["wall"], "new_wall": n["wall"]}
            print(f"READS {st}-{seed}: {'EQUAL' if not d else 'DIFFER ' + json.dumps(d)[:600]}", flush=True)
    res["all_equal"] = all(r["equal"] for r in res["runs"].values())
    return res


# ============================================================================ jobs (every card's Check and Accept)
def snapshot() -> Path:
    """ONE draft of the live folder for every side and every run (the live folder can move under a long run)."""
    d = SNAP / "FF9CustomMap-world.draft"
    if not (d / "draft.json").is_file():
        from ff9mapkit.world import draft as D
        shutil.rmtree(SNAP, ignore_errors=True)
        made = D.ensure_draft(J.SOURCE, game=J.GAME, root=SNAP)
        assert made == d, made
    return d


def fresh_draft() -> Path:
    """The snapshot copied to the one path every recorded argv names (jobs_common.draft()'s)."""
    target = J.DRAFTS / "FF9CustomMap-world.draft"
    C.guard(target)
    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(snapshot(), target)
    return target


def card_jobs(verb: str, d: Path):
    """[(kind, argv)] the card runs: its Check, then its Accept's calls, with fixed report paths."""
    rep = OUT / "reports" / f"{verb}.json"
    rep4 = OUT / "reports" / f"{verb}.verdict4.json"
    rep.parent.mkdir(parents=True, exist_ok=True)
    jobs = [("check", J.check_argv(verb, d, OUT / "reports" / f"{verb}.check.json"))]
    jobs += [(f"accept{k + 1}", a) for k, a in enumerate(J.accept_argvs(verb, d, rep, rep4))]
    return jobs, [OUT / "reports" / f"{verb}.check.json", rep, rep4]


def run_job(kit: Path, argv, state: str, *, wrap=False):
    argv = [str(a) for a in argv]
    i = argv.index("-m")
    if wrap:
        code = ("import atexit, runpy, sys; atexit.register(lambda: sys.stderr.write("
                "'\\n@@UNITYPY=%s\\n' % ('UnityPy' in sys.modules))); "
                "runpy.run_module('ff9mapkit', run_name='__main__', alter_sys=True)")
        argv = [argv[0], "-c", code] + argv[i + 2:]
    t = time.perf_counter()
    r = subprocess.run(argv, cwd=str(kit), env=env_for(state), capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    return time.perf_counter() - t, r


def _text(kind: str, s: str, d: Path) -> str:
    """What differs between two runs of the SAME code taken out, as lanes_identity takes it out (a prefab's temp
    folder, a stamp's backup folder and its time, printed durations), and the draft/lane folders made placeholders."""
    import lanes_identity as L
    return L.incidental(kind, C.canon(L._TIMES.sub("<t>", s), roots=(d, OUT)))


def run_card(kit: Path, verb: str, state: str, *, wrap=False) -> list:
    import lanes_identity as L
    parks0 = L._stamp_parks(kit)
    try:
        return _run_card(kit, verb, state, wrap=wrap)
    finally:                                             # a stamp's parks hold only this scratch draft's bytes
        for p in L._stamp_parks(kit) - parks0:
            shutil.rmtree(p, ignore_errors=True)


def _run_card(kit: Path, verb: str, state: str, *, wrap=False) -> list:
    d = fresh_draft()
    jobs, reps = card_jobs(verb, d)
    rows = []
    for kind, argv in jobs:
        for p in reps:
            p.unlink(missing_ok=True)
        set_state(kit, state)
        w, r = run_job(kit, argv, state, wrap=wrap)
        rep_text = "".join(p.read_text(encoding="utf-8") if p.exists() else "" for p in reps)
        tree = C.tree_digest(d)
        row = {"kind": kind, "rc": r.returncode, "s": round(w, 2),
               "report": _text("report", rep_text, d),
               "stdout": _text("stdout", r.stdout, d),
               "stderr": _text("stdout", r.stderr.replace("\n@@UNITYPY=True\n", "").replace(
                   "\n@@UNITYPY=False\n", ""), d), "files": len(tree), "tree": tree}
        if wrap:
            row["unitypy"] = "@@UNITYPY=True" in r.stderr
        rows.append(row)
        print(f"  [{state:4s}] {verb:9s} {kind:8s} rc={r.returncode} {w:6.1f}s files={len(tree)}"
              + (f" unitypy={row['unitypy']}" if wrap else ""), flush=True)
    return rows


def cmp_rows(orows, nrows) -> list:
    out = []
    for o, n in zip(orows, nrows):
        diff = [k for k in ("rc", "report", "stdout", "stderr", "tree") if o[k] != n[k]]
        files = sorted(k for k in set(o["tree"]) | set(n["tree"]) if o["tree"].get(k) != n["tree"].get(k)) \
            if "tree" in diff else []
        out.append({"kind": o["kind"], "equal": not diff and len(orows) == len(nrows), "differs": diff,
                    "files_differ": files[:20], "rc": o["rc"], "files": o["files"], "old_s": o["s"], "new_s": n["s"]})
    return out


def jobs(kit_new=NEW_KIT, states=("cold", "warm"), verbs=CARDS):
    old = old_kit()
    src0 = C.tree_digest(J.SOURCE)
    snapshot()
    res = {"base": BASE, "old_kit": pin(old), "new_kit": pin(kit_new), "cards": {}}
    for verb in verbs:
        o = run_card(old, verb, "old")
        res["cards"][verb] = {}
        for st in states:
            n = run_card(kit_new, verb, st)
            rows = cmp_rows(o, n)
            res["cards"][verb][st] = rows
            for r in rows:
                print(f"JOBS {verb:9s} {r['kind']:8s} {st:4s} "
                      f"{'EQUAL' if r['equal'] else 'DIFFER ' + ','.join(r['differs'])} rc={r['rc']} "
                      f"files={r['files']} {r['files_differ'][:3] if r['files_differ'] else ''}", flush=True)
    res["source_unchanged"] = C.tree_digest(J.SOURCE) == src0
    res["all_equal"] = all(r["equal"] for v in res["cards"].values() for rows in v.values() for r in rows)
    return res


def census():
    snapshot()
    res = {"new_kit": pin(NEW_KIT), "cards": {}}
    for verb in CARDS:
        rows = run_card(NEW_KIT, verb, "warm", wrap=True)
        res["cards"][verb] = [{"kind": r["kind"], "rc": r["rc"], "unitypy": r["unitypy"]} for r in rows]
    res["any_unitypy"] = any(r["unitypy"] for v in res["cards"].values() for r in v)
    return res


# ============================================================================ chains (lanes_identity's three)
def chains(kit_new=NEW_KIT, states=("cold", "warm"), which=()):
    import lanes_identity as L
    old = old_kit()
    src0 = C.tree_digest(J.SOURCE)
    res = {"base": BASE, "old_kit": pin(old), "new_kit": pin(kit_new), "sides": {}}

    def side(kit, state):
        parks0 = L._stamp_parks(kit)
        try:
            return _chain_side(L, kit, state, which)
        finally:
            for p in L._stamp_parks(kit) - parks0:
                shutil.rmtree(p, ignore_errors=True)
    o = side(old, "old")
    for st in states:
        n = side(kit_new, st)
        cmp_ = L.compare(o, n)
        res["sides"][st] = cmp_
        for chain, rows in cmp_.items():
            for r in rows:
                print(f"CHAIN {st:4s} {chain:6s} {r['step']:14s} "
                      f"{'EQUAL' if r['equal'] else 'DIFFER ' + ','.join(r['differs'])} rc={r['rc']} "
                      f"files={r['files']} {r['files_differ'][:3] if r['files_differ'] else ''}", flush=True)
    res["source_unchanged"] = C.tree_digest(J.SOURCE) == src0
    res["all_equal"] = all(r["equal"] for s in res["sides"].values() for rows in s.values() for r in rows)
    return res


def _chain_side(L, kit: Path, state: str, which) -> dict:
    """lanes_identity._side, with the pack set to ``state`` before every step and this lane's own folders."""
    from ff9mapkit.world import draft as D
    out = {"kit": pin(kit), "chains": {}}
    for chain, (disc, steps) in L.chains().items():
        if which and chain not in which:
            continue
        root = OUT / "chains" / "drafts" / chain
        C.guard(root)
        if root.exists():
            shutil.rmtree(root)
        draft = D.ensure_draft(J.SOURCE, game=J.GAME, root=root, disc=disc) if disc == 9 else \
            D.ensure_draft(J.SOURCE, game=J.GAME, root=root)
        rows = []
        for step, build in steps:
            rep = OUT / "chains" / "reports" / f"{chain}-{step}.json"
            rep.parent.mkdir(parents=True, exist_ok=True)
            rep.unlink(missing_ok=True)
            argv = [sys.executable, "-m", "ff9mapkit", "--game", str(J.GAME)] + [str(a) for a in build(draft, rep)]
            set_state(kit, state)
            t = time.perf_counter()
            r = subprocess.run(argv, cwd=str(kit), env=env_for(state), capture_output=True, text=True,
                               encoding="utf-8", errors="replace")
            wall = time.perf_counter() - t
            report = rep.read_text(encoding="utf-8") if rep.exists() else ""
            tree = C.tree_digest(draft, skip=("draft.json",))
            rows.append({"step": step, "rc": r.returncode, "s": round(wall, 2),
                         "report": C.canon(report, roots=(draft, root)),
                         "stdout": C.canon(L._TIMES.sub("<t>", r.stdout), roots=(draft, root)),
                         "draft_json": L._draft_json(draft / "draft.json"),
                         "files": len(tree), "tree": tree})
            print(f"  [{state:4s}] {chain:6s} {step:14s} rc={r.returncode} {wall:6.1f}s files={len(tree)}", flush=True)
        out["chains"][chain] = rows
        shutil.rmtree(root, ignore_errors=True)
    return out


# ============================================================================ timing
def warm_read(d: Path):
    for p in d.rglob("*"):
        if p.is_file():
            p.read_bytes()


def timing(n: int = 3, verbs=CARDS):
    old = old_kit()
    snapshot()
    res = {"base": BASE, "n": n, "cards": {}, "cold": []}
    prime(NEW_KIT)
    for verb in verbs:
        rec = {"check": {"old": [], "new": []}, "accept": {"old": [], "new": []}}
        d = fresh_draft()
        warm_read(d)
        jobs_, _reps = card_jobs(verb, d)
        check = jobs_[0][1]
        for side, kit in (("old", old), ("new", NEW_KIT)):            # one untimed run each: bytecode compiled
            run_job_t(kit, check)
        for _ in range(n):
            for side, kit in (("old", old), ("new", NEW_KIT)):
                w, r = run_job_t(kit, check)
                rec["check"][side].append(round(w, 3))
        for _ in range(n):
            for side, kit in (("old", old), ("new", NEW_KIT)):
                d = fresh_draft()
                warm_read(d)
                jobs_, _reps = card_jobs(verb, d)
                tot = 0.0
                for kind, argv in jobs_[1:]:
                    w, r = run_job_t(kit, argv)
                    tot += w
                rec["accept"][side].append(round(tot, 3))
        for kind in ("check", "accept"):
            o, nw = min(rec[kind]["old"]), min(rec[kind]["new"])
            rec[kind]["min"] = {"old": o, "new": nw, "saved": round(o - nw, 3),
                                "saved_pct": round(100 * (o - nw) / o, 1) if o else None}
        res["cards"][verb] = rec
        print(f"TIME {verb:9s} check old {rec['check']['old']} new {rec['check']['new']}  "
              f"accept old {rec['accept']['old']} new {rec['accept']['new']}", flush=True)
    # the one-time cold cost: the job that writes the pack, the first job to open it (Defender), a warm one, old
    d = fresh_draft()
    warm_read(d)
    check = card_jobs("forest", d)[0][0][1]
    for _ in range(n):
        clear(NEW_KIT)
        row = {}
        row["new_priming"], _ = run_job_t(NEW_KIT, check)
        row["new_first_open"], _ = run_job_t(NEW_KIT, check)
        row["new_warm"], _ = run_job_t(NEW_KIT, check)
        row["old"], _ = run_job_t(old, check)
        res["cold"].append({k: round(v, 3) for k, v in row.items()})
        print(f"COLD forest check {res['cold'][-1]}", flush=True)
    # the prime by itself, in one process: UnityPy import, bundle load, every mesh decoded and written
    clear(NEW_KIT)
    g = str(J.GAME)
    code = (f"import os, time\n"
            f"os.environ['FF9MAPKIT_NO_STOCK_CACHE'] = '1'\n"
            f"t0 = time.perf_counter(); import UnityPy; t1 = time.perf_counter()\n"
            f"from ff9mapkit.world import extract as X\n"
            f"env = X._worldmap_env(1, game={g!r}); t2 = time.perf_counter()\n"
            f"del os.environ['FF9MAPKIT_NO_STOCK_CACHE']\n"
            f"sa = X._streaming_assets({g!r})\n"
            f"X._stock_prime(sa, sa / 'p0data3.bin', env); t3 = time.perf_counter()\n"
            f"print(round(t1 - t0, 3), round(t2 - t1, 3), round(t3 - t2, 3))\n")
    r = subprocess.run([sys.executable, "-c", code], cwd=str(NEW_KIT), env=env_for("warm", timing=True),
                       capture_output=True, text=True)
    try:
        imp, load, write = (float(v) for v in r.stdout.split())
        res["prime_parts"] = {"import_unitypy": imp, "load_bundle": load, "decode_and_write_pack": write,
                              "pack_bytes": packs(NEW_KIT)[0].stat().st_size if packs(NEW_KIT) else None}
    except ValueError:
        res["prime_parts"] = {"error": r.stderr[-1500:]}
    print(f"PRIME {res['prime_parts']}", flush=True)
    prime(NEW_KIT)
    return res


def run_job_t(kit: Path, argv):
    argv = [str(a) for a in argv]
    t = time.perf_counter()
    r = subprocess.run(argv, cwd=str(kit), env=env_for("warm", timing=True), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return time.perf_counter() - t, r


# ============================================================================ breaks
#: one-token slips a real edit of the cache could make, each applied to a copy of this worktree's package
BREAKS = {
    "stored-submeshes-as-lists": ("world/extract.py", "self._subs = [tuple(s) for s in subs]",
                                  "self._subs = [list(s) for s in subs]"),
    "stored-use32-inverted": ("world/extract.py", 'meta["use32"], meta["submeshes"])',
                              'not meta["use32"], meta["submeshes"])'),
}


def broken_kit(name: str) -> Path:
    rel, a, b = BREAKS[name]
    root = OUT / "broken" / name
    C.guard(root)
    shutil.rmtree(root, ignore_errors=True)
    shutil.copytree(NEW_KIT / "ff9mapkit", root / "ff9mapkit" / "ff9mapkit",
                    ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(NEW_KIT / "pyproject.toml", root / "ff9mapkit" / "pyproject.toml")
    f = root / "ff9mapkit" / "ff9mapkit" / rel
    src = f.read_text(encoding="utf-8")
    assert src.count(a) == 1, (name, src.count(a))
    f.write_text(src.replace(a, b), encoding="utf-8")
    return root / "ff9mapkit"


def breaks():
    res = {}
    k = broken_kit("stored-submeshes-as-lists")
    got = reads(k, states=("warm",), tag="break-", seeds=(SEEDS[0],))
    res["stored-submeshes-as-lists"] = {"via": "reads (warm)", "caught": not got["all_equal"],
                                        "runs": got["runs"]}
    k = broken_kit("stored-use32-inverted")
    got = jobs(k, states=("warm",), verbs=("forest",))
    res["stored-use32-inverted"] = {"via": "jobs forest Check+Accept (warm)", "caught": not got["all_equal"],
                                    "cards": got["cards"]}
    for name, r in res.items():
        print(f"BREAK {name}: {'CAUGHT' if r['caught'] else 'MISSED'} ({r['via']})", flush=True)
    return res


def main():
    args = sys.argv[1:] or ["reads"]
    OUT.mkdir(parents=True, exist_ok=True)
    mode = args[0]
    if mode == "reads":
        res = reads()
    elif mode == "jobs":
        res = jobs(verbs=args[1:] or CARDS)
    elif mode == "census":
        res = census()
    elif mode == "chains":
        res = chains(which=args[1:])
    elif mode == "timing":
        res = timing(int(args[1]) if len(args) > 1 else 3, verbs=args[2:] or CARDS)
    elif mode == "break":
        res = breaks()
    else:
        raise SystemExit(__doc__)
    (OUT / f"{mode}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    if mode == "break":
        print(f"break: {'EVERY BREAK CAUGHT' if all(r['caught'] for r in res.values()) else 'A BREAK WAS MISSED'}")
    elif mode == "census":
        print(f"census: {'UnityPy IMPORTED by a warm job' if res['any_unitypy'] else 'no warm job imported UnityPy'}")
    elif mode in ("reads", "jobs", "chains"):
        print(f"{mode}: {'ALL EQUAL' if res['all_equal'] else 'DIFFER'}")


if __name__ == "__main__":
    main()

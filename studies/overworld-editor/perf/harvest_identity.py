"""The wall-cycle harvest's one-tile rule (coastmorph._harvest_wall_cycles) held to the code before it, on real data.

The rule: a 4-phase wall U cycle harvested from a window's own clean gaps must be 4 phases ONE TILE (0.0625) apart round
the 0.25 strip (the +0.25 wrap fold): each within half a tile of its own slot of one common one-tile lattice (the
cycle's SPREAD -- phase minus k tiles, max - min -- under one tile). Before it, a minted wall's length-ramped U
clustered into a fake 4-cycle (0.7421/0.7615/0.8057/0.8265, spread 0.1031) that the ramp check let through. The claim
to prove: NO stock window changes -- every window the coast scanner finds, every verb's ceiling and every refusal, on
every block of discs 1 and 4.

WHY HALF A TILE (measured by this harness's first run, at a 0.006 tolerance on every step): that tighter reading moved 47
of 441 certified disc-1 windows. Stock's harvested cycles are cluster MEANS over real walls whose columns drift a few
texels; the loosest one a stock window builds with ((5,14): 0.6992/0.7773/0.7852/0.8711) spreads 0.0546. Half a tile
keeps every one and still refuses the fake (the log's ``accepted`` field replicates the builder's choice).

OLD = the package at BASE (``git archive`` into out/perf/harvest/oldpkg), NEW = this worktree's package. Each side runs
in its OWN process (one package per process, ``ff9mapkit.__file__`` asserted).

  scan     ``coastscan.scan_block`` over all 480 blocks of disc 1 and of disc 4, old vs new: every window (its kind,
           ends, run, length), every verb's ceiling, certified window and binding refusal. Disc 1 is exactly
           ``world-morphs --all``. For disc 4 the probes also build and certify on disc 4's own bytes (the scanner
           itself hands its builders no disc; the coast card's disc-4 call does). Beside it, the HARVEST LOG: every
           call the scan makes into the harvest, in order, with what it returned, plus a DIRECT census (the harvest
           called on every cliff run the scan discovers, whether or not a builder reaches it), so the claim is seen
           at the rule itself and not only through the ceilings.
  minted   the research pass's sketch "B" (disc 1, blocks (1..3, 3..5)) minted into a scratch folder by each side,
           its eight decoded windows: the harvest and the structural verbs, old vs new. The fake cycle must harvest
           on the old side and not on the new; the minted bytes themselves must be the same.
  break    a one-token break of the new rule (``if not _one_tile_cycle`` -> ``if _one_tile_cycle``) on a copy of the
           new package, scanned over the blocks whose windows reach the harvest: it must DIFFER from the old side.

Nothing is written under the install: every output, the old package and the minted folders live under
out/perf/harvest/.

    py studies/overworld-editor/perf/harvest_identity.py scan [--shards 3] [--discs 1,4] [--base REV]
    py studies/overworld-editor/perf/harvest_identity.py minted [--base REV]
    py studies/overworld-editor/perf/harvest_identity.py break [--shards 3] [--base REV]
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

WT = Path(__file__).resolve().parents[3]
BASE = "6f88c45b"
GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY IX")
OUT = WT / "studies" / "overworld-editor" / "out" / "perf" / "harvest"
NEW_KIT = WT / "ff9mapkit"
OLD_ROOT = OUT / "oldpkg"
OLD_KIT = OLD_ROOT / "ff9mapkit"
TILE = 0.0625
BLOCKS = [(x, y) for y in range(20) for x in range(24)]

#: the research pass's sketch B (c38map geom/scripts/detail.py) and its eight decoded windows (decode_mint.json
#: "B sketch disc1" morph_windows: gap count, start, end) over the 3x3 rect anchored at (1, 3)
SKETCH_B = [(100.0, -220.0), (220.0, -220.0), (220.0, -262.0), (150.0, -272.0), (140.0, -350.0), (100.0, -350.0)]
B_ANCHOR, B_SIZE = (1, 3), (3, 3)
B_WINDOWS = [(8, (100.1031, -220.1027), (90.7674, -237.6118)), (8, (99.588, -350.45), (93.423, -331.5293)),
             (8, (160.4628, -265.8211), (146.1156, -278.9412)), (8, (212.0179, -213.7857), (224.6347, -228.8448)),
             (12, (88.0951, -247.3145), (100.1031, -220.1027)), (12, (150.8895, -269.9106), (144.4682, -298.7216)),
             (12, (154.8711, -205.8681), (184.595, -210.3086)), (16, (146.1156, -278.9412), (143.8881, -318.7614))]
#: stock walls whose OWN cycle harvests (tests/test_coastmorph.py's specimens): the comma's desert wall, and the
#: crescent's (16,1) window
STOCK_KNOWN = [("comma (9,6)", (9, 6), (640.0, -416.0), (620.09765625, -448.0)),
               ("crescent (16,1)", (16, 1), (1088.0, -84.0), (1024.0, -71.421875))]

#: THE HARNESS MUST BE ABLE TO FAIL: the new rule inverted by deleting one token
BREAK = ("world/coastmorph.py", "    if not _one_tile_cycle(canon):\n        return []",
         "    if _one_tile_cycle(canon):\n        return []")


# ----------------------------------------------------------------------------------------------------- the worker

def _load(kit):
    sys.path.insert(0, str(kit))
    import ff9mapkit
    assert Path(ff9mapkit.__file__).resolve().is_relative_to(Path(kit).resolve()), ff9mapkit.__file__
    from ff9mapkit.world import coastmorph as CM, coastscan as CS, transplant as TR
    for m in (CM, CS, TR):
        assert Path(m.__file__).resolve().is_relative_to(Path(kit).resolve()), m.__file__
    return CM, CS, TR


def tile_error(us):
    """The cycle's SPREAD off a one-tile lattice, measured here independently of the kit: the 4 values mod 0.25, walked
    in order round the strip from the best starting phase, minus k tiles; max - min. 0 = exactly one tile apart; the
    rule keeps a cycle under one tile (every phase within half a tile of its slot)."""
    if not us or len(us) != 4:
        return None
    ph = sorted(u % 0.25 for u in us)
    return round(min(max(r) - min(r) for r in ([ph[(j + k) % 4] + (0.25 if j + k >= 4 else 0.0) - k * TILE
                                                 for k in range(4)] for j in range(4))), 6)


def _canon_u(vals, cyc):
    for u in vals:
        for u2 in (u, u - 0.25, u + 0.25):
            for c in cyc:
                if abs(u2 - c) < 0.004:
                    return c
    return None


def accepted_cycle(CM, win, bk, ck, gaps, cycles):
    """A replica of what ``_cliff_reshape`` does with the harvest's candidates (its ``collect_phases``): the one cycle
    whose phases every clean gap covers (4) in a ramp-consistent order, or None (none, or ambiguous). The harvest
    log's call count matches the scan's exactly, so this reads the same windows the builder does."""
    ok = []
    for cyc in cycles:
        pat, u0, cons = set(), None, True
        for qi in range(gaps):
            if len(win.quads[qi]) != 2:
                continue
            roles = {bk[qi]: "bl", ck[qi]: "cl", bk[qi + 1]: "br", ck[qi + 1]: "cr"}
            out = {}
            for t3 in win.quads[qi]:
                for v in t3:
                    r = roles.get(CM._pk(v[0]))
                    if r:
                        out.setdefault(r, v[2])
            if "bl" not in out or "cl" not in out:
                continue
            u = _canon_u([out["bl"][0], out["cl"][0]], cyc)
            if u is not None:
                pat.add(u)
                if u0 is None:
                    u0 = cyc[(cyc.index(u) - qi) % 4]
                elif u != cyc[(cyc.index(u0) + qi) % 4]:
                    cons = False
        if len(pat) == 4 and cons:
            ok.append(cyc)
    return sorted(ok[0]) if len(ok) == 1 else None


def _thread_disc(CM, TR, disc):
    """Disc 4's probes build and certify on disc 4's own bytes (the scanner hands its builders no disc)."""
    def bind(fn):
        def f(*a, **k):
            k.setdefault("disc", disc)
            return fn(*a, **k)
        return f
    for name in ("beach_bump", "beach_reshape", "beach_slide", "cliff_bump", "cliff_headland", "cliff_bay"):
        setattr(CM, name, bind(getattr(CM, name)))
    TR.morph_in_place = bind(TR.morph_in_place)


def _harvest_log(CM, log, where):
    real = CM._harvest_wall_cycles

    def harvest(win, bk, ck, gaps):
        r = real(win, bk, ck, gaps)
        canon = sorted(r[0]) if r else None
        log.append({"block": where[0], "a": [round(c, 4) for c in win.base[0]], "b": [round(c, 4) for c in win.base[-1]],
                    "gaps": gaps, "returned": canon, "n": len(r), "tile_error": tile_error(canon),
                    "accepted": accepted_cycle(CM, win, bk, ck, gaps, r)})
        return r
    CM._harvest_wall_cycles = harvest
    return real


def worker_scan(side, kit, disc, shard, n, only, out_path):
    CM, CS, TR = _load(kit)
    disc, shard, n = int(disc), int(shard), int(n)
    print(f"[{side} disc {disc} shard {shard}/{n}] {CM.__file__}", flush=True)
    if disc != 1:
        _thread_disc(CM, TR, disc)
    log, where = [], [None]
    real_harvest = _harvest_log(CM, log, where)
    only = {tuple(int(v) for v in b.split(",")) for b in only.split(";") if b} if only else None
    res, direct = {}, []
    for i, (bx, by) in enumerate(BLOCKS):
        if i % n != shard or (only is not None and (bx, by) not in only):
            continue
        where[0] = f"{bx},{by}"
        t = time.perf_counter()
        try:
            wins = CS.scan_block(bx, by, disc=disc, game=GAME)
            row = {"windows": json.loads(json.dumps(wins)), "error": None}
        except Exception as e:                           # noqa: BLE001 -- world-morphs prints it and goes on
            row = {"windows": None, "error": f"{type(e).__name__}: {e}"}
            wins = []
        for w in wins:                                   # the DIRECT census: the rule on every discovered cliff run
            if w["kind"] != "cliff":
                continue
            rec = {"block": where[0], "start": list(w["start"]), "end": list(w["end"])}
            try:
                win = CM.CliffWindow((bx, by), w["start"], w["end"], disc=disc, game=GAME)
                bk = [CM._pk(p) for p in win.base]
                ck = [CM._pk(p) for p in win.crease]
                r = real_harvest(win, bk, ck, len(win.base) - 1)
                rec.update(decoded=True, returned=sorted(r[0]) if r else None, n=len(r),
                           tile_error=tile_error(sorted(r[0]) if r else None))
            except Exception as e:                       # noqa: BLE001 -- a run the decode cannot read is recorded
                rec.update(decoded=False, refusal=f"{type(e).__name__}: {str(e).splitlines()[0][:120] if str(e) else ''}")
            direct.append(rec)
        row["s"] = round(time.perf_counter() - t, 2)
        res[where[0]] = row
        print(f"  ({bx},{by}) {len(row['windows'] or [])} windows {row['s']:6.1f}s"
              f"{'  ERROR ' + row['error'][:80] if row['error'] else ''}", flush=True)
    Path(out_path).write_text(json.dumps({"blocks": res, "harvest_calls": log, "direct": direct}, indent=1),
                              encoding="utf-8")


def _tree(root: Path) -> dict:
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()       # the ledger and the
            for p in sorted(root.rglob("*")) if p.is_file()                                    # manifest carry times
            and p.name not in (".ff9world.jsonl", "world_manifest.json")}


def worker_minted(side, kit, out_path):
    CM, CS, TR = _load(kit)
    from ff9mapkit.world import island as I, mesh as M, sketch as SK
    print(f"[{side} minted] {CM.__file__}", flush=True)
    mod = OUT / "minted" / side / "mod"
    assert mod.resolve().is_relative_to(OUT.resolve()) and not mod.resolve().is_relative_to(GAME.resolve())
    if mod.exists():
        shutil.rmtree(mod)
    mod.mkdir(parents=True)
    seed = SK.default_seed(SKETCH_B)
    t = time.perf_counter()
    summ = I.landmass(str(mod), sketch=SKETCH_B, seed=seed, disc=1, game=GAME, dry_run=False, skip_mirror=True,
                      coastnav=False)
    mint_s = time.perf_counter() - t
    orig = TR.world_tris

    def reader(bx, by, part, *, disc=1, lod="0_1", game=None):
        dep = M.deployed_override(str(mod), bx, by, disc=1, lod=lod, part=part, game=GAME)
        if dep is None:
            return orig(bx, by, part, disc=disc, lod=lod, game=game)
        return TR._soup(M.blockmesh_from_ff9mesh(dep, disc=1, x=bx, y=by, lod=lod, part=part), bx, by)
    TR.world_tris = reader

    def outcome(fn, *a, **k):
        try:
            tw = fn(*a, **k)
            return "BUILT " + ",".join(type(x).__name__ for x in tw)
        except ValueError as e:
            return str(e).splitlines()[0][:140]
    rows = []
    for gaps, a, b in B_WINDOWS:
        row = {"gaps": gaps, "start": list(a), "end": list(b)}
        try:
            win = CM.CliffWindow(B_ANCHOR, a, b, size=B_SIZE, disc=1, game=GAME)
            bk = [CM._pk(p) for p in win.base]
            ck = [CM._pk(p) for p in win.crease]
            r = CM._harvest_wall_cycles(win, bk, ck, len(win.base) - 1)
            row.update(decoded=True, cols=len(win.base), harvested=sorted(r[0]) if r else None,
                       tile_error=tile_error(sorted(r[0]) if r else None),
                       accepted=accepted_cycle(CM, win, bk, ck, len(win.base) - 1, r))
        except Exception as e:                           # noqa: BLE001 -- a window the decode cannot read is recorded
            row.update(decoded=False, refusal=f"{type(e).__name__}: {str(e).splitlines()[0][:140] if str(e) else ''}")
        kw = dict(size=B_SIZE, disc=1, game=GAME)
        row["cliff-bump 1"] = outcome(CM.cliff_bump, B_ANCHOR, a, b, 1.0, **kw)
        row["cliff-headland 3"] = outcome(CM.cliff_headland, B_ANCHOR, a, b, 3.0, **kw)
        row["cliff-bay 3"] = outcome(CM.cliff_bay, B_ANCHOR, a, b, 3.0, **kw)
        row["cliff-lobes 2,-2"] = outcome(CM.cliff_lobes, B_ANCHOR, a, b, (2.0, -2.0), **kw)
        rows.append(row)
        print(f"  {a}->{b} harvested={row.get('harvested')} headland: {row['cliff-headland 3'][:70]}", flush=True)
    TR.world_tris = orig
    known = []
    for name, cell, a, b in STOCK_KNOWN:
        win = CM.CliffWindow(cell, a, b, game=GAME)
        bk = [CM._pk(p) for p in win.base]
        ck = [CM._pk(p) for p in win.crease]
        r = CM._harvest_wall_cycles(win, bk, ck, len(win.base) - 1)
        known.append({"name": name, "harvested": sorted(r[0]) if r else None, "n": len(r),
                      "tile_error": tile_error(sorted(r[0]) if r else None)})
        print(f"  stock {name}: {known[-1]}", flush=True)
    Path(out_path).write_text(json.dumps({"mint": {"blocks": [list(b["block"]) for b in summ.get("blocks", [])],
                                                   "seed": seed, "s": round(mint_s, 1), "files": _tree(mod)},
                                          "windows": rows, "stock": known}, indent=1), encoding="utf-8")


def worker(side, kit, out_path, mode, *rest):
    if mode == "scan":
        disc, shard, n, only = rest
        worker_scan(side, kit, disc, shard, n, only, out_path)
    else:
        worker_minted(side, kit, out_path)


# ----------------------------------------------------------------------------------------------------- the driver

def ensure_old():
    stamp = OLD_ROOT / "BASE"
    if stamp.is_file() and stamp.read_text().strip() == BASE:
        return
    if OLD_ROOT.exists():
        shutil.rmtree(OLD_ROOT)
    OLD_ROOT.mkdir(parents=True)
    tar = OUT / "oldpkg.tar"
    with open(tar, "wb") as f:
        subprocess.run(["git", "-C", str(WT), "archive", BASE, "ff9mapkit/ff9mapkit"], stdout=f, check=True)
    subprocess.run(["tar", "-xf", str(tar), "-C", str(OLD_ROOT)], check=True)
    tar.unlink()
    stamp.write_text(BASE)


def broken_kit() -> Path:
    rel, old, new = BREAK
    root = OUT / "broken"
    if root.exists():
        shutil.rmtree(root)
    shutil.copytree(NEW_KIT / "ff9mapkit", root / "ff9mapkit", ignore=shutil.ignore_patterns("__pycache__"))
    f = root / "ff9mapkit" / rel
    src = f.read_text(encoding="utf-8")
    assert src.count(old) == 1, src.count(old)
    f.write_text(src.replace(old, new), encoding="utf-8")
    return root


def spawn(side, kit, out, *args):
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    env["PYTHONPYCACHEPREFIX"] = str(OUT / "pycache" / side)
    log = open(str(out) + ".log", "w", encoding="utf-8")
    return subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "worker", side, str(kit), str(out),
                             *[str(a) for a in args]], cwd=str(OUT), env=env, stdout=log,
                            stderr=subprocess.STDOUT), log


def _wait(procs):
    t = time.perf_counter()
    rcs = []
    for p, log in procs:
        rcs.append(p.wait())
        log.close()
    print(f"workers done in {time.perf_counter() - t:.0f}s, rc {rcs}", flush=True)
    return rcs


def run_scan(sides, discs, shards, only=""):
    procs, outs = [], {}
    for side, kit in sides:
        for disc in discs:
            for s in range(shards):
                o = OUT / f"scan-{side}-d{disc}-{s}.json"
                o.unlink(missing_ok=True)
                outs.setdefault((side, disc), []).append(o)
                procs.append(spawn(side, kit, o, "scan", disc, s, shards, only))
    _wait(procs)
    merged = {}
    for (side, disc), files in outs.items():
        m = {"blocks": {}, "harvest_calls": [], "direct": []}
        for o in files:
            if not o.exists():
                raise SystemExit(f"MISSING {o} (see {o}.log)")
            d = json.loads(o.read_text(encoding="utf-8"))
            m["blocks"].update(d["blocks"])
            m["harvest_calls"] += d["harvest_calls"]
            m["direct"] += d["direct"]
        key = lambda r: (BLOCKS.index(tuple(int(v) for v in r["block"].split(","))),)  # noqa: E731
        m["harvest_calls"].sort(key=key)                 # stable: each block's calls keep their own order
        m["direct"].sort(key=key)
        merged[(side, disc)] = m
    return merged


def certified(blocks: dict) -> list:
    """[(block, kind, verb, side, window, ceiling)] -- every lawful window the catalog offers."""
    out = []
    for b, row in blocks.items():
        for w in row["windows"] or ():
            for verb, pr in w.get("probes", {}).items():
                if w["kind"] == "cliff":
                    if pr["depth"] is not None:
                        out.append((b, "cliff", verb, "-", json.dumps(pr["window"]), pr["depth"]))
                else:
                    for sd in ("seaward", "landward"):
                        if pr[sd] is not None:
                            out.append((b, "beach", verb, sd, json.dumps(pr["window"]), pr[sd]))
    return out


def compare_scan(old: dict, new: dict, label: str) -> dict:
    ob, nb = old["blocks"], new["blocks"]

    def bare(row):                                       # the block's wall time is the one thing that may differ
        return None if row is None else {k: v for k, v in row.items() if k != "s"}
    differ = sorted(b for b in set(ob) | set(nb) if bare(ob.get(b)) != bare(nb.get(b)))
    co, cn = certified(ob), certified(nb)
    wins = sum(len(r["windows"] or ()) for r in nb.values())
    errs = sorted(b for b, r in nb.items() if r["error"])
    # the harvest log: the same calls, in the same order, and the builder accepting the same cycle at each; where the
    # returned candidates differ it must be exactly the rule at work -- an off-lattice set the old side returned and
    # the builder did NOT accept, now not returned at all
    call = lambda r: (r["block"], r["a"], r["b"], r["gaps"], r["accepted"])            # noqa: E731

    def lawful_drop(o, n):
        return (o.get("returned") and o["tile_error"] >= TILE and not o.get("accepted") and n.get("returned") is None
                and {k: v for k, v in o.items() if k not in ("returned", "n", "tile_error")}
                == {k: v for k, v in n.items() if k not in ("returned", "n", "tile_error")})
    oc, nc = old["harvest_calls"], new["harvest_calls"]
    calls_same = len(oc) == len(nc) and all(call(a) == call(b) for a, b in zip(oc, nc))
    changed = [(a, b) for a, b in zip(oc, nc) if a != b]
    od, nd = old["direct"], new["direct"]
    dchanged = [(a, b) for a, b in zip(od, nd) if a != b]
    rep = {"label": label, "blocks": len(nb), "blocks_with_windows": sum(1 for r in nb.values() if r["windows"]),
           "windows": wins, "scan_errors": len(errs), "scan_error_blocks": errs[:12],
           "certified_old": len(co), "certified_new": len(cn), "certified_identical": co == cn,
           "blocks_differ": differ, "harvest_calls_old": len(oc), "harvest_calls_new": len(nc),
           "harvest_log_identical": calls_same,
           "harvest_returned_dropped": len(changed),
           "harvest_returned_changed_otherwise": [c for c in changed if not lawful_drop(*c)][:6],
           "direct_identical": len(od) == len(nd) and all(a == b or lawful_drop(a, b) for a, b in zip(od, nd)),
           "direct_returned_dropped": len(dchanged)}
    for name, rows in (("calls", new["harvest_calls"]), ("direct", new["direct"])):
        got = [r for r in rows if r.get("returned")]
        rep[f"harvested_{name}"] = len(got)
        rep[f"harvested_{name}_cycles"] = len({json.dumps(r["returned"]) for r in got})
        rep[f"harvested_{name}_max_spread"] = max((r["tile_error"] for r in got), default=None)
        rep[f"harvested_{name}_blocks"] = sorted({r["block"] for r in got})
    # THE CLAIM AT THE RULE: the cycles the old harvest returned that the new rule drops (spread >= one tile) -- and
    # whether the builder ever ACCEPTED one of them (it must not have: then dropping it changes no outcome)
    for side, d in (("old", old), ("new", new)):
        acc = [r for r in d["harvest_calls"] if r.get("accepted")]
        rep[f"{side}_accepted_calls"] = len(acc)
        rep[f"{side}_accepted_max_spread"] = max((tile_error(r["accepted"]) for r in acc), default=None)
        rep[f"{side}_accepted_loosest"] = max(((tile_error(r["accepted"]), r["block"], r["accepted"]) for r in acc),
                                              default=None)
    drop = [r for r in old["harvest_calls"] if r.get("returned") and r["tile_error"] >= TILE]
    rep["old_returned_off_lattice"] = len(drop)
    rep["old_returned_off_lattice_accepted"] = [r for r in drop if r.get("accepted")]
    ddrop = [r for r in old["direct"] if r.get("returned") and r["tile_error"] >= TILE]
    rep["old_direct_off_lattice"] = len(ddrop)
    rep["identical"] = (not differ and co == cn and calls_same and not rep["harvest_returned_changed_otherwise"]
                        and rep["direct_identical"])
    return rep


def _summ(rep):
    keep = ("label", "blocks", "blocks_with_windows", "windows", "scan_errors", "certified_old", "certified_new",
            "certified_identical", "blocks_differ", "harvest_calls_old", "harvest_calls_new", "harvest_log_identical",
            "harvest_returned_dropped", "harvest_returned_changed_otherwise", "direct_identical",
            "direct_returned_dropped", "harvested_calls", "harvested_calls_cycles", "harvested_calls_max_spread",
            "harvested_direct", "harvested_direct_cycles", "harvested_direct_max_spread",
            "old_accepted_calls", "new_accepted_calls", "old_accepted_max_spread", "old_accepted_loosest",
            "old_returned_off_lattice", "old_returned_off_lattice_accepted", "old_direct_off_lattice", "identical")
    return {k: rep[k] for k in keep if k in rep}


def main_scan(shards, discs):
    ensure_old()
    merged = run_scan((("old", OLD_KIT), ("new", NEW_KIT)), discs, shards)
    res = {"base": BASE, "discs": {}}
    for disc in discs:
        rep = compare_scan(merged[("old", disc)], merged[("new", disc)], f"disc {disc}")
        res["discs"][str(disc)] = rep
        print(json.dumps(_summ(rep), indent=1))
    hb = sorted({b for disc in discs for b in res["discs"][str(disc)]["harvested_calls_blocks"]
                 + res["discs"][str(disc)]["harvested_direct_blocks"]})
    res["harvest_blocks"] = hb
    res["all_identical"] = all(r["identical"] for r in res["discs"].values())
    (OUT / "scan-result.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    for disc in discs:                                    # keep the old side for the break run
        (OUT / f"scan-old-d{disc}.json").write_text(json.dumps(merged[("old", disc)]), encoding="utf-8")
    print(f"ALL IDENTICAL: {res['all_identical']}   (harvest reached on blocks {hb})")
    return 0 if res["all_identical"] else 1


def main_break(shards):
    res = json.loads((OUT / "scan-result.json").read_text(encoding="utf-8"))
    only = ";".join(res["harvest_blocks"])
    if not only:
        raise SystemExit("no block reached the harvest -- nothing for a break to change")
    kit = broken_kit()
    out = {}
    for disc in (int(d) for d in res["discs"]):
        old = json.loads((OUT / f"scan-old-d{disc}.json").read_text(encoding="utf-8"))
        merged = run_scan((("broken", kit),), (disc,), shards, only)
        new = merged[("broken", disc)]
        sub = {"blocks": {b: old["blocks"][b] for b in new["blocks"]},
               "harvest_calls": [r for r in old["harvest_calls"] if r["block"] in new["blocks"]],
               "direct": [r for r in old["direct"] if r["block"] in new["blocks"]]}
        rep = compare_scan(sub, new, f"BREAK disc {disc}")
        out[str(disc)] = _summ(rep)
        print(f"BREAK disc {disc}: {'MISSED' if rep['identical'] else 'CAUGHT'} -- blocks differ "
              f"{rep['blocks_differ']}, certified {rep['certified_old']} -> {rep['certified_new']}, "
              f"harvest log identical {rep['harvest_log_identical']}", flush=True)
    shutil.rmtree(kit, ignore_errors=True)
    caught = all(not v["identical"] for v in out.values())
    (OUT / "break-result.json").write_text(json.dumps({"base": BASE, "break": BREAK[1:], "caught": caught,
                                                       "discs": out}, indent=1), encoding="utf-8")
    print(f"BREAK CAUGHT: {caught}")
    return 0 if caught else 1


def main_minted():
    ensure_old()
    procs, outs = [], {}
    for side, kit in (("old", OLD_KIT), ("new", NEW_KIT)):
        o = OUT / f"minted-{side}.json"
        o.unlink(missing_ok=True)
        outs[side] = o
        procs.append(spawn(side, kit, o, "minted"))
    _wait(procs)
    old, new = (json.loads(outs[s].read_text(encoding="utf-8")) for s in ("old", "new"))
    rows = []
    for o, n in zip(old["windows"], new["windows"]):
        diff = sorted(k for k in set(o) | set(n) if o.get(k) != n.get(k))
        rows.append({"window": [o["start"], o["end"]], "differs": diff,
                     "old": {k: o.get(k) for k in diff}, "new": {k: n.get(k) for k in diff}})
    res = {"base": BASE, "mint_files_identical": old["mint"]["files"] == new["mint"]["files"],
           "mint_files": len(new["mint"]["files"]), "mint_blocks": new["mint"]["blocks"],
           "windows": rows, "stock_identical": old["stock"] == new["stock"], "stock": new["stock"],
           "old_fake_cycles": [(o["harvested"], o["tile_error"], "accepted" if o.get("accepted") else "not accepted")
                               for o in old["windows"] if o.get("harvested") and o["tile_error"] >= TILE],
           "new_harvested": [n.get("harvested") for n in new["windows"]]}
    (OUT / "minted-result.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "worker":
        worker(*a[1:])
        sys.exit(0)
    if "--base" in a:
        BASE = a[a.index("--base") + 1]
    OUT.mkdir(parents=True, exist_ok=True)
    mode = a[0] if a and not a[0].startswith("--") else "scan"
    shards = int(a[a.index("--shards") + 1]) if "--shards" in a else 3
    discs = tuple(int(d) for d in a[a.index("--discs") + 1].split(",")) if "--discs" in a else (1, 4)
    if mode == "scan":
        sys.exit(main_scan(shards, discs))
    if mode == "break":
        sys.exit(main_break(shards))
    sys.exit(main_minted())

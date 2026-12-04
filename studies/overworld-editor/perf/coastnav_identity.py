"""Lane coastnav: THE IDENTITY HARNESS -- the stamp at the base commit (git, loaded beside the new one) against this
worktree's stamp, on real data. EXACT = the same summary (order-sensitive repr), the same bytes in every file.

  live      read-only: stamp(deploy=False) over every deployed sea cell of the LIVE FF9CustomMap-world, discs 1 and 4,
            both policies (the folder's world tree is hashed before and after: a concurrent edit voids the phase)
  build     scratch bases under out/perf/coastnav/: a blank-world (disc 9) draft and a disc-1 draft of the live folder,
            islands of several radii and lobes minted UNSTAMPED (coastnav=False), a drawn C ~380u across, an island
            whose blocks straddle the x seam (columns 23/0), meadow-grove-isle placed on the blank world, a carry
            prefab placed on disc 1
  scratch   on each base: deploy=False old vs new, both policies; then deploy=True on two identical copies (old on
            one, new on the other) -- land-anywhere, then cliffs-refuse on top -- every file byte-equal, summaries
            equal; then deploy=False again on the stamped copies
  emitter   the Accept path end to end: an island mint (coastnav on) / a prefab placement into two identical fresh
            blank-world copies with the OLD coastnav swapped in for one and the new for the other: every file and
            the mint's summary equal
  prefab    the catalog's island prefabs staged at their catalog sites (prefab.stage: the compose's stamp and
            nav_settled) old vs new: fingerprints, nav dicts equal, and equal to the catalog's fingerprint

    python studies/overworld-editor/perf/coastnav_identity.py <phase> [...]   -> out/perf/coastnav/<phase>.json
"""
from __future__ import annotations

import math
import shutil
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import coastnav_common as C  # noqa: E402

POLICIES = ("land-anywhere", "cliffs-refuse")
B9 = C.OUT / "base9"            # the blank-world scratch base (a draft folder made by ensure_draft)
B1 = C.OUT / "base1"            # the disc-1 scratch base


def _t(fn, *a, **k):
    t = time.perf_counter()
    out = fn(*a, **k)
    return out, time.perf_counter() - t


def compare_readonly(old, new, mod_folder, disc, label, *, cells=None):
    rows = []
    for policy in POLICIES:
        so, to = _t(old.stamp, str(mod_folder), disc=disc, cells=cells, policy=policy, deploy=False, game=str(C.GAME))
        sn, tn = _t(new.stamp, str(mod_folder), disc=disc, cells=cells, policy=policy, deploy=False, game=str(C.GAME))
        ok = C.canon(so) == C.canon(sn)
        rows.append({"case": label, "disc": disc, "policy": policy, "ok": ok, "cells": len(so["cells"]),
                     "totals": {str(k): v for k, v in so["totals"].items()}, "old_s": round(to, 2),
                     "new_s": round(tn, 2)})
        print(f"  {label:28s} disc {disc} {policy:14s} {'OK ' if ok else 'DIFF'} cells {len(so['cells']):3d} "
              f"totals {so['totals']}  old {to:6.2f}s new {tn:6.2f}s", flush=True)
        if not ok:
            rows[-1]["old"], rows[-1]["new"] = C.canon(so), C.canon(sn)
    return rows


def world_tree(folder) -> Path:
    return Path(folder) / "FF9_Data" / "WorldMap"


# ---------------------------------------------------------------- live
def phase_live(old, new):
    before = C.tree_digest(world_tree(C.SOURCE))
    rows = []
    for disc in (1, 4):
        n = len(new.deployed_sea_cells("FF9CustomMap-world", disc, str(C.GAME)))
        print(f"live FF9CustomMap-world disc {disc}: {n} deployed sea cells", flush=True)
        rows += compare_readonly(old, new, "FF9CustomMap-world", disc, f"live disc{disc} ({n} cells)")
    after = C.tree_digest(world_tree(C.SOURCE))
    return {"rows": rows, "ok": all(r["ok"] for r in rows), "live_unchanged_during_phase": before == after,
            "files_hashed": len(before)}


# ---------------------------------------------------------------- build
def big_c(r=203.0, cx=800.0, cz=-560.0, n=14):
    """jobs_profile.big_c: a drawn C ~380u across."""
    m = n // 2
    out = [(cx + r * math.cos(math.radians(30 + 300 * k / (m - 1))),
            cz + 0.8 * r * math.sin(math.radians(30 + 300 * k / (m - 1)))) for k in range(m)]
    inner = [(cx + 0.5 * r * math.cos(math.radians(330 - 300 * k / (m - 1))),
              cz + 0.4 * r * math.sin(math.radians(330 - 300 * k / (m - 1)))) for k in range(m)]
    return [(round(x * 2) / 2, round(z * 2) / 2) for x, z in out + inner]


def _mint(folder, label, log, **kw):
    from ff9mapkit.world import island as I
    try:
        s, dt = _t(I.landmass, str(folder), game=str(C.GAME), coastnav=False, skip_mirror=True, **kw)
        blocks = [tuple(b["block"]) for b in s.get("blocks") or []]
        log.append({"mint": label, "ok": True, "s": round(dt, 1), "blocks": blocks})
        print(f"  minted {label}: {len(blocks)} blocks {blocks} ({dt:.1f}s)", flush=True)
        return True
    except Exception as e:                       # noqa: BLE001 -- a refused spot is recorded, the next one tried
        log.append({"mint": label, "ok": False, "error": str(e)[:400]})
        print(f"  refused {label}: {str(e)[:200]}", flush=True)
        return False


def _place(folder, name, cell, log, **kw):
    from ff9mapkit.world import prefab as PF
    try:
        s, dt = _t(PF.place, name, cell, str(folder), game=str(C.GAME), skip_mirror=True, stack=(),
                   log=lambda *a: None, **kw)
        log.append({"prefab": name, "cell": list(cell), "ok": True, "s": round(dt, 1)})
        print(f"  placed {name} at {cell} ({dt:.1f}s)", flush=True)
        return True
    except Exception as e:                       # noqa: BLE001
        log.append({"prefab": name, "cell": list(cell), "ok": False, "error": str(e)[:400]})
        print(f"  refused {name} at {cell}: {str(e)[:200]}", flush=True)
        return False


def phase_build(old, new):
    from ff9mapkit.world import draft as D
    log9, log1 = [], []
    for b in (B9, B1):
        if b.exists():
            shutil.rmtree(b)
    d9 = D.ensure_draft(C.SOURCE, game=C.GAME, root=C.guard(B9), disc=9)
    T9 = dict(target_disc=9, all_sea_target=True)
    print(f"base9 = {d9}", flush=True)
    _mint(d9, "r72 seed17 (800,-672)", log9, center=(800.0, -672.0), seed=17.0, base_radius=72.0, **T9)
    _mint(d9, "drawn C ~380u (400,-800)", log9, sketch=big_c(cx=400.0, cz=-820.0), seed=5.0, **T9)
    _mint(d9, "r40 lobes2 seed3 (650,-150)", log9, center=(650.0, -150.0), seed=3.0, base_radius=40.0, lobes=2, **T9)
    _mint(d9, "r100 lobes3 seed9 (1150,-420)", log9, center=(1150.0, -420.0), seed=9.0, base_radius=100.0, lobes=3,
          **T9)
    _mint(d9, "seam r40 seed4 (1530,-1060)", log9, center=(1530.0, -1060.0), seed=4.0, base_radius=40.0, **T9)
    _mint(d9, "r24 seed2 (1100,-1000)", log9, center=(1100.0, -1000.0), seed=2.0, base_radius=24.0, **T9)
    _place(d9, "meadow-grove-isle", (4, 4), log9, target_disc=9)

    d1 = D.ensure_draft(C.SOURCE, game=C.GAME, root=C.guard(B1), disc=1)
    print(f"base1 = {d1}", flush=True)
    for label, kw in (("r30 seed5 (288,-352)", dict(center=(288.0, -352.0), seed=5.0, base_radius=30.0)),
                      ("r48 lobes2 seed7 (160,-1100)", dict(center=(160.0, -1100.0), seed=7.0, base_radius=48.0,
                                                            lobes=2)),
                      ("r36 seed11 (700,-1180)", dict(center=(700.0, -1180.0), seed=11.0, base_radius=36.0)),
                      ("r40 seed13 (1000,-90)", dict(center=(1000.0, -90.0), seed=13.0, base_radius=40.0)),
                      ("seam r30 seed6 (4,-700)", dict(center=(4.0, -700.0), seed=6.0, base_radius=30.0)),
                      ("seam r30 seed6 (1532,-1200)", dict(center=(1532.0, -1200.0), seed=6.0, base_radius=30.0))):
        _mint(d1, label, log1, **kw)
    for name, cell in (("terminus-pair", (3, 0)), ("crystal-reef", (11, 1)), ("terminus-pair", (12, 18)),
                       ("crystal-reef", (5, 17))):
        if _place(d1, name, cell, log1):
            break
    return {"base9": str(d9), "base1": str(d1), "log9": log9, "log1": log1}


def _bases():
    from ff9mapkit.world import draft as D
    return [(D.draft_path(C.SOURCE, root=B9, disc=9), 9, "base9"), (D.draft_path(C.SOURCE, root=B1, disc=1), 1,
                                                                    "base1")]


# ---------------------------------------------------------------- scratch
def deploy_pair(old, new, src, disc, label, policies=POLICIES, *, cells=None):
    """Copies A/B of ``src``; stamp(deploy=True) old on A, new on B, policy after policy; byte + summary equality."""
    A = C.copy_tree(src, C.OUT / "pair" / f"{label}-A")
    B = C.copy_tree(src, C.OUT / "pair" / f"{label}-B")
    rows = []
    for policy in policies:
        so, to = _t(old.stamp, str(A), disc=disc, cells=cells, policy=policy, deploy=True, game=str(C.GAME),
                    backup=False)
        sn, tn = _t(new.stamp, str(B), disc=disc, cells=cells, policy=policy, deploy=True, game=str(C.GAME),
                    backup=False)
        da, db = C.tree_digest(A), C.tree_digest(B)
        same_files = da == db
        same_sum = C.canon(so, [A]) == C.canon(sn, [B])
        n_written = len(so.get("written") or [])
        rows.append({"case": label, "disc": disc, "policy": policy, "deploy": True, "files_equal": same_files,
                     "summary_equal": same_sum, "written": n_written, "files": len(da),
                     "sea_files": len(C.sea_files(A)), "totals": {str(k): v for k, v in so["totals"].items()},
                     "old_s": round(to, 2), "new_s": round(tn, 2)})
        print(f"  {label:20s} deploy disc {disc} {policy:14s} files {'==' if same_files else '!='} summary "
              f"{'==' if same_sum else '!='} written {n_written:3d} totals {so['totals']}  old {to:6.2f}s "
              f"new {tn:6.2f}s", flush=True)
        if not same_files:
            rows[-1]["differ"] = sorted(k for k in set(da) | set(db) if da.get(k) != db.get(k))[:40]
        if not same_sum:
            rows[-1]["old"], rows[-1]["new"] = C.canon(so, [A]), C.canon(sn, [B])
    return A, B, rows


def phase_scratch(old, new):
    out = []
    for src, disc, label in _bases():
        print(f"{label}: {src}", flush=True)
        out += compare_readonly(old, new, src, disc, f"{label} unstamped")
        A, B, rows = deploy_pair(old, new, src, disc, label)
        out += rows
        # the stamped copies, read-only again (the settled re-stamp: most cells hold their classes already)
        out += compare_readonly(old, new, A, disc, f"{label} stamped (A)")
        if disc == 1:
            out += compare_readonly(old, new, A, 4, f"{label} stamped (A) disc4")
    ok = all(r.get("ok", True) and r.get("files_equal", True) and r.get("summary_equal", True) for r in out)
    return {"rows": out, "ok": ok}


# ---------------------------------------------------------------- emitter
def _emit_pair(old, new, label, fn):
    """``fn(folder)`` run on two identical fresh blank-world copies, old coastnav swapped in for A, new for B."""
    from ff9mapkit.world import draft as D
    seed_root = C.OUT / "emitter" / "blank-seed"
    if not seed_root.exists():
        D.ensure_draft(C.SOURCE, game=C.GAME, root=C.guard(seed_root), disc=9)
    seed = D.draft_path(C.SOURCE, root=seed_root, disc=9)
    A = C.copy_tree(seed, C.OUT / "emitter" / f"{label}-A")
    B = C.copy_tree(seed, C.OUT / "emitter" / f"{label}-B")
    res = {}
    for tag, folder, mod in (("old", A, old), ("new", B, new)):
        with C.use(mod):
            try:
                s, dt = _t(fn, folder)
                res[tag] = (C.canon(s, [folder]), round(dt, 2), None)
            except Exception as e:                 # noqa: BLE001 -- both must fail alike, or neither
                res[tag] = (None, None, f"{type(e).__name__}: {str(e)[:300]}")
    da, db = C.tree_digest(A), C.tree_digest(B)
    row = {"case": label, "files_equal": da == db, "files": len(da), "sea_files": len(C.sea_files(A)),
           "summary_equal": res["old"][0] == res["new"][0] and res["old"][2] == res["new"][2],
           "old_s": res["old"][1], "new_s": res["new"][1], "old_error": res["old"][2], "new_error": res["new"][2]}
    if not row["files_equal"]:
        row["differ"] = sorted(k for k in set(da) | set(db) if da.get(k) != db.get(k))[:40]
    if not row["summary_equal"]:
        row["old"], row["new"] = res["old"][0], res["new"][0]
    print(f"  {label:26s} files {'==' if row['files_equal'] else '!='} ({row['files']}, sea {row['sea_files']}) "
          f"summary {'==' if row['summary_equal'] else '!='}  old {row['old_s']}s new {row['new_s']}s "
          f"{row['old_error'] or ''}", flush=True)
    return row


def phase_emitter(old, new, which=None):
    from ff9mapkit.world import island as I
    from ff9mapkit.world import prefab as PF
    T9 = dict(target_disc=9, all_sea_target=True, game=str(C.GAME), skip_mirror=True)
    cases = {
        "island-r72": lambda f: I.landmass(str(f), center=(800.0, -672.0), seed=17.0, base_radius=72.0, **T9),
        "island-seam": lambda f: I.landmass(str(f), center=(1530.0, -1060.0), seed=4.0, base_radius=40.0, **T9),
        "island-r100-lobes3-cliffs": lambda f: I.landmass(str(f), center=(1150.0, -420.0), seed=9.0,
                                                          base_radius=100.0, lobes=3,
                                                          coastnav_policy="cliffs-refuse", **T9),
        "island-bigc": lambda f: I.landmass(str(f), sketch=big_c(), seed=5.0, **T9),
        "prefab-meadow": lambda f: PF.place("meadow-grove-isle", (4, 4), str(f), game=str(C.GAME), skip_mirror=True,
                                            stack=(), target_disc=9, log=lambda *a: None),
    }
    rows = [_emit_pair(old, new, k, v) for k, v in cases.items() if not which or k in which]
    ok = all(r["files_equal"] and r["summary_equal"] and not r["old_error"] for r in rows)
    return {"rows": rows, "ok": ok}


# ---------------------------------------------------------------- prefab
def phase_prefab(old, new):
    from ff9mapkit.world import prefab as PF
    rows = []
    for p in PF.load_catalog():
        if not PF.stamped_nav(p):
            continue
        cell = PF.source_cell(p)
        got = {}
        for tag, mod in (("old", old), ("new", new)):
            with C.use(mod):
                st, dt = _t(PF.stage, p, cell, game=str(C.GAME))
                got[tag] = (st["fingerprint"], C.canon(st["nav"]), st["blocks"], round(dt, 1))
        row = {"prefab": p["name"], "cell": list(cell), "fingerprint_equal": got["old"][0] == got["new"][0],
               "nav_equal": got["old"][1] == got["new"][1], "blocks_equal": got["old"][2] == got["new"][2],
               "matches_catalog": got["new"][0] == p["fingerprint"], "nav": got["new"][1],
               "old_s": got["old"][3], "new_s": got["new"][3]}
        rows.append(row)
        print(f"  {p['name']:20s} fp {'==' if row['fingerprint_equal'] else '!='} nav "
              f"{'==' if row['nav_equal'] else '!='} {row['nav']} catalog {'==' if row['matches_catalog'] else '!='}"
              f"  old {row['old_s']}s new {row['new_s']}s", flush=True)
    ok = all(r["fingerprint_equal"] and r["nav_equal"] and r["blocks_equal"] and r["matches_catalog"] for r in rows)
    return {"rows": rows, "ok": ok}


def main():
    phases = sys.argv[1:] or ["live", "build", "scratch", "emitter", "prefab"]
    old, new = C.load_old(), C.load_new()
    assert old is not new and Path(old.__file__).read_bytes() != Path(new.__file__).read_bytes()
    print(f"old = {old.__file__}\nnew = {new.__file__}", flush=True)
    which = [a.split("=", 1)[1] for a in phases if a.startswith("only=")]
    for ph in (p for p in phases if not p.startswith("only=")):
        print(f"==== {ph}", flush=True)
        t = time.perf_counter()
        try:
            fn = globals()[f"phase_{ph}"]
            res = fn(old, new, which) if ph == "emitter" else fn(old, new)
        except Exception:                        # noqa: BLE001
            res = {"ok": False, "error": traceback.format_exc()}
            print(res["error"], flush=True)
        res["wall_s"] = round(time.perf_counter() - t, 1)
        C.save(f"{ph}.json", res)
        print(f"==== {ph}: ok={res.get('ok')} ({res['wall_s']}s)", flush=True)


if __name__ == "__main__":
    main()

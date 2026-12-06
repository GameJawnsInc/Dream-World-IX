"""Lane coastnav: THE IDENTITY HARNESS -- the stamp at the base commit (git, loaded beside the new one) against this
worktree's stamp, on real data. EXACT = the same summary (order-sensitive repr), the same bytes in every file (the
ledger's rows included, only their utc dropped), the same exception and message where the input is broken.

  live      read-only: stamp(deploy=False) over every deployed sea cell of the LIVE FF9CustomMap-world, discs 1 and 4,
            both policies (the folder's world tree is hashed before and after: a concurrent edit voids the phase);
            then BYTES: a fresh draft of the live folder (discs 1 and 4, copied under out/), stamped on twin copies,
            disc 1 and disc 4 each -- every vertex's class compared, not only the per-class counts
  build     scratch bases under out/perf/coastnav/: a blank-world (disc 9) draft and a disc-1 draft of the live folder,
            islands of several radii and lobes minted UNSTAMPED (coastnav=False), a drawn C ~380u across, islands whose
            blocks straddle the x seam (columns 23/0), meadow-grove-isle placed on the blank world, a carry prefab
            placed on disc 1 -- every mint base1 was ever built with, in its order, so the script regenerates it
  scratch   on each base: deploy=False old vs new, both policies; then deploy=True on two identical copies (old on
            one, new on the other) -- land-anywhere, cliffs-refuse on top, land-anywhere again -- every file
            byte-equal, summaries equal; then deploy=False again on the stamped copies
  beach     STOCK LOW GROUND: real gentle beaches (the minted worlds hold almost no low ground, so the low-side
            logic -- the locale's order, the split's self-witness, near() over the lows -- never decides there). The
            stock sea parts of beach cells on discs 1 and 4 are copied as overrides into a scratch folder and stamped
            read-only and on twins; the phase records how much low ground the scans saw, compares each cell's ground
            split with the base's, and runs the base's _locale_of / plain any() scans against _Ground.locale / near
            on that real ground at the probes that decide by order (lattice midpoints: exact high/low ties)
  emitter   the Accept path end to end: an island mint (coastnav on) / a prefab placement into two identical fresh
            blank-world copies with the OLD coastnav swapped in for one and the new for the other: every file and
            the mint's summary equal
  prefab    the catalog's island prefabs staged at their catalog sites (prefab.stage: the compose's stamp and
            nav_settled) old vs new: fingerprints, nav dicts equal, and equal to the catalog's fingerprint
  errors    broken inputs, synthetic: an all-land cell beside an unreadable neighbour, sea parts cut short or with a
            negative count, NaN tangents, out-of-range indices -- the same exception and message, or the same
            summary and bytes; and the ground query asked as float / int / numpy float32 / float64 in both orders
            through ONE loader -- each type's own answer, as the old scan gives it

THE DISC-4 MIRROR does not run here: a deploy's auto_mirror finds no game under a scratch copy and reports NOT RUN
(the same for old and new; its report is in the compared summary). Disc 4 is covered by stamping disc 4 directly.

    python studies/overworld-editor/perf/coastnav_identity.py <phase> [...]   -> out/perf/coastnav/<phase>.json
"""
from __future__ import annotations

import math
import random
import shutil
import struct
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import coastnav_common as C  # noqa: E402

POLICIES = ("land-anywhere", "cliffs-refuse")
PASSES = POLICIES + ("land-anywhere",)     # each policy, then back: a restamp of stamped bytes, byte-compared too
B9 = C.OUT / "base9"            # the blank-world scratch base (a draft folder made by ensure_draft)
B1 = C.OUT / "base1"            # the disc-1 scratch base


def _t(fn, *a, **k):
    t = time.perf_counter()
    out = fn(*a, **k)
    return out, time.perf_counter() - t


def _row_ok(r) -> bool:
    return r.get("ok", True) and r.get("files_equal", True) and r.get("summary_equal", True)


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


# ---------------------------------------------------------------- twins
def deploy_pair(old, new, src, disc, label, passes=PASSES, *, cells=None):
    """Copies A/B of ``src``; stamp(deploy=True) old on A, new on B, pass after pass; byte + summary equality."""
    A = C.copy_tree(src, C.OUT / "pair" / f"{label}-A")
    B = C.copy_tree(src, C.OUT / "pair" / f"{label}-B")
    rows = []
    for policy in passes:
        so, to = _t(old.stamp, str(A), disc=disc, cells=cells, policy=policy, deploy=True, game=str(C.GAME),
                    backup=False)
        sn, tn = _t(new.stamp, str(B), disc=disc, cells=cells, policy=policy, deploy=True, game=str(C.GAME),
                    backup=False)
        da, db = C.tree_digest(A), C.tree_digest(B)
        same_files = da == db
        same_sum = C.canon(so, [A]) == C.canon(sn, [B])
        n_written = len(so.get("written") or [])
        mirror = so.get("mirror") or {}
        rows.append({"case": label, "disc": disc, "policy": policy, "deploy": True, "files_equal": same_files,
                     "summary_equal": same_sum, "written": n_written, "files": len(da),
                     "sea_files": len(C.sea_files(A)), "totals": {str(k): v for k, v in so["totals"].items()},
                     "mirror": str(mirror)[:160], "old_s": round(to, 2), "new_s": round(tn, 2)})
        print(f"  {label:20s} deploy disc {disc} {policy:14s} files {'==' if same_files else '!='} summary "
              f"{'==' if same_sum else '!='} written {n_written:3d} totals {so['totals']}  old {to:6.2f}s "
              f"new {tn:6.2f}s", flush=True)
        if not same_files:
            rows[-1]["differ"] = sorted(k for k in set(da) | set(db) if da.get(k) != db.get(k))[:40]
        if not same_sum:
            rows[-1]["old"], rows[-1]["new"] = C.canon(so, [A]), C.canon(sn, [B])
    return A, B, rows


# ---------------------------------------------------------------- live
def phase_live(old, new):
    from ff9mapkit.world import draft as D
    before = C.tree_digest(world_tree(C.SOURCE))
    rows = []
    for disc in (1, 4):
        n = len(new.deployed_sea_cells("FF9CustomMap-world", disc, str(C.GAME)))
        print(f"live FF9CustomMap-world disc {disc}: {n} deployed sea cells", flush=True)
        rows += compare_readonly(old, new, "FF9CustomMap-world", disc, f"live disc{disc} ({n} cells)")
    # the same data at BYTE level: a fresh copy of the live world tree, each disc stamped on twins
    copy_root = C.guard(C.OUT / "livecopy")
    if copy_root.exists():
        shutil.rmtree(copy_root)
    src = D.ensure_draft(C.SOURCE, game=C.GAME, root=copy_root, disc=1)
    print(f"live copy = {src}", flush=True)
    for disc in (1, 4):
        rows += deploy_pair(old, new, src, disc, f"live-d{disc}")[2]
    after = C.tree_digest(world_tree(C.SOURCE))
    return {"rows": rows, "ok": all(_row_ok(r) for r in rows), "live_unchanged_during_phase": before == after,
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
    # every mint base1 has been built with, in its order: the first six (three of them refused by the live folder's
    # own content -- kept, a refusal writes nothing), the carry prefab, then the three that replaced the refusals,
    # one of them across the x seam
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
    for label, kw in (("r56 lobes2 seed7 (64,-864)", dict(center=(64.0, -864.0), seed=7.0, base_radius=56.0,
                                                          lobes=2)),
                      ("r40 seed13 (160,-288)", dict(center=(160.0, -288.0), seed=13.0, base_radius=40.0)),
                      ("r50 lobes3 seed11 (320,-1184)", dict(center=(320.0, -1184.0), seed=11.0, base_radius=50.0,
                                                             lobes=3))):
        _mint(d1, label, log1, **kw)
    return {"base9": str(d9), "base1": str(d1), "log9": log9, "log1": log1}


def _bases():
    from ff9mapkit.world import draft as D
    return [(D.draft_path(C.SOURCE, root=B9, disc=9), 9, "base9"), (D.draft_path(C.SOURCE, root=B1, disc=1), 1,
                                                                    "base1")]


# ---------------------------------------------------------------- scratch
def phase_scratch(old, new):
    out = []
    for src, disc, label in _bases():
        print(f"{label}: {src}", flush=True)
        out += compare_readonly(old, new, src, disc, f"{label} unstamped")
        A, B, rows = deploy_pair(old, new, src, disc, label)
        out += rows
        # the stamped copies, read-only again (the settled re-stamp: most cells hold their classes already)
        out += compare_readonly(old, new, A, disc, f"{label} stamped (A)")
    return {"rows": out, "ok": all(_row_ok(r) for r in out)}


# ---------------------------------------------------------------- beach (stock low ground)
#: stock beach cells with the most LOW ground beside water (disc 1 census: 57-310 low samples each), in clusters so
#: the scans also cross between copied cells: the east coast (19-20, 4-7), the west (3-4, 11-13), the south (13-17,
#: 15-16)
BEACH_CELLS = ((20, 4), (20, 5), (20, 6), (20, 7), (19, 5), (3, 11), (3, 12), (3, 13), (4, 13), (13, 15), (16, 15),
               (16, 16), (17, 15))


def _beach_folder() -> Path:
    from ff9mapkit.world import extract as W
    from ff9mapkit.world import mesh as M
    folder = C.guard(C.OUT / "beach" / "FF9CustomMap-beach")
    if folder.exists():
        shutil.rmtree(folder)
    n = 0
    for disc in (1, 4):
        parts = W.block_parts(disc=disc, game=str(C.GAME))
        for xy in BEACH_CELLS:
            for part in ("Sea1", "Sea2", "Sea3", "Sea4", "Sea5"):
                if part.lower() not in parts.get(xy, ()):
                    continue
                bm = W.read_block(*xy, disc=disc, part=part.lower(), game=str(C.GAME))
                p = world_tree(folder) / f"Disc{disc}" / "0_1" / f"r{xy[1]}" / f"Block[{xy[0]}][{xy[1]}] {part}.ff9mesh"
                M.write_ff9mesh(bm, C.guard(p))
                n += 1
    print(f"beach folder = {folder} ({n} stock sea parts copied)", flush=True)
    return folder


def _ground_tests(old, new, lows, highs, rng):
    """The per-triangle tests on REAL ground, probed where they are hardest: beside every LOW sample, at the lattice
    midpoints (exactly equidistant from two samples, so a high/low tie decides by the scan's order), and at random
    points; reaches across the belt, fringe and locale scales. Old = the base's own _locale_of and plain any() scans.
    Returns (probes, mismatches, ties) -- ``ties``: midpoint probes whose nearest high and low are equally near."""
    G = new._Ground(lows, highs)
    probes = [(gx + dx, gz + dz) for gx, gz in lows for dx, dz in ((1.0, 0.0), (-1.0, 0.0), (0.0, 1.0), (0.0, -1.0),
                                                                   (1.0, 1.0), (-1.0, -1.0))]
    xs = [p[0] for p in lows + highs] or [0.0]
    zs = [p[1] for p in lows + highs] or [0.0]
    probes += [(rng.uniform(min(xs), max(xs)), rng.uniform(min(zs), max(zs))) for _ in range(300)]
    bad = ties = 0
    for px, pz in probes:
        bad += old._locale_of(px, pz, lows, highs) is not G.locale(px, pz)
        dh = min((math.hypot(old._tdx(px % old.WORLD_W, gx), pz - gz) for gx, gz in highs), default=None)
        dl = min((math.hypot(old._tdx(px % old.WORLD_W, gx), pz - gz) for gx, gz in lows), default=None)
        ties += dh is not None and dh == dl and dh < 7.0
        for r in (old.BELT_R, old.FRINGE_R, 7.0, 40.0):
            for which, pts in ((False, lows), (True, highs)):
                want = any(math.hypot(old._tdx(px, gx), pz - gz) <= r for gx, gz in pts)
                bad += want != G.near(px, pz, which, r)
    return len(probes), bad, ties


def phase_beach(old, new):
    folder = _beach_folder()
    rows, seen = [], {}
    rng = random.Random(8)
    for disc in (1, 4):
        lo_ld = old._Loader(str(folder), disc, str(C.GAME))
        ld = new._Loader(str(folder), disc, str(C.GAME))
        lows = highs = probes = bad = ties = 0
        grounds_equal = True
        for xy in new.deployed_sea_cells(str(folder), disc, str(C.GAME)):
            lo, hi = new._cell_grounds(ld, *xy)
            grounds_equal &= repr(old._cell_grounds(lo_ld, *xy)) == repr((lo, hi))      # the split, in order
            lows, highs = lows + len(lo), highs + len(hi)
            n, b, t = _ground_tests(old, new, lo, hi, rng)
            probes, bad, ties = probes + n, bad + b, ties + t
        seen[f"disc{disc}"] = {"low_samples": lows, "high_samples": highs}
        print(f"  disc {disc}: the ground scans see {lows} LOW and {highs} HIGH samples; cell grounds "
              f"{'==' if grounds_equal else '!='}; {probes} probes ({ties} high/low ties), {bad} differ", flush=True)
        rows.append({"case": f"beach disc{disc} ground tests", "ok": grounds_equal and bad == 0 and ties > 0,
                     "grounds_equal": grounds_equal, "probes": probes, "ties": ties, "mismatches": bad})
        rows += compare_readonly(old, new, folder, disc, f"beach disc{disc}")
        rows += deploy_pair(old, new, folder, disc, f"beach-d{disc}")[2]
    ok = all(_row_ok(r) for r in rows) and all(v["low_samples"] > 500 for v in seen.values())
    return {"rows": rows, "ground": seen, "ok": ok}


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


# ---------------------------------------------------------------- errors (synthetic broken inputs)
def mesh_bytes(verts, tris, ids, *, version=1, vcount=None):
    """A minimal F9WM mesh (positions + tangents, flags=4); tangent.x of each vertex = ``ids[k]`` (one per vertex)."""
    idx = [k for t in tris for k in t]
    out = bytearray(b"F9WM" + struct.pack("<iiii", version, len(verts) if vcount is None else vcount, len(idx), 4))
    for v in verts:
        out += struct.pack("<3f", *v)
    for t in ids:
        out += struct.pack("<4f", float(t), 0.0, 0.0, 0.0)
    out += struct.pack(f"<{len(idx)}i", *idx)
    return bytes(out)


_QUAD = [(0.0, 0.0, 0.0), (64.0, 0.0, 0.0), (0.0, 0.0, -64.0), (64.0, 0.0, -64.0)]
STUB = mesh_bytes([(0.0, -9.0, 0.0), (1.0, -9.0, 0.0), (0.0, -9.0, -1.0)], [(0, 1, 2)], [1, 1, 1])
LAND = mesh_bytes([(x, 3.0, z) for x, _, z in _QUAD], [(0, 1, 2), (1, 3, 2)], [13 << 2] * 4)
SEA = mesh_bytes(_QUAD, [(0, 2, 1), (1, 2, 3)], [57 << 2] * 4)
HALF = mesh_bytes([(0.0, 3.0, 0.0), (64.0, 3.0, 0.0), (0.0, 3.0, -64.0)], [(0, 1, 2)], [13 << 2] * 3)


def _v2(data, **edit):
    """``data`` as version 2 (disc 1/4's stacked reader skips it as unreadable, so the stamp's own reads are reached),
    then cut (``cut=n``) or with a forged vertex count (``vcount=n``)."""
    b = bytearray(data)
    struct.pack_into("<i", b, 4, 2)
    if "vcount" in edit:
        struct.pack_into("<i", b, 8, edit["vcount"])
    if "cut" in edit:
        b = b[:edit["cut"]]
    return bytes(b)


def _error_cases():
    """``name -> (disc, cells, {(cell, part): bytes})``."""
    v_nan = mesh_bytes(_QUAD, [(0, 2, 1), (1, 2, 3)], [57 << 2, float("nan"), 57 << 2, 57 << 2])
    v_inf = mesh_bytes(_QUAD, [(0, 2, 1), (1, 2, 3)], [57 << 2, 57 << 2, float("inf"), 57 << 2])
    oob = mesh_bytes(_QUAD, [(0, 2, 1), (1, 2, 9)], [57 << 2] * 4)
    neg = mesh_bytes(_QUAD, [(0, 2, 1), (1, 2, -1)], [57 << 2] * 4)
    shore = {((5, 4), "Sea4"): SEA, ((5, 4), "Sea1"): STUB, ((4, 4), "Terrain"): LAND, ((4, 4), "Sea1"): STUB}
    cases = {}
    for disc in (9, 1):
        for kind, bad in (("version", _v2(LAND)), ("cut", LAND[:40])):
            files = {((10, 10), "Sea1"): STUB, ((10, 10), "Terrain"): LAND, ((11, 10), "Terrain"): bad}
            cases[f"d{disc} all-land beside a {kind} neighbour"] = (disc, [(10, 10)], files)
            cases[f"d{disc} all-land beside a {kind} neighbour, every cell"] = (disc, None, files)
    for label, bad in (("cut in its verts", _v2(SEA, cut=20 + 12 * 2 + 5)), ("cut in its tangents", _v2(SEA, cut=80)),
                       ("vcount -1", _v2(SEA, vcount=-1)), ("vcount 1000", _v2(SEA, vcount=1000)),
                       ("vcount 3", _v2(SEA, vcount=3)), ("v2 whole", _v2(SEA))):
        cases[f"d1 sea part {label}"] = (1, [(5, 4)], {**shore, ((5, 4), "Sea4"): bad})
    for label, bad in (("nan tangent", v_nan), ("inf tangent", v_inf), ("index past vcount", oob),
                       ("index -1", neg)):
        cases[f"d9 sea part {label}"] = (9, None, {**shore, ((5, 4), "Sea4"): bad})
        cases[f"d1 sea part {label} (v2)"] = (1, None, {**shore, ((5, 4), "Sea4"): _v2(bad)})
    cases["d9 a stub-only cell beside a half-land cell"] = (9, None, {((6, 4), "Sea1"): STUB, ((6, 4), "Sea4"): SEA,
                                                                    ((7, 4), "Terrain"): HALF,
                                                                    ((7, 4), "Sea1"): STUB})
    return cases


def _outcome(fn, root=None):
    """``("ok", result)`` or ``(exception type, message)``, the folder ``root`` (if any) replaced in either, so two
    twin folders compare equal."""
    try:
        got = fn()
        return ("ok", got if root is None else C.canon(got, [root]))
    except Exception as e:                       # noqa: BLE001 -- the outcome IS the exception, compared
        return (type(e).__name__, str(e) if root is None else C.canon(str(e), [root]))


def _query_types(old, new, root):
    """The ground query asked as float / int / numpy float32 / float64, in both orders, through ONE new loader
    (whose memo would share an entry between equal keys) against a fresh old loader per type."""
    import numpy as np
    rng = random.Random(4)
    for (bx, by) in ((5, 3), (23, 3), (0, 3)):
        for part, y0 in (("Terrain", 2.0), ("Sea4", 0.0), ("Object", 4.0)):
            verts, tris, ids = [], [], []
            for _ in range(60):
                cx, cz = rng.uniform(0, 64), rng.uniform(-64, 0)
                pts = [(cx + rng.uniform(-14, 14), y0 + rng.uniform(-3, 3), cz + rng.uniform(-14, 14))
                       for _ in range(3)]
                base = len(verts)
                verts += pts
                tris.append((base, base + 1, base + 2))
                ids += [rng.choice((57 << 2, 13 << 2, 4078, 53 << 2))] * 3
            p = C.guard(world_tree(root / "MOD") / "Disc9" / "0_1" / f"r{by}" / f"Block[{bx}][{by}] {part}.ff9mesh")
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(mesh_bytes(verts, tris, ids))
    pts = [(bx * 64.0 + rng.uniform(-1, 65), -3 * 64.0 - rng.uniform(-1, 65)) for bx in (5, 23, 0) for _ in range(150)]
    pts = [(float(np.float32(x)), float(np.float32(z))) for x, z in pts] + [(327.0, -457.0), (1500.0, -200.0)]
    kinds = {"float": float, "int": lambda v: int(v) if float(v).is_integer() else float(v), "f32": np.float32,
             "f64": np.float64}
    diffs = asked = hits = 0
    for order in (("float", "f32"), ("f32", "float"), ("f64", "float"), ("float", "f64"), ("int", "float"),
                  ("float", "int")):
        ln = new._Loader("MOD", 9, str(root))
        lo = {k: old._Loader("MOD", 9, str(root)) for k in order}
        for x, z in pts:
            for k in order:
                q = (kinds[k](x), kinds[k](z))
                a = _outcome(lambda: old._query_top(lo[k], *q))
                b = _outcome(lambda: new._query_top(ln, *q))
                asked += 1
                hits += a[0] == "ok" and a[1] is not None
                diffs += repr(a) != repr(b)
    return {"asked": asked, "hits": hits, "diffs": diffs}


def phase_errors(old, new):
    rows = []
    base = C.guard(C.OUT / "errors")
    if base.exists():
        shutil.rmtree(base)
    for name, (disc, cells, files) in _error_cases().items():
        slug = "".join(ch if ch.isalnum() else "-" for ch in name)
        roots = {}
        for tag in ("old", "new"):
            root = base / slug / tag
            for (cell, part), data in files.items():
                p = C.guard(world_tree(root / "MOD") / f"Disc{disc}" / "0_1" / f"r{cell[1]}"
                            / f"Block[{cell[0]}][{cell[1]}] {part}.ff9mesh")
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(data)
            roots[tag] = root
        got = {}
        for tag, mod in (("old", old), ("new", new)):
            root = roots[tag]
            ro = _outcome(lambda: mod.stamp("MOD", disc=disc, cells=cells, deploy=False, game=str(root)), root)
            dep = _outcome(lambda: mod.stamp("MOD", disc=disc, cells=cells, deploy=True, game=str(root),
                                             backup=False), root)
            got[tag] = (ro, dep, C.tree_digest(root))
        same = got["old"] == got["new"]
        rows.append({"case": name, "ok": same, "readonly": got["old"][0][0], "deploy": got["old"][1][0],
                     "message": str(got["old"][0][1])[:120]})
        print(f"  {name:48s} {'OK ' if same else 'DIFF'} read-only {got['old'][0][0]:8s} deploy {got['old'][1][0]:8s} "
              f"{str(got['old'][0][1])[:70]}", flush=True)
        if not same:
            rows[-1]["old"], rows[-1]["new"] = repr(got["old"][:2])[:600], repr(got["new"][:2])[:600]
    q = _query_types(old, new, C.guard(base / "query-types"))
    print(f"  query types: {q['asked']} asks, {q['hits']} hits, {q['diffs']} differ", flush=True)
    rows.append({"case": "query types", "ok": q["diffs"] == 0 and q["hits"] > 300, **q})
    return {"rows": rows, "ok": all(r["ok"] for r in rows)}


def main():
    phases = sys.argv[1:] or ["live", "build", "scratch", "beach", "emitter", "prefab", "errors"]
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

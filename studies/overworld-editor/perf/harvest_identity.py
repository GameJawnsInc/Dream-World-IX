"""The wall-cycle harvest's texel rule (coastmorph._harvest_wall_cycles) held to the code before it, on real data.

The rule: a window's own 4-phase wall U cycle is read only from a wall the game authored -- every left-column U the
harvest reads sits on the rock atlas's texel grid (a whole number of 1/1024 steps; one 64px tile is 0.0625). A minted
wall's U runs by along-shore length (island.ROCK_DENSITY) and falls between texels; on minted bytes the harvest
clustered fake cycles (0.7421/0.7615/0.8057/0.8265) that the ramp check let through, because with one gap per phase the
ramp check only asks that the four gaps sit in four different slots.

WHY NOT THE CYCLE'S SPACING (the first attempt, 36219304: "4 phases one tile apart, each within half a tile of its
slot"): stock windows a user can pick build with cycles that are NOT one tile apart -- (21,9) 0.752/0.7598/0.8164/0.8242
spreads 0.115, (6,15) 0.6992/0.8242/0.8379/0.8906 spreads exactly one tile -- looser than the minted fakes (0.088-0.103).
That rule turned gates-clean stock morphs into refusals (`subwin --new 36219304` shows every one). No spacing test can
keep those and refuse the fakes; the texel grid does both, and the proof that it changes no stock window is COMPLETE:
the ``texel`` mode reads every wall vertex of the stock map, so no window anyone can pick on stock can trip it.

OLD = the package at BASE (``git archive`` into out/perf/harvest/oldpkg), NEW = this worktree's package (or, with
``--new REV``, the package at REV). Each side runs in its OWN process (one package per process, ``ff9mapkit.__file__``
asserted).

  texel    every cliff-wall (topo-58) vertex of every block of discs 1 and 4, at the walk LOD (0_1) and the far LOD
           (0_2): its U and V off the 1/1024 grid. All on the grid = the rule cannot refuse a stock window. One process.
  scan     ``coastscan.scan_block`` over all 480 blocks of disc 1 and of disc 4, old vs new: every window (its kind,
           ends, run, length), every verb's ceiling, certified window and binding refusal. Disc 1 is exactly
           ``world-morphs --all``. For disc 4 the probes also build and certify on disc 4's own bytes (the scanner
           itself hands its builders no disc; the coast card's disc-4 call does). Beside it, the HARVEST LOG: every
           call the scan makes into the harvest, in order, with what it returned and the cycle the builder accepts
           (a replica of its choice), plus a DIRECT census (the harvest on every cliff run the scan discovers). All of
           it must be identical. Run it first: ``subwin`` reads the cliff runs it found.
  subwin   every sub-window (two gaps or more) of every stock cliff run the scan found, discs 1 and 4: the windows a
           user picks by hand (``world-transplant --in-place --cliff-headland x0,z0:x1,z1:d``, a ``world-fuse``
           [[morph]] row). Where the grass phases leave the harvest to decide: what it returns and the cycle the builder
           accepts, old vs new -- identical.
  atrisk   every sub-window whose ACCEPTED cycle is off the one-tile lattice (those a spacing rule refused), both
           discs: cliff-headland 2/3/4/6, cliff-bay 2/3/4 and cliff-lobes 2,-2/3/-2 built by each
           side (tweak digests or refusal words), and every one that builds run through the REAL CLI as an in-place
           dry run (the full output and rc, an empty scratch mod folder). Identical.
  minted   the research pass's sketch "B" (disc 1, blocks (1..3, 3..5)) minted into a scratch folder by each side,
           its eight decoded windows: the harvest and the structural verbs, old vs new, and how many of each window's
           U values sit on the grid. The fakes must harvest on the old side and not on the new; the minted bytes
           themselves must be the same.
  break    a one-token break of the new rule (``if not _texel_exact`` -> ``if _texel_exact``) on a copy of the new
           package: the scan over the blocks whose windows reach the harvest, and the sub-window census over the
           first shard of disc 1's runs. Both must DIFFER from the old side.

Nothing is written under the install: every output, the old package and the minted/scratch folders live under
out/perf/harvest/.

    py studies/overworld-editor/perf/harvest_identity.py texel
    py studies/overworld-editor/perf/harvest_identity.py scan [--shards 3] [--discs 1,4] [--base REV] [--new REV]
    py studies/overworld-editor/perf/harvest_identity.py subwin [--shards 3] [--base REV] [--new REV]
    py studies/overworld-editor/perf/harvest_identity.py atrisk [--shards 3] [--base REV] [--new REV]
    py studies/overworld-editor/perf/harvest_identity.py minted [--base REV] [--new REV]
    py studies/overworld-editor/perf/harvest_identity.py break [--shards 3] [--base REV]
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import pickle
import shutil
import subprocess
import sys
import time
from pathlib import Path

WT = Path(__file__).resolve().parents[3]
BASE = "6f88c45b"
NEW_REV = None
GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY IX")
OUT = WT / "studies" / "overworld-editor" / "out" / "perf" / "harvest"
NEW_KIT = WT / "ff9mapkit"
OLD_ROOT = OUT / "oldpkg"
OLD_KIT = OLD_ROOT / "ff9mapkit"
TEXEL = 1.0 / 1024.0
TOL = 1e-4                                               # in texels: the kit rule's own tolerance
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
#: stock walls whose OWN cycle harvests (tests/test_coastmorph.py's specimens): the comma's desert wall, the
#: crescent's (16,1) window, and the two off-lattice windows the spacing rule refused
STOCK_KNOWN = [("comma (9,6)", (9, 6), (640.0, -416.0), (620.09765625, -448.0)),
               ("crescent (16,1)", (16, 1), (1088.0, -84.0), (1024.0, -71.421875)),
               ("off-lattice (21,9)", (21, 9), (1359.1641, -608.0), (1344.0, -604.4922)),
               ("off-lattice (6,15)", (6, 15), (412.0, -990.19921875), (415.15234375, -1000.41015625))]
#: the at-risk ladder (the review's): every structural verb at the depths a user reaches for
LADDER = [("headland", (2.0, 3.0, 4.0, 6.0)), ("bay", (2.0, 3.0, 4.0)), ("lobes", ((2.0, -2.0), (3.0,), (-2.0,)))]

#: THE HARNESS MUST BE ABLE TO FAIL: the new rule inverted by deleting one token
BREAK = ("world/coastmorph.py", "    if not _texel_exact(vals):\n        return []",
         "    if _texel_exact(vals):\n        return []")


# ----------------------------------------------------------------------------------------------------- the worker

def _load(kit):
    sys.path.insert(0, str(kit))
    import ff9mapkit
    assert Path(ff9mapkit.__file__).resolve().is_relative_to(Path(kit).resolve()), ff9mapkit.__file__
    from ff9mapkit.world import coastmorph as CM, coastscan as CS, transplant as TR
    for m in (CM, CS, TR):
        assert Path(m.__file__).resolve().is_relative_to(Path(kit).resolve()), m.__file__
    return CM, CS, TR


def texel_off(u):
    """How far ``u`` sits off the 1/1024 grid, in texels (0 = on it, 0.5 = halfway between two)."""
    return abs(u / TEXEL - round(u / TEXEL))


def tile_error(us):
    """The cycle's SPREAD off a one-tile lattice (a measurement, not a rule): the 4 values mod 0.25, sorted round the
    strip, minus k tiles; max - min. 0 = exactly one tile apart. Which phase takes slot 0 does not matter (each choice
    shifts every term by the same whole tiles), so one walk is the whole answer."""
    if not us or len(us) != 4:
        return None
    r = [p - k * TILE for k, p in enumerate(sorted(u % 0.25 for u in us))]
    return round(max(r) - min(r), 6)


def _canon_u(vals, cyc):
    for u in vals:
        for u2 in (u, u - 0.25, u + 0.25):
            for c in cyc:
                if abs(u2 - c) < 0.004:
                    return c
    return None


CYC = (0.8242, 0.7617, 0.6992, 0.8867)


def grass_phases(CM, win, bk, ck, gaps):
    """How many of the grass CYC phases the window's clean gaps cover (the builder harvests only under 4)."""
    seen = set()
    for qi in range(gaps):
        if len(win.quads[qi]) != 2:
            continue
        roles = {bk[qi]: "bl", ck[qi]: "cl"}
        out = {}
        for t3 in win.quads[qi]:
            for v in t3:
                r = roles.get(CM._pk(v[0]))
                if r:
                    out.setdefault(r, v[2])
        u = _canon_u([out["bl"][0], out["cl"][0]], CYC) if "bl" in out and "cl" in out else None
        if u is not None:
            seen.add(u)
    return len(seen)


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


def worker_texel(side, kit, out_path):
    """Every stock cliff-wall vertex: on the 1/1024 grid? (the read is the same in every package; NEW runs it)"""
    CM, CS, TR = _load(kit)
    print(f"[{side} texel] {CM.__file__}", flush=True)
    res = {}
    for lod in ("0_1", "0_2"):
        for disc in (1, 4):
            n_blocks = n_tris = n_u = 0
            worst_u, worst_v, off_u, off_v = (0.0, None), (0.0, None), 0, 0
            lo, hi = 1.0, 0.0
            for bx, by in BLOCKS:
                tris = [t for t in TR.world_tris(bx, by, "terrain", disc=disc, lod=lod, game=GAME)
                        if CM.decode_id(int(round(t[0][3][0])))["topograph"] == 58]
                if not tris:
                    continue
                n_blocks += 1
                n_tris += len(tris)
                for t3 in tris:
                    for v in t3:
                        u, w = v[2]
                        n_u += 1
                        lo, hi = min(lo, u), max(hi, u)
                        ou, ow = texel_off(u), texel_off(w)
                        off_u += ou >= TOL
                        off_v += ow >= TOL
                        if ou > worst_u[0]:
                            worst_u = (ou, [bx, by, u])
                        if ow > worst_v[0]:
                            worst_v = (ow, [bx, by, w])
            key = f"disc {disc} lod {lod}"
            res[key] = {"blocks_with_wall": n_blocks, "wall_tris": n_tris, "wall_verts": n_u, "u_range": [lo, hi],
                        "u_off_grid": off_u, "v_off_grid": off_v, "worst_u_texels": worst_u, "worst_v_texels": worst_v}
            print(f"  {key}: {res[key]}", flush=True)
    Path(out_path).write_text(json.dumps(res, indent=1), encoding="utf-8")


def worker_subwin(side, kit, disc, shard, n, runs_path, out_path):
    """Every sub-window of every stock cliff run the scan found: the harvest and the accepted cycle where the grass
    phases leave it to decide. Runs are read off the scan's output so both sides walk the same list."""
    CM, CS, TR = _load(kit)
    disc, shard, n = int(disc), int(shard), int(n)
    print(f"[{side} subwin disc {disc} shard {shard}/{n}] {CM.__file__}", flush=True)
    runs = json.loads(Path(runs_path).read_text(encoding="utf-8"))
    rows, fails, subs = [], [], 0
    t = time.perf_counter()
    for ri, (b, run) in enumerate(runs):
        if ri % n != shard:
            continue
        bx, by = (int(v) for v in b.split(","))
        try:
            W = CM.CliffWindow((bx, by), run[0], run[-1], disc=disc, game=GAME)
        except Exception as e:                           # noqa: BLE001 -- recorded, identical on both sides
            fails.append([b, f"{type(e).__name__}: {str(e)[:100]}"])
            continue
        bk = [CM._pk(p) for p in W.base]
        ck = [CM._pk(p) for p in W.crease]
        nc = len(W.base)
        for i in range(nc):
            for j in range(i + 2, nc):
                subs += 1
                sub = type("Sub", (), {})()
                sub.quads = W.quads[i:j]
                sbk, sck, gaps = bk[i:j + 1], ck[i:j + 1], j - i
                if grass_phases(CM, sub, sbk, sck, gaps) >= 4:
                    continue                             # the grass CYC decides; the harvest is never asked
                r = CM._harvest_wall_cycles(sub, sbk, sck, gaps)
                acc = accepted_cycle(CM, sub, sbk, sck, gaps, r) if r else None
                rows.append([b, ri, i, j, sorted(r[0]) if r else None, len(r), acc,
                             [W.base[i][0], W.base[i][2]], [W.base[j][0], W.base[j][2]]])
    print(f"  {len(rows)} reached of {subs} sub-windows, {len(fails)} runs undecodable, "
          f"{time.perf_counter() - t:.0f}s", flush=True)
    Path(out_path).write_text(json.dumps({"subs": subs, "fails": fails, "rows": rows}), encoding="utf-8")


def _digest(tw):
    try:
        return hashlib.sha256(pickle.dumps([(type(t).__name__, getattr(t, "__dict__", repr(t))) for t in tw],
                                           protocol=4)).hexdigest()[:16]
    except Exception as e:                               # noqa: BLE001
        return f"nodigest:{type(e).__name__}"


def worker_atrisk(side, kit, shard, n, rows_path, out_path):
    """The at-risk windows: every ladder verb built by this side, and every build re-run through the real CLI."""
    CM, CS, TR = _load(kit)
    from ff9mapkit import cli
    assert Path(cli.__file__).resolve().is_relative_to(Path(kit).resolve()), cli.__file__
    shard, n = int(shard), int(n)
    print(f"[{side} atrisk shard {shard}/{n}] {CM.__file__}", flush=True)
    mod = OUT / "mods" / f"{side}-{shard}"
    assert mod.resolve().is_relative_to(OUT.resolve()) and not mod.resolve().is_relative_to(GAME.resolve())
    if mod.exists():
        shutil.rmtree(mod)
    mod.mkdir(parents=True)
    fns = {"headland": CM.cliff_headland, "bay": CM.cliff_bay, "lobes": CM.cliff_lobes}
    flags = {"headland": "--cliff-headland", "bay": "--cliff-bay", "lobes": "--cliff-lobes"}
    out = []
    for k, w in enumerate(json.loads(Path(rows_path).read_text(encoding="utf-8"))):
        if k % n != shard:
            continue
        bx, by = (int(v) for v in w["block"].split(","))
        a, b = tuple(w["start"]), tuple(w["end"])
        for verb, depths in LADDER:
            for d in depths:
                rec = {**w, "verb": verb, "depth": d}
                try:
                    tw = fns[verb]((bx, by), a, b, list(d) if isinstance(d, tuple) else d, disc=w["disc"], game=GAME)
                    rec["build"] = "BUILT " + _digest(tw)
                except ValueError as e:
                    rec["build"] = "REFUSED " + str(e).splitlines()[0][:200]
                except Exception as e:                   # noqa: BLE001
                    rec["build"] = f"EXC {type(e).__name__}: {str(e)[:160]}"
                if rec["build"].startswith("BUILT"):
                    ds = ",".join(f"{v:g}" for v in d) if isinstance(d, tuple) else f"{d:g}"
                    argv = ["world-transplant", "--mod-folder", str(mod), "--cell", f"{bx},{by}", "--donor",
                            f"{bx},{by}", "--in-place", flags[verb], f"{a[0]!r},{a[1]!r}:{b[0]!r},{b[1]!r}:{ds}",
                            "--dry-run"] + (["--disc", "4"] if w["disc"] == 4 else [])
                    so, se = io.StringIO(), io.StringIO()
                    with contextlib.redirect_stdout(so), contextlib.redirect_stderr(se):
                        try:
                            rc = cli.main(argv)
                        except SystemExit as e:
                            rc = f"exit {e.code}"
                        except Exception as e:           # noqa: BLE001
                            rc = f"EXC {type(e).__name__}: {e}"
                    txt, err = so.getvalue(), se.getvalue()
                    for form in (str(mod), mod.as_posix(), str(mod.resolve()), mod.resolve().as_posix()):
                        txt, err = txt.replace(form, "<MOD>"), err.replace(form, "<MOD>")
                    rec.update(rc=rc, clean="gates CLEAN" in txt,
                               out_sha=hashlib.sha256((txt + "\n--\n" + err).encode()).hexdigest()[:16],
                               stderr=err.strip()[-200:])
                out.append(rec)
                print(f"  {w['disc']} {w['block']} {verb} {d} {rec['build'][:60]} "
                      f"{rec.get('rc', '')} {'CLEAN' if rec.get('clean') else ''}", flush=True)
    left = sorted(p.relative_to(mod).as_posix() for p in mod.rglob("*"))
    Path(out_path).write_text(json.dumps({"rows": out, "mod_left": left}, indent=1), encoding="utf-8")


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
            us = [v[2][0] for qi in range(len(win.base) - 1) if len(win.quads[qi]) == 2
                  for t3 in win.quads[qi] for v in t3 if CM._pk(v[0]) in (bk[qi], ck[qi])]
            r = CM._harvest_wall_cycles(win, bk, ck, len(win.base) - 1)
            row.update(decoded=True, cols=len(win.base), harvested=sorted(r[0]) if r else None,
                       tile_error=tile_error(sorted(r[0]) if r else None),
                       accepted=accepted_cycle(CM, win, bk, ck, len(win.base) - 1, r),
                       u_samples=len(us), u_on_grid=sum(1 for u in us if texel_off(u) < TOL))
        except Exception as e:                           # noqa: BLE001 -- a window the decode cannot read is recorded
            row.update(decoded=False, refusal=f"{type(e).__name__}: {str(e).splitlines()[0][:140] if str(e) else ''}")
        kw = dict(size=B_SIZE, disc=1, game=GAME)
        row["cliff-bump 1"] = outcome(CM.cliff_bump, B_ANCHOR, a, b, 1.0, **kw)
        row["cliff-headland 3"] = outcome(CM.cliff_headland, B_ANCHOR, a, b, 3.0, **kw)
        row["cliff-bay 3"] = outcome(CM.cliff_bay, B_ANCHOR, a, b, 3.0, **kw)
        row["cliff-lobes 2,-2"] = outcome(CM.cliff_lobes, B_ANCHOR, a, b, (2.0, -2.0), **kw)
        rows.append(row)
        print(f"  {a}->{b} harvested={row.get('harvested')} headland: {row['cliff-headland 3'][:70]}", flush=True)
    wall = [v[2][0] for by in range(B_ANCHOR[1], B_ANCHOR[1] + B_SIZE[1])
            for bx in range(B_ANCHOR[0], B_ANCHOR[0] + B_SIZE[0]) for t3 in reader(bx, by, "terrain")
            if CM.decode_id(int(round(t3[0][3][0])))["topograph"] == 58 for v in t3]
    TR.world_tris = orig
    known = []
    for name, cell, a, b in STOCK_KNOWN:
        win = CM.CliffWindow(cell, a, b, game=GAME)
        bk = [CM._pk(p) for p in win.base]
        ck = [CM._pk(p) for p in win.crease]
        r = CM._harvest_wall_cycles(win, bk, ck, len(win.base) - 1)
        known.append({"name": name, "harvested": sorted(r[0]) if r else None, "n": len(r),
                      "tile_error": tile_error(sorted(r[0]) if r else None),
                      "accepted": accepted_cycle(CM, win, bk, ck, len(win.base) - 1, r)})
        print(f"  stock {name}: {known[-1]}", flush=True)
    Path(out_path).write_text(json.dumps({"mint": {"blocks": [list(b["block"]) for b in summ.get("blocks", [])],
                                                   "seed": seed, "s": round(mint_s, 1), "files": _tree(mod),
                                                   "wall_u": len(wall),
                                                   "wall_u_on_grid": sum(1 for u in wall if texel_off(u) < TOL)},
                                          "windows": rows, "stock": known}, indent=1), encoding="utf-8")


def worker(side, kit, out_path, mode, *rest):
    if mode == "scan":
        disc, shard, n, only = rest
        worker_scan(side, kit, disc, shard, n, only, out_path)
    elif mode == "texel":
        worker_texel(side, kit, out_path)
    elif mode == "subwin":
        disc, shard, n, runs_path = rest
        worker_subwin(side, kit, disc, shard, n, runs_path, out_path)
    elif mode == "atrisk":
        shard, n, rows_path = rest
        worker_atrisk(side, kit, shard, n, rows_path, out_path)
    else:
        worker_minted(side, kit, out_path)


# ----------------------------------------------------------------------------------------------------- the driver

def _archive(rev: str, root: Path) -> Path:
    stamp = root / "BASE"
    if stamp.is_file() and stamp.read_text().strip() == rev:
        return root / "ff9mapkit"
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True)
    tar = root.parent / f"{root.name}.tar"
    with open(tar, "wb") as f:
        subprocess.run(["git", "-C", str(WT), "archive", rev, "ff9mapkit/ff9mapkit"], stdout=f, check=True)
    subprocess.run(["tar", "-xf", str(tar), "-C", str(root)], check=True)
    tar.unlink()
    stamp.write_text(rev)
    return root / "ff9mapkit"


def ensure_old():
    _archive(BASE, OLD_ROOT)


def new_kit() -> Path:
    """This worktree's package, or the package at ``--new REV`` (e.g. 36219304, the spacing rule)."""
    return _archive(NEW_REV, OUT / f"pkg-{NEW_REV}") if NEW_REV else NEW_KIT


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
    oc, nc = old["harvest_calls"], new["harvest_calls"]
    od, nd = old["direct"], new["direct"]
    rep = {"label": label, "blocks": len(nb), "blocks_with_windows": sum(1 for r in nb.values() if r["windows"]),
           "windows": wins, "scan_errors": len(errs), "scan_error_blocks": errs[:12],
           "certified_old": len(co), "certified_new": len(cn), "certified_identical": co == cn,
           "blocks_differ": differ, "harvest_calls_old": len(oc), "harvest_calls_new": len(nc),
           "harvest_log_identical": oc == nc,
           "harvest_log_changed": [(a, b) for a, b in zip(oc, nc) if a != b][:6],
           "direct_identical": od == nd}
    for name, rows in (("calls", nc), ("direct", nd)):
        got = [r for r in rows if r.get("returned")]
        rep[f"harvested_{name}"] = len(got)
        rep[f"harvested_{name}_cycles"] = len({json.dumps(r["returned"]) for r in got})
        rep[f"harvested_{name}_blocks"] = sorted({r["block"] for r in got})
    for side, d in (("old", old), ("new", new)):
        acc = [r for r in d["harvest_calls"] if r.get("accepted")]
        rep[f"{side}_accepted_calls"] = len(acc)
        rep[f"{side}_accepted_off_lattice"] = sum(1 for r in acc if tile_error(r["accepted"]) >= TILE)
        rep[f"{side}_accepted_loosest"] = max(((tile_error(r["accepted"]), r["block"], r["accepted"]) for r in acc),
                                              default=None)
    rep["identical"] = not differ and co == cn and oc == nc and od == nd
    return rep


def _summ(rep):
    keep = ("label", "blocks", "blocks_with_windows", "windows", "scan_errors", "certified_old", "certified_new",
            "certified_identical", "blocks_differ", "harvest_calls_old", "harvest_calls_new", "harvest_log_identical",
            "harvest_log_changed", "direct_identical", "harvested_calls", "harvested_calls_cycles",
            "harvested_direct", "harvested_direct_cycles", "old_accepted_calls", "new_accepted_calls",
            "old_accepted_off_lattice", "old_accepted_loosest", "identical")
    return {k: rep[k] for k in keep if k in rep}


def main_scan(shards, discs):
    ensure_old()
    merged = run_scan((("old", OLD_KIT), ("new", new_kit())), discs, shards)
    res = {"base": BASE, "new": NEW_REV or "worktree", "discs": {}}
    for disc in discs:
        rep = compare_scan(merged[("old", disc)], merged[("new", disc)], f"disc {disc}")
        res["discs"][str(disc)] = rep
        print(json.dumps(_summ(rep), indent=1))
    hb = sorted({b for disc in discs for b in res["discs"][str(disc)]["harvested_calls_blocks"]
                 + res["discs"][str(disc)]["harvested_direct_blocks"]})
    res["harvest_blocks"] = hb
    res["all_identical"] = all(r["identical"] for r in res["discs"].values())
    (OUT / "scan-result.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    for disc in discs:                                    # the old side, for the break run and the runs list
        (OUT / f"scan-old-d{disc}.json").write_text(json.dumps(merged[("old", disc)]), encoding="utf-8")
    print(f"ALL IDENTICAL: {res['all_identical']}   (harvest reached on blocks {hb})")
    return 0 if res["all_identical"] else 1


def main_texel():
    o = OUT / "texel-result.json"
    o.unlink(missing_ok=True)
    _wait([spawn("new", new_kit(), o, "texel")])
    res = json.loads(o.read_text(encoding="utf-8"))
    ok = all(r["u_off_grid"] == 0 for r in res.values())
    print(json.dumps(res, indent=1))
    print(f"EVERY STOCK WALL U ON THE TEXEL GRID: {ok}  "
          f"({sum(r['wall_verts'] for r in res.values())} wall vertices over {len(res)} disc/LOD trees)")
    return 0 if ok else 1


def _runs(disc) -> Path:
    """The scan's cliff runs on one disc (block, run points), sorted -- the list both sides walk."""
    f = OUT / f"scan-old-d{disc}.json"
    if not f.exists():
        raise SystemExit(f"run `scan` first (no {f.name})")
    d = json.loads(f.read_text(encoding="utf-8"))
    runs = {}
    for b, row in d["blocks"].items():
        for w in row["windows"] or []:
            if w["kind"] == "cliff":
                runs.setdefault((b, json.dumps(w["run"])), w["run"])
    out = OUT / f"runs-d{disc}.json"
    out.write_text(json.dumps([[b, runs[(b, r)]] for b, r in sorted(runs)]), encoding="utf-8")
    return out


def run_subwin(sides, discs, shards, only_shard=None):
    procs, outs = [], {}
    for disc in discs:
        rp = _runs(disc)
        for side, kit in sides:
            for s in range(shards):
                if only_shard is not None and s != only_shard:
                    continue
                o = OUT / f"subwin-{side}-d{disc}-{s}.json"
                o.unlink(missing_ok=True)
                outs.setdefault((side, disc), []).append(o)
                procs.append(spawn(side, kit, o, "subwin", disc, s, shards, rp))
    _wait(procs)
    merged = {}
    for key, files in outs.items():
        m = {"subs": 0, "fails": [], "rows": []}
        for o in files:
            if not o.exists():
                raise SystemExit(f"MISSING {o} (see {o}.log)")
            d = json.loads(o.read_text(encoding="utf-8"))
            m["subs"] += d["subs"]
            m["fails"] += d["fails"]
            m["rows"] += d["rows"]
        m["rows"].sort(key=lambda r: (r[1], r[2], r[3]))
        m["fails"].sort()
        merged[key] = m
    return merged


def compare_subwin(old, new, label):
    orow = {tuple(r[1:4]): r for r in old["rows"]}
    nrow = {tuple(r[1:4]): r for r in new["rows"]}
    flips = [orow[k] for k in orow if k in nrow and orow[k][6] and not nrow[k][6]]
    gains = [nrow[k] for k in nrow if k in orow and nrow[k][6] and not orow[k][6]]
    changed = [k for k in set(orow) | set(nrow) if orow.get(k) != nrow.get(k)]
    acc_old = [r for r in old["rows"] if r[6]]
    rep = {"label": label, "sub_windows": new["subs"], "reached": len(new["rows"]), "runs_undecodable": len(new["fails"]),
           "harvested_old": sum(1 for r in old["rows"] if r[4]), "harvested_new": sum(1 for r in new["rows"] if r[4]),
           "accepted_old": len(acc_old), "accepted_new": sum(1 for r in new["rows"] if r[6]),
           "accepted_old_off_lattice": sum(1 for r in acc_old if tile_error(r[6]) >= TILE),
           "accepted_old_loosest": max(((tile_error(r[6]), r[0], r[6]) for r in acc_old), default=None),
           "flips": len(flips), "flip_windows": sorted({(r[0], json.dumps(r[6])) for r in flips})[:24],
           "gains": len(gains), "rows_changed": len(changed),
           "identical": old["rows"] == new["rows"] and old["subs"] == new["subs"] and old["fails"] == new["fails"]}
    return rep


def main_subwin(shards):
    ensure_old()
    merged = run_subwin((("old", OLD_KIT), ("new", new_kit())), (1, 4), shards)
    res = {"base": BASE, "new": NEW_REV or "worktree", "discs": {}}
    for disc in (1, 4):
        rep = compare_subwin(merged[("old", disc)], merged[("new", disc)], f"disc {disc}")
        res["discs"][str(disc)] = rep
        print(json.dumps(rep, indent=1))
        (OUT / f"subwin-old-d{disc}.json").write_text(json.dumps(merged[("old", disc)]), encoding="utf-8")
    res["all_identical"] = all(r["identical"] for r in res["discs"].values())
    name = f"subwin-result{'-' + NEW_REV if NEW_REV else ''}.json"
    (OUT / name).write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(f"ALL IDENTICAL: {res['all_identical']}")
    return 0 if res["all_identical"] else 1


def main_atrisk(shards, per_block=None):
    ensure_old()
    rows = []
    for disc in (1, 4):
        f = OUT / f"subwin-old-d{disc}.json"
        if not f.exists():
            raise SystemExit(f"run `subwin` first (no {f.name})")
        per = {}
        for r in json.loads(f.read_text(encoding="utf-8"))["rows"]:
            if r[6] and tile_error(r[6]) >= TILE:
                per.setdefault(r[0], []).append(r)
        for b, lst in sorted(per.items()):
            lst.sort(key=lambda r: (-(r[3] - r[2]), r[1], r[2]))          # the widest windows first
            for r in lst[:per_block]:                                    # None = every one
                rows.append({"disc": disc, "block": b, "gaps": r[3] - r[2], "start": r[7], "end": r[8],
                             "accepted": r[6], "tile_error": tile_error(r[6])})
    rp = OUT / "atrisk-rows.json"
    rp.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print(f"{len(rows)} at-risk windows, {sum(len(d) for _, d in LADDER)} builds each", flush=True)
    procs, outs = [], {}
    for side, kit in (("old", OLD_KIT), ("new", new_kit())):
        for s in range(shards):
            o = OUT / f"atrisk-{side}-{s}.json"
            o.unlink(missing_ok=True)
            outs.setdefault(side, []).append(o)
            procs.append(spawn(side, kit, o, "atrisk", s, shards, rp))
    _wait(procs)
    got = {}
    for side, files in outs.items():
        rr, left = [], []
        for o in files:
            if not o.exists():
                raise SystemExit(f"MISSING {o} (see {o}.log)")
            d = json.loads(o.read_text(encoding="utf-8"))
            rr += d["rows"]
            left += d["mod_left"]
        rr.sort(key=lambda r: (r["disc"], r["block"], r["start"], r["verb"], json.dumps(r["depth"])))
        got[side] = (rr, left)
    old, new = got["old"][0], got["new"][0]
    diff = [(a, b) for a, b in zip(old, new) if a != b]
    res = {"base": BASE, "new": NEW_REV or "worktree", "windows": len(rows), "builds": len(new),
           "built_old": sum(1 for r in old if r["build"].startswith("BUILT")),
           "built_new": sum(1 for r in new if r["build"].startswith("BUILT")),
           "cli_clean_old": sum(1 for r in old if r.get("clean")), "cli_clean_new": sum(1 for r in new if r.get("clean")),
           "cli_runs": sum(1 for r in new if "rc" in r), "rows_differ": len(diff), "first_diffs": diff[:4],
           "scratch_mod_left": got["old"][1] + got["new"][1],
           "identical": len(old) == len(new) and not diff and not got["old"][1] and not got["new"][1]}
    (OUT / f"atrisk-result{'-' + NEW_REV if NEW_REV else ''}.json").write_text(json.dumps(res, indent=1),
                                                                             encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "first_diffs"}, indent=1))
    print(f"ALL IDENTICAL: {res['identical']}")
    return 0 if res["identical"] else 1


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
        print(f"BREAK scan disc {disc}: {'MISSED' if rep['identical'] else 'CAUGHT'} -- blocks differ "
              f"{len(rep['blocks_differ'])}, certified {rep['certified_old']} -> {rep['certified_new']}, "
              f"harvest log identical {rep['harvest_log_identical']}", flush=True)
    # the sub-window census, first shard of disc 1's runs, against the old side's same shard
    ensure_old()
    sw = run_subwin((("old", OLD_KIT), ("broken", kit)), (1,), shards, only_shard=0)
    srep = compare_subwin(sw[("old", 1)], sw[("broken", 1)], "BREAK subwin disc 1 shard 0")
    print(f"BREAK subwin disc 1 shard 0: {'MISSED' if srep['identical'] else 'CAUGHT'} -- accepted "
          f"{srep['accepted_old']} -> {srep['accepted_new']}, flips {srep['flips']}", flush=True)
    shutil.rmtree(kit, ignore_errors=True)
    caught = all(not v["identical"] for v in out.values()) and not srep["identical"]
    (OUT / "break-result.json").write_text(json.dumps({"base": BASE, "break": BREAK[1:], "caught": caught,
                                                       "scan": out, "subwin": srep}, indent=1), encoding="utf-8")
    print(f"BREAK CAUGHT: {caught}")
    return 0 if caught else 1


def main_minted():
    ensure_old()
    procs, outs = [], {}
    for side, kit in (("old", OLD_KIT), ("new", new_kit())):
        o = OUT / f"minted-{side}.json"
        o.unlink(missing_ok=True)
        outs[side] = o
        procs.append(spawn(side, kit, o, "minted"))
    _wait(procs)
    old, new = (json.loads(outs[s].read_text(encoding="utf-8")) for s in ("old", "new"))
    rows = []
    for o, n in zip(old["windows"], new["windows"]):
        diff = sorted(k for k in set(o) | set(n) if o.get(k) != n.get(k))
        rows.append({"window": [o["start"], o["end"]], "u_samples": n.get("u_samples"), "u_on_grid": n.get("u_on_grid"),
                     "differs": diff, "old": {k: o.get(k) for k in diff}, "new": {k: n.get(k) for k in diff}})
    res = {"base": BASE, "new": NEW_REV or "worktree",
           "mint_files_identical": old["mint"]["files"] == new["mint"]["files"],
           "mint_files": len(new["mint"]["files"]), "mint_blocks": new["mint"]["blocks"],
           "mint_wall_u": new["mint"]["wall_u"], "mint_wall_u_on_grid": new["mint"]["wall_u_on_grid"],
           "windows": rows, "stock_identical": old["stock"] == new["stock"], "stock": new["stock"],
           "old_harvested": [(o.get("harvested"), o.get("tile_error"), "accepted" if o.get("accepted") else "not accepted")
                             for o in old["windows"] if o.get("harvested")],
           "new_harvested": [n.get("harvested") for n in new["windows"] if n.get("harvested")]}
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
    if "--new" in a:
        NEW_REV = a[a.index("--new") + 1]
    OUT.mkdir(parents=True, exist_ok=True)
    mode = a[0] if a and not a[0].startswith("--") else "scan"
    shards = int(a[a.index("--shards") + 1]) if "--shards" in a else 3
    discs = tuple(int(d) for d in a[a.index("--discs") + 1].split(",")) if "--discs" in a else (1, 4)
    sys.exit({"scan": lambda: main_scan(shards, discs), "texel": main_texel, "subwin": lambda: main_subwin(shards),
              "atrisk": lambda: main_atrisk(shards), "break": lambda: main_break(shards),
              "minted": main_minted}[mode]())

"""Rung C38: shape a stretch of a minted island's coast (``world-island --coast-edit X,Z:WIDTH:DEPTH``), held to its
claims on real data. Every mode writes only under out/perf/coastedit/ (the install and its FF9CustomMap-world are read,
never written); the package is this worktree's, asserted.

  sweep      THE LAWFUL RANGES: the ring's cheap laws (sketch.coast_edit's) over a grid of widths x depths at points
             round twelve islands, then the mint itself (build + verify_landmass with the install's sea plane) over a
             sample of the grid -- out/perf/coastedit/sweep.json; the ranges sketch.EDIT_WIDTH / EDIT_DEPTH state.
  locality   real mints in memory (rolled blobs r24 to r90, one to three lobes; drawn coasts; a 380u and a 600u drawn
             C), three edits each plus one two-edit row: what changed more than FAR (12u) from the edited stretch, in
             geometry and in texture, which blocks changed, and the gates -- out/.../locality.json.
  incremental  the island with edit A, then with A and B (B far from A), the way a user adds them: what adding B
             changed more than FAR from B, and which blocks B does not reach changed (the review's finding: each edit
             was local against the UNEDITED island, but adding B re-tiled A's stretch) -- out/.../incremental.json.
  classes    the inputs an edit refuses or must honour: a relief island (refused in words), blobs with another wall
             run (the edited crest stands that run in), a seam-crossing blob, an edit leaving one coast point
             unmoved, a non-finite row number -- out/.../classes.json.
  deploy     the unedited and the edited island DEPLOYED (island.landmass) into scratch drafts, on the blank world
             (disc 9) and on disc 1: every file compared, the Sea4 (its cut and its coast-nav stamp) of every block the
             edit did not reach -- out/.../deploy.json.
  deploy-incremental  [A] then [A, B] deployed on the blank world: every block whose files differ must be within
             reach of B -- out/.../deploy-incremental.json.
  putback    the real RecipeBar edit of an island step with a mountain, a forest and a hill on it (the map's
             island-edit lab): a coast edit far from them must put them back; one that takes their ground must
             refuse in words -- out/.../putback.json.
  putback-unpinned  the same lab with all four pins broken together (the counterfactual) -- putback-unpinned-*.json.
  timing     what an edit costs the island card's own Check and Accept jobs (the unedited island's pins are built
             first) -- out/.../timing.json.
  break      THE HARNESS MUST BE ABLE TO FAIL: locality (or incremental) on copies of the package with one pin broken
             (one token each): each must be CAUGHT -- out/.../breaks.json.

The old-bytes proof is the two lane harnesses run against the base: ``island_identity.py mint|accept|break --base
6f88c45b`` and ``lanes_identity.py [--break] --base 6f88c45b``.

    py studies/overworld-editor/perf/coast_edit_identity.py <mode> [--only SUBSTR] [--procs N]
"""
from __future__ import annotations

import collections
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
WT = HERE.parents[2]
KIT = Path(os.environ.get("C38_KIT") or (WT / "ff9mapkit")).resolve()
if str(KIT) not in sys.path:
    sys.path.insert(0, str(KIT))
import ff9mapkit  # noqa: E402

assert Path(ff9mapkit.__file__).resolve().is_relative_to(KIT), ff9mapkit.__file__
from ff9mapkit.world import island as I  # noqa: E402
from ff9mapkit.world import sketch as SK  # noqa: E402

assert Path(I.__file__).resolve().is_relative_to(KIT), I.__file__
GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY IX")
SOURCE = GAME / "FF9CustomMap-world"
OUT = WT / "studies" / "overworld-editor" / "out" / "perf" / "coastedit"
FAR = 12.0


def guard(p) -> Path:
    p = Path(p).resolve()
    try:
        p.relative_to(GAME.resolve())
    except ValueError:
        return p
    raise SystemExit(f"refusing to write under the install: {p}")


def save(name, obj):
    OUT.mkdir(parents=True, exist_ok=True)
    p = guard(OUT / name)
    p.write_text(json.dumps(obj, indent=1, default=str), encoding="utf-8")
    print(f"-> {p}", flush=True)
    return p


# ----------------------------------------------------------------------------------------------------- the islands

def big_c(width, cx=800.0, cz=-640.0, n=14):
    """island_identity's drawn C, scaled to ``width`` u across."""
    r = width / (1.0 + math.cos(math.radians(30)))
    m = n // 2
    out = [(cx + r * math.cos(math.radians(30 + 300 * k / (m - 1))),
            cz + 0.8 * r * math.sin(math.radians(30 + 300 * k / (m - 1)))) for k in range(m)]
    inner = [(cx + 0.5 * r * math.cos(math.radians(330 - 300 * k / (m - 1))),
              cz + 0.4 * r * math.sin(math.radians(330 - 300 * k / (m - 1)))) for k in range(m)]
    return [(round(x * 2) / 2, round(z * 2) / 2) for x, z in out + inner]


def _at(pts, cx=672.0, cz=-608.0):
    return [(cx + x, cz + z) for x, z in pts]


SKETCHES = {                                             # test_world_sketch's shapes, and two drawn Cs
    "crescent": (_at([(0, -50), (30, -30), (40, 0), (30, 30), (0, 50), (12, 26), (18, 0), (12, -26)]), 5.0),
    "hook": (_at([(-50, 30), (-50, -30), (10, -40), (50, -10), (40, 30), (10, 34), (16, 6), (-4, -8), (-24, 0),
                  (-22, 34)]), 9.0),
    "ell": (_at([(-40, -40), (-10, -40), (-8, 10), (40, 12), (40, 40), (-40, 40)]), 7.0),
    "bar": (_at([(-70, -10), (70, -14), (72, 12), (-68, 14)]), 1.0),
    "bigC-380": (big_c(380.0), 5.0),
    "bigC-600": (big_c(600.0), 5.0),
}
BLOBS = {
    "blob-r24": dict(center=(400.0, -400.0), base_radius=24.0, seed=3.0),
    "blob-r40": dict(center=(800.0, -672.0), base_radius=40.0, seed=5.0),
    "blob-r72": dict(center=(800.0, -672.0), base_radius=72.0, seed=17.0),
    "lobes2-r88": dict(center=(700.0, -640.0), base_radius=88.0, seed=1.0, lobes=2),
    "lobes2-r40": dict(center=(500.0, -400.0), base_radius=40.0, seed=11.0, lobes=2),
    "lobes3-r46": dict(center=(344.0, -1152.0), base_radius=46.0, seed=55.0, lobes=3),
}
NAMES = list(BLOBS) + list(SKETCHES)


def island_kw(name) -> dict:
    """``build_landmass`` kwargs for an island, as ``island.landmass`` makes them (a sketch: dressed, its centre)."""
    if name in BLOBS:
        return dict(BLOBS[name])
    pts, seed = SKETCHES[name]
    ring = SK.dress(pts, seed=seed)
    return dict(center=SK.centre(ring), outline=ring, seed=seed, keep_order=SK.span(ring) <= SK.ORDER_SPAN)


def landmass_kw(name) -> dict:
    """``island.landmass`` kwargs for an island (the CLI's own)."""
    if name in BLOBS:
        return dict(BLOBS[name])
    pts, seed = SKETCHES[name]
    return dict(sketch=pts, seed=seed)


def ring_of(name):
    """(ring, radii, centre) of the unedited island: the mint's own outline call."""
    kw = island_kw(name)
    if "outline" in kw:
        return [tuple(p) for p in kw["outline"]], None, kw["center"]
    c = kw["center"]
    radii = I._blob_radii(c, kw["base_radius"], kw["seed"], kw.get("lobes", 1))
    from ff9mapkit.world import islandedit as IE
    ring = [tuple(p) for p in IE.outline(c, radius=kw["base_radius"], seed=kw["seed"], lobes=kw.get("lobes", 1))]
    return ring, radii, c


def on_coast(ring, frac, out=1.0):
    """The point a click on the coast would give: ring vertex ``frac`` of the way round, ``out`` u to sea."""
    k = int(frac * len(ring)) % len(ring)
    nx, nz = SK.outward_normals(ring)[k]
    return (round(ring[k][0] + out * nx, 1), round(ring[k][1] + out * nz, 1))


def edits_for(name):
    """[(label, [edits])]: three single edits round the coast (a push, a pull, a wide push) and one two-edit row."""
    ring, _r, _c = ring_of(name)
    p = [on_coast(ring, f) for f in (0.1, 0.4, 0.7, 0.85)]
    return [(f"push+4w32@{p[0]}", [(*p[0], 32.0, 4.0)]),
            (f"pull-5w40@{p[1]}", [(*p[1], 40.0, -5.0)]),
            (f"push+8w64@{p[2]}", [(*p[2], 64.0, 8.0)]),
            (f"two@{p[0]}+{p[3]}", [(*p[0], 24.0, 3.0), (*p[3], 48.0, -4.0)])]


# ----------------------------------------------------------------------------------------------------- locality

def _soup(built):
    """Per tri: (block, geometry key, full key, centroid xz). Keys are exact floats (the bytes' own numbers)."""
    pos, tris, meta, nrm = (built["world"][k] for k in ("pos", "tris", "meta", "nrm"))
    out = []
    for t, (blk, idall, fam, uvv) in zip(tris, meta):
        pts = tuple(tuple(pos[v]) for v in t)
        g = (blk,) + tuple(sorted(pts))
        f = (blk,) + tuple(sorted(p + tuple(uv) + tuple(nrm[v]) for p, uv, v in zip(pts, uvv, t))) + (idall, fam)
        out.append((blk, g, f, (sum(p[0] for p in pts) / 3.0, sum(p[2] for p in pts) / 3.0)))
    return out


def _block_equal(a, b) -> bool:
    return a.chan_arrays == b.chan_arrays and a.tris == b.tris and a.vcount == b.vcount


def compare_builds(base, ed) -> dict:
    """What an edit changed: tris more than FAR from every moved coast point (old or new place) that changed in
    geometry, or kept their corners but changed texture/normal; the farthest changed tri; blocks byte-identical. A
    change inside the box of a meadow decal the edit dropped (and reported) is counted apart: the decal went with
    the ground it stood on, whole."""
    o0, o1 = base["outline"], ed["outline"]
    assert len(o0) == len(o1)
    moved = [p for k in range(len(o0)) if tuple(o0[k]) != tuple(o1[k]) for p in (tuple(o0[k]), tuple(o1[k]))]
    boxes = [d["box"] for d in ed["coast_edit"]["stamps_dropped"]]
    s0, s1 = _soup(base), _soup(ed)
    g0 = collections.Counter(g for _b, g, _f, _c in s0)
    f0 = collections.Counter(f for _b, _g, f, _c in s0)
    g1 = collections.Counter(g for _b, g, _f, _c in s1)
    f1 = collections.Counter(f for _b, _g, f, _c in s1)

    def dist(c):
        return min(math.hypot(c[0] - x, c[1] - z) for x, z in moved) if moved else math.inf

    def in_drop(c):
        return any(b[0] - 1e-6 <= c[0] <= b[2] + 1e-6 and b[1] - 1e-6 <= c[1] <= b[3] + 1e-6 for b in boxes)
    far_geom = far_tex = far_decal = 0
    worst = 0.0
    for side, soup, gs, fs in (("new", s1, g0, f0), ("old", s0, g1, f1)):
        for _b, g, f, c in soup:
            if f in fs:
                continue
            d = dist(c)
            if d > FAR and in_drop(c):
                far_decal += 1
                continue
            worst = max(worst, d)
            if d > FAR:
                if g not in gs:
                    far_geom += 1
                else:
                    far_tex += 1
    reach = {}
    for blk in set(base["blocks"]) | set(ed["blocks"]):
        bx, by = blk
        x0, x1, z1, z0 = 64.0 * bx, 64.0 * bx + 64.0, -64.0 * by, -64.0 * by - 64.0
        reach[blk] = min([math.hypot(max(x0 - x, 0.0, x - x1), max(z0 - z, 0.0, z - z1)) for x, z in moved]
                         + [0.0 if (b[0] <= x1 and b[2] >= x0 and b[1] <= z1 and b[3] >= z0) else math.inf
                            for b in boxes], default=math.inf)   # a dropped decal's box counts as reached
    same = sorted(b for b in base["blocks"] if b in ed["blocks"] and _block_equal(base["blocks"][b], ed["blocks"][b]))
    changed = sorted(b for b in reach if b not in same)
    return {"moved_points": len(moved) // 2, "tris": [len(s0), len(s1)], "far_geom": far_geom, "far_tex": far_tex,
            "far_in_dropped_decal": far_decal, "farthest_change": round(worst, 2),
            "blocks_same": [list(b) for b in same],
            "blocks_changed": [list(b) for b in changed],
            "changed_beyond_reach": [list(b) for b in changed if reach[b] > FAR],
            "changed_reach": {f"{b[0]},{b[1]}": round(reach[b], 1) for b in changed}}


def _plane():
    return I._sea_plane(1, GAME)


def locality(only=""):
    plane = _plane()
    res = {}
    for name in NAMES:
        if only and only not in name:
            continue
        kw = island_kw(name)
        t = time.perf_counter()
        base = I.build_landmass(game=GAME, stamps="auto", **kw)
        tb = time.perf_counter() - t
        for label, edits in edits_for(name):
            key = f"{name}/{label}"
            try:
                t = time.perf_counter()
                ed = I.build_landmass(game=GAME, stamps="auto", coast_edits=edits, **kw)
                te = time.perf_counter() - t
            except ValueError as e:                      # a refusal is an outcome: said, not counted as local
                res[key] = {"refused": str(e)[:300]}
                print(f"{key:58s} REFUSED {str(e)[:120]}", flush=True)
                continue
            rep = I.verify_landmass(ed, sea_plane=plane)
            row = compare_builds(base, ed)
            ce = {k: v for k, v in ed["coast_edit"].items() if k != "radii"}
            row.update(clean=rep["clean"], walk=rep["walk_filter_fails"], open=rep["open_edges"],
                       lip_streaks=rep["lip_streaks"], base_s=round(tb, 2), edit_s=round(te, 2), coast_edit=ce)
            res[key] = row
            print(f"{key:58s} clean={rep['clean']!s:5s} far geom {row['far_geom']} tex {row['far_tex']} "
                  f"(decal {row['far_in_dropped_decal']}) "
                  f"farthest {row['farthest_change']:5.1f}u blocks changed {len(row['blocks_changed'])}"
                  f"/{len(set(map(tuple, row['blocks_same'])) | set(map(tuple, row['blocks_changed'])))} "
                  f"beyond reach {row['changed_beyond_reach']} stamps dropped {len(ce['stamps_dropped'])}",
                  flush=True)
    done = [r for r in res.values() if "refused" not in r]
    summ = {"cases": len(res), "minted": len(done), "refused": len(res) - len(done),
            "clean": sum(1 for r in done if r["clean"]),
            "far_geom": sum(r["far_geom"] for r in done), "far_tex": sum(r["far_tex"] for r in done),
            "far_in_dropped_decal": sum(r["far_in_dropped_decal"] for r in done),
            "farthest_change": max((r["farthest_change"] for r in done), default=0.0),
            "blocks_changed_beyond_reach": sum(len(r["changed_beyond_reach"]) for r in done),
            "stamps_dropped": sum(len(r["coast_edit"]["stamps_dropped"]) for r in done)}
    print(json.dumps(summ), flush=True)
    save("locality" + (f"-{only}" if only else "") + ".json", {"summary": summ, "cases": res})
    return summ


# ----------------------------------------------------------------------------------------------------- incremental

#: (A's fraction round the coast, B's, A's (width, depth), B's): the review's four pairs
INCR_PAIRS = ((0.1, 0.6, (64.0, 8.0), (64.0, 8.0)),
              (0.6, 0.1, (64.0, 8.0), (64.0, 8.0)),
              (0.1, 0.55, (32.0, 4.0), (40.0, -5.0)),
              (0.85, 0.35, (48.0, 6.0), (48.0, 6.0)))


def incremental(only=""):
    """[A] -> [A, B]: compare_builds of the two (its moved set is then B's points alone)."""
    res = {}
    for name in NAMES:
        if only and only not in name:
            continue
        kw = island_kw(name)
        ring, _r, _c = ring_of(name)
        for fa, fb, ea, eb in INCR_PAIRS:
            A, B = (*on_coast(ring, fa), *ea), (*on_coast(ring, fb), *eb)
            key = f"{name}/A{ea}@{fa}+B{eb}@{fb}"
            try:
                one = I.build_landmass(game=GAME, stamps="auto", coast_edits=[A], **kw)
                two = I.build_landmass(game=GAME, stamps="auto", coast_edits=[A, B], **kw)
            except ValueError as e:
                res[key] = {"refused": str(e)[:300]}
                print(f"{key:64s} REFUSED {str(e)[:110]}", flush=True)
                continue
            row = compare_builds(one, two)
            res[key] = row
            print(f"{key:64s} far geom {row['far_geom']} tex {row['far_tex']} (decal {row['far_in_dropped_decal']}) "
                  f"farthest {row['farthest_change']:5.1f}u beyond B's reach {row['changed_beyond_reach']}", flush=True)
    done = [r for r in res.values() if "refused" not in r]
    summ = {"cases": len(res), "minted": len(done), "refused": len(res) - len(done),
            "far_geom": sum(r["far_geom"] for r in done), "far_tex": sum(r["far_tex"] for r in done),
            "far_in_dropped_decal": sum(r["far_in_dropped_decal"] for r in done),
            "farthest_change": max((r["farthest_change"] for r in done), default=0.0),
            "blocks_changed_beyond_reach": sum(len(r["changed_beyond_reach"]) for r in done)}
    print(json.dumps(summ), flush=True)
    save("incremental" + (f"-{only}" if only else "") + ".json", {"summary": summ, "cases": res})
    return summ


# ----------------------------------------------------------------------------------------------------- classes

def classes(only=""):
    """The review's other input classes, on real mints: relief (refused), another wall run (honoured), the seam, one
    coast point left, a non-finite row number."""
    res = {}
    plane = _plane()

    def case(key, fn):
        if only and only not in key:
            return
        try:
            res[key] = fn()
        except ValueError as e:
            res[key] = {"refused": str(e)[:400]}
        print(f"{key:40s} {json.dumps(res[key])[:300]}", flush=True)

    def relief():                                        # the reviewers' relief islands: every edit refused in words
        ring, _r, _c = ring_of("blob-r40")
        jobs = [(dict(center=(7.6, -537.3), base_radius=44.0, seed=374.0, lobes=3), (33.3, -537.1, 83.0, -4.9))]
        jobs += [(dict(BLOBS["blob-r40"]), (*on_coast(ring, f), w, d))
                 for f, w, d in ((0.1, 32.0, 4.0), (0.4, 40.0, -5.0), (0.7, 64.0, 8.0))]
        out = []
        for kw, e in jobs:
            for ground in ("grass", "desert"):
                try:
                    I.build_landmass(game=GAME, stamps="auto", relief_amp=1.3, ground=ground, coast_edits=[e], **kw)
                    out.append({"edit": list(e), "ground": ground, "refused": None})
                except ValueError as ex:
                    out.append({"edit": list(e), "ground": ground, "refused": str(ex)[:200]})
        return {"edits": len(out), "refused_in_words": sum(1 for o in out if o["refused"] and "flat island"
                                                           in o["refused"]), "rows": out}

    def rimrun():                                        # the edited crest stands the island's own run in
        out = {}
        for rr in (0.7, 1.6, 2.0):
            kw = dict(BLOBS["blob-r40"], rim_run=rr)
            base = I.build_landmass(game=GAME, stamps="auto", **kw)
            ring = [tuple(p) for p in base["outline"]]
            rows = [{"unedited_clean": I.verify_landmass(base, sea_plane=plane)["clean"]}]   # 0.7: steep already
            for f, w, d in ((0.1, 32.0, 4.0), (0.4, 40.0, -5.0), (0.7, 64.0, 8.0)):
                try:
                    ed = I.build_landmass(game=GAME, stamps="auto", coast_edits=[(*on_coast(ring, f), w, d)], **kw)
                except ValueError as e:
                    rows.append({"refused": str(e)[:160]})
                    continue
                o1, rim = ed["outline"], ed["rim"]
                mv = [k for k in range(len(ring)) if tuple(o1[k]) != ring[k]]
                ins = [math.dist(o1[k], rim[k]) for k in mv]
                rep = I.verify_landmass(ed, sea_plane=plane)
                rows.append({"inset": [round(min(ins), 3), round(max(ins), 3)], "clean": rep["clean"],
                             **{k: v for k, v in compare_builds(base, ed).items()
                                if k in ("far_geom", "far_tex", "changed_beyond_reach")}})
            out[str(rr)] = rows
        return out

    def seam():                                          # a blob across x = 0, edits given raw and wrapped
        kw = dict(center=(4.0, -672.0), base_radius=40.0, seed=5.0)
        base = I.build_landmass(game=GAME, stamps="auto", **kw)
        ring = [tuple(p) for p in base["outline"]]
        rows = []
        for f, w, d in ((0.1, 32.0, 4.0), (0.45, 40.0, -5.0), (0.7, 48.0, 6.0)):
            pt = on_coast(ring, f)
            got = []
            for x in (pt[0], pt[0] + 1536.0 if pt[0] < 768.0 else pt[0] - 1536.0):
                ed = I.build_landmass(game=GAME, stamps="auto", coast_edits=[(x, pt[1], w, d)], **kw)
                got.append(ed)
            r = compare_builds(base, got[0])
            same = sorted(got[0]["blocks"]) == sorted(got[1]["blocks"]) and all(
                _block_equal(got[0]["blocks"][b], got[1]["blocks"][b]) for b in got[0]["blocks"])
            rows.append({"far_geom": r["far_geom"], "far_tex": r["far_tex"],
                         "beyond_reach": r["changed_beyond_reach"], "wrapped_point_same_bytes": same})
        return rows

    def onepoint():                                      # one coast point left: mints (was a ZeroDivisionError)
        kw = dict(center=(400.0, -400.0), base_radius=24.0, seed=3.0)
        ed = I.build_landmass(game=GAME, stamps="auto", coast_edits=[(424.1, -399.8, 90.0, 2.0),
                                                                     (382.0, -409.9, 103.1, 2.0)], **kw)
        rep = I.verify_landmass(ed, sea_plane=plane)
        try:
            I.build_landmass(game=GAME, stamps="auto", coast_edits=[(424.1, -399.8, 90.0, 2.0),
                                                                     (382.0, -409.9, 108.0, 2.0)], **kw)
            none_left = "minted"
        except SK.CoastEditRefused as e:
            none_left = str(e)[:200]
        return {"moved": ed["coast_edit"]["moved"], "of": len(ed["outline"]), "clean": rep["clean"],
                "none_left": none_left}

    def nonfinite():
        out = []
        for bad in (math.nan, math.inf):
            try:
                I.build_landmass(game=GAME, stamps=None, coast_edits=[(bad, -652.3, 32.0, 4.0)], **BLOBS["blob-r40"])
            except SK.CoastEditRefused as e:
                out.append(str(e))
        return out

    case("relief", relief)
    case("rimrun", rimrun)
    case("seam", seam)
    case("onepoint", onepoint)
    case("nonfinite", nonfinite)
    save("classes" + (f"-{only}" if only else "") + ".json", res)
    return res


# ----------------------------------------------------------------------------------------------------- the sweep

SWEEP_W = (8.0, 12.0, 16.0, 20.0, 24.0, 32.0, 48.0, 64.0, 96.0, 120.0, 160.0)
SWEEP_D = (-16.0, -12.0, -10.0, -8.0, -6.0, -4.0, -2.0, -1.0, 1.0, 2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 16.0, 20.0)
SWEEP_FRACS = tuple(k / 8.0 for k in range(8))
MINT_W = (16.0, 32.0, 64.0, 120.0)
MINT_D = (-12.0, -10.0, -8.0, -4.0, 4.0, 8.0, 12.0, 16.0)
MINT_FRACS = (0.0, 0.25, 0.5, 0.75)


def _open_ranges():
    SK.EDIT_WIDTH = (0.0, 1e9)
    SK.EDIT_DEPTH = (-1e9, 1e9)


def _cheap(name):
    _open_ranges()
    ring, radii, c = ring_of(name)
    out = []
    for f in SWEEP_FRACS:
        pt = on_coast(ring, f)
        for w in SWEEP_W:
            for d in SWEEP_D:
                try:
                    SK.coast_edit(ring, (*pt, w, d), radii=radii, center=c)
                    out.append((name, f, w, d, "ok"))
                except SK.CoastEditRefused as e:
                    out.append((name, f, w, d, why_ring(str(e))))
    return out


def why_ring(msg: str) -> str:
    """A ring refusal's law, in one word."""
    for key, word in (("cross itself", "cross"), ("too close together", "neck"), ("tip too sharp", "tip"),
                      ("too steep", "steep"), ("shape language", "shape"), ("all round", "allround"),
                      ("from this island's coast", "reach"), ("too little coast", "small"),
                      ("centred on", "centre"), ("wider than", "span")):
        if key in msg:
            return word
    return msg[:60]


def _mint(job):
    name, f, w, d = job
    _open_ranges()
    ring, radii, c = ring_of(name)
    pt = on_coast(ring, f)
    kw = island_kw(name)
    try:
        SK.coast_edit(ring, (*pt, w, d), radii=radii, center=c)
    except SK.CoastEditRefused as e:
        return (name, f, w, d, "ring: " + why_ring(str(e)))
    try:
        ed = I.build_landmass(game=GAME, stamps="auto", coast_edits=[(*pt, w, d)], **kw)
    except ValueError as e:
        return (name, f, w, d, "build: " + str(e)[:80])
    rep = I.verify_landmass(ed, sea_plane=_plane())
    if rep["clean"]:
        return (name, f, w, d, "ok")
    return (name, f, w, d, "gates: " + "; ".join(I.refusal_reasons(rep))[:100])


def sweep(only="", procs=6):
    from concurrent.futures import ProcessPoolExecutor
    names = [n for n in NAMES if not only or only in n]
    t = time.perf_counter()
    with ProcessPoolExecutor(procs) as ex:
        cheap = [r for rows in ex.map(_cheap, names) for r in rows]
    print(f"cheap laws: {len(cheap)} edits in {time.perf_counter() - t:.0f}s", flush=True)
    jobs = [(n, f, w, d) for n in names if n != "bigC-600" for f in MINT_FRACS for w in MINT_W for d in MINT_D]
    t = time.perf_counter()
    with ProcessPoolExecutor(procs) as ex:
        mints = list(ex.map(_mint, jobs, chunksize=4))
    print(f"mints: {len(mints)} in {time.perf_counter() - t:.0f}s", flush=True)

    def table(rows, ws, ds):
        tab = {}
        for w in ws:
            for d in ds:
                sel = [r for r in rows if r[2] == w and r[3] == d]
                if sel:
                    tab[f"{w:g}/{d:+g}"] = [sum(1 for r in sel if r[4] == "ok"), len(sel)]
        return tab
    why = collections.Counter(r[4].split(":")[0] if r[4] != "ok" else "ok" for r in mints)
    res = {"cheap": table(cheap, SWEEP_W, SWEEP_D), "mint": table(mints, MINT_W, MINT_D),
           "mint_why": dict(why), "cheap_why": dict(collections.Counter(r[4] for r in cheap)),
           "mint_fails": [r for r in mints if r[4] != "ok"]}
    for label, tab, ws, ds in (("cheap", res["cheap"], SWEEP_W, SWEEP_D), ("mint", res["mint"], MINT_W, MINT_D)):
        print(f"\n{label}: pass rate per width (rows) x depth (columns)")
        print("w\\d    " + " ".join(f"{d:+5g}" for d in ds))
        for w in ws:
            cells = []
            for d in ds:
                ok, n = tab.get(f"{w:g}/{d:+g}", (0, 0))
                cells.append(f"{(100 * ok // n) if n else -1:5d}")
            print(f"{w:6g} " + " ".join(cells))
    save("sweep" + (f"-{only}" if only else "") + ".json", res)
    return res


# ----------------------------------------------------------------------------------------------------- deploy

def _files(root: Path) -> dict:
    import hashlib
    out = {}
    for p in sorted(Path(root).rglob("*")):
        if p.is_file() and ".bak-" not in p.name and p.name not in ("draft.json", ".ff9world.jsonl",
                                                                       "world_manifest.json"):
            out[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


DEPLOYS = [                                              # (name, disc, landmass kwargs, edits)
    ("blank-blob-r40", 9, dict(center=(800.0, -672.0), base_radius=40.0, seed=5.0), None),
    ("blank-blob-r72", 9, dict(center=(800.0, -672.0), base_radius=72.0, seed=17.0), None),
    ("blank-crescent", 9, landmass_kw("crescent"), None),
    ("blank-bigC-600", 9, landmass_kw("bigC-600"), None),
    ("disc1-blob-r24", 1, dict(center=(288.0, -352.0), base_radius=24.0, seed=266.0), None),
]


def deploy(only=""):
    from ff9mapkit.world import draft as D
    res = {}
    for name, disc, kw, edits in DEPLOYS:
        if only and only not in name:
            continue
        lab = name.split("-", 1)[1]
        if edits is None:
            if disc == 9 and (lab in BLOBS or lab in SKETCHES):
                edits = edits_for(lab)
            else:                                        # the disc-1 site: its own ring
                from ff9mapkit.world import islandedit as IE
                ring = [tuple(p) for p in IE.outline(kw["center"], radius=kw["base_radius"], seed=kw["seed"])]
                p0, p1 = on_coast(ring, 0.2), on_coast(ring, 0.6)
                edits = [(f"push+3w24@{p0}", [(*p0, 24.0, 3.0)]), (f"pull-3w32@{p1}", [(*p1, 32.0, -3.0)])]
        extra = dict(target_disc=9, all_sea_target=True) if disc == 9 else {}

        def mint(tag, ce):
            root = guard(OUT / "drafts" / name / tag)
            if root.exists():
                shutil.rmtree(root)
            d = D.ensure_draft(SOURCE, game=GAME, root=root, disc=9) if disc == 9 else \
                D.ensure_draft(SOURCE, game=GAME, root=root)
            t = time.perf_counter()
            s = I.landmass(str(d), game=str(GAME), coast_edits=ce, **kw, **extra)
            return d, s, time.perf_counter() - t
        d0, s0, t0 = mint("base", None)
        f0 = _files(d0)
        for label, ce in edits[:3]:
            key = f"{name}/{label}"
            try:
                d1, s1, t1 = mint("edit", ce)
            except ValueError as e:
                res[key] = {"refused": str(e)[:300]}
                print(f"{key:56s} REFUSED {str(e)[:140]}", flush=True)
                continue
            f1 = _files(d1)
            diff = sorted(k for k in set(f0) | set(f1) if f0.get(k) != f1.get(k))
            import re
            blk = collections.defaultdict(list)
            for k in diff:
                m = re.search(r"Block\[(\d+)\]\[(\d+)\] (\w+)", k)
                if m:
                    blk[(int(m.group(1)), int(m.group(2)))].append(m.group(3))
            terr = {b for b, parts in blk.items() if "Terrain" in parts}
            sea_only = sorted(b for b, parts in blk.items() if "Terrain" not in parts)
            res[key] = {"files_differ": diff, "blocks": {f"{b[0]},{b[1]}": sorted(v) for b, v in sorted(blk.items())},
                        "blocks_total": len(s0["blocks"]), "terrain_changed": sorted(map(list, terr)),
                        "sea4_changed_without_terrain": [list(b) for b in sea_only],
                        "base_s": round(t0, 1), "edit_s": round(t1, 1), "coast_edit": s1.get("coast_edit"),
                        "coastnav_base": (s0.get("coastnav") or {}).get("totals"),
                        "coastnav_edit": (s1.get("coastnav") or {}).get("totals")}
            print(f"{key:56s} files differ {len(diff)}: blocks {dict(res[key]['blocks'])}; "
                  f"sea4 changed without terrain {sea_only}; {t0:.1f}s -> {t1:.1f}s", flush=True)
        shutil.rmtree(OUT / "drafts" / name, ignore_errors=True)
    save("deploy" + (f"-{only}" if only else "") + ".json", res)
    return res


def deploy_incremental(only=""):
    """[A] then [A, B] DEPLOYED (island.landmass into scratch blank-world drafts): every file compared; each block
    whose files differ must be within FAR (+ B's depth) of B's moved coast -- its Terrain, Sea4 cut and coast-nav
    stamp anywhere else byte for byte [A]'s (the review's file-level repro: Block[13][9] Terrain 106u from B)."""
    import re
    from ff9mapkit.world import draft as D
    res = {}
    for name in ("blob-r40", "blob-r72", "crescent", "bigC-380"):
        if only and only not in name:
            continue
        lk = landmass_kw(name)
        ring, _r, _c = ring_of(name)
        for fa, fb in ((0.1, 0.6), (0.6, 0.1)):
            A, B = (*on_coast(ring, fa), 64.0, 8.0), (*on_coast(ring, fb), 64.0, 8.0)
            key = f"{name}/A@{fa}+B@{fb}"

            def mint(tag, ce):
                root = guard(OUT / "drafts-incr" / name / tag)
                if root.exists():
                    shutil.rmtree(root)
                d = D.ensure_draft(SOURCE, game=GAME, root=root, disc=9)
                s = I.landmass(str(d), game=str(GAME), coast_edits=ce, target_disc=9, all_sea_target=True, **lk)
                return d, s
            try:
                d1, _s1 = mint("A", [A])
                d2, _s2 = mint("AB", [A, B])
            except ValueError as e:
                res[key] = {"refused": str(e)[:300]}
                print(f"{key:40s} REFUSED {str(e)[:140]}", flush=True)
                continue
            f1, f2 = _files(d1), _files(d2)
            diff = sorted(k for k in set(f1) | set(f2) if f1.get(k) != f2.get(k))
            b1 = I.build_landmass(game=GAME, stamps="auto", coast_edits=[A], **island_kw(name))
            b2 = I.build_landmass(game=GAME, stamps="auto", coast_edits=[A, B], **island_kw(name))
            o1, o2 = b1["outline"], b2["outline"]
            moved = [p for k in range(len(o1)) if tuple(o1[k]) != tuple(o2[k]) for p in (tuple(o1[k]), tuple(o2[k]))]
            blk = collections.defaultdict(list)
            for k in diff:
                m = re.search(r"Block\[(\d+)\]\[(\d+)\] (\w+)", k)
                if m:
                    blk[(int(m.group(1)), int(m.group(2)))].append(m.group(3))
            reach = {}
            for (bx, by) in blk:
                x0, x1, z1, z0 = 64.0 * bx, 64.0 * bx + 64.0, -64.0 * by, -64.0 * by - 64.0
                reach[(bx, by)] = min(math.hypot(max(x0 - x, 0.0, x - x1), max(z0 - z, 0.0, z - z1)) for x, z in moved)
            beyond = sorted([list(b) for b, r in reach.items() if r > FAR + abs(B[3])])
            res[key] = {"files_differ": diff, "blocks": {f"{b[0]},{b[1]}": sorted(v) for b, v in sorted(blk.items())},
                        "reach": {f"{b[0]},{b[1]}": round(r, 1) for b, r in sorted(reach.items())},
                        "beyond_reach": beyond, "other_files": [k for k in diff if "Block[" not in k]}
            print(f"{key:40s} files differ {len(diff)}: blocks {res[key]['reach']} beyond B's reach {beyond} "
                  f"other {res[key]['other_files']}", flush=True)
        shutil.rmtree(OUT / "drafts-incr" / name, ignore_errors=True)
    done = [r for r in res.values() if "refused" not in r]
    summ = {"cases": len(res), "deployed": len(done), "beyond_reach": sum(len(r["beyond_reach"]) for r in done)}
    print(json.dumps(summ), flush=True)
    save("deploy-incremental" + (f"-{only}" if only else "") + ".json", {"summary": summ, "cases": res})
    return res


# ----------------------------------------------------------------------------------------------------- timing

def timing(only=""):
    """The island card's own jobs, with and without one coast edit (a +4u push over 32u), as mint_times.py runs
    them: a fresh ``python -m ff9mapkit`` from the kit dir, its bytecode warm, the card's command, in a fresh
    blank-world draft -- the Check, then the Accept. The edit's job first builds the island without it (the pins)."""
    from ff9mapkit.world import draft as D, islandedit as IE
    sys.path.insert(0, str(HERE))
    import mint_times as MT
    from jobs_wall import job_env
    res = {}
    subprocess.run([sys.executable, "-m", "ff9mapkit", "--help"], cwd=str(KIT), env=job_env(), capture_output=True)
    for case, c in MT.CASES.items():
        if only and only not in case:
            continue
        ring = IE.outline(c.get("center"), radius=c.get("radius", 24.0), seed=c["seed"], sketch=c.get("sketch"))
        ring = [tuple(map(float, p)) for p in ring]
        k = max(range(len(ring)), key=lambda i: ring[i][1])   # the north coast
        nx, nz = SK.outward_normals(ring)[k]
        edit = (round(ring[k][0] + nx, 1), round(ring[k][1] + nz, 1), 32.0, 4.0)
        row = {}
        for tag, ce in (("plain", None), ("edit", [edit])):
            root = guard(OUT / "timing" / case)
            if root.exists():
                shutil.rmtree(root)
            draft = D.ensure_draft(SOURCE, game=GAME, root=root, disc=9)
            rec = {}
            for kind in ("check", "accept"):
                rep = guard(OUT / "timing" / f"{case}-{tag}-{kind}.json")
                rep.unlink(missing_ok=True)
                if "sketch" in c:
                    tail = IE.command(draft, None, seed=c["seed"], sketch=c["sketch"], dry_run=kind == "check",
                                      report=rep, coast_edits=ce)
                else:
                    tail = IE.command(draft, c["center"], seed=c["seed"], radius=c["radius"],
                                      dry_run=kind == "check", report=rep, coast_edits=ce)
                argv = [sys.executable, "-m", "ff9mapkit", "--game", str(GAME)] + [str(a) for a in tail] + \
                    ["--target-disc", "9", "--all-sea-target"]
                t = time.perf_counter()
                r = subprocess.run(argv, cwd=str(KIT), env=job_env(), capture_output=True, text=True,
                                   encoding="utf-8", errors="replace")
                w = time.perf_counter() - t
                v = json.loads(rep.read_text(encoding="utf-8")) if rep.exists() else {}
                rec[kind] = {"s": round(w, 2), "rc": r.returncode, "ok": v.get("ok"),
                             "blocks": len(v.get("blocks") or []),
                             "pin_s": ((v.get("coast_edit") or {}).get("pin_s")),
                             "refused": (v.get("refused") or {}).get("message", "")[:160]}
                if not v.get("ok"):
                    break
            row[tag] = rec
            shutil.rmtree(root, ignore_errors=True)
        if row["plain"].get("check", {}).get("ok") and row["edit"].get("check", {}).get("ok"):
            row["factor"] = {k: round(row["edit"][k]["s"] / row["plain"][k]["s"], 3)
                             for k in ("check", "accept") if k in row["edit"] and k in row["plain"]}
        row["edit_at"] = list(edit)
        res[case] = row
        print(f"{case:5s} {json.dumps(row)[:400]}", flush=True)
    save("timing" + (f"-{only}" if only else "") + ".json", res)
    return res


# ----------------------------------------------------------------------------------------------------- breaks

#: one-token breaks of each pin, applied to a copy of this worktree's package: the mode named must FAIL on each
#: (locality: against the unedited island; incremental: [A] against [A, B])
BREAKS = {
    "arc-pin-off": ("world/island.py", 'arc, arc_perim = (cum, perim) if _edit is None else (_edit["arc"], _edit["perim"])',
                    'arc, arc_perim = (cum, perim) if _edit is None else (cum, perim)', "locality"),
    "mains-pin-off": ("world/grassland.py", "new = [c for c in cells if c not in pin_quad]",
                      "new = [c for c in cells if c not in ()]", "locality"),
    "order-pin-off": ("world/island.py", "        by_block = _keep_order(by_block, _edit[\"order\"])",
                      "        by_block = by_block", "locality"),
    "stamp-pin-off": ("world/island.py", "    if _edit is None:\n        placements, stamped_cell = ([], {})",
                      "    if True:\n        placements, stamped_cell = ([], {})", "locality"),
    # the review's incremental coupling, each half: the new cells from one stream; the new triangles unsorted
    "mains-one-stream": ("world/grassland.py", "assign_mains_seeded(new, pq, po, seed=seed, per_cell=True)",
                         "assign_mains_seeded(new, pq, po, seed=seed, per_cell=False)", "incremental"),
    "order-tail-unsorted": ("world/island.py", "out[blk] = [it for _s, it in kept] + sorted(new)",
                            "out[blk] = [it for _s, it in kept] + list(new)", "incremental"),
}


def breaks(only="blob-r40"):
    res = {}
    for bname, (rel, old, new, mode) in BREAKS.items():
        root = guard(OUT / "broken" / bname)
        if root.exists():
            shutil.rmtree(root)
        shutil.copytree(KIT / "ff9mapkit", root / "ff9mapkit", ignore=shutil.ignore_patterns("__pycache__"))
        f = root / "ff9mapkit" / rel
        src = f.read_text(encoding="utf-8")
        assert src.count(old) == 1, (bname, src.count(old))
        f.write_text(src.replace(old, new), encoding="utf-8")
        env = dict(os.environ, C38_KIT=str(root), PYTHONDONTWRITEBYTECODE="1")
        r = subprocess.run([sys.executable, "-I", str(Path(__file__).resolve()), mode, "--only", only],
                           cwd=str(WT), env=env, capture_output=True, text=True)
        lines = [ln for ln in r.stdout.splitlines() if ln.startswith("{")]
        if not lines:                                    # a crash is not a catch: the break must run and be SEEN
            res[bname] = {"caught": False, "crashed": (r.stdout + r.stderr)[-600:]}
            print(f"BREAK {bname}: CRASHED (not a catch) {(r.stdout + r.stderr)[-300:]}", flush=True)
            shutil.rmtree(root, ignore_errors=True)
            continue
        summ = json.loads(lines[-1])
        caught = bool(summ["far_geom"] or summ["far_tex"] or summ["blocks_changed_beyond_reach"])
        res[bname] = {"caught": caught, "mode": mode, "summary": summ}
        print(f"BREAK {bname} ({mode}): {'CAUGHT' if caught else 'MISSED'} {summ}", flush=True)
        shutil.rmtree(root, ignore_errors=True)
    save("breaks.json", res)
    return res


# ----------------------------------------------------------------------------------------------------- putback

def putback(only=""):
    import coast_edit_putback as PB
    return PB.main(only)


#: the counterfactual's one change: the edited ring minted PLAINLY (the map's re-mint, before the pins): no arc, mains,
#: decal or order pin -- the decals re-shuffled over the new cells, as an outline edit did before rung C38
UNPINNED = ("world/island.py", "    built = build_landmass(**kw2, _edit=edit)",
            "    built = build_landmass(**dict(kw2, stamps=kw[\"stamps\"]))")


def putback_unpinned(only="far0"):
    """The counterfactual: the same put-back lab with the edited ring minted without the pins (UNPINNED) -- what a
    coast edit would do to the relief on the island without them -- written apart (putback-unpinned-<only>.json).
    (A drawn island: its edited ring is a plain custom-outline mint.)"""
    root = guard(OUT / "broken" / "all-pins-off")
    if root.exists():
        shutil.rmtree(root)
    shutil.copytree(KIT / "ff9mapkit", root / "ff9mapkit", ignore=shutil.ignore_patterns("__pycache__"))
    rel, old, new = UNPINNED
    f = root / "ff9mapkit" / rel
    src = f.read_text(encoding="utf-8")
    assert src.count(old) == 1, src.count(old)
    f.write_text(src.replace(old, new), encoding="utf-8")
    env = dict(os.environ, C38_KIT=str(root), C38_PUTBACK_TAG="unpinned", PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run([sys.executable, "-I", str(HERE / "coast_edit_putback.py"), "--only", only], cwd=str(WT),
                       env=env, text=True)
    shutil.rmtree(root, ignore_errors=True)
    return r.returncode


if __name__ == "__main__":
    a = sys.argv[1:]
    mode = a[0] if a else "locality"
    only = a[a.index("--only") + 1] if "--only" in a else ""
    procs = int(a[a.index("--procs") + 1]) if "--procs" in a else 6
    print(f"[{mode}] kit {ff9mapkit.__file__}", flush=True)
    if mode == "sweep":
        sweep(only, procs)
    elif mode == "locality":
        locality(only)
    elif mode == "incremental":
        incremental(only)
    elif mode == "classes":
        classes(only)
    elif mode == "deploy":
        deploy(only)
    elif mode == "deploy-incremental":
        deploy_incremental(only)
    elif mode == "timing":
        timing(only)
    elif mode == "break":
        breaks(only or "blob-r40")
    elif mode == "putback":
        sys.path.insert(0, str(HERE))
        putback(only)
    elif mode == "putback-unpinned":
        putback_unpinned(only or "far0")
    else:
        raise SystemExit(__doc__)

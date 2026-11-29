r"""THE RE-CENSUS, DIFFED -- what moved when the headless host began sending the SFXRework request.

    py recensus_diff.py raw                    # the two draw censuses, effect by effect
    py recensus_diff.py tables                 # the kit's tables, re-derived from each generation
    py recensus_diff.py surface --out A.json   # the author-facing surface under THIS checkout's tables
    py recensus_diff.py surface-diff A.json B.json

Until 2026-11-28 the host's request left ``flgs`` at 0, so every native program ran its own caster
channel first: a particle burst on frames 5-44 that no in-game cast draws, and on an effect that waits
on the channel every later frame 19 to 21 late (``headless/README.md``, *The opening and the frame
offset*).  Both generations of every census are on disk (``census_dirs.py``).  This script says what the
fix moved, at three levels, so a regenerated kit table is never the first place a change is seen:

``raw``      Straight off the two draw censuses' per-container summaries, with no kit code in between:
             every (where, cell, depth, CLUT) any fragment read, GONE or NEW, and for a gone one the
             frames it was read on.  Gone inside the burst's window (last read by frame 45) is the
             channel leaving.  Anything else -- gone later, or new -- is a CELL-LEVEL change the fix
             was not expected to make, and is listed by name.
``tables``   Each kit table re-derived from each generation by the function its own gate uses, and the
             rows compared by key: gone, new, and which column changed.
``surface``  What the kit hands an author: every page (depth, palette, where the depth came from, the
             drawn-conflict flag, the render-target verdict and remedy class, the refresh verdict) and
             every refusal, on the default EDIT reading and with the drawn-depth key, for all 372
             containers.  Dump it before and after the tables are rewritten, then ``surface-diff``: a
             page or refusal that appears, disappears or changes depth is a change in what the kit
             licenses, and the task's rule is that the owner sees it before the table is committed.

Reads `C:\gd\SCRATCH\summon-format` ONLY and writes there (``headless/recensus-diff``).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from collections import Counter
from typing import Dict, List, Tuple

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

import census_dirs as CD                                          # noqa: E402

OUT = os.path.join(CD.CORPUS, "headless", "recensus-diff")
#: the last frame the old host's channel burst drew on, with a frame of slack (``screen_gates`` used 45)
BURST_LAST = 45


def _refuse_repo(path: str) -> str:
    repo = os.path.normcase(os.path.normpath(os.path.join(_HERE, "..", "..", "..")))
    if os.path.normcase(os.path.abspath(path)).startswith(repo + os.sep):
        raise SystemExit("refusing to write census-derived output inside the repository: %s" % path)
    return path


def _dump(name: str, doc) -> str:
    p = _refuse_repo(os.path.join(OUT, name))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=1, default=list)
    return p


def _summary(folder: str, e: str) -> dict:
    with open(os.path.join(folder, e, "summary.json"), encoding="utf-8") as fh:
        return json.load(fh)


# ============================================================== raw
def _triples(s: dict) -> Dict[tuple, List[int]]:
    """``{(where, cell@depth, CLUT or ""): sorted frames}`` -- every read a draw made, by the census's
    own source book (frames per upload, so per CLUT), falling back to the cell's span where a summary
    has no book (a ``--no-draw`` run)."""
    out: Dict[tuple, set] = {}
    for where, ups_by_cell in (s.get("read_sources") or {}).items():
        for cell, ups in ups_by_cell.items():
            for v in ups.values():
                for clut in (v.get("cluts") or {"": 0}):
                    out.setdefault((where, cell, clut), set()).update(v["frame_list"])
    return {k: sorted(v) for k, v in out.items()}


def raw() -> int:
    old_dir, new_dir = CD.OLD["SCREEN"], CD.NEW["SCREEN"]
    with open(os.path.join(new_dir, "routes.json"), encoding="utf-8") as fh:
        new_doc = json.load(fh)
    with open(os.path.join(old_dir, "routes.json"), encoding="utf-8") as fh:
        old_doc = json.load(fh)
    errs = sorted(e for e, r in new_doc["rows"].items() if "error" in r)
    length, burst_cells, rows = Counter(), Counter(), {}
    late_gone, fresh = [], []
    for e in sorted(new_doc["rows"]):
        if e in errs or "error" in old_doc["rows"].get(e, {"error": 1}):
            continue
        a, b = _summary(old_dir, e), _summary(new_dir, e)
        ta, tb = _triples(a), _triples(b)
        gone = sorted(set(ta) - set(tb))
        new = sorted(set(tb) - set(ta))
        d = a["frames"] - b["frames"]
        length["same length" if d == 0 else "%d sooner" % d if d > 0 else "%d later" % -d] += 1
        row = {"frames": [a["frames"], b["frames"]], "gone_in_burst": [], "gone_later": [], "new": []}
        for k in gone:
            fr = ta[k]
            if fr and fr[-1] <= BURST_LAST:
                row["gone_in_burst"].append(list(k) + [fr[0], fr[-1], len(fr)])
                burst_cells[k[1]] += 1
            else:
                row["gone_later"].append(list(k) + [fr[0] if fr else -1, fr[-1] if fr else -1, len(fr)])
                late_gone.append((e,) + k + ((fr[0], fr[-1], len(fr)) if fr else ()))
        for k in new:
            fr = tb[k]
            row["new"].append(list(k) + [fr[0], fr[-1], len(fr)])
            fresh.append((e,) + k + (fr[0], fr[-1], len(fr)))
        # the cells both generations read: do the depths and CLUTs agree per (where, cell)?
        rows[e] = row
    doc = {"old": old_dir, "new": new_dir, "containers": len(rows), "errors": errs,
           "length": dict(length), "gone_in_burst_by_cell": dict(burst_cells),
           "gone_later": late_gone, "new": fresh, "rows": rows}
    path = _dump("raw.json", doc)
    print("RAW -- the draw census, old request against the fixed one")
    print("   old: %s\n   new: %s" % (old_dir, new_dir))
    print("   %d containers compared, %d errors in the new census" % (len(rows), len(errs)))
    shorter = sum(v for k, v in length.items() if k.endswith("sooner"))
    print("   length: %d end sooner, %d keep their length, %d end later" % (
        shorter, length.get("same length", 0), sum(v for k, v in length.items() if k.endswith("later"))))
    for k, v in sorted(length.items(), key=lambda kv: (-kv[1], kv[0])):
        print("      %4d  %s" % (v, k))
    n_burst = sum(len(r["gone_in_burst"]) for r in rows.values())
    print("   reads (where, cell, depth, CLUT) GONE, last read by f%d (the channel's burst): %d on %d "
          "container(s)" % (BURST_LAST, n_burst, sum(1 for r in rows.values() if r["gone_in_burst"])))
    for c, v in sorted(burst_cells.items(), key=lambda kv: -kv[1]):
        print("      %4d  %s" % (v, c))
    print("   reads GONE that were read after f%d: %d" % (BURST_LAST, len(late_gone)))
    for r in late_gone:
        print("      %s" % (r,))
    print("   reads NEW under the fixed request: %d" % len(fresh))
    for r in fresh:
        print("      %s" % (r,))
    print("-> %s" % path)
    return 0


# ============================================================== tables
def _gates():
    import screen_gates as SG
    import drawn_gates as DG
    import render_target_gates as RG
    import scroll_blit_gates as BG
    return SG, DG, RG, BG


def _derive(gen: Dict[str, str]) -> dict:
    """Every kit table, re-derived from one generation of censuses by its own gate's function."""
    SG, DG, RG, BG = _gates()
    keep = (SG.SCREEN, DG.FEEDS, RG.ROUTES_DIR, BG.ROUTES, BG.STALE_CENSUS)
    try:
        SG.SCREEN, DG.FEEDS, RG.ROUTES_DIR = gen["SCREEN"], gen["FEEDS"], gen["ROUTES"]
        BG.ROUTES = os.path.join(gen["ROUTES"], "routes.json")
        BG.STALE_CENSUS = os.path.join(gen["STALE"], "stale.json")
        sdoc, reads, read_cluts, drawn_feeds = SG.census()
        last = dict(SG.LAST_READ)
        uncharged = dict(SG.UNCHARGED)
        rdoc, route, target, feed, unported = RG.rederive()
        _f, feed2, feed_clut = DG.rederive()
        copying, dst_off, src_off, halfwords, flip, fold_ok, left = BG.executed_copies()
        stale_doc, refresh = BG.measured_refresh()
    finally:
        SG.SCREEN, DG.FEEDS, RG.ROUTES_DIR, BG.ROUTES, BG.STALE_CENSUS = keep
    frames = {int(e[2:]): r["frames"] for e, r in rdoc["rows"].items() if "error" not in r}
    return {"reads": reads, "read_cluts": read_cluts, "last_read": last, "uncharged": uncharged,
            "drawn_feeds": drawn_feeds, "route": route, "target": target, "feed": feed,
            "feed_again": feed2, "feed_clut": feed_clut, "unported": sorted(unported),
            "copies": {"containers": len(copying), "dst_off": dst_off, "src_off": src_off,
                       "halfwords": halfwords, "fold_ok": fold_ok, "unattributed": left},
            "flip": flip, "refresh": refresh, "frames": frames,
            "stale_verdicts": stale_doc["verdicts"], "stale_control": stale_doc["control"],
            "other_stale": stale_doc["other_stale"], "errors": {
                "screen": sorted(e for e, r in sdoc["rows"].items() if "error" in r),
                "routes": sorted(e for e, r in rdoc["rows"].items() if "error" in r),
                "stale": stale_doc["errors"]}}


def _by(rows, n: int) -> Dict[tuple, tuple]:
    out = {tuple(r[:n]): tuple(r[n:]) for r in rows}
    assert len(out) == len(rows), "a table key is not unique"
    return out


def _cmp(name: str, old, new, n: int, cols: Tuple[str, ...], rep: dict, show: int = 12) -> None:
    a, b = _by(old, n), _by(new, n)
    gone, fresh = sorted(set(a) - set(b)), sorted(set(b) - set(a))
    changed = Counter()
    for k in set(a) & set(b):
        for i, c in enumerate(cols):
            if a[k][i] != b[k][i]:
                changed[c] += 1
    same = sum(1 for k in set(a) & set(b) if a[k] == b[k])
    rep[name] = {"old_rows": len(a), "new_rows": len(b), "gone": [k + a[k] for k in gone],
                 "new": [k + b[k] for k in fresh], "unchanged": same, "changed_by_column": dict(changed)}
    print("   %-16s %5d -> %5d rows; %d gone, %d new, %d identical; columns moved: %s"
          % (name, len(a), len(b), len(gone), len(fresh), same,
             ", ".join("%s on %d" % kv for kv in changed.items()) or "none"))
    for tag, ks, src in (("gone", gone, a), ("new", fresh, b)):
        for k in ks[:show]:
            print("        %-4s %s -> %s" % (tag, k, src[k]))
        if len(ks) > show:
            print("        ... and %d more %s (in the JSON)" % (len(ks) - show, tag))


def tables() -> int:
    old, new = _derive(CD.OLD), _derive(CD.NEW)
    rep: dict = {"errors": new["errors"]}
    print("TABLES -- each kit table re-derived from each generation of censuses")
    print("   errors in the new censuses: %s" % new["errors"])
    _cmp("_READ_ROWS", old["reads"], new["reads"], 5,
         ("screen reads", "shown", "screen frames", "target reads", "target frames"), rep)
    _cmp("_READ_CLUT_ROWS", old["read_cluts"], new["read_cluts"], 7, ("reads",), rep)
    _cmp("_ROUTE_ROWS", old["route"], new["route"], 4, ("mesh renders", "first frame", "last frame"), rep)
    _cmp("_TARGET_ROWS", old["target"], new["target"], 1, ("first frame",), rep)
    _cmp("_FEED_ROWS", old["feed"], new["feed"], 4, ("fragments", "frames"), rep)
    _cmp("_FEED_CLUT_ROWS", old["feed_clut"], new["feed_clut"], 6, ("fragments",), rep)

    # ---- the question the tables exist to answer: which depths, and which CLUTs, read each page
    def page_depths(reads):
        d: Dict[tuple, set] = {}
        for r in reads:
            d.setdefault((r[0], r[1]), set()).add(r[4])
        return d

    def page_cluts(cl):
        d: Dict[tuple, set] = {}
        for r in cl:
            d.setdefault((r[0], r[1], r[4]), set()).add((r[5], r[6]))
        return d
    da, db = page_depths(old["reads"]), page_depths(new["reads"])
    depth_moved = sorted((k, tuple(sorted(da.get(k, ()))), tuple(sorted(db.get(k, ()))))
                         for k in set(da) | set(db) if da.get(k) != db.get(k))
    ca, cb = page_cluts(old["read_cluts"]), page_cluts(new["read_cluts"])
    clut_moved = sorted((k, tuple(sorted(ca.get(k, ()))), tuple(sorted(cb.get(k, ()))))
                        for k in set(ca) | set(cb) if ca.get(k) != cb.get(k))
    print("   PAGES whose set of read DEPTHS moved (effect, page offset): %d" % len(depth_moved))
    for k, x, y in depth_moved:
        lr = old["last_read"].get(k)
        print("        ef%03d page %d: %s -> %s   (old census: last read on f%s)" % (k[0], k[1], x, y, lr))
    print("   (page, depth) whose set of read CLUTs moved: %d" % len(clut_moved))
    for k, x, y in clut_moved:
        print("        ef%03d page %d at %dbpp: %s -> %s" % (k[0], k[1], k[2], x, y))
    rep["page_depths_moved"], rep["page_cluts_moved"] = depth_moved, clut_moved

    # ---- frames
    shift = Counter()
    ra, rb = _by(old["route"], 4), _by(new["route"], 4)
    for k in set(ra) & set(rb):
        shift[(ra[k][1] - rb[k][1], ra[k][2] - rb[k][2])] += 1
    print("   route rows, (first frame, last frame) sooner by: %s"
          % ", ".join("%s on %d" % kv for kv in sorted(shift.items(), key=lambda kv: -kv[1])[:10]))
    ts = Counter(dict(old["target"])[e] - f for e, f in new["target"] if e in dict(old["target"]))
    print("   target first frame sooner by: %s" % dict(sorted(ts.items())))
    rep["route_frame_shift"] = {"%d,%d" % k: v for k, v in shift.items()}
    rep["target_frame_shift"] = dict(ts)
    ln = Counter(old["frames"][e] - new["frames"][e] for e in new["frames"] if e in old["frames"])
    print("   container length shorter by: %s" % dict(sorted(ln.items())))
    rep["length_shift"] = dict(ln)

    # ---- the rest
    for key, label in (("uncharged", "reads no page could be charged with"),
                       ("copies", "executed copies against the static bands"),
                       ("stale_verdicts", "refresh verdicts"), ("stale_control", "refresh falsifier"),
                       ("unported", "unported set")):
        print("   %s:\n        old %s\n        new %s%s" % (label, old[key], new[key],
                                                           "" if old[key] != new[key] else "   (same)"))
        rep[key] = {"old": old[key], "new": new[key]}
    print("   the drawn target books against the --no-draw feeds (new): %s"
          % ("identical" if sorted(new["drawn_feeds"]) == sorted(new["feed"]) else "DIFFER"))
    print("   the feeds census against the routes census (new, the same run again): %s"
          % ("identical" if sorted(new["feed_again"]) == sorted(new["feed"]) else "DIFFER"))
    fa, fb = old["flip"], new["flip"]
    print("   flipbook tiles: %d bands / %d tiles -> %d / %d; %s"
          % (len(fa), sum(len(v) for v in fa.values()), len(fb), sum(len(v) for v in fb.values()),
             "identical" if fa == fb else "MOVED"))
    for k in sorted(set(fa) | set(fb)):
        if fa.get(k) != fb.get(k):
            print("        %s: %s -> %s" % (k, fa.get(k), fb.get(k)))
    rep["flip_moved"] = [[list(k), fa.get(k), fb.get(k)] for k in sorted(set(fa) | set(fb))
                         if fa.get(k) != fb.get(k)]
    xa, xb = old["refresh"], new["refresh"]
    print("   refresh pairs not fresh: %d -> %d; %s" % (len(xa), len(xb),
                                                        "identical" if xa == xb else "MOVED"))
    for k in sorted(set(xa) | set(xb)):
        if xa.get(k) != xb.get(k):
            print("        %s: %s -> %s" % (k, xa.get(k), xb.get(k)))
    rep["refresh_moved"] = [[list(k), xa.get(k), xb.get(k)] for k in sorted(set(xa) | set(xb))
                            if xa.get(k) != xb.get(k)]
    print("   stale reads of LoadImage/MoveImage writes: %d -> %d" % (len(old["other_stale"]),
                                                                     len(new["other_stale"])))
    print("-> %s" % _dump("tables.json", rep))
    return 0


# ============================================================== surface
WIDE = dict(program_depth=True, array_depth=True, displacement_ack=True)
_CLAIM = re.compile(r"`(cell\.[^`]+)`, refused as `[^`]+` -- paint it with "
                    r"((?:`[a-z_]+ = true`(?: and )?)+) and `expect_bpp = (\d+)`")


def _h(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()[:12]


def surface(out: str) -> int:
    import reskin as RS_STUDY                                     # noqa: F401  (sets up sys.path)
    from ff9mapkit.summons import draw_census as DC
    from ff9mapkit.summons import render_target as RT
    from ff9mapkit.summons import repaint as RP
    from ff9mapkit.summons import reskin as RS
    repo = os.path.normpath(os.path.join(_HERE, "..", "..", ".."))
    assert os.path.normcase(os.path.abspath(DC.__file__)).startswith(
        os.path.normcase(os.path.join(repo, "ff9mapkit"))), DC.__file__

    def page(p) -> dict:
        hz = p.hazards
        d = {"bpp": p.bpp, "cell": list(p.cell), "depth_source": p.depth_source,
             "palette": p.palette_name, "clut_offset": p.clut_offset,
             "conflict": bool(RP.drawn_conflict(p))}
        if hz is not None:
            d["drawn_depths"] = list(hz.drawn_depths)
            d["drawn_cluts"] = [list(c) for c in hz.drawn_clut_cells]
            d["drawn_evidence"] = _h(hz.drawn_evidence)
            d["scroll_dst"] = [[b.describe(), b.refresh.verdict if b.refresh else "FRESH", len(b.tiles)]
                               for b in hz.scroll_dst]
            d["scroll_src"] = [[b.describe(), b.refresh.verdict if b.refresh else "FRESH", len(b.tiles)]
                               for b in hz.scroll_src]
            d["scroll_remedy"] = [_h(t) for t in hz.scroll_remedy]
            rt = hz.render_route
            if rt is not None:
                rem = hz.render_remedy
                d["route"] = rt.verdict
                d["own_feeds"] = sorted(f.bpp for f in rt.own_feeds)
                d["remedy"] = ("outright" if "in the indexed lane" in rem else
                               "keyed" if _CLAIM.findall(rem) else "none")
                d["remedy_claims"] = sorted([n, k, int(b)] for n, k, b in _CLAIM.findall(rem))
                d["route_text"] = _h(rt.describe())
                d["remedy_text"] = _h(rem)
        return d

    doc = {}
    for ef in sorted(DC.COVERED):
        path = os.path.join(CD.CORPUS, "ef%03d.bytes" % ef)
        if not os.path.exists(path):
            continue
        with open(path, "rb") as fh:
            blob = fh.read()
        offs = {pc.name: (pc.off, pc.cell) for pc in RS.page_cells(blob).values()}
        row: dict = {}
        for tag, kw in (("edit", {}), ("acked", {"drawn_depth": True})):
            pages, refused = RP.scenery_surface(blob, ef, channels=RP.EDIT_CHANNELS, **kw)
            row[tag] = {"pages": {p.name: page(p) for p in pages},
                        "refused": sorted({(q.name, q.klass) for q in refused})}
        bound = RP.scenery_surface(blob, ef, channels=RP.READINGS["bound"])[0]
        row["bound"] = {p.name: [p.bpp, p.depth_source, p.palette_name] for p in bound}
        # CHANNEL D per page, whether or not a page is handed out there: the depths the draws read it at
        dd = {}
        for name, (off, cell) in sorted(offs.items()):
            r = RT.drawn_depth(ef, cell, off)
            if r is not None:
                dd[name] = [list(r.depths), [list(c) for c in r.clut_cells]]
        row["drawn"] = dd
        try:
            wide = RP.scenery_texel_pages(blob, ef, **WIDE)
        except Exception:                                         # a refused derivation has no surface
            wide = []
        row["wide15"] = {p.name: [p.hazards.render_route.verdict,
                                  sorted(f.bpp for f in p.hazards.render_route.own_feeds)]
                         for p in wide if p.bpp == 15}
        doc[str(ef)] = row
    out = _refuse_repo(os.path.abspath(out))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=1, default=list)
    print("surface: %d containers; %d pages on the edit reading, %d with the drawn-depth key -> %s"
          % (len(doc), sum(len(r["edit"]["pages"]) for r in doc.values()),
             sum(len(r["acked"]["pages"]) for r in doc.values()), out))
    return 0


#: what a page's record says an author is LICENSED to do, apart from the wording that quotes a number
LICENCE = ("bpp", "depth_source", "palette", "clut_offset", "conflict", "drawn_depths", "drawn_cluts",
           "scroll_dst", "scroll_src", "route", "own_feeds", "remedy", "remedy_claims")
WORDING = ("drawn_evidence", "scroll_remedy", "route_text", "remedy_text")


def surface_diff(a_path: str, b_path: str) -> int:
    with open(a_path, encoding="utf-8") as fh:
        a = json.load(fh)
    with open(b_path, encoding="utf-8") as fh:
        b = json.load(fh)
    licence, wording = [], Counter()
    for ef in sorted(set(a) | set(b), key=int):
        ra, rb = a.get(ef), b.get(ef)
        if ra is None or rb is None:
            licence.append((int(ef), "container", "in one dump only"))
            continue
        for tag in ("edit", "acked"):
            pa, pb = ra[tag]["pages"], rb[tag]["pages"]
            for n in sorted(set(pa) - set(pb)):
                licence.append((int(ef), tag, "page GONE", n, pa[n]["bpp"], pa[n]["depth_source"]))
            for n in sorted(set(pb) - set(pa)):
                licence.append((int(ef), tag, "page NEW", n, pb[n]["bpp"], pb[n]["depth_source"]))
            for n in sorted(set(pa) & set(pb)):
                for k in LICENCE:
                    if pa[n].get(k) != pb[n].get(k):
                        licence.append((int(ef), tag, "page %s" % k, n, pa[n].get(k), pb[n].get(k)))
                for k in WORDING:
                    if pa[n].get(k) != pb[n].get(k):
                        wording["%s: %s" % (tag, k)] += 1
            fa, fb = {tuple(x) for x in ra[tag]["refused"]}, {tuple(x) for x in rb[tag]["refused"]}
            for x in sorted(fa - fb):
                licence.append((int(ef), tag, "refusal GONE") + x)
            for x in sorted(fb - fa):
                licence.append((int(ef), tag, "refusal NEW") + x)
        if ra["bound"] != rb["bound"]:
            licence.append((int(ef), "bound", "the bound reading moved"))
        for n in sorted(set(ra["drawn"]) | set(rb["drawn"])):
            if ra["drawn"].get(n) != rb["drawn"].get(n):
                licence.append((int(ef), "channel D", "depths/CLUTs", n, ra["drawn"].get(n),
                                rb["drawn"].get(n)))
        for n in sorted(set(ra["wide15"]) | set(rb["wide15"])):
            if ra["wide15"].get(n) != rb["wide15"].get(n):
                licence.append((int(ef), "wide 15bpp", "verdict/own feed", n, ra["wide15"].get(n),
                                rb["wide15"].get(n)))
    print("SURFACE -- what the kit licenses and refuses, %s against %s" % (os.path.basename(a_path),
                                                                         os.path.basename(b_path)))
    print("   containers: %d and %d" % (len(a), len(b)))
    print("   LICENCE changes (a page, a refusal, a depth, a palette, a verdict): %d" % len(licence))
    for x in licence:
        print("      ef%03d %s" % (x[0], " | ".join(str(v) for v in x[1:])))
    print("   wording that quotes a measured number, changed on: %s" % (dict(wording) or "nothing"))
    print("-> %s" % _dump("surface-diff.json", {"a": a_path, "b": b_path, "licence": licence,
                                                "wording": dict(wording)}))
    return 1 if licence else 0


def main(argv=None) -> int:
    args = list(argv if argv is not None else sys.argv[1:])
    if args[:1] == ["raw"]:
        return raw()
    if args[:1] == ["tables"]:
        return tables()
    if args[:1] == ["surface"] and "--out" in args:
        return surface(args[args.index("--out") + 1])
    if args[:1] == ["surface-diff"] and len(args) == 3:
        return surface_diff(args[1], args[2])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())

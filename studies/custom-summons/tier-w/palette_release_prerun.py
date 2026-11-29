r"""W6b-3i OPEN DECISION (1), RUN OFFLINE -- does recolouring a NOVEL-DEPENDENT palette move one surface, or a model too?

    py palette_release_prerun.py                    # ef424 pal.s0.x48_y244.e16, the spec beside this file
    py palette_release_prerun.py --reuse            # keep renders already on disk
    py palette_release_prerun.py --sweep            # every container that holds one of the 122: THE SENTINEL SWEEP

THE QUESTION
------------
122 palettes read ``UNBOUND at COMPLETE so-coverage (NOVEL-DEPENDENT)``: no GEOM model binds them, and the
container's ``so`` coverage is complete only through the multi-part records W6b-3 taught the kit to read.
A release would call them ``shared = False`` -- "no GEOM model reads it".  This runs that sentence on one
palette before a cast is asked to: recolour it through the kit, render stock and edit headless, and say
which draws moved.

(It ran on 2026-11-28 with the guard armed; the cast followed, and the release was taken the same day at the
owner's word.  The kit now calls the 122 ``shared = False`` under the same verdict name, and this script
still reproduces the evidence that was taken on: `PLAN.md`, the W6b-3i bullet, "DECISION (1)".)

WHAT THIS RUNS
--------------
1. THE VERDICT UNDER TEST: the kit's own palette map must still call the target NOVEL-DEPENDENT, and the
   container's multi-part records are listed with the pairs they name.
2. THE PRIM TABLE: every textured primitive the plugin emits for the stock container, by primitive type,
   page, depth and CLUT.  Who draws through the target's CLUT, and are the multi-part records' own pairs
   drawn at all.
3. THE EDIT: the committed spec built through ``reskin.build`` (the cast path), rendered against stock
   over the whole cast.  Frames that change, and where the first changed frame sits against the first
   frame the target's readers are drawn on.
4. THE FALSIFIER -- A WRONG WORLD ON PURPOSE.  A SCRATCH copy of the container with every entry of the
   multi-part records re-aimed at the target's CLUT cell: a GEOM model that DOES read the palette.  The
   prim table must show the model's primitives now carrying the target's CLUT (the record is what gives a
   model its CLUT word), and the same recolour applied to that copy must change frames the stock one did
   not.  If it does not, the diff in step 3 could not have shown a model moving, and proves nothing.

The verdict it wants is ``ONE-SURFACE``: the edit changes frames only where the target's own readers are
drawn, and the wrong world lights up frames outside that window.

THE SENTINEL SWEEP (``--sweep``)
--------------------------------
One palette on one container is one cast.  The sweep asks the plugin the same question about all of them,
headless: in every container that holds a NOVEL-DEPENDENT palette, EVERY indexed ``so`` record entry
(multi-part and single alike) is re-aimed at a CLUT cell of its own that nothing else uses -- a sentinel --
and the prim stream is tabulated beside stock's.  A model's primitives follow their record to its sentinel.

* A guarded palette whose readers are the same primitives on the same frames in both runs is read by
  nothing a record drives -- the release's sentence, measured rather than derived.
* A guarded palette that LOSES readers was being read by a model through something the record does not say
  (an offset from its CLUT word, say), and must not be released.
* Primitives that land on a CLUT that is neither stock's nor a sentinel would be that arithmetic, caught.

Everything it writes goes to ``C:\gd\SCRATCH\summon-format\repaint-w6b\palette-release`` (edited containers
and frames rendered from them).  Nothing is deployed.  The wrong-world container is never built by the kit
and never leaves SCRATCH.
"""
from __future__ import annotations

import argparse
import json
import os
import struct
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

import reskin as RS_STUDY                                        # noqa: E402,F401  (sets up sys.path)
from ff9mapkit.summons import reskin as RSK                      # noqa: E402

_REPO = os.path.normpath(os.path.join(_HERE, "..", "..", ".."))
assert os.path.normcase(os.path.abspath(RSK.__file__)).startswith(
    os.path.normcase(os.path.join(_REPO, "ff9mapkit"))), RSK.__file__

CORPUS = Path(r"C:\gd\SCRATCH\summon-format")
OUT = CORPUS / "repaint-w6b" / "palette-release"
HEADLESS = os.path.join(_REPO, "studies", "custom-summons", "headless")
RASTER = os.path.join(HEADLESS, "raster.py")
SPEC = os.path.join(_HERE, "odin_palette_release.toml")
GUARDED = "UNBOUND at COMPLETE so-coverage (NOVEL-DEPENDENT)"

#: the cast mark's hue class: a pixel is "green" when its hue sits in this arc with real saturation and
#: value.  Odin's own cast is pink, red, yellow, violet and white; the pre-run measures how empty this class
#: is on the stock render before the cast is asked to count it.  (The headless stage opens every cast with a
#: caster burst no in-game capture has, and that burst IS partly in this class -- so the class is counted
#: inside the readers' frames, and the in-game cast is judged against a stock cast of its own.)
GREEN_HUE = (90.0, 160.0)
GREEN_MIN_S, GREEN_MIN_V = 0.30, 0.20


def green_mask(rgb):
    """Boolean mask of the green class over an (h, w, 3) uint8 array."""
    import numpy as np
    a = rgb.astype(np.float32) / 255.0
    mx, mn = a.max(-1), a.min(-1)
    d = mx - mn
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    with np.errstate(divide="ignore", invalid="ignore"):
        h = np.where(mx == g, 60.0 * ((b - r) / d) + 120.0, -1.0)
        s = np.where(mx > 0, d / mx, 0.0)
    return (mx == g) & (d > 0) & (h >= GREEN_HUE[0]) & (h <= GREEN_HUE[1]) & (s >= GREEN_MIN_S) & (mx >= GREEN_MIN_V)


def clut_word(cell: Tuple[int, int]) -> int:
    return (cell[0] // 16) | (cell[1] << 6)


# --------------------------------------------------------------------------- the prim table (child process)
def _prim_table(ef: int, container: str) -> List[dict]:
    """Every textured primitive the plugin emits, by (type, page, depth, CLUT).  Runs the plugin: call it
    through :func:`prim_table`, which gives it a process of its own."""
    sys.path.insert(0, HEADLESS)
    import raster as R                                           # noqa: E402
    import sfx_host as H                                         # noqa: E402
    blob = Path(container).read_bytes()
    bin_dir, _sha = H.resolve_bin(None)
    res = R.run(bin_dir, blob, ef, frames=set(), keep_prims=True)
    names = {H.POLY_FT3: "FT3", H.POLY_FT4: "FT4", H.POLY_GT3: "GT3", H.POLY_GT4: "GT4"}
    tab: Dict[tuple, dict] = defaultdict(lambda: {"prims": 0, "frames": set()})
    for f, prims in res["prim_log"].items():
        tp_state = 0
        for code, body, _otz in prims:
            base = code & 0xFC
            if base in H.POLY_UV and code & 0x04:
                uvw, ci, ti, _xyw = H.POLY_UV[base]
                words = struct.unpack_from("<%dI" % (len(body) // 4), body)
                if max(uvw) >= len(words):
                    continue
                tp, cw, kind = (words[ti] >> 16) & 0x1FF, words[ci] >> 16, names[base]
            elif base in (H.SPRT, H.SPRT_8, H.SPRT_16) and code & 0x04:
                words = struct.unpack_from("<%dI" % (len(body) // 4), body)
                if len(words) < 3:
                    continue
                tp, cw, kind = tp_state, words[2] >> 16, "SPRT"
            elif code == H.DR_TPAGE and len(body) >= 4:
                tp_state = struct.unpack_from("<I", body)[0] & 0x1FF
                continue
            else:
                continue
            px, py, _abr, bpp = H.tpage_fields(tp)
            cx, cy = H.clut_fields(cw) if bpp != 15 else (-1, -1)
            d = tab[(kind, px, py, bpp, cx, cy)]
            d["prims"] += 1
            d["frames"].add(f)
    return [{"kind": k[0], "page": [k[1], k[2]], "bpp": k[3], "clut": [k[4], k[5]], "prims": d["prims"],
             "n_frames": len(d["frames"]), "frames": [min(d["frames"]), max(d["frames"])]}
            for k, d in sorted(tab.items(), key=lambda kv: (kv[0][5], kv[0][4], kv[0][1], kv[0][0]))] + [
        {"cast_frames": res["frames"], "faults": len(res["faults"])}]


def prim_table(ef: int, container: Path, timeout: float = 600.0) -> Tuple[List[dict], dict]:
    cp = subprocess.run([sys.executable, os.path.abspath(__file__), "--child-prims", str(ef), str(container)],
                        capture_output=True, text=True, timeout=timeout)
    if cp.returncode != 0:
        raise SystemExit("the headless prim run failed for %s:\n%s" % (container, (cp.stdout + cp.stderr)[-3000:]))
    rows = json.loads(cp.stdout.strip().splitlines()[-1])
    return rows[:-1], rows[-1]


def readers(rows: List[dict], cell: Tuple[int, int]) -> List[dict]:
    return [r for r in rows if tuple(r["clut"]) == tuple(cell)]


# --------------------------------------------------------------------------- renders
def _render(ef: int, container: Optional[Path], frames: str, dest: Path, scale: int) -> subprocess.Popen:
    cmd = [sys.executable, "-I", RASTER, "run", "--ef", str(ef), "--frames", frames, "--scale", str(scale),
           "--out", str(dest)]
    if container is not None:
        cmd += ["--container", str(container)]
    return subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=HEADLESS)


def _frames_of(d: Path) -> Dict[int, "object"]:
    import numpy as np
    from PIL import Image
    return {int(p.stem[1:]): np.asarray(Image.open(p).convert("RGB"), np.uint8) for p in sorted(d.glob("f*.png"))}


def _moved(a: dict, b: dict) -> Dict[int, int]:
    import numpy as np
    out = {}
    for f in sorted(set(a) & set(b)):
        n = int((np.abs(a[f].astype(np.int16) - b[f].astype(np.int16)).max(-1) > 1).sum())
        if n:
            out[f] = n
    return out


def _sheet(fr: dict, rows: Tuple[str, ...], picks: List[int], path: Path) -> Path:
    from PIL import Image
    h, w = fr[rows[0]][picks[0]].shape[:2]
    img = Image.new("RGB", (w * len(picks), h * len(rows)))
    for j, f in enumerate(picks):
        for i, t in enumerate(rows):
            img.paste(Image.fromarray(fr[t][f]), (j * w, i * h))
    img.save(path)
    (path.parent / (path.stem + ".frames.txt")).write_text(
        "columns: frames %s\nrows: %s\n" % (picks, ", ".join(rows)), encoding="utf-8")
    return path


# --------------------------------------------------------------------------- the run
def run(spec_path: str, out: Path, reuse: bool = False, scale: int = 2) -> dict:
    spec = RSK.load_spec(spec_path)
    ef = int(spec["reskin"]["effect"])
    enabled = [t for t in spec["reskin"]["target"] if t.get("enabled")]
    assert len(enabled) == 1, "the cast edits ONE palette"
    name = enabled[0]["name"]
    blob = (CORPUS / ("ef%03d.bytes" % ef)).read_bytes()
    out.mkdir(parents=True, exist_ok=True)

    # 1. the verdict under test, from the shipped palette map
    attrib = RSK.attribution(blob)
    pmap = RSK.palette_map(blob, effect=ef, attrib=attrib)
    pal = next(p for p in pmap.palettes if p.name == name)
    # the CLASS, by its verdict name.  `pal.shared` is not asked: it was True when this ran before the
    # cast and is False since the release (2026-11-28), and the run measures the same thing either way.
    assert pal.shared_reason.startswith(GUARDED), (name, pal.shared_reason[:80])
    assert attrib.complete and attrib.complete_is_novel_dependent
    novel = sorted({(b.geom, b.record_at) for b in attrib.bindings if b.novel})
    novel_pairs = sorted({(b.page, b.bpp, b.cell) for b in attrib.bindings if b.novel})
    bound_cells = sorted({b.cell for b in attrib.bindings if not b.direct})
    guarded = [p.name for p in pmap.palettes if p.slot >= 0 and p.shared_reason.startswith(GUARDED)]

    # 3a. the edit, through the kit
    b = RSK.build(spec, spec_path, blob=blob)
    b.check = RSK.self_check(b)
    green = out / ("ef%03d.green.bytes" % ef)
    green.write_bytes(b.patched)
    changed = [i for i in range(len(blob)) if blob[i] != b.patched[i]]
    assert changed and pal.off <= min(changed) and max(changed) < pal.off + 2 * pal.entries, "the edit left its palette"

    # 4a. the wrong world: every entry of the multi-part records re-aimed at the target's CLUT cell
    wrong = bytearray(blob)
    aimed = []
    for _geom, at in novel:
        nparts = (struct.unpack_from("<H", blob, at + 4)[0] - 8) // 8
        for k in range(nparts):
            struct.pack_into("<H", wrong, at + 10 + 4 * k, clut_word(pal.vram))
            aimed.append("record %#x entry %d" % (at, k))
    wrong_path = out / ("ef%03d.wrong.bytes" % ef)
    wrong_path.write_bytes(bytes(wrong))
    wrong_green = bytearray(wrong)
    for i in changed:
        wrong_green[i] = b.patched[i]
    wrong_green_path = out / ("ef%03d.wrong-green.bytes" % ef)
    wrong_green_path.write_bytes(bytes(wrong_green))

    # 2 + 4b. the prim tables
    stock_rows, stock_meta = prim_table(ef, CORPUS / ("ef%03d.bytes" % ef))
    wrong_rows, _wm = prim_table(ef, wrong_path)
    mine = readers(stock_rows, pal.vram)
    assert mine, "no draw reads the target's CLUT headless -- nothing to cast"
    f0, f1 = min(r["frames"][0] for r in mine), max(r["frames"][1] for r in mine)
    drawn_pairs = {(tuple(r["page"]), r["bpp"], tuple(r["clut"])) for r in stock_rows}
    novel_drawn = {"%s@%d through %s" % (pg, bpp, cell): (tuple(pg), bpp, tuple(cell)) in drawn_pairs
                   for pg, bpp, cell in novel_pairs}
    unbound_read = sorted({tuple(r["clut"]) for r in stock_rows if r["bpp"] != 15} - set(bound_cells))
    wrong_mine = readers(wrong_rows, pal.vram)
    wrong_extra = [r for r in wrong_mine if r not in mine]

    # 3b + 4c. the renders
    cast = "1-%d" % stock_meta["cast_frames"]
    sides = {"stock": None, "green": green, "wrong": wrong_path, "wrong-green": wrong_green_path}
    procs = {t: _render(ef, c, cast, out / t, scale) for t, c in sides.items()
             if not (reuse and (out / t / "summary.json").exists())}
    for t, p in procs.items():
        log, _ = p.communicate()
        if p.returncode != 0:
            raise SystemExit("render %s failed:\n%s" % (t, log[-3000:]))
    fr = {t: _frames_of(out / t) for t in sides}
    moved = _moved(fr["stock"], fr["green"])
    wrong_moved = _moved(fr["wrong"], fr["wrong-green"])
    outside = {f: n for f, n in moved.items() if not f0 <= f <= f1}
    wrong_outside = {f: n for f, n in wrong_moved.items() if not f0 <= f <= f1}
    greens = {t: {f: int(green_mask(v).sum()) for f, v in fr[t].items()} for t in ("stock", "green")}
    inside = lambda d: sum(n for f, n in d.items() if f0 <= f <= f1)             # noqa: E731
    g_stock_in, g_stock_out = inside(greens["stock"]), sum(greens["stock"].values()) - inside(greens["stock"])
    g_edit_in, g_edit_out = inside(greens["green"]), sum(greens["green"].values()) - inside(greens["green"])
    stock_green_frames = sorted(f for f, n in greens["stock"].items() if n)

    picks = sorted(sorted(moved, key=lambda f: -moved[f])[:4]) if moved else []
    sheet = _sheet(fr, ("stock", "green"), picks, out / "sheet.png") if picks else None
    wpicks = sorted(sorted(wrong_outside, key=lambda f: -wrong_outside[f])[:4]) if wrong_outside else []
    wsheet = _sheet(fr, ("wrong", "wrong-green"), wpicks, out / "sheet.wrong.png") if wpicks else None

    one_surface = bool(moved) and not outside and all(v for v in novel_drawn.values())
    falsifier = bool(wrong_extra) and bool(wrong_outside)
    verdict = ("ONE-SURFACE" if one_surface and falsifier else
               "NOTHING" if not moved else
               "UNPROVEN (the wrong world did not light up)" if one_surface else "MORE-THAN-ONE")
    rep = {
        "effect": ef, "palette": name, "clut": list(pal.vram), "verdict_under_test": pal.shared_reason[:60],
        "coverage": "%d/%d, %d through multi-part records" % (attrib.geom_with_so, attrib.geom_total,
                                                               attrib.geom_with_so_novel),
        "guarded_palettes": guarded,
        "multi_part_records": ["GEOM %#x record %#x" % g for g in novel],
        "multi_part_pairs_drawn": novel_drawn,
        "cluts_drawn_through_that_no_record_names": [list(c) for c in unbound_read],
        "build": {"sha256": b.sha_out, "changed_bytes": len(changed),
                  "self_check": "%d/%d" % (sum(1 for g in b.check.gates if g.ok), len(b.check.gates))},
        "readers": mine, "reader_frames": [f0, f1], "cast_frames": stock_meta["cast_frames"],
        "edit": {"frames_changed": len(moved), "span": [min(moved), max(moved)] if moved else None,
                 "px_changed": sum(moved.values()), "frames_changed_outside_the_readers": len(outside)},
        "green_class": {"stock_px_inside": g_stock_in, "stock_px_outside": g_stock_out,
                        "stock_frames": [stock_green_frames[0], stock_green_frames[-1]] if stock_green_frames else None,
                        "edit_px_inside": g_edit_in, "edit_px_outside": g_edit_out,
                        "edit_peak": max(greens["green"].items(), key=lambda kv: kv[1]) if greens["green"] else None},
        "wrong_world": {"re_aimed": aimed, "new_readers": wrong_extra,
                        "frames_changed": len(wrong_moved),
                        "frames_changed_outside_the_readers": len(wrong_outside),
                        "px_changed_outside_the_readers": sum(wrong_outside.values())},
        "sheet": str(sheet) if sheet else None, "sheet_wrong": str(wsheet) if wsheet else None,
        "verdict": verdict,
    }
    (out / "prerun.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    return rep


# --------------------------------------------------------------------------- the sentinel sweep
#: sentinel CLUT cells: the bottom rows of VRAM, 60 a row -- no container declares a palette there.
SENTINEL_Y0, SENTINEL_PER_ROW = 496, 60


def _by_clut(rows: List[dict]) -> Dict[Tuple[int, int], Tuple[int, int, int]]:
    """CLUT cell -> (prims, first frame, last frame) over every indexed row of a prim table."""
    out: Dict[Tuple[int, int], List[int]] = {}
    for r in rows:
        if r["bpp"] == 15:
            continue
        d = out.setdefault(tuple(r["clut"]), [0, 1 << 30, -1])
        d[0] += r["prims"]
        d[1], d[2] = min(d[1], r["frames"][0]), max(d[2], r["frames"][1])
    return {k: tuple(v) for k, v in out.items()}


def sweep(out: Path, jobs: int = 4) -> dict:
    """THE SENTINEL SWEEP -- see the module docstring."""
    from concurrent.futures import ThreadPoolExecutor
    import summon_camera as W                                    # noqa: E402  (the corpus walk)
    sw = out / "sweep"
    sw.mkdir(parents=True, exist_ok=True)
    work = []
    for path in W.corpus_paths():
        ef = int(os.path.basename(path)[2:5])
        blob = Path(path).read_bytes()
        try:
            attrib = RSK.attribution(blob)
            pmap = RSK.palette_map(blob, effect=ef, attrib=attrib)
        except Exception:                                        # noqa: BLE001  (not a reskin container)
            continue
        guarded = [p for p in pmap.palettes if p.slot >= 0 and p.shared_reason.startswith(GUARDED)]
        if not guarded:
            continue
        entries = sorted({(b.record_at, b.slot, b.cell, b.novel) for b in attrib.bindings if not b.direct})
        wrong = bytearray(blob)
        sent = {}
        for n, (at, slot, cell, nov) in enumerate(entries):
            s_cell = (16 * (n % SENTINEL_PER_ROW), SENTINEL_Y0 + n // SENTINEL_PER_ROW)
            assert struct.unpack_from("<H", blob, at + 10 + 4 * slot)[0] == clut_word(cell), (ef, hex(at), slot)
            struct.pack_into("<H", wrong, at + 10 + 4 * slot, clut_word(s_cell))
            sent[s_cell] = (at, slot, cell, nov)
        wp = sw / ("ef%03d.sentinel.bytes" % ef)
        wp.write_bytes(bytes(wrong))
        work.append((ef, Path(path), wp, guarded, sent))

    def tables(job):
        ef, stock_path, wrong_path, _g, _s = job
        return prim_table(ef, stock_path, timeout=1800.0), prim_table(ef, wrong_path, timeout=1800.0)

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        results = list(pool.map(tables, work))

    per = []
    tot = {"palettes": 0, "unmoved": 0, "read": 0, "entries": 0, "entries_drawn": 0,
           "novel_entries": 0, "novel_entries_drawn": 0, "moved": 0, "landed": 0, "stray": 0}
    for (ef, _sp, _wp, guarded, sent), ((s_rows, s_meta), (w_rows, _wm)) in zip(work, results):
        S, T = _by_clut(s_rows), _by_clut(w_rows)
        rec_cells = {v[2] for v in sent.values()}
        pal_rows = []
        for p in guarded:
            a, b = S.get(tuple(p.vram)), T.get(tuple(p.vram))
            pal_rows.append({"name": p.name, "stock": a, "sentinel": b, "unmoved": a == b})
        drawn = {c: T.get(c, (0, 0, 0))[0] for c in sent}
        moved = sum(S.get(c, (0,))[0] - T.get(c, (0,))[0] for c in rec_cells)
        stray = {str(c): v[0] for c, v in T.items() if c not in S and c not in sent}
        row = {"effect": ef, "cast_frames": s_meta["cast_frames"], "palettes": pal_rows,
               "entries": len(sent), "entries_drawn": sum(1 for n in drawn.values() if n),
               "novel_entries": sum(1 for v in sent.values() if v[3]),
               "novel_entries_drawn": sum(1 for c, v in sent.items() if v[3] and drawn[c]),
               "prims_moved_off_record_cells": moved, "prims_landed_on_sentinels": sum(drawn.values()),
               "prims_on_a_clut_neither_stock_nor_sentinel": stray,
               "moved_palettes": [r["name"] for r in pal_rows if not r["unmoved"]]}
        per.append(row)
        tot["palettes"] += len(pal_rows)
        tot["unmoved"] += sum(1 for r in pal_rows if r["unmoved"])
        tot["read"] += sum(1 for r in pal_rows if r["stock"])
        for k in ("entries", "entries_drawn", "novel_entries", "novel_entries_drawn"):
            tot[k] += row[k]
        tot["moved"] += moved
        tot["landed"] += row["prims_landed_on_sentinels"]
        tot["stray"] += sum(stray.values())
    ok = (tot["unmoved"] == tot["palettes"] and not tot["stray"] and tot["moved"] == tot["landed"]
          and tot["landed"] > 0)
    rep = {"containers": len(per), "totals": tot, "per_container": per, "verdict": "UNMOVED" if ok else "MOVED"}
    (out / "sweep.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    return rep


def _print_sweep(rep: dict) -> None:
    t = rep["totals"]
    for r in rep["per_container"]:
        print("ef%03d  %2d guarded palette(s), %2d read headless, %2d unmoved | record entries %2d (%2d drawn), "
              "multi-part %2d (%2d drawn) | prims off record cells %6d, onto sentinels %6d, stray %d%s"
              % (r["effect"], len(r["palettes"]), sum(1 for p in r["palettes"] if p["stock"]),
                 sum(1 for p in r["palettes"] if p["unmoved"]), r["entries"], r["entries_drawn"],
                 r["novel_entries"], r["novel_entries_drawn"], r["prims_moved_off_record_cells"],
                 r["prims_landed_on_sentinels"], sum(r["prims_on_a_clut_neither_stock_nor_sentinel"].values()),
                 ("  MOVED: " + ", ".join(r["moved_palettes"])) if r["moved_palettes"] else ""))
    print("%d containers, %d guarded palettes: %d unmoved (%d of them read by some draw headless); record entries "
          "%d (%d drawn), multi-part %d (%d drawn); %d prims left record cells, %d landed on sentinels, %d stray"
          % (rep["containers"], t["palettes"], t["unmoved"], t["read"], t["entries"], t["entries_drawn"],
             t["novel_entries"], t["novel_entries_drawn"], t["moved"], t["landed"], t["stray"]))
    print("SWEEP VERDICT: %s" % rep["verdict"])


def main(argv=None) -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "--child-prims":
        print(json.dumps(_prim_table(int(sys.argv[2]), sys.argv[3])))
        return 0
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--spec", default=SPEC)
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--reuse", action="store_true")
    ap.add_argument("--scale", type=int, default=2)
    ap.add_argument("--sweep", action="store_true", help="the sentinel sweep over every container holding one")
    ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args(argv)
    out = Path(a.out)
    assert os.path.normcase(str(out.resolve())).startswith(os.path.normcase(str(CORPUS))), "SCRATCH only"
    if a.sweep:
        rep = sweep(out, jobs=a.jobs)
        _print_sweep(rep)
        return 0 if rep["verdict"] == "UNMOVED" else 1
    rep = run(a.spec, out, reuse=a.reuse, scale=a.scale)
    print("ef%03d %s  CLUT %s  -- %s" % (rep["effect"], rep["palette"], tuple(rep["clut"]), rep["verdict_under_test"]))
    print("  coverage %s; multi-part: %s" % (rep["coverage"], ", ".join(rep["multi_part_records"])))
    for k, v in rep["multi_part_pairs_drawn"].items():
        print("    its pair %s: %s" % (k, "drawn" if v else "NOT drawn"))
    print("  CLUTs drawn through that no record names: %s" % rep["cluts_drawn_through_that_no_record_names"])
    for r in rep["readers"]:
        print("  reader: %-4s page %s @%dbpp  %d prims on %d frames %s"
              % (r["kind"], tuple(r["page"]), r["bpp"], r["prims"], r["n_frames"], r["frames"]))
    e, g, w = rep["edit"], rep["green_class"], rep["wrong_world"]
    print("  build %s (%d bytes, self-check %s)" % (rep["build"]["sha256"][:12], rep["build"]["changed_bytes"],
                                                    rep["build"]["self_check"]))
    print("  edit: %d frames change %s, %d px; outside the readers' frames %s: %d"
          % (e["frames_changed"], e["span"], e["px_changed"], rep["reader_frames"],
             e["frames_changed_outside_the_readers"]))
    print("  green class inside the readers' frames: stock %d px, edit %d px (peak %s); outside them: stock %d px "
          "on frames %s, edit %d px (the opening burst and the fire: the same on both sides)"
          % (g["stock_px_inside"], g["edit_px_inside"], g["edit_peak"], g["stock_px_outside"], g["stock_frames"],
             g["edit_px_outside"]))
    print("  wrong world (%s): %d new reader row(s); the same recolour changes %d frames, %d outside (%d px)"
          % (", ".join(w["re_aimed"]), len(w["new_readers"]), w["frames_changed"],
             w["frames_changed_outside_the_readers"], w["px_changed_outside_the_readers"]))
    print("  sheets: %s | %s" % (rep["sheet"], rep["sheet_wrong"]))
    print("  PRE-RUN VERDICT: %s" % rep["verdict"])
    return 0 if rep["verdict"] == "ONE-SURFACE" else 1


if __name__ == "__main__":
    sys.exit(main())

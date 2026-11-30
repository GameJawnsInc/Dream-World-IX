r"""THE `so-part` CAST, RUN OFFLINE -- does a repaint of a page only a multi-part record's faces read
reach the screen, built through the kit's default surface with no depth or readership acknowledgement?

    py part_cast_prerun.py                       # ef179, GEOM 0xa0830 entry 1: stamp, build, diff headless
    py part_cast_prerun.py --noop                # the falsifier: the unedited art moves nothing
    py part_cast_prerun.py --only cell.s0.x640_y256      # one cell marked, the rest named and stock
    py part_cast_prerun.py --art DIR             # stamp the cast mark into an export-art directory, and stop

THE QUESTION
------------
Since 2026-11-29 the faces of a multi-part `so` record are readers on the default edit surface (`so-part`,
`SO-ORDER.md` section 11): 85 cells that refused became pages, each licensed on which bytes a face is
SUBMITTED with.  None had been painted through that licence and looked at.  This runs one, the way an
author would: export at the default reading, paint, build.  No key that licenses a DEPTH or a
READERSHIP is stated (`acknowledge_drawn_depth`, `acknowledge_array_depth`, the displacement keys).
The one key the rows carry is `acknowledge_spill`, which every picture that crosses a page boundary
has always needed: it is the author saying the edit is a multi-cell one, and it licenses nothing.

THE VEHICLE
-----------
ef179 (Leviathan), GEOM `0xa0830`, entry 1 of its three-entry record `0xa0810`: 8bpp through CLUT (0,245).  Its
picture is 256 texels wide and spans FOUR cells -- (576,256), (576,384), (640,256), (640,384) -- so the
kit's own rule makes the model the edit unit and the spec names all four.  On `single-part`, the
surface before, every one of the four refuses `depth-unknown`.  The draw census reads each of them at
8bpp through that CLUT and at no other depth, on 265 frames (2.2 to 3.3 M shown fragments a cell).
`cell.s0.x576_y384` was cast once before as a CHANNEL-D page (`leviathan_drawn.toml`, 2026-11-28,
bands); the other three have never been painted.

WHAT THIS RUNS
--------------
1. `export_art` at the kit's default reading hands out the four PNGs with no key;
2. ZEBRA (`drawn_feed_prerun.zebra`): every opaque texel set to the palette's brightest or darkest
   opaque entry in 16-row bands;
3. `repaint.build` on a spec of four `[[reskin.texel]]` rows, each saying `acknowledge_spill` and
   no other key;
4. `raster.py diff` renders stock and the build over the frames the draw census saw the cells read,
   and the run's own books say whose fragments drew the screen.

The verdict it wants is ``DIRECT``: screen frames change, and each marked cell's own fragments drew
the screen on both sides.  ``--only`` marks one cell and leaves the other three stock, which is the
per-cell attribution: where on the picture that cell's bytes land.

Everything it writes goes to ``C:\gd\SCRATCH\summon-format\repaint-w6b\leviathan-part`` (decoded and
repainted Square-Enix art, and frames rendered from it).  Nothing is deployed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import List, Optional, Sequence

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

import drawn_feed_prerun as PRE                                   # noqa: E402  (sets up sys.path)
import census_dirs as CD                                          # noqa: E402
from ff9mapkit.summons import part_order as PO                    # noqa: E402
from ff9mapkit.summons import repaint as RP                       # noqa: E402

CORPUS = PRE.CORPUS
RASTER = PRE.RASTER
ROOT = Path(CORPUS) / "repaint-w6b" / "leviathan-part"
#: the vehicle: (effect, GEOM, the entry of its record whose faces read the cells)
EFFECT, GEOM, ENTRY = 179, 0xA0830, 1
#: the row key that says an edit crosses a page boundary (`repaint._gate_spill_columns`)
ACK_SPILL = "acknowledge_spill"


def unit(blob: bytes, ef: int = EFFECT, geom: int = GEOM, entry: int = ENTRY) -> List[object]:
    """The cells one multi-part reader's picture covers, as the default surface hands them out.

    Every one must be what this cast is about: a `so-uv` page read by that (GEOM, entry), carrying no
    refusal, and REFUSED on `single-part` -- so the only thing licensing it is the `so-part` channel.
    """
    pages, refused = RP.scenery_surface(blob, ef, channels=RP.EDIT_CHANNELS)
    beside = {r.name for r in refused}
    before = {p.name for p in RP.scenery_surface(blob, ef, channels=RP.DISPLACED_CHANNELS)[0]}
    out = [p for p in pages if p.hazards is not None
           and any(r.key == (geom, entry) for r in p.hazards.readers)]
    assert out, "no page of ef%03d is read by GEOM %#x entry %d" % (ef, geom, entry)
    for p in out:
        assert p.depth_source == "so-uv" and p.name not in beside, (p.name, p.depth_source)
        assert p.name not in before, "%s is a page without `so-part` too: not this cast's" % p.name
        assert PO.row(ef, p.hazards.readers[0].record_at) is not None
    return sorted(out, key=lambda p: p.name)


def _png(art: Path, page) -> Path:
    return art / ("%s.png" % page.name)


def _read(png: Path, page) -> bytes:
    return (RP.read_indexed4_png(png, page.w, page.h) if page.bpp == 4
            else RP.read_indexed_png(png, page.w, page.h, 256))


def _write(blob: bytes, page, raw: bytes, png: Path) -> None:
    words = RP.palette_words(blob, page)
    if page.bpp == 4:
        RP.write_indexed4_png(raw, words, page.w, page.h, png)
    else:
        RP.write_indexed_png(raw, words, page.w, page.h, png)


def stamp(blob: bytes, pages: Sequence[object], art: Path, only: Optional[Sequence[str]] = None) -> List[dict]:
    """Overwrite the export's own PNG of each marked page with the zebra.  Refuses a PNG that is not
    the stock page (the export is the source of truth for the guards), so a stamp cannot land twice."""
    out = []
    for p in pages:
        if only and p.name not in only:
            continue
        png = _png(art, p)
        stock = blob[p.page_offset:p.page_offset + p.page_bytes]
        assert _read(png, p) == stock, "%s is not the stock page -- re-export first" % png
        raw = PRE.zebra(blob, p)
        _write(blob, p, raw, png)
        out.append({"name": p.name, "png": str(png), "sha256": hashlib.sha256(png.read_bytes()).hexdigest(),
                    "bpp": p.bpp, "palette": p.palette_name, "page_offset": hex(p.page_offset),
                    "texels_changed": sum(1 for a, b in zip(raw, stock) if a != b)})
    return out


def spec_of(blob: bytes, ef: int, pages: Sequence[object], art: Path, label: str) -> dict:
    """Four rows.  The default surface licenses these pages outright, so no depth or readership key
    is stated; `acknowledge_spill` says the edit crosses a page boundary, as any such picture must."""
    return {"reskin": {"effect": ef, "label": label, "expect_sha256": hashlib.sha256(blob).hexdigest(),
                       "texel": [{"name": p.name, "source": str(_png(art, p)), "expect_bpp": p.bpp,
                                  "expect_page_offset": p.page_offset, "expect_page_bytes": p.page_bytes,
                                  "expect_cell": list(p.cell), ACK_SPILL: True} for p in pages]}}


#: the only acknowledgement the cast's rows may carry
ALLOWED_KEYS = frozenset((ACK_SPILL,))


def run(ef: int, out: Path, noop: bool = False, only: Optional[Sequence[str]] = None) -> dict:
    blob = (Path(CORPUS) / ("ef%03d.bytes" % ef)).read_bytes()
    if out.exists():
        shutil.rmtree(out)
    art = out / "art"
    man = RP.export_art(blob, ef, art, overlays=False, scaffold=True)
    assert man["readership"] == RP.DEFAULT_READING and "so-part" in man["channels"], man["readership"]
    pages = unit(blob, ef)
    marks = [] if noop else stamp(blob, pages, art, only)
    spec = spec_of(blob, ef, pages, art, "so-part-prerun")
    assert {k for r in spec["reskin"]["texel"] for k in r if k.startswith("acknowledge")} <= ALLOWED_KEYS
    b = RP.build(spec, str(art / "prerun.toml"), blob=blob)
    check = RP.self_check(b)
    patched = out / ("ef%03d.patched.bytes" % ef)
    patched.write_bytes(b.patched)
    # the frame window is roll 0's: the pre-run renders from a fresh process, which is roll 0
    stats = json.loads((Path(CD.SCREEN[0]) / ("ef%03d" % ef) / "summary.json").read_text(encoding="utf-8"))
    keys = {p.name: "x%d_y%d@%d" % (p.cell + (p.bpp,)) for p in pages}
    wins = [stats["read_cells"][k]["frames"] for k in keys.values()]
    f0, f1 = min(w[0] for w in wins), max(w[1] for w in wins)
    cp = subprocess.run([sys.executable, "-I", RASTER, "diff", "--ef", str(ef), "--b", str(patched),
                         "--frames", "%d-%d" % (f0, f1), "--out", str(out / "diff")],
                        capture_output=True, text=True, cwd=os.path.dirname(RASTER))
    if cp.returncode != 0:
        raise SystemExit(cp.stdout[-2000:] + cp.stderr[-2000:])
    d = json.loads((out / "diff" / "diff.json").read_text(encoding="utf-8"))
    sides = {t: json.loads((out / "diff" / t / "summary.json").read_text(encoding="utf-8")) for t in "ab"}
    scr = {n: {t: sides[t]["visible_cells"].get(k, {}).get("pixels", 0) for t in "ab"} for n, k in keys.items()}
    tgt = {n: {t: sides[t]["render_target_cells"].get(k, {}).get("pixels", 0) for t in "ab"}
           for n, k in keys.items()}
    changed = {f: r["changed_px"] for f, r in d["frames"].items() if r["changed_px"]}
    marked = [m["name"] for m in marks]
    drew = all(scr[n]["a"] and scr[n]["b"] for n in marked)
    verdict = "NOTHING" if not changed else "DIRECT" if marked and drew else "CHANGED-UNEXPLAINED"
    sheet = (PRE._sheet({"stock": PRE._frames_of(out / "diff" / "a"), "zebra": PRE._frames_of(out / "diff" / "b")},
                        ("stock", "zebra"), {int(f): n for f, n in changed.items()}, out / "sheet.png")
             if changed else None)
    rep = {"effect": ef, "geom": hex(GEOM), "entry": ENTRY, "reading": b.reading,
           "acknowledgements": sorted({k for r in spec["reskin"]["texel"] for k in r if k.startswith("ack")}),
           "cells": [{"name": p.name, "bpp": p.bpp, "depth_source": p.depth_source, "palette": p.palette_name,
                      "readers": [r.who for r in p.hazards.readers]} for p in pages],
           "marked": marks, "build_sha256": b.sha_out,
           "self_check": "%d/%d" % (sum(1 for g in check.gates if g.ok), len(check.gates)),
           "bytes_moved": len(check.changed), "frames": [f0, f1], "frames_drawn": len(d["frames"]),
           "frames_changed": len(changed), "screen_px_changed": sum(changed.values()),
           "cell_direct_to_screen_px": scr, "cell_into_target_px": tgt,
           "sheet": str(sheet) if sheet else None, "verdict": verdict}
    (out / "prerun.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    return rep


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--ef", type=int, default=EFFECT)
    ap.add_argument("--noop", action="store_true",
                    help="THE FALSIFIER: build the UNEDITED art -- no byte may move and no frame differ")
    ap.add_argument("--only", action="append", metavar="CELL",
                    help="mark this cell alone (repeatable); the model's other cells are named and stock")
    ap.add_argument("--art", metavar="DIR",
                    help="stamp the cast mark into this export-art directory's own PNGs and stop")
    a = ap.parse_args(argv)
    blob = (Path(CORPUS) / ("ef%03d.bytes" % a.ef)).read_bytes()
    if a.art:
        print(json.dumps(stamp(blob, unit(blob, a.ef), Path(a.art), a.only), indent=1))
        return 0
    tag = "noop" if a.noop else ("only-" + "+".join(n.split(".")[-1] for n in a.only)) if a.only else "all"
    rep = run(a.ef, ROOT / ("prerun-%s" % tag), noop=a.noop, only=a.only)
    print(json.dumps(rep, indent=1))
    return 0 if rep["verdict"] == ("NOTHING" if a.noop else "DIRECT") else 1


if __name__ == "__main__":
    raise SystemExit(main())

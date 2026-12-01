r"""THE `so-part` CAST, RUN OFFLINE -- does a repaint of a page only a multi-part record's faces read
reach the screen, built through the kit's default surface with no depth or readership acknowledgement?

    py part_cast_prerun.py                       # ef179, GEOM 0xa0830 entry 1: stamp, build, diff headless
    py part_cast_prerun.py --noop                # the falsifier: the unedited art moves nothing
    py part_cast_prerun.py --only cell.s0.x640_y256      # one cell marked, the rest named and stock
    py part_cast_prerun.py --art DIR             # stamp the cast mark into an export-art directory, and stop
    py part_cast_prerun.py --vehicle odin        # another reader's picture (`VEHICLES`)
    py part_cast_prerun.py --vehicles            # the vehicles, and what each one's cells are
    py part_cast_prerun.py --vehicle leviathan-id9 --unkeyed    # what the kit says with the extra key left out

THE QUESTION
------------
Since 2026-11-29 the faces of a multi-part `so` record are readers on the default edit surface (`so-part`,
`SO-ORDER.md` section 11): 85 cells that refused became pages, each licensed on which bytes a face is
SUBMITTED with.  None had been painted through that licence and looked at.  This runs one, the way an
author would: export at the default reading, paint, build.  No key that licenses a DEPTH or a
READERSHIP is stated (`acknowledge_drawn_depth`, `acknowledge_array_depth`, the displacement keys).
The one key the rows carry is `acknowledge_spill`, which every picture that crosses a page boundary
has always needed: it is the author saying the edit is a multi-cell one, and it licenses nothing.

THE VEHICLES
------------
`VEHICLES` names each (effect, GEOM, entry) this has been run for.  The first, and the default:

ef179 (Leviathan), GEOM `0xa0830`, entry 1 of its three-entry record `0xa0810`: 8bpp through CLUT (0,245).  Its
picture is 256 texels wide and spans FOUR cells -- (576,256), (576,384), (640,256), (640,384) -- so the
kit's own rule makes the model the edit unit and the spec names all four.  On `single-part`, the
surface before, every one of the four refuses `depth-unknown`.  The draw census reads each of them at
8bpp through that CLUT and at no other depth, on 265 frames (2.2 to 3.3 M shown fragments a cell).
`cell.s0.x576_y384` was cast once before as a CHANNEL-D page (`leviathan_drawn.toml`, 2026-11-28,
bands); the other three have never been painted.

The later ones (`SO-ORDER.md` section 14) were picked for what they could get wrong: another
container, a reader that takes a NON-ZERO second pair (so the cell the kit hands out is not the cell
the record's tpage names), a cell of the same picture that no draw of any roll reads, a 15bpp page the
render-target guard holds, and a page read at two depths.  A vehicle may state ONE more key, by name,
where the kit's own gate asks for it (`Vehicle.extra`); the run records the refusal the build makes
without that key before it builds with it.

WHAT THIS RUNS
--------------
1. `export_art` at the kit's default reading hands out the PNGs with no key (the `direct15` lane for a
   15bpp page: an RGBA picture and its STP sidecar);
2. ZEBRA (`drawn_feed_prerun.zebra`): every opaque texel set to the palette's brightest or darkest
   opaque entry in 16-row bands (15bpp: white or near-black at the texel's own STP bit, cutout kept);
3. `repaint.build` on a spec of `[[reskin.texel]]` rows, each saying `acknowledge_spill` where the
   picture covers more than one cell, and no other key but the vehicle's stated one;
4. `raster.py diff` renders stock and the build over the frames the draw census saw the cells read
   (the whole cast where it saw none of them read), and the run's own books say whose fragments drew
   the screen.

THE VERDICT IS REGISTERED BEFORE THE RENDER (`expected`): ``DIRECT`` where the draw census reads a
marked cell at the page's own depth -- screen frames change, and each such cell's own fragments drew
the screen on both sides; ``NOTHING`` where it reads none of the marked cells -- no frame differs.
``--only`` marks some cells and leaves the others stock, which is the per-cell attribution: where on
the picture that cell's bytes land.

Everything it writes goes to ``C:\gd\SCRATCH\summon-format\repaint-w6b\leviathan-part`` (the first
vehicle) or ``...\repaint-w6b\so-part-casts\<vehicle>`` (decoded and repainted Square-Enix art, and
frames rendered from it).  Nothing is deployed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

import drawn_feed_prerun as PRE                                   # noqa: E402  (sets up sys.path)
import census_dirs as CD                                          # noqa: E402
from ff9mapkit.summons import part_order as PO                    # noqa: E402
from ff9mapkit.summons import render_target as RT                 # noqa: E402
from ff9mapkit.summons import repaint as RP                       # noqa: E402

CORPUS = PRE.CORPUS
RASTER = PRE.RASTER
ROOT = Path(CORPUS) / "repaint-w6b" / "leviathan-part"
#: every vehicle after the first keeps its evidence here, one folder a vehicle
CASTS_ROOT = Path(CORPUS) / "repaint-w6b" / "so-part-casts"
#: the vehicle: (effect, GEOM, the entry of its record whose faces read the cells)
EFFECT, GEOM, ENTRY = 179, 0xA0830, 1
#: the row key that says an edit crosses a page boundary (`repaint._gate_spill_columns`)
ACK_SPILL = "acknowledge_spill"


@dataclass(frozen=True)
class Vehicle:
    """One multi-part reader's picture: every cell the default surface hands out that the faces of
    ``geom`` with part byte ``entry`` read.  ``entry`` may be several entries of the one model, where
    a cast marks each entry's own picture in one build."""
    key: str
    effect: int
    geom: int
    entry: object                          # an int, or a tuple of ints
    root: Path
    #: The row keys this vehicle may state besides the spill statement: each one a gate of the kit's
    #: own asks for by name.  Never a depth or a readership key: the cast is about the licence, and
    #: those would be another licence.  The run states one only after the build refused naming it.
    extra: Tuple[str, ...] = ()
    what: str = ""


VEHICLES: Dict[str, Vehicle] = {v.key: v for v in (
    Vehicle("leviathan", EFFECT, GEOM, ENTRY, ROOT,
            what="the sky dome: one 8bpp picture over four cells (SO-ORDER.md section 13)"),
    Vehicle("odin", 424, 0x2F9BC, 1, CASTS_ROOT / "odin",
            what="Odin Short: entry 1 of a two-entry record, 8bpp through CLUT (0,247), two cells"),
    Vehicle("ramuh-448", 186, 0x2CDB4, 0, CASTS_ROOT / "ramuh-448",
            what="Ramuh: entry 0 binds tpage (448,256) and takes second pair (0,128), so its faces read "
                 "cell (448,384); entry 1 of the same model, pair (0,0), reads (448,256)"),
    Vehicle("tent", 290, 0x11044, (0, 1), CASTS_ROOT / "tent",
            what="Tent: both entries of one model, one 8bpp cell each, read by no draw of any roll -- "
                 "and no gate of the kit's says so"),
    Vehicle("ramuh-640", 186, 0x2E388, 0, CASTS_ROOT / "ramuh-640", extra=(RP.ACK_SCROLL_BLIT,),
            what="Ramuh: entry 0 takes second pair (128,0) and reads column 640, rows 368-479 -- all of "
                 "it a scroll-blit destination; (640,384) is read by no draw"),
    Vehicle("fenrir", 226, 0x97B94, 1, CASTS_ROOT / "fenrir", extra=(RP.ACK_SCROLL_BLIT, RT.ACK_KEY),
            what="Fenrir: two 15bpp cells reached through second pair (0,128), read by no draw; two "
                 "gates of the kit's own hold them (a scroll-blit destination, the render target)"),
    Vehicle("fenrir-earth", 210, 0x83C9C, 0, CASTS_ROOT / "fenrir-earth", extra=(RP.ACK_SCROLL_BLIT, RT.ACK_KEY),
            what="Fenrir (earth): two 15bpp cells read by no draw; the render-target guard holds them"),
    Vehicle("leviathan-id9", 179, 0xAE1C4, 0, CASTS_ROOT / "leviathan-id9", extra=(RT.DRAWN_CONFLICT_KEY,),
            what="a page read at TWO depths (8bpp by these faces, 4bpp by another draw): the "
                 "drawn-conflict gate holds it"),
)}
#: the row keys a cast may carry besides the spill statement, by name
EXTRA_KEYS = frozenset((RT.ACK_KEY, RT.DRAWN_CONFLICT_KEY, RP.ACK_SCROLL_BLIT))


def unit(blob: bytes, ef: int = EFFECT, geom: int = GEOM, entry=ENTRY) -> List[object]:
    """The cells one multi-part reader's picture covers, as the default surface hands them out
    (``entry``: one entry of the model's record, or a tuple of them).

    Every one must be what this cast is about: a `so-uv` page read by that (GEOM, entry), carrying no
    refusal, and REFUSED on `single-part` -- so the only thing licensing it is the `so-part` channel.
    """
    pages, refused = RP.scenery_surface(blob, ef, channels=RP.EDIT_CHANNELS)
    beside = {r.name for r in refused}
    before = {p.name for p in RP.scenery_surface(blob, ef, channels=RP.DISPLACED_CHANNELS)[0]}
    want = {(geom, e) for e in ((entry,) if isinstance(entry, int) else tuple(entry))}
    out = [p for p in pages if p.hazards is not None
           and any(r.key in want for r in p.hazards.readers)]
    assert out, "no page of ef%03d is read by GEOM %#x entry %s" % (ef, geom, entry)
    for p in out:
        assert p.depth_source == "so-uv" and p.name not in beside, (p.name, p.depth_source)
        assert p.name not in before, "%s is a page without `so-part` too: not this cast's" % p.name
        assert PO.row(ef, p.hazards.readers[0].record_at) is not None
    return sorted(out, key=lambda p: p.name)


def drawn(ef: int, page) -> Tuple[int, ...]:
    """The depths the draw census reads this page's own bytes at (empty: no draw of any roll does)."""
    d = RT.drawn_depth(ef, page.cell, page.page_offset)
    return tuple(sorted(d.depths)) if d is not None else ()


def expected(ef: int, marked: Sequence[object]) -> str:
    """The verdict the draw census predicts for a mark on ``marked``, said before anything is rendered."""
    if not marked:
        return "NOTHING"
    return "DIRECT" if any(p.bpp in drawn(ef, p) for p in marked) else "NOTHING"


def _png(art: Path, page) -> Path:
    return art / ("%s.png" % page.name)


def _read(png: Path, page) -> bytes:
    if page.bpp == 15:
        return RP.read_direct_png(png, page.w, page.h)
    return (RP.read_indexed4_png(png, page.w, page.h) if page.bpp == 4
            else RP.read_indexed_png(png, page.w, page.h, 256))


def _write(blob: bytes, page, raw: bytes, png: Path) -> None:
    if page.bpp == 15:
        RP.write_direct_png(raw, page.w, page.h, png)
        return
    words = RP.palette_words(blob, page)
    if page.bpp == 4:
        RP.write_indexed4_png(raw, words, page.w, page.h, png)
    else:
        RP.write_indexed_png(raw, words, page.w, page.h, png)


def zebra15(blob: bytes, page) -> bytes:
    """The 15bpp twin of the zebra: 16-row bands of white and the darkest non-cutout word, each texel
    keeping its own STP bit, every cutout texel (word 0) left a cutout."""
    raw = blob[page.page_offset:page.page_offset + page.page_bytes]
    words = struct.unpack_from("<%dH" % (len(raw) // 2), raw, 0)
    out = []
    for i, w in enumerate(words):
        if w == 0:
            out.append(0)
        elif (i // page.w) // 16 % 2 == 0:
            out.append(0x7FFF | (w & 0x8000))
        else:
            out.append((w & 0x8000) or 0x0001)
    return struct.pack("<%dH" % len(out), *out)


def mark(blob: bytes, page) -> bytes:
    return zebra15(blob, page) if page.bpp == 15 else PRE.zebra(blob, page)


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
        raw = mark(blob, p)
        _write(blob, p, raw, png)
        assert _read(png, p) == raw, "%s does not read back as the mark" % png
        out.append({"name": p.name, "png": str(png), "sha256": hashlib.sha256(png.read_bytes()).hexdigest(),
                    "bpp": p.bpp, "palette": p.palette_name, "page_offset": hex(p.page_offset),
                    "texels_changed": (sum(1 for i in range(0, len(raw), 2) if raw[i:i + 2] != stock[i:i + 2])
                                       if p.bpp == 15 else sum(1 for a, b in zip(raw, stock) if a != b))})
    return out


def spec_of(blob: bytes, ef: int, pages: Sequence[object], art: Path, label: str,
            stated: Sequence[str] = (ACK_SPILL,)) -> dict:
    """One row a cell.  The default surface licenses these pages outright, so no depth or readership
    key is stated.  ``stated`` is the keys a gate of the build asked for by name (`ladder`):
    `acknowledge_spill` says the edit crosses a page boundary, as any such picture must (a one-cell
    picture does not say it), and a vehicle may carry others."""
    keys = {}
    for k in stated:
        assert k == ACK_SPILL or k in EXTRA_KEYS, k
        keys[k] = True
    return {"reskin": {"effect": ef, "label": label, "expect_sha256": hashlib.sha256(blob).hexdigest(),
                       "texel": [dict({"name": p.name, "source": str(_png(art, p)), "expect_bpp": p.bpp,
                                       "expect_page_offset": p.page_offset, "expect_page_bytes": p.page_bytes,
                                       "expect_cell": list(p.cell)}, **keys) for p in pages]}}


#: the only acknowledgement the first cast's rows may carry
ALLOWED_KEYS = frozenset((ACK_SPILL,))


def _lane(pages: Sequence[object]) -> str:
    depths = {15 if p.bpp == 15 else 8 for p in pages}
    assert len(depths) == 1, "a picture of direct and indexed cells: export them apart"
    return "direct15" if depths == {15} else "indexed"


def _window(ef: int, pages: Sequence[object]) -> Tuple[int, int]:
    """The frames roll 0 of the draw census read the cells on -- the whole cast where it read none."""
    stats = json.loads((Path(CD.SCREEN[0]) / ("ef%03d" % ef) / "summary.json").read_text(encoding="utf-8"))
    wins = [stats["read_cells"][k]["frames"] for k in ("x%d_y%d@%d" % (p.cell + (p.bpp,)) for p in pages)
            if k in stats["read_cells"]]
    if wins:
        return min(w[0] for w in wins), max(w[1] for w in wins)
    every = [c["frames"] for c in stats["read_cells"].values()]
    if every:
        return min(w[0] for w in every), max(w[1] for w in every)
    return 0, stats["ended_at"]            # the census read no cell of this container at all: every frame


def ladder(blob: bytes, ef: int, pages: Sequence[object], art: Path,
           extra: Sequence[str]) -> Tuple[List[str], List[dict]]:
    """WHAT THE KIT SAYS, one key at a time.  Build the marked rows with NO key; where the build
    refuses naming the spill statement or one of the vehicle's keys, record the refusal, state that
    key, and build again.  Returns the keys it ended up stating and the refusals in order.  A refusal
    that names none of the remaining keys is the last rung: that cast is not this tool's to make."""
    stated: List[str] = []
    rungs: List[dict] = []
    while True:
        try:
            RP.build(spec_of(blob, ef, pages, art, "so-part-prerun-ladder", stated), str(art / "ladder.toml"),
                     blob=blob)
            return stated, rungs
        except RP.RepaintError as exc:
            msg = str(exc)
            named = [k for k in (ACK_SPILL,) + tuple(extra) if k not in stated and k in msg]
            rungs.append({"stated": list(stated), "refusal": msg, "gate": msg.split(",")[0].split(":")[0],
                          "names": named[:1]})
            if not named:
                return stated, rungs
            stated.append(named[0])


def run(ef: int, out: Path, noop: bool = False, only: Optional[Sequence[str]] = None,
        geom: int = GEOM, entry=ENTRY, extra: Sequence[str] = (), unkeyed: bool = False) -> dict:
    blob = (Path(CORPUS) / ("ef%03d.bytes" % ef)).read_bytes()
    pages = unit(blob, ef, geom, entry)
    if out.exists():
        shutil.rmtree(out)
    art = out / "art"
    man = RP.export_art(blob, ef, art, overlays=False, scaffold=True, lane=_lane(pages))
    assert man["readership"] == RP.DEFAULT_READING and "so-part" in man["channels"], man["readership"]
    marks = [] if noop else stamp(blob, pages, art, only)
    marked = [p for p in pages if p.name in {m["name"] for m in marks}]
    want = expected(ef, marked)
    # the gates first: what the build says with no extra key, and with each key it then names
    stated, rungs = ladder(blob, ef, pages, art, extra) if not noop else ([], [])
    blocked = bool(rungs) and not rungs[-1]["names"]
    if unkeyed or blocked:
        rep = {"effect": ef, "geom": hex(geom), "entry": entry, "marked": marks, "expected": want,
               "vehicle_keys": list(extra), "stated": stated, "refusals": rungs,
               "verdict": "REFUSED" if blocked else "BUILDS-WITH-%d-KEY(S)" % len(stated)}
        (out / "unkeyed.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
        if blocked and not unkeyed:
            raise SystemExit("the build refuses and names no key this vehicle may state:\n%s" % rungs[-1]["refusal"])
        return rep
    allowed = ALLOWED_KEYS | frozenset(stated)
    spec = spec_of(blob, ef, pages, art, "so-part-prerun", stated)
    assert {k for r in spec["reskin"]["texel"] for k in r if k.startswith("acknowledge")} <= allowed
    b = RP.build(spec, str(art / "prerun.toml"), blob=blob)
    check = RP.self_check(b)
    patched = out / ("ef%03d.patched.bytes" % ef)
    patched.write_bytes(b.patched)
    # the frame window is roll 0's: the pre-run renders from a fresh process, which is roll 0
    keys = {p.name: "x%d_y%d@%d" % (p.cell + (p.bpp,)) for p in pages}
    f0, f1 = _window(ef, pages)
    cp = subprocess.run([sys.executable, "-I", RASTER, "diff", "--ef", str(ef), "--b", str(patched),
                         "--frames", "%d-%d" % (f0, f1), "--out", str(out / "diff")],
                        capture_output=True, text=True, cwd=os.path.dirname(RASTER))
    if cp.returncode != 0:
        raise SystemExit(cp.stdout[-2000:] + cp.stderr[-2000:])
    d = json.loads((out / "diff" / "diff.json").read_text(encoding="utf-8"))
    sides = {t: json.loads((out / "diff" / t / "summary.json").read_text(encoding="utf-8")) for t in "ab"}
    # every depth a marked cell's own bytes are drawn at, to the screen and into the render target
    by_depth = {n: {"%s@%s" % (where[0], k.split("@")[1]): {t: sides[t][where[1]][k]["pixels"] for t in "ab"
                                                           if k in sides[t][where[1]]}
                    for where in (("screen", "visible_cells"), ("target", "render_target_cells"))
                    for k in sorted(set(sides["a"][where[1]]) | set(sides["b"][where[1]]))
                    if k.split("@")[0] == keys[n].split("@")[0]} for n in keys}
    scr = {n: {t: sides[t]["visible_cells"].get(k, {}).get("pixels", 0) for t in "ab"} for n, k in keys.items()}
    tgt = {n: {t: sides[t]["render_target_cells"].get(k, {}).get("pixels", 0) for t in "ab"}
           for n, k in keys.items()}
    changed = {f: r["changed_px"] for f, r in d["frames"].items() if r["changed_px"]}
    names = [m["name"] for m in marks]
    read = [p.name for p in marked if p.bpp in drawn(ef, p)]
    drew = bool(read) and all(scr[n]["a"] and scr[n]["b"] for n in read)
    verdict = "NOTHING" if not changed else "DIRECT" if names and drew else "CHANGED-UNEXPLAINED"
    sheet = (PRE._sheet({"stock": PRE._frames_of(out / "diff" / "a"), "zebra": PRE._frames_of(out / "diff" / "b")},
                        ("stock", "zebra"), {int(f): n for f, n in changed.items()}, out / "sheet.png")
             if changed else None)
    rep = {"effect": ef, "geom": hex(geom), "entry": entry, "reading": b.reading,
           "acknowledgements": sorted({k for r in spec["reskin"]["texel"] for k in r if k.startswith("ack")}),
           "refusals_before_it_built": [{"gate": r["gate"], "then_stated": r["names"]} for r in rungs],
           "cells": [{"name": p.name, "bpp": p.bpp, "depth_source": p.depth_source, "palette": p.palette_name,
                      "readers": [r.who for r in p.hazards.readers], "census_reads_at": list(drawn(ef, p))}
                     for p in pages],
           "marked": marks, "expected": want, "build_sha256": b.sha_out,
           "self_check": "%d/%d" % (sum(1 for g in check.gates if g.ok), len(check.gates)),
           "bytes_moved": len(check.changed), "frames": [f0, f1], "frames_drawn": len(d["frames"]),
           "frames_changed": len(changed), "screen_px_changed": sum(changed.values()),
           "cell_direct_to_screen_px": scr, "cell_into_target_px": tgt, "cell_px_by_depth": by_depth,
           "sheet": str(sheet) if sheet else None, "verdict": verdict}
    (out / "prerun.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    return rep


def _tag(noop: bool, only: Optional[Sequence[str]]) -> str:
    return "noop" if noop else ("only-" + "+".join(n.split(".")[-1] for n in only)) if only else "all"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--vehicle", choices=sorted(VEHICLES), default="leviathan",
                    help="which reader's picture (default: the first cast's, ef179 GEOM 0xa0830 entry 1)")
    ap.add_argument("--vehicles", action="store_true", help="list the vehicles and their cells, and stop")
    ap.add_argument("--noop", action="store_true",
                    help="THE FALSIFIER: build the UNEDITED art -- no byte may move and no frame differ")
    ap.add_argument("--only", action="append", metavar="CELL",
                    help="mark this cell alone (repeatable); the model's other cells are named and stock")
    ap.add_argument("--art", metavar="DIR",
                    help="stamp the cast mark into this export-art directory's own PNGs and stop")
    ap.add_argument("--unkeyed", action="store_true",
                    help="record what the build says with no extra key, then with each key it names, and stop")
    a = ap.parse_args(argv)
    if a.vehicles:
        for v in VEHICLES.values():
            blob = (Path(CORPUS) / ("ef%03d.bytes" % v.effect)).read_bytes()
            print("%-14s ef%03d GEOM %#x entry %s%s\n               %s" % (
                v.key, v.effect, v.geom, v.entry,
                "  (may state %s)" % ", ".join("`%s`" % k for k in v.extra) if v.extra else "", v.what))
            for p in unit(blob, v.effect, v.geom, v.entry):
                print("               %-24s %2dbpp  the draw census reads it at %s"
                      % (p.name, p.bpp, list(drawn(v.effect, p)) or "no depth"))
        return 0
    v = VEHICLES[a.vehicle]
    blob = (Path(CORPUS) / ("ef%03d.bytes" % v.effect)).read_bytes()
    if a.art:
        print(json.dumps(stamp(blob, unit(blob, v.effect, v.geom, v.entry), Path(a.art), a.only), indent=1))
        return 0
    tag = _tag(a.noop, a.only) + ("-unkeyed" if a.unkeyed else "")
    rep = run(v.effect, v.root / ("prerun-%s" % tag), noop=a.noop, only=a.only, geom=v.geom, entry=v.entry,
              extra=v.extra, unkeyed=a.unkeyed)
    print(json.dumps(rep, indent=1))
    if a.unkeyed:
        return 0
    return 0 if rep["verdict"] == rep["expected"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

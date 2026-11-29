r"""THE PROMOTION OF THE ORDER, DERIVED TWICE -- the kit's ``so-part`` join against a join built here.

    py so_order_dryrun.py                # every container -> SCRATCH so-order\dryrun.json, and a printout
    py so_order_dryrun.py --only 424     # some containers (no corpus totals)

``so_order.py`` measured the order clause of the ``so`` record's arrays: part byte k draws with entry k
and takes second pair k.  This file first ran as a DRY RUN, before anything in the kit moved: it built
the promoted reading here and asked the kit's own surface what would change (``SO-ORDER.md`` section
10).  The owner then said to promote it at the edit scope only, and the kit now does
(``repaint.part_models``, the ``"so-part"`` channel of ``EDIT_CHANNELS``, behind the measured table
``ff9mapkit.summons.part_order``).

So the same code is now the SECOND DERIVATION the kit's join is held to:

A. THE PAIRS.  The 142 non-zero second pairs of the multi-part records: how many the kit's join models
   (a record the measurement drew, an entry inside the plugin's table) and how many it leaves out.
B. THE MODELS.  One reader per (record, entry k) built HERE -- the model's faces whose part byte is k,
   on entry k's page, moved by second pair k -- and the same readers as the kit's ``part_models`` hands
   them out.  They must be the same readers with the same covers.  Every displaced one must keep the
   kit's intra-page law.
C. THE SURFACES, at four scopes over all 372 containers:

   * census and licensed -- FROZEN.  They must read what ``u1_gates`` pinned before the promotion.
   * the edit scope with ``"so-part"`` declined -- the surface as it was the day before.  It must read
     the old edit pin, which is what makes the promotion a nameable diff and not a number that moved.
   * the edit scope -- the kit's join.  It must equal, cell for cell (page depth, page key, refusal
     classes), the surface this file gets by handing the kit ITS OWN readers through the one name the
     old dry run swapped (``repaint.bound_models``), on a scope that does not name ``"so-part"``.

HOW THE SECOND JOIN STAYS INDEPENDENT.  The readers are built in this file from the corpus bytes and
the run's own reports (which records were drawn), never from ``part_order``'s table.  The name swap is
for the length of one call, in this process, restored in a ``finally`` and asserted restored.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import struct
import sys
from collections import Counter, defaultdict
from typing import Dict, List, Optional, Sequence

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

import so_order as SO                                            # noqa: E402  (sets up sys.path for the kit)
from ff9mapkit.summons import container as EC                    # noqa: E402
from ff9mapkit.summons import part_order as PO                   # noqa: E402
from ff9mapkit.summons import repaint as RP                      # noqa: E402
from ff9mapkit.summons import reskin as RS                       # noqa: E402
from ff9mapkit.summons import texture as KT                      # noqa: E402

OUT = SO.OUT / "dryrun.json"
#: the edit scope as it was before the promotion: every token but the one it added.  The kit names
#: and freezes that scope itself (``repaint.DISPLACED_CHANNELS``); the two must be the same set.
EDIT_BEFORE = tuple(c for c in RP.EDIT_CHANNELS if c != "so-part")
assert EDIT_BEFORE == RP.DISPLACED_CHANNELS, (EDIT_BEFORE, RP.DISPLACED_CHANNELS)
SCOPES = {"census": RP.CENSUS_CHANNELS, "licensed": RP.LICENSED_CHANNELS, "edit_before": EDIT_BEFORE,
          "edit": RP.EDIT_CHANNELS}
#: (pages, refusals) over the 372 containers.  The first three are what ``u1_gates`` pinned BEFORE the
#: promotion and must not have moved; the fourth is what the dry run predicted and the kit now reads.
PINS = {"census": (249, 2487), "licensed": (300, 2499), "edit_before": (289, 2453), "edit": (374, 2375)}
_SHIPPED_BOUND_MODELS = RP.bound_models
#: the plugin's binding table, as measured: part bytes 0..5 reach an entry, part byte 6 reaches none
#: (``SO-ORDER.md`` section 5.4).  Typed here, not read from the kit: this file is the second join.
TABLE_ENTRIES = 6


# =========================================================================== B. the readers, built here
def novel_models(blob: bytes, skip: Sequence[int] = (), v_only: Sequence[int] = ()) -> List[RP.BoundModel]:
    """One reader per (multi-part record, entry k) UNDER THE IDENTITY ORDER -- this file's own join.

    ``skip`` names records (by file offset) to leave out: the ones the plugin run did not draw.
    ``v_only`` names the records whose draw applies no u half.
    """
    attrib = RS.attribution(blob, include_direct=True, witness=RS.WITNESS_NOVEL)
    geoms = {g.base: g for g in EC.scan_geom(blob)}
    out: List[RP.BoundModel] = []
    for b in attrib.bindings:
        if b.slot >= TABLE_ENTRIES or b.record_at in skip:       # an entry no part byte reaches / left out
            continue
        g = geoms[b.geom]
        a, v = b.second_pairs[b.slot]
        m = RP.BoundModel(geom=b.geom, slot=b.chunk_slot, tpage=b.tpage, bpp=b.bpp, clut_word=b.clut_word,
                          clut_cell=(None if b.direct else b.cell), clut_entries=b.entries, page=b.page,
                          mover=((0, v) if b.record_at in v_only else (a, v)), record_at=b.record_at,
                          entry=b.slot)
        per = KT.TEXELS_PER_HW[b.bpp]
        disp = m.mover if m.displaced else (0, 0)
        umin = vmin = 1 << 30
        umax = vmax = -1
        for mesh in g.meshes:
            pool = g.base + mesh.p_uv
            for prim in EC.iter_primitives(blob, g, mesh):
                uvs = prim.get("uv")
                if not uvs or prim.get("part") != b.slot:        # THE ORDER CLAUSE: part k <-> entry k
                    continue
                m.faces += 1
                pts = []
                for ui in uvs:
                    word = struct.unpack_from("<H", blob, pool + 2 * ui)[0]
                    u, vv = word & 0xFF, (word >> 8) & 0xFF
                    umin, umax = min(umin, u), max(umax, u)
                    vmin, vmax = min(vmin, vv), max(vmax, vv)
                    pts.append((u, vv))
                for t in RP._face_polys(pts):
                    RP._cover_tri(m, t, per)
                    if disp != (0, 0):
                        RP._cover_tri(m, t, per, disp)
                for (u, vv) in pts:
                    RP._cover_mark(m, u, vv, per)
                    if disp != (0, 0):
                        RP._cover_mark(m, u, vv, per, disp)
        if m.faces:
            m.u, m.v = (umin, umax), (vmin, vmax)
        if disp == (0, 0):
            m.effective_cover = m.cover
        out.append(m)
    return out


@contextlib.contextmanager
def own_readers(skip: Sequence[int] = (), v_only: Sequence[int] = ()):
    """Hand the kit this file's readers through ``repaint.bound_models``, for the length of a call."""
    assert RP.bound_models is _SHIPPED_BOUND_MODELS, "a swap is already in force"
    # the readers the kit has always read, in their own order, then this file's: the same order the
    # kit's join hands out (`BoundModel.rank`), so "the first reader" means the same thing in both
    RP.bound_models = lambda blob: _SHIPPED_BOUND_MODELS(blob) + sorted(
        novel_models(blob, skip, v_only), key=lambda m: m.key)
    try:
        yield
    finally:
        RP.bound_models = _SHIPPED_BOUND_MODELS
    assert RP.bound_models is _SHIPPED_BOUND_MODELS


def intra_page(m: RP.BoundModel) -> Optional[str]:
    """``None`` when the kit's intra-page law holds for this displaced reader, else why not."""
    try:
        RP.assert_intra_page(m)
    except RP.RepaintError as e:
        return str(e).split(".")[0][:200]
    return None


def _same_reader(a: RP.BoundModel, b: RP.BoundModel) -> bool:
    return (a.key, a.page, a.bpp, a.clut_word, a.mover, a.faces, a.u, a.v, a.record_at) == \
           (b.key, b.page, b.bpp, b.clut_word, b.mover, b.faces, b.u, b.v, b.record_at) and \
        a.cover == b.cover and a.effective_cover == b.effective_cover


# =========================================================================== C. the surfaces
def surface(blob: bytes, ef: int, channels: Sequence[str]):
    """One container at one scope: ``({cell name: verdict}, pages, refusals, error)``.

    A verdict is the page's depth, key and source (or ``None`` for no page) and the sorted refusal
    classes; the two counts are the surface's own lists, counted as the gates count them.  A cell can
    be a page AND carry a refusal that sits alongside, so the verdict keeps both.
    """
    try:
        pages, refused = RP.scenery_surface(blob, ef, channels=channels)
    except RP.RepaintError as e:
        return {}, 0, 0, str(e)[:300]
    page = {p.name: (p.bpp, p.tpage, p.clut, p.palette_name, p.clut_offset, p.depth_source, p.readership,
                     tuple((r.key, r.bpp, r.clut_cell, r.halfwords_here) for r in p.hazards.readers))
            for p in pages}
    klass: Dict[str, list] = defaultdict(list)
    for r in refused:
        klass[r.name].append(r.klass)
    out = {name: (page.get(name), tuple(sorted(klass.get(name, ())))) for name in set(page) | set(klass)}
    return out, len(pages), len(refused), None


def _short(v: Optional[tuple]) -> str:
    if v is None:
        return "absent"
    page, classes = v
    ref = "refused(%s)" % "+".join(classes) if classes else ""
    if page is None:
        return ref
    return "page@%dbpp" % page[0] + (" with " + ref if ref else "")


def run(only: Optional[Sequence[int]] = None) -> dict:
    paths = SO.corpus()
    drawn: Dict[int, set] = defaultdict(set)
    undrawn: Dict[int, set] = defaultdict(set)
    v_only: Dict[int, set] = defaultdict(set)
    for rep in SO.load_reports():
        for r in rep["records"]:
            at = int(r["record"], 16)
            (undrawn if r["class"] == "not drawn" else drawn)[rep["effect"]].add(at)
            if "u half not applied" in r["class"]:
                v_only[rep["effect"]].add(at)

    # ---- A + B: the pairs and the readers, over the containers that hold a multi-part record
    slots, per_ef = [], {}
    readers = Counter()
    for ef, path in paths.items():
        if only and ef not in only:
            continue
        blob = path.read_bytes()
        recs = SO.records(blob, ef)
        if not recs:
            continue
        per_ef[ef] = blob
        mine = {m.key + (m.record_at,): m for m in novel_models(blob, undrawn[ef], v_only[ef])}
        kit = {m.key + (m.record_at,): m for m in RP.part_models(blob, ef)}
        readers["built here"] += len(mine)
        readers["kit"] += len(kit)
        readers["same reader, same covers"] += sum(1 for k in mine if k in kit and _same_reader(mine[k], kit[k]))
        readers["kit readers with no container named"] += len(RP.part_models(blob, None))
        attrib = RS.attribution(blob, include_direct=True)
        readers["bindings `Binding.mover` answers on"] += sum(1 for b in attrib.bindings
                                                             if b.novel and b.mover is not None)
        for r in recs:
            for k in range(r.P):
                pair = r.second[k]
                m = kit.get((r.geom, k, r.at))
                row = {"ef": ef, "record": "%#x" % r.at, "entry": k, "P": r.P, "pair": list(pair),
                       "drawn": r.at in drawn[ef], "nonzero": bool(pair[0] or pair[1]),
                       "modelled": m is not None, "faces": m.faces if m else 0}
                if m is not None and m.displaced:
                    row["intra_page"] = intra_page(m)
                    row["moves_cells"] = sorted(m.cover) != sorted(m.effective_cover)
                slots.append(row)

    nz = [s for s in slots if s["nonzero"]]
    A = {
        "records": len({(s["ef"], s["record"]) for s in slots}), "slots": len(slots),
        "nonzero_pairs": len(nz),
        "nonzero_pairs_modelled": sum(1 for s in nz if s["modelled"]),
        "nonzero_pairs_left": sum(1 for s in nz if not s["modelled"]),
        "nonzero_pairs_left_in_undrawn_records": sum(1 for s in nz if not s["modelled"] and not s["drawn"]),
        "slots_modelled": sum(1 for s in slots if s["modelled"]),
        "slots_past_the_plugin_table": sum(1 for s in slots if s["entry"] >= TABLE_ENTRIES),
        "kit_unmodelled": [sum(x) for x in zip(*(PO.unmodelled(b, ef) for ef, b in per_ef.items()))],
    }
    B = dict(readers)
    B.update({
        "displaced_readers": sum(1 for s in nz if s["modelled"]),
        "breaking_the_intra_page_law": sum(1 for s in nz if s.get("intra_page")),
        "displaced_readers_that_change_cells": sum(1 for s in nz if s.get("moves_cells")),
    })

    # ---- C: the surfaces
    C: Dict[str, dict] = {}
    for scope, channels in SCOPES.items():
        tot_p = tot_r = 0
        if not only:
            for ef, path in paths.items():
                if ef in per_ef:
                    continue
                _v, p, r, err = surface(path.read_bytes(), ef, channels)
                assert err is None, (ef, err)
                tot_p, tot_r = tot_p + p, tot_r + r
        for ef, blob in per_ef.items():
            _v, p, r, err = surface(blob, ef, channels)
            assert err is None, (ef, err)
            tot_p, tot_r = tot_p + p, tot_r + r
        C[scope] = {"pages": tot_p, "refusals": tot_r, "pin": list(PINS[scope]),
                    "is_the_pin": (not only) and (tot_p, tot_r) == PINS[scope]}

    # ---- the two joins at the edit scope, cell for cell, and what the promotion moved
    differ, moves, cells = [], Counter(), []
    key_moved, readers_moved = [], []
    for ef, blob in per_ef.items():
        before, _p0, _r0, _e0 = surface(blob, ef, EDIT_BEFORE)
        kit, _p1, _r1, _e1 = surface(blob, ef, RP.EDIT_CHANNELS)
        with own_readers(undrawn[ef], v_only[ef]):
            mine, _p2, _r2, err = surface(blob, ef, EDIT_BEFORE)
        assert err is None, (ef, err)
        for name in sorted(set(kit) | set(mine)):
            if kit.get(name) != mine.get(name):
                differ.append("ef%03d %s" % (ef, name))
        for name in sorted(set(before) | set(kit)):
            a, b = before.get(name), kit.get(name)
            if a == b:
                continue
            if _short(a) != _short(b):
                moves["%s -> %s" % (_short(a), _short(b))] += 1
                cells.append({"ef": ef, "cell": name, "from": _short(a), "to": _short(b)})
            if a and b and a[0] and b[0] and a[0][:6] != b[0][:6]:
                key_moved.append("ef%03d %s" % (ef, name))       # a page that WAS a page changed its key
            elif a and b and a[0] and b[0] and a[0][7] != b[0][7]:
                readers_moved.append("ef%03d %s" % (ef, name))   # ... or kept its key and gained a reader
    rep = {"A_pairs": A, "B_readers": B, "C_surfaces": C,
           "two_joins": {"containers": len(per_ef), "cells_that_differ": differ},
           "moved": {"cells": len(cells), "containers": len({c["ef"] for c in cells}),
                     "moves": dict(moves.most_common()), "list": cells,
                     "pages_whose_depth_or_key_changed": key_moved,
                     "pages_that_kept_their_key_and_changed_readers": readers_moved},
           "kit_bound_models_restored": RP.bound_models is _SHIPPED_BOUND_MODELS}
    if not only:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(rep, indent=1), encoding="utf-8")
    return rep


def _print(rep: dict) -> None:
    A, B = rep["A_pairs"], rep["B_readers"]
    print("A. THE PAIRS: %d multi-part records, %d slots, %d non-zero second pairs.  The kit's `so-part` join "
          "models %d of them and leaves %d (%d in records no cast draws); %d slot(s) lie past the plugin's "
          "table.  `part_order.unmodelled`, summed: %s."
          % (A["records"], A["slots"], A["nonzero_pairs"], A["nonzero_pairs_modelled"], A["nonzero_pairs_left"],
             A["nonzero_pairs_left_in_undrawn_records"], A["slots_past_the_plugin_table"], A["kit_unmodelled"]))
    print("B. THE READERS: %d built here, %d from the kit's `part_models`, %d the same reader with the same "
          "covers; %d with no container named (must be 0); `Binding.mover` answers on %d multi-part "
          "binding(s) (must be 0).  %d displaced, %d break the intra-page law, %d sample other cells than "
          "they bind."
          % (B["built here"], B["kit"], B["same reader, same covers"], B["kit readers with no container named"],
             B["bindings `Binding.mover` answers on"], B["displaced_readers"], B["breaking_the_intra_page_law"],
             B["displaced_readers_that_change_cells"]))
    print("C. THE SURFACES (pages / refusals):")
    for scope, c in rep["C_surfaces"].items():
        print("   %-12s %d / %s   %s" % (scope, c["pages"], "{:,}".format(c["refusals"]),
                                         "the pin" if c["is_the_pin"] else "NOT the pin %s" % c["pin"]))
    tj, mv = rep["two_joins"], rep["moved"]
    print("   THE TWO JOINS at the edit scope, %d containers: %d cell(s) differ%s"
          % (tj["containers"], len(tj["cells_that_differ"]),
             (" -- " + ", ".join(tj["cells_that_differ"][:8])) if tj["cells_that_differ"] else ""))
    print("   WHAT THE PROMOTION MOVED: %d cells in %d containers; of the cells that were already pages, %d "
          "changed depth or key (%s) and %d kept both and changed their reader list"
          % (mv["cells"], mv["containers"], len(mv["pages_whose_depth_or_key_changed"]),
             ", ".join(mv["pages_whose_depth_or_key_changed"]) or "none",
             len(mv["pages_that_kept_their_key_and_changed_readers"])))
    for k, n in mv["moves"].items():
        print("       %3d  %s" % (n, k))
    print("   kit's bound_models restored: %s" % rep["kit_bound_models_restored"])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--only", default="")
    a = ap.parse_args(argv)
    only = [int(x) for x in a.only.split(",") if x.strip()]
    rep = run(only or None)
    _print(rep)
    return 0


if __name__ == "__main__":
    sys.exit(main())

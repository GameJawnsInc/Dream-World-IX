r"""WHAT PROMOTING THE ORDER WOULD MOVE IN THE KIT -- a dry run.  NOTHING HERE CHANGES THE KIT.

    py so_order_dryrun.py                # the whole dry run -> SCRATCH so-order\dryrun.json, and a printout
    py so_order_dryrun.py --only 424     # some containers (no corpus totals)

``so_order.py`` measured the order clause of the ``so`` record's arrays: part byte k draws with entry k,
and takes second pair k.  The kit ships that clause as unmeasured, and three things in it hang on that:

1. ``reskin.Binding.mover`` answers ``None`` on a ``P >= 2`` record, so the second pair of a multi-part
   record's slot is never applied;
2. ``repaint.bound_models`` is the single-part records only, because routing each FACE of a multi-part
   model to its entry is the order clause itself -- so no multi-part model is a reader of any cell;
3. every count the three scenery surfaces publish (census / licensed / edit) is taken on that population.

This asks what each would read if the order were promoted, WITHOUT promoting it:

A. THE MOVER.  Which records and slots ``Binding.mover`` would answer on, and how many of those pairs
   are non-zero (the 142 the kit says nothing models).
B. THE MODELS.  One reader per (record, entry k): the model's faces whose part byte is k, on entry k's
   page, displaced by second pair k -- built beside the kit with the kit's own rasteriser.  Which of the
   142 displaced slots then have a cover, and which satisfy the kit's own intra-page law
   (``repaint.assert_intra_page``), which the kit would refuse a container outright for breaking.
C. THE SURFACES.  ``repaint.scenery_surface`` at each of the three channel scopes, shipped and with the
   promoted models joined to the reader population.  THE SCENARIO IS ONE OF SEVERAL an owner could pick
   (the promoted models joined everywhere and nothing else changed -- channel A's refusals and
   disclosures as shipped).  It is the widest; a promotion at the edit scope alone is its edit row.
   Run twice: with every multi-part record joined, and with only the ones the plugin run measured (the
   records it never draws left out).  No reader is joined for an entry past the plugin's six-entry
   table in either.  CALIBRATION: the shipped side must reproduce the totals ``u1_gates`` pins, or this
   harness is not measuring the kit.

HOW IT STAYS A DRY RUN.  The promoted reading lives in this file.  The kit's surface is asked through
its own function with ONE name swapped for the length of the call (``repaint.bound_models``), in this
process only, restored in a ``finally`` and asserted restored.  ``Binding.mover`` is never patched.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import struct
import sys
from collections import Counter, defaultdict
from typing import Dict, List, Optional, Sequence, Tuple

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

import so_order as SO                                            # noqa: E402  (sets up sys.path for the kit)
from ff9mapkit.summons import container as EC                    # noqa: E402
from ff9mapkit.summons import depth_attribution as DA            # noqa: E402
from ff9mapkit.summons import repaint as RP                      # noqa: E402
from ff9mapkit.summons import reskin as RS                       # noqa: E402
from ff9mapkit.summons import texture as KT                      # noqa: E402

OUT = SO.OUT / "dryrun.json"
SCOPES = {"census": RP.CENSUS_CHANNELS, "licensed": RP.LICENSED_CHANNELS, "edit": RP.EDIT_CHANNELS}
#: what ``u1_gates`` pins for the shipped surfaces over the 372 containers: (pages, refusals)
SHIPPED_PINS = {"census": (249, 2487), "licensed": (300, 2499), "edit": (289, 2453)}
_SHIPPED_BOUND_MODELS = RP.bound_models
#: the plugin's binding table, as measured: part bytes 0..5 reach an entry, part byte 6 reaches none
#: (``SO-ORDER.md`` section 5; one record in the corpus has a seventh entry).  The dry run joins no
#: reader for an entry the plugin never draws with.
TABLE_ENTRIES = 6


# =========================================================================== B. the promoted models
def novel_models(blob: bytes, skip: Sequence[int] = ()) -> List[RP.BoundModel]:
    """One reader per (multi-part record, entry k) UNDER THE IDENTITY ORDER -- the dry run's reading.

    Built the way ``repaint.bound_models`` builds a single-part reader, with two differences, both of them
    the order clause: only the faces whose part byte is ``k`` are rasterised, and the mover is the
    record's second pair ``k``.  ``skip`` names records (by file offset) to leave out: the ones the
    plugin run did not draw, for the narrower of the two scenarios.
    """
    attrib = RS.attribution(blob, include_direct=True, witness=RS.WITNESS_NOVEL)
    geoms = {g.base: g for g in EC.scan_geom(blob)}
    out: List[RP.BoundModel] = []
    for b in attrib.bindings:
        if b.slot >= TABLE_ENTRIES or b.record_at in skip:       # an entry no part byte reaches / left out
            continue
        g = geoms[b.geom]
        m = RP.BoundModel(geom=b.geom, slot=b.chunk_slot, tpage=b.tpage, bpp=b.bpp, clut_word=b.clut_word,
                          clut_cell=(None if b.direct else b.cell), clut_entries=b.entries, page=b.page,
                          mover=b.second_pairs[b.slot], record_at=b.record_at)
        m.entry = b.slot                                         # identification, for this file's tables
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
                    u, v = word & 0xFF, (word >> 8) & 0xFF
                    umin, umax = min(umin, u), max(umax, u)
                    vmin, vmax = min(vmin, v), max(vmax, v)
                    pts.append((u, v))
                for t in RP._face_polys(pts):
                    RP._cover_tri(m, t, per)
                    if disp != (0, 0):
                        RP._cover_tri(m, t, per, disp)
                for (u, v) in pts:
                    RP._cover_mark(m, u, v, per)
                    if disp != (0, 0):
                        RP._cover_mark(m, u, v, per, disp)
        if m.faces:
            m.u, m.v = (umin, umax), (vmin, vmax)
        if disp == (0, 0):
            m.effective_cover = m.cover
        out.append(m)
    return out


def promoted_bound_models(blob: bytes, skip: Sequence[int] = ()) -> List[RP.BoundModel]:
    """The shipped readers, untouched, plus the multi-part ones under the identity order."""
    return sorted(_SHIPPED_BOUND_MODELS(blob) + novel_models(blob, skip), key=lambda m: (m.geom, m.record_at))


@contextlib.contextmanager
def promoted(skip: Sequence[int] = ()):
    """Swap the ONE name for the length of a call, in this process, and put it back."""
    assert RP.bound_models is _SHIPPED_BOUND_MODELS, "a promotion is already in force"
    RP.bound_models = lambda blob: promoted_bound_models(blob, skip)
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


# =========================================================================== C. the surfaces
def surface(blob: bytes, ef: int, channels: Sequence[str]):
    """One container at one scope: ``({cell name: (page depth or None, refusal classes)}, pages,
    refusals, error)``.  The two counts are the surface's own lists, counted as the gates count them; a
    cell can be a page AND carry a refusal that sits alongside, so the verdict keeps both."""
    try:
        pages, refused = RP.scenery_surface(blob, ef, channels=channels)
    except RP.RepaintError as e:
        return {}, 0, 0, str(e)[:300]
    depth = {p.name: p.bpp for p in pages}
    klass: Dict[str, list] = defaultdict(list)
    for r in refused:
        klass[r.name].append(r.klass)
    out = {name: (depth.get(name), tuple(sorted(klass.get(name, ())))) for name in set(depth) | set(klass)}
    return out, len(pages), len(refused), None


def counts(blob: bytes, ef: int, channels: Sequence[str]) -> Tuple[int, int, Optional[str]]:
    try:
        pages, refused = RP.scenery_surface(blob, ef, channels=channels)
    except RP.RepaintError as e:
        return 0, 0, str(e)[:300]
    return len(pages), len(refused), None


def run(only: Optional[Sequence[int]] = None) -> dict:
    paths = SO.corpus()
    measured: Dict[Tuple[int, str], str] = {}
    for rep in SO.load_reports():
        for r in rep["records"]:
            measured[(rep["effect"], r["record"])] = r["class"]

    undrawn: Dict[int, set] = defaultdict(set)
    for (ef, rec), cls in measured.items():
        if cls == "not drawn":
            undrawn[ef].add(int(rec, 16))

    # ---- A + B: the mover and the models, over the containers that hold a multi-part record
    slots, per_ef = [], {}
    for ef, path in paths.items():
        if only and ef not in only:
            continue
        blob = path.read_bytes()
        recs = SO.records(blob, ef)
        if not recs:
            continue
        shipped = RS.attribution(blob, include_direct=True)
        assert all(b.mover is None for b in shipped.bindings if b.novel), "the kit already answers: not a dry run"
        models = {(m.record_at, m.entry): m for m in novel_models(blob)}
        for r in recs:
            cls = measured.get((ef, "%#x" % r.at), "not run")
            for k in range(r.P):
                pair = r.second[k]
                m = models.get((r.at, k))
                bound = any(b.record_at == r.at and b.slot == k for b in shipped.bindings)
                row = {"ef": ef, "record": "%#x" % r.at, "entry": k, "P": r.P, "pair": list(pair),
                       "measured": cls, "nonzero": bool(pair[0] or pair[1]),
                       "faces": m.faces if m else 0, "has_binding": bound,
                       "bpp": m.bpp if m else None}
                if m is not None and m.displaced:
                    row["intra_page"] = intra_page(m)
                    row["bound_cells"] = sorted("x%d_y%d" % c for c in m.cover)
                    row["effective_cells"] = sorted("x%d_y%d" % c for c in m.effective_cover)
                slots.append(row)
        per_ef[ef] = blob

    nz = [s for s in slots if s["nonzero"]]
    modelled = [s for s in nz if s["has_binding"] and s["faces"] and s.get("intra_page") is None]
    ok = lambda s: s["measured"].startswith("identity")          # noqa: E731  (every class the run measured)
    A = {
        "records": len({(s["ef"], s["record"]) for s in slots}), "slots": len(slots),
        "nonzero_pairs": len(nz),
        "records_measured_identity": len({(s["ef"], s["record"]) for s in slots if ok(s)}),
        "records_not_drawn": len({(s["ef"], s["record"]) for s in slots if s["measured"] == "not drawn"}),
        "records_measured_otherwise": sorted({"ef%03d %s: %s" % (s["ef"], s["record"], s["measured"]) for s in slots
                                              if not ok(s) and s["measured"] != "not drawn"}),
        "nonzero_pairs_in_measured_records": sum(1 for s in nz if ok(s)),
        "nonzero_pairs_in_undrawn_records": sum(1 for s in nz if s["measured"] == "not drawn"),
        "slots_past_the_plugin_table": sum(1 for s in slots if s["entry"] >= TABLE_ENTRIES),
    }
    B = {
        "nonzero_slots": len(nz),
        "with_no_binding": sum(1 for s in nz if not s["has_binding"]),
        "with_no_face": sum(1 for s in nz if s["has_binding"] and not s["faces"]),
        "breaking_the_intra_page_law": sum(1 for s in nz if s.get("intra_page")),
        "modelled": len(modelled),
        "modelled_in_measured_records": sum(1 for s in modelled if ok(s)),
        "modelled_that_change_cells": sum(1 for s in modelled if s["bound_cells"] != s["effective_cells"]),
        "containers_breaking_the_law": sorted({s["ef"] for s in nz if s.get("intra_page")}),
    }

    # ---- C: the surfaces
    C: Dict[str, dict] = {}
    refusing: Dict[str, list] = defaultdict(list)
    for scope, channels in SCOPES.items():
        ship_p = ship_r = 0
        if not only:                                             # the calibration: every container, shipped
            for ef, path in paths.items():
                if ef in per_ef:
                    continue
                p, r, err = counts(path.read_bytes(), ef, channels)
                assert err is None, (ef, err)
                ship_p, ship_r = ship_p + p, ship_r + r
        d_pages = d_ref = m_pages = m_ref = m_cells = 0
        moves: Counter = Counter()
        cells = []
        for ef, blob in per_ef.items():
            before, bp, br, err0 = surface(blob, ef, channels)
            assert err0 is None, (ef, err0)
            with promoted():
                after, ap, ar, err1 = surface(blob, ef, channels)
            ship_p, ship_r = ship_p + bp, ship_r + br
            if err1 is not None:
                refusing[scope].append({"ef": ef, "why": err1})
                continue
            d_pages, d_ref = d_pages + ap - bp, d_ref + ar - br
            # the narrower scenario: only the records the plugin run measured (the undrawn ones left out)
            if undrawn.get(ef):
                with promoted(undrawn[ef]):
                    narrow, np_, nr, err2 = surface(blob, ef, channels)
                assert err2 is None, (ef, err2)
            else:
                narrow, np_, nr = after, ap, ar
            m_pages, m_ref = m_pages + np_ - bp, m_ref + nr - br
            m_cells += sum(1 for name in set(before) | set(narrow) if before.get(name) != narrow.get(name))
            for name in sorted(set(before) | set(after)):
                a, b = before.get(name), after.get(name)
                if a == b:
                    continue
                key = "%s -> %s" % (_short(a), _short(b))
                moves[key] += 1
                cells.append({"ef": ef, "cell": name, "from": _short(a), "to": _short(b)})
        C[scope] = {"shipped_pages": ship_p, "shipped_refusals": ship_r,
                    "calibrated": (not only) and (ship_p, ship_r) == SHIPPED_PINS[scope],
                    "pin": list(SHIPPED_PINS[scope]),
                    "promoted_pages": ship_p + d_pages, "promoted_refusals": ship_r + d_ref,
                    "measured_only_pages": ship_p + m_pages, "measured_only_refusals": ship_r + m_ref,
                    "measured_only_cells_that_change": m_cells,
                    "containers_with_a_cell_that_changes": len({c["ef"] for c in cells}),
                    "cells_that_change": len(cells), "moves": dict(moves.most_common()),
                    "containers_that_would_refuse_outright": refusing[scope], "cells": cells}
    rep = {"A_mover": A, "B_models": B, "C_surfaces": C, "slots": slots,
           "order_unmeasured_still_shipped": "THE ORDER IS NOT" in DA.ORDER_UNMEASURED,
           "kit_bound_models_restored": RP.bound_models is _SHIPPED_BOUND_MODELS}
    if not only:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(rep, indent=1), encoding="utf-8")
    return rep


def _short(v: Optional[tuple]) -> str:
    if v is None:
        return "absent"
    depth, classes = v
    ref = "refused(%s)" % "+".join(classes) if classes else ""
    if depth is None:
        return ref
    return "page@%dbpp" % depth + (" with " + ref if ref else "")


def _print(rep: dict) -> None:
    A, B = rep["A_mover"], rep["B_models"]
    print("A. THE MOVER: `Binding.mover` would answer on %d records / %d slots (it answers on none of them today; "
          "%d more slot(s) lie past the plugin's table);"
          % (A["records"], A["slots"] - A["slots_past_the_plugin_table"], A["slots_past_the_plugin_table"]))
    print("   %d of those pairs are non-zero.  The plugin run measured identity on %d of the records "
          "(%d of the non-zero pairs); %d records were not drawn (%d pairs)."
          % (A["nonzero_pairs"], A["records_measured_identity"], A["nonzero_pairs_in_measured_records"],
             A["records_not_drawn"], A["nonzero_pairs_in_undrawn_records"]))
    print("B. THE MODELS: of the %d displaced slots, %d have a cover the kit could model (%d of them in a measured "
          "record); %d have no binding the kit reads, %d no face, %d break the intra-page law%s."
          % (B["nonzero_slots"], B["modelled"], B["modelled_in_measured_records"], B["with_no_binding"],
             B["with_no_face"], B["breaking_the_intra_page_law"],
             (" (containers %s)" % ", ".join("ef%03d" % e for e in B["containers_breaking_the_law"]))
             if B["containers_breaking_the_law"] else ""))
    print("   %d of the modelled slots sample other cells than they bind." % B["modelled_that_change_cells"])
    print("C. THE SURFACES (pages / refusals), shipped -> with the multi-part models joined:")
    for scope, c in rep["C_surfaces"].items():
        print("   %-8s %d / %s -> %d / %s   (%s; %d cells change in %d containers)"
              % (scope, c["shipped_pages"], "{:,}".format(c["shipped_refusals"]), c["promoted_pages"],
                 "{:,}".format(c["promoted_refusals"]),
                 "shipped side reproduces the pin" if c["calibrated"] else "shipped side NOT calibrated: pin %s" % c["pin"],
                 c["cells_that_change"], c["containers_with_a_cell_that_changes"]))
        print("            ... with only the measured records joined: %d / %s (%d cells change)"
              % (c["measured_only_pages"], "{:,}".format(c["measured_only_refusals"]),
                 c["measured_only_cells_that_change"]))
        for k, n in c["moves"].items():
            print("       %3d  %s" % (n, k))
        for r in c["containers_that_would_refuse_outright"]:
            print("       ef%03d WOULD REFUSE OUTRIGHT: %s" % (r["ef"], r["why"][:160]))
    print("   ORDER_UNMEASURED still shipped: %s; kit's bound_models restored: %s"
          % (rep["order_unmeasured_still_shipped"], rep["kit_bound_models_restored"]))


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

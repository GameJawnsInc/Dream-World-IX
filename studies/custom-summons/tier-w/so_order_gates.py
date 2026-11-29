r"""THE ORDER CLAUSE, MEASURED -- `py so_order_gates.py` prints O0..O9 with PASS/FAIL.

The ``so`` record's two arrays are "selected by the primitive's part byte".  The kit ships the arity of
that and calls the order unmeasured (``depth_attribution.ORDER_UNMEASURED``).  ``so_order.py`` measured it
by intervention through the user's own plugin, ``so_order_logs.py`` held it to the archived in-game logs,
and ``so_order_dryrun.py`` asked what a promotion would move.  This runner re-derives every figure the
record ``SO-ORDER.md`` quotes, from the run's own tables, with its own arithmetic:

O0  THE INSTRUMENT.  The staged plugin is the pinned build, the host sends the request an SFXRework cast
    carries, and every run in the measurement was made with both.
O1  THE POPULATION.  The multi-part records, re-read from the corpus through the kit's own reader: how
    many, in how many containers, by arity and by resource, how many name more than one tpage, how many
    second pairs are non-zero -- and the measurement covered exactly these.
O2  THE CONTROLS.  On every container: no stock primitive carries a sentinel; with the sentinels mapped
    back the whole primitive stream is stock's; with UV, CLUT and tpage masked every forced stream is
    stock's; no run faulted or changed length.
O3  THE FIRST ARRAY.  Re-derived from the forced runs' primitive tables: with every part byte of a model
    set to j, which entry's label do its primitives carry.  Per slot: identity, unreached, or other.
O4  THE SECOND ARRAY.  Re-derived from the marked and zeroed forced runs, primitive by primitive: which
    pair's mark moved the UV bytes.
O5  THE STOCK BYTES.  With the part bytes as shipped, every labelled primitive is tied to a face of its
    model: identity must explain all of them, and on a record where the tie can decide, no other reading
    may explain as many.
O6  THE FALSIFIER.  The SAME checks as O3 and O5, run on a wrong world and on a wrong reading, must FAIL:
    the mirrored-label runs fail O3's identity on every record, and the reversed reading fails O5.  A
    check that passed both would have measured nothing.
O7  THE GAME.  The archived in-game probe logs: every row drawn with an isolated entry's pair fits the
    faces identity predicts and no other reading fits as many; and frame by frame the game's bound is
    the headless run's.
O8  THE KIT IS UNMOVED.  ``ORDER_UNMEASURED`` ships as it was, ``Binding.mover`` answers ``None`` on
    every multi-part binding, and ``bound_models`` holds no multi-part model.  This rung measured; it
    licensed nothing.
O9  THE DRY RUN.  ``so_order_dryrun.py``'s report: its shipped side reproduces the surfaces'
    pinned totals (so it measured the kit), and the promoted side is the figures the record quotes.

``py so_order_gates.py --wrong-world`` is the board shown failing: O3 is handed the mirrored-label runs
as if they were the measurement and O5 the labels read backwards, and the board must exit 1 with both
red.  It is how to check, after any edit to this file, that the two gates the answer rests on can fail.

Reads `C:\gd\SCRATCH\summon-format` ONLY (the corpus, the archived logs, the measurement's own output).
Runs no plugin, no install read, no deploy.  Exit 0 = pass, 1 = FAIL, 2 = an input is MISSING
(run ``so_order.py run``, then ``so_order_dryrun.py``).
"""
from __future__ import annotations

import json
import os
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, List, Tuple

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

import so_order as SO                                            # noqa: E402  (sets up sys.path for the kit)
import so_order_logs as SL                                       # noqa: E402
from ff9mapkit.summons import depth_attribution as DA            # noqa: E402
from ff9mapkit.summons import repaint as RP                      # noqa: E402
from ff9mapkit.summons import reskin as RS                       # noqa: E402

_REPO = os.path.normpath(os.path.join(_HERE, "..", "..", ".."))
assert os.path.normcase(os.path.abspath(RS.__file__)).startswith(
    os.path.normcase(os.path.join(_REPO, "ff9mapkit"))), RS.__file__
HEADLESS = os.path.join(_REPO, "studies", "custom-summons", "headless")

#: every figure ``SO-ORDER.md`` quotes.  A pin that moves is a finding for the record, never tuned.
PIN = {
    # O1 -- the population
    "records": 126, "containers": 28, "slots": 309,
    "P_hist": {2: 98, 3: 12, 4: 6, 5: 8, 6: 1, 7: 1},
    "by_resource": {2: 61, 3: 12, 6: 53},
    "more_than_one_tpage": 82, "nonzero_second": 142,
    # O2 -- the plugin runs behind the measurement: per container, stock + sentinels + 3 per forced j
    "runs": 287,
    # O3 -- the first array
    "drawn": 117,
    "first_slots": {"identity": 286, "not drawn": 22, "unreached": 1},
    "unreached": ["ef130 0x29cf8 entry 6"],
    "forced_prims": 1804932,
    # O4 -- the second array
    "second_slots": {"identity": 280, "identity, v only": 6},
    "second_corners": 5816772, "second_on_j": 5667876, "second_v_only": 148896,
    "v_only_records": ["ef094 0x1ba58", "ef154 0x1b704", "ef237 0x1b008"],
    # O5 -- the shipped part bytes
    "tie_records": 117, "tie_prims": 654534, "tie_reversed": 48534, "tie_best_other": 181371,
    "tie_strict": 117, "tie_tied": [],
    # O6 -- the falsifier
    "wrong_world_fixed_points": 17, "wrong_world_fails": 269,
    "backwards_full": 0, "backwards_prims": 48534,
    # O7 -- the game
    "log_containers": [179, 226, 424], "log_records": 4, "log_casts": 6, "log_rows": 999,
    "log_reversed": 265, "log_best_other": 265,
    "log_frames": 999, "log_frames_bound": 999, "log_frames_exact": 992,
    # O8 -- the kit
    "novel_bindings": 309,
    # O9 -- the dry run (pages, refusals) per scope with the multi-part models joined
    "promoted": {"census": (304, 2443), "licensed": (347, 2453), "edit": (374, 2375)},
    # ... and with only the records the plugin run measured (the nine undrawn ones left out)
    "promoted_measured": {"census": (304, 2442), "licensed": (347, 2453), "edit": (374, 2375)},
    "promoted_cells": {"census": 58, "licensed": 54, "edit": 90},
    "promoted_refusing": {"census": [], "licensed": [], "edit": []},
    "nonzero_measured": 131, "modelled": 142, "unmodelled": (0, 0, 0), "past_the_table": 1,
}

_FAILS: List[str] = []
#: ``--wrong-world``: O3 reads the mirrored-label runs and O5 the labels backwards.  The board must fail.
WRONG_WORLD = False


class Missing(Exception):
    """An input the gates read is not on disk."""


def chk(name: str, got, want) -> None:
    ok = got == want
    print("   %s %-64s %s" % ("ok  " if ok else "FAIL", name, got if ok else "got %r, want %r" % (got, want)))
    if not ok:
        _FAILS.append("%s: got %r, want %r" % (name, got, want))


def _need(p: Path) -> Path:
    if not p.exists():
        raise Missing(str(p))
    return p


# --------------------------------------------------------------------------- shared loads
_RECS: Dict[int, tuple] = {}


def recs_of(ef: int):
    if ef not in _RECS:
        blob = SO.corpus()[ef].read_bytes()
        _RECS[ef] = (blob, SO.records(blob, ef))
    return _RECS[ef]


def multi() -> List[int]:
    return sorted(SO.all_records())


def _meta(ef: int, tag: str) -> dict:
    return json.loads(_need(SO.out_dir() / ("ef%03d" % ef) / (tag + ".json")).read_text(encoding="utf-8"))


def _table(ef: int, tag: str):
    import numpy as np
    return np.load(str(_need(SO.out_dir() / ("ef%03d" % ef) / (tag + ".npy"))))


def _labels(ef: int, tag: str) -> Dict[int, Tuple[int, int]]:
    """``{sentinel word: (record index, the entry the measurement BELIEVES it labels)}`` for one run,
    re-made from the corpus bytes -- the run's own edit, not a file it left."""
    blob, recs = recs_of(ef)
    return SO._edit_for(tag, blob, recs)[1]


def label_counts(ef: int, tag: str) -> List[Counter]:
    """Per record of the container: how many primitives of run ``tag`` carry each entry's label."""
    import numpy as np
    _blob, recs = recs_of(ef)
    lab = _labels(ef, tag)
    arr = _table(ef, tag)
    out = [Counter() for _ in recs]
    words, counts = np.unique(arr[:, 3], return_counts=True)
    for w, c in zip(words.tolist(), counts.tolist()):
        i, k = lab[w]
        out[i][k] += c
    return out


def first_array(ef: int, prefix: str) -> Dict[Tuple[int, int], str]:
    """THE CHECK O3 AND O6 SHARE: ``{(record index, j): verdict}`` from the runs ``<prefix><j>``.

    ``identity`` -- every labelled primitive of the model carries entry j's label, and they are all of
    the model's primitives; ``unreached`` -- the model draws and none carries any label of the record;
    ``not drawn`` -- the model emits nothing in any forced run; ``other`` -- anything else.
    """
    _blob, recs = recs_of(ef)
    maxP = max(r.P for r in recs)
    per_j = [label_counts(ef, "%s%d" % (prefix, j)) for j in range(maxP)]
    out = {}
    for i, r in enumerate(recs):
        drawn = max(sum(per_j[j][i].values()) for j in range(r.P))
        for j in range(r.P):
            c = per_j[j][i]
            out[(i, j)] = ("not drawn" if not drawn else "unreached" if not c else
                           "identity" if set(c) == {j} and c[j] == drawn else "other")
    return out


# --------------------------------------------------------------------------- O0
def o0_instrument() -> None:
    sys.path.insert(0, HEADLESS)
    import sfx_host as H
    chk("the host sends the SFXRework request (REQ_SKIP_CHANNEL)", getattr(H, "REQ_SKIP_CHANNEL", None), 1)
    pinned = set(H.PINNED_BUILDS)                                # keyed by the plugin's sha256
    shas, flgs, rolls = set(), set(), set()
    for ef in multi():
        m = _meta(ef, "stock")
        shas.add(m["plugin_sha"])
        flgs.add(m["request_flgs"])
        rolls.add(m["roll"])
    chk("every run used one plugin build", len(shas), 1)
    chk("...and it is the pinned build", shas <= pinned, True)
    chk("every run carried request flgs 1", flgs, {1})
    chk("every run was roll 0, the fresh process", rolls, {0})
    print("        plugin %s" % sorted(shas)[0][:16])


# --------------------------------------------------------------------------- O1
def o1_population() -> None:
    allr = SO.all_records()
    rows = [r for rs in allr.values() for r in rs]
    chk("multi-part records", len(rows), PIN["records"])
    chk("containers", len(allr), PIN["containers"])
    chk("slots", sum(r.P for r in rows), PIN["slots"])
    chk("arity histogram", dict(sorted(Counter(r.P for r in rows).items())), PIN["P_hist"])
    chk("by resource id", dict(sorted(Counter(r.res_id for r in rows).items())), PIN["by_resource"])
    chk("records naming more than one tpage", sum(1 for r in rows if len({p[0] for p in r.parts}) > 1),
        PIN["more_than_one_tpage"])
    chk("non-zero second pairs", sum(1 for r in rows for s in r.second if s != (0, 0)), PIN["nonzero_second"])
    chk("every part byte is below its record's arity", all(max(r.hist) < r.P for r in rows if r.faces), True)
    # the kit's own count of what it cannot model, summed: the same two numbers
    reach = [RP.novel_displacement_reach(SO.corpus()[ef].read_bytes()) for ef in allr]
    chk("the kit's `novel_displacement_reach`, summed", (sum(a for a, _ in reach), sum(b for _, b in reach)),
        (PIN["records"], PIN["nonzero_second"]))
    measured = {(rep["effect"], r["record"]) for rep in SO.load_reports() for r in rep["records"]}
    chk("the measurement covered exactly these records", measured == {(r.ef, "%#x" % r.at) for r in rows}, True)


# --------------------------------------------------------------------------- O2
def o2_controls() -> None:
    bad = Counter()
    runs = 0
    for ef in multi():
        _blob, recs = recs_of(ef)
        stock = _meta(ef, "stock")
        sent = _meta(ef, "sent")
        labels = set(_labels(ef, "sent"))
        bad["a stock primitive carries a sentinel"] += int(bool(set(stock["cluts"]) & labels))
        bad["the sentinel stream is not stock's"] += int(sent["h_all"] != stock["h_all"])
        for tag in SO.tags(max(r.P for r in recs)):
            m = _meta(ef, tag)
            runs += 1
            bad["a run faulted"] += int(m["faults"] != 0)
            bad["a run changed length"] += int(m["frames"] != stock["frames"] or m["prims"] != stock["prims"])
            if tag != "stock":
                bad["a masked stream is not stock's"] += int(m["h_geo"] != stock["h_geo"])
    chk("plugin runs read", runs, PIN["runs"])
    for k in ("a stock primitive carries a sentinel", "the sentinel stream is not stock's", "a run faulted",
              "a run changed length", "a masked stream is not stock's"):
        chk("containers / runs where %s" % k, bad[k], 0)


# --------------------------------------------------------------------------- O3
def o3_first_array() -> None:
    verdicts = Counter()
    recs_drawn = set()
    unreached = []
    prims = on_j = 0
    prefix = "w" if WRONG_WORLD else "z"
    for ef in multi():
        _blob, recs = recs_of(ef)
        v = first_array(ef, prefix)
        for (i, j), word in v.items():
            verdicts[word] += 1
            if word != "not drawn":
                recs_drawn.add((ef, i))
            if word == "unreached":
                unreached.append("ef%03d %#x entry %d" % (ef, recs[i].at, j))
        for j in range(max(r.P for r in recs)):
            for i, c in enumerate(label_counts(ef, "%s%d" % (prefix, j))):
                if j < recs[i].P:
                    prims += sum(c.values())
                    on_j += c.get(j, 0)
    chk("records drawn", len(recs_drawn), PIN["drawn"])
    chk("slot verdicts", dict(sorted(verdicts.items())), PIN["first_slots"])
    chk("the unreached slots, by name", unreached, PIN["unreached"])
    chk("labelled primitives in the forced runs", prims, PIN["forced_prims"])
    chk("...of which carry entry j's label", on_j, PIN["forced_prims"])
    # and the instrument's own report says the same thing, slot for slot
    rep = Counter(s["first"] for r in SO.load_reports() for x in r["records"] for s in x["slots"])
    chk("the instrument's report agrees", dict(sorted(rep.items())),
        {k: v for k, v in PIN["first_slots"].items() if k != "not drawn"})


# --------------------------------------------------------------------------- O4
def o4_second_array() -> None:
    import numpy as np
    verdicts = Counter()
    corners = on_j = v_only = 0
    v_only_recs = set()
    for ef in multi():
        _blob, recs = recs_of(ef)
        first = first_array(ef, "z")
        for j in range(max(r.P for r in recs)):
            lab = _labels(ef, "z%d" % j)
            z, m = _table(ef, "z%d" % j), _table(ef, "m%d" % j)
            for i, r in enumerate(recs):
                if j >= r.P or first[(i, j)] in ("not drawn", "unreached"):
                    continue
                words = [w for w, (ri, _k) in lab.items() if ri == i]
                zz, mm = z[np.isin(z[:, 3], words)], m[np.isin(m[:, 3], words)]
                if zz.shape != mm.shape or not (zz[:, :4] == mm[:, :4]).all():
                    verdicts["misaligned"] += 1
                    continue
                d = (mm[:, 4:] - zz[:, 4:]) & 0xFF
                quad = ~np.isin(zz[:, 1], [0x24, 0x34])
                du = np.concatenate([d[:, 0], d[:, 2], d[:, 4], d[quad, 6]])
                dv = np.concatenate([d[:, 1], d[:, 3], d[:, 5], d[quad, 7]])
                want = SO.mark_pair(j)
                hit = int(((du == want[0]) & (dv == want[1])).sum())
                v_hit = int(((du == 0) & (dv == want[1])).sum())
                n = int(du.shape[0])
                corners += n
                on_j += hit
                v_only += v_hit
                word = "identity" if hit == n else "identity, v only" if v_hit == n else "other"
                verdicts[word] += 1
                if word == "identity, v only":
                    v_only_recs.add("ef%03d %#x" % (ef, r.at))
    chk("slot verdicts", dict(sorted(verdicts.items())), PIN["second_slots"])
    chk("UV corners compared", corners, PIN["second_corners"])
    chk("...moved by pair j's mark, u from position 0 and v from position 1", on_j, PIN["second_on_j"])
    chk("...moved by pair j's v mark and by nothing in u", v_only, PIN["second_v_only"])
    chk("every corner is one or the other", on_j + v_only, PIN["second_corners"])
    chk("the records whose draw applies no u half, by name", sorted(v_only_recs), PIN["v_only_records"])


# --------------------------------------------------------------------------- O5
def _ties(reverse_labels: bool = False):
    out = []
    for ef in multi():
        _blob, recs = recs_of(ef)
        arr = _table(ef, "sent")
        lab = _labels(ef, "sent")
        for i, r in enumerate(recs):
            sent_of = {w: ((r.P - 1 - k) if reverse_labels else k) for w, (ri, k) in lab.items() if ri == i}
            t = SO.stock_tie(r, arr, sent_of)
            if t["prims"]:
                out.append((ef, r, t))
    return out


def o5_stock_bytes() -> None:
    ties = _ties(reverse_labels=WRONG_WORLD)
    chk("records with a labelled primitive under the stock part bytes", len(ties), PIN["tie_records"])
    chk("labelled primitives", sum(t["prims"] for _e, _r, t in ties), PIN["tie_prims"])
    chk("...identity explains", sum(t["identity"] for _e, _r, t in ties), PIN["tie_prims"])
    chk("...that tie to no face of their model", sum(t["unmatched"] for _e, _r, t in ties), 0)
    chk("...drawn with a tpage that is not their entry's", sum(t["tpage_mismatch"] for _e, _r, t in ties), 0)
    chk("...the reversed reading explains", sum(t["reversed"] for _e, _r, t in ties), PIN["tie_reversed"])
    chk("...the best other reading explains (summed per record)", sum(t["best_other"] for _e, _r, t in ties),
        PIN["tie_best_other"])
    chk("records where identity is strictly the best reading",
        sum(1 for _e, _r, t in ties if t["identity"] > t["best_other"]), PIN["tie_strict"])
    tied = ["ef%03d %#x" % (e, r.at) for e, r, t in ties if t["readings_tying_identity"]]
    chk("records where another reading ties it (the tie cannot decide there)", tied, PIN["tie_tied"])


# --------------------------------------------------------------------------- O6
def o6_falsifier() -> None:
    # (a) THE WRONG WORLD: the mirrored-label runs, through O3's own check
    verdicts = Counter()
    recs_pass = recs_n = 0
    for ef in multi():
        _blob, recs = recs_of(ef)
        real = first_array(ef, "z")
        wrong = first_array(ef, "w")
        for i, r in enumerate(recs):
            slots = [j for j in range(r.P) if real[(i, j)] == "identity"]
            if not slots:
                continue
            recs_n += 1
            recs_pass += int(all(wrong[(i, j)] == "identity" for j in slots))
            for j in slots:
                verdicts[wrong[(i, j)]] += 1
    print("        on the wrong world O3's check reads: %s over %d records" % (dict(sorted(verdicts.items())), recs_n))
    chk("records on which the wrong world PASSES the identity check (must be 0)", recs_pass, 0)
    chk("slots on which it passes: only the fixed point of the mirror, the middle of an odd arity",
        verdicts["identity"], PIN["wrong_world_fixed_points"])
    chk("slots on which it fails", verdicts["other"], PIN["wrong_world_fails"])
    # (b) THE WRONG READING: the stock tie with the labels read backwards
    ties = _ties(reverse_labels=True)
    full = sum(1 for _e, _r, t in ties if t["identity"] == t["prims"])
    chk("records the backwards labelling still explains in full (must be 0)", full, PIN["backwards_full"])
    chk("primitives it explains, of the %d identity explains" % PIN["tie_prims"],
        sum(t["identity"] for _e, _r, t in ties), PIN["backwards_prims"])


# --------------------------------------------------------------------------- O7
def o7_game() -> None:
    if not SL.LOGS.exists():
        raise Missing(str(SL.LOGS))
    rep = SL.run()
    t = rep["totals"]
    chk("containers with a scored in-game cast", t["containers"], PIN["log_containers"])
    chk("records scored", t["records"], PIN["log_records"])
    chk("casts scored", t["casts"], PIN["log_casts"])
    chk("rows drawn with an isolated entry's pair", t["rows"], PIN["log_rows"])
    chk("...that fit the faces identity predicts", t["identity"], PIN["log_rows"])
    chk("...that the faces of ANY OTHER part fit, under either second pair (must be 0)", t["other_part"], 0)
    chk("...that fit the reversed reading", t["reversed"], PIN["log_reversed"])
    chk("...that fit the best other reading (summed per record and cast)", t["best_other"], PIN["log_best_other"])
    chk("key-frames compared with the headless run", t["frames"], PIN["log_frames"])
    chk("...where the game's bound is the headless run's", t["frames_bound_equal"], PIN["log_frames_bound"])
    chk("...and the primitive count too", t["frames_bound_and_count_equal"], PIN["log_frames_exact"])
    worst = [r for r in rep["rows"] if r["rows"] and r["best_other"] >= r["identity"]]
    chk("record-casts where another reading fits as many rows as identity", len(worst), 0)


# --------------------------------------------------------------------------- O8
def o8_kit_unmoved() -> None:
    chk("ORDER_UNMEASURED still says the order is not measured",
        "THE ORDER IS NOT" in DA.ORDER_UNMEASURED and "63.3%" in DA.ORDER_UNMEASURED, True)
    novel = answered = joined = 0
    for ef in multi():
        blob, recs = recs_of(ef)
        for b in RS.attribution(blob, include_direct=True).bindings:
            if b.novel:
                novel += 1
                answered += int(b.mover is not None)
        geoms = {r.geom for r in recs}
        joined += sum(1 for m in RP.bound_models(blob) if m.geom in geoms)
    chk("multi-part bindings the kit reads", novel, PIN["novel_bindings"])
    chk("...on which `Binding.mover` answers", answered, 0)
    chk("multi-part models in `bound_models`", joined, 0)


# --------------------------------------------------------------------------- O9
def o9_dry_run() -> None:
    import so_order_dryrun as DR
    rep = json.loads(_need(DR.OUT).read_text(encoding="utf-8"))
    for scope in ("census", "licensed", "edit"):
        c = rep["C_surfaces"][scope]
        chk("%s: the dry run's shipped side is the pinned surface" % scope,
            (c["shipped_pages"], c["shipped_refusals"]), DR.SHIPPED_PINS[scope])
        chk("%s: with the multi-part models joined" % scope,
            (c["promoted_pages"], c["promoted_refusals"]), PIN["promoted"][scope])
        chk("%s: ...cells whose verdict changes" % scope, c["cells_that_change"], PIN["promoted_cells"][scope])
        chk("%s: with only the measured records joined" % scope,
            (c["measured_only_pages"], c["measured_only_refusals"]), PIN["promoted_measured"][scope])
        chk("%s: containers that would refuse outright" % scope,
            sorted(x["ef"] for x in c["containers_that_would_refuse_outright"]), PIN["promoted_refusing"][scope])
    A, B = rep["A_mover"], rep["B_models"]
    chk("records / slots `Binding.mover` would answer on",
        (A["records"], A["slots"] - A["slots_past_the_plugin_table"]),
        (PIN["records"], PIN["slots"] - PIN["past_the_table"]))
    chk("...slots past the plugin's table, which it would not", A["slots_past_the_plugin_table"],
        PIN["past_the_table"])
    chk("...non-zero pairs among them", A["nonzero_pairs"], PIN["nonzero_second"])
    chk("...in records the plugin run measured", A["nonzero_pairs_in_measured_records"], PIN["nonzero_measured"])
    chk("displaced slots the kit could model", B["modelled"], PIN["modelled"])
    chk("...with no binding / no face / breaking the intra-page law",
        (B["with_no_binding"], B["with_no_face"], B["breaking_the_intra_page_law"]), PIN["unmodelled"])
    chk("the dry run left the kit's `bound_models` in place", rep["kit_bound_models_restored"], True)


GATES = [
    ("O0", "THE INSTRUMENT -- the pinned plugin, the cast's request", o0_instrument),
    ("O1", "THE POPULATION -- the multi-part records, through the kit's reader", o1_population),
    ("O2", "THE CONTROLS -- the edits moved the binding and nothing else", o2_controls),
    ("O3", "THE FIRST ARRAY -- part byte j draws with entry j", o3_first_array),
    ("O4", "THE SECOND ARRAY -- and takes second pair j", o4_second_array),
    ("O5", "THE STOCK BYTES -- identity explains every primitive of the shipped models", o5_stock_bytes),
    ("O6", "THE FALSIFIER -- a wrong world and a wrong reading must fail", o6_falsifier),
    ("O7", "THE GAME -- the archived in-game logs, row by row and frame by frame", o7_game),
    ("O8", "THE KIT IS UNMOVED -- measured, not licensed", o8_kit_unmoved),
    ("O9", "THE DRY RUN -- what a promotion would move", o9_dry_run),
]


def main(argv=None) -> int:
    global WRONG_WORLD
    args = list(argv or sys.argv[1:])
    WRONG_WORLD = "--wrong-world" in args
    only = set(a.upper() for a in args if a.upper().startswith("O"))
    if WRONG_WORLD:
        only = only or {"O3", "O5"}
        print("*** --wrong-world: O3 reads the MIRRORED runs, O5 the labels BACKWARDS.  THIS BOARD MUST FAIL. ***")
    print("SO-ORDER GATES -- the order clause of the `so` record's arrays, measured through the plugin")
    print("corpus: %s   runs: %s" % (SO.CORPUS, SO.out_dir()))
    print("=" * 72)
    board = []
    missing = []
    for tag, title, fn in GATES:
        if only and tag not in only:
            continue
        before = len(_FAILS)
        print("%s  %s" % (tag, title))
        try:
            fn()
            ok = len(_FAILS) == before
        except Missing as exc:
            missing.append("%s: %s" % (tag, exc))
            ok = False
        except Exception as exc:                                   # a crashed gate is a red gate
            _FAILS.append("%s raised %s: %s" % (tag, type(exc).__name__, exc))
            ok = False
        board.append((tag, title, ok))
        print("   [%s] %s\n" % ("PASS" if ok else "FAIL", tag))
    print("=" * 72)
    for tag, title, ok in board:
        print("%-4s %s %s" % ("PASS" if ok else "FAIL", tag, title))
    if _FAILS or missing:
        print("-" * 72)
        for f in _FAILS:
            print("  FAIL     %s" % f)
        for f in missing:
            print("  MISSING  %s" % f)
    print("=" * 72)
    print("%d/%d gates pass" % (sum(1 for _, _, ok in board if ok), len(board)))
    return 1 if _FAILS else 2 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())

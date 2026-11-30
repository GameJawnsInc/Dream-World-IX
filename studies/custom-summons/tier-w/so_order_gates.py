r"""THE ORDER CLAUSE, MEASURED -- `py so_order_gates.py` prints O0..O11 with PASS/FAIL.

The ``so`` record's two arrays are "selected by the primitive's part byte".  The kit shipped the arity
of that and called the order unmeasured.  ``so_order.py`` measured it by intervention through the user's
own plugin, ``so_order_logs.py`` held it to the archived in-game logs, and on the owner's word the kit
now SPENDS it, at the edit scope only: ``repaint.part_models``, the ``"so-part"`` channel of
``EDIT_CHANNELS``, behind the measured table ``ff9mapkit.summons.part_order``.  This runner re-derives
every figure the record ``SO-ORDER.md`` quotes, from the run's own tables, with its own arithmetic:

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
O8  THE KIT SPENDS IT AT ONE SCOPE.  The kit's table of measured records is the run's own, row for
    row; ``Binding.mover`` still answers ``None`` on every multi-part binding and ``bound_models`` still
    holds no multi-part model, so the census and licensed scopes cannot see the order; and
    ``part_models`` hands out a reader for exactly the entries the run measured.
O9  THE PROMOTION, DERIVED TWICE.  ``so_order_dryrun.py``'s report: the two frozen scopes and the
    edit scope with ``"so-part"`` declined read what was pinned before the promotion; the edit scope
    reads what the dry run predicted; and the kit's join equals, cell for cell, a join built in the
    study from the corpus bytes and the run's reports.
O10 THE CAST.  One multi-part picture painted through the kit and cast in game (``leviathan_part.toml``,
    ef179 GEOM 0xa0830 entry 1, four cells): the spec builds the container that was cast, on the default
    reading, stating no key but the spill statement, on cells that all refuse on ``single-part``; the
    offline pre-run of that build says DIRECT; and in the archived logs of both casts (stock control and
    mark) the game's draws read all four cells at 8bpp through CLUT (0,245) and at no other depth.  What
    no gate holds is the picture: the bands were read by eye, from the frames.

O11 THREE MORE CASTS, AND TWO NOT MADE (``SO-ORDER.md`` section 14).  Odin's spear head (ef424), a Ramuh
    reader that takes a non-zero second pair (ef186), and the two pages of the Tent that no draw reads
    (ef290): each spec builds the container that was cast, on the default reading, with no key; each cell
    refuses on ``single-part``; the offline pre-run says what was registered before the launch.  The logs:
    Odin's two cells and Ramuh's one at 8bpp through their own entry's CLUT and at no other depth; on
    Ramuh's record, where the box test cannot tell the parts apart, every row drawn with entry 0's CLUT
    holds exactly the part-0 faces' count and sits displaced by entry 0's pair; the Tent's model is drawn
    in both casts, every primitive above the top edge of the screen.  And what was NOT cast: the page
    read at two depths (the build refuses it, and three archived casts show both reads), and the six
    other never-read pages (each held by a gate that names the reason).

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
    # (6 casts, 999 rows, reversed 265, frames 999 / 999 / 992 until the two casts of O10 joined the
    #  archive on 2026-11-29: ef179 twice more, 556 + 553 rows, every one the entry's own part's)
    # (8 casts, 2,108 rows, reversed 806, frames 2,108 / 2,108 / 2,087 until section 14's logs joined it
    #  the same day: ef424 twice more (84 + 84 rows) and ef186 twice, a container the logs had not held
    #  (279 + 283 rows over three records).  ef186 `0x2cd9c` is the first scored record whose two parts
    #  fill the SAME stored u,v rectangle: the box test fits either part on all 46 of its rows, so it
    #  cannot tell them apart there.  O11 holds that record by its primitive counts instead.)
    "log_containers": [179, 186, 226, 424], "log_records": 7, "log_casts": 12, "log_rows": 2838,
    "log_reversed": 852, "log_best_other": 852,
    "log_frames": 2838, "log_frames_bound": 2838, "log_frames_exact": 2809,
    "log_other_part": 46, "log_box_twins": ["ef186 0x2cd9c"],
    # O10 -- the cast
    "cast_sha": "d202e0b9368a", "cast_prerun": ("DIRECT", 263, 279),
    "cast_cells": ["cell.s0.x576_y256", "cell.s0.x576_y384", "cell.s0.x640_y256", "cell.s0.x640_y384"],
    "cast_reader": "GEOM 0xa0830 entry 1", "cast_read": (8, (0, 245)),
    "cast_logs": ("sfxmeshprobe.so-part-stock.2026-11-29.log", "sfxmeshprobe.so-part-mark.2026-11-29.log"),
    # O11 -- three more casts: spec, effect, the container cast, each cell's reader, the read the log is
    # held to, and the pre-run as (registered, got, frames changed, frames drawn)
    "casts14": {
        "odin": ("odin_part.toml", 424, "47b33e20b66a",
                 {"cell.s0.x704_y256": "GEOM 0x2f9bc entry 1", "cell.s0.x704_y384": "GEOM 0x2f9bc entry 1"},
                 (8, (0, 247)), ("DIRECT", "DIRECT", 44, 47)),
        "ramuh-448": ("ramuh_part.toml", 186, "bbf48a7d48f2",
                      {"cell.s0.x448_y384": "GEOM 0x2cdb4 entry 0"},
                      (8, (0, 244)), ("DIRECT", "DIRECT", 23, 23)),
        "tent": ("tent_part.toml", 290, "24f86823609a",
                 {"cell.s0.x448_y256": "GEOM 0x11044 entry 0", "cell.s0.x448_y384": "GEOM 0x11044 entry 1"},
                 None, ("NOTHING", "NOTHING", 0, 141)),
    },
    # Ramuh's record 0x2cd9c in the game's rows, per entry: the cell pair k puts its faces in, the frames,
    # and of the rows whose bound lies inside that cell the primitive counts and the v bound
    "ramuh_counts": {0: ((448, 384), (232, 255), [72], (129, 255)),
                     1: ((448, 256), (233, 255), [62, 63, 64], (1, 127))},
    "ramuh_faces": {0: 72, 1: 64},
    # the Tent's model in the game's PRIM rows: primitives, frames, inside the 320x240 frame, above its top
    "tent_prims": (11520, (43, 122), 0, 11520),
    # THE FRAME TEST, CALIBRATED: every PRIM row of the effect (not the model's alone) as (rows, first
    # vertex inside 320x240).  The two mark casts whose effect is on screen in the frames, then the Tent's.
    "frame_test": {("odin", "mark", 424): (26077, 23297), ("ramuh-448", "mark", 186): (214282, 142124),
                   ("tent", "stock", 290): (15963, 0), ("tent", "mark", 290): (16829, 4)},
    # the page read at two depths, and where the archived Leviathan casts show both reads
    "two_depths": ("leviathan-id9", "DRAWN AT ANOTHER DEPTH", ["acknowledge_drawn_conflict"]),
    "two_depths_reads": [(4, (128, 244), (196, 238)), (8, (0, 249), (382, 385))],
    "two_depths_logs": ("sfxmeshprobe.channel-d-casts.2026-11-28.log",
                        "sfxmeshprobe.so-part-stock.2026-11-29.log", "sfxmeshprobe.so-part-mark.2026-11-29.log"),
    # the eight pages no draw reads, and the keys the build asked for before it would build an edit there
    "unread": ["ef186 cell.s0.x640_y384", "ef210 cell.id9.s0.x768_y256", "ef210 cell.s0.x704_y256",
               "ef226 cell.id9.s0.x768_y384", "ef226 cell.id9.s0.x832_y384", "ef290 cell.s0.x448_y256",
               "ef290 cell.s0.x448_y384", "ef508 cell.s0.x640_y256"],
    "unread_ladders": {
        "tent": [],
        "ramuh-640": ["acknowledge_scroll_blit_destination"],
        "fenrir-earth": ["acknowledge_spill", "acknowledge_render_target"],
        "fenrir": ["acknowledge_spill", "acknowledge_scroll_blit_destination", "acknowledge_render_target"],
    },
    # O8 -- the kit
    # 309 entries are stored; 308 are bindings.  Since 2026-11-29 the kit files the one entry the run
    # found UNREACHED apart (`reskin.SO_TABLE_ENTRIES`, `Attribution.past_table`), at every scope.
    "novel_bindings": 308, "kit_rows": 117, "kit_effects": 28, "part_readers": 286,
    # O9 -- (pages, refusals) per scope: three that must not have moved, and the edit surface
    "surfaces": {"census": (249, 2487), "licensed": (300, 2499), "edit_before": (289, 2453),
                 "edit": (374, 2375)},
    "moved_cells": 90, "moved_containers": 24,
    "moves": {
        "refused(depth-unknown) -> page@8bpp": 59,
        "refused(depth-unknown) -> page@4bpp": 7,
        "refused(displaced-readerless) -> page@8bpp": 7,
        "refused(depth-unknown) -> page@15bpp": 5,
        "refused(depth-unknown) -> refused(displaced-readerless)": 4,
        "refused(depth-unknown) -> page@8bpp with refused(program-vram-write)": 4,
        "refused(depth-unknown) -> page@4bpp with refused(same-bytes-two-depths)": 2,
        "refused(displaced-readerless) -> refused(displaced-readership-substituted)": 1,
        "refused(depth-unknown) -> page@4bpp with refused(program-vram-write)": 1,
    },
    "rekeyed": ["ef261 cell.s0.x448_y384", "ef438 cell.s0.x448_y384"],
    "kept_key_changed_readers": 47,
    "pairs_modelled": 131, "pairs_left": 11, "past_the_table": 1, "displaced_readers": 131,
    "kit_unmodelled": [10, 11],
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
    chk("...that the faces of ANOTHER part fit too, under either second pair", t["other_part"],
        PIN["log_other_part"])
    chk("...outside a record whose parts fill the same stored u,v rectangle (must be 0)",
        t["other_part_outside_twins"], 0)
    chk("...the records where the box cannot tell the parts apart (O11 holds them by count)",
        t["box_twin_records"], PIN["log_box_twins"])
    chk("...that fit the reversed reading", t["reversed"], PIN["log_reversed"])
    chk("...that fit the best other reading (summed per record and cast)", t["best_other"], PIN["log_best_other"])
    chk("key-frames compared with the headless run", t["frames"], PIN["log_frames"])
    chk("...where the game's bound is the headless run's", t["frames_bound_equal"], PIN["log_frames_bound"])
    chk("...and the primitive count too", t["frames_bound_and_count_equal"], PIN["log_frames_exact"])
    worst = [r for r in rep["rows"] if r["rows"] and r["best_other"] >= r["identity"] and not r["box_twins"]]
    chk("record-casts where another reading fits as many rows as identity, twin-part records aside",
        len(worst), 0)


# --------------------------------------------------------------------------- O8
def o8_kit_spends_it_once() -> None:
    from ff9mapkit.summons import part_order as PO
    # (a) the kit's table IS the run's: re-derived from the reports, row for row
    rows = SO.kit_rows()
    chk("records the run measured (drawn, every reached entry identity)", len(rows), PIN["kit_rows"])
    chk("the kit's table equals them ROW FOR ROW", list(PO._ROWS) == rows, True)
    chk("...over this many effects", len(PO.EFFECTS), PIN["kit_effects"])
    chk("...its v-only rows are the three records O4 names",
        sorted("ef%03d %#x" % (r.effect, r.record_at) for r in PO.MEASURED.values() if r.halves == "v"),
        PIN["v_only_records"])
    chk("...and the plugin's table size is the one O3 measured (the first unreached entry)",
        PO.TABLE_ENTRIES, int(PIN["unreached"][0].rsplit(" ", 1)[1]))
    # (b) the frozen scopes cannot see it, structurally
    novel = answered = joined = licensed_parts = readers = no_effect = 0
    pairs_ok = 0
    past = []
    for ef in multi():
        blob, recs = recs_of(ef)
        attrib = RS.attribution(blob, include_direct=True)
        past += ["ef%03d %#x entry %d" % (ef, b.record_at, b.slot) for b in attrib.past_table]
        for b in attrib.bindings:
            if b.novel:
                novel += 1
                answered += int(b.mover is not None)
        geoms = {r.geom for r in recs}
        joined += sum(1 for m in RP.bound_models(blob) if m.geom in geoms)
        licensed_parts += sum(1 for m in RP.joined_models(blob, RP.LICENSED_CHANNELS, ef) if m.entry is not None)
        no_effect += len(RP.part_models(blob, None))
        # (c) a reader for exactly the entries the run measured, carrying that entry's own pair
        by_rec = {r.at: r for r in recs}
        measured = {(r[1], k) for r in rows if r[0] == ef for k in range(min(r[2], PO.TABLE_ENTRIES))}
        got = RP.part_models(blob, ef)
        readers += len(got)
        if {(m.record_at, m.entry) for m in got} != measured:
            _FAILS.append("ef%03d: part_models' readers are not the measured entries" % ef)
        halves = {r[1]: r[3] for r in rows if r[0] == ef}
        for m in got:
            a, v = by_rec[m.record_at].second[m.entry]
            pairs_ok += int(m.mover == ((a, v) if halves[m.record_at] == "uv" else (0, v)))
    chk("multi-part bindings the kit reads", novel, PIN["novel_bindings"])
    chk("...the entries it files apart as binding nothing ARE the ones O3 found unreached", past,
        PIN["unreached"])
    chk("...so stored entries = bindings + those", novel + len(past), PIN["slots"])
    chk("...and the reader's table size is the measurement's", RS.SO_TABLE_ENTRIES, PO.TABLE_ENTRIES)
    blob130 = recs_of(130)[0]
    dead = {p.name: p for p in RS.palette_map(blob130).palettes}["pal.s0.x112_y244.e16"]
    chk("the palette only that entry names is no longer DERIVED PRIVATE, and says which entry names it",
        (dead.shared, dead.binders, dead.shared_reason.split(":")[0],
         "record 0x29cf8 entry 6" in dead.shared_reason), (True, (), "SHARED-UNKNOWN", True))
    chk("...on which `Binding.mover` answers (must be 0: the frozen scopes read it)", answered, 0)
    chk("multi-part models in `bound_models` (must be 0)", joined, 0)
    chk("multi-part readers joined at the licensed scope (must be 0)", licensed_parts, 0)
    chk("multi-part readers with no container named (must be 0)", no_effect, 0)
    chk("readers `part_models` hands out, one per measured entry", readers, PIN["part_readers"])
    chk("...each carrying its own entry's pair (the v half alone on a v-only record)", pairs_ok,
        PIN["part_readers"])
    chk("the edit scope names the channel and no other scope does",
        ("so-part" in RP.EDIT_CHANNELS, "so-part" in RP.LICENSED_CHANNELS, "so-part" in RP.CENSUS_CHANNELS,
         "so-part" in RP.DISPLACED_CHANNELS), (True, False, False, False))
    chk("the kit's own counts of the pairs it models and leaves",
        (DA.NOVEL_MOVER_SLOTS, DA.NOVEL_MOVER_SLOTS_MODELLED, DA.NOVEL_MOVER_SLOTS_LEFT),
        (PIN["nonzero_second"], PIN["pairs_modelled"], PIN["pairs_left"]))
    chk("the kit's scope note quotes the delta O9 re-derives",
        (DA.PART_MOVED_CELLS, DA.PART_MOVED_CONTAINERS, DA.PART_PAGES_GAINED, DA.PART_REFUSALS_LIFTED,
         DA.PART_PAGES_REKEYED),
        (PIN["moved_cells"], PIN["moved_containers"],
         PIN["surfaces"]["edit"][0] - PIN["surfaces"]["edit_before"][0],
         PIN["surfaces"]["edit_before"][1] - PIN["surfaces"]["edit"][1], len(PIN["rekeyed"])))
    chk("the order sentence says measured, and the old constant is gone",
        ("THE ORDER was measured" in DA.ORDER_CLAUSE, hasattr(DA, "ORDER_UNMEASURED")), (True, False))


# --------------------------------------------------------------------------- O9
def o9_derived_twice() -> None:
    import so_order_dryrun as DR
    rep = json.loads(_need(DR.OUT).read_text(encoding="utf-8"))
    for scope in ("census", "licensed", "edit_before", "edit"):
        c = rep["C_surfaces"][scope]
        what = {"census": "FROZEN", "licensed": "FROZEN", "edit_before": "`so-part` declined: the surface before",
                "edit": "the shipped edit surface"}[scope]
        chk("%-11s (%s)" % (scope, what), (c["pages"], c["refusals"]), PIN["surfaces"][scope])
    A, B, mv = rep["A_pairs"], rep["B_readers"], rep["moved"]
    chk("THE TWO JOINS: cells where the kit's edit surface differs from the study's own join",
        rep["two_joins"]["cells_that_differ"], [])
    chk("...over this many containers", rep["two_joins"]["containers"], PIN["containers"])
    chk("readers built in the study / handed out by the kit / the same reader with the same covers",
        (B["built here"], B["kit"], B["same reader, same covers"]), (PIN["part_readers"],) * 3)
    chk("non-zero pairs the join models / leaves", (A["nonzero_pairs_modelled"], A["nonzero_pairs_left"]),
        (PIN["pairs_modelled"], PIN["pairs_left"]))
    chk("...all the ones it leaves are in records no cast draws", A["nonzero_pairs_left_in_undrawn_records"],
        PIN["pairs_left"])
    chk("`part_order.unmodelled`, summed over the containers (records, pairs)", A["kit_unmodelled"],
        PIN["kit_unmodelled"])
    chk("displaced readers / that break the intra-page law",
        (B["displaced_readers"], B["breaking_the_intra_page_law"]), (PIN["displaced_readers"], 0))
    chk("WHAT IT MOVED: cells whose verdict changed / containers", (mv["cells"], mv["containers"]),
        (PIN["moved_cells"], PIN["moved_containers"]))
    chk("...by kind", mv["moves"], PIN["moves"])
    chk("pages that were already pages and changed depth or key, by name",
        sorted(mv["pages_whose_depth_or_key_changed"]), PIN["rekeyed"])
    chk("pages that kept depth and key and gained or lost a reader",
        len(mv["pages_that_kept_their_key_and_changed_readers"]), PIN["kept_key_changed_readers"])
    chk("the comparison left the kit's `bound_models` in place", rep["kit_bound_models_restored"], True)


# --------------------------------------------------------------------------- O10
def o10_cast() -> None:
    import channel_d_verdict as CV
    spec_path = Path(_HERE) / "leviathan_part.toml"
    spec = RP.load_spec(str(spec_path))
    ef = spec["reskin"]["effect"]
    blob = recs_of(ef)[0]
    rows = spec["reskin"]["texel"]
    art = [Path(r["source"]) for r in rows]
    for a in art:
        _need(a)
    b = RP.build(spec, str(spec_path), blob=blob)
    check = RP.self_check(b)
    chk("the cast spec builds on the default reading", (b.reading, all(g.ok for g in check.gates)),
        (RP.DEFAULT_READING, True))
    chk("...the container that was cast", b.sha_out[:12], PIN["cast_sha"])
    chk("...stating no key but the spill statement",
        sorted({k for r in rows for k, v in r.items() if k.startswith("acknowledge") and v}),
        ["acknowledge_spill"])
    chk("...on the four cells of one picture", [r["name"] for r in rows], PIN["cast_cells"])
    readers, refused = set(), 0
    for r in rows:
        page = RP.texel_page(blob, r["name"], ef)
        readers.add((page.bpp, page.depth_source, tuple(x.who for x in page.hazards.readers)))
        try:
            RP.texel_page(blob, r["name"], ef, channels=RP.READINGS["single-part"])
        except RP.RepaintError as exc:
            refused += int("DEPTH-UNKNOWN" in str(exc) and "declines the multi-part records' readers" in str(exc))
    chk("...each read by that one entry's faces, at 8bpp, through the reader channel", sorted(readers),
        [(PIN["cast_read"][0], "so-uv", (PIN["cast_reader"],))])
    chk("...and each refused depth-unknown on `single-part`, the refusal naming the reading", refused, 4)
    rep = json.loads(_need(SO.CORPUS / "repaint-w6b" / "leviathan-part" / "prerun-all" / "prerun.json")
                     .read_text(encoding="utf-8"))
    chk("the offline pre-run of the same build", (rep["build_sha256"][:12], rep["verdict"], rep["frames_changed"],
                                                 rep["frames_drawn"]), (PIN["cast_sha"],) + PIN["cast_prerun"])
    chk("...every marked cell's own fragments on the screen, stock and build",
        all(v["a"] and v["a"] == v["b"] for v in rep["cell_direct_to_screen_px"].values()), True)
    bpp, clut = PIN["cast_read"]
    for name in PIN["cast_logs"]:
        casts = [c for c in CV.read_casts(_need(SL.LOGS / name), ef) if c]
        verdicts, spans, keys = [], set(), set()
        for r in rows:
            res = CV.score(casts[0], tuple(r["expect_cell"])) if casts else {"reads": []}
            verdicts.append(CV.judge(res, bpp, clut)[0])
            for g in res["reads"]:
                spans.add(tuple(g["touch_span"]))
                keys.update(g["mesh_keys"])
        print("   %s: %d cast(s); the four cells %s; frames %s; mesh key(s) %s"
              % (name, len(casts), verdicts, sorted(spans), sorted(keys)))
        chk("%s: one cast, all four cells read at %dbpp through CLUT %s and at no other depth"
            % (name.split(".")[1], bpp, clut), (len(casts), verdicts), (1, [CV.HOLDS] * 4))
        chk("...by ONE mesh, whose bound covers all four", len(keys), 1)


# --------------------------------------------------------------------------- O11
def _prim_rows(log: Path, ef: int):
    """The game's PRIM rows of one effect: ``(frame, code, x, y)`` -- a primitive's first vertex on the
    320x240 PSX frame.  The probe writes these on the pre-recorded path too, where it writes no mesh row."""
    out = []
    want = "PRIM,%d," % ef
    with open(log, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if line.startswith(want):
                p = line.rstrip("\n").split(",")
                out.append((int(p[2]), int(p[4]), int(p[7]), int(p[8])))
    return out


def o11_more_casts() -> None:
    import census_dirs as CDIR
    import channel_d_verdict as CV
    import part_cast_prerun as PCP
    from ff9mapkit.summons import render_target as RT
    root = SO.CORPUS / "repaint-w6b" / "so-part-casts"

    def log_of(vehicle: str, kind: str) -> Path:
        return _need(SL.LOGS / ("sfxmeshprobe.so-part-%s-%s.2026-11-29.log" % (vehicle, kind)))

    # (a) each spec is the cast: default reading, no key, the pinned container; the licence is `so-part`'s
    for vehicle, (name, ef, sha, cells, read, prerun) in PIN["casts14"].items():
        spec_path = Path(_HERE) / name
        spec = RP.load_spec(str(spec_path))
        blob = SO.corpus()[ef].read_bytes()
        rows = spec["reskin"]["texel"]
        for r in rows:
            _need(Path(r["source"]))
        b = RP.build(spec, str(spec_path), blob=blob)
        check = RP.self_check(b)
        keys = sorted({k for r in rows for k, v in r.items() if k.startswith("acknowledge") and v})
        got_readers, refused = {}, 0
        for r in rows:
            page = RP.texel_page(blob, r["name"], ef)
            got_readers[r["name"]] = (page.bpp, page.depth_source, [x.who for x in page.hazards.readers])
            try:
                RP.texel_page(blob, r["name"], ef, channels=RP.READINGS["single-part"])
            except RP.RepaintError as exc:
                refused += int("DEPTH-UNKNOWN" in str(exc)
                               and "declines the multi-part records' readers" in str(exc))
        chk("%s: the spec builds the container that was cast, on the default reading, stating no key" % vehicle,
            (ef, b.reading, all(g.ok for g in check.gates), b.sha_out[:12], keys),
            (spec["reskin"]["effect"], RP.DEFAULT_READING, True, sha, []))
        chk("...each cell read by its own entry's faces alone, at 8bpp, through the reader channel",
            got_readers, {n: (8, "so-uv", [who]) for n, who in cells.items()})
        chk("...and refused depth-unknown on `single-part`, the refusal naming the reading", refused, len(cells))
        rep = json.loads(_need(root / vehicle / "prerun-all" / "prerun.json").read_text(encoding="utf-8"))
        chk("...the offline pre-run of that build: (registered, got, frames changed, frames drawn)",
            (rep["build_sha256"][:12], rep["expected"], rep["verdict"], rep["frames_changed"], rep["frames_drawn"]),
            (sha,) + prerun)
        if read is None:
            continue
        for kind in ("stock", "mark"):
            casts = [c for c in CV.read_casts(log_of(vehicle, kind), ef) if c]
            verdicts = [CV.judge(CV.score(casts[0], tuple(r["expect_cell"])), read[0], read[1])[0]
                        for r in rows] if casts else []
            chk("...%s log: one cast, every cell read at %dbpp through CLUT %s and at no other depth"
                % (kind, read[0], read[1]), (len(casts), verdicts), (1, [CV.HOLDS] * len(rows)))

    # (b) RAMUH'S RECORD BY COUNT.  Its two parts fill the same stored u,v rectangle, so the box test
    #     cannot say which part drew which entry (O7).  The count can: 72 faces carry part byte 0, 64 carry
    #     part byte 1.  Every row the game drew with entry k's pair INSIDE the cell pair k points at must
    #     hold part k's face count.  (Entry 0's page and CLUT are also drawn with by other models, in
    #     other cells, on the same frames: those rows are not this entry's and are counted apart.)
    _blob, recs = recs_of(186)
    rec = next(r for r in recs if r.at == 0x2CD9C)
    faces = Counter(f.part for f in rec.faces)
    chk("ramuh: the faces of record 0x2cd9c by part byte", dict(sorted(faces.items())), PIN["ramuh_faces"])
    chk("...and its entries' second pairs: entry 0 moves v by 128, entry 1 by nothing",
        [tuple(x) for x in rec.second], [(0, 128), (0, 0)])
    for kind in ("stock", "mark"):
        cast = [c for c in CV.read_casts(log_of("ramuh-448", kind), 186) if c][0]
        for k, (cell, frames, counts, vbound) in PIN["ramuh_counts"].items():
            tp, cw = rec.parts[k]
            pair = [x for x in cast if x["src"] == "P" and (x["tpage"] & SO.TPAGE_MASK, x["clut"]) ==
                    (tp & SO.TPAGE_MASK, cw)]
            mine = []
            for x in pair:
                x0, y0, x1, y1 = CV.vram_rect(x["tpage"], x["u0"], x["u1"], x["v0"], x["v1"])
                if x0 >= cell[0] and x1 < cell[0] + CV.CELL_W and y0 >= cell[1] and y1 < cell[1] + CV.CELL_H:
                    mine.append(x)
            other = PIN["ramuh_faces"][1 - k]
            wrong = (sum(1 for x in mine if x["prims"] == other) if k == 0
                     else sum(1 for x in mine if x["prims"] > PIN["ramuh_faces"][1]))
            print("        %s log, entry %d: %d row(s) drawn with its pair, %d of them inside cell %s"
                  % (kind, k, len(pair), len(mine), cell))
            chk("...%s log, entry %d: rows inside cell %s -- their frames, primitive counts, v bound; rows "
                "holding the OTHER part's count (must be 0)" % (kind, k, cell),
                ((min(x["frame"] for x in mine), max(x["frame"] for x in mine)),
                 sorted({x["prims"] for x in mine}),
                 (min(x["v0"] for x in mine), max(x["v1"] for x in mine)), wrong),
                (frames, counts, vbound, 0))

    # (c) THE TENT.  The draw census reads neither cell, on any roll; the primitive census holds the
    #     model's primitives sampling both.  The game's rows say both are right: the model is drawn, and
    #     every primitive of it starts above the top edge of the frame.
    ef = 290
    drawn = [RT.drawn_depth(ef, tuple(r["expect_cell"]), r["expect_page_offset"])
             for r in RP.load_spec(str(Path(_HERE) / "tent_part.toml"))["reskin"]["texel"]]
    chk("tent: the draw census reads neither cell at any depth", drawn, [None, None])
    prims = json.loads(_need(Path(CDIR.PRIMS[0])).read_text(encoding="utf-8"))
    row = prims["rows"]["ef%03d" % ef]
    sampled = row["sampled_cells"]
    chk("...the primitive census: primitives sampling the two cells, and their frames",
        (sum(c["prims"] for c in sampled.values()), sorted(sampled),
         sorted({tuple(c["frames"]) for c in sampled.values()})),
        (PIN["tent_prims"][0], ["x448_y256@8", "x448_y384@8"], [PIN["tent_prims"][1]]))
    model_codes = {int(k, 16) for k in row["prim_codes"]}
    for kind in ("stock", "mark"):
        log = log_of("tent", kind)
        chk("...%s log: mesh rows of ef290 (none: its own sequence plays it pre-recorded)" % kind,
            sum(len(c) for c in CV.read_casts(log, ef)), 0)
        mine = [r for r in _prim_rows(log, ef) if r[1] in model_codes]
        inside = sum(1 for _f, _c, x, y in mine if 0 <= x < 320 and 0 <= y < 240)
        chk("...%s log: the model's primitives, their frames, first vertex inside the frame, above its top edge"
            % kind, (len(mine), (min(r[0] for r in mine), max(r[0] for r in mine)), inside,
                     sum(1 for r in mine if r[3] < 0)), PIN["tent_prims"])

    # ...and the frame test can say "inside": on the casts whose effect the frames show on screen it
    # finds most primitives there, and on the Tent's whole effect -- model and particles -- next to none
    for (vehicle, kind, eff), want in PIN["frame_test"].items():
        every = _prim_rows(log_of(vehicle, kind), eff)
        got = (len(every), sum(1 for _f, _c, x, y in every if 0 <= x < 320 and 0 <= y < 240))
        chk("...the frame test on %s %s, every primitive of ef%03d: (rows, inside the frame) -- %.1f%%"
            % (vehicle, kind, eff, 100.0 * got[1] / max(1, got[0])), got, want)

    # (d) NOT CAST: the page read at two depths.  The build refuses the mark by name, and the archived
    #     casts of that container already show both reads on the census's own frames.
    vehicle, gate, stated = PIN["two_depths"]
    rep = json.loads(_need(root / vehicle / "prerun-all-unkeyed" / "unkeyed.json").read_text(encoding="utf-8"))
    chk("the page read at two depths: the build's refusal, and the one key it names",
        ([r["gate"] for r in rep["refusals"]], rep["stated"]), ([gate], stated))
    v = PCP.VEHICLES[vehicle]
    page = PCP.unit(recs_of(v.effect)[0], v.effect, v.geom, v.entry)[0]
    chk("...the draw census reads that page at", list(PCP.drawn(v.effect, page)), [4, 8])
    for name in PIN["two_depths_logs"]:
        res = CV.score([c for c in CV.read_casts(_need(SL.LOGS / name), v.effect) if c][0], tuple(page.cell))
        got = sorted((g["bpp"], tuple(g["clut"]), tuple(g["inside_span"])) for g in res["reads"]
                     if g["inside_frames"])
        chk("...%s: reads INSIDE the cell, as (bpp, CLUT, frames)" % name.split(".")[1], got,
            PIN["two_depths_reads"])

    # (e) NOT CAST: the other never-read pages.  The eight, re-derived; and for each the tool laddered,
    #     the keys the build asked for by name before it would build an edit there.
    from ff9mapkit.summons import part_order as PO
    unread = []
    for ef in sorted(PO.EFFECTS):
        blob = recs_of(ef)[0]
        before = {p.name for p in RP.scenery_surface(blob, ef, channels=RP.DISPLACED_CHANNELS)[0]}
        unread += ["ef%03d %s" % (ef, p.name) for p in RP.scenery_surface(blob, ef, channels=RP.EDIT_CHANNELS)[0]
                   if p.name not in before and not PCP.drawn(ef, p)]
    chk("the pages `so-part` added that no draw of any roll reads", unread, PIN["unread"])
    for vehicle, keys in PIN["unread_ladders"].items():
        rep = json.loads(_need(root / vehicle / "prerun-all-unkeyed" / "unkeyed.json").read_text(encoding="utf-8"))
        chk("...%s: the keys the build named, in order, before an edit there built" % vehicle,
            (rep["stated"], rep["verdict"]), (keys, "BUILDS-WITH-%d-KEY(S)" % len(keys)))


GATES = [
    ("O0", "THE INSTRUMENT -- the pinned plugin, the cast's request", o0_instrument),
    ("O1", "THE POPULATION -- the multi-part records, through the kit's reader", o1_population),
    ("O2", "THE CONTROLS -- the edits moved the binding and nothing else", o2_controls),
    ("O3", "THE FIRST ARRAY -- part byte j draws with entry j", o3_first_array),
    ("O4", "THE SECOND ARRAY -- and takes second pair j", o4_second_array),
    ("O5", "THE STOCK BYTES -- identity explains every primitive of the shipped models", o5_stock_bytes),
    ("O6", "THE FALSIFIER -- a wrong world and a wrong reading must fail", o6_falsifier),
    ("O7", "THE GAME -- the archived in-game logs, row by row and frame by frame", o7_game),
    ("O8", "THE KIT SPENDS IT AT ONE SCOPE -- the table is the run's, the frozen scopes cannot see it",
     o8_kit_spends_it_once),
    ("O9", "THE PROMOTION, DERIVED TWICE -- two joins, and the scopes that must not have moved",
     o9_derived_twice),
    ("O10", "THE CAST -- one multi-part picture, painted through the kit and cast in game", o10_cast),
    ("O11", "THREE MORE CASTS, AND TWO NOT MADE -- Odin, Ramuh, the Tent; the two-depth and never-read pages",
     o11_more_casts),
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

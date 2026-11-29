"""The order of the ``so`` record's arrays -- a cache of a measurement, and the one place it is spent.

A container's ``so`` record carries two arrays of P entries: P ``(tpage, CLUT)`` pairs, then P second
pairs (a texel displacement, u then v).  Both are "selected by the primitive's part byte", which
states an arity and an ORDER.  The kit measured the arity twice (W6b-3) and shipped the order as
unmeasured until 2026-11-29, when it was measured by intervention through the effect plugin, headless
(``studies/custom-summons/tier-w/SO-ORDER.md``; gates ``so_order_gates.py``):

* **THE ORDER IS IDENTITY.**  A face whose part byte is k is drawn with entry k of the first array and
  takes second pair k.  Every entry of every multi-part record was given a sentinel CLUT word and
  every part byte of a model forced to j: 286 of the 287 slots of the 117 records the plugin draws
  read entry j, none read any other.  The shipped part bytes agree (654,534 primitives tied back to
  their model's faces), a mirrored-label world fails the same check on 117 of 117 records, and the
  archived in-game probe logs hold it on three containers (999 rows).
* **THE PLUGIN'S TABLE ENDS AT SIX ENTRIES** (:data:`TABLE_ENTRIES`).  One record in the corpus has a
  seventh; faces with part byte 6 draw with no entry of the record.  An entry at index 6 or above is
  therefore never a reader -- and never a BINDING: :func:`ff9mapkit.summons.reskin.attribution` files
  it apart at every scope (``reskin.SO_TABLE_ENTRIES`` is this module's value).
* **ONE DRAW PATH APPLIES NO U HALF.**  On three records (one skinned model in three containers) the
  second pair's v half is applied and its u half is not, at any size.  ``halves == "v"`` on those rows.

WHAT THIS MODULE HOLDS is the measurement's reach, not a rule: :data:`MEASURED` lists the records the
plugin run DREW, by effect and record offset.  Nine multi-part records are never drawn (as a player
casts, as an enemy casts, or from another roll of the dice); they are not here, and neither is any
record of a container this table has never seen.  ``effect is None`` reaches nothing.  *A measured
law is spent where it was measured.*

WHERE THE ORDER IS SPENT: :func:`ff9mapkit.summons.repaint.part_models`, the ``"so-part"`` channel of
the edit surface (:data:`ff9mapkit.summons.repaint.EDIT_CHANNELS`).  Nowhere else: the census and
licensed scopes, channel A's page-granular read of the same array, and
:attr:`ff9mapkit.summons.reskin.Binding.mover` all still treat a multi-part record's entries as a SET.
The table's END is a different finding and is spent wider, on purpose: an entry no part byte reaches is
not a member of that set at any scope.

Ids, offsets and counts only -- no stock byte.  The table is re-derived row for row by
``so_order_gates.py`` from the run's own output; never hand-edit a row (``so_order.py table`` prints
them).
"""
from __future__ import annotations

from typing import Dict, NamedTuple, Optional, Tuple

__all__ = ["TABLE_ENTRIES", "Row", "MEASURED", "EFFECTS", "row", "reaches", "pair", "unmodelled",
           "ORDER_MEASURED", "N_RECORDS", "N_SLOTS", "N_V_ONLY", "N_PAST_TABLE"]

#: the plugin's per-model binding table: part bytes 0..5 index the record's arrays, part byte 6 reads
#: past it (measured on ef130 record 0x29cf8, the corpus's only seven-entry record; the creature
#: package's own header carries six parts too).
TABLE_ENTRIES = 6


class Row(NamedTuple):
    """One multi-part record the order measurement drew."""
    effect: int
    record_at: int
    entries: int
    #: which halves of second pair k the draw applies: ``"uv"`` both, ``"v"`` the v half alone.
    halves: str


# 117 rows -- (effect, record offset, entries, halves); `py so_order.py table`
_ROWS: Tuple[Tuple[int, int, int, str], ...] = (
    (58, 0x9058, 2, 'uv'), (58, 0x9634, 2, 'uv'), (58, 0x9afc, 2, 'uv'), (58, 0x9ee8, 2, 'uv'),
    (58, 0xa31c, 2, 'uv'), (58, 0xaa34, 2, 'uv'), (58, 0xaeb4, 2, 'uv'), (58, 0xb3c8, 2, 'uv'),
    (58, 0xb848, 2, 'uv'), (94, 0x1ba58, 2, 'v'), (94, 0x1fe64, 2, 'uv'), (130, 0x29cf8, 7, 'uv'),
    (154, 0x1b704, 2, 'v'), (155, 0x22bf0, 2, 'uv'), (179, 0x9cb8c, 2, 'uv'), (179, 0xa0810, 3, 'uv'),
    (179, 0xae1ac, 2, 'uv'), (184, 0x7b2c8, 2, 'uv'), (186, 0x2b838, 2, 'uv'), (186, 0x2cd9c, 2, 'uv'),
    (186, 0x2e370, 2, 'uv'), (186, 0x8d6f8, 2, 'uv'), (210, 0x37598, 2, 'uv'), (210, 0x376f8, 2, 'uv'),
    (210, 0x37964, 2, 'uv'), (210, 0x37b84, 2, 'uv'), (210, 0x37f2c, 2, 'uv'), (210, 0x38238, 2, 'uv'),
    (210, 0x80b00, 2, 'uv'), (210, 0x83c7c, 3, 'uv'), (210, 0x8b0f0, 4, 'uv'), (226, 0x97b7c, 2, 'uv'),
    (226, 0x98bc8, 2, 'uv'), (226, 0x9c398, 2, 'uv'), (237, 0x1b008, 2, 'v'), (237, 0x1df38, 2, 'uv'),
    (261, 0x2bf3c, 2, 'uv'), (261, 0x2d570, 2, 'uv'), (261, 0x312cc, 2, 'uv'), (261, 0x316a8, 2, 'uv'),
    (261, 0x31a80, 2, 'uv'), (261, 0x31e6c, 2, 'uv'), (261, 0x322c8, 2, 'uv'), (276, 0x77060, 3, 'uv'),
    (290, 0x1102c, 2, 'uv'), (296, 0x2b5cc, 2, 'uv'), (300, 0x9058, 2, 'uv'), (300, 0x9634, 2, 'uv'),
    (300, 0x9afc, 2, 'uv'), (300, 0x9ee8, 2, 'uv'), (300, 0xa31c, 2, 'uv'), (300, 0xaa34, 2, 'uv'),
    (300, 0xaeb4, 2, 'uv'), (300, 0xb3c8, 2, 'uv'), (300, 0xb848, 2, 'uv'), (381, 0x73884, 2, 'uv'),
    (381, 0x73fcc, 2, 'uv'), (381, 0x7467c, 5, 'uv'), (381, 0x76374, 5, 'uv'), (381, 0x79f70, 2, 'uv'),
    (381, 0x7c6bc, 2, 'uv'), (381, 0x7c8d8, 2, 'uv'), (381, 0x81b30, 3, 'uv'), (381, 0x85e58, 3, 'uv'),
    (381, 0x870a0, 3, 'uv'), (382, 0x9944, 2, 'uv'), (387, 0x29bc4, 2, 'uv'), (390, 0x909c, 2, 'uv'),
    (390, 0x9488, 2, 'uv'), (390, 0x9a78, 2, 'uv'), (390, 0x9f40, 2, 'uv'), (390, 0xa408, 2, 'uv'),
    (390, 0xa83c, 2, 'uv'), (390, 0xaf54, 2, 'uv'), (390, 0xb3d4, 2, 'uv'), (390, 0xb8e8, 2, 'uv'),
    (390, 0xbd68, 2, 'uv'), (415, 0x1f83c, 2, 'uv'), (415, 0x20da0, 2, 'uv'), (415, 0x22374, 2, 'uv'),
    (424, 0x2f9a4, 2, 'uv'), (431, 0x43018, 2, 'uv'), (431, 0x46438, 5, 'uv'), (431, 0x49870, 5, 'uv'),
    (431, 0x4cca8, 6, 'uv'), (431, 0x500e8, 2, 'uv'), (432, 0x42824, 4, 'uv'), (432, 0x45c54, 2, 'uv'),
    (432, 0x49074, 2, 'uv'), (432, 0x4c494, 4, 'uv'), (432, 0x4f8c4, 4, 'uv'), (432, 0x52cf4, 2, 'uv'),
    (432, 0x56114, 2, 'uv'), (432, 0x59534, 2, 'uv'), (438, 0x42020, 2, 'uv'), (438, 0x493ac, 2, 'uv'),
    (438, 0x4cd20, 2, 'uv'), (438, 0x5070c, 2, 'uv'), (438, 0x54124, 2, 'uv'), (439, 0x42024, 4, 'uv'),
    (439, 0x45a48, 5, 'uv'), (439, 0x49430, 5, 'uv'), (439, 0x4ce5c, 4, 'uv'), (439, 0x508cc, 3, 'uv'),
    (439, 0x54238, 5, 'uv'), (439, 0x57c74, 5, 'uv'), (439, 0x5b6a8, 3, 'uv'), (490, 0x2ccb0, 2, 'uv'),
    (490, 0x2e9ec, 2, 'uv'), (490, 0x30a48, 2, 'uv'), (490, 0x328dc, 2, 'uv'), (508, 0x35604, 2, 'uv'),
    (508, 0x35764, 2, 'uv'), (508, 0x359d0, 2, 'uv'), (508, 0x35bf0, 2, 'uv'), (508, 0x35f98, 2, 'uv'),
    (508, 0x362a4, 2, 'uv'),
)

#: ``{(effect, record offset): Row}`` -- every multi-part record the order was measured on.
MEASURED: Dict[Tuple[int, int], Row] = {(r[0], r[1]): Row(*r) for r in _ROWS}

#: the effects that hold a measured record: the only containers the ``"so-part"`` join looks at
EFFECTS = frozenset(e for e, _at in MEASURED)

#: the measurement's own totals, asserted so a row dropped or doubled in an edit fails at import
N_RECORDS = 117
#: array entries of those records, the ones past the plugin's table included
N_SLOTS = 287
#: records whose draw applies the v half alone
N_V_ONLY = 3
#: entries at index :data:`TABLE_ENTRIES` or above, which no part byte reaches
N_PAST_TABLE = 1

assert len(_ROWS) == len(MEASURED) == N_RECORDS, (len(_ROWS), len(MEASURED))
assert sum(r.entries for r in MEASURED.values()) == N_SLOTS
assert sum(1 for r in MEASURED.values() if r.halves == "v") == N_V_ONLY
assert all(r.halves in ("uv", "v") for r in MEASURED.values())
assert sum(max(0, r.entries - TABLE_ENTRIES) for r in MEASURED.values()) == N_PAST_TABLE
assert tuple(sorted(_ROWS)) == _ROWS, "rows are kept sorted, as `so_order.py table` prints them"

#: ★ THE ORDER, AS MEASURED, carried as a constant because a caveat that travels separately from the
#: number is a caveat nobody reads.  Quoted where a page rests on a multi-part reader.
ORDER_MEASURED = (
    "THE ORDER IS MEASURED: a face whose part byte is k is drawn with entry k of its `so` record's "
    "array and takes second pair k.  Measured 2026-11-29 by intervention through the effect plugin "
    "-- a sentinel CLUT word on every entry, then every part byte of a model forced to j -- on %d of "
    "the corpus's 126 multi-part records: 286 of their 287 entries read identity, none read any "
    "other order, and the one left over lies past the plugin's %d-entry table.  The archived "
    "in-game probe logs hold it on three containers.  It is a statement about which bytes a face is "
    "SUBMITTED with: a BINDING is not a DRAW, and whether a pixel of that face reaches the screen is "
    "the draw census's question.  It is spent only on the records that measurement drew"
    % (N_RECORDS, TABLE_ENTRIES))


def row(effect: Optional[int], record_at: int) -> Optional[Row]:
    """The measured record at ``record_at`` of ``effect``, or ``None``: not drawn by the measurement,
    not a multi-part record, or a container the caller did not name."""
    if effect is None:
        return None
    return MEASURED.get((int(effect), int(record_at)))


def reaches(effect: Optional[int], binding) -> bool:
    """Is ``binding`` an entry the part byte is MEASURED to select?

    True only on a measured record's entry inside the plugin's table.  An entry at index
    :data:`TABLE_ENTRIES` or above is drawn with by nothing, so it is no reader either.
    """
    r = row(effect, binding.record_at)
    return r is not None and binding.slot < min(r.entries, TABLE_ENTRIES)


def pair(effect: Optional[int], binding) -> Optional[Tuple[int, int]]:
    """The second pair the plugin applies to the faces whose part byte is this binding's entry --
    or ``None`` where :func:`reaches` is false.

    ★ **THIS IS THE ONE SITE THAT READS A RECORD'S ARRAY BY ENTRY INDEX.**  ``second_pairs[slot]`` is
    the order clause itself, and it is taken here, behind the measured table, and nowhere else in the
    kit (``w6b3i_gates`` I8 scans for exactly this subscript and adjudicates this one).  On a
    ``halves == "v"`` record the u half is not applied, so it is not returned.
    """
    if not reaches(effect, binding):
        return None
    a, b = binding.second_pairs[binding.slot]
    r = row(effect, binding.record_at)
    return (a, b) if r.halves == "uv" else (0, b)


def unmodelled(blob: bytes, effect: Optional[int]) -> Tuple[int, int]:
    """``(multi-part records, non-zero second pairs)`` the ``"so-part"`` join does NOT model in this
    container: every entry of a record the measurement did not draw, and any entry past the table.

    The twin of :func:`ff9mapkit.summons.repaint.novel_displacement_reach` for a scope that consults
    ``"so-part"`` -- so a disclosure can still say *no reader this kit can attribute*, with the count
    of what it leaves out, rather than *nothing*.
    """
    from . import container as EC                                # local: reskin imports this module's
    from . import reskin as RS                                   # sibling, never the reverse at import
    mp = EC.creature_package(blob)
    creature = mp.geom_offset if mp is not None else None
    recs = pairs = 0
    for g in EC.scan_geom(blob):
        if creature is not None and g.base == creature:
            continue
        rec = RS.so_record(blob, g.base)
        if rec is None or rec["witness"] != RS.WITNESS_NOVEL:
            continue
        r = row(effect, rec["at"])
        reach = 0 if r is None else min(r.entries, TABLE_ENTRIES)
        left = [p for k, p in enumerate(rec["second"]) if k >= reach]
        if r is None or left:
            recs += 1
            pairs += sum(1 for (a, b) in left if a or b)
    return recs, pairs

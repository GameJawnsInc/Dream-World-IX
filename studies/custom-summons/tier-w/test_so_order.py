"""The order instrument on cases it could get wrong -- no plugin, no corpus, no install.

`so_order.py` edits a container and reads which entry each primitive was drawn with; `so_order_logs.py`
reads a probe log's bounds against a model's faces.  Each rule is fed the case that should flip it.
"""
from __future__ import annotations

import os
import struct
import sys

import numpy as np
import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

import so_order as SO                                            # noqa: E402
import so_order_logs as SL                                       # noqa: E402


def _record(P: int, parts, second, at: int = 16, n_faces: int = 4):
    """A bare ``so`` record in a zeroed blob, with ``n_faces`` one-byte part fields after it."""
    blob = bytearray(at + 8 + 8 * P + n_faces)
    struct.pack_into("<HHHH", blob, at, 0x6F73, 1, 8 + 8 * P, 8 + 4 * P)
    for k, (tp, cw) in enumerate(parts):
        struct.pack_into("<HH", blob, at + 8 + 4 * k, tp, cw)
    for k, (a, b) in enumerate(second):
        struct.pack_into("<HH", blob, at + 8 + 4 * P + 4 * k, a, b)
    faces = []
    for i in range(n_faces):
        off = at + 8 + 8 * P + i
        blob[off] = i % P
        faces.append(SO.Face(off, 0x24, i % P, (10 * i, 1, 10 * i + 5, 1, 10 * i, 9)))
    return bytes(blob), SO.Rec(1, at + 8 + 8 * P, at, 2, P, list(parts), list(second), faces)


def _pairs(blob: bytes, rec: SO.Rec):
    P = rec.P
    first = [struct.unpack_from("<HH", blob, rec.at + 8 + 4 * k) for k in range(P)]
    second = [struct.unpack_from("<HH", blob, rec.at + 8 + 4 * P + 4 * k) for k in range(P)]
    return first, second


def test_sentinels_replace_the_clut_word_only_and_are_one_per_entry():
    blob, rec = _record(3, [(0x97, 0x3E00), (0x9B, 0x3DC0), (0x19, 0x3D05)], [(0x80, 0), (0, 0), (0, 0x80)])
    out, sent, back = SO.edit(blob, [rec])
    first, second = _pairs(out, rec)
    assert [tp for tp, _ in first] == [0x97, 0x9B, 0x19], "the tpage is left alone"
    assert second == [(0x80, 0), (0, 0), (0, 0x80)], "the second array is left alone"
    words = [cw for _tp, cw in first]
    assert len(set(words)) == 3 and all(SO.clut_y(w) >= SO.SENTINEL_Y0 for w in words)
    assert [sent[w] for w in words] == [(0, 0), (0, 1), (0, 2)], "file slot k carries entry k's label"
    assert [back[w] for w in words] == [0x3E00, 0x3DC0, 0x3D05], "and the map back is the stock word"
    assert [out[f.part_off] for f in rec.faces] == [0, 1, 2, 0], "no part byte moved"


def test_forcing_sets_every_part_byte_and_only_where_the_record_has_that_entry():
    blob, r2 = _record(2, [(1, 2), (3, 4)], [(0, 0), (0, 0)])
    out, _s, _b = SO.edit(blob, [r2], force=1)
    assert [out[f.part_off] for f in r2.faces] == [1, 1, 1, 1]
    out, _s, _b = SO.edit(blob, [r2], force=2)
    assert [out[f.part_off] for f in r2.faces] == [0, 1, 0, 1], "a record with no entry 2 is left as stock"


def test_the_second_array_is_zeroed_or_marked_with_a_pair_of_its_own_per_entry():
    blob, rec = _record(3, [(1, 2), (3, 4), (5, 6)], [(0x80, 0), (0, 0), (0, 0x80)])
    assert _pairs(SO.edit(blob, [rec], second="zero")[0], rec)[1] == [(0, 0)] * 3
    marks = _pairs(SO.edit(blob, [rec], second="mark")[0], rec)[1]
    assert marks == [SO.mark_pair(0), SO.mark_pair(1), SO.mark_pair(2)] and len(set(marks)) == 3
    assert len({m[0] for m in marks}) == 3 and len({m[1] for m in marks}) == 3, "u and v each name the entry"


def test_the_wrong_world_writes_every_label_at_the_mirrored_slot():
    blob, rec = _record(3, [(1, 2), (3, 4), (5, 6)], [(0, 0)] * 3)
    out, sent, _b = SO.edit(blob, [rec], second="mark", mirror=True)
    first, second = _pairs(out, rec)
    assert [sent[cw][1] for _tp, cw in first] == [2, 1, 0], "file slot k holds entry P-1-k's label"
    assert second == [SO.mark_pair(2), SO.mark_pair(1), SO.mark_pair(0)]


def test_two_records_never_share_a_sentinel():
    blob, a = _record(2, [(1, 2), (3, 4)], [(0, 0)] * 2, at=16)
    blob2, b = _record(2, [(1, 2), (3, 4)], [(0, 0)] * 2, at=16)
    b.at += 64
    big = blob + bytes(64) + blob2[16:]
    _out, sent, _back = SO.edit(big, [a, b])
    assert sorted(sent.values()) == [(0, 0), (0, 1), (1, 0), (1, 1)] and len(sent) == 4


def _rows(rec: SO.Rec, sent_of, draw):
    """Emitted rows: ``draw`` is [(face index, entry whose sentinel it carries)]."""
    words = {k: w for w, k in sent_of.items()}
    out = []
    for fi, k in draw:
        f = rec.faces[fi]
        a, b = rec.second[k]
        uv = []
        for c in range(3):
            uv += [(f.uv[2 * c] + a) & 0xFF, (f.uv[2 * c + 1] + b) & 0xFF]
        out.append((1, f.code, rec.parts[k][0], words[k]) + tuple(uv) + (0, 0))
    return np.asarray(out, np.int32).reshape(-1, 12)


def test_the_stock_tie_tells_identity_from_the_reversed_reading():
    blob, rec = _record(2, [(0x97, 1), (0x9B, 2)], [(0x80, 0), (0, 0)])
    sent_of = {900: 0, 901: 1}
    # the plugin as measured: a face with part byte k is drawn with entry k
    arr = _rows(rec, sent_of, [(i, f.part) for i, f in enumerate(rec.faces)])
    t = SO.stock_tie(rec, arr, sent_of)
    assert (t["prims"], t["identity"], t["reversed"], t["unmatched"]) == (4, 4, 0, 0)
    assert t["readings_tying_identity"] == 0 and t["deciding"] == 4
    # a plugin that read the array backwards: the same check must score identity 0
    arr = _rows(rec, sent_of, [(i, 1 - f.part) for i, f in enumerate(rec.faces)])
    t = SO.stock_tie(rec, arr, sent_of)
    assert (t["identity"], t["reversed"]) == (0, 4), "the tie can fail, and names the reading that holds"


def test_the_stock_tie_does_not_decide_where_two_parts_share_their_faces():
    blob, rec = _record(2, [(0x97, 1), (0x9B, 2)], [(0, 0), (0, 0)])
    for f in rec.faces:
        f.uv = (1, 1, 5, 1, 1, 9)                                # every face of both parts: the same corners
    sent_of = {900: 0, 901: 1}
    arr = _rows(rec, sent_of, [(i, f.part) for i, f in enumerate(rec.faces)])
    t = SO.stock_tie(rec, arr, sent_of)
    assert t["identity"] == t["reversed"] == 4 and t["deciding"] == 0 and t["readings_tying_identity"] == 1


def test_the_box_test_needs_faces_inside_the_bound_that_reach_all_four_edges():
    faces = [SO.Face(0, 0x24, 0, (64, 1, 94, 1, 64, 37)), SO.Face(0, 0x24, 0, (70, 10, 80, 10, 70, 30))]
    assert SL._box_fit(faces, (64, 94, 1, 37)) == (True, 2)
    assert SL._box_fit(faces, (70, 80, 10, 30)) == (True, 1), "a part of the model can be the whole draw"
    assert SL._box_fit(faces, (64, 94, 1, 36))[0] is False, "one line short: no face reaches that edge"
    assert SL._box_fit(faces, (65, 94, 1, 37))[0] is False
    assert SL._box_fit(faces, (200, 100, 1, 37)) == (False, 0), "a bound that wrapped is no bound"


def test_the_box_test_is_blind_where_two_parts_fill_the_same_rectangle_and_says_so():
    """ef186 record 0x2cd9c's shape (`SO-ORDER.md` section 14.4): two parts whose faces span the same
    stored u,v box.  Whatever row one part fits the other fits, so the record must be named as a twin
    -- and a record whose parts differ by one texel must not be."""
    lo, hi = 11, 113                                # a made-up rectangle, u and v alike
    a = [SO.Face(0, 0x24, 0, (lo, lo, hi, lo, lo, hi)), SO.Face(0, 0x24, 0, (lo + 4, 29, 61, 29, lo + 4, 47))]
    b = [SO.Face(0, 0x24, 1, (lo, lo, hi, hi, lo, hi))]
    assert SL.box_twins({0: a, 1: b}) == [(0, 1)]
    box = (lo, hi, lo, hi)
    assert SL._box_fit(a, box)[0] and SL._box_fit(b, box)[0], "both parts fit the row: the test is blind"
    c = [SO.Face(0, 0x24, 1, (lo, lo, hi - 1, hi, lo, hi))]
    assert SL.box_twins({0: a, 1: c}) == [], "one texel narrower: the box tells them apart"
    assert SL._box_fit(c, box)[0] is False
    assert SL.box_twins({0: a, 1: b, 2: c}) == [(0, 1)]
    assert SL.box_twins({0: a, 1: []}) == [], "a part with no face is no twin"


def test_the_readings_scored_are_every_permutation_and_both_second_pair_rules():
    r2 = SL.readings(2)
    assert ((0, 1), "entry") in r2 and ((1, 0), "entry") in r2 and ((1, 0), "part") in r2
    assert ((0, 1), "part") not in r2, "under identity the two rules are one reading"
    assert len(SL.readings(3)) == 6 + 5


def test_sentinel_rows_are_below_every_declared_palette():
    assert SO.clut_y(SO.sentinel_word(0)) == SO.SENTINEL_Y0
    assert len({SO.sentinel_word(n) for n in range(300)}) == 300
    with pytest.raises(AssertionError):
        SO.sentinel_word(SO.SENTINEL_PER_ROW * (512 - SO.SENTINEL_Y0))

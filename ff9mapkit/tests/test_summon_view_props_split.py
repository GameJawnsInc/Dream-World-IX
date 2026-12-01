"""THE SPLIT LAW (``ff9mapkit.summons.view.props.heads`` / ``pre_packets``), on synthetic arena layouts
(``tests/_props_synth.arena_cast``): the creature excluded by reference, link heads, strict scan heads, the
multi-bone candidates, and each head's window -- R5b's CI 1 (the split layout) and CI 2 (links: a link outside
every gap is ignored; a stale link onto another draw's block joins that head -- its overruling is the
identification's). No game byte, no DLL."""
from __future__ import annotations

import math

import pytest

from ff9mapkit.summons.view import props as P
from tests import _props_synth as PS

ONE = 4096
IDENT = PS.IDENT
FAN_VERTS = [(0, 0, 0), (900, 0, 0), (0, 900, 0), (-900, 0, 0)]
FAN_FACES = [("FT3", (0, 1, 2), False), ("FT3", (0, 2, 3), False)]
NB = 3                                          # the synthetic creature's bones


def M(t=(100, -200, 3000), r9=IDENT):
    """A matrix item's (rotation words, translation)."""
    return (tuple(r9), tuple(t))


def pk(k: int) -> bytes:
    """A distinct returned FT4 packet (code 0x2C), its corners keyed by ``k``."""
    x, y = 10 + 3 * k, 20 + 2 * k
    return PS.packet(0x2C, [(x, y), (x + 9, y), (x, y + 9), (x + 9, y + 9)])


def _world(bones: int = 1):
    """A container holding the fan (one bone) and a three-bone GEOM, and the in-memory records of both."""
    tri = PS.geom_block([(FAN_VERTS, FAN_FACES, [2, 1, 1])], bones=3)
    blob, (fan, three) = PS.container([(2, [PS.geom_block([(FAN_VERTS, FAN_FACES)]), tri])])
    return blob, [PS.record(blob, fan, enc=PS.enc_of(blob, fan)), PS.record(blob, three, enc=PS.enc_of(blob, three))]


def _cap(layout, **kw):
    blob, recs = _world()
    return PS.arena_cast(blob, recs, layout, **kw)


def _split(cap, row=1, nb=NB, joins=None):
    joins = P.join_records(cap) if joins is None else joins
    hs = P.heads(cap, row, joins, nb)
    return hs, P.pre_packets(cap, row, hs)


def _prims(cap, row=1):
    return [i for i, (r, _otz, _body) in enumerate(cap.prims) if r == row]


def _shape(hs):
    return [(h.kind, h.off, h.end, len(h.window), len(h.slots)) for h in hs]


def _partition(cap, hs, pre, row=1):
    got = sorted(list(pre) + [i for h in hs for i in h.window])
    assert got == _prims(cap, row)                     # every packet in exactly one window, or pre


# ================================================================ CI 1: the split layout
def test_the_split_layout_gives_each_draw_its_head_and_window():
    """[the creature by reference][its packets][separator + link matrix][packets][separator + matrix + E1
    tail][packets][separator + a last matrix, nothing after it]: four heads -- the creature, the link, a scan,
    the empty tail -- each window running from its block's end to the next head, across the E1 tail."""
    layout = {1: [{"creature": True}, {"packets": [pk(0), pk(1)]},
                  {"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, 0)]}, {"packets": [pk(2), pk(3), pk(4)]},
                  {"gap": PS.SEPARATOR}, {"matrix": M((5, 6, 7))}, {"gap": PS.E1_TAIL},
                  {"packets": [pk(5), pk(6)]},
                  {"gap": PS.SEPARATOR}, {"matrix": M((9, 9, 9))}]}
    cap = _cap(layout, nb=NB)
    hs, pre = _split(cap)
    c = 32 * NB                                      # the creature's block: [0, 96)
    p = [4 + len(pk(0))] * 7                         # every packet spans its tag and body
    link = c + 2 * p[0] + 8
    scan = link + 32 + 3 * p[0] + 8
    tail = scan + 32 + 8 + 2 * p[0] + 8
    assert _shape(hs) == [("creature", 0, c, 2, 0), ("link", link, link + 32, 3, 1), ("scan", scan, scan + 32, 2, 0),
                          ("scan", tail, tail + 32, 0, 0)]
    ids = _prims(cap)
    assert [h.window for h in hs] == [tuple(ids[0:2]), tuple(ids[2:5]), tuple(ids[5:7]), ()]
    assert pre == ()
    _partition(cap, hs, pre)
    assert len(hs[0].block) == NB and hs[0].slots == ()          # the creature's block, as read
    assert hs[1].block == ((*IDENT, 100, -200, 3000),) and cap.effslots[hs[1].slots[0]]["slot"] == 4
    assert hs[2].block == ((*IDENT, 5, 6, 7),) and hs[3].block == ((*IDENT, 9, 9, 9),)
    assert all(h.alts == () and h.row == 1 for h in hs)


def test_the_arena_index_spans_each_packet_over_its_tag_and_body():
    """Gaps and packets tile the arena: a packet spans its 4-byte tag and its body, and the bytes after it are
    the next packet's or a gap's."""
    layout = {1: [{"gap": PS.SEPARATOR}, {"matrix": M()}, {"packets": [pk(0), PS.packet(0x24, [(1, 2)] * 3)]},
                  {"gap": PS.E1_TAIL}, {"packets": [pk(1)]}]}
    cap = _cap(layout)
    ar = P.Arena(cap)
    spans = [(off, end) for off, end, _i in ar.packets[1]] + [(off, off + len(d)) for off, d in ar.gaps[1]]
    spans.sort()
    assert spans[0][0] == 0 and spans[-1][1] == cap.arena[1]["cursor"]
    assert all(a[1] == b[0] for a, b in zip(spans, spans[1:]))


def test_a_packet_whose_offset_was_not_read_lies_in_no_window():
    cap = _cap({1: [{"gap": PS.SEPARATOR}, {"matrix": M()}, {"packets": [pk(0), pk(1)]}]})
    first = _prims(cap)[0]
    cap.prim_off[first] = -1
    hs, pre = _split(cap)
    assert hs[0].window == (first + 1,) and pre == () and P.Arena(cap).unread == 1


def test_of_two_overlapping_strict_windows_the_later_is_the_head():
    """A draw's matrix ends its gap; the bytes before it can read as a strict window too (zero filler before
    an axis-aligned matrix shifts into one 8 bytes early). The scan runs from the gap's end back, so the
    later window -- the draw's -- is the head (Ark: 106 draws identify only through it)."""
    gap = bytes(8) + PS.matrix_bytes(IDENT, (40, 50, 3000))
    assert P.strict(P._MATRIX.unpack_from(gap, 0)) and P.strict(P._MATRIX.unpack_from(gap, 8))
    cap = _cap({1: [{"gap": gap}, {"packets": [pk(0)]}]})
    hs, _pre = _split(cap)
    assert [(h.kind, h.off, h.block) for h in hs] == [("scan", 8, ((*IDENT, 40, 50, 3000),))]


def test_a_packet_at_the_arena_start_is_pre():
    """A packet exactly at offset 0 is a packet like any other: nothing precedes it, so it is ``pre``."""
    cap = _cap({1: [{"packets": [pk(0)]}, {"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, 0)]},
                    {"packets": [pk(1), pk(2)]}]})
    assert cap.prim_off[0] == 0
    hs, pre = _split(cap)
    ids = _prims(cap)
    assert _shape(hs) == [("link", 4 + len(pk(0)) + 8, 4 + len(pk(0)) + 40, 2, 1)]
    assert pre == (ids[0],) and hs[0].window == tuple(ids[1:])


@pytest.mark.parametrize("linked", [False, True])
def test_a_junk_translation_does_not_split_a_draw(linked):
    """A 32-byte window whose translation reaches 2^24 -- the unreturned packet words a stale slot pointer can
    land on -- is no draw's matrix: as a scan candidate or as a slot's link, it leaves the draw before it
    whole. One unit less, it splits (the bound is ``T_MAX``, exactly)."""
    def layout(t):
        junk = {"matrix": M(t), "slots": [(7, 0)] if linked else []}
        return {1: [{"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, 0)]}, {"packets": [pk(0), pk(1)]},
                    {"gap": PS.E1_TAIL}, junk, {"packets": [pk(2), pk(3)]}]}
    cap = _cap(layout((P.T_MAX, 0, 0)))
    hs, pre = _split(cap)
    assert _shape(hs) == [("link", 8, 40, 4, 1)] and pre == ()
    cap = _cap(layout((0, 1 - P.T_MAX, 0)))
    hs, _pre = _split(cap)
    assert [(h.kind, len(h.window)) for h in hs] == [("link", 2), ("link" if linked else "scan", 2)]


def test_an_empty_arena_has_no_heads():
    cap = _cap({1: [{"packets": [pk(0)]}]})
    assert cap.arena[2]["cursor"] == 0
    hs, pre = _split(cap, row=2)
    assert hs == [] and pre == ()
    hs, pre = _split(cap, row=1)                     # packets but no gap: no draw block, every packet pre
    assert hs == [] and pre == tuple(_prims(cap))


# ================================================================ the creature, by reference
@pytest.mark.parametrize("drawn", [True, False])
def test_the_creature_block_in_a_gap_is_excluded_whether_or_not_the_drawn_gate_says_drawn(drawn):
    """The creature's block lying in one of the row's gaps is the creature's -- the drawn gate's counter can
    miss a same-address redraw (Ark row 1377) -- so its well-formed bones are never scan heads and nothing
    splits its window. Without the creature (``nb`` None) its bones ARE scan heads: the exclusion is what
    stops them."""
    from ff9mapkit.summons.view import creature as CR
    layout = {1: [{"creature": True, "drawn": drawn}, {"packets": [pk(0), pk(1)]},
                  {"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, 0)]}, {"packets": [pk(2)]}]}
    cap = _cap(layout, nb=NB)
    assert CR.drawn_at(cap, 1) is drawn
    hs, _pre = _split(cap)
    assert [(h.kind, len(h.window)) for h in hs] == [("creature", 2), ("link", 1)]
    one_bone = [P.join_records(cap)[0], None]       # no three-bone record: no candidate gathers the bones
    hs, _pre = _split(cap, nb=None, joins=one_bone)
    assert [(h.kind, h.off, len(h.window)) for h in hs] == [("scan", 0, 0), ("scan", 32, 0), ("scan", 64, 2),
                                                            ("link", 96 + 2 * (4 + len(pk(0))) + 8, 1)]


def test_a_creature_block_its_gap_cannot_hold_is_not_the_creatures():
    """A creature pointer whose block runs past its gap is the other arena half's: no creature head; the
    matrices that are there split like any other."""
    cap = _cap({1: [{"creature": True, "laid": NB - 1}, {"packets": [pk(0)]}]}, nb=NB)
    assert cap.summon[1]["arena_off"] == 0
    hs, _pre = _split(cap)
    assert [(h.kind, h.off, len(h.window)) for h in hs] == [("scan", 0, 0), ("scan", 32, 1)]


def test_a_link_inside_the_creature_block_is_no_head():
    """A slot pointing INTO the creature's block (Madeen's slots at its bones 0 and 20) is no head of its own."""
    layout = {1: [{"creature": True}, {"packets": [pk(0)]}, {"stale": (8, 0, 32)}]}
    hs, _pre = _split(_cap(layout, nb=NB))
    assert [(h.kind, h.slots, len(h.window)) for h in hs] == [("creature", (), 1)]


# ================================================================ CI 2: links
def test_a_link_outside_every_gap_is_ignored():
    """A slot's matrix offset is this row's draw only inside one of its gaps: on a packet (the other half's
    block, overwritten), or straddling a gap's end, it is no head and splits nothing."""
    base = [{"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, 0)]}, {"packets": [pk(0), pk(1), pk(2)]}]
    hs0, pre0 = _split(_cap({1: base}))
    on_packet = 40 + 4 + len(pk(0))                  # the second packet's offset
    straddle = 40 - 16                               # half in the gap, half on the first packet
    for m_off in (on_packet, straddle):
        cap = _cap({1: base + [{"stale": (9, 0, m_off)}]})
        assert [s["m_off"] for s in cap.effslots] == [8, m_off]
        hs, pre = _split(cap)
        assert _shape(hs) == _shape(hs0) == [("link", 8, 40, 3, 1)] and pre == pre0 == ()


def test_a_stale_link_onto_another_draws_block_joins_that_head():
    """Two draws, each linked, and a third slot whose pointer has not moved -- it lands on the second draw's
    block. Several slots on one offset are ONE head (at most one of them drew there): the head carries both;
    which one drew is the identification's call, by content."""
    layout = {1: [{"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, 0)]}, {"packets": [pk(0)]},
                  {"gap": PS.SEPARATOR}, {"matrix": M((1, 2, 3)), "slots": [(5, 1), (9, 0)]},
                  {"packets": [pk(1)]}]}
    cap = _cap(layout)
    hs, _pre = _split(cap)
    assert [(h.kind, len(h.window)) for h in hs] == [("link", 1), ("link", 1)]
    assert [cap.effslots[k]["slot"] for k in hs[1].slots] == [5, 9]


def test_a_second_draw_after_a_link_in_its_gap_is_a_head():
    """A link's matrix, its E1 tail, then a second draw's matrix in the same gap, its packets after: the scan
    finds the second draw (ef251 rows 377-383: 105 faces matched each), and the link's window is empty."""
    layout = {1: [{"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, 0)]}, {"gap": PS.E1_TAIL},
                  {"matrix": M((7, 7, 7))}, {"packets": [pk(0), pk(1)]}]}
    hs, _pre = _split(_cap(layout))
    assert _shape(hs) == [("link", 8, 40, 0, 1), ("scan", 48, 80, 2, 0)]


# ================================================================ the strict scan test
def _rot(yaw: float, scale=(1.0, 1.0, 1.0), shear: float = 0.0):
    """Rotation words: a yaw, per-column scales, and column 1 tilted toward column 0 by ``shear``."""
    c, s = math.cos(yaw), math.sin(yaw)
    cols = [[c, 0.0, -s], [shear * c, 1.0, -shear * s], [s, 0.0, c]]
    cols = [[v * k for v in col] for col, k in zip(cols, scale)]
    return tuple(round(cols[j][i] * ONE) for i in range(3) for j in range(3))


@pytest.mark.parametrize("r9, t, ok", [
    (_rot(0.3), (1, 2, 3), True),
    (_rot(0.3, (1, -1, 1)), (1, 2, 3), True),                     # a mirror: one negative axis
    (_rot(0.3, (2.5, 0.0, 2.5)), (1, 2, 3), True),                # a flattened axis (ef227's rings)
    (_rot(0.3, (0.0, 0.0, 3.0)), (1, 2, 3), False),               # one live column
    (_rot(0.3, (7.9, 7.9, 7.9)), (1, 2, 3), True),                # as large as s16 words hold
    (_rot(0.3, (16.5, 1.0, 1.0)), (1, 2, 3), False),              # past NORM_MAX (words beyond s16: a guard)
    (_rot(0.3, (0.012, 0.0, 0.0)), (1, 2, 3), False),
    (_rot(0.3, shear=0.015), (1, 2, 3), True),                    # within ORTHO (the placed worst: 0.0111)
    (_rot(0.3, shear=0.03), (1, 2, 3), False),
    (_rot(0.3), (0, 0, P.T_MAX - 1), True),
    (_rot(0.3), (0, 0, -P.T_MAX), False),
])
def test_the_strict_matrix_test(r9, t, ok):
    assert P.strict(tuple(r9) + tuple(t)) is ok
    assert P.relaxed(tuple(r9) + tuple(t)) is (abs(t[2]) < P.T_MAX)


def test_the_strict_test_reads_its_constants(monkeypatch):
    """The bounds are the module's (the S4 mutation sweep relaxes them by name)."""
    m = _rot(0.3, shear=0.03) + (1, 2, 3)
    assert not P.strict(m)
    monkeypatch.setattr(P, "ORTHO", 0.1)
    assert P.strict(m)


def test_a_non_orthogonal_window_in_a_gap_is_no_scan_head_but_a_link_may_be():
    """Scanning wants the strict test; a link needs only a translation under ``T_MAX`` (its sheared matrix is
    the identification's to judge)."""
    sheared = M(r9=_rot(0.2, shear=0.3))
    for slots, want in (([], []), ([(4, 0)], [("link", 1)])):
        cap = _cap({1: [{"gap": PS.SEPARATOR}, {"matrix": sheared, "slots": slots}, {"packets": [pk(0)]}]})
        hs, pre = _split(cap)
        assert [(h.kind, len(h.window)) for h in hs] == want
        assert len(pre) == (0 if want else 1)


# ================================================================ multi-bone candidates
def _three():
    return [(IDENT, (10 * b, 0, 3000)) for b in range(3)]


def test_a_linked_multi_bone_draw_tries_both_anchorings():
    """A three-bone record's slot names one matrix of a run of five: the block may START there or END there.
    Both blocks are candidates, the head's own reading stays one matrix, and no matrix of either block is a
    head of its own."""
    run = [(IDENT, (10 * b, 0, 3000)) for b in range(5)]
    cap = _cap({1: [{"gap": PS.SEPARATOR}, {"block": run, "at": 2, "slots": [(4, 1)]}, {"packets": [pk(0)]}]})
    hs, _pre = _split(cap)
    words = [(*IDENT, 10 * b, 0, 3000) for b in range(5)]
    assert _shape(hs) == [("link", 8 + 64, 8 + 96, 1, 1)]
    assert hs[0].alts == (tuple(words[0:3]), tuple(words[2:5]))
    assert hs[0].blocks(3) == hs[0].alts and hs[0].blocks(1) == ((words[2],),) and hs[0].blocks(2) == ()


def test_an_anchoring_the_gap_cannot_hold_is_not_tried():
    """At the gap's first matrix only the block STARTING there fits; at its last, only the one ending there."""
    for at, want in ((0, slice(0, 3)), (-1, slice(0, 3))):
        cap = _cap({1: [{"gap": PS.SEPARATOR}, {"block": _three(), "at": at, "slots": [(4, 1)]},
                        {"packets": [pk(0)]}]})
        hs, _pre = _split(cap)
        words = tuple((*IDENT, 10 * b, 0, 3000) for b in range(3))
        assert [h.kind for h in hs] == ["link"] and hs[0].alts == (words[want],)


def test_an_unlinked_multi_bone_block_is_one_head_at_its_last_matrix():
    """No slot names it: the scan finds each strict bone, and the three-bone candidate ending at the LAST
    (the one its packets follow) swallows the inner ones -- a sheared inner bone is still the block's. With
    no multi-bone record joined there is no candidate, and each strict bone stays a head (the inner ones
    empty)."""
    bones = [(IDENT, (0, 0, 3000)), (_rot(0.1, shear=0.4), (5, 0, 3000)), (IDENT, (9, 0, 3000))]
    cap = _cap({1: [{"gap": PS.SEPARATOR}, {"block": bones}, {"packets": [pk(0), pk(1)]}]})
    hs, _pre = _split(cap)
    assert _shape(hs) == [("scan", 8 + 64, 8 + 96, 2, 0)]
    assert hs[0].alts == (tuple(tuple(r) + tuple(t) for r, t in bones),)
    joins = P.join_records(cap)
    hs, _pre = _split(cap, joins=[joins[0], None])
    assert [(h.kind, h.off, len(h.window), h.alts) for h in hs] == [("scan", 8, 0, ()), ("scan", 72, 2, ())]


def test_a_multi_bone_candidate_never_takes_a_link_or_a_junk_bone():
    """The candidate ending at a scan head must not overlap a link's block, and every bone in it must hold a
    translation under ``T_MAX``."""
    linked_first = [{"gap": PS.SEPARATOR}, {"matrix": M((1, 1, 1)), "slots": [(4, 0)]},
                    {"matrix": M((2, 2, 2))}, {"matrix": M((3, 3, 3))}, {"packets": [pk(0)]}]
    hs, _pre = _split(_cap({1: linked_first}))
    assert [(h.kind, h.off, h.alts) for h in hs] == [("link", 8, ()), ("scan", 40, ()), ("scan", 72, ())]
    junk_first = [{"gap": PS.SEPARATOR}, {"matrix": M((P.T_MAX, 0, 0))}, {"matrix": M((2, 2, 2))},
                  {"matrix": M((3, 3, 3))}, {"packets": [pk(0)]}]
    hs, _pre = _split(_cap({1: junk_first}))
    assert [(h.kind, h.off, len(h.alts)) for h in hs] == [("scan", 40, 0), ("scan", 72, 0)]


def test_the_arena_index_refuses_a_capture_without_the_prop_tables():
    cap = _cap({})
    cap.gaps = None
    with pytest.raises(ValueError, match="prop tables"):
        P.Arena(cap)

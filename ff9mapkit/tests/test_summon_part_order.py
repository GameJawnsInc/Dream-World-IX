"""The ``so-part`` channel -- a multi-part ``so`` record's faces as readers, routed by their part byte.

The order of a ``so`` record's arrays (part byte k draws with entry k, and takes second pair k) was
measured through the effect plugin on 2026-11-29 and is spent at ONE place: ``repaint.part_models``, the
``"so-part"`` channel of the edit surface, behind the table of records it was measured on
(``summons/part_order.py``).  These tests hold the three things that makes true: the table answers only
where it was measured, the routing is the part byte's, and no other scope can see any of it.

Everything here is synthetic -- a record, two faces and their part bytes, built in this file.
"""
from __future__ import annotations

import struct
from types import SimpleNamespace

import pytest

from ff9mapkit.summons import container as KC
from ff9mapkit.summons import depth_attribution as DA
from ff9mapkit.summons import part_order as PO
from ff9mapkit.summons import repaint as RP
from ff9mapkit.summons import reskin as RS
from tests.test_summon_repaint import (CORPUS, FT4_STRIDE, _a4, _clut_word, _tpage,
                                       build_scenery_container, needs_corpus)

#: the id the scenery fixtures resolve under: no program verdict, no census row
EFFECT = 999
FT4_PART = KC.PRIM_FIELDS["FT4"]["part"]


def _two_part_geom(parts, uvs, second=((0, 0), (0, 0)), part_bytes=(0, 1)) -> bytes:
    """A MULTI-PART ``so`` record (P = 2) + a GEOM block of TWO FT4 quads, one per part byte.

    ``parts`` is the record's two ``(tpage, clut)`` entries, ``uvs`` the two faces' uv rects, and
    ``part_bytes`` the part byte each face carries -- ``(0, 1)`` unless a test wants otherwise.
    Synthesised: the header is ``0x6F73, 1, 8 + 8P, 8 + 4P`` and every value is invented.
    """
    nf, nv = 2, 4
    p_vpb = 0x40
    p_pos = _a4(p_vpb + 2 * 1)
    p_prim = _a4(p_pos + 8 * nv)
    p_uv = _a4(p_prim + nf * FT4_STRIDE)
    p_col = _a4(p_uv + 2 * 4 * nf)
    g = bytearray(p_col)
    g[0:4] = bytes([0x00, 0x00, 1, 1])
    struct.pack_into("<I", g, 0x0C, 0x14)
    struct.pack_into("<I", g, 0x10, 0x18)
    d = 0x18
    struct.pack_into("<H", g, d + 0x02, nf)
    struct.pack_into("<IIIII", g, d + 0x14, p_vpb, p_pos, p_prim, p_uv, p_col)
    struct.pack_into("<H", g, p_vpb, nv)
    for f in range(nf):
        rec = p_prim + f * FT4_STRIDE
        for k in range(4):
            struct.pack_into("<H", g, rec + 2 * k, k)
            struct.pack_into("<H", g, rec + 0x08 + 2 * k, 4 * f + k)
        g[rec + FT4_PART] = part_bytes[f]
        u0, v0, u1, v1 = uvs[f]
        for k, (u, v) in enumerate(((u0, v0), (u1, v0), (u0, v1), (u1, v1))):
            struct.pack_into("<H", g, p_uv + 2 * (4 * f + k), u | (v << 8))
    so = struct.pack("<HHHH", 0x6F73, 1, 8 + 8 * 2, 8 + 4 * 2)
    for tp, cw in parts:
        so += struct.pack("<HH", tp, cw)
    for a, b in second:
        so += struct.pack("<HH", a, b)
    return so + bytes(g)


#: entry 0 binds the cell nothing else reads, (448, 256), at 8bpp; entry 1 binds (576, 256) at 4bpp
PARTS = ((_tpage(448, 256, 8), _clut_word(0, 245)), (_tpage(576, 256, 4), _clut_word(32, 244)))
#: face 0 (part byte 0) and face 1 (part byte 1) cover different rows, so a wrong routing shows
UVS = ((0, 0, 60, 30), (0, 64, 200, 100))


def _container(**kw) -> bytes:
    return build_scenery_container(extra_models=_two_part_geom(PARTS, UVS, **kw))


def _record_at(blob: bytes) -> int:
    ats = {b.record_at for b in RS.attribution(blob, include_direct=True).bindings if b.novel}
    assert len(ats) == 1, "the fixture holds exactly one multi-part record"
    return ats.pop()


@pytest.fixture
def measured(monkeypatch):
    """Put the synthetic record in the measured table, as ``halves`` says, for one test."""
    def _arm(blob: bytes, halves: str = "uv", entries: int = 2) -> int:
        at = _record_at(blob)
        monkeypatch.setattr(PO, "MEASURED", {(EFFECT, at): PO.Row(EFFECT, at, entries, halves)})
        monkeypatch.setattr(PO, "EFFECTS", frozenset((EFFECT,)))
        return at
    return _arm


def _verdicts(blob: bytes, channels) -> dict:
    pages, refused = RP.scenery_surface(blob, EFFECT, channels=channels)
    out = {p.name: [(p.bpp, p.depth_source)] for p in pages}
    for r in refused:
        out.setdefault(r.name, []).append(r.klass)
    return out


# ============================================================================ the table
def test_the_table_is_the_measurement_and_answers_only_where_it_was_measured():
    assert (PO.N_RECORDS, PO.N_SLOTS, PO.N_V_ONLY, PO.N_PAST_TABLE, PO.TABLE_ENTRIES) == (117, 287, 3, 1, 6)
    assert len(PO.EFFECTS) == 28 and len(PO.MEASURED) == 117
    assert PO.row(424, 0x2f9a4) == PO.Row(424, 0x2f9a4, 2, "uv")
    assert PO.row(None, 0x2f9a4) is None, "a record offset means nothing without its container"
    assert PO.row(424, 0x2f9a8) is None and PO.row(425, 0x2f9a4) is None
    # the nine records no cast draws are NOT rows: the order was not measured on them
    for ef, at in ((58, 0xbf50), (210, 0x88538), (226, 0x96d00), (261, 0x32704), (296, 0x31d6c),
                   (300, 0xbf08), (381, 0x83cc4), (381, 0x8677c), (381, 0x879c4)):
        assert PO.row(ef, at) is None, (ef, hex(at))


def _binding(at: int, slot: int, pairs) -> SimpleNamespace:
    return SimpleNamespace(record_at=at, slot=slot, second_pairs=tuple(pairs))


def test_pair_is_the_entry_s_own_pair_and_declines_everywhere_else():
    odin = [(0x80, 0), (0, 0)]
    assert PO.pair(424, _binding(0x2f9a4, 0, odin)) == (0x80, 0)
    assert PO.pair(424, _binding(0x2f9a4, 1, odin)) == (0, 0), "a zero pair is an answer, not a refusal"
    assert PO.pair(None, _binding(0x2f9a4, 0, odin)) is None
    assert PO.pair(424, _binding(0x2f9a8, 0, odin)) is None
    assert PO.pair(226, _binding(0x96d00, 0, odin)) is None, "a record no cast draws"


def test_an_entry_past_the_plugin_s_six_entry_table_is_no_reader():
    seven = [(0, 0)] * 5 + [(0, 0x80), (0x20, 0x40)]
    assert PO.row(130, 0x29cf8).entries == 7
    assert PO.pair(130, _binding(0x29cf8, 5, seven)) == (0, 0x80)
    assert PO.reaches(130, _binding(0x29cf8, 6, seven)) is False
    assert PO.pair(130, _binding(0x29cf8, 6, seven)) is None, "part byte 6 reads past the table"


def test_a_record_whose_draw_applies_no_u_half_hands_back_the_v_half_alone():
    assert PO.row(94, 0x1ba58).halves == "v"
    assert PO.pair(94, _binding(0x1ba58, 0, [(0x80, 0x80), (0x10, 0)])) == (0, 0x80)
    assert PO.pair(94, _binding(0x1ba58, 1, [(0x80, 0x80), (0x10, 0)])) == (0, 0)
    assert PO.pair(94, _binding(0x1fe64, 0, [(0x80, 0x80), (0, 0)])) == (0x80, 0x80), "its neighbour: both"


# ============================================================================ the readers
def test_part_models_routes_each_face_to_the_entry_its_part_byte_names(measured):
    blob = _container()
    measured(blob)
    ms = RP.part_models(blob, EFFECT)
    assert [m.entry for m in ms] == [0, 1] and ms[0].geom == ms[1].geom
    assert [m.key for m in ms] == [(ms[0].geom, 0), (ms[0].geom, 1)]
    a, b = ms
    assert (a.page, a.bpp, a.faces, a.u, a.v) == ((448, 256), 8, 1, (0, 60), (0, 30))
    assert (b.page, b.bpp, b.faces, b.u, b.v) == ((576, 256), 4, 1, (0, 200), (64, 100))
    assert set(a.cover) == {(448, 256)} and set(b.cover) == {(576, 256)}
    assert a.effective_cover is a.cover, "no pair, no second cover"


def test_the_routing_is_the_part_byte_s_not_the_face_s_position(measured):
    """Swap the two faces' part bytes and the readers swap their faces -- the entry follows the byte."""
    blob = _container(part_bytes=(1, 0))
    measured(blob)
    a, b = RP.part_models(blob, EFFECT)
    assert (a.entry, a.u, a.v) == (0, (0, 200), (64, 100)), "entry 0 now reads the face that says part 0"
    assert (b.entry, b.u, b.v) == (1, (0, 60), (0, 30))


def test_a_face_whose_part_byte_names_no_entry_of_the_record_is_nobody_s(measured):
    blob = _container(part_bytes=(0, 5))
    measured(blob)
    a, b = RP.part_models(blob, EFFECT)
    assert (a.faces, b.faces) == (1, 0) and not b.cover, "part byte 5 is not entry 1's"


def test_part_models_reaches_nothing_it_was_not_measured_on(measured):
    blob = _container()
    assert RP.part_models(blob, EFFECT) == [], "the record is not in the table"
    measured(blob)
    assert RP.part_models(blob, None) == [], "no container named"
    assert RP.part_models(blob, EFFECT + 1) == [], "another container's id"
    assert len(RP.part_models(blob, EFFECT)) == 2


def test_the_second_pair_moves_the_entry_s_own_faces_and_only_them(measured):
    blob = _container(second=((128, 0), (0, 0)))
    measured(blob)
    a, b = RP.part_models(blob, EFFECT)
    assert a.mover == (128, 0) and a.displaced and not b.displaced
    assert set(a.cover) == {(448, 256)} and set(a.effective_cover) == {(512, 256)}, "+128 texels at 8bpp"
    assert set(b.effective_cover) == {(576, 256)}


def test_a_v_only_record_applies_no_u_half(measured):
    blob = _container(second=((128, 128), (0, 0)))
    measured(blob, halves="v")
    a, _b = RP.part_models(blob, EFFECT)
    assert a.mover == (0, 128) and set(a.effective_cover) == {(448, 384)}


def test_Binding_mover_still_declines_and_bound_models_still_holds_no_multi_part_model(measured):
    blob = _container(second=((128, 0), (0, 128)))
    measured(blob)
    novel = [b for b in RS.attribution(blob, include_direct=True).bindings if b.novel]
    assert len(novel) == 2 and all(b.mover is None for b in novel)
    geom = novel[0].geom
    assert all(m.geom != geom and m.entry is None for m in RP.bound_models(blob))
    assert RP.joined_models(blob, RP.LICENSED_CHANNELS, EFFECT) == RP.bound_models(blob) or all(
        m.entry is None for m in RP.joined_models(blob, RP.LICENSED_CHANNELS, EFFECT))
    assert [m.entry for m in RP.joined_models(blob, RP.EDIT_CHANNELS, EFFECT) if m.geom == geom] == [0, 1]


# ============================================================================ the scopes
def test_the_channel_is_on_the_edit_surface_and_on_no_other():
    assert RP.EDIT_CHANNELS == RP.LICENSED_CHANNELS + ("so-displaced", "so-part", "drawn")
    assert "so-part" not in RP.LICENSED_CHANNELS and "so-part" not in RP.CENSUS_CHANNELS
    assert "so-part" in RP._CHANNEL_TOKENS and "so-part" not in RP.DEPTH_SOURCES, "it states no depth"
    assert RP.READINGS["bound"] == RP.LICENSED_CHANNELS, "declining the reading declines this too"


def test_the_channel_needs_the_reader_join_and_its_arithmetic():
    blob = _container()
    for ch in (("so-uv", "so-part"), ("so-uv", "so-page", "so-part"), ("so-part",)):
        with pytest.raises(RP.RepaintError, match="requires 'so-uv' and 'so-displaced'"):
            RP.scenery_surface(blob, EFFECT, channels=ch)
    with pytest.raises(RP.RepaintError):                         # the arithmetic's own guard fires first
        RP.scenery_surface(blob, EFFECT, channels=("so-part", "so-displaced"))
    RP.scenery_surface(blob, EFFECT, channels=("so-uv", "so-displaced", "so-part"))


def test_the_census_and_licensed_surfaces_cannot_see_the_channel(measured):
    """The containment, on the fixture: put the record in the table and the two frozen scopes read
    exactly what they read without it.  Only the edit surface moves."""
    blob = _container()
    before = {s: _verdicts(blob, ch) for s, ch in (("census", RP.CENSUS_CHANNELS),
                                                   ("licensed", RP.LICENSED_CHANNELS),
                                                   ("edit", RP.EDIT_CHANNELS))}
    measured(blob)
    assert _verdicts(blob, RP.CENSUS_CHANNELS) == before["census"]
    assert _verdicts(blob, RP.LICENSED_CHANNELS) == before["licensed"]
    after = _verdicts(blob, RP.EDIT_CHANNELS)
    assert after != before["edit"]
    name = "cell.s0.x448_y256"
    assert "depth-unknown" in before["edit"][name], "nothing reads it until the part reader does"
    assert after[name][0] == (8, "so-uv"), "the entry's own depth, at the reader tier"


def test_a_page_read_through_a_multi_part_record_says_so(measured):
    blob = _container()
    measured(blob)
    page = RP.texel_page(blob, "cell.s0.x448_y256", EFFECT)
    r = page.hazards.readers[0]
    assert (r.entry, r.bpp, r.key[1], r.who.endswith("entry 0")) == (0, 8, 0, True)
    assert page.hazards.part_adopted and page.hazards.novel_reach == (0, 0)
    # ...and on the reading that declines the gain half, the cell is what it was
    with pytest.raises(RP.RepaintError):
        RP.texel_page(blob, "cell.s0.x448_y256", EFFECT, channels=RP.LICENSED_CHANNELS)


def test_single_part_declines_the_multi_part_readers_and_its_refusal_says_whose_choice_that_was(measured):
    """The promotion, declinable: ``"single-part"`` is the edit surface with ``so-part`` taken out, a
    cell only a multi-part record reads refuses there as it did before -- and the refusal names the
    author's reading as what withdrew it, never the container."""
    blob = _container()
    before = _verdicts(blob, RP.EDIT_CHANNELS)
    measured(blob)
    assert RP.READINGS["single-part"] == RP.DISPLACED_CHANNELS
    assert RP.DISPLACED_CHANNELS == tuple(c for c in RP.EDIT_CHANNELS if c != "so-part")
    assert _verdicts(blob, RP.READINGS["single-part"]) == before, "the surface as it was"
    assert RP.texel_page(blob, "cell.s0.x448_y256", EFFECT).bpp == 8
    with pytest.raises(RP.RepaintError) as exc:
        RP.texel_page(blob, "cell.s0.x448_y256", EFFECT, channels=RP.READINGS["single-part"])
    msg = str(exc.value)
    assert "DEPTH-UNKNOWN" in msg and "Under the default 'effective' reading" in msg
    assert "'single-part', which declines the multi-part records' readers" in msg
    with pytest.raises(RP.RepaintError, match="'bound', which declines the displacement"):
        RP.texel_page(blob, "cell.s0.x448_y256", EFFECT, channels=RP.READINGS["bound"])


def test_two_entries_of_one_GEOM_are_two_readers_everywhere_identity_is_tested(measured):
    """Entry 0 binds (448, 256) and its faces sample (512, 256); entry 1 is moved ONTO (448, 256).
    By GEOM the cell kept its reader.  By reader it lost one and gained another."""
    parts = ((_tpage(448, 256, 8), _clut_word(0, 245)), (_tpage(448, 256, 8), _clut_word(0, 245)))
    uvs = ((0, 0, 60, 30), (0, 0, 60, 30))
    blob = build_scenery_container(extra_models=_two_part_geom(parts, uvs, second=((128, 0), (0, 0))))
    measured(blob)
    pages, refused = RP.scenery_surface(blob, EFFECT, channels=RP.EDIT_CHANNELS)
    hz = next(p for p in pages if p.cell == (448, 256)).hazards
    assert [r.entry for r in hz.bound_readers] == [0, 1] and [r.entry for r in hz.readers] == [1]
    assert hz.displaced_changed and not hz.displaced_substituted
    assert hz._bound_geoms == {(hz.readers[0].geom, 0), (hz.readers[0].geom, 1)}


def test_reading_models_joins_the_part_readers_only_for_a_named_container_on_the_edit_scope(measured):
    blob = _container()
    measured(blob)
    n = len(RP.bound_models(blob))
    assert len(RP.reading_models(blob, RP.EDIT_CHANNELS, EFFECT)) == n + 2
    assert len(RP.reading_models(blob, RP.EDIT_CHANNELS)) == n, "no container named"
    assert len(RP.reading_models(blob, RP.LICENSED_CHANNELS, EFFECT)) == n


def test_the_reach_line_counts_what_the_join_leaves_out(measured):
    blob = _container(second=((128, 0), (0, 128)))
    assert PO.unmodelled(blob, EFFECT) == (1, 2), "not in the table: the whole record is left out"
    assert PO.unmodelled(blob, None) == (1, 2)
    measured(blob)
    assert PO.unmodelled(blob, EFFECT) == (0, 0)
    assert RP.novel_displacement_reach(blob) == (1, 2), "the frozen scopes' count does not move"
    measured(blob, entries=1)                                    # a table that reaches entry 0 alone
    assert PO.unmodelled(blob, EFFECT) == (1, 1)


def test_the_order_s_two_sentences_survive_percent_formatting_and_say_what_is_true():
    assert "%" not in PO.ORDER_MEASURED, "it is quoted inside %-formatted disclosures"
    assert "117" in PO.ORDER_MEASURED and "BINDING is not a DRAW" in PO.ORDER_MEASURED
    assert "THE ORDER was measured" in DA.ORDER_CLAUSE and "as a SET" in DA.ORDER_CLAUSE
    assert not hasattr(DA, "ORDER_UNMEASURED"), "a constant named UNMEASURED would be read by its name"
    assert (DA.NOVEL_MOVER_SLOTS, DA.NOVEL_MOVER_SLOTS_MODELLED, DA.NOVEL_MOVER_SLOTS_LEFT) == (142, 131, 11)


# ============================================================================ the corpus
@needs_corpus
def test_THE_CORPUS_what_so_part_moves_on_the_edit_surface_and_nowhere_else():
    """The delta, re-rolled from the 28 containers that hold a measured record -- the only ones the
    channel can touch -- at the two named scopes: ``DISPLACED_CHANNELS`` (the edit surface before) and
    ``EDIT_CHANNELS``.  No page that had a single-part reader may change depth or key."""
    readers = d_pages = d_ref = moved = 0
    containers, rekeyed = set(), []
    for ef in sorted(PO.EFFECTS):
        blob = (CORPUS / ("ef%03d.bytes" % ef)).read_bytes()
        readers += len(RP.part_models(blob, ef))
        assert all(m.entry is None for m in RP.bound_models(blob))
        b_pages, b_ref = RP.scenery_surface(blob, ef, channels=RP.DISPLACED_CHANNELS)
        a_pages, a_ref = RP.scenery_surface(blob, ef, channels=RP.EDIT_CHANNELS)
        d_pages += len(a_pages) - len(b_pages)
        d_ref += len(a_ref) - len(b_ref)

        def verdicts(pages, ref):
            out = {p.name: [p.bpp] for p in pages}
            for r in ref:
                out.setdefault(r.name, [None]).append(r.klass)
            return {k: (v[0], tuple(sorted(v[1:]))) for k, v in out.items()}
        vb, va = verdicts(b_pages, b_ref), verdicts(a_pages, a_ref)
        diff = [n for n in set(vb) | set(va) if vb.get(n) != va.get(n)]
        moved += len(diff)
        if diff:
            containers.add(ef)
        before = {p.name: p for p in b_pages}
        for p in a_pages:
            q = before.get(p.name)
            if q is not None and (q.bpp, q.tpage, q.clut, q.palette_name) != (p.bpp, p.tpage, p.clut,
                                                                             p.palette_name):
                assert not any(r.entry is None for r in q.hazards.readers), \
                    "a page a single-part reader led keeps its key: %s" % p.name
                rekeyed.append("ef%03d %s" % (ef, p.name))
    assert readers == 286, "one reader per measured entry inside the plugin's table"
    assert (d_pages, d_ref) == (DA.PART_PAGES_GAINED, -DA.PART_REFUSALS_LIFTED) == (85, -78)
    assert (moved, len(containers)) == (DA.PART_MOVED_CELLS, DA.PART_MOVED_CONTAINERS) == (90, 24)
    assert sorted(rekeyed) == ["ef261 cell.s0.x448_y384", "ef438 cell.s0.x448_y384"]
    assert len(rekeyed) == DA.PART_PAGES_REKEYED
    assert "90 cells in 24 containers" in DA.PART_SCOPE_NOTE and DA.PART_SCOPE_NOTE in DA.U_DISPLACEMENT_CAVEAT

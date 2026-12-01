"""The prop placement (``ff9mapkit.summons.view.props``), on synthetic GEOMs, containers and casts
(``tests/_props_synth.py``): THE JOIN LAW (pool, region delta, face score, lowest base flagged), THE EXPLODED
LAW (a record of one vertex per corner, re-indexed corner by corner in emission order) and the families. No
game byte, no DLL."""
from __future__ import annotations

import dataclasses

import pytest

from ff9mapkit.sfxhost import capture as CAP
from ff9mapkit.summons import container as EC
from ff9mapkit.summons.view import props as P
from tests import _props_synth as PS
from tests import _sfxcast_synth as SY

# a mixed mesh whose faces SHARE vertices (so its corner total, 17, is not its vertex count, 7), on 2 bones,
# given out of bucket order: the GEOM writes the two FT4 first, then the three FT3
SHARED_VERTS = [(-600, -400, 0), (0, -400, 0), (600, -400, 0), (-600, 400, 0), (0, 400, 0), (600, 400, 0),
                (0, 0, 300)]
SHARED_FACES = [("FT3", (0, 1, 6), False), ("FT4", (0, 1, 3, 4), False), ("FT3", (1, 2, 6), True),
                ("FT4", (1, 2, 4, 5), False), ("FT3", (3, 4, 6), False)]
SHARED_VPB = [4, 3]
# a triangle fan: 4 triangles on 5 vertices (corner total 12)
FAN_VERTS = [(0, 0, 0), (900, 0, 0), (0, 900, 0), (-900, 0, 0), (0, -900, 0)]
FAN_FACES = [("FT3", (0, 1, 2), False), ("FT3", (0, 2, 3), False), ("FT3", (0, 3, 4), False),
             ("FT3", (0, 4, 1), False)]


def _shared():
    return PS.geom_block([(SHARED_VERTS, SHARED_FACES, SHARED_VPB)], bones=2)


def _fan():
    return PS.geom_block([(FAN_VERTS, FAN_FACES)])


def _cap(blob, records, ticks=None, **kw):
    return PS.cast(blob, records, ticks or {}, **kw)


# ================================================================ the synthetic builder is a real GEOM
def test_the_synthetic_geoms_pass_every_check_the_scanner_gates_on():
    blob, bases = PS.container([(2, [_shared(), _fan(), PS.geom_block([PS.ring(5, kind="G4", no_cull=True)])])])
    assert [g.base for g in EC.scan_geom(blob)] == bases
    g = EC.parse_geom(blob, bases[0])
    assert g.bone_count == 2 and [m.n_vert for m in g.meshes] == [7] and g.meshes[0].verts_per_bone == SHARED_VPB
    faces = list(EC.iter_primitives(blob, g, g.meshes[0]))
    assert [f["type"] for f in faces] == ["FT4", "FT4", "FT3", "FT3", "FT3"]          # bucket order
    assert [f["v"] for f in faces] == [[0, 1, 3, 4], [1, 2, 4, 5], [0, 1, 6], [1, 2, 6], [3, 4, 6]]
    assert [f["no_cull"] for f in faces] == [False, False, False, True, False]
    ring = EC.parse_geom(blob, bases[2])
    assert all(f["type"] == "G4" and f["no_cull"] for f in EC.iter_primitives(blob, ring, ring.meshes[0]))
    assert P.corner_total(g.meshes[0]) == 17 and P.corner_total(ring.meshes[0]) == 20


# ================================================================ CI 6: THE EXPLODED LAW
def _exploded_capture():
    """U (another GEOM in the same resource) teaches the delta; X is drawn plain, then exploded twice: the
    first snapshot its corner expansion, the second animated."""
    blob, (u, x) = PS.container([(2, [_fan(), _shared()])])
    first = PS.container_positions(blob, x, exploded=True)
    animated = [(a + 7 * i, b - 3, c + i) for i, (a, b, c) in enumerate(first)]
    recs = [PS.record(blob, u, enc=PS.enc_of(blob, u)),
            PS.record(blob, x, enc=PS.enc_of(blob, x), exploded=True),
            PS.record(blob, x, enc=PS.enc_of(blob, x), positions=animated, exploded=True),
            PS.record(blob, x, enc=PS.enc_of(blob, x))]
    return blob, (u, x), _cap(blob, recs), first, animated


def test_an_exploded_record_joins_its_geom_by_the_delta():
    _blob, (u, x), cap, _f, _a = _exploded_capture()
    notes = []
    joins = P.join_records(cap, notes=notes)
    assert joins == [P.Join(u, (), "pool", False), P.Join(x, (), "delta", True), P.Join(x, (), "delta", True),
                     P.Join(x, (), "pool", False)]
    assert notes == []


def test_the_exploded_faces_are_reindexed_corner_by_corner_in_emission_order():
    blob, (_u, x), cap, _f, _a = _exploded_capture()
    fams = P.families(blob, P.join_records(cap))
    idx = P.family_index(fams)
    plain, boom = fams[idx[(x, False)]], fams[idx[(x, True)]]
    # the quads first (4k + j), then the triangles from the running corner count (8 + 3k + j)
    assert boom.corners == ((0, 1, 2, 3), (4, 5, 6, 7), (8, 9, 10), (11, 12, 13), (14, 15, 16))
    assert plain.corners == ((0, 1, 3, 4), (1, 2, 4, 5), (0, 1, 6), (1, 2, 6), (3, 4, 6))
    # each corner keeps its vertex's bone (the run-length skin: vertices 0-3 bone 0, 4-6 bone 1)
    assert plain.bone_of == (0, 0, 0, 0, 1, 1, 1)
    assert boom.bone_of == (0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 0, 1, 0, 1, 1)
    assert boom.n_vert == 17 and plain.n_vert == 7 and boom.bones == plain.bones == 2
    # the faces are the container's own, in its emission order, the no-cull flag carried
    assert [f["v"] for f in boom.faces] == [list(v) for v in plain.corners]
    assert [f["no_cull"] for f in boom.faces] == [False, False, False, True, False]
    assert {f["mesh"] for f in boom.faces} == {0}


def test_an_all_triangle_mesh_explodes_3k_plus_j():
    blob, (u, f) = PS.container([(6, [_shared(), _fan()])])
    cap = _cap(blob, [PS.record(blob, u, enc=PS.enc_of(blob, u)),
                      PS.record(blob, f, enc=PS.enc_of(blob, f), exploded=True)])
    joins = P.join_records(cap)
    assert joins[1] == P.Join(f, (), "delta", True)
    fam = P.families(blob, joins)[P.family_index(P.families(blob, joins))[(f, True)]]
    assert fam.corners == tuple(tuple(3 * k + j for j in range(3)) for k in range(4))


def test_the_first_exploded_record_is_the_containers_corner_expansion():
    blob, (_u, x), cap, first, animated = _exploded_capture()
    fams = P.families(blob, P.join_records(cap))
    boom = fams[P.family_index(fams)[(x, True)]]
    expansion = P.family_positions(blob, boom)
    assert expansion == tuple(first)
    assert P.record_positions(cap.geoms[1]) == expansion             # the first snapshot: the law
    assert P.record_positions(cap.geoms[2]) == tuple(animated) != expansion
    # each corner is its face's vertex, in emission order
    assert expansion[8:11] == (SHARED_VERTS[0], SHARED_VERTS[1], SHARED_VERTS[6])
    plain = fams[P.family_index(fams)[(x, False)]]
    assert P.family_positions(blob, plain) == tuple(SHARED_VERTS)


def test_a_record_that_is_neither_the_geom_nor_its_corners_does_not_join():
    blob, (u, x) = PS.container([(2, [_fan(), _shared()])])
    bad = PS.record(blob, x, enc=PS.enc_of(blob, x))
    bad = dict(bad, pool=bad["pool"] + bad["pool"][:24], nv=[10])
    notes = []
    joins = P.join_records(_cap(blob, [PS.record(blob, u, enc=PS.enc_of(blob, u)), bad]), notes=notes)
    assert joins[1] is None
    assert any("fits none" in n for n in notes)


def test_a_geom_whose_faces_use_their_own_vertices_is_drawn_as_is():
    """A corner total EQUAL to the vertex count is no evidence of exploding: the plain fit decides."""
    blob, (r,) = PS.container([(2, [PS.geom_block([PS.ring(3)])])])
    joins = P.join_records(_cap(blob, [PS.record(blob, r, enc=PS.enc_of(blob, r), exploded=True)]))
    assert joins == [P.Join(r, (), "pool", False)]


# ================================================================ CI 7: twins
def test_the_delta_parts_twins_the_bytes_cannot():
    a_blk = PS.geom_block([PS.ring(4)])
    blob, (u, a, b) = PS.container([(2, [_fan(), a_blk, a_blk])])
    unique = PS.record(blob, u, enc=PS.enc_of(blob, u))
    twin = PS.record(blob, b, enc=PS.enc_of(blob, b))
    notes = []
    joins = P.join_records(_cap(blob, [unique, twin]), notes=notes)
    assert joins[1] == P.Join(b, (a,), "delta", False) and notes == []
    # control: with no unique record nothing is learned, and the lowest base is kept -- flagged
    alone = P.join_records(_cap(blob, [twin]))
    assert alone == [P.Join(a, (b,), "lowest", False)] and alone[0].twin_unresolved


def test_the_delta_is_learned_per_resource():
    """The key is (region, resource): a delta learned in one resource does not part twins in another, even
    when the address arithmetic would land on one of them."""
    a_blk = PS.geom_block([PS.ring(4)])
    blob, (u, a, b) = PS.container([(2, [_fan()]), (6, [a_blk, a_blk])])
    d = PS.enc_of(blob, u) - u                         # U's delta, applied to the twins' resource
    twin = PS.record(blob, b, enc=(d + b) & 0xFFFFFFFF)
    joins = P.join_records(_cap(blob, [PS.record(blob, u, enc=PS.enc_of(blob, u)), twin]))
    assert joins[1].how == "lowest" and joins[1].geom == a
    # and in the same region, the twins' own resource's delta does part them
    v_blk = PS.geom_block([PS.ring(2)])
    blob, (u, v, a, b) = PS.container([(2, [_fan()]), (6, [v_blk, a_blk, a_blk])])
    recs = [PS.record(blob, u, enc=PS.enc_of(blob, u)), PS.record(blob, v, enc=PS.enc_of(blob, v, load=0x24000)),
            PS.record(blob, b, enc=PS.enc_of(blob, b, load=0x24000))]
    assert P.join_records(_cap(blob, recs))[2] == P.Join(b, (a,), "delta", False)


def _face_twins():
    """A and B: the same pool and header class, B's faces A's with their corners reversed; B at the higher
    base."""
    verts, faces = PS.ring(6)
    rev = [(k, tuple(reversed(v)), nc) for k, v, nc in faces]
    blob, (a, b) = PS.container([(2, [PS.geom_block([(verts, faces)]), PS.geom_block([(verts, rev)])])])
    return blob, a, b


def test_without_a_delta_the_face_score_picks():
    blob, a, b = _face_twins()
    rec = PS.record(blob, b, enc=PS.enc_of(blob, b))
    for drawn, other in ((b, a), (a, b)):
        ticks = {r: [{"slot": 4, "record": 0, "faces": PS.geom_faces(blob, drawn)}] for r in (1, 2)}
        joins = P.join_records(_cap(blob, [rec], ticks))
        assert joins == [P.Join(drawn, (other,), "faces", False)], drawn


def test_the_face_score_reads_only_linked_draws():
    """A slot matrix outside every gap of its row is not a draw of this tick (the arena halves alternate: a
    block two ticks old lies there too), and a slot with no matrix in the arena links nothing: their packets
    say nothing, so the twins tie."""
    blob, a, b = _face_twins()
    rec = PS.record(blob, b, enc=PS.enc_of(blob, b))
    for how in ({"link": False}, {"m_off": 40}):                       # 40: the first packet, not a gap
        ticks = {1: [dict({"slot": 4, "record": 0, "faces": PS.geom_faces(blob, b)}, **how)]}
        cap = _cap(blob, [rec], ticks)
        assert [s["m_off"] for s in cap.effslots] == [how.get("m_off", -1)]
        assert P.join_records(cap) == [P.Join(a, (b,), "lowest", False)], how


def test_a_lone_candidate_joins_without_a_delta():
    """Nothing to part: the one member the record's bytes fit is its GEOM, no face score needed, no flag."""
    blob, (x,) = PS.container([(2, [_shared()])])
    (j,) = P.join_records(_cap(blob, [PS.record(blob, x, enc=PS.enc_of(blob, x), exploded=True)]))
    assert j == P.Join(x, (), "faces", True) and not j.twin_unresolved


def test_the_face_score_also_reads_a_record_one_tick_late():
    """THE LAG: an exploded record is drawn on the tick AFTER its slot names it, so the face score reads each
    record's draws on the row after too (lag 1). The slot names the twin record T on row 1 and another record
    on row 2, whose draw shows T's faces: only the lag-1 read sees them."""
    verts, faces = PS.ring(6)
    rev = [(k, tuple(reversed(v)), nc) for k, v, nc in faces]
    blob, (a, b, w) = PS.container([(2, [PS.geom_block([(verts, faces)]), PS.geom_block([(verts, rev)]), _fan()])])
    recs = [PS.record(blob, b, enc=PS.enc_of(blob, b)),
            PS.record(blob, w, enc=PS.enc_of(blob, w, region=2))]          # another region: it teaches T nothing
    t_pos = PS.container_positions(blob, b)
    for slot, want in ((4, P.Join(b, (a,), "faces", False)), (5, P.Join(a, (b,), "lowest", False))):
        ticks = {1: [{"slot": 4, "record": 0, "faces": []}],
                 2: [{"slot": slot, "record": 1, "faces": PS.geom_faces(blob, b), "positions": t_pos}]}
        assert P.join_records(_cap(blob, recs, ticks))[0] == want, slot


def test_exploded_twins_tie_in_the_face_score_and_only_the_delta_parts_them():
    """An exploded candidate's corners are its corner count alone (one vertex per corner, in the record's own
    order), so exploded twins of one class project identically, whatever their faces' vertex order."""
    rev = [(k, tuple(reversed(v)), nc) for k, v, nc in SHARED_FACES]
    blob, (u, a, b) = PS.container([(2, [_fan(), PS.geom_block([(SHARED_VERTS, SHARED_FACES, SHARED_VPB)], bones=2),
                                         PS.geom_block([(SHARED_VERTS, rev, SHARED_VPB)], bones=2)])])
    boom = PS.record(blob, b, enc=PS.enc_of(blob, b), exploded=True)
    ticks = {1: [{"slot": 4, "record": 0, "faces": PS.geom_faces(blob, b, True)}]}
    assert P.join_records(_cap(blob, [boom], ticks)) == [P.Join(a, (b,), "lowest", True)]
    unique = PS.record(blob, u, enc=PS.enc_of(blob, u))
    ticks = {1: [dict(ticks[1][0], record=1)]}
    assert P.join_records(_cap(blob, [unique, boom], ticks))[1] == P.Join(b, (a,), "delta", True)


def test_identical_faces_keep_the_lowest_base_flagged():
    blk = PS.geom_block([PS.ring(5)])
    blob, (a, b, c) = PS.container([(2, [blk, blk, blk])])
    rec = PS.record(blob, c, enc=PS.enc_of(blob, c))
    ticks = {1: [{"slot": 2, "record": 0, "faces": PS.geom_faces(blob, c)}]}
    (j,) = P.join_records(_cap(blob, [rec], ticks))
    assert j == P.Join(a, (b, c), "lowest", False) and j.twin_unresolved
    fams = P.families(blob, [j])
    assert [(f.geom, f.twins) for f in fams] == [(a, (b, c))]


def test_a_key_that_learns_two_deltas_is_a_noted_conflict():
    blob, (u, v) = PS.container([(2, [_fan(), _shared()])])
    recs = [PS.record(blob, u, enc=PS.enc_of(blob, u)), PS.record(blob, v, enc=PS.enc_of(blob, v, load=0x30000))]
    notes = []
    joins = P.join_records(_cap(blob, recs), notes=notes)
    assert [j.how for j in joins] == ["pool", "pool"]
    assert sum(n.startswith("join conflict") for n in notes) == 1


def test_a_delta_naming_a_geom_the_record_does_not_fit_is_a_noted_conflict():
    """The delta names the exact-pool twins' third class member, whose pool differs: the pool decides, the
    delta's pick is refused and noted."""
    verts, faces = PS.ring(4)
    moved = [(x + 5, y, z) for x, y, z in verts]
    a_blk, m_blk = PS.geom_block([(verts, faces)]), PS.geom_block([(moved, faces)])
    blob, (u, a, b, m) = PS.container([(2, [_fan(), a_blk, a_blk, m_blk])])
    twin = PS.record(blob, a, enc=PS.enc_of(blob, m))                 # the address of M, the bytes of A/B
    notes = []
    joins = P.join_records(_cap(blob, [PS.record(blob, u, enc=PS.enc_of(blob, u)), twin]), notes=notes)
    assert joins[1] == P.Join(a, (b,), "lowest", False)
    assert any(n.startswith("join conflict") and hex(m) in n for n in notes)


# ================================================================ the readers
def test_the_header_signature_ignores_every_relocated_pointer():
    blob, (x,) = PS.container([(2, [_shared()])])
    g = EC.parse_geom(blob, x)
    disk = blob[x:x + g.p_mesh_table + 0x28 * g.mesh_count]
    mem = PS.record(blob, x, enc=0)["head"]
    assert mem != disk and P.geom_signature(mem) == P.geom_signature(disk)
    other = bytearray(disk)
    other[g.p_mesh_table + 2] ^= 1                                     # one more FT4
    assert P.geom_signature(bytes(other)) != P.geom_signature(disk)
    assert P.geom_signature(disk[:0x30]) is None and P.geom_signature(b"\x00\x00\x00\x01") is None


def test_packet_corners_reads_each_polygons_corner_words():
    assert P.packet_corners(PS.packet(0x2C, [(1, 2), (-3, 4), (5, -6), (700, -800)])) == \
        ((1, 2), (-3, 4), (5, -6), (700, -800))
    assert P.packet_corners(PS.packet(0x24, [(1, 2), (3, 4), (5, 6)])) == ((1, 2), (3, 4), (5, 6))
    assert P.packet_corners(PS.packet(0x38, [(9, 8), (7, 6), (5, 4), (3, 2)])) == ((9, 8), (7, 6), (5, 4), (3, 2))
    semi = bytearray(PS.packet(0x2C, [(1, 2), (3, 4), (5, 6), (7, 8)]))
    semi[3] |= 0x02                                                          # semi-transparent: the same polygon
    assert P.packet_corners(bytes(semi)) == ((1, 2), (3, 4), (5, 6), (7, 8))
    assert P.packet_corners(b"\x00\x00\x00\x64" + bytes(12)) is None          # a sprite: no polygon corners
    assert P.packet_corners(PS.packet(0x2C, [(0, 0)] * 4)[:20]) is None       # torn


def test_informative_refuses_clamped_and_collapsed_faces():
    assert P.informative([(0, 0), (10, 0), (0, 10)])
    assert not P.informative([(0, 0), (1, 0), (2, 0)])                       # a line
    assert not P.informative([(0, 0), (1, 0), (0, 1)])                       # cross 1 < 2
    assert P.informative([(0, 0), (2, 0), (0, 1)])                           # cross 2
    assert not P.informative([(-1024, 0), (10, 0), (0, 10)])                 # a corner on the clamp
    assert not P.informative([(0, 1023), (10, 0), (0, 10)])


def test_a_capture_without_the_prop_tables_has_nothing_to_join():
    cap = CAP.build(SY.result(SY.orbit_rows(3)), container_sha256="ab" * 32, container_source="s",
                    kit_version="t")
    with pytest.raises(ValueError, match="props run"):
        P.join_records(cap)


def test_a_record_with_no_header_class_does_not_join_and_says_so():
    blob, (x,) = PS.container([(2, [_shared()])])
    rec = PS.record(blob, x, enc=PS.enc_of(blob, x))
    head = bytearray(rec["head"])
    head[0x18 + 4 + 2] ^= 1                                           # counts no container GEOM has
    notes = []
    cap = _cap(blob, [rec])
    joins = P.join_records(dataclasses.replace(cap, geoms=[dict(rec, head=bytes(head))]), notes=notes)
    assert joins == [None] and any("fits none of the 0" in n for n in notes)

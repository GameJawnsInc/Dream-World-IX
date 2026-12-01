"""THE IDENTIFICATION LAW (``ff9mapkit.summons.view.props.identify`` / ``place`` / ``claim_audit``), on synthetic
arena layouts whose packets the plugin's integer GTE puts where each draw's faces land (``tests/_props_synth``):
the candidate tiers T1-T5 and their order, the rank within a tier, the acceptance (evidence AND front share),
the claims, the misses, THE EXPLODED LAW's one-tick lag, multi-bone draws, and the tick-wide control -- R5b's
CI 3 (copies), 4 (one draw per head), 5 (multi-bone), 6's lag and 2's overrule. No game byte, no DLL."""
from __future__ import annotations

import math

import pytest

from ff9mapkit.summons.view import gte
from ff9mapkit.summons.view import props as P
from tests import _props_synth as PS

ONE = 4096
IDENT = PS.IDENT
CAMS = PS.cams(4)


def M(t=(0, 0, 0), r9=IDENT):
    return (tuple(r9), tuple(t))


def _rot(yaw: float, shear: float = 0.0):
    """Rotation words: a yaw, column 1 tilted toward column 0 by ``shear``."""
    c, s = math.cos(yaw), math.sin(yaw)
    cols = [[c, 0.0, -s], [shear * c, 1.0, -shear * s], [s, 0.0, c]]
    return tuple(round(cols[j][i] * ONE) for i in range(3) for j in range(3))


def _quad(x: int, y: int, d: int = 120):
    return [(x, y, 0), (x + d, y, 0), (x, y + d, 0), (x + d, y + d, 0)]


def _world_at(cam: dict, pc):
    """The world translation a camera puts at camera-space ``pc``: ``R^T (pc - t)``."""
    m = cam["M"]
    d = [pc[i] - m[9 + i] for i in range(3)]
    return tuple(round(sum(m[3 * k + j] * d[k] for k in range(3)) / ONE) for j in range(3))


class World:
    """A container of GEOM blocks, one plain record per block (joined by its pool), and the packets a record's
    faces project to at a row through a block."""

    def __init__(self, meshes, *, bones=None):
        blocks = [PS.geom_block([m] if isinstance(m, tuple) else m, bones=(bones or {}).get(i, 1))
                  for i, m in enumerate(meshes)]
        self.blob, self.bases = PS.container([(2, blocks)])
        self.records = [PS.record(self.blob, b, enc=PS.enc_of(self.blob, b)) for b in self.bases]

    def faces(self, i: int, exploded: bool = False):
        return PS.geom_faces(self.blob, self.bases[i], exploded)

    def packets(self, i: int, t=(0, 0, 0), *, row: int = 1, r9=IDENT, block=None, positions=None, only=None,
                bones=None):
        """Record ``i``'s faces (or the indices ``only``) at row ``row`` through ``block`` (default one bone)."""
        rec = self.records[i] if isinstance(i, int) else i
        pos = positions or [v[:3] for v in P.record_positions(rec)]
        faces = self.faces(i) if isinstance(i, int) else None
        if only is not None:
            faces = [faces[k] for k in only]
        return PS.draw_packets(CAMS[row], block or [(r9, t)], pos, faces, bones)

    def cast(self, layout, **kw):
        return PS.arena_cast(self.blob, self.records, layout, **kw)


def ring(count=8, **kw):
    return PS.ring(count, no_cull=True, **kw)


def _place(cap, **kw):
    pl = P.place(cap, **kw)
    audit = P.claim_audit(pl)
    return pl, audit


def _draw_at(pl, row, off):
    got = [d for d in pl.draws if d.row == row and d.off == off]
    assert len(got) <= 1
    return got[0] if got else None


def _offsets(cap, row=1):
    hs = P.heads(cap, row, P.join_records(cap), cap.bone_count or None)
    return [(h.kind, h.off) for h in hs]


# ================================================================ the integer GTE, inlined
def test_project_is_the_integer_gte_bit_for_bit():
    """``project`` inlines ``gte.compose`` + ``gte.rtps``: the same numbers on ordinary vertices, the screen
    clamp, the saturated divide near the camera, behind it, and the 16-bit IR clamp -- each on its own bone."""
    cam = {"M": list(_rot(0.4)) + [37, -90, 4000], "H": 300, "OFX": 160, "OFY": 120}
    block = (tuple(_rot(-0.3)) + (100, 50, 0), tuple(_rot(1.1, shear=0.2)) + (-9000, 400, 2500),
             IDENT + (0, 0, 90000))
    pos = [(0, 0, 0), (900, -300, 50), (40000 // 4, 0, 0), (0, 0, -3990), (0, 0, -4100), (32000, 32000, -20000),
           (-32768, 32767, 32767), (5, 5, -4000), (7, -7, 1), (3000, -2000, 0)]
    bone_of = [0, 1, 0, 1, 0, 1, 0, 1, 0, 2]          # the last vertex beyond the depth clamp (0xFFFF)
    got = P.project(cam, block, bone_of, pos)
    mr, mt = gte.matrix_from_words(cam["M"])
    want = []
    for v, p in enumerate(pos):
        lr, lt = gte.compose(mr, mt, *gte.matrix_from_words(block[bone_of[v]]))
        want.append(gte.rtps(lr, lt, p, cam["H"], cam["OFX"], cam["OFY"]))
    assert got == want
    assert any(x in P.CLAMP for x, _y, _z in got) and any(z <= 0 for _x, _y, z in got)
    assert P.project(cam, block, bone_of, pos, [2, 5]) == [want[2], want[5]]


# ================================================================ CI 3: copies
def _three_copies(stacked: bool = False):
    w = World([ring()])
    ts = [(0, 0, 0)] * 3 if stacked else [(-1500, 0, 0), (0, 0, 0), (1500, 0, 0)]
    lay = []
    for k, t in enumerate(ts):
        lay += [{"gap": PS.SEPARATOR}, {"matrix": M(t), "slots": [(4, 0)] if k == 2 else []},
                {"packets": w.packets(0, t)}]
    return w, w.cast({1: lay})


def test_three_copies_per_tick_are_three_draws_the_earlier_two_through_the_next_link():
    """A GEOM drawn three times in a tick: its slot's matrix pointer names the LAST copy only (the earlier copies
    precede their linked last one). The last is T1, the two before it T2 -- the nearest linked head after
    them -- each claiming its own window's packets, slot None (no link of its own)."""
    w, cap = _three_copies()
    pl, audit = _place(cap)
    offs = [off for _k, off in _offsets(cap)]
    got = [(d.off, d.tier, d.slot, d.record, len(d.ties)) for d in pl.draws]
    assert got == [(offs[0], "T2", None, 0, 8), (offs[1], "T2", None, 0, 8), (offs[2], "T1", 4, 0, 8)]
    assert audit == {"ties": 24, "packets": 24, "double": 0, "outside": 0, "creature": 0, "pre": 0}
    for d in pl.draws:                                     # each tie in its own head's window
        assert set(d.ties.values()) <= set(pl.windows[(1, d.off)])
    assert pl.counts["draws"]["by_tier"] == {"T1": 1, "T2": 2} and pl.counts["draws"]["linked"] == 1


def test_stacked_copies_claim_their_own_packets_and_the_tick_wide_control_double_claims():
    """Three copies at ONE matrix (the game draws them all): three draws, disjoint ties, two counted stacked.
    Claimed tick-wide -- every head's window the whole row -- each copy claims the first copy's packets:
    G5e-x's control double-claims."""
    _w, cap = _three_copies(stacked=True)
    pl, audit = _place(cap)
    assert len(pl.draws) == 3 and audit["double"] == 0 and audit["packets"] == 24
    assert pl.counts["draws"]["stacked"] == 2
    wide, waudit = _place(cap, tick_wide=True)
    assert len(wide.draws) == 3 and wide.counts["tick_wide"] is True
    assert waudit["double"] == 8 and waudit["outside"] == 0
    assert len({frozenset(d.ties.values()) for d in wide.draws}) == 1


def test_a_copy_after_the_last_link_is_found_through_the_link_before_it():
    """No linked head follows the last copy: T2 reads the nearest linked head BEFORE it."""
    w = World([ring()])
    lay = [{"gap": PS.SEPARATOR}, {"matrix": M((-1500, 0, 0)), "slots": [(4, 0)]},
           {"packets": w.packets(0, (-1500, 0, 0))},
           {"gap": PS.SEPARATOR}, {"matrix": M((1500, 0, 0))}, {"packets": w.packets(0, (1500, 0, 0))}]
    pl = P.place(w.cast({1: lay}))
    assert [(d.tier, d.slot, len(d.ties)) for d in pl.draws] == [("T1", 4, 8), ("T2", None, 8)]


def test_the_tick_wide_control_does_not_double_claim_copies_apart():
    """Copies at different places claim different packets even tick-wide: the control's double claims are
    copies drawn alike, not the method."""
    _w, cap = _three_copies()
    _pl, audit = _place(cap, tick_wide=True)
    assert audit["double"] == 0


def test_coincident_faces_take_coincident_packets():
    """A face written twice (a doubled face) draws two identical packets: each copy of the face takes its own
    -- a matched packet is claimed once, a duplicate prefers an unclaimed one."""
    verts, faces = ring(6)
    w = World([(verts, faces + [faces[0]])])
    cap = w.cast({1: [{"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, 0)]}, {"packets": w.packets(0)}]})
    (d,) = P.place(cap).draws
    fam = P.place(cap).families[d.family]
    dup = [i for i, cs in enumerate(fam.corners) if cs == fam.corners[0]]
    assert len(dup) == 2 and len(d.ties) == 7 and len(set(d.ties.values())) == 7
    assert d.ties[dup[0]] != d.ties[dup[1]]


# ================================================================ CI 4: one draw per head
def test_draw_mode_packets_between_faces_do_not_split_a_draw():
    """Semi-transparent faces each follow an unreturned 8-byte E1 packet (a gap of its own) -- and a returned
    non-polygon packet sits between two more: the draw's window runs to the next HEAD, so it keeps every face."""
    w = World([ring(6)])
    pk = w.packets(0)
    e1 = PS.E1_TAIL[4:]                                   # a returned packet body: a GP0 E1 texpage word
    lay = [{"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, 0)]}, {"packets": pk[:2]}, {"gap": PS.E1_TAIL},
           {"packets": pk[2:3]}, {"gap": PS.E1_TAIL}, {"packets": pk[3:4] + [e1] + pk[4:]}]
    cap = w.cast({1: lay})
    pl, audit = _place(cap)
    (d,) = pl.draws
    assert [k for k, _o in _offsets(cap)] == ["link"] and len(d.ties) == 6 and audit["double"] == 0
    assert pl.counts["claims"]["window_unclaimed"] == 1  # the E1 packet: in the window, no face's


def test_particles_after_the_trailer_are_not_claimed():
    """Packets after a draw's own faces in its window (particles, matrix-free runs) are no face's: they stay
    unclaimed, the draw is whole."""
    w = World([ring(6)])
    particles = [PS.packet(0x24, [(10 + 9 * k, 200), (14 + 9 * k, 205), (12 + 9 * k, 210)]) for k in range(5)]
    cap = w.cast({1: [{"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, 0)]},
                      {"packets": w.packets(0) + particles}]})
    pl, _audit = _place(cap)
    (d,) = pl.draws
    window = pl.windows[(1, d.off)]
    assert len(window) == 11 and set(d.ties.values()) == set(window[:6])
    assert pl.counts["claims"] == {"props": 6, "creature_window": 0, "window_unclaimed": 5, "pre": 0}


def test_an_all_clamped_window_is_clamp_only():
    """A draw far beyond the screen: every corner of every face sits on the GTE clamp, and so does every
    packet. No face is informative, so nothing is evidence -- the head stays unidentified, ``clamp_only``."""
    w = World([ring(6)])
    far = _world_at(CAMS[1], (60000, -60000, 4000))       # far up-right of the view, at an ordinary depth
    pk = w.packets(0, far)
    assert all(set(c) == {(1023, -1024)} for c in map(P.packet_corners, pk))
    cap = w.cast({1: [{"gap": PS.SEPARATOR}, {"matrix": M(far), "slots": [(4, 0)]}, {"packets": pk}]})
    pl, _audit = _place(cap)
    assert pl.draws == [] and [m["class"] for m in pl.misses] == ["clamp_only"]
    assert pl.misses[0]["polys"] == 6 and pl.counts["unidentified"]["window_prims"] == 6


# ================================================================ acceptance: evidence AND the front share
def _superset_world():
    """B: a 4-face ring. A: B's ring plus 8 more faces elsewhere -- every face of B is one of A's."""
    vb, fb = ring(4)
    va, fa = ring(8, r0=1500, r1=1900)
    n = len(vb)
    return World([(vb + va, fb + [(k, tuple(n + i for i in v), nc) for k, v, nc in fa]), (vb, fb)])


def test_a_stale_link_is_overruled_by_content_through_the_tick_slots():
    """B's draw, at a block a STALE slot (still naming A) points at; B's own slot's pointer lies elsewhere. A
    matches every one of B's faces -- evidence 4 -- but only 4 of its 12 in-view front faces: its front share
    (1/3) refuses it. B, an active slot of the tick (T3), is accepted: the link is overruled."""
    w = _superset_world()
    lay = [{"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(9, 0)]}, {"packets": w.packets(1)},
           {"stale": (5, 1, None)}]
    pl, _audit = _place(w.cast({1: lay}))
    (d,) = pl.draws
    assert (d.record, d.tier, d.slot) == (1, "T3", None) and len(d.ties) == 4
    assert pl.counts["draws"]["link_overruled"] == 1
    hs = P.heads(w.cast({1: lay}), 1, pl.joins, None)
    a = P.score(CAMS[1], hs[0], pl.families[0], P.record_positions(w.records[0]),
                P.WindowIndex.read(w.cast({1: lay}), hs[0].window))
    assert a.evidence == 4 and a.front == pytest.approx(4 / 12) and not a.accepted(P.E_MIN, P.FRONT_MIN)


def _rank_world():
    """X: 4 faces and 6 COLLAPSED faces (four corners on one point: matched, never informative). Y: X's 4 faces
    and one more, drawn by nothing of X's."""
    v4, f4 = ring(4)
    pts = [(-2000 + 400 * k, 1800, 0) for k in range(6)]
    vx = v4 + [p for p in pts for _ in range(4)]
    fx = f4 + [("FT4", tuple(len(v4) + 4 * k + j for j in range(4)), True) for k in range(6)]
    extra = _quad(-300, -1900, 300)
    vy = v4 + extra
    fy = f4 + [("FT4", (16, 17, 18, 19), True)]
    return World([(vx, fx), (vy, fy)])


def _rank_window(w):
    return w.packets(0) + w.packets(1, only=[4])         # X's faces, and the one more of Y's (a particle)


def test_within_a_tier_the_rank_is_claims_then_evidence():
    """X (the draw: 10 claims, evidence 4) and Y (a sibling: 5 claims, evidence 5) both linked at the head and
    both accepted: claims rank first -- on evidence alone the sibling would win."""
    w = _rank_world()
    cap = w.cast({1: [{"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, 1), (5, 0)]},
                      {"packets": _rank_window(w)}]})
    pl, _audit = _place(cap)
    (d,) = pl.draws
    assert (d.record, d.tier, d.slot, len(d.ties), d.evidence) == (0, "T1", 5, 10, 4)
    hs = P.heads(cap, 1, pl.joins, None)
    y = P.score(CAMS[1], hs[0], pl.families[1], P.record_positions(w.records[1]),
                P.WindowIndex.read(cap, hs[0].window))
    assert (y.claims, y.evidence, y.front) == (5, 5, 1.0)


def test_the_first_tier_with_an_accepted_candidate_wins():
    """Y alone is linked (T1) and accepted; X, an active slot of the tick (T3), would out-rank it -- but the
    tiers are tried in order, and T1 decided."""
    w = _rank_world()
    cap = w.cast({1: [{"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, 1)]}, {"packets": _rank_window(w)},
                      {"stale": (5, 0, None)}]})
    (d,) = P.place(cap).draws
    assert (d.record, d.tier, d.slot, len(d.ties)) == (1, "T1", 4, 5)


def test_back_faces_the_plugin_culled_are_not_in_the_front_share():
    """A culled GEOM whose faces turn away on screen draws only its front ones (the plugin culls the rest):
    its front share counts the front class only (y-down cross > 0), so the draw is whole."""
    verts, faces = PS.ring(8)
    flipped = [(k, (v[1], v[0], v[3], v[2]), False) if i % 2 else (k, v, False) for i, (k, v, _nc) in
               enumerate(faces)]
    w = World([(verts, flipped)])
    cam = CAMS[1]
    scr = P.project(cam, ((*IDENT, 0, 0, 0),), [0] * len(verts), verts)
    front = [i for i, (_k, v, _nc) in enumerate(flipped) if P._cross([scr[c] for c in v]) > 0]
    assert 0 < len(front) < len(flipped)
    cap = w.cast({1: [{"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, 0)]},
                      {"packets": w.packets(0, only=front)}]})
    (d,) = P.place(cap).draws
    assert d.front == 1.0 and len(d.ties) == len(front)


# ================================================================ the tiers past T2
def test_t4_reads_a_slots_record_of_the_rows_before():
    """A slot switched records at row 1, but the unlinked draw there still shows the record it named at row 0:
    T3 (row 1's record) refuses, T4 (the slot's record a row back) places it -- lag 1."""
    w = World([ring(), ring(5, r0=200, r1=500)])
    cap = w.cast({0: [{"stale": (4, 0, None)}],
                  1: [{"gap": PS.SEPARATOR}, {"matrix": M()}, {"packets": w.packets(0)}, {"stale": (4, 1, None)}]})
    (d,) = P.place(cap).draws
    assert (d.row, d.record, d.tier, d.lag, d.slot) == (1, 0, "T4", 1, None)


def test_t5_reads_every_record_and_its_prefilter_wants_the_windows_first_polygon_code():
    """No slot names the draw: T5 tries every record. Two records project alike -- one of FT4 faces, one of G4
    -- and the window's first polygon is FT4 (0x2C): the G4 record, first in order, is never scored."""
    verts, faces = ring(6)
    g4 = [("G4", v, nc) for _k, v, nc in faces]
    w = World([(verts, g4), (verts, faces)])
    assert {f[0] for f in w.faces(0)} == {0x38} and {f[0] for f in w.faces(1)} == {0x2C}
    cap = w.cast({1: [{"gap": PS.SEPARATOR}, {"matrix": M()}, {"packets": w.packets(1)}]})
    (d,) = P.place(cap).draws
    assert (d.record, d.tier, d.slot, d.lag) == (1, "T5", None, 0)


def test_the_vertex_prefilter_runs_in_t5_only():
    """A copy most of whose faces lie far past the screen (on the clamp, culled: no packets) shows 4 faces: its
    16 vertex samples mostly miss every packet corner. Through T2 it is still scored -- and placed (evidence 4,
    front 4 of 4); THE PREFILTER would have refused it there."""
    far = [(30000 + 50 * k, 300 * k, 0) for k in range(48)]
    near_v, near_f = ring(4)
    faces = [("FT4", tuple(range(4 * k, 4 * k + 4)), True) for k in range(12)]
    faces += [(k, tuple(48 + i for i in v), nc) for k, v, nc in near_f]
    w = World([(far + near_v, faces)])
    shown = list(range(12, 16))
    lay = [{"gap": PS.SEPARATOR}, {"matrix": M()}, {"packets": w.packets(0, only=shown)},
           {"gap": PS.SEPARATOR}, {"matrix": M((0, 1500, 0)), "slots": [(4, 0)]},
           {"packets": w.packets(0, (0, 1500, 0), only=shown)}]
    cap = w.cast({1: lay})
    pl = P.place(cap)
    assert [(d.tier, len(d.ties), d.evidence, d.front) for d in pl.draws] == [("T2", 4, 4, 1.0), ("T1", 4, 4, 1.0)]
    hs = P.heads(cap, 1, pl.joins, None)
    fam = pl.families[0]
    assert not P.prefilter(CAMS[1], hs[0], fam, P.record_positions(w.records[0]),
                           P.WindowIndex.read(cap, hs[0].window))


# ================================================================ CI 5: multi-bone draws
def _nineteen():
    """A 19-bone GEOM: face b's four vertices on bone b. Its block: bone b at x = 150 b - 1400, bone 9
    SHEARED (still a bone: relaxed-valid, not strict)."""
    verts = [p for b in range(19) for p in _quad(0, 0, 100)]
    faces = [("FT4", tuple(range(4 * b, 4 * b + 4)), True) for b in range(19)]
    block = [(_rot(0.0, shear=0.4 if b == 9 else 0.0), (150 * b - 1400, 0, 0)) for b in range(19)]
    w = World([(verts, faces, [4] * 19)], bones={0: 19})
    bones = [b for b in range(19) for _ in range(4)]
    return w, block, bones


@pytest.mark.parametrize("link", [None, 0, -1])
def test_a_nineteen_bone_block_with_a_sheared_bone_is_one_draw_each_vertex_on_its_bone(link):
    """Unlinked (the scan finds the block's LAST bone and the candidate block ending there), or linked at its
    first or its last matrix: ONE draw, its 19 matrices, every face matched -- each vertex projected through its
    own bone's matrix (through bone 0 alone, one face would match)."""
    w, block, bones = _nineteen()
    item = {"block": block, "slots": [] if link is None else [(4, 0)], "at": 0 if link is None else link}
    cap = w.cast({1: [{"gap": PS.SEPARATOR}, item, {"packets": w.packets(0, block=block, bones=bones)}]})
    pl, audit = _place(cap)
    assert len(pl.draws) == 1 and pl.misses == []
    (d,) = pl.draws
    assert len(d.block) == 19 and d.block[9][:9] == _rot(0.0, shear=0.4)
    assert len(d.ties) == 19 and d.evidence == 19 and audit["double"] == 0
    assert d.tier == ("T5" if link is None else "T1")
    assert not P.strict(d.block[9]) and P.relaxed(d.block[9])


def test_a_linked_multi_bone_draw_is_scored_at_both_anchorings():
    """A three-bone draw's block is matrices 2-4 of a run of five; its slot names matrix 2. Read as the block
    ENDING there (matrices 0-2) nothing matches; read as the block STARTING there, every face does: both
    anchorings are tried, the better kept."""
    verts = [p for b in range(3) for p in _quad(0, 0, 100)]
    faces = [("FT4", tuple(range(4 * b, 4 * b + 4)), True) for b in range(3)]
    w = World([(verts, faces, [4] * 3)], bones={0: 3})
    run = [(IDENT, (400 * b - 800, -300 * b, 0)) for b in range(5)]
    bones = [b for b in range(3) for _ in range(4)]
    cap = w.cast({1: [{"gap": PS.SEPARATOR}, {"block": run, "at": 2, "slots": [(4, 0)]},
                      {"packets": w.packets(0, block=run[2:5], bones=bones)}]})
    (d,) = P.place(cap).draws
    words = [(*IDENT, *t) for _r, t in run]
    assert d.block == tuple(words[2:5]) and len(d.ties) == 3 and d.tier == "T1"


# ================================================================ CI 6: THE EXPLODED LAW's lag
def _exploded_world(n_faces=10):
    """U (a triangle, the delta's teacher) and X (a fan of ``n_faces`` triangles round a shared centre, one bone:
    its corner total, 3 n, is not its vertex count, n + 1). X's records: its corner expansion, then animated
    snapshots (each 200 units further along x)."""
    tri = ([(0, 0, 0), (900, 0, 0), (0, 900, 0)], [("FT3", (0, 1, 2), True)])
    rim = [(round(1100 * math.cos(2 * math.pi * k / n_faces)), round(1100 * math.sin(2 * math.pi * k / n_faces)), 0)
           for k in range(n_faces)]
    fan = ([(0, 0, 0)] + rim, [("FT3", (0, 1 + k, 1 + (k + 1) % n_faces), True) for k in range(n_faces)])
    w = World([tri, fan])
    x = w.bases[1]
    first = PS.container_positions(w.blob, x, exploded=True)
    snaps = [[(a + 200 * s, b, c) for a, b, c in first] for s in range(3)]
    recs = [w.records[0]] + [PS.record(w.blob, x, enc=PS.enc_of(w.blob, x), positions=p, exploded=True)
                             for p in snaps]
    return w, recs, snaps


def _exploded_cap(w, recs, rows):
    """``rows``: row -> (the record the slot names, the positions the packets show, face indices shown)."""
    faces = PS.geom_faces(w.blob, w.bases[1], True)
    lay = {}
    for row, (k, pos, only) in rows.items():
        fs = [faces[i] for i in (only if only is not None else range(len(faces)))]
        lay[row] = [{"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, k)]},
                    {"packets": PS.draw_packets(CAMS[row], [(IDENT, (0, 0, 0))], pos, fs)}]
    return PS.arena_cast(w.blob, recs, lay)


def test_an_exploded_record_is_drawn_one_tick_late():
    """The slot names snapshot 1, 2, 3 on rows 1-3; each row SHOWS the snapshot it named a row before (row 1,
    its first exploded tick, the one it names). Each draw places the record it shows, through T1 -- lag 1 but
    on the first tick."""
    w, recs, snaps = _exploded_world()
    cap = _exploded_cap(w, recs, {1: (1, snaps[0], None), 2: (2, snaps[0], None), 3: (3, snaps[1], None)})
    pl = P.place(cap)
    assert [j.exploded for j in pl.joins] == [False, True, True, True]
    assert [(d.row, d.record, d.lag, d.tier, d.slot) for d in pl.draws] == [
        (1, 1, 0, "T1", 4), (2, 1, 1, "T1", 4), (3, 2, 1, "T1", 4)]
    assert all(len(d.ties) == 10 for d in pl.draws) and pl.counts["draws"]["lag1"] == 2


def test_a_lone_slots_late_record_accepted_at_the_early_front_share_is_taken_outright():
    """Row 2's packets show snapshot 1 on 9 of 10 faces, and the tenth face where snapshot 2 has moved it. The
    late record (snapshot 1) is tried first and accepted at front share 0.9 = EARLY_FRONT: taken, though
    snapshot 2 would claim one face more."""
    w, recs, snaps = _exploded_world()
    moved = list(snaps[0][:27]) + [(a, b + 300, c) for a, b, c in snaps[0][27:]]
    recs[2] = PS.record(w.blob, w.bases[1], enc=recs[2]["enc"], positions=moved, exploded=True)
    faces = PS.geom_faces(w.blob, w.bases[1], True)
    row2 = (PS.draw_packets(CAMS[2], [(IDENT, (0, 0, 0))], snaps[0], faces[:9])
            + PS.draw_packets(CAMS[2], [(IDENT, (0, 0, 0))], moved, faces[9:]))
    lay = {1: [{"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, 1)]},
               {"packets": PS.draw_packets(CAMS[1], [(IDENT, (0, 0, 0))], snaps[0], faces)}],
           2: [{"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, 2)]}, {"packets": row2}]}
    pl = P.place(PS.arena_cast(w.blob, recs, lay))
    d = [d for d in pl.draws if d.row == 2][0]
    assert (d.record, d.lag, len(d.ties), d.front) == (1, 1, 9, 0.9)


# ================================================================ misses
def test_each_unidentified_head_is_classed_with_its_best_candidate():
    """A link whose GEOM matches nothing there (stale_link_only), a scan head whose packets the tick's active
    record matches on two faces only (unmatched: that record named as the best, evidence 2), a scan head over
    clamped packets only (clamp_only), and one with nothing after it (no_packets)."""
    w = World([ring(), ring(5, r0=200, r1=500)])
    clamped = PS.packet(0x2C, [(1023, -1024)] * 4)
    lay = [{"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, 1)]}, {"packets": w.packets(0, only=[0, 1, 2])},
           {"gap": PS.SEPARATOR}, {"matrix": M((0, 900, 0))}, {"packets": w.packets(0, (0, 900, 0), only=[3, 4])},
           {"gap": PS.SEPARATOR}, {"matrix": M((9, 9, 9))}, {"packets": [clamped, clamped]},
           {"gap": PS.SEPARATOR}, {"matrix": M((7, 7, 7))}, {"stale": (6, 0, None)}]
    pl = P.place(w.cast({1: lay}))
    assert pl.draws == []
    got = [(m["kind"], m["class"], m["polys"], m["geom"], m["evidence"]) for m in pl.misses]
    a, b = w.bases
    assert got == [("link", "stale_link_only", 3, a, 3), ("scan", "unmatched", 2, a, 2),
                   ("scan", "clamp_only", 2, None, 0), ("scan", "no_packets", 0, None, 0)]
    assert pl.misses[0]["linked"] == [b] and pl.misses[0]["tier"] == "T3"
    assert pl.misses[1]["front"] == pytest.approx(2 / 8) and pl.misses[1]["claims"] == 2
    assert pl.counts["unidentified"]["by_class"] == {"no_packets": 1, "clamp_only": 1, "stale_link_only": 1,
                                                     "unmatched": 1}
    assert pl.counts["unidentified"]["by_geom"] == {"%#x" % a: 2, "none": 1}


# ================================================================ the placement
def test_place_counts_and_its_windows_partition_with_the_creature_and_pre():
    """A tick with the creature (its window never claimed), packets before every head (pre), a linked draw and
    an unlinked copy: the counts add up, each head's window is recorded, and G5e-x holds."""
    w = World([ring()])
    lay = [{"packets": [PS.packet(0x24, [(5, 5), (9, 5), (5, 9)])]}, {"gap": PS.SEPARATOR}, {"creature": True},
           {"packets": w.packets(0)},
           {"gap": PS.SEPARATOR}, {"matrix": M((-1500, 0, 0))}, {"packets": w.packets(0, (-1500, 0, 0))},
           {"gap": PS.SEPARATOR}, {"matrix": M((1500, 0, 0)), "slots": [(4, 0)]},
           {"packets": w.packets(0, (1500, 0, 0))}]
    cap = w.cast({1: lay}, nb=3)
    seen = []
    pl, audit = _place(cap, progress=lambda done, total: seen.append((done, total)))
    assert seen == [(r + 1, 4) for r in range(4)]
    assert [d.tier for d in pl.draws] == ["T2", "T1"]
    assert pl.counts["draws"] == {"heads": 2, "with_packets": 2, "with_polys": 2, "identified": 2,
                                  "by_tier": {"T1": 1, "T2": 1}, "linked": 1, "link_overruled": 0, "lag1": 0,
                                  "stacked": 0, "twin_unresolved": 0}
    assert pl.counts["claims"] == {"props": 16, "creature_window": 8, "window_unclaimed": 0, "pre": 1}
    assert len(pl.creature_window[1]) == 8 and len(pl.pre[1]) == 1
    assert set(pl.windows) == {(1, d.off) for d in pl.draws}
    assert audit == {"ties": 16, "packets": 16, "double": 0, "outside": 0, "creature": 0, "pre": 0}
    assert pl.notes == [] and pl.misses == []
    # identify on its own (no cache) gives the same draws
    hs = P.heads(cap, 1, pl.joins, 3)
    draws, misses = P.identify(cap, 1, hs, pl.joins, pl.families)
    assert draws == [d for d in pl.draws if d.row == 1] and misses == []


def test_claim_audit_counts_every_breach():
    d = P.Draw(1, 2, 40, 0, 0, None, "T2", 0, ((*IDENT, 0, 0, 0),), {0: 5, 1: 6, 2: 7}, 3, 1.0)
    e = P.Draw(1, 2, 80, 0, 0, None, "T2", 0, ((*IDENT, 0, 0, 0),), {0: 7, 1: 8}, 3, 1.0)
    pl = P.Placement([], [], draws=[d, e], creature_window={1: frozenset({8})}, pre={1: frozenset({5})},
                     windows={(1, 40): (5, 6, 7), (1, 80): (9,)})
    assert P.claim_audit(pl) == {"ties": 5, "packets": 4, "double": 1, "outside": 2, "creature": 1, "pre": 1}


def test_a_capture_without_the_prop_tables_cannot_be_placed():
    w = World([ring()])
    cap = w.cast({})
    cap.effslots = None
    with pytest.raises(ValueError, match="prop tables"):
        P.place(cap)

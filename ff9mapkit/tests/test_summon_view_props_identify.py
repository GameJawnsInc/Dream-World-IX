"""THE IDENTIFICATION LAW (``ff9mapkit.summons.view.props.identify`` / ``place`` / ``claim_audit``), on synthetic
arena layouts whose packets the plugin's integer GTE puts where each draw's faces land (``tests/_props_synth``):
the candidate tiers T1-T5 and their order, the rank within a tier, the acceptance (evidence AND front share,
both floors), the claims and THE TIE ORDER that picks them (by ARENA offset, whatever order the capture lists
its packets in: ``_props_synth.EMITS``), the misses, the placement's counts, THE EXPLODED LAW's one-tick lag in
every tier that offers it, multi-bone draws, and the tick-wide control -- R5b's CI 3 (copies), 4 (one draw per
head), 5 (multi-bone), 6's lag and 2's overrule, and the S4 and S4b reviews' mutation passes. No game byte, no
DLL."""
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


@pytest.mark.parametrize("order", ["superset_first", "subset_first"])
def test_a_tie_on_claims_and_evidence_goes_to_the_higher_front_share(order):
    """THE RANK's third key. X: eight no-cull faces; Y: X's first four. The window holds only Y's four: both
    claim all four, on equal evidence -- but X's other four in-view front faces are missing (front share 0.5,
    still accepted at the floor) and Y's are all there (1.0). Y is the draw, whichever slot is listed first
    (measured at S6: Shiva's stacked 0x79178 draws that were 0x79af8, 62 of 63 -- their window was the subset's)."""
    v8, f8 = ring(8)
    w = World([(v8, f8), (v8[:16], f8[:4])])
    slots = [(4, 0), (5, 1)] if order == "superset_first" else [(4, 1), (5, 0)]
    cap = w.cast({1: [{"gap": PS.SEPARATOR}, {"matrix": M(), "slots": slots}, {"packets": w.packets(1)}]})
    pl, audit = _place(cap)
    (d,) = pl.draws
    assert (pl.families[d.family].geom, d.tier, len(d.ties), d.front) == (w.bases[1], "T1", 4, 1.0)
    hs = P.heads(cap, 1, pl.joins, None)
    x = P.score(CAMS[1], hs[0], pl.families[0], P.record_positions(w.records[0]), P.WindowIndex.read(cap, hs[0].window))
    assert (x.claims, x.evidence, x.front) == (4, d.evidence, 0.5) and x.accepted(P.E_MIN, P.FRONT_MIN)
    assert x.rank < P.score(CAMS[1], hs[0], pl.families[1], P.record_positions(w.records[1]),
                            P.WindowIndex.read(cap, hs[0].window)).rank
    assert audit["double"] == 0


@pytest.mark.parametrize("law", [True, False])
def test_a_partial_winner_yields_to_a_later_tier_that_explains_the_window_whole(monkeypatch, law):
    """THE PARTIAL LAW. Y (X's first four faces) is drawn unlinked BEFORE a linked copy of X and a linked copy of
    Y: the head's T2 -- the nearest linked head after it -- offers X alone, which claims Y's four packets at
    front share 0.5 (accepted at the floor). A partial winner is challenged by the later tiers: T3 offers Y, which
    claims as much on as much evidence at front share 1.0, and takes the draw (measured at S6: Shiva's 62 'stacked'
    0x79178 draws that were 0x79af8 copies before its link). Without the law X keeps it."""
    if not law:                                                  # the shipped default is the law
        monkeypatch.setattr(P, "PARTIAL_LAW", False)
    v8, f8 = ring(8)
    w = World([(v8, f8), (v8[:16], f8[:4])])
    t0, t1, t2 = (-1500, 0, 0), (0, 0, 0), (1500, 0, 0)
    cap = w.cast({1: [{"gap": PS.SEPARATOR}, {"matrix": M(t0)}, {"packets": w.packets(1, t0)},
                      {"gap": PS.SEPARATOR}, {"matrix": M(t1), "slots": [(4, 0)]}, {"packets": w.packets(0, t1)},
                      {"gap": PS.SEPARATOR}, {"matrix": M(t2), "slots": [(5, 1)]}, {"packets": w.packets(1, t2)}]})
    pl, audit = _place(cap)
    first = min(pl.draws, key=lambda d: d.off)
    want = (w.bases[1], "T3", 1.0) if law else (w.bases[0], "T2", 0.5)
    assert (pl.families[first.family].geom, first.tier, first.front) == want
    assert len(first.ties) == 4 and len(pl.draws) == 3 and audit["double"] == 0
    assert [pl.families[d.family].geom for d in sorted(pl.draws, key=lambda d: d.off)][1:] == [w.bases[0], w.bases[1]]


@pytest.mark.parametrize("rival", ["fewer_claims", "equal_front"])
def test_a_partial_winner_yields_only_to_a_candidate_that_dominates_it(rival):
    """THE PARTIAL LAW's bar: a challenger takes the draw only claiming AND evidencing at least as much AND at a
    strictly higher front share. X (8 faces) wins the window of its first four at T2, front 0.5; the T3 rival is
    either Z (three of those four faces: front 1.0 but fewer claims) or W (those four and four faces of its own:
    the same claims and evidence at the same front 0.5) -- neither dominates, and X keeps the draw."""
    v8, f8 = ring(8)
    if rival == "fewer_claims":
        other = (v8[:12], f8[:3])
    else:
        v4, f4 = PS.ring(4, no_cull=True, r0=2000, r1=2600, twist=0.4)
        other = (v8[:16] + v4, f8[:4] + [(k, tuple(16 + c for c in v), nc) for k, v, nc in f4])
    w = World([(v8, f8), other])
    t0, t1, t2 = (-1500, 0, 0), (0, 0, 0), (1500, 0, 0)
    cap = w.cast({1: [{"gap": PS.SEPARATOR}, {"matrix": M(t0)}, {"packets": w.packets(0, t0, only=[0, 1, 2, 3])},
                      {"gap": PS.SEPARATOR}, {"matrix": M(t1), "slots": [(4, 0)]}, {"packets": w.packets(0, t1)},
                      {"gap": PS.SEPARATOR}, {"matrix": M(t2), "slots": [(5, 1)]}, {"packets": w.packets(1, t2)}]})
    pl, _audit = _place(cap)
    first = min(pl.draws, key=lambda d: d.off)
    assert (pl.families[first.family].geom, first.tier, first.front, len(first.ties)) == (w.bases[0], "T2", 0.5, 4)
    hs = P.heads(cap, 1, pl.joins, None)
    rv = P.score(CAMS[1], hs[0], pl.families[1], P.record_positions(w.records[1]), P.WindowIndex.read(cap, hs[0].window))
    if rival == "fewer_claims":
        assert (rv.claims, rv.front) == (3, 1.0) and rv.accepted(P.E_MIN, P.FRONT_MIN)
    else:
        assert (rv.claims, rv.evidence, rv.front) == (4, first.evidence, 0.5) and rv.accepted(P.E_MIN, P.FRONT_MIN)


def test_a_linked_partial_winner_keeps_its_draw():
    """THE PARTIAL LAW spares a LINK: the same window, but X's slot points at this head (T1). X claims Y's four
    packets at front share 0.5, Y (T3) would explain them whole -- but claims no more (THE WHOLE CHALLENGE wants
    strictly more), and the link keeps the draw X's."""
    v8, f8 = ring(8)
    w = World([(v8, f8), (v8[:16], f8[:4])])
    t0, t2 = (-1500, 0, 0), (1500, 0, 0)
    cap = w.cast({1: [{"gap": PS.SEPARATOR}, {"matrix": M(t0), "slots": [(4, 0)]}, {"packets": w.packets(1, t0)},
                      {"gap": PS.SEPARATOR}, {"matrix": M(t2), "slots": [(5, 1)]}, {"packets": w.packets(1, t2)}]})
    pl, _audit = _place(cap)
    first = min(pl.draws, key=lambda d: d.off)
    assert (pl.families[first.family].geom, first.tier, first.slot, first.front) == (w.bases[0], "T1", 4, 0.5)


def _half_sibling(v8, f8):
    """X: Z's (the 8-face ring's) first four faces and four of its own, far off -- in view, never drawn here."""
    v4, f4 = PS.ring(4, no_cull=True, r0=2000, r1=2600, twist=0.4)
    return v8[:16] + v4, f8[:4] + [(k, tuple(16 + c for c in v), nc) for k, v, nc in f4]


@pytest.mark.parametrize("challenge", [True, False])
def test_a_linked_partial_winner_yields_to_a_whole_superset_that_claims_more(monkeypatch, challenge):
    """THE WHOLE CHALLENGE on a LINK (Ark 0x85e78 under 0x8679c, 0x870c0 under 0x879e4: 11 draws at f272-286). The
    slot links X at this head, but the game drew Z there: X claims Z's four shared packets at front share 0.5 (its
    own four faces are missing), Z -- the next link's record, T2 -- claims all eight at 1.0, strictly more claims
    and evidence, and takes the draw. Without the challenge the link keeps it."""
    if not challenge:
        monkeypatch.setattr(P, "WHOLE_CHALLENGE", False)
    v8, f8 = ring(8)
    w = World([(v8, f8), _half_sibling(v8, f8)])
    t0, t2 = (-1500, 0, 0), (1500, 0, 0)
    cap = w.cast({1: [{"gap": PS.SEPARATOR}, {"matrix": M(t0), "slots": [(4, 1)]}, {"packets": w.packets(0, t0)},
                      {"gap": PS.SEPARATOR}, {"matrix": M(t2), "slots": [(5, 0)]}, {"packets": w.packets(0, t2)}]})
    pl, audit = _place(cap)
    first = min(pl.draws, key=lambda d: d.off)
    want = (w.bases[0], "T2", None, 8, 1.0) if challenge else (w.bases[1], "T1", 4, 4, 0.5)
    assert (pl.families[first.family].geom, first.tier, first.slot, len(first.ties), first.front) == want
    assert audit["double"] == 0
    assert pl.counts["draws"]["link_overruled"] == (1 if challenge else 0)


@pytest.mark.parametrize("challenge", [True, False])
def test_an_unlinked_whole_subset_yields_to_the_superset_that_explains_its_window(monkeypatch, challenge):
    """THE WHOLE CHALLENGE on a WHOLE winner (Ark 0x132d50 inside 0x119b4c: a scanned head's window of 105 packets
    of which the subset claimed 9, at f1179-1188). Z (eight faces) is drawn unlinked BEFORE a linked copy of Y
    (Z's first four) and a linked copy of Z: the head's T2 offers Y alone, which claims four of the eight packets
    at front share 1.0 -- whole, so THE PARTIAL LAW leaves it -- and four stay unclaimed. T3 offers Z, whole too,
    claiming all eight: it takes the draw. Without the challenge Y keeps it."""
    if not challenge:
        monkeypatch.setattr(P, "WHOLE_CHALLENGE", False)
    v8, f8 = ring(8)
    w = World([(v8, f8), (v8[:16], f8[:4])])
    t0, t1, t2 = (-1500, 0, 0), (0, 0, 0), (1500, 0, 0)
    cap = w.cast({1: [{"gap": PS.SEPARATOR}, {"matrix": M(t0)}, {"packets": w.packets(0, t0)},
                      {"gap": PS.SEPARATOR}, {"matrix": M(t1), "slots": [(4, 1)]}, {"packets": w.packets(1, t1)},
                      {"gap": PS.SEPARATOR}, {"matrix": M(t2), "slots": [(5, 0)]}, {"packets": w.packets(0, t2)}]})
    pl, audit = _place(cap)
    first = min(pl.draws, key=lambda d: d.off)
    want = (w.bases[0], "T3", 8) if challenge else (w.bases[1], "T2", 4)
    assert (pl.families[first.family].geom, first.tier, len(first.ties), first.front) == (*want, 1.0)
    assert len(pl.draws) == 3 and audit["double"] == 0
    assert pl.counts["claims"]["window_unclaimed"] == (0 if challenge else 4)


@pytest.mark.parametrize("rival", ["not_whole", "no_more_evidence"])
def test_the_whole_challenge_wants_a_whole_rival_with_strictly_more(rival):
    """THE WHOLE CHALLENGE's bar, on a link X (front 0.5 on Z's four shared packets of an eight-packet window):
    a rival claiming more but NOT whole (Z with a face of its own the window lacks: front under 1.0 -- Madeen's
    linked draws at 0.5-0.9 keep their slot's GEOM) or whole but claiming no more EVIDENCE takes nothing, and the
    link keeps its draw."""
    v8, f8 = ring(8)
    if rival == "not_whole":
        v1, f1 = PS.ring(1, no_cull=True, r0=2000, r1=2600)
        z = (v8 + v1, f8 + [(k, tuple(32 + c for c in v), nc) for k, v, nc in f1])
        window = lambda w, t: w.packets(0, t, only=list(range(8)))    # Z's ring, never its extra face
    else:                                                            # Z's four shared faces + four COLLAPSED
        pts = [(-2000 + 400 * k, 1800, 0) for k in range(4)]
        z = (v8[:16] + [p for p in pts for _ in range(4)],
             f8[:4] + [("FT4", tuple(16 + 4 * k + j for j in range(4)), True) for k in range(4)])
        window = lambda w, t: w.packets(0, t)
    w = World([z, _half_sibling(v8, f8)])
    t0, t2 = (-1500, 0, 0), (1500, 0, 0)
    cap = w.cast({1: [{"gap": PS.SEPARATOR}, {"matrix": M(t0), "slots": [(4, 1)]}, {"packets": window(w, t0)},
                      {"gap": PS.SEPARATOR}, {"matrix": M(t2), "slots": [(5, 0)]}, {"packets": window(w, t2)}]})
    pl, _audit = _place(cap)
    first = min(pl.draws, key=lambda d: d.off)
    assert (pl.families[first.family].geom, first.tier, first.slot, len(first.ties)) == (w.bases[1], "T1", 4, 4)
    hs = P.heads(cap, 1, pl.joins, None)
    rv = P.score(CAMS[1], hs[0], pl.families[0], P.record_positions(w.records[0]), P.WindowIndex.read(cap, hs[0].window))
    assert rv.claims == 8 and rv.accepted(P.E_MIN, P.FRONT_MIN)
    if rival == "not_whole":
        assert rv.front < 1.0 and rv.evidence > first.evidence
    else:
        assert rv.front == 1.0 and rv.evidence == first.evidence


def test_the_whole_challenge_wants_strictly_more_claims_not_only_more_evidence():
    """A link X -- Z's first four faces and four COLLAPSED ones -- claims eight of a twelve-packet window (Z's ring
    and X's collapsed four) on evidence 4, whole. Z, whole, claims its own eight on evidence 8: more evidence, the
    same claims -- no strictly-more challenger, so the link keeps its draw. (The head links a second slot too, U,
    drawn by nothing here: X is no lone slot's record taken outright, so the challenge is open.)"""
    v8, f8 = ring(8)
    pts = [(-2000 + 400 * k, 1800, 0) for k in range(4)]
    x = (v8[:16] + [p for p in pts for _ in range(4)],
         f8[:4] + [("FT4", tuple(16 + 4 * k + j for j in range(4)), True) for k in range(4)])
    w = World([(v8, f8), x, PS.ring(3, no_cull=True, r0=3000, r1=3400)])
    t0, t2 = (-1500, 0, 0), (1500, 0, 0)
    cap = w.cast({1: [{"gap": PS.SEPARATOR}, {"matrix": M(t0), "slots": [(4, 1), (6, 2)]},
                      {"packets": w.packets(0, t0) + w.packets(1, t0, only=[4, 5, 6, 7])},
                      {"gap": PS.SEPARATOR}, {"matrix": M(t2), "slots": [(5, 0)]}, {"packets": w.packets(0, t2)}]})
    pl, _audit = _place(cap)
    first = min(pl.draws, key=lambda d: d.off)
    assert (pl.families[first.family].geom, first.tier, len(first.ties), first.evidence, first.front) == \
        (w.bases[1], "T1", 8, 4, 1.0)
    hs = P.heads(cap, 1, pl.joins, None)
    z = P.score(CAMS[1], hs[0], pl.families[0], P.record_positions(w.records[0]), P.WindowIndex.read(cap, hs[0].window))
    assert (z.claims, z.evidence, z.front) == (8, 8, 1.0)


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


def test_a_no_cull_face_turned_away_is_still_front_class():
    """A no-cull ring seen from behind: every face's y-down cross is negative, and the plugin draws them all (it
    culls nothing of a no-cull GEOM). The front class takes no-cull faces whatever their winding, so the draw is
    whole -- front share 1.0 over all eight -- not 0 of 0 and refused."""
    verts, faces = PS.ring(8, no_cull=True)
    away = [(k, (v[1], v[0], v[3], v[2]), nc) for k, v, nc in faces]
    w = World([(verts, away)])
    scr = P.project(CAMS[1], ((*IDENT, 0, 0, 0),), [0] * len(verts), verts)
    assert all(P._cross([scr[c] for c in v]) < 0 for _k, v, _nc in away)
    cap = w.cast({1: [{"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, 0)]}, {"packets": w.packets(0)}]})
    (d,) = P.place(cap).draws
    assert (d.front, d.evidence, len(d.ties)) == (1.0, 8, 8)
    hs = P.heads(cap, 1, P.join_records(cap), None)
    s = P.score(CAMS[1], hs[0], P.place(cap).families[0], P.record_positions(w.records[0]),
                P.WindowIndex.read(cap, hs[0].window))
    assert s.front_faces == 8


def _half_drawn():
    """An eight-face no-cull ring of which four faces were drawn: evidence 4, front share exactly 4/8."""
    w = World([ring()])
    return w.cast({1: [{"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, 0)]},
                       {"packets": w.packets(0, only=[0, 2, 4, 6])}]})


def test_a_draw_at_exactly_the_front_share_floor_is_accepted():
    """FRONT_MIN is a floor, not a bar to clear: a draw matched on exactly half its in-view front faces is
    accepted."""
    (d,) = P.place(_half_drawn()).draws
    assert (d.front, d.evidence, len(d.ties)) == (P.FRONT_MIN, 4, 4)


def test_place_hands_its_bars_to_identify():
    """``place(e_min=, front_min=)`` are the bars ``identify`` accepts at (S6's controls turn them): the same
    half-drawn ring is refused above either bar and accepted at both."""
    cap = _half_drawn()
    assert len(P.place(cap).draws) == 1 and len(P.place(cap, e_min=4, front_min=0.5).draws) == 1
    for bars in ({"front_min": 0.6}, {"e_min": 5}):
        pl = P.place(cap, **bars)
        assert pl.draws == [] and [m["class"] for m in pl.misses] == ["stale_link_only"], bars
        assert (pl.misses[0]["evidence"], pl.misses[0]["front"]) == (4, 0.5)


# ================================================================ the tiers past T2
def test_t4_reads_a_slots_record_of_the_rows_before():
    """A slot switched records at row 1, but the unlinked draw there still shows the record it named at row 0:
    T3 (row 1's record) refuses, T4 (the slot's record a row back) places it -- lag 1."""
    w = World([ring(), ring(5, r0=200, r1=500)])
    cap = w.cast({0: [{"stale": (4, 0, None)}],
                  1: [{"gap": PS.SEPARATOR}, {"matrix": M()}, {"packets": w.packets(0)}, {"stale": (4, 1, None)}]})
    (d,) = P.place(cap).draws
    assert (d.row, d.record, d.tier, d.lag, d.slot) == (1, 0, "T4", 1, None)


def test_t4_reads_a_slots_record_two_rows_back_too():
    """The slot names three records on rows 0-2; row 2's unlinked draw shows the one it named TWO rows back. T3
    (row 2's record) and T4's one-row-back record refuse; T4 two rows back places it, at lag 2 -- not left to T5,
    and not counted as a one-tick-late draw (``lag1``)."""
    w = World([ring(), ring(5, r0=200, r1=500), ring(6, r0=1500, r1=1900)])
    cap = w.cast({0: [{"stale": (4, 0, None)}], 1: [{"stale": (4, 1, None)}],
                  2: [{"gap": PS.SEPARATOR}, {"matrix": M()}, {"packets": w.packets(0, row=2)},
                      {"stale": (4, 2, None)}]})
    pl = P.place(cap)
    (d,) = pl.draws
    assert (d.row, d.record, d.tier, d.lag, d.slot, len(d.ties)) == (2, 0, "T4", 2, None, 8)
    assert pl.counts["draws"]["lag1"] == 0 and pl.counts["draws"]["by_tier"] == {"T4": 1}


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


def test_the_prefilter_passes_at_exactly_its_share():
    """PREFILTER_SHARE is a floor: four quads (16 vertices, every one a sample), two of them drawn -- exactly 8 of
    the 16 samples land on a packet corner, and the candidate is scored; one quad drawn (4 of 16) is refused."""
    verts = [p for x in (-1500, -500, 500, 1500) for p in _quad(x, 0)]
    faces = [("FT4", tuple(range(4 * k, 4 * k + 4)), True) for k in range(4)]
    w = World([(verts, faces)])
    assert P._samples(len(verts)) == list(range(16)) and P.PREFILTER_SAMPLES == 16

    def passes(shown):
        cap = w.cast({1: [{"gap": PS.SEPARATOR}, {"matrix": M()}, {"packets": w.packets(0, only=shown)}]})
        joins = P.join_records(cap)
        (h,) = P.heads(cap, 1, joins, None)
        fam = P.families(cap.container, joins)[0]
        return P.prefilter(CAMS[1], h, fam, P.record_positions(w.records[0]), P.WindowIndex.read(cap, h.window))
    assert passes([0, 2]) and not passes([1])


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


def _late_copy(w, snaps, t):
    """Row 2 SHOWS snapshot 1 (record 1, the one its slot named on row 1), at ``t``."""
    faces = PS.geom_faces(w.blob, w.bases[1], True)
    return {"packets": PS.draw_packets(CAMS[2], [(IDENT, t)], snaps[0], faces)}


def test_an_exploded_copy_before_its_link_is_drawn_one_tick_late_through_t2():
    """Two copies on row 2, the slot linked at the last (naming snapshot 2): the earlier copy is found through
    T2 -- and T2 offers the slot's one-tick-late record first, as T1 does, so it places the snapshot the row
    SHOWS (record 1, lag 1), not T3's."""
    w, recs, snaps = _exploded_world()
    a, b = (-1500, 0, 0), (1500, 0, 0)
    cap = PS.arena_cast(w.blob, recs, {
        1: [{"stale": (4, 1, None)}],
        2: [{"gap": PS.SEPARATOR}, {"matrix": M(a)}, _late_copy(w, snaps, a),
            {"gap": PS.SEPARATOR}, {"matrix": M(b), "slots": [(4, 2)]}, _late_copy(w, snaps, b)]})
    pl = P.place(cap)
    assert [(d.tier, d.record, d.lag, d.slot, len(d.ties)) for d in pl.draws] == [
        ("T2", 1, 1, None, 10), ("T1", 1, 1, 4, 10)]


def test_an_unlinked_exploded_draw_is_drawn_one_tick_late_through_t3():
    """No head is linked on row 2 (the slot's pointer is elsewhere): the draw is found through T3, the tick's
    active slots -- and T3 offers each slot's one-tick-late record first too (record 1, lag 1), before T4 would
    find it one row back."""
    w, recs, snaps = _exploded_world()
    cap = PS.arena_cast(w.blob, recs, {
        1: [{"stale": (4, 1, None)}],
        2: [{"gap": PS.SEPARATOR}, {"matrix": M()}, _late_copy(w, snaps, (0, 0, 0)), {"stale": (4, 2, None)}]})
    (d,) = P.place(cap).draws
    assert (d.tier, d.record, d.lag, d.slot, len(d.ties)) == ("T3", 1, 1, None, 10)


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


def test_a_misses_best_candidate_is_the_one_with_the_most_evidence():
    """A miss names the candidate with the most EVIDENCE (then front share, then claims), not the most claims: A
    matched two of its ring faces (evidence 2, 2 claims); B -- A's first face plus six collapsed faces -- one
    informative face and its six collapsed ones (evidence 1, 7 claims). Neither is accepted; A is the best."""
    v4, f4 = ring(4)
    pts = [(-2000 + 400 * k, 1800, 0) for k in range(6)]
    vb = v4[:4] + [p for p in pts for _ in range(4)]
    fb = [f4[0]] + [("FT4", tuple(4 + 4 * k + j for j in range(4)), True) for k in range(6)]
    w = World([(v4, f4), (vb, fb)])
    window = w.packets(0, only=[0, 1]) + w.packets(1, only=range(1, 7))
    cap = w.cast({1: [{"gap": PS.SEPARATOR}, {"matrix": M()}, {"packets": window},
                      {"stale": (4, 1, None)}, {"stale": (5, 0, None)}]})    # T3 scores B first, then A
    pl = P.place(cap)
    assert pl.draws == []
    (m,) = pl.misses
    assert (m["class"], m["geom"], m["evidence"], m["front"], m["claims"]) == ("unmatched", w.bases[0], 2, 0.5, 2)
    (h,) = P.heads(cap, 1, pl.joins, None)
    b = P.score(CAMS[1], h, pl.families[1], P.record_positions(w.records[1]), P.WindowIndex.read(cap, h.window))
    assert (b.evidence, b.claims) == (1, 7)


def test_place_counts_heads_with_packets_with_polygons_and_every_miss_class():
    """One linked draw and a head of every miss class -- two of them ``no_packets``: one whose window holds a
    returned NON-polygon packet only, one with nothing after it. ``with_packets`` counts the heads with any
    packet, ``with_polys`` (the identified share's denominator) the draws and the misses with a polygon."""
    w = World([ring(), ring(5, r0=200, r1=500)])
    a = w.bases[0]
    clamped = PS.packet(0x2C, [(1023, -1024)] * 4)
    e1 = PS.E1_TAIL[4:]                                   # a returned packet body: a GP0 E1 texpage word
    lay = [{"gap": PS.SEPARATOR}, {"matrix": M((-1500, 0, 0)), "slots": [(7, 0)]},
           {"packets": w.packets(0, (-1500, 0, 0))},
           {"gap": PS.SEPARATOR}, {"matrix": M((0, 900, 0))}, {"packets": w.packets(0, (0, 900, 0), only=[3, 4])},
           {"gap": PS.SEPARATOR}, {"matrix": M((9, 9, 9))}, {"packets": [clamped, clamped]},
           {"gap": PS.SEPARATOR}, {"matrix": M((5, 5, 5))}, {"packets": [e1]},
           {"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, 1)]}, {"packets": w.packets(0, only=[0, 1, 2])},
           {"gap": PS.SEPARATOR}, {"matrix": M((7, 7, 7))}]
    pl = P.place(w.cast({1: lay}))
    assert [(m["kind"], m["class"], m["packets"], m["polys"]) for m in pl.misses] == [
        ("scan", "unmatched", 2, 2), ("scan", "clamp_only", 2, 2), ("scan", "no_packets", 1, 0),
        ("link", "stale_link_only", 3, 3), ("scan", "no_packets", 0, 0)]
    assert pl.counts["draws"] == {"heads": 6, "with_packets": 5, "with_polys": 4, "identified": 1,
                                  "by_tier": {"T1": 1}, "linked": 1, "link_overruled": 0, "lag1": 0,
                                  "stacked": 0, "twin_unresolved": 0}
    assert pl.counts["unidentified"] == {
        "heads": 5, "window_prims": 7,
        "by_class": {"no_packets": 2, "clamp_only": 1, "stale_link_only": 1, "unmatched": 1},
        "by_geom": {"%#x" % a: 2, "none": 1}}
    assert pl.counts["claims"] == {"props": 8, "creature_window": 0, "window_unclaimed": 8, "pre": 0}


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


def test_a_draw_of_a_record_whose_twins_nothing_parted_is_counted():
    """Two identical GEOM blocks and no delta to part them: the record joins the lower base, flagged
    (``twin_unresolved``); its draw is placed, and counted so (the manifest's ``twin_unresolved``)."""
    blk = PS.geom_block([ring()])
    blob, (a, b) = PS.container([(2, [blk, blk])])
    rec = PS.record(blob, b, enc=PS.enc_of(blob, b))
    faces = PS.geom_faces(blob, b)
    pk = PS.draw_packets(CAMS[1], [(IDENT, (0, 0, 0))], PS.container_positions(blob, b), faces)
    pl = P.place(PS.arena_cast(blob, [rec], {1: [{"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, 0)]},
                                                 {"packets": pk}]}))
    assert pl.joins == [P.Join(a, (b,), "lowest", False)]
    (d,) = pl.draws
    assert (pl.families[d.family].geom, len(d.ties)) == (a, 8)
    assert pl.counts["draws"]["twin_unresolved"] == 1


@pytest.mark.parametrize("emit", PS.EMITS)
def test_the_tick_wide_control_reads_the_whole_row_creature_window_and_pre_included(emit):
    """G5e-x's control is claims WITHOUT THE SPLIT: every head's window is the whole row -- the creature's window
    and ``pre`` too, in ARENA order. A draw whose faces were also drawn before every head (faces 0-3) and in the
    creature's window (faces 4-7) ties, tick-wide, to those earlier packets (THE TIE ORDER: lowest offset among
    the exact -- listed reversed too, where its own packets have the lower ``cap.prims`` indices), and G5e-x
    counts them; split, it ties to its own window only."""
    w = World([ring()])
    lay = [{"packets": w.packets(0, only=range(4))}, {"gap": PS.SEPARATOR}, {"creature": True},
           {"packets": w.packets(0, only=range(4, 8))},
           {"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, 0)]}, {"packets": w.packets(0)}]
    cap = w.cast({1: lay}, nb=3, emit=emit)
    pl, audit = _place(cap)
    (d,) = pl.draws
    assert set(d.ties.values()) == set(pl.windows[(1, d.off)]) and len(d.ties) == 8
    assert (audit["creature"], audit["pre"]) == (0, 0) and len(pl.pre[1]) == 4 and len(pl.creature_window[1]) == 4
    wide, waudit = _place(cap, tick_wide=True)
    (dw,) = wide.draws
    assert set(dw.ties.values()) == set(pl.pre[1]) | set(pl.creature_window[1])
    assert waudit == {"ties": 8, "packets": 8, "double": 0, "outside": 0, "creature": 4, "pre": 4}


# ================================================================ THE TIE ORDER
def _face(*corners, no_cull=True):
    """One quad (or triangle) family whose vertices sit at the screen points ``corners`` (view z 500), and
    those points."""
    scr = [(x, y, 500) for x, y in corners]
    fam = P.Family(0, False, 1, ({"no_cull": no_cull},), (tuple(range(len(corners))),), (0,) * len(corners))
    return fam, scr


def _moved(pts, *by):
    """``pts`` with corner j moved by ``by[j]`` (missing: not moved)."""
    return tuple((x + (by[j][0] if j < len(by) else 0), y + (by[j][1] if j < len(by) else 0))
                 for j, (x, y) in enumerate(pts))


QUAD = ((100, 100), (180, 100), (100, 180), (180, 180))


@pytest.mark.parametrize("window, want", [
    # the first corner exact but the other three 1 px off (3) against the first corner 1 px right (1)
    ([(5, _moved(QUAD, (0, 0), (1, 0), (1, 0), (1, 0))), (6, _moved(QUAD, (1, 0)))], 6),
    # 1 px left (the S4 order's first key) before the exact packet: the exact one
    ([(5, _moved(QUAD, (-1, 0))), (6, QUAD)], 6),
    # 1 px up-left on every corner (8) against 1 px off on one inner corner (1)
    ([(5, _moved(QUAD, (-1, -1), (-1, -1), (-1, -1), (-1, -1))), (6, _moved(QUAD, (0, 0), (0, 0), (0, 1)))], 6),
    # two corners 1 px off (2) and one corner 1 px off diagonally (2): equally near, so the arena's first
    ([(5, _moved(QUAD, (0, 0), (1, 0), (0, 1))), (6, _moved(QUAD, (0, 0), (1, 1)))], 5),
    # THE FIRST CORNER (the index carries its distance): 1 px off diagonally (2), against 1 px off on one other
    # corner (1) -- and against 1 px off on the first corner itself (1) -- each way the diagonal runs
    ([(5, _moved(QUAD, (1, -1))), (6, _moved(QUAD, (0, 0), (0, 1)))], 6),
    ([(5, _moved(QUAD, (-1, 1))), (6, _moved(QUAD, (0, 0), (0, 0), (0, 0), (1, 0)))], 6),
    ([(5, _moved(QUAD, (1, 1))), (6, _moved(QUAD, (1, 0)))], 6),
    ([(5, _moved(QUAD, (-1, -1))), (6, _moved(QUAD, (0, -1)))], 6),
])
def test_a_face_takes_the_nearest_packet_summed_over_its_corners(window, want):
    """THE TIE ORDER, second key: of the packets within TOL of every corner, a face takes the one whose corners
    lie nearest, |dx| + |dy| summed over ALL its corners (at TOL 1, the summed squared distance) -- not the
    first in the key's -1..+1 order, and not the nearest first corner. The first corner counts the same way:
    a diagonal pixel is 2 there too (the index carries that distance, apart from the other corners')."""
    fam, scr = _face(*QUAD)
    ties, ev, _fh, _fn = P._match(scr, fam, P.WindowIndex(window))
    assert ties == {0: want} and ev == 1


def test_a_face_takes_the_lowest_offset_among_equally_near_packets():
    """THE TIE ORDER, last key: equally near packets go by ARENA order (the window's order), not by ``cap.prims``
    index -- here 1 px right on the first corner (first in the arena, prims index 9) against 1 px down on it
    (prims index 4, which the S4 order read first)."""
    fam, scr = _face(*QUAD)
    right, down = _moved(QUAD, (1, 0)), _moved(QUAD, (0, 1))
    assert P._match(scr, fam, P.WindowIndex([(9, right), (4, down)]))[0] == {0: 9}
    assert P._match(scr, fam, P.WindowIndex([(4, down), (9, right)]))[0] == {0: 4}
    assert P._match(scr, fam, P.WindowIndex([(9, QUAD), (4, QUAD)]))[0] == {0: 9}


def _twice(w, first, then):
    """Record 0's faces drawn twice in one window, every corner moved by ``first``, then by ``then``."""
    pos = P.record_positions(w.records[0])
    return [PS.draw_packets(CAMS[1], [(IDENT, (0, 0, 0))], pos, w.faces(0), nudge=(by,)) for by in (first, then)]


@pytest.mark.parametrize("emit", PS.EMITS)
def test_equally_near_packets_go_by_arena_offset_not_by_capture_order(emit):
    """THE TIE ORDER's last key, end to end: the window lists its packets in ARENA order (``Arena``, then
    ``WindowIndex.read``), whatever order the capture lists them in -- a real capture's is the ordering table's.
    Every face drawn 1 px right, then 1 px down (equally near, 4 each): each face ties to its right copy, the
    lower offset -- listed reversed too, where the lower ``cap.prims`` index is the down copy."""
    w = World([ring(6)])
    right, down = _twice(w, (1, 0), (0, 1))
    cap = w.cast({1: [{"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, 0)]}, {"packets": right + down}]},
                 emit=emit)
    pl, audit = _place(cap)
    (d,) = pl.draws
    window = pl.windows[(1, d.off)]
    offs = [cap.prim_off[i] for i in window]
    assert offs == sorted(offs) and (window[0] < window[-1]) == (emit == "arena")
    assert [d.ties[f] for f in sorted(d.ties)] == list(window[:6]) and d.evidence == 6
    assert audit["double"] == 0 and pl.counts["claims"]["window_unclaimed"] == 6


def test_a_claimed_packet_is_never_taken_again_however_near():
    """THE TIE ORDER, first key: a packet an earlier face claimed is out, however near -- three coincident faces
    against an exact packet and a 1 px one: the first face takes the exact packet, the second the other, the
    third none (no packet is tied twice)."""
    scr = [(x, y, 500) for x, y in QUAD]
    fam = P.Family(0, False, 1, ({"no_cull": True},) * 3, ((0, 1, 2, 3),) * 3, (0,) * 4)
    near = _moved(QUAD, (0, 0), (1, 0))
    for window in ([(5, QUAD), (6, near)], [(6, near), (5, QUAD)]):
        ties, ev, _fh, fn = P._match(scr, fam, P.WindowIndex(window))
        assert ties == {0: 5, 1: 6} and (ev, fn) == (2, 3), window


@pytest.mark.parametrize("emit", PS.EMITS)
def test_a_draws_ties_are_its_own_exact_packets_not_a_shadow_a_pixel_off(emit):
    """R5c binds each face to its tied packet: a draw whose window holds, before its own packets, a shadow of
    every face 1 px to the left (the S4 order read those first) ties every face to its own exact packet --
    whatever order the capture lists them in."""
    w = World([ring(6)])
    shadow, own = _twice(w, (-1, 0), (0, 0))
    cap = w.cast({1: [{"gap": PS.SEPARATOR}, {"matrix": M(), "slots": [(4, 0)]}, {"packets": shadow + own}]},
                 emit=emit)
    pl = P.place(cap)
    (d,) = pl.draws
    window = pl.windows[(1, d.off)]
    assert [d.ties[f] for f in sorted(d.ties)] == list(window[6:]) and d.evidence == 6
    assert pl.counts["claims"]["window_unclaimed"] == 6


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

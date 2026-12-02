"""R5b's prop gates (``gate_props``: G5c / G5e, their controls and the mutations) on synthetic casts -- no game byte.

A capture is built by the kit's own synthetic builder (``tests/_props_synth``: packets where the plugin's integer
GTE puts each draw's faces), placed and written by the kit (``props.place`` / ``tracks`` / ``attach`` through
``glb.cast_document``), then gated the way ``view_gates g5`` gates a real cast: the written glb read back as a
viewer reads it, against the raw capture. A faithful cast passes every part; each mutation of the written file
fails the part named for it; and the gate's own pieces (the corner matcher, the deficit, the raw windows, the
re-quantised pose) are pinned against plain restatements.
"""
from __future__ import annotations

import functools
import struct
import sys
from collections import Counter
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")

_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO / "ff9mapkit"))
import ff9mapkit

# study tests silently import the MAIN repo's kit unless pinned (memory: project-ff9-study-scripts-pin-main-repo)
assert Path(ff9mapkit.__file__).resolve().is_relative_to(_REPO), ff9mapkit.__file__

from ff9mapkit.summons.view import camera as CAM
from ff9mapkit.summons.view import glb as GLB
from ff9mapkit.summons.view import props as P
from tests import _props_synth as PS
from tests import test_summon_view_props_identify as TI

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gate_props as GP

IDENT = PS.IDENT
N_ROWS = 6
#: the plain world's rows: enough that a node shown on row r was shown STALE_KEYS rows before
PLAIN_ROWS = 12


def _alternating(faces):
    """Every other face wound the other way: a culled ring the plugin draws only half of."""
    return [(k, (v[1], v[0], v[3], v[2]) if len(v) == 4 else (v[1], v[0], v[2]), nc) if i % 2 else (k, v, nc)
            for i, (k, v, nc) in enumerate(faces)]


def _front(cam, r9, t, verts, faces):
    scr = P.project(cam, ((*r9, *t),), [0] * len(verts), verts)
    return [i for i, (_k, v, nc) in enumerate(faces) if nc or P._cross([scr[c] for c in v]) > 0]


def _plain_world():
    """G0: a CULLED ring of 16 quads, every other one turned away; G1: a NO-CULL fan of 12 triangles. Two slots draw
    them on rows 1-10, each moving; the plugin emits only G0's front-class faces."""
    v0, f0 = PS.ring(16)
    f0 = _alternating(f0)
    v1, f1 = PS.ring(12, kind="FT3", no_cull=True, r0=300, r1=900)
    w = TI.World([(v0, f0), (v1, f1)])
    cams = PS.cams(PLAIN_ROWS)
    lay = {}
    for row in range(1, PLAIN_ROWS - 1):
        t0, t1 = (60 * row, 0, 0), (-900, 80 * row, 40)
        lay[row] = [{"gap": PS.SEPARATOR}, {"matrix": TI.M(t0), "slots": [(4, 0)]},
                    {"packets": PS.draw_packets(cams[row], [(IDENT, t0)], v0,
                                                [w.faces(0)[i] for i in _front(cams[row], IDENT, t0, v0, f0)])},
                    {"gap": PS.SEPARATOR}, {"matrix": TI.M(t1), "slots": [(5, 1)]},
                    {"packets": PS.draw_packets(cams[row], [(IDENT, t1)], v1, w.faces(1))}]
    return w.cast(lay, n=PLAIN_ROWS)


def _exploded_world():
    """Shiva's shape: an exploded fan whose slot names snapshots 1, 2, 3, 3, 1 on rows 1-5, each row drawing the one
    named a row before (THE EXPLODED LAW)."""
    w, recs, snaps = TI._exploded_world()
    faces = PS.geom_faces(w.blob, w.bases[1], True)
    cams = PS.cams(N_ROWS)
    named = {1: 1, 2: 2, 3: 3, 4: 3, 5: 1}
    shows = {1: 0, 2: 0, 3: 1, 4: 2, 5: 2}
    lay = {row: [{"gap": PS.SEPARATOR}, {"matrix": TI.M(), "slots": [(4, named[row])]},
                 {"packets": PS.draw_packets(cams[row], [(IDENT, (0, 0, 0))], snaps[shows[row]], faces)}]
           for row in named}
    return PS.arena_cast(w.blob, recs, lay, n=N_ROWS)


def _mirrored_world():
    """THE MIRROR LAW's shape (Odin, ef186): a CULLED ring of 16 quads, every other one turned away, drawn by one
    slot plain on most rows and MIRRORED (x negated) on rows 4-6; the plugin emits only the faces whose y-down
    screen cross is > 0 under the matrix it draws with."""
    verts, f0 = PS.ring(16)
    faces = _alternating(f0)
    w = TI.World([(verts, faces)])
    cams = PS.cams(PLAIN_ROWS)
    mir = (-4096, 0, 0, 0, 4096, 0, 0, 0, 4096)
    lay = {}
    for row in range(1, PLAIN_ROWS - 1):
        r9 = mir if row in (4, 5, 6) else IDENT
        t = (40 * row, -20, 10)
        lay[row] = [{"gap": PS.SEPARATOR}, {"matrix": TI.M(t, r9), "slots": [(4, 0)]},
                    {"packets": PS.draw_packets(cams[row], [(r9, t)], verts,
                                                [w.faces(0)[i] for i in _front(cams[row], r9, t, verts, faces)])}]
    return w.cast(lay, n=PLAIN_ROWS)


def _colocated_world():
    """Two GEOMs drawn at ONE pose (Shiva's co-located shards): a culled ring and a no-cull fan, each by its own
    slot, on rows 1-10."""
    v0, f0 = PS.ring(16)
    f0 = _alternating(f0)
    v1, f1 = PS.ring(12, kind="FT3", no_cull=True, r0=300, r1=900)
    w = TI.World([(v0, f0), (v1, f1)])
    cams = PS.cams(PLAIN_ROWS)
    lay = {}
    for row in range(1, PLAIN_ROWS - 1):
        t = (60 * row, 0, 0)
        lay[row] = [{"gap": PS.SEPARATOR}, {"matrix": TI.M(t), "slots": [(4, 0)]},
                    {"packets": PS.draw_packets(cams[row], [(IDENT, t)], v0,
                                                [w.faces(0)[i] for i in _front(cams[row], IDENT, t, v0, f0)])},
                    {"gap": PS.SEPARATOR}, {"matrix": TI.M(t), "slots": [(5, 1)]},
                    {"packets": PS.draw_packets(cams[row], [(IDENT, t)], v1, w.faces(1))}]
    return w.cast(lay, n=PLAIN_ROWS)


def _folded_world():
    """A culled ring of 16 quads, every other one turned away, each FOLDED: its fourth corner pulled inside the
    first triangle (``c0 + (c1 - c0) / 4 + (c2 - c0) / 4``), so where the plugin draws a quad (its first triangle
    front) the second triangle ``c1 c3 c2`` faces away on screen. One slot draws it on rows 1-10."""
    verts, f0 = PS.ring(16)
    verts = list(verts)
    for _k, v, _nc in f0:
        c0, c1, c2 = (verts[i] for i in v[:3])
        verts[v[3]] = tuple(round(c0[j] + (c1[j] - c0[j]) / 4 + (c2[j] - c0[j]) / 4) for j in range(3))
    faces = _alternating(f0)
    w = TI.World([(verts, faces)])
    cams = PS.cams(PLAIN_ROWS)
    lay = {}
    for row in range(1, PLAIN_ROWS - 1):
        t = (60 * row, 0, 0)
        lay[row] = [{"gap": PS.SEPARATOR}, {"matrix": TI.M(t), "slots": [(4, 0)]},
                    {"packets": PS.draw_packets(cams[row], [(IDENT, t)], verts,
                                                [w.faces(0)[i] for i in _front(cams[row], IDENT, t, verts, faces)])}]
    return w.cast(lay, n=PLAIN_ROWS)


def _exploded_still_world():
    """The exploded fan under a STILL matrix for ten rows, its snapshots changing (each row drawing the one its slot
    named a row before): only the morph weights move it, so G5c-v's stale control -- which reads the TRS -- has
    nothing to test, while STALE-6 (TRS and weights) sees the node move."""
    w, recs, snaps = TI._exploded_world()
    faces = PS.geom_faces(w.blob, w.bases[1], True)
    cams = PS.cams(PLAIN_ROWS)
    named = dict(enumerate((1, 2, 3, 3, 1, 2, 1, 3, 2, 2), start=1))
    shows = {row: named[max(row - 1, 1)] - 1 for row in named}
    lay = {row: [{"gap": PS.SEPARATOR}, {"matrix": TI.M(), "slots": [(4, named[row])]},
                 {"packets": PS.draw_packets(cams[row], [(IDENT, (0, 0, 0))], snaps[shows[row]], faces)}]
           for row in named}
    return PS.arena_cast(w.blob, recs, lay, n=PLAIN_ROWS)


def _written(cap, tmp_path, name="cast.glb"):
    keys = CAM.camera_track(cap.camera)[0]
    frames = [k.frame for k in keys]
    pl = P.place(cap)
    trs = P.tracks(pl, frames)
    gltf, blob = GLB.cast_document(keys, effect=999, props=functools.partial(P.attach, pl=pl, trs=trs,
                                                                               key_frames=frames))
    return pl, GLB.write(gltf, blob, tmp_path / name)


@pytest.fixture(scope="module")
def plain(tmp_path_factory):
    cap = _plain_world()
    pl, path = _written(cap, tmp_path_factory.mktemp("plain"))
    return cap, pl, path, GP.gate_cast(cap, path, pl)


@pytest.fixture(scope="module")
def exploded(tmp_path_factory):
    cap = _exploded_world()
    pl, path = _written(cap, tmp_path_factory.mktemp("exploded"))
    return cap, pl, path, GP.gate_cast(cap, path, pl)


@pytest.fixture(scope="module")
def mirrored(tmp_path_factory):
    cap = _mirrored_world()
    pl, path = _written(cap, tmp_path_factory.mktemp("mirrored"))
    return cap, pl, path, GP.gate_cast(cap, path, pl)


VERDICT_PARTS = ("map", "v", "p", "k", "o", "o_m", "e_p", "e_c")


# ================================================================ a faithful cast passes every part
@pytest.mark.parametrize("world", ["plain", "exploded", "mirrored"])
def test_a_faithful_cast_passes_every_part(world, request):
    _cap, pl, _path, r = request.getfixturevalue(world)
    assert len(pl.draws) >= 5
    assert r["verdict"] == {k: True for k in VERDICT_PARTS}, r["verdict"]
    assert r["map"]["failures"] == 0 and r["map"]["nodes"] >= 1
    assert r["p1"] == 1.0 and r["v_found"] == r["v_n"] == len(pl.draws)
    assert r["e_c"]["claims"] == sum(len(d.ties) for d in pl.draws) == r["e_c"]["found"]
    assert r["o"] == 1.0 and r["e_deficit"] == 0


def test_the_plain_cast_exercises_both_cull_classes_and_culled_back_faces(plain):
    _cap, _pl, _path, r = plain
    st = r["stat"]
    assert st["o_cull"] > 0 and st["o_nc"] > 0                    # culled and no-cull triangles both scored
    assert 0 < st["nc_cand1"] < st["cand1"]                       # front culled candidates and no-cull ones
    assert r["k_n"] > 0                                           # node-keys with >= 8 candidates


def test_the_exploded_cast_maps_its_morph_targets_to_capture_records(exploded):
    _cap, _pl, _path, r = exploded
    assert r["map"]["exploded"] == 1 and r["map"]["targets"] == 2 and r["map"]["failures"] == 0


def test_the_controls_fail_on_a_faithful_cast(plain):
    _cap, _pl, _path, r = plain
    c = r["ctl"]
    assert c["nudge_n"] > 0 and c["nudge"] <= GP.NUDGE_MAX
    assert c["stale_moved"] > 0 and c["stale_n"] > 0 and c["stale"] <= GP.STALE_MAX
    assert c["v_stale"][1] > 0 and c["v_stale"][0] == 0
    assert c["wrong"][1] > 0 and c["wrong"][0] == 0


# ================================================================ each mutation fails its part
@pytest.mark.parametrize("kind, part", [
    ("reversed_indices", "o"), ("negated_scale", "v"), ("position_shifted", "map"), ("sibling_mesh", "map"),
    ("triangles_dropped", "map"), ("keys_late", "v"), ("forced_hidden", "e_c"), ("duplicated_node", "e_p")])
def test_each_mutation_of_the_written_file_fails_its_part(plain, tmp_path, kind, part):
    cap, pl, path, _r = plain
    mp = GP.mutate(path, kind, tmp_path / (kind + ".glb"))
    r = GP.gate_cast(cap, mp, pl, controls=False)
    assert not r["verdict"][part], (kind, r["verdict"])
    if kind == "reversed_indices":
        assert r["o"] <= GP.G5C_O_REVERSED_MAX
    if kind == "forced_hidden":
        assert r["e_c"]["unsupported"] == 1 and not r["verdict"]["map"]   # and the node's ff9_draws disagree


def test_weights_one_key_late_fail_the_exploded_cast(exploded, tmp_path):
    cap, pl, path, _r = exploded
    mp = GP.mutate(path, "weights_late", tmp_path / "w.glb")
    r = GP.gate_cast(cap, mp, pl, controls=False)
    assert not r["verdict"]["p"] and not r["verdict"]["e_c"]


def test_weights_late_has_nothing_to_mutate_without_morph_weights(plain, tmp_path):
    _cap, _pl, path, _r = plain
    assert GP.mutate(path, "weights_late", tmp_path / "w.glb") is None
    assert GP.mutate(path, "mirror_unwound", tmp_path / "m.glb") is None     # and no mirrored node to wind back


# ================================================================ THE MIRROR LAW, gated
def test_the_mirrored_node_keys_are_scored_under_the_determinant_rule(mirrored):
    """The faithful mirrored cast: its mirrored node (a negative world determinant) wears the family's mesh wound
    the other way, and under glTF's determinant rule every written triangle of it agrees with the packet's class --
    scored in G5c-o AND under THE MIRROR LAW's own bar; its candidates are the faces the plugin drew (p1 1.0)."""
    _cap, pl, _path, r = mirrored
    assert sum(1 for d in pl.draws if P.mirrored(d)) == 3 and r["mir_node_keys"] == 3
    mo, mn = r["o_mirrored"]
    assert mn > 0 and mo == mn and r["o_mir"] == 1.0
    assert r["o_n"] > mn                                           # the plain node-keys' triangles are in G5c-o too
    assert r["stat"]["o_cull"] >= r["stat"]["mir_o_cull"] > 0       # ... and the mirrored ones counted there as well
    assert r["p1"] == 1.0 and r["wound_off"] == 0


def test_a_mirror_wound_back_the_plain_way_fails_the_mirror_bar_and_its_back_faces_miss(mirrored, tmp_path,
                                                                                         monkeypatch):
    """The file S5 wrote: the mirrored node's mesh wound the plain way. Under the determinant rule the viewer then
    shows the faces the plugin culled and hides the ones it drew: THE MIRROR LAW's G5c-o falls to 0, and those back
    faces are CANDIDATES that miss -- the flip split, winding-free, never sets them aside (it compares the integer
    camera with the float camera at the same corners, not with the viewer's front)."""
    cap, pl, path, r = mirrored
    mp = GP.mutate(path, "mirror_unwound", tmp_path / "unwound.glb")
    m = GP.gate_cast(cap, mp, pl, controls=False)
    assert not m["verdict"]["o_m"] and m["o_mirrored"][0] == 0 < m["o_mirrored"][1]
    assert m["o"] < r["o"]                                          # counted in G5c-o too, never only apart
    assert not m["verdict"]["p"] and m["p1"] < r["p1"]
    assert m["flip"] == r["flip"] and m["wound_off"] > 0
    # winding-free whatever the sliver bound: with no bound at all the back faces still miss
    monkeypatch.setattr(GP, "FLIP_HEIGHT_MAX", float("inf"))
    u = GP.gate_cast(cap, mp, pl, controls=False)
    assert not u["verdict"]["p"] and u["p1"] == m["p1"]


def test_the_mirror_bar_is_vacuous_without_a_mirrored_triangle_and_binds_with_one(plain):
    _cap, _pl, _path, r = plain
    assert r["o_mirrored"] == (0, 0) and r["verdict"]["o_m"]
    v = dict(r, o_mirrored=(97, 100), o_mir=0.97)
    assert not GP.verdicts(v, 999)["o_m"]
    v = dict(r, o_mirrored=(98, 100), o_mir=0.98)
    assert GP.verdicts(v, 999)["o_m"]


def test_g5e_c_fails_a_written_draw_left_with_no_claim_re_found_whatever_the_rate(plain):
    _cap, _pl, _path, r = plain
    v = dict(r, e_c=dict(r["e_c"], rate=0.995, unsupported=1))
    assert not GP.verdicts(v, 999)["e_c"]
    assert GP.verdicts(dict(r, e_c=dict(r["e_c"], rate=0.995, unsupported=0)), 999)["e_c"]


# ================================================================ the controls' own rules
def test_a_sibling_at_the_same_pose_is_caught_by_g5e_p_never_aliased_away(tmp_path):
    """WRONG GEOM aliases a swap against the node's OWN packets only: worn with its co-located sibling's mesh, a
    node lands on the sibling's packets -- a draw written twice, which G5e-p catches. Aliased against every written
    packet instead, the swap would vanish as indistinct."""
    cap = _colocated_world()
    pl, path = _written(cap, tmp_path)
    r = GP.gate_cast(cap, path, pl)
    assert all(r["verdict"].values()), r["verdict"]
    c = r["ctl"]
    assert c["wrong"][1] > 0 and c["wrong_by_e"] == c["wrong"][1] and c["wrong"][0] == 0
    assert c["wrong_indistinct"] == 0 and c["wrong_doubled"] == 0


@pytest.mark.parametrize("challenge", [True, False])
def test_a_subset_written_where_its_superset_was_drawn_leaves_a_wrong_geom_survivor(tmp_path, monkeypatch, challenge):
    """THE WRONG-GEOM CONTROL's calibration (Ark's 0x132d50 inside 0x119b4c, found by it): Z (16 no-cull faces) is
    drawn unlinked before a linked copy of Y (Z's first four) and a linked copy of Z. Without THE WHOLE CHALLENGE
    the export writes Y there (T2, whole on its four); the node worn as Z then lands, face by face, on Z's other
    twelve packets -- packets no written face hits, alone: a SURVIVOR. With it, Z is written there and nothing
    survives."""
    if not challenge:
        monkeypatch.setattr(P, "WHOLE_CHALLENGE", False)
    v, f = PS.ring(16, no_cull=True)
    w = TI.World([(v, f), (v[:16], f[:4])])
    cams = PS.cams(PLAIN_ROWS)
    lay = {}

    def drawn(i, t, row):
        return PS.draw_packets(cams[row], [(IDENT, t)], v if i == 0 else v[:16], w.faces(i))
    for row in range(1, PLAIN_ROWS - 1):
        t0, t1, t2 = (-1500, 60 * row, 0), (0, 60 * row, 0), (1500, 60 * row, 0)
        lay[row] = [{"gap": PS.SEPARATOR}, {"matrix": TI.M(t0)}, {"packets": drawn(0, t0, row)},
                    {"gap": PS.SEPARATOR}, {"matrix": TI.M(t1), "slots": [(4, 1)]}, {"packets": drawn(1, t1, row)},
                    {"gap": PS.SEPARATOR}, {"matrix": TI.M(t2), "slots": [(5, 0)]}, {"packets": drawn(0, t2, row)}]
    cap = w.cast(lay, n=PLAIN_ROWS)
    pl, path = _written(cap, tmp_path)
    r = GP.gate_cast(cap, path, pl)
    c = r["ctl"]
    if challenge:
        assert c["wrong"][0] == 0 and all(r["verdict"].values()), (c["wrong"], r["verdict"])
    else:
        assert c["wrong"][0] > 0
        assert all(x[5] > 0 for x in c["wrong_past"])                # each survivor lands faces alone on them

    """The exploded fan under a still matrix: STALE-6 (the node's TRS and weights six keys back) sees it move, while
    G5c-v's stale control -- the TRS six keys back on the CURRENT vertices -- moves nothing, so tests nothing."""
    cap = _exploded_still_world()
    pl, path = _written(cap, tmp_path)
    r = GP.gate_cast(cap, path, pl)
    assert all(r["verdict"].values()), r["verdict"]
    c = r["ctl"]
    assert c["stale_moved"] > 0
    assert c["v_stale"] == (0, 0)


def test_g5c_o_scores_a_folded_quads_second_triangle_against_its_own_class(tmp_path):
    """FOLDED culled quads: the plugin draws each whole once its first triangle is front, and the written mesh's
    second triangle (THE WINDING RULE) faces away there, as the packet's own ``c1 c3 c2`` does -- G5c-o scores that
    triangle against ITS class, so every written triangle agrees, and the fold is counted apart (a culling viewer
    hides a triangle the game drew: open, R5c). Against the face's first-triangle class half of them would not."""
    cap = _folded_world()
    pl, path = _written(cap, tmp_path)
    r = GP.gate_cast(cap, path, pl, controls=False)
    assert all(r["verdict"].values()), r["verdict"]
    fo, fn = r["o_folded"]
    assert fo == fn > 0 and fo == r["stat"]["o_cull"] // 2        # every drawn quad folded: its second triangle
    assert r["o"] == 1.0


def test_the_flip_split_sets_aside_turned_slivers_only_never_reading_the_winding():
    """THE FLIP SPLIT on screen corners alone: a culled sliver the integer camera turns round is set aside; a TALL
    face that turns stays (no pixel turns it: its height is far past FLIP_HEIGHT_MAX); a no-cull face never; a face
    both cameras agree on never. It takes no winding: the viewer's front is not an argument."""
    import inspect
    sliver_i = [(0, 0), (40, 1), (80, 0)]                           # integer: 1 px of bow, turned one way ...
    sliver_f = [(0.2, 0.1), (40.0, -0.4), (80.1, 0.3)]               # ... the float camera bows it the other
    tall_i = [(0, 0), (40, 30), (80, 0)]
    tall_f = [(0, 0), (40, -30), (80, 0)]
    same = [(0, 0), (10, 0), (0, 10)]
    bowed_i = [(0, 1), (40, 0), (80, 1)]                            # front on both cameras -- the float one's
    bowed_f = [(0.0, 0.9), (40.0, 0.0), (80.0, 0.9)]                 # UNFLOORED corners (floored: collapsed)
    ipts = np.array([sliver_i, tall_i, sliver_i, same, bowed_i], np.int64)
    fpts = np.array([sliver_f, tall_f, sliver_f, same, bowed_f], float)
    nc = np.array([False, False, True, False, False])
    turned, flip, height = GP.flip_split(ipts, fpts, nc)
    assert turned.tolist() == [True, True, False, False, False]
    assert flip.tolist() == [True, False, False, False, False]
    assert height[0] <= GP.FLIP_HEIGHT_MAX < height[1]
    assert list(inspect.signature(GP.flip_split).parameters) == ["ipts", "fpts", "nc"]


def test_the_index_classes_each_z_order_triangle_of_a_quad_a_fold_included():
    """A quad's screen class per Z-order triangle: ``c0 c1 c2`` and ``c1 c3 c2``. A FOLDED quad (its fourth corner
    across the c1-c2 diagonal) is front on the first and back on the second -- the GPU draws both once the plugin
    passes the first; a triangle's own class is what G5c-o compares."""
    flat = [(0, 0), (10, 0), (0, 10), (10, 10)]                     # c0 c1 c2 c3: two front triangles (y down)
    folded = [(0, 0), (10, 0), (0, 10), (2, 2)]                      # c3 pulled back across c1-c2
    ix = GP.Index(np.array([flat, folded], np.int64), np.array([7, 8]))
    assert ix.cross.tolist() == [100, 100]
    assert ix.cross2[0] > 0 > ix.cross2[1]
    tri = GP.Index(np.array([[(0, 0), (10, 0), (0, 10)]], np.int64), np.array([9]))
    assert tri.cross2.tolist() == tri.cross.tolist() == [100]


# ================================================================ the gate's own pieces
def test_the_index_finds_every_pair_a_brute_force_finds():
    rng = np.random.default_rng(7)
    pts = rng.integers(-5, 6, size=(60, 4, 2))
    q = pts[rng.integers(0, 60, 25)] + rng.integers(-2, 3, size=(25, 4, 2))
    ix = GP.Index(pts, np.arange(60) + 1000)
    for tol in (1, 2):
        fi, pi, d = ix.pairs(q, tol)
        got = sorted(zip(fi.tolist(), ix.ids[pi].tolist(), d.tolist()))
        want = sorted((a, 1000 + b, int(np.abs(pts[b] - q[a]).max())) for a in range(25) for b in range(60)
                      if np.abs(pts[b] - q[a]).max() <= tol)
        assert got == want


def test_the_deficit_counts_doubled_draws_never_one_contributors_own_aliases():
    a, b = frozenset({1}), frozenset({2, 3})
    one = Counter({a: 1, b: 2})
    assert GP.deficit([one]) == 0                                   # a node's own faces on one packet alias
    assert GP.deficit([Counter({a: 2})]) == 0
    assert GP.deficit([one, Counter({a: 1})]) == 1                  # a second node on the same packet: a double
    assert GP.deficit([one, Counter({b: 1})]) == 1
    assert GP.deficit([Counter({a: 1}), Counter({a: 1}), Counter({a: 1})]) == 2
    assert GP.deficit([Counter({a: 1}), Counter()]) == 0
    assert GP.deficit([Counter({a: 2}), Counter()]) == 0            # ANY node's own aliases, not the last one's
    cre = Counter({a: 2})                                           # the creature's own doubles are its own
    assert GP.deficit([Counter(), cre]) == 0 and GP.deficit([Counter({a: 1}), cre]) == 1


def test_the_raw_windows_decode_every_4_aligned_matrix_and_skip_the_creatures_block():
    mats = [(tuple(range(1, 10)), (10, -20, 30)), (IDENT, (7, 8, 9)), ((0,) * 9, (1 << 20, 0, -1))]
    gap = PS.SEPARATOR + b"".join(PS.matrix_bytes(*m) for m in mats)
    win = GP.Windows([(100, gap)], None, 0)
    assert len(win.off) == (len(gap) - 32) // 4 + 1
    for k, (r9, t3) in enumerate(mats):
        at = int(np.nonzero(win.off == 100 + 8 + 32 * k)[0][0])
        assert np.allclose(win.R[at] * 4096, np.array(r9).reshape(3, 3)) and win.t[at].tolist() == list(t3)
    every = struct.Struct("<9h2x3i")
    for o, R, t in zip(win.off.tolist(), win.R, win.t):
        w = every.unpack_from(gap, o - 100)
        assert np.allclose(R * 4096, np.array(w[:9]).reshape(3, 3)) and t.tolist() == list(w[9:])
    cre = GP.Windows([(100, gap)], 108, 2)                          # the creature: two bones from offset 108
    assert not ((cre.off >= 108) & (cre.off < 172)).any() and len(cre.off) == len(win.off) - 16


def test_the_requantised_pose_is_the_draws_matrix_back():
    """A written node's world matrix re-quantised to the plugin's words gives the draw's own words back for an
    exactly orthogonal matrix (mirrored and flattened included)."""
    from ff9mapkit.summons.view import camera as CAMERA
    for words in ((1536, -2048, 0, 2048, 1536, 0, 0, 0, 4096, 100, -200, 300),
                  (1536, -2048, 0, 2048, 1536, 0, 0, 0, -4096, -400, 250, -90),
                  (1536, -2048, 0, 2048, 1536, 0, 0, 0, 0, 60, 70, 80)):
        t, r, s, _e = P.pose(words)
        rot = np.array(CAMERA.matrix_from_quat(r)) * np.array(s)
        m = np.eye(4)
        m[:3, :3], m[:3, 3] = rot, t
        (w9, t3), = GP.PropsWritten.requantise(m[None])
        assert w9 == list(words[:9]) and t3 == list(words[9:])


def test_the_reuse_only_fence_refuses_a_plugin_run():
    from ff9mapkit.sfxhost import child
    run = child.run
    with GP._reuse_only(), pytest.raises(GP.NoCapture):
        child.run(b"", 0, None)
    assert child.run is run


def test_a_slot_matrix_outside_every_gap_lands_nothing_the_retired_link_control(tmp_path):
    """The retired links of a cast whose every slot links inside a gap: none. A slot whose offset lies in the
    packets (a block two ticks back) is admitted, as read and as last drawn in a gap, and lands no face."""
    assert not GP.retired_instances(_plain_world())
    w = TI.World([PS.ring(16)])
    cams = PS.cams(N_ROWS)
    t = (900, 0, 0)                                                # the stale slot's matrix: identity at the origin
    pk = {row: PS.draw_packets(cams[row], [(IDENT, t)], PS.ring(16)[0], w.faces(0)) for row in (1, 2)}
    cap = w.cast({1: [{"gap": PS.SEPARATOR}, {"matrix": TI.M(t), "slots": [(5, 0)]}, {"packets": pk[1]}],
                  2: [{"gap": PS.SEPARATOR}, {"matrix": TI.M(t), "slots": [(4, 0)]}, {"packets": pk[2]},
                      {"stale": (5, 0, 60)}]}, n=N_ROWS)
    (inst,) = GP.retired_instances(cap)[2]
    assert inst[0] == 0 and list(inst[2][1]) == list(t)           # its last in-gap matrix: row 1's draw
    geoms = GP.read_geoms(cap.container)
    by_sig = {g.sig: [g] for g in geoms.values()}
    (now,) = GP.retired_faces(cap, 2, inst[1], cap.geoms[0], by_sig, False)
    assert sum(len(x) for x in now.values()) > 0
    pl, path = _written(cap, tmp_path)
    r = GP.gate_cast(cap, path, pl)
    rt, rl = r["ctl"]["retired"], r["ctl"]["retired_last"]
    assert rt["draws"] == rl["draws"] == 1 and rt["hit"] == 0 and rt["faces"] > 0
    assert rl["faces"] + rl["aliased"] > 0 and rl["hit"] == 0   # at row 2's own draw: every face aliased


def test_a_multi_bone_prop_is_gated_through_its_skin(tmp_path):
    """A two-bone prop (the kit writes it as a skin of flat joints under its track node): the gates read it through
    the skin -- each vertex on its joint, the vertex map on (position, bone), the window search bone by bone, the
    integer GTE on the re-quantised joint matrices -- and it passes."""
    from tests import test_summon_view_props_export as TE
    w, _verts, block, bones = TE._two_bone_world()
    cap = w.cast({2: [{"gap": PS.SEPARATOR}, {"block": block, "at": 0, "slots": [(4, 0)]},
                      {"packets": w.packets(0, row=2, block=block, bones=bones)}]})
    pl, path = _written(cap, tmp_path)
    r = GP.gate_cast(cap, path, pl, controls=False)
    assert (len(pl.draws), len(pl.draws[0].block)) == (1, 2)
    for part in ("map", "v", "p", "e_c"):
        assert r["verdict"][part], (part, r["verdict"], r["map"])
    assert r["v_found"] == r["v_n"] == 1 and r["p1"] == 1.0 and r["e_c"]["found"] == r["e_c"]["claims"] > 0

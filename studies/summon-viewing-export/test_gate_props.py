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


def _culled_fold_world():
    """THE FOLD's culled half (ef261's shape): a culled ring of 16 FOLDED quads (the fourth corner pulled inside the
    first triangle), every other one turned round on its own diagonal (corners ``c0 c2 c1 c3``: the first triangle
    BACK, the second ``c1 c3 c2`` FRONT). The plugin culls those whole on their first triangle; a culling viewer
    shows their second. One slot draws the ring on rows 1-10."""
    verts, f0 = PS.ring(16)
    verts = list(verts)
    faces = []
    for i, (kind, v, nc) in enumerate(f0):
        c0, c1, c2 = (verts[j] for j in v[:3])
        verts[v[3]] = tuple(round(c0[j] + (c1[j] - c0[j]) / 4 + (c2[j] - c0[j]) / 4) for j in range(3))
        faces.append((kind, (v[0], v[2], v[1], v[3]) if i % 2 else v, nc))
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


def _nc_collapsed_world():
    """A NO-CULL ring of 8 quads, then 8 no-cull quads whose FIRST triangle is collapsed on screen (``c0`` on ``c1``)
    while the second ``c1 c3 c2`` stands up to ~300 px^2 (ef251's thin GEOM faces, Ark's 7,708): the plugin draws
    every no-cull face whole. One slot draws the GEOM on rows 1-10."""
    import math
    verts, faces = PS.ring(8, no_cull=True)
    verts, faces = list(verts), list(faces)
    for k in range(8):
        a = 2 * math.pi * (k + 0.4) / 8
        p1 = (round(500 * math.cos(a)), round(500 * math.sin(a)), 0)
        p2 = (round(500 * math.cos(a + 0.25)), round(500 * math.sin(a + 0.25)), 0)
        p3 = (round(1300 * math.cos(a + 0.12)), round(1300 * math.sin(a + 0.12)), 60)
        at = len(verts)
        verts += [p1, p1, p2, p3]
        faces.append(("FT4", (at, at + 1, at + 2, at + 3), True))
    w = TI.World([(verts, faces)])
    cams = PS.cams(PLAIN_ROWS)
    lay = {}
    for row in range(1, PLAIN_ROWS - 1):
        t = (60 * row, 0, 0)
        lay[row] = [{"gap": PS.SEPARATOR}, {"matrix": TI.M(t), "slots": [(4, 0)]},
                    {"packets": PS.draw_packets(cams[row], [(IDENT, t)], verts, w.faces(0))}]
    return w.cast(lay, n=PLAIN_ROWS)


def _twin_world():
    """A GEOM of 4 culled triangles each listed again TURNED ROUND (a two-sided surface of single-sided faces: Ark's
    twin GEOMs) and one no-cull triangle: 15 pool vertices, 27 corners -- and the plain mesh the kit writes, its pool plus
    THE TWIN LAW's 12 copies, holds 27 too. The plugin draws the front face of each pair. One slot, rows 1-10."""
    verts, faces = PS.ring(4, kind="FT3", r0=400, r1=1200)
    extra, ef = PS.ring(1, kind="FT3", r0=200, r1=500, z=300, no_cull=True)
    n = len(verts)
    faces = (list(faces) + [(k, (v[0], v[2], v[1]), nc) for k, v, nc in faces]
             + [(k, tuple(i + n for i in v), nc) for k, v, nc in ef])
    verts = list(verts) + list(extra)
    w = TI.World([(verts, faces)])
    cams = PS.cams(PLAIN_ROWS)
    lay = {}
    for row in range(1, PLAIN_ROWS - 1):
        t = (60 * row, 0, 0)
        lay[row] = [{"gap": PS.SEPARATOR}, {"matrix": TI.M(t), "slots": [(4, 0)]},
                    {"packets": PS.draw_packets(cams[row], [(IDENT, t)], verts,
                                                [w.faces(0)[i] for i in _front(cams[row], IDENT, t, verts, faces)])}]
    return w.cast(lay, n=PLAIN_ROWS)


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


def test_g5c_v_stale_reads_the_trs_alone_never_the_weights(tmp_path):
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


def test_the_fold_split_sets_aside_the_culled_folds_a_viewer_shows_by_their_second_triangle(tmp_path, monkeypatch):
    """THE FOLD's culled half: the turned folded quads' first triangle is back (the plugin culls them whole), their
    second front (a culling viewer shows it). G5c-p sets them aside -- scored apart, none on a packet -- under its
    share bar, which this ring (half of it culled folds) is far past; counted as candidates they would miss (the
    gate's own reading before the review never saw them)."""
    cap = _culled_fold_world()
    pl, path = _written(cap, tmp_path)
    r = GP.gate_cast(cap, path, pl, controls=False)
    assert r["fold_n"] > 0 and r["fold_collapsed"] == 0 and r["fold_hit1"] == 0
    assert r["p1"] == r["p2"] == 1.0 and r["div1"] == 0 and r["fold"] == 0.5
    assert not r["verdict"]["p"]                                    # the share bar binds: half the ring set aside
    assert all(v for k, v in r["verdict"].items() if k != "p"), r["verdict"]
    fo, fn = r["o_folded"]
    assert fo == fn > 0                                             # the drawn half: G5c-o's count
    monkeypatch.setattr(GP, "G5C_FOLD_MAX", 0.5)
    assert GP.verdicts(r, 999)["p"]
    monkeypatch.undo()
    monkeypatch.setattr(GP, "fold_split", lambda fpts, *_a: np.zeros(len(fpts), bool))
    u = GP.gate_cast(cap, path, pl, controls=False)
    assert u["fold_n"] == 0 and u["stat"]["cand1"] == r["stat"]["cand1"] + r["fold_n"]
    assert u["stat"]["hit1"] == r["stat"]["hit1"] and u["p1"] < 1.0


def test_a_second_triangle_wound_the_wrong_way_is_never_set_aside_it_misses(plain, tmp_path):
    """``second_reversed``: every culled quad's second triangle wound the other way. On the turned (culled) faces the
    viewer now shows a second triangle the geometry calls back -- THE FOLD SPLIT, geometry-checked, keeps it a
    candidate, and it misses: G5c-p falls, and G5c-o with it (the drawn quads' second triangles now hidden)."""
    cap, pl, path, r = plain
    with pytest.raises(ValueError):
        GP.mutate(path, "second_reversed", tmp_path / "x.glb")
    mp = GP.mutate(path, "second_reversed", tmp_path / "second.glb", cap=cap)
    m = GP.gate_cast(cap, mp, pl, controls=False)
    assert m["map"]["failures"] == 0                                # the same triangles, as position-class sets
    assert m["fold_n"] == r["fold_n"] == 0 and m["p1"] < 0.9 and not m["verdict"]["p"]
    assert not m["verdict"]["o"]


def test_the_fold_split_takes_a_face_only_where_the_geometry_agrees_with_the_viewer():
    """:func:`fold_split` per branch: a culled FOLD (first back, second front) and a COLLAPSED first triangle are set
    aside; a second triangle the viewer shows where the float class of ``c1 c3 c2`` is BACK (wound wrong) is not, nor
    an informative first triangle the viewer hides where the float class is FRONT (wound wrong), nor a face whose
    first triangle the viewer shows."""
    fold = [(0, 0), (10, 10), (10, 0), (8, 2)]                     # c0 c1 c2: back (y-down cross < 0); c1 c3 c2: front
    flat = [(0, 0), (10, 0), (0, 10), (10, 10)]                     # both front
    flatback = [(0, 0), (0, 10), (10, 0), (10, 10)]                 # both back
    collapsed = [(0, 0), (5, -0.2), (10, 0), (5, -9)]               # c0 c1 c2 a sliver (front), c1 c3 c2 front
    fpts = np.array([fold, collapsed, flatback, flat, flat], float)
    assert (GP._xcross(fpts, 0, 1, 2) > 0).tolist() == [False, True, False, True, True]
    assert (GP._xcross(fpts, 1, 3, 2) > 0).tolist() == [True, True, False, True, True]
    shown1 = np.array([False, False, False, False, True])
    big1 = np.array([True, False, True, True, True])
    shown2 = np.array([True, True, True, True, True])
    assert GP.fold_split(fpts, shown1, big1, shown2).tolist() == [True, True, False, False, False]
    assert not GP.fold_split(fpts, shown1, big1, ~shown2).any()


def test_candidacy_per_branch_the_fold_split_culled_and_in_view_a_no_cull_quad_earned_by_its_second_triangle():
    """:func:`candidacy`, branch by branch (the S6 verifier's CI-unpinned sub-terms, and S8's no-cull rule): a culled
    FOLD and a culled quad whose first triangle is COLLAPSED (floored ``|cross| < 2``, its float class front) are set
    aside -- only IN VIEW; a NO-CULL quad whose first triangle is collapsed is a CANDIDATE by its second (shown
    double-sided whatever its written winding), never set aside; a second triangle collapsed on screen shows nothing,
    so sets nothing aside; a face whose first triangle is shown is a candidate."""
    fold = [(0, 0), (10, 10), (10, 0), (8, 2)]                     # c0 c1 c2 back; c1 c3 c2 front
    coll = [(0, 0), (1, 0), (0, 1), (10, 10)]                       # c0 c1 c2 a float-front sliver; c1 c3 c2 front
    tiny2 = [(0, 0), (10, 10), (10, 0), (9.95, 5)]                  # c0 c1 c2 back; c1 c3 c2 a float-front sliver
    flat = [(0, 0), (10, 0), (0, 10), (10, 10)]                     # both front
    flatback = [(0, 0), (0, 10), (10, 0), (10, 10)]                 # both back
    cases = [  # seen, floored cross, floored cross2, no-cull, front1, front2, float corners -> cand, fold, nc_second
        (True, -100, 20, False, False, True, flatback, (True, False, False)),    # a culled second wound wrong: stays
        (True, -100, 20, False, False, True, fold, (False, True, False)),
        (True, 1, 19, False, True, True, coll, (False, True, False)),
        (False, 1, 19, False, True, True, coll, (False, False, False)),
        (True, 1, 19, True, False, False, coll, (True, False, True)),
        (True, -100, 1, False, False, True, tiny2, (False, False, False)),
        (True, 100, 100, False, True, True, flat, (True, False, False)),
        (True, 100, 100, True, False, False, flat, (True, False, False)),
        (True, 1, 1, True, False, False, coll, (False, False, False)),
    ]
    col = list(zip(*cases))
    seen, cross, cross2, nc, f1, f2 = (np.array(c) for c in col[:6])
    got = GP.candidacy(4, seen, cross, cross2, nc, f1, f2, np.array(col[6], float))
    want = np.array(col[7])
    assert got["cand"].tolist() == want[:, 0].tolist()
    assert got["fold"].tolist() == want[:, 1].tolist()
    assert got["nc_second"].tolist() == want[:, 2].tolist()
    assert not (got["cand"] & got["fold"]).any()
    # triangles: the first (only) triangle decides; nothing is set aside
    tri = GP.candidacy(3, seen[:4], np.array([100, 100, 1, 100]), np.array([100, 100, 1, 100]),
                       np.array([False, True, True, False]), np.array([True, False, False, False]),
                       np.array([True, False, False, False]), np.zeros((4, 3, 2)))
    assert tri["cand"].tolist() == [True, True, False, False] and not tri["fold"].any()


def test_a_no_cull_quad_whose_first_triangle_is_collapsed_is_a_candidate_scored_by_its_second(tmp_path, monkeypatch):
    """S8 (the S6 verifier's gap): the no-cull quads with a collapsed first triangle are CANDIDATES -- 8 quads on 10
    node-keys, every one on a packet -- counted apart (``nc_second``), never in THE FOLD SPLIT; G5c-p reads them; under
    S7's rule (``shown2`` culled only) they were not scored at all."""
    cap = _nc_collapsed_world()
    pl, path = _written(cap, tmp_path)
    r = GP.gate_cast(cap, path, pl, controls=False)
    assert all(r["verdict"].values()), r["verdict"]
    assert r["nc_second"] == 80 and r["nc_second_n"] == (80, 80, 80, 80) and r["nc_second_area_max"] > 100
    assert r["fold_n"] == 0 and r["p1"] == r["p1_before"] == 1.0
    assert r["stat"]["cand1"] == r["stat"]["nc_cand1"] == 160          # the ring's 80, and the 80 new
    s7 = GP.candidacy

    def s7_rule(k, seen, cross, cross2, nc, front1, front2, fpts, *fold):
        got = s7(k, seen, cross, cross2, nc, front1, front2, fpts, *fold)
        cand = got["cand"] & ~got["nc_second"]                        # shown2 culled only: no-cull earned by nothing
        return dict(got, cand=cand, nc_second=np.zeros_like(cand))
    monkeypatch.setattr(GP, "candidacy", s7_rule)
    u = GP.gate_cast(cap, path, pl, controls=False)
    assert u["stat"]["cand1"] == 80 and u["nc_second"] == 0


def test_the_nearest_packet_rank_reads_only_written_faces_in_view():
    """:func:`packet_nearest` (G5c-o's ownership): a written face out of view -- a corner behind the camera, or its box
    off the screen -- never owns a packet, however near its floored corners land; the in-view face does."""
    from types import SimpleNamespace
    packet = np.array([[(10, 10), (20, 10), (10, 20)]], np.int64)
    pk = SimpleNamespace(k={3: GP.Index(packet, np.array([5]))})
    unseen = np.array([[(10, 10), (20, 10), (10, 20)]], np.int64)     # on the packet exactly, but not in view
    seen = np.array([[(11, 10), (20, 10), (10, 20)]], np.int64)       # 1 px off, in view
    shots, pers = [], []
    for pts, in_view in ((unseen, False), (seen, True)):
        s = SimpleNamespace(f={3: {"pts": pts, "seen": np.array([in_view])}})
        shots.append(s)
        pers.append(GP._match(pk, s, 2))
    near = GP.packet_nearest(pk, shots, pers)
    assert near[3].tolist() == [GP.pair_rank(seen, packet, np.array([1]))[0]] == [65]
    assert GP.packet_nearest(pk, shots[:1], pers[:1])[3].tolist() == [GP._FAR]


def test_second_reversed_winds_the_culled_quads_second_triangles_and_nothing_else(plain, tmp_path):
    """The ``second_reversed`` mutation touches exactly the written triangles that draw a CULLED quad's ``c1 c3 c2``
    (by the gate's own map), each wound the other way; every first triangle, every no-cull face, as written."""
    cap, _pl, path, _r = plain
    mp = GP.mutate(path, "second_reversed", tmp_path / "second.glb", cap=cap)
    a, b = GP.PropsWritten(path), GP.PropsWritten(mp)
    maps = GP.map_meshes(a, GP.read_geoms(cap.container), cap)
    flipped = 0
    for (mi, _named), mm in maps.items():
        before, after = a.meshes[mi].tris, b.meshes[mi].tris
        second = (mm.tri_face >= 0) & (mm.tri_part == 1) & ~mm.geom.nc[np.maximum(mm.tri_face, 0)]
        changed = (before != after).any(axis=1)
        assert changed.tolist() == second.tolist()
        assert (after[changed] == before[changed][:, [0, 2, 1]]).all()
        flipped += int(second.sum())
    assert flipped > 0


def test_g5c_o_scores_a_packet_only_by_the_written_face_nearest_it():
    """THE PACKET'S OWN FACE (ef186 f285): face A lies 1 px off its neighbour's packet P on five corner words, B (P's
    own face) 1 px off on one -- a tie in Chebyshev distance the L1 rank breaks: P is B's, and A (whose own packet the
    game never drew) scores nothing. A face nearest its own packet Q scores Q."""
    a = np.array([[156, 61], [155, 60], [159, 64]])
    b = np.array([[155, 60], [156, 60], [159, 63]])
    P_ = np.array([[155, 60], [156, 59], [159, 63]])
    c = np.array([[20, 20], [30, 20], [20, 30]])
    Q = np.array([[21, 20], [30, 20], [20, 30]])
    faces = np.array([a, b, c])
    packets = np.array([P_, Q])
    fi, pi = np.array([0, 1, 2]), np.array([0, 0, 1])
    d = np.abs(faces[fi] - packets[pi]).max(axis=(1, 2))
    assert d.tolist() == [1, 1, 1]
    rank = GP.pair_rank(faces[fi], packets[pi], d)
    near = np.full(2, GP._FAR, np.int64)
    np.minimum.at(near, pi, rank)
    bf, bp = GP.nearest_owned(fi, pi, rank, near)
    assert dict(zip(bf.tolist(), bp.tolist())) == {1: 0, 2: 1}
    z = np.zeros(0, np.int64)
    assert [x.tolist() for x in GP.nearest_owned(z, z, z, near)] == [[], []]


def test_the_wrong_geom_classes_doubled_and_clustered_add_no_deficit():
    """:func:`wrong_class`: a swap adding G5e-p deficit is a survivor whatever its hits; with none added, no hit on a
    packet no written face hits is DOUBLED, some but none alone CLUSTERED, any alone a SURVIVOR."""
    assert GP.wrong_class(fresh=0, lone=0, added=0) == "doubled"
    assert GP.wrong_class(fresh=0, lone=0, added=-2) == "doubled"
    assert GP.wrong_class(fresh=0, lone=0, added=1) == "survivor"
    assert GP.wrong_class(fresh=3, lone=0, added=0) == "clustered"
    assert GP.wrong_class(fresh=3, lone=0, added=1) == "survivor"
    assert GP.wrong_class(fresh=3, lone=2, added=0) == "survivor"


def test_a_lone_hit_lands_only_on_packets_no_written_face_hits():
    """``_lone`` counts the faces whose every hit is a packet outside ``explained``; ``_hits`` marks a face ALIASED
    when every packet it hits is inside it."""
    from types import SimpleNamespace
    pk = SimpleNamespace(k={3: GP.Index(np.array([[(0, 0), (10, 0), (0, 10)], [(0, 0), (10, 0), (0, 11)],
                                                  [(50, 50), (60, 50), (50, 60)]], np.int64), np.array([7, 8, 9]))})
    q = {3: np.array([[(0, 0), (10, 0), (0, 10)],                    # hits 7 (explained) and 8 (not): clustered
                      [(50, 50), (60, 50), (50, 60)],                # hits 9 alone: LONE
                      [(0, 0), (10, 0), (0, 9)],                     # hits 7 alone: aliased
                      [(90, 90), (99, 90), (90, 99)]], np.int64)}    # hits nothing
    assert GP.PropGates._lone(pk, q, {7}) == 1
    hit, al = GP.PropGates._hits(pk, q, {7})[3]
    assert hit.tolist() == [True, True, True, False] and al.tolist() == [False, False, True, False]


def test_the_flip_split_sets_its_faces_aside_from_the_candidates(plain, monkeypatch):
    """The wiring: whatever :func:`flip_split` flags is set aside (scored as divergent), never a candidate."""
    cap, pl, path, r = plain
    flip = GP.flip_split
    monkeypatch.setattr(GP, "flip_split", lambda ipts, fpts, nc: (~nc, ~nc, flip(ipts, fpts, nc)[2]))
    u = GP.gate_cast(cap, path, pl, controls=False)
    assert u["flip"] == r["stat"]["cand1"] - r["stat"]["nc_cand1"] > 0
    assert u["stat"]["cand1"] == u["stat"]["nc_cand1"] == r["stat"]["nc_cand1"] and u["div1"] > 0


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


# ================================================================ THE READING of a mesh at its GEOM's corner total
def _geom(verts, faces):
    (g,) = GP.read_geoms(TI.World([(verts, faces)]).blob).values()
    return g


def test_the_mesh_reading_decides_a_twin_geoms_corner_total_against_the_container_or_refuses():
    """:func:`mesh_reading`. A GEOM with no repeated vertex set: the corner total IS exploded (no plain mesh carries
    copies), any other count plain. A GEOM of TWIN faces (each listed again turned round): a plain mesh with THE TWIN
    LAW's copies holds its corner total too, so the written mesh decides against the container -- the corner expansion
    (vertex for vertex, triangles by index on one face's corners) is EXPLODED, the pool then its copies PLAIN -- and
    where both hold (a twin GEOM whose first faces walk the pool in order: its corner expansion begins as its pool), it
    is AMBIGUOUS, refused."""
    ring, rf = PS.ring(4, kind="FT4")
    g = _geom(ring, rf)
    assert not g.repeats and (g.n_vert, g.n_corners) == (16, 16)
    tri3, t3 = PS.ring(3, kind="FT3", r0=400, r1=1200)
    pairs = [f for k, v, nc in t3 for f in ((k, v, nc), (k, (v[0], v[2], v[1]), nc))]   # each face, then its twin
    shared = _geom(tri3, [("FT3", (0, 1, 2), False), ("FT3", (0, 2, 3), False)])     # two faces on one edge
    assert not shared.repeats and (shared.n_vert, shared.n_corners) == (9, 6)
    junk = np.zeros((6, 3), np.int64)
    assert GP.mesh_reading(junk, np.zeros((0, 3), np.int64), shared) == "exploded"          # by count alone
    assert GP.mesh_reading(junk[:5], np.zeros((0, 3), np.int64), shared) == "plain"

    twin = _geom(tri3, pairs)
    assert twin.repeats and (twin.n_vert, twin.n_corners) == (9, 18)
    exploded = twin.v[twin.corner_pool]
    runs = np.array([(c[0], c[2], c[1]) for c in twin.corners])
    assert GP.mesh_reading(exploded, runs, twin) == "exploded"         # rows 3-5: the first face's twin, not the pool
    plain = np.concatenate([twin.v, twin.v])                            # the pool, then a copy of each vertex
    copies = np.array([(9 + 3 * k, 10 + 3 * k, 11 + 3 * k) for k in range(3)])
    assert GP.mesh_reading(plain, np.concatenate([runs[::2], copies]), twin) == "plain"
    assert GP.mesh_reading(plain[::-1].copy(), runs, twin) == "exploded"    # neither: the count's reading (it fails)

    first = _geom(tri3, list(t3) + [(k, (v[0], v[2], v[1]), nc) for k, v, nc in t3])   # the faces, then their twins
    assert first.repeats and (first.v[first.corner_pool][:9] == first.v).all()
    both = first.v[first.corner_pool]
    assert GP.mesh_reading(both, np.array([(c[0], c[2], c[1]) for c in first.corners]), first) == "ambiguous"
    # the same positions, but a triangle on two faces' corners (a pool vertex shared): not the corner expansion
    assert GP.mesh_reading(both, np.array([(0, 2, 1), (0, 1, 9)]), first) == "plain"


def test_a_plain_mesh_whose_twin_copies_reach_the_corner_total_is_read_plain_and_passes(tmp_path, monkeypatch):
    """End to end: the kit writes the twin GEOM plain, its 15 pool vertices and 12 copies -- its corner total. Read by
    the count alone it would be EXPLODED and fail the vertex map (S7's MeshMap); read against the container it is
    plain and passes every part. Refused (an ambiguous reading), the mesh is named, no gate reads it, and view_gates
    calls the effect n/a (exit 2), never a pass or a failure."""
    cap = _twin_world()
    pl, path = _written(cap, tmp_path)
    r = GP.gate_cast(cap, path, pl, controls=False)
    assert r["map"]["readings"] == {"plain": 1} and r["map"]["refused"] == [] and r["map"]["failures"] == 0
    (mesh,) = GP.PropsWritten(path).meshes.values()
    assert mesh.n_vert == 27 and all(r["verdict"].values()), r["verdict"]
    monkeypatch.setattr(GP, "mesh_reading", lambda ints, tris, g: "exploded" if len(ints) == g.n_corners else "plain")
    old = GP.gate_cast(cap, path, pl, controls=False)
    assert old["map"]["by_kind"].get("exploded_base", 0) > 0 and not old["verdict"]["map"]
    monkeypatch.setattr(GP, "mesh_reading", lambda ints, tris, g: "ambiguous")
    ref = GP.gate_cast(cap, path, pl, controls=False)
    (why,) = ref["map"]["refused"]
    assert "ff9_prop_" in why and "27 vertices" in why and ref["node_keys"] == 0
    VG = _view_gates()
    audit = P.claim_audit(pl)
    p = dict(ref, ef=999, glb=str(path), export_s=0.0, e_x=audit, e_x_ctl=dict(audit, double=1), e_x_ctl_s=0.0,
             ctl=_p_of_ctl())
    assert VG._r5b(999, p, GP) == (True, True)
    # only the refusal's OWN consequences are n/a: its draws are set apart from G5e-c (never "unsupported"), the parts
    # it left with nothing to score pass vacuously -- and any other failure beside it still FAILS the effect (exit 1)
    assert ref["e_c"]["refused"] == len(pl.draws) > 0 and ref["e_c"]["unsupported"] == 0
    assert all(ref["verdict"].values()), ref["verdict"]
    assert VG._r5b(999, dict(p, verdict=dict(p["verdict"], p=False)), GP) == (False, True)
    assert VG._r5b(999, dict(p, mutations={"reversed_indices": _MR}), GP) == (False, True)   # a mutation not caught
    assert VG._r5b(999, dict(p, ctl=dict(p["ctl"], wrong=(1, 1))), GP) == (False, True)     # a control that passes


def _flip_one_of_each_twin_pair(path, out):
    """The written file with ONE triangle of each two-sided pair (two written triangles on one position set, wound
    opposite ways: THE TWIN LAW's) turned round, so both run the same way -- one-sided, drawn twice. -> the count
    turned."""
    from ff9mapkit.models import _gltf_io
    g, b = _gltf_io.read_glb(path)
    blob = bytearray(b)
    turned = 0
    for mesh in g["meshes"]:
        if not str(mesh.get("name", "")).startswith("ff9_prop_"):
            continue
        for prim in mesh["primitives"]:
            pos = np.round(GP.accessor(g, bytes(blob), prim["attributes"]["POSITION"]), 5)
            ix = GP.accessor(g, bytes(blob), prim["indices"]).astype(np.int64).reshape(-1, 3)
            seen = {}
            for t, tri in enumerate(ix.tolist()):
                ks = frozenset(tuple(pos[v]) for v in tri)
                if ks in seen and len(ks) == 3:
                    ix[t] = ix[t][[0, 2, 1]]
                    turned += 1
                seen.setdefault(ks, t)
            prim["indices"] = GP._add_accessor(g, blob, ix.ravel(), g["accessors"][prim["indices"]]["componentType"],
                                               "SCALAR")
    g["buffers"] = [{"byteLength": len(blob)}]
    _gltf_io.write_glb(g, bytes(blob), out)
    return turned


def test_every_twin_pair_is_named_by_its_oriented_cycle_and_a_one_sided_pair_fails_the_map(tmp_path):
    """THE SHARED SETS. A twin GEOM's pairs (a face and itself turned round, on ONE position set) name no face by their
    set: the map names them by ORIENTED cycle, each face's triangle wound by the mesh's rule, so every container
    triangle is named by a written one of its own -- G5c-p reads its written winding and G5c-o scores it. The pair
    written ONE way round (one-sided, drawn twice: the R5b review's Ark rewrite, every gate's number unchanged) fails
    G5c-map: its leftover triangle (``shared_winding``) and the face it leaves unnamed (``face_unnamed``)."""
    cap = _twin_world()
    pl, path = _written(cap, tmp_path)
    r = GP.gate_cast(cap, path, pl, controls=False)
    (mm,) = GP.map_meshes(GP.PropsWritten(path), GP.read_geoms(cap.container), cap).values()
    assert mm.unnamed_faces == 0 and (mm.tri_face >= 0).all() and mm.failures == 0
    assert r["map"]["unnamed_faces"] == 0 and all(r["verdict"].values()), r["verdict"]
    bad = tmp_path / "one_sided.glb"
    assert _flip_one_of_each_twin_pair(path, bad) == 4
    rb = GP.gate_cast(cap, bad, pl, controls=False)
    assert rb["map"]["by_kind"].get("shared_winding") == 4 and rb["map"]["by_kind"].get("face_unnamed") == 4
    assert not rb["verdict"]["map"]


def test_an_exploded_triangle_on_another_shards_corners_fails_the_map(exploded, tmp_path):
    """An EXPLODED mesh's triangle is one face's corner triangle BY INDEX. Written on other faces' corners at the same
    rest positions (the R5b review's Shiva rewrite: every position test unchanged, the shards tearing as their targets
    play), it fails G5c-map (``tri_off_corners``), and the face it leaves is unnamed."""
    from ff9mapkit.models import _gltf_io
    cap, pl, path, r = exploded
    assert r["map"]["failures"] == 0 and r["map"]["unnamed_faces"] == 0
    g, b = _gltf_io.read_glb(path)
    blob = bytearray(b)
    (mm,) = [m for m in GP.map_meshes(GP.PropsWritten(path), GP.read_geoms(cap.container), cap).values() if m.exploded]
    geom = mm.geom
    prim = g["meshes"][mm.mesh.index]["primitives"][0]
    pos = np.round(GP.accessor(g, bytes(blob), prim["attributes"]["POSITION"]), 5)
    assert len(pos) == geom.n_corners
    ix = GP.accessor(g, bytes(blob), prim["indices"]).astype(np.int64).reshape(-1, 3)
    moved = 0
    for t, tri in enumerate(ix.tolist()):
        alt = [next((w for w in range(len(pos)) if geom.corner_face[w] != geom.corner_face[v]
                     and (pos[w] == pos[v]).all()), v) for v in tri]
        if alt != tri:
            ix[t] = alt
            moved += 1
            break
    assert moved == 1
    prim["indices"] = GP._add_accessor(g, blob, ix.ravel(), g["accessors"][prim["indices"]]["componentType"], "SCALAR")
    g["buffers"] = [{"byteLength": len(blob)}]
    bad = tmp_path / "off_corners.glb"
    _gltf_io.write_glb(g, bytes(blob), bad)
    rb = GP.gate_cast(cap, bad, pl, controls=False)
    assert rb["map"]["by_kind"].get("tri_off_corners") == 1 and rb["map"]["by_kind"].get("face_unnamed", 0) >= 1
    assert not rb["verdict"]["map"]


def test_a_skinned_prop_with_a_mirrored_bone_is_fronted_by_its_mesh_nodes_determinant(tmp_path):
    """A two-bone prop of culled quads drawn plain, then with bone 0 MIRRORED: the plugin emits only its front faces.
    The kit keeps the skin on the plain winding (THE MIRROR LAW is one-bone), and the gate fronts a skinned node's
    faces by its MESH node's world determinant -- never a joint's, as glTF viewers and Blender 5.1 do (the mesh object
    det +1.0) -- so every face the game drew is a candidate on its packet: G5c-p and G5c-o 100%."""
    from tests import test_summon_view_props_export as TE
    w, verts, faces, bones = TE._culled_two_bone_world()
    mirx = (-4096, 0, 0, 0, 4096, 0, 0, 0, 4096)
    blocks = {1: [(IDENT, (-400, 0, 0)), (IDENT, (500, 120, 0))], 2: [(mirx, (-380, 10, 0)), (IDENT, (520, 120, 0))]}
    lay = {}
    for row, blk in blocks.items():
        scr = P.project(TI.CAMS[row], tuple((*r9, *t) for r9, t in blk), bones, verts)
        drawn = [i for i, (_k, v, _nc) in enumerate(faces) if P._cross([scr[c] for c in v]) > 0]
        lay[row] = [{"gap": PS.SEPARATOR}, {"block": blk, "at": 0, "slots": [(4, 0)]},
                    {"packets": w.packets(0, row=row, block=blk, bones=bones, only=drawn)}]
    cap = w.cast(lay)
    pl, path = _written(cap, tmp_path)
    r = GP.gate_cast(cap, path, pl, controls=False)
    assert [len(d.block) for d in pl.draws] == [2, 2] and r["mir_node_keys"] == 1
    assert r["p1"] == 1.0 and r["o"] == 1.0 and r["o_mirrored"][0] == r["o_mirrored"][1] > 0
    assert all(r["verdict"].values()), r["verdict"]


def test_a_plain_meshs_twin_copies_move_with_the_vertices_they_copy_in_its_morph_targets(tmp_path):
    """The kit's twin GEOM (``TE._twin_world``: 22 pool vertices, 47 corners) drawn from a MOVING pool on alternate rows:
    written plain with 25 copies (47, its corner total again) and one morph target. Read against the container it is
    plain; its target matches the moved record on the POOL part (S7's lookup over all 47 written vertices could never
    match a 22-vertex record) and each copy stands where its vertex does -- a copy left behind fails."""
    from tests import test_summon_view_props_export as TE
    w, _cap = TE._twin_world()
    base = w.bases[0]
    pool = PS.container_positions(w.blob, base)
    moved = [(x + 150, round(y * 1.25), z - 40) for x, y, z in pool]
    recs = [w.records[0], PS.record(w.blob, base, enc=PS.enc_of(w.blob, base), positions=moved)]
    cams = PS.cams(PLAIN_ROWS)
    lay = {}
    for row in range(1, PLAIN_ROWS - 1):
        rec, pos = (0, pool) if row % 2 else (1, moved)
        t = (60 * row, 0, 0)
        lay[row] = [{"gap": PS.SEPARATOR}, {"matrix": TI.M(t), "slots": [(4, rec)]},
                    {"packets": PS.draw_packets(cams[row], [(IDENT, t)], pos, w.faces(0))}]
    cap = PS.arena_cast(w.blob, recs, lay, n=PLAIN_ROWS)
    _pl, path = _written(cap, tmp_path)
    pw = GP.PropsWritten(path)
    geoms = GP.read_geoms(cap.container)
    (mm,) = GP.map_meshes(pw, geoms, cap).values()
    assert (mm.mesh.n_vert, mm.geom.n_vert, mm.geom.n_corners) == (47, 22, 47) and mm.geom.repeats
    assert mm.reading == "plain" and mm.target_record == [1] and mm.failures == 0
    assert len(GP.record_positions(cap.geoms[1])) == 22 != mm.mesh.n_vert
    (mesh,) = pw.meshes.values()
    mesh.targets[0][40] += np.array([5 * GP.F.SCALE, 0.0, 0.0])         # one copy left 5 native units behind
    (bad,) = GP.map_meshes(pw, geoms, cap).values()
    assert bad.fail["twin_copy_target"] == 1 and bad.fail["target_unmatched"] == 0


def _p_of_ctl() -> dict:
    """A control record that fails every control, as it must (for ``_r5b`` on a gate run without controls)."""
    z = {"draws": 0, "hit": 0, "faces": 0, "aliased": 0}
    return {"nudge": 0.0, "nudge_all": 0.0, "nudge_aliased": 0.0, "nudge_n": 1, "stale": 0.0, "stale_all": 0.0,
            "stale_aliased": 0.0, "stale_n": 1, "stale_moved": 1, "stale_still": 0, "v_stale": (0, 1),
            "wrong": (0, 1), "wrong_by_p": 1, "wrong_by_e": 0, "wrong_p_max": 0.0, "wrong_indistinct": 0,
            "wrong_doubled": 0, "wrong_clustered": 0, "wrong_past": [], "retired": z, "retired_last": z,
            "wrong_aliased": 0.0}


# ================================================================ view_gates g5: the R5b verdicts and the run's n/a
def _view_gates():
    import view_gates
    return view_gates


def _p_of(plain) -> dict:
    """``props_one``'s result for the plain world (its export and tick-wide audit stand-ins: report only at ef 999)."""
    _cap, pl, path, r = plain
    audit = P.claim_audit(pl)
    return dict(r, ef=999, glb=str(path), export_s=0.0, e_x=audit, e_x_ctl=dict(audit, double=1), e_x_ctl_s=0.0)


_MR = {"failed": [], "o": 1.0, "e_deficit": 0, "e_key_max": 0, "p1": 1.0, "p2": 1.0, "v": (1, 1), "map": 0,
       "e_c": (1.0, 0), "o_mirrored": (0, 0), "k_min": 1.0, "k_min_at": (None, None), "wound_off": 0, "flip": 0,
       "fold": 0.0}


def test_view_gates_passes_a_faithful_cast_and_fails_a_survivor_a_passing_control_or_an_uncaught_mutation(plain):
    VG = _view_gates()
    p = _p_of(plain)
    assert VG._r5b(999, p, GP) == (True, False)
    c = p["ctl"]
    assert VG._r5b(999, dict(p, ctl=dict(c, wrong=(1, c["wrong"][1]))), GP) == (False, False)   # the bar is 0
    assert VG._r5b(999, dict(p, ctl=dict(c, wrong_aliased=GP.ALIAS_MAX + 0.01)), GP)[1]        # n/a, never a pass
    assert VG._r5b(999, dict(p, ctl=dict(c, nudge=GP.NUDGE_MAX + 0.01)), GP)[0] is False
    assert VG._r5b(38, dict(p, e_x_ctl=dict(p["e_x"], double=0)), GP)[0] is False             # tick-wide must double
    for kind in GP.MUTATIONS:                                       # a mutation that fails nothing is not caught
        assert VG._r5b(999, dict(p, mutations={kind: _MR}), GP)[0] is False, kind
    for failed in (["p"], ["o"], ["o", "p"]):                      # G5c-o or G5c-p, the fold split never grown
        assert VG._r5b(999, dict(p, mutations={"second_reversed": dict(_MR, failed=failed)}), GP)[0], failed
        grown = dict(_MR, failed=failed, fold=p["fold"] + 0.01)
        assert VG._r5b(999, dict(p, mutations={"second_reversed": grown}), GP)[0] is False, failed
    assert VG._r5b(999, dict(p, mutations={"second_reversed": dict(_MR, failed=["v"])}), GP)[0] is False
    assert VG._r5b(999, dict(p, mutations={"weights_late": None}), GP)[0]                      # nothing to mutate


def test_view_gates_a_run_must_exercise_every_control_and_mutation_somewhere(plain):
    VG = _view_gates()
    p = _p_of(plain)
    ex = VG._exercised(999, p, GP)
    assert {"nudge", "stale-6", "G5c-v stale", "wrong GEOM"} <= ex
    assert "retired link" not in ex and "tick-wide claims" not in ex     # no retired link here; 999 reports only
    assert "tick-wide claims" in VG._exercised(38, p, GP)
    assert VG._never([(999, p, True)], ex, GP) == ["retired link", "tick-wide claims"]
    assert VG._never([(999, p, True)], ex | {"retired link", "tick-wide claims"}, GP) == []
    pa = dict(p, ctl=dict(p["ctl"], nudge_aliased=GP.ALIAS_MAX + 0.01))   # a nudge left n/a exercises nothing
    assert "nudge" not in VG._exercised(999, pa, GP)
    pm = dict(p, mutations={"reversed_indices": _MR, "weights_late": None})
    never = VG._never([(999, pm, True)], VG._exercised(999, pm, GP) | {"retired link", "tick-wide claims"}, GP)
    assert "mutation weights_late" in never and "mutation reversed_indices" not in never
    assert len(never) == len(GP.MUTATIONS) - 1


# ================================================================ the R5c review: the g5 run's own folder, the fold pins
def test_g5_never_writes_r5bs_stored_casts(monkeypatch, tmp_path):
    """A default ``view_gates g5`` wrote into R5B_OUT -- R5b's stored grey casts, the ``--no-look`` byte baseline and
    g5look's default casts -- with look casts (the export's look is on since S6). The run now writes ``G5_OUT``, and
    refuses any folder in R5b's: ``props_one`` before it exports, ``g5`` before it does anything."""
    assert GP.G5_OUT != GP.R5B_OUT and GP.R5B_OUT not in GP.G5_OUT.parents, "the default is not R5b's folder"
    monkeypatch.setattr(GP, "R5B_OUT", tmp_path / "r5b")
    monkeypatch.setattr(GP, "G5_OUT", tmp_path / "r5c")
    assert GP.baseline_guard(tmp_path / "r5c") is None and GP.baseline_guard(tmp_path / "r5b2") is None
    for bad in (tmp_path / "r5b", tmp_path / "r5b" / "ef227"):
        assert "R5b's stored grey casts" in GP.baseline_guard(bad)
        with pytest.raises(ValueError, match="R5b's stored grey casts"):
            GP.props_one(227, None, None, out=bad)
    VG = _view_gates()
    seen = {}
    monkeypatch.setattr(VG, "g5", lambda *a, **k: seen.setdefault("out", GP.G5_OUT) and 0)
    assert VG.main(["g5"]) == 0 and seen["out"] == tmp_path / "r5c", "no --out: the run's own folder"
    monkeypatch.undo()
    monkeypatch.setattr(GP, "R5B_OUT", tmp_path / "r5b")
    monkeypatch.setattr(GP, "G5_OUT", GP.G5_OUT)                  # restored after main moves it
    assert VG.main(["g5", "--out", str(tmp_path / "r5b"), "--ef", "227"]) == 2, "refused before any work"
    assert VG.g5look([227], casts=str(tmp_path / "r5b"), out=str(tmp_path / "r5b" / "x")) == 2, "g5look's JSON too"
    assert not (tmp_path / "r5b").exists()


def test_the_fold_pins_hold_s9s_counts_per_real_effect():
    """The R5c review: the fold split's set-aside count and G5c-o's drawn half culled, pinned per real effect at S9's
    measured counts -- S8's ef261 cast (the fold dropped: 75 and 90) fails them where R5b's 10% share bar held; a
    synthetic effect is free."""
    def r(fold_n, o):
        return {"fold_n": fold_n, "o_folded": (o, 1033)}
    assert GP.fold_pins_ok(r(0, 0), 261) and not GP.fold_pins_ok(r(75, 90), 261)
    assert not GP.fold_pins_ok(r(75, 0), 261) and not GP.fold_pins_ok(r(0, 90), 261)
    assert GP.fold_pins_ok(r(72, 2), 381) and not GP.fold_pins_ok(r(73, 2), 381) and not GP.fold_pins_ok(r(72, 3), 381)
    assert GP.fold_pins_ok(r(10 ** 6, 10 ** 6), 999), "no pin: a synthetic effect"
    assert set(GP.G5C_FOLD_PINS) == set(GP.G5C_O_FOLDED_PINS) == {211, 227, 429, 186, 179, 38, 251, 261, 381}

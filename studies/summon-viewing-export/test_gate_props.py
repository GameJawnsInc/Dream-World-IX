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


# ================================================================ a faithful cast passes every part
@pytest.mark.parametrize("world", ["plain", "exploded"])
def test_a_faithful_cast_passes_every_part(world, request):
    _cap, pl, _path, r = request.getfixturevalue(world)
    assert len(pl.draws) >= 5
    assert r["verdict"] == {k: True for k in ("map", "v", "p", "k", "o", "e_p", "e_c")}, r["verdict"]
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

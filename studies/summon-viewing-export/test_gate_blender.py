"""R5b S7 -- BLENDER-P's pieces outside Blender, on synthetic casts (no game byte, no Blender run).

``gate_props.blender_payload`` (what the WRITTEN props are, in Blender's coordinates and THE IMPORTER'S ORDER) is
restated from the placement itself; ``blender_props`` (the bpy-free tally ``blender_cast_check.py`` feeds inside
Blender, and :func:`blender_props.verdict`) is pinned case by case -- a faithful report passes and each way Blender could
break a premise fails the part named for it; ``gate_creature.run_blender`` passes the props payload to Blender; and
``view_gates`` prints the verdict and fills a run's unexercised mutations.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")

_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO / "ff9mapkit"))
import ff9mapkit

# study tests silently import the MAIN repo's kit unless pinned (memory: project-ff9-study-scripts-pin-main-repo)
assert Path(ff9mapkit.__file__).resolve().is_relative_to(_REPO), ff9mapkit.__file__

from ff9mapkit.models import _gltf_io
from ff9mapkit.models import gltf as G
from ff9mapkit.summons.view import frame as F
from ff9mapkit.summons.view import props as P
from tests import _props_synth as PS
from tests import test_summon_view_props_export as TE
from tests import test_summon_view_props_identify as TI

sys.path.insert(0, str(Path(__file__).resolve().parent))
import blender_props as BP
import gate_props as GP
import test_gate_props as TG


def _payload(cap, tmp_path, name="cast.glb"):
    pl, path = TG._written(cap, tmp_path, name)
    pw = GP.PropsWritten(path)
    return pl, pw, GP.blender_payload(pw)


@pytest.fixture(scope="module")
def plain(tmp_path_factory):
    return _payload(TG._plain_world(), tmp_path_factory.mktemp("bplain"))


@pytest.fixture(scope="module")
def exploded(tmp_path_factory):
    return _payload(TG._exploded_world(), tmp_path_factory.mktemp("bexploded"))


@pytest.fixture(scope="module")
def mirrored(tmp_path_factory):
    return _payload(TG._mirrored_world(), tmp_path_factory.mktemp("bmirrored"))


# ================================================================ THE IMPORTER'S ORDER
def test_the_importer_order_appends_each_primitives_used_vertices_ascending():
    """Blender 5.1's importer (merge_vertices off): primitive by primitive, the vertices its indices use, ascending --
    a vertex two primitives share is two Blender vertices, one no index uses is none -- each triangle re-indexed."""
    buf = _gltf_io.GltfBuffer()
    pos = buf.add([float(c) for v in range(6) for c in (v, 0, 0)], _gltf_io.FLOAT, "VEC3")
    a = buf.add([3, 1, 0, 0, 1, 2], _gltf_io.UNSIGNED_SHORT, "SCALAR")
    b = buf.add([2, 4, 3], _gltf_io.UNSIGNED_SHORT, "SCALAR")
    g = {"accessors": buf.accessors, "bufferViews": buf.bufferViews,
         "meshes": [{"primitives": [{"attributes": {"POSITION": pos}, "indices": a, "mode": 4},
                                    {"attributes": {"POSITION": pos}, "indices": b}]}]}
    order, tris = GP.importer_order(g, bytes(buf.blob), 0)
    assert order.tolist() == [0, 1, 2, 3, 2, 3, 4]                # 5 unused; 2 and 3 twice
    assert tris.tolist() == [[3, 1, 0], [0, 1, 2], [4, 6, 5]]
    g["meshes"][0]["primitives"][1]["mode"] = 5
    with pytest.raises(ValueError):
        GP.importer_order(g, bytes(buf.blob), 0)


# ================================================================ the payload: the written props, restated
def _restated(pl, pw, node_name, key):
    """A shown node-key's world vertices from the PLACEMENT (the draw's own integer matrix on its record's positions),
    in Blender's coordinates and the importer's order -- never through the written TRS."""
    base = node_name.replace(G.VIEW_NAME_MARK, "")
    t = next(t for t in P.tracks(pl, pw.frames) if t.name == base)
    d = t.draws[key]
    w = d.block[0]
    fam = pl.families[t.family]
    pos = pl.positions[d.record] if fam.exploded else pl.bases[t.family]
    n = next(n for n in pw.nodes if n.name == base)
    order, _tris = GP.importer_order(pw.g, pw.blob, n.mesh)
    out = []
    for v in order.tolist():
        p = pos[v]
        q = [sum(w[3 * r + c] * p[c] for c in range(3)) / 4096 + w[9 + r] for r in range(3)]
        out.append(F.view_point(q))
    return np.array(out) @ BP.TO_BLENDER.T


@pytest.mark.parametrize("world", ["plain", "exploded", "mirrored"])
def test_the_payload_states_every_node_key_and_samples_its_world_as_the_placement_draws_it(world, request):
    pl, pw, pay = request.getfixturevalue(world)
    K = len(pw.frames)
    ex = pay["expect"]
    assert set(pay["nodes"]) == {pw.g["nodes"][n.index]["name"] for n in pw.nodes}     # the stamped names
    assert all(G.VIEW_NAME_MARK in name for name in pay["nodes"]) and ex["nodes"] == len(pw.nodes)
    assert ex["hidden"] + ex["shown"] == len(pw.nodes) * K and ex["shown"] == len(
        [d for d in pl.draws if d.row in {r for r, _f in F.strict_frames(pl.frames)}])
    for name, nd in pay["nodes"].items():
        n = next(n for n in pw.nodes if pw.g["nodes"][n.index]["name"] == name)
        assert [c != BP.HIDDEN for c in nd["state"]] == [pw.shown(n, i) for i in range(K)]
        kinds = {s["kind"] for s in nd["samples"]}
        assert "hidden" in kinds and kinds - {"hidden"}               # a hidden key and a shown one, each node
        for s in nd["samples"]:
            got = np.array(s["world"])
            if s["kind"] == "hidden":                               # scale 0: every vertex at the held translation
                assert np.abs(got - got[0]).max() == 0.0
                continue
            want = _restated(pl, pw, name, s["key"])
            assert np.abs(got - want).max() <= 1e-5 * max(s["span"], 1.0), (name, s["key"])
            assert s["span"] >= BP.SPAN_MIN
    assert ex["samples"] == sum(len(nd["samples"]) for nd in pay["nodes"].values())


def test_the_payload_marks_mirrored_keys_and_one_hot_targets(mirrored, exploded):
    _pl, pw, pay = mirrored
    assert pay["expect"]["mirrored"] == 3                             # rows 4-6 drawn x-negated
    mir = [nd for nd in pay["nodes"].values() if nd["mirrored"]]
    assert len(mir) == 1 and mir[0]["state"].count(BP.MIRROR) == 3
    assert {s["kind"] for s in mir[0]["samples"]} >= {"mirrored", "hidden"}
    _pl, pw, pay = exploded
    ex = pay["expect"]
    assert ex["morph_nodes"] >= 1 and ex["not_one_hot"] == 0 and ex["samples_morph"] >= 2
    for nd in pay["nodes"].values():
        if nd["target"] is not None:
            assert len(nd["target"]) == len(pw.frames) and nd["weight_keys"] >= 2 and nd["n_targets"] >= 1
            assert {t for t in nd["target"]} <= set(range(-1, nd["n_targets"]))


@pytest.fixture()
def twin(tmp_path):
    _w, cap = TE._twin_world()
    return _payload(cap, tmp_path)


def _validate(tris):
    """``Mesh.validate``'s rule the importer meets: a polygon whose vertex set an earlier one has is deleted; a
    degenerate one too."""
    seen, kept = set(), []
    for t in tris:
        s = frozenset(t)
        if len(s) == 3 and s not in seen:
            seen.add(s)
            kept.append(t)
    return kept


def test_blenders_validate_keeps_every_twin_written_on_copies_and_drops_them_written_shared(twin):
    """THE TWIN LAW, read as Blender reads it: the written two-sided pairs (in the importer's order) repeat no vertex
    set, so ``Mesh.validate``'s rule keeps every triangle, wound as written; the same triangles on SHARED vertices --
    the file before the law -- lose every twin and the repeat, and the verdict fails the polygons."""
    _pl, _pw, pay = twin
    (spec,) = pay["meshes"].values()
    pg = BP.polygons(spec["tris"], _validate(spec["tris"]))
    assert pg["kept"] == pg["written"] == len(spec["tris"]) and pg["twin"] == pg["duplicate"] == 0
    # the same triangles on SHARED vertices (the file before THE TWIN LAW): validate drops the twins and the repeat
    rest = np.array(spec["rest"])
    first = {}
    for i, p in enumerate(rest.tolist()):
        first.setdefault(tuple(p), i)
    shared = [[first[tuple(rest[v].tolist())] for v in t] for t in spec["tris"]]
    pg = BP.polygons(shared, _validate(shared))
    assert pg["twin"] == 10 and pg["duplicate"] == 1 and pg["kept"] == 10
    rep = _faithful(pay)
    rep["polygons"] = dict(pg, blender=pg["kept"])
    assert BP.verdict(rep, pay["expect"])["polygons"] is False


# ================================================================ blender_props: the tally, case by case
def test_polygons_tells_kept_reversed_invented_and_each_kind_of_dropped():
    written = [(0, 1, 2), (2, 1, 3), (3, 4, 5), (5, 4, 3), (6, 7, 8), (6, 7, 8), (9, 9, 10), (11, 12, 13)]
    blender = [(1, 2, 0), (2, 3, 1), (3, 4, 5), (6, 7, 8), (20, 21, 22)]
    pg = BP.polygons(written, blender)
    assert pg == {"kept": 3, "reversed": 1, "invented": 1, "degenerate": 1, "duplicate": 1, "twin": 1, "other": 1,
                  "written": 8}
    assert BP.cycle((5, 3, 4)) == (3, 4, 5) and BP.reversed_cycle((3, 4, 5)) == (3, 5, 4)


def test_key_counts_off_names_a_resampled_a_missing_and_an_extra_channel():
    comps = {"location": 3, "rotation_quaternion": 4, "scale": 3}
    want = {"location": 4, "rotation_quaternion": 4, "scale": 2}
    assert BP.key_counts_off(want, {"location": [4] * 3, "rotation_quaternion": [4] * 4, "scale": [2] * 3}, comps) == []
    assert BP.key_counts_off(want, {"location": [9] * 3, "rotation_quaternion": [4] * 4, "scale": [2] * 3},
                             comps) == ["location"]                     # densified onto a shared input
    assert BP.key_counts_off(want, {"location": [4] * 3, "rotation_quaternion": [4] * 4}, comps) == ["scale"]
    assert BP.key_counts_off(want, {"location": [4] * 3, "rotation_quaternion": [4] * 3, "scale": [2] * 3,
                                    "hide_viewport": [1]}, comps) == ["hide_viewport", "rotation_quaternion"]


def test_weights_read_is_one_hot_on_the_written_target_or_the_base():
    assert BP.weights_read([0, 1, 0], 1) == (True, True)
    assert BP.weights_read([0, 0, 0], -1) == (True, True)
    assert BP.weights_read([1, 0, 0], 1) == (False, True)              # another target
    assert BP.weights_read([0, 0.5, 0], 1) == (False, False)           # interpolated
    assert BP.weights_read([0, 1, 1], 1) == (False, False)
    assert BP.weights_read([0, 0], 5) == (False, False)


def test_world_error_composes_the_matrix_on_the_evaluated_vertices():
    m = np.eye(4)
    m[:3, :3] = np.diag([2.0, -1.0, 0.0])
    m[:3, 3] = [1.0, 2.0, 3.0]
    co = np.array([[1.0, 1.0, 1.0], [0.0, 2.0, 5.0]], np.float32)
    want = [[3.0, 1.0, 3.0], [1.0, 0.0, 3.0]]
    assert BP.world_error(co.ravel(), m, want) == 0.0
    assert BP.world_error(co.ravel(), m, [[3.0, 1.0, 3.0], [1.0, 0.0, 3.5]]) == pytest.approx(0.5)


def test_the_sweep_tallies_each_state_against_its_written_sign():
    sw = BP.Sweep()
    sw.state("a", 1, BP.HIDDEN, True, 0.0)
    sw.state("a", 2, BP.FRONT, False, 0.5)
    sw.state("a", 3, BP.MIRROR, False, -0.5)
    sw.state("a", 4, BP.FLAT, False, 0.0)
    sw.state("a", 5, BP.HIDDEN, False, 1.0)                           # not collapsed where written hidden
    sw.state("a", 6, BP.MIRROR, False, 0.5)                           # mirrored written, Blender's det positive
    sw.weights("a", 2, [0, 1], 1)
    sw.weights("a", 3, [0, 1], 0)
    sw.world("a", 2, "plain", 1e-6, 1.0)
    sw.world("a", 3, "mirrored", 3e-4, 2.0)
    sw.world("a", 4, "flattened", None, 1.0)
    r = sw.report()
    assert r["hidden"] == [1, 2] and r["shown"] == [4, 4] and r["mirrored"] == [1, 2] and r["front"] == [1, 1]
    assert r["flattened"] == [1, 1] and r["weights"] == [1, 2] and r["one_hot"] == [2, 2]
    assert r["samples"] == 3 and r["world_count_off"] == 1 and r["world_worst"] == pytest.approx(1.5e-4)
    assert r["world_worst_at"] == ["a", 3] and r["world_by_kind"]["plain"] == [1, pytest.approx(1e-6)]
    assert [b[2] for b in r["bad"]] == ["state", "state", "weights", "vertex count"]


# ================================================================ the verdict: a faithful report passes, each break fails
def _faithful(pay) -> dict:
    """What Blender reports when it keeps every premise, from the payload's own counts."""
    ex = pay["expect"]
    nodes = [nd for nd in pay["nodes"].values() if not nd["multi_bone"]]
    return {"objects": ex["nodes"], "written": ex["nodes"], "n_missing": 0, "missing": [], "n_extra": 0, "extra": [],
            "vertices": {"blender": ex["importer_vertices"], "importer": ex["importer_vertices"],
                         "written": ex["written_vertices"], "n_off": 0, "off": [], "rest_worst": 0.0},
            "polygons": {"kept": ex["triangles"], "blender": ex["triangles"], "reversed": 0, "invented": 0,
                         "degenerate": 0, "duplicate": 0, "twin": 0, "other": 0, "written": ex["triangles"]},
            "keys": {"nodes": len(nodes), "interpolations": ["CONSTANT"], "non_integer": 0, "keys": 1, "n_off": 0,
                     "off": []},
            "shape_keys": {"nodes": ex["morph_nodes"], "interpolations": ["CONSTANT"] if ex["morph_nodes"] else [],
                           "non_integer": 0, "keys": 0, "n_off": 0, "off": []},
            "multi_bone": ex["multi_bone"],
            "sweep": {"node_keys": ex["hidden"] + ex["shown"], "hidden": [ex["hidden"]] * 2,
                      "shown": [ex["shown"]] * 2,
                      "front": [ex["shown"] - ex["mirrored"] - ex["flattened"]] * 2,
                      "mirrored": [ex["mirrored"]] * 2, "flattened": [ex["flattened"]] * 2,
                      "weights": [ex["weight_keys"]] * 2, "one_hot": [ex["weight_keys"]] * 2,
                      "samples": ex["samples"], "world_count_off": 0, "world_worst": 2e-7, "world_worst_at": [],
                      "world_by_kind": {}, "bad": [], "frames": len(pay["frames"]), "seconds": 0.0}}


def _set(rep, path, value):
    rep = json.loads(json.dumps(rep))
    at = rep
    for k in path[:-1]:
        at = at[k]
    at[path[-1]] = value
    return rep


BREAKS = [
    ("objects", ("objects",), "less"), ("objects", ("n_missing",), 1), ("objects", ("n_extra",), 1),
    ("vertices", ("vertices", "blender"), "less"),              # WELDED: fewer vertices than the importer appends
    ("vertices", ("vertices", "n_off"), 1), ("vertices", ("vertices", "rest_worst"), 2e-4),
    ("polygons", ("polygons", "reversed"), 1), ("polygons", ("polygons", "invented"), 1),
    ("polygons", ("polygons", "twin"), 1), ("polygons", ("polygons", "duplicate"), 1),
    ("keys", ("keys", "interpolations"), ["CONSTANT", "LINEAR"]),  # INTERPOLATED
    ("keys", ("keys", "non_integer"), 1), ("keys", ("keys", "n_off"), 1),   # a per-node input DROPPED (resampled)
    ("shape_keys", ("shape_keys", "interpolations"), ["LINEAR"]), ("shape_keys", ("shape_keys", "n_off"), 1),
    ("hidden", ("sweep", "hidden"), "short"), ("hidden", ("sweep", "shown"), "short"),
    ("det", ("sweep", "mirrored"), "short"), ("det", ("sweep", "flattened"), [0, 1]),
    ("det", ("sweep", "front"), [0, 1]),
    ("weights", ("sweep", "weights"), "short"), ("weights", ("sweep", "one_hot"), "short"),
    ("world", ("sweep", "world_worst"), 1.1e-4), ("world", ("sweep", "world_count_off"), 1),
    ("world", ("sweep", "samples"), "less"),
]


@pytest.mark.parametrize("world", ["exploded", "mirrored"])
def test_a_faithful_report_passes_and_each_broken_premise_fails_its_part(world, request):
    _pl, _pw, pay = request.getfixturevalue(world)
    rep = _faithful(pay)
    assert BP.verdict(rep, pay["expect"]) == {k: True for k in ("objects", "vertices", "polygons", "keys", "shape_keys",
                                                                 "hidden", "det", "weights", "world")}
    for part, path, value in BREAKS:
        at = rep
        for k in path:
            at = at[k]
        value = at - 1 if value == "less" else [at[0] - 1, at[1]] if value == "short" else value
        assert value != at
        v = BP.verdict(_set(rep, path, value), pay["expect"])
        assert v[part] is False and sum(not x for x in v.values()) == 1, (part, path, value, v)


def test_a_mirrored_cast_must_show_its_mirrored_keys_and_a_plain_one_none(mirrored, plain):
    _pl, _pw, pay = mirrored
    rep = _faithful(pay)
    assert BP.verdict(_set(rep, ("sweep", "mirrored"), [0, 0]), pay["expect"])["det"] is False   # never evaluated
    _pl, _pw, pay = plain
    rep = _faithful(pay)
    assert pay["expect"]["mirrored"] == 0
    assert BP.verdict(_set(rep, ("sweep", "mirrored"), [1, 1]), pay["expect"])["det"] is False


def test_morph_weights_need_their_shape_keys_and_a_cast_without_none(exploded, plain):
    _pl, _pw, pay = exploded
    rep = _faithful(pay)
    assert BP.verdict(_set(rep, ("shape_keys", "nodes"), 0), pay["expect"])["shape_keys"] is False
    _pl, _pw, pay = plain
    rep = _faithful(pay)
    assert BP.verdict(_set(rep, ("shape_keys", "nodes"), 1), pay["expect"])["shape_keys"] is False


# ================================================================ run_blender and view_gates
def test_run_blender_passes_the_props_payload_after_the_creatures(tmp_path, monkeypatch):
    import gate_creature as GC
    seen = []

    def fake(argv, **_kw):
        seen.append(argv)
        rest = argv[argv.index("--") + 1:]
        Path(rest[2]).write_text(json.dumps({"ok": len(rest)}), encoding="utf-8")
        return subprocess.CompletedProcess(argv, 0, "out", "")
    monkeypatch.setattr(GC.subprocess, "run", fake)
    monkeypatch.setattr(GC, "blender_payload", lambda r: {"meshes": {}})
    r = {"glb": str(tmp_path / "x.glb")}
    assert GC.run_blender(r, "blender", "check.py", "addon", tmp_path / "a") == {"ok": 5}
    assert GC.run_blender(r, "blender", "check.py", "addon", tmp_path / "b", probes=[{"frame": 1}],
                          props={"nodes": {}}) == {"ok": 6}
    rest = seen[-1][seen[-1].index("--") + 1:]
    assert json.loads(Path(rest[5]).read_text()) == {"nodes": {}}
    assert json.loads(Path(rest[1]).read_text()) == [{"frame": 1}]
    assert (tmp_path / "b" / "blender.log").read_text() == "out"


def _view_gates():
    import view_gates
    return view_gates


def _report(pay) -> dict:
    """A whole Blender report: G2's camera, G3's creature, S7's props -- every part as it should read."""
    return {"addon": {"fps": 15, "frame_range": [1, 6], "camera": "ff9_cast_camera", "camera_det": 1.0,
                      "keys": {"keys": 10, "non_integer_frames": 0, "interpolations": ["CONSTANT"]}, "lens_keys": 6},
            "projection": {"points": 30, "median": 0.1, "p99": 0.2, "max": 0.2},
            "plain_import": {"fps": 24, "frame_range": [1, 250], "keys": {"non_integer_frames": 3}},
            "creature": {"meshes": {"m": {"skipped_hidden": 0, "skipped_scale0": 0, "frames": 6}}, "worst": 0.001,
                         "unmatched": 0, "vertices": 10, "hide": {}, "armature": "ff9_cast_flight",
                         "armatures": ["ff9_cast_flight"], "hidden_scale": [0, 0, 0], "shown_scale": [1, 1, 1]},
            "props_check": _faithful(pay)}


def test_view_gates_prints_the_blender_verdict_and_fails_any_part(exploded, capsys):
    VG = _view_gates()
    _pl, _pw, pay = exploded
    bl = {"report": _report(pay), "expect": pay["expect"], "span": 10.0, "view": (1, 6), "keys": 6, "payload_s": 0,
          "blender_s": 0}
    good, rec = VG._g5_blender_print(999, bl, GP)
    assert good and all(rec["verdict"].values()) and "Blender  PASS" in capsys.readouterr().out
    bad = dict(bl, report=_set(bl["report"], ("props_check", "polygons", "twin"), 3))
    good, rec = VG._g5_blender_print(999, bad, GP)
    assert not good and rec["verdict"]["polygons"] is False and "TWINS" in capsys.readouterr().out
    for path, value in ((("creature", "worst"), 1.0), (("projection", "p99"), 0.9), (("plain_import", "fps"), 15)):
        assert VG._g5_blender_print(999, dict(bl, report=_set(bl["report"], path, value)), GP)[0] is False, path
    assert VG._g5_blender_print(999, dict(bl, report={"error": "Blender exited 1"}), GP) == (False, {"error":
                                                                                                    "Blender exited 1"})
    assert "Blender ok" in VG._blender_summary(rec | {"verdict": {k: True for k in rec["verdict"]}})


def test_the_mutation_fill_names_what_the_run_left_unexercised():
    VG = _view_gates()
    every = {"mutation " + k for k in GP.MUTATIONS}
    assert VG._fill(every, GP) == []
    assert VG._fill(every - {"mutation mirror_unwound"}, GP) == ["mirror_unwound"]
    assert VG._fill(set(), GP) == list(GP.MUTATIONS)


def test_the_world_restatement_is_the_draws_own_matrix(plain):
    """The instrument of the payload test: a key's restated world moves with the draw (not a constant)."""
    pl, pw, pay = plain
    name, nd = next(iter(pay["nodes"].items()))
    shown = [s for s in nd["samples"] if s["kind"] != "hidden"]
    assert len(shown) >= 2
    a, b = (_restated(pl, pw, name, s["key"]) for s in shown[:2])
    assert np.abs(a - b).max() > 1e-3
    assert TI and PS                                                  # the synthetic builders the worlds come from

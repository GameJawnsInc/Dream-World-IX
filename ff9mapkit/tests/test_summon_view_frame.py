"""The VIEW FRAME (``summons.view.frame``): a summon's PSX-native world written as a proper, correctly
handed glTF, stamped view-only, and refused by every round-trip importer.

All synthetic: hand-built model structs, no container, no game byte. The legacy (negate-Y) path is run
beside the view path in each test as the control that must come out the other way.
"""
from __future__ import annotations

import json
import math

import pytest

from ff9mapkit.models import _gltf_io
from ff9mapkit.models import anim as A
from ff9mapkit.models import gltf as G
from ff9mapkit.models._gltf_io import GltfBuffer
from ff9mapkit.summons.view import frame as F

S = F.SCALE

# A tetrahedron wound the PSX way: every face's RIGHT-HAND normal points INTO the solid (the plugin draws
# the y-down-screen-cross > 0 class), so its source signed volume is NEGATIVE.
_TETRA_V = [[0.0, 0.0, 0.0], [100.0, 0.0, 0.0], [0.0, 100.0, 0.0], [0.0, 0.0, 100.0]]
_TETRA_OUT = [[0, 2, 1], [0, 1, 3], [0, 3, 2], [1, 2, 3]]          # right-hand normals OUTWARD
_TETRA_PSX = [[a, c, b] for a, b, c in _TETRA_OUT]                 # the PSX convention: inward


def _signed_volume(pos, tris):
    vol = 0.0
    for a, b, c in tris:
        pa, pb, pc = pos[a], pos[b], pos[c]
        vol += (pa[0] * (pb[1] * pc[2] - pb[2] * pc[1]) - pa[1] * (pb[0] * pc[2] - pb[2] * pc[0])
                + pa[2] * (pb[0] * pc[1] - pb[1] * pc[0])) / 6.0
    return vol


def _model(verts, tris, bones=None):
    bones = bones or [{"name": "bone000", "parent": None, "pos": [0.0, 0.0, 0.0],
                       "rot": [0.0, 0.0, 0.0, 1.0], "scale": [1.0, 1.0, 1.0]}]
    return {"geo": "VIEWTEST", "geo_id": 9, "type_int": 0, "root_bone": bones[0]["name"], "bones": bones,
            "meshes": [{"name": "mesh0", "verts": [list(v) for v in verts], "normals": None,
                        "uvs": [[0.0, 0.0]] * len(verts),
                        "submeshes": [{"material_idx": 0, "tris": [list(t) for t in tris]}],
                        "weights": [[(0, 1.0)]] * len(verts)}],
            "materials": [{"name": "m", "texture": None}], "textures": {}}


def _mesh_arrays(gltf, blob):
    """POSITION + triangle list (as written) of the first mesh primitive."""
    prim = gltf["meshes"][0]["primitives"][0]
    pos = _gltf_io.decode_accessor(gltf, blob, prim["attributes"]["POSITION"])
    idx = [i[0] for i in _gltf_io.decode_accessor(gltf, blob, prim["indices"])]
    return [list(p) for p in pos], [idx[i:i + 3] for i in range(0, len(idx), 3)]


def _view(model, clips=()):
    gltf, blob, _info = F.build_view_gltf(model, clips)
    return gltf, blob


def _legacy(model, clips=()):
    buf = GltfBuffer()
    gltf, _info = G.build_model_gltf(model, list(clips), buf, bone_labels=False)
    return gltf, buf.blob


# ============================================================ geometry: proper, outward, unmirrored
def test_psx_wound_tetrahedron_comes_out_outward_in_the_view_frame():
    model = _model(_TETRA_V, _TETRA_PSX)
    assert _signed_volume(_TETRA_V, _TETRA_PSX) < 0                    # the PSX source convention
    pos, tris = _mesh_arrays(*_view(model))
    assert _signed_volume(pos, tris) > 0                               # CCW from outside, as glTF wants
    for got, v in zip(pos, _TETRA_V):
        assert got == pytest.approx([v[0] * S, -v[1] * S, -v[2] * S])   # (x,-y,-z)*s: det +1


def test_the_legacy_frame_is_the_control_that_comes_out_inside_out():
    model = _model(_TETRA_V, _TETRA_PSX)
    pos, tris = _mesh_arrays(*_legacy(model))
    assert _signed_volume(pos, tris) < 0                               # negate-Y keeps the PSX orientation
    for got, v in zip(pos, _TETRA_V):
        assert got == pytest.approx([v[0] * S, -v[1] * S, v[2] * S])    # ... and is a mirror (det -1)


def test_the_view_map_is_a_rotation_not_a_mirror():
    # the image of the three axes stays right-handed: e_x x e_y == e_z after the map
    ex, ey, ez = (F.view_point(a, 1.0) for a in ([1, 0, 0], [0, 1, 0], [0, 0, 1]))
    cross = [ex[1] * ey[2] - ex[2] * ey[1], ex[2] * ey[0] - ex[0] * ey[2], ex[0] * ey[1] - ex[1] * ey[0]]
    assert cross == pytest.approx(ez)


def test_precondition_does_not_touch_its_input():
    model = _model(_TETRA_V, _TETRA_PSX)
    before = json.dumps(model, sort_keys=True)
    F.precondition_model(model)
    assert json.dumps(model, sort_keys=True) == before
    clips = [("c", 0, 9, {"bones": {"bone000": {"rot": [(0.0, (0.1, 0.2, 0.3, 0.9))],
                                                "pos": [(0.0, (1.0, 2.0, 3.0))]}}})]
    cb = repr(clips)
    out = F.precondition_clips(clips)
    assert repr(clips) == cb                                            # a caller may reuse its decode
    assert out[0][3]["bones"]["bone000"]["pos"][0][1] == (1.0, 2.0, -3.0)


# ============================================================ bones and clips: conjugated, not mirrored
def _quat_to_mat(q):
    x, y, z, w = q
    return [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]


def _norm(q):
    n = math.sqrt(sum(c * c for c in q))
    return [c / n for c in q]


def test_a_rotated_bone_is_written_as_the_conjugated_rotation():
    q = _norm([0.3, -0.5, 0.2, 0.8])
    bones = [{"name": "bone000", "parent": None, "pos": [10.0, 20.0, 30.0], "rot": q, "scale": [1.0, 1.0, 1.0]}]
    gltf, _blob = _view(_model(_TETRA_V, _TETRA_PSX, bones))
    node = gltf["nodes"][0]
    assert node["translation"] == pytest.approx(F.view_point([10.0, 20.0, 30.0]))
    assert node["rotation"] == pytest.approx(F.view_quat(q))
    # and that quaternion IS Rx * R * Rx (a proper rotation of the same pose), not a reflection of it
    flat = [c for row in _quat_to_mat(node["rotation"]) for c in row]
    assert flat == pytest.approx([c for row in F.view_rotation(_quat_to_mat(q)) for c in row])
    # control: the legacy frame writes a different rotation for the same bone
    legacy, _ = _legacy(_model(_TETRA_V, _TETRA_PSX, bones))
    assert legacy["nodes"][0]["rotation"] != pytest.approx(node["rotation"])


def test_clip_curves_are_mapped_like_the_rest_pose():
    q0, q1 = _norm([0.0, 0.0, 0.0, 1.0]), _norm([0.1, 0.7, -0.2, 0.6])
    clip = {"name": "c0", "sample_rate": 15.0, "length": 0.2,
            "bones": {"bone000": {"rot": [(0.0, tuple(q0)), (0.2, tuple(q1))],
                                  "pos": [(0.0, (0.0, 0.0, 0.0)), (0.1, (5.0, 6.0, 7.0)), (0.2, (1.0, 2.0, 3.0))]}}}
    gltf, blob = _view(_model(_TETRA_V, _TETRA_PSX), [("c0", 0, 9, clip)])
    an = gltf["animations"][0]
    by_path = {ch["target"]["path"]: an["samplers"][ch["sampler"]] for ch in an["channels"]}
    rot = _gltf_io.decode_accessor(gltf, blob, by_path["rotation"]["output"])
    pos = _gltf_io.decode_accessor(gltf, blob, by_path["translation"]["output"])
    assert list(rot[1]) == pytest.approx(F.view_quat(q1), abs=1e-6)
    assert list(pos[1]) == pytest.approx(F.view_point([5.0, 6.0, 7.0]), abs=1e-6)


# ============================================================ the fence: stamped, and refused on the way back
def _write(tmp_path, gltf, blob, name):
    out = tmp_path / name
    _gltf_io.write_glb(gltf, blob, out)
    return out


def test_a_view_file_is_marked_in_every_place_blender_might_keep():
    gltf, _ = _view(_model(_TETRA_V, _TETRA_PSX))
    for holder in [gltf["asset"], *gltf["scenes"], *gltf["nodes"]]:
        assert holder["extras"]["ff9_frame"] == F.FRAME_TAG and holder["extras"]["view_only"] is True
    mesh_nodes = [n for n in gltf["nodes"] if "mesh" in n]
    assert mesh_nodes and all(G.VIEW_NAME_MARK in n["name"] for n in mesh_nodes)
    assert all(G.VIEW_NAME_MARK in m["name"] for m in gltf["meshes"])
    assert gltf["nodes"][0]["name"] == "bone000"                          # bone names stay plain
    # the round-trip AUTO-DETECT stamps are gone, so nothing routes a view file into an import
    for holder in [gltf["asset"], *gltf["nodes"]]:
        assert not {"ff9_geo", "ff9_geo_id", "ff9_scale"} & set(holder["extras"])
    assert F.is_view_only(gltf) and not F.is_view_only(_legacy(_model(_TETRA_V, _TETRA_PSX))[0])


def test_model_import_cannot_auto_detect_a_view_file(tmp_path):
    vpath = _write(tmp_path, *_view(_model(_TETRA_V, _TETRA_PSX)), "view.glb")
    lpath = _write(tmp_path, *_legacy(_model(_TETRA_V, _TETRA_PSX)), "legacy.glb")
    assert G.source_from_gltf(vpath) == (None, None)
    assert G.source_from_gltf(lpath)[0] == "VIEWTEST"                    # control: the legacy stamp routes


def _strip_like_blender(gltf, *, custom_properties):
    """What a Blender 5.1 glTF re-export keeps: never ``asset.extras``; scene/node extras only with Custom
    Properties on; names always (a ``.001`` dedup suffix may be appended)."""
    g = json.loads(json.dumps(gltf))
    g["asset"] = {"version": "2.0", "generator": "Khronos glTF Blender I/O"}
    for key in ("scenes", "nodes", "meshes"):
        for obj in g.get(key) or []:
            if not custom_properties:
                obj.pop("extras", None)
            if key != "scenes" and "name" in obj:
                obj["name"] += ".001"
    return g


@pytest.mark.parametrize("custom_properties", [True, False])
def test_the_mark_survives_a_blender_shaped_re_export(custom_properties):
    gltf, _ = _view(_model(_TETRA_V, _TETRA_PSX))
    again = _strip_like_blender(gltf, custom_properties=custom_properties)
    assert "extras" not in again["asset"]
    with pytest.raises(ValueError, match="VIEW-ONLY"):
        G.refuse_view_only(again, "import")
    # control: the same treatment of a LEGACY file finds nothing
    assert not G.is_view_only(_strip_like_blender(_legacy(_model(_TETRA_V, _TETRA_PSX))[0],
                                                  custom_properties=custom_properties))


def test_an_ordinary_file_with_odd_extras_is_not_view_only():
    # glTF lets extras be any JSON value; a non-object must read as "no mark", not crash an import
    for extras in ("made by some tool", ["a"], 7, None):
        assert not G.is_view_only({"asset": {"version": "2.0", "extras": extras},
                                   "nodes": [{"name": "bone000", "extras": extras}]})


def test_import_gltf_refuses_a_view_file_and_still_imports_a_legacy_one(tmp_path):
    clip = {"name": "c0", "bones": {"bone000": {"rot": [(0.0, (0, 0, 0, 1)), (0.1, (0, 0, 0.6, 0.8))]}}}
    vpath = _write(tmp_path, *_view(_model(_TETRA_V, _TETRA_PSX), [("c0", 0, 9, clip)]), "view.glb")
    lpath = _write(tmp_path, *_legacy(_model(_TETRA_V, _TETRA_PSX), [("c0", 0, 9, clip)]), "legacy.glb")
    with pytest.raises(ValueError, match="VIEW-ONLY"):
        G.import_gltf(vpath)
    assert G.import_gltf(lpath)["bones"][0]["name"] == "bone000"          # control: the guard is the stamp
    vg, vb = _gltf_io.read_glb(vpath)
    with pytest.raises(ValueError, match="VIEW-ONLY"):
        A.parse_gltf_animations(vg, vb)
    lg, lb = _gltf_io.read_glb(lpath)
    assert A.parse_gltf_animations(lg, lb)[0]["bones"]


# ============================================================ the time base
def test_frame_time_puts_frame_f_on_scene_frame_f_at_15_fps():
    assert F.FPS == 15.0
    assert F.frame_time(0) == 0.0 and F.frame_time(15) == pytest.approx(1.0)
    assert F.frame_time(561) * F.FPS == pytest.approx(561)


def test_strict_frames_drops_the_repeated_last_frame():
    assert F.strict_frames([1, 2, 3, 3]) == [(0, 1), (1, 2), (2, 3)]
    assert F.strict_frames([5, 4, 6]) == [(0, 5), (2, 6)]
    assert F.strict_frames([]) == []

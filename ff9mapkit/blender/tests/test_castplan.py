"""Offline validation of Import Summon Cast's bpy-free half (``ff9mapkit_blender.castplan``): reading the
``.view.json`` the kit writes, the render border, finding the imported camera, and the command the add-on
reports. The bpy operator itself is exercised in Blender by ``studies/summon-viewing-export/view_gates.py g2``."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # .../ff9mapkit/blender
from ff9mapkit_blender import bridge, castplan   # noqa: E402
from ff9mapkit_blender.vendor import summon_view_manifest as MAN   # noqa: E402


def _sidecar(tmp_path, **kw):
    doc = MAN.make(effect=227, glb="ef227_r0_player_cast.glb", frame_start=1, frame_end=561,
                   camera_node="ff9_cast_camera", **kw)
    glb = tmp_path / "ef227_r0_player_cast.glb"
    glb.write_bytes(b"")
    castplan.sidecar_for(glb).write_text(MAN.dumps(doc), encoding="utf-8")
    return glb


def test_the_plan_comes_from_the_kits_sidecar(tmp_path):
    plan = castplan.load_plan(_sidecar(tmp_path))
    assert (plan["fps"], plan["fps_base"]) == (15, 1.0)
    assert (plan["frame_start"], plan["frame_end"]) == (1, 561)
    assert plan["resolution"] == (320, 240) and plan["camera_node"] == "ff9_cast_camera"
    assert plan["border"] == (0.0, 1.0, pytest.approx(20 / 240), 1.0)      # the top 220 rows the game shows


def test_the_sidecar_sits_beside_the_glb():
    assert castplan.sidecar_for("C:/x/ef186_r0_player_cast.glb").name == "ef186_r0_player_cast.view.json"


def test_a_missing_or_foreign_sidecar_is_a_clear_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="summon-view"):
        castplan.load_plan(tmp_path / "nothing_cast.glb")
    glb = _sidecar(tmp_path)
    castplan.sidecar_for(glb).write_text('{"schema": "other"}', encoding="utf-8")
    with pytest.raises(ValueError, match="not an ff9mapkit"):
        castplan.load_plan(glb)


def test_a_fractional_frame_rate_is_refused(tmp_path):
    """Blender's importer times node keys with fps * fps_base but pointer (lens) keys with fps alone, so a
    fractional rate would split the camera from its zoom: the sidecar refuses it."""
    glb = _sidecar(tmp_path)
    doc = MAN.loads(castplan.sidecar_for(glb).read_text(encoding="utf-8"))
    doc["fps"] = 14.985
    castplan.sidecar_for(glb).write_text(__import__("json").dumps(doc), encoding="utf-8")
    with pytest.raises(ValueError, match="whole frame rate"):
        castplan.load_plan(glb)


def test_the_border_clamps_to_the_plane():
    assert castplan.border_for((320, 240), 240) == (0.0, 1.0, 0.0, 1.0)
    assert castplan.border_for((320, 240), 999) == (0.0, 1.0, 0.0, 1.0)


def test_the_imported_camera_is_found_through_blenders_rename():
    names = ["Armature", "ff9_cast_camera", "ff9_cast_camera.001", "ff9_cast_camera.002", "ff9_cast_cameraX"]
    assert castplan.find_camera(names, "ff9_cast_camera") == "ff9_cast_camera.002"
    assert castplan.find_camera(["ff9_cast_camera"], "ff9_cast_camera") == "ff9_cast_camera"
    assert castplan.find_camera(["Camera"], "ff9_cast_camera") is None


def test_the_hide_mask_keys_come_from_the_sidecar(tmp_path):
    runs = [[1, True], [91, False], [103, True]]
    plan = castplan.load_plan(_sidecar(tmp_path, mesh_visibility={"mesh1__ff9_view_only": runs}))
    assert plan["mesh_visibility"] == {"mesh1__ff9_view_only": runs}
    assert castplan.hide_keys(runs) == [(1, False), (91, True), (103, False)]
    assert castplan.load_plan(_sidecar(tmp_path))["mesh_visibility"] == {}      # an R2 cast: nothing to key


def test_an_imported_mesh_is_found_through_blenders_rename():
    names = ["mesh0__ff9_view_only", "mesh1__ff9_view_only.001", "mesh1__ff9_view_onlyX"]
    assert castplan.find_named(names, "mesh1__ff9_view_only") == "mesh1__ff9_view_only.001"
    assert castplan.find_named(names, "mesh2__ff9_view_only") is None


def _props(version: int, vram: int = 0, none: int = 0) -> dict:
    """A minimal ``props`` block of ``version`` (2: with a look whose faces hold ``vram`` textured ones -- each wearing
    one page image -- and ``none`` untextured ones)."""
    p = {"version": version, "nodes": {},
         "draws": {k: 0 for k in ("heads", "with_packets", "identified", "linked", "link_overruled", "lag1",
                                  "stacked", "twin_unresolved", "with_polys", "written", "off_keys")} | {"by_tier": {}},
         "unidentified": {"heads": 0, "window_prims": 0, "by_class": {}, "by_geom": {}},
         "claims": {k: 0 for k in ("props", "creature_window", "window_unclaimed", "pre")},
         "view_word": {"values": 0}, "disclosures": []}
    if version == 2:
        p["look"] = {
            "version": 1, "routes": {}, "lacking": {"packets": 0, "bindings": 0},
            "images": {"ff9_prop_page_0008_7800": {"tpage": "0x8", "clut": "0x7800", "depth": 4, "frame": 2,
                                                   "span": [2, 4], "changes": 0, "versions": 1, "face_draws": 3,
                                                   "frozen": 0}} if vram else {},
            "settings": {"color": 2.0, "col_intensity": 2, "sub_order": 2, "add_order": 0, "threshold": 0.0295,
                         "sub_swaps": []},
            "faces": {"vram": vram, "none": none, "unbound": 0, "inexact_only": 0, "15bpp": 0},
            "face_draws": {"exact": 0, "inexact": 0, "15bpp": 0, "arity_mismatch": 0, "knee": 0,
                           "off_modal": {"binding": 0, "uv": 0, "class": 0},
                           "classes": {c: 0 for c in ("OPA", "ADD63", "ADD127", "ADD31", "SUB")}},
            "sub": {"faces_first": 0, "faces_after": 0, "minority": 0,
                    "off_modal": {"face_draws": 0, "faces": 0, "first": 0, "after": 0}},
            "guards": {k: 0 for k in ("raw", "stp_clear", "untextured_before_e1", "mesh_overflow", "misfit_draws",
                                      "decode_error")}}
    return p


def test_the_plan_reads_a_props_v2_look_sidecar_as_it_reads_v1(tmp_path):
    """The vendored sidecar reader takes props version 2 (R5c's look) beside version 1 (R5b's grey props): the scene
    plan is the same keys, its view transform the sidecar's (THE GAMMA CAST: Raw with a look material, Standard on an
    all-grey look; an untextured-only look is Raw too) -- the add-on's look handling is R5c S6's. A newer props version
    says "update the add-on"."""
    want = set(castplan.load_plan(_sidecar(tmp_path)))
    for props, vt in ((_props(1), "Standard"), (_props(2, vram=3), "Raw"), (_props(2, none=2), "Raw"),
                      (_props(2), "Standard")):
        plan = castplan.load_plan(_sidecar(tmp_path, props=props, view_transform=vt))
        assert set(plan) == want and plan["view_transform"] == vt
    for props in (_props(2, vram=3), _props(2, none=2)):
        with pytest.raises(ValueError, match="THE GAMMA CAST"):
            _sidecar(tmp_path, props=props, view_transform="Standard")
    glb = _sidecar(tmp_path, props=_props(2, vram=3), view_transform="Raw")
    doc = __import__("json").loads(castplan.sidecar_for(glb).read_text(encoding="utf-8"))
    doc["props"]["version"] = 3
    castplan.sidecar_for(glb).write_text(__import__("json").dumps(doc), encoding="utf-8")
    with pytest.raises(ValueError, match="update the add-on"):
        castplan.load_plan(glb)


def test_the_reported_command_makes_a_cast():
    assert castplan.summon_view_argv(186) == ["summon-view", "make", "--ef", "186"]
    assert bridge.quote_cmd(castplan.summon_view_argv(227, out="C:/my casts")) == \
        'summon-view make --ef 227 --out "C:/my casts"'

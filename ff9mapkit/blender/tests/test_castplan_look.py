"""Offline validation of Import Cast's LOOK half (add-on 0.9.36, R5c S6), the bpy-free part in ``castplan``: each look
material's recipe (every drawn class, textured or not, both SUB kinds; ``keep`` for the grey kinds and for extras that
name no look; a scale outside [0, 4] refused), the fade's keys and the objects they go on (a one-bone node's own MESH
object; a two-bone node's MESH children, never its armature), and the scene plan -- ``look`` and ``gamma`` (THE GAMMA
CAST: Non-Color only for a look cast written Raw) -- on every sidecar a 0.9.36 add-on reads, the casts 0.9.35 read
giving 0.9.35's plan, key for key. Synthetic sidecars only; the bpy rebuild is exercised in Blender by
``studies/summon-viewing-export/view_gates.py g5`` (BLENDER-P's look parts, THE v1 CHECK, BLENDER-R)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))   # .../ff9mapkit/blender
from ff9mapkit_blender import castplan   # noqa: E402
from ff9mapkit_blender.vendor import summon_view_manifest as MAN   # noqa: E402

_spec = importlib.util.spec_from_file_location("_castplan_tests", HERE / "test_castplan.py")
TC = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(TC)


def _extras(texture="vram", blend="OPA", alpha=128, vscale=2.0, cut=0.0295, sub=None, **over):
    """A look material's extras as the kit writes them (``look.PropLook.material``)."""
    ex = {"ff9_look": 1, "ff9_texture": texture, "ff9_route": None, "ff9_blend": blend, "ff9_alpha": alpha,
          "ff9_textured": texture in ("vram", "15bpp"), "ff9_raw": False, "ff9_vscale": vscale,
          "ff9_alpha_cut": cut if texture == "vram" and blend == "OPA" else None, "ff9_sub": sub,
          "ff9_colour_space": "gamma"}
    ex.update(over)
    return ex


# ---------------------------------------------------------------------------------------------- material_recipe
@pytest.mark.parametrize("texture, blend, alpha, vscale, sub, kind", [
    ("vram", "OPA", 128, 2.0, None, "opa"),
    ("none", "OPA", 128, 1.0039, None, "opa"),
    ("vram", "ADD", 127, 1.992, None, "add"),
    ("vram", "ADD", 63, 0.988, None, "add"),
    ("vram", "ADD", 31, 0.486, None, "add"),
    ("none", "ADD", 127, 0.996, None, "add"),
    ("none", "ADD", 63, 0.494, None, "add"),
    ("none", "ADD", 31, 0.243, None, "add"),
    ("vram", "SUB", 127, 1.992, "first", "sub_hidden"),
    ("vram", "SUB", 127, 1.992, "after", "sub_standin"),
    ("none", "SUB", 127, 0.996, "first", "sub_hidden"),
    ("none", "SUB", 127, 0.996, "after", "sub_standin")])
def test_every_drawn_class_has_its_recipe(texture, blend, alpha, vscale, sub, kind):
    r = castplan.material_recipe(_extras(texture, blend, alpha, vscale, sub=sub))
    assert r["kind"] == kind and r["vscale"] == pytest.approx(vscale) and r["textured"] == (texture == "vram")
    assert r["alpha_cut"] == (0.0295 if (texture, blend) == ("vram", "OPA") else None)
    assert r["fade"] is False
    assert castplan.material_recipe(_extras(texture, blend, alpha, vscale, sub=sub), fade=True)["fade"] is True


def test_the_cutout_is_the_effects_threshold():
    """THE CUTOUT: a textured OPA reads ``ff9_alpha_cut`` (0.0295, or 0.05 with col_threshold), never MASK's 0.5."""
    assert castplan.material_recipe(_extras(cut=0.05))["alpha_cut"] == 0.05
    for bad in (None, -0.1, 1.5, True, "0.03"):
        with pytest.raises(ValueError, match="ff9_alpha_cut"):
            castplan.material_recipe(_extras(cut=0.0295, ff9_alpha_cut=bad))


@pytest.mark.parametrize("extras", [
    _extras("unbound", ff9_blend=None, ff9_alpha=None, ff9_textured=None, ff9_vscale=None, ff9_placeholder=True),
    _extras("15bpp", "ADD", 127, 1.992, ff9_route="GENERATED", ff9_placeholder=True),
    _extras("15bpp", "OPA", 128, 2.0, ff9_route="BLUR", ff9_placeholder=True),
    {},                                                          # R5b's grey placeholder: no look extras
    {"ff9_placeholder": True},
    _extras(ff9_look=0),
    _extras(ff9_blend=None),                                     # a missing / unknown blend: the importer's graph
    _extras(ff9_blend="MUL"),
    {k: v for k, v in _extras().items() if k != "ff9_blend"}])
def test_grey_and_unnamed_materials_keep_the_importers_graph(extras):
    assert castplan.material_recipe(extras) == {"kind": "keep", "vscale": None, "textured": None, "alpha_cut": None,
                                                "fade": False}


@pytest.mark.parametrize("vscale", [-0.01, 4.0001, float("nan"), float("inf"), None, True, "2.0"])
def test_a_scale_outside_0_4_is_refused(vscale):
    with pytest.raises(ValueError, match="ff9_vscale"):
        castplan.material_recipe(_extras(vscale=vscale), name="m")
    assert castplan.material_recipe(_extras(vscale=4.0))["vscale"] == 4.0
    assert castplan.material_recipe(_extras(vscale=0.0))["vscale"] == 0.0


def test_a_look_material_that_contradicts_itself_is_refused():
    with pytest.raises(ValueError, match="contradicts"):
        castplan.material_recipe(_extras("vram", ff9_textured=False))
    with pytest.raises(ValueError, match="contradicts"):
        castplan.material_recipe(_extras("none", "ADD", 127, 0.996, ff9_textured=True))
    with pytest.raises(ValueError, match="not a boolean"):
        castplan.material_recipe(_extras(ff9_textured="yes"))
    for sub in (None, "last", ""):                               # a SUB without its order (THE SUB LAW)
        with pytest.raises(ValueError, match="ff9_sub"):
            castplan.material_recipe(_extras("vram", "SUB", 127, 1.992, sub=sub))


def test_the_recipe_kinds_are_the_ones_named():
    assert set(castplan.RECIPE_KINDS) == {"opa", "add", "sub_hidden", "sub_standin", "keep"}


# ---------------------------------------------------------------------------------------------- the fade
def test_fade_keys_are_permille_over_1000():
    assert castplan.fade_keys([[47, 1000], [52, 640], [60, 0], [61, 4000]]) == \
        [(47, 1.0), (52, 0.64), (60, 0.0), (61, 4.0)]
    assert castplan.fade_keys([]) == []


def test_a_one_bone_nodes_fade_goes_on_its_own_mesh_object():
    rows = [("ff9_prop_00840_00__ff9_view_only", "MESH", "ff9_cast_props"),
            ("ff9_prop_00840_01__ff9_view_only", "MESH", "ff9_cast_props"),
            ("ff9_cast_props", "EMPTY", None)]
    assert castplan.fade_targets("ff9_prop_00840_00__ff9_view_only", rows) == ["ff9_prop_00840_00__ff9_view_only"]
    # Blender's .001 rename taken (the newest)
    rows.append(("ff9_prop_00840_00__ff9_view_only.001", "MESH", "ff9_cast_props"))
    assert castplan.fade_targets("ff9_prop_00840_00__ff9_view_only", rows) == ["ff9_prop_00840_00__ff9_view_only.001"]
    assert castplan.fade_targets("ff9_prop_99999_00__ff9_view_only", rows) == []


def test_a_two_bone_nodes_fade_goes_on_its_mesh_children_never_the_armature():
    """THE ARMATURE LAW: Blender 5.1 makes a multi-bone node an ARMATURE object; the mesh it skins is a MESH child
    named after the family's MESH ('ff9_prop_%05x'), not after the node. Keying the armature would set a property no
    shader reads."""
    arm = "ff9_prop_00900_00__ff9_view_only"
    rows = [(arm, "ARMATURE", "ff9_cast_props"), ("ff9_prop_00900", "MESH", arm),
            ("ff9_prop_00900.001", "MESH", arm), ("bone_child_empty", "EMPTY", arm),
            ("ff9_prop_00840_00__ff9_view_only", "MESH", "ff9_cast_props")]
    got = castplan.fade_targets(arm, rows)
    assert got == ["ff9_prop_00900", "ff9_prop_00900.001"] and arm not in got
    assert castplan.fade_targets("ff9_cast_props", rows + [("ff9_cast_props", "EMPTY", None)]) == []


# ---------------------------------------------------------------------------------------------- load_plan
def _load_plan_0935(glb_path) -> dict:
    """0.9.35's ``castplan.load_plan``, frozen here as it shipped (R5b): what a cast without a look must still give."""
    side = castplan.sidecar_for(glb_path)
    doc = MAN.loads(side.read_text(encoding="utf-8"))
    return {
        "effect": doc["effect"], "fps": int(doc["fps"]), "fps_base": 1.0,
        "frame_start": doc["frame_start"], "frame_end": doc["frame_end"],
        "resolution": tuple(doc["resolution"]),
        "border": castplan.border_for(doc["resolution"], doc["visible_rows"]),
        "camera_node": doc["camera_node"], "view_transform": doc["view_transform"],
        "notes": list(doc["notes"]), "mesh_visibility": dict(doc.get("mesh_visibility") or {}),
    }


def _with_look(p: dict, **look) -> dict:
    for k, v in look.items():
        p["look"][k] = v
    return p


def test_a_look_sidecar_plans_the_look_and_the_gamma_cast(tmp_path):
    props = TC._props(2, vram=3)
    props["look"]["sub"] = {"faces_first": 2, "faces_after": 1, "minority": 0,
                            "off_modal": {"face_draws": 536, "faces": 160, "first": 536, "after": 0}}
    plan = castplan.load_plan(TC._sidecar(tmp_path, props=props, view_transform="Raw",
                                          notes=["camera only: synthetic"]))
    assert plan["gamma"] is True and plan["view_transform"] == "Raw"
    lk = plan["look"]
    assert lk["settings"] == props["look"]["settings"] and lk["fade"] == {}
    assert lk["images"] == 1 and lk["frozen"] == [0, 3]
    assert (lk["sub_first"], lk["sub_after"], lk["sub_off_modal"]) == (2, 1, 536)
    # an untextured-only look is a gamma cast too (THE GAMMA CAST: a look material is vram OR none)
    plan = castplan.load_plan(TC._sidecar(tmp_path, props=TC._props(2, none=2), view_transform="Raw"))
    assert plan["gamma"] is True and plan["look"]["images"] == 0


def test_an_all_grey_look_sidecar_is_standard_and_never_gamma(tmp_path):
    """ef429: every face 15bpp -- the look is there (its grey kinds), but no look material: Standard, no Non-Color."""
    props = TC._props(2)
    props["look"]["faces"]["15bpp"] = 72
    props["look"]["routes"] = {"GENERATED": 72}
    plan = castplan.load_plan(TC._sidecar(tmp_path, props=props, view_transform="Standard"))
    assert plan["gamma"] is False and plan["view_transform"] == "Standard" and plan["look"] is not None


def test_fade_runs_reach_the_plan(tmp_path):
    node = "ff9_prop_00840_00__ff9_view_only"
    props = _with_look(TC._props(2, vram=3), fade={node: [[2, 1000], [3, 500]]})
    props["nodes"][node] = {"geom": "0x840", "twins": [], "bones": 1, "exploded": False, "targets": 0, "draws": 2,
                            "slots": []}
    plan = castplan.load_plan(TC._sidecar(tmp_path, props=props, view_transform="Raw"))
    assert plan["look"]["fade"] == {node: [[2, 1000], [3, 500]]}
    # R5c S8's validator (vendored): a fade run keyed by no prop node of the cast, or repeating its permille, is
    # refused before any plan -- the add-on keys only what the kit could have written
    for fade, why in (({"ff9_prop_00999_00__ff9_view_only": [[2, 500]]}, "no prop node"),
                      ({node: [[2, 500], [3, 500]]}, "change-only")):
        with pytest.raises(ValueError, match=why):
            TC._sidecar(tmp_path, props=dict(props, look=dict(props["look"], fade=fade)), view_transform="Raw")


@pytest.mark.parametrize("what", ["v1", "no_look", "no_props", "camera_only"])
def test_every_cast_without_a_look_plans_as_0935_did(tmp_path, what):
    """critique 3: a v1 (R5b) sidecar, a ``--no-look`` one (the kit's v1 block, byte for byte R5b's), one without props
    and a camera-only one give 0.9.35's plan key for key and value for value, plus ``look`` None and ``gamma`` False --
    so Import Cast leaves every image and material as 0.9.35 did."""
    kw = {"v1": {"props": TC._props(1)}, "no_look": {"props": TC._props(1), "notes": ["--no-look"]},
          "no_props": {}, "camera_only": {"notes": ["camera only: an older capture"]}}[what]
    glb = TC._sidecar(tmp_path, **kw)
    plan = castplan.load_plan(glb)
    old = _load_plan_0935(glb)
    assert {k: v for k, v in plan.items() if k not in ("look", "gamma", "shadows_off")} == old
    assert set(plan) == set(old) | {"look", "gamma", "shadows_off"}
    assert plan["look"] is None and plan["gamma"] is False and plan["view_transform"] == "Standard"
    assert plan["shadows_off"] is False, "a cast without a look leaves the scene's shadows as 0.9.35 did"


def test_every_gamma_cast_turns_eevee_shadows_off_and_an_all_grey_one_does_not(tmp_path):
    """THE SHADOW SWITCH (the owner's fade look): EEVEE reserves shadow pages over the whole bounding box of every
    alpha-blended object, so a look cast's additive props (Bahamut's beam, Madeen's 103 props) filled the pool --
    "Shadow buffer full" and the viewport's frame rate fell. The game draws no shadows, so a GAMMA cast (a textured
    look material or an untextured one) turns them off; an all-grey look (ef429) imports as before, as THE GAMMA
    CAST promises it."""
    for props, vt in ((TC._props(2, vram=3), "Raw"), (TC._props(2, none=2), "Raw")):
        assert castplan.load_plan(TC._sidecar(tmp_path, props=props, view_transform=vt))["shadows_off"] is True
    grey = TC._props(2)
    grey["look"]["faces"]["15bpp"] = 72
    grey["look"]["routes"] = {"GENERATED": 72}
    assert castplan.load_plan(TC._sidecar(tmp_path, props=grey, view_transform="Standard"))["shadows_off"] is False


def test_a_v2_sidecar_written_raw_without_a_look_material_is_refused_before_any_plan(tmp_path):
    """The gamma key trusts view_transform because the validator holds it to THE GAMMA CAST."""
    with pytest.raises(ValueError, match="THE GAMMA CAST"):
        TC._sidecar(tmp_path, props=TC._props(2), view_transform="Raw")
    glb = TC._sidecar(tmp_path, props=TC._props(2, vram=3), view_transform="Raw")
    doc = json.loads(castplan.sidecar_for(glb).read_text(encoding="utf-8"))
    doc["view_transform"] = "Standard"
    castplan.sidecar_for(glb).write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(ValueError, match="THE GAMMA CAST"):
        castplan.load_plan(glb)


def test_the_depth_law_every_opa_recipe_renders_dithered():
    """THE DEPTH LAW (the S6 review): ``summon_ops.rebuild_material`` renders the ``opa`` recipe DITHERED, textured or
    not -- EEVEE's only method that keeps a depth buffer and draws before every blend, as Memoria's opaque pass does
    (BLENDED sorts whole objects: textured props vanished behind an opaque backdrop on the real casts). Read off the
    source (bpy is Blender's), its every ``method`` binding in the ``opa`` branch; Blender proves the render
    (``view_gates.py g5``: BLENDER-P's graph part, BLENDER-R's occlusion cells)."""
    import ast
    tree = ast.parse((HERE.parent / "ff9mapkit_blender" / "summon_ops.py").read_text(encoding="utf-8"))
    fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "rebuild_material")
    branch = next(n for n in ast.walk(fn) if isinstance(n, ast.If) and isinstance(n.test, ast.Compare)
                  and isinstance(n.test.left, ast.Name) and n.test.left.id == "kind"
                  and getattr(n.test.comparators[0], "value", None) == "opa")
    bound = [n.value for stmt in branch.body for n in ast.walk(stmt)
             if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "method" for t in n.targets)]
    assert bound and all(isinstance(v, ast.Constant) and v.value == "DITHERED" for v in bound), \
        [ast.unparse(v) for v in bound]


# ---------------------------------------------------------------------------------------------- THE DEPSGRAPH TAG
class _Obj:
    """An imported object as ``apply_look`` touches it, logging every write: item access, keyframe_insert, update_tag."""

    def __init__(self, name, kind="MESH", parent=None, mats=()):
        self.name, self.type, self.parent = name, kind, parent
        self.material_slots = [type("Slot", (), {"material": m})() for m in mats]
        self.animation_data = None
        self.props, self.log = {}, []

    def __setitem__(self, k, v):
        self.props[k] = v
        self.log.append(("set", k))

    def __getitem__(self, k):
        return self.props[k]

    def keys(self):
        return self.props.keys()

    def keyframe_insert(self, path, frame=None):
        self.log.append(("key", path))

    def update_tag(self, refresh=None):
        self.log.append(("tag",))


class _Mat(dict):
    def __init__(self, name, **extras):
        super().__init__(extras)
        self.name = name


def _summon_ops(monkeypatch, objects):
    """``summon_ops`` loaded against a stub ``bpy`` (Blender's own is not importable here) whose ``data.objects`` are
    ``objects``: the module is a sibling of the real one, so its relative imports resolve."""
    import types
    bpy = types.ModuleType("bpy")
    bpy.types = types.SimpleNamespace(Operator=type("Operator", (), {}))
    bpy.props = types.SimpleNamespace(StringProperty=lambda **k: None, IntProperty=lambda **k: None)
    bpy.data = types.SimpleNamespace(objects={o.name: o for o in objects})
    bpy.utils = types.SimpleNamespace(register_class=lambda c: None, unregister_class=lambda c: None)
    extras = types.ModuleType("bpy_extras")
    io_utils = types.ModuleType("bpy_extras.io_utils")
    io_utils.ImportHelper = type("ImportHelper", (), {})
    extras.io_utils = io_utils
    for name, mod in (("bpy", bpy), ("bpy_extras", extras), ("bpy_extras.io_utils", io_utils)):
        monkeypatch.setitem(sys.modules, name, mod)
    name = "ff9mapkit_blender._summon_ops_under_test"
    spec = importlib.util.spec_from_file_location(name, HERE.parent / "ff9mapkit_blender" / "summon_ops.py")
    mod = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, mod)
    spec.loader.exec_module(mod)
    return mod


def test_every_object_holding_ff9_fade_is_tagged_for_the_depsgraph_after_its_last_write(monkeypatch):
    """THE DEPSGRAPH TAG (R5c review, a blocker): ``obj["ff9_fade"] = k`` tags nothing, and ``keyframe_insert`` on an
    object the glTF import already animated adds no relation -- so the view layer's evaluated objects, which the
    viewport draws, never received the property and every look material read 0 (black props in Material Preview and
    Rendered; F12 builds a fresh depsgraph and hid it). Every object ``apply_look`` gives the property is
    ``update_tag()``-ed after its last write; Blender proves the evaluated copies (BLENDER-P's fade part reads the
    view layer's depsgraph)."""
    look_mat, grey_mat = _Mat("look", ff9_look=1, ff9_texture="unbound"), _Mat("plain")
    keyed = _Obj("ff9_prop_00010", mats=[look_mat])            # a node with runs: 1.0, then its CONSTANT keys
    held = _Obj("ff9_prop_00020", mats=[look_mat])             # a look object without runs: 1.0 alone
    plain = _Obj("ff9_creature", mats=[grey_mat])              # no look material: never given the property
    arm = _Obj("ff9_prop_00030", kind="ARMATURE")
    skinned = _Obj("ff9_prop_00030_mesh", parent=arm, mats=[look_mat])
    objs = [keyed, held, plain, arm, skinned]
    so = _summon_ops(monkeypatch, objs)
    plan = {"gamma": False, "look": {"fade": {"ff9_prop_00010": [[1, 1000], [5, 500]],
                                              "ff9_prop_00030": [[2, 750]]}}}
    got = so.apply_look(plan, [], [look_mat, grey_mat], objs)
    assert got["faded"] == 2 and not got["fade_missing"]
    holding = [o for o in objs if so.castplan.FADE_PROPERTY in o.keys()]
    assert {o.name for o in holding} == {"ff9_prop_00010", "ff9_prop_00020", "ff9_prop_00030_mesh"}
    for o in holding:
        writes = [i for i, e in enumerate(o.log) if e[0] in ("set", "key")]
        assert o.log and o.log[-1] == ("tag",) and writes and max(writes) < len(o.log) - 1, (o.name, o.log)
    assert ("key", '["ff9_fade"]') in keyed.log and ("key", '["ff9_fade"]') in skinned.log
    assert not plain.log and not arm.log, "an object without the property is left alone"


# ---------------------------------------------------------------------------------------------- THE SHADOW SWITCH
class _Eevee:
    def __init__(self, **kw):
        self.__dict__.update(kw)


def _scene(eevee):
    import types
    render = types.SimpleNamespace(**{n: 0 for n in ("fps", "fps_base", "resolution_x", "resolution_y",
                                                     "resolution_percentage", "pixel_aspect_x", "pixel_aspect_y",
                                                     "use_border", "use_crop_to_border", "border_min_x",
                                                     "border_max_x", "border_min_y", "border_max_y")})
    return types.SimpleNamespace(render=render, view_settings=types.SimpleNamespace(view_transform="Standard"),
                                 frame_start=1, frame_end=250, eevee=eevee)


def test_the_shadow_switch_turns_eevee_shadows_off_on_a_look_cast_alone(monkeypatch):
    """``set_shadows`` turns ``scene.eevee.use_shadows`` off for a plan that asks (a look cast) and touches nothing
    otherwise; a Blender whose EEVEE has no ``use_shadows`` (before 4.2) is left alone, never an error."""
    so = _summon_ops(monkeypatch, [])
    sc = _scene(_Eevee(use_shadows=True))
    assert so.set_shadows(sc, {"shadows_off": False}) is False and sc.eevee.use_shadows is True
    assert so.set_shadows(sc, {"shadows_off": True}) is True and sc.eevee.use_shadows is False
    old = _scene(_Eevee())                                       # no use_shadows at all
    assert so.set_shadows(old, {"shadows_off": True}) is False and not hasattr(old.eevee, "use_shadows")


def test_a_failed_import_restores_eevee_shadows_and_an_older_eevee_snapshots_cleanly(monkeypatch):
    """``_snapshot`` keeps ``eevee.use_shadows`` beside the render settings, so a cancelled import (``_restore``) gives
    the scene its shadows back; on an EEVEE without the property the snapshot skips it instead of raising."""
    so = _summon_ops(monkeypatch, [])
    sc = _scene(_Eevee(use_shadows=True))
    saved = so._snapshot(sc)
    assert ("eevee", "use_shadows", True) in saved
    so.set_shadows(sc, {"shadows_off": True})
    so._restore(sc, saved)
    assert sc.eevee.use_shadows is True
    assert all(name != "use_shadows" for _, name, _ in so._snapshot(_scene(_Eevee())))


def test_import_cast_sets_the_shadow_switch_before_the_import():
    """The call site (a law in a docstring is a wish): ``execute`` calls ``set_shadows`` after its snapshot and before
    ``bpy.ops.import_scene.gltf``, as it sets the view transform -- read off the source (bpy is Blender's)."""
    import ast
    tree = ast.parse((HERE.parent / "ff9mapkit_blender" / "summon_ops.py").read_text(encoding="utf-8"))
    cls = next(n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and n.name == "FF9MK_OT_import_summon_cast")
    fn = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "execute")
    lines = {}
    for n in ast.walk(fn):
        if isinstance(n, ast.Call):
            lines.setdefault(ast.unparse(n.func), n.lineno)
    assert "set_shadows" in lines and "_snapshot" in lines and "bpy.ops.import_scene.gltf" in lines, sorted(lines)
    assert lines["_snapshot"] < lines["set_shadows"] < lines["bpy.ops.import_scene.gltf"]


def test_the_report_line_names_the_shadow_switch(monkeypatch):
    so = _summon_ops(monkeypatch, [])
    plan = {"view_transform": "Raw", "look": {"frozen": [1, 4], "sub_first": 0, "sub_off_modal": 0, "fade": {}}}
    got = {"textured": 2, "untextured": 1, "kept": 0, "non_color": 3, "faded": 0}
    assert "shadows off" not in so.look_line(plan, dict(got, shadows_off=False))
    assert "EEVEE shadows off" in so.look_line(plan, dict(got, shadows_off=True))


# ---------------------------------------------------------------------------------------------- THE CAST'S OWN FILE
def _glb(path, asset):
    import struct
    body = json.dumps({"asset": asset}).encode()
    body += b" " * (-len(body) % 4)
    path.write_bytes(b"glTF" + struct.pack("<II", 2, 20 + len(body)) + struct.pack("<I", len(body)) + b"JSON" + body)
    return path


def test_import_cast_refuses_a_glb_the_kit_did_not_write(tmp_path):
    """THE CAST'S OWN FILE (the owner's fade look): Blender's File > Export landed on Ark's cast and saved Bahamut's
    scene over it; Import Cast then died inside the glTF importer (ZeroDivisionError on the flight armature's scale 0)
    with no word about why. ``check_cast_glb`` refuses, before any import, a .glb whose generator is not the kit's or
    whose effect is not its sidecar's, naming what wrote it."""
    kit = {"version": "2.0", "generator": castplan.CAST_GENERATOR, "extras": {"ff9_effect": 381}}
    castplan.check_cast_glb(_glb(tmp_path / "a.glb", kit), 381)                           # the kit's own: no error
    castplan.check_cast_glb(_glb(tmp_path / "b.glb", {"version": "2.0", "generator": castplan.CAST_GENERATOR}), 381)
    with pytest.raises(ValueError, match="Khronos glTF Blender I/O v5.1.19.*re-export"):
        castplan.check_cast_glb(_glb(tmp_path / "c.glb", {"version": "2.0",
                                                          "generator": "Khronos glTF Blender I/O v5.1.19"}), 381)
    with pytest.raises(ValueError, match="effect 227.*sidecar.*381"):
        castplan.check_cast_glb(_glb(tmp_path / "d.glb", dict(kit, extras={"ff9_effect": 227})), 381)
    (tmp_path / "e.glb").write_bytes(b"")
    with pytest.raises(ValueError, match="not a binary glTF"):
        castplan.check_cast_glb(tmp_path / "e.glb", 381)


def test_import_cast_checks_the_glb_before_the_import():
    """The call site: ``execute`` calls ``castplan.check_cast_glb`` before ``bpy.ops.import_scene.gltf``."""
    import ast
    tree = ast.parse((HERE.parent / "ff9mapkit_blender" / "summon_ops.py").read_text(encoding="utf-8"))
    cls = next(n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and n.name == "FF9MK_OT_import_summon_cast")
    fn = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "execute")
    lines = {}
    for n in ast.walk(fn):
        if isinstance(n, ast.Call):
            lines.setdefault(ast.unparse(n.func), n.lineno)
    assert "castplan.check_cast_glb" in lines, sorted(lines)
    assert lines["castplan.check_cast_glb"] < lines["_snapshot"] < lines["bpy.ops.import_scene.gltf"]

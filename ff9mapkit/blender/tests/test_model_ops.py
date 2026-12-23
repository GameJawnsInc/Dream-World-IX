"""Offline validation of the bpy-free model-loop command helpers (the testable half of the Import/Export
FF9 Model operators; the bpy operator code + glТF I/O needs Blender). The add-on exports the .glb and REPORTS
the `ff9mapkit model-import ...` command -- it never runs the toolkit, matching Export Field -> `ff9mapkit build`."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # .../ff9mapkit/blender
from ff9mapkit_blender import bridge   # noqa: E402


def test_model_import_argv_shape():
    assert bridge.model_import_argv("x.glb", "MOD") == ["model-import", "x.glb", "--deploy", "MOD"]
    assert bridge.model_import_argv("x.glb", "MOD", like="GEO_MAIN_F0_VIV", model_id=6001,
                                    no_anims=True, game="G") == \
        ["model-import", "x.glb", "--deploy", "MOD", "--like", "GEO_MAIN_F0_VIV",
         "--id", "6001", "--no-anims", "--game", "G"]


def test_model_import_argv_omits_falsey_options():
    """A blank --like / no id / anims-on must not emit stray flags (they'd confuse the CLI parser)."""
    argv = bridge.model_import_argv("x.glb", "MOD", like="", model_id=None, no_anims=False)
    assert "--like" not in argv and "--id" not in argv and "--no-anims" not in argv


def test_quote_cmd_double_quotes_spaced_tokens():
    """The reported command must survive a paste into a terminal -- a path with spaces (Program Files) gets
    double-quoted (Windows-friendly, not shlex's POSIX single-quotes); bare tokens stay bare."""
    argv = bridge.model_import_argv(r"C:\out\my model.glb", r"C:\Program Files (x86)\Steam\FF9\FF9CustomMap")
    cmd = "ff9mapkit " + bridge.quote_cmd(argv)
    assert cmd == ('ff9mapkit model-import "C:\\out\\my model.glb" --deploy '
                   '"C:\\Program Files (x86)\\Steam\\FF9\\FF9CustomMap"')
    assert bridge.quote_cmd(["model-import", "x.glb", "--deploy", "MOD"]) == "model-import x.glb --deploy MOD"


# ------------------------------------------------------------------ the operators, on a stand-in bpy

class _Obj(SimpleNamespace):
    def find_armature(self):
        return self.arm


def _armature(name, action):
    return _Obj(name=name, type="ARMATURE", animation_data=SimpleNamespace(action=SimpleNamespace(name=action)))


@pytest.fixture
def ops(monkeypatch):
    """``model_ops`` imported against a stand-in ``bpy`` that records the glTF calls."""
    calls = []
    bpy = ModuleType("bpy")
    bpy.types = SimpleNamespace(Operator=type("Operator", (), {}))
    bpy.props = SimpleNamespace(StringProperty=lambda **k: k.get("default"), BoolProperty=lambda **k: k.get("default"))
    bpy.path = SimpleNamespace(basename=lambda p: p, abspath=lambda p: p)
    bpy.data = SimpleNamespace(actions=[])
    bpy.ops = SimpleNamespace(
        import_scene=SimpleNamespace(gltf=lambda **k: calls.append(("import", k))),
        export_scene=SimpleNamespace(gltf=lambda **k: calls.append(("export", k))))
    extras, io = ModuleType("bpy_extras"), ModuleType("bpy_extras.io_utils")
    io.ExportHelper = type("ExportHelper", (), {})
    io.ImportHelper = type("ImportHelper", (), {})
    for name, mod in (("bpy", bpy), ("bpy_extras", extras), ("bpy_extras.io_utils", io)):
        monkeypatch.setitem(sys.modules, name, mod)
    name = "ff9mapkit_blender.model_ops"
    monkeypatch.delitem(sys.modules, name, raising=False)
    mod = importlib.import_module(name)
    yield SimpleNamespace(mod=mod, bpy=bpy, calls=calls)
    sys.modules.pop(name, None)


def _context(*objects, active=None):
    return SimpleNamespace(
        scene=SimpleNamespace(objects=list(objects), render=SimpleNamespace(fps=24, fps_base=1.0)),
        selected_objects=[], window_manager=SimpleNamespace(clipboard=""),
        view_layer=SimpleNamespace(objects=SimpleNamespace(active=active)))


def _run(op_cls, context, **props):
    op = op_cls()
    op.filepath, op.reports = "x.glb", []
    op.report = lambda level, text: op.reports.append((level, text))
    # Blender turns the operator's annotations into attributes; the stand-in sets their defaults here
    for k, v in {"mod_folder": "", "like": "", "no_anims": False, "all_actions": False, "selection_only": False,
                 **props}.items():
        setattr(op, k, v)
    assert op.execute(context) == {"FINISHED"}
    return op


def test_export_names_the_active_clip_and_does_not_resample(ops):
    """Blender writes the active action as a clip called "Animation", which the kit cannot route, so the edit was
    lost; and a sampled export makes every untouched clip look edited."""
    _run(ops.mod.FF9MK_OT_export_model, _context(_armature("Vivi", "idle")))
    kind, kw = ops.calls[-1]
    assert kind == "export" and kw["export_animation_mode"] == "ACTIVE_ACTIONS"
    assert kw["export_nla_strips_merged_animation_name"] == "idle"
    assert kw["export_force_sampling"] is False


def test_export_all_actions_does_not_resample_either(ops):
    _run(ops.mod.FF9MK_OT_export_model, _context(_armature("Vivi", "idle")), all_actions=True)
    kw = ops.calls[-1][1]
    assert kw["export_animation_mode"] == "ACTIONS" and kw["export_force_sampling"] is False
    assert "export_nla_strips_merged_animation_name" not in kw


def test_export_takes_the_active_objects_model_and_warns_about_a_second_one(ops):
    a, b = _armature("Vivi", "idle"), _armature("Steiner", "walk")
    op = _run(ops.mod.FF9MK_OT_export_model, _context(a, b, active=_Obj(type="MESH", arm=b)))
    assert ops.calls[-1][1]["export_nla_strips_merged_animation_name"] == "walk"
    assert any(level == {"WARNING"} for level, _t in op.reports)


def test_export_without_an_action_leaves_blenders_name_alone(ops):
    _run(ops.mod.FF9MK_OT_export_model, _context(_Obj(name="A", type="ARMATURE", animation_data=None)))
    assert "export_nla_strips_merged_animation_name" not in ops.calls[-1][1]


def test_import_sets_30_fps_only_when_no_action_would_be_retimed(ops):
    ctx = _context()
    _run(ops.mod.FF9MK_OT_import_model, ctx)
    assert ctx.scene.render.fps == 30
    ops.bpy.data.actions = ["already here"]
    ctx = _context()
    _run(ops.mod.FF9MK_OT_import_model, ctx)
    assert ctx.scene.render.fps == 24


def _posed(name, *bones, drivers=()):
    arm = _armature(name, "idle")
    arm.pose = SimpleNamespace(bones=[SimpleNamespace(
        name=f"bone{i:03d}", rotation_mode=b.get("mode", "QUATERNION"),
        constraints=[SimpleNamespace(mute=m) for m in b.get("mutes", ())]) for i, b in enumerate(bones)])
    arm.animation_data.drivers = [SimpleNamespace(data_path=d) for d in drivers]
    return arm


@pytest.mark.parametrize("all_actions", [False, True])
@pytest.mark.parametrize("bones, drivers, word", [
    ([{}, {"mutes": [False]}], (), "constraint"),
    ([{}, {"mode": "XYZ"}], (), "rotation mode"),
    ([{}], ('pose.bones["bone000"].rotation_quaternion',), "driver"),
])
def test_export_bakes_a_pose_its_own_keys_do_not_describe(ops, bones, drivers, word, all_actions):
    """An IK chain moves bones that have no constraint of their own, and Blender then writes their old keys; a full
    Euler turn between two keys comes out as no turn at all. Both need a sampled export, and the user hears why."""
    op = _run(ops.mod.FF9MK_OT_export_model, _context(_posed("Vivi", *bones, drivers=drivers)), all_actions=all_actions)
    assert ops.calls[-1][1]["export_force_sampling"] is True
    (said,) = [t for level, t in op.reports if level == {"WARNING"}]
    assert word in said and "every frame" in said
    assert ("every clip" in said) is all_actions


def test_export_does_not_bake_for_a_muted_constraint_or_a_driver_that_moves_no_bone(ops):
    arm = _posed("Vivi", {}, {"mutes": [True]}, drivers=("location",))
    op = _run(ops.mod.FF9MK_OT_export_model, _context(arm))
    assert ops.calls[-1][1]["export_force_sampling"] is False and not [1 for lv, _t in op.reports if lv == {"WARNING"}]


def test_export_does_not_bake_for_a_model_that_is_not_exported(ops):
    other, mine = _posed("Steiner", {"mode": "XYZ"}), _posed("Vivi", {})
    ctx = _context(other, mine)
    ctx.selected_objects = [mine]
    _run(ops.mod.FF9MK_OT_export_model, ctx, selection_only=True)
    assert ops.calls[-1][1]["export_force_sampling"] is False

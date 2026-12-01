"""Import Summon Cast -- open a stock summon's cast (``ff9mapkit summon-view``) in Blender, ready to play.

VIEW ONLY. The add-on reads the ``.glb`` + ``.view.json`` the kit wrote; it does not run the kit (the
capture needs the user's own effect plugin, outside Blender). Before importing, it sets the scene the way
the cast was timed: 15 frames per second (Blender's glTF importer converts key times with the CURRENT
rate), the cast's frame range (the importer leaves 1-250), 320x240 with a border on the top 220 rows the
game shows, and the view transform. After importing, the cast camera is made the scene camera, and each
creature mesh the summon hides on some frames (its hide mask -- Ramuh hides parts of himself) gets its
``hide_viewport`` / ``hide_render`` keyed from the sidecar: glTF has no visibility Blender reads.

* Import Cast    : pick the ``<run>_cast.glb``.
* Cast Command   : copies ``ff9mapkit summon-view make --ef N`` to the clipboard (run it in a terminal first).
"""

from __future__ import annotations

import bpy
from bpy_extras.io_utils import ImportHelper

from . import bridge, castplan


_SETTINGS = (("render", ("fps", "fps_base", "resolution_x", "resolution_y", "resolution_percentage",
                         "pixel_aspect_x", "pixel_aspect_y", "use_border", "use_crop_to_border",
                         "border_min_x", "border_max_x", "border_min_y", "border_max_y")),
             ("view_settings", ("view_transform",)),
             (None, ("frame_start", "frame_end")))


def _snapshot(scene) -> list:
    out = []
    for owner, names in _SETTINGS:
        obj = getattr(scene, owner) if owner else scene
        out += [(owner, n, getattr(obj, n)) for n in names]
    return out


def _restore(scene, saved) -> None:
    for owner, name, value in saved:
        obj = getattr(scene, owner) if owner else scene
        try:
            setattr(obj, name, value)
        except (TypeError, AttributeError):
            pass


class FF9MK_OT_import_summon_cast(bpy.types.Operator, ImportHelper):
    bl_idname = "ff9mk.import_summon_cast"
    bl_label = "Import Summon Cast"
    bl_description = ("Open a stock summon's cast made by `ff9mapkit summon-view make --ef N`: sets 15 fps, the "
                      "frame range and 320x240 first, then imports the .glb and looks through the game's camera")
    bl_options = {"REGISTER", "UNDO"}

    filename_ext = ".glb"
    filter_glob: bpy.props.StringProperty(default="*_cast.glb;*.glb", options={"HIDDEN"})

    def execute(self, context):
        try:
            plan = castplan.load_plan(self.filepath)
        except (OSError, ValueError) as e:
            self.report({"ERROR"}, str(e))
            return {"CANCELLED"}
        scene = context.scene
        r = scene.render
        saved = _snapshot(scene)                                     # restored if the import fails
        r.fps, r.fps_base = plan["fps"], plan["fps_base"]            # BEFORE the import (time -> frame)
        scene.frame_start, scene.frame_end = plan["frame_start"], plan["frame_end"]
        r.resolution_x, r.resolution_y = plan["resolution"]
        r.resolution_percentage = 100
        r.pixel_aspect_x = r.pixel_aspect_y = 1.0
        r.use_border, r.use_crop_to_border = True, False
        r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = plan["border"]
        try:
            scene.view_settings.view_transform = plan["view_transform"]
        except TypeError:
            pass                                                     # an older Blender without that name
        before = {o.name for o in bpy.data.objects}
        try:
            bpy.ops.import_scene.gltf(filepath=self.filepath)
        except (RuntimeError, AttributeError) as e:
            _restore(scene, saved)                                   # a cancelled operator leaves no undo step
            self.report({"ERROR"}, f"glTF import failed, scene settings restored ({e})")
            return {"CANCELLED"}
        new = [o for o in bpy.data.objects if o.name not in before]
        meshes = [o.name for o in new if o.type == "MESH"]
        missing = []
        for node, runs in plan["mesh_visibility"].items():   # the summon's hide mask: glTF cannot carry it
            name = castplan.find_named(meshes, node)
            if name is None:
                missing.append(node)
                continue
            obj = bpy.data.objects[name]
            for frame, hidden in castplan.hide_keys(runs):
                obj.hide_viewport = obj.hide_render = hidden
                obj.keyframe_insert("hide_viewport", frame=frame)
                obj.keyframe_insert("hide_render", frame=frame)
        if missing:
            self.report({"WARNING"}, "found no imported mesh for %s: its hidden frames are not keyed" % missing)
        cam = castplan.find_camera([o.name for o in new if o.type == "CAMERA"], plan["camera_node"])
        if cam is None:
            self.report({"WARNING"}, "imported, but found no cast camera named %s" % plan["camera_node"])
            return {"FINISHED"}
        scene.camera = bpy.data.objects[cam]
        scene.frame_set(plan["frame_start"])
        for note in plan["notes"]:
            print("[FF9 Map Kit] cast note: " + note)
        self.report({"INFO"}, f"ef{plan['effect']:03d} cast: frames {plan['frame_start']}-{plan['frame_end']} at "
                              f"{plan['fps']} fps, looking through the game's camera (Numpad 0). View only.")
        return {"FINISHED"}


class FF9MK_OT_summon_view_command(bpy.types.Operator):
    bl_idname = "ff9mk.summon_view_command"
    bl_label = "Cast Command"
    bl_description = ("Copy `ff9mapkit summon-view make --ef N` to the clipboard: run it in a terminal (Windows, "
                      "with the game installed) to make the cast, then Import Cast")
    bl_options = {"REGISTER"}

    effect: bpy.props.IntProperty(name="Effect id", default=227, min=0, max=511,
                                  description="The summon's effect id, e.g. 227 Bahamut, 186 Ramuh, 261 Odin")

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        cmd = "ff9mapkit " + bridge.quote_cmd(castplan.summon_view_argv(self.effect))
        context.window_manager.clipboard = cmd
        print("[FF9 Map Kit] run:  " + cmd)
        self.report({"INFO"}, f"copied to the clipboard -- run it in a terminal, then Import Cast:  {cmd}")
        return {"FINISHED"}


CLASSES = (FF9MK_OT_import_summon_cast, FF9MK_OT_summon_view_command)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)

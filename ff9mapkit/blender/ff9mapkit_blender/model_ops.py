"""Import/Export FF9 Model operators -- the Blender end of the character/field model edit loop.

Same philosophy as the field operators: the add-on only does the BLENDER-side artifact I/O (import a .glb the
CLI produced; export the scene to a .glb the CLI consumes) -- it does NOT run the toolkit. The p0data-touching
work (reading a real model, writing the loose-FBX + .anim overrides) stays in the ``ff9mapkit`` CLI, which the
user runs, exactly like Export Field -> ``ff9mapkit build`` and Import Field <- ``ff9mapkit import``. So there is
no subprocess, no CLI-version/location coupling, and it works with whatever ``ff9mapkit`` the user has.

  * Import Model : produce a .glb with ``ff9mapkit model-gltf <geo> --out model.glb``, then pick it here.
  * Export Model : export the scene to .glb (the settings the kit's importer expects) + hand you the exact
                   ``ff9mapkit model-import ... --deploy <mod>`` command (copied to the clipboard) to run.
"""

from __future__ import annotations

import bpy
from bpy_extras.io_utils import ExportHelper, ImportHelper

from . import bridge


FF9_FPS = 30        # every FF9 clip is keyed on 30ths of a second


def _model_armatures(context, selection_only):
    """The exported armatures that carry an active action (the active object's own first)."""
    objs = context.selected_objects if selection_only else context.scene.objects
    arms = [o for o in objs if o.type == "ARMATURE" and o.animation_data and o.animation_data.action]
    active = context.view_layer.objects.active
    if active is not None and active.type != "ARMATURE":
        active = active.find_armature()
    return sorted(arms, key=lambda o: o != active)


def _why_bake(context, selection_only):
    """What poses the exported bones besides their own quaternion keys: a phrase for the user, or "" for nothing.
    Without sampling, Blender writes the keys as they are. An IK chain then keeps the old pose of every bone that does
    not carry the constraint itself, and a full Euler turn between two keys comes out as no turn."""
    objs = context.selected_objects if selection_only else context.scene.objects
    why = []
    for arm in (o for o in objs if o.type == "ARMATURE"):
        bones = arm.pose.bones if getattr(arm, "pose", None) else ()
        if any(not c.mute for b in bones for c in b.constraints):
            why.append("bone constraints (such as IK)")
        if any(b.rotation_mode != "QUATERNION" for b in bones):
            why.append("bones with a rotation mode other than Quaternion")
        if any("pose.bones" in d.data_path for d in getattr(arm.animation_data, "drivers", ())):
            why.append("drivers on bones")
    return " and ".join(dict.fromkeys(why))


class FF9MK_OT_import_model(bpy.types.Operator, ImportHelper):
    bl_idname = "ff9mk.import_model"
    bl_label = "Import FF9 Model"
    bl_description = ("Import a .glb produced by `ff9mapkit model-gltf <geo>` -- a rigged, textured model with "
                     "its idle/walk/run clips. Edit it, then Export FF9 Model")
    bl_options = {"REGISTER", "UNDO"}

    filename_ext = ".glb"
    filter_glob: bpy.props.StringProperty(default="*.glb;*.gltf", options={"HIDDEN"})

    def execute(self, context):
        # Blender's importer turns seconds into frames at the scene's rate. At Blender's own 24 fps the 30 fps keys
        # land between frames, so a clip Blender has to bake on export loses them. A scene that already holds
        # actions keeps its rate: changing it would re-time them.
        render = context.scene.render
        old_rate = (render.fps, render.fps_base)
        if not bpy.data.actions:
            render.fps, render.fps_base = FF9_FPS, 1.0
        try:
            bpy.ops.import_scene.gltf(filepath=self.filepath)
        except (RuntimeError, AttributeError) as e:
            render.fps, render.fps_base = old_rate
            self.report({"ERROR"}, f"glTF import failed ({e}); is the glTF 2.0 importer enabled?")
            return {"CANCELLED"}
        self.report({"INFO"}, f"imported {bpy.path.basename(self.filepath)}: edit the mesh/pose/clips, "
                              f"then Export FF9 Model. (Keep the boneNNN bone names -- the kit's "
                              f"bone012_R_hand label suffixes are fine, but don't rename/add your own.)")
        return {"FINISHED"}


class FF9MK_OT_export_model(bpy.types.Operator, ExportHelper):
    bl_idname = "ff9mk.export_model"
    bl_label = "Export FF9 Model"
    bl_description = ("Export the scene to a .glb the kit's importer expects, then hand you the "
                     "`ff9mapkit model-import ... --deploy <mod>` command to run (copied to the clipboard)")
    bl_options = {"REGISTER"}

    filename_ext = ".glb"
    filter_glob: bpy.props.StringProperty(default="*.glb", options={"HIDDEN"})

    mod_folder: bpy.props.StringProperty(
        name="Mod folder", subtype="DIR_PATH", default="",
        description="Optional: the Memoria mod folder to bake into the model-import command "
                    "(e.g. <FF9>/FF9CustomMap). Leave blank for a placeholder you fill in yourself")
    like: bpy.props.StringProperty(
        name="Like (optional)", default="",
        description="GEO whose rig + textures to keep -- auto-detected from the glTF stamp if blank (usually "
                    "leave empty; give it for a foreign glTF or to force a different source)")
    no_anims: bpy.props.BoolProperty(
        name="Mesh only (skip animations)", default=False,
        description="Add --no-anims: import the mesh only, don't write back edited animation clips")
    all_actions: bpy.props.BoolProperty(
        name="Export ALL actions", default=False,
        description="OFF (default) exports only the ACTIVE action -- the one clip you're editing. This avoids "
                    "the footgun where a scene with the model imported more than once has stacked duplicate "
                    "actions (run.001, run.002..) that all route to the same clip and clobber each other. Turn "
                    "ON only in a clean scene where you deliberately edited several clips")
    selection_only: bpy.props.BoolProperty(
        name="Selected objects only", default=False,
        description="Export only the selected objects instead of the whole scene (if the scene has stray "
                    "objects beyond the FF9 model + its armature)")

    def execute(self, context):
        try:
            # The settings the kit's importer expects: GLB, Y-up, skins + animations + custom-property extras
            # (the ff9_geo / ff9_anim_key stamps that route the re-import); modifiers NOT applied so the rig
            # survives (the kit re-rigs if Blender changed the vertex count). Default to the ACTIVE action only
            # -- a scene with the model imported more than once stacks duplicate actions (run.001, run.002..)
            # that all route to the same clip and clobber each other last-wins; exporting the one active action
            # sidesteps that. "Export ALL actions" opts back to every action for a clean multi-clip edit.
            #
            # Sampling is OFF in both modes: a sampled export rewrites every clip on the scene's own frames, and the
            # kit then reads clips nobody touched as edited. The exception is a pose the keys alone do not describe
            # (_why_bake): only a sampled export writes what is on screen. The active-action mode also writes one clip under a
            # fixed name ("Animation") and without its ff9_anim_key, so the kit could not tell which clip it was:
            # name it after the action.
            bake = _why_bake(context, self.selection_only)
            kw = {}
            if not self.all_actions:
                arms = _model_armatures(context, self.selection_only)
                if arms:
                    kw["export_nla_strips_merged_animation_name"] = arms[0].animation_data.action.name
                if len(arms) > 1:
                    self.report({"WARNING"}, f"{len(arms)} animated armatures are in this export and their clips "
                                             f"are mixed into one. Select one model and tick Selected objects only")
            bpy.ops.export_scene.gltf(
                filepath=self.filepath, export_format="GLB", use_selection=self.selection_only,
                export_yup=True, export_skins=True, export_animations=True,
                export_animation_mode="ACTIONS" if self.all_actions else "ACTIVE_ACTIONS",
                export_extras=True, export_apply=False, export_force_sampling=bool(bake), **kw)
        except (RuntimeError, AttributeError) as e:
            self.report({"ERROR"}, f"glTF export failed ({e}); is the glTF 2.0 exporter enabled?")
            return {"CANCELLED"}
        if bake:
            text = f"This model has {bake}, so the export wrote a key for every frame, as the pose looks on screen. "
            if self.all_actions:
                text += ("That was done to every clip, so the kit will treat all of them as edited. To change one clip "
                         "only, make it the active action and untick Export ALL actions")
            else:
                text += "Your own keys in the .blend are unchanged"
            self.report({"WARNING"}, text)
        mod = bpy.path.abspath(self.mod_folder).strip() if self.mod_folder else "<your FF9CustomMap folder>"
        argv = bridge.model_import_argv(self.filepath, mod, like=self.like.strip() or None,
                                        no_anims=self.no_anims)
        cmd = "ff9mapkit " + bridge.quote_cmd(argv)
        context.window_manager.clipboard = cmd            # ready to paste in a terminal
        print("[FF9 Map Kit] run:  " + cmd)                # also to the console (copyable there too)
        self.report({"INFO"}, f"wrote {bpy.path.basename(self.filepath)}. Command copied to clipboard -- run "
                              f"it in a terminal:  {cmd}")
        return {"FINISHED"}


CLASSES = (FF9MK_OT_import_model, FF9MK_OT_export_model)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)

"""Import Summon Cast -- open a stock summon's cast (``ff9mapkit summon-view``) in Blender, ready to play.

VIEW ONLY. The add-on reads the ``.glb`` + ``.view.json`` the kit wrote; it does not run the kit (the
capture needs the user's own effect plugin, outside Blender). Before importing, it sets the scene the way
the cast was timed: 15 frames per second (Blender's glTF importer converts key times with the CURRENT
rate), the cast's frame range (the importer leaves 1-250), 320x240 with a border on the top 220 rows the
game shows, and the view transform. After importing, the cast camera is made the scene camera, and each
creature mesh the summon hides on some frames (its hide mask -- Ramuh hides parts of himself) gets its
``hide_viewport`` / ``hide_render`` keyed from the sidecar: glTF has no visibility Blender reads.

THE LOOK (0.9.36): on a cast whose props carry their look (``castplan.load_plan``'s ``look``), each look material
the import made is rebuilt as Memoria's per-fragment equation (``castplan.material_recipe``) by ADDING nodes and
re-linking the Material Output -- never ``nodes.clear()``: the importer's Image Texture and Color Attribute nodes are
reused, its Principled BSDF left in place, unlinked. Only on a GAMMA cast (``plan["gamma"]``: the sidecar's view
transform Raw) are the images the import created marked Non-Color, the creature's too; every other cast imports as
0.9.35 imported it. A gamma cast also turns EEVEE's shadows off (THE SHADOW SWITCH, :func:`set_shadows`).

* Import Cast    : pick the ``<run>_cast.glb``.
* Cast Command   : copies ``ff9mapkit summon-view make --ef N`` to the clipboard (run it in a terminal first).
"""

from __future__ import annotations

import bpy
from bpy_extras.io_utils import ImportHelper

from . import bridge, castplan

#: every node the look adds is named with this prefix (the importer's own nodes keep theirs)
LOOK_NODE = "ff9_look_"


def _sock(sockets, identifier):
    for s in sockets:
        if s.identifier == identifier:
            return s
    raise KeyError(identifier)


def _output(nt):
    outs = [n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial"]
    act = [n for n in outs if n.is_active_output]
    return (act or outs or [None])[0]


def _first(nt, idname):
    return next((n for n in nt.nodes if n.bl_idname == idname and not n.name.startswith(LOOK_NODE)), None)


def rebuild_material(mat, recipe: dict) -> None:
    """Build ``recipe`` (``castplan.material_recipe``) on ``mat`` by ADDING nodes and re-linking its Material Output.
    vfac = clamp(Color x vscale [x the object's ff9_fade]); F = texel x vfac (untextured: vfac); then the kind's
    shader (``castplan``'s module docstring). Raises ``ValueError`` when the importer's nodes it reuses are missing."""
    nt = mat.node_tree
    out = _output(nt)
    vc = _first(nt, "ShaderNodeVertexColor")
    tex = _first(nt, "ShaderNodeTexImage") if recipe["textured"] else None
    if out is None or vc is None or (recipe["textured"] and tex is None):
        raise ValueError("%s: the importer's Material Output / Color Attribute%s node is missing"
                         % (mat.name, " / Image Texture" if recipe["textured"] else ""))
    x0, y0 = out.location.x - 200.0, out.location.y - 500.0
    made = [0]

    def node(idname, label, **props):
        n = nt.nodes.new(idname)
        n.name = n.label = LOOK_NODE + label
        for k, v in props.items():
            setattr(n, k, v)
        n.location = (x0 - 220.0 * (made[0] % 4), y0 - 180.0 * (made[0] // 4))
        made[0] += 1
        return n

    link = nt.links.new
    scale = node("ShaderNodeMath", "scale", operation="MULTIPLY")          # vscale [x the object's fade]
    scale.inputs[0].default_value = recipe["vscale"]
    scale.inputs[1].default_value = 1.0
    if recipe["fade"]:
        fa = node("ShaderNodeAttribute", "fade", attribute_type="OBJECT", attribute_name=castplan.FADE_PROPERTY)
        link(_sock(fa.outputs, "Fac"), scale.inputs[1])
    vfac = node("ShaderNodeMix", "vfac", data_type="RGBA", blend_type="MULTIPLY", clamp_result=True)
    _sock(vfac.inputs, "Factor_Float").default_value = 1.0
    link(_sock(vc.outputs, "Color"), _sock(vfac.inputs, "A_Color"))
    link(scale.outputs[0], _sock(vfac.inputs, "B_Color"))
    colour = _sock(vfac.outputs, "Result_Color")
    if tex is not None:                                                     # F = texel x vfac
        f = node("ShaderNodeMix", "texel", data_type="RGBA", blend_type="MULTIPLY", clamp_result=False)
        _sock(f.inputs, "Factor_Float").default_value = 1.0
        link(_sock(tex.outputs, "Color"), _sock(f.inputs, "A_Color"))
        link(colour, _sock(f.inputs, "B_Color"))
        colour = _sock(f.outputs, "Result_Color")
    kind = recipe["kind"]
    if kind == "opa":
        em = node("ShaderNodeEmission", "emission")
        em.inputs["Strength"].default_value = 1.0
        link(colour, em.inputs["Color"])
        surface = em.outputs[0]
        if tex is not None:                                                 # alpha-over, cut under the threshold
            below = node("ShaderNodeMath", "below_cut", operation="LESS_THAN")
            link(_sock(tex.outputs, "Alpha"), below.inputs[0])
            below.inputs[1].default_value = recipe["alpha_cut"]
            kept = node("ShaderNodeMath", "kept", operation="SUBTRACT")
            kept.inputs[0].default_value = 1.0
            link(below.outputs[0], kept.inputs[1])
            fac = node("ShaderNodeMath", "coverage", operation="MULTIPLY")
            link(_sock(tex.outputs, "Alpha"), fac.inputs[0])
            link(kept.outputs[0], fac.inputs[1])
            clear = node("ShaderNodeBsdfTransparent", "clear")
            clear.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
            mix = node("ShaderNodeMixShader", "over")
            link(fac.outputs[0], mix.inputs[0])
            link(clear.outputs[0], mix.inputs[1])
            link(em.outputs[0], mix.inputs[2])
            surface = mix.outputs[0]
        # THE DEPTH LAW: DITHERED, textured or not -- Memoria's opaque pass WRITES DEPTH and every later draw tests it,
        # and only EEVEE's DITHERED (deferred) method keeps a depth buffer. BLENDED sorts whole objects by origin:
        # measured on the real casts (R5c S6 review), textured props vanished behind an opaque backdrop or a dome
        # drew its back over its front (Ark f1164 60% of pixels, ef251 f99 10%). The price, disclosed (THE DITHER):
        # a cutout edge's fractional bilinear alpha is dithered, not blended (BLENDER-R measures it)
        method = "DITHERED"
    elif kind == "add":
        if tex is not None:                                                 # F x texel alpha
            fa = node("ShaderNodeMix", "texel_alpha", data_type="RGBA", blend_type="MULTIPLY", clamp_result=False)
            _sock(fa.inputs, "Factor_Float").default_value = 1.0
            link(colour, _sock(fa.inputs, "A_Color"))
            link(_sock(tex.outputs, "Alpha"), _sock(fa.inputs, "B_Color"))
            colour = _sock(fa.outputs, "Result_Color")
        em = node("ShaderNodeEmission", "emission")
        em.inputs["Strength"].default_value = 1.0
        link(colour, em.inputs["Color"])
        clear = node("ShaderNodeBsdfTransparent", "clear")
        clear.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
        add = node("ShaderNodeAddShader", "add")
        link(clear.outputs[0], add.inputs[0])
        link(em.outputs[0], add.inputs[1])
        surface, method = add.outputs[0], "BLENDED"
    elif kind == "sub_hidden":
        clear = node("ShaderNodeBsdfTransparent", "clear")
        clear.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
        surface, method = clear.outputs[0], "BLENDED"
    elif kind == "sub_standin":
        inv = node("ShaderNodeInvert", "one_minus")
        inv.inputs["Fac"].default_value = 1.0
        link(colour, inv.inputs["Color"])
        tr = node("ShaderNodeBsdfTransparent", "standin")
        link(inv.outputs[0], tr.inputs["Color"])
        surface, method = tr.outputs[0], "BLENDED"
    else:
        raise ValueError("%s: no recipe kind %r to build" % (mat.name, kind))
    link(surface, out.inputs["Surface"])                                    # re-linked: replaces the BSDF's link
    mat.surface_render_method = method


def _look_extras(mat) -> dict:
    return {k: mat[k] for k in mat.keys() if k.startswith("ff9_")}


def _key_fade(obj, frames_k) -> None:
    """CONSTANT keys of ``obj["ff9_fade"]`` at ``(frame, k)``."""
    path = '["%s"]' % castplan.FADE_PROPERTY
    for frame, k in frames_k:
        obj[castplan.FADE_PROPERTY] = k
        obj.keyframe_insert(path, frame=frame)
    ad = obj.animation_data
    act = ad.action if ad else None
    if act is None:
        return
    try:                                                     # Blender 5.x: layered actions, channels in slots
        curves = [fc for layer in act.layers for strip in layer.strips for bag in strip.channelbags
                  if bag.slot == ad.action_slot for fc in bag.fcurves]
    except AttributeError:
        curves = list(act.fcurves)
    for fc in curves:
        if fc.data_path == path:
            for kp in fc.keyframe_points:
                kp.interpolation = "CONSTANT"


def apply_look(plan: dict, new_images, new_materials, new_objects) -> dict:
    """THE LOOK on what one import made -> the counts the report line names. Non-Color on every new image ONLY for a
    gamma plan; each look material's recipe built (``keep`` left alone; a material the recipe refuses kept and
    named); with fade runs, ``ff9_fade`` 1.0 on every MESH object holding a look material and each run keyed on its
    node's rendering objects (``castplan.fade_targets``)."""
    got = {"non_color": 0, "textured": 0, "untextured": 0, "hidden": 0, "kept": 0, "refused": [], "faded": 0,
           "fade_missing": []}
    if plan.get("gamma"):
        for im in new_images:
            im.colorspace_settings.name = "Non-Color"
            got["non_color"] += 1
    look = plan.get("look")
    if look is None:
        return got
    fade = bool(look.get("fade"))
    looked = set()
    for mat in new_materials:
        ex = _look_extras(mat)
        if ex.get("ff9_look") != 1:
            continue
        looked.add(mat.name)
        try:
            r = castplan.material_recipe(ex, fade=fade, name=mat.name)
            if r["kind"] == "keep":
                got["kept"] += 1
                continue
            rebuild_material(mat, r)
        except (ValueError, KeyError, TypeError) as e:
            got["refused"].append("%s (%s)" % (mat.name, e))
            continue
        got["hidden" if r["kind"] == "sub_hidden" else "textured" if r["textured"] else "untextured"] += 1
    if fade:
        rows = [(o.name, o.type, o.parent.name if o.parent else None) for o in new_objects]
        for o in new_objects:
            if o.type == "MESH" and any(s.material is not None and s.material.name in looked for s in o.material_slots):
                o[castplan.FADE_PROPERTY] = 1.0                 # a missing property reads 0: black
        for node, runs in look["fade"].items():
            targets = castplan.fade_targets(node, rows)
            if not targets:
                got["fade_missing"].append(node)
            for name in targets:
                _key_fade(bpy.data.objects[name], castplan.fade_keys(runs))
                got["faded"] += 1
        # THE DEPSGRAPH TAG (R5c review): an ID property set by item access tags nothing, and keyframe_insert on an
        # object the glTF import already animated adds no relation either -- so the VIEW LAYER's evaluated copies
        # (what the viewport draws, Material Preview and Rendered) never received ff9_fade and every look material
        # read it as 0: black opaque props, invisible additive ones. F12 builds a fresh depsgraph and hid it. Tag
        # every object holding the property, after its last write
        for o in new_objects:
            if castplan.FADE_PROPERTY in o.keys():
                o.update_tag()
    return got


def look_line(plan: dict, got: dict) -> str:
    """The report line's look half (empty without a look)."""
    look = plan.get("look")
    if look is None:
        return ""
    fro, tot = look["frozen"]
    bits = ["props look: %d textured + %d untextured material(s)" % (got["textured"], got["untextured"])]
    if tot:
        bits.append("%.0f%% of textured face-draws shown frozen" % (100.0 * fro / tot))
    if got["kept"]:
        bits.append("%d grey" % got["kept"])
    if got["non_color"] or plan["view_transform"] == "Raw":
        bits.append("view transform Raw")
    if look["sub_first"]:
        bits.append("SUB drawn first: hidden")
    if look["sub_off_modal"]:
        bits.append("SUB drawn additive off-modal: %d" % look["sub_off_modal"])
    if look.get("fade"):                                    # THE FADE LAW's runs, keyed on the rendering objects
        bits.append("fade keyed on %d object(s) of %d node(s)" % (got["faded"], len(look["fade"])))
    if got.get("shadows_off"):                              # THE SHADOW SWITCH
        bits.append("EEVEE shadows off (the game draws none)")
    return "; ".join(bits)


_SETTINGS = (("render", ("fps", "fps_base", "resolution_x", "resolution_y", "resolution_percentage",
                         "pixel_aspect_x", "pixel_aspect_y", "use_border", "use_crop_to_border",
                         "border_min_x", "border_max_x", "border_min_y", "border_max_y")),
             ("view_settings", ("view_transform",)),
             ("eevee", ("use_shadows",)),                       # THE SHADOW SWITCH (EEVEE 4.2+ only: skipped before)
             (None, ("frame_start", "frame_end")))


def _snapshot(scene) -> list:
    out = []
    for owner, names in _SETTINGS:
        obj = getattr(scene, owner, None) if owner else scene
        out += [(owner, n, getattr(obj, n)) for n in names if obj is not None and hasattr(obj, n)]
    return out


def set_shadows(scene, plan: dict) -> bool:
    """THE SHADOW SWITCH (``castplan.load_plan``'s ``shadows_off``): a gamma cast turns EEVEE's shadows off --
    EEVEE reserves shadow pages over the whole bounding box of every alpha-blended object, so the look's additive props
    filled the pool on the real casts ("Shadow buffer full" in the viewport, its frame rate falling: Bahamut's beam,
    Madeen), and the game draws no shadows. True when it turned them off; an EEVEE without ``use_shadows`` (before
    4.2) and every other cast (no look, or an all-grey one) are left alone."""
    eevee = getattr(scene, "eevee", None)
    if not plan.get("shadows_off") or eevee is None or not hasattr(eevee, "use_shadows"):
        return False
    eevee.use_shadows = False
    return True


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
            castplan.check_cast_glb(self.filepath, plan["effect"])    # THE CAST'S OWN FILE, before any import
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
        shadows_off = set_shadows(scene, plan)                       # THE SHADOW SWITCH (restored on a failure)
        before = {o.name for o in bpy.data.objects}
        images_before = {im.as_pointer() for im in bpy.data.images}
        materials_before = {m.as_pointer() for m in bpy.data.materials}
        try:
            bpy.ops.import_scene.gltf(filepath=self.filepath)
        except (RuntimeError, AttributeError) as e:
            _restore(scene, saved)                                   # a cancelled operator leaves no undo step
            self.report({"ERROR"}, f"glTF import failed, scene settings restored ({e})")
            return {"CANCELLED"}
        new = [o for o in bpy.data.objects if o.name not in before]
        got = apply_look(plan, [im for im in bpy.data.images if im.as_pointer() not in images_before],
                         [m for m in bpy.data.materials if m.as_pointer() not in materials_before], new)
        got["shadows_off"] = shadows_off
        if got["refused"]:
            self.report({"WARNING"}, "kept the importer's shading on %d look material(s): %s"
                        % (len(got["refused"]), "; ".join(got["refused"][:4])))
        if got["fade_missing"]:
            self.report({"WARNING"}, "found no object for %s: their fade is not keyed" % got["fade_missing"])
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
        lk = look_line(plan, got)
        self.report({"INFO"}, f"ef{plan['effect']:03d} cast: frames {plan['frame_start']}-{plan['frame_end']} at "
                              f"{plan['fps']} fps, looking through the game's camera (Numpad 0)"
                              + (f"; {lk}" if lk else "") + ". View only.")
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

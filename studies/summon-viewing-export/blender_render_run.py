r"""Run INSIDE Blender (``view_gates.py g5``'s BLENDER-R, ``blender_render.run``): import a synthetic cast through the
add-on's Import Cast, render it with EEVEE (F12) to float EXR at the cast's frame, and dump what the judge needs --
the screen triangles of every prop polygon (evaluated: a skinned prop deformed), their loops' vertices and
materials, THE Q TABLE (built in this session), the settings rendered with -- then render the CONTROL variants:

* ``standard``     -- the Standard view with every image sRGB (THE GAMMA CAST undone);
* ``novscale``     -- every rebuilt material's vertex scale set to 1 (the recipe without ``ff9_vscale``);
* ``negemission``  -- each SUB-after material drawn as a NEGATIVE emission over a clear surface (B - F asked of EEVEE);
* ``opa_blended``  -- every textured OPA look material BLENDED in place of the add-on's DITHERED (the same graph,
  sorted per object: THE EQUATION RENDER, and the occluder's must-fail control);
* ``opa_prepass``  -- the same, with the transparent depth prepass (``use_transparency_overlap`` off): the glow's
  must-fail control;
* ``pre``          -- [S8] the key BEFORE the fade's (``<frame pre>``): its screen triangles dumped there too
  (``objects_pre``), THE SKINNED PROP at k 1;
* ``fade_armature`` -- [S8] THE FADE's must-fail control, LAST (not undone): every ``ff9_fade`` f-curve on a MESH
  object an ARMATURE parents moved onto that armature (the mesh's property set 1.0), rendered at ``<frame>``.

    blender -b --factory-startup --python blender_render_run.py -- <cast.glb> <addon dir> <out dir> <frame> <variants> <percent> <samples> <filter> [<frame pre>]
"""
import json
import os
import sys
import time

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view

argv = sys.argv[sys.argv.index("--") + 1:]
glb, addon_dir, out_dir, frame, variants, percent, samples, filt = argv[:8]
frame, percent, samples, filt = int(frame), int(percent), int(samples), float(filt)
frame_pre = int(argv[8]) if len(argv) > 8 else None
variants = [v for v in variants.split(",") if v]
sys.path.insert(0, addon_dir)
import ff9mapkit_blender  # noqa: E402
from ff9mapkit_blender import summon_ops  # noqa: E402

os.makedirs(out_dir, exist_ok=True)
t0 = time.time()
bpy.ops.wm.read_factory_settings(use_empty=True)
ff9mapkit_blender.register()
res = bpy.ops.ff9mk.import_summon_cast(filepath=glb)
sc = bpy.context.scene
r = sc.render
for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
    try:
        r.engine = eng
        break
    except TypeError:
        continue
r.resolution_percentage = percent
r.use_border = False
r.filter_size = filt
r.image_settings.file_format = "OPEN_EXR"
r.image_settings.color_depth = "32"
r.film_transparent = False
try:
    sc.eevee.taa_render_samples = samples
except AttributeError:
    pass
if sc.world is None:
    sc.world = bpy.data.worlds.new("black")
sc.world.color = (0.0, 0.0, 0.0)
# [S8] a world shades through its node tree when it has one (a new world's Background node is 0.05 grey, measured on
# the ``pre`` key, where no background cell covers it): black there too -- what lies behind the key before the fade
for n in (sc.world.node_tree.nodes if getattr(sc.world, "node_tree", None) is not None else ()):
    if n.bl_idname == "ShaderNodeBackground":
        n.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
sc.frame_set(frame)
W, H = r.resolution_x * percent // 100, r.resolution_y * percent // 100
rep = {"result": sorted(res), "addon": list(ff9mapkit_blender.bl_info["version"]),
       "addon_file": os.path.abspath(ff9mapkit_blender.__file__), "blender": bpy.app.version_string,
       "engine": r.engine, "size": [W, H], "frame": frame, "filter_size": r.filter_size,
       "samples": getattr(sc.eevee, "taa_render_samples", None), "view_transform": sc.view_settings.view_transform,
       "images": {im.name: im.colorspace_settings.name for im in bpy.data.images if im.source == "FILE"}}

# ---- THE Q TABLE, built here
me = bpy.data.meshes.new("ff9_q")
verts, faces = [], []
for i in range(256):
    verts += [(i, 0, 0), (i + 1, 0, 0), (i, 1, 0)]
    faces.append((3 * i, 3 * i + 1, 3 * i + 2))
me.from_pydata(verts, [], faces)
lay = me.color_attributes.new("Q", "BYTE_COLOR", "CORNER")
lay.data.foreach_set("color", np.repeat(np.arange(256, dtype=np.float32) / np.float32(255.0), 12))
back = np.zeros(256 * 12, np.float32)
lay.data.foreach_get("color", back)
rep["q"] = back.reshape(-1, 4)[0::3, 0].astype(float).tolist()
bpy.data.meshes.remove(me)

# ---- the screen triangles of every prop polygon (evaluated)
cam = sc.camera


def dump_objects():
    """Every prop MESH object's evaluated polygons on screen at the scene's current frame."""
    dg = bpy.context.evaluated_depsgraph_get()
    objs = {}
    for o in bpy.data.objects:
        if o.type != "MESH" or not (o.name.startswith("ff9_prop_") or (o.parent and o.parent.name.startswith("ff9_prop_"))):
            continue
        ev = o.evaluated_get(dg)
        m = ev.to_mesh()
        mw = ev.matrix_world.copy()
        scr = []
        for v in m.vertices:
            p = world_to_camera_view(sc, sc.camera, mw @ v.co)
            scr.append([p.x * W, (1.0 - p.y) * H, p.z])
        polys = []
        for poly in m.polygons:
            mat = o.material_slots[poly.material_index].material if o.material_slots else None
            polys.append({"v": [m.loops[li].vertex_index for li in poly.loop_indices],
                          "mat": mat.name if mat else None})
        objs[o.name] = {"parent": o.parent.name if o.parent else None, "scale": [abs(x) for x in mw.to_scale()],
                        "screen": scr, "polys": polys}
        ev.to_mesh_clear()
    return objs


def fade_curves(o):
    """``o``'s own ``ff9_fade`` f-curves (its slot in the shared layered action) -> [(channelbag, f-curve)]."""
    ad = o.animation_data
    act = ad.action if ad else None
    if act is None:
        return []
    try:
        return [(bag, fc) for layer in act.layers for strip in layer.strips for bag in strip.channelbags
                if bag.slot == ad.action_slot for fc in bag.fcurves if fc.data_path == FADE_PATH]
    except AttributeError:
        return [(act, fc) for fc in act.fcurves if fc.data_path == FADE_PATH]


FADE_PATH = '["ff9_fade"]'
rep["objects"] = dump_objects()
rep["fade_curves"] = {o.name: [[float(kp.co[0]), float(kp.co[1]), kp.interpolation] for _b, fc in fade_curves(o)
                               for kp in fc.keyframe_points] for o in bpy.data.objects if fade_curves(o)}
rep["fade_props"] = {o.name: float(o["ff9_fade"]) for o in bpy.data.objects if "ff9_fade" in o.keys()}
rep["materials"] = {m.name: {k: m[k] for k in m.keys() if k.startswith("ff9_")} | {"method": m.surface_render_method}
                    for m in bpy.data.materials}


def render(tag):
    path = os.path.join(out_dir, "render_%s.exr" % tag)
    r.filepath = path
    t = time.time()
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path)
    px = np.empty(img.size[0] * img.size[1] * 4, np.float32)
    img.pixels.foreach_get(px)
    a = px.reshape(img.size[1], img.size[0], 4)[::-1].copy()
    bpy.data.images.remove(img)
    npy = os.path.join(out_dir, "render_%s.npy" % tag)
    np.save(npy, a)
    rep.setdefault("renders", {})[tag] = {"npy": npy, "seconds": round(time.time() - t, 1)}


def look_mats():
    return [m for m in bpy.data.materials if m.get("ff9_look") == 1 and m.node_tree
            and any(n.name.startswith(summon_ops.LOOK_NODE) for n in m.node_tree.nodes)]


render("faithful")
for v in variants:
    if v == "standard":
        sc.view_settings.view_transform = "Standard"
        saved = {im.name: im.colorspace_settings.name for im in bpy.data.images if im.source == "FILE"}
        for im in bpy.data.images:
            if im.source == "FILE":
                im.colorspace_settings.name = "sRGB"
        render(v)
        sc.view_settings.view_transform = rep["view_transform"]
        for name, cs in saved.items():
            bpy.data.images[name].colorspace_settings.name = cs
    elif v == "novscale":
        saved = []
        for m in look_mats():
            n = m.node_tree.nodes.get(summon_ops.LOOK_NODE + "scale")
            if n is not None:
                saved.append((n, n.inputs[0].default_value))
                n.inputs[0].default_value = 1.0
        rep["novscale_nodes"] = len(saved)
        render(v)
        for n, val in saved:
            n.inputs[0].default_value = val
    elif v in ("opa_blended", "opa_prepass"):
        saved = []
        for m in look_mats():
            if m.get("ff9_blend") == "OPA" and m.get("ff9_texture") == "vram":
                saved.append((m, m.surface_render_method, m.use_transparency_overlap))
                m.surface_render_method = "BLENDED"
                if v == "opa_prepass":                      # the transparent depth prepass: "Show Backface" off
                    m.use_transparency_overlap = False
        rep[v + "_materials"] = len(saved)
        render(v)
        for m, meth, overlap in saved:
            m.surface_render_method = meth
            m.use_transparency_overlap = overlap
    elif v == "pre":                                    # [S8] the key before the fade: THE SKINNED PROP at k 1
        sc.frame_set(frame_pre)
        rep["objects_pre"] = dump_objects()
        render(v)
        sc.frame_set(frame)
    elif v == "fade_armature":                          # [S8] the fade keyed on the ARMATURE: LAST, not undone
        moved = []
        for o in list(bpy.data.objects):
            if o.type != "MESH" or o.parent is None or o.parent.type != "ARMATURE":
                continue
            curves = fade_curves(o)
            if not curves:
                continue
            arm = o.parent
            keys = [(float(kp.co[0]), float(kp.co[1])) for _b, fc in curves for kp in fc.keyframe_points]
            for bag, fc in curves:
                bag.fcurves.remove(fc)
            o["ff9_fade"] = 1.0
            for f, val in keys:
                arm["ff9_fade"] = val
                arm.keyframe_insert(FADE_PATH, frame=f)
            for _b, fc in fade_curves(arm):
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"
            moved.append([o.name, arm.name, len(keys)])
        rep["fade_armature"] = moved
        sc.frame_set(frame)
        render(v)
    elif v == "negemission":
        saved = []
        for m in look_mats():
            if m.get("ff9_sub") != "after":
                continue
            nt = m.node_tree
            out = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial" and n.is_active_output)
            old = out.inputs["Surface"].links[0].from_socket
            inv = nt.nodes.get(summon_ops.LOOK_NODE + "one_minus")
            colour = inv.inputs["Color"].links[0].from_socket                 # F, the colour the stand-in inverts
            em = nt.nodes.new("ShaderNodeEmission")
            em.inputs["Strength"].default_value = -1.0
            nt.links.new(colour, em.inputs["Color"])
            clear = nt.nodes.new("ShaderNodeBsdfTransparent")
            add = nt.nodes.new("ShaderNodeAddShader")
            nt.links.new(clear.outputs[0], add.inputs[0])
            nt.links.new(em.outputs[0], add.inputs[1])
            nt.links.new(add.outputs[0], out.inputs["Surface"])
            saved.append((nt, out, old))
        rep["negemission_materials"] = len(saved)
        render(v)
        for nt, out, old in saved:
            nt.links.new(old, out.inputs["Surface"])
rep["seconds"] = round(time.time() - t0, 1)
json.dump(rep, open(os.path.join(out_dir, "render_report.json"), "w"), indent=1)
print("RENDER-OK", W, H, list(rep.get("renders", {})))

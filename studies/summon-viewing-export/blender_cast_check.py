r"""Run INSIDE Blender (``view_gates.py g2`` launches it): import a cast through the add-on's Import Cast and
report what Blender made of it, plus the CONTROL -- the same .glb through a plain glTF import.

    blender -b --factory-startup --python blender_cast_check.py -- <cast.glb> <capture json> <report.json> <addon dir>

<capture json> lists, per sampled plugin frame, world points (PSX units) and where the plugin's exact float
projection puts them; the report says where Blender's camera puts them (``world_to_camera_view``).
"""
import json
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

glb, probes, report, addon_dir = sys.argv[sys.argv.index("--") + 1:][:4]
sys.path.insert(0, addon_dir)
import ff9mapkit_blender  # noqa: E402

out = {}


def keys_info(obj):
    ad = obj.animation_data
    act = ad.action if ad else None
    if act is None:
        return None
    try:                                                   # Blender 5.x: layered actions, channels in slots
        curves = [fc for layer in act.layers for strip in layer.strips
                  for bag in strip.channelbags for fc in bag.fcurves]
    except AttributeError:
        curves = list(act.fcurves)
    pts = [kp for fc in curves for kp in fc.keyframe_points]
    return {"curves": len(curves), "keys": len(pts),
            "non_integer_frames": sum(1 for kp in pts if abs(kp.co[0] - round(kp.co[0])) > 1e-4),
            "interpolations": sorted({kp.interpolation for kp in pts}),
            "frame_range": [min(kp.co[0] for kp in pts), max(kp.co[0] for kp in pts)] if pts else None}


def lens_keys(cam_data):
    ad = cam_data.animation_data
    if not ad or not ad.action:
        return 0
    try:
        curves = [fc for layer in ad.action.layers for strip in layer.strips
                  for bag in strip.channelbags for fc in bag.fcurves]
    except AttributeError:
        curves = list(ad.action.fcurves)
    return sum(len(fc.keyframe_points) for fc in curves if fc.data_path == "lens")


# ---- 1. the add-on's Import Cast
bpy.ops.wm.read_factory_settings(use_empty=True)
ff9mapkit_blender.register()
res = bpy.ops.ff9mk.import_summon_cast(filepath=glb)
scene = bpy.context.scene
cam = scene.camera
out["addon"] = {"result": sorted(res), "fps": scene.render.fps, "fps_base": scene.render.fps_base,
                "frame_range": [scene.frame_start, scene.frame_end],
                "resolution": [scene.render.resolution_x, scene.render.resolution_y],
                "border": [scene.render.border_min_y, scene.render.border_max_y, scene.render.use_border],
                "camera": cam.name if cam else None,
                "camera_det": cam.matrix_world.to_3x3().determinant() if cam else None,
                "keys": keys_info(cam) if cam else None,
                "lens_keys": lens_keys(cam.data) if cam else 0}

# ---- 2. project the probe points through Blender's camera at their frames
rows = json.load(open(probes))
W, Hh = scene.render.resolution_x, scene.render.resolution_y
errs = []
for fr in rows:
    scene.frame_set(fr["frame"])
    for p, (ex, ey) in zip(fr["points"], fr["expect"]):
        v = world_to_camera_view(scene, cam, Vector(p))
        if v.z <= 0:
            continue
        bx, by = v.x * W, (1.0 - v.y) * Hh                 # Blender y up from the bottom -> screen y down
        errs.append(max(abs(bx - ex), abs(by - ey)))
errs.sort()
n = len(errs)
out["projection"] = {"points": n, "median": errs[n // 2] if n else None,
                     "p99": errs[int(n * 0.99)] if n else None, "max": errs[-1] if n else None}

# ---- 3. CONTROL: the same file through a plain glTF import into a default scene (24 fps, 1-250)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
plain = next((o for o in bpy.data.objects if o.type == "CAMERA"), None)
out["plain_import"] = {"fps": bpy.context.scene.render.fps,
                       "frame_range": [bpy.context.scene.frame_start, bpy.context.scene.frame_end],
                       "keys": keys_info(plain) if plain else None}
json.dump(out, open(report, "w"), indent=1)
print("CAST-CHECK", json.dumps(out))

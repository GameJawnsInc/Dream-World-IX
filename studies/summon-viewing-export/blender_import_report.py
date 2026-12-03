r"""Run INSIDE Blender (``view_gates.py g5``'s THE v1 CHECK): import a cast through one add-on build's Import Cast in a
fresh scene and report what it left -- the view transform, every image's colour space and a digest of its pixels, and
what feeds each material's Material Output (``blender_look.v1_verdict`` compares two such reports: the same
``--no-look`` cast under 0.9.36 and under 0.9.35's code path).

    blender -b --factory-startup --python blender_import_report.py -- <cast.glb> <addon dir> <report.json>
"""
import hashlib
import json
import os
import sys

import bpy
import numpy as np

glb, addon_dir, report = sys.argv[sys.argv.index("--") + 1:][:3]
sys.path.insert(0, addon_dir)
import ff9mapkit_blender  # noqa: E402

bpy.ops.wm.read_factory_settings(use_empty=True)
ff9mapkit_blender.register()
res = bpy.ops.ff9mk.import_summon_cast(filepath=glb)
sc = bpy.context.scene
out = {"result": sorted(res), "addon": list(ff9mapkit_blender.bl_info["version"]),
       "addon_file": os.path.abspath(ff9mapkit_blender.__file__),
       "view_transform": sc.view_settings.view_transform, "images": {}, "materials": {}}
for img in bpy.data.images:
    if img.source != "FILE":
        continue
    px = np.empty(len(img.pixels), np.float32)
    img.pixels.foreach_get(px)
    out["images"][img.name] = [img.colorspace_settings.name, bool(img.colorspace_settings.is_data),
                               list(img.size), hashlib.sha256(px.tobytes()).hexdigest()]
for m in bpy.data.materials:
    if not m.node_tree:
        continue
    outs = [n for n in m.node_tree.nodes if n.bl_idname == "ShaderNodeOutputMaterial"]
    act = [n for n in outs if n.is_active_output] or outs
    link = act[0].inputs["Surface"].links[0] if act and act[0].inputs["Surface"].is_linked else None
    out["materials"][m.name] = {"surface": link.from_node.bl_idname if link else None,
                                "nodes": len(m.node_tree.nodes), "method": m.surface_render_method}
json.dump(out, open(report, "w"), indent=1)
print("IMPORT-REPORT", len(out["images"]), "images,", len(out["materials"]), "materials")

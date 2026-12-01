r"""Run INSIDE Blender: import a cast through the add-on's Import Cast and render chosen frames through the
cast camera (Workbench, textured, back faces culled as the plugin culls them), for the owner's blind
handedness check (``chirality.py``).

    blender -b --factory-startup --python blender_cast_render.py -- <cast.glb> <out dir> <frames,...> <addon dir>
"""
import sys
from pathlib import Path

import bpy

glb, out_dir, frames, addon_dir = sys.argv[sys.argv.index("--") + 1:][:4]
sys.path.insert(0, addon_dir)
import ff9mapkit_blender  # noqa: E402

bpy.ops.wm.read_factory_settings(use_empty=True)
ff9mapkit_blender.register()
bpy.ops.ff9mk.import_summon_cast(filepath=glb)
scene = bpy.context.scene
scene.render.engine = "BLENDER_WORKBENCH"
shading = scene.display.shading
shading.light = "FLAT"
shading.color_type = "TEXTURE"
shading.show_backface_culling = True
scene.render.resolution_percentage = 300
scene.render.use_border = False                                 # the whole 320x240 plane, scaled 3x
scene.render.image_settings.file_format = "PNG"
if scene.world is None:
    scene.world = bpy.data.worlds.new("cast")
scene.world.color = (0.08, 0.08, 0.1)
out = Path(out_dir)
out.mkdir(parents=True, exist_ok=True)
for f in [int(x) for x in frames.split(",")]:
    scene.frame_set(f)
    scene.render.filepath = str(out / ("frame_%04d.png" % f))
    bpy.ops.render.render(write_still=True)
print("RENDERED", frames)

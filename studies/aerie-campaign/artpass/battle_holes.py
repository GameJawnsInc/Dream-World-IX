"""Find the built arena's holes and back faces without the game. Runs INSIDE Blender.

    blender -b -P artpass/battle_holes.py -- <project dir> <out dir> [--sky]

The built map (its own FBX and textures) from a ring of battle-like cameras, drawn so its faults cannot hide:

  - a face seen from BEHIND is flat red (the engine culls it: in the game that pixel shows whatever is behind);
    a sheet the map holds wound both ways is drawn from both sides, as the game draws it;
  - where no face is at all, the world is flat magenta (the sky layer is left out unless --sky): from inside
    the bowl, magenta BELOW the cliff tops or between two pieces of rock is a hole; magenta over the open
    sides is the sky's place and is right.

Prints, per view, the share of the frame that is red and that is magenta, and writes holes_<view>.png and one
sheet, holes.png. What it cannot show is the ground layer's missing depth (see battle_preview.py).
"""
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "ff9mapkit"))
from ff9mapkit.battle import fbx  # noqa: E402

S = 0.001                                                  # battle units -> Blender units
RING = [(r, h) for h in (700, 2600) for r in (5200,)]
AZ = 8
RED, MAGENTA = (1.0, 0.0, 0.0, 1.0), (1.0, 0.0, 1.0, 1.0)


def material(proj, tex, two_sided=False):
    m = bpy.data.materials.new(tex)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    front = nt.nodes.new("ShaderNodeEmission")
    back = nt.nodes.new("ShaderNodeEmission")
    back.inputs[0].default_value = RED
    if two_sided:                                          # (the back is drawn too: the same picture)
        back = front
    img = nt.nodes.new("ShaderNodeTexImage")
    img.image = bpy.data.images.load(str(proj / f"{tex}.png"))
    img.extension = "EXTEND"
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(img.outputs[0], front.inputs[0])
    nt.links.new(geo.outputs["Backfacing"], mix.inputs[0])
    nt.links.new(front.outputs[0], mix.inputs[1])
    nt.links.new(back.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    m.use_backface_culling = False
    return m


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    proj, outdir = Path(argv[0]), Path(argv[1])
    with_sky = "--sky" in argv
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    groups = fbx.parse_fbx(next(proj.glob("BBG_B*.fbx")).read_text(encoding="utf-8"))
    mats = {}
    for gi, g in enumerate(groups):
        if g.get("name") == "Group_8" and not with_sky:
            continue
        V = [(v[0] * S, v[2] * S, v[1] * S) for v in g["verts"]]
        for si, sm in enumerate(g["submeshes"]):
            me = bpy.data.meshes.new(f"g{gi}_{si}")
            # a triangle that is in the map wound both ways is a two-sided sheet: drawn once here, never red
            seen, single, both = {}, [], False
            for t in sm["tris"]:
                k = tuple(sorted(t))
                if k in seen:
                    both = True
                    continue
                seen[k] = 1
                single.append(tuple(t[::-1]))
            me.from_pydata(V, [], single)
            uv = me.uv_layers.new()
            for poly in me.polygons:
                for li in poly.loop_indices:
                    uv.data[li].uv = g["uvs"][me.loops[li].vertex_index]
            key = (sm["texture"], both)
            if key not in mats:
                mats[key] = material(proj, *key)
            me.materials.append(mats[key])
            sc.collection.objects.link(bpy.data.objects.new(me.name, me))
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = MAGENTA
    world.node_tree.nodes["Background"].inputs[1].default_value = 1.0
    sc.world = world
    engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = 960, 540
    sc.view_settings.view_transform = "Standard"
    sc.render.film_transparent = False
    cd = bpy.data.cameras.new("cam")
    cd.clip_start, cd.clip_end, cd.lens = 0.3, 200, 22
    co = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(co)
    sc.camera = co
    outdir.mkdir(parents=True, exist_ok=True)
    shots = []
    for r, h in RING:
        for k in range(AZ):
            th = 2 * math.pi * k / AZ
            # (battle x, z) -> Blender (x, y); azimuth 0 = from the party's side (-z), looking at the boss
            co.location = (r * math.sin(th) * S, -r * math.cos(th) * S, h * S)
            d = Vector((0.0, 0.0, 0.9)) - co.location
            co.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
            name = f"holes_h{h}_a{k * 360 // AZ:03d}"
            sc.render.filepath = str(outdir / f"{name}.png")
            bpy.ops.render.render(write_still=True)
            im = bpy.data.images.load(sc.render.filepath)
            px = np.array(im.pixels[:], np.float32).reshape(-1, 4)
            red = float(((px[:, 0] > 0.9) & (px[:, 1] < 0.1) & (px[:, 2] < 0.1)).mean() * 100)
            mag = float(((px[:, 0] > 0.9) & (px[:, 1] < 0.1) & (px[:, 2] > 0.9)).mean() * 100)
            print(f"view {name}: back faces {red:.2f}%  nothing {mag:.2f}%", flush=True)
            shots.append(sc.render.filepath)
    print("SHOTS " + "|".join(shots))


main()

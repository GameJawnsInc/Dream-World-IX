"""The Root Chamber's blockout -> a battle arena's geometry and baked textures. Runs INSIDE Blender.

    blender -b studies/village-cave-campaign/out/lair/scene_blockout.blend -P battle_bake.py -- --out DIR

(battle_arena.py runs this, then turns its output into the battle map.) Opens the lair's saved blockout
scene (written by its render step), and:

  1. keeps only the geometry within --radius (field units) of the chamber's centre: the walls, roots,
     throne and lamp-stone, not the distant terrain;
  2. decimates it to about --target triangles (a battle map is a few thousand to a few tens of thousands);
  3. splits the FLOOR (faces facing up, at floor height) from everything else: the floor becomes the
     map's Group_2 (the ground shader, drawn under the fighters), the rest its Group_0;
  4. unwraps each part and BAKES its colour and lighting (Cycles, COMBINED) from the scene's own lamps,
     so the arena is lit exactly like the field it comes from;
  5. writes DIR/bake_<part>.exr (linear) and DIR/arena.json: per part, every triangle corner's position
     (FIELD units: east, north, up), uv and normal.

Nothing here knows the battle's scale or axes; battle_arena.py does that.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy

STAGE_SCALE = 0.01                    # bl_block.SCALE: Blender units per field unit


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--cx", type=float, default=0.0)          # the chamber's centre, field units
    ap.add_argument("--cz", type=float, default=-150.0)
    ap.add_argument("--radius", type=float, default=1750.0)   # keep geometry within this of the centre
    ap.add_argument("--target", type=int, default=24000)      # triangles after decimation
    ap.add_argument("--floor_up", type=float, default=40.0)   # a floor face is below this height ...
    ap.add_argument("--floor_nz", type=float, default=0.92)   # ... and faces up at least this much
    ap.add_argument("--tex", type=int, default=2048)
    ap.add_argument("--floor_tex", type=int, default=1024)
    ap.add_argument("--samples", type=int, default=96)
    return ap.parse_args(argv)


def gpu(sc):
    sc.render.engine = "CYCLES"
    try:
        pr = bpy.context.preferences.addons["cycles"].preferences
        pr.compute_device_type = "HIP"
        pr.get_devices()
        for d in pr.devices:
            d.use = d.type == "HIP"
        if any(d.use for d in pr.devices):
            sc.cycles.device = "GPU"
    except Exception as e:                                    # noqa: BLE001
        print("GPU unavailable, baking on CPU:", e)


def main():
    a = args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    sc = bpy.context.scene
    gpu(sc)
    sc.cycles.samples = a.samples
    sc.cycles.use_denoising = False

    for o in list(bpy.data.objects):
        if o.type == "CAMERA":
            bpy.data.objects.remove(o, do_unlink=True)
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = "arena"

    # 1. crop to the chamber
    cx, cz, R = a.cx * STAGE_SCALE, a.cz * STAGE_SCALE, a.radius * STAGE_SCALE
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    far = [f for f in bm.faces if math.hypot(f.calc_center_median().x - cx, f.calc_center_median().y - cz) > R]
    bmesh.ops.delete(bm, geom=far, context="FACES")
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(ob.data)
    n0 = len(bm.faces)
    bm.free()
    print(f"cropped to {n0} triangles within {a.radius:.0f} of ({a.cx:.0f},{a.cz:.0f})")

    # 2. decimate (collapse keeps the colour attribute, interpolated)
    if n0 > a.target:
        m = ob.modifiers.new("dec", "DECIMATE")
        m.decimate_type = "COLLAPSE"
        m.ratio = a.target / n0
        bpy.ops.object.modifier_apply(modifier="dec")
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bm.to_mesh(ob.data)
        print(f"decimated to {len(bm.faces)} triangles")
        bm.free()

    # 3. split the floor off
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    up, nz = a.floor_up * STAGE_SCALE, a.floor_nz
    floor = [f for f in bm.faces if f.normal.z >= nz and f.calc_center_median().z <= up]
    rest = [f for f in bm.faces if f not in set(floor)]
    parts = {}
    for name, faces in (("floor", floor), ("walls", rest)):
        b2 = bm.copy()
        keep = {f.index for f in faces}
        b2.faces.ensure_lookup_table()
        bmesh.ops.delete(b2, geom=[f for f in b2.faces if f.index not in keep], context="FACES")
        me = bpy.data.meshes.new(name)
        b2.to_mesh(me)
        b2.free()
        for mat in ob.data.materials:
            me.materials.append(mat.copy())                    # a part's own copies: each bakes to its own image
        o2 = bpy.data.objects.new(name, me)
        sc.collection.objects.link(o2)
        parts[name] = o2
        print(f"{name}: {len(me.polygons)} triangles")
    bm.free()
    bpy.data.objects.remove(ob, do_unlink=True)

    # 4. unwrap + bake each part
    for name, o2 in parts.items():
        size = a.floor_tex if name == "floor" else a.tex
        bpy.ops.object.select_all(action="DESELECT")
        o2.select_set(True)
        bpy.context.view_layer.objects.active = o2
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004, area_weight=0.0)
        bpy.ops.object.mode_set(mode="OBJECT")
        img = bpy.data.images.new(f"bake_{name}", size, size, float_buffer=True)
        for mat in o2.data.materials:
            nt = mat.node_tree
            node = nt.nodes.new("ShaderNodeTexImage")
            node.image = img
            for n in nt.nodes:
                n.select = False
            node.select = True
            nt.nodes.active = node
        sc.render.bake.margin = 6
        # the floor casts no shadow while the WALLS bake: the parts of props that dip under the floor surface
        # (the rubble and knuckle mounds at the walls' foot) then bake lit, not black. The battle floor draws
        # with no depth (Group_2's ground shader, which must stay: with depth it hides the fighters' shadows),
        # so whatever lies under it shows through, and a black-baked bit shows as a hard black wedge.
        other = parts["floor"] if name == "walls" else None
        if other is not None:
            other.visible_shadow = False
        bpy.ops.object.bake(type="COMBINED")
        if other is not None:
            other.visible_shadow = True
        img.filepath_raw = str(out / f"bake_{name}.exr")
        img.file_format = "OPEN_EXR"
        img.save()
        import numpy as np                                     # Blender's own; CPython has no EXR reader here
        px = np.empty(size * size * 4, np.float32)
        img.pixels.foreach_get(px)
        np.save(out / f"bake_{name}.npy", px.reshape(size, size, 4)[::-1, :, :3])   # row 0 = TOP (image order)
        print(f"baked {name} -> {img.filepath_raw}")

    # 5. the corners, in field units
    data = {}
    for name, o2 in parts.items():
        me = o2.data
        uv = me.uv_layers.active.data
        me.calc_loop_triangles()
        P, U, N = [], [], []
        for t in me.loop_triangles:
            for li in t.loops:
                v = me.vertices[me.loops[li].vertex_index].co
                P.append([v.x / STAGE_SCALE, v.y / STAGE_SCALE, v.z / STAGE_SCALE])
                U.append([uv[li].uv.x, uv[li].uv.y])
                n = t.normal if not t.use_smooth else me.loops[li].normal
                N.append([n.x, n.y, n.z])
        data[name] = {"pos": P, "uv": U, "normal": N}
    (out / "arena.json").write_text(json.dumps(data), encoding="utf-8")
    print("wrote", out / "arena.json")


main()

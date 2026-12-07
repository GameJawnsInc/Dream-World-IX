"""The Root Chamber's battle scene -> a battle arena's geometry and baked textures. Runs INSIDE Blender.

    blender -b studies/village-cave-campaign/out/lair_battle/scene_battle.blend -P battle_bake.py -- --out DIR

(battle_arena.py runs this, then turns its output into the battle map.) Opens the chamber as
`scenes/lair.py --battle 1` saved it, and:

  1. keeps only the geometry within --radius (field units) of the chamber's centre;
  2. sorts it into three PARTS by what it is (the Stage names an object after its material):
       floor -- the ground's faces that face up at floor height: the map's Group_2 (the ground shader,
                drawn under the fighters), unwrapped straight down, so its texture is a plan of the floor;
       rock  -- the rest of the ground (the cave wall), decimated to --target triangles, plus the stones;
       bark  -- every root (wall roots, throne, arch, canopy) and the crystals. Not decimated: a collapsed
                tube is a torn one;
     the lamp-stone itself is left in the scene as a light and NOT baked: battle_arena.py draws it;
  3. gives each part's surface its own grain (a noise in object space driving colour and a bump: packed
     earth, layered rock, lengthwise bark), which the bake turns into texture; shades everything smooth;
  4. BAKES each part's colour and lighting (Cycles, COMBINED) from the scene's own lamps, so the arena is
     lit by the lamp-stone exactly as the field picture is;
  5. writes DIR/bake_<part>.exr + .npy (linear) and DIR/arena.json: per part, every triangle corner's
     position (FIELD units: east, north, up), uv and normal.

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
# per part, the grain = (noise scale, vertical squash, bump strength, bump distance, colour swing)
GRAIN = {"floor": (9.0, 1.0, 0.45, 0.05, 0.16),      # packed earth: fine, even
         "rock": (2.4, 2.6, 1.0, 0.14, 0.22),        # squashed vertically: the wall reads as layered stone
         "bark": (6.5, 0.1, 0.9, 0.06, 0.24)}        # stretched vertically: grooves along a standing root
# the floor alone: broad patches of lighter and darker earth, and a net of drying cracks. From a battle camera
# it is half the picture, and one even colour across it read as a bare stage
PATCH = (0.75, 0.22)                                  # noise scale, colour swing
CRACK = (2.3, 0.035, 0.5)                             # cell scale, crack half-width (cell units), darkening


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--cx", type=float, default=0.0)          # the chamber's centre, field units
    ap.add_argument("--cz", type=float, default=-150.0)
    ap.add_argument("--radius", type=float, default=1750.0)   # keep geometry within this of the centre
    ap.add_argument("--target", type=int, default=22000)      # the ground's triangles after decimation
    ap.add_argument("--floor_up", type=float, default=40.0)   # a floor face is below this height ...
    ap.add_argument("--floor_nz", type=float, default=0.92)   # ... and faces up at least this much
    ap.add_argument("--tex", type=int, default=2048)
    ap.add_argument("--samples", type=int, default=128)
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


def kind(ob):
    """What an object of the Stage's is, from its name (`<material>_<piece>_<flags>`)."""
    n = ob.name
    if n.startswith(("glow_soft", "bark")):
        return "bark"
    if n.startswith("glow"):
        return "orb"
    if n.startswith("stone"):
        return "stone"
    return "ground"


def only(ob):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob


def join(obs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    if len(obs) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name
    return ob


def crop(ob, cx, cz, R):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    far = [f for f in bm.faces if math.hypot(f.calc_center_median().x - cx, f.calc_center_median().y - cz) > R]
    bmesh.ops.delete(bm, geom=far, context="FACES")
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(ob.data)
    n = len(bm.faces)
    bm.free()
    return n


def grain(mat, part):
    """Give a vertex-colour material the part's grain. An emission material (the crystals) becomes a lit surface
    that also glows: pure emission bakes to one flat colour, and a crystal drew as a paper cut-out."""
    nt = mat.node_tree
    p = nt.nodes.get("Principled BSDF")
    vc = next((n for n in nt.nodes if n.type == "VERTEX_COLOR"), None)
    if vc is None:
        return
    if p is None:
        outn = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
        p = nt.nodes.new("ShaderNodeBsdfPrincipled")
        p.inputs["Roughness"].default_value = 0.25
        p.inputs["Emission Strength"].default_value = 0.55
        nt.links.new(vc.outputs["Color"], p.inputs["Base Color"])
        nt.links.new(vc.outputs["Color"], p.inputs["Emission Color"])
        nt.links.new(p.outputs["BSDF"], outn.inputs["Surface"])
        return
    scale, squash, bump, dist, swing = GRAIN[part]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale, scale * squash)
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 1.0
    nz.inputs["Detail"].default_value = 9.0
    nz.inputs["Roughness"].default_value = 0.62
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = 0.3, 0.7
    mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = 1.0 - swing, 1.0 + swing
    nt.links.new(nz.outputs[0], mr.inputs["Value"])
    mul = nt.nodes.new("ShaderNodeVectorMath")
    mul.operation = "SCALE"
    nt.links.new(vc.outputs["Color"], mul.inputs[0])
    shade = mr.outputs[0]
    if part == "floor":
        def times(a, b):
            m = nt.nodes.new("ShaderNodeMath")
            m.operation = "MULTIPLY"
            nt.links.new(a, m.inputs[0])
            nt.links.new(b, m.inputs[1])
            return m.outputs[0]

        def ranged(src, lo, hi, to_lo, to_hi):
            r = nt.nodes.new("ShaderNodeMapRange")
            r.inputs["From Min"].default_value, r.inputs["From Max"].default_value = lo, hi
            r.inputs["To Min"].default_value, r.inputs["To Max"].default_value = to_lo, to_hi
            nt.links.new(src, r.inputs["Value"])
            return r.outputs[0]
        big = nt.nodes.new("ShaderNodeTexNoise")
        big.inputs["Scale"].default_value = PATCH[0]
        big.inputs["Detail"].default_value = 3.0
        nt.links.new(tc.outputs["Object"], big.inputs["Vector"])
        shade = times(shade, ranged(big.outputs[0], 0.3, 0.7, 1.0 - PATCH[1], 1.0 + PATCH[1]))
        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.feature = "DISTANCE_TO_EDGE"
        vor.inputs["Scale"].default_value = CRACK[0]
        nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
        shade = times(shade, ranged(vor.outputs["Distance"], 0.0, CRACK[1], 1.0 - CRACK[2], 1.0))
    nt.links.new(shade, mul.inputs["Scale"])
    nt.links.new(mul.outputs["Vector"], p.inputs["Base Color"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = bump
    bp.inputs["Distance"].default_value = dist
    nt.links.new(nz.outputs[0], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], p.inputs["Normal"])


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

    # 1 + 2. crop, and sort by kind
    cx, cz, R = a.cx * STAGE_SCALE, a.cz * STAGE_SCALE, a.radius * STAGE_SCALE
    by = {}
    for o in meshes:
        k = kind(o)
        if k != "orb":
            n = crop(o, cx, cz, R)
            if n == 0:
                bpy.data.objects.remove(o, do_unlink=True)
                continue
        by.setdefault(k, []).append(o)
    ground = join(by["ground"], "ground")
    n0 = len(ground.data.polygons)
    print(f"ground: {n0} triangles within {a.radius:.0f} of ({a.cx:.0f},{a.cz:.0f})")

    # the floor comes off the ground BEFORE the decimation: its outline is the wall's foot, and a collapse
    # across that line is what tore it
    bm = bmesh.new()
    bm.from_mesh(ground.data)
    up, nz = a.floor_up * STAGE_SCALE, a.floor_nz
    is_floor = {f.index for f in bm.faces if f.normal.z >= nz and f.calc_center_median().z <= up}
    halves = {}
    for name, keep in (("floor", True), ("wall", False)):
        b2 = bm.copy()
        b2.faces.ensure_lookup_table()
        bmesh.ops.delete(b2, geom=[f for f in b2.faces if (f.index in is_floor) != keep], context="FACES")
        me = bpy.data.meshes.new(name)
        b2.to_mesh(me)
        b2.free()
        for mat in ground.data.materials:
            me.materials.append(mat)
        o2 = bpy.data.objects.new(name, me)
        sc.collection.objects.link(o2)
        halves[name] = o2
    bm.free()
    bpy.data.objects.remove(ground, do_unlink=True)
    for name, o2 in halves.items():
        n = len(o2.data.polygons)
        # the floor is never decimated: a collapse moves its rim off the wall's foot, and the gap is a hole
        if name == "wall" and n > a.target:
            want = a.target
            only(o2)
            m = o2.modifiers.new("dec", "DECIMATE")
            m.decimate_type = "COLLAPSE"
            m.ratio = want / n
            bpy.ops.object.modifier_apply(modifier="dec")
            crop(o2, cx, cz, R * 2)                           # (triangulates what the collapse left)
        print(f"{name}: {n} -> {len(o2.data.polygons)} triangles")

    parts = {"floor": halves["floor"],
             "rock": join([halves["wall"]] + by.get("stone", []), "rock"),
             "bark": join(by["bark"], "bark")}
    for name, o2 in parts.items():
        o2.name = name
        me = o2.data
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        for i, mat in enumerate(list(me.materials)):          # a part's own copies: each bakes to its own image
            me.materials[i] = mat.copy()
            grain(me.materials[i], name)
        me.update()
        print(f"{name}: {len(me.polygons)} triangles")

    # 3. unwrap + bake each part
    for name, o2 in parts.items():
        only(o2)
        me = o2.data
        if name == "floor":                                   # straight down: u east, v north, over the crop disc
            uv = me.uv_layers.new(name="UVMap")
            span = 2.02 * R
            for li, lp in enumerate(me.loops):
                v = me.vertices[lp.vertex_index].co
                uv.data[li].uv = ((v.x - cx) / span + 0.5, (v.y - cz) / span + 0.5)
        else:
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.003, area_weight=0.0)
            bpy.ops.object.mode_set(mode="OBJECT")
        img = bpy.data.images.new(f"bake_{name}", a.tex, a.tex, float_buffer=True)
        for mat in me.materials:
            nt = mat.node_tree
            node = nt.nodes.new("ShaderNodeTexImage")
            node.image = img
            for n in nt.nodes:
                n.select = False
            node.select = True
            nt.nodes.active = node
        sc.render.bake.margin = 8
        # the floor casts no shadow while anything else bakes: the parts of the props that dip under the floor
        # surface (a root's sunk foot, the rubble) then bake lit, not black. The battle floor draws with no
        # depth (Group_2's ground shader, which must stay: with depth it hides the fighters' shadows), so
        # whatever lies under it shows through, and a black-baked bit shows as a hard black wedge.
        parts["floor"].visible_shadow = name == "floor"
        bpy.ops.object.bake(type="COMBINED")
        parts["floor"].visible_shadow = True
        img.filepath_raw = str(out / f"bake_{name}.exr")
        img.file_format = "OPEN_EXR"
        img.save()
        import numpy as np                                     # Blender's own; CPython has no EXR reader here
        px = np.empty(a.tex * a.tex * 4, np.float32)
        img.pixels.foreach_get(px)
        np.save(out / f"bake_{name}.npy", px.reshape(a.tex, a.tex, 4)[::-1, :, :3])   # row 0 = TOP (image order)
        print(f"baked {name} -> {img.filepath_raw}", flush=True)

    # 4. the corners, in field units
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
                n = t.normal
                N.append([n.x, n.y, n.z])
        data[name] = {"pos": P, "uv": U, "normal": N}
    (out / "arena.json").write_text(json.dumps(data), encoding="utf-8")
    print("wrote", out / "arena.json")


main()

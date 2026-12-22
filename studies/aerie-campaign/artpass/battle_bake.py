"""The Roost's battle scene -> the Stormroc's arena: geometry and baked textures. Runs INSIDE Blender.

    blender -b out/stormroc_battle/scene_battle.blend -P artpass/battle_bake.py -- --out DIR

(battle_arena.py runs this, then turns its output into the battle map.) The method is Hollowmere's
(studies/village-cave-campaign/blockout/battle_bake.py); what differs is this campaign's scene:

  1. keeps the geometry within --radius (field units) of the arena's centre. The cloud's shadow card stays in the
     scene as a light's mask and is not baked;
  2. sorts it into three PARTS by the material each object is named after:
       floor -- the rock's faces that face up at the bowl's floor height: the map's Group_2 (the ground shader,
                drawn under the fighters), unwrapped straight down over its own bounds;
       rock  -- the rest of the rock (the cliffs, the buttress, the shelf) decimated to --target triangles, and
                the loose stones and the mouth's dressed jambs;
       props -- everything else: nests, cloth, timbers, bones, feathers. Never decimated;
  3. the surfaces keep the art pass's own materials (artpass/kit.py: the limestone's beds and lime, the cloth).
     They read each mesh's first UV map, so every part gets a SECOND one, "bake", to bake into;
  4. BAKES each part's colour and light (Cycles, COMBINED) under the campaign's sun and sky, as the field
     picture is lit;
  5. writes DIR/bake_<part>.npy (linear, row 0 = top), DIR/arena.json (per part, every triangle corner's position
     in FIELD units (east, north, up), uv and normal) and DIR/scene.json (the centre, the floor's uv rectangle).
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np

STAGE_SCALE = 0.01                    # bl_block.SCALE: Blender units per field unit
ROCK = ("rock", "stone", "dressed")
SKIP = ("cloud",)


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--cx", type=float, default=-300.0)       # the arena's centre, field units
    ap.add_argument("--cz", type=float, default=-800.0)
    ap.add_argument("--radius", type=float, default=2000.0)   # x 4.8 = 9,600 battle units: inside the camera's far clip (16,383)
    ap.add_argument("--target", type=int, default=60000)      # the rock's triangles after decimation
    ap.add_argument("--floor_up", type=float, default=40.0)   # a floor face is within this of height 0 ...
    ap.add_argument("--floor_nz", type=float, default=0.92)   # ... and faces up at least this much
    ap.add_argument("--rings", type=int, default=3)            # how far the wall laps over the floor at its foot
    ap.add_argument("--tex", type=int, default=4096)
    ap.add_argument("--tex_props", type=int, default=2048)
    ap.add_argument("--samples", type=int, default=96)
    # (the Shrine's arena, eisenhild_arena.py; the defaults are the Roost's)
    ap.add_argument("--level", type=float, default=0.0)       # the fight floor's height in the scene: written out as 0
    ap.add_argument("--ground", default="rock")               # materials whose objects hold the floor and the cliffs
    ap.add_argument("--drop", default="11")                   # front pieces left out (the Roost's 11: its ribcage)
    ap.add_argument("--floor_mat", default="")                # only faces of this material are floor ("" = any of the ground's)
    ap.add_argument("--floor_box", type=float, nargs=4, default=None)   # x0 x1 n0 n1: no face outside it is floor
    return ap.parse_args(argv)


def gpu(sc):
    sc.render.engine = "CYCLES"
    try:
        pr = bpy.context.preferences.addons["cycles"].preferences
        for kind_ in ("HIP", "OPTIX", "CUDA"):
            try:
                pr.compute_device_type = kind_
            except TypeError:
                continue
            pr.get_devices()
            for d in pr.devices:
                d.use = d.type == kind_
            if any(d.use for d in pr.devices):
                sc.cycles.device = "GPU"
                return
    except Exception as e:                                    # noqa: BLE001
        print("GPU unavailable, baking on CPU:", e)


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
    # front piece 11 is the ribcage with its spear and helmet: it lies where the party stands in the battle
    drop = tuple("_" + p for p in a.drop.split(",") if p)
    for o in [o for o in bpy.data.objects if o.type == "MESH" and drop and o.name.endswith(drop)]:
        bpy.data.objects.remove(o, do_unlink=True)
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith(SKIP)]
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    cx, cz, R = a.cx * STAGE_SCALE, a.cz * STAGE_SCALE, a.radius * STAGE_SCALE
    by = {}
    for o in meshes:
        k = "ground" if o.name.startswith(tuple(a.ground.split(","))) else "stone" if o.name.startswith(ROCK) else "props"
        # (the props are cut 250 short of the rock: a nest whose shelf was cut away hung in the sky)
        if crop(o, cx, cz, R if k != "props" else R - 250 * STAGE_SCALE) == 0:
            bpy.data.objects.remove(o, do_unlink=True)
            continue
        by.setdefault(k, []).append(o)
    ground = join(by["ground"], "ground")
    print(f"ground: {len(ground.data.polygons)} triangles within {a.radius:.0f} of ({a.cx:.0f},{a.cz:.0f})")

    # the floor comes off the ground BEFORE the decimation: its outline is the cliffs' foot and the lip
    bm = bmesh.new()
    bm.from_mesh(ground.data)
    up, nz = a.floor_up * STAGE_SCALE, a.floor_nz
    # the floor: what faces up at the bowl's height, AND the claw scores cut into it (their sloping sides, down to
    # 120 under it). Left with the rock they are under the floor's level, are dropped, and the sky shows through
    box = [v * STAGE_SCALE for v in a.floor_box] if a.floor_box else None
    mats = {i for i, m in enumerate(ground.data.materials) if m.name.startswith(a.floor_mat)}

    def floor_face(f):
        if a.floor_mat and f.material_index not in mats:
            return False
        c = f.calc_center_median()
        if box and not (box[0] <= c.x <= box[1] and box[2] <= c.y <= box[3]):
            return False
        z = c.z - a.level * STAGE_SCALE
        # (the paving joints' sloping sides too: left with the rock they were decimated, and drew in the game as
        # white specks along every joint)
        # (down from 8 over the floor only: up to 40 it took the cliffs' sloping feet too, which then drew as dark
        # flecks along the foot of every wall)
        return (f.normal.z >= nz and abs(z) <= up) or (-120 * STAGE_SCALE <= z <= 8 * STAGE_SCALE and f.normal.z > 0.05)
    is_floor = {f.index for f in bm.faces if floor_face(f)}
    # THE FOOT. The wall is decimated and the floor is not, so the line the two were cut along (a saw edge: the
    # mesh's diagonals) stops matching, and in the game a row of little teeth ran along the foot of every cliff.
    # The wall therefore keeps a strip of the floor too, RINGS faces wide, and laps over the cut: the wall writes
    # depth and the floor does not, so the wall's copy is what shows there.
    lap, edge = set(), {f.index for f in bm.faces if f.index not in is_floor}
    for _ in range(a.rings):
        nxt = {g.index for f in bm.faces if f.index in edge for v in f.verts for g in v.link_faces
               if g.index in is_floor and g.index not in lap and g.calc_center_median().z > (a.level - 2) * STAGE_SCALE}
        lap |= nxt
        edge = nxt
    print(f"the wall laps {len(lap)} floor faces at the foot")
    halves = {}
    for name, keep in (("floor", True), ("wall", False)):
        b2 = bm.copy()
        b2.faces.ensure_lookup_table()
        gone = [f for f in b2.faces if ((f.index in is_floor) != keep) and not (name == "wall" and f.index in lap)]
        bmesh.ops.delete(b2, geom=gone, context="FACES")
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
        if name == "wall" and n > a.target:
            only(o2)
            m = o2.modifiers.new("dec", "DECIMATE")
            m.decimate_type = "COLLAPSE"
            m.ratio = a.target / n
            bpy.ops.object.modifier_apply(modifier="dec")
            crop(o2, cx, cz, R * 2)                           # (triangulates what the collapse left)
        if name == "floor":                                   # flat ground in fewer triangles; its outline is kept
            only(o2)
            m = o2.modifiers.new("dec", "DECIMATE")
            m.decimate_type = "DISSOLVE"
            m.angle_limit = math.radians(1.5)
            bpy.ops.object.modifier_apply(modifier="dec")
            crop(o2, cx, cz, R * 2)
        print(f"{name}: {n} -> {len(o2.data.polygons)} triangles")

    parts = {"floor": halves["floor"],
             "rock": join([halves["wall"]] + by.get("stone", []), "rock"),
             "props": join(by["props"], "props")}
    meta = {"centre": [a.cx, a.cz], "radius": a.radius}

    for name, o2 in parts.items():
        only(o2)
        me = o2.data
        first = me.uv_layers[0]
        uv = me.uv_layers.new(name="bake")                    # (a copy of the first; rewritten below)
        me.uv_layers.active = uv                              # the bake and the unwrap use the ACTIVE map ...
        first.active_render = True                            # ... the materials go on reading the first
        if name == "floor":                                   # straight down over the floor's own bounds
            xs = [v.co.x for v in me.vertices]
            ys = [v.co.y for v in me.vertices]
            pad = 0.01 * max(max(xs) - min(xs), max(ys) - min(ys))
            x0, y0 = min(xs) - pad, min(ys) - pad
            span = max(max(xs) - min(xs), max(ys) - min(ys)) + 2 * pad
            for li, lp in enumerate(me.loops):
                v = me.vertices[lp.vertex_index].co
                uv.data[li].uv = ((v.x - x0) / span, (v.y - y0) / span)
            meta["floor_rect"] = [x0 / STAGE_SCALE, y0 / STAGE_SCALE, span / STAGE_SCALE]
            fb = [min(xs), max(xs), min(ys), max(ys)]
            print("floor bounds (field):", [round(v / STAGE_SCALE) for v in fb])
        else:
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.002, area_weight=0.0)
            bpy.ops.object.mode_set(mode="OBJECT")
        tex = a.tex_props if name == "props" else a.tex
        img = bpy.data.images.new(f"bake_{name}", tex, tex, float_buffer=True)
        for i, mat in enumerate(list(me.materials)):          # the part's own copies: each bakes to its own image
            me.materials[i] = mat = mat.copy()
            nt = mat.node_tree
            node = nt.nodes.new("ShaderNodeTexImage")
            node.image = img
            for n in nt.nodes:
                n.select = False
            node.select = True
            nt.nodes.active = node
        sc.render.bake.margin = 8
        # the floor casts no shadow while anything else bakes: what dips under its surface bakes lit, not black
        # (the battle floor draws with no depth, so whatever lies under it shows through)
        parts["floor"].visible_shadow = name == "floor"
        bpy.ops.object.bake(type="COMBINED")
        parts["floor"].visible_shadow = True
        px = np.empty(tex * tex * 4, np.float32)
        img.pixels.foreach_get(px)
        np.save(out / f"bake_{name}.npy", px.reshape(tex, tex, 4)[::-1, :, :3])   # row 0 = TOP (image order)
        print(f"baked {name}: {len(me.polygons)} triangles, {tex} px", flush=True)

    data = {}
    for name, o2 in parts.items():
        me = o2.data
        uv = me.uv_layers["bake"].data
        me.calc_loop_triangles()
        P, U, N = [], [], []
        for t in me.loop_triangles:
            for li in t.loops:
                v = me.vertices[me.loops[li].vertex_index].co
                P.append([v.x / STAGE_SCALE, v.y / STAGE_SCALE, v.z / STAGE_SCALE - a.level])
                U.append([uv[li].uv.x, uv[li].uv.y])
                n = t.normal
                N.append([n.x, n.y, n.z])
        data[name] = {"pos": P, "uv": U, "normal": N}
    (out / "arena.json").write_text(json.dumps(data), encoding="utf-8")
    (out / "scene.json").write_text(json.dumps(meta), encoding="utf-8")
    print("wrote", out / "arena.json")


main()

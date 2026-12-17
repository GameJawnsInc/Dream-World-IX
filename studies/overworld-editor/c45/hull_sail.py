"""Blender (headless) -- the C45 demo hull: the Blue Narciss with a mast, a yard and a billowed square sail.

Not a recolour: new geometry on the Narciss's own rig, textured from its own wood and canvas, weighted to the bone
the whole hull follows (bone001), so it bobs with the stock clips. The source is `model-gltf GEO_SUB_W0_008`.

    blender --background --factory-startup --python hull_sail.py -- NARCISS.glb OUT.glb [RENDER.png]

Coordinates below are the glTF's (Y up, the model's face is -z, export scale 0.01). Texture spots are pixels of
the 64x64 sheets, top-down, read off the contact sheet (mesh0 = 321_3 canvas, mesh2 = 321_1 wood).
"""
import math
import sys

import bmesh
import bpy

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT = argv[0], argv[1]
RENDER = argv[2] if len(argv) > 2 else None

BONE = "bone001"                     # every hull part is weighted (almost) wholly to it
MAST_Z = -1.0                        # a little forward of midships (the bow is -z)
MAST_FOOT, MAST_TOP, MAST_R = 2.8, 11.0, 0.18
YARD_Y, YARD_X, YARD_R = 10.3, 2.8, 0.12
SAIL_X, SAIL_LO, SAIL_HI = 2.4, 6.4, 10.2
SAIL_Z = MAST_Z - 0.3                # the sail hangs before the mast
BILLOW = 0.8                         # the wind is astern: the cloth bellies toward the bow
WOOD = (56, 2, 61, 38)               # 321_1's tan pole stripe (u0, v0, u1, v1 in pixels; greys below y 40)
CANVAS = (14, 18, 34, 42)            # 321_3's blue cloth (the largest all-blue patch: no rope crosses it)


def G(x, y, z):
    """glTF (Y up) -> Blender (Z up)."""
    return (x, -z, y)


def obj_named(stem):
    for o in bpy.data.objects:
        if o.type == "MESH" and o.name.split(".")[0] == stem:
            return o
    raise SystemExit(f"no mesh object {stem!r} after import: {[o.name for o in bpy.data.objects]}")


def group_for(o):
    for g in o.vertex_groups:
        if g.name == BONE or g.name.startswith(BONE + "_"):
            return g.index
    raise SystemExit(f"{o.name} has no vertex group for {BONE}: {[g.name for g in o.vertex_groups]}")


def uv_offset(o):
    """The part's own integer UV tile (the exporter keeps each part in its own), as Blender reads it."""
    uvl = o.data.uv_layers.active.data
    us = [d.uv[0] for d in uvl]
    vs = [d.uv[1] for d in uvl]
    return math.floor(min(us) + 1e-6), math.floor(min(vs) + 1e-6)


def add_quads(o, quads):
    """Each quad: four glTF corners + four texture pixels (top-down), added twice (both windings) so it shows from
    either side whatever the shader culls."""
    ku, kv = uv_offset(o)
    gi = group_for(o)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    uvl = bm.loops.layers.uv.active
    deform = bm.verts.layers.deform.verify()
    n = 0
    for corners, pix in quads:
        for order in ((0, 1, 2, 3), (3, 2, 1, 0)):
            vs = []
            for i in order:
                v = bm.verts.new(G(*corners[i]))
                v[deform][gi] = 1.0
                vs.append(v)
            f = bm.faces.new(vs)
            for loop, i in zip(f.loops, order):
                px, py = pix[i]
                loop[uvl].uv = (ku + px / 64.0, kv + 1.0 - py / 64.0)
            n += 4
    bm.normal_update()
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()
    return n


def box(x0, x1, y0, y1, z0, z1, tex, along):
    """A beam's four long sides (no caps: they are never seen from the world camera). ``along`` = the axis the
    texture's v runs on ('y' for the mast, 'x' for the yard)."""
    u0, v0, u1, v1 = tex
    if along == "y":
        rings = [((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)),
                 ((x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1))]
    else:
        rings = [((x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)),
                 ((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1))]
    lo, hi = rings
    quads = []
    for i in range(4):
        j = (i + 1) % 4
        quads.append(((lo[i], lo[j], hi[j], hi[i]), ((u0, v1), (u1, v1), (u1, v0), (u0, v0))))
    return quads


def sail(n=4):
    """A billowed square sail: an n x n grid, the cloth bellied toward the bow by a sine bump, flat along its four
    edges (the yard, the foot and the leeches)."""
    u0, v0, u1, v1 = CANVAS
    def p(i, j):
        s, t = i / n, j / n                              # s across the beam, t from the foot to the head
        x = -SAIL_X + 2 * SAIL_X * s
        y = SAIL_LO + (SAIL_HI - SAIL_LO) * t
        z = SAIL_Z - BILLOW * math.sin(math.pi * s) * math.sin(math.pi * t)
        return (x, y, z), (u0 + (u1 - u0) * s, v1 - (v1 - v0) * t)
    quads = []
    for i in range(n):
        for j in range(n):
            cs = [p(i, j), p(i + 1, j), p(i + 1, j + 1), p(i, j + 1)]
            quads.append((tuple(c for c, _ in cs), tuple(t for _, t in cs)))
    return quads


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)

for o in bpy.data.objects:
    if o.type == "MESH":
        xs = [v.co for v in o.data.vertices]
        lo = [min(c[k] for c in xs) for k in range(3)]
        hi = [max(c[k] for c in xs) for k in range(3)]
        print(f"[hull] {o.name}: {len(xs)} verts, local {[round(a, 2) for a in lo]}..{[round(a, 2) for a in hi]}, "
              f"uv tile {uv_offset(o)}, groups {len(o.vertex_groups)}")
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
for b in arm.data.bones:
    if "tail" in b.name or b.name.startswith("bone001"):
        print(f"[hull] bone {b.name} head {tuple(round(a, 2) for a in b.head_local)}")

mast = box(-MAST_R, MAST_R, MAST_FOOT, MAST_TOP, MAST_Z - MAST_R, MAST_Z + MAST_R, WOOD, "y")
yard = box(-YARD_X, YARD_X, YARD_Y - YARD_R, YARD_Y + YARD_R, MAST_Z - 0.45, MAST_Z - 0.21, WOOD, "x")
added = {"mesh2": add_quads(obj_named("mesh2"), mast + yard), "mesh0": add_quads(obj_named("mesh0"), sail())}
print(f"[hull] added {added}")

kw = dict(filepath=OUT, export_format="GLB", export_yup=True, export_skins=True, export_extras=True)
try:
    bpy.ops.export_scene.gltf(export_animations=False, **kw)
except TypeError:
    bpy.ops.export_scene.gltf(**kw)
print(f"[hull] wrote {OUT}")

if RENDER:
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "FLAT"
    scene.display.shading.color_type = "TEXTURE"
    scene.render.resolution_x = scene.render.resolution_y = 640
    scene.render.film_transparent = True
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    target = (0.0, 0.0, 5.5)
    cam.location = (17.0, 17.0, 14.0)               # three-quarters from the bow, above
    d = [t - c for t, c in zip(target, cam.location)]
    cam.rotation_euler = (math.atan2(math.hypot(d[0], d[1]), -d[2]), 0.0, math.atan2(d[1], d[0]) - math.pi / 2)
    cam.data.lens = 40
    scene.render.filepath = RENDER
    bpy.ops.render.render(write_still=True)
    print(f"[hull] rendered {RENDER}")

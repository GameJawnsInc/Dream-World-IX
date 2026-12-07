"""Look at the built battle map without the game: its own FBX and textures, from battle-like cameras. In Blender.

    blender -b -P battle_preview.py -- <project dir> <out dir>

(`battle_arena.py --preview` runs this and tiles the views into out/lair_battle/preview.png.) The map is
drawn the way the engine draws it: every texture UNLIT at its own texel values, back faces culled, the light
layer (a submesh on PSX/BattleMap_Plus_Abr_1) added over the picture at half strength. Black cylinders stand
in for the fighters, at the stand-in boss's place and the party's.

What it cannot show: the ground shader's missing depth (anything under the floor draws over it in the game),
the fighters and their shadows, and the scene's real camera moves. It catches what costs a game round
otherwise: a hole in the shell, a root that stops in mid-air, a texture too dark to read, an inside-out piece.
"""
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "ff9mapkit"))
from ff9mapkit.battle import fbx  # noqa: E402

# name: (camera x, y, z,  target x, y, z,  lens mm) in battle units (y up, the enemy toward +z)
VIEWS = {
    "party": (0, 1700, -5600, 0, 1500, 1500, 26),          # over the party's shoulders: the settled shot
    "high": (2500, 3800, -4200, -400, 900, 2500, 22),      # the opening sweep's high pass
    "up": (-3000, 500, -1500, 600, 5200, 3500, 20),        # from the floor, up past the boss
    "back": (0, 2500, 3500, 0, 800, -4000, 20),            # from the boss's side, toward the party and the tunnel
}
S = 0.001                                                  # battle units -> Blender units
STAND_INS = ((0, 900, 1800, 700), (-600, -1600, 600, 120), (0, -1700, 600, 120), (600, -1600, 600, 120))


def material(proj, tex, light):
    m = bpy.data.materials.new(tex)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    img = nt.nodes.new("ShaderNodeTexImage")
    img.image = bpy.data.images.load(str(proj / f"{tex}.png"))
    img.extension = "EXTEND"
    nt.links.new(img.outputs[0], em.inputs[0])
    if light:
        em.inputs[1].default_value = 0.5                   # the shader's default tint
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        add = nt.nodes.new("ShaderNodeAddShader")
        nt.links.new(em.outputs[0], add.inputs[0])
        nt.links.new(tr.outputs[0], add.inputs[1])
        nt.links.new(add.outputs[0], out.inputs[0])
        try:
            m.surface_render_method = "BLENDED"
        except Exception:                                  # noqa: BLE001 - older Blender
            m.blend_method = "BLEND"
    else:
        nt.links.new(em.outputs[0], out.inputs[0])
    m.use_backface_culling = True
    return m


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    proj, outdir = Path(argv[0]), Path(argv[1])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    groups = fbx.parse_fbx(next(proj.glob("BBG_B*.fbx")).read_text(encoding="utf-8"))
    mats = {}
    for gi, g in enumerate(groups):
        V = [(v[0] * S, v[2] * S, v[1] * S) for v in g["verts"]]       # (x, y up, z north) -> (x, north, up)
        for si, sm in enumerate(g["submeshes"]):
            me = bpy.data.meshes.new(f"g{gi}_{si}")
            me.from_pydata(V, [], [tuple(t[::-1]) for t in sm["tris"]])   # the axis swap is a reflection
            uv = me.uv_layers.new()
            for poly in me.polygons:
                for li in poly.loop_indices:
                    uv.data[li].uv = g["uvs"][me.loops[li].vertex_index]
            key = (sm["texture"], "Abr_1" in (sm.get("shader") or ""))
            if key not in mats:
                mats[key] = material(proj, *key)
            me.materials.append(mats[key])
            sc.collection.objects.link(bpy.data.objects.new(me.name, me))
    black = bpy.data.materials.new("stand-in")
    black.use_nodes = True
    black.node_tree.nodes.clear()
    o = black.node_tree.nodes.new("ShaderNodeOutputMaterial")
    e = black.node_tree.nodes.new("ShaderNodeEmission")
    e.inputs[0].default_value = (0.0, 0.0, 0.0, 1.0)
    black.node_tree.links.new(e.outputs[0], o.inputs[0])
    for (x, z, h, r) in STAND_INS:
        bpy.ops.mesh.primitive_cylinder_add(radius=r * S, depth=h * S, location=(x * S, z * S, h * S / 2))
        bpy.context.object.data.materials.append(black)
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.0
    sc.world = world
    engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    sc.view_settings.view_transform = "Standard"
    cd = bpy.data.cameras.new("cam")
    cd.clip_end = 200
    co = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(co)
    sc.camera = co
    outdir.mkdir(parents=True, exist_ok=True)
    for name, v in VIEWS.items():
        cd.lens = v[6]
        co.location = (v[0] * S, v[2] * S, v[1] * S)
        d = Vector((v[3] * S, v[5] * S, v[4] * S)) - co.location
        co.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(outdir / f"preview_{name}.png")
        bpy.ops.render.render(write_still=True)
        print("wrote", sc.render.filepath)


main()

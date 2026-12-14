"""Look round a saved battle scene from where a battle camera stands. Runs INSIDE Blender.

    blender -b out/stormroc_battle/scene_battle.blend -P artpass/battle_look.py -- --out DIR [--cx 0 --cz -900]

Eight views from 150 over the floor at the arena's centre (N, NE, E, ... NW), a view from behind the party toward
the enemy and one back, each a quick Cycles frame -> DIR/look_<name>.png; and every mesh's bounds, in field units.
For finding what a scene built for ONE camera leaves open before a bake is spent on it."""
import argparse
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

S_ = 0.01
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--cx", type=float, default=0.0)
ap.add_argument("--cz", type=float, default=-900.0)
a = ap.parse_args(argv)
out = Path(a.out)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.samples = 24
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 640, 360, 100
sc.view_settings.view_transform = "Standard"
for o in bpy.data.objects:
    if o.type == "MESH":
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        lo = [min(v[i] for v in bb) / S_ for i in range(3)]
        hi = [max(v[i] for v in bb) / S_ for i in range(3)]
        print(f"BOUNDS {o.name}: x[{lo[0]:.0f},{hi[0]:.0f}] n[{lo[1]:.0f},{hi[1]:.0f}] up[{lo[2]:.0f},{hi[2]:.0f}]")
cd = bpy.data.cameras.new("look")
cd.lens_unit, cd.angle, cd.clip_start, cd.clip_end = "FOV", math.radians(60), 0.05, 5000.0
cam = bpy.data.objects.new("look", cd)
sc.collection.objects.link(cam)
sc.camera = cam


def shot(name, eye, at):
    cam.location = Vector(eye) * S_
    d = Vector(at) * S_ - cam.location
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = str(out / f"look_{name}.png")
    bpy.ops.render.render(write_still=True)
    print("wrote", sc.render.filepath)


for i, nm in enumerate(("n", "ne", "e", "se", "s", "sw", "w", "nw")):
    th = math.radians(90 - 45 * i)
    shot(nm, (a.cx, a.cz, 150.0), (a.cx + 1000 * math.cos(th), a.cz + 1000 * math.sin(th), 250.0))
shot("party", (a.cx + 250, a.cz - 650, 260.0), (a.cx, a.cz + 300, 120.0))
shot("enemy", (a.cx - 250, a.cz + 650, 260.0), (a.cx, a.cz - 300, 120.0))

#!/usr/bin/env python3
"""Wire the room's painted layers into its field: the walkmesh, the layer depths and the field.toml.

    py studies/field-painting/vivi-house/wire_room.py

The inside counterpart of wire_field.py. Writes VIVI_ROOM/walkmesh.obj (the open floor and the doorstep,
from plan_room.py, so it is the floor the picture was rendered from), the whole of the field.toml, and
out/interior/walk_overlay.png: the walkmesh through the ENGINE's camera over the finished picture.
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "ff9mapkit"))
sys.path.insert(0, str(HERE))
import plan_room as R
import rooms
from ff9mapkit.scene import cam as C

from ff9mapkit import build

ROOM = rooms.Room("room")
OUTSIDE = rooms.Room("house").id
# where each front piece meets the floor (room coordinates): its layer depth is the depth of that spot.
# "front" is the sawn-off wall and what leans on it: nearer the camera than anywhere a walker can stand.
PIECE_FOOT = {"front": (0.0, -R.STEP_OUT - 220.0), "hanging": (0.0, -50.0)}
CAMERA = {"pitch": 27.0, "distance": 4500, "fov": 34.0}


def toml(walk, layers):
    sx, sz = R.world(R.ARRIVE)
    vx, vz = R.world(R.VIVI)
    zone = ", ".join(f"[{round(x)}, {round(z)}]" for x, z in (R.world(p) for p in R.EXIT))
    return f"""# VIVI_ROOM — a custom FF9 field. Compile with:  ff9mapkit build vivi_room.field.toml
#
# The room inside Vivi's house. Art: rendered and painted over by studies/field-painting/vivi-house
# (bl_room.py, finish.py --room room). Written whole by wire_room.py; edit that and plan_room.py, not this.

[field]
id = {ROOM.id}
name = "VIVI_ROOM"          # -> FBG_N11_VIVI_ROOM (background) + EVT_VIVI_ROOM.eb (script)
area = 11            # must be >= 10
title = "Vivi's House"

[camera]
entry_settle = "auto"   # computed hold: the camera settles behind the entry fade
pitch = {CAMERA['pitch']}
distance = {CAMERA['distance']}
fov = {CAMERA['fov']}

[walkmesh]
obj = "walkmesh.obj"     # the open floor and the doorstep (wire_room.py, from plan_room.py)

{chr(10).join(layers)}
[player]
spawn = [{round(sx)}, {round(sz)}]      # just inside the door
face = 128               # looking into the room

[[npc]]
name = "Vivi"
preset = "vivi"
pos = [{round(vx)}, {round(vz)}]
face = 0                 # toward the door, and whoever just came in by it
dialogue = "Welcome! Um... it's not very big. I don't get many visitors, so... look around as much as you like."

[[gateway]]              # out by the door, back to the doorstep outside (its arrival 1)
to = {OUTSIDE}
entrance = 1
zone = [{zone}]
"""


def main():
    v, tris = R.walkmesh()
    lines = ["# Vivi's room: the open floor and the doorstep. FF9 world coords (x, y, z), flat at y = 0.",
             "# Written by wire_room.py from plan_room.py; edit the plan, not this file.", "o floor_0"]
    for p in v:
        x, z = R.world(p)
        lines.append(f"v {x:.1f} 0 {z:.1f}")
    for t in tris:
        lines.append("f " + " ".join(str(i + 1) for i in t))
    ROOM.dir.mkdir(exist_ok=True)
    (ROOM.dir / "walkmesh.obj").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    pj = ROOM.out / "pieces.json"
    pieces = json.loads(pj.read_text(encoding="utf-8")) if pj.is_file() else {}
    have_art = (ROOM.art / "plate.png").is_file()
    ROOM.toml.write_text(toml(v, []), encoding="utf-8", newline="\n")        # so the camera can be read back
    cam0 = build.resolve_cameras(build.FieldProject.load(str(ROOM.toml)))[0]
    layers = []
    if have_art:
        layers += ['[[layers]]               # the whole picture: everything a character walks in front of',
                   'image = "art/plate.png"', "z = 4000", ""]
        for name, foot in PIECE_FOOT.items():
            if name not in pieces:
                continue
            wx, wz = R.world(foot)
            pc = pieces[name]
            layers += ["[[layers]]               # front piece: drawn over a character standing behind it",
                       f'image = "art/front_{name}.png"', f"position = {pc['position']}", f"size = {pc['size']}",
                       f"z = {int(round(C.depth((wx, 0.0, wz), cam0)))}", ""]
        if (ROOM.art / "light.png").is_file():
            layers += ['[[layers]]               # the candle, the lantern and the stove: added on top, characters included',
                       'image = "art/light.png"', "z = 100", 'shader = "PSX/FieldMap_Abr_1"', ""]
    ROOM.toml.write_text(toml(v, layers), encoding="utf-8", newline="\n")
    depths = [C.depth((R.world(p)[0], 0.0, R.world(p)[1]), cam0) for p in v]
    print(f"walkmesh: {len(v)} vertices, {len(tris)} triangles, floor depth {min(depths):.0f} (doorstep) to {max(depths):.0f} (back)")
    print(f"arrive {R.world(R.ARRIVE)}  Vivi {R.world(R.VIVI)}  layers {sum(1 for x in layers if x.startswith('image'))}")

    flat = ROOM.out / "flat_final.png"
    if flat.is_file():
        pf = C.canvas_projector(cam0)
        im = Image.open(flat).convert("RGB")
        k = im.width / cam0.range[0]
        dr = ImageDraw.Draw(im, "RGBA")

        def px(p, h=0.0):
            x, z = R.world(p)
            cx, cy = pf(x, h, z)
            return (cx * k, cy * k)
        for t in tris:
            dr.polygon([px(v[i]) for i in t], outline=(255, 140, 40, 150), fill=(255, 140, 40, 26))
        dr.polygon([px(p) for p in R.EXIT], outline=(255, 60, 60, 255), fill=(255, 60, 60, 60))
        for p, col in ((R.ARRIVE, (80, 220, 255)), (R.VIVI, (255, 240, 90))):
            f0, f1 = px(p), px(p, 560.0)
            dr.line([f0, f1], fill=col + (255,), width=5)
            dr.ellipse([f0[0] - 9, f0[1] - 5, f0[0] + 9, f0[1] + 5], outline=col + (255,), width=3)
        im.save(ROOM.out / "walk_overlay.png")
        print("overlay:", ROOM.out / "walk_overlay.png")


if __name__ == "__main__":
    main()

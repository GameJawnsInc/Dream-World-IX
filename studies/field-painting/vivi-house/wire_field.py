#!/usr/bin/env python3
"""Wire the painted layers into the field: the walkmesh, the layer depths and the field.toml.

    py studies/field-painting/vivi-house/wire_field.py

Writes VIVI_HOUSE/walkmesh.obj (the path, the deck and the doorstep, flat at y = 0, taken from plan.py, so
it is the floor the picture was rendered from), rewrites the field.toml's [walkmesh], [[layers]], [player]
and [[npc]] blocks, and draws out/walk_overlay.png: the walkmesh projected through the ENGINE's camera over
the finished picture. If the outline does not sit on the painted path there, it will not in the game.
"""
import json
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "ff9mapkit"))
sys.path.insert(0, str(HERE))
import plan as P
import rooms
from ff9mapkit.scene import cam as C

from ff9mapkit import build

INSIDE = rooms.Room("room").id
PROJ = HERE / "VIVI_HOUSE"
TOML = PROJ / "vivi_house.field.toml"
# where each front piece stands on the ground (east, north): its layer depth is the depth of that spot
PIECE_FOOT = {"fence": (-700, -2150), "lantern": (440, -1390), "sign": (470, -2480), "stump": (900, -1900),
              "mailbox": (-250, -1420), "birch_front": (-1150, -2620)}


def main():
    strip, centre = P.walk_strip()
    lines = ["# Vivi's house: the path, the deck and the doorstep. FF9 world coords (x, y, z), flat at y = 0.",
             "# Written by wire_field.py from plan.py; edit the plan, not this file.", "o floor_0"]
    for (l, r) in strip:
        lines.append(f"v {l[0]:.1f} 0 {l[1]:.1f}")
        lines.append(f"v {r[0]:.1f} 0 {r[1]:.1f}")
    for i in range(len(strip) - 1):
        a, b, c, d = 2 * i + 1, 2 * i + 2, 2 * i + 4, 2 * i + 3
        lines.append(f"f {a} {b} {c}")
        lines.append(f"f {a} {c} {d}")
    (PROJ / "walkmesh.obj").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    project = build.FieldProject.load(str(TOML))
    cam0 = build.resolve_cameras(project)[0]
    pieces = json.loads((HERE / "out" / "pieces.json").read_text(encoding="utf-8")) if (HERE / "out" / "pieces.json").is_file() else {}
    floor_depths = [C.depth((p[0], 0.0, p[1]), cam0) for pair in strip for p in pair]
    layers = ['[[layers]]               # the whole picture: everything a character walks in front of',
              'image = "art/plate.png"', "z = 4000", ""]
    for name, foot in PIECE_FOOT.items():
        if name not in pieces:
            continue
        z = int(round(C.depth((foot[0], 0.0, foot[1]), cam0)))
        pc = pieces[name]
        layers += ["[[layers]]               # front piece: drawn over a character standing behind it",
                   f'image = "art/front_{name}.png"', f"position = {pc['position']}", f"size = {pc['size']}",
                   f"z = {z}", ""]
    if (PROJ / "art" / "light.png").is_file():
        layers += ['[[layers]]               # the lantern and the lit windows: added on top, characters included',
                   'image = "art/light.png"', "z = 100", 'shader = "PSX/FieldMap_Abr_1"', ""]

    spawn = centre[np.argmin(np.abs(centre[:, 1] + 2250))]
    right = np.array([-P.DOOR_DIR[1], P.DOOR_DIR[0]])
    vivi = P.DOOR0 + P.DOOR_DIR * 150 + right * 115
    # where you stand on coming back out of the door: the middle of the path, the nearest spot to the door
    # that leaves Vivi room (two actors closer than about 300 units look crowded, and under 192 they jam)
    out = centre[np.nonzero(np.linalg.norm(centre - vivi, axis=1) >= 320.0)[0][-1]]
    s = TOML.read_text(encoding="utf-8")
    head = s[:s.index("[walkmesh]")]
    head = re.sub(r"# Human-supplied.*?\n\n", "# Art: rendered and painted over by studies/field-painting/vivi-house (bl_scene.py, finish.py).\n\n",
                  head, flags=re.DOTALL)
    head = head.replace('title = "VIVI_HOUSE"', 'title = "Vivi\'s House"')
    body = f"""[walkmesh]
obj = "walkmesh.obj"     # the path, the deck and the doorstep (wire_field.py, from plan.py)

{chr(10).join(layers)}
[player]
spawn = [{int(round(spawn[0]))}, {int(round(spawn[1]))}]
face = 128               # looking up the path, at the house

[[npc]]
name = "Vivi"
preset = "vivi"
pos = [{int(round(vivi[0]))}, {int(round(vivi[1]))}]
face = 0                 # toward the camera, as someone waiting on his own doorstep

[[choice]]               # talk to him and he asks you in: the room inside is field {INSIDE}
npc = "Vivi"
prompt = "Oh! You came all the way up the path. Um... this is my house. I made the roof myself. Do you... want to come in?"
[[choice.options]]
text = "Sure, I'd love to."
reply = "O-okay! Mind the brim, it's a little low."
warp = {INSIDE}
[[choice.options]]
text = "Maybe later."        # last, so Cancel picks it
reply = "Oh... okay. I'll be right here."

[[player.arrival]]       # coming back out of the house (the room's door writes entrance 1)
entrance = 1
pos = [{int(round(out[0]))}, {int(round(out[1]))}]
face = 0
"""
    TOML.write_text(head + body, encoding="utf-8", newline="\n")
    print(f"walkmesh: {len(strip)} sections, floor depth {min(floor_depths):.0f} (front) to {max(floor_depths):.0f} (door)")
    print(f"spawn {spawn.round()}  Vivi {vivi.round()}  back out at {out.round()} ({np.linalg.norm(out - vivi):.0f} from Vivi)  layers {sum(1 for x in layers if x.startswith('image'))}")

    flat = HERE / "out" / "flat_final.png"
    if flat.is_file():
        pf = C.canvas_projector(cam0)
        im = Image.open(flat).convert("RGB")
        k = im.width / cam0.range[0]
        dr = ImageDraw.Draw(im, "RGBA")
        outline = [pf(p[0], 0.0, p[1]) for p in [pr[0] for pr in strip] + [pr[1] for pr in strip][::-1]]
        dr.polygon([(x * k, y * k) for x, y in outline], outline=(255, 140, 40, 255), fill=(255, 140, 40, 40))
        for (x, n), col in ((spawn, (80, 220, 255)), (vivi, (255, 240, 90)), (out, (120, 255, 160))):
            f0, f1 = pf(x, 0.0, n), pf(x, 560.0, n)
            dr.line([(f0[0] * k, f0[1] * k), (f1[0] * k, f1[1] * k)], fill=col + (255,), width=5)
            dr.ellipse([f0[0] * k - 9, f0[1] * k - 5, f0[0] * k + 9, f0[1] * k + 5], outline=col + (255,), width=3)
        for name, foot in PIECE_FOOT.items():
            f0 = pf(foot[0], 0.0, foot[1])
            dr.text((f0[0] * k + 8, f0[1] * k - 6), f"{name} z={C.depth((foot[0], 0.0, foot[1]), cam0):.0f}", fill=(255, 255, 255, 255))
        im.save(HERE / "out" / "walk_overlay.png")
        print("overlay:", HERE / "out" / "walk_overlay.png")


if __name__ == "__main__":
    main()

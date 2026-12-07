#!/usr/bin/env python3
"""Write the field's exact camera as Blender camera numbers, with check points.

    py studies/field-painting/vivi-house/cam_export.py [--room house|room]

Reads the room's field.toml through the kit (rooms.py says which), and writes its out/cam.json: the camera position and
axes in Blender's frame, the lens, and a set of world points with the canvas pixel the ENGINE's projection
puts each one on (``cam.canvas_projector``). The Blender script re-projects those points through its own
camera and refuses to render if they disagree, so the picture and the walkmesh cannot drift apart.

Frames: FF9 world is x east, y up, z north (into the picture). Blender is z up, so
``blender = (ff9.x, ff9.z, ff9.y) * SCALE``. SCALE is 0.01: one Blender unit is 100 world units.
"""
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "ff9mapkit"))

from ff9mapkit.scene import cam as C

from ff9mapkit import build

sys.path.insert(0, str(HERE))
import rooms

SCALE = 0.01
ROOM = rooms.from_argv(sys.argv)
TOML = ROOM.toml


def to_bl(v):
    return [v[0] * SCALE, v[2] * SCALE, v[1] * SCALE]


def main():
    project = build.FieldProject.load(str(TOML))
    cam0 = build.resolve_cameras(project)[0]
    d = C.decompose(cam0)
    F = C.F
    Ro = C.mm(F, C.mm(d["R_ortho"], F))            # rows: camera right, vertical, forward in FF9 world
    pos = d["C"]
    pf = C.canvas_projector(cam0, depth=True)
    rnd = random.Random(7)
    pts = []
    for _ in range(40):
        x, y, z = rnd.uniform(-1800, 1800), rnd.uniform(0, 2400), rnd.uniform(-3000, 2500)
        cx, cy, dz = pf(x, y, z)
        pts.append({"world": [x, y, z], "blender": to_bl((x, y, z)), "canvas": [cx, cy],
                    "depth": C.depth((x, y, z), cam0)})
    out = {
        "scale": SCALE,
        "range": list(cam0.range),
        "proj": cam0.proj,
        "k": C.K_VSCALE,
        "depth_offset": cam0.depthOffset,
        "pitch": C.pitch_deg(cam0),
        "ff9": {"pos": list(pos), "right": list(Ro[0]), "vertical": list(Ro[1]), "forward": list(Ro[2]),
                "r": cam0.r, "t": list(cam0.t), "centerOffset": list(cam0.centerOffset)},
        "blender": {"location": to_bl(pos), "right": [Ro[0][0], Ro[0][2], Ro[0][1]],
                    "vertical": [Ro[1][0], Ro[1][2], Ro[1][1]], "forward": [Ro[2][0], Ro[2][2], Ro[2][1]]},
        "horizon_canvas_y": C.horizon_canvas_y(cam0),
        "check": pts,
    }
    ROOM.out.mkdir(parents=True, exist_ok=True)
    (ROOM.out / "cam.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("camera at", [round(v) for v in pos], "pitch", round(out["pitch"], 2), "proj", cam0.proj,
          "horizon row", round(out["horizon_canvas_y"], 1))
    print("right", [round(v, 4) for v in Ro[0]], "vertical", [round(v, 4) for v in Ro[1]],
          "forward", [round(v, 4) for v in Ro[2]])
    for (x, y, z) in ((0, 0, 0), (0, 560, 0), (0, 0, -2600), (0, 560, -2600), (0, 0, 900), (0, 2400, 900),
                      (-1300, 0, -2600), (1300, 0, 900), (0, 0, 2500)):
        cx, cy, dz = pf(x, y, z)
        print(f"  world ({x:6d},{y:5d},{z:6d}) -> canvas ({cx:6.1f}, {cy:6.1f})  depth {C.depth((x, y, z), cam0):7.1f}")


if __name__ == "__main__":
    main()

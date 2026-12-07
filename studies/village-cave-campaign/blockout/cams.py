#!/usr/bin/env python3
"""Write a room's exact field camera as Blender camera numbers, with check points.

    py studies/village-cave-campaign/blockout/cams.py --room gate      (or --all)

The camera comes from the room's [camera] preset (rooms.py) through the KIT's own resolver, so it is the
camera the build will ship. out/<key>/cam.json holds its position and axes in Blender's frame, the lens
numbers, and 60 world points with the canvas pixel the ENGINE's projection puts each on. bl_block.Stage
re-projects them through Blender's camera and refuses to render if they disagree by 0.75 game px.

Frames: FF9 world is x east, y up, z north. Blender is z up: ``blender = (x, z, y) * 0.01``.
(The method is studies/field-painting/vivi-house/cam_export.py, generalised to any room and a wide canvas.)
"""
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2] / "ff9mapkit"))
import rooms as RM  # noqa: E402
from ff9mapkit.scene import cam as C  # noqa: E402

SCALE = 0.01


def to_bl(v):
    return [v[0] * SCALE, v[2] * SCALE, v[1] * SCALE]


def export(room):
    cam0 = room.kit_camera()
    d = C.decompose(cam0)
    F = C.F
    Ro = C.mm(F, C.mm(d["R_ortho"], F))            # rows: camera right, vertical, forward in FF9 world
    pos = d["C"]
    pf = C.canvas_projector(cam0, depth=True)
    rw, rh = cam0.range
    rnd = random.Random(room.id)
    pts = []
    while len(pts) < 60:
        x, y, z = rnd.uniform(-1800, 1800) * rw / 384, rnd.uniform(0, 2400), rnd.uniform(-3000, 2500)
        cx, cy, _dz = pf(x, y, z)
        if -40 <= cx <= rw + 40 and -40 <= cy <= rh + 40:
            pts.append({"world": [x, y, z], "blender": to_bl((x, y, z)), "canvas": [cx, cy], "depth": C.depth((x, y, z), cam0)})
    out = {
        "room": room.key, "id": room.id, "scale": SCALE, "range": list(cam0.range), "proj": cam0.proj,
        "window_width": int(room.camera.get("window_width", rw)), "k": C.K_VSCALE,
        "depth_offset": cam0.depthOffset, "pitch": C.pitch_deg(cam0),
        "ff9": {"pos": list(pos), "right": list(Ro[0]), "vertical": list(Ro[1]), "forward": list(Ro[2])},
        "blender": {"location": to_bl(pos), "right": [Ro[0][0], Ro[0][2], Ro[0][1]],
                    "vertical": [Ro[1][0], Ro[1][2], Ro[1][1]], "forward": [Ro[2][0], Ro[2][2], Ro[2][1]]},
        "horizon_canvas_y": C.horizon_canvas_y(cam0),
        "check": pts,
    }
    room.out.mkdir(parents=True, exist_ok=True)
    (room.out / "cam.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"{room.key}: camera at {[round(v) for v in pos]} pitch {out['pitch']:.1f} proj {cam0.proj} range {rw}x{rh} "
          f"horizon row {out['horizon_canvas_y']:.0f}")
    return out


def main():
    keys = RM.ORDER if "--all" in sys.argv else [RM.from_argv(sys.argv).key]
    for k in keys:
        export(RM.Room(k))


if __name__ == "__main__":
    main()

"""Paint the [[mechanism]] bench's state overlays through the BUILD's own camera (scene.cam.to_canvas, the projection the
placeholder floor uses), so each colour sits exactly on its walkmesh band in-game:

    art/gap.png          CYAN     over the west lane's gap band (z -900..-700, x -1220..-407) -- visible while OFF
    art/bridge_strip.png MAGENTA  a NARROWER strip inside it (x -1100..-527, z -870..-730), drawn IN FRONT
                                  -- visible while ON. Both showing reads as cyan AND magenta (a cyan rim round the
                                  strip), so a replay that forgets either hide is visible in both directions.
    art/witness.png      YELLOW   over the middle lane's same band (x -407..407)                -- always visible

Pure colours, far from the slate backdrop and the tan checkerboard, so a shot can count them. back.png / floor.png are
the walkmesh-attrs bench's generated placeholders (same camera, same mesh). Run from <checkout>/ff9mapkit:

    py ../studies/mechanism/bench/make_art.py
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE.parents[2] / "ff9mapkit"
sys.path.insert(0, str(KIT))
import ff9mapkit as _pkg  # noqa: E402
assert Path(_pkg.__file__).resolve().parent == (KIT / "ff9mapkit").resolve(), _pkg.__file__

from ff9mapkit import build as BLD  # noqa: E402
from ff9mapkit.scene import cam as _cam  # noqa: E402
from ff9mapkit.scene import placeholder as _ph  # noqa: E402

SCALE = 4
QUADS = {   # name: ((x0, x1), (z0, z1), rgba)
    "gap": ((-1220, -407), (-900, -700), (0, 255, 255, 255)),
    "bridge_strip": ((-1100, -527), (-870, -730), (255, 0, 255, 255)),
    "witness": ((-407, 407), (-900, -700), (255, 255, 0, 255)),
}


def main() -> None:
    project = BLD.FieldProject.load(HERE / "mech0.field.toml")
    camera = BLD.resolve_camera(project)
    W, H = int(camera.range[0] * SCALE), int(camera.range[1] * SCALE)

    def px(x, z):
        return tuple(c * SCALE for c in _cam.to_canvas((x, 0.0, z), camera))

    for name, ((x0, x1), (z0, z1), rgba) in QUADS.items():
        buf = bytearray(W * H * 4)
        _ph._fill_quad(buf, W, H, [px(x0, z0), px(x1, z0), px(x1, z1), px(x0, z1)], rgba)
        (HERE / "art" / f"{name}.png").write_bytes(_ph._png_rgba(W, H, buf))
        print(f"art/{name}.png {W}x{H}: {[tuple(int(v) for v in px(x, z)) for x, z in ((x0, z0), (x1, z1))]}")


if __name__ == "__main__":
    main()

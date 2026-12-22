"""A blockout scene drawn without Blender: seconds instead of a start of Blender and a render.

The scene's script runs for real with ``bpy`` replaced by a mock, so a mistake in it shows here; what it built is then
drawn from the room's camera, flat-lit, no shadows. (``artpass/art.py dry`` does the same for an art scene, whose library is
a different one.) It answers where things are on the canvas and whether the picture has holes. It says nothing about light.
"""
from __future__ import annotations

import runpy
import sys
from pathlib import Path
from unittest.mock import MagicMock

from . import registry as R


def draw(zone, key, png=None):
    import numpy as np
    from PIL import Image
    if key not in zone.rooms:
        raise R.ZoneError(f"no room is called {key}: one of {', '.join(zone.order)}")
    scene = zone.file(key, "scene")
    cam, plan = (zone.dir / "out" / key / f for f in ("cam.json", "plan.npz"))
    for f, how in ((scene, f"py tools/zone.py rooms studies/{zone.slug}"), (cam, "blockout/hm.py cams --room"), (plan, "blockout/hm.py wire --room")):
        if not f.is_file():
            raise R.ZoneError(f"{f} is not there yet ({how} {key} makes it)")
    for name in ("bpy", "mathutils", "bmesh"):
        sys.modules[name] = MagicMock()
    studies = R.REPO / "studies"
    sys.path[:0] = [str(zone.dir / "blockout")]
    sys.path += [str(studies / "aerie-campaign" / "artpass"), str(studies / "village-cave-campaign" / "blockout")]
    if (zone.dir / "blockout" / "hm.py").is_file():
        import hm
        hm.use_our_rooms()
    import bl_block as BB
    import dryrun
    got = []

    def record(stage):
        for (mat, piece, camera, _shadow), m in stage.mbs.items():
            if m.n:
                got.append(dict(name=f"{mat}_{piece}", piece=piece, camera=camera, V=np.concatenate(m.V), C=np.concatenate(m.C).astype(float),
                                T=np.concatenate(m.T) if m.T else np.zeros((0, 3), int), Q=np.concatenate(m.Q) if m.Q else np.zeros((0, 4), int)))
    BB.Stage.render = record
    argv, sys.argv = sys.argv, [str(scene)]
    try:
        runpy.run_path(str(scene), run_name="__main__")
    finally:
        sys.argv = argv
    import json
    img, depth, pieces = dryrun.draw(got, json.loads(cam.read_text(encoding="utf-8")), 2, False)
    px = (np.clip(img, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)
    empty = np.isinf(depth)
    px[empty] = (255, 0, 255)
    out = Path(png) if png else zone.dir / "out" / key / "dry_blockout.png"
    Image.fromarray(px, "RGB").save(out)
    print(f"{key}: {sum(len(g['T']) + len(g['Q']) for g in got)} faces; {int(empty.sum())} of {empty.size} pixels show nothing (magenta); "
          f"front pieces drawn: {sorted(set(int(v) for v in np.unique(pieces)) - {0}) or 'none'}")
    print(f"wrote {out}")
    return 0

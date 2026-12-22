"""A blockout scene drawn without Blender: seconds instead of a start of Blender and a render.

The scene's script runs for real with ``bpy`` replaced by a mock, so a mistake in it shows here; what it built is then
drawn from the room's camera, flat-lit, no shadows. (``artpass/art.py dry`` does the same for an art scene, whose library is
a different one.) It answers where things are on the canvas and whether the picture has holes. It says nothing about light.
"""
from __future__ import annotations

import json
import math
import runpy
import sys
from pathlib import Path
from unittest.mock import MagicMock

from . import checks as C
from . import registry as R
from . import views as V


def draw(zone, key, png=None, npz=False):
    """The picture, and with ``npz`` a render's file as well (out/<key>/render_dry.npz, twice as fine and slower): ``art.py occlusion`` and
    ``people.py`` read it with ``--tag dry``."""
    import numpy as np
    from PIL import Image
    if key not in zone.rooms:
        raise R.ZoneError(f"no room is called {key}: one of {', '.join(zone.order)}")
    if zone.rooms[key]["camera"] not in zone.cameras:
        raise R.ZoneError(f"{key}: no camera is called {zone.rooms[key]['camera']}")
    scene = zone.file(key, "scene")
    cam, plan = (zone.dir / "out" / key / f for f in ("cam.json", "plan.npz"))
    for f, how in ((scene, f"py tools/zone.py rooms studies/{zone.slug}"), (cam, "blockout/hm.py cams --room"), (plan, "blockout/hm.py wire --room")):
        if not f.is_file():
            raise R.ZoneError(f"{f} is not there yet ({how} {key} makes it)")
    shot, eye = json.loads(cam.read_text(encoding="utf-8")), V.Eye(zone.cameras[zone.rooms[key]["camera"]])
    there = [(eye.at((x, n, up)), p["canvas"]) for p in shot["check"] for x, up, n in [p["world"]]]            # the points cams.py wrote beside it
    if list(shot["range"]) != list(eye.range) or any(q is None or math.dist(q, was) > 0.5 for q, was in there):
        raise R.ZoneError(f"{cam} was written for another camera than the plan's {zone.rooms[key]['camera']}: run blockout/hm.py wire and cams --room {key}")
    was, P = np.load(plan, allow_pickle=True), C.load_plan(zone, key)
    v = P.walkmesh()[0]
    if len(was["verts"]) != len(v) or abs(was["verts"] - v).max() > 1.0 or abs(was["vh"] - P.floor_height(v[:, 0], v[:, 1])).max() > 1.0:
        raise R.ZoneError(f"{plan} is older than plans/{key}.py: run blockout/hm.py wire --room {key}")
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
    img, depth, pieces = dryrun.draw(got, shot, 4 if npz else 2, npz)
    px = (np.clip(img, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)
    empty = np.isinf(depth)
    px[empty] = (255, 0, 255)
    out = Path(png) if png else zone.dir / "out" / key / "dry_blockout.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(px, "RGB").resize([2 * v for v in shot["range"]], Image.NEAREST).save(out)
    print(f"{key}: {sum(len(g['T']) + len(g['Q']) for g in got)} faces; {int(empty.sum())} of {empty.size} pixels show nothing (magenta); "
          f"front pieces drawn: {sorted(set(int(v) for v in np.unique(pieces)) - {0}) or 'none'}")
    print(f"wrote {out}")
    if npz:
        out = zone.dir / "out" / key / "render_dry.npz"
        np.savez_compressed(out, rgb=np.clip(img, 0, 4).astype(np.float32), index=pieces.astype(np.float32),
                            depth=np.where(empty, 1e10, depth * shot["scale"]).astype(np.float32))
        print(f"wrote {out}: artpass/art.py occlusion --room {key} --tag dry --inset 80, artpass/people.py --room {key} --tag dry")
    return 0

#!/usr/bin/env python3
"""Commander Eisenhild's battle arena: the Offering Shrine's own art scene, turned into a battle map.

    py studies/aerie-campaign/artpass/eisenhild_arena.py             # everything
    py studies/aerie-campaign/artpass/eisenhild_arena.py --rebake    # build the scene and bake again first
    py studies/aerie-campaign/artpass/eisenhild_arena.py --preview   # and look at it: out/eisenhild_battle/preview.png

She is fought in HG_SHRINE (31706) at the cut bridge (story.toml, S21): battle 31721 HG_EISENHILD on map BBG_B321.
The method and most of the code are the Stormroc's (stormroc_arena.py, imported). What is this arena's own:

  TWO SCALES, as the stock game has them (README, "Commander Eisenhild's arena"). People are the size they are in
  the field; the ground is GROUND_SCALE (2.7) times the room, which makes a stock-sized floor; the shrine, the
  posts, the bell and the flags are PROP_SCALE (1.5) times theirs (artpass/shrine.py --battle 1).
  THE FIGHT FACES THE CLIFF (FACING), because the battle's camera looks 50 degrees to the right of that: it sees the
  shrine under its cliff, the gorge with the Watch Steps' side beyond it, and the posts of the cut bridge.
  A FLOOR WITH DEPTH. The map's ground layer (Group_2) writes none, so whatever lies under its level draws over it;
  the Stormroc's arena leaves all of that out. Here the gorge's walls are the picture: the floor is in the map
  twice, once more as scenery (Group_0) UNDER units below, and that copy hides what is behind it.

The scene is a STAND-IN for the fight: a fork of the stock Beatrix's third battle (AC_E077), as BALANCE.md section 5 has it,
with none of its numbers changed yet. Deploy with
`py tools/deploy_battle.py studies/aerie-campaign/out/eisenhild_battle/project/battle.toml`.
"""
import argparse
import json
import math
import shutil
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stormroc_arena as A  # noqa: E402

V, HERE, STUDY = A.V, A.HERE, A.STUDY
A.OUT = OUT = STUDY / "out" / "eisenhild_battle"
A.PROJECT = PROJECT = OUT / "project"
A.TOML = TOML = STUDY / "HG_EISENHILD" / "battle.toml"
A.DONOR_BBG, A.DONOR_SCENE = "BBG_B066", "AC_E077"
BBG, _ID, _NAME = A.BBG, A.SCENE_ID, A.SCENE_NAME = "BBG_B321", 31721, "HG_EISENHILD"

SCALE = 2.7                              # shrine.py's GROUND_SCALE
CENTRE = (-480.0, -560.0)                # the bake's middle on the saddle, field units
# WHERE THE FIGHT STANDS AND LOOKS is set by the battle's own camera, solved from the game's frames (8 points, 2.6 pixels
# rms): it stands at (-3840, 990, -4440) and looks 50 degrees to the RIGHT of the way the party faces, 39 degrees wide.
# With the party facing 20 degrees north of east that was posts and empty sky. Facing the cliff, it holds the shrine beside
# her, the gorge and the Watch Steps' side in the middle and the bridge's posts on the right.
FIGHT = (-540.0, -620.0)                 # the fight's own middle
FACING = 110.0                           # the way the party looks, degrees north of east
RADIUS = 4000.0                          # x 2.7 = 10,800: with the camera 5,000 back, still inside its far clip (16,383)
UNDER = 6.0                              # battle units


def bake(rebake):
    blend = OUT / "scene_battle.blend"
    if rebake or not blend.is_file():
        # (``--finer 1``: the rooms' floors are drawn on a grid three times as fine since the seventh pass, for their joints; a battle
        # map cannot spend the triangles, and its texture is baked from the same surfaces)
        log = A.sh([A.BLENDER, "-b", "--factory-startup", "-P", HERE / "shrine.py", "--", "--battle", "1", "--finer", "1"])
        if "battle scene saved" not in log:
            raise SystemExit(log[-3000:])
        rebake = True
    if rebake or not (OUT / "arena.json").is_file():
        log = A.sh([A.BLENDER, "-b", blend, "-P", HERE / "battle_bake.py", "--", "--out", OUT, "--cx", CENTRE[0], "--cz", CENTRE[1],
                    "--radius", RADIUS, "--level", 400, "--ground", "rock,paving", "--floor_mat", "paving", "--drop", "", "--target", 110000,
                    "--floor_box", -3700, 345, -2100, 1000])
        (OUT / "bake.log").write_text(log, encoding="utf-8")
        if "wrote" not in log:
            raise SystemExit(log[-3000:])


def turn(part):
    """Field (east, north, up) -> the fight's own frame: +x its right, +y (battle z) the way the party looks."""
    a = math.radians(FACING)
    P, N = np.asarray(part["pos"], float), np.asarray(part["normal"], float)
    R = np.array([[math.sin(a), -math.cos(a)], [math.cos(a), math.sin(a)]])
    P[:, :2] = (P[:, :2] - FIGHT) @ R.T
    N[:, :2] = N[:, :2] @ R.T
    return dict(part, pos=P, normal=N)


def stray(part):
    """The high wall behind the far bank stands past RADIUS: all but a splinter of its corner, on the plateau in the middle of
    the fight's view."""
    c = np.asarray(part["pos"], float).reshape(-1, 3, 3).mean(1)
    return (c[:, 0] > 2150.0) & (c[:, 1] > 2100.0) & (c[:, 2] > 545.0)


def press_lip(part, band=90.0):
    """The face under the front lip (plans/shrine.py's FACE0, FD, FN) stands up past the floor at its east end, where the
    room has the brow over it: here, a loose flap. Nothing of it is left above the floor."""
    face0, fd = np.array([-743.0, -1950.0]), np.array([0.7328, 0.6804])
    P = np.asarray(part["pos"], float)
    d = P[:, :2] - face0
    u, v = d @ fd, d @ np.array([fd[1], -fd[0]])
    P[(np.abs(v) < band) & (u > -60.0) & (u < 1060.0) & (P[:, 2] > -24.0) & (P[:, 2] < 200.0), 2] = -24.0       # (the paving lies 12 to 19 down there)
    return dict(part, pos=P)


def skirt(floor, rect, depth=26.0, step=20.0):
    """The front lip's own thickness. The floor is a sheet and the face under it starts a little lower and a little back:
    from the opening's low camera the sky showed through that slit, flickering along the whole lip. A strip hung from the
    floor's edge, in the floor's own picture a little way in (at the edge itself the paving's dark joints
    drew it as a row of stripes; and one row of it, drawn out over the strip's whole height, was a comb: its foot lies as
    much further in as the strip is high)."""
    face0, fd = np.array([-743.0, -1950.0]), np.array([0.7328, 0.6804])
    fn = np.array([fd[1], -fd[0]])
    P = np.asarray(floor["pos"], float).reshape(-1, 3, 3)
    d = P[:, :, :2] - face0
    u, v, h = d @ fd, d @ fn, P[:, :, 2]
    edge = []
    for u0 in np.arange(-40.0, 1060.0, step):
        best = None
        for t in np.nonzero((u.min(1) <= u0) & (u.max(1) >= u0) & (v.max(1) > -400.0))[0]:
            for i, j in ((0, 1), (1, 2), (2, 0)):
                if (u[t, i] - u0) * (u[t, j] - u0) <= 0 and u[t, i] != u[t, j]:
                    k = (u0 - u[t, i]) / (u[t, j] - u[t, i])
                    q = (v[t, i] + k * (v[t, j] - v[t, i]), h[t, i] + k * (h[t, j] - h[t, i]))
                    best = q if best is None or q[0] > best[0] else best
        edge.append(None if best is None or best[0] > 90.0 else (u0, *best))
    pos, uv = [], []
    for a, b in zip(edge, edge[1:]):
        if a is None or b is None:
            continue
        (A, B), t = [face0 + fd * q[0] + fn * q[1] for q in (a, b)], [((face0 + fd * q[0] + fn * (q[1] - back)) - rect[:2]) / rect[2] for back in (90.0, 90.0 + depth) for q in (a, b)]
        c = [[*A, a[2]], [*B, b[2]], [*B, b[2] - depth], [*A, a[2] - depth]]
        w = [t[0], t[1], t[3], t[2]]
        n = np.cross(np.subtract(c[1], c[0]), np.subtract(c[2], c[0]))
        for tri in ((0, 1, 2), (0, 2, 3)):
            tri = tri if n[:2] @ fn > 0 else tri[::-1]
            pos += [c[i] for i in tri]
            uv += [list(w[i]) for i in tri]
    print(f"  the lip's skirt: {len(pos) // 6} pieces")
    return {"pos": pos, "uv": uv, "normal": [[fn[0], fn[1], 0.0]] * len(pos)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exposure", type=float, default=1.0)
    ap.add_argument("--rebake", action="store_true")
    ap.add_argument("--preview", action="store_true")
    a = ap.parse_args()
    A.fork()
    A.strip_donor_map()
    bake(a.rebake)
    print("textures:")
    kw = dict(exposure=a.exposure, contrast=0.12, violet=0.25)
    A.texture("floor", PROJECT / f"{A.T_FLOOR}.png", lift=0.09, **kw)
    A.texture("rock", PROJECT / f"{A.T_ROCK}.png", lift=0.05, **kw)
    A.texture("props", PROJECT / f"{A.T_PROPS}.png", lift=0.03, **kw)
    A.panorama(PROJECT / f"{A.T_SKY}.png", seed=_ID, count=9, tall=0.6)

    data = json.loads((OUT / "arena.json").read_text(encoding="utf-8"))
    data["rock"] = press_lip(data["rock"])
    drop = stray(data["rock"])
    data["skirt"] = skirt(data["floor"], np.asarray(json.loads((OUT / "scene.json").read_text(encoding="utf-8"))["floor_rect"], float))
    data = {k: turn(v) for k, v in data.items()}
    groups = [A.sky(A.SKY_R)]
    groups += V.groups_for(data["floor"], "Group_2", A.T_FLOOR, 0.0, 0.0, SCALE)
    deep = V.groups_for(data["floor"], "Group_0", A.T_FLOOR, 0.0, 0.0, SCALE)
    for g in deep:
        g["verts"] = [[v[0], v[1] - UNDER, v[2]] for v in g["verts"]]
    groups += deep
    groups += V.groups_for(data["skirt"], "Group_0", A.T_FLOOR, 0.0, 0.0, SCALE)
    groups += V.groups_for(data["rock"], "Group_0", A.T_ROCK, 0.0, 0.0, SCALE, drop=drop)
    groups += A.two_sided(V.groups_for(data["props"], "Group_0", A.T_PROPS, 0.0, 0.0, SCALE))

    problems = A.fbx.validate_groups(groups)
    if problems:
        raise SystemExit("map problems:\n  " + "\n  ".join(problems))
    text, ngeo = A.fbx.emit_fbx(groups)
    (PROJECT / f"{BBG}.fbx").write_text(text, encoding="utf-8", newline="\n")
    allv = np.vstack([np.asarray(g["verts"]) for g in groups[1:]])
    fl = np.vstack([np.asarray(g["verts"]) for g in deep])
    print(f"map: {ngeo} geometries, {sum(len(g['verts']) for g in groups)} verts, {sum(len(g['submeshes'][0]['tris']) for g in groups)} tris; "
          f"bounds {allv.min(0).round().tolist()} to {allv.max(0).round().tolist()}; floor {fl.min(0).round().tolist()} to {fl.max(0).round().tolist()}")
    shutil.copyfile(TOML, PROJECT / "battle.toml")
    print(A.sh([sys.executable, "-m", "ff9mapkit", "battle-build", PROJECT / "battle.toml", "--out", PROJECT / "dist"], cwd=A.KIT).strip())
    if a.preview:
        A.preview()


if __name__ == "__main__":
    main()

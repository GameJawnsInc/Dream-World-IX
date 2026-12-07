#!/usr/bin/env python3
"""The Root Warden's battle arena: the Root Chamber's blockout, turned into a battle map of its own.

    py studies/village-cave-campaign/blockout/battle_arena.py            # everything
    py studies/village-cave-campaign/blockout/battle_arena.py --rebake   # bake the textures again first

The boss fight in HM_LAIR (31610) is battle scene 31611 HM_WARDEN on battle map BBG_B316. The scene is a
verbatim fork of Gizamaluke's (GZ_E014, stock scene 326 -- the stand-in boss: enemy, AI, text, camera),
so the REAL Gizamaluke fight keeps its own grotto; only the map is new. Steps:

  1. fork  -- `ff9mapkit battle-import BBG_B030 --fork-scene GZ_E014 --ship-as BBG_B316` into the project
              dir (out/lair_battle/project, gitignored: the forked scene is the user's own game data), then
              drop the donor's geometry and textures: nothing stock ships in the map.
  2. bake  -- battle_bake.py in Blender on the lair's saved blockout (out/lair/scene_blockout.blend):
              crop to the chamber, split floor from walls, bake colour + light.
  3. tone  -- the bakes through finish.py's own curve -> image0.png (floor), image1.png (walls).
  4. place -- field units -> battle space: centred on the chamber, x --scale, (east, north, up) ->
              (x, y = up, z = north); triangle winding reversed (the axis swap is a reflection; stock maps
              wind so the edge cross product IS the facing normal). Welded, and chunked under Unity's
              65535-vertex mesh limit. The floor is Group_2 (ground: drawn under the fighters), the rest
              Group_0 (the ordinary opaque battle-map shader).
  5. build -- the committed HM_WARDEN/battle.toml + `ff9mapkit battle-build`.

Deploy with `py tools/deploy_battle.py out/lair_battle/project/battle.toml` (reversible); HM_LAIR's
[behavior] battle and [[battle_bgm]] point at 31611. A new BattleScene id needs a relaunch.
"""
import argparse
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
ROOT = HERE.parents[2]
KIT = ROOT / "ff9mapkit"
sys.path.insert(0, str(KIT))
sys.path.insert(0, str(HERE))
from ff9mapkit.battle import fbx  # noqa: E402
import finish  # noqa: E402

OUT = STUDY / "out" / "lair_battle"
PROJECT = OUT / "project"
TOML = STUDY / "HM_WARDEN" / "battle.toml"
BLENDER = r"C:/Program Files/Blender Foundation/Blender 5.1/blender.exe"
DONOR_BBG, DONOR_SCENE = "BBG_B030", "GZ_E014"
BBG, SCENE_ID, SCENE_NAME = "BBG_B316", 31611, "HM_WARDEN"
MAX_VERTS = 60000


def sh(cmd, cwd=None):
    print("$", " ".join(str(c) for c in cmd), flush=True)
    r = subprocess.run([str(c) for c in cmd], cwd=cwd, text=True, capture_output=True)
    out = (r.stdout or "") + (r.stderr or "")
    if r.returncode:
        print(out)
        raise SystemExit(f"failed: {cmd[0]} (exit {r.returncode})")
    return out


def fork():
    if (PROJECT / "scene" / "dbfile0000.raw16.bytes").is_file():
        return
    PROJECT.mkdir(parents=True, exist_ok=True)
    print(sh([sys.executable, "-m", "ff9mapkit", "battle-import", DONOR_BBG, "--fork-scene", DONOR_SCENE,
              "--ship-as", BBG, "--name", SCENE_NAME, "--id", SCENE_ID, "--out", PROJECT], cwd=KIT).strip())


def strip_donor_map():
    """The forked map's geometry + textures are the donor's: none of them may ship in ours."""
    for p in list(PROJECT.glob("*.png")) + list(PROJECT.glob("*.fbx")):
        p.unlink()


def bake(rebake):
    if (OUT / "arena.json").is_file() and not rebake:
        return
    sh([BLENDER, "-b", STUDY / "out" / "lair" / "scene_blockout.blend", "-P", HERE / "battle_bake.py",
        "--", "--out", OUT])


def fill_gutter(lin):
    """Every texel the bake never wrote (exactly 0: the padding between UV islands) takes the colour of the
    nearest texel it did write. In-game, filtering pulled that black padding onto the faces: hard black
    triangles on the rubble mounds at the walls' foot, which the field picture never had."""
    from scipy.ndimage import distance_transform_edt
    empty = lin.sum(-1) <= 0.0
    if empty.any() and not empty.all():
        _, (iy, ix) = distance_transform_edt(empty, return_indices=True)
        lin = lin[iy, ix]
    return lin


def tone(name, dst, exposure, warm):
    lin = fill_gutter(np.load(OUT / f"bake_{name}.npy").clip(0, None))
    img = finish.tone(lin, exposure, warm)
    Image.fromarray((img * 255 + 0.5).astype(np.uint8), "RGB").save(dst)
    print(f"  {dst.name}: {lin.shape[1]}x{lin.shape[0]}, mean {img.mean():.2f}")


def dome(radius=10500.0, base=9000.0, apex=21000.0, rings=6, segs=32, texture="image2"):
    """A dark dome over the chamber, facing in. The field room has no ceiling (its camera looks down); the stock
    opening sweep pitches up and saw over the wall tops into black void. Behind and above the walls, so the
    walls hide it everywhere except where that void was."""
    verts, uvs, tris = [], [], []
    for r in range(rings + 1):
        a = (math.pi / 2) * r / rings                       # 0 at the rim .. pi/2 at the apex
        y = base + (apex - base) * math.sin(a)
        rad = radius * math.cos(a)
        for s in range(segs):
            th = 2 * math.pi * s / segs
            verts.append([rad * math.cos(th), y, rad * math.sin(th)])
            uvs.append([0.5, 0.5])
    centre = np.array([0.0, base * 0.5, 0.0])
    V = np.asarray(verts)
    for r in range(rings):
        for s in range(segs):
            a, b = r * segs + s, r * segs + (s + 1) % segs
            c, d = a + segs, b + segs
            for tri in ((a, b, d), (a, d, c)):
                p = V[list(tri)]
                n = np.cross(p[1] - p[0], p[2] - p[0])      # stock maps: this cross product IS the facing
                if np.dot(n, centre - p.mean(0)) < 0:
                    tri = (tri[0], tri[2], tri[1])
                if len({*tri}) == 3 and np.linalg.norm(np.cross(V[tri[1]] - V[tri[0]], V[tri[2]] - V[tri[0]])) > 1:
                    tris.append(list(tri))
    normals = [list(-(np.asarray(v) - centre) / (np.linalg.norm(np.asarray(v) - centre) or 1)) for v in verts]
    return {"name": "Group_0", "verts": [[round(c, 2) for c in v] for v in verts],
            "normals": [[round(float(c), 5) for c in n] for n in normals], "uvs": uvs,
            "submeshes": [{"texture": texture, "tris": tris}]}


def to_battle(pos, cx, cz, s):
    p = np.asarray(pos, float)
    return np.stack([(p[:, 0] - cx) * s, p[:, 2] * s, (p[:, 1] - cz) * s], -1)


def floor_height_at(floor, xy, cell=10.0):
    """The floor part's surface height under each (x, north) point, or -inf where there is no floor. Rasterised
    once onto a `cell` grid (barycentric per floor triangle)."""
    F = np.asarray(floor["pos"], float).reshape(-1, 3, 3)
    x0, y0 = F[:, :, 0].min() - cell, F[:, :, 1].min() - cell
    nx = int((F[:, :, 0].max() - x0) / cell) + 3
    ny = int((F[:, :, 1].max() - y0) / cell) + 3
    H = np.full((ny, nx), -np.inf)
    for tri in F:
        (ax, ay, az), (bx, by, bz), (qx, qy, qz) = tri
        i0, i1 = int((min(ax, bx, qx) - x0) / cell), int((max(ax, bx, qx) - x0) / cell) + 1
        j0, j1 = int((min(ay, by, qy) - y0) / cell), int((max(ay, by, qy) - y0) / cell) + 1
        gx, gy = np.meshgrid(x0 + (np.arange(i0, i1 + 1) + 0.5) * cell, y0 + (np.arange(j0, j1 + 1) + 0.5) * cell)
        den = (by - qy) * (ax - qx) + (qx - bx) * (ay - qy)
        if abs(den) < 1e-9:
            continue
        l1 = ((by - qy) * (gx - qx) + (qx - bx) * (gy - qy)) / den
        l2 = ((qy - ay) * (gx - qx) + (ax - qx) * (gy - qy)) / den
        l3 = 1 - l1 - l2
        inside = (l1 >= -1e-6) & (l2 >= -1e-6) & (l3 >= -1e-6)
        z = l1 * az + l2 * bz + l3 * qz
        sub = H[j0:j1 + 1, i0:i1 + 1]
        sub[inside] = np.maximum(sub[inside], z[inside])
    ix = ((xy[:, 0] - x0) / cell).astype(int).clip(0, nx - 1)
    iy = ((xy[:, 1] - y0) / cell).astype(int).clip(0, ny - 1)
    return H[iy, ix]


def under_floor(part, floor, lift=60.0):
    """Per triangle: True where it can only ever be seen THROUGH the floor. The floor is Group_2, whose ground
    shader writes no depth, so anything beneath it draws over it. Three kinds, each seen in-game as hard black
    polygons on the floor (they baked black: covered, or facing down):
      - entirely below y = 0;
      - facing down within `lift` field units of it (the bottom caps of the props standing on it);
      - dipping UNDER the floor surface anywhere, where the floor rises a little (the rubble and the root
        knuckles' mounds at the walls' foot, partly buried in terrain flat and low enough to be classed as floor:
        the bake is per texel, so the buried part of such a face is black, and with no depth from the floor it
        showed). Dropping the whole triangle leaves the floor showing where the prop meets it."""
    F = np.asarray(part["pos"], float).reshape(-1, 3, 3)
    g = np.cross(F[:, 1] - F[:, 0], F[:, 2] - F[:, 0])
    gz = g[:, 2] / (np.linalg.norm(g, axis=1) + 1e-12)
    top = F[:, :, 2].max(1)
    drop = (top < -2.0) | ((gz < -0.3) & (top < lift))
    low = np.where(~drop & (top < lift))[0]
    if len(low):
        fh = np.stack([floor_height_at(floor, F[low, k, :2]) for k in range(3)], 1)   # the floor over each corner
        buried = np.all(F[low, :, 2] < fh - 0.5, axis=1)
        drop[low[buried]] = True
    return drop


def groups_for(part, group, texture, cx, cz, s, drop=None, floor_clamp=False):
    """One part's corners -> welded, chunked BBG groups (each one submesh on `texture`). `drop`: a per-triangle
    mask of triangles to leave out. `floor_clamp`: raise everything below the floor plane up onto it -- the lair's
    terrain dips up to 86 units under the floor in a wavy trench at the walls' foot, and through the ground
    shader (no depth write) that trench drew over the floor as black teeth along the whole back wall."""
    P = to_battle(part["pos"], cx, cz, s)
    if floor_clamp:
        P[:, 1] = np.maximum(P[:, 1], 0.0)
    N = np.asarray(part["normal"], float)[:, [0, 2, 1]]
    U = np.asarray(part["uv"], float)
    out, verts, norms, uvs, tris, index = [], [], [], [], [], {}

    def flush():
        if tris:
            out.append({"name": group, "verts": verts[:], "normals": norms[:], "uvs": uvs[:],
                        "submeshes": [{"texture": texture, "tris": tris[:]}]})
        verts.clear(), norms.clear(), uvs.clear(), tris.clear(), index.clear()

    for t in range(0, len(P), 3):
        if drop is not None and drop[t // 3]:
            continue
        if len(verts) > MAX_VERTS - 3:
            flush()
        ids = []
        for c in (t, t + 2, t + 1):                    # reversed winding (see the module docstring)
            key = (round(P[c, 0], 1), round(P[c, 1], 1), round(P[c, 2], 1), round(U[c, 0], 5), round(U[c, 1], 5))
            i = index.get(key)
            if i is None:
                i = index[key] = len(verts)
                verts.append([round(float(v), 2) for v in P[c]])
                n = N[c] / (np.linalg.norm(N[c]) or 1.0)
                norms.append([round(float(v), 5) for v in n])
                uvs.append([round(float(v), 6) for v in U[c]])
            ids.append(i)
        tris.append(ids)
    flush()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scale", type=float, default=5.5)     # field units -> battle units
    ap.add_argument("--cx", type=float, default=0.0)        # the chamber's centre (field)
    ap.add_argument("--cz", type=float, default=-150.0)
    ap.add_argument("--exposure", type=float, default=1.5)
    ap.add_argument("--warm", type=float, default=0.03)
    # the walls are graded darker and cooler than the field: the battle camera looks straight at the faces the
    # lamp-stone lights, where the field's camera looked down onto their dim tops (measured in-game: the walls
    # drew at ~1.8x the field picture's brightness, warmer, with none of its violet)
    ap.add_argument("--wall_exposure", type=float, default=0.95)
    ap.add_argument("--wall_warm", type=float, default=-0.05)
    # Group_2 = FF9's ground shader (no depth write). Group_0 hides under-floor geometry by depth, but it also
    # hides the fighters' blob shadows (measured in-game), which is why Memoria switches depth off for ground
    ap.add_argument("--floor_group", default="Group_2", choices=("Group_0", "Group_2"))
    ap.add_argument("--rebake", action="store_true")
    a = ap.parse_args()

    fork()
    strip_donor_map()
    bake(a.rebake)
    print("tone:")
    tone("floor", PROJECT / "image0.png", a.exposure, a.warm)
    tone("walls", PROJECT / "image1.png", a.wall_exposure, a.wall_warm)
    Image.new("RGB", (8, 8), (13, 9, 19)).save(PROJECT / "image2.png")        # the dome: violet-black

    data = json.loads((OUT / "arena.json").read_text(encoding="utf-8"))
    groups = (groups_for(data["floor"], a.floor_group, "image0", a.cx, a.cz, a.scale)
              + groups_for(data["walls"], "Group_0", "image1", a.cx, a.cz, a.scale, drop=under_floor(data["walls"], data["floor"]),
                           floor_clamp=True)
              + [dome()])
    print(f"  left out {int(under_floor(data['walls'], data['floor']).sum())} wall triangles that only show through the floor")
    problems = fbx.validate_groups(groups)
    if problems:
        raise SystemExit("map problems:\n  " + "\n  ".join(problems))
    text, ngeo = fbx.emit_fbx(groups)
    (PROJECT / f"{BBG}.fbx").write_text(text, encoding="utf-8", newline="\n")
    allv = np.vstack([np.asarray(g["verts"]) for g in groups])
    print(f"map: {ngeo} geometries, {sum(len(g['verts']) for g in groups)} verts, "
          f"{sum(len(g['submeshes'][0]['tris']) for g in groups)} tris; bounds x[{allv[:, 0].min():.0f},"
          f"{allv[:, 0].max():.0f}] y[{allv[:, 1].min():.0f},{allv[:, 1].max():.0f}] z[{allv[:, 2].min():.0f},"
          f"{allv[:, 2].max():.0f}]")
    shutil.copyfile(TOML, PROJECT / "battle.toml")
    print(sh([sys.executable, "-m", "ff9mapkit", "battle-build", PROJECT / "battle.toml", "--out", PROJECT / "dist"],
             cwd=KIT).strip())


if __name__ == "__main__":
    main()

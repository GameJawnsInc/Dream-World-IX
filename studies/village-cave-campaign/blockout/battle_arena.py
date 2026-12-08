#!/usr/bin/env python3
"""The Root Warden's battle arena: the Root Chamber's blockout, turned into a battle map of its own.

    py studies/village-cave-campaign/blockout/battle_arena.py            # everything
    py studies/village-cave-campaign/blockout/battle_arena.py --rebake   # build the scene and bake again first
    py studies/village-cave-campaign/blockout/battle_arena.py --preview  # and look at it: out/lair_battle/preview.png

The boss fight in HM_LAIR (31610) is battle scene 31611 HM_WARDEN on battle map BBG_B316. The scene is a
verbatim fork of Gizamaluke's (GZ_E014, stock scene 326 -- the stand-in boss: enemy, AI, text, camera),
so the REAL Gizamaluke fight keeps its own grotto; only the map is new. Steps:

  1. fork  -- `ff9mapkit battle-import BBG_B030 --fork-scene GZ_E014 --ship-as BBG_B316` into the project
              dir (out/lair_battle/project, gitignored: the forked scene is the user's own game data), then
              drop the donor's geometry and textures: nothing stock ships in the map.
  2. scene -- `scenes/lair.py --battle 1` in Blender: the field room's own script, dressed for a camera that
              stands on the floor (walls all round, roots down into the floor, a root canopy overhead).
  3. bake  -- battle_bake.py in Blender on that scene: crop to the chamber, sort into floor / rock / bark,
              give each its grain, bake colour + light.
  4. grade -- each bake through its own curve -> image0 (floor), image1 (rock), image2 (bark). A shoulder
              that keeps the lamp's surroundings gold instead of white, and shadows that lean violet.
  5. place -- field units -> battle space: centred on the chamber, x --scale, (east, north, up) ->
              (x, y = up, z = north); triangle winding reversed (the axis swap is a reflection; stock maps
              wind so the edge cross product IS the facing normal). Welded, and chunked under Unity's
              65535-vertex mesh limit. The floor is Group_2 (ground: drawn under the fighters), the rest
              Group_0 (the ordinary opaque battle-map shader).
  6. light -- what a bake cannot hold, built here: the LAMP-STONE as a clean sphere shaded core-to-rim, a
              GLOW around it and round each crystal on the engine's additive light layer
              (PSX/BattleMap_Plus_Abr_1), and a violet-black SHELL closing the chamber on every side.
  7. build -- the committed HM_WARDEN/battle.toml + `ff9mapkit battle-build`.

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
from run import BLENDER  # noqa: E402  -- $BLENDER, else blender on the PATH, else the Windows install

OUT = STUDY / "out" / "lair_battle"
PROJECT = OUT / "project"
TOML = STUDY / "HM_WARDEN" / "battle.toml"
DONOR_BBG, DONOR_SCENE = "BBG_B030", "GZ_E014"
BBG, SCENE_ID, SCENE_NAME = "BBG_B316", 31611, "HM_WARDEN"
MAX_VERTS = 60000
LIGHT = "PSX/BattleMap_Plus_Abr_1"          # the engine's additive layer: no depth write, One / OneMinusSrcColor
# the map's textures
T_FLOOR, T_ROCK, T_BARK, T_SHELL, T_ORB, T_GLOW, T_SPARK = (f"image{i}" for i in range(7))
# toward the party's side and a little down: the way the lamp-stone is looked at for most of the fight
TOWARD = np.array([0.0, -0.15, -1.0]) / math.hypot(0.15, 1.0)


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
    blend = OUT / "scene_battle.blend"
    if rebake or not blend.is_file():
        if not (STUDY / "out" / "lair" / "cam.json").is_file():
            raise SystemExit("the lair's plan is not built: run  py blockout/run.py --room lair  first")
        last = sh([BLENDER, "-b", "-P", HERE / "scenes" / "lair.py", "--", "--battle", "1"]).strip().splitlines()
        print("  " + next((ln for ln in reversed(last) if ln.startswith("battle scene")), last[-1]))
        rebake = True
    if rebake or not (OUT / "arena.json").is_file():
        log = sh([BLENDER, "-b", blend, "-P", HERE / "battle_bake.py", "--", "--out", OUT])
        (OUT / "bake.log").write_text(log, encoding="utf-8")


def preview():
    """battle_preview.py's views of the built map, tiled into one picture."""
    out = sh([BLENDER, "-b", "-P", HERE / "battle_preview.py", "--", PROJECT, OUT])
    shots = [Path(ln.split(" ", 1)[1]) for ln in out.splitlines() if ln.startswith("wrote ")]
    if not shots:
        print(out[-2000:])
        raise SystemExit("the preview rendered nothing")
    ims = [Image.open(p).convert("RGB") for p in shots]
    w, h = ims[0].size
    sheet = Image.new("RGB", (w * 2, h * ((len(ims) + 1) // 2)))
    for i, im in enumerate(ims):
        sheet.paste(im, ((i % 2) * w, (i // 2) * h))
    sheet.save(OUT / "preview.png")
    print("preview:", OUT / "preview.png")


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


LUMA = np.array([0.2126, 0.7152, 0.0722])


def grade(lin, exposure, white=5.0, contrast=0.3, violet=0.45, sat=1.0, tint=(1.0, 1.0, 1.0)):
    """A linear bake -> the picture. Three things finish.tone (the field picture's curve) does not do, because a
    field camera looks down at the dim tops of things and a battle camera looks straight at their lit faces:
      - the shoulder works on brightness and keeps the colour, so what stands near the lamp-stone goes to pale
        gold; a per-channel shoulder took it to flat white;
      - more contrast, so the lamp's reach ENDS and the far wall is dark;
      - the shadows lean violet (the room's own ambient), which the lamp's amber otherwise drowns;
      - `sat` and `tint` set one part off from another: under one amber lamp rock, root and earth all bake
        the same brown, and the first in-game frames were brown on brown."""
    x = lin * exposure
    L = x @ LUMA
    Lt = L * (1.0 + L / (white * white)) / (1.0 + L)
    x = x * (Lt / np.maximum(L, 1e-6))[..., None]
    s = finish.to_srgb(np.clip(x, 0, 1))
    s = ((s @ LUMA)[..., None] * (1.0 - sat) + s * sat) * np.asarray(tint, float)
    s = np.clip(s, 0, 1)
    s = s + contrast * (s - 0.5) * (1 - np.abs(2 * s - 1))
    k = (1.0 - np.clip(s @ LUMA, 0, 1)) ** 2 * violet
    s = s * (1.0 + k[..., None] * np.array([-0.08, -0.20, 0.34]))
    return np.clip(s, 0, 1)


def texture(name, dst, **kw):
    lin = fill_gutter(np.load(OUT / f"bake_{name}.npy").clip(0, None))
    img = grade(lin, **kw)
    Image.fromarray((img * 255 + 0.5).astype(np.uint8), "RGB").save(dst)
    print(f"  {dst.name}: {name}, {lin.shape[1]}x{lin.shape[0]}, mean {img.mean():.2f}")


def ramp(stops, n=256, upward=False):
    """A 1-D colour ramp as an image; `stops` = [(t, (r, g, b)), ...] in 0..255, t ascending. t runs along u
    (left to right), or with `upward` along v (the image's BOTTOM row is t = 0)."""
    t = np.linspace(0, 1, n)
    ts = [s_[0] for s_ in stops]
    row = np.stack([np.interp(t, ts, [s_[1][c] for s_ in stops]) for c in range(3)], -1).round().astype(np.uint8)
    return Image.fromarray(np.repeat(row[::-1, None], 4, 1) if upward else np.repeat(row[None], 4, 0), "RGB")


def radial(colour, n=256, power=2.2, core=0.0):
    """A soft round glow on black for the additive layer: `colour` at the centre, nothing at the rim."""
    y, x = np.mgrid[0:n, 0:n]
    r = np.hypot(x - (n - 1) / 2, y - (n - 1) / 2) / (n / 2)
    f = np.clip(1.0 - r, 0, 1) ** power
    f = f + core * np.clip(1.0 - r / 0.35, 0, 1) ** 2
    return Image.fromarray((np.clip(f, 0, 1)[..., None] * np.asarray(colour, float)).round().astype(np.uint8), "RGB")


def facing(V, tris, toward):
    """`tris` wound so each one's edge cross product (which IS the facing, in a stock map) points the way
    `toward(centroid)` says; slivers dropped."""
    out = []
    V = np.asarray(V, float)
    for t in tris:
        p = V[list(t)]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        if len({*t}) < 3 or np.linalg.norm(n) < 1.0:
            continue
        out.append([t[0], t[2], t[1]] if np.dot(n, toward(p.mean(0))) < 0 else list(t))
    return out


def group(verts, uvs, tris, tex, normal_of, shader=None):
    sm = {"texture": tex, "tris": tris}
    if shader:
        sm["shader"] = shader
    return {"name": "Group_0", "verts": [[round(float(c), 2) for c in v] for v in verts],
            "normals": [[round(float(c), 5) for c in normal_of(np.asarray(v, float))] for v in verts],
            "uvs": [[round(float(c), 5) for c in uv] for uv in uvs], "submeshes": [sm]}


def shell(radius, apex, base, inner, floor_y=0.0, rings=6, segs=36):
    """The dark all round and overhead: a drum from the floor plane up to `base`, domed to `apex`, facing in.
    The first map had only a dome above the walls, and the camera found sky-blue gaps between the two. Every
    way out of the chamber now ends on this. Its texture runs violet-black at the foot to black at the top.
    It starts AT the floor plane, not under it: the floor writes no depth, so a skirt 400 below it drew over
    the floor as a violet line along the whole foot of the wall. A dark apron on the floor plane joins its foot
    to the edge of the baked ground (`inner`), where the tunnel's floor is cut off."""
    verts, uvs, tris = [], [], []
    levels = [(inner, floor_y), (radius, floor_y)] + [(radius * math.cos((math.pi / 2) * r / rings),
                                     base + (apex - base) * math.sin((math.pi / 2) * r / rings)) for r in range(rings + 1)]
    for rad, y in levels:
        for s in range(segs):
            th = 2 * math.pi * s / segs
            verts.append([rad * math.cos(th), y, rad * math.sin(th)])
            uvs.append([0.5, 0.02 + 0.96 * (y - floor_y) / (apex - floor_y)])
    for r in range(len(levels) - 1):
        for s in range(segs):
            a, b = r * segs + s, r * segs + (s + 1) % segs
            tris += [(a, b, b + segs), (a, b + segs, a + segs)]
    centre = np.array([0.0, base * 0.4, 0.0])
    return group(verts, uvs, facing(verts, tris, lambda c: centre - c), T_SHELL,
                 lambda v: (centre - v) / (np.linalg.norm(centre - v) or 1))


def lamp_stone(centre, r, rings=14, segs=24):
    """The lamp-stone: a clean sphere, coloured by how squarely each point faces the party's side (TOWARD):
    pale gold at its heart, amber, ember at the rim. Baked, the scene's emitter is one flat colour past white,
    and in the battle it drew as a white paper disc."""
    verts, uvs, tris = [], [], []
    for i in range(rings + 1):
        ph = math.pi * i / rings
        for s in range(segs):
            th = 2 * math.pi * s / segs
            n = np.array([math.sin(ph) * math.cos(th), math.cos(ph), math.sin(ph) * math.sin(th)])
            verts.append(centre + r * n)
            uvs.append([0.01 + 0.98 * float(np.clip(n @ TOWARD, 0, 1)), 0.5])
    for i in range(rings):
        for s in range(segs):
            a, b = i * segs + s, i * segs + (s + 1) % segs
            tris += [(a, b, b + segs), (a, b + segs, a + segs)]
    return group(verts, uvs, facing(verts, tris, lambda c: c - centre), T_ORB, lambda v: (v - centre) / r)


def glow(centre, r, toward, tex, segs=28):
    """A round glow on the additive layer: a disc at `centre` facing `toward`. Edge-on it thins to nothing, so
    it is right from the party's side and gone from the flank; it writes no depth, so whatever stands in front
    of it (the boss) still covers it."""
    d = np.asarray(toward, float) / np.linalg.norm(toward)
    u = np.cross(d, [0.0, 1.0, 0.0])
    u /= np.linalg.norm(u)
    w = np.cross(u, d)
    verts, uvs = [centre], [[0.5, 0.5]]
    for s in range(segs):
        th = 2 * math.pi * s / segs
        verts.append(centre + r * (math.cos(th) * u + math.sin(th) * w))
        uvs.append([0.5 + 0.49 * math.cos(th), 0.5 + 0.49 * math.sin(th)])
    tris = [(0, 1 + s, 1 + (s + 1) % segs) for s in range(segs)]
    return group(verts, uvs, facing(verts, tris, lambda c: d), tex, lambda v: d, shader=LIGHT)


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
    terrain dips under the floor in places at the walls' foot, and through the ground shader (no depth write)
    that drew over the floor as black teeth along the whole back wall."""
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
        if len({*ids}) == 3:
            tris.append(ids)
    flush()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scale", type=float, default=5.5)     # field units -> battle units
    # Group_2 = FF9's ground shader (no depth write). Group_0 hides under-floor geometry by depth, but it also
    # hides the fighters' blob shadows (measured in-game), which is why Memoria switches depth off for ground
    ap.add_argument("--floor_group", default="Group_2", choices=("Group_0", "Group_2"))
    ap.add_argument("--glow", type=float, default=3.3)      # the lamp-stone's glow, in lamp-stone radii
    ap.add_argument("--rebake", action="store_true")
    ap.add_argument("--preview", action="store_true")
    a = ap.parse_args()

    fork()
    strip_donor_map()
    bake(a.rebake)
    meta = json.loads((OUT / "scene.json").read_text(encoding="utf-8"))
    (cx, cz), s = meta["centre"], a.scale

    print("textures:")
    texture("floor", PROJECT / f"{T_FLOOR}.png", exposure=1.2, contrast=0.4, violet=0.8, sat=0.82)
    texture("rock", PROJECT / f"{T_ROCK}.png", exposure=1.05, contrast=0.4, violet=0.75, sat=0.62, tint=(0.94, 0.91, 1.08))
    texture("bark", PROJECT / f"{T_BARK}.png", exposure=1.05, contrast=0.45, violet=0.5, sat=1.05)
    ramp([(0.0, (20, 14, 31)), (0.45, (11, 8, 18)), (1.0, (3, 2, 6))], 64, upward=True).save(PROJECT / f"{T_SHELL}.png")
    ramp([(0.0, (118, 44, 10)), (0.35, (214, 112, 30)), (0.7, (255, 190, 84)), (1.0, (255, 246, 208))]).save(PROJECT / f"{T_ORB}.png")
    radial((255, 176, 84), power=2.0, core=0.35).save(PROJECT / f"{T_GLOW}.png")
    radial((120, 150, 255), power=2.4).save(PROJECT / f"{T_SPARK}.png")

    data = json.loads((OUT / "arena.json").read_text(encoding="utf-8"))
    groups = groups_for(data["floor"], a.floor_group, T_FLOOR, cx, cz, s)
    dropped = 0
    for part, tex in (("rock", T_ROCK), ("bark", T_BARK)):
        drop = under_floor(data[part], data["floor"])
        dropped += int(drop.sum())
        groups += groups_for(data[part], "Group_0", tex, cx, cz, s, drop=drop, floor_clamp=True)
    print(f"  left out {dropped} triangles that only show through the floor")

    orb = to_battle([meta["orb"]], cx, cz, s)[0]
    orb_r = meta["orb_r"] * s
    reach = float(np.hypot(*to_battle(data["rock"]["pos"], cx, cz, s)[:, [0, 2]].T).max())
    top = float(to_battle(data["bark"]["pos"], cx, cz, s)[:, 1].max())
    groups.append(lamp_stone(orb, orb_r))
    groups.append(shell(reach * 1.08, apex=top * 1.12, base=top * 0.6, inner=reach * 0.99))
    # the light layer goes last: nothing in it writes depth
    groups.append(glow(orb + TOWARD * orb_r * 1.04, orb_r * a.glow, TOWARD, T_GLOW))
    for c in to_battle(meta["crystals"], cx, cz, s):
        inward = np.array([-c[0], 0.25 * np.hypot(c[0], c[2]), -c[2]])
        inward /= np.linalg.norm(inward)
        groups.append(glow(c + inward * 70.0 * s, 210.0 * s, inward, T_SPARK, segs=16))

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
    if a.preview:
        preview()


if __name__ == "__main__":
    main()

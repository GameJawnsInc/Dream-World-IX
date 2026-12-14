#!/usr/bin/env python3
"""The Stormroc's battle arena: the Roost's own art scene, turned into a battle map.

    py studies/aerie-campaign/artpass/stormroc_arena.py             # everything
    py studies/aerie-campaign/artpass/stormroc_arena.py --rebake    # build the scene and bake again first
    py studies/aerie-campaign/artpass/stormroc_arena.py --preview   # and look at it: out/stormroc_battle/preview.png

The fight in HG_ROOST (31708) is battle scene 31720 HG_STORMROC on battle map BBG_B320. The scene is a fork of
the stock Griffin's (FR_R005: enemy, text, camera; HG_STORMROC/battle.toml retunes it), so the real Griffin keeps
its own ground; only the map is new. The method is Hollowmere's (studies/village-cave-campaign/blockout/
battle_arena.py, whose helpers this imports); what is this campaign's:

  1. fork  -- `ff9mapkit battle-import BBG_B013 --fork-scene FR_R005 --ship-as BBG_B320` into out/stormroc_battle/
              project (gitignored: the forked scene is the user's own game data); the donor's geometry and
              textures are then dropped: nothing stock ships in the map.
  2. scene -- `artpass/roost.py --battle 1` in Blender: the Roost's art scene saved whole, without its Mist (the
              field picture's Mist is built for one camera).
  3. bake  -- artpass/battle_bake.py on that scene: floor / rock / props, each baked under the campaign's sun.
  4. grade -- each bake through one curve -> image0 (floor), image1 (rock), image2 (props).
  5. place -- field units -> battle space about the arena's centre, x --scale; (east, north, up) -> (x, y = up,
              z = north), winding reversed. The floor is Group_2 (ground: drawn under the fighters, no depth),
              the rest Group_0. Whatever lies under the floor's level is left out (it would draw over the floor).
  6. sky   -- what the scene has no geometry for, because the field camera never looks that way: the OPEN SIDES.
              One sphere on the sky layer (Group_8: drawn first, behind everything, whatever its size) with a
              picture all the way round: the Mist sea below eye level, far pinnacles standing out of it, banks
              lying on it, the campaign's blue overhead. From the bowl the party looks north at the nests and the cliffs; turned round, the
              floor's lip ends on the Mist.
  7. build -- the committed HG_STORMROC/battle.toml + `ff9mapkit battle-build`.

Deploy with `py tools/deploy_battle.py studies/aerie-campaign/out/stormroc_battle/project/battle.toml`.
"""
import argparse
import importlib.util
import json
import math
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
ROOT = HERE.parents[2]
KIT = ROOT / "ff9mapkit"
VILLAGE = ROOT / "studies" / "village-cave-campaign" / "blockout"
sys.path.insert(0, str(KIT))
from ff9mapkit.battle import fbx  # noqa: E402

_spec = importlib.util.spec_from_file_location("village_battle_arena", VILLAGE / "battle_arena.py")
V = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(V)                     # (its own imports: finish, run.BLENDER; main() does not run)
sh, BLENDER = V.sh, V.BLENDER

OUT = STUDY / "out" / "stormroc_battle"
PROJECT = OUT / "project"
TOML = STUDY / "HG_STORMROC" / "battle.toml"
DONOR_BBG, DONOR_SCENE = "BBG_B013", "FR_R005"
BBG, SCENE_ID, SCENE_NAME = "BBG_B320", 31720, "HG_STORMROC"
T_FLOOR, T_ROCK, T_PROPS, T_SKY = (f"image{i}" for i in range(4))
SKY_R = 9800.0                                  # the camera's far clip is 16,383: the far side stays inside it
# the sky by height, bottom to top (t = 0 straight down, 0.5 eye level, 1 overhead): artpass/kit.py's palette
# (mist_deep, mist, mist_top) and the scene's own sky
SKY = [(0.0, (142, 144, 173)), (0.30, (176, 175, 199)), (0.44, (201, 198, 216)), (0.495, (233, 230, 238)),
       (0.515, (226, 228, 244)), (0.58, (190, 201, 242)), (0.75, (157, 176, 240)), (1.0, (120, 146, 226))]


def fork():
    if (PROJECT / "scene" / "dbfile0000.raw16.bytes").is_file():
        return
    PROJECT.mkdir(parents=True, exist_ok=True)
    print(sh([sys.executable, "-m", "ff9mapkit", "battle-import", DONOR_BBG, "--fork-scene", DONOR_SCENE,
              "--ship-as", BBG, "--name", SCENE_NAME, "--id", SCENE_ID, "--out", PROJECT], cwd=KIT).strip())


def strip_donor_map():
    for p in list(PROJECT.glob("*.png")) + list(PROJECT.glob("*.fbx")):
        p.unlink()


def bake(rebake):
    blend = OUT / "scene_battle.blend"
    if rebake or not blend.is_file():
        if not (STUDY / "out" / "roost" / "cam.json").is_file():
            raise SystemExit("the Roost's plan is not built: run  py blockout/run.py --room roost  first")
        last = sh([BLENDER, "-b", "--factory-startup", "-P", HERE / "roost.py", "--", "--battle", "1"]).strip().splitlines()
        print("  " + next((ln for ln in last if ln.startswith("battle scene")), last[-1]))
        rebake = True
    if rebake or not (OUT / "arena.json").is_file():
        log = sh([BLENDER, "-b", blend, "-P", HERE / "battle_bake.py", "--", "--out", OUT])
        (OUT / "bake.log").write_text(log, encoding="utf-8")


def texture(name, dst, **kw):
    lin = V.fill_gutter(np.load(OUT / f"bake_{name}.npy").clip(0, None))
    img = V.grade(lin, **kw)
    Image.fromarray((img * 255 + 0.5).astype(np.uint8), "RGB").save(dst)
    print(f"  {dst.name}: {name}, {lin.shape[1]}x{lin.shape[0]}, mean {img.mean():.2f}, "
          f"over 250: {(img.max(-1) > 250 / 255).mean() * 100:.1f}%")


def panorama(dst, w=2048, h=1024, seed=31720):
    """The sky layer's picture, all the way round (u = compass direction, v = height; the image's bottom row is
    straight down): the SKY ramp, and standing out of the Mist the country the campaign is set in -- far pinnacles
    in the air's colour, bedded, their feet lost in the Mist, and long low banks lying on the sea. The fight's
    own camera (the Griffin's) sweeps the open sides first: with the ramp alone that was a blank sky."""
    rng = np.random.default_rng(seed)
    t = np.linspace(1.0, 0.0, h)                              # row 0 = overhead
    ts = [s_[0] for s_ in SKY]
    img = np.stack([np.interp(t, ts, [s_[1][c] for s_ in SKY]) for c in range(3)], -1)[:, None, :].repeat(w, 1)
    yy = np.arange(h)[:, None]
    xx = np.arange(w)[None, :]
    horizon = h * 0.5
    air, lit, shade = np.array([172.0, 171, 195]), np.array([214.0, 210, 216]), np.array([150.0, 150, 180])
    for k in range(13):
        cx = rng.uniform(0, w)
        near = rng.uniform(0.25, 1.0)                         # 1 = nearest: taller, wider, more contrast
        top = horizon - h * rng.uniform(0.03, 0.085) * (0.5 + near)      # (twice this, they stood over the arena
        half = w * rng.uniform(0.004, 0.008) * (0.5 + near)             #  like bottles on a shelf)
        ph = rng.uniform(0, 6.28, 3)
        foot = horizon + h * 0.03
        for dx in (-w, 0, w):                                 # (it wraps round the seam)
            x = xx - (cx + dx)
            f = np.clip((yy - top) / (foot - top), 0, 1)      # 0 at the top, 1 at the foot
            # wider downward; ledges of three sizes, none of them regular; a flat, broken top
            width = half * (0.55 + 0.6 * f ** 0.7 + 0.07 * np.sin(yy * 0.23 + ph[0]) + 0.05 * np.sin(yy * 0.61 + ph[1])
                            + 0.04 * np.sign(np.sin(yy * 0.09 + ph[2])))
            inside = (np.abs(x) < width) & (yy >= top) & (yy <= foot)
            side = np.clip(0.5 + x / (2 * np.maximum(width, 1)), 0, 1)        # lit on one side (the sun's)
            beds = 0.97 + 0.03 * np.sin(yy * 1.3 + k * 1.7) * np.sin(yy * 0.37 + k)
            col = (shade[None, None] * (1 - side[..., None]) + lit[None, None] * side[..., None]) * beds[..., None]
            col = col * near + air[None, None] * (1 - near)   # the far ones go into the air
            fade = np.clip((yy - (horizon - h * 0.035)) / (h * 0.05), 0, 1)[..., None]   # feet into the Mist
            col = col * (1 - fade) + img * fade
            img = np.where(inside[..., None], col, img)
    for k in range(9):                                        # banks lying on the sea
        cx, cy = rng.uniform(0, w), horizon + h * rng.uniform(-0.012, 0.03)
        rx, ry = w * rng.uniform(0.04, 0.11), h * rng.uniform(0.006, 0.014)
        for dx in (-w, 0, w):
            d = ((xx - cx - dx) / rx) ** 2 + ((yy - cy) / ry) ** 2
            a_ = np.clip(1 - d, 0, 1)[..., None] ** 1.5 * 0.7
            img = img * (1 - a_) + np.array([238.0, 235, 242]) * a_
    Image.fromarray(img.round().clip(0, 255).astype(np.uint8), "RGB").save(dst)


def sky(r, rings=24, segs=48):
    """The open sides and the sky: a sphere seen from inside, v = height. On the sky layer it is drawn before
    everything and tested against nothing, so it stands behind the cliffs although they reach further out."""
    verts, uvs, tris = [], [], []
    for i in range(rings + 1):
        el = -math.pi / 2 + math.pi * i / rings
        for s in range(segs + 1):
            th = 2 * math.pi * s / segs
            verts.append([r * math.cos(el) * math.cos(th), r * math.sin(el), r * math.cos(el) * math.sin(th)])
            uvs.append([s / segs, 0.004 + 0.992 * i / rings])
    n = segs + 1                                              # (a seam column: u runs 0 to 1 once round)
    for i in range(rings):
        for s in range(segs):
            a, b = i * n + s, i * n + s + 1
            tris += [(a, b, b + n), (a, b + n, a + n)]
    g = V.group(verts, uvs, V.facing(verts, tris, lambda c: -c), T_SKY, lambda v: -v / (np.linalg.norm(v) or 1))
    g["name"] = "Group_8"
    return g


def preview():
    out = sh([BLENDER, "-b", "-P", VILLAGE / "battle_preview.py", "--", PROJECT, OUT])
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scale", type=float, default=4.8)      # field units -> battle units
    ap.add_argument("--exposure", type=float, default=1.0)
    ap.add_argument("--rebake", action="store_true")
    ap.add_argument("--preview", action="store_true")
    a = ap.parse_args()

    fork()
    strip_donor_map()
    bake(a.rebake)
    meta = json.loads((OUT / "scene.json").read_text(encoding="utf-8"))
    (cx, cz), s = meta["centre"], a.scale

    print("textures:")
    kw = dict(exposure=a.exposure, contrast=0.12, violet=0.25)
    texture("floor", PROJECT / f"{T_FLOOR}.png", **kw)
    texture("rock", PROJECT / f"{T_ROCK}.png", **kw)
    texture("props", PROJECT / f"{T_PROPS}.png", **kw)
    panorama(PROJECT / f"{T_SKY}.png")

    data = json.loads((OUT / "arena.json").read_text(encoding="utf-8"))
    groups = [sky(SKY_R)]                                    # first: behind everything
    groups += V.groups_for(data["floor"], "Group_2", T_FLOOR, cx, cz, s)
    dropped = 0
    for part, tex in (("rock", T_ROCK), ("props", T_PROPS)):
        drop = V.under_floor(data[part], data["floor"])
        dropped += int(drop.sum())
        groups += V.groups_for(data[part], "Group_0", tex, cx, cz, s, drop=drop, floor_clamp=True)
    print(f"  left out {dropped} triangles under the floor's level (the gorge's hanging faces among them)")

    problems = fbx.validate_groups(groups)
    if problems:
        raise SystemExit("map problems:\n  " + "\n  ".join(problems))
    text, ngeo = fbx.emit_fbx(groups)
    (PROJECT / f"{BBG}.fbx").write_text(text, encoding="utf-8", newline="\n")
    allv = np.vstack([np.asarray(g["verts"]) for g in groups[1:]])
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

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
sys.path.insert(0, str(HERE))
import look  # noqa: E402  (the rooms' finish: its cloud and its noise)

_spec = importlib.util.spec_from_file_location("village_battle_arena", VILLAGE / "battle_arena.py")
V = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(V)                     # (its own imports: finish, run.BLENDER; main() does not run)
sh, BLENDER = V.sh, V.BLENDER

OUT = STUDY / "out" / "stormroc_battle"
PROJECT = OUT / "project"
TOML = STUDY / "HG_STORMROC" / "battle.toml"
DONOR_BBG, DONOR_SCENE = "BBG_B013", "FR_R005"
BBG, SCENE_ID, SCENE_NAME = "BBG_B320", 31720, "HG_STORMROC"
T_FLOOR, T_ROCK, T_PROPS, T_SKY, T_BACK = (f"image{i}" for i in range(5))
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
        # (``--finer 1``: the rooms' floors are drawn on a grid three times as fine since the seventh pass, for their joints; a battle
        # map cannot spend the triangles, and its texture is baked from the same surfaces)
        last = sh([BLENDER, "-b", "--factory-startup", "-P", HERE / "roost.py", "--", "--battle", "1", "--finer", "1"]).strip().splitlines()
        print("  " + next((ln for ln in last if ln.startswith("battle scene")), last[-1]))
        rebake = True
    if rebake or not (OUT / "arena.json").is_file():
        log = sh([BLENDER, "-b", blend, "-P", HERE / "battle_bake.py", "--", "--out", OUT])
        (OUT / "bake.log").write_text(log, encoding="utf-8")


def texture(name, dst, lift=0.0, **kw):
    """`lift`: the least light a texel keeps (linear), in the shade's colour. Where a face is buried in another
    piece or a sheet's baked side faces the ground, the bake is black: the field camera never saw those texels,
    the battle's cameras do (a black seam down a cliff, black boards under the great nest)."""
    lin = V.fill_gutter(np.load(OUT / f"bake_{name}.npy").clip(0, None))
    if lift:
        short = np.clip(1.0 - (lin @ V.LUMA) / lift, 0, 1)[..., None]
        lin = lin + short * lift * np.array([0.85, 0.85, 1.15])
    img = V.grade(lin, **kw)
    Image.fromarray((img * 255 + 0.5).astype(np.uint8), "RGB").save(dst)
    print(f"  {dst.name}: {name}, {lin.shape[1]}x{lin.shape[0]}, mean {img.mean():.2f}, "
          f"over 250: {(img.max(-1) > 250 / 255).mean() * 100:.1f}%")


DEEP, BODY, TOP = np.array([142.0, 144, 173]), np.array([190.0, 187, 208]), np.array([234.0, 231, 239])      # the Mist's hollows, its body, a sunlit head


def cloud_sea(img, seed, drop=1.4, down=42.0, haze=5.0):
    """The Mist below eye level, painted as the rooms' finish paints it since the seventh pass (look.py, ``billow``): heads ``drop``
    times their own width below the eye, lit from the sun's side; into the haze over the last ``haze`` degrees under the
    horizon. No further ``down`` than the arena's own floor lets anybody see."""
    h, w = img.shape[:2]
    rows = np.arange(h // 2, h // 2 + int(h * down / 180.0))
    el = (rows + 0.5 - h / 2) / h * np.pi                     # how far down one looks
    th = 2 * np.pi * (np.arange(w // 2) + 0.5) / (w // 2)     # (every second pixel across: the sea is soft)
    far = (drop / np.tan(np.maximum(el, 0.004)))[:, None]
    x, n = 40.0 + far * np.cos(th)[None, :], 40.0 + far * np.sin(th)[None, :]
    foot = np.broadcast_to(np.hypot(far, drop) * (2 * np.pi / w) / np.sqrt(np.maximum(np.sin(el), 0.02))[:, None], x.shape)
    c = look.billow(x, n, foot, seed=seed % 97)
    d = np.maximum(0.05, 1.5 * foot)
    rise = (look.billow(x + 0.88 * d, n + 0.48 * d, foot, 3, seed % 97) - look.billow(x - 0.88 * d, n - 0.48 * d, foot, 3, seed % 97)) / (2 * d)
    k = np.tanh((look.SLOPE * rise + 0.7 * (look.noise(x * 0.33, n * 0.33, 2, 91) - 0.5) + 0.7 * look.HOLLOW * (c - 0.6)) * 1.2)
    k = look.ndimage.gaussian_filter(k, (1.0, 0.6))[..., None]
    v = np.where(k > 0, BODY + k * (TOP - BODY), BODY - k * (DEEP - BODY))
    v = np.stack([look._to(v[..., q], w, len(rows)) for q in range(3)], -1)
    q = np.clip(np.degrees(el) / haze, 0, 1)
    q = q * q * (3 - 2 * q) * np.clip((down - np.degrees(el)) / 6.0, 0, 1)
    img[rows] = img[rows] * (1 - q[:, None, None]) + v * q[:, None, None]
    return img


def rock_column(img, rng, cx, top, foot, half, near, fade_at, fade_over, lean=0.0):
    """One mass of a far crag: it leans, its two sides step in and out where the beds are hard and soft, each in its own way, it is
    wider at the foot, its top broke off aslant; lit on the sun's side, its edge soft, its foot lost in the Mist."""
    h, w = img.shape[:2]
    y0, y1 = max(0, int(top) - 4), min(h, int(foot) + 1)
    pad = int(half * 2.4) + 6
    yy = np.arange(y0, y1)
    size = foot - top
    f = np.clip((yy - top) / size, 0, 1)
    s = float(rng.uniform(0, 900.0))
    zero = np.zeros(len(yy))
    bed = np.floor(f * 9.0 + 1.6 * look.noise(f * 6.0 + s, zero, 2, 5))      # which bed a row lies in: no two of one thickness

    def side(q):
        big = look.noise(f * 2.6 + s + q, zero + q, 3, 11) - 0.5
        step = look.noise(bed * 0.91 + s + q, zero + 3.1 * q, 1, 23) - 0.5
        fine = look.noise(f * 24.0 + s, zero + 7.7 * q, 2, 29) - 0.5
        return np.maximum(0.12, 0.5 + 0.45 * f ** 1.7 + 0.46 * big + 0.30 * step + 0.10 * fine) * half
    L, R = side(1.7), side(8.3)
    mid = lean * half * (1 - f) + 0.5 * half * (look.noise(f * 2.0 + s, zero + 5.0, 2, 37) - 0.5)
    px = np.arange(-pad, pad + 1)
    slant = float(rng.uniform(0.05, 0.15)) * (1 if rng.uniform() < 0.5 else -1)
    crown = top + size * (0.07 + slant * np.clip(px / half, -1.2, 1.2) * 0.5 + 0.13 * (look.noise(px / half * 1.7 + s, np.zeros(len(px)), 3, 31) - 0.35))
    X = px[None, :] - mid[:, None]
    e = 0.9
    a = np.clip((X + L[:, None]) / e + 0.5, 0, 1) * np.clip((R[:, None] - X) / e + 0.5, 0, 1) * np.clip((yy[:, None] - crown[None, :]) / e + 0.5, 0, 1)
    at = np.clip((X + L[:, None]) / np.maximum(L + R, 1)[:, None], 0, 1)
    air, lit, shade = np.array([172.0, 171, 195]), np.array([216.0, 212, 217]), np.array([146.0, 146, 177])
    q = np.clip((at - 0.45 + 0.7 * (look.noise(X / half * 1.6 + s, f[:, None] * 6.0, 3, 41) - 0.5) + 0.35 * (look.noise(bed * 1.3 + s, zero, 1, 43) - 0.5)[:, None]) / 0.3, 0, 1)
    joint = np.concatenate([[0.0], (np.diff(bed) > 0) * 1.0])      # the dark line under a bed
    joint = np.clip(look.ndimage.gaussian_filter1d(joint, 0.7) * 1.8, 0, 1)[:, None] * np.clip(look.noise(X / half * 1.3 + s, bed[:, None] * 2.3, 2, 47) * 2.2 - 0.5, 0, 1)
    col = (shade[None, None] * (1 - q[..., None]) + lit[None, None] * q[..., None]) * (1.0 + 0.09 * (look.noise(bed * 0.7 + s, zero, 1, 53) - 0.5)[:, None] - 0.16 * joint)[..., None]
    col = col * near + air[None, None] * (1 - near)
    a = a * (1 - np.clip((yy - fade_at) / fade_over, 0, 1))[:, None]
    cols = (px + int(round(cx))) % w                          # (it wraps round the seam)
    img[np.ix_(yy, cols)] = img[np.ix_(yy, cols)] * (1 - a[..., None]) + col * a[..., None]


def crag(img, rng, cx, top, foot, half, near, fade_at, fade_over):
    """One far pinnacle of the bedded rock the cliffs here are: a mass with one or two broken shoulders leaning on it. (It was a ruled
    taper with even stripes: on the screen, six times as large as in the picture, a stepped tower.)"""
    turn = 1.0 if rng.uniform() < 0.5 else -1.0
    size = foot - top
    for at, tall, wide, lean in ((0.95, rng.uniform(0.42, 0.62), 0.8, -0.5), (0.0, 1.0, 1.0, rng.uniform(-0.25, 0.25)), (-0.8, rng.uniform(0.22, 0.42), 0.85, 0.5)):
        rock_column(img, rng, cx + turn * half * at, foot - size * tall, foot, half * wide, near, fade_at, fade_over, turn * lean)


def panorama(dst, w=4096, h=2048, seed=31720, count=13, tall=1.0, wide=1.0):
    """The sky layer's picture, all the way round (u = compass direction, v = height; the image's bottom row is
    straight down): the SKY ramp, the Mist below it as a sea of cloud, and standing out of it the country the campaign is
    set in -- far pinnacles in the air's colour, their feet lost in the Mist, and long low banks lying on the sea. The fight's
    own camera (the Griffin's) sweeps the open sides first: with the ramp alone that was a blank sky. (4096 wide: the camera
    takes in 39 degrees, so a pixel of this is three of the screen's.)"""
    rng = np.random.default_rng(seed)
    t = np.linspace(1.0, 0.0, h)                              # row 0 = overhead
    ts = [s_[0] for s_ in SKY]
    img = np.stack([np.interp(t, ts, [s_[1][c] for s_ in SKY]) for c in range(3)], -1)[:, None, :].repeat(w, 1)
    img = cloud_sea(img, seed)
    horizon = h * 0.5
    for k in range(count):
        cx = rng.uniform(0, w)
        near = rng.uniform(0.25, 1.0)                         # 1 = nearest: taller, wider, more contrast
        top = horizon - h * rng.uniform(0.03, 0.085) * (0.5 + near) * tall      # (twice this, they stood over the arena
        half = w * rng.uniform(0.004, 0.008) * (0.5 + near) * wide      #  like bottles on a shelf)
        rng.uniform(0, 6.28, 3)
        crag(img, np.random.default_rng([seed, k]), cx, top, horizon + h * 0.03, half, near, horizon - h * 0.02, h * 0.045)
    yy, xx = np.arange(h)[:, None], np.arange(w)[None, :]
    for k in range(9):                                        # banks lying on the sea
        cx, cy = rng.uniform(0, w), horizon + h * rng.uniform(-0.012, 0.03)
        rx, ry = w * rng.uniform(0.04, 0.11), h * rng.uniform(0.006, 0.014)
        for dx in (-w, 0, w):
            d = ((xx - cx - dx) / rx) ** 2 + ((yy - cy) / ry) ** 2
            a_ = np.clip(1 - d, 0, 1)[..., None] ** 1.5 * 0.5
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


def backing(rock, cx, cz, s, r_field=2000.0, bins=72, low=250.0):
    """Rock in shade behind the cliffs. The art scene's cliffs are open shells, built for a camera that looks
    down on them: nothing under a shelf, nothing behind a face, gaps where two faces meet. From the battle's
    eye-level cameras those were windows onto the sky at the cliffs' feet, and wherever a face was seen from
    behind (the engine draws no back faces) the sky again. This is a wall on the circle the scene is cut at,
    facing in, only where cliffs stand and never as high as they do (0.8 of the lowest of three neighbouring
    directions), so it shows through the openings and nowhere else: every one of them now ends on dark rock."""
    P = np.asarray(rock["pos"], float)
    az = np.arctan2(P[:, 1] - cz, P[:, 0] - cx)
    far = np.hypot(P[:, 0] - cx, P[:, 1] - cz) > 900.0
    b = ((az + math.pi) / (2 * math.pi) * bins).astype(int) % bins
    top = np.zeros(bins)
    np.maximum.at(top, b[far], P[far, 2])
    h = 0.8 * np.minimum(np.minimum(np.roll(top, 1), top), np.roll(top, -1))
    verts, uvs, tris = [], [], []
    for k in range(bins):
        k2 = (k + 1) % bins
        if h[k] < low or h[k2] < low:
            continue
        i = len(verts)
        for kk in (k, k2):
            th = -math.pi + 2 * math.pi * (kk + 0.5) / bins
            x, z = r_field * math.cos(th) * s, r_field * math.sin(th) * s
            verts += [[x, 0.0, z], [x, h[kk] * s, z]]
            uvs += [[0.5, 0.05], [0.5, 0.95]]
        tris += [(i, i + 1, i + 3), (i, i + 3, i + 2)]
    if not tris:
        return None
    return V.group(verts, uvs, V.facing(verts, tris, lambda c: np.array([-c[0], 0.0, -c[2]])), T_BACK,
                   lambda v: -np.array([v[0], 0.0, v[2]]) / (math.hypot(v[0], v[2]) or 1))


def two_sided(groups):
    """Cloth, feathers and the nests' timbers are single sheets: each triangle again, wound the other way."""
    for g in groups:
        for sm in g["submeshes"]:
            sm["tris"] = sm["tris"] + [[t[0], t[2], t[1]] for t in sm["tris"]]
    return groups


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
    # (the floor under the cliffs' feet bakes black, covered by the wall; the simplified wall does not cover all
    # of it, and it showed as black flecks along every foot. Lifted to the floor's own shade; the claw scores stay dark)
    texture("floor", PROJECT / f"{T_FLOOR}.png", lift=0.09, **kw)
    texture("rock", PROJECT / f"{T_ROCK}.png", lift=0.035, **kw)
    texture("props", PROJECT / f"{T_PROPS}.png", lift=0.03, **kw)
    panorama(PROJECT / f"{T_SKY}.png")

    data = json.loads((OUT / "arena.json").read_text(encoding="utf-8"))
    groups = [sky(SKY_R)]                                    # first: behind everything
    groups += V.groups_for(data["floor"], "Group_2", T_FLOOR, cx, cz, s)
    dropped = 0
    for part, tex in (("rock", T_ROCK), ("props", T_PROPS)):
        drop = V.under_floor(data[part], data["floor"])
        dropped += int(drop.sum())
        gs = V.groups_for(data[part], "Group_0", tex, cx, cz, s, drop=drop, floor_clamp=True)
        groups += two_sided(gs) if part == "props" else gs
    print(f"  left out {dropped} triangles under the floor's level (the gorge's hanging faces among them)")

    back = backing(data["rock"], cx, cz, s)
    if back:
        # the cliffs' own shade, darker toward the foot (v runs up the wall)
        V.ramp([(0.0, (74, 72, 96)), (1.0, (112, 110, 134))], upward=True).save(PROJECT / f"{T_BACK}.png")
        groups.append(back)
        print(f"  backing: {len(back['submeshes'][0]['tris'])} triangles behind the cliffs")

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

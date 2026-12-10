#!/usr/bin/env python3
"""Run Black Lantern Village's art-pass tools on THIS campaign's rooms.

    py studies/aerie-campaign/artpass/art.py occlusion --room cloister --tag blockout --inset 80
    py studies/aerie-campaign/artpass/art.py render    --room cloister [--tag art] [--spp 160] [-- any option the scene reads]
    py studies/aerie-campaign/artpass/art.py finish    --room cloister [--tag art] [any option of the village finish]
    py studies/aerie-campaign/artpass/art.py check     --room cloister [--tag art]
    py studies/aerie-campaign/artpass/art.py kitcheck  --room cloister [--against <git rev> | --kit <a kit .py>]
    py studies/aerie-campaign/artpass/art.py seams     --room flagstair [--tag art]
    py studies/aerie-campaign/artpass/art.py mist      --room flagstair [--tag art] --below -1080 [--back 16]

The tools are ../../village-cave-campaign/artpass/ (finish.py, occlusion.py; slices.py and lib.py as libraries), unchanged.
They know a campaign only through ``import rooms``; this loads OUR rooms.py as that module first (blockout/hm.py), so
every path they read or write is this campaign's: out/<key>/, the HG_* member folders, plans/.

    occlusion   the occlusion audit on a render's own depth and index passes -> out/<key>/occlusion_<tag>.png
    render      Blender builds artpass/<key>.py (this folder) and renders it -> out/<key>/render_<tag>.npz ...
                Fails when the scene did not write a fresh render (Blender exits 0 when the script raises).
    finish      the paint-over and the cut -> HG_<NAME>/art/plate.png + front pieces, out/<key>/flat_<tag>.png
    check       the picture against the room's paint brief (studies/field-painting/check.py)
    kitcheck    does this room still build the same with kit.py as it stands as with an earlier kit? Two test renders
                on the CPU (which repeats itself exactly; the graphics card does not), compared pass for pass. Exit 1
                when they differ. Run it for every finished room before committing a change to a builder it uses.
    seams       does a render show the world behind the scene anywhere? A cliff is a sheet and a floor is another; where
                two meet a sight line can pass between them, and the picture has a pale blue sliver there. Counts the
                render's background pixels and says where they are. Exit 1 when there is one.
    mist        the Mist as the reviews measure it, in the finished picture: its median, its lightest and darkest
                twentieth, its lightest pixel, and on how much of it blue is the largest channel; over all of it and
                again ``--back`` picture pixels (16 = four game pixels) back from every silhouette. The Mist's pixels are
                those whose surface lies below ``--below`` (a world height just under ``kit.mist_fade``'s z_mist).

After ``finish``: ``py studies/aerie-campaign/blockout/run.py --room <key> --only rewire,build,lint,probe`` places the new
layers and proves the field builds, exactly as for a blockout.

A scene of this campaign (artpass/<key>.py) starts:

    import sys
    from pathlib import Path
    HERE = Path(__file__).resolve().parent
    sys.path.insert(0, str(HERE.parent / "blockout"))
    import hm
    RM = hm.use_our_rooms()            # our rooms.py is ``rooms``; the village's blockout folder is importable
    import bl_block as BB              # the Stage
    sys.path.insert(0, str(HERE))
    import kit as K                    # THIS campaign's builders (kit.py here; never name it lib.py: the village's is ``lib``)
    A = K.A                            # the village's art-pass library (kit.py loads it), B = A.load_vivi("bl_lib")
"""
import os
import runpy
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
VILLAGE_ART = HERE.parents[1] / "village-cave-campaign" / "artpass"
sys.path.insert(0, str(HERE.parent / "blockout"))
import hm  # noqa: E402

TOOLS = ("occlusion", "finish")
BLENDER = (os.environ.get("BLENDER") or shutil.which("blender")
           or r"C:/Program Files/Blender Foundation/Blender 5.1/blender.exe")


def opt(argv, name, default=None):
    return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else default


def render(argv):
    RM = hm.use_our_rooms()
    key = opt(argv, "--room")
    if key not in RM.ROOMS:
        raise SystemExit(f"render: --room must be one of {', '.join(RM.ORDER)}")
    room = RM.Room(key)
    scene = HERE / f"{key}.py"
    if not scene.is_file():
        raise SystemExit(f"render: no scene {scene}")
    tag = opt(argv, "--tag", "art")
    rest = [a for i, a in enumerate(argv) if a not in ("--room", "--tag", "--") and (i == 0 or argv[i - 1] not in ("--room", "--tag"))]
    if "--spp" not in rest:
        rest += ["--spp", "160"]
    if "--save_blend" not in rest:
        rest += ["--save_blend", "0"]
    cmd = [BLENDER, "-b", "--factory-startup", "-P", str(scene), "--", "--tag", tag, *rest]
    print("$", " ".join(cmd), flush=True)
    t0 = time.time()
    p = subprocess.run(cmd, text=True, capture_output=True)
    out = (p.stdout or "") + (p.stderr or "")
    room.out.mkdir(parents=True, exist_ok=True)
    (room.out / f"blender_{tag}.log").write_text(out, encoding="utf-8")
    npz = room.out / f"render_{tag}.npz"
    fresh = npz.is_file() and npz.stat().st_mtime >= t0
    if p.returncode != 0 or "Traceback (most recent call last)" in out or not fresh:
        tail = "\n".join([l for l in out.splitlines() if l.strip()][-30:])
        print(tail)
        raise SystemExit(f"!! {key}: the scene did not write a fresh {npz.name} (Blender exit {p.returncode}); "
                         f"see out/{key}/blender_{tag}.log")
    print(f"rendered {npz}  ({time.time() - t0:.0f} s)")


def kitcheck(argv):
    """Does room --room build the same with kit.py as it stands as with another kit: the one at --against <git rev>
    (default HEAD, so: do my uncommitted kit edits change this finished room?) or the file --kit <path>.

    The scene is rendered twice through with_kit.py, at test quality (--spp 32 --res 50 unless given) on the CPU, which
    repeats itself bit for bit (the graphics card differs from itself by a few levels on a few dozen pixels), and the
    two renders' colour, piece-index and depth passes are compared. The test renders are deleted; the room's art is
    never touched (their tags are kitother and kitnow). Exit 0 when every pass is identical, 1 when one differs, 2 when
    the other kit cannot build the scene at all (it is older than a builder the scene calls: pick a later rev).

    Read the answer as a yes or a no. Proven both ways on the Cloister (2026-12-09): against the kit its art was made
    with (4a639782) every pass was identical on all 1,474,560 pixels; against a copy of the kit with one jar colour
    two levels bluer the colour pass differed on all but 124 of them, so the count is not the size of the change."""
    import numpy as np
    RM = hm.use_our_rooms()
    key = opt(argv, "--room")
    if key not in RM.ROOMS:
        raise SystemExit(f"kitcheck: --room must be one of {', '.join(RM.ORDER)}")
    room = RM.Room(key)
    scene = HERE / f"{key}.py"
    if not scene.is_file():
        raise SystemExit(f"kitcheck: no scene {scene}")
    rev, given = opt(argv, "--against", "HEAD"), opt(argv, "--kit")
    if given:
        text, what = Path(given).read_bytes(), str(given)
    else:
        rel = (HERE / "kit.py").relative_to(ROOT).as_posix()
        g = subprocess.run(["git", "-C", str(ROOT), "show", f"{rev}:{rel}"], capture_output=True)
        if g.returncode != 0:
            raise SystemExit(f"kitcheck: git has no {rel} at {rev}: {g.stderr.decode(errors='replace').strip()}")
        text, what = g.stdout, f"kit.py at {rev}"
    other = HERE / "_kit_other.py"                       # in this folder, so the kit's own paths are the same
    other.write_bytes(text)
    room.out.mkdir(parents=True, exist_ok=True)
    got = {}
    try:
        for tag, kit in (("kitother", other), ("kitnow", HERE / "kit.py")):
            cmd = [BLENDER, "-b", "--factory-startup", "-P", str(HERE / "with_kit.py"), "--", "--tag", tag,
                   "--spp", opt(argv, "--spp", "32"), "--res", opt(argv, "--res", "50"), "--device", "CPU", "--save_blend", "0"]
            t0 = time.time()
            p = subprocess.run(cmd, text=True, capture_output=True, env=dict(os.environ, HG_KIT=str(kit), HG_SCENE=str(scene)))
            out = (p.stdout or "") + (p.stderr or "")
            npz = room.out / f"render_{tag}.npz"
            if p.returncode != 0 or "Traceback (most recent call last)" in out or not (npz.is_file() and npz.stat().st_mtime >= t0):
                print("\n".join([l for l in out.splitlines() if l.strip()][-25:]))
                side = what if tag == "kitother" else "kit.py as it stands"
                print(f"!! kitcheck {key}: {side} did not render the scene (Blender exit {p.returncode})")
                raise SystemExit(2)
            if f"KIT IN USE: {kit}" not in out:
                raise SystemExit(f"!! kitcheck {key}: the {tag} render did not load {kit}")
            with np.load(npz) as z:                      # closed before the clean-up below deletes the file
                got[tag] = {k: np.array(z[k]) for k in z.files}
            print(f"  {tag}: {kit.name} rendered in {time.time() - t0:.0f} s", flush=True)
    finally:
        other.unlink(missing_ok=True)
        for tag in ("kitother", "kitnow"):
            for f in room.out.glob(f"*_{tag}.*"):
                f.unlink()
    a, b = got["kitother"], got["kitnow"]
    same = True
    for k in sorted(a):
        if a[k].shape != b[k].shape:
            print(f"  {k}: shapes differ {a[k].shape} / {b[k].shape}")
            same = False
            continue
        d = np.abs(a[k].astype(np.float64) - b[k].astype(np.float64))
        px = d.reshape(d.shape[0], d.shape[1], -1).max(-1) > 0
        n = int(px.sum())
        where = ""
        if n:
            rows, cols = np.nonzero(px)
            where = f"; in columns {cols.min()}-{cols.max()}, rows {rows.min()}-{rows.max()} of {d.shape[1]} x {d.shape[0]}"
            same = False
        print(f"  {k}: largest difference {d.max():.6g} on {n} of {px.size} pixels{where}")
    print(f"kitcheck {key}: {'THE SAME' if same else 'DIFFERENT'} with kit.py as it stands as with {what}")
    raise SystemExit(0 if same else 1)


def check(argv):
    RM = hm.use_our_rooms()
    room = RM.Room(opt(argv, "--room"))
    tag = opt(argv, "--tag", "art")
    cmd = [sys.executable, str(ROOT / "studies" / "field-painting" / "check.py"), str(room.out / f"flat_{tag}.png"),
           str(room.toml), "--brief", str(room.out / "paint_brief")]
    print("$", " ".join(cmd), flush=True)
    raise SystemExit(subprocess.run(cmd).returncode)


def _depth(room, tag):
    """A render's depth pass in world units along the camera's axis (NaN where the render shows no surface), and the
    room's camera (out/<key>/cam.json)."""
    import json
    import numpy as np
    cam = json.loads((room.out / "cam.json").read_text(encoding="utf-8"))
    z = np.asarray(np.load(room.out / f"render_{tag}.npz")["depth"], float)
    return np.where(np.isfinite(z) & (z < 1e8), z / cam["scale"], np.nan), cam


def seams(argv):
    """Where a render shows the world behind the scene. Found on the Flag Stair, whose land is nine cliffs and ten floors:
    its first renders had a dozen slivers of sky, none wider than a game pixel and all of them plain in the picture."""
    import numpy as np
    RM = hm.use_our_rooms()
    room = RM.Room(opt(argv, "--room"))
    tag = opt(argv, "--tag", "art")
    z, cam = _depth(room, tag)
    hole = np.isnan(z)
    H, W = hole.shape
    gw, gh = cam["range"]
    n = int(hole.sum())
    print(f"{room.key} ({tag}): {n} of {hole.size} render pixels show no surface")
    if n:
        ys, xs = np.nonzero(hole)
        tiles = {}
        for x, y in zip(xs * gw // W // 8, ys * gh // H // 8):
            tiles[(int(x), int(y))] = tiles.get((int(x), int(y)), 0) + 1
        for (tx, ty), c in sorted(tiles.items(), key=lambda kv: -kv[1])[:20]:
            print(f"  {c:6d} px in game pixels x {tx * 8}-{tx * 8 + 8}, y {ty * 8}-{ty * 8 + 8}")
        print("  a floor should lap the lip of the face below it and run on under the foot of the face above it; two faces\n"
              "  that meet should cross (kit.cliff draws each end of its line in, and may stop the far end 27 short)")
    raise SystemExit(1 if n else 0)


def mist(argv):
    """The Mist's colour in the finished picture, measured the reviews' way (see the header)."""
    import numpy as np
    from PIL import Image
    RM = hm.use_our_rooms()
    room = RM.Room(opt(argv, "--room"))
    tag = opt(argv, "--tag", "art")
    below = float(opt(argv, "--below"))
    back = int(opt(argv, "--back", "16"))
    z, cam = _depth(room, tag)
    H, W = z.shape
    b = cam["blender"]
    v = (cam["range"][1] / 2.0 - (np.arange(H)[:, None] + 0.5) * cam["range"][1] / H) / (cam["proj"] * cam["k"])
    r = ((np.arange(W)[None, :] + 0.5) * cam["range"][0] / W - cam["range"][0] / 2.0) / cam["proj"]
    up = b["location"][2] / cam["scale"] + z * (b["forward"][2] + r * b["right"][2] + v * b["vertical"][2])
    m = np.nan_to_num(up, nan=1e9) < below
    im = np.asarray(Image.open(room.out / f"flat_{tag}.png").convert("RGB")).astype(float)
    if m.shape != im.shape[:2]:
        m = np.asarray(Image.fromarray(m.astype(np.uint8) * 255).resize((im.shape[1], im.shape[0]), Image.NEAREST)) > 127
    inner = m.copy()
    for _ in range(back):                                   # erode: a pixel stays while all four neighbours are the Mist
        e = inner.copy()
        e[1:, :] &= inner[:-1, :]; e[:-1, :] &= inner[1:, :]; e[:, 1:] &= inner[:, :-1]; e[:, :-1] &= inner[:, 1:]
        e[0, :] = e[-1, :] = False; e[:, 0] = e[:, -1] = False
        inner = e

    def hx(c):
        return "%02x%02x%02x" % tuple(int(round(float(x))) for x in c)
    print(f"{room.key} ({tag}): the Mist = what lies below {below:g}")
    for name, mm in (("all of it", m), (f"{back} px back from every silhouette", inner)):
        a = im[mm]
        if not len(a):
            print(f"  {name}: none")
            continue
        lum = a @ np.array([0.2126, 0.7152, 0.0722])
        blue = 100.0 * np.mean((a[:, 2] >= a[:, 0]) & (a[:, 2] >= a[:, 1]))
        red = 100.0 * np.mean((a[:, 0] > a[:, 2]) & (a[:, 0] >= a[:, 1]))
        print(f"  {name}: {len(a)} px, {100.0 * len(a) / mm.size:.2f}% of the picture")
        print(f"    median hex {hx(np.median(a, 0))}   lightest twentieth hex {hx(a[lum >= np.percentile(lum, 95)].mean(0))}   "
              f"darkest twentieth hex {hx(a[lum <= np.percentile(lum, 5)].mean(0))}   lightest pixel hex {hx(a[np.argmax(lum)])}")
        print(f"    blue the largest channel on {blue:.1f}%, red the largest on {red:.1f}%")


if __name__ == "__main__":
    OURS = {"render": render, "check": check, "kitcheck": kitcheck, "seams": seams, "mist": mist}
    if len(sys.argv) < 2 or sys.argv[1] not in TOOLS + tuple(OURS):
        raise SystemExit(f"usage: art.py {{{'|'.join(TOOLS + tuple(OURS))}}} --room <key> [options]")
    tool = sys.argv.pop(1)
    if tool in OURS:
        OURS[tool](sys.argv[1:])
    else:
        hm.use_our_rooms()
        sys.argv[0] = str(VILLAGE_ART / f"{tool}.py")
        runpy.run_path(str(VILLAGE_ART / f"{tool}.py"), run_name="__main__")

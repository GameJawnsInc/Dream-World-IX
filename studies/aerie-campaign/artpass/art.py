#!/usr/bin/env python3
"""Run Black Lantern Village's art-pass tools on THIS campaign's rooms.

    py studies/aerie-campaign/artpass/art.py occlusion --room cloister --tag blockout --inset 80
    py studies/aerie-campaign/artpass/art.py render    --room cloister [--tag art] [--spp 160] [-- any option the scene reads]
    py studies/aerie-campaign/artpass/art.py finish    --room cloister [--tag art] [any option of the village finish]
    py studies/aerie-campaign/artpass/art.py check     --room cloister [--tag art]
    py studies/aerie-campaign/artpass/art.py kitcheck  --room cloister [--against <git rev> | --kit <a kit .py>]
    py studies/aerie-campaign/artpass/art.py seams     --room flagstair [--tag art]
    py studies/aerie-campaign/artpass/art.py mist      --room flagstair [--tag art] --below -1080 [--back 16]
    py studies/aerie-campaign/artpass/art.py shaft     --room rainhall [--tag art] [--gain 1.0]      (after finish, before rewire)
    py studies/aerie-campaign/artpass/art.py dry       --room rainhall [--scale 4] [--npz] [-- any option the scene reads]
    py studies/aerie-campaign/artpass/art.py window    --room ledge [--walk 14] [--at "name:x,n,up; name:x,n,up"] [--margin 10]

The tools are ../../village-cave-campaign/artpass/ (finish.py, occlusion.py; slices.py and lib.py as libraries), unchanged.
They know a campaign only through ``import rooms``; this loads OUR rooms.py as that module first (blockout/hm.py), so
every path they read or write is this campaign's: out/<key>/, the HG_* member folders, plans/.

    occlusion   the occlusion audit on a render's own depth and index passes -> out/<key>/occlusion_<tag>.png
    render      Blender builds artpass/<key>.py (this folder) and renders it -> out/<key>/render_<tag>.npz ...
                Fails when the scene did not write a fresh render (Blender exits 0 when the script raises).
    finish      the paint-over and the cut -> HG_<NAME>/art/plate.png + front pieces, out/<key>/flat_<tag>.png
                ``--look 2`` (all 14 rooms since the seventh pass) makes the picture with look.py in place of the brush
                strokes; its own options are listed there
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
    shaft       a room's SHAFTS OF DAYLIGHT as additive layers, drawn without a render: for each shaft in
                out/<key>/shafts.json (written by the scene: ``kit.shaft_spec``), how much lit air lies between the
                camera and the first surface at every pixel, from the room's camera and the render's own depth ->
                HG_<NAME>/art/light_<name>.png, a row in out/<key>/light_layers.json (so ``rewire`` places it like a
                lamp's layer) and the same light added to out/<key>/flat_<tag>.png (what ``check`` reads). Run it
                after EVERY ``finish`` (finish rewrites the light layers) and before ``rewire``.
    dry         A DRY RUN of the scene with no Blender (dryrun.py: about ten seconds): the kit's builders run for real,
                Blender is a mock, and what they built is drawn flat-lit from the room's camera -> out/<key>/<tag>.png;
                with ``--npz`` also out/<key>/render_<tag>.npz, which ``occlusion``, ``seams`` and ``shaft`` read with
                ``--tag dry``. For the composition, the game's window, holes and hidden walkers BEFORE a render is spent;
                it knows nothing of light.
    window      THE GAME'S WINDOW AS A TABLE, before a scene is composed: the game shows 398 x 224 game pixels of the
                canvas, centred on the walker's feet raised 324 and held inside the canvas. For each arrival, person,
                event zone, marker and door of the plan, and ``--walk`` places spread along the floor, each at the plan's
                own floor height: where the feet are on the canvas and which columns and rows the game shows from there;
                then the rows and columns shown from anywhere on the floor. With ``--at``, for each named world point
                (east, north, up): its place on the canvas, from which of those standing places it is inside the window
                by ``--margin`` game pixels, and from how much of the floor. No render, no Blender: the plan and
                out/<key>/cam.json.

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


def shaft(argv):
    """Each shaft of out/<key>/shafts.json as an additive layer (see the header and ``kit.shaft_spec``).

    A shaft is a prism: its mouth (four points) carried along the way the light travels. A pixel's sight line is
    X(t) = camera + t * (forward + r right + v vertical), t the depth the render's depth pass gives; the lit air on it
    is where it lies inside the prism AND in front of the first surface (t below the render's depth). The glow is
    ``gain`` times that length over ``ref``, with the prism's sides softened over ``edge``, the first ``fade`` from the
    mouth coming up to strength, and faint rays drawn along it (``streak``). Nothing is rendered: change the spec's
    numbers in the scene's shafts.json (or ``--gain``, which scales every shaft) and run this again."""
    import json
    import numpy as np
    from PIL import Image
    from scipy import ndimage
    RM = hm.use_our_rooms()
    room = RM.Room(opt(argv, "--room"))
    tag = opt(argv, "--tag", "art")
    more = float(opt(argv, "--gain", "1.0"))
    specs = json.loads((room.out / "shafts.json").read_text(encoding="utf-8"))
    z, cam = _depth(room, tag)
    H, W = z.shape
    b = cam["blender"]
    loc = np.array(b["location"], float) / cam["scale"]
    Fw, Rt, Vt = (np.array(b[k], float) for k in ("forward", "right", "vertical"))
    gw, gh = cam["range"]
    vv = (gh / 2.0 - (np.arange(H) + 0.5) * gh / H) / (cam["proj"] * cam["k"])
    rr = ((np.arange(W) + 0.5) * gw / W - gw / 2.0) / cam["proj"]
    CW, CH = gw * 4, gh * 4

    def sstep(t):
        t = np.clip(t, 0.0, 1.0)
        return t * t * (3 - 2 * t)

    def pixel(p):                                               # a world point -> (column, row) of the render
        rel = np.asarray(p, float) - loc
        t = rel @ Fw
        return ((rel @ Rt) / t * cam["proj"] + gw / 2.0) * W / gw - 0.5, (gh / 2.0 - (rel @ Vt) / t * cam["proj"] * cam["k"]) * H / gh - 0.5

    lj = room.out / "light_layers.json"
    meta = json.loads(lj.read_text(encoding="utf-8")) if lj.is_file() else {}
    total = np.zeros((CH, CW, 3), np.float32)
    for name, sp in specs.items():
        Q, d, L = np.array(sp["mouth"], float), np.array(sp["dir"], float), float(sp["length"])
        d = d / np.linalg.norm(d)
        edge, fade, ref = float(sp.get("edge", 12.0)), float(sp.get("fade", 60.0)), float(sp.get("ref", 60.0))
        gain, streak, seed = float(sp.get("gain", 0.14)) * more, float(sp.get("streak", 0.0)), int(sp.get("seed", 1))
        cen = Q.mean(0)
        nm = np.cross(Q[1] - Q[0], Q[3] - Q[0])
        nm = nm / np.linalg.norm(nm)
        nm = nm if nm @ d > 0 else -nm                          # the mouth's plane, facing the way the light goes
        planes = []
        for i in range(4):
            n = np.cross(d, Q[(i + 1) % 4] - Q[i])
            n = n / np.linalg.norm(n)
            planes.append((n if n @ (cen - Q[i]) > 0 else -n, Q[i]))
        grow = np.array([cen + (q - cen) * (1.0 + 2.5 * edge / max(np.linalg.norm(q - cen), 1.0)) for q in Q])
        pts = np.array([pixel(p) for p in np.concatenate([grow, grow + d * L])])
        x0, x1 = max(0, int(pts[:, 0].min()) - 8), min(W, int(pts[:, 0].max()) + 9)
        y0, y1 = max(0, int(pts[:, 1].min()) - 8), min(H, int(pts[:, 1].max()) + 9)
        if x1 <= x0 or y1 <= y0:
            print(f"shaft {name}: outside the picture; no layer")
            continue
        D = Fw[None, None, :] + rr[x0:x1][None, :, None] * Rt[None, None, :] + vv[y0:y1][:, None, None] * Vt[None, None, :]
        t0 = np.zeros(D.shape[:2])
        t1 = np.nan_to_num(z[y0:y1, x0:x1], nan=1e9, posinf=1e9)

        def cut(n, c, t0, t1):                                  # keep where n . X(t) + c >= 0
            a = D @ n
            bb = float(loc @ n) + c
            with np.errstate(divide="ignore", invalid="ignore"):
                tc = -bb / a
            t0 = np.where(a > 1e-9, np.maximum(t0, tc), t0)
            t1 = np.where(a < -1e-9, np.minimum(t1, tc), t1)
            return t0, np.where((np.abs(a) <= 1e-9) & (bb < 0), -1.0, t1)
        for n, q0 in planes:
            t0, t1 = cut(n, edge - float(q0 @ n), t0, t1)
        t0, t1 = cut(nm, -float(Q[0] @ nm), t0, t1)                              # from the mouth
        t0, t1 = cut(-d, L + float(cen @ d), t0, t1)                             # to its length
        ok = t1 > t0
        ar = np.random.default_rng(seed)
        e1 = np.cross(d, [0.0, 0.0, 1.0])
        e1 = e1 / np.linalg.norm(e1)
        e2 = np.cross(d, e1)
        ph = ar.uniform(0, 6.283, 4)
        K = 24
        acc = np.zeros(D.shape[:2])
        for k in range(K):
            X = loc[None, None, :] + (t0 + (k + 0.5) / K * (t1 - t0))[..., None] * D
            m = np.ones(D.shape[:2])
            for n, q0 in planes:
                m *= sstep(((X - q0) @ n + edge) / (2.0 * edge))
            m *= sstep(((X - Q[0]) @ nm) / max(float(nm @ d), 1e-6) / max(fade, 1e-6))
            if streak:
                p_, q_ = (X - cen) @ e1, (X - cen) @ e2
                m *= 1.0 + streak * (0.5 * np.sin(p_ / 5.9 + ph[0]) + 0.3 * np.sin(p_ / 2.7 + q_ / 3.7 + ph[1]) + 0.2 * np.sin(q_ / 9.7 + ph[2]))
            acc += m
        val = np.where(ok, acc / K * (t1 - t0) * np.linalg.norm(D, axis=-1), 0.0) * gain / ref
        full = np.zeros((H, W), np.float32)
        full[y0:y1, x0:x1] = val
        full = np.asarray(Image.fromarray(full).resize((CW, CH), Image.BILINEAR))
        full = ndimage.gaussian_filter(full, 1.2)
        colr = np.array(sp["colour"], float)
        glow = np.clip(full[..., None] * colr[None, None, :], 0, 1)
        glow[glow.max(-1) < 1.5 / 255.0] = 0
        lit = glow.max(-1) > 0
        if lit.sum() < 50:
            print(f"shaft {name}: adds nothing to the picture; no layer")
            continue
        ys, xs = np.nonzero(lit)
        bx0, by0 = max(0, (xs.min() - 8) // 4 * 4), max(0, (ys.min() - 8) // 4 * 4)
        bx1, by1 = min(CW, -(-(xs.max() + 9) // 4) * 4), min(CH, -(-(ys.max() + 9) // 4) * 4)
        total += glow
        g8 = glow.max(-1) * 255
        print(f"shaft {name}: {(bx1 - bx0) // 4}x{(by1 - by0) // 4} at [{bx0 // 4}, {by0 // 4}]; it adds at most {g8.max():.0f} levels, "
              f"{np.percentile(g8[lit], 50):.0f} at the median of its {int(lit.sum())} px, {np.percentile(g8[lit], 95):.0f} at the 95th percentile")
        # ONE LAYER HAS ONE DEPTH, and a long shaft passes in front of things at more than one: a strip of canvas columns
        # can be its own layer with its own floor spot (``kit.shaft_spec``'s ``strips``). The strips and the rest add up
        # to the whole shaft, pixel for pixel.
        parts, rest = [], glow.copy()
        for sname, st in (sp.get("strips") or {}).items():
            c0, c1 = (int(round(float(v) * 4)) for v in st["cols"])
            part = np.zeros_like(glow)
            part[:, max(c0, 0):max(c1, 0)] = rest[:, max(c0, 0):max(c1, 0)]
            rest[:, max(c0, 0):max(c1, 0)] = 0
            parts.append((sname, part, st["foot"]))
        parts.append((name, rest, sp.get("foot", [0.0, 0.0])))
        for pname, part, foot in parts:
            plit = part.max(-1) > 0
            if plit.sum() < 50:
                (room.art / f"light_{pname}.png").unlink(missing_ok=True)
                meta.pop(pname, None)
                print(f"  layer {pname}: nothing in it; no layer")
                continue
            ys, xs = np.nonzero(plit)
            px0, py0 = max(0, xs.min() // 4 * 4), max(0, ys.min() // 4 * 4)
            px1, py1 = min(CW, -(-(xs.max() + 1) // 4) * 4), min(CH, -(-(ys.max() + 1) // 4) * 4)
            Image.fromarray((part[py0:py1, px0:px1] * 255 + 0.5).astype(np.uint8), "RGB").save(room.art / f"light_{pname}.png")
            meta[pname] = {"foot": [float(foot[0]), float(foot[1])], "pixels": int(plit.sum()), "position": [int(px0) // 4, int(py0) // 4],
                           "size": [int(px1 - px0) // 4, int(py1 - py0) // 4]}
            print(f"  layer {pname}: {meta[pname]['size'][0]}x{meta[pname]['size'][1]} at {meta[pname]['position']}, at the depth of the floor at "
                  f"({foot[0]:.0f}, {foot[1]:.0f})")
    lj.write_text(json.dumps(meta, indent=1), encoding="utf-8")
    # the flat picture (what ``check`` reads) with the shafts added; ``finish`` writes it afresh, so the plain one is kept
    flat, plain, note = room.out / f"flat_{tag}.png", room.out / f"flat_{tag}_noshaft.png", room.out / "shaft_flat.json"
    done = json.loads(note.read_text(encoding="utf-8")) if note.is_file() else {}
    if not flat.is_file():
        print(f"no {flat.name} (no finish yet): the layers are written, no flat picture")
        return
    if not (plain.is_file() and done.get(tag) == flat.stat().st_mtime_ns):
        shutil.copyfile(flat, plain)                            # this flat is finish's own: keep it
    im = np.asarray(Image.open(plain).convert("RGB")).astype(np.float32) / 255.0
    if im.shape[:2] != total.shape[:2]:                       # a test render's flat picture is smaller than the canvas
        total = np.stack([np.asarray(Image.fromarray(np.ascontiguousarray(total[..., c])).resize((im.shape[1], im.shape[0]), Image.BILINEAR))
                          for c in range(3)], -1)
    Image.fromarray((np.clip(im + total, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").save(flat)
    done[tag] = flat.stat().st_mtime_ns
    note.write_text(json.dumps(done), encoding="utf-8")
    print(f"added to {flat.name} (finish's own is {plain.name})")


def dry(argv):
    """A dry run of the scene without Blender (dryrun.py, in a Python of its own: it replaces ``bpy`` with a mock)."""
    raise SystemExit(subprocess.run([sys.executable, str(HERE / "dryrun.py"), *argv]).returncode)


AIM_UP = 324.0               # FieldMap.charAimHeight: the game's window is centred on the walker's feet raised this much
WINDOW = (398, 224)          # the game's window on the canvas, in game pixels (ARTPASS.md, THE GAME'S WINDOW)


def window_of(cam, x, n, up):
    """The game's window for a walker whose feet are at (east ``x``, north ``n``, height ``up``): (left column, top row,
    the feet's column, the feet's row), in game pixels of the room's canvas. The rule is ARTPASS.md's, measured in four
    rooms: centred on the feet raised 324 as the room's camera projects that point, and held inside the canvas."""
    import numpy as np
    f = cam["ff9"]
    pos, Rt, Vt, Fw = (np.array(f[k], float) for k in ("pos", "right", "vertical", "forward"))
    gw, gh = cam["range"]

    def px(p):
        rel = np.array([p[0], p[2], p[1]], float) - pos          # the engine's axes are (east, up, north)
        t = rel @ Fw
        return gw / 2.0 + cam["proj"] * (rel @ Rt) / t, gh / 2.0 - cam["proj"] * cam["k"] * (rel @ Vt) / t
    fc, fr = px((x, n, up))
    ac, ar = px((x, n, up + AIM_UP))
    left = min(max(ac - WINDOW[0] / 2.0, 0.0), max(gw - WINDOW[0], 0))
    top = min(max(ar - WINDOW[1] / 2.0, 0.0), max(gh - WINDOW[1], 0))
    return left, top, fc, fr


def window(argv):
    """THE GAME'S WINDOW AS A TABLE, before a picture is composed (ARTPASS.md): for each arrival, person, event zone and
    marker of the room's plan, and for ``--walk`` places along the floor's length, the canvas columns and rows the game
    shows while the walker stands there. Then the floor's extremes: the highest and lowest row and the leftmost and
    rightmost column the game can show from anywhere a walker can stand, so what lies outside them is painted for nobody.

        --at "name:x,n,up; name:x,n,up"   world points of things the picture must SHOW: each one's canvas place, and from
                                          which of the table's standing places the game has it inside its window
                                          (``--margin`` game pixels inside the edge: default 10)
        --walk N                          N more standing places, spread along the walkable floor from west to east

    It reads out/<key>/cam.json and the plan; nothing of the scene, so it runs before there is one."""
    import json
    import numpy as np
    RM = hm.use_our_rooms()
    room = RM.Room(opt(argv, "--room"))
    cam = json.loads((room.out / "cam.json").read_text(encoding="utf-8"))
    now = room.kit_camera()                                     # the camera the room has today; cam.json is the one it had when cams last ran
    from ff9mapkit.scene import cam as KC
    if (cam["proj"] != now.proj or list(cam["range"]) != list(now.range) or abs(cam["pitch"] - KC.pitch_deg(now)) > 0.05
            or max(abs(a - b) for a, b in zip(cam["ff9"]["pos"], KC.decompose(now)["C"])) > 1.0):
        print(f"WARNING: {room.out / 'cam.json'} was written for another camera than the room has now ({room.camera_preset}): run blockout/hm.py wire and cams first")
    if opt(argv, "--range"):                                    # the same camera on another canvas (e.g. 768x448), before the room is switched
        cam["range"] = [int(v) for v in opt(argv, "--range").lower().split("x")]
    P = room.plan().P
    gw, gh = cam["range"]
    wide = min(WINDOW[0], gw)                                   # an ordinary canvas is narrower than the window
    margin = float(opt(argv, "--margin", "10"))

    def h_at(x, n):
        return float(np.asarray(P.floor_height(np.array([x]), np.array([n]))).ravel()[0])
    stands = [(f"arrival {e}", p) for e, (p, _f) in sorted(P.arrivals.items())]
    stands += [(f"person {k}", p) for k, (p, _f) in P.npcs.items()]
    stands += [(f"event {k}", tuple(np.mean(np.asarray(z, float), 0))) for k, z in P.events.items()]
    stands += [(f"marker {k}", p) for k, p in P.markers.items()]
    stands += [(f"door {k}", tuple(np.mean(np.asarray(z, float), 0))) for k, z in P.exits.items()]
    # the whole floor, on a grid: its extremes, and --walk places along it
    x0, n0, x1, n1 = P.walk.bounds()
    X, N = np.meshgrid(np.arange(x0, x1 + 1, 25.0), np.arange(n0, n1 + 1, 25.0))
    ok = P.walk.contains(X.ravel(), N.ravel())
    fx, fn = X.ravel()[ok], N.ravel()[ok]
    fh = np.asarray(P.floor_height(fx, fn), float)
    k = int(opt(argv, "--walk", "0"))
    for q in (np.linspace(0.02, 0.98, k) if k else ()):
        xq = float(np.quantile(fx, q))
        near = np.abs(fx - xq) < 30.0
        nq = float(np.median(fn[near])) if near.any() else float(fn[np.argmin(np.abs(fx - xq))])
        i = int(np.argmin((fx - xq) ** 2 + (fn - nq) ** 2))
        stands.append((f"walk {len([s for s in stands if s[0].startswith('walk')]) + 1}", (float(fx[i]), float(fn[i]))))
    rows = []
    print(f"{room.key}: the game's window ({WINDOW[0]} x {WINDOW[1]} of a canvas {gw} x {gh}), centred on the feet raised {AIM_UP:g}")
    print(f"  {'standing at':24s} {'(east, north, up)':>22s}  {'feet col,row':>12s}  {'columns shown':>13s}  {'rows shown':>10s}")
    for name, (x, n) in stands:
        up = h_at(x, n)
        left, top, fc, fr = window_of(cam, x, n, up)
        rows.append((name, left, top))
        print(f"  {name:24s} {f'({x:.0f}, {n:.0f}, {up:.0f})':>22s}  {f'{fc:.0f},{fr:.0f}':>12s}  {f'{left:.0f}-{left + wide - 1:.0f}':>13s}  "
              f"{f'{top:.0f}-{top + WINDOW[1] - 1:.0f}':>10s}")
    W = np.array([window_of(cam, a, b, c)[:2] for a, b, c in zip(fx, fn, fh)])
    print(f"  from anywhere on the floor: rows {W[:, 1].min():.0f} to {W[:, 1].max() + WINDOW[1] - 1:.0f} are shown from somewhere "
          f"({W[:, 1].min():.0f} rows at the top and {gh - W[:, 1].max() - WINDOW[1]:.0f} at the bottom never), "
          f"columns {W[:, 0].min():.0f} to {W[:, 0].max() + wide - 1:.0f}")
    things = opt(argv, "--at")
    if things:
        f = cam["ff9"]
        pos, Rt, Vt, Fw = (np.array(f[k_], float) for k_ in ("pos", "right", "vertical", "forward"))
        print(f"  what must be shown ({margin:g} game pixels and more inside the window's edge):")
        for item in [t for t in things.split(";") if t.strip()]:
            nm, _, xyz = item.rpartition(":")
            x, n, up = (float(v) for v in xyz.split(","))
            rel = np.array([x, up, n]) - pos
            t = rel @ Fw
            c, r = gw / 2.0 + cam["proj"] * (rel @ Rt) / t, gh / 2.0 - cam["proj"] * cam["k"] * (rel @ Vt) / t
            seen = [s for s, left, top in rows if left + margin <= c <= left + wide - 1 - margin and top + margin <= r <= top + WINDOW[1] - 1 - margin]
            any_ = ((W[:, 0] + margin <= c) & (c <= W[:, 0] + wide - 1 - margin) & (W[:, 1] + margin <= r) & (r <= W[:, 1] + WINDOW[1] - 1 - margin))
            where = ""
            if any_.any():
                where = f"; on the floor from east {fx[any_].min():.0f} to {fx[any_].max():.0f} ({100.0 * any_.mean():.0f}% of it)"
            print(f"    {nm.strip():22s} canvas ({c:.0f}, {r:.0f})  shown from: {', '.join(seen) if seen else 'NONE of the places above'}{where}")


if __name__ == "__main__":
    OURS = {"render": render, "check": check, "kitcheck": kitcheck, "seams": seams, "mist": mist, "shaft": shaft, "dry": dry, "window": window}
    if len(sys.argv) < 2 or sys.argv[1] not in TOOLS + tuple(OURS):
        raise SystemExit(f"usage: art.py {{{'|'.join(TOOLS + tuple(OURS))}}} --room <key> [options]")
    tool = sys.argv.pop(1)
    if tool in OURS:
        OURS[tool](sys.argv[1:])
    else:
        RM = hm.use_our_rooms()
        sys.argv[0] = str(VILLAGE_ART / f"{tool}.py")
        look = None
        if tool == "finish":                                  # (a zone that borrows this tool has look.py from this folder, unless it has its own)
            sys.path.insert(0, str(HERE))
            sys.path.append(str(HERE.parents[1] / "aerie-campaign" / "artpass"))
            import look
        if look and look.take(sys.argv):                      # --look 2: our own picture-making in the village's finish
            import importlib.util
            sys.path.insert(0, str(VILLAGE_ART))
            spec = importlib.util.spec_from_file_location("village_finish", VILLAGE_ART / "finish.py")
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            look.ROOM = RM.Room(opt(sys.argv, "--room"))
            mod.VF.develop = lambda *a, **k: look.develop(mod.VF, *a, **k)
            if look.FLAT:
                mod.VF.save = look.only_flat(mod.VF.save)
            mod.main()
        else:
            runpy.run_path(str(VILLAGE_ART / f"{tool}.py"), run_name="__main__")

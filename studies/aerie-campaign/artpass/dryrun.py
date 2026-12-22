"""A DRY RUN of an art-pass scene: no Blender, no render, about ten seconds.

    py studies/aerie-campaign/artpass/art.py dry --room rainhall [--scale 4] [--npz] [--tag dry] [-- <the scene's own options>]

The scene's script (artpass/<key>.py) is run by plain Python with ``bpy`` and ``mathutils`` replaced by mocks: every
builder of the kit runs for real and makes its real geometry (so a Python error in the scene or in a builder shows here,
in seconds, and not after Blender has started), the materials and lights are mocks (nothing of a node tree is checked),
and nothing is rendered. What the scene built is then drawn from the room's camera with a z-buffer, FLAT-LIT: each face
its own vertex colour, a fixed light from the upper left, no shadows, no light of the scene's own. It writes

    out/<key>/<tag>.png                the picture at ``--scale`` times the game's size (4 = the art's; 2 by default)
    out/<key>/render_<tag>.npz         with ``--npz``: the same as a render's file (colour, piece index, depth; 1536 x 1920),

so the tools that read a render read the dry run: ``art.py occlusion --tag dry`` (who is hidden behind something drawn
under him), ``art.py seams --tag dry`` (where the scene shows nothing), ``art.py shaft --tag dry`` (a shaft's layer).

WHAT IT IS FOR: the composition and the checks that need no light. Where every drawn thing lies on the canvas, at the
game's size; whether the game's window shows it from where a player stands; whether the wall has a hole in it; whether a
walker is hidden. WHAT IT CANNOT SAY: anything about light, shadow, tone, colour after the grade, a material's look, a
seam narrower than its own pixel (run ``seams`` on a real render as well). The Rain Hall's found, before any render: two
holes at the ends of its frieze, two notches over its alcoves' heads, three carved signs sunk inside a wall's blocks, and
that the shrine's posts stood exactly in front of two alcoves.
"""
import json
import runpy
import sys
import time
from collections import defaultdict
from pathlib import Path
from unittest.mock import MagicMock

import numpy as np

HERE = Path(__file__).resolve().parent
EMIT = {"flame": 6.0, "drop": 1.6, "daylit": 1.6, "pane": 1.6}             # materials that shine by themselves, and how much
LIGHT = np.array([-0.25, -0.55, 0.8]) / np.linalg.norm([-0.25, -0.55, 0.8])   # (east, north, up): from the upper left, in front


def opt(argv, name, default=None):
    return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else default


def build(key, scene_args):
    """Run the scene with Blender mocked; return what it built: [{name, piece, camera, V, C, T, Q}, ...]."""
    for name in ("bpy", "mathutils", "bmesh"):
        sys.modules[name] = MagicMock()
    sys.path.insert(0, str(HERE.parent / "blockout"))
    import hm
    hm.use_our_rooms()
    import bl_block as BB
    sys.path.insert(0, str(HERE))
    import kit as K
    B = K.B
    rec = []

    def record(self, name, mat, pass_index=0, camera=True, shadow=True, **kw):
        if not self.n:
            return None
        rec.append(dict(name=name, piece=pass_index, camera=camera, V=np.concatenate(self.V).astype(float), C=np.concatenate(self.C).astype(float),
                        T=np.concatenate(self.T) if self.T else np.zeros((0, 3), np.int64), Q=np.concatenate(self.Q) if self.Q else np.zeros((0, 4), np.int64)))
        return MagicMock()
    B.MB.build = record
    for mod in (K, K.A, B, *([K.H] if hasattr(K, "H") else [])):        # the node trees are Blender's business: a mock cannot run them
        for nm in dir(mod):
            if nm.startswith("mat_"):
                setattr(mod, nm, lambda *a, **k: MagicMock())
    K.materials = lambda warm=0.0: defaultdict(MagicMock)
    K.interior_materials = lambda: {}
    BB.Stage.render = lambda self: None
    sys.argv = ["blender", "--", "--tag", "dry", *scene_args]
    runpy.run_path(str(HERE / f"{key}.py"), run_name="__main__")
    return rec


def draw(rec, cam, scale, tall):
    """The z-buffer: (colour (H, W, 3) linear, depth along the camera's axis in world units (inf = nothing), piece index)."""
    b = cam["blender"]
    loc = np.array(b["location"], float) / cam["scale"]
    Fw, Rt, Vt = (np.array(b[k], float) for k in ("forward", "right", "vertical"))
    gw, gh = cam["range"]
    ys = 15.0 / 14.0 if tall else 1.0                           # a render's pixels are 15/14 as tall as the canvas's
    W, H = gw * scale, int(round(gh * scale * ys))
    tris, cols, pids = [], [], []
    for r in rec:
        if not r["camera"]:
            continue
        mat = r["name"].rsplit("_", 1)[0]
        T = np.concatenate([r["T"], r["Q"][:, [0, 1, 2]], r["Q"][:, [0, 2, 3]]]) if len(r["Q"]) else r["T"]
        P = r["V"][T]
        nrm = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
        ln = np.linalg.norm(nrm, axis=1)
        ok = ln > 1e-9
        P, T, nrm = P[ok], T[ok], nrm[ok] / ln[ok, None]
        nrm = np.where((np.sum(nrm * (loc[None, :] - P.mean(1)), 1) < 0)[:, None], -nrm, nrm)      # two-sided: turned to the camera
        sh = 0.5 + 0.5 * np.clip(nrm @ LIGHT, 0, 1)
        tris.append(P); cols.append(r["C"][T].mean(1) * (EMIT.get(mat, 0.0) + sh)[:, None]); pids.append(np.full(len(P), r["piece"]))
    P, C, PID = np.concatenate(tris), np.concatenate(cols), np.concatenate(pids)
    rel = P - loc
    dep = rel @ Fw
    front = (dep > 50.0).all(1)
    P, C, PID, rel, dep = P[front], C[front], PID[front], rel[front], dep[front]
    px = ((rel @ Rt) / dep * cam["proj"] + gw / 2.0) * scale
    py = (gh / 2.0 - (rel @ Vt) / dep * cam["proj"] * cam["k"]) * scale * ys
    zbuf, img, pid = np.full((H, W), np.inf), np.zeros((H, W, 3)), np.zeros((H, W), np.int32)
    x0, x1 = np.floor(px.min(1)).astype(int), np.ceil(px.max(1)).astype(int)
    y0, y1 = np.floor(py.min(1)).astype(int), np.ceil(py.max(1)).astype(int)
    vis = (x1 >= 0) & (x0 < W) & (y1 >= 0) & (y0 < H)
    small = vis & (x1 - x0 <= 1) & (y1 - y0 <= 1)               # the tiny ones in bulk: each at its middle's pixel, the nearest winning
    mx, my, md = px[small].mean(1), py[small].mean(1), dep[small].mean(1)
    inb = (mx >= 0) & (mx < W) & (my >= 0) & (my < H)
    order = np.argsort(-md[inb])
    ix, iy = mx[inb][order].astype(int), my[inb][order].astype(int)
    zbuf[iy, ix], img[iy, ix], pid[iy, ix] = md[inb][order], C[small][inb][order], PID[small][inb][order]
    for i in np.nonzero(vis & ~small)[0]:
        ax0, ax1, ay0, ay1 = max(x0[i], 0), min(x1[i], W - 1), max(y0[i], 0), min(y1[i], H - 1)
        if ax1 < ax0 or ay1 < ay0:
            continue
        X, Y = np.arange(ax0, ax1 + 1) + 0.5, (np.arange(ay0, ay1 + 1) + 0.5)[:, None]      # a row and a column: numpy lays them out
        (xa, xb, xc), (ya, yb, yc) = px[i], py[i]
        den = (yb - yc) * (xa - xc) + (xc - xb) * (ya - yc)
        if abs(den) < 1e-9:
            continue
        l1 = ((yb - yc) * (X - xc) + (xc - xb) * (Y - yc)) / den
        l2 = ((yc - ya) * (X - xc) + (xa - xc) * (Y - yc)) / den
        l3 = 1 - l1 - l2
        m = (l1 >= -1e-4) & (l2 >= -1e-4) & (l3 >= -1e-4)
        if not m.any():
            continue
        z = 1.0 / (l1 / dep[i, 0] + l2 / dep[i, 1] + l3 / dep[i, 2])
        zb = zbuf[ay0:ay1 + 1, ax0:ax1 + 1]
        m &= z < zb
        zb[m] = z[m]
        img[ay0:ay1 + 1, ax0:ax1 + 1][m] = C[i]
        pid[ay0:ay1 + 1, ax0:ax1 + 1][m] = PID[i]
    return img, zbuf, pid


def main(argv):
    from PIL import Image
    key = opt(argv, "--room")
    tag = opt(argv, "--tag", "dry")
    scale = int(opt(argv, "--scale", "2"))
    scene_args = argv[argv.index("--") + 1:] if "--" in argv else []
    out = HERE.parent / "out" / key
    t0 = time.time()
    rec = build(key, scene_args)
    print(f"{key}: the scene built {len(rec)} batches in {time.time() - t0:.1f} s (no Blender)")
    for r in rec:
        v = r["V"]
        print(f"  {r['name']:16s} piece {r['piece']:2d}{'' if r['camera'] else ' (the camera does not see it)'}  {len(r['T']) + len(r['Q']):7d} faces"
              f"   east {v[:, 0].min():6.0f}..{v[:, 0].max():6.0f}  north {v[:, 1].min():6.0f}..{v[:, 1].max():6.0f}  up {v[:, 2].min():5.0f}..{v[:, 2].max():5.0f}")
    cam = json.loads((out / "cam.json").read_text(encoding="utf-8"))
    if opt(argv, "--range"):                                    # the same camera on another canvas (e.g. 768x448: ext_wide), before the room is switched
        cam["range"] = [int(v) for v in opt(argv, "--range").lower().split("x")]
    t1 = time.time()
    img, z, pid = draw(rec, cam, scale, False)
    px = (np.clip(img, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)
    px[np.isinf(z)] = (255, 0, 255)                             # nothing there: magenta
    Image.fromarray(px, "RGB").save(out / f"{tag}.png")
    print(f"wrote {out / f'{tag}.png'} {px.shape[1]} x {px.shape[0]} in {time.time() - t1:.1f} s; {int(np.isinf(z).sum())} of {z.size} pixels show nothing")
    if "--npz" in argv:
        img, z, pid = draw(rec, cam, 4, True)
        np.savez_compressed(out / f"render_{tag}.npz", rgb=np.clip(img, 0, 4).astype(np.float32), index=pid.astype(np.float32),
                            depth=np.where(np.isinf(z), 1e10, z * cam["scale"]).astype(np.float32))
        print(f"wrote {out / f'render_{tag}.npz'} (a render's file: occlusion, seams and shaft read it with --tag {tag})")


if __name__ == "__main__":
    main(sys.argv[1:])

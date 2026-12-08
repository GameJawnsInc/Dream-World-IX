#!/usr/bin/env python3
"""The art pass's paint-over: an art-pass render -> the room's finished plate and front pieces.

    py studies/village-cave-campaign/artpass/finish.py --room lane [--tag art] [--exposure 2.4] [...]

The Vivi's-house paint-over (studies/field-painting/vivi-house/finish.py, loaded from there): exposure and a
tone curve, distance haze, warm lights over neutral shadows, value percentiles and saturation pulled onto
the mood rooms' band (the room's paint brief, out/<key>/paint_brief/brief.json, from brief.py; with no install, the
brief's exported numbers: ``--targets out/<key>/targets.json``, brief.py --export-targets), then the
picture repainted in brush strokes, coarse to fine, each front piece on its own canvas. Then the layers,
cut exactly as the blockout's finish cuts them (blockout/finish.py), so wire.py places them unchanged:

    <ROOM>/art/plate.png  <ROOM>/art/front_<name>__NN.png  out/<key>/pieces.json  out/<key>/flat_<tag>.png

DEPTH SLICES (on by default; ``--slice-height 0`` for the old cut, ``--slice-keep name,name`` for some pieces): a front
piece is no longer one layer at its foot's depth. Its pixels are grouped by the depth the render's own depth pass gives
them and each group is its own layer, <ROOM>/art/front_<name>__NN.png (00 the nearest), at its own depth, so the engine
sorts a walker against the piece part by part (slices.py; the README's *Depth-sliced front pieces*). A piece that is
kept whole is <ROOM>/art/front_<name>.png at its foot's depth, as before.

Every grading option of the Vivi finish is here with its default; the defaults are that study's settings.

THE LAMPS (``--unlit <tag>``, the Vivi study's lamps-on / lamps-out pair, made for a room with a cold grade): the
plate is the lamps-out render with the whole grade; the lamps' light is the lamps-on render minus the lamps-out one,
toned but not graded (the value match would squash a flame under the picture's brightest rock, and a cool split tone
turns a fire olive), kept to each light's reach. It becomes additive layers, one per light in out/<key>/lights.json
(written by the scene: each light's spot, its reach on the ground, and the ground spot that gives its layer depth), cut
to its own box: <ROOM>/art/light_<name>.png and out/<key>/light_layers.json, which wire.py places. The flat picture is
the plate with the light added.

``--glow-linear`` (off by default) takes the light as the renders' linear difference toned alone: a glow in the air (the
Lantern Inn's lanterns' halos), the same over a walker as over the wall behind him.

A ROOM LIT BY ONE LAMP (the Root Chamber; both options off by default, so every other room is graded as before):
``--value-pos`` sets where in the mood band the value match pulls the picture's percentiles (default its middle). The match
is one tone curve, so it keeps the order of the values but lifted the darks onto the band's middle and evened out the
falloff into the dark; pulled low in the band, the edges stay violet-black and the lamp's pool stays lit. ``--violet``
leans the shadows violet as the boss arena's grade does (blockout/battle_arena.py), the hue only.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "blockout"))
sys.path.insert(0, str(HERE))
import rooms as RM  # noqa: E402
import lib as A  # noqa: E402
import slices as SL  # noqa: E402

VF = A.load_vivi("finish")


def options(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--room", required=True)
    ap.add_argument("--tag", default="art")
    ap.add_argument("--targets", default=None, metavar="JSON",
                    help="the mood band from brief.py --export-targets (a lane with no install: out/<key>/targets.json) "
                         "in place of the room's paint brief, out/<key>/paint_brief/brief.json")
    ap.add_argument("--passes", default=None,
                    help="take the object index and depth from render_<PASSES>.npz (a render of the same scene "
                         "with no haze): Cycles writes those passes from one sample, so where a ray scattered in a "
                         "haze volume before it hit a surface the pixel gets index 0, and the front pieces come "
                         "out full of holes")
    ap.add_argument("--unlit", default=None,
                    help="the same scene rendered with its lamps out (render_<UNLIT>.npz): the plate is that picture and "
                         "the light the lamps add becomes additive layers, one per light in out/<key>/lights.json")
    ap.add_argument("--glow-gain", dest="glow_gain", type=float, default=1.0, help="scales the lamps' light (with --unlit)")
    ap.add_argument("--glow-linear", dest="glow_linear", action="store_true",
                    help="(with --unlit) take the lamps' light as the two renders' LINEAR difference, toned on its own, for a "
                         "glow that hangs in front of the scene (the Lantern Inn's halos round its lanterns): the difference "
                         "of the two TONED renders carries the structure of whatever is behind the glow (the shoulder "
                         "compresses it unevenly) and turns grey-cyan over warm wood, and the engine adds it over a walker "
                         "too. Off by default (Cliff Hollow's fire and lantern light the ground round them: their toned "
                         "difference is that light)")
    ap.add_argument("--value-pos", dest="value_pos", default=None,
                    help="where in the mood rooms' band the value match pulls the picture's value percentiles (v02 v10 v25 "
                         "v50 v75 v90 v98): one number for all seven, or seven comma-separated; 0 = the band's dark edge, "
                         "1 = its light edge. Default: the middle (0.5), as before. The match is one tone curve for the whole "
                         "picture, so it keeps the order of values but lifts the darks onto the band's middle: a room lit by "
                         "one lamp loses its falloff into the dark unless its darks are pulled low in the band")
    ap.add_argument("--violet", type=float, default=0.0,
                    help="the shadows lean violet, as the boss arena's grade has them (blockout/battle_arena.py grade(): "
                         "more the darker a pixel is); the hue only, each pixel's value kept (to a point where a channel "
                         "clips). 0 = off (the default)")
    ap.add_argument("--slice-height", dest="slice_height", type=float, default=80.0,
                    help="cut each front piece into depth slices, one layer each: the depth one slice spans is what this "
                         "many world units of HEIGHT make at the room's camera pitch (80 -> 11.8 depth units at pitch 36, "
                         "9.1 at 27), so no part of a piece is more than half of it (40 of height) from its layer. 0 = one layer a piece at its "
                         "foot's depth (the cut before depth slices)")
    ap.add_argument("--slice-keep", dest="slice_keep", default="",
                    help="comma-separated front pieces to keep as ONE layer at the foot's depth while the rest are sliced")
    ap.add_argument("--exposure", type=float, default=2.4)
    ap.add_argument("--strokes", type=float, default=0.9)
    ap.add_argument("--edges", type=float, default=0.7)
    ap.add_argument("--accents", type=float, default=0.85)
    ap.add_argument("--accent-from", dest="accent_from", type=float, default=0.03)
    ap.add_argument("--jitter", type=float, default=0.05)
    ap.add_argument("--stroke-clarity", dest="stroke_clarity", type=float, default=0.25)
    ap.add_argument("--soften", type=float, default=0.6)
    ap.add_argument("--paint", type=float, default=0.55)
    ap.add_argument("--radius", type=int, default=5)
    ap.add_argument("--warm", type=float, default=0.10)
    ap.add_argument("--match", type=float, default=0.85)
    ap.add_argument("--haze", type=float, default=0.15)
    ap.add_argument("--haze-near", dest="haze_near", type=float, default=68.0)
    ap.add_argument("--haze-far", dest="haze_far", type=float, default=118.0)
    ap.add_argument("--vignette", type=float, default=0.4)
    ap.add_argument("--sharpen", type=float, default=0.0)
    ap.add_argument("--clarity", type=float, default=0.85)
    ap.add_argument("--sat-bias", dest="sat_bias", type=float, default=4.5)
    ap.add_argument("--warm-gain", dest="warm_gain", type=float, default=1.7)
    ap.add_argument("--green-gain", dest="green_gain", type=float, default=0.78)
    return ap.parse_args(argv)


PCTS = (2, 10, 25, 50, 75, 90, 98)


def read_brief(room, targets=None):
    """The numbers the grade pulls onto: ``--targets`` (brief.py --export-targets), else the room's paint brief. Both
    carry the same ``targets`` table; the grade reads nothing else of either."""
    path = Path(targets) if targets else room.out / "paint_brief" / "brief.json"
    if not path.is_file():
        raise SystemExit(f"no {path}: make the room's paint brief (studies/field-painting/brief.py), or, with no install, "
                         f"pass --targets with the brief's exported targets (brief.py --export-targets)")
    brief = json.loads(path.read_text(encoding="utf-8"))
    if not brief.get("targets"):
        raise SystemExit(f"{path} has no targets: the brief was made without out/style.json (measure.py)")
    return brief


def value_targets(brief, spec):
    """The brief with each value percentile's target moved to ``spec``'s place in its mood band (see --value-pos). Only
    the match reads it; check.py reads the brief on disk, unchanged."""
    if spec is None:
        return brief
    pos = [float(v) for v in str(spec).split(",")]
    pos = pos * len(PCTS) if len(pos) == 1 else pos
    assert len(pos) == len(PCTS), "--value-pos takes one number or seven"
    out = json.loads(json.dumps(brief))
    for p, f in zip(PCTS, pos):
        lo, hi = out["targets"][f"v{p:02d}"]["mood"]
        t = lo + (hi - lo) * f
        out["targets"][f"v{p:02d}"]["mood"] = [t, t]
    return out


def violet_shadows(img, amount):
    """The arena's violet in the shadows (battle_arena.grade's lean), its value put back so the value match stands."""
    if amount <= 0:
        return img
    v = VF.lum(img)
    k = (1.0 - np.clip(v, 0, 1)) ** 2 * amount
    out = img * (1.0 + k[..., None] * np.array([-0.08, -0.20, 0.34]))
    out = out * (v / np.maximum(VF.lum(out), 1e-4))[..., None]
    return np.clip(out, 0, 1)


def load(room, tag, passes=None):
    d = np.load(room.out / f"render_{tag}.npz")
    q = np.load(room.out / f"render_{passes}.npz") if passes else d
    assert q["index"].shape == d["rgb"].shape[:2], "the passes render must be the same size as the picture's"
    return (VF.squeeze(d["rgb"], Image.LANCZOS).clip(0, None), np.round(VF.squeeze(q["index"], Image.NEAREST)).astype(int),
            VF.squeeze(q["depth"], Image.BILINEAR))


def layer_depth(room, tag, passes=None):
    """The render's depth pass in the engine's layer depth units (``ff9mapkit.scene.cam.depth``: the view distance / 4 +
    the camera's depth offset), on the canvas's texels. Squeezed NEAREST, as the index pass is, so each texel's depth
    and index come from the same render pixel (the haze reads the BILINEAR one, which mixes a silhouette's two sides)."""
    cam0 = room.kit_camera()                                              # (puts the kit on the path)
    from ff9mapkit.scene import cam as C
    q = np.load(room.out / f"render_{passes or tag}.npz")
    c = json.loads((room.out / "cam.json").read_text(encoding="utf-8"))
    pos, fwd = np.array(c["ff9"]["pos"]), np.array(c["ff9"]["forward"])
    a, b = np.array([0.0, 0.0, 0.0]), np.array([0.0, 0.0, 1000.0])       # two floor points: the two scales are affine
    va, vb = fwd @ (a - pos), fwd @ (b - pos)
    ka, kb = C.depth(tuple(a), cam0), C.depth(tuple(b), cam0)
    scale = (kb - ka) / (vb - va)                                         # 1/4, to the camera matrix's rounding
    return ka + (VF.squeeze(q["depth"], Image.NEAREST) * 100.0 - va) * scale


def crop_piece(p8, m, pad):
    """One layer of the cut: ``m``'s pixels of the plate ``p8`` as RGBA, cropped to its box on whole game pixels
    (``pad`` texels of margin), the plate's colour bled 10 texels outside the edge (the engine samples bilinearly), and
    a clear ring one game px (4 texels) wide all round. Returns ``(rgba, (x0, y0, x1, y1))`` in texels."""
    ys, xs = np.nonzero(m)
    x0, y0 = max(0, (xs.min() - pad) // 4 * 4), max(0, (ys.min() - pad) // 4 * 4)
    x1, y1 = min(m.shape[1], -(-(xs.max() + pad + 1) // 4) * 4), min(m.shape[0], -(-(ys.max() + pad + 1) // 4) * 4)
    sub = m[y0:y1, x0:x1]
    bleed = ndimage.binary_dilation(sub, iterations=10)
    rgb = np.where(bleed[..., None], p8[y0:y1, x0:x1], 0)
    rgba = np.dstack([rgb, (sub * 255).astype(np.uint8)])
    # a clear ring one game px (4 texels) wide all round: the engine loads each layer's PNG as one texture with
    # Unity's defaults (bilinear, wrap mode REPEAT; AssetManager.LoadTextureGeneric sets neither), so an edge texel
    # blends with the OPPOSITE edge's: a piece the frame cuts (opaque there) drew a 1-px line down its far side
    rgba[:4, :, 3] = 0; rgba[-4:, :, 3] = 0; rgba[:, :4, 3] = 0; rgba[:, -4:, 3] = 0
    return rgba, (int(x0), int(y0), int(x1), int(y1))


def cut(room, plate, index, zmap=None, step=0.0, keep=()):
    """The plate and the front pieces, hard-edged. With no ``zmap`` (or ``step`` 0, or a piece named in ``keep``) a piece
    is one layer, blockout/finish.py's cut unchanged, and wire.py gives it its foot's depth. With ``zmap`` (the render's
    depth in layer depth units, ``layer_depth``) a piece is cut into depth slices ``step`` deep (slices.py), each its own
    PNG cropped to its own box, with its own depth in pieces.json's ``slices`` (wire.py writes one layer a row; a
    slice that fills little of its box is more than one row at the same depth)."""
    rw, rh = room.range
    p8 = (np.clip(plate, 0, 1) * 255 + 0.5).astype(np.uint8)
    room.art.mkdir(parents=True, exist_ok=True)
    Image.fromarray(p8, "RGB").save(room.art / "plate.png")
    meta = {}
    for f in room.art.glob("front_*.png"):
        f.unlink()
    for pid, (pname, _foot) in sorted(room.plan().P.pieces.items()):
        m = index == pid
        if m.sum() < 200:
            print(f"front piece {pname} (index {pid}) is not in the picture ({int(m.sum())} px); skipped")
            continue
        if zmap is None or step <= 0 or pname in keep:
            rgba, (x0, y0, x1, y1) = crop_piece(p8, m, 12)
            Image.fromarray(rgba, "RGBA").save(room.art / f"front_{pname}.png")
            meta[pname] = {"index": pid, "pixels": int(m.sum()), "position": [x0 // 4, y0 // 4],
                           "size": [(x1 - x0) // 4, (y1 - y0) // 4]}
            continue
        ys, xs = np.nonzero(m)
        bx0, by0, bx1, by1 = max(0, xs.min() - 8), max(0, ys.min() - 8), xs.max() + 9, ys.max() + 9
        sub = m[by0:by1, bx0:bx1]
        parts = SL.depth_slices(sub, SL.clean_depth(sub, zmap[by0:by1, bx0:bx1]), step)
        rows, box = [], None
        # a slice that fills little of its box (a mound's contour ring, a round wall's arc) is cut into tighter parts
        parts = [(part, z) for sm, z in parts for part in SL.split_sparse(sm)]
        for n, (sm, z) in enumerate(parts):
            full = np.zeros_like(m)
            full[by0:by1, bx0:bx1] = sm
            rgba, (x0, y0, x1, y1) = crop_piece(p8, full, 8)
            name = f"front_{pname}__{n:02d}.png"
            Image.fromarray(rgba, "RGBA").save(room.art / name)
            rows.append({"image": name, "position": [x0 // 4, y0 // 4], "size": [(x1 - x0) // 4, (y1 - y0) // 4],
                         "z": int(z), "pixels": int(sm.sum())})
            box = (x0, y0, x1, y1) if box is None else (min(box[0], x0), min(box[1], y0), max(box[2], x1), max(box[3], y1))
        meta[pname] = {"index": pid, "pixels": int(m.sum()), "position": [box[0] // 4, box[1] // 4],
                       "size": [(box[2] - box[0]) // 4, (box[3] - box[1]) // 4], "slices": rows}
    (room.out / "pieces.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")

    def say(k, v):
        if "slices" not in v:
            return f"{k} {v['size'][0]}x{v['size'][1]} at {v['position']}"
        zs = [r["z"] for r in v["slices"]]
        area = sum(r["size"][0] * r["size"][1] for r in v["slices"])
        return (f"{k} {v['size'][0]}x{v['size'][1]} at {v['position']} in {len(set(zs))} slices ({len(zs)} layers), depth {min(zs)}..{max(zs)}, "
                f"{area} game px of texture ({area / max(v['size'][0] * v['size'][1], 1):.2f} of its box)")
    print(f"{room.key}: plate {rw * 4}x{rh * 4}; front pieces: " + ("; ".join(say(k, v) for k, v in meta.items()) or "none"))
    if any("slices" in v for v in meta.values()):
        print(f"{room.key}: {sum(len(v.get('slices', [0])) for v in meta.values())} front layers in all "
              f"(depth step {step:.1f}: {int(round(step * 4 / SL.math.sin(SL.math.radians(room.camera['pitch']))))} units of height)")


def light_masks(room, H, W):
    """Where each light of out/<key>/lights.json reaches on the canvas: 1 within its ``reach[0]`` (world units, round its
    spot on the ground, foreshortened as the floor is), 0 beyond ``reach[1]``; and which light owns each pixel (the
    nearest, in units of its reach). A point light lights the whole clearing a little, and the engine ADDS every pixel of
    the layer, so its light is kept to where it reads as the lamp's."""
    spec = json.loads((room.out / "lights.json").read_text(encoding="utf-8"))
    c = json.loads((room.out / "cam.json").read_text(encoding="utf-8"))
    pos = np.array(c["ff9"]["pos"])
    R = np.array([c["ff9"]["right"], c["ff9"]["vertical"], c["ff9"]["forward"]])
    rw, rh = c["range"]

    def project(x, n, up):
        v = R @ (np.array([x, up, n], float) - pos)
        return (rw / 2 + c["proj"] * v[0] / v[2]) * 4, (rh / 2 - c["proj"] * c["k"] * v[1] / v[2]) * 4

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    names, soft, rel = sorted(spec), [], []
    for nm in names:
        x, n, up = spec[nm]["at"]
        cx, cy = project(x, n, up)
        gx, gy = project(x, n, 0.0)
        per = abs(project(x + 100.0, n, 0.0)[0] - gx) / 100.0           # canvas px per world unit at the light
        r0, r1 = (float(v) * per for v in spec[nm].get("reach", (600.0, 1200.0)))
        d = np.hypot(xx - gx, np.minimum(yy - gy, 0) / 0.5 + np.maximum(yy - gy, 0) / 0.5)
        d = np.minimum(d, np.hypot(xx - cx, yy - cy))                    # and round the light itself, up in the air
        soft.append(np.clip((r1 - d) / max(r1 - r0, 1.0), 0, 1))
        rel.append(d / max(r1, 1.0))
    own = np.argmin(np.stack(rel, -1), -1)
    return names, spec, [m * (own == i) for i, m in enumerate(soft)]


def light_layers(room, glow, names, spec, masks, tag):
    """The lamps' light (canvas-sized, additive) cut into one layer per light, each cropped to its box on whole game
    pixels: <ROOM>/art/light_<name>.png and out/<key>/light_layers.json (placed by wire.py)."""
    H, W = glow.shape[:2]
    meta = {}
    for f in room.art.glob("light_*.png"):
        f.unlink()
    for nm, m in zip(names, masks):
        part = glow * (m > 0)[..., None]
        lit = part.max(-1) > 0
        if lit.sum() < 50:
            print(f"light {nm}: adds nothing to the picture; no layer")
            continue
        ys, xs = np.nonzero(lit)
        x0, y0 = max(0, (xs.min() - 8) // 4 * 4), max(0, (ys.min() - 8) // 4 * 4)
        x1, y1 = min(W, -(-(xs.max() + 9) // 4) * 4), min(H, -(-(ys.max() + 9) // 4) * 4)
        Image.fromarray((np.clip(part[y0:y1, x0:x1], 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").save(room.art / f"light_{nm}.png")
        meta[nm] = {"foot": spec[nm]["foot"], "pixels": int(lit.sum()), "position": [int(x0) // 4, int(y0) // 4],
                    "size": [int(x1 - x0) // 4, int(y1 - y0) // 4]}
    (room.out / "light_layers.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    touched = glow.max(-1) > 4 / 255
    print(f"light layers ({tag}): " + ", ".join(f"{k} {v['size'][0]}x{v['size'][1]} at {v['position']}" for k, v in meta.items())
          + f"; they touch {touched.mean() * 100:.1f}% of the picture")


def clean_glow(glow):
    """The Vivi finish's cleanup: two renders never agree to the last grain and the engine ADDS every pixel of this
    layer, so keep only light that holds together over an area (a lamp's spill), not the scattered differences."""
    near = ndimage.gaussian_filter(glow.max(-1), 14.0) > 3.0 / 255.0
    near = ndimage.gaussian_filter(ndimage.binary_dilation(near, iterations=8).astype(np.float32), 6.0)
    glow = np.stack([ndimage.gaussian_filter(glow[..., c], 1.5) for c in range(3)], -1) * near[..., None]
    glow[glow.max(-1) < 2 / 255.0] = 0
    return glow


def main():
    a = options()
    room = RM.Room(a.room)
    brief = value_targets(read_brief(room, a.targets), a.value_pos)
    VF.PIECES = {pid: name for pid, (name, _foot) in room.plan().P.pieces.items()}
    lin, index, depth = load(room, a.tag, a.passes)
    full = lin.shape[1] == room.range[0] * 4
    a.radius = max(2, int(round(a.radius * lin.shape[1] / 1536.0)))
    glow = None
    if a.unlit:
        lin0 = load(room, a.unlit, a.passes)[0]
        plate, _frozen = VF.develop(lin0, depth, brief, a, index)
        plate = violet_shadows(plate, a.violet)
        # the light is the difference of the two renders, toned but not graded: the value match would squash a flame
        # under the picture's brightest rock and a cool split tone would turn it olive
        if a.glow_linear:
            glow = np.clip(VF.tone(np.clip(lin - lin0, 0, None), a.exposure), 0, 1) * a.glow_gain
        else:
            glow = np.clip(VF.tone(lin, a.exposure) - VF.tone(lin0, a.exposure), 0, 1) * a.glow_gain
        names, spec, masks = light_masks(room, *glow.shape[:2])
        glow = clean_glow(glow * np.sum(masks, 0)[..., None])
        img = np.clip(plate + glow, 0, 1)
    else:
        img, _frozen = VF.develop(lin, depth, brief, a, index)
        img = violet_shadows(img, a.violet)
        plate = img
    VF.save(img, room.out / f"flat_{a.tag}.png")
    print("wrote", room.out / f"flat_{a.tag}.png", img.shape[1], "x", img.shape[0])
    if not full:
        print(f"render is {img.shape[1]}x{img.shape[0]}, not the full canvas: wrote the flat picture only")
        return
    step = SL.step_for(room.camera["pitch"], a.slice_height)
    cut(room, plate, index, layer_depth(room, a.tag, a.passes) if step > 0 else None, step,
        [n for n in a.slice_keep.split(",") if n])
    if glow is not None:
        light_layers(room, glow, names, spec, masks, a.tag)
    else:                                                     # no lamps: no stale light layers either
        for f in room.art.glob("light_*.png"):
            f.unlink()
        (room.out / "light_layers.json").unlink(missing_ok=True)


if __name__ == "__main__":
    main()

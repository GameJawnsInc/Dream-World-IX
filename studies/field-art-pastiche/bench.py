#!/usr/bin/env python3
"""The prop-transplant bench: carry one real occluder piece from a donor room into a native fork's
back plate, as a RECIPE (donor, piece, where) compiled against the user's own install. No pixels ship.

    py studies/field-art-pastiche/bench.py <recipe.toml> [--dry]

The recipe names a native fork project (made with `ff9mapkit import <room> --native` and unpacked with
`ff9mapkit repaint-native <proj>`). This script paints the prop into that project's repaint layers;
`ff9mapkit repaint-native <proj> --pack` then folds them back into the atlas.

What it does, and nothing more:
  * the prop's pixels are the donor's own (the atlas the engine renders with), cut by the donor's own
    alpha, and only RESIZED, by the ratio of how tall a person stands at the two floor points;
  * it is painted into every static layer that lies FARTHER than the prop's own floor depth, so nearer
    layers of the target still draw over it. It is plate art: an actor is never hidden behind it, so
    the recipe must put it where nobody can walk behind it. The script measures that and says so.
Writes before/after pictures to out/bench_<name>_*.png.
"""
import sys
import tomllib
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "ff9mapkit"))
sys.path.insert(0, str(HERE))

import censuslib as L  # noqa: E402
import ff9mapkit.extract as X  # noqa: E402
from ff9mapkit.scene import bgs, cam  # noqa: E402


def _newton(fn, x0, target, n=40):
    x = np.array(x0, float)
    for _ in range(n):
        v = np.array(fn(x))
        J = np.stack([(np.array(fn(x + e)) - v) for e in np.eye(len(x))], axis=1)
        step = np.linalg.solve(J, np.array(target) - v)
        x = x + step
        if np.abs(step).sum() < 1e-3:
            break
    return x


def _person(f, P):
    """(person height in logical px, actor depth) at world point P for camera 0."""
    c = f["cams"][0]
    pf = cam.canvas_projector(c, depth=True)
    _px, py, rz = pf(*P)
    head = min(pf(P[0], P[1] + s * L.HUMAN_H, P[2])[1] for s in (1, -1))
    return float(py - head), float(rz / 4.0 + c.depthOffset)


def point_at_depth(f, cx, cy, depth):
    """The world point seen at canvas (cx, cy) whose ACTOR DEPTH is ``depth``. A donor prop's own tile
    depth is the engine's statement of where the prop stands, so this needs no guess about floors."""
    c = f["cams"][0]
    pf = cam.canvas_projector(c, depth=True)
    start = min(f["samples"]["pts"], key=lambda p: abs(pf(*p)[2] / 4.0 + c.depthOffset - depth))
    P = _newton(lambda v: (lambda r: (r[0], r[1], r[2] / 4.0 + c.depthOffset))(pf(*v)), start, (cx, cy, depth))
    return tuple(P)


def floor_point(f, cx, cy, floor_y=None):
    """The world point on the floor under canvas (cx, cy): the camera ray met with the horizontal plane
    at ``floor_y`` (default: the height of the nearest walkmesh point on screen). Also returns how far
    (px) that nearest walkmesh point is, and its height."""
    c = f["cams"][0]
    pf = cam.canvas_projector(c, depth=True)
    cand = [(np.hypot(pf(*p)[0] - cx, pf(*p)[1] - cy), p) for p in f["samples"]["pts"] if pf(*p)[2] > 1
            and (floor_y is None or abs(p[1] - floor_y) < 120)]
    dist, near = min(cand)
    y0 = near[1] if floor_y is None else floor_y
    xz = _newton(lambda v: pf(v[0], y0, v[1])[:2], (near[0], near[2]), (cx, cy))
    P = (xz[0], y0, xz[1])
    px, py, rz = pf(*P)
    assert abs(px - cx) < 0.5 and abs(py - cy) < 0.5 and rz > 1, "the pixel does not see that floor plane"
    return P, float(dist), float(y0)


def donor_cutout(donor, overlay, bbox):
    """The piece as an RGBA array at the engine's art scale, its logical bbox, and the donor field."""
    f = L.load_field(donor, pixels=True)
    art = X._overlay_art(f["folder"])
    overlays, provider, factor = art[0], art[1], art[2]
    img = np.asarray(provider(overlay).convert("RGBA"))
    h_ = f["header"]
    ox, oy = h_.bounds[2] + overlays[overlay].orgX, h_.bounds[3] + overlays[overlay].orgY
    piece = None
    for p in L.pieces(f):
        if p["ov"] == overlay and p["kind"] == "occluder" and list(p["bbox"]) == list(bbox):
            piece = p
    if piece is None:
        raise SystemExit(f"no occluder piece with bbox {bbox} in overlay {overlay} of {f['folder']}")
    x0, y0, x1, y1 = piece["bbox"]
    out = np.zeros(((y1 - y0) * factor, (x1 - x0) * factor, 4), np.uint8)
    for t in piece["_tiles"]:
        sx, sy = (t[2] - ox) * factor, (t[3] - oy) * factor
        cell = img[sy:sy + 16 * factor, sx:sx + 16 * factor]
        dx, dy = (t[2] - x0) * factor, (t[3] - y0) * factor
        out[dy:dy + cell.shape[0], dx:dx + cell.shape[1]] = cell
    return out, piece["bbox"], f, factor, piece["z"]


def main(argv):
    recipe = tomllib.loads(Path(argv[0]).read_text(encoding="utf-8"))
    dry = "--dry" in argv
    proj = (Path(argv[0]).parent / recipe["project"]).resolve()
    name = recipe.get("name", "bench")
    target = L.load_field(recipe["target"], pixels=True)
    tdata = (proj / "scene.bgs.bytes").read_bytes()
    assert tdata == target["data"], "the project's scene is not the target's stock scene"
    th = target["header"]
    _h, tov = bgs.parse_overlays(tdata)
    manifest_ts = 64
    try:
        import json
        manifest_ts = json.loads((proj / "repaint.manifest.json").read_text(encoding="utf-8"))["tile_size"]
    except Exception:                                   # noqa: BLE001
        pass
    F = manifest_ts // 16
    bgs.resolve_sprites(tdata, tov, 2048, manifest_ts)  # positions only
    W, H = target["canvas"][0]
    adm = L.actor_depth_map(target["cams"][0], target["samples"])
    layers = {}
    report = []
    before = L.composite(target)

    for prop in recipe["prop"]:
        cut, dbox, donor, dfac, piece_z = donor_cutout(prop["donor"], prop["overlay"], prop["bbox"])
        assert dfac == F, f"donor art scale {dfac} != target {F}"
        # the prop's floor point: bottom-centre of its opaque pixels, in donor canvas px
        ys, xs = np.nonzero(cut[..., 3] > 127)
        base_d = (dbox[0] + xs.mean() / F, dbox[1] + (ys.max() + 1) / F)
        dz = (piece_z[0] + piece_z[1]) / 2.0            # the donor's own depth for this prop
        hd, _zd = _person(donor, point_at_depth(donor, base_d[0], base_d[1], dz))
        bx, by = prop["at"]                             # where its floor point lands, target canvas px
        Pt, dist_t, floor_t = floor_point(target, bx, by, prop.get("floor_y"))
        ht, zt = _person(target, Pt)
        on_mesh = target["mesh"].point_on_walkmesh(Pt[0], Pt[2])
        scale = prop.get("scale") or ht / hd
        im = Image.fromarray(cut, "RGBA")
        if prop.get("mirror"):
            im = im.transpose(Image.FLIP_LEFT_RIGHT)
        nw, nh = max(1, round(im.width * scale)), max(1, round(im.height * scale))
        im = im.resize((nw, nh), Image.LANCZOS)
        src = np.asarray(im).astype(np.float32)
        ys, xs = np.nonzero(src[..., 3] > 127)
        # top-left (art px) so that the scaled floor point sits on (bx, by)
        gx, gy = round(bx * F - xs.mean()), round(by * F - (ys.max() + 1))
        zb = zt + prop.get("depth_bias", 0)
        # what an actor could do behind it: any pixel under the prop where the farthest actor is BEHIND zb
        m = src[..., 3] > 127
        lx0, ly0 = gx // F, gy // F
        a_sub = np.full(m.shape, -1e9, np.float32)
        for yy in range(0, nh, F):
            for xx in range(0, nw, F):
                cx, cy = (gx + xx) // F, (gy + yy) // F
                if 0 <= cx < W and 0 <= cy < H:
                    a_sub[yy:yy + F, xx:xx + F] = adm[cy, cx]
        behind = float((m & (a_sub > zb + 1)).sum()) / max(1, int(m.sum()))
        nearer, painted = set(), set()
        for oi, ov in enumerate(tov):
            if ov.camNdx != 0 or not ov.sprites:
                continue
            ox, oy = th.bounds[2] + ov.orgX, th.bounds[3] + ov.orgY
            for s in ov.sprites:
                tx, ty, tz = ox + s.offX, oy + s.offY, th.bounds[0] + ov.orgZ + s.depth
                # the tile in art px, intersected with the prop
                ax0, ay0 = max(tx * F, gx), max(ty * F, gy)
                ax1, ay1 = min((tx + 16) * F, gx + nw), min((ty + 16) * F, gy + nh)
                if ax1 <= ax0 or ay1 <= ay0:
                    continue
                sub = src[ay0 - gy:ay1 - gy, ax0 - gx:ax1 - gx]
                if not (sub[..., 3] > 127).any():
                    continue
                if s.trans:
                    continue                            # a light layer: it will tint the prop like the room
                if oi not in target["visible"] or oi in target["anim"] or tz <= zb:
                    nearer.add((oi, "anim" if oi in target["anim"] else
                                "hidden" if oi not in target["visible"] else f"nearer z={tz}"))
                    continue
                if oi not in layers:
                    layers[oi] = np.asarray(Image.open(proj / "repaint" / f"Overlay{oi}.png").convert("RGBA")).copy()
                lay = layers[oi]
                lx, ly = ax0 - ox * F, ay0 - oy * F
                dst = lay[ly:ly + sub.shape[0], lx:lx + sub.shape[1]].astype(np.float32)
                a = sub[..., 3:4] / 255.0
                opaque = dst[..., 3:4] > 127
                rgb = np.where(opaque, a * sub[..., :3] + (1 - a) * dst[..., :3], sub[..., :3])
                alpha = np.where(opaque, 255.0, np.where(a >= 0.5, 255.0, dst[..., 3:4]))
                lay[ly:ly + sub.shape[0], lx:lx + sub.shape[1]] = np.concatenate([rgb, alpha], axis=2).round().clip(0, 255)
                painted.add(oi)
        report.append(f"{prop['donor']} ov{prop['overlay']} -> at ({bx}, {by}): scale x{scale:.3f} "
                      f"(person {hd:.1f}px at the prop in the donor, {ht:.1f}px here; floor height {floor_t:.0f}, nearest walkmesh "
                      f"point {dist_t:.0f}px away, floor point {'ON' if on_mesh else 'off'} the walkmesh), "
                      f"floor depth {zb:.0f}, painted layers {sorted(painted)}, left alone {sorted(nearer)}, "
                      f"{100 * behind:.1f}% of it could have an actor BEHIND it")
    for line in report:
        print(line)
    if dry:
        return
    for oi, lay in layers.items():
        Image.fromarray(lay, "RGBA").save(proj / "repaint" / f"Overlay{oi}.png")
    print(f"painted {len(layers)} layer(s) in {proj / 'repaint'}; now run: ff9mapkit repaint-native {proj} --pack")
    before.save(HERE / "out" / f"bench_{name}_before.png")


if __name__ == "__main__":
    main(sys.argv[1:])


def render(proj, target, layers=None, with_light=True):
    """The project's room from its repaint layers (art scale), far to near, light layers approximated."""
    tdata = (proj / "scene.bgs.bytes").read_bytes()
    th, tov = bgs.parse_overlays(tdata)
    bgs.resolve_sprites(tdata, tov, 2048, 64)
    F = 4
    W, H = target["canvas"][0]
    out = np.zeros((H * F, W * F, 3), np.float32)
    tiles = []
    for oi, ov in enumerate(tov):
        if ov.camNdx != 0 or oi not in target["visible"]:
            continue
        ox, oy = th.bounds[2] + ov.orgX, th.bounds[3] + ov.orgY
        for s in ov.sprites:
            tiles.append((th.bounds[0] + ov.orgZ + s.depth, oi, ox, oy, s))
    imgs = {}
    for z, oi, ox, oy, s in sorted(tiles, key=lambda t: -t[0]):
        if s.trans and not with_light:
            continue
        if oi not in imgs:
            imgs[oi] = (layers or {}).get(oi)
            if imgs[oi] is None:
                imgs[oi] = np.asarray(Image.open(proj / "repaint" / f"Overlay{oi}.png").convert("RGBA"))
        cell = imgs[oi][s.offY * F:(s.offY + 16) * F, s.offX * F:(s.offX + 16) * F].astype(np.float32)
        x0, y0 = (ox + s.offX) * F, (oy + s.offY) * F
        x1, y1 = min(W * F, x0 + cell.shape[1]), min(H * F, y0 + cell.shape[0])
        if x0 < 0 or y0 < 0 or x1 <= x0 or y1 <= y0:
            continue
        cell = cell[:y1 - y0, :x1 - x0]
        a = cell[..., 3:4] / 255.0
        dst = out[y0:y1, x0:x1]
        if s.trans:                                     # additive-ish light (abr 1): a preview, not the shader
            out[y0:y1, x0:x1] = dst + a * cell[..., :3] if s.alpha == 1 else dst
        else:
            out[y0:y1, x0:x1] = a * cell[..., :3] + (1 - a) * dst
    return Image.fromarray(out.clip(0, 255).astype(np.uint8), "RGB")

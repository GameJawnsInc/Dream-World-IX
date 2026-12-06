#!/usr/bin/env python3
"""Shared readers for the field-art census (cameras, tiles, occluder pieces, composites).

Everything is read from the user's own install through the kit (``extract.find_field``), and every
pixel measurement uses the BASE p0data atlas (the vanilla art, exact pixels), never a mod's upscaled
atlas: the "is the back plate a copy of this prop" test is a pixel-identity test, and an upscaler that
ran on each layer separately would blur that answer.

Frames (all LOGICAL px, the camera's own canvas, top-left origin, y down):
    tile x/y = scene.org + overlay.org + sprite.off          (BGSCENE_DEF.cs:592)
    tile z   = scene.orgZ + overlay.orgZ + sprite.depth       (BGSCENE_DEF.cs:1914)  smaller = nearer
    actor z  = res.z / 4 + camera.depthOffset                 (cam.depth)
"""
from __future__ import annotations

import math

import numpy as np

import ff9mapkit.extract as X
from ff9mapkit.scene import bgi, bgs, cam

HUMAN_H = 560.0          # world units, the laying-out skill's human height
SAME_TOL = 8             # max per-channel difference still called "the same pixel"
TS_CANDIDATES = (32, 64, 16)


# --------------------------------------------------------------------------- loading
def _tile_size(n_sprites: int, w: int, h: int) -> int | None:
    """The atlas tile size whose grid holds exactly this field's sprites: the candidate whose LAST used
    row is the last row that fits (a smaller tile size leaves whole empty rows below)."""
    fits = []
    for ts in TS_CANDIDATES:
        cpr = w // (ts + 4)
        if not cpr:
            continue
        rows = math.ceil(n_sprites / cpr)
        if rows * (ts + 4) <= h + 4:
            fits.append((h // (ts + 4) - rows, ts))      # spare rows; fewest = tightest
    return min(fits)[1] if fits else None


def load_field(tok: str, pixels: bool = False) -> dict:
    _path, folder, roles, env = X.find_field(tok)
    with X.env_lock:
        data = X._raw_bytes(env.container[roles["bgs"]].read())
        walk = X._raw_bytes(env.container[roles["bgi"]].read()) if "bgi" in roles else None
        tex = env.container[roles["atlas"]].read() if "atlas" in roles else None
        atlas = np.asarray(tex.image.convert("RGBA")) if (tex is not None and pixels) else None
        size = (int(tex.m_Width), int(tex.m_Height)) if tex is not None else None
    h, overlays = bgs.parse_overlays(data)
    cams = bgs.parse_cameras(data)
    n = sum(o.spriteCount for o in overlays)
    ts = _tile_size(n, *size) if size else None
    if ts:
        bgs.resolve_sprites(data, overlays, size[0], ts)
    else:                                               # geometry only (cells unused)
        bgs.resolve_sprites(data, overlays, 2048, 32)
    visible = bgs.overlays_visible_at_load(data)
    anim = {t for frames in bgs.parse_anim_frames(data) for (t, _hold) in frames}
    sox, soy, soz = h.bounds[2], h.bounds[3], h.bounds[0]
    tiles = []                                          # (ov, cam, x, y, z, blend, alpha, ax, ay)
    for i, o in enumerate(overlays):
        for s in o.sprites:
            tiles.append((i, o.camNdx, sox + o.orgX + s.offX, soy + o.orgY + s.offY,
                          soz + o.orgZ + s.depth, int(s.trans), int(s.alpha), s.atlasX, s.atlasY))
    mesh = None
    if walk:
        try:
            mesh = bgi.BgiWalkmesh.from_bytes(walk)
        except Exception:                               # noqa: BLE001 - a field with an odd walkmesh still counts
            mesh = None
    area, mapid = X.parse_fbg_folder(folder)
    f = {"folder": folder, "area": area, "mapid": mapid, "zone": mapid.split("_")[0],
         "data": data, "header": h, "overlays": overlays, "cams": cams, "tiles": tiles,
         "visible": visible, "anim": anim, "atlas": atlas, "atlas_size": size, "ts": ts,
         "n_sprites": n, "mesh": mesh,
         "canvas": [tuple(c.range) for c in cams]}
    f["samples"] = _walk_samples(mesh)
    f["camdesc"] = [cam_descriptor(c, f["samples"]) for c in cams]
    return f


def _walk_samples(mesh):
    """World points on the walkmesh: every vertex plus every triangle centroid, and the triangles."""
    if mesh is None:
        return None
    try:
        wv = [(v.x, v.y, v.z) if hasattr(v, "x") else tuple(v) for v in mesh.world_verts()]
        tris = [tuple(t.vtx) for t in mesh.tris]
    except Exception:                                   # noqa: BLE001
        return None
    pts = list(wv)
    for a, b, c in tris:
        pts.append(tuple((wv[a][k] + wv[b][k] + wv[c][k]) / 3.0 for k in range(3)))
    return {"verts": wv, "tris": tris, "pts": pts}


# --------------------------------------------------------------------------- cameras
def cam_key(c) -> tuple:
    """Everything that decides where a world point lands: two fields with one key share one view."""
    return (c.proj, tuple(tuple(r) for r in c.r), tuple(c.t), tuple(c.range), tuple(c.centerOffset))


def cam_descriptor(c, samples) -> dict:
    d = cam.decompose(c)
    R = d["R_ortho"]
    out = {"proj": c.proj, "range": list(c.range), "pitch": round(cam.pitch_deg(c), 2),
           "yaw": round(cam.yaw_deg(c), 2),
           "roll": round(math.degrees(math.asin(max(-1.0, min(1.0, R[0][1])))), 2),
           "k": round(d["k"], 4), "fov": round(d["fov_x_deg"], 2) if d["fov_x_deg"] else None,
           "depthOffset": c.depthOffset}
    try:
        hz = cam.horizon_canvas_y(c)
        out["horizon"] = None if math.isinf(hz) else round(hz / max(1, c.range[1]), 3)
    except Exception:                                   # noqa: BLE001
        out["horizon"] = None
    if not samples:
        return out
    pf = cam.canvas_projector(c, depth=True)
    w, h = c.range
    heights, scales, depths = [], [], []
    for (x, y, z) in samples["pts"]:
        cx, cy, rz = pf(x, y, z)
        if rz <= 1 or not (0 <= cx <= w and 0 <= cy <= h):
            continue
        heads = [pf(x, y + s * HUMAN_H, z)[1] for s in (1, -1)]
        heights.append(cy - min(heads))
        scales.append(c.proj / rz)
        depths.append(rz)
    out["on_canvas"] = len(heights)
    if heights:
        q = lambda a, p: float(np.percentile(a, p))     # noqa: E731
        out.update(human_px=round(q(heights, 50), 2), human_px_far=round(q(heights, 10), 2),
                   human_px_near=round(q(heights, 90), 2), scale=round(q(scales, 50), 5),
                   depth=round(q(depths, 50), 1))
    return out


def actor_depth_map(c, samples):
    """Per canvas pixel, the FARTHEST depth an actor standing somewhere on the walkmesh can have while
    its body (feet to head) covers that pixel; -inf where no actor ever draws. A tile nearer than this
    can hide an actor: it is an occluder."""
    from PIL import Image, ImageDraw
    w, h = c.range
    img = Image.new("F", (max(1, w), max(1, h)), -1e9)
    if not samples:
        return np.asarray(img)
    pf = cam.canvas_projector(c, depth=True)
    feet, head = [], []
    for (x, y, z) in samples["verts"]:
        cx, cy, rz = pf(x, y, z)
        hy = min(pf(x, y + s * HUMAN_H, z)[1] for s in (1, -1))
        feet.append((cx, cy, rz))
        head.append((cx, hy))
    polys = []
    for (a, b, cc) in samples["tris"]:
        if min(feet[a][2], feet[b][2], feet[cc][2]) <= 1:
            continue
        pts = [(feet[i][0], feet[i][1]) for i in (a, b, cc)] + [head[i] for i in (a, b, cc)]
        if any(abs(p[0]) > 20000 or abs(p[1]) > 20000 for p in pts):
            continue
        dz = max(feet[a][2], feet[b][2], feet[cc][2]) / 4.0 + c.depthOffset
        polys.append((dz, _hull(pts)))
    dr = ImageDraw.Draw(img)
    for dz, hull in sorted(polys, key=lambda p: p[0]):  # ascending: the farthest is drawn last, so it wins
        if len(hull) >= 3:
            dr.polygon(hull, fill=float(dz))
    return np.asarray(img)


def _hull(pts):
    pts = sorted(set((round(x, 2), round(y, 2)) for x, y in pts))
    if len(pts) < 3:
        return pts
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])  # noqa: E731
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


# --------------------------------------------------------------------------- pixels
def _cell(f, ax, ay):
    """One tile as 16x16 RGBA float (box-averaged from the atlas cell)."""
    ts = f["ts"]
    k = ts // bgs.TILE
    c = f["atlas"][ay:ay + ts, ax:ax + ts].astype(np.float32)
    if c.shape[0] != ts or c.shape[1] != ts:
        return None
    return c.reshape(16, k, 16, k, 4).mean(axis=(1, 3))


def _static(f, ov) -> bool:
    """An overlay that is simply part of the room as it loads: shown, and not an animation frame."""
    return ov in f["visible"] and ov not in f["anim"]


def composite(f, cam: int = 0, static_only: bool = False):
    """The room as it looks on load from camera ``cam`` (opaque tiles only), as a PIL RGB image."""
    from PIL import Image
    rgb, _mask = _composite_arrays(f, cam, static_only)
    return Image.fromarray(rgb.clip(0, 255).astype(np.uint8), "RGB")


def _composite_arrays(f, camndx, static_only=False):
    w, h = f["canvas"][camndx]
    rgb = np.zeros((h, w, 3), np.float32)
    mask = np.zeros((h, w), bool)
    order = sorted((t for t in f["tiles"] if t[1] == camndx and not t[5] and t[0] in f["visible"]
                    and (not static_only or t[0] not in f["anim"])), key=lambda t: -t[4])
    for t in order:
        _blit(f, t, rgb, mask)
    return rgb, mask


def _clip(x, y, w, h):
    x0, y0, x1, y1 = max(0, x), max(0, y), min(w, x + 16), min(h, y + 16)
    if x1 <= x0 or y1 <= y0:
        return None
    return x0, y0, x1, y1, x0 - x, y0 - y


def _blit(f, t, rgb, mask):
    h, w = mask.shape
    r = _clip(t[2], t[3], w, h)
    cell = _cell(f, t[7], t[8]) if r else None
    if cell is None:
        return
    x0, y0, x1, y1, ox, oy = r
    sub = cell[oy:oy + (y1 - y0), ox:ox + (x1 - x0)]
    op = sub[..., 3] > 127
    rgb[y0:y1, x0:x1][op] = sub[..., :3][op]
    mask[y0:y1, x0:x1] |= op


def tile_descriptors(f):
    """A 48-number fingerprint (the tile as 4x4 RGB means) of every fully opaque tile, as a uint8
    array ``(n, 48)``. Tolerant on purpose: the shipped atlas is block-compressed, so two cuts of the
    same picture never share exact bytes and an exact hash finds nothing (measured: 0.2% reuse, while
    whole rooms known to be the same view differed only by compression noise)."""
    out = []
    for t in f["tiles"]:
        if t[5]:
            continue
        c = _cell(f, t[7], t[8])
        if c is None or c[..., 3].min() < 250:
            continue
        out.append(c[..., :3].reshape(4, 4, 4, 4, 3).mean(axis=(1, 3)).reshape(48))
    return np.asarray(out, np.float32).round().clip(0, 255).astype(np.uint8).reshape(-1, 48)


# --------------------------------------------------------------------------- pieces
def pieces(f) -> list:
    """The connected pieces of the art that are NOT simply the back plate.

    kind "occluder": opaque tiles nearer than an actor can stand behind (connected within one overlay)
    kind "light":    blended tiles (the game's own light / shadow layers)
    kind "plate":    everything else, one row per overlay (the back plate; never in front of an actor)

    With pixels loaded each piece also carries ``under_cov`` (how much of its opaque area has other
    static art behind it) and ``under_same`` (how much of that hidden art is pixel-identical to the
    piece, i.e. the plate is a COPY of the prop, not a clean plate)."""
    out = []
    px = f["atlas"] is not None and f["ts"]
    for camndx, c in enumerate(f["cams"]):
        w, h = c.range
        tiles = [t for t in f["tiles"] if t[1] == camndx]
        if not tiles or w <= 0 or h <= 0:
            continue
        adm = actor_depth_map(c, f["samples"])
        have_actor = bool((adm > -1e8).any())
        zfar = max(t[4] for t in tiles)
        meas = {}
        if px:                                          # walk far -> near, measuring each tile against what is behind
            rgb = np.zeros((h, w, 3), np.float32)
            mask = np.zeros((h, w), bool)
            by_z = {}
            for t in tiles:
                if not t[5]:
                    by_z.setdefault(t[4], []).append(t)
            for z in sorted(by_z, reverse=True):
                for t in by_z[z]:
                    meas[t] = _measure(f, t, rgb, mask)
                for t in by_z[z]:
                    if _static(f, t[0]):
                        _blit(f, t, rgb, mask)
        kinds = {}
        for t in tiles:
            if t[5]:
                kinds[t] = "light"
                continue
            r = _clip(t[2], t[3], w, h)
            if have_actor:
                occ = bool(r) and float(adm[r[1]:r[3], r[0]:r[2]].max()) > t[4] + 1
            else:
                occ = t[4] < zfar
            kinds[t] = "occluder" if occ else "plate"
        groups = {}
        for t in tiles:
            groups.setdefault((t[0], kinds[t]), []).append(t)
        for (ov, kind), ts_ in sorted(groups.items()):
            comps = [ts_] if kind == "plate" else _components(ts_)
            for comp in comps:
                xs, ys, zs = [t[2] for t in comp], [t[3] for t in comp], [t[4] for t in comp]
                bbox = (min(xs), min(ys), max(xs) + 16, max(ys) + 16)
                p = {"cam": camndx, "ov": ov, "kind": kind, "tiles": len(comp), "bbox": bbox,
                     "z": (min(zs), max(zs)), "blend": kind == "light",
                     "active": ov in f["visible"], "anim": ov in f["anim"],
                     "onscreen": bbox[2] > 0 and bbox[3] > 0 and bbox[0] < w and bbox[1] < h,
                     "area_frac": round((bbox[2] - bbox[0]) * (bbox[3] - bbox[1]) / float(w * h), 4),
                     "under_cov": None, "under_same": None, "opaque_px": None}
                if px and kind != "light":
                    n = sum(meas[t][0] for t in comp)
                    cov = sum(meas[t][1] for t in comp)
                    same = sum(meas[t][2] for t in comp)
                    p["opaque_px"] = int(n)
                    p["under_cov"] = round(cov / n, 3) if n else None
                    p["under_same"] = round(same / cov, 3) if cov else None
                p["prop"] = bool(kind == "occluder" and p["active"] and not p["anim"] and p["onscreen"]
                                 and len(comp) >= 2 and p["area_frac"] <= 0.25)
                p["_tiles"] = comp
                out.append(p)
    return out


def _measure(f, t, rgb, mask):
    h, w = mask.shape
    r = _clip(t[2], t[3], w, h)
    cell = _cell(f, t[7], t[8]) if r else None
    if cell is None:
        return (0, 0, 0)
    x0, y0, x1, y1, ox, oy = r
    sub = cell[oy:oy + (y1 - y0), ox:ox + (x1 - x0)]
    op = sub[..., 3] > 127
    cov = op & mask[y0:y1, x0:x1]
    same = cov & (np.abs(sub[..., :3] - rgb[y0:y1, x0:x1]).max(axis=2) <= SAME_TOL)
    return (int(op.sum()), int(cov.sum()), int(same.sum()))


def _components(tiles):
    pos = {}
    for t in tiles:
        pos.setdefault((t[2], t[3]), []).append(t)
    seen, comps = set(), []
    for start in pos:
        if start in seen:
            continue
        seen.add(start)
        stack, comp = [start], []
        while stack:
            x, y = stack.pop()
            comp.extend(pos[(x, y)])
            for dx in (-16, 0, 16):
                for dy in (-16, 0, 16):
                    nb = (x + dx, y + dy)
                    if nb in pos and nb not in seen:
                        seen.add(nb)
                        stack.append(nb)
        comps.append(comp)
    return comps


def plate_image(f, ps, camndx: int = 0):
    """Only the back plate (what is left if every occluder piece is lifted out); holes show magenta."""
    from PIL import Image
    w, h = f["canvas"][camndx]
    rgb = np.zeros((h, w, 3), np.float32)
    rgb[...] = (255, 0, 255)
    mask = np.zeros((h, w), bool)
    plate = [t for p in ps if p["cam"] == camndx and p["kind"] == "plate" and p["active"] for t in p["_tiles"]]
    for t in sorted(plate, key=lambda t: -t[4]):
        _blit(f, t, rgb, mask)
    return Image.fromarray(rgb.clip(0, 255).astype(np.uint8), "RGB")


def piece_overlay_image(f, ps, camndx: int = 0):
    """The composite with each occluder piece tinted (props green, other occluders red, light blue)."""
    from PIL import Image
    rgb, _ = _composite_arrays(f, camndx)
    h, w = rgb.shape[:2]
    tint = {"prop": (0, 255, 0), "occluder": (255, 0, 0), "light": (0, 80, 255)}
    for p in ps:
        if p["cam"] != camndx or p["kind"] == "plate" or not p["active"]:
            continue
        col = np.array(tint["prop" if p["prop"] else p["kind"]], np.float32)
        for t in p["_tiles"]:
            r = _clip(t[2], t[3], w, h)
            if r:
                rgb[r[1]:r[3], r[0]:r[2]] = rgb[r[1]:r[3], r[0]:r[2]] * 0.5 + col * 0.5
    return Image.fromarray(rgb.clip(0, 255).astype(np.uint8), "RGB")

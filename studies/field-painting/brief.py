#!/usr/bin/env python3
"""The paint brief for one room: everything to load into Photoshop before the first stroke.

    py studies/field-painting/brief.py <project>/<name>.field.toml --mood lb_ttl ms_ktn

Writes ``<project>/paint_brief/``:
    setup.import.jsx            Photoshop: File > Scripts > Browse... builds the starting document
    setup_*.png                 the kit's own trace-over template (floor grid, outline, heights, content)
    setup_preview.png           all the guide layers flattened, to look at without Photoshop
    persp_cross.png             perspective lines: across the floor (world x)
    persp_depth.png             perspective lines: into the room (world z)
    persp_vertical.png          perspective lines: true verticals
    persp_horizon.png           the horizon, when it is on the canvas
    scale_people.png            a standing person at a lattice of floor spots, with the layer depth there
    board_camera.png            real rooms seen from nearly this camera      (game art: stays local)
    board_mood.png              the mood rooms at full size with their colours (game art: stays local)
    mood_<n>_<room>.png         each mood room alone, full size               (game art: stays local)
    palette.png / palette.aco   the mood rooms' main colours, as a strip and as Photoshop swatches
    brief.json                  every number above, and the targets check.py reads

``--mood`` names the real rooms whose light and colour you are aiming at (any text ``ff9mapkit
find-rooms`` would match). Without it the three nearest camera matches stand in.
Every picture and number comes from the art the INSTALL shows (a mod's upscaled atlas when one is
active). Needs out/census.json (studies/field-art-pastiche/census.py, cameras only) and out/style.json
(measure.py).

THE TARGETS, FOR A LANE WITH NO INSTALL (a cloud session rendering the art pass):

    py studies/field-painting/brief.py <toml> --mood ... --out DIR --export-targets targets.json
    py studies/field-painting/brief.py --from-brief DIR --export-targets targets.json     # an existing brief

``targets.json`` is the part of brief.json that the grade (artpass/finish.py ``--targets``) and check.py
(``--targets``) read, and nothing else: per number, the band the mood rooms span and the band most of the game
sits in (out/style.json's, already folded in), the canvas size, and each mood room's folder name with its two
quarter values (check.py's three-value sheet). No picture, palette or colour of the game's goes in it. The
second form reads only the brief.json, not the install.
"""
import argparse
import json
import math
import os
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import numpy as np
import paintlib as P
from PIL import Image, ImageDraw, ImageFont

CENSUS = HERE.parent / "field-art-pastiche" / "out" / "census.json"
STYLE = HERE / "out" / "style.json"
HUMAN_H = 560.0
S = 4                                    # canvas pixels per game pixel
COL = {"cross": (255, 120, 60, 255), "depth": (70, 200, 255, 255), "vertical": (120, 255, 120, 255),
       "horizon": (255, 60, 200, 255), "people": (255, 235, 90, 255)}
TARGET_KEYS = ("v02", "v10", "v25", "v50", "v75", "v90", "v98", "dark_share", "bright_share", "s50", "s90",
               "warm_share", "temp_light", "temp_shadow", "step_mean", "hard_edge_share", "flat_share",
               "pixel_detail", "fine_detail")
TARGETS_KIND = "ff9mapkit.paint-targets/1"


def export_targets(brief):
    """The numbers a lane with no install needs from a brief: see the module's THE TARGETS. Refuses a brief with no
    targets (one made without out/style.json), since a grade or a check against nothing would pass anything."""
    tg = brief.get("targets")
    if not tg:
        raise SystemExit("this brief has no targets: run measure.py (out/style.json), then the brief again")
    return {"kind": TARGETS_KIND, "field": brief.get("field"), "canvas": list(brief["canvas"]),
            "game_pixel": brief["game_pixel"],
            "mood": [{"folder": m["folder"], "v25": m["v25"], "v75": m["v75"]} for m in brief.get("mood", [])],
            "targets": {k: {"mood": v.get("mood"), "game": v.get("game")} for k, v in tg.items() if k in TARGET_KEYS}}


def write_targets(brief, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(export_targets(brief), indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"targets -> {path}  ({len(brief['targets'])} numbers, mood rooms: "
          f"{', '.join(m['folder'] for m in brief.get('mood', [])) or 'none'})")


def font(px):
    for name in ("arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, px)
        except OSError:
            pass
    return ImageFont.load_default()


# --------------------------------------------------------------------------- the project's camera and floor
def load_project(toml_path):
    from ff9mapkit.scene import bgi, guide

    from ff9mapkit import build
    project = build.FieldProject.load(str(toml_path))
    cams = build.resolve_cameras(project)
    if not cams:
        raise SystemExit("the field.toml has no [camera]")
    cam0 = cams[0]
    c0 = (build.camera_cfgs(project) or [{}])[0]
    fr = c0.get("frame") or {}
    frame = None
    if "borrow" not in c0 or fr:
        try:
            frame = guide.frame_floor(cam0, back_canvas_y=float(fr.get("back", 205)),
                                      front_canvas_y=float(fr.get("front", 432)))
        except ValueError:
            frame = None
    verts = tris = None
    try:
        wm = project.raw.get("walkmesh", {}) or {}
        ref = wm.get("bgi") or wm.get("reference")
        data = project.path(ref).read_bytes() if ref else build.resolve_walkmesh(project, cam0)
        mesh = bgi.BgiWalkmesh.from_bytes(data)
        # the engine negates walkmesh y before projecting; the kit's content frame is y up
        verts = [(float(v[0]), -float(v[1]), float(v[2])) for v in
                 [((v.x, v.y, v.z) if hasattr(v, "x") else tuple(v)) for v in mesh.world_verts()]]
        tris = [tuple(t.vtx) for t in mesh.tris]
    except Exception as e:                               # noqa: BLE001
        print(f"note: no walkmesh read ({e}); the scale figures are skipped")
    return project, cam0, frame, verts, tris


def floor_points(verts, tris, n=5):
    """A lattice of points ON the walkmesh: [(x, y, z), ...]."""
    xs, zs = [v[0] for v in verts], [v[2] for v in verts]
    out = []
    for i in range(n):
        for j in range(n):
            x = min(xs) + (i + 0.5) * (max(xs) - min(xs)) / n
            z = min(zs) + (j + 0.5) * (max(zs) - min(zs)) / n
            for a, b, c in tris:
                (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = verts[a], verts[b], verts[c]
                den = (z1 - z2) * (x0 - x2) + (x2 - x1) * (z0 - z2)
                if abs(den) < 1e-9:
                    continue
                l0 = ((z1 - z2) * (x - x2) + (x2 - x1) * (z - z2)) / den
                l1 = ((z2 - z0) * (x - x2) + (x0 - x2) * (z - z2)) / den
                l2 = 1 - l0 - l1
                if min(l0, l1, l2) >= -1e-6:
                    out.append((x, l0 * y0 + l1 * y1 + l2 * y2, z))
                    break
    return out


def descriptor(cam, verts, tris):
    """The same camera numbers the census holds for every real room."""
    import censuslib as L
    samples = None
    if verts:
        pts = list(verts) + [tuple(sum(verts[i][k] for i in t) / 3.0 for k in range(3)) for t in tris]
        samples = {"verts": verts, "tris": tris, "pts": pts}
    return L.cam_descriptor(cam, samples)


# --------------------------------------------------------------------------- perspective
def vanishing(cam, d):
    """Where world direction ``d`` vanishes on the canvas: ``("point", x, y)``, or
    ``("parallel", ux, uy)`` when lines along ``d`` stay parallel in the picture."""
    Rf = cam.Rf()
    v = (d[0], -d[1], d[2])
    a = [sum(Rf[i][k] * v[k] for k in range(3)) for i in range(3)]
    if a[2] < 0:
        a = [-x for x in a]
    cx = cam.centerOffset[0] + cam.range[0] / 2.0
    cy = cam.range[1] / 2.0 + cam.centerOffset[1]
    if abs(a[2]) < 1e-4 * max(abs(a[0]), abs(a[1]), 1e-9):
        n = math.hypot(a[0], a[1])
        return ("parallel", a[0] / n, a[1] / n)
    x, y = cx + a[0] * cam.proj / a[2], cy + a[1] * cam.proj / a[2]
    if max(abs(x), abs(y)) > 60000:                      # so far away the fan is parallel on the canvas
        n = math.hypot(x - cx, y - cy)
        return ("parallel", (x - cx) / n, (y - cy) / n)
    return ("point", x, y)


def fan(size, vp, colour, n=22, width=2):
    """A transparent layer of lines that all run toward one vanishing point."""
    W, H = size
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    reach = 3.0 * (W + H)
    if vp[0] == "parallel":
        ux, uy = vp[1], vp[2]
        nx, ny = -uy, ux
        span = abs(nx) * W + abs(ny) * H
        for i in range(n + 1):
            o = (i / n - 0.5) * span
            px, py = W / 2 + nx * o, H / 2 + ny * o
            dr.line([(px - ux * reach, py - uy * reach), (px + ux * reach, py + uy * reach)], fill=colour, width=width)
        return im
    x, y = vp[1] * S, vp[2] * S
    if 0 <= x <= W and 0 <= y <= H:
        angs = [2 * math.pi * i / (2 * n) for i in range(2 * n)]
    else:
        base = math.atan2(H / 2 - y, W / 2 - x)
        rel = [((math.atan2(cy - y, cx - x) - base + math.pi) % (2 * math.pi)) - math.pi
               for cx, cy in ((0, 0), (W, 0), (0, H), (W, H))]
        angs = [base + min(rel) + (max(rel) - min(rel)) * i / n for i in range(n + 1)]
    far = math.hypot(x - W / 2, y - H / 2) + reach
    for a in angs:
        dr.line([(x, y), (x + math.cos(a) * far, y + math.sin(a) * far)], fill=colour, width=width)
    return im


def people_layer(cam, size, pts):
    """A standing person (560 units tall) at each floor spot, labelled with the layer depth there."""
    from ff9mapkit.scene import cam as C
    pf = C.canvas_projector(cam)
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    f = font(24)
    rows = []
    for (x, y, z) in pts:
        fx, fy = pf(x, y, z)
        hx, hy = pf(x, y + HUMAN_H, z)
        if not (0 <= fx <= cam.range[0] and 0 <= fy <= cam.range[1]):
            continue
        tall = math.hypot(hx - fx, hy - fy)
        depth = C.depth((x, y, z), cam)
        rows.append({"world": [round(x), round(y), round(z)], "canvas": [round(fx, 1), round(fy, 1)],
                     "person_px": round(tall, 1), "depth": round(depth)})
        a, b = (fx * S, fy * S), (hx * S, hy * S)
        ux, uy = (b[0] - a[0]) / max(tall * S, 1e-6), (b[1] - a[1]) / max(tall * S, 1e-6)
        nx, ny = -uy, ux
        w = tall * S * 0.16                              # shoulders about a third of the height across
        body = [(a[0] - nx * w * 0.6, a[1] - ny * w * 0.6), (a[0] + nx * w * 0.6, a[1] + ny * w * 0.6),
                (a[0] + ux * tall * S * 0.8 + nx * w, a[1] + uy * tall * S * 0.8 + ny * w),
                (a[0] + ux * tall * S * 0.8 - nx * w, a[1] + uy * tall * S * 0.8 - ny * w)]
        dr.polygon(body, outline=COL["people"])
        hr = tall * S * 0.1
        hc = (a[0] + ux * tall * S * 0.9, a[1] + uy * tall * S * 0.9)
        dr.ellipse([hc[0] - hr, hc[1] - hr, hc[0] + hr, hc[1] + hr], outline=COL["people"])
        dr.line([(a[0] - 10, a[1]), (a[0] + 10, a[1])], fill=COL["people"], width=3)
        dr.text((a[0] + 12, a[1] - 10), str(round(depth)), fill=COL["people"], font=f)
    return im, rows


# --------------------------------------------------------------------------- reference boards
def camera_matches(desc, census, k=12, per_zone=2):
    """Real rooms seen from nearly this camera, nearest first."""
    out = []
    for folder, rec in census.items():
        c = (rec.get("cams") or [None])[0]
        if not c or not c.get("human_px") or not desc.get("human_px"):
            continue
        d = (abs(c["pitch"] - desc["pitch"]) / 3.0
             + abs(math.log(c["human_px"] / desc["human_px"])) / 0.15
             + abs((c.get("fov") or 0) - (desc.get("fov") or 0)) / 15.0
             + abs(c.get("roll", 0)) / 3.0)
        out.append((d, folder, rec["zone"], c))
    out.sort(key=lambda t: t[0])
    seen, picks = {}, []
    for d, folder, zone, c in out:
        if seen.get(zone, 0) >= per_zone:
            continue
        seen[zone] = seen.get(zone, 0) + 1
        picks.append({"folder": folder, "zone": zone, "score": round(d, 2), "pitch": c["pitch"],
                      "person_px": c["human_px"], "fov": c.get("fov")})
        if len(picks) >= k:
            break
    return picks


def _label(dr, xy, text, f):
    dr.rectangle([xy[0], xy[1], xy[0] + dr.textlength(text, font=f) + 8, xy[1] + f.size + 6], fill=(0, 0, 0))
    dr.text((xy[0] + 4, xy[1] + 2), text, fill=(240, 240, 240), font=f)


def camera_board(picks, path, cell=(560, 470), cols=4):
    """Real rooms seen from nearly this camera, in the art the install shows."""
    f = font(16)
    rows = (len(picks) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell[0], rows * cell[1]), (28, 28, 28))
    dr = ImageDraw.Draw(sheet)
    for i, p in enumerate(picks):
        x, y = (i % cols) * cell[0], (i // cols) * cell[1]
        try:
            room = P.load_room(p["folder"])
            plate, lit, _mask, _light = P.room_arrays(room, 0, full=True)
            if P.value(lit).mean() < 0.5 * P.value(plate).mean():   # a blackout layer its script normally hides
                lit = plate
            im = Image.fromarray(lit.clip(0, 255).astype(np.uint8), "RGB")
            im.thumbnail((cell[0] - 8, cell[1] - 34), Image.LANCZOS)
            sheet.paste(im, (x + 4, y + 30))
        except Exception as e:                           # noqa: BLE001
            print(f"note: no picture for {p['folder']} ({e})")
        _label(dr, (x + 4, y + 2), f"{p['folder'].split('_', 2)[2]}  pitch {p['pitch']:.0f}  person {p['person_px']:.0f}px", f)
    sheet.save(path)


def mood_rooms(tokens):
    """Load each mood room as the player sees it, in the art the install shows:
    [(folder, rgb at game size uint8, mask, stats, rgb at full size uint8)]."""
    out = []
    for tok in tokens:
        f = P.load_room(tok)
        _plate, lit, mask, _light = P.room_arrays(f, 0)
        _p, full, _m, _l = P.room_arrays(f, 0, full=True)
        st = P.picture_stats(lit, mask)
        st["accents"] = P.accents(lit[mask])
        st["art"], st["install_scale"] = f["art"], f["k"]
        if f["k"] >= 2:
            st["fine_detail"] = P.fine_detail(full, f["k"])
        out.append((f["folder"], lit.clip(0, 255).astype(np.uint8), mask, st, full.clip(0, 255).astype(np.uint8)))
    return out


def mood_board(rooms, pal, path):
    """The mood rooms at full size, side by side, each over its own colours, above the pooled palette."""
    f = font(22)
    W = sum(r[4].shape[1] + 12 for r in rooms)
    H = max(r[4].shape[0] for r in rooms) + 230
    sheet = Image.new("RGB", (max(W, 640), H), (28, 28, 28))
    dr = ImageDraw.Draw(sheet)
    x = 6
    for folder, _rgb, _mask, st, full in rooms:
        im = Image.fromarray(full, "RGB")
        sheet.paste(im, (x, 40))
        _label(dr, (x, 4), f"{folder.split('_', 2)[2]}  values {st['v10']:.0f} / {st['v50']:.0f} / {st['v90']:.0f}"
                           f"  sat {st['s50']:.0f}", f)
        sw = im.width / max(1, len(st["palette"]))
        for i, (hx, _share) in enumerate(st["palette"]):
            dr.rectangle([x + i * sw, im.height + 46, x + (i + 1) * sw - 3, im.height + 106], fill=hx)
        x += im.width + 12
    sw = (sheet.width - 12) / max(1, len(pal))
    for i, (hx, _share) in enumerate(pal):
        dr.rectangle([6 + i * sw, H - 100, 6 + (i + 1) * sw - 3, H - 8], fill=hx)
    sheet.save(path)


def write_palette(pal, png, aco):
    sw = 96
    im = Image.new("RGB", (sw * len(pal), sw + 26), (28, 28, 28))
    dr = ImageDraw.Draw(im)
    f = font(13)
    for i, (hx, _share) in enumerate(pal):
        dr.rectangle([i * sw, 0, (i + 1) * sw - 2, sw], fill=hx)
        dr.text((i * sw + 4, sw + 5), hx, fill=(230, 230, 230), font=f)
    im.save(png)
    # Adobe Color Swatch, version 1 then version 2 (version 2 carries the names)
    cols = [tuple(int(hx[i:i + 2], 16) for i in (1, 3, 5)) for hx, _ in pal]
    v1 = struct.pack(">HH", 1, len(cols))
    v2 = struct.pack(">HH", 2, len(cols))
    for n, (r, g, b) in enumerate(cols):
        rec = struct.pack(">HHHHH", 0, r * 257, g * 257, b * 257, 0)
        v1 += rec
        name = f"mood {n + 1:02d}"
        v2 += rec + struct.pack(">I", len(name) + 1) + name.encode("utf-16-be") + b"\x00\x00"
    Path(aco).write_bytes(v1 + v2)


def pooled_palette(rooms, n=16):
    px = np.concatenate([r[1][r[2]] for r in rooms])
    pal = P.palette(px, n)
    return sorted(pal, key=lambda c: float(P.value(np.array([int(c[0][i:i + 2], 16) for i in (1, 3, 5)]))))


def targets(rooms, style):
    """Per number: the band the mood rooms span, and the band most of the game sits in."""
    game = [r["lit"] for r in style.values() if r["lit"].get("coverage", 0) >= 0.5 and "s50" in r["lit"]]
    out = {}
    for key in TARGET_KEYS:
        mood = [r[3][key] for r in rooms if key in r[3]]
        g = [r[key] for r in game if key in r]
        if not g and not mood:
            continue
        out[key] = {"mood": [round(min(mood), 3), round(max(mood), 3)] if mood else None,
                    "game": [round(float(x), 3) for x in np.percentile(g, (5, 95))] if g else None}
    return out


# --------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("field", nargs="?")
    ap.add_argument("--mood", nargs="*", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--export-targets", dest="export_targets", default=None, metavar="JSON",
                    help="also write the numbers-only targets a lane with no install needs (THE TARGETS, above)")
    ap.add_argument("--from-brief", dest="from_brief", default=None, metavar="DIR",
                    help="with --export-targets: take an existing brief (DIR/brief.json) and read nothing else")
    a = ap.parse_args()
    if a.from_brief:
        if not a.export_targets:
            ap.error("--from-brief needs --export-targets")
        write_targets(json.loads((Path(a.from_brief) / "brief.json").read_text(encoding="utf-8")), a.export_targets)
        return
    if not a.field:
        ap.error("give the field.toml (or --from-brief DIR --export-targets JSON)")
    from ff9mapkit.scene import cam as C
    from ff9mapkit.scene import paint
    toml = Path(a.field).resolve()
    out = Path(a.out) if a.out else toml.parent / "paint_brief"
    out.mkdir(parents=True, exist_ok=True)
    project, cam0, frame, verts, tris = load_project(toml)
    size = (cam0.range[0] * S, cam0.range[1] * S)
    desc = descriptor(cam0, verts, tris)

    # 1. the kit's own template, into the same folder
    walk = None
    if verts:
        walk = ([(v[0], -v[1], v[2]) for v in verts], tris)   # render_full_template flips y itself
    items = paint.normalize_content(project.raw, None)
    paint.render_full_template(cam0, frame, items, str(out), basename="setup", walkmesh=walk)
    manifest = json.loads((out / "setup.manifest.json").read_text(encoding="utf-8"))
    entries = manifest["layers"]

    # 2. perspective fans
    axes = {"cross": (1, 0, 0), "depth": (0, 0, 1), "vertical": (0, 1, 0)}
    vps = {}
    for name, d in axes.items():
        vp = vanishing(cam0, d)
        vps[name] = [vp[0], round(vp[1], 2), round(vp[2], 2)]
        fan(size, vp, COL[name][:3] + (200,)).save(out / f"persp_{name}.png")
        entries.append({"file": f"persp_{name}.png", "type": f"perspective {name}", "opacity": 0.35})
    hz = C.horizon_canvas_y(cam0)
    horizon = None if math.isinf(hz) else round(hz, 1)
    if horizon is not None and -8 <= horizon <= cam0.range[1] + 8:
        im = Image.new("RGBA", size, (0, 0, 0, 0))
        ImageDraw.Draw(im).line([(0, horizon * S), (size[0], horizon * S)], fill=COL["horizon"], width=3)
        im.save(out / "persp_horizon.png")
        entries.append({"file": "persp_horizon.png", "type": "horizon", "opacity": 0.8})

    # 3. scale figures and the depth ruler
    ruler = []
    if verts:
        im, ruler = people_layer(cam0, size, floor_points(verts, tris))
        im.save(out / "scale_people.png")
        entries.append({"file": "scale_people.png", "type": "scale people", "opacity": 0.9})
    (out / "setup.import.jsx").write_text(
        paint._photoshop_jsx("setup", size[0], size[1], entries), encoding="utf-8", newline="\n")
    prev = Image.new("RGBA", size, (38, 38, 44, 255))      # what the Photoshop document will look like
    for e in entries:
        lp = out / e["file"]
        if lp.is_file():
            lay = Image.open(lp).convert("RGBA")
            lut = [int(v * float(e.get("opacity", 1))) for v in range(256)]
            lay.putalpha(lay.split()[3].point(lut))
            prev = Image.alpha_composite(prev, lay)
    prev.convert("RGB").resize((size[0] // 2, size[1] // 2), Image.LANCZOS).save(out / "setup_preview.png")

    # 4. boards, palette, targets
    brief = {"field": toml.name, "canvas": list(size), "game_pixel": S, "camera": desc,
             "vanishing": vps, "horizon_canvas_y": horizon, "depth_ruler": ruler}
    picks = []
    if CENSUS.is_file():
        census = json.loads(CENSUS.read_text(encoding="utf-8"))["fields"]
        picks = camera_matches(desc, census)
        camera_board(picks, out / "board_camera.png")
    else:
        print("note: no census.json; run studies/field-art-pastiche/census.py for the camera board")
    brief["camera_matches"] = picks
    mood = a.mood if a.mood else [p["folder"] for p in picks[:3]]
    if mood:
        rooms = mood_rooms(mood)
        pal = pooled_palette(rooms)
        mood_board(rooms, pal, out / "board_mood.png")
        acc = sorted({hx for r in rooms for hx, _ in r[3].get("accents", [])})
        write_palette(pal + [(hx, 0) for hx in acc], out / "palette.png", out / "palette.aco")
        brief["mood"] = [{"folder": r[0], **{k: v for k, v in r[3].items() if k != "hues"}} for r in rooms]
        brief["art"] = sorted({r[3]["art"] for r in rooms})
        for n, r in enumerate(rooms, 1):                 # each mood room on its own, full size, to keep open beside the canvas
            Image.fromarray(r[4], "RGB").save(out / f"mood_{n}_{r[0].split('_', 2)[2]}.png")
        brief["palette"] = [hx for hx, _ in pal]
        brief["accents"] = acc
        if STYLE.is_file():
            brief["targets"] = targets(rooms, json.loads(STYLE.read_text(encoding="utf-8"))["rooms"])
        else:
            print("note: no style.json; run measure.py so check.py has the game-wide bands")
    (out / "brief.json").write_text(json.dumps(brief, indent=1), encoding="utf-8")
    if a.export_targets:
        write_targets(brief, a.export_targets)

    # 5. say it
    print(f"paint brief -> {os.path.relpath(out)}")
    print(f"  canvas {size[0]} x {size[1]} px; one game pixel = {S} canvas px")
    print(f"  camera pitch {desc['pitch']:.1f} deg, lens {desc.get('fov')} deg across")
    if ruler:
        lo, hi = min(r["person_px"] for r in ruler), max(r["person_px"] for r in ruler)
        print(f"  a standing person is {lo * S:.0f} to {hi * S:.0f} canvas px tall ({lo:.0f} to {hi:.0f} game px)")
        print(f"  layer depth on the floor runs {min(r['depth'] for r in ruler)} (front) "
              f"to {max(r['depth'] for r in ruler)} (back)")
    for name in axes:
        v = vps[name]
        where = "stay parallel" if v[0] == "parallel" else f"meet at canvas ({v[1] * S:.0f}, {v[2] * S:.0f})"
        print(f"  {name} lines {where}")
    print("  horizon:", "off the canvas" if horizon is None or not (0 <= horizon <= cam0.range[1])
          else f"canvas row {horizon * S:.0f}", f"(logical row {horizon})")
    if picks:
        print("  nearest real cameras:", ", ".join(p["folder"].split("_", 2)[2] for p in picks[:5]))
    if mood:
        print("  mood rooms:", ", ".join(r[0].split("_", 2)[2] for r in rooms), "| art read:", ", ".join(brief["art"]))


if __name__ == "__main__":
    main()

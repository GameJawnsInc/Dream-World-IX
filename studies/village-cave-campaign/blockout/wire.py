#!/usr/bin/env python3
"""Wire a room's plan into its field: the walkmesh, the scene.toml, and pictures to check them by.

    py studies/village-cave-campaign/blockout/wire.py --room gate        (or --all)

From plans/<key>.py and rooms.py this writes:

    <ROOM>/walkmesh.obj          the walkable floor (the floor the picture is rendered from): flat at y = 0, or at
                                 the plan's heights (planlib's FLOOR HEIGHT), each written as -height: the engine
                                 flips a walkmesh's y (WalkMesh.cs), so y = -300 stands 300 up
    <ROOM>/<room>.scene.toml     PLACEMENT only: camera, walkmesh, layers, spawn and arrivals, and the
                                 position or zone of every named door, NPC, event and marker. The build
                                 overlays it on the hand-written <room>.field.toml by name, so the logic
                                 (who says what, which flag gates a door) is never overwritten here.
    out/<key>/plan.npz           the raster, its distance field and the walkmesh, for the Blender side
    out/<key>/plan.png           the plan from above (+z up): floor, walkmesh, doors, spots
    out/<key>/overlay.png        the walkmesh and every spot projected through the ENGINE's camera over the
                                 rendered picture, once there is one. If the outline does not sit on the
                                 painted floor there, it will not in the game.

A door's destination and entrance come from rooms.py, never from the plan, so the two ends of a door
cannot disagree. Run it before the render (Blender needs plan.npz) and again after finish.py (so the
front pieces get their layers). In a fresh clone, where finish.py's out/<key>/pieces.json and light_layers.json
are missing, the layer boxes are kept from the committed scene.toml (``layer_boxes``), so a rewire there changes
nothing it should not.
"""
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2] / "ff9mapkit"))
import planlib as PL  # noqa: E402
import rooms as RM  # noqa: E402
from ff9mapkit.scene import cam as C  # noqa: E402


def fmt(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, np.integer)):
        return str(int(v))
    if isinstance(v, (float, np.floating)):
        return str(int(round(v))) if abs(v - round(v)) < 1e-6 else f"{v:.1f}"
    if isinstance(v, str):
        return json.dumps(v)
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(fmt(x) for x in v) + "]"
    raise TypeError(type(v))


def quad_ints(q):
    return [[int(round(x)), int(round(z))] for x, z in q]


def write_obj(path, verts, tris, title, heights=None):
    """The walkmesh as an OBJ. ``heights`` (up-positive, one per vert) are written NEGATED: the engine flips a
    walkmesh's y before it draws (WalkMesh.cs ``vertexPos.y *= -1``), so the file's y is down-positive."""
    if heights is None or not np.any(heights):
        head = f"# {title}: the walkable floor. FF9 world coords (x, y, z), flat at y = 0."
        ys = ["0"] * len(verts)
    else:
        head = (f"# {title}: the walkable floor. FF9 world coords (x, y, z); y is the floor's height NEGATED "
                "(the engine flips it: y = -300 stands 300 up).")
        ys = [fmt(-float(h)) if abs(h) >= 0.05 else "0" for h in heights]
    lines = [head, "# Written by blockout/wire.py from the room's plan; edit the plan, not this file.", "o floor_0"]
    lines += [f"v {x:.1f} {y} {z:.1f}" for (x, z), y in zip(verts, ys)]
    lines += [f"f {a + 1} {b + 1} {c + 1}" for a, b, c in tris]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def committed_layers(scene_path):
    """The front-piece and light rows of a committed scene.toml whose PNG is there: ``{"front": {name: box},
    "light": {name: box}}``, each box ``{"position", "size", "z"}`` in game px. A front piece cut into depth slices
    (artpass/finish.py: ``art/front_<name>__NN.png``, one row each) comes back as one box, the slices' union, with its
    rows under ``"slices"`` in the scene.toml's order, each with its own depth."""
    import tomllib
    out = {"front": {}, "light": {}}
    if not scene_path.is_file():
        return out
    for row in tomllib.loads(scene_path.read_text(encoding="utf-8")).get("layers", []):
        img = str(row.get("image", ""))
        m = re.fullmatch(r"art/(front|light)_(.+)\.png", img)
        if not (m and "position" in row and "size" in row and (scene_path.parent / img).is_file()):
            continue
        box = {"position": list(row["position"]), "size": list(row["size"]), "z": row.get("z")}
        sl = re.fullmatch(r"(.+)__(\d+)", m[2]) if m[1] == "front" else None
        if not sl:
            out[m[1]][m[2]] = box
            continue
        whole = out["front"].setdefault(sl[1], {"position": box["position"], "size": box["size"], "slices": []})
        whole["slices"].append({"image": img[len("art/"):], **box})
        (x0, y0), (x1, y1) = whole["position"], [whole["position"][i] + whole["size"][i] for i in (0, 1)]
        x0, y0 = min(x0, box["position"][0]), min(y0, box["position"][1])
        x1, y1 = max(x1, box["position"][0] + box["size"][0]), max(y1, box["position"][1] + box["size"][1])
        whole["position"], whole["size"] = [x0, y0], [x1 - x0, y1 - y0]
    return out


def layer_boxes(room):
    """Where the finish put each front piece and lamp light: ``(pieces, lights, notes)``.

    finish.py records the boxes in out/<key>/pieces.json and light_layers.json. out/ is gitignored, so a fresh clone
    (a cloud lane, the local hand-back) has the committed art and scene.toml but neither file, and rewiring there
    used to drop every front piece and light from the scene.toml without a word. When a file is missing, the boxes
    come from the committed scene.toml instead (the last rewire wrote them from the same files the PNGs came from):
    a front piece keeps its box and takes its depth from the plan as before; a light keeps its box and its depth."""
    pj, lj = room.out / "pieces.json", room.out / "light_layers.json"
    pieces = json.loads(pj.read_text(encoding="utf-8")) if pj.is_file() else None
    lights = json.loads(lj.read_text(encoding="utf-8")) if lj.is_file() else None
    notes = []
    if pieces is None or lights is None:
        kept = committed_layers(room.scene_toml)
        if pieces is None:
            pieces = kept["front"]
            if pieces:
                notes.append(f"no out/{room.key}/pieces.json: {len(pieces)} front piece(s) kept from the committed "
                             f"{room.scene_toml.name} ({', '.join(sorted(pieces))})")
        if lights is None:
            lights = kept["light"]
            if lights:
                notes.append(f"no out/{room.key}/light_layers.json: {len(lights)} light layer(s) kept from the "
                             f"committed {room.scene_toml.name} ({', '.join(sorted(lights))})")
    return pieces, lights, notes


def scene_toml(room, plan, pieces, cam0, lights=None):
    L = [f"# {room.name} -- {room.title}. PLACEMENT ONLY, written by studies/village-cave-campaign/blockout/wire.py",
         "# from plans/" + room.key + ".py and rooms.py. Do not edit: change the plan and re-run "
         + ("wire.py." if RM.OUT.parent == HERE.parent else f"this zone's blockout/hm.py wire --room {room.key}."),
         f"# The logic (dialogue, flags, encounters) is {room.toml.name}, joined to these rows by name.", ""]
    L.append("[camera]")
    for k, v in room.camera.items():
        if k == "scroll":
            continue
        L.append(f"{k} = {f'{v:g}' if isinstance(v, float) else fmt(v)}")       # not rounded: 29.25 stays 29.25
    if "scroll" in room.camera:
        L.append("[camera.scroll]")
        for k, v in room.camera["scroll"].items():
            L.append(f"{k} = {fmt(v)}")
    L += ["", "[walkmesh]", 'obj = "walkmesh.obj"', ""]
    if (room.art / "plate.png").is_file():
        L += ["[[layers]]               # the whole picture: everything a character walks in front of",
              'image = "art/plate.png"', "z = 4000", ""]
        for pid, (name, foot) in sorted(plan.pieces.items()):
            if name not in pieces:
                continue
            pc = pieces[name]
            # depth slices (artpass/finish.py): one layer a slice, each at the depth the render gave that part of the
            # piece, so the engine sorts a walker against it part by part (the README's *Depth-sliced front pieces*)
            for n, sl in enumerate(pc.get("slices", [])):
                L += [f"[[layers]]               # front piece {pid}: {name}, depth slice {n + 1} of {len(pc['slices'])}",
                      f'image = "art/{sl["image"]}"', f"position = {fmt(sl['position'])}", f"size = {fmt(sl['size'])}",
                      f"z = {int(sl['z'])}", ""]
            if pc.get("slices"):
                continue
            z = int(round(C.depth((foot[0], float(plan.height(*foot)), foot[1]), cam0)))
            L += [f"[[layers]]               # front piece {pid}: drawn over a character standing behind {name}",
                  f'image = "art/front_{name}.png"', f"position = {fmt(pc['position'])}", f"size = {fmt(pc['size'])}",
                  f"z = {z}", ""]
        # the lamps' light (artpass/finish.py --unlit): additive, at its light's ground spot, so a character in front
        # of the fire covers it and one behind it is lit (a light kept from the committed scene.toml keeps its z)
        for name, lt in sorted((lights or {}).items()):
            if not (room.art / f"light_{name}.png").is_file():
                continue
            z = (int(round(C.depth((lt["foot"][0], float(plan.height(*lt["foot"])), lt["foot"][1]), cam0)))
                 if "foot" in lt else int(lt["z"]))
            L += [f"[[layers]]               # the {name}'s light, added over what lies behind it",
                  f'image = "art/light_{name}.png"', f"position = {fmt(lt['position'])}", f"size = {fmt(lt['size'])}",
                  f"z = {z}", 'shader = "PSX/FieldMap_Abr_1"', ""]
    (sx, sz), sf = plan.arrivals[0]
    L += ["[player]", f"spawn = {fmt([sx, sz])}", f"face = {sf}", ""]
    inc = RM.incoming(room.key)
    for ent in sorted(e for e in plan.arrivals if e != 0):
        (x, z), f = plan.arrivals[ent]
        src = inc.get(ent)
        why = f"from {RM.ROOMS[src[0]]['name']}" if src else "NO DOOR ARRIVES HERE"
        L += [f"[[player.arrival]]       # entrance {ent}: {why}", f"entrance = {ent}", f"pos = {fmt([x, z])}",
              f"face = {f}", ""]
    for name, zone in plan.exits.items():
        if name not in room.exits:                      # wire() warns of it
            continue
        dst, ent = room.exits[name]
        L += [f"[[gateway]]              # to {RM.ROOMS[dst]['name']} ({RM.ROOMS[dst]['title']})",
              f"name = {fmt(name)}", f"to = {RM.ROOMS[dst]['id']}", f"entrance = {ent}", f"zone = {fmt(quad_ints(zone))}", ""]
    for name, ((x, z), f) in plan.npcs.items():
        L += ["[[npc]]", f"name = {fmt(name)}", f"pos = {fmt([x, z])}", f"face = {f}", ""]
    for name, zone in plan.events.items():
        L += ["[[event]]", f"name = {fmt(name)}", f"zone = {fmt(quad_ints(zone))}", ""]
    for name, (x, z) in plan.markers.items():
        L += ["[[marker]]               # build-inert: a spot the field.toml or the art pass uses",
              f"name = {fmt(name)}", f"pos = {fmt([x, z])}", ""]
    return "\n".join(L).rstrip() + "\n"


def draw_plan(room, plan, mask, x0, z0, verts, tris, loops, path):
    """The plan from above, +z (north, into the picture) UP, cropped to the floor with a margin."""
    pad = 700.0
    bx0, bz0 = verts.min(0) - pad
    bx1, bz1 = verts.max(0) + pad
    for zone in list(plan.exits.values()) + list(plan.events.values()):
        q = np.asarray(zone)
        bx0, bz0 = min(bx0, q[:, 0].min() - 200), min(bz0, q[:, 1].min() - 200)
        bx1, bz1 = max(bx1, q[:, 0].max() + 200), max(bz1, q[:, 1].max() + 200)
    upp = max((bx1 - bx0) / 900.0, (bz1 - bz0) / 900.0)      # world units per pixel
    w, h = int((bx1 - bx0) / upp) + 1, int((bz1 - bz0) / upp) + 1
    H, W = mask.shape
    xs = bx0 + (np.arange(w) + 0.5) * upp
    zs = bz1 - (np.arange(h) + 0.5) * upp
    ci = np.clip(((zs - z0) / PL.CELL).astype(int), 0, H - 1)
    cj = np.clip(((xs - x0) / PL.CELL).astype(int), 0, W - 1)
    sub = mask[ci][:, cj]
    arr = np.zeros((h, w, 3), np.uint8)
    arr[:] = (24, 26, 30)
    arr[sub] = (70, 64, 52)
    if plan.heights:                                   # higher floor drawn lighter, so the levels read at a glance
        X, Z = np.meshgrid(xs, zs)
        hh = plan.height(X, Z)
        lo, hi = float(hh[sub].min()), float(hh[sub].max())
        t = (hh - lo) / max(hi - lo, 1.0)
        lit = np.stack([70 + 110 * t, 64 + 100 * t, 52 + 70 * t], -1).astype(np.uint8)
        arr[sub] = lit[sub]
    im = Image.fromarray(arr, "RGB")
    dr = ImageDraw.Draw(im, "RGBA")
    s = 1.0 / upp

    def P(x, z):
        return ((x - bx0) / upp, (bz1 - z) / upp)
    # a 500-unit grid, so distances can be read off the picture
    for gx in np.arange(math.ceil(bx0 / 500) * 500, bx1, 500):
        dr.line([P(gx, bz0), P(gx, bz1)], fill=(255, 255, 255, 18 if gx else 60))
    for gz in np.arange(math.ceil(bz0 / 500) * 500, bz1, 500):
        dr.line([P(bx0, gz), P(bx1, gz)], fill=(255, 255, 255, 18 if gz else 60))
    for t in tris:
        dr.polygon([P(*verts[i]) for i in t], outline=(150, 130, 90, 255))
    for name, zone in plan.exits.items():
        dr.polygon([P(*q) for q in zone], outline=(255, 80, 60, 255), fill=(255, 80, 60, 60))
        c = np.mean(zone, 0)
        dr.text(P(*c), name, fill=(255, 200, 190))
    for name, zone in plan.events.items():
        dr.polygon([P(*q) for q in zone], outline=(255, 220, 60, 255), fill=(255, 220, 60, 40))
        dr.text(P(*np.mean(zone, 0)), name, fill=(255, 240, 160))
    for ent, ((x, z), f) in plan.arrivals.items():
        px, pz = P(x, z)
        dx, dz = PL.facing_vec(f)
        dr.ellipse([px - 4, pz - 4, px + 4, pz + 4], outline=(80, 220, 255), width=2)
        dr.line([px, pz, px + dx * 12, pz - dz * 12], fill=(80, 220, 255), width=2)
        dr.text((px + 6, pz - 6), f"in{ent}", fill=(160, 240, 255))
    for name, ((x, z), f) in plan.npcs.items():
        px, pz = P(x, z)
        dx, dz = PL.facing_vec(f)
        r = 56 * s
        dr.ellipse([px - r, pz - r, px + r, pz + r], outline=(255, 240, 90), width=2)
        dr.line([px, pz, px + dx * 12, pz - dz * 12], fill=(255, 240, 90), width=2)
        dr.text((px + 6, pz + 2), name, fill=(255, 250, 200))
    for name, (x, z) in plan.markers.items():
        px, pz = P(x, z)
        dr.rectangle([px - 3, pz - 3, px + 3, pz + 3], outline=(255, 255, 255))
        dr.text((px + 5, pz + 2), name, fill=(230, 230, 230))
    for pid, (name, (x, z)) in plan.pieces.items():
        px, pz = P(x, z)
        dr.line([px - 5, pz, px + 5, pz], fill=(200, 120, 255), width=2)
        dr.text((px + 5, pz - 12), f"piece {name}", fill=(220, 180, 255))
    for (x, z), text in plan.heights.labels():
        dr.text(P(x, z), text, fill=(255, 255, 255))
    dr.text((6, 6), f"{room.name} {room.id}  (+z up = north = into the picture; camera below)", fill=(230, 230, 230))
    im.save(path)


def draw_overlay(room, plan, verts, tris, cam0, pieces, path):
    flat = room.out / "flat_art.png"                   # the art pass's picture (artpass/finish.py), when there is one
    if not flat.is_file():
        flat = room.out / "flat_blockout.png"
    if not flat.is_file():
        return False
    pf = C.canvas_projector(cam0)
    im = Image.open(flat).convert("RGB")
    k = im.width / cam0.range[0]
    dr = ImageDraw.Draw(im, "RGBA")

    def P(x, z, y=0.0):                                 # y above the floor there (a zone's corner on its edge too)
        cx, cy = pf(x, y + float(plan.floor_height(x, z)[0]), z)
        return (cx * k, cy * k)
    for t in tris:
        dr.polygon([P(*verts[i]) for i in t], outline=(255, 150, 40, 150))
    # the outline the player's centre can reach: 80 in from the walkmesh edge -- drawn as dots on the edge
    for name, zone in plan.exits.items():
        dr.polygon([P(*q) for q in zone], outline=(255, 60, 60, 255), fill=(255, 60, 60, 60))
        dr.text(P(*np.mean(zone, 0)), name, fill=(255, 220, 220))
    for name, zone in plan.events.items():
        dr.polygon([P(*q) for q in zone], outline=(255, 230, 60, 255), fill=(255, 230, 60, 40))
        dr.text(P(*np.mean(zone, 0)), name, fill=(255, 250, 200))

    def pole(x, z, col, label):
        f0, f1 = P(x, z), P(x, z, 560.0)
        dr.line([f0, f1], fill=col + (255,), width=max(2, int(k)))
        dr.ellipse([f0[0] - 3 * k, f0[1] - 1.5 * k, f0[0] + 3 * k, f0[1] + 1.5 * k], outline=col + (255,), width=2)
        dr.text((f1[0] + 4, f1[1]), label, fill=col + (255,))
    for ent, ((x, z), _f) in plan.arrivals.items():
        pole(x, z, (80, 220, 255), f"in{ent}")
    for name, ((x, z), _f) in plan.npcs.items():
        pole(x, z, (255, 240, 90), name)
    for name, (x, z) in plan.markers.items():
        pole(x, z, (235, 235, 235), name)
    for pid, (name, (x, z)) in plan.pieces.items():
        f0 = P(x, z)
        dr.text((f0[0] + 6, f0[1] - 6), f"{name} z={C.depth((x, float(plan.height(x, z)), z), cam0):.0f}",
                fill=(220, 180, 255))
        if name in pieces:
            p = pieces[name]
            dr.rectangle([p["position"][0] * k, p["position"][1] * k, (p["position"][0] + p["size"][0]) * k,
                          (p["position"][1] + p["size"][1]) * k], outline=(200, 120, 255, 200), width=2)
    im.save(path)
    return True


def wire(room, quiet=False):
    plan = room.plan().P
    room.out.mkdir(parents=True, exist_ok=True)
    room.dir.mkdir(parents=True, exist_ok=True)
    if 0 not in plan.arrivals:
        raise SystemExit(f"{room.key}: the plan has no P.arrival(0, ...): New Game and a debug warp need a place to land")
    mask, x0, z0 = plan.rasterize()
    verts, tris, loops = plan.walkmesh()
    warnings = plan.check(loops, verts, tris)
    # the plan and the registry must name the same doors
    for name in plan.exits:
        if name not in room.exits:
            warnings.append(f"the plan has an exit {name!r} that rooms.py does not route anywhere")
    for name in room.exits:
        if name not in plan.exits:
            warnings.append(f"rooms.py routes exit {name!r} but the plan has no zone for it")
    inc = RM.incoming(room.key)
    for ent in inc:
        if ent not in plan.arrivals:
            warnings.append(f"entrance {ent} (from {RM.ROOMS[inc[ent][0]]['name']}) has no arrival spot in the plan")
    for ent in plan.arrivals:
        if ent and ent not in inc and ent not in RM.ROOMS[room.key].get("scene_entrances", []):
            warnings.append(f"arrival {ent} is never written by any door")
    vh = plan.floor_height(verts[:, 0], verts[:, 1])
    write_obj(room.dir / "walkmesh.obj", verts, tris, f"{room.name} ({room.title})", vh)
    PL.save_npz(room.out / "plan.npz", plan, mask, x0, z0, verts, tris, loops)
    cam0 = room.kit_camera()
    pieces, lights, kept = layer_boxes(room)
    room.scene_toml.write_text(scene_toml(room, plan, pieces, cam0, lights), encoding="utf-8", newline="\n")
    draw_plan(room, plan, mask, x0, z0, verts, tris, loops, room.out / "plan.png")
    over = draw_overlay(room, plan, verts, tris, cam0, pieces, room.out / "overlay.png")
    # where the floor lands on the canvas: the rows it spans, so a plan can be kept in the middle rows
    pf = C.canvas_projector(cam0)
    rows = [pf(x, h, z)[1] for (x, z), h in zip(verts, vh)]
    cols = [pf(x, h, z)[0] for (x, z), h in zip(verts, vh)]
    rw, rh = cam0.range
    if min(rows) < 0 or max(rows) > rh or min(cols) < 0 or max(cols) > rw:
        warnings.append(f"the walkmesh leaves the painted canvas (rows {min(rows):.0f}..{max(rows):.0f} of {rh}, "
                        f"columns {min(cols):.0f}..{max(cols):.0f} of {rw}): the player would walk off the picture")
    print(f"{room.key}: walkmesh {len(verts)} verts {len(tris)} tris; floor spans canvas rows {min(rows):.0f}..{max(rows):.0f}, "
          f"cols {min(cols):.0f}..{max(cols):.0f}; "
          f"{f'floor height {vh.min():.0f}..{vh.max():.0f}; ' if plan.heights else ''}layers {'yes' if (room.art / 'plate.png').is_file() else 'not yet'}"
          f"{'; overlay drawn' if over else ''}")
    layers = room.scene_toml.read_text(encoding="utf-8").count("[[layers]]")
    if layers > 255:        # a script addresses a layer by one byte (the kit's own budget: layers + gauge states <= 255)
        warnings.append(f"{layers} layers: over 255, a script (a [[mechanism]], a [[gauge]]) could not address the rest; "
                        f"cut fewer depth slices (artpass/finish.py --slice-height, --slice-keep)")
    for n in kept:
        print("  note:", n)
    for w in warnings:
        print("  WARNING:", w)
    return warnings


def main():
    keys = RM.ORDER if "--all" in sys.argv else [RM.from_argv(sys.argv).key]
    bad = 0
    for k in keys:
        try:
            wire(RM.Room(k))
        except FileNotFoundError as e:
            print(f"{k}: {e}")
            bad += 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

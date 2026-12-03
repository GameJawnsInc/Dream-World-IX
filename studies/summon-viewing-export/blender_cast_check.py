r"""Run INSIDE Blender (``view_gates.py g2`` launches it): import a cast through the add-on's Import Cast and
report what Blender made of it, plus the CONTROL -- the same .glb through a plain glTF import.

    blender -b --factory-startup --python blender_cast_check.py -- <cast.glb> <capture json> <report.json> <addon dir> [<creature json> [<props json> [<look json>]]]

<capture json> lists, per sampled plugin frame, world points (PSX units) and where the plugin's exact float
projection puts them; the report says where Blender's camera puts them (``world_to_camera_view``).
<creature json> (R3, ``gate_creature.blender_payload``): per mesh node, every vertex's bind position and
bone and its native position on sampled frames (Blender coordinates); the report gives the worst distance
of Blender's evaluated (armature-deformed) vertices from them, and reads the hide-mask keys back; from the SCENE it
reports every armature and every MESH object that is no prop's (``other_meshes``: a camera-only cast must make none).
<props json> (R5b S7, ``gate_props.blender_payload``): what the WRITTEN prop nodes are; the report's
``props_check`` is BLENDER-P (``blender_props``: the objects, vertices, winding, keys, the sweep of every key
frame and the world vertices at sampled keys), which ``blender_props.verdict`` judges.

<look json> (R5c S6, ``blender_look.payload``): what the WRITTEN props' look is; the report's ``look_check`` holds
BLENDER-P's look parts (``blender_look``: images, uv, colour, cull, graph, view), with THE Q TABLE -- Blender's own
BYTE_COLOR storage of b / 255, b = 0..255 -- built in this session. The report's ``addon`` names the add-on build
imported (its version and file): the gate runs the BUILT add-on and checks so.

The creature's armature is chosen BY NAME (the payload's ``armature``: Blender names it after the flight
node), never the first armature -- a cast with props may import more than one. A key where the object
evaluates at scale 0 (the flight or a prop hidden there) is skipped when comparing vertices, and counted.
PROP objects (MESH objects named ``ff9_prop_...``, R5b) are reported on their own: vertex count, keys, and
on sampled frames their world scale, determinant and shape-key values.
"""
import json
import os
import sys
import time
from collections import defaultdict

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

glb, probes, report, addon_dir = sys.argv[sys.argv.index("--") + 1:][:4]
sys.path.insert(0, addon_dir)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # blender_props: bpy-free, numpy + stdlib
import blender_look as BL
import blender_props as BP
import ff9mapkit_blender  # noqa: E402

#: the creature's armature when the payload does not name it (``creature.FLIGHT_NODE``)
FLIGHT_NODE = "ff9_cast_flight"
#: a prop node's name prefix (R5b: ``ff9_prop_<geom>_<k>``, view-only stamped after it)
PROP_PREFIX = "ff9_prop_"
#: an object whose every world axis is shorter than this is at scale 0: hidden there, not compared
SCALE0 = 1e-9

out = {}


def scale0(mw) -> bool:
    """Every world axis collapsed: a node keyed hidden (scale 0), not a flattened draw (one axis 0)."""
    return max(abs(x) for x in mw.to_scale()) < SCALE0


def scene_fps() -> float:
    r = bpy.context.scene.render
    return r.fps / (r.fps_base or 1.0)


def keys_info(obj, own_slot=False):
    """The keys of ``obj``'s action. Blender 5.1 imports the cast's one glTF animation as ONE layered action
    shared by every datablock it animates (measured: a prop object and its shape keys report the same 26
    curves), one slot each -- so ``own_slot`` keeps only the curves of the slot ``obj`` is bound to. A key is off
    an integer frame past THE KEY-TIME TOLERANCE (``blender_props.off_integer``: float32's step at its time)."""
    fps = scene_fps()
    ad = obj.animation_data
    act = ad.action if ad else None
    if act is None:
        return None
    try:                                                   # Blender 5.x: layered actions, channels in slots
        slot = ad.action_slot if own_slot else None
        curves = [fc for layer in act.layers for strip in layer.strips
                  for bag in strip.channelbags if slot is None or bag.slot == slot for fc in bag.fcurves]
    except AttributeError:
        curves = list(act.fcurves)
    pts = [kp for fc in curves for kp in fc.keyframe_points]
    return {"curves": len(curves), "keys": len(pts),
            "non_integer_frames": sum(1 for kp in pts if BP.off_integer(kp.co[0], fps)),
            "interpolations": sorted({kp.interpolation for kp in pts}),
            "frame_range": [min(kp.co[0] for kp in pts), max(kp.co[0] for kp in pts)] if pts else None}


def lens_keys(cam_data):
    ad = cam_data.animation_data
    if not ad or not ad.action:
        return 0
    try:
        curves = [fc for layer in ad.action.layers for strip in layer.strips
                  for bag in strip.channelbags for fc in bag.fcurves]
    except AttributeError:
        curves = list(ad.action.fcurves)
    return sum(len(fc.keyframe_points) for fc in curves if fc.data_path == "lens")


# ---- 1. the add-on's Import Cast
bpy.ops.wm.read_factory_settings(use_empty=True)
ff9mapkit_blender.register()
res = bpy.ops.ff9mk.import_summon_cast(filepath=glb)
scene = bpy.context.scene
cam = scene.camera
out["addon"] = {"result": sorted(res), "fps": scene.render.fps, "fps_base": scene.render.fps_base,
                "frame_range": [scene.frame_start, scene.frame_end],
                "resolution": [scene.render.resolution_x, scene.render.resolution_y],
                "border": [scene.render.border_min_y, scene.render.border_max_y, scene.render.use_border],
                "camera": cam.name if cam else None,
                "camera_det": cam.matrix_world.to_3x3().determinant() if cam else None,
                "keys": keys_info(cam) if cam else None,
                "lens_keys": lens_keys(cam.data) if cam else 0,
                "version": list(ff9mapkit_blender.bl_info["version"]),
                "file": os.path.abspath(ff9mapkit_blender.__file__)}

# ---- 2. project the probe points through Blender's camera at their frames
rows = json.load(open(probes))
W, Hh = scene.render.resolution_x, scene.render.resolution_y
errs = []
for fr in rows:
    scene.frame_set(fr["frame"])
    for p, (ex, ey) in zip(fr["points"], fr["expect"]):
        v = world_to_camera_view(scene, cam, Vector(p))
        if v.z <= 0:
            continue
        bx, by = v.x * W, (1.0 - v.y) * Hh                 # Blender y up from the bottom -> screen y down
        errs.append(max(abs(bx - ex), abs(by - ey)))
errs.sort()
n = len(errs)
out["projection"] = {"points": n, "median": errs[n // 2] if n else None,
                     "p99": errs[int(n * 0.99)] if n else None, "max": errs[-1] if n else None}

# ---- 2b. (R3) the creature: Blender's own armature-deformed vertices vs the plugin's, on sampled frames
args = sys.argv[sys.argv.index("--") + 1:]
if len(args) > 4:
    from ff9mapkit_blender import castplan
    cj = json.load(open(args[4]))
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    names = [o.name for o in meshes]
    cre = {"meshes": {}, "worst": 0.0, "unmatched": 0, "vertices": 0}
    for node, info in cj["meshes"].items():
        name = castplan.find_named(names, node)
        if name is None:
            cre["meshes"][node] = "missing"
            continue
        obj = bpy.data.objects[name]
        gname = {g.index: g.name for g in obj.vertex_groups}
        key = {}
        for i, (p, bone) in enumerate(zip(info["rest"], info["bone"])):
            key.setdefault((round(p[0], 4), round(p[1], 4), round(p[2], 4), bone), i)
        mapping = []
        for v in obj.data.vertices:                            # Blender may reorder: match by bind pose + bone
            gi = max(v.groups, key=lambda e: e.weight).group if len(v.groups) else None
            idx = key.get((round(v.co.x, 4), round(v.co.y, 4), round(v.co.z, 4), gname.get(gi)))
            if idx is None:
                cre["unmatched"] += 1
            else:
                mapping.append((v.index, idx))
        worst, skipped, skipped0 = 0.0, 0, 0
        for f in cj["frames"]:
            scene.frame_set(f)
            if obj.hide_viewport:                              # keyed hidden: Blender does not evaluate it
                skipped += 1
                continue
            dg = bpy.context.evaluated_depsgraph_get()
            ev = obj.evaluated_get(dg)
            mw = ev.matrix_world.copy()
            if scale0(mw):                                     # keyed at scale 0: collapsed, not compared
                skipped0 += 1
                continue
            me = ev.to_mesh()
            exp = info["expect"][str(f)]
            for vi, idx in mapping:
                if exp[idx] is None:                           # no container vertex: the gate fails it apart
                    cre["unmatched"] += 1
                    continue
                worst = max(worst, (mw @ me.vertices[vi].co - Vector(exp[idx])).length)
            ev.to_mesh_clear()
        cre["meshes"][node] = {"object": name, "matched": len(mapping), "worst": worst, "skipped_hidden": skipped,
                               "skipped_scale0": skipped0, "frames": len(cj["frames"])}
        cre["worst"] = max(cre["worst"], worst)
        cre["vertices"] += len(mapping)
    # the hide mask, keyed by the add-on from the sidecar
    hide = {}
    for node, checks in cj.get("hide_checks", {}).items():
        name = castplan.find_named(names, node)
        got = []
        for f, hidden in checks:
            scene.frame_set(f)
            o = bpy.data.objects[name] if name else None
            got.append([f, hidden, None if o is None else bool(o.hide_viewport), None if o is None else bool(o.hide_render)])
        hide[node] = got
    cre["hide"] = hide
    # the creature's armature BY NAME: a cast with props may import more than one armature
    arma_names = sorted(o.name for o in bpy.data.objects if o.type == "ARMATURE")
    aname = castplan.find_named(arma_names, cj.get("armature") or FLIGHT_NODE)
    arm = bpy.data.objects[aname] if aname else None
    cre["armature"], cre["armatures"] = aname, arma_names
    # every MESH object Import Cast made that is no prop's (``ff9_prop_...``), read from the SCENE -- the creature's
    # meshes, or, for a cast that writes none (camera only), what must be nothing: the loop above walks the
    # PAYLOAD's meshes, so on a camera-only payload it reads no object at all
    cre["other_meshes"] = sorted(o.name for o in bpy.data.objects if o.type == "MESH"
                                 and not o.name.startswith(PROP_PREFIX))
    if arm and cj.get("mirrored_frame") is not None:
        scene.frame_set(cj["mirrored_frame"])
        cre["mirrored_det"] = arm.matrix_world.to_3x3().determinant()
    if arm and cj.get("hidden_frame") is not None:
        scene.frame_set(cj["hidden_frame"])
        cre["hidden_scale"] = list(arm.matrix_world.to_scale())
    if arm and cj.get("shown_frame") is not None:
        scene.frame_set(cj["shown_frame"])
        cre["shown_scale"] = list(arm.matrix_world.to_scale())
    out["creature"] = cre

def own_curves(idblock):
    """The f-curves of the slot ``idblock`` is bound to in its (shared, layered) action (``keys_info``)."""
    ad = idblock.animation_data
    act = ad.action if ad else None
    if act is None:
        return []
    try:
        return [fc for layer in act.layers for strip in layer.strips for bag in strip.channelbags
                if bag.slot == ad.action_slot for fc in bag.fcurves]
    except AttributeError:
        return list(act.fcurves)


def curve_tally(curves, tally):
    """-> {data path: [keys per curve]}; adds each key's interpolation and off-integer frame (THE KEY-TIME TOLERANCE)
    to ``tally``."""
    by = defaultdict(list)
    fps = scene_fps()
    for fc in curves:
        by[fc.data_path].append(len(fc.keyframe_points))
        for kp in fc.keyframe_points:
            tally["interpolations"].add(kp.interpolation)
            tally["non_integer"] += BP.off_integer(kp.co[0], fps)
            tally["keys"] += 1
    return by


def check_props(pj):
    """BLENDER-P (``blender_props``): the prop objects Import Cast made, against the payload of what was WRITTEN."""
    import numpy as np
    t0 = time.time()
    objs = {o.name: o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith(PROP_PREFIX)}
    names = sorted(objs)
    got, missing = {}, []
    for name in pj["nodes"]:
        b = castplan.find_named(names, name)
        if b is None:
            missing.append(name)
        else:
            got[name] = objs[b]
    extra = sorted(set(names) - {o.name for o in got.values()})
    rep = {"objects": len(objs), "written": len(pj["nodes"]), "n_missing": len(missing), "missing": missing[:8],
           "n_extra": len(extra), "extra": extra[:8]}
    # ---- THE VERTICES and THE WINDING, per node (plain nodes share a Blender mesh: each is read as it shows)
    vert = {"blender": 0, "importer": 0, "written": 0, "n_off": 0, "off": [], "rest_worst": 0.0}
    poly = defaultdict(int)
    keys = {"nodes": 0, "interpolations": set(), "non_integer": 0, "keys": 0, "n_off": 0, "off": []}
    sks = {"nodes": 0, "interpolations": set(), "non_integer": 0, "keys": 0, "n_off": 0, "off": []}
    seen = {}
    multi = 0
    for name, o in got.items():
        nd = pj["nodes"][name]
        spec = pj["meshes"][nd["mesh"]]
        me = o.data
        if me.name not in seen:
            nv = len(me.vertices)
            co = np.empty(nv * 3, np.float32)
            me.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3).astype(float)
            rest = np.array(spec["rest"], float).reshape(-1, 3)
            rel = float(np.linalg.norm(co - rest, axis=1).max()) / spec["span"] if nv == len(rest) and nv else None
            npoly = len(me.polygons)
            ls, lt = np.empty(npoly, np.int32), np.empty(npoly, np.int32)
            me.polygons.foreach_get("loop_start", ls)
            me.polygons.foreach_get("loop_total", lt)
            lv = np.empty(len(me.loops), np.int32)
            me.loops.foreach_get("vertex_index", lv)
            pg = BP.polygons(spec["tris"], (lv[s:s + n].tolist() for s, n in zip(ls.tolist(), lt.tolist())))
            pg["blender"] = npoly
            seen[me.name] = (nv, rel, pg)
        nv, rel, pg = seen[me.name]
        vert["blender"] += nv
        vert["importer"] += spec["importer"]
        vert["written"] += spec["written"]
        if nv != spec["importer"] or rel is None:
            vert["n_off"] += 1
            vert["off"] = (vert["off"] + [[name, nv, spec["importer"], spec["written"]]])[:8]
        else:
            vert["rest_worst"] = max(vert["rest_worst"], rel)
        for k, v in pg.items():
            poly[k] += v
        if nd.get("multi_bone"):
            multi += 1
            continue
        # ---- THE KEYS: the node's own slot, each channel its own count (R5c S8's ff9_fade curve, Import Cast's own
        # key of THE FADE LAW, is BLENDER-P look's fade part's: never a channel of the written animation)
        keys["nodes"] += 1
        by = curve_tally([fc for fc in own_curves(o) if fc.data_path != BL.FADE_PATH], keys)
        comps = {p: n for p, n in BP.CURVES.values()}
        off = BP.key_counts_off(nd["keys"], by, comps)
        if off:
            keys["n_off"] += 1
            keys["off"] = (keys["off"] + [[name, off, {p: by.get(p) for p in off}, {p: nd["keys"].get(p) for p in off}]])[:8]
        sk = me.shape_keys
        if nd["target"] is not None or sk is not None:
            sks["nodes"] += 1
            by = curve_tally(own_curves(sk), sks) if sk is not None else {}
            want = {f'key_blocks["{t}"].value': nd["weight_keys"] for t in spec["targets"]}
            off = BP.key_counts_off(want, by, {})
            if off or sk is None or len(sk.key_blocks) - 1 != nd["n_targets"]:
                sks["n_off"] += 1
                sks["off"] = (sks["off"] + [[name, off[:3], None if sk is None else len(sk.key_blocks) - 1]])[:8]
    for t in (keys, sks):
        t["interpolations"] = sorted(t["interpolations"])
    rep.update(vertices=vert, polygons=dict(poly), keys=keys, shape_keys=sks, multi_bone=multi)
    # ---- THE SWEEP (every key frame, every node) and THE WORLD (the sampled node-keys)
    sw = BP.Sweep()
    live = [(name, o, pj["nodes"][name]) for name, o in got.items() if not pj["nodes"][name].get("multi_bone")]
    at = defaultdict(list)
    for name, o, nd in live:
        for s in nd["samples"]:
            at[s["key"]].append((name, o, s))
    t1 = time.time()
    for i, f in enumerate(pj["frames"]):
        scene.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        for name, o, nd in live:
            mw = o.evaluated_get(dg).matrix_world
            sw.state(name, f, nd["state"][i], scale0(mw), mw.to_3x3().determinant())
            if nd["target"] is not None and o.data.shape_keys is not None:
                kb = o.data.shape_keys.key_blocks
                vals = np.empty(len(kb), np.float32)
                kb.foreach_get("value", vals)
                sw.weights(name, f, vals[1:].tolist(), nd["target"][i])
            elif nd.get("fold_runs") is not None:          # R5c S9: a FOLD node's written weights, value for value
                kb = o.data.shape_keys.key_blocks if o.data.shape_keys is not None else []
                vals = np.empty(len(kb), np.float32)
                if len(kb):
                    kb.foreach_get("value", vals)
                want = next(w for k, w in reversed(nd["fold_runs"]) if k <= i)
                sw.fold_weights(name, f, vals[1:].tolist(), want)
        for name, o, s in at.get(i, ()):
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            co = np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get("co", co)
            want = s["world"]
            err = BP.world_error(co, np.array(ev.matrix_world), want) if len(co) == 3 * len(want) else None
            ev.to_mesh_clear()
            sw.world(name, f, s["kind"], err, s["span"])
    rep["sweep"] = sw.report()
    rep["sweep"]["frames"] = len(pj["frames"])
    rep["sweep"]["seconds"] = round(time.time() - t1, 1)
    rep["seconds"] = round(time.time() - t0, 1)
    return rep


# ---- 2c. (R5b) the prop objects: what Blender made of each, on sampled frames
if len(args) > 5:
    with open(args[5]) as fh:
        out["props_check"] = check_props(json.load(fh))
cj_frames = (cj.get("prop_frames") or cj.get("frames")) if len(args) > 4 else None
if not cj_frames:
    lo, hi = scene.frame_start, scene.frame_end
    cj_frames = sorted({lo + (hi - lo) * k // 5 for k in range(6)})
props = {}
for o in sorted((o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith(PROP_PREFIX)),
                key=lambda o: o.name):
    sk = o.data.shape_keys
    blocks = list(sk.key_blocks) if sk else []
    rows = []
    for f in cj_frames:
        scene.frame_set(f)
        mw = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world
        rows.append({"frame": f, "scale": list(mw.to_scale()), "det": mw.to_3x3().determinant(),
                     "scale0": scale0(mw), "hide_viewport": bool(o.hide_viewport),
                     "weights": [kb.value for kb in blocks[1:]]})     # blocks[0] is the basis
    props[o.name] = {"vertices": len(o.data.vertices), "polygons": len(o.data.polygons),
                     "keys": keys_info(o, own_slot=True), "shape_keys": [kb.name for kb in blocks],
                     "shape_key_keys": keys_info(sk, own_slot=True) if sk else None, "frames": rows}
out["props"] = {"objects": len(props), "nodes": props}


# ---- 2d. (R5c S6) BLENDER-P's look parts
def q_table():
    """THE Q TABLE: Blender's own BYTE_COLOR (CORNER) storage of b / 255, b = 0..255 -- written into a scratch layer
    with ``foreach_set('color')``, as the glTF importer writes COLOR_0, and read back."""
    import numpy as np
    me = bpy.data.meshes.new("ff9_q_table")
    verts, faces = [], []
    for i in range(256):
        verts += [(i, 0, 0), (i + 1, 0, 0), (i, 1, 0)]
        faces.append((3 * i, 3 * i + 1, 3 * i + 2))
    me.from_pydata(verts, [], faces)
    lay = me.color_attributes.new("Q", "BYTE_COLOR", "CORNER")
    vals = np.repeat(np.arange(256, dtype=np.float32) / np.float32(255.0), 12).reshape(-1, 4)
    lay.data.foreach_set("color", vals.ravel())
    back = np.zeros(256 * 3 * 4, np.float32)
    lay.data.foreach_get("color", back)
    q = back.reshape(-1, 4)[0::3, 0].astype(float)
    bpy.data.meshes.remove(me)
    return q


def _value(v):
    """A socket's default value as JSON: a number, a list of numbers, or None (a string, an Euler: not read)."""
    if isinstance(v, (bool, int, float)):
        return float(v)
    try:
        return [float(x) for x in v]
    except (TypeError, ValueError):
        return None


def graph_desc(mat) -> dict:
    """A material's node graph as plain data (``blender_look.graph_kind`` reads it): every node's type, the props
    the look's table reads, its unlinked inputs' values; every link by socket identifier; the active output; the
    surface method."""
    nt = mat.node_tree
    nodes = {}
    for n in nt.nodes:
        props = {k: getattr(n, k) for k in ("operation", "blend_type", "data_type", "clamp_result", "attribute_type",
                                            "attribute_name", "interpolation", "extension") if hasattr(n, k)}
        ins = {s.identifier: _value(s.default_value) for s in n.inputs
               if not s.is_linked and hasattr(s, "default_value")}
        nodes[n.name] = {"type": n.bl_idname, "props": props, "in": ins}
    outs = [n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial"]
    act = [n for n in outs if n.is_active_output] or outs
    return {"nodes": nodes, "output": act[0].name if act else None, "method": mat.surface_render_method,
            "links": [[lk.from_node.name, lk.from_socket.identifier, lk.to_node.name, lk.to_socket.identifier]
                      for lk in nt.links if lk.is_valid]}


def check_look(lp):
    """BLENDER-P's look parts (``blender_look``) on what Import Cast made, against the WRITTEN payload."""
    import numpy as np
    t0 = time.time()
    q = q_table()
    sc = bpy.context.scene
    mat_names = [m.name for m in bpy.data.materials]
    rep = {"q_max_err": float(np.abs(q - np.arange(256) / 255.0).max()), "q_err217": float(abs(q[217] - 217 / 255.0))}
    # ---- images
    im = {"materials": 0, "ok": 0, "bad": [], "images_written": len(lp["images"]), "images_found": 0}
    found = set()
    gamma = lp["expect"]["gamma"]
    for name, m in lp["materials"].items():
        if m["image"] is None:
            continue
        im["materials"] += 1
        bn = castplan.find_named(mat_names, name)
        mat = bpy.data.materials[bn] if bn else None
        texs = [n for n in mat.node_tree.nodes if n.bl_idname == "ShaderNodeTexImage"] if mat else []
        why = []
        if len(texs) != 1 or texs[0].image is None:
            why.append("%d Image Texture nodes" % len(texs))
        else:
            t, img = texs[0], texs[0].image
            if BL.base_name(img.name) != m["image"]:
                why.append("image %s, written %s" % (img.name, m["image"]))
            if t.interpolation != "Linear" or t.extension != "EXTEND":
                why.append("%s / %s" % (t.interpolation, t.extension))
            want_cs = "Non-Color" if gamma else "sRGB"
            if img.colorspace_settings.name != want_cs:
                why.append("colour space %s, want %s" % (img.colorspace_settings.name, want_cs))
            if m["image"] in lp["images"]:
                found.add(m["image"])
                px = np.empty(len(img.pixels), np.float32)
                img.pixels.foreach_get(px)
                n_off = BL.image_differs(px, img.size, np.load(lp["images"][m["image"]]["npy"]))
                if n_off:
                    why.append("%d texels differ" % n_off)
        if why:
            im["bad"] = (im["bad"] + [[name] + why])[:8]
        else:
            im["ok"] += 1
    im["images_found"] = len(found)
    rep["images"] = im
    # ---- uv, colour, cull: per Blender mesh of a prop object (plain nodes share one)
    uv = {"loops": 0, "off": 0, "worst": 0.0, "meshes_missing": 0}
    col = {"loops": 0, "off": 0, "worst": 0.0, "meshes_missing": 0, "not_byte": 0, "q_built": len(q)}
    cull = {"polygons": 0, "off": 0, "unmatched": 0, "bad": []}
    every = {o.name: o for o in bpy.data.objects}
    names = sorted(every)
    seen = set()
    for node, key in sorted(lp["nodes"].items()):
        bn = castplan.find_named(names, node)
        o = every.get(bn) if bn else None
        if o is not None and o.type == "ARMATURE":              # a multi-bone node: the MESH child it skins
            o = next((c for c in o.children if c.type == "MESH"), None)
        if o is None or o.type != "MESH":
            uv["meshes_missing"] += 1
            col["meshes_missing"] += 1
            continue
        me = o.data
        if me.name in seen:
            continue
        seen.add(me.name)
        spec = lp["meshes"][key]
        nl = len(me.loops)
        lv = np.empty(nl, np.int32)
        me.loops.foreach_get("vertex_index", lv)
        if spec.get("uv") is not None:
            if not me.uv_layers:
                uv["meshes_missing"] += 1
            else:
                luv = np.empty(nl * 2, np.float32)
                me.uv_layers[0].data.foreach_get("uv", luv)
                n_off, worst = BL.uv_errors(lv, luv, spec["uv"])
                uv["loops"] += nl
                uv["off"] += n_off
                uv["worst"] = max(uv["worst"], worst)
        if spec.get("col") is not None:
            lay = me.color_attributes.get("Color")
            if lay is None or lay.domain != "CORNER":
                col["meshes_missing"] += 1
            else:
                lc = np.empty(nl * 4, np.float32)
                lay.data.foreach_get("color", lc)
                n_off, worst, nb = BL.colour_errors(lv, lc, spec["col"], q)
                col["loops"] += nl
                col["off"] += n_off
                col["worst"] = max(col["worst"], worst)
                col["not_byte"] += nb
        # cull: each polygon's slot material is its written triangle's, culled as written
        tris = {}
        for ti, t in enumerate(spec["tris"]):
            tris.setdefault(BP.cycle(t), []).append(ti)
        slots = [s.material for s in o.material_slots]
        npoly = len(me.polygons)
        ls, lt, mi_ = (np.empty(npoly, np.int32) for _ in range(3))
        me.polygons.foreach_get("loop_start", ls)
        me.polygons.foreach_get("loop_total", lt)
        me.polygons.foreach_get("material_index", mi_)
        for s0, n, k in zip(ls.tolist(), lt.tolist(), mi_.tolist()):
            cull["polygons"] += 1
            c = BP.cycle(lv[s0:s0 + n].tolist())
            hit = tris.get(c)
            if not hit:
                cull["unmatched"] += 1
                continue
            want = spec["tri_mat"][hit.pop(0)]
            mat = slots[k] if 0 <= k < len(slots) else None
            wm = lp["materials"].get(want)
            ok = (mat is not None and wm is not None and BL.base_name(mat.name) == want
                  and mat.use_backface_culling == (not wm["doubleSided"]))
            if not ok:
                cull["off"] += 1
                if len(cull["bad"]) < 6:
                    cull["bad"].append([o.name, mat.name if mat else None, want,
                                        mat.use_backface_culling if mat else None])
    rep.update(uv=uv, colour=col, cull=cull)
    # ---- graph: every look material, against the gate's table for its WRITTEN extras
    gr = {"materials": 0, "ok": 0, "missing": 0, "kinds": {}, "bad": []}
    fade = lp["expect"].get("fade", False)
    for name, m in lp["materials"].items():
        want = m["expect"]
        if want is None:
            continue
        gr["materials"] += 1
        bn = castplan.find_named(mat_names, name)
        if bn is None:
            gr["missing"] += 1
            continue
        got = BL.graph_kind(graph_desc(bpy.data.materials[bn]))
        bad = BL.graph_ok(got, want, m["alphaMode"], fade=fade)
        gr["kinds"][want["kind"]] = gr["kinds"].get(want["kind"], 0) + 1
        if bad:
            gr["bad"] = (gr["bad"] + [[name] + bad])[:8]
        else:
            gr["ok"] += 1
    rep["graph"] = gr
    # ---- view: THE GAMMA CAST
    want_vt = lp["expect"]["view_transform"]
    spaces = {}
    for img in bpy.data.images:
        if img.source in ("FILE", "GENERATED") and img.users:
            spaces[img.colorspace_settings.name] = spaces.get(img.colorspace_settings.name, 0) + 1
    want_cs = "Non-Color" if gamma else "sRGB"
    rep["view"] = {"view_transform": sc.view_settings.view_transform, "want": want_vt, "spaces": spaces,
                   "ok": sc.view_settings.view_transform == want_vt and set(spaces) <= {want_cs}}
    # ---- [S8] the fade: every object's ff9_fade property and own f-curve, the WRITTEN runs' targets evaluated
    runs = lp["expect"].get("fade_runs") or {}
    rows = {}
    for o in bpy.data.objects:
        fcs = [fc for fc in own_curves(o) if fc.data_path == BL.FADE_PATH]
        rows[o.name] = {
            "type": o.type, "parent": o.parent.name if o.parent else None,
            "look": o.type == "MESH" and any(s.material is not None and s.material.get("ff9_look") == 1
                                             for s in o.material_slots),
            "prop": float(o[BL.FADE_PROPERTY]) if BL.FADE_PROPERTY in o.keys() else None,
            "keys": [[float(kp.co[0]), float(kp.co[1]), kp.interpolation] for fc in fcs
                     for kp in fc.keyframe_points] or None}
    evals = {}
    for node, rr in runs.items():
        for t in BL.fade_targets(node, rows):
            fcs = [fc for fc in own_curves(bpy.data.objects[t]) if fc.data_path == BL.FADE_PATH]
            evals[t] = [[f, float(fcs[0].evaluate(f)) if len(fcs) == 1 else None] for f, _p in rr]
    # THE DEPSGRAPH TAG (R5c review): the VIEW LAYER's evaluated copies -- what the viewport draws in Material Preview
    # and Rendered -- must hold ff9_fade and follow its keys; the originals and fc.evaluate say nothing of them, and an
    # F12 render builds a fresh depsgraph. Read before any frame of this part moves; then at sampled run frames
    dg = bpy.context.evaluated_depsgraph_get()
    for name, r in rows.items():
        if r["prop"] is not None:
            r["eval_prop"] = BL.FADE_PROPERTY in bpy.data.objects[name].evaluated_get(dg).keys()
    dg_evals = defaultdict(list)
    f0 = sc.frame_current
    for f in BL.fade_sample_frames(runs):
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        for node in runs:
            for t in BL.fade_targets(node, rows):
                ev = bpy.data.objects[t].evaluated_get(dg)
                dg_evals[t].append([f, float(ev[BL.FADE_PROPERTY]) if BL.FADE_PROPERTY in ev.keys() else None])
    sc.frame_set(f0)
    # ... the instrument calibrated in this session: a property set by item access on an evaluated object is MISSING
    # from its evaluated copy until the object is tagged (the defect this reads), and present after update_tag()
    cal = {}
    if runs:
        pm = bpy.data.meshes.new("ff9_fade_probe")
        po = bpy.data.objects.new("ff9_fade_probe", pm)
        sc.collection.objects.link(po)
        bpy.context.view_layer.update()
        po[BL.FADE_PROPERTY] = 1.0
        cal["untagged_missing"] = BL.FADE_PROPERTY not in po.evaluated_get(
            bpy.context.evaluated_depsgraph_get()).keys()
        po.update_tag()
        cal["tagged_present"] = BL.FADE_PROPERTY in po.evaluated_get(bpy.context.evaluated_depsgraph_get()).keys()
        bpy.data.objects.remove(po)
        bpy.data.meshes.remove(pm)
    rep["fade"] = BL.fade_tally(rows, runs, evals, dg_evals=dict(dg_evals), calibration=cal)
    # ---- [S9] the fold: each written fold node's shape keys, their own curves' keys (frame, value, interpolation)
    fold = lp.get("fold") or {}
    frows = {}
    for node, spec in fold.items():
        bn = castplan.find_named(names, node)
        o = every.get(bn) if bn else None
        if o is None or o.type != "MESH":
            frows[node] = None
            continue
        sk = o.data.shape_keys
        blocks = {kb.name for kb in sk.key_blocks} if sk is not None else set()
        curves = {fc.data_path: fc for fc in own_curves(sk)} if sk is not None else {}
        got = {}
        for t in spec["targets"]:
            fc = curves.get(BL.FOLD_PATH % t)
            got[t] = {"block": t in blocks,
                      "keys": [[float(kp.co[0]), float(kp.co[1]), kp.interpolation] for kp in fc.keyframe_points]
                      if fc is not None else None}
        frows[node] = {"targets": got, "stray": sorted(b for b in blocks if b.startswith(BL.FOLD_PREFIX)
                                                       and b not in spec["targets"])}
    rep["fold"] = BL.fold_tally(frows, fold)
    rep["seconds"] = round(time.time() - t0, 1)
    return rep


if len(args) > 6:
    from ff9mapkit_blender import castplan
    try:
        with open(args[6]) as fh:
            out["look_check"] = check_look(json.load(fh))
    except Exception as e:                                   # a check that crashed is a failure, reported
        import traceback
        out["look_check"] = {"error": "%s: %s" % (type(e).__name__, e), "trace": traceback.format_exc()[-1500:]}

# ---- 3. CONTROL: the same file through a plain glTF import into a default scene (24 fps, 1-250)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
plain = next((o for o in bpy.data.objects if o.type == "CAMERA"), None)
out["plain_import"] = {"fps": bpy.context.scene.render.fps,
                       "frame_range": [bpy.context.scene.frame_start, bpy.context.scene.frame_end],
                       "keys": keys_info(plain) if plain else None}
json.dump(out, open(report, "w"), indent=1)
print("CAST-CHECK", json.dumps(out))

r"""Run INSIDE Blender (``view_gates.py g2`` launches it): import a cast through the add-on's Import Cast and
report what Blender made of it, plus the CONTROL -- the same .glb through a plain glTF import.

    blender -b --factory-startup --python blender_cast_check.py -- <cast.glb> <capture json> <report.json> <addon dir> [<creature json>]

<capture json> lists, per sampled plugin frame, world points (PSX units) and where the plugin's exact float
projection puts them; the report says where Blender's camera puts them (``world_to_camera_view``).
<creature json> (R3, ``gate_creature.blender_payload``): per mesh node, every vertex's bind position and
bone and its native position on sampled frames (Blender coordinates); the report gives the worst distance
of Blender's evaluated (armature-deformed) vertices from them, and reads the hide-mask keys back.

The creature's armature is chosen BY NAME (the payload's ``armature``: Blender names it after the flight
node), never the first armature -- a cast with props may import more than one. A key where the object
evaluates at scale 0 (the flight or a prop hidden there) is skipped when comparing vertices, and counted.
PROP objects (MESH objects named ``ff9_prop_...``, R5b) are reported on their own: vertex count, keys, and
on sampled frames their world scale, determinant and shape-key values.
"""
import json
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

glb, probes, report, addon_dir = sys.argv[sys.argv.index("--") + 1:][:4]
sys.path.insert(0, addon_dir)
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


def keys_info(obj, own_slot=False):
    """The keys of ``obj``'s action. Blender 5.1 imports the cast's one glTF animation as ONE layered action
    shared by every datablock it animates (measured: a prop object and its shape keys report the same 26
    curves), one slot each -- so ``own_slot`` keeps only the curves of the slot ``obj`` is bound to."""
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
            "non_integer_frames": sum(1 for kp in pts if abs(kp.co[0] - round(kp.co[0])) > 1e-4),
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
                "lens_keys": lens_keys(cam.data) if cam else 0}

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

# ---- 2c. (R5b) the prop objects: what Blender made of each, on sampled frames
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

# ---- 3. CONTROL: the same file through a plain glTF import into a default scene (24 fps, 1-250)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
plain = next((o for o in bpy.data.objects if o.type == "CAMERA"), None)
out["plain_import"] = {"fps": bpy.context.scene.render.fps,
                       "frame_range": [bpy.context.scene.frame_start, bpy.context.scene.frame_end],
                       "keys": keys_info(plain) if plain else None}
json.dump(out, open(report, "w"), indent=1)
print("CAST-CHECK", json.dumps(out))

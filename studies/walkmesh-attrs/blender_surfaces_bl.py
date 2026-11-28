"""The Blender half of blender_surfaces.py -- runs INSIDE Blender (headless), driving the add-on from this checkout.

blender --background --factory-startup --python blender_surfaces_bl.py -- <addon_parent> <mode> <fork_dir|-> <out_json>

  plain    : Import Field + Export Field, no marks
  marked   : Import, mark faces through the operator (Object Mode stored selection AND Edit Mode live selection),
             Preview on, a nothing-selected call, CLEAR on a door strip, Export straight from Edit Mode
  verbatim : the same marks on a fork whose field.toml ships `[walkmesh] bgi` -- Export must warn, not touch it
  novel    : a from-scratch quad (an n-gon) -- unmarked writes the old OBJ; a mark tags both of its triangles
"""
import json
import os
import sys

import bmesh
import bpy

argv = sys.argv[sys.argv.index("--") + 1:]
addon_parent, mode, d, out_json = argv
sys.path.insert(0, addon_parent)
import ff9mapkit_blender  # noqa: E402
from ff9mapkit_blender import bridge, ops, ui  # noqa: E402

assert os.path.dirname(os.path.dirname(os.path.abspath(ff9mapkit_blender.__file__))) == os.path.abspath(addon_parent), \
    ff9mapkit_blender.__file__
ff9mapkit_blender.register()
res = {"mode": mode, "blender": bpy.app.version_string, "addon": ff9mapkit_blender.bl_info["version"], "checks": {}}
p = bpy.context.scene.ff9mapkit


def colours_match(me, expected):
    ca = me.color_attributes.get(bridge.SURFACE_PREVIEW_ATTR)
    if ca is None:
        return False
    cols = [0.0] * (4 * len(me.loops))
    ca.data.foreach_get("color", cols)
    for poly in me.polygons:
        want = bridge.surface_preview_color(expected[poly.index])
        for li in poly.loop_indices:
            if any(abs(cols[4 * li + c] - want[c]) > 1e-4 for c in range(4)):
                return False
    return me.color_attributes.active_color.name == bridge.SURFACE_PREVIEW_ATTR


if mode == "novel":
    me = bpy.data.meshes.new("FF9_Walkmesh")
    me.from_pydata([(-500, -400, 0), (500, -400, 0), (500, 400, 0), (-500, 400, 0)], [], [(0, 1, 2, 3)])
    me.update()
    obj = bpy.data.objects.new("FF9_Walkmesh", me)
    bpy.context.scene.collection.objects.link(obj)
    p.walkmesh = obj
    v, f, fl, tf = ops._walkmesh_world_mesh(obj)
    res["checks"]["unmarked_has_no_attribute"] = tf is None
    res["checks"]["unmarked_obj_byte_identical"] = bridge.mesh_to_ff9_obj(v, f, fl, tf) == bridge.mesh_to_ff9_obj(v, f, fl)
    bpy.context.view_layer.objects.active = obj
    me.polygons[0].select = True
    res["checks"]["mark_finished"] = list(bpy.ops.ff9mk.mark_surface(action="BLOCK_PLAYER")) == ["FINISHED"]
    p.surface_preview = True
    v, f, fl, tf = ops._walkmesh_world_mesh(obj)
    res["checks"]["ngon_marks_both_triangles"] = len(f) == 2 and tf == [0x8001, 0x8001]
    res["checks"]["ngon_obj_tag"] = "usemtl ff9_tri_8001\nf 1 2 3\nf 1 3 4\n" in bridge.mesh_to_ff9_obj(v, f, fl, tf)
    res["checks"]["preview_colours"] = colours_match(me, [0x8001])
    json.dump(res, open(out_json, "w"), indent=1)
    print("BLDONE", json.dumps(res["checks"]))
    sys.exit(0)

res["import"] = list(bpy.ops.ff9mk.import_field(directory=d))
obj = p.walkmesh
me = obj.data
res["verbatim_fork"], res["editable_fork"] = bool(p.verbatim_fork), bool(p.editable_fork)
a = me.attributes.get(bridge.TRI_FLAGS_ATTR)
res["checks"]["import_attribute_is_int_face"] = a is not None and (a.domain, a.data_type) == ("FACE", "INT")
vals = [0] * len(me.polygons)
a.data.foreach_get("value", vals)
with open(os.path.join(d, "walkmesh.bgi"), "rb") as fh:
    donor = bridge.walkmesh_tri_flags(fh.read())
res["checks"]["import_fills_donor_flags"] = vals == donor
res["checks"]["import_never_zero"] = 0 not in vals
floor_of = [poly.material_index for poly in me.polygons]

# the Surfaces panel section draws (a recording fake layout: background mode has no UI); its icons are real ones
icons = set(bpy.types.UILayout.bl_rna.functions["label"].parameters["icon"].enum_items.keys())


class Fake:
    def __init__(self, log):
        self.log, self.alert, self.enabled = log, False, True

    def _icon(self, kw):
        if "icon" in kw:
            self.log.append(("icon", kw["icon"], kw["icon"] in icons))

    def row(self, **kw):
        return Fake(self.log)

    box = column = row

    def label(self, text="", **kw):
        self._icon(kw)
        self.log.append(("label", text))

    def prop(self, data, name, **kw):
        self._icon(kw)
        self.log.append(("prop", name, hasattr(data, name)))

    def operator(self, idname, **kw):
        self._icon(kw)
        self.log.append(("op", idname, kw.get("text")))
        return type("OpProps", (), {})()


panel = []
for pv in (False, True):
    p.surface_preview = pv
    log = []
    ui._draw_surfaces(Fake(log), p)
    panel.append(log)
p.surface_preview = False
res["panel_labels"] = [x[1] for x in panel[0] if x[0] == "label"]
res["checks"]["panel_icons_valid"] = all(x[2] for lg in panel for x in lg if x[0] == "icon")
res["checks"]["panel_props_exist"] = all(x[2] for lg in panel for x in lg if x[0] == "prop")
res["checks"]["panel_warns_iff_verbatim"] = (any("[walkmesh] bgi" in t for t in res["panel_labels"]) == p.verbatim_fork)


def pick(floor, k, skip=0):
    return [i for i, f in enumerate(floor_of) if f == floor][skip:skip + k]


expected = list(vals)
if mode in ("marked", "verbatim"):
    f0, f1, f2 = (sorted(set(floor_of)) * 3)[:3]           # Dali 350: floor 0 plain, 1 the door strip, 2 alt
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    # OBJECT MODE: polygon.select is the selection Edit Mode left
    for action, idx in [("BLOCK_NPC", pick(f0, 6)), ("BLOCK_PLAYER", pick(f0, 2, 6)), ("FOOT_ALT", pick(f0, 2, 6))]:
        for poly in me.polygons:
            poly.select = poly.index in idx
        res.setdefault("ops", []).append([action, idx, list(bpy.ops.ff9mk.mark_surface(action=action))])
        for i in idx:
            expected[i] = bridge.apply_surface(expected[i], action)
    p.surface_preview = True
    res["checks"]["preview_object_mode"] = colours_match(me, expected)
    # EDIT MODE: the live bmesh selection, face select, preview still on
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.context.tool_settings.mesh_select_mode = (False, False, True)
    for action, idx in [("FOOT_NORMAL", pick(f2, 4)), ("BLOCK_NONE", pick(f1, 3)), ("CLEAR", pick(f1, 2, 3))]:
        bm = bmesh.from_edit_mesh(me)
        bm.select_mode = {"FACE"}
        bm.faces.ensure_lookup_table()
        for f in bm.faces:
            f.select_set(False)
        for i in idx:
            bm.faces[i].select_set(True)
        bmesh.update_edit_mesh(me)
        res.setdefault("ops", []).append([action, idx, list(bpy.ops.ff9mk.mark_surface(action=action))])
        for i in idx:
            expected[i] = bridge.apply_surface(expected[i], action)
    bm = bmesh.from_edit_mesh(me)
    for f in bm.faces:
        f.select_set(False)
    bmesh.update_edit_mesh(me)
    res["checks"]["nothing_selected_cancels"] = list(bpy.ops.ff9mk.mark_surface(action="FOOT_ALT")) == ["CANCELLED"]
    res["checks"]["every_mark_finished"] = all(o[2] == ["FINISHED"] for o in res["ops"])
    # Export reads the marks from Edit Mode (the attribute API reports no data there; the reader uses bmesh)
    _v, _f, _fl, tf = ops._walkmesh_world_mesh(obj)
    res["checks"]["export_reads_marks_in_edit_mode"] = tf == expected
    bpy.ops.object.mode_set(mode="OBJECT")
    stored = [0] * len(me.polygons)
    me.attributes.get(bridge.TRI_FLAGS_ATTR).data.foreach_get("value", stored)
    res["checks"]["stored_equals_expected"] = stored == expected
    res["checks"]["preview_edit_mode"] = colours_match(me, expected)
    bpy.ops.object.mode_set(mode="EDIT")                      # Export straight from Edit Mode
else:
    _v, _f, _fl, tf = ops._walkmesh_world_mesh(obj)
    res["checks"]["export_reads_marks"] = tf == expected
res["expected"] = expected
res["changed"] = sum(1 for e, v in zip(expected, vals) if e != v)

wm_obj_path = os.path.join(d, "walkmesh.obj")
before = os.path.getmtime(wm_obj_path) if os.path.isfile(wm_obj_path) else None
p.export_dir = d
res["export"] = list(bpy.ops.ff9mk.export_field())
res["walkmesh_obj_rewritten"] = (os.path.getmtime(wm_obj_path) if os.path.isfile(wm_obj_path) else None) != before
json.dump(res, open(out_json, "w"), indent=1)
print("BLDONE", json.dumps(res["checks"]))

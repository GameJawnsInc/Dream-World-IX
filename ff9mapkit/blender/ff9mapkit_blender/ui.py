"""The FF9 Map Kit N-panel (View3D sidebar)."""

from __future__ import annotations

import os

import bpy

from . import bridge, ops
from .vendor import cam


def _draw_surfaces(sb, p):
    """The Walkmesh box's Surfaces section: mark the selected faces' footstep surface / door strip (the
    ``ff9_tri_flags`` face attribute Export writes as ``usemtl ff9_tri_<hex4>``), with a colour preview."""
    row = sb.row()
    row.label(text="Surfaces", icon="MOD_MASK")
    row.prop(p, "surface_preview", text="Preview", toggle=True,
             icon="HIDE_OFF" if p.surface_preview else "HIDE_ON")
    if p.verbatim_fork or p.borrow_bg:
        wb = sb.box()
        wb.alert = True
        col = wb.column(align=True)
        for i, line in enumerate(bridge.SURFACE_VERBATIM_WARNING if p.verbatim_fork else bridge.SURFACE_BORROW_WARNING):
            col.label(text=line, icon="ERROR" if i == 0 else "NONE")
    acts = {a[0]: a for a in bridge.SURFACE_ACTIONS}
    col = sb.column(align=True)
    col.label(text="Footstep:")
    row = col.row(align=True)
    for key in ("FOOT_NORMAL", "FOOT_ALT"):
        row.operator("ff9mk.mark_surface", text=acts[key][1]).action = key
    col = sb.column(align=True)
    col.label(text="Closed to:")
    row = col.row(align=True)
    for key in ("BLOCK_PLAYER", "BLOCK_NPC", "BLOCK_BOTH", "BLOCK_NONE"):
        row.operator("ff9mk.mark_surface", text=acts[key][1]).action = key
    sb.operator("ff9mk.mark_surface", text=acts["CLEAR"][1], icon="X").action = "CLEAR"
    if p.surface_preview:
        col = sb.column(align=True)
        for line in bridge.SURFACE_LEGEND:
            col.label(text=line)
    else:
        sb.label(text=bridge.SURFACE_HINT, icon="INFO")


class FF9MK_PT_panel(bpy.types.Panel):
    bl_label = "FF9 Map Kit"
    bl_idname = "FF9MK_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "FF9 Map Kit"

    def draw(self, context):
        layout = self.layout
        p = context.scene.ff9mapkit
        ncam = len([o for o in context.scene.objects
                    if o.type == "CAMERA" and (ops.CAM_KEY in o or o.name == ops.CAMERA_NAME)])
        multicam = ncam > 1

        row = layout.row(align=True)
        row.operator("ff9mk.setup_scene", icon="SCENE_DATA", text="New Scene")
        row.operator("ff9mk.import_field", icon="IMPORT", text="Import Field")
        if p.borrow_bg:
            layout.label(text=f"forked from {p.borrow_bg} (BG-borrow)", icon="LINKED")
        elif p.verbatim_fork:
            layout.label(text="verbatim fork: place markers only -- the real walkmesh ships untouched",
                         icon="LOCKED")
            layout.label(text="logic stays in your field.toml (joined by name); Export won't touch it",
                         icon="INFO")
        elif p.editable_fork:
            layout.label(text="editable fork (custom scene): reshape + repaint, then Export",
                         icon="MOD_MULTIRES")
            if bpy.data.objects.get(ops.SEAMS_NAME):
                layout.label(text="amber FF9_Seams = cross-floor edges; don't move them", icon="INFO")

        box = layout.box()
        box.label(text="Camera", icon="CAMERA_DATA")
        col = box.column(align=True)
        col.prop(p, "pitch")
        col.prop(p, "distance")
        col.prop(p, "fov")
        col.prop(p, "yaw")
        box.prop(p, "scroll_enabled")
        if p.scroll_enabled:
            row = box.row(align=True)
            row.prop(p, "canvas_w")
            row.prop(p, "canvas_h")
        row = box.row(align=True)
        row.operator("ff9mk.pose_camera", icon="VIEW_CAMERA")
        row.operator("ff9mk.read_camera", icon="IMPORT", text="Read Camera")
        box.operator("ff9mk.add_camera", icon="ADD", text="Add Camera")
        if multicam:
            box.label(text=f"{ncam} cameras. Select one + View Camera to frame its backdrop + walkmesh.",
                      icon="OUTLINER_OB_CAMERA")
            box.operator("ff9mk.view_ff9_camera", icon="VIEW_CAMERA", text="View Selected Camera")
        c = None
        try:
            c = ops.selected_or_scene_camera_ff9(context)   # readout follows the selected camera
        except Exception:   # noqa: BLE001 - never let a readout break the panel
            c = None
        if c is not None:
            pd = cam.pitch_deg(c)
            box.label(text=f"FF9: pitch {pd:.1f} deg, FOV {cam.decompose(c)['fov_x_deg']:.1f} deg")
            if cam.pitch_warning(pd):
                wb = box.box()
                wb.alert = True
                wb.label(text="Outside validated FF9 range (<= 50 deg)", icon="ERROR")
                wb.label(text="render is exact; back-edge paint guide may drift")

        box = layout.box()
        box.label(text="Walkmesh", icon="MESH_GRID")
        box.prop(p, "walkmesh")
        row = box.row(align=True)
        row.prop(p, "back_y")
        row.prop(p, "front_y")
        box.operator("ff9mk.compute_guide", icon="IMAGE_REFERENCE")
        box.operator("ff9mk.walkmesh_from_floor", icon="MOD_LATTICE")
        _draw_surfaces(box.box(), p)

        box = layout.box()
        box.label(text="Background Art", icon="IMAGE_DATA")
        box.operator("ff9mk.paint_template", icon="GRID")
        box.prop(p, "template_layers")
        row = box.row(align=True)
        row.operator("ff9mk.add_layer", icon="ADD", text="Add Layer")
        row.operator("ff9mk.clear_layers", icon="TRASH", text="")
        for L in p.layers:
            r = box.row(align=True)
            r.label(text=os.path.basename(L.image) or "(none)", icon="IMAGE_REFERENCE")
            r.prop(L, "z", text="z")
            if multicam:
                r.prop(L, "camera", text="cam")          # which camera's background this layer is
        if not p.layers:
            box.label(text="add painted PNG(s) to model against", icon="INFO")

        box = layout.box()
        box.label(text="Content", icon="OUTLINER_OB_EMPTY")
        row = box.row(align=True)
        row.operator("ff9mk.add_npc", icon="OUTLINER_OB_ARMATURE", text="NPC")
        row.operator("ff9mk.add_gateway", icon="MOD_BOOLEAN", text="Gateway")
        row = box.row(align=True)
        row.operator("ff9mk.add_event", icon="FORCE_FORCE", text="Event")
        row.operator("ff9mk.set_spawn", icon="MESH_UVSPHERE", text="Spawn")
        row = box.row(align=True)
        row.operator("ff9mk.add_waypoint", icon="EMPTY_AXIS", text="Waypoint")
        row.operator("ff9mk.add_arrival", icon="CON_LOCLIKE", text="Arrival")
        row = box.row(align=True)
        sub = row.row(align=True)
        sub.enabled = multicam                            # cam zones need 2+ cameras
        sub.operator("ff9mk.add_camzone", icon="OUTLINER_OB_CAMERA", text="Cam Zone")
        # tally + per-type edit hint for the active marker
        npc_n = sum(1 for o in context.scene.objects if o.get(ops.MARKER_KEY) == "npc")
        gw_n = sum(1 for o in context.scene.objects if o.get(ops.MARKER_KEY) == "gateway")
        ev_n = sum(1 for o in context.scene.objects if o.get(ops.MARKER_KEY) == "event")
        cz_n = sum(1 for o in context.scene.objects if o.get(ops.MARKER_KEY) == "camzone")
        spawn_n = sum(1 for o in context.scene.objects if o.get(ops.MARKER_KEY) == "spawn")
        wp_n = sum(1 for o in context.scene.objects if o.get(ops.MARKER_KEY) == "waypoint")
        ar_n = sum(1 for o in context.scene.objects if o.get(ops.MARKER_KEY) == "arrival")
        tally = f"{npc_n} NPC · {gw_n} gateway · {ev_n} event · {spawn_n} spawn"
        box.label(text=tally + (f" · {ar_n} arrival" if ar_n else "")
                  + (f" · {wp_n} waypoint" if wp_n else "")
                  + (f" · {cz_n} cam-zone" if multicam or cz_n else ""))
        ao = context.active_object
        mk = ao.get(ops.MARKER_KEY) if ao else None
        if mk == "npc":
            col = box.column(align=True)
            col.label(text=f"{ao.name} (move to position)")
            if "ff9_name" in ao:
                col.prop(ao, '["ff9_name"]', text="name")
            col.label(text="model + dialogue/logic: author in the field.toml (joined by name)", icon="INFO")
        elif mk == "gateway":
            col = box.column(align=True)
            col.label(text=f"{ao.name} (move/scale over the exit)")
            for key in ("ff9_to", "ff9_entrance"):
                if key in ao:
                    col.prop(ao, f'["{key}"]', text=key[4:])
        elif mk == "event":
            col = box.column(align=True)
            col.label(text=f"{ao.name} (move/scale over the trigger)")
            for key in ("ff9_name", "ff9_message", "ff9_set_flag", "ff9_once"):
                if key in ao:
                    col.prop(ao, f'["{key}"]', text=key[4:])
            col.label(text="set_flag: -1 = none; once: 1 = fire once, 0 = every entry", icon="INFO")
        elif mk == "camzone":
            col = box.column(align=True)
            col.label(text=f"{ao.name} (place over the target camera's area; no overlaps)")
            if "ff9_to_camera" in ao:
                col.prop(ao, '["ff9_to_camera"]', text="to_camera")
        elif mk == "waypoint":
            col = box.column(align=True)
            col.label(text=f"{ao.name} (move to position)")
            if "ff9_name" in ao:
                col.prop(ao, '["ff9_name"]', text="name")
            col.label(text='reference in a cutscene: walk = "<name>"', icon="INFO")
        elif mk == "spawn":
            col = box.column(align=True)
            col.label(text=f"{ao.name} (move to set spawn)")
            if "ff9_face" in ao:
                col.prop(ao, '["ff9_face"]', text="face")
                col.label(text="face: -1 = default; 0=south (to camera), 64=west, 128=north, 192=east",
                          icon="INFO")
        elif mk == "arrival":
            col = box.column(align=True)
            col.label(text=f"{ao.name} (move to where this door lands the player)")
            for key in ("ff9_entrance", "ff9_face"):
                if key in ao:
                    col.prop(ao, f'["{key}"]', text=key[4:])
            col.label(text="a [[gateway]] arriving with this entrance= lands here; face: -1 = keep",
                      icon="INFO")
        else:
            box.label(text="select a marker to edit its properties", icon="INFO")

        box = layout.box()
        box.label(text="Export", icon="EXPORT")
        col = box.column(align=True)
        col.prop(p, "field_id")
        col.prop(p, "field_name")
        col.prop(p, "area")
        col.prop(p, "text_block")
        box.prop(p, "export_dir")
        box.operator("ff9mk.export_field", icon="FILE_TICK")

        # Battle maps are a SEPARATE pillar (3D Unity geometry, not a flat field) -- its own loop.
        box = layout.box()
        box.label(text="Battle Map (3D)", icon="MESH_ICOSPHERE")
        row = box.row(align=True)
        row.operator("ff9mk.import_battle", icon="IMPORT", text="Import Battle")
        row.operator("ff9mk.export_battle", icon="EXPORT", text="Export Battle")
        if p.bbg_name:
            box.label(text=f"{p.bbg_name}: reshape Group_0/2/4/8 (keep them separate)", icon="INFO")
            box.prop(p, "bbg_dir")
        else:
            box.label(text="Import a BBG_B###.fbx / battle.toml to reshape", icon="INFO")

        # Character / field MODELS (a separate pillar too). Same pattern as Export Field: the add-on does
        # the .glb I/O; the `ff9mapkit` CLI does the p0data work (Import loads a CLI-made .glb; Export writes
        # a .glb + hands you the model-import command).
        box = layout.box()
        box.label(text="3D Model", icon="ARMATURE_DATA")
        box.label(text="Make a .glb: Workspace > Assets > Models > Export .glb...", icon="INFO")
        row = box.row(align=True)
        row.operator("ff9mk.import_model", icon="IMPORT", text="Import Model")
        row.operator("ff9mk.export_model", icon="EXPORT", text="Export Model")
        box.label(text="Then Assets > Models > Edited .glb + Import model (or the copied command).", icon="INFO")

        # A stock SUMMON CAST, view only: the kit captures it through the user's own effect plugin (outside
        # Blender) and writes a .glb + .view.json; Import Cast sets the scene up from the sidecar first.
        box = layout.box()
        box.label(text="Summon Cast (view only)", icon="CAMERA_DATA")
        row = box.row(align=True)
        row.operator("ff9mk.summon_view_command", icon="CONSOLE", text="Cast Command")
        row.operator("ff9mk.import_summon_cast", icon="IMPORT", text="Import Cast")
        box.label(text="Make a cast:  ff9mapkit summon-view make --ef N", icon="INFO")


def register():
    bpy.utils.register_class(FF9MK_PT_panel)


def unregister():
    bpy.utils.unregister_class(FF9MK_PT_panel)

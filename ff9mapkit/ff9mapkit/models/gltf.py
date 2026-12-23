"""Export a FF9 model + its animations to a glTF 2.0 ``.glb`` -- a BLENDER-OPENABLE file (the edit loop's
forward half). Blender can't read the engine-facing FBX-ASCII, and Hades Workshop / AssetStudio either
mangle the mesh or drop the animations; this produces a clean, self-contained ``.glb`` with the skeleton,
skin, textures, AND the model's idle/walk/run clips so a modder can open + scrub + edit it.

Reuses ``extract.read_model`` for geometry (verts are already bind-corrected -- the per-mesh bake G lives in
the vertices, so the glTF skin's inverseBindMatrices are purely rest-derived and one-per-joint) and
``_gltf_io`` for the coordinate-independent binary/animation machinery. The only convention this file owns is
the FF9 (left-handed, Y-DOWN) -> glTF (right-handed, Y-up) change, which is a single-axis mirror: **negate Y**.

SCOPE OF THAT CONVENTION: it is right for UNITY-SIDE model data (field + battle models read through
``extract.read_model``), whose displayed world is itself a reflected image of the raw mesh (Memoria draws it
through a negate-Y / ``localScale (-1,-1,1)`` world). It is NOT a faithful frame for the special-effect
plugin's PSX-native data (a stock summon's creature, props and camera): that world is RIGHT-handed (y down,
z forward, ``det M.R = +0.997`` on every frame with a camera measured), so negate-Y alone shows it as a
LEFT-RIGHT MIRROR.
``summon-export`` / ``summon-rig-ref`` / both summon-import routes keep this file's frame anyway (the
transplant round trip depends on it); the viewing export pre-conditions its model into a proper frame
(``ff9mapkit.summons.view.frame``) and marks the file VIEW-ONLY in ways that survive a Blender re-export,
which :func:`import_gltf` and ``anim.parse_gltf_animations`` refuse (:func:`refuse_view_only`).
"""
from __future__ import annotations

import re
from pathlib import Path

from .. import catalog, config
from . import extract, _gltf_io, fbx_skin, export
from ._gltf_io import GltfBuffer, FLOAT, UNSIGNED_INT, UNSIGNED_SHORT, ARRAY_BUFFER, ELEMENT_ARRAY_BUFFER
from .fbx_skin import _mat_trs, _mat_mul, _mat_inv

DEFAULT_SCALE = 0.01                # FF9 models are ~hundreds of units tall; 0.01 -> a Blender-friendly few metres
DEFAULT_ACTIONS = ("idle", "walk", "run", "turn_l", "turn_r")


# ---------------------------------------------------------------- FF9 -> glTF(RH,Y-up): negate Y
#
# FF9's engine world is effectively Y-DOWN (the model's "up" is toward -Y -- Vivi's head sits at min-Y; cf.
# the walkmesh's `-worldY` and the canvas Y-inversion). glTF/Blender want RIGHT-handed **Y-UP**. A single-axis
# **negate-Y** mirror does BOTH at once: it flips Y-down->Y-up (model stands upright) AND flips handedness
# (LH->RH). (A negate-X mirror -- the mainstream Unity->glTF convention for Y-UP source models -- would leave
# FF9 upside-down.) det = -1, so triangle winding is reversed at emit (see the primitive loop).

def _cpos(v, s):
    """Position / bone translation: mirror Y (FF9 Y-down -> glTF Y-up), apply the uniform scale bake."""
    return [v[0] * s, -v[1] * s, v[2] * s]


def _cnrm(v):
    """Normal: mirror Y, no scale."""
    return [v[0], -v[1], v[2]]


def _cquat(q):
    """Rotation quaternion (x,y,z,w) under a negate-Y coordinate mirror -> (-x,y,-z,w) (keep the flipped
    axis' component (y) + w, negate the two perpendicular components (x,z)). The load-bearing remap."""
    return [-q[0], q[1], -q[2], q[3]]


# ---------------------------------------------------------------- the VIEW-ONLY stamp
# A viewing export (``summons.view.frame.stamp_view_only``) is written in a DIFFERENT frame from this module's
# negate-Y one, so reading it back through the round-trip importers would deploy a reflected, inside-out
# model: they refuse it instead. The mark has to survive the one thing a view file is for -- being opened in
# Blender -- and Blender's glTF exporter ALWAYS drops ``asset.extras``, keeps node/scene extras only with
# "Custom Properties" on, and keeps node and mesh NAMES always. So the mark is written in all three places
# and found in any of them.
VIEW_ONLY_KEY = "view_only"
VIEW_FRAME_KEY = "ff9_frame"
#: the token a view file's mesh nodes and meshes carry in their NAME (Blender may append ``.001``)
VIEW_NAME_MARK = "__ff9_view_only"


def _extras(obj) -> dict:
    """``obj.extras`` as a dict -- glTF lets ``extras`` be any JSON value, so a non-object reads as empty."""
    ex = obj.get("extras") if isinstance(obj, dict) else None
    return ex if isinstance(ex, dict) else {}


def view_only_mark(gltf: dict):
    """Where a viewing export's mark is, as ``(frame_tag, where)``, or None for an ordinary file."""
    ex = _extras(gltf.get("asset"))
    if ex.get(VIEW_ONLY_KEY):
        return ex.get(VIEW_FRAME_KEY, "?"), "asset.extras"
    for key in ("scenes", "nodes"):
        for i, obj in enumerate(gltf.get(key) or []):
            ex = _extras(obj)
            if ex.get(VIEW_ONLY_KEY):
                return ex.get(VIEW_FRAME_KEY, "?"), f"{key}[{i}].extras"
    for key in ("nodes", "meshes"):
        for obj in gltf.get(key) or []:
            name = obj.get("name") if isinstance(obj, dict) else None
            if isinstance(name, str) and VIEW_NAME_MARK in name:
                return "?", f"the name {name!r}"
    return None


def is_view_only(gltf: dict) -> bool:
    """True if ``gltf`` carries a viewing export's mark (asset/scene/node extras, or a marked name)."""
    return view_only_mark(gltf) is not None


def refuse_view_only(gltf: dict, what: str) -> None:
    """Raise ``ValueError`` if ``gltf`` is a viewing export -- the round-trip importers' one guard."""
    mark = view_only_mark(gltf)
    if mark is not None:
        frame, where = mark
        raise ValueError(
            f"{what}: this glTF is a VIEW-ONLY export (frame {frame!r}, marked in {where}; written by "
            f"`summon-view`) -- it is in a different coordinate frame from the kit's import path, so importing it "
            f"would deploy a mirrored, inside-out model. Import a file from `model-gltf` / `summon-export` / "
            f"`summon-rig-ref` instead.")


def _mat4_colmajor(m):
    """A row-major 4x4 (list-of-rows) -> glTF's column-major flat 16."""
    return [m[r][c] for c in range(4) for r in range(4)]


def _sign_continuous(quats):
    """Flip the sign of any quaternion whose dot with the previous one is negative (same rotation, but keeps
    neighbours in one hemisphere so a glTF viewer's slerp/nlerp doesn't take the 360-degree long way)."""
    out = []
    prev = None
    for q in quats:
        if prev is not None and sum(a * b for a, b in zip(q, prev)) < 0.0:
            q = [-c for c in q]
        out.append(q)
        prev = q
    return out


# ---------------------------------------------------------------- animation clip selection

# Neutral-rest first: 'stand' is the plain standing pose; 'idle1'/'idle2' are periodic FIDGETS (e.g.
# Zidane's idle1 is a yawn), so they must not lead. Anything not listed sorts after (disc/pick order).
_ON_FOOT_ORDER = ("stand", "idle", "idle1", "idle2", "walk", "run", "turn", "turn_l", "turn_r")
_ONFOOT_RANK = {a: i for i, a in enumerate(_ON_FOOT_ORDER)}


def _select_anim_keys(geo, geo_id, anims, p0d5_env):
    """Resolve which clips to embed -> [(action_label, animKey, folder_id)] present on disc. ``anims`` is
    'auto' (the model's named idle/walk/run/turn clips), 'all' (every clip in its OWN folder), 'none', or a
    comma/space list of action labels / raw anim ids.

    A clip is located the way the ENGINE locates it (``catalog.locate_animation``): the model's own id
    folder first, then the AnimationDB name-token redirect to a DONOR model's folder (Memoria
    ``GetRenameAnimationDirectory``), falling through same-name duplicate ids. So ``GEO_NPC_F1_BBA``'s
    catalog idle=560 embeds from ``Animations/112/`` (``GEO_NPC_F0_BBA``'s folder) instead of silently
    dropping -- Memoria binds clips by bone NAME, so a same-rig-family donor clip binds cleanly. 'auto'
    prefers own-folder clips and donor-locates only the core actions the own folder lacks; explicit labels
    and raw ids always follow the redirect."""
    if anims in (None, "none", "off"):
        return []
    gid = int(geo_id)
    disc = _gltf_io.anim_disc_map(p0d5_env)                    # {folder_id: set(animKey)} -- one pass
    on_disc = sorted(disc.get(gid) or ())                      # the model's OWN folder
    actions = catalog.animations_for_model(geo) or {}          # {action_label: anim_id}
    picked: list = []
    if anims == "all":
        picked = [(str(k), k, gid) for k in on_disc]
    elif anims in ("auto", "", "default"):
        on_disc_set = set(on_disc)
        for act in DEFAULT_ACTIONS:
            aid = actions.get(act)
            if aid is not None and aid in on_disc_set:
                picked.append((act, aid, gid))
        if len({a for _, a, _ in picked}) < 3:                 # thin/mismatched catalog -> top up from the folder
            # Prefer ON-FOOT locomotion clips (idle/stand/run/walk/turn) over mount/misc, and give every clip a
            # FRIENDLY label (its ANH action suffix) instead of a raw numeric id -- so an overworld WALKER like
            # Zidane comes in standing with readable Action names, not straddling an (absent) chocobo with clips
            # named "1143". (His lowest-id clips are the chocobo-RIDING ones -- disc order alone surfaced those.)
            seen = {a for _, a, _ in picked}
            id_to_label = {aid: lbl for lbl, aid in actions.items()}

            def _lbl(k):
                lbl = id_to_label.get(k)
                if lbl:
                    return lbl
                nm = catalog.animation_name(k)                 # ANH_SUB_W0_001_FLY_CHO -> "fly_cho"
                parts = nm.split("_") if nm else []
                return "_".join(parts[4:]).lower() if len(parts) >= 5 else str(k)

            rank = {k: i for i, k in enumerate(on_disc)}
            cand = [(_lbl(k), k) for k in on_disc if k not in seen]
            cand.sort(key=lambda lk: (_ONFOOT_RANK.get(lk[0], len(_ON_FOOT_ORDER)), rank[lk[1]]))  # neutral-first
            for lbl, aid in cand:
                if len(picked) >= 4:
                    break
                picked.append((lbl, aid, gid))
                seen.add(aid)
        # Donor fill: core actions the own folder does NOT cover, located via the engine redirect -- the
        # GEO_NPC_F1_BBA class (2 niche native clips; idle/walk/run/turns all live in the F0 donor's folder).
        have = {lbl for lbl, _, _ in picked}
        seen_keys = {a for _, a, _ in picked}
        for act in DEFAULT_ACTIONS:
            if act in have:
                continue
            aid = actions.get(act)
            loc = catalog.locate_animation(aid, gid, disc) if aid is not None else None
            if loc and loc[0] not in seen_keys:
                picked.append((act, loc[0], loc[1]))
                seen_keys.add(loc[0])
        # neutral-first overall: idle/walk/run/turns lead, niche natives follow (stable within a rank)
        picked.sort(key=lambda t: _ONFOOT_RANK.get(t[0], len(_ON_FOOT_ORDER)))
    else:
        toks = [t for t in str(anims).replace(",", " ").split() if t]
        for t in toks:
            aid = int(t) if t.isdigit() else actions.get(t)
            loc = catalog.locate_animation(aid, gid, disc) if aid is not None else None
            if loc:
                # a raw id is labelled by the key that actually resolved (a phantom duplicate id lands on
                # its on-disc sibling, and the label must match what's really embedded)
                picked.append((t if not t.isdigit() else str(loc[0]), loc[0], loc[1]))
    # de-dup by animKey, keep first label
    seen, out = set(), []
    for lbl, aid, folder in picked:
        if aid not in seen:
            seen.add(aid)
            out.append((lbl, aid, folder))
    return out


# ---------------------------------------------------------------- exporter

def build_model_gltf(model: dict, clips, buf, *, scale: float = DEFAULT_SCALE,
                     label_overrides=None, bone_labels: bool = True) -> tuple:
    """Build -- but do not write -- the glTF for an ALREADY-READ model struct + PRE-DECODED animation clips:
    ``(gltf_dict, info)``, where ``buf`` now holds the binary chunk and ``info`` is :func:`emit_model_gltf`'s
    manifest without its ``path``. Split out of :func:`emit_model_gltf` (which is this plus the write, byte
    for byte the same file as before the split) so a caller can add to the document before it is written --
    the viewing export stamps it and appends its cast animation.

    ``clips`` is a list of ``(action_label, anim_key, folder_id, clip)`` tuples where ``clip`` is a decoded
    :func:`ff9mapkit.models._gltf_io.read_clip` struct (or None -- skipped, exactly as an unresolved clip was
    before this factor-out); ``folder_id != model['geo_id']`` marks a DONOR-folder clip in the manifest.
    ``buf`` is a fresh :class:`~ff9mapkit.models._gltf_io.GltfBuffer` (the caller creates it so the
    accessor/bufferView emission order is wholly this function's). ``scale`` / ``label_overrides`` /
    ``bone_labels`` behave exactly as in :func:`export_gltf`."""
    bones = model["bones"]
    meshes = model["meshes"]
    materials = model["materials"]
    s = float(scale)
    from . import bone_labels as _bl
    labels = _bl.labels_for(bones, prefab_id=model.get("prefab_id"),
                            geo=model.get("geo")) if bone_labels else {}

    # bone bookkeeping: node index (bones first, then the mesh nodes), joint index (position in skin.joints),
    # bone NUMBER -> joint index (weights are keyed by FF9 bone number).
    by_name = {b["name"]: b for b in bones}
    node_of = {b["name"]: i for i, b in enumerate(bones)}       # bone name -> glTF node index
    joint_of_num = {extract._bone_num(b["name"]): i for i, b in enumerate(bones)}
    children = {b["name"]: [] for b in bones}
    for b in bones:
        if b["parent"] is not None and b["parent"] in children:
            children[b["parent"]].append(node_of[b["name"]])

    # converted rest world matrix per bone (for inverseBindMatrices; Path A -- recompute from converted nodes)
    _wcache: dict = {}

    def world(name):
        if name in _wcache:
            return _wcache[name]
        b = by_name[name]
        local = _mat_trs(_cpos(b["pos"], s), _cquat(b["rot"]), b["scale"])
        _wcache[name] = local if b["parent"] is None else _mat_mul(world(b["parent"]), local)
        return _wcache[name]

    # --- skin: joints + inverseBindMatrices ---
    ibm_flat: list = []
    for b in bones:
        ibm_flat += _mat4_colmajor(_mat_inv(world(b["name"])))
    ibm_acc = buf.add(ibm_flat, FLOAT, "MAT4")
    skin = {"joints": [node_of[b["name"]] for b in bones], "inverseBindMatrices": ibm_acc,
            "skeleton": node_of[model["root_bone"]]}

    # --- nodes: bones (TRS + children) then the mesh node (mesh + skin) ---
    # A bone node's NAME is the raw boneNNN decorated with its anatomical label (bone012_R_hand)
    # when one is known -- display only. The FF9 bone number rides in BOTH the name prefix and the
    # ff9_bone_num extra (Blender round-trips node extras as bone custom properties), so the return
    # path never depends on the label.
    nodes: list = []
    for b in bones:
        n = {"name": _bl.decorate(b["name"], labels)}
        num = extract._bone_num(b["name"])
        if num is not None:
            n["extras"] = {"ff9_bone_num": num}
        t = _cpos(b["pos"], s)
        r = _cquat(b["rot"])
        sc = b["scale"]
        if any(abs(v) > 1e-9 for v in t):
            n["translation"] = t
        if any(abs(v) > 1e-9 for v in (r[0], r[1], r[2])) or abs(r[3] - 1.0) > 1e-9:
            n["rotation"] = r
        if any(abs(v - 1.0) > 1e-9 for v in sc):
            n["scale"] = list(sc)
        if children[b["name"]]:
            n["children"] = children[b["name"]]
        nodes.append(n)

    # --- textures / materials (embed PNGs into the buffer as image bufferViews) ---
    img_of_stem: dict = {}
    gltf_images: list = []
    gltf_textures: list = []
    gltf_materials: list = []
    for mat in materials:
        stem = mat.get("texture")
        tex_index = None
        if stem is not None:
            if stem not in img_of_stem:
                img = model["textures"].get(stem)
                if img is not None:
                    import io
                    bio = io.BytesIO()
                    img.save(bio, format="PNG")
                    view = buf._view(bio.getvalue())            # raw PNG bytes as a bufferView
                    gltf_images.append({"name": stem, "bufferView": view, "mimeType": "image/png"})
                    gltf_textures.append({"source": len(gltf_images) - 1, "sampler": 0})
                    img_of_stem[stem] = len(gltf_textures) - 1
                else:
                    img_of_stem[stem] = None
            tex_index = img_of_stem[stem]
        pbr = {"metallicFactor": 0.0, "roughnessFactor": 1.0}
        if tex_index is not None:
            pbr["baseColorTexture"] = {"index": tex_index, "texCoord": 0}
        gltf_materials.append({"name": mat["name"], "pbrMetallicRoughness": pbr,
                               "alphaMode": "MASK", "alphaCutoff": 0.5, "doubleSided": True})

    # --- mesh primitives: ONE named glTF mesh + node PER FF9 part (not one fused mesh) --------------------
    # Each FF9 SkinnedMeshRenderer (body / long_hair / rubber_band / short_hair / ...) becomes its own glTF
    # mesh + node, NAMED after the part, so Blender shows distinct editable objects. That (a) stops a
    # proportional-edit on one part from dragging a small neighbour (Garnet's 38-vert scrunchie sat fused to
    # the shoulder in the old single-mesh export), and (b) lets the return path match parts BY NAME (robust)
    # instead of a vertex-count heuristic. The engine's ModelFactory has NAME-keyed per-model branches
    # (Garnet's garnetShortHairTable does GetChildByName("long_hair"/"short_hair")), so part names are
    # load-bearing -- carry them faithfully. Each mesh node stamps ff9_geo/ff9_mesh in extras (Blender keeps
    # node extras as object custom properties + round-trips them), so `model-import` auto-detects the source.
    gltf_meshes: list = []
    mesh_nodes: list = []
    warnings: list = []
    for mi, me in enumerate(meshes):
        if model.get("per_mesh_bind") and mi < len(model["per_mesh_bind"]) and model["per_mesh_bind"][mi] is None \
                and me["weights"]:
            warnings.append(f"mesh {me['name']!r} had no bind correction (per-bone variation) -- it may be "
                            f"mis-oriented in the glTF (rare; see docs)")
        pos_flat, nrm_flat, uv_flat, joints_flat, weights_flat = [], [], [], [], []
        has_n = bool(me.get("normals"))
        for vi, v in enumerate(me["verts"]):
            pos_flat += _cpos(v, s)
            if has_n:
                nrm_flat += _cnrm(me["normals"][vi])
            uv = me["uvs"][vi] if vi < len(me["uvs"]) else [0.0, 0.0]
            uv_flat += [uv[0], 1.0 - uv[1]]                     # glTF UV origin is top-left
            infl = sorted(me["weights"][vi], key=lambda t: -t[1])[:4]   # keep top-4 by weight (engine caps at 4)
            js = [joint_of_num.get(bn, 0) for bn, _ in infl]
            ws = [w for _, w in infl]
            while len(js) < 4:
                js.append(0)
                ws.append(0.0)
            tot = sum(ws) or 1.0
            joints_flat += js
            weights_flat += [w / tot for w in ws]
        pos_acc = buf.add(pos_flat, FLOAT, "VEC3", target=ARRAY_BUFFER, minmax=True)
        attrs = {"POSITION": pos_acc}
        if has_n:
            attrs["NORMAL"] = buf.add(nrm_flat, FLOAT, "VEC3", target=ARRAY_BUFFER)
        attrs["TEXCOORD_0"] = buf.add(uv_flat, FLOAT, "VEC2", target=ARRAY_BUFFER)
        attrs["JOINTS_0"] = buf.add(joints_flat, UNSIGNED_SHORT, "VEC4", target=ARRAY_BUFFER)
        attrs["WEIGHTS_0"] = buf.add(weights_flat, FLOAT, "VEC4", target=ARRAY_BUFFER)
        prims: list = []
        for sub in me["submeshes"]:
            idx = []
            for a, b2, c in sub["tris"]:
                idx += [a, c, b2]                              # reverse winding (negate-Y flips handedness)
            idx_acc = buf.add(idx, UNSIGNED_INT, "SCALAR", target=ELEMENT_ARRAY_BUFFER)
            prim = {"attributes": attrs, "indices": idx_acc, "mode": 4}
            if sub["material_idx"] < len(gltf_materials):
                prim["material"] = sub["material_idx"]
            prims.append(prim)
        part = me.get("name") or f"mesh{mi}"
        gltf_meshes.append({"name": part, "primitives": prims})
        node_idx = len(nodes)
        nodes.append({"name": part, "mesh": mi, "skin": 0,
                      "extras": {"ff9_geo": model["geo"], "ff9_geo_id": model["geo_id"],
                                 "ff9_scale": s, "ff9_mesh": part}})
        mesh_nodes.append(node_idx)

    # --- animations (clips are pre-resolved + decoded by the caller -- no p0data touched here) ---
    gltf_anims: list = []
    anim_labels: list = []
    donor_anims: dict = {}                                     # folder_id -> [labels] embedded from a DONOR folder
    for label, key, folder, clip in clips:
        if not clip or not clip["bones"]:
            continue
        samplers, channels = [], []
        for path, ch in clip["bones"].items():
            bnum = extract._bone_num(path.split("/")[-1])
            if bnum not in joint_of_num:
                continue
            node = node_of[by_name.get(f"bone{bnum:03d}", {}).get("name", "")] if f"bone{bnum:03d}" in by_name else None
            if node is None:
                continue
            # rotation channel (the animated one)
            rot = ch.get("rot")
            if rot and len(rot) >= 2:
                times = [t for t, _ in rot]
                quats = _sign_continuous([_cquat(list(q)) for _, q in rot])
                tin = buf.add(times, FLOAT, "SCALAR", minmax=True)
                rout = buf.add([c for q in quats for c in q], FLOAT, "VEC4")
                samplers.append({"input": tin, "output": rout, "interpolation": "LINEAR"})
                channels.append({"sampler": len(samplers) - 1, "target": {"node": node, "path": "rotation"}})
            # position channel -- only where it actually moves (root walk translation); skip 2-key constants
            pos = ch.get("pos")
            if pos and len(pos) > 2:
                times = [t for t, _ in pos]
                pout = [c for _, p in pos for c in _cpos(list(p), s)]
                tin = buf.add(times, FLOAT, "SCALAR", minmax=True)
                pacc = buf.add(pout, FLOAT, "VEC3")
                samplers.append({"input": tin, "output": pacc, "interpolation": "LINEAR"})
                channels.append({"sampler": len(samplers) - 1, "target": {"node": node, "path": "translation"}})
            # scale channel -- mirror-invariant (no coord flip, no unit bake), emitted ONLY where it actually
            # varies (nearly every FF9 bone carries a CONSTANT scale curve; exporting those would bloat the
            # glTF + clutter Blender). So a modder can scrub + edit a real squash/stretch clip.
            scl = ch.get("scale")
            if scl and len(scl) >= 2:
                v0 = scl[0][1]
                if any(abs(c - c0) > 1e-4 for _, v in scl for c, c0 in zip(v, v0)):
                    times = [t for t, _ in scl]
                    sout = [c for _, v in scl for c in v]
                    tin = buf.add(times, FLOAT, "SCALAR", minmax=True)
                    sacc = buf.add(sout, FLOAT, "VEC3")
                    samplers.append({"input": tin, "output": sacc, "interpolation": "LINEAR"})
                    channels.append({"sampler": len(samplers) - 1, "target": {"node": node, "path": "scale"}})
        if channels:
            # A caller (e.g. playable-anims) can NAME each Action by what it does ("23_attack") via
            # label_overrides[key] -- the raw numeric key is otherwise unreadable in Blender's Action list.
            name = str((label_overrides or {}).get(key, label))
            # Stamp the routing key so the return path (models.anim) can write each clip back to
            # Animations/{geoId}/{key}.anim even if Blender renames the Action -- extras survive a glTF
            # round-trip as Action custom properties; a purely-numeric name is the fallback.
            gltf_anims.append({"name": name, "samplers": samplers, "channels": channels,
                               "extras": {"ff9_anim_key": key, "ff9_anim_label": name}})
            anim_labels.append(name)
            if folder != model["geo_id"]:
                donor_anims.setdefault(folder, []).append(name)

    # --- assemble ---
    gltf = {
        # stamp the source model + scale so `model-import` can auto-detect them (no need to retype --like)
        "asset": {"version": "2.0", "generator": "ff9mapkit",
                  "extras": {"ff9_geo": model["geo"], "ff9_geo_id": model["geo_id"], "ff9_scale": s}},
        "scene": 0,
        "scenes": [{"nodes": [node_of[model["root_bone"]], *mesh_nodes]}],
        "nodes": nodes,
        "meshes": gltf_meshes,
        "skins": [skin],
        "materials": gltf_materials,
        "samplers": [{"magFilter": 9728, "minFilter": 9728, "wrapS": 10497, "wrapT": 10497}],
        "accessors": buf.accessors,
        "bufferViews": buf.bufferViews,
    }
    if gltf_images:
        gltf["images"] = gltf_images
        gltf["textures"] = gltf_textures
    if gltf_anims:
        gltf["animations"] = gltf_anims

    return gltf, {
            "geo": model["geo"], "geo_id": model["geo_id"],
            "bone_labels": len(labels),
            "bones": len(bones), "meshes": len(meshes),
            "primitives": sum(len(gm["primitives"]) for gm in gltf_meshes),
            "verts": sum(len(m["verts"]) for m in meshes), "textures": len(gltf_images),
            "anims": anim_labels, "scale": s, "warnings": warnings,
            # clips embedded from a DONOR model's folder via the engine's AnimationDB redirect (label lists
            # keyed by folder, with the folder-owning GEO name for the CLI's provenance note)
            "donor_anims": [{"folder": f, "model": (catalog.model(f).name if catalog.model(f) else None),
                             "labels": labels} for f, labels in sorted(donor_anims.items())]}


def emit_model_gltf(model: dict, clips, buf, out, *, scale: float = DEFAULT_SCALE,
                    label_overrides=None, bone_labels: bool = True) -> dict:
    """Emit a ``.glb`` for an ALREADY-READ model struct + PRE-DECODED animation clips -- the p0data-free core
    of :func:`export_gltf`. Factored out so a non-p0data source (e.g. a custom summon built from local ef###
    bytes) can reuse the kit's proven glTF writer without touching ``extract.read_model`` /
    ``_select_anim_keys`` / ``_gltf_io.read_clip``. :func:`build_model_gltf` + the write: writes ``out`` and
    returns the manifest :func:`export_gltf` returns. Arguments as in :func:`build_model_gltf`."""
    gltf, info = build_model_gltf(model, clips, buf, scale=scale, label_overrides=label_overrides,
                                  bone_labels=bone_labels)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    _gltf_io.write_glb(gltf, buf.blob, out)
    man = {"geo": info["geo"], "geo_id": info["geo_id"], "path": str(out)}
    man.update((k, v) for k, v in info.items() if k not in man)
    return man


def export_gltf(token: str, out_path, *, anims="auto", scale: float = DEFAULT_SCALE, game=None,
                label_overrides=None, bone_labels: bool = True, _model=None) -> dict:
    """Write a ``.glb`` for ``token`` (GEO name or id) at ``out_path``. Returns a manifest (counts + anims).
    ``bone_labels`` decorates each bone NODE NAME with its plain-language anatomical guess
    (``bone012`` -> ``bone012_R_hand``, the baked family consensus -- see models/bone_labels.py) so the
    Blender outliner is legible; purely cosmetic (the raw number stays in the name + ``ff9_bone_num``
    extras, and every return path parses either form). Pass False for raw ``boneNNN`` names.
    ``_model`` is an internal hook to pass a pre-read struct (bulk sweeps) and skip the p0data4 read.

    The p0data-coupled half only: read the model (p0data4), resolve + decode the requested clips (p0data5),
    then hand both to the pure :func:`emit_model_gltf`. ``anims`` = 'auto' / 'all' / 'none' / a comma-space
    list (see :func:`_select_anim_keys`)."""
    model = _model if _model is not None else extract.read_model(token, game=game)
    buf = GltfBuffer()
    clips: list = []
    if anims not in (None, "none", "off"):
        env5 = extract._unitypy().load(str(config.find_game_path(game) / "StreamingAssets" / "p0data5.bin"))
        selected = _select_anim_keys(model["geo"], model["geo_id"], anims, env5)
        clips = [(label, key, folder, _gltf_io.read_clip(env5, folder, key))
                 for label, key, folder in selected]
    return emit_model_gltf(model, clips, buf, out_path, scale=scale,
                           label_overrides=label_overrides, bone_labels=bone_labels)


# ================================================================ RETURN path: glTF -> kit Model struct
# The inverse of the forward conversion. negate-Y is an involution, so the axis flip is the SAME op; only the
# uniform scale un-bakes (divide by S) and the winding/UV flips reverse (they're also self-inverse).

def _icpos(v, s):
    return [v[0] / s, -v[1] / s, v[2] / s]


def _icnrm(v):
    return [v[0], -v[1], v[2]]


def _icquat(q):
    return [-q[0], q[1], -q[2], q[3]]


def _node_local_trs(node):
    """A glTF node's local (translation, rotation xyzw, scale). Decomposes ``matrix`` if present (else TRS)."""
    if "matrix" in node:
        import math
        m = node["matrix"]                                   # column-major 16
        col = [[m[c * 4 + r] for r in range(4)] for c in range(4)]
        t = [col[3][0], col[3][1], col[3][2]]
        sx = math.sqrt(sum(col[0][k] ** 2 for k in range(3))) or 1.0
        sy = math.sqrt(sum(col[1][k] ** 2 for k in range(3))) or 1.0
        sz = math.sqrt(sum(col[2][k] ** 2 for k in range(3))) or 1.0
        R = [[col[0][0] / sx, col[1][0] / sy, col[2][0] / sz],
             [col[0][1] / sx, col[1][1] / sy, col[2][1] / sz],
             [col[0][2] / sx, col[1][2] / sy, col[2][2] / sz]]
        tr = R[0][0] + R[1][1] + R[2][2]
        if tr > 0:
            w = math.sqrt(tr + 1.0) * 0.5
            x = (R[2][1] - R[1][2]) / (4 * w); y = (R[0][2] - R[2][0]) / (4 * w); z = (R[1][0] - R[0][1]) / (4 * w)
        else:
            i = max(range(3), key=lambda k: R[k][k])
            j, k = (i + 1) % 3, (i + 2) % 3
            sN = math.sqrt(1.0 + R[i][i] - R[j][j] - R[k][k]) * 2.0
            q = [0.0, 0.0, 0.0, 0.0]
            q[3] = (R[k][j] - R[j][k]) / sN
            q[i] = 0.25 * sN
            q[j] = (R[j][i] + R[i][j]) / sN
            q[k] = (R[k][i] + R[i][k]) / sN
            x, y, z, w = q
        return t, [x, y, z, w], [sx, sy, sz]
    return (list(node.get("translation", [0.0, 0.0, 0.0])),
            list(node.get("rotation", [0.0, 0.0, 0.0, 1.0])),
            list(node.get("scale", [1.0, 1.0, 1.0])))


def _root_parent_matrix(root_ni, parent_of, nodes, joint_set):
    """Compose the LOCAL matrices of a skin root joint's non-joint ancestors (the Blender Armature object / any
    empties BETWEEN the scene and bone000), top-down, into one row-major 4x4. Identity when the root joint is a
    direct scene child (our own export) OR every such ancestor is untransformed (a normal Blender re-export --
    ``export_yup`` bakes the axis conversion into the bones and leaves the Armature node identity)."""
    chain = []
    ni = parent_of.get(root_ni)
    while ni is not None and ni not in joint_set:
        chain.append(ni)
        ni = parent_of.get(ni)
    m = [[1.0 if i == j else 0.0 for j in range(4)] for i in range(4)]
    for ni in reversed(chain):                                # top-down so m = A_top * ... * A_bottom
        t, q, sc = _node_local_trs(nodes[ni])
        m = _mat_mul(m, _mat_trs(t, q, sc))
    return m


def _looks_identity(m, *, eps_t=1e-3, eps_r=1e-4, eps_s=1e-3) -> bool:
    """True if a row-major 4x4 is (within tolerance) identity -- no translation, rotation, non-unit scale, or
    shear. Tolerances are generous so float noise in a clean Blender export never trips the non-identity guard,
    yet any DELIBERATE armature move/rotate/scale (>~1mm / >~0.006deg / >0.1%) is caught."""
    for i in range(3):
        for j in range(3):
            if abs(m[i][j] - (1.0 if i == j else 0.0)) > (eps_s if i == j else eps_r):
                return False
    return all(abs(m[i][3]) <= eps_t for i in range(3))


def check_root_parent_transforms(nodes, joints) -> None:
    """Raise if any skin root joint has a NON-identity non-joint ancestor -- a live transform on the Blender
    Armature object (or a parent empty) that FF9 can't carry on a root bone. The engine parents a model's root
    bone to the identity base object (``ModelImporter.cs`` root branch -- its own TODO: intermediate
    GameObjects would be needed for a real root-parent transform), and our engine-facing FBX gives the root an
    IDENTITY 'Armature' Null. Such a transform would otherwise be SILENTLY DROPPED in every import path (the
    stamped/``--like`` paths keep the pristine skeleton; a re-rig drops the non-joint parent) -> the model
    imports at the wrong size/orientation with no warning. Refuse it loudly with the one-click Blender fix."""
    joint_set = set(joints)
    parent_of = {}
    for ni, node in enumerate(nodes):
        for ch in node.get("children", []) or []:
            parent_of[ch] = ni
    for ni in joints:
        if parent_of.get(ni) in joint_set:
            continue                                          # not a root joint (its parent is another bone)
        if not _looks_identity(_root_parent_matrix(ni, parent_of, nodes, joint_set)):
            nm = nodes[ni].get("name", f"node{ni}") if ni < len(nodes) else f"node{ni}"
            raise ValueError(
                f"the object above {nm} (the Blender Armature / a parent empty) has a live transform "
                f"(move / rotate / scale) that FF9 can't carry on a root bone -- it would be dropped and the "
                f"model would import at the wrong size or orientation. In Blender select the Armature (and any "
                f"parent), then Object > Apply > All Transforms (Ctrl+A) so the transform bakes into the bones "
                f"+ mesh, and re-export. (A non-uniform armature scale must be applied too; per-bone scale "
                f"inside the rig is fine.)")


def import_gltf(path, *, scale: float = DEFAULT_SCALE) -> dict:
    """Parse a glTF ``.glb``/``.gltf`` back into the kit's Model struct (the shape ``fbx_skin.emit_skinned_fbx``
    consumes), applying the inverse (negate-Y, /scale) conversion. Full round-trip: skeleton + skin + mesh.

    Skeleton nodes carry the bone number in their NAME -- raw ``boneNNN`` or the label-decorated
    ``boneNNN_R_hand`` our exporter stamps (either may wear a Blender ``.001`` dedup suffix); the
    ``ff9_bone_num`` node extra is the fallback. A skin joint with none of those fails loud. The
    parsed skeleton is CANONICALIZED back to raw ``boneNNN`` names (labels never reach the engine
    -- the FBX importer reads the trailing digits of the bone name).
    Weights are re-keyed to FF9 bone NUMBER via the joint->node->name map, pruned + capped at 4."""
    s = float(scale)
    from . import bone_labels as _bl
    gltf, blob = _gltf_io.read_glb(path)
    refuse_view_only(gltf, f"cannot import {path}")
    nodes = gltf.get("nodes", [])
    skins = gltf.get("skins", [])
    if not skins:
        raise ValueError("glTF has no skin -- this importer expects a skinned FF9 model (armature + mesh)")
    skin = skins[0]
    joints = skin["joints"]
    check_root_parent_transforms(nodes, joints)               # refuse a live armature transform FF9 can't carry

    parent_of = {}
    for ni, node in enumerate(nodes):
        for ch in node.get("children", []) or []:
            parent_of[ch] = ni
    name_of = {ni: nodes[ni].get("name", f"node{ni}") for ni in range(len(nodes))}

    def bone_name(ni):
        num = _bl.bone_num_lenient(name_of[ni])
        if num is None:
            num = (nodes[ni].get("extras") or {}).get("ff9_bone_num") if ni < len(nodes) else None
        if num is None and str(name_of[ni]).startswith("neutral_bone"):
            raise ValueError("some vertices have no bone weight (Blender adds a bone called neutral_bone for them). "
                             "In Edit Mode use Select > Select All by Trait > Ungrouped Vertices, assign them to a "
                             "bone, and export again.")
        if num is None:
            raise ValueError(f"glTF skin joint node {name_of[ni]!r} isn't named boneNNN (or a labeled "
                             f"boneNNN_...) -- can't map it to an FF9 bone. Rename armature bones back to "
                             f"bone000.. (don't rename/add non-FF9 bones; the kit's _label suffixes are fine).")
        return f"bone{int(num):03d}"

    joint_set = set(joints)
    bones = []
    for ni in joints:
        nm = bone_name(ni)
        p = parent_of.get(ni)
        parent_name = bone_name(p) if (p is not None and p in joint_set) else None    # a non-joint parent -> root
        t, q, sc = _node_local_trs(nodes[ni])
        bones.append({"name": nm, "parent": parent_name,
                      "pos": _icpos(t, s), "rot": _icquat(q), "scale": sc})
    root_bone = next((b["name"] for b in bones if b["parent"] is None), bones[0]["name"] if bones else None)
    num_of_joint = {j: extract._bone_num(bone_name(joints[j])) for j in range(len(joints))}

    # materials: glTF material -> {name, texture stem} (recovered from the base-color image name)
    gmats = gltf.get("materials", [])
    gtex = gltf.get("textures", [])
    gimg = gltf.get("images", [])

    def mat_stem(gi):
        try:
            ti = gmats[gi]["pbrMetallicRoughness"]["baseColorTexture"]["index"]
            return gimg[gtex[ti]["source"]].get("name")
        except Exception:
            return None

    # Recover each part's NAME (the load-bearing bit -- see export_gltf). Prefer the mesh node's ff9_mesh
    # extra (survives a Blender round-trip as an object custom property), then the node/object NAME, then the
    # glTF mesh name; strip Blender's ".001" dedup suffix. Keyed by POSITION accessor so it attaches to the
    # right vertex set below (a file we emit gives one POSITION accessor per part).
    node_name_of_mesh: dict = {}
    node_extra_of_mesh: dict = {}
    for node in nodes:
        if "mesh" in node:
            node_name_of_mesh.setdefault(node["mesh"], node.get("name"))
            ex = node.get("extras") or {}
            if ex.get("ff9_mesh"):
                node_extra_of_mesh.setdefault(node["mesh"], ex["ff9_mesh"])
    name_of_pos: dict = {}
    for mesh_i, gm in enumerate(gltf.get("meshes", [])):
        part = node_extra_of_mesh.get(mesh_i) or node_name_of_mesh.get(mesh_i) or gm.get("name")
        part = re.sub(r"\.\d+$", "", str(part)) if part else None
        for prim in gm.get("primitives", []):
            name_of_pos.setdefault(prim["attributes"]["POSITION"], part)

    # group primitives by POSITION accessor -> one kit mesh per distinct vertex set
    meshes, materials = [], []
    by_pos: dict = {}
    for gm in gltf.get("meshes", []):
        for prim in gm.get("primitives", []):
            by_pos.setdefault(prim["attributes"]["POSITION"], []).append(prim)
    for pos_acc, prims in by_pos.items():
        p0 = prims[0]
        verts = [_icpos(v, s) for v in _gltf_io.decode_accessor(gltf, blob, pos_acc)]
        attrs = p0["attributes"]
        normals = [_icnrm(n) for n in _gltf_io.decode_accessor(gltf, blob, attrs["NORMAL"])] \
            if "NORMAL" in attrs else None
        uvs = [[u, 1.0 - v] for u, v in _gltf_io.decode_accessor(gltf, blob, attrs["TEXCOORD_0"])] \
            if "TEXCOORD_0" in attrs else [[0.0, 0.0]] * len(verts)
        root_num = extract._bone_num(root_bone) if root_bone else None
        if root_num is None:
            root_num = extract._bone_num(bones[0]["name"]) if bones else 0
        weights = [[(root_num, 1.0)]] * len(verts)           # unskinned mesh -> bind to root (never weightless)
        if "JOINTS_0" in attrs and "WEIGHTS_0" in attrs:
            J = _gltf_io.decode_accessor(gltf, blob, attrs["JOINTS_0"])
            W = _gltf_io.decode_accessor(gltf, blob, attrs["WEIGHTS_0"])
            weights = []
            for jv, wv in zip(J, W):
                infl = [(num_of_joint.get(int(j), 0), float(w)) for j, w in zip(jv, wv) if w > 0.0]
                if not infl:
                    infl = [(root_num, 1.0)]                 # Blender may zero a vertex's weights -> a weightless
                tot = sum(w for _, w in infl) or 1.0         # vertex collapses to the origin; bind it to the root
                weights.append([(bn, w / tot) for bn, w in infl])
        subs = []
        for prim in prims:
            base_mat = len(materials)
            idx = [int(x[0]) for x in _gltf_io.decode_accessor(gltf, blob, prim["indices"])]
            tris = [[idx[i], idx[i + 2], idx[i + 1]] for i in range(0, len(idx) - 2, 3)]   # un-reverse winding
            subs.append({"material_idx": base_mat, "tris": tris})
            materials.append({"name": f"mat{base_mat}", "texture": mat_stem(prim.get("material", -1))})
        # Real carried names (incl. FF9's common "mesh0"/"mesh1") match by name downstream; a genuinely
        # nameless part gets a SYNTHETIC placeholder that can't collide with a real part name, so the re-rig
        # routes it through the order-independent vertex-count fallback instead of a naive name-match.
        meshes.append({"name": name_of_pos.get(pos_acc) or f"__part{len(meshes)}", "verts": verts,
                       "normals": normals, "uvs": uvs, "submeshes": subs, "weights": weights})

    # embedded images -> PIL, keyed by the same stem the materials reference (self-consistent for re-emit)
    textures = {}
    for img in gltf.get("images", []) or []:
        stem = img.get("name")
        raw = None
        if "bufferView" in img:
            bv = gltf["bufferViews"][img["bufferView"]]
            o = bv.get("byteOffset", 0)
            raw = blob[o:o + bv["byteLength"]]
        elif str(img.get("uri", "")).startswith("data:"):
            import base64
            raw = base64.b64decode(img["uri"].split(",", 1)[1])
        if stem and raw:
            try:
                from PIL import Image
                import io
                textures[stem] = Image.open(io.BytesIO(raw))
            except Exception:
                pass

    return {"geo": None, "geo_id": None, "type_int": None, "root_bone": root_bone,
            "bones": bones, "meshes": meshes, "materials": materials, "textures": textures}


class TopologyMismatch(ValueError):
    """The edited glTF's vertex/mesh topology differs from the source (Blender commonly seam-splits verts on
    export) -- the v1 mesh-splice can't map onto the original weights; deploy_edit falls back to the re-rig."""


def apply_gltf_edit(source_token: str, path, *, scale: float = DEFAULT_SCALE, game=None) -> dict:
    """v1 (safest) return path: keep the ORIGINAL model's skeleton + per-vertex weights + textures, and splice
    in only the EDITED geometry (verts / normals / uvs) from the glTF. Guards that each mesh's vertex COUNT is
    unchanged (a retexture / reshape edit) -- adding/removing verts needs the full :func:`import_gltf` re-rig.
    Returns a Model struct ready for ``fbx_skin.emit_skinned_fbx``."""
    orig = extract.read_model(source_token, game=game)
    edited = import_gltf(path, scale=scale)
    if len(edited["meshes"]) != len(orig["meshes"]):
        raise TopologyMismatch(f"glTF has {len(edited['meshes'])} mesh(es) but {orig['geo']} has "
                               f"{len(orig['meshes'])} -- mesh split differs")
    for i, (om, em) in enumerate(zip(orig["meshes"], edited["meshes"])):
        if len(em["verts"]) != len(om["verts"]):
            raise TopologyMismatch(f"mesh #{i} ({om['name']}): glTF has {len(em['verts'])} verts, original has "
                                   f"{len(om['verts'])} (Blender seam-splits verts) -- vertex count changed")
        om["verts"] = em["verts"]                            # splice edited geometry onto the original rig
        if em["normals"]:
            om["normals"] = em["normals"]
        om["uvs"] = em["uvs"]
    return orig


def _emit_model_to(model: dict, dest_dir, geo_id: int) -> dict:
    """Emit a Model struct as the engine-facing skinned FBX-ASCII + its textures into ``dest_dir`` (the target
    ``Models/{type}/{id}/`` folder). ``fbx_skin.emit_skinned_fbx``'s euler self-check + validate gate applies."""
    # Fold any nested-child mesh into a same-texture sibling first -- the loose-FBX importer flattens the
    # hierarchy + drops such renderers (Garnet's rubber_band scrunchie); merging keeps them visible. No-op
    # unless a mesh carries `parent` (only real-model structs do), so foreign-glTF re-rigs pass through.
    merge_warnings: list = []
    extract.merge_nested_child_meshes(model, warn=merge_warnings.append)
    text, meta = fbx_skin.emit_skinned_fbx(model)
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    (dest / f"{geo_id}.fbx").write_text(text, encoding="ascii", newline="\n")
    saved = []
    for stem, img in (model.get("textures") or {}).items():
        img.save(str(dest / f"{stem}.png"))
        saved.append(f"{stem}.png")
    return {"fbx": str(dest / f"{geo_id}.fbx"), "textures": saved, "euler_max_err": meta["euler_max_err"],
            "merge_warnings": merge_warnings}


def source_from_gltf(path) -> tuple:
    """Detect the source model + export scale of a glTF WE produced -> (geo_name, scale|None), so
    ``model-import`` needs no --like. Robust to a Blender round-trip by checking, in order: ``asset.extras``
    (a raw un-edited file), any NODE's ``extras`` (Blender keeps node extras as object custom properties),
    then any mesh/node NAME that matches a real GEO name (Blender keeps names; a ``.001`` suffix is stripped).
    (None, None) for a foreign glTF with none of these."""
    try:
        gltf, _ = _gltf_io.read_glb(path)
    except Exception:
        return None, None
    ex = (gltf.get("asset") or {}).get("extras") or {}
    if ex.get("ff9_geo"):
        return ex["ff9_geo"], ex.get("ff9_scale")
    for node in gltf.get("nodes", []) or []:
        nex = node.get("extras") or {}
        if nex.get("ff9_geo"):
            return nex["ff9_geo"], nex.get("ff9_scale")
    for nm in ([m.get("name") for m in gltf.get("meshes", []) or []]
               + [n.get("name") for n in gltf.get("nodes", []) or []]):
        base = re.sub(r"\.\d+$", "", str(nm or ""))          # strip Blender's ".001" dedup suffix
        if base in extract._NAME_TO_ID:
            return base, None                                # name match -> scale unknown, falls back to 0.01
    return None, None


def _restore_mesh_names(edited_meshes: list, orig_meshes: list) -> None:
    """Rename each edited mesh to its matching ORIGINAL part name (and carry its ``parent`` merge-hint), in
    place. Name-match first (the robust path -- ``import_gltf`` carries part names), then a closest-vertex-
    count fallback for any part that arrived unnamed / unrecognized (old fused-mesh exports, heavy Blender
    renames). See the caller for WHY part names are load-bearing (engine NAME-keyed branches like Garnet's
    hair swap); ``parent`` lets the emitter re-merge a nested-child mesh the importer would drop."""
    by_name = {m["name"]: m for m in orig_meshes}
    used: set = set()
    unmatched: list = []
    for em in edited_meshes:
        nm = re.sub(r"\.\d+$", "", str(em.get("name") or ""))
        if nm in by_name and nm not in used:
            em["name"] = nm
            em["parent"] = by_name[nm].get("parent")
            used.add(nm)
        else:
            unmatched.append(em)
    avail = [i for i, m in enumerate(orig_meshes) if m["name"] not in used]
    for em in unmatched:
        if not avail:
            break
        j = min(avail, key=lambda k: abs(len(orig_meshes[k]["verts"]) - len(em["verts"])))
        em["name"] = orig_meshes[j]["name"]
        em["parent"] = orig_meshes[j].get("parent")
        avail.remove(j)


TWO_SIDED_TOL = 0.05          # model units: a Blender round trip moves an untouched vertex by ~1e-4 of one


def _cyclic(t) -> tuple:
    """A triangle's corners rotated to start at the least: the same face, however it is listed, one key per winding."""
    i = t.index(min(t))
    return tuple(t[i:]) + tuple(t[:i])


def _two_sided_pairs(mesh) -> list:
    """``[((tri, submesh), (tri, submesh))]``: the part's faces drawn on both sides -- two triangles on the same three
    vertices, wound opposite ways (FF9 draws a thin part's back that way; the engine culls back faces)."""
    seen, pairs = {}, []
    for si, sm in enumerate(mesh.get("submeshes") or []):
        for t in sm["tris"]:
            t = tuple(int(i) for i in t)
            if len(set(t)) != 3:
                continue
            k = frozenset(t)
            if k in seen and _cyclic(seen[k][0]) == _cyclic(t[::-1]):
                pairs.append((seen.pop(k), (t, si)))
            else:
                seen.setdefault(k, (t, si))
    return pairs


def _near(grid, verts, v, tol):
    """The first of ``verts`` within ``tol`` of ``v`` on every axis (``grid``: cell -> indices), or None."""
    import itertools
    k = tuple(int(c // tol) for c in v)
    for d in itertools.product((-1, 0, 1), repeat=3):
        for j in grid.get((k[0] + d[0], k[1] + d[1], k[2] + d[2]), ()):
            if all(abs(a - b) <= tol for a, b in zip(verts[j], v)):
                return j
    return None


def _restore_two_sided(edited_meshes: list, orig_meshes: list, *, tol: float = TWO_SIDED_TOL) -> dict:
    """Put back the faces a Blender round trip drops. Blender cannot hold two faces on the same three vertices, so its
    import keeps ONE face of each two-sided pair (:func:`_two_sided_pairs`) and the part shows from one side only
    (the Narciss lost a fin in game this way, rung C45). In each edited part matched by name, every pair whose
    corners the edit left in place (matched by POSITION: Blender renumbers and seam-splits vertices) gets its missing
    face back, appended on the same edited vertices as its partner, reversed. ``{part: (restored, lost)}`` for the
    parts that had pairs; ``lost`` counts the pairs the edit moved or deleted (left as the edit has them)."""
    by_name = {m["name"]: m for m in orig_meshes}
    out = {}
    for em in edited_meshes:
        om = by_name.get(em.get("name"))
        pairs = _two_sided_pairs(om) if om else []
        if not pairs:
            continue
        ev = [tuple(float(c) for c in v) for v in em["verts"]]
        grid, cls = {}, []                               # one class per position: seam-split copies share it
        for i, v in enumerate(ev):
            j = _near(grid, ev, v, tol)
            cls.append(i if j is None else cls[j])
            grid.setdefault(tuple(int(c // tol) for c in v), []).append(i)
        faces = {}
        for si, sm in enumerate(em.get("submeshes") or []):
            for t in sm["tris"]:
                key = tuple(cls[int(i)] for i in t)
                if len(set(key)) == 3:
                    faces.setdefault(_cyclic(key), (tuple(int(i) for i in t), si))
        ov = [tuple(float(c) for c in v) for v in om["verts"]]
        restored = lost = 0
        for (t1, _s1), (t2, _s2) in pairs:
            js = [_near(grid, ev, ov[i], tol) for i in t1]
            if None in js:
                lost += 1
                continue
            k1 = _cyclic(tuple(cls[j] for j in js))
            k2 = _cyclic(tuple(cls[j] for j in js)[::-1])
            have = [k for k in (k1, k2) if k in faces]
            if len(have) == 2:
                continue
            if not have:
                lost += 1
                continue
            tri, si = faces[have[0]]
            back = [tri[2], tri[1], tri[0]]
            em["submeshes"][si]["tris"].append(back)
            faces[k2 if have[0] == k1 else k1] = (tuple(back), si)
            restored += 1
        out[em["name"]] = (restored, lost)
    return out


def deploy_edit(gltf_path, mod_folder, *, like=None, geo_id=None, scale=None, game=None,
                write_anims=True) -> dict:
    """Bring a (Blender-edited) glTF back into the game: import it, emit the FBX + textures into ``mod_folder``
    at ``Models/{type}/{id}/`` (an override -- deletes to revert), AND (``write_anims``) write back any clip
    whose curves changed as a loose ``.anim`` override -- so ONE edited glTF round-trips mesh AND animation.

    If ``like`` is not given, the source model is AUTO-DETECTED from the glTF's ``asset.extras`` stamp (any
    file exported by ``model-gltf``), so a round-tripped edit needs no --like. ``like="<GEO>"`` uses the v1
    mesh-splice (keep the source's rig + textures, take only edited geometry -- vertex count must match); a
    glTF with no stamp AND no ``like`` falls back to a full re-rig (needs ``geo_id`` for the target id/type).
    ``geo_id`` overrides the target id LITERALLY (a mint id >=6000, or an explicit folder pick); the default
    straight-override target is the source's PREFAB identity -- the folder ``SearchAssetOnDisc`` probes
    post-alias, so an aliased battle form (GEO_MAIN_B0_000 -> 98) lands where the engine actually looks,
    with the per-mode overlay meshes stripped (see extract.strip_overlay_meshes).

    When ``geo_id`` puts the edit on ANOTHER model than its source (a mint), changed clips are NOT written: both
    models play the source's clips, so writing them would change the original too. ``anims["left_out"]`` lists the
    keys and ``anims["note"]`` says it in words."""
    stamp_geo, stamp_scale = source_from_gltf(gltf_path)
    if like is None and stamp_geo is not None:
        # auto: a glTF we exported knows its own source -- with --id too (an edit onto a MINTED id keeps the
        # source's rig + type; without the stamp, a mint id is unknown to the GEO table and had no type at all)
        like = stamp_geo
    if scale is None:
        scale = float(stamp_scale) if stamp_scale is not None else DEFAULT_SCALE

    pre_warnings: list = []
    two_sided: dict = {}
    if like:
        _geo, src_id, type_int = extract.resolve_geo(like)
        if geo_id is not None:
            tid = int(geo_id)
        else:
            _pgeo, tid, type_int = extract.resolve_prefab(like)   # the folder the engine probes post-alias
        try:
            model = apply_gltf_edit(like, gltf_path, scale=scale, game=game)     # v1: pristine rig, splice geometry
            mode = "mesh-splice"
        except TopologyMismatch:
            # Blender changed the topology (seam-split verts) -> HYBRID re-rig: keep the pristine SKELETON +
            # id/type/textures, take the edited geometry + weights (keyed by FF9 bone number) from the glTF.
            edited = import_gltf(gltf_path, scale=scale)
            orig = extract.read_model(like, game=game)
            # Restore the ORIGINAL mesh GameObject names. The engine has NAME-keyed per-model branches -- e.g.
            # Garnet's `garnetShortHairTable` in ModelFactory.CreateModel does GetChildByName("long_hair"/
            # "short_hair") to hide a hair mesh by scenario; a re-rig whose parts lost their names NREs there
            # and mis-renders her hair as flailing spikes. Names are cosmetic to skinning but load-bearing
            # here. Match BY NAME first (import_gltf now carries each part's name faithfully); only fall back
            # to a closest-vertex-count guess for parts that arrive unnamed (an old fused-mesh export, or a
            # part Blender renamed past recognition).
            _restore_mesh_names(edited["meshes"], orig["meshes"])
            two_sided = _restore_two_sided(edited["meshes"], orig["meshes"])   # the back faces Blender dropped
            model = {"geo": orig["geo"], "geo_id": orig["geo_id"], "type_int": orig["type_int"],
                     "prefab_geo": orig.get("prefab_geo"), "prefab_id": orig.get("prefab_id"),
                     "prefab_tint": orig.get("prefab_tint"),
                     "root_bone": orig["root_bone"], "bones": orig["bones"],
                     "meshes": edited["meshes"], "materials": edited["materials"],
                     "textures": edited["textures"] or orig["textures"]}
            mode = "re-rig (topology changed)"
    else:
        model = import_gltf(gltf_path, scale=scale)
        if geo_id is None:
            raise ValueError("a full re-rig import needs --id (the target model id + its type); pass --like <GEO> "
                             "or a glTF we exported (auto-detected) to keep an existing model's rig + type")
        nm = extract.MODELS.get(int(geo_id))
        type_int = extract._TYPE_INT.get(nm.split("_")[1].lower()) if nm else None
        if type_int is None:
            raise ValueError(f"can't derive the model type for id {geo_id} (not a known GEO id) -- use --like <GEO>")
        tid = int(geo_id)
        mode = "re-rig"

    if like and geo_id is None:
        # straight override of a real id: strip the overlay subtree the ENGINE would hide for the
        # requested form (battle_model* for a field form, field_model* for a battle form -- a
        # loose-FBX override can't be mode-hidden by name, so shipping the wrong-mode overlay would
        # render in BOTH; the form's OWN overlay is real always-visible geometry, not a hidden one).
        # Mints (--id) keep everything.
        extract.strip_overlay_meshes(model, warn=pre_warnings.append,
                                     prefixes=extract.overlay_hide_prefixes(like))
        pre_warnings.extend(export._shared_prefab_warnings(model))

    dest = Path(mod_folder).joinpath(*export._RES, *export.model_dir_parts(type_int, tid))
    info = _emit_model_to(model, dest, tid)
    # Round-trip the animations too: write back only clips whose curves changed (spliced onto the pristine
    # source), so an edit to the mesh alone leaves every clip on its byte-faithful bundled version.
    anims = {"written": [], "skipped": []}
    own_ids = {src_id, extract.resolve_prefab(like)[1]} if like else {tid}
    if write_anims:
        try:
            from . import anim as _anim
            anims = _anim.deploy_gltf_anim_edits(gltf_path, mod_folder, geo=like, scale=scale, game=game,
                                                 write=tid in own_ids)
            if anims.get("left_out"):
                n = len(anims["left_out"])
                anims["note"] = (f"{n} changed clip(s) not written: they belong to {_geo}, and writing them would "
                                 f"change it too. To change {_geo}'s animations, import without --id.")
        except (RuntimeError, FileNotFoundError, ValueError, KeyError) as e:
            anims = {"written": [], "skipped": [], "error": str(e)}
    return {"id": tid, "type_int": type_int, "mode": mode, "source": like, "path": info["fbx"],
            "textures": info["textures"], "two_sided": two_sided,
            "merge_warnings": pre_warnings + info.get("merge_warnings", []), "anims": anims}

r"""R5c S6 -- BLENDER-P's LOOK parts: the written cast's prop LOOK as Import Cast 0.9.36 makes it in Blender 5.1.

bpy-free (numpy + stdlib: Blender bundles numpy). ``blender_cast_check.py`` -- run INSIDE Blender by ``view_gates.py
g5`` -- reads what Blender made into plain arrays and node-graph descriptions and tallies them here; :func:`payload`
(gate side, outside Blender) says what the WRITTEN file holds, read by the gate's own glTF reader -- never the add-on's
``castplan``; :func:`verdict` judges. The parts (DESIGN R5c, "The Blender side"):

* images  -- per textured prop material: ONE Image Texture node (the importer's), its image the written page, its
  pixels (bottom-up rows, x 255 rounded) equal to the written PNG's RGBA, interpolation Linear, extension EXTEND
  (THE PAGE IMAGE's LINEAR / CLAMP_TO_EDGE sampler, measured at S6 to import so), colour space Non-Color on a gamma
  cast (THE GAMMA CAST).
* uv      -- every prop loop's UV equals the written TEXCOORD_0 of its vertex with v -> 1 - v, within 1e-6.
* colour  -- every prop loop's ``Color`` (CORNER) equals Q(written COLOR_0), within 1e-6: Q is Blender's own
  BYTE_COLOR storage of b / 255, tabulated in the same session ([J]'s bytecolor_quant: 33 of 256 bytes move more
  than 0.0029, the worst 0.0041 at 217 -- so the bar is Blender's storage, not the written float).
* cull    -- every prop polygon wears its written triangle's material, and that material's ``use_backface_culling``
  is ``not doubleSided``.
* graph   -- each look material's node graph is THE GATE'S OWN TABLE's kind for its WRITTEN extras (:func:`expect`):
  ``opa`` (textured: Mix Shader of Transparent and Emission by texel alpha x (alpha >= ff9_alpha_cut); untextured:
  Emission), ``add`` (Add Shader of white Transparent and Emission x texel alpha), ``sub_hidden`` (white
  Transparent), ``sub_standin`` (Transparent of 1 - F), ``keep`` (the importer's Principled BSDF); the vertex factor
  a clamped MULTIPLY of the Color Attribute by ``ff9_vscale``; the surface method (:data:`METHOD`: DITHERED for an
  opa, textured or not -- THE DEPTH LAW -- BLENDED for add and sub_standin; a kept material the importer's own); the
  importer's Principled BSDF, Color Attribute and (textured)
  Image Texture still in the tree. Read structurally from the Material Output back (:func:`graph_kind`), never by the
  add-on's node names.
* view    -- a gamma cast (the sidecar's look writes a look material: ``faces.vram + faces.none > 0``) is Raw with
  every image Non-Color; every other cast Standard with every image the importer's own colour space (sRGB).

THE v1 CHECK (:func:`v1_verdict`) and BLENDER-R are judged elsewhere (``view_gates``, ``blender_render``).
"""
from __future__ import annotations

import numpy as np

#: uv and colour bars (the design's)
UV_TOL, COLOUR_TOL = 1e-6, 1e-6
#: a scale / cutout written in a node's float socket reads its extra within this (float32 storage)
VALUE_TOL = 1e-6
#: the look's parts
PARTS = ("images", "uv", "colour", "cull", "graph", "view")
#: the surface method each (kind, textured) must have -- THE DEPTH LAW: an opa DITHERED, textured or not (Memoria's
#: opaque pass writes depth; only EEVEE's DITHERED keeps a depth buffer -- a BLENDED textured OPA, sorted per object,
#: hid props behind an opaque backdrop on the real casts, the S6 review: Ark f1164 60% of pixels, ef251 f99 10%; its
#: price, THE DITHER, is BLENDER-R's); add and sub_standin BLENDED; a kept material the importer's, by its alphaMode
METHOD = {("opa", True): "DITHERED", ("opa", False): "DITHERED", ("add", True): "BLENDED", ("add", False): "BLENDED",
          ("sub_standin", True): "BLENDED", ("sub_standin", False): "BLENDED"}
IMPORTER_METHOD = {"OPAQUE": "DITHERED", "MASK": "DITHERED", "BLEND": "BLENDED"}


# ================================================================ THE GATE'S OWN TABLE
def expect(extras: dict | None) -> dict | None:
    """A WRITTEN prop material's extras -> what Import Cast must build on it: ``kind``, ``textured``, ``vscale``,
    ``alpha_cut``; None for a material that is no look material (R5b's grey placeholder, the creature's). The gate's
    own reading of the kit's extras (``look.PropLook.material``), written apart from the add-on's ``castplan``."""
    ex = extras or {}
    if ex.get("ff9_look") != 1:
        return None
    tex = ex.get("ff9_texture")
    if tex not in ("vram", "none"):
        return {"kind": "keep", "textured": None, "vscale": None, "alpha_cut": None}
    blend = ex.get("ff9_blend")
    textured = tex == "vram"
    if blend == "OPA":
        kind = "opa"
    elif blend == "ADD":
        kind = "add"
    elif blend == "SUB" and ex.get("ff9_sub") in ("first", "after"):
        kind = "sub_hidden" if ex["ff9_sub"] == "first" else "sub_standin"
    else:
        return {"kind": "keep", "textured": None, "vscale": None, "alpha_cut": None}
    return {"kind": kind, "textured": textured if kind != "sub_hidden" else None,
            "vscale": float(ex["ff9_vscale"]) if kind != "sub_hidden" else None,
            "alpha_cut": float(ex["ff9_alpha_cut"]) if kind == "opa" and textured else None}


class _G:
    """A node graph description (``blender_cast_check.graph_desc``): ``nodes`` name -> {type, props, in}; ``links``
    [from node, from socket, to node, to socket] (socket identifiers); ``output`` the active Material Output."""

    def __init__(self, desc: dict):
        self.nodes = desc.get("nodes") or {}
        self.into = {(tn, ts): (fn, fs) for fn, fs, tn, ts in desc.get("links") or ()}
        self.output = desc.get("output")

    def src(self, node: str, sock: str):
        return self.into.get((node, sock))

    def type(self, name):
        return (self.nodes.get(name) or {}).get("type")

    def prop(self, name, key):
        return ((self.nodes.get(name) or {}).get("props") or {}).get(key)

    def default(self, name, sock):
        return ((self.nodes.get(name) or {}).get("in") or {}).get(sock)


def _is(g: _G, s, typ: str, out: str | None = None) -> bool:
    return s is not None and g.type(s[0]) == typ and (out is None or s[1] == out)


def _close(a, b) -> bool:
    return a is not None and b is not None and abs(float(a) - float(b)) <= VALUE_TOL


def _white(v) -> bool:
    return isinstance(v, (list, tuple)) and len(v) >= 3 and all(abs(float(x) - 1.0) <= VALUE_TOL for x in v[:3])


def _mix_mul(g: _G, s, clamp: bool) -> bool:
    n = s[0] if s else None
    return (_is(g, s, "ShaderNodeMix", "Result_Color") and g.prop(n, "data_type") == "RGBA"
            and g.prop(n, "blend_type") == "MULTIPLY" and bool(g.prop(n, "clamp_result")) is clamp
            and g.src(n, "Factor_Float") is None and _close(g.default(n, "Factor_Float"), 1.0))


def _vfac(g: _G, s) -> tuple | None:
    """``s`` <- the vertex factor clamp(Color Attribute x vscale [x the object's fade]) -> (vscale, fade) or None."""
    if not _mix_mul(g, s, clamp=True):
        return None
    n = s[0]
    if not _is(g, g.src(n, "A_Color"), "ShaderNodeVertexColor", "Color"):
        return None
    b = g.src(n, "B_Color")
    if b is None:                                          # a constant scale in the socket
        v = g.default(n, "B_Color")
        ok = isinstance(v, (list, tuple)) and len(v) >= 3 and max(v[:3]) - min(v[:3]) <= VALUE_TOL
        return (float(v[0]), False) if ok else None
    if not (_is(g, b, "ShaderNodeMath", "Value") and g.prop(b[0], "operation") == "MULTIPLY"):
        return None
    m = b[0]
    ins = [("Value", "Value_001"), ("Value_001", "Value")]
    for k, other in ins:
        if g.src(m, k) is None and g.default(m, k) is not None:
            o = g.src(m, other)
            if o is None:
                if _close(g.default(m, other), 1.0):
                    return float(g.default(m, k)), False
            elif (_is(g, o, "ShaderNodeAttribute", "Fac") and g.prop(o[0], "attribute_type") == "OBJECT"
                  and g.prop(o[0], "attribute_name") == "ff9_fade"):
                return float(g.default(m, k)), True
    return None


def _colour(g: _G, s, textured: bool) -> tuple | None:
    """``s`` <- F: textured, texel x vfac (a plain MULTIPLY mix of the Image Texture's Color and the vertex factor);
    untextured, the vertex factor -> (vscale, fade) or None."""
    if not textured:
        return _vfac(g, s)
    if not _mix_mul(g, s, clamp=False):
        return None
    n = s[0]
    if not _is(g, g.src(n, "A_Color"), "ShaderNodeTexImage", "Color"):
        return None
    return _vfac(g, g.src(n, "B_Color"))


def _alpha(g: _G, s) -> bool:
    return _is(g, s, "ShaderNodeTexImage", "Alpha")


def _coverage(g: _G, s) -> float | None:
    """``s`` <- texel alpha x (1 - (texel alpha < cut)) -> the cut, or None."""
    if not (_is(g, s, "ShaderNodeMath", "Value") and g.prop(s[0], "operation") == "MULTIPLY"):
        return None
    m = s[0]
    for a, k in (("Value", "Value_001"), ("Value_001", "Value")):
        if not _alpha(g, g.src(m, a)):
            continue
        sub = g.src(m, k)
        if not (_is(g, sub, "ShaderNodeMath", "Value") and g.prop(sub[0], "operation") == "SUBTRACT"
                and g.src(sub[0], "Value") is None and _close(g.default(sub[0], "Value"), 1.0)):
            continue
        lt = g.src(sub[0], "Value_001")
        if not (_is(g, lt, "ShaderNodeMath", "Value") and g.prop(lt[0], "operation") == "LESS_THAN"
                and _alpha(g, g.src(lt[0], "Value")) and g.src(lt[0], "Value_001") is None):
            continue
        return float(g.default(lt[0], "Value_001"))
    return None


def _emission(g: _G, s) -> str | None:
    if _is(g, s, "ShaderNodeEmission", "Emission") and g.src(s[0], "Strength") is None \
            and _close(g.default(s[0], "Strength"), 1.0):
        return s[0]
    return None


def _clear(g: _G, s) -> bool:
    return (_is(g, s, "ShaderNodeBsdfTransparent", "BSDF") and g.src(s[0], "Color") is None
            and _white(g.default(s[0], "Color")))


def graph_kind(desc: dict) -> dict:
    """A material's node graph -> what it renders: ``kind`` (opa / add / sub_hidden / sub_standin / keep, or
    ``unknown``), ``textured``, ``vscale``, ``fade``, ``alpha_cut``, ``method``, and the importer's nodes still in the
    tree. Read structurally from the active Material Output's Surface back."""
    g = _G(desc)
    out = {"kind": "unknown", "textured": None, "vscale": None, "fade": None, "alpha_cut": None,
           "method": desc.get("method"),
           "importer": {"principled": any(n["type"] == "ShaderNodeBsdfPrincipled" for n in g.nodes.values()),
                        "color_attribute": any(n["type"] == "ShaderNodeVertexColor" for n in g.nodes.values()),
                        "image_texture": any(n["type"] == "ShaderNodeTexImage" for n in g.nodes.values())}}
    s = g.src(g.output, "Surface") if g.output else None
    if s is None:
        return out
    t = g.type(s[0])
    found = None
    if t == "ShaderNodeBsdfPrincipled":
        out["kind"] = "keep"
        return out
    if t == "ShaderNodeEmission":
        e = _emission(g, s)
        c = _colour(g, g.src(e, "Color"), False) if e else None
        if c:
            found = ("opa", False, c, None)
    elif t == "ShaderNodeMixShader" and s[1] == "Shader":
        m = s[0]
        e = _emission(g, g.src(m, "Shader_001"))
        c = _colour(g, g.src(e, "Color"), True) if e else None
        cut = _coverage(g, g.src(m, "Fac"))
        if c and cut is not None and _clear(g, g.src(m, "Shader")):
            found = ("opa", True, c, cut)
    elif t == "ShaderNodeAddShader" and s[1] == "Shader":
        a = s[0]
        for clear_in, em_in in (("Shader", "Shader_001"), ("Shader_001", "Shader")):
            e = _emission(g, g.src(a, em_in))
            if not (e and _clear(g, g.src(a, clear_in))):
                continue
            col = g.src(e, "Color")
            if _mix_mul(g, col, clamp=False) and _alpha(g, g.src(col[0], "B_Color")):
                c = _colour(g, g.src(col[0], "A_Color"), True)
                if c:
                    found = ("add", True, c, None)
            else:
                c = _colour(g, col, False)
                if c:
                    found = ("add", False, c, None)
            if found:
                break
    elif t == "ShaderNodeBsdfTransparent":
        if _clear(g, s):
            out["kind"] = "sub_hidden"
            return out
        inv = g.src(s[0], "Color")
        if _is(g, inv, "ShaderNodeInvert", "Color") and g.src(inv[0], "Fac") is None \
                and _close(g.default(inv[0], "Fac"), 1.0):
            for tex in (True, False):
                c = _colour(g, g.src(inv[0], "Color"), tex)
                if c:
                    found = ("sub_standin", tex, c, None)
                    break
    if found:
        kind, tex, (vs, fade), cut = found
        out.update(kind=kind, textured=tex, vscale=vs, fade=fade, alpha_cut=cut)
    return out


def graph_ok(got: dict, want: dict, alpha_mode: str | None, fade: bool = False) -> list:
    """One look material's graph (:func:`graph_kind`) against the gate's table (:func:`expect`) -> what differs."""
    bad = []
    if got["kind"] != want["kind"]:
        return ["kind %s, want %s" % (got["kind"], want["kind"])]
    imp = got["importer"]
    if not imp["principled"] or not imp["color_attribute"] or (want["textured"] and not imp["image_texture"]):
        bad.append("the importer's nodes are gone: %s" % imp)
    if want["kind"] == "keep":
        if got["method"] != IMPORTER_METHOD.get(alpha_mode or "OPAQUE"):
            bad.append("method %s on a kept %s material" % (got["method"], alpha_mode))
        return bad
    if want["kind"] == "sub_hidden":
        return bad
    m = METHOD[(want["kind"], bool(want["textured"]))]
    if got["method"] != m:
        bad.append("method %s, want %s" % (got["method"], m))
    if got["textured"] != want["textured"]:
        bad.append("textured %s, want %s" % (got["textured"], want["textured"]))
    if not _close(got["vscale"], want["vscale"]):
        bad.append("vscale %s, want %s" % (got["vscale"], want["vscale"]))
    if bool(got["fade"]) != bool(fade):
        bad.append("fade %s, want %s" % (got["fade"], fade))
    if want["alpha_cut"] is not None and not _close(got["alpha_cut"], want["alpha_cut"]):
        bad.append("alpha_cut %s, want %s" % (got["alpha_cut"], want["alpha_cut"]))
    return bad


# ================================================================ the tallies (Blender's arrays)
def q_of(values: np.ndarray, q: np.ndarray) -> tuple[np.ndarray, int]:
    """Q of written colour floats (each b / 255) -> (Blender's storage of them, how many are no b / 255)."""
    v = np.asarray(values, float)
    b = np.rint(v * 255.0)
    off = int((np.abs(v * 255.0 - b) > 1e-3).sum() + ((b < 0) | (b > 255)).sum())
    return np.asarray(q, float)[np.clip(b, 0, 255).astype(np.int64)], off


def uv_errors(loop_vi: np.ndarray, loop_uv: np.ndarray, want: np.ndarray) -> tuple[int, float]:
    """Per loop, Blender's UV against the written TEXCOORD_0 of its vertex with v -> 1 - v -> (loops off by more than
    UV_TOL, the worst)."""
    w = np.asarray(want, float)[np.asarray(loop_vi, np.int64)]
    w = np.stack([w[:, 0], 1.0 - w[:, 1]], 1)
    err = np.abs(np.asarray(loop_uv, float).reshape(-1, 2) - w).max(1) if len(w) else np.zeros(0)
    return int((err > UV_TOL).sum()), float(err.max()) if len(err) else 0.0


def colour_errors(loop_vi, loop_col, want, q) -> tuple[int, float, int]:
    """Per loop, Blender's CORNER colour against Q(the written COLOR_0 of its vertex) -> (loops off by more than
    COLOUR_TOL, the worst, written values that are no b / 255)."""
    w, off = q_of(np.asarray(want, float)[np.asarray(loop_vi, np.int64)], q)
    err = np.abs(np.asarray(loop_col, float).reshape(-1, 4) - w.reshape(-1, 4)).max(1) if len(w) else np.zeros(0)
    return int((err > COLOUR_TOL).sum()), float(err.max()) if len(err) else 0.0, off


def image_differs(pixels: np.ndarray, size, want: np.ndarray) -> int:
    """Blender's image pixels (floats, rows bottom-up) x 255 rounded against the written PNG's RGBA (rows top-down)
    -> the texels that differ (all of them when the size differs)."""
    w, h = int(size[0]), int(size[1])
    want = np.asarray(want, np.uint8)
    if (h, w, 4) != want.shape:
        return int(want.shape[0] * want.shape[1])
    got = np.rint(np.asarray(pixels, float).reshape(h, w, 4)[::-1] * 255.0).clip(0, 255).astype(np.uint8)
    return int((got != want).any(2).sum())


def base_name(name: str) -> str:
    """A Blender name without its ``.001`` dedup suffix."""
    head, dot, tail = name.rpartition(".")
    return head if dot and tail.isdigit() and len(tail) == 3 else name


# ================================================================ the verdict
def verdict(rep: dict, pl: dict) -> dict:
    """The look parts of one Blender run (``blender_cast_check``'s ``look_check``) against the payload -> {part: True
    / False / None}: None is n/a (no population on this cast: never a pass)."""
    if rep is None or "error" in rep:
        return {p: False for p in PARTS}
    im, uv, col, cull, gr, view = (rep[k] for k in PARTS)
    out = {}
    out["images"] = None if not im["materials"] else (
        im["ok"] == im["materials"] and im["images_found"] == im["images_written"] and not im["bad"])
    out["uv"] = None if not uv["loops"] else (uv["off"] == 0 and uv["meshes_missing"] == 0)
    out["colour"] = None if not col["loops"] and not col["meshes_missing"] else (
        col["off"] == 0 and col["meshes_missing"] == 0 and col["not_byte"] == 0 and col["q_built"] == 256)
    out["cull"] = None if not cull["polygons"] else (cull["off"] == 0 and cull["unmatched"] == 0)
    out["graph"] = None if not gr["materials"] else (gr["ok"] == gr["materials"] and gr["missing"] == 0)
    out["view"] = bool(view["ok"])
    return out


# ================================================================ THE v1 CHECK
def v1_verdict(new: dict, old: dict) -> tuple[bool, list]:
    """THE v1 CHECK: a ``--no-look`` cast imported by 0.9.36 (``new``) against the same file imported by 0.9.35's code
    path (``old``), each ``blender_import_report.py``'s report -> (it holds, what differs): Standard, every image's colour
    space and pixels 0.9.35's, no material rebuilt (no Material Output fed by anything but the importer's BSDF)."""
    why = []
    if new.get("view_transform") != "Standard":
        why.append("view transform %s" % new.get("view_transform"))
    if old.get("view_transform") != new.get("view_transform"):
        why.append("0.9.35 left %s" % old.get("view_transform"))
    a, b = new.get("images") or {}, old.get("images") or {}
    if set(a) != set(b):
        why.append("images %s against 0.9.35's %s" % (sorted(a), sorted(b)))
    for k in sorted(set(a) & set(b)):
        if a[k] != b[k]:
            why.append("image %s: %s against 0.9.35's %s" % (k, a[k], b[k]))
    if not a:
        why.append("no image to compare (the creature's): the check needs a cast with one")
    rebuilt = [m for m, v in (new.get("materials") or {}).items() if v.get("surface") != "ShaderNodeBsdfPrincipled"]
    if rebuilt:
        why.append("%d material(s) not fed by the importer's BSDF: %s" % (len(rebuilt), rebuilt[:4]))
    return not why, why


# ================================================================ the payload (gate side: outside Blender)
def look_expected(sidecar: dict) -> dict:
    """THE GAMMA CAST as the gate reads the sidecar: a look cast with a look material (``faces.vram + faces.none >
    0``) must import Raw with Non-Color images; every other cast Standard."""
    p = sidecar.get("props") if isinstance(sidecar, dict) else None
    lk = p.get("look") if isinstance(p, dict) and p.get("version", 1) >= 2 else None
    f = (lk or {}).get("faces") or {}
    gamma = bool(lk) and (f.get("vram", 0) + f.get("none", 0)) > 0
    return {"look": lk is not None, "gamma": gamma, "view_transform": "Raw" if gamma else "Standard",
            "fade": bool((lk or {}).get("fade"))}


def payload(glb_path, sidecar_path, work) -> dict:
    """What the WRITTEN cast's props look like (the gate's own glTF read: ``gate_props``' reader and THE IMPORTER'S
    ORDER) -> the look payload: per prop mesh its written TEXCOORD_0 / COLOR_0 per Blender vertex, its triangles and
    each one's material; per prop material its extras, alphaMode, doubleSided and image; per prop image its RGBA
    (decoded from the PNG by Pillow, saved as ``.npy`` under ``work``)."""
    import io
    import json
    from pathlib import Path

    import gate_props as GP
    from PIL import Image
    work = Path(work)
    pw = GP.PropsWritten(glb_path)
    g, blob = pw.g, pw.blob
    side = json.loads(Path(sidecar_path).read_text(encoding="utf-8"))
    mats, used = {}, set()
    meshes = {}
    for mi in pw.meshes:
        order, tris = GP.importer_order(g, blob, mi)
        prims = [p for p in g["meshes"][mi]["primitives"] if "POSITION" in p["attributes"]]
        tri_mat = []
        for p in prims:
            n = len(GP.accessor(g, blob, p["indices"]).ravel()) // 3 if "indices" in p else \
                g["accessors"][p["attributes"]["POSITION"]]["count"] // 3
            name = g["materials"][p["material"]].get("name") if "material" in p else None
            tri_mat += [name] * n
            if "material" in p:
                used.add(p["material"])
        ent = {"name": g["meshes"][mi].get("name"), "tris": tris.tolist(), "tri_mat": tri_mat}
        for attr, key in (("TEXCOORD_0", "uv"), ("COLOR_0", "col")):
            accs = {p["attributes"].get(attr) for p in prims}
            if accs == {None} or None in accs:
                ent[key] = None
                continue
            if len(accs) != 1:
                raise ValueError(f"mesh {mi}: its primitives hold {attr} in {len(accs)} accessors (one vertex buffer)")
            ent[key] = GP.accessor(g, blob, accs.pop())[order].tolist()
        meshes[str(mi)] = ent
    images = {}
    (work / "look_images").mkdir(parents=True, exist_ok=True)
    for i in sorted(used):
        m = g["materials"][i]
        pbr = m.get("pbrMetallicRoughness") or {}
        img = None
        if "baseColorTexture" in pbr:
            src = g["textures"][pbr["baseColorTexture"]["index"]]["source"]
            im = g["images"][src]
            img = im.get("name")
            if img not in images:
                bv = g["bufferViews"][im["bufferView"]]
                data = bytes(blob[bv.get("byteOffset", 0):bv.get("byteOffset", 0) + bv["byteLength"]])
                rgba = np.asarray(Image.open(io.BytesIO(data)).convert("RGBA"), np.uint8)
                path = work / "look_images" / f"{len(images):03d}.npy"
                np.save(path, rgba)
                images[img] = {"npy": str(path), "size": [int(rgba.shape[1]), int(rgba.shape[0])]}
        mats[m.get("name")] = {"extras": m.get("extras") or {}, "alphaMode": m.get("alphaMode", "OPAQUE"),
                               "doubleSided": bool(m.get("doubleSided", False)), "image": img,
                               "expect": expect(m.get("extras"))}
    want = look_expected(side)
    nodes = {str(g["nodes"][n.index].get("name")): str(n.mesh) for n in pw.nodes}
    return {"version": 1, "meshes": meshes, "nodes": nodes, "materials": mats, "images": images, "expect": want,
            "look_materials": sum(1 for v in mats.values() if v["expect"] is not None)}


# ================================================================ the per-run CONTROL's mutations (gate side)
#: BLENDER-P look's per-run CONTROL: one mutated cast each, imported beside the FAITHFUL sidecar and judged against
#: the faithful payload -> the part it must fail
LOOK_CONTROLS = (("clut_image", "images"), ("blend_swap", "graph"), ("colour_strip", "colour"))


def mutate(glb_path, kind: str, out_path, cap=None):
    """One look mutation of a written cast -> the mutated copy, or None where it has no target:

    * ``clut_image``   -- the first prop page whose CLUT-one-row-down decode (raster's decode of the replay at its
      frame) differs, written in its place (needs ``cap``);
    * ``blend_swap``   -- one textured OPA look material's ``ff9_blend`` written ADD (or an ADD's OPA, with the
      effect's cutout);
    * ``colour_strip`` -- COLOR_0 removed from every primitive of the first prop mesh that has it."""
    import copy
    import io
    from pathlib import Path

    import gate_creature as GC
    import gate_look as GL
    import gate_props as GP
    from ff9mapkit.models import _gltf_io
    from ff9mapkit.summons.view import vram as V
    from PIL import Image
    g, b = _gltf_io.read_glb(glb_path)
    g = copy.deepcopy(g)
    blob = bytearray(b)
    pw = GP.PropsWritten(glb_path)
    prop_mats = {p["material"] for mi in pw.meshes for p in g["meshes"][mi]["primitives"] if "material" in p}
    if kind == "clut_image":
        if cap is None:
            raise ValueError("clut_image re-decodes the replay: pass cap")
        imgs = [i for i, im in enumerate(g["images"]) if (im.get("extras") or {}).get("ff9_clut") is not None]
        if not imgs:
            return None
        rows = GC._rows(cap)
        want = {}
        for i in imgs:
            ex = g["images"][i]["extras"]
            want.setdefault(rows[int(ex["ff9_frame"])], []).append(i)
        got = {}

        def on_row(row, vram):
            for i in want.get(row, ()):
                ex = g["images"][i]["extras"]
                tp, cl = int(ex["ff9_tpage"], 16), int(ex["ff9_clut"], 16)
                tc = GL._decoder(vram.mem)
                a, s = GL.decode(tc, tp, cl), GL.decode(tc, tp, (cl + 0x40) & 0xFFFF)
                if a is not None and s is not None and not (a == s).all():
                    got.setdefault(i, s)
        V.replay(cap, on_row=on_row)
        if not got:
            return None
        i = min(got)
        bio = io.BytesIO()
        Image.fromarray(got[i], "RGBA").save(bio, format="PNG")
        data = bio.getvalue()
        blob.extend(b"\x00" * (-len(blob) % 4))
        g["bufferViews"].append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)})
        blob.extend(data)
        g["images"][i]["bufferView"] = len(g["bufferViews"]) - 1
    elif kind == "blend_swap":
        pick = None
        for i in sorted(prop_mats):
            ex = g["materials"][i].get("extras") or {}
            if ex.get("ff9_look") == 1 and ex.get("ff9_texture") == "vram" and ex.get("ff9_blend") in ("OPA", "ADD"):
                pick = i
                if ex["ff9_blend"] == "OPA":
                    break
        if pick is None:
            return None
        ex = g["materials"][pick]["extras"]
        if ex["ff9_blend"] == "OPA":
            ex["ff9_blend"] = "ADD"
        else:
            ex["ff9_blend"], ex["ff9_alpha_cut"] = "OPA", 0.0295
    elif kind == "colour_strip":
        hit = False
        for mi in pw.meshes:
            ps = g["meshes"][mi]["primitives"]
            if any("COLOR_0" in p["attributes"] for p in ps):
                for p in ps:
                    p["attributes"].pop("COLOR_0", None)
                hit = True
                break
        if not hit:
            return None
    else:
        raise ValueError(f"no look mutation {kind!r}")
    g["buffers"] = [{"byteLength": len(blob)}]
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    _gltf_io.write_glb(g, bytes(blob), out_path)
    return out_path


__all__ = ["COLOUR_TOL", "IMPORTER_METHOD", "LOOK_CONTROLS", "METHOD", "PARTS", "UV_TOL", "VALUE_TOL", "base_name",
           "colour_errors", "expect", "graph_kind", "graph_ok", "image_differs", "look_expected", "mutate", "payload",
           "q_of", "uv_errors", "v1_verdict", "verdict"]

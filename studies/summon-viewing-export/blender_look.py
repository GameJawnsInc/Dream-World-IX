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
* fade    -- [S8] THE FADE LAW's runs (the sidecar's ``props.look.fade``) as Import Cast keys them: every MESH object
  holding a look material carries the ``ff9_fade`` property (a missing one reads 0 and renders black); each run's
  node's RENDERING objects (:func:`fade_targets`, the gate's own: the node's object when it is a MESH; a multi-bone
  node's ARMATURE never, its MESH children instead) hold an ``ff9_fade`` f-curve whose keys are the runs' frames and
  permille / 1000, every one CONSTANT, and which evaluates to them there; no other object holds one
  (:func:`fade_tally`). THE DEPSGRAPH TAG (R5c review): the VIEW LAYER's evaluated copy of every object holding the
  property -- what the viewport draws -- holds it too, and at sampled run frames (:func:`fade_sample_frames`) each
  target's evaluated copy carries its runs' value there; the instrument calibrated in the same session (a property
  set by item access on an evaluated object is missing from its evaluated copy until ``update_tag()``, present
  after). n/a on a cast without runs.
* fold    -- [S9] THE FOLD WEIGHT LAW as Blender keys it: each written FOLD node's object (by its stamped name) holds a
  shape key per written fold target (``mesh.extras.targetNames``, gate_props' FOLD READING of the written mesh), each
  keyed on its own slot at exactly the node's written weights keys -- the channel's own frames, its values -- every key
  CONSTANT (one value per written key change); no other ``fold_q`` shape key (:func:`fold_tally`). n/a on a cast
  without a fold node.

THE v1 CHECK (:func:`v1_verdict`) and BLENDER-R are judged elsewhere (``view_gates``, ``blender_render``).
"""
from __future__ import annotations

import numpy as np

#: uv and colour bars (the design's)
UV_TOL, COLOUR_TOL = 1e-6, 1e-6
#: a scale / cutout written in a node's float socket reads its extra within this (float32 storage)
VALUE_TOL = 1e-6
#: the look's parts
PARTS = ("images", "uv", "colour", "cull", "graph", "view", "fade", "fold")
#: [S9] a fold target's (shape key's) name prefix (props.FOLD_TARGET's), and its shape-key f-curve's data path
FOLD_PREFIX = "fold_q"
FOLD_PATH = 'key_blocks["%s"].value'
#: [S8] the custom property a look material reads per object (THE FADE LAW), and its f-curve's data path
FADE_PROPERTY = "ff9_fade"
FADE_PATH = '["%s"]' % FADE_PROPERTY
#: a fade key's frame and value tolerances (float32 storage of an integer frame and of permille / 1000)
FADE_FRAME_TOL, FADE_VALUE_TOL = 1e-3, 1e-6
#: THE DEPSGRAPH TAG: at most this many run frames (spread over the cast's) are evaluated through the view layer
FADE_DG_FRAMES = 16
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


# ================================================================ [S8] the fade (THE FADE LAW as Blender keys it)
def fade_targets(node: str, rows: dict) -> list:
    """THE GATE'S OWN rendering objects of a prop node (written apart from the add-on's ``castplan.fade_targets``),
    over ``rows`` (object name -> {"type", "parent"}): the node's object -- its name, or that name with Blender's
    ``.NNN`` suffix -- when it is a MESH (a one-bone node); when it is an ARMATURE (a multi-bone node: Blender makes
    the node the skin's armature), every MESH object parented to it, never the armature (a property no shader
    reads); [] when absent."""
    own = [n for n in rows if n == node] or sorted(n for n in rows if base_name(n) == node)
    if not own:
        return []
    o = own[-1]
    if rows[o]["type"] == "MESH":
        return [o]
    if rows[o]["type"] == "ARMATURE":
        return sorted(n for n, r in rows.items() if r["type"] == "MESH" and r.get("parent") == o)
    return []


def fade_sample_frames(runs: dict, n: int = FADE_DG_FRAMES) -> list:
    """THE DEPSGRAPH TAG's frames: the written runs' distinct frames, at most ``n`` spread evenly over them (the first
    and last kept)."""
    fs = sorted({int(f) for rr in runs.values() for f, _p in rr})
    if len(fs) <= n:
        return fs
    return sorted({fs[round(j * (len(fs) - 1) / (n - 1))] for j in range(n)})


def fade_value_at(runs, frame) -> float:
    """A node's written runs read as CONSTANT keys at ``frame``: the last run at or before it, the first before it."""
    v = int(runs[0][1]) / 1000.0
    for f, p in runs:
        if int(f) <= frame:
            v = int(p) / 1000.0
    return v


def fade_tally(rows: dict, runs: dict, evals: dict, *, dg_evals: dict | None = None,
               calibration: dict | None = None) -> dict:
    """BLENDER-P's fade part from what Blender made: ``rows`` object name -> {"type", "parent", "look" (a MESH holding
    a look material), "prop" (its ``ff9_fade`` value or None), "eval_prop" (THE DEPSGRAPH TAG: whether the view
    layer's evaluated copy holds it; None unread), "keys" (its own ``ff9_fade`` f-curve's keys as ``[frame, value,
    interpolation]``, None without one)}; ``runs`` the WRITTEN runs (node -> [[frame, permille]]); ``evals`` target ->
    the curve evaluated at its node's run frames ``[[frame, value]]``; ``dg_evals`` target -> its view-layer evaluated
    copy's value at the sampled frames ``[[frame, value or None]]``; ``calibration`` {"untagged_missing",
    "tagged_present"} (the instrument's own probe). -> the counts :func:`verdict` reads: look objects without the
    property, objects whose evaluated copy lacks it (or was not read), nodes with no rendering object, targets whose
    keys or values are off (or not CONSTANT) or whose evaluated copies are, stray curves (an object no node's runs
    target -- the armature among them), and whether the instrument was calibrated."""
    look = [n for n, r in rows.items() if r.get("look")]
    no_prop = sorted(n for n in look if rows[n].get("prop") is None)
    held = [n for n, r in rows.items() if r.get("prop") is not None]
    eval_missing = sorted(n for n in held if rows[n].get("eval_prop") is False)
    eval_unread = sorted(n for n in held if rows[n].get("eval_prop") is None)
    cal = calibration or {}
    out = {"look_objects": len(look), "n_no_prop": len(no_prop), "no_prop": no_prop[:8], "nodes": len(runs),
           "nodes_missing": [], "targets": 0, "ok": 0, "bad": [], "keys": 0,
           "n_eval_missing": len(eval_missing), "eval_missing": eval_missing[:8], "n_eval_unread": len(eval_unread),
           "dg_targets": 0, "dg_ok": 0, "dg_bad": [],
           "calibrated": bool(cal.get("untagged_missing") is True and cal.get("tagged_present") is True)}
    dg_evals = dg_evals or {}
    targeted = set()
    for node, rr in sorted(runs.items()):
        ts = fade_targets(node, rows)
        if not ts:
            out["nodes_missing"].append(node)
            continue
        want = [(int(f), int(p) / 1000.0) for f, p in rr]
        for t in ts:
            targeted.add(t)
            out["targets"] += 1
            keys = rows[t].get("keys") or []
            why = []
            if not keys:
                why.append("no %s curve" % FADE_PATH)
            elif len(keys) != len(want) or any(abs(kf - f) > FADE_FRAME_TOL or abs(kv - v) > FADE_VALUE_TOL
                                               for (kf, kv, _i), (f, v) in zip(keys, want)):
                why.append("keys %s, written %s" % ([[round(a, 3), round(b, 4)] for a, b, _i in keys[:4]], want[:4]))
            if any(i != "CONSTANT" for _f, _v, i in keys):
                why.append("interpolation %s" % sorted({i for _f, _v, i in keys}))
            ev = evals.get(t) or []
            if len(ev) != len(want) or any(e is None or abs(e - v) > FADE_VALUE_TOL for (_f, e), (_g, v) in zip(ev, want)):
                why.append("evaluates %s at the run frames" % [e for _f, e in ev[:4]])
            out["keys"] += len(keys)
            if why:
                out["bad"] = (out["bad"] + [[node, t] + why])[:8]
            else:
                out["ok"] += 1
            # THE DEPSGRAPH TAG: the view layer's evaluated copy carries the runs' value at every sampled frame
            dv = dg_evals.get(t)
            out["dg_targets"] += 1
            off = [[f, e] for f, e in (dv or ()) if e is None or abs(e - fade_value_at(rr, f)) > FADE_VALUE_TOL]
            if dv and not off:
                out["dg_ok"] += 1
            else:
                out["dg_bad"] = (out["dg_bad"] + [[node, t, "the view layer evaluates %s" % (off[:3] if dv else
                                                                                           "nothing")]])[:8]
    stray = sorted(n for n, r in rows.items() if r.get("keys") and n not in targeted)
    out.update(n_nodes_missing=len(out["nodes_missing"]), nodes_missing=out["nodes_missing"][:8],
               n_stray=len(stray), stray=stray[:8])
    return out


# ================================================================ [S9] the fold (THE FOLD WEIGHT LAW as Blender keys it)
def fold_tally(rows: dict, fold: dict) -> dict:
    """BLENDER-P's fold part from what Blender made: ``rows`` node -> None (no MESH object found) or {"targets": target
    name -> {"block": its shape key exists, "keys": its own f-curve's keys ``[frame, value, interpolation]`` or None},
    "stray": the object's other ``fold_q`` shape keys}; ``fold`` the WRITTEN fold nodes (node -> {"targets": [names],
    "keys": {name: [[frame, value], ...]}}) -> the counts :func:`verdict` reads."""
    out = {"nodes": len(fold), "nodes_missing": [], "targets": 0, "ok": 0, "keys": 0, "bad": [], "stray": 0}
    for node, spec in sorted(fold.items()):
        got = rows.get(node)
        if got is None:
            out["nodes_missing"].append(node)
            continue
        out["stray"] += len(got.get("stray") or ())
        for t in spec["targets"]:
            out["targets"] += 1
            want = [(float(f), float(v)) for f, v in spec["keys"][t]]
            g = (got.get("targets") or {}).get(t) or {}
            keys = g.get("keys") or []
            why = []
            if not g.get("block"):
                why.append("no shape key %s" % t)
            if not keys:
                why.append("no %s curve" % (FOLD_PATH % t))
            elif len(keys) != len(want) or any(abs(kf - f) > FADE_FRAME_TOL or abs(kv - v) > FADE_VALUE_TOL
                                               for (kf, kv, _i), (f, v) in zip(keys, want)):
                why.append("keys %s, written %s" % ([[round(a, 3), round(b, 4)] for a, b, _i in keys[:4]], want[:4]))
            if any(i != "CONSTANT" for _f, _v, i in keys):
                why.append("interpolation %s" % sorted({i for _f, _v, i in keys}))
            out["keys"] += len(keys)
            if why:
                out["bad"] = (out["bad"] + [[node, t] + why])[:8]
            else:
                out["ok"] += 1
    out["n_nodes_missing"] = len(out["nodes_missing"])
    out["nodes_missing"] = out["nodes_missing"][:8]
    return out


def fold_payload(pw) -> dict:
    """[S9] The WRITTEN fold nodes (gate side): per prop node whose mesh gate_props' FOLD READING reads as folds, its
    stamped name -> its fold targets' names (``mesh.extras.targetNames``) and each one's written keys -- its weights
    channel's own frames (as Blender keys them) and that target's value there."""
    import gate_props as GP
    out = {}
    for n in pw.nodes:
        m = pw.meshes[n.mesh]
        if not m.targets or not GP.fold_mesh(m):
            continue
        names = list((pw.g["meshes"][n.mesh].get("extras") or {}).get("targetNames") or [])
        tr = pw.W.tracks.get((n.index, "weights"))
        if tr is None or len(names) != len(m.targets):
            out[str(pw.g["nodes"][n.index].get("name"))] = {"targets": names, "keys": {t: [] for t in names}}
            continue
        frames, vals = tr
        out[str(pw.g["nodes"][n.index].get("name"))] = {
            "targets": names, "keys": {t: [[int(f), float(v[j])] for f, v in zip(frames, vals)]
                                       for j, t in enumerate(names)}}
    return out


# ================================================================ the verdict
def verdict(rep: dict, pl: dict) -> dict:
    """The look parts of one Blender run (``blender_cast_check``'s ``look_check``) against the payload -> {part: True
    / False / None}: None is n/a (no population on this cast: never a pass)."""
    if rep is None or "error" in rep:
        return {p: False for p in PARTS}
    im, uv, col, cull, gr, view = (rep[k] for k in PARTS[:6])
    fd = rep.get("fade")
    out = {}
    out["images"] = None if not im["materials"] else (
        im["ok"] == im["materials"] and im["images_found"] == im["images_written"] and not im["bad"])
    out["uv"] = None if not uv["loops"] else (uv["off"] == 0 and uv["meshes_missing"] == 0)
    out["colour"] = None if not col["loops"] and not col["meshes_missing"] else (
        col["off"] == 0 and col["meshes_missing"] == 0 and col["not_byte"] == 0 and col["q_built"] == 256)
    out["cull"] = None if not cull["polygons"] else (cull["off"] == 0 and cull["unmatched"] == 0)
    out["graph"] = None if not gr["materials"] else (gr["ok"] == gr["materials"] and gr["missing"] == 0)
    out["view"] = bool(view["ok"])
    # [S8] the fade: n/a without written runs; a report without the part (an older check) is no proof
    want_runs = bool(((pl or {}).get("expect") or {}).get("fade_runs"))
    out["fade"] = None if not want_runs else (
        fd is not None and fd["nodes"] > 0 and fd["n_no_prop"] == 0 and fd["n_nodes_missing"] == 0
        and fd["ok"] == fd["targets"] > 0 and fd["n_stray"] == 0
        # THE DEPSGRAPH TAG (R5c review): what the viewport draws, read through the view layer; a report without it
        # (an older check) is no proof
        and fd.get("n_eval_missing") == 0 and fd.get("n_eval_unread") == 0
        and fd.get("dg_ok") == fd.get("dg_targets") == fd["targets"] and fd.get("calibrated") is True)
    # [S9] the fold: n/a without a written fold node; a report without the part is no proof
    fo = rep.get("fold")
    out["fold"] = None if not (pl or {}).get("fold") else (
        fo is not None and fo["nodes"] > 0 and fo["n_nodes_missing"] == 0 and fo["ok"] == fo["targets"] > 0
        and fo["stray"] == 0)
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
    runs = (lk or {}).get("fade") or {}
    return {"look": lk is not None, "gamma": gamma, "view_transform": "Raw" if gamma else "Standard",
            "fade": bool(runs), "fade_runs": {str(n): [[int(f), int(p)] for f, p in r] for n, r in runs.items()}}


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
            "look_materials": sum(1 for v in mats.values() if v["expect"] is not None), "fold": fold_payload(pw)}


# ================================================================ the per-run CONTROL's mutations (gate side)
#: BLENDER-P look's per-run CONTROL: one mutated cast each, imported beside the FAITHFUL sidecar and judged against
#: the faithful payload -> the part it must fail
LOOK_CONTROLS = (("clut_image", "images"), ("blend_swap", "graph"), ("colour_strip", "colour"), ("fade_late", "fade"),
                 ("fold_late", "fold"))
#: the mutations that write the SIDECAR (beside an unchanged copy of the glb): the caller keeps their sidecar, never
#: the faithful one
SIDECAR_MUTATIONS = ("fade_late",)


def fade_late(runs: dict, frames) -> dict:
    """[S8] THE FADE LAW's runs each one KEY late (``frames`` the cast's key frames; a run on the last key dropped)."""
    nxt = dict(zip(frames, list(frames)[1:]))
    return {n: [[nxt[f], p] for f, p in rr if f in nxt] for n, rr in runs.items()}


def mutate(glb_path, kind: str, out_path, cap=None):
    """One look mutation of a written cast -> the mutated copy, or None where it has no target:

    * ``clut_image``   -- the first prop page whose CLUT-one-row-down decode (raster's decode of the replay at its
      frame) differs, written in its place (needs ``cap``);
    * ``blend_swap``   -- one textured OPA look material's ``ff9_blend`` written ADD (or an ADD's OPA, with the
      effect's cutout);
    * ``colour_strip`` -- COLOR_0 removed from every primitive of the first prop mesh that has it;
    * ``fade_late``    -- [S8] the glb unchanged, its SIDECAR's fade runs each one key late (:func:`fade_late`) beside
      it (:data:`SIDECAR_MUTATIONS`): no target without a node of two runs or more;
    * ``fold_late``    -- [S9] every FOLD node's weights channel (gate_props' fold reading) keyed one camera key late:
      each key's time moved to the next key frame's, a key on the last frame dropped -- no target without a fold node
      whose weights change."""
    import copy
    import io
    import json
    import shutil
    from pathlib import Path

    import gate_creature as GC
    import gate_look as GL
    import gate_props as GP
    from ff9mapkit.models import _gltf_io
    from ff9mapkit.summons.view import vram as V
    from PIL import Image
    if kind == "fade_late":
        side = Path(glb_path).with_name(Path(glb_path).stem + ".view.json")
        doc = json.loads(side.read_text(encoding="utf-8"))
        lk = ((doc.get("props") or {}).get("look") or {})
        runs = lk.get("fade") or {}
        if not any(len(r) > 1 for r in runs.values()):
            return None
        lk["fade"] = fade_late(runs, GP.PropsWritten(glb_path).frames)
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(glb_path, out_path)
        out_path.with_name(out_path.stem + ".view.json").write_text(json.dumps(doc, sort_keys=True, indent=1) + "\n",
                                                                     encoding="utf-8")
        return out_path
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
    elif kind == "fold_late":
        an = g["animations"][0]
        frames = list(pw.frames)
        nxt = dict(zip(frames, frames[1:]))
        hit = False
        for n in pw.nodes:
            m = pw.meshes[n.mesh]
            if not m.targets or not GP.fold_mesh(m):
                continue
            c = next((c for c in an["channels"] if c["target"].get("node") == n.index
                      and c["target"].get("path") == "weights"), None)
            if c is None:
                continue
            s = an["samplers"][c["sampler"]]
            t = GP.accessor(g, bytes(blob), s["input"])[:, 0]
            vals = GP.accessor(g, bytes(blob), s["output"]).reshape(len(t), -1)
            if len({tuple(v) for v in vals.tolist()}) < 2:
                continue
            fr = [round(x * GP.F.FPS) for x in t]
            keep = [i for i, f in enumerate(fr) if f in nxt]
            an["samplers"].append({"input": GP._add_accessor(g, blob, np.array([GP.F.frame_time(nxt[fr[i]])
                                                                                  for i in keep]), 5126, "SCALAR"),
                                   "output": GP._add_accessor(g, blob, vals[keep].ravel(), 5126, "SCALAR"),
                                   "interpolation": "STEP"})
            c["sampler"] = len(an["samplers"]) - 1
            hit = True
        if not hit:
            return None
    else:
        raise ValueError(f"no look mutation {kind!r}")
    g["buffers"] = [{"byteLength": len(blob)}]
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    _gltf_io.write_glb(g, bytes(blob), out_path)
    return out_path


__all__ = ["COLOUR_TOL", "FADE_PATH", "FADE_PROPERTY", "FOLD_PATH", "FOLD_PREFIX", "IMPORTER_METHOD", "LOOK_CONTROLS",
           "METHOD", "PARTS", "SIDECAR_MUTATIONS", "UV_TOL", "VALUE_TOL", "base_name", "colour_errors", "expect",
           "fade_late", "fade_sample_frames", "fade_tally", "fade_targets", "fade_value_at", "fold_payload", "fold_tally", "graph_kind", "graph_ok",
           "image_differs", "look_expected", "mutate", "payload", "q_of", "uv_errors", "v1_verdict", "verdict"]

"""R5c S6 -- BLENDER-P's look parts, THE v1 CHECK and BLENDER-R, bpy-free: the gate's own graph-kind table read off
hand-written node graphs (each kind, and each broken premise caught), the tallies (uv with v -> 1 - v, colour against
Q, pixels bottom-up), the n/a rules, THE GAMMA CAST as the gate reads a sidecar, the v1 verdict, BLENDER-R's truth
(bilinear at THE FILTER PRECISION, each class's equation, perspective-correct interpolation, a render equal to the truth
passing and a perturbed one failing), THE BUILD's staleness check, and the run's rules. Synthetic only: no game byte, no
Blender (Blender runs in ``view_gates.py g5``)."""
from __future__ import annotations

import copy
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
_REPO = HERE.parents[1]
sys.path.insert(0, str(_REPO / "ff9mapkit"))
import ff9mapkit  # noqa: E402

assert Path(ff9mapkit.__file__).resolve().is_relative_to(_REPO), ff9mapkit.__file__
sys.path.insert(0, str(HERE))
import blender_look as BL  # noqa: E402
import blender_render as BR  # noqa: E402


# ================================================================ the gate's own graph table
def _g():
    return {"nodes": {"Material Output": {"type": "ShaderNodeOutputMaterial", "props": {}, "in": {}},
                      "Principled BSDF": {"type": "ShaderNodeBsdfPrincipled", "props": {}, "in": {}},
                      "Color Attribute": {"type": "ShaderNodeVertexColor", "props": {}, "in": {}},
                      "Image Texture": {"type": "ShaderNodeTexImage", "props": {"interpolation": "Linear"}, "in": {}}},
            "links": [], "output": "Material Output", "method": "BLENDED"}


def _node(d, name, typ, props=None, ins=None):
    d["nodes"][name] = {"type": typ, "props": props or {}, "in": ins or {}}


def _link(d, a, sa, b, sb):
    d["links"].append([a, sa, b, sb])


def _mix(d, name, clamp, a=None, b=None, b_default=None):
    _node(d, name, "ShaderNodeMix", {"data_type": "RGBA", "blend_type": "MULTIPLY", "clamp_result": clamp},
          {"Factor_Float": 1.0} | ({"B_Color": b_default} if b_default is not None else {}))
    if a:
        _link(d, a[0], a[1], name, "A_Color")
    if b:
        _link(d, b[0], b[1], name, "B_Color")


def _vfac(d, vs, fade=False):
    _node(d, "scale", "ShaderNodeMath", {"operation": "MULTIPLY"}, {"Value": vs} | ({} if fade else {"Value_001": 1.0}))
    if fade:
        _node(d, "fade", "ShaderNodeAttribute", {"attribute_type": "OBJECT", "attribute_name": "ff9_fade"})
        _link(d, "fade", "Fac", "scale", "Value_001")
    _mix(d, "vfac", True, a=("Color Attribute", "Color"), b=("scale", "Value"))
    return ("vfac", "Result_Color")


def _colour(d, vs, textured, fade=False):
    v = _vfac(d, vs, fade)
    if not textured:
        return v
    _mix(d, "texel", False, a=("Image Texture", "Color"), b=v)
    return ("texel", "Result_Color")


def _em(d, colour, strength=1.0):
    _node(d, "emission", "ShaderNodeEmission", {}, {"Strength": strength})
    _link(d, colour[0], colour[1], "emission", "Color")
    return "emission"


def _clear(d, name="clear", white=(1.0, 1.0, 1.0, 1.0)):
    _node(d, name, "ShaderNodeBsdfTransparent", {}, {"Color": list(white)})


def graph(kind, textured=True, vs=2.0, cut=0.0295, fade=False, method=None):
    """A node graph as Import Cast 0.9.36 builds it (``summon_ops.rebuild_material``), written out by hand here."""
    d = _g()
    if kind == "keep":
        _link(d, "Principled BSDF", "BSDF", "Material Output", "Surface")
        d["method"] = method or "DITHERED"
        return d
    if kind == "sub_hidden":
        _clear(d)
        _link(d, "clear", "BSDF", "Material Output", "Surface")
        return d
    c = _colour(d, vs, textured, fade)
    if kind == "opa":
        em = _em(d, c)
        if textured:
            _node(d, "below", "ShaderNodeMath", {"operation": "LESS_THAN"}, {"Value_001": cut})
            _link(d, "Image Texture", "Alpha", "below", "Value")
            _node(d, "kept", "ShaderNodeMath", {"operation": "SUBTRACT"}, {"Value": 1.0})
            _link(d, "below", "Value", "kept", "Value_001")
            _node(d, "cov", "ShaderNodeMath", {"operation": "MULTIPLY"})
            _link(d, "Image Texture", "Alpha", "cov", "Value")
            _link(d, "kept", "Value", "cov", "Value_001")
            _clear(d)
            _node(d, "over", "ShaderNodeMixShader")
            _link(d, "cov", "Value", "over", "Fac")
            _link(d, "clear", "BSDF", "over", "Shader")
            _link(d, em, "Emission", "over", "Shader_001")
            _link(d, "over", "Shader", "Material Output", "Surface")
        else:
            _link(d, em, "Emission", "Material Output", "Surface")
        d["method"] = method or "DITHERED"
    elif kind == "add":
        if textured:
            _mix(d, "ta", False, a=c, b=("Image Texture", "Alpha"))
            c = ("ta", "Result_Color")
        em = _em(d, c)
        _clear(d)
        _node(d, "add", "ShaderNodeAddShader")
        _link(d, "clear", "BSDF", "add", "Shader")
        _link(d, em, "Emission", "add", "Shader_001")
        _link(d, "add", "Shader", "Material Output", "Surface")
    elif kind == "sub_standin":
        _node(d, "inv", "ShaderNodeInvert", {}, {"Fac": 1.0})
        _link(d, c[0], c[1], "inv", "Color")
        _node(d, "standin", "ShaderNodeBsdfTransparent")
        _link(d, "inv", "Color", "standin", "Color")
        _link(d, "standin", "BSDF", "Material Output", "Surface")
    return d


def _ex(texture="vram", blend="OPA", alpha=128, vscale=2.0, sub=None):
    return {"ff9_look": 1, "ff9_texture": texture, "ff9_blend": blend, "ff9_alpha": alpha, "ff9_vscale": vscale,
            "ff9_alpha_cut": 0.0295 if (texture, blend) == ("vram", "OPA") else None, "ff9_sub": sub,
            "ff9_textured": texture == "vram"}


CASES = [("opa", True, _ex()), ("opa", False, _ex("none", vscale=1.0039)),
         ("add", True, _ex(blend="ADD", alpha=127, vscale=1.992)), ("add", False, _ex("none", "ADD", 63, 0.494)),
         ("sub_standin", True, _ex(blend="SUB", alpha=127, vscale=1.992, sub="after")),
         ("sub_standin", False, _ex("none", "SUB", 127, 0.996, sub="after")),
         ("sub_hidden", None, _ex(blend="SUB", alpha=127, vscale=1.992, sub="first"))]


@pytest.mark.parametrize("kind, textured, ex", CASES)
def test_each_kind_reads_as_the_gates_table_says(kind, textured, ex):
    want = BL.expect(ex)
    assert want["kind"] == kind and want["textured"] == textured
    got = BL.graph_kind(graph(kind, bool(textured), vs=ex["ff9_vscale"]))
    assert got["kind"] == kind and BL.graph_ok(got, want, "BLEND") == []
    if kind != "sub_hidden":
        assert got["vscale"] == pytest.approx(ex["ff9_vscale"]) and got["textured"] == textured


def test_grey_and_unnamed_materials_expect_the_importers_graph():
    assert BL.expect({"ff9_look": 1, "ff9_texture": "15bpp", "ff9_blend": "ADD"})["kind"] == "keep"
    assert BL.expect({"ff9_look": 1, "ff9_texture": "unbound"})["kind"] == "keep"
    assert BL.expect({"ff9_placeholder": True}) is None and BL.expect(None) is None
    keep = BL.graph_kind(graph("keep"))
    assert keep["kind"] == "keep" and BL.graph_ok(keep, BL.expect({"ff9_look": 1, "ff9_texture": "15bpp"}), "OPAQUE") == []
    assert BL.graph_ok(keep, BL.expect({"ff9_look": 1, "ff9_texture": "15bpp"}), "BLEND")    # the importer's method


def _broken(name):
    d = graph("opa", True)
    if name == "vscale":
        d["nodes"]["scale"]["in"]["Value"] = 1.0
    elif name == "no_clamp":
        d["nodes"]["vfac"]["props"]["clamp_result"] = False
    elif name == "cut_half":
        d["nodes"]["below"]["in"]["Value_001"] = 0.5
    elif name == "no_cut":
        d["links"] = [lk for lk in d["links"] if lk[2] != "cov" or lk[3] != "Value_001"]
        d["nodes"]["cov"]["in"]["Value_001"] = 1.0
    elif name == "shaders_swapped":
        for lk in d["links"]:
            if lk[2] == "over" and lk[3] in ("Shader", "Shader_001"):
                lk[3] = "Shader_001" if lk[3] == "Shader" else "Shader"
    elif name == "emission_2":
        d["nodes"]["emission"]["in"]["Strength"] = 2.0
    elif name == "blended":                                   # THE DEPTH LAW broken: an object sort
        d["method"] = "BLENDED"
    elif name == "untextured":
        d["links"] = [lk for lk in d["links"] if lk[0] != "texel"]
        _link(d, "vfac", "Result_Color", "emission", "Color")
    elif name == "fade":
        d = graph("opa", True, fade=True)
    elif name == "cleared":                                   # nodes.clear(): the importer's BSDF gone
        del d["nodes"]["Principled BSDF"]
    elif name == "vertex_colour_gone":
        d["links"] = [lk for lk in d["links"] if lk[0] != "Color Attribute"]
    elif name == "clear_black":                               # an opaque black "clear": covers what lies behind
        d["nodes"]["clear"]["in"]["Color"] = [0.0, 0.0, 0.0, 1.0]
    elif name == "cut_reads_colour":                          # the cut tests the vertex alpha, not the texel's
        for lk in d["links"]:
            if lk[2] == "below" and lk[3] == "Value":
                lk[0], lk[1] = "Color Attribute", "Alpha"
    elif name == "cut_linked":                                # the cut's threshold driven, not the written constant
        _link(d, "Image Texture", "Alpha", "below", "Value_001")
    return d


@pytest.mark.parametrize("name", ["vscale", "no_clamp", "cut_half", "no_cut", "shaders_swapped", "emission_2",
                                  "blended", "untextured", "fade", "cleared", "vertex_colour_gone", "clear_black",
                                  "cut_reads_colour", "cut_linked"])
def test_each_broken_premise_fails_the_graph_part(name):
    assert BL.graph_ok(BL.graph_kind(_broken(name)), BL.expect(_ex()), "MASK") != [], name


def test_a_clear_that_is_not_white_transparent_is_no_clear():
    """``_clear``: the Transparent BSDF each kind blends over must be WHITE (passes the background unchanged) and
    unlinked -- an add over a black one, or a sub drawn first as a black one, is no such graph."""
    add = graph("add", True, vs=1.992)
    add["nodes"]["clear"]["in"]["Color"] = [0.0, 0.0, 0.0, 1.0]
    assert BL.graph_kind(add)["kind"] == "unknown"
    hidden = graph("sub_hidden")
    assert BL.graph_kind(hidden)["kind"] == "sub_hidden"
    hidden["nodes"]["clear"]["in"]["Color"] = [0.5, 0.5, 0.5, 1.0]
    assert BL.graph_kind(hidden)["kind"] != "sub_hidden"
    linked = graph("sub_hidden")
    _link(linked, "Color Attribute", "Color", "clear", "Color")
    assert BL.graph_kind(linked)["kind"] != "sub_hidden"


def test_a_kind_swapped_fails_and_add_and_opa_are_told_apart():
    """The per-run control's ``blend_swap``: an OPA written ADD builds the add kind, which the faithful payload's OPA
    expectation refuses (and the other way round)."""
    add = BL.graph_kind(graph("add", True, vs=2.0))
    assert BL.graph_ok(add, BL.expect(_ex()), "MASK") == ["kind add, want opa"]
    assert BL.graph_ok(BL.graph_kind(graph("opa")), BL.expect(_ex(blend="ADD", alpha=127, vscale=2.0)), "BLEND")
    assert BL.graph_kind({"nodes": {}, "links": [], "output": None})["kind"] == "unknown"


# ================================================================ the tallies
def test_uv_is_v_flipped_within_its_bar():
    want = np.array([[0.25, 0.1], [0.5, 0.75]])
    vi = np.array([0, 1, 1, 0])
    blender = np.array([[0.25, 0.9], [0.5, 0.25], [0.5, 0.25], [0.25, 0.9]])
    assert BL.uv_errors(vi, blender.ravel(), want) == (0, pytest.approx(0.0, abs=1e-12))
    assert BL.uv_errors(vi, want[vi].ravel(), want)[0] == 4                  # v not flipped
    assert BL.uv_errors(vi, (blender + [0, 2e-6]).ravel(), want)[0] == 4


def test_colour_is_q_of_the_written_byte():
    q = np.arange(256) / 255.0
    q[217] += 0.0041                                                          # Blender's storage moves 217
    want = np.array([[217 / 255, 1.0, 0.0, 1.0]])
    vi = np.array([0, 0])
    stored = np.array([[q[217], 1.0, 0.0, 1.0]] * 2)
    assert BL.colour_errors(vi, stored.ravel(), want, q)[:2] == (0, pytest.approx(0.0, abs=1e-12))
    assert BL.colour_errors(vi, np.array([[217 / 255, 1.0, 0.0, 1.0]] * 2).ravel(), want, q)[0] == 2   # no Q
    assert BL.colour_errors(vi, stored.ravel(), np.array([[0.5, 1.0, 0.0, 1.0]]), q)[2] == 2           # not b/255


def test_pixels_are_read_bottom_up():
    rgba = np.random.default_rng(1).integers(0, 256, (4, 6, 4), dtype=np.uint8)
    blender = (rgba[::-1].astype(np.float32) / 255.0).ravel()
    assert BL.image_differs(blender, (6, 4), rgba) == 0
    assert BL.image_differs((rgba.astype(np.float32) / 255.0).ravel(), (6, 4), rgba) > 0          # not flipped
    assert BL.image_differs(blender, (4, 6), rgba) == 24                                         # another size


def _look_rep(**over):
    rep = {"images": {"materials": 2, "ok": 2, "bad": [], "images_written": 1, "images_found": 1},
           "uv": {"loops": 9, "off": 0, "meshes_missing": 0},
           "colour": {"loops": 9, "off": 0, "meshes_missing": 0, "not_byte": 0, "q_built": 256},
           "cull": {"polygons": 3, "off": 0, "unmatched": 0}, "graph": {"materials": 3, "ok": 3, "missing": 0},
           "view": {"ok": True},
           "fade": {"nodes": 1, "n_no_prop": 0, "n_nodes_missing": 0, "ok": 1, "targets": 1, "n_stray": 0,
                    "n_eval_missing": 0, "n_eval_unread": 0, "dg_ok": 1, "dg_targets": 1, "calibrated": True},
           "fold": {"nodes": 1, "n_nodes_missing": 0, "ok": 2, "targets": 2, "stray": 0}}
    for path, v in over.items():
        sec, key = path.split("__")
        rep[sec] = dict(rep[sec], **{key: v})
    return rep


#: a look payload whose sidecar carries fade runs (BLENDER-P's fade part is n/a without them) and a fold node (the fold
#: part is n/a without one)
_FADED = {"expect": {"fade_runs": {"n": [[1, 1000], [3, 500]]}},
          "fold": {"n": {"targets": ["fold_q3", "fold_q5"], "keys": {"fold_q3": [[1, 0.0]], "fold_q5": [[1, 1.0]]}}}}


def test_the_verdict_and_its_n_a():
    assert BL.verdict(_look_rep(), _FADED) == dict.fromkeys(BL.PARTS, True)
    for path, part in (("images__ok", "images"), ("uv__off", "uv"), ("colour__off", "colour"),
                       ("colour__meshes_missing", "colour"), ("cull__unmatched", "cull"), ("graph__ok", "graph"),
                       ("view__ok", "view"), ("colour__q_built", "colour"), ("fade__n_no_prop", "fade"),
                       ("fade__n_nodes_missing", "fade"), ("fade__n_stray", "fade"), ("fade__ok", "fade"),
                       ("fade__n_eval_missing", "fade"), ("fade__n_eval_unread", "fade"), ("fade__dg_ok", "fade"),
                       ("fade__calibrated", "fade"),
                       ("fold__n_nodes_missing", "fold"), ("fold__stray", "fold"), ("fold__ok", "fold")):
        v = BL.verdict(_look_rep(**{path: 1 if not path.endswith("ok") and path not in ("colour__q_built",
                                                                                      "fade__calibrated") else 0}),
                       _FADED)
        assert v[part] is False, path
    na = BL.verdict(_look_rep(images__materials=0, uv__loops=0, graph__materials=0), {})
    assert na["images"] is None and na["uv"] is None and na["graph"] is None             # n/a, never a pass
    assert na["fade"] is None, "no written runs: the fade is n/a"
    assert na["fold"] is None, "no written fold node: the fold is n/a"
    assert BL.verdict({k: v for k, v in _look_rep().items() if k != "fold"}, _FADED)["fold"] is False, \
        "a report without the fold part is no proof"
    assert BL.verdict({k: v for k, v in _look_rep().items() if k != "fade"}, _FADED)["fade"] is False,         "a report without the fade part is no proof"
    assert BL.verdict({"error": "crashed"}, {}) == dict.fromkeys(BL.PARTS, False)


def test_the_gamma_cast_as_the_gate_reads_the_sidecar():
    def side(version, vram=0, none=0):
        p = {"version": version}
        if version == 2:
            p["look"] = {"faces": {"vram": vram, "none": none}}
        return {"props": p}
    assert BL.look_expected(side(2, vram=3)) | {} == {"look": True, "gamma": True, "view_transform": "Raw",
                                                       "fade": False, "fade_runs": {}}
    faded = side(2, vram=3)
    faded["props"]["look"]["fade"] = {"ff9_prop_00010_00__ff9_view_only": [[4, 1000], [6, 250]]}
    assert BL.look_expected(faded)["fade_runs"] == {"ff9_prop_00010_00__ff9_view_only": [[4, 1000], [6, 250]]}
    assert BL.look_expected(side(2, none=1))["gamma"] is True
    assert BL.look_expected(side(2))["view_transform"] == "Standard"                   # all grey (ef429)
    assert BL.look_expected(side(1))["gamma"] is False and BL.look_expected({})["look"] is False


def test_the_v1_check():
    img = {"ff9_creature_tex0": ["sRGB", False, [256, 256], "ab"]}
    mats = {"m": {"surface": "ShaderNodeBsdfPrincipled"}}
    old = {"view_transform": "Standard", "images": img, "materials": mats}
    assert BL.v1_verdict(dict(old), old) == (True, [])
    forced = dict(old, images={"ff9_creature_tex0": ["Non-Color", True, [256, 256], "ab"]})
    assert BL.v1_verdict(forced, old)[0] is False                                          # its control
    raw = dict(old, view_transform="Raw")
    assert BL.v1_verdict(dict(raw), raw)[0] is False, "Standard is the v1 check's own clause, not only 0.9.35's"
    assert BL.v1_verdict(dict(old, view_transform="Raw"), old)[0] is False
    assert BL.v1_verdict(dict(old, materials={"m": {"surface": "ShaderNodeEmission"}}), old)[0] is False
    assert BL.v1_verdict(dict(old, images={}), dict(old, images={}))[0] is False           # nothing to compare


# ================================================================ [S8] BLENDER-P's fade part
def _fade_rows(**over):
    """Blender's objects after Import Cast of a cast with THE FADE: a one-bone node (its own MESH), a two-bone node (an
    ARMATURE skinning one MESH child, named after the family mesh), a creature mesh -- each keyed as the add-on keys."""
    rows = {"ff9_prop_00010_00__ff9_view_only": {"type": "MESH", "parent": "ff9_cast_props", "look": True, "prop": 1.0,
                                                 "eval_prop": True,
                                                 "keys": [[4.0, 1.0, "CONSTANT"], [6.0, 0.25, "CONSTANT"]]},
            "ff9_prop_00020_00__ff9_view_only": {"type": "ARMATURE", "parent": "ff9_cast_props", "look": False,
                                                 "prop": None, "keys": None},
            "ff9_prop_00020": {"type": "MESH", "parent": "ff9_prop_00020_00__ff9_view_only", "look": True,
                               "prop": 0.5, "eval_prop": True, "keys": [[5.0, 0.5, "CONSTANT"]]},
            "ff9_cast_creature": {"type": "MESH", "parent": None, "look": False, "prop": None, "keys": None}}
    for name, kv in over.items():
        rows[name] = dict(rows.get(name) or {}, **kv)
    return rows


_RUNS = {"ff9_prop_00010_00__ff9_view_only": [[4, 1000], [6, 250]], "ff9_prop_00020_00__ff9_view_only": [[5, 500]]}


def _evals(rows, runs=_RUNS):
    """Each target's curve evaluated at its node's run frames, as CONSTANT keys evaluate."""
    out = {}
    for node, rr in runs.items():
        for t in BL.fade_targets(node, rows):
            keys = rows[t].get("keys") or []
            out[t] = [[f, next((v for kf, v, _i in reversed(keys) if kf <= f), keys[0][1] if keys else None)]
                      for f, _p in rr]
    return out


def _dg(rows, runs=_RUNS, frames=None):
    """Each target's VIEW-LAYER evaluated value at the sampled frames, as a tagged object's copy follows its keys."""
    frames = BL.fade_sample_frames(runs) if frames is None else frames
    out = {}
    for node in runs:
        for t in BL.fade_targets(node, rows):
            keys = rows[t].get("keys") or []
            out[t] = [[f, next((v for kf, v, _i in reversed(keys) if kf <= f), keys[0][1] if keys else None)]
                      for f in frames]
    return out


_CAL = {"untagged_missing": True, "tagged_present": True}


def _tally(rows, runs=_RUNS, evals=None, dg=None, cal=_CAL):
    return BL.fade_tally(rows, runs, _evals(rows, runs) if evals is None else evals,
                         dg_evals=_dg(rows, runs) if dg is None else dg, calibration=cal)


def test_the_fade_targets_are_the_rendering_mesh_objects_never_the_armature():
    rows = _fade_rows()
    assert BL.fade_targets("ff9_prop_00010_00__ff9_view_only", rows) == ["ff9_prop_00010_00__ff9_view_only"]
    assert BL.fade_targets("ff9_prop_00020_00__ff9_view_only", rows) == ["ff9_prop_00020"], "the skinned MESH child"
    assert BL.fade_targets("ff9_prop_99999_00__ff9_view_only", rows) == []
    dup = {k + ".001" if k.startswith("ff9_prop_00010") else k: v for k, v in rows.items()}
    assert BL.fade_targets("ff9_prop_00010_00__ff9_view_only", dup) == ["ff9_prop_00010_00__ff9_view_only.001"]


def test_the_fade_tally_holds_the_keyed_runs_and_fails_each_wrong_one():
    rows = _fade_rows()
    t = _tally(rows)
    assert (t["ok"], t["targets"], t["n_no_prop"], t["n_nodes_missing"], t["n_stray"], t["keys"]) == (2, 2, 0, 0, 0, 3)
    assert (t["dg_ok"], t["dg_targets"], t["n_eval_missing"], t["calibrated"]) == (2, 2, 0, True)
    pl = {"expect": {"fade_runs": _RUNS}}
    rep = dict(_look_rep(), fade=t)
    assert BL.verdict(rep, pl)["fade"] is True

    def fails(rows2, runs=_RUNS, why=None):
        tt = _tally(rows2, runs)
        assert BL.verdict(dict(_look_rep(), fade=tt), pl)["fade"] is False, tt
        return tt
    # a look object without the property (it would render black)
    assert fails(_fade_rows(**{"ff9_prop_00020": {"prop": None}}))["no_prop"] == ["ff9_prop_00020"]
    # the runs one key late / a value off / not CONSTANT / no curve
    fails(_fade_rows(**{"ff9_prop_00010_00__ff9_view_only": {"keys": [[5.0, 1.0, "CONSTANT"], [7.0, 0.25, "CONSTANT"]]}}))
    fails(_fade_rows(**{"ff9_prop_00020": {"keys": [[5.0, 0.4, "CONSTANT"]]}}))
    fails(_fade_rows(**{"ff9_prop_00020": {"keys": [[5.0, 0.5, "LINEAR"]]}}))
    fails(_fade_rows(**{"ff9_prop_00020": {"keys": None}}))
    # the control: the fade keyed on the ARMATURE -- its mesh child unkeyed, the armature a stray curve
    arm = fails(_fade_rows(**{"ff9_prop_00020": {"keys": None, "prop": 1.0},
                              "ff9_prop_00020_00__ff9_view_only": {"keys": [[5.0, 0.5, "CONSTANT"]]}}))
    assert arm["stray"] == ["ff9_prop_00020_00__ff9_view_only"]
    # a node whose object Blender did not make
    assert fails(rows, dict(_RUNS, ff9_prop_00030_00__ff9_view_only=[[2, 900]]))["n_nodes_missing"] == 1
    # an evaluation that disagrees with the keys
    tt = _tally(rows, evals=dict(_evals(rows), ff9_prop_00020=[[5, 1.0]]))
    assert tt["ok"] == 1 and BL.verdict(dict(_look_rep(), fade=tt), pl)["fade"] is False


def test_the_depsgraph_tag_the_view_layers_evaluated_copies_must_hold_the_fade():
    """THE DEPSGRAPH TAG (R5c review, a blocker): BLENDER-P's fade part read the ORIGINAL objects and ``fc.evaluate``,
    and BLENDER-R renders F12 on a fresh depsgraph -- so the defect the viewport showed (every look object's evaluated
    copy without ``ff9_fade``: black props in Material Preview and Rendered) passed both. The part now FAILS where the
    view layer's evaluated copy lacks the property, was not read, or evaluates off the runs at a sampled frame, and
    where the instrument's own calibration in the session did not see the defect and its cure."""
    rows = _fade_rows()
    pl = {"expect": {"fade_runs": _RUNS}}

    def verdict(t):
        return BL.verdict(dict(_look_rep(), fade=t), pl)["fade"]
    assert verdict(_tally(rows)) is True
    # the reviewer's measured case: every object holding the property, its evaluated copy without it, nothing keyed
    untagged = {n: dict(r, eval_prop=False) if r.get("prop") is not None else r for n, r in rows.items()}
    t = _tally(untagged, dg={n: [[f, None] for f, _v in v] for n, v in _dg(rows).items()})
    assert t["n_eval_missing"] == 2 and t["dg_ok"] == 0 and t["ok"] == 2 and verdict(t) is False, \
        "the originals and their curves are right: only the view layer's copies show the defect"
    assert verdict(_tally({n: dict(r, eval_prop=None) if r.get("prop") is not None else r
                           for n, r in rows.items()})) is False, "unread is no proof"
    off = _dg(rows)
    off["ff9_prop_00020"] = [[f, 0.0] for f, _v in off["ff9_prop_00020"]]
    assert verdict(_tally(rows, dg=off)) is False, "an evaluated copy holding a stale value"
    assert verdict(_tally(rows, dg={})) is False, "a target never evaluated"
    for cal in ({}, {"untagged_missing": False, "tagged_present": True}, {"untagged_missing": True,
                                                                          "tagged_present": False}):
        assert verdict(_tally(rows, cal=cal)) is False, cal
    assert BL.fade_sample_frames({"a": [[f, 1000] for f in range(100)]}, 4) == [0, 33, 66, 99]
    assert BL.fade_value_at([[4, 1000], [6, 250]], 3) == 1.0 and BL.fade_value_at([[4, 1000], [6, 250]], 7) == 0.25


# ---------------------------------------------------------------- [S9] the fold
_FOLD = {"ff9_prop_00010_00__ff9_view_only": {"targets": ["fold_q3", "fold_q5"],
                                              "keys": {"fold_q3": [[1, 0.0], [4, 1.0], [9, 1.0]],
                                                       "fold_q5": [[1, 1.0], [4, 1.0], [9, 0.0]]}}}


def _fold_rows(fold=_FOLD, **over):
    """What Blender made of ``fold``, faithfully: each target a shape key, its own curve's keys the written ones,
    CONSTANT; ``over`` node -> a replacement row."""
    rows = {n: {"targets": {t: {"block": True, "keys": [[float(f), float(v), "CONSTANT"] for f, v in spec["keys"][t]]}
                            for t in spec["targets"]}, "stray": []} for n, spec in fold.items()}
    rows.update(over)
    return rows


def test_the_fold_tally_holds_the_keyed_weights_and_fails_each_wrong_one():
    t = BL.fold_tally(_fold_rows(), _FOLD)
    assert (t["nodes"], t["targets"], t["ok"], t["keys"], t["n_nodes_missing"], t["stray"]) == (1, 2, 2, 6, 0, 0)
    node = next(iter(_FOLD))
    good = _fold_rows()[node]

    def with_target(**kw):
        r = copy.deepcopy(good)
        r["targets"]["fold_q3"].update(kw)
        return r
    late = [[2.0, 0.0, "CONSTANT"], [5.0, 1.0, "CONSTANT"]]
    for row, why in ((with_target(block=False), "no shape key"), (with_target(keys=None), "no key_blocks"),
                     (with_target(keys=late), "keys"),
                     (with_target(keys=[[f, v, "LINEAR"] for f, v, _i in good["targets"]["fold_q3"]["keys"]]),
                      "interpolation"),
                     (with_target(keys=[[f, 1.0 - v, i] for f, v, i in good["targets"]["fold_q3"]["keys"]]), "keys")):
        tt = BL.fold_tally({node: row}, _FOLD)
        assert tt["ok"] == 1 and any(why in str(b) for b in tt["bad"]), (why, tt["bad"])
    assert BL.fold_tally({node: None}, _FOLD)["n_nodes_missing"] == 1
    assert BL.fold_tally({node: dict(good, stray=["fold_q9"])}, _FOLD)["stray"] == 1
    assert ("fold_late", "fold") in BL.LOOK_CONTROLS and "fold" in BL.PARTS


def test_fade_late_moves_each_run_one_key():
    frames = [1, 2, 4, 7, 9]
    assert BL.fade_late({"a": [[1, 1000], [4, 500], [9, 0]], "b": [[7, 300]]}, frames) == \
        {"a": [[2, 1000], [7, 500]], "b": [[9, 300]]}
    assert ("fade_late", "fade") in BL.LOOK_CONTROLS and BL.SIDECAR_MUTATIONS == ("fade_late",)


def test_the_fade_late_mutation_writes_the_sidecar_beside_an_unchanged_glb(tmp_path):
    """``mutate(..., "fade_late")`` on BLENDER-R's synthetic cast (THE SKINNED PROP's two runs): the glb byte for byte,
    the sidecar's runs one key late -- still a sidecar the add-on's validator reads; a cast whose every node holds one
    run has no target."""
    import gate_props as GP
    from ff9mapkit.summons.view import manifest as MAN
    info = BR.write_cast(tmp_path / "c")
    out = BL.mutate(info["glb"], "fade_late", tmp_path / "m" / "fade_late.glb")
    assert out.read_bytes() == Path(info["glb"]).read_bytes()
    side = MAN.loads(out.with_name(out.stem + ".view.json").read_text(encoding="utf-8"))
    frames = GP.PropsWritten(info["glb"]).frames
    want = BL.fade_late(json.loads(Path(info["view"]).read_text(encoding="utf-8"))["props"]["look"]["fade"], frames)
    assert side["props"]["look"]["fade"] == want and want
    (runs,) = want.values()
    assert [f for f, _p in runs] == [frames[frames.index(info["frame_pre"]) + 1], frames[frames.index(info["frame"]) + 1]]
    one = json.loads(Path(info["view"]).read_text(encoding="utf-8"))
    one["props"]["look"]["fade"] = {n: r[:1] for n, r in one["props"]["look"]["fade"].items()}
    Path(info["view"]).write_text(json.dumps(one), encoding="utf-8")
    assert BL.mutate(info["glb"], "fade_late", tmp_path / "m2" / "fade_late.glb") is None


# ================================================================ BLENDER-R's truth
def test_the_filter_precision_rounds_the_sub_texel_weights():
    img = np.zeros((1, 4, 4))
    img[0, 1] = 1.0
    s = np.array([(1.0 + 0.5 + 0.3) / 4])                    # 0.3 of the way from texel 1 to texel 2
    assert BR.bilinear(img, s, np.array([0.5]), None)[0, 0] == pytest.approx(0.7)
    s = np.array([(1.0 + 0.5 + 0.3011) / 4])
    assert BR.bilinear(img, s, np.array([0.5]), 256)[0, 0] == pytest.approx(1 - 77 / 256)   # 0.3011 -> 77/256
    assert BR.bilinear(img, np.array([0.0]), np.array([0.5]))[0, 0] == 0.0              # EXTEND at the edge
    # the DEFAULT is THE FILTER PRECISION (the truth's every sample): 1/256 steps, never exact float weights
    assert BR.FILTER_STEPS == 256
    assert BR.bilinear(img, s, np.array([0.5]))[0, 0] == pytest.approx(1 - 77 / 256)


def test_each_class_is_memorias_equation():
    c, s, B = np.array([[0.5, 0.25, 1.0]]), 2.0, np.array([[0.25, 0.25, 0.25]])
    t = np.array([[0.8, 0.4, 0.2, 0.5]])
    F = t[:, :3] * np.clip(c * s, 0, 1)
    assert BR.shade("vram", "ADD", None, c, s, t, B, 0.0295)[0] == pytest.approx(B + F * 0.5)
    out, keep = BR.shade("vram", "OPA", None, c, s, t, B, 0.0295)
    assert keep.all() and out == pytest.approx(F * 0.5 + B * 0.5)
    out, keep = BR.shade("vram", "OPA", None, c, s, np.array([[0.8, 0.4, 0.2, 0.02]]), B, 0.0295)
    assert not keep.any() and out == pytest.approx(B)                                      # cut under the threshold
    assert BR.shade("none", "OPA", None, c, s, None, B, 0.0)[0] == pytest.approx(np.clip(c * s, 0, 1))
    assert BR.shade("none", "SUB", "first", c, s, None, B, 0.0)[0] == pytest.approx(B)
    assert BR.shade("none", "SUB", "after", c, s, None, B, 0.0)[0] == pytest.approx(B * (1 - np.clip(c * s, 0, 1)))
    assert BR.shade("none", "ADD", None, np.ones((1, 3)), 2.0, None, np.ones((1, 3)), 0.0)[0].max() == 1.0  # saturated


def test_interpolation_is_perspective_correct():
    tris = [[(0.0, 0.0, 1.0), (40.0, 0.0, 4.0), (0.0, 40.0, 1.0)]]
    rows, cols, lam, dist = BR.raster_tris(tris, 64, 64)[0]
    i = int(np.argmin(np.abs(cols - 19.5) + np.abs(rows - 0.5)))      # pixel (row 0, col 19): x 19.5, y 0.5
    l1 = 19.5 / 40.0                                                  # the screen weight of corner 1 on that edge
    w = np.array([(1 - l1 - 0.5 / 40) / 1.0, l1 / 4.0, (0.5 / 40) / 1.0])
    assert lam[i] == pytest.approx(w / w.sum(), abs=1e-9)
    assert dist[i] == pytest.approx(0.5)


def test_a_render_equal_to_the_truth_passes_and_a_perturbed_one_fails():
    tr = {"cell": {"rows": np.array([0, 0, 1]), "cols": np.array([0, 1, 1]), "truth": np.full((3, 3), 0.5),
                   "judged": np.array([True, True, False]), "straddle": 0}}
    img = np.zeros((2, 2, 4))
    img[..., :3] = 0.5
    assert BR.score(img, tr)["cell"]["over"] == 0
    img[0, 1, 0] += 0.003
    assert BR.score(img, tr)["cell"]["over"] == 1
    img[0, 1, 0] = 0.5
    img[1, 1, 0] = 0.9                                                 # a seam pixel: not judged
    assert BR.score(img, tr)["cell"]["over"] == 0
    assert BR.srgb_encode(np.array([0.0, 1.0, 0.0031308]))[1] == pytest.approx(1.0)


def test_the_page_holds_the_cells_texels():
    p = BR.page()
    assert tuple(p[3, 3]) == (0, 0, 0, 0) and tuple(p[0, 48]) == (0, 0, 0, 0) and tuple(p[0, 49])[:3] == BR.COL_RAMP
    u0, v0, w, h = BR.REGIONS["checker"]
    block = p[v0:v0 + h, u0:u0 + w, :3].astype(float)
    assert block.mean() == pytest.approx(124.0) and set(np.unique(block)) == {0.0, 248.0}
    assert (p[..., :3] % 8 == 0).all()                                # Memoria's codec: 5-bit << 3


# ================================================================ BLENDER-R: THE DEPTH LAW, THE DITHER, raster's vertex scale
def _scene(tmp_path, quads, order):
    """A BLENDER-R report / cast info / look payload of hand-placed quads, no Blender: ``quads`` (cell, group, spec,
    (x, y, w, h) on a 320 x 240 render -- the spec's plane rectangle -- z, uv corners or None); ``order`` the groups in
    the report's OBJECT order (one object, one mesh per group) -- which need not be their depth order."""
    quads = [(c, g, list(s[:7]) + [list(r)] + list(s[8:]), r, z, u) for c, g, s, r, z, u in quads]
    objs, meshes, nodes = {}, {}, {}
    for gi, g in enumerate(order):
        scr, polys, col, uv = [], [], [], []
        for cell, grp, spec, (x, y, w, h), z, uvc in quads:
            if grp != g:
                continue
            b = len(scr)
            scr += [[x, y, z], [x + w, y, z], [x, y + h, z], [x + w, y + h, z]]
            polys += [{"v": [b, b + 1, b + 2], "mat": "m"}, {"v": [b + 1, b + 3, b + 2], "mat": "m"}]
            col += [list(np.asarray(c, float) / 255.0) + [1.0] for c in spec[6]]
            uv += uvc or [[0.0, 0.0]] * 4
        objs["node_" + g] = {"parent": None, "screen": scr, "polys": polys}
        meshes[str(gi)] = {"col": col, "uv": uv}
        nodes["node_" + g] = str(gi)
    np.save(tmp_path / "page.npy", BR.page())
    rep = {"size": [320, 240], "q": list(np.arange(256) / 255.0), "objects": objs, "materials": {}}
    info = {"cells": {c: list(s) for c, _g, s, *_r in quads if c != "background"},
            "groups": {g: [c for c, gg, *_r in quads if gg == g and c != "background"] for g in order},
            "nodes": {g: "node_" + g for g in order}, "threshold": 0.0295, "col_intensity": 2}
    look = {"images": {"page": {"npy": str(tmp_path / "page.npy")}}, "meshes": meshes, "nodes": nodes}
    return rep, info, look


def _uv(u0, v0, u1, v1):
    return [[(u + 0.5) / 256, (v + 0.5) / 256] for u, v in ((u0, v0), (u1, v0), (u0, v1), (u1, v1))]


def _flat(kind, blend, alpha, rgb, judge="memoria"):
    return (kind, blend, alpha, None, None, None, [rgb] * 4, (0, 0, 0, 0), judge)


def _occlusion(tmp_path):
    bg = ("background", "cells", list(BR.BACKGROUND), (-40, -40, 400, 320), 30.0, None)
    far = ("far", "cells", _flat("none", "OPA", 128, (40, 200, 120)), (20, 20, 120, 80), 10.0, None)
    near = ("near", "front", _flat("none", "OPA", 128, (216, 64, 176)), (50, 40, 30, 30), 5.0, None)
    glow = ("glow", "front", _flat("none", "ADD", 127, (60, 30, 40)), (100, 40, 30, 30), 5.0, None)
    hid = ("hid", "front", _flat("none", "OPA", 128, (255, 0, 0), "hidden"), (200, 150, 30, 30), 40.0, None)
    shown = ("shown", "front", _flat("none", "OPA", 128, (0, 255, 0), "hidden"), (250, 150, 30, 30), 5.0, None)
    return _scene(tmp_path, [bg, far, near, glow, hid, shown], order=["front", "cells"])   # the nearer group FIRST


def test_the_truth_composites_far_to_near_and_each_pixel_is_its_nearest_cells(tmp_path):
    """THE DEPTH LAW in the truth: faces composited far to near whatever the report's object order; a pixel is judged
    in the nearest cell that drew it (the far cell gives up the occluder's pixels), never beside one another cell owns
    (OWN_SEAM); an ADD in front adds over the cell behind it; a face the background covers is never scored."""
    rep, info, look = _occlusion(tmp_path)
    tr = BR.truth(rep, info, look)
    assert set(tr) == {"far", "near", "glow"}, "a face judged hidden is no cell of the score, covered or not"
    far, near, glow = tr["far"], tr["near"], tr["glow"]
    px = {(int(r), int(c)) for r, c in zip(far["rows"], far["cols"])}
    assert not px & {(int(r), int(c)) for r, c in zip(near["rows"], near["cols"])}, "the occluder's pixels are its own"
    s_opa = 2.0 * 128 / 255
    assert near["truth"] == pytest.approx(np.tile(np.array([216, 64, 176]) / 255 * s_opa, (len(near["rows"]), 1)).clip(0, 1))
    fcol = np.clip(np.array([40, 200, 120]) / 255 * s_opa, 0, 1)
    gl = np.clip(np.array([60, 30, 40]) / 255 * (2.0 * 127 / 255), 0, 1)
    assert glow["truth"] == pytest.approx(np.tile(np.clip(fcol + gl, 0, 1), (len(glow["rows"]), 1)))
    i = int(np.flatnonzero((far["rows"] == 55) & (far["cols"] == 48))[0])     # 2 px left of the occluder's edge
    assert not far["judged"][i] and far["owned_seam"] > 0
    i = int(np.flatnonzero((far["rows"] == 55) & (far["cols"] == 44))[0])     # 6 px left: judged
    assert far["judged"][i]


def test_the_truth_carries_the_fade_and_a_hidden_backgrounds_world(tmp_path):
    """[S8] THE FADE in the truth: a cell's k multiplies its vertex scale (the recipe's clamp(Color x vscale x
    ff9_fade)) -- k 0.5 halves an unclamped untextured OPA and an ADD's added light, the default k is the cast's own at
    its fade key (``info["fade_k"]``), ``fade={}`` is k 1; on a key whose background is hidden, ``world`` lies behind."""
    bg = ("background", "cells", list(BR.BACKGROUND), (-40, -40, 400, 320), 30.0, None)
    opa = ("opa", "cells", _flat("none", "OPA", 128, (60, 90, 30)), (20, 20, 80, 60), 10.0, None)
    add = ("add", "cells", _flat("none", "ADD", 63, (200, 100, 50)), (150, 20, 80, 60), 10.0, None)
    rep, info, look = _scene(tmp_path, [bg, opa, add], order=["cells"])
    one = BR.truth(rep, info, look)
    half = BR.truth(rep, info, look, fade={"opa": 0.5, "add": 0.5})
    assert half["opa"]["truth"] == pytest.approx(one["opa"]["truth"] * 0.5)
    b = np.clip(np.array([BR.B_BYTE] * 3) / 255 * (2.0 * 128 / 255), 0, 1)
    assert half["add"]["truth"] - b == pytest.approx((one["add"]["truth"] - b) * 0.5)
    info["fade_k"] = {"opa": 0.5}
    assert BR.truth(rep, info, look)["opa"]["truth"] == pytest.approx(half["opa"]["truth"]), "the cast's own k"
    assert BR.truth(rep, info, look, fade={})["opa"]["truth"] == pytest.approx(one["opa"]["truth"])
    rep2, info2, look2 = _scene(tmp_path, [add], order=["cells"])                   # no background drawn
    assert np.isnan(BR.truth(rep2, info2, look2)["add"]["truth"]).all(), "never judged against nothing, silently"
    lone = BR.truth(rep2, info2, look2, world=0.0)["add"]["truth"]
    assert lone == pytest.approx(np.tile(np.array([200, 100, 50]) / 255 * (2.0 * 63 / 255), (len(lone), 1)))
    assert BR.SKIN_FADE == 500 and set(BR.SKIN_CELLS) == set(BR.SKIN) and "fade_armature" in BR.CONTROLS


def test_the_cover_marks_the_dithered_pixels(tmp_path):
    """A textured OPA cell's coverage is its kept texel alpha: strictly between 0 and 1 across THE CUTOUT RAMP's
    bilinear edge (THE DITHER's pixels), 1 on its opaque texels; an untextured cell never dithers."""
    bg = ("background", "cells", list(BR.BACKGROUND), (-40, -40, 400, 320), 30.0, None)
    ramp = ("ramp", "cells", list(BR.CELLS["ramp"]), (20, 20, 192, 96), 10.0, _uv(48, 0, 50, 2))
    flat = ("flat", "cells", _flat("none", "OPA", 128, (100, 100, 100)), (230, 20, 60, 60), 10.0, None)
    tr = BR.truth(*_scene(tmp_path, [bg, ramp, flat], order=["cells"]))
    cov, dz = tr["ramp"]["cover"], tr["ramp"]["dither"]
    assert dz.any() and (cov[dz] > 0).all() and (cov[dz] < 1).all()
    assert (cov[~dz] == 1).sum() > 0 and set(np.unique(cov[~dz])) <= {0.0, 1.0}
    assert not tr["flat"]["dither"].any()


def _dither_tr(n=40):
    rows, cols = np.zeros(n, int), np.arange(n)
    return {"cell": {"rows": rows, "cols": cols, "truth": np.full((n, 3), 0.5), "judged": np.ones(n, bool),
                     "dither": np.arange(n) < n // 2, "straddle": 0}}


def test_the_dithers_bars_are_pinned_on_their_measured_basis():
    """THE DITHER's bars are regression pins on EEVEE 5.1.1 at 64 samples: DITHER_BAR above the measured worst
    dithered pixel (the ramp's 0.0269) and no looser than 1.5x it; DITHER_BIAS_BAR above the measured worst channel
    mean (0.0004) and no looser than BAR; rendered at the samples and filter they were measured at."""
    assert 0.0269 < BR.DITHER_BAR <= 0.04 and 0.0004 < BR.DITHER_BIAS_BAR <= BR.BAR
    assert (BR.SAMPLES, BR.FILTER) == (64, 0.0)


def test_the_dithers_two_tiers():
    """The add-on's render: a dithered pixel within DITHER_BAR passes where the bar fails it, while their mean stays
    within DITHER_BIAS_BAR (noise, not a bias); THE EQUATION RENDER (dither=False) holds every pixel to BAR."""
    tr = _dither_tr()
    img = np.full((1, 40, 4), 0.5)
    noise = np.where(np.arange(20) % 2 == 0, 0.03, -0.03)
    img[0, :20, :3] += noise[:, None]
    got = BR.score(img, tr)["cell"]
    assert got["over"] == 0 and got["dither_px"] == 20 and got["dither_worst"] == pytest.approx(0.03)
    assert BR.score(img, tr, dither=False)["cell"]["over"] == 20
    img[0, 0, 0] = 0.5 + BR.DITHER_BAR + 0.005                         # one dithered pixel past THE DITHER's bar
    assert BR.score(img, tr)["cell"]["over"] >= 1
    img = np.full((1, 40, 4), 0.5)
    img[0, :20, 1] += 0.005                                            # every dithered pixel within the bar, biased
    got = BR.score(img, tr)["cell"]
    assert got["dither_over"] == 0 and got["dither_biased"] and got["over"] == 1
    img[0, 25, 0] += 0.003                                             # an undithered pixel holds BAR
    assert BR.score(img, tr)["cell"]["over"] == 2


def test_the_vertex_scale_is_rasters_never_the_written_one():
    """The truth's s: raster's COLOR_DATA[col_intensity] x a_eff / 255, a modulated textured prim's alpha doubled
    (``raster.Mesh.shade_alpha``), a raw or untextured one's kept; the written extras only compared, reported."""
    assert BR.vscale_of(("vram", "OPA", 128)) == pytest.approx(2.0)
    assert BR.vscale_of(("vram", "ADD", 127)) == pytest.approx(2.0 * 254 / 255)
    assert BR.vscale_of(("vram", "ADD", 127), raw=True) == pytest.approx(2.0 * 127 / 255)
    assert BR.vscale_of(("none", "ADD", 127)) == pytest.approx(2.0 * 127 / 255)
    assert BR.vscale_of(("none", "OPA", 128), 0) == pytest.approx(128 / 255)
    rep = {"materials": {"a": {"ff9_look": 1, "ff9_texture": "vram", "ff9_blend": "ADD", "ff9_alpha": 63,
                               "ff9_vscale": 2.0 * 126 / 255},
                         "b": {"ff9_look": 1, "ff9_texture": "none", "ff9_blend": "OPA", "ff9_alpha": 128,
                               "ff9_vscale": 1.0},
                         "grey": {"ff9_look": 1, "ff9_texture": "15bpp"}}}
    got = BR.vscale_written(rep)
    assert got["agree"] == 1 and [o[0] for o in got["off"]] == ["b"]


def test_the_occlusion_cells_sort_wrong_and_lie_in_front():
    """THE OCCLUSION CELLS' geometry, which their controls rest on: the occluders' prop has its origin AND its bounds'
    centre farther than the cells' prop's (an object sort draws it first, by either), its front faces nearer than the
    ``occluded`` cell and inside it, its evidence faces behind the background, and the glow over the occluded cell
    unsaturated (the float render is not clipped)."""
    assert BR.OCC_DEPTH < BR.DEPTH < BR.BG_DEPTH < BR.OCC_HIDDEN_DEPTH and BR.OCC_ORIGIN > BR.DEPTH
    assert (BR.OCC_DEPTH + BR.OCC_HIDDEN_DEPTH) / 2 > (BR.DEPTH + BR.BG_DEPTH) / 2
    x, y, w, h = BR.CELLS["occluded"][7]
    for name in BR.OCCLUSION_CELLS:
        ox, oy, ow, oh = BR.OCCLUDER[name][7]
        assert x < ox and ox + ow < x + w and y < oy and oy + oh < y + h, name
    assert BR.OCCLUDER["occluder"][:2] == ("vram", "OPA") and BR.OCCLUDER["glow"][:2] == ("none", "ADD")
    assert [n for n, s in BR.OCCLUDER.items() if s[8] == "hidden"] == [n for n in BR.OCCLUDER
                                                                       if n not in BR.OCCLUSION_CELLS]
    assert len(BR.OCCLUDER) == len(BR.OCCLUDER_DEPTHS) and len(BR.OCCLUDER) >= 3        # identification's E_MIN
    back = np.array(BR.COL_OBACK) / 255 * min(1.0, 128 / 255 * BR.vscale_of(BR.CELLS["occluded"]))
    glow = np.clip(np.array(BR.OCCLUDER["glow"][6][0]) / 255 * BR.vscale_of(BR.OCCLUDER["glow"]), 0, 1)
    assert (back + glow).max() < 1.0
    assert set(BR.CONTROLS) >= {"opa_blended", "opa_prepass", "exact_weights", "cut05"}


def test_the_synthetic_cast_places_all_three_props(tmp_path):
    """``write_cast``: the kit's writer places the cells', the skinned and the occluders' props (identification's
    evidence floor met by each), every look written; the cut-0.5 copy rewrites only textured OPA's ``ff9_alpha_cut``."""
    from ff9mapkit.models import _gltf_io
    info = BR.write_cast(tmp_path / "c")
    assert set(info["groups"]) == {"cells", "skin", "occluder"} and len(set(info["nodes"].values())) == 3
    assert info["groups"]["occluder"] == list(BR.OCCLUDER)
    g, _blob = _gltf_io.read_glb(Path(info["glb"]))
    mats = [m.get("extras") or {} for m in g["materials"]]
    assert any(m.get("ff9_blend") == "OPA" and m.get("ff9_texture") == "vram" for m in mats)
    cut = BR.write_cast(tmp_path / "x", alpha_cut=0.5)
    g2, _b = _gltf_io.read_glb(Path(cut["glb"]))
    for a, b in zip(mats, [m.get("extras") or {} for m in g2["materials"]]):
        if a.get("ff9_blend") == "OPA" and a.get("ff9_texture") == "vram":
            assert b["ff9_alpha_cut"] == 0.5
        else:
            assert a == b
    assert json.loads(Path(info["view"]).read_text(encoding="utf-8"))["view_transform"] == "Raw"
    # [S8] THE SKINNED PROP is drawn on the key before the cells' too, and its node alone carries THE FADE's runs,
    # keyed by its name as the document holds it
    side = json.loads(Path(info["view"]).read_text(encoding="utf-8"))["props"]
    skin = next(n for n in side["nodes"] if n.startswith(info["nodes"]["skin"]))
    assert side["look"]["fade"] == {skin: [[info["frame_pre"], 1000], [info["frame"], BR.SKIN_FADE]]}
    assert side["nodes"][skin]["draws"] == 2 and side["nodes"][skin]["bones"] == 2
    assert info["fade_k"] == {c: BR.SKIN_FADE / 1000 for c in BR.SKIN} and info["frame_pre"] < info["frame"]


# ================================================================ THE BUILD and the run's rules
def _view_gates():
    import view_gates
    return view_gates


def test_the_build_is_checked_against_the_source(tmp_path, monkeypatch):
    VG = _view_gates()
    src = tmp_path / "blender"
    pkg = src / "ff9mapkit_blender"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text('bl_info = {"version": (0, 9, 36)}\n', encoding="utf-8")
    (pkg / "blender_manifest.toml").write_text('version = "0.9.36"\n', encoding="utf-8")
    (pkg / "summon_ops.py").write_text("x = 1\n", encoding="utf-8")
    (src / "build_addon.py").write_text(
        "from pathlib import Path\nHERE = Path(__file__).resolve().parent\nPKG = HERE / 'ff9mapkit_blender'\n"
        "VERSION = '0.9.36'\nEXCLUDE_DIRS = {'__pycache__'}\n", encoding="utf-8")
    monkeypatch.setattr(VG, "ADDON_SRC", src)
    monkeypatch.setattr(VG, "ADDON_DIR", src)
    assert VG.use_built_addon(tmp_path / "w")[0] is None                                # no zip: missing

    def zip_it():
        (src / "dist").mkdir(exist_ok=True)
        with zipfile.ZipFile(src / "dist" / "ff9mapkit_blender-0.9.36.zip", "w") as z:
            for p in sorted(pkg.rglob("*")):
                z.write(p, arcname=p.relative_to(pkg).as_posix())
    zip_it()
    got, ver = VG.use_built_addon(tmp_path / "w")
    assert got == tmp_path / "w" / "addon" and ver == "0.9.36" and VG.ADDON_DIR == got
    assert (got / "ff9mapkit_blender" / "summon_ops.py").read_text() == "x = 1\n"
    assert VG._addon_ok({"addon": {"version": [0, 9, 36], "file": str(got / "ff9mapkit_blender" / "__init__.py")}})
    assert not VG._addon_ok({"addon": {"version": [0, 9, 36], "file": str(pkg / "__init__.py")}})  # the source tree
    assert not VG._addon_ok({"addon": {"version": [0, 9, 35], "file": str(got / "ff9mapkit_blender" / "__init__.py")}})
    (pkg / "summon_ops.py").write_text("x = 2\n", encoding="utf-8")                     # edited after the build
    got, why = VG.use_built_addon(tmp_path / "w2")
    assert got is None and "stale" in why
    zip_it()
    (pkg / "new.py").write_text("", encoding="utf-8")                                     # a file the zip lacks
    assert VG.use_built_addon(tmp_path / "w3")[0] is None


def _row(look):
    return (227, {"blender": {"verdict": {"look_" + k: v for k, v in look.items()}}}, True)


def test_the_runs_rules_for_blender_ps_look(capsys):
    VG = _view_gates()
    every = dict.fromkeys(BL.PARTS, True)
    recs = [{"ef": 227, "kind": k, "part": "look_" + p, "failed": ["look_" + p], "caught": True}
            for k, p in BL.LOOK_CONTROLS]
    v1 = {"ef": 227, "ran": True, "held": True, "control_failed": True, "why": []}
    assert VG._look_blender_run([_row(every)], recs, set(), v1, BL) == (True, False)
    # a part n/a on every effect: n/a; scored on another effect: fine
    assert VG._look_blender_run([_row(dict(every, images=None))], recs, set(), v1, BL) == (True, True)
    assert VG._look_blender_run([_row(dict(every, images=None)), _row(every)], recs, set(), v1, BL) == (True, False)
    # a control that passed fails the run; one that never ran is n/a
    assert VG._look_blender_run([_row(every)], [dict(recs[0], caught=False)] + recs[1:], set(), v1, BL)[0] is False
    assert VG._look_blender_run([_row(every)], recs[1:], set(), v1, BL) == (True, True)
    # THE v1 CHECK: not holding, or its forced-Non-Color control passing, fails; never run is n/a
    assert VG._look_blender_run([_row(every)], recs, set(), dict(v1, held=False), BL)[0] is False
    assert VG._look_blender_run([_row(every)], recs, set(), dict(v1, control_failed=False), BL)[0] is False
    assert VG._look_blender_run([_row(every)], recs, set(), None, BL) == (True, True)
    assert "THE v1 CHECK" in capsys.readouterr().out


def test_the_v1_controls_build_forces_non_color(tmp_path, monkeypatch):
    VG = _view_gates()
    built = tmp_path / "addon"
    (built / "ff9mapkit_blender").mkdir(parents=True)
    so = (_REPO / "ff9mapkit" / "blender" / "ff9mapkit_blender" / "summon_ops.py").read_text(encoding="utf-8")
    (built / "ff9mapkit_blender" / "summon_ops.py").write_text(so, encoding="utf-8")
    monkeypatch.setattr(VG, "ADDON_DIR", built)
    forced = VG._addon_forced(tmp_path / "w")
    text = (forced / "ff9mapkit_blender" / "summon_ops.py").read_text(encoding="utf-8")
    assert VG.V1_FORCE[0] not in text and VG.V1_FORCE[1] in text                         # the gamma guard removed
    assert so.count(VG.V1_FORCE[0]) == 1                                                  # the add-on's own guard

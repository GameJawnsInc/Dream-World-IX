"""R5c S6 -- BLENDER-P's look parts, THE v1 CHECK and BLENDER-R, bpy-free: the gate's own graph-kind table read off
hand-written node graphs (each kind, and each broken premise caught), the tallies (uv with v -> 1 - v, colour against
Q, pixels bottom-up), the n/a rules, THE GAMMA CAST as the gate reads a sidecar, the v1 verdict, BLENDER-R's truth
(bilinear at THE FILTER PRECISION, each class's equation, perspective-correct interpolation, a render equal to the truth
passing and a perturbed one failing), THE BUILD's staleness check, and the run's rules. Synthetic only: no game byte, no
Blender (Blender runs in ``view_gates.py g5``)."""
from __future__ import annotations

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
        d["method"] = method or ("BLENDED" if textured else "DITHERED")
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
    elif name == "dithered":
        d["method"] = "DITHERED"
    elif name == "untextured":
        d["links"] = [lk for lk in d["links"] if lk[0] != "texel"]
        _link(d, "vfac", "Result_Color", "emission", "Color")
    elif name == "fade":
        d = graph("opa", True, fade=True)
    elif name == "cleared":                                   # nodes.clear(): the importer's BSDF gone
        del d["nodes"]["Principled BSDF"]
    elif name == "vertex_colour_gone":
        d["links"] = [lk for lk in d["links"] if lk[0] != "Color Attribute"]
    return d


@pytest.mark.parametrize("name", ["vscale", "no_clamp", "cut_half", "no_cut", "shaders_swapped", "emission_2",
                                  "dithered", "untextured", "fade", "cleared", "vertex_colour_gone"])
def test_each_broken_premise_fails_the_graph_part(name):
    assert BL.graph_ok(BL.graph_kind(_broken(name)), BL.expect(_ex()), "MASK") != [], name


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
           "view": {"ok": True}}
    for path, v in over.items():
        sec, key = path.split("__")
        rep[sec] = dict(rep[sec], **{key: v})
    return rep


def test_the_verdict_and_its_n_a():
    assert BL.verdict(_look_rep(), {}) == dict.fromkeys(BL.PARTS, True)
    for path, part in (("images__ok", "images"), ("uv__off", "uv"), ("colour__off", "colour"),
                       ("colour__meshes_missing", "colour"), ("cull__unmatched", "cull"), ("graph__ok", "graph"),
                       ("view__ok", "view"), ("colour__q_built", "colour")):
        v = BL.verdict(_look_rep(**{path: 1 if not path.endswith("ok") and path != "colour__q_built" else 0}), {})
        assert v[part] is False, path
    na = BL.verdict(_look_rep(images__materials=0, uv__loops=0, graph__materials=0), {})
    assert na["images"] is None and na["uv"] is None and na["graph"] is None             # n/a, never a pass
    assert BL.verdict({"error": "crashed"}, {}) == dict.fromkeys(BL.PARTS, False)


def test_the_gamma_cast_as_the_gate_reads_the_sidecar():
    def side(version, vram=0, none=0):
        p = {"version": version}
        if version == 2:
            p["look"] = {"faces": {"vram": vram, "none": none}}
        return {"props": p}
    assert BL.look_expected(side(2, vram=3)) | {} == {"look": True, "gamma": True, "view_transform": "Raw",
                                                       "fade": False}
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
    assert BL.v1_verdict(dict(old, view_transform="Raw"), old)[0] is False
    assert BL.v1_verdict(dict(old, materials={"m": {"surface": "ShaderNodeEmission"}}), old)[0] is False
    assert BL.v1_verdict(dict(old, images={}), dict(old, images={}))[0] is False           # nothing to compare


# ================================================================ BLENDER-R's truth
def test_the_filter_precision_rounds_the_sub_texel_weights():
    img = np.zeros((1, 4, 4))
    img[0, 1] = 1.0
    s = np.array([(1.0 + 0.5 + 0.3) / 4])                    # 0.3 of the way from texel 1 to texel 2
    assert BR.bilinear(img, s, np.array([0.5]), None)[0, 0] == pytest.approx(0.7)
    s = np.array([(1.0 + 0.5 + 0.3011) / 4])
    assert BR.bilinear(img, s, np.array([0.5]), 256)[0, 0] == pytest.approx(1 - 77 / 256)   # 0.3011 -> 77/256
    assert BR.bilinear(img, np.array([0.0]), np.array([0.5]))[0, 0] == 0.0              # EXTEND at the edge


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

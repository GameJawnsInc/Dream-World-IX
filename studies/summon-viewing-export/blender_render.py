r"""R5c S6 -- BLENDER-R: does Import Cast 0.9.36's rebuilt shading RENDER Memoria's equations? A synthetic cast (no
game byte), written by the KIT's own writer -- ``props.place`` on a synthetic capture (the CI's GEOM builders), a
hand-built ``look.LookPlan`` through ``look.PropLook`` and ``props.attach`` -- imported through the BUILT add-on,
rendered by EEVEE (F12) to float EXR (``blender_render_run.py``, in Blender) and judged here, pixel by pixel, against
the TRUTH: Memoria's equations from raster's constants (raster.py:985-986, 1043-1080) on Q(COLOR_0) -- Blender's own
storage of each written byte (THE Q TABLE, built in the same session) -- interpolated perspective-correct over each
written triangle as Blender rasterises it, the page sampled bilinearly at the written TEXCOORD_0 (EXTEND) with the
GPU's sub-texel weight precision (THE FILTER PRECISION, measured: 1/256 steps).

THE CELLS (one face each, every one MAGNIFIED -- at least 8 px per texel -- unless named): textured OPA with one
0x0000 texel (the cutout); textured ADD127, ADD63, ADD31; untextured ADD127; untextured OPA with COLOR_0 byte 217
(Blender's worst quantisation); SUB drawn first (hidden: the background) and SUB drawn after (the stand-in B(1 - F));
THE CUTOUT RAMP (textured OPA magnified >= 32x across the edge between a 0x0000 texel and an opaque one: bilinear
alpha 0 -> 1 crossing 0.0295 and 0.05 well inside (0, 0.5)); THE KNEE QUAD (gouraud, one corner channel 255 and the
opposite 32, vscale 2); THE MINIFIED CELL (a 1-texel checker at >= 8 texels per pixel); THE SKINNED PROP (two bones:
Blender makes its node an armature -- its look judged; [S8] drawn on the key before too, its fade run [[that key,
1000], [the cells' key, SKIN_FADE]] keyed by the add-on on the MESH object the armature skins); THE OCCLUSION CELLS (a prop of its
own -- a third family -- whose object origin and bounding box both sit FARTHER than the cells' prop's, so an object
sort draws it first, while its two front faces lie IN FRONT of the ``occluded`` textured OPA cell of the cells' prop:
the ``occluder``, textured OPA, which only a depth buffer shows in front, as Memoria's depth-writing opaque pass does;
and the ``glow``, untextured ADD127, which only an opaque pass drawn BEFORE every blend leaves lit, as Memoria draws
its OPA pass first and tests each ADD against its depth; its two other faces, which identification needs, sit behind
the background); and an opaque background quad of known colour B behind them all.

THE TRUTH per class (c the interpolated Q(COLOR_0), s the vertex scale -- raster's COLOR_DATA[col_intensity] x the
prim's a_eff / 255 (``raster.Mesh.shade_alpha``), computed here from each cell's class, never read from the written
extras -- t / a the texel and its alpha, B what lies behind): F = t x clip(c s) (untextured: clip(c s)); OPA textured
F a + B (1 - a) where a >= the cut, else B; OPA untextured F; ADD B + F a; SUB first B; SUB after B (1 - F) (the
stand-in's equation, labelled). The faces are composited far to near, each over what the nearer-drawn ones left (the
depth test's order): a pixel is judged in the nearest cell that drew it. Two cells are judged against the VIEWER's own
truth, each its disclosed difference from Memoria: THE KNEE QUAD (clamp AFTER interpolating) and THE MINIFIED CELL
(Blender's mip average of the checker).

THE BAR: every non-seam pixel (centre at least ``SEAM`` px from every written edge, and ``OWN_SEAM`` px from a pixel
another cell owns) of every magnified cell within ``BAR`` -- the ramp included but for the pixels whose footprint
straddles the truth's cut contour; the knee quad and the minified cell within ``BAR`` of their viewer truth. It claims
nothing about minified pixels against Memoria. THE DEPTH LAW makes textured OPA DITHERED (the add-on: EEVEE's
deferred pass, the only one that keeps a depth buffer AND runs before every blended surface, draws both occlusion
cells right), and EEVEE dithers a FRACTIONAL coverage (a texel alpha strictly between the cut and 1: a cutout edge's
bilinear alpha) rather than blending it -- THE DITHER, a disclosed viewer difference. So the add-on's own render is
judged in two tiers: every pixel at ``BAR`` but the dithered ones, each held to the measured ``DITHER_BAR`` and their
mean signed error, per channel, to ``DITHER_BIAS_BAR`` (noise around Memoria's blend, not a bias). THE EQUATION
RENDER -- the same scene with the textured OPA materials switched to BLENDED, the same graph sorted per object --
holds the dithered pixels to ``BAR`` too (the graph IS Memoria's alpha-over), every cell but THE OCCLUSION CELLS,
which it must FAIL.

THE CONTROLS (each must FAIL): the Standard view with sRGB images (judged as displayed); the recipe without vscale;
SUB through a negative emission (judged against Memoria's B - F: EEVEE clamps it); the truth WITHOUT Q at byte 217;
``ff9_alpha_cut`` written 0.5 (the MASK cutoff: the ramp's edge moves ~15 px); the knee quad against MEMORIA's
per-vertex clip (must differ by > 16/255 at its centroid); the minified cell against raster's plain bilinear sample
(must differ); the ramp against exact float filter weights on THE EQUATION RENDER (THE FILTER PRECISION is needed);
textured OPA BLENDED (THE EQUATION RENDER: the occluder drawn under the cell behind it); textured OPA BLENDED with the
transparent depth prepass (``use_transparency_overlap`` off: exact at fractional alpha AND the occluder in front, but
still sorted per object -- the glow painted over by the opaque cell sorted after it); [S8] THE SKINNED PROP's fade keyed on
its ARMATURE (the add-on's targets swapped for the node's own object: a property no shader reads -- its cells stay
unfaded).

[S8] THE FADE: the skinned prop's truth carries k = SKIN_FADE / 1000 on the cells' key (the faithful render) and k = 1
on the key before (the ``pre`` render, the only prop drawn there, over the scene's black world): both at BAR.
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import numpy as np

#: the bar (the design's) and the seam margin (px from a written edge)
BAR = 2e-3
SEAM = 1.5
#: the ownership seam: a pixel this close (Chebyshev, px) to one another non-background cell owns is not judged
OWN_SEAM = 2
#: THE DITHER's bars, a regression pin on EEVEE 5.1.1 at SAMPLES (64) and FILTER (0), this machine's GPU: a dithered pixel
#: (textured OPA, fractional coverage) of the add-on's own render within DITHER_BAR of Memoria's alpha-over, and the
#: dithered pixels' mean signed error within DITHER_BIAS_BAR on every channel. Measured (S6 review, the ramp / the
#: cutout): worst 0.0269 / 0.0231, p99 0.0162 / 0.0140, worst channel mean 0.0004 / 0.0004 -- deterministic run to
#: run. EEVEE's dither does NOT settle with samples: worst 0.089 / 0.069 at 16 samples, 0.025 / 0.024 at 256 (mean
#: 0.0023 / 0.0046), 0.072 / 0.075 at 1024 (mean 0.021 / 0.033); every non-dithered pixel stays at BAR at each count
DITHER_BAR = 0.04
DITHER_BIAS_BAR = 2e-3
#: the render: the cast's 320 x 240 plane at this percentage (every magnified cell >= 8 px per texel)
PERCENT = 400
#: EEVEE's samples and reconstruction filter (px) for the F12 render
SAMPLES = 64
FILTER = 0.0
#: the depth (native units) the cells sit at, the background behind them, and the row (camera) they are drawn on
DEPTH, BG_DEPTH, ROW = 1500, 2200, 1
#: the one page, an 8bpp tpage at x 512 (mode 1), its CLUT at row 480
TPAGE, CLUT = (1 << 7) | 8, 480 << 6
WHITE, BLACK = (248, 248, 248, 255), (0, 0, 0, 255)
#: the page's regions: name -> (u0, v0, w, h)
REGIONS = {"cutout": (0, 0, 8, 8), "add": (16, 0, 8, 8), "sub": (32, 0, 8, 8), "ramp": (48, 0, 3, 3),
           "knee": (64, 0, 8, 8), "skin": (80, 0, 8, 8), "occl_back": (96, 0, 8, 8), "occl_front": (112, 0, 8, 8),
           "checker": (0, 128, 256, 128)}
COL_CUT, COL_ADD, COL_SUB, COL_RAMP, COL_SKIN = (200, 120, 40), (120, 160, 80), (64, 128, 192), (232, 160, 80), \
    (96, 176, 216)
COL_OBACK, COL_OFRONT = (40, 200, 120), (216, 64, 176)
#: the vertex scale's colour intensity (raster's COLOR_DATA index: 2.0), the synthetic effect's
COL_INTENSITY = 2
#: the cells: name -> (kind, blend, alpha, sub, region / None, uv box (u0, v0, u1, v1) / None, stored colours per
#: corner, (x, y, w, h) on the 320 x 240 plane, judged against: "memoria" | "viewer")
B_BYTE = 64
CELLS = {
    "opa_cutout": ("vram", "OPA", 128, None, "cutout", (0, 0, 7, 7), [(128, 128, 128)] * 4, (14, 16, 64, 52), "memoria"),
    "add127": ("vram", "ADD", 127, None, "add", (16, 0, 23, 7), [(100, 100, 100)] * 4, (90, 16, 64, 52), "memoria"),
    "add63": ("vram", "ADD", 63, None, "add", (16, 0, 23, 7), [(100, 100, 100)] * 4, (166, 16, 64, 52), "memoria"),
    "add31": ("vram", "ADD", 31, None, "add", (16, 0, 23, 7), [(100, 100, 100)] * 4, (242, 16, 64, 52), "memoria"),
    "add127_untex": ("none", "ADD", 127, None, None, None, [(90, 150, 60)] * 4, (14, 80, 64, 52), "memoria"),
    "opa_untex_217": ("none", "OPA", 128, None, None, None, [(217, 217, 100)] * 4, (90, 80, 64, 52), "memoria"),
    "sub_first": ("none", "SUB", 127, "first", None, None, [(120, 120, 120)] * 4, (166, 80, 64, 52), "memoria"),
    "sub_after": ("vram", "SUB", 127, "after", "sub", (32, 0, 39, 7), [(100, 100, 100)] * 4, (242, 80, 64, 52),
                  "memoria"),
    "ramp": ("vram", "OPA", 128, None, "ramp", (48, 0, 50, 2), [(128, 128, 128)] * 4, (14, 146, 24, 52), "memoria"),
    "knee": ("vram", "OPA", 128, None, "knee", (64, 0, 71, 7), [(144, 144, 144), (255, 255, 255), (32, 32, 32),
                                                                (144, 144, 144)], (54, 146, 64, 52), "viewer"),
    "minified": ("vram", "OPA", 128, None, "checker", (0, 128, 255, 255), [(128, 128, 128)] * 4, (134, 150, 7, 4),
                 "viewer"),
    "occluded": ("vram", "OPA", 128, None, "occl_back", (96, 0, 103, 7), [(128, 128, 128)] * 4, (14, 202, 140, 34),
                 "memoria"),
}
#: THE OCCLUSION CELLS: a third family (a prop of its own) whose node origin sits at OCC_ORIGIN, farther than the
#: cells' (DEPTH), with its two front faces at OCC_DEPTH over the ``occluded`` cell -- the textured OPA ``occluder``
#: and the untextured ADD127 ``glow`` -- and its two evidence faces at OCC_HIDDEN_DEPTH behind the background (its
#: bounding box's centre farther than the cells' prop's too); judged "hidden": never scored (the background covers them)
OCC_DEPTH, OCC_ORIGIN, OCC_HIDDEN_DEPTH = 1000, 3600, 4200
OCCLUDER = {"occluder": ("vram", "OPA", 128, None, "occl_front", (112, 0, 119, 7), [(128, 128, 128)] * 4,
                         (44, 208, 60, 22), "memoria"),
            "glow": ("none", "ADD", 127, None, None, None, [(60, 30, 40)] * 4, (112, 208, 36, 22), "memoria"),
            "occluder_hidden_a": ("vram", "OPA", 128, None, "occl_front", (112, 0, 119, 7), [(128, 128, 128)] * 4,
                                  (200, 205, 30, 25), "hidden"),
            "occluder_hidden_b": ("vram", "OPA", 128, None, "occl_front", (112, 0, 119, 7), [(128, 128, 128)] * 4,
                                  (240, 205, 30, 25), "hidden")}
OCCLUDER_DEPTHS = (OCC_DEPTH, OCC_DEPTH, OCC_HIDDEN_DEPTH, OCC_HIDDEN_DEPTH)
#: THE SKINNED PROP: two quads per bone (identification needs evidence >= 3) -- bone 0 textured OPA, bone 1
#: untextured ADD63; each bone's quads in its own rectangle of the plane (bone-local from its top-left)
SKIN = {"skin_b0_a": ("vram", "OPA", 128, None, "skin", (80, 0, 87, 7), [(128, 128, 128)] * 4, (166, 146, 26, 40),
                      "memoria"),
        "skin_b0_b": ("vram", "OPA", 128, None, "skin", (80, 0, 87, 7), [(110, 140, 128)] * 4, (196, 146, 26, 40),
                      "memoria"),
        "skin_b1_a": ("none", "ADD", 63, None, None, None, [(200, 90, 150)] * 4, (238, 146, 26, 40), "memoria"),
        "skin_b1_b": ("none", "ADD", 63, None, None, None, [(90, 200, 150)] * 4, (268, 146, 26, 40), "memoria")}
#: each skin face's bone, and each bone's origin on the plane
SKIN_BONE = (0, 0, 1, 1)
SKIN_ORIGIN = ((166, 146), (238, 146))
#: [S8] THE SKINNED PROP's fade: drawn on the key before ROW too (the same rectangles, fronto under that key's camera),
#: its node's runs [[that key, 1000], [ROW's key, SKIN_FADE]] -- the add-on keys them on the MESH object its armature
#: skins (THE FADE LAW's target), so the truth carries k = SKIN_FADE / 1000 on ROW's key and 1 on the key before
SKIN_FADE = 500
#: the skin's cells (THE FADE's must-fail control keys the fade on the ARMATURE: they stay unfaded)
SKIN_CELLS = tuple(SKIN)
#: the background: one face of the cells' GEOM, behind them all, over the whole plane
BACKGROUND = ("none", "OPA", 128, None, None, None, [(B_BYTE, B_BYTE, B_BYTE)] * 4, (-40, -40, 400, 320), "memoria")


# ================================================================ the page
def page() -> np.ndarray:
    """The one page (256 x 256 RGBA, Memoria's codec: 5-bit << 3; 0x0000 -> alpha 0)."""
    p = np.zeros((256, 256, 4), np.uint8)
    p[...] = (40, 40, 40, 255)

    def fill(name, rgb):
        u0, v0, w, h = REGIONS[name]
        p[v0:v0 + h, u0:u0 + w] = tuple(rgb) + (255,)
    fill("cutout", COL_CUT)
    p[3, 3] = (0, 0, 0, 0)                                       # the cutout's one 0x0000 texel
    fill("add", COL_ADD)
    fill("sub", COL_SUB)
    fill("ramp", COL_RAMP)
    p[0:3, 48] = (0, 0, 0, 0)                                    # the ramp's 0x0000 column
    fill("knee", WHITE[:3])
    fill("skin", COL_SKIN)
    fill("occl_back", COL_OBACK)
    fill("occl_front", COL_OFRONT)
    u0, v0, w, h = REGIONS["checker"]
    yy, xx = np.mgrid[v0:v0 + h, u0:u0 + w]
    p[v0:v0 + h, u0:u0 + w] = np.where(((xx + yy) % 2 == 0)[..., None], np.array(WHITE, np.uint8),
                                       np.array(BLACK, np.uint8))
    return p


# ================================================================ the synthetic cast (the KIT's writer)
def _quad(x, y, w, h, scale):
    """A plane rectangle (320 x 240 px) as local GEOM vertices at the cells' depth (Z-order corners)."""
    x0, y0 = round((x - 160) * scale), round((y - 120) * scale)
    x1, y1 = round((x + w - 160) * scale), round((y + h - 120) * scale)
    return [(x0, y0, 0), (x1, y0, 0), (x0, y1, 0), (x1, y1, 0)]


def _fronto(cam, depth):
    """The draw matrix putting local (x, y, 0) at view (x, y, depth) under ``cam``: R^T, and R^T (pc - t)."""
    m = cam["M"]
    r9 = [m[3 * k + j] for j in range(3) for k in range(3)]
    d = [(0, 0, depth)[i] - m[9 + i] for i in range(3)]
    t3 = [round(sum(m[3 * k + j] * d[k] for k in range(3)) / 4096) for j in range(3)]
    return r9, t3


def write_cast(work: Path, *, alpha_cut: float | None = None) -> dict:
    """The synthetic cast -> {"glb", "view", "frame", "cells"}. ``alpha_cut``: every textured OPA material's
    ``ff9_alpha_cut`` rewritten (the cut-0.5 control) after the kit wrote it."""
    import functools

    from ff9mapkit.models import _gltf_io
    from ff9mapkit.summons.view import camera as CAM
    from ff9mapkit.summons.view import glb as GLB
    from ff9mapkit.summons.view import look as L
    from ff9mapkit.summons.view import manifest as MAN
    from ff9mapkit.summons.view import props as P
    from tests import _props_synth as PS
    from tests import test_summon_view_props_identify as TI
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    cam = TI.CAMS[ROW]
    scale = DEPTH / cam["H"]
    bg_scale = BG_DEPTH / cam["H"]
    cells = list(CELLS.items()) + [("background", BACKGROUND)]
    cverts, cfaces = [], []
    for k, (n, spec) in enumerate(cells):
        if n == "background":                                    # deeper: at BG_DEPTH under the cells' matrix
            cverts += [(x, y, BG_DEPTH - DEPTH) for x, y, _z in _quad(*spec[7], bg_scale)]
        else:
            cverts += _quad(*spec[7], scale)
        cfaces.append(("FT4", tuple(range(4 * k, 4 * k + 4)), True))
    sk = list(SKIN.items())
    sverts = []
    for (_n, spec), bone in zip(sk, SKIN_BONE):                  # bone-local: from the bone's origin on the plane
        ox, oy = SKIN_ORIGIN[bone]
        x, y, w_, h_ = spec[7]
        sverts += [(round((px - ox) * scale), round((py - oy) * scale), 0)
                   for px, py in ((x, y), (x + w_, y), (x, y + h_), (x + w_, y + h_))]
    sfaces = [("FT4", tuple(range(4 * k, 4 * k + 4)), True) for k in range(len(sk))]
    occ = list(OCCLUDER.items())
    overts = []
    for (_n, spec), d in zip(occ, OCCLUDER_DEPTHS):              # node-local: the origin at OCC_ORIGIN
        overts += [(x, y, d - OCC_ORIGIN) for x, y, _z in _quad(*spec[7], d / cam["H"])]
    ofaces = [("FT4", tuple(range(4 * k, 4 * k + 4)), True) for k in range(len(occ))]
    w = TI.World([(cverts, cfaces), (sverts, sfaces, [8, 8]), (overts, ofaces)], bones={1: 2})
    r9, t_cells = _fronto(cam, DEPTH)
    _r9, t_occ = _fronto(cam, OCC_ORIGIN)

    def skin_block(c):
        """THE SKINNED PROP's two bone matrices fronto under camera ``c``: each bone's origin on the plane."""
        cr9, _t = _fronto(c, DEPTH)
        m = c["M"]
        out = []
        for ox, oy in SKIN_ORIGIN:
            pc = ((ox - 160) * scale, (oy - 120) * scale, DEPTH)
            d = [pc[i] - m[9 + i] for i in range(3)]
            out.append((tuple(cr9), tuple(round(sum(m[3 * k + j] * d[k] for k in range(3)) / 4096) for j in range(3))))
        return out
    block = skin_block(cam)
    block_pre = skin_block(TI.CAMS[ROW - 1])
    layout = {ROW: [{"gap": PS.SEPARATOR}, {"matrix": TI.M(t_cells, r9), "slots": [(1, 0)]},
                    {"packets": w.packets(0, row=ROW, r9=r9, t=t_cells)},
                    {"gap": PS.SEPARATOR}, {"block": block, "at": 0, "slots": [(2, 1)]},
                    {"packets": w.packets(1, row=ROW, block=block, bones=[0] * 8 + [1] * 8)},
                    {"gap": PS.SEPARATOR}, {"matrix": TI.M(t_occ, r9), "slots": [(3, 2)]},
                    {"packets": w.packets(2, row=ROW, r9=r9, t=t_occ)}],
              # [S8] THE SKINNED PROP on the key before too: its fade's unfaded key
              ROW - 1: [{"gap": PS.SEPARATOR}, {"block": block_pre, "at": 0, "slots": [(2, 1)]},
                        {"packets": w.packets(1, row=ROW - 1, block=block_pre, bones=[0] * 8 + [1] * 8)}]}
    cap = w.cast(layout)
    keys = CAM.camera_track(cap.camera)[0]
    frames = [k.frame for k in keys]
    pl = P.place(cap)
    trs = P.tracks(pl, frames)
    idx = P.family_index(pl.families)
    groups = ("cells", "skin", "occluder")
    fam_of = {g: idx.get((w.bases[g], False)) for g in range(len(groups))}
    placed = {t.family for t in trs}
    if None in fam_of.values() or set(fam_of.values()) - placed:
        raise RuntimeError("the synthetic world did not place every family: draws %s, unidentified %s"
                           % ([(d.row, d.family) for d in pl.draws], pl.counts["unidentified"]))
    looks = {"cells": cells, "skin": sk, "occluder": occ}

    def face(spec):
        kind, blend, alpha, sub, _reg, box, _cols, _rect, _j = spec
        if kind == "none":
            return L.FaceLook("none", blend=blend, alpha=alpha, textured=False, sub=sub)
        u0, v0, u1, v1 = box
        return L.FaceLook("vram", tpage=TPAGE, clut=CLUT, depth=1, uv=((u0, v0), (u1, v0), (u0, v1), (u1, v1)),
                          blend=blend, alpha=alpha, textured=True, sub=sub)
    faces, stored, cls = {}, {}, {c: 0 for c in ("OPA", "ADD63", "ADD127", "ADD31", "SUB")}
    for g, key in enumerate(groups):
        fi = fam_of[g]
        if len(pl.families[fi].faces) != len(looks[key]):
            raise RuntimeError("family %d holds %d faces, %d looks" % (fi, len(pl.families[fi].faces), len(looks[key])))
        faces[fi] = [face(spec) for _n, spec in looks[key]]
        stored[fi] = [tuple(tuple(c) for c in spec[6]) for _n, spec in looks[key]]
        for _n, spec in looks[key]:
            cls[spec[1] if spec[1] != "ADD" else "ADD%d" % spec[2]] += 1
    name = L.IMAGE_NAME % (TPAGE, CLUT)
    frame = keys[ROW].frame
    n_vram = sum(f.kind == "vram" for fs in faces.values() for f in fs)
    n_none = sum(f.kind == "none" for fs in faces.values() for f in fs)
    b = L.Binding(TPAGE, CLUT, 8, ROW, frame, (frame, frame), 0, 1, n_vram, 0, name)
    settings = {"color": 2.0, "col_intensity": COL_INTENSITY, "sub_order": 2, "add_order": 0, "threshold": 0.0295,
                "sub_swaps": []}
    counts = {"faces": {"vram": n_vram, "none": n_none, "unbound": 0, "inexact_only": 0, "15bpp": 0}, "routes": {},
              "face_draws": {"exact": n_vram + n_none, "inexact": 0, "15bpp": 0, "arity_mismatch": 0, "knee": 1,
                             "off_modal": {"binding": 0, "uv": 0, "class": 0}, "classes": cls},
              "sub": {"faces_first": 1, "faces_after": 1, "minority": 0,
                      "off_modal": {"face_draws": 0, "faces": 0, "first": 0, "after": 0}},
              "lacking": {"packets": 0, "bindings": 0},
              "guards": {k: 0 for k in ("raw", "stp_clear", "untextured_before_e1", "mesh_overflow", "misfit_draws",
                                        "decode_error")}}
    # [S8] THE SKINNED PROP's fade: its node shown on the key before ROW's and on ROW's, keyed 1000 then SKIN_FADE
    skin_t = next(t for t in trs if t.family == fam_of[1])
    if skin_t.draws[ROW - 1] is None or skin_t.draws[ROW] is None or len(pl.families[fam_of[1]].faces) != len(sk):
        raise RuntimeError("THE SKINNED PROP is not one node shown on keys %d and %d" % (ROW - 1, ROW))
    frame_pre = keys[ROW - 1].frame
    fade = {skin_t.name: [(frame_pre, L.FADE_ONE), (keys[ROW].frame, SKIN_FADE)]}
    lp = L.LookPlan(faces=faces, stored=stored, bindings=[b], images={name: page().tobytes()}, settings=settings,
                    counts=counts, disclosures=["BLENDER-R: a synthetic cast"], notes=[], fade=fade,
                    families={pl.families[fi].key: fi for fi in faces})
    gltf, blob = GLB.cast_document(keys, effect=999, props=functools.partial(
        P.attach, pl=pl, trs=trs, key_frames=frames, look=lp.look()))
    if alpha_cut is not None:
        for m in gltf["materials"]:
            ex = m.get("extras") or {}
            if ex.get("ff9_look") == 1 and ex.get("ff9_blend") == "OPA" and ex.get("ff9_texture") == "vram":
                ex["ff9_alpha_cut"] = float(alpha_cut)
    stem = "blender_r_cast" if alpha_cut is None else "blender_r_cut%g_cast" % alpha_cut
    glb_path = work / (stem + ".glb")
    _gltf_io.write_glb(gltf, blob, glb_path)
    doc = MAN.make(effect=999, glb=glb_path.name, frame_start=frames[0], frame_end=frames[-1],
                   camera_node=GLB.CAMERA_NODE, view_transform=lp.view_transform,
                   props=P.manifest_block(pl, trs, gltf, look=lp))
    view = work / (stem + ".view.json")
    view.write_text(MAN.dumps(doc), encoding="utf-8", newline="\n")
    names = {key: next(t.name for t in trs if t.family == fam_of[g]) for g, key in enumerate(groups)}
    return {"glb": str(glb_path), "view": str(view), "frame": frame, "frame_pre": frame_pre, "nodes": names,
            "groups": {key: [n for n, _s in looks[key]] for key in groups}, "col_intensity": COL_INTENSITY,
            "cells": {n: list(spec) for key in groups for n, spec in looks[key]},
            "fade_k": {c: SKIN_FADE / 1000.0 for c in SKIN_CELLS}, "fade_runs": {k: [list(r) for r in v]
                                                                             for k, v in fade.items()}}


# ================================================================ the truth (numpy)
#: THE FILTER PRECISION: the GPU's bilinear sub-texel weights, measured at S6 as 1/256 steps rounded to nearest -- the
#: truth's sample takes them (exact float weights leave the ramp 0.0028 off and the cutout 0.0028; 1/256 rounded
#: 0.0006 / 0.0010; 1/256 floored 0.0054, 1/512 floored 0.0025, 1/64 0.011): the precision Memoria's own GPU sample
#: has too. None: exact float weights (the ``exact_weights`` control, which must fail the ramp)
FILTER_STEPS = 256


def bilinear(img: np.ndarray, s: np.ndarray, t: np.ndarray, steps: int | None = FILTER_STEPS) -> np.ndarray:
    """The bilinear sample (EXTEND) of ``img`` (H, W, 4 floats, row 0 = v 0) at glTF uv (s, t), its sub-texel weights
    rounded to ``steps`` (THE FILTER PRECISION; None: exact)."""
    h, w = img.shape[:2]
    x, y = s * w - 0.5, t * h - 0.5
    x0, y0 = np.floor(x), np.floor(y)
    fx, fy = x - x0, y - y0
    if steps:
        fx, fy = np.round(fx * steps) / steps, np.round(fy * steps) / steps
    fx, fy = fx[..., None], fy[..., None]
    xi0, yi0 = np.clip(x0, 0, w - 1).astype(int), np.clip(y0, 0, h - 1).astype(int)
    xi1, yi1 = np.clip(x0 + 1, 0, w - 1).astype(int), np.clip(y0 + 1, 0, h - 1).astype(int)
    return ((img[yi0, xi0] * (1 - fx) + img[yi0, xi1] * fx) * (1 - fy)
            + (img[yi1, xi0] * (1 - fx) + img[yi1, xi1] * fx) * fy)


def raster_tris(tris, W: int, H: int):
    """Each screen triangle (3 corners (x, y, z): px top-down, z the view depth) -> its pixels: (rows, cols, the
    perspective-correct barycentric weights (n, 3), each pixel centre's distance to the nearest edge)."""
    out = []
    for p in tris:
        p = np.asarray(p, float)
        x0, x1 = max(int(math.floor(p[:, 0].min())), 0), min(int(math.ceil(p[:, 0].max())), W - 1)
        y0, y1 = max(int(math.floor(p[:, 1].min())), 0), min(int(math.ceil(p[:, 1].max())), H - 1)
        if x1 < x0 or y1 < y0:
            out.append(None)
            continue
        yy, xx = np.mgrid[y0:y1 + 1, x0:x1 + 1]
        cx, cy = xx.ravel() + 0.5, yy.ravel() + 0.5
        a, b, c = p[0, :2], p[1, :2], p[2, :2]
        den = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(den) < 1e-9:
            out.append(None)
            continue
        l1 = ((cx - a[0]) * (c[1] - a[1]) - (cy - a[1]) * (c[0] - a[0])) / den
        l2 = ((b[0] - a[0]) * (cy - a[1]) - (b[1] - a[1]) * (cx - a[0])) / den
        l0 = 1 - l1 - l2
        inside = (l0 >= 0) & (l1 >= 0) & (l2 >= 0)
        lam = np.stack([l0, l1, l2], 1)[inside]
        wz = lam / p[:, 2][None, :]
        lam_p = wz / wz.sum(1, keepdims=True)
        pts = np.stack([cx[inside], cy[inside]], 1)
        dist = np.full(len(pts), np.inf)
        for u, v in ((a, b), (b, c), (c, a)):
            e = v - u
            tt = np.clip(((pts - u) @ e) / max(e @ e, 1e-12), 0, 1)
            dist = np.minimum(dist, np.linalg.norm(pts - (u + tt[:, None] * e), axis=1))
        out.append((yy.ravel()[inside], xx.ravel()[inside], lam_p, dist))
    return out


def shade(kind: str, blend: str, sub, c, s, t_rgba, B, cut, *, knee_memoria=None):
    """Memoria's equation for one class at many pixels: ``c`` the interpolated colour (n, 3), ``s`` the vertex
    scale, ``t_rgba`` the texel (n, 4) or None (untextured), ``B`` the background (n, 3) -> (the colour (n, 3), the
    cut decision (n,) or None). ``knee_memoria``: the per-VERTEX clipped colour interpolated (Memoria's knee) in
    place of clip(c s)."""
    vfac = np.clip(c * s, 0, 1) if knee_memoria is None else knee_memoria
    if t_rgba is None:
        F, a = vfac, np.ones(len(c))
    else:
        F, a = t_rgba[:, :3] * vfac, t_rgba[:, 3]
    keep = None
    if blend == "OPA":
        if t_rgba is None:
            out = F
        else:
            keep = a >= cut
            out = np.where(keep[:, None], F * a[:, None] + B * (1 - a[:, None]), B)
    elif blend == "ADD":
        out = B + F * a[:, None]
    elif sub == "first":
        out = B
    else:
        out = B * (1 - F)
    return np.clip(out, 0, 1), keep                              # the 8-bit framebuffer saturates


def srgb_encode(x: np.ndarray) -> np.ndarray:
    """The Standard view's display encode (sRGB OETF) of scene-linear values."""
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def _cell_of(tri, cells: dict, k: float):
    """A screen triangle's cell: the one whose plane rectangle (x k) holds its centroid; the background spans more."""
    p = np.asarray(tri, float)[:, :2]
    if p[:, 0].max() - p[:, 0].min() > 330 * k:
        return "background"
    cx, cy = p.mean(0) / k
    for name, spec in cells.items():
        if name == "background":                                 # its rectangle holds every cell: told by its span
            continue
        x, y, w, h = spec[7]
        if x <= cx <= x + w and y <= cy <= y + h:
            return name
    return None


_RASTER = None


def _raster():
    """raster.py (studies/custom-summons/headless), imported BY PATH as gate_look imports it."""
    global _RASTER
    if _RASTER is None:
        import importlib.util
        path = Path(__file__).resolve().parents[1] / "custom-summons" / "headless" / "raster.py"
        spec = importlib.util.spec_from_file_location("_blender_r_raster", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _RASTER = mod
    return _RASTER


def vscale_of(spec, col_intensity: int = COL_INTENSITY, raw: bool = False) -> float:
    """A cell's vertex scale FROM RASTER'S CONSTANTS, never from the written extras: COLOR_DATA[col_intensity] x
    a_eff / 255, a_eff the mesh alpha a raw or untextured prim keeps and a modulated textured prim doubles
    (``raster.Mesh.shade_alpha``; raster.py:602 -- an untextured prim takes the mesh alpha)."""
    from types import SimpleNamespace
    R = _raster()
    kind, alpha = spec[0], int(spec[2])
    a_eff = R.Mesh.shade_alpha(SimpleNamespace(alpha=alpha), 1 if raw else 0) if kind == "vram" else alpha
    return R.COLOR_DATA[col_intensity] * a_eff / 255.0


def truth(rep: dict, info: dict, look: dict, *, no_q: tuple = (), knee: str = "viewer", minified: str = "viewer",
          sub_after: str = "standin", steps: int | None = FILTER_STEPS, fade: dict | None = None,
          objects: dict | None = None, world: float = math.nan) -> dict:
    """THE TRUTH of a BLENDER-R render (``blender_render_run``'s report ``rep``; the cast's ``info``; the look payload
    ``look``) -> per cell: the pixels' (rows, cols), the truth (n, 3), whether each is judged (not a seam, not
    straddling the cut contour, not beside a pixel another cell owns), and its coverage (``cover``: a textured OPA
    pixel's kept texel alpha -- strictly between 0 and 1 the pixel is DITHERED in the add-on's render, ``dither``;
    1 elsewhere). The faces are composited FAR TO NEAR (the depth test's order: each over what lies behind it), a
    pixel owned by the nearest cell that drew it. ``no_q``: cells whose colour is the WRITTEN float (the no-Q
    control); ``knee`` "memoria": THE KNEE QUAD's truth Memoria's per-vertex clip; ``minified`` "raster": THE MINIFIED
    CELL's truth a plain bilinear sample (no mip); ``sub_after`` "memoria": the SUB-after cell's truth B - F;
    ``steps``: THE FILTER PRECISION (None: exact float weights). [S8] ``fade``: cell -> THE FADE LAW's k at the rendered
    key, multiplied into the vertex scale (the recipe's clamp(Color x vscale x ff9_fade)) -- default the cast's own at
    its fade key (``info["fade_k"]``), {} for k 1; ``objects``: the screen triangles of another rendered key (default
    ``rep["objects"]``); ``world``: what lies behind where no background cell is drawn (the scene's black world on a key
    whose background is hidden; NaN by default, so a pixel the background should have covered is never judged
    silently)."""
    W, H = rep["size"]
    k = W / 320.0
    q = np.asarray(rep["q"], float)
    fade = info.get("fade_k", {}) if fade is None else fade
    objects = rep["objects"] if objects is None else objects
    from ff9mapkit.models.gltf import VIEW_NAME_MARK
    cells = {n: s for n, s in info["cells"].items()} | {"background": list(BACKGROUND)}
    group_of = {node + VIEW_NAME_MARK: g for g, node in info["nodes"].items()}       # the written node names
    group_of |= {node: g for g, node in info["nodes"].items()}
    members = {g: {n: cells[n] for n in names} | ({"background": cells["background"]} if g == "cells" else {})
               for g, names in info["groups"].items()}
    ci = info.get("col_intensity", COL_INTENSITY)
    tex = None
    for name, im in look["images"].items():
        tex = np.load(im["npy"]).astype(float) / 255.0
    node_of = {}
    for name, o in objects.items():                       # a skinned prop's mesh is its armature node's child
        node = o["parent"] if o["parent"] in look["nodes"] else name
        node_of[name] = node if node in look["nodes"] else None
    tris = []                                                     # (cell, screen pts, vertex ids, mesh key, mean z)
    for name, o in objects.items():
        key = look["nodes"].get(node_of[name])
        group = group_of.get(node_of[name])
        if key is None or group is None:
            continue
        scr = o["screen"]
        for poly in o["polys"]:
            v = poly["v"]
            for i in range(1, len(v) - 1):                             # Blender's polygons are the written triangles
                t = [v[0], v[i], v[i + 1]]
                pts = [scr[j] for j in t]
                tris.append((_cell_of(pts, members[group], k), pts, t, key, float(np.mean([p[2] for p in pts]))))
    tris.sort(key=lambda tr: -tr[4])                              # far to near: what the depth test leaves on top
    fb = np.full((H, W, 3), float(world))
    owner = np.full((H, W), -1, np.int32)
    order = ["background"] + [c for c in cells if c != "background"]
    out = {}

    def colour(key, t, lam, cell):
        col = np.asarray(look["meshes"][key]["col"], float)[t][:, :3]
        qcol = col if cell in no_q else q[np.clip(np.rint(col * 255), 0, 255).astype(int)]
        return lam @ qcol, qcol

    for cell, pts, t, key, _z in tris:
        if cell is None:
            continue
        got = raster_tris([pts], W, H)[0]
        if got is None:
            continue
        rows, cols, lam, dist = got
        fresh = owner[rows, cols] != order.index(cell)               # a face's pixel is drawn once: its two triangles
        rows, cols, lam, dist = rows[fresh], cols[fresh], lam[fresh], dist[fresh]   # share the diagonal (an ADD's)
        spec = cells[cell]
        kind, blend, sub = spec[0], spec[1], spec[3]
        s = vscale_of(spec, ci) * fade.get(cell, 1.0)                # [S8] x the node's fade
        c, qcol = colour(key, t, lam, cell)
        owner[rows, cols] = order.index(cell)
        if cell == "background":
            fb[rows, cols] = np.clip(c * s, 0, 1)
            continue
        B = fb[rows, cols]
        texel = None
        judged = dist >= SEAM
        if kind == "vram":
            uv = np.asarray(look["meshes"][key]["uv"], float)[t]
            st = lam @ uv
            if cell == "minified" and minified == "viewer":           # THE MIP: the mip level's average
                u0, v0, u1, v1 = spec[5]
                texel = np.repeat(tex[v0:v1 + 1, u0:u1 + 1].reshape(-1, 4).mean(0)[None], len(rows), 0)
            else:
                texel = bilinear(tex, st[:, 0], st[:, 1], steps)
        km = None
        if cell == "knee" and knee == "memoria":                     # Memoria: clip per VERTEX, then interpolate
            km = lam @ np.clip(qcol * s, 0, 1)
        cut = float(info["threshold"])                           # the effect's _Threshold (raster's), never the extra
        if cell == "sub_after" and sub_after == "memoria":           # Memoria's SUB: B - rgb, saturated at 0
            val = np.clip(B - (texel[:, :3] if texel is not None else 1.0) * np.clip(c * s, 0, 1), 0, 1)
            keep = None
        else:
            val, keep = shade(kind, blend, sub, c, s, texel, B, cut, knee_memoria=km)
        cover = np.ones(len(rows))
        if kind == "vram" and blend == "OPA":                        # the kept texel alpha: THE DITHER's coverage
            cover = np.where(keep, texel[:, 3], 0.0)
        fb[rows, cols] = val
        ent = out.setdefault(cell, {"rows": [], "cols": [], "truth": [], "judged": [], "keep": [], "cover": []})
        ent["rows"].append(rows)
        ent["cols"].append(cols)
        ent["truth"].append(val)
        ent["judged"].append(judged)
        ent["keep"].append(keep if keep is not None else np.ones(len(rows), bool))
        ent["cover"].append(cover)
    bg = order.index("background")
    for cell in list(out):
        ent = out[cell]
        for kk in ("rows", "cols", "truth", "judged", "keep", "cover"):
            ent[kk] = np.concatenate(ent[kk])
        mine = owner[ent["rows"], ent["cols"]] == order.index(cell)     # a nearer cell drew over it: not this cell's
        for kk in ("rows", "cols", "truth", "judged", "keep", "cover"):
            ent[kk] = ent[kk][mine]
        if cells[cell][8] == "hidden" or not len(ent["rows"]):         # faces the background covers: never scored
            del out[cell]
            continue
        r_, c_ = ent["rows"], ent["cols"]
        me = order.index(cell)
        near = np.zeros(len(r_), bool)                                  # beside a pixel another cell owns
        for dr in range(-OWN_SEAM, OWN_SEAM + 1):
            for dc in range(-OWN_SEAM, OWN_SEAM + 1):
                o = owner[np.clip(r_ + dr, 0, H - 1), np.clip(c_ + dc, 0, W - 1)]
                near |= (o >= 0) & (o != me) & (o != bg)
        # the cut contour: a pixel whose footprint straddles it (its decision differs from a neighbour's, the contour
        # nearer it than the neighbour) is not judged
        keep = np.full((H, W), -1, np.int8)
        keep[r_, c_] = ent["keep"]
        strad = np.zeros(len(r_), bool)
        for dr, dc in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            rr, cc = np.clip(r_ + dr, 0, H - 1), np.clip(c_ + dc, 0, W - 1)
            nb = keep[rr, cc]
            strad |= (nb >= 0) & (nb != keep[r_, c_])
        ent["judged"] = ent["judged"] & ~strad & ~near
        ent["straddle"] = int(strad.sum())
        ent["owned_seam"] = int(near.sum())
        ent["dither"] = (ent["cover"] > 0) & (ent["cover"] < 1 - 1e-6)
    return out


def score(img: np.ndarray, tr: dict, *, display=None, dither: bool = True) -> dict:
    """A render (H, W, 4 scene-linear, top-down) against a truth -> per cell: judged pixels, the worst |render -
    truth| over them, how many exceed the bar, and the value at the cell's centroid pixel. ``dither``: the render's
    textured OPA is DITHERED (the add-on's own): a judged pixel of fractional coverage is held to DITHER_BAR, and the
    mean signed error of those pixels to DITHER_BIAS_BAR on every channel (THE DITHER is noise around Memoria's blend,
    never a bias), every other pixel to BAR; False (THE EQUATION RENDER): every judged pixel to BAR. ``over`` counts both
    tiers' pixels, plus one for a biased dither. ``display``: a function the render passes through first (the Standard
    view's encode)."""
    out = {}
    for cell, ent in tr.items():
        got = img[ent["rows"], ent["cols"], :3].astype(float)
        if display is not None:
            got = display(got)
        sd = got - ent["truth"]
        d = np.abs(sd).max(1)
        j = ent["judged"]
        dz = j & ent["dither"] if dither and "dither" in ent else np.zeros(len(d), bool)
        jt = j & ~dz
        cy, cx = ent["rows"].mean(), ent["cols"].mean()
        ci = int(np.argmin((ent["rows"] - cy) ** 2 + (ent["cols"] - cx) ** 2))
        out[cell] = {"pixels": int(len(d)), "judged": int(j.sum()), "worst": float(d[jt].max()) if jt.any() else None,
                     "over": int((d[jt] > BAR).sum()) + int((d[dz] > DITHER_BAR).sum()),
                     "straddle": ent.get("straddle", 0), "owned_seam": ent.get("owned_seam", 0),
                     "centroid": [round(float(x), 5) for x in got[ci]], "centroid_truth":
                         [round(float(x), 5) for x in ent["truth"][ci]], "centroid_diff": float(d[ci])}
        if dz.any():
            bias = float(np.abs(sd[dz].mean(0)).max())               # the worst channel's mean signed error
            out[cell].update(dither_px=int(dz.sum()), dither_worst=float(d[dz].max()),
                             dither_over=int((d[dz] > DITHER_BAR).sum()), dither_bias=bias,
                             dither_biased=bias > DITHER_BIAS_BAR, dither_p99=float(np.percentile(d[dz], 99)))
            out[cell]["over"] += int(bias > DITHER_BIAS_BAR)         # THE DITHER is noise around the blend, no bias
    return out


def magnification(rep: dict, info: dict, look: dict) -> dict:
    """Each textured cell's screen pixels per texel (the smaller axis) at the render (under 1: minified -- THE
    MINIFIED CELL's texels per pixel are its inverse)."""
    W, _H = rep["size"]
    k = W / 320.0
    out = {}
    for cell, spec in info["cells"].items():
        if spec[0] != "vram":
            continue
        x, y, w, h = spec[7]
        u0, v0, u1, v1 = spec[5]
        out[cell] = round(min(w * k / max(u1 - u0, 1), h * k / max(v1 - v0, 1)), 2)
    return out


#: the cells judged against the VIEWER's truth (each a disclosed difference from Memoria)
VIEWER_CELLS = ("knee", "minified")
#: the cells only EEVEE's deferred pass draws right (a depth buffer, drawn before every blend): THE EQUATION RENDER
#: (textured OPA BLENDED) must FAIL the occluder, the transparent depth prepass the glow
OCCLUSION_CELLS = ("occluder", "glow")
#: BLENDER-R's controls: name -> what it is
CONTROLS = {"standard": "the Standard view with sRGB images", "novscale": "the recipe without vscale",
            "negemission": "SUB through a negative emission (judged against B - F)",
            "no_q": "the truth without Q at byte 217", "cut05": "ff9_alpha_cut written 0.5",
            "knee_memoria": "the knee quad against Memoria's per-vertex clip (> 16/255 at its centroid)",
            "minified_raster": "the minified cell against raster's plain bilinear",
            "exact_weights": "THE EQUATION RENDER's ramp against exact float filter weights (THE FILTER PRECISION is "
                             "needed)",
            "opa_blended": "textured OPA BLENDED (THE EQUATION RENDER) on the occluder: an object sort is not "
                           "Memoria's depth test",
            "opa_prepass": "textured OPA BLENDED with the transparent depth prepass on the glow: still sorted per "
                           "object, an opaque prop drawn after an additive one in front of it paints it over",
            "fade_armature": "THE SKINNED PROP's fade keyed on its ARMATURE (a property no shader reads) in place of the "
                             "mesh object it skins: its cells stay unfaded"}


def vscale_written(rep: dict, col_intensity: int = COL_INTENSITY) -> dict:
    """Each look material's WRITTEN ``ff9_vscale`` against raster's, from its own class extras -> {"agree", "off"}
    (reported; the truth never reads the written value)."""
    agree, off = 0, []
    for name, ex in rep["materials"].items():
        if ex.get("ff9_look") != 1 or ex.get("ff9_texture") not in ("vram", "none") or "ff9_vscale" not in ex:
            continue
        spec = ("vram" if ex.get("ff9_texture") == "vram" else "none", ex.get("ff9_blend"), int(ex.get("ff9_alpha")))
        want = vscale_of(spec, col_intensity, bool(ex.get("ff9_raw")))
        if abs(float(ex["ff9_vscale"]) - want) <= 1e-6:
            agree += 1
        else:
            off.append([name, float(ex["ff9_vscale"]), want])
    return {"agree": agree, "off": off}


def run(work: Path, blender: Path, addon_dir: Path, *, samples: int = SAMPLES, timeout: int = 1800) -> dict:
    """BLENDER-R, end to end -> {"ok", "na", "cells", "equation", "controls", ...}: the synthetic cast (and its cut-0.5
    copy) written by the kit, imported through ``addon_dir`` and rendered in Blender, judged against THE TRUTH -- the
    add-on's own render in its two tiers (BAR; THE DITHER's DITHER_BAR on dithered pixels), THE EQUATION RENDER at BAR
    on every cell but THE OCCLUSION CELLS; every control must FAIL."""
    import subprocess

    import blender_look as BL
    t0 = time.time()
    work = Path(work)
    rec = {"ok": False, "na": False, "cells": {}, "equation": {}, "controls": {}, "why": []}
    try:
        info = write_cast(work / "cast")
        cut = write_cast(work / "cast_cut05", alpha_cut=0.5)
    except Exception as e:                                      # the synthetic world itself failed: n/a, loud
        rec.update(na=True, why=["the synthetic cast could not be written: %s: %s" % (type(e).__name__, e)])
        return rec
    info["threshold"] = 0.0295
    runs = {}
    # [S8] ``pre`` renders the key before the fade's (THE SKINNED PROP at k 1), ``fade_armature`` LAST (it moves the
    # fade's keys onto the armature and is not undone)
    for tag, c, variants in (("faithful", info,
                              "standard,novscale,negemission,opa_blended,opa_prepass,pre,fade_armature"),
                             ("cut05", cut, "")):
        out = work / ("render_" + tag)
        cp = subprocess.run([str(blender), "-b", "--factory-startup", "--python-exit-code", "1", "--python",
                             str(Path(__file__).with_name("blender_render_run.py")), "--", c["glb"], str(addon_dir),
                             str(out), str(c["frame"]), variants, str(PERCENT), str(samples), str(FILTER),
                             str(c["frame_pre"])],
                            capture_output=True, text=True, timeout=timeout)
        (work / ("render_%s.log" % tag)).write_text((cp.stdout or "") + (cp.stderr or ""), encoding="utf-8")
        rj = out / "render_report.json"
        if cp.returncode != 0 or not rj.is_file():
            rec["why"].append("Blender exited %s on the %s cast: %s" % (cp.returncode, tag, (cp.stderr or cp.stdout)[-600:]))
            return rec
        runs[tag] = json.loads(rj.read_text(encoding="utf-8"))
    rep = runs["faithful"]
    look = BL.payload(info["glb"], info["view"], work / "payload")
    tr = truth(rep, info, look)
    faithful = score(np.load(rep["renders"]["faithful"]["npy"]), tr)
    rec["cells"] = faithful
    equation = score(np.load(rep["renders"]["opa_blended"]["npy"]), tr, dither=False)
    rec["equation"] = {c: v for c, v in equation.items() if c not in OCCLUSION_CELLS}
    prepass = score(np.load(rep["renders"]["opa_prepass"]["npy"]), tr, dither=False)
    rec["prepass"] = {c: {k: v[k] for k in ("worst", "over", "judged")} for c, v in prepass.items()
                      if c in ("ramp", "opa_cutout") + OCCLUSION_CELLS}
    rec["magnification"] = magnification(rep, info, look)
    rec["methods"] = {m: ex.get("method") for m, ex in rep["materials"].items() if ex.get("ff9_look") == 1}
    rec["vscale_written"] = vscale_written(rep, info.get("col_intensity", COL_INTENSITY))
    expected = {c for c, spec in info["cells"].items() if spec[8] != "hidden"} - {"background"}
    bad = [c for c, s in faithful.items() if s["judged"] == 0 or s["over"]]
    bad += ["THE EQUATION RENDER: " + c for c, s in rec["equation"].items() if s["judged"] == 0 or s["over"]]
    missing = sorted(expected - set(faithful))
    if missing:
        bad += ["missing: " + ", ".join(missing)]
    if not faithful.get("ramp", {}).get("dither_px"):                # the two tiers must both be exercised
        bad += ["the ramp holds no dithered pixel (THE DITHER's tier unexercised)"]
    too_coarse = sorted(c for c, m in rec["magnification"].items() if c != "minified" and m < 8)
    if too_coarse:
        bad += ["magnified under 8 px per texel: " + ", ".join(too_coarse)]
    if rec["magnification"].get("ramp", 0) < 32:
        bad += ["the ramp under 32 px per texel"]
    if rep.get("opa_blended_materials", 0) < 1:
        bad += ["THE EQUATION RENDER switched no textured OPA material"]
    # [S8] THE FADE on THE SKINNED PROP: its cells at the fade key carry k SKIN_FADE / 1000 (the faithful render,
    # judged above); on the key before, k 1 -- the only prop drawn there, over the scene's black world
    tr_pre = truth(rep, info, look, fade={}, objects=rep.get("objects_pre") or {}, world=0.0)
    img_pre = np.load(rep["renders"]["pre"]["npy"])
    pre = score(img_pre, tr_pre)
    world = float(np.abs(img_pre[:8, :8, :3]).max())             # a corner no prop covers there: the world
    if world > BAR:
        bad += ["the world behind the key before the fade is %.4f, not black" % world]
    rec["fade"] = {"k": SKIN_FADE / 1000.0, "frames": [info["frame_pre"], info["frame"]],
                   "fade_key": {c: faithful[c] for c in SKIN_CELLS if c in faithful}, "pre": pre,
                   "curves": rep.get("fade_curves"), "runs": info["fade_runs"]}
    bad += ["the key before the fade: " + c for c, s in pre.items() if s["judged"] == 0 or s["over"]]
    if set(pre) != set(SKIN_CELLS):
        bad += ["the key before the fade draws %s, not THE SKINNED PROP's cells alone" % sorted(pre)]
    rec["passed"] = not bad
    rec["why"] += bad

    def failed(sc, cells=None, *, diff=None):
        cs = cells or list(sc)
        if diff is not None:
            return any(sc[c]["centroid_diff"] > diff for c in cs if c in sc)
        return any(sc[c]["over"] > 0 for c in cs if c in sc)
    ctl = {}
    sc = score(np.load(rep["renders"]["standard"]["npy"]), tr, display=srgb_encode)
    ctl["standard"] = {"failed": failed(sc), "worst": max(v["worst"] or 0 for v in sc.values())}
    sc = score(np.load(rep["renders"]["novscale"]["npy"]), tr)
    ctl["novscale"] = {"failed": failed(sc), "worst": max(v["worst"] or 0 for v in sc.values()),
                       "nodes": rep.get("novscale_nodes")}
    tr_sub = truth(rep, info, look, sub_after="memoria")
    sc = score(np.load(rep["renders"]["negemission"]["npy"]), tr_sub)
    ctl["negemission"] = {"failed": failed(sc, ["sub_after"]), "worst": sc["sub_after"]["worst"],
                          "materials": rep.get("negemission_materials")}
    sc = score(np.load(rep["renders"]["faithful"]["npy"]), truth(rep, info, look, no_q=("opa_untex_217",)))
    ctl["no_q"] = {"failed": failed(sc, ["opa_untex_217"]), "worst": sc["opa_untex_217"]["worst"]}
    rc = runs["cut05"]
    look_c = BL.payload(cut["glb"], cut["view"], work / "payload_cut05")
    cut["threshold"] = 0.0295
    sc = score(np.load(rc["renders"]["faithful"]["npy"]), truth(rc, cut, look_c))
    ctl["cut05"] = {"failed": failed(sc, ["ramp"]), "over": sc["ramp"]["over"], "worst": sc["ramp"]["worst"],
                    "dither_worst": sc["ramp"].get("dither_worst")}
    sc = score(np.load(rep["renders"]["faithful"]["npy"]), truth(rep, info, look, knee="memoria"))
    ctl["knee_memoria"] = {"failed": failed(sc, ["knee"], diff=16 / 255.0), "centroid_diff": sc["knee"]["centroid_diff"]}
    sc = score(np.load(rep["renders"]["faithful"]["npy"]), truth(rep, info, look, minified="raster"))
    ctl["minified_raster"] = {"failed": failed(sc, ["minified"]), "worst": sc["minified"]["worst"]}
    sc = score(np.load(rep["renders"]["opa_blended"]["npy"]), truth(rep, info, look, steps=None), dither=False)
    ctl["exact_weights"] = {"failed": failed(sc, ["ramp"]), "over": sc["ramp"]["over"], "worst": sc["ramp"]["worst"]}
    oc = equation.get("occluder") or {}
    ctl["opa_blended"] = {"failed": bool(oc.get("over")), "over": oc.get("over"), "judged": oc.get("judged"),
                          "worst": oc.get("worst"), "materials": rep.get("opa_blended_materials")}
    gl = prepass.get("glow") or {}
    ctl["opa_prepass"] = {"failed": bool(gl.get("over")), "over": gl.get("over"), "judged": gl.get("judged"),
                          "worst": gl.get("worst"), "materials": rep.get("opa_prepass_materials")}
    sc = score(np.load(rep["renders"]["fade_armature"]["npy"]), tr)
    ctl["fade_armature"] = {"failed": failed(sc, list(SKIN_CELLS)),
                            "over": sum(sc[c]["over"] for c in SKIN_CELLS if c in sc),
                            "worst": max((sc[c]["worst"] or 0) for c in SKIN_CELLS if c in sc),
                            "moved": rep.get("fade_armature")}
    rec["controls"] = ctl
    passed_ctl = sorted(k for k, v in ctl.items() if not v["failed"])
    if passed_ctl:
        rec["why"].append("controls that PASSED: " + ", ".join(passed_ctl))
    rec["addon"] = rep["addon"]
    rec["settings"] = {k: rep[k] for k in ("engine", "size", "samples", "filter_size", "view_transform", "blender")}
    rec["ok"] = rec["passed"] and not passed_ctl
    rec["seconds"] = round(time.time() - t0, 1)
    return rec


__all__ = ["BACKGROUND", "BAR", "CELLS", "CONTROLS", "DITHER_BAR", "DITHER_BIAS_BAR", "OCCLUDER", "OCCLUSION_CELLS",
           "PERCENT", "SAMPLES",
           "SEAM", "SKIN", "SKIN_CELLS", "SKIN_FADE", "VIEWER_CELLS", "bilinear", "magnification", "page", "raster_tris", "run", "score", "shade",
           "srgb_encode", "truth", "vscale_of", "vscale_written", "write_cast"]

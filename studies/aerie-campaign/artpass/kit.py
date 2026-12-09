"""Highgale Heights' shared art-pass builders: the pieces more than one room draws.

Imported by every art scene of this campaign (artpass/<key>.py), inside Blender:

    import kit as K
    A, B = K.A, K.B        # Black Lantern Village's art library (lib.py there) and the Vivi study's bl_lib

Named ``kit``, never ``lib``: the village's library is the module ``lib`` and its tools import it by that name.
Nothing in the village's folder is changed from here; a builder of theirs that needs a new option is wrapped or
copied into this file.

THE PALETTE below is brief/STYLE.md's *Colour* table as data, so fourteen rooms made one at a time take the same
colours. A room adds its own variations round these; it does not invent a new red or a new stone.

Builders are added by the rooms that first need them (the Cloister Terraces for the Bells' kit, the Drill Yard for the
Spur's). Each builder says in its docstring which rooms use it and what its arguments are.

HOW A BUILDER IS CALLED. Every builder takes ``mb`` first: the scene's batch function, ``mb(material name, piece) ->
B.MB`` (as the village's builders take it), then ``rng`` (a numpy Generator) where it draws anything at random. Points are
(east, north, up) in world units; a plan point is (east, north). ``piece`` is the front piece's pass index (0 = the
plate). The materials a builder names are the keys of ``materials()``: a scene starts its own table from that
(``MATS = K.materials()``) and adds to it. ``build(MBS, MATS)`` turns the batches into objects.

THE BELLS' KIT (made by the Cloister Terraces, M2):
    the light       sunlight, cloud_shadow, LIGHT
    the rock        strata, cliff (-> Face), pinnacle, rubble
    the Mist        mist_sea, mist_fade, mist_foot, mist_climb, mist_wisps (read mist_sea's docstring first)
    plants          bent_pine, cushions, moss_line, moss_streak
    dressed stone   masonry (two ages), scallop_coping, kerb, stair, paving colours (floor_colour)
    Burmecian       keel_arch, bur_door, lamp_niche, tile_cap, bell, bell_frame
    water           fog_net, channel, runnel, water_fall
    cloth           flag_line, blue_rag, washing, drape
    refugee life    jar, basket, bedroll
"""
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
VILLAGE_ART = HERE.parents[1] / "village-cave-campaign" / "artpass"
if str(VILLAGE_ART) not in sys.path:
    sys.path.append(str(VILLAGE_ART))          # after our own folder: a name of ours wins a clash
import lib as A  # noqa: E402  -- Black Lantern Village's art-pass library

B = A.load_vivi("bl_lib")

# --------------------------------------------------------------------------- the palette (brief/STYLE.md, *Colour*)
PAL = {
    # the rock: limestone, lit to shade to crack; rain streaks dark, drip stains pale
    "rock_lit": "#cfc6b4", "rock_mid": "#a59c8e", "rock_shade": "#6f7388", "rock_crack": "#3c3f52",
    # the Mist: sunlit top, body, in gorges and under overhangs
    "mist_top": "#e9e6ee", "mist": "#c9c6d8", "mist_deep": "#8e90ad",
    "sky_high": "#5f8fc4", "sky_horizon": "#c6d8e6",
    # the Bells (Burmecian)
    "bur_stone": "#9fb0b8", "bur_stone_shade": "#62727f",
    "bur_blue": "#2f5f8f", "bur_tile": "#3f6f7c",
    "verdigris": "#5f9a86", "bronze": "#6b4a2a",
    "flag_blue": "#2f6fb0", "flag_white": "#efe9dc", "flag_saffron": "#e0a83a", "flag_sage": "#7fa06a",
    "rope_pale": "#cdb98a", "pine_wood": "#7a6a58", "pine": "#2f5a44",
    # the Spur (Alexandrian)
    "alx_red": "#b3262a", "alx_pink": "#d9958c", "alx_bleached": "#e8c4b8", "cream": "#e9dcc0",
    "ship_timber": "#8c7a66", "ship_silver": "#a9a39a", "whitewash": "#f0ede4",
    "iron": "#3b3d44", "brass": "#b08a3a", "rope_tar": "#4a3f35",
    # plants
    "cushion": "#8fa35a", "moss": "#5f7f3a", "thistle": "#8a5fa8", "thistle_stem": "#7f927a",
    "lichen_ochre": "#c59a3a", "lichen_grey": "#9fae98",
    # light
    "lamp": "#ffb45a", "shaft": "#fff2d8",
}
FLAGS = ("flag_blue", "flag_white", "flag_saffron", "flag_sage")     # the red law: no red in a prayer flag
SUN = (0.55, 0.30, -0.78)        # the way sunlight travels in every outdoor room; a room may change its height only
PERSON = 560.0                   # a standing person, in the art

UP = np.array([0.0, 0.0, 1.0])
WIND = np.array([SUN[0], SUN[1], 0.0]) / math.hypot(SUN[0], SUN[1])   # the wind blows the way the shadows point (ENE)
LIGHT = 1.25                     # the Mist is lit by nothing: it glows, its vertex colour times this. The Mist's surface, its
                                 # wisps and the rock that has faded into it (mat_limestone) all use it, so rock gone into the
                                 # Mist IS the Mist's colour. Under kit.sunlight a sunlit paved floor comes out at about 0.8
                                 # (linear): at 1.25 the Mist's body sits just under it and is never the picture's brightest thing

# limestone beds (lit to turning), the monks' squared stone (the same rock, a breath darker for its lichen and age), the
# Burmecians' bluer, smoother stone: TWO greys, the brief's two ages. No third.
# The palette's rock colours are the rock AS SEEN, in sun. These are its own colour: the palette's with a third of the
# sun's warmth taken out (kit.sunlight puts it back). Measured on the Cloister with art.py check: the palette's beige
# as the rock's own colour came out ochre (red minus blue in the lights 10.4, the mood rooms' -4 to 3); with four fifths
# of the warmth out it came out as concrete (typical saturation 9.7, under the game's own band).
LIME_BEDS = ["#cdc6b7", "#c4bdae", "#bbb3a6", "#b1a99c", "#c8c1b2", "#beb7a9", "#a49c91"]
MONK_STONE = ["#c0b9ab", "#b7afa3", "#c6bfb0", "#ada599", "#bcb4a6"]
BUR_STONE = ["#9fb0b8", "#a7b7be", "#97a9b2", "#a3b4bb", "#93a5ae"]
PINE_COLS = ["#2f5a44", "#28503c", "#35634b", "#244836", "#3a6a4e"]
PINE_BARK = ["#7a6a58", "#6e5f50", "#84735f", "#655748"]
MOSS_COLS = ["#4f6638", "#465c34", "#57703e", "#3f5530"]
CUSHION_COLS = ["#8f9d68", "#869666", "#98a472", "#7f9064"]    # the palette's cushion green, greyed (the brief: smaller, greyer)
# clay: a dull brown-ochre. (The first jars were terracotta, #b07a55: the grade doubles a warm colour's saturation, and
# they came out a vivid orange, the nearest thing to red in rooms where red is Alexandria's. Keep clay duller than the
# flags' saffron and on the yellow side of orange.)
CLAY = ["#9e8c68", "#93825f", "#a99773", "#887858", "#9b8965"]
UNDYED = ["#e3d9c2", "#d9cfb6", "#ece3cf", "#cfc4aa"]
BLUE_CLOTH = ["#2f5f8f", "#2a5684", "#35689a", "#3a6f9f"]
POLE = ["#b6a183", "#a8947a", "#c0ac8c", "#9c8970"]                  # pegged pine, bleached by the wind
# far rock seen through the air: half-way from the Mist's body to its deep lavender (what a far pinnacle fades toward)
FAR_AIR = B.hexc("#acabc3")
# lichen as it sits on this rock: the palette's ochre and grey-green mixed well down into the stone, for small crusts
LICHEN_OCHRE = "#b39a68"
LICHEN_GREY = "#a2a999"


def col(name):
    """A palette colour as the linear RGB array the builders take."""
    return B.hexc(PAL[name])


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(t):
    return A.smoothstep(t)


def unit(v):
    return B.unit(v)


def plan3(p, z=0.0):
    """A plan point (east, north) -> (east, north, z)."""
    return np.array([p[0], p[1], z], float)


def path_dist(x, n, path):
    """The distance from (x, n) (arrays) to a plan polyline."""
    x, n = np.asarray(x, float), np.asarray(n, float)
    d = np.full(x.shape, 1e9)
    p = np.asarray(path, float)
    for i in range(len(p) - 1):
        a, b = p[i, :2], p[i + 1, :2]
        ab = b - a
        t = np.clip(((x - a[0]) * ab[0] + (n - a[1]) * ab[1]) / max(ab @ ab, 1e-9), 0, 1)
        d = np.minimum(d, np.hypot(x - a[0] - ab[0] * t, n - a[1] - ab[1] * t))
    return d


def quad_grid(mb_, V, C, uv=None, smooth_=True, flip=False):
    """A (R, K) grid of points as quads."""
    V = np.asarray(V, float)
    R, Kk = V.shape[:2]
    i, j = np.meshgrid(np.arange(R - 1), np.arange(Kk - 1), indexing="ij")
    a = (i * Kk + j).ravel()
    q = np.stack([a, a + 1, a + Kk + 1, a + Kk], -1)
    if flip:
        q = q[:, ::-1]
    C = np.asarray(C, float)
    C = np.broadcast_to(C, V.shape) if C.ndim == 1 else C
    mb_.add(V.reshape(-1, 3), C.reshape(-1, 3), quads=q, uv=None if uv is None else np.asarray(uv, float).reshape(-1, 2),
            smooth=smooth_)


def pads(mb_, centres, r_tan, r_nrm, normal, colours, rng, lump=0.25, rings=4, segs=7):
    """M flattened lumps lying on a surface that faces ``normal`` (moss on a wall or a floor): ``r_tan`` across the
    surface, ``r_nrm`` thick. ``colours`` (M, 3) or (3,)."""
    c = np.asarray(centres, float).reshape(-1, 3)
    M = len(c)
    if not M:
        return
    sv, (tr, qd) = B._sphere(rings, segs)
    S = len(sv)
    nn = unit(np.asarray(normal, float))
    ref = np.array([0.0, 0.0, 1.0]) if abs(nn[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    u = unit(np.cross(nn, ref))
    w = np.cross(nn, u)
    rt = np.broadcast_to(np.asarray(r_tan, float), (M,))
    rn = np.broadcast_to(np.asarray(r_nrm, float), (M,))
    d = 1.0 + rng.uniform(-lump, lump, (M, S))
    st = rng.uniform(0.7, 1.4, (M, 1))
    v = (c[:, None, :] + (sv[None, :, 0] * d * rt[:, None] * st)[..., None] * u
         + (sv[None, :, 1] * d * rt[:, None] / st)[..., None] * w + (sv[None, :, 2] * d * rn[:, None])[..., None] * nn)
    colours = np.asarray(colours, float)
    cc = np.broadcast_to(colours, (M, 3)) if colours.ndim == 1 else colours
    off = (np.arange(M) * S)[:, None, None]
    mb_.add(v.reshape(-1, 3), np.repeat(cc, S, axis=0), tris=(tr[None] + off).reshape(-1, 3),
            quads=(qd[None] + off).reshape(-1, 4), smooth=True)


def ribbon(mb_, pts, width, across, colour, taper=1.0):
    """A strip of cloth (or water) along ``pts`` (K, 3), ``width`` wide along ``across`` ((3,) or (K, 3)); its far end
    ``taper`` times as wide. One quad strip, seen from both sides."""
    p = np.asarray(pts, float)
    Kk = len(p)
    ac = np.broadcast_to(unit(np.asarray(across, float)), (Kk, 3))
    w = width * (1 + (taper - 1) * np.linspace(0, 1, Kk)) / 2
    V = np.stack([p - ac * w[:, None], p + ac * w[:, None]], 1)
    colour = np.asarray(colour, float)
    C = np.broadcast_to(colour, (Kk, 2, 3)) if colour.ndim == 1 else np.stack([colour, colour], 1)
    quad_grid(mb_, V, C, smooth_=True)


# =========================================================================== materials, light
def mat_limestone(name="rock", cracks=0.16, bump=0.7, mist=None, far=None):
    """The cliff's rock: the vertex colour broken by grain, broad mottling, faint vertical weather streaks and a thin
    net of cracks. uv.y (0..1) is how far the point is gone into the air: it mixes the lit rock with a glow, so a face
    fades into the cloud sea with no edge and a far pinnacle loses its contrast. uv.x (0..1) says WHICH glow: 0 the
    Mist's own body colour (``mist``; a foot sinking into the Mist: at uv.y = 1 the rock is exactly the Mist's colour),
    1 the colour of far rock seen through the air (``far``, default FAR_AIR: a little darker and bluer than the Mist, so
    a far pinnacle still stands against it)."""
    m, nt, out = B._mat(name)
    L = nt.links.new
    colr = B._n(nt, "ShaderNodeAttribute", attribute_name="Col")
    geo = B._n(nt, "ShaderNodeNewGeometry")
    uv = B._n(nt, "ShaderNodeUVMap")
    sep = B._n(nt, "ShaderNodeSeparateXYZ")
    L(uv.outputs["UV"], sep.inputs["Vector"])

    def rng_(src, a, b, c, d):
        r = B._n(nt, "ShaderNodeMapRange")
        B._inp(r, "From Min", a); B._inp(r, "From Max", b); B._inp(r, "To Min", c); B._inp(r, "To Max", d)
        L(src, r.inputs["Value"])
        return r.outputs["Result"]

    def mul(a, b):
        n = B._n(nt, "ShaderNodeMath", operation="MULTIPLY")
        L(a, n.inputs[0]); L(b, n.inputs[1])
        return n.outputs["Value"]
    grain = B._n(nt, "ShaderNodeTexNoise")
    B._inp(grain, "Scale", 9.0); B._inp(grain, "Detail", 6.0); B._inp(grain, "Roughness", 0.65)
    L(geo.outputs["Position"], grain.inputs["Vector"])
    big = B._n(nt, "ShaderNodeTexNoise")
    B._inp(big, "Scale", 0.4); B._inp(big, "Detail", 3.0)
    L(geo.outputs["Position"], big.inputs["Vector"])
    mp = B._n(nt, "ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (2.6, 2.6, 0.12)
    L(geo.outputs["Position"], mp.inputs["Vector"])
    stk = B._n(nt, "ShaderNodeTexNoise")
    B._inp(stk, "Scale", 1.0); B._inp(stk, "Detail", 3.0)
    L(mp.outputs["Vector"], stk.inputs["Vector"])
    lam = []
    for (sc, zz) in ((0.25, 8.0), (0.4, 3.2)):                      # fine level laminations: sediment, laid down in sheets
        ml = B._n(nt, "ShaderNodeMapping")
        ml.inputs["Scale"].default_value = (sc, sc, zz)
        L(geo.outputs["Position"], ml.inputs["Vector"])
        nl = B._n(nt, "ShaderNodeTexNoise")
        B._inp(nl, "Scale", 1.0); B._inp(nl, "Detail", 2.0)
        L(ml.outputs["Vector"], nl.inputs["Vector"])
        lam.append(rng_(nl.outputs[0], 0.34, 0.66, 0.9, 1.07))
    crack = B._n(nt, "ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
    B._inp(crack, "Scale", 1.3); B._inp(crack, "Randomness", 1.0)
    L(geo.outputs["Position"], crack.inputs["Vector"])
    ck = rng_(crack.outputs["Distance"], 0.0, 0.012, 1.0 - cracks, 1.0)
    shade = mul(mul(rng_(grain.outputs[0], 0.3, 0.7, 0.86, 1.1), rng_(big.outputs[0], 0.3, 0.7, 0.86, 1.1)),
                mul(mul(rng_(stk.outputs[0], 0.3, 0.7, 0.9, 1.06), ck), mul(lam[0], lam[1])))
    base = B._n(nt, "ShaderNodeVectorMath", operation="SCALE")
    L(colr.outputs["Color"], base.inputs[0]); L(shade, base.inputs["Scale"])
    b = B._principled(nt, 0.92, 0.1)
    L(base.outputs["Vector"], b.inputs["Base Color"])
    bp = B._n(nt, "ShaderNodeBump")
    B._inp(bp, "Strength", bump); B._inp(bp, "Distance", 0.05)
    L(mul(grain.outputs[0], ck), bp.inputs["Height"])
    L(bp.outputs["Normal"], b.inputs["Normal"])
    em = nt.nodes.new("ShaderNodeEmission")
    air = nt.nodes.new("ShaderNodeMix")
    air.data_type = "RGBA"
    ai = [s_ for s_ in air.inputs if s_.enabled]
    L(sep.outputs["X"], ai[0])
    ai[1].default_value = (*(col("mist") if mist is None else mist), 1.0)
    ai[2].default_value = (*(FAR_AIR if far is None else far), 1.0)
    L([s_ for s_ in air.outputs if s_.enabled][0], em.inputs["Color"])
    em.inputs["Strength"].default_value = LIGHT
    mx = B._n(nt, "ShaderNodeMixShader")
    L(sep.outputs["Y"], mx.inputs[0])
    L(b.outputs["BSDF"], mx.inputs[1]); L(em.outputs["Emission"], mx.inputs[2])
    L(mx.outputs["Shader"], out.inputs["Surface"])
    return m


def mat_paving(name="paving", stone=(1.7, 1.05), joint=0.016):
    """A terrace floor. The vertex colour is the stone; where uv.x is 1 it is laid in squared flags (each its own tone,
    dark joints, worn), where uv.x is 0 it is bare rock and grit. uv.y (0..1) is how far feet have worn it smooth: the
    joints and the flags' differences fade there, so the walked ways are quiet and the margins keep their drawing (a
    floor jointed evenly from wall to wall leaves the picture nowhere to rest). ``stone`` = a flag's (length, width) in
    hundreds of world units."""
    m, nt, out = B._mat(name)
    L = nt.links.new
    colr = B._n(nt, "ShaderNodeAttribute", attribute_name="Col")
    geo = B._n(nt, "ShaderNodeNewGeometry")
    uv = B._n(nt, "ShaderNodeUVMap")
    sep = B._n(nt, "ShaderNodeSeparateXYZ")
    L(uv.outputs["UV"], sep.inputs["Vector"])

    def rng_(src, a, b, c, d):
        r = B._n(nt, "ShaderNodeMapRange")
        B._inp(r, "From Min", a); B._inp(r, "From Max", b); B._inp(r, "To Min", c); B._inp(r, "To Max", d)
        L(src, r.inputs["Value"])
        return r.outputs["Result"]

    def mul(a, b):
        n = B._n(nt, "ShaderNodeMath", operation="MULTIPLY")
        L(a, n.inputs[0]); L(b, n.inputs[1])
        return n.outputs["Value"]
    warp = B._n(nt, "ShaderNodeTexNoise")
    B._inp(warp, "Scale", 1.3); B._inp(warp, "Detail", 2.0)
    L(geo.outputs["Position"], warp.inputs["Vector"])
    wv = B._n(nt, "ShaderNodeVectorMath", operation="SCALE")
    L(warp.outputs[1], wv.inputs[0]); wv.inputs["Scale"].default_value = 0.05
    wp = B._n(nt, "ShaderNodeVectorMath", operation="ADD")
    L(geo.outputs["Position"], wp.inputs[0]); L(wv.outputs["Vector"], wp.inputs[1])
    br = B._n(nt, "ShaderNodeTexBrick")
    br.offset = 0.5
    B._inp(br, "Scale", 1.0); B._inp(br, "Brick Width", stone[0]); B._inp(br, "Row Height", stone[1])
    B._inp(br, "Mortar Size", joint); B._inp(br, "Mortar Smooth", 0.2); B._inp(br, "Bias", 0.0)
    br.inputs["Color1"].default_value = (0.91, 0.91, 0.91, 1.0)      # each flag its own tone, quietly: a strong difference
    br.inputs["Color2"].default_value = (1.07, 1.07, 1.07, 1.0)      # between flags read as a chequer after the grade
    br.inputs["Mortar"].default_value = (0.55, 0.55, 0.55, 1.0)
    L(wp.outputs["Vector"], br.inputs["Vector"])
    bw = B._n(nt, "ShaderNodeRGBToBW")
    L(br.outputs["Color"], bw.inputs["Color"])
    grain = B._n(nt, "ShaderNodeTexNoise")
    B._inp(grain, "Scale", 8.0); B._inp(grain, "Detail", 6.0); B._inp(grain, "Roughness", 0.65)
    L(geo.outputs["Position"], grain.inputs["Vector"])
    gr = rng_(grain.outputs[0], 0.3, 0.7, 0.88, 1.1)
    wear = B._n(nt, "ShaderNodeTexNoise")
    B._inp(wear, "Scale", 0.7); B._inp(wear, "Detail", 3.0)
    L(geo.outputs["Position"], wear.inputs["Vector"])
    wr = rng_(wear.outputs[0], 0.3, 0.7, 0.9, 1.08)
    wm = nt.nodes.new("ShaderNodeMix")
    wm.data_type = "FLOAT"
    wi = [s for s in wm.inputs if s.enabled]
    L(sep.outputs["Y"], wi[0]); L(bw.outputs["Val"], wi[1]); wi[2].default_value = 1.0
    paved = mul(mul([s for s in wm.outputs if s.enabled][0], gr), wr)
    bare = mul(gr, wr)
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type = "FLOAT"
    ins = [s for s in mx.inputs if s.enabled]
    L(sep.outputs["X"], ins[0]); L(bare, ins[1]); L(paved, ins[2])
    shade = [s for s in mx.outputs if s.enabled][0]
    base = B._n(nt, "ShaderNodeVectorMath", operation="SCALE")
    L(colr.outputs["Color"], base.inputs[0]); L(shade, base.inputs["Scale"])
    b = B._principled(nt, 0.9, 0.12)
    L(base.outputs["Vector"], b.inputs["Base Color"])
    bp = B._n(nt, "ShaderNodeBump")
    B._inp(bp, "Strength", 0.6); B._inp(bp, "Distance", 0.04)
    L(shade, bp.inputs["Height"])
    L(bp.outputs["Normal"], b.inputs["Normal"])
    L(b.outputs["BSDF"], out.inputs["Surface"])
    return m


def mat_mist(name="mist", glow=1.0):
    """The Mist's surface: its vertex colour, glowing (times LIGHT). ``glow`` 1 = lit by nothing at all, and that is the
    default ON PURPOSE: the first Mist was half lit by the sun (``glow`` 0.5) and so took the shadow of every pinnacle
    and of the cliff, each with an edge, and a shadow with an edge says "solid ground": it read as a snowfield with a
    boulder on it. All its lights and darks are the vertex colours ``mist_sea`` gives it. Casts no shadow either
    (``build`` turns that off)."""
    m, nt, out = B._mat(name)
    L = nt.links.new
    colr = B._n(nt, "ShaderNodeAttribute", attribute_name="Col")
    d = B._n(nt, "ShaderNodeBsdfDiffuse")
    L(colr.outputs["Color"], d.inputs["Color"])
    e = nt.nodes.new("ShaderNodeEmission")
    L(colr.outputs["Color"], e.inputs["Color"])
    e.inputs["Strength"].default_value = LIGHT
    mx = B._n(nt, "ShaderNodeMixShader")
    mx.inputs[0].default_value = glow
    L(d.outputs["BSDF"], mx.inputs[1]); L(e.outputs["Emission"], mx.inputs[2])
    L(mx.outputs["Shader"], out.inputs["Surface"])
    return m


def mat_wisp(name="mist_wisp", opacity=0.8, power=2.2):
    """A puff of vapour: a lump that glows in its vertex colour where the camera looks straight into it and thins to
    nothing at its outline, so it has no edge."""
    m, nt, out = B._mat(name)
    L = nt.links.new
    colr = B._n(nt, "ShaderNodeAttribute", attribute_name="Col")
    lw = B._n(nt, "ShaderNodeLayerWeight")
    B._inp(lw, "Blend", 0.5)
    inv = B._n(nt, "ShaderNodeMath", operation="SUBTRACT")
    inv.inputs[0].default_value = 1.0
    L(lw.outputs["Facing"], inv.inputs[1])
    pw = B._n(nt, "ShaderNodeMath", operation="POWER")
    L(inv.outputs["Value"], pw.inputs[0]); pw.inputs[1].default_value = power
    st = B._n(nt, "ShaderNodeMath", operation="MULTIPLY")
    L(pw.outputs["Value"], st.inputs[0]); st.inputs[1].default_value = opacity
    e = nt.nodes.new("ShaderNodeEmission")
    L(colr.outputs["Color"], e.inputs["Color"])
    e.inputs["Strength"].default_value = LIGHT
    t = B._n(nt, "ShaderNodeBsdfTransparent")
    mx = B._n(nt, "ShaderNodeMixShader")
    L(st.outputs["Value"], mx.inputs[0])
    L(t.outputs["BSDF"], mx.inputs[1]); L(e.outputs["Emission"], mx.inputs[2])
    L(mx.outputs["Shader"], out.inputs["Surface"])
    return m


def mat_gobo(name="cloud_gobo"):
    """What a cloud shadow is cast by: black where the vertex colour is 1, clear where it is 0 (never seen by the camera)."""
    m, nt, out = B._mat(name)
    L = nt.links.new
    colr = B._n(nt, "ShaderNodeAttribute", attribute_name="Col")
    sp = B._n(nt, "ShaderNodeSeparateColor")
    L(colr.outputs["Color"], sp.inputs["Color"])
    d = B._n(nt, "ShaderNodeBsdfDiffuse")
    d.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    t = B._n(nt, "ShaderNodeBsdfTransparent")
    mx = B._n(nt, "ShaderNodeMixShader")
    L(sp.outputs[0], mx.inputs[0])
    L(t.outputs["BSDF"], mx.inputs[1]); L(d.outputs["BSDF"], mx.inputs[2])
    L(mx.outputs["Shader"], out.inputs["Surface"])
    return m


NO_SHADOW = ("mist", "mist_wisp", "mist_thin")


def materials():
    """Every material the kit's builders name, made once: a scene's table starts from this. 'rock' the cliff (uv.y = gone
    into the Mist), 'paving' a terrace floor (uv.x = paved), 'dressed' worked stone, 'tile' roof tiles, 'bronze' bells,
    'metal', 'wood', 'bark', 'needle', 'leaf', 'moss', 'cloth' (the nets' mesh too), 'rope', 'clay', 'water', 'dark' (a
    doorway's inside), 'flame' (emits its vertex colour), 'mist', 'mist_wisp' and 'mist_thin' (vapour, dense and thin), and
    'stone' (the village builders' dark cores)."""
    return {
        "rock": mat_limestone("rock"), "paving": mat_paving("paving"),
        "dressed": B.mat_rough("dressed", 9.0, 0.13, rough=0.9, bump=0.5, bump_dist=0.02),
        "tile": B.mat_rough("tile", 8.0, 0.2, rough=0.5, bump=0.3),
        "bronze": B.mat_rough("bronze", 11.0, 0.3, rough=0.45, bump=0.35),
        "metal": B.mat_rough("metal", 6.0, 0.2, rough=0.55, bump=0.3),
        "wood": B.mat_wood(), "bark": B.mat_bark(), "needle": B.mat_leaf("needle", 0.08), "leaf": B.mat_leaf("leaf", 0.3),
        "moss": B.mat_rough("moss", 9.0, 0.35, rough=0.95, bump=0.8, bump_dist=0.02),
        "cloth": A.mat_cloth(B), "rope": B.mat_rough("rope", 14.0, 0.2, rough=0.9, bump=0.4),
        "clay": B.mat_rough("clay", 4.0, 0.18, rough=0.7, bump=0.3),
        "stone": B.mat_rough("stone", 2.4, 0.3),
        "water": A.mat_water(B, "water", ripple=0.18, ripple_scale=9.0, colours=("#2c4a58", "#44687a"), murk_scale=0.6),
        "dark": B.mat_rough("dark", 3.0, 0.1, rough=1.0, bump=0.0),
        "flame": A.mat_vc_emit(B, "flame", 6.0),
        "mist": mat_mist("mist"), "mist_wisp": mat_wisp("mist_wisp"), "mist_thin": mat_wisp("mist_thin", 0.42, 2.8),
    }


def build(MBS, MATS):
    """Make every batch an object: ``MBS`` {(material, piece): B.MB}. The Mist's batches cast no shadow."""
    for (mat, piece), m in MBS.items():
        m.build(f"{mat}_{piece}", MATS[mat], pass_index=piece, shadow=mat not in NO_SHADOW)


def sunlight(S, energy=5.8, lift=0.0, sky="#9db0f0", sky_strength=0.7, colour=(1.0, 0.94, 0.85)):
    """The one sun of every outdoor room, and the sky that fills its shade blue-violet. ``S`` = the Stage; ``lift``
    degrees raises (+) or lowers (-) the sun, by 10 at most (STYLE.md: never its compass direction). Returns the unit
    vector the light travels along."""
    assert abs(lift) <= 10.0, "a room may tilt the sun's height by up to 10 degrees"
    d = np.array(SUN, float)
    el = math.atan2(-d[2], math.hypot(d[0], d[1])) + math.radians(lift)
    d = np.array([WIND[0] * math.cos(el), WIND[1] * math.cos(el), -math.sin(el)])
    S.sun(direction=tuple(d), energy=energy, colour=colour, sky=sky, sky_strength=sky_strength)
    return d


def cloud_shadow(spots, *, sun=SUN, altitude=9000.0, step=160.0, ragged=0.35, seed=7, name="cloud"):
    """Big soft-edged cloud shadows (STYLE.md, *The light*: one or two per room, to break a large lit surface and leave the
    light on the room's subject). ``spots`` = [(x, n, up, rx, rn, strength)]: each an ellipse on the ground (half-sizes
    rx east, rn north, in world units) at height ``up``, darkened by ``strength`` (0..1) at its middle, fading to nothing
    at its edge and a little beyond. Built as a sheet high overhead that only the light sees. Every outdoor room."""
    sun = unit(np.asarray(sun, float))
    cs = []
    for (x, n, up, rx, rn, s) in spots:
        f = (altitude - up) / -sun[2]
        cs.append((x - sun[0] * f, n - sun[1] * f, rx, rn, s))
    x0 = min(c[0] - 1.6 * c[2] for c in cs); x1 = max(c[0] + 1.6 * c[2] for c in cs)
    n0 = min(c[1] - 1.6 * c[3] for c in cs); n1 = max(c[1] + 1.6 * c[3] for c in cs)
    X, N = np.meshgrid(np.arange(x0, x1 + step, step), np.arange(n0, n1 + step, step))
    o = np.zeros(X.shape)
    for (cx, cn, rx, rn, s) in cs:
        r = np.hypot((X - cx) / rx, (N - cn) / rn) + ragged * (B.fbm(X / 900.0 + seed, N / 900.0, 3, seed) - 0.5) * 2
        o = np.maximum(o, s * smooth((1.35 - r) / 0.8))
    V = np.stack([X, N, np.full(X.shape, altitude)], -1)
    sheet = B.MB()
    quad_grid(sheet, V, np.stack([o, o, o], -1))
    sheet.build(name, mat_gobo(name + "_gobo"), camera=False)


# =========================================================================== the rock
def strata(rng, height, length, **kw):
    """Limestone bedding for a face ``length`` long and ``height`` high: Black Lantern Village's ``Strata`` with this
    cliff's defaults (thick near-level beds in the palette's greys, stepped a hand's breadth, most of them jointed into
    blocks). Any ``Strata`` option may be given."""
    d = dict(band=(110.0, 330.0), out=(-45.0, 62.0), joint=(200.0, 640.0), unjointed=0.2, x0=-300.0, x1=length + 300.0,
             colours=LIME_BEDS, warp=26.0, soft=0.45, joint_depth=46.0, joint_width=18.0, dip=0.0, pinch=60.0, ledge_floor=0.2)
    d.update(kw)
    return A.Strata(B, rng, height, **d)


def _round_line(line, step, corner):
    p = np.asarray(line, float)[:, :2]
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    fine = np.arange(0, arc[-1] + 1e-6, step / 2)
    q = np.stack([np.interp(fine, arc, p[:, i]) for i in range(2)], -1)
    w = int(corner / (step / 2))
    if w >= 1:
        ker = np.hanning(2 * w + 3)[1:-1]
        ker /= ker.sum()
        pad = np.pad(q, ((w, w), (0, 0)), mode="edge")
        q = np.stack([np.convolve(pad[:, i], ker, mode="valid") for i in range(2)], -1)
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    s = np.arange(0, arc[-1] + 1e-6, step)
    return np.stack([np.interp(s, arc, q[:, i]) for i in range(2)], -1), s


def _zigzag(rng, s, spacing, amp):
    xs = [-spacing[1]]
    while xs[-1] < s[-1] + spacing[1]:
        xs.append(xs[-1] + rng.uniform(*spacing))
    return np.interp(s, xs, rng.uniform(-amp, amp, len(xs)))


class Face:
    """What ``cliff`` built: ``line`` (K, 2) and ``nrm`` (K, 2) in plan, ``s`` (K,) the distance along it, ``hs`` (R,) the
    row heights, ``off`` (R, K) how far the face stands out. ``at(s, h)`` -> the point on the face and the way it looks."""

    def __init__(self, line, nrm, s, hs, off, benches):
        self.line, self.nrm, self.s, self.hs, self.off, self.benches = line, nrm, s, hs, off, benches

    def at(self, s, h, out=0.0):
        k = float(np.clip(np.interp(s, self.s, np.arange(len(self.s))), 0, len(self.s) - 1.001))
        r = float(np.clip(np.interp(h, self.hs, np.arange(len(self.hs))), 0, len(self.hs) - 1.001))
        k0, r0 = int(k), int(r)
        fk, fr = k - k0, r - r0
        o = (self.off[r0, k0] * (1 - fk) * (1 - fr) + self.off[r0, k0 + 1] * fk * (1 - fr)
             + self.off[r0 + 1, k0] * (1 - fk) * fr + self.off[r0 + 1, k0 + 1] * fk * fr) + out
        p = self.line[k0] * (1 - fk) + self.line[k0 + 1] * fk
        nn = unit(self.nrm[k0] * (1 - fk) + self.nrm[k0 + 1] * fk)
        return np.array([p[0] + nn[0] * o, p[1] + nn[1] * o, h]), np.array([nn[0], nn[1], 0.0])

    def ledge(self, j, s, inset=0.5):
        """A point on bench ``j``'s top at ``s`` along the face (``inset`` 0 = its lip, 1 = its back), or None where the
        bench has pinched out."""
        hb, wb = self.benches[j]
        k = int(np.clip(np.interp(s, self.s, np.arange(len(self.s))), 0, len(self.s) - 1))
        if wb[k] < 40:
            return None
        h = float(hb[k])
        r = int(np.clip(np.searchsorted(self.hs, h) - 2, 0, len(self.hs) - 1))
        o = self.off[r, k] - wb[k] * inset
        nn = self.nrm[k]
        return np.array([self.line[k, 0] + nn[0] * o, self.line[k, 1] + nn[1] * o, h + 4.0])


def cliff(mb, rng, line, foot, top, *, side="left", hang=False, st=None, batter=0.14, benches=(), bench_w=(110.0, 280.0),
          facets=(320.0, 900.0), relief=110.0, step=18.0, corner=90.0, mist=None, shade=None, lichen=0.4, streaks=0.5,
          value=1.0, keep=None, pin=140.0, pin_top=0.0, mat="rock", piece=0):
    """A limestone face in beds and joints along a plan line (every room with a cliff).

    ``line``    plan points [(east, north), ...]; its corners are rounded over ``corner`` units
    ``foot``, ``top``  the face's lowest and highest heights: a number, or a function (x, n) -> heights along the line
                (a wall that rises from terraces at several levels gives its foot as a function)
    ``side``    'left' or 'right': which side of the line (walking it first point to last) the face looks toward
    ``hang``    False = a cliff standing on its foot, leaning back as it rises; True = a cliff hanging below a lip,
                standing further out as it falls
    ``st``      the bedding (``strata``); made here if not given
    ``batter``  how much it leans, units out per unit of height
    ``benches`` heights (about) of ledges where the face steps back, each snapped to a bed's top; they come and go along
                the face and are ``bench_w`` wide. Use them: a face is planes, ledges and cracks, not a curtain
    ``facets``, ``relief``  the face's big planes: a break every ``facets`` units, standing ``relief`` in or out
    ``mist``    (z_rock, z_mist): the rock is itself above z_rock and wholly the Mist's own colour at z_mist (uv.y of
                'rock'). For a face whose foot the camera sees enter the Mist: run its foot down below ``mist_sea``'s
                'foot' height, give ``mist_fade(level)`` here, name points along its foot in ``mist_sea(feet=)``, and
                put ``mist_foot`` lumps along it. Then it has no outline where it goes in
    ``shade``   (h0, h1, amount): cooled and darkened toward the palette's shade from h0 down to h1 (under a lip)
    ``lichen``, ``streaks``  0..1: ochre and grey-green lichen patches; dark rain streaks running down from the ledges
    ``value``   scales its colour (a far face a little paler: > 1)
    ``keep``    a function (x, n, h) -> bool for the quads to build (to leave a doorway open)
    ``pin``     a hanging cliff's relief grows from nothing over this far below its lip, so its top edge is the line itself
                and meets the floor's edge with no gap
    ``pin_top`` the same for a standing cliff's top edge (a low face with a shelf on top of it: the shelf's ground then
                starts at the line, set back by ``batter`` times the face's height)
    Returns a ``Face``: ``face.at(s, h)`` puts things on it, ``face.ledge(j, s)`` on its benches."""
    P, s = _round_line(line, step, corner)
    T = np.gradient(P, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
    N = np.stack([-T[:, 1], T[:, 0]], -1) * (1.0 if side == "left" else -1.0)
    ft = np.broadcast_to(np.asarray(foot(P[:, 0], P[:, 1]) if callable(foot) else foot, float), (len(s),)).copy()
    tp = np.broadcast_to(np.asarray(top(P[:, 0], P[:, 1]) if callable(top) else top, float), (len(s),)).copy()
    hmin, hmax = float(ft.min()), float(tp.max())
    hs = np.arange(hmin, hmax + step, step)
    st = st or strata(rng, hmax - hmin, s[-1])
    Sg, H = np.meshgrid(s, hs)
    ref = tp if hang else ft
    off = st.offset(Sg, H - hmin) - batter * (H - ref[None, :])
    # the benches: each follows a bed's top, and its width comes and goes along the face
    bl, tier = [], np.zeros(H.shape, int)
    for j, hb in enumerate(benches):
        kb = int(np.argmin(np.abs(st.beds - (hb - hmin))))
        hbs = st.floor_of(kb, s) + hmin
        wb = rng.uniform(*bench_w) * np.clip(1.7 * B.fbm(s / 800.0 + 5 * j, np.zeros_like(s) + j, 3, 31 + j) - 0.25, 0, 1.2)
        up = smooth((H - hbs[None, :] + step) / (2 * step))
        off = off - wb[None, :] * (up if not hang else up - 1)
        tier += (H > hbs[None, :]).astype(int)
        bl.append((hbs, wb))
    common = _zigzag(rng, s, facets, relief)
    for t in range(len(benches) + 1):
        own = _zigzag(rng, s, facets, relief)
        off = off + np.where(tier == t, (0.55 * common + 0.45 * own)[None, :], 0.0)
    if hang:
        off = off * smooth((tp[None, :] - H) / max(pin, 1.0))
    elif pin_top > 0:
        lean = -batter * (H - ref[None, :])
        off = lean + (off - lean) * smooth((tp[None, :] - H) / pin_top)
    # colour: the beds and their joints, then what the shape says: a ledge's top pale, an undercut dark
    C = st.colour(Sg, H - hmin)
    dO = np.gradient(off, step, axis=0)
    ledge = np.clip(-dO * 0.6 - 0.15, 0, 1)[..., None]
    under = np.clip(dO * 0.5, 0, 1)[..., None]
    crack, shadec = col("rock_crack"), col("rock_shade")
    C = C * (1 + 0.10 * ledge)
    C = lerp(C, crack, 0.6 * under)
    # the parting at each bed's foot and the joints that cut a bed into blocks, drawn dark: what makes it limestone
    kb_, pb_ = st.bed(Sg, H - hmin)
    jd_, _blk, dep_ = st._joints(Sg, H - hmin, kb_, pb_)
    thick = st.beds[kb_ + 1] - st.beds[kb_]
    part = np.clip(1 - pb_ * thick / max(step * 0.9, 12.0), 0, 1) * np.clip(0.3 + 1.5 * B.fbm(Sg / 500.0 + 2, kb_ * 1.7, 2, 41), 0, 1)
    C = lerp(C, crack, (0.5 * part)[..., None])
    C = lerp(C, crack, (0.5 * dep_ * np.clip(1 - jd_ / max(step * 0.7, 10.0), 0, 1))[..., None])
    seed = int(rng.integers(1000))
    C = C * (0.9 + 0.2 * B.fbm(Sg / 900.0 + seed, H / 600.0, 3, seed))[..., None]
    stk = np.zeros(H.shape)
    for _ in range(int(s[-1] / 230.0 * streaks * 2)):
        s0, w, ln = rng.uniform(0, s[-1]), rng.uniform(16, 55), rng.uniform(260, 900)
        if bl and rng.uniform() < 0.7:
            hbs = bl[int(rng.integers(len(bl)))][0]
            t0 = float(np.interp(s0, s, hbs)) - rng.uniform(0, 60)
        else:
            t0 = rng.uniform(hmin + 0.25 * (hmax - hmin), hmax)
        m = (np.clip(1 - np.abs(Sg - s0 - 12 * np.sin(H / 130.0 + s0)) / w, 0, 1) * smooth((t0 - H) / 50.0)
             * np.clip((H - (t0 - ln)) / ln, 0, 1))
        stk = np.maximum(stk, m)
    C = C * (1 - 0.26 * stk[..., None]) + shadec * (0.09 * stk[..., None])
    if lichen > 0:
        pn = B.fbm(Sg / 240.0 + 7, H / 240.0 + seed, 3, seed + 3)
        lm = np.clip((pn - (0.64 - 0.08 * lichen)) * 7, 0, 1) * lichen * (0.55 + 0.45 * np.clip(under[..., 0] * 3 + ledge[..., 0], 0, 1))
        which = (B.fbm(Sg / 520.0, H / 520.0 + 9, 2, seed + 5) > 0.5)[..., None]
        C = lerp(C, np.where(which, B.hexc(LICHEN_OCHRE), B.hexc(LICHEN_GREY)), 0.5 * lm[..., None])
    if shade is not None:
        h0, h1, amt = shade
        t = smooth((h0 - H) / max(h0 - h1, 1.0))[..., None]
        C = lerp(C, shadec * 0.9, amt * t)
    C = C * value
    uvy = np.zeros(H.shape) if mist is None else smooth((mist[0] - H) / max(mist[0] - mist[1], 1.0))
    X, Nn = P[None, :, 0] + N[None, :, 0] * off, P[None, :, 1] + N[None, :, 1] * off
    kq = (0.5 * (H[:-1, :-1] + H[1:, 1:]) >= 0.5 * (ft[:-1] + ft[1:])[None, :] - step) & \
         (0.5 * (H[:-1, :-1] + H[1:, 1:]) <= 0.5 * (tp[:-1] + tp[1:])[None, :] + step)
    if keep is not None:
        kq &= np.asarray(keep(0.5 * (X[:-1, :-1] + X[1:, 1:]), 0.5 * (Nn[:-1, :-1] + Nn[1:, 1:]), 0.5 * (H[:-1, :-1] + H[1:, 1:])), bool)
    A.face_strip(mb(mat, piece), P, N, hs, off, C, uv=np.stack([np.zeros(H.shape), uvy], -1), keep=kq)
    f = Face(P, N, s, hs, off, bl)
    f.rising = not hang
    return f


def pinnacle(mb, rng, base, top, r, *, sides=6, taper=0.5, flat_top=False, far=0.0, mist=None, lean=(0.0, 0.0), segs=30,
             vapour=True, mat="rock", piece=0):
    """A column of the same bedded limestone standing on its own: a far pinnacle in the Mist, a near stack, a jump post
    (``flat_top``). Every outdoor room that looks out.

    ``base`` (x, n, up) its foot's middle (put it below the Mist's surface), ``top`` its height (up), ``r`` its radius
    at the foot, ``taper`` the top's radius as a share of that, ``sides`` how many rough flat faces it has, ``lean``
    (east, north) how far its top stands off its foot.
    ``far`` 0 = near rock. 0.75..0.9 = a FAR pinnacle: that much of it is the colour of far rock in the air (FAR_AIR:
    pale, cool, a little darker than the Mist), so its lit and shaded sides differ by little and it gives distance.
    ``mist`` (z_rock, z_mist): it is itself above z_rock and wholly the Mist's own colour from z_mist down. Give it
    ``mist_fade(level)`` and name the pinnacle in ``mist_sea(feet=)``: then it is already the Mist's colour where it
    meets the Mist's surface, and has no outline there. ``vapour`` puts ``mist_foot``'s lumps round that meeting.
    WHAT WENT WRONG FIRST (the Cloister): a far pinnacle at ``far`` 0.6 that faded toward the Mist's body but met its
    surface 20% rock, under a sun that threw its shadow across the Mist: a grey boulder standing on snow."""
    x0, n0, z0 = base
    Hh = top - z0
    hs = np.linspace(0, Hh, max(10, int(Hh / max(r / 3.5, 14.0))))
    th = np.linspace(0, 2 * math.pi, segs, endpoint=False)
    TH, HH = np.meshgrid(th, hs)
    st = strata(rng, Hh, 2 * math.pi * r, joint=(r * 0.5, r * 1.6), band=(max(r * 0.35, 60.0), max(r * 1.1, 150.0)))
    seg = 2 * math.pi / sides
    ph = rng.uniform(0, seg)
    poly = math.cos(seg / 2) / np.cos(((TH + ph + 0.25 * np.sin(HH / max(r, 1.0) * 0.6)) % seg) - seg / 2)
    f = HH / Hh
    tap = 1 - (1 - taper) * f ** 1.3
    if not flat_top:
        tap = tap * np.sqrt(np.clip(1 - np.clip((f - 0.86) / 0.14, 0, 1) ** 2, 0.02, 1))
    rad = r * tap * (0.72 + 0.28 * poly) + 0.5 * st.offset(TH * r, HH) + 0.14 * r * (B.fbm(TH * 1.6 + 3, HH / (1.8 * r), 3, 5) - 0.5) * 2
    rad = np.maximum(rad, r * 0.06)
    V = np.stack([x0 + lean[0] * f + rad * np.cos(TH), n0 + lean[1] * f + rad * np.sin(TH), z0 + HH], -1)
    C = st.colour(TH * r, HH) * (0.92 + 0.16 * B.fbm(TH * 2.0, HH / 300.0, 2, 9))[..., None]
    foot = np.zeros(HH.shape) if mist is None else smooth((mist[0] - (z0 + HH)) / max(mist[0] - mist[1], 1.0))
    uvy = np.maximum(far, foot)                                  # how far gone into the air
    uvx = (1.0 - foot) if far > 0 else np.zeros(HH.shape)        # into which colour: far rock's above, the Mist's at the foot
    Vc = np.concatenate([V, V[:, :1]], 1)
    Cc = np.concatenate([C, C[:, :1]], 1)
    Uy = np.concatenate([uvy, uvy[:, :1]], 1)
    Ux = np.concatenate([uvx, uvx[:, :1]], 1)
    quad_grid(mb(mat, piece), Vc, Cc, uv=np.stack([Ux, Uy], -1))
    ring = V[-1]
    cv = np.vstack([ring, ring.mean(0, keepdims=True)])
    cc = np.vstack([C[-1] * 1.08, (C[-1] * 1.08).mean(0, keepdims=True)])
    mb(mat, piece).add(cv, cc, tris=[(k, (k + 1) % segs, segs) for k in range(segs)],
                       uv=np.stack([np.full(segs + 1, float(uvx[-1, 0])), np.full(segs + 1, float(uvy[-1, 0]))], -1), smooth=False)
    if mist is not None and vapour:
        mist_foot(mb, rng, (x0, n0, mist[1]), r)
    return V


def rubble(mb, rng, pts, size=(30.0, 90.0), *, moss=0.0, mat="rock", piece=0):
    """Blocks fallen from the cliff (the village's ``rock_block`` in this cliff's greys) at ``pts`` [(x, n, up)]."""
    for p in pts:
        sz = rng.uniform(*size)
        A.rock_block(B, mb, rng, (p[0], p[1], p[2] + sz * 0.3), (sz, sz * rng.uniform(0.6, 1.0), sz * rng.uniform(0.4, 0.7)),
                     piece=piece, colours=LIME_BEDS, mat=mat, moss=moss, cuts=9)


# =========================================================================== the Mist
def _domes(X, N, cell, seed):
    """Round-topped mounds on a jittered grid ``cell`` across: 0 in the creases between them, 1 on their tops."""
    gx, gn = np.floor(X / cell), np.floor(N / cell)
    best = np.full(np.shape(X), 9.0)
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            cx, cn = gx + di, gn + dj
            h1 = np.modf(np.sin(cx * 127.1 + cn * 311.7 + seed) * 43758.5453)[0] % 1.0
            h2 = np.modf(np.sin(cx * 269.5 + cn * 183.3 + seed * 1.7) * 43758.5453)[0] % 1.0
            px, pn = (cx + 0.15 + 0.7 * h1) * cell, (cn + 0.15 + 0.7 * h2) * cell
            best = np.minimum(best, ((X - px) ** 2 + (N - pn) ** 2) / cell ** 2)
    return np.sqrt(np.clip(1 - best / 0.62, 0, 1))


def mist_fade(level, swell=340.0, over=700.0):
    """``(z_rock, z_mist)`` for ``cliff(mist=)`` and ``pinnacle(mist=)``, for rock standing in a ``mist_sea`` at ``level``
    with that ``swell``: the rock is wholly the Mist's colour from just above the height ``mist_sea(feet=)`` holds the
    surface at round a foot, and itself ``over`` higher. Use it, so no rock has an outline where it enters the Mist."""
    z = level + _FOOT * swell
    return (z + 0.25 * swell + over, z + 0.25 * swell)


_FOOT = 1.5        # where the Mist's surface is held round a foot, in swells above its level: about a puff's top


def mist_sea(mb, rng, level, box, *, eye=(0.0, -5000.0), swell=340.0, puff=(2600.0, 1100.0), towers=(), feet=(),
             crease=0.5, top=0.25, form=0.45, sun=SUN, far=(12000.0, 46000.0), step=240.0, haze="#cfd0e2", value=1.0, mat="mist"):
    """The lavender cloud sea far below (STYLE.md, *The Mist*): round-topped puffs of two sizes on long swells and a few
    towers of vapour: ONE quiet lavender surface, its creases a little toward the palette's deep Mist and its tops a
    little toward its sunlit top, pale toward the horizon. Every outdoor room that looks out or down.

    ``level`` its height; ``box`` (x0, n0, x1, n1) what it covers (make it reach wherever the camera sees past the rock:
    the horizon is above the picture on these cameras, so the top of the picture is still the Mist, 40,000 away);
    ``eye`` the camera's plan position (distance fades from it over ``far``); ``swell`` the swells' and puffs' height;
    ``puff`` the two sizes of puff, across (size them for the distance the camera sees it at: about a fifth and a
    tenth of it); ``step`` the mesh's spacing east-west (a third of the small puff at most);
    ``towers`` [(x, n, radius, height)] mounds of vapour rising out of it; ``value`` scales its colour.
    ``feet`` [(x, n, radius)]: where rock stands in it (every pinnacle, stack and cliff foot the camera sees enter it).
    Within the radius, and fading out over 1.5 radii more, the surface is held at one height and at the Mist's plain
    body colour: the height and the colour ``mist_fade`` and the limestone's fade count on, so the rock meets it with
    no line.
    ``crease``, ``top`` how far the creases go toward ``mist_deep`` and the tops toward ``mist_top`` (0..1); ``form`` how
    much of that range a puff's sunward and lee sides take (painted into its colour from ``sun``: see below).
    Returns {'level', 'foot' (the surface's height at a foot), 'fade' (``mist_fade``'s pair)}.

    WHAT MADE THE FIRST ONE SNOW (the Cloister), so the next room does not find it again:
      - long smooth swells alone are snow dunes: the puffs are what make it cloud;
      - it was half lit by the sun, so every pinnacle and the cliff threw a shadow WITH AN EDGE across it: solid ground.
        It glows now and nothing can (``mat_mist``);
      - its tops went all the way to ``mist_top`` and its creases to ``mist_deep`` (``top`` and ``crease`` at 1): after the
        grade the top twentieth of it was white (#f7f4fd). STYLE.md: inside the Mist nothing differs from its neighbour
        by more than a few points of value. At the defaults the lightest of it stays plainly lavender;
      - rock met it at a crisp line, part rock still and darker than the Mist's own glow (``feet``, ``mist_fade``)."""
    x0, n0, x1, n1 = box
    t = np.linspace(0, 1, int(120 + (n1 - n0) / 300.0))
    ns = n0 + (n1 - n0) * t ** 1.7
    xs = np.arange(x0, x1 + step, step)
    X, N = np.meshgrid(xs, ns)
    seed = int(rng.integers(1000))
    wx, wn = 500.0 * (B.fbm(X / 3000.0 + 9, N / 3000.0, 2, seed + 7) - 0.5), 500.0 * (B.fbm(X / 3000.0, N / 3000.0 + 9, 2, seed + 8) - 0.5)
    d1 = _domes(X + wx, (N + wn) * 0.8, puff[0], seed)
    d2 = _domes(X + wx * 0.5 + 0.37 * puff[0], (N + wn * 0.5) * 0.8, puff[1], seed + 5)
    body = 0.62 * d1 + 0.38 * d2 * (0.35 + 0.65 * d1)                 # small puffs ride the big ones' tops
    broad = B.fbm(X / 6500.0 + 3, N / 9000.0 + seed, 3, seed) - 0.5
    tone = 2 * smooth((body - 0.3) / 0.6) - 1 + 0.7 * broad           # -1 a crease .. 0 the body .. 1 a top
    Hh = swell * (2.4 * body - 0.7 + 1.4 * broad)
    for (tx, tn, tr, thh) in towers:
        g = np.exp(-(((X - tx) ** 2 + (N - tn) ** 2) / tr ** 2))
        Hh = Hh + thh * g
        tone = tone + 0.5 * g
    calm = np.zeros(X.shape)
    for (fx, fn, fr) in feet:
        g = smooth(np.clip(1 - (np.hypot(X - fx, N - fn) - fr) / (1.5 * fr), 0, 1))
        Hh = Hh * (1 - g) + _FOOT * swell * g
        calm = np.maximum(calm, g)
    # the sun on the puffs, PAINTED: each puff's side toward the sun a little lighter, its lee a little darker. This is
    # all the light the Mist has (it glows; nothing lights it and nothing shades it), so it has form and no shadow edge
    gx, gn = np.gradient(Hh, xs, axis=1), np.gradient(Hh, ns, axis=0)
    lit = (-sun[0] * -gx - sun[1] * -gn - sun[2]) / np.sqrt(1 + gx * gx + gn * gn) / max(-sun[2], 1e-6) - 1.0
    tone = (tone + form * np.clip(lit * 2.0, -1, 1)) * (1 - calm)
    tone = np.clip(tone, -1, 1)[..., None]
    C = np.where(tone < 0, lerp(col("mist"), col("mist_deep"), crease * -tone), lerp(col("mist"), col("mist_top"), top * tone))
    f = np.clip((np.hypot(X - eye[0], N - eye[1]) - far[0]) / (far[1] - far[0]), 0, 1) ** 0.8
    C = lerp(C, B.hexc(haze), (0.6 * f)[..., None]) * value
    quad_grid(mb(mat, 0), np.stack([X, N, level + Hh], -1), C)
    return {"level": level, "foot": level + _FOOT * swell, "fade": mist_fade(level, swell)}


def mist_wisps(mb, rng, pts, size=(300.0, 700.0), *, shape=(1.0, 0.75, 0.42), colour=None, mat="mist_wisp"):
    """Lumps of vapour with no edge, at ``pts`` [(x, n, up)]: each ``size`` (a radius) east-west, and ``shape`` times
    that east-west, north-south and up. ``colour`` defaults to the Mist's body colour, so a lump lying in the Mist is
    the Mist, and over rock it is a veil. ``mat`` 'mist_wisp' (dense) or 'mist_thin'. They are in the plate: keep them
    clear of the walkable floor's sight lines."""
    pts = np.asarray(pts, float).reshape(-1, 3)
    if not len(pts):
        return
    s_ = rng.uniform(*size, len(pts))
    r = np.stack([s_ * shape[0], s_ * shape[1] * rng.uniform(0.85, 1.15, len(pts)), s_ * shape[2] * rng.uniform(0.8, 1.2, len(pts))], -1)
    c = col("mist") if colour is None else np.asarray(colour, float)
    B.blobs(mb(mat, 0), pts, r, np.broadcast_to(c, (len(pts), 3)), rng, lump=0.12, rings=8, segs=14)


def mist_foot(mb, rng, at, r, *, lumps=6, colour=None):
    """Vapour round a rock's foot where it enters the Mist: a ring of soft lumps of the Mist's own colour round ``at``
    (x, n, up: the foot's middle at the height the rock has become the Mist, ``mist_fade``'s z_mist) for a rock of radius
    ``r``. ``pinnacle`` calls it; call it along a cliff's foot where the camera sees that enter the Mist."""
    at = np.asarray(at, float)
    th = rng.uniform(0, 2 * math.pi) + np.arange(lumps) * 2 * math.pi / lumps + rng.normal(0, 0.25, lumps)
    d = r * rng.uniform(0.75, 1.25, lumps)
    pts = at + np.stack([np.cos(th) * d, np.sin(th) * d, rng.uniform(-0.25, 0.2, lumps) * r], -1)
    mist_wisps(mb, rng, pts, size=(r * 0.85, r * 1.5), shape=(1.0, 0.9, 0.5), colour=colour)


def mist_climb(mb, rng, foot, top, *, width=280.0, thick=1.0, steps=9, colour=None):
    """A wisp climbing a face where the wind lifts the Mist up it (STYLE.md, *The Mist*; on the windward, west faces): a
    plume of overlapping lumps from ``foot`` to ``top`` (x, n, up), ``width`` across at the foot and dense there,
    narrowing and thinning as it rises (all but its lowest third in the thin material). Soft, no edge.

    ``thick`` its east-west size as a share of its north-south one. Leave it round (1): a sheet lying against a
    north-south face is edge-on to a camera that looks north, and draws as a line.
    ``colour`` defaults to a little lighter than the Mist's body (thin vapour in the sun): a wisp of the Mist's own
    colour shows only in front of rock, and against the Mist not at all.
    It is in the plate: keep it beyond the floor's end, where no walker can be behind it on screen."""
    a, b = np.asarray(foot, float), np.asarray(top, float)
    f = (np.arange(steps) + 0.5) / steps
    P = a + (b - a) * f[:, None] + rng.normal(0, width * 0.14, (steps, 3)) * np.array([1.0, 1.0, 0.0])
    w = width * (1.15 - 0.7 * f)
    dz = abs(b[2] - a[2]) / steps
    c = lerp(col("mist"), col("mist_top"), 0.3) if colour is None else np.asarray(colour, float)
    for k in range(steps):
        mist_wisps(mb, rng, [P[k]], size=(w[k] * thick, w[k] * thick), shape=(1.0, 1.0 / thick, 1.25 * dz / (w[k] * thick)),
                   colour=c, mat="mist_wisp" if f[k] < 0.34 else "mist_thin")


# =========================================================================== plants
def bent_pine(mb, rng, base, height, *, wind=WIND, lean=0.7, boughs=5, piece=0, needle="needle", bark="bark"):
    """A wind-bent dwarf pine (the Bells only, none east of the Flag Stair): the trunk rises and is carried downwind,
    its boughs and their flat pads of needles all on the lee side, a dead snag left pointing into the wind.

    ``base`` (x, n, up) where it roots (a wall's joint, a ledge), ``height`` its top above that, ``lean`` how far
    downwind its top is carried as a share of its height, ``boughs`` how many pads. Its crown reaches about
    ``height * (lean + 0.45)`` downwind of the root: keep that clear of walkable floor, or give it a ``piece``."""
    base = np.asarray(base, float)
    w = unit(np.asarray(wind, float) + rng.normal(0, 0.06, 3) * np.array([1, 1, 0]))
    side = np.cross(UP, w)
    t = np.linspace(0, 1, 10)
    P = base + UP * (height * t ** 0.85)[:, None] + w * (lean * height * t ** 2.2)[:, None]
    P = P + side * (0.07 * height * np.sin(t * 5.0 + rng.uniform(0, 6)) * (t > 0.05))[:, None]
    r0 = max(9.0, height * 0.045)
    bc = B.pick(rng, PINE_BARK, 1, 0.08)[0]
    B.tube(mb(bark, piece), np.vstack([base - UP * 30 - w * 20, P[1:]]), r0 * (1 - 0.82 * t) + 2.5, bc, sides=7, rng=rng)

    def at(f):
        return np.array([np.interp(f, t, P[:, i]) for i in range(3)])
    sn = at(0.42)                                             # the snag: a dead stub into the wind
    B.tube(mb(bark, piece), [sn, sn - w * height * 0.16 + UP * height * 0.07, sn - w * height * 0.27 + UP * height * 0.1],
           [r0 * 0.4, r0 * 0.25, 1.5], bc * 1.25, sides=5, cap=False, rng=rng)
    for i in range(boughs):
        f = min(1.0, 0.42 + 0.58 * (i + rng.uniform(0.2, 0.8)) / boughs)
        p0 = at(f)
        a = rng.uniform(-0.6, 0.6)
        d = unit(w * math.cos(a) + side * math.sin(a) + UP * rng.uniform(0.0, 0.22))
        sd = unit(np.cross(UP, d))
        Lb = height * rng.uniform(0.3, 0.5) * (1.15 - 0.45 * f)
        sgm = np.linspace(0, 1, 5)
        pts = p0 + d * (Lb * sgm)[:, None] + UP * (Lb * 0.1 * np.sin(np.pi * sgm))[:, None]
        B.tube(mb(bark, piece), pts, np.linspace(r0 * 0.42 * (1.1 - 0.6 * f) + 2, 2, 5), bc * 0.9, sides=5, cap=False, rng=rng)
        c = p0 + d * Lb * 0.74 + UP * Lb * 0.1
        k = max(90, int(Lb * 0.85))
        q = rng.normal(0, 1, (k, 3)) * np.array([max(Lb * 0.34, 30.0), max(Lb * 0.22, 20.0), max(Lb * 0.075, 8.0)])
        pos = c + q[:, 0:1] * d + q[:, 1:2] * sd + q[:, 2:3] * UP
        ax = unit(d[None] + rng.normal(0, 0.45, (k, 3)) + UP * 0.15)
        ln = rng.uniform(36, 64, k) * max((height / 600.0) ** 0.4, 0.72)
        cl = B.pick(rng, PINE_COLS, k, 0.1) * (0.8 + 0.45 * np.clip(q[:, 2:3] / max(Lb * 0.075, 8.0), -1, 1.2))
        B.leaves(mb(needle, piece), pos, ax, UP + rng.normal(0, 0.3, (k, 3)), ln, ln * 0.3, cl, fold=0.3)


def cushions(mb, rng, pts, size=(16.0, 44.0), *, colours=CUSHION_COLS, piece=0, mat="moss"):
    """Cushion plants and tufts: small round pale-green mounds in cracks and on ledges (STYLE.md, *Plants*: more of them
    in the cracks and none on open floor). ``pts`` [(x, n, up)], ``size`` their radius."""
    pts = np.asarray(pts, float).reshape(-1, 3)
    if not len(pts):
        return
    s = rng.uniform(*size, len(pts))
    r = np.stack([s, s * rng.uniform(0.8, 1.0, len(pts)), s * rng.uniform(0.45, 0.65, len(pts))], -1)
    B.blobs(mb(mat, piece), pts + UP * (r[:, 2:3] * 0.35), r, B.pick(rng, list(colours), len(pts), 0.08), rng, lump=0.18, rings=5, segs=8)


def moss_line(mb, rng, pts, *, width=40.0, density=1.0, ferns=0.25, fern_size=(40.0, 75.0), normal=UP, piece=0):
    """Moss and fern along a line: where the water is and nowhere else (under a fog net, along a channel, round a
    cistern). ``pts`` [(x, n, up)] the line; ``width`` how far the moss strays from it; ``density`` pads per 11 units;
    ``ferns`` ferns per 100 units; ``normal`` the way the mossy surface faces (up for a floor; a wall's way for a wall,
    where it draws no ferns)."""
    p = np.asarray(pts, float).reshape(-1, 3)
    seg = np.linalg.norm(np.diff(p, axis=0), axis=1)
    arc = np.concatenate([[0], np.cumsum(seg)])
    k = max(2, int(arc[-1] / 11.0 * density))
    ss = np.sort(rng.uniform(0, arc[-1], k))
    c = np.stack([np.interp(ss, arc, p[:, i]) for i in range(3)], -1)
    nn = unit(np.asarray(normal, float))
    tan = unit(p[-1] - p[0])
    acr = unit(np.cross(nn, tan))
    c = c + acr * rng.normal(0, width * 0.35, (k, 1)) + nn * 3.0
    pads(mb("moss", piece), c, rng.uniform(4, 10, k), rng.uniform(1.5, 3.5, k), nn, B.pick(rng, MOSS_COLS, k, 0.12), rng, lump=0.15)
    if abs(nn[2]) > 0.8:
        for _ in range(int(arc[-1] / 100.0 * ferns + rng.uniform())):
            sf = rng.uniform(0, arc[-1])
            b = np.array([np.interp(sf, arc, p[:, i]) for i in range(3)]) + acr * rng.normal(0, width * 0.3)
            A.fern(B, mb, rng, b, rng.uniform(*fern_size), fronds=int(rng.integers(5, 8)), piece=piece)


def moss_streak(mb, rng, top, length, width, out, *, density=1.0, piece=0):
    """Moss down a wall where water runs over it: a ragged streak from ``top`` (x, n, up) ``length`` down the face, ``width``
    wide at the top and narrowing, on a wall that faces ``out`` (a plan unit vector)."""
    o = np.array([out[0], out[1], 0.0])
    along = np.cross(UP, o)
    k = max(8, int(length * width / 60.0 * density))
    f = rng.uniform(0, 1, k) ** 0.8
    c = (np.asarray(top, float) - UP * (length * f)[:, None] + along * (rng.normal(0, 0.3, k) * width * (1 - 0.6 * f))[:, None]
         + o * 3.0)
    pads(mb("moss", piece), c, rng.uniform(3.5, 9, k), rng.uniform(1.2, 2.6, k), o, B.pick(rng, MOSS_COLS, k, 0.14) * (1 - 0.3 * f[:, None]), rng,
         lump=0.15, rings=3, segs=6)


# =========================================================================== dressed stone of two ages
def _wall_frame(a, b):
    a, b = np.asarray(a, float)[:2], np.asarray(b, float)[:2]
    L = float(np.linalg.norm(b - a))
    al = np.array([(b[0] - a[0]) / L, (b[1] - a[1]) / L, 0.0])
    return np.array([a[0], a[1], 0.0]), al, np.cross(al, UP), L


def _hooded(mb_, o, right, up, out, w, h, colour, rel=5.0):
    """One worn hooded figure in low relief: a pointed hood over sloped shoulders."""
    prof = np.array([(-0.34, 0.0), (-0.38, 0.42), (-0.27, 0.6), (-0.2, 0.8), (0.0, 1.0), (0.2, 0.8), (0.27, 0.6), (0.38, 0.42),
                     (0.34, 0.0)])
    P = o + right * (prof[:, 0:1] * w) + up * (prof[:, 1:2] * h)
    k = len(P)
    v = np.vstack([P + out * rel, P, [o + up * 0.42 * h + out * rel]])
    tris = [(i, i + 1, 2 * k) for i in range(k - 1)]
    quads = [(k + i, k + i + 1, i + 1, i) for i in range(k - 1)]
    mb_.add(v, colour, tris=tris, quads=quads, smooth=False)
    f = o + up * 0.7 * h + out * (rel + 1.0)                    # the hood's dark opening
    mb_.add([f - right * 0.07 * w, f - up * 0.1 * h, f + right * 0.07 * w, f + up * 0.08 * h], colour * 0.62, quads=[(0, 1, 2, 3)])


def masonry(mb, rng, a, b, lo, hi, *, age="monk", course=(72.0, 112.0), block=(110.0, 240.0), proud=9.0, bevel=7.0,
            damp=(), carve=None, lichen=0.35, mat="dressed", piece=0):
    """A wall's face in dressed stone of one of the two ages (STYLE.md, *The Bells' kit*): ``age='monk'`` the monks' old,
    plain, squared blocks of the cliff's own rock, lichen-crusted, each a little out of true; ``age='bur'`` the
    Burmecians' newer, bluer, smoother ashlar with tight joints. The Bells' rooms.

    The face runs from plan point ``a`` to ``b`` and LOOKS TO THE RIGHT of that direction (west to east = it faces
    south); it stands from ``lo`` to ``hi``. ``course`` and ``block`` are the ranges of course height and block length;
    ``proud`` how far a block's face stands out of the wall's plane (the joints are real, and take the raking light);
    ``damp`` [(s0, s1, strength)] stretches (distances from ``a``) where water runs: dark and greening;
    ``carve`` (course index from the bottom, s0, s1): that course carries the monks' worn frieze of hooded figures;
    ``lichen`` 0..1: how many small dull crusts of it lie on the face (about one per 30,000 square units at 1): each a
    few flat blotches 5 to 14 across, in LICHEN_GREY or LICHEN_OCHRE mixed into the stone, lying within a block or
    across a joint. Lichen is never a block's own colour: the first walls tinted whole blocks toward the palette's
    ochre, and two of them were the loudest stones in the picture.
    Cap it with ``scallop_coping``."""
    o, al, out, L = _wall_frame(a, b)
    pal = MONK_STONE if age == "monk" else BUR_STONE
    if age != "monk":
        course, block, proud, bevel, lichen = (course[0] * 0.8, course[1] * 0.8), block, proud * 0.6, bevel * 0.6, 0.0
    zs = [lo]
    while zs[-1] < hi - course[0] * 0.6:
        zs.append(zs[-1] + rng.uniform(*course))
    zs = np.array(zs + [hi]) if hi - zs[-1] > course[0] * 0.45 else np.array(zs[:-1] + [hi])
    zs = lo + (zs - lo) * (hi - lo) / (zs[-1] - lo)
    crack = col("rock_crack")
    mb(mat, piece).add([o + al * 0 - out * 1 + UP * lo, o + al * L - out * 1 + UP * lo, o + al * L - out * 1 + UP * hi,
                        o - out * 1 + UP * hi], crack * 0.9, quads=[(0, 1, 2, 3)])
    V, Cc, Q = [], [], []
    g = 2.2 if age == "monk" else 1.2
    for ci in range(len(zs) - 1):
        z0, z1 = zs[ci], zs[ci + 1]
        s = -rng.uniform(0, block[0])
        while s < L:
            ln = rng.uniform(*block)
            s0, s1 = max(s, 0.0), min(s + ln, L)
            s += ln
            if s1 - s0 < 12:
                continue
            c = B.pick(rng, pal, 1, 0.045)[0]
            sm = 0.5 * (s0 + s1)
            for (d0, d1, ds) in damp:
                if d0 - 40 < sm < d1 + 40:
                    c = lerp(c, B.hexc("#3f4a48"), 0.72 * ds * rng.uniform(0.75, 1.0))
            c = c * (1.0 - 0.10 * (ci == 0))                     # the foot course a little darker: splash and dust
            pr = proud + rng.uniform(-0.3, 0.5) * proud
            bv = min(bevel, (s1 - s0) * 0.2)
            base = len(V)
            for (ss, zz, oo) in ((s0 + g, z0 + g, 0.0), (s1 - g, z0 + g, 0.0), (s1 - g, z1 - g, 0.0), (s0 + g, z1 - g, 0.0),
                                 (s0 + g + bv, z0 + g + bv, pr), (s1 - g - bv, z0 + g + bv, pr), (s1 - g - bv, z1 - g - bv, pr),
                                 (s0 + g + bv, z1 - g - bv, pr)):
                V.append(o + al * ss + out * oo + UP * zz)
            Cc += [c * 0.8] * 4 + [c] * 4
            Q += [(base + 4, base + 5, base + 6, base + 7), (base, base + 1, base + 5, base + 4), (base + 1, base + 2, base + 6, base + 5),
                  (base + 2, base + 3, base + 7, base + 6), (base + 3, base, base + 4, base + 7)]
            if carve is not None and ci == carve[0] and carve[1] <= sm <= carve[2] and (s1 - s0) > 70:
                fh = (z1 - z0) * 0.8
                k = max(1, int((s1 - s0 - 2 * bv) / (fh * 0.7)))
                for j in range(k):
                    fo = o + al * (s0 + (s1 - s0) * (j + 0.5) / k) + out * pr + UP * (z0 + g + bv + 2)
                    _hooded(mb(mat, piece), fo, al, UP, out, fh * 0.62, fh, c * 1.06)
    mb(mat, piece).add(np.array(V), np.array(Cc), quads=Q, smooth=False)
    # lichen: small dull crusts, within a block or across a joint. Never a block's own colour: the first walls tinted
    # whole blocks with the palette's ochre, and one of them was the loudest stone in the picture
    for _ in range(int(L * (hi - lo) / 30000.0 * lichen * rng.uniform(0.7, 1.3) + rng.uniform()) if lichen > 0 else 0):
        k = int(rng.integers(3, 8))
        cs = np.stack([np.clip(rng.uniform(0, L) + rng.normal(0, 13, k), 3, L - 3), np.clip(rng.uniform(lo, hi) + rng.normal(0, 9, k), lo + 3, hi - 3)], -1)
        lc = lerp(B.pick(rng, pal, 1, 0.03)[0], B.hexc(LICHEN_GREY if rng.uniform() < 0.65 else LICHEN_OCHRE), rng.uniform(0.45, 0.8))
        pads(mb(mat, piece), o + al * cs[:, :1] + out * (proud * 1.5 + 1.0) + UP * cs[:, 1:2], rng.uniform(5, 14, k), 1.2, out,
             lc * rng.uniform(0.94, 1.05, (k, 1)), rng, lump=0.3, rings=3, segs=6)


def scallop_coping(mb, rng, a, b, top, *, slab=30.0, lobe=80.0, proud=26.0, back=40.0, drops=True, mat="dressed", piece=0):
    """The Burmecians' scalloped coping in their bluer stone, cut over the monks' wall: a rounded slab along the wall's
    top and under it a row of hanging half-round lobes, each with a raindrop cut in it. From ``a`` to ``b`` (the wall's
    plane; it looks to the right, as ``masonry``), its top at ``top``. ``slab`` the slab's thickness, ``lobe`` a
    lobe's width, ``proud`` how far it stands out of the wall, ``back`` how far the slab runs back over the wall's top.
    Keep ``top`` within about 15 of the floor behind it: a coping that stands up hides a walker's feet."""
    o, al, out, L = _wall_frame(a, b)
    cb = B.pick(rng, BUR_STONE, 1, 0.04)[0]
    A.box(mb(mat, piece), o + al * L / 2 + out * (proud - back) / 2 + UP * (top - slab / 2), (L, proud + back, slab), cb * 1.04,
          R=np.stack([al, out, UP], -1))
    B.tube(mb(mat, piece), [o + out * proud + UP * (top - slab * 0.45), o + al * L + out * proud + UP * (top - slab * 0.45)],
           slab * 0.5, cb * 1.08, sides=8, cap=True)
    k = max(1, int(round(L / lobe)))
    lw = L / k
    th = np.linspace(math.pi, 2 * math.pi, 9)
    for i in range(k):
        c = B.pick(rng, BUR_STONE, 1, 0.06)[0]
        ctr = o + al * (i + 0.5) * lw + UP * (top - slab)
        arc = ctr + al * (np.cos(th) * lw * 0.46)[:, None] + UP * (np.sin(th) * lw * 0.46)[:, None]
        f, bk = arc + out * (proud - 6), arc + out * 0.0
        v = np.vstack([f, bk, [ctr + out * (proud - 6)]])
        tris = [(j + 1, j, 18) for j in range(8)]
        quads = [(j, j + 1, 9 + j + 1, 9 + j) for j in range(8)]
        mb(mat, piece).add(v, np.vstack([np.broadcast_to(c, (9, 3)), np.broadcast_to(c * 0.72, (9, 3)), [c]]), tris=tris, quads=quads,
                           smooth=False)
        if drops:
            d0 = ctr + out * (proud - 4.5) - UP * lw * 0.2
            mb(mat, piece).add([d0 + UP * lw * 0.13, d0 - al * lw * 0.07 - UP * lw * 0.02, d0 - UP * lw * 0.1, d0 + al * lw * 0.07 - UP * lw * 0.02],
                               c * 0.55, quads=[(0, 1, 2, 3)])


def stair(mb, rng, a, b, h0, h1, half_width, *, steps=None, base=None, cheek=(40.0, 46.0), cheek_cap=None, age="monk",
          mat="dressed", piece=0):
    """A flight of stone steps that reads as a stair: a lit tread, a darker riser with a line of shade under each nosing,
    a worn pale stripe up the middle (STYLE.md, *The rock*). Every room with steps.

    From plan point ``a`` (the LOWER end) at height ``h0`` to ``b`` at ``h1``, ``half_width`` either side: the plan's ``P.stair``
    arguments, so the treads lie along the ramp the walkmesh climbs (each tread's top is the ramp's height at its
    middle). ``steps`` how many treads (default: a rise of about 62); ``base`` how far down the block is solid (default
    40 below the lower end); ``cheek`` (width, height above the nosings) of the side walls, or None; ``cheek_cap`` the
    height the cheeks never pass (the floor beside a flight cut into a terrace, so they end flush with it)."""
    a, b = np.asarray(a, float)[:2], np.asarray(b, float)[:2]
    run = b - a
    L = float(np.linalg.norm(run))
    d = np.array([run[0] / L, run[1] / L, 0.0])
    sd = np.cross(UP, d)                                        # to the climber's left
    k = steps or max(2, int(round(abs(h1 - h0) / 62.0)))
    lo = min(h0, h1) - 40.0 if base is None else base
    pal = MONK_STONE if age == "monk" else BUR_STONE
    o = np.array([a[0], a[1], 0.0])
    m = mb(mat, piece)
    us = np.array([-1.0, -0.42, 0.42, 1.0]) * half_width
    for i in range(k):
        t0, t1 = i / k, (i + 1) / k
        top = h0 + (h1 - h0) * (i + 0.5) / k
        prev = h0 + (h1 - h0) * (i - 0.5) / k if i else h0
        c = B.pick(rng, pal, 1, 0.05)[0]
        worn = np.array([1.0, 1.13, 1.13, 1.0])[:, None]
        n0, n1 = t0 * L - 6.0, t1 * L                                 # the nosing overhangs the riser below it
        tv = np.array([o + d * nn + sd * u + UP * top for nn in (n0, n1) for u in us])
        m.add(tv, np.vstack([c * worn * 1.05, c * worn * 1.05]), quads=[(j, j + 1, j + 5, j + 4) for j in range(3)], smooth=False)
        rv = np.array([o + d * (t0 * L) + sd * u + UP * z for z in (min(prev, top) - 2, top - 9, top) for u in (-half_width, half_width)])
        rc = np.vstack([[c * 0.74] * 2, [c * 0.6] * 2, [c * 0.5] * 2])
        m.add(rv, rc, quads=[(0, 1, 3, 2), (2, 3, 5, 4)] if h1 > h0 else [(1, 0, 2, 3), (3, 2, 4, 5)], smooth=False)
        for sgn in (-1, 1):                                           # the block's flanks, down to its base
            fv = [o + d * (t0 * L) + sd * sgn * half_width + UP * lo, o + d * (t1 * L) + sd * sgn * half_width + UP * lo,
                  o + d * (t1 * L) + sd * sgn * half_width + UP * top, o + d * (t0 * L) + sd * sgn * half_width + UP * top]
            m.add(fv, c * 0.82, quads=[(0, 1, 2, 3) if sgn < 0 else (3, 2, 1, 0)], smooth=False)
        if cheek:
            cw, chh = cheek
            ctop = top + chh if cheek_cap is None else min(top + chh, cheek_cap)
            for sgn in (-1, 1):
                cc = B.pick(rng, pal, 1, 0.06)[0]
                A.box(m, o + d * ((t0 + t1) / 2 * L) + sd * sgn * (half_width + cw / 2) + UP * ((lo + ctop) / 2), (L / k + 1.0, cw, ctop - lo),
                      cc * 0.98, R=np.stack([d, sd, UP], -1))
    last = h0 + (h1 - h0) * (k - 0.5) / k                              # the last riser, up to the floor the flight reaches
    c = B.pick(rng, pal, 1, 0.05)[0]
    m.add([o + d * L + sd * u + UP * z for z in (last - 2, h1 - 9, h1) for u in (-half_width, half_width)],
          np.vstack([[c * 0.74] * 2, [c * 0.6] * 2, [c * 0.5] * 2]), quads=[(0, 1, 3, 2), (2, 3, 5, 4)], smooth=False)
    return k


def kerb(mb, rng, a, b, top, *, inner=34.0, outer=34.0, stone=(120.0, 230.0), thick=10.0, age="monk", mat="dressed", piece=0):
    """Flat kerb stones along a floor's edge over a drop (the lip of a terrace above a cliff): a row of slabs from plan
    point ``a`` to ``b``, their tops at ``top`` (give the floor's height plus 2: it must not stand up), lying ``inner`` onto
    the floor and ``outer`` out over the edge (the edge's outside is to the right of a -> b, as ``masonry``). It covers the
    seam between a floor's mesh and the cliff or wall below it."""
    o, al, out, L = _wall_frame(a, b)
    pal = MONK_STONE if age == "monk" else BUR_STONE
    s = 0.0
    while s < L:
        ln = min(rng.uniform(*stone), L - s)
        c = B.pick(rng, pal, 1, 0.06)[0] * 1.04
        A.box(mb(mat, piece), o + al * (s + ln / 2) + out * (outer - inner) / 2 + UP * (top - thick / 2), (ln - 3.0, inner + outer, thick), c,
              R=np.stack([al, out, UP], -1))
        s += ln


def floor_colour(X, N, *, damp=None, worn=None, grime=None, seed=3):
    """A terrace floor's vertex colour for the 'paving' material: the monks' flags, the cliff's own rock a shade paler
    on their worn tops, mottled, dustier in broad patches. ``damp`` (same shape as X, 0..1) darkens and cools it where
    water runs (under a net, along a channel); ``worn`` (0..1) pales it where feet go (the ways between stairs and doors);
    ``grime`` (0..1) darkens it in corners and along walls' feet. Returns (..., 3)."""
    X, N = np.asarray(X, float), np.asarray(N, float)
    m = B.fbm(X / 420.0 + seed, N / 420.0 + 2, 3, seed)[..., None]
    c = lerp(B.hexc("#c7c0b1"), B.hexc("#b8b0a2"), m)
    c = c * (0.94 + 0.12 * B.fbm(X / 90.0, N / 90.0 + seed, 2, seed + 4))[..., None]
    if worn is not None:
        c = c * (1 + 0.09 * np.clip(worn, 0, 1))[..., None]
    if grime is not None:
        c = lerp(c, B.hexc("#8c887e"), (0.4 * np.clip(grime, 0, 1))[..., None])
    if damp is not None:
        c = lerp(c, B.hexc("#4a524f"), (0.7 * np.clip(damp, 0, 1))[..., None])
    return c


# =========================================================================== Burmecian pieces
_KEEL = np.array([(1.0, 0.0), (0.99, 0.18), (0.9, 0.42), (0.68, 0.62), (0.4, 0.76), (0.18, 0.88), (0.0, 1.0)])


def keel_width(u):
    """A keel arch's half-width (as a share of the opening's) at ``u`` = 0 (the spring) .. 1 (the point)."""
    uu = np.linspace(0, 1, 41)
    w = np.interp(uu, _KEEL[:, 1], _KEEL[:, 0])
    for _ in range(3):
        w[1:-1] = 0.25 * w[:-2] + 0.5 * w[1:-1] + 0.25 * w[2:]
    return np.interp(u, uu, w)


def keel_outline(width, height, spring=0.6, n=14):
    """The opening of a keel arch as (across, up) points from its left foot over the point to its right foot."""
    hs = height * spring
    u = np.linspace(0, 1, n)
    right = np.stack([keel_width(u) * width / 2, hs + u * (height - hs)], -1)        # the right spring up to the point
    left = right * np.array([-1.0, 1.0])                                              # the left spring up to the point
    return np.vstack([[(-width / 2, 0.0)], left, right[::-1][1:], [(width / 2, 0.0)]])


def keel_arch(mb, rng, centre, out, width, height, *, jamb=70.0, depth=60.0, reveal=0.0, spring=0.6, age="bur", fill_to=None,
              fill=None, mat="dressed", piece=0):
    """The Burmecian keel arch: upright jambs, a head that swells and then draws up to a point, in a band of their bluer
    stone standing proud of the wall, with the opening's reveal behind it. Doors, gates and niches (the Bells' rooms; the
    monastery's lower gate as the Lift Landing and the Flag Stair see it).

    ``centre`` (x, n, up) the middle of the opening's sill ON THE WALL'S FACE (the arch stands in front of the wall, which
    needs no hole cut in it); ``out`` the plan unit vector the opening faces; ``width`` x ``height`` the opening (to its
    point); ``jamb`` the band's width; ``depth`` how far the band stands out of the wall (its inner sides, the opening's
    reveal, are that deep); ``reveal`` how much further the sides run back behind the wall's face (a free-standing gate);
    ``fill`` a colour: the opening is filled with it on the wall's face (the dark of a doorway, a niche's back; None =
    open); ``fill_to`` a height: the wall round the head is filled in, flush behind the band, up to it (a free-standing
    gate). Returns {'o', 'right', 'out', 'outline', 'height_at'}."""
    o = np.asarray(centre, float)
    ou = np.array([out[0], out[1], 0.0])
    right = np.cross(UP, ou)                                     # to the viewer's right when looking at the face
    inn = keel_outline(width, height, spring)
    hs = height * spring
    sc = 1 + jamb / (width / 2)
    outr = np.stack([inn[:, 0] * sc, np.where(inn[:, 1] > hs, hs + (inn[:, 1] - hs) * (1 + 1.3 * jamb / max(height - hs, 1.0)), inn[:, 1])], -1)

    def P(q, dep):
        return o + right * q[:, 0:1] + UP * q[:, 1:2] + ou * dep
    pal = BUR_STONE if age == "bur" else MONK_STONE
    k = len(inn)
    cols = B.pick(rng, pal, k, 0.05)
    m = mb(mat, piece)
    for i in range(k - 1):
        c = cols[i]
        v = np.vstack([P(inn[i:i + 2], depth), P(outr[i:i + 2], depth), P(inn[i:i + 2], -reveal), P(outr[i:i + 2], 0.0)])
        m.add(v, np.vstack([[c] * 4, [c * 0.7] * 2, [c * 0.85] * 2]), quads=[(0, 1, 3, 2), (4, 5, 1, 0), (2, 3, 7, 6)], smooth=False)
    if fill is not None:
        fv = np.vstack([P(inn, 1.5), P(np.array([[0.0, hs * 0.5]]), 1.5)])
        mb("dark", piece).add(fv, np.asarray(fill, float), tris=[(i, i + 1, k) for i in range(k - 1)] + [(k - 1, 0, k)], smooth=False)
    if fill_to is not None:
        fc = B.pick(rng, pal, 1, 0.04)[0] * 0.92
        for i in range(k - 1):
            q = outr[i:i + 2]
            if q[:, 1].max() < fill_to:
                top = np.stack([q[:, 0], np.full(2, fill_to)], -1)
                m.add(np.vstack([P(q, 2.0), P(top, 2.0)]), fc, quads=[(0, 1, 3, 2)], smooth=False)
    kb = cols[0] * 1.1                                            # a boss at the point
    B.blobs(m, [P(outr[[k // 2]], depth * 0.8)[0] + UP * 6], (jamb * 0.26, jamb * 0.2, jamb * 0.42), kb, rng, lump=0.05, rings=6, segs=8)

    us = np.linspace(0, 1, 60)
    ws = keel_width(us)

    def height_at(x):
        """the opening's height at ``x`` across from its middle"""
        return float(hs + (height - hs) * np.interp(min(abs(x) * 2 / width, 1.0), ws[::-1], us[::-1]))
    return {"o": o, "right": right, "out": ou, "outline": inn, "height_at": height_at}


def bur_door(mb, rng, centre, out, *, width=420.0, height=720.0, open_deg=0.0, jamb=70.0, lamp=True, step=True, piece=0):
    """The Burmecian door (STYLE.md, *The Bells' kit*): the keel arch, a plank door in Burmecian blue with bronze studs
    and strap hinges, a lamp niche over its point, a doorstep. ``open_deg`` 0 = shut; more swings the leaf inward on its
    left jamb and shows the dark inside (a doorway the player uses: 60 to 80). ``centre``, ``out``, ``width``, ``height``,
    ``jamb`` as ``keel_arch``. Returns keel_arch's frame, with 'lamp' (the niche's flame) when it has one."""
    fr = keel_arch(mb, rng, centre, out, width, height, jamb=jamb, fill=B.hexc("#0c0e16"), piece=piece)
    o, right, ou = fr["o"], fr["right"], fr["out"]
    rec = -8.0                                                    # the leaf hangs just in front of the dark
    n = 6
    pw = width / n
    ang = math.radians(open_deg)
    hinge = o - right * (width / 2)
    ld = right * math.cos(ang)                                    # the leaf swung inward, as the viewer sees it: foreshortened,
                                                                  # flat in the opening (nothing of a door stands out over the floor)
    cl = B.pick(rng, BLUE_CLOTH, n, 0.07)
    m = mb("wood", piece)
    for i in range(n):
        x0, x1 = i * pw + 3, (i + 1) * pw - 1
        h0, h1 = fr["height_at"](x0 - width / 2) - 6, fr["height_at"](x1 - width / 2) - 6
        base = hinge - ou * rec
        v = [base + ld * x0 + UP * 4, base + ld * x1 + UP * 4, base + ld * x1 + UP * h1, base + ld * x0 + UP * h0]
        m.add(v, cl[i] * (0.8 if open_deg > 30 else 1.0), quads=[(0, 1, 2, 3)], uv=[(0, i), (0, i + 0.3), (h1 / 100, i + 0.3), (h0 / 100, i)], smooth=False)
    studs, bands = [], (0.16, 0.42, 0.68)
    for bf in bands:
        zz = height * bf
        B.tube(mb("bronze", piece), [hinge - ou * (rec - 3) + ld * 6 + UP * zz, hinge - ou * (rec - 3) + ld * (width * 0.8) + UP * zz], 7.0,
               col("bronze") * 1.3, sides=4, cap=True)
        for i in range(n):
            studs.append(hinge - ou * (rec - 6) + ld * ((i + 0.5) * pw) + UP * (zz + 26))
    B.blobs(mb("bronze", piece), np.array(studs), (7.5, 7.5, 7.5), B.hexc("#b08a3a"), rng, lump=0.05, rings=4, segs=6)
    if step:
        A.box(mb("dressed", piece), o + ou * 60 + UP * -8, (width + 2 * jamb + 60, 150, 30), B.pick(rng, BUR_STONE, 1, 0.04)[0] * 1.05,
              R=np.stack([right, ou, UP], -1))
    if lamp:
        fr["lamp"] = lamp_niche(mb, rng, o + UP * (height + 1.3 * jamb + 55), out, piece=piece)
    return fr


def lamp_niche(mb, rng, at, out, *, w=110.0, h=150.0, lit=True, piece=0):
    """A Burmecian lamp: a small oil flame in a brass bowl in a stone niche (STYLE.md: warm, weak; outdoors in this sun
    it is a prop, not a light). ``at`` (x, n, up) the niche's sill on the wall's plane, ``out`` the way it faces.
    Returns the flame's place."""
    at = np.asarray(at, float)
    fr = keel_arch(mb, rng, at, out, w, h, jamb=30.0, depth=44.0, fill=B.hexc("#2a2620"), piece=piece)
    o, right, ou = fr["o"], fr["right"], fr["out"]
    A.box(mb("dressed", piece), o + ou * 6 - UP * 12, (w + 80, 70, 24), B.pick(rng, BUR_STONE, 1, 0.04)[0], R=np.stack([right, ou, UP], -1))
    p = o + ou * 24
    B.lathe(mb("bronze", piece), [(6, 0), (26, 8), (30, 20), (24, 24)], tuple(p), B.hexc("#b08a3a"), segs=10)
    f = p + UP * 34
    if lit:
        B.blobs(mb("flame", piece), [f], (9, 9, 17), B.hexc(PAL["lamp"]), rng, lump=0.1, rings=5, segs=7)
    return f


def _scales(mb_, base, axis, normal, length, width, colours):
    """M roof tiles, each a tongue with a rounded tip: ``base`` (M, 3) the middle of its upper edge, ``axis`` down the
    slope, ``normal`` the roof's."""
    p = np.asarray(base, float).reshape(-1, 3)
    M = len(p)
    Ax = unit(np.broadcast_to(np.asarray(axis, float), (M, 3)))
    S = unit(np.cross(Ax, np.broadcast_to(np.asarray(normal, float), (M, 3))))
    Nn = unit(np.cross(S, Ax))
    Ln = np.broadcast_to(np.asarray(length, float), (M,))[:, None]
    Wd = np.broadcast_to(np.asarray(width, float), (M,))[:, None]
    lift = Ln * 0.09
    v = np.stack([p - S * Wd * 0.5, p + S * Wd * 0.5,
                  p + Ax * Ln * 0.62 + S * Wd * 0.5 + Nn * lift * 0.7, p + Ax * Ln * 0.62 - S * Wd * 0.5 + Nn * lift * 0.7,
                  p + Ax * Ln * 0.9 + S * Wd * 0.3 + Nn * lift, p + Ax * Ln * 0.9 - S * Wd * 0.3 + Nn * lift,
                  p + Ax * Ln + Nn * lift], 1)
    q = np.array([(0, 1, 2, 3), (3, 2, 4, 5)])
    t = np.array([(5, 4, 6)])
    off = (np.arange(M) * 7)[:, None, None]
    colours = np.asarray(colours, float)
    cc = np.broadcast_to(colours, (M, 3)) if colours.ndim == 1 else colours
    shade = np.array([0.8, 0.8, 1.0, 1.0, 1.08, 1.08, 1.14])
    mb_.add(v.reshape(-1, 3), (cc[:, None, :] * shade[None, :, None]).reshape(-1, 3), tris=(t[None] + off).reshape(-1, 3),
            quads=(q[None] + off).reshape(-1, 4), smooth=False)


def tile_cap(mb, rng, centre, half, height, *, profile="keel", box=2.0, scale=44.0, finial=True, eave=14.0, piece=0, mat="tile"):
    """A Burmecian cap or little roof: fish-scale tile in slate-teal courses, a teardrop finial (STYLE.md: the blockout's
    purple pyramids become these). Gate posts, a bell frame's roof, a tower's cap, any Burmecian roof.

    ``centre`` (x, n, up) the middle of its foot; ``half`` its half-size at the foot, a number (round) or (east, north);
    ``height`` to its point; ``profile`` 'keel' (swelling, then drawn up to a point, as their arches are) or 'cone';
    ``box`` 2 = round in plan, 6 = nearly square; ``scale`` a tile's length; ``eave`` how far the lowest course hangs
    over the foot."""
    c0 = np.asarray(centre, float)
    hx, hn = (half, half) if np.isscalar(half) else half
    prof = (np.array([(1.0, 0.0), (0.96, 0.14), (0.8, 0.36), (0.52, 0.56), (0.27, 0.72), (0.12, 0.86), (0.03, 1.0)]) if profile == "keel"
            else np.array([(1.0, 0.0), (0.03, 1.0)]))
    zf = np.linspace(0, 1, 40)
    rf = np.interp(zf, prof[:, 1], prof[:, 0])
    if profile == "keel":
        for _ in range(2):
            rf[1:-1] = 0.25 * rf[:-2] + 0.5 * rf[1:-1] + 0.25 * rf[2:]
    rm = max(hx, hn)
    arc = np.concatenate([[0], np.cumsum(np.hypot(np.diff(rf) * rm, np.diff(zf) * height))])

    def surf(th, a):
        """the point at angle th, ``a`` along the profile (from the foot), and the outward normal, the down-slope"""
        f = np.interp(a, arc, zf)
        r = np.interp(a, arc, rf)
        ee = (np.abs(np.cos(th)) ** box + np.abs(np.sin(th)) ** box) ** (-1.0 / box)
        d = np.stack([np.cos(th) * ee * hx, np.sin(th) * ee * hn, np.zeros_like(th)], -1)
        p = c0 + d * np.asarray(r)[..., None] + UP * (np.asarray(f) * height)[..., None]
        dr = np.interp(a + 1.0, arc, rf) - np.interp(a - 1.0, arc, rf)
        dz = (np.interp(a + 1.0, arc, zf) - np.interp(a - 1.0, arc, zf)) * height
        rad = unit(d * np.array([1, 1, 0]))
        slope = unit(rad * (np.asarray(dr) * rm)[..., None] + UP * np.asarray(dz)[..., None])      # up the roof
        return p, unit(np.cross(np.cross(slope, rad), slope) + rad * 1e-6), -slope
    tc = col("bur_tile")
    th = np.linspace(0, 2 * math.pi, 28)
    aa = np.linspace(0, arc[-1], 14)
    TH, AA = np.meshgrid(th, aa)
    pu, _n, _s = surf(TH.ravel(), AA.ravel())
    quad_grid(mb(mat, piece), (pu - (pu - (c0 + UP * (pu[:, 2:3] - c0[2]))) * 0.06).reshape(len(aa), len(th), 3), tc * 0.45, flip=True)
    a, row = -eave * 0.4, 0
    while a < arc[-1] - scale * 0.3:
        ac = max(a, 0.0) + scale * 0.5
        r_here = float(np.interp(ac, arc, rf)) * rm
        k = max(5, int(2 * math.pi * r_here / (scale * 0.8)))
        tt = (np.arange(k) + 0.5 * (row % 2)) * 2 * math.pi / k
        p, nn, down = surf(tt, np.full(k, ac))
        cl = B.pick(rng, [PAL["bur_tile"], "#3a6875", "#467885", "#356470", "#4d7f88"], k, 0.08)
        _scales(mb(mat, piece), p + nn * 3.0, down, nn, scale * (1.0 if a > 0 else 1.15), min(scale * 0.86, 2 * math.pi * r_here / k * 1.12), cl)
        a += scale * 0.5
        row += 1
    if finial:
        s = max(min(hx, hn) * 0.3, 16.0)
        B.lathe(mb("dressed", piece), [(s * 0.2, -s * 0.3), (s * 0.55, 0.0), (s * 0.95, s * 0.5), (s * 0.8, s * 1.0), (s * 0.4, s * 1.5),
                                        (s * 0.12, s * 2.1), (0.5, s * 2.5)], tuple(c0 + UP * (height * 0.96)), col("bur_stone") * 1.1, segs=12)


def bell(mb, rng, top, *, mouth=260.0, wind=WIND, tie_to=None, piece=0):
    """One of the Nine Bells (STYLE.md's table says where each hangs; there are no others): verdigris over bronze, a band
    of raised drops round the shoulder, brown-gold where hands and the clapper rub, the clapper tied with a strip of
    Burmecian blue so the wind cannot ring it.

    ``top`` (x, n, up) what it hangs from (its crown's top); ``mouth`` its width across the lip (260 a lesser bell, 900
    the great wind bell); ``tie_to`` (x, n, up) where the blue strip is made fast (default: it is wound round the
    clapper and its ends stream downwind). Returns the lip's centre."""
    top = np.asarray(top, float)
    R = mouth / 2
    Hb = mouth * 0.92
    crown = mouth * 0.16
    lip = top - UP * (crown + Hb)
    prof = np.array([(1.0, 0.0), (0.95, 0.05), (0.8, 0.17), (0.68, 0.38), (0.6, 0.62), (0.55, 0.8), (0.44, 0.92), (0.24, 0.985), (0.02, 1.0)])
    vg, bz = col("verdigris"), col("bronze")
    cl = np.array([lerp(vg, bz * 1.7, w) for w in (0.85, 0.6, 0.12, 0.0, 0.05, 0.0, 0.1, 0.15, 0.2)])
    cl = cl * rng.uniform(0.94, 1.06, (len(cl), 1))
    B.lathe(mb("bronze", piece), prof * np.array([R, Hb]), tuple(lip), cl, segs=22, wobble=0.012, seed=int(rng.integers(999)))
    B.lathe(mb("bronze", piece), [(R * 0.9, Hb * 0.02), (R * 0.7, Hb * 0.25), (R * 0.2, Hb * 0.3)], tuple(lip), bz * 0.35, segs=16, close_top=True)
    for hb, rr in ((0.80, 0.555), (0.3, 0.74)):                   # two raised lines round it
        ang = np.linspace(0, 2 * math.pi, 25)
        B.tube(mb("bronze", piece), np.stack([lip[0] + np.cos(ang) * R * rr, lip[1] + np.sin(ang) * R * rr, np.full(25, lip[2] + Hb * hb)], -1),
               mouth * 0.012, vg * 1.12, sides=4, cap=False)
    k = 16                                                        # the band of drops
    ang = np.arange(k) * 2 * math.pi / k
    B.blobs(mb("bronze", piece), np.stack([lip[0] + np.cos(ang) * R * 0.6, lip[1] + np.sin(ang) * R * 0.6, np.full(k, lip[2] + Hb * 0.7)], -1),
            (mouth * 0.028, mouth * 0.028, mouth * 0.045), vg * 1.18, rng, lump=0.05, rings=4, segs=6)
    ang = np.linspace(0, math.pi, 9)                              # the crown: a loop
    B.tube(mb("bronze", piece), np.stack([top[0] + np.cos(ang) * crown * 0.5, np.full(9, top[1]), top[2] - crown + np.sin(ang) * crown], -1),
           mouth * 0.03, bz * 1.2, sides=6)
    ball = lip - UP * (mouth * 0.1)
    B.tube(mb("bronze", piece), [lip + UP * Hb * 0.5, ball + UP * mouth * 0.08], mouth * 0.022, bz, sides=5, cap=False)
    B.blobs(mb("bronze", piece), [ball], (mouth * 0.085,) * 3, bz * 1.9, rng, lump=0.05, rings=5, segs=8)
    blue = B.pick(rng, BLUE_CLOTH, 1, 0.05)[0]
    B.tube(mb("cloth", piece), [ball + UP * mouth * 0.1, ball + UP * mouth * 0.02], mouth * 0.06, blue, sides=7, cap=False)
    if tie_to is not None:
        tie_to = np.asarray(tie_to, float)
        mid = (ball + tie_to) / 2 - UP * 0.04 * np.linalg.norm(tie_to - ball)
        ribbon(mb("cloth", piece), B.smooth_path(np.array([ball + UP * mouth * 0.05, mid, tie_to]), 5), mouth * 0.09,
               np.cross(unit(tie_to - ball), UP) + UP * 0.3, blue)
        blue_rag(mb, rng, tie_to, length=mouth * 0.5, width=mouth * 0.1, wind=wind, piece=piece)
    else:
        blue_rag(mb, rng, ball + UP * mouth * 0.04, length=mouth * 0.6, width=mouth * 0.1, wind=wind, piece=piece)
    return lip


def bell_frame(mb, rng, centre, *, span=400.0, height=820.0, mouth=300.0, along=(1.0, 0.0), post=92.0, roof=True, piece=0):
    """A lesser bell in its frame: two squared posts of the monks' stone, a pegged pine beam, the Burmecians' little
    fish-scale roof over it, the bell (``bell``) hung from the beam. ``centre`` (x, n, up) the ground between the posts;
    ``span`` between the posts' middles, along the plan vector ``along``; ``height`` to the beam's underside; ``mouth``
    the bell's. Returns the bell's lip."""
    c = np.asarray(centre, float)
    al = unit(np.array([along[0], along[1], 0.0]))
    ac = np.cross(UP, al)
    Rm = np.stack([al, ac, UP], -1)
    for sgn in (-1, 1):
        zs, z = [], -20.0
        while z < height + 60:
            zs.append(z)
            z += rng.uniform(95, 150)
        zs.append(height + 70)
        for z0, z1 in zip(zs[:-1], zs[1:]):
            cc = B.pick(rng, MONK_STONE, 1, 0.07)[0]
            A.box(mb("dressed", piece), c + al * sgn * span / 2 + UP * ((z0 + z1) / 2), (post + rng.uniform(-5, 5), post + rng.uniform(-5, 5), z1 - z0 - 3),
                  cc, R=Rm)
    beam = c + UP * (height + 38)
    B.planks(mb("wood", piece), beam - al * (span / 2 + post * 0.9) - UP * 0, al, ac, span + post * 1.8, 70, 74, B.pick(rng, POLE, 1, 0.05)[0] * 0.8,
             rng=rng)
    if roof:
        tile_cap(mb, rng, c + UP * (height + 76), (span / 2 + post * 1.15, post * 1.25) if abs(al[0]) > 0.7 else (post * 1.25, span / 2 + post * 1.15),
                 190.0, box=5.0, scale=40.0, piece=piece)
    return bell(mb, rng, c + UP * height, mouth=mouth, tie_to=c + al * (span / 2 - post * 0.5) + UP * (height * 0.36), piece=piece)


# =========================================================================== water
def water_fall(mb, rng, top, drop, *, width=5.0, wind=WIND, piece=0):
    """A thread of water falling from a spout: from ``top`` (x, n, up) down ``drop``, blown a little downwind."""
    top = np.asarray(top, float)
    t = np.linspace(0, 1, 6)
    pts = top - UP * (drop * t)[:, None] + np.asarray(wind, float) * (drop * 0.06 * t ** 2)[:, None]
    ribbon(mb("cloth", piece), pts, width, np.cross(UP, np.asarray(wind, float)) + np.array([0.4, -0.9, 0.0]), B.hexc("#b4c4d2"), taper=1.8)


def fog_net(mb, rng, a, b, base, *, height=700.0, bays=2, mesh=20.0, belly=34.0, wind=WIND, gutter=True, spout="a", spout_len=110.0,
            spout_to=None, fall=0.0, piece=0):
    """A fog net (STYLE.md: the reason the Bells can live here; give them care): a fine mesh on a lashed pine frame,
    bellying downwind, a split-bamboo gutter along its foot that slopes to a spout, a thread of water falling from the
    spout. The mesh takes the light like wet gauze. The Cloister, the Flag Stair, any Bells' room with a net.

    ``a``, ``b`` plan points: the frame's two ends; ``base`` the ground's height; ``height`` the frame's (700);
    ``bays`` how many (500 wide is the kit's size; fewer, wider bays read better than many); ``mesh`` the net's cell;
    ``belly`` how far it bulges downwind; ``spout`` which end the gutter drains to ('a' or 'b', None = no spout),
    ``spout_len`` how far the spout reaches past that end, or ``spout_to`` the plan point its mouth is over (a lip, a runnel's
    head); ``fall`` how far its water falls (0 = none drawn).
    A net stands in front of floor almost anywhere: give it a ``piece``. Returns {'mouth': the spout's mouth, 'tops': the
    posts' tops}. The damp stone and moss below it are the room's to draw (``masonry(damp=)``, ``moss_streak``)."""
    a3, b3 = plan3(a, base), plan3(b, base)
    al = unit(b3 - a3)
    L = float(np.linalg.norm(b3 - a3))
    w = unit(np.asarray(wind, float))
    posts = [a3 + al * L * i / bays for i in range(bays + 1)]
    wood, rope_, clo = mb("wood", piece), mb("rope", piece), mb("cloth", piece)
    tops = []
    for p in posts:
        lean = rng.normal(0, 6, 3) * np.array([1, 1, 0])
        pc = B.pick(rng, POLE, 1, 0.06)[0]
        B.tube(wood, [p - UP * 25, p + UP * height * 0.5 + lean * 0.5, p + UP * (height + 30) + lean], [15, 13, 11], pc, sides=7, rng=rng)
        tops.append(p + UP * height + lean)
        for zz in (95.0, height - 6):                              # lashings
            B.tube(rope_, [p + UP * (zz - 9), p + UP * (zz + 9)], 17.0, col("rope_pale") * 0.8, sides=7, cap=False)
    lo, hi = 95.0, height - 6.0
    for i in range(bays):
        p0, p1 = posts[i], posts[i + 1]
        t0, t1 = tops[i] - UP * 6, tops[i + 1] - UP * 6
        pc = B.pick(rng, POLE, 1, 0.06)[0]
        B.tube(wood, [t0 - al * 20, (t0 + t1) / 2 - UP * 5, t1 + al * 20], 9.0, pc, sides=6, rng=rng)
        B.tube(wood, [p0 + UP * lo, p1 + UP * lo], 8.0, pc * 0.95, sides=6, rng=rng)
        bw = float(np.linalg.norm(p1 - p0))

        def pt(u, v, _p0=p0, _p1=p1, _t0=t0, _t1=t1):
            bot = _p0 + (_p1 - _p0) * u + UP * lo
            topp = _t0 + (_t1 - _t0) * u - UP * 5
            return bot + (topp - bot) * v + w * (belly * math.sin(math.pi * u) * math.sin(math.pi * v) ** 0.8)
        nu, nv = max(4, int(bw / mesh)), max(4, int((hi - lo) / mesh))
        r = mesh * 0.115
        for j in range(1, nu):
            u = j / nu
            cc = B.hexc("#f4f7f8") * (rng.uniform(0.9, 1.1) if rng.uniform() > 0.12 else 1.35)
            B.tube(clo, [pt(u, v) for v in np.linspace(0, 1, 9)], r, cc, sides=3, cap=False)
        for j in range(1, nv):
            v = j / nv
            cc = B.hexc("#f4f7f8") * (rng.uniform(0.9, 1.1) if rng.uniform() > 0.12 else 1.35)
            B.tube(clo, [pt(u, v) for u in np.linspace(0, 1, 9)], r, cc, sides=3, cap=False)
    out = {"tops": tops, "mouth": None}
    if gutter:
        s_end, e_end = (a3, b3) if spout != "b" else (b3, a3)       # the spout's end, the high end
        dirn = unit(e_end - s_end)
        g0 = e_end + UP * 74 + w * 10
        g1 = s_end + UP * 46 + w * 10
        tip = g1 - dirn * spout_len - UP * 16 if spout else g1
        if spout and spout_to is not None:
            tip = np.array([spout_to[0], spout_to[1], g1[2] - 18.0])
        th = np.linspace(math.pi, 2 * math.pi, 7)                 # a half pipe, open to the sky
        line = np.array([g0, g1, tip])
        ac = np.cross(UP, dirn)
        V = line[:, None, :] + ac * (np.cos(th) * 20.0)[None, :, None] + UP * (np.sin(th) * 17.0)[None, :, None]
        gc = B.hexc("#b9b58a") * rng.uniform(0.9, 1.05)
        quad_grid(wood, V, np.broadcast_to(gc, V.shape))
        quad_grid(wood, V + UP * 0.5, np.broadcast_to(gc * 0.6, V.shape), flip=True)
        ribbon(mb("water", piece), line - UP * 9, 22.0, ac, B.hexc("#44687a"))
        for f in np.linspace(0.05, 0.95, bays * 2 + 1):           # forked sticks under it
            q = g0 + (g1 - g0) * f
            B.tube(wood, [np.array([q[0], q[1], base - 10]), q - UP * 19], 6.0, B.pick(rng, POLE, 1, 0.06)[0] * 0.85, sides=5, rng=rng)
        out["mouth"] = tip
        if spout and fall > 0:
            water_fall(mb, rng, tip - UP * 4, fall, wind=w, piece=piece)
    return out


def channel(mb, rng, pts, *, width=46.0, moss=0.6, ferns=0.2, piece=0):
    """A water channel cut in a floor (the water's route from net to cistern): a dark wet bed, a skin of water that takes
    the sky, a dressed kerb line each side, moss along it. ``pts`` [(x, n, up)] its line (lying on the floor; the floor
    itself is not cut, so keep it a decal: nothing here stands more than 5 high). ``moss`` and ``ferns`` as ``moss_line``'s
    density and ferns. Darken the floor beside it with ``floor_colour(damp=)``."""
    p = np.asarray(pts, float).reshape(-1, 3)
    T = np.gradient(p, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
    ac = unit(np.cross(UP, T))
    m = mb("dressed", piece)
    ribbon(m, p + UP * 1.5, width, ac, B.hexc("#3d4448"))
    for sgn in (-1, 1):
        ribbon(m, p + ac * sgn * (width / 2 + 3) + UP * 3.5, 9.0, ac, B.hexc(LIME_BEDS[0]) * 0.95)
    ribbon(mb("water", piece), p + UP * 3.0, width - 14, ac, B.hexc("#44687a"))
    if moss > 0:
        for sgn in (-1, 1):
            moss_line(mb, rng, p + ac * sgn * (width / 2 + 10), width=22.0, density=moss, ferns=ferns, fern_size=(34.0, 60.0), piece=piece)
    return p


def runnel(mb, rng, a, b, *, steps=5, width=70.0, piece=0):
    """A stepped runnel: small stone basins stepping down beside a flight, the water spilling from each into the next.
    From ``a`` (x, n, up) at the top to ``b`` at the bottom. Each basin is a low trough (rim 16 above its water)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    dh = unit(np.array([d[0], d[1], 0.0]))
    ac = np.cross(UP, dh)
    Rm = np.stack([dh, ac, UP], -1)
    run = float(np.hypot(d[0], d[1])) / steps
    for i in range(steps):
        c = a + d * (i + 0.5) / steps
        z = a[2] + d[2] * (i + 0.5) / steps
        cc = B.pick(rng, BUR_STONE, 1, 0.05)[0]
        A.box(mb("dressed", piece), np.array([c[0], c[1], z - 30]), (run * 0.98, width, 60.0), cc * 0.9, R=Rm)
        for sgn in (-1, 1):
            A.box(mb("dressed", piece), np.array([c[0], c[1], z + 6]) + ac * sgn * (width / 2 - 7), (run * 0.98, 14.0, 20.0), cc, R=Rm)
        w0 = np.array([c[0], c[1], z + 3])
        mb("water", piece).add([w0 - dh * run * 0.48 - ac * (width / 2 - 14), w0 + dh * run * 0.48 - ac * (width / 2 - 14),
                                w0 + dh * run * 0.48 + ac * (width / 2 - 14), w0 - dh * run * 0.48 + ac * (width / 2 - 14)], B.hexc("#44687a"),
                               quads=[(0, 1, 2, 3)])
        if i < steps - 1:
            e = w0 + dh * run * 0.5
            ribbon(mb("cloth", piece), [e + UP * 1, e + dh * 4 - UP * abs(d[2]) / steps], width * 0.3, ac, B.hexc("#b4c4d2"))
        moss_line(mb, rng, [w0 - dh * run * 0.4 + ac * (width / 2 + 6), w0 + dh * run * 0.4 + ac * (width / 2 + 6)], width=10.0, density=1.2,
                  ferns=0.0, piece=piece)


# =========================================================================== cloth
def _piece_of(piece, P):
    return np.asarray(piece(P)).astype(int) if callable(piece) else np.full(len(P), int(piece))


def blue_rag(mb, rng, at, *, length=170.0, width=34.0, wind=WIND, tails=2, colours=BLUE_CLOTH, piece=0):
    """The blue rag: a strip of Burmecian blue knotted to a post, a cairn or a peg, its ends streaming downwind. It
    marks the monks' way (STYLE.md lists where: the same cloth and the same knot everywhere). ``at`` (x, n, up) the
    knot; ``length`` of its tails; ``width`` the strip's."""
    at = np.asarray(at, float)
    w = unit(np.asarray(wind, float))
    blue = B.pick(rng, list(colours), 1, 0.06)[0]
    B.blobs(mb("cloth", piece), [at], (width * 0.45, width * 0.45, width * 0.4), blue * 0.9, rng, lump=0.2, rings=4, segs=6)
    side = np.cross(UP, w)
    for i in range(tails):
        ln = length * rng.uniform(0.7, 1.0)
        t = np.linspace(0, 1, 7)
        ph = rng.uniform(0, 6)
        d = unit(w + side * rng.uniform(-0.25, 0.25) - UP * rng.uniform(0.15, 0.45))
        pts = at + d * (ln * t)[:, None] + UP * (ln * 0.09 * np.sin(t * 7 + ph) * t)[:, None] + side * (ln * 0.07 * np.sin(t * 5 + ph + 1) * t)[:, None]
        ribbon(mb("cloth", piece), pts, width, side + UP * rng.uniform(0.4, 1.2), blue * (1.0 - 0.1 * i), taper=0.75)


def _cloth_panel(mb_, top0, top1, hang, drop, colour, rng, *, curl=0.12, fray=0.06, nu=4, nv=4, mark=None, bulge=None):
    """A square of cloth hung by its top edge (top0 -> top1), hanging ``drop`` along ``hang``, curled across, its free
    edge frayed. ``mark`` a colour for a small printed mark in its middle."""
    top0, top1, hang = np.asarray(top0, float), np.asarray(top1, float), unit(np.asarray(hang, float))
    e = top1 - top0
    nf = unit(np.cross(e, hang)) if bulge is None else unit(np.asarray(bulge, float))
    u, v = np.meshgrid(np.linspace(0, 1, nu), np.linspace(0, 1, nv))
    ph = rng.uniform(0, 6)
    vv = v + (v > 0.99) * rng.uniform(-fray, fray, v.shape)
    V = (top0 + e * u[..., None] + hang * (drop * vv)[..., None]
         + nf * (drop * curl * np.sin(np.pi * (u * 1.3) + ph) * v)[..., None])
    quad_grid(mb_, V, np.asarray(colour, float) * (0.92 + 0.12 * (1 - v))[..., None])
    if mark is not None:
        c = top0 + e * 0.5 + hang * drop * 0.5 + nf * (drop * curl * math.sin(np.pi * 0.65 + ph) * 0.5)
        ee, s = unit(e), drop * 0.17
        for sg in (-1, 1):
            mb_.add([c + hang * s + nf * sg * 2.0, c + ee * s * 0.7 + nf * sg * 2.0, c - hang * s + nf * sg * 2.0, c - ee * s * 0.7 + nf * sg * 2.0],
                    mark, quads=[(0, 1, 2, 3)])


def flag_line(mb, rng, a, b, *, sag=0.08, belly=0.07, wind=WIND, flag=90.0, gap=140.0, colours=FLAGS, swing=(28.0, 58.0),
              fade=0.6, piece=0):
    """A line of prayer flags between two points (STYLE.md: small squares on a pale cord, each with a faint printed
    mark, frayed on the lee edge, the windward flags of a line faded palest; lines sag and belly east; blue, white,
    saffron, sage and NO RED). The Bells and the path.

    ``a``, ``b`` (x, n, up) the cord's ends; ``sag`` how far it hangs and ``belly`` how far the wind carries it, as shares
    of its span; ``flag`` a flag's side (90) and ``gap`` their spacing on the cord (140); ``colours`` palette names, only
    ever from ``FLAGS``; ``swing`` the range of angles (degrees) the wind lifts a flag off the plumb; ``fade`` how pale
    the windward end goes. ``piece`` a pass index, or a function of the cord's points (K, 3) -> an index each, so a line
    that leaves a front piece, or crosses in front of floor for part of its way, is cut where it should be (anything
    strung in the air in front of walkable floor is a front piece). Returns the cord's points."""
    for nme in colours:
        if nme not in FLAGS:
            raise ValueError(f"the red law: a prayer flag is one of {FLAGS}, not {nme!r}")
    a, b = np.asarray(a, float), np.asarray(b, float)
    w = unit(np.asarray(wind, float))
    L = float(np.linalg.norm(b - a))
    t = np.linspace(0, 1, max(12, int(L / 60)))
    par = (4 * t * (1 - t))[:, None]
    P = a + (b - a) * t[:, None] - UP * (sag * L) * par + w * (belly * L) * par
    ids = _piece_of(piece, P)
    cuts = [0] + [i for i in range(1, len(P)) if ids[i] != ids[i - 1]] + [len(P)]
    rc = col("rope_pale")
    for s0, e0 in zip(cuts[:-1], cuts[1:]):
        B.tube(mb("rope", int(ids[s0])), P[max(s0 - 1, 0):min(e0 + 1, len(P))], 3.4, rc, sides=4, cap=False)
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    ss = np.arange(gap * 0.6, arc[-1] - gap * 0.4, gap)
    C = np.stack([np.interp(ss, arc, P[:, i]) for i in range(3)], -1)
    T = unit(np.stack([np.interp(ss, arc, np.gradient(P[:, i], arc)) for i in range(3)], -1))
    fid = _piece_of(piece, C)
    wc = C @ w
    span = max(wc.max() - wc.min(), 1.0)
    pale = B.hexc("#ebe6d8")
    start = int(rng.integers(len(colours)))
    for i in range(len(C)):
        cc = B.pick(rng, [PAL[colours[(i + start) % len(colours)]]], 1, 0.05)[0]
        f = fade * float(np.clip(1 - (wc[i] - wc.min()) / (0.55 * span), 0, 1))     # the windward flags faded palest
        cc = lerp(cc, pale, f)
        phi = math.radians(rng.uniform(*swing))
        hang = unit(-UP * math.cos(phi) + w * math.sin(phi) + rng.normal(0, 0.06, 3))
        _cloth_panel(mb("cloth", int(fid[i])), C[i] - T[i] * flag / 2 - UP * 3, C[i] + T[i] * flag / 2 - UP * 3, hang, flag, cc, rng,
                     curl=0.14, mark=cc * 0.68)
    return P


def washing(mb, rng, a, b, *, sag=0.05, wind=WIND, colours=None, piece=0):
    """A washing line: a pale cord from ``a`` to ``b`` (x, n, up) with cloths of several sizes pegged to it, in Burmecian
    blue and undyed cloth (never red), lifted a little downwind. Refugee life, the Bells' rooms."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    w = unit(np.asarray(wind, float))
    L = float(np.linalg.norm(b - a))
    t = np.linspace(0, 1, max(8, int(L / 70)))
    P = a + (b - a) * t[:, None] - UP * (sag * L) * (4 * t * (1 - t))[:, None]
    B.tube(mb("rope", piece), P, 3.2, col("rope_pale"), sides=4, cap=False)
    arc = t * L
    s = rng.uniform(10, 40)
    pal = colours or (BLUE_CLOTH + UNDYED + UNDYED + ["#7f9a6e"])
    while s < L - 60:
        wd = rng.uniform(70, 190)
        if s + wd > L - 10:
            break
        p0 = np.array([np.interp(s, arc, P[:, i]) for i in range(3)])
        p1 = np.array([np.interp(s + wd, arc, P[:, i]) for i in range(3)])
        phi = math.radians(rng.uniform(6, 20))
        _cloth_panel(mb("cloth", piece), p0 - UP * 2, p1 - UP * 2, -UP * math.cos(phi) + w * math.sin(phi), rng.uniform(120, 250),
                     B.pick(rng, pal, 1, 0.06)[0], rng, curl=0.06, fray=0.02, nu=5, nv=5)
        s += wd + rng.uniform(14, 60)
    return P


def drape(mb, rng, a, b, top, out, *, over=40.0, drop=(120.0, 190.0), colours=None, piece=0):
    """Bedding aired on a wall: quilts and blankets laid over a coping and hanging down its face. From plan point ``a`` to
    ``b`` along the wall's top edge (the face looks along the plan vector ``out``), the coping's top at ``top``."""
    a3, b3 = plan3(a, top + 5), plan3(b, top + 5)
    al = unit(b3 - a3)
    o = np.array([out[0], out[1], 0.0])
    L = float(np.linalg.norm(b3 - a3))
    pal = colours or (UNDYED + BLUE_CLOTH[:2] + ["#7f9a6e", "#c8b27a"])
    s = 0.0
    while s < L - 50:
        wd = min(rng.uniform(110, 220), L - s)
        c = B.pick(rng, pal, 1, 0.06)[0]
        p0, p1 = a3 + al * s, a3 + al * (s + wd)
        dr = rng.uniform(*drop)
        rows = [(-over, 0.0), (0.0, 2.0), (30.0, 0.0), (36.0, -dr * 0.5), (34.0 + rng.uniform(-4, 6), -dr)]
        V = np.array([[p0 + o * d + UP * z, p0 + al * wd * 0.5 + o * (d + rng.uniform(-2, 4)) + UP * (z - 3 * (z < -1)), p1 + o * d + UP * z]
                      for d, z in rows])
        quad_grid(mb("cloth", piece), V, np.broadcast_to(c, V.shape) * np.array([1.05, 1.08, 1.0, 0.92, 0.88])[:, None, None])
        if rng.uniform() < 0.6:                                   # a stripe along its hanging edge
            sc = B.pick(rng, BLUE_CLOTH, 1, 0.05)[0]
            mb("cloth", piece).add([p0 + o * 37.5 - UP * (dr * 0.82), p1 + o * 37.5 - UP * (dr * 0.82), p1 + o * 37.5 - UP * (dr * 0.7),
                                    p0 + o * 37.5 - UP * (dr * 0.7)], sc, quads=[(0, 1, 2, 3)])
        s += wd + rng.uniform(20, 90)


# =========================================================================== refugee life
def jar(mb, rng, pos, *, h=120.0, r=None, lid=False, piece=0):
    """A clay jar standing at ``pos`` (x, n, up): ``h`` tall, ``r`` its belly (default 0.36 h); ``lid`` a cloth tied over
    its mouth. Its clay is CLAY, a dull brown-ochre, on purpose: the grade about doubles a warm colour's saturation, and
    the first jars (terracotta) came out a vivid orange, hue 25, more saturated than anything but the flags: the nearest
    thing to red in a room where red is forbidden. As built they grade to hue 40 at a saturation of 0.54, under the
    saffron flags' 0.83 (measured on the Cloister). Do not pass a redder clay."""
    r = r or h * 0.36
    c = B.pick(rng, CLAY, 1, 0.07)[0]
    prof = np.array([(0.55, 0.0), (0.9, 0.18), (1.0, 0.45), (0.86, 0.72), (0.5, 0.88), (0.46, 0.95), (0.58, 1.0)]) * np.array([r, h])
    B.lathe(mb("clay", piece), prof, tuple(pos), np.array([c * f for f in (0.8, 0.92, 1.0, 1.02, 0.95, 0.9, 1.0)]), segs=14, wobble=0.02,
            seed=int(rng.integers(999)), close_top=not lid)
    if lid:
        B.blobs(mb("cloth", piece), [np.asarray(pos, float) + UP * h], (r * 0.64, r * 0.64, r * 0.2), B.pick(rng, UNDYED + BLUE_CLOTH[:1], 1, 0.05)[0],
                rng, lump=0.08, rings=4, segs=8)


def basket(mb, rng, pos, *, h=90.0, r=62.0, full=None, piece=0):
    """A woven basket at ``pos`` (x, n, up); ``full`` a colour for what is heaped in it (None = empty)."""
    c = B.pick(rng, ["#b89a66", "#a88a5a", "#c4a672"], 1, 0.06)[0]
    rows = 7
    prof = [(r * (0.72 + 0.28 * i / (rows - 1)), h * i / (rows - 1)) for i in range(rows)]
    B.lathe(mb("rope", piece), prof, tuple(pos), np.array([c * (0.82 + 0.3 * (i % 2)) for i in range(rows)]), segs=14, wobble=0.02,
            seed=int(rng.integers(999)))
    if full is not None:
        B.blobs(mb("cloth", piece), [np.asarray(pos, float) + UP * h * 0.92], (r * 0.9, r * 0.9, h * 0.3), np.asarray(full, float), rng, lump=0.2,
                rings=5, segs=9)


def bedroll(mb, rng, pos, *, length=190.0, r=42.0, yaw=0.0, piece=0):
    """A rolled bedroll lying at ``pos`` (x, n, up), tied twice."""
    d = np.array([math.cos(yaw), math.sin(yaw), 0.0])
    p = np.asarray(pos, float) + UP * r
    c = B.pick(rng, UNDYED + BLUE_CLOTH[:2] + ["#7f9a6e"], 1, 0.06)[0]
    B.tube(mb("cloth", piece), [p - d * length / 2, p, p + d * length / 2], [r, r * 1.04, r], c, sides=10, rng=rng)
    for f in (-0.3, 0.3):
        B.tube(mb("rope", piece), [p + d * (length * f - 5), p + d * (length * f + 5)], r * 1.05, col("rope_pale") * 0.8, sides=10, cap=False)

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
Spur's, the Flag Stair for the Gale Walk's, the Lift Landing for the lift's). Each builder says in its docstring which rooms use it and what its
arguments are.

HOW A BUILDER IS CALLED. Every builder takes ``mb`` first: the scene's batch function, ``mb(material name, piece) ->
B.MB`` (as the village's builders take it), then ``rng`` (a numpy Generator) where it draws anything at random. Points are
(east, north, up) in world units; a plan point is (east, north). ``piece`` is the front piece's pass index (0 = the
plate). The materials a builder names are the keys of ``materials()``: a scene starts its own table from that
(``MATS = K.materials()``) and adds to it. ``build(MBS, MATS)`` turns the batches into objects.

THE ROOM'S GRADE. A room that gives ``art.py finish`` a ``--warm`` (the Spur's rooms: ``SPUR_WARM``) starts with
``MATS = K.materials(warm=K.SPUR_WARM)``: the grade warms the Mist with everything else, and the kit takes that back
out of what glows in the air's colours, so the Mist comes out lavender (``unwarm``; ARTPASS.md, step 4).

THE BELLS' KIT (made by the Cloister Terraces, M2):
    the light       sunlight, cloud_shadow, LIGHT (and ground_bounce, added by the Drill Yard: warm light thrown back into
                    the shade of a subject that shows the camera its lee side)
    the rock        strata, cliff (-> Face), pinnacle, rubble
    the Mist        mist_sea, mist_fade, mist_foot, mist_climb, mist_wisps (read mist_sea's docstring first)
    plants          bent_pine, cushions, moss_line, moss_streak
    dressed stone   masonry (two ages), scallop_coping, kerb, stair, paving colours (floor_colour)
    Burmecian       keel_arch, bur_door, lamp_niche, tile_cap, bell, bell_frame
    water           fog_net, channel, runnel, water_fall
    cloth           flag_line, blue_rag, washing, drape
    refugee life    jar, basket, bedroll

THE SPUR'S KIT (made by the Drill Yard, G2; read the note above HULL_PINK first: these colours are the materials' own):
    the ship        upturned_hull (-> Hull; ``strip`` = how much of it is taken down to the ribs), stern_cabin, hull_planks
                    (a wall, a roof or a palisade of the planks), rib, timber, plank_stack, lettering, painted_thistle
    the camp's marks white_kerb, whitewash_dab, whitewash_band, tarred_rope, signal_pennant, iron_lantern
    walls           dry_wall (dead level, a cap course), stones, windbreak (reed hurdles or canvas)
    cloth           tabard, shirt, uniform_line (the darker square where the badge was)
    the ground      mat_swept ('earth'), swept_colour, thistles, tufts
    fire and smoke  stovepipe, smoke, chimney, forge_shed (the whole forge; ``lit`` for a lamps pair)
    seen from afar  signal_tower (the Tower as that room was rebuilt), offset_line; cliff(far=, far_beds=) for a far face
                    (with mist_fade(over=) in the thousands and no mist_foot along it); pinnacle(ledges=, crown=, beds=)
                    for a far pinnacle that reads as rock

THE GALE WALK'S KIT (made by the Flag Stair, P1: the bare cliff path, where both towns have left things):
    the ground      plan_floor (a floor, a shelf or a ledge whose edge is exactly a plan polygon: the lip of the face below
                    it), limestone_floor (the bare bed underfoot, opened along its joints: its colour and its grooves)
    stairs          rock_steps (cut in the living rock: rough or dressed, low kerb blocks or the Burmecians' scalloped kerb,
                    a worn stripe, and the walls of the cutting where a flight goes down through a level's lip)
    the way's marks cairn (flat stones, the blue rag on top), post (a lashed pole, with an arm for a bell or a lantern)
    flags           flag_streamer and flag_fallen: the two halves of a PARTED line (one still fast and flying loose,
                    one lying along the rock); streamer_path, the flying half's cord without building it, to try against
                    the camera; for a whole line ``flag_line``, and ARTPASS.md on which way a line may run
    water           bamboo_gutter (split bamboo laid end over end on forked sticks)
    a watch         rough_wall (unsquared stones piled dry, uneven: the Burmecian sentry's; NOT ``dry_wall``), brazier

THE LIFT'S KIT (made by the Lift Landing, M1: the campaign's HIGH camera, pitch 48, where the floor is most of the picture
and the Mist is looked DOWN into; at the end of this file):
    the floor       flagstones (the monks' big uneven flags as seen from above: colour, joints, each flag's tilt, and where
                    water lies in a sunk one; which flags have sunk a room may choose), pool_sheet and mat_puddle (the
                    puddles: the sheet's edge is the water's own outline, deeper toward the middle, a glint on the edge
                    toward the sun, lit as the stone is)
    the lift        great_wheel, winch (the wheel on its trestle with a barrel on its axle), rope_drum (the store of rope),
                    rope_coil, rope_run (a rope through the air, sagging, or lying along the ground), counterweight and
                    counterweights (squared stones with an iron ring), plank_jetty, rope_rail, gantry, lift_basket,
                    drop_rope (the rope down into the Mist, thinning until it is gone)
    buildings       rock_bay (the monks' square frame round a room cut into a cliff), tile_roof (a lean-to of the
                    Burmecians' fish-scale tiles)
    cloth           banner (a long Burmecian banner, bleached, a ghost of its blue, a faint bell)
    the Mist        mist_tower (a tower of vapour seen near: lumps of three sizes with no outline, its head torn downwind)
    colours         GREY_TIMBER, HAND_WORN, WICKER, BLEACHED, PALE_ROPE (rope in bulk: the palette's with its yellow out)

THE INTERIORS' KIT (made by the Bell Loft, M4: the first room seen CUT AWAY, and the first that looks out through openings at
the far cliffs; at the end of this file. A scene adds ``interior_materials()`` to its table):
    the room        board_floor (wide boards, each its own piece: sharp joints at the plate's size), arcade_wall (ashlar
                    open in round arches: scalloped arch-heads, a raindrop on each keystone, real reveals, sills with
                    lichen), sawn_face (the cut-away front: stone in section, a stair's profile), pegged_rail
    the light       arch_light (the sky's light at one opening: soft, never a second sun)
    the bell        great_bell (bell 1, silenced: the clapper bound in blue and tied to a ring on the lip)
    furniture       plank_bed (the blanket folded square), plank_desk, stool, rug (blue and saffron, no red)
    small things    book, book_stack, open_ledger (ruled, with entries), cloak_on_peg, telescope (on its tripod, the cloth
                    cap hung on it), scrap_chimes (armour scraps on cords: plates, never cups), tally_marks
    the far view    far_headland (one step of far cliffs standing in the Mist: call it once a step, ``far`` rising),
                    far_signal_tower (the Signal Tower from miles off: its members thickened, one red pennant)
                    AND, from its follow-up, what a far view should start from: far_crags (a step of far cliffs with
                    a broken outline and an uneven top, ``far`` rising and ``air`` falling step by step: each paler),
                    far_mist (the Mist miles off at a grazing angle: broad soft swells, bands with distance, no puffs),
                    hand_tally (a few large uneven clusters in wandering lines: reads as scratches at game size)
    colours         GREY_BOARDS, BRASS, SCRAP, BOOK_COVERS (no red), TICKING, GREY_CLOTH, SAFFRON_WOOL, PAPER

THE PATH'S CLIFF (made by the Long Ledge, P2: the room that is four fifths rock face; at the end of this file, where its
own list is. The Shrine, the Watch Steps, the Windpipe's mouths and the Roost stand on the same cliff):
    the rock        gale_strata (what ``cliff`` takes as ``st=``: beds of very unequal thickness with hairline joints,
                    proud beds that overhang, master joints that cut the face into piers, flutes in patches, rain
                    stains), shelf_profile (a shelf as one bed standing proud), bird_lime, grit
    the carpentry   plank_walk (pegged into a face, sloping), broken_span, hanging_timber, dangling_plank
    what lives here claw_scores, feather
    plants          waxy_rosette
    and ``cloud_shadow`` takes ``edge`` (how much of the ellipse is fade: 0.8 as before; 0.45 on a cliff seen through
    the game's window)
"""
import copy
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


def _tinted(nt, socket, tint):
    """``socket`` times ``tint`` (r, g, b), or ``socket`` itself when there is no tint (then no node is added)."""
    if tint is None:
        return socket
    tn = B._n(nt, "ShaderNodeVectorMath", operation="MULTIPLY")
    nt.links.new(socket, tn.inputs[0])
    tn.inputs[1].default_value = tuple(float(v) for v in tint)
    return tn.outputs["Vector"]


def mat_mist(name="mist", glow=1.0, tint=None):
    """The Mist's surface: its vertex colour, glowing (times LIGHT). ``glow`` 1 = lit by nothing at all, and that is the
    default ON PURPOSE: the first Mist was half lit by the sun (``glow`` 0.5) and so took the shadow of every pinnacle
    and of the cliff, each with an edge, and a shadow with an edge says "solid ground": it read as a snowfield with a
    boulder on it. All its lights and darks are the vertex colours ``mist_sea`` gives it. Casts no shadow either
    (``build`` turns that off). ``tint`` (r, g, b) multiplies what it emits: ``materials(warm=)`` gives ``unwarm``'s,
    so the Mist comes out of a warm grade as the palette's Mist; None = nothing."""
    m, nt, out = B._mat(name)
    L = nt.links.new
    colr = B._n(nt, "ShaderNodeAttribute", attribute_name="Col")
    src = _tinted(nt, colr.outputs["Color"], tint)
    d = B._n(nt, "ShaderNodeBsdfDiffuse")
    L(src, d.inputs["Color"])
    e = nt.nodes.new("ShaderNodeEmission")
    L(src, e.inputs["Color"])
    e.inputs["Strength"].default_value = LIGHT
    mx = B._n(nt, "ShaderNodeMixShader")
    mx.inputs[0].default_value = glow
    L(d.outputs["BSDF"], mx.inputs[1]); L(e.outputs["Emission"], mx.inputs[2])
    L(mx.outputs["Shader"], out.inputs["Surface"])
    return m


def mat_wisp(name="mist_wisp", opacity=0.8, power=2.2, tint=None):
    """A puff of vapour: a lump that glows in its vertex colour where the camera looks straight into it and thins to
    nothing at its outline, so it has no edge. ``tint`` as ``mat_mist``'s."""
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
    L(_tinted(nt, colr.outputs["Color"], tint), e.inputs["Color"])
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


NO_SHADOW = ("mist", "mist_wisp", "mist_thin", "smoke")


SPUR_WARM = 0.035                # the Spur's grade: what its rooms give ``art.py finish --warm`` (ARTPASS.md); the Bells' is 0
# finish's --warm multiplies the red of the picture's lights by 1 + warm and their blue by 1 - 1.6 warm, on the picture as
# displayed. A glow is given in linear light, before finish's tone curve: there the same change is that factor to about
# the power 2.5 for a colour as light as the Mist's body (solved with finish's own ``tone`` and ``split_tone`` at
# --exposure 1.1: the power that undoes it exactly is 1.6 for the Mist's deep colour, 2.0 for FAR_AIR, 2.5 for its body,
# 3.0 for its sunlit top; at --exposure 1.0 each is about 0.1 less)
UNWARM = (1.0, 1.6, 2.5)


def unwarm(warm):
    """The tint (r, g, b) that takes a room's grade back out of what must stay cool: the Mist, its wisps, far rock.

    ``warm`` is the value the room gives ``art.py finish --warm`` (ARTPASS.md: 0 for the Bells' rooms, ``SPUR_WARM`` for
    the Spur's). finish warms the picture's lights with it, the Mist with everything else: at 0.035 the Drill Yard's
    Mist came out pink-grey (median #beb2b8, red the largest channel on nine pixels in ten; the same render graded with
    --warm 0 gave #b6b5c5, blue the largest on all of it) where the palette's is lavender, and in the game it read as
    overcast or snow. The Mist glows (``mat_mist``), so what it emits can be given the opposite tint beforehand, and it
    comes out of the grade as the palette's. The tint is exact for the Mist's body colour, a little too much for its
    creases and for far rock (they come out a breath cooler) and a little too little for its lightest tops.
    Returns None at 0 (nothing to undo, and the materials are built exactly as before).
    ``materials(warm=)`` applies it: a room does not call this."""
    if not warm:
        return None
    return np.array([(1.0 + UNWARM[0] * warm) ** -UNWARM[2], 1.0, (1.0 - UNWARM[1] * warm) ** -UNWARM[2]])


def materials(warm=0.0):
    """Every material the kit's builders name, made once: a scene's table starts from this. ``warm`` = THE ROOM'S GRADE,
    the value it gives ``art.py finish --warm`` (0, the default, for the Bells' rooms; ``SPUR_WARM`` for the Spur's:
    ARTPASS.md). A SPUR ROOM THAT DRAWS THE MIST OR FAR ROCK STARTS WITH ``K.materials(warm=K.SPUR_WARM)``.
    With it the Mist ('mist', 'mist_wisp', 'mist_thin') and the two colours rock and ground fade to in the air (the
    Mist's body and FAR_AIR, in 'rock' and 'earth') are tinted by ``unwarm(warm)``, so they come out of that grade as
    the palette's lavender and a room need know nothing more about it. At 0 nothing is tinted.

    'rock' the cliff (uv.y = gone
    into the Mist), 'paving' a terrace floor (uv.x = paved), 'dressed' worked stone, 'tile' roof tiles, 'bronze' bells,
    'metal', 'wood', 'bark', 'needle', 'leaf', 'moss', 'cloth' (the nets' mesh too), 'rope', 'clay', 'water', 'dark' (a
    doorway's inside), 'flame' (emits its vertex colour), 'mist', 'mist_wisp' and 'mist_thin' (vapour, dense and thin),
    'stone' (the village builders' dark cores), and the Spur's: 'paint', 'earth', 'whitewash', 'glass', 'pane', 'smoke'."""
    air = unwarm(warm)
    cool = {} if air is None else {"rock": dict(mist=col("mist") * air, far=FAR_AIR * air), "earth": dict(far=FAR_AIR * air)}
    return {
        "rock": mat_limestone("rock", **cool.get("rock", {})), "paving": mat_paving("paving"),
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
        "mist": mat_mist("mist", tint=air), "mist_wisp": mat_wisp("mist_wisp", tint=air),
        "mist_thin": mat_wisp("mist_thin", 0.42, 2.8, tint=air),
        # the Spur's: 'paint' weathered painted planks (grain along uv.x, as 'wood'), 'earth' swept earth (uv.x = how plainly
        # the broom's arcs show, uv.y = gone into the air), 'whitewash', 'glass' a dull pane, 'pane' a pane lit from inside
        # (emits its vertex colour, weakly), 'smoke'
        "paint": B.mat_wood("paint", grain=0.3, rough=0.86, bump=0.6, mottle=0.24),
        "earth": mat_swept("earth", **cool.get("earth", {})),
        "whitewash": B.mat_rough("whitewash", 7.0, 0.1, rough=0.95, bump=0.4, bump_dist=0.02),
        "glass": A.mat_glass(B, "glass"), "pane": A.mat_vc_emit(B, "pane", 1.0),
        "smoke": mat_wisp("smoke", 0.42, 2.4),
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


def ground_bounce(S, energy=0.9, colour=(1.0, 0.87, 0.72), rise=30.0, sun=SUN, name="Bounce"):
    """The sunlit ground's light thrown back up into the shade: a weak warm light WITH NO SHADOWS that travels back toward
    the sun, climbing ``rise`` degrees. It reaches only steep faces that look away from the sun (a hull's lee flank, a
    wall's lee side, the lee of a cliff near its foot); level ground and everything the sun is on get none, so it never
    reads as a second sun. For a room whose subject shows the camera its shaded side over pale sunlit ground (the Drill
    Yard: the upturned hull's east flank over the drill square; the Spur's mood rooms have warm shade). ``S`` the Stage;
    ``energy`` against the sun's 5.8 (the Drill Yard uses 2.4: at 0.9 the flank did not change to the eye; a wall
    standing over sunlit earth takes about 1 from it in truth, and the hull stands in its own shadow, so 2.4 is a
    painter's fill, not a measurement); ``sun`` the way the sunlight travels (give the vector ``sunlight`` returned).
    It adds red minus blue to the shadows: the Yard's check has 3.9 there, inside its mood rooms' -5.9 to 13.4. A room
    whose brief asks for blue shade (the Bells' rooms) should leave it out."""
    import bpy
    from mathutils import Vector
    s_ = np.asarray(sun, float)
    h = unit(np.array([s_[0], s_[1], 0.0]))
    e = math.radians(rise)
    d = -h * math.cos(e) + UP * math.sin(e)                         # the way it travels: back toward the sun, upward
    ld = bpy.data.lights.new(name, "SUN")
    ld.energy, ld.color, ld.angle = energy, colour, math.radians(20.0)
    for attr in ("use_shadow",):
        if hasattr(ld, attr):
            setattr(ld, attr, False)
    if hasattr(ld, "cycles") and hasattr(ld.cycles, "cast_shadow"):
        ld.cycles.cast_shadow = False
    ob = bpy.data.objects.new(name, ld)
    S.sc.collection.objects.link(ob)
    ob.rotation_euler = Vector(tuple(-d)).to_track_quat("Z", "Y").to_euler()
    return d


def cloud_shadow(spots, *, sun=SUN, altitude=9000.0, step=160.0, ragged=0.35, seed=7, name="cloud", edge=0.8):
    """Big soft-edged cloud shadows (STYLE.md, *The light*: one or two per room, to break a large lit surface and leave the
    light on the room's subject). ``spots`` = [(x, n, up, rx, rn, strength)]: each an ellipse on the ground (half-sizes
    rx east, rn north, in world units) at height ``up``, darkened by ``strength`` (0..1) at its middle, fading to nothing
    at its edge and a little beyond. Built as a sheet high overhead that only the light sees. Every outdoor room.

    ``edge`` how much of the ellipse's half-size the fade takes (it ends at 1.35 of it): at the default 0.8 the shadow is
    full only inside 0.55 and is mostly edge, right on a floor seen whole. ON A CLIFF SEEN THROUGH THE GAME'S WINDOW give
    about 0.45 (the Long Ledge): the window shows 220 rows, and a shadow that is all gradient reads there as darker
    rock, not as a shadow with lit rock round it. ON A WALL the ellipse is sheared by the sun: work its place out on the
    wall (the Long Ledge's README has the arithmetic) and look at the difference of a render with and without it."""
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
        o = np.maximum(o, s * smooth((1.35 - r) / edge))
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
          value=1.0, keep=None, pin=140.0, pin_top=0.0, far=None, far_beds=0.0, mat="rock", piece=0):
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
    ``far``     0..1, a number or a function (x, n) -> 0..1: how far gone into the air the face is (as ``pinnacle``'s
                ``far``: that much of it is FAR_AIR, pale and cool, so its lit and shaded sides differ by little). For a
                face thousands of units off (the Heights seen from the Spur); the Drill Yard gives it by distance.
                A face 12,000 and more off wants 0.8 and more, all of it: under the grade the Yard's came out at
                #9896a9 from 0.8 to 0.92, between FAR_AIR and the Mist's deep colour
    ``far_beds`` 0..1: how plainly a far face keeps its beds. At 1 each bed's parting gives up a third of its ``far`` and
                the softest beds an eighth, so the beds stay as faint darker lines and bands in rock that is otherwise
                all the air's colour. A parting is drawn about ``step`` high, unbroken: for a face 15,000 off, where a
                game pixel is 24 units, give ``step`` 100 and beds 300 and more thick (``st=strata(band=)``), and beds
                nearly level (``warp``, ``pinch`` small: seen end-on, a bed that rises and falls 100 is a zigzag)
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
    uvx = np.zeros(H.shape)
    if far is not None:
        fr = np.clip(np.broadcast_to(np.asarray(far(X, Nn) if callable(far) else far, float), H.shape), 0, 1)
        if far_beds > 0:                                             # its beds kept: a line at each parting, the soft beds a tone darker
            # the parting UNBROKEN (``part`` comes and goes along the face every 500 or so: on a face seen end-on or from
            # far off that is a row of dabs, not a line), and no joints (end-on they are clutter)
            line = np.clip(1 - pb_ * thick / max(step * 0.9, 12.0), 0, 1)
            hard = (st.out[kb_] - st.out.min()) / max(float(np.ptp(st.out)), 1e-6)
            C = lerp(C, crack * value, (0.4 * far_beds * line)[..., None])
            fr = fr * (1 - far_beds * (0.3 * line + 0.12 * (1 - hard)))
        uvx = np.where(fr > 0, 1.0 - uvy, 0.0)                       # into far rock's colour above, the Mist's at the foot
        uvy = np.maximum(fr, uvy)
    A.face_strip(mb(mat, piece), P, N, hs, off, C, uv=np.stack([uvx, uvy], -1), keep=kq)
    f = Face(P, N, s, hs, off, bl)
    f.rising = not hang
    return f


def pinnacle(mb, rng, base, top, r, *, sides=6, taper=0.5, flat_top=False, far=0.0, mist=None, lean=(0.0, 0.0), segs=30,
             vapour=True, ledges=0.0, crown=0.0, beds=0.0, mat="rock", piece=0):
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
    surface 20% rock, under a sun that threw its shadow across the Mist: a grey boulder standing on snow.
    WHAT WENT WRONG NEXT (the Drill Yard): three far pinnacles with a smooth taper and a round top, 0.76 to 0.86 far,
    evenly spaced: plain grey lozenges in a row. Three arguments make one read as ROCK at its distance (all 0 by
    default: the column as before):
    ``ledges`` 0..1: that share of its taper is taken in steps at its beds' feet, and each bed stands out on one side and
               back on another: its outline is stepped and uneven, not smooth
    ``crown``  its top is broken into three to five blocks standing at different heights, the lowest ``crown`` radii
               under the highest (0.6 to 1.2 reads); no round top
    ``beds``   0..1: each bed's parting and each joint is drawn darker, and keeps that much more of the rock's own colour
               where ``far`` would have taken it into the air's: the beds stay as faint lines on a far pinnacle
    One or two a room (STYLE.md), not at even spacing."""
    x0, n0, z0 = base
    Hh = top - z0
    rocky = ledges > 0 or crown > 0 or beds > 0
    hs = np.linspace(0, Hh, max(10, int(Hh / max(min(r / 3.5, 48.0) if rocky else r / 3.5, 14.0))))
    th = np.linspace(0, 2 * math.pi, segs, endpoint=False)
    TH, HH = np.meshgrid(th, hs)
    st = strata(rng, Hh, 2 * math.pi * r, joint=(r * 0.5, r * 1.6), band=(max(r * 0.35, 60.0), max(r * 1.1, 150.0)))
    seg = 2 * math.pi / sides
    ph = rng.uniform(0, seg)
    poly = math.cos(seg / 2) / np.cos(((TH + ph + 0.25 * np.sin(HH / max(r, 1.0) * 0.6)) % seg) - seg / 2)
    f = HH / Hh
    tap = 1 - (1 - taper) * f ** 1.3
    block = 0.0
    if ledges > 0:                                               # its taper taken in steps, a step at each bed's foot
        kl, pl = st.bed(TH * r, HH)
        stair = (kl - 1 + smooth(pl / 0.1) - kl.min()) / max(int(kl.max() - kl.min()), 1)   # 0 at its foot .. 1 at its top
        tap = 1 - (1 - taper) * ((1 - ledges) * f ** 1.3 + ledges * stair)
        # and each bed stands out on one side and back on another, on its own: ledges of uneven width, not turned rings
        block = ledges * 0.1 * r * (B.fbm(TH * 1.3 + 2, kl * 1.7, 2, 23) - 0.5) * 2
    if not flat_top and crown <= 0:
        tap = tap * np.sqrt(np.clip(1 - np.clip((f - 0.86) / 0.14, 0, 1) ** 2, 0.02, 1))
    rad = r * tap * (0.72 + 0.28 * poly) + 0.5 * st.offset(TH * r, HH) + 0.14 * r * (B.fbm(TH * 1.6 + 3, HH / (1.8 * r), 3, 5) - 0.5) * 2
    rad = np.maximum(rad + block, r * 0.06)
    Z = HH
    if crown > 0:                                                # its top broken into blocks standing at different heights
        nb = int(rng.integers(3, 6))
        edges = (np.arange(nb) + rng.uniform(0.15, 0.85, nb)) * 2 * math.pi / nb     # no block a sliver: that is a blade, not rock
        cut = rng.uniform(0.25, 1.0, nb)
        cut[int(rng.integers(nb))] = 0.0                         # one block keeps the full height
        Z = np.minimum(HH, Hh - crown * r * cut[np.searchsorted(edges, TH % (2 * math.pi)) % nb])
    V = np.stack([x0 + lean[0] * f + rad * np.cos(TH), n0 + lean[1] * f + rad * np.sin(TH), z0 + Z], -1)
    C = st.colour(TH * r, HH) * (0.92 + 0.16 * B.fbm(TH * 2.0, HH / 300.0, 2, 9))[..., None]
    foot = np.zeros(HH.shape) if mist is None else smooth((mist[0] - (z0 + HH)) / max(mist[0] - mist[1], 1.0))
    if beds > 0:                                                 # the partings and the joints, as ``cliff`` draws them
        kb_, pb_ = st.bed(TH * r, HH)
        jd_, _blk, dep_ = st._joints(TH * r, HH, kb_, pb_)
        part = np.clip(1 - pb_ * (st.beds[kb_ + 1] - st.beds[kb_]) / max((hs[1] - hs[0]) * 1.2, 12.0), 0, 1)
        line = beds * np.clip(part + 0.7 * dep_ * np.clip(1 - jd_ / max(2 * math.pi * r / segs * 0.8, 10.0), 0, 1), 0, 1)
        C = lerp(C, col("rock_crack"), (0.5 * line)[..., None])
        uvy = np.maximum(far * (1 - 0.35 * line), foot)
    else:
        uvy = np.maximum(far, foot)                              # how far gone into the air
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
    surface at round a foot, and itself ``over`` higher. Use it, so no rock has an outline where it enters the Mist.
    ``over`` 700 suits rock near enough to be rock down to its foot. A far face wants thousands (the Drill Yard's Heights
    4,200, most of its height): seen from far off or along its length it then pales into the Mist over a long gradient."""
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
    ``r``. ``pinnacle`` calls it; call it at a spot on a cliff's foot where the camera sees that enter the Mist.
    NOT IN A ROW ALONG A FACE THE CAMERA LOOKS ALONG (the Drill Yard: a ring every 1,500 along the Heights' foot for
    40,000, 174 lumps, the far ones 2,300 across). Seen end-on they stand one behind another in front of the face as a
    white bank, and a sight line through more than four lumps comes out dark (the renderer follows eight transparent
    surfaces, and a lump is two): the bank had dark creases, and read as snow. ``cliff(mist=mist_fade(level, over=))``
    with a long ``over`` and ``mist_sea(feet=)`` leave no line at such a foot without any vapour."""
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
          mat="dressed", piece=0, one_cheek=False):
    """A flight of stone steps that reads as a stair: a lit tread, a darker riser with a line of shade under each nosing,
    a worn pale stripe up the middle (STYLE.md, *The rock*). Every room with steps.

    From plan point ``a`` (the LOWER end) at height ``h0`` to ``b`` at ``h1``, ``half_width`` either side: the plan's ``P.stair``
    arguments, so the treads lie along the ramp the walkmesh climbs (each tread's top is the ramp's height at its
    middle). ``steps`` how many treads (default: a rise of about 62); ``base`` how far down the block is solid (default
    40 below the lower end); ``cheek`` (width, height above the nosings) of the side walls, or None; ``cheek_cap`` the
    height the cheeks never pass (the floor beside a flight cut into a terrace, so they end flush with it).
    ``one_cheek``: each side's cheek is one stone along the flight (one tone), not a block per step. A cheek on a deep
    ``base`` seen from the side drew a tall slab of its own shade under every step: a fluted block (the Cloister's lift
    stair, third polish pass). Off by default; the rng draws are the same either way."""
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
    cheek_tone, cheek_run = {}, {}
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
                if one_cheek:
                    cheek_tone.setdefault(sgn, cc)
                    cheek_run.setdefault(sgn, []).append((t0 * L, t1 * L, ctop))
                    continue
                A.box(m, o + d * ((t0 + t1) / 2 * L) + sd * sgn * (half_width + cw / 2) + UP * ((lo + ctop) / 2), (L / k + 1.0, cw, ctop - lo),
                      cc * 0.98, R=np.stack([d, sd, UP], -1))
    for sgn, run_ in cheek_run.items():                                # one_cheek: one stepped stone, faces only
        _stepped_cheek(m, o, d, sd * sgn, half_width, cheek[0], lo, run_, cheek_tone[sgn] * 0.98)
    last = h0 + (h1 - h0) * (k - 0.5) / k                              # the last riser, up to the floor the flight reaches
    c = B.pick(rng, pal, 1, 0.05)[0]
    m.add([o + d * L + sd * u + UP * z for z in (last - 2, h1 - 9, h1) for u in (-half_width, half_width)],
          np.vstack([[c * 0.74] * 2, [c * 0.6] * 2, [c * 0.5] * 2]), quads=[(0, 1, 3, 2), (2, 3, 5, 4)], smooth=False)
    return k


def _stepped_cheek(m, o, d, out, inner, width, lo, run_, col):
    """``stair(one_cheek=True)``'s cheek on one side: a single stepped stone of faces that meet edge to edge. A box per
    step, each overlapping the next, drew a dark hairline down the cheek's whole height at every step (the boxes'
    buried end faces), even in one tone. ``run_`` [(s0, s1, top)] along ``d`` from ``o``; ``out`` the side's unit vector
    (away from the flight), the cheek between ``inner`` and ``inner + width`` along it, down to ``lo``."""
    def P(s, w, z):
        return o + d * s + out * w + UP * z

    def quad(pts, normal):
        pts = np.asarray(pts, float)
        if np.dot(np.cross(pts[1] - pts[0], pts[2] - pts[0]), normal) < 0:
            pts = pts[::-1]
        m.add(pts, col, quads=[(0, 1, 2, 3)], uv=pts[:, :2] / 100.0, smooth=False)
    w0, w1 = inner, inner + width
    for i, (s0, s1, top) in enumerate(run_):
        for w, nrm in ((w1, out), (w0, -out)):                                 # the outer and inner faces
            quad([P(s0, w, lo), P(s1, w, lo), P(s1, w, top), P(s0, w, top)], nrm)
        quad([P(s0, w0, top), P(s1, w0, top), P(s1, w1, top), P(s0, w1, top)], UP)
        nxt = run_[i + 1][2] if i + 1 < len(run_) else lo                      # the riser up to the next step, or the end
        if abs(nxt - top) > 1e-6:
            quad([P(s1, w0, min(top, nxt)), P(s1, w1, min(top, nxt)), P(s1, w1, max(top, nxt)), P(s1, w0, max(top, nxt))],
                 d if top > nxt else -d)
    s0, _, top0 = run_[0]
    quad([P(s0, w0, lo), P(s0, w1, lo), P(s0, w1, top0), P(s0, w0, top0)], -d)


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


# =========================================================================== THE SPUR'S KIT (Alexandrian)
# Made by the Drill Yard (G2). STYLE.md, *The Spur's kit*: a neat, tired army camp built out of its own wrecked airship.
# Used by the Drill Yard, the Spur Gate (the palisade; the camp over it), the Watch Steps (whitewash, tarred rope), the
# Captain's Quarters (the stern cabin's inside), the Signal Tower, and the Bell Loft (the Spur seen far off).
#
# THE COLOURS BELOW ARE THE MATERIALS' OWN, NOT THE PALETTE'S. The palette's pinks are the planks AS SEEN, in this sun and
# after the grade, and the grade pulls a warm colour's saturation up hard (CLAY's note: the Cloister's jars). So the
# hull's pinks here are about half as saturated as the palette's and the uniform cloth paler still. MEASURED on the
# Drill Yard's picture (its grade: --warm 0.035 --warm-gain 1.45): a HULL_PINK plank in full sun (the forge's roof) comes
# out #d18a7a to #e89b8a, the palette's weathered red (#d9958c); the same paint where the sun only grazes it (the
# upturned hull's east half, and that with ``light=1.3``) #ab8786; in shade (the cabin's east wall) #6e554f.
# The ONLY colour here near the palette's fresh red is ALX_RED, for a signal pennant and nothing else. It comes out
# #570108, darker than the palette's: a pennant streams downwind, and on this cliff the wind blows the way the sunlight
# travels, so the sun is edge-on to it. Of the Yard's strongly red pixels, 96 in a hundred are its two pennants.
HULL_PINK = ["#c9a7a1", "#c29e99", "#cfb0a9", "#bb9893", "#c6a39d"]       # Alexandrian red after years of this sun
HULL_BLEACH = ["#d9c8c1", "#d3c1ba", "#dfcfc8", "#cdbcb5"]                # the same, where the sun is on it all day
CREAM = ["#e0d7c2", "#dad0ba", "#e6ddc9"]                                 # the trim stripe
SILVER = ["#a9a39a", "#9f9990", "#b3ada3", "#958f87"]                     # bare wood, silvered
SHIP_TIMBER = ["#8c7d6b", "#807262", "#978874"]                           # bare ship timber, not yet silvered
RIB = ["#6a5b4e", "#5e5146", "#746455", "#62554a"]                        # the ship's frames: darker and heavier than the planks
TAR = ["#4a4038", "#403730", "#53483f"]                                   # the camp's rope: tarred dark (the monks' is pale)
WHITEWASH = ["#ebe8df", "#e3e0d7", "#efece3", "#dbd8cf"]
IRON = ["#3b3d44", "#34363c", "#44464d"]
RUST = "#8d6a58"
DRY_STONE = ["#b9b2a5", "#aea79a", "#c1baad", "#a49d91", "#b3ac9f"]       # the cliff's own rock, picked up and laid dry
REED = ["#b3a98b", "#a79d7f", "#beb495", "#9b9175"]                       # reed hurdles: straw gone grey
CANVAS = ["#cfc8b7", "#c6bfad", "#d7d0c0"]
UNIFORM = ["#dcc4bc", "#d6bcb4", "#e2ccc4", "#d0b6ae"]                    # uniform cloth, faded to pink
BADGE = ["#b3918c", "#ab8984"]                                            # the square the badge kept from the sun
ALX_RED = "#ac3033"                                                       # FRESH red: a signal pennant, because it is replaced
THISTLE_LEAF = ["#93a48d", "#889a82", "#9eae98"]
THISTLE_HEAD = ["#8a66a4", "#7d5c98", "#9570ae"]
DRY_GRASS = ["#b0a682", "#a39a76", "#bbb18d", "#958c6c"]
SPAR = ["#b4a288", "#a8967e", "#beac92"]                                  # a pole: a spar, bare and bleached
EARTH = ("#a39686", "#978a7c")                                            # swept earth, its two tones
EARTH_WORN, EARTH_DUST, EARTH_DARK = "#bfb3a1", "#b1a593", "#75695e"      # trodden pale; dust gathered at a kerb; a rut, damp


def offset_line(line, d):
    """A plan polyline moved ``d`` to its LEFT (walking it first point to last; negative = right), corners mitred. For a
    line with gentle bends and ``d`` small beside its segments (a second cliff tier behind the first, a kerb beside a path)."""
    p = np.asarray(line, float)[:, :2]
    t = np.diff(p, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    nl = np.stack([-t[:, 1], t[:, 0]], -1)
    out = [p[0] + nl[0] * d]
    for i in range(1, len(p) - 1):
        m = nl[i - 1] + nl[i]
        m /= max(np.linalg.norm(m), 1e-9)
        out.append(p[i] + m * d / max(m @ nl[i], 0.35))
    out.append(p[-1] + nl[-1] * d)
    return np.array(out)


def _along(line, spacing, start=0.0):
    """Points every ``spacing`` along a plan polyline -> (points (M, 2), unit tangents (M, 2), distances (M,))."""
    p = np.asarray(line, float)[:, :2]
    seg = np.linalg.norm(np.diff(p, axis=0), axis=1)
    arc = np.concatenate([[0], np.cumsum(seg)])
    ss = np.arange(start, arc[-1] + 1e-6, spacing)
    pts = np.stack([np.interp(ss, arc, p[:, i]) for i in range(2)], -1)
    k = np.clip(np.searchsorted(arc, ss, side="right") - 1, 0, len(seg) - 1)
    tan = (p[k + 1] - p[k]) / np.maximum(seg[k], 1e-9)[:, None]
    return pts, tan, ss


def _zf(z):
    return z if callable(z) else (lambda x, n: float(z))


# --------------------------------------------------------------------------- the ground: swept earth
def mat_swept(name="earth", fan=520.0, stroke=21.0, arcs=0.075, far=None):
    """Swept earth (the camp is kept like a parade ground): the vertex colour over a fine grain and broad patches, and
    the broom's arcs: fans of fine curved strokes ``stroke`` units apart, each fan (about ``fan`` across) swept from its
    own spot and a shade lighter or darker than its neighbour. uv.x (0..1) is how plainly the arcs show: 1 on ground
    swept this morning and not walked since, 0 where feet go every day (a drill square's worn track, a walk) and off the
    yard (the Cloister's finding: a floor drawn evenly from edge to edge leaves the eye nowhere to rest). uv.y (0..1) is
    how far gone into the air the ground is (a spur's far end): it mixes toward ``far`` (default FAR_AIR), as the
    limestone does. Colour it with ``swept_colour``. The Drill Yard, the Spur Gate's forecourt, the Signal Tower's floor."""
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
    B._inp(grain, "Scale", 9.0); B._inp(grain, "Detail", 7.0); B._inp(grain, "Roughness", 0.65)
    L(geo.outputs["Position"], grain.inputs["Vector"])
    big = B._n(nt, "ShaderNodeTexNoise")
    B._inp(big, "Scale", 0.55); B._inp(big, "Detail", 3.0)
    L(geo.outputs["Position"], big.inputs["Vector"])
    # the fans: each Voronoi cell is one sweep; its strokes are rings round a spot beside the cell
    sc = 100.0 / fan
    vor = B._n(nt, "ShaderNodeTexVoronoi", feature="F1")
    B._inp(vor, "Scale", sc); B._inp(vor, "Randomness", 1.0)
    L(geo.outputs["Position"], vor.inputs["Vector"])
    ps = B._n(nt, "ShaderNodeVectorMath", operation="SCALE")
    L(geo.outputs["Position"], ps.inputs[0]); ps.inputs["Scale"].default_value = sc
    offv = B._n(nt, "ShaderNodeVectorMath", operation="SUBTRACT")
    L(vor.outputs["Color"], offv.inputs[0]); offv.inputs[1].default_value = (0.5, 0.5, 0.5)
    off2 = B._n(nt, "ShaderNodeVectorMath", operation="SCALE")
    L(offv.outputs["Vector"], off2.inputs[0]); off2.inputs["Scale"].default_value = 3.0
    ctr = B._n(nt, "ShaderNodeVectorMath", operation="ADD")
    L(vor.outputs["Position"], ctr.inputs[0]); L(off2.outputs["Vector"], ctr.inputs[1])
    dist = B._n(nt, "ShaderNodeVectorMath", operation="DISTANCE")
    L(ps.outputs["Vector"], dist.inputs[0]); L(ctr.outputs["Vector"], dist.inputs[1])
    ph = B._n(nt, "ShaderNodeMath", operation="MULTIPLY")
    L(dist.outputs["Value"], ph.inputs[0]); ph.inputs[1].default_value = 2 * math.pi * fan / stroke
    wave = B._n(nt, "ShaderNodeMath", operation="SINE")
    L(ph.outputs["Value"], wave.inputs[0])
    arc = rng_(wave.outputs["Value"], -1.0, 1.0, 1.0 - arcs, 1.0 + arcs)
    scol = B._n(nt, "ShaderNodeSeparateColor")
    L(vor.outputs["Color"], scol.inputs["Color"])
    tone = rng_(scol.outputs[0], 0.0, 1.0, 0.95, 1.05)
    sw = nt.nodes.new("ShaderNodeMix")
    sw.data_type = "FLOAT"
    si = [s_ for s_ in sw.inputs if s_.enabled]
    L(sep.outputs["X"], si[0]); si[1].default_value = 1.0; L(mul(arc, tone), si[2])
    swept = [s_ for s_ in sw.outputs if s_.enabled][0]
    shade = mul(mul(rng_(grain.outputs[0], 0.3, 0.7, 0.9, 1.09), rng_(big.outputs[0], 0.3, 0.7, 0.92, 1.07)), swept)
    base = B._n(nt, "ShaderNodeVectorMath", operation="SCALE")
    L(colr.outputs["Color"], base.inputs[0]); L(shade, base.inputs["Scale"])
    b = B._principled(nt, 0.95, 0.08)
    L(base.outputs["Vector"], b.inputs["Base Color"])
    bp = B._n(nt, "ShaderNodeBump")
    B._inp(bp, "Strength", 0.45); B._inp(bp, "Distance", 0.03)
    L(mul(grain.outputs[0], swept), bp.inputs["Height"])
    L(bp.outputs["Normal"], b.inputs["Normal"])
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*(FAR_AIR if far is None else far), 1.0)
    em.inputs["Strength"].default_value = LIGHT
    mx = B._n(nt, "ShaderNodeMixShader")
    L(sep.outputs["Y"], mx.inputs[0])
    L(b.outputs["BSDF"], mx.inputs[1]); L(em.outputs["Emission"], mx.inputs[2])
    L(mx.outputs["Shader"], out.inputs["Surface"])
    return m


def swept_colour(X, N, *, worn=None, dust=None, dark=None, seed=5):
    """Swept earth's vertex colour for the 'earth' material (``mat_swept``): dry packed earth in two near tones, mottled.
    ``worn`` (same shape as X, 0..1) pales it where feet go every day (give those spots uv.x = 0 too: no broom arcs);
    ``dust`` (0..1) pales and greys it where the broom leaves what it gathers (along a kerb, a wall's foot);
    ``dark`` (0..1) darkens it (a rut, dug soil, damp under a trough). Returns (..., 3)."""
    X, N = np.asarray(X, float), np.asarray(N, float)
    m = B.fbm(X / 420.0 + seed, N / 420.0 + 2, 3, seed)[..., None]
    c = lerp(B.hexc(EARTH[0]), B.hexc(EARTH[1]), m)
    c = c * (0.95 + 0.1 * B.fbm(X / 95.0, N / 95.0 + seed, 2, seed + 4))[..., None]
    if dust is not None:
        c = lerp(c, B.hexc(EARTH_DUST), (0.55 * np.clip(dust, 0, 1))[..., None])
    if worn is not None:
        c = lerp(c, B.hexc(EARTH_WORN), (0.8 * np.clip(worn, 0, 1))[..., None])
    if dark is not None:
        c = lerp(c, B.hexc(EARTH_DARK), (0.7 * np.clip(dark, 0, 1))[..., None])
    return c


# --------------------------------------------------------------------------- timber, ribs, planks
def timber(mb_, pts, w, t, colour, *, up=None, rng=None, cap=True):
    """A squared timber through ``pts`` (K, 3): ``w`` wide and ``t`` deep, its depth lying along ``up`` (a vector, or one
    per point (K, 3); default straight up, or north for an upright one) as nearly as its run allows. ``w``, ``t`` and
    ``colour`` may be given per point. Grain along its length (the 'wood' and 'paint' materials read uv.x)."""
    p = np.asarray(pts, float).reshape(-1, 3)
    K = len(p)
    tan = unit(np.gradient(p, axis=0))
    U = np.broadcast_to(np.asarray(UP if up is None else up, float), (K, 3)).copy()
    side = np.cross(tan, U)
    bad = np.linalg.norm(side, axis=1) < 1e-4
    side[bad] = np.cross(tan[bad], np.array([0.0, 1.0, 0.0]))
    side = unit(side)
    nrm = unit(np.cross(side, tan))
    w_ = np.broadcast_to(np.asarray(w, float), (K,))[:, None] / 2
    t_ = np.broadcast_to(np.asarray(t, float), (K,))[:, None] / 2
    V = np.stack([p - side * w_ - nrm * t_, p + side * w_ - nrm * t_, p + side * w_ + nrm * t_, p - side * w_ + nrm * t_], 1)
    q = [(k * 4 + e, k * 4 + (e + 1) % 4, (k + 1) * 4 + (e + 1) % 4, (k + 1) * 4 + e) for k in range(K - 1) for e in range(4)]
    if cap:
        q += [(3, 2, 1, 0), ((K - 1) * 4, (K - 1) * 4 + 1, (K - 1) * 4 + 2, (K - 1) * 4 + 3)]
    rng = rng or np.random.default_rng(3)
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    uv = np.stack([np.broadcast_to(arc[:, None] / 100.0 + rng.uniform(0, 30), (K, 4)),
                   np.broadcast_to(np.arange(4)[None, :] * 0.37 + rng.uniform(0, 30), (K, 4))], -1)
    colour = np.asarray(colour, float)
    C = np.broadcast_to(colour, (K, 4, 3)) if colour.ndim == 1 else np.repeat(colour[:, None, :], 4, axis=1)
    mb_.add(V.reshape(-1, 3), C.reshape(-1, 3), quads=q, uv=uv.reshape(-1, 2), smooth=False)


def rib(mb, rng, foot, height, *, reach=60.0, heading=(1.0, 0.0), w=46.0, t=64.0, colour=None, k=10, mat="wood", piece=0):
    """One of the ship's curved frames reused (STYLE.md: as posts, shores and porch arches; darker and heavier than the
    planks): it stands at ``foot`` (x, n, up), rises ``height`` and curves over ``reach`` toward the plan direction
    ``heading`` as it goes, the way a frame turns at the bilge. ``reach`` 40 to 80 = a post that keeps a little of its
    curve; half a span = one side of an arch (two of them, heading at each other, make a porch arch); negative heights
    are not for this. ``w`` x ``t`` its section (``t`` in the plane of its curve). Returns its points (K, 3): the last is
    its head. The Drill Yard's forge and porch, the Spur Gate's palisade posts and shores, the Signal Tower's legs."""
    foot = np.asarray(foot, float)
    hd = unit(np.array([heading[0], heading[1], 0.0]))
    tau = np.linspace(0, 1, k)
    rise = np.sin(tau * math.pi / 2) ** 0.9
    over = (1 - np.cos(tau * math.pi / 2)) ** 1.3
    P = foot + UP * (height * rise)[:, None] + hd * (reach * over)[:, None]
    tan = unit(np.gradient(P, axis=0))
    a, b = tan @ hd, tan[:, 2]
    inpl = hd[None, :] * b[:, None] - UP[None, :] * a[:, None]             # in the curve's plane, square to its run
    c = B.pick(rng, RIB, 1, 0.07)[0] if colour is None else np.asarray(colour, float)
    timber(mb(mat, piece), P, w, t, c, up=inpl, rng=rng)
    return P


def hull_planks(mb, rng, origin, along, up, length, height, *, upright=False, plank=200.0, run=(1100.0, 1500.0),
                stripe="line", stripe_at=0.7, stripe_w=44.0, bare=0.12, rivets=380.0, rust=0.4, thick=14.0, ragged=0.0, gap=5.0,
                colours=None, trim=None, keep=None, mat="paint", piece=0):
    """A flat face of the *Thistle*'s hull planks (STYLE.md, *The Spur's kit*): broad planks once red, now pink, the
    cream stripe, rivet heads in rows with rust tears under them, bare silvered wood where the paint has gone. A wall, a
    lean-to's roof, a palisade, a door, a tower's fascia. (The upturned hull itself is ``upturned_hull``: its planks
    follow its curve.) The Drill Yard, the Spur Gate, the Signal Tower.

    ``origin`` (x, n, up) the face's lower-left corner as you look at it; ``along`` the way its foot runs (a vector);
    ``up`` the way it rises (a vector: straight up for a wall, up a slope for a roof). It LOOKS along ``along x up``:
    ``along`` west to east and ``up`` straight up = it faces south. ``length`` x ``height`` its size.
    ``upright``  False = the planks lie along the face in rows, as the shipwrights laid them, butted every ``run`` units;
                 True = they stand on end side by side (a palisade, a bulkhead: planks re-set)
    ``plank``    a plank's width (200)
    ``stripe``   'line' = the cream stripe runs unbroken at ``stripe_at`` (a share of the height): planks still where
                 the shipwrights put them. 'wander' = each upright plank carries its piece of the stripe at its own
                 height: planks set up again in any order (the palisade). None = no stripe. ``stripe_w`` its width
    ``bare``     the share of planks that are bare silvered wood
    ``rivets``   the spacing of the rivet rows (where the ship's frames crossed), or None; ``rust`` the share of rivets
                 with a rust tear under them
    ``ragged``   how much upright planks' tops differ (0 = sawn level)
    ``trim``     a function h -> (s0, s1): where a row at height h starts and ends along the face (a transom narrower
                 at its head); ``keep`` a function (s, h) -> bool for a plank's middle (leave a doorway out)
    ``colours``  the paint (default HULL_PINK; HULL_BLEACH for a face the sun is on all day)
    Returns {'o', 'along', 'up', 'out'}."""
    o = np.asarray(origin, float)
    al, u = unit(np.asarray(along, float)), unit(np.asarray(up, float))
    out = unit(np.cross(al, u))
    pal = list(colours or HULL_PINK)
    m = mb(mat, piece)
    P0, Ld, Wd, Ln, Wn, Cl = [], [], [], [], [], []
    bands, riv = [], []

    def paint():
        if rng.uniform() < bare:
            return B.pick(rng, SILVER, 1, 0.06)[0]
        return B.pick(rng, pal, 1, 0.06)[0]
    if upright:
        k = max(1, int(round(length / plank)))
        pw = length / k
        for i in range(k):
            s0 = i * pw
            top = height + (rng.uniform(-ragged, ragged) if ragged else 0.0)
            if keep is not None and not keep(s0 + pw / 2, top / 2):
                continue
            P0.append(o + al * (s0 + pw / 2) + out * (thick / 2)); Ld.append(u); Wd.append(-al)
            Ln.append(top); Wn.append(pw - gap); Cl.append(paint())
            if stripe:
                hs_ = stripe_at * height if stripe == "line" else rng.uniform(0.18, 0.86) * top
                if hs_ < top - stripe_w:
                    bands.append((o + al * (s0 + gap / 2) + u * hs_ + out * (thick + 1.2), pw - gap))
            if rivets:
                for hr in np.arange(rivets * 0.4, top - 20, rivets):
                    for f in (0.25, 0.75):
                        riv.append(o + al * (s0 + pw * f) + u * hr + out * (thick + 2))
    else:
        k = max(1, int(round(height / plank)))
        ph = height / k
        hs_ = stripe_at * height
        for i in range(k):
            h0 = i * ph
            hm = h0 + ph / 2
            sa, sb = (0.0, length) if trim is None else trim(hm)
            s = sa - rng.uniform(0.2, 0.8) * run[0]
            while s < sb - 2:
                ln = rng.uniform(*run)
                s0, s1 = max(s, sa), min(s + ln, sb)
                s += ln
                if s1 - s0 < 20 or (keep is not None and not keep((s0 + s1) / 2, hm)):
                    continue
                P0.append(o + al * (s0 + gap / 2) + u * hm + out * (thick / 2)); Ld.append(al); Wd.append(u)
                Ln.append(s1 - s0 - gap); Wn.append(ph - gap); Cl.append(paint())
                if stripe == "line" and h0 <= hs_ < h0 + ph:
                    bands.append((o + al * (s0 + gap / 2) + u * hs_ + out * (thick + 1.2), s1 - s0 - gap))
            if rivets:
                for sr in np.arange(rivets * 0.4, length, rivets):
                    if sa + 10 < sr < sb - 10 and (keep is None or keep(sr, hm)):
                        for f in (0.25, 0.75):
                            riv.append(o + al * sr + u * (h0 + ph * f) + out * (thick + 2))
    if P0:
        B.planks(m, np.array(P0), np.array(Ld), np.array(Wd), np.array(Ln), np.array(Wn), thick, np.array(Cl), rng=rng)
    if bands:
        B.planks(m, np.array([b_[0] for b_ in bands]), al, u, np.array([b_[1] for b_ in bands]), stripe_w, 2.4,
                 B.pick(rng, CREAM, len(bands), 0.05), rng=rng)
    if riv:
        riv = np.array(riv)
        B.blobs(mb("metal", piece), riv, (7.5, 7.5, 7.5), B.pick(rng, IRON, len(riv), 0.08), rng, lump=0.1, rings=4, segs=6)
        rc = B.hexc(RUST)
        down = -u if abs(u[2]) > 0.25 else -UP
        for p in riv[rng.uniform(0, 1, len(riv)) < rust]:
            ln = rng.uniform(40, 130)
            ribbon(m, [p - out * 0.6, p + down * ln * 0.5 - out * 0.6, p + down * ln - out * 0.6], 10.0, al, rc * rng.uniform(0.9, 1.1), taper=0.3)
    return {"o": o, "along": al, "up": u, "out": out}


def plank_stack(mb, rng, at, *, yaw=0.0, count=14, length=(1100.0, 1500.0), plank=200.0, per_row=3, piece=0):
    """Hull planks taken off and stacked: ``count`` of them in rows of ``per_row`` on two bearers at ``at`` (x, n, up),
    lying along ``yaw`` (degrees from east). Squared up, as everything here is. HG_YARD_E stacks what its raised ``strip``
    takes off the hull; the Spur Gate may show a stack by the palisade."""
    at = np.asarray(at, float)
    a = math.radians(yaw)
    d, sd = np.array([math.cos(a), math.sin(a), 0.0]), np.array([-math.sin(a), math.cos(a), 0.0])
    for f in (-0.3, 0.3):
        timber(mb("wood", piece), [at + d * f * length[0] - sd * (per_row * plank / 2 + 30) + UP * 22, at + d * f * length[0] + sd * (per_row * plank / 2 + 30) + UP * 22],
               44.0, 44.0, B.pick(rng, RIB, 1, 0.06)[0], rng=rng)
    P0, Ln, Cl = [], [], []
    for i in range(count):
        row, col_ = divmod(i, per_row)
        ln = rng.uniform(*length)
        P0.append(at - d * ln / 2 + sd * ((col_ - (per_row - 1) / 2) * (plank + 6)) + UP * (44 + 8 + row * 17) + d * rng.uniform(-12, 12))
        Ln.append(ln)
        Cl.append(B.pick(rng, SILVER if rng.uniform() < 0.25 else HULL_PINK, 1, 0.06)[0])
    B.planks(mb("paint", piece), np.array(P0), d, sd, np.array(Ln), plank, 14.0, np.array(Cl), rng=rng)


# --------------------------------------------------------------------------- the name, the thistle
_FONT = {"T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
         "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
         "I": ("11111", "00100", "00100", "00100", "00100", "00100", "11111"),
         "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
         "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
         "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111")}


def lettering(mb, rng, text, origin, right, up, height, *, colour=None, wear=0.06, proud=1.6, mat="paint", piece=0):
    """The ship's name in cream block letters (STYLE.md: "THI" on the stern cabin's transom, "STLE" on a palisade plank,
    the same letters): ``text`` (only the letters of THISTLE) painted on a face whose lower-left corner of the first
    letter is ``origin`` (x, n, up), running along ``right`` and standing along ``up`` (vectors: the face's own), each
    letter ``height`` tall and 5/7 of that wide. ``wear`` the share of the paint that has flaked off. It lies ``proud``
    off the face along ``right x up``. Returns how far along ``right`` it ran."""
    o = np.asarray(origin, float)
    r, u = unit(np.asarray(right, float)), unit(np.asarray(up, float))
    out = unit(np.cross(r, u))
    cell = height / 7.0
    c0 = B.pick(rng, CREAM, 1, 0.03)[0] if colour is None else np.asarray(colour, float)
    V, C, Q = [], [], []
    x = 0.0
    for ch in text:
        g = _FONT[ch]
        for row in range(7):
            for cx in range(5):
                if g[row][cx] != "1" or rng.uniform() < wear:
                    continue
                p = o + r * (x + cx * cell) + u * ((6 - row) * cell) + out * proud
                base = len(V)
                V += [p, p + r * cell, p + r * cell + u * cell, p + u * cell]
                C += [c0 * rng.uniform(0.94, 1.04)] * 4
                Q.append((base, base + 1, base + 2, base + 3))
        x += cell * 6.6
    if V:
        mb(mat, piece).add(np.array(V), np.array(C), quads=Q, smooth=False)
    return x - cell * 1.6


def painted_thistle(mb, rng, origin, right, up, size, *, proud=1.6, mat="paint", piece=0):
    """The ship's emblem, painted flat (STYLE.md: a painted thistle beside the name): a stem, two spiked leaves, the
    green bulb and the purple tuft, faded. ``origin`` (x, n, up) the foot of its stem on the face, ``right`` and ``up``
    the face's own directions (on the UPTURNED hull give ``up`` pointing down the planks: the ship is upside down and so
    is its thistle), ``size`` its height. The stern cabin's transom before "THI" (``stern_cabin`` paints it); the Spur Gate's
    plank beside "STLE"."""
    o = np.asarray(origin, float)
    r, u = unit(np.asarray(right, float)), unit(np.asarray(up, float))
    out = unit(np.cross(r, u))
    m = mb(mat, piece)
    grn = lerp(B.pick(rng, THISTLE_LEAF, 1, 0.04)[0], B.hexc(CREAM[0]), 0.25)
    pur = lerp(B.pick(rng, THISTLE_HEAD, 1, 0.04)[0], B.hexc(CREAM[0]), 0.3)

    def P(a, b):
        return o + r * (a * size) + u * (b * size) + out * proud
    m.add([P(-0.025, 0.0), P(0.025, 0.0), P(0.02, 0.5), P(-0.02, 0.5)], grn * 0.9, quads=[(0, 1, 2, 3)])
    for sg in (-1, 1):                                              # a leaf each side: a spine with three spikes
        pts = [P(0.0, 0.16), P(sg * 0.12, 0.2), P(sg * 0.2, 0.3), P(sg * 0.3, 0.26), P(sg * 0.27, 0.38), P(sg * 0.4, 0.44),
               P(sg * 0.2, 0.42), P(sg * 0.1, 0.34), P(0.0, 0.26)]
        m.add(np.array(pts + [P(sg * 0.15, 0.31)]), grn, tris=[(i, i + 1, 9) for i in range(8)] + [(8, 0, 9)])
    th = np.linspace(0, 2 * math.pi, 9)[:-1]
    bulb = [P(0.085 * math.cos(a), 0.56 + 0.1 * math.sin(a)) for a in th]
    m.add(np.array(bulb + [P(0.0, 0.56)]), grn * 0.82, tris=[(i, (i + 1) % 8, 8) for i in range(8)])
    k = 7                                                           # the tuft: a fan of spikes
    for i in range(k):
        a = math.radians(-38 + 76 * i / (k - 1))
        tip = P(0.34 * math.sin(a), 0.66 + 0.34 * math.cos(a))
        w = 0.03
        m.add([P(-w + 0.06 * math.sin(a), 0.64), P(w + 0.06 * math.sin(a), 0.64), tip], pur * rng.uniform(0.92, 1.06), tris=[(0, 1, 2)])


# --------------------------------------------------------------------------- whitewash, kerbs, rope
def stones(mb_, centres, sizes, yaw, colours, rng, chip=0.1, top=1.07):
    """M squared stones: each a box (``sizes`` (M, 3) or (3,): along, across, high; ``centres`` their middles; ``yaw``
    radians, the way 'along' points) with its corners knocked about by ``chip`` of its smallest size, its top a shade
    paler. What ``dry_wall``, ``white_kerb`` and ``chimney`` are laid from."""
    c = np.asarray(centres, float).reshape(-1, 3)
    M = len(c)
    if not M:
        return
    s = np.broadcast_to(np.asarray(sizes, float), (M, 3)) / 2
    yw = np.broadcast_to(np.asarray(yaw, float), (M,))
    v = _BOXC[None] * s[:, None, :] + rng.normal(0, 1, (M, 8, 3)) * (chip * s.min(1))[:, None, None]
    cs, sn = np.cos(yw)[:, None], np.sin(yw)[:, None]
    w = np.stack([v[..., 0] * cs - v[..., 1] * sn, v[..., 0] * sn + v[..., 1] * cs, v[..., 2]], -1) + c[:, None, :]
    col_ = np.asarray(colours, float)
    cc = np.broadcast_to(col_, (M, 3)) if col_.ndim == 1 else col_
    shade = np.where(_BOXC[:, 2] > 0, top, 0.9)
    q = (_BOXQ[None] + (np.arange(M) * 8)[:, None, None]).reshape(-1, 4)
    mb_.add(w.reshape(-1, 3), (cc[:, None, :] * shade[None, :, None]).reshape(-1, 3), quads=q, smooth=False)


_BOXQ = np.array([(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
_BOXC = np.array([(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)], float)


def white_kerb(mb, rng, line, *, z=0.0, spacing=115.0, size=(90.0, 60.0, 55.0), start=None, keep=None, sink=0.3, mat="whitewash",
               piece=0):
    """Whitewashed kerb stones along a path or a square's edge (STYLE.md: evenly spaced; the camp is kept like a parade
    ground because keeping it is all the soldiers have). One stone every ``spacing`` along the plan polyline ``line``,
    each ``size`` (along, across, high), sunk ``sink`` of its height in the ground; ``z`` the ground's height, a number or
    a function (x, n). ``keep`` a function (x, n) -> bool (leave a gateway open). For pebbles set flush in a floor (a
    drill square's edge) give a small low size, e.g. (48, 28, 16), and a spacing of 80.
    ON WALKABLE FLOOR KEEP THEM LOW (under 30): they are in the plate, and a walker passes over them. Every Spur room."""
    pts, tan, _s = _along(line, spacing, spacing * 0.5 if start is None else start)
    if keep is not None:
        ok = np.array([bool(keep(x, n)) for x, n in pts])
        pts, tan = pts[ok], tan[ok]
    if not len(pts):
        return pts
    zf = _zf(z)
    M = len(pts)
    sz = np.asarray(size, float)[None, :] * rng.uniform(0.86, 1.12, (M, 3))
    zc = np.array([zf(x, n) for x, n in pts]) + sz[:, 2] * (0.5 - sink)
    c = np.stack([pts[:, 0] + rng.uniform(-3, 3, M), pts[:, 1] + rng.uniform(-3, 3, M), zc], -1)
    stones(mb(mat, piece), c, sz, np.arctan2(tan[:, 1], tan[:, 0]) + rng.normal(0, 0.07, M), B.pick(rng, WHITEWASH, M, 0.03), rng,
           chip=0.14, top=1.03)
    return pts


def whitewash_dab(mb, rng, at, normal, size=40.0, *, piece=0):
    """A dab of whitewash on an edge the soldiers must find in the dark (STYLE.md: they carry the offerings at night
    without lamps: step nosings, the lip of a drop, a post, a winch's handles; from the Watch Steps' top landing on
    through the camp, and nowhere west of it). ``at`` (x, n, up) on a surface that faces ``normal``; ``size`` across."""
    k = int(rng.integers(3, 6))
    at = np.asarray(at, float)
    nn = unit(np.asarray(normal, float))
    ref = UP if abs(nn[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    a = unit(np.cross(nn, ref))
    b = np.cross(nn, a)
    c = at + a * rng.normal(0, size * 0.3, (k, 1)) + b * rng.normal(0, size * 0.22, (k, 1)) + nn * 1.5
    pads(mb("whitewash", piece), c, rng.uniform(0.3, 0.55, k) * size, 1.4, nn, B.pick(rng, WHITEWASH, k, 0.03), rng, lump=0.3, rings=3, segs=7)


def whitewash_band(mb, rng, at, r, height=130.0, *, piece=0):
    """A post's foot whitewashed: a band from ``at`` (x, n, up: the post's foot) up ``height``, round a post of radius ``r``."""
    B.lathe(mb("whitewash", piece), [(r + 2.5, -4.0), (r + 2.5, height * 0.6), (r + 2.0, height)], tuple(at), B.pick(rng, WHITEWASH, 1, 0.03)[0],
            segs=10, wobble=0.04, seed=int(rng.integers(999)))


def tarred_rope(mb, rng, a, b, *, sag=0.04, r=5.0, laid=False, wind=None, piece=0):
    """The camp's rope: tarred dark (STYLE.md: dark rope on pale posts says who rigged it; the monks' and the old bridge's
    is pale, ``col('rope_pale')``). From ``a`` to ``b`` (x, n, up), hanging ``sag`` of its span; ``wind`` a vector to belly
    it downwind by the same share; ``laid`` True draws its strands (a thick rope seen near). Returns its points."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    Ls = float(np.linalg.norm(b - a))
    t = np.linspace(0, 1, max(5, int(Ls / 70)))
    par = (4 * t * (1 - t))[:, None]
    P = a + (b - a) * t[:, None] - UP * (sag * Ls) * par
    if wind is not None:
        P = P + unit(np.asarray(wind, float)) * (sag * Ls) * par
    c = B.pick(rng, TAR, 1, 0.06)[0]
    if laid:
        B.rope(mb("rope", piece), P, r, c, rng=rng)
    else:
        B.tube(mb("rope", piece), P, r, c, sides=5, cap=False, rng=rng)
    return P


def dry_wall(mb, rng, pts, base, top, *, thick=90.0, course=46.0, stone=(70.0, 160.0), cap=26.0, cap_over=10.0, batter=0.04,
             colours=None, mat="dressed", piece=0):
    """A dry-stone wall, DEAD LEVEL, with a cap course (STYLE.md, *The Spur's kit*): soldiers built it, with a line.
    Along the plan polyline ``pts``; ``base`` the ground it stands on (a number or a function (x, n)); ``top`` the height
    of its top, one number however the ground runs. ``thick`` its thickness, ``course`` a course's height, ``stone`` the
    range of stone lengths, ``cap`` the cap course's thickness (0 = none) standing ``cap_over`` proud each side,
    ``batter`` how much each course is thinner than the one below. A terrace's retaining wall, a hull's footing, a
    windbreak's foot, a chimney (``chimney``). The Drill Yard, the Spur Gate, the Watch Steps' top landing."""
    pal = list(colours or DRY_STONE)
    p = np.asarray(pts, float)[:, :2]
    m = mb(mat, piece)
    zf = _zf(base)
    for a, b in zip(p[:-1], p[1:]):
        Ls = float(np.linalg.norm(b - a))
        if Ls < 2:
            continue
        d = (b - a) / Ls
        yaw = math.atan2(d[1], d[0])
        nl = np.array([-d[1], d[0]])
        gs = np.linspace(0, Ls, max(2, int(Ls / 60) + 1))
        gz = np.array([zf(*(a + d * s_)) for s_ in gs])
        body = top - cap
        z0 = float(gz.min()) - 14.0
        nc = max(1, int(round((body - z0) / course)))
        ch = (body - z0) / nc
        C, S_, Y = [], [], []
        for k in range(nc):
            zc = z0 + (k + 0.5) * ch
            th = thick * (1 - batter * k)
            s = -rng.uniform(0.2, 0.8) * stone[0]
            while s < Ls + thick * 0.4:
                ln = rng.uniform(*stone)
                s0, s1 = max(s, -thick * 0.4), min(s + ln, Ls + thick * 0.4)
                s += ln
                sm = 0.5 * (s0 + s1)
                if s1 - s0 < 16 or zc + ch / 2 < float(np.interp(np.clip(sm, 0, Ls), gs, gz)) - 6:
                    continue
                q = a + d * sm + nl * rng.uniform(-4, 4)
                C.append((q[0], q[1], zc)); S_.append((s1 - s0 - 4, th + rng.uniform(-8, 5), ch - 3)); Y.append(yaw + rng.normal(0, 0.025))
        if C:
            stones(m, C, S_, Y, B.pick(rng, pal, len(C), 0.07), rng, chip=0.1)
        if cap > 0:
            C, S_, Y = [], [], []
            s = -thick * 0.4
            while s < Ls + thick * 0.4:
                ln = min(rng.uniform(120, 190), Ls + thick * 0.4 - s)
                q = a + d * (s + ln / 2)
                C.append((q[0], q[1], top - cap / 2)); S_.append((ln - 3, thick + 2 * cap_over, cap)); Y.append(yaw)
                s += ln
            stones(m, C, S_, Y, B.pick(rng, pal, len(C), 0.05) * 1.06, rng, chip=0.05, top=1.08)


def windbreak(mb, rng, a, b, base, *, height=330.0, bay=260.0, kind="reed", lean=0.06, wind=WIND, piece=0):
    """A windbreak screen on a timber frame (STYLE.md: reed or canvas): posts every ``bay`` from plan point ``a`` to ``b``,
    two rails, and between them reed hurdles (``kind='reed'``: upright reeds woven on three binders) or laced canvas
    bellying downwind (``kind='canvas'``). ``base`` the ground (a number or a function (x, n)), ``height`` its height,
    ``lean`` how far it has been pushed over downwind. It stands in the air: over or before walkable floor, give it a
    ``piece``. The Drill Yard's terraces, the Spur Gate's east lip and watch platform."""
    a2, b2 = np.asarray(a, float)[:2], np.asarray(b, float)[:2]
    Ls = float(np.linalg.norm(b2 - a2))
    d = (b2 - a2) / Ls
    al = np.array([d[0], d[1], 0.0])
    side = np.cross(UP, al)
    zf = _zf(base)
    tilt = unit(UP + unit(np.asarray(wind, float)) * lean)
    nb = max(1, int(round(Ls / bay)))
    feet = np.array([[a2[0] + d[0] * Ls * i / nb, a2[1] + d[1] * Ls * i / nb, zf(a2[0] + d[0] * Ls * i / nb, a2[1] + d[1] * Ls * i / nb)]
                     for i in range(nb + 1)])
    for p in feet:
        B.tube(mb("wood", piece), [p - UP * 20, p + tilt * (height + 34)], [12, 9], B.pick(rng, SILVER, 1, 0.06)[0], sides=6, rng=rng)
    for f in (0.28, 0.9):
        B.tube(mb("wood", piece), feet + tilt * (height * f) + side * 9, 6.5, B.pick(rng, SILVER, 1, 0.06)[0] * 0.95, sides=5, rng=rng)
    ss = np.linspace(0, Ls, nb + 1)
    if kind == "reed":
        k = max(4, int(Ls / 9.5))
        s_ = (np.arange(k) + rng.uniform(0.2, 0.8, k)) * Ls / k
        p0 = np.stack([a2[0] + d[0] * s_, a2[1] + d[1] * s_, np.interp(s_, ss, feet[:, 2]) + 5.0], -1)
        p0 = p0 + side * np.where(np.arange(k) % 2 == 0, 3.0, -3.0)[:, None]
        B.planks(mb("rope", piece), p0, tilt[None, :] + rng.normal(0, 0.02, (k, 3)), al, height * rng.uniform(0.9, 1.05, k), 8.5, 4.0,
                 B.pick(rng, REED, k, 0.09), rng=rng)
        for f in (0.2, 0.5, 0.8):
            B.tube(mb("rope", piece), feet + tilt * (height * f) - side * 6, 4.0, B.pick(rng, REED, 1, 0.05)[0] * 0.8, sides=4, cap=False)
    else:
        w = unit(np.asarray(wind, float))
        for i in range(nb):
            uu, vv = np.meshgrid(np.linspace(0, 1, 6), np.linspace(0.08, 0.96, 6), indexing="ij")
            V = (feet[i][None, None, :] * (1 - uu[..., None]) + feet[i + 1][None, None, :] * uu[..., None] + tilt * (height * vv)[..., None]
                 + w * (30.0 * np.sin(math.pi * uu) * np.sin(math.pi * vv))[..., None])
            quad_grid(mb("cloth", piece), V, B.pick(rng, CANVAS, 1, 0.05)[0] * (0.92 + 0.1 * vv)[..., None])


# --------------------------------------------------------------------------- uniform cloth
def _garment(mb_, top0, top1, hang, drop, colour, rng, *, badge=None, neck=0.0, curl=0.07, nu=7, nv=7):
    """A cloth pegged by its top edge (top0 -> top1), hanging ``drop`` along ``hang``; ``badge`` a colour for the square
    on its chest; ``neck`` dips the top edge's middle (a tabard's neck hole)."""
    top0, top1, hang = np.asarray(top0, float), np.asarray(top1, float), unit(np.asarray(hang, float))
    e = top1 - top0
    nf = unit(np.cross(e, hang))
    ph = rng.uniform(0, 6)

    def pos(u, v):
        u, v = np.asarray(u, float), np.asarray(v, float)
        dip = neck * drop * np.clip(1 - np.abs(u - 0.5) / 0.16, 0, 1) * np.clip(1 - v / 0.25, 0, 1)
        return (top0 + e * u[..., None] + hang * (drop * v + dip)[..., None]
                + nf * (drop * curl * np.sin(np.pi * (u * 1.3) + ph) * v)[..., None])
    u, v = np.meshgrid(np.linspace(0, 1, nu), np.linspace(0, 1, nv))
    vv = v + (v > 0.99) * rng.uniform(-0.02, 0.02, v.shape)
    quad_grid(mb_, pos(u, vv), np.asarray(colour, float) * (0.93 + 0.1 * (1 - v))[..., None])
    if badge is not None:
        bu, bv = np.meshgrid(np.linspace(0.34, 0.66, 3), np.linspace(0.3, 0.52, 3))
        for sg in (-1.0, 1.0):
            quad_grid(mb_, pos(bu, bv) + nf * sg * 2.2, np.asarray(badge, float))
    return pos


def tabard(mb, rng, top0, top1, *, hang=None, drop=250.0, colour=None, badge=None, piece=0):
    """A soldier's tabard, hung up: uniform cloth faded to pink, and on its chest the darker square where the badge was
    before it was cut off (STYLE.md, *Where the badge was*: on the washing lines, on a peg). Pegged by its shoulders
    from ``top0`` to ``top1`` (x, n, up; about 150 apart), hanging ``drop`` along ``hang`` (default plumb: indoors, where
    things hang plumb). No insignia anywhere: the square is all that is left. The Drill Yard's lines, the Captain's
    Quarters' peg, a Spur Gate sentry's lectern."""
    c = B.pick(rng, UNIFORM, 1, 0.05)[0] if colour is None else np.asarray(colour, float)
    bd = B.pick(rng, BADGE, 1, 0.04)[0] if badge is None else np.asarray(badge, float)
    return _garment(mb("cloth", piece), top0, top1, -UP if hang is None else hang, drop, c, rng, badge=bd, neck=0.07)


def shirt(mb, rng, top0, top1, *, hang=None, drop=230.0, colour=None, piece=0):
    """An undyed shirt on a line: a body pegged from ``top0`` to ``top1`` and a sleeve hanging from each shoulder."""
    c = B.pick(rng, UNDYED, 1, 0.05)[0] if colour is None else np.asarray(colour, float)
    top0, top1 = np.asarray(top0, float), np.asarray(top1, float)
    h = unit(np.asarray(-UP if hang is None else hang, float))
    e = top1 - top0
    _garment(mb("cloth", piece), top0, top1, h, drop, c, rng)
    for p, sg in ((top0, -1.0), (top1, 1.0)):
        _garment(mb("cloth", piece), p + e * (0.02 * sg), p + e * (0.3 * sg), unit(h + unit(e) * 0.45 * sg), drop * 0.6, c * 0.96, rng, nu=4, nv=5)


def uniform_line(mb, rng, a, b, *, sag=0.04, wind=WIND, gap=46.0, kinds=("tabard", "tabard", "shirt"), first=None, lift=(16.0, 32.0),
                 width=(150.0, 132.0), piece=0):
    """The camp's washing line (the Drill Yard's brief: uniform cloth faded to pink, each tabard with the darker square
    on its chest; undyed shirts; all streaming east, pegged at even gaps): a tarred line from ``a`` to ``b`` (x, n, up)
    with ``kinds`` pegged along it in turn (starting at number ``first`` of them; default any), ``gap`` apart, each lifted
    ``lift`` degrees downwind. ``width`` (a tabard's, a shirt's body's): a short line takes narrower ones (120, 112) to
    carry four.
    TURN THE LINE A LITTLE TOWARD THE SUN AS WELL: cloth on a line that runs due east-west faces due south, and this sun
    (from the west-south-west) only grazes it; with its east end 25 degrees south of its west end the cloth faces the sun
    and the camera both.
    RUN THE LINE ACROSS THE VIEW (east-west on a camera that looks north), as the Cloister found for its flags: cloth
    on a line that runs toward the camera is seen edge-on, and the badge squares are the point of it. Returns its points."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    w = unit(np.asarray(wind, float))
    P = tarred_rope(mb, rng, a, b, sag=sag, r=3.4, piece=piece)
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    s, i = gap * 0.6, int(rng.integers(len(kinds))) if first is None else int(first)
    pegs = []
    while True:
        kind = kinds[i % len(kinds)]
        wd = width[0] if kind == "tabard" else width[1]
        if s + wd > arc[-1] - gap * 0.4:
            break
        p0 = np.array([np.interp(s, arc, P[:, k]) for k in range(3)]) - UP * 3
        p1 = np.array([np.interp(s + wd, arc, P[:, k]) for k in range(3)]) - UP * 3
        phi = math.radians(rng.uniform(*lift))
        hang = unit(-UP * math.cos(phi) + w * math.sin(phi) + rng.normal(0, 0.04, 3))
        if kind == "tabard":
            tabard(mb, rng, p0, p1, hang=hang, drop=rng.uniform(1.57, 1.77) * wd, piece=piece)
        else:
            shirt(mb, rng, p0, p1, hang=hang, drop=rng.uniform(1.55, 1.78) * wd, piece=piece)
        pegs += [p0 + UP * 3, p1 + UP * 3]
        s += wd + gap + (30.0 if kind == "shirt" else 0.0)
        i += 1
    if pegs:
        B.blobs(mb("wood", piece), np.array(pegs), (4.5, 4.5, 9.0), B.pick(rng, SILVER, len(pegs), 0.05), rng, lump=0.05, rings=3, segs=5)
    return P


# --------------------------------------------------------------------------- the pennant, the lantern
def signal_pennant(mb, rng, foot, *, height=1350.0, length=540.0, hoist=120.0, wind=WIND, droop=0.16, colour=None, band=True,
                   piece=0):
    """A signal pole and its pennant (STYLE.md: long red swallowtails at the gate and the tower: THE ONE FRESH RED ON THE
    CLIFF, because they are replaced). A bleached spar standing at ``foot`` (x, n, up), ``height`` tall, a long swallowtail
    streaming downwind from its head (``length`` long, ``hoist`` deep at the pole, drooping ``droop`` of its length), a
    tarred halyard, its foot whitewashed (``band``). ``colour`` only ever ALX_RED (the default).
    It hangs in the air: where it streams over or in front of walkable floor, keep its foot far enough back that it
    clears the floor on screen (the Drill Yard: 700 up or more above the tower path), or give it a ``piece``.
    The Drill Yard's two poles, the Spur Gate, the Signal Tower. Returns the pole's head."""
    foot = np.asarray(foot, float)
    w = unit(np.asarray(wind, float))
    top = foot + UP * height
    B.tube(mb("wood", piece), [foot - UP * 30, foot + UP * height * 0.5, top], [21, 17, 11], B.pick(rng, SPAR, 1, 0.05)[0], sides=7, rng=rng)
    B.blobs(mb("wood", piece), [top + UP * 8], (15, 15, 12), B.pick(rng, SPAR, 1, 0.05)[0] * 0.8, rng, lump=0.05, rings=4, segs=7)
    if band:
        whitewash_band(mb, rng, foot, 20.0, 140.0, piece=piece)
    red = B.hexc(ALX_RED) if colour is None else np.asarray(colour, float)
    side = np.cross(UP, w)
    K = 15
    s = np.linspace(0, 1, K)
    ph = rng.uniform(0, 6)
    ctr = (top - UP * (hoist * 0.5 + 14) + w * (length * s)[:, None] - UP * (droop * length * s ** 1.6)[:, None]
           + UP * (length * 0.03 * np.sin(s * 9 + ph) * s)[:, None] + side * (length * 0.05 * np.sin(s * 7 + ph + 1.3) * s)[:, None])
    hh = hoist * 0.5 * (1 - 0.5 * s)
    fork = np.clip((s - 0.6) / 0.4, 0, 1)                           # the swallowtail: a notch opening from 0.6 of its length
    cols = red[None, :] * (0.9 + 0.14 * np.cos(s * 9 + ph))[:, None]
    for sg in (1.0, -1.0):
        inner = sg * hh * 0.62 * fork
        outer = sg * hh * (1 - 0.35 * fork)
        V = np.stack([ctr + UP * inner[:, None], ctr + UP * outer[:, None]], 1)
        quad_grid(mb("cloth", piece), V, np.repeat(cols[:, None, :], 2, axis=1))
    tarred_rope(mb, rng, top - UP * 20, foot + UP * 170 + w * 14, sag=0.03, r=2.6, wind=w, piece=piece)
    return top


def iron_lantern(mb, rng, at, *, size=62.0, hang=None, lit=False, piece=0):
    """The camp's lantern (STYLE.md: iron, square, horn panes, a ring on top). ``at`` (x, n, up) the middle of its foot;
    ``size`` its width (its body is 1.4 of that tall); ``hang`` (x, n, up) a hook above it to hang it from by its ring
    (None = it stands); ``lit`` True makes its panes glow ('flame': outdoors in this sun a lantern is a prop, and unlit).
    The Drill Yard's porch and cabin door, the Captain's Quarters, the Spur Gate, the Signal Tower's deck."""
    at = np.asarray(at, float)
    h = size * 1.4
    hw = size / 2
    iron = B.pick(rng, IRON, 1, 0.06)[0]
    m = mb("metal", piece)
    A.box(m, at + UP * 4, (size + 8, size + 8, 8), iron)
    A.box(m, at + UP * (h + 4), (size + 10, size + 10, 8), iron)
    for sx in (-1, 1):
        for sn in (-1, 1):
            A.box(m, at + np.array([sx * hw, sn * hw, h / 2 + 4]), (7, 7, h), iron)
    horn = B.hexc("#a89a7c") * (2.4 if lit else 1.0)
    pm = mb("flame" if lit else "glass", piece)
    for (dx, dn) in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        c = at + np.array([dx * (hw - 2), dn * (hw - 2), h / 2 + 4])
        a = np.array([dn, dx, 0.0]) * (hw - 4)
        pm.add([c - a - UP * (h / 2 - 6), c + a - UP * (h / 2 - 6), c + a + UP * (h / 2 - 6), c - a + UP * (h / 2 - 6)], horn, quads=[(0, 1, 2, 3)])
    B.lathe(m, [(hw + 6, 0), (hw * 0.5, size * 0.3), (5, size * 0.42)], tuple(at + UP * (h + 8)), iron * 0.9, segs=4)
    th = np.linspace(0, 2 * math.pi, 11)
    ring = at + UP * (h + 8 + size * 0.42 + 10) + np.stack([np.cos(th) * 10, np.zeros(11), np.sin(th) * 10], -1)
    B.tube(m, ring, 2.6, iron, sides=4, cap=False)
    if hang is not None:
        B.tube(m, [ring[2], np.asarray(hang, float)], 2.4, iron, sides=4, cap=False)
    return at + UP * (h / 2 + 4)


# --------------------------------------------------------------------------- fire and smoke
def smoke(mb, rng, at, *, length=700.0, size=38.0, wind=WIND, rise=0.3, lumps=7, colour=None, mat="smoke"):
    """Smoke streaming downwind from a pipe or a chimney (everything loose streams east-north-east): soft lumps with no
    edge from ``at`` (x, n, up), growing and thinning over ``length``, climbing ``rise`` of that. They glow (nothing
    shades them) and are in the plate: keep the plume clear of the floor's sight lines."""
    at = np.asarray(at, float)
    w = unit(np.asarray(wind, float))
    f = (np.arange(lumps) + 0.5) / lumps
    P = at + w * (length * f ** 1.2)[:, None] + UP * (length * rise * f ** 0.7)[:, None] + rng.normal(0, size * 0.25, (lumps, 3))
    r = size * (0.8 + 2.4 * f)
    c = B.hexc("#d9d7dc") if colour is None else np.asarray(colour, float)
    for k in range(lumps):
        B.blobs(mb(mat, 0), [P[k]], (r[k] * 1.3, r[k], r[k] * 0.85), c * (0.9 + 0.1 * f[k]), rng, lump=0.14, rings=7, segs=10)


def stovepipe(mb, rng, base, height=420.0, *, r=24.0, cowl=True, lean=(0.0, 0.0), plume=600.0, wind=WIND, piece=0):
    """An iron stovepipe through a roof or a hull (the barracks' and the captain's): from ``base`` (x, n, up) up
    ``height``, radius ``r``, a rain cowl on top, rust at its joints, ``lean`` (east, north) how far its head is off
    plumb; ``plume`` the length of its smoke (0 = cold). Returns its head."""
    base = np.asarray(base, float)
    top = base + UP * height + np.array([lean[0], lean[1], 0.0])
    iron = B.pick(rng, IRON, 1, 0.06)[0] * 1.25
    cs = np.array([iron, lerp(iron, B.hexc(RUST), 0.5), iron, lerp(iron, B.hexc(RUST), 0.4), iron])
    B.tube(mb("metal", piece), base + (top - base) * np.linspace(0, 1, 5)[:, None], r, cs, sides=9, rng=rng)
    B.lathe(mb("metal", piece), [(r + 14, -6), (r + 14, 8), (r + 2, 16)], tuple(base), iron * 0.8, segs=10)
    if cowl:
        B.lathe(mb("metal", piece), [(r * 2.0, 0), (r * 1.2, r * 0.7), (4, r * 1.2)], tuple(top + UP * 22), iron * 0.9, segs=10)
        for a in (0.0, 2.1, 4.2):
            B.tube(mb("metal", piece), [top + np.array([math.cos(a) * r, math.sin(a) * r, 0]), top + np.array([math.cos(a) * r * 1.5, math.sin(a) * r * 1.5, 24])],
                   2.5, iron, sides=4, cap=False)
    if plume > 0:
        smoke(mb, rng, top + UP * 40, length=plume, size=r * 1.3, wind=wind)
    return top


def chimney(mb, rng, centre, size, base, top, *, plume=900.0, wind=WIND, piece=0):
    """A stone chimney stack (the forge's): laid dry of the cliff's rock, ``size`` (east-west, north-south) in plan round
    ``centre`` (x, n), from ``base`` up to ``top``, a cap slab on four stones, soot at its mouth; ``plume`` its smoke's
    length (0 = cold). The Drill Yard's forge; the camp as the Spur Gate and the Signal Tower see it. Returns its mouth."""
    cx, cn = centre
    hx, hn = size[0] / 2, size[1] / 2
    A.box(mb("dark", piece), (cx, cn, (base + top) / 2), (size[0] - 60, size[1] - 60, top - base), B.hexc("#1c1a1a"))
    ring = [(cx - hx + 23, cn - hn + 23), (cx + hx - 23, cn - hn + 23), (cx + hx - 23, cn + hn - 23), (cx - hx + 23, cn + hn - 23),
            (cx - hx + 23, cn - hn + 23)]
    dry_wall(mb, rng, ring, base, top, thick=46.0, course=58.0, stone=(60.0, 130.0), cap=0.0, batter=0.0, piece=piece)
    for (dx, dn) in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        stones(mb("dressed", piece), [(cx + dx * (hx - 30), cn + dn * (hn - 30), top + 22)], (44, 44, 44), 0.0, B.pick(rng, DRY_STONE, 1, 0.05) * 0.7, rng)
    stones(mb("dressed", piece), [(cx, cn, top + 58)], (size[0] + 50, size[1] + 50, 28), 0.0, B.pick(rng, DRY_STONE, 1, 0.05) * 0.95, rng, chip=0.05)
    mouth = np.array([cx, cn, top + 30.0])
    if plume > 0:
        smoke(mb, rng, mouth + unit(np.asarray(wind, float)) * 60, length=plume, size=min(size) * 0.34, wind=wind)
    return mouth


# --------------------------------------------------------------------------- the camp's forge
def forge_shed(mb, rng, rect, *, hearth=None, lit=True, front=720.0, back=960.0, stack=1500.0, plume=950.0, low=0.0, snug=False, wind=WIND, piece=0):
    """The camp's forge (the Drill Yard's brief: a lean-to of ribs and planks with a stone chimney, the fire's glow inside,
    an anvil, a quench trough, blades on a rack and, beside them, mended pots and a ploughshare: they mean to stay alive,
    not to fight). The Drill Yard; the camp as the Spur Gate and the Signal Tower see it.

    ``rect`` (x0, n0, x1, n1) its footprint: open to the south (n0), the roof rising to the north. Four ship's ribs for
    posts (``front`` and ``back`` their heights, their feet whitewashed), two beams, a roof of hull planks set up again
    side by side (their pieces of the cream stripe wander), cut round the chimney. ``hearth`` (x, n) the hearth's middle
    (default: right of the middle, toward the back): a dry-stone block with the coals on it, the chimney's breast
    standing on its back half with a black mouth over the coals, the stack rising through the roof to ``stack`` with
    ``plume`` of smoke downwind. West of the hearth the bellows and the anvil on its stump with a hammer left on it; a
    quench tub by the east post; coal heaped at the back; along the west side a rack of blades and under its far end a
    shelf with two mended pots and a ploughshare leaning by it; tools on pegs under the front beam, squared up.
    ``low`` how much lower the hearth (its chimney with it), the bellows and the anvil stand: at 0 the hearth's top is 340
    up and the anvil's 330, a person's shoulders (he is 530 to the hat's tip); 60 puts them at his waist.
    ``snug`` True = the roof is filled up to the chimney both sides (False leaves a slot 60 to 90 wide on one side of it,
    the sky through the roof from eave to ridge, wherever the planks' widths do not come out even with the stack).
    ``lit`` True = the coals and flames glow ('flame'); False = cold coals (the lamps-out render of a lamps pair).
    Returns the fire's place (x, n, up): put the room's light there (``S.point``, about 90: in this sun the fire shows
    only inside its shed) and name it in the room's lights.json."""
    fx0, fz0, fx1, fz1 = rect
    hx_, hn_ = hearth if hearth is not None else (fx0 + 0.63 * (fx1 - fx0), fz0 + 0.53 * (fz1 - fz0))
    wood, metal = mb("wood", piece), mb("metal", piece)
    for (x, n, h, hd) in ((fx0 + 40, fz0 + 40, front, (1, 0)), (fx1 - 50, fz0 + 40, front, (-1, 0)), (fx0 + 40, fz1 - 40, back, (1, 0)),
                          (fx1 - 50, fz1 - 40, back, (-1, 0))):
        rib(mb, rng, (x, n, -20.0), h + 20.0, reach=46.0, heading=hd, piece=piece)
        whitewash_band(mb, rng, (x, n, 0.0), 34.0, 150.0, piece=piece)
    rc = B.pick(rng, RIB, 1, 0.05)[0]
    for n, h in ((fz0 + 40, front - 4.0), (fz1 - 40, back - 4.0)):
        timber(wood, [(fx0 - 10, n, h), (fx1 + 10, n, h)], 40.0, 44.0, rc, rng=rng)
    run = fz1 - fz0 - 80.0
    th = math.atan2(back - front, run)
    slope = np.array([0.0, math.cos(th), math.sin(th)])
    span = math.hypot(run, back - front) + 140.0
    hs = hx_ - (fx0 - 30)                                           # the chimney's place along the roof
    cut = (hn_ + 20.0 - (fz0 - 34.0)) / math.cos(th) - 40.0         # and up it: the roof stops short of the stack there
    hull_planks(mb, rng, (fx0 - 30, fz0 - 34, front + 4.0), (1, 0, 0), slope, fx1 - fx0 + 60, span, upright=True, plank=165.0, stripe="wander",
                ragged=22.0, bare=0.25, rivets=300.0, keep=lambda s, h: abs(s - hs) > 150, piece=piece)
    if snug:                                                        # the slots left between those planks and the stack's own strip
        pw_ = (fx1 - fx0 + 60) / max(1, int(round((fx1 - fx0 + 60) / 165.0)))
        mids = (np.arange(int(round((fx1 - fx0 + 60) / pw_))) + 0.5) * pw_
        gone = mids[np.abs(mids - hs) <= 150]
        tw = copy.deepcopy(rng)
        for a_, b_ in ((gone.min() - pw_ / 2, hs - 128.0), (hs + 128.0, gone.max() + pw_ / 2)):
            if b_ - a_ > 12.0:
                hull_planks(mb, tw, (fx0 - 30 + a_, fz0 - 34, front + 3.0), (1, 0, 0), slope, b_ - a_, span - 8.0, upright=True, plank=b_ - a_, stripe=None,
                            bare=0.5, rivets=300.0, piece=piece)
    hull_planks(mb, rng, (fx0 - 30 + hs - 150, fz0 - 34, front + 4.0), (1, 0, 0), slope, 300.0, cut, upright=True, plank=150.0, stripe=None,
                bare=0.4, rivets=None, piece=piece)
    # the hearth: a block of dry stone, the coals on it; the chimney's breast on its back half, a black mouth over the coals
    hxw, hnw, top = 250.0, 170.0, 340.0 - low                       # (built as it was and stood ``low`` deeper in the ground)
    A.box(mb("dark", piece), (hx_, hn_, top / 2 - 5), (2 * hxw - 60, 2 * hnw - 60, top - 10), B.hexc("#1c1a1a"))
    ring = [(hx_ - hxw + 30, hn_ - hnw + 30), (hx_ + hxw - 30, hn_ - hnw + 30), (hx_ + hxw - 30, hn_ + hnw - 30), (hx_ - hxw + 30, hn_ + hnw - 30),
            (hx_ - hxw + 30, hn_ - hnw + 30)]
    dry_wall(mb, rng, ring, -10.0 - low, top, thick=60.0, course=56.0, cap=24.0, cap_over=6.0, piece=piece)
    chimney(mb, rng, (hx_, hn_ + 95), (250.0, 150.0), top - 10.0, stack - low, plume=plume, wind=wind, piece=piece)
    mb("dark", piece).add([(hx_ - 112, hn_ + 17, top + 4), (hx_ + 112, hn_ + 17, top + 4), (hx_ + 112, hn_ + 17, top + 200), (hx_ - 112, hn_ + 17, top + 200)],
                          B.hexc("#0d0b0a"), quads=[(0, 1, 2, 3)])
    stones(mb("dressed", piece), [(hx_, hn_ + 12, top + 214)], (262, 40, 30), 0.0, B.pick(rng, DRY_STONE, 1, 0.04) * 0.6, rng, chip=0.05)   # its lintel, sooted
    fire = np.array([(hx_ + rng.uniform(-120, 120), hn_ - 50 + rng.uniform(-50, 50), top + 12.0) for _ in range(14)])
    if lit:
        B.blobs(mb("flame", piece), fire, (30, 26, 16), B.pick(rng, ["#e8602a", "#f07830", "#e06a2c", "#d84a1c"], len(fire), 0.1) * 0.6, rng, lump=0.25, rings=4, segs=7)
        fl = fire[:6] + UP * 20
        B.leaves(mb("flame", piece), fl, UP + rng.normal(0, 0.25, (6, 3)), np.array([0.0, -1.0, 0.2]), rng.uniform(60, 105, 6), 28.0,
                 B.pick(rng, ["#f08a3c", "#f09a48"], 6, 0.08) * 0.6)
    else:
        B.blobs(mb("clay", piece), fire, (30, 26, 16), B.pick(rng, ["#3a3634", "#2e2b2a", "#46413e"], len(fire), 0.1), rng, lump=0.25, rings=4, segs=7)
    # the bellows on their block, the anvil on its stump with a hammer left on it, the quench tub, the coal
    bl = np.array([hx_ - hxw - 150.0, hn_ - 20, -low])
    mb("clay", piece).add([bl + (0, -90, 200), bl + (0, 90, 200), bl + (150, 26, 250), bl + (150, -26, 250), bl + (0, -90, 330), bl + (0, 90, 330),
                           bl + (150, 26, 280), bl + (150, -26, 280)], B.hexc("#5a4638"), quads=_BOXQ)
    A.box(wood, bl + (60, 0, 100), (150, 150, 200), B.pick(rng, RIB, 1, 0.05)[0])
    B.tube(metal, [bl + (150, 0, 266), bl + (240, 0, 300)], [14, 8], B.hexc("#3d3f44"), sides=6)
    ax, an = fx0 + 230.0, fz0 + 130.0
    B.lathe(mb("bark", piece), [(84, -10), (88, 120), (80, 232)], (ax, an, -low), B.pick(rng, PINE_BARK, 1, 0.05)[0], segs=12, wobble=0.05, close_top=True)
    A.box(metal, (ax, an, 300 - low), (190, 76, 60), B.hexc("#3d3f44"))
    A.box(metal, (ax, an, 250 - low), (90, 56, 44), B.hexc("#35373c"))
    B.tube(metal, [(ax + 95, an, 305 - low), (ax + 190, an, 312 - low)], [26, 6], B.hexc("#3d3f44"), sides=8)
    B.tube(wood, [(ax - 40, an - 50, 330 - low), (ax - 10, an - 46, 338 - low), (ax + 160, an - 20, 420 - low)], 6.0, B.pick(rng, SPAR, 1, 0.05)[0], sides=5, rng=rng)
    A.box(metal, (ax - 44, an - 50, 342 - low), (60, 28, 28), B.hexc("#44464b"))
    tx, tn = fx1 - 90.0, fz0 + 120.0
    A.barrel(B, mb, rng, (tx, tn, 0.0), r=96.0, h=150.0, lid=False, colours=SHIP_TIMBER + SILVER, piece=piece)
    ta = np.linspace(0, 2 * math.pi, 17)[:-1]
    mb("water", piece).add(np.vstack([[(tx, tn, 128.0)], np.stack([tx + np.cos(ta) * 76, tn + np.sin(ta) * 76, np.full(16, 128.0)], -1)]), B.hexc("#22343c"),
                           tris=[(0, 1 + k, 1 + (k + 1) % 16) for k in range(16)])
    B.blobs(mb("clay", piece), [(fx1 - 130.0, fz1 - 110.0, 40.0), (fx1 - 200.0, fz1 - 90.0, 30.0), (fx1 - 90.0, fz1 - 170.0, 26.0)], (110, 90, 70),
            B.hexc("#2a2826"), rng, lump=0.3)
    # the rack along the west side: blades; under its far end a shelf of mended pots; a ploughshare leaning by it
    rx, r0, r1 = fx0 + 96.0, fz0 + 120.0, fz0 + 450.0
    for n in (r0, r1):
        timber(wood, [(rx, n, -10), (rx, n, 540)], 34.0, 34.0, B.pick(rng, RIB, 1, 0.05)[0], up=(0, 1, 0), rng=rng)
    for hz in (210.0, 500.0):
        timber(wood, [(rx, r0 - 15, hz), (rx, r1 + 15, hz)], 30.0, 36.0, B.pick(rng, SHIP_TIMBER, 1, 0.05)[0], rng=rng)
    for k in range(5):
        n = r0 + 30.0 + k * 44
        timber(metal, [(rx - 22, n, 250), (rx - 22, n + 8, 500 + rng.uniform(0, 30))], 20.0, 5.0, B.hexc("#aeb3b9") * rng.uniform(0.9, 1.05), up=(0, 1, 0), rng=rng)
        A.box(mb("bronze", piece), (rx - 22, n, 244), (10, 52, 12), B.hexc(PAL["brass"]) * 0.9)
        A.box(wood, (rx - 22, n - 2, 214), (12, 14, 50), B.hexc("#4a3a30"))
    A.box(wood, (rx - 10, r1 - 55.0, 96), (150, 150, 14), B.pick(rng, SILVER, 1, 0.05)[0])
    for (dn, r, h) in ((-34, 44, 62), (38, 36, 50)):
        B.lathe(metal, [(r * 0.6, 0), (r, h * 0.4), (r * 0.95, h * 0.9), (r * 1.05, h)], (rx - 10, r1 - 55.0 + dn, 104.0), B.hexc("#2f3034"), segs=12, close_top=True)
    metal.add([(rx - 70, r1 + 105.0, 0), (rx + 40, r1 + 105.0, 0), (rx + 70, r1 + 135.0, 190), (rx - 20, r1 + 150.0, 300)], B.hexc("#8f949a"), quads=[(0, 1, 2, 3)])
    for k, x in enumerate(np.arange(fx0 + 150, fx0 + 470, 80.0)):
        timber(metal if k % 2 else wood, [(x, fz0 + 20, front - 30), (x, fz0 + 20, front - 30 - rng.uniform(170, 240))], 10.0, 8.0,
               B.hexc("#3d3f44") if k % 2 else B.pick(rng, SPAR, 1, 0.05)[0], up=(0, 1, 0), rng=rng)
    return np.array([hx_, hn_ - 90.0, top + 60.0])


# --------------------------------------------------------------------------- the Spur's plants
def thistles(mb, rng, pts, size=(150.0, 260.0), *, wind=WIND, piece=0):
    """Thistles (STYLE.md, *Plants*: from the Shrine eastward, more of them toward the Spur, thick round the camp's edges
    and the Signal Tower; the camp's emblem). Each at ``pts`` [(x, n, up)]: a rosette of spiked grey-green leaves, one to
    three stems leaning a little downwind, a green bulb and a purple tuft on each. ``size`` their height. They stand up:
    keep them off the floor and away from its front edge, or give them a ``piece``."""
    pts = np.asarray(pts, float).reshape(-1, 3)
    if not len(pts):
        return
    w = unit(np.asarray(wind, float))
    LB, LA, LL, LC = [], [], [], []           # leaves: base, axis, length, colour
    HB, HR, HC = [], [], []                   # bulbs
    TB, TA, TL = [], [], []                   # tufts
    for p in pts:
        h = rng.uniform(*size)
        k = int(rng.integers(7, 11))
        th = rng.uniform(0, 2 * math.pi) + np.arange(k) * 2 * math.pi / k
        for a in th:
            LB.append(p + UP * 4); LA.append(unit(np.array([math.cos(a), math.sin(a), rng.uniform(0.25, 0.7)])))
            LL.append(h * rng.uniform(0.34, 0.5)); LC.append(B.pick(rng, THISTLE_LEAF, 1, 0.08)[0])
        for _ in range(int(rng.integers(1, 4))):
            hs = h * rng.uniform(0.7, 1.0)
            tip = p + UP * hs + w * hs * rng.uniform(0.05, 0.2) + rng.normal(0, hs * 0.1, 3) * np.array([1, 1, 0])
            mid = (p + tip) / 2 + rng.normal(0, hs * 0.04, 3)
            B.tube(mb("leaf", piece), [p, mid, tip], [h * 0.022 + 2, h * 0.016 + 1.5, h * 0.012 + 1.5], B.pick(rng, THISTLE_LEAF, 1, 0.06)[0] * 0.85,
                   sides=4, cap=False, rng=rng)
            a = rng.uniform(0, 6)
            LB.append(mid); LA.append(unit(np.array([math.cos(a), math.sin(a), 0.5]))); LL.append(h * 0.22); LC.append(B.pick(rng, THISTLE_LEAF, 1, 0.08)[0])
            r = h * rng.uniform(0.05, 0.07) + 3
            HB.append(tip); HR.append((r, r, r * 1.25)); HC.append(B.pick(rng, THISTLE_LEAF, 1, 0.06)[0] * 0.8)
            for _j in range(7):
                TB.append(tip + UP * r * 0.8); TA.append(unit(np.array([rng.normal(0, 0.45), rng.normal(0, 0.45), 1.0]))); TL.append(r * rng.uniform(1.5, 2.2))
    LL = np.array(LL)
    B.leaves(mb("leaf", piece), np.array(LB), np.array(LA), UP + rng.normal(0, 0.2, (len(LB), 3)), LL, LL * 0.28, np.array(LC), fold=0.3)
    B.blobs(mb("leaf", piece), np.array(HB), np.array(HR), np.array(HC), rng, lump=0.1, rings=4, segs=6)
    TL = np.array(TL)
    B.leaves(mb("leaf", piece), np.array(TB), np.array(TA), np.array([0.3, 0.9, 0.2]) + rng.normal(0, 0.4, (len(TB), 3)), TL, TL * 0.42,
             B.pick(rng, THISTLE_HEAD, len(TB), 0.08), fold=0.2)


def tufts(mb, rng, pts, size=(40.0, 90.0), *, blades=12, colours=None, wind=WIND, piece=0):
    """Tufts of dry grass in the rock's cracks and at a wall's foot (the Spur is dry: STYLE.md, *The light*), each at
    ``pts`` [(x, n, up)], ``size`` tall, ``blades`` blades leaning downwind. Bare rock, tufts, thistles: no pines here."""
    pts = np.asarray(pts, float).reshape(-1, 3)
    if not len(pts):
        return
    M = len(pts)
    w = unit(np.asarray(wind, float))
    h = np.repeat(rng.uniform(*size, M), blades)
    base = np.repeat(pts, blades, axis=0) + rng.normal(0, 1, (M * blades, 3)) * (h * 0.16)[:, None] * np.array([1, 1, 0])
    lean = w[None, :] * rng.uniform(0.2, 0.7, (M * blades, 1)) + rng.normal(0, 0.3, (M * blades, 3)) * np.array([1, 1, 0])
    B.blades(mb("leaf", piece), base, lean, h * rng.uniform(0.6, 1.0, M * blades), h * 0.07 + 2, B.pick(rng, list(colours or DRY_GRASS), M * blades, 0.1), rng)


def _again(mb, rng, build, *old, new):
    """Build a part at another size with every random number after it unchanged: the part as it was is drawn into nothing
    from ``rng`` itself, and the new one built from a copy of the stream taken before it."""
    twin = copy.deepcopy(rng)
    build(lambda *_a, **_k: B.MB(), rng, *old)
    return build(mb, twin, *new)


# --------------------------------------------------------------------------- the *Thistle*: the upturned hull
def hull_section(a, bilge=3.0, flat=2.2, deadrise=0.24):
    """A ship's bottom, keel up: how high (0..1) it stands at ``a`` across (-1 one gunwale, 0 the keel, +1 the other): a
    ridge at the keel, falling gently (the deadrise), the bilge turning, then steep sides down to the gunwales."""
    a = np.clip(np.abs(np.asarray(a, float)), 0.0, 1.0)
    return np.maximum(1.0 - a ** bilge, 0.0) ** (1.0 / flat) * (1.0 - deadrise * a)


class Hull:
    """The upturned hull's shape (``upturned_hull`` builds on it and returns it). Its own frame: ``across`` out from the
    keel line (east + before it is turned), ``along`` from the broken stern toward the bow, ``up``.
      ``at(across, along, up)``  a point of that frame in the world
      ``surf(t, q, out)``        the skin: ``t`` 0 (stern) .. 1 (bow) along it, ``q`` 0 (the west gunwale) .. 0.5 (the keel)
                                 .. 1 (the east gunwale) round it by girth, ``out`` off the skin. Returns (points, normals)
      ``half_beam(t)``, ``keel_height(t)``, ``gunwale(t)`` (how far the sheer lifts the gunwales off the ground amidships)
      ``cut``                    how far along the planking starts (``strip`` of its length)"""

    def __init__(self, stern, yaw, length, beam, height, *, sheer=170.0, base=-20.0, bilge=3.0, deadrise=0.24):
        self.stern3 = np.array([stern[0], stern[1], 0.0])
        self.length, self.beam, self.height, self.sheer, self.base = float(length), float(beam), float(height), float(sheer), float(base)
        a = math.radians(yaw)
        self.yaw = a
        self.ex = np.array([math.cos(a), math.sin(a), 0.0])
        self.ey = np.array([-math.sin(a), math.cos(a), 0.0])
        nt, nq = 141, 161
        self.T, self.Q = np.linspace(0, 1, nt), np.linspace(0, 1, nq)
        af = np.linspace(-1, 1, 801)
        uf = hull_section(af, bilge, 2.2, deadrise)
        G = np.zeros((nt, nq, 3))
        self.girth = np.zeros(nt)
        for i, t in enumerate(self.T):
            b, h, g = max(self.half_beam(t), 0.5), self.keel_height(t), self.gunwale(t)
            x, z = b * af, g * (1 - uf) + h * uf
            s = np.concatenate([[0], np.cumsum(np.hypot(np.diff(x), np.diff(z)))])
            self.girth[i] = s[-1]
            G[i, :, 0] = np.interp(self.Q, s / s[-1], x)
            G[i, :, 1] = self.length * t
            G[i, :, 2] = self.base + np.interp(self.Q, s / s[-1], z)
        self.G = G
        self.W = self.stern3 + G[..., 0:1] * self.ex + G[..., 1:2] * self.ey + G[..., 2:3] * UP
        n = np.cross(np.gradient(self.W, axis=1), np.gradient(self.W, axis=0))
        ln = np.linalg.norm(n, axis=-1, keepdims=True)
        n = n / np.maximum(ln, 1e-9)
        for i in range(1, nt):                                     # at the stem the skin closes to a line: carry the last good normal on
            bad = ln[i, :, 0] < 1e-3
            n[i, bad] = n[i - 1, bad]
        self.N = n
        self.cut = 0.0

    def _f(self, t):
        return max(math.sin(math.pi * (0.3 + 0.7 * min(max(t, 0.0), 1.0))), 0.0) ** 0.5

    def half_beam(self, t):
        return self.beam * (0.1 + 0.9 * self._f(t)) * (1 - min(max((t - 0.78) / 0.22, 0.0), 1.0) ** 2.2)

    def keel_height(self, t):
        return self.height * (0.5 + 0.5 * self._f(t)) * (1 - 0.5 * min(max((t - 0.8) / 0.2, 0.0), 1.0) ** 2)

    def gunwale(self, t):
        return self.sheer * math.sin(math.pi * min(max(t, 0.0), 1.0)) ** 1.5

    def at(self, across, along, up=0.0):
        return self.stern3 + self.ex * across + self.ey * along + UP * up

    def surf(self, t, q, out=0.0):
        t, q, o = np.broadcast_arrays(np.clip(np.asarray(t, float), 0, 1), np.clip(np.asarray(q, float), 0, 1), np.asarray(out, float))
        fi, fj = t * (len(self.T) - 1), q * (len(self.Q) - 1)
        i0 = np.clip(np.floor(fi).astype(int), 0, len(self.T) - 2)
        j0 = np.clip(np.floor(fj).astype(int), 0, len(self.Q) - 2)
        a, b = (fi - i0)[..., None], (fj - j0)[..., None]

        def bil(g):
            return g[i0, j0] * (1 - a) * (1 - b) + g[i0 + 1, j0] * a * (1 - b) + g[i0, j0 + 1] * (1 - a) * b + g[i0 + 1, j0 + 1] * a * b
        nn = unit(bil(self.N))
        return bil(self.W) + nn * o[..., None], nn

    def inside_height(self, t, across):
        """How high the skin stands over ``across`` at ``t`` (for a bulkhead's planks)."""
        i = int(round(min(max(t, 0.0), 1.0) * (len(self.T) - 1)))
        h = len(self.Q) // 2
        return float(np.interp(abs(across), self.G[i, h:, 0], self.G[i, h:, 2]))


def upturned_hull(mb, rng, stern, *, yaw=0.0, length=2800.0, beam=520.0, height=780.0, strip=0.16, ragged=1.0, plank=180.0,
                  run=(1100.0, 1500.0), rib_gap=190.0, bare=0.1, patchy=0.6, light=1.0, stripe_row=1, stripe_w=66.0, sheer=170.0,
                  hatches=((0.36, 0.9), (0.6, 0.9), (0.8, 0.9)), ropes=(0.3, 0.52, 0.73, 0.9), footing=True, bulkhead=True,
                  pipe=(0.44, 0.62), emblem=None, door=None, wind=WIND, piece=0):
    """The *Thistle*'s hull, turned over: keel up, lying on its gunwales, the barracks (STYLE.md, *The Spur's kit*; the
    Drill Yard's brief, change 1). It must read as a BOAT: the keel a dark spine on top running down into the stem at the
    bow, the turn of the bilge, the sides drawing in to the stem, the planks in rows along its length (pink, more
    bleached toward the keel where the sun is on them all day; butted every ``run`` units; bare silvered ones and bare
    patches), the cream stripe an unbroken line near the gunwales (these planks are still where the shipwrights put
    them), rivet rows at every frame with rust tears, and at the stern end, where the cabin broke away, the bare ribs.

    ``stern`` (x, n) where the keel line starts on the ground; ``yaw`` degrees its bow is swung from due north
    (anticlockwise seen from above; the Yard's -14 swings it east so its flank shows); ``length``, ``beam`` (HALF the
    beam at the gunwales), ``height`` (the keel's).
    ``strip``   THE SHARE OF ITS LENGTH STRIPPED TO THE RIBS from the stern end (0 = whole, 1 = a skeleton). The Drill
                Yard's 0.16 leaves the ribs bare as the barracks' porch; HG_YARD_E raises it (the planks are coming off
                and stacked: ``plank_stack``); the Spur Gate shows whichever state its story row has.
    ``ragged``  how unevenly the planking ends there, in frame bays (0 = sawn off in one line)
    ``plank``   a strake's width at the widest section; ``rib_gap`` the frames' spacing; ``bare`` the share of bare
                planks and ``patchy`` how much of the rest has lost its paint in patches
    ``light``   scales the paint's own colour. THE DRILL YARD GIVES 1.3: its camera sees the hull's east half, and the
                campaign's sun (from the west-south-west) lights that half at a third to two thirds of what it gives
                level ground, so paint of the kit's own pink came out a dark mauve there, darker than the earth
    ``stripe_row`` which strake up from each gunwale carries the cream stripe (1 = the sheer stripe, under the gunwale as
                the ship floated; the Drill Yard gives 2, the turn of the bilge, because its camera sees the strake under
                the gunwale steeply, in shade and behind the things that stand along the flank), ``stripe_w`` its width
                (keep it well under half a strake: at 96 it read as a row of pale planks, not as a line)
    ``sheer``   how far the gunwales stand off the ground amidships; ``footing`` fills that gap with dry stone
    ``hatches`` [(t, q)] hatches cut in the skin for windows, each with a propped shutter; ``ropes`` [t] where a tarred
                rope is thrown over it with a stone on each end; ``pipe`` (t, q) the stovepipe, smoking downwind (None =
                none); ``bulkhead`` the plank wall with a door that shuts the planked part, set under the last bare rib;
                ``emblem`` (t, q0, q1) the ship's thistle painted on its side, its foot at q0 and its head at q1 (e.g.
                (0.475, 0.855, 0.985): on the topside by the gunwale, upside down as the ship is). None = none: the
                Drill Yard's camera sees that part of the flank steeply and in shade, and its thistle is beside the
                name on the cabin's transom, where STYLE.md puts it. t and q as ``Hull.surf``.
    ``door``    (clear width, height) of the bulkhead's door; None = the first one, 244 x 442 (a person is 530)
    Everything stands inside ``beam`` + 100 of the keel line. Returns the ``Hull`` (``hull.surf``, ``hull.at`` to put
    things on it and beside it; ``hull.cut`` where the planking starts; ``hull.bulkhead`` how far along the bulkhead is)."""
    H = Hull(stern, yaw, length, beam, height, sheer=sheer)
    n_side = max(3, int(round(0.5 * float(H.girth.max()) / plank)))
    NS = 2 * n_side
    cut = float(np.clip(strip, 0.0, 1.0)) * length
    H.cut = cut
    m = mb("paint", piece)
    wood = mb("wood", piece)
    silver = B.pick(rng, SILVER, 1, 0.04)[0]
    seed = int(rng.integers(1000))
    starts = []
    for j in range(NS):
        topness = 1 - abs(2 * (j + 0.5) / NS - 1)
        s = 0.0 if strip <= 0 else max(0.0, cut + rng.uniform(-0.4, 1.0) * ragged * rib_gap)
        starts.append(s)
        first = True
        while s < length - 30:
            ln = rng.uniform(*run) * (rng.uniform(0.35, 1.0) if first else 1.0)
            first = False
            s0, s1 = s, min(s + ln, length)
            if length - s1 < 260:
                s1 = length
            s = s1
            cs = np.unique(np.concatenate([[s0, s0 + 7.0], np.arange(math.ceil((s0 + 8) / 70.0) * 70.0, s1 - 8, 70.0), [s1 - 7.0, s1]]))
            rows = (j + np.array([0.0, 0.045, 0.955, 1.0])) / NS
            TT, QQ = np.meshgrid(cs / length, rows, indexing="ij")
            off = np.full(TT.shape, rng.uniform(0.0, 5.0))
            off[:, [0, 3]] = -5.0
            off[[0, -1], :] = -5.0
            P, _n = H.surf(TT, QQ, off)
            if rng.uniform() < bare:
                c0 = B.pick(rng, SILVER, 1, 0.06)[0]
            else:
                c0 = lerp(B.pick(rng, HULL_PINK, 1, 0.05)[0], B.pick(rng, HULL_BLEACH, 1, 0.04)[0], 0.25 + 0.5 * topness) * light
            pt = np.clip((B.fbm(cs / 230.0 + 3.1 * j, np.full(len(cs), j * 1.7), 3, seed) - 0.6) * 7.0, 0, 1) * patchy
            C = np.repeat(lerp(c0[None, :], silver[None, :], pt[:, None])[:, None, :], 4, axis=1)
            C[:, [0, 3]] *= 0.4
            C[[0, -1], :] *= 0.45
            uv = np.stack([np.broadcast_to(cs[:, None] / 100.0 + rng.uniform(0, 30), TT.shape),
                           np.broadcast_to(np.array([0.0, 0.08, 1.7, 1.8])[None, :] + rng.uniform(0, 30), TT.shape)], -1)
            quad_grid(m, P, C, uv=uv, smooth_=False)
    planked = max(starts)                                           # from here on every strake is on
    # the cream stripe: one unbroken line along each side, a strake up from the gunwale
    for jq in ((stripe_row + 0.5) / NS, 1 - (stripe_row + 0.5) / NS):
        s0 = starts[int(jq * NS)]
        cs = np.arange(s0 + 8, length * 0.975, 60.0)
        if len(cs) < 2:
            continue
        hw = 0.5 * stripe_w / np.interp(cs / length, H.T, H.girth)
        TT = np.repeat((cs / length)[:, None], 3, axis=1)
        QQ = jq + hw[:, None] * np.array([-1.0, 0.0, 1.0])[None, :]
        P, _n = H.surf(TT, QQ, 6.5)
        gone = np.clip((B.fbm(cs / 150.0 + 9, np.zeros(len(cs)) + jq * 7, 3, seed + 3) - 0.74) * 8.0, 0, 1)   # worn through in a few places only
        C = lerp(B.pick(rng, CREAM, 1, 0.03)[0][None, :] * min(light, 1.15), B.hexc(HULL_PINK[0])[None, :] * light, gone[:, None])
        quad_grid(m, P, np.repeat(C[:, None, :], 3, axis=1), smooth_=False)
    # rivets at every frame, rust tears running down the skin
    rs = np.arange(rib_gap * 0.5, length * 0.96, rib_gap)
    RT, RQ = [], []
    for j in range(NS):
        for f in (0.27, 0.73):
            ok = rs > starts[j] + 20
            RT += list(rs[ok] / length)
            RQ += [(j + f) / NS] * int(ok.sum())
    if RT:
        RT, RQ = np.array(RT), np.array(RQ)
        RP, RN = H.surf(RT, RQ, 5.0)
        B.blobs(mb("metal", piece), RP, (8.0, 8.0, 8.0), B.pick(rng, IRON, len(RP), 0.08), rng, lump=0.1, rings=4, segs=6)
        rc = B.hexc(RUST)
        for k in np.nonzero(rng.uniform(0, 1, len(RT)) < 0.4)[0]:
            g = float(np.interp(RT[k], H.T, H.girth))
            dq = rng.uniform(50, 170) / g * (1.0 if RQ[k] > 0.5 else -1.0)
            qq = np.clip(RQ[k] + dq * np.array([0.0, 0.5, 1.0]), 0.002, 0.998)
            tp, _n = H.surf(np.full(3, RT[k]), qq, 6.0)
            ribbon(m, tp, 11.0, H.ey, rc * rng.uniform(0.9, 1.12), taper=0.3)
    # the frames, bare where the planks are off; the gunwales, the bilge stringers, the keel and the stem
    for s in np.arange(0.0, min(planked + rib_gap * 0.6, length * 0.97), rib_gap):
        qs = np.linspace(0, 1, 37)
        P, Nn = H.surf(np.full(37, s / length), qs, -38.0)
        timber(wood, P, 46.0, 64.0, lerp(B.pick(rng, RIB, 1, 0.07)[0], silver, 0.5 if s < planked - 30 else 0.0), up=Nn, rng=rng)   # bare ones weathered
    ts = np.linspace(0, 1, 49)
    for q in (0.0, 1.0):
        P, Nn = H.surf(ts, np.full(49, q), -6.0)
        timber(wood, P, 56.0, 50.0, B.pick(rng, RIB, 1, 0.05)[0], up=Nn, rng=rng)
    if planked > 60:
        tb = np.linspace(0, min(1.0, (planked + 80) / length), 13)
        for q in (0.2, 0.8):
            P, Nn = H.surf(tb, np.full(13, q), -86.0)
            timber(wood, P, 40.0, 40.0, B.pick(rng, RIB, 1, 0.05)[0] * 1.05, up=Nn, rng=rng)
    keel_c = B.pick(rng, RIB, 1, 0.04)[0] * 0.8
    P, Nn = H.surf(ts, np.full(49, 0.5), 30.0)
    timber(wood, P, 74.0, 92.0, keel_c, up=Nn, rng=rng)
    kh = H.keel_height(1.0)
    timber(wood, [P[-1], H.at(0, length + 46, H.base + kh * 0.6), H.at(0, length + 74, H.base)], 70.0, 80.0, keel_c, up=H.ey, rng=rng)   # the stem
    timber(wood, [P[0], P[0] - H.ey * 70 - UP * 50, P[0] - H.ey * 96 - UP * 170], [74, 66, 50], [92, 70, 44], keel_c * 1.1, up=H.ey, rng=rng)  # the sternpost, broken short
    # the dry-stone footing under the gunwales, where the sheer lifts them
    if footing:
        C, S_, Y = [], [], []
        for q in (0.0, 1.0):
            for s in np.arange(max(planked, 0.0) + 40, length * 0.97, 96.0):
                g = H.gunwale(s / length)
                if g < 24:
                    continue
                p = H.surf(s / length, q)[0]
                nc = max(1, int(math.ceil((g + 6) / 44.0)))
                ch = (g + 6) / nc
                for c_ in range(nc):
                    C.append((p[0], p[1], H.base + 10 + (c_ + 0.5) * ch)); S_.append((92 + rng.uniform(-10, 8), 74 - 5 * c_, ch - 3)); Y.append(H.yaw + math.pi / 2 + rng.normal(0, 0.03))
        if C:
            stones(mb("dressed", piece), C, S_, Y, B.pick(rng, DRY_STONE, len(C), 0.07), rng)
    # the bulkhead that shuts the planked part, a door in its middle
    H.bulkhead = planked + 16.0

    def bulk(mb, rng, dw, dh):
        m, wood = mb("paint", piece), mb("wood", piece)
        tb_ = H.bulkhead / length
        bb = H.half_beam(tb_)
        xs = np.arange(-bb + 40, bb - 30, 74.0)
        hs_ = np.array([H.inside_height(tb_, x) - H.base - 16 for x in xs])
        ok = (hs_ > 60) & (np.abs(xs) > dw + 10)
        p0 = np.array([H.at(x, H.bulkhead, H.base) for x in xs[ok]])
        cl = np.array([B.pick(rng, SILVER if rng.uniform() < 0.45 else (HULL_PINK if rng.uniform() < 0.6 else SHIP_TIMBER), 1, 0.07)[0] for _ in range(int(ok.sum()))])
        B.planks(m, p0, UP, -H.ex, hs_[ok], 70.0, 16.0, cl, rng=rng)
        over = np.array([H.at(x, H.bulkhead, H.base + dh + 8) for x in xs[~ok & (np.abs(xs) <= dw + 10)]])    # the boards over the door
        if len(over):
            oh = np.array([H.inside_height(tb_, x) - H.base - 16 - (dh + 8) for x in xs[~ok & (np.abs(xs) <= dw + 10)]])
            B.planks(m, over, UP, -H.ex, np.maximum(oh, 20.0), 70.0, 16.0, B.pick(rng, SILVER, len(over), 0.07), rng=rng)
        d0 = H.at(0, H.bulkhead - 10, H.base)
        mb("dark", piece).add([d0 - H.ex * dw, d0 + H.ex * dw, d0 + H.ex * dw + UP * dh, d0 - H.ex * dw + UP * dh], B.hexc("#15110f"), quads=[(0, 1, 2, 3)])
        for sx in (-1, 1):
            timber(wood, [d0 + H.ex * sx * (dw + 16) - H.ey * 8, d0 + H.ex * sx * (dw + 16) - H.ey * 8 + UP * (dh + 18)], 34.0, 26.0, B.pick(rng, RIB, 1, 0.06)[0], up=H.ey, rng=rng)
        timber(wood, [d0 - H.ex * (dw + 38) - H.ey * 8 + UP * (dh + 20), d0 + H.ex * (dw + 38) - H.ey * 8 + UP * (dh + 20)], 30.0, 34.0, B.pick(rng, RIB, 1, 0.06)[0], rng=rng)
    if bulkhead and planked < length * 0.9:
        if door is None:
            bulk(mb, rng, 122.0, 462.0)
        else:
            _again(mb, rng, bulk, 122.0, 462.0, new=(door[0] / 2.0, door[1] - H.base))
    # hatches cut for windows, a shutter propped open on each
    for (t, q) in hatches:
        if t * length < planked + 150:
            continue
        g = float(np.interp(t, H.T, H.girth))
        ht, hq = 78.0 / length, 0.5 * 118.0 / g
        tq = np.array([(t - ht, q - hq), (t + ht, q - hq), (t + ht, q + hq), (t - ht, q + hq)])
        P4, N4 = H.surf(tq[:, 0], tq[:, 1], 7.0)
        mb("dark", piece).add(P4, B.hexc("#1a1512"), quads=[(0, 1, 2, 3)])
        nn = unit(N4.mean(0))
        fc = B.pick(rng, RIB, 1, 0.06)[0]
        for a_, b_ in ((0, 1), (1, 2), (2, 3), (3, 0)):
            timber(wood, [P4[a_] + nn * 3, P4[b_] + nn * 3], 14.0, 10.0, fc, up=nn, rng=rng)
        top_e = (0, 1) if q > 0.5 else (3, 2)                       # the edge nearer the keel: the shutter hinges there
        low_e = (3, 2) if q > 0.5 else (0, 1)
        h0, h1 = P4[top_e[0]] + nn * 6, P4[top_e[1]] + nn * 6
        down = unit(0.5 * (P4[low_e[0]] + P4[low_e[1]]) - 0.5 * (P4[top_e[0]] + P4[top_e[1]]))
        sw = unit(nn * math.sin(math.radians(58)) + down * math.cos(math.radians(58)))
        Ls = float(np.linalg.norm(P4[low_e[0]] - P4[top_e[0]]))
        B.planks(m, [(h0 + h1) / 2], sw, unit(h1 - h0), Ls, float(np.linalg.norm(h1 - h0)), 12.0, B.pick(rng, SILVER if rng.uniform() < 0.5 else HULL_PINK, 1, 0.06), rng=rng)
        B.tube(wood, [(h0 + h1) / 2 + sw * Ls * 0.9, 0.5 * (P4[low_e[0]] + P4[low_e[1]]) + nn * 4], 4.5, B.pick(rng, SPAR, 1, 0.05)[0], sides=4, rng=rng)
    # stones on tarred ropes over it, against the wind
    for t in ropes:
        if t * length < planked + 60:
            continue
        P, _n = H.surf(np.full(29, t), np.linspace(0, 1, 29), 11.0)
        tc = B.pick(rng, TAR, 1, 0.06)[0]
        B.tube(mb("rope", piece), P, 6.5, tc, sides=5, cap=False, rng=rng)
        for end, sx in ((0, -1.0), (-1, 1.0)):
            st = H.at(sx * (H.half_beam(t) + 74), length * t + rng.uniform(-24, 24), H.base + 20)
            B.tube(mb("rope", piece), [P[end], st + UP * 46], 6.5, tc, sides=5, cap=False, rng=rng)
            A.rock_block(B, mb, rng, st + UP * 26, (rng.uniform(46, 58), rng.uniform(40, 52), rng.uniform(34, 46)), piece=piece, colours=LIME_BEDS, mat="rock", cuts=8,
                         rings=7, segs=10)
    if pipe is not None and pipe[0] * length > planked + 80:
        pp = H.surf(pipe[0], pipe[1])[0]
        stovepipe(mb, rng, pp - UP * 40, 440.0, wind=wind, piece=piece)
    if emblem is not None and emblem[0] * length > planked + 200:
        t, q0, q1 = emblem
        a_, _n = H.surf(t, q0, 8.5)
        b_, _n = H.surf(t, q1, 8.5)
        painted_thistle(mb, rng, a_, -H.ey if q1 > q0 else H.ey, b_ - a_, float(np.linalg.norm(b_ - a_)), proud=0.0, piece=piece)
    return H


# --------------------------------------------------------------------------- the *Thistle*: the stern cabin
def stern_cabin(mb, rng, centre, *, yaw=-10.0, roll=12.0, width=1000.0, depth=700.0, height=700.0, tumble=70.0, lit=3,
                name="THI", door_v=40.0, door=None, rail=150.0, gallery=76.0, pipe=True, wind=WIND, piece=0):
    """The *Thistle*'s stern cabin, broken off in the crash and lying canted: the captain's quarters, seen from outside
    (STYLE.md's table of rooms that see each other: five stern windows, the second from the east lit, the door on the
    east, rolled 12 degrees west; the Captain's Quarters is its inside). The Drill Yard; the camp as the Spur Gate sees it.

    ``centre`` (x, n) its middle on the ground; ``yaw`` degrees it is turned (anticlockwise seen from above; its stern
    faces south at 0); ``roll`` degrees it is rolled over toward its west side, which is sunk in the ground; ``width``
    across its beam, ``depth`` fore and aft, ``height`` of its walls (to the poop deck); ``tumble`` how far each side
    draws in toward the deck.
    The stern (south) face: the planks in rows, pink; a stern gallery under the windows, its rail low and broken
    (``gallery`` how far it stands out, 0 = none. KEEP IT UNDER 100 WHERE FLOOR RUNS ALONG THE STERN: the Drill Yard's
    floor comes within 20 of the stern, a walker's middle within 100, and a gallery 150 deep stood in front of him
    there, in the plate: the occlusion audit's only flag in that room); FIVE WINDOWS, every pane cracked, number ``lit`` from the west (3 = the second from the east) a warmer
    pane, lit from inside (a 'pane': it glows weakly and lights nothing; no light layer); a cream moulding over them;
    and across the head the ship's painted thistle and then its name in cream block letters, broken off after ``name``
    ("THI": the planks that carried the rest went into the palisade and are bare boards here; the Spur Gate's plank has
    "STLE").
    The east side: the planks with the cream stripe, the door cut into it ``door_v`` north of its middle, a frame of
    fresh timber, the leaf swung in, a plank step with its nosing dabbed white, an iron lantern beside it.
    ``door`` (clear width, clear height) = a doorway a person of 530 goes through, its sill 20 up, shut by TWO LEAVES
    folded back against the wall either side (one leaf 300 wide would run 190 past the wall's end) and its lantern past
    the south one; None = the first one, 244 x 450 with one leaf (he was taller than his own door). The walls are 700:
    keep the height under 640. It cuts the cream stripe, as the door it is cut from would.
    On top: the poop deck's planks, broken off ragged forward, the taffrail (broken; ``rail`` its height: 330 is a
    person's, 150 the first one's, at his knee), the captain's stovepipe (``pipe``).
    Returns {'p': local (u, v, w) -> world (u across the beam east +, v fore and aft north +, w up the walls),
    'side_u': (w, sgn, off) -> the u of a side wall, 'door': the door sill's middle (world), 'door_out': the way it faces}."""
    cw, cd = width / 2, depth / 2
    rl, yw = math.radians(roll), math.radians(yaw)
    Rr = np.array([[math.cos(rl), 0, -math.sin(rl)], [0, 1.0, 0], [math.sin(rl), 0, math.cos(rl)]])
    Rm = A.rot("Z", yw) @ Rr
    org = np.array([centre[0], centre[1], -cw * math.sin(rl)])

    def p(u, v, w):
        return np.array([u, v, w], float) @ Rm.T + org

    def d(vec):
        return np.asarray(vec, float) @ Rm.T

    def side_u(w, sgn=1.0, off=0.0):
        return sgn * (cw - tumble * w / height + off)
    eu, ev, ew = d((1, 0, 0)), d((0, 1, 0)), d((0, 0, 1))
    m, wood, dark = mb("paint", piece), mb("wood", piece), mb("dark", piece)
    # a dark core, so every gap between planks is dark
    cq = [p(side_u(0, -1, -14), -cd + 14, 0), p(side_u(0, 1, -14), -cd + 14, 0), p(side_u(0, 1, -14), cd - 14, 0), p(side_u(0, -1, -14), cd - 14, 0),
          p(side_u(height, -1, -14), -cd + 14, height - 6), p(side_u(height, 1, -14), -cd + 14, height - 6), p(side_u(height, 1, -14), cd - 14, height - 6),
          p(side_u(height, -1, -14), cd - 14, height - 6)]
    dark.add(np.array(cq), B.hexc("#1a1512"), quads=_BOXQ)
    up_e = unit(p(side_u(height, 1), 0, height) - p(side_u(0, 1), 0, 0))
    up_w = unit(p(side_u(height, -1), 0, height) - p(side_u(0, -1), 0, 0))
    slant = math.hypot(height, tumble)
    # the east side: the planks with the stripe, a doorway left in them
    hull_planks(mb, rng, p(side_u(0, 1), -cd, 0), ev, up_e, depth, slant, stripe="line", stripe_at=0.78, plank=slant / 4, run=(500.0, 900.0),
                rivets=330.0, piece=piece)
    hull_planks(mb, rng, p(side_u(0, -1), cd, 0), -ev, up_w, depth, slant, stripe="line", stripe_at=0.78, plank=slant / 4, run=(500.0, 900.0),
                rivets=None, piece=piece)
    # the door: the dark of the cabin (drawn proud of the planks: no hole is cut), a frame of fresh timber, the leaf swung
    # out flat against the wall north of it (``door``: a pair, one either side), a step
    sill = p(side_u(0, 1), door_v, 0)
    door_out = unit(np.array([eu[0], eu[1], 0.0]))
    ev0 = unit(np.array([ev[0], ev[1], 0.0]))

    def doorway(mb, rng, half, dh, pair):
        m, wood, dark = mb("paint", piece), mb("wood", piece), mb("dark", piece)
        dv0, dv1 = door_v - half, door_v + half
        fresh = B.pick(rng, ["#c2ad8a", "#b8a380", "#cbb693"], 1, 0.05)[0]
        dark.add([p(side_u(20, 1, 26), dv0, 20), p(side_u(20, 1, 26), dv1, 20), p(side_u(dh, 1, 26), dv1, dh), p(side_u(dh, 1, 26), dv0, dh)], B.hexc("#120f0d"), quads=[(0, 1, 2, 3)])
        for vv in (dv0 - 18, dv1 + 18):
            timber(wood, [p(side_u(8, 1, 30), vv, 8), p(side_u(dh + 26, 1, 30), vv, dh + 26)], 36.0, 26.0, fresh, up=eu, rng=rng)
        timber(wood, [p(side_u(dh + 20, 1, 30), dv0 - 40, dh + 20), p(side_u(dh + 20, 1, 30), dv1 + 40, dh + 20)], 36.0, 28.0, fresh * 0.97, up=eu, rng=rng)
        if not pair:
            B.planks(m, np.array([p(side_u(26, 1, 22), dv1 + 46 + 37 + k_ * 76, 26) for k_ in range(3)]), up_e, ev, dh - 40, 72.0, 10.0,
                     B.pick(rng, SILVER + SHIP_TIMBER, 3, 0.06), rng=rng)
            for hh_ in (120.0, 360.0):                                                  # its two ledges
                timber(wood, [p(side_u(hh_, 1, 30), dv1 + 50, hh_), p(side_u(hh_, 1, 30), dv1 + 268, hh_)], 30.0, 8.0, B.pick(rng, RIB, 1, 0.05)[0], up=eu, rng=rng)
        else:
            lw = half - 4.0                                                             # each leaf two planks wide
            for a_, sg in ((dv1 + 42.0, 1.0), (dv0 - 42.0, -1.0)):
                B.planks(m, np.array([p(side_u(26, 1, 22), a_ + sg * (k_ + 0.5) * lw / 2, 26) for k_ in range(2)]), up_e, ev, dh - 40, lw / 2 - 4.0, 10.0,
                         B.pick(rng, SILVER + SHIP_TIMBER, 2, 0.06), rng=rng)
                for hh_ in (0.2 * dh, 0.76 * dh):
                    timber(wood, [p(side_u(hh_, 1, 32), a_ + sg * 4, hh_), p(side_u(hh_, 1, 32), a_ + sg * (lw - 4), hh_)], 34.0, 9.0, B.pick(rng, RIB, 1, 0.05)[0], up=eu, rng=rng)
        sw = half + 18.0                                                                # the step's half width
        step = np.array([sill[0], sill[1], 0.0]) + door_out * 78
        B.planks(m, [step - ev0 * sw + UP * 34 + door_out * dx for dx in (-44, 0, 44)], ev0, door_out, 2 * sw,
                 42.0, 14.0, B.pick(rng, SHIP_TIMBER, 3, 0.06), rng=rng)
        A.box(mb("stone", piece), step + UP * 14, (130, 2 * sw - 30, 28), B.hexc("#2a1f1a"), R=A.rot("Z", yw))
        for dv in np.array([-90, 0, 90]) * (1.0 if not pair else 1.3):
            whitewash_dab(mb, rng, step + ev0 * dv + door_out * 62 + UP * 40, UP, 46.0, piece=piece)
        lh, lv = (430, dv0 - 110) if not pair else (540, dv0 - 42.0 - half - 26.0)
        hook = p(side_u(lh, 1, 70), lv, lh)
        timber(mb("metal", piece), [p(side_u(lh, 1, 0), lv, lh), hook], 8.0, 8.0, B.pick(rng, IRON, 1, 0.05)[0], rng=rng)
        iron_lantern(mb, rng, hook - UP * 150, hang=hook, piece=piece)
    if door is None:
        doorway(mb, rng, 122.0, 470.0, False)
    else:
        _again(mb, rng, doorway, 122.0, 470.0, False, new=(door[0] / 2.0, door[1] + 20.0, True))
    # the stern: the planks in rows, the head row carrying the name (and bare boards where the rest of it was)
    edges = [0.0, 145.0, 290.0, 432.0, 575.0, height]
    P0, Ln, Wn, Cl = [], [], [], []
    for h0, h1 in zip(edges[:-1], edges[1:]):
        hm = 0.5 * (h0 + h1)
        ua, ub = side_u(hm, -1), side_u(hm, 1)
        cuts = [ua] + sorted(rng.uniform(ua + 150, ub - 150, 1 if h1 < height else 0)) + [ub]
        if h1 >= height:
            cuts = [ua, 12.0, ub]
        for i_, (c0_, c1_) in enumerate(zip(cuts[:-1], cuts[1:])):
            P0.append(p(c0_ + 2, -cd, hm) - ev * 7); Ln.append(c1_ - c0_ - 4); Wn.append(h1 - h0 - 5)
            newer = h1 >= height and i_ == 1
            Cl.append(B.pick(rng, SILVER if (newer or rng.uniform() < 0.1) else HULL_PINK, 1, 0.06)[0])
    B.planks(m, np.array(P0), eu, ew, np.array(Ln), np.array(Wn), 14.0, np.array(Cl), rng=rng)
    out_s = -ev
    for uu in np.arange(22.0, side_u(height, 1) - 20, 76.0):        # the bare boards' joints: they were set upright
        timber(wood, [p(uu, -cd - 15, 580), p(uu, -cd - 15, height - 4)], 5.0, 3.0, B.hexc("#4a4038"), up=out_s, rng=rng)
    if name:                                                        # the painted thistle, then the name beside it
        painted_thistle(mb, rng, p(side_u(640, -1) + 70, -cd - 14.5, 583), eu, ew, 110.0, proud=1.2, piece=piece)
        lettering(mb, rng, name, p(side_u(640, -1) + 150, -cd - 14.5, 588), eu, ew, 98.0, proud=1.2, piece=piece)
    for (w0, w1, pr) in ((268.0, 292.0, 24.0), (540.0, 566.0, 22.0)):       # the cream sill and the moulding over the windows
        timber(m, [p(side_u(w0, -1) + 20, -cd - pr / 2, (w0 + w1) / 2), p(side_u(w0, 1) - 20, -cd - pr / 2, (w0 + w1) / 2)], w1 - w0, pr,
               B.pick(rng, CREAM, 1, 0.04)[0], up=out_s, rng=rng)
    # five windows, every pane cracked; one lit from inside
    frame = B.pick(rng, RIB, 1, 0.05)[0]
    for k, uc in enumerate(np.linspace(-360.0, 360.0, 5)):
        w0, w1, hw = 300.0, 522.0, 66.0
        warm = k == lit
        pane = B.hexc("#d8ab72") * 0.42 if warm else B.pick(rng, ["#55636d", "#4d5b65", "#5e6c76"], 1, 0.05)[0]
        mb("pane" if warm else "glass", piece).add([p(uc - hw, -cd - 16, w0), p(uc + hw, -cd - 16, w0), p(uc + hw, -cd - 16, w1), p(uc - hw, -cd - 16, w1)],
                                                   pane, quads=[(0, 1, 2, 3)])
        for (a_, b_) in (((uc - hw - 8, w0 - 6), (uc - hw - 8, w1 + 6)), ((uc + hw + 8, w0 - 6), (uc + hw + 8, w1 + 6)), ((uc - hw - 14, w1 + 8), (uc + hw + 14, w1 + 8)),
                         ((uc - hw - 14, w0 - 8), (uc + hw + 14, w0 - 8))):
            timber(wood, [p(a_[0], -cd - 19, a_[1]), p(b_[0], -cd - 19, b_[1])], 18.0, 12.0, frame, up=out_s, rng=rng)
        timber(wood, [p(uc, -cd - 20, w0), p(uc, -cd - 20, w1)], 9.0, 8.0, frame * 1.1, up=out_s, rng=rng)
        timber(wood, [p(uc - hw, -cd - 20, (w0 + w1) / 2), p(uc + hw, -cd - 20, (w0 + w1) / 2)], 9.0, 8.0, frame * 1.1, up=out_s, rng=rng)
        for _c in range(2):                                           # the cracks: a star of pale lines from where it was struck
            c0_ = np.array([uc + rng.uniform(-40, 40), rng.uniform(w0 + 40, w1 - 40)])
            for _r in range(int(rng.integers(3, 6))):
                a_ = rng.uniform(0, 2 * math.pi)
                e_ = c0_ + np.array([math.cos(a_), math.sin(a_)]) * rng.uniform(40, 110)
                e_ = np.array([np.clip(e_[0], uc - hw + 3, uc + hw - 3), np.clip(e_[1], w0 + 3, w1 - 3)])
                mid = (c0_ + e_) / 2 + rng.normal(0, 7, 2)
                K_ = np.array([p(q_[0], -cd - 17.5, q_[1]) for q_ in (c0_, mid, e_)])
                ribbon(mb("cloth", piece), K_, 3.2, np.cross(unit(K_[-1] - K_[0]), out_s), B.hexc("#d9dee0") if not warm else B.hexc("#5a4630"), taper=0.4)
    # the stern gallery: a ledge on knees, a low rail of turned balusters, broken in the middle
    if gallery:
        gz, gout = 122.0, float(gallery)
        us = np.arange(side_u(gz, -1) + 30, side_u(gz, 1) - 30, 62.0)
        B.planks(m, np.array([p(u_, -cd - 4, gz) for u_ in us]), -ev, eu, gout + rng.uniform(-10, 14, len(us)), 58.0, 16.0,
                 B.pick(rng, SILVER + SHIP_TIMBER, len(us), 0.07), rng=rng)
        for u_ in (-360.0, -120.0, 120.0, 360.0):
            timber(wood, [p(u_, -cd - 6, gz - 110), p(u_, -cd - gout + 14, gz - 12)], 26.0, 30.0, frame, up=out_s, rng=rng)
        rail_u = [u_ for u_ in us if not (-70 < u_ < 190)]
        for u_ in rail_u:
            if rng.uniform() < 0.12:
                continue
            B.tube(wood, [p(u_, -cd - gout + 12, gz + 8), p(u_, -cd - gout + 12, gz + 70), p(u_, -cd - gout + 12, gz + 132)], [8, 11, 7], B.pick(rng, SHIP_TIMBER, 1, 0.07)[0],
                   sides=6, rng=rng)
        for (ua, ub) in ((us[0] - 20, -70.0), (190.0, us[-1] + 20)):
            timber(wood, [p(ua, -cd - gout + 12, gz + 140), p(ub, -cd - gout + 12, gz + 140 + (0 if ua < 0 else -6))], 26.0, 20.0, B.pick(rng, SHIP_TIMBER, 1, 0.05)[0], rng=rng)
        timber(wood, [p(-70, -cd - gout + 12, gz + 140), p(34, -cd - gout - 4, gz + 26)], 26.0, 20.0, B.pick(rng, SHIP_TIMBER, 1, 0.05)[0], rng=rng)   # the broken length, hanging
    # the poop deck: planks fore and aft, broken off ragged forward; the taffrail; the captain's stovepipe
    us = np.arange(side_u(height, -1) + 34, side_u(height, 1) - 20, 64.0)
    B.planks(m, np.array([p(u_, -cd - 22, height + 6) for u_ in us]), ev, -eu, depth + 22 + rng.uniform(0, 170, len(us)), 60.0, 20.0,
             B.pick(rng, SILVER + SILVER + SHIP_TIMBER, len(us), 0.07), rng=rng)
    for (u0, v0, u1, v1) in ((side_u(height, -1), -cd, side_u(height, 1), -cd), (side_u(height, 1), -cd, side_u(height, 1), cd * 0.6),
                             (side_u(height, -1), -cd, side_u(height, -1), cd * 0.6)):
        Lr = math.hypot(u1 - u0, v1 - v0)
        for s0 in np.arange(0.0, Lr + 1, 70.0):
            if rng.uniform() < 0.14:
                continue
            uu, vv = u0 + (u1 - u0) * s0 / Lr, v0 + (v1 - v0) * s0 / Lr
            B.tube(wood, [p(uu, vv, height + 16), p(uu, vv, height + 80 * rail / 150.0), p(uu, vv, height + rail)], [8, 11, 8], B.pick(rng, SHIP_TIMBER, 1, 0.07)[0], sides=6, rng=rng)
        for f0, f1 in ((0.0, 0.44), (0.6, 1.0)):
            timber(wood, [p(u0 + (u1 - u0) * f0, v0 + (v1 - v0) * f0, height + rail + 8), p(u0 + (u1 - u0) * f1, v0 + (v1 - v0) * f1, height + rail + 8)], 30.0, 22.0,
                   B.pick(rng, SHIP_TIMBER, 1, 0.05)[0] * 1.05, up=ew, rng=rng)
    if pipe:
        stovepipe(mb, rng, p(-180, 120, height + 10), 360.0, r=21.0, plume=420.0, wind=wind, piece=piece)
    return {"p": p, "d": d, "side_u": side_u, "door": sill, "door_out": door_out}


# --------------------------------------------------------------------------- the Signal Tower, seen from another room
def signal_tower(mb, rng, at, *, front=(-1.0, 0.0), aim=None, deck=700.0, far=0.0, mast=True, glint=True, piece=0):
    """The Signal Tower as that room was rebuilt (blockout/plans/tower.py and scenes/tower.py: the legs 380 out at the
    ground and 230 at the top, the deck 700 up, the mirror 410 across on a yoke, the ladder up its front face, a pole on
    the deck with a red pennant and a hoist, the signal mast beside it), for a room that sees it from somewhere else
    (STYLE.md's table: the Drill Yard; the Bell Loft, tiny; the Spur Gate over the palisade).

    ``at`` (x, n, up) the ground at its middle; ``front`` the plan direction its ladder face looks (in the Drill Yard's
    frame west, (-1, 0): the Tower's own room looks at that face); ``aim`` the plan direction the mirror faces (default:
    ``front`` turned a little to its left, back at the monastery); ``deck`` the deck's height; ``far`` 0..1 how far its
    colours have gone into the air (pale with distance; the Drill Yard uses about 0.3); ``mast`` the signal mast with its
    hoists, 750 to the left of the tower as its front face is looked at; ``glint`` a small bright light on the mirror.
    The pennant at the pole's head is fresh red: it is one of the Spur's signal pennants. Returns the mirror's centre."""
    at = np.asarray(at, float)
    ez = -unit(np.array([front[0], front[1], 0.0]))               # the tower plan's +z: away from its front
    ex = np.array([ez[1], -ez[0], 0.0])                           # its +x: to the right as the front is looked at
    air = B.hexc("#b9b8cc")

    def tint(c):
        return lerp(np.asarray(c, float), air, far)

    def L(x, z, h):
        return at + ex * x + ez * z + UP * h
    bhw, thw = 380.0, 230.0
    leg_top = deck - 60.0
    wood, paint = mb("wood", piece), mb("paint", piece)

    def leg(sx, sz, h):
        f = min(max(h / leg_top, 0.0), 1.0)
        hw = bhw + (thw - bhw) * f
        return L(sx * hw, sz * hw, h)
    for sx in (-1, 1):
        for sz in (-1, 1):
            hs_ = np.linspace(0, leg_top, 6)
            pts = np.array([leg(sx, sz, h) + (ex * sx + ez * sz * 0.3) * 22.0 * math.sin(math.pi * h / leg_top) for h in hs_])
            pts[0] -= UP * 30
            timber(wood, pts, 50.0, 60.0, tint(B.pick(rng, RIB, 1, 0.06)[0]), up=ex * sx, rng=rng)
    faces = (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1)))
    levels = (0.0, 230.0, 440.0, leg_top)
    for lv in levels[1:]:
        for c1, c2 in faces:
            timber(paint, [leg(*c1, lv), leg(*c2, lv)], 22.0, 70.0, tint(B.pick(rng, HULL_PINK, 1, 0.06)[0]), rng=rng)
    for h0, h1 in zip(levels[:-1], levels[1:]):
        for c1, c2 in faces:
            for pa, pb in (((c1, h0 + 35), (c2, h1 - 35)), ((c2, h0 + 35), (c1, h1 - 35))):
                timber(paint, [leg(*pa[0], pa[1]), leg(*pb[0], pb[1])], 16.0, 48.0, tint(B.pick(rng, HULL_PINK if rng.uniform() < 0.7 else SILVER, 1, 0.06)[0]), rng=rng)
    dhw = thw + 70.0
    for i in range(7):                                             # the deck, its fascia with the trim stripe
        x = -dhw + (i + 0.5) * 2 * dhw / 7
        timber(paint, [L(x, -dhw, deck - 18), L(x, dhw, deck - 18)], 2 * dhw / 7 - 6, 36.0, tint(B.pick(rng, SILVER + HULL_PINK, 1, 0.07)[0]), rng=rng)
    for c1, c2 in faces:
        pa, pb = L(c1[0] * (dhw + 12), c1[1] * (dhw + 12), deck - 80), L(c2[0] * (dhw + 12), c2[1] * (dhw + 12), deck - 80)
        timber(paint, [pa, pb], 22.0, 90.0, tint(B.pick(rng, HULL_PINK, 1, 0.05)[0]), rng=rng)
        timber(paint, [pa + UP * 14, pb + UP * 14], 27.0, 22.0, tint(B.pick(rng, CREAM, 1, 0.03)[0]), rng=rng)
    par = 230.0                                                    # the parapet: the ship's bulwark on three sides
    for c1, c2 in faces[1:]:
        pa, pb = L(c1[0] * (dhw - 14), c1[1] * (dhw - 14), deck - 10), L(c2[0] * (dhw - 14), c2[1] * (dhw - 14), deck - 10)
        al = unit(pb - pa)
        hull_planks(mb, rng, pa, al, UP, float(np.linalg.norm(pb - pa)), par, upright=True, plank=70.0, stripe="line", stripe_at=0.55, stripe_w=30.0,
                    rivets=None, thick=12.0, colours=[("#%02x%02x%02x" % tuple(int(round(255 * v ** (1 / 2.2))) for v in tint(B.hexc(c_)))) for c_ in HULL_PINK],
                    piece=piece)
        timber(wood, [pa + UP * (par + 8), pb + UP * (par + 8)], 44.0, 30.0, tint(B.pick(rng, SHIP_TIMBER, 1, 0.05)[0]), rng=rng)
    for sx in (-1, 1):                                             # the open rail at the front, where the ladder comes up
        for x in (sx * (dhw - 14), sx * 170.0):
            timber(wood, [L(x, -dhw + 14, deck - 10), L(x, -dhw + 14, deck + 180)], 30.0, 30.0, tint(B.pick(rng, RIB, 1, 0.05)[0]), up=ex, rng=rng)
        for hh in (90.0, 170.0):
            timber(wood, [L(sx * (dhw - 14), -dhw + 14, deck + hh), L(sx * 170.0, -dhw + 14, deck + hh)], 26.0, 26.0, tint(B.pick(rng, SHIP_TIMBER, 1, 0.05)[0]), rng=rng)
    lz1, ltop = -dhw - 10.0, deck + 160.0                          # the ladder up the front face
    lz0 = -bhw - 110.0
    for s in (-1, 1):
        timber(wood, [L(s * 130, lz0, -20), L(s * 130, lz0 + (lz1 - lz0) * ltop / deck, ltop)], 30.0, 30.0, tint(B.pick(rng, SPAR, 1, 0.05)[0]), up=ex, rng=rng)
    for hh in np.arange(90.0, deck + 15, 90.0):
        zz = lz0 + (lz1 - lz0) * hh / deck
        timber(wood, [L(-130, zz, hh), L(130, zz, hh)], 20.0, 20.0, tint(B.pick(rng, SPAR, 1, 0.05)[0]), rng=rng)
    # the mirror on its yoke
    a_ = unit(np.array([aim[0], aim[1], 0.0])) if aim is not None else unit(-ez * 0.94 + ex * 0.35)
    mu = np.cross(UP, a_)
    tilt = math.radians(8.0)
    mn = a_ * math.cos(tilt) + UP * math.sin(tilt)
    mv = np.cross(mn, mu)
    mc = L(0, 30, deck + 370)
    r_out, r_gl = 205.0, 175.0
    B.lathe(mb("wood", piece), [(110, 0), (110, 40)], tuple(L(0, 30, deck)), tint(B.pick(rng, RIB, 1, 0.05)[0]), segs=16, close_top=True)
    yk = r_out + 40.0
    timber(wood, [mc - mu * (yk + 18) - UP * 304, mc + mu * (yk + 18) - UP * 304], 50.0, 56.0, tint(B.pick(rng, RIB, 1, 0.05)[0]), rng=rng)
    for s in (-1, 1):
        b_ = mc + mu * s * yk
        timber(wood, [b_ - UP * 320, b_ + UP * 50], 46.0, 46.0, tint(B.pick(rng, RIB, 1, 0.05)[0]), up=a_, rng=rng)
        B.tube(mb("metal", piece), [mc + mu * s * (r_out - 8), mc + mu * s * (yk + 50)], 18.0, tint(B.pick(rng, IRON, 1, 0.05)[0]), sides=8)
    th = np.linspace(0, 2 * math.pi, 29)[:-1]
    rim = mc + (np.cos(th)[:, None] * mu + np.sin(th)[:, None] * mv) * r_out
    mb("wood", piece).add(np.vstack([rim - mn * 38, rim, [mc - mn * 38]]), tint(B.pick(rng, RIB, 1, 0.05)[0]),
                          quads=[(k, (k + 1) % 28, 28 + (k + 1) % 28, 28 + k) for k in range(28)], tris=[((k + 1) % 28, k, 56) for k in range(28)])
    gl = mc + mn * 3 + (np.cos(th)[:, None] * mu + np.sin(th)[:, None] * mv) * r_gl
    mb("glass", piece).add(np.vstack([gl, [mc + mn * 3]]), tint(B.hexc("#dfe5ea")), tris=[(k, (k + 1) % 28, 28) for k in range(28)])
    B.tube(mb("metal", piece), np.vstack([rim + mn * 3, rim[:1] + mn * 3]), 13.0, tint(B.pick(rng, IRON, 1, 0.05)[0]), sides=6, cap=False)
    if glint:
        B.blobs(mb("flame", piece), [mc + mn * 8 + mv * r_gl * 0.45 - mu * r_gl * 0.3], (26, 26, 26), B.hexc("#fff6e0") * 0.6, rng, lump=0.05, rings=5, segs=8)
    # the pole on the deck's back-left corner: a red pennant at its head, a hoist of signal flags under it
    fp = L(-dhw + 26, dhw - 26, deck - 20)
    B.tube(wood, [fp, fp + UP * 580], [15, 10], tint(B.pick(rng, SPAR, 1, 0.05)[0]), sides=6, rng=rng)
    w = WIND
    red = tint(B.hexc(ALX_RED))
    tp = fp + UP * 560
    s = np.linspace(0, 1, 9)
    ctr = tp + w * (330 * s)[:, None] - UP * (50 * s ** 1.6)[:, None] + np.cross(UP, w) * (14 * np.sin(s * 8) * s)[:, None]
    hh = 34 * (1 - 0.6 * s)
    quad_grid(mb("cloth", piece), np.stack([ctr - UP * hh[:, None], ctr + UP * hh[:, None]], 1), red)
    sig = [tint(B.hexc(c_)) for c_ in ("#3f6a8a", "#e4e0d6", "#c9b072", ALX_RED)]
    for j in range(3):
        c0_ = tp - UP * (120 + j * 95)
        quad_grid(mb("cloth", piece), np.array([[c0_ + UP * 40, c0_ - UP * 40], [c0_ + w * 96 + UP * 36, c0_ + w * 96 - UP * 44]]), sig[j])
    if mast:
        mp = L(-750, -180, 0)
        B.tube(wood, [mp - UP * 40, mp + UP * 1250], [30, 19], tint(B.pick(rng, SPAR, 1, 0.05)[0]), sides=8, rng=rng)
        ya, yb = mp + UP * 950 - ex * 380, mp + UP * 950 + ex * 110
        timber(wood, [ya, yb], 22.0, 26.0, tint(B.pick(rng, SPAR, 1, 0.05)[0]), rng=rng)
        for xe in (ya, yb):
            B.tube(mb("rope", piece), [mp + UP * 1200, xe + UP * 10], 3.0, tint(B.pick(rng, TAR, 1, 0.05)[0]), sides=3, cap=False)
        for dx, flags in ((20.0, (3, 1, 0, 2)), (210.0, (0, 3, 1))):
            hp = ya + ex * dx
            B.tube(mb("rope", piece), [hp, hp - UP * (110 + len(flags) * 105)], 3.0, tint(B.pick(rng, TAR, 1, 0.05)[0]), sides=3, cap=False)
            for j, ci in enumerate(flags):
                c0_ = hp - UP * (120 + j * 105)
                quad_grid(mb("cloth", piece), np.array([[c0_ + UP * 46, c0_ - UP * 46], [c0_ + w * 106 + UP * 40, c0_ + w * 106 - UP * 52]]), sig[ci])
    return mc


# =========================================================================== THE GALE WALK'S KIT (the path)
# Made by the Flag Stair (P1), the first room of the path. STYLE.md, *The Gale Walk's kit*: a bare cliff path where both
# towns have left things. Used by the Flag Stair, the Long Ledge, the Offering Shrine, the Watch Steps (steps cut in
# the living rock, bare limestone underfoot, cairns, posts, a parted flag line) and any Bells' room with a gutter.
def _poly_sd(X, N, poly):
    """For plan points (X, N): the signed distance to a closed plan polygon ``poly`` (M, 2) (inside > 0) and the nearest
    point on its edge. Returns (sd, PX, PN), each shaped like X."""
    X, N = np.asarray(X, float), np.asarray(N, float)
    p = np.asarray(poly, float)[:, :2]
    q = np.roll(p, -1, axis=0)
    best = np.full(X.shape, 1e18)
    PX, PN = np.zeros(X.shape), np.zeros(X.shape)
    inside = np.zeros(X.shape, bool)
    for a, b in zip(p, q):
        ab = b - a
        t = np.clip(((X - a[0]) * ab[0] + (N - a[1]) * ab[1]) / max(float(ab @ ab), 1e-9), 0, 1)
        cx, cn = a[0] + ab[0] * t, a[1] + ab[1] * t
        d2 = (X - cx) ** 2 + (N - cn) ** 2
        m = d2 < best
        best = np.where(m, d2, best)
        PX, PN = np.where(m, cx, PX), np.where(m, cn, PN)
        cross = ((a[1] > N) != (b[1] > N)) & (X < a[0] + (N - a[1]) * ab[0] / (ab[1] if abs(ab[1]) > 1e-12 else 1e-12))
        inside ^= cross
    d = np.sqrt(best)
    return np.where(inside, d, -d), PX, PN


def _poly_sd_near(X, N, poly, step):
    """``_poly_sd`` for a fine grid (``X``, ``N`` as np.meshgrid gives them, ``step`` apart): exact within a few steps of the
    polygon's edge, and far from it only the side (a large number, inside +). A lip has hundreds of corners, and a grid three
    times finer worked out whole took the Offering Shrine's floors three minutes."""
    k = 8
    ys, xs = np.unique(np.append(np.arange(0, X.shape[0], k), X.shape[0] - 1)), np.unique(np.append(np.arange(0, X.shape[1], k), X.shape[1] - 1))
    far, _x, _n = _poly_sd(X[np.ix_(ys, xs)], N[np.ix_(ys, xs)], poly)          # a coarse grid first
    iy, ix = np.clip(np.searchsorted(ys, np.arange(X.shape[0]), "right") - 1, 0, len(ys) - 1), np.clip(np.searchsorted(xs, np.arange(X.shape[1]), "right") - 1, 0, len(xs) - 1)
    rough = far[np.ix_(iy, ix)]                                                  # ... each fine point's coarse neighbour's
    near = np.abs(rough) < (k * 1.5 + 4.0) * step
    sd, PX, PN = np.where(rough > 0, 1e6, -1e6), X.copy(), N.copy()
    sd[near], PX[near], PN[near] = _poly_sd(X[near], N[near], poly)
    return sd, PX, PN


FINER = 1.0                      # how many times finer ``plan_floor`` lays its grid than it is asked to (weather.py sets 3: at the steps the
                                 # rooms ask for, 12 to 25, a joint 8 wide came out as a row of dashes wherever it ran a little aslant)


def plan_floor(mb, poly, z, colour, *, holes=(), step=25.0, uv=None, mat="rock", piece=0):
    """A floor, a shelf or a ledge's top inside a plan polygon, WITH ITS EDGE EXACTLY THE POLYGON'S: a square grid
    ``step`` apart whose outermost nodes are moved onto the polygon's edge. (A grid cut where its cells fall outside
    leaves a sawtooth along every lip that does not run east or north; here a lip is the line the cliff below it was
    given, so the two meet.) Every room whose floors are not rectangles.

    ``poly`` [(east, north), ...] closed by itself; ``holes`` polygons left out (a flight's footprint, built as steps);
    ``z`` a height or a function (X, N) -> heights; ``colour`` (3,) or a function (X, N) -> (..., 3); ``uv`` None or a
    function (X, N) -> (..., 2) (what the material reads: 'paving' takes (paved, worn), 'rock' (which air, how far gone)).
    For a lip over a cliff give the cliff's own line: ``Face.line`` for a hanging cliff (its top edge is its line), and
    for a standing one the line moved back by batter times its height (what ``cliff(pin_top=)`` makes its top edge).
    Move it 5 OUT past the face (``line + 5 * Face.nrm``), so the floor laps the lip: two sheets that only touch let
    a sight line through, and the picture has a sliver of sky there (``art.py seams`` finds them; ARTPASS.md). And run
    the polygon 100 and more under the foot of any face that stands on the floor: a face's foot moves with its relief."""
    step = step / FINER
    p = np.asarray(poly, float)[:, :2]
    xs = np.arange(math.floor(p[:, 0].min() / step) * step - step, p[:, 0].max() + 2 * step, step)
    ns = np.arange(math.floor(p[:, 1].min() / step) * step - step, p[:, 1].max() + 2 * step, step)
    X, N = np.meshgrid(xs, ns)
    dist = _poly_sd if FINER == 1.0 else (lambda x_, n_, q_: _poly_sd_near(x_, n_, q_, step))
    sd, PX, PN = dist(X, N, p)
    for h in holes:
        hd, hx, hn = dist(X, N, h)
        m = -hd < sd
        sd, PX, PN = np.where(m, -hd, sd), np.where(m, hx, PX), np.where(m, hn, PN)
    out = sd < 0
    X, N = np.where(out, PX, X), np.where(out, PN, N)
    ok = sd > -1.5 * step
    W, Hn = len(xs), len(ns)
    idx = np.arange(W * Hn).reshape(Hn, W)
    q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1)
    kq = (ok[:-1, :-1] & ok[:-1, 1:] & ok[1:, 1:] & ok[1:, :-1]) & ((sd[:-1, :-1] > 0) | (sd[:-1, 1:] > 0) | (sd[1:, 1:] > 0) | (sd[1:, :-1] > 0))
    q = q[kq]
    if FINER != 1.0:                                           # a fine grid is worked out where there is floor, and nowhere else
        use, q = np.unique(q, return_inverse=True)
        q = q.reshape(-1, 4)
        X, N = X.ravel()[use], N.ravel()[use]

        def four(f):                                           # the mean of four places in the cell: a joint thinner than the grid was a row of dashes
            d = 0.27 * step
            return lambda x, n: sum(np.asarray(f(x + i * d, n + j * d), float) for i, j in ((-1, -0.4), (0.4, -1), (1, 0.4), (-0.4, 1))) / 4.0
        z, colour = four(z) if callable(z) else z, four(colour) if callable(colour) else colour
    Z = np.broadcast_to(np.asarray(z(X, N) if callable(z) else z, float), X.shape)
    C = np.asarray(colour(X, N) if callable(colour) else colour, float)
    C = np.broadcast_to(C, X.shape + (3,))
    U = None if uv is None else np.broadcast_to(np.asarray(uv(X, N), float), X.shape + (2,)).reshape(-1, 2)
    A.add_quads(mb(mat, piece), np.stack([X, N, Z], -1).reshape(-1, 3), C.reshape(-1, 3), q, uv=U, smooth=True)


def limestone_floor(X, N, *, worn=None, damp=None, pale=0.0, joints=1.0, rows=(230.0, 0.34), cross=(330.0, 0.45), turn=18.0, seed=7):
    """Bare limestone underfoot (the path, a ledge, a shelf: STYLE.md, *The rock*: the grey of old teeth): the bed's own
    surface, opened along its joints. One family of joints runs right across (every ``rows[0]`` or so, ``turn`` degrees
    off east-west), none of them straight and each coming and going along its length; between two of them a cross
    joint here and there (``cross`` = (their spacing, the share of them that is there)), slanted, never lined up with
    the next strip's. A limestone pavement, NOT a paved floor: its first build, with every joint present and each block
    a tone of its own, read as a plaza of slabs.
    Returns ``(colour (..., 3), groove (...))``: the vertex colour, for the 'rock' material, and 0..1 how deep in a joint
    a point is (lower the ground by about 10 times it: the sun then draws the joints). ('paving' warms what it is
    given: this colour through it came out of the Bells' grade ochre. A level that should be clean and pale takes
    ``floor_colour`` in 'paving' with uv.x 0, and only the grooves from here, darkened into it.)

    ``worn`` (0..1) where feet go: paler, and the joints fade; ``damp`` (0..1) darkens and cools; ``pale`` (0..1, a number
    or an array) bleaches it (STYLE.md: paler and drier toward the east); ``joints`` scales how plainly they show (0 =
    none); ``rows`` = (spacing, how unevenly spaced 0..0.45). The Flag Stair's path and shelves (its middle level takes
    the grooves only)."""
    X, N = np.asarray(X, float), np.asarray(N, float)
    th = math.radians(turn)

    def hsh(a):
        return np.modf(np.abs(np.sin(a) * 43758.5453))[0]
    wx = 170.0 * (B.fbm(X / 1100.0 + seed, N / 1100.0, 2, seed + 3) - 0.5) + 44.0 * (B.fbm(X / 250.0, N / 250.0 + seed, 2, seed + 5) - 0.5)
    wn = 170.0 * (B.fbm(X / 1100.0, N / 1100.0 + seed, 2, seed + 4) - 0.5) + 44.0 * (B.fbm(X / 250.0 + seed, N / 250.0, 2, seed + 6) - 0.5)
    u = (X + wx) * math.cos(th) + (N + wn) * math.sin(th)
    v = -(X + wx) * math.sin(th) + (N + wn) * math.cos(th)
    fv = v / rows[0] + rows[1] * 0.5 * np.sin(v / rows[0] * 2.3 + seed)
    row, jr = np.floor(fv), np.round(fv)
    dv = np.abs(fv - jr) * rows[0]
    # a long joint comes and goes along its length, and is wider here and narrower there
    live = np.clip(2.6 * B.fbm(u / 560.0 + jr * 7.3, jr * 3.1 + seed, 2, seed + 9) - 0.75, 0, 1)
    wide = 7.0 + 13.0 * B.fbm(u / 300.0 + jr * 2.9, jr * 5.7 + seed, 2, seed + 11)
    g = np.clip(1 - dv / wide, 0, 1) * live
    # cross joints: a few to a strip, slanted, each there or not
    wd = cross[0] * (0.7 + 0.9 * hsh(row * 311.7 + seed))
    slant = (hsh(row * 91.3 + seed) - 0.5) * 1.1
    fu = (u + slant * (fv - row - 0.5) * rows[0]) / wd + hsh(row * 127.1 + seed)
    jc = np.round(fu)
    du = np.abs(fu - jc) * wd
    there = (hsh(jc * 12.9898 + row * 78.233 + seed) < cross[1]).astype(float)
    g = np.maximum(g, 0.75 * np.clip(1 - du / 9.0, 0, 1) * there)
    g = g * joints
    if worn is not None:
        g = g * (1 - 0.7 * np.clip(worn, 0, 1))
    m = B.fbm(X / 520.0 + seed, N / 520.0 + 2, 3, seed)[..., None]
    c = lerp(B.hexc("#cac0ad"), B.hexc("#b5aa99"), m)
    c = c * (0.94 + 0.12 * B.fbm(X / 110.0, N / 110.0 + seed, 2, seed + 4))[..., None]
    pit = np.clip((B.fbm(X / 34.0 + seed, N / 34.0, 2, seed + 13) - 0.6) * 5.0, 0, 1)          # rain pits, a speckle
    c = c * (1 - 0.09 * pit)[..., None]
    pl = np.clip(np.broadcast_to(np.asarray(pale, float), X.shape), 0, 1)
    c = lerp(c, B.hexc("#d6cdbc"), (0.7 * pl)[..., None])
    if worn is not None:
        c = c * (1 + 0.07 * np.clip(worn, 0, 1))[..., None]
    if damp is not None:
        c = lerp(c, B.hexc("#4a524f"), (0.7 * np.clip(damp, 0, 1))[..., None])
    c = lerp(c, col("rock_crack") * 1.3, (0.6 * g)[..., None])
    return c, g


def _bed_tone(z, seed=0.0):
    """A rock face's tone by height: level beds of uneven thickness, each its own grey, a dark parting at each bed's foot."""
    z = np.asarray(z, float)
    f = z / 88.0 + 0.4 * np.sin(z / 61.0 + seed)
    k = np.floor(f)
    tone = 0.88 + 0.2 * (np.modf(np.sin(k * 91.7 + seed) * 43758.5453)[0] % 1.0)
    return tone * (1 - 0.3 * np.clip(1 - (f - k) / 0.14, 0, 1))


def rock_steps(mb, rng, a, b, h0, h1, half_width, *, steps=None, base=None, dress=0.0, wear=0.7, stripe=0.4, kerb="blocks",
               kerb_size=(52.0, 30.0), cut_to=None, cut_from=0.0, colours=None, kerb_colours=None, mat="rock", kerb_mat="dressed",
               piece=0):
    """Steps cut into the living rock, with a worn stripe up the middle (STYLE.md, *The rock*: a stair must read as a
    stair: a lit tread, a shaded riser, a worn pale stripe up the middle; the path's flights are the monks' work, cut
    where the rock stood). The Flag Stair's two flights; the Long Ledge, the Watch Steps, the Shrine.

    From plan point ``a`` (the LOWER end) at height ``h0`` to ``b`` at ``h1``, ``half_width`` either side: the plan's
    ``P.stair`` arguments, as ``stair`` takes them, so each tread's top is the walkmesh ramp's height at its middle.
    ``steps``   how many treads (default: a rise of about 62)
    ``base``    how far down the block's flanks run (default 40 below the lower end): where the flight stands out of
                a face, its sides are the same rock, drawn in level beds
    ``dress``   0 = rough and old (nosings that waver and are chipped, treads of uneven going, nothing square);
                1 = dressed (straight nosings with an overhang, even treads). The Flag Stair's lower flight is 0.15,
                its upper one 0.9
    ``wear``    0..1 how plainly feet have worn the middle: paler, and hollowed a little at each nosing
    ``stripe``  the worn stripe's half-width as a share of ``half_width``
    ``kerb``    'blocks' = low rough kerb blocks each side, one or two a step, none alike; 'scallop' = the Burmecians'
                kerb: a squared block a step in their bluer stone, a half-round lobe on each (their scalloped coping, laid
                up a rake); None = none. ``kerb_size`` = (width, height above the tread)
    ``cut_to``  the height of the ground the flight is cut down through (a terrace's floor): the cutting's two side
                walls are built up to it, in the rock's beds. Leave None where the walls are masonry (build those)
    ``cut_from`` how far along the run from ``a`` the cutting begins (a flight whose lower half stands out in front of
                a face and whose upper half is cut into the level above: give the face's distance, less 20 or so, so
                the walls' ends stand just proud of the face and close the corner)
    ``colours`` the treads' (default LIME_BEDS; give MONK_STONE and mat='dressed' for a dressed flight)
    Returns the number of treads."""
    a, b = np.asarray(a, float)[:2], np.asarray(b, float)[:2]
    run = b - a
    L = float(np.linalg.norm(run))
    d = np.array([run[0] / L, run[1] / L, 0.0])
    sd = np.cross(UP, d)                                        # to the climber's left
    k = steps or max(2, int(round(abs(h1 - h0) / 62.0)))
    lo = min(h0, h1) - 40.0 if base is None else base
    pal = list(colours or LIME_BEDS)
    o = np.array([a[0], a[1], 0.0])
    m = mb(mat, piece)
    rough = 1.0 - float(np.clip(dress, 0, 1))
    kw, kh = kerb_size
    full = half_width + (kw if kerb else 0.0)                    # the block is cut wider than the treads: its kerbs stand on it
    us = np.linspace(-1.0, 1.0, 13) * full
    nu = len(us)
    going = L / k
    wst = np.exp(-(us / (stripe * half_width)) ** 2) * wear       # where feet go
    seed = float(rng.uniform(0, 50))
    # the riser lines: where each riser stands along the run, across the flight (straight when dressed)
    S = np.array([[i * going + rough * going * 0.2 * (B.fbm(u / 140.0 + seed, i * 3.7, 2, 31) - 0.5) * 2 for u in us] for i in range(k + 1)])
    S[0], S[k] = 0.0, L
    tops = h0 + (h1 - h0) * (np.arange(k) + 0.5) / k
    Ht = tops[:, None] + rough * 5.0 * (np.array([[B.fbm(u / 90.0 + seed, i * 2.3 + 9, 2, 17) for u in us] for i in range(k)]) - 0.5) * 2
    cs = B.pick(rng, pal, k, 0.05)
    edge = 0.93 + 0.07 * np.clip(1 - (np.abs(us) / half_width - 0.78) / 0.22, 0, 1)        # dust against the kerbs
    P0 = o[None, :] + sd[None, :] * us[:, None]                  # the flight's foot line, across

    def row(si, zi):
        return P0 + d[None, :] * np.asarray(si, float)[:, None] + UP[None, :] * np.asarray(zi, float)[:, None]
    for i in range(k):
        c = cs[i]
        tone = (edge * (0.94 + 0.2 * wst))[:, None] * c * 1.05
        quad_grid(m, np.stack([row(S[i] - 6.0 * (1 - rough), Ht[i] - 5.0 * wst), row(S[i + 1], Ht[i])], 0),
                  np.stack([tone * 1.03, tone * 0.97], 0), smooth_=False)
        prev = np.full(nu, float(h0)) if i == 0 else Ht[i - 1]
        rc = np.stack([np.broadcast_to(c * f, (nu, 3)) for f in (0.74, 0.6, 0.5)], 0)
        quad_grid(m, np.stack([row(S[i], np.minimum(prev, Ht[i]) - 2.0), row(S[i] - 2.0 * rough, Ht[i] - 5.0 * wst - 9.0),
                               row(S[i], Ht[i] - 5.0 * wst)], 0), rc, smooth_=False, flip=h1 > h0)
        for sgn, j in ((-1, 0), (1, nu - 1)):                    # the block's flanks, in the rock's beds, down to its base
            zz = np.linspace(lo, float(Ht[i][j]), max(2, int((Ht[i][j] - lo) / 22.0) + 1))
            V = np.array([[P0[j] + d * S[i][j] + UP * z_, P0[j] + d * S[i + 1][j] + UP * z_] for z_ in zz])
            fc = (c * 0.9)[None, None, :] * _bed_tone(zz, seed)[:, None, None]
            quad_grid(m, V, np.broadcast_to(fc, V.shape), smooth_=False, flip=sgn > 0)
    c = B.pick(rng, pal, 1, 0.05)[0]                             # the last riser, up to the floor the flight reaches
    quad_grid(m, np.stack([row(np.full(nu, L), Ht[k - 1] - 2.0), row(np.full(nu, L), np.full(nu, h1 - 9.0)), row(np.full(nu, L), np.full(nu, float(h1)))], 0),
              np.stack([np.broadcast_to(c * f, (nu, 3)) for f in (0.74, 0.6, 0.5)], 0), smooth_=False, flip=h1 > h0)
    Rm = np.stack([d, sd, UP], -1)
    yaw = math.atan2(d[1], d[0])
    if kerb == "blocks":
        kp = list(kerb_colours or LIME_BEDS)
        C_, S_, Y_, K_ = [], [], [], []
        for sgn in (-1, 1):
            for i in range(k):
                n_ = int(rng.integers(1, 3))
                for part in range(n_):
                    ln = going / n_ * rng.uniform(0.7, 0.98)
                    hh = kh * rng.uniform(0.55, 1.45)
                    ww = kw * rng.uniform(0.8, 1.15)
                    q = o + d * (i * going + going * (part + 0.5) / n_) + sd * sgn * (half_width + ww / 2 + rng.uniform(-3, 5))
                    C_.append((q[0], q[1], tops[i] - 34.0 + (hh + 34.0) / 2)); S_.append((ln, ww, hh + 34.0)); Y_.append(yaw + rng.normal(0, 0.06))
                    K_.append(B.pick(rng, kp, 1, 0.07)[0] * 0.97)
        stones(mb(mat, piece), C_, S_, Y_, np.array(K_), rng, chip=0.16, top=1.08)
    elif kerb == "scallop":
        kp = list(kerb_colours or BUR_STONE)
        th = np.linspace(0, math.pi, 9)
        mk = mb(kerb_mat, piece)
        for sgn in (-1, 1):
            for i in range(k):
                c = B.pick(rng, kp, 1, 0.05)[0]
                mid_ = o + d * ((i + 0.5) * going) + sd * sgn * (half_width + kw / 2)
                A.box(mk, mid_ + UP * (tops[i] - 40.0 + (kh + 40.0) / 2), (going + 1.0, kw, kh + 40.0), c, R=Rm)
                r = going * 0.46
                ctr = mid_ + UP * (tops[i] + kh)
                arc = ctr[None, :] + d[None, :] * (np.cos(th) * r)[:, None] + UP[None, :] * (np.sin(th) * r * 0.62)[:, None]
                V = np.stack([arc - sd * (kw / 2), arc + sd * (kw / 2)], 0)
                quad_grid(mk, V, np.broadcast_to(c * 1.05, V.shape), smooth_=True)
                for s2 in (-1, 1):                               # the lobe's two faces, each with a raindrop cut in it
                    ring = arc + sd * (s2 * kw / 2)
                    mk.add(np.vstack([ring, [ctr + sd * (s2 * kw / 2)]]), c * (0.86 if s2 * sgn < 0 else 0.98),
                           tris=[(j + 1, j, 9) if s2 < 0 else (j, j + 1, 9) for j in range(8)], smooth=False)
                    d0 = ctr + sd * (s2 * (kw / 2 + 1.2)) + UP * (r * 0.26)
                    mk.add([d0 + UP * r * 0.2, d0 - d * r * 0.1 - UP * r * 0.02, d0 - UP * r * 0.14, d0 + d * r * 0.1 - UP * r * 0.02], c * 0.55,
                           quads=[(0, 1, 2, 3)] if s2 > 0 else [(3, 2, 1, 0)])
    if cut_to is not None:
        off_ = full
        for sgn in (-1, 1):
            for i in range(k):
                r0 = max(i * going, cut_from)
                if tops[i] >= cut_to - 4 or r0 >= (i + 1) * going - 1.0:
                    continue
                zz = np.linspace(tops[i] - 12.0, cut_to, max(2, int((cut_to - tops[i]) / 22.0) + 2))
                jit = rng.uniform(-5, 5, len(zz)) * np.clip((cut_to - zz) / 60.0, 0, 1) * np.clip((zz - tops[i]) / 30.0, 0, 1)
                V = np.array([[o + d * r0 + sd * sgn * (off_ + jit[r_]) + UP * zz[r_],
                               o + d * ((i + 1) * going) + sd * sgn * (off_ + jit[r_]) + UP * zz[r_]] for r_ in range(len(zz))])
                fc = B.pick(rng, pal, 1, 0.04)[0] * 0.92
                quad_grid(m, V, np.broadcast_to(fc[None, None, :] * _bed_tone(zz, seed + 3)[:, None, None], V.shape), smooth_=False, flip=sgn < 0)
    return k


def cairn(mb, rng, at, *, height=230.0, r=92.0, rag=True, wind=WIND, colours=None, mat="rock", piece=0):
    """A cairn of flat stones, a blue rag on top (STYLE.md, *The Gale Walk's kit*: the path's way-mark; the first is at
    the Flag Stair, then the Long Ledge and on). ``at`` (x, n, up) the ground under its middle, ``height`` to its top
    stone, ``r`` its radius at the foot; ``rag`` ties the monks' blue rag under the top stone (``blue_rag``: the same
    cloth and knot as on a post or a peg; none on the Spur's side past the Roost). Flat slabs laid dry in courses that
    draw in, no two alike, the top one a small upright. It stands up: beside a floor, never on one, or give it a
    ``piece``. Returns its top."""
    at = np.asarray(at, float)
    pal = list(colours or LIME_BEDS)
    z = at[2] - 8.0
    C_, S_, Y_ = [], [], []
    while z < at[2] + height - 26:
        f = (z - at[2]) / height
        rr = r * (1.0 - 0.66 * max(f, 0.0) ** 1.2)
        th = rng.uniform(15, 27)
        n_ = 3 if rr > 62 else (2 if rr > 40 else 1)
        a0 = rng.uniform(0, 2 * math.pi)
        for j in range(n_):
            ang = a0 + j * 2 * math.pi / n_ + rng.normal(0, 0.25)
            off = rr * (0.42 if n_ > 1 else 0.0) * rng.uniform(0.8, 1.1)
            C_.append((at[0] + math.cos(ang) * off, at[1] + math.sin(ang) * off, z + th / 2 + rng.uniform(-3, 3)))
            S_.append((rr * rng.uniform(1.05, 1.45) * (1.5 if n_ == 1 else 1.15), rr * rng.uniform(0.8, 1.1) * (1.45 if n_ == 1 else 1.0), th))
            Y_.append(ang + math.pi / 2 + rng.normal(0, 0.3))
        z += th * rng.uniform(0.82, 0.98)
    stones(mb(mat, piece), C_, S_, Y_, B.pick(rng, pal, len(C_), 0.08), rng, chip=0.17, top=1.1)
    top = np.array([at[0] + rng.uniform(-6, 6), at[1] + rng.uniform(-6, 6), z])
    stones(mb(mat, piece), [(top[0], top[1], z + 24)], [(30.0, 22.0, 50.0)], [rng.uniform(0, 3)], B.pick(rng, pal, 1, 0.06) * 1.05, rng, chip=0.18)
    if rag:
        blue_rag(mb, rng, top + UP * 12.0, length=150.0, width=30.0, wind=wind, piece=piece)
    return top + UP * 50.0


def post(mb, rng, foot, height, *, r=(21.0, 12.0), arm=None, arm_len=230.0, arm_at=0.9, brace=True, lash=True, wedge=True,
         lean=(0.0, 0.0), colour=None, piece=0):
    """A pole standing in the rock: pegged pine, bleached, lashed at the foot to a short stake and wedged with stones
    (STYLE.md: Burmecian carpentry is light and lashed). The Flag Stair's flag post; way posts along the path.

    ``foot`` (x, n, up); ``height`` to its top; ``r`` its radius at the foot and the top; ``lean`` (east, north) how
    far its top stands off its foot. ``arm`` a plan direction (east, north): a lighter pole lashed across it at
    ``arm_at`` of its height, reaching ``arm_len`` that way (and a fifth of that the other), with a ``brace`` under it:
    what a bell or a lantern hangs from. Returns {'top', 'arm' (the arm's tip, or None), 'at': height above the foot
    -> the point on the pole}. A post stands in front of floor almost anywhere: give it a ``piece``."""
    foot = np.asarray(foot, float)
    ln = np.array([lean[0], lean[1], 0.0])
    pc = B.pick(rng, POLE, 1, 0.05)[0] if colour is None else np.asarray(colour, float)
    t = np.linspace(0, 1, 7)
    bow = unit(rng.normal(0, 1, 3) * np.array([1, 1, 0])) * height * 0.012
    P = foot + UP * (height * t)[:, None] + ln * (t ** 1.5)[:, None] + bow * np.sin(math.pi * t)[:, None]
    w, rope_ = mb("wood", piece), mb("rope", piece)
    B.tube(w, np.vstack([foot - UP * 30, P[1:]]), np.linspace(r[0], r[1], 7), np.linspace(0.78, 1.04, 7)[:, None] * pc, sides=8, rng=rng)

    def at(h):
        return np.array([np.interp(h / height, t, P[:, i]) for i in range(3)])
    if lash:                                                    # a short stake beside it, the two bound together
        sdir = unit(rng.normal(0, 1, 3) * np.array([1, 1, 0]))
        sp = foot + sdir * (r[0] + 13.0)
        B.tube(w, [sp - UP * 30, sp + UP * height * 0.17, sp + UP * height * 0.2 + sdir * 3], [15.0, 13.0, 11.0], pc * 0.72, sides=7, rng=rng)
        for hh in (height * 0.05, height * 0.14):
            mid = foot + sdir * (r[0] + 13.0) * 0.5 + UP * hh
            B.tube(rope_, [mid - UP * 10, mid + UP * 10], r[0] + 16.0, col("rope_pale") * 0.82, sides=9, cap=False, squash=0.72)
    if wedge:
        k = int(rng.integers(4, 7))
        ang = rng.uniform(0, 6) + np.arange(k) * 2 * math.pi / k
        cc = np.stack([foot[0] + np.cos(ang) * (r[0] + 30), foot[1] + np.sin(ang) * (r[0] + 30), np.full(k, foot[2] + 12.0)], -1)
        stones(mb("rock", piece), cc, np.stack([rng.uniform(36, 62, k), rng.uniform(26, 40, k), rng.uniform(22, 38, k)], -1), ang + math.pi / 2,
               B.pick(rng, LIME_BEDS, k, 0.07), rng, chip=0.2)
    out = {"top": P[-1], "arm": None, "at": at}
    if arm is not None:
        ad = unit(np.array([arm[0], arm[1], 0.0]))
        c0 = at(height * arm_at)
        tip = c0 + ad * arm_len + UP * arm_len * 0.05
        B.tube(w, [c0 - ad * arm_len * 0.2 - UP * 3, c0, tip], [9.5, 9.0, 7.0], pc * 0.95, sides=6, rng=rng)
        B.tube(rope_, [c0 - UP * 12, c0 + UP * 12], r[1] + 8.0, col("rope_pale") * 0.82, sides=8, cap=False)
        if brace:
            B.tube(w, [at(height * arm_at - arm_len * 0.55), c0 + ad * arm_len * 0.6 + UP * arm_len * 0.02], 6.0, pc * 0.88, sides=5, rng=rng)
        out["arm"] = tip
    return out


def _ragged_flag(mb_, top0, top1, hang, drop, colour, rng, *, ribbons=0.4, lost=0.0, trail=None, curl=0.2, mark=None):
    """A prayer flag the wind has had for years, hung by its top edge (``top0`` -> ``top1``, ``top1`` its lee end) and
    ``drop`` long along ``hang``. The lowest ``ribbons`` share of it is torn into strips, each its own length and twist,
    that trail along ``trail`` (the wind); ``lost`` the share of its width torn away from the lee end (0.5: half gone),
    the tear slanting back toward the cord. ``mark`` a colour for the printed mark (None: worn off)."""
    top0, top1, hang = np.asarray(top0, float), np.asarray(top1, float), unit(np.asarray(hang, float))
    e = (top1 - top0) * (1.0 - lost)
    nf = unit(np.cross(e, hang))
    trail = hang if trail is None else unit(np.asarray(trail, float))
    nu, nv = (6 if lost < 0.3 else 4), 4
    us = np.linspace(0, 1, nu)
    ph = rng.uniform(0, 6)
    # the cloth left whole ends at a ragged line, higher toward the lee end
    vb = np.clip((1.0 - ribbons) * (1.0 - (0.25 + 0.5 * lost) * us ** 1.5) + rng.uniform(-0.07, 0.07, nu), 0.2, 1.0)
    vs = np.linspace(0, 1, nv)[:, None] * vb[None, :]
    V = (top0 + e * us[None, :, None] + hang * (drop * vs)[..., None]
         + nf * (drop * curl * np.sin(np.pi * us * 1.3 + ph)[None, :] * vs)[..., None])
    colour = np.asarray(colour, float)
    quad_grid(mb_, V, colour * (0.92 + 0.12 * (1 - vs))[..., None])
    for j in range(nu - 1):                                                    # the ribbons below it
        if ribbons <= 0 or rng.random() < 0.18:
            continue
        a, b = V[-1, j], V[-1, j + 1]
        ln = drop * ribbons * rng.uniform(0.6, 1.9)
        d = unit(hang * rng.uniform(0.7, 1.0) + trail * rng.uniform(0.0, 0.55) + nf * rng.normal(0, 0.25))
        tw, php = rng.uniform(-1.6, 1.6), rng.uniform(0, 6)
        S = np.zeros((4, 2, 3))
        for i, q in enumerate(np.linspace(0, 1, 4)):
            mid = (a + b) / 2 + d * (ln * q) + nf * (ln * 0.22 * math.sin(q * 4.0 + php) * q)
            half = (b - a) / 2 * (1.0 - 0.4 * q)
            half = half * math.cos(tw * q) + np.cross(d, half) * math.sin(tw * q)
            S[i, 0], S[i, 1] = mid - half, mid + half
        quad_grid(mb_, S, colour * (0.84 + 0.14 * rng.random()))
    if mark is not None:
        c = top0 + e * 0.5 + hang * drop * 0.34 + nf * (drop * curl * math.sin(np.pi * 0.65 + ph) * 0.34)
        ee, s = unit(e), drop * 0.15
        for sg in (-1, 1):
            mb_.add([c + hang * s + nf * sg * 2.0, c + ee * s * 0.7 + nf * sg * 2.0, c - hang * s + nf * sg * 2.0, c - ee * s * 0.7 + nf * sg * 2.0],
                    mark, quads=[(0, 1, 2, 3)])


def streamer_path(at, length, *, wind=WIND, droop=0.05, lift=0.1, wave=0.03, whip=0.05, waves=1.5, phase=0.0, n=None):
    """The cord of ``flag_streamer`` as points (K, 3), ``length`` long along itself: no random numbers, so a scene can
    try it against its camera before it builds anything (``at`` here is where the cord leaves the post: the tie moved
    ``knot`` along the wind). See ``flag_streamer`` for the arguments."""
    at = np.asarray(at, float)
    w = unit(np.asarray(wind, float))
    side = np.cross(UP, w)
    t = np.linspace(0, 1, n or max(16, int(length / 28)))
    ft = np.clip((t - 0.55) / 0.45, 0.0, 1.0)                       # along the far part, where the whip is
    far = ft ** 1.3
    up_ = (-droop * np.sin(np.pi * np.clip(t / 0.62, 0.0, 1.0)) + lift * t ** 2.2
           + wave * 0.6 * np.sin(t * 9.0 + phase + 1.3) * t + whip * np.sin(2 * np.pi * waves * ft) * far)
    sd_ = wave * np.sin(t * 7.0 + phase) * t + whip * 0.7 * np.sin(2 * np.pi * waves * ft + 1.7) * far
    Q = w * t[:, None] + UP * up_[:, None] + side * sd_[:, None]
    arc = float(np.sum(np.linalg.norm(np.diff(Q, axis=0), axis=1)))
    return at + Q * (length / arc)


def flag_streamer(mb, rng, at, length, *, wind=WIND, droop=0.05, lift=0.1, wave=0.03, whip=0.05, waves=1.5, phase=None,
                  bare=0.25, first=None, flag=90.0, gap=140.0, colours=FLAGS, start=None, fade=(0.2, 0.45), torn=2, gone=(),
                  ribbons=0.3, rags=3, swing=(8.0, 40.0), turn=(25.0, 70.0), flutter=0.25, cord=3.4, fray=(40.0, 80.0), knot=0.0,
                  piece=0):
    """Half of a PARTED flag line, still made fast at ``at`` (x, n, up) and flying loose downwind from it (the Flag
    Stair's lowest line: the first gust of the path has snapped it). Its other half lies where it fell: ``flag_fallen``.

    What makes it read as loose and not as a short line tied at both ends (the Flag Stair's first one ran level from the
    post and ended, from the camera, on a kerb's top: it read as strung between the two):
    - **it is not level and not a catenary.** A snapped line in a hard wind climbs away from its tie: give ``wind`` an
      up part and the cord climbs along it all the way (the Flag Stair's: 0.17). ``droop`` how far the flags' weight
      bellies it near its tie and ``lift`` how far its far part rises above that line (negative: the tail levels off),
      both shares of its span; ``wave`` how much all of it snakes and ``whip`` how much more its far part does, in
      ``waves`` waves (2.25 ends on a crest: the tip flicks up);
      ``phase`` the snaking's phase (None: at random; give it, and ``streamer_path`` with the same arguments returns
      the same cord, to try against the camera);
    - **its end is bare.** The last ``bare`` share of the cord has lost its flags: ``rags`` scraps are left knotted to
      it, and the end is frayed into strands ``fray`` long;
    - **its flags are the oldest in the room.** ``fade`` the range of how pale they have gone (0 the flag's colour, 1
      bleached), the lowest ``ribbons`` share of each in strips that trail downwind, the last ``torn`` of them with
      a third to a half of their width gone and their printed mark worn off; ``gone`` the flags (counted from the
      tie, 0 the first) that have torn away altogether, a scrap left where each hung (also the way to keep its flags
      off somebody who stands behind it in the picture: the Flag Stair's sentry);
    - **where its end falls in the picture.** In open air, and from the camera not on, nor in line with, an edge of
      anything built (a kerb, a flight's side, a bed's line): try ``streamer_path`` against the camera first.

    ``length`` of the cord left, ``cord`` its radius (3.4 is a flag line's; at 4.6 the bare end is a game pixel wide);
    ``first`` where the first flag hangs, along the cord (``gap`` * 0.7); ``swing`` how far (degrees) each flag trails
    back along the cord. ``turn`` the range of angles (degrees) each flag is lifted round the cord, off the plumb,
    toward the wind's right hand, and ``flutter`` the scatter on that: a cord that runs downwind carries its flags in
    the wind's own plane, and the sun stands in the wind here (ARTPASS.md), so a flag hanging plumb from it is edge-on
    to the sun and grey; lifted toward the south-south-east it shows the camera its sunlit side. (A camera on the
    other side wants a negative turn.) ``knot`` the radius of the post it is tied round at ``at`` (0: no knot drawn): a
    band of cord and a short tail. ``wind`` may be the cord's own direction where a gust or the land turns it; where
    the sun stands in the wind, a cord that runs with the wind from a post throws its shadows inside the post's own:
    turn it a little and they fall apart from it. ``colours`` in the order the flags hang, from ``start`` (None: at
    random). No red (``FLAGS``). It flies over whatever lies downwind: keep it above heads (450 over a floor) and
    give it a ``piece``. Returns the cord's points."""
    for nme in colours:
        if nme not in FLAGS:
            raise ValueError(f"the red law: a prayer flag is one of {FLAGS}, not {nme!r}")
    at = np.asarray(at, float)
    w = unit(np.asarray(wind, float))
    side = np.cross(UP, w)
    rope_, clo = mb("rope", piece), mb("cloth", piece)
    rc = col("rope_pale")
    P = streamer_path(at + w * knot, length, wind=wind, droop=droop, lift=lift, wave=wave, whip=whip, waves=waves,
                      phase=rng.uniform(0, 6) if phase is None else phase)
    B.tube(rope_, P, cord, rc, sides=5, cap=False)
    if knot > 0:                                                # the tie: a band of cord round the post, a short tail
        B.tube(rope_, [at - UP * cord * 2.2, at + UP * cord * 2.2], knot + cord * 1.2, rc * 0.84, sides=9, cap=False)
        k0 = at + w * knot
        B.tube(rope_, [k0, k0 + (w * 0.35 - UP) * 22.0, k0 + (w * 0.8 - UP) * 44.0], cord * 0.8, rc * 0.9, sides=4, cap=False)
    e0 = P[-1]
    T1 = unit(P[-1] - P[-2])
    for _ in range(3):                                          # the frayed end
        d = unit(T1 + rng.normal(0, 0.3, 3))
        ln = rng.uniform(*fray)
        B.tube(rope_, [e0, e0 + d * ln * 0.5 + UP * rng.uniform(-6, 8), e0 + d * ln], cord * 0.5, rc * 0.95, sides=3, cap=False)
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])

    def on(s_):
        c = np.array([np.interp(s_, arc, P[:, j]) for j in range(3)])
        return c, unit(np.array([np.interp(s_, arc, np.gradient(P[:, j], arc)) for j in range(3)]))
    ss = np.arange(gap * 0.7 if first is None else first, arc[-1] * (1.0 - bare) - flag * 0.3, gap)
    pale = B.hexc("#ebe6d8")
    start = int(rng.integers(len(colours))) if start is None else int(start)
    scraps = list(rng.uniform(arc[-1] * (1.0 - bare) + flag * 0.4, arc[-1] * 0.97, rags))
    for i, s_ in enumerate(ss):
        c0, T = on(s_)
        cc = lerp(B.pick(rng, [PAL[colours[(i + start) % len(colours)]]], 1, 0.05)[0], pale, rng.uniform(*fade))
        if i in gone:
            scraps.append(s_ + rng.uniform(-0.3, 0.3) * flag)
            continue
        phi = math.radians(rng.uniform(*swing))
        tu = math.radians(rng.uniform(*turn)) + rng.normal(0, flutter)
        hang = unit((-UP * math.cos(tu) - side * math.sin(tu)) * math.cos(phi) + w * math.sin(phi))
        back = len(ss) - 1 - i                                  # 0 the last flag
        lost = rng.uniform(0.3, 0.55) if back < torn else 0.0
        _ragged_flag(clo, c0 - T * flag / 2 - UP * 3, c0 + T * flag / 2 - UP * 3, hang, flag * (0.85 if back < torn else 1.0), cc, rng,
                     ribbons=ribbons * (1.25 if back < torn else 1.0), lost=lost, trail=w + UP * 0.15, curl=0.2,
                     mark=None if back < torn else cc * 0.7)
    for s_ in scraps:                                           # scraps: on the bare end, and where a flag has gone
        c0, T = on(s_)
        cc = lerp(B.pick(rng, [PAL[colours[int(rng.integers(len(colours)))]]], 1, 0.05)[0], pale, rng.uniform(fade[1] * 0.9, 1.0))
        ln, wd = rng.uniform(26.0, 60.0), rng.uniform(10.0, 18.0)
        d = unit(T * rng.uniform(0.6, 1.2) - UP * rng.uniform(0.2, 0.9) + rng.normal(0, 0.25, 3))
        q = np.linspace(0, 1, 4)
        S = np.stack([c0 - UP * 2 + d * (ln * q)[:, None] - T * (wd / 2) * (1 - 0.5 * q)[:, None] + UP * (5.0 * np.sin(q * 5.0))[:, None],
                      c0 - UP * 2 + d * (ln * q)[:, None] + T * (wd / 2) * (1 - 0.5 * q)[:, None] + UP * (5.0 * np.sin(q * 5.0))[:, None]], 1)
        quad_grid(clo, S, cc)
    return P


def flag_fallen(mb, rng, pts, *, normal=UP, lift=3.0, flag=90.0, gap=150.0, colours=FLAGS, fade=0.6, caught=0.3, wind=WIND, mark=True,
                piece=0):
    """The other half of a parted flag line: lying along the rock where the wind left it (STYLE.md has no flags below the
    Flag Stair's torn line; this is that line's fallen end). ``pts`` [(x, n, up)] the cord's way over the ground or
    along a face (points ON the surface, which faces ``normal``: UP for ground); the flags lie flat on it, crumpled,
    faded by lying in the sun (``fade``), and a share ``caught`` of them is lifted at the free edge by the wind. On
    ground they lie downwind of their cord; on a face (``normal`` nearer level than upright) they hang down it from a
    cord caught along a ledge, which is how a camera looking down sees them best. It is low: on a floor it is a decal a
    walker passes over. Returns the cord's points."""
    for nme in colours:
        if nme not in FLAGS:
            raise ValueError(f"the red law: a prayer flag is one of {FLAGS}, not {nme!r}")
    p = np.asarray(pts, float).reshape(-1, 3)
    nn = unit(np.asarray(normal, float))
    P = B.smooth_path(p, 6) + nn * lift
    B.tube(mb("rope", piece), P, 3.2, col("rope_pale") * 0.95, sides=4, cap=False)
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    w = unit(np.asarray(wind, float))
    pale = B.hexc("#ebe6d8")
    start = int(rng.integers(len(colours)))
    for i, s_ in enumerate(np.arange(gap * 0.5, arc[-1] - flag * 0.4, gap)):
        c0 = np.array([np.interp(s_, arc, P[:, j]) for j in range(3)])
        T = unit(np.array([np.interp(s_, arc, np.gradient(P[:, j], arc)) for j in range(3)]))
        lay = unit(np.cross(nn, T))
        if lay @ (w if nn[2] > 0.7 else -UP) < 0:
            lay = -lay                                           # it lies downwind of its cord, or hangs down a face
        lay = unit(lay + T * rng.normal(0, 0.35))
        up_ = math.radians(rng.uniform(25, 60)) if rng.uniform() < caught else math.radians(rng.uniform(0, 6))
        hang = unit(lay * math.cos(up_) + nn * math.sin(up_))
        cc = lerp(B.pick(rng, [PAL[colours[(i + start) % len(colours)]]], 1, 0.05)[0], pale, fade * rng.uniform(0.6, 1.0))
        _cloth_panel(mb("cloth", piece), c0 - T * flag / 2 + nn * 1.5, c0 + T * flag / 2 + nn * 1.5, hang, flag * rng.uniform(0.8, 1.0), cc, rng,
                     curl=0.07, fray=0.12, mark=cc * 0.7 if mark else None, bulge=nn)
    return P


def bamboo_gutter(mb, rng, pts, *, ground=None, r=18.0, length=(230.0, 340.0), node=95.0, stick=7.0, drop=260.0, water=True,
                  colours=("#b9b58a", "#aeaa7e", "#c3bf95", "#a39f76"), piece=0):
    """A gutter of split bamboo on forked sticks (STYLE.md, *The Bells' kit*: a fog net's water runs along a split-bamboo
    gutter to a channel and a cistern): half canes laid end over end along ``pts`` [(x, n, up)] (the water's line, from
    the high end to the low: give it a fall of a few in a hundred), each cane ``length`` long with a ridge at every
    ``node``, its low end lapped over the next one's high end; a forked stick under every lap, standing on ``ground`` (a
    height, or a function (x, n) -> height; None = sticks ``drop`` long, for a line over a drop). A skin of ``water`` in
    it. The Flag Stair's line from the last net back to the monastery; any Bells' room that carries water in the open.
    It stands in the air: clear of floor, or a ``piece``. Returns the low end."""
    p = np.asarray(pts, float).reshape(-1, 3)
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])

    def at(s_):
        return np.array([np.interp(s_, arc, p[:, j]) for j in range(3)])
    zf = None if ground is None else _zf(ground)
    wood = mb("wood", piece)
    th = np.linspace(math.pi, 2 * math.pi, 7)
    cuts = [0.0]
    while cuts[-1] < arc[-1] - length[0] * 0.6:
        cuts.append(min(cuts[-1] + rng.uniform(*length), arc[-1]))
    cuts[-1] = arc[-1]
    for i, (s0, s1) in enumerate(zip(cuts[:-1], cuts[1:])):
        s1e = min(s1 + 28.0, arc[-1]) if i < len(cuts) - 2 else s1
        ss = np.linspace(s0, s1e, max(3, int((s1e - s0) / 60) + 2))
        line = np.array([at(s_) for s_ in ss]) - UP * (5.0 * (i % 2))          # each cane's low end lies in the next
        T = unit(np.gradient(line, axis=0))
        ac = unit(np.cross(UP, T))
        rr = r * (1.0 + 0.1 * (i % 2))
        V = line[:, None, :] + ac[:, None, :] * (np.cos(th) * rr)[None, :, None] + UP * (np.sin(th) * rr * 0.9)[None, :, None]
        gc = B.pick(rng, list(colours), 1, 0.05)[0]
        quad_grid(wood, V, np.broadcast_to(gc, V.shape))
        quad_grid(wood, V + UP * 0.6, np.broadcast_to(gc * 0.55, V.shape), flip=True)
        for s_ in np.arange(s0 + rng.uniform(20, 60), s1e - 10, node):         # the cane's nodes: a ridge round it
            c_ = at(s_) - UP * (5.0 * (i % 2))
            k_ = int(np.clip(np.searchsorted(ss, s_), 1, len(ss) - 1))
            ring = c_[None, :] + ac[k_][None, :] * (np.cos(th) * (rr + 1.6))[:, None] + UP * (np.sin(th) * (rr + 1.6) * 0.9)[:, None]
            B.tube(wood, ring, 1.9, gc * 0.8, sides=3, cap=False)
        if water:
            ribbon(mb("water", piece), line - UP * (rr * 0.55), rr * 1.1, ac, B.hexc("#55798a"))
    for i, s_ in enumerate(cuts):                                # a forked stick under every lap and each end
        s_ = float(np.clip(s_, 14.0, arc[-1] - 14.0))
        c_ = at(s_)
        k_ = int(np.clip(np.searchsorted(arc, s_), 1, len(p) - 1))
        T = unit(p[k_] - p[k_ - 1])
        ac = unit(np.cross(UP, T))
        g = c_[2] - drop if zf is None else float(zf(c_[0], c_[1]))
        crook = c_ - UP * (r * 1.05 + 4.0)
        if crook[2] - g < 6.0:
            continue
        sc = B.pick(rng, POLE, 1, 0.07)[0] * 0.86
        lean_ = rng.normal(0, 0.03, 3) * np.array([1, 1, 0]) * (crook[2] - g)
        B.tube(wood, [np.array([crook[0], crook[1], g - 12.0]) + lean_, crook - UP * 16.0, crook - UP * 2.0], [stick, stick * 0.9, stick * 0.8], sc,
               sides=5, rng=rng)
        for sg in (-1, 1):
            B.tube(wood, [crook - UP * 14.0, crook + ac * sg * (r * 0.95) + UP * 6.0, crook + ac * sg * (r * 1.25) + UP * (r * 1.35)],
                   [stick * 0.8, stick * 0.62, stick * 0.45], sc * 1.04, sides=4, rng=rng)
    return p[-1]


def rough_wall(mb, rng, pts, base, *, height=(190.0, 270.0), thick=84.0, stone=(52.0, 128.0), course=(34.0, 60.0), batter=0.07,
               gaps=0.1, taper=140.0, colours=None, mat="rock", piece=0):
    """A low wall of unsquared stones piled dry, its top uneven and nothing on it (the Burmecian sentry's windbreak at the
    Flag Stair; any rough shelter on the path). NOT ``dry_wall``: that is the Alexandrian camp's, dead level under a cap
    course, laid with a line. Along the plan polyline ``pts`` (it may curve: it is laid stone by stone along it);
    ``base`` the ground (a height or a function (x, n)); ``height`` the range its top wanders in; ``thick`` its
    thickness; ``stone`` and ``course`` the ranges of a stone's length and height; ``batter`` how much each side leans
    in per unit of height; ``gaps`` the share of top stones missing; ``taper`` the length over which each end runs down
    to nothing. It stands up: beside a floor, or a ``piece``."""
    pal = list(colours or LIME_BEDS)
    p = np.asarray(pts, float)[:, :2]
    fine = B.smooth_path(p, 8) if len(p) > 2 else p
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(fine, axis=0), axis=1))])
    Ls = float(arc[-1])
    zf = _zf(base)
    seed = int(rng.integers(1000))

    def at(s_):
        s_ = float(np.clip(s_, 0.0, Ls))
        q = np.array([np.interp(s_, arc, fine[:, j]) for j in range(2)])
        k_ = int(np.clip(np.searchsorted(arc, s_), 1, len(fine) - 1))
        t_ = fine[k_] - fine[k_ - 1]
        return q, t_ / max(np.linalg.norm(t_), 1e-9)

    def top_at(s_):
        h = height[0] + (height[1] - height[0]) * float(np.clip(1.6 * B.fbm(s_ / 260.0 + seed, 0.5, 2, seed) - 0.3, 0, 1))
        return h * float(np.clip(min(s_, Ls - s_) / max(taper, 1.0) + 0.25, 0, 1))
    C_, S_, Y_ = [], [], []
    z = -12.0
    while z < height[1]:
        ch = rng.uniform(*course)
        s_ = -rng.uniform(0.1, 0.7) * stone[0]
        while s_ < Ls:
            ln = rng.uniform(*stone)
            sm = s_ + ln / 2
            s_ += ln
            if sm < 0 or sm > Ls:
                continue
            ht = top_at(sm)
            if z + ch * 0.5 > ht or (z + ch * 1.6 > ht and rng.uniform() < gaps):
                continue
            q, t_ = at(sm)
            nl = np.array([-t_[1], t_[0]])
            th_ = thick * (1 - batter * 2 * max(z, 0) / 100.0)
            hh = ch * rng.uniform(0.82, 1.12)
            for sg in ((-1, 1) if th_ > stone[0] * 1.3 else (0,)):
                c2 = q + nl * (sg * th_ * 0.25 + rng.uniform(-5, 5))
                C_.append((c2[0], c2[1], zf(c2[0], c2[1]) + z + hh / 2))
                S_.append((ln - 3.0, (th_ * 0.56 if sg else th_) + rng.uniform(-8, 8), hh))
                Y_.append(math.atan2(t_[1], t_[0]) + rng.normal(0, 0.16))
        z += ch * 0.94
    if C_:
        stones(mb(mat, piece), C_, S_, Y_, B.pick(rng, pal, len(C_), 0.09) * rng.uniform(0.86, 1.02, (len(C_), 1)), rng, chip=0.2, top=1.1)


def brazier(mb, rng, at, *, h=150.0, r=64.0, lit=False, piece=0):
    """A brazier: an iron bowl on three legs, charcoal and ash in it, COLD unless ``lit`` (the Flag Stair's sentry keeps
    his unlit by day; a lit one is a lamp, and wants a lamps pair: ARTPASS.md). ``at`` (x, n, up) the ground under it,
    ``h`` to its rim, ``r`` the bowl's radius. Returns the place of its fire."""
    at = np.asarray(at, float)
    iron = B.pick(rng, IRON, 1, 0.05)[0]
    B.lathe(mb("metal", piece), [(r * 0.22, h * 0.52), (r * 0.7, h * 0.62), (r * 0.98, h * 0.84), (r, h), (r * 0.9, h * 0.98), (r * 0.66, h * 0.7)],
            tuple(at), np.array([iron * f for f in (0.8, 0.95, 1.1, 1.2, 0.7, 0.55)]), segs=14, wobble=0.02, seed=int(rng.integers(999)))
    for k_ in range(3):
        a_ = rng.uniform(0, 0.4) + k_ * 2 * math.pi / 3
        dv = np.array([math.cos(a_), math.sin(a_), 0.0])
        B.tube(mb("metal", piece), [at + dv * r * 0.86, at + dv * r * 0.5 + UP * h * 0.4, at + dv * r * 0.3 + UP * h * 0.6], 4.6, iron * 0.9, sides=5, rng=rng)
    fire = at + UP * h * 0.86
    k_ = 9
    cc = fire + np.stack([rng.uniform(-0.6, 0.6, k_) * r, rng.uniform(-0.6, 0.6, k_) * r, rng.uniform(-0.03, 0.05, k_) * h], -1)
    B.blobs(mb("clay", piece), cc, np.stack([rng.uniform(9, 17, k_), rng.uniform(8, 13, k_), rng.uniform(6, 10, k_)], -1),
            np.where(rng.uniform(size=(k_, 1)) < 0.4, B.hexc("#8d8a86"), B.hexc("#26231f")), rng, lump=0.2, rings=4, segs=6)
    if lit:
        B.blobs(mb("flame", piece), [fire + UP * 16], (r * 0.4, r * 0.4, r * 0.55), B.hexc(PAL["lamp"]), rng, lump=0.2, rings=5, segs=7)
    return fire


# =========================================================================== THE LIFT'S KIT (the Lift Landing, M1)
# Made by the Lift Landing (M1), the first room that looks DOWN on its floor (the high camera, 48 degrees) and the first
# with the lift's machinery. Used there; the Watch Steps and the Shrine (the cut bridge's winch ledge, its cables and
# basket), the Rain Hall and the Bell Loft (paved floors seen from above, a banner) may take what they need.
GREY_TIMBER = ["#a39d93", "#99938a", "#aca69c", "#8f8a82"]     # old timber gone grey in the wet (the wheel, the jetty)
HAND_WORN = ["#c6b896", "#bdae8c", "#cec09e"]                  # the same timber where hands polish it: pale, smooth, a little warm
WICKER = ["#a79b82", "#9d917a", "#b1a58c", "#938772"]          # a basket's withies: straw gone grey (the first, #b09a70, graded to a
                                                               # golden yellow louder than the flags' saffron: see CLAY's note)
# the lift's rope in bulk (a coil, a drum of it, a basket's bridle): the palette's pale rope with most of its yellow out.
# The palette's own (#cdb98a) is right for a thin cord; a coil of it came out of the Bells' grade a yellow ring
PALE_ROPE = B.hexc("#cdc5ae")
BLEACHED = ["#e6e1d4", "#dfdacd", "#ebe6da"]                   # cloth the sun has had for years: almost white, a breath warm


def flagstones(X, N, *, size=(430.0, 300.0), worn=None, wear=0.08, damp=None, grime=None, low=0.13, dry=(), sunk=(),
               puddle=(40.0, 60.0, 150.0), turn=0.0, seed=5, wet_ring=None):
    """The monks' flagstones AS SEEN FROM ABOVE (the high camera: the floor is most of the picture): big squared flags
    laid in rows of uneven depth, no two the same length, each its own tone and a little out of level, their corners
    knocked off, dark open joints; here and there one has sunk and holds a puddle. For the 'paving' material with uv.x 0
    (that material's own flags are small and even: at this camera they read as a tiled yard).

    ``X``, ``N`` plan arrays; ``size`` a flag's (length, depth) about; ``turn`` degrees the rows are turned off east-west;
    ``worn`` (0..1) where feet go: paler by ``wear``, the joints closed with grit and the flags' tones evened; ``damp``
    (0..1) dark and cool; ``grime`` (0..1) dull along walls' feet; ``low`` the share of flags that have sunk; ``dry``
    plan points [(x, n)] whose flags have NOT (a thing that stands on the floor should not stand in a puddle; a flag the
    floor's outline cuts holds a puddle with a straight edge) and ``sunk`` points whose flags have, whatever ``low`` says
    (so a room chooses where its water lies: the flag a point is in, whole); ``puddle``
    (inset, wander, across): the water's edge lies ``inset`` in from a sunk flag's edge and up to ``wander`` more, that
    wandering ``across`` wide (keep it over about 12 game pixels' worth: finer is a ragged edge, which reads as noise);
    ``wet_ring`` (width, rest) or None: a sunk flag is wet-dark only within ``width`` of its water, fading out, and
    ``rest`` of that elsewhere on it (None, the default: the whole flag wet-dark, which from above reads as a dark tile).
    Returns ``(colour (..., 3), groove (...), rise (...), pool (...))``: the vertex colour; 0..1 how deep in a joint a
    point is; how far the flag's top stands above the floor's level there (give the floor's height ``z + rise - 9 * groove``:
    the sun then draws every joint and the flags' tilt); and where water lies in a sunk flag: above 0.5 it is water,
    it grows by 1 for every 12 in from the water's edge and is not clipped above (``pool_sheet`` lays it and reads how
    far in a point is; the colour is already wet-dark round it). The water's edge is the flag's own outline drawn in,
    its corners rounded and its line wandering: no straight run, no right angle. The Lift Landing."""
    X, N = np.asarray(X, float), np.asarray(N, float)
    th = math.radians(turn)

    def hsh(a):
        return np.modf(np.abs(np.sin(a) * 43758.5453))[0]

    def lay(X, N):                                                        # which flag a point is in, and where in it
        wx = 30.0 * (B.fbm(X / 620.0 + seed, N / 620.0, 2, seed + 3) - 0.5) * 2
        wn = 30.0 * (B.fbm(X / 620.0, N / 620.0 + seed, 2, seed + 4) - 0.5) * 2
        u = (X + wx) * math.cos(th) + (N + wn) * math.sin(th)
        v = -(X + wx) * math.sin(th) + (N + wn) * math.cos(th)
        fv = v / size[1] + 0.2 * np.sin(v / size[1] * 2.3 + seed)        # rows of uneven depth
        row = np.floor(fv)
        wd = size[0] * (0.66 + 0.75 * hsh(row * 311.7 + seed))            # each row's flags their own length
        fu = u / wd + hsh(row * 127.1 + seed)
        fu = fu + 0.16 * np.sin(fu * 2.1 + row * 1.7)                     # and no two in a row the same
        return fu, fv, row, np.floor(fu), wd
    fu, fv, row, cl, wd = lay(X, N)
    dv = np.minimum(fv - row, row + 1 - fv) * size[1]
    du = np.minimum(fu - cl, cl + 1 - fu) * wd
    sid = row * 78.233 + cl * 12.9898 + seed
    h1, h2, h3, h4 = hsh(sid), hsh(sid * 1.31 + 4.7), hsh(sid * 0.73 + 9.1), hsh(sid * 2.17 + 1.3)
    jw = 6.5 + 5.5 * h3
    d = np.minimum(du, dv)
    g = np.clip(1 - d / jw, 0, 1)
    g = np.maximum(g, np.clip(1 - np.hypot(du, dv) / (16.0 + 26.0 * h4), 0, 1))          # the corners knocked off
    wr = np.zeros(X.shape) if worn is None else np.clip(worn, 0, 1)
    g = g * (1 - 0.72 * wr)
    low_ = h1 < low
    for pts, to in ((sunk, True), (dry, False)):
        for q in pts:
            _fu, _fv, r1, c1, _wd = lay(np.array([float(q[0])]), np.array([float(q[1])]))
            low_ = np.where((row == r1[0]) & (cl == c1[0]), to, low_)
    sunk = low_.astype(float) * (1 - wr)
    # each flag a little out of level: its own height and its own tilt; a sunk one lies lower
    lu, lv = (fu - cl - 0.5), (fv - row - 0.5)
    rise = ((h2 - 0.5) * 11.0 + lu * (h3 - 0.5) * 12.0 + lv * (h4 - 0.5) * 12.0) * (1 - sunk) - 9.0 * sunk      # (a sunk one lies level: it holds water)
    rise = rise * (1 - 0.6 * wr)
    m = B.fbm(X / 520.0 + seed, N / 520.0 + 2, 3, seed)[..., None]
    c = lerp(B.hexc("#c7c0b1"), B.hexc("#b6aea0"), m)
    c = c * (0.9 + 0.2 * h2 * (1 - 0.65 * wr))[..., None]                 # each flag its own tone
    c = c * (0.95 + 0.1 * B.fbm(X / 85.0, N / 85.0 + seed, 2, seed + 4))[..., None]
    c = c * (1 - 0.07 * np.clip(1 - d / 46.0, 0, 1))[..., None]           # dirt gathers toward a flag's edges
    c = c * (1 + wear * wr)[..., None]
    if grime is not None:
        c = lerp(c, B.hexc("#8c887e"), (0.4 * np.clip(grime, 0, 1))[..., None])
    # water: in the middle of a sunk flag, its edge ragged; the stone wet-dark round it
    dr = (np.maximum(du, 1e-3) ** -2.5 + np.maximum(dv, 1e-3) ** -2.5) ** (-1 / 2.5)          # in from the flag's edge, its corners rounded
    pool = sunk * (dr - puddle[0] - puddle[1] * B.fbm(X / puddle[2] + 3 * seed, N / puddle[2], 2, seed + 21)) / 12.0
    wet = np.clip(sunk * np.clip((d - 8.0) / 30.0, 0, 1) * 0.75, 0, 1)
    if wet_ring is not None:                                              # wet-dark round the water only, not the whole flag
        out = np.maximum(0.5 - pool, 0.0) * 12.0                          # how far out from the water's edge
        ring = np.clip(1 - out / wet_ring[0], 0, 1)
        wet = wet * (wet_ring[1] + (1 - wet_ring[1]) * ring * ring * (3 - 2 * ring))
    if damp is not None:
        wet = np.maximum(wet, np.clip(damp, 0, 1))
    c = lerp(c, B.hexc("#4c5452"), (0.62 * wet)[..., None])
    c = lerp(c, col("rock_crack") * 1.25, (0.66 * g)[..., None])
    return c, g, rise, pool


def pool_sheet(mb, pool, z, box, *, step=6.0, lift=2.0, shallow="#858b9b", deep="#5f6a86", glint="#e9ecf4", deep_at=40.0, glint_w=9.0,
               sun=SUN, mat="puddle", piece=0):
    """The water of puddles, laid where ``pool(X, N)`` is over a half (``flagstones``' fourth result, or that with a
    room's own limits folded in by ``np.minimum``): a sheet over ``box`` (x0, n0, x1, n1) at height ``z`` (a number or
    a function) plus ``lift``. The Lift Landing.

    ITS OUTLINE IS THE HALF LEVEL ITSELF, not the grid's cells: the sheet is laid on a grid ``step`` apart and every
    vertex just outside the water's edge is moved onto it, one step down the pool's own slope. (The first sheet kept
    whole cells of a grid 8 apart: every outline was a staircase, plain at the game's enlargement.) So ``pool`` must be
    a smooth field near its half level, rising inward, and unclipped above it: ``flagstones``' is, and grows by 1 for
    every 12 in from the edge. A limit goes in as another such field (``np.minimum(pool, (distance - 170) / 12)``), never
    as a mask (a mask brings the staircase back); but a limit that bites still cuts the water along its own line, so
    lay puddles where none does (``flagstones(dry=, sunk=)``).

    ITS TONE VARIES: ``shallow`` at the edge to ``deep`` from ``deep_at`` in, and a thin pale ``glint`` ``glint_w`` wide
    along the edge that lies toward the sun (``sun`` the way the light travels). In ``mat`` 'puddle' (``mat_puddle``,
    which the scene adds to its materials) it is lit like the stone round it, so a puddle in a shadow is darker than
    one in the sun. Returns how many quads it laid."""
    xs = np.arange(box[0], box[2] + step, step)
    ns = np.arange(box[1], box[3] + step, step)
    X, N = np.meshgrid(xs, ns)
    P = np.asarray(pool(X, N), float)
    gn, gx = np.gradient(P, ns, xs)
    g2 = gx * gx + gn * gn
    g1 = np.sqrt(np.maximum(g2, 1e-12))
    inside = P > 0.5
    reach = 1.6 * step                                        # how far a vertex may be moved
    near = ~inside & (g2 > 1e-8) & ((0.5 - P) < reach * g1)
    mv = np.where(near, (0.5 - P) / np.maximum(g2, 1e-12), 0.0)
    Xs, Ns = X + mv * gx, N + mv * gn
    W, Hn = len(xs), len(ns)
    idx = np.arange(W * Hn).reshape(Hn, W)
    q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1)
    ok = inside | near
    kq = (ok[:-1, :-1] & ok[:-1, 1:] & ok[1:, 1:] & ok[1:, :-1]) & (inside[:-1, :-1] | inside[:-1, 1:] | inside[1:, 1:] | inside[1:, :-1])
    if not kq.any():
        return 0
    Z = np.broadcast_to(np.asarray(z(Xs, Ns) if callable(z) else z, float), X.shape) + lift
    din = np.where(inside, (P - 0.5) / g1, 0.0)               # how far in from the edge, in world units
    C = lerp(B.hexc(shallow), B.hexc(deep), smooth(np.clip(din / deep_at, 0, 1))[..., None])
    C = C * (0.95 + 0.1 * B.fbm(X / 60.0 + 5, N / 60.0, 2, 37))[..., None]
    sh = unit(np.array([sun[0], sun[1], 0.0]))
    toward = np.clip(((gx * sh[0] + gn * sh[1]) / g1 - 0.2) / 0.6, 0, 1)      # the inward slope runs with the light: the edge toward the sun
    C = lerp(C, B.hexc(glint), (0.8 * np.clip(1 - din / glint_w, 0, 1) * toward)[..., None])
    A.add_quads(mb(mat, piece), np.stack([Xs, Ns, Z], -1).reshape(-1, 3), C.reshape(-1, 3), q[kq], smooth=True)
    return int(kq.sum())


def great_wheel(mb, rng, hub, r, *, face=(0.0, -1.0), spokes=8, pegs=12, rim=(30.0, 46.0), turn=0.0, piece=0):
    """A great hand wheel (the lift's winch): grey timber, a rim of felloes pegged end to end, squared spokes, a hub
    banded in iron, and round the rim the pegs hands turn it by, POLISHED PALE where they are gripped, with the rim's
    near edge worn the same (STYLE.md / the brief: grey and polished where hands turn it).

    ``hub`` (x, n, up) its middle; ``r`` its radius; ``face`` the plan direction its near face looks (toward whoever
    turns it); ``rim`` (thickness along the radius, width along the axle); ``turn`` radians it is turned from a spoke
    lying level. It stands in the air over floor: give it a ``piece``. Returns {'axis', 'across', 'up'}."""
    c = np.asarray(hub, float)
    a = unit(np.array([face[0], face[1], 0.0]))
    u = unit(np.cross(UP, a))
    w = mb("wood", piece)
    grey = B.pick(rng, GREY_TIMBER, 2 * spokes + 2, 0.05)
    pale = B.pick(rng, HAND_WORN, pegs + 1, 0.04)

    def rad(t):
        t = np.atleast_1d(np.asarray(t, float))
        return np.cos(t)[:, None] * u + np.sin(t)[:, None] * UP
    seg = 2 * math.pi / spokes
    for k in range(spokes):                                       # the felloes, each its own grey, a joint between two
        t = turn + (k - 0.5) * seg + np.linspace(0.02, seg - 0.02, 8)
        timber(w, c + rad(t) * (r - rim[0] / 2), rim[1], rim[0], grey[k], up=rad(t), rng=rng)
    t = np.linspace(0, 2 * math.pi, 49)                           # its near edge, worn pale all round by hands
    B.tube(w, c + rad(t) * (r - rim[0] * 0.5) + a * (rim[1] / 2 + 1.0), 6.0, pale[-1] * 0.97, sides=5, cap=False, rng=rng)
    for k in range(spokes):
        d = rad(turn + k * seg)[0]
        timber(w, [c + d * r * 0.12, c + d * (r - rim[0] + 3)], 34.0, 28.0, grey[spokes + k] * 0.94, up=a, rng=rng)
    B.tube(w, [c - a * rim[1] * 1.3, c - a * rim[1] * 0.8, c + a * rim[1] * 0.8, c + a * rim[1] * 1.5],
           [r * 0.09, r * 0.16, r * 0.16, r * 0.1], grey[-1] * 0.86, sides=12, rng=rng)
    for s in (-0.75, 0.75):                                       # the hub's iron bands
        B.tube(mb("metal", piece), [c + a * rim[1] * (s - 0.09), c + a * rim[1] * (s + 0.09)], r * 0.168, B.hexc(IRON[0]) * 1.2, sides=12, cap=False)
    for k in range(pegs):                                         # the pegs: polished where the hand closes, darker at the root
        d = rad(turn + (k + 0.5) * 2 * math.pi / pegs)[0]
        p = c + d * (r - rim[0] * 0.5)
        B.tube(w, [p - a * rim[1] * 0.55, p + a * rim[1] * 0.55, p + a * (rim[1] * 0.55 + 62.0), p + a * (rim[1] * 0.55 + 74.0)],
               [8.0, 9.0, 9.5, 7.0], np.array([grey[k % len(grey)] * 0.9, pale[k] * 0.9, pale[k] * 1.03, pale[k]]), sides=7, rng=rng)
    return {"axis": a, "across": u, "up": UP}


def winch(mb, rng, at, *, r=310.0, hub=470.0, face=(0.0, -1.0), barrel=(88.0, 110.0), splay=90.0, turns=9, turn=0.3, piece=0):
    """The lift's winch (the Lift Landing): ``great_wheel`` on the end of an axle carried by two A-frames of pegged pine,
    and on the axle behind the wheel the barrel the lift's rope is wound on, a few pale turns of it side by side. Light
    and lashed, as Burmecian carpentry is, and open: this camera's sun throws the wheel's shadow through it.

    ``at`` (x, n, up) the ground under the wheel; ``r`` the wheel's radius and ``hub`` its axle's height; ``face`` the
    plan direction the wheel's near face looks; ``barrel`` (radius, length); ``splay`` how far each A-frame's feet stand
    from the axle's line. Its feet need a footprint 2 x ``splay`` across, from 44 to ``barrel[1] + 108`` behind the wheel. Returns {'hub', 'lead' (the top of the barrel, where the rope leaves
    it), 'tail' (where its tail comes down to the ground behind), 'back' (the plan direction behind the wheel)}."""
    at = np.asarray(at, float)
    a = unit(np.array([face[0], face[1], 0.0]))
    bk = -a
    u = unit(np.cross(UP, a))
    c = at + UP * hub
    great_wheel(mb, rng, c, r, face=face, turn=turn, piece=piece)
    w = mb("wood", piece)
    pine = B.pick(rng, POLE, 6, 0.05)
    far = 62.0 + barrel[1] + 46.0
    B.tube(w, [c - a * 70.0, c + bk * (far + 34.0)], 21.0, B.pick(rng, GREY_TIMBER, 1, 0.04)[0] * 0.8, sides=9, rng=rng)       # the axle
    feet = []
    for k, s in enumerate((44.0, far)):                           # two A-frames, a tie between each one's legs
        top = c + bk * s
        for sg in (-1, 1):
            foot = at + bk * s + u * sg * splay
            feet.append(foot)
            timber(w, [foot - UP * 12, top + UP * 26 + u * sg * -8.0], 34.0, 40.0, pine[2 * k + (sg > 0)] * 0.9, up=bk, rng=rng)
        timber(w, [at + bk * s + u * -splay * 0.75 + UP * hub * 0.27, at + bk * s + u * splay * 0.75 + UP * hub * 0.27], 24.0, 30.0, pine[4] * 0.84, up=bk, rng=rng)
        B.tube(mb("rope", piece), [top - UP * 4 - bk * 14, top - UP * 4 + bk * 14], 34.0, PALE_ROPE * 0.8, sides=9, cap=False)     # the bearing's lashing
    for sg in (-1, 1):                                            # a sill each side, on the ground
        timber(w, [at + bk * 20.0 + u * sg * splay + UP * 14, at + bk * (far + 26.0) + u * sg * splay + UP * 14], 30.0, 28.0, pine[5] * 0.8, rng=rng)
    b0, b1 = c + bk * 76.0, c + bk * (76.0 + barrel[1])           # the barrel, flanged, and the rope's turns on it
    B.tube(w, [b0 - bk * 8, b0, b0 + bk * 6, b1 - bk * 6, b1, b1 + bk * 8],
           [barrel[0] * 1.32, barrel[0] * 1.32, barrel[0], barrel[0], barrel[0] * 1.32, barrel[0] * 1.32],
           B.pick(rng, GREY_TIMBER, 1, 0.04)[0] * 0.92, sides=14, rng=rng)
    rc = PALE_ROPE
    th = np.linspace(0, 2 * math.pi, 19)
    ring = np.cos(th)[:, None] * u + np.sin(th)[:, None] * UP
    k_ = max(2, min(int(turns), int((barrel[1] - 24.0) / 15.0)))
    for i in range(k_):
        p = b0 + bk * (16.0 + i * 15.0)
        B.tube(mb("rope", piece), p + ring * (barrel[0] + 6.5), 7.6, rc * rng.uniform(0.9, 1.04), sides=5, cap=False, rng=rng)
    lead = b0 + bk * (16.0 + (k_ - 1) * 15.0) + UP * (barrel[0] + 6.5)
    tail = np.array([b0[0], b0[1], at[2]]) + bk * 22.0 - u * (barrel[0] + 8.0)
    B.tube(mb("rope", piece), [b0 + bk * 16.0 - u * (barrel[0] + 6.5), tail + UP * 60.0, tail + UP * 8.0], 7.2, rc * 0.95, sides=5, cap=False, rng=rng)
    return {"hub": c, "lead": lead, "tail": tail + UP * 8.0, "back": bk, "feet": feet}


def rope_coil(mb, rng, at, *, r=84.0, rope=7.5, turns=5, layers=2, squash=1.0, colour=None, piece=0):
    """A coil of rope lying flat (the monks' and the lift's rope is PALE: STYLE.md; the camp's is tarred, ``TAR``): a
    spiral laid ``turns`` round from radius ``r`` inward, ``layers`` of them one on another, none quite round. ``at`` (x,
    n, up) the ground under its middle; ``rope`` the rope's radius. Seen from above it is rings, which is how the high
    camera sees it. Returns its top's height."""
    at = np.asarray(at, float)
    base = PALE_ROPE if colour is None else np.asarray(colour, float)
    yaw = rng.uniform(0, 2 * math.pi)
    z = at[2] + rope
    for L in range(layers):
        k = max(2, turns - L)
        th = np.linspace(0, k * 2 * math.pi, k * 16) + yaw + L * 0.7
        rr = (r - L * rope * 1.2) - (th - th[0]) / (2 * math.pi) * rope * 2.15
        rr = rr * (1 + 0.05 * np.sin(th * 2 + L))
        pts = np.stack([at[0] + np.cos(th) * rr + rng.normal(0, rope * 0.3), at[1] + np.sin(th) * rr * squash + rng.normal(0, rope * 0.3),
                        np.full(len(th), z)], -1)
        B.tube(mb("rope", piece), pts, rope, base * (1.0 - 0.07 * (layers - 1 - L)) * rng.uniform(0.95, 1.04), sides=5, rng=rng)
        z += rope * 1.75
    return z - rope * 0.75


def rope_run(mb, rng, pts, *, r=7.0, sag=0.0, lie=None, laid=False, colour=None, piece=0):
    """A length of pale rope through ``pts`` [(x, n, up)], smoothed. ``sag`` a share of each span it hangs between two
    points (a rope in the air); ``lie`` a height: the rope lies on the ground there, wandering a little, and ``pts`` need
    only be plan points (a tail led across a floor: it is a decal, lower than a foot). Returns its points."""
    base = PALE_ROPE if colour is None else np.asarray(colour, float)
    p = np.asarray([(q[0], q[1], lie + r * 0.9 if lie is not None else q[2]) for q in pts], float)
    P = B.smooth_path(p, 6) if len(p) > 2 else np.stack([np.linspace(p[0][i], p[-1][i], 9) for i in range(3)], -1)
    if lie is not None:
        t = np.linspace(0, 1, len(P))
        tan = unit(np.gradient(P, axis=0) * np.array([1.0, 1.0, 0.0]))
        P = P + np.cross(UP, tan) * (14.0 * np.sin(t * 23.0 + rng.uniform(0, 6)) * np.sin(math.pi * t))[:, None]
    elif sag:
        arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
        t = arc / max(arc[-1], 1e-6)
        P = P - UP * (sag * arc[-1] * 4 * t * (1 - t))[:, None]
    if laid:
        B.rope(mb("rope", piece), P, r, base, rng=rng)
    else:
        B.tube(mb("rope", piece), P, r, base, sides=5, cap=False, rng=rng)
    return P


def counterweight(mb, rng, at, *, size=(128.0, 100.0, 90.0), yaw=0.0, ring=True, colour=None, piece=0):
    """A counterweight stone (the lift's: squared blocks with iron rings): a block of the cliff's own rock cut square,
    its corners knocked, an iron staple leaded into its top and a ring through it, lying over. ``at`` (x, n, up) the
    ground (or the stone) under its middle; ``size`` (along, across, high); ``yaw`` radians. Returns its top's middle."""
    at = np.asarray(at, float)
    c = B.pick(rng, LIME_BEDS[2:], 1, 0.07)[0] * 0.86 if colour is None else np.asarray(colour, float)
    stones(mb("dressed", piece), [at + UP * size[2] / 2], [size], [yaw], c, rng, chip=0.1, top=1.06)
    top = at + UP * size[2]
    if ring:
        iron = B.hexc(IRON[int(rng.integers(len(IRON)))]) * 1.25
        d = np.array([math.cos(yaw), math.sin(yaw), 0.0])
        s = np.cross(UP, d)
        B.tube(mb("metal", piece), [top - d * 9 - UP * 4, top - d * 9 + UP * 13, top + d * 9 + UP * 13, top + d * 9 - UP * 4], 4.6, iron, sides=5, rng=rng)
        rr = min(size[0], size[1]) * 0.2
        th = np.linspace(0, 2 * math.pi, 15)
        lean = unit(UP * math.cos(rng.uniform(0.5, 1.15)) + s * math.sin(rng.uniform(0.5, 1.15)) * (1 if rng.uniform() < 0.5 else -1))
        o = top + UP * 8.0 + lean * rr * 0.9
        B.tube(mb("metal", piece), o + np.cos(th)[:, None] * d * rr + np.sin(th)[:, None] * lean * rr, 4.4, iron * 0.92, sides=5, cap=False, rng=rng)
    return top


def counterweights(mb, rng, at, count=5, *, yaw=0.0, size=(128.0, 100.0, 90.0), piece=0):
    """A stack of ``counterweight`` stones: a row on the ground and the rest on top of it, none quite square to the
    next; the rings of the top ones show. ``at`` (x, n, up) the stack's middle on the ground; ``yaw`` the row's
    direction (radians). It stands ``2 * size[2]`` high: beside a floor, or low enough to step past."""
    at = np.asarray(at, float)
    d = np.array([math.cos(yaw), math.sin(yaw), 0.0])
    low = (count + 1) // 2
    tops = []
    for i in range(low):
        p = at + d * (i - (low - 1) / 2) * (size[0] + 7.0) + np.array([rng.uniform(-5, 5), rng.uniform(-5, 5), 0.0])
        tops.append(counterweight(mb, rng, p, size=size, yaw=yaw + rng.normal(0, 0.06), ring=i >= count - low, piece=piece))
    for i in range(count - low):
        p = at + d * (i - (count - low - 1) / 2) * (size[0] + 7.0) + UP * size[2] + np.array([rng.uniform(-9, 9), rng.uniform(-7, 7), 0.0])
        tops.append(counterweight(mb, rng, p, size=size, yaw=yaw + rng.normal(0, 0.1), ring=True, piece=piece))
    return tops


def plank_jetty(mb, rng, a, b, half_width, z, *, plank=66.0, thick=26.0, gap=5.0, kerb=(34.0, 30.0), struts=(), root=60.0, piece=0):
    """A plank jetty out over a drop (the lift's; the Gale Walk's plank walks are the same carpentry): grey boards laid
    ACROSS two stringers, each its own grey and its own length at the edges, one in seven a newer, paler patch, a low
    toe timber along each edge, and under it joists and raking struts back to the rock.

    From plan point ``a`` (its root, on the rock) to ``b`` (its end, in the air), ``half_width`` either side (the plan's
    ribbon), its deck's top at ``z``. ``kerb`` (width, height) of the toe timbers (keep them low: a walker stands behind
    the near one), or None; ``struts`` [(share along a -> b, (x, n, up))]: a pair of struts from under the deck at that
    share down to that point on the cliff (give ``Face.at``); ``root`` how far the boards run back onto the rock.
    Returns {'along', 'across' (unit vectors), 'at': (share, across) -> the point on the deck}."""
    a, b = np.asarray(a, float)[:2], np.asarray(b, float)[:2]
    L = float(np.linalg.norm(b - a))
    al = np.array([(b[0] - a[0]) / L, (b[1] - a[1]) / L, 0.0])
    ac = np.array([al[1], -al[0], 0.0])                          # to the right of a -> b
    o = np.array([a[0], a[1], z])
    w = mb("wood", piece)
    s = -root
    P0, Ln, Cl = [], [], []
    while s < L - plank * 0.3:
        over = rng.uniform(4.0, 30.0, 2)                         # the boards' ends are uneven
        ln = 2 * half_width + over.sum()
        c = B.pick(rng, GREY_TIMBER, 1, 0.07)[0] * rng.uniform(0.9, 1.05)
        if rng.uniform() < 0.14:
            c = B.pick(rng, POLE, 1, 0.05)[0]                    # a newer board
        P0.append(o + al * (s + plank / 2) - ac * (half_width + over[0]) - UP * thick / 2)
        Ln.append(ln)
        Cl.append(c)
        s += plank + gap
    B.planks(w, np.array(P0), ac, al, np.array(Ln), plank, thick, np.array(Cl), rng=rng)
    dark = B.pick(rng, GREY_TIMBER, 1, 0.04)[0] * 0.66
    for sg in (-0.62, 0.62):                                     # the stringers, and the joists across them
        timber(w, [o + ac * sg * half_width - al * root - UP * (thick + 26), o + ac * sg * half_width + al * (L + 6) - UP * (thick + 26)], 40.0, 52.0, dark, rng=rng)
    for f in np.arange(0.12, 1.0, 0.22):
        timber(w, [o + al * L * f - ac * (half_width + 16) - UP * (thick + 66), o + al * L * f + ac * (half_width + 16) - UP * (thick + 66)], 34.0, 30.0, dark * 0.95, rng=rng)
    if kerb:
        for sg in (-1, 1):
            timber(w, [o + ac * sg * (half_width - kerb[0] * 0.2) - al * 10 + UP * kerb[1] / 2, o + ac * sg * (half_width - kerb[0] * 0.2) + al * (L - 4) + UP * kerb[1] / 2],
                   kerb[0], kerb[1], B.pick(rng, GREY_TIMBER, 1, 0.05)[0] * 0.9, rng=rng)
    for (f, foot) in struts:
        foot = np.asarray(foot, float)
        for sg in (-0.62, 0.62):
            top = o + al * L * f + ac * sg * half_width - UP * (thick + 50)
            timber(w, [top, foot + ac * sg * half_width * 0.8], 30.0, 34.0, dark * rng.uniform(0.9, 1.1), up=al, rng=rng)

    def at(f, across=0.0, up=0.0):
        return o + al * L * f + ac * across + UP * up
    return {"along": al, "across": ac, "at": at, "length": L}


def rope_rail(mb, rng, pts, *, height=300.0, spacing=170.0, ropes=(0.56, 0.96), post=(13.0, 9.0), sag=0.05, piece=0):
    """A rope rail (STYLE.md, *The Gale Walk's kit*: a rope rail on the drop side only): light posts ``height`` tall every
    ``spacing`` along ``pts`` [(x, n, up)] (their feet), pale rope from post to post at the shares ``ropes`` of their
    height, hanging a little. A rail on the camera's side of a walk stands in front of whoever walks it: give it a
    ``piece``, or build it on the far side only."""
    p = np.asarray(pts, float)
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    k = max(2, int(round(arc[-1] / spacing)) + 1)
    ss = np.linspace(0, arc[-1], k)
    feet = np.stack([np.interp(ss, arc, p[:, i]) for i in range(3)], -1)
    tops = []
    for f in feet:
        lean = np.array([rng.normal(0, 0.02), rng.normal(0, 0.02), 0.0]) * height
        B.tube(mb("wood", piece), [f - UP * 24, f + UP * height * 0.5 + lean * 0.5, f + UP * height + lean], [post[0], (post[0] + post[1]) / 2, post[1]],
               B.pick(rng, POLE, 1, 0.06)[0] * 0.9, sides=6, rng=rng)
        tops.append(f + lean)
    for share in ropes:
        for i in range(k - 1):
            q0, q1 = tops[i] + UP * height * share - (tops[i] - feet[i]) * (1 - share), tops[i + 1] + UP * height * share - (tops[i + 1] - feet[i + 1]) * (1 - share)
            t = np.linspace(0, 1, 7)
            P = q0 + (q1 - q0) * t[:, None] - UP * (sag * np.linalg.norm(q1 - q0) * 4 * t * (1 - t))[:, None]
            B.tube(mb("rope", piece), P, 4.4, PALE_ROPE * rng.uniform(0.9, 1.02), sides=4, cap=False, rng=rng)
        for i in range(k):
            m = feet[i] + UP * height * share + (tops[i] - feet[i]) * share
            B.tube(mb("rope", piece), [m - UP * 7, m + UP * 7], post[1] + 5.5, PALE_ROPE * 0.82, sides=7, cap=False)
    return feet


def gantry(mb, rng, foot, *, height=900.0, reach=330.0, heading=(-1.0, 0.0), piece=0):
    """The lift's gantry (the Lift Landing): a mast of pegged pine at a jetty's end, a jib lashed across its head reaching
    out over the drop, a brace under the jib, a stay back to the deck, and at the jib's tip the wooden sheave the lift's
    rope turns down over. ``foot`` (x, n, up); ``height`` the mast's; ``reach`` how far the jib's tip stands out along the
    plan direction ``heading``. It stands in front of whoever walks the jetty behind it: give it a ``piece``.
    Returns {'head': the sheave (where the rope turns down), 'top': the mast's top, 'tip': the jib's tip}."""
    foot = np.asarray(foot, float)
    hd = unit(np.array([heading[0], heading[1], 0.0]))
    sd = np.cross(UP, hd)
    w = mb("wood", piece)
    pine = B.pick(rng, POLE, 4, 0.05)
    top = foot + UP * height + hd * height * 0.03
    B.tube(w, [foot - UP * 60, foot + UP * height * 0.5 + hd * height * 0.01, top], [30.0, 26.0, 21.0], np.linspace(0.8, 1.02, 3)[:, None] * pine[0], sides=9, rng=rng)
    j0 = top - UP * 46 - hd * reach * 0.34
    tip = top - UP * 30 + hd * reach + UP * reach * 0.1
    B.tube(w, [j0, top - UP * 40, tip], [15.0, 17.0, 13.0], pine[1] * 0.95, sides=8, rng=rng)
    B.tube(w, [foot + UP * height * 0.56, top - UP * 40 + hd * reach * 0.62 + UP * reach * 0.05], 11.0, pine[2] * 0.9, sides=6, rng=rng)
    B.tube(mb("rope", piece), [top - UP * 62, top - UP * 22], 27.0, PALE_ROPE * 0.82, sides=9, cap=False)
    B.tube(mb("rope", piece), [foot + UP * height * 0.53, foot + UP * height * 0.59], 32.0, PALE_ROPE * 0.8, sides=9, cap=False)
    head = tip - UP * 58
    th = np.linspace(0, 2 * math.pi, 15)                         # the sheave: a wooden wheel in an iron strap
    B.tube(w, head + np.cos(th)[:, None] * hd * 30 + np.sin(th)[:, None] * UP * 30, 9.0, B.pick(rng, GREY_TIMBER, 1, 0.04)[0] * 0.8, sides=5, cap=False,
           rng=rng, squash=1.6)
    B.tube(mb("metal", piece), [tip - UP * 6, head + sd * 13, head - UP * 4], 4.5, B.hexc(IRON[0]) * 1.2, sides=4, rng=rng)
    B.tube(mb("metal", piece), [tip - UP * 6, head - sd * 13, head - UP * 4], 4.5, B.hexc(IRON[0]) * 1.2, sides=4, rng=rng)
    return {"head": head, "top": top, "tip": tip}


def lift_basket(mb, rng, at, hang, *, r=178.0, h=250.0, rag=True, piece=0):
    """The lift's basket (the only way up the Heights): a great round basket of woven withies, a stout rim hoop, a plank
    floor, four bridle ropes from the rim up to an iron ring at ``hang`` (x, n, up), and a strip of Burmecian blue tied
    to its rim. ``at`` (x, n, up) the middle of its floor; ``r`` its radius at the rim; ``h`` its depth. Seen from above
    it is a ring with a dark inside: the floor is drawn darker than the weave. Returns the middle of its underside."""
    at, hang = np.asarray(at, float), np.asarray(hang, float)
    rows = 11
    prof = [(r * (0.8 + 0.2 * (i / (rows - 1)) ** 0.7), h * i / (rows - 1)) for i in range(rows)]
    c = B.pick(rng, WICKER, 1, 0.05)[0]
    B.lathe(mb("rope", piece), prof, tuple(at), np.array([c * (0.8 + 0.3 * (i % 2)) for i in range(rows)]), segs=20, wobble=0.02, seed=int(rng.integers(999)))
    B.lathe(mb("rope", piece), [(r * 0.97 - 6.0, h * 0.98), (r * 0.8 - 5.0, 6.0)], tuple(at), c * 0.5, segs=20)                        # its inside, in its own shade
    th = np.linspace(0, 2 * math.pi, 21)[:-1]
    disc = np.vstack([[at + UP * 6.0], np.stack([at[0] + np.cos(th) * r * 0.8, at[1] + np.sin(th) * r * 0.8, np.full(20, at[2] + 6.0)], -1)])
    mb("wood", piece).add(disc, B.pick(rng, GREY_TIMBER, 1, 0.04)[0] * 0.62, tris=[(0, 1 + k, 1 + (k + 1) % 20) for k in range(20)])
    th = np.linspace(0, 2 * math.pi, 25)
    B.tube(mb("rope", piece), np.stack([at[0] + np.cos(th) * r, at[1] + np.sin(th) * r, np.full(25, at[2] + h)], -1), 13.0, c * 1.12, sides=6, cap=False, rng=rng)
    for k in range(4):
        a_ = 0.5 + k * math.pi / 2
        p = at + np.array([math.cos(a_) * r, math.sin(a_) * r, h])
        B.tube(mb("rope", piece), [p, p * 0.35 + hang * 0.65 - UP * 30 * 0.35, hang], 5.4, PALE_ROPE * rng.uniform(0.9, 1.02), sides=4, cap=False, rng=rng)
    th = np.linspace(0, 2 * math.pi, 13)
    B.tube(mb("metal", piece), hang + np.cos(th)[:, None] * np.array([1.0, 0.0, 0.0]) * 20 + np.sin(th)[:, None] * UP * 20, 5.0, B.hexc(IRON[0]) * 1.2, sides=4, cap=False)
    if rag:
        blue_rag(mb, rng, at + np.array([math.cos(2.4) * r, math.sin(2.4) * r, h + 6.0]), length=150.0, width=30.0, piece=piece)
    return at - UP * 4.0


def drop_rope(mb, rng, top, length, *, r=6.5, wind=WIND, bow=0.035, gone=0.85, air=None, piece=0):
    """A rope dropping straight down into the depths until it is too thin to see (the lift's rope, below its basket).
    From ``top`` (x, n, up) down ``length``: plumb but for a slow bow downwind (``bow`` of its length at the bottom), its
    thickness and its colour both going: by ``gone`` of its length it is a hair of the air's own colour (``air``, default
    half-way from far rock's to the Mist's body), and then nothing. Hang it where the camera sees it against the Mist."""
    top = np.asarray(top, float)
    t = np.linspace(0, 1, 34)
    wv = unit(np.asarray(wind, float))
    P = top - UP * (length * t)[:, None] + wv * (bow * length * t ** 2)[:, None]
    f = np.clip(t / gone, 0, 1)
    rad = r * (1 - f) ** 0.9 + 0.35
    airc = lerp(FAR_AIR, col("mist"), 0.5) if air is None else np.asarray(air, float)
    C = lerp(PALE_ROPE, airc, smooth(f * 1.15)[:, None])
    B.tube(mb("rope", piece), P, rad, C, sides=5, cap=False, rng=rng)
    return P


def _bell_mark(x, y):
    """A bell's outline as a mask: ``x`` -1..1 across, ``y`` 0 (the lip) .. 1 (the crown's top)."""
    half = np.interp(y, [0.0, 0.05, 0.3, 0.62, 0.8, 0.9, 1.0], [0.98, 0.9, 0.62, 0.5, 0.36, 0.14, 0.1])
    body = (np.abs(x) < half) & (y >= 0) & (y <= 0.9)
    loop = (np.hypot(x, (y - 0.93) * 2.2) < 0.2) & (np.hypot(x, (y - 0.93) * 2.2) > 0.09)
    clap = np.hypot(x, (y + 0.1) * 1.6) < 0.16
    return body | loop | clap


def banner(mb, rng, top, width, length, *, face=(0.0, -1.0), wind=WIND, swing=7.0, folds=3, colours=BLEACHED, ghost=None, ghost_amount=0.42,
           mark="bell", tails=True, cords=None, piece=0):
    """A long Burmecian banner hung flat on a wall, or from a pole (``cords=``): a batten at its head and a lighter one in
    its foot to weight it, the cloth in long folds between them, its foot swung a little downwind. (FLAT ON A WALL THAT
    LOOKS SOUTH IT IS GREY: the campaign's sun rakes along such a wall. The Lift Landing hangs it from a pole that
    stands out of the wall, ``face`` to the south-west, and gives ``cords`` two points on the pole.) BLEACHED almost white by the sun by default, a
    GHOST of its blue left in the folds' hollows (where the sun does not reach) and a faint printed bell (or raindrop)
    on it; ``ghost_amount`` 1 with ``colours=BLUE_CLOTH`` is a new one.

    ``top`` (x, n, up) the middle of its head, standing off the wall; ``width``, ``length``; ``face`` the plan direction
    it faces (the wall's); ``swing`` degrees its foot is carried downwind along the wall; ``folds`` how many pleats;
    ``mark`` 'bell', 'drop' or None; ``tails`` cuts its foot in a swallowtail; ``cords`` [(x, n, up), ...] pegs its head
    is slung from (default: two short cords up to the wall). The Lift Landing's winch bay."""
    top = np.asarray(top, float)
    out = unit(np.array([face[0], face[1], 0.0]))
    right = np.cross(UP, out)                                     # to the viewer's right when facing the banner
    wv = np.asarray(wind, float)
    lean = float(np.sign(wv @ right) or 1.0) * math.tan(math.radians(swing))
    nu, nv = 25, 56
    U, V = np.meshgrid(np.linspace(-1, 1, nu), np.linspace(0, 1, nv))
    ph = rng.uniform(0, 6)
    pleat = np.sin(U * math.pi * folds * 0.5 + ph + 1.2 * V) * (0.25 + 0.75 * np.sin(math.pi * np.clip(V * 1.1, 0, 1)) ** 0.6)
    foot = 1.0 - (0.16 * np.abs(U) ** 1.0 if not tails else 0.16 * (1 - np.abs(U)))        # a swallowtail's notch, or a plain foot
    Vv = V * np.where(tails, foot, 1.0)
    P = (top + right * (U * width / 2 + lean * length * Vv ** 1.4)[..., None] - UP * (length * Vv)[..., None]
         + out * (width * 0.055 * pleat + 4.0 + width * 0.05 * np.sin(V * 5.0 + ph) * V)[..., None])
    pale = B.pick(rng, list(colours), 1, 0.03)[0]
    gh = lerp(B.hexc(BLUE_CLOTH[0]), B.hexc("#8fa6bf"), 0.45) if ghost is None else np.asarray(ghost, float)
    hollow = np.clip(-pleat * 1.3, 0, 1) * (0.55 + 0.45 * B.fbm(U * 3.0 + 7, V * 9.0, 2, 17))
    C = lerp(pale, gh, (ghost_amount * hollow)[..., None])
    C = C * (0.94 + 0.1 * B.fbm(U * 5.0, V * 14.0 + 3, 3, 9))[..., None]
    C = lerp(C, gh * 0.9, (0.3 * ghost_amount * ((np.abs(U) > 0.86) | (V < 0.035) | (V > 0.965)))[..., None])          # its border kept a little colour
    if mark:
        wl = width / length
        mx, my = U / 0.5, (0.34 + 0.3 * wl - V) / (0.6 * wl)             # the mark: half the banner's width, a third of the way down
        m = _bell_mark(mx, my) if mark == "bell" else (np.hypot(mx, (my - 0.4) * 1.3) < 0.5)
        C = lerp(C, gh * 0.82, (0.42 * m)[..., None])
    stain = np.clip((B.fbm(U * 2.0 + 3, V * 6.0, 3, 31) - 0.55) * 4, 0, 1) * V                # rain marks, toward its foot
    C = C * (1 - 0.1 * stain)[..., None]
    quad_grid(mb("cloth", piece), P, C)
    pc = B.pick(rng, POLE, 1, 0.05)[0] * 0.86
    B.tube(mb("wood", piece), [P[0, 0] - right * 18 + out * 3, P[0, -1] + right * 18 + out * 3], 9.0, pc, sides=6, rng=rng)
    kf = int(0.8 * (nv - 1)) if tails else nv - 1
    B.tube(mb("wood", piece), [P[kf, 0] - right * 6 + out * 3, P[kf, -1] + right * 6 + out * 3], 6.5, pc * 0.92, sides=6, rng=rng)
    pegs = cords or [P[0, 0] - right * 6 + UP * width * 0.34 - out * 14.0, P[0, -1] + right * 6 + UP * width * 0.34 - out * 14.0]
    for q, e in zip(pegs, (P[0, 0] - right * 10, P[0, -1] + right * 10)):
        B.tube(mb("rope", piece), [np.asarray(q, float), e + out * 3], 3.6, PALE_ROPE * 0.9, sides=4, cap=False)
    return P


def rock_bay(mb, rng, centre, out, width, height, depth, *, jamb=96.0, lintel=124.0, proud=22.0, back=44.0, carve=True, floor=None, piece=0):
    """A bay cut into a cliff and framed in the monks' stone: jambs of squared blocks, each a little out of true, a
    one-piece lintel with their worn row of hooded figures, a worn sill; behind the frame the living rock, cut square:
    two sides, a back, a ceiling, a floor. Old, plain and square (STYLE.md, *Two ages of stone*), beside which a
    Burmecian keel arch reads as the newer work. The cliff must leave the opening free (``cliff(keep=)``).

    ``centre`` (x, n, up) the middle of the sill on the cliff's face; ``out`` the plan direction it faces; ``width`` x
    ``height`` the opening; ``depth`` how far it runs in; ``proud`` how far the frame stands out of the face and ``back`` how
    far its stones run back into the rock (a cliff's relief moves its face in and out: give enough that no gap shows
    behind the frame); ``floor`` a colour for its floor (default dark damp rock).
    This camera looks DOWN into a bay: of a thing ``d`` inside it and ``h`` high the camera sees what lies below
    ``height - 1.1 * d`` (pitch 48), so keep what it holds near the mouth, or make the opening tall.
    Returns {'o', 'right', 'out', 'inn', 'at': (across, deep, up) -> the point inside it}."""
    o = np.asarray(centre, float)
    ou = unit(np.array([out[0], out[1], 0.0]))
    right = np.cross(UP, ou)
    inn = -ou
    Rm = np.stack([right, ou, UP], -1)

    def at(across, deep, up=0.0):
        return o + right * across + inn * deep + UP * up
    hw = width / 2
    rk = mb("rock", piece)
    beds = [B.hexc(c) for c in LIME_BEDS]
    dk = B.hexc("#55545c")
    fl = B.hexc("#5d5a58") if floor is None else np.asarray(floor, float)
    e = 30.0                                                     # the cut runs this far out under the frame, so no seam shows
    rk.add([at(-hw, -e), at(hw, -e), at(hw, depth), at(-hw, depth)], fl, quads=[(0, 1, 2, 3)], smooth=False)
    rk.add([at(-hw, -e, height), at(-hw, depth, height), at(hw, depth, height), at(hw, -e, height)], dk * 0.7, quads=[(0, 1, 2, 3)], smooth=False)
    rk.add([at(-hw, depth), at(hw, depth), at(hw, depth, height), at(-hw, depth, height)], np.array([beds[3], beds[3], dk, dk]) * 0.74, quads=[(0, 1, 2, 3)], smooth=False)
    for sg in (-1, 1):
        v = [at(sg * hw, -e), at(sg * hw, depth), at(sg * hw, depth, height), at(sg * hw, -e, height)]
        rk.add(v, np.array([beds[1], beds[4], dk, beds[2]]) * 0.82, quads=[(0, 1, 2, 3) if sg < 0 else (3, 2, 1, 0)], smooth=False)
    m = mb("dressed", piece)
    for sg in (-1, 1):                                           # the jambs: squared blocks, none quite true
        z = -14.0
        while z < height - 20.0:
            hh = min(rng.uniform(96, 150), height + 6.0 - z)
            c = B.pick(rng, MONK_STONE, 1, 0.06)[0]
            A.box(m, at(sg * (hw + jamb / 2 - 4.0) + rng.uniform(-4, 4), (back - proud) / 2, z + hh / 2), (jamb + rng.uniform(-6, 6), proud + back, hh - 3.0), c, R=Rm)
            z += hh
    lc = B.pick(rng, MONK_STONE, 1, 0.04)[0] * 1.03                # the lintel: one great stone
    A.box(m, at(0.0, (back - proud) / 2 - 5.0, height + lintel / 2), (width + 2 * jamb + 36.0, proud + back + 10.0, lintel), lc, R=Rm)
    if carve:
        k = max(3, int(width / (lintel * 0.7)))
        for j in range(k):
            fo = at((j + 0.5) / k * width - hw, -(proud + 10.0), height + lintel * 0.12)
            _hooded(m, fo, right, UP, ou, lintel * 0.5, lintel * 0.76, lc * 1.05)
    A.box(m, at(0.0, (back - proud) / 2 - 12.0, -7.0), (width + 2 * jamb + 20.0, proud + back + 24.0, 22.0), B.pick(rng, MONK_STONE, 1, 0.05)[0] * 0.95, R=Rm)     # the sill
    return {"o": o, "right": right, "out": ou, "inn": inn, "at": at}


def rope_drum(mb, rng, centre, axis, *, r=120.0, length=280.0, fill=0.8, stand=True, ground=None, piece=0):
    """A great drum the lift's rope is kept on (the winch bay's): a timber barrel between two round cheeks, wound with
    pale rope in turns side by side and layer on layer (``fill`` 0..1 of the way out to the cheeks' rim), on a low
    trestle. ``centre`` (x, n, up) its axle's middle; ``axis`` the plan direction the axle runs; ``ground`` the height
    its trestle stands on (default ``centre``'s height less 1.45 r). Returns the rope's top."""
    c = np.asarray(centre, float)
    ax = unit(np.array([axis[0], axis[1], 0.0]))
    sd = np.cross(UP, ax)
    w = mb("wood", piece)
    grey = B.pick(rng, GREY_TIMBER, 3, 0.05)
    th = np.linspace(0, 2 * math.pi, 21)
    ring = np.cos(th)[:, None] * sd + np.sin(th)[:, None] * UP
    B.tube(w, [c - ax * length / 2, c + ax * length / 2], r * 0.5, grey[0] * 0.8, sides=12, rng=rng)
    for sg in (-1, 1):                                            # the cheeks: a disc each end
        p = c + ax * sg * length / 2
        v = np.vstack([[p], p + ring[:-1] * r * 1.28])
        w.add(v, grey[1] * 0.9, tris=[(0, 1 + k, 1 + (k + 1) % 20) for k in range(20)])
        B.tube(w, p + ring * r * 1.28, 9.0, grey[2] * 0.8, sides=5, cap=False, rng=rng)
    rr = r * (0.5 + 0.78 * fill)
    k = max(3, int((length - 16.0) / 17.0))
    for i in range(k):
        p = c + ax * (-length / 2 + 12.0 + (i + 0.5) * (length - 24.0) / k)
        B.tube(mb("rope", piece), p + ring * rr * rng.uniform(0.97, 1.02), 9.2, PALE_ROPE * rng.uniform(0.88, 1.04), sides=5, cap=False, rng=rng)
    B.tube(mb("rope", piece), [c - ax * (length / 2 - 12), c + ax * (length / 2 - 12)], rr - 6.0, PALE_ROPE * 0.7, sides=12, cap=False)
    B.tube(w, [c - ax * (length / 2 + 40), c + ax * (length / 2 + 40)], 15.0, grey[0] * 0.7, sides=7, rng=rng)                 # its axle
    if stand:
        g = c[2] - 1.45 * r if ground is None else ground
        for sg in (-1, 1):
            p = c + ax * sg * (length / 2 + 26)
            for s2 in (-1, 1):
                timber(w, [np.array([p[0], p[1], g]) + sd * s2 * r * 0.8, p + UP * 10], 26.0, 30.0, B.pick(rng, POLE, 1, 0.05)[0] * 0.8, up=ax, rng=rng)
    return c + UP * rr


def tile_roof(mb, rng, a, b, ridge, eave, run, *, scale=46.0, over=26.0, colours=None, piece=0, mat="tile"):
    """A lean-to roof in the Burmecians' fish-scale tile (slate-teal courses, each tile's tip rounded: ``tile_cap``'s
    tiles on a plane). Its head runs from plan point ``a`` to ``b`` at height ``ridge`` and it slopes down to the RIGHT of
    a -> b, ``run`` across in plan, to height ``eave``; ``over`` how far its lowest course hangs past that. From above (the
    high camera) a roof is the building. Returns its two eave corners."""
    a3, b3 = plan3(a, ridge), plan3(b, ridge)
    L = float(np.linalg.norm(b3 - a3))
    al = (b3 - a3) / L
    dn_plan = np.array([al[1], -al[0], 0.0])
    slope = unit(dn_plan * run - UP * (ridge - eave))
    nrm = unit(np.cross(slope, al)) * -1.0
    if nrm[2] < 0:
        nrm = -nrm
    span = math.hypot(run, ridge - eave) + over
    tc = col("bur_tile")
    mb(mat, piece).add([a3 + nrm * -2.0, b3 + nrm * -2.0, b3 + slope * span + nrm * -2.0, a3 + slope * span + nrm * -2.0], tc * 0.45, quads=[(0, 1, 2, 3)], smooth=False)
    pal = colours or [PAL["bur_tile"], "#3a6875", "#467885", "#356470", "#4d7f88"]
    s, row = span - scale * 0.9, 0
    while s > -scale * 0.4:
        k = max(2, int(L / (scale * 0.82)))
        t = (np.arange(k) + 0.5 * (row % 2) + 0.25) * L / k
        base = a3[None, :] + al[None, :] * np.clip(t, 4.0, L - 4.0)[:, None] + slope[None, :] * max(s, 0.0) + nrm[None, :] * (3.0 + 0.6 * row % 2)
        _scales(mb(mat, piece), base, slope, nrm, scale * 1.05, min(scale * 0.86, L / k * 1.12), B.pick(rng, pal, k, 0.08))
        s -= scale * 0.5
        row += 1
    B.tube(mb("dressed", piece), [a3 + nrm * 6.0, b3 + nrm * 6.0], 13.0, col("bur_stone") * 1.02, sides=6)      # the head's capping
    return a3 + slope * span, b3 + slope * span


def mat_puddle(name="puddle", mirror=0.2, rough=0.35, glow=0.0):
    """A puddle's water, seen from above: its vertex colour (``pool_sheet`` paints it: shallow to deep, a glint on the edge
    toward the sun) LIT like the stone round it, with ``mirror`` of it a mirror (the sky's colour, and whatever stands
    over it). So a puddle in the wheel's shadow or a cloud's is darker than one in the sun. ``glow`` 0..1 lets that
    share of it shine by itself; leave it 0. Not in ``materials()``: a scene that lays puddles adds it
    (``MATS['puddle'] = K.mat_puddle()``). The Lift Landing.
    (WHAT WENT WRONG FIRST: in 'water', deep still water, a puddle on pale flags was a slab of blue slate; then this
    material only glowed, one flat colour as bright in a shadow as out of it, and that was a slab of paler slate.)"""
    m, nt, out = B._mat(name)
    L = nt.links.new
    colr = B._n(nt, "ShaderNodeAttribute", attribute_name="Col")
    b = B._principled(nt, rough, 0.5)
    L(colr.outputs["Color"], b.inputs["Base Color"])
    mr = B._principled(nt, 0.04, 0.5)
    B._inp(mr, "Metallic", 1.0)
    B._inp(mr, "Base Color", (1.0, 1.0, 1.0, 1.0))
    mx = B._n(nt, "ShaderNodeMixShader")
    mx.inputs[0].default_value = mirror
    L(b.outputs["BSDF"], mx.inputs[1]); L(mr.outputs["BSDF"], mx.inputs[2])
    last = mx.outputs["Shader"]
    if glow > 0:
        e = nt.nodes.new("ShaderNodeEmission")
        L(colr.outputs["Color"], e.inputs["Color"])
        e.inputs["Strength"].default_value = LIGHT
        m2 = B._n(nt, "ShaderNodeMixShader")
        m2.inputs[0].default_value = glow
        L(last, m2.inputs[1]); L(e.outputs["Emission"], m2.inputs[2])
        last = m2.outputs["Shader"]
    L(last, out.inputs["Surface"])
    return m


def _vapour_lump(mb, mat, centre, radii, yaw, colour, seed, *, lump=0.3, rings=14, segs=22):
    """One soft lump of vapour for the wisp materials ('mist_wisp', 'mist_thin': no edge): an ellipsoid ``radii`` (along,
    across, up) turned ``yaw`` about the vertical, heaved by slow noise. ``colour`` one colour, or a function of its
    points and outward normals (each (..., 3)) that gives their colours. ``mist_wisps`` lays round ones of one colour;
    this one can be drawn out along the wind and painted."""
    th = np.linspace(0, math.pi, rings + 1)[:, None]
    ph = np.linspace(0, 2 * math.pi, segs + 1)[None, :]
    # the grid's two poles are its ENDS along the lump's length, never its top: at a pole the faces are slivers and their
    # normals poor, and this material is clear where its normal turns from the camera: a pole on top was a pinhole
    D = np.stack([np.cos(th) * np.ones_like(ph), np.sin(th) * np.cos(ph), np.sin(th) * np.sin(ph)], -1)
    bump = B.fbm(D[..., 0] * 1.6 + seed, D[..., 1] * 1.6 + 2.7 * D[..., 2], 3, seed + 3) - 0.5
    bump[:, -1] = bump[:, 0]
    rad = np.asarray(radii, float)
    c, s_ = math.cos(yaw), math.sin(yaw)

    def turn(V):
        return np.stack([V[..., 0] * c - V[..., 1] * s_, V[..., 0] * s_ + V[..., 1] * c, V[..., 2]], -1)
    P = np.asarray(centre, float) + turn(D * (1 + 2 * lump * bump)[..., None] * rad)
    C = colour(P, unit(turn(D / rad))) if callable(colour) else np.broadcast_to(np.asarray(colour, float), P.shape)
    quad_grid(mb(mat, 0), P, C)


def mist_tower(mb, rng, foot, top, r, *, wind=WIND, eye=None, bow=0.5, taper=0.4, core=8, flank=12, small=16, wisps=3, veil=3,
               haze=4, sun=SUN, body=0.15, crest=0.3, lee=0.03, value=1.0):
    """A TOWER OF VAPOUR standing out of the Mist (STYLE.md, *The Mist*: "a few towers of vapour"). The Lift Landing.
    It has NO SURFACE: it is all lumps of the edge-less vapour material ('mist_wisp': a lump glows where the camera
    looks into its middle and thins to nothing at its outline), so nothing in it has an outline and no two of its
    billows meet in a line. From ``foot`` up to ``top`` (x, n, up; put the foot up-wind of the top, at the height of the
    Mist's swells): ``core`` big lumps up a leaning axis, ``r`` their radius at the foot and ``taper`` of it at the
    head, bowed ``bow`` radii up-wind in between (a plume rises, then is carried over); ``flank`` middling lumps on
    their sides and ``small`` little ones on those (billows of three sizes that run into each other, the small riding
    the big ones' flanks), on the side ``eye`` (x, n, up: the camera) sees; ``wisps`` long thin ones drawn off the head
    downwind, each longer, thinner and paler (the head is torn, not a dome); ``veil`` broad flat ones of the sea's own
    colour round the foot (it goes into the swells with no ring); ``haze`` plain ones a third wider than the column, up
    it, in the ``body`` tone and BEHIND it as ``eye`` sees it (between two lumps the sea shows, and where the sea is in
    a trough that is a dark notch, a crease 35 levels deep: with these the gap shows the column's own soft body.
    Round the axis itself they stood in front of the billows and hid them: the tower was a faint smear).

    ALL ITS FORM IS PAINTED, as ``mist_sea``'s is (give it the same ``sun`` and ``value``): a lump is ``body`` toward
    ``mist_top``, its top and its side toward the sun ``crest`` toward it (each billow a little more or less: no two
    the same light), its underside and lee ``lee`` less than ``body``; the tower's lowest third goes to the sea's own colour. KEEP THOSE CLOSE: this campaign's grade is steep
    where the Mist's values lie and about trebles them (``crest`` 0.3 is about 28 levels over the sea's body in the
    picture, ``body`` 0.1 about 9), and a billow's lee is a crease: with ``body`` 0.1 and the lee at the sea's own
    colour the creases were 36 levels under the tower's median.
    A sight line through it crosses many lumps and the renderer follows only eight clear surfaces by default (a lump
    is two; past that the line comes out dark): a scene that stands one raises that (``scene.cycles.
    transparent_max_bounces``, 32).

    WHAT WENT WRONG FIRST (the review of the Lift Landing). Eight round lumps of the Mist's opaque material piled on
    one another, each with its own closed outline and a dark crease under it: a heap of snowballs, and STYLE.md's law
    is a cloud sea, never snow. Then ONE heaving opaque column with billows painted on it: its creases were thin
    lines on a smooth pale sheet, a glacier, and it had an edge. Vapour has no edge. Returns [(centre, radius)] of its
    core lumps, foot first."""
    a, b = np.asarray(foot, float), np.asarray(top, float)
    wh = unit(np.array([wind[0], wind[1], 0.0]))
    side = np.cross(UP, wh)
    sd = unit(np.asarray(sun, float))
    yaw = math.atan2(wh[1], wh[0])
    see = None if eye is None else unit(np.asarray(eye, float) - (a + b) / 2)

    def axis(s):
        return a + (b - a) * s + wh * (bow * r) * (s ** 2.4 - s)

    def rad(s):
        return r * (taper + (1 - taper) * (1 - s) ** 0.75)

    def paint(s0, hi=1.0):
        k = float(smooth(np.clip((s0 - 0.06) / 0.3, 0, 1)))

        def f(P, nrm):
            lt = np.clip(0.55 * nrm[..., 2] - 0.65 * (nrm @ sd), -1, 1)
            t = body + (crest * hi - body) * smooth(np.clip(lt, 0, 1)) - lee * smooth(np.clip(-lt, 0, 1))
            t = (t * k)[..., None]
            return np.where(t < 0, lerp(col("mist"), col("mist_deep"), -t), lerp(col("mist"), col("mist_top"), t)) * value
        return f

    def out_of(c, rk):                                        # a direction off a lump, on the side the camera sees, not downward
        for _ in range(40):
            d = unit(rng.normal(0, 1, 3))
            if d[2] > -0.25 and (see is None or d @ see > -0.4):
                return d
        return UP
    cores = []
    for s0 in np.linspace(0.04, 0.9, core):
        rk = rad(s0) * rng.uniform(0.95, 1.2)
        c = axis(s0) + (side * rng.normal(0, 0.15) + wh * rng.normal(0, 0.15)) * rk
        _vapour_lump(mb, "mist_wisp", c, (rk * rng.uniform(1.0, 1.25), rk * rng.uniform(0.9, 1.1), rk * rng.uniform(0.75, 0.95)),
                     yaw + rng.uniform(-0.5, 0.5), paint(s0), int(rng.integers(999)), lump=0.22)
        cores.append((c, rk, float(s0)))
    mids = []
    for _ in range(flank):
        c0, rk, s0 = cores[int(rng.integers(1, len(cores)))]
        fr = rk * rng.uniform(0.38, 0.62)
        c = c0 + out_of(c0, rk) * rk * rng.uniform(0.7, 1.0)
        _vapour_lump(mb, "mist_wisp", c, (fr * rng.uniform(1.0, 1.3), fr, fr * rng.uniform(0.75, 0.95)), yaw + rng.uniform(-0.6, 0.6),
                     paint(s0, rng.uniform(0.78, 1.05)), int(rng.integers(999)), lump=0.25)
        mids.append((c, fr, s0))
    for _ in range(small if mids else 0):
        c0, fr, s0 = mids[int(rng.integers(len(mids)))]
        sr = fr * rng.uniform(0.35, 0.6)
        c = c0 + out_of(c0, fr) * fr * rng.uniform(0.7, 1.0)
        _vapour_lump(mb, "mist_wisp", c, (sr * rng.uniform(1.0, 1.4), sr, sr * rng.uniform(0.75, 0.95)), yaw + rng.uniform(-0.6, 0.6),
                     paint(s0, rng.uniform(0.78, 1.05)), int(rng.integers(999)), lump=0.25, rings=10, segs=16)
    hr = rad(1.0)
    for k in range(wisps):                                    # the head, torn: drawn off downwind
        c = axis(0.95) + wh * hr * (1.1 + 1.9 * k) + side * hr * (0.9 * (k - (wisps - 1) / 2) + rng.uniform(-0.2, 0.2)) + UP * hr * (0.2 - 0.1 * k)
        _vapour_lump(mb, "mist_wisp" if k < wisps - 1 else "mist_thin", c, (hr * (1.9 + 0.7 * k), hr * (0.6 - 0.1 * k), hr * (0.44 - 0.07 * k)),
                     yaw + rng.uniform(-0.25, 0.25), paint(1.0, 1.0 - 0.1 * k), int(rng.integers(999)), lump=0.35)
    for k in range(haze):                                     # the column's soft body, BEHIND its billows
        s0 = 0.2 + 0.68 * k / max(haze - 1, 1)
        rk = rad(s0) * 1.3
        c = axis(s0) - (0.0 if see is None else 0.6 * rad(s0)) * (see if see is not None else UP)
        _vapour_lump(mb, "mist_wisp", c, (rk * 1.1, rk, rk * 1.3), yaw, paint(s0, body / max(crest, 1e-6)), int(rng.integers(999)), lump=0.2)
    for k in range(veil):                                     # the foot, gone into the swells
        ang = rng.uniform(0, 2 * math.pi)
        c = axis(0.03) + (wh * math.cos(ang) + side * math.sin(ang)) * r * 0.6 + UP * r * rng.uniform(-0.1, 0.25)
        _vapour_lump(mb, "mist_wisp", c, (r * 1.5, r * 1.25, r * 0.55), yaw + rng.uniform(-0.5, 0.5), col("mist") * value, int(rng.integers(999)))
    return [(c, rk) for c, rk, _s in cores]


# =========================================================================== THE INTERIORS' KIT (rooms seen cut away)
# Made by the Bell Loft (M4), the first interior and the first room that looks OUT through openings at the far cliffs.
# Used there; the Rain Hall and the Captain's Quarters (boarded floors, walls with openings, a sawn front, beds, a desk,
# books, a candle) and any room that sees far cliffs standing in the Mist (``far_headland``) take what they need.
# A scene adds ``interior_materials()`` to its table: ``MATS = K.materials(); MATS.update(K.interior_materials())``.
GREY_BOARDS = ["#9d9a94", "#94918b", "#a6a39d", "#8d8a85", "#99968f", "#a29f98"]     # scrubbed pine boards gone grey (a first, a
#                                                                                       shade browner, came out of the cool grade brown)
BRASS = ["#b08a3a", "#a47f34", "#bb9542", "#9c7a30"]
SCRAP = ["#7c8088", "#6f737b", "#878b93", "#8a7f74", "#646870", "#75706a"]            # old steel, some of it gone to rust
BOOK_COVERS = ["#3e5a78", "#5b5246", "#6c6a5a", "#4a5c52", "#7a6a4e", "#55606e"]      # blue, brown, grey-green, ochre: NO red
TICKING = ["#d6ccb4", "#cdc3aa", "#ddd3bd"]                                           # undyed bed linen
GREY_CLOTH = ["#7c7f86", "#73767d", "#868990"]                                        # undyed wool, grey
SAFFRON_WOOL = "#c99a3e"       # the flags' saffron a little duller: a rug is a larger area than a flag, and the grade lifts a warm colour
PAPER = "#e2dac4"


def interior_materials():
    """The materials the interiors' builders name beyond ``materials()``: 'wax' (a candle's), 'brass' (polished metal: a
    telescope, a candlestick). A scene does ``MATS.update(K.interior_materials())``."""
    return {"wax": B.mat_rough("wax", 6.0, 0.06, rough=0.55, bump=0.1),
            "brass": B.mat_rough("brass", 12.0, 0.16, rough=0.3, bump=0.2)}


def _yaw_frame(yaw):
    """The plan frame turned ``yaw`` radians: (ex, ey) unit vectors, and the 3x3 rotation whose columns are ex, ey, up."""
    ex = np.array([math.cos(yaw), math.sin(yaw), 0.0])
    ey = np.array([-math.sin(yaw), math.cos(yaw), 0.0])
    return ex, ey, np.stack([ex, ey, UP], -1)


def arch_light(S, name, centre, travels, width, height, *, power=300.0, colour=(0.82, 0.88, 1.0), back=40.0):
    """The sky's light coming in at an opening of an interior: a soft rectangular light the opening's size, standing
    ``back`` outside it and shining in (never seen by the camera). ``S`` the Stage; ``centre`` (x, n, up) the opening's
    middle on the wall's outer face; ``travels`` the plan direction the light goes (into the room); ``width`` x
    ``height`` the opening. It is the sky and nothing else: soft-edged, with no direction of its own, so it never reads
    as a second sun; give the openings that look toward the sun more ``power`` and a warmer ``colour`` than the others.
    The Bell Loft (its six arches)."""
    import bpy
    from mathutils import Vector
    c = np.asarray(centre, float)
    t = unit(np.array([travels[0], travels[1], 0.0]))
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = "RECTANGLE"
    ld.size, ld.size_y, ld.energy, ld.color = width * B.SCALE, height * B.SCALE, power, colour
    ob = bpy.data.objects.new(name, ld)
    ob.location = tuple((c - t * back) * B.SCALE)
    ob.rotation_euler = Vector(tuple(-t)).to_track_quat("Z", "Y").to_euler()
    ob.visible_camera = False
    S.sc.collection.objects.link(ob)
    return ob


def board_floor(mb, rng, poly, z, *, holes=(), along=(0.0, 1.0), board=150.0, run=(700.0, 1500.0), gap=4.0, bevel=2.5, cell=12.0,
                colours=GREY_BOARDS, tone=None, nails=True, under="#17151c", mat="wood", piece=0):
    """A boarded floor inside a plan polygon: wide boards laid side by side, EACH ITS OWN PIECE (its edges rounded over, a
    dark joint between it and the next, its own grey, cupped a little, its grain along its length, two nail heads at each
    end), so the joints are drawn by the light and are sharp at the plate's size (a vertex-coloured sheet draws a joint
    two game pixels wide and soft). Every interior with a timber floor.

    ``poly`` [(east, north), ...] the floor's edge; ``holes`` plan polygons left out (a stair well, a round opening: give
    a circle as a polygon); ``z`` its height; ``along`` the plan direction the boards run; ``board`` a board's width and
    ``run`` the range of its length; ``gap`` the joint; ``cell`` the mesh's spacing along and across a board (a hole's
    edge is cut in steps this size: hide it under a curb, a rail's foot or a wall); ``tone`` a function (X, N) ->
    (..., 3) or (...,) that multiplies the boards' colour (a damp stain, a way worn pale); ``under`` the colour of the
    dark under the joints (None = no sheet under the boards).
    Returns the joints between the boards, as distances across them (for a sawn edge that shows the boards' ends)."""
    p = np.asarray(poly, float)[:, :2]
    a2 = np.asarray(along, float)[:2]
    a2 = a2 / np.linalg.norm(a2)
    c2 = np.array([a2[1], -a2[0]])
    U, W = p @ a2, p @ c2
    u0, u1, v0, v1 = float(U.min()), float(U.max()), float(W.min()), float(W.max())
    hs = [np.asarray(h, float)[:, :2] for h in holes]

    def inside(X, N):
        ok = _poly_sd(X, N, p)[0] > 0
        for h in hs:
            ok &= _poly_sd(X, N, h)[0] < 0
        return ok
    m = mb(mat, piece)
    seed = int(rng.integers(1000))
    nail = []
    joints = [v0]
    va = v0
    while va < v1 - 1.0:
        vb = min(va + board * rng.uniform(0.88, 1.12), v1)
        if v1 - vb < board * 0.4:
            vb = v1
        u = u0 - rng.uniform(0.0, run[0])
        while u < u1:
            ln = rng.uniform(*run)
            ua, ub = max(u, u0), min(u + ln, u1)
            u += ln
            if ub - ua < 30.0:
                continue
            c = B.pick(rng, list(colours), 1, 0.05)[0]
            us = np.linspace(ua + gap / 2, ub - gap / 2, max(2, int(round((ub - ua) / cell)) + 1))
            e0, e1 = va + gap / 2, vb - gap / 2
            vs = np.concatenate([[e0], np.linspace(e0 + bevel, e1 - bevel, max(2, int(round((vb - va) / cell)) + 1)), [e1]])
            UU, VV = np.meshgrid(us, vs, indexing="ij")
            X, N = UU * a2[0] + VV * c2[0], UU * a2[1] + VV * c2[1]
            edge = np.zeros(len(vs))
            edge[[0, -1]] = 1.0
            f = (VV - e0) / max(e1 - e0, 1.0) - 0.5
            lift, cup = rng.uniform(-1.2, 1.2), rng.uniform(-2.0, 2.5)
            Z = z + lift + cup * (4 * f * f - 0.33) - bevel * 1.3 * edge[None, :]
            grain = 0.88 + 0.24 * B.fbm(UU / 240.0 + seed, VV / 22.0 + 3.1 * seed, 3, seed)
            C = c[None, None, :] * grain[..., None] * (1.0 - 0.42 * edge)[None, :, None]
            ends = np.ones(len(us))
            ends[[0, -1]] = 0.72
            C = C * ends[:, None, None]
            if tone is not None:
                t = np.asarray(tone(X, N), float)
                C = C * (t if t.ndim == 3 else t[..., None])
            nu, nv = len(us), len(vs)
            idx = np.arange(nu * nv).reshape(nu, nv)
            q = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).reshape(-1, 4)
            xc = 0.25 * (X[:-1, :-1] + X[1:, :-1] + X[1:, 1:] + X[:-1, 1:]).ravel()
            nc = 0.25 * (N[:-1, :-1] + N[1:, :-1] + N[1:, 1:] + N[:-1, 1:]).ravel()
            kq = inside(xc, nc)
            if not kq.any():
                continue
            uv = np.stack([UU / 100.0 + rng.uniform(0, 30), VV / 100.0 + rng.uniform(0, 30)], -1).reshape(-1, 2)
            A.add_quads(m, np.stack([X, N, Z], -1).reshape(-1, 3), C.reshape(-1, 3), q[kq], uv=uv, smooth=True)
            if nails and ub - ua > 120.0:
                for un in (ua + 26.0, ub - 26.0):
                    for fv in (0.25, 0.75):
                        nail.append((un, va + (vb - va) * fv, z + lift + 0.6))
        va = vb
        joints.append(vb)
    if nail:
        nl = np.array(nail)
        X, N = nl[:, 0] * a2[0] + nl[:, 1] * c2[0], nl[:, 0] * a2[1] + nl[:, 1] * c2[1]
        ok = inside(X, N)
        for x, n, zz in zip(X[ok], N[ok], nl[ok, 2]):
            mb("metal", piece).add([(x - 3.2, n - 3.2, zz), (x + 3.2, n - 3.2, zz), (x + 3.2, n + 3.2, zz), (x - 3.2, n + 3.2, zz)], B.hexc("#2a282c"),
                                  quads=[(0, 1, 2, 3)])
    if under is not None:
        plan_floor(mb, p, z - 9.0, B.hexc(under), holes=hs, step=40.0, mat="dark", piece=piece)
    return joints


def arcade_wall(mb, rng, a, b, lo, hi, arches, sill, crown, *, thick=300.0, age="bur", course=(92.0, 122.0), block=(170.0, 340.0),
                proud=5.0, ring=84.0, lobe=20.0, key=True, sill_out=26.0, sill_t=46.0, lichen=0.6, mat="dressed", piece=0):
    """A wall of dressed stone OPEN IN ROUND ARCHES, as the Burmecians built the bell tower's top (brief/bellloft.md: blue-
    grey ashlar, scalloped arch-heads, a carved raindrop on each keystone, lichen on the sills): the ashlar laid course
    by course and cut at each opening; round each arch's head a ring of arch stones whose inner ends are cut in hanging
    lobes (the scallop) with a taller keystone carrying the raindrop; an impost block at each spring; the opening's
    REVEAL through the wall's thickness (the jambs in quoins, the soffit stone by stone); and a sill slab with a rolled
    front edge and crusts of lichen, thicker toward the weather. The Bell Loft; any Bells' interior with open arches.

    The face runs from plan point ``a`` to ``b`` and LOOKS TO THE RIGHT of that direction (as ``masonry``); it stands from
    ``lo`` to ``hi``; the wall's body lies ``thick`` behind it. ``arches`` [(distance of the opening's middle from ``a``,
    half width), ...], all of one half width; ``sill`` and ``crown`` the opening's foot and its head's top (up); the
    head springs at ``crown`` less the half width. ``age`` 'bur' or 'monk' (the stone); ``course``, ``block`` the ranges
    of course height and block length; ``proud`` how far a block stands out of the wall's plane; ``ring`` the arch
    stones' depth along the radius; ``lobe`` how far each scallop hangs into the opening (0 = a plain round head);
    ``key`` the keystone and its raindrop; ``sill_out`` how far the sill stands into the room and ``sill_t`` its
    thickness; ``lichen`` 0..1 on the sills.
    The wall is a shell with real reveals: sunlight comes in at the openings and nowhere else, narrowed by the wall's
    thickness as it is in truth. Returns one frame per arch: {'c' (the sill's middle on the face), 'right', 'out', 'w',
    'sill', 'spring', 'crown'}."""
    o, al, out, L = _wall_frame(a, b)
    pal = BUR_STONE if age == "bur" else MONK_STONE
    crack = col("rock_crack")
    m = mb(mat, piece)
    w0 = float(arches[0][1]) if arches else 0.0
    spring = crown - w0
    zs = [lo]
    while zs[-1] < hi - course[0] * 0.6:
        zs.append(zs[-1] + rng.uniform(*course))
    zs = np.array(zs)
    zs = lo + (zs - lo) * (hi - lo) / (zs[-1] - lo)
    if arches:                                                   # a course line at the sill and one at the spring
        for t in (sill, spring):
            zs[1 + int(np.argmin(np.abs(zs[1:-1] - t)))] = t
        zs = np.unique(zs)
    g = 1.3
    V, Cc, Q = [], [], []

    def block_(s0, s1, z0, z1):
        c = B.pick(rng, pal, 1, 0.045)[0]
        pr = proud * rng.uniform(0.7, 1.4)
        bv = min(4.0, (s1 - s0) * 0.2, (z1 - z0) * 0.2)
        base = len(V)
        for (ss, zz, oo) in ((s0 + g, z0 + g, 0.0), (s1 - g, z0 + g, 0.0), (s1 - g, z1 - g, 0.0), (s0 + g, z1 - g, 0.0),
                             (s0 + g + bv, z0 + g + bv, pr), (s1 - g - bv, z0 + g + bv, pr), (s1 - g - bv, z1 - g - bv, pr),
                             (s0 + g + bv, z1 - g - bv, pr)):
            V.append(o + al * ss + out * oo + UP * zz)
        Cc.extend([c * 0.78] * 4 + [c] * 4)
        Q.extend([(base + 4, base + 5, base + 6, base + 7), (base, base + 1, base + 5, base + 4), (base + 1, base + 2, base + 6, base + 5),
                  (base + 2, base + 3, base + 7, base + 6), (base + 3, base, base + 4, base + 7)])

    for ci in range(len(zs) - 1):
        z0, z1 = float(zs[ci]), float(zs[ci + 1])
        cuts = []
        if z1 > sill + 1.0 and z0 < crown - 1.0:
            for (c, w) in arches:
                half = w if z0 < spring - 1.0 else math.sqrt(max(w * w - (z0 - spring) ** 2, 0.0))
                if half > 8.0:
                    cuts.append((c - half, c + half))
        spans, s = [], 0.0
        for (c0, c1) in sorted(cuts):
            if c0 - s > 2.0:
                spans.append((s, c0))
            s = max(s, c1)
        if L - s > 2.0:
            spans.append((s, L))
        for (sa, sb) in spans:
            m.add([o + al * sa - out + UP * z0, o + al * sb - out + UP * z0, o + al * sb - out + UP * z1, o + al * sa - out + UP * z1], crack * 0.9,
                  quads=[(0, 1, 2, 3)])
            s, first = sa, True
            while s < sb - 1.0:
                ln = rng.uniform(*block) * (rng.uniform(0.3, 1.0) if first else 1.0)
                first = False
                s1 = min(s + ln, sb)
                if sb - s1 < block[0] * 0.45:
                    s1 = sb
                if s1 - s > 6.0:
                    block_(s, s1, z0, z1)
                s = s1
    if V:
        m.add(np.array(V), np.array(Cc), quads=Q, smooth=False)
    Rm = np.stack([al, out, UP], -1)
    frames = []
    nvs = 9
    jz = [float(z) for z in zs if sill - 1.0 <= z <= spring + 1.0]
    for (c, w) in arches:
        def P(r, th, d, c=c):
            r, th = np.asarray(r, float), np.asarray(th, float)
            return o + al * np.asarray(c + r * np.cos(th))[..., None] + UP * np.asarray(spring + r * np.sin(th))[..., None] + out * d
        # the ring of arch stones: each one's inner end a hanging lobe; the keystone taller and prouder, with the raindrop
        for j in range(nvs):
            iskey = key and j == nvs // 2
            t0, t1 = math.pi * j / nvs + 0.006, math.pi * (j + 1) / nvs - 0.006
            tt = np.linspace(0.0, 1.0, 7)
            th = t0 + (t1 - t0) * tt
            ri = w - lobe * np.sin(math.pi * tt)
            ro = np.full(7, w + ring + (22.0 if iskey else 0.0))
            pr = proud + 9.0 + (8.0 if iskey else 0.0)
            cst = B.pick(rng, pal, 1, 0.05)[0] * (1.08 if iskey else 1.0)
            v = np.vstack([P(ri, th, pr), P(ro, th, pr), P(ri, th, -36.0), P(ro, th, 0.0)])
            q = ([(i, i + 1, 7 + i + 1, 7 + i) for i in range(6)] + [(14 + i, 14 + i + 1, i + 1, i) for i in range(6)]
                 + [(7 + i, 7 + i + 1, 21 + i + 1, 21 + i) for i in range(6)] + [(0, 7, 21, 14), (6, 13, 27, 20)])
            cc = np.vstack([np.broadcast_to(cst, (14, 3)), np.broadcast_to(cst * 0.74, (7, 3)), np.broadcast_to(cst * 0.7, (7, 3))])
            m.add(v, cc, quads=q, smooth=False)
            if iskey:
                d0 = P(w + ring * 0.62, math.pi / 2, pr + 1.0).reshape(3)
                s_ = ring * 0.5
                pts = [d0 + UP * s_ * 0.56, d0 - al * s_ * 0.2 + UP * s_ * 0.02, d0 - al * s_ * 0.17 - UP * s_ * 0.22, d0 - UP * s_ * 0.36,
                       d0 + al * s_ * 0.17 - UP * s_ * 0.22, d0 + al * s_ * 0.2 + UP * s_ * 0.02, d0]
                m.add(pts, cst * np.array([0.5, 0.56, 0.68]), tris=[(k, k + 1, 6) for k in range(5)] + [(5, 0, 6)], smooth=False)
        # a plain plate behind the ring: a course is cut back to the arc at its foot, so near the crown a block's corner
        # can stand outside the ring, and the wall would have a hole there
        tp = np.linspace(0.0, math.pi, 25)
        quad_grid(m, np.stack([P(w + 0.5, tp, -0.5), P(w + ring + 70.0, tp, -0.5)], 1), B.hexc(pal[0]) * 0.84)
        for sg in (-1, 1):                                       # an impost block at each spring
            A.box(m, o + al * (c + sg * (w + ring / 2 - lobe / 2)) + out * (proud / 2 + 5.0) + UP * (spring - 20.0),
                  (ring + lobe + 12.0, proud + 22.0, 40.0), B.pick(rng, pal, 1, 0.04)[0] * 1.04, R=Rm)
        # the reveal: the jambs in quoins, the soffit stone by stone
        for sg in (-1, 1):
            sx = c + sg * w
            m.add([o + al * (sx + sg) + UP * sill, o + al * (sx + sg) - out * thick + UP * sill, o + al * (sx + sg) - out * thick + UP * spring,
                   o + al * (sx + sg) + UP * spring], crack * 0.9, quads=[(0, 1, 2, 3)])
            for k, (z0, z1) in enumerate(zip(jz[:-1], jz[1:])):
                cut = thick * (0.42 if k % 2 else 0.6)
                for (d0, d1) in ((2.0, cut - g), (cut + g, thick)):
                    cj = B.pick(rng, pal, 1, 0.05)[0] * 0.94
                    m.add([o + al * sx - out * d0 + UP * (z0 + g), o + al * sx - out * d1 + UP * (z0 + g), o + al * sx - out * d1 + UP * (z1 - g),
                           o + al * sx - out * d0 + UP * (z1 - g)], cj, quads=[(0, 1, 2, 3)])
        for j in range(nvs):
            th = np.linspace(math.pi * j / nvs + 0.004, math.pi * (j + 1) / nvs - 0.004, 4)
            cj = B.pick(rng, pal, 1, 0.05)[0] * 0.9
            quad_grid(m, np.stack([P(w, th, -34.0), P(w, th, -thick)], 1), cj)
        th = np.linspace(0.0, math.pi, 25)                       # the dark behind the soffit's joints
        quad_grid(m, np.stack([P(w + 1.0, th, -30.0), P(w + 1.0, th, -thick)], 1), crack * 0.9)
        # the sill: a slab through the wall, a rolled front edge, lichen where the weather comes in
        sc = B.pick(rng, pal, 1, 0.04)[0] * 1.05
        A.box(m, o + al * c + out * ((sill_out - thick - 16.0) / 2) + UP * (sill - sill_t / 2), (2 * w + 70.0, sill_out + thick + 16.0, sill_t), sc, R=Rm)
        B.tube(m, [o + al * (c - w - 35.0) + out * sill_out + UP * (sill - sill_t * 0.42), o + al * (c + w + 35.0) + out * sill_out + UP * (sill - sill_t * 0.42)],
               sill_t * 0.44, sc * 1.05, sides=8, cap=True)
        if lichen > 0:
            for _ in range(int(lichen * (2 * w * thick) / 7000.0 * rng.uniform(0.7, 1.3))):
                k = int(rng.integers(3, 8))
                s0, d0 = c + rng.uniform(-w, w), thick * (1.0 - rng.uniform(0, 1) ** 1.8)
                cs = np.stack([np.clip(s0 + rng.normal(0, 14, k), c - w - 30, c + w + 30), np.clip(d0 + rng.normal(0, 12, k), -sill_out + 4, thick + 10)], -1)
                lc = lerp(sc, B.hexc(LICHEN_GREY if rng.uniform() < 0.6 else LICHEN_OCHRE), rng.uniform(0.5, 0.85))
                pads(m, o + al * cs[:, :1] - out * cs[:, 1:2] + UP * (sill + 1.0), rng.uniform(6, 16, k), 1.3, UP, lc * rng.uniform(0.94, 1.05, (k, 1)), rng,
                     lump=0.3, rings=3, segs=6)
        frames.append({"c": o + al * c + UP * sill, "right": al, "out": out, "w": w, "sill": sill, "spring": spring, "crown": crown})
    return frames


def sawn_face(mb, rng, a, b, lo, hi, *, top=None, breaks=(), age="bur", course=(92.0, 122.0), block=(170.0, 340.0), shade=0.66,
              zs=None, mat="dressed", piece=0):
    """The SAWN face of a wall or of a floor's mass, where a cut-away room is cut: the same stone seen in section, flat,
    its joints tight, a tone darker than the room's own walls (it stands in no light of the room's). The front of every
    cut-away interior (the Bell Loft: the tower's body under the floor, and the stair's profile).

    From plan point ``a`` to ``b``, looking to the right (as ``masonry``), from ``lo`` up to ``hi``. ``top`` a function
    (distance from ``a``) -> the face's top there, for a face whose top steps (a stair seen in section): give the steps'
    ends as ``breaks`` (distances from ``a``) and the face is cut in vertical strips there, each as high as ``top`` at
    its middle, with the courses running through. ``age`` the stone; ``shade`` scales its colour; ``zs`` the course lines
    (to continue another face's courses; default drawn from ``course``). Returns the course lines."""
    o, al, out, L = _wall_frame(a, b)
    pal = BUR_STONE if age == "bur" else MONK_STONE
    crack = col("rock_crack")
    m = mb(mat, piece)
    if zs is None:
        zs = [lo]
        while zs[-1] < hi - course[0] * 0.6:
            zs.append(zs[-1] + rng.uniform(*course))
        zs = np.array(zs)
        zs = lo + (zs - lo) * (hi - lo) / (zs[-1] - lo)
    zs = np.asarray(zs, float)
    strips = sorted(set([0.0, float(L)] + [float(s) for s in breaks if 0.0 < s < L]))
    g = 1.1
    V, Cc, Q = [], [], []
    for ci in range(len(zs) - 1):
        z0, z1 = float(zs[ci]), float(zs[ci + 1])
        js = [-rng.uniform(0, block[0])]
        while js[-1] < L:
            js.append(js[-1] + rng.uniform(*block))
        cols = B.pick(rng, pal, len(js), 0.05) * shade
        for (s0, s1) in zip(strips[:-1], strips[1:]):
            ht = hi if top is None else float(top(0.5 * (s0 + s1)))
            if z0 >= ht - 1.0:
                continue
            zt = min(z1, ht)
            m.add([o + al * s0 - out * 0.6 + UP * z0, o + al * s1 - out * 0.6 + UP * z0, o + al * s1 - out * 0.6 + UP * zt, o + al * s0 - out * 0.6 + UP * zt],
                  crack * 0.8, quads=[(0, 1, 2, 3)])
            for k in range(len(js) - 1):
                sa, sb = max(js[k], s0), min(js[k + 1], s1)
                if sb - sa < 2.5:
                    continue
                ga, gb = (g if sa == js[k] else 0.0), (g if sb == js[k + 1] else 0.0)
                gt = g if zt == z1 else 0.0
                base = len(V)
                V.extend([o + al * (sa + ga) + UP * (z0 + g), o + al * (sb - gb) + UP * (z0 + g), o + al * (sb - gb) + UP * (zt - gt), o + al * (sa + ga) + UP * (zt - gt)])
                Cc.extend([cols[k]] * 4)
                Q.append((base, base + 1, base + 2, base + 3))
    if V:
        m.add(np.array(V), np.array(Cc), quads=Q, smooth=False)
    return zs


def great_bell(mb, rng, lip, *, mouth=600.0, height=630.0, tie=-70.0, pull=0.66, tails=(520.0, 430.0), hang_to=None, segs=72, piece=0):
    """The great wind bell, bell 1 of the Nine (the Bell Loft; the Cloister's tower shows the same bell from outside):
    verdigris over bronze, chalky pale runs and dark bronze runs down it, its rim rubbed brown-gold, three raised lines, a
    band of raised drops round the shoulder, crossed loops on its crown, a timber headstock in iron straps with the
    rope's wear on its lever and the rope gone. AND IT IS SILENCED: the clapper is drawn to one side and bound in
    Burmecian blue, a strip of the same cloth runs from it to an iron ring on the lip and is knotted there, and the
    strip's two long ends hang plumb from the clapper.

    ``lip`` (x, n, up) the middle of its mouth; ``mouth`` its width across the lip and ``height`` from lip to crown (the
    plan's: 600 and 630; STYLE.md's 900 would hang over walkable floor at head height in the Bell Loft); ``tie`` the plan
    angle (degrees from east, counter-clockwise) of the side the clapper is drawn to and the ring is on (-70: toward a
    camera in the south, a little to its right); ``pull`` how far aside it is drawn, as a share of the mouth's radius
    (0 = hanging plumb, as a clapper that can ring; at 0.5 it still read as hanging in the middle); ``tails`` the two hanging ends' lengths (they should reach into the well
    under it); ``hang_to`` the height of the beam it hangs from (iron hangers run up to it; None = none).
    Returns {'lip', 'ball' (the clapper's), 'ring', 'top'}."""
    lip = np.asarray(lip, float)
    R, H = mouth / 2.0, float(height)
    prof = np.array([(1.0, 0.0), (1.035, 0.035), (0.99, 0.09), (0.9, 0.2), (0.8, 0.36), (0.73, 0.54), (0.69, 0.7), (0.665, 0.82), (0.6, 0.905),
                     (0.46, 0.96), (0.26, 0.99), (0.06, 1.0)])
    fine = B.smooth_path(prof, 5)
    th = np.linspace(0, 2 * math.pi, segs + 1)
    TH, RR = np.meshgrid(th, fine[:, 0] * R)
    HH = np.broadcast_to((fine[:, 1] * H)[:, None], TH.shape)
    V = np.stack([lip[0] + RR * np.cos(TH), lip[1] + RR * np.sin(TH), lip[2] + HH], -1)
    vg, bz = col("verdigris"), col("bronze")
    f = HH / H
    cx, sn = np.cos(TH), np.sin(TH)
    s = int(rng.integers(1000))
    n1 = B.fbm(cx * 2.3 + s, sn * 2.3 + f * 2.0, 3, s)
    n2 = B.fbm(cx * 14.0 + 5, sn * 14.0 + f * 0.6, 2, s + 3)
    base = lerp(vg * 0.86, vg * 1.12, n1[..., None])
    base = lerp(base, bz * 1.25, (0.4 * np.clip((n2 - 0.52) * 4, 0, 1) * np.clip(1.2 - f, 0, 1))[..., None])      # bronze showing in runs
    base = lerp(base, B.hexc("#a9c7b4"), (0.34 * np.clip((0.42 - n2) * 4, 0, 1))[..., None])                      # chalky pale runs
    base = lerp(base, bz * 1.9, (0.8 * np.clip(1 - f / 0.075, 0, 1))[..., None])                                  # the rim, rubbed brown-gold
    base = base * (1.0 - 0.3 * np.clip((f - 0.86) / 0.14, 0, 1))[..., None]
    br = mb("bronze", piece)
    quad_grid(br, V, base)
    B.lathe(br, [(R * 0.95, 1.0), (R * 0.78, H * 0.3), (R * 0.3, H * 0.46)], tuple(lip), bz * 0.3, segs=32, close_top=True)     # its inside
    B.lathe(br, [(R * 0.95, 1.0), (R, 0.0)], tuple(lip), bz * 1.7, segs=segs)                                                    # the lip's edge

    def r_at(fh):
        return float(np.interp(fh, fine[:, 1], fine[:, 0])) * R
    for fh, tr in ((0.1, 0.03), (0.62, 0.02), (0.8, 0.022)):                                                       # three raised lines
        r_ = r_at(fh) + R * tr * 0.4
        B.tube(br, np.stack([lip[0] + np.cos(th) * r_, lip[1] + np.sin(th) * r_, np.full(len(th), lip[2] + H * fh)], -1), R * tr, vg * 1.1, sides=6,
               cap=False)
    k = 22                                                                                                          # the band of drops
    ang = np.arange(k) * 2 * math.pi / k
    rd = r_at(0.71) + R * 0.02
    B.blobs(br, np.stack([lip[0] + np.cos(ang) * rd, lip[1] + np.sin(ang) * rd, np.full(k, lip[2] + H * 0.71)], -1), (R * 0.05, R * 0.05, R * 0.085),
            vg * 1.24, rng, lump=0.05, rings=5, segs=8)
    top = lip + UP * H
    t = np.linspace(0, math.pi, 9)
    for a_ in (0.0, math.pi / 2):                                                                                   # the crown's crossed loops
        d_ = np.array([math.cos(a_), math.sin(a_), 0.0])
        B.tube(br, top - UP * R * 0.04 + d_ * (np.cos(t) * R * 0.2)[:, None] + UP * (np.sin(t) * R * 0.24)[:, None], R * 0.045, bz * 1.15, sides=6)
    # the headstock: a timber in iron straps, hung from the beam; the rope's wear on its lever, and the rope gone
    wood = B.pick(rng, GREY_TIMBER, 1, 0.05)[0] * 0.78
    iron = B.pick(rng, IRON, 1, 0.05)[0]
    hw, hd, hh_ = mouth * 0.36, 76.0, 124.0
    hz = top[2] + R * 0.2
    A.box(mb("wood", piece), top + UP * (R * 0.2 + hh_ / 2), (2 * hw, 2 * hd, hh_), wood)
    for sx in (-0.5, 0.5):
        A.box(mb("metal", piece), top + np.array([sx * hw, 0.0, R * 0.2 + hh_ / 2]), (26.0, 2 * hd + 8.0, hh_ + 8.0), iron)
    if hang_to is not None and hang_to > hz + hh_:
        for sx in (-0.82, 0.82):
            A.box(mb("metal", piece), np.array([top[0] + sx * hw, top[1], (hz + hh_ * 0.5 + hang_to) / 2]), (24.0, 34.0, hang_to - hz - hh_ * 0.5), iron)
    lev = top + np.array([hw, 0.0, R * 0.2 + hh_ * 0.5])
    timber(mb("wood", piece), [lev - np.array([20.0, 0, 0]), lev + np.array([170.0, 0.0, 34.0])], 44.0, 56.0, wood * 1.05, rng=rng)
    for dx in (96.0, 118.0, 140.0):                                                                                 # the rope's grooves, worn pale
        B.tube(mb("wood", piece), [lev + np.array([dx, -24.0, 34.0 * dx / 170.0 + 30.0]), lev + np.array([dx, 24.0, 34.0 * dx / 170.0 + 30.0])], 5.0,
               B.pick(rng, HAND_WORN, 1, 0.04)[0], sides=5)
    # the clapper, drawn to one side and bound; the ring on the lip; the strip between them; its two ends hanging
    d = np.array([math.cos(math.radians(tie)), math.sin(math.radians(tie)), 0.0])
    side = np.cross(UP, d)
    ball = lip + d * (R * pull) - UP * (R * 0.3)
    B.tube(mb("metal", piece), [lip + UP * (H * 0.8), lip + d * (R * pull * 0.5) + UP * (H * 0.3), ball + UP * R * 0.1], R * 0.04, iron, sides=7, cap=False)
    B.blobs(mb("metal", piece), [ball], (R * 0.15, R * 0.15, R * 0.17), iron * 1.25, rng, lump=0.04, rings=6, segs=10)
    B.tube(mb("metal", piece), [ball - UP * R * 0.12, ball - UP * R * 0.3], [R * 0.06, R * 0.045], iron, sides=7)
    blues = B.pick(rng, BLUE_CLOTH, 3, 0.06)
    cl = mb("cloth", piece)
    B.blobs(cl, [ball + UP * R * 0.02, ball + UP * R * 0.22], np.array([(R * 0.2, R * 0.2, R * 0.2), (R * 0.12, R * 0.12, R * 0.16)]), blues[0], rng, lump=0.1,
            rings=6, segs=10)
    a2 = np.linspace(0, 2 * math.pi, 15)
    for i, fz in enumerate((-0.1, 0.0, 0.1, 0.2, 0.3)):                                                             # the turns of the binding
        rad = R * (0.205 if fz < 0.15 else 0.125)
        ring_ = ball + UP * R * fz + (np.cos(a2)[:, None] * d + np.sin(a2)[:, None] * side) * rad + UP * (R * 0.025 * np.sin(a2 + i))[:, None]
        B.tube(cl, ring_, R * 0.028, blues[(i + 1) % 3] * (0.82 + 0.12 * (i % 2)), sides=5, cap=False)
    rp = lip + d * (R * 1.05) + UP * (H * 0.03)
    B.tube(mb("metal", piece), [rp + UP * 16.0 - d * 6.0, rp + d * 10.0 + UP * 4.0, rp - UP * 6.0], 5.0, iron, sides=5)
    rc = rp - UP * 28.0 + d * 6.0
    B.tube(mb("metal", piece), rc + (np.cos(a2)[:, None] * side + np.sin(a2)[:, None] * UP) * 24.0, 4.6, iron * 1.2, sides=5, cap=False)
    low = rc - UP * 22.0
    strip = B.smooth_path(np.array([ball + UP * R * 0.08 + d * R * 0.14, (ball + low) / 2 - UP * R * 0.04 + d * R * 0.1, low]), 6)
    ribbon(cl, strip, R * 0.15, side, blues[0] * 1.04)
    B.blobs(cl, [low - UP * 4.0], (R * 0.09, R * 0.075, R * 0.08), blues[1], rng, lump=0.2, rings=5, segs=8)             # the knot
    tt = np.linspace(0, 1, 6)
    ribbon(cl, low - UP * (70.0 * tt)[:, None] + side * (8.0 * np.sin(tt * 3))[:, None], R * 0.1, side + d * 0.4, blues[2], taper=0.7)
    tt = np.linspace(0, 1, 14)
    for i, ln in enumerate(tails):
        st_ = ball - UP * R * 0.2 + side * (i - 0.5) * R * 0.16 + d * R * 0.04
        ph = rng.uniform(0, 6)
        pts = st_ - UP * (ln * tt)[:, None] + side * (ln * 0.014 * np.sin(tt * 5 + ph) * tt)[:, None] + d * (ln * 0.012 * np.sin(tt * 4 + ph + 1) * tt)[:, None]
        across = side * np.cos(tt * 2.4 + ph)[:, None] + d * np.sin(tt * 2.4 + ph)[:, None]
        ribbon(cl, pts, R * 0.13, across, blues[(i + 1) % 3] * (1.0 - 0.06 * i), taper=0.8)
    return {"lip": lip, "ball": ball, "ring": rc, "top": top}


def pegged_rail(mb, rng, a, b, z, *, height=270.0, spacing=160.0, rails=(0.5,), post=30.0, newel=True, lash=True, colours=POLE, piece=0):
    """A light timber rail as the Burmecians build (pegged pine, lashed with pale rope): square posts, a round top rail
    resting on them, lower rails between, a turned newel at its end. From plan point ``a`` to ``b`` on a floor at ``z``;
    ``height`` to the top rail; ``spacing`` between posts; ``rails`` the lower rails' heights as shares of that;
    ``newel`` a thicker turned post at ``b``; ``lash`` rope rings where the top rail meets a post. The Bell Loft's stair
    well; any Bells' interior or balcony."""
    a, b = plan3(a, z), plan3(b, z)
    L = float(np.linalg.norm(b - a))
    al = (b - a) / L
    n = max(2, int(round(L / spacing)) + 1)
    w = mb("wood", piece)
    for i in range(n):
        p = a + al * (L * i / (n - 1))
        last = newel and i == n - 1
        s_, h_ = post * (1.7 if last else 1.0), height * (1.14 if last else 1.0)
        c = B.pick(rng, list(colours), 1, 0.06)[0] * (0.8 if last else 0.9)
        timber(w, [p - UP * 14.0, p + UP * h_], s_, s_, c, up=al, rng=rng)
        if last:
            B.lathe(w, [(s_ * 0.75, 0.0), (s_ * 0.95, s_ * 0.3), (s_ * 0.6, s_ * 0.75), (s_ * 0.2, s_ * 1.05)], tuple(p + UP * h_), c * 1.06, segs=10,
                    close_top=True)
        elif lash:
            B.tube(mb("rope", piece), [p + UP * (height - 16.0), p + UP * (height + 4.0)], post * 0.78, PALE_ROPE * 0.92, sides=7, cap=False)
    B.tube(w, [a + UP * (height + 10.0), b + UP * (height + 10.0)], [13.0, 12.0], B.pick(rng, list(colours), 1, 0.05)[0] * 0.95, sides=7, rng=rng)
    for f in rails:
        B.tube(w, [a + UP * height * f, b + UP * height * f], 9.0, B.pick(rng, list(colours), 1, 0.05)[0] * 0.88, sides=6, rng=rng)


def _pad(mb_, centre, right, fwd, hx, hy, thick, colour, rng, *, round_=16.0, bulge=4.0, lump=1.2, n=28):
    """A soft flat thing (a mattress, a pillow, one fold of a blanket): a rounded rectangle 2 hx by 2 hy and ``thick``
    high, its sides bulging, its top a little uneven. ``centre`` the middle of its underside."""
    c = np.asarray(centre, float)
    right, fwd = unit(np.asarray(right, float)), unit(np.asarray(fwd, float))
    t = np.linspace(0, 2 * math.pi, n, endpoint=False)
    p_ = max(2.0, 2.0 * min(hx, hy) / max(round_, 1.0))
    ex = np.sign(np.cos(t)) * np.abs(np.cos(t)) ** (2 / p_)
    ey = np.sign(np.sin(t)) * np.abs(np.sin(t)) ** (2 / p_)
    V = []
    for (grow, h, lm) in ((0.0, 0.0, 0.0), (bulge, thick * 0.45, 0.0), (0.0, thick * 0.9, lump), (-min(hx, hy) * 0.25, thick, lump)):
        V.append(c + right * ((hx + grow) * ex)[:, None] + fwd * ((hy + grow) * ey)[:, None] + UP * (h + rng.uniform(-lm, lm, n))[:, None])
    V = np.array(V)
    colour = np.asarray(colour, float)
    Vc = np.concatenate([V, V[:, :1]], 1)
    C = colour[None, None, :] * np.array([0.76, 0.92, 1.0, 1.03])[:, None, None] * np.ones((1, n + 1, 1))
    quad_grid(mb_, Vc, C)
    mb_.add(np.vstack([V[-1], [c + UP * (thick + lump)]]), colour * 1.03, tris=[(k, (k + 1) % n, n) for k in range(n)], smooth=True)


def plank_bed(mb, rng, rect, z, *, height=200.0, head=(0.0, 1.0), blanket=BLUE_CLOTH, linen=TICKING, piece=0):
    """A narrow bed (STYLE.md: 200 high): a pegged timber frame on short legs, a straw pallet in undyed ticking, a pillow
    at its head, and at its foot a blanket FOLDED SQUARE (four folds, one on another). ``rect`` (x0, n0, x1, n1) its
    footprint; ``z`` the floor; ``head`` the plan direction of its head end (along the footprint's length);
    ``blanket`` the blanket's colours (Burmecian blue) and ``linen`` the ticking's. The Bell Loft (Mother Ondine's); the
    Rain Hall's alcoves. Returns the pallet's top."""
    x0, n0, x1, n1 = rect
    fw = unit(np.array([head[0], head[1], 0.0]))
    rt = np.array([fw[1], -fw[0], 0.0])
    c = np.array([(x0 + x1) / 2, (n0 + n1) / 2, z])
    hl = (abs(fw[0]) * (x1 - x0) + abs(fw[1]) * (n1 - n0)) / 2            # half length, half width
    hw = (abs(rt[0]) * (x1 - x0) + abs(rt[1]) * (n1 - n0)) / 2
    w = mb("wood", piece)
    wood = B.pick(rng, POLE, 4, 0.06) * 0.8
    fh = height - 56.0
    for sr in (-1, 1):
        for sf in (-1, 1):
            p = c + rt * sr * (hw - 22.0) + fw * sf * (hl - 22.0)
            timber(w, [p - UP * 8.0, p + UP * (fh + (60.0 if sf > 0 else 14.0))], 40.0, 40.0, wood[0], up=fw, rng=rng)
        timber(w, [c + rt * sr * (hw - 12.0) - fw * (hl - 6.0) + UP * (fh - 50.0), c + rt * sr * (hw - 12.0) + fw * (hl - 6.0) + UP * (fh - 50.0)], 24.0, 98.0,
               wood[1], rng=rng)
    for sf in (-1, 1):
        hb = 150.0 if sf > 0 else 98.0
        timber(w, [c - rt * (hw - 6.0) + fw * sf * (hl - 12.0) + UP * (fh - 99.0 + hb / 2), c + rt * (hw - 6.0) + fw * sf * (hl - 12.0) + UP * (fh - 99.0 + hb / 2)],
               24.0, hb, wood[2 if sf > 0 else 3], rng=rng)
    cl = mb("cloth", piece)
    tick = B.pick(rng, list(linen), 2, 0.04)
    _pad(cl, c + UP * (fh - 30.0), rt, fw, hw - 16.0, hl - 16.0, 60.0, tick[0], rng, round_=26.0, bulge=6.0, lump=1.6)
    top = z + fh + 30.0
    lie = fh + 28.0                                              # the pallet's top, over the floor
    _pad(cl, c + fw * (hl - 84.0) + UP * lie, rt, fw, hw - 44.0, 54.0, 34.0, tick[1] * 1.04, rng, round_=30.0, bulge=5.0, lump=1.4)
    bl = B.pick(rng, list(blanket), 4, 0.05)
    s_ = min(hw - 36.0, 100.0)
    for i in range(4):
        _pad(cl, c - fw * (hl - 30.0 - s_) + rt * rng.uniform(-3, 3) + UP * (lie + i * 11.0), rt, fw, s_ - i * 1.5, s_ - i * 1.5, 12.0,
             bl[i] * (0.94 + 0.04 * i), rng, round_=9.0, bulge=2.5, lump=0.7, n=24)
    return top


def plank_desk(mb, rng, rect, z, *, height=300.0, top=28.0, leg=38.0, colours=POLE, piece=0):
    """A plain table of pegged pine (STYLE.md: 300 high): a top of three boards along its length, four square legs,
    a stretcher along each long side. ``rect`` (x0, n0, x1, n1) its footprint, ``z`` the floor. The Bell Loft (Mother
    Ondine's desk); any plain table. Returns the height of its top."""
    x0, n0, x1, n1 = rect
    w = mb("wood", piece)
    cols = B.pick(rng, list(colours), 6, 0.06) * 0.8
    alongn = (n1 - n0) >= (x1 - x0)
    ld, wd = (np.array([0.0, 1.0, 0.0]), np.array([1.0, 0.0, 0.0])) if alongn else (np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0]))
    ln, wid = ((n1 - n0), (x1 - x0)) if alongn else ((x1 - x0), (n1 - n0))
    o = np.array([x0, n0, z + height - top / 2])
    bw = wid / 3.0
    B.planks(w, np.array([o + wd * (i + 0.5) * bw for i in range(3)]), ld, wd, ln, bw - 3.0, top, cols[:3], rng=rng)
    for sa in (0, 1):
        for sb in (0, 1):
            p = o + ld * (26.0 + sa * (ln - 52.0)) + wd * (24.0 + sb * (wid - 48.0)) - UP * (height - top / 2)
            timber(w, [p, p + UP * (height - top)], leg, leg, cols[3], up=ld, rng=rng)
    for sb in (0, 1):
        p = o + wd * (24.0 + sb * (wid - 48.0)) - UP * (height - top / 2 - 74.0)
        timber(w, [p + ld * 26.0, p + ld * (ln - 26.0)], 22.0, 46.0, cols[4 + sb], rng=rng)
    return z + height


def stool(mb, rng, at, *, height=180.0, r=62.0, legs=3, colours=POLE, piece=0):
    """A low stool (STYLE.md: 180 high): a round dished seat on splayed legs. ``at`` (x, n, up) the floor under its middle."""
    at = np.asarray(at, float)
    w = mb("wood", piece)
    c = B.pick(rng, list(colours), 1, 0.06)[0] * 0.84
    B.lathe(w, [(r * 0.88, height - 26.0), (r, height - 18.0), (r, height - 5.0), (r * 0.94, height), (r * 0.5, height - 4.0), (2.0, height - 6.0)], tuple(at), c,
            segs=18)
    a0 = rng.uniform(0, 2 * math.pi)
    for k in range(legs):
        d = np.array([math.cos(a0 + k * 2 * math.pi / legs), math.sin(a0 + k * 2 * math.pi / legs), 0.0])
        B.tube(w, [at + d * r * 0.98, at + d * r * 0.5 + UP * (height - 20.0)], [9.0, 11.0], c * 0.9, sides=6, rng=rng)


def rug(mb, rng, centre, size, *, yaw=0.0, z=0.0, field="#2f5f8f", border=SAFFRON_WOOL, line="#e6dcc4", cell=6.0, fringe=24.0, rumple=1.6,
        piece=0, mat="cloth"):
    """A Burmecian rug lying on a floor: a blue field sown with raindrops in staggered rows, a lozenge at its middle, a
    saffron border with a pale line inside it, fringed at its two short ends, lying a little rumpled. NO RED (the
    blockout's rugs were brick red). ``centre`` (east, north), ``size`` (length, width), ``yaw`` radians (its length's
    direction, from east), ``z`` the floor; ``field``, ``border``, ``line`` its three colours; ``cell`` the weave's
    spacing (the pattern is drawn at this size: 6 is a game pixel on the interior camera); ``fringe`` its length.
    It is flat and in the plate: a walker stands on it."""
    Lx, Wy = size
    ex, ey, _R = _yaw_frame(yaw)
    us = np.arange(-Lx / 2, Lx / 2 + 0.01, cell)
    vs = np.arange(-Wy / 2, Wy / 2 + 0.01, cell)
    U, Vv = np.meshgrid(us, vs, indexing="ij")
    d = np.minimum(Lx / 2 - np.abs(U), Wy / 2 - np.abs(Vv))
    f, b, l = B.hexc(field), B.hexc(border), B.hexc(line)
    seed = int(rng.integers(1000))
    weave = 0.92 + 0.16 * B.fbm(U / 7.0 + seed, Vv / 160.0, 2, seed)
    band = 0.075 * Wy + 4.0
    C = f[None, None, :] * weave[..., None]
    px, py = 0.118 * Lx, 0.15 * Wy
    row = np.floor(Vv / py + 0.5)
    cu = np.mod(U + (row % 2) * px / 2 + px / 2, px) - px / 2
    cv = Vv - row * py
    r0 = 0.019 * Wy + 2.0
    drop = ((cu ** 2 + (cv + r0 * 0.4) ** 2) < r0 ** 2) | ((cv > -r0 * 0.4) & (cv < r0 * 2.3) & (np.abs(cu) < r0 * (1 - (cv + r0 * 0.4) / (r0 * 2.7))))
    loz = np.abs(U) / (Lx * 0.21) + np.abs(Vv) / (Wy * 0.3)
    C = np.where((drop & (d > band + 3 * cell) & (loz > 1.22))[..., None], np.where((row % 2 == 0)[..., None], b * 1.02, l * 0.96), C)
    C = np.where((np.abs(loz - 1.0) < 0.1)[..., None], b, C)
    C = np.where((loz < 0.42)[..., None], l * 0.95, C)
    C = np.where((np.abs(loz - 0.62) < 0.07)[..., None], b * 0.95, C)
    C = np.where((d < band)[..., None], b[None, None, :] * weave[..., None], C)
    C = np.where((np.abs(d - band - cell) < cell * 0.6)[..., None], l, C)
    C = np.where((np.abs(d - band * 0.5) < cell * 0.55)[..., None], f * 0.85, C)
    C = C * (0.94 + 0.12 * B.fbm(U / 90.0 + 3, Vv / 90.0 + seed, 2, seed + 1))[..., None]
    Z = z + 2.0 + rumple * (B.fbm(U / 80.0 + seed, Vv / 80.0, 2, seed + 2) - 0.5) * 2 * np.clip(d / 30.0, 0.25, 1.0)
    c0 = np.array([centre[0], centre[1], 0.0])
    P = c0 + ex * U[..., None] + ey * Vv[..., None] + UP * Z[..., None]
    quad_grid(mb(mat, piece), P, C)
    if fringe > 0:
        for sg in (-1, 1):
            for v in np.arange(-Wy / 2 + 3.0, Wy / 2 - 2.0, 5.0):
                a_ = c0 + ex * sg * Lx / 2 + ey * v + UP * (z + 1.6)
                e_ = a_ + ex * sg * fringe * rng.uniform(0.7, 1.1) + ey * rng.uniform(-6, 6) - UP * 1.0
                mb(mat, piece).add([a_ - ey * 1.4, a_ + ey * 1.4, e_ + ey * 1.1, e_ - ey * 1.1], l * rng.uniform(0.82, 1.0), quads=[(0, 1, 2, 3)])


def book(mb, rng, at, size=(125.0, 92.0, 30.0), *, yaw=0.0, cover=None, piece=0):
    """A closed book lying flat: two boards and a spine in a dull cloth, the pale block of its pages showing on three
    sides. ``at`` (x, n, up) the middle of its underside; ``size`` (length, width, thickness); ``cover`` a colour (default
    one of BOOK_COVERS: blue, brown, grey-green, ochre, never red). Returns its top's height."""
    Lx, Wy, T = size
    ex, ey, Rm = _yaw_frame(yaw)
    at = np.asarray(at, float)
    c = B.pick(rng, BOOK_COVERS, 1, 0.06)[0] if cover is None else B.hexc(cover) if isinstance(cover, str) else np.asarray(cover, float)
    cl = mb("cloth", piece)
    for h in (1.5, T - 1.5):
        A.box(cl, at + UP * h, (Lx, Wy, 3.0), c, R=Rm)
    A.box(cl, at - ey * (Wy / 2 - 2.0) + UP * T / 2, (Lx, 4.0, T), c * 0.9, R=Rm)
    A.box(cl, at + ey * 1.5 + UP * T / 2, (Lx - 8.0, Wy - 9.0, T - 6.0), B.hexc(PAPER) * rng.uniform(0.86, 0.98), R=Rm)
    return float(at[2] + T)


def book_stack(mb, rng, at, count=3, *, size=(125.0, 92.0, 30.0), yaw=0.0, piece=0):
    """``count`` closed books one on another (the filled ledgers), each a little askew and of its own size and colour.
    ``at`` (x, n, up) the middle of the lowest one's underside. Returns the stack's top."""
    z = float(at[2])
    for i in range(count):
        sz = (size[0] * rng.uniform(0.92, 1.05), size[1] * rng.uniform(0.92, 1.05), size[2] * rng.uniform(0.8, 1.15))
        z = book(mb, rng, (at[0] + rng.uniform(-6, 6), at[1] + rng.uniform(-6, 6), z), sz, yaw=yaw + rng.uniform(-0.14, 0.14), piece=piece)
    return z


def open_ledger(mb, rng, at, *, size=(220.0, 150.0), yaw=0.0, rows=11, filled=(1.0, 0.35), piece=0):
    """An open ledger lying on a desk: two pages swelling up from the gutter, RULED (``rows`` lines across each page and
    three column rules down it), with entries written down the first column as far as ``filled`` of each page (left,
    right). ``at`` (x, n, up) the middle of its underside; ``size`` (across both pages, along the gutter); ``yaw``
    radians: the direction ACROSS the pages, from east. The Bell Loft (the ledger of every offering). Returns its top."""
    Lx, Wy = size
    ex, ey, Rm = _yaw_frame(yaw)
    at = np.asarray(at, float)
    cl = mb("cloth", piece)
    A.box(cl, at + UP * 2.5, (Lx + 10.0, Wy + 10.0, 5.0), B.hexc("#3b4a5c") * rng.uniform(0.9, 1.05), R=Rm)
    paper = B.hexc(PAPER)
    ink, rule = B.hexc("#3a3f52"), B.hexc("#8b93a8")
    ys = np.array([-Wy / 2, Wy / 2])
    for sg, thick, fill in ((-1, 15.0, filled[0]), (1, 9.0, filled[1])):
        xs = sg * np.array([2.0, Lx * 0.13, Lx * 0.3, Lx / 2 - 2.0])
        hs = 5.0 + np.array([thick * 0.35, thick * 1.05, thick, thick * 0.72])
        A.box(cl, at + ex * sg * Lx * 0.26 + UP * (5.0 + thick * 0.36), (Lx / 2 - 6.0, Wy - 3.0, thick * 0.72), paper * 0.8, R=Rm)

        def S(x, y, lift=0.0, xs=xs, hs=hs, sg=sg):
            x = np.asarray(x, float)
            return at + ex * x[..., None] + ey * np.asarray(y, float)[..., None] + UP * (np.interp(sg * x, sg * xs, hs) + lift)[..., None]
        X, Y = np.meshgrid(xs, ys, indexing="ij")
        quad_grid(cl, S(X, Y), paper * rng.uniform(0.95, 1.0))
        xl = sg * np.linspace(Lx * 0.035, Lx / 2 - 9.0, 6)
        for k in range(rows):                                    # the ruled lines
            y = Wy / 2 - 16.0 - k * (Wy - 28.0) / max(rows - 1, 1)
            quad_grid(cl, np.stack([S(xl, np.full(6, y - 0.9), 0.5), S(xl, np.full(6, y + 0.9), 0.5)], 1), rule)
            if k / max(rows - 1, 1) < fill:                      # an entry in the first column, and its count in the last
                xa = Lx * 0.05 if sg > 0 else -Lx * 0.44
                xe = np.linspace(xa, xa + rng.uniform(0.09, 0.2) * Lx, 4)
                quad_grid(cl, np.stack([S(xe, np.full(4, y + 2.2), 0.7), S(xe, np.full(4, y + 5.0), 0.7)], 1), ink)
                xa2 = Lx * 0.42 if sg > 0 else -Lx * 0.09
                xe = np.linspace(xa2, xa2 + rng.uniform(0.02, 0.05) * Lx, 3)
                quad_grid(cl, np.stack([S(xe, np.full(3, y + 2.2), 0.7), S(xe, np.full(3, y + 5.0), 0.7)], 1), ink)
        for fx in (0.33, 0.4, 0.86):                             # the column rules
            x = sg * (Lx / 2) * fx + sg * 2.0
            yy = np.array([-Wy / 2 + 7.0, Wy / 2 - 7.0])
            quad_grid(cl, np.stack([S(np.full(2, x - 0.9), yy, 0.55), S(np.full(2, x + 0.9), yy, 0.55)], 1), rule * 0.9)
    return float(at[2] + 5.0 + 16.0)


def cloak_on_peg(mb, rng, at, out, *, length=420.0, width=190.0, colours=GREY_CLOTH, piece=0):
    """A cloak hung on a wooden peg in a wall: gathered at the peg, falling in a few deep folds, PLUMB (indoors things
    hang plumb, and that is how a room says it is sheltered). ``at`` (x, n, up) the peg's root on the wall; ``out`` the
    plan direction the wall looks; ``length`` and ``width`` the cloak's. The Bell Loft (the grey cloak)."""
    at = np.asarray(at, float)
    ou = unit(np.array([out[0], out[1], 0.0]))
    al = np.cross(UP, ou)
    B.tube(mb("wood", piece), [at - ou * 6.0, at + ou * 48.0 + UP * 9.0], [9.0, 7.0], B.pick(rng, POLE, 1, 0.05)[0] * 0.8, sides=6, rng=rng)
    top = at + ou * 36.0 + UP * 2.0
    c = B.pick(rng, list(colours), 1, 0.05)[0]
    # it hangs by one corner (a cloak hung by the middle of its hood, widening evenly below, is a hooded figure standing
    # against the wall): the cloth runs off to one side as it falls, its hem slants, its folds are deep and unequal
    u, v = np.meshgrid(np.linspace(-1, 1, 15), np.linspace(0, 1, 12))
    ph = rng.uniform(0, 6)
    sgn = 1.0 if rng.uniform() < 0.5 else -1.0
    hw = width / 2 * (0.1 + 0.9 * v ** 0.75)
    fold = 0.5 + 0.5 * np.cos(u * math.pi * 2.2 + ph + 1.4 * v)
    dep = -6.0 - 22.0 * v + 24.0 * fold * (0.25 + 0.75 * v)
    hem = (v > 0.99) * rng.uniform(-10, 8, v.shape)
    drop = length * v * (1.0 - 0.2 * sgn * u * v)
    P = top + al * (u * hw + sgn * 0.3 * width * v ** 1.3)[..., None] - UP * (drop + hem)[..., None] + ou * dep[..., None]
    quad_grid(mb("cloth", piece), P, c[None, None, :] * ((0.7 + 0.38 * fold) * (1.0 - 0.1 * v))[..., None])
    B.blobs(mb("cloth", piece), [top - UP * 12.0 + ou * 4.0], (width * 0.1, 14.0, 20.0), c * 0.92, rng, lump=0.12, rings=5, segs=8)


def telescope(mb, rng, at, aim, *, head=490.0, length=430.0, back=0.24, spread=78.0, cap=True, piece=0):
    """A Burmecian telescope on a tripod: a brass tube in three draws with rolled rims, two bands of blue leather on the
    big draw, a dark eyepiece, in a brass yoke on three pegged-pine legs; and its cloth cap hung from it on a cord.
    ``at`` (x, n, up) the floor under the tripod's head; ``aim`` the direction its far end points (east, north, up);
    ``head`` the yoke's height over the floor; ``length`` the tube's; ``back`` the share of it behind the yoke (the
    eyepiece's end); ``spread`` how far out the legs' feet stand. The Bell Loft. Returns {'head', 'eye', 'far'}."""
    at = np.asarray(at, float)
    aim = unit(np.asarray(aim, float))
    hd = at + UP * head
    eye, far = hd - aim * length * back, hd + aim * length * (1.0 - back)
    brass = B.pick(rng, BRASS, 3, 0.05)
    bm, wd = mb("brass", piece), mb("wood", piece)
    yaw = math.atan2(aim[1], aim[0])
    pine = B.pick(rng, POLE, 3, 0.05) * 0.86
    for k in range(3):
        a_ = yaw + math.pi + k * 2 * math.pi / 3
        ft = at + np.array([math.cos(a_), math.sin(a_), 0.0]) * spread
        B.tube(wd, [ft, hd - UP * 62.0 + (ft - at) * 0.1], [8.0, 11.0], pine[k], sides=6, rng=rng)
        B.lathe(bm, [(11.0, 0.0), (9.0, 14.0)], tuple(ft), brass[2] * 0.8, segs=8)
    B.lathe(bm, [(18.0, -74.0), (24.0, -62.0), (15.0, -52.0), (8.0, -30.0), (8.0, -8.0)], tuple(hd), brass[1], segs=12)
    sidev = unit(np.cross(aim, UP))
    for sg in (-1, 1):                                           # the yoke
        B.tube(bm, [hd - UP * 12.0 + sidev * sg * 8.0, hd - UP * 6.0 + sidev * sg * 30.0, hd + UP * 6.0 + sidev * sg * 30.0], 4.5, brass[1], sides=5)
    seg = ((0.0, 0.22, 15.0, 15.5), (0.22, 0.55, 21.0, 21.5), (0.55, 1.0, 27.0, 29.0))
    for i, (f0, f1, r0, r1) in enumerate(seg):
        B.tube(bm, [eye + (far - eye) * f0, eye + (far - eye) * f1], [r0, r1], brass[i], sides=14, cap=False)
        B.tube(bm, [eye + (far - eye) * (f1 - 0.015), eye + (far - eye) * f1], r1 + 2.6, brass[(i + 1) % 3] * 1.08, sides=14, cap=True)
    for fb in (0.64, 0.86):
        B.tube(mb("cloth", piece), [eye + (far - eye) * (fb - 0.035), eye + (far - eye) * (fb + 0.035)], 29.6, B.pick(rng, BLUE_CLOTH, 1, 0.05)[0], sides=14,
               cap=False)
    B.tube(mb("metal", piece), [eye - aim * 26.0, eye + aim * 2.0], [11.0, 15.0], B.hexc("#2c2a2c"), sides=10)
    B.tube(mb("dark", piece), [far - aim * 1.0, far + aim * 0.5], 25.0, B.hexc("#10121a"), sides=14)
    if cap:
        hp = eye + (far - eye) * 0.7 - UP * 27.0
        B.tube(mb("rope", piece), [hp, hp - UP * 58.0], 1.8, PALE_ROPE * 0.9, sides=3, cap=False)
        B.blobs(mb("cloth", piece), [hp - UP * 84.0], (27.0, 27.0, 32.0), B.pick(rng, UNDYED, 1, 0.04)[0], rng, lump=0.14, rings=6, segs=9)
        B.tube(mb("cloth", piece), [hp - UP * 60.0, hp - UP * 66.0], 12.0, B.pick(rng, BLUE_CLOTH, 1, 0.05)[0], sides=8, cap=False)
    return {"head": hd, "eye": eye, "far": far}


_SCRAPS = {
    # outlines in (right, up), each hung from (0, 0): a pauldron's plate, a helm's cheek piece, a lame (a bent strip), a scale
    "pauldron": [(-0.5, 0.0), (-0.47, -0.42), (-0.3, -0.78), (0.0, -0.95), (0.3, -0.78), (0.47, -0.42), (0.5, 0.0), (0.2, 0.08), (-0.2, 0.08)],
    "cheek": [(-0.28, 0.0), (-0.42, -0.4), (-0.3, -0.84), (-0.05, -1.0), (0.24, -0.8), (0.4, -0.46), (0.12, -0.3), (0.3, 0.0)],
    "lame": [(-0.5, 0.0), (-0.5, -0.4), (0.0, -0.48), (0.5, -0.5), (0.5, -0.06), (0.0, 0.02)],
    "scale": [(-0.5, 0.0), (-0.5, -0.6), (0.0, -1.0), (0.5, -0.6), (0.5, 0.0)],
}


def _scrap(mb_, kind, hang, size, right, up, colour, rng, *, bend=0.25):
    """One scrap of armour hung by its top edge at ``hang``: the outline ``kind`` of _SCRAPS at ``size``, bent a little
    across (a plate was made to fit a shoulder), rust where its colour was drawn rusty."""
    o = np.array(_SCRAPS[kind]) * size
    nrm = unit(np.cross(right, up))
    ctr = o.mean(0)
    pts = np.vstack([o, [ctr]])
    V = hang + right * pts[:, 0:1] + up * pts[:, 1:2] + nrm * (bend * size * ((pts[:, 0:1] / size) ** 2 - 0.12))
    n = len(o)
    cc = np.asarray(colour, float) * rng.uniform(0.82, 1.12, (n + 1, 1))
    mb_.add(V, cc, tris=[(k, (k + 1) % n, n) for k in range(n)], smooth=True)


def scrap_chimes(mb, rng, a, b, *, count=7, drop=(110.0, 330.0), size=(48.0, 96.0), sway=7.0, wind=WIND, colours=SCRAP, bar=True, piece=0):
    """Wind chimes made of old armour, hung on cords from a pole: a pauldron's plate, a helm's cheek piece, lames, strings
    of scales, no two alike or at one height, each turned and swung a little by the air (they hang just inside an arch, so
    they stir). THEY MUST READ AS SCRAP, NOT AS BELLS (STYLE.md: there are nine bells and no others): every piece is a
    flat plate hung by its edge, none a cup. ``a``, ``b`` (x, n, up) the pole's two ends; ``count`` how many cords;
    ``drop`` the range of a cord's length; ``size`` of a scrap; ``sway`` degrees the wind swings them; ``bar`` draws the
    pole. The Bell Loft. Returns the scraps' lowest point's height."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    al = unit(b - a)
    if bar:
        B.tube(mb("wood", piece), [a - al * 20.0, b + al * 20.0], [12.0, 10.0], B.pick(rng, POLE, 1, 0.05)[0] * 0.85, sides=7, rng=rng)
    w = unit(np.asarray(wind, float))
    kinds = ["pauldron", "cheek", "lame", "scales", "lame", "cheek", "scales", "pauldron"]
    lows = []
    for i in range(count):
        p = a + (b - a) * ((i + 0.5 + rng.uniform(-0.2, 0.2)) / count)
        ln = rng.uniform(*drop)
        sw = math.radians(sway * rng.uniform(0.2, 1.0))
        dn = unit(-UP * math.cos(sw) + w * math.sin(sw))
        q = p + dn * ln
        B.tube(mb("rope", piece), [p, q], 1.9, PALE_ROPE * 0.88, sides=3, cap=False)
        B.tube(mb("rope", piece), [p - UP * 9.0, p + UP * 9.0], 5.0, PALE_ROPE * 0.8, sides=5, cap=False)
        yw = rng.uniform(-0.9, 0.9)
        right = unit(al * math.cos(yw) + np.cross(UP, al) * math.sin(yw))
        up = unit(-dn)
        kind = kinds[(i + int(rng.integers(8))) % len(kinds)]
        sz = rng.uniform(*size)
        rust = B.hexc(RUST)
        c = lerp(B.pick(rng, list(colours), 1, 0.06)[0], rust, rng.uniform(0.0, 0.5) ** 2)
        if kind == "scales":
            k = int(rng.integers(3, 6))
            for j in range(k):
                _scrap(mb("metal", piece), "scale", q + dn * j * sz * 0.34, sz * 0.46, right, up, lerp(c, rust, 0.3 * rng.uniform()), rng, bend=0.3)
            lows.append(float((q + dn * (k * sz * 0.34 + sz * 0.3))[2]))
        else:
            _scrap(mb("metal", piece), kind, q, sz, right, up, c, rng, bend=0.3 if kind == "pauldron" else 0.12)
            if kind != "cheek":                                  # a row of rivet heads
                rv = q + up * (-0.2 * sz) + right * (np.linspace(-0.3, 0.3, 4) * sz)[:, None] + np.cross(right, up) * 2.0
                B.blobs(mb("metal", piece), rv, (2.6, 2.6, 2.6), c * 1.3, rng, lump=0.05, rings=3, segs=5)
            lows.append(float((q + dn * sz)[2]))
    return min(lows)


def tally_marks(mb, rng, origin, right, up, out, *, cols=4, rows=12, size=(30.0, 24.0), gap=(11.0, 9.0), last=None, colour="#d8d5cc", mat="dressed", piece=0):
    """Tally scratches on a wall: clusters of four upright strokes crossed by a fifth, in ``rows`` rows of ``cols``, read
    from the top left; ``last`` strokes (1 to 5) in the final cluster (None = a full one). ``origin`` (x, n, up) the top
    left corner on the wall's face, ``right``, ``up``, ``out`` the wall's frame (unit vectors: along it, up it, out of it);
    ``size`` a cluster's (width, height) and ``gap`` between clusters; ``colour`` the fresh scratch (paler than the
    stone). The Bell Loft (the days she has counted at the telescope's arch)."""
    o = np.asarray(origin, float) + np.asarray(out, float) * 0.9
    right, up = np.asarray(right, float), np.asarray(up, float)
    c = B.hexc(colour)
    V, Q = [], []

    def stroke(p0, p1, wd=1.5):
        ax = unit(p1 - p0)
        sd = np.cross(ax, np.asarray(out, float))
        base = len(V)
        V.extend([p0 - sd * wd, p0 + sd * wd, p1 + sd * wd, p1 - sd * wd])
        Q.append((base, base + 1, base + 2, base + 3))
    for r in range(rows):
        for q in range(cols):
            n = 5 if (last is None or r < rows - 1 or q < cols - 1) else int(last)
            p = o + right * (q * (size[0] + gap[0]) + rng.uniform(-2, 2)) - up * (r * (size[1] + gap[1]) + rng.uniform(-1.5, 1.5))
            for k in range(min(n, 4)):
                x = size[0] * (0.12 + 0.2 * k) + rng.uniform(-1.2, 1.2)
                stroke(p + right * x - up * rng.uniform(0, 3), p + right * (x + rng.uniform(-2, 2)) - up * (size[1] + rng.uniform(-3, 1)))
            if n >= 5:
                stroke(p - up * (size[1] * 0.72 + rng.uniform(-2, 2)), p + right * size[0] * 0.9 - up * (size[1] * 0.26 + rng.uniform(-2, 2)))
    if V:
        mb(mat, piece).add(np.array(V), c * rng.uniform(0.9, 1.0, (len(V), 1)), quads=Q, smooth=False)


def far_headland(mb, rng, outline, level, top, *, far=0.8, far_beds=1.0, swell=340.0, over=1500.0, band=(300.0, 760.0), relief=140.0,
                 facets=(1500.0, 4200.0), corner=320.0, step=90.0, batter=0.16, benches=(), bench_w=(150.0, 420.0), shade=None, value=1.0,
                 cap=True, cap_tone=1.0, cap_step=220.0):
    """One STEP of far cliffs standing in the Mist, seen from a height across it (the Bell Loft's view: the Gale Walk's
    cliffs stepping away, each further and bluer; any room that looks out at land thousands of units off): a block of
    the same bedded limestone with a level top, most of it gone into the air's colour, its beds kept as faint lines, its
    foot fading into the Mist over a long gradient so it has no outline there. Call it once per step, the nearest
    first, with ``far`` rising step by step (0.7, 0.78, 0.85...): that rise IS the stepping away.

    ``outline`` the block's plan outline [(east, north), ...], closed by itself, either way round: START IT AT THE BACK
    (the face's two ends meet there, and do not quite close); ``level`` the Mist's (``mist_sea``'s); ``top`` the
    block's top (up); ``far`` 0..1 how far gone into the air (``cliff``'s); ``far_beds`` how plainly its beds stay;
    ``swell`` ``mist_sea``'s; ``over`` the height over which it goes into the Mist's colour above the surface (a third
    to a half of its height); ``band`` its beds' thickness (a game pixel is 60 to 90 units out there: 300 and more);
    ``relief``, ``facets``, ``corner``, ``step``, ``batter``, ``benches``, ``bench_w``, ``shade``, ``value`` as ``cliff``;
    ``cap`` its top, a sheet in the lit rock's colour as far gone as the face (the camera looks down on it a little);
    ``cap_tone`` scales the top's colour; ``cap_step`` the top's mesh.
    Name points round its foot in ``mist_sea(feet=)`` (the returned Face's ``line``, every 1,500 or so). No vapour is
    put along its foot (ARTPASS.md: a row of lumps along a far face is a white bank). Returns the ``Face``."""
    p = np.asarray(outline, float)[:, :2]
    area = 0.5 * float(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]))
    if area < 0:                                                 # walked anticlockwise, the face looks to the right
        p = p[::-1]
    line = np.vstack([p, p[:1]])
    foot = level - 400.0
    per = float(np.sum(np.linalg.norm(np.diff(line, axis=0), axis=1)))
    st = strata(rng, top - foot + 400.0, per, band=band, joint=(2500.0, 7000.0), unjointed=0.85, out=(-60.0, 80.0), joint_depth=70.0, joint_width=48.0,
                warp=10.0, pinch=18.0)
    face = cliff(mb, rng, line, foot, top, side="right", batter=batter, st=st, benches=benches, bench_w=bench_w, relief=relief, facets=facets,
                 corner=corner, step=step, lichen=0.0, streaks=0.0, mist=mist_fade(level, swell, over=over), shade=shade, value=value,
                 pin_top=min(260.0, 0.3 * (top - foot)), far=far, far_beds=far_beds)
    if cap:
        inset = batter * (top - foot) - 12.0                   # the face's own top edge (its rounded line, leaned back), lapped by 12
        poly = (face.line - face.nrm * inset)[:-2]
        seed = int(rng.integers(1000))

        def colour(X, N):
            m = B.fbm(X / 900.0 + seed, N / 900.0, 3, seed)[..., None]
            return lerp(B.hexc(LIME_BEDS[0]), B.hexc(LIME_BEDS[3]), m) * (0.9 + 0.2 * B.fbm(X / 260.0, N / 260.0 + 3, 2, seed + 1))[..., None] * cap_tone * value

        def uv(X, N):
            fr = np.broadcast_to(np.asarray(far(X, N) if callable(far) else far, float), np.shape(X))
            return np.stack([np.ones(np.shape(X)), fr], -1)
        plan_floor(mb, poly, top + 2.0, colour, step=cap_step, uv=uv, mat="rock")
    return face


def far_signal_tower(mb, rng, at, *, front=(-1.0, 0.0), aim=None, deck=700.0, far=0.45, thick=2.0, pennant=(430.0, 120.0), glint=80.0,
                     wind=WIND, red=1.0, glass="#dfe5ea", cloth=None, piece=0):
    """The Signal Tower seen from MILES off, a dozen game pixels tall (the Bell Loft's arches; STYLE.md's table: 'tiny,
    blue with distance'): ``signal_tower``'s own proportions (the legs 380 out at the ground and 230 at the top, three
    tiers of cross-bracing, the deck 700 up with the ship's bulwark on three sides, the mirror 410 across on its yoke,
    the pole on the deck's back-left corner 580 tall), but every member ``thick`` times its true size, because at 80
    units to the game pixel a true 50-unit leg is not drawn at all; and with no ladder, no signal mast and NO HOIST OF
    FLAGS (the near tower's hoists carry a second and a third red flag; from here the pennant is THE ONLY RED).

    ``at`` (x, n, up) the ground at its middle; ``front`` the plan direction its ladder face looks; ``aim`` the plan
    direction the mirror faces (default: ``front`` turned a little to its left; from the Bell Loft give the direction
    back to the camera, so it glints); ``deck`` the deck's height; ``far`` 0..1 how far its timber has gone into the
    air's colour (0.45: a dark blue-grey lattice, plainly darker than the Mist behind it); ``thick`` the members'
    scale; ``pennant`` (length, height at the hoist) of the red pennant streaming downwind from the pole's head, in
    FRESH red, untinted (it is the one thing out there that is not the air's colour). IT GLOWS in that red, as the Mist
    glows in its lavender (the 'pane' material, ``red`` times the Mist's own light): every flag streams the way the
    shadows point, so the sun only grazes it, and lit it came out a dark maroon thread; ``glint`` the radius of the
    spark on the mirror (0 = none); ``glass`` the mirror's own colour (nearer than 40,000 the default is a white ball:
    give it the sky's blue-grey and keep the spark small); ``cloth`` the pennant's colour as linear (r, g, b), ALX_RED when
    None (a grade that scales saturation hard, as a grey stone interior's does, takes ALX_RED to the gamut's edge: give
    it a greyer red and measure what comes out).
    Returns {'mirror' (its centre), 'hoist' (the pennant's), 'tip' (the pennant's end), 'top' (the pole's head)}."""
    at = np.asarray(at, float)
    ez = -unit(np.array([front[0], front[1], 0.0]))
    ex = np.array([ez[1], -ez[0], 0.0])
    air = B.hexc("#b9b8cc")

    def tint(c, k=1.0):
        return lerp(np.asarray(c, float), air, far * k)

    def L(x, z, h):
        return at + ex * x + ez * z + UP * h
    bhw, thw = 380.0, 230.0
    leg_top = deck - 60.0
    wood, paint = mb("wood", piece), mb("paint", piece)
    dark = B.pick(rng, RIB, 6, 0.05) * 0.8

    def leg(sx, sz, h):
        hw = bhw + (thw - bhw) * min(max(h / leg_top, 0.0), 1.0)
        return L(sx * hw, sz * hw, h)
    for sx in (-1, 1):
        for sz in (-1, 1):
            timber(wood, [leg(sx, sz, -40.0), leg(sx, sz, leg_top)], 52.0 * thick, 52.0 * thick, tint(dark[0]), up=ex * sx, rng=rng)
    faces = (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1)))
    levels = (0.0, 230.0, 440.0, leg_top)
    for lv in levels[1:]:
        for c1, c2 in faces:
            timber(wood, [leg(*c1, lv), leg(*c2, lv)], 26.0 * thick, 34.0 * thick, tint(dark[1]), rng=rng)
    for h0, h1 in zip(levels[:-1], levels[1:]):
        for c1, c2 in faces:
            for pa, pb in (((c1, h0 + 20), (c2, h1 - 20)), ((c2, h0 + 20), (c1, h1 - 20))):
                timber(wood, [leg(*pa[0], pa[1]), leg(*pb[0], pb[1])], 18.0 * thick, 24.0 * thick, tint(dark[2]), rng=rng)
    dhw = thw + 70.0
    A.box(paint, L(0, 0, deck - 30.0), (2 * dhw + 30.0, 2 * dhw + 30.0, 70.0), tint(B.pick(rng, SILVER, 1, 0.04)[0] * 0.8), R=np.stack([ex, ez, UP], -1))
    pink = tint(lerp(B.pick(rng, HULL_PINK, 1, 0.04)[0], B.hexc(SILVER[0]), 0.65) * 0.86)   # (all pink, it read as a red tower)
    par = 230.0
    for c1, c2 in faces[1:]:                                       # the bulwark on three sides, open at the front
        pa, pb = L(c1[0] * dhw, c1[1] * dhw, deck + par / 2), L(c2[0] * dhw, c2[1] * dhw, deck + par / 2)
        timber(paint, [pa, pb], 16.0 * thick, par, pink, rng=rng)
    # the mirror on its yoke
    a_ = unit(np.array([aim[0], aim[1], 0.0])) if aim is not None else unit(-ez * 0.94 + ex * 0.35)
    mu = np.cross(UP, a_)
    tilt = math.radians(8.0)
    mn = a_ * math.cos(tilt) + UP * math.sin(tilt)
    mv = np.cross(mn, mu)
    mc = L(0, 30, deck + 370)
    r_out, r_gl = 205.0, 175.0
    yk = r_out + 40.0
    for s in (-1, 1):
        b_ = mc + mu * s * yk
        timber(wood, [b_ - UP * 370, b_ + UP * 50], 30.0 * thick, 30.0 * thick, tint(dark[3]), up=a_, rng=rng)
    th = np.linspace(0, 2 * math.pi, 21)[:-1]
    rim = mc + (np.cos(th)[:, None] * mu + np.sin(th)[:, None] * mv) * r_out
    wood.add(np.vstack([rim - mn * 40, rim, [mc - mn * 40]]), tint(dark[4]),
             quads=[(k, (k + 1) % 20, 20 + (k + 1) % 20, 20 + k) for k in range(20)], tris=[((k + 1) % 20, k, 40) for k in range(20)])
    gl = mc + mn * 4 + (np.cos(th)[:, None] * mu + np.sin(th)[:, None] * mv) * r_gl
    mb("glass", piece).add(np.vstack([gl, [mc + mn * 4]]), tint(B.hexc(glass), 0.5), tris=[(k, (k + 1) % 20, 20) for k in range(20)])
    if glint > 0:
        B.blobs(mb("flame", piece), [mc + mn * 10 + mv * r_gl * 0.35 - mu * r_gl * 0.25], (glint, glint, glint), B.hexc("#fff6e0") * 0.75, rng, lump=0.05,
                rings=5, segs=8)
    # the pole on the deck's back-left corner, and the pennant: the one red
    fp = L(-dhw + 26, dhw - 26, deck - 20)
    top = fp + UP * 600
    B.tube(wood, [fp, top], [14.0 * thick, 10.0 * thick], tint(B.pick(rng, SPAR, 1, 0.04)[0] * 0.7), sides=6, rng=rng)
    w = unit(np.asarray(wind, float))
    hoist = top - UP * (pennant[1] / 2 + 10.0)
    s = np.linspace(0, 1, 9)
    ctr = hoist + w * (pennant[0] * s)[:, None] - UP * (pennant[0] * 0.12 * s ** 1.6)[:, None] + np.cross(UP, w) * (pennant[0] * 0.04 * np.sin(s * 8) * s)[:, None]
    hh = pennant[1] / 2 * (1 - 0.55 * s)
    quad_grid(mb("pane", piece), np.stack([ctr - UP * hh[:, None], ctr + UP * hh[:, None]], 1), (B.hexc(ALX_RED) if cloth is None else np.asarray(cloth, float)) * LIGHT * red)
    return {"mirror": mc, "hoist": hoist, "tip": ctr[-1], "top": top}


# ---------------------------------------------------------------------------------------------------------------------
# THE FAR VIEW, AGAIN (the Bell Loft's follow-up). The first view was drawn with the builders above and read wrong at
# game size: far_headland's steps as tree stumps (a round drum, a level top with a rim, even upright streaks), all of
# one tone; mist_sea's puffs, seen at a grazing angle, as rows of crescents (snow drifts); tally_marks' grid as a
# lattice. These three are what a room that looks OUT across the Mist at things miles off should start from.
def _inside_dist(X, N, poly):
    """The signed distance from (X, N) (arrays) to a closed plan polygon: positive inside it."""
    p = np.asarray(poly, float)[:, :2]
    d = path_dist(X, N, np.vstack([p, p[:1]]))
    inside = np.zeros(np.shape(X), bool)
    for (ax, an), (bx, bn) in zip(p, np.roll(p, -1, axis=0)):
        if an == bn:
            continue
        inside ^= ((an > N) != (bn > N)) & (X < (bx - ax) * (N - an) / (bn - an) + ax)
    return np.where(inside, d, -d)


def far_crags(mb, rng, outline, level, top, *, far=0.7, air=1.0, swell=340.0, over=700.0, rough=0.2, drop=0.4, lean=(0.0, 0.0),
              wall=(240.0, 620.0), notch=0.5, flat=(), bed=(240.0, 520.0), step=110.0, tone=1.0, value=1.0, mat="rock", beds=0.2, shade=0.0):
    """One STEP of far cliffs standing in the Mist, seen from a height across it at 40 to 80 units to the game pixel: a
    crag with a BROKEN outline and an UNEVEN top (a height field, not a block: no level top, no rim, no upright
    joints), lit by the sun, most of it gone into the air's colour, its foot gone into the Mist's. Call it once per
    step, the nearest first, with ``far`` rising and ``air`` falling step by step: THAT is the stepping away (the first
    view's steps all took the same glow, and the furthest was as dark as the nearest).

    ``outline`` its plan outline [(east, north), ...], closed by itself, either way round (it is broken up by
    ``rough``: draw the mass, not the bays); ``level`` the Mist's (``far_mist``'s, ``mist_sea``'s); ``top`` its highest
    point (up); ``far`` 0..1 how much of it is the air's glow (0.5 a near step, 0.8 the last); ``air`` 0..1 WHICH glow:
    1 the colour of far rock (FAR_AIR, darker and bluer than the Mist), 0 the Mist's own colour: lower it step by
    step and each step is paler and nearer the Mist than the one in front; ``swell`` the Mist's; ``over`` the height
    over which its foot goes into the Mist's colour above the surface; ``rough`` how far the outline's bays and spurs
    go, as a fraction of its size (the square root of its plan area); ``drop`` how far below ``top`` its lowest top
    lies, as a fraction of its height (0.4: a skyline that falls and climbs by two fifths); ``lean`` (east, north) the
    top's fall along that plan direction, in ``drop``s per size (the end toward it is lower); ``wall`` (steepest,
    gentlest) the plan width its sides take to climb (a cliff 240, a scree 620); ``notch`` 0..1 how deep gullies cut
    into its edge; ``flat`` [(x, n, radius)] places held at ``top`` and level (where something stands on it: the
    Signal Tower); ``bed`` (min, max) its beds' thickness, kept as faint level lines on its sides; ``step`` the mesh;
    ``tone`` scales its rock: a number, or (r, g, b) to cool it (warm limestone in the sun at ``far`` 0.5 came out with red
    its largest channel: far rock keeps blue largest); ``value`` scales it as the room's Mist value does; ``beds`` how
    dark its beds' lines go (0.2, faint); ``shade`` 0..1 darkens its gullies and the walls that face away east, in the
    rock's own colour (0: none; the Bell Loft's stronger pass: at ``far`` 0.6 a wall was two tones).
    Returns {'feet': [(x, n, radius)] for the Mist's ``feet``, 'size', 'top': (x, n, up) its highest point}."""
    p = np.asarray(outline, float)[:, :2]
    c0 = p.mean(0)
    R = float(np.sqrt(abs(0.5 * np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]))))
    pad = 2.0 * rough * R + 3 * step
    xs = np.arange(p[:, 0].min() - pad, p[:, 0].max() + pad + step, step)
    ns = np.arange(p[:, 1].min() - pad, p[:, 1].max() + pad + step, step)
    X, N = np.meshgrid(xs, ns)
    seed = int(rng.integers(1000))
    d = _inside_dist(X, N, p)
    d = d + 2.0 * rough * R * (1.2 * (B.fbm(X / (0.9 * R) + seed, N / (0.9 * R), 2, seed) - 0.5)
                               + 0.8 * (B.fbm(X / (0.33 * R), N / (0.33 * R) + seed, 2, seed + 3) - 0.5)
                               + 0.45 * (B.fbm(X / (0.13 * R) + 2, N / (0.13 * R) + seed, 2, seed + 4) - 0.5))
    w = wall[0] + (wall[1] - wall[0]) * B.fbm(X / (0.5 * R) + 3, N / (0.5 * R), 2, seed + 11)
    gully = (1.0 - np.abs(2.0 * B.fbm(X / (0.26 * R) + 7, N / (0.26 * R) + seed, 2, seed + 13) - 1.0)) ** 3
    d = d - notch * w * 1.6 * gully
    broad = B.fbm(X / (0.8 * R) + 5, N / (0.8 * R) + seed, 3, seed + 5)
    crest = (1.0 - np.abs(2.0 * B.fbm(X / (0.42 * R) + seed, N / (0.42 * R) + 9, 2, seed + 9) - 1.0)) ** 2
    ln = np.asarray(lean, float)
    spire = (1.0 - np.abs(2.0 * B.fbm(X / (0.17 * R) + 4, N / (0.17 * R) + seed, 2, seed + 15) - 1.0)) ** 4
    low = np.clip(0.2 + 1.5 * (broad - 0.3) - 0.5 * crest - 0.4 * spire + 0.12 * (B.fbm(X / (0.07 * R), N / (0.07 * R) + 1, 2, seed + 17) - 0.5)
                  + ((X - c0[0]) * ln[0] + (N - c0[1]) * ln[1]) / max(R, 1.0), 0.0, 1.0)
    for (fx, fn, fr) in flat:
        g = smooth(np.clip(1.0 - (np.hypot(X - fx, N - fn) - fr) / (0.8 * fr), 0, 1))
        low = low * (1 - g)
        d = np.maximum(d, (fr + 1.2 * w - np.hypot(X - fx, N - fn)) * g)        # and the ground under it is not cut away
    on = d > w
    if on.any():
        low = np.clip(low - low[on].min(), 0.0, 1.0)                           # its highest ground stands at ``top``
    hf = 1.0 - drop * low
    prof = smooth(np.clip(d / w, 0, 1))
    base = level - 220.0
    Z = base + (top - base) * hf * prof
    # its rock: pale limestone, faint level beds on its sides
    m = B.fbm(X / 900.0 + seed, N / 900.0, 3, seed)[..., None]
    C = lerp(B.hexc(LIME_BEDS[0]), B.hexc(LIME_BEDS[3]), m) * (0.92 + 0.16 * B.fbm(X / 260.0, N / 260.0 + 3, 2, seed + 1))[..., None]
    bt = float(rng.uniform(*bed))
    line = (0.5 + 0.5 * np.cos(2 * math.pi * (Z + 60.0 * (B.fbm(X / 1200.0, N / 1200.0, 2, seed + 2) - 0.5)) / bt)) ** 6
    C = C * (1.0 - beds * line * 4.0 * prof * (1.0 - prof))[..., None] * np.asarray(tone, float) * value
    if shade:
        east = np.clip(np.gradient(Z, xs, axis=1) / 1.5, 0.0, 1.0)            # a wall falling east: away from the sun
        C = C * (1.0 - shade * np.clip(0.55 * gully * (d < 2.5 * w) + 0.6 * east, 0.0, 0.85))[..., None]
    z_rock, z_mist = mist_fade(level, swell, over=over)
    f = 1.0 - smooth(np.clip((Z - z_mist) / (z_rock - z_mist), 0, 1))          # 1 in the Mist, 0 clear of it
    uv = np.stack([air * (1.0 - f), far + (1.0 - far) * f], -1)
    quad_grid(mb(mat, 0), np.stack([X, N, Z], -1), C, uv=uv)
    k = int(np.argmax(Z))
    feet = [(float(a[0]), float(a[1]), 0.5 * R) for a in p[::max(1, len(p) // 6)]] + [(float(c0[0]), float(c0[1]), 0.8 * R)]
    return {"feet": feet, "size": R, "top": (float(X.ravel()[k]), float(N.ravel()[k]), float(Z.ravel()[k]))}


def far_mist(mb, rng, level, box, *, eye=(0.0, -5000.0), swell=340.0, feet=(), cell=(5200.0, 9000.0), crease=0.3, top=0.2,
             thin=(34000.0, 70000.0), faint=0.3, band=2.5, far=(30000.0, 72000.0), pale=0.6, step=260.0, haze="#cfd0e2", value=1.0,
             mat="mist", relief=0.0, ridge=0.0):
    """The Mist's surface seen MILES off at a grazing angle (through an opening, from a tower: the Bell Loft's arches): a
    level floor of cloud with broad, soft, irregular swells PAINTED on it, drawn out sideways and fainter with
    distance (bands at the top of the opening), paler with distance. No puffs: ``mist_sea``'s round puffs, each with
    its lit side and its lee, are right from above and from near; edge-on, miles off, every one is a closed crescent
    with a dark underside, and rows of them are snow drifts or dunes.

    ``level`` its height (the surface lies at the height ``mist_sea`` holds round a foot, so ``mist_fade`` and
    ``far_crags`` meet it with no line); ``box`` (x0, n0, x1, n1) what it covers; ``eye`` the camera's plan position;
    ``swell`` as ``mist_sea`` (it sets the surface's height and the little relief there is); ``feet`` [(x, n, radius)]
    where rock stands in it: plain there; ``cell`` (east-west, north-south) a swell's size at the near end;
    ``crease``, ``top`` how far its darker and lighter parts go toward ``mist_deep`` and ``mist_top`` (0..1; keep the
    darkest twentieth within a dozen levels of the median: 0.3 and 0.2); ``thin`` (from, to) the distances over which
    the swells fade to ``faint`` of their strength and are drawn out ``band`` times sideways; ``far`` (from, to) the
    distances over which it goes ``pale`` of the way to ``haze``; ``step`` the mesh east-west; ``value`` scales it.
    ``relief`` (0: none, the default) SHADES the swells as rolls (the Bell Loft's stronger pass: painted alone they
    were a quiet floor): the swell field taken as a height, its faces toward the camera (south) lit and its backs
    darker, ``relief`` of the way, so each swell is a pale front over a lavender trough; ``ridge`` 0..1 sharpens the
    swells' tops into crests (1 - |2a - 1|).
    Returns {'level', 'foot', 'fade'} as ``mist_sea`` does."""
    x0, n0, x1, n1 = box
    t = np.linspace(0, 1, int(120 + (n1 - n0) / 300.0))
    ns = n0 + (n1 - n0) * t ** 1.7
    xs = np.arange(x0, x1 + step, step)
    X, N = np.meshgrid(xs, ns)
    seed = int(rng.integers(1000))
    D = np.hypot(X - eye[0], N - eye[1])
    g = smooth(np.clip((D - thin[0]) / (thin[1] - thin[0]), 0, 1))
    wx = 900.0 * (B.fbm(X / 5000.0 + 9, N / 5000.0, 2, seed + 7) - 0.5)
    wn = 900.0 * (B.fbm(X / 5000.0, N / 5000.0 + 9, 2, seed + 8) - 0.5)
    sx = cell[0] * (1.0 + (band - 1.0) * g)
    a = B.fbm((X + wx) / sx + seed, (N + wn) / cell[1], 3, seed)
    b = B.fbm((X - wx) / (0.42 * sx) + 5, (N - wn) / (0.5 * cell[1]) + seed, 2, seed + 3)
    if ridge:
        a = (1.0 - ridge) * a + ridge * (1.0 - np.abs(2.0 * a - 1.0))
    tone = np.clip(3.2 * (0.72 * a + 0.28 * b - 0.5), -1, 1)
    if relief:
        face = -np.gradient(0.72 * a + 0.28 * b, ns, axis=0) * cell[1]       # its fall toward the camera, per swell
        face = face / max(float(np.percentile(np.abs(face), 90)), 1e-6)
        tone = np.clip((1.0 - relief) * tone + relief * np.clip(face, -1, 1), -1, 1)
    tone = tone * (1.0 - (1.0 - faint) * g)
    calm = np.zeros(X.shape)
    for (fx, fn, fr) in feet:
        calm = np.maximum(calm, smooth(np.clip(1 - (np.hypot(X - fx, N - fn) - fr) / (1.5 * fr), 0, 1)))
    tone = (tone * (1 - calm))[..., None]
    C = np.where(tone < 0, lerp(col("mist"), col("mist_deep"), crease * -tone), lerp(col("mist"), col("mist_top"), top * tone))
    f = np.clip((D - far[0]) / (far[1] - far[0]), 0, 1) ** 0.8
    C = lerp(C, B.hexc(haze), (pale * f)[..., None]) * value
    quad_grid(mb(mat, 0), np.stack([X, N, level + _FOOT * swell + 0.2 * swell * tone[..., 0]], -1), C)
    return {"level": level, "foot": level + _FOOT * swell, "fade": mist_fade(level, swell)}


def hand_tally(mb, rng, origin, right, up, out, rows=((5, 5, 5), (5, 5, 3)), *, size=(64.0, 60.0), gap=22.0, lead=24.0, wander=5.0,
               stroke=3.4, colour="#dfe3e4", mat="dressed", piece=0):
    """Tally scratches made BY A HAND OVER MANY DAYS, to read at game size: a few large clusters of four upright
    strokes with a long fifth across them, uneven in size and spacing, in one or two lines that wander. (``tally_marks``
    lays fifteen equal clusters in a grid: at a game pixel to seven units that is a lattice, the shadow of a screened
    window.) A stroke must be a game pixel wide and a pixel from the next: at 6.8 units to the pixel the defaults give
    strokes 6.8 wide, 14 apart, 60 tall.

    ``origin`` (x, n, up) the first line's top left on the wall's face; ``right``, ``up``, ``out`` the wall's frame (unit
    vectors: along it, up it, out of it); ``rows`` the strokes in each cluster, line by line (5 = four and the cross
    stroke; fewer = that many uprights); ``size`` a cluster's (width, height), each drawn 0.8 to 1.25 of it; ``gap``
    between clusters (0.6 to 1.7 of it); ``lead`` between lines; ``wander`` how far a line's foot drifts from cluster to
    cluster; ``stroke`` a stroke's half width; ``colour`` the scratch (paler than the stone).
    Returns [(left, right, top, bottom)] per cluster, measured along ``right`` and ``up`` from ``origin``."""
    o = np.asarray(origin, float) + np.asarray(out, float) * 0.9
    right, up, out = np.asarray(right, float), np.asarray(up, float), np.asarray(out, float)
    c = B.hexc(colour)
    V, Q, boxes = [], [], []

    def line(p0, p1, wd):
        sd = np.cross(unit(p1 - p0), out)
        base = len(V)
        V.extend([p0 - sd * wd, p0 + sd * wd, p1 + sd * wd * 0.8, p1 - sd * wd * 0.8])
        Q.append((base, base + 1, base + 2, base + 3))
    y = 0.0
    for r, row in enumerate(rows):
        x = float(rng.uniform(0.0, 0.5 * gap)) + r * float(rng.uniform(-0.4, 0.6)) * gap
        dy = 0.0
        hmax = 0.0
        for n in row:
            wd, ht = size[0] * float(rng.uniform(0.8, 1.25)), size[1] * float(rng.uniform(0.8, 1.2))
            slant = float(rng.uniform(-0.1, 0.14)) * ht
            dy += float(rng.normal(0.0, wander))
            p = o + right * x - up * (y + dy)
            for k in range(min(int(n), 4)):
                xk = wd * (0.1 + 0.22 * k) + float(rng.uniform(-0.03, 0.03)) * wd
                line(p + right * (xk + slant) - up * float(rng.uniform(0.0, 0.1)) * ht, p + right * xk - up * ht * float(rng.uniform(0.9, 1.05)),
                     stroke * float(rng.uniform(0.9, 1.1)))
            if n >= 5:
                line(p - right * 0.14 * wd - up * ht * float(rng.uniform(0.7, 0.82)), p + right * 1.04 * wd - up * ht * float(rng.uniform(0.2, 0.32)),
                     stroke * 1.15)
            boxes.append((x - 0.14 * wd, x + 1.04 * wd, -(y + dy), -(y + dy + ht * 1.05)))
            x += wd + gap * float(rng.uniform(0.6, 1.7))
            hmax = max(hmax, ht)
        y += hmax * 1.05 + lead * float(rng.uniform(0.8, 1.3))
    if V:
        mb(mat, piece).add(np.array(V), c * rng.uniform(0.92, 1.0, (len(V), 1)), quads=Q, smooth=False)
    return boxes


# =========================================================================== THE RAIN HALL'S KIT (the Rain Hall, M3)
# Made by the Rain Hall (M3), the second interior and the first WET one: a dim hall carved in the rock, one shaft of
# daylight, small lamps, standing water. Used there; the Captain's Quarters (shafts through its five windows, a pallet,
# a lamp), the Windpipe (shafts through the roof's slots, a worn frieze, wet rock) and any room with a puddle kept on
# purpose may take what they need.
#   the wet          mat_wet_stone ('wetstone': stone whose shine a builder paints, uv.x = how wet), mat_drop ('drop': a
#                    falling drop, bright by itself), rain_materials (a scene adds them), still_pools (puddles as a
#                    field for pool_sheet, wherever a room wants them), pebble_ring (a puddle kept on purpose: pale
#                    pebbles round its own outline), leaf_boat, water_sheet (still water in a basin, the rings where
#                    drops land), drip_line (a line of falling drops), dampen (tint what is built where it is damp),
#                    wall_runs (water's runs down a wall)
#   the shrine       stone_basin (a long stone slot, its rim worn where people sit), stone_post (a Burmecian pillar),
#                    trough (a timber channel), bronze_pipe, bronze_stain, hung_bell (a lesser bell hung INDOORS: its
#                    strip's ends hang plumb)
#   carving          worn_frieze (the monks' hooded figures, a band of them, worn), rain_wheel (the monks' wheel with the
#                    Burmecian rain cut over it and rubbed with blue)
#   a household      alcove_back (the back of a sleeping niche behind an ``arcade_wall`` opening), pallet, folded_blanket,
#                    toy_spear, bowl_lamp (a brass bowl with a flame: give it a random stream of its own)
#   the light        shaft_spec (ONE SHAFT OF DAYLIGHT as a layer: what ``art.py shaft`` draws, a glow in the air that
#                    is the same over a walker as over the wall behind him, and no haze volume), shaft_mirror (the same
#                    shaft seen only by reflections: the puddles hold it), sun_screen (a wall the light alone sees, with
#                    the one hole the shaft comes in at)
WET_TIMBER = ["#716c64", "#68635c", "#7a756c", "#605c56"]        # a trough's timber: old pine, soaked grey-dark
PEBBLE = ["#b6b9bf", "#c1c3c7", "#aaaeb5", "#c9c9c6", "#a6abaf", "#bbbdb9"]   # pale pebbles, picked for their paleness
STRAW = ["#b5aa8a", "#aa9f80", "#bfb494"]                        # a straw pallet's ticking, greyed
RAIN_BLUE = "#3a6ea6"                                            # the blue rubbed into the Burmecians' cuts


def mat_wet_stone(name="wetstone", dry=0.88, wet=0.14, bump=0.5):
    """Stone whose WETNESS A BUILDER PAINTS: the vertex colour is the stone, uv.x (0..1) how wet it is there: dry it is
    as rough as 'dressed' (``dry``), wet it shines (roughness ``wet``) and its grain goes smooth, so a lamp or a shaft
    stands in it as a soft streak. The colour is not darkened here: darken a wet place in the vertex colour (a wet
    stone is darker AND shinier). Only geometry that sets uv on purpose belongs in it (``plan_floor(uv=)``,
    ``stone_basin``): ``B.tube`` and ``A.box`` write uv of their own. The Rain Hall (its flags, the basin's rim)."""
    m, nt, out = B._mat(name)
    L = nt.links.new
    colr = B._n(nt, "ShaderNodeAttribute", attribute_name="Col")
    uv = B._n(nt, "ShaderNodeUVMap")
    sep = B._n(nt, "ShaderNodeSeparateXYZ")
    L(uv.outputs["UV"], sep.inputs["Vector"])
    geo = B._n(nt, "ShaderNodeNewGeometry")
    nz = B._n(nt, "ShaderNodeTexNoise")
    B._inp(nz, "Scale", 9.0); B._inp(nz, "Detail", 6.0); B._inp(nz, "Roughness", 0.6)
    L(geo.outputs["Position"], nz.inputs["Vector"])
    r = B._n(nt, "ShaderNodeMapRange")
    B._inp(r, "From Min", 0.36); B._inp(r, "From Max", 0.64); B._inp(r, "To Min", 0.8); B._inp(r, "To Max", 1.12)
    L(nz.outputs[0], r.inputs["Value"])
    mix = B._n(nt, "ShaderNodeVectorMath", operation="SCALE")
    L(colr.outputs["Color"], mix.inputs[0]); L(r.outputs["Result"], mix.inputs["Scale"])
    b = B._principled(nt, dry, 0.5)
    L(mix.outputs["Vector"], b.inputs["Base Color"])
    rr = B._n(nt, "ShaderNodeMapRange")
    B._inp(rr, "From Min", 0.0); B._inp(rr, "From Max", 1.0); B._inp(rr, "To Min", dry); B._inp(rr, "To Max", wet)
    L(sep.outputs["X"], rr.inputs["Value"])
    L(rr.outputs["Result"], b.inputs["Roughness"])
    st = B._n(nt, "ShaderNodeMath", operation="MULTIPLY_ADD")                 # the grain's relief: all of it dry, a sixth wet
    L(sep.outputs["X"], st.inputs[0]); st.inputs[1].default_value = -0.84 * bump; st.inputs[2].default_value = bump
    bp = B._n(nt, "ShaderNodeBump")
    B._inp(bp, "Distance", 0.02)
    L(st.outputs["Value"], bp.inputs["Strength"])
    L(nz.outputs[0], bp.inputs["Height"])
    L(bp.outputs["Normal"], b.inputs["Normal"])
    L(b.outputs["BSDF"], out.inputs["Surface"])
    return m


def dampen(batches, where, *, tint=(0.5, 0.56, 0.6), strength=0.75):
    """DARKEN AND COOL WHAT IS ALREADY BUILT, where it is damp: every vertex colour in ``batches`` (the scene's batches:
    ``[mb('dressed')]``) is multiplied toward ``tint`` by ``strength`` times ``where(x, n, up)`` (arrays -> 0..1). The
    blocks keep their own tones and their joints, which paint laid over them would hide; a block is tinted corner by
    corner, so the damp fades across it. Call it when the walls are built and before anything that should stay dry goes
    into the same batch (it tints all that is in the batch by then). For a wall whose builder has no ``damp=`` of its
    own (``arcade_wall``). The Rain Hall: the feet of its walls, its corners, under the roof's joints."""
    t = np.asarray(tint, float)
    for m in batches:
        for i, (v, c) in enumerate(zip(m.V, m.C)):
            w = np.clip(np.asarray(where(v[:, 0].astype(float), v[:, 1].astype(float), v[:, 2].astype(float)), float), 0, 1) * strength
            m.C[i] = (c * (1.0 - w[:, None] * (1.0 - t[None, :]))).astype(np.float32)


def mat_drop(name="drop", glow=0.5):
    """A falling drop of water, or a bead of it: glossy, and bright BY ITSELF (``glow`` of its vertex colour), because
    a drop is a lens that gathers the room's light and in a dim hall it is the lightest thing there. In the sun it is
    lit on top of that. The Rain Hall's drips."""
    m, nt, out = B._mat(name)
    L = nt.links.new
    colr = B._n(nt, "ShaderNodeAttribute", attribute_name="Col")
    b = B._principled(nt, 0.08, 0.6)
    L(colr.outputs["Color"], b.inputs["Base Color"])
    e = nt.nodes.new("ShaderNodeEmission")
    L(colr.outputs["Color"], e.inputs["Color"])
    e.inputs["Strength"].default_value = glow
    ad = nt.nodes.new("ShaderNodeAddShader")
    L(b.outputs["BSDF"], ad.inputs[0]); L(e.outputs["Emission"], ad.inputs[1])
    L(ad.outputs["Shader"], out.inputs["Surface"])
    return m


def mat_beam(name="beam"):
    """Light in the air: it adds its vertex colour and hides nothing. For ``shaft_mirror`` (a shaft as reflections see
    it); a shaft the CAMERA sees is a layer (``shaft_spec``), never this in the render that makes the cut."""
    m, nt, out = B._mat(name)
    L = nt.links.new
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    e = nt.nodes.new("ShaderNodeEmission")
    colr = B._n(nt, "ShaderNodeAttribute", attribute_name="Col")
    L(colr.outputs["Color"], e.inputs["Color"])
    e.inputs["Strength"].default_value = 1.0
    ad = nt.nodes.new("ShaderNodeAddShader")
    L(tr.outputs["BSDF"], ad.inputs[0]); L(e.outputs["Emission"], ad.inputs[1])
    L(ad.outputs["Shader"], out.inputs["Surface"])
    return m


def rain_materials(mirror=0.45, glow=0.5):
    """The materials the Rain Hall's builders name beyond ``materials()``: 'wetstone' (``mat_wet_stone``), 'drop'
    (``mat_drop``), 'puddle' (``mat_puddle`` with ``mirror`` of it a mirror: still water in a dim room holds what stands
    over it; the Lift's sunlit puddles use 0.2), 'daylit' (stone inside an opening the daylight comes down: it emits its
    vertex colour, as 'pane' does). A scene does ``MATS.update(K.rain_materials())``."""
    return {"wetstone": mat_wet_stone(), "drop": mat_drop(glow=glow), "puddle": mat_puddle(mirror=mirror, rough=0.22),
            "daylit": A.mat_vc_emit(B, "daylit", 1.0)}


# ---------------------------------------------------------------------------------------------- puddles kept on purpose
def still_pools(spec, *, wander=0.16, grit=10.0, across=120.0, seed=3):
    """Puddles WHERE A ROOM WANTS THEM, as the field ``pool_sheet`` lays: ``spec`` [((x, n), (rx, rn), yaw degrees), ...],
    each a rounded pool about ``rx`` by ``rn`` (half sizes) turned ``yaw``, its outline wandering by ``wander`` of its
    size (slowly: two and three lobes round it) and by ``grit`` world units of finer noise ``across`` wide. Returns
    ``pool(X, N)``: over a half is water, it grows by 1 for every 12 in from the edge and is not clipped above, smooth
    all the way (``pool_sheet``'s conditions). ``flagstones`` chooses its puddles by which flags have sunk; this is for
    a floor whose puddles are part of the plan (the Rain Hall: each is somebody's, under a joint of the roof). Sink the
    floor to the water's level along that outline (the scene's floor height reads the same field)."""
    sp = [(float(c[0]), float(c[1]), float(r[0]), float(r[1]), math.radians(float(y))) for (c, r, y) in spec]

    def pool(X, N):
        X, N = np.asarray(X, float), np.asarray(N, float)
        best = np.full(X.shape, -1e9)
        g = grit * 2.0 * (B.fbm(X / across + 3.0 * seed, N / across, 2, seed + 21) - 0.5)
        for i, (cx, cn, rx, rn, yw) in enumerate(sp):
            dx, dn = X - cx, N - cn
            u = dx * math.cos(yw) + dn * math.sin(yw)
            v = -dx * math.sin(yw) + dn * math.cos(yw)
            rho = np.hypot(u / rx, v / rn)                               # 1 on the plain ellipse
            th = np.arctan2(v / rn, u / rx)
            wob = 1.0 + wander * smooth(np.clip(rho / 0.5, 0, 1)) * (0.6 * np.sin(2 * th + 1.7 * i + seed) + 0.4 * np.sin(3 * th + 2.9 * i))
            best = np.maximum(best, ((wob - rho) * 0.5 * (rx + rn) + g) / 12.0 + 0.5)
        return best
    return pool


def pebble_ring(mb, rng, pool, centre, *, reach=420.0, gap=14.0, size=(15.0, 27.0), spacing=(27.0, 46.0), lost=0.07, z=0.0, colours=PEBBLE,
                mat="dressed", piece=0):
    """A puddle KEPT ON PURPOSE: pale pebbles laid round its water's own outline so that nobody sweeps it away (the Rain
    Hall: each puddle is somebody's). ``pool`` the field the water was laid from (``still_pools``, or ``flagstones``'
    fourth result) and ``centre`` a plan point inside that puddle; the ring follows the field's half level seen from
    there (so the puddle must be star-shaped round it), ``gap`` outside the water. Pebbles ``size`` across, their
    middles ``spacing`` apart along the ring, no two the same and one in fourteen missing (``lost``): an even ring of
    equal dots is a row of beads at game size. ``z`` the floor's height there (a number or a function (x, n)).
    Returns the pebbles' places [(x, n, size)]."""
    cx, cn = float(centre[0]), float(centre[1])
    rs = np.linspace(4.0, reach, 210)
    th = float(rng.uniform(0, 2 * math.pi))
    end = th + 2 * math.pi
    out = []
    while th < end:
        P = np.asarray(pool(cx + rs * math.cos(th), cn + rs * math.sin(th)), float)
        k = np.nonzero(P < 0.5)[0]
        r_edge = float(rs[k[0]]) if len(k) else reach
        s = float(rng.uniform(*size))
        r = r_edge + gap + 0.5 * s + float(rng.uniform(-3.0, 6.0))
        if rng.uniform() > lost:
            out.append((cx + r * math.cos(th), cn + r * math.sin(th), s))
        th += float(rng.uniform(*spacing)) / max(r, 30.0)
    if out:
        o = np.array(out)
        zz = np.array([float(z(x, n)) if callable(z) else float(z) for x, n in o[:, :2]])
        cols = B.pick(rng, list(colours), len(o), 0.05)
        rad = np.stack([o[:, 2] * 0.5, o[:, 2] * rng.uniform(0.34, 0.48, len(o)), o[:, 2] * rng.uniform(0.24, 0.36, len(o))], -1)
        B.blobs(mb(mat, piece), np.stack([o[:, 0], o[:, 1], zz + rad[:, 2] * 0.55], -1), rad, cols, rng, lump=0.12, rings=4, segs=7)
    return out


def leaf_boat(mb, rng, at, *, length=70.0, yaw=0.0, colour="#a59a5e", piece=0):
    """A child's leaf boat: one curled dry leaf afloat, a twig for a mast and a scrap of leaf for a sail. ``at`` (x, n,
    up) the water under its middle, ``yaw`` radians the way its bow points. The Rain Hall (one puddle)."""
    at = np.asarray(at, float)
    ex, ey, _R = _yaw_frame(yaw)
    c = B.hexc(colour)
    us = np.linspace(-1, 1, 9)
    vs = np.linspace(-1, 1, 5)
    V, C = [], []
    for u in us:
        half = 0.3 * length * (1 - u * u) ** 0.6 + 1.0
        for v in vs:
            V.append(at + ex * (u * length / 2) + ey * (v * half) + UP * (2.0 + 9.0 * v * v + 5.0 * u * u))
            C.append(c * (0.74 + 0.3 * v * v) * (1.0 - 0.12 * abs(v) * (u > 0)))
    quad_grid(mb("leaf", piece), np.array(V).reshape(len(us), len(vs), 3), np.array(C).reshape(len(us), len(vs), 3))
    foot = at + UP * 3.0 - ex * length * 0.06
    B.tube(mb("wood", piece), [foot, foot + UP * 34.0 + ex * 3.0], [1.6, 1.1], B.hexc("#6d5f4c"), sides=5)
    sail = foot + UP * 12.0
    mb("leaf", piece).add([sail, sail + UP * 19.0, sail + ex * 17.0 + ey * 3.0 + UP * 8.0], B.hexc("#b9b58a"), tris=[(0, 1, 2)])


def water_sheet(mb, rect, z, drops, *, step=3.0, colour=("#3d4a5c", "#566578"), ring=(64.0, 5.0, 3.2), piece=0, mat="puddle", seed=5):
    """Still water in a basin, AND THE RINGS WHERE DROPS LAND: a level sheet over ``rect`` (x0, n0, x1, n1) at height
    ``z``, heaved in rings round each drop's landing place. ``drops`` [(x, n, phase), ...] (``drip_line`` returns
    them): phase 0 = a drop has just landed (one small tall ring), toward 1 = the next is about to (two or three wide
    low rings, nearly gone), so along a line of drips no two sets of rings are alike. ``ring`` (the widest ring's
    radius, a crest's width, a fresh crest's height). The rings are real relief ``step`` apart (keep it 3: a crest is
    5 wide) in the mirror material, so a lamp, a shaft or the sun stands on each crest: nothing is painted bright.
    ``colour`` (deep, where a crest lifts it toward the light). The Rain Hall's basin."""
    x0, n0, x1, n1 = rect
    xs = np.arange(x0, x1 + step, step)
    ns = np.arange(n0, n1 + step, step)
    X, N = np.meshgrid(xs, ns)
    Z = np.zeros(X.shape)
    rmax, wd, amp = ring
    for (dx_, dn_, ph) in drops:
        m = (np.abs(xs - dx_) < rmax + 4 * wd)
        if not m.any():
            continue
        j0, j1 = int(np.argmax(m)), int(len(m) - np.argmax(m[::-1]))
        rr = np.hypot(X[:, j0:j1] - dx_, N[:, j0:j1] - dn_)
        ph = float(np.clip(ph, 0.02, 0.98))
        h = np.zeros(rr.shape)
        for k in range(3):
            rk = rmax * ph * (1.0 - 0.34 * k)
            if rk < 5.0:
                continue
            h += amp * (1.0 - ph) ** 1.3 * (0.75 ** k) * np.exp(-((rr - rk) / wd) ** 2) * (1.0 if k % 2 == 0 else -0.7)
        h += amp * 0.9 * max(0.0, 1.0 - ph / 0.12) * np.exp(-(rr / (wd * 1.2)) ** 2)        # the crown, just after it lands
        Z[:, j0:j1] += h
    deep, lift = B.hexc(colour[0]), B.hexc(colour[1])
    t = np.clip(Z / max(amp, 1e-6), -1, 1)
    C = lerp(deep, lift, np.clip(t, 0, 1)[..., None]) * (1.0 - 0.22 * np.clip(-t, 0, 1))[..., None]
    C = C * (0.94 + 0.12 * B.fbm(X / 150.0 + seed, N / 150.0, 2, seed))[..., None]
    quad_grid(mb(mat, piece), np.stack([X, N, z + Z], -1), C)


def drip_line(mb, rng, at, top, level, *, drop=(7.0, 30.0), count=(3, 4), trail=46.0, colour="#e3edf4", bead=True, mat="drop", piece=0):
    """A LINE OF FALLING DROPS, in a still picture: under each place of ``at`` [(x, n), ...] (the holes of a trough) a
    bead hanging at ``top``, and ``count`` drops on their way down to ``level``, each column caught at its own moment.
    The drops of a column are as far apart as drops let go at even beats ARE: close under the trough, further and
    further apart as they fall (that spacing is what says falling; drops strung evenly down a line read as beads on a
    thread), and each drags a faint thread of itself, longer the faster it goes. A drop is ``drop`` (radius, length),
    a tear with its round end down, in the 'drop' material (bright by itself: ``mat_drop``).
    Returns [(x, n, phase)] for ``water_sheet``: phase 0 = that column's last drop has just landed."""
    c = B.hexc(colour)
    fall = float(top - level)
    out = []
    m = mb(mat, piece)
    r0, ln = drop
    prof = np.array([(0.05, 0.0), (0.62, 0.1), (0.95, 0.32), (1.0, 0.52), (0.82, 0.78), (0.5, 1.2), (0.26, 1.8), (0.1, 2.6), (0.02, 3.4)])
    for (x, n) in at:
        k = int(rng.integers(count[0], count[1] + 1))
        ph = float(rng.uniform(0.0, 1.0))
        sc = float(rng.uniform(0.85, 1.15))
        if bead:
            B.lathe(m, prof[:6] * np.array([r0 * 0.9, -r0 * 0.9]), (x, n, top + 1.0), c * 0.9, segs=7, close_top=False)
        for i in range(k):
            s = fall * ((ph + i) / k) ** 2
            if s < 2.2 * ln or s > fall - 4.0:
                continue
            zc = top - s
            B.lathe(m, prof * np.array([r0 * sc, ln * sc / 3.4]), (x, n, zc), c, segs=7, close_top=False)
            tl = 8.0 + trail * math.sqrt(s / fall)
            p0 = np.array([x, n, zc + ln * sc])
            ribbon(m, np.stack([p0, p0 + UP * tl * 0.5, p0 + UP * tl]), 2.0 * r0 * 0.4, np.array([1.0, 0.0, 0.0]),
                   np.stack([c * 0.42, c * 0.26, c * 0.14]), taper=0.15)             # it thins away: a dark end would be a dark thread
        out.append((float(x), float(n), ph))
    return out


# ---------------------------------------------------------------------------------------------- the rain-shrine
def _stone_block(m, o, ex, ey, L, W, H, col, *, base=0.0, wet=(0.25, 0.75), foot=0.5, round_=7.0, sag=None, nl=7, nw=4):
    """One squared stone for the 'wetstone' material: its top a grid (so it can be worn hollow), its arrises rounded
    over, its sides darker toward the foot. ``o`` its corner on the ground, ``ex``/``ey`` unit plan vectors along its
    length ``L`` and width ``W``; ``H`` its top; ``wet`` (the top's shine, the foot's); ``sag`` a function (u, v in
    0..1) -> how far the top is worn down there."""
    us, vs = np.linspace(0, 1, nl), np.linspace(0, 1, nw)
    U, Vv = np.meshgrid(us, vs, indexing="ij")
    edge = np.maximum.reduce([np.clip(1 - U * L / round_, 0, 1), np.clip(1 - (1 - U) * L / round_, 0, 1), np.clip(1 - Vv * W / round_, 0, 1),
                              np.clip(1 - (1 - Vv) * W / round_, 0, 1)])
    Z = H - round_ * 0.55 * edge ** 2 - (0.0 if sag is None else np.asarray(sag(U, Vv), float))
    ex3, ey3 = np.array([ex[0], ex[1], 0.0]), np.array([ey[0], ey[1], 0.0])
    P = np.array([o[0], o[1], 0.0])[None, None, :] + ex3 * (U * L)[..., None] + ey3 * (Vv * W)[..., None] + UP * Z[..., None]
    C = np.asarray(col, float)[None, None, :] * (1.0 - 0.16 * edge)[..., None]
    uv = np.stack([np.full(U.shape, wet[0]), np.zeros(U.shape)], -1)
    quad_grid(m, P, C, uv=uv)
    ring = [(i, 0) for i in range(nl)] + [(nl - 1, j) for j in range(1, nw)] + [(i, nw - 1) for i in range(nl - 2, -1, -1)] + [(0, j) for j in range(nw - 2, 0, -1)]
    top = np.array([P[i, j] for i, j in ring])
    k = len(top)
    mid = top.copy(); mid[:, 2] = base + (H - base) * 0.42
    bot = top.copy(); bot[:, 2] = base
    V = np.concatenate([top, mid, bot])
    cc = np.concatenate([np.broadcast_to(col * 0.86, (k, 3)), np.broadcast_to(col * lerp(1.0, foot, 0.55), (k, 3)), np.broadcast_to(col * foot, (k, 3))])
    wu = np.concatenate([np.full(k, wet[0]), np.full(k, 0.5 * (wet[0] + wet[1])), np.full(k, wet[1])])
    q = [(r * k + i, r * k + (i + 1) % k, (r + 1) * k + (i + 1) % k, (r + 1) * k + i) for r in range(2) for i in range(k)]
    m.add(V, cc, quads=q, uv=np.stack([wu, np.zeros(3 * k)], -1), smooth=False)


def stone_basin(mb, rng, rect, *, rim=70.0, height=110.0, base=0.0, stone=(170.0, 300.0), seats=(), seat_w=95.0, colours=MONK_STONE, floor="#2c3038",
                mat="wetstone", piece=0):
    """A long stone basin standing on a floor: a rim of big squared stones round a slot, WORN SMOOTH WHERE PEOPLE SIT ON
    ITS EDGE (brief/rainhall.md), wet and dark toward its foot. ``rect`` (x0, n0, x1, n1) its outer edge; ``rim`` the
    rim's width and ``height`` its top; ``stone`` the range of a rim stone's length; ``seats`` [(x, n), ...] plan points
    on the rim where somebody sits: the stone there is hollowed a little, paler and smoother (it shines), over
    ``seat_w``; ``floor`` the colour of the basin's bed under the water. In ``mat`` 'wetstone' (its shine is painted:
    the tops damp, the feet wet). Lay ``water_sheet`` inside it. Returns {'inner': (x0, n0, x1, n1) the slot}."""
    x0, n0, x1, n1 = rect
    m = mb(mat, piece)
    runs = [((x0, n0), (1.0, 0.0), x1 - x0), ((x0, n1 - rim), (1.0, 0.0), x1 - x0),                 # south, north: the long runs
            ((x0, n0 + rim), (0.0, 1.0), n1 - n0 - 2 * rim), ((x1 - rim, n0 + rim), (0.0, 1.0), n1 - n0 - 2 * rim)]
    for (o, ex, L) in runs:
        ex = np.array(ex)
        ey = np.array([-ex[1], ex[0]]) if ex[0] else np.array([1.0, 0.0])
        s = 0.0
        while s < L - 1.0:
            ln = min(float(rng.uniform(*stone)), L - s)
            if L - s - ln < stone[0] * 0.45:
                ln = L - s
            p = np.array([o[0] + ex[0] * s, o[1] + ex[1] * s, base])
            c = B.pick(rng, list(colours), 1, 0.04)[0]
            mids = [(q[0] - p[0]) * ex[0] + (q[1] - p[1]) * ex[1] for q in seats
                    if abs((q[0] - p[0]) * ey[0] + (q[1] - p[1]) * ey[1] - rim / 2) < rim]
            mids = [md for md in mids if -seat_w < md < ln + seat_w]

            def worn(U, Vv, mids=mids, ln=ln):
                w = np.zeros(U.shape)
                for md in mids:
                    w = np.maximum(w, np.clip(1.25 - np.abs(U * ln - md) / seat_w, 0, 1))
                return w
            wv = worn(np.array([0.5]), np.array([0.5]))[0] if mids else 0.0
            _stone_block(m, p, ex, ey, ln - 3.0, rim, height + float(rng.uniform(-2.0, 2.0)), c * (1.0 + 0.14 * wv), base=base,
                         wet=(0.3 + 0.4 * wv, 0.8), foot=0.46, sag=(lambda U, Vv, worn=worn: 7.0 * smooth(worn(U, Vv)) * (1 - (2 * Vv - 1) ** 2)) if mids else None)
            s += ln
    bed = B.hexc(floor)
    mb("dark", piece).add([(x0 + rim - 2, n0 + rim - 2, base + 6.0), (x1 - rim + 2, n0 + rim - 2, base + 6.0), (x1 - rim + 2, n1 - rim + 2, base + 6.0),
                           (x0 + rim - 2, n1 - rim + 2, base + 6.0)], bed, quads=[(0, 1, 2, 3)])
    return {"inner": (x0 + rim, n0 + rim, x1 - rim, n1 - rim)}


def stone_post(mb, rng, at, height, *, size=140.0, course=(120.0, 165.0), horns=(26.0, 100.0), slot=118.0, along=(1.0, 0.0), colours=BUR_STONE,
               foot=0.6, mat="dressed", piece=0):
    """A Burmecian pillar that carries a trough: squared drums of their bluer stone, darker toward its wet foot, on a
    plinth, a cap course standing out with their hanging scallop on the side the room sees, and on top two upright
    HORNS with the trough lying in the slot between them. ``at`` (x, n) its middle, ``height`` its top (the trough's
    underside); ``size`` its width; ``horns`` (thickness, height) and ``slot`` the gap between them (the trough's width
    and a little); ``along`` the plan direction the trough runs. Returns the top's middle. The Rain Hall's shrine."""
    x, n = float(at[0]), float(at[1])
    al = unit(np.array([along[0], along[1], 0.0]))
    ac = np.cross(UP, al)                                        # across the trough
    Rm = np.stack([al, ac, UP], -1)
    m = mb(mat, piece)
    A.box(m, (x, n, 20.0), (size + 30.0, size + 30.0, 40.0), B.pick(rng, list(colours), 1, 0.04)[0] * foot * 0.92, R=Rm)
    z = 40.0
    cap0 = height - 44.0
    while z < cap0 - 1.0:
        h = min(float(rng.uniform(*course)), cap0 - z)
        if cap0 - z - h < course[0] * 0.5:
            h = cap0 - z
        f = lerp(foot, 1.0, smooth(min(1.0, (z + h / 2) / (0.55 * height))))
        A.box(m, (x + float(rng.uniform(-2, 2)), n + float(rng.uniform(-2, 2)), z + h / 2), (size - 3.0, size - 3.0, h - 3.0),
              B.pick(rng, list(colours), 1, 0.045)[0] * f, R=Rm)
        A.box(m, (x, n, z + h - 1.0), (size - 12.0, size - 12.0, 4.0), col("rock_crack") * 0.9, R=Rm)
        z += h
    cb = B.pick(rng, list(colours), 1, 0.04)[0] * 1.05
    A.box(m, (x, n, cap0 + 22.0), (size + 34.0, size + 34.0, 44.0), cb, R=Rm)
    th = np.linspace(math.pi, 2 * math.pi, 9)
    for sgn in (-1.0, 1.0):                                      # the scallop: three hanging lobes on each side across the trough
        for i in range(3):
            cc = np.array([x, n, cap0 + 2.0]) + al * ((i - 1) * (size + 34.0) / 3.0) + ac * sgn * (size / 2 + 18.0)
            lw = (size + 34.0) / 3.0 * 0.46
            P = np.stack([cc + al * (lw * np.cos(th))[:, None] + UP * (lw * 0.8 * np.sin(th))[:, None], np.broadcast_to(cc, (9, 3))], 1)
            quad_grid(m, P, B.pick(rng, list(colours), 1, 0.05)[0] * 0.98)
    for sgn in (-1.0, 1.0):
        A.box(m, np.array([x, n, height + horns[1] / 2]) + ac * sgn * (slot / 2 + horns[0] / 2), (size * 0.86, horns[0], horns[1]),
              B.pick(rng, list(colours), 1, 0.04)[0] * 1.02, R=Rm)
    return np.array([x, n, height])


def trough(mb, rng, a, b, z, *, width=110.0, wall=78.0, plank=16.0, colours=WET_TIMBER, lash=(), water=True, piece=0):
    """A timber trough: a channel of three old planks pegged together, soaked grey-dark, greener low on its sides, its
    ends boarded, water standing in it. From ``a`` to ``b`` (x, n), its underside at ``z``; ``width`` across and ``wall``
    its sides' height; ``lash`` distances from ``a`` where a rope lashing goes round it (at each post). The holes it
    drips from are ``drip_line``'s. Returns {'under': z, 'top': z + wall, 'along': unit vector}. The Rain Hall."""
    a3, b3 = np.array([a[0], a[1], float(z)]), np.array([b[0], b[1], float(z)])
    al = unit(b3 - a3)
    ac = np.cross(UP, al)
    L = float(np.linalg.norm(b3 - a3))
    w = mb("wood", piece)
    cs = B.pick(rng, list(colours), 4, 0.05)
    timber(w, [a3 + UP * plank / 2, b3 + UP * plank / 2], width, plank, cs[0] * 0.8, rng=rng)
    for sgn, c in ((-1.0, cs[1]), (1.0, cs[2])):
        k = max(2, int(L / 420.0))
        ts = np.linspace(0, 1, k + 1)
        for t0, t1 in zip(ts[:-1], ts[1:]):                      # each side in a few lengths, butted
            p0, p1 = a3 + al * (L * t0 + 2.0), a3 + al * (L * t1 - 2.0)
            off = ac * sgn * (width / 2 - plank / 2) + UP * (wall / 2)
            timber(w, [p0 + off, p1 + off], plank, wall, c * float(rng.uniform(0.92, 1.06)), rng=rng)
    Rm = np.stack([al, ac, UP], -1)
    for p in (a3 + al * 7.0, b3 - al * 7.0):
        A.box(w, p + UP * wall / 2, (14.0, width, wall), cs[3] * 0.92, R=Rm)
    if water:
        zz = z + wall * 0.62
        mb("puddle", piece).add([a3 + al * 14 - ac * (width / 2 - plank) + UP * (zz - z), b3 - al * 14 - ac * (width / 2 - plank) + UP * (zz - z),
                                 b3 - al * 14 + ac * (width / 2 - plank) + UP * (zz - z), a3 + al * 14 + ac * (width / 2 - plank) + UP * (zz - z)],
                                B.hexc("#4c5a6a"), quads=[(0, 1, 2, 3)])
    for s in lash:
        p = a3 + al * float(s)
        ring = [p + ac * (width / 2 + 3) * cx_ + UP * hz for cx_, hz in ((-1, -3.0), (1, -3.0), (1, wall + 3.0), (-1, wall + 3.0), (-1, -3.0))]
        for dd in (-9.0, 0.0, 9.0):
            B.tube(mb("rope", piece), [q + al * dd for q in ring], 5.0, PALE_ROPE * 0.72, sides=5, cap=False)
    return {"under": float(z), "top": float(z) + wall, "along": al}


def bronze_pipe(mb, rng, pts, *, r=20.0, collars=(), green=0.7, piece=0):
    """A bronze water pipe through ``pts`` (K, 3), gone green: verdigris over brown bronze, greener (``green`` 0..1)
    where water sweats on it, a raised collar at each of ``collars`` (indices into ``pts``) where two lengths join,
    its mouth open and dark. The Rain Hall (from the carved wheel to the trough)."""
    p = np.asarray(pts, float)
    vg, bz = col("verdigris"), col("bronze")
    t = rng.uniform(0.0, 1.0, len(p))
    cs = np.array([lerp(bz * 1.5, vg * 0.9, float(np.clip(green + 0.5 * (ti - 0.5), 0, 1))) for ti in t])
    B.tube(mb("bronze", piece), p, r, cs, sides=10, cap=False, rng=rng)
    for i in collars:
        d = unit(p[min(i + 1, len(p) - 1)] - p[max(i - 1, 0)])
        B.tube(mb("bronze", piece), [p[i] - d * 9.0, p[i] + d * 9.0], r * 1.3, lerp(bz * 1.6, vg, 0.45), sides=10, rng=rng)
    d = unit(p[-1] - p[-2])
    B.tube(mb("dark", piece), [p[-1] - d * 2.0, p[-1] + d * 1.0], r * 0.78, B.hexc("#14161a"), sides=10)
    return p[-1]


def wall_runs(mb, rng, top, length, width, out, *, colour="#39424a", strength=0.55, wall="#a9a295", density=1.0, run=(24.0, 70.0), wide=(5.0, 15.0),
              mat="dressed", piece=0):
    """WATER'S RUNS DOWN A WALL: thin flat streaks, each narrowing downward, from ``top`` (x, n, up) ``length`` down a face
    that looks ``out``, spreading to ``width``; each mixed up to ``strength`` of the way from ``wall`` (the stone's colour
    there) to ``colour`` (the default a damp dark; ``bronze_stain`` passes verdigris), fainter toward the bottom;
    ``density`` scales how many; ``run`` the range of a streak's length and ``wide`` of its half width at its head (short and
    wide, the defaults, is a stain's own shape; long and thin, (80, 220) and (3, 8), is water running). Streaks, not blotches: a damp patch made of round flat pads read as ivy on the Rain
    Hall's first walls. For the BROAD dark of a damp wall tint what is built (``dampen``); these are the runs on it.
    Lay them a unit or two proud of whatever stands furthest out of the wall there."""
    top = np.asarray(top, float)
    ou = unit(np.array([out[0], out[1], 0.0]))
    al = np.cross(UP, ou)
    k = int((8 + length / 26.0) * density)
    f = rng.uniform(0, 1, k) ** 0.7
    cs = top[None, :] + al[None, :] * (rng.normal(0, 1, k) * width * (0.12 + 0.4 * f))[:, None] - UP[None, :] * (f * length)[:, None] + ou[None, :] * 1.2
    cc = np.array([lerp(B.hexc(wall), B.hexc(colour), strength * (1.0 - 0.75 * fi) * rng.uniform(0.7, 1.0)) for fi in f])
    v = np.concatenate([np.stack([c_ - al * w_ - UP * h_ * 0, c_ + al * w_, c_ + al * w_ * 0.6 - UP * h_, c_ - al * w_ * 0.6 - UP * h_])
                        for c_, w_, h_ in zip(cs, rng.uniform(wide[0], wide[1], k), rng.uniform(run[0], run[1], k))])
    q = [(4 * i, 4 * i + 1, 4 * i + 2, 4 * i + 3) for i in range(k)]
    mb(mat, piece).add(v, np.repeat(cc, 4, axis=0), quads=q, smooth=False)


def bronze_stain(mb, rng, top, length, width, out, *, colour="#6f9c8a", strength=0.75, wall="#a9a295", density=1.0, run=(24.0, 70.0), wide=(5.0, 15.0),
                 mat="dressed", piece=0):
    """The green a bronze pipe leaves on the stone below it (brief/rainhall.md: green bronze stains below the pipe):
    ``wall_runs`` in verdigris. ``top`` (x, n, up), ``length``, ``width``, ``out``, ``strength``, ``wall`` as there."""
    wall_runs(mb, rng, top, length, width, out, colour=colour, strength=strength, wall=wall, density=density, run=run, wide=wide, mat=mat, piece=piece)


def hung_bell(mb, rng, top, *, mouth=180.0, tails=(105.0, 78.0), hook=40.0, piece=0):
    """A lesser bell of the Nine hung INDOORS (STYLE.md: indoors things hang plumb, and that is how a room says it is
    sheltered): ``bell``'s bell, verdigris, a band of raised drops round its shoulder, on an iron hook ``hook`` long
    from ``top`` (x, n, up); its clapper wound in Burmecian blue and the strip's two ends, ``tails`` long, hanging
    STRAIGHT DOWN (``bell`` lets them stream on the wind: outdoors). Returns the lip's centre. The Rain Hall (bell 7)."""
    top = np.asarray(top, float)
    R_ = mouth / 2
    Hb = mouth * 0.92
    crown = mouth * 0.16
    hang = top - UP * hook
    lip = hang - UP * (crown + Hb)
    prof = np.array([(1.0, 0.0), (0.95, 0.05), (0.8, 0.17), (0.68, 0.38), (0.6, 0.62), (0.55, 0.8), (0.44, 0.92), (0.24, 0.985), (0.02, 1.0)])
    vg, bz = col("verdigris"), col("bronze")
    cl = np.array([lerp(vg, bz * 1.7, w) for w in (0.85, 0.6, 0.12, 0.0, 0.05, 0.0, 0.1, 0.15, 0.2)])
    cl = cl * rng.uniform(0.94, 1.06, (len(cl), 1))
    br = mb("bronze", piece)
    B.lathe(br, prof * np.array([R_, Hb]), tuple(lip), cl, segs=22, wobble=0.012, seed=int(rng.integers(999)))
    B.lathe(br, [(R_ * 0.9, Hb * 0.02), (R_ * 0.7, Hb * 0.25), (R_ * 0.2, Hb * 0.3)], tuple(lip), bz * 0.35, segs=16, close_top=True)
    ang = np.linspace(0, 2 * math.pi, 25)
    for hb, rr in ((0.80, 0.555), (0.3, 0.74)):
        B.tube(br, np.stack([lip[0] + np.cos(ang) * R_ * rr, lip[1] + np.sin(ang) * R_ * rr, np.full(25, lip[2] + Hb * hb)], -1), mouth * 0.012,
               vg * 1.12, sides=4, cap=False)
    a16 = np.arange(16) * 2 * math.pi / 16
    B.blobs(br, np.stack([lip[0] + np.cos(a16) * R_ * 0.6, lip[1] + np.sin(a16) * R_ * 0.6, np.full(16, lip[2] + Hb * 0.7)], -1),
            (mouth * 0.028, mouth * 0.028, mouth * 0.045), vg * 1.18, rng, lump=0.05, rings=4, segs=6)
    a9 = np.linspace(0, math.pi, 9)
    B.tube(br, np.stack([hang[0] + np.cos(a9) * crown * 0.5, np.full(9, hang[1]), hang[2] - crown + np.sin(a9) * crown], -1), mouth * 0.03, bz * 1.2,
           sides=6)
    B.tube(mb("metal", piece), [top, top - UP * hook * 0.6, hang + UP * 2.0], 4.5, B.pick(rng, IRON, 1, 0.05)[0], sides=5)
    ball = lip - UP * (mouth * 0.1)
    B.tube(br, [lip + UP * Hb * 0.5, ball + UP * mouth * 0.08], mouth * 0.022, bz, sides=5, cap=False)
    B.blobs(br, [ball], (mouth * 0.085,) * 3, bz * 1.9, rng, lump=0.05, rings=5, segs=8)
    blues = B.pick(rng, BLUE_CLOTH, 2, 0.05)
    cl_ = mb("cloth", piece)
    B.tube(cl_, [ball + UP * mouth * 0.12, ball - UP * mouth * 0.02], mouth * 0.075, blues[0], sides=8, cap=False)
    tt = np.linspace(0, 1, 9)
    for i, ln in enumerate(tails):
        st_ = ball - UP * mouth * 0.02 + np.array([(i - 0.5) * mouth * 0.09, -mouth * 0.03, 0.0])
        ph = float(rng.uniform(0, 6))
        pts = st_ - UP * (ln * tt)[:, None] + np.array([1.0, 0.0, 0.0]) * (ln * 0.02 * np.sin(tt * 4 + ph) * tt)[:, None]
        ribbon(cl_, pts, mouth * 0.085, np.array([1.0, 0.0, 0.0]) * np.cos(tt * 2 + ph)[:, None] + np.array([0.0, 1.0, 0.0]) * np.sin(tt * 2 + ph)[:, None],
               blues[i % 2] * (1.0 - 0.07 * i), taper=0.75)
    return lip


# ---------------------------------------------------------------------------------------------- carving
def worn_frieze(mb, rng, a, b, lo, hi, *, skip=(), figure=0.56, gap=0.2, relief=7.0, wear=(0.15, 0.8), ground=0.82, stone=None, fillet=True,
                mat="dressed", piece=0):
    """THE MONKS' FRIEZE: a band of their hooded figures in low relief along a wall, worn, some nearly gone (STYLE.md:
    the monks' carving is old and worn shallow). From plan point ``a`` to ``b`` on the wall's face (it looks to the right
    of that direction, as ``masonry``), from ``lo`` to ``hi``. A FIGURE IS AS TALL AS THE BAND, ``figure`` of its height
    wide, with ``gap`` of that between two: keep a figure 12 game pixels wide and 20 tall or a row of them is a row
    of bumps (the Rain Hall's are 17 by 26). The band's ground is cut back and a tone darker (``ground``), each figure
    stands ``relief`` out of it less its own ``wear`` (drawn from that range: 1 = worn flat), and a worn one is nearer
    the ground's tone too. ``skip`` [(s0, s1), ...] distances from ``a`` left bare: where newer work was cut through the
    band (give the cut 30 more each side and the figures beside it are cut in half, heads and feet still showing).
    ``stone`` the wall's colour there (default the monks'). Returns the figures' middles (distances from ``a``)."""
    o, al, out, L = _wall_frame(a, b)
    m = mb(mat, piece)
    base = B.pick(rng, MONK_STONE, 1, 0.03)[0] if stone is None else np.asarray(stone, float)
    h = float(hi - lo)
    spans, s = [], 0.0
    for (s0, s1) in sorted(skip):
        if s0 - s > 20.0:
            spans.append((s, s0))
        s = max(s, s1)
    if L - s > 20.0:
        spans.append((s, L))
    mids = []
    for (s0, s1) in spans:
        m.add([o + al * s0 + out * 1.5 + UP * lo, o + al * s1 + out * 1.5 + UP * lo, o + al * s1 + out * 1.5 + UP * hi, o + al * s0 + out * 1.5 + UP * hi],
              base * ground, quads=[(0, 1, 2, 3)])
        if fillet:
            for zz in (lo - 7.0, hi + 7.0):
                A.box(m, o + al * (s0 + s1) / 2 + out * 5.0 + UP * zz, (s1 - s0, 10.0, 14.0), base * 0.98, R=np.stack([al, out, UP], -1))
        fw = figure * h
        pitch = fw * (1.0 + gap)
        k = max(1, int((s1 - s0) / pitch))
        off = (s1 - s0 - k * pitch) / 2 + pitch / 2
        for i in range(k):
            sm = s0 + off + i * pitch + float(rng.uniform(-0.05, 0.05)) * fw
            wr = float(rng.uniform(*wear))
            c = lerp(base * 1.1, base * ground * 1.06, wr)
            _hooded(m, o + al * sm + out * 1.6 + UP * (lo + 0.05 * h), al, UP, out, fw * float(rng.uniform(0.92, 1.05)), h * 0.9 * float(rng.uniform(0.94, 1.0)),
                    c, rel=relief * (1.0 - 0.8 * wr))
            mids.append(sm)
    return mids


def _teardrop(a, tip=2.5, n=13):
    """A raindrop's outline in its own plane (x right, y up): the round end down, radius ``a``, drawn up to a point ``tip``
    radii above its middle. (n + 1, 2), the point last."""
    th = np.radians(np.linspace(40.0, -220.0, n))
    return np.vstack([np.stack([a * np.cos(th), a * np.sin(th)], -1), [[0.0, tip * a]]])


def rain_wheel(mb, rng, centre, out, r, *, rim=30.0, spokes=8, worn=0.6, boss=0.16, petals=6, petal=(0.13, 0.34), rain=(), line=12.0, drop=17.0,
               blue=RAIN_BLUE, stone=None, new=None, mat="dressed", piece=0):
    """THE CARVED WHEEL of the Rain Hall: the monks' old wheel on a wall, worn nearly smooth, and CUT OVER IT, crisp and
    deep and rubbed with blue, the Burmecian sign for rain (brief/rainhall.md; the room's own text: an old carved
    wheel, the monks' work, newer cuts running down across it). ``centre`` (x, n, up) on the wall's face, ``out`` the
    plan direction it looks, ``r`` its radius.
    The monks': a dished field, a rim ``rim`` wide, a faint inner ring, ``spokes`` flat spokes, all ``worn`` (0..1) toward
    the field's tone and standing little out of it. The Burmecians': a rosette of ``petals`` raindrops round a boss
    (``boss`` of r: a pipe may come out of it), each petal ``petal`` (its round end's radius, how far out its middle
    lies, in r: the default keeps the rosette inside half the wheel, so lines of rain can run down outside it), and the
    RAIN: ``rain`` [(x, top, bottom), ...] in the wheel's own plane (x to the viewer's right from
    its middle, up from its middle), each a scored line ``line`` wide running down from ``top`` to a raindrop of
    radius ``drop`` at ``bottom``. They run straight through spokes, rim and whatever is carved beside the wheel.
    Every cut is ``blue`` with a dark edge round it: flat light draws no relief, the colour and the edge do.
    AT GAME SIZE a wheel 400 across on this hall's back wall is 54 pixels: six petals read as a flower, five lines of
    rain as rain; twelve petals or nine lines are a blur. ``stone`` the monks' colour, ``new`` the boss's (the
    Burmecians'). Returns {'c', 'right', 'out'}."""
    c = np.asarray(centre, float)
    ou = unit(np.array([out[0], out[1], 0.0]))
    right = np.cross(UP, ou)
    m = mb(mat, piece)
    st = B.pick(rng, MONK_STONE, 1, 0.03)[0] if stone is None else np.asarray(stone, float)
    nw = B.pick(rng, BUR_STONE, 1, 0.03)[0] if new is None else np.asarray(new, float)
    crack = col("rock_crack")
    bl = B.hexc(blue)

    def P(x, y, d):
        x, y = np.asarray(x, float), np.asarray(y, float)
        return c + right * x[..., None] + UP * y[..., None] + ou * d

    def annulus(r0, r1, d, colour, n=64, a0=0.0, a1=2 * math.pi):
        th = np.linspace(a0, a1, n)
        V = np.stack([P(r0 * np.cos(th), r0 * np.sin(th), d), P(r1 * np.cos(th), r1 * np.sin(th), d)], 1)
        quad_grid(m, V, colour)

    def fan(outline, d, colour, grow=1.0, origin=(0.0, 0.0), turn=0.0):
        o2 = np.asarray(outline, float) * grow
        ct, s_ = math.cos(turn), math.sin(turn)
        x = origin[0] + o2[:, 0] * ct - o2[:, 1] * s_
        y = origin[1] + o2[:, 0] * s_ + o2[:, 1] * ct
        mid = np.array([[x.mean(), y.mean()]])
        V = P(np.concatenate([x, mid[:, 0]]), np.concatenate([y, mid[:, 1]]), d)
        k = len(x)
        m.add(V, colour, tris=[(i, (i + 1) % k, k) for i in range(k)], smooth=False)

    # the monks' wheel: the field dished back, the rim, an inner ring, the spokes; worn
    th = np.linspace(0, 2 * math.pi, 65)
    fld = st * 0.8
    m.add(np.vstack([P(r * np.cos(th[:-1]), r * np.sin(th[:-1]), 2.0), P(np.array([0.0]), np.array([0.0]), 2.0)]), fld,
          tris=[(i, (i + 1) % 64, 64) for i in range(64)], smooth=False)
    old = lerp(st * 1.08, fld * 1.07, worn)
    annulus(r - rim, r, 9.0, old)
    annulus(r - rim - 2.0, r - rim, 5.0, old * 0.8)
    annulus(r, r + 5.0, 4.0, crack * 1.3)
    annulus(0.6 * r - 7.0, 0.6 * r + 7.0, 6.0, lerp(old, fld, 0.35))
    for i in range(spokes):
        a = 2 * math.pi * (i + 0.5) / spokes
        d2, n2 = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
        hw = 10.0
        q = [d2 * (0.2 * r) - n2 * hw, d2 * (r - rim) - n2 * hw * 1.2, d2 * (r - rim) + n2 * hw * 1.2, d2 * (0.2 * r) + n2 * hw]
        m.add(P(np.array([p_[0] for p_ in q]), np.array([p_[1] for p_ in q]), 6.5), lerp(old, fld, float(rng.uniform(0.1, 0.5))), quads=[(0, 1, 2, 3)])
    # the Burmecians' rain, cut over it: every cut a dark edge and the blue inside it
    for (x, top, bot) in rain:
        for (hw, d, colour) in ((line / 2 + 3.5, 10.0, crack * 0.9), (line / 2, 11.0, bl * 0.92)):
            m.add(P(np.array([x - hw, x + hw, x + hw, x - hw]), np.array([bot, bot, top, top]), d), colour, quads=[(0, 1, 2, 3)])
        td = _teardrop(drop)
        fan(td, 11.5, crack * 0.9, grow=1.24, origin=(x, bot))
        fan(td, 12.5, bl * 1.05, origin=(x, bot))
    pa, pm = petal[0] * r, petal[1] * r
    for i in range(petals):
        a = 2 * math.pi * i / petals + math.pi / 2
        org = (pm * math.cos(a), pm * math.sin(a))
        td = _teardrop(pa, tip=2.3)
        fan(td, 12.0, crack * 0.9, grow=1.2, origin=org, turn=a + math.pi / 2)          # the round end outward, the point at the boss
        fan(td, 13.0, bl * (0.96 + 0.1 * (i % 2)), origin=org, turn=a + math.pi / 2)
    tb = np.linspace(0, 2 * math.pi, 25)
    rb = boss * r
    V = np.stack([P(rb * np.cos(tb), rb * np.sin(tb), 13.0), P(rb * 0.82 * np.cos(tb), rb * 0.82 * np.sin(tb), 24.0)], 1)
    quad_grid(m, V, nw * 1.02)
    m.add(np.vstack([P(rb * 0.82 * np.cos(tb[:-1]), rb * 0.82 * np.sin(tb[:-1]), 24.0), P(np.array([0.0]), np.array([0.0]), 24.0)]), nw * 1.08,
          tris=[(i, (i + 1) % 24, 24) for i in range(24)], smooth=False)
    annulus(rb, rb + 5.0, 12.5, crack * 0.9, n=25)
    return {"c": c, "right": right, "out": ou}


# ---------------------------------------------------------------------------------------------- a household in an alcove
def alcove_back(mb, rng, frame, depth, *, age="monk", course=150.0, block=(120.0, 230.0), tone=0.88, soot=None, mat="dressed", piece=0):
    """The BACK of a sleeping alcove: ``arcade_wall`` cuts a round-headed opening through a wall ``thick`` deep and draws
    its jambs, its soffit and its sill slab (the shelf); this closes it ``depth`` in (give ``arcade_wall`` the same as
    ``thick``) with a round-headed panel of the same stone, a tone under the room's walls (``tone``), its courses and
    blocks drawn in it. ``frame`` one of ``arcade_wall``'s returned frames; ``soot`` (s, up): where a lamp stands
    against it, s to the viewer's right from the alcove's middle: the stone over the flame is smoked dark.
    Returns {'o' (the shelf's middle at the back), 'right', 'out', 'w', 'shelf' (its top), 'depth'}. The Rain Hall."""
    c, right, out, w = np.asarray(frame["c"], float), np.asarray(frame["right"], float), np.asarray(frame["out"], float), float(frame["w"])
    sill, spring = float(frame["sill"]), float(frame["spring"])
    o = c - out * (depth - 1.0)
    pal = MONK_STONE if age == "monk" else BUR_STONE
    cols = B.pick(rng, pal, 40, 0.04) * tone
    ss = np.linspace(-w - 2.0, w + 2.0, 41)
    vv = np.linspace(0, 1, 33)
    S_, Vv = np.meshgrid(ss, vv, indexing="ij")
    top = spring + np.sqrt(np.clip(w * w - S_ * S_, 0, None)) + 3.0
    Z = sill - 4.0 + Vv * (top - sill + 4.0)
    ci = np.floor((Z - sill) / course).astype(int)
    off = np.array([float(rng.uniform(0, block[1])) for _ in range(12)])
    bl_len = 0.5 * (block[0] + block[1])
    bi = np.floor((S_ + off[np.clip(ci, 0, 11)] + 400.0) / bl_len).astype(int)
    C = cols[(bi * 7 + ci * 13) % len(cols)]
    jz = np.abs((Z - sill) / course - np.round((Z - sill) / course)) * course
    js = np.abs((S_ + off[np.clip(ci, 0, 11)] + 400.0) / bl_len - np.round((S_ + off[np.clip(ci, 0, 11)] + 400.0) / bl_len)) * bl_len
    C = C * (1.0 - 0.3 * np.clip(1 - np.minimum(jz, js) / 7.0, 0, 1))[..., None]
    C = C * (0.86 + 0.14 * np.clip((Z - sill) / 260.0, 0, 1))[..., None]                 # darker toward the shelf
    if soot is not None:
        ds = np.hypot((S_ - soot[0]) / 40.0, np.clip(Z - soot[1], 0, None) / 190.0 + np.clip(soot[1] - Z, 0, None) / 30.0)
        C = C * (1.0 - 0.5 * np.clip(1.15 - ds, 0, 1) ** 1.5)[..., None]
    quad_grid(mb(mat, piece), o[None, None, :] + right * S_[..., None] + UP * (Z - o[2])[..., None], C)
    return {"o": o + UP * (sill - o[2]), "right": right, "out": out, "w": w, "shelf": sill, "depth": float(depth)}


def pallet(mb, rng, at, along, length, width, *, thick=24.0, ticking=None, blanket=None, cover=(0.3, 1.0), pillow=None, piece=0):
    """A bed laid on a shelf or a floor: a straw pallet, a blanket spread over part of it, a pillow roll at its head.
    ``at`` (x, n, up) the middle of its underside, ``along`` the plan direction from its foot to its head, ``length`` by
    ``width``; ``ticking`` and ``blanket`` colours (default: STRAW, a blue of BLUE_CLOTH); ``cover`` the share of its
    length the blanket lies over (from, to: 0 = the foot); ``pillow`` a colour (None = no pillow). The Rain Hall's
    alcoves; the Captain's Quarters."""
    at = np.asarray(at, float)
    al = unit(np.array([along[0], along[1], 0.0]))
    ac = np.cross(UP, al)
    tk = B.pick(rng, STRAW, 1, 0.04)[0] if ticking is None else np.asarray(ticking, float)
    _pad(mb("cloth", piece), at, al, ac, length / 2, width / 2, thick, tk, rng, round_=14.0, bulge=3.0, lump=1.5)
    bk = B.pick(rng, BLUE_CLOTH, 1, 0.05)[0] if blanket is None else np.asarray(blanket, float)
    c0, c1 = cover
    if c1 > c0:
        mid = at + al * ((c0 + c1) / 2 - 0.5) * length + UP * (thick - 3.0)
        _pad(mb("cloth", piece), mid, al, ac, (c1 - c0) * length / 2, width / 2 + 5.0, 12.0, bk, rng, round_=10.0, bulge=2.0, lump=2.2)
    if pillow is not None:
        p = at + al * (length / 2 - 26.0) + UP * (thick + 16.0)
        B.tube(mb("cloth", piece), [p - ac * (width / 2 - 12.0), p, p + ac * (width / 2 - 12.0)], [15.0, 18.0, 15.0], np.asarray(pillow, float), sides=9, rng=rng)
    return at + UP * thick


def folded_blanket(mb, rng, at, size=(84.0, 70.0), *, folds=3, yaw=0.0, colour=None, piece=0):
    """A blanket folded square and laid ready: ``folds`` soft layers one on another, each a little out of line. ``at``
    (x, n, up) under its middle; ``size`` (length, width); ``colour`` (default undyed). The Rain Hall (the guest's)."""
    at = np.asarray(at, float)
    ex, ey, _R = _yaw_frame(yaw)
    c = B.pick(rng, UNDYED, 1, 0.03)[0] if colour is None else np.asarray(colour, float)
    for i in range(folds):
        _pad(mb("cloth", piece), at + UP * (i * 9.0) + ex * float(rng.uniform(-2, 2)) + ey * float(rng.uniform(-2, 2)), ex, ey, size[0] / 2 - i, size[1] / 2 - i,
             10.0, c * (0.94 + 0.04 * i), rng, round_=9.0, bulge=1.5, lump=0.8)
    return at + UP * (folds * 9.0 + 1.0)


def toy_spear(mb, rng, a, b, *, r=5.0, tassel="#c99a3e", piece=0):
    """A child's toy spear: a peeled stick from ``a`` to ``b`` (x, n, up), a whittled wooden point at ``b`` and a tuft of
    cloth tied under it (saffron by default: NOT red). STYLE.md, *Refugee life*; the Rain Hall's look-at bedroll."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = unit(b - a)
    wood = B.pick(rng, POLE, 1, 0.04)[0]
    B.tube(mb("wood", piece), [a, b - d * 26.0], [r, r * 0.8], wood, sides=6, rng=rng)
    B.tube(mb("wood", piece), [b - d * 28.0, b - d * 14.0, b], [r * 1.9, r * 1.5, 0.4], wood * 1.12, sides=6, rng=rng)
    k = b - d * 34.0
    side = unit(np.cross(d, UP) + np.array([0.0, 0.0, 1e-3]))
    for i in range(3):
        ribbon(mb("cloth", piece), np.stack([k, k - UP * 14.0 + side * (i - 1) * 7.0, k - UP * 30.0 + side * (i - 1) * 10.0]), 7.0,
               side + d * 0.3, B.hexc(tassel) * (0.9 + 0.08 * i), taper=0.6)


def bowl_lamp(mb, rng, at, *, r=27.0, lit=True, piece=0):
    """A Burmecian lamp that stands by itself: a small oil flame in a brass bowl on a foot (STYLE.md: warm, weak). ``at``
    (x, n, up) what it stands on. GIVE IT A RANDOM STREAM OF ITS OWN (``np.random.default_rng(seed)``): it draws its
    flame only when ``lit``, and whatever else used that stream would differ between a lamps pair's two renders (the
    wart ``lamp_niche`` has). Returns the flame's place."""
    at = np.asarray(at, float)
    B.lathe(mb("bronze", piece), [(r * 0.45, 0.0), (r * 0.3, 5.0), (r * 0.36, 10.0), (r * 0.95, 19.0), (r, 27.0), (r * 0.86, 29.0)], tuple(at),
            B.hexc("#b08a3a"), segs=12, close_top=True)
    f = at + UP * 42.0
    if lit:
        B.blobs(mb("flame", piece), [f], (8.0, 8.0, 16.0), B.hexc(PAL["lamp"]), rng, lump=0.1, rings=5, segs=7)
    return f


# ---------------------------------------------------------------------------------------------- one shaft of daylight
def shaft_spec(mouth, travels, *, length, colour=None, gain=0.14, ref=60.0, edge=12.0, fade=60.0, streak=0.22, foot=None, strips=None, seed=1):
    """ONE SHAFT OF DAYLIGHT, AS A LAYER (ARTPASS.md: a shaft is a glow in the air on a layer of its own; a haze volume
    in the render spoils the cut). This only DESCRIBES it: the scene writes ``{name: shaft_spec(...)}`` to
    out/<key>/shafts.json and, after ``art.py finish``, ``art.py shaft --room <key>`` draws each one from the room's
    camera and the render's own depth: for every pixel, how much lit air lies between the camera and the first surface
    there. So it stops behind whatever stands in front of it, it is the same over a walker as over the wall behind him,
    and it can be made stronger, softer or another colour WITHOUT A RENDER (it costs no final).

    ``mouth`` four points (x, n, up), in order round the opening the light comes in at; ``travels`` the way the light
    goes (the sun's own vector for a sunbeam: ``sunlight`` returns it); ``length`` how far it runs (past the floor is
    fine: the render's surfaces end it). ``colour`` what it adds at its strongest, a hex string or a DISPLAY (r, g, b) in
    0..1 (default the palette's shaft colour); ``gain`` 0..1 how much of that colour a sight line through ``ref`` world units of the shaft
    adds (a sight line that looks along a wide shaft passes more of it and gets more: nothing is clipped but white);
    ``edge`` how soft its sides are (world units: the sun's own half-shadow is about a sixtieth of the distance from
    the opening); ``fade`` how far from the mouth it takes to come up to strength; ``streak`` 0..1 how strongly it is
    drawn in rays (lighter and darker threads along it, as dust shows a beam); ``foot`` the floor spot (x, n) that
    gives its layer its depth: a walker nearer the camera than that spot covers it, one further off is seen through
    it. Put it just nearer than the nearest thing the shaft passes IN FRONT of.
    ``strips`` {layer name: {"cols": (c0, c1), "foot": (x, n)}}: canvas columns c0 up to c1 (game pixels) of the shaft
    as a layer of their own at another floor spot's depth. ONE LAYER HAS ONE DEPTH and a front piece is cut into depth
    slices by height: the Rain Hall's shaft passes in front of a post 540 to 650 up it, where the post's slices are
    nearer the camera than the floor spot that is right for the rest of the shaft, and the game drew the post over
    the shaft (the flat picture, which has no depths, showed it whole). FIND IT IN A WALK'S FRAME: frame minus the
    picture without the shaft, column by column.
    KEEP IT WEAK. It is added over the picture: at 0.14 the Rain Hall's adds some 30 levels at its middle, and what
    stands behind it keeps its own darks and its colour; a strong one turns everything behind it grey-white."""
    q = np.asarray(mouth, float).reshape(4, 3)
    d = unit(np.asarray(travels, float))
    colour = PAL["shaft"] if colour is None else colour
    if isinstance(colour, str):
        hx = colour.lstrip("#")
        c = np.array([int(hx[i:i + 2], 16) for i in (0, 2, 4)], float) / 255.0
    else:
        c = np.asarray(colour, float)
    out = {"mouth": [[float(v) for v in p] for p in q], "dir": [float(v) for v in d], "length": float(length), "colour": [float(v) for v in c],
           "gain": float(gain), "ref": float(ref), "edge": float(edge), "fade": float(fade), "streak": float(streak), "seed": int(seed)}
    if foot is not None:
        out["foot"] = [float(foot[0]), float(foot[1])]
    if strips:
        out["strips"] = {str(k): {"cols": [float(v["cols"][0]), float(v["cols"][1])], "foot": [float(v["foot"][0]), float(v["foot"][1])]}
                         for k, v in strips.items()}
    return out


def shaft_mirror(spec, material, *, gain=1.0, scales=(0.3, 0.5, 0.7, 0.9, 1.1, 1.3), name="shaft_mirror"):
    """The same shaft AS REFLECTIONS SEE IT: a body of light the camera does not see and nothing is lit by, which only
    mirror rays find, so that a puddle or a wet flag under it holds the shaft (the layer the camera sees is not in the
    render at all). ``spec`` a ``shaft_spec``; ``material`` 'beam' (``mat_beam()``); ``gain`` scales what it emits (a
    painter's number: 1 is about the layer's own strength seen in a perfect mirror). Builds and returns the object: call
    it after ``build``. Find where it will lie in a floor before promising it: mirror the shaft in the floor and
    project it, then render once with it and once without and subtract (the Rain Hall's falls in its big puddle, whose
    brightest twentieth it lifts by 70 in a hundred; its other three puddles and the wet flags by the shrine hold none)."""
    q = np.asarray(spec["mouth"], float)
    d = np.asarray(spec["dir"], float)
    L = float(spec["length"])
    c0 = q.mean(0)
    colr = np.asarray(spec["colour"], float) ** 2.2 * float(spec["gain"]) * gain          # the spec's colour is a display colour
    m = B.MB()
    ts = np.linspace(0.0, 1.0, 9)
    for sc in scales:
        q0 = c0 + (q - c0) * sc
        V = np.stack([q0 + d * (L * t) for t in ts])
        w = np.array([smooth(min(1.0, t * L / max(float(spec.get("fade", 1.0)), 1.0))) for t in ts])
        C = np.broadcast_to(colr / len(scales), (len(ts), 4, 3)) * w[:, None, None]
        idx = np.arange(len(ts) * 4).reshape(len(ts), 4)
        quads = [(idx[r_, k], idx[r_, (k + 1) % 4], idx[r_ + 1, (k + 1) % 4], idx[r_ + 1, k]) for r_ in range(len(ts) - 1) for k in range(4)]
        m.add(V.reshape(-1, 3), C.reshape(-1, 3), quads=quads)
    ob = m.build(name, material, camera=False, shadow=False)
    for attr, val in (("visible_diffuse", False), ("visible_glossy", True), ("visible_transmission", False), ("visible_volume_scatter", False)):
        if hasattr(ob, attr):
            setattr(ob, attr, val)
    return ob


def sun_screen(sh, plane, lo, hi, hole=None, colour="#3a3632"):
    """A wall THE LIGHT ALONE SEES, with the one hole a shaft comes in at: an upright sheet in the plane x = ``plane[1]``
    (``plane[0]`` 'x') or n = ``plane[1]`` ('n'), from ``lo`` to ``hi`` ((along, up) each), less the rectangle ``hole``
    (along0, up0, along1, up1). ``sh`` a batch built with ``camera=False`` (the Stage's ``S.mb('vc', 0, camera=False)``).
    For the hole, carry the opening's rectangle back along the sun's ray to this plane. The Rain Hall's shell."""
    c = B.hexc(colour)
    ax, v = plane

    def quad(a0, z0, a1, z1):
        if a1 - a0 < 1e-6 or z1 - z0 < 1e-6:
            return
        pts = [(a0, z0), (a1, z0), (a1, z1), (a0, z1)]
        sh.add([((v, a, z) if ax == "x" else (a, v, z)) for a, z in pts], c, quads=[(0, 1, 2, 3)])
    (a0, z0), (a1, z1) = lo, hi
    if hole is None:
        quad(a0, z0, a1, z1)
        return
    h0, hz0, h1, hz1 = hole
    quad(a0, z0, h0, z1); quad(h1, z0, a1, z1); quad(h0, z0, h1, hz0); quad(h0, hz1, h1, z1)


# =========================================================================== THE PATH'S CLIFF (made by the Long Ledge, P2)
# The room that is four fifths rock face, and the first whose subject is the cliff itself. The Offering Shrine, the Watch
# Steps, the Windpipe's two mouths and the Roost stand on the same cliff: start their faces from ``gale_strata`` (the
# bedding ``cliff`` takes as ``st=``) and ``shelf_profile`` (a shelf as one bed standing proud of the face under it), and
# take the carpentry from here.
#     the rock        gale_strata (-> GaleStrata: beds of very unequal thickness with hairline joints, some standing proud
#                     as overhangs, master joints that cut the face into piers, some beds fluted, rain stains under the
#                     proud ones), shelf_profile, bird_lime (white streaks under a perch), grit (chips along a wall's foot)
#     the carpentry   plank_walk (boards on runners on joists driven into the face, raking struts, iron-capped pegs, a
#                     sloping deck, newer boards, a broken end), broken_span (the one stringer left of a fallen bridge,
#                     the stubs of its boards on it), hanging_timber, dangling_plank
#     what lives here claw_scores (deep parallel gouges across boards), feather (one of the flock's)
#     plants          waxy_rosette (the Gale Walk's plant: a grey-green rosette in a crack, a pale flower spike bent east)
#     colours         WAXY, SPIKE, BIRD_LIME, FEATHER, NEW_BOARD, OLD_BOARD, IRON_CAP
WAXY = ["#aeb19c", "#a6a994", "#b6b9a4", "#9ea18d", "#bbbda9"]      # the waxy rosettes: pale grey-green, never lime (the grade doubles a green)
SPIKE = ["#e4dcc2", "#dcd3b6", "#ece5ce"]                             # their flower spikes: pale
BIRD_LIME = "#e6e4dc"                                                 # what the birds leave under a perch: off-white
FEATHER = ["#5f6672", "#596069", "#666d7a"]                           # the flock's feathers: slate grey, a pale shaft
NEW_BOARD = ["#c3ad84", "#b9a47c", "#cbb58c"]                         # a board that replaced one: yellower, not yet grey
OLD_BOARD = ["#c2bdb2", "#b8b3a8", "#cac5ba", "#b0aba0", "#c6c0b4"]   # boards the wind has bleached grey (pale: the grade takes a mid grey down)
IRON_CAP = ["#4a4b50", "#43444a", "#525359"]


class GaleStrata(A.Strata):
    """The bedding of the path's cliff: Black Lantern Village's ``Strata`` (what ``cliff`` takes as ``st=``) with what a
    face that IS the picture needs. Make one with ``gale_strata``. Over the village's beds it has:

      - beds of very unequal thickness and joints at very unequal spacing (a face of equal blocks is a built wall), each
        bed its own grey (``tones``);
      - PROUD beds: about one bed in five stands out of the face by ``proud_out``, square under its foot and worn back on
        top, here more and there less along the face. Under the campaign's sun a south face is lit at a grazing angle,
        so a lip 60 proud throws 150 of shadow: these are the overhangs that throw the shadows;
      - FLUTES: in some thick beds, in patches, round ribs between narrow grooves running down from the bed's top
        (rain-cut limestone), dying out toward its foot. Only patches of some beds: ribs from top to bottom of a face
        are the blockout's curtain again;
      - RAIN: dark stains running down from under the proud beds;
      - MASTER JOINTS (``cracks``): now and then a joint that runs up through three to eight beds, a dark groove with the
        rock on one side of it standing a little proud of the rock on the other. They are what cuts a face of beds into
        piers: without them a wall of level beds in raking light is a stack of planks. THE BEDS' OWN JOINTS MUST STAY
        HAIRLINES (``joint_depth`` 16, ``joint_width`` 11, ``joint`` 300 and more apart): at 56 deep every 150 to 760, as
        this room first had them, each bed was a course of squared blocks and the cliff a cyclopean wall;
      - ``profile``: any more shape the face should have, a function (x along the face, world height) -> how far it
        stands out (``shelf_profile`` makes the one for a shelf standing proud).
    ``proud_lips(x0, x1, z0, z1)`` says where the proud beds' feet are (for ``bird_lime``, a tuft, a nest)."""

    def __init__(self, rng, height, length, *, z0=0.0, proud=0.2, proud_out=(40.0, 95.0), flutes=0.3, flute=(74.0, 130.0), flute_depth=17.0,
                 tones=0.09, rain=0.6, cracks=1.3, crack_depth=44.0, crack_step=34.0, sheer=0.0, profile=None, **kw):
        d = dict(band=(130.0, 430.0), out=(-34.0, 46.0), joint=(240.0, 1300.0), unjointed=0.3, x0=-300.0, x1=length + 300.0, colours=LIME_BEDS,
                 warp=18.0, soft=0.4, joint_depth=40.0, joint_width=18.0, dip=0.0, pinch=36.0, ledge_floor=0.1)
        d.update(kw)
        super().__init__(B, rng, height, **d)
        g = np.random.default_rng(int(rng.integers(1 << 30)))        # its own stream: an option here moves nothing of the caller's
        nb = len(self.out)
        thick = np.diff(self.beds)
        self.z0, self.length = float(z0), float(length)
        self.cols = self.cols * (1.0 + g.uniform(-tones, tones, nb))[:, None]
        pr = np.where((g.uniform(0, 1, nb) < proud) & (thick > 80.0), g.uniform(*proud_out, nb), 0.0)
        for k in range(1, nb):                                       # never two in a row: a proud bed wants a plain one under it
            if pr[k] and pr[k - 1]:
                pr[k] = 0.0
        self.proud = pr
        self.soft = self.soft & (pr == 0)
        self.fluted = (g.uniform(0, 1, nb) < flutes) & (thick > 150.0) & (pr == 0)
        self.flute_w, self.flute_ph, self.flute_depth = g.uniform(*flute, nb), g.uniform(0, 1, nb), float(flute_depth)
        self.profile, self.sheer = profile, float(sheer)
        self._cracks = []                                            # (x, from, to, lean, width, depth, step)
        for _ in range(int(g.poisson(max(cracks, 0.0) * length / 1000.0))):
            k0 = int(g.integers(0, max(nb - 3, 1)))
            k1 = min(k0 + int(g.integers(3, 9)), nb)
            self._cracks.append((float(g.uniform(0, length)), float(self.beds[k0]), float(self.beds[k1]), float(g.normal(0, 0.05)), float(g.uniform(18, 34)),
                                 float(crack_depth * g.uniform(0.6, 1.0)), float(g.uniform(-crack_step, crack_step))))
        self._rain = []
        for k in np.nonzero(pr > 0)[0]:
            for _ in range(int(g.poisson(max(rain, 0.0) * length / 400.0))):
                self._rain.append((float(g.uniform(0, length)), int(k), float(g.uniform(16, 46)), float(g.uniform(140, 620)), float(g.uniform(0.5, 1.0))))

    def _there(self, X, k):
        """How much of its proud a proud bed has at X along the face (it comes and goes)."""
        return np.clip(1.7 * B.fbm(X / 950.0 + self.seed + 3, k * 2.3, 2, 53) - 0.12, 0, 1)

    def _flute(self, X, H, k, p):
        u = X / self.flute_w[k] + self.flute_ph[k] + 0.4 * B.fbm(X / 320.0, k * 1.9 + H / 900.0, 2, 61)
        rib = (0.5 + 0.5 * np.cos(2 * math.pi * u)) ** 0.6           # round ribs, narrow grooves
        patch = np.clip(2.4 * B.fbm(X / 760.0 + 9, k * 3.7, 2, 67) - 0.75, 0, 1)
        return (1 - rib) * patch * A.smoothstep((p - 0.08) / 0.45) * self.fluted[k]

    def offset(self, X, H):
        X, H = np.broadcast_arrays(np.asarray(X, float), np.asarray(H, float))
        o = super().offset(X, H)
        k, p = self.bed(X, H)
        if self.sheer:
            o = o - self.sheer * 26.0 * (0.5 - p)                    # the village's bed leans back as it rises (a pillow): a sheer one does not
        if self.proud.any():
            o = o + self.proud[k] * self._there(X, k) * A.smoothstep(p / 0.07) * (1 - 0.45 * A.smoothstep((p - 0.6) / 0.4))
        if self.fluted.any():
            o = o - self.flute_depth * self._flute(X, H, k, p)
        for (x0, h0, h1, lean, w, dep, stp) in self._cracks:
            dx = X - x0 - lean * (H - 0.5 * (h0 + h1)) - 12.0 * np.sin(H / 170.0 + x0)
            win = A.smoothstep((H - h0) / 70.0) * A.smoothstep((h1 - H) / 70.0)
            o = o - dep * np.clip(1 - np.abs(dx) / w, 0, 1) ** 1.4 * win + stp * np.tanh(dx / 26.0) * np.clip(1 - np.abs(dx) / 520.0, 0, 1) * win
        if self.profile is not None:
            o = o + self.profile(X, H + self.z0)
        return o

    def colour(self, X, H):
        X, H = np.broadcast_arrays(np.asarray(X, float), np.asarray(H, float))
        c = super().colour(X, H)
        k, p = self.bed(X, H)
        if self.fluted.any():
            c = c * (1 - 0.2 * self._flute(X, H, k, p))[..., None]
        for (x0, h0, h1, lean, w, dep, stp) in self._cracks:
            dx = X - x0 - lean * (H - 0.5 * (h0 + h1)) - 12.0 * np.sin(H / 170.0 + x0)
            c = c * (1 - 0.34 * np.clip(1 - np.abs(dx) / (w * 0.8), 0, 1) * A.smoothstep((H - h0) / 70.0) * A.smoothstep((h1 - H) / 70.0))[..., None]
        if self._rain:
            stain = np.zeros(X.shape)
            wob = 12.0 * np.sin(H / 130.0)
            for (x0, kb, w, ln, a) in self._rain:
                top = float(self.floor_of(kb, np.array([x0]))[0])
                m = (np.clip(1 - np.abs(X - x0 - wob) / w, 0, 1) * A.smoothstep((top - H) / 26.0) * np.clip(1 - (top - H) / ln, 0, 1)
                     * float(self._there(np.array([x0]), np.array([kb]))[0] > 0.25))
                stain = np.maximum(stain, a * m)
            c = c * (1 - 0.32 * stain)[..., None] + col("rock_shade") * (0.08 * stain)[..., None]
        return c

    def proud_lips(self, x0, x1, z0, z1, *, least=0.4, every=90.0):
        """Where proud beds overhang: [(x along the face, the world height of the bed's foot there, how proud)] for x in
        x0..x1 every ``every``, and feet between world heights z0 and z1, where the bed has at least ``least`` of its
        proud. A perch, and what is under it (``bird_lime``)."""
        out = []
        xs = np.arange(x0, x1, every)
        for k in np.nonzero(self.proud > 0)[0]:
            hs = self.floor_of(int(k), xs) + self.z0
            th = self._there(xs, np.full(xs.shape, int(k)))
            out += [(float(x), float(h), float(self.proud[k] * t)) for x, h, t in zip(xs, hs, th) if t >= least and z0 <= h <= z1]
        return out


def gale_strata(rng, height, length, **kw):
    """The path's cliff's bedding, for ``cliff(st=)``: a ``GaleStrata`` (read its docstring) for a face ``length`` long
    and ``height`` high. The Long Ledge; every room of the path after it.

    ``z0``         the world height of the face's lowest foot (what ``cliff`` calls hmin): ``profile`` and ``proud_lips``
                   speak world heights through it
    ``proud``, ``proud_out``  the share of beds that stand proud, and by how much (min, max)
    ``flutes``, ``flute``, ``flute_depth``  the share of thick beds that carry flutes, a flute's width (min, max), its depth
    ``tones``      how far a bed's grey may differ from the palette's (0.09: each bed its own grey, none a different rock)
    ``rain``       dark stains under the proud beds: about this many to 400 of face
    ``cracks``, ``crack_depth``, ``crack_step``  master joints: about this many to 1,000 of face, their groove's depth, and
                   how far the rock on one side may stand proud of the other (the piers)
    ``sheer``      0..1: how much of the village's pillow (each bed leaning back as it rises) is taken out: at 0.8 a bed's
                   face is a plane and its foot a crisp line
    ``profile``    (x along the face, world height) -> more offset (``shelf_profile``)
    and any option of the village's ``Strata`` (``band``, ``out``, ``joint``, ``unjointed``, ``soft``, ``warp``, ``pinch`` ...).
    A FAR face wants ``proud=0, flutes=0`` and ``strata``'s far settings (ARTPASS.md): at 24 units to the pixel these are dabs."""
    return GaleStrata(rng, height, length, **kw)


def shelf_profile(line, top, *, bed=120.0, back=(140.0, 240.0), soft=16.0, wave=700.0, step=18.0, corner=90.0, seed=0):
    """A SHELF AS ONE BED STANDING PROUD: the ``profile`` for ``gale_strata`` of a HANGING face (``cliff(hang=True)``)
    whose lip is the shelf's edge. The top ``bed`` of the face is the shelf's own bed, flush with the lip; under it the
    face stands BACK by ``back`` (min, max: it varies along the lip over ``wave``), over ``soft`` of height: a square
    underside, so the bed overhangs and the face under it is in the bed's own shadow (under the campaign's sun a south
    face is lit at a grazing angle: 200 of overhang is 520 of shadow). Give ``cliff`` the same ``line``, ``top``, ``step``
    and ``corner``, a small ``pin`` (40: the lip stays the line) and little or no ``batter``.
    Returns the function (x along the face, world height) -> offset."""
    P, s = _round_line(line, step, corner)
    tp = np.broadcast_to(np.asarray(top(P[:, 0], P[:, 1]) if callable(top) else top, float), (len(s),)).copy()

    def fn(X, H):
        depth = np.interp(X, s, tp) - H
        D = back[0] + (back[1] - back[0]) * np.clip(1.6 * B.fbm(X / wave + seed, np.zeros(np.shape(X)) + 3.7, 2, 91 + seed) - 0.3, 0, 1)
        T = bed * (0.85 + 0.3 * B.fbm(X / 500.0 + 11 + seed, np.zeros(np.shape(X)), 2, 93))
        return -D * smooth((depth - T) / soft)
    return fn


def bird_lime(mb, rng, face, s, h, *, spread=70.0, count=(4, 8), length=(90.0, 320.0), width=(9.0, 19.0), out=3.5, colour=BIRD_LIME, mat="whitewash",
              piece=0):
    """White streaks under a perch (STYLE.md, *The Gale Walk's kit*: what the bird leaves; from the Long Ledge on, more
    toward the Roost): ``count`` dribbles down ``face`` (a ``Face``) from height ``h`` at ``s`` along it, within
    ``spread`` either side, each ``length`` long and ``width`` wide at its head, narrowing, breaking and thinning as it
    runs. Thin strips laid on the face, so they keep their edge at any mesh spacing. White on sunlit limestone hardly
    shows: put the perch where the face is in shade (a face that looks away from the sun, a cloud's shadow, under an
    overhang). Returns the streaks' head points."""
    heads = []
    c0 = B.hexc(colour)
    for _ in range(int(rng.integers(count[0], count[1] + 1))):
        si = s + float(np.clip(rng.normal(0, spread * 0.5), -spread, spread))
        ln, w = rng.uniform(*length), rng.uniform(*width)
        hh = h - rng.uniform(0, 14) - np.arange(0.0, ln, 14.0)
        wander = np.cumsum(rng.normal(0, 1.6, len(hh)))
        pts = np.array([face.at(si + wander[j], hh[j], out=out)[0] for j in range(len(hh))])
        nn = face.at(si, h - ln / 2)[1]
        side = unit(np.cross(UP, nn))
        f = np.linspace(0, 1, len(hh))
        wk = w * (1 - 0.75 * f) * (0.55 + 0.45 * np.abs(np.sin(f * rng.uniform(5, 11) + rng.uniform(0, 6))))     # it breaks and gathers
        V = np.stack([pts - side * wk[:, None] / 2, pts + side * wk[:, None] / 2], 1)
        C = c0[None, None, :] * (1.0 - 0.14 * f)[:, None, None] * rng.uniform(0.94, 1.03)
        quad_grid(mb(mat, piece), V, np.broadcast_to(C, V.shape), smooth_=False)
        heads.append(pts[0])
    return heads


def grit(mb, rng, pts, *, width=46.0, per=0.09, size=(4.0, 15.0), colours=None, mat="rock", piece=0):
    """Chips and grit lying along a wall's foot (the Long Ledge's bare shelf: nothing on it but grit along the wall's foot
    and the wind): small broken stones along the line ``pts`` [(x, n, up)], within ``width`` of it on its RIGHT (walking
    it first point to last: give the wall's foot with the floor on the right), ``per`` to a unit of length, thickest
    against the wall. Low: nothing here stands over an ankle."""
    p = np.asarray(pts, float).reshape(-1, 3)
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1))])
    M = int(arc[-1] * per)
    if M < 1:
        return
    ss = rng.uniform(0, arc[-1], M)
    c = np.stack([np.interp(ss, arc, p[:, i]) for i in range(3)], -1)
    k = np.clip(np.searchsorted(arc, ss, side="right") - 1, 0, len(p) - 2)
    t = p[k + 1, :2] - p[k, :2]
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    right = np.stack([t[:, 1], -t[:, 0]], -1)
    d = width * rng.uniform(0, 1, M) ** 2.0
    sz = rng.uniform(*size, M) * (1.0 - 0.5 * d / width)
    c[:, :2] += right * d[:, None]
    c[:, 2] += sz * 0.28
    stones(mb(mat, piece), c, np.stack([sz * rng.uniform(1.0, 1.7, M), sz * rng.uniform(0.7, 1.1, M), sz * rng.uniform(0.45, 0.8, M)], -1),
           rng.uniform(0, 2 * math.pi, M), B.pick(rng, list(colours or LIME_BEDS), M, 0.08) * rng.uniform(0.82, 1.0, (M, 1)), rng, chip=0.22)


def plank_walk(mb, rng, a, b, half_width, z, *, start=0.0, end=None, plank=72.0, thick=24.0, gap=6.0, new=(), split=0.25, broken=0.0, joist=250.0,
               reach=44.0, into=80.0, wall=None, strut=460.0, peg_up=54.0, colours=None, struts=None, piece=0):
    """A PLANK WALK PEGGED INTO A FACE (STYLE.md, *The Gale Walk's kit*): boards across two runners, the runners on joists
    driven into the rock, a raking strut under each joist back to the face, an iron-capped peg in the face over each
    joist and at each strut's foot. Grey, split, patched with newer boards. It may SLOPE: ``plank_jetty`` is the level
    one, out from a rim; this one runs along a face. The Long Ledge; the path's rooms after it.

    From plan point ``a`` to ``b``, ``half_width`` either side (the plan's ribbon); the WALL is on its LEFT (walking a
    to b) and the drop on its right. ``z`` the deck's top: a number or a function (x, n) -> height (give the plan's own
    floor height: ``Plan.height``). ``start``, ``end`` how far along a -> b the boards begin and stop (the deck may begin
    on rock and need no boards there). ``new`` shares (0..1 of start..end) at which a board is a newer, yellower one;
    ``split`` the share of old boards split along their length; ``broken`` the length at the far end over which boards
    are snapped short, slewed or gone. ``joist`` their spacing, ``reach`` how far a joist's capped end stands out past the
    deck on the drop side, ``into`` how far it runs into the rock on the wall side.
    ``wall`` (plan point (x, n), height) -> (point on the face, the way the face looks): where the pegs and the struts'
    feet go (give ``lambda p, h: face.at(s_near(face, *p), h)``); without it they stand ``into`` behind the deck's
    back edge. ``strut`` how far below the deck a strut's foot is; ``peg_up`` how far above the deck the upper pegs are
    (they are what the player sees from the deck: the joists are under it). No rail: ``rope_rail`` on the drop side.
    ``struts`` None (every strut alike) or one (depth, shift, kept) per joist: its foot ``depth`` times ``strut`` down,
    moved ``shift`` along the walk, and ``kept`` of its length there (1 whole, under 1 snapped, 0 gone; its lower peg
    stays). Five struts of one shape read as a row of zigzags (the Long Ledge): give them their own (no draws from
    ``rng``, so the rest of the walk is as it was).
    Returns {'along', 'left' (unit vectors, plan), 'at': (distance along, across to the left, up) -> point,
    'joists': distances along, 'boards': [(distance along, is it new)], 'length'}."""
    a, b = np.asarray(a, float)[:2], np.asarray(b, float)[:2]
    L = float(np.linalg.norm(b - a))
    end = L if end is None else end
    al2 = (b - a) / L
    al, lf = np.array([al2[0], al2[1], 0.0]), np.array([-al2[1], al2[0], 0.0])
    pal = list(colours or OLD_BOARD)

    def zf(p):
        return float(np.asarray(z(np.array([p[0]]), np.array([p[1]]))).ravel()[0]) if callable(z) else float(z)

    def at(s, across=0.0, up=0.0):
        p = a + al2 * s + lf[:2] * across
        return np.array([p[0], p[1], zf(a + al2 * s) + up])
    w = mb("wood", piece)
    ss = np.arange(start + plank / 2, end - plank * 0.3, plank + gap)
    slope = (zf(a + al2 * end) - zf(a + al2 * start)) / max(end - start, 1.0)
    W3 = unit(al + UP * slope)                                    # a board lies along the deck's own slope
    picks = {int(np.argmin(np.abs(ss - (start + f * (end - start))))) for f in new}
    P0, Ln, Cl, Wd, Lv, boards = [], [], [], [], [], []
    for i, s in enumerate(ss):
        hurt = broken > 0 and s > end - broken
        if hurt and rng.uniform() < 0.32:
            continue                                              # a board gone at the broken end
        over = rng.uniform(4.0, 26.0, 2)
        lo, hi = half_width + over[0], half_width + over[1]       # to the right (the drop) and to the left (the wall)
        if hurt:
            lo -= rng.uniform(40.0, 0.8 * half_width)             # snapped short on the drop side
        is_new = i in picks
        c = (B.pick(rng, NEW_BOARD, 1, 0.04)[0] if is_new else B.pick(rng, pal, 1, 0.06)[0] * rng.uniform(0.9, 1.06))
        yaw = rng.normal(0, 0.11) if hurt else rng.normal(0, 0.012)
        ac = unit(lf * math.cos(yaw) + al * math.sin(yaw))
        o = at(s, 0.0, -thick / 2 - (rng.uniform(0, 9) if hurt else 0.0))
        parts = [(0.0, plank, c)]
        if not is_new and rng.uniform() < split:                  # split along its length: two strips, a dark line between
            f = rng.uniform(0.35, 0.65)
            parts = [(-(1 - f) * plank / 2 - 1.6, f * plank - 3.2, c * rng.uniform(0.93, 1.0)), (f * plank / 2 + 1.6, (1 - f) * plank - 3.2, c * rng.uniform(0.96, 1.05))]
        for j, (dw, wd, cc) in enumerate(parts):
            short = rng.uniform(0, 34) if j else 0.0
            P0.append(o - ac * (lo - short) + W3 * dw)
            Ln.append(lo + hi - short)
            Cl.append(cc)
            Wd.append(wd)
            Lv.append(ac)
        boards.append((float(s), bool(is_new)))
    if P0:
        B.planks(w, np.array(P0), np.array(Lv), np.broadcast_to(W3, (len(P0), 3)), np.array(Ln), np.array(Wd), thick, np.array(Cl), rng=rng)
    dark = B.pick(rng, GREY_TIMBER, 1, 0.04)[0] * 0.8
    run_end = end - (0.5 * broken if broken else 0.0)
    for sg in (-0.6, 0.6):                                        # the runners, under the boards
        ts = np.linspace(start - 20.0, run_end + (30.0 if sg > 0 else -40.0), 9)
        timber(w, [at(t, sg * half_width, -thick - 27.0) for t in ts], 42.0, 54.0, dark * rng.uniform(0.92, 1.06), rng=rng)
    js = np.arange(start + joist * 0.35, run_end - 30.0, joist)
    iron = mb("metal", piece)
    for ji, s in enumerate(js):
        dep, shf, kept = (1.0, 0.0, 1.0) if struts is None else struts[ji % len(struts)]
        zj = -thick - 54.0 - 27.0
        back, front = at(s, half_width + into, zj), at(s, -(half_width + reach), zj)
        timber(w, [back, front], 40.0, 46.0, dark * rng.uniform(0.9, 1.08), rng=rng)
        B.tube(iron, [front - lf * 3.0, front - lf * 13.0], 22.0, B.pick(rng, IRON_CAP, 1, 0.05)[0], sides=6)          # its capped end, toward the drop
        p_back = a + al2 * s + lf[:2] * half_width
        if wall is not None:
            up_p, up_n = wall(p_back, zf(a + al2 * s) + peg_up)
            lo_p, lo_n = wall(p_back + al2 * shf, zf(a + al2 * s) - strut * dep)
        else:
            up_p, up_n = at(s, half_width + into, peg_up), -lf
            lo_p, lo_n = at(s + shf, half_width + into * 0.6, -strut * dep), -lf
        for (pp, nn, r) in ((up_p, up_n, 16.0), (lo_p, lo_n, 18.0)):        # the pegs: a stout pin in the rock, an iron cap
            nn = unit(np.asarray(nn, float))
            B.tube(w, [pp - nn * 30.0, pp + nn * 34.0], r * 0.72, B.pick(rng, POLE, 1, 0.05)[0] * 0.8, sides=6)
            B.tube(iron, [pp + nn * 30.0, pp + nn * 46.0], r, B.pick(rng, IRON_CAP, 1, 0.05)[0], sides=6)
        top = at(s, -0.62 * half_width, zj - 20.0)
        foot = np.asarray(lo_p, float) + unit(np.asarray(lo_n, float)) * 16.0
        shade = dark * rng.uniform(0.86, 1.05)
        if kept > 0:
            timber(w, [top, top + (foot - top) * kept], 30.0, 36.0, shade, up=al, rng=rng)
    return {"along": al, "left": lf, "at": at, "joists": [float(s) for s in js], "boards": boards, "length": L}


def broken_span(mb, rng, a, b, z, *, beam=(84.0, 110.0), side=0.0, left=(110.0, 150.0), right=(-30.0, 110.0), plank=70.0, gap=8.0, thick=22.0, keep=0.64,
                sag=0.012, rest=60.0, colours=None, piece=0):
    """WHAT IS LEFT OF A FALLEN BRIDGE: one stringer still across, and on it the stubs of the boards that were nailed
    over two (STYLE.md, *The Gale Walk's kit*: old work, bleached; the Long Ledge's cleft, the Shrine's cut bridge).

    The stringer runs from plan point ``a`` to ``b``, ``side`` to the RIGHT of that line (walking a to b), ``beam``
    (wide, deep), its top a board's thickness under ``z`` (the boards' top: the plan's floor height), sagging ``sag`` of
    its length, its ends resting ``rest`` onto each side. The stubs lie across it: each reaches ``left`` (min, max) to
    the left of a -> b, where its end is nearly whole, and ``right`` (min, max) to the right, where it is snapped; about
    ``keep`` of them are still there, in runs. Old grey timber. Returns {'at': (distance along, across to the left, up)
    -> point, 'stubs': [(distance along, reach left, reach right)], 'along', 'left'}."""
    a, b = np.asarray(a, float)[:2], np.asarray(b, float)[:2]
    L = float(np.linalg.norm(b - a))
    al2 = (b - a) / L
    al, lf = np.array([al2[0], al2[1], 0.0]), np.array([-al2[1], al2[0], 0.0])
    pal = list(colours or OLD_BOARD)
    w = mb("wood", piece)

    def dip(s):
        return -sag * L * 4 * (s / L) * (1 - s / L)

    def at(s, across=0.0, up=0.0):
        p = a + al2 * s + lf[:2] * across
        return np.array([p[0], p[1], z + dip(float(np.clip(s, 0, L))) + up])
    ts = np.linspace(-rest, L + rest, 11)
    bc = B.pick(rng, list(colours or OLD_BOARD), 1, 0.04)[0] * 0.9
    timber(w, [at(t, -side, -thick - beam[1] / 2) for t in ts], beam[0], beam[1], bc[None, :] * np.linspace(0.94, 1.06, 11)[:, None] * 1.0, rng=rng)
    stubs, P0, Ln, Cl, Wd, Lv, Wv = [], [], [], [], [], [], []
    there = True
    for s in np.arange(plank * 0.7, L - plank * 0.4, plank + gap):
        there = (rng.uniform() < 0.82) if there else (rng.uniform() < keep * 0.9)        # in runs: a few together, then a gap
        if not there:
            continue
        l_, r_ = rng.uniform(*left), rng.uniform(*right)
        yaw = rng.normal(0, 0.07)
        ac = unit(lf * math.cos(yaw) + al * math.sin(yaw))
        c = B.pick(rng, pal, 1, 0.06)[0] * rng.uniform(0.92, 1.08)
        o = at(s, 0.0, -thick / 2 + rng.uniform(-2, 3))
        f = rng.uniform(0.3, 0.7)
        for j, (dw, wd) in enumerate(((-(1 - f) * plank / 2, f * plank - 2.4), (f * plank / 2, (1 - f) * plank - 2.4))):     # snapped: two tongues of unequal length
            rj = r_ - (rng.uniform(0, 70) if j else 0.0)
            P0.append(o - ac * rj + al * dw)
            Ln.append(l_ + rj)
            Cl.append(c * (1.0 if j == 0 else rng.uniform(0.9, 1.04)))
            Wd.append(wd)
            Lv.append(ac)
            Wv.append(al)
        stubs.append((float(s), float(l_), float(r_)))
    if P0:
        B.planks(w, np.array(P0), np.array(Lv), np.array(Wv), np.array(Ln), np.array(Wd), thick, np.array(Cl), taper=0.86, rng=rng)
    return {"at": at, "stubs": stubs, "along": al, "left": lf, "length": L}


def hanging_timber(mb, rng, top, bottom, *, size=(78.0, 96.0), bow=0.03, peg=True, splinters=5, rope=0.0, colour=None, piece=0):
    """A timber hanging by one end (the fallen bridge's second stringer, by its last peg): from ``top`` (x, n, up: the peg)
    to ``bottom``, ``size`` (wide, deep), bowed a little, its lower end torn into ``splinters``; ``peg`` draws the iron
    pin it hangs by; ``rope`` the length of a frayed lashing left trailing from its lower third (0 = none). It hangs in
    the plate: keep it lower than the floor beside it, or behind every walker, or give it a ``piece``."""
    top, bottom = np.asarray(top, float), np.asarray(bottom, float)
    d = bottom - top
    Lh = float(np.linalg.norm(d))
    dn = d / Lh
    side = unit(np.cross(dn, UP)) if abs(dn[2]) < 0.98 else np.array([1.0, 0.0, 0.0])
    t = np.linspace(0, 1, 7)
    P = top + d * t[:, None] + side * (bow * Lh * np.sin(math.pi * t))[:, None]
    c = (B.pick(rng, GREY_TIMBER, 1, 0.04)[0] if colour is None else np.asarray(colour, float))
    w = mb("wood", piece)
    timber(w, P, size[0], size[1], c[None, :] * np.linspace(1.04, 0.86, 7)[:, None], up=np.cross(side, dn), rng=rng)
    if splinters:
        k = int(splinters)
        base = bottom + side * rng.uniform(-0.3, 0.3, (k, 1)) * size[0] + np.cross(side, dn) * rng.uniform(-0.3, 0.3, (k, 1)) * size[1]
        B.planks(w, base, np.broadcast_to(dn, (k, 3)) + rng.normal(0, 0.1, (k, 3)), np.broadcast_to(side, (k, 3)), rng.uniform(40, 130, k), rng.uniform(9, 20, k),
                 rng.uniform(5, 10, k), np.broadcast_to(c * 1.12, (k, 3)), taper=0.15, rng=rng)
    if peg:
        ax = unit(np.cross(side, dn))
        B.tube(mb("metal", piece), [top + dn * 30.0 - ax * (size[1] / 2 + 26.0), top + dn * 30.0 + ax * (size[1] / 2 + 34.0)], 11.0, B.pick(rng, IRON_CAP, 1, 0.05)[0], sides=6)
    if rope > 0:
        r0 = top + d * 0.7 + side * size[0] * 0.5
        wv = unit(np.asarray(WIND, float))
        tt = np.linspace(0, 1, 7)
        pts = r0 + (wv * 0.35 - UP)[None, :] * (rope * tt)[:, None] + wv[None, :] * (rope * 0.12 * np.sin(tt * 5.0))[:, None]
        B.tube(mb("rope", piece), pts, np.linspace(5.0, 2.0, 7), PALE_ROPE * 0.92, sides=5, cap=False, rng=rng)
    return P


def dangling_plank(mb, rng, top, *, cord=150.0, length=250.0, width=64.0, thick=18.0, swing=16.0, turn=35.0, wind=WIND, colour=None, piece=0):
    """A loose plank dangling on a cord (the fallen bridge's): from ``top`` (x, n, up: where the cord is still fast) a
    pale cord ``cord`` long and under it a board ``length`` by ``width``, hanging by one corner, carried ``swing`` degrees
    off plumb downwind and turned ``turn`` degrees. In the plate: below the floor beside it, or give it a ``piece``."""
    top = np.asarray(top, float)
    wv = unit(np.array([wind[0], wind[1], 0.0]))
    sw = math.radians(swing)
    hang = unit(-UP * math.cos(sw) + wv * math.sin(sw))
    knot = top + hang * cord
    B.tube(mb("rope", piece), [top, top + hang * cord * 0.5 + wv * 4.0, knot], [4.6, 4.2, 4.2], PALE_ROPE * 0.94, sides=5, cap=False, rng=rng)
    yaw = math.radians(turn)
    across = unit(np.array([math.cos(yaw), math.sin(yaw), 0.0]) - hang * (np.array([math.cos(yaw), math.sin(yaw), 0.0]) @ hang))
    c = B.pick(rng, list(OLD_BOARD), 1, 0.05)[0] if colour is None else np.asarray(colour, float)
    lean = unit(hang + across * 0.16)                             # it hangs by a corner: a little off the cord's line
    B.planks(mb("wood", piece), [knot - across * width * 0.4 - lean * 8.0], [lean], [across], [length], [width], [thick], [c], rng=rng)
    return knot + lean * length


def claw_scores(mb, rng, at, along, *, z=None, count=3, length=230.0, gap=30.0, width=13.0, bow=0.1, lift=2.2, colour="#3a332d", rim="#d8cdb4",
                piece=0):
    """DEEP PARALLEL SCORES across boards or rock (STYLE.md: something lives up here; the Long Ledge's broken bridge: the
    break was not rot): ``count`` gouges side by side, ``gap`` apart, each ``length`` long, running along the plan
    direction ``along`` and bowed a little the same way, ``width`` wide in its middle and drawn to a point at both ends,
    dark, with a thin pale lip of torn wood on one side. ``at`` (x, n, up) the middle of the set; ``z`` a function
    (x, n) -> the surface's height if it is not level. Lying ``lift`` over the surface: in the plate, under any walker.
    A game pixel is about 10 units: narrower than 10 a score is lost in the paint; three at 13 by 230 read as marks."""
    at = np.asarray(at, float)
    d = unit(np.array([along[0], along[1], 0.0]))
    sd = np.array([-d[1], d[0], 0.0])
    dark, pale = B.hexc(colour), B.hexc(rim)
    t = np.linspace(0, 1, 13)
    for i in range(count):
        ln = length * rng.uniform(0.8, 1.08)
        off = (i - (count - 1) / 2) * gap + rng.normal(0, gap * 0.08)
        shift = rng.normal(0, length * 0.06)
        c = at + sd * off + d * shift
        P = c[None, :] + d[None, :] * ((t - 0.5) * ln)[:, None] + sd[None, :] * (bow * ln * 4 * t * (1 - t) - bow * ln * 0.5)[:, None]
        if z is not None:
            P[:, 2] = np.asarray(z(P[:, 0], P[:, 1]), float)
        P[:, 2] += lift
        wk = width * rng.uniform(0.85, 1.15) * np.sin(math.pi * t) ** 0.55
        V = np.stack([P - sd * wk[:, None] / 2, P + sd * wk[:, None] / 2], 1)
        quad_grid(mb("dark", piece), V, np.broadcast_to(dark, V.shape), smooth_=False)
        V2 = np.stack([P + sd * wk[:, None] * 0.5 + UP * 0.6, P + sd * wk[:, None] * 0.86 + UP * 0.6], 1)
        quad_grid(mb("wood", piece), V2, np.broadcast_to(pale, V2.shape), smooth_=False)


def feather(mb, rng, at, tip, *, width=0.26, colours=FEATHER, shaft="#d9d4c6", cup=0.18, piece=0):
    """One of the flock's feathers (STYLE.md: slate grey with a pale shaft, hand-length; the Stormroc's are as long as a
    person): from its quill at ``at`` to its ``tip`` (x, n, up each), its vane ``width`` of its length across, the two
    halves of the vane a shade apart and cupped. Caught in a split, lying on a sill, turning on the updraft.
    A hand-length is 60: at a game pixel of 10 that is a fleck. One that must be FOUND is 100 and more, and stands off
    what it lies on."""
    at, tip = np.asarray(at, float), np.asarray(tip, float)
    d = tip - at
    Lf = float(np.linalg.norm(d))
    dn = d / Lf
    side = unit(np.cross(dn, UP)) if abs(dn[2]) < 0.98 else np.array([1.0, 0.0, 0.0])
    nrm = unit(np.cross(side, dn))
    t = np.linspace(0.0, 1.0, 11)
    P = at + d * t[:, None] + nrm * (0.06 * Lf * np.sin(math.pi * t))[:, None]          # the shaft bows
    B.tube(mb("cloth", piece), P, np.linspace(0.028 * Lf, 0.008 * Lf, 11), B.hexc(shaft), sides=5, cap=False, rng=rng)
    wk = width * Lf * np.clip((t - 0.16) / 0.16, 0, 1) ** 0.7 * (1 - 0.55 * np.clip((t - 0.72) / 0.28, 0, 1) ** 1.6)
    c = B.pick(rng, list(colours), 1, 0.04)[0]
    for sg, tone in ((-1.0, 0.86), (1.0, 1.1)):
        edge = P + side * (sg * wk)[:, None] / 2 + nrm * (cup * wk)[:, None] + nrm * 0.02 * Lf
        V = np.stack([P + nrm * 0.02 * Lf, edge], 1)
        quad_grid(mb("cloth", piece), V, np.broadcast_to(c * tone, V.shape), smooth_=False)
    return P


def waxy_rosette(mb, rng, at, normal, *, size=70.0, whorls=(11, 7), spike=0.0, wind=WIND, colours=WAXY, mat="moss", piece=0):
    """THE GALE WALK'S PLANT (STYLE.md, *Plants*: waxy rosettes, grey-green, thick-leaved, a pale flower spike; the Long
    Ledge's look-at plant): a rosette rooted in a crack at ``at`` (x, n, up), opening toward ``normal`` (out of a wall, or
    up from a ledge), ``size`` its leaves' length, ``whorls`` the leaves in its outer and inner ring. ``spike`` the
    length of its flower spike (0 = none): a pale stalk that rises out of the middle and is bent over downwind, pale
    buds along its upper half. ``mat`` 'moss' (dull: a leaf that lets the light through reads as a soft green plant, and
    these are waxy). In cracks of the faces, never on a floor."""
    at = np.asarray(at, float)
    n = unit(np.asarray(normal, float))
    e1 = unit(np.cross(n, UP)) if abs(n[2]) < 0.95 else np.array([1.0, 0.0, 0.0])
    e2 = np.cross(n, e1)
    for ring, (m, ln, tilt, tone) in enumerate(((whorls[0], 1.0, 0.28, 0.9), (whorls[1], 0.62, 0.95, 1.08))):
        ang = rng.uniform(0, 6.28) + np.arange(m) * 2 * math.pi / m + rng.normal(0, 0.14, m)
        dirs = np.cos(ang)[:, None] * e1 + np.sin(ang)[:, None] * e2
        axis = unit(dirs + n * tilt)
        length = size * ln * rng.uniform(0.82, 1.08, m)
        B.leaves(mb(mat, piece), at + dirs * size * 0.07 + n * (2.0 + 3.0 * ring), axis, n + dirs * 0.3, length, length * 0.6,
                 B.pick(rng, list(colours), m, 0.05) * tone, fold=0.1)
    B.blobs(mb(mat, piece), [at + n * size * 0.12], (size * 0.16, size * 0.16, size * 0.14), B.pick(rng, list(colours), 1, 0.04)[0] * 1.1, rng, lump=0.1, rings=4, segs=6)
    if spike > 0:
        wv = unit(np.array([wind[0], wind[1], 0.0]))
        t = np.linspace(0, 1, 9)
        up_ = unit(n * 0.55 + UP * 0.85)
        P = at + up_[None, :] * (spike * 0.72 * t)[:, None] + wv[None, :] * (spike * 0.62 * t ** 2.2)[:, None] - UP[None, :] * (spike * 0.16 * t ** 3)[:, None]
        B.tube(mb(mat, piece), P, np.linspace(max(size * 0.045, 2.6), 1.4, 9), B.hexc("#b9c2a4"), sides=5, cap=False, rng=rng)
        k = int(max(5, spike / 22.0))
        f = rng.uniform(0.42, 1.0, k)
        c = np.stack([np.interp(f, t, P[:, i]) for i in range(3)], -1) + rng.normal(0, size * 0.025, (k, 3))
        r = size * rng.uniform(0.07, 0.11, k)
        B.blobs(mb("cloth", piece), c, np.stack([r, r, r * 1.25], -1), B.pick(rng, SPIKE, k, 0.04), rng, lump=0.12, rings=4, segs=6)


# =========================================================================== THE GORGE'S KIT
# Made by the Offering Shrine (P3), for the ONE GORGE it shares with the Watch Steps (P6): what people leave at a shrine,
# what stands at a cut rope bridge, and what the deserters rigged across the gap. Which post stands where, the gorge's
# two walls and the Mist in its floor are artpass/gorge.py, which both rooms call; these are the builders that module
# and the two scenes are made of. The Windpipe's hoist, the Roost's scavenged timber and the Spur Gate may use them.
#     a shrine        roofed_shrine (a small Burmecian roof on four posts over a plinth: the Cloister's bell-frame roof
#                     on four legs), old_court (a paved court HALF GONE: which flags are still there)
#     offerings       grain_sack (army issue: a scraped patch where the stamp was), sealed_jar (``jar`` with its mouth
#                     plugged with wax); the grain basket is ``basket(full=GRAIN)``, the thistle ``thistles``
#     a cut bridge    carved_post (the monks' anchor post: a bird's head, pale lashings; axe notches where it was cut
#                     from), rope_lashing, cut_rope (a rope hanging by one end, its cut clean), bridge_stub,
#                     hanging_walkway (the deck hanging into the gap by one end, like a ladder, turned by the wind)
#     the deserters'  pulley (an iron sheave on a bracket, its wheel black with grease), capstan_winch (the *Thistle*'s
#     rigging         capstan laid on trestles of ship's rib, its bars' ends whitewashed), cable_roller, plank_basket
#                     (a box of hull planks on a spreader), and ``tarred_rope`` for the cables
SACKING = ["#b5a888", "#aa9d7e", "#beb192", "#a39676"]       # plain sacking: hemp gone grey (a sack in bulk grades yellow, as rope does)
SCRAPED = "#ddd7c7"                                            # where a stamp was scraped off: the weave's own pale ground
INK = "#4d4a4b"                                                # what is left of the stamp round the scrape
WAX = ["#d5caa4", "#ccc098"]                                   # a jar's wax plug: tallow-pale
GRAIN = "#bfa56a"                                              # threshed grain, heaped
GREASE = "#151417"                                             # a sheave's wheel, black with fresh grease
OLD_POST = ["#b3ada1", "#aaa498", "#bab4a8", "#a39d92"]       # a great post the wind has had for centuries (paler than a mid grey: OLD_BOARD's note)


def _ring_pts(centre, axis, r, n=17):
    """``n`` points round a circle of radius ``r`` about ``axis`` at ``centre`` (the first again at the end: a closed
    loop for ``B.tube``)."""
    ax = unit(np.asarray(axis, float))
    ref = UP if abs(ax[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    e1 = unit(np.cross(ax, ref))
    e2 = np.cross(ax, e1)
    a = np.linspace(0, 2 * math.pi, n)
    return np.asarray(centre, float) + r * (np.cos(a)[:, None] * e1 + np.sin(a)[:, None] * e2)


def _disc(mb_, centre, axis, r, colour, n=18, rim=None):
    """A flat disc of radius ``r`` facing along ``axis`` (seen from both sides); ``rim`` a colour for its edge."""
    P = _ring_pts(centre, axis, r, n + 1)[:-1]
    c = np.asarray(colour, float)
    C = np.vstack([c[None, :], np.broadcast_to(c if rim is None else np.asarray(rim, float), (n, 3))])
    mb_.add(np.vstack([np.asarray(centre, float)[None, :], P]), C, tris=[(0, 1 + k, 1 + (k + 1) % n) for k in range(n)])


def rope_lashing(mb, rng, at, r, *, turns=5, rope=6.0, axis=UP, colour=None, tail=0.0, wind=WIND, piece=0):
    """A lashing: ``turns`` turns of rope round a post of radius ``r`` at ``at`` (x, n, up: the lashing's middle on the
    post's axis ``axis``), each turn its own tone; ``tail`` the length of the loose end left hanging from it (0 = none),
    carried a little downwind. Pale by default (``PALE_ROPE``: the monks' and the old bridge's rope; give ``col('rope_tar')``
    for the camp's). The gorge's anchor posts; any lashed joint seen near."""
    at = np.asarray(at, float)
    ax = unit(np.asarray(axis, float))
    c = PALE_ROPE if colour is None else np.asarray(colour, float)
    m = mb("rope", piece)
    for j in range(int(turns)):
        cj = at + ax * ((j - (turns - 1) / 2.0) * rope * 1.7 + rng.uniform(-1.0, 1.0))
        B.tube(m, _ring_pts(cj, ax, r + rope * 0.7, 15), rope, c * rng.uniform(0.8, 1.02), sides=5, cap=False, rng=rng)
    if tail > 0:
        wv = unit(np.asarray(wind, float))
        k0 = at + wv * (r + rope) - ax * (turns * rope * 0.6)
        B.blobs(m, [k0], (rope * 1.5, rope * 1.5, rope * 1.3), c * 0.9, rng, lump=0.2, rings=4, segs=6)
        t = np.linspace(0, 1, 6)
        P = k0 + (wv * 0.3 - UP)[None, :] * (tail * t)[:, None] + wv[None, :] * (tail * 0.1 * np.sin(t * 4.0))[:, None]
        B.tube(m, P, np.linspace(rope * 0.8, rope * 0.5, 6), c * 0.95, sides=5, cap=False, rng=rng)


def cut_rope(mb, rng, top, length, *, r=6.0, wind=WIND, sway=0.1, clean=True, fray=0.0, colour=None, lead=None, piece=0):
    """A ROPE HANGING BY ONE END WHERE IT WAS CUT (STYLE.md, *The Gale Walk's kit*: the cut bridge's ends, bleached and
    frayed, the cut itself clean; the briefs of the Shrine and the Watch Steps: cut, and not by time). From ``top`` (x, n,
    up) it hangs ``length``, carried ``sway`` of that downwind, never quite straight. ``lead`` [(x, n, up), ...] points it
    runs through first (over a deck's end, over a lip) before it hangs. ``clean`` its end is cut SQUARE: a short paler
    stub, the rope's heart showing (an axe or a knife, not wear); ``fray`` 0..1 how far its last strands have come apart
    all the same (old rope does, below a clean cut). Returns its end."""
    top = np.asarray(top, float)
    wv = unit(np.asarray(wind, float))
    c = PALE_ROPE if colour is None else np.asarray(colour, float)
    t = np.linspace(0, 1, 9)
    ph = rng.uniform(0, 6)
    hang = top + (-UP)[None, :] * (length * t)[:, None] + wv[None, :] * (length * (sway * t ** 1.6 + 0.02 * np.sin(t * 6.0 + ph) * t))[:, None]
    P = np.vstack([np.asarray(lead, float).reshape(-1, 3), hang]) if lead is not None else hang
    m = mb("rope", piece)
    B.tube(m, P, np.linspace(r, r * 0.86, len(P)), c[None, :] * np.linspace(1.0, 0.9, len(P))[:, None], sides=5, cap=False, rng=rng)
    end = P[-1]
    d = unit(P[-1] - P[-2])
    if clean:
        B.tube(m, [end, end + d * r * 1.3], r * 1.08, lerp(c, B.hexc("#efe8d4"), 0.6), sides=6, cap=True, rng=rng)
    if fray > 0:
        k = 4
        side = unit(np.cross(d, UP)) if abs(d[2]) < 0.98 else np.array([1.0, 0.0, 0.0])
        for j in range(k):
            a = j * 2 * math.pi / k + rng.uniform(0, 1)
            off = (side * math.cos(a) + np.cross(d, side) * math.sin(a)) * r * 2.6 * fray
            B.tube(m, [end - d * r * 6 * fray, end - d * r * 2 * fray + off * 0.5, end + off], [r * 0.5, r * 0.4, r * 0.3], c * 0.94, sides=4,
                   cap=False, rng=rng)
    return end


def carved_post(mb, rng, foot, height, *, r=(40.0, 33.0), beak=(1.0, 0.0), lash=(0.27, 0.76), turns=5, rope=7.0, notches=None,
                colour=None, piece=0):
    """THE MONKS' ANCHOR POST of a rope bridge (the briefs of the Shrine and the Watch Steps: old, grey, carved by the
    monks, a bird's head on each, worn; pale rope lashings): a great round post of timber gone grey, split by weather
    checks down its length, darker toward its damp foot, and its top CARVED AS A BIRD'S HEAD: a collar of two cut
    rings, a round head, a hooked beak, a hollow for the eye on each side, the carving's edges worn round.

    ``foot`` (x, n, up); ``height`` to the crown of the head; ``r`` its radius at the foot and under the head;
    ``beak`` the plan direction the bird looks (give the way along the bridge: seen from the side the beak is the
    carving); ``lash`` the heights (shares of ``height``) of its rope lashings, ``turns`` turns each of rope ``rope``
    thick, pale (``rope_lashing``); ``notches`` (plan direction, low, high, count): AXE NOTCHES on the side that looks
    that way, between those heights (world units above the foot): each a wedge cut, the wood inside it paler than the
    post and a dark lip above it (the Watch Steps: the bridge was cut from its side). It stands in front of floor almost
    anywhere: give it a ``piece``. Returns {'top', 'at': height above the foot -> the point on its axis, 'r': height ->
    its radius there, 'head': the head's middle}."""
    foot = np.asarray(foot, float)
    pc = B.pick(rng, OLD_POST, 1, 0.04)[0] if colour is None else np.asarray(colour, float)
    w = mb("wood", piece)
    bk = unit(np.array([beak[0], beak[1], 0.0]))
    sd = np.cross(UP, bk)
    hh = r[1] * 2.5                                              # the head's height
    neck = height - hh
    hs = np.array([-40.0, 0.0, neck * 0.2, neck * 0.5, neck * 0.8, neck - 34.0, neck - 26.0, neck - 14.0, neck - 6.0, neck])
    rr = np.interp(hs, [-40.0, neck - 34.0], [r[0], r[1]])
    rr[6], rr[8] = rr[6] * 0.9, rr[8] * 0.9                      # the collar: two cut rings
    tone = np.interp(hs, [-40.0, neck * 0.25, neck], [0.74, 0.95, 1.04])
    tone[6], tone[8] = tone[6] * 0.62, tone[8] * 0.62

    def at(h):
        return foot + UP * float(h)

    def r_at(h):
        return float(np.interp(h, [0.0, neck], [r[0], r[1]]))
    B.tube(w, foot + UP * hs[:, None], rr, tone[:, None] * pc, sides=11, rng=rng)
    k = 6                                                        # weather checks: long dark splits down the shaft
    ang = rng.uniform(0, 2 * math.pi) + np.arange(k) * 2 * math.pi / k + rng.normal(0, 0.3, k)
    h0 = rng.uniform(0.08, 0.5, k) * neck
    ln = rng.uniform(0.2, 0.42, k) * neck
    dirs = np.stack([np.cos(ang), np.sin(ang), np.zeros(k)], -1)
    rad = np.array([r_at(h + l / 2) for h, l in zip(h0, ln)])
    B.planks(w, foot + dirs * (rad + 0.8)[:, None] + UP * h0[:, None], np.broadcast_to(UP, (k, 3)), np.cross(UP, dirs), ln, rng.uniform(5.0, 9.0, k), 2.4,
             np.broadcast_to(pc * 0.42, (k, 3)), taper=0.3, rng=rng)
    # the bird's head
    r1 = r[1]
    hc = foot + UP * (neck + hh * 0.5) + bk * r1 * 0.12
    B.lathe(w, [(r1 * 0.82, 0.0), (r1 * 1.02, hh * 0.16), (r1 * 1.12, hh * 0.42), (r1 * 1.02, hh * 0.68), (r1 * 0.74, hh * 0.88), (r1 * 0.3, hh * 0.98), (0.5, hh)],
            tuple(foot + UP * neck + bk * r1 * 0.12), np.array([pc * f for f in (0.86, 1.0, 1.05, 1.06, 1.08, 1.1, 1.1)]), segs=12)
    # (the beak long, hooked and a tone darker than the head: at a game pixel of 7 a beak 2.3 radii long was a nub, and
    # the head a knob)
    B.tube(w, [hc + bk * r1 * 0.78 + UP * hh * 0.12, hc + bk * r1 * 1.8 + UP * hh * 0.06, hc + bk * r1 * 2.7 - UP * hh * 0.12, hc + bk * r1 * 3.1 - UP * hh * 0.5],
           [r1 * 0.6, r1 * 0.46, r1 * 0.3, 3.0], np.array([pc * f for f in (0.92, 0.8, 0.7, 0.6)]), sides=7, rng=rng)
    B.tube(w, [hc - bk * r1 * 0.95 + UP * hh * 0.18, hc - bk * r1 * 0.3 + UP * hh * 0.5, hc + bk * r1 * 0.7 + UP * hh * 0.34], [r1 * 0.16, r1 * 0.2, r1 * 0.1],
           pc * 0.92, sides=5, cap=False, rng=rng)                # the crest: a ridge from the nape over the crown
    B.blobs(w, [hc + sd * sg * r1 * 0.98 + bk * r1 * 0.42 + UP * hh * 0.12 for sg in (-1, 1)], (r1 * 0.27, r1 * 0.27, r1 * 0.27), pc * 0.22, rng, lump=0.05,
            rings=4, segs=6)                                      # the eyes: hollows
    for f in lash:
        rope_lashing(mb, rng, at(f * height), r_at(f * height), turns=turns, rope=rope, piece=piece)
    if notches is not None:
        (dx, dn), lo, hi, count = notches
        nd = unit(np.array([dx, dn, 0.0]))
        ns = np.cross(UP, nd)
        pale, lip = lerp(pc, B.hexc("#efe6cf"), 0.78), pc * 0.36
        for j in range(int(count)):
            hz = lo + (hi - lo) * (j + rng.uniform(0.15, 0.85)) / count
            a = rng.normal(0, 0.3)
            o = at(hz) + (nd * math.cos(a) + ns * math.sin(a)) * (r_at(hz) + 1.6)
            tn = np.cross(UP, nd * math.cos(a) + ns * math.sin(a))
            hw, hv = rng.uniform(0.5, 0.78) * r_at(hz), rng.uniform(17.0, 27.0)
            tilt = rng.uniform(-0.22, 0.22)
            e1, e2 = tn * math.cos(tilt) + UP * math.sin(tilt), UP * math.cos(tilt) - tn * math.sin(tilt)
            w.add([o - e1 * hw, o - e2 * hv, o + e1 * hw, o + e2 * hv * 0.55], pale * rng.uniform(0.94, 1.04), quads=[(0, 1, 2, 3)])
            w.add([o - e1 * hw + (nd * 0.4), o + e2 * hv * 0.55 + nd * 0.4, o + e1 * hw + nd * 0.4, o + e2 * hv * 0.95 + nd * 0.4], lip, quads=[(0, 1, 2, 3)])
    return {"top": foot + UP * height, "at": at, "r": r_at, "head": hc}


def bridge_stub(mb, rng, a, b, half_width, z, *, beam=(62.0, 78.0), plank=62.0, gap=7.0, thick=22.0, broken=170.0, root=60.0, keep=0.5,
                colours=None, piece=0):
    """THE STUB OF A CUT PLANK BRIDGE: two beams run out from the rock at plan point ``a`` toward ``b`` (where the stub
    ends in the air), ``half_width`` either side of that line, boards across them, their top at ``z``; over the last
    ``broken`` of it the boards are snapped short, slewed, hanging by a nail or gone (``keep`` the share left there),
    and the beams' ends are hacked. Old grey timber (``colours``, default ``OLD_BOARD``). ``root`` how far it runs back
    onto the rock. Keep ``z`` at the floor's height or a little under: it lies in the plate beside walkable floor.
    Returns {'along', 'left' (unit vectors), 'at': (distance from a, across to the left, up) -> point, 'length'}."""
    a, b = np.asarray(a, float)[:2], np.asarray(b, float)[:2]
    L = float(np.hypot(*(b - a)))
    al = np.array([(b[0] - a[0]) / L, (b[1] - a[1]) / L, 0.0])
    lf = np.cross(UP, al)
    pal = list(colours or OLD_BOARD)
    w = mb("wood", piece)
    A3 = np.array([a[0], a[1], float(z)])

    def at(s, across=0.0, up=0.0):
        return A3 + al * s + lf * across + UP * up
    for sg in (-1.0, 1.0):
        e = L - rng.uniform(0.0, 46.0)
        c = B.pick(rng, pal, 1, 0.04)[0] * 0.8
        off = sg * (half_width - beam[0] * 0.75)
        timber(w, [at(-root, off, -thick - beam[1] / 2), at(e * 0.55, off, -thick - beam[1] / 2 - 3.0), at(e, off, -thick - beam[1] / 2 - 9.0)], beam[0], beam[1],
               c, rng=rng)
        k = 4                                                     # its end hacked through: splinters
        B.planks(w, at(e, off, -thick - beam[1] / 2 - 9.0) + lf * rng.uniform(-0.3, 0.3, (k, 1)) * beam[0] + UP * rng.uniform(-0.3, 0.3, (k, 1)) * beam[1],
                 al + rng.normal(0, 0.16, (k, 3)), np.broadcast_to(lf, (k, 3)), rng.uniform(26, 80, k), rng.uniform(8, 18, k), rng.uniform(5, 9, k),
                 np.broadcast_to(c * 1.3, (k, 3)), taper=0.15, rng=rng)
    s = -root * 0.5
    while s < L - 6.0:
        wd = plank * rng.uniform(0.85, 1.15)
        f = float(np.clip((s + wd / 2 - (L - broken)) / max(broken, 1.0), 0, 1))       # 0 where it is whole .. 1 at its end
        s0 = s
        s += wd + gap
        if f > 0 and rng.uniform() > 1.0 - (1.0 - keep) * (0.45 + f):
            continue                                              # gone
        ln = 2 * half_width + rng.uniform(12.0, 44.0)
        lo = -ln / 2 + rng.uniform(-8.0, 8.0)
        slew, drop, c = 0.0, 0.0, B.pick(rng, pal, 1, 0.05)[0]
        if f > 0:
            side = 1.0 if rng.uniform() < 0.5 else -1.0           # snapped: what is left hangs on one beam
            ln *= rng.uniform(0.42, 0.9)
            lo = -half_width - rng.uniform(4.0, 24.0) if side > 0 else half_width + rng.uniform(4.0, 24.0) - ln
            slew, drop = rng.normal(0, 0.2 * f), rng.uniform(0.0, 0.16) * f
        Ld = unit(lf * math.cos(slew) + al * math.sin(slew) - UP * drop)
        B.planks(w, [at(s0 + wd / 2, lo, -thick / 2)], [Ld], [np.cross(Ld, UP)], [ln], [wd], [thick], [c], rng=rng)
    return {"along": al, "left": lf, "at": at, "length": L}


def hanging_walkway(mb, rng, top_a, top_b, length, *, plank=(60.0, 18.0), step=84.0, keep=0.72, swing=(0.0, 0.0), twist=0.0, sag=0.05, rope=7.0,
                    colours=None, piece=0):
    """A CUT ROPE BRIDGE'S DECK HANGING BY ONE END, LIKE A LADDER (the Shrine's brief: the walkway hanging down into the
    gorge like a ladder, all bleached grey): two side ropes from ``top_a`` and ``top_b`` (x, n, up: where they are still
    fast, the deck's width apart) down ``length``, boards lashed across between them every ``step``, about ``keep`` of
    them still there, one or two hanging by one end; the ropes' lower ends cut (``cut_rope``'s clean end).

    ``swing`` (east, north): how far its foot is carried off the plumb; ``twist`` degrees its foot is turned from its
    head, about the vertical. A DECK THAT HANGS STRAIGHT DOWN FROM A BRIDGE THAT RAN AWAY FROM THE CAMERA'S SIDE IS
    EDGE-ON TO THE CAMERA: a line. The wind turns a thing that hangs by two ropes: give it 50 to 70 degrees and its
    lower boards lie across the view, as a ladder's rungs. ``sag`` how far the boards' weight bows the ropes in.
    In the plate: hang it below every floor beside it, or give it a ``piece``. Returns the two ropes' ends."""
    A0, B0 = np.asarray(top_a, float), np.asarray(top_b, float)
    mid0 = (A0 + B0) / 2
    hw0 = float(np.linalg.norm(B0 - A0)) / 2
    s0 = unit((B0 - A0) * np.array([1.0, 1.0, 0.0]))
    pal = list(colours or OLD_BOARD)
    sw = np.array([swing[0], swing[1], 0.0])
    tw = math.radians(twist)

    def frame(t):
        """the deck's middle and its across direction at share t of the way down"""
        t = float(t)
        c = mid0 - UP * (length * t) + sw * t ** 1.5 + UP * (A0[2] + B0[2] - 2 * mid0[2]) * 0.0
        a = tw * t ** 1.2
        sd = np.array([s0[0] * math.cos(a) - s0[1] * math.sin(a), s0[0] * math.sin(a) + s0[1] * math.cos(a), 0.0])
        return c, sd, hw0 * (1.0 - sag * math.sin(math.pi * min(t * 1.1, 1.0)))
    ts = np.linspace(0, 1, 15)
    ends = []
    for sg, tp in ((-1.0, A0), (1.0, B0)):
        P = []
        for t in ts:
            c, sd, hw = frame(t)
            P.append(c + sd * sg * hw + (tp[2] - mid0[2]) * UP * (1 - t))
        P = np.array(P)
        B.tube(mb("rope", piece), P, np.linspace(rope, rope * 0.9, len(P)), PALE_ROPE * rng.uniform(0.88, 0.98), sides=5, cap=False, rng=rng)
        d = unit(P[-1] - P[-2])
        B.tube(mb("rope", piece), [P[-1], P[-1] + d * rope * 1.3], rope * 1.08, lerp(PALE_ROPE, B.hexc("#efe8d4"), 0.6), sides=6, rng=rng)
        ends.append(P[-1])
    w = mb("wood", piece)
    n = max(2, int(length / step))
    for k in range(n):
        t = (k + 0.6) / n
        if rng.uniform() > keep:
            continue
        c, sd, hw = frame(t)
        dn = unit(frame(min(t + 0.02, 1.0))[0] - frame(max(t - 0.02, 0.0))[0])
        col_ = B.pick(rng, pal, 1, 0.05)[0] * rng.uniform(0.88, 1.0)
        ln = 2 * hw + rng.uniform(14.0, 40.0)
        if rng.uniform() < 0.14:                                  # hanging by one end
            sg = 1.0 if rng.uniform() < 0.5 else -1.0
            Ld = unit(-sd * sg * 0.45 + dn)
            B.planks(w, [c + sd * sg * hw], [Ld], [np.cross(Ld, np.cross(sd, dn))], [ln * 0.9], [plank[0]], [plank[1]], [col_], rng=rng)
            continue
        sl = rng.normal(0, 0.05)
        Ld = unit(sd + dn * sl)
        B.planks(w, [c - Ld * ln / 2], [Ld], [np.cross(Ld, np.cross(sd, dn))], [ln], [plank[0]], [plank[1]], [col_], rng=rng)
        for sg in (-1.0, 1.0):                                    # its lashing to each rope
            B.tube(mb("rope", piece), [c + sd * sg * hw - dn * plank[0] * 0.3, c + sd * sg * hw + dn * plank[0] * 0.3], rope * 1.5, PALE_ROPE * 0.84, sides=5,
                   cap=False, rng=rng)
    return ends


def pulley(mb, rng, root, out, *, run=None, reach=95.0, wheel=70.0, thick=30.0, plate=(150.0, 190.0), grease=True, piece=0):
    """AN IRON PULLEY ON A BRACKET out of a rock face (the Shrine's brief: under the bridge's stub, out of sight from
    above, a pulley with fresh grease and dark tarred rope: the camera sees it, the monastery cannot). A plate bolted
    to the face at ``root`` (x, n, up), two cheeks reaching ``reach`` along the plan direction ``out`` and a strut under
    them, and between the cheeks the sheave: a grooved wheel of radius ``wheel``, UPRIGHT, in the vertical plane of
    ``run`` (the plan direction the rope leaves it; default ``out``), so a camera that looks across the rope's run sees
    its whole round face. ``grease`` its wheel is BLACK and wet with it, and a run of it has dripped down the plate (new
    grease on old iron is the clue). Rust on the plate. A rope goes over its top and under its foot: a loop.
    Returns {'hub', 'top', 'bottom' (where a rope's two runs leave it), 'run', 'axis'}."""
    root = np.asarray(root, float)
    o = unit(np.array([out[0], out[1], 0.0]))
    rn = o if run is None else unit(np.array([run[0], run[1], 0.0]))
    ax = np.cross(UP, rn)                                         # the wheel's axle
    hub = root + o * reach
    m = mb("metal", piece)
    iron = B.pick(rng, IRON, 1, 0.05)[0]
    Rm = np.stack([np.cross(UP, o), o, UP], -1)
    A.box(m, root + o * 5.0, (plate[0], 12.0, plate[1]), lerp(iron, B.hexc("#6f6252"), 0.45), R=Rm)   # old iron gone brown (RUST itself grades to a red)
    for sg in (-1.0, 1.0):                                        # the two cheeks, and the bolts' heads
        cp = ax * sg * (thick * 0.5 + 7.0)
        timber(m, [root + cp + UP * 34.0, hub + cp + UP * 8.0, hub + cp + rn * wheel * 0.25], 9.0, 34.0, iron, rng=rng)
        timber(m, [root + cp - UP * (plate[1] * 0.42), hub + cp - UP * 10.0], 8.0, 20.0, iron * 0.9, rng=rng)
        B.blobs(m, [root + o * 12.0 + np.cross(UP, o) * sg * plate[0] * 0.36 + UP * su * plate[1] * 0.36 for su in (-1, 1)], (9.0, 9.0, 9.0), iron * 0.8, rng, lump=0.1,
                rings=4, segs=6)
    wc = B.hexc(GREASE) if grease else iron * 0.9
    B.tube(m, _ring_pts(hub, ax, wheel - thick * 0.3, 21), thick * 0.52, wc, sides=7, cap=False, rng=rng)          # the rim
    for sg in (-1.0, 1.0):
        _disc(m, hub + ax * sg * thick * 0.2, ax, wheel - thick * 0.45, wc * 1.25, n=18, rim=wc)
    B.tube(m, [hub - ax * (thick * 0.5 + 16.0), hub + ax * (thick * 0.5 + 16.0)], 10.0, iron * 1.2, sides=7, rng=rng)   # the axle pin
    if grease:
        g = mb("dark", piece)
        for k in range(3):                                        # what has run down the plate from it
            x0 = np.cross(UP, o) * rng.uniform(-0.3, 0.3) * plate[0]
            p0 = root + o * 12.5 + x0 - UP * rng.uniform(0.0, 0.2) * plate[1]
            ln = rng.uniform(0.3, 0.6) * plate[1]
            quad_grid(g, np.array([[p0 - np.cross(UP, o) * 7.0, p0 + np.cross(UP, o) * 7.0], [p0 - UP * ln - np.cross(UP, o) * 2.5, p0 - UP * ln + np.cross(UP, o) * 2.5]]),
                      B.hexc(GREASE), smooth_=False)
    return {"hub": hub, "top": hub + UP * wheel, "bottom": hub - UP * wheel, "run": rn, "axis": ax}


def capstan_winch(mb, rng, at, *, axis=(0.0, 1.0), drum=(76.0, 230.0), axle=150.0, head=-1.0, bars=6, bar=150.0, cables=(-46.0, 46.0),
                  turns=5, cable=7.0, white=True, pink=0.45, brace_to=None, piece=0):
    """THE *THISTLE*'S CAPSTAN LAID ON ITS SIDE AS A WINCH (the Watch Steps' brief: an iron-bound drum on trestles of
    ship's rib, traces of pink paint, its bars' ends whitewashed; two tarred cables off the drum). The deserters' winch
    at the far side of the cut bridge; the Shrine sees it across the gorge.

    ``at`` (x, n, up) the ground under the drum's middle; ``axis`` the plan direction its axle lies along; ``drum``
    (radius, length) of the barrel: whelped (its staves stand proud between the iron hoops), bound with three hoops,
    old paint on it in patches (``pink`` 0..1 how much of the hull's pink is left); ``axle`` the axle's height.
    At the end ``head`` (-1 or +1 along ``axis``) the capstan's head: a thick drumhead with ``bars`` bars through it,
    each ``bar`` long, hand-pale, and THEIR ENDS WHITEWASHED when ``white`` (they turn it at night, without a lamp).
    Two trestles carry the axle, each an X of the ship's ribs (dark, heavy, a little curved) on a sole timber;
    ``brace_to`` [(x, n, up), ...] points on the rock behind it that a raking shore runs to from each trestle's head.
    ``cables`` where along the axle (from the drum's middle) each cable is wound: ``turns`` turns of tarred rope
    ``cable`` thick side by side. Returns {'hub': the head's middle, 'lead': [the top of each winding, where its cable
    leaves the drum], 'axis', 'top': the drum's top height, 'bars': the bars' ends}."""
    at = np.asarray(at, float)
    ax = unit(np.array([axis[0], axis[1], 0.0]))
    sd = np.cross(UP, ax)
    c0 = at + UP * axle
    R, Ld = float(drum[0]), float(drum[1])
    w, m = mb("wood", piece), mb("metal", piece)
    iron = B.pick(rng, IRON, 1, 0.05)[0]
    bare, paint = B.pick(rng, SHIP_TIMBER, 1, 0.05)[0], B.pick(rng, HULL_PINK, 1, 0.04)[0]
    # the barrel: staves, pink in patches
    k = 9
    tt = np.linspace(-0.5, 0.5, k)
    ring_n = 14
    ang = np.linspace(0, 2 * math.pi, ring_n + 1)
    V = np.zeros((k, ring_n + 1, 3))
    C = np.zeros((k, ring_n + 1, 3))
    for i, t in enumerate(tt):
        for j, a in enumerate(ang):
            whelp = 1.0 + 0.06 * (j % 2)
            V[i, j] = c0 + ax * (t * Ld) + (sd * math.cos(a) + UP * math.sin(a)) * R * whelp * (1.0 - 0.06 * abs(t) * 2)
            p = float(B.fbm(np.array([a * 1.3 + 3.0]), np.array([t * 3.0 + 1.0]), 2, 17)[0])
            C[i, j] = lerp(bare * (0.86 + 0.2 * (j % 2)), paint, pink * float(np.clip((p - 0.42) * 4.0, 0, 1)))
    quad_grid(w, V, C, smooth_=False)
    for t in (-0.5, 0.5):                                         # its two cheeks
        _disc(w, c0 + ax * (t * Ld), ax, R * 1.42, bare * 0.82, n=16, rim=bare * 0.7)
        B.tube(m, _ring_pts(c0 + ax * (t * Ld), ax, R * 1.42, 19), 6.0, iron, sides=5, cap=False, rng=rng)
    for t in (-0.3, 0.0, 0.3):                                    # the hoops
        B.tube(m, _ring_pts(c0 + ax * (t * Ld), ax, R * 1.05, 19), 5.5, iron * 1.05, sides=5, cap=False, rng=rng)
    B.tube(m, [c0 - ax * (Ld * 0.5 + 120.0), c0 + ax * (Ld * 0.5 + 120.0)], 13.0, iron * 1.1, sides=7, rng=rng)       # the axle
    # the cables' windings
    lead = []
    tar = B.pick(rng, TAR, 1, 0.05)[0]
    for cz in cables:
        for j in range(int(turns)):
            cj = c0 + ax * (cz + (j - (turns - 1) / 2.0) * cable * 1.9)
            B.tube(mb("rope", piece), _ring_pts(cj, ax, R * 1.06 + cable * 0.8, 19), cable, tar * rng.uniform(0.86, 1.06), sides=5, cap=False, rng=rng)
        lead.append(c0 + ax * cz + UP * (R * 1.06 + cable * 1.6))
    # the capstan's head and its bars
    hd = float(np.sign(head) or -1.0)
    hc = c0 + ax * hd * (Ld * 0.5 + 62.0)
    B.tube(w, [hc - ax * 40.0, hc + ax * 40.0], R * 0.74, bare * 0.74, sides=12, rng=rng)
    for t in (-36.0, 36.0):
        B.tube(m, _ring_pts(hc + ax * t, ax, R * 0.76, 17), 5.0, iron, sides=5, cap=False, rng=rng)
    tips = []
    for j in range(int(bars)):
        a = j * 2 * math.pi / bars + 0.33
        d = sd * math.cos(a) + UP * math.sin(a)
        tip = hc + d * bar
        B.tube(w, [hc + d * R * 0.5, hc + d * (bar * 0.6), tip], [9.5, 8.5, 7.5], B.pick(rng, HAND_WORN, 1, 0.04)[0], sides=6, rng=rng)
        if white:
            B.tube(mb("whitewash", piece), [hc + d * (bar - 34.0), tip + d * 1.5], 9.0, B.pick(rng, WHITEWASH, 1, 0.03)[0], sides=6, rng=rng)
        tips.append(tip)
    # the trestles: an X of the ship's ribs at each end of the barrel, on a sole timber
    rc = B.pick(rng, RIB, 1, 0.05)[0]
    for j, t in enumerate((-(Ld * 0.5 + 34.0), Ld * 0.5 + 34.0)):
        b0 = at + ax * t
        for sg in (-1.0, 1.0):
            foot_, mid_, hd_ = b0 + sd * sg * 128.0 - UP * 8.0, b0 + sd * sg * 52.0 + UP * axle * 0.62, b0 - sd * sg * 26.0 + UP * (axle + 46.0)
            timber(w, B.smooth_path(np.array([foot_, mid_ + sd * sg * 8.0, hd_]), 3), 30.0, 38.0, rc * (0.94 + 0.1 * sg), up=ax, rng=rng)
        timber(w, [b0 - sd * 150.0 + UP * 10.0, b0 + sd * 150.0 + UP * 10.0], 34.0, 26.0, rc * 0.86, rng=rng)
        if brace_to is not None and j < len(brace_to) and brace_to[j] is not None:
            q = np.asarray(brace_to[j], float)
            timber(w, [b0 + UP * (axle + 40.0), q], 24.0, 28.0, rc * 0.9, rng=rng)
            A.box(m, q, (38.0, 30.0, 30.0), iron)
    return {"hub": hc, "lead": lead, "axis": ax, "top": at[2] + axle + R * 1.06, "bars": tips}


def cable_roller(mb, rng, a, b, z, *, r=26.0, stake=118.0, piece=0):
    """A roller at a lip that cables run over (the deserters': a peeled log on an iron pin between two stakes driven
    into the rock, the log dark where the tarred rope has run). From plan point ``a`` to ``b`` (its two stakes), on
    ground at ``z``; ``stake`` the stakes' height, ``r`` the roller's radius. Returns the roller's top height."""
    a3, b3 = plan3(a, z), plan3(b, z)
    al = unit(b3 - a3)
    w = mb("wood", piece)
    rc = B.pick(rng, RIB, 1, 0.05)[0]
    for p in (a3, b3):
        B.tube(w, [p - UP * 20.0, p + UP * stake], [17.0, 14.0], rc, sides=6, rng=rng)
    hz = stake - r - 8.0
    c = B.pick(rng, SPAR, 1, 0.05)[0]
    P = np.linspace(a3 - al * 14.0 + UP * hz, b3 + al * 14.0 + UP * hz, 7)
    tone = np.array([1.0, 0.95, 0.62, 0.7, 0.62, 0.95, 1.0])     # tar where the cables run
    B.tube(w, P, r, tone[:, None] * c, sides=10, rng=rng)
    B.tube(mb("metal", piece), [P[0] - al * 8.0, P[-1] + al * 8.0], 6.0, B.pick(rng, IRON, 1, 0.05)[0], sides=5, rng=rng)
    return float(z + hz + r)


def plank_basket(mb, rng, at, *, size=(210.0, 150.0, 120.0), yaw=0.0, spreader=(1.3, 190.0), hang=None, load=True, pink=1.0, piece=0):
    """THE DESERTERS' BASKET (the Watch Steps' brief: a hull-plank box on a spreader): an open box knocked together
    from the *Thistle*'s planks (pink, one of them with its piece of the cream stripe, one bare), its corners strapped
    in iron, slung by four tarred ropes from a spreader bar over it, and the spreader hung by a sling from each of
    ``hang`` [(x, n, up), (x, n, up)] (two points on the cables it rides). ``at`` (x, n, up) the middle of its floor;
    ``size`` (length, width, depth); ``yaw`` radians its length is turned from east; ``spreader`` (its length as a
    share of the box's, its height above the box's rim); ``load`` a sack's top showing in it; ``pink`` 0..1 how much
    of the hull's paint its planks have kept (the rest is bare silvered wood: at 1 the grade made the box the most
    saturated thing in the Shrine's picture, a room where the red law allows no red).
    Returns {'rim': the rim's height, 'spreader': its two ends}."""
    at = np.asarray(at, float)
    ex = np.array([math.cos(yaw), math.sin(yaw), 0.0])
    ey = np.cross(UP, ex)
    Lx, Wy, Dz = size
    pm = mb("paint", piece)
    cream, bare = B.pick(rng, CREAM, 1, 0.03)[0], B.pick(rng, SILVER, 1, 0.04)[0]
    cols = lerp(bare[None, :], B.pick(rng, HULL_PINK, 8, 0.05), float(np.clip(pink, 0, 1)))
    Rm = np.stack([ex, ey, UP], -1)
    A.box(mb("wood", piece), at + UP * 6.0, (Lx - 8.0, Wy - 8.0, 12.0), B.pick(rng, SHIP_TIMBER, 1, 0.05)[0] * 0.6, R=Rm)       # its floor, dark inside
    k = 0
    for (d, half, ln) in ((ey, Wy / 2, Lx), (-ey, Wy / 2, Lx), (ex, Lx / 2, Wy), (-ex, Lx / 2, Wy)):
        along = np.cross(UP, d)
        for row in range(2):
            c = bare if k == 5 else cols[k % len(cols)]
            o = at + d * half + UP * (Dz * (0.25 + 0.5 * row))
            A.box(pm, o, (ln + 10.0, 12.0, Dz * 0.5 - 3.0), c, R=np.stack([along, d, UP], -1))
            if k == 2:                                            # a piece of the trim stripe
                A.box(pm, o + d * 6.5 + UP * 6.0, (ln * 0.8, 1.5, Dz * 0.16), cream, R=np.stack([along, d, UP], -1))
            k += 1
    corners = [at + ex * sx * Lx / 2 + ey * sy * Wy / 2 for sx in (-1, 1) for sy in (-1, 1)]
    iron = B.pick(rng, IRON, 1, 0.05)[0]
    for q in corners:
        B.tube(mb("metal", piece), [q + UP * 2.0, q + UP * (Dz + 4.0)], 7.5, iron, sides=5, rng=rng)
    if load:
        B.blobs(mb("cloth", piece), [at + UP * (Dz * 0.74) + ex * Lx * 0.12], (Lx * 0.3, Wy * 0.34, Dz * 0.34), B.pick(rng, SACKING, 1, 0.05)[0], rng,
                lump=0.14, rings=5, segs=9)
    s0 = at + UP * (Dz + spreader[1]) - ex * (Lx * spreader[0] / 2)
    s1 = at + UP * (Dz + spreader[1]) + ex * (Lx * spreader[0] / 2)
    timber(mb("wood", piece), [s0, s1], 26.0, 30.0, B.pick(rng, SHIP_TIMBER, 1, 0.05)[0], rng=rng)
    for q in corners:
        e = s0 if (q - at) @ ex < 0 else s1
        tarred_rope(mb, rng, q + UP * Dz, e, sag=0.0, r=4.6, piece=piece)
    if hang is not None:
        for e, h in zip((s0, s1), hang):
            h = np.asarray(h, float)
            tarred_rope(mb, rng, e, h, sag=0.0, r=5.0, piece=piece)
            B.tube(mb("metal", piece), _ring_pts(h + UP * 3.0, ex, 14.0, 11), 4.0, iron, sides=4, cap=False, rng=rng)   # its hook over the cable
    return {"rim": float(at[2] + Dz), "spreader": (s0, s1)}


def grain_sack(mb, rng, at, *, size=(118.0, 86.0, 150.0), yaw=0.0, lying=False, scraped=True, patch=(0.5, 0.3), colours=None, piece=0):
    """A GRAIN SACK, ARMY ISSUE WITH THE MARK SCRAPED OFF (the Shrine's brief: plain grain sacks with a scraped patch
    where a stamp was; the Watch Steps: the same sacks waiting by the winch): a full sack of plain sacking standing on
    its flat foot, its mouth gathered and tied with a cord, a seam down one side; and on its face A PALE RAGGED PATCH
    where the weave was scraped, a ghost of the stamp's ink left round its edge.

    ``at`` (x, n, up) the middle of its foot; ``size`` (width, depth, height); ``yaw`` radians: the way its FACE (the
    scraped side) looks, from south, turning toward east (0 = it faces south, toward a camera that looks north);
    ``lying`` it lies on its back, its mouth toward ``yaw``'s right; ``scraped`` the patch; ``patch`` (width, height) of
    it as shares of the sack's. THE PATCH MUST BE 5 GAME PIXELS ACROSS TO READ: on the Shrine's camera a sack 118 wide
    is 14 pixels, and half of that is the patch. Returns the top of its tie."""
    at = np.asarray(at, float)
    wd, dp, ht = size
    cs, sn = math.cos(yaw), math.sin(yaw)
    ex, ey = np.array([cs, sn, 0.0]), np.array([-sn, cs, 0.0])    # ex along its width, ey its depth (its face looks along -ey)
    ez = UP.copy()
    if lying:
        ey, ez = UP.copy(), np.array([cs, sn, 0.0])
        ex = np.cross(ey, ez)
        at = at + UP * dp * 0.46
    c = B.pick(rng, list(colours or SACKING), 1, 0.05)[0]
    tt = np.array([0.0, 0.04, 0.16, 0.36, 0.56, 0.74, 0.84, 0.9, 0.95, 1.0])
    pf = np.array([0.8, 0.95, 1.02, 1.04, 0.98, 0.84, 0.56, 0.3, 0.36, 0.44])          # its outline: full, then gathered to the tie
    lean = rng.normal(0, 0.03, 2)
    ang = np.linspace(0, 2 * math.pi, 21)
    sq = (np.abs(np.cos(ang)) ** 3.4 + np.abs(np.sin(ang)) ** 3.4) ** (-1 / 3.4)       # a boxy round section

    def surf(t, a):
        f = np.interp(t, tt, pf)
        e = np.interp(a % (2 * math.pi), ang, sq)
        lump = 1.0 + 0.05 * np.sin(a * 3.0 + t * 7.0 + lean[0] * 40.0)
        return (at + ex * (np.cos(a) * e * f * lump * wd / 2 + lean[0] * t * ht)[..., None]
                + ey * (np.sin(a) * e * f * lump * dp / 2 + lean[1] * t * ht)[..., None] + ez * (t * ht)[..., None])
    T, An = np.meshgrid(tt, ang, indexing="ij")
    tone = (0.9 + 0.14 * np.sin(np.pi * np.clip(T, 0, 1)) + 0.05 * np.cos(An * 2.0))[..., None]
    quad_grid(mb("cloth", piece), surf(T, An), c[None, None, :] * tone, flip=True)
    mb("cloth", piece).add(np.vstack([at[None, :], surf(np.zeros(20), ang[:-1])]), c * 0.7, tris=[(0, 1 + (k + 1) % 20, 1 + k) for k in range(20)])
    tie = at + ez * (0.9 * ht) + ex * lean[0] * 0.9 * ht + ey * lean[1] * 0.9 * ht
    B.tube(mb("rope", piece), _ring_pts(tie, ez, wd * 0.17, 13), 4.2, PALE_ROPE * 0.8, sides=4, cap=False, rng=rng)
    if scraped:
        pw, ph = patch
        a0 = -math.pi / 2                                         # the face looks along -ey
        aa = a0 + np.linspace(-1, 1, 7) * pw * 1.05
        t0 = 0.3 + rng.uniform(-0.03, 0.03)
        tp = t0 + np.linspace(0, 1, 5) * ph
        Tp, Ap = np.meshgrid(tp, aa, indexing="ij")
        P = surf(Tp, Ap)
        ctr = at + ez * (Tp * ht)[..., None]
        P = P + unit(P - ctr) * 1.6
        jit = rng.normal(0, 0.012 * wd, P.shape)
        edge = np.zeros(Tp.shape, bool)
        edge[0, :] = edge[-1, :] = edge[:, 0] = edge[:, -1] = True
        P = P + jit * edge[..., None]
        C = np.where(edge[..., None], lerp(B.hexc(SCRAPED), B.hexc(INK), 0.34), B.hexc(SCRAPED)) * (0.96 + 0.08 * rng.uniform(size=Tp.shape))[..., None]
        quad_grid(mb("cloth", piece), P, C, smooth_=False, flip=True)
    return tie + ez * ht * 0.1


def sealed_jar(mb, rng, pos, *, h=150.0, r=None, drips=3, piece=0):
    """AN OIL JAR SEALED WITH WAX (the Shrine's brief: oil jars sealed with wax; the Watch Steps: an oil jar waiting by
    the winch): ``jar``'s jar (the same dull clay: read its note before changing it), its mouth plugged with a cap of
    pale wax that has run down its neck in ``drips`` runs, and a cord round the neck under the cap. ``pos`` (x, n, up),
    ``h`` its height, ``r`` its belly. The pale cap on the dark mouth is what reads at game size. Returns its top."""
    pos = np.asarray(pos, float)
    r = r or h * 0.36
    jar(mb, rng, tuple(pos), h=h, r=r, lid=False, piece=piece)
    wx = B.pick(rng, WAX, 1, 0.03)[0]
    m = mb("clay", piece)
    B.lathe(m, [(r * 0.62, -h * 0.03), (r * 0.66, h * 0.01), (r * 0.5, h * 0.05), (r * 0.2, h * 0.075)], tuple(pos + UP * h), wx, segs=12, close_top=True)
    for k in range(int(drips)):
        a = rng.uniform(0, 2 * math.pi)
        d = np.array([math.cos(a), math.sin(a), 0.0])
        ln = rng.uniform(0.07, 0.17) * h
        B.tube(m, [pos + UP * h + d * r * 0.6, pos + UP * (h - ln * 0.5) + d * r * 0.53, pos + UP * (h - ln) + d * r * 0.6], [5.0, 4.2, 5.4], wx * 0.97, sides=5,
               rng=rng)
    B.tube(mb("rope", piece), _ring_pts(pos + UP * h * 0.9, UP, r * 0.52, 13), 3.4, PALE_ROPE * 0.78, sides=4, cap=False, rng=rng)
    return pos + UP * (h * 1.075)


def roofed_shrine(mb, rng, centre, half, *, plinth=56.0, step=(70.0, 26.0), posts=300.0, post=(17.0, 14.0), inset=36.0, cap=190.0,
                  scale=40.0, finial=34.0, piece=0):
    """A SMALL BURMECIAN ROOF ON FOUR POSTS over something the monks left (the Shrine's brief: the monks' cairn under a
    small Burmecian roof on four posts: slate-teal fish-scale tile, a teardrop finial): the Cloister's bell-frame roof
    (``tile_cap``, the same tiles and the same keel outline) on four legs of pegged pine, lashed, on a plinth of the
    monks' worn slabs with a step before it. What stands under it (a cairn, offerings, a bell from its front beam) is
    the room's.

    ``centre`` (x, n, up) the ground under its middle; ``half`` (east, north) the roof's half size at its eaves;
    ``plinth`` the plinth's height and ``step`` (depth, height) of the step along its SOUTH side (None = none);
    ``posts`` the posts' height from the plinth's top to the beams' underside (a person is 560: at 300 it is a wayside
    shrine one stoops to), ``post`` their radius at foot and head, ``inset`` how far they stand in from the eaves;
    ``cap`` the roof's height from the beams to its point; ``scale`` a tile's length; ``finial`` the teardrop's size
    (it stands 2.5 of that over the point; 0 = none). A CAMERA THAT LOOKS DOWN SEES UNDER THE FRONT EAVE ONLY WHAT LIES
    BELOW THE SIGHT LINE OVER THAT EAVE: hang a bell from the FRONT beam, and keep what must be seen in the front half.
    Returns {'top': the plinth's top (up), 'eave': the beams' underside (up), 'posts': their four feet,
    'beam': {'s', 'n', 'w', 'e'}: each beam's two ends (its underside), 'point': the roof's point, 'tip': the
    finial's, 'at': (east of the middle, north of it, above the plinth's top) -> the point}."""
    c = np.asarray(centre, float)
    hx, hn = float(half[0]), float(half[1])
    top = c[2] + plinth
    st = mb("dressed", piece)
    # the plinth: a body, and the monks' slabs on it, each a little out of true
    A.box(st, c + UP * (plinth * 0.3), (2 * hx - 26.0, 2 * hn - 26.0, plinth * 0.6 + 10.0), B.pick(rng, MONK_STONE, 1, 0.04)[0] * 0.84)
    nx, nn = 3, 2
    wx, wn = (2 * hx - 8.0) / nx, (2 * hn - 8.0) / nn
    cc = [(c[0] - hx + 4.0 + wx * (i + 0.5) + rng.uniform(-4, 4), c[1] - hn + 4.0 + wn * (j + 0.5) + rng.uniform(-4, 4), c[2] + plinth * 0.78)
          for i in range(nx) for j in range(nn)]
    stones(st, cc, [(wx - 7.0 + rng.uniform(-8, 8), wn - 7.0 + rng.uniform(-8, 8), plinth * 0.46) for _ in cc], rng.normal(0, 0.014, len(cc)),
           B.pick(rng, MONK_STONE, len(cc), 0.05), rng, chip=0.12, top=1.08)
    if step is not None:
        stones(st, [(c[0] + sx * hx * 0.36 + rng.uniform(-5, 5), c[1] - hn - step[0] / 2 + 6.0, c[2] + step[1] / 2 - 4.0) for sx in (-1, 1)],
               [(hx * 0.7, step[0], step[1] + 8.0)] * 2, rng.normal(0, 0.02, 2), B.pick(rng, MONK_STONE, 2, 0.05) * 0.96, rng, chip=0.14, top=1.1)
    feet = [np.array([c[0] + sx * (hx - inset), c[1] + sy * (hn - inset), top]) for sy in (-1, 1) for sx in (-1, 1)]     # SW, SE, NW, NE
    w = mb("wood", piece)
    eave = top + posts
    for p in feet:
        pc = B.pick(rng, POLE, 1, 0.05)[0]
        stones(st, [p + UP * 4.0], [(62.0, 62.0, 16.0)], [rng.uniform(0, 1)], B.pick(rng, MONK_STONE, 1, 0.05) * 1.02, rng, chip=0.16)
        B.tube(w, [p + UP * 6.0, p + UP * posts * 0.5 + rng.normal(0, 2.0, 3) * np.array([1, 1, 0]), p + UP * (posts + 30.0)], [post[0], (post[0] + post[1]) / 2, post[1]],
               np.array([pc * f for f in (0.84, 0.96, 1.02)]), sides=8, rng=rng)
        rope_lashing(mb, rng, p + UP * (posts - 16.0), post[1] + 1.0, turns=4, rope=4.6, piece=piece)
    bc = B.pick(rng, POLE, 1, 0.04)[0] * 0.86
    ends = {}
    for key, (i0, i1) in (("s", (0, 1)), ("n", (2, 3)), ("w", (0, 2)), ("e", (1, 3))):
        a_, b_ = feet[i0] + UP * posts, feet[i1] + UP * posts
        d = unit(b_ - a_)
        timber(w, [a_ - d * 44.0 + UP * 20.0, b_ + d * 44.0 + UP * 20.0], 44.0, 40.0, bc * rng.uniform(0.94, 1.04), rng=rng)
        ends[key] = (a_, b_)
    base = np.array([c[0], c[1], eave + 36.0])
    tile_cap(mb, rng, base, (hx, hn), cap, box=5.0, scale=scale, finial=False, piece=piece)
    point = base + UP * cap
    tip = point
    if finial > 0:
        s = float(finial)
        B.lathe(mb("dressed", piece), [(s * 0.2, -s * 0.3), (s * 0.55, 0.0), (s * 0.95, s * 0.5), (s * 0.8, s * 1.0), (s * 0.4, s * 1.5), (s * 0.12, s * 2.1), (0.5, s * 2.5)],
                tuple(base + UP * (cap * 0.96)), col("bur_stone") * 1.1, segs=12)
        tip = base + UP * (cap * 0.96 + s * 2.5)

    def at(e, n, up=0.0):
        return np.array([c[0] + e, c[1] + n, top + up])
    return {"top": float(top), "eave": float(eave), "posts": feet, "beam": ends, "point": point, "tip": tip, "at": at}


def old_court(X, N, keep, *, size=(420.0, 300.0), turn=0.0, worn=None, tones=0.12, seed=5):
    """AN OLD PAVED COURT, HALF GONE (the Shrine's brief: big worn flags near the shrine, bare rock toward the prow,
    grit in the joints; it carries a crowd and a battle, so it must read at every spot without drawing the eye): which
    of the monks' big flags are still there, and each one's colour, joints and tilt. A flag is there or it is not,
    whole: A PAVING THAT STOPS ALONG A RULED LINE READS AS DRAWN (ARTPASS.md, the Lift Landing), so the court ends in
    steps of whole flags, more and more of them gone, a flag's thickness above the bare bed.

    ``X``, ``N`` plan arrays; ``keep`` a function (x, n) -> 0..1, asked AT EACH FLAG'S MIDDLE: the share of flags still
    lying there (1 by the shrine, falling to 0 toward the prow); ``size`` a flag's (length, depth) about, in rows of
    uneven depth turned ``turn`` degrees off east-west, no two the same length; ``worn`` (0..1) where feet go: the tones
    evened, the joints closed; ``tones`` how far one flag's tone may differ from the next (keep it small: a floor that
    must not draw the eye). Returns ``(colour (..., 3), groove (...), rise (...), there (...))``: the flags' vertex colour
    (for 'paving' with uv.x 0), 0..1 how deep in a joint a point is (the joints are GRIT, a tone under the flag, not
    black), how far a flag's top stands over the court's level, and 1 where a flag lies, 0 where the bed is bare. The
    scene lays the bare bed's colour and height where ``there`` is 0, a flag's thickness (12 to 16) lower."""
    X, N = np.asarray(X, float), np.asarray(N, float)
    th = math.radians(turn)

    def hsh(a):
        return np.modf(np.abs(np.sin(a) * 43758.5453))[0]
    u = X * math.cos(th) + N * math.sin(th)
    v = -X * math.sin(th) + N * math.cos(th)
    fv = v / size[1] + 0.2 * np.sin(v / size[1] * 2.3 + seed)
    row = np.floor(fv)
    wd = size[0] * (0.66 + 0.75 * hsh(row * 311.7 + seed))
    off = hsh(row * 127.1 + seed)
    fu = u / wd + off
    cl = np.floor(fu)
    dv = np.minimum(fv - row, row + 1 - fv) * size[1]
    du = np.minimum(fu - cl, cl + 1 - fu) * wd
    sid = row * 78.233 + cl * 12.9898 + seed
    h1, h2, h3, h4 = hsh(sid), hsh(sid * 1.31 + 4.7), hsh(sid * 0.73 + 9.1), hsh(sid * 2.17 + 1.3)
    uc, vc = (cl + 0.5 - off) * wd, (row + 0.5) * size[1]         # the flag's middle (the rows' unevenness left out: near enough)
    xc, nc = uc * math.cos(th) - vc * math.sin(th), uc * math.sin(th) + vc * math.cos(th)
    there = (h1 < np.clip(np.asarray(keep(xc, nc), float), 0, 1)).astype(float)
    wr = np.zeros(X.shape) if worn is None else np.clip(worn, 0, 1)
    d = np.minimum(du, dv)
    g = np.clip(1 - d / (7.0 + 5.0 * h3), 0, 1)
    g = np.maximum(g, np.clip(1 - np.hypot(du, dv) / (18.0 + 30.0 * h4), 0, 1))         # the corners knocked off
    g = g * (1 - 0.6 * wr)
    lu, lv = fu - cl - 0.5, fv - row - 0.5
    rise = ((h2 - 0.5) * 9.0 + lu * (h3 - 0.5) * 10.0 + lv * (h4 - 0.5) * 10.0) * (1 - 0.6 * wr)
    m = B.fbm(X / 520.0 + seed, N / 520.0 + 2, 3, seed)[..., None]
    c = lerp(B.hexc("#c7c0b1"), B.hexc("#b9b1a3"), m)
    c = c * (1.0 - tones / 2 + tones * h2 * (1 - 0.6 * wr))[..., None]
    c = c * (0.96 + 0.08 * B.fbm(X / 85.0, N / 85.0 + seed, 2, seed + 4))[..., None]
    c = c * (1 - 0.06 * np.clip(1 - d / 46.0, 0, 1))[..., None]
    c = c * (1 + 0.06 * wr)[..., None]
    c = lerp(c, col("rock_crack") * 1.9, (0.36 * g)[..., None])   # grit in the joints: a tone under the flag
    return c, g, rise, there


# --------------------------------------------------------------------------- THE WATCH STEPS' KIT (additions only)
def signal_mirror(mb, rng, foot, *, height=760.0, aim=(-0.55, -0.83), tilt=10.0, size=(250.0, 310.0), pennant=(250.0, 70.0), staff=110.0, pennant_at=None, stream=(0.985, 0.17),
                  red=1.0, glint=0.6, band=True, staff_side=0.0, glow=False, grey=0.0, piece=0):
    """THE CAMP'S SIGNAL MIRROR ON ITS POST (the Watch Steps' brief, item 5: an iron frame, a tilting handle, a red
    pennant on the post; the glass shows and catches the sun). A post of bare ship's timber standing at ``foot``
    (x, n, up), ``height`` tall, its foot whitewashed (``band``); on it an iron yoke carrying a rectangular glass
    ``size`` (wide, tall) in an iron frame, facing the plan direction ``aim`` and tilted ``tilt`` degrees up; a lever
    with a wooden grip behind its east trunnion; a short staff behind the head with a SMALL swallowtail pennant
    (``pennant``: length, hoist; ``staff``: how far its head stands over the glass; or ``pennant_at``: no staff, the
    pennant tied to the post itself that far above its foot) streaming along ``stream`` (a plan direction: the wind's, turned a little so the cloth
    is not edge-on to the sun), in ALX_RED times ``red`` (measure it after the grade: ARTPASS.md). ``glow`` True puts
    the cloth in 'pane' (it emits its colour: the wind blows the way the light travels, so a lit pennant is edge-on to
    the sun and comes out of the grade near black) and ``grey`` mixes the red that far toward its own grey first (the
    grade scales saturation hard). ``staff_side``: the staff stands that far along the head's width from its middle
    (beside the glass, not behind it). ``glint`` the strength
    of a small bright spot on the glass (0 = none). It stands in front of floor: give it a ``piece``.
    The Watch Steps. Returns {'centre': the glass's middle, 'top': the staff's head, 'normal'}."""
    foot = np.asarray(foot, float)
    a = unit(np.array([aim[0], aim[1], 0.0]))
    mu = np.cross(UP, a)
    t = math.radians(tilt)
    mn = a * math.cos(t) + UP * math.sin(t)
    mv = np.cross(mn, mu)
    w, h = size
    wood, iron_m = mb("wood", piece), mb("metal", piece)
    iron = B.pick(rng, IRON, 1, 0.05)[0]
    top = foot + UP * height
    B.tube(wood, [foot - UP * 30, foot + UP * height * 0.5, top], [27, 24, 20], B.pick(rng, SHIP_TIMBER, 1, 0.05)[0], sides=8, rng=rng)
    if band:
        whitewash_band(mb, rng, foot, 26.0, 140.0, piece=piece)
    B.lathe(iron_m, [(24, 0), (24, 26), (10, 34)], tuple(top - UP * 20), iron, segs=8)
    mc = top + UP * (h / 2 + 46.0)
    yk = w / 2 + 24.0
    B.tube(iron_m, [mc - mu * yk - UP * (h / 2 + 26), mc + mu * yk - UP * (h / 2 + 26)], 9.0, iron, sides=6)
    B.tube(iron_m, [top, mc - UP * (h / 2 + 26)], 10.0, iron, sides=6)
    for s in (-1, 1):
        B.tube(iron_m, [mc + mu * s * yk - UP * (h / 2 + 26), mc + mu * s * yk + UP * 14], 8.0, iron, sides=6)
        B.tube(iron_m, [mc + mu * s * (w / 2 - 4), mc + mu * s * (yk + 12)], 7.0, iron * 1.1, sides=6)
    R = np.stack([mu, mn, mv], -1)
    A.box(iron_m, mc - mn * 6, (w + 22, 18, h + 22), iron * 1.05, R=R)
    # the glass: it shows the sky (blue at its top, pale toward its foot), a band of the sun's own light across it
    gu, gv = np.linspace(-1.0, 1.0, 7), np.linspace(-1.0, 1.0, 9)
    GV = np.array([[mc + mn * 4.5 + mu * u_ * (w / 2 - 6) + mv * v_ * (h / 2 - 6) for u_ in gu] for v_ in gv])
    tt = (((gv[:, None] + 1) / 2) ** 0.8 * np.ones((1, len(gu))))[..., None]
    GC = B.hexc("#e4ebf1")[None, None, :] * (1 - tt) + B.hexc("#86a9d2")[None, None, :] * tt
    band = np.exp(-((gv[:, None] * 0.8 + gu[None, :] * 0.6 - 0.25) / 0.22) ** 2)[..., None]
    GC = GC * (1 - 0.7 * band) + B.hexc("#f4f6f4")[None, None, :] * 0.7 * band
    for fl in (False, True):
        quad_grid(mb("glass", piece), GV, GC, smooth_=False, flip=fl)
    if glint > 0:
        B.blobs(mb("flame", piece), [mc + mn * 12 + mv * h * 0.2 - mu * w * 0.16], (22, 22, 22), B.hexc("#fff6e0") * glint, rng, lump=0.05, rings=5, segs=8)
    # the tilting handle: a lever from the east trunnion, back and down, a wooden grip on its end
    p0 = mc + mu * (yk + 10)
    p1 = p0 - mn * 110 - UP * 170
    B.tube(iron_m, [p0, p0 - mn * 30 - UP * 20, p1], 6.0, iron, sides=5)
    B.tube(wood, [p1, p1 - mn * 20 - UP * 44], 10.0, B.pick(rng, HAND_WORN, 1, 0.05)[0], sides=6, rng=rng)
    # the pennant, on a light staff lashed behind the head
    length, hoist = pennant
    wv = unit(np.array([stream[0], stream[1], 0.0]))
    if pennant_at is None and staff_side:                        # the staff lashed to the yoke's arm, ``staff_side`` along the head's width from its middle
        st0, st1 = mc + mu * staff_side - UP * (h / 2 + 26), mc + mu * staff_side + UP * (h / 2 + staff)
        B.tube(wood, [st0, st1], [9, 6], B.pick(rng, SPAR, 1, 0.05)[0], sides=6, rng=rng)
    elif pennant_at is None:
        st0, st1 = top - mn * 34 - UP * 60, top - mn * 34 + UP * (h + staff)
        B.tube(wood, [st0, st1], [9, 6], B.pick(rng, SPAR, 1, 0.05)[0], sides=6, rng=rng)
    else:                                                        # tied to the post itself, ``pennant_at`` above its foot (no staff)
        st1 = foot + UP * (pennant_at + hoist * 0.5 + 8) + wv * 24.0
        for dz in (4.0, hoist + 4.0):
            B.tube(mb("rope", piece), _ring_pts(foot + UP * (pennant_at + dz), UP, 26.0, 11), 2.6, B.pick(rng, TAR, 1, 0.05)[0], sides=4, cap=False, rng=rng)
    side = np.cross(UP, wv)
    n_ = 13
    s = np.linspace(0, 1, n_)
    ph = rng.uniform(0, 6)
    ctr = (st1 - UP * (hoist * 0.5 + 8) + wv * (length * s)[:, None] - UP * (0.14 * length * s ** 1.6)[:, None]
           + UP * (length * 0.035 * np.sin(s * 9 + ph) * s)[:, None] + side * (length * 0.05 * np.sin(s * 7 + ph + 1.3) * s)[:, None])
    hh = hoist * 0.5 * (1 - 0.45 * s)
    fork = np.clip((s - 0.6) / 0.4, 0, 1)
    base = B.hexc(ALX_RED)
    base = lerp(base, np.full(3, float(base @ np.array([0.2126, 0.7152, 0.0722]))), grey) * red
    cols = base[None, :] * (0.93 + 0.1 * np.cos(s * 9 + ph))[:, None]
    for sg in (1.0, -1.0):
        V = np.stack([ctr + UP * (sg * hh * 0.62 * fork)[:, None], ctr + UP * (sg * hh * (1 - 0.35 * fork))[:, None]], 1)
        quad_grid(mb("pane" if glow else "cloth", piece), V, np.repeat(cols[:, None, :], 2, axis=1))
    return {"centre": mc, "top": st1, "normal": mn}


def horn_on_peg(mb, rng, at, out, *, length=210.0, piece=0):
    """A sentry's horn hung on a peg in a wall (the Watch Steps' windbreak): a peg at ``at`` (x, n, up) standing out
    along the plan direction ``out``, a cord over it, the horn hanging under: a curved cone, pale, its mouth bound in
    brass and its tip dark. ``length`` along its curve."""
    at = np.asarray(at, float)
    o = unit(np.array([out[0], out[1], 0.0]))
    along = np.cross(UP, o)
    B.tube(mb("wood", piece), [at - o * 10, at + o * 34 + UP * 5], 6.0, B.pick(rng, POLE, 1, 0.05)[0] * 0.8, sides=5, rng=rng)
    c0 = at + o * 26
    th = np.linspace(-0.95, 0.95, 9)
    r_ = length / 1.9
    pts = c0 - UP * 46 + along[None, :] * (np.sin(th) * r_)[:, None] - UP * ((1 - np.cos(th)) * -r_ * 0.0 + (np.cos(th)) * r_ - r_ * math.cos(0.95))[:, None]
    rad = np.linspace(26.0, 5.0, 9)
    B.tube(mb("wood", piece), pts, list(rad), B.hexc("#d3c7a8"), sides=7, rng=rng)
    B.tube(mb("metal", piece), [pts[0], pts[0] + (pts[1] - pts[0]) * 0.25], 28.0, B.pick(rng, BRASS, 1, 0.05)[0], sides=7)
    B.tube(mb("wood", piece), [pts[-2], pts[-1]], [8.0, 4.0], B.hexc("#4a4038"), sides=5)
    tar = B.pick(rng, TAR, 1, 0.05)[0]
    for q in (pts[1], pts[-3]):
        B.tube(mb("rope", piece), [c0 + UP * 5, q], 2.4, tar, sides=4, cap=False, rng=rng)
    return pts

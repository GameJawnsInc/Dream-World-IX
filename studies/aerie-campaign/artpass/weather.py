"""Weather on the rooms' stone, wood and metal: what rain, wind, hands and years leave on a clean render.

    import weather
    MATS = K.materials()
    ...                                    # the room's own changes to MATS
    weather.age(MATS)                           # last, just before the batches are built
    weather.age(MATS, moss=0.0, lichen=0.4)     # an inside room: no moss, little lichen

The kit's materials are a vertex colour times one or two soft noises. On a large face that is one even tone, and the old
finish made up for it by stretching the picture until the noise showed (README, *The finish and the weather*). This adds
what a real surface has, on the materials the kit made, without touching the kit:

    dirt      the hollows darker and browner: joints, corners, the foot of a wall (Cycles' ambient occlusion node)
    wear      the edges paler, broken by noise: a step's nose, a block's arris (the same node from the inside)
    round     the edge itself catches the light as if it were broken off, a few units wide (the bevel node)
    hue       the stone wanders between a warm and a cool grey over some metres
    stains    dark runs down steep faces, in some places and not in others
    cracks    a few branching cracks, in patches, thin
    lichen    grey-green and ochre crusts, mostly where the rain lies
    moss      green in the hollows of ground and ledges
    speck     fine pits and grains

Importing it also has the floors laid on a finer grid (``kit.FINER``) and redraws the plants and the loose stones (growth.py),
so import it before the scene is built.

Every amount is 0..1 and each material has its own set (``AGE``); a keyword of ``age`` scales that amount for the whole
room. Everything is in world space and depends on nothing random, so two renders of a room agree and the lamps-on and
lamps-out renders carry the same marks.
"""
import sys
import time

import kit as K

B = K.B
BEGAN = time.time()


def _asked(name, default):
    """A switch given after the scene's ``--``: every room takes ``--weather 0`` (none of this) up to 1 without listing it."""
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    return float(a[a.index("--" + name) + 1]) if "--" + name in a else default


ON = _asked("weather", 1.0) > 0
import growth  # noqa: E402  -- (its ``along`` and ``scatter`` put plants where a room is bare)

if ON:
    growth.install(K)                          # the pines' needles, the cushion plants and the loose stones, redrawn (growth.py)
    K.FINER = _asked("finer", 3.0)                           # and the floors' joints are drawn as lines, not as rows of dashes (kit.plan_floor)

STONE = dict(dirt=0.8, wear=0.5, round=3.0, hue=0.7, stains=0.7, cracks=0.6, lichen=0.6, moss=0.5, speck=0.7)
AGE = {
    "rock": dict(STONE, dirt=0.9, wear=0.55, round=0.0, stains=0.9, cracks=0.8, moss=0.55),
    "rock_far": dict(dirt=0.5, wear=0.2, round=0.0, hue=0.5, stains=0.5, cracks=0.0, lichen=0.0, moss=0.0, speck=0.0),
    "dressed": dict(STONE, stains=0.55, lichen=0.45),
    "stone": dict(STONE),
    "paving": dict(STONE, dirt=0.75, round=0.0, stains=0.0, cracks=0.55, lichen=0.35, moss=0.6),
    "wetstone": dict(STONE, stains=0.3, lichen=0.1, moss=0.35),
    "whitewash": dict(dirt=0.7, wear=0.0, round=3.0, hue=0.25, stains=0.35, cracks=0.2, lichen=0.12, moss=0.2, speck=0.4),
    "earth": dict(dirt=0.6, wear=0.0, round=0.0, hue=0.5, stains=0.0, cracks=0.0, lichen=0.0, moss=0.25, speck=0.8),
    "wood": dict(dirt=0.9, wear=0.6, round=2.0, hue=0.35, stains=0.25, cracks=0.0, lichen=0.12, moss=0.1, speck=0.2),
    "paint": dict(dirt=0.9, wear=0.7, round=2.0, hue=0.3, stains=0.4, cracks=0.0, lichen=0.05, moss=0.0, speck=0.2),
    "bark": dict(dirt=0.7, wear=0.0, round=0.0, hue=0.3, stains=0.0, cracks=0.0, lichen=0.4, moss=0.2, speck=0.0),
    "tile": dict(dirt=0.9, wear=0.6, round=1.5, hue=0.5, stains=0.35, cracks=0.0, lichen=0.35, moss=0.25, speck=0.3),
    "bronze": dict(dirt=0.8, wear=0.55, round=1.5, hue=0.5, stains=0.6, cracks=0.0, lichen=0.0, moss=0.0, speck=0.4),
    "metal": dict(dirt=0.8, wear=0.5, round=1.5, hue=0.2, stains=0.3, cracks=0.0, lichen=0.0, moss=0.0, speck=0.2),
    "clay": dict(dirt=0.7, wear=0.3, round=0.0, hue=0.4, stains=0.35, cracks=0.0, lichen=0.1, moss=0.0, speck=0.4),
}


class _Net:
    """The few shader nodes this file strings together, by name."""

    def __init__(self, mat):
        self.nt = mat.node_tree
        self.L = self.nt.links.new
        self.geo = self.node("ShaderNodeNewGeometry")
        self.pos = self.geo.outputs["Position"]
        sep = self.node("ShaderNodeSeparateXYZ")
        self.L(self.geo.outputs["Normal"], sep.inputs["Vector"])
        self.up = sep.outputs["Z"]
        self._flat = None

    def node(self, kind, **props):
        return B._n(self.nt, kind, **props)

    def noise(self, scale, detail=3.0, rough=0.55, stretch=None, shift=(0.0, 0.0, 0.0), distort=0.0):
        src = self.pos
        if stretch is not None or any(shift):
            mp = self.node("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = stretch or (1.0, 1.0, 1.0)
            mp.inputs["Location"].default_value = shift
            self.L(src, mp.inputs["Vector"])
            src = mp.outputs["Vector"]
        n = self.node("ShaderNodeTexNoise")
        B._inp(n, "Scale", scale); B._inp(n, "Detail", detail); B._inp(n, "Roughness", rough); B._inp(n, "Distortion", distort)
        self.L(src, n.inputs["Vector"])
        return n.outputs[0]

    def ramp(self, src, a, b, c=0.0, d=1.0, smooth=True):
        r = self.node("ShaderNodeMapRange")
        if smooth:
            r.interpolation_type = "SMOOTHSTEP"
        B._inp(r, "From Min", a); B._inp(r, "From Max", b); B._inp(r, "To Min", c); B._inp(r, "To Max", d)
        self.L(src, r.inputs["Value"])
        return r.outputs["Result"]

    def math(self, op, a, b):
        n = self.node("ShaderNodeMath", operation=op)
        for i, v in enumerate((a, b)):
            if hasattr(v, "is_linked"):
                self.L(v, n.inputs[i])
            else:
                n.inputs[i].default_value = float(v)
        return n.outputs["Value"]

    def mul(self, *vs):
        out = vs[0]
        for v in vs[1:]:
            out = self.math("MULTIPLY", out, v)
        return out

    def flat(self):
        """1 on ground and ledges, 0 on walls."""
        if self._flat is None:
            self._flat = self.ramp(self.up, 0.35, 0.8)
        return self._flat

    def ao(self, reach, inside=False, samples=1):
        """How shut in a point is (0 open .. 1 shut), looking ``reach`` world units round it. ``inside`` looks into the
        body instead: there an edge or a corner is what stands out. (One ray a sample: the picture's own samples average
        them.)"""
        n = self.node("ShaderNodeAmbientOcclusion")
        n.samples, n.inside, n.only_local = samples, inside, inside
        n.inputs["Distance"].default_value = reach / 100.0
        return self.math("SUBTRACT", 1.0, n.outputs["AO"])

    def tint(self, colour, fac, by):
        """``colour`` times the tint ``by``, as far as ``fac`` says."""
        n = self.node("ShaderNodeVectorMath", operation="MULTIPLY")
        self.L(colour, n.inputs[0])
        n.inputs[1].default_value = tuple(float(v) for v in by)
        return B._mixcol(self.nt, fac, colour, n.outputs["Vector"])

    def toward(self, colour, fac, to):
        return B._mixcol(self.nt, fac, colour, tuple(float(v) for v in to))


def _age(mat, *, dirt=0.0, wear=0.0, round=0.0, hue=0.0, stains=0.0, cracks=0.0, lichen=0.0, moss=0.0, speck=0.0, warm=None):
    nt = mat.node_tree
    bs = [n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"]
    if not bs:
        return False
    b = bs[0]
    sock = b.inputs["Base Color"]
    if not sock.is_linked:
        return False
    N = _Net(mat)
    c = sock.links[0].from_socket
    near = N.ao(55.0) if moss > 0 or dirt > 0 else None
    height = None                                             # what the marks do to the relief
    if hue > 0:
        w = N.noise(0.42, 4.0, 0.6, shift=(3.7, 1.9, 5.3))
        c = N.tint(c, N.ramp(w, 0.44, 0.7, 0.0, hue), (1.03, 0.985, 0.885))
        c = N.tint(c, N.ramp(w, 0.54, 0.3, 0.0, hue), (0.93, 0.965, 1.0))
        c = N.tint(c, N.ramp(N.noise(1.35, 5.0, 0.62, shift=(9.1, 4.4, 0.0)), 0.36, 0.68, 0.0, 0.8 * hue), (0.84, 0.84, 0.85))
    if speck > 0:
        c = N.tint(c, N.ramp(N.noise(17.0, 3.0, 0.6), 0.55, 0.74, 0.0, 0.6 * speck), (0.62, 0.61, 0.62))
        c = N.tint(c, N.ramp(N.noise(26.0, 2.0, 0.5, shift=(2.0, 7.0, 1.0)), 0.6, 0.78, 0.0, 0.6 * speck), (1.22, 1.21, 1.18))
    if stains > 0:
        where = N.ramp(N.noise(0.33, 2.0, 0.5, shift=(11.0, 0.7, 3.0)), 0.42, 0.62)
        run = N.ramp(N.noise(1.0, 4.0, 0.62, stretch=(2.1, 2.1, 0.13), shift=(1.3, 8.8, 0.0)), 0.48, 0.7)
        steep = N.math("SUBTRACT", 1.0, N.flat())
        c = N.tint(c, N.mul(where, run, steep, stains), (0.52, 0.51, 0.53))
        pale = N.ramp(N.noise(1.0, 3.0, 0.6, stretch=(3.4, 3.4, 0.11), shift=(6.1, 2.2, 0.0)), 0.6, 0.74)
        c = N.tint(c, N.mul(pale, steep, 0.5 * stains), (1.18, 1.17, 1.15))
    if cracks > 0:
        warp = N.node("ShaderNodeTexNoise")
        B._inp(warp, "Scale", 1.25); B._inp(warp, "Detail", 2.2)
        N.L(N.pos, warp.inputs["Vector"])
        wv = N.node("ShaderNodeVectorMath", operation="SCALE")
        N.L(warp.outputs[1], wv.inputs[0]); wv.inputs["Scale"].default_value = 0.42
        wp = N.node("ShaderNodeVectorMath", operation="ADD")
        N.L(N.pos, wp.inputs[0]); N.L(wv.outputs["Vector"], wp.inputs[1])
        vo = N.node("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
        B._inp(vo, "Scale", 0.62); B._inp(vo, "Randomness", 1.0)
        N.L(wp.outputs["Vector"], vo.inputs["Vector"])
        patch = N.ramp(N.noise(0.5, 2.0, 0.5, shift=(0.0, 13.0, 2.0)), 0.5, 0.6)
        fine = N.ramp(N.noise(3.1, 3.0, 0.6, shift=(14.0, 1.0, 6.0)), 0.3, 0.62, 0.35, 1.0)     # it opens and closes along its length
        line = N.mul(N.ramp(vo.outputs["Distance"], 0.012, 0.002), patch, fine)
        c = N.tint(c, N.mul(line, cracks), (0.34, 0.33, 0.36))
        height = N.mul(line, -0.5 * cracks)
    if lichen > 0:
        place = N.ramp(N.noise(0.7, 2.0, 0.5, shift=(21.0, 5.0, 7.0)), 0.5, 0.66)
        crust = N.ramp(N.noise(4.6, 8.0, 0.72, shift=(1.0, 2.0, 3.0)), 0.53, 0.6)
        c = N.toward(c, N.mul(place, crust, 0.5 * lichen), B.hexc(K.LICHEN_GREY) * 0.86)
        place2 = N.ramp(N.noise(0.9, 2.0, 0.5, shift=(4.0, 25.0, 9.0)), 0.57, 0.68)
        crust2 = N.ramp(N.noise(6.4, 8.0, 0.74, shift=(8.0, 3.0, 5.0)), 0.55, 0.62)
        c = N.toward(c, N.mul(place2, crust2, 0.55 * lichen), B.hexc(K.LICHEN_OCHRE) * 0.95)
    if moss > 0:
        shut = N.ramp(near, 0.18, 0.6)
        damp = N.ramp(N.noise(1.1, 6.0, 0.68, shift=(5.0, 17.0, 1.0)), 0.44, 0.62)
        c = N.toward(c, N.mul(shut, damp, N.ramp(N.up, 0.0, 0.6, 0.25, 1.0), 0.62 * moss), B.hexc("#6d7448") * 0.9)
    if dirt > 0:
        c = N.tint(c, N.mul(N.ramp(near, 0.1, 0.85), 0.75 * dirt), (0.36, 0.33, 0.32))
        c = N.tint(c, N.mul(N.ramp(N.ao(260.0), 0.15, 0.95), 0.5 * dirt), (0.55, 0.53, 0.55))
    if wear > 0:
        edge = N.mul(N.ramp(N.ao(9.0, inside=True), 0.45, 0.8), N.ramp(N.noise(5.2, 5.0, 0.66, shift=(3.0, 3.0, 9.0)), 0.36, 0.58))
        c = N.tint(c, N.mul(edge, wear), (1.34, 1.32, 1.27))
    # what the camera sees is the aged surface; what the light meets on its way round is the plain one. The looking about that
    # dirt, wear and round edges need is traced rays, and on every bounce it made a render eight times as long for nothing
    # anybody could see (a mix whose factor is 0 or 1 is not worked out on its other side)
    aged = N.node("ShaderNodeBsdfPrincipled")
    for i in b.inputs:
        if i.name in aged.inputs and not i.is_linked and i.name not in ("Base Color", "Normal"):
            try:
                aged.inputs[i.name].default_value = i.default_value
            except (AttributeError, TypeError):
                pass
        elif i.is_linked and i.name not in ("Base Color", "Normal"):
            N.L(i.links[0].from_socket, aged.inputs[i.name])
    N.L(c, aged.inputs["Base Color"])
    nrm = b.inputs["Normal"]
    normal = nrm.links[0].from_socket if nrm.is_linked else None
    if round > 0:
        bv = N.node("ShaderNodeBevel")
        bv.samples = 2
        bv.inputs["Radius"].default_value = round / 100.0
        old = nrm.links[0].from_node if nrm.is_linked else None
        if old is not None and old.type == "BUMP" and not old.inputs["Normal"].is_linked:
            bp = N.node("ShaderNodeBump")
            B._inp(bp, "Strength", old.inputs["Strength"].default_value); B._inp(bp, "Distance", old.inputs["Distance"].default_value)
            N.L(old.inputs["Height"].links[0].from_socket, bp.inputs["Height"])
            N.L(bv.outputs["Normal"], bp.inputs["Normal"])
            normal = bp.outputs["Normal"]
        elif old is None:
            normal = bv.outputs["Normal"]
    if height is not None:
        bp = N.node("ShaderNodeBump")
        B._inp(bp, "Strength", 0.7); B._inp(bp, "Distance", 0.05)
        N.L(height, bp.inputs["Height"])
        if normal is not None:
            N.L(normal, bp.inputs["Normal"])
        normal = bp.outputs["Normal"]
    if normal is not None:
        N.L(normal, aged.inputs["Normal"])
    seen = N.node("ShaderNodeLightPath").outputs["Is Camera Ray"]
    to = [l.to_socket for l in b.outputs["BSDF"].links]
    mx = N.node("ShaderNodeMixShader")
    N.L(seen, mx.inputs[0]); N.L(b.outputs["BSDF"], mx.inputs[1]); N.L(aged.outputs["BSDF"], mx.inputs[2])
    for t in to:
        N.L(mx.outputs["Shader"], t)
    return True


def _quiet(mat, by, lo=0.3, hi=1.6):
    """The marks a kit material multiplies its colour with (its map ranges round 1), ``by`` as strong. The old finish needed
    them loud; in this one the wood's grain was frayed rope and the broom's arcs on swept earth were corduroy, each sweep's
    edge a line across the yard."""
    for n in mat.node_tree.nodes:
        if n.type != "MAP_RANGE":
            continue
        a, b = n.inputs["To Min"], n.inputs["To Max"]
        if lo <= a.default_value <= hi and lo <= b.default_value <= hi:
            a.default_value, b.default_value = 1 + (a.default_value - 1) * by, 1 + (b.default_value - 1) * by


def _window():
    """``--window x0,y0,x1,y1`` (shares of the picture, from its top left): only that much is rendered, the rest stays black.
    For a room's twins (final.py): without its flags, with its doors half open, the picture differs in one small place."""
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--window" in a:
        import bpy
        x0, y0, x1, y1 = (float(v) for v in a[a.index("--window") + 1].split(","))
        r = bpy.context.scene.render
        r.use_border, r.use_crop_to_border = True, False
        r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = x0, x1, 1.0 - y1, 1.0 - y0


def age(MATS, only=None, grain=0.8, arcs=0.3, **scale):
    """Weather every material of ``MATS`` this file knows. A keyword scales that amount for the room (``moss=0`` none,
    ``lichen=1.5`` half as much again); ``only`` names the materials to do, all of ``AGE`` otherwise. ``grain`` how strong the
    wood's own grain stays, ``arcs`` the marks of the broom on swept earth."""
    _window()
    all_ = _asked("weather", 1.0)
    if all_ <= 0:
        return MATS
    done = []
    for name, by in (("wood", grain), ("earth", arcs)):
        if name in MATS and (only is None or name in only):
            _quiet(MATS[name], by)
    for name, spec in AGE.items():
        if name not in MATS or (only is not None and name not in only):
            continue
        s = {k: v * float(scale.get(k, 1.0)) * all_ for k, v in spec.items()}
        if _age(MATS[name], **s):
            done.append(name)
    print(f"weathered: {', '.join(done)} (the scene took {time.time() - BEGAN:.0f} s to build)")
    return MATS

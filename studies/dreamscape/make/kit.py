"""The workshop: numpy arrays in, Cycles pictures out. Points are the field's world units (x east, y up, z north).

    st = Stage("plate")                 a clean scene with the field's own camera
    st.mesh / grid / tube / lathe       geometry from arrays; ``mat`` is a material made by one of the makers below
    st.sun / st.area / st.point         lights
    st.render(tag, spp, scale)          -> out/<name>_<tag>.npz (rgb linear, alpha)
    st.where(tag, scale)                -> out/<name>_<tag>_pos.npz: which world point, and which object, each pixel shows
"""
from __future__ import annotations

import math
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

import layout as L
import warnings
warnings.filterwarnings("ignore", category=DeprecationWarning)

U = 0.01                                                      # Blender units a world unit


def to_bl(P):
    P = np.asarray(P, np.float64)
    return np.stack([P[..., 0] * U, P[..., 2] * U, P[..., 1] * U], -1)


# ---------------------------------------------------------------- pictures as textures
def image(name, rgb, srgb=True, alpha=None):
    """A numpy picture (rows from the top, 0..1) as a Blender image."""
    a = np.asarray(rgb, np.float32)
    if a.ndim == 2:
        a = np.repeat(a[..., None], 3, -1)
    h, w = a.shape[:2]
    img = bpy.data.images.new(name, w, h, alpha=alpha is not None, float_buffer=False)
    img.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
    buf = np.ones((h, w, 4), np.float32)
    buf[..., :3] = a[::-1, :, :3]
    if alpha is not None:
        buf[..., 3] = np.asarray(alpha, np.float32)[::-1]
        img.alpha_mode = "CHANNEL_PACKED"
    img.pixels.foreach_set(buf.ravel())
    img.pack()
    return img


# ---------------------------------------------------------------- materials
class Nodes:
    def __init__(self, name):
        self.m = bpy.data.materials.new(name)
        self.m.use_nodes = True
        self.t = self.m.node_tree
        self.b = self.t.nodes["Principled BSDF"]
        self.out = self.t.nodes["Material Output"]

    def add(self, kind, **props):
        n = self.t.nodes.new("ShaderNode" + kind)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def link(self, a, b):
        self.t.links.new(a, b)

    def set(self, **kw):
        for k, v in kw.items():
            self.b.inputs[k.replace("_", " ")].default_value = v
        return self


def rgba(c):
    """sRGB triple -> linear rgba for a socket."""
    import colour
    r = colour.to_linear(np.asarray(c, np.float32)[:3])
    return (float(r[0]), float(r[1]), float(r[2]), 1.0)


def cloth(name, color=None, img=None, bump=None, weave=0.25, scale=38.0, rough=0.88, sheen=0.35, tint=None, mottling=0.10,
          clip=False, translucent=0.0):
    """Woven cloth: a colour or a picture, a fine weave, a soft fuzz that catches the light at the edges."""
    n = Nodes(name)
    n.set(Roughness=rough, Sheen_Weight=sheen, Sheen_Roughness=0.5, Specular_IOR_Level=0.18)
    if tint is not None:
        n.set(Sheen_Tint=rgba(tint))
    tc = n.add("TexCoord")
    if img is not None:
        t = n.add("TexImage", image=img, interpolation="Cubic", extension="EXTEND")
        n.link(tc.outputs["UV"], t.inputs["Vector"])
        col = t.outputs["Color"]
        if clip:
            n.link(t.outputs["Alpha"], n.b.inputs["Alpha"])
    else:
        r = n.add("RGB")
        r.outputs[0].default_value = rgba(color)
        col = r.outputs[0]
    if mottling:
        no = n.add("TexNoise", noise_dimensions="3D")
        no.inputs["Scale"].default_value = 0.35
        no.inputs["Detail"].default_value = 5.0
        mp = n.add("MapRange")
        mp.inputs["From Min"].default_value, mp.inputs["From Max"].default_value = 0.3, 0.7
        mp.inputs["To Min"].default_value, mp.inputs["To Max"].default_value = 1 - mottling, 1 + mottling
        n.link(tc.outputs["Object"], no.inputs["Vector"])
        n.link(no.outputs["Fac"], mp.inputs["Value"])
        mx = n.add("VectorMath", operation="SCALE")
        n.link(col, mx.inputs[0])
        n.link(mp.outputs["Result"], mx.inputs["Scale"])
        col = mx.outputs[0]
    n.link(col, n.b.inputs["Base Color"])
    w = n.add("TexNoise", noise_dimensions="3D")
    w.inputs["Scale"].default_value = scale
    w.inputs["Detail"].default_value = 3.0
    n.link(tc.outputs["Object"], w.inputs["Vector"])
    bp = n.add("Bump")
    bp.inputs["Strength"].default_value = weave
    bp.inputs["Distance"].default_value = 0.02
    n.link(w.outputs["Fac"], bp.inputs["Height"])
    if bump is not None:
        t2 = n.add("TexImage", image=bump, interpolation="Cubic", extension="EXTEND")
        n.link(tc.outputs["UV"], t2.inputs["Vector"])
        b2 = n.add("Bump")
        b2.inputs["Strength"].default_value = 0.8
        b2.inputs["Distance"].default_value = 0.09
        n.link(t2.outputs["Color"], b2.inputs["Height"])
        n.link(b2.outputs["Normal"], bp.inputs["Normal"])
    n.link(bp.outputs["Normal"], n.b.inputs["Normal"])
    if translucent:
        n.set(Transmission_Weight=0.0)
        tr = n.add("BsdfTranslucent")
        n.link(col, tr.inputs["Color"])
        mix = n.add("MixShader")
        mix.inputs[0].default_value = translucent
        n.link(n.b.outputs[0], mix.inputs[1])
        n.link(tr.outputs[0], mix.inputs[2])
        n.link(mix.outputs[0], n.out.inputs["Surface"])
    return n.m


def metal(name, color, rough=0.28, scratch=0.15, dark=0.55):
    """Brass, silver, steel: worn, with darker colour in the hollows."""
    n = Nodes(name)
    n.set(Metallic=1.0, Roughness=rough)
    tc = n.add("TexCoord")
    no = n.add("TexNoise", noise_dimensions="3D")
    no.inputs["Scale"].default_value = 1.6
    no.inputs["Detail"].default_value = 6.0
    n.link(tc.outputs["Object"], no.inputs["Vector"])
    cr = n.add("ValToRGB")
    e = cr.color_ramp.elements
    c = np.asarray(color, float)
    e[0].position, e[1].position = 0.32, 0.62
    e[0].color, e[1].color = rgba(c * (dark + 1) / 2), rgba(c)
    n.link(no.outputs["Fac"], cr.inputs["Fac"])
    n.link(cr.outputs["Color"], n.b.inputs["Base Color"])
    mp = n.add("MapRange")
    mp.inputs["To Min"].default_value, mp.inputs["To Max"].default_value = rough + scratch, max(0.05, rough - scratch * 0.5)
    n.link(no.outputs["Fac"], mp.inputs["Value"])
    n.link(mp.outputs["Result"], n.b.inputs["Roughness"])
    return n.m


def plain(name, color, rough=0.6, emit=0.0, spec=0.3, coat=0.0, alpha=1.0, sss=0.0, film=0.0):
    n = Nodes(name)
    n.set(Base_Color=rgba(color), Roughness=rough, Specular_IOR_Level=spec, Coat_Weight=coat, Alpha=alpha)
    if emit:
        n.set(Emission_Color=rgba(color), Emission_Strength=emit)
    if sss:
        n.set(Subsurface_Weight=sss, Subsurface_Scale=0.4)
    if film:
        n.set(Thin_Film_Thickness=film)
    return n.m


def glow(name, color, strength):
    """Something that gives light and has no shading of its own."""
    n = Nodes(name)
    e = n.add("Emission")
    e.inputs["Color"].default_value = rgba(color)
    e.inputs["Strength"].default_value = strength
    n.link(e.outputs[0], n.out.inputs["Surface"])
    return n.m


def glass(name, color, rough=0.02, emit=0.0):
    n = Nodes(name)
    n.set(Base_Color=rgba(color), Roughness=rough, Transmission_Weight=1.0, IOR=1.45)
    if emit:
        n.set(Emission_Color=rgba(color), Emission_Strength=emit)
    return n.m


def wood(name, light, dark, scale=1.0, axis=0):
    n = Nodes(name)
    n.set(Roughness=0.62, Specular_IOR_Level=0.25)
    tc = n.add("TexCoord")
    mp = n.add("Mapping")
    sc = [0.5, 6.0, 6.0]
    mp.inputs["Scale"].default_value = [sc[(k - axis) % 3] * scale for k in range(3)]
    no = n.add("TexNoise", noise_dimensions="3D")
    no.inputs["Scale"].default_value = 1.1
    no.inputs["Detail"].default_value = 7.0
    no.inputs["Distortion"].default_value = 0.7
    n.link(tc.outputs["Object"], mp.inputs["Vector"])
    n.link(mp.outputs[0], no.inputs["Vector"])
    cr = n.add("ValToRGB")
    e = cr.color_ramp.elements
    e[0].position, e[1].position = 0.34, 0.66
    e[0].color, e[1].color = rgba(dark), rgba(light)
    n.link(no.outputs["Fac"], cr.inputs["Fac"])
    n.link(cr.outputs["Color"], n.b.inputs["Base Color"])
    bp = n.add("Bump")
    bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = 0.35, 0.05
    n.link(no.outputs["Fac"], bp.inputs["Height"])
    n.link(bp.outputs["Normal"], n.b.inputs["Normal"])
    return n.m


# ---------------------------------------------------------------- the scene
class Stage:
    def __init__(self, name):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.name = name
        self.sc = sc = bpy.context.scene
        sc.render.engine = "CYCLES"
        cy = sc.cycles
        cy.device = "CPU"
        cy.use_denoising = True
        cy.use_adaptive_sampling = True
        cy.adaptive_threshold = 0.012
        cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces, cy.transmission_bounces = 7, 3, 3, 6
        cy.transparent_max_bounces = 32
        cy.sample_clamp_indirect = 6.0
        cy.caustics_reflective = cy.caustics_refractive = False
        sc.render.film_transparent = True
        sc.render.threads_mode = "AUTO"
        sc.render.use_persistent_data = True
        w = bpy.data.worlds.new("w")
        sc.world = w
        w.use_nodes = True
        self.bg = w.node_tree.nodes["Background"]
        self.world = w
        self.box = None
        self.count = 0
        self.names = {}
        self.turn = None
        self.field_camera()

    # -------------------------------------------------------- cameras
    def field_camera(self):
        """The field's own camera, exactly: its picture is the canvas (checked against the kit's projection)."""
        loc, r, u, f = L.basis()
        cd = bpy.data.cameras.new("cam")
        ob = bpy.data.objects.new("cam", cd)
        self.sc.collection.objects.link(ob)
        ob.matrix_world = Matrix(((r[0], u[0], -f[0], loc[0]), (r[1], u[1], -f[1], loc[1]), (r[2], u[2], -f[2], loc[2]),
                                  (0, 0, 0, 1)))
        cd.sensor_fit = "HORIZONTAL"
        cd.sensor_width = 36.0
        cd.lens = 36.0 * L.PROJ / L.W
        cd.clip_start, cd.clip_end = 1.0, 2000.0
        self.cam, self.frame = ob, (L.W, L.H * 15.0 / 14.0)
        self.sc.camera = ob

    def flat_camera(self, x0, y0, x1, y1, pitch=10.0, per=None):
        """A far layer's camera: no perspective, a little from above; it shows canvas columns x0..x1 and rows y0..y1 of its
        layer. World x is 0 at the canvas's middle, y 0 at row 224; one game px is ``per`` world units."""
        per = per or L.PX
        cd = bpy.data.cameras.new("flat")
        ob = bpy.data.objects.new("flat", cd)
        self.sc.collection.objects.link(ob)
        cd.type = "ORTHO"
        cd.sensor_fit = "HORIZONTAL"
        cd.ortho_scale = (x1 - x0) * per * U
        p = math.radians(pitch)
        f = Vector((0, math.cos(p), -math.sin(p)))
        u = Vector((0, math.sin(p), math.cos(p)))
        r = Vector((1, 0, 0))
        mid = Vector((((x0 + x1) / 2 - L.W / 2) * per * U, 0, 0)) + u * (-((y0 + y1) / 2 - L.H / 2) * per * U)
        loc = mid - f * 400.0
        ob.matrix_world = Matrix(((r[0], u[0], -f[0], loc[0]), (r[1], u[1], -f[1], loc[1]), (r[2], u[2], -f[2], loc[2]),
                                  (0, 0, 0, 1)))
        cd.clip_start, cd.clip_end = 1.0, 2000.0
        self.cam, self.frame = ob, (x1 - x0, y1 - y0)
        self.sc.camera = ob

    # -------------------------------------------------------- geometry
    def mesh(self, name, P, F, mat=None, uv=None, smooth=True, mats=None, col=None):
        """P (n,3) world points, F (m,4) or (m,3) corners; uv (n,2) per point or (m,k,2) per corner."""
        P, F = np.asarray(P, np.float64), np.asarray(F, np.int64)
        if self.turn is not None:                                # a thing built standing up, put somewhere else: (matrix, place)
            P = P @ self.turn[0].T + self.turn[1]
        me = bpy.data.meshes.new(name)
        k = F.shape[1]
        me.vertices.add(len(P))
        me.vertices.foreach_set("co", to_bl(P).astype(np.float32).ravel())
        me.loops.add(F.size)
        F = F[:, ::-1]                                          # the axis swap mirrors the winding
        me.loops.foreach_set("vertex_index", F.astype(np.int32).ravel())
        me.polygons.add(len(F))
        me.polygons.foreach_set("loop_start", (np.arange(len(F)) * k).astype(np.int32))
        try:
            me.polygons.foreach_set("loop_total", np.full(len(F), k, np.int32))
        except Exception:                                       # newer Blenders work it out themselves
            pass
        if uv is not None:
            uv = np.asarray(uv, np.float32)
            lay = me.uv_layers.new(name="UVMap")
            corner = uv[F.ravel()] if uv.ndim == 2 else uv[:, ::-1].reshape(-1, 2)
            lay.data.foreach_set("uv", corner.astype(np.float32).ravel())
        me.update(calc_edges=True)
        me.validate()
        if smooth:
            me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
        if mat is not None:
            me.materials.append(mat)
        ob = bpy.data.objects.new(name, me)
        self.sc.collection.objects.link(ob)
        self.count += 1
        ob.pass_index = self.count
        self.names[self.count] = name
        return ob

    def grid(self, name, P, mat=None, uv=None, wrap=False, smooth=True, cap=False):
        """P (rows, cols, 3) -> a sheet of quads; ``wrap`` joins the last column to the first."""
        P = np.asarray(P, np.float64)
        n, m = P.shape[:2]
        idx = np.arange(n * m).reshape(n, m)
        a = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()
        F = np.stack(a, 1)
        if wrap:
            w = np.stack([idx[:-1, -1], idx[:-1, 0], idx[1:, 0], idx[1:, -1]], 1)
            F = np.concatenate([F, w])
        if uv is None:
            v, u = np.meshgrid(np.linspace(1, 0, n), np.linspace(0, 1, m), indexing="ij")
            uv = np.stack([u, v], -1)
        if wrap:                                                 # corner uvs, or the seam runs the picture backwards
            q = np.asarray(uv, np.float32).reshape(-1, 2)
            cu = q[F]
            cu[-(n - 1):, 1, 0] = 1.0 + 1.0 / m * 0
            cu[-(n - 1):, 2, 0] = 1.0
            return self.mesh(name, P.reshape(-1, 3), F, mat, cu, smooth)
        return self.mesh(name, P.reshape(-1, 3), F, mat, np.asarray(uv).reshape(-1, 2), smooth)

    def tube(self, name, C, r, mat=None, sides=14, twist=0.0, closed=False, ends=True, squash=None):
        """A round thing along the points C; ``r`` one radius or one a point."""
        return self.grid(name, tube_points(C, r, sides, twist, closed, ends, squash), mat, wrap=True)

    def lathe(self, name, profile, at, mat=None, sides=64, axis=(0, 1, 0), wob=None, uv=None):
        """(radius, height) rows turned round ``axis`` at the point ``at``."""
        return self.grid(name, lathe_points(profile, at, sides, axis, wob), mat, wrap=True, uv=uv)

    def clear(self):
        """Take every solid thing away (the materials, the lights and the camera stay): the next picture of a film."""
        for ob in [o for o in bpy.data.objects if o.type == "MESH"]:
            me = ob.data
            bpy.data.objects.remove(ob)
            bpy.data.meshes.remove(me)

    # -------------------------------------------------------- lights
    def sun(self, frm, color, strength, angle=4.0):
        """Sunlight that comes from the direction ``frm`` (world x, y, z)."""
        l = bpy.data.lights.new("sun", "SUN")
        l.energy, l.angle = strength, math.radians(angle)
        l.color = rgba(color)[:3]
        ob = bpy.data.objects.new("sun", l)
        self.sc.collection.objects.link(ob)
        d = Vector((-frm[0], -frm[2], -frm[1])).normalized()
        ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        return ob

    def area(self, at, to, size, color, power, size_y=None, spread=180.0):
        l = bpy.data.lights.new("area", "AREA")
        l.energy, l.shape = power, "RECTANGLE"
        l.size, l.size_y = size * U, (size_y or size) * U
        l.color = rgba(color)[:3]
        l.spread = math.radians(spread)
        ob = bpy.data.objects.new("area", l)
        self.sc.collection.objects.link(ob)
        a, b = Vector(to_bl(at)), Vector(to_bl(to))
        ob.location = a
        ob.rotation_euler = (b - a).to_track_quat("-Z", "Y").to_euler()
        ob.visible_camera = False
        return ob

    def point(self, at, color, power, radius=40.0):
        l = bpy.data.lights.new("pt", "POINT")
        l.energy, l.shadow_soft_size = power, radius * U
        l.color = rgba(color)[:3]
        ob = bpy.data.objects.new("pt", l)
        self.sc.collection.objects.link(ob)
        ob.location = Vector(to_bl(at))
        ob.visible_camera = False
        return ob

    def sky(self, up, down, strength=0.6, mirror=1.5):
        """The light from all round: one colour above, one below."""
        nt = self.world.node_tree
        g = nt.nodes.new("ShaderNodeTexGradient")
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Rotation"].default_value = (0, math.radians(90), 0)
        mp.inputs["Location"].default_value = (0.5, 0, 0)
        mp.inputs["Scale"].default_value = (0.5, 0.5, 0.5)
        cr = nt.nodes.new("ShaderNodeValToRGB")
        cr.color_ramp.elements[0].color, cr.color_ramp.elements[1].color = rgba(up), rgba(down)
        nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
        nt.links.new(mp.outputs[0], g.inputs["Vector"])
        nt.links.new(g.outputs["Color"], cr.inputs["Fac"])
        nt.links.new(cr.outputs["Color"], self.bg.inputs["Color"])
        self.bg.inputs["Strength"].default_value = strength
        # what shiny things mirror: soft bands of colour, brighter than the light itself
        rb = nt.nodes.new("ShaderNodeValToRGB")
        e = rb.color_ramp.elements
        import colour
        stops = [(.0, .93, .05, 90), (.28, .86, .10, 330), (.42, .72, .14, 300), (.52, .60, .13, 230), (.66, .52, .10, 280), (1.0, .30, .08, 300)]
        while len(e) < len(stops):
            e.new(.5)
        for q, (p, l, c, h) in zip(e, stops):
            q.position, q.color = p, rgba(colour.oklch(l, c, h))
        nt.links.new(g.outputs["Color"], rb.inputs["Fac"])
        b2 = nt.nodes.new("ShaderNodeBackground")
        nt.links.new(rb.outputs["Color"], b2.inputs["Color"])
        b2.inputs["Strength"].default_value = mirror
        lp, mx = nt.nodes.new("ShaderNodeLightPath"), nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(lp.outputs["Is Glossy Ray"], mx.inputs[0])
        nt.links.new(self.bg.outputs[0], mx.inputs[1])
        nt.links.new(b2.outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], nt.nodes["World Output"].inputs["Surface"])

    # -------------------------------------------------------- pictures
    def _size(self, scale, box):
        w, h = int(round(self.frame[0] * scale)), int(round(self.frame[1] * scale))
        r = self.sc.render
        r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
        r.pixel_aspect_x = r.pixel_aspect_y = 1.0
        r.use_border = r.use_crop_to_border = box is not None
        if box is not None:                                     # canvas columns and rows of this camera's frame
            x0, y0, x1, y1 = box
            r.border_min_x, r.border_max_x = x0 / self.frame[0], x1 / self.frame[0]
            k = self.frame[1] / (L.H if self.cam.data.type == "PERSP" else self.frame[1])
            r.border_min_y, r.border_max_y = 1 - y1 * k / self.frame[1], 1 - y0 * k / self.frame[1]

    def _shoot(self, path):
        im = self.sc.render.image_settings
        im.file_format, im.color_depth, im.color_mode = "OPEN_EXR", "32", "RGBA"
        self.sc.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(str(path))
        w, h = img.size
        a = np.empty(w * h * 4, np.float32)
        img.pixels.foreach_get(a)
        bpy.data.images.remove(img)
        path.unlink()
        return a.reshape(h, w, 4)[::-1]

    def render(self, tag, spp=32, scale=1.0, box=None, save=True):
        """Render at ``scale`` pixels a game px. The field camera's picture has square pixels: 15/14 taller than the canvas
        (``squeeze`` below brings it to the canvas's rows)."""
        self._size(scale, box)
        self.sc.cycles.samples = spp
        t = time.time()
        L.OUT.mkdir(parents=True, exist_ok=True)
        a = self._shoot(L.OUT / f"_{self.name}_{tag}.exr")
        print(f"[{self.name}] {tag}: {a.shape[1]}x{a.shape[0]} at {spp} spp in {time.time() - t:.0f} s", flush=True)
        if save:
            np.save(L.OUT / f"{self.name}_{tag}.npy", a.astype(np.float16))
        return a

    def where(self, tag, scale=1.0, box=None, hide=()):
        """The world point and the object number under each pixel's middle: (h, w, 4) floats, 0 where there is nothing."""
        self._size(scale, box)
        cy, vl = self.sc.cycles, self.sc.view_layers[0]
        old = (cy.samples, cy.use_denoising, cy.use_adaptive_sampling, self.sc.render.filter_size, self.bg.inputs["Strength"].default_value)
        cy.samples, cy.use_denoising, cy.use_adaptive_sampling, self.sc.render.filter_size = 1, False, False, 0.01
        out = []
        for what in ("pos", "id"):
            m = bpy.data.materials.new("where")
            m.use_nodes = True
            nt = m.node_tree
            nt.nodes.clear()
            o = nt.nodes.new("ShaderNodeOutputMaterial")
            e = nt.nodes.new("ShaderNodeEmission")
            nt.links.new(e.outputs[0], o.inputs["Surface"])
            if what == "pos":
                g = nt.nodes.new("ShaderNodeNewGeometry")
                nt.links.new(g.outputs["Position"], e.inputs["Color"])
                # negative colours are clipped by an emission: shift the world into the positives
                nt.links.clear()
                ad = nt.nodes.new("ShaderNodeVectorMath")
                ad.operation = "ADD"
                ad.inputs[1].default_value = (500.0, 500.0, 500.0)
                nt.links.new(g.outputs["Position"], ad.inputs[0])
                nt.links.new(ad.outputs[0], e.inputs["Color"])
                nt.links.new(e.outputs[0], o.inputs["Surface"])
            else:
                g = nt.nodes.new("ShaderNodeObjectInfo")
                nt.links.new(g.outputs["Object Index"], e.inputs["Color"])
            vl.material_override = m
            out.append(self._shoot(L.OUT / f"_{self.name}_{what}.exr"))
        vl.material_override = None
        cy.samples, cy.use_denoising, cy.use_adaptive_sampling, self.sc.render.filter_size = old[:4]
        p, i = out
        hit = p[..., 3] > 0.5
        w = np.zeros(p.shape, np.float32)
        q = p[..., :3] - 500.0
        w[..., 0], w[..., 1], w[..., 2] = q[..., 0] / U, q[..., 2] / U, q[..., 1] / U
        w[..., 3] = np.round(i[..., 0])
        w[~hit] = 0
        np.save(L.OUT / f"{self.name}_{tag}_pos.npy", w)
        return w


def squeeze(a, rows):
    """The field camera's square-pixel picture -> the canvas's rows (k = 14/15), by area."""
    from PIL import Image
    h, w = a.shape[:2]
    out = [np.asarray(Image.fromarray(a[..., k].astype(np.float32), "F").resize((w, rows), Image.LANCZOS if a.shape[-1] != 1 else Image.NEAREST))
           for k in range(a.shape[-1])]
    return np.stack(out, -1)


# ---------------------------------------------------------------- shapes as arrays
def frames(C, closed=False):
    """A frame that does not twist along the points C: (tangent, side, other side)."""
    C = np.asarray(C, float)
    T = (np.roll(C, -1, 0) - np.roll(C, 1, 0)) if closed else np.gradient(C, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
    N = np.zeros_like(T)
    a = np.array([0.0, 1.0, 0.0]) if abs(T[0, 1]) < 0.9 else np.array([1.0, 0.0, 0.0])
    n = a - T[0] * (a @ T[0])
    N[0] = n / np.linalg.norm(n)
    for k in range(1, len(T)):
        n = N[k - 1] - T[k] * (N[k - 1] @ T[k])
        N[k] = n / max(np.linalg.norm(n), 1e-9)
    return T, N, np.cross(T, N)


def tube_points(C, r, sides=14, twist=0.0, closed=False, ends=True, squash=None):
    C = np.asarray(C, float)
    r = np.broadcast_to(np.asarray(r, float), (len(C),)).copy()
    if ends and not closed:                                      # round the ends off
        T = np.gradient(C, axis=0)
        t0, t1 = T[0] / np.linalg.norm(T[0]), T[-1] / np.linalg.norm(T[-1])
        cap = [(1.0, 0.02), (0.8, 0.6), (0.45, 0.89), (0.15, 0.988)]
        C = np.concatenate([[C[0] - t0 * r[0] * a for a, _ in cap], C, [C[-1] + t1 * r[-1] * a for a, _ in cap[::-1]]])
        r = np.concatenate([[r[0] * b for _, b in cap], r, [r[-1] * b for _, b in cap[::-1]]])
    _, N, B = frames(C, closed)
    a = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    tw = np.linspace(0, twist * 2 * np.pi, len(C))
    ca, sa = np.cos(a[None] + tw[:, None]), np.sin(a[None] + tw[:, None])
    if squash is not None:
        sa = sa * squash
    P = C[:, None] + (N[:, None] * ca[..., None] + B[:, None] * sa[..., None]) * r[:, None, None]
    if closed:
        P = np.concatenate([P, P[:1]])
    return P


def lathe_points(profile, at, sides=64, axis=(0, 1, 0), wob=None):
    pr = np.asarray(profile, float)
    a = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    ax = np.asarray(axis, float)
    ax /= np.linalg.norm(ax)
    s = np.array([1.0, 0, 0]) if abs(ax[0]) < 0.9 else np.array([0, 0, 1.0])
    e1 = s - ax * (s @ ax)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(ax, e1)
    R = pr[:, 0][:, None] * (np.ones(sides) if wob is None else (1 + wob(a[None], pr[:, 1][:, None])))
    return (np.asarray(at, float) + ax * pr[:, 1][:, None, None] + e1 * (R * np.cos(a))[..., None] + e2 * (R * np.sin(a))[..., None])


def spline(P, n):
    """A smooth line of n points, evenly spaced, through the points P."""
    from scipy.interpolate import splprep, splev
    P = np.asarray(P, float)
    tck, _ = splprep(P.T, s=0, k=min(3, len(P) - 1))
    q = np.stack(splev(np.linspace(0, 1, n * 6), tck), 1)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    t = np.linspace(0, s[-1], n)
    return np.stack([np.interp(t, s, q[:, k]) for k in range(q.shape[1])], 1)


def vnoise(p, seed=0, octaves=3):
    """Soft noise -1..1 at points (…, 2 or 3)."""
    p = np.asarray(p, float)
    rng = np.random.default_rng(seed)
    out, amp, tot = np.zeros(p.shape[:-1]), 1.0, 0.0
    for o in range(octaves):
        for _ in range(3):
            d = rng.normal(size=p.shape[-1])
            d *= 2 ** o / np.linalg.norm(d)
            out += amp * np.sin(p @ d * 2 * np.pi + rng.uniform(0, 6.283)) / 3
        tot += amp * 0.62
        amp *= 0.5
    return out / tot

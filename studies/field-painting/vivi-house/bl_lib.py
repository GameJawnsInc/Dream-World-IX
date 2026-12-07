"""Mesh and material helpers for the Vivi's-house render. Runs inside Blender (bpy), numpy only.

Coordinates everywhere in this file are (east, north, up) in FF9 WORLD UNITS (a person is 560 tall).
``MB.build`` scales them to Blender units (SCALE = 0.01). FF9's own (x, y, z) is (east, up, north).
"""
import math

import bpy
import numpy as np
from plan import smooth_path  # noqa: F401  (re-exported: the scene calls B.smooth_path)

SCALE = 0.01


# --------------------------------------------------------------------------- colour and noise
def hexc(h):
    """'#rrggbb' (sRGB, as picked off the art) -> linear RGB array."""
    h = h.lstrip("#")
    c = np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float64) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def pick(rng, colours, n, jitter=0.06):
    """n colours drawn from a list of hex strings, each nudged a little in value."""
    pal = np.array([hexc(c) for c in colours])
    out = pal[rng.integers(0, len(pal), n)]
    return out * (1.0 + rng.uniform(-jitter, jitter, (n, 1))) * (1.0 + rng.uniform(-jitter / 3, jitter / 3, (n, 3)))


def _hash(i, j, seed):
    n = (i * 374761393 + j * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


def vnoise(x, y, seed=0):
    x, y = np.asarray(x, np.float64), np.asarray(y, np.float64)
    xi, yi = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    xf, yf = x - xi, y - yi
    u, v = xf * xf * (3 - 2 * xf), yf * yf * (3 - 2 * yf)
    a, b, c, d = _hash(xi, yi, seed), _hash(xi + 1, yi, seed), _hash(xi, yi + 1, seed), _hash(xi + 1, yi + 1, seed)
    return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v


def fbm(x, y, octaves=4, seed=0, gain=0.5):
    tot, amp, norm = 0.0, 1.0, 0.0
    for o in range(octaves):
        tot = tot + amp * vnoise(np.asarray(x) * (2 ** o), np.asarray(y) * (2 ** o), seed + o * 17)
        norm += amp
        amp *= gain
    return tot / norm


def unit(v):
    v = np.asarray(v, np.float64)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


# --------------------------------------------------------------------------- the mesh builder
class MB:
    """Accumulates triangles and quads with a colour and a uv per vertex; ``build`` makes one object."""

    def __init__(self):
        self.V, self.C, self.UV = [], [], []
        self.T, self.Q, self.Ts, self.Qs = [], [], [], []
        self.n = 0

    def add(self, v, col, tris=None, quads=None, uv=None, smooth=False):
        v = np.asarray(v, np.float32).reshape(-1, 3)
        n = len(v)
        col = np.asarray(col, np.float32)
        if col.ndim == 1:
            col = np.broadcast_to(col[None, :3], (n, 3))
        self.V.append(v)
        self.C.append(np.ascontiguousarray(col[:, :3], np.float32))
        self.UV.append(np.zeros((n, 2), np.float32) if uv is None else np.asarray(uv, np.float32).reshape(n, 2))
        if tris is not None and len(tris):
            t = np.asarray(tris, np.int64).reshape(-1, 3) + self.n
            self.T.append(t)
            self.Ts.append(np.full(len(t), smooth, bool))
        if quads is not None and len(quads):
            q = np.asarray(quads, np.int64).reshape(-1, 4) + self.n
            self.Q.append(q)
            self.Qs.append(np.full(len(q), smooth, bool))
        self.n += n

    def build(self, name, mat, pass_index=0, camera=True, shadow=True, location=(0, 0, 0), rotation=(0, 0, 0),
              collection=None):
        if not self.n:
            return None
        V = np.concatenate(self.V) * SCALE
        C = np.concatenate(self.C)
        UV = np.concatenate(self.UV)
        T = np.concatenate(self.T) if self.T else np.zeros((0, 3), np.int64)
        Q = np.concatenate(self.Q) if self.Q else np.zeros((0, 4), np.int64)
        sm = np.concatenate(self.Ts + self.Qs) if (self.Ts or self.Qs) else np.zeros(0, bool)
        me = bpy.data.meshes.new(name)
        nl = len(T) * 3 + len(Q) * 4
        me.vertices.add(len(V))
        me.loops.add(nl)
        me.polygons.add(len(T) + len(Q))
        me.vertices.foreach_set("co", V.ravel())
        lv = np.concatenate([T.ravel(), Q.ravel()]).astype(np.int32)
        me.loops.foreach_set("vertex_index", lv)
        starts = np.concatenate([np.arange(len(T)) * 3, len(T) * 3 + np.arange(len(Q)) * 4]).astype(np.int32)
        totals = np.concatenate([np.full(len(T), 3), np.full(len(Q), 4)]).astype(np.int32)
        me.polygons.foreach_set("loop_start", starts)
        try:
            me.polygons.foreach_set("loop_total", totals)
        except Exception:                                # noqa: BLE001 - read-only on newer versions
            pass
        me.polygons.foreach_set("use_smooth", sm)
        ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        rgba = np.concatenate([C, np.ones((len(C), 1), np.float32)], axis=1)
        ca.data.foreach_set("color", rgba.ravel())
        uvl = me.uv_layers.new(name="UVMap")
        uvl.data.foreach_set("uv", UV[lv].ravel())
        me.update()
        me.validate()
        me.materials.append(mat)
        ob = bpy.data.objects.new(name, me)
        ob.location = tuple(c * SCALE for c in location)
        ob.rotation_euler = rotation
        ob.pass_index = pass_index
        ob.visible_camera = camera
        ob.visible_shadow = shadow
        (collection or bpy.context.scene.collection).objects.link(ob)
        return ob


# --------------------------------------------------------------------------- primitives (batched)
def planks(mb, p0, L, W, length, width, thick, col, taper=1.0, bend=0.0, bow=0.0, segs=2, rng=None, smooth=False):
    """M bent boards. p0 (M,3) base centre; L, W unit length/width directions; the normal is L x W.
    ``bend`` curls the tip along the normal (fraction of length); ``bow`` bulges the middle."""
    p0, L, W = (np.asarray(a, np.float64).reshape(-1, 3) for a in (p0, L, W))
    M = len(p0)
    L, W = np.broadcast_to(unit(L), (M, 3)), np.broadcast_to(unit(W), (M, 3))
    N = unit(np.cross(L, W))
    b = lambda a: np.broadcast_to(np.asarray(a, np.float64), (M,))
    length, width, thick, taper, bend, bow = b(length), b(width), b(thick), b(taper), b(bend), b(bow)
    rng = rng or np.random.default_rng(1)
    t = np.linspace(0, 1, segs + 1)                                    # (S,)
    ctr = (p0[:, None, :] + L[:, None, :] * (length[:, None] * t)[..., None]
           + N[:, None, :] * (length[:, None] * (bend[:, None] * t ** 2 + bow[:, None] * 4 * t * (1 - t)))[..., None])
    wk = width[:, None] * (1 + (taper[:, None] - 1) * t)               # (M,S)
    sx = np.array([-0.5, 0.5, 0.5, -0.5])
    sy = np.array([-0.5, -0.5, 0.5, 0.5])
    v = (ctr[:, :, None, :] + W[:, None, None, :] * (wk[:, :, None] * sx)[..., None]
         + N[:, None, None, :] * (thick[:, None, None] * sy)[..., None])   # (M,S,4,3)
    S = segs + 1
    u0, v0 = rng.uniform(0, 50, M), rng.uniform(0, 50, M)
    uu = u0[:, None, None] + (length[:, None] * t)[:, :, None] / 100.0 + np.zeros(4)
    vv = v0[:, None, None] + (wk[:, :, None] * sx) / 100.0 + (thick[:, None, None] * sy) / 100.0
    uv = np.stack([uu, vv], -1).reshape(-1, 2)
    quads = []
    for k in range(segs):
        a, c = k * 4, (k + 1) * 4
        for e in range(4):
            f = (e + 1) % 4
            quads.append((a + e, a + f, c + f, c + e))
    quads.append((3, 2, 1, 0))
    quads.append((segs * 4, segs * 4 + 1, segs * 4 + 2, segs * 4 + 3))
    quads = np.array(quads)
    allq = (quads[None, :, :] + (np.arange(M) * S * 4)[:, None, None]).reshape(-1, 4)
    col = np.asarray(col, np.float64)
    if col.ndim == 1:
        col = np.broadcast_to(col, (M, 3))
    mb.add(v.reshape(-1, 3), np.repeat(col, S * 4, axis=0), quads=allq, uv=uv, smooth=smooth)


def tube(mb, pts, radii, col, sides=8, cap=True, smooth=True, rng=None, squash=1.0):
    """A bent tapering pole through pts (K,3)."""
    p = np.asarray(pts, np.float64).reshape(-1, 3)
    K = len(p)
    r = np.broadcast_to(np.asarray(radii, np.float64), (K,))
    tan = unit(np.gradient(p, axis=0))
    ref = np.array([0.0, 0.0, 1.0])
    if abs(tan[0] @ ref) > 0.9:
        ref = np.array([1.0, 0.0, 0.0])
    e1 = unit(np.cross(tan[0], ref))
    E1 = [e1]
    for k in range(1, K):                                # parallel transport: no twisting
        e = E1[-1] - tan[k] * (E1[-1] @ tan[k])
        E1.append(unit(e))
    E1 = np.array(E1)
    E2 = np.cross(tan, E1)
    ang = np.linspace(0, 2 * math.pi, sides, endpoint=False)
    v = (p[:, None, :] + (r[:, None] * np.cos(ang))[..., None] * E1[:, None, :]
         + (r[:, None] * squash * np.sin(ang))[..., None] * E2[:, None, :])
    rng = rng or np.random.default_rng(2)
    seg = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    uv = np.stack([np.broadcast_to(seg[:, None] / 100.0 + rng.uniform(0, 30), (K, sides)),
                   np.broadcast_to(ang * r.mean() / 100.0 + rng.uniform(0, 30), (K, sides))], -1)
    quads = []
    for k in range(K - 1):
        for s in range(sides):
            s2 = (s + 1) % sides
            quads.append((k * sides + s, k * sides + s2, (k + 1) * sides + s2, (k + 1) * sides + s))
    col = np.asarray(col, np.float64)
    cc = np.broadcast_to(col, (K * sides, 3)) if col.ndim == 1 else np.repeat(col, sides, axis=0)
    mb.add(v.reshape(-1, 3), cc, quads=quads, uv=uv.reshape(-1, 2), smooth=smooth)
    if cap:
        for k, flip in ((0, True), (K - 1, False)):
            ring = v[k]
            cv = np.vstack([ring, ring.mean(0, keepdims=True)])
            tr = [((s + 1) % sides, s, sides) if flip else (s, (s + 1) % sides, sides) for s in range(sides)]
            cuv = np.stack([(ring[:, 0] + ring[:, 2]) / 100.0, ring[:, 1] / 100.0], -1)
            cuv = np.vstack([cuv, cuv.mean(0, keepdims=True)])
            c1 = (col if col.ndim == 1 else col[k])
            mb.add(cv, np.asarray(c1) * 1.0, tris=tr, uv=cuv, smooth=False)


def rope(mb, pts, radius, col, turns_per_100=1.6, strands=2, rng=None):
    """A laid rope along pts (K,3): strands wound round the centre line."""
    p = np.asarray(pts, np.float64)
    K = len(p)
    tan = unit(np.gradient(p, axis=0))
    ref = np.array([0.0, 0.0, 1.0])
    e1 = [unit(np.cross(tan[0], ref if abs(tan[0] @ ref) < 0.9 else np.array([1.0, 0, 0])))]
    for k in range(1, K):
        e1.append(unit(e1[-1] - tan[k] * (e1[-1] @ tan[k])))
    e1 = np.array(e1)
    e2 = np.cross(tan, e1)
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    fine = np.linspace(0, arc[-1], max(K, int(arc[-1] / (radius * 0.7))))
    P = np.stack([np.interp(fine, arc, p[:, i]) for i in range(3)], -1)
    A1 = np.stack([np.interp(fine, arc, e1[:, i]) for i in range(3)], -1)
    A2 = np.stack([np.interp(fine, arc, e2[:, i]) for i in range(3)], -1)
    ph = fine / 100.0 * turns_per_100 * 2 * math.pi
    col = np.asarray(col, np.float64)
    for i in range(strands):
        o = ph + i * 2 * math.pi / strands
        sp = P + (np.cos(o)[:, None] * A1 + np.sin(o)[:, None] * A2) * radius * 0.48
        tube(mb, sp, radius * 0.62, col * (1.0 - 0.12 * i), sides=6, cap=False, rng=rng)


def lathe(mb, profile, centre, col, segs=24, wobble=0.0, seed=0, smooth=True, arc=(0.0, 2 * math.pi), close_top=False):
    """A turned shape: profile is [(radius, height), ...] bottom to top around a vertical axis at centre (x, n, h)."""
    pr = np.asarray(profile, np.float64)
    K = len(pr)
    full = abs((arc[1] - arc[0]) - 2 * math.pi) < 1e-6
    ang = np.linspace(arc[0], arc[1], segs, endpoint=not full)
    A = len(ang)
    rr = pr[:, 0][:, None] * (1.0 + wobble * (fbm(np.cos(ang)[None, :] * 1.7 + pr[:, 1][:, None] / 300.0 + 5,
                                                   np.sin(ang)[None, :] * 1.7 + 9, 3, seed) - 0.5) * 2)
    x = centre[0] + rr * np.cos(ang)
    y = centre[1] + rr * np.sin(ang)
    z = centre[2] + np.broadcast_to(pr[:, 1][:, None], (K, A))
    v = np.stack([x, y, z], -1)
    uv = np.stack([np.broadcast_to(pr[:, 1][:, None] / 100.0, (K, A)),
                   np.broadcast_to(ang * pr[:, 0].mean() / 100.0, (K, A))], -1)
    quads = []
    for k in range(K - 1):
        for s in range(A if full else A - 1):
            s2 = (s + 1) % A
            quads.append((k * A + s, k * A + s2, (k + 1) * A + s2, (k + 1) * A + s))
    col = np.asarray(col, np.float64)
    cc = np.broadcast_to(col, (K * A, 3)) if col.ndim == 1 else np.repeat(col, A, axis=0)
    mb.add(v.reshape(-1, 3), cc, quads=quads, uv=uv.reshape(-1, 2), smooth=smooth)
    if close_top:
        ring = v[-1]
        cv = np.vstack([ring, ring.mean(0, keepdims=True)])
        tr = [(s, (s + 1) % A, A) for s in range(A)]
        cuv = np.vstack([ring[:, :2] / 100.0, ring[:, :2].mean(0, keepdims=True) / 100.0])
        mb.add(cv, cc[-1] if col.ndim > 1 else col, tris=tr, uv=cuv, smooth=False)


_SPH = None


def _sphere(rings=5, segs=8):
    global _SPH
    if _SPH is None or _SPH[2] != (rings, segs):
        v = [(0, 0, 1)]
        for i in range(1, rings):
            ph = math.pi * i / rings
            for j in range(segs):
                th = 2 * math.pi * j / segs
                v.append((math.sin(ph) * math.cos(th), math.sin(ph) * math.sin(th), math.cos(ph)))
        v.append((0, 0, -1))
        tris, quads = [], []
        for j in range(segs):
            tris.append((0, 1 + j, 1 + (j + 1) % segs))
        for i in range(rings - 2):
            a, c = 1 + i * segs, 1 + (i + 1) * segs
            for j in range(segs):
                j2 = (j + 1) % segs
                quads.append((a + j, c + j, c + j2, a + j2))
        last = len(v) - 1
        a = 1 + (rings - 2) * segs
        for j in range(segs):
            tris.append((last, a + (j + 1) % segs, a + j))
        _SPH = (np.array(v), (np.array(tris), np.array(quads)), (rings, segs))
    return _SPH[0], _SPH[1]


def blobs(mb, centres, radii, col, rng, lump=0.16, smooth=True, rings=5, segs=8):
    """M lumpy stones/pods: centres (M,3), radii (M,3) or scalar per axis."""
    c = np.asarray(centres, np.float64).reshape(-1, 3)
    M = len(c)
    r = np.broadcast_to(np.asarray(radii, np.float64), (M, 3))
    sv, (tr, qd) = _sphere(rings, segs)
    S = len(sv)
    d = 1.0 + rng.uniform(-lump, lump, (M, S))
    yaw = rng.uniform(0, 2 * math.pi, M)
    sx = sv[None, :, 0] * d * r[:, 0:1]
    sy = sv[None, :, 1] * d * r[:, 1:2]
    x = sx * np.cos(yaw)[:, None] - sy * np.sin(yaw)[:, None]
    y = sx * np.sin(yaw)[:, None] + sy * np.cos(yaw)[:, None]
    z = sv[None, :, 2] * d * r[:, 2:3]
    v = np.stack([x, y, z], -1) + c[:, None, :]
    col = np.asarray(col, np.float64)
    cc = np.broadcast_to(col, (M, 3)) if col.ndim == 1 else col
    off = (np.arange(M) * S)[:, None, None]
    uv = np.stack([v[..., 0] + v[..., 2] * 0.5, v[..., 1]], -1) / 100.0
    mb.add(v.reshape(-1, 3), np.repeat(cc, S, axis=0), tris=(tr[None] + off).reshape(-1, 3),
           quads=(qd[None] + off).reshape(-1, 4), uv=uv.reshape(-1, 2), smooth=smooth)


def leaves(mb, base, axis, normal, length, width, col, fold=0.22):
    """M pointed leaves (two quads folded on the midrib). axis = stem-to-tip, normal = the face's up."""
    p = np.asarray(base, np.float64).reshape(-1, 3)
    M = len(p)
    A = unit(np.broadcast_to(np.asarray(axis, np.float64), (M, 3)))
    N0 = np.broadcast_to(np.asarray(normal, np.float64), (M, 3))
    S = unit(np.cross(A, N0))
    N = unit(np.cross(S, A))
    b = lambda a: np.broadcast_to(np.asarray(a, np.float64), (M,))[:, None]
    Ln, Wd = b(length), b(width)
    lift = Wd * fold
    v = np.stack([p,
                  p + A * Ln * 0.30 + S * Wd * 0.50 + N * lift,
                  p + A * Ln * 0.68 + S * Wd * 0.42 + N * lift * 0.8,
                  p + A * Ln - N * lift * 0.6,
                  p + A * Ln * 0.68 - S * Wd * 0.42 + N * lift * 0.8,
                  p + A * Ln * 0.30 - S * Wd * 0.50 + N * lift], axis=1)
    q = np.array([(0, 1, 2, 3), (0, 3, 4, 5)])
    allq = (q[None] + (np.arange(M) * 6)[:, None, None]).reshape(-1, 4)
    col = np.asarray(col, np.float64)
    cc = np.broadcast_to(col, (M, 3)) if col.ndim == 1 else col
    uvt = np.array([(0, 0), (.3, .5), (.68, .42), (1, 0), (.68, -.42), (.3, -.5)])
    uv = np.broadcast_to(uvt[None], (M, 6, 2))
    mb.add(v.reshape(-1, 3), np.repeat(cc, 6, axis=0), quads=allq, uv=uv.reshape(-1, 2), smooth=False)


def blades(mb, base, lean, height, width, col, rng):
    """M grass blades: a bent tapering strip of 5 points."""
    p = np.asarray(base, np.float64).reshape(-1, 3)
    M = len(p)
    lean = np.broadcast_to(np.asarray(lean, np.float64), (M, 3))
    b = lambda a: np.broadcast_to(np.asarray(a, np.float64), (M,))[:, None]
    H, Wd = b(height), b(width)
    up = np.array([0.0, 0.0, 1.0])
    side = unit(np.cross(lean + np.array([1e-3, 0, 0]), up))
    v = np.stack([p - side * Wd * 0.5, p + side * Wd * 0.5,
                  p + up * H * 0.55 + lean * H * 0.18 - side * Wd * 0.36,
                  p + up * H * 0.55 + lean * H * 0.18 + side * Wd * 0.36,
                  p + up * H * 0.95 + lean * H * 0.62], axis=1)
    q = np.array([(0, 1, 3, 2)])
    t = np.array([(2, 3, 4)])
    off = (np.arange(M) * 5)[:, None, None]
    col = np.asarray(col, np.float64)
    cc = np.broadcast_to(col, (M, 3)) if col.ndim == 1 else col
    shade = np.array([0.55, 0.55, 0.85, 0.85, 1.12])                     # dark at the root, as grass is
    cv = cc[:, None, :] * shade[None, :, None]
    mb.add(v.reshape(-1, 3), cv.reshape(-1, 3), tris=(t[None] + off).reshape(-1, 3),
           quads=(q[None] + off).reshape(-1, 4), smooth=False)


def leaf_cloud(mb, rng, centre, radii, n, size, colours, droop=0.35, jitter=0.08, flower=None):
    """A clump of foliage: n leaves on and in an ellipsoid, pointing outward and sagging."""
    c = np.asarray(centre, np.float64)
    r = np.asarray(radii, np.float64)
    d = unit(rng.normal(size=(n, 3)))
    rad = rng.uniform(0.55, 1.0, (n, 1)) ** 0.6
    pos = c + d * r * rad
    axis = unit(d * np.array([1, 1, 0.6]) + np.array([0, 0, -droop]) + rng.normal(scale=0.35, size=(n, 3)))
    nrm = unit(np.array([0, 0, 1.0]) + rng.normal(scale=0.55, size=(n, 3)) + d * 0.3)
    ln = size * rng.uniform(0.7, 1.3, n)
    col = pick(rng, colours, n, jitter)
    col = col * (0.62 + 0.38 * rad)                                      # darker inside the clump
    leaves(mb, pos, axis, nrm, ln, ln * rng.uniform(0.42, 0.6, n), col)
    if flower:
        k, fsize, fcols = flower
        fd = unit(rng.normal(size=(k, 3)) + np.array([0, -0.6, 0.5]))
        fp = c + fd * r * 1.03
        blossom(mb, rng, fp, fsize, fcols)


def blossom(mb, rng, centres, size, colours, per=3):
    """Flowers as the eye reads them at this size: a few soft dots of colour in a knot."""
    c = np.asarray(centres, np.float64).reshape(-1, 3)
    k = len(c)
    if not k:
        return
    pts = (c[:, None, :] + rng.normal(0, size * 0.75, (k, per, 3))).reshape(-1, 3)
    rad = size * rng.uniform(0.7, 1.25, (k * per, 1)) * np.array([1.0, 1.0, 0.8])
    col = np.repeat(pick(rng, colours, k, 0.08), per, axis=0) * rng.uniform(0.85, 1.12, (k * per, 1))
    blobs(mb, pts, rad, col, rng, lump=0.25, rings=4, segs=6)


def petals(mb, rng, centre, facing, size, colours, n=4):
    """One flower: n petals around a point, facing a direction."""
    f = unit(np.asarray(facing, np.float64))
    a = unit(np.cross(f, np.array([0.3, 0.2, 1.0])))
    b = np.cross(f, a)
    ang = np.linspace(0, 2 * math.pi, n, endpoint=False) + rng.uniform(0, 6)
    ax = np.cos(ang)[:, None] * a + np.sin(ang)[:, None] * b + f * 0.25
    col = pick(rng, colours, 1, 0.05)[0]
    leaves(mb, np.broadcast_to(centre, (n, 3)), ax, np.broadcast_to(f, (n, 3)), size, size * 1.05, col, fold=0.1)


# --------------------------------------------------------------------------- materials
def _mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    return m, nt, out


def _n(nt, kind, **props):
    n = nt.nodes.new(kind)
    for k, v in props.items():
        setattr(n, k, v)
    return n


def _inp(node, name, value):
    if name in node.inputs:
        node.inputs[name].default_value = value


def _mixcol(nt, fac, a, b):
    """Colour mix. ``a``/``b`` are sockets or RGB tuples; returns the colour output socket."""
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type = "RGBA"
    fi = [s for s in n.inputs if s.identifier.startswith("Factor") and s.enabled][0]
    ai = [s for s in n.inputs if s.identifier.startswith("A") and s.enabled][0]
    bi = [s for s in n.inputs if s.identifier.startswith("B") and s.enabled][0]
    nt.links.new(fac, fi)
    for sock, val in ((ai, a), (bi, b)):
        if hasattr(val, "is_linked"):
            nt.links.new(val, sock)
        else:
            sock.default_value = (*val, 1.0)
    return [s for s in n.outputs if s.enabled][0]


def _principled(nt, rough=0.85, spec=0.25):
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    _inp(b, "Roughness", rough)
    _inp(b, "Specular IOR Level", spec)
    _inp(b, "Specular", spec)
    return b


def mat_wood(name="wood", grain=0.5, rough=0.86, bump=0.9, mottle=0.3):
    """Colour from the vertex colour, streaked along each board's own length (uv.x), with dark checks."""
    m, nt, out = _mat(name)
    L = nt.links.new
    col = _n(nt, "ShaderNodeAttribute", attribute_name="Col")
    uv = _n(nt, "ShaderNodeUVMap")
    mp = _n(nt, "ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.5, 9.0, 1.0)
    L(uv.outputs["UV"], mp.inputs["Vector"])
    nz = _n(nt, "ShaderNodeTexNoise")
    _inp(nz, "Scale", 1.0); _inp(nz, "Detail", 7.0); _inp(nz, "Roughness", 0.72)
    L(mp.outputs["Vector"], nz.inputs["Vector"])
    ramp = _n(nt, "ShaderNodeMapRange")
    _inp(ramp, "From Min", 0.38); _inp(ramp, "From Max", 0.62)
    _inp(ramp, "To Min", 1.0 - grain); _inp(ramp, "To Max", 1.0 + grain * 0.4)
    L(nz.outputs[0], ramp.inputs["Value"])
    mp2 = _n(nt, "ShaderNodeMapping")
    mp2.inputs["Scale"].default_value = (0.22, 22.0, 1.0)
    mp2.inputs["Location"].default_value = (7.3, 3.1, 0.0)
    L(uv.outputs["UV"], mp2.inputs["Vector"])
    ck = _n(nt, "ShaderNodeTexNoise")
    _inp(ck, "Scale", 1.0); _inp(ck, "Detail", 2.0)
    L(mp2.outputs["Vector"], ck.inputs["Vector"])
    ckr = _n(nt, "ShaderNodeMapRange")
    _inp(ckr, "From Min", 0.62); _inp(ckr, "From Max", 0.66); _inp(ckr, "To Min", 1.0); _inp(ckr, "To Max", 0.5)
    L(ck.outputs[0], ckr.inputs["Value"])
    geo = _n(nt, "ShaderNodeNewGeometry")
    nz2 = _n(nt, "ShaderNodeTexNoise")
    _inp(nz2, "Scale", 0.7); _inp(nz2, "Detail", 4.0)
    L(geo.outputs["Position"], nz2.inputs["Vector"])
    r2 = _n(nt, "ShaderNodeMapRange")
    _inp(r2, "From Min", 0.36); _inp(r2, "From Max", 0.64); _inp(r2, "To Min", 1.0 - mottle); _inp(r2, "To Max", 1.0 + mottle * 0.5)
    L(nz2.outputs[0], r2.inputs["Value"])
    mul = _n(nt, "ShaderNodeMath", operation="MULTIPLY")
    L(ramp.outputs["Result"], mul.inputs[0]); L(r2.outputs["Result"], mul.inputs[1])
    mul2 = _n(nt, "ShaderNodeMath", operation="MULTIPLY")
    L(mul.outputs["Value"], mul2.inputs[0]); L(ckr.outputs["Result"], mul2.inputs[1])
    mix = _n(nt, "ShaderNodeVectorMath", operation="SCALE")
    L(col.outputs["Color"], mix.inputs[0]); L(mul2.outputs["Value"], mix.inputs["Scale"])
    b = _principled(nt, rough, 0.2)
    L(mix.outputs["Vector"], b.inputs["Base Color"])
    hsum = _n(nt, "ShaderNodeMath", operation="MULTIPLY")
    L(nz.outputs[0], hsum.inputs[0]); L(ckr.outputs["Result"], hsum.inputs[1])
    bp = _n(nt, "ShaderNodeBump")
    _inp(bp, "Strength", bump); _inp(bp, "Distance", 0.03)
    L(hsum.outputs["Value"], bp.inputs["Height"])
    L(bp.outputs["Normal"], b.inputs["Normal"])
    L(b.outputs["BSDF"], out.inputs["Surface"])
    return m


def mat_rough(name="stone", scale=2.2, vary=0.3, rough=0.9, bump=0.8, bump_dist=0.03):
    """Vertex colour broken up by a lumpy noise: stone, bark, plaster, clay."""
    m, nt, out = _mat(name)
    L = nt.links.new
    col = _n(nt, "ShaderNodeAttribute", attribute_name="Col")
    geo = _n(nt, "ShaderNodeNewGeometry")
    nz = _n(nt, "ShaderNodeTexNoise")
    _inp(nz, "Scale", scale); _inp(nz, "Detail", 6.0); _inp(nz, "Roughness", 0.6)
    L(geo.outputs["Position"], nz.inputs["Vector"])
    r = _n(nt, "ShaderNodeMapRange")
    _inp(r, "From Min", 0.36); _inp(r, "From Max", 0.64); _inp(r, "To Min", 1.0 - vary); _inp(r, "To Max", 1.0 + vary * 0.5)
    L(nz.outputs[0], r.inputs["Value"])
    mix = _n(nt, "ShaderNodeVectorMath", operation="SCALE")
    L(col.outputs["Color"], mix.inputs[0]); L(r.outputs["Result"], mix.inputs["Scale"])
    b = _principled(nt, rough, 0.15)
    L(mix.outputs["Vector"], b.inputs["Base Color"])
    bp = _n(nt, "ShaderNodeBump")
    _inp(bp, "Strength", bump); _inp(bp, "Distance", bump_dist)
    L(nz.outputs[0], bp.inputs["Height"])
    L(bp.outputs["Normal"], b.inputs["Normal"])
    L(b.outputs["BSDF"], out.inputs["Surface"])
    return m


def mat_bark(name="bark"):
    """Tree bark: the vertex colour furrowed along the trunk (uv.x runs up the trunk)."""
    m, nt, out = _mat(name)
    L = nt.links.new
    col = _n(nt, "ShaderNodeAttribute", attribute_name="Col")
    uv = _n(nt, "ShaderNodeUVMap")
    mp = _n(nt, "ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.35, 3.2, 1.0)
    L(uv.outputs["UV"], mp.inputs["Vector"])
    nz = _n(nt, "ShaderNodeTexNoise")
    _inp(nz, "Scale", 1.0); _inp(nz, "Detail", 6.0); _inp(nz, "Roughness", 0.7); _inp(nz, "Distortion", 0.6)
    L(mp.outputs["Vector"], nz.inputs["Vector"])
    r = _n(nt, "ShaderNodeMapRange")
    _inp(r, "From Min", 0.38); _inp(r, "From Max", 0.6); _inp(r, "To Min", 0.42); _inp(r, "To Max", 1.3)
    L(nz.outputs[0], r.inputs["Value"])
    mix = _n(nt, "ShaderNodeVectorMath", operation="SCALE")
    L(col.outputs["Color"], mix.inputs[0]); L(r.outputs["Result"], mix.inputs["Scale"])
    b = _principled(nt, 0.92, 0.1)
    L(mix.outputs["Vector"], b.inputs["Base Color"])
    bp = _n(nt, "ShaderNodeBump")
    _inp(bp, "Strength", 1.0); _inp(bp, "Distance", 0.2)
    L(nz.outputs[0], bp.inputs["Height"])
    L(bp.outputs["Normal"], b.inputs["Normal"])
    L(b.outputs["BSDF"], out.inputs["Surface"])
    return m


def mat_leaf(name="leaf", translucent=0.32, rough=0.6):
    """Vertex colour; some of the sun passes through, which is what makes lit foliage glow."""
    m, nt, out = _mat(name)
    L = nt.links.new
    col = _n(nt, "ShaderNodeAttribute", attribute_name="Col")
    d = _n(nt, "ShaderNodeBsdfDiffuse")
    _inp(d, "Roughness", rough)
    t = _n(nt, "ShaderNodeBsdfTranslucent")
    warm = _n(nt, "ShaderNodeVectorMath", operation="MULTIPLY")
    warm.inputs[1].default_value = (1.25, 1.2, 0.55)
    L(col.outputs["Color"], warm.inputs[0])
    L(col.outputs["Color"], d.inputs["Color"])
    L(warm.outputs["Vector"], t.inputs["Color"])
    mx = _n(nt, "ShaderNodeMixShader")
    mx.inputs[0].default_value = translucent
    L(d.outputs["BSDF"], mx.inputs[1]); L(t.outputs["BSDF"], mx.inputs[2])
    L(mx.outputs["Shader"], out.inputs["Surface"])
    return m


def mat_ground(name="ground"):
    """The ground. The vertex colour is the soil under the grass. uv.x is the path mask (0.5 on the edge):
    where it says path, a paving of irregular flat stones with dark joints."""
    m, nt, out = _mat(name)
    L = nt.links.new
    col = _n(nt, "ShaderNodeAttribute", attribute_name="Col")
    uv = _n(nt, "ShaderNodeUVMap")
    sep = _n(nt, "ShaderNodeSeparateXYZ")
    L(uv.outputs["UV"], sep.inputs["Vector"])
    geo = _n(nt, "ShaderNodeNewGeometry")
    # paving cells
    warp = _n(nt, "ShaderNodeTexNoise")
    _inp(warp, "Scale", 0.9); _inp(warp, "Detail", 2.0)
    L(geo.outputs["Position"], warp.inputs["Vector"])
    wadd = _n(nt, "ShaderNodeVectorMath", operation="SCALE")
    L(warp.outputs[1], wadd.inputs[0]); wadd.inputs["Scale"].default_value = 0.55
    padd = _n(nt, "ShaderNodeVectorMath", operation="ADD")
    L(geo.outputs["Position"], padd.inputs[0]); L(wadd.outputs["Vector"], padd.inputs[1])
    vor = _n(nt, "ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
    _inp(vor, "Scale", 1.25); _inp(vor, "Randomness", 0.9)
    L(padd.outputs["Vector"], vor.inputs["Vector"])
    vcol = _n(nt, "ShaderNodeTexVoronoi", feature="F1")
    _inp(vcol, "Scale", 1.25); _inp(vcol, "Randomness", 0.9)
    L(padd.outputs["Vector"], vcol.inputs["Vector"])
    joint = _n(nt, "ShaderNodeMapRange")
    _inp(joint, "From Min", 0.0); _inp(joint, "From Max", 0.085); _inp(joint, "To Min", 0.0); _inp(joint, "To Max", 1.0)
    L(vor.outputs["Distance"], joint.inputs["Value"])
    # stone colour: a warm pinkish tan, varied per stone and mottled
    hsv = _n(nt, "ShaderNodeSeparateColor")
    L(vcol.outputs["Color"], hsv.inputs["Color"])
    tone = _n(nt, "ShaderNodeMapRange")
    _inp(tone, "From Min", 0.0); _inp(tone, "From Max", 1.0); _inp(tone, "To Min", 0.62); _inp(tone, "To Max", 1.22)
    L(hsv.outputs[0], tone.inputs["Value"])
    fine = _n(nt, "ShaderNodeTexNoise")
    _inp(fine, "Scale", 9.0); _inp(fine, "Detail", 5.0); _inp(fine, "Roughness", 0.7)
    L(geo.outputs["Position"], fine.inputs["Vector"])
    fr = _n(nt, "ShaderNodeMapRange")
    _inp(fr, "From Min", 0.3); _inp(fr, "From Max", 0.7); _inp(fr, "To Min", 0.7); _inp(fr, "To Max", 1.18)
    L(fine.outputs[0], fr.inputs["Value"])
    tm = _n(nt, "ShaderNodeMath", operation="MULTIPLY")
    L(tone.outputs["Result"], tm.inputs[0]); L(fr.outputs["Result"], tm.inputs[1])
    stone = _n(nt, "ShaderNodeVectorMath", operation="SCALE")
    stone.inputs[0].default_value = tuple(hexc("#d2a08c"))
    L(tm.outputs["Value"], stone.inputs["Scale"])
    jointc = _mixcol(nt, joint.outputs["Result"], hexc("#5a3a32"), stone.outputs["Vector"])
    # soil under grass: vertex colour times the same fine noise
    soil = _n(nt, "ShaderNodeVectorMath", operation="SCALE")
    L(col.outputs["Color"], soil.inputs[0]); L(fr.outputs["Result"], soil.inputs["Scale"])
    # ragged edge of the path
    edge = _n(nt, "ShaderNodeTexNoise")
    _inp(edge, "Scale", 2.6); _inp(edge, "Detail", 4.0)
    L(geo.outputs["Position"], edge.inputs["Vector"])
    em = _n(nt, "ShaderNodeMath", operation="MULTIPLY_ADD")
    L(edge.outputs[0], em.inputs[0]); em.inputs[1].default_value = 0.5; em.inputs[2].default_value = -0.25
    ms = _n(nt, "ShaderNodeMath", operation="ADD")
    L(sep.outputs["X"], ms.inputs[0]); L(em.outputs["Value"], ms.inputs[1])
    mr = _n(nt, "ShaderNodeMapRange")
    _inp(mr, "From Min", 0.42); _inp(mr, "From Max", 0.58)
    L(ms.outputs["Value"], mr.inputs["Value"])
    final = _mixcol(nt, mr.outputs["Result"], soil.outputs["Vector"], jointc)
    b = _principled(nt, 0.92, 0.12)
    L(final, b.inputs["Base Color"])
    # relief: stones stand a little proud of their joints, only on the path
    hmul = _n(nt, "ShaderNodeMath", operation="MULTIPLY")
    L(joint.outputs["Result"], hmul.inputs[0]); L(mr.outputs["Result"], hmul.inputs[1])
    hadd = _n(nt, "ShaderNodeMath", operation="MULTIPLY_ADD")
    L(fine.outputs[0], hadd.inputs[0]); hadd.inputs[1].default_value = 0.35; L(hmul.outputs["Value"], hadd.inputs[2])
    bp = _n(nt, "ShaderNodeBump")
    _inp(bp, "Strength", 0.9); _inp(bp, "Distance", 0.06)
    L(hadd.outputs["Value"], bp.inputs["Height"])
    L(bp.outputs["Normal"], b.inputs["Normal"])
    L(b.outputs["BSDF"], out.inputs["Surface"])
    return m


def mat_emit(name, colour, strength):
    m, nt, out = _mat(name)
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*hexc(colour), 1.0)
    e.inputs["Strength"].default_value = strength
    nt.links.new(e.outputs["Emission"], out.inputs["Surface"])
    return m


def mat_backdrop(name="backdrop"):
    """The far forest: a dim, soft, mottled wall, so nothing behind the trees is empty."""
    m, nt, out = _mat(name)
    L = nt.links.new
    geo = _n(nt, "ShaderNodeNewGeometry")
    mp = _n(nt, "ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.11, 0.11, 0.035)
    L(geo.outputs["Position"], mp.inputs["Vector"])
    nz = _n(nt, "ShaderNodeTexNoise")
    _inp(nz, "Scale", 1.0); _inp(nz, "Detail", 4.0); _inp(nz, "Roughness", 0.55)
    L(mp.outputs["Vector"], nz.inputs["Vector"])
    ramp = _n(nt, "ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.36
    ramp.color_ramp.elements[0].color = (*hexc("#0f2420"), 1)
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = (*hexc("#6fa59a"), 1)
    mid = ramp.color_ramp.elements.new(0.56)
    mid.color = (*hexc("#2a5648"), 1)
    L(nz.outputs[0], ramp.inputs[0])
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Strength"].default_value = 0.55
    L(ramp.outputs["Color"], e.inputs["Color"])
    L(e.outputs["Emission"], out.inputs["Surface"])
    return m

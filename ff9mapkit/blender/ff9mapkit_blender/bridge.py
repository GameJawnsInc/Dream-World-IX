"""Blender <-> FF9 camera + coordinate bridge (bpy-FREE, offline-validated).

This is the heart of the add-on and the one genuinely tricky piece: mapping a Blender camera
(Z-up world, looks down local -Z) to/from an FF9 field camera (the `cam.Cam` the rest of the
kit understands). It deliberately imports NO `bpy`, so it can be unit-tested without Blender;
the `bpy` operators are thin wrappers that read/write Blender objects and call into here.

FF9 camera math (see vendor/cam.py): the engine projects with
    R_view = F * R_ff9 * F = diag(1, k, 1) * R_o'      where R_o' = F * R_ortho * F (orthonormal)
    cs = R_view * (P - C)                               cs.z > 0 in front
The orthonormal frame R_o' has the camera basis vectors as its ROWS (in FF9 world coords):
    row0 = camera right (screen +x),  row1 = camera vertical,  row2 = camera forward (depth).

Blender camera basis vectors are the COLUMNS of its world rotation matrix:
    col0 = local +X (right),  col1 = local +Y (up),  col2 = local +Z  (camera looks down -Z).

We relate the two worlds by a fixed basis map M (FF9_dir = M * Blender_dir) plus a sign for the
vertical axis; the exact constants are pinned by the offline round-trip + semantic tests.
"""

from __future__ import annotations

import math

from .vendor import bgi, cam, entityjoin, guide

# --- coordinate convention (pinned by tests) ---------------------------------------------
# Blender world is Z-up; FF9 world is +y up with the floor at y=0 and +z = depth toward the
# back of the screen. Map Blender (x,y,z) -> FF9 (x, z, y): Blender-up(z) -> FF9-up(y),
# Blender-forward(y) -> FF9-depth(z). M is its own inverse (a y<->z swap).
M_FB = [[1, 0, 0], [0, 0, 1], [0, 1, 0]]   # FF9_vec = M_FB * Blender_vec
M_BF = M_FB                                # inverse of a swap is itself
S_UP = 1.0                                 # sign of the camera-vertical axis (resolved by tests)

F = cam.F                                  # diag(1,-1,1)
DEFAULT_SENSOR = 384.0                     # sensor width == default FF9 range width


# --- small matrix helpers (reuse cam's) --------------------------------------------------
def _col(R, j):
    return [R[0][j], R[1][j], R[2][j]]


def _neg(v):
    return [-v[0], -v[1], -v[2]]


def _rows_to_matrix(r0, r1, r2):
    return [list(r0), list(r1), list(r2)]


def look_at_blender(eye, target, up=(0.0, 0.0, 1.0)):
    """Blender camera world-rotation (3x3, columns = local axes) looking from eye to target.

    Pure Blender convention: camera looks down local -Z, local +Y is up. Used by tests to
    construct a camera pose from first principles (no FF9 math involved).
    """
    fwd = cam.sub(target, eye)
    n = cam.norm(fwd)
    fwd = [c / n for c in fwd]                 # forward = -localZ
    right = _cross(fwd, list(up))
    rn = cam.norm(right)
    right = [c / rn for c in right]
    true_up = _cross(right, fwd)
    # columns: +X=right, +Y=up, +Z=-forward
    z = _neg(fwd)
    return [[right[0], true_up[0], z[0]],
            [right[1], true_up[1], z[1]],
            [right[2], true_up[2], z[2]]]


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


# --- FOV / lens <-> H ---------------------------------------------------------------------
def lens_to_H(lens, sensor_width, range_w):
    fov_x = 2.0 * math.atan((sensor_width / 2.0) / lens)
    return (range_w / 2.0) / math.tan(fov_x / 2.0)


def H_to_lens(H, sensor_width, range_w):
    fov_x = 2.0 * math.atan((range_w / 2.0) / H)
    return (sensor_width / 2.0) / math.tan(fov_x / 2.0)


# --- the two conversions ------------------------------------------------------------------
def blender_cam_to_ff9(loc_bl, R_bl, lens, *, sensor_width=DEFAULT_SENSOR,
                       range_wh=(384, 448), depth_offset=543, viewport=(160, 224, 112, 336),
                       center_offset=(0, 0), k=cam.K_VSCALE, window_width=None):
    """Convert a Blender camera (world location + 3x3 world rotation + lens) to an FF9 `Cam`.

    This is the EXPORT direction. loc_bl is the camera world position (Blender coords); R_bl is
    its world rotation matrix (columns = local axes). Returns a fully-populated cam.Cam.

    ``window_width`` (default = ``range_wh[0]``) is the canvas width the camera's FOV/focal is
    measured against. For a SCROLLING field the painting (``range_wh[0]``) is wider than the
    visible screen, so pass ``window_width=384`` to keep the focal length normal.
    """
    C = cam.mv(M_FB, list(loc_bl))
    right_bl = _col(R_bl, 0)
    up_bl = _col(R_bl, 1)
    fwd_bl = _neg(_col(R_bl, 2))                     # camera looks down -Z
    ff9_right = cam.mv(M_FB, right_bl)
    ff9_camY = [S_UP * c for c in cam.mv(M_FB, up_bl)]
    ff9_fwd = cam.mv(M_FB, fwd_bl)
    R_o = _rows_to_matrix(ff9_right, ff9_camY, ff9_fwd)   # camera basis as rows = R_o'
    R_ortho = cam.mm(F, cam.mm(R_o, F))                   # R_ortho = F * R_o' * F
    H = lens_to_H(lens, sensor_width, range_wh[0] if window_width is None else window_width)

    c = cam.Cam()
    c.proj = int(round(H))
    c.centerOffset = list(center_offset)
    c.range = list(range_wh)
    c.depthOffset = depth_offset
    c.viewport = list(viewport)
    c.r, c.t = cam.synth_r_t(C, R_ortho, c.proj, k=k)
    return c


def ff9_cam_to_blender(c, *, sensor_width=DEFAULT_SENSOR, window_width=None):
    """Convert an FF9 `Cam` to Blender camera params. Returns dict(location, rotation, lens, sensor_width).

    The IMPORT direction — used to drop a correctly-posed Blender camera into the scene.
    ``window_width`` (default = ``c.range[0]``) is the canvas width the FOV is measured against;
    pass ``384`` for a scrolling camera so the Blender lens encodes the visible-screen FOV.
    """
    d = cam.decompose(c)
    R_ortho = d["R_ortho"]
    Cpos = d["C"]
    R_o = cam.mm(F, cam.mm(R_ortho, F))              # rows = camera basis in FF9 world
    ff9_right, ff9_camY, ff9_fwd = R_o[0], R_o[1], R_o[2]
    right_bl = cam.mv(M_BF, ff9_right)
    up_bl = cam.mv(M_BF, [S_UP * x for x in ff9_camY])
    fwd_bl = cam.mv(M_BF, ff9_fwd)
    z_bl = _neg(fwd_bl)                              # local +Z = -forward
    R_bl = [[right_bl[0], up_bl[0], z_bl[0]],
            [right_bl[1], up_bl[1], z_bl[1]],
            [right_bl[2], up_bl[2], z_bl[2]]]
    loc_bl = cam.mv(M_BF, Cpos)
    lens = H_to_lens(c.proj, sensor_width, c.range[0] if window_width is None else window_width)
    return {"location": loc_bl, "rotation": R_bl, "lens": lens, "sensor_width": sensor_width}


# --- walkmesh ----------------------------------------------------------------------------
def blender_verts_to_ff9(world_verts):
    """Map Blender world-space vertices to FF9 world coords (list of (x, y, z))."""
    return [tuple(cam.mv(M_FB, list(v))) for v in world_verts]


def ff9_verts_to_blender(ff9_verts):
    """Inverse of blender_verts_to_ff9: FF9 world coords -> Blender world coords."""
    return [tuple(cam.mv(M_BF, list(v))) for v in ff9_verts]


def flip_walkmesh_y(ff9_verts):
    """Negate the walkmesh Y -- converts between the .bgi BUILD frame (vert+orgPos+floor.org, what the
    walkmesh ships to the engine in) and the engine RENDER frame (the engine negates the walkmesh Y
    before the GTE -- Memoria WalkMesh.cs:54 -- so the kit must too, else a DEEP floor whose .bgi
    floor.org is 0 projects far off the painting; near-plane floors were only ~20px off, masked by the
    view-offset fit). It is its OWN INVERSE, so the same call serves the import flip (build->render, for
    aligning the displayed mesh to the real-art backdrop) and the export un-flip (render->build, so the
    shipped .obj/.bgi is byte-identical and the engine re-applies its own flip). A flat floor (y=0) is a
    no-op, so authored novel rooms are unaffected."""
    return [(x, -y, z) for (x, y, z) in ff9_verts]


def _blender_pixel(P_bl, b, res, off=(0.0, 0.0, 0.0)):
    """Blender's pinhole projection (sensor_fit=HORIZONTAL) of a Blender-world point -> (px,py)."""
    L, R, f, sw = b["location"], b["rotation"], b["lens"], b["sensor_width"]
    rx, ry = res
    rel = [P_bl[i] + off[i] - L[i] for i in range(3)]
    xc = sum(rel[i] * R[i][0] for i in range(3))     # camera basis = COLUMNS of R (right/up/+Z=back)
    yc = sum(rel[i] * R[i][1] for i in range(3))
    zc = sum(rel[i] * R[i][2] for i in range(3))
    if -zc <= 1e-6:
        return None
    tan_x = (sw / 2.0) / f
    tan_y = tan_x * (ry / rx)
    return (((xc / -zc) / tan_x * 0.5 + 0.5) * rx, (0.5 - (yc / -zc) / tan_y * 0.5) * ry)


def walkmesh_view_offset(bgi_bytes, c):
    """Per-camera 3D Blender nudge (the 3D-char-vs-2D-BG residual): Blender's pinhole projection of
    the imported walkmesh vs FF9's EXACT 2D-BG projection (cam.to_canvas, which the footprint nails).
    Returned as a Blender offset D; the import applies it as `camera.location -= D` so the walkmesh +
    content stay in the raw engine frame (content unaffected -- only the VIEW shifts). Fit on the
    floor verts by coordinate descent. (GLGV head-on -> ~+42 height; tilted cams -> height+depth.)"""
    import statistics
    wm = bgi.BgiWalkmesh.from_bytes(bgi_bytes)
    wv = flip_walkmesh_y(wm.world_verts())                   # engine RENDER frame (matches the imported mesh)
    med = statistics.median([v.y for v in wm.verts])         # main walkable surface
    floor = [wv[i] for i, v in enumerate(wm.verts) if abs(v.y - med) < 60]
    if not floor:
        return (0.0, 0.0, 0.0)
    scrolling = c.range[0] > 384 or c.range[1] > 448
    b = ff9_cam_to_blender(c, sensor_width=float(c.range[0])) if scrolling else ff9_cam_to_blender(c)
    res = (c.range[0], c.range[1])
    floor_bl = [ff9_verts_to_blender([P])[0] for P in floor]
    gte = [cam.to_canvas(P, c) for P in floor]

    def cost(D):
        s = 0.0
        for Pbl, (gx, gy) in zip(floor_bl, gte):
            bp = _blender_pixel(Pbl, b, res, D)
            if bp is None:
                return 1e18
            s += (gx - bp[0]) ** 2 + (gy - bp[1]) ** 2
        return s

    D = [0.0, 0.0, 0.0]
    step = 64.0
    for _ in range(60):
        improved = False
        for i in range(3):
            for s in (step, -step):
                cand = D[:]
                cand[i] += s
                if cost(cand) < cost(D):
                    D = cand
                    improved = True
        if not improved:
            step /= 2.0
            if step < 0.05:
                break
    return tuple(D)


def walkmesh_floor_ids(bgi_bytes):
    """Floor index per triangle, in the SAME order as `bgi_walkmesh_to_blender` faces. Used to
    color-code the imported walkmesh so multi-floor fields (e.g. GRGR's 7 coplanar tiled floors)
    are legible instead of reading as one stacked tangle."""
    wm = bgi.BgiWalkmesh.from_bytes(bgi_bytes)
    tri_floor = {}
    for fi, fl in enumerate(wm.floors):
        for ti in fl.tri_ndx_list:
            tri_floor[ti] = fi
    return [tri_floor.get(i, 0) for i in range(len(wm.tris))]


def seam_edges_blender(bgi_bytes):
    """Cross-floor SEAM edges of a walkmesh as (blender_verts, edges) for a highlight overlay -- the
    edges you must NOT move when reshaping a multi-floor fork (they re-attach the floors by world
    position on build). Empty for a single-floor field (no cross-floor seams). bpy-free + testable."""
    wm = bgi.BgiWalkmesh.from_bytes(bgi_bytes)
    verts, edges = [], []
    for (_fa, a_edge, _fb, _b) in wm.extract_seams():
        i = len(verts)
        verts += ff9_verts_to_blender([list(a_edge[0]), list(a_edge[1])])
        edges.append((i, i + 1))
    return verts, edges


def bgi_walkmesh_to_blender(bgi_bytes, world=False):
    """Parse a .bgi walkmesh -> (blender_verts, faces) for an editable Blender mesh.

    Verts map FF9 (x, y~0, z) -> Blender via ff9_verts_to_blender; faces are each triangle's 3
    vertex indices. Round-trips with blender_verts_to_ff9 (tested). `world=True` applies the per-floor
    world transform (vert + orgPos + floor.org -- BgiWalkmesh.world_verts) so an IMPORTED real field's
    corner-origin, multi-floor walkmesh lands on the painted art as a coherent whole; kit-built
    walkmeshes are already world, so the default leaves them untouched. The mesh may extend past the
    screen edges (tunnels) -- that's correct."""
    wm = bgi.BgiWalkmesh.from_bytes(bgi_bytes)
    # world=True (imported real field): DISPLAY in the engine RENDER frame so the mesh aligns with the
    # real-art backdrop (the imported camera reproduces the engine's projection, which flips the walkmesh
    # Y). Export un-flips symmetrically (mesh_to_ff9_obj / mesh_to_bgi_bytes) so the build is byte-exact.
    ff9 = flip_walkmesh_y(wm.world_verts()) if world else [(v.x, v.y, v.z) for v in wm.verts]
    faces = [tuple(t.vtx) for t in wm.tris]
    return ff9_verts_to_blender(ff9), faces


# --- floor framing + vertical height guides (scrolling-aware) -----------------------------
SCREEN_W = 384                              # visible field width; a wider painting scrolls


def scroll_floor_frame(c, back_canvas_y, front_canvas_y, margin_px=24):
    """frame_floor whose half-width is solved so the FRONT row spans the (wide) canvas edge to edge."""
    zf, why = cam.canvas_row_z(c, front_canvas_y)
    if zf is None:              # else the width bisection below dies on None with a bare TypeError
        raise ValueError(f"floor front edge (canvas Y={front_canvas_y:g}) has no world z at this "
                         f"camera (horizon at canvas Y~{cam.horizon_canvas_y(c):.0f}): {why}.")
    target = c.range[0] - margin_px
    lo, hi = 0.0, 40000.0
    flo = cam.to_canvas((lo, 0, zf), c)[0] - target
    for _ in range(80):
        m = 0.5 * (lo + hi)
        fm = cam.to_canvas((m, 0, zf), c)[0] - target
        if abs(fm) < 0.01:
            break
        if (fm > 0) == (flo > 0):
            lo, flo = m, fm
        else:
            hi = m
    hw = max(1, round(0.5 * (lo + hi)))
    return guide.frame_floor(c, back_canvas_y=back_canvas_y, front_canvas_y=front_canvas_y,
                             half_width=hw)


def _floor_frame(c, back_canvas_y, front_canvas_y):
    """Frame the floor; for a wider-than-screen (scrolling) camera, FILL the wide canvas width."""
    if c.range and c.range[0] > SCREEN_W:
        return scroll_floor_frame(c, back_canvas_y, front_canvas_y)
    return guide.frame_floor(c, back_canvas_y=back_canvas_y, front_canvas_y=front_canvas_y)


def _grid_nx(c, nx):
    rw = c.range[0] if c.range and c.range[0] else SCREEN_W
    return max(nx, round(nx * rw / SCREEN_W))


# Vertical height guides for the PNG come straight from the vendored guide._height_segments
# (COLORED poles/rings/ceiling-box triples) so the Blender template matches the CLI exactly --
# no second copy of the projection here. The viewport WIREFRAME (uncolored verts/edges) is a
# different shape, so it stays as _height_wireframe_blender below.


def _height_wireframe_blender(frame, wall_h):
    """Vertical-guide wireframe in BLENDER coords: poles at floor corners/mid-edges + ceiling box.
    Returns (verts, edges) for a viewport wireframe object so walls can be modelled/painted in 3D."""
    (blx, _a, blz), (brx, _b, brz), (frx, _cc, frz), (flx, _d, flz) = frame.corners_world
    posts = [(blx, blz), (brx, brz), (frx, frz), (flx, flz),
             ((blx + brx) / 2.0, blz), ((flx + frx) / 2.0, flz)]
    ff9 = []
    for (x, z) in posts:                       # base + top of each pole
        ff9 += [(x, 0.0, z), (x, wall_h, z)]
    verts = ff9_verts_to_blender(ff9)
    edges = [(2 * i, 2 * i + 1) for i in range(len(posts))]      # the poles
    tops = [1, 3, 5, 7]                                          # bl/br/fr/fl tops
    edges += [(tops[i], tops[(i + 1) % 4]) for i in range(4)]    # ceiling box
    return verts, edges


# --- Phase 1: viewport guide geometry + background-layer TOML (bpy-free) ------------------
def floor_guide_geometry(c, back_canvas_y, front_canvas_y, nx=6, nz=6):
    """Reference floor grid + key markers for the PAINTED floor, in BLENDER world coords.

    The grid spans the painted-floor frame (scale-1 `to_canvas`, no character offset) so it shows
    where to paint AND where to model the walkmesh. Returns a dict:
      grid_verts : [(x,y,z)...] Blender coords, (nx+1)*(nz+1) points on the floor plane (z=0)
      grid_faces : [(i,j,k,l)...] row-major quad faces
      markers    : [(label, (x,y,z))...] Blender coords (origin / back / front / right / left)
      half_width, zb, zf : the FF9-world frame, for reference
    """
    frame = _floor_frame(c, back_canvas_y, front_canvas_y)
    nx = _grid_nx(c, nx)
    fx, zb, zf = frame.half_width, frame.zb, frame.zf
    xs = [-fx + 2.0 * fx * i / nx for i in range(nx + 1)]
    zs = [zb + (zf - zb) * j / nz for j in range(nz + 1)]
    ff9_grid = [(x, 0.0, z) for z in zs for x in xs]            # row-major by z
    grid_verts = ff9_verts_to_blender(ff9_grid)
    w = nx + 1
    grid_faces = [(j * w + i, j * w + i + 1, j * w + i + 1 + w, j * w + i + w)
                  for j in range(nz) for i in range(nx)]
    czc = (zb + zf) / 2.0
    mk = [("origin", (0.0, 0.0, 0.0)), ("back", (0.0, 0.0, zb)), ("front", (0.0, 0.0, zf)),
          ("right", (fx, 0.0, czc)), ("left", (-fx, 0.0, czc))]
    markers = [(lab, ff9_verts_to_blender([p])[0]) for lab, p in mk]
    wall_verts, wall_edges = _height_wireframe_blender(frame, abs(zb - zf))   # vertical height guides
    return {"grid_verts": grid_verts, "grid_faces": grid_faces, "markers": markers,
            "wall_verts": wall_verts, "wall_edges": wall_edges,
            "half_width": fx, "zb": zb, "zf": zf}


def floor_quad_blender(c, back_canvas_y, front_canvas_y):
    """The 4 floor-frame corners (a flat quad) in Blender world coords (BL, BR, FR, FL).

    Use this to start the walkmesh ON the painted floor so it lines up with the guide grid; the
    artist then reshapes it. Same frame as `floor_guide_geometry` (scale-1 `to_canvas`).
    """
    fr = _floor_frame(c, back_canvas_y, front_canvas_y)
    fx, zb, zf = fr.half_width, fr.zb, fr.zf
    return ff9_verts_to_blender([(-fx, 0, zb), (fx, 0, zb), (fx, 0, zf), (-fx, 0, zf)])


def paint_template_lines(c, back_canvas_y, front_canvas_y, scale=4, nx=8, nz=8):
    """Line segments (in PNG pixels) for a trace-over paint template, bpy-free + testable.

    Returns {"size": (W, H), "grid": [...], "outline": [...], "height": [...], "border": [...]} where
    the canvas is the camera's Range * scale (the FULL painting for a scrolling field) and (x,y) are
    top-left-origin PNG pixels. ``height`` is the vertical perspective guides (poles/rings/ceiling) as
    COLORED (p0, p1, rgba) triples; ``border`` is the canvas safe-frame edge. The bpy operator
    rasterizes these (matching the CLI render_paint_template). The floor fills a scrolling canvas.
    """
    fr = _floor_frame(c, back_canvas_y, front_canvas_y)
    fx, zb, zf = fr.half_width, fr.zb, fr.zf
    S = scale
    nx = _grid_nx(c, nx)
    rw = c.range[0] if c.range and c.range[0] else SCREEN_W
    rh = c.range[1] if c.range and c.range[1] else 448

    def px(x, z):
        cx, cy = cam.to_canvas((x, 0, z), c)
        return (cx * S, cy * S)

    xs = [-fx + 2.0 * fx * i / nx for i in range(nx + 1)]
    zs = [zb + (zf - zb) * j / nz for j in range(nz + 1)]
    grid = [(px(x, zb), px(x, zf)) for x in xs] + [(px(-fx, z), px(fx, z)) for z in zs]
    co = [px(*p) for p in ((-fx, zb), (fx, zb), (fx, zf), (-fx, zf))]
    outline = [(co[i], co[(i + 1) % 4]) for i in range(4)]
    height = guide._height_segments(c, fr, S, abs(zb - zf))      # COLORED (p0, p1, rgba) triples
    W, H = rw * S, rh * S
    border = [((1, 1), (W - 2, 1)), ((W - 2, 1), (W - 2, H - 2)),
              ((W - 2, H - 2), (1, H - 2)), ((1, H - 2), (1, 1))]
    return {"size": (W, H), "grid": grid, "outline": outline, "height": height, "border": border}


def layers_to_toml(layers):
    """Emit the `[[layers]]` TOML block from an ordered list of {image, z, shader?, camera?} (dict or
    (image, z) / (image, z, shader)). A non-empty ``shader`` (e.g. "PSX/FieldMap_Abr_1" for an
    additive light overlay) is emitted so an imported fork's per-depth occlusion + blend survive
    re-export; omit it for plain opaque layers. ``camera`` (an int) ties the layer to one camera in a
    MULTI-camera field (the BG that shows while that camera is active); omit/0 for single-camera."""
    blocks = []
    for L in layers:
        if isinstance(L, dict):
            img, z, shader, cam_id = L["image"], L["z"], L.get("shader"), L.get("camera")
            pos, size = L.get("position"), L.get("size")
        else:
            img, z = L[0], L[1]
            shader = L[2] if len(L) > 2 else None
            cam_id = pos = size = None
        block = f'[[layers]]\nimage = "{img}"\nz = {int(z)}'
        # tight per-tile-depth sub-layers (editable forks) carry an explicit position+size; full-canvas
        # painted layers omit them (build defaults to [0,0] + the camera range). Preserve them on
        # re-export so an imported fork's per-tile OCCLUSION survives the Blender round-trip.
        if size:
            block += (f'\nposition = [{int((pos or (0, 0))[0])}, {int((pos or (0, 0))[1])}]'
                      f'\nsize = [{int(size[0])}, {int(size[1])}]')
        if shader:
            block += f'\nshader = "{shader}"'
        if cam_id:                                   # only emit a non-zero camera (0 is the default)
            block += f'\ncamera = {int(cam_id)}'
        blocks.append(block)
    return "\n".join(blocks)


def cameras_borrow_toml(filenames):
    """Emit a multi-camera `[[camera]]` array, each entry borrowing one camera ``.bgx`` (the exact
    posed camera; the build resolves each `[[camera]]` independently). Index 0 is the default at load.
    A SINGLE camera keeps the existing `[camera] borrow = "camera.bgx"` form (handled in the exporter)."""
    return "\n\n".join(f'[[camera]]\nborrow = "{fn}"' for fn in filenames)


def camera_zones_to_toml(zones):
    """Emit `[[camera_zone]]` blocks from dicts {to_camera, zone:[(x,z)...]}. Each zone is the floor
    area where its camera is active; crossing into it cuts the view to ``to_camera`` (engine SETCAM).
    Zones must NOT overlap (overlapping zones flap). 4 floor corners; point order is free for a zone."""
    blocks = []
    for zdef in zones:
        zone = ", ".join(f"[{int(x)}, {int(z)}]" for (x, z) in zdef["zone"])
        blocks.append(f"[[camera_zone]]\nto_camera = {int(zdef['to_camera'])}\nzone = [{zone}]")
    return "\n\n".join(blocks)


# Owner directive (the field-entry arc): every generated field.toml carries the computed entry-settle
# hold. Byte-for-byte MIRROR of the CLI's extract._ENTRY_SETTLE_LINE -- the add-on is self-contained
# inside Blender (no ff9mapkit import), so the lockstep is pinned by blender/tests instead.
ENTRY_SETTLE_LINE = 'entry_settle = "auto"   # computed hold: the camera settles behind the entry fade\n'


def editable_field_toml(meta, layers, npcs=(), gateways=(), spawn=None, has_links=False):
    """field.toml for an EDITABLE fork re-exported from Blender (a custom scene over a forked real
    field). The camera + per-depth art are the real field's (preserved on export); the walkmesh is
    WORLD-frame (verts render verbatim, NO character offset — that slide is a flat-novel-room hack).
    With a multi-floor seam sidecar present it ships obj+links so a reshape stays connected.

    meta: dict(field_id, field_name, area, text_block, scroll_enabled?). Mirrors the CLI's
    `import --editable` output so a Blender re-export builds identically.
    """
    wm = '[walkmesh]\nobj = "walkmesh.obj"\n'
    if has_links:
        wm += 'links = "walkmesh.links.toml"\n'
    wm += 'frame = "world"   # forked real-field frame: verts are exact, no character shift\n'
    layers_block = (layers_to_toml(layers) + "\n") if layers else ""
    player_block = (player_to_toml(spawn) + "\n") if spawn is not None else "[player]\nspawn = [0, 0]\n"
    npc_block = (npcs_to_toml(npcs) + "\n") if npcs else ""
    gw_block = (gateways_to_toml(gateways) + "\n") if gateways else ""
    scroll = "[camera.scroll]\nenabled = true\n" if meta.get("scroll_enabled") else ""
    name = meta["field_name"]
    return (
        f"# {name} — EDITABLE fork re-exported from Blender (FF9 Map Kit).\n"
        f"# Custom scene over a forked real field: real camera + per-depth art + world-frame walkmesh.\n"
        f"#   ff9mapkit build {name.lower()}.field.toml\n\n"
        f"[field]\n"
        f"id = {meta['field_id']}\n"
        f'name = "{name}"\n'
        f"area = {meta['area']}\n"
        f"{_text_block_line(meta)}\n\n"
        f"[camera]\n"
        f"{ENTRY_SETTLE_LINE}"
        f'borrow = "camera.bgx"\n'
        f"{scroll}\n"
        f"{wm}\n"
        f"{layers_block}\n"
        f"{player_block}\n{npc_block}\n{gw_block}"
    )


# --- Phase 2: content markers (NPC / gateway / player spawn) -> TOML ----------------------
def _toml_str(s):
    """A TOML basic-string literal with the special characters escaped."""
    s = str(s).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t")
    return f'"{s}"'


def marker_floor_pos(world_loc):
    """Blender world location of a floor marker -> FF9 (x, z) ints (FF9 y, the height, is dropped)."""
    fx, _fy, fz = blender_verts_to_ff9([list(world_loc)])[0]
    return (int(round(fx)), int(round(fz)))


def npcs_to_toml(npcs):
    """`[[npc]]` blocks from dicts: {pos:(x,z), name?, preset?, model?, animset?, anims?,
    dialogue?, text_id?}. ``pos`` is required; ``preset`` (e.g. "vivi") OR model/animset/anims."""
    blocks = []
    for n in npcs:
        L = ["[[npc]]"]
        if n.get("name"):
            L.append(f"name = {_toml_str(n['name'])}")
        if n.get("preset"):
            L.append(f"preset = {_toml_str(n['preset'])}")
        else:
            if n.get("model") is not None:
                L.append(f"model = {int(n['model'])}")
            if n.get("animset") is not None:
                L.append(f"animset = {int(n['animset'])}")
            if n.get("anims"):
                L.append("anims = [" + ", ".join(str(int(a)) for a in n["anims"]) + "]")
        L.append(f"pos = [{int(n['pos'][0])}, {int(n['pos'][1])}]")
        if n.get("dialogue"):
            L.append(f"dialogue = {_toml_str(n['dialogue'])}")
        if n.get("text_id") is not None:
            L.append(f"text_id = {int(n['text_id'])}")
        blocks.append("\n".join(L))
    return "\n\n".join(blocks)


def gateways_to_toml(gateways):
    """`[[gateway]]` blocks from dicts: {to, entrance?, zone:[(x,z) x4]}. ``zone`` is the 4 floor
    corners; point ORDER sets the walk-out direction (the q0->q1 edge is walked across on exit)."""
    blocks = []
    for g in gateways:
        zone = ", ".join(f"[{int(x)}, {int(z)}]" for (x, z) in g["zone"])
        L = ["[[gateway]]", f"to = {int(g['to'])}", f"entrance = {int(g.get('entrance', 0))}",
             f"zone = [{zone}]"]
        blocks.append("\n".join(L))
    return "\n\n".join(blocks)


def _set_flag_pair(sf):
    """Normalize a set_flag value (int index, or [idx] / [idx, val]) -> (idx, val)."""
    if isinstance(sf, (list, tuple)):
        return int(sf[0]), (int(sf[1]) if len(sf) > 1 else 1)
    return int(sf), 1


def events_to_toml(events):
    """`[[event]]` blocks from dicts: {name?, zone:[(x,z)...], message?, give_item?:[id,count],
    gil?, set_flag?:(idx or [idx,val]), once?, flag?, requires_flag?, requires_flag_clear?}. A walk-in
    trigger needs a ``zone`` + at least one action (message/give_item/gil/set_flag). Used for the full
    (single-file) form; the two-file split puts ``zone`` in the scene and the rest in the field."""
    blocks = []
    for e in events:
        L = ["[[event]]"]
        if e.get("name"):
            L.append(f"name = {_toml_str(e['name'])}")
        if e.get("zone"):
            zone = ", ".join(f"[{int(x)}, {int(z)}]" for (x, z) in e["zone"])
            L.append(f"zone = [{zone}]")
        if e.get("message"):
            L.append(f"message = {_toml_str(e['message'])}")
        if e.get("give_item"):
            gi = e["give_item"]
            L.append(f"give_item = [{int(gi[0])}, {int(gi[1]) if len(gi) > 1 else 1}]")
        if e.get("gil") is not None:
            L.append(f"gil = {int(e['gil'])}")
        if e.get("set_flag") is not None:
            idx, val = _set_flag_pair(e["set_flag"])
            L.append(f"set_flag = [{idx}, {val}]")
        if e.get("once") is not None:
            L.append(f"once = {'true' if e['once'] else 'false'}")
        if e.get("flag") is not None:
            L.append(f"flag = {int(e['flag'])}")
        if e.get("requires_flag") is not None:
            L.append(f"requires_flag = {int(e['requires_flag'])}")
        if e.get("requires_flag_clear") is not None:
            L.append(f"requires_flag_clear = {int(e['requires_flag_clear'])}")
        blocks.append("\n".join(L))
    return "\n\n".join(blocks)


def player_to_toml(spawn, face=None, arrivals=()):
    """`[player]` block. ``spawn`` is (x, z); ``face`` the optional 0-255 spawn compass; ``arrivals``
    the per-door rows ``{entrance, pos:(x,z)[, face]}`` emitted as ``[[player.arrival]]`` (the arriving
    gateway's ``entrance=`` picks the row; no row = the spawn). Rows sort by entrance for a stable file."""
    L = [f"[player]\nspawn = [{int(spawn[0])}, {int(spawn[1])}]"]
    if face is not None and 0 <= int(face) <= 255:
        L[0] += f"\nface = {int(face)}"
    for a in sorted(arrivals or (), key=lambda r: int(r.get("entrance", 0))):
        row = (f"[[player.arrival]]\nentrance = {int(a['entrance'])}\n"
               f"pos = [{int(a['pos'][0])}, {int(a['pos'][1])}]")
        if a.get("face") is not None and 0 <= int(a["face"]) <= 255:
            row += f"\nface = {int(a['face'])}"
        L.append(row)
    return "\n\n".join(L)


def markers_to_toml(markers):
    """`[[marker]]` blocks from dicts {name, pos:(x,z)} -- named movement waypoints (no logic), so a
    cutscene can ``walk = "<name>"`` instead of raw coords."""
    blocks = []
    for m in markers:
        L = ["[[marker]]"]
        if m.get("name"):
            L.append(f"name = {_toml_str(m['name'])}")
        L.append(f"pos = [{int(m['pos'][0])}, {int(m['pos'][1])}]")
        blocks.append("\n".join(L))
    return "\n\n".join(blocks)


def merge_import_entities(field_cfg, scene_cfg, kind):
    """Merge a field.toml entity list (logic) with a scene.toml one (positions), for RE-CREATING Blender
    markers on import (the inverse of the export split) -- through the build's own join
    (vendor/entityjoin), so Blender shows what the build ships. A CLI import (no scene.toml) keeps the
    field.toml's own inline ``pos``/``zone``. A field row with no ``name`` comes back with ``row`` = its
    index in the field.toml list: the only key it has, which the marker keeps and the export writes back
    (an imported fork's gateways are all unnamed). Returns a list of merged dicts."""
    field_list = [e for e in (field_cfg.get(kind, []) or []) if isinstance(e, dict)]
    out = entityjoin.merge_entities(field_list, (scene_cfg or {}).get(kind, []))
    for i, e in enumerate(field_list):          # the join keeps the field rows first, in order
        if e.get("name") is None:
            out[i]["row"] = i
    return out


# --- Two-file split (Godot-style): scene.toml (spatial, Blender-owned) + field.toml (logic, yours) -
def marker_key_props(entity):
    """The custom props Import Field stamps on a marker so its export can find the field.toml row again:
    ``ff9_name``, and ``ff9_row`` for a row with no name (vendor/entityjoin). Nothing is invented for an
    unnamed row -- an invented name joins nothing, so the build would APPEND the marker beside it."""
    props = {}
    if entity.get("name") is not None:
        props["ff9_name"] = entity["name"]
    if entityjoin.row_key(entity) is not None:
        props["ff9_row"] = int(entity["row"])
    return props


def marker_join_keys(props):
    """The join keys Export writes for a marker, read from its custom props (a Blender object or any
    ``.get``-able): ``name`` from ``ff9_name``, ``row`` from ``ff9_row``. Every marker kind carries both
    -- a gateway once dropped its name here, so even a NAMED door re-exported as a second, ``to``-less one."""
    out = {}
    nm = props.get("ff9_name")
    if nm:
        out["name"] = nm
    r = props.get("ff9_row")
    if isinstance(r, int) and not isinstance(r, bool) and r >= 0:
        out["row"] = r
    return out


def stub_row_keys(entities, in_stub=True):
    """Re-key collected markers for a FRESH field.toml stub (no field.toml on disk, e.g. a new Blender
    project, or one deleted after an import): a stale ``row`` would index a file that is gone. Rows the
    stub writes (``in_stub``) without a name get ``row`` = their index in the stub's list, so both files
    agree by construction; named rows and scene-only kinds (``in_stub=False``) carry no ``row``."""
    out = []
    for i, e in enumerate(entities):
        d = {k: v for k, v in e.items() if k != "row"}
        if in_stub and not d.get("name"):
            d["row"] = i
        out.append(d)
    return out


def _entity_key_lines(kind, e):
    """The ``[[kind]]`` header + join key(s) of one scene block: ``row`` (the field.toml index of an
    UNNAMED row -- see vendor/entityjoin) and/or ``name``."""
    L = [f"[[{kind}]]"]
    if entityjoin.row_key(e) is not None:
        L.append(f"row = {int(e['row'])}")
    if e.get("name"):
        L.append(f"name = {_toml_str(e['name'])}")
    return L


def _entity_scene_blocks(npcs=(), gateways=(), events=(), markers=()):
    """Spatial-only entity blocks for scene.toml: the join key (``name``, or ``row`` for a field.toml row
    that has no name) + ``pos`` / ``zone``. The logic -- dialogue/conditions/target/actions -- lives in
    the field.toml. Markers are spatial-only (named points), so they live ENTIRELY here."""
    out = []
    for m in markers:
        L = _entity_key_lines("marker", m)
        L.append(f"pos = [{int(m['pos'][0])}, {int(m['pos'][1])}]")
        out.append("\n".join(L))
    for n in npcs:
        L = _entity_key_lines("npc", n)
        L.append(f"pos = [{int(n['pos'][0])}, {int(n['pos'][1])}]")
        out.append("\n".join(L))
    for g in gateways:
        zone = ", ".join(f"[{int(x)}, {int(z)}]" for (x, z) in g["zone"])
        L = _entity_key_lines("gateway", g)
        L.append(f"zone = [{zone}]")
        out.append("\n".join(L))
    for e in events:
        zone = ", ".join(f"[{int(x)}, {int(z)}]" for (x, z) in e["zone"])
        L = _entity_key_lines("event", e)
        L.append(f"zone = [{zone}]")
        out.append("\n".join(L))
    return "\n\n".join(out)


def scene_toml(field_name, scene_body, npcs=(), gateways=(), spawn=None, events=(), markers=(),
               spawn_face=None, arrivals=()):
    """The Blender-owned spatial overlay ``<field>.scene.toml``: the path-specific ``scene_body``
    (``[camera]`` / ``[walkmesh]`` / ``[[layers]]`` text) + ``[player]`` (spawn + facing + per-door
    arrival markers) + each entity's join key (name, or row) + pos/zone + named movement markers.
    OVERWRITTEN on every export; holds no logic, so re-exporting can't clobber your script. NOTE the build merge is
    scene-wins-per-KEY on [player]: arrival markers here own the WHOLE table (a field.toml table is
    replaced); with no arrival markers the field.toml's rows survive."""
    parts = [f"# {field_name} -- SCENE (spatial; Blender-owned, overwritten on export).",
             f"# Logic (dialogue/conditions/events) is in {field_name.lower()}.field.toml.",
             scene_body.strip()]
    if spawn is not None:
        parts.append(player_to_toml(spawn, face=spawn_face, arrivals=arrivals))
    eb = _entity_scene_blocks(npcs, gateways, events, markers)
    if eb:
        parts.append(eb)
    return "\n\n".join(p for p in parts if p) + "\n"


def _text_block_line(meta):
    """``text_block = N`` when the author chose one; otherwise a commented hint. Left out, the kit gives the
    field its OWN text block (its id) -- the safe default. A real block (the old 1073 default) would write
    this room's dialogue over a real location's."""
    tb = meta.get("text_block")
    if tb:
        return f"text_block = {int(tb)}"
    return "# text_block = <id>   # left out: the field's own id (a real block would overwrite that place's dialogue)"


def field_logic_stub(meta, npcs=(), gateways=(), events=()):
    """The user-owned logic file ``<field>.field.toml``, scaffolded ONCE (Blender will not overwrite an
    existing one). ``[field]`` + per-entity logic by name (NPC preset/dialogue, gateway target, event
    actions) + hints for story conditions. Zones/positions live in the scene file, merged by name."""
    nm = meta["field_name"]
    L = [f"# {nm} -- LOGIC (yours; Blender will NOT overwrite this file once it exists).",
         f"# Placement (camera/walkmesh/positions) is in {nm.lower()}.scene.toml, merged by name.",
         f"#   ff9mapkit build {nm.lower()}.field.toml",
         "", "[field]", f"id = {meta['field_id']}", f'name = "{nm}"', f"area = {meta['area']}",
         _text_block_line(meta)]
    if meta.get("borrow_bg"):
        L.append(f'borrow_bg = "{meta["borrow_bg"]}"')
    L.append("")
    for n in npcs:
        L.append("[[npc]]")
        if n.get("name"):
            L.append(f"name = {_toml_str(n['name'])}")
        # model is LOGIC, not spatial -- set it HERE (not in the Blender marker). preset = a character
        # name ("vivi") OR model = <id>. Omit it and the NPC CLONES THE PLAYER model (e.g. Zidane).
        L.append(f"preset = {_toml_str(n['preset'])}" if n.get("preset")
                 else '# preset = "vivi"   # or: model = <id>. Omit -> clones the player (e.g. Zidane)')
        L.append(f"dialogue = {_toml_str(n.get('dialogue') or '...')}")
        L.append("# requires_flag = 8712  # gate this NPC on a story flag (appears when set; custom flags start at 8712)")
        L.append("")
    for g in gateways:
        L.append("[[gateway]]")
        if g.get("name"):
            L.append(f"name = {_toml_str(g['name'])}")
        L.append(f"to = {int(g.get('to', 100))}")
        L.append(f"entrance = {int(g.get('entrance', 0))}")
        L.append("# requires_flag = 8712  # a locked door (opens when the flag is set)")
        L.append("")
    if events:
        L.append("# --- events (zone set in the scene; actions here, joined by name) ---")
        for e in events:
            L.append("[[event]]")
            if e.get("name"):
                L.append(f"name = {_toml_str(e['name'])}")
            # always emit an action so the merged event is buildable (message defaults to a placeholder)
            if e.get("set_flag") is not None:
                idx, val = _set_flag_pair(e["set_flag"])
                L.append(f"set_flag = [{idx}, {val}]")
            L.append(f"message = {_toml_str(e.get('message') or '...')}")
            if e.get("once") is not None and not e["once"]:
                L.append("once = false")
            L.append('# give_item = ["Potion", 1]  # optional: item (name or id) + count')
            L.append("# gil = 1000             # optional: gil reward (negative charges)")
            L.append("# requires_flag = 8712   # only fire when a story flag is set")
            L.append("")
    else:
        L += ["# --- events / story (text-authored; zone set in the scene, logic here) ---",
              '# [[event]]', '# name = "lever"', '# set_flag = [8712, 1]   # custom story flags start at 8712',
              '# message = "click"']
    # dialogue choice (talk to an NPC -> a menu -> branch); attaches to an [[npc]] by name. Author it
    # here or in `ff9mapkit edit`. Cancel/B picks the LAST option; give_item takes a name or id.
    L += ["", "# --- dialogue choice (talk -> menu -> branch); attach to an [[npc]] by name ---",
          '# [[choice]]', '# npc = "Vivi"', "# prompt = \"What'll it be?\"",
          '# [[choice.options]]', '# text = "A Potion (-100 gil)"', '# reply = "Here you go!"',
          '# give_item = ["Potion", 1]', '# gil = -100',
          '# [[choice.options]]', '# text = "Nothing."   # Cancel/B picks the last option']
    return "\n".join(L) + "\n"


# --- walkmesh SURFACES: the triangle attribute byte (footstep surfaces + door strips) -----
# Each FF9 walkmesh triangle's u16 triFlags has a high ATTRIBUTE byte the engine reads in three bits: 0x10 the
# alternate footstep, 0x80 closed to the player, 0x40 closed to NPCs (0x20 marks a normal footstep in stock data;
# nothing reads it). The low byte is the engine's own state, always shipped as 0x01. In Blender the value lives on
# the walkmesh as an INT FACE attribute holding the whole u16; 0 is RESERVED for "unset" -- the kit's default, which
# is the donor's carried attribute on a fork and plain 0x0001 on a novel field -- and is never written. A real value
# always ends in 01, so it is never 0. The material slots stay the FLOORS (`o floor_<slot>`), so the attribute is a
# separate channel. Export writes a tagged face as `usemtl ff9_tri_<hex4>` (vendor/bgi.py parses it; a tag beats the
# kit's fork carry), and nothing at all for a mesh with no tagged face, so those outputs are unchanged.
TRI_FLAGS_ATTR = "ff9_tri_flags"                 # INT, FACE domain
SURFACE_PREVIEW_ATTR = "ff9_surface_preview"     # FLOAT_COLOR, CORNER domain (Solid shading > Attribute shows it)
SURFACE_UNTAGGED_MTL = "ff9_kit_default"         # a non-kit `usemtl`: ends a tag run before untagged faces

# the kit's attribute bits and its [[surface]] vocabulary (ff9mapkit/build.py SURFACE_FOOTSTEP / SURFACE_BLOCKS;
# the add-on cannot import the kit inside Blender, so blender/tests/test_surfaces.py pins these to it)
TRI_ATTR_CPC = 0x80                              # closed to the player
TRI_ATTR_NPC = 0x40                              # closed to NPCs
TRI_ATTR_STEP1 = 0x20                            # the normal-footstep marker (no engine reader)
TRI_ATTR_STEP2 = 0x10                            # the alternate footstep
TRI_LOW_ACTIVE = 0x01
SURFACE_FOOTSTEP = {"alt": (TRI_ATTR_STEP2, TRI_ATTR_STEP1), "normal": (TRI_ATTR_STEP1, TRI_ATTR_STEP2)}   # (set, clear)
SURFACE_BLOCKS = {"player": (TRI_ATTR_CPC, TRI_ATTR_NPC), "npc": (TRI_ATTR_NPC, TRI_ATTR_CPC),
                  "both": (TRI_ATTR_CPC | TRI_ATTR_NPC, 0), "none": (0, TRI_ATTR_CPC | TRI_ATTR_NPC)}

# the panel's buttons: (id, label, tooltip, (table, key) or None for CLEAR)
SURFACE_ACTIONS = (
    ("FOOT_NORMAL", "Normal", "Footstep: the actor's normal footstep sound (stock 0x2001)",
     (SURFACE_FOOTSTEP, "normal")),
    ("FOOT_ALT", "Alternate", "Footstep: the actor's ALTERNATE footstep sound -- a wooden bridge, a rug "
     "(stock 0x1001; set [player] footstep_alt so it sounds different)", (SURFACE_FOOTSTEP, "alt")),
    ("BLOCK_PLAYER", "Player", "Closed to the player: a door strip he cannot step onto; NPCs and his own "
     "scripted walks still cross it (stock 0xA001)", (SURFACE_BLOCKS, "player")),
    ("BLOCK_NPC", "NPCs", "Closed to NPCs: every actor but the player is kept off it", (SURFACE_BLOCKS, "npc")),
    ("BLOCK_BOTH", "Both", "Closed to the player AND to NPCs", (SURFACE_BLOCKS, "both")),
    ("BLOCK_NONE", "Open", "Open to everyone: clears both closed bits, keeps the footstep", (SURFACE_BLOCKS, "none")),
    ("CLEAR", "Clear (kit default)", "Unmark: the face ships untagged, so the build decides -- a fork's carried "
     "donor attribute, else plain", None),
)
_SURFACE_ACTION = {a[0]: a for a in SURFACE_ACTIONS}


def tri_flags_value(v) -> int:
    """A stored face value as the u16 the kit ships: 0 (or negative) = unset -> 0; otherwise the attribute byte with
    the engine's low state byte forced to 0x01 (the kit refuses an authored low byte, bgi.parse_tri_tag)."""
    v = int(v or 0)
    if v <= 0:
        return 0
    return (v & 0xFF00) | TRI_LOW_ACTIVE


def walkmesh_tri_flags(bgi_bytes):
    """Each triangle's triFlags, in the SAME order as `bgi_walkmesh_to_blender` faces, as the face attribute stores
    it: the donor's attribute byte with the low byte 0x01 (stock's walkmesh-animation frames carry 0x02/0x03 there;
    the kit never ships them) -- so an imported face is never 0, which stays free to mean "unset"."""
    wm = bgi.BgiWalkmesh.from_bytes(bgi_bytes)
    return [((int(t.tri_flags) >> 8) & 0xFF) << 8 | TRI_LOW_ACTIVE for t in wm.tris]


def apply_surface(flags, action) -> int:
    """The face value after one panel action (:data:`SURFACE_ACTIONS`). CLEAR returns 0 (unset). Any other action
    keeps the attribute bits it does not set, exactly as a kit ``[[surface]]`` row does; an unset face starts
    from plain 0x0001 (bgi.build's default)."""
    if action not in _SURFACE_ACTION:
        raise ValueError(f"unknown surface action {action!r} (one of {', '.join(_SURFACE_ACTION)})")
    spec = _SURFACE_ACTION[action][3]
    if spec is None:
        return 0
    table, key = spec
    set_bits, clear_bits = table[key]
    cur = tri_flags_value(flags) or TRI_LOW_ACTIVE
    attr = ((cur >> 8) & ~clear_bits | set_bits) & 0xFF
    return (attr << 8) | TRI_LOW_ACTIVE


def surface_label(flags) -> str:
    """A short human description of a face value ("alternate footstep, closed to the player")."""
    v = tri_flags_value(flags)
    if not v:
        return "unset (kit default)"
    a = v >> 8
    parts = ["alternate footstep" if a & TRI_ATTR_STEP2 else "normal footstep"]
    closed = [w for bit, w in ((TRI_ATTR_CPC, "the player"), (TRI_ATTR_NPC, "NPCs")) if a & bit]
    if closed:
        parts.append("closed to " + " and ".join(closed))
    return ", ".join(parts)


# preview colours (linear RGBA): the closed bits pick the hue, an alternate footstep tints it amber
_SURF_UNSET = (0.10, 0.10, 0.10, 1.0)
_SURF_OPEN = (0.80, 0.80, 0.80, 1.0)
_SURF_ALT = (1.00, 0.55, 0.05, 1.0)
_SURF_CLOSED = {TRI_ATTR_CPC: (0.85, 0.05, 0.05, 1.0), TRI_ATTR_NPC: (0.05, 0.25, 0.95, 1.0),
                TRI_ATTR_CPC | TRI_ATTR_NPC: (0.65, 0.05, 0.85, 1.0)}
# The Surfaces panel's text. Every line is <= SURFACE_LINE_MAX characters: Blender middle-truncates a label wider than
# the sidebar ("the field.toml shi...gi byte for byte" at the default width -- caught in a real UI screenshot, which a
# recording stand-in cannot show). blender/tests/test_surfaces.py enforces the width.
SURFACE_LINE_MAX = 32
SURFACE_LEGEND = ("grey = open · black = unset",
                  "amber = alternate footstep",
                  "red / blue / purple = closed to",
                  "player / NPCs / both",
                  "(amber-tinted: + alt footstep)")
SURFACE_VERBATIM_WARNING = ("Ships [walkmesh] bgi as is:",
                            "marks here never reach a build.",
                            "To mark: switch [walkmesh] to",
                            "obj = \"walkmesh.obj\" (see its",
                            "comment), then Import again.")
SURFACE_BORROW_WARNING = ("BG-borrow ships the donor's",
                          "walkmesh: marks here never",
                          "reach the build. To mark one:",
                          "ff9mapkit import --editable")
SURFACE_HINT = "Edit Mode: select faces, mark."


def surface_preview_color(flags):
    """The preview colour (linear RGBA) of a face value -- see :data:`SURFACE_LEGEND`."""
    v = tri_flags_value(flags)
    if not v:
        return _SURF_UNSET
    a = v >> 8
    closed = a & (TRI_ATTR_CPC | TRI_ATTR_NPC)
    alt = bool(a & TRI_ATTR_STEP2)
    if not closed:
        return _SURF_ALT if alt else _SURF_OPEN
    base = _SURF_CLOSED[closed]
    if not alt:
        return base
    return tuple(round(0.6 * b + 0.4 * t, 4) for b, t in zip(base[:3], _SURF_ALT[:3])) + (1.0,)


def _face_tags(tri_faces, tri_flags):
    """Per face its ``usemtl`` tag name, or None for an untagged face (0 / no attribute)."""
    if tri_flags is None:
        return [None] * len(tri_faces)
    if len(tri_flags) != len(tri_faces):
        raise ValueError(f"tri_flags has {len(tri_flags)} entries for {len(tri_faces)} faces")
    return [bgi.tri_tag(v) if v else None for v in (tri_flags_value(f) for f in tri_flags)]


def mesh_to_ff9_obj(world_verts, tri_faces, floor_ids=None, tri_flags=None):
    """Wavefront .obj text for a Blender mesh (world verts + triangle faces), in FF9 coords.

    With per-face ``floor_ids`` (distinct ids => a multi-level walkmesh), emit one ``o floor_<id>``
    group per floor so ``ff9mapkit build`` (load_obj_floors) reconstructs the floors. A single floor
    or ``floor_ids=None`` writes a flat face list, unchanged.

    ``tri_flags`` (per face, the ``ff9_tri_flags`` face attribute; 0 = unset) writes each tagged face under a
    ``usemtl ff9_tri_<hex4>`` line: one line per run of equal tags, repeated at the start of every ``o`` group (an
    ``o`` does not end a ``usemtl`` in OBJ, but a reader that splits groups keeps its tag), and a
    ``usemtl ff9_kit_default`` line ending a run before untagged faces. A mesh with no tagged face writes no
    ``usemtl`` line at all, byte for byte the old output.
    """
    tags = _face_tags(tri_faces, tri_flags)
    fv = flip_walkmesh_y(blender_verts_to_ff9(world_verts))   # render->build (inverse of the import flip)
    lines = ["# ff9mapkit walkmesh (FF9 world coords; y=0 floor)"]
    for (x, y, z) in fv:
        lines.append(f"v {x:.4f} {y:.4f} {z:.4f}")
    active = None                                 # the tag a reader holds for the next face

    def face(i, group_start):
        nonlocal active
        want = tags[i]
        if want is not None and (want != active or group_start):
            lines.append(f"usemtl {want}")
            active = want
        elif want is None and active is not None:
            lines.append(f"usemtl {SURFACE_UNTAGGED_MTL}")
            active = None
        a, b, cc = tri_faces[i]
        lines.append(f"f {a + 1} {b + 1} {cc + 1}")         # .obj is 1-based

    if floor_ids and len(set(floor_ids)) > 1:
        order = []
        for fid in floor_ids:
            if fid not in order:
                order.append(fid)
        for fid in order:
            lines.append(f"o floor_{fid}")
            start = True
            for i, f in enumerate(floor_ids):
                if f == fid:
                    face(i, start)
                    start = False
    else:
        for i in range(len(tri_faces)):
            face(i, i == 0)
    return "\n".join(lines) + "\n"


def mesh_to_bgi_bytes(world_verts, tri_faces, floor_ids=None, tri_flags=None):
    """.bgi.bytes for a Blender mesh (world verts + triangle faces).

    Distinct per-face ``floor_ids`` => a multi-floor WORLD-frame walkmesh (bgi.build, org=0, every
    floor.org=0 -- the verts render verbatim); a single floor uses the flat builder. Blender's face order
    may interleave the material slots; bgi.build regroups the triangles floor by floor (the engine's
    floor-major law), so this has the OBJ route's topology and floor partition (:func:`mesh_to_ff9_obj` +
    ``ff9mapkit build``) -- byte-equal for integer coordinates, while a coordinate that the OBJ's ``.4f``
    text rounds across a .5 boundary can land one unit apart. ``tri_flags`` stamps each tagged face's
    triFlags as the OBJ route's ``usemtl`` tags do (untagged faces keep the builder's 0x0001).
    """
    tags = _face_tags(tri_faces, tri_flags)                  # validates the length
    fv = flip_walkmesh_y(blender_verts_to_ff9(world_verts))   # render->build (inverse of the import flip)
    if floor_ids and len(set(floor_ids)) > 1:
        mesh = bgi.build(fv, list(tri_faces), floor_ids=list(floor_ids))
    else:
        mesh = bgi.build_flat(fv, list(tri_faces))
    if any(t is not None for t in tags):
        bgi.apply_face_flags(mesh, [tri_flags_value(f) or None for f in tri_flags])
    return mesh.to_bytes()


# --- battle map (3D BBG geometry) <-> Blender mesh data (bpy-free) ------------------------
# A battle background's geometry is Unity-space verts/normals/uvs grouped as Group_0/2/4/8 (see
# battle/fbx.py). Unity is y-up like FF9 field world, so we REUSE the field's y<->z map (M_FB) to put
# the ground flat in Blender's z-up viewport. import (groups->Blender) and export (Blender->groups) are
# exact inverses for vertex positions/uvs/topology, so an UNCHANGED map round-trips; reshaped meshes get
# Blender-recomputed normals on export (the kit-level parse_fbx<->emit_fbx is the byte-exact round-trip).

def battle_unity_to_blender(verts):
    """Unity battle-space verts/dirs -> Blender (same linear y<->z map as the field walkmesh)."""
    return ff9_verts_to_blender(verts)


def battle_blender_to_unity(verts):
    """Blender verts/dirs -> Unity battle space (inverse of battle_unity_to_blender)."""
    return blender_verts_to_ff9(verts)


def group_to_blender_meshdata(group):
    """One BBG `group` (battle/fbx.py shape) -> plain data for building a Blender mesh object:
        {name, verts(Blender), faces:[(a,b,c)], face_material:[slot], materials:[tex stems], uvs:[per-vtx]}
    All submeshes' triangles are concatenated into one mesh; each submesh becomes one material slot (its
    texture), so the slot index per face records which submesh a triangle belongs to (for re-export)."""
    bverts = [list(v) for v in battle_unity_to_blender(group["verts"])]
    faces, face_material, materials = [], [], []
    for si, sm in enumerate(group.get("submeshes", [])):
        materials.append(sm.get("texture"))
        for tri in sm["tris"]:
            faces.append(tuple(tri))
            face_material.append(si)
    return {"name": group["name"], "verts": bverts, "faces": faces,
            "face_material": face_material, "materials": materials,
            "uvs": [list(uv) for uv in group.get("uvs", [])]}


def blender_meshdata_to_group(name, bverts, faces, face_material, materials, uvs, normals=None):
    """Inverse: Blender mesh data -> a BBG `group`. ``materials`` = texture stem per material slot;
    ``face_material`` = slot index per face; ``uvs`` per-vertex; optional per-vertex ``normals`` (Blender
    coords, mapped to Unity + emitted). Faces are regrouped into one submesh per material slot (slot order
    kept; empty slots dropped). The name should already be a Group_0/2/4/8 string."""
    uverts = [list(v) for v in battle_blender_to_unity(bverts)]
    un = [list(n) for n in battle_blender_to_unity(normals)] if normals else None
    submeshes = []
    for si, tex in enumerate(materials):
        tris = [list(faces[fi]) for fi, fm in enumerate(face_material) if fm == si]
        if tris:
            submeshes.append({"texture": tex, "tris": tris})
    return {"name": name, "verts": uverts, "normals": un,
            "uvs": [list(uv) for uv in uvs], "submeshes": submeshes}


# --------------------------------------------------------------------------- model edit loop (CLI command)
# Same pattern as Export Field -> `ff9mapkit build`: the add-on exports the .glb and REPORTS the command the
# user runs; it never runs the toolkit itself. These bpy-free helpers build + format that command (tested).

def model_import_argv(glb: str, mod_folder: str, *, like=None, model_id=None,
                      no_anims: bool = False, game=None) -> list:
    """The `ff9mapkit model-import <glb> --deploy <mod> [--like] [--id] [--no-anims] [--game]` argv the add-on
    hands the user after Export Model (the toolkit does the p0data work)."""
    argv = ["model-import", str(glb), "--deploy", str(mod_folder)]
    if like:
        argv += ["--like", str(like)]
    if model_id is not None:
        argv += ["--id", str(model_id)]
    if no_anims:
        argv += ["--no-anims"]
    if game:
        argv += ["--game", str(game)]
    return argv


def quote_cmd(argv) -> str:
    """Join an argv into a copy-pasteable command line, double-quoting any token with a space (Windows-friendly
    -- unlike shlex.join's POSIX single-quotes) so a path like C:/Program Files/... survives the paste."""
    out = []
    for a in argv:
        a = str(a)
        out.append(f'"{a}"' if (" " in a or "\t" in a) else a)
    return " ".join(out)

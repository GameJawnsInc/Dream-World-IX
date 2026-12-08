"""EXPERIMENTAL: turn an arbitrary image into a walkable FF9 field.

Feed an image + a hand-traced FLOOR polygon (in canvas pixels) and this synthesizes a deployable
field project: the image becomes the painted background, the floor polygon is UN-PROJECTED onto the
world ground plane into a walkmesh, and a vanilla FF9 camera ties them together. Optional foreground
cut-out PNGs become occluder overlays so the character walks *behind* near objects.

This is the MVP vertical slice of the researched design (project-ff9-image-to-field memory): a
Pillow-only, hand-mask path with a FIXED camera pitch. The one genuinely new piece of math is the
floor un-projection, which — because FF9's field projection is PERSPECTIVE (not orthographic) and we
target a single plane — is a closed-form projective HOMOGRAPHY (one 3x3 per camera, verified to
round-trip ``cam.to_canvas`` to ~2e-12 world units). Everything downstream (the camera synth, the
.bgi walkmesh codec, the .bgx overlay writer, deploy) is existing, in-game-proven machinery.

CRITICAL correctness fact: the un-projection uses ``cam.inv3(R_view)``, NEVER ``transpose(R_view)`` —
R_view is non-orthonormal because the k=14/15 vertical squash is baked into it; a transpose injects
~7% (hundreds of world units) of error.
"""
from __future__ import annotations

import math
from pathlib import Path

from .scene import cam as _cam
from .scene import guide as _guide

CANVAS_W, CANVAS_H = 384, 448
UPSCALE = 4                                    # painted layer PNGs are 4x the logical canvas
COLLISION_OUTSET = 48.0                        # COLLISION_RADIUS_W: extend the mesh so the player centre reaches the edge
DEFAULT_PITCH = 26.0                           # a vanilla FF9 3/4 pitch (room band 6-48)
DEFAULT_FOV = 42.0
DEFAULT_DISTANCE = 3000.0
Z_BASE = 4000                                  # far overlay Z for the opaque background
Z_FOREGROUND = 500                             # a near occluder (smaller Z = drawn in front of the actor)
CONTACT_Z_BIAS = 2                             # anchored occluder: keep the actor on top AT the contact line

# Regenerate-merge ownership (the floorplan merge's grammar on the trace lane). The generator's
# OWN region rows carry a prefix no hand/Place row mints, because ownership must be DECIDABLE:
# a regenerate has to both DELETE its own stale doors and KEEP yours, and a name like "door0"
# is minted by the Place tab too (floorplan.py's door_to_ lesson, restated here).
TRACED_GATEWAY_PREFIX = "traced_door"
TRACED_EVENT_PREFIX = "traced_zone"
GENERATED_TABLES = frozenset({"field", "camera", "walkmesh", "player", "layers",
                              "gateway", "event"})
# What the generator itself writes on a region row. A traced_ row is regenerated WHOLE, so any
# other key on one (a reward, a flag gate -- added in the Editor) does not survive; the merge
# names each one it drops. (They cannot simply be carried over: traced_ names are positional,
# so after a session region is deleted "traced_door0" is a DIFFERENT door, and its predecessor's
# reward would be grafted onto it.)
_GEN_ROW_KEYS = {"gateway": ("name", "to", "entrance", "zone"), "event": ("name", "message", "zone")}
_GEN_ROW_VALUES = {"gateway": (("to", None), ("entrance", 0)), "event": (("message", None),)}


class ImageFieldError(ValueError):
    pass


# ----------------------------------------------------------------- the homography (the new math)
def click_ray(cam: _cam.Cam, pt) -> tuple:
    """The world-frame camera ray under a canvas pixel -> ``(origin C, direction)``.

    THE one owner of the canvas-frame fold: subtract the camera's GTE centerOffset and the
    half-extents (the exact inverse of ``cam.to_canvas``), then pull the pixel through
    ``inv3(R_view)`` — NEVER a transpose (R_view carries the k=14/15 squash; a transpose is ~7%
    of vertical error). Kit cameras have offset (0,0); REAL imported cameras carry a nonzero one
    (map158's [26, 400] round-tripped 400.8 px wrong before the fold — the census's catch), and
    **277 of 741 real cameras have one**, so every ray construction must come from here —
    the plane inverse (:func:`unproject_floor`) and the walkmesh raycast
    (:func:`click_to_surface`) both do."""
    d = _cam.decompose(cam)
    Minv = _cam.inv3(d["R_view"])
    W, H, D = cam.range[0], cam.range[1], cam.proj
    ox, oy = cam.centerOffset
    ray = _cam.mv(Minv, (pt[0] - ox - W / 2.0, H / 2.0 + oy - pt[1], D))
    return d["C"], ray


def unproject_floor(cam: _cam.Cam, contour_px) -> list:
    """Un-project a canvas-pixel floor polygon onto the world ground plane Y=0 -> [(X, Z), ...].

    The plane-induced inverse of FF9's perspective projection: for each pixel we shoot
    :func:`click_ray` and intersect the y=0 plane. Raises :class:`ImageFieldError` if any vertex
    lands at or above the horizon (where the ray is parallel to the floor and the inverse blows
    up). For AUTHORING new geometry from art this plane form is the ceiling (THE PLANE LAW);
    placement onto an EXISTING walkmesh uses :func:`click_to_surface` instead."""
    out = []
    for i, (cx, cy) in enumerate(contour_px):
        C, ray = click_ray(cam, (cx, cy))
        if ray[1] == 0:
            raise ImageFieldError(f"floor vertex {i} ({cx:.0f},{cy:.0f}) is on the horizon line")
        s = -C[1] / ray[1]
        if s <= 0:
            hy = _cam.horizon_canvas_y(cam)
            raise ImageFieldError(
                f"floor vertex {i} (canvas y={cy:.0f}) is at/above the horizon (y={hy:.0f}) for this "
                f"camera — trace the floor BELOW the horizon, or steepen the pitch")
        out.append((C[0] + s * ray[0], C[2] + s * ray[2]))
    return out


def _ray_tri(orig, ray, a, b, c):
    """Möller–Trumbore: the ray parameter s where ``orig + s*ray`` meets triangle (a, b, c),
    else None. s > 0 only (a hit behind the camera is not under the pixel)."""
    e1 = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
    e2 = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
    p = (ray[1] * e2[2] - ray[2] * e2[1], ray[2] * e2[0] - ray[0] * e2[2],
         ray[0] * e2[1] - ray[1] * e2[0])
    det = e1[0] * p[0] + e1[1] * p[1] + e1[2] * p[2]
    if abs(det) < 1e-12:
        return None
    t = (orig[0] - a[0], orig[1] - a[1], orig[2] - a[2])
    u = (t[0] * p[0] + t[1] * p[1] + t[2] * p[2]) / det
    if u < -1e-9 or u > 1 + 1e-9:
        return None
    q = (t[1] * e1[2] - t[2] * e1[1], t[2] * e1[0] - t[0] * e1[2], t[0] * e1[1] - t[1] * e1[0])
    v = (ray[0] * q[0] + ray[1] * q[1] + ray[2] * q[2]) / det
    if v < -1e-9 or u + v > 1 + 1e-9:
        return None
    s = (e2[0] * q[0] + e2[1] * q[1] + e2[2] * q[2]) / det
    return s if s > 1e-9 else None


def click_to_surface(cam: _cam.Cam, tris, pt) -> dict:
    """Canvas click -> the VISIBLE point of a world-frame triangle soup under it (Rung 3's
    conversion: placement onto an EXISTING walkmesh, exact on slopes — benched to 1.7e-11u on
    the most-sloped real fields, ``studies/click-authoring/raycast_bench.py``).

    ``tris`` = ``[((x,y,z), (x,y,z), (x,y,z)), ...]``. Returns ``{"pos", "tri", "hits"}`` where
    ``hits`` is every intersection nearest-first ``[(s, tri_index, (x,y,z)), ...]`` — a stacked
    walkmesh (a bridge over a floor) yields several, and the FIRST is what the author actually
    sees under the pixel; callers surface the rest for disambiguation. Raises
    :class:`ImageFieldError` when no triangle lies under the click. The accepted hit re-projects
    through ``cam.to_canvas`` back onto the click (the same tripwire as :func:`click_to_world`)."""
    orig, ray = click_ray(cam, tuple(pt))
    hits = []
    for i, (a, b, c) in enumerate(tris):
        s = _ray_tri(orig, ray, a, b, c)
        if s is not None:
            hits.append((s, i, (orig[0] + s * ray[0], orig[1] + s * ray[1],
                                orig[2] + s * ray[2])))
    if not hits:
        raise ImageFieldError(
            f"no walkmesh under the click ({pt[0]:.1f},{pt[1]:.1f}) — the walkable area does "
            f"not reach this pixel")
    hits.sort(key=lambda h: h[0])
    pos = hits[0][2]
    cx, cy = _cam.to_canvas(pos, cam)
    err = math.hypot(cx - pt[0], cy - pt[1])
    if err > CLICK_ROUNDTRIP_TOL:
        raise ImageFieldError(
            f"click ({pt[0]:.1f},{pt[1]:.1f}) hits the walkmesh at ({pos[0]:.0f},{pos[1]:.0f},"
            f"{pos[2]:.0f}) but that point re-projects to canvas ({cx:.1f},{cy:.1f}) — {err:.2f} px "
            f"off. The camera's ray is not consistent with its forward projection")
    return {"pos": pos, "tri": hits[0][1], "hits": hits}


def mesh_world_tris(mesh) -> tuple:
    """A walkmesh (``scene.bgi.BgiWalkmesh`` or anything duck-shaped like one) -> the
    ``(render_frame_triangles, floor_index_per_triangle)`` pair :func:`click_to_surface`
    consumes.

    ★ **THE Y-FLIP: the engine negates walkmesh Y before the GTE** (Memoria WalkMesh.cs:54), so
    the frame ``cam.to_canvas`` projects — the frame the ART shows and the actor walks — is
    ``(x, -y, z)`` of ``world_verts`` (= vert + orgPos + floor.org). ``world_verts`` itself
    stays pre-flip (the BUILD ships it verbatim); the flip lives ONLY at this projection
    boundary — the exact discipline ``extract.compose_background``'s footprint proved in-game
    (un-flipped, a DEEP floor projects off the painting; near-plane floors hide it at ~20px).
    A raycast is a display-frame operation, so it intersects these flipped triangles; the hit's
    (x, z) — the pair placement writes, the engine re-resolving y from the mesh — is unaffected
    by the sign of y."""
    wv = [(x, -y, z) for (x, y, z) in mesh.world_verts()]
    tri_floor = {ti: fi for fi, fl in enumerate(mesh.floors) for ti in fl.tri_ndx_list}
    tris, floors = [], []
    for ti, t in enumerate(mesh.tris):
        tris.append(tuple(wv[vi] for vi in t.vtx))
        floors.append(tri_floor.get(ti))
    return tris, floors


# The per-click self-check's loudness threshold, canvas px. The homography round-trips synthesized
# cameras to ~2e-12 world units, so any honest inverse lands back on the click to far below a pixel;
# the defect classes this trips on are large (a transpose of R_view = tens of px of vertical error,
# a numerically degenerate camera = unbounded). Real imported cameras are vetted against this same
# bound by the click-authoring census (studies/click-authoring/PLAN.md, the Rung 3 gate).
CLICK_ROUNDTRIP_TOL = 0.25


def click_to_world(cam: _cam.Cam, pt) -> tuple:
    """One canvas click -> the world floor point (X, Z) under it, self-checked.

    THE conversion every click-authoring call site routes through (HOP 2 of the architecture in
    ``studies/click-authoring/PLAN.md``): un-project through the plane homography, then assert the
    forward projection lands back on the click. The re-projection is one extra 3x3 multiply and it
    turns the silent geometry-bug class (an inverse that is *almost* right — the transpose trap, a
    degenerate real camera) into a loud error at the exact click that hit it. Raises
    :class:`ImageFieldError` at/above the horizon — a click there has NO floor intersection and must
    refuse, never clamp."""
    (X, Z), = unproject_floor(cam, [tuple(pt)])
    cx, cy = _cam.to_canvas((X, 0.0, Z), cam)
    err = math.hypot(cx - pt[0], cy - pt[1])
    if err > CLICK_ROUNDTRIP_TOL:
        raise ImageFieldError(
            f"click ({pt[0]:.1f},{pt[1]:.1f}) un-projects to world ({X:.0f},{Z:.0f}) but that point "
            f"re-projects to canvas ({cx:.1f},{cy:.1f}) — {err:.2f} px off. The camera's inverse is "
            f"not consistent with its forward projection (a degenerate/unsupported camera pose)")
    return (X, Z)


def click_to_plane(cam: _cam.Cam, pt, h: float) -> tuple:
    """One canvas click -> the (X, Z) where its ray meets the horizontal plane at height ``h``
    (render frame — the frame ``floor_y_at`` speaks and ``to_canvas`` projects).

    THE PLANE LAW's one-parameter generalization (``s = (h - C.y) / ray.y`` — PLAN §1): the
    y=0 form is :func:`click_to_world`. Used where a click must land on a KNOWN height but
    OFF the walkmesh — a region corner (donor door quads routinely hang past the mesh edge;
    the quad only has to intersect the walk lane) — with the same self-check and the same
    horizon refusal (at ``h`` the horizon shifts with the plane, and the guard follows it)."""
    C, ray = click_ray(cam, tuple(pt))
    if ray[1] == 0:
        raise ImageFieldError(f"click ({pt[0]:.1f},{pt[1]:.1f}) is on the horizon line")
    s = (h - C[1]) / ray[1]
    if s <= 0:
        raise ImageFieldError(
            f"click ({pt[0]:.1f},{pt[1]:.1f}) is at/above the horizon for a plane at height "
            f"{h:.0f} — no intersection in front of the camera")
    X, Z = C[0] + s * ray[0], C[2] + s * ray[2]
    cx, cy = _cam.to_canvas((X, h, Z), cam)
    err = math.hypot(cx - pt[0], cy - pt[1])
    if err > CLICK_ROUNDTRIP_TOL:
        raise ImageFieldError(
            f"click ({pt[0]:.1f},{pt[1]:.1f}) un-projects to ({X:.0f},{Z:.0f}) at height {h:.0f} "
            f"but re-projects to canvas ({cx:.1f},{cy:.1f}) — {err:.2f} px off (a degenerate "
            f"camera pose)")
    return (X, Z)


def floor_y_at(tris, x, z, eye=None):
    """The RENDER-frame height of a walkmesh under plan point (x, z): barycentric containment
    in XZ over ``tris`` (:func:`mesh_world_tris`'s output). Stacked floors resolve to the
    candidate nearest ``eye`` (the camera position — the same visibility bias the raycast has).
    Falls back to the NEAREST VERTEX's y when no triangle contains the point — off-mesh content
    must still show (at its neighbour floor's height), or the author can't see it to fix it.
    ``None`` only on an empty mesh."""
    cands, best_v, best_d = [], None, None
    for a, b, c in tris:
        (ax, ay, az), (bx, by, bz), (cx, cy, cz) = a, b, c
        for vx, vy, vz in (a, b, c):
            d = (vx - x) ** 2 + (vz - z) ** 2
            if best_d is None or d < best_d:
                best_d, best_v = d, vy
        den = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz)
        if abs(den) < 1e-12:
            continue                             # degenerate in plan view (a vertical wall tri)
        w0 = ((bz - cz) * (x - cx) + (cx - bx) * (z - cz)) / den
        w1 = ((cz - az) * (x - cx) + (ax - cx) * (z - cz)) / den
        w2 = 1.0 - w0 - w1
        if min(w0, w1, w2) < -1e-9:
            continue
        cands.append(w0 * ay + w1 * by + w2 * cy)
    if not cands:
        return best_v
    if eye is None or len(cands) == 1:
        return cands[0]
    ex, ey, ez = eye
    return min(cands, key=lambda y: (x - ex) ** 2 + (y - ey) ** 2 + (z - ez) ** 2)


# ------------------------------------------------------- the IsInQuad fan (region-law geometry)
def _tri_area2(a, b, c) -> float:
    return abs((b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1]))


def _in_tri(p, a, b, c) -> bool:
    d1 = (p[0] - b[0]) * (a[1] - b[1]) - (a[0] - b[0]) * (p[1] - b[1])
    d2 = (p[0] - c[0]) * (b[1] - c[1]) - (b[0] - c[0]) * (p[1] - c[1])
    d3 = (p[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (p[1] - a[1])
    return not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0))


def fan_triangles(zone) -> list:
    """What the ENGINE will actually cover for a region zone.

    ``EventEngine.TreadQuad``'s IsInQuad fans CONSECUTIVE vertex triplets ``(q[i], q[i+1],
    q[i+2]) mod n`` and fires on membership in ANY — so coverage is the union of those
    triangles, NOT the drawn outline. A 4-corner zone is judged as the encoders ship it —
    last vertex doubled (``content.gateway.quad_zone``, the IsInQuad-safe form); a 5-point
    zone is taken verbatim (``inject_gateway`` ships it as given, doubled or not).
    Zero-area triplets (collinear points) drop out exactly as they do in the engine."""
    q = [tuple(p) for p in zone]
    if len(q) == 4:
        q = q + [q[-1]]
    n = len(q)
    out = []
    for i in range(n):
        t = (q[i], q[(i + 1) % n], q[(i + 2) % n])
        if _tri_area2(*t) > 1e-9:
            out.append(t)
    return out


def zone_fan_audit(zone, samples: int = 48) -> dict:
    """How the engine's fan (:func:`fan_triangles`) disagrees with the outline the author
    DREW, both ways — ``{"gap": …, "spill": …}``, each a 0–1 area fraction:

    * ``gap`` — the drawn interior the fan never tests: a DEAD ZONE the trigger silently
      won't fire in. Impossible for a 4-corner zone (the doubled fan always covers the drawn
      interior — over-covers, in fact); REAL for a hand-authored 5-distinct-point zone with
      collinear runs (the classic centre-dead strip, [[project-ff9-gateway-regions]]).
    * ``spill`` — fan coverage OUTSIDE the drawn outline: the trigger fires where nothing was
      drawn. THE non-convex hazard: a dart or bowtie quad's fan swallows the notch (up to the
      whole convex hull), so the player warps from pixels the author never marked.

    Deterministic grid sampling (``samples``² over the bbox) — a judge for warnings, not a
    surveyor. A convex quad in either winding scores 0 / 0."""
    q = [tuple(map(float, p)) for p in zone]
    if len(q) < 3:
        return {"gap": 0.0, "spill": 0.0}
    tris = fan_triangles(q)
    xs, ys = [p[0] for p in q], [p[1] for p in q]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    if x1 - x0 < 1e-9 or y1 - y0 < 1e-9:
        return {"gap": 0.0, "spill": 0.0}        # a degenerate sliver has no interior to judge
    n = len(q)

    def drawn(px, py):                           # even-odd ray cast over the drawn outline
        hit = False
        for i in range(n):
            ax, ay = q[i]
            bx, by = q[(i + 1) % n]
            if (ay > py) != (by > py) and px < ax + (py - ay) * (bx - ax) / (by - ay):
                hit = not hit
        return hit

    in_drawn = in_fan = gap = spill = 0
    for iy in range(samples):
        py = y0 + (iy + 0.5) * (y1 - y0) / samples
        for ix in range(samples):
            px = x0 + (ix + 0.5) * (x1 - x0) / samples
            d = drawn(px, py)
            f = any(_in_tri((px, py), *t) for t in tris)
            in_drawn += d
            in_fan += f
            gap += d and not f
            spill += f and not d
    return {"gap": gap / in_drawn if in_drawn else 0.0,
            "spill": spill / in_fan if in_fan else 0.0}


def world_point_to_click(cam: _cam.Cam, p) -> tuple:
    """A world 3D point (x, y, z) -> the canvas pixel (cx, cy) it appears under.

    The general forward hop (``cam.to_canvas`` with the behind-camera guard). Raises
    :class:`ImageFieldError` for a point at/behind the camera plane, where the projection's
    ``abs(z)`` would silently mirror it onto the canvas at a bogus position."""
    P = (p[0], p[1], p[2])
    _, _, resz = _cam.project(P, cam)
    if resz <= 0:
        raise ImageFieldError(
            f"world point ({p[0]:.0f},{p[1]:.0f},{p[2]:.0f}) is at/behind the camera plane — "
            f"it does not appear on the canvas")
    return _cam.to_canvas(P, cam)


def world_to_click(cam: _cam.Cam, p) -> tuple:
    """A world FLOOR point (x, z) -> its canvas pixel: the y=0 specialization of
    :func:`world_point_to_click` (one owner of the behind-camera guard)."""
    return world_point_to_click(cam, (p[0], 0.0, p[1]))


def occluder_z(cam: _cam.Cam, contact_px) -> int:
    """Overlay Z for a foreground occluder standing on the floor at canvas pixel ``contact_px``.

    The engine sorts an actor against overlays by OT depth = resz/4 + depthOffset
    (FieldMapActor.cs:122), and an overlay quad sits at its Position Z in those same units. So
    anchoring a cut-out's Z to the ACTOR depth at its ground-contact point makes occlusion flip
    exactly there: walk in front (nearer) -> the actor draws over it; walk behind -> it draws over
    the actor. +CONTACT_Z_BIAS keeps the actor on top at the contact line itself (standing at the
    object's base means standing in front of its body)."""
    try:
        (X, Z), = unproject_floor(cam, [tuple(contact_px)])
    except ImageFieldError as e:
        raise ImageFieldError(f"foreground contact point: {e}") from e
    z = int(round(_cam.depth((X, 0.0, Z), cam))) + CONTACT_Z_BIAS
    if z >= Z_BASE:
        raise ImageFieldError(
            f"foreground contact ({contact_px[0]:.0f},{contact_px[1]:.0f}) computes overlay z={z}, at/behind "
            f"the base layer (z={Z_BASE}) so it could never occlude the actor — trace the point where the "
            f"object MEETS THE FLOOR (its base), not somewhere up its body")
    return z


def parse_foreground_spec(spec) -> dict:
    """Normalize a foreground spec -> ``{"image": path, "z": int|None, "contact": (cx, cy)|None}``.

    Accepts a bare path, the CLI form ``path@cx,cy`` (ground-contact canvas pixel -> anchored Z via
    :func:`occluder_z`), or a dict with ``image`` + optional ``z``/``contact``. A trailing ``@cx,cy``
    only counts as a contact anchor when it parses as two numbers, so paths containing '@' still work."""
    if isinstance(spec, dict):
        c = spec.get("contact")
        return {"image": spec["image"], "z": spec.get("z"), "contact": tuple(c) if c else None}
    s = str(spec)
    if "@" in s:
        path, _, tail = s.rpartition("@")
        parts = tail.split(",")
        if len(parts) == 2:
            try:
                return {"image": path, "z": None, "contact": (float(parts[0]), float(parts[1]))}
            except ValueError:
                pass
    return {"image": s, "z": None, "contact": None}


def _parse_quad_px(pts_str, what) -> list:
    quad = [p for p in str(pts_str).split(";") if p.strip()]
    out = []
    for p in quad:
        parts = p.split(",")
        if len(parts) != 2:
            raise ImageFieldError(f"{what}: corner {p!r} is not 'cx,cy'")
        try:
            out.append((float(parts[0]), float(parts[1])))
        except ValueError:
            raise ImageFieldError(f"{what}: corner {p!r} is not numeric") from None
    if len(out) != 4:
        raise ImageFieldError(f"{what}: a zone is 4 canvas-pixel corners 'cx,cy;cx,cy;cx,cy;cx,cy' "
                              f"(got {len(out)})")
    return out


def parse_gateway_spec(spec) -> dict:
    """Normalize a gateway spec -> ``{"to", "entrance", "zone_px": [(cx, cy)] * 4}``.

    The CLI form is ``to[,entrance]@cx,cy;cx,cy;cx,cy;cx,cy`` — the quad in CANVAS pixels
    (the tracer's own frame, like ``--floor``), un-projected through the build's camera so a
    ``--pitch`` re-run moves the zone WITH the floor. Corner order is authored: corners 0→1
    become the walk-out edge the exit walks the player across."""
    if isinstance(spec, dict):
        return {"to": int(spec["to"]), "entrance": int(spec.get("entrance") or 0),
                "zone_px": [tuple(map(float, p)) for p in spec["zone_px"]]}
    head, _, pts = str(spec).partition("@")
    if not pts:
        raise ImageFieldError(f"--gateway {spec!r}: expected 'to[,entrance]@cx,cy;cx,cy;cx,cy;cx,cy'")
    nums = [n.strip() for n in head.split(",")]
    try:
        to = int(nums[0])
        ent = int(nums[1]) if len(nums) > 1 and nums[1] else 0
    except (ValueError, IndexError):
        raise ImageFieldError(f"--gateway {spec!r}: the head is 'to' or 'to,entrance' "
                              f"(field id + arrival entrance)") from None
    return {"to": to, "entrance": ent, "zone_px": _parse_quad_px(pts, f"--gateway {spec!r}")}


def parse_event_spec(spec) -> dict:
    """Normalize a walk-in-event spec -> ``{"message", "zone_px": [(cx, cy)] * 4}``.

    The CLI form is ``message@cx,cy;…`` (the LAST '@' splits, so the message may contain one)."""
    if isinstance(spec, dict):
        return {"message": str(spec.get("message") or "..."),
                "zone_px": [tuple(map(float, p)) for p in spec["zone_px"]]}
    msg, _, pts = str(spec).rpartition("@")
    if not msg:
        raise ImageFieldError(f"--event-zone {spec!r}: expected 'message@cx,cy;cx,cy;cx,cy;cx,cy'")
    return {"message": msg, "zone_px": _parse_quad_px(pts, f"--event-zone {spec!r}")}


# ----------------------------------------------------------------- polygon helpers (stdlib)
def _signed_area(poly) -> float:
    n = len(poly)
    return 0.5 * sum(poly[i][0] * poly[(i + 1) % n][1] - poly[(i + 1) % n][0] * poly[i][1] for i in range(n))


def _as_ccw(poly) -> list:
    return list(poly) if _signed_area(poly) >= 0 else list(reversed(poly))


def _line_intersect(a, b):
    """Intersection of two lines each given as (px, pz, dx, dz); None if parallel."""
    ax, az, adx, adz = a
    bx, bz, bdx, bdz = b
    den = adx * bdz - adz * bdx
    if abs(den) < 1e-9:
        return None
    t = ((bx - ax) * bdz - (bz - az) * bdx) / den
    return (ax + t * adx, az + t * adz)


MITER_LIMIT = 2.0                      # the build's grow bevels a convex corner whose miter point
#                                        lies past this many outset distances (finding T4)


def outset_polygon(poly, dist: float, *, miter_limit=None) -> list:
    """Miter-offset a simple polygon OUTWARD by ``dist`` world units (each boundary edge moved along
    its outward normal, adjacent offset edges re-intersected). So the player CENTRE — which stops
    ~COLLISION_OUTSET inside a wall — can reach the visual floor edge.

    ``miter_limit`` (None = unlimited, what every other caller keeps): a CONVEX corner whose miter
    point lies more than ``miter_limit * dist`` from it is bevelled -- two points, each edge's own
    offset end -- instead of a spike thrown across the room (a 5 degree tip moved 1100 units)."""
    pts = _as_ccw(poly)
    n = len(pts)
    lines = []
    for i in range(n):
        x1, z1 = pts[i]
        x2, z2 = pts[(i + 1) % n]
        dx, dz = x2 - x1, z2 - z1
        L = math.hypot(dx, dz) or 1.0
        nx, nz = dz / L, -dx / L                # right normal = outward for CCW
        lines.append((x1 + nx * dist, z1 + nz * dist, dx, dz))
    out = []
    for i in range(n):
        prev = lines[(i - 1) % n]
        v = _line_intersect(prev, lines[i])
        if (v is not None and miter_limit is not None and dist > 0
                and _cross(pts[(i - 1) % n], pts[i], pts[(i + 1) % n]) > 0
                and math.hypot(v[0] - pts[i][0], v[1] - pts[i][1]) > miter_limit * dist):
            out += [(prev[0] + prev[2], prev[1] + prev[3]), (lines[i][0], lines[i][1])]
            continue
        out.append(v if v is not None else (lines[i][0], lines[i][1]))
    return out


def outline_problem(poly):
    """None when ``poly`` is a simple outline that encloses floor, else a plain sentence naming
    the vertices (numbered as the Trace canvas numbers them, from 0). ONE rule for the Trace tab's
    Generate gate (canvas px) and the build (world units): a crossing outline triangulated over
    its whole hull, so the walkmesh covered floor nobody traced (finding T5). A corner clicked
    twice in a row is not a problem (the build drops it); the crossing test is the floorplan's own
    ``segments_cross``, which counts a corner resting on another side as a crossing."""
    from .floorplan import segments_cross
    keep = [i for i in range(len(poly)) if tuple(poly[i]) != tuple(poly[i - 1])] or [0]
    ring = [poly[i] for i in keep]
    m = len(ring)
    if m < 3 or all(_cross(ring[0], ring[1], p) == 0 for p in ring[2:]):
        return "the outline encloses no floor (its corners lie on one line)"
    for k in range(m):                                  # a side that walks back along the one
        a, b, c = ring[k - 1], ring[k], ring[(k + 1) % m]   # before it encloses nothing there
        if _cross(a, b, c) == 0 and (
                (b[0] - a[0]) * (c[0] - b[0]) + (b[1] - a[1]) * (c[1] - b[1])) < 0:
            return (f"the outline doubles back on itself at vertex {keep[k]} -- move or delete "
                    f"that vertex")
    for i in range(m):
        for j in range(i + 2, m):
            if i == 0 and j == m - 1:
                continue                                # the closing side meets the first
            if segments_cross(ring[i], ring[(i + 1) % m], ring[j], ring[(j + 1) % m]):
                return (f"the outline crosses itself: the side from vertex {keep[i]} to "
                        f"{keep[(i + 1) % m]} crosses the side from vertex {keep[j]} to "
                        f"{keep[(j + 1) % m]} -- drag a vertex so no two sides cross")
    return None


def _drop_repeats(poly, eps: float = 0.5) -> list:
    """The ring without consecutive duplicate corners and without corners lying within ``eps``
    of the straight line through their neighbours: a zero-length side has no outward normal (the
    outset left that corner un-grown) and a straight-through corner only makes sliver triangles."""
    pts = [tuple(p) for p in poly]
    changed = True
    while changed and len(pts) > 3:
        changed = False
        for k in range(len(pts)):
            a, b, c = pts[k - 1], pts[k], pts[(k + 1) % len(pts)]
            span = math.hypot(c[0] - a[0], c[1] - a[1])
            if b == a or (span > 0 and abs(_cross(a, b, c)) / span < eps):
                del pts[k]
                changed = True
                break
    return pts


def _grow_floor(world) -> tuple:
    """The traced floor (world units, simple) -> the walkmesh ``(verts, faces)``: repeats dropped,
    grown by :data:`COLLISION_OUTSET` with the miter limited, triangulated -- and CHECKED, because a
    narrow notch's walls cross once grown and the ear-clipper then overlaps triangles (finding
    T4). Raises :class:`ImageFieldError` naming the traced vertex nearest the trouble.

    The bevel is only ever a narrowing: at a sharp tip beside a sharp reflex corner the bevel's
    two points can pass the neighbouring miter point and cross the ring where the unlimited grow
    did not. Then the unlimited grow is kept (what every build before the bevel shipped), and the
    floor is refused only when THAT ring fails too (review of T4)."""
    ring = _drop_repeats(world)

    def near(p):
        return min(range(len(world)),
                   key=lambda i: math.hypot(world[i][0] - p[0], world[i][1] - p[1]))
    from .floorplan import segments_cross

    def grow(limit):
        grown = outset_polygon(ring, COLLISION_OUTSET, miter_limit=limit)
        m = len(grown)
        for i in range(m):
            for j in range(i + 2, m):
                if not (i == 0 and j == m - 1) and segments_cross(
                        grown[i], grown[(i + 1) % m], grown[j], grown[(j + 1) % m]):
                    raise ImageFieldError(
                        f"the floor is too narrow near vertex {near(grown[(i + 1) % m])}: grown "
                        f"by the {COLLISION_OUTSET:g}-unit walking margin its sides cross -- "
                        f"widen the gap there, or trace around it without the notch")
        verts, faces = triangulate(grown)
        tri = sum(abs(_cross(verts[a], verts[b], verts[c])) / 2 for a, b, c in faces)
        if abs(tri - abs(_signed_area(verts))) > 1e-6 * max(1.0, abs(_signed_area(verts))):
            raise ImageFieldError("the walkmesh triangles overlap -- the floor outline has a part "
                                  "too narrow or too sharp to walk; simplify the outline there")
        return verts, faces
    try:
        return grow(MITER_LIMIT)
    except ImageFieldError:
        return grow(None)


def walk_edge(world) -> list:
    """The ring of the walkmesh the build cuts for this traced floor (world units) -- what
    :func:`_grow_floor` grows, so a preview of the walkable edge draws exactly what ships."""
    return _grow_floor(world)[0]


def floor_spawn(world) -> tuple:
    """Where the player starts: the vertex mean when it lies ON the traced floor (every convex
    floor -- the value the kit always wrote), else the centre of the floor's largest triangle,
    which always does. The mean of an L or a U lies off the floor (finding T3)."""
    mean = (sum(p[0] for p in world) / len(world), sum(p[1] for p in world) / len(world))
    if point_in_polygon(mean, world):
        return mean
    pts, faces = triangulate(_drop_repeats(world))
    a, b, c = max(faces, key=lambda f: abs(_cross(pts[f[0]], pts[f[1]], pts[f[2]])))
    return ((pts[a][0] + pts[b][0] + pts[c][0]) / 3, (pts[a][1] + pts[b][1] + pts[c][1]) / 3)


def point_in_polygon(p, poly) -> bool:
    """Even-odd test; a point exactly on a side may go either way."""
    x, z = p
    hit = False
    n = len(poly)
    for i in range(n):
        (x1, z1), (x2, z2) = poly[i], poly[(i + 1) % n]
        if (z1 > z) != (z2 > z) and x < x1 + (z - z1) * (x2 - x1) / (z2 - z1):
            hit = not hit
    return hit


def _cross(a, b, c) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _point_in_tri(p, a, b, c) -> bool:
    d1, d2, d3 = _cross(p, a, b), _cross(p, b, c), _cross(p, c, a)
    has_neg = (d1 < 0) or (d2 < 0) or (d3 < 0)
    has_pos = (d1 > 0) or (d2 > 0) or (d3 > 0)
    return not (has_neg and has_pos)


def triangulate(poly) -> tuple:
    """Ear-clip a simple polygon (convex or mildly concave) -> (verts, faces). ``verts`` may be a
    re-wound copy of ``poly`` (forced CCW); ``faces`` are index triples into it."""
    pts = _as_ccw(poly)
    if len(pts) < 3:
        raise ImageFieldError("floor polygon needs at least 3 vertices")
    idx = list(range(len(pts)))
    faces = []
    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        clipped = False
        n = len(idx)
        for k in range(n):
            i0, i1, i2 = idx[(k - 1) % n], idx[k], idx[(k + 1) % n]
            a, b, c = pts[i0], pts[i1], pts[i2]
            if _cross(a, b, c) <= 0:            # reflex vertex (CCW convex = cross > 0)
                continue
            if any(j not in (i0, i1, i2) and _point_in_tri(pts[j], a, b, c) for j in idx):
                continue
            faces.append((i0, i1, i2))
            idx.pop(k)
            clipped = True
            break
        if not clipped:                         # numerically stuck -> fan the remainder (rare)
            break
    if len(idx) >= 3:
        for k in range(1, len(idx) - 1):
            faces.append((idx[0], idx[k], idx[k + 1]))
    return pts, faces


_SPAWN_STAMP = "# generated spawn = "
_SESSION_STAMP = "# trace session = "
_SESSION_TOKEN = r"[A-Za-z0-9_-]{1,64}"


def write_walkmesh_obj(verts, faces, path, *, spawn=None, session=None) -> None:
    """Write a Wavefront .obj on the y=0 plane (FF9 world coords: ``v x 0 z``, 1-indexed faces).
    ``spawn`` = the spawn the generator chose for this floor, stamped as a comment line: the
    walkmesh is the generator's file (a GUI save of the field.toml drops comments, never this),
    and the next regenerate reads it back to tell its own spawn from one the author placed.
    ``session`` = the Trace tab's token for the session this build came from, stamped the same
    way: the tab writes the same token into its ``.trace.json`` record, so a reopen can tell a
    record that IS this field's session from one a failed record write left behind
    (:func:`generated_session`)."""
    lines = ["# ff9mapkit image-field walkmesh (world coords, y=0 floor plane)"]
    if spawn is not None:
        lines.append(f"{_SPAWN_STAMP}[{int(round(spawn[0]))}, {int(round(spawn[1]))}]")
    if session is not None:
        lines.append(f"{_SESSION_STAMP}{session}")
    lines += [f"v {x:.3f} 0 {z:.3f}" for (x, z) in verts]
    lines += [f"f {a + 1} {b + 1} {c + 1}" for (a, b, c) in faces]
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def generated_spawn(out_dir):
    """The spawn the last generate wrote into ``out_dir`` (its walkmesh.obj stamp) as ``[x, z]``,
    or None when there is none (a project from before the stamp, or no project)."""
    import re
    try:
        with open(Path(out_dir) / "walkmesh.obj", encoding="utf-8") as fh:
            for _ in range(4):                        # the stamp is the second line
                m = re.match(re.escape(_SPAWN_STAMP) + r"\[(-?\d+), (-?\d+)\]", fh.readline())
                if m:
                    return [int(m.group(1)), int(m.group(2))]
    except (OSError, UnicodeDecodeError):
        pass
    return None


def generated_session(out_dir):
    """The Trace session token the last generate stamped into ``out_dir``'s walkmesh.obj, or None
    (no walkmesh, or one built without a token: the CLI by hand, or a kit from before the stamp).
    Every generate rewrites the walkmesh, so this names the session the field on disk was BUILT
    from -- whatever the field.toml says since (the Editor saves that file; never this one)."""
    import re
    try:
        with open(Path(out_dir) / "walkmesh.obj", encoding="utf-8") as fh:
            for _ in range(4):                        # the header's comment lines
                m = re.match(re.escape(_SESSION_STAMP) + f"({_SESSION_TOKEN})\\s*$",
                             fh.readline())
                if m:
                    return m.group(1)
    except (OSError, UnicodeDecodeError):
        pass
    return None


# ----------------------------------------------------------------- image layers (Pillow)
def open_rgb(path):
    """THE photo reader -- the Trace tab's canvas, the build, the auto floor-seed and the HTML
    tracer all read the source photo through this one function, so 'the build uses the exact
    crop shown here' holds. ``Image.open(p).convert('RGB')`` at each site ignored EXIF
    orientation (a portrait phone photo traced and shipped sideways) and clamped every 16-bit
    sample to 255 (a 16-bit PNG became a white rectangle) -- findings T19 + E11."""
    from PIL import Image, ImageOps
    with Image.open(path) as src:
        im = ImageOps.exif_transpose(src)
        if im.mode in ("I;16", "I;16L", "I;16B", "I;16N", "I"):
            # 16-bit greyscale: scale 0..65535 down to 0..255 (convert('L') would clamp)
            im = im.convert("I").point(lambda v: v * (1 / 257)).convert("L")
        return im.convert("RGB")


def exif_turned(path) -> bool:
    """True when the photo carries an EXIF orientation that turns it. :func:`open_rgb` shows and
    builds such a photo upright; the kit before it used the raw, unturned pixels -- so a session
    record written back then holds its coordinates in a frame the photo no longer opens in."""
    from PIL import Image
    try:
        with Image.open(path) as src:
            return src.getexif().get(0x0112, 1) not in (0, 1)
    except (OSError, ValueError):
        return False


def _cover_crop(img, w: int, h: int):
    """Cover-crop ``img`` to exactly w x h: scale to fill the aspect, centre-crop the overflow."""
    from PIL import Image
    iw, ih = img.size
    scale = max(w / iw, h / ih)
    rw, rh = round(iw * scale), round(ih * scale)
    img = img.resize((rw, rh), Image.LANCZOS)
    left, top = (rw - w) // 2, (rh - h) // 2
    return img.crop((left, top, left + w, top + h))


def _cover_to_canvas(img, w: int, h: int):
    """Cover-crop ``img`` to the w:h aspect at the 4x painted-layer size (w*UPSCALE x h*UPSCALE).

    The crop happens AT 4x, so a high-res source keeps its detail up to 1536x1792 (cropping at the
    logical 384x448 and re-upscaling would throw that detail away first)."""
    return _cover_crop(img, w * UPSCALE, h * UPSCALE)


# ----------------------------------------------------------------- auto floor-seed (numpy tier)
SEED_BOX = (112, 396, 272, 436)        # (x0, y0, x1, y1): the bottom-centre strip the floor model seeds from
SEED_MAX_SPREAD = 0.055                # refuse if the seed strip's per-channel MAD mean exceeds this
AUTO_FLOOR_MAX_VERTS = 14
MAX_SEED_DEPTH_FACTOR = 1.0            # rows un-projecting deeper than factor*distance are untraceably far
COLLAPSE_FRACTION = 0.55               # a row narrower than this fraction of the running-median width ...
COLLAPSE_ROWS = 8                      # ... for this many consecutive rows = a doorway constriction: cut
WIDTH_WINDOW = 60                      # rows in the running width median


def _dp_simplify(points, eps: float) -> list:
    """Douglas-Peucker on an open chain (endpoints kept)."""
    if len(points) < 3:
        return list(points)
    (ax, ay), (bx, by) = points[0], points[-1]
    dx, dy = bx - ax, by - ay
    L = math.hypot(dx, dy) or 1.0
    dmax, imax = -1.0, 0
    for i in range(1, len(points) - 1):
        px, py = points[i]
        d = abs(dx * (py - ay) - dy * (px - ax)) / L
        if d > dmax:
            dmax, imax = d, i
    if dmax <= eps:
        return [points[0], points[-1]]
    return _dp_simplify(points[:imax + 1], eps)[:-1] + _dp_simplify(points[imax:], eps)


def auto_floor(image_path, *, pitch: float = DEFAULT_PITCH, fov: float = DEFAULT_FOV,
               distance: float = DEFAULT_DISTANCE, max_vertices: int = AUTO_FLOOR_MAX_VERTS) -> dict:
    """Detect the floor polygon from the image itself (the numpy tier of the design).

    Seeded region grow: model the floor's colour from the bottom-centre strip (robust median/MAD —
    a photo's floor is usually the homogeneous surface the camera stands on), take the colour-close
    pixels, CLOSE small gaps (plank seams / tile grout lines), keep the connected component the seed
    lives in, and turn its per-row extents into a polygon (going down the left edge and up the right
    makes it simple by construction — interior islands like furniture legs get bridged, which is the
    right call for a SEED the human refines in the tracer). The top is clamped below the camera
    horizon, then both chains are Douglas-Peucker'd down to ``max_vertices``.

    REFUSAL-BIASED (the design's honesty gate): raises :class:`ImageFieldError` with the reason when
    the seed strip isn't floor-like, the region doesn't reach the bottom of the frame, it's
    implausibly small/large, or too little of it survives the horizon clamp. The hand-traced
    ``--floor`` / ``--trace`` path is always the override."""
    try:
        import numpy as np
    except ImportError as e:
        raise ImageFieldError("auto floor-seed needs numpy (py -m pip install numpy, or the "
                              "ff9mapkit[image] extra) -- or hand-trace the floor with --trace") from e
    from PIL import Image, ImageFilter
    src = open_rgb(image_path)
    im = _cover_crop(src, CANVAS_W, CANVAS_H).filter(ImageFilter.GaussianBlur(2.0))
    a = np.asarray(im, dtype=np.float32) / 255.0                     # (H, W, 3)
    H, W = CANVAS_H, CANVAS_W

    x0, y0, x1, y1 = SEED_BOX
    seed = a[y0:y1, x0:x1].reshape(-1, 3)
    med = np.median(seed, axis=0)
    mad = np.median(np.abs(seed - med), axis=0)
    spread = float(mad.mean())
    if spread > SEED_MAX_SPREAD:
        raise ImageFieldError(
            f"auto floor-seed: the bottom-centre of the image doesn't look like a uniform floor "
            f"(colour spread {spread:.3f} > {SEED_MAX_SPREAD}) -- hand-trace it with --trace")

    tol = np.maximum(mad * 4.0, 0.035)                               # per-channel tolerance, floored
    cand = (np.abs(a - med) <= tol).all(axis=2)
    m = Image.fromarray((cand * 255).astype("uint8"), "L")           # close seams/grout so the grow crosses them
    m = m.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5))
    cand = np.asarray(m) > 127

    from collections import deque
    comp = np.zeros_like(cand)
    q = deque()
    sy, sx = np.nonzero(cand[y0:y1, x0:x1])
    for yy, xx in zip(sy[::7], sx[::7]):                             # a sparse sample of seed pixels suffices
        q.append((int(yy) + y0, int(xx) + x0))
    while q:
        y, x = q.popleft()
        if comp[y, x] or not cand[y, x]:
            continue
        comp[y, x] = True
        if y > 0: q.append((y - 1, x))
        if y < H - 1: q.append((y + 1, x))
        if x > 0: q.append((y, x - 1))
        if x < W - 1: q.append((y, x + 1))

    frac = float(comp.mean())
    if frac < 0.05:
        raise ImageFieldError(f"auto floor-seed: the isolated floor region is too small "
                              f"({frac:.0%} of the canvas) -- hand-trace it with --trace")
    if frac > 0.80:
        raise ImageFieldError(f"auto floor-seed: {frac:.0%} of the image matches the floor colour -- no "
                              f"distinct floor boundary to detect; hand-trace it with --trace")
    if int(comp[H - 12:, :].any(axis=0).sum()) < 0.20 * W:
        raise ImageFieldError("auto floor-seed: the detected region doesn't reach the bottom of the "
                              "frame (is the floor visible at the camera's feet?) -- hand-trace it with --trace")

    cam = _guide.make_camera(pitch, distance, fov_x_deg=fov, range_wh=(CANVAS_W, CANVAS_H))
    # clamp the far edge: below the horizon AND within a traceable world depth (near the horizon a
    # single canvas row spans hundreds of world units -- same-material floor running away through a
    # far doorway would otherwise drag the polygon to the horizon, the user's hallway failure)
    y_cap = _cam.to_canvas((0.0, 0.0, MAX_SEED_DEPTH_FACTOR * distance), cam)[1]
    top_min = int(math.ceil(max(_cam.horizon_canvas_y(cam) + 4, y_cap)))
    if top_min > 0:
        comp[:min(top_min, H), :] = False

    rows = np.nonzero(comp.any(axis=1))[0]
    if rows.size < 60:
        raise ImageFieldError(f"auto floor-seed: only {rows.size} floor rows survive below the camera "
                              f"horizon/depth cap -- steepen --pitch, or hand-trace it with --trace")

    # walk bottom -> top; terminate at a SUSTAINED abrupt width collapse. Perspective narrowing is
    # gradual (a few percent over tens of rows); the floor squeezing through a doorway into another
    # room halves in a handful of rows -- cut there and keep only this room's floor.
    kept, widths, collapse = [], [], 0
    for r in rows[::-1]:
        xs = np.nonzero(comp[r])[0]
        w = float(xs[-1] - xs[0])
        recent = sorted(widths[-WIDTH_WINDOW:])
        if recent and w < COLLAPSE_FRACTION * recent[len(recent) // 2]:
            collapse += 1
            if collapse >= COLLAPSE_ROWS:
                kept = kept[:len(kept) - (collapse - 1)]             # drop the constriction rows too
                break
        else:
            collapse = 0
        kept.append(int(r))
        widths.append(w)
    if len(kept) < 40:
        raise ImageFieldError("auto floor-seed: the floor region collapses just above the seed strip "
                              "(a constriction right at the camera?) -- hand-trace it with --trace")
    rows = kept[::-1]

    left = [(float(np.nonzero(comp[r])[0].min()), float(r)) for r in rows]
    right = [(float(np.nonzero(comp[r])[0].max()), float(r)) for r in rows]
    while left and (right[0][0] - left[0][0]) < 12:                  # trim a sliver-thin far tip
        left.pop(0), right.pop(0)

    eps = 2.0
    while True:
        lp, rp = _dp_simplify(left, eps), _dp_simplify(right, eps)
        if len(lp) + len(rp) <= max_vertices or eps > 64:
            break
        eps *= 2.0
    poly = [(round(x, 1), round(y, 1)) for x, y in lp + rp[::-1]]
    poly = [p for i, p in enumerate(poly) if i == 0 or p != poly[i - 1]]
    return {"floor": poly, "area_frac": frac, "seed_spread": spread, "eps": eps,
            "rows": (int(rows[0]), int(rows[-1]))}


# ----------------------------------------------------------------- the floor tracer (--trace)
_TRACE_HTML = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>ff9mapkit floor tracer — __TITLE__</title><style>
body{background:#16181d;color:#d8dbe2;font:14px/1.5 system-ui,sans-serif;margin:0;padding:16px}
#wrap{display:flex;gap:16px;flex-wrap:wrap}
#stage{position:relative;width:768px;height:896px;flex:none;cursor:crosshair;outline:1px solid #333}
#stage img,#stage canvas{position:absolute;left:0;top:0;width:768px;height:896px}
#side{max-width:560px;min-width:320px}
button{background:#2b3040;color:#d8dbe2;border:1px solid #444;border-radius:4px;padding:4px 12px;margin:2px;cursor:pointer}
button.on{background:#4a5578;border-color:#7a8ac0}
textarea{width:100%;height:120px;background:#0e1013;color:#9fd49f;border:1px solid #333;font:12px/1.4 monospace;box-sizing:border-box}
.tip{color:#9aa1ad;font-size:12.5px}.warn{color:#e0a05a}
input[type=range]{width:220px;vertical-align:middle}
</style></head><body>
<h3 style="margin:4px 0">ff9mapkit image-field tracer — __TITLE__</h3>
<div class="tip">This is the EXACT 384&times;448 canvas crop the build will use (shown 2&times;). Click the floor
outline in order (a closed walkable polygon, BELOW the yellow horizon line). Toggle to <b>contact</b> mode to mark
where each foreground object MEETS the floor (its base) — that anchors its occlusion depth. Then copy the command.</div>
<div id="wrap"><div id="stage"><img id="im" src="__IMGURI__"><canvas id="cv" width="768" height="896"></canvas></div>
<div id="side">
  <p>Mode: <button id="mFloor" class="on">floor polygon</button> <button id="mContact">contact points</button>
     <button id="undo">undo</button> <button id="clear">clear</button></p>
  <p>Camera pitch: <input type="range" id="pitch" min="__PMIN__" max="__PMAX__" value="__PITCH0__" step="1">
     <span id="pv"></span>&deg; <span class="tip">(horizon y=<span id="hv"></span> — slide until the horizon
     matches the image's own eye level; floor points must stay below it)</span></p>
  <p class="tip">cursor: <span id="cur">—</span> (logical canvas px) · drag a point to adjust · fov __FOV__ /
     distance __DIST__ baked at generation (re-run --trace to change them)</p>
  <p id="warn" class="warn"></p>
  <textarea id="cmd" readonly></textarea><br><button id="copy">copy command</button>
  <p class="tip">Contact markers emit <code>--foreground "fgN.png@cx,cy"</code> placeholders — save each object's
  cut-out (a copy of the image with everything but the object erased to transparent, in an editor) and swap in its filename.</p>
</div></div>
<script>
const HORIZONS=__HORIZONS__, IMGARG=__IMGARG__, S=2, DEF={pitch:26,fov:42,distance:3000};
const FOV=__FOVJS__, DIST=__DISTJS__, OUTNAME=__OUTNAME__;
let pitch=__PITCH0__, mode='floor', floor=__FLOOR0__, contacts=[], drag=null;
const cv=document.getElementById('cv'), cx2=cv.getContext('2d');
const r1=v=>Math.round(v*10)/10, fmt=p=>r1(p.x)+','+r1(p.y);
function lists(){return mode==='floor'?floor:contacts}
function pos(e){const r=cv.getBoundingClientRect();return {x:(e.clientX-r.left)/S, y:(e.clientY-r.top)/S}}
function redraw(){
  cx2.clearRect(0,0,768,896);
  const hy=HORIZONS[pitch]*S;
  cx2.strokeStyle='#e8c84a';cx2.setLineDash([8,5]);cx2.beginPath();cx2.moveTo(0,hy);cx2.lineTo(768,hy);cx2.stroke();
  cx2.setLineDash([]);cx2.fillStyle='#e8c84a';cx2.font='12px monospace';cx2.fillText('horizon',6,hy-5);
  if(floor.length){cx2.strokeStyle='#6ee06e';cx2.lineWidth=1.5;cx2.beginPath();
    cx2.moveTo(floor[0].x*S,floor[0].y*S);for(const p of floor.slice(1))cx2.lineTo(p.x*S,p.y*S);cx2.stroke();
    if(floor.length>2){const a=floor[floor.length-1],b=floor[0];cx2.setLineDash([4,4]);cx2.beginPath();
      cx2.moveTo(a.x*S,a.y*S);cx2.lineTo(b.x*S,b.y*S);cx2.stroke();cx2.setLineDash([])}}
  floor.forEach((p,i)=>{const bad=p.y<HORIZONS[pitch];cx2.fillStyle=bad?'#e05a5a':'#6ee06e';
    cx2.beginPath();cx2.arc(p.x*S,p.y*S,4,0,7);cx2.fill();cx2.fillText(i,p.x*S+6,p.y*S-4)});
  contacts.forEach((p,i)=>{cx2.strokeStyle='#5ab8e0';cx2.lineWidth=2;cx2.beginPath();
    cx2.moveTo(p.x*S-6,p.y*S);cx2.lineTo(p.x*S+6,p.y*S);cx2.moveTo(p.x*S,p.y*S-6);cx2.lineTo(p.x*S,p.y*S+6);
    cx2.stroke();cx2.fillStyle='#5ab8e0';cx2.fillText('fg'+i,p.x*S+7,p.y*S+11)});
  document.getElementById('pv').textContent=pitch;
  document.getElementById('hv').textContent=r1(HORIZONS[pitch]);
  const bad=floor.filter(p=>p.y<HORIZONS[pitch]).length;
  document.getElementById('warn').textContent=bad?bad+' floor point(s) above the horizon (red) — the build will refuse them':'';
  cmd()}
function q(s){return '"'+s+'"'}
function cmd(){
  const parts=['py -m ff9mapkit image-field',q(IMGARG)];
  if(floor.length>=3)parts.push('--floor',q(floor.map(fmt).join(' ')));
  parts.push('--out',q(OUTNAME));
  if(pitch!==DEF.pitch)parts.push('--pitch',pitch);
  if(FOV!==DEF.fov)parts.push('--fov',FOV);
  if(DIST!==DEF.distance)parts.push('--distance',DIST);
  contacts.forEach((p,i)=>parts.push('--foreground',q('fg'+i+'.png@'+fmt(p))));
  document.getElementById('cmd').value=floor.length>=3?parts.join(' '):'(trace at least 3 floor points)'}
cv.addEventListener('mousedown',e=>{const p=pos(e);
  for(const L of [floor,contacts])for(const t of L)
    if(Math.hypot(t.x-p.x,t.y-p.y)<5){drag=t;return}
  lists().push(p);redraw()});
cv.addEventListener('mousemove',e=>{const p=pos(e);
  document.getElementById('cur').textContent=fmt(p);
  if(drag){drag.x=p.x;drag.y=p.y;redraw()}});
window.addEventListener('mouseup',()=>drag=null);
document.getElementById('pitch').oninput=e=>{pitch=+e.target.value;redraw()};
function setMode(m){mode=m;document.getElementById('mFloor').classList.toggle('on',m==='floor');
  document.getElementById('mContact').classList.toggle('on',m==='contact')}
document.getElementById('mFloor').onclick=()=>setMode('floor');
document.getElementById('mContact').onclick=()=>setMode('contact');
document.getElementById('undo').onclick=()=>{lists().pop();redraw()};
document.getElementById('clear').onclick=()=>{floor=[];contacts=[];redraw()};
document.getElementById('copy').onclick=()=>{const t=document.getElementById('cmd');t.select();
  (navigator.clipboard?navigator.clipboard.writeText(t.value):document.execCommand('copy'))};
redraw();
</script></body></html>
"""


def write_trace_html(image_path, out_html, *, pitch: float = DEFAULT_PITCH, fov: float = DEFAULT_FOV,
                     distance: float = DEFAULT_DISTANCE, pitch_band=(6, 48), floor0=None) -> dict:
    """Emit a self-contained click-to-trace page for ``image_path`` (the real-photo on-ramp).

    Shows the EXACT 384x448 cover-crop :func:`build_image_field` will use (the same cover-crop
    code), a pitch slider whose HORIZON LINE is precomputed per integer pitch from the real camera
    math (floor points must stay below it — and matching the line to the photo's own eye level is a
    crude pitch estimator), floor-polygon + foreground-contact tracing, and the ready-to-run
    ``image-field`` command. ``floor0`` pre-loads a starting polygon (the :func:`auto_floor` seed —
    every auto mask routes through this hand override). No network, no deps; any browser."""
    import base64
    import io
    import json
    src = open_rgb(image_path)
    disp = _cover_crop(src, CANVAS_W * 2, CANVAS_H * 2)     # the same crop geometry, at display res
    buf = io.BytesIO()
    disp.save(buf, "JPEG", quality=88)
    uri = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    lo, hi = int(pitch_band[0]), int(pitch_band[1])
    horizons = {p: round(_cam.horizon_canvas_y(
        _guide.make_camera(float(p), distance, fov_x_deg=fov, range_wh=(CANVAS_W, CANVAS_H))), 1)
        for p in range(lo, hi + 1)}
    stem = Path(image_path).stem
    seed_pts = [{"x": float(x), "y": float(y)} for (x, y) in (floor0 or [])]
    html = (_TRACE_HTML
            .replace("__TITLE__", Path(image_path).name)
            .replace("__IMGURI__", uri)
            .replace("__FLOOR0__", json.dumps(seed_pts))
            .replace("__HORIZONS__", json.dumps(horizons))
            .replace("__IMGARG__", json.dumps(str(image_path)))
            .replace("__OUTNAME__", json.dumps(f"{stem}-field"))
            .replace("__PMIN__", str(lo)).replace("__PMAX__", str(hi))
            .replace("__PITCH0__", str(int(round(pitch))))
            .replace("__FOVJS__", f"{fov:g}").replace("__DISTJS__", f"{distance:g}")
            .replace("__FOV__", f"{fov:g}").replace("__DIST__", f"{distance:g}"))
    out = Path(out_html)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8", newline="\n")
    return {"html": str(out), "horizon": horizons[int(round(pitch))]}


# ----------------------------------------------------------------- the regenerate merge
def _has_traced_rows(data: dict) -> bool:
    for kind, prefix in (("gateway", TRACED_GATEWAY_PREFIX), ("event", TRACED_EVENT_PREFIX)):
        for row in data.get(kind) or []:
            if isinstance(row, dict) and str(row.get("name", "")).startswith(prefix):
                return True
    return False


def is_generated_region(kind: str, name) -> bool:
    """True when a ``[[gateway]]``/``[[event]]`` row is PROVABLY the generator's own: it carries
    the traced_ prefix, which nothing else mints. ONE owner for both the regenerate merge (which
    may DELETE such a row) and the Trace tab's session absorb (which re-emits it).

    A name is the only proof there is. This used to add a "legacy" claim — on a file with no
    traced_ row, door0/zone0 were taken for a pre-prefix (<= 1.0.0b19) generator's rows — but a
    project traced with NO regions has no traced_ row either, and the Place tab mints exactly
    those names: the first region a session added then deleted every door and zone drawn in
    Place (review finding T1). Absence of a marker is not evidence of age. The one case that
    still IS provable — a pre-prefix row whose exact quad this run re-emits — is handled where
    the proof exists, in :func:`merge_project_toml`."""
    n = str(name or "")
    return n.startswith(TRACED_GATEWAY_PREFIX if kind == "gateway" else TRACED_EVENT_PREFIX)


def _is_pre_prefix_name(kind: str, name) -> bool:
    """door0/zone0/… — what the generator called its rows before the traced_ prefix, and what
    the Place tab calls its own to this day. Never proof of ownership by itself."""
    import re
    return bool(re.match(r"^door\d+$" if kind == "gateway" else r"^zone\d+$", str(name or "")))


def _zone_key(zone):
    """A stored zone as a comparable tuple of integer corners (the IsInQuad-safe doubled last
    vertex dropped), or None when it is not a quad of numbers."""
    try:
        pts = [(int(round(float(p[0]))), int(round(float(p[1])))) for p in zone]
    except (TypeError, ValueError, IndexError, OverflowError):   # OverflowError: an inf corner
        return None
    if len(pts) == 5 and pts[-1] == pts[-2]:
        pts = pts[:4]
    return tuple(pts) if len(pts) == 4 else None


def _camera_of(existing):
    """The camera an existing project's toml records (pitch/distance/fov on the fixed canvas),
    or None when it has none this generator could have written."""
    cam = (existing or {}).get("camera")
    try:
        return _guide.make_camera(float(cam["pitch"]), float(cam["distance"]),
                                  fov_x_deg=float(cam["fov"]), range_wh=(CANVAS_W, CANVAS_H))
    except (TypeError, KeyError, ValueError, ZeroDivisionError, OverflowError):
        return None                                # (fov = 0 or 180 divides by zero)


def _is_generated_layer(image) -> bool:
    import re
    return bool(re.match(r"^art/(?:base|fg\d+)\.png$", str(image or "").replace("\\", "/")))


def load_project_tables(toml_path) -> dict | None:
    """The existing project toml parsed for the merge, or None when absent. Unparseable →
    :class:`ImageFieldError` — and callers gate on this BEFORE writing any artifact, so a
    refusal never leaves a half-rewritten project (the floorplan emit's own rule)."""
    import tomllib
    p = Path(toml_path)
    if not p.is_file():
        return None
    try:
        return tomllib.loads(p.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as e:
        raise ImageFieldError(
            f"{p.name} exists but does not parse ({e}) — nothing can be merged; fix it, or "
            f"pass --force to discard it") from e


def merge_project_toml(generated_text: str, existing: dict | None, *, twin_quads=None,
                       floor=None, last_spawn=None):
    """Regenerate WITHOUT destroying hand-authored content — ``(text, kept, retaken, removed)``.

    ``twin_quads`` = ``{"gateway": {quad: traced name}, "event": {...}}``: the quads this run's
    regions have under the EXISTING file's camera (:func:`build_image_field` supplies them), so
    a pre-prefix row is still recognized as its twin after the pitch was changed.

    Three bands, floorplan.merge_room's grammar:
    - a top-level table outside :data:`GENERATED_TABLES` (``[[npc]]``, ``[[chest]]``,
      ``[music]``, …) is the human's and rides through verbatim (re-serialized, so its comments
      do not survive: :func:`build_image_field` first keeps a file holding the author's comments
      beside itself as ``<name>.bak``, model.keep_commented_original);
    - ``[[layers]]`` / ``[[gateway]]`` / ``[[event]]`` are generator-owned LISTS whose hand
      rows are appended after the generated ones — identified by :func:`is_generated_region`
      / the generated art paths, NOT merged by name, because a name merge cannot express
      DELETION (drop a door from the session and its stale row must go). Every traced_ row
      the session did not re-emit is named in ``removed`` — deletion is REPORTED, never
      silent (floorplan.merge_room's own contract) — and ONLY a traced_ row is ever deleted.
      A pre-prefix door0/zone0 on a file with no traced_ row is replaced by its traced_ twin
      when this run re-emits the SAME quad (a <= 1.0.0b19 project reopened from its sidecar
      regenerates pixel-exact; named in ``retaken``), and otherwise kept as a hand row: the
      Place tab mints those names too, so nothing else can tell the two apart. A row that IS
      re-emitted is regenerated whole: ``retaken`` names every ``to`` / ``entrance`` /
      ``message`` the session replaced with a different value, and every hand-added key that
      went with the old row (traced_ names are positional, so carrying a key over could graft
      it onto a different door — see :data:`_GEN_ROW_KEYS`);
    - ``[camera]``/``[walkmesh]`` regenerate wholesale; each whose on-disk value differed is
      named in ``retaken``. ``[field]`` merges PER KEY: ``id``/``name``/``area`` are the
      generator's (each one overwritten is named, ``field.area``), every other key -- the
      Editor's Field form writes ``location``, ``title``, ``text_block``, ``borrow_bg`` there
      -- rides through and is named in ``kept`` (finding T2); a kept ``borrow_bg`` keeps its
      ``area`` too, since the two name the donor together. ``[player]`` merges PER KEY: a
      ``spawn`` the AUTHOR placed -- one that differs from ``last_spawn``, the spawn the last
      generate wrote (:func:`generated_spawn`) -- is KEPT while it lies inside ``floor`` (the new
      walkmesh's outline) and retaken -- named, with why -- only when it fell off (finding E13);
      the generator's own spawn is re-derived unnamed; without ``floor`` or ``last_spawn`` the
      generator's spawn wins as before, named when it differed, while every other
      key — the Place tab's ``[[player.arrival]]`` rows above all — is the human's and rides
      through. The floorplan owns [player] wholesale because its composer GENERATES arrivals;
      this generator never does, so wholesale here was pure deletion (the review's catch)."""
    import re
    import tomllib
    from .editor import model as _model
    if not existing:
        _reads_back(generated_text, None)
        return generated_text, [], [], []
    gen = tomllib.loads(generated_text)
    kept_tables, scalars = {}, {}
    for key, val in existing.items():
        if key in GENERATED_TABLES:
            continue
        # dumps writes an inline-table key (``[scene]`` is ``scene = {file = ...}``) as a BARE key: appended
        # after the generated tables it landed inside the last of them (``player.scene``), so it rides at the
        # head with the scalars, where a bare key belongs
        if (isinstance(val, dict) and key not in _model._INLINE_TABLE_KEYS) or (
                isinstance(val, list) and val and all(isinstance(e, dict) for e in val)):
            kept_tables[key] = val
        else:
            scalars[key] = val                     # a bare key must precede the first [header]
    kept_rows = {"gateway": [], "event": []}
    removed, renamed = [], []
    gen_names = {(k, str(r.get("name"))) for k in ("gateway", "event")
                 for r in gen.get(k) or [] if isinstance(r, dict)}
    # the quads THIS run emits, per kind -> the traced_ name each one carries (the twin lookup)
    gen_quads = {k: {_zone_key(r.get("zone")): str(r.get("name"))
                     for r in gen.get(k) or [] if isinstance(r, dict)}
                 for k in ("gateway", "event")}
    pre_prefix_file = not _has_traced_rows(existing)
    twin_quads = twin_quads or {}
    reemitted = {}                                     # (kind, traced name) -> the row it replaces
    for kind in ("gateway", "event"):
        for row in existing.get(kind) or []:
            if not isinstance(row, dict):
                continue
            name = row.get("name")
            if is_generated_region(kind, name):        # provably ours: re-emitted, or gone
                if (kind, str(name)) not in gen_names:
                    removed.append(f"[[{kind}]] {name or '?'}")
                else:
                    reemitted[(kind, str(name))] = row
                continue
            quad = _zone_key(row.get("zone"))
            twin = None
            if quad is not None and pre_prefix_file and _is_pre_prefix_name(kind, name):
                twin = gen_quads[kind].get(quad) or (twin_quads.get(kind) or {}).get(quad)
            if twin and (kind, twin) not in reemitted:  # the same quad, re-emitted: one door, not two
                renamed.append(f"[[{kind}]] {name} (now {twin})")
                reemitted[(kind, twin)] = row
            else:
                kept_rows[kind].append(row)            # unprovable -> the human's, never deleted
    # A re-emitted row is regenerated whole. Say everything that went with the old one: a value
    # the session replaced with a different one, and every key the generator does not write.
    value_retakes = []
    for (kind, gname), old in reemitted.items():
        new = next(r for r in gen.get(kind) or [] if isinstance(r, dict) and str(r.get("name")) == gname)
        for key, default in _GEN_ROW_VALUES[kind]:
            if old.get(key, default) != new.get(key, default):
                value_retakes.append(f"[[{kind}]] {gname}.{key} (was {old.get(key, default)!r}, "
                                     f"the session has {new.get(key, default)!r})")
        value_retakes += [f"[[{kind}]] {gname}.{k} (a hand-added key, dropped: a traced_ row is "
                          f"regenerated whole -- keep it on a row of your own)"
                          for k in old if k not in _GEN_ROW_KEYS[kind]]
    kept_layers = [row for row in existing.get("layers") or []
                   if isinstance(row, dict) and not _is_generated_layer(row.get("image"))]
    retaken = [k for k in ("camera", "walkmesh")
               if k in existing and existing.get(k) != gen.get(k)] + renamed + value_retakes
    old_field = existing.get("field") if isinstance(existing.get("field"), dict) else {}
    gen_field = gen.get("field") or {}
    # borrow_bg resolves TOGETHER with area (FBG_N<area>_<borrow>): a kept borrow keeps its area,
    # or the pair names a different donor (review of T2)
    paired = {"area"} if "borrow_bg" in old_field and "area" in old_field else set()
    retaken = [f"field.{k}" for k in gen_field
               if k in old_field and k not in paired and old_field[k] != gen_field[k]] + retaken
    field_extra = {k: v for k, v in old_field.items() if k not in gen_field or k in paired}
    old_player = existing.get("player") if isinstance(existing.get("player"), dict) else {}
    player_extra = {k: v for k, v in (old_player or {}).items() if k != "spawn"}
    gen_spawn = (gen.get("player") or {}).get("spawn")
    old_spawn = (old_player or {}).get("spawn")
    is_point = (isinstance(old_spawn, list) and len(old_spawn) == 2
                and all(isinstance(c, (int, float)) for c in old_spawn))
    # a spawn the AUTHOR placed (the Place tab writes it) is KEPT while it still lies on the new
    # walkmesh, and retaken only when it fell off (finding E13). The generator's own spawn --
    # the one ``last_spawn`` stamps -- is re-derived from the new floor and nothing was taken
    # (review of E13: keeping every spawn froze the generator's centroid). No stamp (a project
    # from before it) cannot be told apart, so the generator's wins as it always did, said.
    authored = last_spawn is not None and old_spawn != list(last_spawn)
    spawn_kept = (floor is not None and authored and is_point
                  and point_in_polygon(old_spawn, floor))
    if not spawn_kept and old_player and old_spawn != gen_spawn and (
            floor is None or last_spawn is None or authored):
        retaken.append("player.spawn" if floor is None or last_spawn is None
                       or "spawn" not in old_player
                       else "player.spawn (it was off the new floor)" if is_point
                       else "player.spawn (it was not a floor position)")
    kept = ([f"[[{k}]] ×{len(v)}" if isinstance(v, list) else f"[{k}]"
             for k, v in kept_tables.items()]
            + [f"[{k}]" if isinstance(v, dict) else f"{k} = …" for k, v in scalars.items()]
            + [f"[field].{k}" for k in field_extra]
            + (["[player].spawn (still on the floor)"] if spawn_kept else [])
            + [f"[player].{k}" for k in player_extra]
            + [f"[[gateway]] {r.get('name') or '?'}" for r in kept_rows["gateway"]]
            + [f"[[event]] {r.get('name') or '?'}" for r in kept_rows["event"]]
            + [f"[[layers]] {r.get('image') or '?'}" for r in kept_layers])
    if not kept:
        return generated_text, [], retaken, removed
    text = generated_text.rstrip("\n")
    if field_extra:
        # PER-KEY [field], the [player] way: the generated block is exactly three known lines.
        block = _model.dumps({"field": {**gen_field, **field_extra}}).rstrip("\n")
        text, n = re.subn(r"\[field\]\nid = -?\d+\nname = .*\narea = -?\d+", lambda _m: block,
                          text, count=1)
        if n != 1:                                 # fail LOUDLY: the alternative drops hand keys
            raise ImageFieldError("internal: the generated [field] block was not found to merge")
    if player_extra or spawn_kept:
        # PER-KEY [player]: the generated block is exactly two known lines, replaced with one
        # self-consistent dumps chunk (an appended second [player] header would be a TOML
        # redefinition error, and [[player.arrival]] rows must follow their own super-table).
        merged_player = {"spawn": old_spawn if spawn_kept else gen_spawn, **player_extra}
        block = _model.dumps({"player": merged_player}).rstrip("\n")
        # a function, never the text itself: re.subn reads a replacement STRING as a template, so a dumps
        # escape in a kept value (``\\``, ``\n``) was unescaped into a file that no longer parsed
        text, n = re.subn(r"\[player\]\nspawn = \[-?\d+, -?\d+\]", lambda _m: block, text, count=1)
        if n != 1:                                 # the generated shape moved: fail LOUDLY, the
            raise ImageFieldError(                 # silent alternative is dropping arrivals
                "internal: the generated [player] block was not found to merge")
    if scalars:
        head, sep, rest = text.partition("\n[")    # the generated text opens with comments,
        text = (head + "\n" + _model.dumps(scalars).rstrip("\n")   # then [field]
                + "\n" + sep.lstrip("\n") + rest)
    extra = {}
    if kept_layers:
        extra["layers"] = kept_layers
    if kept_rows["gateway"]:
        extra["gateway"] = kept_rows["gateway"]
    if kept_rows["event"]:
        extra["event"] = kept_rows["event"]
    extra.update(kept_tables)
    if extra:
        text += ("\n\n# ---- hand-authored content preserved by the regenerate ----\n"
                 + _model.dumps(extra).rstrip("\n"))
    # THE READ-BACK, before anything is written (model.verified_dumps' rule for every writer): the text is
    # spliced, so it is checked as a whole against what this merge means it to hold
    want = {**scalars, **gen, **kept_tables}
    if field_extra:
        want["field"] = {**gen_field, **field_extra}
    if player_extra or spawn_kept:
        want["player"] = merged_player
    for k in ("layers", "gateway", "event"):
        if k in extra:
            want[k] = list(gen.get(k) or []) + list(extra[k])
    _reads_back(text + "\n", want)
    return text + "\n", kept, retaken, removed


def _reads_back(text, want):
    """Refuse (:class:`ImageFieldError`) a field.toml text that does not parse, or -- ``want`` given -- does
    not read back as ``want``. Called before any file is written, so a refusal leaves the project as it was."""
    import tomllib
    from .editor import model as _model
    try:
        back = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        why = f"it would not be valid TOML ({e})"
    else:
        why = None if want is None else _model._first_difference(want, back)
        if why is None:
            return
    raise ImageFieldError(f"the field.toml was not written, and the project is unchanged: written out, "
                          f"it would not read back as the merge meant -- {why}")


# ----------------------------------------------------------------- orchestrator
def check_field_name(name, out=None) -> str:
    """The field name is the project's FILE name (``<name>.field.toml``) and its ``EVT_<name>`` /
    ``FBG_`` token, so it follows the kit's one token rule (``hub._NAME_RE``). Raises
    :class:`ImageFieldError`; the Trace tab asks the same function before it launches a job.

    ``out`` = the project folder. The rule guards the MINT of a file: a BARE name that already
    names ``<out>/<name>.field.toml`` is past it -- a project built before the rule (attic-room)
    keeps the name it has, or nothing could regenerate it. Bare only: ``x/../PHONE`` resolves to
    an existing file too, and must never ride in as a field's name."""
    from .hub import _NAME_RE
    if (isinstance(name, str) and out is not None and Path(name).name == name
            and (Path(out) / f"{name}.field.toml").is_file()):
        return name
    if not isinstance(name, str) or not _NAME_RE.match(name):
        raise ImageFieldError(f"field name {name!r} must be letters, digits and underscores only "
                              f"(it becomes the project's file name)")
    return name


def build_image_field(image_path, floor_px, out_dir, *, foreground=None, name="PICTURE",
                      field_id: int = 4003, pitch: float = DEFAULT_PITCH, fov: float = DEFAULT_FOV,
                      distance: float = DEFAULT_DISTANCE, area: int = 11,
                      gateways=None, events=None, force: bool = False,
                      session: str | None = None) -> dict:
    """Synthesize a deployable field project from an image + a hand-traced floor polygon.

    ``floor_px`` = [(cx, cy), ...] the floor outline in logical canvas pixels (384x448, top-left,
    Y-down). ``foreground`` = optional [path | {"image": path, "z": int}] near-occluder PNGs (each a
    copy of the image, or of the 384x448 frame, with alpha -- cover-cropped to the canvas like
    the image itself; smaller Z = drawn in front of the actor). ``gateways`` /
    ``events`` = optional trigger-region specs (:func:`parse_gateway_spec` /
    :func:`parse_event_spec` forms) whose quads are CANVAS pixels un-projected through the same
    camera as the floor — a ``--pitch`` re-run moves the zones WITH it. Writes ``out_dir`` with
    ``<name>.field.toml`` + ``walkmesh.obj`` + ``art/*.png``. A re-run over an existing project
    MERGES (:func:`merge_project_toml`) — hand-authored tables survive; ``force`` discards them.
    ``session`` = the Workspace Trace tab's token for the session being built, stamped into the
    walkmesh (:func:`write_walkmesh_obj`). Returns a manifest dict (incl. ``kept``/``retaken``
    from the merge)."""
    import re
    from PIL import Image
    out = Path(out_dir)
    check_field_name(name, out)                     # before any write (finding T7)
    if session is not None and not re.fullmatch(_SESSION_TOKEN, str(session)):
        raise ImageFieldError("the trace session must be a short token of letters, digits, '-' "
                              "or '_' (up to 64)")
    toml_path = out / f"{name}.field.toml"
    # The unparseable-refusal fires HERE — and EVERY write below is deferred until every
    # refusal (this one, the Int16 bound, a zone above the horizon, the merge itself) has
    # passed: a refusal must never leave a half-rewritten project (the floorplan emit's rule,
    # and the adversarial review's catch on the first cut, which wrote art before merging).
    existing = None if force else load_project_tables(toml_path)

    cam = _guide.make_camera(pitch, distance, fov_x_deg=fov, range_wh=(CANVAS_W, CANVAS_H))

    # 1) floor polygon -> world -> outset -> triangulate (the obj write is deferred)
    world = unproject_floor(cam, floor_px)
    why = outline_problem(world)                    # a crossed outline (finding T5): refused
    if why:                                         # before any write, like every refusal here
        raise ImageFieldError(f"floor: {why}")
    spawn = floor_spawn(world)                      # ON the floor, even an L or a U (T3)
    verts, faces = _grow_floor(world)               # repeats dropped, miter limited, checked (T4)
    for x, z in verts:                              # Int16 walkmesh bound (bgi._check_int16 raises otherwise)
        if not (-32767 <= x <= 32767 and -32767 <= z <= 32767):
            raise ImageFieldError(f"walkmesh vertex ({x:.0f},{z:.0f}) exceeds the Int16 world bound "
                                  f"— reduce distance/FOV or trace a smaller floor")

    # 2) art crops, HELD in memory until the merge clears
    art_writes = [(out / "art" / "base.png",
                   _cover_to_canvas(open_rgb(image_path), CANVAS_W, CANVAS_H))]

    layers = [("art/base.png", Z_BASE)]
    fg_manifest, layer_notes = [], {}
    for i, fg in enumerate(foreground or []):
        spec = parse_foreground_spec(fg)
        if spec["contact"] is not None:                # anchored: occlusion flips at the contact line
            z = occluder_z(cam, spec["contact"])
            cx, cy = spec["contact"]
            layer_notes[f"art/fg{i}.png"] = f"# occluder anchored at floor contact ({cx:g},{cy:g}) -> actor-depth z"
        else:
            z = int(spec["z"]) if spec["z"] is not None else Z_FOREGROUND
        fim = Image.open(spec["image"]).convert("RGBA")
        art_writes.append((out / "art" / f"fg{i}.png", _cover_to_canvas(fim, CANVAS_W, CANVAS_H)))
        layers.append((f"art/fg{i}.png", z))
        fg_manifest.append({"image": str(spec["image"]), "z": z, "contact": spec["contact"]})

    # 3) emit the field.toml (camera + obj-walkmesh + layers + player)
    lines = [f"# EXPERIMENTAL image->field (auto-generated from {Path(image_path).name})",
             # text_block omitted on purpose: it derives from the field id and auto-registers.
             "[field]", f"id = {field_id}", f'name = "{name}"', f"area = {area}", "",
             "[camera]", 'entry_settle = "auto"   # computed hold: the camera settles behind the entry fade',
             f"pitch = {pitch:g}", f"distance = {int(distance)}", f"fov = {fov:g}",
             f"range = [{CANVAS_W}, {CANVAS_H}]", "",
             "[walkmesh]", 'obj = "walkmesh.obj"', 'frame = "world"', ""]
    for img_rel, z in layers:
        if img_rel in layer_notes:
            lines.append(layer_notes[img_rel])
        lines += ["[[layers]]", f'image = "{img_rel}"', f"z = {z}"]
    lines += ["", "[player]", f"spawn = [{int(round(spawn[0]))}, {int(round(spawn[1]))}]", ""]

    # 4) trigger regions: canvas-pixel quads -> world (x, z) through the SAME camera. Corner
    # order carries (0->1 is a gateway's walk-out edge); the build's encoder doubles the last
    # vertex for the IsInQuad fan, so a convex drawn quad ships fully faithful.
    def _zone_world(quad_px, what):
        try:
            pts = unproject_floor(cam, quad_px)
        except ImageFieldError as e:
            raise ImageFieldError(f"{what}: {e}") from e
        for x, z in pts:                            # the floor's own Int16 bound (finding T9): the
            if not (-32767 <= x <= 32767 and -32767 <= z <= 32767):   # build packs zones as '<hh'
                raise ImageFieldError(f"{what}: corner ({x:.0f},{z:.0f}) exceeds the Int16 world "
                                      f"bound — draw it lower on the photo, or raise the pitch")
        return "[" + ", ".join(f"[{int(round(x))}, {int(round(z))}]" for x, z in pts) + "]"

    gw_manifest, ev_manifest = [], []
    for gi, spec in enumerate(gateways or []):
        gw = parse_gateway_spec(spec)
        nm = f"{TRACED_GATEWAY_PREFIX}{gi}"
        lines += [f"[[gateway]]", f'name = "{nm}"', f"to = {gw['to']}"]
        if gw["entrance"]:
            lines.append(f"entrance = {gw['entrance']}")
        lines += [f"zone = {_zone_world(gw['zone_px'], f'gateway {nm}')}", ""]
        gw_manifest.append(gw)
    for ei, spec in enumerate(events or []):
        ev = parse_event_spec(spec)
        nm = f"{TRACED_EVENT_PREFIX}{ei}"
        msg = ev["message"].replace("\\", "\\\\").replace('"', '\\"')
        lines += [f"[[event]]", f'name = "{nm}"', f'message = "{msg}"',
                  f"zone = {_zone_world(ev['zone_px'], f'event {nm}')}", ""]
        ev_manifest.append(ev)

    # A pre-prefix row's quad was written through the camera the FILE still records. Project this
    # run's regions through that one too, so its twin is still recognized after a pitch change
    # (through the new camera alone the same pixels land elsewhere and the old door was doubled).
    twin_quads = {"gateway": {}, "event": {}}
    old_cam = _camera_of(existing)
    if old_cam is not None:
        for kind, prefix, rows in (("gateway", TRACED_GATEWAY_PREFIX, gw_manifest),
                                   ("event", TRACED_EVENT_PREFIX, ev_manifest)):
            for i, spec in enumerate(rows):
                try:
                    key = _zone_key(unproject_floor(old_cam, spec["zone_px"]))
                except (ImageFieldError, ValueError):
                    continue
                if key is not None:
                    twin_quads[kind][key] = f"{prefix}{i}"
    stamp = None if existing is None else generated_spawn(out)   # what the folder holds NOW
    was_session = generated_session(out)            # ...and whose session it was built from
    text, kept, retaken, removed = merge_project_toml("\n".join(lines) + "\n", existing,
                                                     twin_quads=twin_quads, floor=verts,
                                                     last_spawn=stamp)
    chosen = spawn                                  # the generator's own, stamped (E13 review)
    if any(k.startswith("[player].spawn") for k in kept):    # the author's spawn stayed (E13)
        spawn = tuple(existing["player"]["spawn"])

    # every refusal has passed: NOW touch the disk
    from .editor import model as _model
    (out / "art").mkdir(parents=True, exist_ok=True)
    write_walkmesh_obj(verts, faces, out / "walkmesh.obj", spawn=chosen, session=session)
    comments_kept = None
    try:
        for dest, img in art_writes:
            img.save(dest)
        # the rewrite is made from PARSED data, so the author's comments in the old file go with it: that
        # file is kept beside itself as <name>.bak first (the field.toml save's own helper; the generator's
        # own comments call for no copy -- it writes them again)
        comments_kept = _model.keep_commented_original(toml_path)
        toml_path.write_text(text, encoding="utf-8", newline="\n")
    except OSError:
        _model.drop_unneeded_copy(comments_kept, toml_path)   # a failed write takes its fresh copy back
        # The stamp must never be AHEAD of the field.toml: a later regenerate would read the old
        # toml spawn as one the author placed and keep it for good (final review of E13). Put
        # back the stamp the folder HAD: the old stamp and the old toml are a pair the next
        # regenerate judges rightly, whoever placed that spawn. (No stamp at all made it
        # overwrite a spawn the author had placed -- the second review.) If that write fails
        # too the folder is locked as a whole, and the first error is the one to report. The
        # session goes back with it: this session's field.toml never landed.
        try:
            write_walkmesh_obj(verts, faces, out / "walkmesh.obj", spawn=stamp,
                               session=was_session)
        except OSError:
            pass
        raise

    return {"toml": str(toml_path), "walkmesh": str(out / "walkmesh.obj"),
            "world_floor": world, "spawn": spawn, "verts": len(verts), "faces": len(faces),
            "layers": layers, "foreground": fg_manifest,
            "gateways": gw_manifest, "events": ev_manifest,
            "kept": kept, "retaken": retaken, "removed": removed,
            "comments_kept": str(comments_kept) if comments_kept else None}

r"""THE CREATURE GATES (R3) -- G3a-G3d on the WRITTEN cast glb, against the plugin's own bones and primitives.

    py studies\summon-viewing-export\view_gates.py g3                 # ef227/186/179/038/251/381 + Blender
    py studies\summon-viewing-export\view_gates.py g3 --ef 186 --no-blender

Each effect is captured WITH its primitives (``summon-view`` capture, ``prims=True``; reused when it matches),
exported by the kit (``export_cast``), and the written .glb is read back the way a viewer reads it: every
joint composed down the written node hierarchy from its animated TRS, skinned through its inverse bind
matrix; the camera from its animated TRS and yfov; the triangles from the written index buffers.

THE VERTEX MAP (independent of the written file): every written vertex is matched to the CONTAINER pool
vertex whose bind position -- computed from the creature model's rest pose, not from the written file -- it
carries, on the same bone. A written vertex that matches none, matches on another bone, or a face corner no
written vertex covers FAILS the effect. So a wrong POSITION or JOINTS_0 cannot cancel out of the gates below.

G3a  the WRITTEN skinned vertices equal the plugin's bone x CONTAINER vertex (``R_b v + t_b``, in the view
     frame) on EVERY drawn key, within 0.3% of the creature's REST span (its size at scale 1 -- the same
     yardstick on every key: the plugin's fp12 words are absolute, so a creature drawn at 1/8 scale, as
     Leviathan is, carries 8x their relative rounding; the posed-span figure is printed). CONTROLS (each
     must FAIL): the pose of 6 keys earlier; the "chain" layout on Madeen (its junk root poisons the
     children solved against it); the "flat" layout on Leviathan, which must score at least 1.5x the cast's
     error (the plugin's chained non-uniform scale is why the cast is chained).
G3b  of the faces the plugin DREW (its own integer projection of the face lies on a captured primitive,
     corner for corner within 1 px; faces the hide mask in force hides are not candidates), the share the
     WRITTEN cast puts on a captured primitive too -- the written vertices, skinned, projected through the
     written camera, floored as the GTE floors: within 1 px >= 98% on ef227, >= 95% on ef186; within 2 px
     >= 98% on every creature (the plugin's integer truncation reaches 2-3 px near the camera). (Not "every
     face the written camera sees": the plugin also culls by depth and the near plane, and its integer
     projection saturates, none of which a float camera has.) CONTROLS, under half the rate: the pose 6
     keys earlier; the creature mirrored as the legacy diag(1,-1,1) frame writes it, seen through the true
     camera.
G3c  per WRITTEN TRIANGLE (from the index buffer, in its written order) of every face the written cast put on
     a primitive: its orientation (front = counter-clockwise from the written camera) agrees with the native
     class of the same triangle (the integer GTE's y-down cross > 0; under 4 px^2 there is none) on >= 98%,
     and the front shares agree within 0.02 (Bahamut draws ~4% of its faces back-class: the share is the
     native one, not a round number). SENSITIVITY (not an independent control -- it is the complement): the
     same file read with every index triangle reversed must agree on under 2%.
SHOW/HIDE  on EVERY key, the written flight shows the creature exactly where the plugin drew it
     (``creature.drawn_at``, less a collapsed anchor) and hides it everywhere else; and the written per-mesh
     visibility hides a mesh exactly where the plugin drew the creature with that mesh's bit set in the
     mask recorded on the previous tick.
G3d  the drawn gate (``creature.drawn``) agrees with PROJECTION -- the native bones through the native
     camera, whole faces matched to the captured primitives, hidden meshes skipped, >= 20 candidates on
     screen to be scorable -- on >= 98% of the scorable ticks. CONTROLS: the retired 2% "fresh" rule must
     FAIL on Leviathan; and on every tick the in-arena test alone would admit but the gate refuses (Bahamut
     has ~51), the block must put nothing on a primitive or be garbage on a bone that carries a vertex (a
     translation past 2^24, or a column 4x the anchor's), while every drawn tick's block is sane on those
     bones -- there must be at least one such tick on Bahamut.
BLENDER  the add-on imports the cast; Blender's evaluated (armature-deformed) creature is compared vertex
     by vertex with the plugin's CONTAINER-vertex positions on sampled keys (through Blender's own bone
     evaluation: the chain, its per-bone non-uniform scale, the mirrored and zero-scale flight), the flight
     is read back as zero on a frame the plugin did not draw and non-zero on one it did, and the hide-mask
     keys are read back.
"""
from __future__ import annotations

import bisect
import json
import math
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from ff9mapkit.models import _gltf_io
from ff9mapkit.summons import container as EC
from ff9mapkit.summons.view import camera as CAM
from ff9mapkit.summons.view import cast
from ff9mapkit.summons.view import creature as CR
from ff9mapkit.summons.view import frame as F
from ff9mapkit.summons.view import glb as GLB

G3_DEFAULT = (227, 186, 179, 38, 251, 381)
G3A_REST = 0.003
#: the flat layout must score at least this times the cast's G3a error on Leviathan (measured 1.86x)
G3A_FLAT_RATIO = 1.5
G3B_MIN = {227: 0.98, 186: 0.95}
#: within 2 px, on every creature: the plugin's integer GTE truncates by 2-3 px near the camera (Shiva's and
#: Leviathan's 1-px misses sit at depth ~500), which no float camera reproduces (R2: p99 2.1-2.5 px)
G3B_MIN_2PX = 0.98
G3C_TOL = 0.02
G3C_AGREE = 0.98
#: a triangle whose native screen cross (integer GTE, px^2) is smaller than this has no reliable winding.
#: Calibrated: the disagreements are thin triangles the integer rounding flips, not handedness -- on
#: Leviathan (drawn at 0.125 scale) agreement climbs 0.979 / 0.988 / 0.995 / 0.998 at 2 / 4 / 8 / 16 px^2
#: (Bahamut 0.986 / 0.994 / 0.998 / 0.999)
G3C_MIN_AREA = 4
G3D_MIN = 0.98
#: a bone block past these is garbage: a translation beyond 2^24 units, or a column 4x the anchor's
SANE_T, SANE_COLUMN = 1 << 24, 4.0
#: a written vertex is a container vertex's when it sits this close to its bind position (glTF units)
MATCH_TOL = 1e-4
RX = np.diag([1.0, -1.0, -1.0])
XY = {0x20: (1, 2, 3), 0x28: (1, 2, 3, 4), 0x24: (1, 3, 5), 0x2C: (1, 3, 5, 7),
      0x30: (1, 3, 5), 0x38: (1, 3, 5, 7), 0x34: (1, 4, 7), 0x3C: (1, 4, 7, 10)}


# ================================================================ reading the written glb
def _trs(t, r, s):
    x, y, z, w = r
    R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    M = np.eye(4)
    M[:3, :3] = R @ np.diag(s)
    M[:3, 3] = t
    return M


def step_at(frames, values, frame):
    """THE STEP LAW, as a viewer evaluates a STEP sampler: the value of the last key at or before ``frame``
    (before the first key, the first key's -- glTF clamps)."""
    return values[max(bisect.bisect_right(frames, frame) - 1, 0)]


class Written:
    """The written cast glb as a viewer evaluates it.

    EACH CHANNEL THROUGH ITS OWN SAMPLER: a track's keys are its own sampler's input (R5b's props key only
    where their T, R, S or weights change), evaluated STEP -- the last key at or before a frame -- and
    resampled onto THE KEYS, the camera's input (one key per plugin frame; the camera and the creature
    still share it). ``anim[(node, path)][i]`` is that track's value on key ``i``; ``tracks`` keeps every
    channel's own (frames, values). THE CREATURE is the skin whose ``skeleton`` is the node named
    ``creature.FLIGHT_NODE`` (by name, never ``skins[0]``), and ``meshes`` are the mesh nodes skinned to it:
    an unskinned mesh (a prop) or one on another skin is not the creature's. A cast with no flight node has
    no creature (no joints, no meshes)."""

    def __init__(self, glb_path, reverse_indices=False):
        g, b = _gltf_io.read_glb(glb_path)
        self.g = g
        an = g["animations"][0]
        self.cam_node = next(i for i, n in enumerate(g["nodes"]) if "camera" in n)
        yfov_ptr = f"/cameras/{g['nodes'][self.cam_node]['camera']}/perspective/yfov"
        self.tracks = {}                                       # (node, path) -> (its frames, its values)
        yfov = None
        for c in an["channels"]:
            t = c["target"]
            s = an["samplers"][c["sampler"]]
            if s.get("interpolation", "LINEAR") != "STEP":
                raise ValueError(f"channel {t} is {s.get('interpolation', 'LINEAR')}: the cast is STEP-only")
            frames = [round(v[0] * F.FPS) for v in _gltf_io.decode_accessor(g, b, s["input"])]
            vals = _gltf_io.decode_accessor(g, b, s["output"])
            if t.get("path") == "weights":                     # one scalar per morph target per key
                n = len(vals) // max(len(frames), 1)
                vals = [tuple(v[0] for v in vals[k * n:(k + 1) * n]) for k in range(len(frames))]
            if "node" in t:
                self.tracks[(t["node"], t["path"])] = (frames, vals)
            elif ((t.get("extensions") or {}).get("KHR_animation_pointer") or {}).get("pointer") == yfov_ptr:
                yfov = (frames, [v[0] for v in vals])
        # THE KEYS: the camera's own input -- one key per plugin key frame
        self.frames = list(self.tracks[(self.cam_node, "translation")][0])
        self.key_of = {f: i for i, f in enumerate(self.frames)}
        self.anim = {k: vals if fr == self.frames else [step_at(fr, vals, f) for f in self.frames]
                     for k, (fr, vals) in self.tracks.items()}
        self.yfov = None if yfov is None else \
            (yfov[1] if yfov[0] == self.frames else [step_at(*yfov, f) for f in self.frames])
        self.parent = {c: i for i, n in enumerate(g["nodes"]) for c in n.get("children", [])}
        self.flight = next((i for i, n in enumerate(g["nodes"]) if n.get("name") == CR.FLIGHT_NODE), None)
        self.skin = None
        if self.flight is not None:
            self.skin = next((k for k, sk in enumerate(g.get("skins") or []) if sk.get("skeleton") == self.flight),
                             None)
            if self.skin is None:
                raise ValueError(f"no skin names the flight node {CR.FLIGHT_NODE!r} as its skeleton")
        if self.skin is None:
            self.joints, self.ibm = [], np.zeros((0, 4, 4))
        else:
            skin = g["skins"][self.skin]
            self.joints = skin["joints"]
            self.ibm = np.array(_gltf_io.decode_accessor(g, b, skin["inverseBindMatrices"])).reshape(-1, 4, 4) \
                .transpose(0, 2, 1)
        self.meshes = []                                       # (node name, P, joint per vertex, tris)
        for n in g["nodes"]:
            if "mesh" not in n or self.skin is None or n.get("skin") != self.skin:
                continue                                       # not the creature's: unskinned, or another skin
            prims = g["meshes"][n["mesh"]]["primitives"]
            P = np.array(_gltf_io.decode_accessor(g, b, prims[0]["attributes"]["POSITION"]), float)
            J = np.array(_gltf_io.decode_accessor(g, b, prims[0]["attributes"]["JOINTS_0"]), int)[:, 0]
            tris = np.concatenate([np.array(_gltf_io.decode_accessor(g, b, p["indices"]), int).reshape(-1, 3)
                                   for p in prims])
            if reverse_indices:
                tris = tris[:, [0, 2, 1]]
            self.meshes.append((n["name"], P, J, tris))

    def _local(self, node, i):
        n = self.g["nodes"][node]
        t = self.anim[(node, "translation")][i] if (node, "translation") in self.anim else n.get("translation", [0, 0, 0])
        r = self.anim[(node, "rotation")][i] if (node, "rotation") in self.anim else n.get("rotation", [0, 0, 0, 1])
        s = self.anim[(node, "scale")][i] if (node, "scale") in self.anim else n.get("scale", [1, 1, 1])
        return _trs(t, r, s)

    def world(self, node, i, cache=None):
        cache = {} if cache is None else cache
        if node not in cache:
            m = self._local(node, i)
            if node in self.parent:
                m = self.world(self.parent[node], i, cache) @ m
            cache[node] = m
        return cache[node]

    def joint_mats(self, i):
        cache = {}
        return np.array([self.world(j, i, cache) @ self.ibm[k] for k, j in enumerate(self.joints)])

    def skinned(self, i, shift=0):
        """Every written mesh's vertices skinned on key ``i - shift``."""
        JW = self.joint_mats(i - shift)
        return [np.einsum("nij,nj->ni", JW[J], np.c_[P, np.ones(len(P))])[:, :3] for _n, P, J, _t in self.meshes]

    def shown(self, i):
        return self.flight is not None and self.anim[(self.flight, "scale")][i][0] != 0.0

    def camera(self, i):
        t = np.array(self.anim[(self.cam_node, "translation")][i])
        q = self.anim[(self.cam_node, "rotation")][i]
        return t, _trs([0, 0, 0], q, [1, 1, 1])[:3, :3], self.yfov[i]


def project(points, cam):
    """glTF view-frame points -> (screen x, screen y, in front) through a written camera key."""
    t, R, yf = cam
    gl = (points - t) @ R                                     # camera local (R^T d)
    f = 120.0 / math.tan(yf / 2.0)
    z = -gl[:, 2]
    zs = np.where(z > 1e-9, z, 1e-9)
    return 160.0 + gl[:, 0] / zs * f, 120.0 - gl[:, 1] / zs * f, z > 1e-9


# ================================================================ the native side
class Native:
    def __init__(self, blob):
        mp = EC.creature_package(blob)
        g = EC.creature_geom(blob, mp)
        self.nb = g.bone_count
        self.meshes = []                                       # (verts int64, bone per vert, faces)
        for m in g.meshes:
            v = np.array([q[:3] for q in EC.vertices(blob, g, m)], np.int64)
            b = np.array(EC.bone_of_vertex(m), int)
            f = [tuple(p["v"]) for p in EC.iter_primitives(blob, g, m)]
            self.meshes.append((v, b, f))


def native_positions(nat, mesh_i, blk):
    """The plugin's own positions of one mesh's CONTAINER vertices (``R_b v + t_b``), in the view frame."""
    v, b, _f = nat.meshes[mesh_i]
    Rn = np.array([m[0] for m in blk], float).reshape(-1, 3, 3) / 4096.0
    tn = np.array([m[1] for m in blk], float)
    return (RX @ (np.einsum("nij,nj->ni", Rn[b], v.astype(float)) + tn[b]).T).T * F.SCALE


class VertexMap:
    """Written vertex -> container pool vertex, matched by the bind position the creature MODEL gives the
    pool vertex (``R_b v + t_b`` at rest, view frame) ON THE WRITTEN VERTEX'S OWN BONE -- independent of the
    written file. Pool vertices on one bone at one bind position are one CLASS (the pool repeats some; their
    native positions are equal on every tick): a written vertex covers its whole class. A written vertex
    that matches no pool vertex of its bone is ``wrong_joint`` when one of another bone sits there, else
    ``unmatched``; a face corner no written vertex covers is ``uncovered``. And the written index
    triangles must join EXACTLY the container's triangles (as class sets: ``tri_native_only`` /
    ``tri_written_only``), so a dropped or scrambled triangle, or a joint swapped between two vertices that
    coincide at rest on different bones, fails."""

    def __init__(self, W, nat, model):
        rest = CR.rest_world(model)
        R = np.array([r for r, _t in rest], float)
        T = np.array([t for _r, t in rest], float)
        self.maps, self.classes, self.unmatched, self.wrong_joint, self.uncovered = [], [], 0, 0, 0
        self.tri_native_only = self.tri_written_only = 0
        self.bad_meshes = len(W.meshes) != len(nat.meshes)
        for mi, (_name, P, J, _tris) in enumerate(W.meshes[:len(nat.meshes)]):
            v, b, faces = nat.meshes[mi]
            exp = (RX @ (np.einsum("nij,nj->ni", R[b], v.astype(float)) + T[b]).T).T * F.SCALE
            rep = np.arange(len(v))                            # each pool vertex's class representative
            for i in range(len(v)):
                same = np.where((b[:i] == b[i]) & (np.linalg.norm(exp[:i] - exp[i], axis=1) < MATCH_TOL))[0]
                if len(same):
                    rep[i] = rep[same[0]]
            d = np.linalg.norm(P[:, None, :] - exp[None, :, :], axis=2)
            own = np.where(b[None, :] == J[:, None], d, np.inf)
            near = own.argmin(axis=1)
            ok = own[np.arange(len(P)), near] < MATCH_TOL
            elsewhere = d.min(axis=1) < MATCH_TOL
            self.unmatched += int((~ok & ~elsewhere).sum())
            self.wrong_joint += int((~ok & elsewhere).sum())
            m = np.where(ok, rep[near], -1)
            self.maps.append(m)
            self.classes.append(rep)
            covered = set(int(x) for x in m[m >= 0])
            self.uncovered += sum(1 for f in faces for c in f if int(rep[c]) not in covered)
            # CONNECTIVITY: the written index triangles must join exactly the container's triangles
            native = Counter(frozenset(int(rep[c]) for c in t) for f in faces
                             for t in [(f[0], f[1], f[2])] + ([(f[1], f[3], f[2])] if len(f) == 4 else []))
            written = Counter(frozenset(int(m[w]) for w in t) for t in _tris)
            self.tri_native_only += sum((native - written).values())
            self.tri_written_only += sum((written - native).values())

    @property
    def ok(self):
        return (not self.bad_meshes and self.unmatched == 0 and self.wrong_joint == 0 and self.uncovered == 0
                and self.tri_native_only == 0 and self.tri_written_only == 0)

    def pool(self, mesh_i, skinned, n_pool):
        """Pool-indexed positions from one mesh's skinned WRITTEN vertices (NaN where none covers it)."""
        by_rep = np.full((n_pool, 3), np.nan)
        m = self.maps[mesh_i]
        by_rep[m[m >= 0]] = skinned[m >= 0]
        return by_rep[self.classes[mesh_i]]

    def written_pool(self, mesh_i):
        """Each written vertex's pool CLASS (-1: none)."""
        return self.maps[mesh_i]


def rest_span(nat, model):
    rest = CR.rest_world(model)
    pts = []
    for v, b, _f in nat.meshes:
        R = np.array([rest[k][0] for k in b], float)
        T = np.array([rest[k][1] for k in b], float)
        pts.append((RX @ (np.einsum("nij,nj->ni", R, v.astype(float)) + T).T).T * F.SCALE)
    P = np.concatenate(pts)
    return float(np.linalg.norm(P.max(0) - P.min(0)))


def gte(cam_row, bones, v, b):
    """Integer GTE (summons.view.gte, vectorised): per vertex (SX, SY, MAC.z) through its bone."""
    Mw = cam_row["M"]
    MR = np.array(Mw[:9], np.int64).reshape(3, 3)
    Mt = np.array(Mw[9:12], np.int64)
    BR = np.array([bb[0] for bb in bones], np.int64).reshape(-1, 3, 3)
    Bt = np.array([bb[1] for bb in bones], np.int64)
    LR = np.einsum("ik,nkj->nij", MR, BR) >> 12
    LT = (np.einsum("ik,nk->ni", MR, Bt) >> 12) + Mt
    mac = (np.einsum("nij,nj->ni", LR[b], v) + (LT[b] << 12)) >> 12
    ir0 = np.clip(mac[:, 0], -0x8000, 0x7FFF)
    ir1 = np.clip(mac[:, 1], -0x8000, 0x7FFF)
    sz = np.clip(mac[:, 2], 0, 0xFFFF)
    q = np.where(sz > 0, np.minimum((np.int64(cam_row["H"]) << 16) // np.maximum(sz, 1), 0x1FFFF), 0x1FFFF)
    sx = np.clip(((ir0 * q) >> 16) + cam_row["OFX"], -1024, 1023)
    sy = np.clip(((ir1 * q) >> 16) + cam_row["OFY"], -1024, 1023)
    return np.stack([sx, sy], 1), mac[:, 2]


def prim_index(cap):
    """{camera row: {first corner: [corners, ...]}} over the captured primitives."""
    out = defaultdict(lambda: defaultdict(list))
    for row, _otz, body in cap.prims:
        if len(body) < 4:
            continue
        w = XY.get(body[3] & 0xFC)
        if not w or max(w) * 4 + 4 > len(body):
            continue
        pts = []
        for k in w:
            v = int.from_bytes(body[4 * k:4 * k + 4], "little")
            x, y = v & 0xFFFF, v >> 16
            pts.append((x - 0x10000 if x & 0x8000 else x, y - 0x10000 if y & 0x8000 else y))
        out[row][pts[0]].append(tuple(pts))
    return out


def match_faces(screen, depth_ok, faces, idx, side=None, tol=1):
    """Whole-face matches, every corner within ``tol`` px: -> (hits, candidates, [matched face list index]).
    ``side`` +1/-1 keeps one screen winding (y down); None every face. A corner with no position (NaN) makes
    the face unmatched."""
    hit = cand = 0
    matched = []
    for fi, f in enumerate(faces):
        fl = list(f)
        if not depth_ok[fl].all():
            continue
        pts = screen[fl]
        if np.isnan(pts).any():
            cand += 1
            continue
        if pts[:, 0].max() < 0 or pts[:, 0].min() >= 320 or pts[:, 1].max() < 0 or pts[:, 1].min() >= 240:
            continue
        if side is not None:
            a = (pts[1][0] - pts[0][0]) * (pts[2][1] - pts[0][1]) - (pts[1][1] - pts[0][1]) * (pts[2][0] - pts[0][0])
            if np.sign(a) != side:
                continue
        cand += 1
        x0, y0 = int(pts[0][0]), int(pts[0][1])
        ok = False
        for ex in range(-tol, tol + 1):
            for ey in range(-tol, tol + 1):
                for xy in idx.get((x0 + ex, y0 + ey), ()):
                    if len(xy) == len(f) and all(abs(xy[j][0] - pts[j][0]) <= tol and abs(xy[j][1] - pts[j][1]) <= tol
                                                 for j in range(len(f))):
                        ok = True
                        break
                if ok:
                    break
            if ok:
                break
        if ok:
            hit += 1
            matched.append(fi)
    return hit, cand, matched


def visible_faces(nat, hide):
    """The (mesh, faces) the hide mask IN FORCE (``creature.hide_in_force``: the previous tick's) leaves drawn."""
    return [(m, nat.meshes[m]) for m in range(len(nat.meshes)) if not (hide >> m) & 1]


def fresh(rec, block):
    """The retired 2% rule (placement-flight decompose.py): every bone's column norms within 2% (+0.002) of
    the anchor's mean column norm -- G3d's control."""
    if not rec.get("in_arena") or block is None or rec.get("anchor") is None:
        return False
    A = np.array(rec["anchor"][0], float).reshape(3, 3) / 4096.0
    sc = np.linalg.norm(A, axis=0).mean()
    for r9, _t in block:
        cn = np.linalg.norm(np.array(r9, float).reshape(3, 3) / 4096.0, axis=0)
        if abs(cn - sc).max() > 0.02 * sc + 0.002:
            return False
    return True


def sane(rec, block, bones=None) -> bool:
    """A bone block a creature could be drawn with: on every bone that carries a vertex (``bones``; all when
    None), every translation within 2^24 units and every column within 4x the anchor's largest (+0.05). A
    bone with no vertex draws nothing, whatever it holds (Madeen's bone 0 holds junk words on its drawn
    frames 196-209)."""
    a = np.array(rec["anchor"][0], float).reshape(3, 3) / 4096.0 if rec.get("anchor") else np.eye(3)
    lim = SANE_COLUMN * float(np.linalg.norm(a, axis=0).max()) + 0.05
    for k, (r9, t3) in enumerate(block):
        if bones is not None and k not in bones:
            continue
        if max(abs(x) for x in t3) > SANE_T or float(np.linalg.norm(np.array(r9, float).reshape(3, 3) / 4096.0,
                                                                     axis=0).max()) > lim:
            return False
    return True


def expected_shown(cap, row) -> bool:
    """Where the plugin drew the creature at a size: the drawn gate, less a collapsed anchor (scale 0)."""
    return CR.drawn_at(cap, row) and CR._flight(cap.summon[row], cap.bones_of(row)) is not None


# ================================================================ the gates on one effect
def _rows(cap):
    return {f: i for i, f in F.strict_frames([r["frame"] for r in cap.camera])}


def g3a(W, nat, vmap, cap, *, span, shift=0):
    """Max |written skin - plugin bone x container vertex| over every drawn key, relative to the REST span
    (and the posed span)."""
    row_of = _rows(cap)
    worst_rest = worst_posed = 0.0
    keys = 0
    for i, f in enumerate(W.frames):
        if not (expected_shown(cap, row_of[f]) and W.shown(i)) or i - shift < 0 or not W.shown(i - shift):
            continue
        blk = cap.bones_of(row_of[f])
        sk = W.skinned(i, shift)
        err, pts = 0.0, []
        for mi in range(len(nat.meshes)):
            nat_pos = native_positions(nat, mi, blk)
            m = vmap.maps[mi]
            got = sk[mi][m >= 0]
            want = nat_pos[m[m >= 0]]
            err = max(err, float(np.linalg.norm(got - want, axis=1).max()) if len(got) else 0.0)
            pts.append(nat_pos)
        N = np.concatenate(pts)
        posed = float(np.linalg.norm(N.max(0) - N.min(0)))
        worst_rest = max(worst_rest, err / span)
        worst_posed = max(worst_posed, err / max(posed, 1e-12))
        keys += 1
    return {"keys": keys, "rest": worst_rest, "posed": worst_posed}


def _tri_lookup(faces, rep):
    """frozenset(3 pool corner CLASSES) -> (face index, the native triangle in the plugin's corner order)."""
    out = {}
    for fi, f in enumerate(faces):
        tris = [(f[0], f[1], f[2])] + ([(f[1], f[3], f[2])] if len(f) == 4 else [])
        for t in tris:
            key = frozenset(int(rep[c]) for c in t)
            if len(key) == 3:
                out[key] = None if key in out else (fi, t)            # a corner set two faces share: skipped
    return {k: v for k, v in out.items() if v is not None}


def _cross(p, a, b, c):
    return (p[b][0] - p[a][0]) * (p[c][1] - p[a][1]) - (p[b][1] - p[a][1]) * (p[c][0] - p[a][0])


def g3b_g3c(W, nat, vmap, cap, *, step=2, shift=0, legacy=False):
    """G3b on the faces the plugin drew; G3c on the WRITTEN index triangles of the faces the written cast
    put on a primitive. ``legacy`` mirrors the creature as the legacy diag(1,-1,1) frame does (G3b only)."""
    row_of = _rows(cap)
    pidx = prim_index(cap)
    zf = np.diag([1.0, 1.0, -1.0])
    lookups = [_tri_lookup(faces, vmap.classes[mi]) for mi, (_v, _b, faces) in enumerate(nat.meshes)]
    hit = hit2 = cand = 0
    tris = agree = fr_w = fr_n = 0
    for i, f in list(enumerate(W.frames))[::step]:
        row = row_of[f]
        if not (expected_shown(cap, row) and W.shown(i)) or i - shift < 0 or not W.shown(i - shift):
            continue
        sk = W.skinned(i, shift)
        cam = W.camera(i)
        idx = pidx.get(row, {})
        crow = cap.camera[row]
        blk = cap.bones_of(row)
        for mi, (v, b, faces) in visible_faces(nat, CR.hide_in_force(cap, row)):
            # the faces the plugin DREW: its own integer projection of them is on a captured primitive
            ns, nz = gte(crow, blk, v, b)
            _h, _c, drawn_i = match_faces(ns, nz > 0, faces, idx)
            drawn_faces = [faces[k] for k in drawn_i]
            pos = vmap.pool(mi, sk[mi], len(v))
            if legacy:
                pos = pos @ zf
            x, y, ok = project(np.nan_to_num(pos), cam)
            wf = np.stack([np.floor(x), np.floor(y)], 1)
            wf[np.isnan(pos).any(axis=1)] = np.nan
            h, _c, _m = match_faces(wf, ok, drawn_faces, idx)
            hit += h
            hit2 += match_faces(wf, ok, drawn_faces, idx, tol=2)[0]
            cand += len(drawn_faces)
            if legacy:
                continue
            # G3c: the WRITTEN triangles (index buffer order) of the faces the written cast matched
            _h, _c, matched = match_faces(wf, ok, faces, idx)
            matched = set(matched)
            eye = cam[0]
            mp = vmap.maps[mi]
            S = sk[mi]
            for wa, wb, wc in W.meshes[mi][3]:
                pa, pb, pc = int(mp[wa]), int(mp[wb]), int(mp[wc])
                hitc = lookups[mi].get(frozenset((pa, pb, pc)))
                if hitc is None or hitc[0] not in matched:
                    continue
                a = _cross(ns, *hitc[1])
                if abs(a) < G3C_MIN_AREA:
                    continue
                front = float(np.cross(S[wb] - S[wa], S[wc] - S[wa]) @ (eye - S[wa])) > 0
                tris += 1
                fr_n += a > 0
                fr_w += front
                agree += front == (a > 0)
    return {"hit": hit, "cand": cand, "rate": hit / cand if cand else 0.0, "rate2": hit2 / cand if cand else 0.0,
            "tris": tris, "agree": agree / tris if tris else None,
            "front_written": fr_w / tris if tris else None, "front_native": fr_n / tris if tris else None}


def hide_track(cap, frames, mesh_visibility, names, n_meshes):
    """Keys x meshes where the WRITTEN per-mesh visibility (the sidecar's track) differs from the capture:
    a mesh is hidden exactly where the plugin drew the creature and the mask recorded on the PREVIOUS tick
    has its bit (restated here, not taken from ``creature.hide_in_force``)."""
    row_of = _rows(cap)
    bad = []
    for mi in range(n_meshes):
        runs = (mesh_visibility or {}).get(names[mi])
        for f in frames:
            row = row_of[f]
            vis = True
            for rf, v in runs or ():
                if rf <= f:
                    vis = v
            prev_hide = int(cap.summon[row - 1]["hide"]) if row > 0 else 0
            want = not (expected_shown(cap, row) and (prev_hide >> mi) & 1)
            if vis != want:
                bad.append((f, mi))
    return bad


def show_hide(W, cap):
    """Keys where the written flight's show/hide differs from where the plugin drew the creature."""
    row_of = _rows(cap)
    return [f for i, f in enumerate(W.frames) if W.shown(i) != expected_shown(cap, row_of[f])]


def g3d(nat, cap, *, rule=None):
    """The drawn gate vs projection on every scorable tick -> (agree, scorable, disagreements)."""
    agree = sc = 0
    bad = []
    pidx = prim_index(cap)
    seen = set()
    for ri, crow in enumerate(cap.camera):
        if crow["frame"] in seen:
            continue
        seen.add(crow["frame"])
        blk = cap.bones_of(ri)
        if blk is None:
            continue
        gate = CR.drawn_at(cap, ri) if rule is None else rule(cap.summon[ri], blk)
        h, c = _projection(nat, cap, ri, pidx, CR.hide_in_force(cap, ri))
        if c < 20:
            continue
        proj = h / c > 0.5
        sc += 1
        agree += gate == proj
        if gate != proj:
            bad.append((crow["frame"], gate, proj, h, c))
    return agree, sc, bad


def _projection(nat, cap, ri, pidx, hide):
    """(hits, candidates) of the native bones through the native camera, the better winding."""
    crow, blk = cap.camera[ri], cap.bones_of(ri)
    idx = pidx.get(ri, {})
    per_side = {1: [0, 0], -1: [0, 0]}                         # the GTE culls one winding: score the better
    for mi, (v, b, faces) in visible_faces(nat, hide):
        s, z = gte(crow, blk, v, b)
        for side in (1, -1):
            hh, cc, _m = match_faces(s, z > 0, faces, idx, side=side)
            per_side[side][0] += hh
            per_side[side][1] += cc
    return max(per_side.values(), key=lambda hc: hc[0] / max(hc[1], 1))


def stale_control(nat, cap):
    """Every tick the in-arena test alone admits but the gate refuses must put nothing on a primitive or
    hold a garbage block; every drawn tick's block must be sane. -> (stale ticks, failures, insane drawn)."""
    pidx = prim_index(cap)
    skinned = {int(k) for _v, b, _f in nat.meshes for k in b}
    stale, fails, insane = 0, [], []
    for ri, rec in enumerate(cap.summon):
        blk = cap.bones_of(ri)
        if blk is None or not rec.get("in_arena"):
            continue
        if CR.drawn_at(cap, ri):
            if not sane(rec, blk, skinned):
                insane.append(cap.camera[ri]["frame"])
            continue
        stale += 1
        h, _c = _projection(nat, cap, ri, pidx, 0)
        if h > 0 and sane(rec, blk, skinned):
            fails.append((cap.camera[ri]["frame"], h))
    return stale, fails, insane


def capture(ef, game, out, cache):
    p, cap, reused = cast.capture_effect(ef, game=game, out=out / ("ef%03d" % ef), cache=cache, prims=True)
    return p, cap, reused


def export(cap_path, cap, *, layout, tag, out=None):
    """A control layout through the kit's own pieces (``layout`` forced), to a side file."""
    keys, _notes = CAM.camera_track(cap.camera)
    model, _tn, _mc = CR.creature_model(cap.container, cap.effect)
    track = CR.bake(cap, [k.frame for k in keys], model, layout=layout)
    gltf, blob = GLB.cast_document(keys, effect=cap.effect, creature=CR.attach(model, track))
    return GLB.write(gltf, blob, Path(out or cap_path.parent) / ("%s_%s.glb" % (cap_path.stem, tag)))


def one(ef, game, out, cache) -> dict:
    cap_path, cap, reused = capture(ef, game, out, cache)
    res = cast.export_cast(cap_path)                           # THE cast, exactly as the CLI writes it
    glb = res["glb"]
    W = Written(glb)
    nat = Native(cap.container)
    model, _tn, _mc = CR.creature_model(cap.container, ef)
    vmap = VertexMap(W, nat, model)
    span = rest_span(nat, model)
    r = {"ef": ef, "reused": reused, "glb": str(glb), "keys": len(W.frames), "notes": res["notes"],
         "mesh_visibility": res["mesh_visibility"], "span": span,
         "vmap": {"ok": vmap.ok, "unmatched": vmap.unmatched, "wrong_joint": vmap.wrong_joint,
                  "uncovered": vmap.uncovered, "written": sum(len(m[1]) for m in W.meshes),
                  "tri_native_only": vmap.tri_native_only, "tri_written_only": vmap.tri_written_only,
                  "tris": sum(len(m[3]) for m in W.meshes)}}
    r["g3a"] = g3a(W, nat, vmap, cap, span=span)
    r["g3a_ctl_shift6"] = g3a(W, nat, vmap, cap, span=span, shift=6)
    for layout, key in (("chain", "g3a_ctl_chain"), ("flat", "g3a_ctl_flat")):
        if (layout == "chain" and ef == 251) or layout == "flat":
            Wc = Written(export(cap_path, cap, layout=layout, tag="ctl_" + layout))
            r[key] = g3a(Wc, nat, VertexMap(Wc, nat, model), cap, span=span)
    r["g3bc"] = g3b_g3c(W, nat, vmap, cap)
    r["g3b_ctl_shift6"] = g3b_g3c(W, nat, vmap, cap, shift=6)
    r["g3b_ctl_legacy"] = g3b_g3c(W, nat, vmap, cap, legacy=True)
    Wr = Written(glb, reverse_indices=True)
    r["g3c_sens_reversed"] = g3b_g3c(Wr, nat, vmap, cap)
    r["show_hide"] = show_hide(W, cap)
    r["hide_track"] = hide_track(cap, W.frames, res["mesh_visibility"], [m[0] for m in W.meshes], len(W.meshes))
    a, s, bad = g3d(nat, cap)
    r["g3d"] = {"agree": a, "scorable": s, "bad": bad[:6]}
    if ef == 179:
        a, s, bad = g3d(nat, cap, rule=fresh)
        r["g3d_ctl_fresh"] = {"agree": a, "scorable": s}
    stale, fails, insane = stale_control(nat, cap)
    r["g3d_stale"] = {"stale": stale, "fails": fails[:6], "n_fails": len(fails), "insane_drawn": insane[:6]}
    r["cap"], r["W"], r["nat"], r["map"] = cap, W, nat, vmap
    return r


# ================================================================ Blender, end to end
def blender_payload(r, n_keys=6) -> dict:
    """Expected CONTAINER-vertex positions (Blender coordinates) of every written vertex on sampled drawn
    keys, keyed by (bind position, bone) -- Blender may reorder vertices -- the hide-mask frames to read
    back, and a frame the plugin did not draw (the flight must read zero) and one it did (non-zero)."""
    W, cap, nat, vmap = r["W"], r["cap"], r["nat"], r["map"]
    row_of = _rows(cap)
    drawn = [i for i, f in enumerate(W.frames) if expected_shown(cap, row_of[f])]
    pick = [drawn[int(k * (len(drawn) - 1) / max(1, n_keys - 1))] for k in range(n_keys)] if drawn else []
    mirrored = [i for i in drawn if W.anim[(W.flight, "scale")][i][0] < 0]
    if mirrored:
        pick.append(mirrored[len(mirrored) // 2])
    bl = np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]])     # glTF Y-up -> Blender Z-up
    meshes = {}
    for mi, (name, P, J, _t) in enumerate(W.meshes):
        m = vmap.maps[mi]
        meshes[name] = {"rest": (P @ bl.T).tolist(), "bone": ["bone%03d" % j for j in J], "expect": {}}
        for i in pick:
            plugin = native_positions(nat, mi, cap.bones_of(row_of[W.frames[i]]))
            want = (plugin[np.maximum(m, 0)] @ bl.T).tolist()
            meshes[name]["expect"][str(W.frames[i])] = [w if m[k] >= 0 else None for k, w in enumerate(want)]
    undrawn = next((f for f in W.frames if not expected_shown(cap, row_of[f])), None)
    checks = {node: [[f, not vis] for f, vis in runs] for node, runs in (r.get("mesh_visibility") or {}).items()}
    return {"armature": CR.FLIGHT_NODE,                     # Blender names the creature's armature after it
            "frames": [W.frames[i] for i in pick], "mirrored_frame": W.frames[mirrored[0]] if mirrored else None,
            "hidden_frame": undrawn, "shown_frame": W.frames[drawn[len(drawn) // 2]] if drawn else None,
            "hide_checks": checks, "meshes": meshes, "rest_span": r["span"]}


#: the creature payload of a cast that writes NO creature (camera only, ef429): Blender must make no armature
NO_CREATURE = {"armature": None, "frames": [], "mirrored_frame": None, "hidden_frame": None, "shown_frame": None,
               "hide_checks": {}, "meshes": {}, "rest_span": 1.0}


def run_blender(r, blender, script, addon_dir, work, *, probes=None, props=None, creature=None, look=None,
                timeout=1800) -> dict:
    """``script`` (``blender_cast_check.py``) in Blender on ``r["glb"]`` -> its report. The creature's payload is
    always passed (:func:`blender_payload`, or ``creature``: :data:`NO_CREATURE` for a cast without one); ``probes``
    -- the camera's (``view_gates`` G2) -- and ``props`` -- the written props' (``gate_props.blender_payload``, R5b
    S7) -- when given; ``look`` -- the written props' look (``blender_look.payload``, R5c S6; it needs ``props``).
    Blender's own output is kept beside the report (``blender.log``); a previous run's report is never read."""
    work.mkdir(parents=True, exist_ok=True)
    pj, rj, cj = work / "probes.json", work / "report.json", work / "creature.json"
    rj.unlink(missing_ok=True)
    pj.write_text(json.dumps(probes or []), encoding="utf-8")
    cj.write_text(json.dumps(blender_payload(r) if creature is None else creature, allow_nan=False), encoding="utf-8")
    argv = [str(blender), "-b", "--factory-startup", "--python-exit-code", "1", "--python", str(script), "--",
            r["glb"], str(pj), str(rj), str(addon_dir), str(cj)]
    if props is not None:
        xj = work / "props.json"
        xj.write_text(json.dumps(props, allow_nan=False), encoding="utf-8")
        argv.append(str(xj))
        if look is not None:
            lj = work / "look.json"
            lj.write_text(json.dumps(look, allow_nan=False), encoding="utf-8")
            argv.append(str(lj))
    cp = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    (work / "blender.log").write_text((cp.stdout or "") + (cp.stderr or ""), encoding="utf-8")
    if cp.returncode != 0 or not rj.is_file():
        return {"error": "Blender exited %s: %s" % (cp.returncode, (cp.stderr or cp.stdout)[-800:])}
    return json.loads(rj.read_text(encoding="utf-8"))

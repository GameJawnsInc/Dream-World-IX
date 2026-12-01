r"""THE VIEW FRAME -- how a summon's PSX-native world becomes a correctly handed glTF, for viewing only.

WHY A SECOND FRAME
------------------
The special-effect plugin draws a summon (creature, props, particles) in a RIGHT-handed world: x right,
y down, z forward. Its view rotation ``M.R`` has ``det = +0.997..+0.9996`` on every frame that has a camera,
over all 18 creature casts measured (the one exception, Ark ef381 f422, is an all-zero M with no camera;
studies/summon-viewing-export/PLAN.md, the viewing survey), and Memoria's ``PsxCamera`` builds the
Unity view as ``diag(1,-1,-1) * R * diag(1,-1,1)`` -- a proper image of that world. The kit's shared glTF
converter (``models/gltf.py``) negates Y alone. That is right for Unity-side model data, whose displayed
world is itself reflected, but for this data it is a reflection: a summon exported through it is a
left-right MIRROR of the game (renders through a proper camera matched the game only after a flip).

THE FRAME
---------
``E = Rx(180) * s``: ``(x, y, z) -> (x, -y, -z) * s``, ``det +1``. Y-down becomes Y-up, the handedness is
kept, nothing is mirrored. It is realised WITHOUT touching the shared converter: the model is
PRE-CONDITIONED with ``Z = diag(1, 1, -1)`` and then handed to the unchanged emitter, which applies its
``D = diag(1, -1, 1)`` and its ``[a, c, b]`` index reversal. ``D * Z = Rx(180)``.

* positions, bone translations, normals, clip positions: ``(x, y, z) -> (x, y, -z)``;
* rotation quaternions: ``(x, y, z, w) -> (-x, -y, z, w)`` (conjugation by the z-flip); the emitter's
  ``_cquat`` then gives ``(x, -y, -z, w)``, which is conjugation by ``Rx(180)``;
* triangle order: LEFT ALONE. ``Z`` flips orientation once and ``D`` + the reversal keep it, so the PSX front
  faces -- whose right-hand normal points INTO the surface (the plugin draws the y-down-screen-cross > 0
  class: on Bahamut, 0.986 of the on-screen cross > 0 faces match a drawn primitive within 1 px, against
  0.082 of the cross < 0 faces) -- come out counter-clockwise from OUTSIDE, as glTF expects.

A writer that emits values itself (a camera, the flight) uses :func:`view_point` / :func:`view_quat` /
:func:`view_rotation`, the same composite map.

THE FENCE
---------
A view file is marked ``{"ff9_frame": "psx_view", "view_only": true}`` in ``asset.extras`` AND in every
scene's and node's extras, and its mesh nodes and meshes carry ``models.gltf.VIEW_NAME_MARK`` in their names
(:func:`stamp_view_only`). Blender's exporter always drops ``asset.extras``, keeps node extras only with
Custom Properties on, and always keeps names -- so a view file opened in Blender and re-exported, with either
setting, is still recognised. ``models.gltf.import_gltf`` -- and with it model-import, ``apply_gltf_edit``,
``deploy_edit`` and summon-import's ``.glb`` route -- and ``models.anim.parse_gltf_animations`` refuse it.
What the fence cannot see: a NEW mesh a user skins to a view file's armature and exports alone with Custom
Properties off carries no mark (bone names are left plain). The rig to skin against is ``summon-rig-ref``.
``summon-export``, ``summon-rig-ref`` and both summon-import routes keep the legacy frame unchanged.

THE TIME BASE
-------------
One plugin ``frameIndex`` = one battle tick = 1/15 s (Memoria ``BattleTPS = 15``; one ``SFX_Update`` per
tick -- read from source, not timed in game). A view file keys frameIndex ``f`` at ``t = f / 15``, so a
Blender scene at 15 fps shows plugin frame ``f`` on scene frame ``f``. glTF needs strictly increasing key
times; the plugin repeats its last frameIndex, so :func:`strict_frames` drops repeats.

Pure functions; no I/O. Nothing here embeds or reads game bytes.
"""
from __future__ import annotations

from typing import Iterable, List, Sequence, Tuple

from ...models import gltf as _gltf
from ...models._gltf_io import GltfBuffer

__all__ = [
    "FRAME_TAG", "FPS", "SCALE",
    "view_point", "view_quat", "view_rotation",
    "precondition_model", "precondition_clips", "build_view_gltf",
    "stamp_view_only", "is_view_only",
    "frame_time", "strict_frames",
]

#: the ``asset.extras.ff9_frame`` value a view file carries
FRAME_TAG = "psx_view"
#: plugin frames per second (one frameIndex per battle tick)
FPS = 15.0
#: the uniform unit bake, the same as every kit glTF (FF9's hundreds of units -> a few Blender metres)
SCALE = _gltf.DEFAULT_SCALE


# ---------------------------------------------------------------- the composite map, for direct writers
def view_point(v: Sequence[float], s: float = SCALE) -> List[float]:
    """A PSX-native point -> the view frame: ``(x, -y, -z) * s``."""
    return [v[0] * s, -v[1] * s, -v[2] * s]


def view_quat(q: Sequence[float]) -> List[float]:
    """A PSX-native rotation quaternion ``(x, y, z, w)`` -> the view frame: conjugation by ``Rx(180)``."""
    return [q[0], -q[1], -q[2], q[3]]


def view_rotation(r: Sequence[Sequence[float]]) -> List[List[float]]:
    """A PSX-native 3x3 rotation (row-major) -> the view frame: ``Rx * r * Rx``, ``Rx = diag(1,-1,-1)``."""
    sg = (1.0, -1.0, -1.0)
    return [[sg[i] * r[i][j] * sg[j] for j in range(3)] for i in range(3)]


# ---------------------------------------------------------------- the precondition, for the shared emitter
def _zp(v):
    return [v[0], v[1], -v[2]]


def _zq(q):
    return [-q[0], -q[1], q[2], q[3]]


def precondition_model(model: dict) -> dict:
    """Return a copy of a kit Model struct (``summons.build.adapt_model`` / ``models.extract.read_model``
    shape) pre-conditioned with ``Z = diag(1,1,-1)``, so that ``models.gltf.build_model_gltf`` writes it in
    the view frame. Positions, normals and bone translations flip z; bone rotations are conjugated; bone
    scales, UVs, weights and triangle order are untouched. The input is not modified."""
    out = dict(model)
    out["bones"] = [dict(b, pos=_zp(b["pos"]), rot=_zq(b["rot"])) for b in model["bones"]]
    meshes = []
    for me in model["meshes"]:
        m = dict(me)
        m["verts"] = [_zp(v) for v in me["verts"]]
        if me.get("normals"):
            m["normals"] = [_zp(n) for n in me["normals"]]
        meshes.append(m)
    out["meshes"] = meshes
    return out


def precondition_clips(clips: Iterable[tuple]) -> list:
    """The clip half of :func:`precondition_model`: ``[(label, key, folder, clip)]`` with every clip's
    rotation curves conjugated and position curves z-flipped (scale curves are frame-invariant). Clips that
    are None stay None, as ``build_model_gltf`` skips them."""
    out = []
    for label, key, folder, clip in clips:
        if not clip:
            out.append((label, key, folder, clip))
            continue
        bones = {}
        for path, ch in (clip.get("bones") or {}).items():
            c = dict(ch)
            if ch.get("rot"):
                c["rot"] = [(t, tuple(_zq(q))) for t, q in ch["rot"]]
            if ch.get("pos"):
                c["pos"] = [(t, tuple(_zp(p))) for t, p in ch["pos"]]
            bones[path] = c
        out.append((label, key, folder, dict(clip, bones=bones)))
    return out


#: the round-trip AUTO-DETECT stamps (``models.gltf.source_from_gltf``) a view file must not carry
_ROUTE_KEYS = ("ff9_geo", "ff9_geo_id", "ff9_scale")


def stamp_view_only(gltf: dict) -> dict:
    """Stamp a glTF document VIEW-ONLY, in place (returned for chaining), so it survives Blender:

    * ``asset.extras`` and every scene's and node's extras get ``{"ff9_frame": "psx_view", "view_only": true}``
      (Blender drops ``asset.extras`` on export and keeps node/scene extras only with Custom Properties on);
    * every mesh node and mesh NAME gets ``models.gltf.VIEW_NAME_MARK`` (names survive a default export);
    * the round-trip auto-detect stamps (``ff9_geo`` / ``ff9_geo_id`` / ``ff9_scale``) are removed, so nothing
      routes a view file into an import even before the guard reads the mark."""
    mark = {_gltf.VIEW_FRAME_KEY: FRAME_TAG, _gltf.VIEW_ONLY_KEY: True}
    asset = gltf.setdefault("asset", {"version": "2.0"})
    for holder in [asset, *(gltf.get("scenes") or []), *(gltf.get("nodes") or [])]:
        ex = holder.get("extras") if isinstance(holder.get("extras"), dict) else {}
        ex = {k: v for k, v in ex.items() if k not in _ROUTE_KEYS}
        ex.update(mark)
        holder["extras"] = ex
    for key in ("nodes", "meshes"):
        for obj in gltf.get(key) or []:
            if key == "nodes" and "mesh" not in obj:
                continue                                 # bone names stay boneNNN: Blender shows them as-is
            name = str(obj.get("name") or key[:-1])
            if _gltf.VIEW_NAME_MARK not in name:
                obj["name"] = name + _gltf.VIEW_NAME_MARK
    return gltf


is_view_only = _gltf.is_view_only


def build_view_gltf(model: dict, clips=(), *, scale: float = SCALE, bone_labels: bool = False,
                    buf: GltfBuffer = None) -> tuple:
    """A kit Model struct (+ optional clips) in PSX-native coordinates -> ``(gltf, binary, info)`` in the
    view frame, stamped view-only, through the kit's unchanged glTF builder. The caller writes it
    (``models._gltf_io.write_glb``) -- after adding to it, which is why this does not write. A caller that
    adds accessors passes its own ``buf`` (the returned binary is then only a snapshot)."""
    buf = GltfBuffer() if buf is None else buf
    gltf, info = _gltf.build_model_gltf(precondition_model(model), precondition_clips(clips), buf,
                                        scale=scale, bone_labels=bone_labels)
    return stamp_view_only(gltf), buf.blob, info


# ---------------------------------------------------------------- the time base
def frame_time(frame_index: int) -> float:
    """A plugin frameIndex -> its glTF key time, so a 15 fps scene shows frame ``f`` on scene frame ``f``."""
    return frame_index / FPS


def strict_frames(frames: Iterable[int]) -> List[Tuple[int, int]]:
    """``[(row, frameIndex)]`` keeping only rows whose frameIndex is greater than every earlier one -- glTF
    sampler input must strictly increase, and the plugin repeats its last frameIndex at the end of a run."""
    out: List[Tuple[int, int]] = []
    last = None
    for row, f in enumerate(frames):
        if last is None or f > last:
            out.append((row, f))
            last = f
    return out

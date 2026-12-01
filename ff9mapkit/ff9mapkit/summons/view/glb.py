r"""THE CAST ``.glb`` -- one view-frame glTF document a Blender scene plays as the stock cast.

R2 writes the camera; R3 adds the creature (``creature.py``: the textured model under its flight node,
one STEP track per joint); R5b the props (``props.py``: one grey node per prop track under
``ff9_cast_props``, appended after the creature and the camera). Later rungs add particles (R7) and moving
textures (R8) to the same document and the same animation.

THE PACKAGING RULES (measured in Blender 5.1.1, io_scene_gltf2 5.1.19; each cost a lane a wrong result):

* ONE animation, animation 0 ("cast"): Blender makes only the first glTF animation active and mutes the
  rest, so every track of the cast (camera, flight, props; texture offsets later) is a channel of this one
  animation. The camera and the creature share ONE time input, a key per plugin frame; each prop TRACK has
  its OWN input -- only the keys where its translation, rotation, scale or morph weights change, plus the
  first and last key frame (Ark: 7,756 prop keys, 0.34 MB, against 286,344 keys dense). Blender imports a
  sparse STEP input as-is, CONSTANT, without densifying it (measured on a synthetic cast, R5b S1);
* STEP interpolation: one key per plugin frame, imported as CONSTANT keys -- nothing between frames;
* key times ``frameIndex / 15`` (``frame.frame_time``), strictly increasing: a 15 fps scene shows plugin
  frame f on scene frame f (the add-on sets 15 fps BEFORE importing, since the importer converts times
  with the scene's rate);
* the focal distance animates through ``KHR_animation_pointer`` on ``/cameras/0/perspective/yfov``
  (core glTF cannot animate a camera's fov; Blender 5.1 imports it as an animated lens);
* view-only stamp (``frame.stamp_view_only``): every kit importer refuses this file.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional, Sequence, Tuple

from ...models import _gltf_io
from ...models._gltf_io import FLOAT, GltfBuffer
from . import frame as F

__all__ = ["CAMERA_NODE", "ANIMATION", "cast_document", "write"]

CAMERA_NODE = "ff9_cast_camera"
ANIMATION = "cast"


def cast_document(camera_keys: Sequence, *, effect: int, znear: float = 0.01,
                  zfar: float = 5000.0, creature=None,
                  props: Optional[Callable[[dict, GltfBuffer], object]] = None) -> Tuple[dict, bytes]:
    """``(gltf, binary)`` for a cast whose camera is ``camera_keys`` (``camera.camera_track``). With
    ``creature`` (a ``creature.CreaturePart`` baked on these keys' frames) the document is the creature's
    -- its skinned, textured model under the flight node -- with the camera added, and the cast animation
    carries both on the one time input. ``props`` is called ``props(gltf, buf)`` once the camera is in --
    ``functools.partial(props.attach, pl=..., trs=..., key_frames=...)`` -- and returns a
    ``props.PropsPart`` made on these keys' frames: its nodes follow the creature's and the camera's (their
    indices hold), and its channels, each prop track on its own time input, join the one animation."""
    if not camera_keys:
        raise ValueError("a cast needs at least one camera key")
    if creature is not None and list(creature.track.frames) != [k.frame for k in camera_keys]:
        raise ValueError("the creature was baked on other frames than the camera's keys")
    buf = GltfBuffer() if creature is None else creature.buf
    times = [F.frame_time(k.frame) for k in camera_keys]
    if any(b <= a for a, b in zip(times, times[1:])):
        raise ValueError("camera key times must strictly increase")
    t_in = buf.add(times, FLOAT, "SCALAR", minmax=True)
    t_out = buf.add([c for k in camera_keys for c in k.translation], FLOAT, "VEC3")
    r_out = buf.add([c for k in camera_keys for c in k.rotation], FLOAT, "VEC4")
    y_out = buf.add([k.yfov for k in camera_keys], FLOAT, "SCALAR")
    first = camera_keys[0]
    asset = {"version": "2.0", "generator": "ff9mapkit summon-view",
             "extras": {"ff9_effect": int(effect), "ff9_fps": F.FPS,
                        "ff9_frames": [camera_keys[0].frame, camera_keys[-1].frame]}}
    cam_node = {"name": CAMERA_NODE, "camera": 0, "translation": list(first.translation),
                "rotation": list(first.rotation)}
    cameras = [{"name": CAMERA_NODE, "type": "perspective",
                "perspective": {"yfov": first.yfov, "aspectRatio": 4.0 / 3.0, "znear": znear, "zfar": zfar}}]
    if creature is None:
        ci = 0
        gltf = {"asset": asset, "extensionsUsed": ["KHR_animation_pointer"], "scene": 0,
                "scenes": [{"name": "ef%03d cast" % effect, "nodes": [0]}], "nodes": [cam_node],
                "cameras": cameras}
    else:
        gltf = creature.gltf
        ci = len(gltf["nodes"])
        gltf["nodes"].append(cam_node)
        gltf["asset"] = asset
        gltf["extensionsUsed"] = sorted(set(gltf.get("extensionsUsed") or []) | {"KHR_animation_pointer"})
        gltf["scene"] = 0
        gltf["scenes"][0]["name"] = "ef%03d cast" % effect
        gltf["scenes"][0]["nodes"].append(ci)
        gltf["cameras"] = cameras
    samplers = [{"input": t_in, "output": t_out, "interpolation": "STEP"},
                {"input": t_in, "output": r_out, "interpolation": "STEP"},
                {"input": t_in, "output": y_out, "interpolation": "STEP"}]
    channels = [{"sampler": 0, "target": {"node": ci, "path": "translation"}},
                {"sampler": 1, "target": {"node": ci, "path": "rotation"}},
                {"sampler": 2, "target": {"path": "pointer", "extensions": {
                    "KHR_animation_pointer": {"pointer": "/cameras/0/perspective/yfov"}}}}]
    if creature is not None:
        cs, cc = creature.channels(t_in)
        base = len(samplers)
        samplers += cs
        channels += [dict(c, sampler=c["sampler"] + base) for c in cc]
    if props is not None:
        part = props(gltf, buf)
        if list(part.frames) != [k.frame for k in camera_keys]:
            raise ValueError("the props were placed on other frames than the camera's keys")
        ps, pc = part.channels()
        base = len(samplers)
        samplers += ps
        channels += [dict(c, sampler=c["sampler"] + base) for c in pc]
    gltf["animations"] = [{"name": ANIMATION, "samplers": samplers, "channels": channels}]
    gltf["accessors"] = buf.accessors
    gltf["bufferViews"] = buf.bufferViews
    F.stamp_view_only(gltf)
    return gltf, bytes(buf.blob)


def write(gltf: dict, blob: bytes, path) -> Path:
    """Write the document (the caller guards the location)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    _gltf_io.write_glb(gltf, blob, path)
    return path

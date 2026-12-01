"""THE VIEW SIDECAR -- ``<name>.view.json`` beside a cast ``.glb``: how Blender must be set up to play it.

The kit writes it (``summon-view export``); the Blender add-on reads it BEFORE importing the ``.glb``,
because Blender's glTF importer converts key times with the scene's frame rate at import time and leaves
the frame range at 1-250 (a cast runs 400-1,700 frames). This file is VENDORED into the add-on
(``blender/build_addon.py`` ``VENDORED_EXTRA``; ``blender/tests/test_vendor_sync.py`` keeps the copies
equal), so it imports nothing but the standard library.

Schema ``ff9mapkit.summon_view`` major 1. A reader refuses another schema or major. Optional keys:
``mesh_visibility`` (a mesh node's name -> ``[[frame, visible], ...]`` at the frames its visibility
changes: the summon's per-mesh hide mask, which glTF cannot animate in Blender) and ``creature`` (what the
cast holds of the summoned creature).
"""
from __future__ import annotations

import json

SCHEMA = "ff9mapkit.summon_view"
MAJOR = 1
SUFFIX = ".view.json"

#: key -> type, for validation (all required)
_FIELDS = {
    "schema": str, "major": int, "effect": int, "glb": str, "fps": (int, float),
    "frame_start": int, "frame_end": int, "resolution": list, "visible_rows": int,
    "camera_node": str, "view_transform": str, "notes": list,
}


def make(*, effect: int, glb: str, frame_start: int, frame_end: int, camera_node: str, fps: float = 15.0,
         resolution=(320, 240), visible_rows: int = 220, view_transform: str = "Standard", notes=(),
         **extra) -> dict:
    """A sidecar document. ``extra`` keys (provenance: hashes, roll, caster) ride along unvalidated."""
    doc = {"schema": SCHEMA, "major": MAJOR, "effect": int(effect), "glb": glb, "fps": fps,
           "frame_start": int(frame_start), "frame_end": int(frame_end), "resolution": list(resolution),
           "visible_rows": int(visible_rows), "camera_node": camera_node, "view_transform": view_transform,
           "notes": list(notes)}
    doc.update(extra)
    return validate(doc)


def validate(doc: dict) -> dict:
    if not isinstance(doc, dict):
        raise ValueError("a view sidecar is a JSON object")
    if doc.get("schema") != SCHEMA:
        raise ValueError("not an ff9mapkit summon view sidecar (schema %r)" % doc.get("schema"))
    if doc.get("major") != MAJOR:
        raise ValueError("view sidecar schema %s.x; this reader knows %d.x -- re-export the cast"
                         % (doc.get("major"), MAJOR))
    for key, typ in _FIELDS.items():
        if key not in doc:
            raise ValueError("view sidecar is missing %r" % key)
        if not isinstance(doc[key], typ) or isinstance(doc[key], bool):
            raise ValueError("view sidecar %r has the wrong type (%r)" % (key, type(doc[key]).__name__))
    if not doc["frame_start"] <= doc["frame_end"]:
        raise ValueError("view sidecar frame range %d..%d is empty" % (doc["frame_start"], doc["frame_end"]))
    if len(doc["resolution"]) != 2 or not all(isinstance(v, int) and v > 0 for v in doc["resolution"]):
        raise ValueError("view sidecar resolution must be two positive integers")
    if not 0 < doc["fps"] <= 240 or doc["fps"] != int(doc["fps"]):
        # whole numbers only: Blender's glTF importer converts node keys with fps * fps_base but pointer
        # (lens) keys with fps alone, so a fractional rate would put the camera and its zoom on different frames
        raise ValueError("view sidecar fps %r is not a whole frame rate" % doc["fps"])
    vis = doc.get("mesh_visibility", {})
    if not isinstance(vis, dict):
        raise ValueError("view sidecar mesh_visibility must map a mesh node's name to its keys")
    for name, runs in vis.items():
        # [[frame, visible], ...] at the frames a mesh's visibility changes (the summon's hide mask)
        ok = isinstance(runs, list) and runs and all(
            isinstance(r, list) and len(r) == 2 and isinstance(r[0], int) and not isinstance(r[0], bool)
            and isinstance(r[1], bool) for r in runs)
        if not ok or any(b[0] <= a[0] for a, b in zip(runs, runs[1:])):
            raise ValueError("view sidecar mesh_visibility[%r] is not a list of [frame, visible] on increasing "
                             "frames" % name)
    return doc


def dumps(doc: dict) -> str:
    return json.dumps(validate(doc), sort_keys=True, indent=1) + "\n"


def loads(text: str) -> dict:
    return validate(json.loads(text))

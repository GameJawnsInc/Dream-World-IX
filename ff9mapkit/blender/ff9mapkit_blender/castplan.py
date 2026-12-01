"""The bpy-free half of Import Summon Cast: read a cast's ``.view.json`` and say how the scene must be set up.

``ff9mapkit summon-view`` writes ``<run>_cast.glb`` and ``<run>_cast.view.json`` side by side. Blender's glTF
importer converts key times with the scene's CURRENT frame rate and leaves the range at 1-250, so the scene
is set up from the sidecar BEFORE the import (``summon_ops``). Kept free of ``bpy`` so it is tested on CI.
The add-on only reads files the kit wrote; it never runs the kit (it reports the command instead).
"""

from __future__ import annotations

import re
from pathlib import Path

from .vendor import summon_view_manifest as MAN


def sidecar_for(glb_path) -> Path:
    """``<x>.glb`` -> ``<x>.view.json`` beside it."""
    p = Path(glb_path)
    return p.with_name(p.stem + MAN.SUFFIX)


def border_for(resolution, visible_rows: int):
    """The render border (min_x, max_x, min_y, max_y) showing only the TOP ``visible_rows`` of the plane
    (Memoria shows rows 0-219 of the PSX 320x240 plane; Blender's border y runs from the bottom)."""
    h = resolution[1]
    rows = max(1, min(int(visible_rows), h))
    return 0.0, 1.0, (h - rows) / h, 1.0


def load_plan(glb_path) -> dict:
    """The scene plan for a cast ``.glb``, from its sidecar. Raises ``FileNotFoundError`` / ``ValueError``."""
    side = sidecar_for(glb_path)
    if not side.is_file():
        raise FileNotFoundError(
            "no %s beside %s -- import the .glb that `ff9mapkit summon-view` wrote, with its sidecar"
            % (side.name, Path(glb_path).name))
    doc = MAN.loads(side.read_text(encoding="utf-8"))           # refuses a fractional fps (see the schema)
    return {
        "effect": doc["effect"],
        "fps": int(doc["fps"]), "fps_base": 1.0,
        "frame_start": doc["frame_start"], "frame_end": doc["frame_end"],
        "resolution": tuple(doc["resolution"]),
        "border": border_for(doc["resolution"], doc["visible_rows"]),
        "camera_node": doc["camera_node"],
        "view_transform": doc["view_transform"],
        "notes": list(doc["notes"]),
        "mesh_visibility": dict(doc.get("mesh_visibility") or {}),
    }


def find_named(names, node: str):
    """The imported object's name for a glTF node: the node name, or it with Blender's ``.001`` dedup
    suffix (the newest when several). None if absent."""
    pat = re.compile(r"^%s(\.(\d+))?$" % re.escape(node))
    hits = [(int(m.group(2) or 0), n) for n in names for m in [pat.match(n)] if m]
    return max(hits)[1] if hits else None


def find_camera(names, camera_node: str):
    """The imported camera object's name (:func:`find_named`)."""
    return find_named(names, camera_node)


def hide_keys(runs):
    """A mesh's sidecar visibility runs ``[[frame, visible], ...]`` -> the ``(frame, hidden)`` keyframes to
    insert on its object's ``hide_viewport`` and ``hide_render`` (boolean keys hold until the next one)."""
    return [(int(f), not bool(v)) for f, v in runs]


def summon_view_argv(effect: int, out=None) -> list:
    """The command that makes a cast to import: ``ff9mapkit summon-view make --ef N [--out DIR]``."""
    argv = ["summon-view", "make", "--ef", str(int(effect))]
    if out:
        argv += ["--out", str(out)]
    return argv

"""THE VIEW SIDECAR -- ``<name>.view.json`` beside a cast ``.glb``: how Blender must be set up to play it.

The kit writes it (``summon-view export``); the Blender add-on reads it BEFORE importing the ``.glb``,
because Blender's glTF importer converts key times with the scene's frame rate at import time and leaves
the frame range at 1-250 (a cast runs 400-1,700 frames). This file is VENDORED into the add-on
(``blender/build_addon.py`` ``VENDORED_EXTRA``; ``blender/tests/test_vendor_sync.py`` keeps the copies
equal), so it imports nothing but the standard library.

Schema ``ff9mapkit.summon_view`` major 1. A reader refuses another schema or major. Optional keys:
``mesh_visibility`` (a mesh node's name -> ``[[frame, visible], ...]`` at the frames its visibility
changes: the summon's per-mesh hide mask, which glTF cannot animate in Blender), ``creature`` (what the
cast holds of the summoned creature) and ``props`` (version 1: the cast's prop nodes and how its prop draws
were placed -- validated here, because the add-on reads it):

* ``nodes``: a prop node's name (as the ``.glb`` names it) -> ``geom`` / ``twins`` (hex strings), ``bones``,
  ``exploded``, ``targets`` (morph targets), ``draws`` (keys shown), ``slots`` (linked slot numbers);
* ``draws`` / ``claims``: counts (``draws.by_tier``: tier -> count); ``unidentified``: counts, plus
  ``by_class`` / ``by_geom`` (name -> count); ``view_word``: ``{"values": count}``; ``disclosures``: strings.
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
    if "props" in doc:
        _check_props(doc["props"])
    return doc


#: the ``props`` block's version this reader knows
PROPS_VERSION = 1
#: the counts each ``props`` section must hold (more counts may ride along; every one is a count)
_PROPS_COUNTS = {
    "draws": ("heads", "with_packets", "identified", "linked", "link_overruled", "lag1", "stacked",
              "twin_unresolved"),
    "unidentified": ("heads", "window_prims"),
    "claims": ("props", "creature_window", "window_unclaimed", "pre"),
    "view_word": ("values",),
}
#: each ``props.draws`` / ``props.unidentified`` key that maps names to counts rather than being one
_PROPS_TALLIES = {"draws": ("by_tier",), "unidentified": ("by_class", "by_geom")}


def _count(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def _hex(v) -> bool:
    if not isinstance(v, str) or not v.startswith("0x"):
        return False
    try:
        int(v, 16)
    except ValueError:
        return False
    return True


def _tally(v) -> bool:
    return isinstance(v, dict) and all(isinstance(k, str) and _count(n) for k, n in v.items())


def _check_props(p) -> None:
    def bad(what):
        raise ValueError("view sidecar props: %s" % what)
    if not isinstance(p, dict):
        bad("not an object")
    if p.get("version") != PROPS_VERSION or isinstance(p.get("version"), bool):
        bad("version %r; this reader knows %d -- re-export the cast" % (p.get("version"), PROPS_VERSION))
    nodes = p.get("nodes")
    if not isinstance(nodes, dict):
        bad("nodes must map a prop node's name to what it holds")
    for name, n in nodes.items():
        ok = (isinstance(name, str) and name and isinstance(n, dict) and _hex(n.get("geom"))
              and isinstance(n.get("twins"), list) and all(_hex(t) for t in n["twins"])
              and _count(n.get("bones")) and n["bones"] >= 1 and isinstance(n.get("exploded"), bool)
              and _count(n.get("targets")) and _count(n.get("draws"))
              and isinstance(n.get("slots"), list) and all(_count(s) for s in n["slots"]))
        if not ok:
            bad("node %r is not {geom, twins, bones, exploded, targets, draws, slots}" % (name,))
    for sec, need in _PROPS_COUNTS.items():
        d = p.get(sec)
        if not isinstance(d, dict):
            bad("%s must be an object" % sec)
        tallies = _PROPS_TALLIES.get(sec, ())
        for k in need + tallies:
            if k not in d:
                bad("%s is missing %r" % (sec, k))
        for k, v in d.items():
            if not (_tally(v) if k in tallies else _count(v)):
                bad("%s[%r] is not %s" % (sec, k, "a name -> count map" if k in tallies else "a count"))
    if not isinstance(p.get("disclosures"), list) or not all(isinstance(s, str) for s in p["disclosures"]):
        bad("disclosures must be a list of strings")


def dumps(doc: dict) -> str:
    return json.dumps(validate(doc), sort_keys=True, indent=1) + "\n"


def loads(text: str) -> dict:
    return validate(json.loads(text))

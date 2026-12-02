"""THE VIEW SIDECAR -- ``<name>.view.json`` beside a cast ``.glb``: how Blender must be set up to play it.

The kit writes it (``summon-view export``); the Blender add-on reads it BEFORE importing the ``.glb``,
because Blender's glTF importer converts key times with the scene's frame rate at import time and leaves
the frame range at 1-250 (a cast runs 400-1,700 frames). This file is VENDORED into the add-on
(``blender/build_addon.py`` ``VENDORED_EXTRA``; ``blender/tests/test_vendor_sync.py`` keeps the copies
equal), so it imports nothing but the standard library.

Schema ``ff9mapkit.summon_view`` major 1. A reader refuses another schema or major. Optional keys:
``mesh_visibility`` (a mesh node's name -> ``[[frame, visible], ...]`` at the frames its visibility
changes: the summon's per-mesh hide mask, which glTF cannot animate in Blender), ``creature`` (what the
cast holds of the summoned creature) and ``props`` (the cast's prop nodes and how its prop draws were placed --
validated here, because the add-on reads it), in one of :data:`PROPS_VERSIONS`:

* version 1 (R5b's grey props; ``--no-look``): ``nodes``: a prop node's name (as the ``.glb`` names it) ->
  ``geom`` / ``twins`` (hex strings), ``bones``, ``exploded``, ``targets`` (morph targets), ``draws`` (keys shown),
  ``slots`` (linked slot numbers); ``draws`` / ``claims``: counts (``draws.by_tier``: tier -> count);
  ``unidentified``: counts, plus ``by_class`` / ``by_geom`` (name -> count); ``view_word``: ``{"values": count}``;
  ``disclosures``: strings. No ``look``.
* version 2 (R5c, the props' LOOK): version 1's, with ``draws.with_polys`` / ``written`` / ``off_keys`` REQUIRED
  counts, and ``look`` (:func:`_check_look`: the look's settings, page images, faces by kind, 15bpp routes, face-draw
  counts -- every drawn class named --, the SUB counts, lacking packets, guards, each section's counts held against
  the others'; ``fade`` and ``fold`` when present -- ``fade`` (R5c S8, THE FADE LAW): a prop node's name, one of
  ``nodes`` -> its change-only ``[[frame, permille 0-4000], ...]`` on increasing frames). THE GAMMA CAST: the
  sidecar's ``view_transform`` is ``"Raw"`` exactly when the look wrote a look material (``faces.vram + faces.none
  > 0``), ``"Standard"`` otherwise -- a v2 sidecar that disagrees is refused, so a reader may key its colour
  management on ``view_transform`` alone.

A props (or look) version newer than this reader knows is refused with "update the add-on"; an older or malformed
one with "re-export the cast".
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
        if doc["props"]["version"] >= 2:
            # THE GAMMA CAST: Raw exactly when the look wrote a look material (a vram or untextured face)
            f = doc["props"]["look"]["faces"]
            want = "Raw" if f["vram"] + f["none"] > 0 else "Standard"
            if doc["view_transform"] != want:
                raise ValueError("view sidecar view_transform %r: a cast whose look writes %d look material face(s) is "
                                 "%r (THE GAMMA CAST)" % (doc["view_transform"], f["vram"] + f["none"], want))
    return doc


#: the ``props`` block's versions this reader knows: 1 (R5b's grey props) and 2 (R5c: with the ``look``)
PROPS_VERSIONS = (1, 2)
#: the ``props.look`` block's versions this reader knows
LOOK_VERSIONS = (1,)
#: the counts each ``props`` section must hold (more counts may ride along; every one is a count)
_PROPS_COUNTS = {
    "draws": ("heads", "with_packets", "identified", "linked", "link_overruled", "lag1", "stacked",
              "twin_unresolved"),
    "unidentified": ("heads", "window_prims"),
    "claims": ("props", "creature_window", "window_unclaimed", "pre"),
    "view_word": ("values",),
}
#: ... and the counts version 2 adds to them
_PROPS_COUNTS_V2 = {"draws": ("with_polys", "written", "off_keys")}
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


def _version(v, known, bad) -> int:
    """A block's version, one of ``known``: newer -> "update the add-on", anything else -> "re-export the cast"."""
    if isinstance(v, int) and not isinstance(v, bool) and v > max(known):
        bad("version %d; this reader knows %s -- update the add-on" % (v, ", ".join(map(str, known))))
    if not isinstance(v, int) or isinstance(v, bool) or v not in known:
        bad("version %r; this reader knows %s -- re-export the cast" % (v, ", ".join(map(str, known))))
    return v


def _check_props(p) -> None:
    def bad(what):
        raise ValueError("view sidecar props: %s" % what)
    if not isinstance(p, dict):
        bad("not an object")
    version = _version(p.get("version"), PROPS_VERSIONS, bad)
    if version == 1 and "look" in p:
        bad("a look block needs props version 2 -- re-export the cast")
    if version >= 2:
        for sec, need in _PROPS_COUNTS_V2.items():
            for k in need:
                if k not in (p.get(sec) if isinstance(p.get(sec), dict) else {}):
                    bad("%s is missing %r (version %d)" % (sec, k, version))
        if "look" not in p:
            bad("version %d is missing its look" % version)
        _check_look(p["look"])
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
    if version >= 2:                                    # THE FADE LAW's runs key a written prop node, by its name
        stray = sorted(set(p["look"].get("fade") or ()) - set(nodes))
        if stray:
            bad("look.fade names %s, no prop node of this cast" % ", ".join(map(repr, stray[:3])))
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


#: the ``props.look`` block (R5c): each section's REQUIRED counts and name -> count maps (more counts may ride along
#: in a section -- every value a count, or in ``face_draws`` a name -> count map); ``settings`` / ``images`` /
#: ``fade`` / ``fold`` are checked apart
_LOOK_COUNTS = {
    "faces": (("vram", "none", "unbound", "inexact_only", "15bpp"), ()),
    "face_draws": (("exact", "inexact", "15bpp", "arity_mismatch", "knee"), ("off_modal", "classes")),
    "sub": (("faces_first", "faces_after", "minority"), ("off_modal",)),
    "lacking": (("packets", "bindings"), ()),
    "guards": (("raw", "stp_clear", "untextured_before_e1", "mesh_overflow", "misfit_draws", "decode_error"), ()),
}
#: the drawn classes ``face_draws.classes`` names, every one (look.CLASS_NAMES)
_CLASSES = ("OPA", "ADD63", "ADD127", "ADD31", "SUB")
#: ... the keys each of those maps must hold
_LOOK_MAPS = {("face_draws", "off_modal"): ("binding", "uv", "class"), ("face_draws", "classes"): _CLASSES,
              ("sub", "off_modal"): ("face_draws", "faces", "first", "after")}
#: the look's top-level keys: required, then optional (S8's fade, S9's fold)
_LOOK_KEYS = ("version", "settings", "images", "faces", "routes", "face_draws", "sub", "lacking", "guards")
_LOOK_OPTIONAL = ("fade", "fold")
#: THE SCALE's colour per ``col_intensity`` (look.COLOR_DATA) and the cutout per ``col_threshold`` (look.THRESHOLD)
_COLOR_DATA = (1.0, 1.5, 2.0)
_THRESHOLDS = (0.0295, 0.05)
#: the words a 15bpp route is made of (joined by ``+``: look.route_of)
_ROUTE_WORDS = ("BLUR", "GENERATED", "BACKGROUND", "VRAM", "MIXED", "UNREAD", "UNPORTED", "UNMEASURED")
#: a page image's name: its binding (look.IMAGE_NAME)
_IMAGE_NAME = "ff9_prop_page_%04x_%04x"
_FOLD_COUNTS = ("quads", "targets", "weighted_tracks", "refused_families", "refused_quads")
#: a fade run's permille: 0 .. 4000 (k up to 4)
_FADE_MAX = 4000


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _check_look(lk) -> None:
    """The ``props.look`` block (R5c, look.py's ``LookPlan.block``): each section's counts (``_count`` / ``_tally`` /
    ``_hex``), and the counts against each other -- the settings' colour is its ``col_intensity``'s scale and the
    threshold one of the two cutouts; every drawn class is named; ``faces.unbound`` holds its ``inexact_only`` and
    decode-error faces; the SUB off-modal faces and the lacking bindings each have a face-draw / packet and exist
    where those do; the routes sum to ``faces.15bpp``, each route's words once; an image per worn binding (none
    without a vram face, never more than those faces), each decoded at a face-draw of its span."""
    def bad(what):
        raise ValueError("view sidecar props.look: %s" % what)
    if not isinstance(lk, dict):
        bad("not an object")
    _version(lk.get("version"), LOOK_VERSIONS, bad)
    for k in _LOOK_KEYS:
        if k not in lk:
            bad("missing %r" % k)
    extra = sorted(set(lk) - set(_LOOK_KEYS) - set(_LOOK_OPTIONAL))
    if extra:
        bad("unknown key(s) %s" % ", ".join(map(repr, extra)))
    s = lk["settings"]
    if not (isinstance(s, dict) and _count(s.get("col_intensity")) and s["col_intensity"] <= 2
            and _num(s.get("color")) and s["color"] == _COLOR_DATA[s["col_intensity"]]
            and _count(s.get("sub_order")) and s["sub_order"] <= 2 and _count(s.get("add_order")) and s["add_order"] <= 1
            and _num(s.get("threshold")) and s["threshold"] in _THRESHOLDS
            and isinstance(s.get("sub_swaps"), list)
            and all(isinstance(w, list) and len(w) == 2 and _count(w[0]) and _count(w[1]) and w[1] <= 2
                    for w in s["sub_swaps"])
            and all(b[0] > a[0] for a, b in zip(s["sub_swaps"], s["sub_swaps"][1:]))):
        bad("settings must be {col_intensity 0-2, color its scale (%s), sub_order 0-2, add_order 0-1, threshold %s, "
            "sub_swaps [[frame, order], ...] on increasing frames}" % (" / ".join(map(str, _COLOR_DATA)),
                                                                       " | ".join(map(str, _THRESHOLDS))))
    for sec, (need, maps) in _LOOK_COUNTS.items():
        d = lk[sec]
        if not isinstance(d, dict):
            bad("%s must be an object" % sec)
        for k in need + maps:
            if k not in d:
                bad("%s is missing %r" % (sec, k))
        for k, v in d.items():
            if k in maps or (sec == "face_draws" and isinstance(v, dict)):
                if not _tally(v) or not all(m in v for m in _LOOK_MAPS.get((sec, k), ())):
                    bad("%s[%r] is not a name -> count map%s" % (sec, k, " holding %s" % ", ".join(
                        _LOOK_MAPS[(sec, k)]) if _LOOK_MAPS.get((sec, k)) else ""))
            elif not _count(v):
                bad("%s[%r] is not a count" % (sec, k))
    if set(lk["face_draws"]["classes"]) - set(_CLASSES):
        bad("face_draws.classes names a class not in %s" % ", ".join(_CLASSES))
    # the sections' counts against each other: each a subset, or each side present exactly when the other is
    f, so, la = lk["faces"], lk["sub"]["off_modal"], lk["lacking"]
    if f["inexact_only"] + lk["guards"]["decode_error"] > f["unbound"]:
        bad("faces.unbound %d does not hold its %d inexact_only and %d decode_error face(s)"
            % (f["unbound"], f["inexact_only"], lk["guards"]["decode_error"]))
    if so["first"] + so["after"] != so["face_draws"]:
        bad("sub.off_modal first + after is not its face_draws")
    if so["faces"] > so["face_draws"] or (so["faces"] == 0) != (so["face_draws"] == 0):
        bad("sub.off_modal: %d face(s) for %d face-draw(s) -- each face has one, each face-draw is on one"
            % (so["faces"], so["face_draws"]))
    if la["bindings"] > la["packets"] or (la["bindings"] == 0) != (la["packets"] == 0):
        bad("lacking: %d binding(s) for %d packet(s) -- each binding has one, each packet has one"
            % (la["bindings"], la["packets"]))
    r = lk["routes"]
    if not _tally(r) or any(not w or set(w.split("+")) - set(_ROUTE_WORDS)
                            or len(set(w.split("+"))) != len(w.split("+")) for w in r):
        bad("routes must map a 15bpp route (%s, each at most once, joined by +) to a count" % ", ".join(_ROUTE_WORDS))
    if sum(r.values()) != lk["faces"]["15bpp"]:
        bad("routes count %d face(s), faces.15bpp %d" % (sum(r.values()), lk["faces"]["15bpp"]))
    ims = lk["images"]
    if not isinstance(ims, dict):
        bad("images must map a page image's name to its binding and counts")
    if len(ims) > f["vram"] or bool(ims) != (f["vram"] > 0):
        bad("%d page image(s) for %d vram face(s) -- every vram face wears an image, every image is worn"
            % (len(ims), f["vram"]))
    for name, e in ims.items():
        ok = (isinstance(e, dict) and _hex(e.get("tpage")) and _hex(e.get("clut")) and e.get("depth") in (4, 8)
              and not isinstance(e.get("depth"), bool)
              and all(_count(e.get(k)) for k in ("frame", "changes", "versions", "face_draws", "frozen"))
              and isinstance(e.get("span"), list) and len(e["span"]) == 2 and all(_count(f) for f in e["span"]))
        if not ok:
            bad("image %r is not {tpage, clut, depth 4|8, frame, span [first, last], changes, versions, face_draws, "
                "frozen}" % (name,))
        if name != _IMAGE_NAME % (int(e["tpage"], 16), int(e["clut"], 16)):
            bad("image %r is not named for its binding (%s)" % (name, _IMAGE_NAME % (int(e["tpage"], 16),
                                                                                      int(e["clut"], 16))))
        if not (e["span"][0] <= e["frame"] <= e["span"][1] and e["frozen"] <= e["face_draws"]
                and e["face_draws"] >= 1 and 1 <= e["versions"] <= e["changes"] + 1):
            bad("image %r: its frame lies outside its span, no face-draw (it is decoded at one), more face-draws "
                "frozen than drawn, or versions not in 1 .. changes + 1" % (name,))
    if "fade" in lk:
        fade = lk["fade"]
        if not isinstance(fade, dict):
            bad("fade must map a prop node's name to its [frame, permille] runs")
        for node, runs in fade.items():
            ok = (isinstance(node, str) and node and isinstance(runs, list) and runs
                  and all(isinstance(w, list) and len(w) == 2 and isinstance(w[0], int) and not isinstance(w[0], bool)
                          and _count(w[1]) and w[1] <= _FADE_MAX for w in runs))
            if not ok or any(b[0] <= a[0] for a, b in zip(runs, runs[1:])):
                bad("fade[%r] is not a list of [frame, permille 0-%d] on increasing frames" % (node, _FADE_MAX))
            if any(b[1] == a[1] for a, b in zip(runs, runs[1:])):
                bad("fade[%r] repeats a permille: its runs are change-only (THE FADE LAW)" % (node,))
    if "fold" in lk:
        fo = lk["fold"]
        if not isinstance(fo, dict) or any(k not in fo for k in _FOLD_COUNTS) or not all(_count(v) for v in fo.values()):
            bad("fold must hold the counts %s" % ", ".join(_FOLD_COUNTS))


def dumps(doc: dict) -> str:
    return json.dumps(validate(doc), sort_keys=True, indent=1) + "\n"


def loads(text: str) -> dict:
    return validate(json.loads(text))

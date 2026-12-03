"""The bpy-free half of Import Summon Cast: read a cast's ``.view.json`` and say how the scene must be set up.

``ff9mapkit summon-view`` writes ``<run>_cast.glb`` and ``<run>_cast.view.json`` side by side. Blender's glTF
importer converts key times with the scene's CURRENT frame rate and leaves the range at 1-250, so the scene
is set up from the sidecar BEFORE the import (``summon_ops``). Kept free of ``bpy`` so it is tested on CI.
The add-on only reads files the kit wrote; it never runs the kit (it reports the command instead).

THE LOOK (R5c, add-on 0.9.36): a cast whose props carry their look (the sidecar's props version 2, ``props.look``)
textures them. :func:`load_plan` says so (``look``: the look's settings, its fade runs and the counts the report line
names) and whether the cast is a GAMMA cast (``gamma``: THE GAMMA CAST -- ``view_transform`` "Raw", which the kit
writes, and its validator holds, exactly when the look wrote a textured or untextured look material): only then does
Import Cast mark the images it created Non-Color, so every other cast (R5b's ``--no-look``, a cast without props, an
all-grey look) imports exactly as 0.9.35 imported it. A gamma cast also turns EEVEE's shadows off (``shadows_off``,
THE SHADOW SWITCH): the game draws none, and EEVEE reserves shadow pages over every blended prop's bounding box until
the pool overflows. :func:`material_recipe` turns one look material's extras into
the shading Memoria's per-FRAGMENT equation asks for (``summon_ops`` builds it by ADDING nodes):

* ``opa``         -- alpha-over: textured, the texel alpha where it reaches ``ff9_alpha_cut`` (Memoria's _Threshold
  discard), else nothing; untextured, the colour itself. DITHERED either way (THE DEPTH LAW): Memoria's opaque pass
  writes depth and every later draw tests it, and only EEVEE's DITHERED method keeps a depth buffer -- BLENDED sorts
  whole objects, and on the real casts hid textured props behind an opaque backdrop. Memoria's opaque shader blends
  AND writes depth; no EEVEE method does both, so a cutout edge's fractional bilinear alpha is dithered rather than
  blended (THE DITHER, disclosed by the kit and measured by BLENDER-R).
* ``add``         -- the background plus colour x texel alpha. BLENDED.
* ``sub_hidden``  -- a SUB face drawn sub-FIRST subtracts only from the battle scene the cast lacks: nothing shown.
* ``sub_standin`` -- a SUB face drawn after other SFX: the background x (1 - colour), the stand-in for B - F (EEVEE
  clamps a negative emission). BLENDED.
* ``keep``        -- the importer's graph, untouched: a grey placeholder (``unbound``, ``15bpp``) or a material the
  look does not name.

The colour is Memoria's vertex factor clip(COLOR_0 x ``ff9_vscale`` [x the node's fade]) times the texel. Two viewer
differences stay and are disclosed by the kit, never claimed away: THE KNEE (Memoria saturates each vertex before
interpolating; Blender clamps the interpolated colour) and THE MIP (EEVEE mip-averages a minified image; Memoria's PSX
textures have no mips). :func:`fade_keys` / :func:`fade_targets` key a node's fade (the sidecar's ``props.look.fade``
runs, when the kit writes them) on the object that renders it: the node's own MESH object, or -- a multi-bone node,
which Blender makes an ARMATURE -- the MESH objects parented to it, never the armature (a property no shader reads).
"""

from __future__ import annotations

import json
import math
import re
import struct
from pathlib import Path

from .vendor import summon_view_manifest as MAN

#: the ``asset.generator`` every cast ``ff9mapkit summon-view`` writes carries (``summons/view/glb.py``)
CAST_GENERATOR = "ff9mapkit summon-view"

#: :func:`material_recipe`'s kinds
RECIPE_KINDS = ("opa", "add", "sub_hidden", "sub_standin", "keep")
#: a look material's ``ff9_vscale`` lies in [0, VSCALE_MAX] (Memoria's colour intensity <= 2.0 x a_eff / 255 <= 2.0;
#: the kit's fade, <= 4000 permille, keyed on the object, never in it) -- anything else is refused
VSCALE_MAX = 4.0
#: the custom property a look material's colour reads per OBJECT (the fade), 1.0 when unfaded
FADE_PROPERTY = "ff9_fade"


def sidecar_for(glb_path) -> Path:
    """``<x>.glb`` -> ``<x>.view.json`` beside it."""
    p = Path(glb_path)
    return p.with_name(p.stem + MAN.SUFFIX)


def check_cast_glb(glb_path, effect: int) -> None:
    """THE CAST'S OWN FILE: refuse, before any import, a ``.glb`` the kit did not write beside its sidecar -- its
    ``asset.generator`` not :data:`CAST_GENERATOR`, or its ``asset.extras.ff9_effect`` not the sidecar's effect.
    Blender's File > Export over a cast keeps the name and replaces the file (generator "Khronos glTF Blender I/O",
    asset extras dropped): the owner's Ark import then died inside the glTF importer (ZeroDivisionError on a
    re-saved armature's scale 0) with no word about why. Raises ``ValueError`` naming what wrote the file."""
    p = Path(glb_path)
    with p.open("rb") as f:
        head = f.read(20)
        if len(head) < 20 or head[:4] != b"glTF" or head[16:20] != b"JSON":
            raise ValueError("%s is not a binary glTF (.glb): import the .glb that `ff9mapkit summon-view` wrote"
                             % p.name)
        asset = json.loads(f.read(struct.unpack_from("<I", head, 12)[0])).get("asset") or {}
    gen = asset.get("generator")
    if gen != CAST_GENERATOR:
        raise ValueError("%s was written by %r, not `ff9mapkit summon-view` (a cast saved over from Blender's File > "
                         "Export no longer matches its sidecar): re-export it with `ff9mapkit summon-view make --ef N`"
                         % (p.name, gen))
    got = (asset.get("extras") or {}).get("ff9_effect")
    if got is not None and got != effect:
        raise ValueError("%s holds effect %s but its sidecar is effect %s's: re-export the cast"
                         % (p.name, got, effect))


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
    look = look_plan(doc)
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
        "look": look,
        # THE GAMMA CAST: Non-Color images only on a look cast the kit (and its validator) wrote Raw
        "gamma": look is not None and doc["view_transform"] == "Raw",
        # THE SHADOW SWITCH: EEVEE reserves shadow pages over the whole bounding box of every alpha-blended object, so
        # a look cast's additive props fill the pool ("Shadow buffer full", the viewport's frame rate falls); the game
        # draws no shadows, so a GAMMA cast (one with a look material) turns them off. Every other cast, an all-grey
        # look included, leaves them as 0.9.35 did
        "shadows_off": look is not None and doc["view_transform"] == "Raw",
    }


def look_plan(doc: dict):
    """The props' LOOK of a validated sidecar -> None (no props, R5b's version 1, ``--no-look``) or ``settings`` (the
    effect's colour intensity, sub order and cutout), ``fade`` (node name -> ``[[frame, permille], ...]``; empty
    until the kit writes one), the ``images`` count, the ``frozen`` textured face-draws of all of them (``[frozen,
    face_draws]``), the faces ``sub_first`` / ``sub_after`` (THE SUB LAW) and the SUB face-draws drawn additive
    ``sub_off_modal`` -- what the report line names."""
    props = doc.get("props")
    if not isinstance(props, dict) or props.get("version", 1) < 2 or not isinstance(props.get("look"), dict):
        return None
    lk = props["look"]
    images = lk.get("images") or {}
    sub = lk.get("sub") or {}
    return {"settings": dict(lk.get("settings") or {}),
            "fade": {k: [list(r) for r in v] for k, v in (lk.get("fade") or {}).items()},
            "images": len(images),
            "frozen": [sum(int(e["frozen"]) for e in images.values()), sum(int(e["face_draws"]) for e in images.values())],
            "sub_first": int(sub.get("faces_first", 0)), "sub_after": int(sub.get("faces_after", 0)),
            "sub_off_modal": int((sub.get("off_modal") or {}).get("face_draws", 0))}


def _flag(extras: dict, key: str, name: str) -> bool:
    v = extras.get(key)
    if isinstance(v, bool) or (isinstance(v, int) and v in (0, 1)):
        return bool(v)
    raise ValueError("look material %s: %s is %r, not a boolean" % (name, key, v))


def material_recipe(extras: dict, *, fade: bool = False, name: str = "?") -> dict:
    """One material's look extras (its custom properties) -> its recipe: ``kind`` (:data:`RECIPE_KINDS`), ``vscale``
    (Memoria's vertex scale), ``textured``, ``alpha_cut`` (a textured OPA's _Threshold, else None) and ``fade``
    (multiply the node's ``ff9_fade`` in: only when the cast carries fade runs). ``keep`` for a material that is no
    look material, a grey one (``unbound`` / ``15bpp``) or one whose ``ff9_blend`` is missing or unknown. Raises
    ``ValueError`` for a look material that cannot be built as written: a ``ff9_vscale`` outside [0, VSCALE_MAX], a
    textured flag that contradicts its texture kind, a textured OPA without a cutout in [0, 1], a SUB without its
    order."""
    keep = {"kind": "keep", "vscale": None, "textured": None, "alpha_cut": None, "fade": False}
    if extras.get("ff9_look") != 1 or extras.get("ff9_texture") not in ("vram", "none"):
        return keep
    blend = extras.get("ff9_blend")
    if blend not in ("OPA", "ADD", "SUB"):
        return keep
    vs = extras.get("ff9_vscale")
    if isinstance(vs, bool) or not isinstance(vs, (int, float)) or not math.isfinite(vs) or not 0.0 <= vs <= VSCALE_MAX:
        raise ValueError("look material %s: ff9_vscale %r is not a scale in [0, %g]" % (name, vs, VSCALE_MAX))
    textured = extras["ff9_texture"] == "vram"
    if _flag(extras, "ff9_textured", name) != textured:
        raise ValueError("look material %s: ff9_textured %r contradicts ff9_texture %r"
                         % (name, extras.get("ff9_textured"), extras["ff9_texture"]))
    cut = None
    if blend == "OPA":
        kind = "opa"
        if textured:
            cut = extras.get("ff9_alpha_cut")
            if isinstance(cut, bool) or not isinstance(cut, (int, float)) or not 0.0 <= cut <= 1.0:
                raise ValueError("look material %s: a textured OPA's ff9_alpha_cut %r is not a cutout in [0, 1]"
                                 % (name, cut))
            cut = float(cut)
    elif blend == "ADD":
        kind = "add"
    else:
        sub = extras.get("ff9_sub")
        if sub not in ("first", "after"):
            raise ValueError("look material %s: a SUB material's ff9_sub %r is neither 'first' nor 'after'"
                             % (name, sub))
        kind = "sub_hidden" if sub == "first" else "sub_standin"
    return {"kind": kind, "vscale": float(vs), "textured": textured, "alpha_cut": cut, "fade": bool(fade)}


def fade_keys(runs) -> list:
    """A node's sidecar fade runs ``[[frame, permille], ...]`` -> the ``(frame, k)`` keys (k = permille / 1000) to
    insert CONSTANT on its rendering objects' ``ff9_fade``."""
    return [(int(f), int(p) / 1000.0) for f, p in runs]


def fade_targets(node: str, objects) -> list:
    """The objects that render a prop node, over ``(name, type, parent name)`` rows of the imported objects: the
    node's own object when it is a MESH (a one-bone node); when Blender made it an ARMATURE (a multi-bone node), every
    MESH object parented to it -- never the armature itself, whose property no shader reads. [] when absent."""
    rows = [(str(n), str(t), p) for n, t, p in objects]
    own = find_named([n for n, _t, _p in rows], node)
    if own is None:
        return []
    kind = next(t for n, t, _p in rows if n == own)
    if kind == "MESH":
        return [own]
    if kind == "ARMATURE":
        return sorted(n for n, t, p in rows if t == "MESH" and p == own)
    return []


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

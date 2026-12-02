r"""``summon-view``'s two halves: CAPTURE a stock summon through the user's own plugin, EXPORT the capture.

* :func:`capture_effect` -- Windows x64, the user's install: stage the plugin (``sfxhost.stage``), read the
  stock container from ``resources.assets`` (or take an edited one), play it in a throw-away child
  (``sfxhost.child``), and write ``<run>.ff9cast`` (``sfxhost.capture``). An existing capture of the same
  container, plugin build, roll and caster is reused.
* :func:`export_cast` -- any OS, no DLL: read a capture and write ``<run>_cast.glb`` + ``<run>_cast.view.json``
  -- the camera, the creature, and the props wherever the capture holds the prop tables (``props.py``), with
  their LOOK (``look.py``: their pages, uv, colours and drawn classes; ``--no-look`` writes R5b's grey props).

Everything written is derived from a stock container, so every path goes through
``summons.export.assert_local_only`` (never the repo, a mod folder or the install). The default folder is
per-user: ``%LOCALAPPDATA%\ff9mapkit\summon-view\<run>\`` on Windows.
"""
from __future__ import annotations

import functools
import hashlib
import struct
from pathlib import Path
from typing import Callable, Optional, Tuple

from ... import provision
from ...sfxhost import capture as CAP
from .. import container as EC
from .. import export as X
from . import camera as CAM
from . import creature as CR
from . import glb as GLB
from . import look as L
from . import manifest as MAN
from . import props as P

__all__ = ["CastError", "run_name", "default_out", "creature_bone_count", "creature_pinned", "camera_only_note",
           "has_props", "props_note", "capture_effect", "look_refused", "look_summary", "export_cast"]


class CastError(RuntimeError):
    """A capture or an export could not be made; the message says why."""


def run_name(effect: int, roll: int = 0, caster: str = "player") -> str:
    return "ef%03d_r%d_%s" % (int(effect), int(roll), caster)


def default_out(effect: int, roll: int = 0, caster: str = "player") -> Path:
    """The per-user folder for one run's capture and cast (outside any repo, mod folder or install)."""
    return provision._user_dir("summon-view") / run_name(effect, roll, caster)


def creature_pinned(plugin_sha256: str) -> bool:
    """Whether the pinned plugin build has the creature offsets measured (``sfxhost.memory.CREATURE_KEYS``):
    a build pinned for the camera alone still makes a camera-only cast instead of being refused."""
    from ... import sfxplugin
    from ...sfxhost.memory import CREATURE_KEYS
    host = (sfxplugin.PINNED_BUILDS.get(plugin_sha256) or {}).get("host") or {}
    return all(k in host for k in CREATURE_KEYS)


def props_pinned(plugin_sha256: str) -> bool:
    """Whether the pinned plugin build has the prop offsets measured (``sfxhost.memory.PROP_KEYS``)."""
    from ... import sfxplugin
    from ...sfxhost.memory import PROP_KEYS
    host = (sfxplugin.PINNED_BUILDS.get(plugin_sha256) or {}).get("host") or {}
    return all(k in host for k in PROP_KEYS)


def remake_command(cap) -> str:
    """The ``summon-view make`` that captures this run again: its effect, roll, caster and -- for an edited
    container -- its ``--from`` file (a stock one is re-read from the install)."""
    m = cap.manifest
    cmd = "ff9mapkit summon-view make --ef %d" % cap.effect
    if m.get("roll"):
        cmd += " --roll %d" % m["roll"]
    if m.get("caster") not in (None, "player"):
        cmd += " --caster %s" % m["caster"]
    src = str(m.get("container_source") or "")
    if src and not src.lower().endswith("resources.assets"):
        cmd += ' --from "%s"' % src
    return cmd


def camera_only_note(cap) -> str:
    """Why a capture holds no creature, and whether capturing again would add one (with the command)."""
    if (cap.manifest.get("minor") or 0) < 1:
        return ("camera only: an older capture -- %s captures it again, with the creature if the effect has "
                "one" % remake_command(cap))
    if cap.summon is not None and cap.container is None:
        return "camera only: the capture holds the creature's bones but not its container"
    if cap.container is not None and creature_bone_count(cap.container) is None:
        return "camera only: this effect carries no summoned creature the kit can read"
    if cap.summon is None and not creature_pinned(cap.manifest.get("plugin_sha256") or ""):
        return "camera only: the plugin build that made it has no measured creature offsets"
    if cap.summon is None:
        return ("camera only: the run did not read the creature -- %s captures it again with the creature"
                % remake_command(cap))
    return "camera only: the capture read the summon slot but no bones"


def has_props(cap) -> bool:
    """Whether a capture holds what placing its props reads: the prop tables (a props run, minor 2), the
    primitives they index, and the container."""
    return (cap.container is not None and cap.prims is not None and
            all(getattr(cap, t) is not None for t in ("arena", "prim_off", "gaps", "effslots", "geoms")))


def props_note(cap) -> str:
    """Why an export wrote no props, and whether capturing again would add them (with the command: ``make``
    records the props by default, and a capture without them never matches a props run, so it captures again).
    A plugin build with no measured prop offsets records none however often it runs (:func:`capture_effect`
    downgrades it), so its note names no command."""
    if not props_pinned(cap.manifest.get("plugin_sha256") or ""):
        return "no props: the plugin build that made it has no measured prop offsets"
    if (cap.manifest.get("minor") or 0) < 2:
        return ("no props: an older capture, made before props were recorded -- %s captures it again with them"
                % remake_command(cap))
    return "no props: the capture was made without props -- %s captures it again with them" % remake_command(cap)


def creature_bone_count(container: bytes) -> Optional[int]:
    """The bone count of the container's summoned creature, or None when it has no creature package."""
    try:
        mp = EC.creature_package(container)
        return EC.creature_geom(container, mp).bone_count if mp is not None else None
    except (ValueError, IndexError, KeyError, struct.error):
        return None


def capture_effect(effect: int, *, game, out=None, container: Optional[bytes] = None,
                   container_source: Optional[str] = None, roll: int = 0, caster: str = "player",
                   timeout: float = 300.0, cache=None, reuse: bool = True, prims: bool = False,
                   props: bool = False,
                   progress: Optional[Callable[[str], None]] = None) -> Tuple[Path, "CAP.Capture", bool]:
    """Capture ``effect`` -> ``(capture path, capture, reused)``. The capture holds the camera, the
    creature (when the container has one) and the container itself; ``prims`` also keeps every primitive
    (the gates); ``props`` also records the effect's props (the arena, the eff slots and their GEOMs, the
    VRAM log -- ``sfxhost.capture``'s minor-2 tables; it keeps the primitives too). Raises
    :class:`CastError` (a refusal or a run that did not finish) or ``sfxhost.stage.HostRefused``."""
    from ... import __version__
    from ...sfxhost import child, stage
    say = progress or (lambda msg: None)
    out = Path(out) if out is not None else default_out(effect, roll, caster)
    path = X.assert_local_only(out / (run_name(effect, roll, caster) + CAP.SUFFIX), game=game,
                               default=default_out(effect, roll, caster))
    say("staging the plugin from %s" % game)
    staged = stage.stage(game, cache)
    if container is None:
        from ..rescore import read_stock_effect
        say("reading ef%03d from the install" % effect)
        container, container_source = read_stock_effect(effect, game)
    sha = hashlib.sha256(container).hexdigest()
    nb = creature_bone_count(container)
    if nb is not None and not creature_pinned(staged.sha256):
        say("this plugin build has no measured creature offsets: capturing the camera only")
        nb = None
    if props and not props_pinned(staged.sha256):
        say("this plugin build has no measured prop offsets: capturing without the props")
        props = False
    if reuse and path.is_file():
        try:
            old = CAP.read(path)
            if CAP.matches(old, container_sha256=sha, plugin_sha256=staged.sha256, roll=roll, caster=caster,
                           creature=nb if nb is not None else False, prims=prims or props, props=props):
                say("reusing the capture %s" % path.name)
                return path, old, True
        except CAP.CaptureError:
            pass                                                # unreadable or older schema: capture again
    say("playing ef%03d through the plugin (roll %d, %s caster)" % (effect, roll, caster))
    res = child.run(container, effect, staged, roll=roll, caster=caster, timeout=timeout,
                    progress=lambda f: say("  frame %d" % f), bone_count=nb, keep_prims=prims, props=props)
    if res.get("outcome") != "ok":
        why = res.get("refused") or "; ".join(res.get("stderr_tail") or []) or "no detail"
        raise CastError("the plugin run of ef%03d ended %s: %s" % (effect, res.get("outcome"), why))
    cap = CAP.build(res, container_sha256=sha, container_source=container_source or "?",
                    kit_version=__version__, container=container, bone_count=nb)
    chk = cap.manifest["self_checks"]["f13_next_row"]
    if chk["of"] and chk["agree"] != chk["of"]:
        raise CastError("the capture's camera fails its self-check (%d of %d frames' camera floats match the "
                        "next frame's view matrix): the pinned offsets do not describe this run"
                        % (chk["agree"], chk["of"]))
    CAP.write(cap, path)
    say("wrote %s" % path)
    return path, cap, False


def look_refused(cause) -> str:
    """A look refusal's message: what failed, and the two ways out (R5b's grey props, or no props at all)."""
    return ("the props' look could not be written: %s -- export with --no-look for R5b's grey props, or --no-props "
            "for the rest" % cause)


def _attach_props(gltf: dict, buf, *, pl, trs, key_frames, look=None) -> "P.PropsPart":
    """``props.attach`` for ``glb.cast_document``, its refusals a :class:`CastError` like placing's -- the LOOK's
    half (``props.LookRefusal``: what the look's seam refused) naming ``--no-look``, the rest "export without
    props"."""
    try:
        return P.attach(gltf, buf, pl, trs, key_frames, look=look)
    except P.LookRefusal as e:
        raise CastError(look_refused(e)) from e
    except (ValueError, IndexError, KeyError, struct.error) as e:
        raise CastError("the capture's props could not be written: %s -- export without props to write the "
                        "rest" % e) from e


def look_summary(plan, gltf: dict) -> dict:
    """What the CLI's look line prints of a written look: page ``images``, look ``materials`` written (``ff9_look``
    extras), the ``frozen`` face-draws of the textured ones (THE REFERENCE-FRAME LAW's price), the grey ``faces`` by
    kind and the 15bpp ``routes``, the ``view_transform``, THE FADE LAW's ``fade`` (R5c S8: the ``keys`` written
    on its ``nodes``, the ``faded`` of the shown ``node_keys``; None for a plan made without it) and THE FOLD WEIGHT
    LAW's ``fold`` (R5c S9: its ``quads``, ``targets``, ``weighted_tracks`` and the quads it ``refused``; None for a
    plan made without it)."""
    lk = plan.counts
    fz = lk.get("fade")
    fo = lk.get("fold")
    return {"images": len(plan.bindings),
            "materials": sum(1 for m in gltf.get("materials") or () if (m.get("extras") or {}).get("ff9_look") == 1),
            "frozen": [sum(b.frozen for b in plan.bindings), sum(b.face_draws for b in plan.bindings)],
            "faces": {k: lk["faces"][k] for k in ("vram", "none", "unbound", "inexact_only", "15bpp")},
            "routes": dict(lk["routes"]), "view_transform": plan.view_transform,
            "fade": None if fz is None else {k: fz[k] for k in ("keys", "nodes", "faded", "node_keys")},
            "fold": None if fo is None else {"quads": fo["quads"], "targets": fo["targets"],
                                             "weighted_tracks": fo["weighted_tracks"], "refused": fo["refused_quads"]}}


def export_cast(capture_path, *, out=None, game=None, props: bool = True, look: Optional[bool] = None) -> dict:
    """Write the cast ``.glb`` and its ``.view.json`` from a capture. Returns what was written. ``game`` is
    an install the output must also stay out of (the one a command was pointed at). ``props``: place the
    capture's props (``props.place`` / ``tracks`` / ``attach``) and describe them in the sidecar's ``props``
    block -- when the capture holds the prop tables; otherwise a note says how to get them (:func:`props_note`).
    The result's ``props`` is None (no props written) or what the CLI's props line prints: the ``nodes`` (tracks)
    and GEOM ``families`` written, the draws ``written`` on the keys, ``identified`` of the ``heads`` (and of the
    ``with_polys`` heads that emitted polygons), the ``unidentified`` heads and the sidecar's ``disclosures``
    count.

    ``look`` (R5c, ``look.py``): None (the default: on wherever props are written) or True writes the props' LOOK --
    their pages, uv, stored colours and drawn classes (``look.plan`` -> ``PropLook`` through ``props.attach``), THE
    FADE LAW's per-node runs (on by default, ``look.plan``'s ``fade``: the sidecar's ``props.look.fade``), THE FOLD
    WEIGHT LAW's fold quads (on by default, ``look.plan``'s ``fold``: their morph targets and weights in the glb, the
    sidecar's ``props.look.fold``), the
    sidecar's props version 2 with its ``look`` block and the look's disclosures (``props.manifest_block``;
    ``manifest.validate`` checks them) and THE GAMMA CAST's view transform ("Raw" only with at least one look material,
    which the validator holds; Import Cast 0.9.36 then marks the images Non-Color); False (``--no-look``) writes R5b's
    grey props, byte for byte. A look refusal -- the plan's, or the look's half of ``attach`` -- is a
    :class:`CastError` naming ``--no-look``. The result's ``look`` is None or :func:`look_summary`'s."""
    cap_path = Path(capture_path)
    try:
        cap = CAP.read(cap_path)
    except (OSError, CAP.CaptureError) as e:
        raise CastError(str(e)) from e
    stem = cap_path.name[: -len(CAP.SUFFIX)] if cap_path.name.endswith(CAP.SUFFIX) else cap_path.stem
    out = Path(out) if out is not None else cap_path.parent
    safe = default_out(cap.effect, cap.manifest.get("roll") or 0, cap.manifest.get("caster") or "player")
    glb_path = X.assert_local_only(out / (stem + "_cast.glb"), game=game, default=safe)
    view_path = X.assert_local_only(out / (stem + "_cast" + MAN.SUFFIX), game=game, default=safe)
    keys, notes = CAM.camera_track(cap.camera)
    if not keys:
        raise CastError("the capture has no usable camera frame")
    part, vis, creature = None, {}, None
    if cap.summon is not None and cap.container is not None and cap.bone_count:
        try:
            model, tex_notes, mesh_count = CR.creature_model(cap.container, cap.effect)
            track = CR.bake(cap, [k.frame for k in keys], model)
        except (ValueError, IndexError, KeyError, struct.error) as e:
            raise CastError("the capture's creature could not be written: %s -- %s --recapture makes a new "
                            "capture" % (e, remake_command(cap))) from e
        part = CR.attach(model, track)
        notes = notes + tex_notes + track.notes
        vis = CR.visibility(track, mesh_count)
        creature = {"flight_node": CR.FLIGHT_NODE, "bones": cap.bone_count, "meshes": mesh_count,
                    "drawn_frames": sum(track.shown)}
    else:
        notes = notes + [camera_only_note(cap)]
    pl = trs = attach = plan = None
    if props and has_props(cap):
        frames = [k.frame for k in keys]
        try:
            pl = P.place(cap)
            trs = P.tracks(pl, frames)
        except (ValueError, IndexError, KeyError, struct.error, EC.ContainerError) as e:
            raise CastError("the capture's props could not be placed: %s -- export without props to write the "
                            "rest" % e) from e
        if look is not False:                          # R5c: the props' look (None / True: on; False: --no-look)
            try:
                plan = L.plan(cap, pl, trs, frames, effect=cap.effect)
            except (ValueError, IndexError, KeyError, struct.error, EC.ContainerError) as e:
                raise CastError(look_refused(e)) from e
        attach = functools.partial(_attach_props, pl=pl, trs=trs, key_frames=frames,
                                   look=plan.look() if plan is not None else None)
        notes = notes + pl.notes + (list(plan.notes) if plan is not None else [])
    elif props:
        notes = notes + [props_note(cap)]
    gltf, blob = GLB.cast_document(keys, effect=cap.effect, creature=part, props=attach)
    GLB.write(gltf, blob, glb_path)
    m = cap.manifest
    extra = {}
    if creature is not None:
        extra["creature"] = creature
        extra["mesh_visibility"] = {gltf["nodes"][part.meshes[mi]]["name"]: runs for mi, runs in sorted(vis.items())}
    summary = looked = None
    if pl is not None:
        # props v1 (R5b's grey props) without a look; v2 with one: its block, and its disclosures in R5b's first line's
        # place (THE DISCLOSURE SWAP)
        extra["props"] = P.manifest_block(pl, trs, gltf, look=plan)
        if plan is not None:
            looked = look_summary(plan, gltf)
        d = extra["props"]["draws"]
        summary = {"nodes": len(trs), "families": len({t.family for t in trs}), "written": d["written"],
                   "identified": d["identified"], "heads": d["heads"], "with_polys": d["with_polys"],
                   "unidentified": extra["props"]["unidentified"]["heads"],
                   "disclosures": len(extra["props"]["disclosures"])}
    # THE GAMMA CAST: "Raw" only on a look cast with at least one look material; every other cast "Standard"
    doc = MAN.make(effect=cap.effect, glb=glb_path.name, frame_start=keys[0].frame, frame_end=keys[-1].frame,
                   camera_node=GLB.CAMERA_NODE, notes=notes, roll=m.get("roll"), caster=m.get("caster"),
                   container_sha256=m.get("container_sha256"), plugin_sha256=m.get("plugin_sha256"),
                   capture=cap_path.name, view_transform=plan.view_transform if plan is not None else "Standard",
                   **extra)
    view_path.write_text(MAN.dumps(doc), encoding="utf-8", newline="\n")
    return {"glb": glb_path, "view": view_path, "frames": (keys[0].frame, keys[-1].frame), "keys": len(keys),
            "notes": notes, "self_checks": m.get("self_checks", {}), "effect": cap.effect,
            "creature": creature, "mesh_visibility": extra.get("mesh_visibility", {}), "props": summary,
            "look": looked}

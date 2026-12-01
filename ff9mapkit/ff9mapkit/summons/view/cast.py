r"""``summon-view``'s two halves: CAPTURE a stock summon through the user's own plugin, EXPORT the capture.

* :func:`capture_effect` -- Windows x64, the user's install: stage the plugin (``sfxhost.stage``), read the
  stock container from ``resources.assets`` (or take an edited one), play it in a throw-away child
  (``sfxhost.child``), and write ``<run>.ff9cast`` (``sfxhost.capture``). An existing capture of the same
  container, plugin build, roll and caster is reused.
* :func:`export_cast` -- any OS, no DLL: read a capture and write ``<run>_cast.glb`` + ``<run>_cast.view.json``.

Everything written is derived from a stock container, so every path goes through
``summons.export.assert_local_only`` (never the repo, a mod folder or the install). The default folder is
per-user: ``%LOCALAPPDATA%\ff9mapkit\summon-view\<run>\`` on Windows.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Callable, Optional, Tuple

from ... import provision
from ...sfxhost import capture as CAP
from .. import export as X
from . import camera as CAM
from . import glb as GLB
from . import manifest as MAN

__all__ = ["CastError", "run_name", "default_out", "capture_effect", "export_cast"]


class CastError(RuntimeError):
    """A capture or an export could not be made; the message says why."""


def run_name(effect: int, roll: int = 0, caster: str = "player") -> str:
    return "ef%03d_r%d_%s" % (int(effect), int(roll), caster)


def default_out(effect: int, roll: int = 0, caster: str = "player") -> Path:
    """The per-user folder for one run's capture and cast (outside any repo, mod folder or install)."""
    return provision._user_dir("summon-view") / run_name(effect, roll, caster)


def capture_effect(effect: int, *, game, out=None, container: Optional[bytes] = None,
                   container_source: Optional[str] = None, roll: int = 0, caster: str = "player",
                   timeout: float = 300.0, cache=None, reuse: bool = True,
                   progress: Optional[Callable[[str], None]] = None) -> Tuple[Path, "CAP.Capture", bool]:
    """Capture ``effect`` -> ``(capture path, capture, reused)``. Raises :class:`CastError` (a refusal or a
    run that did not finish) or ``sfxhost.stage.HostRefused``."""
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
    if reuse and path.is_file():
        try:
            old = CAP.read(path)
            if CAP.matches(old, container_sha256=sha, plugin_sha256=staged.sha256, roll=roll, caster=caster):
                say("reusing the capture %s" % path.name)
                return path, old, True
        except CAP.CaptureError:
            pass                                                # unreadable or older schema: capture again
    say("playing ef%03d through the plugin (roll %d, %s caster)" % (effect, roll, caster))
    res = child.run(container, effect, staged, roll=roll, caster=caster, timeout=timeout,
                    progress=lambda f: say("  frame %d" % f))
    if res.get("outcome") != "ok":
        why = res.get("refused") or "; ".join(res.get("stderr_tail") or []) or "no detail"
        raise CastError("the plugin run of ef%03d ended %s: %s" % (effect, res.get("outcome"), why))
    cap = CAP.build(res, container_sha256=sha, container_source=container_source or "?",
                    kit_version=__version__)
    chk = cap.manifest["self_checks"]["f13_next_row"]
    if chk["of"] and chk["agree"] != chk["of"]:
        raise CastError("the capture's camera fails its self-check (%d of %d frames' camera floats match the "
                        "next frame's view matrix): the pinned offsets do not describe this run"
                        % (chk["agree"], chk["of"]))
    CAP.write(cap, path)
    say("wrote %s" % path)
    return path, cap, False


def export_cast(capture_path, *, out=None, game=None) -> dict:
    """Write the cast ``.glb`` and its ``.view.json`` from a capture. Returns what was written. ``game`` is
    an install the output must also stay out of (the one a command was pointed at)."""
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
    gltf, blob = GLB.cast_document(keys, effect=cap.effect)
    GLB.write(gltf, blob, glb_path)
    m = cap.manifest
    doc = MAN.make(effect=cap.effect, glb=glb_path.name, frame_start=keys[0].frame, frame_end=keys[-1].frame,
                   camera_node=GLB.CAMERA_NODE, notes=notes, roll=m.get("roll"), caster=m.get("caster"),
                   container_sha256=m.get("container_sha256"), plugin_sha256=m.get("plugin_sha256"),
                   capture=cap_path.name)
    view_path.write_text(MAN.dumps(doc), encoding="utf-8", newline="\n")
    return {"glb": glb_path, "view": view_path, "frames": (keys[0].frame, keys[-1].frame), "keys": len(keys),
            "notes": notes, "self_checks": m.get("self_checks", {}), "effect": cap.effect}

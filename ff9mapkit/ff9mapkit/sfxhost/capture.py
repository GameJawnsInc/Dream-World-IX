r"""THE CAPTURE -- what one headless run of a stock summon emitted, as one compact, versioned, local file.

``<ef>_r<roll>_<caster>.ff9cast`` is a stdlib zip of ``manifest.json`` plus fixed-record little-endian
tables that ``struct`` (and ``numpy.frombuffer``) read directly. The plugin runs once to make it; every
writer after that (the cast ``.glb``, later the plates) is a pure function of the capture, so the export
side runs and is tested anywhere, without the DLL. It is derived from a stock container: it stays on the
user's machine (the caller writes it through ``summons.export.assert_local_only``; the provenance tripwire
refuses a committed ``.ff9cast``).

SCHEMA 1 (``ff9mapkit.sfxcast``, major 1) -- a new table or manifest key keeps major 1; a changed record
bumps it, and a reader refuses an unknown major.

* ``camera`` -- one record per headless frame, in run order: ``frame`` (the plugin's frameIndex), the view
  matrix ``M`` (9 rotation words, fp12, then 3 translation integers), the focal distance ``H``, the screen
  offsets ``OFX`` / ``OFY``, whether ``SFX_UpdateCamera`` returned a camera, and its 13 floats.

SELF-CHECK (``f13_check``): the 13 floats ``SFX_UpdateCamera`` hands the engine on frame n are the view
matrix and H the plugin projects frame n+1 with -- measured 561/561 on Bahamut, against 94 at lag 0. Only
pairs whose frameIndex advances are compared (the plugin repeats its last frameIndex without updating the
camera). A capture whose pinned columns disagree with that is not a capture of a pinned build's camera.

The zip is written deterministically (fixed entry times, sorted JSON), so two captures of the same run are
the same bytes.
"""
from __future__ import annotations

import io
import json
import struct
import zipfile
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

__all__ = ["SCHEMA", "MAJOR", "MINOR", "SUFFIX", "CAMERA_FMT", "CaptureError", "Capture", "build", "write",
           "read", "f13_check", "matches"]

SCHEMA = "ff9mapkit.sfxcast"
MAJOR = 1
MINOR = 0
SUFFIX = ".ff9cast"
#: frame, M (12), H, OFX, OFY, cam, has_f13, f13 (13) -- one name per struct group, in order
CAMERA_FMT = "<i12iihhBB13f"
CAMERA_FIELDS = ("frame", "M", "H", "OFX", "OFY", "cam", "has_f13", "f13")
#: the pin-table offsets a capture's camera columns were read at (a corrected pin must not reuse old captures)
PIN_KEYS = ("summon_rec", "summon_active", "data_bones", "view_matrix", "gte_h", "gte_ofx", "gte_ofy")
_ZIP_TIME = (1980, 1, 1, 0, 0, 0)
#: the run summary keys a capture keeps (playback facts, not timing)
_RUN_KEYS = ("outcome", "frames", "ended_at", "native_frame_index", "prims_total", "prim_frames",
             "camera_frames", "stream_sha256", "h_changes", "creature_window", "host_errors", "request_flgs",
             "seed_word")


class CaptureError(ValueError):
    """Not a capture this kit can read (wrong schema, an unknown major version, a broken table)."""


@dataclass
class Capture:
    manifest: dict
    camera: List[dict] = field(default_factory=list)

    @property
    def effect(self) -> int:
        return self.manifest["effect"]


def _camera_rows(rows: List[dict]) -> List[dict]:
    out = []
    for r in rows:
        if r.get("M") is None or r.get("H") is None:
            raise CaptureError("a run without the pinned camera columns cannot be captured (unpinned build?)")
        out.append({"frame": int(r["frame"]), "M": [int(v) for v in r["M"]], "H": int(r["H"]),
                    "OFX": int(r["OFX"]), "OFY": int(r["OFY"]), "cam": bool(r.get("cam")),
                    "f13": None if r.get("f13") is None else [float(v) for v in r["f13"]]})
    return out


def f13_check(camera: List[dict]) -> Dict[str, int]:
    """How many frames' 13 camera floats equal the NEXT frame's M and H (within 0.5), out of how many
    could be compared; ``control`` counts the same comparison at lag 0, which must be far lower."""
    agree = same_row = of = 0
    for a, b in zip(camera, camera[1:]):
        f = a["f13"]
        if f is None or b["frame"] <= a["frame"]:              # the repeated last frame: no next frame ran
            continue
        of += 1
        agree += all(abs(f[k] - b["M"][k]) < 0.5 for k in range(12)) and abs(f[12] - b["H"]) < 0.5
        same_row += all(abs(f[k] - a["M"][k]) < 0.5 for k in range(12)) and abs(f[12] - a["H"]) < 0.5
    return {"agree": agree, "of": of, "control_same_row": same_row}


def build(result: dict, *, container_sha256: str, container_source: str, kit_version: str) -> Capture:
    """A capture from ``sfxhost.child.run``'s result (which must be ``ok``)."""
    if result.get("outcome") != "ok":
        raise CaptureError("the run did not finish (%s): nothing to capture" % result.get("outcome"))
    camera = _camera_rows(result.get("rows") or [])
    from .. import sfxplugin
    pin = sfxplugin.PINNED_BUILDS.get(result.get("plugin_sha256") or "", {})
    man = {
        "schema": SCHEMA, "major": MAJOR, "minor": MINOR,
        "effect": int(result["effect"]), "container_sha256": container_sha256,
        "container_source": container_source, "plugin_sha256": result.get("plugin_sha256"),
        "roll": int(result.get("roll") or 0), "caster": result.get("caster", "player"),
        "mode": result.get("host_mode", "rework"), "vram_fill": int(result.get("vram_fill") or 0),
        "kit_version": kit_version,
        "pin": {k: pin[k] for k in PIN_KEYS if k in pin},
        "run": {k: result.get(k) for k in _RUN_KEYS},
        "tables": {"camera": {"format": CAMERA_FMT, "fields": list(CAMERA_FIELDS), "rows": len(camera)}},
        "self_checks": {"f13_next_row": f13_check(camera)},
    }
    return Capture(man, camera)


def _pack_camera(rows: List[dict]) -> bytes:
    out = bytearray()
    for r in rows:
        f13 = r["f13"] if r["f13"] is not None else [0.0] * 13
        out += struct.pack(CAMERA_FMT, r["frame"], *r["M"], r["H"], r["OFX"], r["OFY"], int(r["cam"]),
                           int(r["f13"] is not None), *f13)
    return bytes(out)


def _unpack_camera(data: bytes, n: int) -> List[dict]:
    size = struct.calcsize(CAMERA_FMT)
    if len(data) != size * n:
        raise CaptureError("the camera table is %d bytes, not %d rows of %d" % (len(data), n, size))
    rows = []
    for k in range(n):
        v = struct.unpack_from(CAMERA_FMT, data, k * size)
        rows.append({"frame": v[0], "M": list(v[1:13]), "H": v[13], "OFX": v[14], "OFY": v[15],
                     "cam": bool(v[16]), "f13": list(v[18:31]) if v[17] else None})
    return rows


def _entry(zf: zipfile.ZipFile, name: str, data: bytes) -> None:
    info = zipfile.ZipInfo(name, date_time=_ZIP_TIME)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    zf.writestr(info, data)


def write(cap: Capture, path) -> Path:
    """Write ``cap`` to ``path`` (deterministic bytes). The caller guards the location."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        _entry(zf, "manifest.json", json.dumps(cap.manifest, sort_keys=True, indent=1).encode("utf-8"))
        _entry(zf, "camera.bin", _pack_camera(cap.camera))
    tmp = path.with_name(path.name + ".partial")
    tmp.write_bytes(buf.getvalue())
    tmp.replace(path)
    return path


def read(path) -> Capture:
    """Read a capture; refuse another schema, an unknown major version, or anything damaged."""
    try:
        with zipfile.ZipFile(path) as zf:
            man = json.loads(zf.read("manifest.json").decode("utf-8"))
            if not isinstance(man, dict):
                raise CaptureError("%s's manifest is not an object" % path)
            if man.get("schema") != SCHEMA:
                raise CaptureError("%s is not an ff9mapkit capture (schema %r)" % (path, man.get("schema")))
            if man.get("major") != MAJOR:
                raise CaptureError("%s is capture schema %s.x; this kit reads %d.x -- re-capture it"
                                   % (path, man.get("major"), MAJOR))
            n = man["tables"]["camera"]["rows"]
            if not isinstance(n, int) or isinstance(n, bool) or n < 0:
                raise CaptureError("%s's camera row count %r is not a count" % (path, n))
            camera = _unpack_camera(zf.read("camera.bin"), n)
    except CaptureError:
        raise
    except (zipfile.BadZipFile, KeyError, zlib.error, ValueError, TypeError, AttributeError, struct.error,
            OSError) as e:
        raise CaptureError("%s is not a readable capture (%s)" % (path, e)) from e
    return Capture(man, camera)


def matches(cap: Capture, *, container_sha256: str, plugin_sha256: Optional[str], roll: int, caster: str) -> bool:
    """Whether an existing capture is the run that would be made now (so it can be reused): the same
    container, plugin build, roll and caster, this schema's minor, and the pin offsets the kit reads today."""
    from .. import sfxplugin
    m = cap.manifest
    pin = sfxplugin.PINNED_BUILDS.get(plugin_sha256 or "", {})
    return (m.get("container_sha256") == container_sha256 and m.get("plugin_sha256") == plugin_sha256
            and m.get("roll") == roll and m.get("caster") == caster and m.get("minor") == MINOR
            and m.get("pin") == {k: pin[k] for k in PIN_KEYS if k in pin})

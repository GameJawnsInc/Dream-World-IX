r"""THE CAPTURE -- what one headless run of a stock summon emitted, as one compact, versioned, local file.

``<ef>_r<roll>_<caster>.ff9cast`` is a stdlib zip of ``manifest.json`` plus fixed-record little-endian
tables that ``struct`` (and ``numpy.frombuffer``) read directly. The plugin runs once to make it; every
writer after that (the cast ``.glb``, later the plates) is a pure function of the capture, so the export
side runs and is tested anywhere, without the DLL. It is derived from a stock container: it stays on the
user's machine (the caller writes it through ``summons.export.assert_local_only``; the provenance tripwire
refuses a committed ``.ff9cast``).

SCHEMA 1 (``ff9mapkit.sfxcast``, major 1) -- a new table or manifest key keeps major 1 (and bumps the
minor); a changed record bumps the major, and a reader refuses an unknown major.

* ``camera`` -- one record per headless frame, in run order: ``frame`` (the plugin's frameIndex), the view
  matrix ``M`` (9 rotation words, fp12, then 3 translation integers), the focal distance ``H``, the screen
  offsets ``OFX`` / ``OFY``, whether ``SFX_UpdateCamera`` returned a camera, and its 13 floats.
* ``summon`` (minor 1) -- one record per camera record: the summon slot's ``active`` byte and motion
  ``counter``, the body-hide mask, the ``anchor`` MATRIX, and the drawn test's evidence (the bone pointer is
  set / lies in this tick's packet arena / moved since the last tick; its offset in the arena) with the row
  of its bone block in ``bones`` (-1: none read).
* ``bones`` (minor 1) -- ``bone_count`` composed bone MATRIX es per block, each 9 s16 fp12 + 3 s32.
* ``prims`` (minor 1, opt-in: the gates) -- every primitive the plugin emitted, in walk order: the camera
  row it belongs to, its OT z, and its packet body.
* ``container.bin`` (minor 1) -- the container the run played (its sha256 is the manifest's), so every
  writer after the capture -- the textured creature -- needs nothing else. A stock container is game
  data: this is one more reason the capture stays on the user's machine.

SELF-CHECK (``f13_check``): the 13 floats ``SFX_UpdateCamera`` hands the engine on frame n are the view
matrix and H the plugin projects frame n+1 with -- measured 561/561 on Bahamut, against 94 at lag 0. Only
pairs whose frameIndex advances are compared (the plugin repeats its last frameIndex without updating the
camera). A capture whose pinned columns disagree with that is not a capture of a pinned build's camera.

The zip is written deterministically (fixed entry times, sorted JSON), so two captures of the same run are
the same bytes.
"""
from __future__ import annotations

import hashlib
import io
import json
import struct
import zipfile
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .memory import CREATURE_KEYS

__all__ = ["SCHEMA", "MAJOR", "MINOR", "SUFFIX", "CAMERA_FMT", "SUMMON_FMT", "BONE_FMT", "PRIM_HEAD",
           "CaptureError", "Capture", "build", "write", "read", "f13_check", "matches"]

SCHEMA = "ff9mapkit.sfxcast"
MAJOR = 1
MINOR = 1
SUFFIX = ".ff9cast"
#: frame, M (12), H, OFX, OFY, cam, has_f13, f13 (13) -- one name per struct group, in order
CAMERA_FMT = "<i12iihhBB13f"
CAMERA_FIELDS = ("frame", "M", "H", "OFX", "OFY", "cam", "has_f13", "f13")
#: active, flags (SUMMON_FLAGS bits), counter, hide, anchor rotation (9), anchor translation (3), arena_off
#: (-1: not in the arena), bones_row (-1: no block read)
SUMMON_FMT = "<BBHI9h3iii"
SUMMON_FIELDS = ("active", "flags", "counter", "hide", "anchor_r", "anchor_t", "arena_off", "bones_row")
#: the flag bits, in order: the slot holds its data block / the anchor was read / the bone pointer is set /
#: the arena bounds were read / the pointer lies in this tick's arena / the pointer moved since the last tick
SUMMON_FLAGS = ("data", "anchor_read", "bones_ptr", "arena_known", "in_arena", "moved")
#: one composed bone MATRIX: 9 rotation words (fp12), 3 translation integers
BONE_FMT = "<9h3i"
#: one primitive's head: camera row, OT z, body byte count -- then the body
PRIM_HEAD = "<IiH"
#: the pin-table offsets a capture's columns were read at, and the seed word a roll writes: a corrected
#: pin must not reuse old captures
PIN_KEYS = ("summon_rec", "summon_active", "data_bones", "data_hide_mask", "view_matrix", "gte_h", "gte_ofx",
            "gte_ofy")
HOST_PIN_KEYS = CREATURE_KEYS + ("seed",)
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
    #: one record per camera record (None: a minor-0 capture, camera only)
    summon: Optional[List[dict]] = None
    #: the bone blocks ``summon[i]["bones_row"]`` index: each ``bone_count`` x ``(r9, t3)``
    bones: List[list] = field(default_factory=list)
    #: ``[(camera row, otz, body)]`` -- only when the run kept them
    prims: Optional[List[Tuple[int, int, bytes]]] = None
    #: the container the run played
    container: Optional[bytes] = None

    @property
    def effect(self) -> int:
        return self.manifest["effect"]

    @property
    def bone_count(self) -> int:
        return int((self.manifest.get("tables", {}).get("bones") or {}).get("bone_count") or 0)

    def bones_of(self, i: int) -> Optional[list]:
        """Camera row ``i``'s bone block, or None."""
        k = self.summon[i]["bones_row"] if self.summon else -1
        return self.bones[k] if k >= 0 else None


def _camera_rows(rows: List[dict]) -> List[dict]:
    out = []
    for r in rows:
        if r.get("M") is None or r.get("H") is None:
            raise CaptureError("a run without the pinned camera columns cannot be captured (unpinned build?)")
        out.append({"frame": int(r["frame"]), "M": [int(v) for v in r["M"]], "H": int(r["H"]),
                    "OFX": int(r["OFX"]), "OFY": int(r["OFY"]), "cam": bool(r.get("cam")),
                    "f13": None if r.get("f13") is None else [float(v) for v in r["f13"]]})
    return out


def _summon_rows(rows: List[dict], bone_count: int) -> Tuple[Optional[List[dict]], List[list]]:
    """The run's ``summon`` columns -> (summon records, bone blocks), or (None, []) when the run did not
    read the creature. Every row must carry them, or none."""
    have = [r.get("summon") is not None for r in rows]
    if not any(have):
        return None, []
    if not all(have):
        raise CaptureError("the creature columns are missing on some frames: not one run's table")
    summon, bones = [], []
    for r in rows:
        s = r["summon"]
        blk = s.get("bones")
        k = -1
        if blk:                                                  # an empty block (bone count 0) is no block
            if len(blk) != bone_count:
                raise CaptureError("a bone block of %d matrices, not the creature's %d" % (len(blk), bone_count))
            bones.append([([int(v) for v in m[0]], [int(v) for v in m[1]]) for m in blk])
            k = len(bones) - 1
        anchor = s.get("anchor")
        flags = {"data": s.get("data"), "anchor_read": anchor is not None, "bones_ptr": s.get("bones_ptr"),
                 "arena_known": s.get("in_arena") is not None, "in_arena": s.get("in_arena"),
                 "moved": s.get("moved")}
        summon.append({"active": int(s.get("active") or 0), "counter": int(s.get("counter") or 0),
                       "hide": int(s.get("hide") or 0) & 0xFFFFFFFF,
                       "anchor": None if anchor is None else ([int(v) for v in anchor[0]],
                                                              [int(v) for v in anchor[1]]),
                       "arena_off": None if s.get("arena_off") is None else int(s["arena_off"]),
                       "bones_row": k, **{f: bool(flags[f]) for f in SUMMON_FLAGS}})
    return summon, bones


def _prim_rows(rows: List[dict]) -> Optional[List[Tuple[int, int, bytes]]]:
    """The run's kept primitives (``stepper.play(keep_prims=True)``) -> ``[(camera row, otz, body)]``."""
    have = [r.get("prim_records") is not None for r in rows]
    if not any(have):
        return None
    if not all(have):
        raise CaptureError("the primitives are missing on some frames: not one run's table")
    out = []
    for i, r in enumerate(rows):
        rec = r["prim_records"]
        k = 0
        while k < len(rec):
            if k + 6 > len(rec):
                raise CaptureError("a torn primitive record on frame row %d" % i)
            otz, n = struct.unpack_from("<iH", rec, k)
            body = bytes(rec[k + 6:k + 6 + n])
            if len(body) != n:
                raise CaptureError("a torn primitive record on frame row %d" % i)
            out.append((i, otz, body))
            k += 6 + n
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


def _pins(pin: dict) -> dict:
    out = {k: pin[k] for k in PIN_KEYS if k in pin}
    host = pin.get("host") or {}
    if any(k in host for k in HOST_PIN_KEYS):
        out["host"] = {k: host[k] for k in HOST_PIN_KEYS if k in host}
    return out


def build(result: dict, *, container_sha256: str, container_source: str, kit_version: str,
          container: Optional[bytes] = None, bone_count: Optional[int] = None) -> Capture:
    """A capture from ``sfxhost.child.run``'s result (which must be ``ok``). ``container`` (the bytes the
    run played; their sha256 must be ``container_sha256``) is embedded; ``bone_count`` is the creature
    GEOM's, when the run read the creature."""
    if result.get("outcome") != "ok":
        raise CaptureError("the run did not finish (%s): nothing to capture" % result.get("outcome"))
    rows = result.get("rows") or []
    camera = _camera_rows(rows)
    summon, bones = _summon_rows(rows, int(bone_count or 0))
    prims = _prim_rows(rows)
    if container is not None and hashlib.sha256(container).hexdigest() != container_sha256:
        raise CaptureError("the container handed to the capture is not the one the run played")
    from .. import sfxplugin
    pin = sfxplugin.PINNED_BUILDS.get(result.get("plugin_sha256") or "", {})
    tables = {"camera": {"format": CAMERA_FMT, "fields": list(CAMERA_FIELDS), "rows": len(camera)}}
    if summon is not None:
        tables["summon"] = {"format": SUMMON_FMT, "fields": list(SUMMON_FIELDS), "flags": list(SUMMON_FLAGS),
                            "rows": len(summon)}
        tables["bones"] = {"format": BONE_FMT, "bone_count": int(bone_count or 0), "rows": len(bones)}
    if prims is not None:
        tables["prims"] = {"head": PRIM_HEAD, "rows": len(prims)}
    if container is not None:
        tables["container"] = {"bytes": len(container)}
    man = {
        "schema": SCHEMA, "major": MAJOR, "minor": MINOR,
        "effect": int(result["effect"]), "container_sha256": container_sha256,
        "container_source": container_source, "plugin_sha256": result.get("plugin_sha256"),
        "roll": int(result.get("roll") or 0), "caster": result.get("caster", "player"),
        "mode": result.get("host_mode", "rework"), "vram_fill": int(result.get("vram_fill") or 0),
        "kit_version": kit_version,
        "pin": _pins(pin),
        "run": {k: result.get(k) for k in _RUN_KEYS},
        "tables": tables,
        "self_checks": {"f13_next_row": f13_check(camera)},
    }
    return Capture(man, camera, summon, bones, prims, container)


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


def _pack_summon(rows: List[dict]) -> bytes:
    out = bytearray()
    for s in rows:
        flags = sum(1 << i for i, f in enumerate(SUMMON_FLAGS) if s[f])
        r9, t3 = s["anchor"] if s["anchor"] is not None else ([0] * 9, [0] * 3)
        out += struct.pack(SUMMON_FMT, s["active"], flags, s["counter"], s["hide"], *r9, *t3,
                           -1 if s["arena_off"] is None else s["arena_off"], s["bones_row"])
    return bytes(out)


def _unpack_summon(data: bytes, n: int, n_blocks: int) -> List[dict]:
    size = struct.calcsize(SUMMON_FMT)
    if len(data) != size * n:
        raise CaptureError("the summon table is %d bytes, not %d rows of %d" % (len(data), n, size))
    rows = []
    for k in range(n):
        v = struct.unpack_from(SUMMON_FMT, data, k * size)
        flags = {f: bool(v[1] >> i & 1) for i, f in enumerate(SUMMON_FLAGS)}
        if not -1 <= v[17] < n_blocks:
            raise CaptureError("summon row %d names bone block %d of %d" % (k, v[17], n_blocks))
        rows.append({"active": v[0], "counter": v[2], "hide": v[3],
                     "anchor": (list(v[4:13]), list(v[13:16])) if flags["anchor_read"] else None,
                     "arena_off": None if v[16] < 0 else v[16], "bones_row": v[17], **flags})
    return rows


def _pack_bones(blocks: List[list]) -> bytes:
    out = bytearray()
    for blk in blocks:
        for r9, t3 in blk:
            out += struct.pack(BONE_FMT, *r9, *t3)
    return bytes(out)


def _unpack_bones(data: bytes, n: int, bone_count: int) -> List[list]:
    size = struct.calcsize(BONE_FMT)
    if len(data) != size * bone_count * n:
        raise CaptureError("the bones table is %d bytes, not %d blocks of %d bones" % (len(data), n, bone_count))
    blocks = []
    for b in range(n):
        blk = []
        for k in range(bone_count):
            v = struct.unpack_from(BONE_FMT, data, (b * bone_count + k) * size)
            blk.append((list(v[:9]), list(v[9:12])))
        blocks.append(blk)
    return blocks


def _pack_prims(prims: List[Tuple[int, int, bytes]]) -> bytes:
    out = bytearray()
    for row, otz, body in prims:
        out += struct.pack(PRIM_HEAD, row, otz, len(body)) + body
    return bytes(out)


def _unpack_prims(data: bytes, n: int, n_rows: int) -> List[Tuple[int, int, bytes]]:
    head = struct.calcsize(PRIM_HEAD)
    out, k = [], 0
    for _ in range(n):
        if k + head > len(data):
            raise CaptureError("the prims table ends inside a record")
        row, otz, ln = struct.unpack_from(PRIM_HEAD, data, k)
        body = data[k + head:k + head + ln]
        if len(body) != ln or row >= n_rows:
            raise CaptureError("a broken primitive record at byte %d" % k)
        out.append((row, otz, bytes(body)))
        k += head + ln
    if k != len(data):
        raise CaptureError("the prims table has %d bytes past its last record" % (len(data) - k))
    return out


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
        if cap.summon is not None:
            _entry(zf, "summon.bin", _pack_summon(cap.summon))
            _entry(zf, "bones.bin", _pack_bones(cap.bones))
        if cap.prims is not None:
            _entry(zf, "prims.bin", _pack_prims(cap.prims))
        if cap.container is not None:
            _entry(zf, "container.bin", cap.container)
    tmp = path.with_name(path.name + ".partial")
    tmp.write_bytes(buf.getvalue())
    tmp.replace(path)
    return path


def _count(man: dict, table: str, key: str = "rows") -> int:
    n = man["tables"][table][key]
    if not isinstance(n, int) or isinstance(n, bool) or n < 0:
        raise CaptureError("the %s table's %s %r is not a count" % (table, key, n))
    return n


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
            tables = man["tables"]
            n = _count(man, "camera")
            camera = _unpack_camera(zf.read("camera.bin"), n)
            summon, bones, prims, container = None, [], None, None
            if "summon" in tables:
                nb, ns, bc = _count(man, "bones"), _count(man, "summon"), _count(man, "bones", "bone_count")
                if nb > ns or (nb and not bc):
                    # at most one block per summon row, and a block holds bones (bound BEFORE the loop: a
                    # zero bone count would otherwise accept any number of empty blocks)
                    raise CaptureError("%s's bones table (%d blocks of %d) does not fit its %d summon rows"
                                       % (path, nb, bc, ns))
                bones = _unpack_bones(zf.read("bones.bin"), nb, bc)
                summon = _unpack_summon(zf.read("summon.bin"), ns, nb)
                if len(summon) != n:
                    raise CaptureError("%s's summon table has %d rows for %d camera rows" % (path, len(summon), n))
            if "prims" in tables:
                prims = _unpack_prims(zf.read("prims.bin"), _count(man, "prims"), n)
            if "container" in tables:
                container = zf.read("container.bin")
                if hashlib.sha256(container).hexdigest() != man.get("container_sha256"):
                    raise CaptureError("%s's embedded container is not the one its manifest names" % path)
    except CaptureError:
        raise
    except (zipfile.BadZipFile, KeyError, zlib.error, ValueError, TypeError, AttributeError, struct.error,
            OSError) as e:
        raise CaptureError("%s is not a readable capture (%s)" % (path, e)) from e
    return Capture(man, camera, summon, bones, prims, container)


def matches(cap: Capture, *, container_sha256: str, plugin_sha256: Optional[str], roll: int, caster: str,
            creature=True, prims: bool = False) -> bool:
    """Whether an existing capture is the run that would be made now (so it can be reused): the same
    container, plugin build, roll and caster, this schema's minor, the pin offsets the kit reads today, and
    the tables asked for (``creature``: the summon/bones tables and the embedded container -- an int also
    requires the bone count the kit reads from the container now; ``prims``)."""
    from .. import sfxplugin
    m = cap.manifest
    pin = sfxplugin.PINNED_BUILDS.get(plugin_sha256 or "", {})
    tables = m.get("tables") or {}
    return (m.get("container_sha256") == container_sha256 and m.get("plugin_sha256") == plugin_sha256
            and m.get("roll") == roll and m.get("caster") == caster and m.get("minor") == MINOR
            and m.get("pin") == _pins(pin)
            and (not creature or ("summon" in tables and "container" in tables
                                  and (isinstance(creature, bool)
                                       or (tables.get("bones") or {}).get("bone_count") == creature)))
            and (not prims or "prims" in tables))

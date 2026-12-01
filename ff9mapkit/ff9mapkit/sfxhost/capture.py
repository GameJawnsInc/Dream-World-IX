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

The prop tables (minor 2, the viewing plan's R5; one opt-in -- a run made with ``props`` -- so all or none):

* ``arena`` -- one record per camera record: this tick's packet arena start as an RVA in the plugin image
  (the two halves alternate), the cursor's offset from it, and the view word read before the update and
  after the walk.
* ``prim_off`` -- one ``<i`` per ``prims`` record, in the same order: the packet's offset in its tick's
  arena (-1: the start was not read). Gate G5a: all of them in ``[0, cursor)``.
* ``gaps`` -- the arena bytes no packet covers (the draws' matrix blocks live there): camera row, offset,
  length, bytes.
* ``effslots`` -- one record per ACTIVE eff slot per camera row: the slot's fields, the DATA block's parent
  bone and GEOM address, the anchor MATRIX, the slot's last-draw matrix (the 32 bytes where it points, and
  its offset in this tick's arena when it lies there -- which is NOT proof it was drawn this tick: a block
  two ticks old lies in the same half; the export takes it only from inside one of this tick's gaps), and
  the index of its GEOM in ``geoms``.
* ``geoms`` -- each distinct GEOM a slot drew, as it sat in memory: the header and mesh descriptors
  (relocated pointers included), every mesh's vertex positions, and vertices per mesh. The export joins
  them to the container's GEOMs; the positions tell twins apart.
* ``vram_ops`` / ``uploads`` -- every VRAM write in replay order (``sfxhost.vramlog``): order, camera row
  (-1: init or Play), phase, kind, six arguments, and a load's source -- its offset in the container when
  its bytes are a slice of it, else its index in ``uploads`` (raw bytes, one copy per distinct load).
* ``vram_sha`` -- the sha256 of the run's VRAM at the end of each tick (32 bytes per camera record): what a
  replay of ``vram_ops`` from ``vram_fill`` must reach (gate G5b).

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

from .memory import PROP_KEYS
from .vramlog import KINDS, PHASES

__all__ = ["SCHEMA", "MAJOR", "MINOR", "SUFFIX", "CAMERA_FMT", "SUMMON_FMT", "BONE_FMT", "PRIM_HEAD",
           "ARENA_FMT", "PRIM_OFF_FMT", "GAP_HEAD", "EFFSLOT_FMT", "GEOM_HEAD", "VRAM_OP_FMT", "UPLOAD_HEAD",
           "PROP_TABLES", "CaptureError", "Capture", "build", "write", "read", "f13_check", "matches"]

SCHEMA = "ff9mapkit.sfxcast"
MAJOR = 1
MINOR = 2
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
#: flags (ARENA_FLAGS bits), start RVA, cursor offset, view word before the update, view word after the walk
ARENA_FMT = "<BqiII"
ARENA_FIELDS = ("flags", "start", "cursor", "view_pre", "view")
ARENA_FLAGS = ("start", "cursor", "view_pre", "view")         # which values were read (bit i)
#: one per primitive: its offset in its tick's arena
PRIM_OFF_FMT = "<i"
#: one gap's head: camera row, offset in the arena, byte count -- then the bytes
GAP_HEAD = "<Iii"
#: camera row, slot, flags (EFFSLOT_FLAGS bits), shade, drawoff, slice, GEOM address, parent bone, geom index
#: (-1: unread), last-draw matrix offset in the arena (-1: not there), that matrix as read (9 + 3; the m_read
#: bit), the anchor (9 + 3)
EFFSLOT_FMT = "<IBBHHHIBii9h3i9h3i"
EFFSLOT_FIELDS = ("row", "slot", "flags", "shade", "drawoff", "slice", "enc", "parent_bone", "geom", "m_off",
                  "m_r", "m_t", "anchor_r", "anchor_t")
EFFSLOT_FLAGS = ("data", "anchor_read", "m_read")
#: one GEOM's head: address, header bytes, pool bytes, mesh count -- then the header, the pool, and one
#: ``<I`` vertex count per mesh
GEOM_HEAD = "<IIII"
#: order, camera row (-1: init / Play), phase (PHASES index), kind (KINDS index), six arguments, container
#: offset of a load's bytes (-1: none), upload index (-1: none)
VRAM_OP_FMT = "<IiBB6iii"
VRAM_OP_FIELDS = ("seq", "row", "phase", "kind", "args", "src", "upload")
#: one upload: byte count -- then the bytes
UPLOAD_HEAD = "<I"
#: the tables one ``props`` run writes, together
PROP_TABLES = ("arena", "prim_off", "gaps", "effslots", "geoms", "vram_ops", "uploads", "vram_sha")
#: the pin-table offsets a capture's columns were read at, and the seed word a roll writes: a corrected
#: pin must not reuse old captures
PIN_KEYS = ("summon_rec", "summon_active", "data_bones", "data_hide_mask", "view_matrix", "gte_h", "gte_ofx",
            "gte_ofy")
HOST_PIN_KEYS = PROP_KEYS + ("seed",)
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
    # ---- the prop tables (minor 2; all None for a run made without props)
    #: one dict per camera row: start (RVA) / cursor / view_pre / view, each None where unread
    arena: Optional[List[dict]] = None
    #: one arena offset per ``prims`` record
    prim_off: Optional[List[int]] = None
    #: ``[(camera row, offset, bytes)]``
    gaps: Optional[List[Tuple[int, int, bytes]]] = None
    #: one dict per active eff slot per row (``EFFSLOT_FIELDS``)
    effslots: Optional[List[dict]] = None
    #: ``[{"enc", "head", "pool", "nv"}]``
    geoms: Optional[List[dict]] = None
    #: ``[(seq, row, phase, kind, args, src, upload)]``
    vram_ops: Optional[List[tuple]] = None
    #: raw bytes of the loads that are not slices of the container
    uploads: Optional[List[bytes]] = None
    #: 32 bytes per camera row
    vram_sha: Optional[List[bytes]] = None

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


def _matrix(m) -> Optional[Tuple[List[int], List[int]]]:
    return None if m is None else ([int(v) for v in m[0]], [int(v) for v in m[1]])


#: a tick's packet arena is at most this many bytes (``sfxhost.memory.ARENA_MAX``)
_ARENA_MAX = 4 << 20
#: no VRAM write covers more halfwords than VRAM holds (the host's own copy would have run out first)
_VRAM_HALFWORDS = 1024 * 512


def _bounded(v, lo: int, hi: int, what: str) -> Optional[int]:
    """``v`` as an int in ``[lo, hi)``, or None for None; anything else is a capture the format cannot hold."""
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, int) or not lo <= v < hi:
        raise CaptureError("%s %r is outside what a capture records" % (what, v))
    return v


def _prop_rows(rows: List[dict], prims) -> Optional[dict]:
    """A ``props`` run's per-row columns -> the arena / prim_off / gaps / effslots / vram_sha tables, or None
    when the run read no props. Every row must carry them, or none."""
    have = [r.get("arena") is not None for r in rows]
    if not any(have):
        return None
    if not all(have):
        raise CaptureError("the prop columns are missing on some frames: not one run's table")
    if prims is None:
        raise CaptureError("a prop run keeps its primitives: their arena offsets index them")
    per_row: Dict[int, int] = {}
    for row, _otz, _body in prims:
        per_row[row] = per_row.get(row, 0) + 1
    arena, prim_off, gaps, effslots, vram_sha = [], [], [], [], []
    for i, r in enumerate(rows):
        a = r["arena"]
        arena.append({"start": _bounded(a.get("start"), 0, 1 << 63, "an arena start"),
                      "cursor": _bounded(a.get("cursor"), 0, _ARENA_MAX + 1, "an arena cursor"),
                      "view_pre": _bounded(a.get("view_pre"), 0, 1 << 32, "a view word"),
                      "view": _bounded(a.get("view"), 0, 1 << 32, "a view word")})
        offs = r.get("prim_offs") or b""
        if len(offs) != 4 * per_row.get(i, 0):
            raise CaptureError("frame row %d has %d arena offsets for %d primitives"
                               % (i, len(offs) // 4, per_row.get(i, 0)))
        prim_off.extend(struct.unpack("<%di" % (len(offs) // 4), offs))
        cur = arena[-1]["cursor"]
        g, k = r.get("gaps") or b"", 0
        while k < len(g):
            if k + 8 > len(g):
                raise CaptureError("a torn gap record on frame row %d" % i)
            off, ln = struct.unpack_from("<iI", g, k)
            data = bytes(g[k + 8:k + 8 + ln])
            if len(data) != ln:
                raise CaptureError("a torn gap record on frame row %d" % i)
            # what read refuses, build refuses: a gap lies inside its tick's arena
            if off < 0 or cur is None or off + ln > cur:
                raise CaptureError("a gap past its tick's arena cursor on frame row %d" % i)
            gaps.append((i, off, data))
            k += 8 + ln
        for s in r.get("effslots") or ():
            m_off = _bounded(s.get("m_off"), 0, _ARENA_MAX, "a slot matrix offset")
            if m_off is not None and (cur is None or m_off + 32 > cur):
                raise CaptureError("frame row %d places a slot matrix outside its tick's arena" % i)
            effslots.append({"row": i, "slot": _bounded(int(s["slot"]), 0, 256, "an eff slot index"),
                             "data": bool(s.get("data")),
                             "shade": _bounded(int(s.get("shade") or 0), 0, 1 << 16, "a slot shade"),
                             "drawoff": _bounded(int(s.get("drawoff") or 0), 0, 1 << 16, "a slot drawoff"),
                             "slice": _bounded(int(s.get("slice") or 0), 0, 1 << 16, "a slot slice"),
                             "enc": int(s.get("enc") or 0) & 0xFFFFFFFF,
                             "parent_bone": _bounded(int(s.get("parent_bone") or 0), 0, 256, "a parent bone"),
                             "geom": -1 if s.get("geom") is None else int(s["geom"]),
                             "m_off": -1 if m_off is None else m_off,
                             "m": _matrix(s.get("m")), "anchor": _matrix(s.get("anchor"))})
        sha = r.get("vram_sha")
        if not isinstance(sha, str) or len(sha) != 64:
            raise CaptureError("frame row %d has no VRAM sha256" % i)
        try:
            vram_sha.append(bytes.fromhex(sha))
        except ValueError as e:
            raise CaptureError("frame row %d's VRAM sha256 is not hex" % i) from e
    return {"arena": arena, "prim_off": prim_off, "gaps": gaps, "effslots": effslots, "vram_sha": vram_sha}


def _geom_rows(result: dict) -> List[dict]:
    out = []
    for g in result.get("geoms") or ():
        head, pool, nv = bytes(g["head"]), bytes(g["pool"]), [int(v) for v in g["nv"]]
        if len(head) < 4 or len(nv) != head[3] or len(pool) != 8 * sum(nv):
            raise CaptureError("an in-memory GEOM whose header, vertex counts and pool disagree")
        out.append({"enc": int(g["enc"]) & 0xFFFFFFFF, "head": head, "pool": pool, "nv": nv})
    return out


def _vram_rows(result: dict, container: Optional[bytes], n_rows: int) -> Tuple[List[tuple], List[bytes]]:
    """The run's VRAM log -> (ops, uploads): a load whose bytes are a slice of the container keeps only its
    offset there; any other load's bytes go to ``uploads`` once (the Play-time loads repeat on every
    effect, and are the user's plugin's). An entry read would refuse is refused here."""
    ops, uploads, seen = [], [], {}
    for seq, row, phase, kind, args, data in result.get("vram_log") or ():
        if phase not in PHASES or kind not in KINDS or len(args) != 6 or not -1 <= row < n_rows:
            raise CaptureError("a VRAM log entry %r the capture does not know" % ((seq, row, phase, kind),))
        if abs(args[2]) * abs(args[3]) > _VRAM_HALFWORDS:
            raise CaptureError("a VRAM log entry %r covers more than VRAM holds" % ((seq, row, kind, args),))
        src = up = -1
        if kind == "load" and data is not None:
            off = container.find(data) if container is not None else -1
            if off >= 0:
                src = off
            else:
                key = hashlib.sha256(data).digest()
                if key not in seen:
                    seen[key] = len(uploads)
                    uploads.append(bytes(data))
                up = seen[key]
        ops.append((_bounded(int(seq), 0, 1 << 32, "a VRAM op order"), int(row), phase, kind,
                    tuple(_bounded(int(v), -(1 << 31), 1 << 31, "a VRAM op argument") for v in args), src, up))
    return ops, uploads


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
    props = _prop_rows(rows, prims)
    if props is not None:
        if result.get("vram_log") is None or result.get("geoms") is None:
            raise CaptureError("a prop run returns its VRAM log and its GEOMs")
        props["geoms"] = _geom_rows(result)
        props["vram_ops"], props["uploads"] = _vram_rows(result, container, len(rows))
        if any(s["geom"] >= len(props["geoms"]) for s in props["effslots"]):
            raise CaptureError("an eff slot names a GEOM the run did not return")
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
    if props is not None:
        tables["arena"] = {"format": ARENA_FMT, "fields": list(ARENA_FIELDS), "flags": list(ARENA_FLAGS),
                           "rows": len(props["arena"])}
        tables["prim_off"] = {"format": PRIM_OFF_FMT, "rows": len(props["prim_off"])}
        tables["gaps"] = {"head": GAP_HEAD, "rows": len(props["gaps"])}
        tables["effslots"] = {"format": EFFSLOT_FMT, "fields": list(EFFSLOT_FIELDS),
                              "flags": list(EFFSLOT_FLAGS), "rows": len(props["effslots"])}
        tables["geoms"] = {"head": GEOM_HEAD, "rows": len(props["geoms"])}
        tables["vram_ops"] = {"format": VRAM_OP_FMT, "fields": list(VRAM_OP_FIELDS), "phases": list(PHASES),
                              "kinds": list(KINDS), "rows": len(props["vram_ops"])}
        tables["uploads"] = {"head": UPLOAD_HEAD, "rows": len(props["uploads"])}
        tables["vram_sha"] = {"bytes_per_row": 32, "rows": len(props["vram_sha"])}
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
    return Capture(man, camera, summon, bones, prims, container, **(props or {}))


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


def _pack_arena(rows: List[dict]) -> bytes:
    out = bytearray()
    for a in rows:
        flags = sum(1 << i for i, f in enumerate(ARENA_FLAGS) if a[f] is not None)
        out += struct.pack(ARENA_FMT, flags, *(0 if a[f] is None else a[f] for f in ARENA_FLAGS))
    return bytes(out)


def _unpack_arena(data: bytes, n: int) -> List[dict]:
    size = struct.calcsize(ARENA_FMT)
    if len(data) != size * n:
        raise CaptureError("the arena table is %d bytes, not %d rows of %d" % (len(data), n, size))
    rows = []
    for k in range(n):
        v = struct.unpack_from(ARENA_FMT, data, k * size)
        a = {f: v[i + 1] if v[0] >> i & 1 else None for i, f in enumerate(ARENA_FLAGS)}
        if (a["start"] is not None and a["start"] < 0) or (a["cursor"] is not None
                                                           and not 0 <= a["cursor"] <= _ARENA_MAX):
            raise CaptureError("arena row %d holds an implausible start / cursor" % k)
        rows.append(a)
    return rows


def _unpack_prim_off(data: bytes, n: int) -> List[int]:
    if len(data) != 4 * n:
        raise CaptureError("the prim_off table is %d bytes, not %d offsets" % (len(data), n))
    return list(struct.unpack("<%di" % n, data))


def _pack_gaps(gaps: List[Tuple[int, int, bytes]]) -> bytes:
    out = bytearray()
    for row, off, data in gaps:
        out += struct.pack(GAP_HEAD, row, off, len(data)) + data
    return bytes(out)


def _unpack_gaps(data: bytes, n: int, arena: List[dict]) -> List[Tuple[int, int, bytes]]:
    head = struct.calcsize(GAP_HEAD)
    out, k = [], 0
    for _ in range(n):
        if k + head > len(data):
            raise CaptureError("the gaps table ends inside a record")
        row, off, ln = struct.unpack_from(GAP_HEAD, data, k)
        blob = data[k + head:k + head + ln]
        if ln < 0 or len(blob) != ln or row >= len(arena) or off < 0:
            raise CaptureError("a broken gap record at byte %d" % k)
        cur = arena[row]["cursor"]
        if cur is None or off + ln > cur:
            raise CaptureError("a gap past its tick's arena cursor at byte %d" % k)
        out.append((row, off, bytes(blob)))
        k += head + ln
    if k != len(data):
        raise CaptureError("the gaps table has %d bytes past its last record" % (len(data) - k))
    return out


def _pack_effslots(rows: List[dict]) -> bytes:
    out = bytearray()
    for s in rows:
        flags = (int(s["data"]) | int(s["anchor"] is not None) << 1 | int(s["m"] is not None) << 2)
        m_r, m_t = s["m"] if s["m"] is not None else ([0] * 9, [0] * 3)
        a_r, a_t = s["anchor"] if s["anchor"] is not None else ([0] * 9, [0] * 3)
        out += struct.pack(EFFSLOT_FMT, s["row"], s["slot"], flags, s["shade"], s["drawoff"], s["slice"], s["enc"],
                           s["parent_bone"], s["geom"], s["m_off"], *m_r, *m_t, *a_r, *a_t)
    return bytes(out)


def _unpack_effslots(data: bytes, n: int, arena: List[dict], n_geoms: int) -> List[dict]:
    size = struct.calcsize(EFFSLOT_FMT)
    if len(data) != size * n:
        raise CaptureError("the effslots table is %d bytes, not %d rows of %d" % (len(data), n, size))
    rows = []
    for k in range(n):
        v = struct.unpack_from(EFFSLOT_FMT, data, k * size)
        if v[0] >= len(arena) or not -1 <= v[8] < n_geoms:
            raise CaptureError("effslot record %d names camera row %d / GEOM %d of %d" % (k, v[0], v[8], n_geoms))
        cur = arena[v[0]]["cursor"]
        if v[9] < -1 or (v[9] >= 0 and (cur is None or v[9] + 32 > cur)):
            raise CaptureError("effslot record %d places its matrix outside its tick's arena" % k)
        rows.append({"row": v[0], "slot": v[1], "data": bool(v[2] & 1), "shade": v[3], "drawoff": v[4],
                     "slice": v[5], "enc": v[6], "parent_bone": v[7], "geom": v[8], "m_off": v[9],
                     "m": (list(v[10:19]), list(v[19:22])) if v[2] & 4 else None,
                     "anchor": (list(v[22:31]), list(v[31:34])) if v[2] & 2 else None})
    return rows


def _pack_geoms(geoms: List[dict]) -> bytes:
    out = bytearray()
    for g in geoms:
        out += struct.pack(GEOM_HEAD, g["enc"], len(g["head"]), len(g["pool"]), len(g["nv"]))
        out += g["head"] + g["pool"] + struct.pack("<%dI" % len(g["nv"]), *g["nv"])
    return bytes(out)


def _unpack_geoms(data: bytes, n: int) -> List[dict]:
    head = struct.calcsize(GEOM_HEAD)
    out, k = [], 0
    for _ in range(n):
        if k + head > len(data):
            raise CaptureError("the geoms table ends inside a record")
        enc, hl, pl, mc = struct.unpack_from(GEOM_HEAD, data, k)
        k += head
        end = k + hl + pl + 4 * mc
        if end > len(data) or hl < 4:
            raise CaptureError("a broken GEOM record at byte %d" % (k - head))
        h, p = bytes(data[k:k + hl]), bytes(data[k + hl:k + hl + pl])
        nv = list(struct.unpack_from("<%dI" % mc, data, k + hl + pl))
        if mc != h[3] or pl != 8 * sum(nv):
            raise CaptureError("a GEOM record whose header, vertex counts and pool disagree")
        out.append({"enc": enc, "head": h, "pool": p, "nv": nv})
        k = end
    if k != len(data):
        raise CaptureError("the geoms table has %d bytes past its last record" % (len(data) - k))
    return out


def _pack_vram_ops(ops: List[tuple]) -> bytes:
    out = bytearray()
    for seq, row, phase, kind, args, src, up in ops:
        out += struct.pack(VRAM_OP_FMT, seq, row, PHASES.index(phase), KINDS.index(kind), *args, src, up)
    return bytes(out)


def _unpack_vram_ops(data: bytes, n: int, n_rows: int, n_uploads: int, n_container: Optional[int]) -> List[tuple]:
    size = struct.calcsize(VRAM_OP_FMT)
    if len(data) != size * n:
        raise CaptureError("the vram_ops table is %d bytes, not %d rows of %d" % (len(data), n, size))
    ops = []
    for k in range(n):
        v = struct.unpack_from(VRAM_OP_FMT, data, k * size)
        seq, row, ph, kd, args, src, up = v[0], v[1], v[2], v[3], tuple(v[4:10]), v[10], v[11]
        if ph >= len(PHASES) or kd >= len(KINDS) or not -1 <= row < n_rows or not -1 <= up < n_uploads:
            raise CaptureError("a broken VRAM op record %d" % k)
        if abs(args[2]) * abs(args[3]) > _VRAM_HALFWORDS:
            raise CaptureError("VRAM op %d covers more than VRAM holds" % k)
        if src >= 0 and (n_container is None or src + 2 * args[2] * args[3] > n_container):
            raise CaptureError("VRAM op %d loads past the embedded container" % k)
        ops.append((seq, row, PHASES[ph], KINDS[kd], args, src, up))
    return ops


def _pack_uploads(uploads: List[bytes]) -> bytes:
    return b"".join(struct.pack(UPLOAD_HEAD, len(u)) + u for u in uploads)


def _unpack_uploads(data: bytes, n: int) -> List[bytes]:
    out, k = [], 0
    for _ in range(n):
        if k + 4 > len(data):
            raise CaptureError("the uploads table ends inside a record")
        ln, = struct.unpack_from(UPLOAD_HEAD, data, k)
        blob = data[k + 4:k + 4 + ln]
        if len(blob) != ln:
            raise CaptureError("a torn upload at byte %d" % k)
        out.append(bytes(blob))
        k += 4 + ln
    if k != len(data):
        raise CaptureError("the uploads table has %d bytes past its last record" % (len(data) - k))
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
        if cap.arena is not None:
            _entry(zf, "arena.bin", _pack_arena(cap.arena))
            _entry(zf, "prim_off.bin", struct.pack("<%di" % len(cap.prim_off), *cap.prim_off))
            _entry(zf, "gaps.bin", _pack_gaps(cap.gaps))
            _entry(zf, "effslots.bin", _pack_effslots(cap.effslots))
            _entry(zf, "geoms.bin", _pack_geoms(cap.geoms))
            _entry(zf, "vram_ops.bin", _pack_vram_ops(cap.vram_ops))
            _entry(zf, "uploads.bin", _pack_uploads(cap.uploads))
            _entry(zf, "vram_sha.bin", b"".join(cap.vram_sha))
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
            fill = man.get("vram_fill", 0)
            if isinstance(fill, bool) or not isinstance(fill, int) or not 0 <= fill <= 0xFFFF:
                raise CaptureError("%s's VRAM fill %r is not a halfword" % (path, fill))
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
            props = {}
            present = [t in tables for t in PROP_TABLES]
            if any(present):
                if not all(present) or prims is None:
                    raise CaptureError("%s holds some prop tables but not all (or not its primitives)" % path)
                props["arena"] = _unpack_arena(zf.read("arena.bin"), _count(man, "arena"))
                if len(props["arena"]) != n:
                    raise CaptureError("%s's arena table has %d rows for %d camera rows" % (path, len(props["arena"]), n))
                props["prim_off"] = _unpack_prim_off(zf.read("prim_off.bin"), _count(man, "prim_off"))
                if len(props["prim_off"]) != len(prims):
                    raise CaptureError("%s has %d arena offsets for %d primitives" % (path, len(props["prim_off"]), len(prims)))
                props["gaps"] = _unpack_gaps(zf.read("gaps.bin"), _count(man, "gaps"), props["arena"])
                props["geoms"] = _unpack_geoms(zf.read("geoms.bin"), _count(man, "geoms"))
                props["effslots"] = _unpack_effslots(zf.read("effslots.bin"), _count(man, "effslots"),
                                                     props["arena"], len(props["geoms"]))
                props["uploads"] = _unpack_uploads(zf.read("uploads.bin"), _count(man, "uploads"))
                props["vram_ops"] = _unpack_vram_ops(zf.read("vram_ops.bin"), _count(man, "vram_ops"), n,
                                                     len(props["uploads"]),
                                                     None if container is None else len(container))
                sha = zf.read("vram_sha.bin")
                if _count(man, "vram_sha") != n or len(sha) != 32 * n:
                    raise CaptureError("%s's vram_sha table is not 32 bytes per camera row" % path)
                props["vram_sha"] = [sha[32 * k:32 * k + 32] for k in range(n)]
    except CaptureError:
        raise
    except (zipfile.BadZipFile, KeyError, zlib.error, ValueError, TypeError, AttributeError, struct.error,
            OSError, NotImplementedError, RecursionError, EOFError, IndexError) as e:
        raise CaptureError("%s is not a readable capture (%s)" % (path, e)) from e
    return Capture(man, camera, summon, bones, prims, container, **props)


def matches(cap: Capture, *, container_sha256: str, plugin_sha256: Optional[str], roll: int, caster: str,
            creature=True, prims: bool = False, props: bool = False, vram_fill: int = 0) -> bool:
    """Whether an existing capture is the run that would be made now (so it can be reused): the same
    container, plugin build, roll, caster and VRAM fill, this schema's minor, the pin offsets the kit reads
    today, and the tables asked for (``creature``: the summon/bones tables and the embedded container -- an
    int also requires the bone count the kit reads from the container now; ``prims``; ``props``: every
    prop table)."""
    from .. import sfxplugin
    m = cap.manifest
    pin = sfxplugin.PINNED_BUILDS.get(plugin_sha256 or "", {})
    tables = m.get("tables") or {}
    return (m.get("container_sha256") == container_sha256 and m.get("plugin_sha256") == plugin_sha256
            and m.get("roll") == roll and m.get("caster") == caster and m.get("minor") == MINOR
            and m.get("vram_fill", 0) == vram_fill
            and m.get("pin") == _pins(pin)
            and (not creature or ("summon" in tables and "container" in tables
                                  and (isinstance(creature, bool)
                                       or (tables.get("bones") or {}).get("bone_count") == creature)))
            and (not prims or "prims" in tables)
            and (not props or all(t in tables for t in PROP_TABLES)))

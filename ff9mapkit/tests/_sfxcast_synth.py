"""Synthetic headless runs for the capture/export tests: a camera orbiting a point, with the plugin's own
layout (fp12 rotation words, integer translation, the 13 floats one frame ahead, the repeated last frame).
No game byte, no DLL.

The orbit sweeps a full turn of yaw (so the camera's quaternion passes through every branch of the
matrix-to-quaternion conversion and flips sign, as real casts do) and moves its translation every frame
(so a self-check that ignored the translation words would be caught)."""
from __future__ import annotations

import math
import struct

ONE = 4096


def rot_words(yaw: float, pitch: float):
    """A world->camera rotation (x right, y down, z forward) as the plugin stores it: rounded fp12 words."""
    cy, sy, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
    ry = [[cy, 0, -sy], [0, 1, 0], [sy, 0, cy]]
    rx = [[1, 0, 0], [0, cp, -sp], [0, sp, cp]]
    r = [[sum(rx[i][k] * ry[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    return [round(r[i][j] * ONE) for i in range(3) for j in range(3)]


def orbit_rows(n: int = 40, *, h0: int = 256, radius: float = 4000.0, turn: float = 2 * math.pi,
               last_repeats: bool = True):
    """``n`` frames of a camera orbiting the origin (``turn`` radians of yaw), H stepping 256 -> 300 half way.
    Returns the per-frame rows ``sfxhost.child.run`` reports (frame, M, H, OFX, OFY, cam, f13). Like the
    plugin, the last frame's floats describe a frame that never ran, and that frame index repeats."""
    rows = []
    for i in range(n):
        yaw, pitch = turn * i / max(1, n - 1), -0.2 + 0.01 * i
        rw = rot_words(yaw, pitch)
        t = [i, -i, int(radius) + 3 * i]               # the origin sits ~`radius` ahead: C = -R^-1 t
        rows.append({"n": i, "frame": i + 1, "prims": 10, "M": rw + t, "H": h0 if i < n // 2 else 300,
                     "OFX": 160, "OFY": 120, "cam": True, "active": 0, "bones": False, "t0": None})
    for a, b in zip(rows, rows[1:]):                   # the 13 floats are the NEXT frame's M + H
        a["f13"] = [float(v) for v in b["M"]] + [float(b["H"])]
    rows[-1]["f13"] = [float(v) + 7 for v in rows[-1]["M"]] + [float(rows[-1]["H"])]   # a frame that never ran
    if last_repeats:                                   # the plugin repeats its last frameIndex
        rows.append(dict(rows[-1], n=n))
    return rows


def words(m, t):
    """A float 3x3 (row-major) + translation -> the plugin's MATRIX: rounded fp12 words, integer translation."""
    return [round(m[i][j] * ONE) for i in range(3) for j in range(3)], [round(x) for x in t]


def creature(rows, ticks):
    """Attach the creature columns (``stepper.play(bone_count=...)``'s ``row["summon"]``) to ``rows``.

    ``ticks`` maps a row index to ``{"anchor": (r9, t3), "bones": [(r9, t3), ...], "hide": int,
    "in_arena": bool, "moved": bool, "drew": bool}`` (missing keys: drawn, nothing hidden; ``drew`` -- whether
    the motion-frame counter advanced on this draw; the plugin's often does, not always -- defaults to
    ``moved``). Rows not in
    ``ticks`` hold an active slot whose bone pointer did not move (the creature is not drawn), the first row
    an empty slot."""
    last, counter = None, 0
    for i, r in enumerate(rows):
        spec = ticks.get(i)
        if spec is None:
            r["summon"] = {"active": 0 if i == 0 else 1, "counter": counter, "data": i > 0, "hide": 0,
                           "anchor": None if last is None else last["anchor"], "bones_ptr": last is not None,
                           "in_arena": False if last is not None else None, "moved": False, "arena_off": None,
                           "bones": None if last is None else last["bones"]}
            continue
        last = {"anchor": spec["anchor"], "bones": spec["bones"]}
        counter += 1 if spec.get("drew", spec.get("moved", True)) else 0
        r["summon"] = {"active": 1, "counter": counter, "data": True, "hide": spec.get("hide", 0),
                       "anchor": spec["anchor"], "bones_ptr": True, "in_arena": spec.get("in_arena", True),
                       "moved": spec.get("moved", True), "arena_off": 0x40 * i, "bones": spec["bones"]}
    return rows


def prims(rows, per_row):
    """Attach ``row["prim_records"]`` (``stepper.play(keep_prims=True)``): ``per_row`` maps a row index to a
    list of ``(otz, body)``; other rows emitted nothing."""
    import struct
    for i, r in enumerate(rows):
        r["prim_records"] = b"".join(struct.pack("<iH", otz, len(body)) + body for otz, body in per_row.get(i, []))
    return rows


#: the synthetic GEOM a prop slot draws: 1 bone, 1 mesh, 3 vertices (the header is 0x18 bytes + one
#: 0x28-byte descriptor; byte 2 = bone count, byte 3 = mesh count)
GEOM_ENC = 0x011B2040
GEOM_HEAD = bytes([0, 0, 1, 1]) + bytes(0x14) + bytes(range(0x28))
GEOM_POOL = b"".join(struct.pack("<4h", *v) for v in ((100, 0, 0, 0), (0, 50, 0, 0), (0, 0, 25, 0)))
#: the two arena halves' RVAs (the plugin's own two)
HALVES = (0x6D824, 0xF1B28)
#: a load's bytes that no container in the tests holds (descending: the tests' containers ascend)
UPLOAD = bytes(range(7, -1, -1))
#: the matrix block a prop draw wrote just before its packets (identity rotation, t = (5, -6, 7))
PROP_MATRIX = (struct.pack("<9h2x3i", 4096, 0, 0, 0, 4096, 0, 0, 0, 4096, 5, -6, 7))


def props(rows, *, container: bytes = b""):
    """Attach the prop columns (``stepper.play(props=True)``) to ``rows`` (which must carry
    ``prim_records``) and return the result keys a prop run adds (``geoms``, ``vram_log``).

    Each row: the arena alternates halves; its packets sit after an 8-byte head gap and a 32-byte matrix
    block (``PROP_MATRIX``); from row 1 on, slot 3 is active, drawing the GEOM with its last-draw matrix in
    the arena, and slot 7 with a stale one read elsewhere. The VRAM log: a Play-time load that is a slice
    of ``container`` (when it is long enough), a Play-time load that is not (an upload), and on rows 1-2 a
    move, an executed walk ``DR_MOVE``, a screenshot the walk skipped, a store, and the same upload again.
    ``vram_sha`` is what applying that log to a zero-filled VRAM leaves at each row's end."""
    import hashlib
    from ff9mapkit.sfxhost import core
    ident = ([4096, 0, 0, 0, 4096, 0, 0, 0, 4096], [0, -100, 0])
    upload = UPLOAD
    sliced = container[16:16 + 16] if len(container) >= 32 else bytes(16)
    log = [(0, -1, "play", "load", (768, 256, 4, 2, 0, 0), sliced),
           (1, -1, "play", "load", (0, 240, 4, 1, 0, 0), upload),
           (2, 1, "update", "move", (768, 256, 2, 1, 800, 256), None),
           (3, 1, "walk", "dr_move", (768, 257, 2, 1, 900, 300), None),
           (4, 1, "walk", "screenshot", (0, 0, 2, 1, 768, 256), None),   # over the loaded cells
           (5, 2, "update", "store", (768, 256, 2, 1, 0, 0), None),
           (6, 2, "camera", "load", (0, 240, 4, 1, 0, 0), upload)]
    vram = core.Vram()
    k = 0
    while log[k][1] < 0:
        _s, _r, _p, kind, (x, y, w, h, _a, _b), data = log[k]
        vram.load(x, y, w, h, data)
        k += 1
    for i, r in enumerate(rows):
        n = len(_records(r["prim_records"]))
        offs = [40 + 32 * j for j in range(n)]
        r["arena"] = {"start": HALVES[i % 2], "cursor": 40 + 32 * n + 16, "view_pre": 0x80123456,
                      "view": 0x80123456}
        r["prim_offs"] = struct.pack("<%di" % n, *offs)
        r["gaps"] = struct.pack("<iI", 0, 8) + bytes(8) + struct.pack("<iI", 8, 32) + PROP_MATRIX
        r["effslots"] = [] if i == 0 else [
            {"slot": 3, "data": True, "shade": 2, "drawoff": 0, "slice": 0, "enc": GEOM_ENC, "parent_bone": 0,
             "geom": 0, "m_off": 8, "m": None, "anchor": ident},
            {"slot": 7, "data": True, "shade": 1, "drawoff": 0, "slice": 0, "enc": GEOM_ENC, "parent_bone": 0,
             "geom": 0, "m_off": None, "m": ([2048] * 9, [1, 2, 3]), "anchor": None}]
        while k < len(log) and log[k][1] == i:
            _s, _r, _p, kind, (x, y, w, h, dx, dy), data = log[k]
            if kind == "load":
                vram.load(x, y, w, h, data)
            elif kind in ("move", "dr_move"):
                vram.move(x, y, w, h, dx, dy)
            k += 1
        r["vram_sha"] = hashlib.sha256(vram.mem).hexdigest()
    return {"geoms": [{"enc": GEOM_ENC, "head": GEOM_HEAD, "pool": GEOM_POOL, "nv": [3]}], "vram_log": log}


def _records(rec: bytes):
    out, k = [], 0
    while k < len(rec):
        _otz, n = struct.unpack_from("<iH", rec, k)
        out.append(rec[k + 6:k + 6 + n])
        k += 6 + n
    return out


def result(rows, *, effect: int = 227, outcome: str = "ok"):
    """A ``child.run`` result around ``rows``."""
    return {"effect": effect, "outcome": outcome, "rows": rows, "frames": len(rows), "ended_at": len(rows) - 1,
            "native_frame_index": rows[-1]["frame"], "prims_total": 10 * len(rows),
            "prim_frames": [1, rows[-1]["frame"], len(rows)], "camera_frames": len(rows),
            "stream_sha256": "0" * 64, "h_changes": [], "creature_window": None, "host_errors": [],
            "request_flgs": 1, "seed_word": None,
            "plugin_sha256": "5e01f899e9090fc720f4fd563648f216f5f1f088c902d0f80aa04d34f31d43cd", "roll": 0,
            "caster": "player", "host_mode": "rework", "vram_fill": 0}

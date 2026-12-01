"""Synthetic headless runs for the capture/export tests: a camera orbiting a point, with the plugin's own
layout (fp12 rotation words, integer translation, the 13 floats one frame ahead, the repeated last frame).
No game byte, no DLL.

The orbit sweeps a full turn of yaw (so the camera's quaternion passes through every branch of the
matrix-to-quaternion conversion and flips sign, as real casts do) and moves its translation every frame
(so a self-check that ignored the translation words would be caught)."""
from __future__ import annotations

import math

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


def result(rows, *, effect: int = 227, outcome: str = "ok"):
    """A ``child.run`` result around ``rows``."""
    return {"effect": effect, "outcome": outcome, "rows": rows, "frames": len(rows), "ended_at": len(rows) - 1,
            "native_frame_index": rows[-1]["frame"], "prims_total": 10 * len(rows),
            "prim_frames": [1, rows[-1]["frame"], len(rows)], "camera_frames": len(rows),
            "stream_sha256": "0" * 64, "h_changes": [], "creature_window": None, "host_errors": [],
            "request_flgs": 1, "seed_word": None,
            "plugin_sha256": "5e01f899e9090fc720f4fd563648f216f5f1f088c902d0f80aa04d34f31d43cd", "roll": 0,
            "caster": "player", "host_mode": "rework", "vram_fill": 0}

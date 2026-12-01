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


def result(rows, *, effect: int = 227, outcome: str = "ok"):
    """A ``child.run`` result around ``rows``."""
    return {"effect": effect, "outcome": outcome, "rows": rows, "frames": len(rows), "ended_at": len(rows) - 1,
            "native_frame_index": rows[-1]["frame"], "prims_total": 10 * len(rows),
            "prim_frames": [1, rows[-1]["frame"], len(rows)], "camera_frames": len(rows),
            "stream_sha256": "0" * 64, "h_changes": [], "creature_window": None, "host_errors": [],
            "request_flgs": 1, "seed_word": None,
            "plugin_sha256": "5e01f899e9090fc720f4fd563648f216f5f1f088c902d0f80aa04d34f31d43cd", "roll": 0,
            "caster": "player", "host_mode": "rework", "vram_fill": 0}

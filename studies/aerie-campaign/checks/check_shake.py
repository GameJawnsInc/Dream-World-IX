"""The screen-shake and sound steps, in the game (shake_room.field.toml: a still second, a sound, a 3-second
6-px shake, then a line).

    py tools/deploy_field.py studies/aerie-campaign/checks/shake_room.field.toml --id 31738
    py tools/play.py studies/aerie-campaign/checks/check_shake.py

The room is black but for Freya and Steiner, so the top and bottom of everything drawn moves with the camera. The
checks:
  * the scene holds control from the start;
  * before the shake (the still second) the drawn box sits still;
  * during the shake it moves up AND down, by about the shake's size on screen;
  * with the line up it is back where it sat before the shake, to the pixel (the release glided the camera home);
  * control comes back after the line, and the box is still home.
The sound is not measured (the harness has no ear): it is the kit's chime op, the same bytes the chests play.
Writes out/check_shake.json.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "ff9mapkit"))          # THIS worktree's kit, not an installed one

ROOM = 31738
OUT = HERE / "out" / "check_shake.json"
STRENGTH = 6


def drawn_box(path):
    """(top, bottom) rows of everything brighter than the black floor, ignoring the bottom-right corner icon and any
    dialogue window (rows above the characters are only window when one is open, so a caller skips those frames)."""
    a = np.asarray(Image.open(path).convert("L"), dtype=np.int16)
    h, w = a.shape
    a = a[: int(h * 0.9), : int(w * 0.9)]                    # the corner icon lives bottom-right
    rows = np.where((a > 40).sum(axis=1) > 3)[0]
    return (int(rows[0]), int(rows[-1])) if rows.size else None


def run(g):
    report = {"samples": []}
    g.newgame()
    g.no_encounters(True)
    g.warp(ROOM)
    g.wait_frames(30)
    g.walk_to(-160, -1500, tolerance=30.0, strict=False)      # beside Steiner (west of the spawn) ...
    g.walk("left", 2)                                          # ... facing him
    g.press("confirm")                                         # the talk starts the scene
    # sample frames until the line opens (the still second, then the shake)
    t0 = time.time()
    n = 0
    while time.time() - t0 < 30:
        st = g.state
        if st.dialog_open:
            break
        p = g.shot(f"s{n:03d}")
        st2 = g.state
        box = drawn_box(p)
        report["samples"].append({"n": n, "t": round(time.time() - t0, 3), "frame": st2.frame,
                                  "control": bool(st2.control), "fading": bool(st2.fading), "box": box})
        n += 1
    g.wait_for(lambda s: s.dialog_open, timeout=20.0, what="Steiner's line")
    g.wait_frames(20)
    line = drawn_box(g.shot("line"))                          # NOTE: the window is drawn too -- judged by bottom only
    report["line_box"] = line
    while g.state.dialog_open:
        g.press("confirm")
        g.wait_frames(20)
    st = g.wait_control(timeout=20.0)
    g.wait_frames(20)
    after = drawn_box(g.shot("after"))
    report["after_box"] = after

    live = [s for s in report["samples"] if s["box"] and not s["fading"]]
    held = [s for s in live if not s["control"]]
    g.check(bool(live) and len(held) == len(live), "the scene held control on every sampled frame",
            f"{len(live)} samples, {len(live) - len(held)} with control")
    bottoms = [s["box"][1] for s in live]
    home = after[1] if after else None
    report["bottoms"] = bottoms
    report["home"] = home
    still = [b for b in bottoms[:3]]
    g.check(bool(still) and len(set(still)) == 1 and still[0] == home,
            "before the shake the drawn box sits still, where it sits after the scene", f"first {still}, home {home}")
    lo, hi = (min(bottoms) - home, max(bottoms) - home) if bottoms and home is not None else (0, 0)
    report["swing"] = [lo, hi]
    g.check(lo < 0 < hi, "during the shake the view moved both up and down", f"swing {lo}..{hi} px from home")
    g.check(max(-lo, hi) >= STRENGTH, f"the swing is at least the shake's {STRENGTH} px on screen",
            f"swing {lo}..{hi} px")
    g.check(line is not None and line[1] == home, "with the line up the view is back home, to the pixel",
            f"line bottom {line and line[1]}, home {home}")
    g.check(bool(st.control), "control came back after the line")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")

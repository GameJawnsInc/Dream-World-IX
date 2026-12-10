"""The flash step, in the game (flash_room.field.toml: a still second, a white flash, a red flash, then a line).

    py tools/deploy_field.py studies/aerie-campaign/checks/flash_room.field.toml --id 31739
    py tools/play.py studies/aerie-campaign/checks/check_flash.py

The room is black but for Freya and Steiner, so the screen's mean colour says what the fade is doing. The checks:
  * the scene holds control on every sampled frame;
  * before the flashes the screen is dark (the baseline);
  * the white flash lights the whole screen up (all three channels high);
  * the red flash lights it red (red high, green and blue near the baseline);
  * after the scene the screen is back to the baseline -- the flash leaves no tint behind;
  * control comes back.
Writes out/check_flash.json.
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

ROOM = 31739
OUT = HERE / "out" / "check_flash.json"


def mean_rgb(path):
    """The mean colour of the frame above the bottom tenth (the corner icon lives there)."""
    a = np.asarray(Image.open(path).convert("RGB"), dtype=np.float64)
    h = a.shape[0]
    return [round(float(x), 1) for x in a[: int(h * 0.9)].reshape(-1, 3).mean(axis=0)]


def run(g):
    report = {"samples": []}
    g.newgame()
    g.no_encounters(True)
    g.warp(ROOM)
    g.wait_frames(30)
    report["before"] = mean_rgb(g.shot("before"))
    g.walk_to(-160, -1500, tolerance=30.0, strict=False)      # beside Steiner (west of the spawn) ...
    g.walk("left", 2)                                          # ... facing him
    g.press("confirm")                                         # the talk starts the scene
    t0 = time.time()
    n = 0
    while time.time() - t0 < 30:
        if g.state.dialog_open:
            break
        p = g.shot(f"s{n:03d}")
        st = g.state
        report["samples"].append({"n": n, "t": round(time.time() - t0, 3), "control": bool(st.control),
                                  "rgb": mean_rgb(p)})
        n += 1
    g.wait_for(lambda s: s.dialog_open, timeout=20.0, what="Steiner's line")
    while g.state.dialog_open:
        g.press("confirm")
        g.wait_frames(20)
    st = g.wait_control(timeout=20.0)
    g.wait_frames(20)
    report["after"] = mean_rgb(g.shot("after"))

    s = report["samples"]
    base = report["before"]
    g.check(bool(s) and all(not x["control"] for x in s), "the scene held control on every sampled frame",
            f"{len(s)} samples, {sum(x['control'] for x in s)} with control")
    g.check(max(base) < 40, "before the flashes the screen is dark", f"mean {base}")
    white = max(s, key=lambda x: min(x["rgb"]))
    report["white_peak"] = white
    g.check(min(white["rgb"]) > 150, "the white flash lights the whole screen up", f"peak {white['rgb']} at {white['t']}s")
    red = max(s, key=lambda x: x["rgb"][0] - max(x["rgb"][1], x["rgb"][2]))
    report["red_peak"] = red
    r, gg, b = red["rgb"]
    g.check(r > 120 and gg < base[1] + 25 and b < base[2] + 25 and red["t"] > white["t"],
            "the red flash lights it red, after the white one", f"peak {red['rgb']} at {red['t']}s")
    aft = report["after"]
    g.check(all(abs(aft[i] - base[i]) < 3 for i in range(3)), "after the scene the screen is back to the baseline",
            f"before {base}, after {aft}")
    g.check(bool(st.control), "control came back after the line")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")

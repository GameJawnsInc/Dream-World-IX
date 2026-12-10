"""The camera step, in the game (camera_room.field.toml: pan to Steiner, hold, back to Freya, away again, end).

    py tools/deploy_field.py studies/aerie-campaign/checks/camera_room.field.toml --id 31740
    py tools/play.py studies/aerie-campaign/checks/check_camera.py

Freya is red and Steiner silver on a black floor, and they stand too far apart to share the screen, so each frame says
who the camera is on and where they stand on screen. The checks:
  * the scene holds control on every sampled frame;
  * before the pan Freya is on screen and Steiner is not;
  * held on Steiner, he stands where Freya stood before (the same screen column) and she is gone;
  * after "player", Freya is back in her column;
  * after the scene -- which ended with the camera on Steiner -- Freya is back in her column with control: the scene
    brought the camera home itself.
Writes out/check_camera.json.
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

ROOM = 31740
OUT = HERE / "out" / "check_camera.json"
COLUMN_TOL = 24                                     # screen px


def who(path):
    """{"who": "freya" | "steiner" | None, "x": the centre column of everything drawn}, above the bottom tenth (the
    corner icon) and below the top third (a dialogue window). Calibrated on this bench's own frames
    (20261209-230219): Freya shows 6600-7800 strongly red pixels, Steiner under 250 red and 8800-11000 grey-white
    (his armour has red trim, and Freya white feet, so neither colour alone tells them apart)."""
    a = np.asarray(Image.open(path).convert("RGB"), dtype=np.int16)
    h = a.shape[0]
    a = a[int(h * 0.33): int(h * 0.9)]
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    red = int(((r > 150) & (r - g > 60) & (r - b > 60)).sum())
    silver = int(((r > 150) & (g > 150) & (b > 150) & (abs(r - g) < 30) & (abs(g - b) < 30)).sum())
    lit = (r + g + b) > 120
    cols = np.where(lit.any(axis=0))[0]
    x = round(float(np.where(lit)[1].mean()), 1) if cols.size else None
    name = "freya" if red > 4000 else "steiner" if (silver > 5000 and red < 800) else None
    return {"who": name, "x": x, "red": red, "silver": silver}


def run(g):
    report = {"samples": []}
    g.newgame()
    g.no_encounters(True)
    g.warp(ROOM)
    g.wait_frames(40)
    report["before"] = who(g.shot("before"))
    g.press("confirm")                                         # the press zone under Freya starts the scene
    t0 = time.time()
    n = 0
    while time.time() - t0 < 40:
        if g.state.dialog_open:
            break
        p = g.shot(f"s{n:03d}")
        st = g.state
        report["samples"].append({"n": n, "t": round(time.time() - t0, 3), "control": bool(st.control), **who(p)})
        n += 1
    g.wait_for(lambda s: s.dialog_open, timeout=20.0, what="Steiner's line")
    g.wait_frames(20)
    report["line"] = who(g.shot("line"))
    while g.state.dialog_open:
        g.press("confirm")
        g.wait_frames(20)
    st = g.wait_control(timeout=20.0)
    g.wait_frames(20)
    report["after"] = who(g.shot("after"))

    s = report["samples"]
    base = report["before"]
    col = base["x"]
    g.check(bool(s) and all(not x["control"] for x in s), "the scene held control on every sampled frame",
            f"{len(s)} samples, {sum(x['control'] for x in s)} with control")
    g.check(base["who"] == "freya", "before the pan Freya is on screen and Steiner is not", str(base))
    on_steiner = [x for x in s if x["who"] == "steiner" and abs(x["x"] - col) <= COLUMN_TOL]
    report["on_steiner"] = [(x["t"], x["x"]) for x in on_steiner]
    g.check(len(on_steiner) >= 3, "held on Steiner, he stands in Freya's column and she is off-screen",
            f"{len(on_steiner)} frames at {sorted({x['x'] for x in on_steiner})[:6]}, Freya's column {col}")
    first_hold = on_steiner[0]["t"] if on_steiner else 1e9
    back = [x for x in s if x["t"] > first_hold and x["who"] == "freya" and abs(x["x"] - col) <= COLUMN_TOL]
    g.check(len(back) >= 3, "after camera = \"player\" Freya is back in her column",
            f"{len(back)} frames after the first hold")
    line = report["line"]
    g.check(line["who"] == "steiner", "the line is said with the camera on Steiner", str(line))
    aft = report["after"]
    g.check(aft["who"] == "freya" and abs(aft["x"] - col) <= COLUMN_TOL and bool(st.control),
            "after the scene the camera is home on Freya, with control", f"{aft}, control {st.control}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")

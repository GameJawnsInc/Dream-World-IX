"""What the screen shows, frame by frame, as the Lift Landing (31700) loads after a New Game and a debug warp.

    py tools/play.py studies/aerie-campaign/checks/probe_entry_reveal.py

Takes a frame as often as the harness allows from the warp until the first line of the arrival scene, and
records the game's own fading flag beside each. Writes out/probe_entry_reveal.json.
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "ff9mapkit"))

ROOM = 31700
OUT = HERE / "out" / "probe_entry_reveal.json"


def run(g):
    g.newgame()
    g.no_encounters(True)
    g.send(f"warp {ROOM} 0 -1", wait=False)
    rows = []
    t0 = time.time()
    n = 0
    while time.time() - t0 < 14.0:
        s = g.state
        raw = s.raw
        if raw.get("field", {}).get("id") == ROOM or rows:
            n += 1
            shot = str(g.shot(f"reveal-{n:03d}"))
            s = g.state
            rows.append({"frame": s.frame, "fading": s.raw.get("fading"), "field": s.field_id,
                         "dialog": s.dialog_open, "control": bool(s.control), "shot": shot})
            if s.dialog_open:
                break
        else:
            time.sleep(0.005)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    g.check(bool(rows), "frames were taken across the room's load", f"{len(rows)} frames")

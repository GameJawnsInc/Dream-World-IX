"""A real New Game into the Lift Landing (31700), frame by frame: is the room ever shown before its fade-in?

    py tools/wire_newgame_from_stock.py 31700          (once: New Game -> the stock opening -> Field(31700))
    py tools/play.py studies/aerie-campaign/checks/probe_newgame_arrival.py

Starts a New Game and lets the stock opening run. From the moment the field is 31700 it takes a frame as often
as the harness allows, until the arrival scene's first line, and measures each frame's mean brightness. The
room must come up from black: the first frames dark, then rising, never bright-dark-bright. Writes
out/probe_newgame_arrival.json.
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "ff9mapkit"))

ROOM = 31700
OUT = HERE / "out" / "probe_newgame_arrival.json"


def run(g):
    from PIL import Image
    g.newgame()
    g.wait_for(lambda s: s.field_id == ROOM, timeout=240.0, what="New Game to reach the Lift Landing")
    rows = []
    after = 0
    t0 = time.time()
    while time.time() - t0 < 20.0:
        shot = g.shot(f"arrive-{len(rows) + 1:03d}")
        s = g.state
        im = Image.open(shot).convert("L").resize((160, 90))
        px = im.tobytes()
        rows.append({"frame": s.frame, "bright": round(sum(px) / len(px), 1), "dialog": s.dialog_open,
                     "shot": str(shot)})
        if s.dialog_open:                                  # the first line opens as the fade-in starts:
            after = after + 1 if after else 1              # go on a little, to see the room come up
            if after > 8:
                break
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    b = [r["bright"] for r in rows]
    peak = max(b)
    first_bright = next(i for i, v in enumerate(b) if v > 0.6 * peak)
    dip = any(v < 0.3 * peak for v in b[first_bright:])
    g.check(b[0] < 0.3 * peak, "the room's first captured frame is dark", f"{b[:6]} of a peak {peak}")
    g.check(not dip, "once the room is bright it never goes dark again before the scene", f"{b}")
    g.check(rows[-1]["dialog"], "the arrival scene's first line opened", f"{len(rows)} frames")
    g.check(peak > 60, "the room came up to full brightness under the first line", f"peak {peak}")

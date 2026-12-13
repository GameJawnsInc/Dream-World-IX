"""A New Game with the opening movie SKIPPED by the player, frame by frame, into the Lift Landing (31700).

    py tools/play.py studies/aerie-campaign/checks/probe_newgame_skip.py

Presses the buttons a player skips the movie with while it plays, and takes a frame as often as the harness
allows from the New Game until the arrival scene's first line has been up a moment. Records the field id and the
mean brightness of each frame: the room (field 31700) must never be bright, then dark, then bright again.
Writes out/probe_newgame_skip.json.
"""
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "ff9mapkit"))

ROOM = 31700
OUT = HERE / "out" / "probe_newgame_skip.json"
SKIP = os.environ.get("HG_SKIP", "1") == "1"


def run(g):
    from PIL import Image
    g.newgame()
    rows, after, skipped = [], 0, False
    t0 = time.time()
    while time.time() - t0 < 60.0:
        s = g.state
        if SKIP and not skipped and s.field_id != ROOM and time.time() - t0 > 3.0:
            # the engine's own skip (FieldHUD.OnKeyConfirm): Confirm opens "skip the movie?", cursor on No (1);
            # Up to Yes (0), Confirm
            g.press("confirm")
            g.wait_frames(40)
            g.press("up")
            g.wait_frames(10)
            g.send("press confirm", wait=False)
            skipped = True
        shot = g.shot(f"skip-{len(rows) + 1:03d}")
        s = g.state
        px = Image.open(shot).convert("L").resize((160, 90)).tobytes()
        rows.append({"frame": s.frame, "field": s.field_id, "bright": round(sum(px) / len(px), 1),
                     "dialog": s.dialog_open, "shot": str(shot)})
        if s.field_id == ROOM and s.dialog_open:
            after += 1
            if after > 8:
                break
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    room = [r["bright"] for r in rows if r["field"] == ROOM]
    g.check(bool(room), "New Game reached the Lift Landing", f"{len(rows)} frames, {len(room)} in the room")
    peak = max(room) if room else 0
    seen_bright, dipped = False, False
    for v in room:
        if v > 0.6 * peak:
            if dipped:
                break
            seen_bright = True
        elif seen_bright and v < 0.25 * peak:
            dipped = True
    g.check(not dipped, "the room is never shown and then blacked out", f"{room}")
    g.check(room and room[0] < 0.25 * peak, "the room's first frame is dark", f"{room[:5]} of a peak {peak}")

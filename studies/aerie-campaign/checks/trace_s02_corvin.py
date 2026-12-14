"""Trace Corvin's walk down the terraces in S02 (31701): his position every 2 frames from the mother's line to
the first window after it (or 40 s). Writes out/trace_s02_corvin.json.

    py tools/play.py studies/aerie-campaign/checks/trace_s02_corvin.py
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import _scene  # noqa: E402

ROOM = 31701
OUT = HERE / "out" / "trace_s02_corvin.json"


def run(g):
    report = {}
    g.newgame()
    g.no_encounters(True)
    g.send(f"warp {ROOM} 1 -1")
    g.wait_for(lambda s: s.field_id == ROOM, timeout=60.0, what="the room")
    _scene.page(g, "there's a knight", "t-1", report)
    _scene.page(g, "Come here", "t-2", report)
    track, t0, shots = [], time.time(), 0
    while time.time() - t0 < 40:
        s = g.state
        if s.dialog_open:
            break
        for o in s.objects or []:
            if o.get("model") == 66 and o.get("uid") == 2:
                row = [s.raw.get("frame"), round(o["x"]), round(o["y"]), round(o["z"])]
                if not track or track[-1][1:] != row[1:] or len(track) < 2 or track[-2][1:] != row[1:]:
                    track.append(row)
        g.wait_frames(2)
        if int((time.time() - t0) / 2.0) > shots:
            shots += 1
            g.shot(f't-walk-{shots}')
    g.shot("t-end")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"track": track, "ended_on_window": g.state.dialog_open}), encoding="utf-8")
    g.check(True, "trace written", f"{len(track)} points, last {track[-1] if track else None}")

"""How a door's walk-out plays in the game: where the player is each frame from the trigger to the room change.

    py tools/play.py studies/aerie-campaign/checks/probe_door_runout.py

Warps into the Cloister (31701) at its arrival from the Flag Stair, holds South into the door back to the Flag
Stair, and samples the player's position until the field changes. Reports the frame control was taken (the
trigger), how far he travelled after it, and how many frames he stood still before the room changed. Writes
out/probe_door_runout.json.
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "ff9mapkit"))

ROOM, ENTRANCE, NEXT = 31701, 4, 31704
OUT = HERE / "out" / "probe_door_runout.json"


def run(g):
    g.newgame()
    g.no_encounters(True)
    g.send(f"warp {ROOM} {ENTRANCE} -1")
    g.wait_for(lambda s: s.field_id == ROOM, timeout=60.0, what=f"field {ROOM} to load")
    g.wait_control(timeout=30.0)
    g.wait_frames(30)
    samples = []
    g.hold("down", 400)                                    # South, toward the camera: the door's side
    t0 = time.time()
    last = None
    while time.time() - t0 < 25.0:
        s = g.state
        if s.field_id != ROOM:
            break
        row = (s.frame, round(s.player_x, 1), round(s.player_z, 1), bool(s.control))
        if row != last:
            samples.append(row)
            last = row
        time.sleep(0.004)
    left = g.state.field_id
    trig = next((i for i, r in enumerate(samples) if not r[3]), None)
    rep = {"samples": samples, "left_for": left}
    if trig is not None:
        after = samples[trig:]
        x0, z0 = after[0][1], after[0][2]
        xe, ze = after[-1][1], after[-1][2]
        moved = ((xe - x0) ** 2 + (ze - z0) ** 2) ** 0.5
        stop = next((i for i in range(len(after) - 1) if all(a[1:3] == after[i][1:3] for a in after[i:])), None)
        rep.update(trigger_frame=after[0][0], trigger_at=[x0, z0], ends_at=[xe, ze], moved=moved,
                   frames_after_trigger=after[-1][0] - after[0][0],
                   frames_moving=(after[stop][0] - after[0][0]) if stop is not None else None,
                   frames_still=(after[-1][0] - after[stop][0]) if stop is not None else 0)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rep, indent=1), encoding="utf-8")
    g.check(left == NEXT, "the door took him to the Flag Stair", f"field {left}")
    g.check(trig is not None, "control was taken before the room changed",
            json.dumps({k: v for k, v in rep.items() if k != "samples"}))

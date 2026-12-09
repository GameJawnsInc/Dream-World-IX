"""Diagnostic for check_rooms.py's door walk: in room A the player had control after the battle and did not move
or turn for any press. When does movement stop? A raw 30-frame 'hold up' (north, +z in this room) is pressed at
each point and the displacement and facing read back -- no calibration, no route planning in the way.

    py tools/play.py studies/aerie-campaign/checks/diag_move.py

Answer (2026-12-08, before the rooms had an [encounter] block): it moved after the scene and after a re-warp, and
NOT after a harness-started battle. The rooms had no after-battle handler; an [encounter] block brings one, and
with it check_rooms.py walks on after both battles. Kept as the record of that reading.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
FREYA_ROOM, TALL_ROOM = 31730, 31732
OUT = HERE / "out" / "diag_move.json"


def try_move(g, tag, rows, key="up"):
    g.wait_frames(30)
    a = g.state
    g.send(f"hold {key} 30")
    g.wait_frames(50)
    b = g.state
    moved = None if a.player_z is None or b.player_z is None else round(b.player_z - a.player_z)
    rows[tag] = {"field": b.field_id, "control": bool(a.control), "before": [a.player_x, a.player_z],
                 "after": [b.player_x, b.player_z], "moved_z": moved,
                 "face": b.raw.get("player", {}).get("face"), "clip": b.player_clip}
    g._log(f"[diag] {tag}: {rows[tag]}")
    g.check(moved is not None and abs(moved) > 100, f"{tag}: a 30-frame hold {key} moves the player", f"{rows[tag]}")


def run(g):
    rows = {}
    g.newgame()
    g.no_encounters(True)
    g.warp(TALL_ROOM)
    try_move(g, "1 tall room, fresh", rows)

    g.send(f"warp {FREYA_ROOM} -1 -1")
    g.wait_for(lambda s: s.field_id == FREYA_ROOM, timeout=60.0, what="room A")
    g.watch_cutscene(timeout=120.0, choices="default")
    g.wait_control(timeout=20.0)
    try_move(g, "2 room A, right after its scene", rows)

    epoch = g.state.battle_epoch
    g.start_battle(67)
    g.fight()
    g.wait_for(lambda s: s.field_id == FREYA_ROOM and s.control and not s.in_battle and s.battle_epoch != epoch,
               timeout=90.0, what="the return to room A")
    try_move(g, "3 room A, after a harness battle", rows)

    g.warp(FREYA_ROOM, entrance=1)
    try_move(g, "4 room A, re-warped (scene already played)", rows, key="down")   # arrival is 300 south of the door

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rows, indent=1, default=str), encoding="utf-8")

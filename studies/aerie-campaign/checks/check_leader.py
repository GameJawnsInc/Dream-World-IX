"""The leader's model in every room, in the game: Freya at the Bells end and along the path, Steiner at the Spur.

    py tools/play.py studies/aerie-campaign/checks/check_leader.py

Warps into each room and reads the controlled character's model off the harness state.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "ff9mapkit"))

FREYA, STEINER = "GEO_MAIN_F0_FRJ", "GEO_MAIN_F0_STN"
ROOMS = [(31701, "cloister", FREYA), (31702, "rainhall", FREYA), (31703, "bellloft", FREYA), (31704, "flagstair", FREYA),
         (31705, "ledge", FREYA), (31706, "shrine", FREYA), (31707, "windpipe", FREYA), (31708, "roost", FREYA),
         (31709, "watch", STEINER), (31710, "gate", STEINER), (31711, "yard", STEINER), (31712, "cabin", STEINER),
         (31713, "tower", STEINER)]


def run(g):
    g.newgame()
    g.no_encounters(True)
    for fid, key, want in ROOMS:
        g.send(f"warp {fid} 0 -1")
        g.wait_for(lambda s, fid=fid: s.field_id == fid, timeout=60.0, what=f"field {fid} to load")
        g.wait_frames(150)                                   # (no wait for control: a room's entry scene holds it)
        geo = (g.state.raw.get("player") or {}).get("geo") if hasattr(g.state, "raw") else None
        g.shot(f"leader-{key}")
        g.check(geo == want, f"{key}: the leader is {want}", f"{geo}")

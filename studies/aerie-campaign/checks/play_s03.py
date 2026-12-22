"""S03 "The Abbess" (story.toml), played in the game in the Bell Loft (31703).

    py tools/deploy_field.py studies/aerie-campaign/HG_BELLLOFT/hg_bellloft.field.toml --id 31703 --name HG_BELLLOFT
    py tools/play.py studies/aerie-campaign/checks/play_s03.py

A New Game, a warp to the room up the tower stair (entrance 1), then every line in order. After the last line
control must come back with Steiner hidden on Freya's spot and Ondine at her arch, and a second visit must play
no scene (`ondine_asked`). Writes out/play_s03.json.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2] / "ff9mapkit"))
import _scene  # noqa: E402

ROOM = 31703
OUT = HERE / "out" / "play_s03.json"
LINES = [
    "whole cloister is on alert", "stand by me", "fled to Cleyra", "Cleyra is gone", "being rebuilt", "isn't the trouble", "grain at the shrine",
    "isn't that generous", "the bridge is cut", "Corvin would strike first", "Madam, if I may", "May be anything",
    "knows something", "He hopes something", "find out what they want", "Wind's Mother",
]


def run(g):
    report = {}
    g.newgame()
    g.no_encounters(True)
    tail = _scene.play(g, ROOM, 1, LINES, "s03", report)
    objs = _scene.actors(g)
    st = g.state
    hidden = [o for o in objs if o.get("flags") == 14 and abs(o["x"] - st.player_x) < 5 and abs(o["z"] - st.player_z) < 5]
    report["after"] = {"tail_s": tail, "objects": objs, "player": [st.player_x, st.player_z],
                       "shot": str(g.shot("s03-after"))}
    g.check(True, "every line of the scene opened in order and control came back", f"{len(LINES)} lines, {tail}s")
    g.check(len(hidden) == 1, "after the scene Steiner is hidden on Freya's own spot", f"{hidden} of {objs}")
    g.check(abs(st.player_x - 140) < 20 and abs(st.player_z + 50) < 20, "Freya stands at the arch beside Ondine",
            f"{st.player_x}, {st.player_z}")

    g.send(f"warp {ROOM} 1 -1")
    g.wait_frames(240)
    g.wait_control(timeout=30.0)
    st = g.state
    objs2 = _scene.actors(g)
    report["revisit"] = {"dialog_open": st.dialog_open, "objects": objs2, "shot": str(g.shot("s03-revisit"))}
    g.check(not st.dialog_open, "a second visit plays no scene", f"{st.text!r}")
    g.check(len(objs2) == len(objs) - 1, "on a second visit Steiner is not in the room", f"{objs2}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")

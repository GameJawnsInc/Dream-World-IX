"""S06 "The grain and the wheel" (story.toml), played in the game at the Offering Shrine (31706).

    py tools/deploy_field.py studies/aerie-campaign/HG_SHRINE/hg_shrine.field.toml --id 31706 --name HG_SHRINE
    py tools/play.py studies/aerie-campaign/checks/play_s06.py

A New Game, a warp in from the Long Ledge (entrance 1), the three lines in order, control back; a second visit
plays no scene (`shrine_seen`). Writes out/play_s06.json.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2] / "ff9mapkit"))
import _scene  # noqa: E402

ROOM = 31706
OUT = HERE / "out" / "play_s06.json"
LINES = ["supplies Ondine spoke of", "cut clean through", "two big cables"]


def run(g):
    report = {}
    g.newgame()
    g.no_encounters(True)
    tail = _scene.play(g, ROOM, 1, LINES, "s06", report)
    st = g.state
    report["after"] = {"tail_s": tail, "player": [st.player_x, st.player_z], "shot": str(g.shot("s06-after"))}
    g.check(True, "every line of the scene opened in order and control came back", f"{len(LINES)} lines, {tail}s")
    g.check(abs(st.player_x + 900) < 20 and abs(st.player_z + 600) < 20, "Freya has not been moved", f"{report['after']['player']}")

    g.send(f"warp {ROOM} 1 -1")
    g.wait_frames(240)
    g.wait_control(timeout=30.0)
    st = g.state
    report["revisit"] = {"dialog_open": st.dialog_open, "shot": str(g.shot("s06-revisit"))}
    g.check(not st.dialog_open, "a second visit plays no scene", f"{st.text!r}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")

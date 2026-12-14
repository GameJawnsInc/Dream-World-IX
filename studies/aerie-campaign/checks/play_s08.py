"""S08 "Red cloth" (story.toml), played in the game in the Roost (31708), without the Stormroc fight.

    py tools/deploy_field.py studies/aerie-campaign/HG_ROOST/hg_roost.field.toml --id 31708 --name HG_ROOST
    py tools/play.py studies/aerie-campaign/checks/play_s08.py

A New Game, a warp in from the Windpipe (entrance 1), the five lines in order. At his first line Steiner must
stand in view below the red nest; after the last, control is back with Steiner hidden on Freya's spot, and a
second visit plays no scene (`roost_seen`). Writes out/play_s08.json.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2] / "ff9mapkit"))
import _scene  # noqa: E402

ROOM = 31708
OUT = HERE / "out" / "play_s08.json"
LINES = ["Alexandrian tabard", "Burmecian banner", "taken from both", "lost people here", "Your sword"]
STEINER = 5489


def steiner(g):
    return next((o for o in _scene.actors(g) if o.get("model") == STEINER), None)


def run(g):
    report = {}
    g.newgame()
    g.no_encounters(True)
    g.send(f"warp {ROOM} 1 -1")
    g.wait_for(lambda s: s.field_id == ROOM, timeout=60.0, what="the Roost")
    g.wait_for(lambda s: s.dialog_open and "tabard" in s.text, timeout=90.0, what="Steiner's first line")
    g.wait_frames(60)
    s1 = steiner(g)
    report["line1"] = {"steiner": s1, "shot": str(g.shot("s08-line1"))}
    g.check(s1 is not None and s1["flags"] == 5 and abs(s1["x"] + 1000) < 30 and abs(s1["z"] - 100) < 30,
            "at his first line Steiner stands in view below the red nest", f"{s1}")
    for i, marker in enumerate(LINES, 1):
        _scene.page(g, marker, f"s08-{i:02d}", report)
    g.wait_control(timeout=60.0)
    g.wait_frames(30)
    s2, st = steiner(g), g.state
    report["after"] = {"steiner": s2, "player": [st.player_x, st.player_z], "shot": str(g.shot("s08-after"))}
    g.check(True, "every line of the scene opened in order and control came back", f"{len(LINES)} lines")
    g.check(s2 is not None and s2["flags"] == 14 and abs(s2["x"] - st.player_x) < 5 and abs(s2["z"] - st.player_z) < 5,
            "after the scene Steiner is hidden on Freya's own spot", f"{s2} / {st.player_x}, {st.player_z}")

    g.send(f"warp {ROOM} 1 -1")
    g.wait_frames(240)
    g.wait_control(timeout=30.0)
    st, s3 = g.state, steiner(g)
    report["revisit"] = {"dialog_open": st.dialog_open, "steiner": s3, "shot": str(g.shot("s08-revisit"))}
    g.check(not st.dialog_open and s3 is not None and s3["flags"] == 14,
            "a second visit plays no scene and Steiner stays out of view", f"{st.text!r} {s3}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")

"""S02 "The outpost" (story.toml), played in the game in the Cloister (31701).

    py tools/deploy_field.py studies/aerie-campaign/HG_CLOISTER/hg_cloister.field.toml --id 31701 --name HG_CLOISTER
    py tools/play.py studies/aerie-campaign/checks/play_s02.py

A New Game, a warp to the room through the lift's door (entrance 1), then every line in order. After the last
line control must come back, Steiner must be hidden, and a second visit must play no scene (`corvin_met`).
Writes out/play_s02.json (each window's wait in seconds: the long ones are Corvin's walk down and back up).
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2] / "ff9mapkit"))
import _scene  # noqa: E402

ROOM = 31701
OUT = HERE / "out" / "play_s02.json"
LINES = [
    "there's a knight", "Come here", "Freya Crescent", "what a relief", "Four years", "good reason for bringing",
    "atone for Brahne", "gathering in Lindblum", "desolate ruin", "trust our oppressors", "not her mother", "bends to corruption",
    "Her heart is pure", "helping us here and now", "smoke and light signals", "waiting for orders",
    "trust of the diaspora", "go and investigate", "Ask Mother Ondine",
]


def run(g):
    report = {}
    g.newgame()
    g.no_encounters(True)
    tail = _scene.play(g, ROOM, 1, LINES, "s02", report)
    objs = _scene.actors(g)
    st = g.state                                        # (the save moogle's two parts are hidden objects too)
    hidden = [o for o in objs if o.get("flags") == 14 and abs(o["x"] - st.player_x) < 5 and abs(o["z"] - st.player_z) < 5]
    home = {2: (-1250, 650), 5: (250, -1280), 6: (750, -1700)}      # Corvin, the Mother, the Child
    away = {u: (round(o["x"]), round(o["z"])) for o in objs for u in [o["uid"]]
            if u in home and (abs(o["x"] - home[u][0]) > 20 or abs(o["z"] - home[u][1]) > 20)}
    report["after"] = {"tail_s": tail, "objects": objs, "player": [st.player_x, st.player_z],
                       "shot": str(g.shot("s02-after"))}
    g.check(True, "every line of the scene opened in order and control came back", f"{len(LINES)} lines, {tail}s")
    g.check(len(hidden) == 1, "after the scene Steiner is hidden on Freya's own spot", f"{hidden}")
    g.check(not away, "Corvin, the Mother and the Child are back where a later visit finds them", f"{away}")

    g.send(f"warp {ROOM} 1 -1")
    g.wait_frames(240)
    g.wait_control(timeout=30.0)
    st = g.state
    objs2 = _scene.actors(g)
    report["revisit"] = {"dialog_open": st.dialog_open, "objects": objs2, "shot": str(g.shot("s02-revisit"))}
    g.check(not st.dialog_open, "a second visit plays no scene", f"{st.text!r}")
    g.check(len(objs2) == len(objs) - 1, "on a second visit Steiner is not in the room", f"{objs2}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")

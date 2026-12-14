"""S08 "Red cloth" (story.toml), played in the game in the Roost (31708), up to the start of the Stormroc's fight.

    py tools/deploy_field.py studies/aerie-campaign/HG_ROOST/hg_roost.field.toml --id 31708 --name HG_ROOST
    py tools/play.py studies/aerie-campaign/checks/play_s08.py

A New Game, a warp in from the Windpipe (entrance 1), the five lines in order. At his first line Steiner must
stand in view below the red nest, and he must still be on the field for Freya's call; the scene must end in the
fight (battle 31720) by itself. The fight and what follows are checks/play_s09.py's. Writes out/play_s08.json.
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
    epoch = g.state.battle_epoch
    for i, marker in enumerate(LINES, 1):
        _scene.page(g, marker, f"s08-{i:02d}", report)
        if i == len(LINES) - 1:                              # before her call: where the two stand
            report["before_call"] = {"steiner": steiner(g), "player": [g.state.player_x, g.state.player_z]}
    for n in (10, 14, 14):                                   # his sword comes out between her call and the fight
        g.wait_frames(n)
        if not g.state.in_battle:
            g.shot(f"s08-drawn-{n}")
    g.wait_for(lambda s: s.in_battle and s.battle_epoch != epoch, timeout=60.0, what="the Stormroc's fight")
    st = g.state
    report["fight"] = {"scene": st.battle.get("scene"), "shot": str(g.shot("s08-fight"))}
    g.check(True, "every line of the scene opened in order", f"{len(LINES)} lines")
    g.check(st.battle.get("scene") == 31720, "the scene ends in the Stormroc's fight, with no walk in between",
            f"scene {st.battle.get('scene')}")
    s2 = report["before_call"]["steiner"]
    g.check(s2 is not None and s2["flags"] == 5, "Steiner is still on the field for Freya's call (he does not fold into her)", f"{s2}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")

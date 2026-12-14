"""S05 "The first gust" (story.toml), played in the game on the Flag Stair (31704).

    py tools/deploy_field.py studies/aerie-campaign/HG_FLAGSTAIR/hg_flagstair.field.toml --id 31704 --name HG_FLAGSTAIR
    py tools/play.py studies/aerie-campaign/checks/play_s05.py

A New Game, a warp onto the path by the ledge's door (entrance 2, just east of the zone), then a walk west into
the zone. Before it Steiner must be out of view; in the scene he must be standing in view at his mark; after it
he must be hidden on Freya's spot; and walking out of the zone and back in must start nothing (the scene is once).
Writes out/play_s05.json.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2] / "ff9mapkit"))
import _scene  # noqa: E402

ROOM = 31704
OUT = HERE / "out" / "play_s05.json"
MARK = (220, -1250)
STEINER = 5489                      # his model, as the harness reports it


def steiner(g):
    return next((o for o in _scene.actors(g) if o.get("model") == STEINER), None)


def run(g):
    report = {}
    g.newgame()
    g.no_encounters(True)
    g.send(f"warp {ROOM} 2 -1")
    g.wait_for(lambda s: s.field_id == ROOM, timeout=60.0, what="the Flag Stair")
    g.wait_frames(200)
    g.wait_control(timeout=30.0)
    s0 = steiner(g)
    report["before"] = {"steiner": s0, "dialog_open": g.state.dialog_open, "shot": str(g.shot("s05-before"))}
    g.check(s0 is not None and s0["flags"] == 14 and not g.state.dialog_open,
            "on arrival Steiner is out of view and no scene plays", f"{s0}")

    try:
        g.walk_to(300, -1500, tolerance=60.0, strict=False)
    except Exception as e:                                  # noqa: BLE001 -- the scene takes control mid-walk
        report["walk-note"] = repr(e)
    g.wait_for(lambda s: s.dialog_open and "off my feet" in s.text.replace("\n", " "), timeout=30.0,
               what="Steiner's line")
    g.wait_frames(60)
    s1, st = steiner(g), g.state
    report["line1"] = {"steiner": s1, "player": [st.player_x, st.player_z], "shot": str(g.shot("s05-01"))}
    g.check(s1 is not None and s1["flags"] == 5 and abs(s1["x"] - MARK[0]) < 30 and abs(s1["z"] - MARK[1]) < 30,
            "at his line Steiner stands in view at his mark", f"{s1}")
    _scene.page(g, "off my feet", "s05-01b", report)      # close it (the first press only finishes the typing)
    _scene.page(g, "Lean into it", "s05-02", report)
    g.wait_control(timeout=60.0)
    g.wait_frames(30)
    s2, st = steiner(g), g.state
    report["after"] = {"steiner": s2, "player": [st.player_x, st.player_z], "shot": str(g.shot("s05-after"))}
    g.check(s2 is not None and s2["flags"] == 14 and abs(s2["x"] - st.player_x) < 5 and abs(s2["z"] - st.player_z) < 5,
            "after the scene Steiner is hidden on Freya's own spot", f"{s2} / {st.player_x}, {st.player_z}")

    g.walk_to(820, -1500, tolerance=60.0, strict=False)     # out of the zone, east ...
    g.walk_to(560, -1500, tolerance=60.0, strict=False)     # ... and back in
    g.wait_frames(60)
    st = g.state
    report["again"] = {"at": [st.player_x, st.player_z], "dialog_open": st.dialog_open, "shot": str(g.shot("s05-again"))}
    g.check(not st.dialog_open and bool(st.control), "walking out of the zone and back in starts nothing", f"{report['again']}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")

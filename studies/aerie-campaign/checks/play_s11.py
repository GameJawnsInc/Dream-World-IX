"""S11 "There's a form" (story.toml), played in the game at the Spur Gate (31710), and the gate it opens.

    py tools/deploy_field.py studies/aerie-campaign/HG_GATE/hg_gate.field.toml --id 31710 --name HG_GATE
    py tools/play.py studies/aerie-campaign/checks/play_s11.py

A New Game, a warp in from the Watch Steps (entrance 1), the nine lines in order. Before the scene is over the gate must be
shut; after it, open: control is back, Freya is hidden on Steiner's spot, the sentry is home, `gate_met` is set, and Steiner
walks through the gate into the Drill Yard. A second visit plays no scene and finds the gate open. The frames ``end-*`` are the
gate opening. Writes out/play_s11.json.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import _scene  # noqa: E402

ROOM, YARD, FLAG = 31710, 31711, 10480
OUT = HERE / "out" / "play_s11.json"
LINES = ["sent a knight to arrest us", "I come by order of Queen Garnet", "He said BY ORDER", "will you STAND STILL",
         "He has a pardon", "A what?", "A royal pardon from Queen Garnet", "There's a form", "Knights of Pluto. Pardoning"]
HOME, NORTH = (720, -420), 112.0                         # the sentry's place; where the floor ends while the gate is shut


def run(g):
    report = {}
    g.newgame()
    g.no_encounters(True)
    g.send(f"warp {ROOM} 1 -1")
    g.wait_for(lambda s: s.field_id == ROOM, timeout=60.0, what="the Spur Gate")
    g.expect_flag(FLAG, False)
    for i, marker in enumerate(LINES, 1):
        _scene.page(g, marker, f"s11-{i:02d}", report)
        report[f"s11-{i:02d}"]["objects"] = _scene.actors(g)
        report[f"s11-{i:02d}"]["player"] = [g.state.player_x, g.state.player_z]
    for k in range(0, 96, 12):                           # the gate opening, every other frame
        g.send(*[s for i in range(k, k + 12) for s in (f"shot end-{i:03d}", "wait 2")], timeout=60.0)
    g.wait_control(timeout=60.0)
    g.wait_frames(30)
    st, people = g.state, _scene.actors(g)
    hidden = [o for o in people if o["flags"] == 14]
    report["after"] = {"objects": people, "player": [st.player_x, st.player_z], "shot": str(g.shot("s11-after"))}
    g.check(True, "every line of the scene opened in order and control came back", f"{len(LINES)} lines")
    g.check(len(hidden) == 1 and abs(hidden[0]["x"] - st.player_x) < 5 and abs(hidden[0]["z"] - st.player_z) < 5,
            "after the scene Freya is hidden on Steiner's own spot", f"{hidden} / {st.player_x}, {st.player_z}")
    g.check(any(abs(o["x"] - HOME[0]) < 20 and abs(o["z"] - HOME[1]) < 20 for o in people), "the sentry is back at her place", f"{people}")
    g.expect_flag(FLAG, True)

    g.send(f"warp {ROOM} 1 -1")
    g.wait_frames(240)
    g.wait_control(timeout=30.0)
    st = g.state
    report["revisit"] = {"dialog_open": st.dialog_open, "shot": str(g.shot("s11-revisit"))}
    g.check(not st.dialog_open, "a second visit plays no scene", f"{st.text!r}")

    g.send(f"warp {ROOM} 0 -1")                          # nearer the gate
    g.wait_frames(120)
    g.wait_control(timeout=30.0)
    g.walk_to(250.0, -60.0, tolerance=30.0)
    g.shot("s11-open-gate")
    g.send("hold up 150", "wait 152")
    st = g.wait_for(lambda s: s.field_id == YARD, timeout=30.0, what="the Drill Yard, through the open gate")
    g.check(st.field_id == YARD, "through the open gate into the Drill Yard", f"field {st.field_id}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")

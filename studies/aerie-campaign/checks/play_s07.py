"""S07 "Grease on the wheel" (story.toml), played in the game on the Offering Shrine's lower shelf (31706).

    py tools/deploy_field.py studies/aerie-campaign/HG_SHRINE/hg_shrine.field.toml --id 31706 --name HG_SHRINE
    py tools/play.py studies/aerie-campaign/checks/play_s07.py

A New Game, `shrine_seen` set (S06 has played), a warp in from the Long Ledge (entrance 1), then the party's own way: over
the saddle, down the flight and on toward the tunnel, until the scene takes control. Before it Steiner must be out of view;
at his first line he must stand at his mark, and at her first line she at hers; after the six lines control is back, he is
hidden on her spot and `cable_found` is set. Then the wheel's look-at text, and a second walk over the shelf that must start
nothing. Writes out/play_s07.json.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "blockout"))
sys.path.insert(0, str(HERE.parents[2] / "ff9mapkit"))
sys.path.insert(0, str(HERE))
import _scene  # noqa: E402
import walk_room as W  # noqa: E402

ROOM, SEEN, FOUND = 31706, 10448, 10546
OUT = HERE / "out" / "play_s07.json"
LINES = ["a pulley up under that rock", "This grease is fresh", "the grain comes over from the spur", "they want something for it",
         "ride across and ask them", "pulled from the far side"]
STEINER = 5489                      # his model, as the harness reports it
HIS, HERS = (-89, -1479), (151, -1693)
FOOT, MOUTH, WHEEL = (-370, -2120), (-303, -1560), (42, -1576)       # the flight's foot, the tunnel's mouth, the look-at's middle


def steiner(g):
    return next((o for o in _scene.actors(g) if o.get("model") == STEINER), None)


def near(at, spot, within=30):
    return at is not None and abs(at[0] - spot[0]) < within and abs(at[1] - spot[1]) < within


def run(g):
    report = {}
    room = W.RM.Room("shrine")
    g.newgame()
    g.no_encounters(True)
    g.flag(SEEN, True)
    g.warp(ROOM, entrance=1)
    g.wait_control(timeout=30.0)
    walk = dict(smooth=True, unstick=True, basis="prior", prior=W.prior_of(g, room), walkmesh=W.walkmesh_of(g, room))
    s0 = steiner(g)
    report["before"] = {"steiner": s0, "shot": str(g.shot("s07-before"))}
    g.expect_flag(FOUND, False)
    g.check(s0 is not None and s0["flags"] == 14 and not g.state.dialog_open,
            "on arrival Steiner is out of view and no scene plays", f"{s0}")

    g.route_to(*FOOT, timeout=60.0, **walk)                  # down the flight
    report["foot"] = {"player": [g.state.player_x, g.state.player_z], "shot": str(g.shot("s07-foot"))}
    g.check(not g.state.dialog_open and near((g.state.player_x, g.state.player_z), FOOT, 130),
            "she comes down the flight and nothing has started yet", f"{report['foot']['player']}")
    met = g.route_to(*MOUTH, timeout=30.0, handoff=True, **walk)      # on toward the tunnel: the scene takes over on the way
    report["met"] = {"lost": met.get("lost")}
    g.wait_for(lambda s: s.dialog_open and LINES[0] in s.text.replace("\n", " "), timeout=30.0, what="Steiner's first line")
    s1 = steiner(g)
    g.check(s1 is not None and s1["flags"] == 5 and near((s1["x"], s1["z"]), HIS), "at his first line Steiner stands at the wheel", f"{s1}")
    for i, marker in enumerate(LINES, 1):
        g.wait_for(lambda s: s.dialog_open and marker in s.text.replace("\n", " "), timeout=60.0, what=f"the {marker!r} window")
        report[f"s07-{i:02d}-at"] = {"steiner": steiner(g), "player": [g.state.player_x, g.state.player_z]}
        _scene.page(g, marker, f"s07-{i:02d}", report)
    g.check(near(report["s07-02-at"]["player"], HERS), "at her first line Freya is beside him at the edge", f"{report['s07-02-at']}")
    g.wait_control(timeout=60.0)
    g.wait_frames(30)
    s2, st = steiner(g), g.state
    report["after"] = {"steiner": s2, "player": [st.player_x, st.player_z], "shot": str(g.shot("s07-after"))}
    g.check(True, "every line of the scene opened in order and control came back", f"{len(LINES)} lines")
    g.check(s2 is not None and s2["flags"] == 14 and abs(s2["x"] - st.player_x) < 5 and abs(s2["z"] - st.player_z) < 5,
            "after the scene Steiner is hidden on Freya's own spot", f"{s2} / {st.player_x}, {st.player_z}")
    g.expect_flag(FOUND, True)

    g.route_to(*WHEEL, timeout=30.0, **walk)
    opened = g.interact()
    says = " ".join(g.advance()) if opened is not None else ""
    report["look-at"] = {"text": says, "shot": str(g.shot("s07-look-at"))}
    g.check("black with fresh grease" in " ".join(says.split()), "the wheel's look-at says what the scene has shown", f"{says!r}")

    g.warp(ROOM, entrance=2)                                 # back out of the Windpipe
    g.wait_control(timeout=30.0)
    g.route_to(*FOOT, timeout=30.0, **walk)                  # over the whole zone, to the foot of the flight
    st = g.state
    report["again"] = {"at": [st.player_x, st.player_z], "dialog_open": st.dialog_open, "shot": str(g.shot("s07-again"))}
    g.check(not st.dialog_open and near((st.player_x, st.player_z), FOOT, 130), "a second walk over the shelf starts nothing", f"{report['again']}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")

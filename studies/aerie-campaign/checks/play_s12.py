"""S12 "Sir Konrad" (story.toml), played in the game in the Drill Yard (31711).

    py tools/deploy_field.py studies/aerie-campaign/HG_YARD/hg_yard.field.toml --id 31711 --name HG_YARD
    py tools/play.py studies/aerie-campaign/checks/play_s12.py

A New Game, a warp in from the Spur Gate (entrance 1), the fourteen lines in order. Freya must be out of view until she steps
out of Steiner; at Steiner's first line Konrad still sits by his bench, at his own first line he stands before Steiner, and at
her first line she is on Steiner's other side. After the last line control is back, everybody is home, Freya is hidden on
Steiner's own spot and `konrad_met` is set. Then the roster's new line and Konrad's, and a second visit that plays nothing.
The frames ``view-*`` are the view going over to Konrad and back, ``rise-*`` Konrad getting up and ``home-*`` everybody going
home: look at them, for no clip of this scene had been seen before. Writes out/play_s12.json.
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

ROOM, MET = 31711, 10558
OUT = HERE / "out" / "play_s12.json"
LINES = ["Hold. HOLD. Visitors", "formerly of the Knights of Pluto", "You grew into the armor", "personal relationship with this man",
         "since I was just a squire", "just as loyal to Alexandria", "doubted ever encountering me here", "A short while ago I might have",
         "faced our own doubts with Brahne", "They ordered us to march on Cleyra", "our orders were unforgivable",
         "Enough reflecting on the past", "bears a royal pardon", "She'll know why you've come"]
KONRAD, FREYA = 5488, 192                                # their models, as the harness reports them
MARK, HIS, HERS = (0, -1480), (-360, -1400), (310, -1400)
HOME = {"Konrad": (-150, -350), "the Corporal": (650, -500), "the first at drill": (1180, -760), "the second": (980, -240)}
ROSTER, BENCH = (-823, -860), (-150, -535)               # inside the look-at's zone; before Konrad, near enough to talk


def one(g, model):
    return next((o for o in _scene.actors(g) if o.get("model") == model), None)


def near(at, spot, within=30):
    return at is not None and abs(at[0] - spot[0]) < within and abs(at[1] - spot[1]) < within


def at(o):
    return None if o is None else (o["x"], o["z"])


def film(g, tag, shots, every=4):
    """``shots`` frames of the screen, ``every`` game frames apart, while the scene goes on by itself."""
    g.send(*[s for i in range(shots) for s in (f"shot {tag}-{i:02d}", f"wait {every}")], timeout=60.0)


def run(g):
    report = {}
    room = W.RM.Room("yard")
    g.newgame()
    g.no_encounters(True)
    g.send(f"warp {ROOM} 1 -1")
    g.wait_for(lambda s: s.field_id == ROOM, timeout=60.0, what="the Drill Yard")
    g.expect_flag(MET, False)
    for i, marker in enumerate(LINES, 1):
        tag = f"s12-{i:02d}"
        g.wait_for(lambda s: s.dialog_open and marker in s.text.replace("\n", " "), timeout=60.0, what=f"the {marker!r} window")
        report[tag + "-at"] = {"konrad": one(g, KONRAD), "freya": one(g, FREYA), "player": [g.state.player_x, g.state.player_z]}
        _scene.page(g, marker, tag, report)
        if i in (1, 2, len(LINES)):
            film(g, {1: "view", 2: "rise"}.get(i, "home"), 24)
    first, named, came, she = (report[f"s12-{i:02d}-at"] for i in (1, 2, 3, 4))
    g.check(near(first["player"], MARK), "Steiner stops before the drill square", f"{first['player']}")
    g.check(all(r["freya"] is not None and r["freya"]["flags"] == 14 for r in (first, named, came)),
            "Freya is out of view until she steps out", f"{first['freya']}")
    g.check(near(at(named["konrad"]), HOME["Konrad"]), "Konrad is by his bench as Steiner names him", f"{named['konrad']}")
    g.check(near(at(came["konrad"]), HIS), "at his first line Konrad stands before Steiner", f"{came['konrad']}")
    g.check(she["freya"] is not None and she["freya"]["flags"] == 5 and near(at(she["freya"]), HERS),
            "at her first line Freya is on Steiner's other side", f"{she['freya']}")

    g.wait_control(timeout=60.0)
    g.wait_frames(30)
    st, people = g.state, _scene.actors(g)
    freya = one(g, FREYA)
    report["after"] = {"objects": people, "player": [st.player_x, st.player_z], "shot": str(g.shot("s12-after"))}
    g.check(True, "every line of the scene opened in order and control came back", f"{len(LINES)} lines")
    g.check(freya is not None and freya["flags"] == 14 and abs(freya["x"] - st.player_x) < 5 and abs(freya["z"] - st.player_z) < 5,
            "after the scene Freya is hidden on Steiner's own spot", f"{freya} / {st.player_x}, {st.player_z}")
    for who, spot in HOME.items():
        g.check(any(near(at(o), spot, 20) for o in people if o["flags"] != 14), f"{who} is back in place", f"{people}")
    g.expect_flag(MET, True)

    walk = dict(smooth=True, unstick=True, basis="prior", prior=W.prior_of(g, room), walkmesh=W.walkmesh_of(g, room))
    for name, spot, says in (("roster", ROSTER, "Burmecia. North gate."), ("konrad", BENCH, "in the cabin at the stern")):
        g.route_to(*spot, timeout=60.0, tolerance=20.0, **walk)
        g.turn_in_place("north", 20)
        g.wait_frames(20)
        opened = g.interact()
        text = " ".join(g.advance()) if opened is not None else ""
        report[name] = {"text": text, "shot": str(g.shot(f"s12-{name}"))}
        g.check(says in " ".join(text.split()), f"{name}: the line it has after the scene", f"{text!r}")

    g.warp(ROOM, entrance=1)
    g.wait_frames(240)
    g.wait_control(timeout=30.0)
    st = g.state
    report["revisit"] = {"dialog_open": st.dialog_open, "konrad": one(g, KONRAD), "shot": str(g.shot("s12-revisit"))}
    g.check(not st.dialog_open and near(at(one(g, KONRAD)), HOME["Konrad"]), "a second visit plays no scene", f"{report['revisit']}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")

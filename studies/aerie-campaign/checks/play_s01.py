"""S01 "Up out of the Mist" (story.toml), played in the game in the Lift Landing (31700).

    py tools/deploy_field.py studies/aerie-campaign/HG_LIFT/hg_lift.field.toml --id 31700 --name HG_LIFT
    py tools/play.py studies/aerie-campaign/checks/play_s01.py

A New Game, a warp to the room, then every line of the scene in order: each window is waited for by a few of
its own words, a frame is taken, and it is closed. After the last line the player must get control back, Steiner
must be hidden, and a second visit must play no scene (the `arrived` flag). Writes out/play_s01.json.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "ff9mapkit"))          # THIS worktree's kit, not an installed one

ROOM = 31700
OUT = HERE / "out" / "play_s01.json"

LINES = [
    "there we go", "get many v", "Halt! That armor", "Knights of Pluto", "Garnet Til Alexandros", "after what you lot",
    "He is with me", "Dragon Knights of Burmecia", "Lady Freya", "Forgive me", "rumors were true",
    "oversaw this exodus", "Up the stair", "fled to Cleyra", "small group", "Alexandrian scourge", "values of Alexandria",
    "blinded by my duty", "means you no harm",
]


def page(g, marker, tag, report, timeout=90.0):
    g.wait_for(lambda s: s.dialog_open and marker in s.text.replace("\n", " "), timeout=timeout,
               what=f"the {marker!r} window")
    g.wait_frames(90)                                   # the page types in after it opens
    st = g.state
    report[tag] = {"text": st.text, "shot": str(g.shot(tag))}
    for _ in range(6):
        g.press("confirm")
        g.wait_frames(20)
        s = g.state
        if not (s.dialog_open and marker in s.text.replace("\n", " ")):
            break


def run(g):
    report = {}
    g.newgame()
    g.no_encounters(True)
    g.send(f"warp {ROOM} 0 -1")
    g.wait_for(lambda s: s.field_id == ROOM, timeout=60.0, what=f"field {ROOM} to load")
    for i, marker in enumerate(LINES, 1):
        page(g, marker, f"s01-{i:02d}", report)
    g.wait_control(timeout=60.0)
    g.wait_frames(30)
    st = g.state
    objs = [o for o in (st.objects or []) if o.get("flags") is not None]
    hidden = [o for o in objs if o.get("flags") == 14]
    report["after"] = {"objects": objs, "player": [st.player_x, st.player_z], "shot": str(g.shot("s01-after"))}
    g.check(True, "every line of the scene opened in order and control came back", f"{len(LINES)} lines")
    g.check(len(hidden) == 1, "after the scene exactly one actor is hidden (Steiner)", f"{objs}")

    g.send(f"warp {ROOM} 0 -1")
    g.wait_frames(240)
    g.wait_control(timeout=30.0)
    st = g.state
    objs2 = [o for o in (st.objects or []) if o.get("flags") is not None]
    report["revisit"] = {"dialog_open": st.dialog_open, "objects": objs2, "shot": str(g.shot("s01-revisit"))}
    g.check(not st.dialog_open, "a second visit plays no scene", f"{st.text!r}")
    g.check(len(objs2) == 2, "on a second visit Steiner is not in the room (Pell and the Sentry only)", f"{objs2}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")

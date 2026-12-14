"""S10 "Cut from this side" (story.toml), played in the game on the Watch Steps (31709).

    py tools/deploy_field.py studies/aerie-campaign/HG_WATCH/hg_watch.field.toml --id 31709 --name HG_WATCH
    py tools/play.py studies/aerie-campaign/checks/play_s10.py

A New Game, a warp in from the Roost (entrance 1), the six lines in order. At her first line Freya must stand in
view at the anchor post; after the last, control is back with Freya hidden on Steiner's spot, and a second visit
plays no scene (`lead_steiner`). Writes out/play_s10.json.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2] / "ff9mapkit"))
import _scene  # noqa: E402

ROOM = 31709
OUT = HERE / "out" / "play_s10.json"
LINES = ["axe marks", "cut from here", "Not by Corvin", "nobody could cross", "I'll go first", "Lead on, Captain"]
POST = (-400, -860)


def freya(g):
    """The one actor that is not the sentry: found by where she is (the post, or the player's spot)."""
    st = g.state
    for o in _scene.actors(g):
        if (abs(o["x"] - POST[0]) < 30 and abs(o["z"] - POST[1]) < 30) or \
                (o["flags"] == 14 and abs(o["x"] - st.player_x) < 5 and abs(o["z"] - st.player_z) < 5):
            return o
    return None


def run(g):
    report = {}
    g.newgame()
    g.no_encounters(True)
    g.send(f"warp {ROOM} 1 -1")
    g.wait_for(lambda s: s.field_id == ROOM, timeout=60.0, what="the Watch Steps")
    g.wait_for(lambda s: s.dialog_open and "axe marks" in s.text, timeout=90.0, what="Freya's first line")
    g.wait_frames(60)
    f1, st = freya(g), g.state
    report["line1"] = {"freya": f1, "player": [st.player_x, st.player_z], "objects": _scene.actors(g),
                       "shot": str(g.shot("s10-line1"))}
    g.check(f1 is not None and f1["flags"] == 5, "at her first line Freya stands in view at the anchor post", f"{f1}")
    for i, marker in enumerate(LINES, 1):
        _scene.page(g, marker, f"s10-{i:02d}", report)
    g.wait_control(timeout=60.0)
    g.wait_frames(30)
    f2, st = freya(g), g.state
    report["after"] = {"freya": f2, "player": [st.player_x, st.player_z], "shot": str(g.shot("s10-after"))}
    g.check(True, "every line of the scene opened in order and control came back", f"{len(LINES)} lines")
    g.check(f2 is not None and f2["flags"] == 14, "after the scene Freya is hidden on Steiner's own spot",
            f"{f2} / {st.player_x}, {st.player_z}")

    g.send(f"warp {ROOM} 1 -1")
    g.wait_frames(240)
    g.wait_control(timeout=30.0)
    st = g.state
    hidden = [o for o in _scene.actors(g) if o["flags"] == 14]
    report["revisit"] = {"dialog_open": st.dialog_open, "hidden": hidden, "shot": str(g.shot("s10-revisit"))}
    g.check(not st.dialog_open and len(hidden) == 1, "a second visit plays no scene and Freya stays out of view",
            f"{st.text!r} {hidden}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")

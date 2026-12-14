"""S04 "In the drip" (story.toml), played in the game in the Rain Hall (31702).

    py tools/deploy_field.py studies/aerie-campaign/HG_BELLLOFT/hg_bellloft.field.toml --id 31703 --name HG_BELLLOFT
    py tools/deploy_field.py studies/aerie-campaign/HG_RAINHALL/hg_rainhall.field.toml --id 31702 --name HG_RAINHALL
    py tools/play.py studies/aerie-campaign/checks/play_s04.py

A New Game. First the Rain Hall BEFORE the Bell Loft's scene: no scene, no Steiner. Then the Bell Loft's scene
(S03, which makes this one ready), then the Rain Hall again: every line in order, control back, Steiner hidden on
Freya's spot; and a third visit plays no scene. Writes out/play_s04.json.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2] / "ff9mapkit"))
import _scene  # noqa: E402
import play_s03  # noqa: E402

ROOM, LOFT = 31702, 31703
OUT = HERE / "out" / "play_s04.json"
LINES = [
    "room in the drip", "About our home", "never ceased", "afraid to go and see", "mustn't let fear",
    "Lady Freya...", "a foreign matter", "I know.", "deliver your pardon", "deserters residing", "granddaughter's puddle",
    "beg your pardon",
]


def quiet_visit(g, tag, report):
    g.send(f"warp {ROOM} 1 -1")
    g.wait_for(lambda s: s.field_id == ROOM, timeout=60.0, what="the Rain Hall")
    g.wait_frames(240)
    g.wait_control(timeout=30.0)
    st = g.state
    objs = _scene.actors(g)
    report[tag] = {"dialog_open": st.dialog_open, "objects": objs, "shot": str(g.shot(tag))}
    return st, objs


def run(g):
    report = {}
    g.newgame()
    g.no_encounters(True)
    st, before = quiet_visit(g, "s04-before", report)
    g.check(not st.dialog_open, "before the Bell Loft's scene the Rain Hall plays no scene", f"{st.text!r}")

    _scene.play(g, LOFT, 1, play_s03.LINES, "s04-loft", report)
    tail = _scene.play(g, ROOM, 1, LINES, "s04", report)
    objs = _scene.actors(g)
    st = g.state
    hidden = [o for o in objs if o.get("flags") == 14 and abs(o["x"] - st.player_x) < 5 and abs(o["z"] - st.player_z) < 5]
    report["after"] = {"tail_s": tail, "objects": objs, "player": [st.player_x, st.player_z],
                       "shot": str(g.shot("s04-after"))}
    g.check(True, "every line of the scene opened in order and control came back", f"{len(LINES)} lines, {tail}s")
    g.check(len(objs) == len(before) + 1, "Steiner is in the room only for the scene", f"{len(before)} before, {len(objs)} in it")
    g.check(len(hidden) == 1, "after the scene Steiner is hidden on Freya's own spot", f"{hidden} of {objs}")

    st, after = quiet_visit(g, "s04-revisit", report)
    g.check(not st.dialog_open, "a later visit plays no scene", f"{st.text!r}")
    g.check(len(after) == len(before), "and Steiner is not in the room", f"{after}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")

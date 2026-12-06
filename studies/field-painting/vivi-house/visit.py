"""Put the player below Vivi's door, photograph it, and hand the game over still ARMED.

    py tools/play.py studies/field-painting/vivi-house/visit.py

Deploy both fields first (31520 the outside, 31521 the room). The run launches the game, starts a new game,
warps to the outside field's entrance 1 (the spot on the path just below the door, a few steps from Vivi),
takes a frame, and then WAITS until the game is closed by hand.

Why it waits instead of using ``--keep-open``: that option disarms the harness and leaves the game up, and
the disarm hands the save paths back to the player's real containers. The game here is a throwaway New Game;
the next ordinary field entry would autosave it over the real autosave. Staying armed keeps every save in the
harness sandbox for as long as the game is open. Injected and real input are OR-ed, so the game plays by hand.
"""
import json
import time
from pathlib import Path

FIELD = 31520
ENTRANCE = 1                    # the arrival below the door; None = the spawn at the foot of the path
MARK = Path(__file__).resolve().parent / "out" / "harness_visit.json"


def run(g, field=FIELD, entrance=ENTRANCE):
    MARK.parent.mkdir(exist_ok=True)
    MARK.unlink(missing_ok=True)
    g.newgame()
    st = g.warp(field, entrance=entrance)
    g.check(st.field_id == field, "arrived at Vivi's house", f"field {st.field_id}")
    g.wait_frames(120)                       # the entry fade and the camera's settle
    shots = [str(g.shot("vivi-house-arrival"))]
    st = g.state
    g.wait_control(timeout=60.0)
    st = g.state
    g.check(bool(st.control), "the player has control on the path", f"at ({st.player_x}, {st.player_z})")
    raw = getattr(st, "raw", None) or {}
    MARK.write_text(json.dumps({"field": st.field_id, "player": [st.player_x, st.player_z], "shots": shots,
                                "save_sandboxed": raw.get("save_sandboxed"), "save_path": raw.get("save_path")},
                               indent=1), encoding="utf-8")
    g._log("the game is yours: saves stay in the harness sandbox while it is open. Close the game to end the run.")
    while g.proc is not None and g.proc.poll() is None:
        time.sleep(1.0)

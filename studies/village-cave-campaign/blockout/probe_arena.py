"""Photograph the Root Warden's arena in the real game: the boss battle on its own map, BBG_B316.

    py tools/play.py studies/village-cave-campaign/blockout/probe_arena.py

New Game, warp into the Root Chamber (31610), walk north into the chamber: the [behavior] band starts
battle 31611 HM_WARDEN. Then a frame every second through the opening camera sweep and after it settles
(out/arena_frames.json lists them). The party cannot win this stand-in fight; the harness closes the game.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rooms as RM  # noqa: E402

LAIR, SCENE = 31610, 31611
OUT = RM.OUT / "arena_frames.json"


def run(g):
    rep = {"frames": []}
    g.newgame()
    g.no_encounters(True)
    g.warp(LAIR, entrance=1)
    g.wait_frames(60)
    try:
        g.wait_control(timeout=10.0)
    except Exception:                                    # noqa: BLE001
        pass
    epoch = g.state.battle_epoch
    try:
        g.walk_to(0, -160, tolerance=90.0, max_bursts=30)
    except Exception as err:                             # noqa: BLE001 -- the war cry takes control
        g._log(f"walk ended: {err!r}")
    st = g.wait_battle(timeout=45.0, after_epoch=epoch)
    units = [{k: u.get(k) for k in ("name", "player", "hp")} for u in (st.units() or [])]
    rep["units"] = units
    g.check(any(u["name"] == "Gizamaluke" for u in units), "the boss battle is up", repr(units))
    for i in range(14):                                  # ~14 s: the swirl, the opening sweep, the settle
        g.wait_frames(60)
        rep["frames"].append(str(g.shot(f"arena-{i:02d}")))
    OUT.write_text(json.dumps(rep, indent=1), encoding="utf-8")

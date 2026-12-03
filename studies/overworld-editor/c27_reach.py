"""Rung C27's way to the world map, stock fields only, so no world reset can take it (bench 6603 went with 2026-11-08's).

Run as ``py tools/play.py studies/overworld-editor/c27_reach.py --keep-open``: New Game -> field 750 (Burmecia's
entrance) at scenario 4000, where its regions are armed -> walk into its world-exit region (entry 21) -> the world map
(state 9000 at this scenario) -> encounters off. The route and its numbers are terrain round 3's
(``studies/terrain-malleability/ingame/r3_session.py``: EXIT21, DOOR20, EXIT_GOAL from the stock walkmesh; 750's spawn
sits ~56u from the exit, so the calibration is seeded from the field's own camera twist). The session ends DISARMED
with the game on the world map, so tools/world_reload.py and tools/world_teleport.py attach to it as the World tab's
jobs do.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
from harness import HarnessError                                       # noqa: E402

BURMECIA, SCEN = 750, 4000
EXIT21 = [[882, -1228], [-597, -1102], [-523, -175], [466, -322]]     # entry 21 SetRegion (the world exit)
DOOR20 = [[-312, 4000], [-12, 4000], [200, 1747], [-220, 1747]]       # entry 20 SetRegion (-> field 751)
EXIT_GOAL = (-105.0, -688.0)                                         # pathfind.region_goal(stock walkmesh, EXIT21)


def run(g):
    g.newgame()
    g.warp(BURMECIA, scenario=SCEN)
    g.wait_frames(45)
    prior = g.key_prior(BURMECIA)
    for attempt in range(3):
        try:
            g.calibrate_axes(hazards=[EXIT21, DOOR20], recalibrate=attempt > 0, prior=prior)
            break
        except HarnessError:
            if attempt == 2:
                raise
            g.warp(BURMECIA, scenario=SCEN)
            g.wait_frames(90)
    g.walk_to(*EXIT_GOAL, strict=False, halt_on_transition=True)
    g.wait_world(timeout=90)
    g.no_encounters()
    st = g.world_settle()
    g.check(st.on_world, "on the world map", f"world {st.world_id} at {st.world_x}, {st.world_z}")
    g.check(st.world_ticks is not None and st.world_ticks >= 0, "the engine publishes world.ticks (world_reload's proof)",
            str(st.world_ticks))
    g.shot("c27-arrival")
    (g.run_dir / "c27_reach.json").write_text(json.dumps({"world": st.world_id, "scenario": st.scenario,
                                                          "at": (st.world_x, st.world_y, st.world_z)},
                                                         default=str, indent=1), encoding="utf-8")

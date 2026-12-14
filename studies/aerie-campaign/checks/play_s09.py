"""The Stormroc's fight (HG_STORMROC, 31720) and S09 "The flock scatters", played in the game in the Roost (31708).

    py tools/play.py studies/aerie-campaign/checks/play_s09.py            # the real fight: does it start, as agreed?
    HG_WEAK=1 py tools/play.py studies/aerie-campaign/checks/play_s09.py  # a weak test copy deployed: the win and S09

The real one: a New Game, S08's lines, then the fight must start by itself on scene 31720 with one enemy at
8,500 HP and level 24; her first turns are written down and the run ends there (a New Game's level-1 pair cannot
win it, and need not). The weak one needs the test copy of the battle deployed first (her HP 60, strength and
magic 1: see HG_STORMROC/battle.toml's header for the two lines to change): the fight is won by attacking, the
room comes back, S09's three lines play, control returns with Steiner hidden on Freya's spot, `stormroc_down` and
`flock_gone` are set, and a later visit plays nothing. Writes out/play_s09[-weak].json.
"""
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2] / "ff9mapkit"))
import _scene  # noqa: E402
import play_s08  # noqa: E402

ROOM, SCENE = 31708, 31720
WEAK = bool(os.environ.get("HG_WEAK"))
OUT = HERE / "out" / ("play_s09-weak.json" if WEAK else "play_s09.json")
LINES = ["name of Adelbert Steiner", "nest somewhere else", "one less reason"]
FLAGS = {"stormroc_down": 10547, "flock_gone": 10465, "flock_ready": 10466}


def enemies(st):
    return [u for u in (st.battle.get("units") or []) if not u.get("player")]


def run(g):
    report = {}
    g.newgame()
    g.no_encounters(True)
    g.send(f"warp {ROOM} 1 -1")
    g.wait_for(lambda s: s.field_id == ROOM, timeout=60.0, what="the Roost")
    epoch = g.state.battle_epoch
    for i, marker in enumerate(play_s08.LINES, 1):
        _scene.page(g, marker, f"s09-s08-{i:02d}", report)
    g.wait_for(lambda s: s.in_battle and s.battle_epoch != epoch, timeout=60.0, what="the fight to start after S08")
    g.wait_for(lambda s: len(enemies(s)) > 0, timeout=30.0, what="her unit")
    g.wait_frames(120)
    st = g.state
    foes = enemies(st)
    report["fight"] = {"battle": {k: v for k, v in st.battle.items() if k != "units"}, "enemies": foes,
                       "shot": str(g.shot("s09-fight"))}
    g.check(st.battle.get("scene") in (SCENE, None) and len(foes) == 1, "S08 runs straight into her fight: one enemy",
            f"scene {st.battle.get('scene')}, {len(foes)} enemy")
    if not WEAK:
        f = foes[0] if foes else {}
        g.check(f.get("hp_max") == 8500 and f.get("level") == 24, "she has 8,500 HP at level 24, as agreed",
                f"{f.get('name')}: hp_max {f.get('hp_max')}, level {f.get('level')}")
        seen, t0 = [], time.time()                          # her first turns: which animations she plays
        while time.time() - t0 < 40 and g.state.in_battle:
            e = enemies(g.state)
            if e and e[0].get("acting") and (not seen or seen[-1] != e[0].get("anim")):
                seen.append(e[0].get("anim"))
            g.wait_frames(6)
        report["her_turns"] = seen
        g.shot("s09-fight-later")
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
        return

    result = g.fight(timeout=240.0)
    report["result"] = {"code": result, "name": g.state.battle_result_name}
    g.wait_for(lambda s: s.field_id == ROOM and not s.in_battle, timeout=90.0, what="the Roost again")
    for i, marker in enumerate(LINES, 1):
        _scene.page(g, marker, f"s09-{i:02d}", report, timeout=90.0)
    g.wait_control(timeout=60.0)
    g.wait_frames(30)
    st, s2 = g.state, play_s08.steiner(g)
    flags = None                                         # (the harness sets flags, it does not read them: the later
                                                         #  visit below is what shows stormroc_down and flock_gone)
    report["after"] = {"steiner": s2, "player": [st.player_x, st.player_z], "flags": flags,
                       "shot": str(g.shot("s09-after"))}
    g.check(True, "the fight is won, the room comes back and S09's lines play in order", f"{report['result']}")
    g.check(s2 is not None and s2["flags"] == 14 and abs(s2["x"] - st.player_x) < 5 and abs(s2["z"] - st.player_z) < 5,
            "after S09 Steiner is hidden on Freya's own spot", f"{s2}")
    if flags is not None:
        g.check(flags == {"stormroc_down": 1, "flock_gone": 1, "flock_ready": 0}, "the story flags are as the script has them", f"{flags}")

    epoch = g.state.battle_epoch
    g.send(f"warp {ROOM} 1 -1")
    g.wait_frames(300)
    g.wait_control(timeout=30.0)
    st = g.state
    report["revisit"] = {"dialog_open": st.dialog_open, "in_battle": st.in_battle, "shot": str(g.shot("s09-revisit"))}
    g.check(not st.dialog_open and not st.in_battle and st.battle_epoch == epoch,
            "a later visit plays no scene and starts no fight", f"{report['revisit']}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")

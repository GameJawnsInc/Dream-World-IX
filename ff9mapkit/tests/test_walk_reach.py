"""A cutscene walk's stall check, its planner and its stop short of a character all use each object's BUILT
reach (``crowding.reach``), not the player's twice: a walker is stopped closer than its reach PLUS the
object's (EventCollision.cs). Two Vivis jam under 112, Vivi and the player under 152 -- the old "192" was the
player's reach twice. And the player is never blocked by their own spawn.

Pure: a flat floor built in memory."""
from __future__ import annotations

import math

from ff9mapkit import build
from ff9mapkit.content import pathfind
from ff9mapkit.scene import bgi


def _floor():
    c = [(-1600, 0, 1200), (1600, 0, 1200), (1600, 0, -2000), (-1600, 0, -2000)]
    return bgi.BgiWalkmesh.from_bytes(bgi.build(c, [(0, 1, 2), (0, 2, 3)]).to_bytes())


def _proj(**npcs):
    raw = {"player": {"spawn": [0, -1500]},
           "npc": [{"name": n, "pos": list(p), **({"model": "GEO_NPC_F0_BAR"} if n == "bar" else {"preset": "vivi"})}
                   for n, p in npcs.items()]}
    return build.FieldProject(raw, ".")


def test_calibration_the_reaches_are_the_built_ones():
    p = _proj(w=(-1000, 0), v=(0, 0), bar=(1000, 0))
    assert [build._object_reach(p, n) for n in ("w", "v", "bar", "player", None, "nobody")] == [56, 56, 80, 96, 96, 96]


def test_a_target_is_inside_a_box_exactly_under_the_pairs_sum():
    p = _proj(w=(-1000, 0), v=(0, 0), bar=(1000, 0))
    for walker, other, at, need in (("w", "NPC 'v'", (0, 0), 112), ("w", "NPC 'bar'", (1000, 0), 136),
                                    ("w", "the player's spawn", (0, -1500), 152), ("player", "NPC 'v'", (0, 0), 152),
                                    ("player", "NPC 'bar'", (1000, 0), 176)):
        assert other in build._object_collisions(p, (at[0], at[1] + need - 1), walker), (walker, other)
        assert other not in build._object_collisions(p, (at[0], at[1] + need), walker), (walker, other)


def test_a_leg_passes_a_character_at_the_pairs_sum():
    p = _proj(w=(-1000, 0), v=(0, 0))
    assert build._segment_hits_object(p, (-600, 111), (600, 111), "w") == "NPC 'v'"
    assert build._segment_hits_object(p, (-600, 112), (600, 112), "w") is None
    assert build._segment_hits_object(p, (-600, 151), (600, 151), "player") == "NPC 'v'"


def test_the_player_is_never_blocked_by_their_own_spawn():
    """The spawn is where the player STARTS: a player walk out of it was flagged as passing through 'the
    player's spawn' -- every one of them -- and handed to the router as an obstacle round its own start."""
    p = _proj(w=(-1000, 0), v=(0, 0))
    assert build._segment_hits_object(p, (0, -1500), (300, -900), "player") is None
    assert build._object_collisions(p, (0, -1450), "player") == []
    assert build._segment_hits_object(p, (-300, -1500), (300, -1500), "w") == "the player's spawn"   # to others it is
    assert all((x, z) != (0, -1500) for x, z, _r in build._obstacle_points(p, "player"))
    p.raw["cutscene"] = [{"actors": ["player"], "steps": [{"walk": [300, -900]}]}]
    w = []
    build._validate_cutscene_movement(p, _floor(), w)
    assert w == [], w


def test_the_planner_keeps_each_disc_the_judges_sum():
    p = _proj(w=(-1000, 0), v=(0, 0), bar=(600, -600))
    assert build._obstacle_points(p, "w") == [(0, -1500, 152.0), (0, 0, 112.0), (600, -600, 136.0)]
    wps = pathfind.route(_floor(), (-500, 0), (500, 0), build._obstacle_points(p, "w"))
    legs = list(zip([(-500, 0)] + wps, wps))
    assert len(wps) > 1, "calibration: the straight line is blocked, so it routes"
    assert all(build._segment_hits_object(p, a, b, "w") is None for a, b in legs), "the judge passes the plan"


def test_a_walk_to_a_character_stops_at_the_pairs_sum_and_the_margin():
    p = _proj(w=(-1000, 0), v=(0, 0), bar=(1000, -800))
    for actor, target, at, stop in (("w", "@v", (0, 0), 56 + 56 + 40), ("w", "@player", (0, -1500), 56 + 96 + 40),
                                    ("w", "@bar", (1000, -800), 56 + 80 + 40)):
        out = build._resolve_move_steps([{"walk": target}], p, p.raw["npc"][0])
        tx, tz = out[0]["walk"]
        assert abs(math.hypot(tx - at[0], tz - at[1]) - stop) < 2, (target, out)
        assert out[0].get("follow"), "a walk to a live object still compiles as an engine follow"


def test_two_vivis_150_apart_no_longer_detour_and_100_still_does():
    """The compiled change: a straight walk 150 from a standing Vivi is clear (they need 112), so it stays a
    straight `walk`; under 192 it used to be rewritten into a detour `path`."""
    floor = _floor()
    for off, routed in ((150, False), (100, True)):
        p = _proj(w=(-600, off), v=(0, 0))
        out = build._autoroute_steps([{"walk": [600, off]}], p, floor, p.raw["npc"][0])
        assert ("path" in out[0]) is routed, (off, out)


# =========================================================================== solid props and chests stop a walker too
def _with_things(**npcs):
    p = _proj(**npcs)
    p.raw["chest"] = [{"item": "Potion", "pos": [0, -800]}]
    p.raw["prop"] = [{"name": "keg", "prop": "barrel", "pos": [800, -800]},
                     {"name": "rug", "prop": "barrel", "pos": [-800, -800], "collision": False},
                     {"name": "mug", "prop": "barrel", "pos": [-400, -800], "attach_to": "v"}]
    return p


def test_a_chest_and_a_solid_prop_block_at_the_pairs_sum():
    p = _with_things(w=(-1000, 0), v=(0, 0))
    chest, keg = 56 + 160, 56 + 56
    assert build._segment_hits_object(p, (-600, -800 + chest - 1), (600, -800 + chest - 1), "w") == "chest #0"
    assert build._segment_hits_object(p, (-600, -800 + chest), (600, -800 + chest), "w") is None
    assert "prop 'keg'" in build._object_collisions(p, (800, -800 + keg - 1), "w")
    assert "prop 'keg'" not in build._object_collisions(p, (800, -800 + keg), "w")
    assert "chest #0" in build._object_collisions(p, (0, -800 + 96 + 160 - 1), "player"), "the player's reach + the chest's"


def test_a_walk_through_prop_and_a_held_one_never_block():
    p = _with_things(w=(-1000, 0), v=(0, 0))
    labels = [lb for lb, _p, _r in build._walk_obstacles(p, "w")]
    assert "prop 'keg'" in labels and "chest #0" in labels, "calibration: the solid ones are in"
    assert "prop 'rug'" not in labels and "prop 'mug'" not in labels
    assert build._segment_hits_object(p, (-800, -1000), (-800, -600), "w") is None      # straight over the rug


def test_a_flag_gated_chest_still_blocks():
    """The flags a scene fires under are not known at build time: a gated row stays an obstacle, as a gated NPC is."""
    p = _with_things(w=(-1000, 0))
    p.raw["chest"][0]["requires_flag"] = 8720
    assert build._segment_hits_object(p, (-600, -800), (600, -800), "w") == "chest #0"


def test_the_planner_routes_round_a_chest_and_the_judge_agrees():
    p = _with_things(w=(-1000, -800))
    obs = build._obstacle_points(p, "w")
    assert (0, -800, 56.0 + 160) in obs
    wps = pathfind.route(_floor(), (-500, -800), (500, -800), obs)
    legs = list(zip([(-500, -800)] + wps, wps))
    assert len(wps) > 1 and all(build._segment_hits_object(p, a, b, "w") is None for a, b in legs)
    out = build._autoroute_steps([{"walk": [500, -800]}], p, _floor(), {"name": "w", "pos": [-500, -800]})
    assert "path" in out[0], "the compiled walk detours round the chest"


def test_a_walk_into_a_chest_is_warned():
    p = _with_things(w=(-1000, -800))
    p.raw["cutscene"] = [{"actors": ["w"], "steps": [{"walk": [0, -700]}]}]
    w = []
    build._validate_cutscene_movement(p, _floor(), w)
    assert any("inside chest #0's collision box" in m for m in w), w

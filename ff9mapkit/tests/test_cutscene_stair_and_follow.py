"""Two things Highgale's Cloister (31701) taught the cast scene, both seen in the game.

An unjoined edge: Corvin's first route crossed the side of a stair. There is floor on both sides of that edge (the
terrace and the flight), so "floor under every sample" passed it, and in the game he stopped against it. A walk leg
must cross from triangle to triangle over edges the two share (``pathfind._steps_linked``).

A following camera: ``{ camera = "<actor>", follow = true, with_prev = true }`` beside that actor's walk. The field
camera follows only the controlled character, so the build emits one timed LINEAR pan per leg of the walk.

Pure: floors built in memory."""
from __future__ import annotations

from ff9mapkit import build
from ff9mapkit.content import conductor
from ff9mapkit.eb import opcodes
from ff9mapkit.scene import bgi


def _proj():
    return build.FieldProject({"player": {"spawn": [0, -1500]},
                               "npc": [{"name": "w", "pos": [-1000, -1000], "preset": "vivi"}]}, ".")


def _mesh(joined: bool):
    """Two squares side by side along x = 0: sharing that edge's two corners, or each with its own."""
    if joined:
        v = [(-1600, 0, 1200), (0, 0, 1200), (0, 0, -2000), (-1600, 0, -2000), (1600, 0, 1200), (1600, 0, -2000)]
        t = [(0, 1, 2), (0, 2, 3), (1, 4, 5), (1, 5, 2)]
    else:
        v = [(-1600, 0, 1200), (0, 0, 1200), (0, 0, -2000), (-1600, 0, -2000),
             (0, 0, 1200), (1600, 0, 1200), (1600, 0, -2000), (0, 0, -2000)]
        t = [(0, 1, 2), (0, 2, 3), (4, 5, 6), (4, 6, 7)]
    return bgi.BgiWalkmesh.from_bytes(bgi.build(v, t).to_bytes())


def test_a_leg_over_an_edge_the_floor_does_not_join_is_warned_about():
    p = _proj()
    w = []
    build._check_walk_leg(p, _mesh(joined=True), 0, (-600, 0), (600, 0), "w", w)
    assert w == []
    build._check_walk_leg(p, _mesh(joined=False), 0, (-600, 0), (600, 0), "w", w)
    assert len(w) == 1 and "does not join" in w[0]
    w = []                                                   # a leg that stays on one side is fine on both
    build._check_walk_leg(p, _mesh(joined=False), 0, (-600, 0), (-100, 500), "w", w)
    assert w == []


def test_a_following_camera_is_one_linear_pan_per_leg_after_the_fork():
    chain = [(100, 200, 30), (300, 200, 45)]
    group = [(0, {"actor": "w", "path": [[0, 0], [10, 10]]}),
             (1, {"camera": "w", "follow": True, "with_prev": True, "_cam": (300, 200), "_cam_chain": chain})]
    body = conductor._emit_parallel_group(group, {"w": 5}, {0: (5, 20)}, {5: 21})
    fork = opcodes.run_script_async(conductor.WALK_LEVEL, 5, 20)
    pans = b"".join(opcodes.move_camera(x, y, n, 0) + opcodes.wait(n) for x, y, n in chain)   # type 0 = linear
    assert body == fork + pans + opcodes.run_script_sync(conductor.WALK_LEVEL, 5, 21)



def test_a_walk_is_judged_against_where_the_scene_has_put_the_others():
    """Highgale's Bell Loft (31703): Steiner was sent to a mark on Freya's line in the same moment, and the check
    judged him at his own spot. ``at`` carries where the scene has put each actor; None is one it has hidden."""
    p = build.FieldProject({"player": {"spawn": [0, -1500]},
                            "npc": [{"name": "w", "pos": [-1000, -1000], "preset": "vivi"},
                                    {"name": "v", "pos": [900, 900], "preset": "vivi"}]}, ".")
    mesh, leg = _mesh(joined=True), ((-600, 0), (600, 0))
    w = []
    build._check_walk_leg(p, mesh, 0, *leg, "w", w)
    assert w == []                                           # v stands far off the line
    build._check_walk_leg(p, mesh, 0, *leg, "w", w, at={"v": (0, 30)})
    assert len(w) == 1 and "passes through NPC 'v'" in w[0]  # ... until the scene walks him onto it
    w = []
    build._check_walk_leg(p, mesh, 0, *leg, "w", w, at={"v": None, "player": (0, 30)})
    assert len(w) == 1 and "the player" in w[0]              # the player where the scene put her; v hidden
    w = []
    build._check_walk_leg(p, mesh, 0, *leg, "w", w, at={"v": None, "player": None})
    assert w == []


def test_a_held_pose_is_the_clip_then_the_stand_animation_in_one_function():
    """``stand`` (+ ``via``): stock's kneel, RunAnimation(Hiza_1) ... SetStandAnimation(Hiza_2), and its getting up,
    SetStandAnimation(Idle) RunAnimation(Hiza_3): the played clip and the idle it falls back to, set in one tick
    in the actor's own function (Highgale's Rain Hall, 31702: a plain animation step left Freya standing)."""
    assert conductor.stand_tag_body(7) == opcodes.set_stand_animation(7) + opcodes.RETURN
    assert conductor.stand_tag_body(7, 5) == (opcodes.run_animation(5) + opcodes.set_stand_animation(7)
                                              + opcodes.RETURN)
    assert "stand" in conductor.TAG_STEP_KINDS
    from ff9mapkit.content import cutscene
    step = {"actor": "w", "stand": 7, "via": 5}
    body, _ = conductor._emit_sequential_step(0, step, {"w": 5}, [], 0, 128, {0: (5, 20)})
    assert body == opcodes.run_script_sync(conductor.WALK_LEVEL, 5, 20) + opcodes.wait(cutscene.ANIM_HOLD)
    body, _ = conductor._emit_sequential_step(0, {"actor": "w", "stand": 7}, {"w": 5}, [], 0, 128, {0: (5, 20)})
    assert body == opcodes.run_script_sync(conductor.WALK_LEVEL, 5, 20)


def test_a_walk_out_of_a_character_is_stocks_step_out_in_one_function():
    """``walk = <point>, out_of = "player"`` (Highgale's Flag Stair, 31704, played in the game): on the leader's
    live spot, flags 7, the walk, flags 5 -- the reverse of ``into``."""
    from ff9mapkit.content import cutscene
    from ff9mapkit.eb import exprasm
    body = conductor.walk_out_tag_body(7, conductor.PLAYER_UID, 100, -200)
    lx = exprasm.assemble(f"obj(uid={conductor.PLAYER_UID}).f[0] B_EXPR_END")
    lz = exprasm.assemble(f"obj(uid={conductor.PLAYER_UID}).f[2] B_EXPR_END")
    assert body == (opcodes.move_instant_ex(7, lx, lz) + opcodes.set_pathing(1)
                    + opcodes.encode(0x93, conductor.THROUGH_FLAGS) + cutscene.actor_walk(100, -200, None)
                    + opcodes.encode(0x93, conductor.SHOWN_FLAGS) + opcodes.RETURN)


def test_an_npc_that_starts_hidden_stops_nobody():
    p = build.FieldProject({"player": {"spawn": [0, -1500]},
                            "npc": [{"name": "w", "pos": [-1000, -1000], "preset": "vivi"},
                                    {"name": "v", "pos": [0, 30], "preset": "vivi", "hidden": True}]}, ".")
    w = []
    build._check_walk_leg(p, _mesh(joined=True), 0, (-600, 0), (600, 0), "w", w)
    assert w == []                                           # v's spot is on the line, and he is not there
    p.raw["npc"][1].pop("hidden")
    build._check_walk_leg(p, _mesh(joined=True), 0, (-600, 0), (600, 0), "w", w)
    assert len(w) == 1 and "NPC 'v'" in w[0]


def test_a_battle_step_is_the_bare_op_and_brings_the_after_battle_handler():
    """``{ battle = <scene id> }`` in a scene (Highgale's Roost, 31708: the talk before the Stormroc, her fight and the
    talk after it are one scene, played in the game). The engine advances past the op before it leaves, so the
    scene resumes after it; the room needs the after-battle handler, which this step alone must bring."""
    from ff9mapkit.content import cutscene
    assert cutscene.effect_step({"battle": 31720}) == (opcodes.encode(0x2A, 0, 31720)
                                                       + opcodes.wait(cutscene.BATTLE_RETURN_WAIT))
    assert build._starts_battles({"cutscene": [{"steps": [{"say": "a"}, {"battle": 93}]}]})
    assert not build._starts_battles({"cutscene": [{"steps": [{"say": "a"}]}]})
    for bad in (0, 40000, "93", True):
        problems = []
        build._effect_step_problems({"battle": bad}, "battle", "step 0", problems)
        assert problems, bad
    problems = []
    build._effect_step_problems({"battle": 93}, "battle", "step 0", problems)
    assert problems == []


def test_a_sheathed_sword_is_attached_hidden_and_drawn_by_the_scene():
    """``[[npc]] holds`` + ``sheathed = true`` and the ``draw`` / ``sheathe`` steps (Highgale's Roost: Steiner draws
    for the Stormroc). Stock's field sword is its own object on the hand bone (field 554), shown with flags 7."""
    from ff9mapkit.content import conductor, prop
    assert set(conductor.HELD_STEP_KINDS) <= set(conductor.TAG_STEP_KINDS)
    import inspect
    assert "hidden" in inspect.signature(prop.inject_prop).parameters

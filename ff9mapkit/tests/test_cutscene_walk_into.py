"""A walk INTO a character (``walk = "@player", into = true``) and the near-miss warning on a walk leg.

``into`` is stock's way of folding a party member back into the leader: ``SetObjectFlags(7)`` (drawn, exempt
from collision with the player and with NPCs; the second most common argument in the 817 field scripts), a walk
to the leader's own spot, then ``SetObjectFlags(14)``, all in the walker's own function. Played in the game in the Lift
Landing (studies/aerie-campaign/checks/play_s01.py): Steiner ends on Freya's exact spot, hidden.

The near-miss warning: a leg that clears a standing character's box by under ``WALK_GRAZE_MARGIN`` is warned
about, because the game's walker drifts off the straight line the build judges (the Lift Landing's first try
froze on a leg that cleared a box by 1).

Pure: a flat floor built in memory."""
from __future__ import annotations

from ff9mapkit import build
from ff9mapkit.content import conductor
from ff9mapkit.eb import opcodes
from ff9mapkit.scene import bgi


def _floor():
    c = [(-1600, 0, 1200), (1600, 0, 1200), (1600, 0, -2000), (-1600, 0, -2000)]
    return bgi.BgiWalkmesh.from_bytes(bgi.build(c, [(0, 1, 2), (0, 2, 3)]).to_bytes())


def _proj():
    raw = {"player": {"spawn": [0, -1500]},
           "npc": [{"name": "v", "pos": [0, 0], "preset": "vivi"}, {"name": "w", "pos": [-1000, 0], "preset": "vivi"}]}
    return build.FieldProject(raw, ".")


def test_the_body_is_flags_7_the_follow_then_the_hide():
    body = conductor.walk_into_tag_body(conductor.PLAYER_UID)
    follow = conductor.follow_tag_body(conductor.PLAYER_UID)
    assert body == (opcodes.encode(0x93, 7) + follow[:-len(opcodes.RETURN)]
                    + opcodes.encode(0x93, conductor.HIDDEN_FLAGS) + opcodes.RETURN)   # the hide rides the walk
    assert conductor.THROUGH_FLAGS == 7 and conductor.THROUGH_FLAGS != conductor.SHOWN_FLAGS


def test_into_keeps_the_follow_and_drops_the_stop_short():
    p = _proj()
    npc = p.raw["npc"][0]
    plain = build._resolve_move_steps([{"actor": "v", "walk": "@player"}], p, npc)[0]
    into = build._resolve_move_steps([{"actor": "v", "walk": "@player", "into": True}], p, npc)[0]
    assert plain["follow"] == "player" and "through" not in plain
    assert plain["walk"] != [0, -1500]                       # stops short of the player's box
    assert into["follow"] == "player" and into["through"] is True
    assert into["walk"] == [0, -1500]                        # the player's own spot


def test_into_a_point_is_refused():
    p = _proj()
    try:
        build._resolve_move_steps([{"actor": "v", "walk": [100, 100], "into": True}], p, p.raw["npc"][0])
    except build.BuildError as e:
        assert "into = true" in str(e)
    else:
        raise AssertionError("a walk into a bare point must be refused")


def test_a_leg_that_only_just_clears_a_character_is_warned_about():
    p, mesh = _proj(), _floor()
    need = 56 + 56                                           # two Vivis
    for clear, warned in ((0, True), (build.WALK_GRAZE_MARGIN - 1, True), (build.WALK_GRAZE_MARGIN, False)):
        z = need + clear
        w = []
        build._check_walk_leg(p, mesh, 0, (-600, z), (600, z), "w", w)
        assert bool(w) is warned, (clear, w)
        if warned:
            assert "clears NPC 'v'" in w[0] and "by only" in w[0]
    w = []
    build._check_walk_leg(p, mesh, 0, (-600, need - 1), (600, need - 1), "w", w)
    assert len(w) == 1 and "passes through" in w[0]          # a real hit is still the hit, not a near miss

"""[[gateway]] blocked -- a CLOSED exit that turns the player back (stock Dali's idiom).

Read off Dali/Field 450's world exit (Region18_Range) and Dali/Village Road 350: the exit stays one region,
its Range checks a condition first, and while the exit is closed it RunScriptSync's a player function that
says a line, turns and walks him to a point just outside the zone. These tests pin that shape in the kit's
build: the Range prologue (usercontrol guard, then the dispatch), the player turn-back function, the line's
text entry, the three WHEN sources (always / the exit's own flag gate shut / a beat window), the auto
walk-back point, the warnings that catch a softlock, validation, and byte-identity when the keys are absent
or switched off.
"""
from __future__ import annotations

import pytest

from ff9mapkit.build import BuildError, FieldProject, build_field, build_mod, validate
from ff9mapkit.config import ModLayout
from ff9mapkit.content import event as _event
from ff9mapkit.content import gateway as gw
from ff9mapkit.content import region
from ff9mapkit.content.ladder import find_player_entry
from ff9mapkit.eb import EbScript, opcodes

BASE = """
[field]
id = 4003
name = "EXITROOM"
area = 11
text_block = 1073

[camera]
pitch = 45

[walkmesh]
quad = [[-1000, -100], [1000, -100], [1000, -1000], [-1000, -1000]]

[player]
spawn = [0, -600]
"""

# the front edge (q0 -> q1) is z = -100, the mesh's own +z edge: the player walks out across it
_GW = """
[[gateway]]
to = 30005
entrance = 0
zone = [[-200, -100], [200, -100], [200, -400], [-200, -400]]
"""
AUTO_BACK = (0, -490)      # centre (0,-250) + 150 (the zone's far side) + the 90u margin, straight back


def _eb(tmp_path, toml: str) -> EbScript:
    tmp_path.mkdir(parents=True, exist_ok=True)
    p = tmp_path / "f.field.toml"
    p.write_text(toml, encoding="utf-8")
    assert validate(FieldProject.load(p)) == []
    out = tmp_path / "mod"
    build_mod([FieldProject.load(p)], out, mod_name="FF9CustomMap")
    return EbScript.from_bytes(ModLayout(out).eb_path("us", "EVT_EXITROOM.eb.bytes").read_bytes())


def _result(tmp_path, toml: str):
    tmp_path.mkdir(parents=True, exist_ok=True)
    p = tmp_path / "f.field.toml"
    p.write_text(toml, encoding="utf-8")
    out = tmp_path / "mod"
    return build_field(FieldProject.load(p), ModLayout(out)), ModLayout(out)


def _gateway_range(eb: EbScript) -> bytes:
    """The Range func of the field's one Field(30005) gateway."""
    warp = opcodes.encode(0x2B, 30005)
    for e in eb.entries:
        if e.empty:
            continue
        f = e.func_by_tag(region.RANGE_TAG)
        if f is not None and warp in eb.data[e.abs_start:e.abs_end]:
            return eb.data[f.abs_start:f.abs_end]
    raise AssertionError("no Field(30005) gateway region")


def _player_func(eb: EbScript, tag: int) -> bytes | None:
    f = eb.entry(find_player_entry(eb)).func_by_tag(tag)
    return None if f is None else eb.data[f.abs_start:f.abs_end]


def _dispatch(tag=gw.BLOCK_TAG_FLOOR) -> bytes:
    return _event.locked_dispatch(tag) + opcodes.RETURN


# --- the always-closed exit: no story state at all ------------------------------------------------------

def test_blocked_true_turns_the_player_back_before_the_warp(tmp_path):
    eb = _eb(tmp_path, BASE + _GW + "blocked = true\n")
    rng = _gateway_range(eb)
    assert rng.startswith(region.MOVEMENT_GATE + _dispatch())          # guard, then lock + turn-back + return
    body = _player_func(eb, gw.BLOCK_TAG_FLOOR)
    assert body == gw.turn_back_body(AUTO_BACK)                       # silent: no window, just the walk back
    assert opcodes.window_async(gw.BLOCK_WINDOW, 128, 0)[:2] not in body[:3]


def test_blocked_say_speaks_on_the_player_while_he_walks_back(tmp_path):
    eb = _eb(tmp_path, BASE + _GW + 'blocked = true\nblocked_say = "I can\'t leave by myself..."\n')
    body = _player_func(eb, gw.BLOCK_TAG_FLOOR)
    assert body is not None
    win = body[len(opcodes.set_walk_speed(gw.BLOCK_WALK_SPEED)):]
    assert win[0] == 0x20                                            # WindowAsync -- he talks AS he turns
    assert opcodes.walk(*AUTO_BACK) in body
    assert body.endswith(opcodes.wait_window(gw.BLOCK_WINDOW) + opcodes.RETURN)


def test_blocked_say_lands_in_the_field_text(tmp_path):
    _eb(tmp_path, BASE + _GW + 'blocked = true\nblocked_say = "Not yet."\n')
    mes = ModLayout(tmp_path / "mod").mes_path("us", 1073).read_text(encoding="utf-8")
    assert "Not yet." in mes


def test_blocked_false_keeps_the_exit_open_and_byte_identical(tmp_path):
    plain = _eb(tmp_path / "a", BASE + _GW).data
    off = _eb(tmp_path / "b", BASE + _GW + 'blocked = false\nblocked_say = "later"\nblocked_back = [0, -700]\n').data
    assert off == plain                                              # the line, the func, the prologue: all gone
    # the shaping keys alone do nothing: `blocked = true` is the one switch (the form's unticked box omits it)
    bare = _eb(tmp_path / "c", BASE + _GW + 'blocked_say = "later"\nblocked_scenario_min = 2600\n').data
    assert bare == plain


# --- WHEN: the exit's own flag gate, and a beat window ---------------------------------------------------

def test_a_locked_door_says_so_instead_of_doing_nothing(tmp_path):
    eb = _eb(tmp_path, BASE + _GW + 'requires_flag = 8712\nblocked = true\nblocked_say = "It\'s locked."\n')
    rng = _gateway_range(eb)
    shut = region.if_block(region.cond_not(region.GLOB_BOOL, 8712), _dispatch())
    assert rng.startswith(region.MOVEMENT_GATE + shut)               # closed while the flag is CLEAR
    assert rng.index(shut) < rng.index(region.flag_gate(region.GLOB_BOOL, 8712, require_set=True))


def test_requires_flag_clear_closes_while_the_flag_is_set(tmp_path):
    eb = _eb(tmp_path, BASE + _GW + "requires_flag_clear = 8712\nblocked = true\n")
    shut = region.if_block(region.cond_truthy(region.GLOB_BOOL, 8712), _dispatch())
    assert _gateway_range(eb).startswith(region.MOVEMENT_GATE + shut)


def test_a_beat_window_closes_it_only_inside_the_window(tmp_path):
    """Stock Dali: the exit is closed while 2600 <= SC < 2640, open either side."""
    eb = _eb(tmp_path, BASE + _GW + "blocked = true\nblocked_scenario_min = 2600\nblocked_scenario_max = 2640\n")
    lo = region.cond_cmp(region.GLOB_UINT16, 0, 2600, ">=")
    hi = region.cond_cmp(region.GLOB_UINT16, 0, 2640, "<")
    assert _gateway_range(eb).startswith(region.MOVEMENT_GATE
                                         + region.if_block(lo, region.if_block(hi, _dispatch())))


def test_flag_gate_and_window_each_close_it(tmp_path):
    eb = _eb(tmp_path, BASE + _GW + "requires_flag = 8712\nblocked = true\nblocked_scenario_min = 2600\n")
    rng = _gateway_range(eb)
    shut = region.if_block(region.cond_not(region.GLOB_BOOL, 8712), _dispatch())
    win = region.if_block(region.cond_cmp(region.GLOB_UINT16, 0, 2600, ">="), _dispatch())
    assert rng.startswith(region.MOVEMENT_GATE + shut + win)


def test_the_window_takes_area_names(tmp_path):
    eb = _eb(tmp_path, BASE + _GW + 'blocked = true\nblocked_scenario_min = "Dali (underground)"\n')       # 2700
    assert region.cond_cmp(region.GLOB_UINT16, 0, 2700, ">=") in _gateway_range(eb)


def test_a_world_exit_can_be_closed(tmp_path):
    toml = BASE + """
[[gateway]]
to = "worldmap"
zone = [[-200, -100], [200, -100], [200, -400], [-200, -400]]
blocked = true
blocked_scenario_max = 2640
blocked_say = "I can't leave by myself..."
"""
    eb = _eb(tmp_path, toml)
    hi = region.cond_cmp(region.GLOB_UINT16, 0, 2640, "<")
    found = False
    for e in eb.entries:
        f = None if e.empty else e.func_by_tag(region.RANGE_TAG)
        if f is not None and eb.data[f.abs_start:f.abs_end].startswith(
                region.MOVEMENT_GATE + region.if_block(hi, _dispatch())):
            found = True
    assert found
    assert _player_func(eb, gw.BLOCK_TAG_FLOOR) is not None


# --- the walk-back point -----------------------------------------------------------------------------

def test_blocked_back_overrides_the_auto_point(tmp_path):
    eb = _eb(tmp_path, BASE + _GW + "blocked = true\nblocked_back = [300, -700]\n")
    assert opcodes.walk(300, -700) in _player_func(eb, gw.BLOCK_TAG_FLOOR)


def test_auto_back_point_steps_back_onto_the_floor():
    zone = [(-200, -100), (200, -100), (200, -400), (-200, -400)]
    assert gw.auto_back_point(zone) == AUTO_BACK

    class Mesh:                                  # floor everywhere behind the exit, but a WALL near z = -500:
        def point_on_walkmesh(self, x, z):      # the straight-back point is too close to it for the player's
            return 0 if z <= -100 else None      # 80u collision radius, so it steps on to clear floor
        def distance_to_boundary(self, x, z):
            return -z - 500
    assert gw.auto_back_point(zone, Mesh()) == (0, -590)

    class Pit:                                   # a gap between the zone and the only floor: never walk across it
        def point_on_walkmesh(self, x, z):
            return 0 if z <= -600 else None
    assert gw.auto_back_point(zone, Pit()) is None

    class NoFloor:
        def point_on_walkmesh(self, x, z):
            return None
    assert gw.auto_back_point(zone, NoFloor()) is None


def test_auto_back_follows_the_front_edge_not_the_axis():
    """The front edge is q0 -> q1 whichever way it faces: an exit on the room's WEST side walks him east."""
    zone = [(-1000, -200), (-1000, -600), (-700, -600), (-700, -200)]     # front edge x = -1000
    x, z = gw.auto_back_point(zone)
    assert z == -400 and x > -700


def test_no_floor_behind_the_zone_refuses_to_build(tmp_path):
    # the zone covers the whole floor: there is nowhere outside it to walk back to
    toml = BASE + """
[[gateway]]
to = 30005
zone = [[-1000, -100], [1000, -100], [1000, -1000], [-1000, -1000]]
blocked = true
"""
    with pytest.raises(BuildError, match="blocked_back"):
        _result(tmp_path, toml)


def test_an_off_floor_or_in_zone_back_point_warns(tmp_path):
    res, _ = _result(tmp_path, BASE + _GW + "blocked = true\nblocked_back = [0, -5000]\n")
    assert sum("off the walkmesh" in w and "blocked_back" in w for w in res.warnings) == 1    # once, not per language
    res, _ = _result(tmp_path / "b", BASE + _GW + "blocked = true\nblocked_back = [0, -250]\n")
    assert any("INSIDE the exit's own zone" in w for w in res.warnings)


# --- several closed exits, validation -----------------------------------------------------------------

def test_two_closed_exits_get_their_own_turn_backs(tmp_path):
    toml = BASE + _GW + "blocked = true\n" + """
[[gateway]]
to = 30006
zone = [[1000, -500], [1000, -800], [700, -800], [700, -500]]
blocked = true
blocked_say = "Not that way."
"""
    eb = _eb(tmp_path, toml)
    a, b = _player_func(eb, gw.BLOCK_TAG_FLOOR), _player_func(eb, gw.BLOCK_TAG_FLOOR + 1)
    assert a is not None and b is not None and a != b


def _problems(tmp_path, toml: str):
    p = tmp_path / "f.field.toml"
    p.write_text(toml, encoding="utf-8")
    return validate(FieldProject.load(p))


@pytest.mark.parametrize("extra, needle", [
    ('blocked = "yes"\n', "must be true or false"),
    ('blocked_say = ""\n', "blocked_say must be a non-empty string"),
    ("blocked_back = [1, 2, 3]\n", "blocked_back must be [x, z]"),
    ("blocked_scenario_min = 2640\nblocked_scenario_max = 2600\n", "must be < blocked_scenario_max"),
    ('blocked_scenario_min = "Nowheresville"\n', "blocked_scenario_min"),
    ("ate = true\nblocked = true\n", "can't also be blocked"),
])
def test_validate_names_each_bad_shape(tmp_path, extra, needle):
    assert any(needle in m for m in _problems(tmp_path, BASE + _GW + extra))


def test_blocked_is_refused_on_a_verbatim_fork(tmp_path):
    p = tmp_path / "f.field.toml"
    p.write_text(BASE + _GW + "blocked = true\n", encoding="utf-8")
    proj = FieldProject.load(p)
    proj.raw["verbatim_eb"] = {"donor": 350}
    assert any("VERBATIM fork" in m for m in validate(proj))


# --- import --close-exits ------------------------------------------------------------------------------

_IMPORTED = """# --- EXITS imported from the real field (LIVE). ---
[[gateway]]
to = 350
entrance = 25
zone = [[-200, -100], [200, -100], [200, -400], [-200, -400]]

# STORY-BRANCH door: ...
[[gateway]]
to = 351
entrance = 0
zone = [[1000, -500], [1000, -800], [700, -800], [700, -500]]
# requires_flag =        # the GlobBool that selects THIS branch

# SEAM (out-of-chain): real field 352 via this zone -- author by hand.
# [[gateway]]
# to = 352

[[gateway]]
to = 353
blocked_say = "kept"
blocked = false
zone = [[0, 0], [1, 0], [1, 1], [0, 1]]

[encounter]
scene = 1
"""


def test_close_exits_closes_every_live_gateway_and_nothing_else():
    import tomllib
    from ff9mapkit.extract import close_exits_text
    text, n = close_exits_text(_IMPORTED)
    assert n == 2                                         # the commented seam stays a comment; 353 already decided
    data = tomllib.loads(text)
    assert [g.get("blocked") for g in data["gateway"]] == [True, True, False]
    assert "# [[gateway]]\n# to = 352" in text and "# requires_flag =" in text    # comments untouched
    assert data["encounter"] == {"scene": 1}
    assert close_exits_text(text) == (text, 0)            # idempotent


def test_a_closed_import_builds_closed(tmp_path):
    from ff9mapkit.extract import close_exits_text
    text, n = close_exits_text(BASE + _GW)
    assert n == 1
    assert _gateway_range(_eb(tmp_path, text)).startswith(region.MOVEMENT_GATE + _dispatch())

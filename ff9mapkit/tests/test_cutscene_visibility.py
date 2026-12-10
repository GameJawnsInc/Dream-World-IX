"""Cast-scene ``hide`` / ``show`` steps: an actor vanishes from view and comes back (the companion who falls in
behind the leader; the player kept out of an away scene).

Both are TAG kinds: ``SetObjectFlags`` (0x93) writes only the EXECUTING entry's object (``this.gCur.flags``), so
the conductor ``RunScriptSync``s into a tag seated on the actor's own entry, exactly as ``face_player`` does.
HIDE = 14 (stock's despawn idiom: not drawn, walked through, no talk), SHOW = 5 (a kit actor's runtime flags: the
engine's Actor default, read in the game on bench 31735 before any hide).
"""
from __future__ import annotations

import pytest

from ff9mapkit.build import FieldProject, ModLayout, build_mod, validate
from ff9mapkit.content import conductor as _conductor
from ff9mapkit.eb import EbScript
from ff9mapkit.eb.disasm import iter_code
from ff9mapkit.editor import forms

BASE = """
[field]
id = 4003
name = "X"
area = 11
[camera]
pitch = 45
[walkmesh]
quad = [[-500, -100], [500, -100], [500, -600], [-500, -600]]
[player]
spawn = [0, -300]
[[npc]]
name = "steiner"
preset = "steiner"
pos = [200, -450]
dialogue = "x"
"""


def _write(tmp_path, extra: str):
    p = tmp_path / "x.field.toml"
    p.write_text(BASE + extra, encoding="utf-8")
    return FieldProject.load(p)


def _build(tmp_path, extra: str) -> EbScript:
    assert validate(_write(tmp_path, extra)) == []
    out = tmp_path / "mod"
    build_mod([FieldProject.load(tmp_path / "x.field.toml")], out)
    return EbScript.from_bytes(ModLayout(out).eb_path("us", "EVT_X.eb.bytes").read_bytes())


def _flag_writes(eb: EbScript, f) -> list:
    """The SetObjectFlags arguments a function writes, in order."""
    return [i.imm(0) for i in iter_code(eb.data, f.abs_start, f.abs_end) if i.op == 0x93]


def _conductor_calls(eb: EbScript) -> list:
    drv = next(e for e in eb.entries if not e.empty and e.index != 0 and e.func_by_tag(0)
               and any(i.op == 0x14 for i in iter_code(eb.data, e.func_by_tag(0).abs_start,
                                                       e.func_by_tag(0).abs_end)))
    f = drv.func_by_tag(0)
    return [(i.imm(1), i.imm(2)) for i in iter_code(eb.data, f.abs_start, f.abs_end) if i.op == 0x14]


# --- the bodies ---------------------------------------------------------------------------------------

def test_tag_bodies_are_stocks_despawn_and_the_kit_default():
    from ff9mapkit.eb import opcodes
    assert _conductor.visibility_tag_body(False) == opcodes.encode(0x93, 14) + opcodes.RETURN
    assert _conductor.visibility_tag_body(True) == opcodes.encode(0x93, 5) + opcodes.RETURN
    assert _conductor.HIDDEN_FLAGS == 14 and _conductor.SHOWN_FLAGS == 5
    # 14 = exempt-vs-player 2 + exempt-vs-NPC 4 + talk-off 8, drawn bit clear: no invisible wall, no ghost talk
    assert _conductor.HIDDEN_FLAGS & 1 == 0 and _conductor.HIDDEN_FLAGS & 14 == 14
    assert "hide" in _conductor.TAG_STEP_KINDS and "show" in _conductor.TAG_STEP_KINDS


# --- the build ----------------------------------------------------------------------------------------

def test_hide_and_show_land_as_tags_on_the_npc_and_the_conductor_calls_them_in_order(tmp_path):
    eb = _build(tmp_path, '[cutscene]\nactors = ["steiner"]\n'
                          'steps = [ {walk = "@player"}, {hide = true}, {wait = 10}, {show = true} ]\n')
    npc = next(e for e in eb.entries if not e.empty and e.func_by_tag(3) and e.index != 0)
    # walk(20), hide(21), show(22) -- one tag each on the NPC's own entry
    assert _flag_writes(eb, npc.func_by_tag(21)) == [14]
    assert _flag_writes(eb, npc.func_by_tag(22)) == [5]
    assert _conductor_calls(eb) == [(npc.index, 20), (npc.index, 21), (npc.index, 22)]


def test_the_player_can_be_hidden_its_tag_on_the_player_entry_addressed_as_250(tmp_path):
    from ff9mapkit.content import player as _player
    eb = _build(tmp_path, '[cutscene]\nactors = ["steiner", "player"]\n'
                          'steps = [ {actor = "player", hide = true}, {actor = "steiner", say = "hm"}, '
                          '{actor = "player", show = true} ]\n')
    pe = eb.entries[_player.find_player_entry(eb)]
    tags = [f.tag for f in pe.funcs if _flag_writes(eb, f)]
    assert [_flag_writes(eb, pe.func_by_tag(t)) for t in tags] == [[14], [5]]
    assert [c for c in _conductor_calls(eb)] == [(_conductor.PLAYER_UID, tags[0]),
                                                 (_conductor.PLAYER_UID, tags[1])]


def test_a_kit_field_writes_no_object_flags_of_its_own_so_show_restores_the_default(tmp_path):
    """SHOW = 5 is right only while the kit's NPC and player inits leave flags at the engine's Actor default (the
    constructor's 4 + SetModel's 1; measured 5 in the game). If a future init starts writing SetObjectFlags, this
    fence goes red: re-measure SHOWN_FLAGS (or make show restore per actor)."""
    eb = _build(tmp_path, "")
    writes = [(e.index, f.tag) for e in eb.entries if not e.empty for f in e.funcs if _flag_writes(eb, f)]
    assert writes == []


# --- validation ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("bad", ["false", "1", '"yes"'])
def test_hide_takes_no_value_but_true(tmp_path, bad):
    probs = validate(_write(tmp_path, f'[cutscene]\nactors = ["steiner"]\nsteps = [ {{hide = {bad}}} ]\n'))
    assert any("hide takes no value" in m for m in probs), probs


def test_hide_cannot_run_together_with_the_previous_step(tmp_path):
    probs = validate(_write(tmp_path, '[cutscene]\nactors = ["steiner"]\n'
                                      'steps = [ {walk = [0, -450]}, {hide = true, with_prev = true} ]\n'))
    assert any("with_prev" in m and "hide" in m for m in probs), probs


def test_hide_in_a_cast_of_two_names_its_actor(tmp_path):
    probs = validate(_write(tmp_path, '[cutscene]\nactors = ["steiner", "player"]\n'
                                      'steps = [ {show = true} ]\n'))
    assert any("(show) needs to say who does it" in m for m in probs), probs


def test_hide_needs_a_cast(tmp_path):
    probs = validate(_write(tmp_path, '[cutscene]\nsteps = [ {hide = true} ]\n'))
    assert any("'hide', which needs a cast" in m for m in probs), probs


# --- the Workspace's step catalogue ---------------------------------------------------------------

def test_the_workspace_offers_both_as_valueless_actor_steps():
    for k in ("hide", "show"):
        assert forms.STEP_KIND[k] == forms.BOOL and k in forms.ACTOR_STEPS
        assert any(k in kinds for _g, kinds in forms.STEP_GROUPS)
        assert forms.make_step(k, "") == {k: True}
        assert forms.step_value_text({k: True}) == ""
    assert forms.step_summary({"actor": "steiner", "hide": True}) == "steiner · hide"

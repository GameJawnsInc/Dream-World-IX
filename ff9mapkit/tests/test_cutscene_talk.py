"""Talk-started cast scenes: ``[[cutscene]] trigger = { npc = "<name>" }``.

The scene waits for the player to talk to the NPC instead of playing on entry. A handshake on two transient MAP bits
per scene (``conductor.talk_scene_bits``): the conductor raises WAITING once it has passed its gates and once-flag
at load; the NPC's talk function, while WAITING is up, locks control, raises GO and returns; the conductor sees GO,
locks WITHOUT the entry grant-spin, and plays. The talk only arms while a scene waits, so it can never lock the
player with no scene left to run.
"""
from __future__ import annotations

import struct

import pytest

from ff9mapkit.build import FieldProject, ModLayout, build_mod, validate
from ff9mapkit.content import conductor as C
from ff9mapkit.content import event as _event
from ff9mapkit.content import region as R
from ff9mapkit.eb import EbScript, opcodes
from ff9mapkit.eb.disasm import iter_code
from ff9mapkit.workspace import cutscenescan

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
name = "hilde"
preset = "steiner"
pos = [200, -450]
dialogue = "AFTER: her own line"
"""

TALK_SCENE = """
[[cutscene]]
actors = ["hilde", "player"]
trigger = { npc = "hilde" }
flag = 10601
steps = [ { actor = "hilde", face_player = true }, { actor = "hilde", say = "SCENE: the north gate" } ]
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


def _func(eb: EbScript, f) -> bytes:
    return eb.data[f.abs_start:f.abs_end]


def _conductor_body(eb: EbScript) -> bytes:
    """The conductor's body: the code entry that RunScriptSync's (0x14) into an actor tag."""
    drv = next(e for e in eb.entries if not e.empty and e.index != 0 and e.func_by_tag(0)
               and any(i.op == 0x14 for i in iter_code(eb.data, e.func_by_tag(0).abs_start,
                                                       e.func_by_tag(0).abs_end)))
    return _func(eb, drv.func_by_tag(0))


# --- the bits and the two halves of the handshake -----------------------------------------------------

def test_each_talk_scene_gets_its_own_pair_in_map_bytes_14_and_15():
    assert C.talk_scene_bits(0) == (112, 113)
    assert C.talk_scene_bits(7) == (126, 127)
    with pytest.raises(ValueError):
        C.talk_scene_bits(C.MAX_TALK_SCENES)
    every = [b for j in range(C.MAX_TALK_SCENES) for b in C.talk_scene_bits(j)]
    assert len(set(every)) == 16 and C.WATCHDOG_MAP_FLAG not in every
    assert all(not 80 <= b < 110 for b in every)       # clear of the entry once-band (80+k) ...
    assert all(not 144 <= b < 160 for b in every)      # ... and the field-init bits


def test_the_preempt_arms_only_while_a_scene_waits_and_locks_before_it_returns():
    pre = C.talk_preempt(112, 113)
    body = opcodes.DISABLE_MOVE + R.set_var(R.MAP_BOOL, 113, 1) + opcodes.RETURN
    assert pre == R.if_block(R.cond_truthy(R.MAP_BOOL, 112), body)
    assert C.talk_preempt(112, 113, lock_menu=True) == R.if_block(
        R.cond_truthy(R.MAP_BOOL, 112),
        opcodes.DISABLE_MOVE + opcodes.DISABLE_MENU + R.set_var(R.MAP_BOOL, 113, 1) + opcodes.RETURN)


def test_the_wait_raises_waiting_spins_on_go_then_lowers_both():
    w = C.wait_for_talk(112, 113)
    assert w.startswith(R.set_var(R.MAP_BOOL, 112, 1))
    assert R.while_block(R.cond_not(R.MAP_BOOL, 113), opcodes.wait(1)) in w
    assert w.endswith(R.set_var(R.MAP_BOOL, 112, 0) + R.set_var(R.MAP_BOOL, 113, 0))


def _split_once(body: bytes, flag: int):
    """(inner, tail) of ``if (!once) { inner } tail`` at the head of a gate-less body."""
    cond = R.cond_not(R.GLOB_BOOL, flag)
    assert body.startswith(cond) and body[len(cond)] == R.JMP_FALSE
    n = struct.unpack_from("<H", body, len(cond) + 1)[0]
    start = len(cond) + 3
    return body[start:start + n], body[start + n:]


def test_a_talk_scene_skips_the_entry_spin_and_warps_only_when_it_played():
    steps, uids = [{"wait": 1}], {}
    warp = _event.warp(31000, fade=True)
    talk = C.build_body(steps, uids, [], 10601, then_warp=31000, talk_bits=(112, 113))
    entry = C.build_body(steps, uids, [], 10601, then_warp=31000)
    spin = C.wait_for_control_then_lock()
    assert spin in entry and spin not in talk
    t_inner, t_tail = _split_once(talk, 10601)
    e_inner, e_tail = _split_once(entry, 10601)
    assert t_inner.startswith(C.wait_for_talk(112, 113))          # the wait is INSIDE the once-guard
    assert t_inner.endswith(warp) and t_tail == opcodes.RETURN     # a talk scene warps only when it played
    assert e_tail == warp + opcodes.RETURN                         # an entry scene's warp stays outside (the ATE return)


# --- the build ------------------------------------------------------------------------------------

def test_the_npcs_talk_starts_with_the_arm_and_still_says_its_own_line_after(tmp_path):
    eb = _build(tmp_path, TALK_SCENE)
    npc = next(e for e in eb.entries if not e.empty and e.func_by_tag(3) and e.index != 0)
    talk = _func(eb, npc.func_by_tag(3))
    pre = C.talk_preempt(112, 113)
    assert talk.startswith(pre)
    assert any(i.op == 0x1F for i in iter_code(talk, len(pre), len(talk)))   # her own line follows the arm


def test_the_conductor_waits_for_the_talk_instead_of_the_entry_spin(tmp_path):
    body = _conductor_body(_build(tmp_path, TALK_SCENE))
    assert C.wait_for_talk(112, 113) in body
    assert C.wait_for_control_then_lock() not in body


def test_an_entry_scene_beside_a_talk_scene_builds_unchanged(tmp_path):
    """The talk scene is exempt from the one-scene-per-load rule, and an ungated entry scene beside it keeps the
    entry spin and no wait."""
    eb = _build(tmp_path, TALK_SCENE + '[[cutscene]]\nactors = ["hilde"]\nflag = 10602\n'
                                       'steps = [ {say = "ENTRY"} ]\n')
    bodies = [_func(eb, e.func_by_tag(0)) for e in eb.entries
              if not e.empty and e.index != 0 and e.func_by_tag(0) and e.type == 0]
    waits = [b for b in bodies if C.wait_for_talk(112, 113) in b]
    spins = [b for b in bodies if C.wait_for_control_then_lock() in b]
    assert len(waits) == 1 and len(spins) == 1 and waits[0] is not spins[0]


def test_a_field_without_a_talk_scene_has_no_talk_bits(tmp_path):
    eb = _build(tmp_path, '[[cutscene]]\nactors = ["hilde"]\nsteps = [ {say = "ENTRY"} ]\n')
    for e in eb.entries:
        for f in (e.funcs if not e.empty else []):
            assert R.set_var(R.MAP_BOOL, 112, 1) not in _func(eb, f)


# --- validation -----------------------------------------------------------------------------------

@pytest.mark.parametrize("trig, words", [
    ('{ npc = "nobody" }', "is not a defined [[npc]] name"),
    ('"hilde"', "trigger must be { npc ="),
    ('{ npc = "hilde", zone = [[0, 0], [1, 0], [1, 1], [0, 1]] }', "trigger must be { npc ="),
    ('{ zone = [[0, 0], [1, 0], [1, 1]] }', "trigger zone must be 4 or 5 [x, z] points"),
    ('{ zone = [[0, 0], [1, 0], [1, 1], [0, 1]], on = "hold" }', 'trigger on must be "walk"'),
    ('{ zone = [[0, 0], [1, 0], [1, 1], [0, 1]], bubble = true }', 'it needs on = "press"'),
    ('{ npc = "hilde", on = "press" }', "a talk trigger takes only npc"),
])
def test_trigger_must_name_an_npc(tmp_path, trig, words):
    probs = validate(_write(tmp_path, f'[[cutscene]]\nactors = ["hilde"]\ntrigger = {trig}\n'
                                      f'steps = [ {{say = "x"}} ]\n'))
    assert any(words in m for m in probs), probs


def test_trigger_needs_a_cast_and_control(tmp_path):
    probs = validate(_write(tmp_path, '[[cutscene]]\ntrigger = { npc = "hilde" }\nsteps = [ {say = "x"} ]\n'))
    assert any("trigger needs a cast scene" in m for m in probs), probs
    probs = validate(_write(tmp_path, '[[cutscene]]\nactors = ["hilde"]\ntrigger = { npc = "hilde" }\n'
                                      'owns_control = false\nsteps = [ {say = "x"} ]\n'))
    assert any("trigger needs owns_control" in m for m in probs), probs


def test_two_ungated_talk_scenes_are_not_a_dispatch_clash(tmp_path):
    extra = TALK_SCENE + TALK_SCENE.replace("flag = 10601", "flag = 10602")
    assert validate(_write(tmp_path, extra)) == []


# --- the Workspace says when it plays --------------------------------------------------------------

def test_the_scene_header_says_it_plays_on_talk():
    assert cutscenescan.when_text({"trigger": {"npc": "Hilde"}}) == "plays when you talk to Hilde, once"
    assert cutscenescan.when_text({"trigger": {"npc": "Hilde"}, "once": False}) == \
        "plays when you talk to Hilde, once a visit"
    assert cutscenescan.when_text({"trigger": {"npc": "Hilde"}, "requires_flag": "met"}) == \
        "plays when you talk to Hilde (needs flag met), once"


# --- zone-started scenes ---------------------------------------------------------------------------

ZONE = [[-100, -200], [100, -200], [100, -400], [-100, -400]]


def _zone_scene(on_press: str = "") -> str:
    return ('[[cutscene]]\nactors = ["hilde", "player"]\n'
            f"trigger = {{ zone = {ZONE}{on_press} }}\nflag = 10601\n"
            'steps = [ { actor = "hilde", say = "SCENE: the gust" } ]\n')


def _regions(eb: EbScript):
    """Every region entry (type 1)."""
    return [e for e in eb.entries if not e.empty and e.type == 1]


def test_a_walk_zone_arms_the_scene_from_its_tread_func(tmp_path):
    eb = _build(tmp_path, _zone_scene())
    want = C.zone_trigger_body(112, 113)
    hits = [e for e in _regions(eb) if e.func_by_tag(2) and _func(eb, e.func_by_tag(2)) == want]
    assert len(hits) == 1 and hits[0].func_by_tag(3) is None
    assert want.startswith(R.MOVEMENT_GATE)                       # a tread func only steps with control anyway
    bodies = [_func(eb, e.func_by_tag(0)) for e in eb.entries
              if not e.empty and e.type == 0 and e.index != 0 and e.func_by_tag(0)]
    assert sum(C.wait_for_talk(112, 113) in b for b in bodies) == 1
    assert all(C.wait_for_control_then_lock() not in b for b in bodies if C.wait_for_talk(112, 113) in b)


def test_a_press_zone_arms_from_its_action_func_and_shows_the_bang_only_while_waiting(tmp_path):
    eb = _build(tmp_path, _zone_scene(', on = "press", bubble = true'))
    want = C.zone_trigger_body(112, 113, press=True)
    hits = [e for e in _regions(eb) if e.func_by_tag(3) and _func(eb, e.func_by_tag(3)) == want]
    assert len(hits) == 1
    assert not want.startswith(R.MOVEMENT_GATE)                   # the press proves control
    tread = _func(eb, hits[0].func_by_tag(2))                     # the "!" companion, gated on WAITING
    gate = R.if_block(R.cond_not(R.MAP_BOOL, 112), opcodes.RETURN)
    assert gate in tread and opcodes.bubble(1) in tread
    assert tread.index(gate) < tread.index(opcodes.bubble(1))


def test_talk_and_zone_scenes_share_one_numbering(tmp_path):
    eb = _build(tmp_path, TALK_SCENE + _zone_scene().replace("flag = 10601", "flag = 10602"))
    npc = next(e for e in eb.entries if not e.empty and e.func_by_tag(3) and e.index != 0 and e.type != 1)
    assert _func(eb, npc.func_by_tag(3)).startswith(C.talk_preempt(112, 113))   # the talk scene is j = 0
    assert any(e.func_by_tag(2) and _func(eb, e.func_by_tag(2)) == C.zone_trigger_body(114, 115)
               for e in _regions(eb))                                            # the zone scene is j = 1


def test_the_scene_header_says_it_plays_in_its_zone():
    assert cutscenescan.when_text({"trigger": {"zone": ZONE}}) == "plays when you step into its zone, once"
    assert cutscenescan.when_text({"trigger": {"zone": ZONE, "on": "press"}, "once": False}) == \
        "plays when you press the action button in its zone, once a visit"

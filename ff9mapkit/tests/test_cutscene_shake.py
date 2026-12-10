"""The screen-shake and sound-effect steps: ``{ shake = <frames>, strength = <px> }`` and ``{ sound = <id> }``.

Both are scene-level (no actor), in narration and cast scenes alike. The shake is stock's camera bounce (field 11:
MoveCamera a few px up and down, a few frames each), each bounce reading the view centre with CalculateScreenOrigin
in the same tick, then a ReleaseCamera back to follow. The sound is the kit's proven RunSoundCode3 triple.
"""
from __future__ import annotations

import pytest

from ff9mapkit.build import FieldProject, ModLayout, build_mod, validate
from ff9mapkit.content import cutscene as CS
from ff9mapkit.content.chest import RUN_SOUND_CODE3, SFX_BANK, SFX_PARAMS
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
name = "steiner"
preset = "steiner"
pos = [200, -450]
"""

CAST = """
[[cutscene]]
actors = ["steiner", "player"]
steps = [ { sound = 1230 }, { shake = 30, strength = 3 }, { actor = "steiner", say = "Gah! The wind!" } ]
"""

NARRATION = """
[[cutscene]]
steps = [ { sound = 1230 }, { shake = 12 }, { say = "The wind." } ]
"""


def _write(tmp_path, extra: str):
    p = tmp_path / "x.field.toml"
    p.write_text(BASE + extra, encoding="utf-8")
    return FieldProject.load(p)


def _eb(tmp_path, extra: str) -> EbScript:
    assert validate(_write(tmp_path, extra)) == []
    out = tmp_path / "mod"
    build_mod([FieldProject.load(tmp_path / "x.field.toml")], out)
    return EbScript.from_bytes(ModLayout(out).eb_path("us", "EVT_X.eb.bytes").read_bytes())


def _ops(b: bytes) -> list:
    return [i.op for i in iter_code(b, 0, len(b))]


# --- the bytes --------------------------------------------------------------------------------------------------

def test_a_shake_bounces_from_the_view_it_reads_then_releases_the_camera():
    b = CS.shake(12)
    ops = _ops(b)
    n = 12 // CS.SHAKE_PERIOD
    assert ops == [0xEA, 0x6F, 0x22] * n + [0x70, 0x22]
    # every MoveCamera is preceded IMMEDIATELY by its own read (no yield between them can let 0xA9 clobber it)
    assert all(ops[i - 1] == 0xEA for i, o in enumerate(ops) if o == 0x6F)
    assert opcodes.release_camera(CS.SHAKE_RELEASE, 8) in b


def test_a_shake_goes_strength_one_way_then_twice_strength_back_and_forth():
    from ff9mapkit.eb import exprasm
    b = CS.shake(4 * CS.SHAKE_PERIOD, 3)
    for d, op in ((3, "B_MINUS"), (6, "B_PLUS"), (6, "B_MINUS"), (6, "B_PLUS")):
        assert exprasm.assemble(f"B_SYSVAR[13] const({d}) {op} B_EXPR_END") in b
    assert b.count(exprasm.assemble("B_SYSVAR[13] const(6) B_PLUS B_EXPR_END")) == 2


def test_a_shake_never_moves_x():
    from ff9mapkit.eb import exprasm
    b = CS.shake(30)
    assert b.count(exprasm.assemble("B_SYSVAR[12] B_EXPR_END")) == 30 // CS.SHAKE_PERIOD


@pytest.mark.parametrize("frames,strength", [(0, 2), (CS.SHAKE_MAX_FRAMES + 1, 2), (10, 0), (10, 17)])
def test_a_shake_out_of_range_is_refused(frames, strength):
    with pytest.raises(ValueError):
        CS.shake(frames, strength)


def test_a_sound_is_the_kits_proven_sound_op():
    assert CS.sound(1230) == opcodes.encode(RUN_SOUND_CODE3, SFX_BANK, 1230, *SFX_PARAMS)


# --- built into both flavors ------------------------------------------------------------------------------------

@pytest.mark.parametrize("scene,frames,strength", [(CAST, 30, 3), (NARRATION, 12, 2)])
def test_both_scene_flavors_carry_the_sound_then_the_shake(tmp_path, scene, frames, strength):
    eb = _eb(tmp_path, scene)
    snd, shk = CS.sound(1230), CS.shake(frames, strength)
    hits = [e for e in eb.entries if not e.empty and e.func_by_tag(0)
            and shk in eb.data[e.func_by_tag(0).abs_start:e.func_by_tag(0).abs_end]]
    assert len(hits) == 1
    body = eb.data[hits[0].func_by_tag(0).abs_start:hits[0].func_by_tag(0).abs_end]
    assert body.index(snd) < body.index(shk)


# --- validation -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("step,needle", [
    ("{ shake = 0 }", "shake = how many frames"),
    ("{ shake = true }", "shake = how many frames"),
    ("{ shake = 20, strength = 40 }", "strength = how many pixels"),
    ("{ sound = -1 }", "sound = a sound effect id"),
    ('{ sound = "boom" }', "sound = a sound effect id"),
    ("{ sound = 5, strength = 2 }", "strength belongs to a shake step"),
    ("{ shake = 20, sound = 5 }", "more than one action"),
])
def test_bad_steps_are_refused_with_a_reason(tmp_path, step, needle):
    scene = f'[[cutscene]]\nactors = ["steiner"]\nsteps = [ {step} ]\n'
    probs = validate(_write(tmp_path, scene))
    assert any(needle in p for p in probs), probs


def test_narration_refuses_a_bad_shake_too(tmp_path):
    probs = validate(_write(tmp_path, "[[cutscene]]\nsteps = [ { shake = 999 } ]\n"))
    assert any("shake = how many frames" in p for p in probs), probs


# --- the flash --------------------------------------------------------------------------------------------------

def test_a_flash_is_stocks_add_pulse_up_then_back():
    assert CS.flash(8) == (opcodes.fade_filter(4, 8, 0, 255, 255, 255) + opcodes.wait(9)
                           + opcodes.fade_filter(5, 8, 0, 0, 0, 0) + opcodes.wait(9))


def test_a_flash_takes_its_own_way_back_and_colour():
    b = CS.flash(4, back=24, color=[255, 220, 160])
    assert b == (opcodes.fade_filter(4, 4, 0, 255, 220, 160) + opcodes.wait(5)
                 + opcodes.fade_filter(5, 24, 0, 0, 0, 0) + opcodes.wait(25))


@pytest.mark.parametrize("kw", [dict(frames=0), dict(frames=121), dict(frames=8, back=0), dict(frames=8, color=(0, 0, 256))])
def test_a_flash_out_of_range_is_refused(kw):
    with pytest.raises(ValueError):
        CS.flash(**kw)


@pytest.mark.parametrize("scene", [
    '[[cutscene]]\nactors = ["steiner"]\nsteps = [ { flash = 8 }, { flash = 4, back = 24, color = [255, 220, 160] } ]\n',
    '[[cutscene]]\nsteps = [ { flash = 8 }, { say = "A light." } ]\n',
])
def test_both_flavors_build_a_flash(tmp_path, scene):
    eb = _eb(tmp_path, scene)
    assert CS.flash(8) in eb.data


@pytest.mark.parametrize("step,needle", [
    ("{ flash = 0 }", "flash = how many frames"),
    ("{ flash = 8, back = 500 }", "back = how many frames"),
    ("{ flash = 8, color = [255, 255] }", "color = the flash's colour"),
    ("{ flash = 8, color = \"white\" }", "color = the flash's colour"),
    ("{ shake = 8, back = 4 }", "back belongs to a flash step"),
    ("{ sound = 8, color = [1, 2, 3] }", "color belongs to a flash step"),
])
def test_bad_flash_steps_are_refused_with_a_reason(tmp_path, step, needle):
    scene = f'[[cutscene]]\nactors = ["steiner"]\nsteps = [ {step} ]\n'
    probs = validate(_write(tmp_path, scene))
    assert any(needle in p for p in probs), probs

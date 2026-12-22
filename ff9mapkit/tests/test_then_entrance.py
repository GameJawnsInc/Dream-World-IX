"""[[cutscene]] then_entrance -- a scene's closing warp that names the arrival.

``then_warp`` alone writes no entrance: the variable the next room reads (D8:2) still holds what the last door wrote,
so the party arrives where that door points. ``then_entrance`` writes it, on every kind of scene the kit builds.

The builds are read back with the kit's own scanner (``eventscan.scan_all_warps``), which reports a warp's entrance
as the last D8:2 write in front of its ``Field()`` -- the reading it uses on real fields.
"""
from __future__ import annotations

import pytest

from ff9mapkit import build as B
from ff9mapkit import data, eventscan
from ff9mapkit.build import FieldProject, ModLayout, build_mod, validate
from ff9mapkit.config import LANGS
from ff9mapkit.content import conductor, cutscene, event, region
from ff9mapkit.eb import EbScript, opcodes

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
dialogue = "Hm?"
"""
SAY = 'steps = [ { say = "The bell falls." } ]\n'
CAST = 'actors = ["hilde"]\nsteps = [ { actor = "hilde", say = "The bell falls." } ]\n'
FLAVORS = {
    "narration": SAY,
    "free narration": "owns_control = false\n" + SAY,
    "cast": CAST,
    "talk": 'trigger = { npc = "hilde" }\n' + CAST,
    "zone": "trigger = { zone = [[-200, -200], [0, -200], [0, -300], [-200, -300]] }\n" + CAST,
}
WRITES = region.set_field_entrance


def _project(tmp_path, body: str) -> FieldProject:
    tmp_path.mkdir(parents=True, exist_ok=True)
    p = tmp_path / "x.field.toml"
    p.write_text(BASE + body, encoding="utf-8")
    return FieldProject.load(p)


def _scene(tmp_path, scene: str) -> dict:
    proj = _project(tmp_path, "[[cutscene]]\n" + scene)
    assert validate(proj) == []
    out = tmp_path / "mod"
    build_mod([proj], out)
    return {lang: ModLayout(out).eb_path(lang, "EVT_X.eb.bytes").read_bytes() for lang in LANGS}


def _warps(eb: bytes) -> list:
    return [(w["to"], w["entrance"]) for w in eventscan.scan_all_warps(eb)["scripted"]]


@pytest.mark.parametrize("flavor", FLAVORS)
def test_every_kind_of_scene_lands_at_the_entrance_it_names(tmp_path, flavor):
    for lang, eb in _scene(tmp_path / "a", "then_warp = 30011\nthen_entrance = 4\n" + FLAVORS[flavor]).items():
        assert _warps(eb) == [(30011, 4)], (flavor, lang)
    # entrance 0 is a real answer, not "none"
    zero = _scene(tmp_path / "z", "then_warp = 30011\nthen_entrance = 0\n" + FLAVORS[flavor])["us"]
    assert zero.count(WRITES(0)) == _scene(tmp_path / "n", "then_warp = 30011\n" + FLAVORS[flavor])["us"].count(WRITES(0)) + 1


@pytest.mark.parametrize("flavor", FLAVORS)
def test_without_it_the_warp_writes_no_entrance(tmp_path, flavor):
    """The old behaviour, byte for byte: the closing warp is the fade, the sound and the Field(), nothing more."""
    eb = _scene(tmp_path, "then_warp = 30011\n" + FLAVORS[flavor])["us"]
    assert event.warp(30011, fade=True) in eb
    assert event.warp(30011, 4, fade=True) not in eb


def test_the_entrance_is_written_behind_the_fade(tmp_path):
    """D8:2 is the variable THIS room was entered by too. It changes when the screen is already black, right before
    the Field(), never while the scene still plays."""
    warp = event.warp(30011, 4, fade=True)
    eb = _scene(tmp_path, "then_warp = 30011\nthen_entrance = 4\n" + CAST)["us"]
    assert eb.count(warp) == 1 and eb.count(WRITES(4)) == 1
    assert warp.index(opcodes.wait(25)) < warp.index(WRITES(4)) < warp.index(opcodes.field(30011))


def test_the_builders_default_to_none():
    """Callers that never heard of the key build what they always built."""
    steps = [{"actor": "player", "say": "bye"}]
    assert (conductor.build_body(steps, {}, [500], once_flag=8100, then_warp=1153)
            == conductor.build_body(steps, {}, [500], once_flag=8100, then_warp=1153, then_entrance=None))
    assert WRITES(3) in conductor.build_body(steps, {}, [500], once_flag=8100, then_warp=1153, then_entrance=3)
    part = [opcodes.wait(10)]
    assert (cutscene.build_body(part, 8100, then_warp=1153)
            == cutscene.build_body(part, 8100, then_warp=1153, then_entrance=None))
    assert WRITES(3) in cutscene.build_body(part, 8100, then_warp=1153, then_entrance=3)
    blank = data.blank_field_bytes("us")
    EbScript.from_bytes(conductor.inject_conductor(blank, steps, {}, [500], once_flag=8100, then_warp=1153, then_entrance=3))


@pytest.mark.parametrize("extra, needle", [
    ("then_entrance = 4\n", "then_entrance needs then_warp"),
    ("then_warp = 30011\nthen_entrance = -1\n", "then_entrance must be 0..32767"),
    ("then_warp = 30011\nthen_entrance = 40000\n", "then_entrance must be 0..32767"),
    ("then_warp = 30011\nthen_entrance = true\n", "then_entrance must be 0..32767"),
    ('then_warp = 30011\nthen_entrance = "dawn"\n', "then_entrance must be 0..32767"),
])
def test_validate_names_each_bad_shape(tmp_path, extra, needle):
    assert any(needle in m for m in validate(_project(tmp_path, "[[cutscene]]\n" + extra + SAY)))


def test_a_scene_that_reloads_its_own_room_needs_a_row_for_its_entrance(tmp_path):
    """The one arrival a single field can check: its own. In another room the campaign check asks (test_player_arrival)."""
    scene = "[[cutscene]]\nthen_warp = 4003\nthen_entrance = 4\n" + SAY
    said = B.lint_player_arrivals(_project(tmp_path, scene))
    assert len(said) == 1 and "then_entrance 4" in said[0] and "[[player.arrival]]" in said[0]
    row = "[[player.arrival]]\nentrance = 4\npos = [100, -300]\n"
    assert B.lint_player_arrivals(_project(tmp_path, row + scene)) == []
    assert B.lint_player_arrivals(_project(tmp_path, scene.replace("then_entrance = 4\n", ""))) == []


def test_the_key_is_known_and_a_misspelling_is_not(tmp_path):
    ok = B.lint_all(_project(tmp_path, "[[cutscene]]\nthen_warp = 30011\nthen_entrance = 4\n" + SAY))
    assert not [m for m in ok.unknown if "then_" in m]
    typo = B.lint_all(_project(tmp_path, "[[cutscene]]\nthen_warp = 30011\nthen_entrence = 4\n" + SAY))
    assert any("then_entrence" in m and "then_entrance" in m for m in typo.unknown)

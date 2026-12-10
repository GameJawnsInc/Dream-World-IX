"""The camera step: ``{ camera = <place>, frames = N, height = H }`` pans the view, ``{ camera = "player" }`` glides it back.

The build resolves the place through the room's own camera (``scene.cam.to_canvas``: canvas px, MoveCamera's space)
and clamps it to the camera's viewport box; the scene emits MoveCamera(x, y, N, 8) + Wait(N), or ReleaseCamera(N, 8) +
Wait(N). A scene that ends with the camera held releases it before it unlocks.
"""
from __future__ import annotations

import pytest

from ff9mapkit.build import FieldProject, ModLayout, build_mod, resolve_camera, validate
from ff9mapkit.content import conductor as K
from ff9mapkit.content import cutscene as CS
from ff9mapkit.eb import EbScript, opcodes
from ff9mapkit.scene import cam

BASE = """
[field]
id = 4003
name = "X"
area = 11
[camera]
pitch = 40
range = [768, 448]
scroll = { enabled = true }
[walkmesh]
quad = [[-1400, -100], [1400, -100], [1400, -2100], [-1400, -2100]]
[player]
spawn = [0, -1500]
[[npc]]
name = "steiner"
preset = "steiner"
pos = [900, -1500]
[[marker]]
name = "far_west"
pos = [-1300, -1500]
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


def _canvas(tmp_path, x, z, h=0):
    c = resolve_camera(_write(tmp_path, ""))
    cx, cy = cam.to_canvas((x, h, z), c)
    lox, hix, loy, hiy = c.viewport
    return min(max(round(cx), lox), hix), min(max(round(cy), loy), hiy)


CAST = """
[[cutscene]]
actors = ["steiner", "player"]
steps = [ { camera = "steiner", frames = 40 }, { actor = "steiner", say = "Over here!" },
          { camera = "player", frames = 20 } ]
"""


def test_a_pan_moves_the_view_to_the_place_projected_through_the_rooms_camera(tmp_path):
    eb = _eb(tmp_path, CAST)
    cx, cy = _canvas(tmp_path, 900, -1500)
    assert opcodes.move_camera(cx, cy, 40, 8) + opcodes.wait(40) in eb.data
    assert opcodes.release_camera(20, 8) + opcodes.wait(20) in eb.data
    assert CS.camera_home() not in eb.data             # released by the scene itself: no extra home


def test_a_pan_is_clamped_to_the_cameras_box(tmp_path):
    c = resolve_camera(_write(tmp_path, ""))
    raw_x, _ = cam.to_canvas((-1300, 0, -1500), c)
    assert raw_x < c.viewport[0]                         # the marker is past the box's west edge
    eb = _eb(tmp_path, '[[cutscene]]\nactors = ["steiner"]\nsteps = [ { camera = "far_west", frames = 10 }, '
                       '{ camera = "player" } ]\n')
    assert opcodes.move_camera(c.viewport[0], _canvas(tmp_path, -1300, -1500)[1], 10, 8) in eb.data


def test_height_looks_up(tmp_path):
    low, high = _canvas(tmp_path, 0, -600), _canvas(tmp_path, 0, -600, 200)   # both inside the box
    assert high[1] < low[1]
    eb = _eb(tmp_path, '[[cutscene]]\nactors = ["steiner"]\nsteps = [ { camera = [0, -600], height = 200 }, '
                       '{ camera = "player" } ]\n')
    assert opcodes.move_camera(*high, CS.CAMERA_DEFAULT_FRAMES, 8) in eb.data


@pytest.mark.parametrize("scene", [
    '[[cutscene]]\nactors = ["steiner"]\nsteps = [ { camera = "steiner" }, { actor = "steiner", say = "Hm." } ]\n',
    '[[cutscene]]\nsteps = [ { camera = "steiner" }, { say = "A sail." } ]\n',
])
def test_a_scene_left_holding_the_camera_brings_it_home_before_it_unlocks(tmp_path, scene):
    eb = _eb(tmp_path, scene)
    i = eb.data.find(CS.camera_home())
    assert i > 0
    assert eb.data.find(opcodes.ENABLE_MOVE, i) > i     # the unlock comes after the glide home


def test_a_pan_can_run_with_a_walk(tmp_path):
    eb = _eb(tmp_path, '[[cutscene]]\nactors = ["steiner"]\nsteps = [ { actor = "steiner", walk = [600, -1500] }, '
                       '{ camera = "steiner", frames = 50, with_prev = true }, { camera = "player" } ]\n')
    cx, cy = _canvas(tmp_path, 900, -1500)
    mv = opcodes.move_camera(cx, cy, 50, 8)
    assert mv in eb.data and mv + opcodes.wait(50) in eb.data   # fired with the walk; its frames are the join wait


@pytest.mark.parametrize("step,needle", [
    ('{ camera = "nowhere" }', "camera movement target 'nowhere'"),
    ("{ camera = [1, 2, 3] }", "camera = a place"),
    ("{ camera = 5 }", "camera = a place"),
    ('{ camera = "steiner", frames = 0 }', "frames = how long the camera takes"),
    ('{ camera = "steiner", frames = 300 }', "frames = how long the camera takes"),
    ('{ camera = "player", height = 100 }', "height = how far above the floor"),
    ('{ wait = 10, frames = 4 }', "frames belongs to a camera step, not wait"),
    ('{ shake = 10, frames = 4 }', "frames belongs to a camera step"),
])
def test_bad_camera_steps_are_refused_with_a_reason(tmp_path, step, needle):
    probs = validate(_write(tmp_path, f'[[cutscene]]\nactors = ["steiner"]\nsteps = [ {step} ]\n'))
    assert any(needle in p for p in probs), probs


def test_a_camera_and_an_actor_step_may_share_a_moment(tmp_path):
    probs = validate(_write(tmp_path, '[[cutscene]]\nactors = ["steiner"]\nsteps = [ { turn = 64 }, '
                                      '{ camera = "steiner", with_prev = true } ]\n'))
    assert probs == []


def test_a_pan_aims_from_the_floor_actually_under_the_target(tmp_path):
    """A room built at another height (Highgale's tower stands at 1400): the target is the walkmesh's floor there, in
    the projection frame (the engine negates walkmesh Y), not y = 0."""
    obj = "v -1400 Y -1100\nv 1400 Y -1100\nv 1400 Y -1900\nv -1400 Y -1900\nf 1 2 3\nf 1 3 4\n"
    (tmp_path / "w.obj").write_text(obj.replace("Y", "-1200"), encoding="utf-8")
    toml = BASE.replace('quad = [[-1400, -100], [1400, -100], [1400, -2100], [-1400, -2100]]',
                        'obj = "w.obj"\nframe = "world"')
    p = tmp_path / "x.field.toml"
    p.write_text(toml + '[[cutscene]]\nactors = ["steiner"]\nsteps = [ { camera = [0, -1200] }, '
                        '{ camera = "player" } ]\n', encoding="utf-8")
    proj = FieldProject.load(p)
    from ff9mapkit.build import _resolve_camera_steps, behavior_walkmesh
    h = behavior_walkmesh(proj).height_at(0, -1200)
    assert h not in (None, 0)
    c = resolve_camera(proj)
    want, flat = cam.to_canvas((0, -h, -1200), c), cam.to_canvas((0, 0, -1200), c)
    lox, hix, loy, hiy = c.viewport
    assert loy < want[1] < hiy and abs(want[1] - flat[1]) > 20, (want, flat)   # inside the box; y = 0 would miss
    got = _resolve_camera_steps([{"camera": [0, -1200]}], proj)[0]["_cam"]
    assert got == (min(max(round(want[0]), lox), hix), round(want[1]))

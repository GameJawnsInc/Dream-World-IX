"""Which way is up on screen (``editor.screenframe``).

A facing byte and a compass point are WORLD directions; "south faces the viewer" is true only while the
camera is not turned, and real fields ship cameras turned by up to 169 degrees. The form said
"0=south (toward the camera)" on every field. This module measures the mapping through the build's own
projection, and these tests hold it to three independent witnesses:

* the offline layout probe's COMPASS table, which finds the same answer by sampling 3600 directions;
* the heading read straight off the camera's matrix;
* the projection itself: the direction it calls "up on screen" must project straight up.

Pure: no Qt, no game install.
"""
from __future__ import annotations

import importlib.util
import math
import os
import time
from pathlib import Path

import pytest

from ff9mapkit.editor import fieldrefs, screenframe as sf
from ff9mapkit.scene import cam as C
from ff9mapkit.scene import guide

_REPO = Path(__file__).resolve().parents[2]
_PROBE = _REPO / "tools" / "field_layout_probe.py"

YAWS = (0, -24, 24, 60, -90, 90, 135, -169, 180)
PITCHES = (30, 48, 70)
SPOTS = ((0.0, -1600.0), (900.0, -900.0), (-1200.0, -2200.0))


def _camera(yaw=0.0, pitch=48.0):
    return guide.make_camera(float(pitch), 4500.0, fov_x_deg=42.2, yaw_deg=float(yaw), range_wh=(384, 448))


def _off(a, b) -> float:
    """The angle between two bearings, 0..180."""
    return abs((a - b + 180.0) % 360.0 - 180.0)


@pytest.fixture(scope="module")
def probe():
    if not _PROBE.is_file():
        pytest.skip("the layout probe is a repo tool; an installed kit has none to compare with")
    spec = importlib.util.spec_from_file_location("field_layout_probe_for_tests", _PROBE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# =========================================================================== the three witnesses
@pytest.mark.parametrize("yaw", YAWS)
@pytest.mark.parametrize("pitch", PITCHES)
def test_the_frame_agrees_with_the_offline_probe(probe, yaw, pitch):
    """The probe SAMPLES 3600 directions through ``to_canvas`` and keeps the one nearest straight up;
    the frame SOLVES for it from two steps. Two methods, one projection, one answer -- to within the
    probe's own tenth-of-a-degree grain -- and the same word for each of the four cardinals."""
    cam = _camera(yaw, pitch)
    for at in SPOTS:
        fr = sf.frame_at(cam, *at)
        comp = probe.compass(cam, at)
        assert _off(fr.up_bearing(), comp["screen_up_world_deg"]) < 0.5, (yaw, pitch, at)
        theirs = {r["world"]: r["screen"] for r in comp["rows"]}
        mine = {name: sf.screen_word(fr.bearing(dx, dz)) for name, (dx, dz) in probe.WORLD_CARDINALS}
        assert mine == theirs, (yaw, pitch, at)


@pytest.mark.parametrize("yaw", YAWS)
@pytest.mark.parametrize("pitch", PITCHES)
def test_what_it_calls_up_projects_straight_up(yaw, pitch):
    cam = _camera(yaw, pitch)
    f = C.canvas_projector(cam)
    for x, z in SPOTS:
        fr = sf.frame_at(cam, x, z)
        ux, uz = fr.up_world()
        assert math.isclose(math.hypot(ux, uz), 1.0, abs_tol=1e-9)
        a, b = f(x, 0.0, z), f(x + ux * 5.0, 0.0, z + uz * 5.0)      # five units that way, for real
        assert b[1] < a[1], "its 'up' goes DOWN the picture"
        assert abs(b[0] - a[0]) < 0.02 * (a[1] - b[1]) + 1e-6, "its 'up' is not vertical on the picture"


@pytest.mark.parametrize("yaw", YAWS)
@pytest.mark.parametrize("pitch", PITCHES)
def test_the_field_frame_is_the_cameras_own_heading(yaw, pitch):
    """Under the picture's centre line perspective leans nothing, so the frame there is the camera's
    turn alone -- the heading its matrix holds (the world direction its forward axis runs along the
    floor). The start is well off to one side on purpose: the walk to the centre line is the subject."""
    cam = _camera(yaw, pitch)
    r = cam.Rf()
    heading = math.degrees(math.atan2(r[2][0], r[2][2])) % 360.0
    fr = sf.field_frame(cam, (700.0, -1300.0))
    assert _off(fr.up_bearing(), heading) < 0.05, (yaw, pitch)
    assert _off(fr.up_bearing(), yaw % 360.0) < 0.05, "make_camera's yaw IS the heading"


def test_the_centre_line_is_reached_and_is_under_the_middle_of_the_picture():
    cam = _camera(-24)
    spot = sf.axis_spot(cam, 900.0, -900.0)
    assert spot is not None
    middle = cam.centerOffset[0] + cam.range[0] / 2.0
    assert abs(C.canvas_projector(cam)(spot[0], 0.0, spot[1])[0] - middle) < 0.05


# =========================================================================== why ONE frame per field
def test_a_plain_room_leans_at_its_sides_and_the_field_frame_does_not():
    """THE REASON the Workspace asks for one frame per field. At the side of a plain, unturned room
    "straight up on screen" really is a dozen degrees off north (perspective), so a compass turned by
    the frame AT a row would hand out 9 where the author meant 0. Under the centre line it is 0."""
    cam = _camera(0)
    at_the_side = sf.frame_at(cam, 1200.0, -1600.0)
    assert abs(at_the_side.turn()) > 10.0, "the lean this test exists for is gone -- re-measure"
    whole_field = sf.field_frame(cam, (1200.0, -1600.0))
    assert abs(whole_field.turn()) < 0.01 and not whole_field.turned()
    assert [whole_field.facing_word(f) for f in (0, 64, 128, 192)] == ["down", "left", "up", "right"]


@pytest.mark.parametrize("yaw,word", [(0, "north"), (-12, "north"), (20, "north"), (-24, "north-west"),
                                      (24, "north-east"), (60, "north-east"), (-90, "west"), (90, "east"),
                                      (180, "south"), (-169, "south")])
def test_turned_means_the_word_is_no_longer_north(yaw, word):
    fr = sf.field_frame(_camera(yaw), (0.0, -1200.0))
    assert fr.up_word() == word
    assert fr.turned() is (word != "north"), "it would say (or hide) 'up on screen is north'"


def test_on_a_quarter_turned_camera_south_is_not_toward_the_viewer():
    """The sentence the old form printed on every field, checked on a field where it is false."""
    fr = sf.field_frame(_camera(-90), (0.0, -1200.0))
    assert fr.facing_word(0) == "left" and fr.facing_word(64) == "up"
    assert fr.facing_word(192) == "down", "on this camera EAST faces the viewer"


# =========================================================================== no answer, never a guess
def test_a_spot_behind_the_camera_has_no_frame():
    """The projection divides by |depth|: a spot behind the camera's plane comes back MIRRORED, and a
    mirrored frame would name the opposite of every direction with a straight face."""
    cam = _camera(0)
    assert sf.frame_at(cam, 0.0, -1600.0) is not None
    assert sf.frame_at(cam, 0.0, -20000.0) is None


def test_a_field_frame_falls_back_but_never_invents():
    cam = _camera(0)
    assert sf.field_frame(cam, None) is not None, "no middle to ask near: the origin will do"
    assert sf.field_frame(cam, (0.0, -20000.0)) is None, "behind the camera there is nothing to say"


def test_an_edge_on_floor_has_no_up():
    fr = sf.ScreenFrame((1.0, 0.0), (2.0, 0.0))          # east and north land on one line: no height
    assert fr.up_world() is None and fr.up_bearing() is None and fr.up_word() is None
    assert fr.turned() is False


# =========================================================================== the field's cameras
def test_a_synthesized_camera_is_read_the_way_the_build_reads_it(tmp_path):
    cams = sf.field_cameras({"camera": {"pitch": 48.0, "distance": 4500, "fov": 42.2, "yaw": -60}}, tmp_path)
    assert len(cams) == 1
    assert _off(sf.field_frame(cams[0], (0.0, -900.0)).up_bearing(), 300.0) < 0.05


def test_a_borrowed_camera_file_is_read(tmp_path):
    (tmp_path / "camera.bgx").write_text(C.format_bgx_camera(_camera(135)), encoding="utf-8")
    cams = sf.field_cameras({"camera": {"borrow": "camera.bgx"}}, tmp_path)
    assert len(cams) == 1
    assert _off(sf.field_frame(cams[0], (0.0, -900.0)).up_bearing(), 135.0) < 0.5, \
        "a .bgx keeps the matrix as Int16: the same camera to half a degree"


def test_several_cameras_are_counted_and_the_first_is_the_frame(tmp_path):
    data = {"camera": [{"pitch": 48.0, "yaw": 0}, {"pitch": 48.0, "yaw": 90}, {"pitch": 40.0, "yaw": 180}]}
    cams = sf.field_cameras(data, tmp_path)
    assert len(cams) == 3
    fr = sf.field_frame(cams[0], (0.0, -900.0), cameras=len(cams))
    assert fr.cameras == 3 and not fr.turned()


@pytest.mark.parametrize("data", [
    {}, {"camera": None}, {"camera": {}}, {"camera": {"borrow": "not_here.bgx"}},
    {"camera": {"distance": 4500}},                     # no pitch and no borrow: the build refuses it
    {"camera": {"pitch": "steep"}}, {"camera": "yes"}, {"camera": {"borrow": "../../outside.bgx"}},
    None, [],
])
def test_no_readable_camera_is_no_cameras(tmp_path, data):
    assert sf.field_cameras(data, tmp_path) == []


def test_only_the_camera_table_is_handed_to_the_build(tmp_path):
    """A field half-typed everywhere else still has a camera: nothing but ``camera`` is passed on."""
    data = {"camera": {"pitch": 48.0}, "npc": "not a list", "flag": [{"name": 3}], "walkmesh": 7}
    assert len(sf.field_cameras(data, tmp_path)) == 1


def test_the_signature_moves_with_the_table_and_with_the_borrowed_file(tmp_path):
    p = tmp_path / "camera.bgx"
    p.write_text(C.format_bgx_camera(_camera(0)), encoding="utf-8")
    data = {"camera": {"borrow": "camera.bgx"}}
    first = sf.camera_signature(data, tmp_path)
    assert sf.camera_signature(data, tmp_path) == first
    stamp = time.time() + 5.0
    os.utime(p, (stamp, stamp))
    assert sf.camera_signature(data, tmp_path) != first, "a re-extracted camera would never be re-read"
    assert sf.camera_signature({"camera": {"pitch": 48.0}}, tmp_path) \
        != sf.camera_signature({"camera": {"pitch": 48.0, "yaw": 5}}, tmp_path)
    assert sf.camera_signature({"camera": {"borrow": "gone.bgx"}}, tmp_path)[1] == (("gone.bgx", None),)


# =========================================================================== one vocabulary
def test_a_facing_byte_and_its_bearing_round_trip():
    assert [sf.facing_bearing(f) for f in (0, 64, 128, 192)] == [180.0, 270.0, 0.0, 90.0]
    for f in range(256):
        assert sf.facing_from_bearing(sf.facing_bearing(f)) == f
        dx, dz = sf.facing_vector(f)
        b = math.radians(sf.facing_bearing(f))
        assert math.isclose(dx, math.sin(b), abs_tol=1e-9) and math.isclose(dz, math.cos(b), abs_tol=1e-9)


def test_a_bearing_snaps_to_a_step_and_wraps():
    assert sf.facing_from_bearing(180.0, 16) == 0 and sf.facing_from_bearing(179.0, 16) == 0
    assert sf.facing_from_bearing(190.0, 16) == 0 and sf.facing_from_bearing(193.0, 16) == 16
    assert sf.facing_from_bearing(-90.0) == 64 and sf.facing_from_bearing(630.0) == 64
    assert sf.facing_from_bearing(179.4) == 0, "255.57 rounds to 256, which is 0 -- never the number 256"


def test_the_card_and_the_compass_name_a_number_the_same_way():
    """``fieldrefs.facing_word`` (the card, the room map) IS the screenframe vocabulary. It was its own
    table rounded with round(), which sends 16 to 'south' and 48 to 'west': halves went to the EVEN
    neighbour, so two numbers a step apart on either side of a boundary could swap."""
    for f in range(256):
        assert fieldrefs.facing_word(f) == sf.world_word(sf.facing_bearing(f))
        assert fieldrefs.facing_vector(f) == sf.facing_vector(f)
    assert [fieldrefs.facing_word(f) for f in (0, 32, 64, 96, 128, 160, 192, 224)] == [
        "south", "south-west", "west", "north-west", "north", "north-east", "east", "south-east"]
    assert [fieldrefs.facing_word(f) for f in (16, 48, 80, 112)] == [
        "south-west", "west", "north-west", "north"], "a half goes clockwise, every time"


def test_the_eight_words_cover_the_circle():
    assert [sf.screen_word(d) for d in (0, 45, 90, 135, 180, 225, 270, 315, 360)] == list(sf.SCREEN_WORDS) + ["up"]
    assert sf.screen_word(22.4) == "up" and sf.screen_word(22.5) == "up-right" and sf.screen_word(-10) == "up"
    assert sf.world_word(337.5) == "north" and sf.world_word(337.4) == "north-west"

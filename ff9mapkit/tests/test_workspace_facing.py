"""The facing compass, the window-tail dropdown, and "up on screen" on the room map.

* FACING WAS A NUMBER 0-255 with the help "0=south (toward the camera)" -- true only while the camera
  is not turned, and the mistake authors make most is a row facing the wrong way. It is a compass now:
  up on the dial is up on SCREEN (the field's camera, measured), the letters show where north is, a
  click at the bottom faces the viewer on every camera, and the words say both.
* WINDOW TAIL WAS FREE TEXT with eleven legal codes the author had to know. A dropdown now, in words,
  that still writes the bare code.
* THE ROOM MAP IS NORTH-UP, and on a turned camera that is not screen-up: it draws which way is, and
  the card says so in a sentence.

Offscreen is sound for all of it: the fences are numbers, words, links, widget relations and pixel
COLOUR (never a text width). The pictures are judged natively by ``gui_snap form:facing insp:turned``.
"""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtCore import QPoint, QPointF, Qt                                     # noqa: E402
from PySide6.QtGui import QColor                                                   # noqa: E402
from PySide6.QtTest import QTest                                                   # noqa: E402
from PySide6.QtWidgets import QApplication, QComboBox, QFormLayout, QLabel, QLineEdit, QPushButton   # noqa: E402

from ff9mapkit.content import text as kit_text                                     # noqa: E402
from ff9mapkit.editor import forms, screenframe as sf, theme                        # noqa: E402
from ff9mapkit.scene import guide                                                  # noqa: E402
from ff9mapkit.workspace import anim, facingdial, forms_qt, roomsketch, style      # noqa: E402

_M = "T"
_TOML = '''
[field]
name = "T"
id = 30100
area = 11

[camera]
%s

[walkmesh]
quad = [[-600, 400], [1800, 400], [1800, -1800], [-600, -1800]]

[player]
spawn = [0, -400]
face = 128

[[npc]]
name = "bob"
preset = "vivi"
pos = [0, 0]
face = 0

[[npc]]
name = "ann"
preset = "vivi"
pos = [1100, -900]
face = 64

[[prop]]
prop = "barrel"
pos = [-400, -1200]
face = 192

[[chest]]
pos = [600, -300]
item = ["Potion", 1]
'''
# THE ROOM IS OFF TO ONE SIDE of the camera's axis on purpose (its middle is at x = 600): measured AT its
# middle, perspective would lean "up on screen" several degrees off the camera's real heading. The
# Workspace must walk to the picture's centre line first; a room centred under the camera cannot tell.
PLAIN = "pitch = 48.0"
TURNED = "pitch = 48.0\nyaw = -60"
UNREADABLE = 'borrow = "not_on_this_machine.bgx"'


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(scope="module")
def pal():
    return theme.derive(dict(theme.pick_palette("dark")))


def _pump(app, n=6):
    for _ in range(n):
        app.processEvents()


def _frame(yaw=0.0):
    cam = guide.make_camera(48.0, 4500.0, fov_x_deg=42.2, yaw_deg=float(yaw), range_wh=(384, 448))
    return sf.field_frame(cam, (0.0, -900.0))


def _off(a, b) -> float:
    return abs((a - b + 180.0) % 360.0 - 180.0)


@pytest.fixture
def dial(app, pal):
    d = facingdial.FacingDial(pal)
    d.resize(d.sizeHint())
    d.show()
    _pump(app)
    yield d
    d.close()


def _click(d, where, mods=Qt.KeyboardModifier.NoModifier):
    QTest.mouseClick(d, Qt.MouseButton.LeftButton, mods, where if isinstance(where, QPoint) else where.toPoint())


def _edge(d, side) -> QPoint:
    """A point just inside one edge of the ring: 'top', 'right', 'bottom' or 'left' OF THE DIAL."""
    c, r = d._ring()
    dx, dy = {"top": (0, -1), "right": (1, 0), "bottom": (0, 1), "left": (-1, 0)}[side]
    return QPointF(c.x() + dx * (r - 3), c.y() + dy * (r - 3)).toPoint()


# =========================================================================== the dial alone
def test_without_a_camera_north_is_up_and_a_click_gives_the_round_number(dial):
    got = []
    dial.picked.connect(got.append)
    for side, face in (("bottom", 0), ("left", 64), ("top", 128), ("right", 192)):
        _click(dial, _edge(dial, side))
        assert dial.face() == face, side
    assert got == [0, 64, 128, 192]
    assert not dial.screen_up() and dial.up() == 0.0
    assert "North is up." in dial.toolTip()


@pytest.mark.parametrize("yaw", [-24, 60, -90, 135, 180])
def test_on_a_turned_camera_the_bottom_of_the_dial_faces_the_viewer(dial, yaw):
    """The point of the control. The frame is the witness, not the dial: the facing a bottom click
    hands out must project straight DOWN the picture -- to the half-step a byte can hold."""
    fr = _frame(yaw)
    dial.set_frame(fr)
    _click(dial, _edge(dial, "bottom"))
    assert fr.facing_word(dial.face()) == "down"
    assert _off(fr.facing_bearing(dial.face()), 180.0) < 1.5
    assert dial.face() != 0, "on this camera 'toward the viewer' is not south"
    for side, word in (("top", "up"), ("left", "left"), ("right", "right")):
        _click(dial, _edge(dial, side))
        assert fr.facing_word(dial.face()) == word, side
    assert dial.screen_up() and "up on screen" in dial.toolTip()


@pytest.mark.parametrize("yaw", [-24, 60, -90])
def test_a_click_on_a_letter_still_gives_the_round_number(dial, yaw):
    """The dial snaps to the SCREEN's eight directions and to the world's sixteen points both, so
    the author who wants plain south clicks the S and gets 0 -- not 255."""
    dial.set_frame(_frame(yaw))
    _c, r = dial._ring()
    for bearing, face in ((180.0, 0), (270.0, 64), (0.0, 128), (90.0, 192), (225.0, 32)):
        _click(dial, dial._spot(bearing, r - 2))
        assert dial.face() == face, (yaw, bearing)


def test_the_snap_points():
    assert facingdial.snap_points(0.0) == [i * 22.5 for i in range(16)], "a plain camera: sixteen, no more"
    turned = facingdial.snap_points(300.0)
    assert len(turned) == 24 and 300.0 in turned and 120.0 in turned, "...plus the screen's eight"
    assert facingdial.nearest_point(118.0, 300.0) == 120.0 and facingdial.nearest_point(114.0, 300.0) == 112.5
    assert facingdial.nearest_point(359.0, 0.0) == 0.0, "the nearest point across the wrap is north"


def test_shift_gives_any_angle(dial):
    c, r = dial._ring()
    off_a_point = QPointF(c.x() - 4.0, c.y() + (r - 3))          # a little west of straight down
    _click(dial, off_a_point)
    assert dial.face() == 0, "unshifted, it snaps"
    _click(dial, off_a_point, Qt.KeyboardModifier.ShiftModifier)
    assert dial.face() not in (0, None) and dial.face() < 16, "shifted, it is the angle under the pointer"


def test_the_centre_names_no_direction(dial):
    got = []
    dial.picked.connect(got.append)
    c, _r = dial._ring()
    _click(dial, c)
    assert got == [] and dial.face() is None
    assert dial.face_at(QPointF(c.x(), c.y())) is None


def test_a_drag_turns_it_and_says_so_once_per_change(dial):
    got = []
    dial.picked.connect(got.append)
    QTest.mousePress(dial, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, _edge(dial, "bottom"))
    QTest.mouseMove(dial, _edge(dial, "left"))
    QTest.mouseMove(dial, _edge(dial, "left"))
    QTest.mouseRelease(dial, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, _edge(dial, "left"))
    assert got == [0, 64]


def test_only_a_byte_is_a_facing(dial):
    for bad in (256, -1, True, "64", None, 3.0):
        dial.set_face(64)
        dial.set_face(bad)
        assert dial.face() is None, bad
    dial.set_face(255)
    assert dial.face() == 255


def test_the_letters_turn_with_the_camera(dial):
    c, r = dial._ring()
    assert dial._spot(0.0, r).y() < c.y() and abs(dial._spot(0.0, r).x() - c.x()) < 0.01, "north up"
    dial.set_frame(_frame(-90))                          # up on screen is WEST
    n, w = dial._spot(0.0, r), dial._spot(270.0, r)
    assert n.x() > c.x() + r * 0.9, "north is now at the RIGHT of the dial"
    assert w.y() < c.y() - r * 0.9, "...and west at the top"


def _ink(d, colour) -> list:
    """The pixels of ``d`` painted (close to) ``colour``, as ``(x, y)``."""
    img = d.grab().toImage()
    want = QColor(colour)
    out = []
    for y in range(img.height()):
        for x in range(img.width()):
            c = img.pixelColor(x, y)
            if abs(c.red() - want.red()) + abs(c.green() - want.green()) + abs(c.blue() - want.blue()) < 40:
                out.append((x / d.devicePixelRatioF(), y / d.devicePixelRatioF()))
    return out


def test_the_needle_is_the_focus_token_and_points_where_the_row_looks_on_screen(dial, pal, app):
    assert _ink(dial, pal["focus"]) == [], "a needle with no facing"
    c, _r = dial._ring()
    dial.set_face(0)
    _pump(app)
    south = _ink(dial, pal["focus"])
    assert len(south) > 30
    assert sum(y for _x, y in south) / len(south) > c.y() + 4, "south, north up: the needle points DOWN"
    dial.set_frame(_frame(-90))                          # on this camera south is LEFT on screen
    _pump(app)
    turned = _ink(dial, pal["focus"])
    assert sum(x for x, _y in turned) / len(turned) < c.x() - 4, "the needle did not turn with the camera"


def test_the_dial_follows_the_text_size(dial):
    assert dial.sizeHint().width() == facingdial.SIZE == dial.sizeHint().height()
    dial.set_scale(150)
    assert dial.sizeHint().width() == style.scale_px(facingdial.SIZE, 150) > facingdial.SIZE
    dial.set_scale(100)
    assert dial.sizeHint().width() == facingdial.SIZE


def test_the_dial_is_a_pointer_shortcut_with_a_name(dial):
    assert dial.focusPolicy() == Qt.FocusPolicy.NoFocus, "the number box is the keyboard's way in"
    assert dial.accessibleName() == "Facing compass"
    assert dial.accessibleDescription().startswith("Not set.")
    dial.set_face(64)
    assert dial.accessibleDescription().startswith("Facing 64.")


# =========================================================================== the form
def _form(app, pal, spec, entity, screen=None):
    w, getters = forms_qt.build_form(spec, forms.entity_to_values(spec, entity), pal, screen=screen)
    w.resize(700, w.sizeHint().height())
    w.show()
    _pump(app)
    return w, getters


def _named(w, cls, name):
    return next(x for x in w.findChildren(cls) if x.accessibleName() == name)


def _words(w):
    return next(x for x in w.findChildren(QLabel) if x.objectName() == "facingWords")


@pytest.mark.parametrize("spec,label", [(forms.NPC_SPEC, "Facing"), (forms.CHEST_SPEC, "Facing"),
                                        (forms.PROP_SPEC, "Facing"), (forms.PLAYER_SPEC, "Spawn facing")])
def test_every_facing_field_is_a_box_with_a_compass(app, pal, spec, label):
    """THE CALL SITES. Four specs hold a facing; each must be the FACING kind and draw the dial."""
    assert [f.kind for f in spec if f.key == "face"] == [forms.FACING]
    w, getters = _form(app, pal, spec, {"face": 64})
    dials = w.findChildren(facingdial.FacingDial)
    assert len(dials) == 1 and dials[0].face() == 64
    box = _named(w, QLineEdit, label)
    assert box.text() == "64" and getters["face"]() == "64"
    assert box.sizePolicy().horizontalPolicy() == box.sizePolicy().Policy.Fixed, "a box for 192, not a sentence"
    w.close()


def test_typing_moves_the_needle_and_a_click_fills_the_box(app, pal):
    w, getters = _form(app, pal, forms.NPC_SPEC, {"name": "bob", "face": 0})
    box, d = _named(w, QLineEdit, "Facing"), w.findChild(facingdial.FacingDial)
    box.setText("192")
    assert d.face() == 192 and _words(w).text() == "east"
    _click(d, _edge(d, "left"))
    assert box.text() == "64" and getters["face"]() == "64"
    assert forms.build_entity(forms.NPC_SPEC, forms_qt.read(getters))["face"] == 64
    box.setText("")
    assert d.face() is None and _words(w).text() == "" and "face" not in forms.build_entity(
        forms.NPC_SPEC, forms_qt.read(getters))
    w.close()


def test_a_bad_facing_is_refused_in_the_form_and_draws_no_needle(app, pal):
    w, _g = _form(app, pal, forms.NPC_SPEC, {"name": "bob", "face": 0})
    clean = w.validate()
    for bad in ("300", "-1", "north"):
        _named(w, QLineEdit, "Facing").setText(bad)
        assert w.validate() == clean + 1, bad
        assert w.findChild(facingdial.FacingDial).face() is None and _words(w).text() == ""
    w.close()


def test_the_words_name_the_screen_only_when_a_camera_was_read():
    assert forms_qt.facing_words("0") == "south" and forms_qt.facing_words("224") == "south-east"
    assert forms_qt.facing_words("0", _frame(0)) == "south · down on screen"
    assert forms_qt.facing_words("0", _frame(-90)) == "south · left on screen"
    assert forms_qt.facing_words("192", _frame(-90)) == "east · down on screen"
    for nothing in ("", "  ", "300", "x"):
        assert forms_qt.facing_words(nothing, _frame(0)) == ""
    cam = guide.make_camera(48.0, 4500.0, fov_x_deg=42.2, yaw_deg=0.0, range_wh=(384, 448))
    several = sf.field_frame(cam, (0.0, -900.0), cameras=3)
    assert forms_qt.facing_words("0", several) == "south · down on screen (camera 1 of 3)"


def test_a_form_given_a_frame_turns_its_compass_and_one_given_none_does_not(app, pal):
    w, _g = _form(app, pal, forms.NPC_SPEC, {"name": "bob", "face": 0}, screen=_frame(-90))
    d = w.findChild(facingdial.FacingDial)
    assert d.screen_up() and _off(d.up(), 270.0) < 0.1 and _words(w).text() == "south · left on screen"
    w.close()
    w, _g = _form(app, pal, forms.NPC_SPEC, {"name": "bob", "face": 0})
    assert not w.findChild(facingdial.FacingDial).screen_up() and _words(w).text() == "south"
    w.close()


# --------------------------------------------------------------------------- window tail
def test_the_tail_choices_are_the_builds_own_set():
    assert set(forms.TAIL_CHOICES) == set(kit_text.TAIL_CODES)
    assert len(forms.TAIL_CHOICES) == len(set(forms.TAIL_CHOICES)) == len(kit_text.TAIL_CODES)
    assert set(forms.TAIL_LABELS) == set(forms.TAIL_CHOICES)
    for code, label in forms.TAIL_LABELS.items():
        assert label.endswith(f"({code})"), "a row that hides its code teaches nothing about the file"


@pytest.mark.parametrize("spec,default", [(forms.NPC_SPEC, "UPR"), (forms.EVENT_SPEC, "UPR"),
                                          (forms.CHOICE_SPEC, "UPR"), (forms.CHEST_SPEC, "DEFT")])
def test_every_tail_field_is_the_dropdown(app, pal, spec, default):
    """THE CALL SITES. Four specs hold a tail; each is the dropdown, and its first row names the
    code the build uses when the key is left out (DEFT for a chest's centered box, UPR for speech)."""
    f = next(x for x in spec if x.key == "tail")
    assert f.kind == forms.ENUM and f.choices == forms.TAIL_CHOICES
    w, getters = _form(app, pal, spec, {})
    combo = _named(w, QComboBox, "Window tail")
    assert not combo.isEditable()
    assert combo.itemText(0) == f"Default: {forms.TAIL_LABELS[default]}" and combo.itemData(0) == ""
    assert [combo.itemData(i) for i in range(1, combo.count())] == list(forms.TAIL_CHOICES)
    assert combo.itemText(1 + forms.TAIL_CHOICES.index("LOC")) == "Lower center (LOC)"
    assert getters["tail"]() == "" and "tail" not in forms.build_entity(spec, forms_qt.read(getters))
    combo.setCurrentIndex(combo.findData("LOLF"))
    assert getters["tail"]() == "LOLF", "the file takes the CODE, never the words on the row"
    w.close()


def test_a_tail_the_build_would_refuse_is_shown_and_refused(app, pal):
    w, getters = _form(app, pal, forms.NPC_SPEC, {"name": "bob", "tail": "sideways"})
    combo = _named(w, QComboBox, "Window tail")
    assert combo.currentData() == "sideways" and combo.currentText() == "sideways", \
        "a dropdown that cannot show a value saves it away silently"
    assert w.validate() >= 1
    with pytest.raises(ValueError):
        forms.build_entity(forms.NPC_SPEC, forms_qt.read(getters))
    w.close()


def test_an_enum_with_no_labels_reads_as_it_did(app, pal):
    """The labels are opt-in: the [[surface]] dropdowns keep their bare words and "(not set)"."""
    w, _g = _form(app, pal, forms.SURFACE_SPEC, {"footstep": "alt"})
    combo = _named(w, QComboBox, "Footstep")
    assert combo.itemText(0) == forms_qt.ENUM_UNSET
    assert [combo.itemText(i) for i in range(1, combo.count())] == list(forms.SURFACE_FOOTSTEPS)
    w.close()


# =========================================================================== the Workspace
def _open(app, tmp_path, camera):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.shell import Workspace, _apply_app_theme
    anim.set_enabled(False)
    p = pick_palette("dark")
    _apply_app_theme(app, p)
    w = Workspace(p)
    w.resize(1500, 800)
    w.show()
    path = tmp_path / "T.field.toml"
    path.write_text(_TOML % camera, encoding="utf-8")
    assert w.open_field(str(path))
    w.tabs.setCurrentWidget(w.editor_page)
    _pump(app)
    return w


@pytest.fixture(params=[PLAIN, TURNED, UNREADABLE], ids=["plain", "turned", "unreadable"])
def any_win(app, tmp_path, request):
    w = _open(app, tmp_path, request.param)
    w.camera_kind = request.param
    yield w
    w._maybe_prompt_unsaved = lambda **_kw: True
    w.close()


@pytest.fixture
def turned_win(app, tmp_path):
    w = _open(app, tmp_path, TURNED)
    yield w
    w._maybe_prompt_unsaved = lambda **_kw: True
    w.close()


@pytest.fixture
def plain_win(app, tmp_path):
    w = _open(app, tmp_path, PLAIN)
    yield w
    w._maybe_prompt_unsaved = lambda **_kw: True
    w.close()


def _select(win, app, key):
    win._goto_tree_section(_M, key.split(":")[0])
    if ":" in key:
        win._select_object(_M, key)
    _pump(app)


def _mounted(win):
    lay = win.doc_host_lay
    return next(lay.itemAt(i).widget() for i in range(lay.count())
                if lay.itemAt(i).widget() is not None
                and isinstance(lay.itemAt(i).widget().layout(), QFormLayout))


def test_the_editor_hands_the_fields_camera_to_the_compass(any_win, app):
    """THE CALL SITE in the shell: the dial of a mounted form is turned to THIS field's camera --
    and with a camera that cannot be read it is north-up and silent about the screen, never a guess."""
    _select(any_win, app, "npc:0")
    form = _mounted(any_win)
    d = form.findChild(facingdial.FacingDial)
    said = _words(form).text()
    if any_win.camera_kind == TURNED:
        assert d.screen_up() and _off(d.up(), 300.0) < 0.1
        assert said.startswith("south · ") and said.endswith(" on screen") and "down on screen" not in said
    elif any_win.camera_kind == PLAIN:
        assert d.screen_up() and _off(d.up(), 0.0) < 0.01 and said == "south · down on screen"
    else:
        assert not d.screen_up() and d.up() == 0.0 and said == "south"


def test_every_row_of_a_field_gets_the_same_compass(plain_win, app):
    """ann stands at the side of a plain room, where perspective leans "up on screen" a dozen degrees
    off north. Her compass must not lean with it: a click at the bottom is 0, as it is for bob."""
    for key in ("npc:0", "npc:1"):
        _select(plain_win, app, key)
        d = _mounted(plain_win).findChild(facingdial.FacingDial)
        assert _off(d.up(), 0.0) < 0.01, key
        _click(d, _edge(d, "bottom"))
        assert _named(_mounted(plain_win), QLineEdit, "Facing").text() == "0", key
    assert abs(sf.frame_at(plain_win._field_cams(_M)[0], 1100.0, -900.0).turn()) > 8.0, \
        "the lean this test exists for is gone -- re-measure"


def test_a_compass_pick_is_saved_as_the_number(turned_win, app):
    _select(turned_win, app, "npc:0")
    form = _mounted(turned_win)
    d = form.findChild(facingdial.FacingDial)
    _click(d, _edge(d, "bottom"))
    picked = int(_named(form, QLineEdit, "Facing").text())
    next(b for b in turned_win.doc_scroll.footer().findChildren(QPushButton) if b.text() == "Save").click()
    _pump(app)
    assert turned_win._doc(_M).data["npc"][0]["face"] == picked != 0


def test_the_spawn_facing_gets_it_too(turned_win, app):
    _select(turned_win, app, "player")
    form = _mounted(turned_win)
    d = form.findChild(facingdial.FacingDial)
    assert d.face() == 128 and d.screen_up()
    assert _words(form).text().startswith("north · ") and " on screen" in _words(form).text()


def test_the_room_map_marks_up_on_screen_only_on_a_turned_camera(any_win, app):
    _select(any_win, app, "npc:0")
    sk = any_win.insp_sketch
    assert sk.isVisible() or not sk.isHidden()
    body = any_win.insp_body.text()
    if any_win.camera_kind == TURNED:
        assert sk.screen_mark_rect() is not None
        assert any_win._sketch_screen == "Up on screen is north-west on this map."
        assert any_win._sketch_screen in body, "the mark's sentence is not on the card under the map"
        assert any_win._sketch_screen in sk.accessibleDescription()
    else:
        assert sk.screen_mark_rect() is None and any_win._sketch_screen == ""
        assert "Up on screen" not in body and "Up on screen" not in sk.accessibleDescription()


def test_the_screen_mark_keeps_to_its_own_strip(turned_win, app):
    """It sits under the N mark, clear of the floor: the strip is widened for an arrow that turns."""
    _select(turned_win, app, "npc:0")
    sk = turned_win.insp_sketch
    box = sk.screen_mark_rect()
    assert 0 <= box.left() and box.right() <= sk.width() and 0 <= box.top() and box.bottom() <= sk.height()
    assert box.left() >= sk.width() - sk._gutter() - 1.0, "the arrow reaches out over the room"
    for m in sk.marks():
        q = sk.mark_pos(m)
        assert q is None or q.x() < box.left(), "a row's mark stands under the screen mark"


def test_the_screen_mark_points_where_up_on_screen_is_on_the_map(turned_win, app):
    """Up on screen is north-WEST on this camera: the arrow runs left and up the map."""
    _select(turned_win, app, "npc:0")
    sk = turned_win.insp_sketch
    _c, _half, (vx, vy), _glyph = sk._screen_mark()
    ux, uz = sk.screen().up_world()
    assert (vx, vy) == (ux, -uz), "the map's +z is UP; the widget's y runs down"
    assert vx < -0.5 and vy < -0.3


def test_a_blender_scene_beside_the_field_owns_the_camera(app, tmp_path):
    """At build time a scene.toml's [camera] replaces the field's. The compass must read the camera
    the build will ship, not the one in the file the form happens to be editing."""
    scene = ("[camera]", "pitch = 48.0", "yaw = 90", "")
    (tmp_path / "T.scene.toml").write_text(chr(10).join(scene), encoding="utf-8")
    w = _open(app, tmp_path, PLAIN)
    try:
        assert _off(w._screen_frame(_M).up_bearing(), 90.0) < 0.1
    finally:
        w._maybe_prompt_unsaved = lambda **_kw: True
        w.close()


def test_the_card_says_where_a_row_faces_on_screen(any_win, app):
    _select(any_win, app, "npc:0")
    body = any_win.insp_body.text()
    if any_win.camera_kind == UNREADABLE:
        assert "facing south" in body and "on screen)" not in body
    elif any_win.camera_kind == PLAIN:
        assert "facing south (down on screen)" in body
    else:
        fr = any_win._screen_frame(_M)
        assert f"facing south ({fr.facing_word(0)} on screen)" in body and fr.facing_word(0) != "down"
    _select(any_win, app, "player")
    body = any_win.insp_body.text()
    assert ("facing north" in body) and (("on screen)" in body) is (any_win.camera_kind != UNREADABLE))


def test_the_map_tooltip_says_it_too(turned_win, app):
    _select(turned_win, app, "npc:0")
    sk = turned_win.insp_sketch
    bob = next(m for m in sk.marks() if m.key == "npc:0")
    said = roomsketch.mark_words(bob, sk.screen())
    assert said.endswith(" on screen)") and "facing south (" in said
    assert roomsketch.mark_words(bob) .endswith("facing south"), "no camera, no claim"


def test_a_camera_edit_is_picked_up_without_reopening(turned_win, app):
    """The cameras are cached per camera TABLE: an edit to it must be seen on the next ask."""
    assert turned_win._screen_frame(_M).turned()
    cams = turned_win._field_cams(_M)
    assert turned_win._field_cams(_M) is cams, "the camera was resolved twice for one table"
    turned_win._doc(_M).data["camera"]["yaw"] = 0
    assert not turned_win._screen_frame(_M).turned()
    turned_win._doc(_M).data["camera"] = {"borrow": "gone.bgx"}
    assert turned_win._screen_frame(_M) is None


def test_the_open_forms_compass_follows_the_text_size_and_the_theme(turned_win, app):
    """The form is not rebuilt by either change and the dial is painted, so it has to be TOLD."""
    _select(turned_win, app, "npc:0")
    d = _mounted(turned_win).findChild(facingdial.FacingDial)
    try:
        turned_win._apply_text_scale(150)
        assert d.sizeHint().width() == style.scale_px(facingdial.SIZE, 150)
    finally:
        turned_win._apply_text_scale(100)
    assert d.sizeHint().width() == facingdial.SIZE
    light = theme.pick_palette("light")
    try:
        turned_win.retheme(light)
        assert d._pal["focus"] == theme.derive(dict(light))["focus"]
    finally:
        turned_win.retheme(theme.pick_palette("dark"))

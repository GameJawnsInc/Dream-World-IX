"""Fences for what the Cutscene tab's stage and scene list take room for: the key names only the
marks the stage draws now (it named all eight over an empty stage, and "too close" with nothing to
drag); the "not drawn" note stands at the stage's top with the drawing fitted below it (it was
painted across the walls, dots and names); and the scene list is as wide as what it holds (200 px
at every text size), never narrower than its buttons, never against the author's own drag.

Behaviour and colour here; the pixel claims (the note clear of every dot and name, the list's
width, the counter whole) are in the native run of tests/test_cutscene_squeeze.py.
"""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtGui import QColor                              # noqa: E402
from PySide6.QtWidgets import QApplication                    # noqa: E402

from ff9mapkit.editor.theme import derive, pick_palette      # noqa: E402
from ff9mapkit.workspace import cutscenedoc                  # noqa: E402
from ff9mapkit.workspace.cutscenedoc import (                 # noqa: E402
    BOARD_KEY, KEY_STALL, KEY_TAGS, KEY_TOO_CLOSE, STAGE_KEY, CutsceneDoc)
from tests.test_cutscenedoc import FIELD_TOML, _shown        # noqa: E402

_LOST = FIELD_TOML.replace('walk = "altar"', 'walk = "far_door"')


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def doc(app):
    d = CutsceneDoc(pick_palette("dark"))
    yield d
    d.hide()
    d.instruments.setParent(None)


@pytest.fixture(autouse=True)
def _deterministic_qt_teardown(qt_drain):
    yield
    for w in QApplication.topLevelWidgets():
        for t in ("_restage_timer", "_rail_timer", "_balance_timer"):
            try:
                tm = getattr(w, t, None)
                if tm is not None:
                    tm.stop()
            except RuntimeError:
                pass
    qt_drain()


def _settle():
    QApplication.processEvents()
    QApplication.processEvents()


def _words(doc):
    return [w for _s, _t, w in doc.stage_key._items]


# ============================================================================================
# 5: the key names what is drawn
# ============================================================================================
def test_every_key_entry_says_which_marks_it_stands_for():
    for _shape, _tok, words in STAGE_KEY + BOARD_KEY + (KEY_STALL, KEY_TOO_CLOSE):
        assert KEY_TAGS.get(words), f"{words!r}: the key cannot tell whether the stage draws it"


def test_the_key_follows_what_the_stage_draws(doc, tmp_path):
    _shown(doc, tmp_path)
    assert doc.stage_key._items == doc.key_items()
    assert "drag to move" not in _words(doc) and "too close" not in _words(doc), "nothing selected: nothing to drag"
    assert "a walk" in _words(doc) and "in the scene" in _words(doc)
    doc._on_step_select(0)                             # the walk: its target becomes a handle
    assert _words(doc)[-2:] == ["drag to move", "too close"]
    doc._on_step_select(0)                             # (a second click folds the selection)
    assert "drag to move" not in _words(doc)
    for words in _words(doc):                          # each named mark is on the stage now
        assert set(KEY_TAGS[words]) & doc.canvas.drawn_tags, words


def test_an_empty_stage_has_an_empty_key(doc, tmp_path):
    bare = ('[field]\nid = 4003\nname = "GLEN"\narea = 11\n\n'
            '[[cutscene]]\nsteps = [ { say = "Dusk." } ]\n')
    _shown(doc, tmp_path, toml=bare)
    assert doc.canvas._empty, "premise: nothing to stage"
    assert doc.stage_key._items == (), f"the key names marks over an empty stage: {_words(doc)}"


def test_the_storyboards_key_and_a_stall_follow_the_stage_too(doc, tmp_path):
    _shown(doc, tmp_path)
    doc.board_btn.setChecked(True)
    _settle()
    assert set(_words(doc)) <= {w for _s, _t, w in BOARD_KEY} and "now" in _words(doc)
    doc.board_btn.setChecked(False)
    _settle()
    doc._verdicts = [{"scene": 0, "step": 0, "actor": "Cid", "a": (0, 400), "b": (2000, 2000),
                      "text": "step 0 stalls"}]
    doc._paint_verdicts()
    assert _words(doc)[0] == "stalls here"
    doc._verdicts = []
    doc._paint_verdicts()
    assert "stalls here" not in _words(doc)


def test_the_drag_handle_in_the_key_is_the_handles_own_colour(doc, tmp_path):
    """The key painted the grip square in the accent; the stage draws it in the text colour."""
    _shown(doc, tmp_path)
    doc._on_step_select(0)
    handle = next(it for it in doc.canvas._scene.items() if it.data(0) == "handle")
    pen = (handle.childItems() or [handle])[0].pen().color().name()
    tok = next(t for _s, t, w in STAGE_KEY if w == "drag to move")
    assert pen == QColor(derive(doc.pal)[tok]).name()


# ============================================================================================
# 6: the note stands at the top, and the drawing fits below it
# ============================================================================================
def _note(doc):
    return next(it for it in doc.canvas._scene.items() if it.data(0) == "unresolved")


def test_the_not_drawn_note_is_docked_and_the_fit_leaves_it_a_band(doc, tmp_path):
    _shown(doc, tmp_path, toml=_LOST, w=1000, h=520)
    c = doc.canvas
    note = _note(doc)
    assert note in c._docked
    band = c._docked_band()
    assert band > note.boundingRect().height() * 0.9, "the band is not as tall as the note"
    c._fit()
    _settle()
    vt = c.viewportTransform()
    at = note.deviceTransform(vt).map(note.boundingRect().topLeft())
    assert abs(at.x() - c._k(8)) <= 1 and abs(at.y() - c._k(6)) <= 1, "the note is not at the stage's top-left"
    room = c._drawn_rect                               # the room as drawn (the stage's rect has the band too)
    assert room is not None and c._scene.sceneRect().top() < room.top(), "the band is not in the stage's rect"
    top = vt.map(room.topLeft()).y()
    assert top >= band - 1, f"the drawing starts at {top}, inside the note's {band} px band"


def test_a_wrapped_note_gets_a_band_of_all_its_lines(doc, tmp_path):
    """On a narrow stage the note wraps; the drawing fits below its last line, not its first."""
    _shown(doc, tmp_path, toml=_LOST, w=760, h=620)
    c = doc.canvas
    c._fit()
    _settle()
    note = _note(doc)
    assert "\n" in note.text(), f"premise: the note wraps on this stage: {note.text()!r}"
    vt = c.viewportTransform()
    bottom = note.deviceTransform(vt).mapRect(note.boundingRect()).bottom()
    top = vt.map(c._drawn_rect.topLeft()).y()
    assert top >= bottom - 1, f"the drawing starts at {top}, under the note's last line at {bottom}"
    # the band itself holds every line (the fit's margin alone hid a one-line band on this stage)
    assert c._docked_band() >= bottom, f"the band is {c._docked_band()} px, the note paints to {bottom}"


def test_the_note_stays_at_the_top_through_a_pan(doc, tmp_path):
    _shown(doc, tmp_path, toml=_LOST)
    c = doc.canvas
    c.horizontalScrollBar().setValue(c.horizontalScrollBar().value() + 40)
    c.verticalScrollBar().setValue(c.verticalScrollBar().value() + 40)
    c._decollide_labels()                              # (the pass a pan's settle runs)
    note = _note(doc)
    at = note.deviceTransform(c.viewportTransform()).map(note.boundingRect().topLeft())
    assert abs(at.y() - c._k(6)) <= 1


def test_a_stage_with_nothing_docked_fits_as_it_did(doc, tmp_path):
    _shown(doc, tmp_path)
    c = doc.canvas
    assert c._docked == [] and c._docked_band() == 0
    assert not [it for it in c._scene.items() if it.data(0) == "unresolved"]


def test_the_empty_stages_message_is_not_docked(doc, tmp_path):
    """It stands in the middle of an empty stage, as before: only a note ABOUT a drawing docks."""
    bare = ('[field]\nid = 4003\nname = "GLEN"\narea = 11\n\n'
            '[[cutscene]]\nsteps = [ { say = "Dusk." } ]\n')
    _shown(doc, tmp_path, toml=bare)
    assert doc.canvas._empty and doc.canvas._docked == []


# ============================================================================================
# 7: the scene list's width
# ============================================================================================
def test_the_scene_list_never_takes_its_buttons_width_away(doc, tmp_path):
    _shown(doc, tmp_path)
    floor, want = doc.rail_need()
    assert doc._rail_col.minimumWidth() == floor
    assert floor >= doc.dup_scene_btn.sizeHint().width() + doc.del_scene_btn.sizeHint().width()
    assert want >= floor


def test_the_scene_list_grows_for_a_long_name_up_to_its_share(doc, tmp_path):
    named = FIELD_TOML.replace("requires_scenario = 100\n",
                               'requires_scenario = 100\nname = "' + "A very long scene name " * 6 + '"\n')
    _shown(doc, tmp_path, toml=named, w=3200)          # (offscreen fonts make the steps' own floor wide)
    _settle()
    total = sum(doc._hsplit.sizes())
    assert doc._hsplit.sizes()[0] == max(doc.rail_need()[0], int(total * doc.RAIL_SHARE)), doc._hsplit.sizes()


def test_the_authors_drag_of_the_handle_is_kept(doc, tmp_path):
    _shown(doc, tmp_path)
    _settle()
    total = sum(doc._hsplit.sizes())
    doc._hsplit.setSizes([total // 2, total - total // 2])
    _settle()
    dragged = doc._hsplit.sizes()[0]
    assert dragged != doc.rail_need()[1], "premise: the drag is to a width of the author's own"
    doc._hsplit.splitterMoved.emit(dragged, 1)         # (what a drag of the handle sends)
    doc._fit_rail()
    doc.rail.setCurrentRow(1)                          # another scene: the list is filled again
    doc.resize(doc.width() + 60, doc.height())
    _settle()
    assert abs(doc._hsplit.sizes()[0] - dragged) <= 2, "a re-render took the author's width back"


def test_a_resize_and_the_text_size_fit_the_list_again(doc, tmp_path):
    _shown(doc, tmp_path)
    _settle()
    calls = []
    doc._fit_rail = lambda: calls.append(1)            # (an instance attribute over the method)
    doc.resize(doc.width() + 80, doc.height())
    _settle()
    assert calls, "a resize did not fit the list"
    calls.clear()
    doc.set_scale(125)
    _settle()
    assert calls, "a text-size change did not fit the list"


def test_the_storyboards_counter_says_its_note_in_the_tooltip(doc, tmp_path):
    _shown(doc, tmp_path, w=1000, h=420)
    doc.board_btn.setChecked(True)
    _settle()
    _settle()
    pos = doc.board_pos
    assert isinstance(pos, cutscenedoc.widgets.ElideLabel)
    if pos.fullText().endswith("its steps only"):
        assert "too short" in pos.toolTip()
    assert pos.minimumWidth() > 0, "the count itself must never go to '...'"

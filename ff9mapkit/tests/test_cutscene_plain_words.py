"""Fences for the Cutscene tab saying things in an author's words: a scene with a beat says where in
the story it plays (scenes were told apart only by numbers); More options names its fields plainly,
the file's forms in the tooltips; the on-screen preview is as tall as the lines it shows (it stood five
lines over a one-line sentence); the stage's axis line uses the words the steps use ("north"); and a
line that prints a cast member's name but is given to nobody has a button that gives it to them.

Behaviour and words only, so offscreen is sound.
"""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication                   # noqa: E402

from ff9mapkit.editor.theme import pick_palette              # noqa: E402
from ff9mapkit.workspace import cutscenescan as cs, forms_qt  # noqa: E402
from ff9mapkit.workspace.behaviordoc import StageCanvas      # noqa: E402
from ff9mapkit.workspace.cutscenedoc import COMPASS_WORDS, CutsceneDoc, CutsceneStage   # noqa: E402
from tests.test_cutscenedoc import FIELD_TOML, _fed          # noqa: E402

_PLACES = (FIELD_TOML.replace("requires_scenario = 100\n", "requires_scenario = 2550\n", 1)
           .replace("requires_scenario = 300\n", 'requires_scenario = "dali"\nname = "The bridge"\n', 1))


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


# ============================================================================================
# 8: a beat says where in the story it plays
# ============================================================================================
def test_the_beat_table_names_the_place_of_a_beat():
    assert cs.beat_place(2500) == cs.beat_place(2550) == cs.beat_place("2550") == "Ice Cavern"
    assert cs.beat_place("dali") == "Dali"
    assert cs.beat_place(100) == "", "before the first place: nothing to name"
    assert cs.beat_place("no such place") == cs.beat_place(None) == ""


def test_an_unnamed_scene_leads_with_its_place_and_keeps_its_number(doc, tmp_path):
    assert _PLACES.count("2550") == 1 and '"dali"' in _PLACES, "premise"
    _fed(doc, tmp_path, _PLACES)
    first, second = doc.rail.item(0).text().split("\n"), doc.rail.item(1).text().split("\n")
    assert first == ["#0 · Ice Cavern", "beat 2550 · 3 steps"], first
    assert second[0] == "#1 · The bridge" and second[1].startswith("beat 2600 ·"), \
        "a named scene leads with its name; its second line has the beat's number, not the place again"
    assert doc.scene_gate.text() == "plays at beat 2550 (Ice Cavern), once"
    assert "Ice Cavern" in doc.rail.item(0).toolTip()


def test_a_beat_before_every_place_reads_as_before(doc, tmp_path):
    _fed(doc, tmp_path)                                # beats 100 and 300
    assert doc.rail.item(0).text().split("\n")[0] == "#0 · beat 100"
    assert doc.scene_gate.text() == "plays at beat 100, once"


# ============================================================================================
# 9: More options in plain words
# ============================================================================================
def test_more_options_names_its_fields_plainly(doc, tmp_path):
    _fed(doc, tmp_path)
    doc._edit_step(2)                                  # a line
    ed = doc.editor
    label = {k: lab.text() for k, (lab, _c) in ed._extra_rows.items()}
    assert label["window"] == "Window slot" and "0-7" in ed.x_window.toolTip()
    assert label["tail"] == "Bubble pointer"
    assert label["duration"] == "Closes itself after (30 = 1 s)", "frames, said in seconds"
    assert label["signal"] == "Ends a signal wait (+ or a number)"
    assert "Wait for the text signal" in ed.x_signal.toolTip()
    for words in label.values():                       # the file's own tags stay in the tooltips
        assert "[" not in words and "(frames)" not in words, words


# ============================================================================================
# 10: the preview is as tall as the lines it shows
# ============================================================================================
def _box(ed):
    return ed.say_preview.box


def test_the_preview_is_as_tall_as_its_lines(doc, tmp_path):
    _fed(doc, tmp_path)
    doc._edit_step(2)                                  # Cid: "Made it to the altar." -- two lines shown
    box = _box(doc.editor)
    assert box.toPlainText().count("\n") == 1, f"premise: {box.toPlainText()!r}"
    assert box.fit_height() == box.height() == box.maximumHeight()
    two = box.height()
    doc.editor.value_text.setPlainText("One.\nTwo.\nThree.\nFour.")
    assert box.toPlainText().count("\n") + 1 >= 5, "premise: the name line and four lines"
    assert box.height() > two, "the box did not grow with its lines"
    doc.editor.value_text.setPlainText("\n".join(f"Line {i}." for i in range(20)))
    lo, hi = doc.editor.TEXT_LINES
    assert box._lines == hi, f"twenty lines ask for {box._lines} lines, not the most, {hi}"
    doc.editor.value_text.setPlainText("")
    assert box._lines == lo, "(empty) is one line: the box keeps its floor"


def test_a_forms_preview_keeps_its_constant_height(app):
    """The fit is the Cutscene editor's own: a field form's preview is in a nested form, which relies on a
    constant height (forms_qt's own note)."""
    from PySide6.QtWidgets import QLineEdit
    edit = QLineEdit()
    panel = forms_qt._wrap_preview_panel(edit, edit.text, 30)
    edit.setText("short")
    assert panel.box._lines == forms_qt.PREVIEW_LINES


# ============================================================================================
# 11: the axis line in the steps' own words
# ============================================================================================
def test_the_cutscene_stages_compass_says_north_as_the_steps_do(doc, tmp_path):
    pal = pick_palette("dark")
    assert CutsceneStage(pal)._compass.text() == COMPASS_WORDS
    assert "north" in COMPASS_WORDS and "+z" not in COMPASS_WORDS
    _fed(doc, tmp_path)
    turn = next(r for r in cs.ladder_rows(doc._raw, 0) if r.get("does") == "turns to face")
    assert turn["what"].startswith("north"), f"premise: the steps say north {turn}"
    assert StageCanvas(pal)._compass.text() != COMPASS_WORDS, "the Behavior tab's stage keeps its own"


# ============================================================================================
# 12: the Who note's fix is a button
# ============================================================================================
def test_a_line_given_to_nobody_has_a_button_that_gives_it(doc, tmp_path):
    _fed(doc, tmp_path)
    doc._edit_step(2)                                  # { say = "...", speaker = "Cid" }, no actor
    ed = doc.editor
    assert not ed.who_fix.isHidden() and ed.who_fix.text() == "Point it at Cid"
    assert not ed._who_box.isHidden()
    ed.who_fix.click()
    assert ed.actor.currentText() == "Cid"
    assert ed.who_note.isHidden() and ed.who_fix.isHidden() and ed._who_box.isHidden()
    doc._apply_step()
    assert doc._steps()[2].get("actor") == "Cid", doc._steps()[2]


def test_a_stranger_or_a_join_note_has_no_button(doc, tmp_path):
    _fed(doc, tmp_path)
    doc._edit_step(2)
    ed = doc.editor
    ed.x_speaker.setText("Old man")                    # nobody of the scene: no one to give it to
    assert not ed.who_note.isHidden() and ed.who_fix.isHidden()
    ed.x_speaker.setText("")
    assert ed._who_box.isHidden(), "nothing to say: the row takes no room"
    ed.actor.setEditText("Tam")                        # of the room, not the scene: the join note
    assert "not in this scene yet" in ed.who_note.text() and ed.who_fix.isHidden()
    assert not ed._who_box.isHidden()


def test_the_button_is_named_for_the_player_in_words(doc, tmp_path):
    toml = FIELD_TOML.replace('speaker = "Cid" }', 'speaker = "player" }')
    assert toml != FIELD_TOML
    _fed(doc, tmp_path, toml)
    doc.rail.setCurrentRow(0)
    if "player" not in doc.editor._cast_names:
        doc._add_cast("player")
    doc._edit_step(2)
    ed = doc.editor
    assert ed.who_fix.text() == "Point it at the player"
    assert ed.who_fix.accessibleName() == "Give this line to the player"

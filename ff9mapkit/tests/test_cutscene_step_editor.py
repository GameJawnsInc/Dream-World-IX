"""Fences for the Cutscene tab's step editor: it says when it holds changes the step does not, Esc
closes it, the Who row explains a name with nobody behind it, the dialogue box is as tall as its
text, a turn is one box, a wait reads in seconds, the help lines are an author's words -- and the
setup stage draws a walk along the route the build compiles.

Behaviour and words only, so offscreen is sound. The two width claims (the help line is one line and
the mark is whole at 150%) are in the native run of tests/test_cutscene_squeeze.py.
"""
from __future__ import annotations

import os
import tomllib

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtCore import Qt                                # noqa: E402
from PySide6.QtWidgets import QApplication                   # noqa: E402

from ff9mapkit.editor import forms                           # noqa: E402
from ff9mapkit.editor.theme import pick_palette              # noqa: E402
from ff9mapkit.workspace import cutscenedoc, cutscenescan as cs   # noqa: E402
from ff9mapkit.workspace.cutscenedoc import CutsceneDoc      # noqa: E402
from tests.test_cutscenedoc import FIELD_TOML, _fed, _focus_name, _focused_doc, _shown, _tags   # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def edits():
    return []


@pytest.fixture
def doc(app, edits):
    d = CutsceneDoc(pick_palette("dark"), on_edit=lambda member, label: edits.append(label))
    yield d
    d.hide()
    d.instruments.setParent(None)


@pytest.fixture(autouse=True)
def _deterministic_qt_teardown(qt_drain):
    """Widgets die parked, with the restage debounce disarmed (test_cutscenedoc's teardown)."""
    yield
    for w in QApplication.topLevelWidgets():
        try:
            t = getattr(w, "_restage_timer", None)
            if t is not None:
                t.stop()
        except RuntimeError:
            pass
    qt_drain()


def _settle():
    QApplication.processEvents()
    QApplication.processEvents()


def _steps(doc):
    return [dict(s) for s in doc._steps()]


# ============================================================================================
# "Not applied yet", and Esc
# ============================================================================================
_CHANGES = {
    "the value": lambda ed: ed.value_line.setText("192"),
    "who": lambda ed: ed.actor.setEditText("Cid"),
    "the step type": lambda ed: ed.set_kind("path"),   # (a kind that keeps "runs together": only the type changes)
    "runs together": lambda ed: ed.with_prev.setChecked(not ed.with_prev.isChecked()),
}


@pytest.mark.parametrize("what", sorted(_CHANGES))
def test_the_editor_says_not_applied_from_the_first_change(doc, tmp_path, what):
    """The editor holds what is typed until Apply, and nothing said so: the row above went on
    reading "north" while the box under it read "East", until some other gesture was refused."""
    _fed(doc, tmp_path)
    doc._edit_step(1)                                  # Mira turns to 128, with the walk before it
    ed = doc.editor
    assert ed.unapplied.isHidden(), "a step opens with nothing to apply"
    before = ed.typed_state()
    _CHANGES[what](ed)
    assert ed.typed_state() != before, "premise: the change is one the author can see"
    assert not ed.unapplied.isHidden(), f"{what} changed and the editor does not say so"
    assert ed.unapplied.fullText() == "Not applied yet" and ed.unapplied.property("state") == "warn"


def test_the_mark_goes_when_the_change_is_undone_or_applied(doc, tmp_path, edits):
    _fed(doc, tmp_path)
    doc._edit_step(1)
    ed = doc.editor
    ed.value_line.setText("192")
    assert not ed.unapplied.isHidden()
    ed.value_line.setText("128")                       # typed back to what the step holds
    assert ed.unapplied.isHidden(), "nothing differs any more"
    ed.value_line.setText("64")
    n = len(edits)
    ed.apply_btn.click()
    assert len(edits) == n + 1 and doc._steps()[1]["turn"] == 64
    assert ed.unapplied.isHidden(), "what is shown is now applied"
    ed.value_line.setText("0")                         # changes, dropped with Close ...
    ed.close_btn.click()
    doc._edit_step(2)                                  # ... and another step opens: it has none
    assert ed.unapplied.isHidden(), "the mark of the step closed before is on this one"


def test_a_lines_text_and_its_more_options_count_as_changes(doc, tmp_path):
    _fed(doc, tmp_path)
    doc._edit_step(2)                                  # Cid's line
    ed = doc.editor
    assert ed.unapplied.isHidden()
    ed.value_text.setPlainText("Made it.")
    assert not ed.unapplied.isHidden()
    ed.value_text.setPlainText("Made it to the altar.")
    assert ed.unapplied.isHidden()
    for change in (lambda: ed.x_speaker.setText("Old Cid"), lambda: ed.x_window.setText("2"),
                   lambda: ed.x_instant.setChecked(True), lambda: ed.x_hold.setChecked(True)):
        doc._close_editor()
        doc._edit_step(2)
        assert ed.unapplied.isHidden()
        change()
        assert not ed.unapplied.isHidden()


def test_a_new_step_is_not_applied_once_it_has_a_value_and_clean_again_after_apply(doc, tmp_path):
    _fed(doc, tmp_path)
    doc._edit_step(1)
    doc.editor.value_line.setText("64")                # a mark left showing ...
    doc._close_editor()
    doc._add_step()
    ed = doc.editor
    assert ed.unapplied.isHidden(), "a new step holds nothing yet (and the old step's mark is gone)"
    ed.value_text.setPlainText("Hello.")
    assert not ed.unapplied.isHidden()
    ed.apply_btn.click()                               # the step lands; the editor moves on, empty
    assert ed.unapplied.isHidden()


def test_esc_closes_a_step_with_nothing_to_lose(doc, tmp_path):
    _fed(doc, tmp_path)
    doc._edit_step(1)
    doc._escape_editor()
    assert doc.editor.scene is None, "Esc did not close a clean step"


def test_esc_on_a_step_with_changes_asks_once_and_drops_them_on_the_second(doc, tmp_path, edits):
    """A stray key must not throw typing away; Close, a deliberate click, still drops at once."""
    _fed(doc, tmp_path)
    before = _steps(doc)
    doc._edit_step(1)
    ed = doc.editor
    ed.value_line.setText("192")
    doc._escape_editor()
    assert ed.scene is not None, "one Esc dropped the typing"
    assert "Esc again" in ed.note.text() and ed.note.property("state") == "warn"
    assert ed.value_line.text() == "192"
    ed.value_line.setText("64")                        # the author goes on typing: the ask is over
    doc._escape_editor()
    assert ed.scene is not None, "a change after the ask must be asked about again"
    doc._escape_editor()
    assert ed.scene is None and _steps(doc) == before and not edits, "the second Esc drops, and only drops"
    doc._edit_step(1)
    ed.value_line.setText("192")
    ed.close_btn.click()                               # Close needs no second press
    assert ed.scene is None and _steps(doc) == before


def test_esc_cancels_an_armed_stage_pick_before_anything_else(doc, tmp_path):
    _shown(doc, tmp_path)
    doc._edit_step(0)                                  # the walk
    ed = doc.editor
    ed.pick_btn.click()
    assert ed.pick_btn.isChecked(), "premise: the pick is armed"
    doc._escape_editor()
    assert not ed.pick_btn.isChecked() and ed.scene is not None, "Esc cancels the pick, not the step"
    doc._escape_editor()
    assert ed.scene is None


def test_the_esc_key_itself_closes_the_step_and_puts_the_keyboard_back_on_its_row(doc, tmp_path):
    """The key, through Qt's own delivery: a shortcut scoped to the editor card (as Ctrl+Return is)."""
    from PySide6.QtTest import QTest
    _focused_doc(doc, tmp_path)
    doc._edit_step(1)
    _settle()
    ed = doc.editor
    ed.kind.setFocus()
    QTest.keyClick(ed.kind, Qt.Key.Key_Escape)
    _settle()
    assert ed.scene is None, "Esc did nothing with the focus in the editor"
    assert QApplication.focusWidget() is doc.ladder._rows[1], _focus_name()


# ============================================================================================
# Who, and a name with nobody behind it
# ============================================================================================
def test_the_speaker_note_says_whose_name_shows_and_that_nobody_is_behind_it():
    cast = ["Cid", "Mira"]
    said = cs.speaker_note("", "Cid", cast)
    assert said == 'Shown as "Cid" (Speaker name, under More options), but the window points at nobody.'
    stranger = cs.speaker_note("", "Old man", cast)
    assert stranger == ('Shown as "Old man" (Speaker name, under More options), but the window points '
                        "at nobody.")
    assert (cs.speaker_fix("", "Cid", cast), cs.speaker_fix("", "Old man", cast)) == ("Cid", ""), \
        "the button gives a line only to somebody of the scene"
    assert cs.speaker_fix("Mira", "Cid", cast) == "" and cs.speaker_fix("", "", cast) == ""
    assert len(said) < 100, "two lines at the largest text size, not three"
    assert cs.speaker_note("Cid", "Cid", cast) == "", "somebody says it: nothing to explain"
    assert cs.speaker_note("", "", cast) == cs.speaker_note("", None, cast) == ""
    assert cs.speaker_note(None, "  ", cast) == ""
    assert cs.speaker_fix("", "player", ["player"]) == "player"
    assert (cs.cast_words("player"), cs.cast_words("Tam")) == ("the player", "Tam")


def test_a_fix_button_for_the_player_reads_add_the_player(doc, tmp_path):
    toml = FIELD_TOML.replace('{ say = "Dusk falls over the glen." },',
                              '{ say = "Dusk falls over the glen." },\n  { turn = 64, actor = "Tam" },'
                              '\n  { animation = "nod", actor = "player" },')
    assert toml != FIELD_TOML
    _fed(doc, tmp_path, toml)
    doc.rail.setCurrentRow(1)
    names = [r.mend.accessibleName() for r in doc.ladder._rows if getattr(r, "mend", None) is not None]
    assert names == ["Add Tam to the scene", "Add the player to the scene"]


def test_the_who_row_explains_a_line_shown_with_a_name_but_given_to_nobody(doc, tmp_path):
    """The row reads "Cid says ..." and the editor's Who box stood empty over "leave blank for
    narration", with "Cid" two folds away under More options."""
    _fed(doc, tmp_path)
    doc._edit_step(2)                                  # { say = "...", speaker = "Cid" }
    ed = doc.editor
    assert ed.actor.currentText() == "" and ed.x_speaker.text() == "Cid", "premise"
    assert not ed.who_note.isHidden() and ed.who_note.text() == cs.speaker_note("", "Cid", ["Cid", "Mira"])
    assert ed.who_note.wordWrap(), "a sentence: it must wrap, not widen the editor"
    ed.actor.setEditText("Cid")                        # somebody says it now
    assert ed.who_note.isHidden()
    ed.actor.setEditText("")
    assert not ed.who_note.isHidden()
    ed.x_speaker.setText("")                           # no name either: plain narration
    assert ed.who_note.isHidden()
    ed.x_speaker.setText("Cid")
    assert not ed.who_note.isHidden()
    ed.set_kind("wait")                                # a step nobody speaks
    assert ed.who_note.isHidden()


def test_the_who_row_still_says_when_someone_joins_the_scene(doc, tmp_path):
    _fed(doc, tmp_path)
    doc._edit_step(2)
    ed = doc.editor
    ed.actor.setEditText("Tam")                        # of the room, not in this scene
    assert "is not in this scene yet" in ed.who_note.text()


# ============================================================================================
# the dialogue box
# ============================================================================================
def test_the_dialogue_box_is_as_tall_as_its_text_from_two_lines_to_nine(doc, tmp_path):
    """It opened at five lines for a one-line sentence, which put the preview and More options
    below the fold."""
    _shown(doc, tmp_path, stage=False)
    doc._edit_step(2)
    _settle()
    ed = doc.editor
    vt = ed.value_text
    assert ed.TEXT_LINES == (2, 9)
    line = vt.fontMetrics().lineSpacing()
    assert 2 * line < ed.text_box_height(2) < 3.5 * line, "two lines, with the frame and margins"
    assert vt.height() == ed.text_box_height(2), "one line of text: the two-line floor"
    for n, lines in ((1, 2), (2, 2), (3, 3), (5, 5), (9, 9), (20, 9), (4, 4), (1, 2)):
        vt.setPlainText("\n".join(f"line {k}" for k in range(n)))
        _settle()
        assert vt.minimumHeight() == vt.maximumHeight() == ed.text_box_height(lines), (n, lines)
    vt.setPlainText("word " * 400)                     # ONE line of text that wraps to many
    _settle()
    assert vt.height() == ed.text_box_height(9)


# ============================================================================================
# a turn is one box
# ============================================================================================
def test_a_turn_to_one_of_the_eight_directions_is_one_box(doc, tmp_path):
    """ "192" beside "East (192)" was two boxes for one value."""
    _fed(doc, tmp_path)
    doc._edit_step(1)                                  # Mira turns to 128
    ed = doc.editor
    assert ed.value_line.isHidden() and ed.choices.currentData() == 128
    assert ed.value_line.text() == "128", "the number is still the step's value"
    i = ed.choices.findData(192)
    ed.choices.setCurrentIndex(i)
    ed.choices.activated.emit(i)
    assert ed.value_line.isHidden() and ed.value_line.text() == "192"
    assert ed.read_step()["turn"] == 192


def test_another_angle_opens_the_number_box_and_a_direction_closes_it(doc, tmp_path):
    _fed(doc, tmp_path)
    doc._edit_step(1)
    ed = doc.editor
    assert ed.choices.itemText(ed.choices.count() - 1) == cutscenedoc.TURN_OTHER
    i = ed.choices.findData("other")
    ed.choices.setCurrentIndex(i)
    ed.choices.activated.emit(i)
    assert not ed.value_line.isHidden(), "the number box did not open"
    assert ed.value_line.text() == "128", "it opens holding the number so far"
    ed.value_line.setText("19")                        # on the way to 192: the box must not close
    assert not ed.value_line.isHidden() and ed.choices.currentData() == "other"
    ed.value_line.setText("192")                       # ... nor when what is typed IS a direction
    assert not ed.value_line.isHidden() and ed.choices.currentData() == 192
    ed.value_line.setText("100")
    assert ed.choices.currentData() == "other" and ed.read_step()["turn"] == 100
    i = ed.choices.findData(64)
    ed.choices.setCurrentIndex(i)
    ed.choices.activated.emit(i)                       # a direction picked: the box says it all again
    assert ed.value_line.isHidden() and ed.value_line.text() == "64"


def test_a_turn_to_any_other_angle_opens_with_its_number_showing(doc, tmp_path):
    toml = FIELD_TOML.replace("turn = 128", "turn = 100")
    assert toml != FIELD_TOML
    _fed(doc, tmp_path, toml)
    doc._edit_step(1)
    ed = doc.editor
    assert not ed.value_line.isHidden() and ed.value_line.text() == "100"
    assert ed.choices.currentData() == "other"
    assert ed.unapplied.isHidden(), "opening it changed nothing"


def test_a_new_turn_asks_for_a_direction_and_a_value_that_is_no_number_can_be_fixed(doc, tmp_path):
    _fed(doc, tmp_path)
    doc._edit_step(1)
    ed = doc.editor
    ed.value_line.setText("")
    assert ed.value_line.isHidden() and ed.choices.currentIndex() == 0
    assert ed.choices.currentText() == "Pick a direction…"
    ed.value_line.setText("left")                      # not a number: it has to be seen to be fixed
    assert not ed.value_line.isHidden() and ed.choices.currentData() == "other"
    i = ed.choices.findData("other")
    ed.choices.setCurrentIndex(i)
    ed.choices.activated.emit(i)                       # the number box is open by choice ...
    ed.set_kind("walk")                                # another kind: the one-line box is its value
    assert not ed.value_line.isHidden()
    ed.value_line.setText("")
    ed.set_kind("turn")                                # ... and a turn again starts from the direction box
    assert ed.value_line.isHidden()


# ============================================================================================
# a wait, in seconds
# ============================================================================================
@pytest.mark.parametrize("frames,said", [
    (30, "1 second (30 frames)"), (60, "2 seconds (60 frames)"), (45, "about 1.5 seconds (45 frames)"),
    (15, "about 0.5 seconds (15 frames)"), (29, "about 1 second (29 frames)"),
    (100, "about 3.3 seconds (100 frames)"), (1, "under a tenth of a second (1 frame)"),
    (0, "no time (0 frames)"), ("90", "3 seconds (90 frames)"),
])
def test_a_wait_reads_in_seconds_with_its_frames_beside_it(frames, said):
    assert cs.wait_words(frames) == said


@pytest.mark.parametrize("junk", ["", "soon", -30, True, None, 1.5, "1.5"])
def test_what_is_no_count_of_frames_has_no_seconds(junk):
    assert cs.wait_words(junk) == ""


def test_a_wait_row_says_seconds_and_a_half_typed_one_says_what_was_typed():
    raw = tomllib.loads(FIELD_TOML)
    rows = cs.ladder_rows(raw, 1)
    wait = next(r for r in rows if r["verb"] == "wait")
    assert (wait["does"], wait["what"]) == ("Wait", "1 second (30 frames)")
    raw["cutscene"][1]["steps"][wait["idx"]]["wait"] = "soon"
    assert cs.ladder_rows(raw, 1)[wait["idx"]]["what"] == "soon"


def test_the_wait_editor_says_what_the_number_typed_comes_to(doc, tmp_path):
    """The help line only said that 30 is about one second."""
    _fed(doc, tmp_path)
    doc._edit_step(1)
    ed = doc.editor
    ed.set_kind("wait")
    ed.value_line.setText("45")
    assert ed.hint.text() == "About 1.5 seconds (45 frames). The game runs about 30 frames a second."
    ed.value_line.setText("30")
    assert ed.hint.text().startswith("1 second (30 frames).")
    ed.value_line.setText("soon")
    assert ed.hint.text() == forms.STEP_HELP["wait"], "no number: the plain help line"
    ed.set_kind("walk")
    assert ed.hint.text() == forms.STEP_HELP["walk"]


# ============================================================================================
# the help lines
# ============================================================================================
_FILE_WORDS = ("(no value)", "dispose", "block until", "blocks until", "auto-route", "[[", "dismissed",
               "index", "txid", "waypoint", "gesture", "numeric", "fade-filter", "window id", "e.g.")


@pytest.mark.parametrize("kind", sorted(forms.STEP_HELP))
def test_a_steps_help_line_is_a_sentence_in_an_authors_words(kind):
    """ "dialogue text shown in a window (blocks until dismissed)", "the window id to dispose",
    "(no value) lift the open windows above a fade-filter panel" were the file format's."""
    line = forms.STEP_HELP[kind]
    assert line[0].isupper() and line.endswith("."), line
    assert not [w for w in _FILE_WORDS if w in line.lower()], line
    assert len(line) <= 190, "a hint, not a manual"


def test_the_two_lines_the_review_named_say_what_happens():
    assert forms.STEP_HELP["say"] == "What is said. The scene waits until the player closes the window."
    assert forms.STEP_HELP["walk"] == 'A named place, @player, or "x, z". Walks around walls and people.'


# ============================================================================================
# the setup stage draws the route
# ============================================================================================
def _floor(doc, tmp_path, toml=FIELD_TOML):
    _shown(doc, tmp_path, toml=toml)
    doc.load_floor(sync=True)
    return doc._floor_mesh


def test_the_setup_stage_draws_a_walk_along_the_route_the_build_compiles(doc, tmp_path):
    """The setup stage drew Cid's walk to the altar straight through the wall between them; the
    storyboard has always drawn the route around it."""
    from ff9mapkit import build
    _fed(doc, tmp_path)                                # (not shown: a shown tab reads the floor itself)
    straight = next(leg for leg in doc.canvas._model["legs"] if leg["step"] == 0)
    assert "route" not in straight and _tags(doc.canvas)["leg"] == 1, "no floor read yet: straight"
    doc.load_floor(sync=True)                          # the room's walls arrive, and the mesh with them
    mesh = doc._floor_mesh
    assert mesh is not None
    leg = next(leg for leg in doc.canvas._model["legs"] if leg["step"] == 0)
    a, b = leg["points"]
    assert build._segment_leaves_floor(mesh, a, b), "premise: the straight line crosses a wall"
    route = leg["route"]
    assert len(route) > 2 and tuple(route[0]) == tuple(a) and tuple(route[-1]) == tuple(b)
    assert not any(build._segment_leaves_floor(mesh, p, q) for p, q in zip(route, route[1:])), \
        "the drawn route crosses a wall"
    assert _tags(doc.canvas)["leg"] == len(route) - 1, "the stage did not redraw with the route"
    assert len(leg["points"]) == 2, "the leg keeps its straight start and target (the drag handle's)"
    doc._on_step_select(0)                             # every later draw keeps it: a selection ...
    assert _tags(doc.canvas)["leg"] == len(route) - 1, "selecting the step drew it straight again"
    doc._render()                                      # ... and a full render
    assert _tags(doc.canvas)["leg"] == len(route) - 1, "a render drew it straight again"


def test_the_setup_stage_and_the_storyboard_draw_the_same_route(doc, tmp_path):
    mesh = _floor(doc, tmp_path)
    raw = doc._merged()
    routes = cs.routed_walks(raw, tmp_path, mesh, 0)
    board = cs.storyboard(raw, tmp_path, mesh, 0)
    told = next(leg for beat in board["beats"] for leg in beat["legs"] if leg["step"] == 0)
    assert routes == {0: [tuple(p) for p in told["points"]]}


def test_a_walk_the_build_leaves_straight_and_a_scene_it_cannot_resolve_are_not_routed(doc, tmp_path):
    clear = FIELD_TOML.replace('walk = "altar"', "walk = [100, 420]")   # a few steps, no wall between
    mesh = _floor(doc, tmp_path, clear)
    assert cs.routed_walks(doc._merged(), tmp_path, mesh, 0) == {}
    assert "route" not in next(leg for leg in doc.canvas._model["legs"] if leg["step"] == 0)
    assert cs.routed_walks(doc._merged(), tmp_path, None, 0) == {}, "no floor, no routes"
    lost = tomllib.loads(FIELD_TOML.replace('walk = "altar"', 'walk = "nowhere_at_all"'))
    assert cs.routed_walks(lost, tmp_path, mesh, 0) == {}, "a name the build cannot resolve"
    assert cs.routed_walks(lost, tmp_path, mesh, 7) == {}, "a scene that is not there"


def test_an_authored_route_is_drawn_as_written(doc, tmp_path):
    """A route the author wrote (path) is theirs: never replaced by one the build would pick."""
    pathed = FIELD_TOML.replace('walk = "altar"', 'path = [[0, -150], "altar"]')
    assert pathed != FIELD_TOML
    mesh = _floor(doc, tmp_path, pathed)
    assert cs.routed_walks(doc._merged(), tmp_path, mesh, 0) == {}
    leg = next(leg for leg in doc.canvas._model["legs"] if leg["step"] == 0)
    assert "route" not in leg and leg["kind"] == "path"


def test_the_floor_lane_hands_back_the_mesh_or_nothing(tmp_path):
    from tests.test_cutscenedoc import _mesh_bytes
    p = tmp_path / "GLEN.field.toml"
    p.write_text(FIELD_TOML, encoding="utf-8")
    assert cs.load_floor_mesh(p) == ([], None), "no walkmesh beside the file"
    (tmp_path / "walkmesh.bgi").write_bytes(_mesh_bytes())
    edges, mesh = cs.load_floor_mesh(p)
    assert mesh is not None and edges == cs.floor_edges(mesh) == cs.load_floor(p)[0]
    assert cs.load_floor_mesh(tmp_path / "missing.field.toml") == ([], None)

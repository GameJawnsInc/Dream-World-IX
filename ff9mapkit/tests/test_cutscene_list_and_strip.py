"""Fences for the Cutscene tab's smaller fixes: a checked button looks checked (Settings, Storyboard,
Play and every other checkable quiet button), the storyboard strip says what happens and can play
itself, a step row answers more keys and can be dragged to another place, the stage key names
the marks the stage draws in the stage's own words, and Scene settings closes and names its beats.

Behaviour, words and colour, so offscreen is sound (colour is font-independent). Width claims are
in the native run of tests/test_cutscene_squeeze.py.
"""
from __future__ import annotations

import os
import tomllib

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtCore import QEvent, QMimeData, QPoint, QPointF, Qt   # noqa: E402
from PySide6.QtGui import QColor, QDragEnterEvent, QDragMoveEvent, QDropEvent, QKeyEvent   # noqa: E402
from PySide6.QtWidgets import QApplication                    # noqa: E402

from ff9mapkit.editor import forms                           # noqa: E402
from ff9mapkit.editor.theme import derive, pick_palette      # noqa: E402
from ff9mapkit.workspace import cutscenedoc, cutscenescan as cs   # noqa: E402
from ff9mapkit.workspace.cutscenedoc import CutsceneDoc      # noqa: E402
from tests.test_cutscenedoc import FIELD_TOML, _fed, _focus_name, _focused_doc, _shown   # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def edits():
    return []


@pytest.fixture
def doc(app, edits):
    d = CutsceneDoc(pick_palette("dark"), on_edit=lambda member, label: edits.append(label))
    d._member = "GLEN"                                 # (on_edit fires only for a member)
    yield d
    d.hide()
    d.instruments.setParent(None)


@pytest.fixture(autouse=True)
def _deterministic_qt_teardown(qt_drain):
    yield
    for w in QApplication.topLevelWidgets():
        for t in ("_restage_timer", "_play_timer"):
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


def _walks(doc):
    return [next(iter(k for k in s if k not in ("actor", "with_prev", "speaker"))) for s in doc._steps()]


# ============================================================================================
# 16: a checked button looks checked
# ============================================================================================
def _middle(btn):
    img = btn.grab().toImage()
    return img.pixelColor(img.width() // 2, 3).name(), img.pixelColor(1, img.height() // 2).name()


@pytest.mark.parametrize("theme", ["dark", "light", "mist", "solarized-light"])
def test_settings_and_storyboard_look_different_on_and_off(app, tmp_path, theme):
    """The two toggles measured the same fill and border on and off: the only way to learn the
    storyboard was on was to look for its strip."""
    from ff9mapkit.workspace import style
    pal = pick_palette(theme)
    d = CutsceneDoc(pal)
    d.setStyleSheet(style.qss(pal))
    try:
        _shown(d, tmp_path, stage=False)
        for btn in (d.settings_btn, d.board_btn):
            off = _middle(btn)
            btn.setChecked(True)
            _settle()
            on = _middle(btn)
            assert on[0] != off[0] and on[1] != off[1], f"{theme}: {btn.text()} looks the same on and off"
            assert QColor(on[0]) == QColor(derive(pal)["selection_bg"]), (theme, on)
            btn.setChecked(False)
            _settle()
    finally:
        d.hide()
        d.instruments.setParent(None)


def test_the_on_look_is_one_rule_for_every_checkable_quiet_button_and_reads_in_every_palette():
    """One rule, so Stage edit, Simulate, Show stock and the rest are fixed with these two. Its
    ink is text on selection_bg (4.5) and its edge is selection_rail (3.0 on the page)."""
    from ff9mapkit.editor.theme import THEMES, _contrast as contrast
    from ff9mapkit.workspace import style
    for name in THEMES:
        pal = derive(pick_palette(name))
        sheet = style.qss(pick_palette(name))
        rule = next(ln for ln in sheet.splitlines() if 'QPushButton[role="quiet"]:checked' in ln)
        assert pal["selection_bg"] in rule and pal["selection_rail"] in rule, (name, rule)
        assert contrast(pal["text"], pal["selection_bg"]) >= 4.5, name
        assert contrast(pal["selection_rail"], pal["bg"]) >= 3.0, name
        # after :hover (an ON button keeps its look under the pointer), before :pressed / :disabled
        order = [i for i, ln in enumerate(sheet.splitlines()) if 'QPushButton[role="quiet"]:' in ln]
        lines = sheet.splitlines()
        kinds = [lines[i].split('[role="quiet"]:')[1].split()[0] for i in order]
        assert kinds.index("hover") < kinds.index("checked") < kinds.index("pressed") < kinds.index("disabled"), kinds


# ============================================================================================
# 17: the storyboard strip
# ============================================================================================
def test_a_moment_nobody_speaks_in_says_what_happens():
    raw = tomllib.loads(FIELD_TOML)
    rows = cs.ladder_rows(raw, 0)
    assert cs.moment_words(rows, [0, 1]) == "Nobody speaks. Cid walks to altar. Mira turns to face north (128)."
    assert cs.moment_words(rows, [2]) == "Nobody speaks.", "a line is the strip's other face, never listed"
    assert cs.moment_words(cs.ladder_rows(raw, 1), [1]) == "Nobody speaks. Wait 1 second (30 frames)."
    assert cs.moment_words(rows, []) == "Nobody speaks."


def test_the_strip_says_the_moments_steps_where_it_said_no_line(doc, tmp_path):
    _shown(doc, tmp_path)
    doc.board_btn.setChecked(True)
    _settle()
    doc._show_beat(0)
    assert doc.board_say.text() == "Nobody speaks. Cid walks to altar. Mira turns to face north (128)."
    assert "no line" not in doc.board_say.text()
    doc._show_beat(1)
    assert "Made it to the altar." in doc.board_say.text()


def test_the_storyboard_notes_are_in_an_authors_words():
    raw = tomllib.loads(FIELD_TOML)
    for wmesh in (None, object()):
        notes = cs.storyboard(raw, ".", None, 0)["notes"] if wmesh is None else []
        for n in notes:
            assert (n[0].isupper() or n[0] == "@") and n.endswith("."), n
            assert not any(w in n for w in ("--", "[player]", "polyline", "compiler", "fiction", "ticks")), n


def test_play_steps_through_the_moments_and_stops_on_the_last(doc, tmp_path):
    _shown(doc, tmp_path)
    doc.board_btn.setChecked(True)
    _settle()
    beats = doc._board["beats"]
    assert len(beats) == 2, "premise"
    assert doc.board_play.text() == "Play" and not doc.board_play.isChecked()
    doc.board_play.setChecked(True)
    assert doc.board_play.text() == "Pause" and doc._play_timer.isActive()
    assert doc._beat_pos() == 0 and doc._play_timer.interval() == doc.moment_ms(0)
    doc._play_next()                                   # (the timer's own slot)
    assert doc._beat_pos() == 1, "Play did not go on to the next moment"
    assert not doc.board_play.isChecked() and doc.board_play.text() == "Play", "it stops on the last moment"
    assert not doc._play_timer.isActive()
    doc.board_play.setChecked(True)                    # at the end: Play starts over
    assert doc._beat_pos() == 0 and doc._play_timer.isActive()
    doc.board_btn.setChecked(False)                    # the strip goes: nothing plays
    assert not doc.board_play.isChecked() and not doc._play_timer.isActive()


def test_a_moment_with_a_line_is_held_long_enough_to_read_it(doc, tmp_path):
    _shown(doc, tmp_path)
    doc.board_btn.setChecked(True)
    _settle()
    base, per, most = doc.PLAY_MS
    assert doc.moment_ms(0) == base, "no line: the base time"
    assert doc.moment_ms(1) == base + per * len("Made it to the altar.")
    doc._board["beats"][1]["say"] = "word " * 400
    assert doc.moment_ms(1) == most, "a long line is held at most this long"
    assert doc.moment_ms(7) == base


def test_play_does_nothing_on_a_board_with_no_moments(doc, tmp_path):
    _shown(doc, tmp_path)
    doc.board_btn.setChecked(True)
    _settle()
    doc._board = {"error": "", "beats": [], "notes": []}
    doc.board_play.setChecked(True)
    assert not doc.board_play.isChecked() and not doc._play_timer.isActive()


# ============================================================================================
# 18: a step row's keys, and dragging a step
# ============================================================================================
def _key(row, key, mods=Qt.KeyboardModifier.NoModifier):
    from PySide6.QtTest import QTest
    QTest.keyClick(row, key, mods)
    _settle()


def test_delete_ctrl_d_and_alt_arrows_work_on_a_focused_row(doc, tmp_path, edits):
    _focused_doc(doc, tmp_path, w=1500)
    _settle()
    rows = doc.ladder._rows
    rows[0].setFocus()
    _settle()
    assert _walks(doc) == ["walk", "turn", "say"]
    _key(doc.ladder._rows[0], Qt.Key.Key_Down, Qt.KeyboardModifier.AltModifier)
    assert _walks(doc) == ["turn", "walk", "say"], "Alt+Down did not move the step down"
    assert QApplication.focusWidget() is doc.ladder._rows[1], _focus_name()
    _key(doc.ladder._rows[1], Qt.Key.Key_Up, Qt.KeyboardModifier.AltModifier)
    assert _walks(doc) == ["walk", "turn", "say"], "Alt+Up did not move it back"
    assert QApplication.focusWidget() is doc.ladder._rows[0], _focus_name()
    _key(doc.ladder._rows[0], Qt.Key.Key_Up, Qt.KeyboardModifier.AltModifier)
    assert _walks(doc) == ["walk", "turn", "say"], "the first step has nowhere up to go"
    n = len(edits)
    _key(doc.ladder._rows[0], Qt.Key.Key_D, Qt.KeyboardModifier.ControlModifier)
    assert _walks(doc) == ["walk", "walk", "turn", "say"] and len(edits) == n + 1, "Ctrl+D did not duplicate"
    assert QApplication.focusWidget() is doc.ladder._rows[1], "the keyboard goes to the copy"
    _key(doc.ladder._rows[1], Qt.Key.Key_Delete)
    assert _walks(doc) == ["walk", "turn", "say"] and len(edits) == n + 2, "Delete did not remove the step"
    assert QApplication.focusWidget() is doc.ladder._rows[1], "the keyboard stays on the list: the next step"
    doc.ladder._rows[2].setFocus()
    _settle()
    _key(doc.ladder._rows[2], Qt.Key.Key_Delete)       # the last step: the keyboard goes up one
    assert _walks(doc) == ["walk", "turn"] and QApplication.focusWidget() is doc.ladder._rows[1], _focus_name()


def test_the_row_keys_claim_their_shortcuts_and_nothing_else(app):
    row = cutscenedoc._StepRow(on_key=lambda k: None)
    for key, mods, want in ((Qt.Key.Key_Delete, Qt.KeyboardModifier.NoModifier, "delete"),
                            (Qt.Key.Key_D, Qt.KeyboardModifier.ControlModifier, "dup"),
                            (Qt.Key.Key_Up, Qt.KeyboardModifier.AltModifier, "move-up"),
                            (Qt.Key.Key_Down, Qt.KeyboardModifier.AltModifier, "move-down"),
                            (Qt.Key.Key_Up, Qt.KeyboardModifier.NoModifier, "up"),
                            (Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier, "enter"),
                            (Qt.Key.Key_D, Qt.KeyboardModifier.NoModifier, None),
                            (Qt.Key.Key_Delete, Qt.KeyboardModifier.ShiftModifier, None),
                            (Qt.Key.Key_Up, Qt.KeyboardModifier.ControlModifier, None)):
        ev = QKeyEvent(QEvent.Type.ShortcutOverride, key, mods)
        assert cutscenedoc._StepRow.row_key(ev) == want, (key, mods)
        QApplication.sendEvent(row, ev)
        assert ev.isAccepted() == (want is not None), f"{key} {mods}: a window shortcut must not take it"
    mute = cutscenedoc._StepRow()                      # a row with no key handler claims nothing
    ev = QKeyEvent(QEvent.Type.ShortcutOverride, Qt.Key.Key_Delete, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(mute, ev)
    assert not ev.isAccepted()


def test_a_read_only_list_ignores_the_editing_keys(app):
    lad = cutscenedoc.StepLadder(pick_palette("dark"))
    rows = cs.ladder_rows(tomllib.loads(FIELD_TOML), 0)
    lad.set_rows(rows)
    for key in ("delete", "dup", "move-up", "move-down"):
        lad._on_row_key(1, key)                        # no actions: nothing to call, nothing raised
    assert all(r.grip is None for r in lad._rows), "a read-only list has nothing to drag"


def test_the_row_tools_and_the_more_menu_name_their_keys(doc, tmp_path):
    _shown(doc, tmp_path, w=1500, stage=False)
    tips = {b.property("tool"): b.toolTip() for b in doc.ladder._rows[1].findChildren(cutscenedoc._RowTool)}
    assert "Alt+Up" in tips["↑"] and "Alt+Down" in tips["↓"] and "Ctrl+D" in tips["⧉"]
    assert "Delete" in tips["✕"] and "Enter" in tips["pencil"] and "drag" in tips["↑"]
    names = [b.accessibleName() for b in doc.ladder._rows[1].findChildren(cutscenedoc._RowTool)]
    assert "Move this step up — step 1" in names, "the accessible names keep their words"
    menu = [t for t, _cb, _on in doc.ladder.more_actions(1, 3)]
    assert [t.split("\t")[1] for t in menu] == ["Alt+Up", "Alt+Down", "Ctrl+D", "Delete"]


def test_move_step_to_moves_one_step_in_one_edit():
    raw = {"cutscene": [{"steps": [{"say": "a"}, {"say": "b"}, {"say": "c"}, {"say": "d"}]}]}
    assert cs.move_step_to(raw, 0, 0, 2) == "reorder cutscene steps"
    assert [s["say"] for s in raw["cutscene"][0]["steps"]] == ["b", "c", "a", "d"]
    cs.move_step_to(raw, 0, 3, 0)
    assert [s["say"] for s in raw["cutscene"][0]["steps"]] == ["d", "b", "c", "a"]
    with pytest.raises(IndexError):
        cs.move_step_to(raw, 0, 0, 4)


@pytest.mark.parametrize("i,gap,j", [(0, 0, 0), (0, 1, 0), (0, 2, 1), (0, 3, 2),
                                     (2, 0, 0), (2, 2, 2), (2, 3, 2), (1, 0, 0)])
def test_a_drop_lands_the_step_in_the_gap_it_was_dropped_in(i, gap, j):
    assert cutscenedoc.StepLadder.drop_target(i, gap) == j


def _mime(lad, i):
    m = QMimeData()
    m.setData(cutscenedoc.DRAG_MIME, f"{id(lad)}:{i}".encode())
    return m


def _drag(lad, kind, mime, y):
    p = QPoint(40, int(y))
    acts = Qt.DropAction.MoveAction
    btn, mods = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    ev = {"enter": lambda: QDragEnterEvent(p, acts, mime, btn, mods),
          "move": lambda: QDragMoveEvent(p, acts, mime, btn, mods),
          "drop": lambda: QDropEvent(QPointF(p), acts, mime, btn, mods)}[kind]()
    QApplication.sendEvent(lad, ev)
    return ev


def test_dragging_a_step_to_another_place_moves_it_in_one_edit(doc, tmp_path, edits):
    _shown(doc, tmp_path, w=1500, stage=False)
    _settle()
    lad = doc.ladder
    doc._on_step_select(0)
    rows = lad._rows
    below_last = rows[2].geometry().bottom() + 2
    mime = _mime(lad, 0)
    assert _drag(lad, "enter", mime, rows[0].geometry().center().y()).isAccepted()
    _drag(lad, "move", mime, rows[0].geometry().center().y())
    assert lad.drop_line_y() is None, "over its own place: no landing line"
    _drag(lad, "move", mime, below_last)
    assert lad._drop_gap == 3 and lad.drop_line_y() is not None, "the landing line under the last step"
    n = len(edits)
    _drag(lad, "drop", mime, below_last)
    assert _walks(doc) == ["turn", "say", "walk"], "the step did not land at the end"
    assert len(edits) == n + 1 and edits[-1] == "reorder cutscene steps", "one drag, one edit (one undo)"
    assert doc._selected_step == 2, "the selection goes with its step"
    assert lad._drop_gap is None and lad.drop_line_y() is None, "the line goes with the drop"


def test_a_drag_from_elsewhere_is_refused_and_a_drop_on_its_own_place_changes_nothing(doc, tmp_path, edits):
    _shown(doc, tmp_path, w=1500, stage=False)
    _settle()
    lad = doc.ladder
    other = QMimeData()
    other.setData(cutscenedoc.DRAG_MIME, b"12345:0")     # another list's step
    assert not _drag(lad, "enter", other, 10).isAccepted()
    junk = QMimeData()
    junk.setText("walk")
    assert not _drag(lad, "enter", junk, 10).isAccepted()
    n = len(edits)
    _drag(lad, "drop", _mime(lad, 1), lad._rows[1].geometry().center().y())
    assert len(edits) == n and _walks(doc) == ["walk", "turn", "say"]
    from PySide6.QtGui import QDragLeaveEvent
    _drag(lad, "enter", _mime(lad, 1), 5)               # (Qt hands a move only to a widget that took the enter)
    _drag(lad, "move", _mime(lad, 1), 5)
    assert lad._drop_gap == 0, "premise: the landing line is up, above the first step"
    QApplication.sendEvent(lad, QDragLeaveEvent())
    assert lad._drop_gap is None, "leaving the list takes the landing line away"


def test_the_grip_starts_a_drag_without_selecting_the_row(doc, tmp_path):
    from PySide6.QtTest import QTest
    _shown(doc, tmp_path, w=1500, stage=False)
    _settle()
    lad = doc.ladder
    started = []
    lad._exec_drag = lambda drag: started.append(bytes(drag.mimeData().data(cutscenedoc.DRAG_MIME)).decode())
    grip = lad._rows[1].grip
    assert grip is not None and grip.isVisible() and grip.width() > 0
    assert doc._selected_step is None
    QTest.mousePress(grip, Qt.MouseButton.LeftButton, pos=QPoint(2, 2))
    _settle()
    assert doc._selected_step is None, "pressing the grip selected the row (and rebuilt it under the drag)"
    QTest.mouseMove(grip, QPoint(2, 2 + QApplication.startDragDistance() + 4))
    _settle()
    assert started == [f"{id(lad)}:1"], started


def test_a_narrow_list_has_no_grips(doc, tmp_path):
    """A row too narrow for its tools is too narrow for the grip too: at 150% in a small window it
    cut a turn's "north (128)" down to "..." (render-caught). There the keys and the "..." menu move a
    step; the grip comes back when the list is wide again."""
    _shown(doc, tmp_path, w=1500, stage=False)
    lad = doc.ladder
    assert not lad._compact and all(r.grip.isVisible() for r in lad._rows)
    lad._compact = True
    lad._show_tool_sets()
    assert all(r.grip.isHidden() for r in lad._rows), "a narrow list still shows its grips"
    lad.set_rows(cs.ladder_rows(doc._merged(), 0))      # a rebuild while narrow: still none
    assert all(r.grip.isHidden() for r in lad._rows)
    lad._compact = False
    lad._show_tool_sets()
    assert all(not r.grip.isHidden() for r in lad._rows)


def test_a_list_of_one_step_has_no_grip(doc, tmp_path):
    one = FIELD_TOML.replace('  { turn = 128, actor = "Mira", with_prev = true },\n', "").replace(
        '  { say = "Made it to the altar.", speaker = "Cid" },\n', "")
    _fed(doc, tmp_path, one)
    assert len(doc.ladder._rows) == 1 and doc.ladder._rows[0].grip is None


def test_a_drag_under_a_dirty_step_editor_is_refused(doc, tmp_path, edits):
    _shown(doc, tmp_path, w=1500, stage=False)
    doc._edit_step(1)
    doc.editor.value_line.setText("64")
    n = len(edits)
    doc._move_step_to(1, 0)
    assert len(edits) == n and _walks(doc) == ["walk", "turn", "say"]
    assert "not applied" in doc.editor.note.text()


@pytest.mark.parametrize("sel,i,j,want", [(0, 0, 2, 2), (1, 0, 2, 0), (2, 0, 2, 1), (2, 2, 0, 0),
                                          (0, 2, 0, 1), (1, 2, 0, 2), (None, 0, 1, None)])
def test_the_selection_follows_its_step_through_a_drag(doc, tmp_path, sel, i, j, want):
    _fed(doc, tmp_path)
    doc._selected_step = sel
    doc._move_step_to(i, j)
    assert doc._selected_step == want


# ============================================================================================
# 19: the key and the stage say the same thing
# ============================================================================================
def test_the_stage_and_the_key_both_say_players_start(doc, tmp_path):
    _shown(doc, tmp_path)
    labels = [it.text() for it in doc.canvas._scene.items() if hasattr(it, "text") and callable(it.text)]
    assert "player's start" in labels and "player spawn" not in labels
    assert "player's start" in [w for _s, _t, w in cutscenedoc.STAGE_KEY]


def test_a_stall_on_the_stage_leads_the_key_in_the_stages_own_colour(doc, tmp_path):
    _shown(doc, tmp_path)
    assert cutscenedoc.KEY_STALL not in doc.stage_key._items
    doc._verdicts = [{"scene": 0, "step": 0, "actor": "Cid", "a": (0, 400), "b": (2000, 2000),
                      "text": "step 0 stalls"}]
    doc._paint_verdicts()
    assert doc.stage_key._items[0] == cutscenedoc.KEY_STALL, "the stall is not in the key"
    line = next(it for it in doc.canvas._scene.items() if it.data(0) == "verdict" and hasattr(it, "line"))
    assert line.pen().color().name() == QColor(doc.pal[cutscenedoc.KEY_STALL[1]]).name()
    doc.board_btn.setChecked(True)                     # the storyboard draws the stall too
    _settle()
    assert doc.stage_key._items[0] == cutscenedoc.KEY_STALL
    doc.board_btn.setChecked(False)
    doc._verdicts = []
    doc._paint_verdicts()
    assert cutscenedoc.KEY_STALL not in doc.stage_key._items, "a stall that is gone left the key"


def test_the_too_close_ring_is_in_the_key_in_the_guides_own_colour(app, tmp_path):
    doc = CutsceneDoc(pick_palette("light"))           # (light: its warn_text is not its warn)
    assert derive(doc.pal)["warn_text"] != doc.pal["warn"], "premise"
    _shown(doc, tmp_path)
    doc._on_step_select(0)                             # a walk selected: something to drag
    assert cutscenedoc.KEY_TOO_CLOSE in doc.stage_key._items
    i = doc.stage_key._items.index(cutscenedoc.KEY_TOO_CLOSE)
    assert doc.stage_key._items[i - 1][2] == "drag to move", "it follows the drag it belongs to"
    assert derive(doc.pal)[cutscenedoc.KEY_TOO_CLOSE[1]] == doc.canvas._derived("warn_text")
    assert "a heavy ring — too close" in doc.stage_key.toolTip()
    doc.board_btn.setChecked(True)
    _settle()
    assert cutscenedoc.KEY_TOO_CLOSE not in doc.stage_key._items, "the storyboard has no drag"
    doc.board_btn.setChecked(False)
    doc.hide()
    doc.instruments.setParent(None)


def test_the_key_paints_its_new_marks(app):
    key = cutscenedoc.StageKey(pick_palette("dark"))
    key.set_items((cutscenedoc.KEY_STALL, cutscenedoc.KEY_TOO_CLOSE))
    key.resize(key.sizeHint())
    img = key.grab().toImage()
    assert key.shown() == 2
    pal = derive(pick_palette("dark"))
    found = {img.pixelColor(x, y).name() for x in range(img.width()) for y in range(img.height())}
    for tok in ("error", "warn_text"):
        c = QColor(pal[tok])
        assert any(abs(QColor(f).red() - c.red()) < 8 and abs(QColor(f).green() - c.green()) < 8
                   and abs(QColor(f).blue() - c.blue()) < 8 for f in found), f"no {tok} mark painted"


# ============================================================================================
# 20: Scene settings closes, and names its beats
# ============================================================================================
@pytest.mark.parametrize("typed,said", [
    ("100", "Beat 100 is before Prima Vista."), ("2500", "Beat 2500 is Ice Cavern."),
    ("2550", "Beat 2550 is in Ice Cavern (from 2500)."), (" 2500 ", "Beat 2500 is Ice Cavern."),
    ("ice", "Ice Cavern is beat 2500."), ("", ""), ("   ", ""), ("nowhere at all", ""), (None, ""),
    (12000, "Beat 12000 is Crystal World (ending)."),
])
def test_a_beat_is_said_by_its_name(typed, said):
    assert forms.beat_words(typed) == said


def _gate(doc):
    from PySide6.QtWidgets import QLineEdit
    return next(le for le in doc.settings_card.findChildren(QLineEdit) if le.accessibleName() == "Requires beat")


def test_the_beat_box_names_its_beat_as_it_is_typed(doc, tmp_path):
    _shown(doc, tmp_path, stage=False)
    doc.settings_btn.setChecked(True)
    box = _gate(doc)
    named = box.beat_name
    assert named.text() == "Beat 100 is before Prima Vista." and not named.isHidden()
    box.setText("2600")
    assert named.text() == "Beat 2600 is Dali."
    box.setText("")
    assert named.isHidden(), "nothing typed: nothing to name"
    box.setText("dali")
    assert named.text() == "Dali is beat 2600."


def test_close_drops_the_typing_and_closes_the_card(doc, tmp_path, edits):
    _shown(doc, tmp_path, stage=False)
    doc.settings_btn.setChecked(True)
    assert doc.settings_close.isVisible() and doc.settings_close.text() == "Close"
    _gate(doc).setText("444")
    n = len(edits)
    doc.settings_close.click()
    assert not doc.settings_btn.isChecked() and doc.settings_card.isHidden()
    assert len(edits) == n and doc._raw["cutscene"][0]["requires_scenario"] == 100


def test_the_card_says_not_applied_from_the_first_change(doc, tmp_path, edits):
    _shown(doc, tmp_path, stage=False)
    doc.settings_btn.setChecked(True)
    mark = doc.settings_unapplied
    assert mark.isHidden()
    _gate(doc).setText("444")
    assert not mark.isHidden() and mark.fullText() == "Not applied yet" and mark.property("state") == "warn"
    _gate(doc).setText("100")
    assert mark.isHidden(), "typed back: nothing differs"
    _gate(doc).setText("444")
    doc.settings_apply.click()
    assert mark.isHidden() and doc._raw["cutscene"][0]["requires_scenario"] == 444
    _gate(doc).setText(" 444")                         # the same value, typed differently: Apply keeps
    assert not mark.isHidden()                         # this form (nothing it is built from changed)
    doc.settings_apply.click()
    assert mark.isHidden(), "applied, and the mark stayed"


def test_esc_closes_a_clean_card_and_asks_once_for_a_changed_one(doc, tmp_path, edits):
    _shown(doc, tmp_path, stage=False)
    doc.settings_btn.setChecked(True)
    doc._escape_settings()
    assert not doc.settings_btn.isChecked(), "Esc did not close a clean card"
    doc.settings_btn.setChecked(True)
    _gate(doc).setText("444")
    doc._escape_settings()
    assert doc.settings_btn.isChecked() and "Esc again" in doc.settings_note.text()
    assert doc.settings_note.property("state") == "warn"
    _gate(doc).setText("445")                          # typing after the ask: asked again
    doc._escape_settings()
    assert doc.settings_btn.isChecked()
    n = len(edits)
    doc._escape_settings()
    assert not doc.settings_btn.isChecked() and len(edits) == n
    assert doc._raw["cutscene"][0]["requires_scenario"] == 100


def test_the_esc_key_itself_closes_the_card(doc, tmp_path):
    from PySide6.QtTest import QTest
    _focused_doc(doc, tmp_path)
    doc.settings_btn.setChecked(True)
    _settle()
    box = _gate(doc)
    box.setFocus()
    _settle()
    QTest.keyClick(box, Qt.Key.Key_Escape)
    _settle()
    assert not doc.settings_btn.isChecked(), "Esc did nothing with the focus in the card"
    assert QApplication.focusWidget() is doc.settings_btn, _focus_name()


def test_the_refusal_names_the_close_button(doc, tmp_path):
    _shown(doc, tmp_path, stage=False)
    doc.settings_btn.setChecked(True)
    _gate(doc).setText("444")
    doc.rail.setCurrentRow(1)
    assert doc._scene == 0 and "Close the card" in doc.settings_note.text()

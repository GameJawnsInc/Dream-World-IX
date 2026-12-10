"""Fences for the Cutscene tab at a large text size in a small window (150% at 1280 wide leaves the
tab a 900 x 552 pane): a step row keeps its sentence and whole tools, the storyboard's stage and the
open step editor get the room they need, and the stage's axis line does not lie across a short stage.

Two kinds of fence. The rules -- which tools a narrow list shows, which shape a mend takes, when the
storyboard hides rows, how much room the editor is owed -- are behaviour, so offscreen is sound.
WIDTHS are not (offscreen stubs the font database), so every claim about a width or a height is
measured in ONE native child run through ``tools/gui_snap.py``'s own window (``_NATIVE``).
"""
from __future__ import annotations

import json
import math
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtCore import QSize, Qt                          # noqa: E402
from PySide6.QtGui import QFontMetricsF                       # noqa: E402
from PySide6.QtWidgets import QApplication, QPushButton       # noqa: E402

from ff9mapkit.editor import forms                           # noqa: E402
from ff9mapkit.editor.theme import pick_palette              # noqa: E402
from ff9mapkit.workspace import cutscenedoc, icons, widgets  # noqa: E402
from ff9mapkit.workspace.cutscenedoc import CutsceneDoc      # noqa: E402
from tests.test_cutscenedoc import (                         # noqa: E402
    FIELD_TOML, _fed, _focus_name, _focused_doc, _in_view, _shown,
)

_FIVE = ["↑", "↓", "pencil", "⧉", "✕"]
_TWO = ["pencil", "more"]
# (offscreen's stub font is 12 px a letter, so its "narrow" line is 960 px of step list: a 1000-wide
# tab is narrow there and a 1500-wide one is not. Natively the line is ~520 px: see _NATIVE.)
_NARROW, _WIDE = 1000, 1500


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


def _tools(doc, i):
    """The row's tools on show, left to right."""
    row = doc.ladder._rows[i]
    shown = [b for b in row.findChildren(QPushButton)
             if b.property("role") == "rowtool" and not b.isHidden()]
    return [str(b.property("tool")) for b in sorted(shown, key=lambda b: b.x())]


def _tool(doc, i, tool):
    return next(b for b in doc.ladder._rows[i].findChildren(QPushButton) if b.property("tool") == tool)


def _visible(doc):
    return [not r.isHidden() for r in doc.ladder._rows]


def _open(doc):
    return doc._stage_open and not doc.canvas.isHidden()


# ------------------------------------------------------------------ a narrow list's tools
def test_a_narrow_step_list_shows_edit_and_one_menu_and_a_wide_one_all_five(doc, tmp_path):
    """Five tools took a third of a row at 150% and cut the sentence ("north (128)" to nothing). A
    list under 80 characters wide shows Edit and one menu; a wider one shows all five. Each row
    holds both sets, so crossing the line rebuilds nothing (a rebuild lifts the open editor)."""
    _shown(doc, tmp_path, w=_NARROW)
    lad = doc.ladder
    assert lad._is_narrow() and lad._compact, "premise: this tab is narrow on the test platform"
    assert [_tools(doc, i) for i in range(3)] == [_TWO] * 3
    rows = list(lad._rows)
    doc.resize(_WIDE, 700)
    _settle()
    assert not lad._is_narrow() and not lad._compact
    assert [_tools(doc, i) for i in range(3)] == [_FIVE] * 3
    assert all(a is b for a, b in zip(rows, lad._rows)) and len(rows) == len(lad._rows), \
        "the rows were rebuilt to change their tools"
    doc.resize(_NARROW, 700)
    _settle()
    assert [_tools(doc, i) for i in range(3)] == [_TWO] * 3
    doc._on_step_select(1)                             # a rebuild (selection) keeps the narrow set
    _settle()
    assert [_tools(doc, i) for i in range(3)] == [_TWO] * 3


def test_a_list_never_laid_out_keeps_all_five_tools(doc, tmp_path):
    """Narrow is the list's real width. A tab that was never shown has none: all five tools."""
    _fed(doc, tmp_path)
    assert not doc.ladder._compact and _tools(doc, 0) == _FIVE


def test_the_narrow_rows_menu_holds_the_other_four_tools_and_runs_the_one_picked(doc, tmp_path, edits):
    _shown(doc, tmp_path, w=_NARROW)
    lad = doc.ladder
    assert [(t, on) for t, _cb, on in lad.more_actions(0, 3)] == [
        ("Move up	Alt+Up", False), ("Move down	Alt+Down", True), ("Duplicate	Ctrl+D", True),
        ("Remove (Ctrl+Z undoes)	Delete", True)]   # (a menu's tab: the key, on the right)
    assert [on for _t, _cb, on in lad.more_actions(2, 3)] == [True, False, True, True], \
        "the last step has nothing below it to move past"
    offered = []

    def pick(menu, at):
        offered.append([(a.text(), a.isEnabled()) for a in menu.actions()])
        return menu.actions()[2]                       # Duplicate

    lad._menu_pick = pick
    _tool(doc, 0, "more").click()
    assert offered == [[("Move up	Alt+Up", False), ("Move down	Alt+Down", True), ("Duplicate	Ctrl+D", True),
                        ("Remove (Ctrl+Z undoes)	Delete", True)]], "the menu shows what more_actions says"
    assert [forms.step_key(s) for s in doc._steps()] == ["walk", "walk", "turn", "say"]
    lad._menu_pick = lambda menu, at: menu.actions()[3]   # Remove
    _tool(doc, 0, "more").click()
    assert [forms.step_key(s) for s in doc._steps()] == ["walk", "turn", "say"]
    n = len(edits)
    lad._menu_pick = lambda menu, at: None             # the menu closed with nothing picked
    _tool(doc, 0, "more").click()
    assert len(edits) == n and [forms.step_key(s) for s in doc._steps()] == ["walk", "turn", "say"]


def test_a_move_from_the_menu_keeps_the_keyboard_on_the_step_it_moved(doc, tmp_path):
    """The five-tool row gives the focus back to the same tool on the step's new row (C36). The
    menu does too: the tool runs after the menu has closed, with the focus on the row's button."""
    _focused_doc(doc, tmp_path)
    lad = doc.ladder
    assert lad._compact, "premise: the narrow rows"
    lad._menu_pick = lambda menu, at: menu.actions()[1]   # Move down
    _tool(doc, 0, "more").click()
    assert [forms.step_key(s) for s in doc._steps()][:2] == ["turn", "walk"]
    assert _focus_name() == "Move, duplicate or remove this step — step 1", _focus_name()


def test_a_row_tool_holds_its_glyphs_width_through_a_polish(doc, tmp_path):
    """The sheet's floor for a row tool is a px figure that does not hear the text dial, and the
    sheet writes it into the widget at every polish. The tool puts its glyph's width back (what
    that is worth in px is the native run's: _NATIVE)."""
    _shown(doc, tmp_path, w=_WIDE)
    for i in range(3):
        for b in doc.ladder._rows[i].findChildren(QPushButton):
            if b.property("role") == "rowtool" and not b.isHidden():
                assert isinstance(b, cutscenedoc._RowTool)
                assert b.minimumWidth() == b.sizeHint().width(), (i, b.property("tool"))
                assert b.sizePolicy().horizontalPolicy() == cutscenedoc.QSizePolicy.Policy.Fixed
    b = _tool(doc, 0, "⧉")
    b.setMinimumWidth(3)                               # what the sheet does to it ...
    b.style().unpolish(b)
    b.style().polish(b)                                # ... on a re-polish
    QApplication.sendEvent(b, cutscenedoc.QEvent(cutscenedoc.QEvent.Type.Polish))
    assert b.minimumWidth() == b.sizeHint().width()


# ------------------------------------------------------------------ a problem row's sentence
_NOBODY = FIELD_TOML.replace('{ say = "Dusk falls over the glen." },',
                             '{ say = "Dusk falls over the glen." },\n  { turn = 64, actor = "Tam" },')


def _mend_row(doc, tmp_path, w):
    _shown(doc, tmp_path, w=w, toml=_NOBODY)
    doc.rail.setCurrentRow(1)
    _settle()
    i = next(n for n, r in enumerate(doc.ladder._rows) if getattr(r, "mend", None) is not None)
    return i, doc.ladder._rows[i], doc.ladder._rows[i].mend


def test_the_mend_takes_one_of_three_whole_shapes(app):
    """Left to the row's layout the button was shrunk part of the way: too narrow for its word and
    wider than its mark. It takes the widest whole shape that fits, at exactly that width."""
    b = cutscenedoc._MendButton("Add Tam", short="Add")
    b.setIcon(icons.icon("alert-error", "#cc0000", 16))
    b.setIconSize(QSize(16, 16))
    b.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    b.show()
    full = b.sizeHint().width()
    short = math.ceil(QFontMetricsF(b.font()).horizontalAdvance("Add")) + b._pad()
    mark = b.mark_only_width()
    assert mark < short < full, (mark, short, full)
    for room, width, text in ((full, full, "Add Tam"), (full - 1, short, "Add"), (short, short, "Add"),
                              (short - 1, mark, ""), (0, mark, ""), (10_000, full, "Add Tam")):
        b.fit(room)
        _settle()
        assert (b.width(), b.text()) == (width, text), (room, b.width(), b.text())
        assert b.minimumWidth() == b.maximumWidth() == width
    assert b.accessibleName() == "Add Tam", "the name is the whole label whatever is drawn"
    b.hide()


def test_a_problem_rows_mend_gives_way_before_its_sentence(doc, tmp_path):
    """A mark and then a button whose floor was a word squeezed the sentence to "t..." at 150%. The
    mend WEARS the mark; as the row narrows it goes whole label, short word, mark alone -- and the
    verb is never under its own floor."""
    i, row, fix = _mend_row(doc, tmp_path, _WIDE)
    assert isinstance(fix, cutscenedoc._MendButton) and not fix.icon().isNull(), "the mend wears the mark"
    assert not [w for w in row.findChildren(cutscenedoc.QLabel) if w.property("tool") == "problem"], \
        "one thing for the problem: no second mark beside the mend"
    assert fix.accessibleName() == "Add Tam to the scene"
    assert "Tam is not in this scene." in fix.toolTip()
    verb = next(w for w in row.findChildren(widgets.ElideLabel) if w.fullText() == "turns to face")
    full, mark = fix.sizeHint().width(), fix.mark_only_width()
    short = math.ceil(QFontMetricsF(fix.font()).horizontalAdvance("Add")) + fix._pad()
    assert fix.text() == "Add Tam" and fix.width() == full, "premise: a wide row shows the whole mend"
    # the room it is offered is the row's width less what the row's OTHER parts on show ask for --
    # a hidden mark (the stall's) and the tool set not on show ask for nothing
    lay = row.layout()
    m = lay.contentsMargins()
    shown = [lay.itemAt(k).widget() for k in range(lay.count())
             if lay.itemAt(k).widget() is not None and not lay.itemAt(k).widget().isHidden()]
    assert any(lay.itemAt(k).widget() is not None and lay.itemAt(k).widget().isHidden()
               for k in range(lay.count())), "premise: the row holds hidden parts"
    rooms = []
    fix.fit = rooms.append
    row._fit_mend()
    del fix.fit
    assert rooms == [row.width() - m.left() - m.right() - lay.spacing() * (len(shown) - 1)
                     - sum(w.sizeHint().width() for w in shown if w is not fix)]
    seen = []
    for w in (1500, 1300, 1150, 1000, 900, 800, 700, 620, 560):
        doc.resize(w, 700)
        _settle()
        seen.append(fix.text())
        assert fix.width() in (full, short, mark), f"tab {w}: the mend is between shapes ({fix.width()})"
        assert fix.text() == {full: "Add Tam", short: "Add", mark: ""}[fix.width()]
        assert verb.width() >= verb.minimumWidth() > 0
    order = {"Add Tam": 0, "Add": 1, "": 2}
    assert [order[t] for t in seen] == sorted(order[t] for t in seen), f"it grew as the row narrowed: {seen}"
    assert seen[0] == "Add Tam" and seen[-1] == "", f"the squeeze was not reached: {seen}"


def test_the_mend_still_mends(doc, tmp_path, edits):
    i, row, fix = _mend_row(doc, tmp_path, _NARROW)
    n = len(edits)
    fix.click()
    assert len(edits) == n + 1
    assert not any(getattr(r, "mend", None) is not None for r in doc.ladder._rows), "Tam is in the scene now"


def test_a_labels_exact_floor_is_its_own_letters_not_average_glyphs(app):
    """An average glyph is wider than most letters: 13 of them held 143 px for "turns to face",
    which is 123 px wide, so the floor was more than the whole label and the row's tools paid."""
    lab = widgets.ElideLabel("turns to face", "cardtitle", min_ch=13, exact=True)
    fm, adv = lab.fontMetrics(), QFontMetricsF(lab.font()).horizontalAdvance
    assert lab.minimumWidth() == math.ceil(adv("turns to face")) + 3
    longer = widgets.ElideLabel("plays the animation", "cardtitle", min_ch=13, exact=True)
    assert longer.minimumWidth() == math.ceil(adv("plays the ani")) + fm.horizontalAdvance("…") + 3, \
        "a cut label keeps its first 13 letters AND the ellipsis"
    assert longer.minimumSizeHint().width() >= longer.minimumWidth()
    longer.setFullText("walks to")
    assert longer.minimumWidth() == math.ceil(adv("walks to")) + 3, "the floor is the new text's"
    plain = widgets.ElideLabel("turns to face", "cardtitle", min_ch=13)
    assert plain.minimumWidth() == int(fm.averageCharWidth() * 13), "the default floor is unchanged"


# ------------------------------------------------------------------ the storyboard's stage
def test_the_storyboard_in_a_short_pane_shows_the_moments_steps_and_the_stage_has_the_rest(doc, tmp_path):
    """At 150% the storyboard's stage was 81 px tall under three rows. Where the pane cannot hold
    the whole list and a stage worth watching, the list shows the moment on show."""
    _shown(doc, tmp_path, h=420, stage=False)
    doc.board_btn.setChecked(True)
    _settle()
    _settle()                                          # (the strip settles, then the balance timer runs)
    assert doc._board_short(), "premise: this pane is short"
    assert _visible(doc) == [True, True, False], "moment 1 is steps 0 and 1 (they run together)"
    assert doc.board_pos.fullText() == "moment 1 of 2 · its steps only"
    assert "too short" in doc.board_pos.toolTip()
    sizes = doc._vsplit.sizes()
    whole = doc.ladder.rows_height() + 2 * doc._lscroll.frameWidth()
    assert sizes[0] < whole, "the list did not give the stage its hidden row's room"
    assert sizes[0] == doc._board_ladder_height(), "the list is as tall as the tallest moment"
    doc._show_beat(1)
    _settle()
    _settle()
    assert _visible(doc) == [False, False, True]
    assert doc.board_pos.fullText() == "moment 2 of 2 · its steps only"
    # (the strip above grows a line for a moment with a spoken line, and the stage gives it; the
    # LIST keeps its height, though this moment has one row and the first had two)
    assert doc._vsplit.sizes()[0] == sizes[0], "the list resized while stepping through the moments"
    doc.ladder._on_row_key(2, "up")                    # the keyboard does not land on a hidden row
    assert doc._selected_step != 1
    doc.board_btn.setChecked(False)
    _settle()
    assert _visible(doc) == [True, True, True], "turning the storyboard off brings every step back"


def test_opening_a_step_under_a_short_panes_storyboard_brings_every_step_back(doc, tmp_path):
    """The rows give way to the STAGE. With a step open the pane is the editor's, so every row is
    there again (and the count stops saying they are not); closing the step folds them away."""
    _shown(doc, tmp_path, h=420, stage=False)
    doc.board_btn.setChecked(True)
    _settle()
    _settle()
    assert _visible(doc) == [True, True, False], "premise: a short pane"
    doc._edit_step(0)
    _settle()
    _settle()
    assert not doc._board_short() and _visible(doc) == [True, True, True]
    assert doc.board_pos.fullText() == "moment 1 of 2"
    doc._close_editor()
    _settle()
    _settle()
    assert _visible(doc) == [True, True, False] and doc.board_pos.fullText().endswith("its steps only")


def test_the_storyboard_in_a_tall_pane_keeps_every_step(doc, tmp_path):
    _shown(doc, tmp_path, h=700, stage=False)
    doc.board_btn.setChecked(True)
    _settle()
    assert not doc._board_short() and _visible(doc) == [True, True, True]
    assert doc.board_pos.fullText() == "moment 1 of 2"
    doc.resize(1000, 420)                              # the window shrinks under it
    _settle()
    _settle()
    assert doc._board_short() and _visible(doc) == [True, True, False]
    doc.resize(1000, 700)                              # ... and grows back
    _settle()
    _settle()
    assert _visible(doc) == [True, True, True] and doc.board_pos.fullText() == "moment 1 of 2"


def test_the_storyboards_ledger_line_takes_no_height_and_its_words_are_a_hover_away(doc, tmp_path):
    """The strip's third line cost the stage a line of height to point at a tooltip. The moment
    count carries that tooltip; the line shows only when the storyboard cannot run."""
    _shown(doc, tmp_path, h=420, stage=False)
    doc.board_btn.setChecked(True)
    _settle()
    assert doc.board_note.isHidden()
    assert _visible(doc) == [True, True, False], "premise: a short pane, one step folded away"
    notes = (doc._board or {}).get("notes") or []
    assert notes and all(n in doc.board_pos.toolTip() for n in notes)
    lost = FIELD_TOML.replace('walk = "altar"', 'walk = "nowhere_at_all"')
    _fed(doc, tmp_path, lost)
    _settle()
    assert (doc._board or {}).get("error"), "premise: the storyboard cannot resolve a name"
    assert not doc.board_note.isHidden() and "every place and person" in doc.board_note.fullText()
    assert _visible(doc) == [True, True, True], "an error shows every step: one of them is the cause"


# ------------------------------------------------------------------ the open step editor's room
def test_the_stage_folds_where_the_open_steps_fields_would_not_fit_beside_it(doc, tmp_path):
    """The squeeze floor was the editor's header alone, so at 150% a walk's editor showed its title
    and Apply beside an open stage, and nothing to fill in. The floor is the editor down to its
    value and the value's hint; where that and the smallest stage do not both fit, the stage folds."""
    _shown(doc, tmp_path, h=340, stage=False)
    doc._edit_step(0)                                  # the walk: the stage is wanted
    _settle()
    ed = doc.editor
    total = sum(doc._vsplit.sizes())
    smallest = doc._fold_height() + doc.canvas.minimumSizeHint().height()
    need = doc._panel_need()
    assert need == max(doc.PANEL_FLOOR, min(ed.essential_height(), 300)) > doc.PANEL_FLOOR
    assert doc.PANEL_FLOOR <= total - smallest < need, "premise: the header fits beside a stage, the fields do not"
    assert not _open(doc) and "no room" in doc.stage_why.fullText()
    ed.pick_btn.click()                                # a pick on the stage needs the stage
    _settle()
    assert _open(doc), "Pick on the stage did not open the stage"
    ed.pick_btn.click()                                # cancelled: the fields have the room again
    _settle()
    assert not _open(doc)
    doc.resize(1000, 460)                              # a taller window holds both
    _settle()
    _settle()
    assert _open(doc) and doc._lscroll.viewport().height() >= need


def test_the_editors_essential_height_ends_at_the_values_hint(doc, tmp_path):
    _shown(doc, tmp_path, h=700, stage=False)
    doc._edit_step(0)
    _settle()
    ed = doc.editor
    bottom = ed.hint.geometry().bottom()
    assert bottom < ed.essential_height() <= bottom + 2 * ed.layout().spacing() + 2, \
        (bottom, ed.essential_height())
    assert ed.essential_height() < ed.with_prev.geometry().top() + ed.layout().spacing(), \
        "what follows the hint (runs together, More options) is not essential: it scrolls"
    assert doc._panel_need() == doc.PANEL_FLOOR or doc.editor.scene is not None
    doc._close_editor()
    doc.settings_btn.setChecked(True)
    _settle()
    assert doc._panel_need() == doc.PANEL_FLOOR, "Scene settings keeps the old floor"


def test_the_fields_win_over_the_row_above_where_only_one_fits(doc, tmp_path):
    """The editor is revealed top first with the row above it. In a pane with room for the fields
    OR for that row, the fields win (the editor's title names the step); where not even the fields
    fit, the row stays (C18's fence)."""
    hit = []
    for h in range(300, 520, 10):
        _shown(doc, tmp_path, h=h, stage=False)
        doc._edit_step(1)                              # the turn: step 0's row is above it
        _settle()
        doc._scroll_to_editor()
        ed, vh = doc.editor, doc._lscroll.viewport().height()
        need = ed.essential_height()
        above = doc.ladder._rows[1]
        if need + 4 <= vh < (ed.y() - above.y() + 8) + need:
            hit.append(h)
            assert _in_view(doc, ed.hint) and _in_view(doc, ed.actor), f"tab {h}: a field is off screen"
            assert _in_view(doc, ed.apply_btn)
        elif vh < need + 4:
            assert _in_view(doc, above), f"tab {h}: the row left though the fields do not fit anyway"
        doc._close_editor()
    assert hit, "the fixture never reaches a pane that fits the fields but not the row above"


def test_the_editors_pick_boxes_can_be_narrower_than_their_longest_row(doc, tmp_path):
    """A QComboBox's floor is its widest item: the step types' box asked 410 px at 150%, the editor
    was wider than its pane and the pane scrolled sideways with "Who" cut off."""
    _shown(doc, tmp_path, h=800, stage=False)
    doc._edit_step(0)
    _settle()
    ed = doc.editor
    for box, name, chars in ((ed.kind, "the step types", 14), (ed.choices, "the places", 10)):
        assert isinstance(box, cutscenedoc._FitBox), name
        fm = box.fontMetrics()
        longest = max(fm.horizontalAdvance(box.itemText(n)) for n in range(box.count()))
        assert box.minimumSizeHint().width() < longest, f"{name}: the box is as wide as its longest row"
        assert box.minimumSizeHint().width() >= chars * fm.horizontalAdvance("X"),             f"{name}: the box can shrink to its arrow"
    ed.kind.showPopup()                                # the dropped list still shows whole rows
    _settle()
    view = ed.kind.view()
    assert view.minimumWidth() >= view.sizeHintForColumn(0)
    ed.kind.hidePopup()
    _settle()


# ------------------------------------------------------------------ the stage's axis line
def test_the_axis_line_gives_way_on_a_short_stage(app):
    c = cutscenedoc.CutsceneStage(pick_palette("dark"), scale=100)
    c.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    c.set_edit(True)
    line = c._hint.sizeHint().height()
    c.resize(500, 12 * line)
    c.show()
    _settle()
    assert c.viewport().height() >= 6 * c._hint.height() and c._chip_wanted(c._compass)
    c.resize(500, 3 * line)
    _settle()
    assert c.viewport().height() < 6 * c._hint.height(), "premise: a short stage"
    assert not c._chip_wanted(c._compass)
    c._decollide_labels()
    assert not c._compass.isVisible(), "the axis line is drawn across a stage five lines tall"
    c.set_edit(False)
    c.resize(500, 12 * line)
    _settle()
    assert not c._chip_wanted(c._compass), "out of edit mode there is no axis line at any size"
    c.hide()


def test_the_stage_key_says_which_way_the_stage_is_turned(doc, tmp_path):
    _shown(doc, tmp_path)
    key = doc.stage_key
    assert cutscenedoc.STAGE_TURNED in key.toolTip() and cutscenedoc.STAGE_TURNED in key.accessibleDescription()
    doc.board_btn.setChecked(True)
    _settle()
    assert cutscenedoc.STAGE_TURNED in key.toolTip(), "the storyboard's key says it too"
    assert "this moment's walk" in key.toolTip()


# ============================================================================================
# the widths and heights, natively
# ============================================================================================
_NATIVE = r"""
import importlib.util
from types import SimpleNamespace
spec = importlib.util.spec_from_file_location("gui_snap", str(Path(os.getcwd()).parent / "tools" / "gui_snap.py"))
gs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gs)                      # native or nothing: it refuses offscreen
print("QT-PLATFORM-UP", flush=True)
import math
import ff9mapkit
from PySide6.QtCore import QPoint
from PySide6.QtGui import QFontMetricsF
from PySide6.QtWidgets import QLabel, QPushButton
seen, SCALE = {}, [100]
WANT = ("cutscene-doc", "cutscene-nobody", "cutscene-walk", "cutscene-storyboard", "cutscene-turn",
        "cutscene-settings", "cutscene-unresolved")


def measure(ctx, name, w):
    d = getattr(w, "cutscene_doc", None)
    if d is None or name not in WANT:
        return
    gs._settle()
    vp = d._lscroll.viewport()
    rows = []
    for i, row in enumerate(d.ladder._rows):
        if row.isHidden():
            rows.append(None)
            continue
        tools = [[str(b.property("tool")), b.width(), b.sizeHint().width(), b.mapTo(vp, QPoint(b.width(), 0)).x()]
                 for b in sorted((b for b in row.findChildren(QPushButton)
                                  if b.property("role") == "rowtool" and not b.isHidden()), key=lambda b: b.x())]
        labels = {(x.fullText() if hasattr(x, "fullText") else x.text()): [x.width(), x.sizeHint().width(),
                                                                          x.minimumWidth()]
                  for x in row.findChildren(QLabel) if not x.isHidden()}
        fix = getattr(row, "mend", None)
        mend = None
        if fix is not None:
            short = math.ceil(QFontMetricsF(fix.font()).horizontalAdvance("Add")) + fix._pad()
            mend = {"text": fix.text(), "w": fix.width(), "full": fix.sizeHint().width(), "short": short,
                    "mark": fix.mark_only_width(), "right": fix.mapTo(vp, QPoint(fix.width(), 0)).x()}
        chip = d.ladder._idx_chips[i]
        rows.append({"tools": tools, "labels": labels, "mend": mend,
                     "chip": [chip.width(), chip.minimumWidth(), chip.fontMetrics().horizontalAdvance("▶ 88")]})
    m = {"hmax": d._lscroll.horizontalScrollBar().maximum(), "vp": [vp.width(), vp.height()],
         "compact": d.ladder._compact, "rows": rows, "stage_open": d._stage_open,
         "canvas_h": d.canvas.height(), "board_pos": d.board_pos.fullText(),
         "line": d.canvas._hint.height(), "edit": d.canvas._edit, "compass": d.canvas._compass.isVisible()}
    ed = d.editor
    if ed.scene is not None:
        m["editor"] = {"who_top": ed.actor.mapTo(vp, QPoint(0, 0)).y(),
                       "hint_bottom": ed.hint.mapTo(vp, QPoint(0, ed.hint.height())).y(),
                       "value_right": ed.pick_btn.mapTo(vp, QPoint(ed.pick_btn.width(), 0)).x(),
                       "need": d._panel_need(), "essential": ed.essential_height(),
                       "kind_min": ed.kind.minimumSizeHint().width(), "min_w": ed.minimumSizeHint().width(),
                       "value_w": ed.value_line.width(),
                       "value_room": ed.value_line.fontMetrics().horizontalAdvance("1200, -340") + 16,
                       "who_w": ed.actor.width(), "does_w": ed.kind.width(),
                       "hint_h": ed.hint.height(), "hint_line": ed.hint.fontMetrics().lineSpacing(),
                       "mark": [ed.unapplied.isVisible(), ed.unapplied.fullText()],
                       "mark_w": [ed.unapplied.width(), ed.unapplied.sizeHint().width()],
                       "number_box": ed.value_line.isVisible(), "choices_w": ed.choices.width()}
    if d.settings_btn.isChecked():
        from PySide6.QtWidgets import QLineEdit
        beats = {}
        for le in d.settings_card.findChildren(QLineEdit):
            named = getattr(le, "beat_name", None)
            if named is not None:
                d.settings_card.layout().activate()
                beats[le.accessibleName()] = {
                    "shown": le.isVisible(), "box_w": le.width(), "box_room": le.fontMetrics().horizontalAdvance("12000") + 24,
                    "name": [named.isVisible(), named.text(), named.height(),
                             named.heightForWidth(named.width()) if named.hasHeightForWidth() else named.sizeHint().height()]}
        m["beats"] = beats
        m["settings"] = {"close": d.settings_close.isVisible(),
                         "close_right": d.settings_close.mapTo(vp, QPoint(d.settings_close.width(), 0)).x()}
    r = d.rail
    m["rail"] = {"w": r.width(), "col": r.sizeHintForColumn(0), "frame": r.frameWidth(),
                 "sizes": d._hsplit.sizes(), "add": d.add_scene_btn.sizeHint().width(),
                 "dup": [d.dup_scene_btn.width(), d.dup_scene_btn.sizeHint().width(), d.dup_scene_btn.text()],
                 "del": [d.del_scene_btn.width(), d.del_scene_btn.sizeHint().width(), d.del_scene_btn.text()],
                 "items": [r.visualItemRect(r.item(i)).width() for i in range(r.count())],
                 "split_w": d._hsplit.width(), "need": list(d.rail_need()),
                 "pos": [d.board_pos.width(), d.board_pos.minimumWidth(), d.board_pos.text(),
                         d.board_pos.fullText()]}
    if name == "cutscene-unresolved":
        from PySide6.QtWidgets import QGraphicsSimpleTextItem
        c = d.canvas
        vt = c.viewportTransform()
        boxes = [it.deviceTransform(vt).mapRect(it.boundingRect()) for it in c.scene().items()
                 if isinstance(it, QGraphicsSimpleTextItem) and it.data(2) is None and it.isVisible()]
        walls = [it.deviceTransform(vt).mapRect(it.boundingRect()) for it in c.scene().items()
                 if it.data(0) == "floor"]
        m["placard"] = {"boxes": [[b.left(), b.top(), b.right(), b.bottom()] for b in boxes],
                        "marks": [list(b) for b in c._marker_boxes(exact=True)],
                        "names": [list(b) for b in c._name_boxes()],
                        "walls_top": walls[0].top() if walls else None,
                        "vp": [c.viewport().width(), c.viewport().height()]}
    seen[f"{name} {SCALE[0]}"] = m


gs._grab = measure                               # the child's own module name: no PNG, no report
for s in (100, 110, 125, 150):
    SCALE[0] = s
    ctx = gs._Ctx(SimpleNamespace(theme="nord", scale=s, guided="guided", width=1280, height=850,
                                  out=str(TMP / "snaps")))
    for state in ("doc", "nobody") + (("walk", "storyboard", "turn", "settings", "unresolved")
                                      if s in (100, 150) else ()):
        gs.snap_cutscene(ctx, state)
print(json.dumps({"platform": gs.app.platformName(), "file": ff9mapkit.__file__, "seen": seen}))
"""


@pytest.fixture(scope="module")
def native(tmp_path_factory):
    """ONE native run for every width and height claim below (the child costs most of a minute)."""
    from tests.test_workspace_stage_text_b9 import _CHILD_PINS, _native
    out = _native(_CHILD_PINS + _NATIVE, tmp_path_factory.mktemp("squeeze"), json.dumps([0, 0, 0, 0, 0]))
    seen = out["seen"]
    want = {f"cutscene-{k} {s}" for k in ("doc", "nobody") for s in (100, 110, 125, 150)}
    want |= {f"cutscene-{k} {s}" for k in ("walk", "storyboard", "turn", "settings", "unresolved")
             for s in (100, 150)}
    assert set(seen) == want, sorted(seen)
    assert len(seen["cutscene-nobody 150"]["rows"]) == 5, "premise: the problem rows are on show"
    return seen


def _rows(m):
    return [r for r in m["rows"] if r is not None]


def test_every_row_tool_stays_on_screen_and_whole_at_every_text_size_natively(native):
    """Snap-caught at 150%, twice. First a row's notes had fixed widths, the ladder scrolled
    sideways and Remove was out of reach. Then the tools were squeezed instead: each to 32 px, the
    42 px Duplicate glyph cut into another shape. At 100/110/125/150%, ``cutscene:doc`` (a row that
    runs with the one before) and ``cutscene:nobody`` (problem rows with and without a mend) have
    nothing to scroll sideways, every tool inside the pane, and every tool as wide as its glyph."""
    for key, m in native.items():
        assert m["hmax"] == 0, f"{key}: the step list scrolls sideways"
        for i, row in enumerate(_rows(m)):
            for tool, w, hint, right in row["tools"]:
                assert right <= m["vp"][0], f"{key} row {i}: {tool} is off the pane"
                assert w >= hint, f"{key} row {i}: {tool} is squeezed to {w} of {hint} px"
            if row["mend"]:
                assert row["mend"]["right"] <= m["vp"][0], f"{key} row {i}: the mend is off the pane"


def test_the_tab_is_narrow_at_150_and_not_at_100_natively(native):
    for state in ("doc", "nobody"):
        big, small = native[f"cutscene-{state} 150"], native[f"cutscene-{state} 100"]
        assert big["compact"] and all([t[0] for t in r["tools"]] == _TWO for r in _rows(big)), state
        assert not small["compact"] and all([t[0] for t in r["tools"]] == _FIVE for r in _rows(small)), state


def test_a_problem_row_keeps_its_sentence_at_every_text_size_natively(native):
    """ "Tam t... (x) Add" at 150%: the verb had 38 px. The verb keeps its floor (13 letters, or the
    whole verb) at every size, and the mend is one of its three whole shapes."""
    for s in (100, 110, 125, 150):
        m = native[f"cutscene-nobody {s}"]
        mends = [r for r in m["rows"] if r["mend"]]
        assert len(mends) == 2, f"premise at {s}%: two rows with a mend"
        for r in mends:
            fix = r["mend"]
            assert fix["w"] in (fix["full"], fix["short"], fix["mark"]), f"{s}%: between shapes: {fix}"
            assert "…" not in fix["text"], f"{s}%: a cut word on the mend: {fix}"
            for text, (w, hint, floor) in r["labels"].items():
                assert w >= floor, f"{s}%: {text!r} is under its floor ({w} of {floor})"
                assert floor <= hint + 4, f"{s}%: {text!r} holds {floor} px and is {hint} px wide"
        turn = next(r for r in mends if "turns to face" in r["labels"])
        w, hint, _floor = turn["labels"]["turns to face"]
        assert w >= hint, f"{s}%: 'turns to face' is cut ({w} of {hint} px)"
    wide = next(r for r in native["cutscene-nobody 100"]["rows"] if "turns to face" in r["labels"])
    assert wide["mend"]["text"] == "Add Tam", "at 100% there is room for the whole mend"
    tight = next(r for r in native["cutscene-nobody 150"]["rows"] if "The player" in r["labels"])
    assert tight["mend"]["w"] == tight["mend"]["mark"] and tight["mend"]["text"] == "", \
        "premise: at 150% the crowded row's mend is the mark alone"


def test_a_steps_number_keeps_room_for_the_storyboards_mark_natively(native):
    """The number's floor was measured before the label had its font: 22 px for a 32 px "> 1", and a
    crowded row cut the number off its own mark."""
    for key, m in native.items():
        for i, row in enumerate(_rows(m)):
            w, floor, mark = row["chip"]
            assert floor >= mark and w >= mark, f"{key} row {i}: the number has {w} px for a {mark} px mark"


def test_the_open_walk_editor_shows_its_fields_at_150_natively(native):
    """At 150% the editor of a walk showed its title: "Who" was cut by a sideways scrollbar and the
    value was under the stage. Now nothing scrolls sideways and who, the value and its hint are in
    the pane; the stage has folded to give them the room."""
    for s in (100, 150):
        m = native[f"cutscene-walk {s}"]
        ed = m["editor"]
        assert m["hmax"] == 0 and ed["min_w"] <= m["vp"][0], f"{s}%: the editor is wider than its pane"
        assert ed["value_right"] <= m["vp"][0], f"{s}%: Pick on the stage is off the pane"
        assert 0 <= ed["who_top"] and ed["hint_bottom"] <= m["vp"][1], f"{s}%: a field is off the pane: {ed}"
        assert ed["value_w"] >= ed["value_room"],             f"{s}%: the typed place has {ed['value_w']} px; a point needs {ed['value_room']}"
        assert abs(ed["who_w"] - ed["does_w"]) <= 2, f"{s}%: Who and Does are not the same width: {ed}"
    assert not native["cutscene-walk 150"]["stage_open"], "premise: at 150% there is no room for both"
    assert native["cutscene-walk 100"]["stage_open"], "at 100% the stage stays open beside the editor"


def test_the_step_editors_help_line_is_one_line_and_its_mark_is_whole_natively(native):
    """The help line under the value is the last thing the editor is owed room for: a second line
    of it is under the fold at 150%. And the "not applied" mark beside Apply drew as a sliver
    until it asked for its own width (tests/test_cutscene_step_editor.py holds the rules)."""
    for s in (100, 150):
        for state in ("walk", "turn"):
            ed = native[f"cutscene-{state} {s}"]["editor"]
            assert ed["hint_h"] < 1.6 * ed["hint_line"],                 f"{state} at {s}%: the help line is {ed['hint_h']} px tall, a line is {ed['hint_line']}"
        turn = native[f"cutscene-turn {s}"]["editor"]
        assert turn["mark"] == [True, "Not applied yet"], f"{s}%: {turn['mark']}"
        got, asks = turn["mark_w"]
        assert got >= asks > 0, f"{s}%: the mark has {got} px for words {asks} px wide"
        assert not turn["number_box"], f"{s}%: a turn to East shows a number box beside its direction"
        assert turn["choices_w"] >= turn["does_w"], f"{s}%: the direction box does not fill its row: {turn}"
        assert native[f"cutscene-walk {s}"]["editor"]["mark"][0] is False, "a step just opened has no mark"


def test_the_storyboards_stage_is_worth_watching_at_150_natively(native):
    """81 px tall at 150% under three rows and a three-line strip. It has the hidden row's and the
    ledger line's height now."""
    big, small = native["cutscene-storyboard 150"], native["cutscene-storyboard 100"]
    assert big["stage_open"] and big["canvas_h"] >= 130, big["canvas_h"]
    assert len(_rows(big)) == 2 and big["board_pos"].endswith("its steps only")
    assert len(_rows(small)) == 3 and small["board_pos"] == "moment 1 of 2", "at 100% every step fits"


def test_no_axis_line_lies_across_a_short_stage_natively(native):
    seen = 0
    for key, m in native.items():
        if m["stage_open"] and m["edit"]:
            seen += 1
            assert m["compass"] == (m["canvas_h"] >= 6 * m["line"] + 4) or not m["compass"], key
            if m["canvas_h"] < 6 * m["line"]:
                assert not m["compass"], f"{key}: the axis line is on a {m['canvas_h']} px stage"
    assert seen, "premise: some state shows an open stage in edit mode"



def test_the_settings_card_names_its_beats_and_closes_at_every_size_natively(native):
    """The beat boxes said "100" and nothing else; the card had no way out but Settings again. The
    beat's name is a line under its box (beside it, at 150% it took the box down to 76 px and was cut
    itself: measured), and Close stands beside Apply inside the pane."""
    for s in (100, 150):
        m = native[f"cutscene-settings {s}"]
        assert m["settings"]["close"] and m["settings"]["close_right"] <= m["vp"][0], f"{s}%: {m['settings']}"
        assert set(m["beats"]) == {"Requires beat", "Then set beat"}, m["beats"]
        for label, b in m["beats"].items():
            shown, said, h, need = b["name"]
            assert shown and said.startswith("Beat ") and said.endswith("is before Prima Vista."), (s, label, said)
            assert h >= need, f"{s}% {label}: the name is cut ({h} of {need} px)"
            assert b["box_w"] >= b["box_room"], f"{s}% {label}: the box is {b['box_w']} px, a beat needs {b['box_room']}"



def test_the_scene_list_is_as_wide_as_what_it_holds_and_its_buttons_are_whole_natively(native):
    """It was 200 px at every text size, a third of the pane at 150% for two short scenes, while the
    steps beside it cut their words; and with the storyboard on at 150% the strip's counter took it
    down to 174 px and cut its buttons to "Du..." and "Del..."."""
    for key, m in native.items():
        r = m["rail"]
        floor, want = r["need"]
        assert r["dup"][0] >= r["dup"][1] and r["del"][0] >= r["del"][1], f"{key}: a scene button is cut: {r}"
        assert r["dup"][2] == "Duplicate" and r["del"][2] == "Delete", key
        assert r["w"] <= max(floor, r["split_w"] * 0.4) + 1, f"{key}: the list asks for more than its share: {r}"
        assert r["w"] >= min(want, r["split_w"] * 0.4) - 1, f"{key}: the list is narrower than its rows: {r}"
    assert native["cutscene-doc 150"]["rail"]["w"] < 300 * 0.85, "at 150% the list is as wide as it was"


def test_the_storyboards_counter_keeps_its_count_and_lets_its_note_go_natively(native):
    pos = native["cutscene-storyboard 150"]["rail"]["pos"]
    w, floor, shown, full = pos
    assert full == "moment 1 of 2 · its steps only" and shown.startswith("moment 1 of 2"), pos
    assert w >= floor, pos


def test_the_not_drawn_note_stands_above_the_drawing_natively(native):
    """On a short stage at 150% the note was painted across the room's walls, its dots and its names."""
    for s in (100, 150):
        p = native[f"cutscene-unresolved {s}"]["placard"]
        assert p["boxes"], f"{s}%: premise: the note is on the stage"
        vw, vh = p["vp"]

        def meets(a, b):
            return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]
        for box in p["boxes"]:
            assert box[0] >= 0 and box[1] >= 0 and box[2] <= vw and box[3] <= vh, f"{s}%: the note leaves the stage"
            hit = [b for b in p["marks"] + p["names"] if meets(box, b)]
            assert not hit, f"{s}%: the note is painted across {hit}"
            if p["walls_top"] is not None:
                assert box[3] <= p["walls_top"] + 1, f"{s}%: the note is painted across the room's walls: {p}"

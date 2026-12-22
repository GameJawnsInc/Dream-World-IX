"""Form and Info Hub fences, batch 7 (GUI audit, the forms lane).

* F1 -- the dialogue box, its wrap preview and the preview's overflow note were px pins (72 / 74 / 18).
  At 125% and 150% text the note's warning was clipped and the boxes showed ~2.4 lines. Each height is now
  derived from the widget's OWN font and frame and re-derived on FontChange / StyleChange. Fenced at
  100 / 125 / 150, across a live 100 -> 150 change, and under a sheet that changes only the padding.
* F2 -- a bad value inside the collapsed Guided "Advanced options" drawer was invisible: the drawer opens
  when a field in it turns bad, and its header counts the problems inside while they last ("Advanced
  options  (1 problem)", error ink). ``build_entity`` names the field on EVERY parse error, exactly once.
* F3 -- the catalog picker: Enter picks the highlighted top match, Up/Down in the search box move the list,
  a click / Tab / Up on the top match describes it (and renders its preview once), and a catalog that
  cannot be read says why instead of "0 matches" -- the install-gated song kind included.
* F4 -- the Info Hub favours the result list (the action bar spans the dialog), long names elide in the
  middle, a split the author drags is kept for the next Info Hub (prefs.infohub_split, pinned per test),
  the list and the detail cannot be dragged shut, and a squeezed saved split takes from the sidebar first.
* F5 -- the Info Hub snippet wears the app's mono family inside a padded table cell whose fill shows as a
  box in every palette, under legible ink.
* F6 -- the Info Hub detail pane and its help glossary keep the keyboard focus ring (their widget sheets
  out-ranked the app sheet's ``:focus`` rule).
* F7 -- a keyboard-activated "?" concept badge opens its card under the badge, not at the mouse pointer
  (fenced without moving the real pointer).
* F8 -- the card picker the catalog picker opens is gone once its pick is over: the real pickers free
  themselves in ``done()`` (so this was already true on Accept / Reject); ``widgets.exec_and_free`` is defence in
  depth for an ``exec()`` that ends without ``done()``.
* F9 -- one battle-index census per process: a second ``build_map`` waits for the running one and takes its
  map, or its FAILURE; an Info Hub opened while a build runs joins it, and a failed build warns once.
* F10 -- a blank REQUIRED whole number is flagged under its box ("a whole number is required here").

Offscreen. The geometry fences compare a widget against ITS OWN font metrics, so offscreen's stub fonts
cancel out; no fence claims an absolute px width. The app sheet rides a host widget, never the
QApplication (test_qt_app_sheet_guard). No install, no thumbs cache, no real prefs: every install lookup
answers "no game" (``_no_real_install``), the prefs store is the root conftest's per-test pin plus
``prefs._path`` below, the battle index has its own tmp cache path, and every dialog under test is
answered through a seam -- nothing calls a static Qt prompt.
"""
from __future__ import annotations

import collections
import math
import os
import re
import threading
import time
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

import shiboken6                                                                 # noqa: E402
from PySide6.QtCore import SIGNAL, QEvent, QObject, QPoint, QPointF, Qt, QTimer, Signal  # noqa: E402
from PySide6.QtGui import (QColor, QFocusEvent, QFontMetricsF, QImage, QMouseEvent,  # noqa: E402
                           QPainter, QTextDocument)
from PySide6.QtTest import QTest                                                 # noqa: E402
from PySide6.QtWidgets import (QApplication, QDialog, QLineEdit, QPlainTextEdit,  # noqa: E402
                               QVBoxLayout, QWidget)

from ff9mapkit import config, infohub, prefs                                     # noqa: E402
from ff9mapkit.battle import locate as loc                                       # noqa: E402
from ff9mapkit.editor import battle_forms, forms                                 # noqa: E402
from ff9mapkit.editor.theme import THEMES, _contrast, derive, pick_palette       # noqa: E402
from ff9mapkit.infohub import Entry                                              # noqa: E402
from ff9mapkit.workspace import anim, forms_qt, style, widgets                   # noqa: E402
from ff9mapkit.workspace.forms_qt import CatalogLibrary, CatalogPicker           # noqa: E402

_SCALES = (100, 125, 150)


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _no_real_install(monkeypatch):
    """NEVER THE REAL INSTALL: every install lookup answers "no game", as on a machine without FF9 (the
    shape of tests/test_worldforest.py's pin)."""
    monkeypatch.delenv("FF9_GAME_PATH", raising=False)
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for name in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, name, lambda: [])


def test_no_test_here_finds_the_real_install():
    with pytest.raises(config.ConfigError):
        config.find_game_path()


@pytest.fixture(autouse=True)
def _private_prefs(tmp_path, monkeypatch):
    """The prefs store is a file under tmp_path (on top of the root conftest's config-dir pin)."""
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    return tmp_path / "prefs.json"


@pytest.fixture(autouse=True)
def _private_battle_index(tmp_path, monkeypatch):
    """The battle index reads and writes a tmp cache only, and starts cold (no memo, no build history)."""
    monkeypatch.setattr(loc, "_cache_dir_path", lambda: tmp_path / "battlemap")
    monkeypatch.setattr(loc, "_cache_file_path", lambda: tmp_path / "battlemap" / "battlemap.json")
    monkeypatch.setattr(forms_qt, "_locate_mod", None)
    monkeypatch.setattr(loc, "_BUILT", {})
    monkeypatch.setattr(loc, "_FAILED", {})
    loc._MEMO.clear()
    yield
    loc._MEMO.clear()


@pytest.fixture(autouse=True)
def _private_catalog_reads(monkeypatch):
    """The install-gated catalogs start unread, so a song picker really tries (and, pinned, fails)."""
    monkeypatch.setattr(infohub, "_SONG_CACHE", None)
    monkeypatch.setattr(infohub, "_UNREADABLE", {})


@pytest.fixture(autouse=True)
def _teardown(qt_drain):
    yield
    forms_qt.set_text_scale(100)
    qt_drain()


@pytest.fixture
def pal():
    return pick_palette("dark")


def _pump(app, n=4):
    for _ in range(n):
        app.processEvents()


def _sheet_host(scale):
    """THE APP SHEET, WHERE THE APP PUTS IT: on a host window (test_workspace_encounters' _app_sheet_host)."""
    host = QWidget()
    host.setStyleSheet(style.qss(pick_palette("dark"), scale=scale))
    host.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    assert not QApplication.instance().styleSheet(), "an app-wide sheet would measure the wrong cascade"
    return host


def _flush_deletes():
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


# ======================================================================== F1: heights that hear the dial
_FOUR = "One.\nTwo.\nThree.\nFour."            # four short lines: the preview breaks nowhere else


def _npc_form_on(host, app, dialogue=_FOUR):
    lay = QVBoxLayout(host)
    w, _g = forms_qt.build_form(forms.NPC_SPEC, {"name": "Mira", "dialogue": dialogue}, pick_palette("dark"))
    lay.addWidget(w)
    host.resize(900, 1400)
    host.show()
    _pump(app)
    boxes = w.findChildren(QPlainTextEdit)
    editor = next(b for b in boxes if not b.isReadOnly())
    preview = next(b for b in boxes if b.isReadOnly())
    note = next(lb for lb in w.findChildren(forms_qt.QLabel) if isinstance(lb, forms_qt._LineNote))
    return w, editor, preview, note


def _lines_shown(box) -> int:
    """How many of the box's four laid-out text lines sit WHOLLY inside its viewport -- each line's real
    bottom edge, read off the text layout where the box paints it (``blockBoundingGeometry`` + the
    content offset + the line's own rect), not a constant."""
    box.verticalScrollBar().setValue(0)
    vp = box.viewport().height()
    off = box.contentOffset()
    block = box.document().firstBlock()
    bottoms = []
    while block.isValid():
        # A QPlainTextEdit lays out only the blocks it can show: a block past the viewport has no valid
        # line at all (reading one is an access violation), so it is simply not shown.
        layout = block.layout()
        line = layout.lineAt(0) if layout is not None and layout.lineCount() else None
        if line is None or not line.isValid():
            bottoms.append(float("inf"))
        else:
            bottoms.append(box.blockBoundingGeometry(block).translated(off).top() + line.y() + line.height())
        block = block.next()
    assert len(bottoms) == 4, f"the box holds {len(bottoms)} lines, not the four this fence measures"
    return sum(1 for b in bottoms if b <= vp + 0.01)


def _assert_fits(editor, preview, note, tag):
    assert _lines_shown(editor) >= forms_qt.DIALOGUE_LINES, \
        f"{tag}: the dialogue box shows {_lines_shown(editor)} of its {forms_qt.DIALOGUE_LINES} lines whole"
    assert _lines_shown(preview) >= forms_qt.PREVIEW_LINES, \
        f"{tag}: the wrap preview shows {_lines_shown(preview)} of its {forms_qt.PREVIEW_LINES} lines whole"
    need = math.ceil(QFontMetricsF(note.font()).height())
    assert note.height() >= need, f"{tag}: the overflow note is {note.height()}px for a {need}px line -- clipped"
    for wdg in (editor, preview, note):              # still FIXED: a box that grew would reflow the form
        assert wdg.minimumHeight() == wdg.maximumHeight() == wdg.height(), f"{tag}: {wdg} is not fixed-height"


@pytest.mark.parametrize("scale", _SCALES)
def test_the_dialogue_box_preview_and_note_hold_their_lines_at_every_text_size(app, scale):
    host = _sheet_host(scale)
    _w, editor, preview, note = _npc_form_on(host, app)
    assert preview.toPlainText() == _FOUR, "the preview did not render the four lines -- fence void"
    note.setText("1 line(s) may overflow the window — verify in-game.")
    widgets.set_state(note, "warn")                  # as the panel shows it: the alert mark before the words
    _pump(app)
    _assert_fits(editor, preview, note, f"{scale}%")
    host.close()


@pytest.mark.parametrize("scale", (100, 150))
def test_the_preview_keeps_its_lines_when_an_overflowing_line_brings_its_scroll_bar(app, scale):
    """The NoWrap preview's h-bar appears exactly when a line is too long -- the case the warning is
    about -- and it took a whole line from the box (snap-caught on form:npc-overflow)."""
    long_word = "Lindblum" * 30                       # no FF9 window and no 900px form holds this
    host = _sheet_host(scale)
    _w, _editor, preview, note = _npc_form_on(host, app, f"One.\nTwo.\n{long_word}\nFour.")
    assert preview.horizontalScrollBar().isVisible(), "the long line brought no scroll bar -- fence void"
    assert "overflow" in note.text(), "the overflow warning is not up -- fence void"
    assert _lines_shown(preview) >= forms_qt.PREVIEW_LINES, \
        f"{scale}%: {_lines_shown(preview)} of {forms_qt.PREVIEW_LINES} preview lines whole under the bar"
    host.close()


def test_the_heights_follow_a_live_text_size_change(app):
    """The form is NOT rebuilt when the dial moves (shell._apply_text_scale only re-renders the sheet), so
    a height computed once at build time would be the defect again, one change later."""
    host = _sheet_host(100)
    _w, editor, preview, note = _npc_form_on(host, app)
    before = (editor.height(), preview.height(), note.height())
    host.setStyleSheet(style.qss(pick_palette("dark"), scale=150))
    _pump(app)
    _assert_fits(editor, preview, note, "100 -> 150")
    assert (editor.height(), preview.height(), note.height()) != before, "nothing grew with the dial"
    host.close()


def test_a_sheet_that_only_pads_the_boxes_moves_their_heights(app):
    """A sheet that changes the boxes' FRAME (padding, border) and not their font sends no FontChange --
    StyleChange carries it, when the form is laid into the sheeted host and again when the sheet changes.
    There is no separate Polish hook (review: one that never changed a height), so this is what proves the
    two events cover the first polish."""
    host = QWidget()
    host.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    fat = "QPlainTextEdit { border: 1px solid gray; padding: 9px; } QLabel { padding: 5px 0; }"   # no font
    host.setStyleSheet(fat)
    _w, editor, preview, note = _npc_form_on(host, app)
    fat_h = (editor.height(), preview.height(), note.height())
    for box in (editor, preview):
        assert box.height() == box.fit_height(), f"the box is {box.height()}px, its own fit {box.fit_height()}"
        assert _lines_shown(box) >= 4, f"{_lines_shown(box)} lines whole inside the padding"
    assert note.height() == note.fit_height(), (note.height(), note.fit_height())
    host.setStyleSheet(fat.replace("9px", "2px").replace("5px 0", "0"))              # live: padding only
    _pump(app)
    thin_h = (editor.height(), preview.height(), note.height())
    # the REAL numbers: 7px less padding top and bottom on each box, 5px less on the note
    assert fat_h[0] - thin_h[0] == 14 and fat_h[1] - thin_h[1] == 14, (fat_h, thin_h)
    assert fat_h[2] - thin_h[2] == 10, (fat_h, thin_h)
    assert editor.height() == editor.fit_height() and note.height() == note.fit_height()
    host.close()


# ======================================================================== F2: the drawer + the named error
@pytest.fixture
def guided():
    was_guided, was_anim = forms_qt._GUIDED, anim.enabled()
    forms_qt.set_guided(True)
    anim.set_enabled(False)                         # the drawer opens at once (no 160 ms animation)
    yield
    forms_qt.set_guided(was_guided)
    anim.set_enabled(was_anim)


def _drawer(w):
    btn = next(b for b in w.findChildren(forms_qt.QToolButton) if b.objectName() == "disclosureToggle")
    return btn


def _named(w, cls, name):
    return next(x for x in w.findChildren(cls) if x.accessibleName() == name)


def test_a_bad_value_typed_into_the_advanced_drawer_opens_it(app, pal, guided):
    w, _g = forms_qt.build_form(forms.NPC_SPEC, {"name": "Mira"}, pal)
    toggle = _drawer(w)
    assert not toggle.isChecked(), "the drawer opened with nothing wrong in it -- fence void"
    box = _named(w, QLineEdit, "Animset id")
    assert forms_qt._is_advanced(next(f for f in forms.NPC_SPEC if f.key == "animset")), "premise: tucked"
    box.setText("abc")
    _pump(app)
    assert toggle.isChecked(), "the drawer stayed shut over the field it is refusing"
    assert w.validate() == 1


def test_a_form_that_mounts_with_a_bad_drawer_value_opens_it(app, pal, guided):
    w, _g = forms_qt.build_form(forms.NPC_SPEC, {"name": "Mira", "animset": "abc"}, pal)
    assert _drawer(w).isChecked(), "the form mounted with its only error hidden in a closed drawer"


def test_a_drawer_shut_over_a_known_error_is_not_reopened_by_other_typing(app, pal, guided):
    w, _g = forms_qt.build_form(forms.NPC_SPEC, {"name": "Mira", "animset": "abc"}, pal)
    toggle = _drawer(w)
    toggle.setChecked(False)                        # the author closes it again, knowing
    _named(w, QLineEdit, "Name").setText("Mira the Elder")
    _pump(app)
    assert not toggle.isChecked(), "typing elsewhere fought the author's choice"


def _sheeted_form(spec, values, pal):
    """A form inside a host carrying the app sheet, so a rule on the drawer header actually applies."""
    host = _sheet_host(100)
    w, getters = forms_qt.build_form(spec, values, pal)
    QVBoxLayout(host).addWidget(w)
    host.resize(700, 900)
    host.show()
    _pump(QApplication.instance())
    return host, w, getters


def test_a_drawer_shut_over_an_error_still_says_so_on_its_header(app, pal, guided):
    """Review: the drawer opened once and, closed again by the author, hid the error with nothing on its
    header. The header now COUNTS the problems inside, in the error ink, until they are fixed."""
    host, w, _g = _sheeted_form(forms.NPC_SPEC, {"name": "Mira", "animset": "abc"}, pal)
    toggle = _drawer(w)
    resting = toggle.palette().color(toggle.foregroundRole()).name()
    toggle.setChecked(False)                         # shut over the known error
    _pump(app)
    assert toggle.text().endswith("Advanced options  (1 problem)"), toggle.text()
    assert "1 problem" in toggle.accessibleName(), "a screen reader is not told"
    assert toggle.property("state") == "error"
    ink = toggle.palette().color(toggle.foregroundRole()).name()
    want = derive(pick_palette("dark"))["error_text"]
    assert ink.lower() == want.lower(), f"the header is drawn in {ink}, the error ink is {want} (resting {resting})"
    _named(w, QLineEdit, "Movement clips").setText("stand=x")   # a second problem in the drawer
    _pump(app)
    assert toggle.text().endswith("(2 problems)"), toggle.text()
    _named(w, QLineEdit, "Animset id").setText("12")
    _named(w, QLineEdit, "Movement clips").setText("")
    _pump(app)
    assert toggle.text().endswith("Advanced options"), f"fixed, and the header still says {toggle.text()!r}"
    assert not toggle.property("state"), "the error ink outlived the error"
    host.close()

def _all_specs():
    out = []
    for mod in (forms, battle_forms):
        for name, val in vars(mod).items():
            if (name.endswith("_SPEC") and isinstance(val, (list, tuple)) and val
                    and all(isinstance(f, forms.Field) for f in val)):
                out.append((f"{mod.__name__.rsplit('.', 1)[-1]}.{name}", val))
    return out


def test_every_parse_error_build_entity_raises_names_its_field(monkeypatch):
    """EVERY field of EVERY spec: the parser is made to refuse one marked value, and the refusal must come
    out with that field's label in front. Only the blank-INT refusal carried it before."""
    specs = _all_specs()
    assert len(specs) >= 20, f"found only {len(specs)} specs -- the census is broken, fence void"

    def _refuse_marked(kind, raw, choices=None):
        if raw == "\x00BAD":
            raise ValueError("the parser refused it")
        return 0                                     # anything else parses (a blank INT must not raise first)
    monkeypatch.setattr(forms, "_parse_field", _refuse_marked)
    seen = 0
    for name, spec in specs:
        for f in spec:
            if f.kind == forms.BOOL:
                continue
            with pytest.raises(ValueError) as ei:
                forms.build_entity(spec, {f.key: "\x00BAD"})
            assert str(ei.value) == f"{f.label or f.key}: the parser refused it", (name, f.key, str(ei.value))
            seen += 1
    assert seen >= 100, f"only {seen} fields checked"


def test_a_real_refusal_and_a_blank_required_number_each_name_the_field_once():
    with pytest.raises(ValueError) as ei:
        forms.build_entity(forms.FIELD_SPEC, {"id": "abc", "name": "R", "area": "11"})
    assert str(ei.value) == "Field ID: expected a whole number, got 'abc'"
    with pytest.raises(ValueError) as ei:
        forms.build_entity(forms.FIELD_SPEC, {"id": "", "name": "R", "area": "11"})
    assert str(ei.value) == "Field ID: a whole number is required"


@pytest.mark.parametrize("key, raw, want", [
    ("pos", "5", "Position (x, z): expected 2 whole numbers, got 1"),
    ("pos", "5 x", "Position (x, z): must be whole numbers, got '5 x'"),
    ("anims", "stnd=5", "Movement clips: unknown slot 'stnd' (use stand, walk, run, left, right)"),
    ("anims", "stand=x", "Movement clips: stand needs a whole clip id, got 'x'"),
])
def test_a_position_and_the_movement_clips_name_their_field_once(key, raw, want):
    """Review: the parsers led with their OWN word -- "Position (x, z): position: expected 2 number(s)",
    "Movement clips: animations: unknown slot" -- so the new label prefix said the field twice."""
    with pytest.raises(ValueError) as ei:
        forms.build_entity(forms.NPC_SPEC, {"name": "a", key: raw})
    assert str(ei.value) == want


_BAD_INPUTS = ("abc", "1", "1 2 3", "x=1", "a;b", "1 a", "stnd=5", "stand=x", "0 0; 1 1; 2 2",
               "a b; c d; e f", "1,2,3", "=", "-1", "999", "1 2; 3 4; 5", ", 2", "a, b")


def test_no_parser_refusal_names_its_field_a_second_time():
    """EVERY field of EVERY spec, with the REAL parsers, over inputs that make each kind refuse: what
    follows the label is the problem, never another "word: " lead (position:, pair:, zone point:,
    animations:, give item:, set flag:, byte write:, arrival row ...: all shipped). A multi-part value may
    name the PART, quoted ("point '1 a': ..."), which is what tells the author which piece is wrong."""
    lead = re.compile(r"[A-Za-z][A-Za-z ]*: ")
    seen = set()
    for name, spec in _all_specs():
        for f in spec:
            if f.kind == forms.BOOL:
                continue
            for raw in _BAD_INPUTS:
                try:
                    forms.build_entity([f], {f.key: raw})
                except ValueError as e:
                    msg = str(e)
                    label = f"{f.label or f.key}: "
                    assert msg.startswith(label), (name, f.key, msg)
                    rest = msg[len(label):]
                    assert not lead.match(rest), f"{name}.{f.key} names a field twice: {msg!r}"
                    seen.add(f.kind)
    multi = {forms.COORD, forms.PAIR, forms.ZONE, forms.POLYZONE, forms.ANIMSET, forms.ITEMCOUNT,
             forms.FLAGPAIR, forms.FLAGDICTLIST, forms.BYTEDICTLIST, forms.ARRIVALLIST, forms.LATERLIST}
    assert multi <= seen, f"never made these kinds refuse, fence void for them: {sorted(multi - seen)}"


# ======================================================================== F10: a blank required number
def test_a_blank_required_whole_number_is_flagged_under_its_box(app, pal):
    w, getters = forms_qt.build_form(forms.FIELD_SPEC, {"id": "", "name": "R", "area": "11"}, pal)
    assert w.validate() == 1, "a blank required Field ID raised no notice"
    note = next(lb for lb in w.findChildren(forms_qt.QLabel)
                if lb.property("role") == "notice" and lb.text())
    assert "a whole number is required here" in note.text() and not note.isHidden()
    getters["id"].__self__.setText("4003")
    _pump(app)
    assert w.validate() == 0 and note.isHidden(), "the notice stayed up after the number was typed"


def test_a_blank_optional_number_is_not_flagged(app, pal):
    w, _g = forms_qt.build_form(forms.NPC_SPEC, {"name": "Mira"}, pal)   # animset is OPTINT: blank is fine
    assert w.validate() == 0


# ======================================================================== F3: the catalog picker
_ROOMS = [Entry("realfield", "Prima Vista/Interior", None, "field #58 -- pv_int", 58),
          Entry("realfield", "Prima Vista/Interior", None, "field #59 -- pv_int2", 59),
          Entry("realfield", "Prima Vista/Cargo Room", None, "field #60 -- pv_cargo", 60)]


def test_enter_with_several_matches_picks_the_highlighted_top_match(app, pal):
    dlg = CatalogPicker(None, ["realfield"], "", None, pal, entries=_ROOMS, want_id=True)
    assert len(dlg._entries) == 3, "premise: several matches"
    assert dlg.lst.currentRow() == 0, "the top match is not highlighted"
    assert dlg.info.text().startswith("3 matches"), "the count line was replaced"
    QTest.keyClick(dlg.q, Qt.Key.Key_Return)
    assert dlg.result == "58", f"Enter picked {dlg.result!r}"


def test_a_narrowed_search_highlights_its_new_top_match(app, pal):
    dlg = CatalogPicker(None, ["realfield"], "", None, pal, entries=_ROOMS, want_id=True)
    dlg.q.setText("cargo")
    assert dlg.lst.currentRow() == 0 and dlg._entries[0].ident == 60
    QTest.keyClick(dlg.q, Qt.Key.Key_Return)
    assert dlg.result == "60"


def test_up_and_down_in_the_search_box_move_the_list(app, pal):
    dlg = CatalogPicker(None, ["realfield"], "", None, pal, entries=_ROOMS, want_id=True)
    QTest.keyClick(dlg.q, Qt.Key.Key_Down)
    assert dlg.lst.currentRow() == 1, "Down in the search box did not reach the list"
    QTest.keyClick(dlg.q, Qt.Key.Key_Down)
    QTest.keyClick(dlg.q, Qt.Key.Key_Up)
    assert dlg.lst.currentRow() == 1
    QTest.keyClick(dlg.q, Qt.Key.Key_Return)
    assert dlg.result == "59", "Enter did not take the row the arrows chose"


def test_a_catalog_that_cannot_be_read_says_why(app, pal, monkeypatch):
    def _broken(*_a, **_k):
        raise FileNotFoundError("items.csv is missing from the install")
    monkeypatch.setattr(infohub, "browse", _broken)
    dlg = CatalogPicker(None, ["item"], "", None, pal)
    text = dlg.info.text()
    assert "items.csv is missing from the install" in text, text
    assert "Could not read the item catalog" in text and "0 matches" not in text, text


def test_the_song_picker_on_a_pc_with_no_install_says_why(app, pal):
    """THE REAL PATH (review): the song kind never RAISES -- no install is an empty kind -- so a fence that
    makes browse() raise proves a message production never shows. This one opens the [music] song picker
    under the no-install pins and reads what it says."""
    with pytest.raises(config.ConfigError):
        config.find_game_path()                        # premise: this machine has "no FF9"
    dlg = CatalogPicker(None, ["song"], "", None, pal)
    text = dlg.info.text()
    assert dlg.lst.count() == 0, "a song was listed with no install -- fence void"
    assert "0 matches" not in text, f"the picker still says {text!r}"
    assert "Could not read the song catalog" in text and "FF9 install" in text, text
    dlg.q.setText("theme")                             # a search does not turn it back into "0 matches"
    assert "Could not read the song catalog" in dlg.info.text(), dlg.info.text()


def test_a_song_picker_after_setup_locates_the_install_lists_the_songs(app, pal, monkeypatch):
    """The failed song read is memoized for the process, its reason with it, and only a track rename forgot it:
    after Setup & Health located the install (its on_change IS Workspace._setup_changed, fenced in
    test_workspace_job_bookkeeping), every song picker still said "none was found on this PC" over an empty
    list until a restart (review of the merged batch 7). The install hook forgets the failed read."""
    from ff9mapkit import sound, soundcat
    from ff9mapkit.workspace.shell import Workspace
    dlg = CatalogPicker(None, ["song"], "", None, pal)
    assert dlg.lst.count() == 0 and "FF9 install" in dlg.info.text(), dlg.info.text()   # (premise: it failed)
    dlg.close()
    # Setup located the install: the sound reader answers now (an in-process seam: no install is read)
    monkeypatch.setattr(sound, "read_manifest", lambda kind: [{"id": 9, "resource_id": "Sounds01/BGM_/music008"}])
    monkeypatch.setattr(soundcat, "load_names", lambda *a, **k: {})   # (never the developer's names overlay)
    host = SimpleNamespace(anim_frames=SimpleNamespace(invalidate=lambda: None), models_doc=None,
                           _refresh_home_status=lambda: None)
    Workspace._setup_changed(host)                     # the real hook, on a stand-in for the window
    assert infohub.unreadable_reason("song") is None, infohub.unreadable_reason("song")
    dlg = CatalogPicker(None, ["song"], "", None, pal)
    text = dlg.info.text()
    assert dlg.lst.count() == 1 and "Could not read" not in text, (dlg.lst.count(), text)
    dlg.close()


def test_a_readable_catalog_with_no_match_still_says_0_matches(app, pal):
    dlg = CatalogPicker(None, ["item"], "zzqqxx-no-such-item", None, pal)
    assert dlg.info.text().startswith("0 matches"), dlg.info.text()


_EFFECTS = [Entry("sps_template", name, None, f"a {name} effect", None) for name in ("fire", "mist", "spark")]


def _effect_picker(app, pal, monkeypatch):
    """An SPS-template picker (the kind whose describe RENDERS a preview), shown, with the detail render
    recorded instead of run."""
    renders = []
    monkeypatch.setattr(infohub, "detail", lambda e, **_k: renders.append(e.name) or
                        SimpleNamespace(preview_png=None))
    dlg = CatalogPicker(None, ["sps_template"], "", None, pal, entries=_EFFECTS)
    dlg.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    dlg.show()
    _pump(app)
    assert dlg.lst.currentRow() == 0 and renders == [], "premise: the top row is current, undescribed"
    return dlg, renders


def _click_row(app, dlg, row):
    rect = dlg.lst.visualItemRect(dlg.lst.item(row))
    QTest.mouseClick(dlg.lst.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     rect.center())
    _pump(app)


def test_clicking_the_highlighted_top_match_describes_it(app, pal, monkeypatch):
    """Review: the top row is made current with signals held, so a click on it changed nothing and its
    summary and preview never came."""
    dlg, renders = _effect_picker(app, pal, monkeypatch)
    _click_row(app, dlg, 0)
    assert dlg.info.text().startswith("fire  [sps_template]"), dlg.info.text()
    assert renders == ["fire"], f"the top effect's preview was rendered {renders}"
    _click_row(app, dlg, 0)                            # clicking it again renders nothing twice
    assert renders == ["fire"], renders
    dlg.close()


def test_clicking_another_row_renders_its_preview_once(app, pal, monkeypatch):
    dlg, renders = _effect_picker(app, pal, monkeypatch)
    _click_row(app, dlg, 1)
    assert dlg.info.text().startswith("mist"), dlg.info.text()
    assert renders == ["mist"], f"one click rendered {renders}"
    dlg.close()


def test_up_on_the_top_match_and_tab_into_the_list_describe_it(app, pal, monkeypatch):
    dlg, renders = _effect_picker(app, pal, monkeypatch)
    QTest.keyClick(dlg.q, Qt.Key.Key_Up)               # already on the top row: the list does not move
    assert dlg.lst.currentRow() == 0 and renders == ["fire"], renders
    dlg.q.setText("e")                                 # a new search: the top match is quiet again
    assert renders == ["fire"] and dlg.info.text().startswith("3 matches"), dlg.info.text()
    dlg.lst.setFocus(Qt.FocusReason.TabFocusReason)
    _pump(app)
    if dlg.lst.hasFocus():                             # offscreen may not activate a window to focus in
        assert renders == ["fire", "fire"], renders
    else:
        QApplication.sendEvent(dlg.lst, QFocusEvent(QEvent.Type.FocusIn, Qt.FocusReason.TabFocusReason))
        assert renders == ["fire", "fire"], renders
    dlg.close()


# ======================================================================== F4: the Info Hub's list
def _show_library(app, lib, width=1400, height=700):
    """Show the library at a ROOMY size: the split is a claim about a window that can hold it (offscreen's
    fake screen clamps the ctor size). WA_DontShowOnScreen means no WM, so the resize is honoured."""
    lib.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    lib.resize(width, height)
    lib.show()
    _pump(app)
    assert lib._panes_set, "showEvent never allocated the panes"


def test_the_info_hub_favours_the_result_list(app, pal):
    lib = CatalogLibrary(None, None, pal)
    _show_library(app, lib)
    side, lst, det = lib._split.sizes()
    assert lst > det, f"the detail pane ({det}px) still outweighs the list ({lst}px)"
    rest = lst + det
    assert lst >= round(rest * CatalogLibrary.LIST_SHARE) - 2, (lst, rest)
    m_min, d_min = lib._pane_floors()
    assert det >= d_min, "the detail pane went under its readable floor"
    lib.close()


def test_the_action_bar_no_longer_floors_the_detail_pane(app, pal):
    """The cause, measured: five buttons in the detail column made ~407px (100%) its floor."""
    lib = CatalogLibrary(None, None, pal)
    bar_buttons = [b for b in lib.findChildren(forms_qt.QPushButton)
                   if b.text() in ("Copy name", "Copy snippet", "Close")]
    detail_col = lib._split.widget(2)
    assert len(bar_buttons) == 3
    assert not any(detail_col.isAncestorOf(b) for b in bar_buttons), "the action bar is still inside col 3"
    assert lib.copy_name_btn.isDefault(), "Enter is still Copy name"
    lib.close()


def test_a_long_name_elides_inside_the_list_instead_of_clipping(app, pal):
    lib = CatalogLibrary(None, None, pal)
    _show_library(app, lib)
    m_min, d_min = lib._pane_floors()
    total = sum(lib._split.sizes())
    lib._split.setSizes([lib._split.sizes()[0], m_min, total - lib._split.sizes()[0] - m_min])
    _pump(app)
    vp = lib.lst.viewport().width()
    longest = max(range(lib.lst.count()), key=lambda i: len(lib.lst.item(i).text()))
    assert lib.lst.fontMetrics().horizontalAdvance(lib.lst.item(longest).text()) > vp, \
        "no row is wider than the list -- the fence would measure nothing"
    lib.lst.scrollToItem(lib.lst.item(longest))
    _pump(app)
    rect = lib.lst.visualItemRect(lib.lst.item(longest))
    assert rect.width() <= vp, f"the row is laid out {rect.width()}px wide in a {vp}px list: it clips"
    assert lib.lst.horizontalScrollBar().maximum() == 0, "an h-bar: rows run past the list's edge"
    assert lib.lst.textElideMode() == Qt.TextElideMode.ElideMiddle
    assert lib.lst.item(longest).toolTip(), "the whole name is one hover away"
    lib.close()


def _drag_handle(app, split, index, dx):
    """A REAL drag on the splitter handle (mouse events through Qt's delivery), not a setSizes."""
    h = split.handle(index)
    c = QPointF(h.width() / 2, h.height() / 2)
    g = QPointF(h.mapToGlobal(c.toPoint()))
    for kind, at, btns in ((QEvent.Type.MouseButtonPress, c, Qt.MouseButton.LeftButton),
                           (QEvent.Type.MouseMove, c + QPointF(dx / 2, 0), Qt.MouseButton.LeftButton),
                           (QEvent.Type.MouseMove, c + QPointF(dx, 0), Qt.MouseButton.LeftButton),
                           (QEvent.Type.MouseButtonRelease, c + QPointF(dx, 0), Qt.MouseButton.NoButton)):
        ev = QMouseEvent(kind, at, g + (at - c), Qt.MouseButton.LeftButton, btns, Qt.KeyboardModifier.NoModifier)
        QApplication.sendEvent(h, ev)
        _pump(app, 1)


def test_a_dragged_split_is_kept_for_the_next_info_hub(app, pal, _private_prefs):
    lib = CatalogLibrary(None, None, pal)
    _show_library(app, lib)
    before = lib._split.sizes()
    _drag_handle(app, lib._split, 2, 120)            # the list/detail divider, 120px to the right
    dragged = lib._split.sizes()
    assert dragged[1] > before[1], f"the drag moved nothing ({before} -> {dragged}) -- fence void"
    lib.reject()
    assert _private_prefs.is_file(), "nothing was written to the (tmp) prefs store"
    assert prefs.infohub_split() == dragged
    again = CatalogLibrary(None, None, pal)
    _show_library(app, again)
    assert abs(again._split.sizes()[1] - dragged[1]) <= 2, (again._split.sizes(), dragged)
    again.close()


def test_an_undragged_split_is_not_a_preference(app, pal, _private_prefs):
    """The first-show allocation is computed, maybe under a squeeze: saving it would make it permanent."""
    lib = CatalogLibrary(None, None, pal)
    _show_library(app, lib, width=700)
    lib.reject()
    assert prefs.infohub_split() is None


@pytest.mark.parametrize("dx", (-2000, 4000))
def test_an_over_drag_cannot_shut_the_list_or_the_detail_for_good(app, pal, _private_prefs, dx):
    """Review: an over-drag of the list/detail divider collapsed one of them to 0, the 0 was saved, and every
    later Info Hub opened without it -- the list and its search box are the whole hub. Now neither pane can
    be dragged shut, so nothing collapsed is ever saved, and the next hub opens with both."""
    lib = CatalogLibrary(None, None, pal)
    _show_library(app, lib)
    _drag_handle(app, lib._split, 2, dx)             # a REAL drag far past either end
    side, lst, det = lib._split.sizes()
    assert lst > 0 and det > 0, f"the over-drag shut a pane: {[side, lst, det]}"
    lib.reject()
    saved = prefs.infohub_split()
    assert saved is not None and saved[1] > 0 and saved[2] > 0, f"saved {saved}"
    again = CatalogLibrary(None, None, pal)
    _show_library(app, again)
    m_min, d_min = again._pane_floors()
    _side, lst2, det2 = again._split.sizes()
    assert lst2 >= m_min and again.lst.width() > 0, f"the next hub opened with a {lst2}px list (floor {m_min})"
    assert det2 >= d_min, f"the next hub opened with a {det2}px detail pane (floor {d_min})"
    again.close()


def test_the_sidebar_may_still_be_dragged_shut_and_stays_shut(app, pal, _private_prefs):
    """The one pane whose 0 IS a choice: its own divider dragged shut."""
    lib = CatalogLibrary(None, None, pal)
    _show_library(app, lib)
    _drag_handle(app, lib._split, 1, -2000)
    assert lib._split.sizes()[0] == 0, "premise: the sidebar is collapsible"
    lib.reject()
    again = CatalogLibrary(None, None, pal)
    _show_library(app, again)
    assert again._split.sizes()[0] == 0
    again.close()


@pytest.mark.parametrize("saved, space, want", [
    ([200, 500, 300], 1000, [200, 500, 300]),        # same space: as dragged
    ([200, 500, 300], 2000, [300, 1062, 638]),       # wider: the sidebar stops at its ask, the rest in ratio
    ([200, 750, 50], 1000, [200, 550, 250]),         # a detail dragged under its floor is held to it
    ([0, 500, 500], 1000, [0, 500, 500]),            # a sidebar collapsed to 0 was CHOSEN: it stays shut
    ([200, 0, 800], 1000, [200, 120, 680]),          # a 0 list is NOT a choice (it cannot be dragged shut)
    ([200, 800, 0], 1000, [200, 550, 250]),          # ...nor a 0 detail
])
def test_a_saved_split_is_refitted_to_the_space(saved, space, want):
    assert forms_qt._fit_saved_split(saved, space, cat_w=300, m_min=120, d_min=250) == want


def test_a_saved_split_squeezed_gives_the_sidebar_before_the_list():
    """Review: re-fitted into a narrow space, the saved split kept the sidebar's share and pushed the list
    UNDER its floor ([78, 107, 315]) where an unsaved hub gives the list its floor ([35, 150, 315])."""
    got = forms_qt._fit_saved_split([186, 600, 400], 500, cat_w=186, m_min=150, d_min=315)
    assert sum(got) == 500 and got[2] >= 315, got
    assert got[1] >= 150, f"the list went under its floor while the sidebar kept {got[0]}px: {got}"
    assert got == [35, 150, 315]


def test_the_info_hub_reads_and_writes_its_split_through_the_typed_pref(app, pal, monkeypatch):
    """Review: the split was the one Workspace pref read and written through raw prefs.get/put with its
    validation in forms_qt. It goes through prefs.infohub_split / set_infohub_split now -- both ways."""
    wrote = []
    monkeypatch.setattr(prefs, "infohub_split", lambda: [0, 500, 500])
    monkeypatch.setattr(prefs, "set_infohub_split", lambda sizes: wrote.append(list(sizes)))
    lib = CatalogLibrary(None, None, pal)
    _show_library(app, lib)
    assert lib._split.sizes()[0] == 0, "the saved split was not read through prefs.infohub_split"
    _drag_handle(app, lib._split, 2, 60)
    lib.reject()
    assert wrote == [lib._dragged], "the dragged split was not written through prefs.set_infohub_split"


@pytest.mark.parametrize("junk", [None, [1, 2], [1, 2, -3], [0, 0, 0], ["a", 1, 2], [True, 1, 2], "x",
                                  [1, 2, 3, 4], {"a": 1}])
def test_a_garbage_split_pref_is_ignored(junk, _private_prefs):
    prefs.put("infohub_split", junk)
    assert prefs.infohub_split() is None


def test_a_garbage_split_is_never_stored(_private_prefs):
    prefs.set_infohub_split([10, 20, 30])
    for junk in ([1, 2], [1, -2, 3], [0, 0, 0], ["a", "b", "c"], None):
        prefs.set_infohub_split(junk)
    assert prefs.infohub_split() == [10, 20, 30]


# ======================================================================== F5: the snippet
def _detail(snippet):
    return SimpleNamespace(name="Battle Theme", kind="song", preview_png=None, facts=[("song id", "0")],
                           movement={}, anims=[], parts=[], aliases=[], locations=[], snippet=snippet)


def _app_mono_families():
    sheet = style.qss(pick_palette("dark"))
    m = re.search(r"QPlainTextEdit, QTextEdit \{[^}]*?font-family:\s*([^;]+);", sheet)
    assert m, "the app sheet's code-surface rule moved -- fence void"
    return [p.strip().strip("'\"") for p in m.group(1).split(",")]


def test_the_snippet_wears_the_app_mono_family_in_a_padded_cell(app, pal):
    lib = CatalogLibrary(None, None, pal)
    doc = QTextDocument()
    doc.setHtml(lib._render(_detail("[music]\nsong = 0   # Battle Theme")))
    cur = doc.find("song = 0")
    assert not cur.isNull(), "the snippet text is not in the document"
    fam = list(cur.charFormat().fontFamilies() or [cur.charFormat().fontFamily()])
    assert fam[:2] == _app_mono_families()[:2], f"the snippet is set in {fam}, the app's code in " \
                                                f"{_app_mono_families()}"
    assert "Courier New" not in fam
    table = cur.currentTable()
    assert table is not None, "the snippet is not in a table cell -- Qt drops a <pre>'s padding"
    assert table.format().cellPadding() >= 6, f"cell padding {table.format().cellPadding()}"
    lib.close()


def _hex_rgb(h):
    return tuple(int(h.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))


def _painted_cell_fill(doc, table, surface):
    """The colour Qt PAINTS inside the snippet cell: the document drawn over the pane's surface, sampled
    across the right half of the cell's middle row (the short snippet leaves it empty -- padding and fill
    only), the most common pixel. A property is not a rendered colour."""
    doc.setTextWidth(480)
    size = doc.size().toSize()
    img = QImage(size, QImage.Format.Format_ARGB32)
    img.fill(QColor(surface))
    painter = QPainter(img)
    doc.drawContents(painter)
    painter.end()
    rect = doc.documentLayout().frameBoundingRect(table)
    y = int(rect.center().y())
    xs = range(int(rect.left() + rect.width() * 0.6), int(rect.right() - 2))
    seen = collections.Counter(img.pixelColor(x, y).name() for x in xs)
    assert seen, "the snippet cell has no width -- fence void"
    return seen.most_common(1)[0][0]


@pytest.mark.parametrize("theme_name", sorted(THEMES))
def test_the_snippet_cell_shows_as_a_box_in_every_palette(app, theme_name):
    """Review: the cell's fill was surface_btn, which IS the surface in the light theme (both #f4f5f7) --
    no box, just indented text. Read off the RENDERED document: the cell's fill against the detail pane's
    surface (a raw channel distance, the selection token's render-calibrated metric and floor) and the
    snippet's ink against that fill (WCAG text floor)."""
    p = derive(pick_palette(theme_name))
    lib = CatalogLibrary(None, None, p)
    doc = QTextDocument()
    doc.setHtml(lib._render(_detail("[music]\nsong = 0   # Battle Theme")))
    cur = doc.find("song = 0")
    fill = _painted_cell_fill(doc, cur.currentTable(), p["surface"])
    ink = cur.charFormat().foreground().color().name()
    dist = max(abs(a - b) for a, b in zip(_hex_rgb(fill), _hex_rgb(p["surface"])))
    assert dist >= forms_qt.SNIPPET_FILL_FLOOR, \
        f"{theme_name}: the snippet cell {fill} is {dist}/255 from the pane's surface {p['surface']} -- no box"
    assert _contrast(ink, fill) >= 4.5, f"{theme_name}: ink {ink} on {fill} is {_contrast(ink, fill):.2f}:1"
    lib.close()


# ======================================================================== F6: the focus ring
def _edge_colour(widget):
    img = widget.grab().toImage()
    c = img.pixelColor(img.width() // 2, 0)
    return (c.red(), c.green(), c.blue())


def _rgb(hexs):
    h = hexs.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _close_to(a, b, tol=24):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def _focus_ring_shows(app, top, edit):
    # A window must be ACTIVE to hold focus, and a WA_DontShowOnScreen window never activates. Offscreen
    # draws nothing anywhere, so there a plain show() is as invisible (test_workspace_backdrop's _focus).
    if QApplication.platformName() != "offscreen":
        top.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    top.show()
    top.activateWindow()
    _pump(app)
    edit.setFocus(Qt.FocusReason.TabFocusReason)
    _pump(app)
    assert edit.hasFocus(), "the pane never took focus -- the fence would measure the resting border"
    return _edge_colour(edit)


def test_the_info_hub_detail_pane_shows_the_focus_ring(app, pal):
    host = _sheet_host(100)
    lib = CatalogLibrary(host, None, pal)
    ring = _rgb(derive(dict(pal))["focus"])
    rest = _rgb(derive(dict(pal))["border"])
    assert not _close_to(ring, rest), "focus and border are one colour in this palette -- fence void"
    got = _focus_ring_shows(app, lib, lib.detail)
    assert _close_to(got, ring), f"focused detail pane edge is {got}, the ring is {ring} (border {rest})"
    lib.close()
    host.close()


def test_the_info_hub_help_glossary_shows_the_focus_ring(app, pal):
    host = _sheet_host(100)
    lib = CatalogLibrary(host, None, pal)
    dlg = lib._help_dialog()
    ring = _rgb(derive(dict(pal))["focus"])
    got = _focus_ring_shows(app, dlg, dlg.help_body)
    assert _close_to(got, ring), f"focused help glossary edge is {got}, the ring is {ring}"
    dlg.close()
    lib.close()
    host.close()


# ======================================================================== F7: the concept badge
def test_a_keyboard_activated_concept_badge_opens_its_card_under_the_badge(app, pal, monkeypatch):
    """The pointer is NEVER moved here (review: a QCursor.setPos in a fence jumps the owner's real mouse on
    any native run). The BADGE is moved instead, away from wherever the pointer already is, so a card
    opened at the pointer cannot land on the badge's corner by accident."""
    from PySide6.QtGui import QCursor
    shown = []
    monkeypatch.setattr(forms_qt, "QWhatsThis", SimpleNamespace(
        showText=lambda pos, html_, w=None: shown.append(QPoint(pos))))
    btn, _html = forms_qt._concept_badge("story-flag", pal)
    host = QWidget()
    host.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    QVBoxLayout(host).addWidget(btn)
    pointer = QCursor.pos()                            # READ only
    host.move(pointer.x() + 300 if pointer.x() < 600 else pointer.x() - 500,
              pointer.y() + 200 if pointer.y() < 400 else pointer.y() - 400)
    host.show()
    _pump(app)
    want = btn.mapToGlobal(btn.rect().bottomLeft())
    assert QCursor.pos() != want, "the pointer sits on the badge's corner -- fence void"
    btn.setFocus()
    QTest.keyClick(btn, Qt.Key.Key_Space)            # activated from the KEYBOARD
    _pump(app)
    assert shown == [want], f"the card opened at {shown}, the badge's corner is {want}"
    host.close()


def test_no_fence_here_moves_the_real_pointer():
    """The owner's PC is shared: a fence that calls QCursor.setPos moves THEIR mouse when run natively."""
    import pathlib
    src = pathlib.Path(__file__).read_text(encoding="utf-8")
    assert src.count("QCursor." + "setPos(") == 0


# ======================================================================== F8: the card pickers are freed
class _CardDouble(QDialog):
    """A card picker whose exec() ends WITHOUT done() (as hide() / setVisible(False) end it)."""
    made = []

    def __init__(self, parent=None, *_a, **_k):
        super().__init__(parent)
        self.result = None
        _CardDouble.made.append(self)

    def exec(self):
        self.result = "300"
        return 1


@pytest.mark.parametrize("module, cls, opener, kinds, kw", [
    ("modelcards", "ModelCardPicker", "_open_cards", ["model"], "model_thumbs"),
    ("fieldcards", "FieldCardPicker", "_open_field_cards", ["realfield"], "field_thumbs"),
])
def test_the_catalog_picker_frees_the_card_picker_it_opens(app, pal, monkeypatch, module, cls, opener, kinds, kw):
    import importlib
    mod = importlib.import_module(f"ff9mapkit.workspace.{module}")
    monkeypatch.setattr(mod, cls, _CardDouble)
    _CardDouble.made.clear()
    from ff9mapkit.models import thumbcache
    monkeypatch.setattr(thumbcache, "cached_png", lambda *_a, **_k: None)   # never the real thumbs cache
    ents = [Entry(kinds[0], "GEO_X" if kinds[0] == "model" else "Room", None, "x", 300)]
    pk = CatalogPicker(None, kinds, "", None, pal, entries=ents, **{kw: object()})
    accepted = []
    monkeypatch.setattr(pk, "accept", lambda: accepted.append(True))
    if kinds[0] == "model":
        from ff9mapkit import catalog
        monkeypatch.setattr(catalog, "model", lambda name: SimpleNamespace(id=300))
        pk.want_id = False
    getattr(pk, opener)()
    assert accepted and pk.result == "300", "the card pick no longer answers the picker"
    (card,) = _CardDouble.made
    _flush_deletes()
    assert not shiboken6.isValid(card), "the card picker outlived its use, still parented to the picker"


class _StubThumbs(QObject):
    """The thumbnail service's surface with no worker and no install or cache reach."""
    ready = Signal(str, str)
    missed = Signal(str)

    def cached(self, *_a):
        return None

    def request(self, *_a):
        return None

    def request_many(self, *_a):
        return 0

    def bulk_pending(self):
        return 0

    def cancel_bulk(self):
        return 0


@pytest.mark.parametrize("module, cls, opener, kinds, kw", [
    ("modelcards", "ModelCardPicker", "_open_cards", ["model"], "model_thumbs"),
    ("fieldcards", "FieldCardPicker", "_open_field_cards", ["realfield"], "field_thumbs"),
])
def test_the_real_card_picker_is_gone_after_the_author_cancels_it(seam_watchdog, app, pal, monkeypatch, tmp_path,
                                                                   module, cls, opener, kinds, kw):
    """The REAL picker class through its real exec(), cancelled the way an author does (review: the double
    above ends exec() without done(), a path the real pickers never take). What frees it on the ordinary
    path is the picker's own done(); widgets.exec_and_free is defence in depth for an exec() that ends otherwise.
    Either way: after the pick, nothing of the card picker is left wired to the shared thumbs service. The poll
    that cancels it gives up after its deadline, and the exec would then wait forever: a picker it never reached
    is closed by the shared watchdog and FAILS the test by name."""
    import importlib
    from ff9mapkit import provision
    monkeypatch.setattr(provision, "cache_dir", lambda: tmp_path / "cache")   # never the real thumbs cache
    real = getattr(importlib.import_module(f"ff9mapkit.workspace.{module}"), cls)
    svc = _StubThumbs()
    ents = [Entry(kinds[0], "GEO_X" if kinds[0] == "model" else "Room", None, "x", 300)]
    pk = CatalogPicker(None, kinds, "", None, pal, entries=ents, **{kw: svc})
    tries = []

    def _cancel_the_open_picker():
        tries.append(1)
        open_ = [d for d in pk.findChildren(real) if d.isVisible()]
        if open_:
            open_[0].reject()                          # Esc / Cancel / the close box all end here
        elif len(tries) < 200:                         # not up yet: look again (the watchdog backs a miss)
            QTimer.singleShot(10, _cancel_the_open_picker)
    QTimer.singleShot(0, _cancel_the_open_picker)
    getattr(pk, opener)()                              # the REAL exec() of the REAL picker
    assert pk.result is None, "a cancelled card pick answered the picker"
    _flush_deletes()
    left = [d for d in pk.findChildren(real)]
    assert not left, f"{len(left)} {cls} still alive under the catalog picker after a cancel"
    assert svc.receivers(SIGNAL("ready(QString,QString)")) == 0, \
        "the thumbs service is still wired to a card picker nobody can see"
    pk.close()


# ======================================================================== F9: one census per process
@pytest.fixture
def blocked_build(monkeypatch):
    """The census, replaced by one that records who ran it and BLOCKS until the test opens the gate. The
    gate is always opened at teardown (and the build waited out), so a failing test never leaves a worker
    parked on it. Nothing is written: the cache write is a no-op and the cache path is tmp anyway."""
    gate, calls = threading.Event(), []

    def _build(game=None):
        calls.append(threading.current_thread().name)
        gate.wait(10)
        return SimpleNamespace(tag="built")
    monkeypatch.setattr(loc, "_build_fresh", _build)
    monkeypatch.setattr(loc, "_write_cache", lambda bm: None)
    yield gate, calls
    gate.set()
    _wait_for(lambda: not loc.build_in_flight())


def _wait_for(cond, seconds=5.0, pump=None):
    deadline = time.monotonic() + seconds
    while not cond() and time.monotonic() < deadline:
        if pump is not None:
            pump()
        time.sleep(0.005)
    return cond()


def test_a_second_build_waits_for_the_running_one_and_takes_its_map(blocked_build):
    gate, calls = blocked_build
    got = []
    first = threading.Thread(target=lambda: got.append(loc.build_map()), name="first", daemon=True)
    first.start()
    assert _wait_for(loc.build_in_flight), "the running build is not reported in flight"
    second = threading.Thread(target=lambda: got.append(loc.build_map()), name="second", daemon=True)
    second.start()
    time.sleep(0.05)                                  # the second caller is now at the lock (or past it)
    gate.set()
    first.join(5)
    second.join(5)
    assert calls == ["first"], f"the census ran {len(calls)} times: {calls}"
    assert len(got) == 2 and got[0] is got[1], "the waiter did not take the running build's map"
    assert not loc.build_in_flight()


def test_a_forced_build_that_waited_out_a_fresh_one_takes_it(blocked_build):
    gate, calls = blocked_build
    a = threading.Thread(target=lambda: loc.build_map(force=True), name="a", daemon=True)
    a.start()
    assert _wait_for(loc.build_in_flight)
    b = threading.Thread(target=lambda: loc.build_map(force=True), name="b", daemon=True)
    b.start()
    time.sleep(0.05)
    gate.set()
    a.join(5)
    b.join(5)
    assert calls == ["a"], f"two forced callers ran {len(calls)} censuses: {calls}"
    loc.build_map(force=True)                         # a LATER forced build still rebuilds (gate is open)
    assert calls == ["a", "MainThread"], calls


def test_an_info_hub_opened_mid_build_joins_it_instead_of_starting_another(app, pal, blocked_build):
    """The audit's trigger: Build, close the hub mid-build, open it again, look at Encounters."""
    gate, calls = blocked_build
    first = CatalogLibrary(None, None, pal)
    first.cats.setCurrentRow(first._cat_kinds.index("encounter"))
    first._build_index()                              # the real worker thread
    assert _wait_for(loc.build_in_flight)
    first.reject()                                    # closed mid-build
    again = CatalogLibrary(None, None, pal)
    again.cats.setCurrentRow(again._cat_kinds.index("encounter"))
    assert again._index_busy and not again.build_btn.isEnabled(), \
        "the reopened hub offers a second census instead of showing the running one"
    assert again.build_btn.text().startswith("Building")
    gate.set()
    assert _wait_for(lambda: not again._index_busy, pump=lambda: _pump(app, 1)), \
        "the reopened hub never heard the build land"
    assert again.build_btn.isEnabled()
    assert len(calls) == 1, f"the census ran {len(calls)} times"


@pytest.fixture
def failing_build(monkeypatch):
    """The census, replaced by one that records who ran it, BLOCKS until the test opens the gate, and then
    FAILS the way a broken install does. Same teardown guarantees as :func:`blocked_build`."""
    gate, calls = threading.Event(), []

    def _build(game=None):
        calls.append(threading.current_thread().name)
        gate.wait(10)
        raise FileNotFoundError("p0data2.bin is missing from the install")
    monkeypatch.setattr(loc, "_build_fresh", _build)
    monkeypatch.setattr(loc, "_write_cache", lambda bm: None)
    yield gate, calls
    gate.set()
    _wait_for(lambda: not loc.build_in_flight())


def test_a_waiter_on_a_failed_build_takes_the_failure_not_a_second_census(failing_build):
    """Review: one census per process held only when the build succeeded. A failed one left the memo empty,
    so every waiter ran its own full census -- a second ~10 s for the same broken install."""
    gate, calls = failing_build
    errors = {}

    def _run(name):
        try:
            loc.build_map()
        except Exception as e:                       # noqa: BLE001 -- what each caller got is the point
            errors[name] = e
    a = threading.Thread(target=_run, args=("a",), name="a", daemon=True)
    a.start()
    assert _wait_for(loc.build_in_flight), "the running build is not reported in flight"
    b = threading.Thread(target=_run, args=("b",), name="b", daemon=True)
    b.start()
    time.sleep(0.05)                                  # b is now waiting at the lock
    gate.set()
    a.join(5)
    b.join(5)
    assert calls == ["a"], f"the census ran {len(calls)} times: {calls}"
    assert set(errors) == {"a", "b"}, f"callers that got the failure: {sorted(errors)}"
    assert "p0data2.bin" in str(errors["b"]), errors["b"]
    with pytest.raises(FileNotFoundError):            # a LATER call is not a waiter: it tries again
        loc.build_map()
    assert calls == ["a", "MainThread"], calls


def test_a_failed_build_two_hubs_shared_warns_once(app, pal, failing_build, monkeypatch):
    """The audit's trigger, failing: Build, close the hub mid-build, open another (it joins), the build
    fails. One census, and ONE warning -- from the hub the author is looking at, not the one they closed."""
    gate, calls = failing_build
    warned = []
    monkeypatch.setattr(CatalogLibrary, "_warn", lambda self, title, _text: warned.append((self, title)))
    first = CatalogLibrary(None, None, pal)
    first.cats.setCurrentRow(first._cat_kinds.index("encounter"))
    first._build_index()
    assert _wait_for(loc.build_in_flight)
    first.reject()                                    # closed mid-build
    again = CatalogLibrary(None, None, pal)
    _show_library(app, again)
    again.cats.setCurrentRow(again._cat_kinds.index("encounter"))
    assert again._index_busy, "premise: the reopened hub joined the running build"
    gate.set()
    assert _wait_for(lambda: not again._index_busy and not first._index_busy, pump=lambda: _pump(app, 1)), \
        "a hub never heard the build land"
    _pump(app)
    assert len(calls) == 1, f"the census ran {len(calls)} times: {calls}"
    assert [w for w, _t in warned] == [again], \
        f"{len(warned)} warning(s), from {['the closed hub' if w is first else 'the open hub' for w, _t in warned]}"
    assert warned[0][1] == "Couldn't build the battle index"
    assert first.build_btn.isEnabled() and again.build_btn.isEnabled(), "a button stayed stuck on Building"
    again.close()


# ======================================================================== on-screen words (GUI-first walk)
def test_the_picker_count_line_names_kinds_in_words_not_keys(app, pal):
    """The count line said "3 matches in realfield": a catalog KEY. It names the kind as the app does."""
    dlg = CatalogPicker(None, ["realfield"], "", None, pal, entries=_ROOMS, want_id=True)
    assert dlg.info.text() == "3 matches in FF9 fields", dlg.info.text()
    assert "realfield" not in dlg.info.text()
    assert forms_qt._kind_many("encounter") == "encounters"          # falls back to the Info Hub's own name
    assert forms_qt._kind_one("scene") == "battle scene" and forms_qt._kind_one("sps_template") == "SPS template"


def test_a_catalog_rows_browse_drops_under_its_box_when_the_column_is_narrow(app, pal):
    """The Gateway form's flag box was squeezed to ~50px beside Browse… ("a f…"). Its row now puts Browse… under
    the box when the column cannot hold the box's placeholder AND the button -- without raising the form's floor
    (a width floor on the box was tried: at 150% it gave the inspector a horizontal scrollbar)."""
    w, _g = forms_qt.build_form(forms.GATEWAY_SPEC, {"name": "door", "to": 4005}, pal,
                                pick=lambda catalog, current: None)
    rows = w.findChildren(forms_qt._PickRow)
    assert len(rows) == 2, "both flag fields are catalog rows"
    row = rows[0]
    box = row._e
    assert box.placeholderText() and box.floor_width() > box.minimumSizeHint().width()
    floor = box.floor_width() + row._gap() + row._b.sizeHint().width()
    assert row.side_by_side(floor) and not row.side_by_side(floor - 1)
    assert row.heightForWidth(floor - 1) > row.heightForWidth(floor), "stacked takes a second line"
    old = box.minimumSizeHint().width() + row._gap() + row._b.minimumSizeHint().width()
    assert row.minimumSizeHint().width() == old, "the form's floor did not move"
    row.resize(floor - 1, row.heightForWidth(floor - 1))
    row._place()                                  # (a hidden widget's resizeEvent waits for its show)
    assert row._b.geometry().top() > row._e.geometry().bottom(), "Browse… sits under the box"
    assert row._e.width() == row.width(), "the box takes the whole column"
    row.resize(floor + 40, row.heightForWidth(floor + 40))
    row._place()
    assert row._b.geometry().left() > row._e.geometry().right(), "Browse… sits beside the box"


def test_every_info_hub_section_says_what_it_holds_where_it_is_picked(app, pal):
    """The glossary behind the "?" button reaches the sidebar: each section row's tooltip is its line, so
    "Archetypes" or "Composites" explains itself on hover. A section with no line is a row nobody explains."""
    lib = CatalogLibrary(None, None, pal)
    rows = [(lib.cats.item(i).text(), lib._cat_kinds[i]) for i in range(1, lib.cats.count())]
    assert rows, "premise: the sidebar lists sections"
    for text, kind in rows:
        assert kind in forms_qt._HUB_HELP, f"{text!r} has no glossary line"
        tip = lib.cats.item(lib._cat_kinds.index(kind)).toolTip()
        assert tip and "<" not in tip and tip[0].isupper(), f"{text!r}: {tip!r}"
    lib.close()

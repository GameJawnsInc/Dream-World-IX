"""Form and Info Hub fences, batch 7 (GUI audit, the forms lane).

* F1 -- the dialogue box, its wrap preview and the preview's overflow note were px pins (72 / 74 / 18).
  At 125% and 150% text the note's warning was clipped and the boxes showed ~2.4 lines. Each height is now
  derived from the widget's OWN font and re-derived when the text-size dial re-renders the sheet. Fenced
  at 100 / 125 / 150 and across a live 100 -> 150 change, by reading the real line heights.
* F2 -- a bad value inside the collapsed Guided "Advanced options" drawer was invisible: the drawer now
  opens when a field in it turns bad. ``build_entity`` names the field on EVERY parse error it raises.
* F3 -- the catalog picker: Enter picks the highlighted top match, Up/Down in the search box move the list,
  and a catalog that cannot be read says why instead of "0 matches".
* F4 -- the Info Hub favours the result list (the action bar spans the dialog), long names elide in the
  middle, and a split the author drags is kept for the next Info Hub (through prefs, pinned per test).
* F5 -- the Info Hub snippet wears the app's mono family inside a padded table cell.
* F6 -- the Info Hub detail pane and its help glossary keep the keyboard focus ring (their widget sheets
  out-ranked the app sheet's ``:focus`` rule).
* F7 -- a keyboard-activated "?" concept badge opens its card under the badge, not at the mouse pointer.
* F8 -- the catalog picker frees the card picker it opens, however that picker's ``exec()`` ended.
* F9 -- one battle-index census per process: a second ``build_map`` waits for the running one, and an Info
  Hub opened while a build runs joins it instead of starting another.
* F10 -- a blank REQUIRED whole number is flagged under its box ("a whole number is required here").

Offscreen. The geometry fences compare a widget against ITS OWN font metrics, so offscreen's stub fonts
cancel out; no fence claims an absolute px width. The app sheet rides a host widget, never the
QApplication (test_qt_app_sheet_guard). No install, no thumbs cache, no real prefs: every install lookup
answers "no game" (``_no_real_install``), the prefs store is the root conftest's per-test pin plus
``prefs._path`` below, the battle index has its own tmp cache path, and every dialog under test is
answered through a seam -- nothing calls a static Qt prompt.
"""
from __future__ import annotations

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
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt                          # noqa: E402
from PySide6.QtGui import QFontMetricsF, QMouseEvent, QTextDocument             # noqa: E402
from PySide6.QtTest import QTest                                                 # noqa: E402
from PySide6.QtWidgets import (QApplication, QDialog, QLineEdit, QPlainTextEdit,  # noqa: E402
                               QVBoxLayout, QWidget)

from ff9mapkit import config, infohub, prefs                                     # noqa: E402
from ff9mapkit.battle import locate as loc                                       # noqa: E402
from ff9mapkit.editor import battle_forms, forms                                 # noqa: E402
from ff9mapkit.editor.theme import derive, pick_palette                          # noqa: E402
from ff9mapkit.infohub import Entry                                              # noqa: E402
from ff9mapkit.workspace import anim, forms_qt, style                            # noqa: E402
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
    """The battle index reads and writes a tmp cache only, and starts cold."""
    monkeypatch.setattr(loc, "_cache_dir_path", lambda: tmp_path / "battlemap")
    monkeypatch.setattr(loc, "_cache_file_path", lambda: tmp_path / "battlemap" / "battlemap.json")
    monkeypatch.setattr(forms_qt, "_locate_mod", None)
    loc._MEMO.clear()
    yield
    loc._MEMO.clear()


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
    note.setText("⚠ 1 line(s) may overflow the window — verify in-game.")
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
    assert forms_qt._saved_split() == dragged
    again = CatalogLibrary(None, None, pal)
    _show_library(app, again)
    assert abs(again._split.sizes()[1] - dragged[1]) <= 2, (again._split.sizes(), dragged)
    again.close()


def test_an_undragged_split_is_not_a_preference(app, pal, _private_prefs):
    """The first-show allocation is computed, maybe under a squeeze: saving it would make it permanent."""
    lib = CatalogLibrary(None, None, pal)
    _show_library(app, lib, width=700)
    lib.reject()
    assert forms_qt._saved_split() is None


@pytest.mark.parametrize("saved, space, want", [
    ([200, 500, 300], 1000, [200, 500, 300]),        # same space: as dragged
    ([200, 500, 300], 2000, [300, 1062, 638]),       # wider: the sidebar stops at its ask, the rest in ratio
    ([200, 750, 50], 1000, [200, 550, 250]),         # a detail dragged under its floor is held to it
    ([0, 500, 500], 1000, [0, 500, 500]),            # a sidebar collapsed to 0 was CHOSEN: it stays shut
    ([200, 0, 800], 1000, [200, 0, 800]),            # ...and so does a collapsed list
])
def test_a_saved_split_is_refitted_to_the_space(saved, space, want):
    assert forms_qt._fit_saved_split(saved, space, cat_w=300, m_min=120, d_min=250) == want


@pytest.mark.parametrize("junk", [None, [1, 2], [1, 2, -3], [0, 0, 0], ["a", 1, 2], [True, 1, 2], "x"])
def test_a_garbage_split_pref_is_ignored(junk, _private_prefs):
    prefs.put(forms_qt._SPLIT_PREF, junk)
    assert forms_qt._saved_split() is None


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
    shown = []
    monkeypatch.setattr(forms_qt, "QWhatsThis", SimpleNamespace(
        showText=lambda pos, html_, w=None: shown.append(QPoint(pos))))
    btn, _html = forms_qt._concept_badge("story-flag", pal)
    host = QWidget()
    host.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    QVBoxLayout(host).addWidget(btn)
    host.move(400, 300)
    host.show()
    _pump(app)
    want = btn.mapToGlobal(btn.rect().bottomLeft())
    from PySide6.QtGui import QCursor
    QCursor.setPos(3, 3)                             # the pointer is far from the badge (a keyboard user)
    assert QCursor.pos() != want, "the pointer sits on the badge's corner -- fence void"
    btn.setFocus()
    QTest.keyClick(btn, Qt.Key.Key_Space)            # activated from the KEYBOARD
    _pump(app)
    assert shown == [want], f"the card opened at {shown}, the badge's corner is {want}"
    host.close()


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

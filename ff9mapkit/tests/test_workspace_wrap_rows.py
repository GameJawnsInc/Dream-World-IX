"""Rows that WRAP: ``workspace.widgets.wrap_rows`` / ``WrapRowsDelegate`` / ``soften``.

The Problems list scrolled sideways: every long row was a stub, and at the console's default height
the horizontal scrollbar sat on the one row there was room for. The Cutscene tab's staging list had
already been made to wrap, with a private delegate; that mechanism is now one helper and these are
its fences -- on a bare ``QListWidget`` under the app's stylesheet, because the delegate's whole job
is to agree with what the STYLE paints.

Offscreen stubs the font database, so no px value here is the real app's. Every assertion is a
RELATION between what the view laid out and what the same font needs, which holds for any font. The
native numbers are in ``tools/gui_snap.py console:rows``.
"""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtCore import QPointF, QSize, Qt                                       # noqa: E402
from PySide6.QtGui import QColor, QIcon, QPixmap, QTextLayout, QTextOption          # noqa: E402
from PySide6.QtWidgets import (                                                     # noqa: E402
    QAbstractItemView, QApplication, QListView, QListWidget, QListWidgetItem, QStyle, QStyleOptionViewItem,
)

from ff9mapkit.editor.theme import pick_palette                                     # noqa: E402
from ff9mapkit.workspace import style, widgets                                      # noqa: E402

ZW = "\u200b"
LONG = ("the Blender scene beside this field still places “Boletta” by name — rename it there too, "
        "or “Morel” loses its place")
PATH = (r"[Errno 13] Permission denied: "
        r"'C:\Users\mog\Documents\DreamWorldProjects\glade-of-the-first-snow\boletta.field.toml'")
SHORT = "ok"
INK = "#ff00ff"                                   # no theme paints this: the test icon's own colour


@pytest.fixture(scope="module")
def app():
    from ff9mapkit.workspace.shell import _apply_app_theme
    a = QApplication.instance() or QApplication([])
    _apply_app_theme(a, pick_palette("dark"))     # the Fusion base the sheet is written against
    return a


def _pump(app, n=6):
    for _ in range(n):
        app.processEvents()


@pytest.fixture
def lists(app):
    made = []

    def make(width, rows, *, icon=False, height=400, sheet=True, density="comfortable"):
        lst = QListWidget()
        if sheet:                                 # the app's own sheet (the Workspace sets it on the
            lst.setStyleSheet(style.qss(pick_palette("dark"), density))   # window): its item padding
        lst.setIconSize(QSize(16, 16))            # and rail are what the delegate has to agree with
        widgets.wrap_rows(lst)
        lst.resize(width, height)
        for text in rows:
            it = QListWidgetItem(text)
            if icon:
                pm = QPixmap(16, 16)
                pm.fill(QColor(INK))
                it.setIcon(QIcon(pm))
            lst.addItem(it)
        lst.show()
        _pump(app)
        made.append(lst)
        return lst

    yield make
    for lst in made:
        lst.close()
        lst.deleteLater()


def _needs(text, font, width):
    """``(height, lines, widest line)`` of ``text`` wrapped at ``width`` -- measured here, with the wrap
    mode Qt's item painter uses, NOT by asking the delegate under test."""
    lay = QTextLayout(text, font)
    opt = QTextOption()
    opt.setWrapMode(QTextOption.WrapMode.WordWrap)
    lay.setTextOption(opt)
    lay.beginLayout()
    h, n, widest = 0.0, 0, 0.0
    while True:
        line = lay.createLine()
        if not line.isValid():
            break
        line.setLineWidth(width)
        line.setPosition(QPointF(0, h))
        h += line.height()
        widest = max(widest, line.naturalTextWidth())
        n += 1
    lay.endLayout()
    return h, n, widest


def _row(lst, i):
    """The row as the STYLE lays it out: ``(option, row rect, text rect, the width text is painted at)``."""
    it = lst.item(i)
    rect = lst.visualItemRect(it)
    opt = QStyleOptionViewItem()
    lst.initViewItemOption(opt)
    opt.rect = rect
    lst.itemDelegate().initStyleOption(opt, lst.indexFromItem(it))
    tr = lst.style().subElementRect(QStyle.SubElement.SE_ItemViewItemText, opt, lst)
    tm = lst.style().pixelMetric(QStyle.PixelMetric.PM_FocusFrameHMargin, None, lst) + 1
    return opt, rect, tr, tr.width() - 2 * tm


def _height(lst, i):
    return lst.visualItemRect(lst.item(i)).height()


# =========================================================================== soften
@pytest.mark.parametrize("room", (0, 6, 40))
def test_soften_changes_nothing_a_reader_can_see(room):
    for s in (LONG, PATH, SHORT, "", "a_b.c:d", "x" * 90, "two  spaces\tand\na newline"):
        assert widgets.soften(s, room).replace(ZW, "") == s


def test_soften_takes_nothing_at_all():
    assert widgets.soften("") == "" and widgets.soften(None) == ""


def test_a_path_can_break_after_each_separator():
    out = widgets.soften(PATH)
    assert "\\" + ZW in out and "." + ZW in out, "a Windows path still has nowhere to break"
    assert out.startswith("[Errno 13] Permission denied: "), "short words were touched"
    assert not out.endswith(ZW)


@pytest.mark.parametrize("room", (0, 8, 40))
def test_a_run_with_no_separator_is_cut_to_what_the_column_holds(room):
    pieces = widgets.soften("x" * 90, room).split(ZW)
    most = min(room, widgets._SOFT_CHUNK) if room else widgets._SOFT_CHUNK
    assert max(len(p) for p in pieces) <= most, f"a piece of {max(len(p) for p in pieces)} in room for {most}"


def test_an_ordinary_long_word_is_left_whole_where_it_fits():
    assert ZW not in widgets.soften("a misconfigured archetype"), "a 13-letter word was split"
    assert ZW not in widgets.soften("misconfigured", 30)
    assert ZW in widgets.soften("misconfigured", 6), "in a column six characters wide it has to break"


def test_a_short_token_is_never_given_a_break():
    """``npc:0`` and ``T.field.toml`` hold separators and fit on any line the app can show: split
    across two lines they stop reading as one name."""
    assert ZW not in widgets.soften("npc:0 in T.field.toml, set_flag = 1")
    assert ZW not in widgets.soften("npc:0 in T.field.toml", 40)


# =========================================================================== the view
def test_wrap_rows_sets_the_view_up_as_one(lists):
    lst = lists(300, [SHORT])
    assert lst.wordWrap()
    assert lst.horizontalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAlwaysOff
    assert lst.resizeMode() == QListView.ResizeMode.Adjust
    assert lst.verticalScrollMode() == QAbstractItemView.ScrollMode.ScrollPerPixel
    assert isinstance(lst.itemDelegate(), widgets.WrapRowsDelegate)


@pytest.mark.parametrize("width", (241, 360, 523))      # an odd width too: a rounding seam has a parity
@pytest.mark.parametrize("icon", (False, True))
@pytest.mark.parametrize("look", ("comfortable", "compact", "no sheet"))
def test_a_row_is_exactly_as_tall_as_its_text(lists, width, icon, look):
    """Too short and Qt ends the row in an ellipsis (the last line of the sentence is gone); a line
    too tall and every row carries a blank line. Both are a hint wrapped at a width the paint is not."""
    lst = lists(width, [LONG, PATH, SHORT], icon=icon, sheet=look != "no sheet",
                density=look if look != "no sheet" else "comfortable")
    assert lst.horizontalScrollBar().maximum() == 0, "the list scrolls sideways"
    for i in range(lst.count()):
        opt, rect, tr, w = _row(lst, i)
        h, n, widest = _needs(opt.text, opt.font, w)
        one = _needs("Ag", opt.font, 10_000)[0]
        assert rect.right() <= lst.viewport().width(), f"row {i} runs past the list's edge"
        assert tr.height() >= h - 0.5, f"row {i}: {tr.height()}px for text that needs {h:.0f} ({n} lines)"
        assert tr.height() < h + one, f"row {i}: {tr.height()}px for text that needs {h:.0f} -- a spare line"
        assert widest <= w + 0.5, f"row {i}: a line {widest:.0f}px wide in {w}px -- an unbroken run"
    assert _height(lst, 0) > _height(lst, 2), "a sentence is no taller than a word: nothing wrapped"


def test_rows_wrap_again_when_the_column_is_resized(app, lists):
    lst = lists(520, [LONG])
    wide = _height(lst, 0)
    lst.resize(240, 400)
    _pump(app)
    narrow = _height(lst, 0)
    assert narrow > wide, "the row kept the height it had in the wide column"
    lst.resize(520, 400)
    _pump(app)
    assert _height(lst, 0) == wide


def test_the_items_own_text_is_never_changed(lists):
    """The break opportunities are for the painter. ``item.text()`` is what the shell compares against
    an output line to find a row's anchor, and what a copy would take."""
    lst = lists(260, [PATH])
    assert lst.item(0).text() == PATH and ZW not in lst.item(0).text()
    assert ZW in _row(lst, 0)[0].text, "...and the painted text can break"


def test_a_row_taller_than_the_pane_can_be_read_to_its_end(app, lists):
    """Scrolling by ITEM puts a row's top at the pane's top and can go no further: in a pane shorter
    than a wrapped row, its last lines were unreachable."""
    lst = lists(240, [LONG, PATH], height=44)
    total = _height(lst, 0) + _height(lst, 1)
    bar = lst.verticalScrollBar()
    assert total > 3 * lst.viewport().height(), "the pane is not short enough for this test to mean anything"
    assert bar.maximum() >= total - lst.viewport().height() - 2, "the scroll range is counted in rows"
    bar.setValue(bar.maximum())
    _pump(app)
    assert lst.visualItemRect(lst.item(1)).bottom() <= lst.viewport().height() + 1, \
        "the last row's last line cannot be scrolled into view"


# =========================================================================== the icon
def _ink(lst):
    """``(rows of the grab holding the test icon's colour, how many pixels of it)``."""
    img = lst.viewport().grab().toImage()
    want = QColor(INK).rgb()
    ys, count = [], 0
    for y in range(img.height()):
        hits = sum(1 for x in range(img.width()) if img.pixel(x, y) == want)
        if hits:
            ys.append(y)
            count += hits
    return ys, count, img.devicePixelRatio()


def test_a_wrapped_rows_icon_is_on_its_first_line(lists):
    """Qt centres the icon on the whole row. In a pane that shows one line of a three-line row, the
    line was on screen and the mark saying whether it is an error was not."""
    lst = lists(240, [LONG], icon=True)
    opt, rect, tr, w = _row(lst, 0)
    h, n, _widest = _needs(opt.text, opt.font, w)
    assert n >= 3, "the row did not wrap enough for this test to mean anything"
    line = h / n
    ys, count, dpr = _ink(lst)
    assert count == round(16 * dpr) ** 2, f"the icon was drawn {count / (16 * dpr) ** 2:.2f} times"
    centre = (min(ys) + max(ys) + 1) / 2 / dpr
    first = tr.top() + (tr.height() - h) / 2 + line / 2
    assert abs(centre - first) <= 1.5, f"icon centred at {centre}, the first line at {first:.1f}"
    assert centre < rect.center().y() - line / 2, "the icon is still centred on the whole row"


def test_a_one_line_rows_icon_is_exactly_where_qt_puts_it(lists):
    lst = lists(400, [SHORT], icon=True)
    opt, _rect, _tr, _w = _row(lst, 0)
    stock = lst.style().subElementRect(QStyle.SubElement.SE_ItemViewItemDecoration, opt, lst)
    base = QStyleOptionViewItem()
    lst.initViewItemOption(base)
    base.rect = lst.visualItemRect(lst.item(0))
    assert lst.itemDelegate().first_line_icon_rect(base, lst.indexFromItem(lst.item(0))) == stock
    ys, count, dpr = _ink(lst)
    assert count == round(16 * dpr) ** 2
    assert abs((min(ys) + max(ys) + 1) / 2 / dpr - (stock.center().y() + 0.5)) <= 1.0


def test_the_sheet_really_pads_these_rows(lists):
    """Calibration: the fences above mean nothing if the test list is not under the app's sheet (it
    was not, at first -- the Workspace sets the sheet on its window, not on the application)."""
    padded, bare = lists(300, [SHORT], icon=True), lists(300, [SHORT], icon=True, sheet=False)
    assert _row(padded, 0)[2].top() > _row(bare, 0)[2].top()
    assert _row(padded, 0)[2].left() > _row(bare, 0)[2].left()


def test_an_icon_taller_than_a_line_stays_inside_its_row(lists):
    """With no row padding and a small font the first line is shorter than the icon; centred on it,
    the icon's top edge was above the row and lost to the clip."""
    lst = lists(240, [LONG], icon=True, sheet=False)
    ys, count, dpr = _ink(lst)
    assert count == round(16 * dpr) ** 2, "part of the icon was clipped away"
    assert min(ys) >= lst.visualItemRect(lst.item(0)).top()


def test_a_row_with_no_icon_gets_none(lists):
    lst = lists(240, [LONG])
    base = QStyleOptionViewItem()
    lst.initViewItemOption(base)
    base.rect = lst.visualItemRect(lst.item(0))
    assert lst.itemDelegate().first_line_icon_rect(base, lst.indexFromItem(lst.item(0))).isNull()
    assert _ink(lst)[1] == 0


# =========================================================================== the call sites
def test_the_cutscene_tabs_staging_list_wraps_through_the_same_helper(app):
    """It was the first list to wrap, with a delegate of its own. One mechanism now."""
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace import cutscenedoc
    doc = cutscenedoc.CutsceneDoc(pick_palette("dark"))
    try:
        assert isinstance(doc.stage_list.itemDelegate(), widgets.WrapRowsDelegate)
        assert doc.stage_list.wordWrap()
        assert doc.stage_list.verticalScrollMode() == QAbstractItemView.ScrollMode.ScrollPerPixel
        assert not hasattr(cutscenedoc, "_WrapHintDelegate"), "a second wrap delegate is back"
    finally:
        doc.close()
        doc.deleteLater()

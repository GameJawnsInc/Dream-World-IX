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


# =========================================================================== a pane's floor
def _first_line_end(lst, i):
    opt, _rect, tr, w = _row(lst, i)
    h, n, _widest = _needs(opt.text, opt.font, w)
    return tr.top() + (tr.height() - h) / 2 + h / n


@pytest.mark.parametrize("look", ("comfortable", "compact", "no sheet"))
@pytest.mark.parametrize("icon", (False, True))
def test_first_line_bottom_is_where_the_first_line_really_ends(lists, look, icon):
    """``first_line_bottom`` is what a pane's minimum height is built from, so it is held to rows as
    the view really lays them out -- with their icon, which makes a row 2 px taller and moves its
    text down by one (the first cut measured a row with no icon and was a pixel short at three sizes).

    EXACT for a one-line first row, and never short of a wrapped one: where the icon is taller than
    a line of text (the offscreen stub font; never the app's), a one-line row centres its text
    against the icon and starts it lower, so that is the case the floor has to hold."""
    lst = lists(300, [SHORT, LONG], icon=icon, sheet=look != "no sheet",
                density=look if look != "no sheet" else "comfortable")
    if not icon:
        lst.setIconSize(QSize())                  # a list that shows no icons says so
    got = widgets.first_line_bottom(lst)
    one, wrapped = _first_line_end(lst, 0), _first_line_end(lst, 1) - lst.visualItemRect(lst.item(1)).top()
    assert one - 0.01 <= got < one + 1, f"{look}, icon={icon}: said {got}, a one-line row's line ends at {one:.1f}"
    assert got >= wrapped - 0.01, f"{look}, icon={icon}: said {got}, a wrapped row's first line ends at {wrapped:.1f}"


# =========================================================================== a label that is cut
def _font():
    return QApplication.font()        # needs the application: every caller takes the `app` fixture


def test_clamp_lines_shows_whole_lines_and_says_when_it_stops(app):
    font = _font()
    _n, line, total = widgets.wrapped_lines(LONG, font, 180)
    n = round(total / line)
    assert n >= 4, "the sample does not wrap enough for this test to mean anything"
    every, _lh, cut = widgets.clamp_lines(LONG, font, 180, total)
    assert not cut and len(every) == n and "…" not in "".join(every)
    assert " ".join(every).split() == LONG.split(), "the lines are not the text"
    two, _lh, cut = widgets.clamp_lines(LONG, font, 180, 2 * line)
    assert cut and len(two) == 2 and two[0] == every[0] and two[1].endswith("…"), two
    one, _lh, cut = widgets.clamp_lines(LONG, font, 180, line)
    assert cut and len(one) == 1 and one[0].endswith("…") and one[0][:6] == every[0][:6]


def test_clamp_lines_always_shows_one_line_and_never_half_of_another(app):
    font = _font()
    _n, line, _total = widgets.wrapped_lines(LONG, font, 180)
    assert len(widgets.clamp_lines(LONG, font, 180, 2)[0]) == 1, "no room at all still shows a line"
    assert len(widgets.clamp_lines(LONG, font, 180, 1.9 * line)[0]) == 1, "0.9 of a line was counted as a line"
    assert widgets.clamp_lines("", font, 180, 100) == ([], 0.0, False)
    assert widgets.clamp_lines(None, font, 180, 100) == ([], 0.0, False)


def test_a_cut_line_keeps_its_leading_spaces(app):
    """The result line opens with two spaces before its glyph. Stripped, a cut result started 7 px
    left of where a whole one does (seen in the render)."""
    font = _font()
    _n, line, _total = widgets.wrapped_lines("  " + LONG, font, 180)
    assert widgets.clamp_lines("  " + LONG, font, 180, line)[0][0].startswith("  t")


def _label(app, text, width, height, *, sheet=True):
    lab = widgets.ClampLabel(text)
    lab.setProperty("role", "banner")
    lab.setProperty("state", "warn")
    if sheet:
        lab.setStyleSheet(style.qss(pick_palette("dark")))
    lab.setWordWrap(True)
    lab.resize(width, height)
    lab.show()
    _pump(app)
    return lab


def _text_rows(lab):
    """Rows of the grab that hold the label's text ink (its foreground colour)."""
    img = lab.grab().toImage()
    want = lab.palette().color(lab.foregroundRole()).rgb()
    return [y for y in range(img.height()) if any(img.pixel(x, y) == want for x in range(img.width()))]


def test_a_label_with_room_is_a_plain_label(app):
    lab = _label(app, LONG, 300, 10)
    try:
        lab.resize(300, lab.heightForWidth(300))
        _pump(app)
        assert not lab.clamped() and lab.toolTip() == ""
    finally:
        lab.close()
        lab.deleteLater()


def test_a_label_cut_short_shows_a_whole_line_and_keeps_the_rest_in_its_tooltip(app):
    """What a QLabel does here is draw from above its own box: the first line's top is cut off and
    the next line's top shows under it. A cut label must look like a ONE-LINE label instead."""
    one = _label(app, "the Blender", 300, 10)
    try:
        h = one.heightForWidth(300)                     # the box of a one-line result
        one.resize(300, h)
        cut = _label(app, LONG, 300, h)                 # ...and a five-line result given the same box
        try:
            _pump(app)
            assert cut.clamped() and cut.toolTip() == LONG and cut.text() == LONG
            a, b = _text_rows(one), _text_rows(cut)
            assert a and b, "no text was painted"
            box = cut.contentsRect()
            assert min(b) >= box.top() and max(b) <= box.bottom(), \
                f"the cut text runs outside its box: rows {min(b)}..{max(b)} in {box.top()}..{box.bottom()}"
            assert abs(min(a) - min(b)) <= 2 and abs(max(a) - max(b)) <= 2, \
                f"a cut result does not sit where a one-line result does: {min(a)}..{max(a)} vs {min(b)}..{max(b)}"
        finally:
            cut.close()
            cut.deleteLater()
    finally:
        one.close()
        one.deleteLater()


def test_a_cut_label_is_painted_by_the_clamp_and_a_whole_one_by_qt(app, monkeypatch):
    """The wiring. The pixel test above cannot tell a cut ClampLabel from a QLabel in the same box
    under the offscreen stub font (proved by making one paint as the other: it still passed); the
    picture is judged natively, by ``gui_snap console:floor``. What CAN be held here is which code
    paints: the clamp's own lines when the label is cut, and Qt, untouched, when it is not."""
    calls = []
    real = widgets.clamp_lines
    monkeypatch.setattr(widgets, "clamp_lines", lambda *a, **k: calls.append(a[0]) or real(*a, **k))
    lab = _label(app, LONG, 300, 10)
    try:
        lab.resize(300, lab.heightForWidth(10_000))     # one line of room for a five-line text
        _pump(app)
        calls.clear()
        lab.grab()
        assert calls == [LONG], "a cut label was not painted from the clamp's lines"
        lab.resize(300, lab.heightForWidth(300))        # all the room it asks for
        _pump(app)
        calls.clear()
        lab.grab()
        assert calls == [], "a label with room for its text was not left to Qt"
    finally:
        lab.close()
        lab.deleteLater()


def test_the_tooltip_goes_when_the_label_gets_its_room_back(app):
    lab = _label(app, LONG, 300, 10)
    try:
        lab.resize(300, lab.heightForWidth(10_000))     # one line of room
        _pump(app)
        assert lab.clamped() and lab.toolTip() == LONG
        lab.resize(300, lab.heightForWidth(300))
        _pump(app)
        assert not lab.clamped() and lab.toolTip() == ""
        lab.setText("ok")
        assert lab.toolTip() == ""
    finally:
        lab.close()
        lab.deleteLater()


# =========================================================================== the source itself
def test_no_workspace_source_holds_a_literal_line_separator():
    """U+2028 / U+2029 inside a string literal is legal Python and breaks every LINE-BASED reader of
    the file: ``str.splitlines`` splits there, so a grep, a patch anchor and a test that reads source
    lines all see a line cut in two. Two of them reached widgets.py through an edit that meant to
    write the escape (and a mutation run then printed nothing at all). Written here by code point,
    so this file cannot fail its own check."""
    from pathlib import Path

    import ff9mapkit.workspace as pkg
    bad = {}
    for f in sorted(Path(pkg.__file__).parent.glob("*.py")):
        text = f.read_text(encoding="utf-8")
        n = sum(text.count(chr(c)) for c in (0x2028, 0x2029))
        if n:
            bad[f.name] = n
    assert not bad, f"literal line/paragraph separators in source: {bad} -- write the escape instead"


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

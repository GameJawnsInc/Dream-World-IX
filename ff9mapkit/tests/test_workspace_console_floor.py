"""The console's minimum height follows the text size (and the density).

It was 120 px at every size. That is what the Problems column needs at 100% -- its heading, a one-line
result, the first line of the first row -- and the floor is where the console SITS in a window of
ordinary height, because the documents above hold their own minimum. At 150% it showed 32 px of a 46 px
result line and 22 px of a list whose first line ends at 38 (native: ``tools/gui_snap.py console:floor``,
which prints the real numbers at each rung).

Offscreen stubs the font database, so no px here is the app's. Every assertion is a RELATION between
what the layout gave and what the same font needs, read at runtime -- and the squeeze itself is
calibrated (the body must be AT its minimum, or the test proved nothing).
"""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication, QStyle, QStyleOptionViewItem      # noqa: E402

from ff9mapkit import prefs                                                   # noqa: E402
from ff9mapkit.editor import feedback as fb                                   # noqa: E402
from ff9mapkit.workspace import anim, widgets                                 # noqa: E402

NOTE = "renamed in 2 other rows that named “Boletta”: Staff, Morel: Shall I open the gate? (2)"
WARN = "the Blender scene beside this field still places “Boletta” by name — rename it there too"
LONG_HEADLINE = ("Saved the field and every other field of the campaign that had unsaved changes, "
                 "eleven of them in all, though two could not be written and are still open")


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _pump(app, n=8):
    for _ in range(n):
        app.processEvents()


@pytest.fixture
def win(app):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.shell import Workspace, _apply_app_theme
    anim.set_enabled(False)
    pal = pick_palette("dark")
    _apply_app_theme(app, pal)
    w = Workspace(pal)
    w.resize(1400, 1000)                      # tall enough that the console CAN be pulled open at 150%
    w.show()
    _pump(app)
    yield w
    w._maybe_prompt_unsaved = lambda **_kw: True
    w.close()


def _squeeze(win, app, headline="Saved GLADE"):
    """Show a result with two rows and let the documents take every px the console will give up."""
    win._show_problems(fb.Verdict(fb.WARN, headline), [fb.Problem(fb.OK, NOTE), fb.Problem(fb.WARN, WARN)])
    _pump(app)
    sizes = win._vsplit.sizes()
    win._vsplit.setSizes([sum(sizes), 0])
    _pump(app)
    assert win.console_body.height() == win.console_body.minimumHeight(), \
        "calibration: the console is not at its floor, so nothing below is about the floor"


def _one_line(banner):
    """What ONE line of the result needs, box and all. Not ``heightForWidth(width())``: offscreen the
    stub font is wide enough that even "Saved GLADE" wraps at 150%, and the floor promises a line."""
    return banner.heightForWidth(100_000)


def _parts(win):
    lay = win.problems_page.layout()
    m = lay.contentsMargins()
    return (m.top() + win._prob_head.height() + lay.spacing() + win.banner.height() + lay.spacing()
            + win.problems.height() + m.bottom())


def _first_line_ends(lst):
    """Where the first row's first line ends in the viewport -- from the row as it is really laid out
    and the painter's own line height, NOT from ``widgets.first_line_bottom`` (the thing under test)."""
    it = lst.item(0)
    opt = QStyleOptionViewItem()
    lst.initViewItemOption(opt)
    opt.rect = lst.visualItemRect(it)
    lst.itemDelegate().initStyleOption(opt, lst.indexFromItem(it))
    tr = lst.style().subElementRect(QStyle.SubElement.SE_ItemViewItemText, opt, lst)
    tm = lst.style().pixelMetric(QStyle.PixelMetric.PM_FocusFrameHMargin, None, lst) + 1
    _n, line, total = widgets.wrapped_lines(opt.text, opt.font, tr.width() - 2 * tm)
    return tr.top() + (tr.height() - total) / 2 + line, line


# =========================================================================== the floor holds its parts
@pytest.mark.parametrize("pct", prefs.TEXT_SCALES)
@pytest.mark.parametrize("density", prefs.DENSITIES)
def test_at_its_floor_the_console_shows_a_whole_result_and_a_whole_line(win, app, pct, density):
    from ff9mapkit.workspace.shell import _CONSOLE_BODY_FLOOR
    win._apply_density(density)
    win._apply_text_scale(pct)
    _squeeze(win, app)
    banner, lst = win.banner, win.problems
    assert banner.height() >= _one_line(banner), \
        f"{pct}% {density}: the result line has {banner.height()} px and needs {_one_line(banner)}"
    ends, line = _first_line_ends(lst)
    assert lst.viewport().height() >= ends - 0.5, \
        f"{pct}% {density}: {lst.viewport().height()} px of list, and its first line ends at {ends:.0f}"
    if win.console_body.minimumHeight() > _CONSOLE_BODY_FLOOR:      # the MEASURED floor, not the old 120
        assert lst.viewport().height() < ends + line, \
            f"{pct}% {density}: the floor holds a second line it was not asked for ({lst.viewport().height()} px)"


@pytest.mark.parametrize("pct", prefs.TEXT_SCALES)
@pytest.mark.parametrize("headline", ("Saved GLADE", LONG_HEADLINE), ids=("one line", "wraps"))
def test_nothing_sticks_out_of_the_column_at_the_floor(win, app, pct, headline):
    """The parts the layout laid out add up to the column, to the pixel. A result that WRAPS asks for
    more than the floor has; the layout then caps the result and the list at one height, and with a
    floor that only summed their needs the cap fell a px under the list's own minimum -- the list
    stuck out of the column by that px and lost its bottom border (125% and 150%)."""
    win._apply_text_scale(pct)
    _squeeze(win, app, headline=headline)
    assert _parts(win) == win.problems_page.height(), \
        f"{pct}%: the column's parts come to {_parts(win)} px in a column of {win.problems_page.height()}"
    rows, body = win._console_floors()
    assert win.problems.minimumHeight() == rows and win.console_body.minimumHeight() == body
    assert win.problems.height() >= rows


def test_the_floor_grows_with_the_text_and_never_drops_under_the_old_one(win, app):
    from ff9mapkit.workspace.shell import _CONSOLE_BODY_FLOOR
    seen = []
    for pct in sorted(prefs.TEXT_SCALES):
        win._apply_text_scale(pct)
        _pump(app)
        seen.append(win._console_floors())
    rows = [r for r, _b in seen]
    bodies = [b for _r, b in seen]
    assert rows == sorted(rows) and rows[-1] > rows[0], f"the list's floor does not follow the text: {rows}"
    assert bodies == sorted(bodies) and min(bodies) >= _CONSOLE_BODY_FLOOR, bodies


# =========================================================================== it is kept in step
def test_the_dial_moves_the_floor_and_moves_it_back(win, app):
    """Both floors are px set from Python: a re-render of the sheet cannot reach them."""
    start = (win.problems.minimumHeight(), win.console_body.minimumHeight())
    assert start == win._console_floors()
    win._apply_text_scale(150)
    _pump(app)
    big = (win.problems.minimumHeight(), win.console_body.minimumHeight())
    assert big == win._console_floors(), "the floor on the widgets is not the floor at this text size"
    assert big[0] > start[0], "at 150% the list's floor is still the one it had at 100%"
    win._apply_text_scale(100)
    _pump(app)
    assert (win.problems.minimumHeight(), win.console_body.minimumHeight()) == start, "the floor ratcheted"


def test_the_density_moves_the_floor_too(win, app):
    """A row's padding is part of what the list's floor holds."""
    win._apply_density("comfortable")
    _pump(app)
    roomy = win.problems.minimumHeight()
    win._apply_density("compact")
    _pump(app)
    assert win.problems.minimumHeight() == win._console_floors()[0]
    assert win.problems.minimumHeight() < roomy, "compact rows left the floor where comfortable rows put it"


def test_a_long_result_does_not_take_the_lists_line(win, app):
    """A result that wraps to three lines wants more than the floor has. The list still gets its
    line: without a floor of its own it shared the room evenly with the result, whatever each needed
    -- which is also why, at 100%, the result line had 36 of its 37 px for as long as the floor was 120."""
    _squeeze(win, app, headline=LONG_HEADLINE)
    lst = win.problems
    assert win.banner.heightForWidth(win.banner.width()) > win.banner.height(), \
        "calibration: the headline is not long enough to want more than it got"
    assert win.banner.height() >= _one_line(win.banner), "...and it still has its first line"
    ends, _line = _first_line_ends(lst)
    assert lst.viewport().height() >= ends - 0.5, "the long result took the list's line"
    assert lst.height() >= lst.minimumHeight()


def test_a_result_that_is_cut_says_so_and_keeps_its_words(win, app):
    """The result line is a ClampLabel: one whole line and an ellipsis, the rest in its tooltip."""
    assert isinstance(win.banner, widgets.ClampLabel)
    _squeeze(win, app, headline=LONG_HEADLINE)
    assert win.banner.clamped() and LONG_HEADLINE in win.banner.toolTip()
    assert LONG_HEADLINE in win.banner.text(), "the text other code reads was shortened"
    _squeeze(win, app)                                   # a short result: nothing is cut, no tooltip
    if win.banner.height() >= win.banner.heightForWidth(win.banner.width()):
        assert not win.banner.clamped() and win.banner.toolTip() == ""


# =========================================================================== the collapsed strip
def test_the_collapsed_strip_follows_the_dial(win, app):
    """Collapsed, the panel is pinned to its header's height -- in px, at the size it was collapsed at.
    At 150% the strip stayed 32 px tall under a 41 px header."""
    win._toggle_console(expand=False)
    _pump(app)
    small = win.console_panel.maximumHeight()
    assert small == win._console_head_h()
    win._apply_text_scale(150)
    _pump(app)
    head = win._console_head_h()
    assert head > small, "calibration: the header did not grow with the text"
    assert win.console_panel.maximumHeight() == head, "the strip is still pinned at its old height"
    assert win.console_panel.height() == head
    win._apply_text_scale(100)
    _pump(app)
    assert win.console_panel.maximumHeight() == small == win.console_panel.height()


def test_an_open_console_is_not_pinned_by_the_sync(win, app):
    win._toggle_console(expand=True)
    _pump(app)
    win._apply_text_scale(125)
    _pump(app)
    assert win.console_panel.maximumHeight() > 10_000, "an OPEN console was pinned to its header's height"
    assert win.console_body.isVisible()

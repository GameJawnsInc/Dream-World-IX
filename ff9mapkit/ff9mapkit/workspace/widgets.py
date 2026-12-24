"""Shared Qt widget helpers for the Workspace.

PySide6-only: the application-wide wheel guard (:class:`WheelGuard`) and the empty-state list
(:class:`PlaceholderListWidget`).
"""

from __future__ import annotations

import math
import re

import shiboken6
from PySide6 import QtGui as _QtGui                # Qt.mightBeRichText lives on QtGui's Qt namespace only
from PySide6.QtCore import QEvent, QObject, QPointF, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor, QFont, QFontInfo, QFontMetricsF, QIcon, QPainter, QPalette, QStandardItem, QStandardItemModel,
    QTextDocument, QTextLayout, QTextOption,
)
from PySide6.QtWidgets import (
    QAbstractItemView, QAbstractSpinBox, QApplication, QBoxLayout, QComboBox, QDialog, QFormLayout, QFrame,
    QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QLayout, QLineEdit, QListView, QListWidget,
    QPushButton, QScrollArea, QSizePolicy, QStyle, QStyledItemDelegate, QStyleOptionViewItem, QToolButton,
    QVBoxLayout, QWidget,
)

from . import anim, icons, style

_QWIDGETSIZE_MAX = 16777215                        # Qt's max size -- 'release the height pin' so a widget tracks content

# The gap BETWEEN cards (see `section`). The card draws its own boundary, so this gap does not have to
# carry the grouping by itself -- but it must still clearly exceed the 8px gap between rows INSIDE a card,
# or the page reads as one undifferentiated stack. 14 sits between the old 10 and the borderless 24.
# DELIBERATELY OFF-GRID, and the one number here that is: the grid's neighbours are 12 (too close to the
# 8px in-card row gap to read as a different KIND of gap) and 16 (which ties the card's own 16px interior
# padding, so a card would sit as far from its neighbour as its content sits from its own edge). The grid
# does not have to own every number -- it has to stop numbers being anonymous. This one has a reason.
SECTION_GAP = 14

# A form doc's PAGE padding -- the frame around the scrolling column of cards. One rung above the card's
# own 16px interior (widgets.section), so the page frame reads as the outer container rather than tying
# it: 24 outside, 16 inside. Applies to the form docs (Build & Deploy / Import / Co-op: a single scrolling
# column, no splitter). NOT to the splitter browsers (Models / Battle), where the panes are the page and
# edge-to-edge is the convention -- an outer margin there just eats pane width.
PAGE_PAD = style.space("space_6")


# A container that must not paint the page colour over what is behind it. THE EXACT-CLASS SELECTOR IS
# LOAD-BEARING: a bare `setStyleSheet("background: transparent;")` has an implicit universal selector,
# and a widget sheet out-ranks the app sheet regardless of specificity -- so it cascades down and beats
# `QPushButton#accent { background: $accent }`, leaving accent-fg ink on the bare page. Home's
# get-started CTA shipped that way once (1.00:1 in dracula/gruvbox -- shell.py carries the full
# history)... and then `page_column` below RECOMMITTED the bare form and silently unfilled EVERY
# button -- accent, default and quiet -- on all three form docs for two rounds. Nobody saw it because
# a default button's ink is $text (light on dark, readable on the bare page); the accent tier's dark
# ink was the tell, found by the round-9 co-op snaps. `.QWidget` matches a plain QWidget and NOT its
# subclasses, so a container goes transparent while every real control keeps its styling.
TRANSPARENT = ".QWidget { background: transparent; }"


# THE PAGE COLUMN. Home has always had one -- `body.setMaximumWidth(860)`, centred -- and the form docs
# never did, so their cards stretched to the window: measured 640 / 1102 / 1136 at a 1920 window.
#
# That was invisible until COLUMN gave the hints a real measure. A correct 380px hint inside an 1102px
# card reads at 3:1 -- a narrow ribbon stranded in a wide pane -- and the instinct is to widen the hint.
# That instinct is wrong and the arithmetic says so: 480px reads 94 characters to the line, back over the
# 75 ceiling. THE HINT WAS NEVER TOO NARROW; THE PAGE WAS TOO WIDE. A reading column is the fix, and the
# app already had one and only spent it on one screen.
#
# 860, the same number Home uses, for the reason a shared number is better than a defensible one: the two
# surfaces are the same kind of thing (a scrolling column of cards you read), and a page that is 860 here
# and 900 there has no column at all -- it has two opinions.
PAGE_W = 860


def page_column(host):
    """Home's centred reading column, for a form doc. Returns the layout to build the page INTO.

    Replaces the bare `QVBoxLayout(inner)` the three form docs each built. The sandwich is
    ``host -> centring row -> capped column -> your layout``, and the host still fills the scroll area
    (``setWidgetResizable(True)`` requires that) while the column inside it does not.

    THE STRETCH IS 20, NOT 4, AND HOME'S COMMENT IS THE RECEIPT -- this is a copied solution, not a
    copied number. At 4:1:1 the column takes 4/6 of the width, which targets 435px at the 1280 default;
    Home's was rescued only by its own 512px minimumSizeHint, which is itself propped up by
    un-word-wrapped labels. So the moment a round wrapped those labels the column would silently collapse
    to ~398. Factor 20 pins it to the cap as early as geometry allows: 604 at 1280, 860 from 1600.

    (That trap is now LIVE for these docs and was not before: COLUMN just wrapped every hint on them.)
    """
    row = QHBoxLayout(host)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(0)
    row.addStretch(1)
    col = QWidget()
    col.setStyleSheet(TRANSPARENT)                  # the universal QWidget{background-color:$bg} rule would
    #                                                 otherwise paint the page colour over the scroll's ground
    #                                                 (EXACT-CLASS, never the bare form -- see TRANSPARENT above)
    col.setMaximumWidth(PAGE_W)
    row.addWidget(col, 20)
    row.addStretch(1)
    v = QVBoxLayout(col)
    page_margins(v)
    v.setSpacing(SECTION_GAP)
    return v


#: The share of the screen's available height a modal may take: ``fit_dialog``'s clamp, and the room a dialog that
#: measures its own height (Setup & Health) fits into -- ONE number, so the two can never disagree.
MODAL_HEIGHT_SHARE = 0.85


def modal_room_height(dlg) -> int:
    """The tallest a modal may be on ``dlg``'s screen (:data:`MODAL_HEIGHT_SHARE` of the available height):
    :func:`screen_room`'s height, so the dialogs that measure their own height clamp where every other does."""
    return screen_room(dlg).height()


def fit_dialog(dlg, *, ch=64, list_rows=12, lines=0) -> None:
    """TAILOR -- size a modal from its CONTENT, in text units, clamped to the screen.

    THE LAW: A POPUP'S SIZE IS A FUNCTION OF ITS CONTENT, AND A PX CONSTANT IS NOT A FUNCTION.
    Two failure modes shipped side by side, one per direction:

      * no size at all -- Qt sums the children's sizeHints, and a QLineEdit's hint is ~17 characters
        while a QListWidget's is 256x192 REGARDLESS of its rows. Measured: New Campaign opened 309px
        wide with its Folder path truncated to "-mestorf-205c97"; the FF9 region catalog showed 6 of
        its regions behind two scrollbars in a 385x409 box.
      * resize(W, H) -- right for one font at one scale, and DEAF to the CALIBRE text dial by
        construction (the same deafness style.py documents for setFixedSize: a px constant cannot
        hear a font change).

    So the dialog asks for ``ch`` characters of its own POLISHED body font (the QSS base rule puts
    $type_body on every QWidget, so the metric moves with the dial and the fence can assert the
    relationship instead of a number); each populated QListWidget asks to show its real content up to
    ``list_rows`` rows wide enough for its longest row; ``lines`` (optional) asks for that many text
    lines of height for viewer dialogs whose content arrives after open. Everything is clamped to the
    available screen, so 150% text means a proportionally wider dialog on a monitor with the room --
    never a clipped one.

    Call it AFTER the layout is built (it reads the children), on a dialog PARENTED into the
    Workspace: the base font arrives via the parent chain, and an ORPHAN dialog would measure Qt's
    default font instead of the app's. Widths set here are MINIMUMS -- content that needs more still
    gets more, and the user can still resize.
    """
    dlg.ensurePolished()
    fm = QFontMetricsF(dlg.font())
    room = screen_room(dlg)
    max_w, max_h = room.width(), room.height()
    lay = dlg.layout()
    m = lay.contentsMargins() if lay is not None else dlg.contentsMargins()
    want_w = round(fm.averageCharWidth() * ch) + m.left() + m.right()
    dlg.setMinimumWidth(min(want_w, max_w))
    if lines:
        dlg.setMinimumHeight(min(round(fm.height() * lines) + m.top() + m.bottom(), max_h))
    fitted = []
    for lst in dlg.findChildren(QListWidget):
        if not lst.count():
            continue
        lst.ensurePolished()
        frame = 2 * lst.frameWidth()
        # The v-scrollbar allowance is unconditional: when the list DOES overflow list_rows, the bar
        # must not steal width from the longest row (that is the h-scrollbar the old box grew).
        col = lst.sizeHintForColumn(0) + frame + lst.verticalScrollBar().sizeHint().width() + 8
        lst.setMinimumWidth(min(col, int(max_w * 0.9)))
        if isinstance(lst, WholeRowList):               # it stands its own rows tall already
            continue
        row_h = lst.sizeHintForRow(0)
        if row_h > 0:
            rows = min(lst.count(), int(list_rows))
            lst.setMinimumHeight(min(rows * row_h + frame + 4, int(max_h * 0.7)))
            fitted.append((lst, row_h, frame))
    # A SQUEEZED DIALOG DOES NOT SHRINK, IT OVERPAINTS: a word-wrapped QLabel (height-for-width) draws
    # its FULL text whatever rect the layout squeezed it into -- measured at 150%, the region catalog's
    # footer painted straight across the list. So the height that does not fit the screen is given back
    # by the LIST (it scrolls; prose does not), never by squeezing, and never via adjustSize() -- which
    # silently caps a window to ~2/3 of the screen and thereby CAUSES the squeeze it should prevent.
    opens = min(max(dlg.minimumWidth(), dlg.sizeHint().width()), max_w) - m.left() - m.right()
    for body in dlg.findChildren(ScrollBody):
        body.set_opening_width(opens)
    over = dlg.sizeHint().height() - max_h
    if over > 0 and fitted:
        share = round(over / len(fitted))                   # split the deficit, don't charge it to each list
        for lst, row_h, frame in fitted:
            floor = 4 * row_h + frame + 4                  # never fewer than 4 visible rows
            lst.setMinimumHeight(max(floor, lst.minimumHeight() - share))
    hint = dlg.sizeHint()
    dlg.resize(min(hint.width(), max_w), min(hint.height(), max_h))


def exec_and_free(dlg, read=None, *, run=None, always=False):
    """Run ``dlg`` modally and FREE it once it closes; return what it answered.

    A dialog parented to a window lives as long as that window unless something deletes it, so every open
    of one nobody frees leaves one more behind for the session, holding its widgets and whatever services
    are wired into it (GUI audit K3, D1). This is the ONE freer for an exec'd dialog in the Workspace:
    ``tests/test_workspace_dialogs_b9.py`` scans ``workspace/*.py`` and fails on a dialog built without a
    free on every path out of the function that built it, and on a hand-rolled ``try``/``finally``
    ``deleteLater`` where this helper should be spent -- so a new dialog cannot ship without a free, nor
    grow a second way of freeing. (A dialog with ``WA_DeleteOnClose`` frees itself as it closes and needs
    no helper -- see below for one that goes through it anyway.)

    ``run(dlg)`` execs it: ``dlg.exec()`` by default; the shell passes its ``_run_dialog`` seam. With no
    ``read`` the answer is what ``run`` returned (a QDialog's 1/0, a QMessageBox's standard button).
    ``read`` is the reader of the dialog's widgets (its boxes, ``clickedButton()``, a picker's ``result``),
    a no-argument callable that runs BEFORE the free -- nothing may touch the dialog after this returns,
    so read everything the caller needs here and hand it back as plain values. It runs only when the
    dialog was ACCEPTED (and None comes back otherwise) unless ``always``: a QMessageBox, whose answer is
    a button rather than Accepted, and a picker whose ``result`` already says "nothing" on a cancel, read
    with ``always=True``.

    A dialog that frees itself is safe here when it frees itself LATER: ``deleteLater`` twice is
    harmless, so the card pickers' own ``deleteLater`` in ``done()`` changes nothing. A dialog with
    ``WA_DeleteOnClose`` is different: ``QDialog.exec`` deletes it outright before it returns, so it
    cannot take a ``read`` (there is nothing left to read) and there is nothing left here to free --
    the free below skips a dialog that is already gone rather than raise over the answer."""
    try:
        answer = dlg.exec() if run is None else run(dlg)
        if read is None:
            return answer
        return read() if always or answer == QDialog.DialogCode.Accepted else None
    finally:
        if shiboken6.isValid(dlg):                 # WA_DeleteOnClose: exec already deleted it
            dlg.deleteLater()


def screen_room(widget) -> QSize:
    """The most of its screen a dialog may take: 92% of the available width, :data:`MODAL_HEIGHT_SHARE` of
    the height (the rest stays for the taskbar's neighbour and the parent window's edge). :func:`fit_dialog`,
    :func:`grow_to_fit` and :func:`modal_room_height` all clamp to it, so a dialog that grows can never
    outgrow where it opened."""
    screen = widget.screen() or QApplication.primaryScreen()
    avail = screen.availableGeometry() if screen is not None else None
    if avail is None:
        return QSize(4000, 3000)
    return QSize(int(avail.width() * 0.92), int(avail.height() * MODAL_HEIGHT_SHARE))


def grow_to_fit(dlg, changed=None) -> None:
    """GROW a shown dialog (never shrink it) to the height its content now needs at its CURRENT width,
    clamped to :func:`screen_room`.

    :func:`fit_dialog` sizes a dialog once, from what it holds when it opens -- and a top-level window
    does not follow its layout afterwards. So content that appears LATER was squeezed into the old height:
    New Field's error notice got one line of a three-line refusal and OK / Cancel were cut to 23px of
    their 33px (a word-wrapped label does not shrink, it is clipped). Call this after the content changed.
    ``changed`` is the widget that changed: its geometry is re-asked up the chain to the dialog first, so
    no layout answers from a cache filled before the change. Growing stops at the screen: a dialog whose
    body scrolls (``ScrollBody``) gives the rest of the height back by scrolling.
    """
    lay = dlg.layout()
    if lay is None or not dlg.isVisible():
        return
    w = changed
    while w is not None and w is not dlg:
        w.updateGeometry()                         # drop each cached hint between the change and the dialog
        w = w.parentWidget()
    need = dlg.heightForWidth(dlg.width()) if lay.hasHeightForWidth() else -1
    if need < 0:
        need = dlg.sizeHint().height()
    need = min(max(need, dlg.minimumSizeHint().height()), screen_room(dlg).height())
    if need > dlg.height():
        dlg.resize(dlg.width(), need)


def notice(text="", *, kind="", parent=None):
    """A REPORT: something the app is telling you went wrong, or nearly did.

    DICTION's other half. A notice is not a hint and the difference is not importance, it is POSTURE: a
    hint is READ (prose you consult), a notice is GLANCED (you are interrupted by it). They had been the
    same tier -- `role="caption"` with a `state` -- which put every error at the caption rung, in grey's
    little sibling, breaking a law the sheet had written down four lines above the offending rule.

    Body rung, state-coloured, and NEVER smaller than the field it is about. `kind` is "" / "warn" /
    "error". Deliberately NOT capped to a measure: a notice is one line you glance at, and a wrapped
    column would make it prose.

    NO accessible name: a screen reader reads a label's LIVE text when its name is empty, and Qt
    announces each new text (a name-change event) only then. A notice is the label most often re-said
    after it is built -- an error, then a different error -- and a name copied from the first text froze
    the announcement there for good (see :func:`role_label`).

    THE MARK IS THE STATE'S, NOT THE WORDS'. A warn/error notice wears the alert-warn / alert-error SVG
    mark before its first line (:func:`state_mark`), kept in step with every later ``set_state`` -- so its
    text carries NO warning glyph (U+26A0 paints as a colour emoji on Windows; tests/test_gui_no_emoji.py).
    """
    lab = QLabel(text, parent)
    lab.setProperty("role", "notice")
    if kind:
        lab.setProperty("state", kind)
    lab.setWordWrap(True)
    state_mark(lab)
    return lab


def protected_words(reason: str, *, copy_button=False) -> str:
    """The read-only banner's sentence for a field ``editor.model.protected_reason`` will not save over
    (a bundled example): what it is, what that costs, and the way out -- said BEFORE the author edits.
    The Cutscene and Behavior tabs show it in a warn ``notice``. Only the reason's head is kept: its tail
    names the CLI's ``ff9mapkit new``, and the app's own door is Field > New Field (Place's wording).
    ``copy_button``: the banner has a button that makes the copy (the Cutscene tab's), and its tools
    are off, so the sentence says that instead of what Save will refuse."""
    head = reason.split(" -- ")[0]
    if copy_button:
        return (f"Read-only: {head}, so nothing here can change it. Copy it to a folder of your "
                "own to edit it.")
    return (f"Read-only: {head}, so edits on this tab cannot be saved. Copy the field to a folder of "
            "your own to edit it, or start one with Field ▸ New Field.")


class FormLayout(QFormLayout):
    """A QFormLayout whose rows are arranged for the width they are GIVEN.

    QFormLayout caches a height-for-width answer for TWO widths -- the last one asked, and its own
    size-hint width -- but keeps ONE array of per-row heights, whichever of the two was computed last.
    ``setGeometry`` then trusts the cache: if a height for its width is cached it skips the recompute and
    arranges with that array, even when the array was last filled for the OTHER width. So this order,

        heightForWidth(real width)   -> rows sized for the real width
        sizeHint / totalSizeHint     -> rows re-sized for the HINT's width (narrower: hints wrap more)
        setGeometry(real width)      -> "cached", no recompute, arranges with the hint's rows

    lays out rows that sum to MORE than the height the form was given, and ``qGeomCalc`` settles a
    shortfall by taking it from the BIGGEST row first. Measured on the NPC form: showing one error
    notice re-ordered the queries, four rows grew a hint line they did not need, and the whole 64px
    came out of the dialogue row -- its wrap-preview panel went 120px -> 64px around a fixed 74px box.
    The victim is never the row that changed, which is why this read as a preview bug.

    The cure asks again, in the one order that cannot be stale: evict the real-width slot with a
    neighbouring width, then ask for the real one, so the rows are re-sized for it just before they are
    placed. Two extra passes over a dozen rows. The eviction width must not be the hint's, or it lands in
    the other slot and evicts nothing. If Qt ever fixes the cache this is two redundant recomputes.

    AT the hint's width the fault is the same one, mirrored: the hint's slot is cached, so the arrange
    skips the recompute and uses the row array as the width asked LAST left it -- natively at 150% a narrower
    one, and the NPC form at its floor (= its hint) cut 24px from the dialogue row, the wrap preview's
    footer printed over its box (review of the merged batch 7). The hint's slot cannot be asked again
    (only ``invalidate`` empties it, and from inside ``setGeometry`` that re-posts the layout request
    for ever), so there the rows are re-sized for ONE PIXEL WIDER: never taller than the width needs,
    where the stale array could be any width's.
    """

    def setGeometry(self, rect):                   # noqa: N802 (Qt override)
        if self.hasHeightForWidth():
            w, hint = rect.width(), self.sizeHint().width()
            super().heightForWidth(w + 1 if w + 1 != hint else w + 2)
            if w != hint:                          # (at the hint, its cached slot answers: the w + 1 rows stay)
                super().heightForWidth(w)
        super().setGeometry(rect)


def probe_item_size(view, text, *, icon=None, alignment=None) -> QSize:
    """What one item showing ``text`` (and ``icon``) asks, measured by ``view``'s OWN item delegate in the
    view's font, style and sheet (its ``::item`` padding included): the row or card the view would paint.

    It answers before the view holds an item, and whatever its filter shows, so a height derived from it
    already stands at the size a fill lands on. The item lives in a one-cell model the view never shows.
    The one 'how big is one item' probe -- WholeRowList's row and both card grids' cells ask it, so the
    measure cannot drift between copies (GUI audit, batch 8 review)."""
    opt = QStyleOptionViewItem()
    view.initViewItemOption(opt)
    probe = QStandardItemModel(1, 1)
    item = QStandardItem(text)
    if icon is not None:
        item.setIcon(icon)
    if alignment is not None:
        item.setTextAlignment(alignment)
    probe.setItem(0, 0, item)
    return view.itemDelegate().sizeHint(opt, probe.index(0, 0))


class WholeRowList(QListWidget):
    """A list exactly ``rows`` of its OWN rows tall, so it never shows a cut row at any text size.

    The two 'deployed in this mod folder' ledgers (Build, Models) were ``setMaximumHeight(170)``. A px cap
    cannot hear the text-size dial, so wherever 170 less the frame was not a whole number of rows the last
    one showed cut -- measured native: 5.2 rows at 100%, 3.5 at 150% (GUI audit). The height here is
    ``rows`` times the row height the list paints with -- its first row's own size hint (the font and the
    sheet's row padding; :meth:`row_height` is the ONE place any of these lists measures its row, no call
    site measures its own), or before the first fill a probe row of one line of text, so an empty list
    already stands at the height it fills to -- plus the frame the sheet gives it (border and padding fold
    into ``frameWidth``), plus the horizontal scroll bar while one shows (a row wider than the list brings
    it, and it takes its height out of the rows).

    FIXED (min == max): a short window scrolls the page instead of cutting a row. Re-derived whenever the
    answer can change, and only then: a reset, a change to ROW 0 (inserted, removed, or given new text or
    an icon -- the one row measured), a count change that moves the rows shown (under ``at_most``),
    FontChange (the dial's new rung), StyleChange (a new frame or row padding), Polish (where a QFrame takes
    the sheet's frame -- see :meth:`event`) and the scroll bar coming or going. The rows are one line of
    text each. Not on EVERY insert: a measure goes through the style sheet, and re-measuring row 0 for
    each of the 416 rows a filter keystroke re-adds made each fill of Zidane's clips 10-25x slower than a
    plain list (GUI audit, batch 9 review) -- for an answer the first insert already had.

    ``at_most=True`` makes ``rows`` a CAP: the list stands ``min(count, rows)`` whole rows tall, never
    fewer than one (an empty list keeps one row's room), so two places sit in a two-row list and forty in
    a ``rows``-row one that scrolls. Three lists capped in px (the clip list, the where-used list, the
    palette list) showed a cut last row at some text size or before their first fill and never heard the
    dial (GUI audit, batch 9). :meth:`set_min_rows` raises the floor for a list whose rows a FILTER
    narrows: the list keeps the height its whole inventory earns, so typing does not move the page, and
    the empty rows under a narrowed filter are that inventory's room, not slack.
    """

    def __init__(self, rows, parent=None, *, at_most=False):
        super().__init__(parent)
        self._rows = int(rows)
        self._at_most = bool(at_most)
        self._min_rows = 1
        self._fitted_rows = -1                         # the rows the last fit stood (none yet)
        model = self.model()
        model.rowsInserted.connect(self._rows_moved)
        model.rowsRemoved.connect(self._rows_moved)
        model.modelReset.connect(self._fit)
        # a row's text or icon set AFTER its insert re-measures it: the palette list adds blank rows, then
        # gives each its swatch and name, and a fit taken at the insert stood a few px short per row
        model.dataChanged.connect(self._data_changed)
        self.horizontalScrollBar().rangeChanged.connect(self._fit)
        self._fit()

    def set_min_rows(self, n):
        """Never stand fewer than ``n`` rows (clamped to 1..``rows``) whatever the count -- for a capped list
        a filter narrows. Only meaningful with ``at_most``; a fixed list already stands at ``rows``."""
        n = max(1, min(int(n), self._rows))
        if n != self._min_rows:
            self._min_rows = n
            self._fit()

    def shown_rows(self) -> int:
        """How many whole rows tall the list stands: ``rows``, or under ``at_most`` the count clamped to
        [the floor, ``rows``]."""
        if not self._at_most:
            return self._rows
        return max(self._min_rows, min(self.count(), self._rows))

    def row_height(self) -> int:
        """The height one row paints at: the first row's own hint, else a one-line probe row's."""
        if self.count():
            h = self.sizeHintForRow(0)
            if h > 0:
                return h
        return probe_item_size(self, "Xg").height()   # one line, an ascender and a descender

    def fit_height(self) -> int:
        bar = self.horizontalScrollBar()
        shown = (bar.maximum() > bar.minimum()
                 and self.horizontalScrollBarPolicy() != Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        return (self.shown_rows() * self.row_height() + 2 * self.frameWidth()
                + (bar.sizeHint().height() if shown else 0))

    def _fit(self, *_a):
        self._fitted_rows = self.shown_rows()
        h = self.fit_height()
        if self.minimumHeight() != h or self.maximumHeight() != h:
            self.setFixedHeight(h)

    def _rows_moved(self, _parent, first, _last):
        # row 0 is the one row measured; past it an insert or removal changes only the COUNT, which matters
        # only while it moves the rows shown (a capped list below its cap)
        if first == 0 or self.shown_rows() != self._fitted_rows:
            self._fit()

    def _data_changed(self, top_left, bottom_right, *_roles):
        if top_left.row() <= 0 <= bottom_right.row():  # new text or an icon on the measured row
            self._fit()

    def changeEvent(self, ev):                         # noqa: N802 (Qt override)
        super().changeEvent(ev)
        if ev.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self._fit()

    def event(self, ev):                               # noqa: N802 (Qt override)
        # AFTER the base handles Polish: QFrame::event re-reads its frame width only once the widget is
        # polished, which comes later than the StyleChange a list built straight under a styled parent
        # (``WholeRowList(rows, parent)``) heard at construction. Fitted only then, it stood short by twice
        # the frame's growth (offscreen at 150%: 197px for its 205) and jumped on its first fill.
        handled = super().event(ev)
        if ev.type() == QEvent.Type.Polish:
            self._fit()
        return handled


class FooterScrollArea(QScrollArea):
    """A scroll area with a FOOTER that stays put while the page above it scrolls.

    The field editor's Save row used to be the last widget IN the scrolled page -- under a form that is
    1,000-1,200px tall in a ~570px viewport. So the one control every edit ends in was off screen for
    most of the editing, and its neighbour Delete arrived with it at the same weight.

    The footer is a child of the SCROLL AREA, not of its viewport, and the viewport is told to keep a
    bottom margin for it. Both halves matter:

    * parented to the VIEWPORT it would be dragged by every scroll -- Qt scrolls a viewport with
      ``QWidget::scroll``, which moves the viewport's children from C++ (the floorplan's corner chips
      paid for this one; it is in the skill's trap table);
    * without the margin it would sit ON the last rows of the page, and the page could never scroll
      them clear of it.

    The margin is re-read whenever the footer's own height can have moved: on a resize (Qt forwards the
    viewport's resize to this handler too, which is how a scroll bar appearing re-fits the footer's
    width) and on the LayoutRequest a text-size change raises. It is written only when it CHANGES --
    setting it re-lays the viewport, which lands back in ``resizeEvent``.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._footer = None

    def footer(self):
        """The pinned footer widget, or None."""
        return self._footer

    def set_footer(self, widget) -> None:
        """Pin ``widget`` under the page (None removes the footer). The old footer is deleted."""
        old, self._footer = self._footer, widget
        if old is not None and old is not widget:
            old.hide()
            old.setParent(None)
            old.deleteLater()
        if widget is not None:
            widget.setParent(self)
            widget.show()
        self._place_footer()

    def _place_footer(self) -> None:
        foot = self._footer
        h = foot.sizeHint().height() if foot is not None else 0
        if self.viewportMargins().bottom() != h:
            self.setViewportMargins(0, 0, 0, h)
        if foot is not None:
            vp = self.viewport().geometry()             # beside the scroll bar, never under it
            foot.setGeometry(vp.left(), vp.bottom() + 1, vp.width(), h)
            foot.raise_()

    def resizeEvent(self, ev):                          # noqa: N802 (Qt override)
        super().resizeEvent(ev)
        self._place_footer()

    def event(self, ev):
        handled = super().event(ev)
        if ev.type() == QEvent.Type.LayoutRequest:      # the footer's own hint moved (the text dial)
            self._place_footer()
        return handled


class ScrollBody(QScrollArea):
    """A dialog's scrolling BODY: it asks for ALL of its content, and scrolls only when the screen
    cannot give it that much.

    Built for New Journey (audit N2), whose form is taller than a short laptop screen at the larger
    text sizes. A plain form puts its whole height into the dialog's MINIMUM, so ``fit_dialog``'s
    screen clamp is refused and OK / Cancel land below the bottom of the screen. A bare QScrollArea
    is no cure on its own: Qt caps its sizeHint at 24 text lines, so a dialog sized from its hint
    would open scrolling on a monitor with room to spare. This one hints its content's real height
    (asked at the width it opens at before it is shown, :meth:`set_opening_width`, and at the width it really has
    after, so a wrapped label counts every line it wraps to and none it does not), keeps a minimum of a few
    lines, never scrolls sideways (its minimum width is the content's, plus room for the vertical bar),
    and paints no frame. Put the buttons OUTSIDE it: they must stay on screen while the body scrolls.

    Two more things it keeps true. Its hint FOLLOWS the content: a QScrollArea never re-asks its own size
    when its widget's layout changes, so New Journey's hint stayed the Bare kind's after Multi showed a
    taller set of rows, and the dialog sized from it scrolled 30px at its own hint. And while the bar is
    shown the content stops short of it by the content layout's own horizontal gap (the gap between a
    label and its box): the boxes and the World Hub radio ran flush into the bar's track.
    """

    def __init__(self, body=None, parent=None):
        super().__init__(parent)
        self._opens_at = 0
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.verticalScrollBar().rangeChanged.connect(self._fit_gutter)
        if body is not None:
            self.setWidget(body)

    def gutter(self) -> int:
        """The gap kept between the content and a SHOWN vertical bar: the content layout's horizontal
        spacing (the style's, when the layout has none of its own)."""
        body = self.widget()
        lay = body.layout() if body is not None else None
        gap = -1
        if lay is not None:
            gap = lay.horizontalSpacing() if hasattr(lay, "horizontalSpacing") else lay.spacing()
        if gap < 0:
            gap = self.style().pixelMetric(QStyle.PixelMetric.PM_LayoutHorizontalSpacing, None, self)
        return max(gap, 0)

    def _fit_gutter(self, *_):
        bar = self.verticalScrollBar()
        want = self.gutter() if bar.maximum() > bar.minimum() else 0
        if self.viewportMargins().right() != want:   # only on a CHANGE: setting it re-lays the area
            self.setViewportMargins(0, 0, want, 0)

    def eventFilter(self, obj, ev):                # noqa: N802 (Qt override; QScrollArea filters its widget)
        if obj is self.widget() and ev.type() == QEvent.Type.LayoutRequest:
            self.updateGeometry()                  # the content's rows changed: our hint must be re-read
        return super().eventFilter(obj, ev)

    def set_opening_width(self, w: int) -> None:
        """The width this opens at, which :func:`fit_dialog` knows before it is shown. Its hint is the content's height
        there: at the content's own, narrower hint width a caption counts lines that it does not wrap to in the dialog,
        and Add journey opened with a blank band of three lines above OK."""
        self._opens_at = int(w)
        if self.widget() is not None:                   # a box as tall as three lines of ITS font has that font only
            for child in self.widget().findChildren(QWidget):              # once the sheet has reached it
                child.ensurePolished()
        self.updateGeometry()

    def _chrome(self) -> QSize:
        f = 2 * self.frameWidth()
        return QSize(f + self.verticalScrollBar().sizeHint().width() + self.gutter(), f)

    def sizeHint(self):                            # noqa: N802 (Qt override)
        body = self.widget()
        if body is None:
            return super().sizeHint()
        hint = body.sizeHint()
        h = hint.height()
        if body.hasHeightForWidth():
            at = self.width() if self.isVisible() else self._opens_at
            if at:
                # the height the content needs at the width it HAS once nothing scrolls (the bar gone), or that it
                # opens at. Asked at the hint's narrower width, wrapped text counted lines it does not wrap
                # to, and a dialog grown to this hint (``grow_to_fit``) opened a blank band under its form.
                w = max(at - 2 * self.frameWidth(), body.minimumSizeHint().width())
                h = body.heightForWidth(w)
            else:
                h = max(h, body.heightForWidth(hint.width()))
        return QSize(hint.width(), h) + self._chrome()

    def resizeEvent(self, ev):                     # noqa: N802 (Qt override)
        super().resizeEvent(ev)
        if ev.oldSize().width() != ev.size().width():
            self.updateGeometry()                  # a new width wraps the content anew: our hint follows

    def minimumSizeHint(self):                     # noqa: N802 (Qt override)
        body = self.widget()
        if body is None:
            return super().minimumSizeHint()
        lines = round(QFontMetricsF(self.font()).height() * 4)   # a few lines, never a sliver
        return QSize(body.minimumSizeHint().width(), min(lines, body.sizeHint().height())) + self._chrome()


def scrolling_form(dlg):
    """Lay ``dlg`` out as a FORM that scrolls above a footer that does not. Returns ``(form, outer)``:
    add the rows to ``form`` (a :class:`FormLayout` in a :class:`ScrollBody`) and the footer -- OK /
    Cancel with its error notice -- to ``outer``.

    The New dialogs' shape. A plain form is the whole dialog, so when the dialog cannot grow (it is at
    :func:`screen_room` -- a 720px-tall screen at the 150% text size) anything that appears later is
    squeezed out of the form's rows: New Field's refusal lost its third line at the screen's edge. Here
    the footer keeps every line its notice wraps to and the body gives the height back by scrolling.
    """
    outer = QVBoxLayout(dlg)
    body = QWidget()
    body.setStyleSheet(TRANSPARENT)                # the dialog's own ground shows through the scroll
    form = FormLayout(body)
    form.setContentsMargins(0, 0, 0, 0)
    outer.addWidget(ScrollBody(body), 1)
    return form, outer


def page_margins(lay) -> None:
    """Apply the page rung to a form doc's page-level layout.

    One definition, three call sites: the three form docs had drifted to 16 / 16 / (18,14,18,18), which
    is the whole reason this is a function and not a number typed three times.

    NB: comfortable-only. Layout density fan-out is not wired -- the docs are constructed without knowing
    the density, and threading it through every doc + `_apply_density` + `_finish`'s Cancel path is a
    separate job. `style.space` takes a density for when it is.
    """
    lay.setContentsMargins(PAGE_PAD, PAGE_PAD, PAGE_PAD, PAGE_PAD)


class WheelGuard(QObject):
    """App-wide event filter: ignore the mouse wheel on an UNFOCUSED combo / spin box.

    Qt's combos and spin boxes change their value on ``wheelEvent`` while merely HOVERED, so scrolling a
    tall panel silently flips whatever control the cursor passes over -- a genuine data hazard on the save
    editors (5 combos stacked in a scroll area) and a friction everywhere else. Installed once on the
    QApplication, a stray wheel over an unfocused control is dropped; the control only responds to the
    wheel once the user has clicked or tabbed INTO it. One install covers every combo -- present and
    future -- with no per-widget wiring.

    Deliberately guards only ``QComboBox`` / ``QAbstractSpinBox``: sliders and (crucially) scroll bars are
    ``QAbstractSlider``s that MUST keep their wheel, so they are left alone. Trade-off: a wheel directly
    over an unfocused combo is consumed (the panel won't scroll under that exact footprint) -- which is why
    the combos are also kept narrow; scroll in the surrounding space.
    """

    _GUARDED = (QComboBox, QAbstractSpinBox)

    def eventFilter(self, obj, ev):                # noqa: N802 (Qt override)
        if ev.type() == QEvent.Type.Wheel and isinstance(obj, self._GUARDED) and not obj.hasFocus():
            ev.ignore()
            return True
        return False


class PlaceholderListWidget(QListWidget):
    """A QListWidget that paints a muted hint while it is empty (the QLineEdit-placeholder idiom, which
    plain list views lack) -- so an empty Problems panel says what will appear there instead of sitting as
    a silent grey box. Set ``placeholder`` / ``placeholder_color`` (a '#rrggbb' string) any time; the
    shell's retheme updates the colour.

    ``color`` IS REQUIRED, and used to default to ``"#808080"``. All three real call sites pass
    ``pal["muted"]``, so that default never fired -- it was dead, and loaded: a palette-blind grey that any
    fourth call site would have picked up silently, landing sub-AA on most of the 8 grounds. The sibling
    law is that a defensive default whose value IS the shipped behaviour is not a default but the code; a
    default that can never fire is the same coin's other face -- it reads as a convenience and is really an
    unexploded one. This widget paints with QPainter, where no QSS rule and no fence can reach it."""

    def __init__(self, placeholder, color, parent=None):
        super().__init__(parent)
        self.placeholder = placeholder
        self.placeholder_color = color

    def paintEvent(self, ev):                      # noqa: N802 (Qt override)
        super().paintEvent(ev)
        if self.count() == 0 and self.placeholder:
            painter = QPainter(self.viewport())
            painter.setPen(QColor(self.placeholder_color))
            rect = self.viewport().rect().adjusted(12, 8, -12, -8)
            painter.drawText(rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
                             | Qt.TextFlag.TextWordWrap, self.placeholder)
            painter.end()


# --- rows that wrap (the Problems list, the Cutscene tab's staging problems) ----------------
_SOFT_AFTER = "\\/_.,:;=|"                # a line may break after one of these INSIDE a long run
_SOFT_RUN = 16                            # a run longer than this is one that may need the help
_SOFT_CHUNK = 28                          # ...and a piece with no separator is cut every this many
_ZWSP = "\u200b"                          # ZERO WIDTH SPACE: draws nothing, lets the line break


def soften(text: str, room: int = 0) -> str:
    """``text`` for DISPLAY, with a zero-width break opportunity after each separator inside a long
    unbroken run, and inside any piece of it that has no separator at all.

    Qt wraps a row at word boundaries only, and a Windows path has none: with the list's sideways
    scrollbar gone, ``Permission denied: 'C:\\Users\\...\\boletta.field.toml'`` ran off the right edge
    and the file name -- the part that matters -- could no longer be reached.

    ``room`` is about how many characters fit on one line of the row (0 = unknown). A run that fits is
    left whole, so an ordinary long word is never split in a column wide enough to hold it, and a
    piece with no separator is cut to what the column can hold. Never stored: the item's own
    ``text()`` is what code compares and copies."""
    run_max = max(4, min(_SOFT_RUN, room)) if room > 0 else _SOFT_RUN
    chunk = max(4, min(_SOFT_CHUNK, room)) if room > 0 else _SOFT_CHUNK
    out = []
    for run in re.split(r"(\s+)", text or ""):
        if len(run) <= run_max or run.isspace():
            out.append(run)
            continue
        since, last = 0, len(run) - 1
        for i, ch in enumerate(run):
            out.append(ch)
            since += 1
            if i < last and (ch in _SOFT_AFTER or since >= chunk):
                out.append(_ZWSP)
                since = 0
    return "".join(out)


def wrapped_lines(text: str, font, width: float) -> tuple:
    """``(lines, line height, total height)`` of ``text`` word-wrapped at ``width`` px -- laid out the
    way Qt's item painter lays a row out, so a caller can find the FIRST line of a wrapped row."""
    lay = QTextLayout((text or "").replace("\n", "\u2028"), font)
    opt = QTextOption()
    opt.setWrapMode(QTextOption.WrapMode.WordWrap)
    lay.setTextOption(opt)
    lay.beginLayout()
    n, first, total = 0, 0.0, 0.0
    while True:
        line = lay.createLine()
        if not line.isValid():
            break
        line.setLineWidth(max(1.0, float(width)))
        line.setPosition(QPointF(0, total))
        total += line.height()
        first = first or line.height()
        n += 1
    lay.endLayout()
    return n, first, total


def clamp_lines(text: str, font, width: float, height: float) -> tuple:
    """``(the lines to draw, the height of one line, whether anything was cut)`` for ``text``
    word-wrapped at ``width`` px in ``height`` px of room: every WHOLE line that fits (always at
    least one), the last ending in an ellipsis when the text goes on. Pure layout -- no painting --
    so the rule can be tested without a pixel."""
    if not text:
        return [], 0.0, False
    lay = QTextLayout(text.replace("\n", "\u2028"), font)
    opt = QTextOption()
    opt.setWrapMode(QTextOption.WrapMode.WordWrap)
    lay.setTextOption(opt)
    lay.beginLayout()
    spans, line_h, y = [], 0.0, 0.0
    while True:
        line = lay.createLine()
        if not line.isValid():
            break
        line.setLineWidth(max(1.0, float(width)))
        line.setPosition(QPointF(0, y))
        y += line.height()
        line_h = line_h or line.height()
        spans.append((line.textStart(), line.textLength()))
    lay.endLayout()
    if not spans:
        return [], 0.0, False
    shown = max(1, min(len(spans), int((height + 0.5) // line_h))) if line_h > 0 else len(spans)
    src = lay.text()
    lines = [src[a:a + n].rstrip() for a, n in spans[:shown]]
    cut = shown < len(spans)
    if cut:                                        # the last line we can show carries the rest, elided
        # rstrip only: leading spaces are the author's indent (the result line opens with two before
        # its glyph), and stripping them moved a cut result 7 px left of where a whole one starts
        rest = src[spans[shown - 1][0]:].replace("\u2028", " ").rstrip()
        lines[-1] = QFontMetricsF(font).elidedText(rest, Qt.TextElideMode.ElideRight, max(1.0, float(width)))
    return lines, line_h, cut


class ClampLabel(QLabel):
    """A word-wrapped label that, given LESS height than its text needs, shows the whole lines that
    fit and ends the last one in an ellipsis. Given all it asks for, it is a QLabel and paints as one.

    A QLabel in that state draws its text from above its own box: the top of the first line is cut
    off and the top of the next shows under it, so no line can be read (the console's result line,
    whenever a result wrapped while the console sat at its minimum height -- native render,
    ``gui_snap console:floor``). Top-aligning it is not the cure: a label with a frame indents its
    text on the ALIGNED sides, so that moves the text down and costs every result a taller box.

    The whole text stays in ``text()`` and, while it is cut, in the tooltip. Plain text only.

    A status line (the console's verdict banner), so it wears :func:`state_mark` from birth: its ``state``
    draws the alert mark before its first DRAWN line -- clamped or not (``_first_line_rect``)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        state_mark(self)

    def clamped(self) -> bool:
        """True while the label has less height than its text needs at its width."""
        return self.wordWrap() and bool(self.text()) and self.height() < self.heightForWidth(self.width())

    def _text_rect(self) -> QRect:
        """Where QLabel itself lays the text: its contents, less its margin, less the indent a
        framed label takes on its aligned side (``QLabelPrivate::documentRect``)."""
        r = self.contentsRect()
        mg = self.margin()
        r = r.adjusted(mg, mg, -mg, -mg)
        indent = self.indent()
        if indent < 0 and self.frameWidth():
            indent = self.fontMetrics().horizontalAdvance("x") - mg * 2
        if indent > 0:
            r.setLeft(r.left() + indent)
        return r

    def _sync_tip(self):
        self.setToolTip(self.text() if self.clamped() else "")

    def setText(self, text):                       # noqa: N802 (Qt override)
        super().setText(text)
        self._sync_tip()

    def resizeEvent(self, ev):                     # noqa: N802 (Qt override)
        super().resizeEvent(ev)
        self._sync_tip()

    def _clamp_layout(self):
        """``(text rect, the lines drawn, one line's height, the first line's top)`` of the CLAMPED paint --
        the one layout the paint and the state mark's ``_first_line_rect`` both read."""
        rect = self._text_rect()
        lines, line_h, _cut = clamp_lines(self.text(), self.font(), rect.width(), rect.height())
        y = rect.top() + max(0.0, (rect.height() - len(lines) * line_h) / 2.0)   # centred, as a label is
        return rect, lines, line_h, y

    def _layout_key(self):
        r = self._text_rect()
        return self.text(), self.font().key(), (r.x(), r.y(), r.width(), r.height())

    def _first_line_rect(self):
        """state_mark's hook: ``(left, top, height)`` of the first line this label DRAWS while clamped; None
        while it is not (QLabel lays it out, and the mark measures that). The mark is painted just before the
        label, so the layout is handed to that paint: one layout per paint, never two."""
        if not self.clamped():
            return None
        lay = self._clamp_layout()
        self._held_layout = (self._layout_key(), lay)
        rect, lines, line_h, y = lay
        return (rect.left(), y, line_h) if lines else None

    def paintEvent(self, ev):                      # noqa: N802 (Qt override)
        if not self.clamped():
            super().paintEvent(ev)
            return
        painter = QPainter(self)
        self.drawFrame(painter)                    # the sheet's box, exactly as QLabel draws it
        held, self._held_layout = getattr(self, "_held_layout", None), None
        rect, lines, line_h, y = (held[1] if held is not None and held[0] == self._layout_key()
                                  else self._clamp_layout())
        if not lines:
            painter.end()
            return
        painter.setFont(self.font())
        painter.setPen(self.palette().color(self.foregroundRole()))
        painter.setClipRect(rect)
        for s in lines:
            painter.drawText(QRectF(rect.left(), y, rect.width(), line_h),
                             int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
                                 | Qt.TextFlag.TextSingleLine), s)
            y += line_h
        painter.end()


class WrapRowsDelegate(QStyledItemDelegate):
    """Rows that wrap to the list's width, each as tall as its own text, with the row's icon on its
    FIRST line. Install with :func:`wrap_rows`, which also sets the view up for it.

    THE HEIGHT. The stock size hint wraps at the VIEW's width, while the row is painted in the
    viewport, inside the sheet's item padding and rail and beside its icon. A hint wrapped wider than
    the paint is one line short, and Qt then ends the row in an ellipsis -- the last line of a long
    sentence was lost (first met on the Cutscene tab's staging list, where this class was born). So
    the hint is asked for at the width the text is really painted at, read from the style itself
    rather than from the sheet's numbers.

    THE ICON. Qt centres a row's icon on the whole row. On a three-line row that is the second line,
    and the Problems list at the console's default height shows ONE line: the first line of a result
    was on screen and the mark that says whether it is an error was not. So the row is painted with
    its icon held back, and the icon is then drawn centred on the first line (a one-line row is
    painted exactly where Qt would have put it)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._hold_icon = False

    @staticmethod
    def _row_width(option) -> int:
        view = option.widget
        if isinstance(view, QAbstractItemView) and view.viewport().width() > 0:
            return view.viewport().width()         # a row is as wide as the viewport, not the frame
        return option.rect.width()

    def initStyleOption(self, option, index):      # noqa: N802 (Qt override)
        super().initStyleOption(option, index)
        # about how many characters one line of this row holds: the row, less the icon's column and
        # the sheet's padding (three icon widths is a round figure for both), over an average glyph
        avg = max(1, option.fontMetrics.averageCharWidth())
        room = int(0.8 * (self._row_width(option) - 3 * option.decorationSize.width()) / avg)
        option.text = soften(option.text, max(4, room))   # painted AND measured; never the item's text
        if self._hold_icon:
            option.icon = QIcon()                  # the column stays reserved (features, decorationSize)

    def sizeHint(self, option, index):             # noqa: N802 (Qt override)
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        view = opt.widget
        st = view.style() if view is not None else QApplication.style()
        row = self._row_width(opt)
        # The style subtracts the icon's column from the width it is given before it wraps, so it
        # must be given the row's CONTENT width (the row less the sheet's padding and rail): the
        # width the text would have with no icon.
        bare = QStyleOptionViewItem(opt)
        bare.features &= ~QStyleOptionViewItem.ViewItemFeature.HasDecoration
        bare.icon = QIcon()
        bare.rect = QRect(0, 0, row, max(opt.rect.height(), 1))
        content = st.subElementRect(QStyle.SubElement.SE_ItemViewItemText, bare, view).width()
        if 0 < content <= row:
            opt.rect.setWidth(content)
        hint = super().sizeHint(opt, index)
        return QSize(min(hint.width(), row), hint.height())   # never wider than the list: no h-scroll

    def first_line_icon_rect(self, option, index) -> QRect:
        """Where the row's icon is drawn: Qt's own icon rect, moved up so its centre is the centre of
        the text's first line. A null rect when the row has no icon."""
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        if not opt.features & QStyleOptionViewItem.ViewItemFeature.HasDecoration:
            return QRect()
        view = opt.widget
        st = view.style() if view is not None else QApplication.style()
        deco = st.subElementRect(QStyle.SubElement.SE_ItemViewItemDecoration, opt, view)
        text = st.subElementRect(QStyle.SubElement.SE_ItemViewItemText, opt, view)
        margin = st.pixelMetric(QStyle.PixelMetric.PM_FocusFrameHMargin, None, view) + 1
        n, line_h, _total = wrapped_lines(opt.text, opt.font, text.width() - 2 * margin)
        if n <= 1:
            return deco                            # one line: exactly where Qt puts it
        # the text block is centred in its rect, so its first line's centre is the rect's centre
        # less half of the lines under it
        cy = text.top() + text.height() / 2.0 - (n - 1) * line_h / 2.0
        top = round(cy - deco.height() / 2.0)
        # a line shorter than the icon (no row padding, a small font): stay inside the row, where
        # centring on the line would put the icon's top edge above it and lose it to the clip
        top = max(opt.rect.top(), min(top, opt.rect.bottom() + 1 - deco.height()))
        return QRect(deco.x(), top, deco.width(), deco.height())

    def paint(self, painter, option, index):       # noqa: N802 (Qt override)
        self._hold_icon = True
        try:
            super().paint(painter, option, index)  # the row and its text; the icon's column left empty
        finally:
            self._hold_icon = False
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        if opt.icon.isNull():
            return
        rect = self.first_line_icon_rect(option, index)
        if rect.isNull():
            return
        state = opt.state
        mode = (QIcon.Mode.Disabled if not state & QStyle.StateFlag.State_Enabled
                else QIcon.Mode.Selected if state & QStyle.StateFlag.State_Selected else QIcon.Mode.Normal)
        on = QIcon.State.On if state & QStyle.StateFlag.State_Open else QIcon.State.Off
        opt.icon.paint(painter, rect, opt.decorationAlignment, mode, on)   # as Qt's item painter does


def first_line_bottom(view: QAbstractItemView) -> int:
    """How many px of ``view``'s viewport it takes to show the FIRST LINE of its first row, whole:
    the sheet's padding above the text plus one line of the view's own font. Measured on a ONE-LINE
    row, which is the larger case: where the icon is taller than a line of text, a one-line row
    centres its text against the icon and so starts it lower than a wrapped row does.

    For a pane's minimum height. A floor typed in px is right at one text size and cuts the line at
    every larger one; this is asked of the style and the font, so it follows the text dial and the
    density with nothing to keep in step."""
    view.ensurePolished()
    opt = QStyleOptionViewItem()
    view.initViewItemOption(opt)
    opt.features |= QStyleOptionViewItem.ViewItemFeature.HasDisplay
    opt.text = "Ag"
    if view.iconSize().isValid():
        # a row with an icon is laid out 2 px taller than one without (Qt's "prevent icons from
        # overlapping"), which moves its text down by one: measure the row this list really shows
        opt.features |= QStyleOptionViewItem.ViewItemFeature.HasDecoration
        opt.decorationSize = view.iconSize()
    st = view.style()
    row = st.sizeFromContents(QStyle.ContentsType.CT_ItemViewItem, opt, QSize(), view)
    opt.rect = QRect(0, 0, max(row.width(), 200), row.height())      # a one-line row, as it is laid out
    text = st.subElementRect(QStyle.SubElement.SE_ItemViewItemText, opt, view)
    _n, line, _total = wrapped_lines(opt.text, opt.font, 10_000)      # the painter's own line height
    return math.ceil(text.top() + (text.height() + line) / 2.0)       # the line is centred in its rect


def wrap_rows(view: QListView) -> WrapRowsDelegate:
    """Make a list's rows WRAP to the column instead of running off its right edge.

    A list that scrolls sideways shows a stub of every long row, and in a short pane its scrollbar
    sits ON the one row there is room for (the Problems list at the console's default height: a
    result nobody could read without dragging two things). Four settings and a delegate that have
    to travel together, which is why this is one call:

    * ``wordWrap`` + the delegate: a row grows to hold its sentence;
    * no horizontal scrollbar, and ``Adjust``: rows re-wrap when the column is resized;
    * scrolling by PIXEL: by item, a row taller than the pane can never show its last lines."""
    view.setWordWrap(True)
    view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    # NOT load-bearing today, and no fence can make it so: Qt re-lays a word-wrapped list on every
    # resize by itself (qlistview.cpp, resizeEvent's `listWrap`). That is an implementation detail;
    # Adjust is the documented way to ask for the same thing, so it stays.
    view.setResizeMode(QListView.ResizeMode.Adjust)
    view.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
    delegate = WrapRowsDelegate(view)
    view.setItemDelegate(delegate)
    return delegate


def wrapped_rows_height(view) -> int:
    """How tall ALL the rows of a :func:`wrap_rows` list are at its viewport's width now -- what a
    list sized to its content needs. ``sizeHintForRow`` cannot say: it asks the delegate with a
    rectangle of no size, the style then does not wrap at all, and every row measures as ONE line
    (the Cutscene tab's PROBLEMS list opened two lines tall over two six-line rows)."""
    opt = QStyleOptionViewItem()
    view.initViewItemOption(opt)
    opt.rect = QRect(0, 0, max(1, view.viewport().width()), 1 << 14)
    delegate, model = view.itemDelegate(), view.model()
    return sum(max(0, delegate.sizeHint(opt, model.index(r, 0)).height())
               for r in range(model.rowCount()))


# --- component factories (Phase 1 token foundation) ----------------------------------------
# Thin QLabel/QFrame factories that stamp a dynamic `role` property (styled by the component QSS in
# workspace.style) and fold in an accessible name -- so a heading / caption / card / chip is ONE call
# with the a11y hook baked in, replacing the ad-hoc inline stylesheets adopted incrementally from Phase 2.

def role_label(text="", role="body", *, parent=None):
    """A QLabel carrying a ``role`` (display / h1 / h2 / caption / subtle / chip) for the component QSS.

    ITS TEXT IS ITS NAME, LIVE -- so it sets no accessible name. Qt's screen-reader name for a label is
    ``accessibleName()`` when one is set and the label's CURRENT text when it is not, and ``setText``
    sends the name-change event only while it is not. This factory used to copy the FIRST text into the
    name: every status line built here and re-said later (a Play error on the Sounds tab, a prefab's
    "why not", a scan result) kept announcing what it said at birth, and never announced the change.
    A caller that wants a name OTHER than the text (a status chip's "warn: ...") still sets its own.
    """
    lab = QLabel(text, parent)
    lab.setProperty("role", role)
    return lab


class GlyphMark(QLabel):
    """A DECORATIVE glyph: an icon that happens to be drawn by the font -- an empty state's ◇, the spine
    strip's →, the → between a behavior branch's conditions and its verb.

    PAINTED, never held as text, because a label's text IS its screen-reader name: with the name set to
    "" Qt falls back to the text, and the navigator's empty state announced "white diamond" before it
    said a word of its own. An empty QLabel exposes no name, so this keeps the label's text empty and
    draws the glyph itself -- in the font and the ink the sheet gives the label's ``role`` (so it still
    follows the theme and the text dial), at the size the glyph needs. ``glyph()`` says which mark it
    draws (``text()`` is always "").
    """

    def __init__(self, glyph, role="empty_glyph", parent=None):
        super().__init__(parent)
        self._glyph = glyph
        self.setProperty("role", role)

    def glyph(self) -> str:
        return self._glyph

    def sizeHint(self):                            # noqa: N802 (Qt override) -- the glyph's box, not ""'s
        if not self._glyph:                        # no glyph: the empty label it always was
            return super().sizeHint()
        fm = self.fontMetrics()
        m = self.contentsMargins()
        return QSize(fm.horizontalAdvance(self._glyph) + m.left() + m.right(),
                     fm.height() + m.top() + m.bottom())

    def minimumSizeHint(self):                     # noqa: N802 (Qt override)
        return self.sizeHint() if self._glyph else super().minimumSizeHint()

    def paintEvent(self, ev):                      # noqa: N802 (Qt override)
        super().paintEvent(ev)                     # the sheet's box (none today), then the glyph over it
        if not self._glyph:
            return
        p = QPainter(self)
        p.setFont(self.font())
        p.setPen(self.palette().color(self.foregroundRole()))
        p.drawText(self.contentsRect(), int(self.alignment()), self._glyph)
        p.end()


def mark_grabbable(*items, resize=False):
    """The hover cue for a DRAGGABLE canvas item: the OS move (or resize) cursor, set PER ITEM.

    A scrollable drawspace's pan hand correctly owns the whole viewport, so nothing announces
    'this one grabs' until the item itself says so — a per-item cursor out-ranks the view's
    drag cursor exactly while hovering the item's shape() (owner-asked after the rung-2 cut-out
    playtest; the same gap existed on the Behavior stage). Alpha-masked pixmap items follow
    their opaque pixels, so a cut-out's transparent surround honestly keeps the pan hand."""
    cursor = Qt.CursorShape.SizeHorCursor if resize else Qt.CursorShape.SizeAllCursor
    for it in items:
        it.setCursor(cursor)


class ToolStrip(QWidget):
    """A per-canvas TOOL strip: the click-authoring canvases' explicit click semantics
    (owner-proposed once pan/trace/contacts stacked up; regions made it mandatory —
    studies/click-authoring/PLAN.md rung 2c/4). Exactly one tool is active; hosts treat
    ``changed(key)`` as the ONE mode-switch channel, whether the user clicked or
    ``set_current`` did. Segments are ``#railSeg`` QToolButtons — the rail's settled rule
    set (hover/checked/pressed/focus, the documented tie order) with zero new QSS."""

    changed = Signal(str)

    def __init__(self, tools, *, initial=None, parent=None):
        """``tools`` = [(key, label, tooltip), ...]; ``initial`` = the starting key
        (defaults to the first)."""
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        self._btns = {}
        for key, label, tip in tools:
            b = QToolButton()
            b.setObjectName("railSeg")
            b.setText(label)
            b.setCheckable(True)
            b.setAutoExclusive(True)               # arrow-key nav within the segmented control
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setToolTip(tip)
            b.setAccessibleName(f"{label} tool")
            self._btns[key] = b
            lay.addWidget(b)
        self._current = initial if initial in self._btns else next(iter(self._btns))
        self._btns[self._current].setChecked(True)
        for key, b in self._btns.items():          # connect AFTER the initial check: no ctor emit
            b.toggled.connect(lambda on, k=key: self._on_toggled(k, on))

    def _on_toggled(self, key, on):
        if on and key != self._current:
            self._current = key
            self.changed.emit(key)

    def current(self) -> str:
        return self._current

    def set_current(self, key):
        if key in self._btns and key != self._current:
            self._btns[key].setChecked(True)       # -> toggled -> changed

    def button(self, key):
        """The segment button (tests + hosts gating a tool's availability)."""
        return self._btns.get(key)


def caption(text="", *, parent=None, width=None):
    """THE HINT. The app's explaining tier -- and now the only way to build one.

    COLUMN. This returned a bare `role_label`: no wrap, no cap, no measure. 37 sites built their hints by
    hand instead (`QLabel(...)`, `setWordWrap(True)`, `setProperty("role", "caption")`), and a wrapped
    QLabel with no maximumWidth takes whatever the pane hands it. Measured live on the real labels, the
    Import hints ran **103 ch/line at a 1280 window, 198 at 1920, 314 at 2560** -- growing 1:1 with the
    monitor, against a 45-75 band. The tier whose whole job is to explain the app to a newcomer was the
    least readable text in it, and the wider your screen the worse it got.

    Returns a :class:`Prose`, so a hint now gets all three things the hand-rolled version could not:
      * a real measure (CAPTION_W, resolved against the CAPTION rung -- see GAUGE),
      * the silent-clip fix (a raw setMaximumWidth on a wrapped QLabel CLIPS -- see Prose),
      * and the text-size dial (the cap scales with the font; the column holds its character count).

    NOT for a fixed-height note. `Prose` wraps, and wrapping inside a `setFixedHeight` clips -- silently.
    The two such sites (forms_qt's overflow note and preview footer) keep bare labels ON PURPOSE and say
    so at their own call sites.
    """
    p = Prose(text, CAPTION_W if width is None else width, parent, base="caption")
    p.setProperty("role", "caption")       # no accessible name: the live text is the name (role_label)
    return p


# THE ONE BAND LESSON. A custom field id lives in [pack.CUSTOM_ID_MIN..pack.FIELD_ID_MAX]; the real ids
# are locked. The New pickers taught this four different ways -- a placeholder here, a caption there, and
# Import's fork-id box not at all -- so it is written once, as the caption `id_field` stamps beneath every
# id input. (The numbers are pack's, spelled out rather than interpolated because the string is a design
# choice reviewed in the strings pass, not a derived value.)
BAND_HINT = ("Custom band 4000–32767, except 9000–9012 (the world map uses them) and 16000 (the ending); "
             "real ids are locked.")


def id_field(form, label, *, value="", placeholder="auto (suggested)"):
    """One field-id input plus the band lesson, taught the same way everywhere.

    Adds two rows to ``form`` (a QFormLayout): a QLineEdit under ``label``, then the :data:`BAND_HINT`
    caption beneath it. Returns the QLineEdit so the caller reads it and validates at OK-time via
    :func:`ff9mapkit.pack.check_custom_id` -- the shared half of the same dedupe. ``value`` pre-fills the
    box (a real default id); the default empty box shows the ``placeholder`` instead.
    """
    edit = QLineEdit(str(value))
    if placeholder:
        edit.setPlaceholderText(placeholder)
    form.addRow(label, edit)
    form.addRow(caption(BAND_HINT))
    return edit


class NameLabel(QLabel):
    """The screen's subject, at display size, elided to fit instead of forcing a horizontal scroll.

    A 26px name of an arbitrary user string (a field id, a campaign title, a save path) can be far wider
    than the pane. Qt's default is to demand its full width, so the pane grows a horizontal scrollbar and
    the whole doc gets wider than the window.

    THE TRAP, and why the sizeHint is deliberately NOT the elided text: eliding inside ``resizeEvent`` is
    a classic infinite relayout -- shorten the text, the hint shrinks, the layout re-runs, the widget
    resizes, elide again. It is avoided here by PINNING ``sizeHint`` to the FULL string and never letting
    it move. The layout's question ("how much do you want?") always gets the same answer, so eliding can
    never trigger a relayout. ``minimumSizeHint`` returns the width of a single ellipsis, so the widget
    yields all the way down rather than pushing a scrollbar.

    ``QLabel::paintEvent`` is kept on purpose -- no custom paint. The full text must survive in
    ``accessibleName`` and the tooltip, which a QPainter-drawn string cannot do.
    """

    def __init__(self, text="", parent=None):
        super().__init__(parent)
        self._full = text
        self.setProperty("role", "name")
        # LINING FIGURES. The crown's serif (Sitka Display, else Georgia -- style.py's role="name") draws
        # old-style numerals by default, so a "0" sits at x-height and "prop0" read "propo". OpenType 'lnum'
        # asks for cap-height figures; measured, the feature set on the widget's font SURVIVES the QSS
        # font-family/font-size (both faces: the "0" rose to the "H"'s cap line).
        # A FRESH QFont: only the feature is marked set, so family / size still inherit (the dial still reaches it).
        f = QFont()
        f.setFeature(QFont.Tag("lnum"), 1)
        self.setFont(f)
        self.setText(text)
        self.setAccessibleName(text)
        self.setToolTip(text)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

    def setFullText(self, text: str) -> None:
        self._full = text
        self.setAccessibleName(text)
        self.setToolTip(text)
        self._relayout_free_elide()
        self.updateGeometry()

    def sizeHint(self):                       # PINNED to the full string -- see the class docstring
        fm = self.fontMetrics()               # (+ a state mark's room: state_mark)
        return QSize(int(fm.horizontalAdvance(self._full)) + 2 + mark_room(self), fm.height())

    def minimumSizeHint(self):                # yield to the pane; never push a horizontal scrollbar
        fm = self.fontMetrics()
        return QSize(int(fm.horizontalAdvance("…")) + 2 + mark_room(self), fm.height())

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._relayout_free_elide()

    def _mark_room_changed(self):             # state_mark's hook: the words now have less (or more) room
        self._relayout_free_elide()
        self.updateGeometry()

    def _relayout_free_elide(self):
        fm = self.fontMetrics()
        w = max(0, self.width() - 2 - mark_room(self))
        super().setText(fm.elidedText(self._full, Qt.TextElideMode.ElideRight, w) if w else self._full)


class ElideLabel(QLabel):
    """A single-line label that elides instead of pushing width — NameLabel's pinning
    pattern (sizeHint = the FULL string, minimumSizeHint = one ellipsis, elide in
    resizeEvent with no relayout feedback) at any role tier, not just the display name.

    Born for the Behavior tab's tick-stepper: the compound time+event caption there
    STARVED the scrub slider to a sliver at the default window (snap-caught at 100 AND
    150%) because a plain QLabel demands its full text width. Full text survives in the
    tooltip and ``accessibleName``.
    """

    def __init__(self, text="", role="caption", *, mono=False, min_ch=0, exact=False, parent=None):
        super().__init__(parent)
        self._full = text
        self._exact = bool(exact)             # the floor is the label's OWN first min_ch characters,
        #                                       measured -- not min_ch average glyphs. An average
        #                                       glyph is wider than most letters: 13 of them asked
        #                                       143 px for "turns to face", which is 123 px wide, so
        #                                       the floor held more than the whole label and the
        #                                       row's tools paid for it (measured at 150%)
        self._min_ch = int(min_ch)            # a floor in CHARACTERS of the label's own font
        #                                       (0 = yield all the way to one ellipsis) -- the
        #                                       Behavior unit bar's stats vanished ENTIRELY at
        #                                       the default window when it could yield to "…"
        self.setProperty("role", role)
        if mono:
            self.setProperty("mono", True)
        self.setText(text)
        self.setAccessibleName(text)
        self.setToolTip(text)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self._apply_floor()

    def _apply_floor(self):
        # Policy.Ignored tells the layout to skip BOTH hints, so a min_ch floor in
        # minimumSizeHint is a property nobody renders (snap-caught: the unit bar's
        # stats stayed invisible with the floor "in place"). An EXPLICIT minimum is
        # the one thing qSmartMinSize still honours under Ignored.
        if self._min_ch:
            self.setMinimumWidth(self._floor_px())

    def _floor_px(self) -> int:
        """The floor in px, in the label's font now: ``min_ch`` average glyphs, or (``exact``) the
        width of its own first ``min_ch`` characters and the ellipsis that follows a cut."""
        fm = self.fontMetrics()
        if not self._min_ch:
            return 0
        if self._exact:
            head = self._full[:self._min_ch]
            more = fm.horizontalAdvance("…") if len(self._full) > self._min_ch else 0
            return int(math.ceil(QFontMetricsF(self.font()).horizontalAdvance(head))) + more + 3
        return int(fm.averageCharWidth() * self._min_ch)

    def setFullText(self, text: str) -> None:
        self._full = text
        self.setAccessibleName(text)
        self.setToolTip(text)
        if self._exact:
            self._apply_floor()               # the floor is this text's own
        self._relayout_free_elide()
        self.updateGeometry()

    def setText(self, text):                  # every caller means the FULL text; the
        self.setFullText(text)                # elided paint is this class's own business

    def fullText(self) -> str:
        return self._full

    def sizeHint(self):                       # PINNED to the full string (NameLabel's law)
        fm = self.fontMetrics()
        # the CEILING of the sub-pixel advance (ElideButton's C17 cure): the elide measures at
        # sub-pixel precision, so the rounded int hint cut the label at exactly its own hint --
        # Place's field name read 'donor field #3…' at 110% and 150% with the row half empty
        adv = QFontMetricsF(self.font()).horizontalAdvance(self._full)
        return QSize(math.ceil(adv) + 3 + mark_room(self), fm.height())   # (+ a state mark: state_mark)

    def minimumSizeHint(self):                # yield to the pane; never push a scrollbar.
        fm = self.fontMetrics()               # min_ch keeps a readable stub, measured in the
        #                                       label's OWN font so the floor hears CALIBRE
        floor = self._floor_px()
        return QSize(max(int(fm.horizontalAdvance("…")) + 2, floor) + mark_room(self), fm.height())

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._relayout_free_elide()

    def changeEvent(self, ev):
        if ev.type() == QEvent.Type.FontChange:   # CALIBRE re-metrics the elide (GAUGE) --
            self._relayout_free_elide()           # and the min_ch floor, being font units,
            self._apply_floor()                   # moves with it
            self.updateGeometry()
        super().changeEvent(ev)

    def _mark_room_changed(self):             # state_mark's hook: the words now have less (or more) room
        self._relayout_free_elide()
        self.updateGeometry()

    def _relayout_free_elide(self):
        fm = self.fontMetrics()
        w = max(0, self.width() - 2 - mark_room(self))
        super().setText(fm.elidedText(self._full, Qt.TextElideMode.ElideRight, w) if w else self._full)


class ElideButton(QPushButton):
    """A button whose label yields with the pane instead of clipping mid-glyph.

    QPushButton has no elide: under-allocated it CHOPS the paint -- the toolbar's flexible search button
    shipped reading 'Search anything (C' at the default window width, teaching half a keystroke. This
    elides with an honest … and keeps the full string in ``accessibleName`` (the tooltip carries the
    depth per the help-affordance policy). Same trap + cure as :class:`NameLabel` above: ``sizeHint`` is
    PINNED to the full string so eliding can never re-trigger the layout that caused it.

    ``short`` is a whole, shorter phrase to fall back to BEFORE a word is cut: a label that ends in a
    shortcut hint ("Search anything  (Ctrl-K)") has a complete name without it, and dropping the hint
    reads better than "Search anythin…" -- which is what the default window painted the moment the
    toolbar had 12px less to give. Only when the short phrase does not fit either is it elided.
    """

    def __init__(self, text="", parent=None, *, short=None):
        super().__init__(parent)
        self._full = text
        self._short = short
        super().setText(text)
        self.setAccessibleName(text)

    def setText(self, text):                  # keep the full string authoritative through any relabel
        self._full = text
        self._short = None                    # a fallback written for the OLD label names the wrong thing
        self.setAccessibleName(text)
        self._elide()
        self.updateGeometry()

    def _pad(self):
        ic = self.iconSize().width() if not self.icon().isNull() else 0
        return ic + 34                        # icon + QSS button padding + the icon/label gap

    def sizeHint(self):                       # pinned to the FULL string (NameLabel's law)
        sh = super().sizeHint()
        # the CEILING of the sub-pixel advance: _elide measures at sub-pixel precision, so a truncated
        # int hint elided the button's own label at exactly its own width ('+ St…', finding C17)
        adv = QFontMetricsF(self.font()).horizontalAdvance(self._full)
        return QSize(math.ceil(adv) + self._pad(), sh.height())

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._elide()

    def changeEvent(self, ev):
        super().changeEvent(ev)
        if ev.type() == QEvent.Type.FontChange:   # CALIBRE re-metrics the elide (the GAUGE pattern)
            self._elide()

    def _elide(self):
        fm = self.fontMetrics()
        w = max(0, self.width() - self._pad())
        if not w:
            super().setText(self._full)
            return
        text = fm.elidedText(self._full, Qt.TextElideMode.ElideRight, w)
        if text != self._full and self._short:    # the full label does not fit: the whole short phrase
            text = fm.elidedText(self._short, Qt.TextElideMode.ElideRight, w)   # first, a cut word last
        super().setText(text)


class SteadyButton(QPushButton):
    """A button whose label is a LIVE COUNT ("Stop rendering (412 to go)"), held at the width of its
    widest label so the controls beside it never dance as the number ticks down.

    :class:`~.logfind._Gauge`'s law, for a button: RESERVE room for the widest text, never fix a width
    (a label longer than ``widest`` still grows the button -- clipping is the defect this app has paid for
    twice). The width is derived from the CURRENT font on every ``sizeHint``, so the text-size dial needs
    no FontChange hook: there is no cached px to go stale."""

    def __init__(self, text, widest, parent=None):
        super().__init__(text, parent)
        self._widest = widest

    def sizeHint(self):
        sh = super().sizeHint()                   # Qt re-derives this on setText / font / style change
        fm = QFontMetricsF(self.font())
        pad = sh.width() - fm.horizontalAdvance(self.text())     # the style's margins around the label
        return QSize(max(sh.width(), math.ceil(fm.horizontalAdvance(self._widest) + pad)), sh.height())


class SpillRow(QWidget):
    """A toolbar row whose trailing button cluster SPILLS onto a second line when one line cannot hold it.

    A non-wrapping HBox floors its page at the SUM of its children: the Cutscene scene bar (title + gate + five
    buttons) was 828px at 150%, the widest page in the stack, so it alone set the whole window floor (1290 with a
    field open -- over a 1280 window). Here the floor is the WIDER of the two halves, never their sum, and the
    row stays one line whenever the width allows. Both hints are derived from the CHILDREN'S hints, never from
    this row's own geometry, so the direction flip cannot feed back into the width that decided it.
    """

    ROW_GAP, LINE_GAP = 10, 4

    def __init__(self, lead: QWidget, tail: QWidget, *, margins=(10, 4, 10, 0), fill_tail=False,
                 parent=None):
        super().__init__(parent)
        self._lead, self._tail = lead, tail
        self._box = QBoxLayout(QBoxLayout.Direction.LeftToRight, self)
        self._box.setContentsMargins(*margins)
        self._box.setSpacing(self.ROW_GAP)
        self._box.addWidget(lead, 1)
        if fill_tail:                         # spilled: the tail spans the row -- for a tail that is a
            self._box.addWidget(tail, 0)      # row itself (Trace's tools row spills its OWN strip)
        else:
            self._box.addWidget(tail, 0, Qt.AlignmentFlag.AlignLeft)   # spilled: packed left

    def spilled(self) -> bool:
        return self._box.direction() == QBoxLayout.Direction.TopToBottom

    def _one_line_width(self) -> int:
        m = self._box.contentsMargins()
        return (m.left() + m.right() + self._lead.minimumSizeHint().width() + self.ROW_GAP
                + self._tail.sizeHint().width())

    def sizeHint(self):                       # width: the one-line ask, in BOTH directions (a stable hint)
        return QSize(self._one_line_width(), super().sizeHint().height())

    def minimumSizeHint(self):                # the floor is the wider half -- the whole point
        m = self._box.contentsMargins()
        w = m.left() + m.right() + max(self._lead.minimumSizeHint().width(),
                                       self._tail.minimumSizeHint().width())
        return QSize(w, super().minimumSizeHint().height())

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._fit()

    def event(self, ev):
        # a child's hint moves with NO resize of this row (a scene relabel, CALIBRE re-metrics): the
        # children's updateGeometry lands here as a LayoutRequest, so the threshold is re-read then too
        handled = super().event(ev)
        if ev.type() == QEvent.Type.LayoutRequest:
            self._fit()
        return handled

    def _fit(self):
        spill = self.width() < self._one_line_width()
        if spill == self.spilled():
            return
        self._box.setDirection(QBoxLayout.Direction.TopToBottom if spill
                               else QBoxLayout.Direction.LeftToRight)
        self._box.setSpacing(self.LINE_GAP if spill else self.ROW_GAP)
        self.updateGeometry()                 # the height changed; the width hints did not


class LineNote(QLabel):
    """A status line that WRAPS, but whose width HINT is its one-line length.

    A word-wrapped QLabel answers sizeHint with a guessed narrow column, so a SpillRow reading it
    believes the note always fits beside its row -- and then wraps it three lines deep there (Trace's
    Generate note at 1000 px / 125 %, snap-caught: taller than the row it replaced). This one says how
    long its sentence really is, so a SpillRow puts it beside the controls when it fits on ONE line and
    under them when it does not, where it wraps at the full width. Its floor stays the longest word.

    A status line, so it wears :func:`state_mark`: ``set_state(note, "warn")`` puts the alert-warn mark
    before its first line -- the room the mark takes is part of the left contents margin, so the one-line
    hint below counts it and a wrapped line hangs under the words, never under the mark.
    """

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setWordWrap(True)
        state_mark(self)

    def sizeHint(self):                            # noqa: N802 (Qt override)
        base = super().sizeHint()
        self.ensurePolished()                      # the app sheet's font, not the pre-polish one
        fm = self.fontMetrics()
        m = self.contentsMargins()                 # includes a state mark's room (state_mark)
        w = max((fm.horizontalAdvance(ln) for ln in self.text().splitlines()), default=0)
        return QSize(w + m.left() + m.right() + 2, base.height())


class FlowLayout(QLayout):
    """A row of small items that WRAPS onto further lines instead of demanding the sum of their widths.

    A QHBoxLayout floors its owner at the SUM of its children, so a long row in a narrow pane can only
    clip or scroll sideways -- the Behavior ladder's rule rows did both, cutting the verb (what the rule
    DOES) off the right edge at the default window. Here the floor is the WIDEST SINGLE ITEM and the
    height follows the width (``heightForWidth``), so a narrow pane gets more lines, never a cut.

    Items keep their order and each line is vertically centred, so a chip beside a taller button sits
    on the same middle line. Both hints derive from the items' own hints, never from this layout's
    geometry, so a reflow cannot feed back into the width that caused it.
    """

    def __init__(self, parent=None, *, hspacing=7, vspacing=4):
        super().__init__(parent)
        self._items = []
        self._h, self._v = hspacing, vspacing

    # -- the QLayout contract --
    def addItem(self, item):                       # noqa: N802 (Qt override)
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):                           # noqa: N802 (Qt override)
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):                           # noqa: N802 (Qt override)
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):                 # noqa: N802 (Qt override)
        return Qt.Orientation(0)                   # neither: the row never asks for spare width

    def hasHeightForWidth(self):                   # noqa: N802 (Qt override)
        return True

    def heightForWidth(self, w):                   # noqa: N802 (Qt override)
        return self._place(QRect(0, 0, w, 0), apply=False)

    def setGeometry(self, rect):                   # noqa: N802 (Qt override)
        super().setGeometry(rect)
        self._place(rect, apply=True)

    def sizeHint(self):                            # noqa: N802 (Qt override)
        """The ONE-LINE ask: every item side by side (what the row wants when there is room)."""
        m = self.contentsMargins()
        shown = [it for it in self._items if not it.isEmpty()]
        w = sum(it.sizeHint().width() for it in shown) + self._h * max(0, len(shown) - 1)
        h = max((it.sizeHint().height() for it in shown), default=0)
        return QSize(w + m.left() + m.right(), h + m.top() + m.bottom())

    def minimumSize(self):                         # noqa: N802 (Qt override)
        """The floor is the widest single item -- the whole point."""
        m = self.contentsMargins()
        shown = [it for it in self._items if not it.isEmpty()]
        w = max((it.minimumSize().width() for it in shown), default=0)
        h = max((it.minimumSize().height() for it in shown), default=0)
        return QSize(w + m.left() + m.right(), h + m.top() + m.bottom())

    def lines(self, width):
        """How many lines the items take at ``width`` (a test seam, and the ladder's own probe)."""
        return len(self._lines(width - self.contentsMargins().left() - self.contentsMargins().right()))

    # -- the reflow --
    def _lines(self, inner):
        lines, line, used = [], [], 0
        for it in self._items:
            if it.isEmpty():
                continue
            w = it.sizeHint().width()
            if line and used + self._h + w > inner:
                lines.append(line)
                line, used = [], 0
            used += (self._h if line else 0) + w
            line.append(it)
        if line:
            lines.append(line)
        return lines

    def _place(self, rect, *, apply):
        m = self.contentsMargins()
        inner = max(0, rect.width() - m.left() - m.right())
        lines = self._lines(inner)
        y = rect.y() + m.top()
        for line in lines:
            lh = max(it.sizeHint().height() for it in line)
            x = rect.x() + m.left()
            for it in line:
                hint = it.sizeHint()
                w = min(hint.width(), inner)       # an item wider than the line gets the line, no more
                if apply:
                    it.setGeometry(QRect(x, y + (lh - hint.height()) // 2, w, hint.height()))
                x += w + self._h
            y += lh + self._v
        if lines:
            y -= self._v                           # no gap after the last line
        return y - rect.y() + m.bottom()


def nameplate(kicker: str, name: str, note: str = "", *, parent=None):
    """A screen's crown: a quiet KICKER, the subject's NAME at display size, and an optional note.

    The app already computed both halves of this and posted each to the wrong address -- the SUBJECT went
    to a 24-char-truncated tab label while the BREADCRUMB was stamped as the panel's header. The kicker is
    the breadcrumb's job (where you are); the name is the tab's (what this is).

    Returns ``(widget, name_label)`` so a caller can re-point the name later without rebuilding the row.
    """
    host = QWidget(parent)
    v = QVBoxLayout(host)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(2)
    if kicker:
        v.addWidget(role_label(kicker, "overline"))
    lab = NameLabel(name, host)
    v.addWidget(lab)
    if note:
        v.addWidget(prose(note))
    rule = QFrame(host)
    rule.setFrameShape(QFrame.Shape.HLine)
    rule.setFixedHeight(1)
    v.addSpacing(style.space("space_1"))
    v.addWidget(rule)
    return host, lab


def card(*, parent=None):
    """An elevated container frame (surface_2 + a rounded border) for grouped content."""
    frame = QFrame(parent)
    frame.setProperty("role", "card")
    return frame


# THE MEASURE. A px cap is NOT a measure -- it is a measure only for ONE font size, which is why there are
# two of these and why there had to be. Measured on a NATIVE font DB (offscreen stubs it and inflates
# advances 2-3x -- that artifact is how an earlier round invented a horizontal-scroll emergency):
#
#     13px Segoe UI, real prose:  ~5.59-5.72 px/char
#     11px Segoe UI, real prose:  ~4.73-4.84 px/char
#
# So ONE 620px cap is ~109 chars at 13px and ~130 at 11px: the same number is WORSE on the smaller face,
# which is the whole receipt for splitting the token. The classic readable band is 45-75ch.
#
# 420, not 430: at the worst measured rate (5.72) a 430 cap lands 75.2ch and fails its own fence by a
# fifth of a character. 420 gives 73.4-75.1. Fenced by test_prose_w_is_a_real_measure.
PROSE_W = 420          # ...OF BODY-RUNG TEXT. See _BASE below -- that clause is the whole of GAUGE.

# The 11px caption face, and DELIBERATELY still 620 -- an unchanged number, not an oversight.
#
# It is the value reviewed and approved on Build & Deploy and Co-op, and at 11px the real captions are
# ~107-112 chars, so the cap does not even bind: they render as single lines and lowering it would re-wrap
# every one of them. That is a design call needing an eye, not a bug fix -- so this phase SPLITS the token
# (the 13px face gets its real measure) and moves the 11px face zero pixels. The receipt above is recorded
# so a future round can act on it deliberately rather than discover it again.
# 380, and 620 was never a measure -- COLUMN retires it. Measured on all 23 REAL caption strings, on the
# labels the app actually builds, at the real 12px rung (rate band 5.113-5.661 px/char):
#
#     620px -> 121 ch/line   62% OVER the 75 ceiling, EVEN WHERE IT BINDS
#     420px ->  82 ch        still over
#     380px ->  74.3 ch      the widest cap that holds <=75 on EVERY real caption
#
# The ceiling is set by the NARROWEST rate (fewest px per char = most characters on the line), so 5.113
# is what 380 is chosen against -- not the median, which would let the tightest strings run over.
# 380 @ 12px holds 74.3ch; PROSE_W 420 @ 14px holds 71.9. The same posture, one rung down.
#
# THE 620 HAD TWO DEFENCES AND BOTH WERE FALSE. It was called "the reviewed-and-approved value" -- the
# approval was real, but it was given to PROSE_W at 13px; LEDE cut prose to 420 and moved the 620 onto
# the caption rung, where the same number is strictly worse, and the fence kept citing the approval for a
# tier it was never granted to. And it was called inert ("the cap does not bind") -- true only because
# `option()` is 3 of 37 caption sites and its strings are short. The instant a real hint is capped by it,
# 620 renders 121 characters to the line.
CAPTION_W = 380

# GAUGE. Both numbers above are the APPROVED design and NEITHER moves here -- what changes is that they
# stop being "420px" and become "420px OF 14px TEXT". A px cap is a measure for exactly ONE font size;
# this module has said so, at length, since the tokens split, and then defined two px constants anyway.
# CALIBRE's dial made the comment's own point: at 150% the letters grew and the column did not.
#
# THE FIX IS TO SCALE, NOT TO RE-DERIVE -- and that is not a shortcut, it is exact. Segoe's advance is
# LINEAR in pixel size (measured 12..28px: max error 0.065%, evidence/probe_measure_rate.py), so
#
#       chars = (cap * k) / (rate * k) = cap / rate
#
# the measure in CHARACTERS is INVARIANT under scaling. Widen the column exactly as fast as the letters
# grow and the line still holds the same number of them. Re-deriving a cap from a "characters" target
# would instead need a calibrated rate, and every honest candidate misses 420: averageCharWidth reads
# 5.953 at 13px, ABOVE every real string in this app (5.42-5.89), because it averages a glyph set nobody
# types. Scaling needs no rate at all.
#
# THE MEASURE WAS NEVER THE DEFECT THE ROUND EXPECTED, and the numbers are worth keeping because two
# instruments lied about them first:
#   * A synthetic rate (the bare alphabet) said 61.9ch -- "comfortably fine". It has ONE space in 27
#     where English has ~1 in 6, and the space is the narrowest glyph in the face, so it overstates
#     px/char and understates the measure by ~9%.
#   * Round 5's audit said 77.5ch -- "already out of band". True at the time, at the 13px body.
#   Measured on the REAL strings at the REAL rung: 420px is 67.6-71.9ch. QUARTO P1 FIXED IT BY ACCIDENT:
#   raising the body 13 -> 14 NARROWS the measure in characters, because every character got wider.
#   And at 150% it reads 45.0ch -- exactly ON the 45 floor, passing with zero headroom, by luck.
#
# So GAUGE ships for the reason that survived: nothing could TELL. The old fence divided a constant by a
# constant (WORST_13PX = 5.72, a rate from a font size the app no longer sets) and could not see the app
# at all. The measure held at every dial setting by accident, and nobody would have known when it stopped.
_BASE = {"prose": "type_body", "caption": "type_caption"}


class Prose(QLabel):
    """A word-wrapped label with a REAL measure cap.

    A raw ``setMaximumWidth`` on a wrapped QLabel silently CLIPS: ``QBoxLayout::calcHfw`` asks
    ``heightForWidth()`` at the full CELL width (say 900px -> "2 lines please"), then lays the label out at
    its capped 620px, where the text actually needs 4. The bottom two lines are cut off. Overriding
    ``heightForWidth`` to answer for the *capped* width -- never the cell's -- is what makes the cap honest.

    Do NOT "fix" this with an HBox + addStretch wrapper: that collapses the label to its sizeHint (its
    natural single-line width) and throws the measure away entirely.
    """

    def __init__(self, text="", width=PROSE_W, parent=None, base="prose"):
        super().__init__(text, parent)
        self._base_cap = width
        self._base_px = style.type_px(_BASE[base], 100)   # the rung `width` was chosen against
        self._cap = width
        self.setWordWrap(True)
        super().setMaximumWidth(width)
        self._resolve_cap()

    # A CALLER'S WIDTH IS THE MEASURE. A caller that narrows a Prose (the navigator's empty state pins its
    # teach line to 150..240 px: its column is ~300 px wide) set the cap on the QLabel, and the next
    # FontChange re-resolved the cap from the CONSTRUCTOR's width and wrote it straight over the caller's:
    # at 125% the 240 became 475 (380 * 1.25), wider than the whole navigator. So a caller's maximum
    # becomes this label's base cap, read as 100% px the way the constructor's ``width`` is, and scaled by
    # the font ratio like it.
    #
    # A CALLER'S MINIMUM IS KEPT, NOT SCALED -- so there is no setMinimumWidth override: QLabel's own keeps
    # the caller's px, and nothing here re-writes it (Qt keeps a minimum that a later maximum undercuts, and
    # a layout honours the minimum). Scaling it too was tried and measured: every empty state's default
    # teach floor (380) became 475 at 125% and 570 at 150%, and a tab's guide page stays in its
    # QStackedLayout after a document opens -- a stack sizes itself by its HIDDEN pages too -- so the floor
    # outlived the empty state: Summons' window minimum went 1019 -> 1160 at 150%, wider than a 1920px
    # screen at 175% Windows scaling. A floor is a squeeze limit, not the measure; the line is still free
    # to grow to its scaled cap. Fenced by test_workspace_style_a11y_b7's ..._its_floor_does_not.
    # (Python callers only: C++ and setFixedWidth reach QWidget directly. Every caller today is Python.)
    def setMaximumWidth(self, w):                  # noqa: N802 (Qt override, Python callers)
        self._base_cap = int(w)
        self._cap = None                           # force the re-resolve to write it
        self._resolve_cap()

    def _resolve_cap(self):
        """Re-resolve the px cap against the font this label is ACTUALLY wearing.

        The label does not need to be told the text-size scale, and deliberately is not: it reads its own
        polished font, so it is right no matter WHO changed the type -- the dial, a density switch, a
        stylesheet a future round has not written yet. A cap threaded from the shell would be a second
        source of truth for the same fact, and the two would drift the first time one of them was missed.

        BOTH sources, in this order, and each covers the other's blind spot:

        * ``QFont.pixelSize()`` is the EXPLICIT size. The stylesheet sets `font-size: 21px`, so this is 21
          -- exact, and available even where the font DB is stubbed.
        * ``QFontInfo.pixelSize()`` RESOLVES a font that carries a point size instead (the Windows system
          font is Segoe UI 9pt and reports QFont.pixelSize() == -1). Multiply a cap by -1 and every Prose
          in the app collapses to a negative width.

        Neither alone is enough, and the discovery cost a wrong fence: under QT_QPA_PLATFORM=offscreen --
        which is how the whole suite runs -- QFontInfo returns -1 even for a font with an explicit
        pixelSize, because offscreen stubs the font engine QFontInfo asks. A QFontInfo-only version
        therefore fell back to k=1.0 for every test, held the cap at 420 forever, and the fence written to
        catch exactly that failure reported it as a pass. The harness lies about fonts; it lies here too.
        """
        px = self.font().pixelSize()                      # explicit (QSS px) -- survives the stub
        if px <= 0:
            px = QFontInfo(self.font()).pixelSize()        # resolved (a point-size font, e.g. Segoe 9pt)
        k = px / self._base_px if px > 0 and self._base_px > 0 else 1.0
        cap = int(self._base_cap * k + 0.5)               # k == 1.0 at 100% -> the approved px, exactly
        if cap == self._cap:
            return
        self._cap = cap
        super().setMaximumWidth(cap)
        self.updateGeometry()

    def changeEvent(self, ev):                     # noqa: N802 (Qt override)
        # FontChange is the signal the stylesheet cannot send: QSS re-renders the sheet, Qt re-polishes
        # the label, and THIS fires. Without it the cap would be correct only for whatever scale happened
        # to be set when the widget was constructed -- and these are built once, at startup.
        if ev.type() == QEvent.Type.FontChange:
            self._resolve_cap()
        super().changeEvent(ev)

    def heightForWidth(self, w):                   # noqa: N802 (Qt override)
        return super().heightForWidth(min(w, self._cap))

    def sizeHint(self):                            # noqa: N802 (Qt override)
        s = super().sizeHint()
        s.setWidth(min(s.width(), self._cap))
        s.setHeight(self.heightForWidth(self._cap))
        return s


def prose(text, width=PROSE_W, *, parent=None):
    """A wrapped sentence held to a readable measure (see :class:`Prose`)."""
    return Prose(text, width, parent)


OPT_INDENT = 30    # the radio/checkbox TEXT column AT 100%, so a caption lines up under the label and not
                   # under the indicator. MEASURED: style().subElementRect(SE_RadioButtonContents).x(),
                   # identical in both densities. Do NOT derive it arithmetically from the indicator width +
                   # spacing -- that lands a pixel out (the plan said 31), because QSS puts the indicator's
                   # border OUTSIDE its width and the control carries its own padding. The indicator grows
                   # with the text dial (style.IND_HALF), so the column does too: OptionCaption measures it
                   # live (option_indent); this is only its seed before the control is polished.


def option_indent(control) -> int:
    """The x of a radio's or checkbox's TEXT column, read from the control's own style -- the same
    measurement OPT_INDENT was taken with, at whatever the text dial makes the indicator now."""
    from PySide6.QtWidgets import QRadioButton, QStyleOptionButton
    opt = QStyleOptionButton()
    control.initStyleOption(opt)
    se = (QStyle.SubElement.SE_RadioButtonContents if isinstance(control, QRadioButton)
          else QStyle.SubElement.SE_CheckBoxContents)
    return control.style().subElementRect(se, opt, control).x()


class OptionCaption(Prose):
    """An option's consequence caption (:func:`option`), on its control's TEXT column at every dial setting.

    It sat at a fixed OPT_INDENT, which was the column only while the indicator was a fixed 18px; with the
    box growing with the dial, a 30px caption started 10px LEFT of its radio's words at 150%. The column is
    re-measured from the control (:func:`option_indent`) whenever this caption's style, font or visibility
    changes -- which is every time the dial re-renders the sheet -- so the two cannot drift apart."""

    def __init__(self, control, text, width=CAPTION_W):
        super().__init__(text, width, base="caption")
        self._control = control
        self.setProperty("role", "caption")
        self.setContentsMargins(OPT_INDENT, 0, 0, 6)

    def _align(self):
        self._control.ensurePolished()
        x = option_indent(self._control)
        if x > 0 and self.contentsMargins().left() != x:
            self.setContentsMargins(x, 0, 0, 6)

    def changeEvent(self, ev):                     # noqa: N802 (Qt override)
        super().changeEvent(ev)
        if ev.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self._align()

    def showEvent(self, ev):                       # noqa: N802 (Qt override)
        self._align()
        super().showEvent(ev)


def option(rb, description, lay, *, width=CAPTION_W):
    """A choice is a NAME; its consequence is a caption BENEATH it, on the label's own column.

    The third law: never put prose inside a widget. `QRadioButton("Test slot 4003 -- quick + reversible;
    play via ~ -> Warp  (or New Game -> hut door)")` is a label doing a description's job -- it makes every
    option the same visual weight as its own explanation, so nothing on the card can be scanned. Split it:
    13px `$text` for what you pick, 11px `$muted` for what it means.

    The caption is a `Prose` (not a raw wrapped QLabel with a maximumWidth) because it is NESTED, and a
    nested wrapped label with a raw cap silently clips -- see :class:`Prose`.

    Also sets the radio's accessible DESCRIPTION, so a screen reader still reads the consequence that used
    to live in the label. (Name = the choice; description = the caption. That is the correct split.)
    """
    lay.addWidget(rb)
    if description:
        # base="caption" (inside OptionCaption): CAPTION_W was chosen against the 12px caption rung, not the
        # 14px body. Passing the wrong base here would not be a rounding error -- it would scale this cap by
        # 14/12 at every setting, silently, including at 100%.
        cap = OptionCaption(rb, description, width)
        lay.addWidget(cap)
        rb.setAccessibleDescription(description)
        rb.description_label = cap
    return rb


class _KvKey(QLabel):
    """The key column of a definition list, sized from its OWN polished font.

    kv() first took a px ``key_width`` the CALLER measured at construction -- i.e. in whatever font the
    widget wore BEFORE the QSS landed, and never again. At a 150% text dial the keys rendered wider than
    their frozen column and Qt clipped them mid-word ("gameC:", "enginnetsync" -- the round-9 snaps).
    Same law as GAUGE/fit_dialog: a width computed from a font must be recomputed when the font changes,
    and the only widget that reliably hears that is the one wearing it (FontChange).
    """

    _PAD = 14

    def __init__(self, text, widest):
        super().__init__(text)
        self._widest = widest
        self._fit()

    def _fit(self):
        self.setFixedWidth(round(self.fontMetrics().horizontalAdvance(self._widest)) + self._PAD)

    def changeEvent(self, ev):                         # noqa: N802 (Qt override)
        super().changeEvent(ev)
        if ev.type() == QEvent.Type.FontChange:
            self._fit()


def kv(key, lay, *, widest, mono=False, placeholder="…"):
    """One row of a definition list: a MUTED key in a fixed column, the value beside it.

    `game: C:\\Program Files (x86)\\...` as a single 13px label makes the key and the answer the same
    weight, so four such rows are a wall you read linearly instead of a table you scan. Splitting them
    puts the labels in one muted column and the answers in another at full weight -- the key names the
    question, the value IS the information.

    ``widest`` is the longest key STRING in the list (not a px width -- see :class:`_KvKey`): every row
    passes the same string, so every value lands on one left edge at any text scale.

    ``mono`` is for values that are machine tokens (a path, an id) -- NOT for prose. Mono on a sentence
    reads as a bug.

    Returns the VALUE label. Callers keep their existing ``self.lbl_x.setText(...)`` sites; they just stop
    writing the ``"key: "`` prefix into the text.

    NEITHER LABEL SETS AN ACCESSIBLE NAME: each one's text is its name, live (:func:`role_label`'s law). The
    value was named after its KEY, so a screen reader said "game" for the game path and never the path --
    and never announced a change, because Qt sends the name-change event only for a label with no name of
    its own. The key reads first (it is first in the row), then the value as it is now.
    """
    row = QHBoxLayout()
    row.setSpacing(0)
    k = _KvKey(key, widest)
    k.setProperty("role", "muted")
    k.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
    val = QLabel(placeholder)
    val.setWordWrap(True)
    if mono:
        val.setProperty("mono", True)
    row.addWidget(k)
    row.addWidget(val, 1)
    lay.addLayout(row)
    val.key_label = k
    return val


def set_state(label, state=""):
    """Set a label's ``state`` (``""`` / ``warn`` / ``error``) and restyle it.

    ``setProperty`` alone does NOT re-evaluate the QSS -- a status line would keep its old colour. Always
    pair them; that is what this exists for.

    THE MARK COMES WITH THE STATE. Every QLabel this is called on wears :func:`state_mark` from then on --
    "warn" / "error" show the alert mark before its first line, "" clears it -- so a status line, caption,
    value or hint the app drives to a warning says so with a picture in its own ink, and its words never
    need a glyph. (A mechanism only some call sites spend is the call-site law's defect: about twenty
    labels this app drives to warn/error were captions, role labels and plain values, and a lane that
    deleted their glyph would have left a colour-only warning.) Opt a label out with :func:`no_state_mark`
    -- a gauge whose width must not move, say; a ``role="chip"`` tag is never marked by this.
    """
    if isinstance(label, QLabel) and not label.property(_MARK_ON) and _markable(label):
        state_mark(label)                          # first: the property write below is heard by the filter
    label.setProperty("state", state)
    repolish(label)
    return label


# ================================================================================ THE STATE MARK
# THE NO-EMOJI RULE for PLAIN-TEXT labels. A status line that says "<U+26A0> 3 doors without a target" shows
# a colour emoji on Windows (orange-and-black, deaf to the ink, unreadable on dark grounds). The meaning
# was never the glyph's -- it is the label's STATE, which the app already sets (notice(kind=), set_state).
# So the state draws the mark: an SVG alert shape before the first line, and the words stay plain text --
# a screen reader reads the live text, LineNote's one-line hint and ElideLabel's elision keep working.
#
# HOW IT IS BUILT, and why each part is that way:
#   * ROOM is a LEFT CONTENTS MARGIN, not QLabel.setIndent: an indent is applied to EVERY edge named in
#     the alignment, so an AlignTop label (common for wrapped hints) would have its words pushed DOWN by
#     the indent. A contents margin moves the left edge alone, for any alignment, and every line of a
#     wrapped label starts after it -- wrapped lines hang under the words, never under the mark. Qt's own
#     sizeHint / heightForWidth count contents margins, so the hint includes the mark for free. (QFrame
#     re-derives its margins from the frame width on every sheet change, but from the CURRENT contents
#     rect, so the room survives a re-polish -- fenced.)
#   * A CALLER'S OWN MARGIN stands, whenever it is set. The read-only banners call setContentsMargins(10, ...)
#     AFTER notice() has added the room: that write replaced the room, and the next font change then took
#     the room back OUT of the caller's 10 -- the mark sat on the pane's edge and the inset was gone. So the
#     filter hears every ContentsRectChange and tells the two writers apart by the FRAME RECT's left edge
#     (the margin beyond the frame): QFrame's own re-derivation keeps that edge exactly, a caller's
#     setContentsMargins moves it. Moved -> the caller's left is their base, and the room goes on top.
#   * PAINT happens in a shared event filter, just before the label's own paint, so ANY QLabel can wear it
#     without a subclass and no filter after it loses the event. Safe because nothing the label paints
#     covers the room: a sheet's ground is drawn earlier still (QFrame gets WA_StyledBackground) and
#     QFrame's paint draws only the border, outside it (fenced on a role="banner" label). A subclass whose
#     own paintEvent FILLS its rect would cover the mark -- none in this package does.
#   * INK is read at paint time from the label's own palette -- the colour its words are drawn in, which
#     the sheet sets to the derived warn_text / error_text for a warn / error state. A live theme switch
#     re-polishes the label and repaints it: the mark re-tints with the words, nothing to re-run.
#   * SIZE is icons.text_icon_px(label.font()) -- the capitals' band -- re-derived on every font change, so it
#     follows the CALIBRE dial; the pixmap is drawn at the label's device pixel ratio at paint time.
#   * MEANING is also spoken: the accessible description says "Warning" / "Problem" (WCAG 1.4.1: not by
#     the picture alone). A description the caller set themselves stands; the mark writes only its own.
_STATE_MARKS = {"warn": ("alert-warn", "Warning"), "error": ("alert-error", "Problem")}
_MARK_ROOM = "dwixMarkRoom"          # dynamic property: the left contents margin the mark added (px)
_MARK_SAID = "dwixMarkSaid"          # dynamic property: the accessible description the mark last wrote
_MARK_EDGE = "dwixMarkEdge"          # dynamic property: the frame rect's left edge as the mark last left it
_MARK_ON = "dwixMarkOn"              # dynamic property: state_mark is installed
_MARK_OFF = "dwixNoMark"             # dynamic property: opted out (no_state_mark) -- never wears the mark
_UNMARKED_ROLES = ("chip",)          # set_state never marks these: a chip is a TAG, not a status line


def state_mark_spec(state):
    """``(icon name, spoken word)`` for a label state, or None: "warn" -> alert-warn / "Warning",
    "error" -> alert-error / "Problem"; anything else wears no mark."""
    return _STATE_MARKS.get(str(state or ""))


def state_mark(label):
    """THE way a PLAIN-TEXT status line, notice or hint shows that it is a warning or an error: let its
    ``state`` property (``set_state(label, "warn")``) draw the alert mark before its first line.

    Install once, on any QLabel; the label's state drives it from then on (set, changed, cleared -- a bare
    ``setProperty("state", ...)`` is heard too, though only :func:`set_state` also re-colours the words).
    :func:`notice`, :class:`LineNote` and :class:`ClampLabel` install it at birth, and :func:`set_state`
    installs it on every QLabel it is called on. Put NO warning glyph in the words: the mark says it, the
    accessible description says it, the words say what is wrong. A label opted out with
    :func:`no_state_mark` stays unmarked. Returns ``label``."""
    if not label.property(_MARK_ON):
        label.installEventFilter(_marker())
        label.setProperty(_MARK_ON, True)
    _sync_state_mark(label)
    return label


def no_state_mark(label):
    """Opt ``label`` OUT of the state mark: its ``state`` keeps colouring its words, and no mark is drawn or
    room taken -- for a label whose box must not move when it turns warn/error (the find bar's match
    gauge: the buttons beside it would dance), where the words alone say it ("no matches"). Gives back
    any room the mark had taken. Returns ``label``."""
    label.setProperty(_MARK_OFF, True)
    if label.property(_MARK_ON):
        _sync_state_mark(label)
    return label


def _markable(label) -> bool:
    """Whether :func:`set_state` puts the mark on ``label``: not opted out, and not a chip."""
    return not label.property(_MARK_OFF) and str(label.property("role") or "") not in _UNMARKED_ROLES


def mark_room(label) -> int:
    """The px a state mark takes at the left of ``label`` right now (0 when it wears none) -- for a label
    that measures its own text (ElideLabel's elision and hint, a custom sizeHint)."""
    try:
        return int(label.property(_MARK_ROOM) or 0)
    except (RuntimeError, TypeError, ValueError):
        return 0


class _StateMarker(QObject):
    """The one shared filter: re-derives a marked label's room on a state, font or style change, and paints
    its mark ahead of the label's own paint."""

    def eventFilter(self, obj, ev):              # noqa: N802 (Qt override)
        t = ev.type()
        try:
            if t == QEvent.Type.Paint:
                _paint_state_mark(obj)
            elif t == QEvent.Type.DynamicPropertyChange:
                if bytes(ev.propertyName()) == b"state":
                    _sync_state_mark(obj)
            elif t in (QEvent.Type.FontChange, QEvent.Type.StyleChange, QEvent.Type.Polish,
                       QEvent.Type.ContentsRectChange):  # (a caller's setContentsMargins: their base)
                _sync_state_mark(obj)
        except RuntimeError:                     # a label dying under its own event: nothing to mark
            pass
        return False


_MARKER: _StateMarker | None = None


def _marker() -> _StateMarker:
    global _MARKER
    if _MARKER is None or not shiboken6.isValid(_MARKER):
        _MARKER = _StateMarker(QApplication.instance())   # the app owns it: it outlives every label
    return _MARKER


def _sync_state_mark(label) -> None:
    if not shiboken6.isValid(label):
        return
    spec = None if label.property(_MARK_OFF) else state_mark_spec(label.property("state"))
    room = 0
    if spec is not None:
        px = icons.text_icon_px(label.font())
        room = px + icons.text_icon_gap(px)
    had = mark_room(label)
    m = label.contentsMargins()
    edge = label.frameRect().left()               # the left margin BEYOND the frame (border + padding)
    mine = label.property(_MARK_EDGE)
    base_had = had
    if had and mine is not None and edge != int(mine):
        # The left margin moved since the mark set it, and not by QFrame (its re-derivation from a new frame
        # width keeps this edge exactly): a caller's setContentsMargins. Their left is their own base now --
        # subtracting the old room from it is what pressed the banners' mark against the pane's edge.
        base_had = 0
    left = max(0, m.left() - base_had) + room
    if room != had or left != m.left():
        label.setProperty(_MARK_ROOM, room)       # first: a hook or a sizeHint below reads the new room
        # recorded BEFORE the write, as the edge the write will leave: its own ContentsRectChange (sent from
        # inside setContentsMargins) then reads as the mark's, not as a caller's
        label.setProperty(_MARK_EDGE, edge + left - m.left())
        label.setContentsMargins(left, m.top(), m.right(), m.bottom())
        hook = getattr(label, "_mark_room_changed", None)
        if callable(hook):
            hook()
        label.updateGeometry()
    want = spec[1] if spec is not None else ""
    said = str(label.property(_MARK_SAID) or "")
    own = label.accessibleDescription()
    if own in ("", said):                         # the description is the mark's to write
        if own != want:
            label.setAccessibleDescription(want)
        if said != want:
            label.setProperty(_MARK_SAID, want)
    label.update()


def _first_line_box(label):
    """``(left, top, height)`` of the first line of ``label``'s words as QLabel lays them out, in the label's
    own coordinates: its document rect (contents rect, margin, indent -- QLabelPrivate::documentRect's
    arithmetic) and the block the text takes inside it at the label's alignment (the very formatter
    QPainter.drawText uses). A block TALLER than the label is placed as QLabel's painter for it really
    draws it -- from the top for rich or selectable text, the formatter's own clipped, centred lines for
    plain text -- and the mark goes on a line it draws (:func:`_drawn_line_tops`).

    A label that lays its words out ITSELF says where its first drawn line is through a
    ``_first_line_rect()`` hook returning the same triple (None: QLabel lays it out). :class:`ClampLabel`
    does: clamped, it draws only the lines that fit, centred in its text rect -- measuring the whole text
    put the mark above the first drawn line and half out of the label."""
    hook = getattr(label, "_first_line_rect", None)
    if callable(hook):
        got = hook()
        if got is not None:
            return got
    fm = label.fontMetrics()
    cr = label.contentsRect()
    mg = label.margin()
    cr.adjust(mg, mg, -mg, -mg)
    align = QStyle.visualAlignment(label.layoutDirection(), label.alignment())
    align = int(getattr(align, "value", align))
    ind = label.indent()
    if ind < 0 and label.frameWidth():
        ind = fm.horizontalAdvance("x") // 2 - mg
    if ind > 0:
        if align & Qt.AlignmentFlag.AlignLeft.value:
            cr.setLeft(cr.left() + ind)
        if align & Qt.AlignmentFlag.AlignRight.value:
            cr.setRight(cr.right() - ind)
        if align & Qt.AlignmentFlag.AlignTop.value:
            cr.setTop(cr.top() + ind)
        if align & Qt.AlignmentFlag.AlignBottom.value:
            cr.setBottom(cr.bottom() - ind)
    text = label.text()
    fmt = label.textFormat()
    if fmt == Qt.TextFormat.RichText or (fmt == Qt.TextFormat.AutoText and _QtGui.Qt.mightBeRichText(text)):
        doc = QTextDocument()
        doc.setDefaultFont(label.font())
        doc.setHtml(text)
        text = doc.toPlainText()
    flags = align | (Qt.TextFlag.TextWordWrap.value if label.wordWrap() else 0)
    br = fm.boundingRect(cr, flags, text)
    line_h = QFontMetricsF(label.font()).height()
    if br.height() <= cr.height():
        return br.left(), br.top(), line_h
    # THE BLOCK IS TALLER THAN THE LABEL (a wrapped caption squeezed by a short window). boundingRect centres the
    # WHOLE block -- 38px above a 45px caption, measured natively: the mark was clipped away, leaving a colour-only
    # warning. Where the first line is really DRAWN depends on which of QLabel's two painters draws it:
    if _label_has_text_control(label, fmt, label.text()):
        # rich or selectable text: a QWidgetTextControl, placed by QLabelPrivate::layoutRect, which clamps the
        # vertical offset at 0 (qMax(offset, 0)) -- the block is drawn from the label's top
        return br.left(), cr.top(), line_h
    # plain text: QStyle.drawItemText -> QPainter.drawText, whose formatter lays lines out only until they fill
    # the rect and aligns THOSE (a VCenter block a line taller than the label starts above it, its first line's
    # top clipped). The mark goes on the drawn line whose mark box shows most inside the label (ties: the first).
    px = icons.text_icon_px(label.font())
    lo, hi = cr.top(), cr.top() + cr.height()

    def shown(top):
        at = top + line_h - px                     # the box _paint_state_mark draws: it ends at the line's end
        return max(0.0, min(at + px, hi) - max(at, lo))
    tops = _drawn_line_tops(label, cr, flags, text)
    best = max(tops, key=lambda t: (shown(t), -t)) if tops else cr.top()
    return br.left(), best, line_h


def _label_has_text_control(label, fmt, text) -> bool:
    """Whether QLabel paints ``label``'s words through a QWidgetTextControl (QLabelPrivate::needTextControl):
    effectively rich (or Markdown) text, or text the user can select. Otherwise QPainter.drawText paints them."""
    rich = (fmt in (Qt.TextFormat.RichText, Qt.TextFormat.MarkdownText)
            or (fmt == Qt.TextFormat.AutoText and _QtGui.Qt.mightBeRichText(text)))
    sel = Qt.TextInteractionFlag.TextSelectableByMouse | Qt.TextInteractionFlag.TextSelectableByKeyboard
    return rich or bool(label.textInteractionFlags() & sel)


def _drawn_line_tops(label, cr, flags, text) -> list:
    """The tops of the lines QPainter.drawText DRAWS of ``text`` in ``cr`` at ``flags``, in the label's coordinates
    -- its formatter's own arithmetic (qpainter.cpp's qt_format_text): a line at a whole pixel after the
    last plus the font's leading, laid out only until the lines reach the rect's height (clipping, no bounding
    rect asked), then the block of THOSE lines aligned in the rect -- so an overflowing block's top can lie above
    it. Laid out at the label's own device, as the paint is."""
    lay = QTextLayout(text.replace("\n", "\u2028"), label.font(), label)
    opt = QTextOption()                            # WordWrap: the formatter's default, used with TextWordWrap
    if flags & Qt.TextFlag.TextWrapAnywhere.value:
        opt.setWrapMode(QTextOption.WrapMode.WrapAnywhere)
    lay.setTextOption(opt)
    width = max(0.0, float(cr.width())) if flags & Qt.TextFlag.TextWordWrap.value else float(0x01000000)
    lead = QFontMetricsF(label.font(), label).leading()
    tops, height = [], -lead
    lay.beginLayout()
    while True:
        line = lay.createLine()
        if not line.isValid():
            break
        line.setLineWidth(width)
        height = math.ceil(height + lead)
        line.setPosition(QPointF(0, height))
        tops.append(height)
        height += line.ascent() + line.descent()
        if height >= cr.height():
            break
    lay.endLayout()
    if flags & Qt.AlignmentFlag.AlignBottom.value:
        yoff = cr.height() - height
    elif flags & Qt.AlignmentFlag.AlignVCenter.value:
        yoff = (cr.height() - height) / 2
    else:
        yoff = 0.0
    return [cr.top() + yoff + t for t in tops]


def _paint_state_mark(label) -> None:
    spec = state_mark_spec(label.property("state"))
    room = mark_room(label)
    if spec is None or room <= 0 or not label.text():
        return
    px = icons.text_icon_px(label.font())
    left, top, line_h = _first_line_box(label)
    group = QPalette.ColorGroup.Active if label.isEnabled() else QPalette.ColorGroup.Disabled
    ink = label.palette().color(group, label.foregroundRole()).name()
    d = label.devicePixelRatioF()
    # the box ends where the first line's descent ends: inline_img's place, which icons.text_icon_px sizes to
    # centre on the capitals. Snapped to a DEVICE pixel, so the render lands 1:1 and is never resampled.
    at = QPointF(round((left - room) * d) / d, round((top + line_h - px) * d) / d)
    p = QPainter(label)
    try:
        p.drawPixmap(at, icons.pixmap(spec[0], ink, px, widget=label))   # at the label's own ratio (the V4 law)
    finally:
        p.end()


def section(title, *, parent=None):
    """A titled CARD -- the QGroupBox replacement.

    The card stays: it is a genuinely useful logical section indicator, and the measurements say the box
    was never the problem. What was ugly is specific and fixable:

    1. **The caption sat ON the border**, breaking the stroke around itself -- the Win32 ``fieldset``
       idiom every modern design language dropped. It is also the one thing QSS cannot fix: ``font-*`` on
       ``QGroupBox::title`` is silently ignored (colour is its only lever), so the title could never be
       given weight while Qt was drawing it. Hence a real QLabel, INSIDE the card, at the top.
    2. **The title had no presence** -- ``$muted`` at the same 13px as the body it labelled. Now the
       11px/600/+1px-tracking overline role, which reads as a marker rather than as weak body text.
    3. **No horizontal padding** (``style.py``: "NB: no left/right padding") -- content ran to the edge.
       That amputation was defending against an h-scroll bug that never existed at the claimed magnitude
       (the offscreen QPA inflates text advances 2-3x; the widest real control is 642px against ~1080px
       of pane). Padding restored.

    NOT changed: the fill. ``surface_2`` on ``bg`` measures 1.31 in DARK -- a *stronger* step than
    GitHub's dark card (1.09). The elevation was fine; the research's "the fills do nothing" measured
    ``surface -> surface_2`` (1.17), which is not the pair a card on a page is seen against.

    Call shape mirrors :func:`disclosure` (the established idiom here)::

        st = widgets.section("Status")      # was: st = QGroupBox("Status")
        sv = st.content_layout              # was: sv = QVBoxLayout(st)
        sv.addWidget(...)                   # unchanged
        v.addWidget(st)                     # unchanged

    The title is upper-cased at the call site because Qt has no ``text-transform``.

    **Pair every adoption with a name.** Qt derives an unnamed control's screen-reader name from its
    enclosing QGroupBox TITLE; a card has no title for it to find, so any control that was leaning on the
    box goes silent. Give each one a ``setBuddy(label)`` (better names than the box gave anyway).
    """
    box = QFrame(parent)
    box.setProperty("role", "card")                  # $surface_2 + $radius_lg + a 1px $border edge
    v = QVBoxLayout(box)
    v.setContentsMargins(16, 12, 16, 16)             # the padding the fieldset never had
    v.setSpacing(10)                                 # title -> its rows
    # RUBRIC: the body rung, 600, $text -- a real size step AND a colour step over the hint text inside the
    # card. Was role="overline" (the caption rung, $muted), which made a card's title exactly the size and
    # colour of its own footnotes. See style.py's cardtitle rule for the full receipt.
    #
    # The .upper() goes with it, and the two are coupled rather than a separate taste call: uppercase +
    # letter-spacing is an EYEBROW convention, and it works because it is small. At the body rung it reads
    # as a shout. Measured, dropping it also makes the six longest real titles 12.7-16.2% NARROWER, so the
    # size bump costs no width -- it pays for itself. setAccessibleName stays: it is now redundant with the
    # visible text, which is the point -- a screen reader and the screen finally say the same thing.
    lab = role_label(title, "cardtitle")
    lab.setAccessibleName(title)
    v.addWidget(lab)
    # The content host is a LAYOUT, never a wrapper QWidget. The stylesheet opens with a universal
    # `QWidget { background-color: $bg; }`, so a bare QWidget in here paints the PAGE colour on top of the
    # card's fill -- a visible darker rectangle inside every card, i.e. the exact box-in-box this is meant
    # to kill. It hides on a borderless section (bg on bg) and only surfaces once the card has a fill.
    body_lay = QVBoxLayout()
    body_lay.setContentsMargins(0, 0, 0, 0)
    body_lay.setSpacing(8)
    v.addLayout(body_lay)
    box.content_layout = body_lay
    box.title_label = lab
    return box


class StatusChip(QLabel):
    """A small pill label (``role="chip"``) whose ``kind`` (info / good / warn / crit) tints it, and whose
    accessible name says the kind -- ``"warn: 2 issues"`` -- so status never rides on colour alone.

    THE NAME IS KEPT CURRENT. The factory used to copy the FIRST text into the name, frozen (the batch-7 S2
    class): a chip re-said later kept announcing its birth words, and one born empty had no kind in its name
    at all, so the two call sites that re-say a chip each hand-rebuilt the name beside every setText. Here
    every setter that changes the words re-says the name -- ``setText``, ``setNum``, ``clear`` and the
    picture setters, which blank the text (Qt's C++ setters never pass through a Python ``setText``, so a
    cleared chip kept saying "warn: 2 issues") -- and so does every change to ``kind`` (a bare
    ``setProperty("kind", ...)``, caught as the property-change event). :meth:`set_status` moves the words
    and the kind as ONE change: it says the name once, never the in-between "good: stale" a kind flipped
    ahead of its words would send. The name is set only when it differs, so each change is announced once.

    A CALLER'S OWN NAME STANDS. The chip writes only the name it last wrote: a caller that sets another
    (``setAccessibleName``, :func:`role_label`'s contract) keeps it through every later change of words or
    kind, and setting ``""`` hands the name back to the chip."""

    def __init__(self, text="", kind="info", parent=None):
        super().__init__(text, parent)
        self._said = ""                            # the last name the chip itself wrote
        self._hush = False                         # set_status: one name for the whole change
        self.setProperty("role", "chip")
        self.setProperty("kind", kind)             # names it (the property-change event, below)

    def setText(self, text):                       # noqa: N802 (Qt override, Python callers)
        super().setText(text)
        self._say()

    def setNum(self, n):                           # noqa: N802 (Qt override: QLabel's C++ setter skips setText)
        super().setNum(n)
        self._say()

    def clear(self):                               # Qt override: the same
        super().clear()
        self._say()

    def setPixmap(self, pm):                       # noqa: N802 (a picture blanks the text, so the name too)
        super().setPixmap(pm)
        self._say()

    def setPicture(self, pic):                     # noqa: N802
        super().setPicture(pic)
        self._say()

    def setMovie(self, mv):                        # noqa: N802
        super().setMovie(mv)
        self._say()

    def set_status(self, text, kind):
        """Say ``text`` in ``kind``'s tint: the words, the tint and the spoken name move together (a
        ``setProperty`` alone leaves the old tint -- :func:`repolish`), as one name change."""
        self._hush = True
        try:
            if self.property("kind") != kind:
                self.setProperty("kind", kind)
                repolish(self)
            super().setText(text)
        finally:
            self._hush = False
        self._say()

    def event(self, ev):                           # noqa: N802 (Qt override)
        if ev.type() == QEvent.Type.DynamicPropertyChange and bytes(ev.propertyName()) == b"kind":
            self._say()
        return super().event(ev)

    def _say(self):
        if getattr(self, "_hush", True):           # mid-set_status, or not yet built
            return
        own = self.accessibleName()
        if own and own != self._said:              # a caller named this chip itself: its name stands
            return
        text, kind = self.text(), self.property("kind")
        name = f"{kind}: {text}" if text and kind else ""
        if name != own:
            self._said = name
            self.setAccessibleName(name)


def status_chip(text, kind="info", *, parent=None):
    """A small pill label (:class:`StatusChip`): ``kind`` tints it and its accessible name says the kind,
    kept current as the text or the kind changes."""
    return StatusChip(text, kind, parent)


def empty_state(glyph, purpose, *, teach=None, actions=(), parent=None, icon_pixmap=None,
                teach_width=(380, 460)):
    """A centered TEACHING empty-state -- the antidote to a black void / a bare "nothing loaded" panel:
    a large decorative icon/glyph, a one-line purpose, an optional teaching sentence, and optional
    primary-action button(s). ``actions`` is an iterable of ``(label, callback)`` (falsy entries are
    skipped, so a caller can gate one on availability); the first surviving action is accented as the
    primary. ``icon_pixmap`` (Phase 8) shows an SVG icon instead of the text ``glyph`` -- pass an
    ``icons.Glyph`` so it renders at the label's own screen ratio (a ready QPixmap is one ratio); either way the
    mark is decorative (no accessible name) -- the purpose + teach lines carry the meaning for a screen
    reader. ``teach_width`` (min, max) is the teach line's pinned measure: the default suits a wide document
    pane, but a NARROW host (e.g. the ~300px project navigator) must pass a smaller floor or the fixed
    minimum inflates the whole column's minimum width. Returns a QWidget ready to drop into any empty host."""
    w = QWidget(parent)
    v = QVBoxLayout(w)
    v.setContentsMargins(24, 24, 24, 24)
    v.setSpacing(8)
    v.addStretch(1)
    # decorative either way, and NOT by setAccessibleName(""): an empty name makes Qt read the label's
    # text, and the text glyph was announced by its Unicode name. A pixmap label has no text to fall back
    # to; a text glyph is painted by GlyphMark, whose label text stays empty.
    if icon_pixmap is not None:
        from . import icons
        g = role_label("", "empty_glyph")
        if isinstance(icon_pixmap, icons.Glyph):            # rendered HERE, at this label's own screen ratio
            icons.set_label_icon(g, *icon_pixmap)           # (and again if it moves to another screen)
        else:
            g.setPixmap(icon_pixmap)
    else:
        g = GlyphMark(glyph, "empty_glyph")
    g.setAlignment(Qt.AlignmentFlag.AlignCenter)
    v.addWidget(g)
    p = role_label(purpose, "empty_title")
    p.setAlignment(Qt.AlignmentFlag.AlignCenter)
    p.setWordWrap(True)
    v.addWidget(p)
    if teach:
        t = caption(teach)
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        t.setWordWrap(True)
        t.setMinimumWidth(teach_width[0])               # a word-wrapped label between stretches collapses to
        t.setMaximumWidth(teach_width[1])               # its hint width -- pin a readable measure (caller's)
        trow = QHBoxLayout()
        trow.addStretch(1)
        trow.addWidget(t)
        trow.addStretch(1)
        v.addLayout(trow)
    acts = [a for a in actions if a]
    if acts:
        brow = QHBoxLayout()
        brow.addStretch(1)
        for i, (label, cb) in enumerate(acts):
            b = QPushButton(label)
            if i == 0:                                  # the first action is the primary -> accented
                b.setObjectName("accent")
            if cb is not None:
                b.clicked.connect(lambda _=False, c=cb: c())
            brow.addWidget(b)
        brow.addStretch(1)
        v.addLayout(brow)
    v.addStretch(1)
    return w


# ---- C++-BUILT LIST ROWS ------------------------------------------------------------------------------------
# A row built in Python -- ``QListWidgetItem(text)`` -- is a shiboken WRAPPER class whose C++ destructor calls
# back into shiboken. When its dialog is freed, Qt deletes the dialog, then the list, then the row, and that
# destructor ran into BindingManager::releaseWrapper on a wrapper already torn down: the 2026-12-08 crash (the
# animation picker, Cancel mid-preview; named from the minidump's RTTI, never reproduced). A row built IN C++
# has no wrapper class, so Qt deletes it without calling shiboken at all. So a list in a dialog that is freed:
#   * builds its rows with :func:`add_row` (never ``QListWidgetItem(...)``),
#   * keeps only PLAIN values (int / str / float / bool) as row data -- a Python object would ride the row
#     as a PyObject and be released in the middle of Qt's teardown -- and reads them back with
#     :func:`row_data` / :func:`current_data`, by row NUMBER,
#   * listens to the row-number signals (``currentRowChanged``, the view's ``activated`` /
#     ``doubleClicked(QModelIndex)``, the model's ``dataChanged``), never the item-carrying ones
#     (``currentItemChanged``, ``itemActivated``, ``itemChanged`` ...), which hand Python a wrapper per row,
#   * and never KEEPS a row object (``lst.item(i)`` is fine as a temporary; it is released at once).
# Fenced per dialog by tests/test_workspace_list_rows.py (and test_anim_picker for the picker).
_ROW_DATA_TYPES = (int, str, float, bool)


def add_row(lst: QListWidget, text: str, *, data=None, tooltip: str | None = None, icon=None, align=None,
            check=None, enabled: bool = True, pickable: bool = True, bold: bool = False,
            foreground=None) -> int:
    """Append one C++-built row to ``lst`` and return its row number (see the block above).

    ``data`` is the row's ``UserRole`` value -- a PLAIN value or None (a Python object raises TypeError:
    a law in a docstring is a wish). ``check`` (a ``Qt.CheckState``) makes the row user-checkable in that
    state; ``enabled=False`` greys it (still hoverable, so its tooltip shows); ``pickable=False`` is
    ``NoItemFlags`` -- a heading or a "nothing matches" line the keys and the mouse pass over."""
    if data is not None and not isinstance(data, _ROW_DATA_TYPES):
        raise TypeError(f"add_row: row data must be a plain value, not {type(data).__name__} -- keep the "
                        "record on the dialog and look it up by row number")
    lst.addItem(text)
    row = lst.count() - 1
    it = lst.item(row)                              # a TEMPORARY wrapper of the C++ row: released on return
    if data is not None:
        it.setData(Qt.ItemDataRole.UserRole, data)
    if tooltip:
        it.setToolTip(tooltip)
    if icon is not None:
        it.setIcon(icon)
    if align is not None:
        it.setTextAlignment(align)
    if check is not None:
        it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        it.setCheckState(check)
    if not enabled:
        it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEnabled)
    if not pickable:
        it.setFlags(Qt.ItemFlag.NoItemFlags)
    if bold:
        f = it.font()
        f.setBold(True)
        it.setFont(f)
    if foreground is not None:
        it.setForeground(QColor(foreground))
    return row


def row_data(lst: QListWidget, row: int, role=Qt.ItemDataRole.UserRole):
    """Row ``row``'s ``role`` value read through the MODEL (no row wrapper is made), or None off the end."""
    if not 0 <= row < lst.count():
        return None
    return lst.model().index(row, 0).data(role)


def current_data(lst: QListWidget, role=Qt.ItemDataRole.UserRole):
    """The current row's ``role`` value (None when no row is current)."""
    return row_data(lst, lst.currentRow(), role)


def list_heading(view: QListWidget, text: str, *, bold: bool = False) -> int:
    """Append a SECTION HEADING row to ``view`` and return its row number: a row you cannot pick, in the full
    text ink. Built in C++ (:func:`add_row`): the drift list it heads lives in a dialog that is freed.

    Unpickable is ``NoItemFlags``, so the arrow keys and the mouse pass over it -- and Qt reports such a row
    as :disabled, which the app sheet mutes (``QListView::item:disabled``, for a greyed-out choice). A heading
    is not a greyed-out choice, and muted it read dimmer than the rows under it. So this also marks the
    LIST ``[headings="true"]``, the sheet's one exception: in a list built with headings, an unpickable row
    is a heading and keeps the text ink. Every heading row in the app goes through here (the drift list's
    per-file headings, the battle node list's section headers); a list that mixes headings with genuinely
    disabled choices would need a different marker, and none does.
    """
    row = add_row(view, text, pickable=False, bold=bold)
    if view.property("headings") is not True:
        view.setProperty("headings", True)
        repolish(view)                              # a property the sheet selects on: re-evaluate it now
    return row


def region_catalog_list(arcset, *, exclude=frozenset(), show_counts=False):
    """The FF9-region picker's checkable list, built once for both catalogs.

    ``shell._pick_regions`` ('Add region to arc') and ``importdoc.open_region_catalog`` ('Fork FF9
    regions') were byte-twins over ``refarc.load_region_catalog()`` that had drifted -- one annotated a
    member-field count, the other disabled the arc's existing members -- so a format/tooltip fix had to
    land twice. This owns the row shape; both callers keep their own QDialog + accept handler and read
    the checked ``UserRole`` keys back.

    Each row is ``NAME   (seed N[  ·  K fields])[   ✓ in arc]``, ``UserRole`` = the region key, the
    catalog ``note`` as tooltip. ``exclude`` (region keys already chained into the target arc) disables
    and tags those rows and appends '  (already in this arc)' to their tooltip -- append is idempotent, so
    a chained region is not re-addable. ``show_counts`` appends the field count where the arc lists
    members. With the defaults (no exclude, no counts) the list is the shell picker verbatim; with
    ``show_counts=True`` it is Import's verbatim.
    """
    lst = QListWidget()
    for a in arcset.arcs:                                # C++-built rows: both pickers are freed dialogs
        excluded = a.key in exclude
        count = (f"  ·  {len(a.members)} field{'' if len(a.members) == 1 else 's'}"
                 if show_counts and a.members else "")
        tag = "   ✓ in arc" if excluded else ""
        add_row(lst, f"{a.name}   (seed {a.seed}{count}){tag}", data=a.key,
                check=Qt.CheckState.Unchecked,
                # the catalog note shows even on a disabled row
                tooltip=(a.note + ("  (already in this arc)" if excluded else "")) if a.note else None,
                enabled=not excluded)                    # already chained -> not re-addable (idempotent append)
    return lst


def attach_shadow(widget, *, blur=32, dy=8, alpha=110):
    """Give a FLOATING layer (a Ctrl-K palette card, a frameless popover) real depth via a
    QGraphicsDropShadowEffect. Apply to a ROUNDED card that sits inside a transparent, margined host so the
    blur has room to spill and the rounded corners don't bleed a hard rectangle (Report F-§2). No-op-safe:
    returns the widget. Not for native top-level menus/dialogs -- those already get an OS shadow on Windows."""
    eff = QGraphicsDropShadowEffect(widget)
    eff.setBlurRadius(blur)
    eff.setXOffset(0)
    eff.setYOffset(dy)
    eff.setColor(QColor(0, 0, 0, alpha))
    widget.setGraphicsEffect(eff)
    return widget


def disclosure(title, *, expanded=False, parent=None):
    """A collapsible 'advanced' section (progressive disclosure): a flat toggle header (▸/▾ + ``title``) over
    a hidden-by-default content area. The caller fills ``box.content_layout``; ``box.toggle_button`` is the
    header. Reusable for the Import secondary jobs + the Build advanced drawer -- keeps the routine path front
    and centre while the power-user controls stay one click away."""
    box = QWidget(parent)
    # ON ITS CALLER'S GROUND: a bare QWidget paints the PAGE, so in a card (the Cutscene step editor's
    # extras) the drawer laid a plate of page colour around its toggle. TRANSPARENT reaches the body (and
    # any bare container a caller puts inside) and no real control -- a text box keeps its own ground.
    box.setStyleSheet(TRANSPARENT)
    v = QVBoxLayout(box)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(0)
    btn = QToolButton()
    btn.setObjectName("disclosureToggle")
    btn.setCheckable(True)
    btn.setChecked(expanded)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    note = [""]                                         # set_note's text, shown after the title

    def _label():
        return title + (f"  ({note[0]})" if note[0] else "")

    btn.setText(("▾  " if expanded else "▸  ") + _label())
    btn.setAccessibleName(title)
    body = QWidget()
    body_lay = QVBoxLayout(body)
    body_lay.setContentsMargins(2, 6, 0, 0)
    body_lay.setSpacing(8)
    body.setVisible(expanded)

    def set_note(text="", state=None):
        """Say something about what is INSIDE on the header itself -- "1 problem" -- so a closed drawer
        cannot hide it. ``state`` ("error" / "warn") colours the header by the sheet's
        ``#disclosureToggle[state=...]`` rules; "" / None clears both. A screen reader hears the note too."""
        note[0] = text or ""
        btn.setText(("▾  " if btn.isChecked() else "▸  ") + _label())
        btn.setAccessibleName(_label())
        btn.setProperty("state", (state or "") if note[0] else "")
        repolish(btn)

    def _toggle(on):
        btn.setText(("▾  " if on else "▸  ") + _label())
        if on:                                          # expand: reveal, then grow 0 -> content height,
            # (from where it stands when a collapse is undone mid-way: animate_height stops that one)
            start = body.height() if body.isVisible() else 0
            body.setVisible(True)                       # then release the pin so it tracks content again
            target = max(body.sizeHint().height(), 1)
            anim.animate_height(body, start, target,
                                on_finished=lambda: body.setMaximumHeight(_QWIDGETSIZE_MAX))
        else:                                           # collapse: shrink current -> 0, THEN hide
            anim.animate_height(body, body.height(), 0, on_finished=lambda: body.setVisible(False))
    btn.toggled.connect(_toggle)
    v.addWidget(btn)
    v.addWidget(body)
    box.content_layout = body_lay
    box.toggle_button = btn
    box.set_note = set_note
    return box


def repolish(widget):
    """Re-evaluate ``widget``'s QSS after a dynamic property (role / state / kind) changed -- Qt does NOT
    restyle automatically on a setProperty. Cheap; call it right after flipping a selector-affecting
    property (e.g. a form hint toggling state='error')."""
    st = widget.style()
    st.unpolish(widget)
    st.polish(widget)
    widget.update()


def tabular(widget):
    """Turn ON tabular (fixed-width) figures on ``widget``'s font so ids / coordinates / byte offsets line
    up in columns. Uses the Qt 6.7+ font-feature API; a silent no-op on older Qt. Returns the widget."""
    try:
        font = widget.font()
        font.setFeature(QFont.Tag("tnum"), 1)
        widget.setFont(font)
    except Exception:       # noqa: BLE001  (older Qt lacks setFeature/Tag -> skip, non-fatal)
        pass
    return widget


def install_wheel_guard(app=None):
    """Install the shared :class:`WheelGuard` on the running QApplication (idempotent; parented to the app
    so it outlives every widget). No-op returning ``None`` if there is no QApplication yet."""
    app = app or QApplication.instance()
    if app is None:
        return None
    guard = app.findChild(WheelGuard)              # already installed (e.g. a second window)? reuse it
    if guard is None:
        guard = WheelGuard(app)
        app.installEventFilter(guard)
    return guard

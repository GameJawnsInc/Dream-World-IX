"""Find-in-Output, and the session's JOB INDEX -- the console read as a DOCUMENT rather than a drain.

WHY THIS EXISTS. An earlier round made ``run_job`` stop clearing the console on purpose: *"the header is a
SEPARATOR, and a separator with nothing above it separates nothing"*. That change turned Output into a
MULTI-JOB DOCUMENT -- a whole session of builds, deploys, lints and imports, up to 5000 blocks -- and left
it with a drain's three controls: Wrap, Copy-everything, Clear. There was no search **anywhere in the app**
(``Ctrl+F`` was unbound app-wide), so the only way to find a line in the densest surface the app ships was
to scroll and read it. And the document's own structure -- the ``[HH:MM:SS] subject`` head lines, which the
GUI writes ITSELF and therefore knows with certainty -- was spent by nothing at all.

So: one mechanism (the head-line index), three affordances (find / jump to a job / copy just that job).

THE ARITHMETIC IS PURE AND THE QT PART IS THIN, deliberately -- :func:`find_all` and :func:`job_span` take
a ``str`` and return offsets, so the matching, the wrap-around and the span logic are all testable without
a QApplication. But a ``str`` offset is NOT a document position, and :class:`PositionMap` is the one place
the two meet. A QTextDocument counts UTF-16 code units; ``str`` counts code points. They agree on every
character in the Basic Multilingual Plane (each block separator is one of each) and part ways at every
character beyond it: an emoji in a log is ONE ``str`` index and TWO document positions, so every offset
after it landed one place early. The first build assumed the two were the same, its ASCII fence could not
see the difference, and Copy, the Jobs jump and every find highlight shifted after the first emoji (GUI
audit batch 8, O2). So a site that hands a ``str`` offset to a QTextCursor, or slices ``toPlainText()``
with a cursor's position, converts through ONE :class:`PositionMap` of the same text snapshot. The console
is plain text by construction -- ``_log`` uses QTextCursor + setCharFormat and NEVER appendHtml, precisely
so a line of stdout containing ``<`` is not eaten as markup -- which is what keeps the mapping this small.
``test_a_pure_offset_is_a_document_position`` (BMP) and ``test_workspace_console_b8.py`` (beyond it) drive
the real ``QTextDocument.find`` against it.

THE CURRENT MATCH IS HELD BY DOCUMENT POSITION, not by its index in the match list, for the same trim: when
the cap drops blocks off the front, the matches in them vanish and every later match's INDEX moves down, so
an index-held "current" silently jumped forward by however many matches were trimmed. The bar slides its
held position on the document's own ``contentsChange`` instead.

THE TRIM IS THE TRAP, and it is why a job is remembered by its TEXT and not by a block number. The console
caps at 5000 blocks (``setMaximumBlockCount``), which drops blocks off the FRONT -- so every stored block
number silently shifts on a long session, and a "jump to job" built on one would land somewhere else the
moment the log filled. A head line carries its own timestamp, so it is a locator: search for it, and if it
is gone, say so (the row disables) rather than guess.
"""

from __future__ import annotations

import re
from bisect import bisect_left

from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QTextEdit, QToolButton, QWidget,
)

from ..editor.feedback import TRACEBACK_HEADER
from ..editor.theme import derive
from . import widgets

# --------------------------------------------------------------------------------- the pure half


def find_all(text: str, needle: str, *, case: bool = False) -> list[int]:
    """Every start offset of ``needle`` in ``text``, left to right, non-overlapping. ``[]`` for an empty
    needle (an empty search matches nothing -- it must not match everything).

    Every offset indexes ``text`` ITSELF, and each match is ``len(needle)`` characters long. The case-blind
    search used to look in ``text.lower()``, but ``str.lower()`` is not length-preserving -- one dotted capital
    I becomes two code points -- so every offset after one indexed the lowered copy and landed a place late in
    the log. ``re.IGNORECASE`` folds case one character at a time, so its offsets are the text's own (its
    folding differs from ``lower()`` only in such corners)."""
    if not needle:
        return []
    if not case:
        return [m.start() for m in re.finditer(re.escape(needle), text, re.IGNORECASE)]
    out, i = [], text.find(needle)
    while i != -1:
        out.append(i)
        i = text.find(needle, i + len(needle))
    return out


def match_at_or_after(starts: list[int], pos: int) -> int:
    """Index of the first match starting at or after ``pos``, wrapping to 0. ``-1`` if there are none.

    This is the "find from where I am" rule, and the wrap is what makes Enter-Enter-Enter cycle instead of
    dead-ending at the last match."""
    for i, s in enumerate(starts):
        if s >= pos:
            return i
    return 0 if starts else -1


def job_spans(text: str, heads: list[str]) -> list[tuple[int, int] | None]:
    """``(start, end)`` for every job head, in one pass. ``None`` where a head has been trimmed off the
    front of the document (see the module docstring -- a real state, not an error).

    IN ORDER, CUMULATIVELY, and that is not tidiness -- it is the fix for a collision the naive version has.
    A head is ``[HH:MM:SS] subject``, so two jobs with the same subject in the same SECOND have BYTE-IDENTICAL
    heads (a lint of a small file right after another; two Checks). ``text.find(head)`` then returns the
    first occurrence for BOTH, and two different menu rows silently jump to the same place. Searching each
    head from the end of the previous one resolves duplicates to distinct occurrences, in order.

    A job ENDS where the next SURVIVING head begins, so the span is derived rather than stored: the last job
    of the session -- or one still streaming -- runs to the end of the text.
    """
    at, pos = [], 0
    for h in heads:
        j = text.find(h, pos)
        at.append(j)
        if j != -1:
            pos = j + len(h)
    out: list[tuple[int, int] | None] = []
    for i, start in enumerate(at):
        if start == -1:
            out.append(None)
            continue
        nxt = next((j for j in at[i + 1:] if j != -1), None)
        # `nxt - 1` drops the newline that belongs to the NEXT head. The last job has no such newline to
        # drop, so it ends at len(text) -- subtracting there chopped a real character off the final line
        # (a traceback's closing quote, measured).
        out.append((start, len(text) if nxt is None else max(start, nxt - 1)))
    return out


def job_span(text: str, heads: list[str], i: int) -> tuple[int, int] | None:
    """One job's span. See :func:`job_spans`, which this delegates to (callers needing every row should use
    that directly -- per-row calls here would rescan the whole document once per row)."""
    if not (0 <= i < len(heads)):
        return None
    return job_spans(text, heads)[i]


# Every code point that UTF-16 spells as a surrogate PAIR -- the ones a QTextDocument counts twice. Written as
# escapes, never literals: the source file stays ASCII here, so no line-based reader of it can trip on one.
_BEYOND_BMP = re.compile("[\U00010000-\U0010FFFF]")


class PositionMap:
    """``str`` index <-> QTextDocument position, for ONE snapshot of a plain-text document's text.

    The module docstring has the why. Build it from the SAME ``toPlainText()`` the offsets came from (or are
    about to slice), and spend it at the crossing: :meth:`to_doc` before ``QTextCursor.setPosition``,
    :meth:`to_py` on a cursor's ``position()``/``selectionStart()`` before slicing the text. Built in one C
    scan (a full 5000-block log is ~180k characters); each conversion is a bisect over the characters beyond
    the BMP, so an all-BMP log costs two empty-list bisects per call.
    """

    __slots__ = ("_py", "_doc")

    def __init__(self, text: str):
        self._py = [m.start() for m in _BEYOND_BMP.finditer(text)]       # their str indices, ascending
        self._doc = [i + k for k, i in enumerate(self._py)]              # ...and their document positions

    def to_doc(self, i: int) -> int:
        """The document position of ``str`` index ``i`` (``len(text)`` included: the end)."""
        return i + bisect_left(self._py, i)

    def to_py(self, pos: int) -> int:
        """The ``str`` index of document position ``pos``. A position between the two halves of one pair (Qt's
        own cursor movement never makes one) rounds DOWN, to that character's start."""
        return pos - bisect_left(self._doc, pos)

    def spans(self, starts: list[int], n: int) -> list[tuple[int, int]]:
        """The document span ``(start, end)`` of each ``n``-character match at the ``str`` offsets ``starts``.

        With no character beyond the BMP in the text the two index spaces are the same, so nothing is
        converted: that is the common log, and the hot path -- the find bar re-scans on every burst of a
        running build, and converting both ends of every match cost a fifth of each re-scan at full depth."""
        if not self._py:
            return [(s, s + n) for s in starts]
        return [(self.to_doc(s), self.to_doc(s + n)) for s in starts]


# The Python traceback's first line is FIXED by the interpreter, so it is an exact anchor rather than a guess
# -- and ONE constant, spelled once in the PySide6-free backend whose failure-anchor scan reads it too.
# Deliberately NOT extended to sniffing "error"/"warning" anywhere in a line: a build log is full of paths and
# prose containing both, and a register that cries wolf is worse than none.
TRACE_ANCHOR = TRACEBACK_HEADER

# The anchor AS THE INTERPRETER WRITES IT: the whole line, after nothing but an exception group's frame ("  + ",
# "    | "), whose own header reads "Exception Group Traceback ...". A line that merely QUOTES the anchor ("see
# 'Traceback (most recent call last):' above") opened a traceback when this was a substring test, and the next
# ordinary line was painted as its exception line. Group 1 is the frame: a "+" or "|" in it means a group.
_ANCHOR_LINE = re.compile(r"([ \t+|]*)(?:Exception Group )?" + re.escape(TRACE_ANCHOR) + r"\s*\Z")
_GROUP_FRAME = re.compile(r"[ \t]*[+|]")


def trace_registers(lines: list[str], inside=False) -> tuple[list[bool], object]:
    """Which of ``lines`` are traceback ink, and the traceback state after the last of them (falsy when none is
    open; otherwise a token to hand back on the next call).

    PER LINE, because the console used to colour per CHUNK: a pipe read that held the anchor painted every
    line read with it -- forty ``wrote ...`` lines before a traceback, the next step's output after it -- in
    the error ink (GUI audit batch 8, O1). A traceback is the anchor line, the indented frame lines under it,
    and the first unindented line, which is the exception itself and closes it; a blank line closes it with
    no ink. An EXCEPTION GROUP draws its whole traceback inside a ``+``/``|`` frame -- its own exception line
    and its nested sub-tracebacks are indented too -- so it closes instead at the first line outside the frame,
    which is then read afresh. ``inside`` carries an open traceback across calls, because an unbuffered child
    writes one frame per read: the caller holds it per job. Only a WHOLE line may reach this rule: an empty
    string is a blank line here, and a blank line closes a traceback.

    The exception line closes it, so the continuation lines of a multi-line exception message and the notes of
    ``add_note()`` -- unindented, after it -- stay in the body ink. That is chosen, not missed: they look exactly
    like the program's own next line after a traceback it caught and printed and carried on from, and the error
    ink on a program's ordinary output is the defect this rule exists to remove. Under-ink is the side of the
    don't-cry-wolf line to err on.
    """
    out = []
    for ln in lines:
        if inside == "group":
            if _GROUP_FRAME.match(ln):              # still inside the group's frame, nested anchors included
                out.append(True)
                continue
            inside = False                          # left the frame: this line is read afresh, below
        m = _ANCHOR_LINE.match(ln)
        if m:
            inside = "group" if m.group(1).strip(" \t") else "frames"
            out.append(True)
        elif not inside:
            out.append(False)
        elif not ln.strip():
            inside = False
            out.append(False)
        else:
            out.append(True)
            if ln[:1] not in (" ", "\t"):          # the exception line: the last line of this traceback
                inside = False
    return out, inside


# --------------------------------------------------------------------------------- the Qt half


class _Gauge(QLabel):
    """The match counter, which must not make the buttons beside it dance.

    ``setMinimumWidth``, never ``setFixedWidth`` -- reserving room for the common case kills the jitter,
    while a fixed width would CLIP the uncommon one, and clipping is the defect this study has already paid
    for twice (the round-9 status keys, ``kv``'s frozen column). Re-measured on FontChange because a width
    computed from a font is wrong the moment the text dial moves: same law as ``widgets._KvKey``/GAUGE.
    """

    _WIDEST = "8888 / 8888"

    def __init__(self, parent=None):
        super().__init__("", parent)
        self.setProperty("role", "muted")
        # its "no matches" turns error_text through set_state, which would also put the alert mark (and its
        # room) before the words -- moving the very buttons this class exists to hold still. The words say it.
        widgets.no_state_mark(self)
        self._fit()

    def _fit(self):
        self.setMinimumWidth(round(self.fontMetrics().horizontalAdvance(self._WIDEST)))

    def changeEvent(self, ev):                    # noqa: N802 (Qt override)
        super().changeEvent(ev)
        if ev.type() == QEvent.Type.FontChange:
            self._fit()


class _FindField(QLineEdit):
    """The needle box -- which has to own three keys ITSELF, because none of them arrive any other way.

    * **Shift+Enter.** ``returnPressed`` carries no modifier, so the previous-match binding cannot live
      there. The first build put it on a QShortcut hosted by a hidden zero-size QPushButton; measured, it
      NEVER FIRED (Qt disables shortcuts owned by an invisible widget) while the ``▲`` button's own tooltip
      advertised the key -- a documented affordance that did nothing.
    * **Enter.** Handled here too, so next/previous are one branch and cannot drift apart.
    * **Escape.** A QLineEdit with ``setClearButtonEnabled`` consumes Escape to clear itself, so the event
      never reaches the bar's ``keyPressEvent`` -- Esc would empty the field instead of closing the bar.

    Anything else falls through to QLineEdit, so ordinary typing, selection and the clear button are intact.
    """

    def __init__(self, bar):
        super().__init__(bar)
        self._bar = bar

    def keyPressEvent(self, ev):                   # noqa: N802 (Qt override)
        k, mods = ev.key(), ev.modifiers()
        if k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if mods & Qt.KeyboardModifier.ShiftModifier:
                self._bar.prev_match()
            else:
                self._bar.next_match()
            ev.accept()
            return
        if k == Qt.Key.Key_Escape:
            self._bar.close_bar()
            ev.accept()
            return
        super().keyPressEvent(ev)


class FindBar(QWidget):
    """An incremental find bar over a read-only ``QPlainTextEdit``: match count, step, wrap, highlight-all.

    TWO GROUNDS, TWO INKS, BOTH MEASURED. Every match gets the quiet ``find_bg`` fill; the CURRENT one gets
    the full ``accent``. Each sets its foreground EXPLICITLY, because a highlight is a new ground under the
    log's text and the ``log_fg``/``log_bg`` fence does not reach it -- the NINTH-GROUND LAW. Letting the
    log's own ink ride an accent fill measures 1.16-3.43:1, sub-AA in all eight palettes; the quiet tier is
    sub-AA in solarized-light. See ``theme._find_token`` and ``evidence/probe_find_ground.py``.

    THE CURRENT MATCH IS NOT A SELECTION, and that is deliberate rather than incidental: Qt paints the real
    selection OVER extra selections using the app palette's Highlight colour, so selecting the match would
    hand its ground to a colour this bar cannot reach or fence. The cursor moves to the match WITHOUT an
    anchor; both tiers are painted by ``setExtraSelections``, which owns the whole appearance. It also
    leaves the user's own selection alone -- which is what makes the Copy button's selection-first rule and
    a live search coexist.
    """

    # The shell makes room for this bar out of the DOCUMENTS pane when it opens and gives that room back
    # when it closes -- and the bar closes ITSELF (Esc, the X), so the shell has to hear about it. A signal
    # rather than a callback the constructor takes: the bar must work with no shell at all, which is what
    # makes it unit-testable against a bare QPlainTextEdit.
    closed = Signal()

    def __init__(self, target: QPlainTextEdit, pal, parent=None):
        super().__init__(parent)
        self._target = target
        # DERIVE, because `find_bg`/`find_fg` are derived keys and the shell's ``self.pal`` is the RAW palette
        # (`main()` does `Workspace(pick_palette(...))`). Reading them off the raw dict is a KeyError, not a
        # silent fallback -- the same trap `Workspace._derived` exists to document, where a defensive `.get`
        # once meant a token was never drawn in any palette. `derive` is idempotent, so this is safe on either.
        self._pal = derive(dict(pal))
        # Every match as a DOCUMENT span (start, end) -- converted once per scan through a PositionMap, so the
        # painter, the reveal and the step never see a str offset. `_starts` is their starts, for the step rule.
        self._spans: list[tuple[int, int]] = []
        self._starts: list[int] = []
        self._cur = -1                         # the counter's index into _spans, re-derived from _cur_at
        self._cur_at: tuple[int, int] | None = None   # the CURRENT match's span, held by position (see module)
        self._needle = ""
        # The document changed since the last scan, so _spans/_cur are out of date. Kept WHATEVER the bar's
        # visibility: a collapsed console hides the bar, and a hidden bar arms no refresh -- the first build
        # read only the timer, so a trim while collapsed went unseen and the first step afterwards walked the
        # old spans (the jump-forward-by-the-trim defect again). A step and a re-show both read this.
        self._stale = False

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(6)

        self.field = _FindField(self)          # owns Enter / Shift+Enter / Esc -- see _FindField
        self.field.setPlaceholderText("Find in output")
        self.field.setClearButtonEnabled(True)
        self.field.setAccessibleName("Find in output")
        self.field.textChanged.connect(self._on_typed)
        lay.addWidget(self.field, 1)

        self.count = _Gauge()
        lay.addWidget(self.count)

        self.btn_prev = QPushButton("▲")
        self.btn_prev.setObjectName("consoleHeadBtn")
        self.btn_prev.setToolTip("Previous match (Shift+Enter)")
        self.btn_prev.clicked.connect(self.prev_match)
        self.btn_next = QPushButton("▼")
        self.btn_next.setObjectName("consoleHeadBtn")
        self.btn_next.setToolTip("Next match (Enter)")
        self.btn_next.clicked.connect(self.next_match)
        self.btn_case = QPushButton("Aa")
        self.btn_case.setObjectName("consoleHeadBtn")
        self.btn_case.setCheckable(True)
        self.btn_case.setToolTip("Match case (a build log is full of paths where case matters)")
        self.btn_case.clicked.connect(lambda _on: self.refresh())
        close = QToolButton()
        close.setText("✕")
        close.setAutoRaise(True)
        close.setToolTip("Close the find bar (Esc)")
        close.setAccessibleName("Close find")
        close.clicked.connect(self.close_bar)
        for w in (self.btn_prev, self.btn_next, self.btn_case, close):
            lay.addWidget(w)

        # Output keeps streaming while the bar is open, and every arriving chunk moves every offset after it
        # (and the 5000-block cap moves the ones BEFORE it too). Re-running per chunk would rescan the whole
        # document on every read of a build's stdout, so the refresh is coalesced through one timer.
        #
        # AND THAT IS THE WHOLE BUDGET -- there is no cap on painted matches, because the measurement said
        # one would be speculative machinery. At FULL log depth (5000 blocks / ~165-179k chars), re-measured in
        # GUI audit batch 8 (offscreen, on a shared machine under load, so read these as ranges): refresh +
        # repaint is 27-36ms for 5,000 matches ("wrote") and 54-61ms for 10,000 (the single letter "o" --
        # pathological, nobody searches it), 69-99ms when the log also holds characters beyond the BMP. Of
        # that, the case-blind scan is ~1.5-2.5ms and the str -> document conversion 1-3.5ms where it runs --
        # and it runs only beyond the BMP (``PositionMap.spans``): an all-BMP log converts nothing. Against
        # this 180ms window the pathological case spends about half of one interval. A cap would also have to
        # either lie in the counter or announce itself, and neither is worth buying at that price.
        #
        # The timer's refresh does NOT reveal (``_settled``). Every line ``_log`` writes scrolls the console to
        # its tail, so a refresh that scrolled back to the current match made the view bounce between the two
        # on every burst of a running build (GUI audit batch 8, O3). Only a person's act -- typing, a step, the
        # case toggle, opening the bar -- moves the view to a match.
        self._restat = QTimer(self)
        self._restat.setSingleShot(True)
        self._restat.setInterval(180)
        self._restat.timeout.connect(self._settled)
        target.document().contentsChanged.connect(self._doc_changed)
        target.document().contentsChange.connect(self._doc_edit)

        self.setVisible(False)

    # ---- state ----
    def _doc_changed(self):
        if not self._needle:
            return
        self._stale = True
        if self.isVisible():
            self._restat.start()

    def _settled(self):
        self.refresh(reveal=False)

    def showEvent(self, ev):                       # noqa: N802 (Qt override)
        """Shown again (the console expanded under an open bar): re-read what changed while it was hidden, so the
        counter and the marks are the live log's before anyone reads them. Not a person's act on the bar, so the
        view stays where it is."""
        super().showEvent(ev)
        if self._stale and self._needle:
            self._restat.stop()
            self.refresh(reveal=False)

    def _doc_edit(self, pos, removed, added):
        """Slide the held current match with an edit, so the next scan finds THE SAME match.

        Output only appends at the end and the block cap only trims the front, but the rule is general: an
        edit wholly before the match moves it by the edit's net length, one wholly after leaves it, and one
        that takes it (the trim reaching it) resumes at the edit point -- the first match to survive it. An
        edit that removes what it adds (a format change) moves nothing."""
        at = self._cur_at
        if at is None or removed == added:
            return
        a, b = at
        if pos + removed <= a:
            d = added - removed
            self._cur_at = (a + d, b + d)
        elif pos < b:
            self._cur_at = (pos, pos)

    def open_for(self, seed: str = ""):
        """Show the bar and take focus. ``seed`` pre-fills the field (used by 'search for this line').

        The needle is re-read from the FIELD rather than assumed, because ``close_bar`` drops ``_needle``
        while the field keeps its text (deliberately -- reopening with your last search selected is what
        every find bar does). Without this re-sync, a reopen with no seed showed a needle in the box, a blank
        counter and no highlights: the widget saying one thing and the state another. A seeded reopen hid the
        bug, since setText fires textChanged and _on_typed sets the needle for free.
        """
        self.setVisible(True)
        if seed:
            self.field.setText(seed)
        self._needle = self.field.text()
        self.field.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self.field.selectAll()
        self.refresh()

    def close_bar(self):
        """Hide the bar, drop every highlight, hand focus back to the log.

        THE GOES-AWAY LAW: an affordance for a thing you are no longer doing must leave, and leave nothing
        behind -- a stale highlight after the bar is gone is a mark with no explanation on screen."""
        self.setVisible(False)
        self._spans, self._starts, self._cur, self._cur_at, self._needle = [], [], -1, None, ""
        self._stale = False
        self._restat.stop()
        self._target.setExtraSelections([])
        self._target.setFocus(Qt.FocusReason.OtherFocusReason)
        self.closed.emit()

    def keyPressEvent(self, ev):                   # noqa: N802 (Qt override)
        if ev.key() == Qt.Key.Key_Escape:
            self.close_bar()
            return
        super().keyPressEvent(ev)

    # ---- search ----
    def _on_typed(self, text):
        self._needle = text
        self._cur, self._cur_at = -1, None         # a fresh needle searches from the cursor, not from the
        self.refresh()                             # old match's place (which meant nothing for a new word)

    def refresh(self, reveal: bool = True):
        """Re-scan, re-count, re-paint; ``reveal`` scrolls to the current match. Idempotent -- safe to call
        from the typing path, the case toggle and the coalesced document-change timer alike (the timer passes
        ``reveal=False``: see ``_restat``).

        The scan is over ``str``; everything after it is in DOCUMENT positions, converted here once through a
        :class:`PositionMap` of the same snapshot. The current match is found again by the position it is
        held at (``_doc_edit`` keeps that true across a trim), never by its old index. A re-scan is the one
        thing that makes the spans current, so it alone clears ``_stale``."""
        text = self._target.toPlainText()
        self._stale = False
        self._spans = PositionMap(text).spans(find_all(text, self._needle, case=self.btn_case.isChecked()),
                                              len(self._needle))
        self._starts = [a for a, _b in self._spans]
        if self._starts:
            frm = (self._target.textCursor().position() if self._cur_at is None else self._cur_at[0])
            self._cur = match_at_or_after(self._starts, frm)
            self._cur_at = self._spans[self._cur]
        else:
            self._cur, self._cur_at = -1, None
        self._sync()
        if reveal and self._cur >= 0:
            self._reveal()

    def next_match(self):
        self._step(+1)

    def prev_match(self):
        self._step(-1)

    def _step(self, d):
        # An edit that TOOK the held match (the trim reaching it) collapsed it to the edit point (``_doc_edit``).
        # Read before the re-read below, which replaces it.
        taken = self._cur_at is not None and self._cur_at[0] == self._cur_at[1]
        if self._stale:                            # the log moved since the last scan (the bar shown or not):
            self._restat.stop()                    # step on the live text, not on positions a trim has shifted
            self.refresh(reveal=False)
        if not self._starts:
            return
        if taken and d > 0:
            # The re-read resumed at the first match to survive the edit -- which IS the next one, and the user
            # saw no current mark to step from (it went with its text). Adding one more skipped it.
            d = 0
        self._cur = (self._cur + d) % len(self._starts)     # wraps both ways
        self._cur_at = self._spans[self._cur]
        self._sync()
        self._reveal()

    def _sync(self):
        """The counter + the enabled states + the highlights, from ``_starts``/``_cur``."""
        n = len(self._starts)
        if not self._needle:
            self.count.setText("")
            widgets.set_state(self.count, "")
        elif n:
            self.count.setText(f"{self._cur + 1} / {n}")
            widgets.set_state(self.count, "")
        else:
            self.count.setText("no matches")
            # `error_text`, via the app's own QLabel[state="error"] rule -- the one status ink already
            # fenced at 4.5:1 on every ground. A hand-picked red here would be the chip's old bug again.
            widgets.set_state(self.count, "error")
        for b in (self.btn_prev, self.btn_next):
            b.setEnabled(n > 1)
        self._paint()

    def _paint(self):
        """Both highlight tiers, in one ``setExtraSelections`` pass."""
        pal = self._pal
        quiet = QTextCharFormat()
        quiet.setBackground(QColor(pal["find_bg"]))
        quiet.setForeground(QColor(pal["find_fg"]))
        loud = QTextCharFormat()
        loud.setBackground(QColor(pal["accent"]))
        loud.setForeground(QColor(pal["accent_fg"]))
        sels = []
        for i, (s, e) in enumerate(self._spans):
            # QTextEdit.ExtraSelection, not QPlainTextEdit's -- Qt declares the struct on QTextEdit and
            # QPlainTextEdit.setExtraSelections consumes it. PySide6 has no QPlainTextEdit.ExtraSelection at
            # all, so the intuitive spelling is an AttributeError on the first keystroke of the first search.
            sel = QTextEdit.ExtraSelection()
            cur = QTextCursor(self._target.document())
            cur.setPosition(s)                     # document positions both: the END is converted too, since
            cur.setPosition(e, QTextCursor.MoveMode.KeepAnchor)   # the needle itself may hold an emoji
            sel.cursor = cur
            sel.format = loud if i == self._cur else quiet
            sels.append(sel)
        self._target.setExtraSelections(sels)

    def _reveal(self):
        """Scroll the current match into view WITHOUT selecting it (see the class docstring)."""
        cur = self._target.textCursor()
        cur.setPosition(self._spans[self._cur][0])
        self._target.setTextCursor(cur)
        self._target.ensureCursorVisible()

    def retheme(self, pal):
        """A live theme switch: both tiers are QPainter-side formats, so the stylesheet cannot reach them."""
        self._pal = derive(dict(pal))
        if self.isVisible():
            self._paint()

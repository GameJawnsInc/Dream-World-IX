"""A generic Qt form renderer for :mod:`..editor.forms` specs (Phase 4 of the GUI makeover).

Builds a Qt form (a labelled widget per :class:`..editor.forms.Field`) + a dict of value getters from a
spec + flat values. Saving goes through ``forms.build_entity`` -- the SAME tk-free parser the tkinter
editor uses -- so a field edited in the Qt shell round-trips byte-identically to one edited in the old
editor. The renderer is thin; all parsing/validation stays in ``editor.forms`` (unit-tested headless).

Mapping: BOOL -> QCheckBox, PRESET -> an editable QComboBox seeded with the archetype names (a custom
string is still accepted), ENUM -> a non-editable QComboBox of its fixed words, FACING -> a number box
with a compass beside it (:mod:`.facingdial`), a whole number that takes a word too -> :class:`_WordBox`,
everything else -> a QLineEdit. A catalog-backed field also gets a "Browse…"
button wired to :class:`CatalogPicker`, which reuses the UI-agnostic ``infohub.browse`` spine (exactly
like the tkinter editor's picker) so the two stay in lockstep.
"""

from __future__ import annotations

import collections
import html
import math
import re
import threading

from PySide6.QtCore import QAbstractListModel, QEvent, QModelIndex, QSize, Qt, Signal
from PySide6.QtGui import QFontMetricsF, QKeyEvent, QPixmap
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QMessageBox, QPlainTextEdit, QPushButton, QSizePolicy, QSplitter, QStyle, QStyledItemDelegate,
    QStyleOptionComboBox, QTextEdit, QToolButton, QVBoxLayout, QWhatsThis, QWidget,
)

from . import concepts, facingdial, style, widgets
from .. import dialogue as _dlg
from .. import infohub
from .. import prefs
from ..content.text import DEFAULT_WRAP_WIDTH
from ..editor import forms, screenframe
from ..editor.theme import _mix, derive

# A form field whose value is a story-flag / scenario reference gets a "?" concept badge derived from its
# KIND (so every flag/scenario field is covered without tagging each Field); an explicit Field.concept wins.
_KIND_CONCEPT = {forms.FLAGREF: "story-flag", forms.FLAGPAIR: "story-flag",
                 forms.FLAGDICTLIST: "story-flag", forms.LATERLIST: "story-flag", forms.SCENARIOREF: "scenario"}

# Guided beginner mode (Phase 7): build_form tucks the expert fields of each spec into a per-form 'Advanced
# options' drawer. Global (not threaded through the many call sites); the shell sets it at startup + on toggle
# and re-mounts the open form. Nothing is removed -- Guided only tucks; Full shows every field inline.
_GUIDED = True


def set_guided(on):
    """Set the global Guided beginner mode read by :func:`build_form`."""
    global _GUIDED
    _GUIDED = bool(on)


# THE RICH-TEXT RAMP. This module's document bodies -- the Info Hub catalog card, an entry's detail, the
# concept card -- are HTML handed to a QTextEdit, and no QSS role reaches inside a text document. So they
# had their own private type ramp, hard-typed: a 13px body (the body rung's OLD value, stale since QUARTO
# P1 moved it to 14) with 14/15px headings that sat BELOW the app's 18px head. Two ramps, one app, and the
# smaller one was the only place a newcomer reads at length.
#
# It is also the last surface deaf to CALIBRE: a widget stylesheet OUT-RANKS the application sheet and
# survives its re-render, so the dial moved every tab and left the Info Hub at 13px.
#
# A GLOBAL, because this module already made that call for exactly this reason -- see _GUIDED above:
# "not threaded through the many call sites; the shell sets it at startup + on toggle". Same shape, same
# owner, same lifecycle. Threading a scale through build_form / CatalogPicker / every concept card would
# be a second mechanism for one fact.
_TEXT_SCALE = 100


def set_text_scale(pct):
    """Set the global text-size percent read by this module's rich-text bodies (the shell owns it)."""
    global _TEXT_SCALE
    _TEXT_SCALE = int(pct)


def _px(rung):
    """A type rung as a px int, at the live scale -- for HTML, which cannot reference a QSS token."""
    return style.type_px(rung, _TEXT_SCALE)


def _is_advanced(f):
    """An expert field the Guided mode tucks away: an explicit ``Field.advanced`` OR a help string that opens
    with 'advanced' (the convention already used across the specs for model/animset/borrow_bg/…)."""
    return getattr(f, "advanced", False) or (f.help or "").strip().lower().startswith("advanced")


def _concept_badge(term, palette):
    """A small '?' help badge that opens the plain-language concept card for ``term`` (via a lightweight
    What's-This bubble -- self-contained, no shell callback). Returns ``(button, card_html)`` or ``None`` if
    the term doesn't resolve to a card."""
    c = concepts.resolve(term)
    if c is None:
        return None
    card_html = f"<b>{c.title}</b><br>{c.html(palette['muted'])}"
    btn = QToolButton()
    btn.setText("?")
    btn.setObjectName("conceptBadge")
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    # The 22x22 box (a bigger hit target, WCAG 2.5.8) is now QSS -- style.py's conceptBadge rule pins it
    # via min/max-width+height, keyed to style.badge_box(scale). It used to be setFixedSize(22, 22) here,
    # which CALIBRE could not reach: a Python pin freezes the circle while the "?" inside it grows with
    # the text (audited: the glyph overflows a frozen 22px box at 150%), and any badge built before a live
    # scale change would keep the stale size. In QSS, one re-render moves the box and the glyph together.
    btn.setToolTip(f"Open the {c.title} concept card")
    btn.setAccessibleName(f"What is {c.title}")
    # The card opens UNDER THE BADGE, never at the mouse pointer: Tab to "?" and press Space and the
    # pointer can be anywhere on the screen, so the card used to open there, far from the field it
    # explains (GUI audit). A click lands on the badge anyway, so one anchor serves both.
    btn.clicked.connect(lambda: QWhatsThis.showText(_badge_anchor(btn), card_html, btn))
    return btn, card_html


def _badge_anchor(btn):
    """Where a concept card opens: the badge's own bottom-left corner, in screen coordinates."""
    return btn.mapToGlobal(btn.rect().bottomLeft())

# Fields whose value is a line shown in an FF9 text window -> they get a live wrap-preview (FF9 never
# auto-wraps, so the kit pre-breaks long lines; this shows exactly where). Keys match editor.forms specs.
DIALOGUE_KEYS = {"dialogue", "message", "prompt", "reply"}

# How many text lines the dialogue box and its wrap preview show. They were px pins (72 / 74), which held
# ~3.6 lines at 100% text and ~2.4 at 150% -- the mono rung grows with the dial and a pin does not.
DIALOGUE_LINES = 4
PREVIEW_LINES = 4


class _PickBox(QLineEdit):
    """The text box of a catalog row: knows the width below which its own placeholder is cut."""

    def floor_width(self) -> int:
        """The placeholder's width in the box's OWN font, measured when asked (so the text-size dial moves
        it), plus the box's chrome; capped at 18 characters so a long placeholder cannot demand a wide row."""
        fm = self.fontMetrics()
        x = fm.horizontalAdvance("x")
        chrome = max(0, self.sizeHint().width() - 17 * x)      # QLineEdit's hint is 17 x's + its chrome
        text = min(fm.horizontalAdvance(self.placeholderText() or "x" * 10), 18 * x)
        return max(self.minimumSizeHint().width(), text + chrome)


class _ExitWords(QAbstractListModel):
    """The words of a :class:`_WordBox`. Its list SHOWS what a word does; the box is given the word (Qt fills an
    editable combo from the EditRole of a row, and draws the list from the DisplayRole)."""

    def __init__(self, field, parent):
        super().__init__(parent)
        labels = field.choice_labels or {}
        self._rows = [(w, labels.get(w, w)) for w in field.choices]

    def rowCount(self, parent=QModelIndex()):              # noqa: N802 (Qt override)
        return 0 if parent.isValid() else len(self._rows)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if index.isValid() and role in (Qt.ItemDataRole.EditRole, Qt.ItemDataRole.DisplayRole):
            return self._rows[index.row()][role == Qt.ItemDataRole.DisplayRole]
        return None


class _WordBox(QComboBox):
    """A whole-number box that takes a word too (:attr:`forms.Field.choices` on an INT or OPTINT): the number is typed,
    a word is typed or picked from the list. It stands where a line edit would, and answers like one."""

    def __init__(self, field, current):
        super().__init__()
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)      # Enter must not add the typed id to the list
        self.setCompleter(None)
        self.setModel(_ExitWords(field, self))
        self.setCurrentIndex(-1)                                   # a new model selects its first row
        self.setEditText(current)

    def text(self) -> str:
        return self.currentText()

    def setText(self, text):                               # noqa: N802 (as QLineEdit has it)
        self.setEditText(text)

    def setPlaceholderText(self, text):                    # noqa: N802 (Qt override: the combo's own is for no row picked)
        self.lineEdit().setPlaceholderText(text)

    def placeholderText(self) -> str:                      # noqa: N802
        return self.lineEdit().placeholderText()

    def sizeHint(self):                                    # noqa: N802 (Qt override): the room a number box gives
        s, opt = super().sizeHint(), QStyleOptionComboBox()        # its number, not just that of the longest word,
        self.initStyleOption(opt)                                  # and the arrow beside it
        arrow = self.style().subControlRect(QStyle.ComplexControl.CC_ComboBox, opt,
                                            QStyle.SubControl.SC_ComboBoxArrow, self).width()
        return QSize(max(s.width(), self.lineEdit().sizeHint().width() + arrow), s.height())

    def floor_width(self) -> int:
        """The width below which a catalog row puts its button underneath (:class:`_PickRow`)."""
        return super().sizeHint().width()

    def showPopup(self):                                   # noqa: N802 (Qt override): as wide as what the words do
        v = self.view()
        v.setMinimumWidth(max(self.width(), v.sizeHintForColumn(0) + 28))
        super().showPopup()


class _PickRow(QWidget):
    """A catalog row: the text box with its Browse… button BESIDE it when the column has room for both,
    and UNDER it when it does not.

    A side-by-side QHBoxLayout let a narrow inspector squeeze the box to ~50px -- the Gateway form's flag
    box read "a f…" and the author could not tell what it wants. A width floor on the box fixed the words
    and broke the pane (at 150% the form outgrew its column: a horizontal scrollbar and clipped boxes,
    snapped), because the floor became the FORM's floor. So the floor only decides the ARRANGEMENT:
    ``minimumSizeHint`` stays the old row's (the form is no wider, and no narrower, than before), and
    ``heightForWidth`` asks for the second line only at the widths that need it. Geometry is placed by hand; a child's size change
    (the text-size dial) arrives as a LayoutRequest and re-places it."""

    def __init__(self, edit, button, parent=None):
        super().__init__(parent)
        self._e, self._b = edit, button
        edit.setParent(self)
        button.setParent(self)
        sp = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        sp.setHeightForWidth(True)
        self.setSizePolicy(sp)

    def _gap(self) -> int:
        return max(4, self.fontMetrics().height() // 3)

    def side_by_side(self, w=None) -> bool:
        """Whether a row ``w`` wide (default: its own width) holds the box at its floor AND the button."""
        w = self.width() if w is None else w
        return w >= self._e.floor_width() + self._gap() + self._b.sizeHint().width()

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        eh, bh = self._e.sizeHint().height(), self._b.sizeHint().height()
        return max(eh, bh) if self.side_by_side(w) else eh + self._gap() + bh

    def sizeHint(self):
        e, b = self._e.sizeHint(), self._b.sizeHint()
        return QSize(e.width() + self._gap() + b.width(), max(e.height(), b.height()))

    def minimumSizeHint(self):
        # EXACTLY the old side-by-side row's floor (box min + gap + button min), not the narrower stacked
        # one: the inspector opens at its form's minimum, so a lower floor here narrowed EVERY row of the
        # form (snapped: the whole value column lost ~25px and the placeholder was cut again, stacked).
        w = self._e.minimumSizeHint().width() + self._gap() + self._b.minimumSizeHint().width()
        return QSize(w, self.heightForWidth(w))

    def event(self, ev):
        if ev.type() == QEvent.Type.LayoutRequest:      # a child's hint moved (font, dial, polish)
            self.updateGeometry()
            self._place()
        return super().event(ev)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._place()

    def _place(self):
        w = self.width()
        eh, bh = self._e.sizeHint().height(), self._b.sizeHint().height()
        bw = min(w, self._b.sizeHint().width())
        if self.side_by_side(w):
            row = max(eh, bh)
            self._e.setGeometry(0, (row - eh) // 2, max(0, w - self._gap() - bw), eh)
            self._b.setGeometry(w - bw, (row - bh) // 2, bw, bh)
        else:
            self._e.setGeometry(0, 0, w, eh)
            self._b.setGeometry(0, eh + self._gap(), bw, bh)


class _LinesBox(QPlainTextEdit):
    """A text box exactly ``lines`` lines of its OWN font tall: a fixed height the text-size dial moves.

    Still FIXED (min == max): a box that grew with its text would reflow the form under the author, and
    the wrap panel below relies on a constant height (see the note in :func:`_wrap_preview_panel`). It is
    only no longer a constant -- N line spacings of the box's font, plus the document margin, plus the
    frame the sheet gives it (border + padding fold into ``frameWidth``) -- and it is re-derived whenever
    the font or the sheet changes: the dial re-renders the sheet, Qt re-polishes this box, and the box
    hears FontChange / StyleChange. The form is NOT rebuilt by a text-size change, so nothing else would.

    ``reserve_hbar`` (the NoWrap wrap preview) adds the horizontal scroll bar's height: that bar appears
    exactly when a line is too long for the FF9 window -- the moment the preview matters most -- and it
    took a whole line from the box (snap-caught: 3 whole lines under the warning at 100% and 150%)."""

    def __init__(self, lines, text="", *, reserve_hbar=False):
        super().__init__(text)
        self._lines = int(lines)
        self._reserve_hbar = bool(reserve_hbar)
        self._fit()

    def fit_height(self) -> int:
        fm = QFontMetricsF(self.font())
        vm = self.viewportMargins()
        body = self._lines * max(fm.lineSpacing(), fm.height()) + 2 * self.document().documentMargin()
        bar = self.horizontalScrollBar().sizeHint().height() if self._reserve_hbar else 0
        return math.ceil(body) + 2 * self.frameWidth() + vm.top() + vm.bottom() + bar

    def _fit(self):
        h = self.fit_height()
        if self.minimumHeight() != h or self.maximumHeight() != h:
            self.setFixedHeight(h)

    def set_lines(self, lines: int) -> None:
        """Hold ``lines`` lines from now on (a host whose box follows its text, see ``fit_lines``)."""
        if int(lines) != self._lines:
            self._lines = int(lines)
            self._fit()

    def changeEvent(self, ev):                         # noqa: N802 (Qt override)
        super().changeEvent(ev)
        # Both events, because they carry different changes: FontChange the dial's new rung, StyleChange a
        # new frame (the sheet's border + padding) -- the latter arrives the moment the box is laid into a
        # sheeted host, before any show, and on every sheet re-render. Measured: those two cover the first
        # polish too, so there is no separate Polish hook (a Polish-only re-fit never changed a height).
        if ev.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self._fit()


class _LineNote(QLabel):
    """One line of caption text at a FIXED height taken from its own font, plus 2px of headroom.

    The overflow note was ``setFixedHeight(18)``: one 12px caption line plus 2px at 100%. The caption rung
    grows with the dial (15px at 125%, 18px at 150%) and the pin did not, so at 125% and 150% the overflow
    WARNING -- the one line this panel exists to say -- was clipped (GUI audit). Same cure as
    :class:`_LinesBox`: fixed (min == max, so toggling warn/fits never reflows), derived, re-derived on
    FontChange."""

    HEADROOM = 2

    def __init__(self, text=""):
        super().__init__(text)
        self._fit()

    def fit_height(self) -> int:
        cm = self.contentsMargins()
        return math.ceil(QFontMetricsF(self.font()).height()) + self.HEADROOM + cm.top() + cm.bottom()

    def _fit(self):
        h = self.fit_height()
        if self.minimumHeight() != h or self.maximumHeight() != h:
            self.setFixedHeight(h)

    def changeEvent(self, ev):                         # noqa: N802 (Qt override)
        super().changeEvent(ev)
        if ev.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):   # as _LinesBox.changeEvent
            self._fit()


def _wrap_preview_panel(line_edit, get_text, wrap_width, *, fit_lines=None):
    """A read-only pane under a dialogue field: how the line breaks on the FF9 screen, live as you type.
    Reuses the exact build-time wrapper (:func:`..dialogue.wrap_preview`). ``wrap_width`` None = the field
    set ``[dialogue] wrap = false`` (author wraps by hand) -> show the text raw, no preview break.
    ``wrap_width`` may be a CALLABLE (re-read per refresh) for a long-lived panel whose field can
    change under it -- the Cutscene doc's step editor outlives any one field.

    ``fit_lines`` ``(lo, hi)``: the box is as tall as the lines it shows, within that range, instead of
    a constant PREVIEW_LINES -- for a host that is not a nested form (the Cutscene step editor, whose
    box stood five lines tall over a one-line sentence and pushed More options below the fold)."""
    panel = QWidget()
    panel.setStyleSheet(widgets.TRANSPARENT)       # on its caller's ground: a bare QWidget painted the page
    pv = QVBoxLayout(panel)                        # inside the Cutscene step editor's card
    pv.setContentsMargins(0, 4, 0, 0)
    pv.setSpacing(4)
    pv.addWidget(widgets.caption("On-screen preview — how it wraps in the FF9 window:"))
    box = _LinesBox(PREVIEW_LINES, reserve_hbar=True)   # PREVIEW_LINES whole, at any text size, bar or none
    box.setReadOnly(True)
    box.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)     # show the kit's OWN break points, not Qt's
    pv.addWidget(box)
    # The note is ALWAYS in the layout at a fixed height (it carries the warning OR a quiet "fits" line):
    # toggling visibility would change the panel height and, inside the nested form/scroll, clip the
    # fixed-height box on the way back. A constant-height panel can't reflow.
    note = _LineNote("")
    note.setProperty("role", "caption")            # muted by default; state='warn' colours the overflow line
    # The height is one caption line of the note's OWN font + 2px headroom, re-derived when the dial moves
    # (_LineNote). It was a hand-raised pin -- 16, then 18 when QUARTO P1 moved the caption rung 11 -> 12 --
    # and every pin was one rung from clipping: the dial's 125% and 150% rungs (15px, 18px) cut the overflow
    # warning in half. Fenced over 100/125/150 by tests/test_workspace_forms_b7.py.
    pv.addWidget(note)

    def refresh(*_):
        txt = get_text() or ""
        ww = wrap_width() if callable(wrap_width) else wrap_width
        shown = (_dlg.wrap_preview(txt, ww) if ww is not None else txt) or "(empty)"
        box.setPlainText(shown)
        if fit_lines:
            lo, hi = fit_lines
            box.set_lines(max(lo, min(hi, shown.count("\n") + 1)))
        over = _dlg.overflow(txt, ww) if (txt and ww is not None) else []
        if over:                                   # warn: set_state puts the alert mark before the words
            note.setText(f"{len(over)} line(s) may overflow the window — verify in-game.")
            widgets.set_state(note, "warn")
        elif txt:
            note.setText("✓ fits the window")
            widgets.set_state(note, "")
        else:                                      # an EMPTY note keeps no warn state: a mark with no
            note.setText("")                       # words beside it would say "warning" about nothing
            widgets.set_state(note, "")

    line_edit.textChanged.connect(refresh)
    refresh()
    panel.refresh = refresh                        # a host whose OTHER inputs shape the line (the
    panel.box = box                                # cutscene editor's speaker) re-runs it
    return panel


def _is_model_scoped(field) -> bool:
    """Does this field's picker need to know WHICH MODEL the block wears? (The animation kinds do; no
    other catalog does, which is why ``model_hint`` is passed only for these -- ``pick`` keeps its
    positional signature everywhere else.)"""
    return bool(field.catalog) and bool(
        forms.MODEL_SCOPED_CATALOGS & {k.strip() for k in field.catalog.split(",")})


def _model_hint(getters):
    """The block's model, resolved from the form's LIVE values through the same precedence the build
    spends (:func:`ff9mapkit.blockmodel.resolve_block_model`) -- so an animation picker can never scope
    itself to a different rig than the field ships.

    ``strict=False``: a half-typed model name must open the picker unscoped with a reason, not raise
    into a Browse click."""
    from ..blockmodel import resolve_block_model
    block = {}
    for key in ("model", "preset", "archetype", "prop"):
        g = getters.get(key)
        v = g() if g is not None else None
        if isinstance(v, str):
            v = v.strip()
        if v not in (None, "", False):
            block[key] = v
    kind = "prop" if "prop" in block else "npc"
    return resolve_block_model(block, kind=kind, strict=False)


ENUM_UNSET = "(not set)"            # an ENUM combo's blank row: the key is omitted from the file


def _enum_combo(field, current):
    """A fixed-choice field (:data:`forms.ENUM`): a NON-editable combo whose rows carry the exact word the
    file takes as item data, under a first row that omits the key. A hand-authored word outside the set
    gets a row of its own -- a combo that cannot show a value would save it away silently -- and the
    parser's notice says why it is refused."""
    combo = QComboBox()
    labels = getattr(field, "choice_labels", None) or {}
    # The rows may SHOW words ("Upper right (UPR)") -- the item DATA is still the bare word the file
    # takes, and the getter reads the data, never the text. The first row says what leaving the key
    # out does, where the spec knows ("Default: Upper right (UPR)").
    combo.addItem(getattr(field, "blank_label", None) or ENUM_UNSET, "")
    for c in field.choices or ():
        combo.addItem(labels.get(c, c), c)
    if current and combo.findData(current) < 0:
        combo.addItem(current, current)
    combo.setCurrentIndex(max(0, combo.findData(current)))
    return combo


def facing_words(raw, frame=None) -> str:
    """A facing box's text in words: the WORLD direction, then where that is ON SCREEN in this field
    (``"south-west · down-left on screen"``). The second half needs the field's camera
    (:class:`screenframe.ScreenFrame`); without one it is left out, never guessed. Blank, or a value
    the parser refuses, is ``""`` -- the notice under the field does the refusing."""
    try:
        face = forms.parse_facing(raw)
    except ValueError:
        return ""
    if face is None:
        return ""
    words = screenframe.world_word(screenframe.facing_bearing(face))
    on_screen = frame.facing_word(face) if frame is not None else None
    if on_screen:
        words += f" · {on_screen} on screen"
        if frame.cameras > 1:                       # a row may stand under another camera's view
            words += f" (camera 1 of {frame.cameras})"
    return words


def _facing_row(field, current, palette, frame):
    """A FACING field: ``(row layout, line edit, dial, words label)``. The box is the value (and the
    keyboard's way in); the dial reads it and writes it; the words say what the number means here."""
    le = QLineEdit(current)
    le.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)     # "192" is not a sentence
    dial = facingdial.FacingDial(palette, _TEXT_SCALE)
    dial.set_frame(frame)
    words = widgets.caption("")
    words.setObjectName("facingWords")

    def sync(*_):
        try:
            face = forms.parse_facing(le.text())
        except ValueError:
            face = None
        dial.set_face(face)
        said = facing_words(le.text(), frame)
        words.setText(said)
        words.setAccessibleName(said or "Facing not set")

    le.textChanged.connect(sync)
    dial.picked.connect(lambda v: le.setText(str(int(v))))
    sync()
    row = QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(style.space("space_3"))
    row.addWidget(le, 0, Qt.AlignmentFlag.AlignTop)
    row.addWidget(dial, 0, Qt.AlignmentFlag.AlignTop)
    row.addWidget(words, 1, Qt.AlignmentFlag.AlignVCenter)
    return row, le, dial, words


# The whole-number kinds. A box for "4003" or "192" does not need the width of a sentence, and a row of
# equally wide boxes says nothing about what goes in them: these stay at a line edit's own size hint
# (about 17 characters of the current font, so the text-size dial moves them) instead of growing.
_SHORT_KINDS = frozenset({forms.INT, forms.OPTINT})


def _section_heading(text, *, rule=True):
    """The heading that opens a SECTION of a form (:attr:`forms.Field.group`): a hairline, then the
    words. It spans both columns, so it reads as a break in the page rather than as one more label.

    ``rule=False`` for a heading that is the form's FIRST row: the page's own title rule sits directly
    above it, and two hairlines a few pixels apart read as a mistake."""
    host = QWidget()
    v = QVBoxLayout(host)
    v.setContentsMargins(0, style.space("space_2") if rule else 0, 0, 0)
    v.setSpacing(style.space("space_2"))
    if rule:
        line = QFrame(host)
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFixedHeight(1)
        v.addWidget(line)
    lab = widgets.role_label(text, "formhead", parent=host)
    v.addWidget(lab)
    host.setProperty("formSection", text)               # what a test (or the snap harness) reads
    return host


def _changed_signal(widget):
    """The 'value changed' signal of a form widget (QLineEdit/QPlainTextEdit textChanged, QComboBox
    currentTextChanged, QCheckBox toggled), or None."""
    for attr in ("textChanged", "currentTextChanged", "toggled"):
        sig = getattr(widget, attr, None)
        if sig is not None:
            return sig
    return None


def _ask_open_file(parent, title, start, name_filter) -> str:
    """The file dialog a form's file Browse opens; ``""`` on cancel. One module-level seam, so a test can
    answer it (QFileDialog's static call runs its own event loop in C++)."""
    fn, _ = QFileDialog.getOpenFileName(parent, title, start, name_filter)
    return fn


def build_form(spec, values: dict, palette: dict, pick=None, wrap_width=DEFAULT_WRAP_WIDTH, on_change=None,
               *, short_numbers=False, screen=None, base_dir=None, project_root=None):
    """Return ``(widget, getters)`` for ``spec`` + flat ``values`` (from ``forms.entity_to_values``).

    ``getters`` maps each field key to a 0-arg callable returning the widget's current value. ``pick``
    (optional) is ``pick(catalog: str, current: str) -> str | None``; when given, catalog-backed fields
    get a "Browse…" button that calls it and writes the chosen name back into the widget. Dialogue-bearing
    fields (:data:`DIALOGUE_KEYS`) get a live FF9-window wrap preview at ``wrap_width`` (None = wrapping off
    for this field -> show the line raw). ``on_change`` (optional) is called on ANY edit (for dirty
    tracking); each field is ALSO validated live -- a bad value turns its hint red with the parse error.
    ``short_numbers`` keeps a whole-number box at its own size instead of the row's width (see
    :data:`_SHORT_KINDS`); the field editor's page asks for it, the other hosts of this renderer (the
    battle and cutscene panels) keep the look they were reviewed with. ``screen`` (optional) is the
    field's :class:`screenframe.ScreenFrame` (``screenframe.field_frame`` -- one for the whole field):
    a FACING field turns its compass to it and says where the facing points on screen. None = no
    camera to read; north is then up. ``base_dir`` (optional) is the folder of the field.toml the form
    edits -- what the build resolves a file field against: a file Browse opens there and writes a path
    relative to it (:func:`forms.file_ref`). None = no file yet; the path is kept as picked.
    ``project_root`` (optional) is the folder of the open CAMPAIGN the field belongs to: a file under it
    but outside the field's own folder (a song the members share) is written relative too, ``../`` and
    all, instead of as an absolute path. None = the field's own folder is the whole project."""
    w = QWidget()
    # widgets.FormLayout, not a bare QFormLayout: these rows carry wrapped hints, and a bare one can
    # arrange them for the wrong width -- an error notice on one field crushed the tallest OTHER row
    # (the dialogue preview). The why is on the class.
    lay = widgets.FormLayout(w)
    lay.setLabelAlignment(Qt.AlignRight | Qt.AlignTop)
    lay.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
    lay.setHorizontalSpacing(14)
    lay.setVerticalSpacing(12)                         # 4pt-grid rhythm: field -> field
    getters = {}
    hints = {}                                         # field key -> its HINT (the help; constant, teaches)
    notes = {}                                         # field key -> its NOTICE (the live error; reports)
    #                                                    Two dicts because they are two jobs -- see DICTION
    #                                                    at the call site below. One label used to be both,
    #                                                    and the error ate the help.
    editable = []                                      # (key, widget) for wiring change -> validate + on_change
    # Guided mode: expert fields go into an 'Advanced options' drawer (a second form layout) instead of inline.
    adv_lay = None
    adv_box = None
    if _GUIDED and any(_is_advanced(f) for f in spec):
        adv_box = widgets.disclosure("Advanced options")
        _adv_inner = QWidget()
        adv_lay = widgets.FormLayout(_adv_inner)
        adv_lay.setLabelAlignment(Qt.AlignRight | Qt.AlignTop)
        adv_lay.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        adv_lay.setHorizontalSpacing(14)
        adv_lay.setVerticalSpacing(12)
        adv_box.content_layout.addWidget(_adv_inner)

    def browse(field, getter, setter):
        # an id-bearing field (e.g. the encounter battle scene) wants the picked entry's id, not its name.
        # The picker searches for the part of the box it can find (an item box "Potion, 5" -> Potion) and
        # its answer replaces only that part (Ether -> "Ether, 5"): forms.pick_query / forms.merge_pick
        query = forms.pick_query(field.kind, getter(), field.choices)
        if _is_model_scoped(field):
            # An ANIMATION picker is meaningless without the rig: "which clips can this block play" is a
            # question about the model the block WEARS, and that is a precedence (archetype/preset ->
            # explicit model=), not a field. Resolve it off the form's OWN live values through the same
            # helper the build spends, and pass it ONLY here -- every other `pick` call site keeps the
            # positional (catalog, current, want_id) signature.
            val = pick(field.catalog, query, want_id=forms.wants_id(field),
                       model_hint=_model_hint(getters))
        else:
            val = pick(field.catalog, query, want_id=forms.wants_id(field))
        if val:
            setter(forms.merge_pick(field.kind, getter(), val))

    def browse_file(field, getter, setter):
        # a file-backed field (Field.file = the dialog's name filter, e.g. the [music] custom track). It
        # opens beside the toml (never the process's working folder) and writes the path the way the
        # build reads it: relative to the toml when the file is in the project -- the toml's folder, or
        # the open campaign's (forms.file_ref)
        fn = _ask_open_file(w, f"Pick {field.label}", forms.file_dialog_start(getter(), base_dir), field.file)
        if fn:
            setter(forms.file_ref(fn, base_dir, project_root))

    pending_group = None                               # a section heading waiting for its first row
    for f in spec:
        if getattr(f, "group", None):
            pending_group = f.group
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(4)                                # 4pt-grid rhythm: field -> its hint
        setter = None
        own_row = None                                 # a kind that lays out its own row (FACING)
        if f.kind == forms.BOOL:
            cb = QCheckBox()
            cb.setChecked(bool(values.get(f.key, f.default)))
            widget, getters[f.key] = cb, cb.isChecked
        elif f.kind == forms.PRESET:
            combo = QComboBox()
            combo.setEditable(True)
            combo.addItems(list(forms.PRESETS))
            combo.setCurrentText(str(values.get(f.key, "") or ""))
            widget, getters[f.key], setter = combo, combo.currentText, combo.setCurrentText
        elif f.kind == forms.ENUM:
            widget = _enum_combo(f, str(values.get(f.key, "") or ""))
            getters[f.key] = lambda c=widget: c.currentData() or ""
        elif f.kind == forms.FACING:
            own_row, widget, _dial, _words = _facing_row(f, str(values.get(f.key, "") or ""), palette, screen)
            getters[f.key], setter = widget.text, widget.setText
        elif f.key in DIALOGUE_KEYS:
            # MULTI-LINE: dialogue carries explicit line breaks (Enter = a real \n, which is FF9's native
            # in-window line break; type [PAGE] for a new window). QLineEdit collapses newlines -> use a
            # plain text box. toPlainText returns real \n, preserved through build_entity/TOML/.mes. We ALSO
            # accept a typed literal "\n" (two chars, a common habit) and normalize it to a real newline, so
            # the preview, the saved .toml and the .mes all agree -- the getter does that normalization.
            # DIALOGUE_LINES lines of its own font, like the old Dialogue Editor -- at every text size (it
            # was a 72px pin: ~3.6 lines at 100%, ~2.4 at 150%)
            te = _LinesBox(DIALOGUE_LINES, str(values.get(f.key, "") or ""))
            te.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
            te.setTabChangesFocus(True)            # Tab -> next field (Enter is the line break, not Tab)
            te.setToolTip("Line break: press Enter, or type \\n.   New window: type [PAGE].")
            widget, setter = te, te.setPlainText
            getters[f.key] = lambda box=te: box.toPlainText().replace("\\n", "\n")
        else:
            current = str(values.get(f.key, "") or "")
            le = (_WordBox(f, current) if f.choices else
                  (_PickBox if f.catalog and pick is not None else QLineEdit)(current))
            _ph = forms.placeholder_for(f)          # never promises a name the field's parser would refuse
            if _ph:
                le.setPlaceholderText(_ph)
            widget, getters[f.key], setter = le, le.text, le.setText
        if own_row is not None:
            v.addLayout(own_row)
        elif f.catalog and pick is not None and setter is not None:
            b = QPushButton("Browse…")
            # every Browse in a form reads "Browse…" -- name them per FIELD or a screen reader (and the
            # snap harness) hears the same button five times over.
            b.setAccessibleName(f"Browse {f.label}")
            b.clicked.connect(lambda _=False, ff=f, g=getters[f.key], st=setter: browse(ff, g, st))
            if isinstance(widget, (_PickBox, _WordBox)):
                v.addWidget(_PickRow(widget, b))       # Browse drops under the box when the column is narrow
            else:                                      # (a combo: the box has no placeholder to protect)
                row = QHBoxLayout()
                row.setContentsMargins(0, 0, 0, 0)
                row.addWidget(widget, 1)
                row.addWidget(b)
                v.addLayout(row)
        elif getattr(f, "file", None) and setter is not None:
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.addWidget(widget, 1)
            b = QPushButton("Browse…")
            b.setAccessibleName(f"Browse {f.label}")
            b.clicked.connect(lambda _=False, ff=f, g=getters[f.key], st=setter: browse_file(ff, g, st))
            row.addWidget(b)
            v.addLayout(row)
        elif short_numbers and f.kind in _SHORT_KINDS and isinstance(widget, (QLineEdit, _WordBox)):
            # AlignLeft is what keeps it short: an aligned widget is given its size hint, not the cell.
            # (A cap in px would have centred it in the cell, and would not hear the text-size dial.)
            v.addWidget(widget, 0, Qt.AlignmentFlag.AlignLeft)
        else:
            v.addWidget(widget)
        if f.kind == forms.SCENARIOREF and isinstance(widget, QLineEdit):
            # "Requires beat: 100" named no beat: the number is the story counter, and the name is what
            # an author knows the story by. Said under the box, live as it is typed (beside it, at 150%
            # the name took the box down to 76 px and was cut itself: measured).
            named = widgets.caption("")
            v.addWidget(named)                     # (parented before it is shown: the phantom law)
            widget.beat_name = named               # (the box's own: a test and the snap read it there)

            def _name_beat(text, lab=named):
                said = forms.beat_words(text)
                lab.setText(said)
                lab.setVisible(bool(said))
            widget.textChanged.connect(_name_beat)
            _name_beat(widget.text())
        # DICTION: TWO labels, because they are two different things and one of them was eating the other.
        # The HINT teaches ("a unique number for your field (use >= 4000)") and is always on screen. The
        # NOTICE reports ("expected a whole number, got 'abc'") and only appears when it has something to
        # say. They used to be ONE label: validate() overwrote the help with the error and only restored it
        # once the value parsed -- so the sentence telling you what a valid value LOOKS like vanished at
        # exactly the moment you were failing to type one. Proven live, not inferred.
        hint = widgets.caption(f.help or "")
        v.addWidget(hint)                               # PARENT it BEFORE setVisible: setVisible(True) on a
        hint.setVisible(bool(f.help))                   # parentless widget flashes a top-level window (Windows)
        hints[f.key] = hint
        note = widgets.notice("")                       # the body rung -- an error is never smaller than
        v.addWidget(note)                               # the field it is about (see style.py's notice rule)
        note.setVisible(False)
        notes[f.key] = note
        editable.append((f.key, widget))
        if f.key in DIALOGUE_KEYS and hasattr(widget, "textChanged"):
            pv = _wrap_preview_panel(widget, getters[f.key], wrap_width)
            for pbox in pv.findChildren(QPlainTextEdit):
                pbox.setAccessibleName(f"{f.label} — in-game wrap preview")
            v.addWidget(pv)
        label = widgets.role_label(f.label + ":", "label")   # weight-500 field label (the type ramp)
        # the row is added as (label, container), so nothing tied the label to the INPUT: name the
        # input after its label, and make the label its buddy (no form input had a name, C38)
        widget.setAccessibleName(f.label)
        label.setBuddy(widget)
        term = f.concept or _KIND_CONCEPT.get(f.kind)         # a jargon field -> a "?" concept badge (Phase 5)
        badge = _concept_badge(term, palette) if term else None
        target = adv_lay if (adv_lay is not None and _is_advanced(f)) else lay   # Guided: expert -> Advanced drawer
        # A section's heading goes in with its first row ON THE PAGE. It waits past a field the Guided
        # mode has tucked into the drawer (the drawer is its own section), and a group whose every field
        # is tucked never prints: a heading over nothing is worse than no heading.
        if pending_group and target is lay:
            lay.addRow(_section_heading(pending_group, rule=lay.rowCount() > 0))
            pending_group = None
        if badge is not None:
            btn, card_html = badge
            widget.setWhatsThis(card_html)                    # Shift-F1 on the field too, not just the badge
            lw = QWidget()
            lh = QHBoxLayout(lw)
            lh.setContentsMargins(0, 0, 0, 0)
            lh.setSpacing(5)
            lh.addWidget(label)
            lh.addWidget(btn)
            lh.addStretch(1)
            target.addRow(lw, box)
        else:
            target.addRow(label, box)
    if adv_box is not None:
        lay.addRow(adv_box)                                   # the Advanced drawer spans, below the plain fields
    # The keys the Guided drawer holds, and which of them were bad at the last check (see validate).
    drawer_keys = {f.key for f in spec if adv_lay is not None and _is_advanced(f)}
    drawer_bad = set()

    def validate():
        """Live per-field check: a value that fails its parser raises a NOTICE under the field; the help
        stays put either way. Returns the count of invalid fields.

        THE HINT IS NEVER TOUCHED HERE, and that is the fix. This used to `h.setText(f"⚠ {e}")` -- one
        label doing two jobs, so the error DESTROYED the teaching and only gave it back once the value
        parsed. The help said "use >= 4000"; type "abc" and it vanished, which is the only moment it was
        load-bearing. Now the help is a constant and the notice is the variable.

        A blank REQUIRED whole number (``forms.INT``) is a notice too: Save refuses it (``build_entity``),
        so a form that showed nothing under the empty box let the author find out only at Save (GUI audit).

        A notice inside the collapsed Guided "Advanced options" drawer is a notice nobody sees, and Save
        then refused for a reason that was not on screen. So a field in the drawer that turns bad OPENS the
        drawer -- once, when it turns bad: an author who closes it again over a known error is not fought
        on every keystroke elsewhere. And the drawer's HEADER counts what is wrong inside ("Advanced options
        (1 problem)", in the error ink) for as long as it is wrong, open or shut, so shutting it over the
        error cannot make the error invisible again.
        """
        bad = 0
        bad_keys = set()
        for f in spec:
            if f.kind == forms.BOOL:
                continue
            n = notes[f.key]
            try:
                v = forms._parse_field(f.kind, getters[f.key](), f.choices)
                if v is None and f.kind == forms.INT:  # INT is the REQUIRED whole number (OPTINT may be blank)
                    raise ValueError(f"{forms.number_or(f.choices)} is required here")
            except ValueError as e:
                n.setText(str(e))                       # a notice: its error state wears the mark
                n.setProperty("state", "error")         # -> the notice[state=error] rule, at the body rung
                widgets.repolish(n)
                n.setVisible(True)
                bad += 1
                bad_keys.add(f.key)
                continue
            n.setText("")
            n.setVisible(False)                         # a notice with nothing to report says nothing
        now_bad = bad_keys & drawer_keys
        if now_bad - drawer_bad and not adv_box.toggle_button.isChecked():
            adv_box.toggle_button.setChecked(True)      # a NEW error in the drawer: show it
        if adv_box is not None and now_bad != drawer_bad:
            k = len(now_bad)                            # ...and keep saying so on its header (see above)
            adv_box.set_note(f"{k} problem{'' if k == 1 else 's'}" if k else "", "error")
        drawer_bad.clear()
        drawer_bad.update(now_bad)
        return bad

    def on_field_change():
        validate()
        if on_change:
            on_change()
    for _key, widget in editable:
        sig = _changed_signal(widget)
        if sig is not None:
            sig.connect(on_field_change)
    validate()                                          # seed the initial state (loaded values are valid)
    w.validate = validate                               # expose for tests / an external re-check
    return w, getters


def read(getters: dict) -> dict:
    """Collect the current ``{key: value}`` from a getters dict (call each getter)."""
    return {k: g() for k, g in getters.items()}


class CatalogPicker(QDialog):
    """A modal Info-Hub catalog picker: search + a result list, returning the chosen entry NAME. Reuses
    the same ``infohub.browse`` spine as the tkinter editor's picker (archetype/creature/item/flag/...)."""

    def __init__(self, parent, kinds, initial, plan, palette, *, browse=False, limit=300, want_id=False,
                 sps_context=None, entries=None, model_thumbs=None, field_thumbs=None, battle_cards=None):
        super().__init__(parent)
        self.setWindowTitle("Browse the catalog" if browse else "Pick from the catalog")
        self.kinds = kinds
        self.plan = plan
        self.pal = palette
        self.model_thumbs = model_thumbs           # the shared preview services -> each enables a card view
        self.field_thumbs = field_thumbs
        self.battle_cards = battle_cards               # the battle card service -> the scene card view
        self.sps_context = sps_context                 # the open field's carried effects (for the 'sps' kind)
        self.browse = browse                           # browse mode: "Use this" copies the name + stays open
        self.limit = limit
        self.want_id = want_id                         # a numeric field (e.g. encounter scene) wants the id back
        # A PRE-SCOPED entry list: when given, the picker filters THESE locally (by the same name/model/
        # summary substring the spine uses) instead of calling infohub.browse -- so a caller can open the
        # picker over a computed SUBSET (e.g. Import's suggested test rooms) without a new catalog kind.
        self._fixed_entries = list(entries) if entries is not None else None
        self.result = None
        self._entries = []
        self._error = None                             # why the catalog could not be read, or None
        self._described = None                         # the row the info line + preview describe, or None
        lay = QVBoxLayout(self)
        self.q = QLineEdit(initial or "")
        self.q.setPlaceholderText("Search…")
        self.q.textChanged.connect(self._refresh)
        self.q.returnPressed.connect(self._ok)
        self.q.installEventFilter(self)                # Up/Down in the search box move the list (eventFilter)
        lay.addWidget(self.q)
        self.lst = QListWidget()
        self.lst.itemDoubleClicked.connect(lambda _i: self._ok())
        self.lst.currentRowChanged.connect(self._describe)
        # The top match is made current QUIETLY (see _refresh), so moving to it fires nothing: a click on
        # it, Tab into the list, or Up from the search box while it is current must describe it too --
        # else the top entry's summary and its SPS/model preview were reachable only by moving off and back.
        self.lst.itemClicked.connect(lambda _i: self._describe_current())
        self.lst.installEventFilter(self)              # FocusIn -> _describe_current (eventFilter)
        lay.addWidget(self.lst, 1)
        self.info = QLabel("")
        self.info.setWordWrap(True)
        self.info.setStyleSheet(f"color:{palette['muted']};")
        lay.addWidget(self.info)
        self.preview = QLabel()                        # a thumbnail for kinds that render one (SPS effects/templates)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setFixedHeight(0)                 # collapsed until an entry has a preview
        lay.addWidget(self.preview)
        bar = QHBoxLayout()
        use = QPushButton("Copy name" if browse else "Use this")
        use.setObjectName("accent")
        use.clicked.connect(self._ok)
        cancel = QPushButton("Close" if browse else "Cancel")
        cancel.clicked.connect(self.reject)
        bar.addWidget(use)
        bar.addWidget(cancel)
        # the MODEL / REALFIELD kinds are visual searches: offer the card grid when the matching preview
        # service is on hand (a GEO name is only a valid answer for 'model'; a field id for 'realfield')
        self.cards_btn = None
        if model_thumbs is not None and kinds and "model" in kinds:
            self.cards_btn = QPushButton("Card view…")
            self.cards_btn.setToolTip("Browse the models as big thumbnail cards instead of text rows.")
            self.cards_btn.clicked.connect(self._open_cards)
            bar.addWidget(self.cards_btn)
        elif field_thumbs is not None and kinds and "realfield" in kinds:
            self.cards_btn = QPushButton("Card view…")
            self.cards_btn.setToolTip("Browse the real fields as background-art cards, divided by region.")
            self.cards_btn.clicked.connect(self._open_field_cards)
            bar.addWidget(self.cards_btn)
        elif battle_cards is not None and kinds and {"encounter", "scene"} & set(kinds):
            self.cards_btn = QPushButton("Card view…")
            self.cards_btn.setToolTip("Browse the battle scenes as cards -- each one's background with its "
                                      "enemies -- grouped by where it is fought.")
            self.cards_btn.clicked.connect(self._open_scene_cards)
            bar.addWidget(self.cards_btn)
        bar.addStretch(1)
        lay.addLayout(bar)
        if browse:                                     # Copy name copies + keeps browsing; nothing else signals that
            lay.addWidget(widgets.caption("Copy name keeps this open — close when you're done."))
        self._refresh()
        # lines= carries the height when the initial search matched nothing (an empty list has no rows
        # to measure); list_rows rules when it did.
        widgets.fit_dialog(self, ch=88, list_rows=12, lines=22)
        self.q.setFocus()

    # The keys the search box hands to the list: the list is where the choice is made, and the box is where
    # the focus sits, so without this the only way from typing to a row was the mouse or Tab-then-arrow.
    _LIST_KEYS = (Qt.Key.Key_Up, Qt.Key.Key_Down, Qt.Key.Key_PageUp, Qt.Key.Key_PageDown)

    def eventFilter(self, obj, ev):                    # noqa: N802 (Qt override)
        lst = getattr(self, "lst", None)               # the search box is filtered before the list exists
        if lst is not None:
            if (obj is self.q and ev.type() == QEvent.Type.KeyPress and ev.key() in self._LIST_KEYS
                    and lst.count()):
                QApplication.sendEvent(lst, QKeyEvent(ev.type(), ev.key(), ev.modifiers(), ev.text()))
                self._describe_current()               # Up on the top row moves nothing, yet was asked for
                return True
            if obj is lst and ev.type() == QEvent.Type.FocusIn:
                self._describe_current()
        return super().eventFilter(obj, ev)

    def _describe_current(self):
        """Describe the current row unless it already is (an SPS preview is a render: never twice)."""
        row = self.lst.currentRow()
        if row != self._described:
            self._describe(row)

    def _refresh(self):
        self._error = None
        self._described = None
        if self._fixed_entries is not None:            # a pre-scoped subset: filter it locally, no infohub call
            q = (self.q.text() or "").strip().lower()
            self._entries = [e for e in self._fixed_entries
                             if not q or q in e.name.lower()
                             or (e.model and q in e.model.lower()) or q in e.summary.lower()]
        else:
            try:
                self._entries = infohub.browse(self.q.text(), kinds=self.kinds, limit=self.limit,
                                               campaign_context=self.plan, sps_context=self.sps_context)
            except Exception as e:                     # noqa: BLE001 -- a catalog needing data we lack
                # SAY WHY. An empty list under "0 matches" read as "nothing is called that" when the truth
                # was "this catalog could not be read at all" (no install, a missing file) -- GUI audit.
                self._entries = []
                self._error = infohub.failure_reason(e)  # one plain line (see _unreadable)
        self.lst.clear()
        # a single-kind picker repeats no [kind] chip -- every row is the same kind and the info line
        # already names it; the width goes to the NAME instead (the realfield rows were clipping)
        single = self.kinds is not None and len(self.kinds) == 1
        for e in self._entries:
            if e.kind == "realfield" and e.ident is not None:
                row = f"{e.name}    ·  {e.ident}"     # twin names ('Interior' ×4) are told apart by the
            else:                                     # id -- the very value this pick fills in
                row = e.name
            self.lst.addItem(row if single else f"{row}    [{_kind_one(e.kind)}]")
        # THE TOP MATCH IS HIGHLIGHTED, so Enter picks it. With no current row, Enter in the search box did
        # nothing at all whenever more than one entry matched (GUI audit) -- the common case. Signals held:
        # describing the row would replace the count on the info line and, for an SPS effect, RENDER a
        # preview on every keystroke. The description and preview come when the author moves to a row.
        self.preview.clear()
        self.preview.setFixedHeight(0)
        if self._entries:
            was = self.lst.blockSignals(True)
            try:
                self.lst.setCurrentRow(0)
            finally:
                self.lst.blockSignals(was)
        n = len(self._entries)
        where = f" in {', '.join(_kind_many(k) for k in self.kinds)}" if self.kinds else ""
        why = self._unreadable()
        if why and not n:                              # nothing listed BECAUSE a catalog could not be read
            self.info.setText(f"{why[0].upper()}{why[1:]}. Nothing can be listed.")
            return
        capped = self.limit is not None and n >= self.limit
        note = " (capped — type to narrow)" if capped else ""
        tail = f" — {why}." if why else ""            # some kinds listed, another could not be read
        self.info.setText(f"{n} match{'' if n == 1 else 'es'}{where}{note}{tail}")

    def _unreadable(self) -> str:
        """Why a catalog this picker lists could not be read ("could not read the song catalog: ..."), or "".

        Two ways: ``infohub.browse`` RAISED (``_error``), or -- the common one -- an install-gated kind came
        back EMPTY, because ``browse`` never raises for those (the song table with no install is ``[]``) and
        records the reason instead (``infohub.unreadable_reason``). Either way "0 matches" was the wrong
        answer: it reads as "nothing is called that" when nothing could be listed at all (GUI audit)."""
        if self._error is not None:
            what = f"the {' / '.join(self.kinds)} catalog" if self.kinds else "the catalog"
            return f"could not read {what}: {self._error.rstrip('.')}"
        if self._fixed_entries is not None:            # a caller's own list: no catalog was read
            return ""
        parts = []
        for k in self.kinds or ():
            r = infohub.unreadable_reason(k)
            if r:
                parts.append(f"could not read the {k} catalog: {r.rstrip('.')}")
        return "; ".join(parts)

    def _describe(self, row):
        if not (0 <= row < len(self._entries)):
            return
        self._described = row
        e = self._entries[row]
        self.info.setText(f"{e.name}  [{e.kind}]  —  {e.summary}")
        png = None
        if e.kind in ("sps", "sps_template"):          # render a thumbnail for an effect / template
            try:
                png = infohub.detail(e, sps_context=self.sps_context).preview_png
            except Exception:                          # noqa: BLE001 -- preview is best-effort
                png = None
        elif e.kind in ("model", "archetype", "creature", "prop"):
            # model-backed entries: CACHE READS ONLY (the Models tab / model-preview fill the cache;
            # rendering here would block the GUI thread on a p0data load)
            try:
                from ..models.thumbcache import cached_png
                from .. import catalog as _catmod
                m = _catmod.model(e.ident) if e.ident is not None else (
                    _catmod.model(e.model) if e.model else None)
                png = cached_png(m.id) if m else None
            except Exception:                          # noqa: BLE001 -- preview is best-effort
                png = None
        if png:
            pm = QPixmap(png)
            if not pm.isNull():
                self.preview.setFixedHeight(140)
                self.preview.setPixmap(pm.scaledToHeight(132, Qt.TransformationMode.SmoothTransformation))
                return
        self.preview.clear()
        self.preview.setFixedHeight(0)

    def _ok(self):
        row = self.lst.currentRow()
        if row < 0 and len(self._entries) == 1:
            row = 0
        if not (0 <= row < len(self._entries)):
            return
        e = self._entries[row]
        if self.browse:                                # Info Hub browse: copy the name, keep browsing
            QApplication.clipboard().setText(e.name)
            self.info.setText(f"Copied “{e.name}” [{e.kind}] to the clipboard.")
            return
        # a numeric field (want_id) takes the entry's id (e.g. a battle scene #67 -> "67"); else its name
        self.result = str(e.ident) if self.want_id and e.ident is not None else e.name
        self.accept()

    def _open_cards(self):
        """The card-grid model picker over the same query; its pick answers THIS dialog (name, or the
        id for a numeric field), through the same browse/copy behaviour as a row pick."""
        from .modelcards import ModelCardPicker
        cards = ModelCardPicker(self, self.pal, self.model_thumbs, initial=self.q.text().strip())
        picked = widgets.exec_and_free(cards, lambda: cards.result, always=True)   # result: None on a cancel
        if not picked:
            return
        if self.browse:
            QApplication.clipboard().setText(picked)
            self.info.setText(f"Copied “{picked}” [model] to the clipboard.")
            return
        if self.want_id:
            from .. import catalog as _catmod
            m = _catmod.model(picked)
            if m is None:
                return
            self.result = str(m.id)
        else:
            self.result = picked
        self.accept()

    def _open_scene_cards(self):
        """The battle-scene card picker (:mod:`.battlecards`), opened on the box's scene -- an id (67) or a
        ``BSC_`` name; its pick answers THIS dialog: the encounter id for a numeric field, else the ``BSC_`` name
        the scene catalog's rows carry (copied, in browse mode)."""
        from ..battle import cardart
        from .battlecards import BattleCardPicker
        q = self.q.text().strip()
        if q.isdigit():
            q = next((n for n in cardart.forkable_scene_names() if cardart.scene_id(n) == int(q)), q)
        elif q.upper().startswith("BSC_"):
            q = q[4:]
        cards = BattleCardPicker(self, self.pal, self.battle_cards, kind="scene", initial=q)
        picked = widgets.exec_and_free(cards, lambda: cards.result, always=True)   # result: None on a cancel
        if not picked:
            return
        name = f"BSC_{picked}"
        if self.browse:
            QApplication.clipboard().setText(name)
            self.info.setText(f"Copied “{name}” [scene] to the clipboard.")
            return
        sid = cardart.scene_id(picked)
        if self.want_id and sid is None:
            return
        self.result = str(sid) if self.want_id else name
        self.accept()

    def _open_field_cards(self):
        """The region-divided field card picker; its pick (a field id) answers THIS dialog."""
        from .fieldcards import FieldCardPicker
        cards = FieldCardPicker(self, self.pal, self.field_thumbs, initial=self.q.text().strip())
        picked = widgets.exec_and_free(cards, lambda: cards.result, always=True)   # result: None on a cancel
        if not picked:
            return
        self.result = picked                       # already the id string -- what a realfield pick returns
        self.accept()


def pick_catalog(parent, catalog, initial, plan, palette, *, want_id=False, sps_context=None,
                 model_thumbs=None, battle_cards=None):
    """Open :class:`CatalogPicker` for a comma-separated ``catalog`` string; return the chosen NAME (or the
    entry's numeric id as a string when ``want_id`` -- for an id-bearing field like an encounter's battle
    scene; :func:`forms.wants_id` owns that choice), or None. The shell passes this (curried with its
    window/plan/palette) as ``build_form``'s ``pick``.
    ``sps_context`` (the open field's carried effects) makes the ``sps`` kind browse THIS field's effects;
    ``model_thumbs`` (the shared preview service) unlocks the model card view; ``battle_cards`` (the battle
    card service) the battle-scene card view of the encounter / scene kinds."""
    kinds = [k.strip() for k in catalog.split(",")] if catalog else None
    dlg = CatalogPicker(parent, kinds, initial, plan, palette, want_id=want_id, sps_context=sps_context,
                        model_thumbs=model_thumbs, battle_cards=battle_cards)
    # FREED once it answers (D1): parented to the window, every form Browse… left one more picker -- its
    # catalog, its list and any card service it holds -- alive for the session. ``result`` is None on a cancel.
    return widgets.exec_and_free(dlg, lambda: dlg.result, always=True)


def beat_entries() -> list:
    """The story beats a scene can be gated on or move the story to: one entry per milestone of the
    game's story counter (``flags.SCENARIO_MILESTONES``), named ``"2500 · Ice Cavern"`` so a search
    finds it by number or by area and twin areas (two "Evil Forest" beats) are told apart."""
    from .. import flags as _flags
    return [infohub.Entry("beat", f"{v} · {beat}", None, f"the story counter at {v}: {beat}", v)
            for v, beat in sorted(_flags.SCENARIO_MILESTONES.items())]


def pick_beat(parent, initial, palette):
    """Pick a story beat; return its NUMBER as a string, or None. The number, never the area name:
    a name resolves to the LOWEST beat of that area, so the second "Evil Forest" beat picked by
    name would write the first."""
    dlg = CatalogPicker(parent, ["story beats"], initial, None, palette, want_id=True,
                        entries=beat_entries())
    dlg.setWindowTitle("Pick a story beat")
    return widgets.exec_and_free(dlg, lambda: dlg.result, always=True)


# friendly section names for the Info Hub library sidebar (one per catalog 'kind').
_KIND_LABEL = {
    "field": "Campaign fields", "flag": "Campaign flags", "sps": "SPS effects",
    "sps_template": "SPS templates",
    "archetype": "Archetypes", "creature": "Creatures", "composite": "Composites",
    "prop": "Props", "model": "Models", "item": "Items", "scene": "Battle scenes",
    "encounter": "Encounters", "song": "Songs", "storyflag": "Story flags",
    # "Behavior stamps", not "Behavior archetypes": the snap showed the longer label as the
    # sidebar's first-ever clipped row (wider than any label the TAILOR block was proven on),
    # and "stamps" teaches the affordance -- these are stamped by the Behavior tab, not placed
    "behavior": "Behavior stamps",
}
# A picker's words for a catalog kind: the count line names the kinds it searched ("300 matches in FF9 fields"),
# a mixed list's row chip names one ("[battle scene]"). The keys are infohub's own; a kind not listed reads as
# its key with the underscores spaced. (The Info Hub sidebar keeps _KIND_LABEL's capitalised section names.)
_KIND_MANY = {
    "realfield": "FF9 fields", "field": "campaign fields", "flag": "flags", "storyflag": "story flags",
    "sps": "SPS effects", "sps_template": "SPS templates", "scene": "battle scenes", "anim": "animations",
    "animset": "animation sets", "beat": "story beats", "behavior": "behavior stamps",
}
_KIND_ONE = {
    "realfield": "FF9 field", "field": "campaign field", "storyflag": "story flag", "sps": "SPS effect",
    "sps_template": "SPS template", "scene": "battle scene", "anim": "animation", "animset": "animation set",
    "beat": "story beat", "behavior": "behavior stamp",
}


def _kind_many(kind) -> str:
    """A catalog kind in the plural, as a picker's count line says it."""
    return _KIND_MANY.get(kind) or (_KIND_LABEL[kind].lower() if kind in _KIND_LABEL
                                    else str(kind).replace("_", " "))


def _kind_one(kind) -> str:
    """One entry's kind, as a mixed picker's row chip says it."""
    return _KIND_ONE.get(kind) or str(kind).replace("_", " ")


# sidebar order: the open project's OWN content first (fields/flags/SPS effects), then the static catalogs,
# then the picker-only kinds (NOT in infohub.KINDS): install-backed Encounters (warm rich / cold baked)
# and the Behavior archetype cards (derived from the Behavior tab's own stamp tables).
_LIBRARY_ORDER = ("field", "flag", "sps") + infohub.KINDS + ("encounter", "behavior")


def _esc(s) -> str:
    return html.escape(str(s))


# one-line glossary per catalog kind -- the Info Hub Help button (so 'archetype' etc. is self-explanatory).
_HUB_HELP = {
    "archetype": "named, NPC-ready character types (the playable cast + NPC types). Place with "
                 "<code>[[npc]] archetype = \"name\"</code> — the model + its animations/movement resolve for you.",
    "creature": "<code>GEO_MON</code> monster field objects (also placed as an NPC, by name).",
    "composite": "multi-part set pieces — several models posed together as one object.",
    "prop": "single static set-dressing (chests, signs, barrels). Place with <code>[[prop]] prop = \"name\"</code>.",
    "model": "the raw GEO models by their engine name — the lowest level, with no animations attached.",
    "item": "item / equipment names (+ stats read from your install).",
    "scene": "battle encounter scenes, by id.",
    "encounter": "the battle scenes read from your install — labeled with their real monsters + the "
                 "place they're fought (search by a monster OR a place name). Build the index once (~10 s) "
                 "for the rich labels; until then every scene shows its baked <code>BSC_</code> name, and "
                 "afterwards the list focuses on the scenes actually fought in a real field.",
    "song": "the game's music tracks, by song id (from your install's manifest) — pick one in the Music "
            "form, or mint your own via <code>[music] file</code>. Appears after the first song browse.",
    "storyflag": "FF9's built-in story state — named engine values, story beats, and the flag ranges the game "
                 "reserves.",
    "field": "the fields in the open campaign (this section shows only while a campaign is open).",
    "flag": "the named story flags in the open campaign.",
    "sps": "the particle effects (fire/smoke/magic) a native fork carries in its <code>sps/</code> sidecar — "
           "decode + preview them, and copy a <code>[[sps_edit]]</code> re-skin block.",
    "behavior": "the Behavior tab's ready-made behaviors for an NPC (patrol, wander, chase…) — stamp one from "
                "that tab.",
    "sps_template": "ready-made particle effects (fire/smoke/sparkle/…) — preview one, "
                    "then add it to a field as an <code>[[sps]]</code> block (or pick it in the Effects form).",
}


def _hub_tip(kind) -> str:
    """A section's glossary line as a sidebar tooltip: plain text, first letter capitalised."""
    t = html.unescape(re.sub(r"<[^>]+>", "", _HUB_HELP[kind]))
    return t[:1].upper() + t[1:]


def _hub_help_html() -> str:
    """The Info Hub help text: a one-line intro, the per-section glossary (static catalogs first, the
    campaign-only sections last), and how Copy name / Copy snippet are used."""
    order = list(infohub.KINDS) + ["encounter", "behavior", "field", "flag", "sps"]
    rows = "".join(f'<p style="margin:4px 0;"><b>{_KIND_LABEL.get(k, k)}</b> — {_HUB_HELP[k]}</p>'
                   for k in order if k in _HUB_HELP)
    return (
        "<div style=\"font-family:'Segoe UI';\">"
        f'<div style="font-size:{_px("type_head")}px;"><b>Info Hub — the catalog</b></div>'
        "<p>Everything you can place in a field or reference by <b>name</b>, grouped into sections. Pick a "
        "section on the left, search within it, and select an entry to see its details on the right.</p>"
        f'<p style="font-size:{_px("type_body")}px;"><b>Sections</b></p>' + rows +
        f'<p style="font-size:{_px("type_body")}px;"><b>Using an entry</b></p>'
        "<p><b>Copy name</b> — paste into a form's catalog field (an NPC's <code>archetype</code>, a prop's "
        "<code>prop</code>, …).</p>"
        "<p><b>Copy snippet</b> — paste a ready-to-edit <code>field.toml</code> block straight into a field.</p>"
        "</div>")


# the `battle.locate` module ref, lazily imported + memoized on first use -- install-dependent (a field
# census + a p0data2/mainData scan on a cold cache, ~6s+), so it must NEVER import at this module's own
# import time (that would tax every Workspace launch, scene detail or not). `_scene_usage` below is the
# `infohub.detail(scene_usage_fn=...)` hook wired at the ONE call site that renders a scene's detail pane
# (CatalogLibrary._describe) -- CatalogPicker's preview never reaches kind='scene' (it only ever calls
# detail() for 'sps'/'sps_template'), so it needs no hook.
_locate_mod = None


def _scene_usage(scene_id):
    """``infohub.detail``'s ``scene_usage_fn`` hook: battle-census facts + 'where does this fight happen'
    for one scene id, decoded from the user's own install via :mod:`battle.locate`. WARM ONLY -- it consults
    ``locate.cached_map()`` and returns ``None`` the moment the map is cold, so opening a scene/encounter
    detail NEVER pays the ~9s census on the GUI thread (the Info Hub's 'Build battle index' button is the
    one place that build runs, off-thread; once it warms ``locate._MEMO`` every scene lights up rich). Also
    returns ``None`` on ANY failure (no install, no UnityPy, a stale/mid-write cache) so a missing/broken
    install degrades the detail pane to the bare kind/id facts, never breaks it."""
    global _locate_mod
    try:
        if _locate_mod is None:
            from ..battle import locate as _locate_mod_
            _locate_mod = _locate_mod_
        loc = _locate_mod
        if loc.cached_map() is None:                        # WARM ONLY: never trigger a ~9s cold build on the
            return None                                     # GUI thread -- cold degrades to the bare kind/id
        #                                                     facts (the Info Hub's Build button owns the build)
        sid = int(scene_id)
        enemies = [n for n in (loc.monster_names(sid) or []) if n]
        places, locations = [], []
        for g in loc.scene_places(sid):
            arc_name = g["arc_name"] or "an unmapped field"
            kind = "/".join(g["kinds"])
            fids = g["fields"]
            fdesc = f"field {fids[0]}" if len(fids) == 1 else f"fields {', '.join(str(f) for f in fids)}"
            places.append(f"{arc_name} ({fdesc}, {kind})")
            locations.extend((fid, arc_name) for fid in fids)
        return {
            "classification": loc.classify(sid),
            "enemies": enemies,
            "attacks": [a for a in (loc.attack_names(sid) or []) if a],
            "places": places,
            "locations": sorted(set(locations)),
        }
    except Exception:                                       # noqa: BLE001 -- best-effort enrichment only
        return None


# THE APP'S MONO FAMILY, for rich text: the stack the sheet gives every code surface (style.py's
# QPlainTextEdit/QTextEdit rule). A QSS family cannot reach inside an HTML document, so the Info Hub
# snippet names it itself -- tests/test_workspace_forms_b7.py holds the two equal, so they cannot drift.
_MONO_CSS = "'Cascadia Code', 'Consolas', monospace"


def _snippet_pad() -> int:
    """The snippet cell's padding in px: 8 at 100% text, growing with the dial like the text it frames."""
    return round(8 * _TEXT_SCALE / 100)


# How far the snippet cell's fill must sit from the detail pane's surface: a raw channel distance, the metric
# and the 20/255 floor editor.theme._selection_token calibrated by render for a tint on a mid surface.
SNIPPET_FILL_FLOOR = 20


def _channel_distance(a: str, b: str) -> int:
    return max(abs(int(a[i:i + 2], 16) - int(b[i:i + 2], 16)) for i in (1, 3, 5))


def _snippet_fill(pal) -> str:
    """The snippet cell's fill: the detail pane's surface, tinted toward its own ink until the box SHOWS.

    It was ``surface_btn``, which is the surface itself in the light theme (both ``#f4f5f7``) and 7/255 off
    it in dark: the padded cell had no visible box, only indented text (GUI audit). A tint toward the ink is
    a sunken box in a light theme and a raised one in a dark theme, and it stays legible -- the pane's
    ``text`` keeps >= 4.5:1 on it in all 8 palettes (fenced in tests/test_workspace_forms_b7.py)."""
    t, fill = 0.04, _mix(pal["surface"], pal["text"], 0.04)
    while _channel_distance(fill, pal["surface"]) < SNIPPET_FILL_FLOOR and t < 0.40:
        t += 0.01
        fill = _mix(pal["surface"], pal["text"], t)
    return fill


def _prose_sheet(pal, pad) -> str:
    """The widget sheet of a PROSE QTextEdit -- the Info Hub's detail pane and its help glossary: Segoe at
    the body rung on the surface, instead of the app sheet's monospace console well.

    It carries its OWN ``:focus`` rule because a widget's sheet out-ranks every inherited rule regardless of
    specificity, so the app sheet's ``QTextEdit:focus`` ring never reached these two -- a keyboard user who
    tabbed into the detail pane got no sign of it (GUI audit). ``pal`` must be derived (``focus`` is a
    derived token; CatalogLibrary derives at the door)."""
    return (f"QTextEdit {{ font-family:'Segoe UI'; font-size:{_px('type_body')}px; background:{pal['surface']}; "
            f"color:{pal['text']}; border:1px solid {pal['border']}; border-radius:8px; padding:{pad}px; }}"
            f"QTextEdit:focus {{ border-color:{pal['focus']}; }}")


class _RowsFitTheList(QStyledItemDelegate):
    """Rows exactly as wide as the list, never wider -- the Sounds tab's cure (``soundsdoc._RowsFitTheList``),
    for the same reason: a QListView gives a row its own size hint when that is wider than the viewport, so
    a long row is laid out past the edge, an h-bar appears, and the name is CLIPPED there, never elided. A
    width hint of 1 makes every row the viewport's width, so the list's elide mode applies."""

    def sizeHint(self, option, index):             # noqa: N802 (Qt override)
        hint = super().sizeHint(option, index)
        hint.setWidth(1)
        return hint


def _fit_saved_split(saved, space, cat_w, m_min, d_min):
    """``saved`` (``[sidebar, list, detail]`` px from another session -- maybe another window or text size;
    :func:`prefs.infohub_split`) re-fitted to ``space``: the sidebar at its saved share but never past its
    own ask ``cat_w``; the list and the detail in their saved RATIO of what is left, each held to its floor
    (``m_min``, ``d_min``) -- the detail's floor first, since the list scrolls and elides and prose in a
    sliver does neither -- and when the list is STILL under its floor, the SIDEBAR yields first, the same
    law :meth:`CatalogLibrary._allocate_panes` keeps for an unsaved split.

    Only the SIDEBAR may stay collapsed: a 0 there is a choice (its own divider dragged shut). The list and
    the detail cannot be collapsed (``setCollapsible(.., False)``), so a 0 for either -- an older save, or a
    hand-edited prefs file -- is not a preference, and is floored like any other narrow width: the list and
    search box ARE the Info Hub, and a hub that reopened without them, every session, never healed (GUI
    audit). None when there is nothing usable. Pure arithmetic, so it is fenced headless."""
    if not saved or space <= 0:
        return None
    side_s, lst_s, det_s = saved
    if lst_s + det_s <= 0:
        return None
    side = min(round(side_s * space / (side_s + lst_s + det_s)), cat_w)
    rest = max(space - side, 0)
    lst = max(round(rest * lst_s / (lst_s + det_s)), min(m_min, rest))
    det = rest - lst
    if det < d_min:
        det = min(d_min, rest)
        lst = rest - det
    if lst < m_min and side > 0:                       # still short: the sidebar gives before the list does
        take = min(m_min - lst, side)
        side, lst = side - take, lst + take
    return [side, lst, det]


class CatalogLibrary(QDialog):
    """The Info Hub as a SECTIONED LIBRARY (replacing the all-in-one browse list). Three columns: a category
    sidebar with per-kind counts, a per-section searchable result list, and a rich DETAIL pane built from
    ``infohub.detail`` -- facts, animations, the movement set, composite parts, model aliases, and a ready
    ``field.toml`` snippet -- the data the flat browser computed and then threw away. Browse-only: 'Copy
    name' / 'Copy snippet' put text on the clipboard; nothing is returned (the in-form picker stays
    :class:`CatalogPicker`)."""

    # Emitted from the battle-index worker thread with None (ok) or an Exception, so the ~9s cold census
    # (locate.build_map) NEVER runs on the GUI thread; handled by _on_index_ready. See _build_index. The one
    # place a cold build runs -- once it warms locate._MEMO, every warm-only read site (scene detail, the
    # encounter section, the scene picker, battledoc) lights up rich for the rest of the session.
    _index_ready = Signal(object)

    def __init__(self, parent, plan, palette, sps_context=None):
        super().__init__(parent)
        self.setWindowTitle("Info Hub — catalog library")
        self.plan = plan
        # DERIVE AT THE DOOR. The shell hands us its RAW palette (`CatalogLibrary(self, self.plan,
        # self.pal, ...)`), so a derived key -- `help_fg`, below -- is simply not in it and would raise.
        # derive() is idempotent and documented safe on a base OR an already-derived dict, so one call
        # here makes every token reachable and nothing downstream has to know which kind it holds. This is
        # the alternative to the `pal.get("derived_key", pal["raw_key"])` idiom, whose fallback fires 100%
        # of the time and quietly renders the wrong tier forever.
        palette = derive(dict(palette))
        self.pal = palette
        self.sps_context = sps_context                     # {label: sps_dir} of the open project's carried effects
        self._entries = []
        self._kind = None                                  # the selected section's kind (None = All)
        self._cat_kinds = []                               # sidebar row -> kind (or None for 'All')

        # The panes sit in a splitter and the ACTIONS sit in one bar under all three. The bar used to be
        # the detail column's own last row, so the detail pane could never be narrower than five buttons
        # (~407px at 100%, ~482 at 150%) and the result list got what was left -- ~213px at 100%, ~167 at
        # 150%, where names hard-clipped mid-word (GUI audit). The actions are about the selected entry,
        # not about the detail text, so the bar spans the browser and the list gets the room.
        root = QVBoxLayout(self)
        split = QSplitter(Qt.Horizontal)
        root.addWidget(split, 1)

        self.cats = QListWidget()                          # col 1: category sidebar (kinds + counts)
        self.cats.currentRowChanged.connect(self._on_category)   # (width capped in the TAILOR block below)
        split.addWidget(self.cats)

        mid = QWidget()                                    # col 2: search + result list
        mv = QVBoxLayout(mid)
        mv.setContentsMargins(0, 0, 0, 0)
        self.q = QLineEdit()
        self.q.setPlaceholderText("Search…")
        self.q.textChanged.connect(self._refresh_list)
        mv.addWidget(self.q)
        self.lst = QListWidget()
        self.lst.setAccessibleName("Catalog entries")
        # A long name ELIDES in the middle (its start and its [kind] chip both stay), inside a row exactly
        # as wide as the list -- see _RowsFitTheList. It hard-clipped at the edge behind an h-bar before.
        self.lst.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.lst.setItemDelegate(_RowsFitTheList(self.lst))
        self.lst.currentRowChanged.connect(self._describe)
        self.lst.itemDoubleClicked.connect(lambda _i: self._copy_name())
        mv.addWidget(self.lst, 1)
        self.count = QLabel("")
        self.count.setStyleSheet(f"color:{palette['muted']};")
        self.count.setWordWrap(True)
        mv.addWidget(self.count)
        # The ONE async cold-build front door (Encounters section only). Add to LAYOUT before setVisible.
        self._index_busy = False
        self._index_ready.connect(self._on_index_ready)
        self.build_btn = QPushButton("Build battle index")
        self.build_btn.setToolTip("Read where each battle scene is fought + its real monster/attack names "
                                  "from your FF9 install (~10 s, once per session — everything then shows "
                                  "the rich labels).")
        self.build_btn.clicked.connect(self._build_index)
        mv.addWidget(self.build_btn)
        self.build_btn.setVisible(False)                   # shown only on the Encounters section
        split.addWidget(mid)

        right = QWidget()                                  # col 3: the rich detail pane
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        self.detail = QTextEdit()
        self.detail.setReadOnly(True)
        self.detail.setAccessibleName("Entry details")
        # the app's global QSS renders QTextEdit as a monospace CONSOLE; the detail pane is PROSE -> give it a
        # readable proportional font on the normal surface (the snippet sets its own mono family, _render).
        self.detail.setStyleSheet(_prose_sheet(palette, 8))
        rv.addWidget(self.detail, 1)
        bar = QHBoxLayout()
        cn = QPushButton("Copy name")
        cn.setObjectName("accent")
        cn.clicked.connect(self._copy_name)
        cs = QPushButton("Copy snippet")
        cs.setToolTip("Copy a ready-to-paste field.toml block for this entry")
        cs.clicked.connect(self._copy_snippet)
        self.blender_btn = QPushButton("Export for Blender…")
        self.blender_btn.setToolTip("Write this model as a .glb (mesh + rig + textures + its standard "
                                    "animations) — Blender opens it via File ▸ Import ▸ glTF 2.0. Edit it, "
                                    "then bring it back on the Models tab (Import model / Mint from model).")
        self.blender_btn.clicked.connect(self._export_gltf)
        self.blender_btn.setEnabled(False)
        helpb = QPushButton("?")
        helpb.setToolTip("What's in the Info Hub? (glossary + how to use it)")
        # A circular violet badge -- it pops out from the neutral Copy/Close buttons (a distinct 'info'
        # hue). Styled ENTIRELY by the sheet's #libraryHelp rule -- the same cure _concept_badge already
        # took: this was a setFixedSize(30, 30) + a widget stylesheet that set fill and font but NOT
        # padding, so the ancestor sheet's SCALED button padding kept applying inside a frozen box, and
        # at 150% the padding alone consumed all 30px -- the "?" rendered as an empty circle (measured
        # ink px: 14 at 100 -> 0 at 150). The box is keyed to style.badge_box(scale, HELP_HALF), so one
        # sheet re-render moves the box and the glyph together and the radius stays exactly half.
        helpb.setObjectName("libraryHelp")
        helpb.clicked.connect(self._show_help)
        close = QPushButton("Close")
        close.clicked.connect(self.reject)
        bar.addWidget(cn)
        bar.addWidget(cs)
        bar.addWidget(self.blender_btn)
        bar.addStretch(1)
        bar.addWidget(helpb)
        bar.addWidget(close)
        root.addLayout(bar)                                # under ALL the panes (see the root layout above)
        # ENTER = Copy name. A QDialog makes its first autoDefault button the default, and that was
        # Build battle index (first in the focus chain): Enter in the search box or the list started
        # the ~10 s census. Name the default outright, and no other button may claim it on focus.
        for b in (self.build_btn, cs, self.blender_btn, helpb, close):
            b.setAutoDefault(False)
        cn.setDefault(True)
        self.copy_name_btn = cn
        split.addWidget(right)
        # The list (with its search box) and the detail pane cannot be dragged SHUT: an over-drag of their
        # divider collapsed the list to 0 -- the whole point of the hub -- and, the split being kept, every
        # later Info Hub opened without it (GUI audit). They stop at their own minimum instead. The sidebar
        # may still be shut by dragging its own divider: that 0 is a choice, and it is kept.
        split.setCollapsible(1, False)
        split.setCollapsible(2, False)
        # A divider the author DRAGS is a preference, kept across sessions (prefs.infohub_split). Only a drag
        # is: the first-show allocation is computed, and saving it would turn a squeeze into a preference.
        self._dragged = None
        split.splitterMoved.connect(lambda *_a: setattr(self, "_dragged", self._split.sizes()))

        self._build_categories()
        self.cats.setCurrentRow(0)                         # land on 'All'
        self.q.setFocus()

        # TAILOR (widgets.fit_dialog's law, applied to a 3-pane browser): resize(900, 580) +
        # setMaximumWidth(200) + setSizes([190, 320, 390]) were one font at one scale -- px constants
        # the CALIBRE dial cannot reach (round 8's last deliberate skip). The same composition is now
        # DERIVED from the dialog's own polished body font (the QSS base rule puts $type_body on every
        # QWidget, so a dialog parented into the Workspace hears the dial), clamped to the screen.
        # fit_dialog itself stays un-called on purpose: its ch-width becomes a MINIMUM, which would pin
        # a freely-resizable browser open, and its per-list fitting fights the splitter that owns these
        # panes. 140ch x 30 lines reproduce the shipped 900x580 at 100% on the native font; the sidebar
        # asks for its own LONGEST ROW (fit_dialog's list rule -- the first cut's 21%-ratio pane clipped
        # 'Battle scenes (68)' in the snap), capped at ~34ch so a runaway label can't eat the browser.
        # Runs AFTER _build_categories so the sidebar content it measures exists. The PANE SPLIT is NOT
        # set here -- see showEvent: a splitter that has never been laid out lies about its width.
        self.ensurePolished()
        fm = QFontMetricsF(self.font())
        screen = self.screen() or QApplication.primaryScreen()
        avail = screen.availableGeometry() if screen is not None else None
        w = round(fm.averageCharWidth() * 140)
        h = round(fm.height() * 30)
        if avail is not None:
            w, h = min(w, int(avail.width() * 0.92)), min(h, int(avail.height() * 0.85))
        self.resize(w, h)
        self._split = split
        self._panes_set = False                            # the split is allocated once, at first show
        self.cats.setMaximumWidth(self._sidebar_ask())

    def _sidebar_ask(self):
        """The sidebar's derived width: its own longest row + the chrome its viewport pays -- frameWidth
        (which folds the well's QSS border AND padding in: measured 5px = 1 border + 4 padding) doubled,
        plus fit_dialog's unconditional v-scrollbar allowance -- ch-capped at ~34 so a runaway label can
        never eat the browser."""
        fm = QFontMetricsF(self.font())
        frame = 2 * self.cats.frameWidth()
        return min(self.cats.sizeHintForColumn(0) + frame + self.cats.verticalScrollBar().sizeHint().width() + 8,
                   round(fm.averageCharWidth() * 34))

    # The list's share of the space beside the sidebar, and the detail pane's readable floor in characters
    # of the dialog's own font (prose under ~30ch reads as a column of single words).
    LIST_SHARE = 0.55
    DETAIL_MIN_CH = 30

    def _pane_floors(self):
        """``(list floor, detail floor)`` in px: each pane's own minimum, the detail held to a readable
        :data:`DETAIL_MIN_CH` of the dialog's font."""
        fm = QFontMetricsF(self.font())
        m_min = self._split.widget(1).minimumSizeHint().width()
        d_min = max(self._split.widget(2).minimumSizeHint().width(), round(fm.averageCharWidth() * self.DETAIL_MIN_CH))
        return m_min, d_min

    def _allocate_panes(self):
        """Give the sidebar its ask, the LIST :data:`LIST_SHARE` of the rest (never under its floor), the
        detail pane the true remainder (never under ITS floor) -- summing EXACTLY to the pane space, never
        over it. QSplitter settles an oversubscribed request with a proportional shave of EVERY pane
        (measured: the old ctor-time request summed to the DIALOG's width, margins the panes never get --
        the sidebar got shaved 186 -> 156 and opened with an h-scrollbar on its own category list). On a
        screen too small to hold the sidebar's ask plus the other panes' floors, the SIDEBAR yields (it
        scrolls -- round 13's sanctioned door).

        THE LIST IS FAVOURED. This gave the DETAIL max(55%, its floor), and its floor was the five-button
        action bar, so the list -- the thing you scan -- got ~213px at 100% and ~167 at 150% (GUI audit).
        The bar now spans the dialog, the floors are the panes' own, and the split is the author's when
        they have dragged one (:func:`prefs.infohub_split`, re-fitted by :func:`_fit_saved_split`)."""
        cat_w = self._sidebar_ask()
        self.cats.setMaximumWidth(cat_w)
        space = self._split.width() - 2 * self._split.handleWidth()
        m_min, d_min = self._pane_floors()
        sizes = _fit_saved_split(prefs.infohub_split(), space, cat_w, m_min, d_min)
        if sizes is None:
            side = max(min(cat_w, space - d_min - m_min), 0)
            rest = space - side
            lst = min(max(round(rest * self.LIST_SHARE), m_min), max(rest - d_min, 0))
            sizes = [side, lst, rest - lst]
        self._split.setSizes(sizes)

    def showEvent(self, ev):
        # THE PANES ARE ALLOCATED HERE, NOT IN __init__: at construction the splitter has never been
        # laid out (measured: 640px inside an 899px dialog), so any request is settled against the
        # WRONG width. Once only: a re-shown dialog keeps whatever the user dragged (round 7's law --
        # a divider the user moved is a preference).
        super().showEvent(ev)
        if not self._panes_set:
            self._panes_set = True
            self._allocate_panes()

    def done(self, r):
        """Close, keeping the split the author DRAGGED (if they did) for the next Info Hub."""
        if self._dragged is not None:
            prefs.set_infohub_split(self._dragged)
        super().done(r)

    def _build_categories(self):
        """One browse over the cached catalogs -> per-kind counts -> the sidebar sections (only non-empty
        kinds; the campaign's own field/flag sections appear only when a campaign is open)."""
        try:
            allent = infohub.browse("", kinds=None, limit=None, campaign_context=self.plan,
                                    sps_context=self.sps_context)
        except Exception:                                  # noqa: BLE001 -- a catalog needing data we lack
            allent = []
        counts = collections.Counter(e.kind for e in allent)
        # Encounters is picker-only (NOT in KINDS), so the browse above never counts it -- add its count from
        # the build-free encounter_entries() (warm rich / cold baked; never triggers the census at dialog-open).
        try:
            counts["encounter"] = len(infohub.encounter_entries())
        except Exception:                                  # noqa: BLE001 -- no install -> the section just hides
            pass
        try:                                               # the archetype cards -- install-free, table-derived
            counts["behavior"] = len(infohub.behavior_entries())
        except Exception:                                  # noqa: BLE001 -- an import break just hides the section
            pass
        self._cat_kinds = [None]
        self.cats.addItem(f"All  ({len(allent)})")
        for k in _LIBRARY_ORDER:
            if counts.get(k):
                self.cats.addItem(f"{_KIND_LABEL.get(k, k)}  ({counts[k]})")
                if k in _HUB_HELP:             # the "?" glossary line, where the section is picked too
                    self.cats.item(self.cats.count() - 1).setToolTip(_hub_tip(k))
                self._cat_kinds.append(k)

    def _on_category(self, row):
        if 0 <= row < len(self._cat_kinds):
            self._kind = self._cat_kinds[row]
            where = "all sections" if self._kind is None else _KIND_LABEL.get(self._kind, self._kind).lower()
            self.q.setPlaceholderText(f"Search {where}…")
            self._sync_build_btn()
            self._refresh_list()

    def _sync_build_btn(self):
        """Show the Build button only on the Encounters section, its label reflecting whether the battle
        index is already warm (build-free: cached_map never builds). A build ANOTHER Info Hub started and
        that is still running (the author closed it mid-build and opened a new one) is joined, not offered
        again: the button shows it running and this hub refreshes when it lands."""
        show = self._kind == "encounter"
        self.build_btn.setVisible(show)
        if show and not self._index_busy:
            try:
                from ..battle import locate as loc
                if loc.build_in_flight():
                    self._build_index()                    # waits on the running build -- never a second one
                    return
                warm = loc.cached_map() is not None
            except Exception:                              # noqa: BLE001 -- no install -> offer the build
                warm = False
            self.build_btn.setText("Rebuild battle index" if warm else "Build battle index")

    def _refresh_list(self):
        kinds = None if self._kind is None else [self._kind]
        try:
            self._entries = infohub.browse(self.q.text(), kinds=kinds, limit=None, campaign_context=self.plan,
                                           sps_context=self.sps_context)
        except Exception:                                  # noqa: BLE001
            self._entries = []
        self.lst.clear()
        for e in self._entries:
            self.lst.addItem(f"{e.name}    [{e.kind}]" if self._kind is None else e.name)
            self.lst.item(self.lst.count() - 1).setToolTip(e.name)   # the whole name, when the row elides it
        sect = "all sections" if self._kind is None else _KIND_LABEL.get(self._kind, self._kind)
        self.count.setText(f"{len(self._entries)} in {sect}")
        if self._entries:
            self.lst.setCurrentRow(0)
        else:
            self.detail.setHtml("")

    def _current(self):
        r = self.lst.currentRow()
        return self._entries[r] if 0 <= r < len(self._entries) else None

    @staticmethod
    def _model_token(e):
        """The GEO model behind an entry (for the Blender export), or None: a raw model entry IS one;
        archetypes/creatures/props carry theirs in ``e.model``."""
        if e is None:
            return None
        return e.name if e.kind == "model" else e.model

    def _describe(self, _row=0):
        e = self._current()
        if hasattr(self, "blender_btn"):
            self.blender_btn.setEnabled(self._model_token(e) is not None)
        if e is None:
            self.detail.setHtml("")
            return
        try:
            d = infohub.detail(e, campaign_context=self.plan, sps_context=self.sps_context,
                               scene_usage_fn=_scene_usage)
        except Exception:                                  # noqa: BLE001 -- degrade to the one-line summary
            self.detail.setHtml(f"<b>{_esc(e.name)}</b> [{_esc(e.kind)}]<br>{_esc(e.summary)}")
            return
        self.detail.setHtml(self._render(d))

    def _export_gltf(self):
        """Export the selected model as a Blender-editable .glb, IN-PROCESS (a couple of seconds behind a
        wait cursor — the library is modal, so streaming to the shell's Output would be invisible). The
        success box carries the model's appearance caveats (hair-swap / story-evolved forms)."""
        token = self._model_token(self._current())
        if token is None:
            return
        out, _ = QFileDialog.getSaveFileName(self, "Export for Blender", f"{token}.glb",
                                             "glTF binary (*.glb)")
        if not out:
            return
        from PySide6.QtGui import QCursor
        QApplication.setOverrideCursor(QCursor(Qt.CursorShape.WaitCursor))
        try:
            from ..models import gltf as _gltf
            info = _gltf.export_gltf(token, out)
        except Exception as e:                             # noqa: BLE001  (no install / no UnityPy / bad token)
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, "Export failed", f"{e}\n\n(The model export needs your FF9 install "
                                                       "+ UnityPy — check Settings ▸ Setup & health.)")
            return
        QApplication.restoreOverrideCursor()
        notes = []
        try:
            from ..models.appearance import appearance_notes
            notes = appearance_notes(token, minted=False)
        except Exception:                                  # noqa: BLE001
            pass
        extra = ("\n\nHeads-up:\n" + "\n".join(f"• {n}" for n in notes)) if notes else ""
        QMessageBox.information(
            self, "Exported for Blender",
            f"Wrote {out}\n\nBlender: File ▸ Import ▸ glTF 2.0. When you're done editing, export a .glb "
            f"and bring it back via Import ▸ Custom models ▸ Import edited .glb.{extra}")

    def _render(self, d) -> str:
        muted = self.pal["muted"]
        h = [f'<div style="font-size:{_px("type_head")}px;"><b>{_esc(d.name)}</b> '
             f'<span style="color:{muted};">[{_esc(d.kind)}]</span></div>']
        if getattr(d, "preview_png", None):
            # the preview LEADS -- a model page's animation list can run hundreds of entries, and an
            # image below the fold reads as no image at all
            from pathlib import Path
            h.append(f'<p style="margin-top:6px;">'
                     f'<img src="file:///{Path(d.preview_png).as_posix()}" width="200"></p>')
        if d.facts:
            h.append('<table cellspacing="0" cellpadding="2" style="margin-top:6px;">')
            for label, val in d.facts:
                h.append(f'<tr><td style="color:{muted};vertical-align:top;">{_esc(label)}</td>'
                         f'<td>&nbsp;&nbsp;{_esc(val)}</td></tr>')
            h.append('</table>')
        if d.movement:
            mv = ", ".join(f"{k} #{v}" for k, v in d.movement.items())
            h.append(f'<p><b>Movement</b><br><span style="color:{muted};">{_esc(mv)}</span></p>')
        if d.anims:
            an = ", ".join(f"{a} #{i}" for a, i in d.anims)
            h.append(f'<p><b>Animations ({len(d.anims)})</b><br>'
                     f'<span style="color:{muted};">{_esc(an)}</span></p>')
        if d.parts:
            pr = "<br>".join(f"{_esc(nm)} (pose {_esc(p)}) @ ({_esc(dx)}, {_esc(dz)})"
                             for nm, p, dx, dz in d.parts)
            h.append(f'<p><b>Parts</b><br><span style="color:{muted};">{pr}</span></p>')
        if d.aliases:
            h.append(f'<p><b>Also on this model</b><br>'
                     f'<span style="color:{muted};">{_esc(", ".join(d.aliases))}</span></p>')
        if d.locations:
            loc = ", ".join(f"{nm} ({fid})" for fid, nm in d.locations[:24])
            h.append(f'<p><b>Appears in</b><br><span style="color:{muted};">{_esc(loc)}</span></p>')
        if d.snippet:
            # The snippet is code, so it wears the APP's mono family (_MONO_CSS) -- a bare <pre> is Qt's
            # fixed-pitch default, Courier New -- inside a padded TABLE CELL: Qt's rich text ignores
            # padding on a <pre>, so the old padding:6px never reached the screen and the code sat flush
            # against its own fill (GUI audit). A cell's padding and bgcolor are what it does honour. The
            # fill is _snippet_fill (a box in every palette) and the ink is named, so the two are a pair.
            h.append(f'<p style="margin-top:8px;"><b>Use it</b></p>'
                     f'<table width="100%" cellspacing="0" cellpadding="{_snippet_pad()}" '
                     f'bgcolor="{_snippet_fill(self.pal)}"><tr><td>'
                     f'<pre style="font-family:{_MONO_CSS}; color:{self.pal["text"]}; white-space:pre-wrap; '
                     f'margin:0;">{_esc(d.snippet)}</pre></td></tr></table>')
        return "".join(h)

    def _copy_name(self):
        e = self._current()
        if e is not None:
            QApplication.clipboard().setText(e.name)
            self.count.setText(f"Copied “{e.name}” to the clipboard.")

    def _copy_snippet(self):
        e = self._current()
        if e is not None:
            QApplication.clipboard().setText(infohub.snippet(e))
            self.count.setText(f"Copied the {e.kind} snippet for “{e.name}”.")

    def _build_index(self):
        """Run the ONE cold battle-index census off the GUI thread (the importdoc find-rooms worker pattern:
        a daemon thread + the ``_index_ready`` Signal + a busy button). Already warm -> just refresh the
        section (no rebuild). Once ``locate.build_map`` warms ``locate._MEMO`` every warm-only read site --
        this section's labels, scene/encounter detail, the field-editor scene picker, AND battledoc -- shows
        rich data for the rest of the session."""
        from ..battle import locate as loc
        try:
            if not loc.build_in_flight() and loc.cached_map() is not None:   # warm -> no rebuild, re-label
                return self._refresh_list()
        except Exception:                                  # noqa: BLE001 -- probe failed -> fall through to build
            pass
        # ONE CENSUS PER PROCESS is locate's job, not this dialog's: build_map holds a module lock and
        # re-checks its memo, so a worker that starts while another Info Hub's build runs WAITS for it and
        # takes its map. (This guard was per-instance only, so a hub closed mid-build and opened again
        # started a second census -- GUI audit.) _index_busy is now just THIS dialog's "I am waiting".
        if self._index_busy:
            return
        self._index_busy = True
        self.build_btn.setEnabled(False)
        self.build_btn.setText("Building battle index… (~10 s)")

        def _work():
            try:
                loc.build_map()                            # census + name scan; memoizes locate._MEMO + writes disk
                res = None
            except Exception as e:                         # noqa: BLE001 -- no install / UnityPy -> surfaced below
                res = e
            try:
                self._index_ready.emit(res)                # back to the GUI thread
            except RuntimeError:
                pass                                       # the dialog's C++ object was torn down mid-build
                #                                            (window closed during the ~10s build) -> nothing
                #                                            to deliver to; a daemon-thread emit onto a deleted
                #                                            CatalogLibrary would otherwise raise on app-close.

        threading.Thread(target=_work, name="ff9-battle-index", daemon=True).start()

    def _on_index_ready(self, res):
        """GUI-thread handler for the battle-index worker: restore the button, then refresh to rich rows, or
        warn (no install / UnityPy)."""
        self._index_busy = False
        self.build_btn.setEnabled(True)
        self.build_btn.setText("Rebuild battle index")
        if isinstance(res, Exception):
            # A hub the author CLOSED mid-build says nothing: an open one that joined the same build is
            # saying it (one build, one warning -- GUI audit), and with none open the next Build retries
            # and reports then. Its button still resets above, in case it is opened again.
            if not self.isVisible():
                return None
            return self._warn(
                "Couldn't build the battle index",
                f"{res}\n\n(Reading battle locations needs your FF9 install + UnityPy — check "
                "Settings ▸ Setup & health.)")
        self._refresh_list()                               # everything is warm now: rich labels + rich detail

    def _warn(self, title, text):
        """Show a warning box over this hub. An instance seam a test answers (``_on_index_ready`` never
        reaches a Qt prompt directly); the box resolves ``QMessageBox`` through this module's global, which
        test_workspace_encounters swaps by NAME -- never a patch of the Qt class."""
        return QMessageBox.warning(self, title, text)

    def _show_help(self):
        """A small modal glossary: what each section is (archetype vs creature vs model vs prop …) and how
        Copy name / Copy snippet are used."""
        widgets.exec_and_free(self._help_dialog())     # parented to the hub: free it, or each open stays alive

    def _help_dialog(self):
        """The help glossary dialog, built and not yet shown (what :meth:`_show_help` runs)."""
        dlg = QDialog(self)
        dlg.setWindowTitle("Info Hub — help")
        v = QVBoxLayout(dlg)
        body = QTextEdit()
        body.setReadOnly(True)
        body.setAccessibleName("Info Hub help")
        body.setStyleSheet(_prose_sheet(self.pal, 10))
        body.setHtml(_hub_help_html())
        v.addWidget(body, 1)
        row = QHBoxLayout()
        row.addStretch(1)
        ok = QPushButton("Got it")
        ok.setObjectName("accent")
        ok.clicked.connect(dlg.accept)
        row.addWidget(ok)
        v.addLayout(row)
        widgets.fit_dialog(dlg, ch=78, lines=26)       # a glossary you READ: page-ish width, real height
        dlg.help_body = body                           # what tests/test_workspace_forms_b7.py reads
        return dlg

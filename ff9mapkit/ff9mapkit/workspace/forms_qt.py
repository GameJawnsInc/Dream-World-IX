"""A generic Qt form renderer for :mod:`..editor.forms` specs (Phase 4 of the GUI makeover).

Builds a Qt form (a labelled widget per :class:`..editor.forms.Field`) + a dict of value getters from a
spec + flat values. Saving goes through ``forms.build_entity`` -- the SAME tk-free parser the tkinter
editor uses -- so a field edited in the Qt shell round-trips byte-identically to one edited in the old
editor. The renderer is thin; all parsing/validation stays in ``editor.forms`` (unit-tested headless).

Mapping: BOOL -> QCheckBox, PRESET -> an editable QComboBox seeded with the archetype names (a custom
string is still accepted), ENUM -> a non-editable QComboBox of its fixed words, FACING -> a number box
with a compass beside it (:mod:`.facingdial`), everything else -> a
QLineEdit. A catalog-backed field also gets a "Browse…"
button wired to :class:`CatalogPicker`, which reuses the UI-agnostic ``infohub.browse`` spine (exactly
like the tkinter editor's picker) so the two stay in lockstep.
"""

from __future__ import annotations

import collections
import html
import threading

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCursor, QFontMetricsF, QPixmap
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QMessageBox, QPlainTextEdit, QPushButton, QSizePolicy, QSplitter, QTextEdit, QToolButton,
    QVBoxLayout, QWhatsThis, QWidget,
)

from . import concepts, facingdial, style, widgets
from .. import dialogue as _dlg
from .. import infohub
from ..content.text import DEFAULT_WRAP_WIDTH
from ..editor import forms, screenframe
from ..editor.theme import derive

# A form field whose value is a story-flag / scenario reference gets a "?" concept badge derived from its
# KIND (so every flag/scenario field is covered without tagging each Field); an explicit Field.concept wins.
_KIND_CONCEPT = {forms.FLAGREF: "story-flag", forms.FLAGPAIR: "story-flag",
                 forms.FLAGDICTLIST: "story-flag", forms.SCENARIOREF: "scenario"}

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
    btn.clicked.connect(lambda: QWhatsThis.showText(QCursor.pos(), card_html, btn))
    return btn, card_html

# Fields whose value is a line shown in an FF9 text window -> they get a live wrap-preview (FF9 never
# auto-wraps, so the kit pre-breaks long lines; this shows exactly where). Keys match editor.forms specs.
DIALOGUE_KEYS = {"dialogue", "message", "prompt", "reply"}


def _wrap_preview_panel(line_edit, get_text, wrap_width):
    """A read-only pane under a dialogue field: how the line breaks on the FF9 screen, live as you type.
    Reuses the exact build-time wrapper (:func:`..dialogue.wrap_preview`). ``wrap_width`` None = the field
    set ``[dialogue] wrap = false`` (author wraps by hand) -> show the text raw, no preview break.
    ``wrap_width`` may be a CALLABLE (re-read per refresh) for a long-lived panel whose field can
    change under it -- the Cutscene doc's step editor outlives any one field."""
    panel = QWidget()
    pv = QVBoxLayout(panel)
    pv.setContentsMargins(0, 4, 0, 0)
    pv.setSpacing(4)
    pv.addWidget(widgets.caption("On-screen preview — how it wraps in the FF9 window:"))
    box = QPlainTextEdit()
    box.setReadOnly(True)
    box.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)     # show the kit's OWN break points, not Qt's
    box.setFixedHeight(74)
    pv.addWidget(box)
    # The note is ALWAYS in the layout at a fixed height (it carries the warning OR a quiet "fits" line):
    # toggling visibility would change the panel height and, inside the nested form/scroll, clip the
    # fixed-height box on the way back. A constant-height panel can't reflow.
    note = QLabel("")
    note.setProperty("role", "caption")            # muted by default; state='warn' colours the overflow line
    # 18, not 16: QUARTO P1 moved the caption rung 11 -> 12 and this pin was the wall it hit. A 12px Segoe
    # line box is 15.94px against the old 16 -- it "fits" with 0.06px to spare, i.e. one hinting or DPI
    # nudge from clipping its own descenders, silently, in the panel that reports overflow. (At 11px it had
    # 1.39px; at 13px it clips outright by 1.27.) The height is FIXED on purpose -- see above, a
    # constant-height panel cannot reflow and clip the box behind it -- so the number has to be raised by
    # hand rather than released. 18 restores ~2px of headroom at the new rung. If the body/caption rungs
    # ever move again this is a real blocker, not a warning: it is checked by test_workspace_forms.
    note.setFixedHeight(18)
    pv.addWidget(note)

    def refresh(*_):
        txt = get_text() or ""
        ww = wrap_width() if callable(wrap_width) else wrap_width
        box.setPlainText((_dlg.wrap_preview(txt, ww) if ww is not None else txt) or "(empty)")
        over = _dlg.overflow(txt, ww) if (txt and ww is not None) else []
        if over:
            note.setText(f"⚠ {len(over)} line(s) may overflow the window — verify in-game.")
            note.setProperty("state", "warn")
        elif txt:
            note.setText("✓ fits the window")
            note.setProperty("state", "")
        else:
            note.setText("")
        widgets.repolish(note)

    line_edit.textChanged.connect(refresh)
    refresh()
    panel.refresh = refresh                        # a host whose OTHER inputs shape the line (the
    return panel                                   # cutscene editor's speaker) re-runs it


def _is_model_scoped(field) -> bool:
    """Does this field's picker need to know WHICH MODEL the block wears? (The animation kinds do; no
    other catalog does, which is why ``model_hint`` is passed only for these -- ``pick`` keeps its
    positional signature everywhere else.)"""
    return bool(field.catalog) and bool(
        forms.GUI_ONLY_CATALOGS & {k.strip() for k in field.catalog.split(",")})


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
        query = forms.pick_query(field.kind, getter())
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
            te = QPlainTextEdit(str(values.get(f.key, "") or ""))
            te.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
            te.setTabChangesFocus(True)            # Tab -> next field (Enter is the line break, not Tab)
            te.setFixedHeight(72)                   # ~4 lines, like the old Dialogue Editor
            te.setToolTip("Line break: press Enter, or type \\n.   New window: type [PAGE].")
            widget, setter = te, te.setPlainText
            getters[f.key] = lambda box=te: box.toPlainText().replace("\\n", "\n")
        else:
            le = QLineEdit(str(values.get(f.key, "") or ""))
            _ph = forms.placeholder_for(f)          # never promises a name the field's parser would refuse
            if _ph:
                le.setPlaceholderText(_ph)
            widget, getters[f.key], setter = le, le.text, le.setText
        if own_row is not None:
            v.addLayout(own_row)
        elif f.catalog and pick is not None and setter is not None:
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.addWidget(widget, 1)
            b = QPushButton("Browse…")
            # every Browse in a form reads "Browse…" -- name them per FIELD or a screen reader (and the
            # snap harness) hears the same button five times over.
            b.setAccessibleName(f"Browse {f.label}")
            b.clicked.connect(lambda _=False, ff=f, g=getters[f.key], st=setter: browse(ff, g, st))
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
        elif short_numbers and f.kind in _SHORT_KINDS and isinstance(widget, QLineEdit):
            # AlignLeft is what keeps it short: an aligned widget is given its size hint, not the cell.
            # (A cap in px would have centred it in the cell, and would not hear the text-size dial.)
            v.addWidget(widget, 0, Qt.AlignmentFlag.AlignLeft)
        else:
            v.addWidget(widget)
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

    def validate():
        """Live per-field check: a value that fails its parser raises a NOTICE under the field; the help
        stays put either way. Returns the count of invalid fields.

        THE HINT IS NEVER TOUCHED HERE, and that is the fix. This used to `h.setText(f"⚠ {e}")` -- one
        label doing two jobs, so the error DESTROYED the teaching and only gave it back once the value
        parsed. The help said "use >= 4000"; type "abc" and it vanished, which is the only moment it was
        load-bearing. Now the help is a constant and the notice is the variable.
        """
        bad = 0
        for f in spec:
            if f.kind == forms.BOOL:
                continue
            n = notes[f.key]
            try:
                forms._parse_field(f.kind, getters[f.key](), f.choices)
            except ValueError as e:
                n.setText(f"⚠  {e}")
                n.setProperty("state", "error")         # -> the notice[state=error] rule, at the body rung
                widgets.repolish(n)
                n.setVisible(True)
                bad += 1
                continue
            n.setText("")
            n.setVisible(False)                         # a notice with nothing to report says nothing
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
                 sps_context=None, entries=None, model_thumbs=None, field_thumbs=None):
        super().__init__(parent)
        self.setWindowTitle("Browse the catalog" if browse else "Pick from the catalog")
        self.kinds = kinds
        self.plan = plan
        self.pal = palette
        self.model_thumbs = model_thumbs           # the shared preview services -> each enables a card view
        self.field_thumbs = field_thumbs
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
        lay = QVBoxLayout(self)
        self.q = QLineEdit(initial or "")
        self.q.setPlaceholderText("Search…")
        self.q.textChanged.connect(self._refresh)
        self.q.returnPressed.connect(self._ok)
        lay.addWidget(self.q)
        self.lst = QListWidget()
        self.lst.itemDoubleClicked.connect(lambda _i: self._ok())
        self.lst.currentRowChanged.connect(self._describe)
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
        bar.addStretch(1)
        lay.addLayout(bar)
        if browse:                                     # Copy name copies + keeps browsing; nothing else signals that
            lay.addWidget(widgets.caption("Copy name keeps this open — close when you're done."))
        self._refresh()
        # lines= carries the height when the initial search matched nothing (an empty list has no rows
        # to measure); list_rows rules when it did.
        widgets.fit_dialog(self, ch=88, list_rows=12, lines=22)
        self.q.setFocus()

    def _refresh(self):
        if self._fixed_entries is not None:            # a pre-scoped subset: filter it locally, no infohub call
            q = (self.q.text() or "").strip().lower()
            self._entries = [e for e in self._fixed_entries
                             if not q or q in e.name.lower()
                             or (e.model and q in e.model.lower()) or q in e.summary.lower()]
        else:
            try:
                self._entries = infohub.browse(self.q.text(), kinds=self.kinds, limit=self.limit,
                                               campaign_context=self.plan, sps_context=self.sps_context)
            except Exception:                          # noqa: BLE001 -- a catalog needing data we lack
                self._entries = []
        self.lst.clear()
        # a single-kind picker repeats no [kind] chip -- every row is the same kind and the info line
        # already names it; the width goes to the NAME instead (the realfield rows were clipping)
        single = self.kinds is not None and len(self.kinds) == 1
        for e in self._entries:
            if e.kind == "realfield" and e.ident is not None:
                row = f"{e.name}    ·  {e.ident}"     # twin names ('Interior' ×4) are told apart by the
            else:                                     # id -- the very value this pick fills in
                row = e.name
            self.lst.addItem(row if single else f"{row}    [{e.kind}]")
        n = len(self._entries)
        where = f" in {', '.join(self.kinds)}" if self.kinds else ""
        capped = self.limit is not None and n >= self.limit
        note = " (capped — type to narrow)" if capped else ""
        self.info.setText(f"{n} match{'' if n == 1 else 'es'}{where}{note}")

    def _describe(self, row):
        if not (0 <= row < len(self._entries)):
            return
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
        dlg = ModelCardPicker(self, self.pal, self.model_thumbs, initial=self.q.text().strip())
        dlg.exec()
        if not dlg.result:
            return
        if self.browse:
            QApplication.clipboard().setText(dlg.result)
            self.info.setText(f"Copied “{dlg.result}” [model] to the clipboard.")
            return
        if self.want_id:
            from .. import catalog as _catmod
            m = _catmod.model(dlg.result)
            if m is None:
                return
            self.result = str(m.id)
        else:
            self.result = dlg.result
        self.accept()

    def _open_field_cards(self):
        """The region-divided field card picker; its pick (a field id) answers THIS dialog."""
        from .fieldcards import FieldCardPicker
        dlg = FieldCardPicker(self, self.pal, self.field_thumbs, initial=self.q.text().strip())
        dlg.exec()
        if not dlg.result:
            return
        self.result = dlg.result                   # already the id string -- what a realfield pick returns
        self.accept()


def pick_catalog(parent, catalog, initial, plan, palette, *, want_id=False, sps_context=None,
                 model_thumbs=None):
    """Open :class:`CatalogPicker` for a comma-separated ``catalog`` string; return the chosen NAME (or the
    entry's numeric id as a string when ``want_id`` -- for an id-bearing field like an encounter's battle
    scene; :func:`forms.wants_id` owns that choice), or None. The shell passes this (curried with its
    window/plan/palette) as ``build_form``'s ``pick``.
    ``sps_context`` (the open field's carried effects) makes the ``sps`` kind browse THIS field's effects;
    ``model_thumbs`` (the shared preview service) unlocks the model card view."""
    kinds = [k.strip() for k in catalog.split(",")] if catalog else None
    dlg = CatalogPicker(parent, kinds, initial, plan, palette, want_id=want_id, sps_context=sps_context,
                        model_thumbs=model_thumbs)
    dlg.exec()
    return dlg.result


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
    "model": "the raw GEO models by their engine name — the lowest level, no animation join.",
    "item": "item / equipment names (+ stats read from your install).",
    "scene": "battle encounter scenes, by id.",
    "encounter": "the battle scenes read from your install — labeled with their real monsters + the "
                 "place they're fought (search by a monster OR a place name). Build the index once (~10 s) "
                 "for the rich labels; until then every scene shows its baked <code>BSC_</code> name, and "
                 "afterwards the list focuses on the scenes actually fought in a real field.",
    "song": "the game's music tracks, by song id (from your install's manifest) — pick one in the Music "
            "form, or mint your own via <code>[music] file</code>. Appears after the first song browse.",
    "storyflag": "FF9's built-in story-state registry — named engine vars, scenario beats, reserved bit regions.",
    "field": "the fields in the OPEN campaign (this section shows only when a campaign is loaded).",
    "flag": "the named story flags in the OPEN campaign.",
    "sps": "the particle effects (fire/smoke/magic) a native fork carries in its <code>sps/</code> sidecar — "
           "decode + preview them, and copy a <code>[[sps_edit]]</code> re-skin block.",
    "sps_template": "ready-made particle effects (fire/smoke/sparkle/…) for the Tier-2 creator — preview one, "
                    "then add it to a field as an <code>[[sps]]</code> block (or pick it in the Effects form).",
}


def _hub_help_html() -> str:
    """The Info Hub help text: a one-line intro, the per-section glossary (static catalogs first, the
    campaign-only sections last), and how Copy name / Copy snippet are used."""
    order = list(infohub.KINDS) + ["encounter", "field", "flag", "sps"]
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

        root = QHBoxLayout(self)
        split = QSplitter(Qt.Horizontal)
        root.addWidget(split)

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

        right = QWidget()                                  # col 3: rich detail pane + copy buttons
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        self.detail = QTextEdit()
        self.detail.setReadOnly(True)
        # the app's global QSS renders QTextEdit as a monospace CONSOLE; the detail pane is PROSE -> give it a
        # readable proportional font on the normal surface (the snippet <pre> stays monospace by its tag).
        self.detail.setStyleSheet(
            f"QTextEdit {{ font-family:'Segoe UI'; font-size:{_px('type_body')}px; background:{palette['surface']}; "
            f"color:{palette['text']}; border:1px solid {palette['border']}; border-radius:8px; padding:8px; }}")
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
                                    "then bring it back on the Import tab's Custom models box.")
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
        rv.addLayout(bar)
        # ENTER = Copy name. A QDialog makes its first autoDefault button the default, and that was
        # Build battle index (first in the focus chain): Enter in the search box or the list started
        # the ~10 s census. Name the default outright, and no other button may claim it on focus.
        for b in (self.build_btn, cs, self.blender_btn, helpb, close):
            b.setAutoDefault(False)
        cn.setDefault(True)
        self.copy_name_btn = cn
        split.addWidget(right)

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

    def _allocate_panes(self):
        """Give the sidebar its ask, the detail pane max(55%, its own floor), the middle pane the true
        remainder -- summing EXACTLY to the pane space, never over it. QSplitter settles an
        oversubscribed request with a proportional shave of EVERY pane (measured: the old ctor-time
        request summed to the DIALOG's width, margins the panes never get, and the detail pane's button
        bar floors col 3 at ~451px -- the sidebar got shaved 186 -> 156 and opened with an h-scrollbar
        on its own category list, viewport 134 vs col hint 156). On a screen too small to hold the
        sidebar's ask plus the other panes' floors, the SIDEBAR yields (it scrolls -- round 13's
        sanctioned door), never the detail pane's buttons (a squeezed button bar CLIPS)."""
        cat_w = self._sidebar_ask()
        self.cats.setMaximumWidth(cat_w)
        space = self._split.width() - 2 * self._split.handleWidth()
        d_min = self._split.widget(2).minimumSizeHint().width()
        m_min = self._split.widget(1).minimumSizeHint().width()
        side = max(min(cat_w, space - d_min - m_min), 0)
        rest = space - side
        detail = min(max(round(rest * 0.55), d_min), max(rest - m_min, 0))
        self._split.setSizes([side, rest - detail, detail])

    def showEvent(self, ev):
        # THE PANES ARE ALLOCATED HERE, NOT IN __init__: at construction the splitter has never been
        # laid out (measured: 640px inside an 899px dialog), so any request is settled against the
        # WRONG width. Once only: a re-shown dialog keeps whatever the user dragged (round 7's law --
        # a divider the user moved is a preference).
        super().showEvent(ev)
        if not self._panes_set:
            self._panes_set = True
            self._allocate_panes()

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
        index is already warm (build-free: cached_map never builds)."""
        show = self._kind == "encounter"
        self.build_btn.setVisible(show)
        if show and not self._index_busy:
            try:
                from ..battle import locate as loc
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
            h.append(f'<p style="margin-top:8px;"><b>Use it</b></p>'
                     f'<pre style="background:{self.pal["surface_btn"]};padding:6px;'
                     f'border-radius:4px;white-space:pre-wrap;">{_esc(d.snippet)}</pre>')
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
            if loc.cached_map() is not None:               # already warm -> no rebuild, just re-label the list
                return self._refresh_list()
        except Exception:                                  # noqa: BLE001 -- probe failed -> fall through to build
            pass
        # This re-entry guard is PER-INSTANCE (locate.build_map has no process lock). It is sufficient only
        # because the Info Hub is opened MODALLY as a single instance (shell: CatalogLibrary(...).exec()), so
        # this is the only builder. If the dialog is ever made modeless / multi-instance, move the in-flight
        # guard down into locate.build_map (a module lock + memo re-check) so concurrent builders coalesce.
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
            return QMessageBox.warning(
                self, "Couldn't build the battle index",
                f"{res}\n\n(Reading battle locations needs your FF9 install + UnityPy — check "
                "Settings ▸ Setup & health.)")
        self._refresh_list()                               # everything is warm now: rich labels + rich detail

    def _show_help(self):
        """A small modal glossary: what each section is (archetype vs creature vs model vs prop …) and how
        Copy name / Copy snippet are used."""
        dlg = QDialog(self)
        dlg.setWindowTitle("Info Hub — help")
        v = QVBoxLayout(dlg)
        body = QTextEdit()
        body.setReadOnly(True)
        body.setStyleSheet(
            f"QTextEdit {{ font-family:'Segoe UI'; font-size:{_px('type_body')}px; background:{self.pal['surface']}; "
            f"color:{self.pal['text']}; border:1px solid {self.pal['border']}; border-radius:8px; padding:10px; }}")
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
        dlg.exec()

"""The Screenplay tab's editor (studies/story-editor/PLAN.md, rung 5): the picked beat's lines and its details,
edited where they are shown.

Two views beside the tab's Read page (:class:`~.screenplaydoc.ScreenplayDoc` switches between the three):

- :class:`LinesEditor`: the beat's lines as a list (one part at a time), Add / Remove / Up / Down, and the picked
  line's kind, speaker, action, words and note -- the words with the game's own window wrap under them (the Cutscene
  tab's preview, ``forms_qt._wrap_preview_panel``, at the kit's default wrap width).
- :class:`DetailsEditor`: the beat's own keys (title, act, how it starts, its flags, note, staging, ending) and each
  part's (room, cast, player, label, staging); for an act, its title and note.

Nothing here writes a file or changes the story itself. Every change is ``doc.edit(label, fn, gesture=...)``: the
doc runs ``fn`` (one ``storyedit`` call) on its story, records one undo step -- a run of typing in one field is one
step, its ``gesture`` -- and re-lints. Saving is the doc's.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton,
    QScrollArea, QSpinBox, QSplitter, QVBoxLayout, QWidget,
)

from .. import storyedit as ed
from .. import storyfile
from ..content import text as _text
from . import forms_qt, widgets

_KEY = Qt.ItemDataRole.UserRole

KIND_LABELS = (("say", "Said"), ("action", "Action, no words"), ("narration", "Narration"),
               ("blackout", "Blackout"), ("caption", "Caption"), ("direction", "Stage direction"), ("wait", "Wait"))
TEXT_LABEL = {"say": "Words", "action": "Action", "narration": "Narration", "blackout": "Blackout text",
              "caption": "Caption", "direction": "Direction"}
START_LABELS = (("entry", "On entering the room"), ("talk", "Talking to someone"), ("step", "Stepping on a spot"),
                ("press", "Pressing at a spot"), ("after", "Straight after another scene"))
TEXT_LINES = 3                                   # the words box, in lines of its own font
CARD_SHARE = 0.5                                 # the picked line's editor: at most this share of the column


def row_text(line: dict) -> str:
    """One line as the list shows it: ``Steiner: (salute) I am...``, ``narration: ...``, ``wait 30 frames``."""
    kind = ed.line_kind(line)
    if kind == "wait":
        return f"wait {line.get('wait')} frames"
    if kind in ("say", "action"):
        who = line.get("who") or "(nobody)"
        do = line.get("do") if isinstance(line.get("do"), str) else ""
        if kind == "action":
            return f"{who}: ({do})"
        return f"{who}: " + (f"({do}) " if do else "") + (line.get("say") or "")
    return f"{kind}: {ed.line_text(line)}"


def speaker_names(story: dict, kind: str, beat: dict, part) -> list:
    """The speakers to offer for a line: the part's cast and player first, then every declared character."""
    names = []
    if kind != "talk" and beat.get("part"):
        p = beat["part"][part] if isinstance(part, int) and 0 <= part < len(beat["part"]) else {}
        names += storyfile._strs(p.get("cast"))
        if isinstance(p.get("player"), str):
            names.append(p["player"])
    names += [c["name"] for c in story.get("character", []) if isinstance(c.get("name"), str)]
    out = []
    for n in names:
        if n and n not in out:
            out.append(n)
    return out


def _fit_box(box: QPlainTextEdit, lines: int) -> None:
    """A text box as tall as ``lines`` lines of its LIVE font (re-run when the dial moves)."""
    box.ensurePolished()
    fm = box.fontMetrics()
    margin = int(box.document().documentMargin() * 2 + box.frameWidth() * 2 + 4)
    box.setFixedHeight(fm.lineSpacing() * lines + margin)


# --------------------------------------------------------------------------- the lines
class LinesEditor(QWidget):
    def __init__(self, doc):
        super().__init__()
        self.doc = doc
        self.key = None                            # (kind, id) shown
        self.part = 0
        self._filling = False
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        top = QWidget()
        v = QVBoxLayout(top)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        self.part_row = QWidget()
        pr = QHBoxLayout(self.part_row)
        pr.setContentsMargins(0, 0, 0, 0)
        pr.addWidget(QLabel("Part"))
        self.part_pick = QComboBox()
        self.part_pick.setAccessibleName("Which part's lines")
        self.part_pick.currentIndexChanged.connect(self._on_part)
        pr.addWidget(self.part_pick, 1)
        v.addWidget(self.part_row)
        self.list = QListWidget()
        self.list.setAccessibleName("The lines")
        self.list.setAccessibleDescription("Every line of this part in order. Alt+Up and Alt+Down move the picked "
                                           "line, Insert adds one after it, Delete removes it.")
        widgets.wrap_rows(self.list)
        self.list.currentRowChanged.connect(self._on_row)
        v.addWidget(self.list, 1)
        self.message = widgets.caption("")         # why there is nothing to edit here
        v.addWidget(self.message)
        btns = QHBoxLayout()
        btns.setSpacing(6)
        self.add_btn = QPushButton("Add line")
        self.add_btn.setToolTip("Add a line after the picked one (Insert)")
        self.add_btn.clicked.connect(self._add)
        self.remove_btn = QPushButton("Remove")
        self.remove_btn.setToolTip("Remove the picked line (Delete); Undo puts it back")
        self.remove_btn.clicked.connect(self._remove)
        self.up_btn = QPushButton("Up")
        self.up_btn.setToolTip("Move the picked line up (Alt+Up)")
        self.up_btn.clicked.connect(lambda: self._move(-1))
        self.down_btn = QPushButton("Down")
        self.down_btn.setToolTip("Move the picked line down (Alt+Down)")
        self.down_btn.clicked.connect(lambda: self._move(1))
        for b in (self.add_btn, self.remove_btn, self.up_btn, self.down_btn):
            btns.addWidget(b)
        btns.addStretch(1)
        self.btn_row = QWidget()
        self.btn_row.setLayout(btns)
        btns.setContentsMargins(0, 0, 0, 0)
        v.addWidget(self.btn_row)
        for keys, fn in (("Alt+Up", lambda: self._move(-1)), ("Alt+Down", lambda: self._move(1)),
                         ("Delete", self._remove), ("Insert", self._add)):
            QShortcut(QKeySequence(keys), self.list, activated=fn, context=Qt.ShortcutContext.WidgetShortcut)
        # the picked line: below the list, scrolling in its own half of a splitter. Laid out in one column the
        # card's full height (the words box, the wrap preview, five rows) squeezed the list to two lines and the
        # preview's note painted over its own box (snapped at 1280 x 620, the Workspace's own size).
        self.card = QWidget()
        form = widgets.FormLayout(self.card)
        form.setContentsMargins(0, 4, 8, 0)
        self.kind_pick = QComboBox()
        self.kind_pick.setAccessibleName("Line kind")
        for k, label in KIND_LABELS:
            self.kind_pick.addItem(label, k)
        self.kind_pick.activated.connect(self._on_kind)
        self.who = QComboBox()
        self.who.setEditable(True)
        self.who.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.who.setAccessibleName("Speaker")
        self.who.editTextChanged.connect(lambda t: self._commit("edit a speaker", "who", who=t))
        self.do = QLineEdit()
        self.do.setAccessibleName("Action")
        self.do.setPlaceholderText("optional: what the speaker does")
        self.do.textEdited.connect(lambda t: self._commit("edit an action", "do", do=t))
        self.text = QPlainTextEdit()
        self.text.setAccessibleName("Line words")
        self.text.setTabChangesFocus(True)
        self.text.setToolTip("[PAGE] starts a new window")
        self.text.textChanged.connect(lambda: self._commit("edit a line", "text", text=self.text.toPlainText()))
        self.preview = forms_qt._wrap_preview_panel(self.text, self.text.toPlainText, _text.DEFAULT_WRAP_WIDTH,
                                                    fit_lines=(1, 4))
        for box in self.preview.findChildren(QPlainTextEdit):
            box.setAccessibleName("In-game wrap preview")
            box.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.wait = QSpinBox()
        self.wait.setRange(1, 9999)
        self.wait.setSuffix(" frames")
        self.wait.setAccessibleName("Wait")
        self.wait.valueChanged.connect(lambda n: self._commit("edit a wait", "wait", text=str(n)))
        self.note = QLineEdit()
        self.note.setAccessibleName("Note")
        self.note.setPlaceholderText("optional: a note for whoever wires or reviews it")
        self.note.textEdited.connect(lambda t: self._commit("edit a note", "note", note=t))
        self.text_label = QLabel("Words")
        form.addRow("Kind", self.kind_pick)
        form.addRow("Speaker", self.who)
        form.addRow("Action", self.do)
        form.addRow(self.text_label, self.text)
        form.addRow("", self.preview)
        form.addRow("Wait", self.wait)
        form.addRow("Note", self.note)
        self._form = form
        self.card_scroll = QScrollArea()
        self.card_scroll.setWidgetResizable(True)
        self.card_scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self.card_scroll.setWidget(self.card)
        self.split = QSplitter(Qt.Orientation.Vertical)
        self.split.setChildrenCollapsible(False)
        self.split.addWidget(top)
        self.split.addWidget(self.card_scroll)
        self.split.setStretchFactor(0, 1)
        self.split.setStretchFactor(1, 0)
        self._user_split = False
        self.split.splitterMoved.connect(lambda *_: setattr(self, "_user_split", True))
        outer.addWidget(self.split)
        _fit_box(self.text, TEXT_LINES)

    def showEvent(self, e):                        # noqa: N802 (Qt override)
        super().showEvent(e)
        QTimer.singleShot(0, self, self._size_split)

    def resizeEvent(self, e):                      # noqa: N802 (Qt override)
        super().resizeEvent(e)                     # the column grew (the route hid) or the window did: the card
        self._size_split()                         # re-takes its share -- sized once, it kept the old height

    def _size_split(self) -> None:
        """The card as tall as it asks, within ``CARD_SHARE`` of the column; the list takes the rest. Not after
        the author has dragged the divider: theirs stands."""
        total = self.split.height()
        if self._user_split or total <= 0:
            return
        card = min(self.card.sizeHint().height() + 8, int(CARD_SHARE * total))
        self.split.blockSignals(True)
        self.split.setSizes([max(total - card, 1), card])
        self.split.blockSignals(False)
        self._keep_picked_in_view()

    def _keep_picked_in_view(self) -> None:
        """The picked line stays in sight when the list's height changes under it: it was scrolled to while the
        divider still moved, and was left cut off at the bottom (snapped, dark 125 %)."""
        QTimer.singleShot(0, self.list, self._scroll_to_picked)   # the row, read when it runs: a refill may have
                                                                  # freed the item this call saw

    def _scroll_to_picked(self) -> None:
        it = self.list.item(self.list.currentRow())
        if it is not None:
            self.list.scrollToItem(it)

    # ---- showing ----
    def show_key(self, key, hl=None) -> None:
        story = self.doc._story()
        same = key == self.key
        self.key = key
        kind = key[0] if key else None
        if story is None or kind not in ed.BEAT_KEYS:
            what = ("An act holds scenes, not lines: pick one of its scenes." if kind == "act" else
                    "The lines that change with a flag are read-only here for now: edit them in story.toml."
                    if kind == "changes" else "")
            self._show_message(what)
            return
        beat = ed.find_beat(story, *key)
        parts = beat.get("part", []) if kind != "talk" else [beat]
        part = hl[0] if hl and hl[0] is not None else (self.part if same else 0)
        self.part = max(0, min(part or 0, len(parts) - 1))
        self.part_pick.blockSignals(True)
        self.part_pick.clear()
        for j, p in enumerate(parts):
            self.part_pick.addItem(f"Part {j + 1} · {p.get('label') or p.get('room') or ''}".rstrip(" ·"), j)
        self.part_pick.setCurrentIndex(self.part)
        self.part_pick.blockSignals(False)
        self.part_row.setVisible(kind != "talk" and len(parts) > 1)
        row = hl[1] if hl and hl[1] is not None else (self.list.currentRow() if same else 0)
        self._fill_list(row)

    def refresh(self) -> None:
        """The story changed under the editor (an undo, a reload): show the same place again."""
        if self.key:
            self.show_key(self.key)

    def _show_message(self, text) -> None:
        self.list.clear()
        self.part_row.hide()
        self.card_scroll.hide()
        self.btn_row.hide()
        self.list.hide()
        self.message.setText(text)
        self.message.setVisible(bool(text))

    def _ref(self):
        kind, bid = self.key
        return kind, bid, (None if kind == "talk" else self.part)

    def _lines(self) -> list:
        kind, bid, part = self._ref()
        return ed.lines_of(self.doc._story(), kind, bid, part)

    def _fill_list(self, select=0) -> None:
        lines = self._lines()
        self.list.show()
        self.btn_row.show()
        self.list.blockSignals(True)
        self.list.clear()
        for ln in lines:
            it = QListWidgetItem(row_text(ln))
            if isinstance(ln.get("note"), str):
                it.setToolTip(f"Note: {ln['note']}")
            self.list.addItem(it)
        self.list.blockSignals(False)
        if lines:
            row = max(0, min(select if select is not None else 0, len(lines) - 1))
            self.list.setCurrentRow(row)              # (-> _on_row -> _fill_card: the list was just cleared)
            self.message.hide()
        else:
            self.card_scroll.hide()
            self.message.setText("No lines here yet: Add line starts one.")
            self.message.show()
        self._enable()

    def _enable(self) -> None:
        row, n = self.list.currentRow(), self.list.count()
        self.remove_btn.setEnabled(0 <= row < n)
        self.up_btn.setEnabled(row > 0)
        self.down_btn.setEnabled(0 <= row < n - 1)

    def _on_part(self, i) -> None:
        if i >= 0:
            self.part = i
            self._fill_list(0)

    def _on_row(self, row) -> None:
        if row >= 0:
            self._fill_card(row)
        self._enable()

    def _fill_card(self, row) -> None:
        lines = self._lines()
        if not 0 <= row < len(lines):
            self.card_scroll.hide()
            return
        ln = lines[row]
        kind = ed.line_kind(ln)
        story = self.doc._story()
        k, bid, part = self._ref()
        self._filling = True
        try:
            self.kind_pick.setCurrentIndex(self.kind_pick.findData(kind))
            self.who.clear()
            self.who.addItems(speaker_names(story, k, ed.find_beat(story, k, bid), part))
            self.who.setEditText(ln.get("who", "") if isinstance(ln.get("who"), str) else "")
            self.do.setText(ln.get("do", "") if kind == "say" and isinstance(ln.get("do"), str) else "")
            self.text.setPlainText("" if kind == "wait" else ed.line_text(ln))
            if kind == "wait":
                self.wait.setValue(int(ln.get("wait", ed.DEFAULT_WAIT)))
            self.note.setText(ln.get("note", "") if isinstance(ln.get("note"), str) else "")
            self.text_label.setText(TEXT_LABEL.get(kind, "Words"))
            f = self._form
            f.setRowVisible(self.who, kind in ("say", "action"))
            f.setRowVisible(self.do, kind == "say")
            f.setRowVisible(self.text, kind != "wait")
            f.setRowVisible(self.preview, kind == "say")
            f.setRowVisible(self.wait, kind == "wait")
        finally:
            self._filling = False
        self.preview.refresh()
        self.card_scroll.show()

    # ---- editing ----
    def _commit(self, label, field, **change) -> None:
        if self._filling or self.key is None:
            return
        row = self.list.currentRow()
        if row < 0:
            return
        kind, bid, part = self._ref()

        def fn(s):
            ln = ed.lines_of(s, kind, bid, part)[row]
            ed.replace_line(s, kind, bid, part, row, ed.edit_line(ln, **change))
        if self.doc.edit(label, fn, gesture=("line", field, kind, bid, part, row)):
            self._update_row(row)

    def _update_row(self, row) -> None:
        lines = self._lines()
        it = self.list.item(row)
        if it is not None and 0 <= row < len(lines):
            it.setText(row_text(lines[row]))
            it.setToolTip(f"Note: {lines[row]['note']}" if isinstance(lines[row].get("note"), str) else "")

    def _on_kind(self, index) -> None:
        new = self.kind_pick.itemData(index)
        row = self.list.currentRow()
        if row < 0 or self.key is None:
            return
        kind, bid, part = self._ref()

        def fn(s):
            ln = ed.lines_of(s, kind, bid, part)[row]
            ed.replace_line(s, kind, bid, part, row, ed.convert_line(ln, new))
        if self.doc.edit("change a line's kind", fn):
            self._update_row(row)
            self._fill_card(row)

    def _add(self) -> None:
        if self.key is None:
            return
        kind, bid, part = self._ref()
        lines = self._lines()
        row = self.list.currentRow()
        cur = lines[row] if 0 <= row < len(lines) else None
        who = ""
        if cur is not None and ed.line_kind(cur) in ("say", "action"):
            who = cur.get("who", "")
            prev = lines[row - 1] if row >= 1 else None   # a conversation alternates: the one before speaks next
            if prev is not None and ed.line_kind(prev) in ("say", "action") and prev.get("who") != who:
                who = prev.get("who", who)
        elif kind != "talk":
            story = self.doc._story()
            names = speaker_names(story, kind, ed.find_beat(story, kind, bid), part)
            who = names[0] if names else ""
        at = row + 1 if cur is not None else len(lines)
        new = ed.make_line("say", who=who)
        if self.doc.edit("add a line", lambda s: ed.insert_line(s, kind, bid, part, at, new)):
            self._fill_list(at)
            self.text.setFocus()

    def _remove(self) -> None:
        row = self.list.currentRow()
        if self.key is None or row < 0:
            return
        kind, bid, part = self._ref()
        if self.doc.edit("remove a line", lambda s: ed.remove_line(s, kind, bid, part, row)):
            self._fill_list(min(row, self.list.count() - 2))

    def _move(self, step) -> None:
        row = self.list.currentRow()
        if self.key is None or row < 0 or not 0 <= row + step < self.list.count():
            return
        kind, bid, part = self._ref()
        if self.doc.edit("move a line", lambda s: ed.move_line(s, kind, bid, part, row, row + step)):
            self._fill_list(row + step)

    def set_scale(self) -> None:
        _fit_box(self.text, TEXT_LINES)
        if self.isVisible():
            QTimer.singleShot(0, self, self._size_split)


# --------------------------------------------------------------------------- the details
class DetailsEditor(QWidget):
    def __init__(self, doc):
        super().__init__()
        self.doc = doc
        self.key = None
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self.scroll.setAccessibleName("Details")
        v.addWidget(self.scroll)
        self.fields = {}                           # key -> the widget editing it (tests, and focus after rebuild)

    def show_key(self, key) -> None:
        self.key = key
        self.fields = {}
        old = self.scroll.takeWidget()
        if old is not None:
            old.deleteLater()
        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setContentsMargins(0, 0, 8, 8)
        lay.setSpacing(8)
        story = self.doc._story()
        kind = key[0] if key else None
        if story is None or key is None:
            pass
        elif kind == "act":
            self._act_form(lay, story, key[1])
        elif kind in ed.BEAT_KEYS:
            self._beat_form(lay, story, kind, key[1])
        elif kind == "changes":
            lay.addWidget(widgets.caption("The lines that change with a flag are read-only here for now: "
                                          "edit them in story.toml."))
        lay.addStretch(1)
        self.scroll.setWidget(body)

    def refresh(self) -> None:
        if self.key:
            self.show_key(self.key)

    # ---- building ----
    def _form(self, lay, title=None):
        if title:
            lay.addWidget(widgets.role_label(title, "cardtitle"))
        box = QWidget()
        form = widgets.FormLayout(box)
        form.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(box)
        return form

    def _line(self, form, label, value, commit, *, key, placeholder="", tip=""):
        w = QLineEdit(value if isinstance(value, str) else "")
        w.setAccessibleName(label)
        if placeholder:
            w.setPlaceholderText(placeholder)
        if tip:
            w.setToolTip(tip)
        w.textEdited.connect(lambda t: commit(t, True))
        form.addRow(label, w)
        self.fields[key] = w
        return w

    def _flags(self, form, label, value, commit, *, key, tip):
        return self._line(form, label, ", ".join(storyfile._strs(value)), commit, key=key,
                          placeholder="flag, flag", tip=tip)

    def _text(self, form, label, value, commit, *, key, lines=4):
        w = QPlainTextEdit(value if isinstance(value, str) else "")
        w.setAccessibleName(label)
        w.setTabChangesFocus(True)
        _fit_box(w, lines)
        w.textChanged.connect(lambda: commit(w.toPlainText(), True))
        form.addRow(label, w)
        self.fields[key] = w
        return w

    def _combo(self, form, label, items, current, commit, *, key):
        w = QComboBox()
        w.setAccessibleName(label)
        for data, text in items:
            w.addItem(text, data)
        i = w.findData(current)
        w.setCurrentIndex(max(0, i))
        w.activated.connect(lambda i: commit(w.itemData(i), False))
        form.addRow(label, w)
        self.fields[key] = w
        return w

    def _names(self, form, label, names, value, commit, *, key, tip=""):
        w = QComboBox()
        w.setEditable(True)
        w.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        w.setAccessibleName(label)
        if tip:
            w.setToolTip(tip)
        w.addItems(names)
        w.setEditText(value if isinstance(value, str) else "")
        w.editTextChanged.connect(lambda t: commit(t, True))
        form.addRow(label, w)
        self.fields[key] = w
        return w

    def _beat_commit(self, kind, bid, key, *, rebuild=False):
        def commit(value, typing):
            ok = self.doc.edit(f"edit {key.replace('_', ' ')}",
                               lambda s: ed.set_beat(s, kind, bid, key, value),
                               gesture=("beat", kind, bid, key) if typing else None)
            if ok and rebuild:
                self.show_key(self.key)            # a new start shows the field that goes with it
        return commit

    def _part_commit(self, kind, bid, part, key):
        def commit(value, typing):
            self.doc.edit(f"edit a part's {key}", lambda s: ed.set_part(s, kind, bid, part, key, value),
                          gesture=("part", kind, bid, part, key) if typing else None)
        return commit

    def _acts(self, story):
        return [("", "(no act)")] + [(a["id"], f"Act {a['id']}. {a.get('title', '')}")
                                     for a in story.get("act", []) if isinstance(a.get("id"), str)]

    def _rooms(self, story):
        return list(self.doc.room_names())

    def _id_row(self, form, bid, what):
        lab = QLabel(str(bid))
        lab.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lab.setToolTip(f"The id names the {what} in every file that points at it, so it is not edited here.")
        form.addRow("Id", lab)

    def _beat_form(self, lay, story, kind, bid) -> None:
        b = ed.find_beat(story, kind, bid)
        what = {"scene": "scene", "ate": "ATE", "talk": "path talk"}[kind]
        form = self._form(lay)
        self._id_row(form, bid, what)
        c = lambda key, **kw: self._beat_commit(kind, bid, key, **kw)   # noqa: E731
        if kind != "talk":
            self._line(form, "Title", b.get("title"), c("title"), key="title")
        if kind == "talk":
            self._names(form, "Room", self._rooms(story), b.get("room"), c("room"), key="room")
            self._line(form, "Where", b.get("where"), c("where"), key="where",
                       placeholder="where on the path, in a few words")
        self._combo(form, "Act", self._acts(story), b.get("act", ""), c("act"), key="act")
        if kind == "scene":
            start = b.get("starts", "entry")
            self._combo(form, "Starts", START_LABELS, start, c("starts", rebuild=True), key="starts")
            if start == "talk":
                cast = [n for p in b.get("part", []) for n in storyfile._strs(p.get("cast"))]
                self._names(form, "Talking to", cast, b.get("talk_to"), c("talk_to"), key="talk_to",
                            tip="Who the player talks to: one of the scene's cast")
            elif start in ("step", "press"):
                self._line(form, "Spot", b.get("zone"), c("zone"), key="zone",
                           placeholder="the room's zone name")
            elif start == "after":
                others = [(s["id"], f"{s['id']}  {s.get('title', '')}") for s in story.get("scene", [])
                          if isinstance(s.get("id"), str) and s["id"] != bid]
                if b.get("after_scene") not in [o[0] for o in others]:
                    others.insert(0, (b.get("after_scene") or "", b.get("after_scene") or "(pick a scene)"))
                self._combo(form, "After", others, b.get("after_scene", ""), c("after_scene"), key="after_scene")
        self._flags(form, "Needs flags set", b.get("requires"), c("requires"), key="requires",
                    tip="It plays only when every one of these flags is set")
        self._flags(form, "Needs flags clear", b.get("requires_clear"), c("requires_clear"), key="requires_clear",
                    tip="It plays only while every one of these flags is clear")
        if kind != "ate":
            self._flags(form, "Sets flags", b.get("sets"), c("sets"), key="sets", tip="Flags it sets when it plays")
        if kind == "scene":
            amb = QCheckBox("The player stays free to walk")
            amb.setAccessibleName("Ambient")
            amb.setChecked(bool(b.get("ambient")))
            amb.toggled.connect(lambda on: c("ambient")(on, False))
            form.addRow("Ambient", amb)
            self.fields["ambient"] = amb
        self._line(form, "Note", b.get("note"), c("note"), key="note")
        if kind == "scene":
            self._text(form, "Staging", b.get("staging"), c("staging"), key="staging")
            self._line(form, "Ending", b.get("ending"), c("ending"), key="ending",
                       placeholder="where everyone is left standing")
        if kind == "talk":
            return
        parts = b.get("part", [])
        chars = [""] + [x["name"] for x in story.get("character", []) if isinstance(x.get("name"), str)]
        for j, p in enumerate(parts):
            title = f"Part {j + 1}" if len(parts) > 1 else "Where it plays"
            pf = self._form(lay, title)
            pc = lambda key, j=j: self._part_commit(kind, bid, j, key)   # noqa: E731
            self._names(pf, "Room", self._rooms(story), p.get("room"), pc("room"), key=f"part{j}.room")
            if kind == "scene":
                self._line(pf, "Cast", ", ".join(storyfile._strs(p.get("cast"))), pc("cast"), key=f"part{j}.cast",
                           placeholder="who is staged: name, name",
                           tip="Leave it empty for a narration part: its speakers are not staged")
                self._names(pf, "Player", chars, p.get("player"), pc("player"), key=f"part{j}.player",
                            tip="Who the player walks as in this part")
            self._line(pf, "Label", p.get("label"), pc("label"), key=f"part{j}.label",
                       placeholder="optional: a name for this part")
            if kind == "scene":
                self._text(pf, "Staging", p.get("staging"), pc("staging"), key=f"part{j}.staging", lines=3)
            else:
                self._flags(pf, "Needs flags set", p.get("requires"), pc("requires"), key=f"part{j}.requires",
                            tip="This part shows only when every one of these flags is set")
                self._flags(pf, "Needs flags clear", p.get("requires_clear"), pc("requires_clear"),
                            key=f"part{j}.requires_clear", tip="This part shows only while every one is clear")

    def _act_form(self, lay, story, act_id) -> None:
        a = ed.find_act(story, act_id)
        form = self._form(lay)
        self._id_row(form, act_id, "act")

        def commit(key):
            return lambda value, typing: self.doc.edit(f"edit an act's {key}",
                                                       lambda s: ed.set_act(s, act_id, key, value),
                                                       gesture=("act", act_id, key) if typing else None)
        self._line(form, "Title", a.get("title"), commit("title"), key="title")
        self._line(form, "Note", a.get("note"), commit("note"), key="note")
        n = sum(1 for s in story.get("scene", []) if s.get("act") == act_id)
        lay.addWidget(widgets.caption(f"{n} scene(s) in this act. Move up and Move down under the outline reorder "
                                      "the acts; a scene's own Act field moves it to another."))

    def set_scale(self) -> None:
        self.refresh()


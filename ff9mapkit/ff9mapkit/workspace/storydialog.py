"""How the story of a campaign starts, as a dialog: who walks along, the room it begins in, and what a hub shows for it. What
the boxes hold and the file's text are :class:`ff9mapkit.editor.storystart.StoryStart`'s; the check on OK and the write are the
window's (``Workspace.on_story_start``)."""
from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QHBoxLayout, QLineEdit, QPushButton, QVBoxLayout, QWidget

from ..editor import forms
from . import widgets
from .forms_qt import _LinesBox, pick_beat


class StoryDialog(QDialog):
    """The boxes of a :class:`~ff9mapkit.editor.storystart.StoryStart`. ``boxes`` = ``{its key: the widget}``, ``values()``
    = what they hold now, ``footer`` = the layout for OK / Cancel."""

    def __init__(self, parent, palette, start):
        super().__init__(parent)
        self.setWindowTitle(f"How the story starts — {start.plan.name}")
        was, self.boxes = start.boxes(), {}
        form, self.footer = widgets.scrolling_form(self)
        if start.unread:
            form.addRow(widgets.notice(f"The hub does not use this yet: {start.unread}.", kind="warn"))

        def box(key, label, holds, said="", row=None):
            self.boxes[key] = holds
            form.addRow(label, row or holds)
            if said:
                form.addRow("", widgets.caption(said))
            return holds

        def about(signal, says, now):
            """A caption below what ``signal`` belongs to: ``says`` of the answer, and no row at all when that is empty."""
            cap = widgets.caption("")
            form.addRow("", cap)
            at = form.rowCount() - 1

            def show(answer):
                cap.setText(says(answer))
                form.setRowVisible(at, bool(cap.text()))
            signal.connect(show)
            show(now)

        name = box("name", "Name", QLineEdit(was["name"]))
        name.setPlaceholderText(start.plan.name)
        blurb = box("blurb", "Before it begins", _LinesBox(3, was["blurb"]))
        blurb.setPlaceholderText("What the hub says about the story. Empty: it begins at once.")
        blurb.setTabChangesFocus(True)
        room = box("room", "First room", QComboBox())
        room.addItems(start.rooms)
        room.setCurrentIndex(room.findText(was["room"]))
        about(room.currentTextChanged, start.room_sets, room.currentText())
        box("entrance", "Entrance", QLineEdit(was["entrance"]),
            "The entrance number the player comes in by. 0 is where the room puts them by itself.")
        box("party", "Party", QLineEdit(was["party"]),
            "Everybody who walks along, up to four, with commas between them. Zidane is only there if you name "
            "him.").setPlaceholderText("Zidane")

        beat, browse, row = QLineEdit(was["beat"]), QPushButton("Browse…"), QWidget()
        beat.setPlaceholderText("0")
        browse.setAccessibleName("Browse story beats")
        browse.clicked.connect(lambda _=False: self._pick(beat, palette))
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(beat, 1)
        lay.addWidget(browse)
        box("beat", "Story beat", beat, "How far the game's own story is: a number, or a place such as Dali. A story of your "
                                        "own can leave it empty.", row)
        about(beat.textChanged, forms.beat_words, beat.text())

        hub = QWidget()
        lay = QVBoxLayout(hub)
        lay.setContentsMargins(0, 0, 0, 0)
        go_on = widgets.option(QCheckBox("Continue where the player left off"),
                               "The hub takes them back to the room they left. Without this every visit starts from the "
                               "beginning" + (", and clears the original game's story flags, on which its rooms run. In a "
                                              "save with a normal game in it the hub asks first." if start.slice else "."), lay)
        again = widgets.option(QCheckBox("Offer to start over"),
                               "The hub shows Start over beside Continue. Items and gil stay with the player. So do levels, "
                               "unless the first room sets them.",
                               lay)
        go_on.setChecked(was["resume"])
        again.setChecked(was["start_over"])
        go_on.toggled.connect(again.setEnabled)
        again.setEnabled(go_on.isChecked())
        self.boxes.update(resume=go_on, start_over=again)
        form.addRow("In a hub", hub)
        if also := start.also():
            form.addRow("", widgets.caption(f"It also sets {also} at the start. Change those in {start.path.name}."))

    def _pick(self, beat, palette):
        if (got := pick_beat(self, beat.text(), palette)) is not None:
            beat.setText(got)

    def values(self) -> dict:
        b = self.boxes
        return {**{k: b[k].text() for k in ("name", "entrance", "party", "beat")}, "blurb": b["blurb"].toPlainText(),
                "room": b["room"].currentText(), "resume": b["resume"].isChecked(), "start_over": b["start_over"].isChecked()}

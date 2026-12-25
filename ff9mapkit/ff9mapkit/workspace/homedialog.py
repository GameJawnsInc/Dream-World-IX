"""Making a hub a home, as a dialog: what :mod:`ff9mapkit.journeyconvert` would change, to read before anything is written.
The write itself is the window's (``Workspace.on_make_home``)."""
from __future__ import annotations

import html
import re

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QPlainTextEdit, QVBoxLayout, QWidget

from .. import journeyconvert as _convert
from . import widgets

#: By what the file has to gain (:func:`ff9mapkit.journeyconvert.worth`): the button that opens the dialog, the dialog's
#: title, its first sentence, and what the window says when it is done.
OFFERS = {
    "home": ("Make this hub a home…",
             "Make this hub a home",
             "The hub will remember where the player left each story, and take them back there. How a story starts will be "
             "said in its own campaign.",
             "The hub is a home now."),
    "room": ("Give the hub its own room…",
             "Give the hub its own room",
             "The hub becomes a room that you can paint and furnish. It looks the same until you change it.",
             "The hub is a room of yours now."),
    # ... and what a hub that is one room can have besides, whatever else there is to do about it
    "rooms": ("Give the hub more rooms…",
              "Give the hub more rooms",
              "The hub becomes a campaign with the room it has now, and you can add more, such as the houses of a town. In each of "
              "them the player is at home.",
              "The hub is a campaign now. Open it to add rooms."),
}
#: Headings of the report that name a command, in the app's words.
_HEADINGS = {_convert.THEN: "What Check will say then"}


def why(what, manifest) -> str:
    """What there is to gain, for the page that has the button."""
    if what != "home":
        return "As a room of its own it can be painted and furnished like any other."
    who = "Some of its stories" if any(j.card is not None for j in manifest.journeys) else "Its stories"
    return f"{who} start from the beginning at every pick. A home remembers where the player left each one."


def _lines(says) -> str:
    """Sentences as a list whose second lines stand under the words, not under the dot. What is in backticks is code."""
    rows = "".join(f'<tr><td>•&nbsp;&nbsp;</td><td>{re.sub(r"`([^`]+)`", r"<code>\1</code>", html.escape(s, quote=False))}'
                   f'</td></tr>' for s in says)
    return f'<table cellspacing="0" cellpadding="1">{rows}</table>'


class HomeDialog(QDialog):
    """A :class:`~ff9mapkit.journeyconvert.Conversion` to agree to, or what stands in its way. ``footer`` = the layout for
    its buttons; ``ready`` = whether there is anything to agree to."""

    def __init__(self, parent, conv, what):
        super().__init__(parent)
        _button, title, lead, _done = OFFERS[what]
        self.conv, self.ready = conv, bool(conv.edits) and not conv.errors
        self.setWindowTitle(title)
        self.footer = QVBoxLayout(self)
        body = QWidget()
        body.setStyleSheet(widgets.TRANSPARENT)
        page = QVBoxLayout(body)
        page.setContentsMargins(0, 0, 0, 0)
        said = _convert.sections(conv)
        if conv.errors:                                  # first, because it is what there is to do
            page.addWidget(widgets.notice("This can't be done yet. Settle this first, then try again.", kind="error"))
            said.sort(key=lambda part: part[0] != _convert.FIRST)
        else:
            first = widgets.role_label(lead if conv.edits else "There is nothing to change.", "body")
            first.setWordWrap(True)
            page.addWidget(first)
        for heading, says in said:
            head = widgets.role_label(_HEADINGS.get(heading, heading), "cardtitle")
            head.setTextFormat(Qt.TextFormat.PlainText)      # a story's name is its author's
            page.addSpacing(8)
            page.addWidget(head)
            words = widgets.role_label(_lines(says), "body")
            words.setTextFormat(Qt.TextFormat.RichText)
            words.setWordWrap(True)
            words.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            page.addWidget(words)
        page.addStretch(1)
        self.footer.addWidget(widgets.ScrollBody(body), 1)

    def add_buttons(self, holder):
        """Put the window's OK / Cancel in the footer, in this dialog's words, with a button that shows the lines."""
        box = holder if isinstance(holder, QDialogButtonBox) else holder.findChild(QDialogButtonBox)
        if (ok := box.button(QDialogButtonBox.StandardButton.Ok)) is not None:
            ok.setText("Change these files")
        if self.conv.edits:
            box.addButton("Show every line…", QDialogButtonBox.ButtonRole.ActionRole).clicked.connect(self.show_lines)
        self.footer.addWidget(holder)

    def show_lines(self):
        """Every line that changes, file by file."""
        dlg = QDialog(self)
        dlg.setWindowTitle("Every line that changes")
        lay = QVBoxLayout(dlg)
        text = QPlainTextEdit(_convert.diff(self.conv).strip("\n"))
        text.setReadOnly(True)
        text.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        text.setAccessibleName("Every line that changes, file by file")
        lay.addWidget(text, 1)
        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        box.rejected.connect(dlg.reject)
        lay.addWidget(box)
        widgets.fit_dialog(dlg, ch=110, lines=30)
        widgets.exec_and_free(dlg)

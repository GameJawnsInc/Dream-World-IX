"""SAVE AS PREFAB from the World tab (overworld editor rung P6, studies/overworld-editor/PREFABS.md).

The Edit-the-map menu's last entry. A dialog lists the draft's applied steps (the recipe), each a checkbox: the ones
a prefab can hold (a base island or carried coast, then the forest, mountain and hill steps on it) are offered, the
rest greyed (an island whose coast the coast card shaped too: a prefab cannot carry it yet, ``prefab.SHAPED_COAST``).
The default ticks the LAST base step and the relief steps after it. A name and an optional note, then
``world-prefab NAME --save --from <draft> --steps ...`` runs as a job (THE CLI STAYS THE ORACLE: it composes the
steps with the prefab frame outside the install, fingerprints them at a clean site, proves them at a second, measures
the turns and appends the entry to your own catalog). The draft is only read. On success the Add-a-prefab card's
picker re-reads the catalog, and the new prefab is there, marked new until you walk it.
"""
from __future__ import annotations

import re
import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QLineEdit, QListWidget,
                               QVBoxLayout)

from . import widgets
from ..world.prefab import SHAPED_COAST, shaped

BASES = ("island", "transplant")
RELIEF = ("mountain", "forest", "hill")
#: How long a save takes, measured on a real composition (stage x3 + three turned stagings): the dialog says so.
SAVE_TIME = "about a minute or two"
#: An island whose coast the coast card shaped (rung C38) is not offered: the kit's Save refuses it in these words
#: (the step's tooltip), and the dialog's warning says their first half -- one line at 150%, so the window that was
#: fitted to it holds it (measured with gui_snap at 150%: two lines overpainted the list's last row).
SHAPED_TIP = SHAPED_COAST[0].upper() + SHAPED_COAST[1:] + "."
SHAPED_WHY = SHAPED_TIP.split(", or ")[0] + "."
#: The menu entry's note when the draft holds nothing the dialog offers (and no shaped island: that says SHAPED_WHY).
NOTHING = ("Nothing to save as a prefab yet: the draft needs an island or a carried coast (Add an island, Carry a "
           "coast), and the forest, mountain or hill on it.")


def offered(row) -> bool:
    return (row or {}).get("table") in BASES + RELIEF and not shaped(row)


def nothing_to_save(steps) -> str:
    """'' when the draft holds a step the dialog offers, else why the Save-as-prefab entry does not open it, in words
    the user can act on: a draft whose island the coast card shaped has an island, so it hears :data:`SHAPED_WHY`,
    not :data:`NOTHING`."""
    if any(offered(s["row"]) for s in steps):
        return ""
    return SHAPED_WHY if any(shaped(s["row"]) for s in steps) else NOTHING


def default_selection(steps) -> list:
    """The 0-based steps ticked by default: the last OFFERED base step and the relief steps after it (to the next
    base: the relief after a shaped island stands on that island, not this one)."""
    bases = [i for i, s in enumerate(steps) if s["row"].get("table") in BASES and offered(s["row"])]
    if not bases:
        return []
    b = bases[-1]
    out = [b]
    for i in range(b + 1, len(steps)):
        t = steps[i]["row"].get("table")
        if t in BASES:
            break
        if t in RELIEF:
            out.append(i)
    return out


def _base_before(steps, i):
    """The row of the last base step before step ``i`` (None: none)."""
    rows = [s["row"] for s in steps[:i] if s["row"].get("table") in BASES]
    return rows[-1] if rows else None


def why_not(steps, picked) -> str:
    """'' when ``picked`` (0-based, in order) is a composition a prefab can hold, else why not (in the user's words)."""
    if not picked:
        if any(shaped(s["row"]) for s in steps) and not any(
                s["row"].get("table") in BASES and offered(s["row"]) for s in steps):
            return SHAPED_WHY
        return "Tick the steps the prefab holds: an island or a carried coast, then the relief on it."
    rows = [steps[i]["row"] for i in sorted(picked)]
    if any(shaped(r) for r in rows):
        return SHAPED_WHY
    if rows[0].get("table") not in BASES:
        if shaped(_base_before(steps, sorted(picked)[0])):
            return SHAPED_WHY                  # (relief ticked alone, on the shaped island it stands on)
        return "The first ticked step must be the island or carried coast the relief stands on."
    if sum(1 for r in rows if r.get("table") in BASES) != 1:
        return "A prefab holds one island or carried coast."
    if any(r.get("table") not in RELIEF for r in rows[1:]):
        return "After the base, only forest, mountain and hill steps can ride along."
    return ""


def suggest_name(steps, picked, taken) -> str:
    """A free default name from the base's ground: ``desert-isle``, ``desert-isle-2`` ... ('' when nothing is ticked,
    or the first ticked step is not a base: there is no island or coast to name it by -- a mountain ticked alone
    was named ``desert-coast`` -- and the dialog's warning says what to tick)."""
    if not picked:
        return ""
    base = steps[sorted(picked)[0]]["row"]
    if base.get("table") not in BASES:
        return ""
    stem = (str(base.get("ground") or "grass") + ("-isle" if base.get("table") == "island" else "-coast")).lower()
    stem = re.sub(r"[^a-z0-9-]", "-", stem)
    name, n = stem, 2
    while name in taken:
        name, n = f"{stem}-{n}", n + 1
    return name


def save_argv(game, draft, name, picked, *, note="", turns=True, report=None) -> list:
    """The ``world-prefab --save`` job (1-based ``--steps``)."""
    argv = [sys.executable, "-m", "ff9mapkit", "--game", str(game), "world-prefab", str(name), "--save",
            "--from", str(draft), "--steps", ",".join(str(i + 1) for i in sorted(picked))]
    if note:
        argv.append("--note=" + " ".join(str(note).split()))      # (=: a note may start with '-')
    if not turns:
        argv.append("--no-turns")
    if report is not None:
        argv += ["--report-json", str(report)]
    return argv


class SavePrefabDialog(QDialog):
    """The steps to save, the name, a note, and whether to measure the turns. :meth:`result_value` after exec."""

    def __init__(self, steps, *, taken=(), parent=None):
        super().__init__(parent)
        self.setWindowTitle("Save as prefab")
        self._steps, self._taken = list(steps), set(taken)
        v = QVBoxLayout(self)
        intro = widgets.role_label("Freeze these steps as a prefab you can place anywhere it is lawful. It is built "
                                   "outside the install, held to itself at two sites and its turns measured: "
                                   f"{SAVE_TIME}. The draft is not changed.", "caption")
        intro.setWordWrap(True)
        v.addWidget(intro)
        self.list = QListWidget()
        self.list.setAccessibleName("Steps")
        pick = set(default_selection(self._steps))
        for i, s in enumerate(self._steps):            # C++-built rows: this dialog is freed (widgets.add_row)
            not_why = ("" if offered(s["row"]) else " (not part of a prefab yet)" if shaped(s["row"])
                       else " (not part of a prefab)")
            text = f"{i + 1}. {s.get('label') or s['row'].get('table')}{not_why}"
            if offered(s["row"]):
                widgets.add_row(self.list, text,
                                check=Qt.CheckState.Checked if i in pick else Qt.CheckState.Unchecked)
            else:
                widgets.add_row(self.list, text, enabled=False, tooltip=(
                    SHAPED_TIP if shaped(s["row"]) else
                    "A prefab holds an island or carried coast and the forest, mountain and hill on it."))
        # the MODEL's dataChanged, not itemChanged (which hands Python a wrapper of the row): a tick is a
        # data change, and itemChanged is only QListWidget re-emitting this very signal per item
        self.list.model().dataChanged.connect(lambda *_a: self._ticks_changed())
        v.addWidget(self.list, 1)
        v.addWidget(widgets.role_label("Name", "caption"))
        # The name FOLLOWS THE TICKS until the box holds something the dialog did not put there, or the user has
        # edited it: it was named once, at open, so ticking another island saved it under the first island's
        # ground. textEdited is the USER's edits only (typing, a paste, a cut -- emptying the box too); the
        # dialog's own setText never sets the flag.
        self._suggested = suggest_name(self._steps, sorted(pick), self._taken)
        self._user_named = False
        self.name_edit = QLineEdit(self._suggested)
        self.name_edit.setAccessibleName("Prefab name")
        self.name_edit.setToolTip("Lower-case letters, digits and hyphens: the name the catalog and recipes use.")
        self.name_edit.textChanged.connect(lambda _t: self._sync())
        self.name_edit.textEdited.connect(self._named_by_user)
        v.addWidget(self.name_edit)
        v.addWidget(widgets.role_label("Note (optional)", "caption"))
        self.note_edit = QLineEdit()
        self.note_edit.setAccessibleName("Note")
        v.addWidget(self.note_edit)
        self.turns_box = QCheckBox("Measure the quarter turns too")
        self.turns_box.setChecked(True)
        self.turns_box.setToolTip("Place each turn at a clean site and hold it to the land turned; the turns that pass "
                                  "are offered in the Add a prefab card.")
        v.addWidget(self.turns_box)
        self.why_lbl = widgets.role_label("", "caption")
        self.why_lbl.setWordWrap(True)
        self.why_lbl.setProperty("state", "warn")
        v.addWidget(self.why_lbl)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        v.addWidget(self.buttons)
        self._sync()                     # (first: a why shown at open is measured, not overpainted on the list)
        widgets.fit_dialog(self, ch=64, list_rows=min(10, max(4, len(self._steps))), lines=8)

    def picked(self) -> list:
        return [i for i in range(self.list.count())
                if self.list.item(i).flags() & Qt.ItemFlag.ItemIsUserCheckable
                and self.list.item(i).checkState() == Qt.CheckState.Checked]

    def problem(self) -> str:
        why = why_not(self._steps, self.picked())
        name = self.name_edit.text().strip()
        if not why and not re.match(r"^[a-z0-9][a-z0-9-]{1,47}$", name):
            why = "The name is lower-case letters, digits and hyphens, 2 to 48 of them."
        if not why and name in self._taken:
            why = f"A prefab named {name} is in the catalog already."
        return why

    def _named_by_user(self, _text):
        self._user_named = True

    def _ticks_changed(self):
        """A tick moved: re-suggest the name while the box holds what the dialog put there (the last suggestion,
        or nothing) AND the user has not edited it -- whatever they left there (a name, or a box they emptied on
        purpose) is theirs and stays."""
        if not self._user_named and self.name_edit.text().strip() in ("", self._suggested):
            self._suggested = suggest_name(self._steps, self.picked(), self._taken)
            self.name_edit.setText(self._suggested)   # (textChanged -> _sync)
        self._sync()

    def _sync(self):
        why = self.problem()
        self.why_lbl.setText(why)
        self.why_lbl.setVisible(bool(why))
        self.buttons.button(QDialogButtonBox.StandardButton.Save).setEnabled(not why)

    def result_value(self):
        """``{"name", "picked" (0-based), "note", "turns"}``."""
        return {"name": self.name_edit.text().strip(), "picked": self.picked(), "note": self.note_edit.text().strip(),
                "turns": self.turns_box.isChecked()}


def ask_save(parent, steps, taken):
    """The dialog, modal; its :meth:`SavePrefabDialog.result_value` or None (cancelled)."""
    dlg = SavePrefabDialog(steps, taken=taken, parent=parent)
    return widgets.exec_and_free(dlg, dlg.result_value)

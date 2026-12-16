"""VEHICLE HANDLING from the World tab (rung C43): how each vehicle moves on the world map.

The Edit-the-map menu's "Vehicle handling…" entry. A dialog, not a map card: the handling is one table for the
whole world (the folder's ``StreamingAssets/Data/World/TransportControls.csv``), which stock Memoria reads at every
world-map load. Pick a vehicle; its speed, turning, climb, random battles, the ground it goes on and its music show
as the game reads them, each control only where the game reads that value for that vehicle (``world.handling``'s
laws: turning for the boat and the flyers, climb for the flyers, random battles switched on only on the ground, the
ground only gained and only on the ground, no music for the party on foot or the Invincible). Every change is said
back in words as you make it, through ``world.handling.plan`` -- the same planner ``world-handling`` runs, so a value
the laws refuse is refused here in the same words.

THIS DIALOG DOES NOT WRITE A DRAFT: **Apply** writes the folder's table after a confirmation that says so, **Back to
the game's own** puts the picked vehicle back, **All back** takes the folder's table out. No relaunch: the next
world-map load takes it.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout, QMessageBox, QPushButton,
                               QSpinBox, QVBoxLayout)

from . import widgets
from ..world import handling as H


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


class HandlingDialog(QDialog):
    """The vehicle table of one folder. ``confirm(title, text) -> bool`` asks before a write (a test passes its own)."""

    def __init__(self, folder, game, *, parent=None, confirm=None):
        super().__init__(parent)
        self.setWindowTitle("Vehicle handling")
        self.folder, self.game = str(folder), game
        self._confirm = confirm
        self._loading = False
        v = QVBoxLayout(self)
        intro = widgets.role_label(
            f"How each vehicle moves on the world map. Written into {Path(self.folder).name}'s vehicle table, which "
            "the game reads at every world-map load: no relaunch, and not a draft.", "caption")
        intro.setWordWrap(True)
        v.addWidget(intro)
        self.vehicle_box = QComboBox()
        self.vehicle_box.setAccessibleName("Vehicle")
        for mode, _key, words in H.VEHICLES:
            self.vehicle_box.addItem(_cap(words), mode)
        self.vehicle_box.currentIndexChanged.connect(lambda _i: self._load())
        v.addWidget(self.vehicle_box)
        self.now_lbl = widgets.role_label("", "caption")
        self.now_lbl.setWordWrap(True)
        v.addWidget(self.now_lbl)
        form = QFormLayout()
        self.speed_spin = QSpinBox()
        self.speed_spin.setAccessibleName("Speed")
        self.turn_spin = QSpinBox()
        self.turn_spin.setRange(1, 255)
        self.turn_spin.setAccessibleName("Turning")
        self.turn_spin.setToolTip("How fast it turns (the boat and the flyers: on foot and on a chocobo the party "
                                  "turns toward the stick at the game's own rate).")
        self.climb_spin = QSpinBox()
        self.climb_spin.setRange(1, 255)
        self.climb_spin.setAccessibleName("Climb")
        self.climb_spin.setToolTip("How fast it climbs and dives (the flyers). The game's ceiling still holds.")
        self.battles_box = QCheckBox("Random battles")
        self.ground_box = QComboBox()
        self.ground_box.setAccessibleName("Ground")
        self.music_box = QComboBox()
        self.music_box.setAccessibleName("Music")
        for i, name in enumerate(H.SONGS):
            self.music_box.addItem(_cap(name), i)
        form.addRow("Speed", self.speed_spin)
        form.addRow("Turning", self.turn_spin)
        form.addRow("Climb", self.climb_spin)
        form.addRow("", self.battles_box)
        form.addRow("Goes", self.ground_box)
        form.addRow("Music", self.music_box)
        self.form = form
        v.addLayout(form)
        for w in (self.speed_spin, self.turn_spin, self.climb_spin):
            w.valueChanged.connect(lambda _v: self._changed())
        self.battles_box.toggled.connect(lambda _b: self._changed())
        self.ground_box.currentIndexChanged.connect(lambda _i: self._changed())
        self.music_box.currentIndexChanged.connect(lambda _i: self._changed())
        self.why_lbl = widgets.role_label("", "caption")
        self.why_lbl.setWordWrap(True)
        v.addWidget(self.why_lbl)
        row = QHBoxLayout()
        self.apply_btn = QPushButton("Apply")
        self.apply_btn.setToolTip("Write this vehicle's handling into the folder's vehicle table (world-handling): the "
                                  "game reads it at every world-map load. It asks first.")
        self.apply_btn.clicked.connect(self._apply)
        self.reset_btn = QPushButton("Back to the game's own")
        self.reset_btn.setProperty("role", "quiet")
        self.reset_btn.setToolTip("Put this vehicle back to the game's own handling (world-handling --reset).")
        self.reset_btn.clicked.connect(self._reset)
        self.reset_all_btn = QPushButton("All back")
        self.reset_all_btn.setProperty("role", "quiet")
        self.reset_all_btn.setToolTip("Every vehicle back to the game's own: the folder's vehicle table goes "
                                      "(world-handling --reset-all).")
        self.reset_all_btn.clicked.connect(self._reset_all)
        close = QPushButton("Close")
        close.clicked.connect(self.reject)
        for b in (self.apply_btn, self.reset_btn, self.reset_all_btn):
            row.addWidget(b)
        row.addStretch(1)
        row.addWidget(close)
        v.addLayout(row)
        self._cur = None
        self._read()
        self._load()

    # -- reading --
    def _read(self):
        try:
            self._cur = H.current(self.folder, game=self.game)
            self._why = None
        except (H.HandlingRefused, ValueError, OSError) as e:
            self._cur, self._why = None, str(e)

    def mode(self) -> int:
        return int(self.vehicle_box.currentData())

    def _load(self):
        """Fill the controls from the table the game reads, for the picked vehicle."""
        self._loading = True
        try:
            if self._cur is None:
                for w in (self.speed_spin, self.turn_spin, self.climb_spin, self.battles_box, self.ground_box,
                          self.music_box, self.apply_btn, self.reset_btn, self.reset_all_btn):
                    w.setEnabled(False)
                self.now_lbl.setText("")
                self._say(self._why or "The vehicle table does not read.", "error")
                return
            m = self.mode()
            d, base = self._cur["rows"][m], self._cur["base"]
            t = base.rows[m].type
            top = H.SPEED_TOP[t]
            self.speed_spin.setRange(1, max(top, d["speed"]))
            self.speed_spin.setValue(d["speed"])
            self.speed_spin.setToolTip(f"The game's own: {d['stock_speed']}. At most {top}: {H.SPEED_WHY[t]}.")
            self.turn_spin.setValue(max(1, self._cur["table"].rows[m].get("speed_rotation")))
            self.climb_spin.setValue(max(1, self._cur["table"].rows[m].get("speed_updown")))
            self._show(self.turn_spin, t in (1, 2))
            self._show(self.climb_spin, t == 1)
            self.battles_box.setChecked(d["battles"])
            self.battles_box.setEnabled(t == 0 or d["battles"])
            self.battles_box.setToolTip("Random battles while travelling this way." + (
                "" if t == 0 else " Only off: a world battle at sea or in the air has not been measured."))
            self.ground_box.clear()
            offer = H.grounds_for(m, base)
            words = {k: w for k, _, w in H.GROUNDS}
            for k in offer:
                self.ground_box.addItem(_cap(words[k]), k)
            if d["ground"] not in offer and d["ground"] is not None:
                self.ground_box.addItem(_cap(words[d["ground"]]), d["ground"])
            ix = self.ground_box.findData(d["ground"])
            self.ground_box.setCurrentIndex(max(ix, 0))
            self.ground_box.setEnabled(len(offer) > 1)
            self.ground_box.setToolTip("Where it goes, as another vehicle goes. On foot and on a chocobo it may "
                                       "gain ground, never lose it; the boat and the flyers keep their own.")
            fixed = m in H.MUSIC_SET_BY_ENGINE
            self.music_box.setCurrentIndex(0 if fixed else min(d["music"], len(H.SONGS) - 1))
            self._show(self.music_box, not fixed)          # the engine sets walking's and the Invincible's itself
            self.music_box.setToolTip("The song while travelling this way.")
            above = self._cur["standing"]["above"]
            self.apply_btn.setEnabled(not above)
            self.reset_btn.setEnabled(not above and bool(d["changed"]))
            self.reset_all_btn.setEnabled(not above and self._cur["standing"]["mine"].is_file())
            self.now_lbl.setText("Now: " + H.say(d) + ".")
            if above:
                self._say(f"{above[0].parents[3].name} loads before {Path(self.folder).name} and has its own vehicle "
                          "table: the game reads that one, so nothing here can change it.", "warn")
            else:
                self._say("", "")
        finally:
            self._loading = False

    def _show(self, w, on: bool):
        w.setVisible(on)
        lbl = self.form.labelForField(w)
        if lbl is not None:
            lbl.setVisible(on)

    # -- the edit --
    def edit(self) -> dict:
        """The picked vehicle's controls that differ from the table the game reads now."""
        m = self.mode()
        d = self._cur["rows"][m]
        row = self._cur["table"].rows[m]
        t = self._cur["base"].rows[m].type
        e = {}
        if self.speed_spin.value() != d["speed"]:
            e["speed"] = self.speed_spin.value()
        if t in (1, 2) and self.turn_spin.value() != row.get("speed_rotation"):
            e["turn"] = self.turn_spin.value()
        if t == 1 and self.climb_spin.value() != row.get("speed_updown"):
            e["climb"] = self.climb_spin.value()
        if self.battles_box.isChecked() != d["battles"]:
            e["battles"] = self.battles_box.isChecked()
        g = self.ground_box.currentData()
        if g is not None and g != d["ground"]:
            e["ground"] = g
        if m not in H.MUSIC_SET_BY_ENGINE and self.music_box.currentData() != d["music"]:
            e["music"] = self.music_box.currentData()
        return e

    def _changed(self):
        if self._loading or self._cur is None:
            return
        e = self.edit()
        if not e:
            self._say("", "")
            return
        try:
            p = H.plan(self.folder, game=self.game, edits={self.mode(): e})
        except H.HandlingRefused as err:
            self._say(str(err), "warn")
            self.apply_btn.setEnabled(False)
            return
        self.apply_btn.setEnabled(not self._cur["standing"]["above"])
        self._say("Apply: " + H.say(p["rows"][self.mode()]) + ".", "ok")

    def _say(self, text: str, state: str):
        self.why_lbl.setText(text)
        widgets.set_state(self.why_lbl, state)

    def _ask(self, title: str, text: str) -> bool:
        if self._confirm is not None:
            return bool(self._confirm(title, text))
        return QMessageBox.question(self, title, text) == QMessageBox.StandardButton.Yes

    def _write(self, title, text, **kw):
        if not self._ask(title, text):
            return None
        try:
            out = H.put(self.folder, game=self.game, **kw)
        except (H.HandlingRefused, ValueError, OSError) as e:
            self._say(str(e), "error")
            return None
        m = self.mode()
        self._read()
        self._load()
        done = {"written": "Written", "deleted": "Every vehicle is the game's own again: the folder's table is gone",
                "unchanged": "Nothing changed", "none": "Nothing to write"}[out["done"]]
        self._say(f"{done}. The next world-map load takes it." + (
            f" The table that was there is kept as {Path(out['backup']).name}." if out["backup"] else ""), "ok")
        self.vehicle_box.setCurrentIndex(self.vehicle_box.findData(m))
        return out

    def _apply(self):
        e = self.edit()
        if not e:
            self._say("Nothing to apply: change a value first.", "")
            return None
        name = H.vehicle_words(self.mode())
        return self._write("Change the vehicle handling?",
                           f"Write {name}'s handling into {Path(self.folder).name}'s vehicle table? This is the folder "
                           "itself, not a draft; the game reads it at the next world-map load.",
                           edits={self.mode(): e})

    def _reset(self):
        name = H.vehicle_words(self.mode())
        return self._write("Back to the game's own?", f"Put {name} back to the game's own handling in "
                                                      f"{Path(self.folder).name}?", reset=[self.mode()])

    def _reset_all(self):
        return self._write("Every vehicle back?", f"Take {Path(self.folder).name}'s vehicle table out, so every "
                                                  "vehicle handles as the game's own?", reset_all=True)


def ask_handling(parent, folder, game, *, confirm=None):
    """The dialog, modal; it writes through its own buttons."""
    dlg = HandlingDialog(folder, game, parent=parent, confirm=confirm)
    return widgets.exec_and_free(dlg)

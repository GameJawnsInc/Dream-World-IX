"""Qt save-editor documents for the Workspace (Phase 5b) -- the cross-cutting STATE layer.

A save isn't tied to a campaign/field; it's the player's story + inventory state. This module hosts the
Qt documents that read/EDIT it, reusing the kit's tk-free save backends verbatim (the same code the
tkinter ``ff9_storystate`` / ``ff9_items`` apps call):

  * :class:`StoryStateDoc` -- ScenarioCounter + story flags (``save.inspect`` / ``flags.render_report`` /
    ``flags.diff_reports`` / ``save.apply_story_edit``). Inspect / Diff / Edit, BACKUP-guarded +
    reserved-region-refused (the edit path shares the CLI's guards). (5b-i)

Editing the encrypted ``SavedData_ww.dat`` needs pycryptodome; inspect/diff also read a Memoria
plaintext extra-save or an exported save JSON. Provenance-clean: only the user's own save, only on Apply.
"""

from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPlainTextEdit,
    QPushButton, QSplitter, QTabWidget, QVBoxLayout, QWidget,
)

from .. import flags as _flags
from .. import save as _save
from .. import save_items as _si
from . import widgets
from .widgets import PlaceholderListWidget, section


class StoryStateDoc(QWidget):
    """Inspect / Diff / EDIT a save's gEventGlobal story state (ScenarioCounter + story bits)."""

    def __init__(self, palette, output=None):
        super().__init__()
        self.pal = palette
        self._output = output      # an output sink callable(text); None = an in-pane console (standalone)
        self.reports = []          # [(label, SaveReport)] for the loaded save (A)
        self.blocks = []           # editable block per report (None unless an encrypted .dat)
        self.path = ""
        self.flag_names = {}       # {absolute bit: authored [[flag]] name} from the OPEN project (annotation only)
        self.reports_b = []        # the compare-against save (B)
        self._undo_backups = []    # the .bak(s) from an Apply THIS session on THIS file (empty == undo disabled)
        self._undo_path = ""       # the path those backups belong to (undo greys out when a different file loads)

        v = QVBoxLayout(self)
        bar = QHBoxLayout()
        self.open_btn = QPushButton("Open Save…")
        self.open_btn.clicked.connect(self.browse)
        self.path_lbl = QLabel("No save loaded.")
        self.path_lbl.setProperty("role", "muted")
        bar.addWidget(self.open_btn)
        bar.addWidget(self.path_lbl, 1)
        v.addLayout(bar)

        split = QSplitter(Qt.Horizontal)
        v.addWidget(split, 1)
        self.slots = PlaceholderListWidget("Open a save (above) to list its slots here.", palette["muted"])
        self.slots.setAccessibleName("Save slots")
        self.slots.currentRowChanged.connect(lambda _r: self._on_slot())
        split.addWidget(self.slots)

        self.tabs = QTabWidget()
        self.inspect = QPlainTextEdit()
        self.inspect.setReadOnly(True)
        self.inspect.setAccessibleName("Save slot details")
        self.inspect.setPlaceholderText("Select a save slot on the left to read its story beat and "
                                        "story flags.")
        self.tabs.addTab(self.inspect, "Inspect")
        self.tabs.addTab(self._build_diff(), "Diff")
        self.tabs.addTab(self._build_edit(), "Edit")
        split.addWidget(self.tabs)
        split.setSizes([240, 620])

        self.status = QLabel("Open a save file (the game's SavedData_ww.dat) to read or edit its story state.")
        self.status.setProperty("role", "muted")
        v.addWidget(self.status)

    def _show_output(self, text):
        """Preview/Apply console output -> the workspace's bottom panel when docked, else the in-pane box."""
        if self._output is not None:
            self._output(text)
        elif getattr(self, "edit_txt", None) is not None:
            self.edit_txt.setPlainText(text)

    # ---- view scaffolding ----
    def _build_diff(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        row = QHBoxLayout()
        row.addWidget(QLabel("Compare A against B:"))
        self.b_btn = QPushButton("Open B…")
        self.b_btn.clicked.connect(self.browse_b)
        row.addWidget(self.b_btn)
        row.addWidget(QLabel("B slot:"))
        self.b_slot = QComboBox()
        row.addWidget(self.b_slot)
        cmp_btn = QPushButton("Compare  A → B")
        cmp_btn.clicked.connect(self._compare)
        row.addWidget(cmp_btn)
        row.addStretch(1)
        lay.addLayout(row)
        self.diff_txt = QPlainTextEdit()
        self.diff_txt.setReadOnly(True)
        self.diff_txt.setAccessibleName("Save comparison")
        self.diff_txt.setPlaceholderText("Compare two slots of this save, or a slot against a second save (B) opened above, to see which story flags and story beat changed.")
        lay.addWidget(self.diff_txt, 1)
        return page

    def _build_edit(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        self.edit_target = QLabel("(no save selected)")
        self.edit_target.setProperty("role", "muted")
        self.edit_target.setWordWrap(True)
        lay.addWidget(self.edit_target)
        for label, attr, hint in (
                ("Story beat:", "sc_var", 'a number or a place name (e.g. "Ice Cavern")'),
                ("Set flags:", "set_var", "flag numbers or the project's flag names (yours start at 8712)"),
                ("Clear flags:", "clear_var", "flag numbers or the project's flag names")):
            row = QHBoxLayout()
            row.addWidget(QLabel(label))
            le = QLineEdit()
            setattr(self, attr, le)
            row.addWidget(le, 1)
            h = widgets.caption(hint)
            row.addWidget(h)
            lay.addLayout(row)
        # Overworld position: an actor picker (player / chocobo) + an X,Z field. The per-actor array in
        # gEventGlobal (player @ record 0, Choco @ record 1) -- OVERWORLD saves only, relocate to a walkable spot.
        wrow = QHBoxLayout()
        wrow.addWidget(QLabel("Overworld pos:"))
        self.world_actor_combo = QComboBox()
        self.world_actor_combo.addItems(list(_save.WORLD_ACTORS))
        self.world_actor_combo.currentTextChanged.connect(lambda _t: self._refresh_worldpos_hint())
        wrow.addWidget(self.world_actor_combo)
        self.worldpos_var = QLineEdit()
        wrow.addWidget(self.worldpos_var, 1)
        wh = widgets.caption("X,Z, e.g. 272,-1142 — only for a save made on the world map; pick a walkable spot")
        wrow.addWidget(wh)
        lay.addLayout(wrow)
        btns = QHBoxLayout()
        self.preview_btn = QPushButton("Preview")
        self.preview_btn.clicked.connect(self._preview)
        self.apply_btn = QPushButton("Apply  (backup + write)")
        self.apply_btn.setObjectName("accent")
        self.apply_btn.clicked.connect(self._apply)
        self.undo_btn = QPushButton("Undo last edit (restore backup)")
        self.undo_btn.setEnabled(False)                    # only after an Apply this session on this file
        self.undo_btn.setToolTip("Restore this save from the .bak written before your last Apply this session.")
        self.undo_btn.clicked.connect(self._restore)
        btns.addWidget(self.preview_btn)
        btns.addWidget(self.apply_btn)
        btns.addWidget(self.undo_btn)
        btns.addStretch(1)
        lay.addLayout(btns)
        self._no_edit_target()                   # nothing loaded: Preview / Apply have nothing to act on
        if self._output is None:                 # standalone: an in-pane console; docked -> the bottom panel
            self.edit_txt = QPlainTextEdit()
            self.edit_txt.setReadOnly(True)
            self.edit_txt.setAccessibleName("Save editor")
            lay.addWidget(self.edit_txt, 1)
        return page

    def _no_edit_target(self):
        """No slot to edit: the Edit page says so and Preview / Apply are off. They used to stay enabled
        after a failed load and do nothing at all (``_target_block`` is None) -- a button that ignores a
        click reads as a broken app."""
        self.edit_target.setText("(no save selected)")
        self.preview_btn.setEnabled(False)
        self.apply_btn.setEnabled(False)

    # ---- loading (A) ----
    def browse(self):
        from PySide6.QtWidgets import QFileDialog
        f, _ = QFileDialog.getOpenFileName(self, "Pick a save (SavedData_ww.dat / extra-save / JSON)",
                                           _save.default_save_dir() or "",
                                           "FF9 save (*.dat);;Save JSON / Base64 (*.json *.txt);;All files (*)")
        if f:
            self.load(f)

    def crumb_label(self):
        """A short 'you are editing X' label for the breadcrumb when the Story State tab is active."""
        return os.path.basename(self.path) if self.path else "no save loaded"

    def set_flag_names(self, names):
        """Push the OPEN project's ``{absolute bit: authored [[flag]] name}`` map (the shell builds it) so the
        Inspect/Diff views label custom-band bits with the modder's names. Re-renders the current slot so an
        already-open save picks up a newly-opened project. Empty == no annotation (the doc stands alone)."""
        self.flag_names = dict(names or {})
        if self.reports:
            self._on_slot()

    def load(self, path, select=0) -> bool:
        try:
            self.reports = _save.inspect(path)
        except Exception as e:                            # noqa: BLE001
            self.reports, self.blocks, self.path = [], [], ""
            self.slots.clear()
            self.inspect.setPlainText(f"Could not read story state from:\n{path}\n\n{e}\n\n"
                                      "(An encrypted SavedData_ww.dat needs pycryptodome.)")
            self.status.setText("no story state decoded")
            # Nothing is loaded now, so nothing may still look loaded: the bar named the OLD file and the
            # Edit page its slot, over buttons that did nothing. The undo belongs to a file not shown; its
            # backups are kept, so re-opening that file re-arms it.
            self.path_lbl.setText(f"Could not read {os.path.basename(path)} — no save loaded.")
            self._no_edit_target()
            self.undo_btn.setEnabled(False)
            self._refresh_b_slots()                       # the Diff tab's "B slot" listed the old file's slots
            self.worldpos_var.setPlaceholderText("")      # "current X,Z" was the old file's actor (clear() above
            self.diff_txt.clear()                         # runs _on_slot at row -1, which returns early), and the
            return False                                  # last comparison was of the old file's slots
        self.path = path
        if os.path.abspath(path) != os.path.abspath(self._undo_path or ""):
            self._undo_backups = []                        # a DIFFERENT file loaded -> the undo no longer applies
        self._update_undo_enabled()
        self.blocks = self._editable_blocks(path, len(self.reports))
        self.path_lbl.setText(str(path))
        self.slots.clear()
        self._no_edit_target()                            # the selected slot (below) re-targets it, if any
        for label, rep in self.reports:
            beat = rep.milestone[1] if rep.milestone else "(pre-story)"
            self.slots.addItem(f"{label}  —  SC {rep.scenario_counter} · {beat}")
        ro = "" if any(b is not None for b in self.blocks) else \
            "  (read-only: editing needs the encrypted SavedData_ww.dat + pycryptodome)"
        self.status.setText(f"{len(self.reports)} populated save(s){ro}")
        self._refresh_b_slots()
        if self.reports:
            self.slots.setCurrentRow(select if 0 <= select < len(self.reports) else 0)
        return True

    @staticmethod
    def _editable_blocks(path, n):
        try:
            pops = _save.FF9Save.load(path).populated()
        except Exception:                                 # noqa: BLE001 -- not an encrypted .dat / no crypto
            return [None] * n
        return [p.block for p in pops] if len(pops) == n else [None] * n

    def _refresh_b_slots(self):
        reps = self.reports_b or self.reports
        self.b_slot.clear()
        for i, (label, rep) in enumerate(reps):
            self.b_slot.addItem(f"{i}: {label} (beat {rep.scenario_counter})", i)

    def _on_slot(self):
        i = self.slots.currentRow()
        if not (0 <= i < len(self.reports)):
            return
        label, rep = self.reports[i]
        self.inspect.setPlainText(f"{label}\n\n" + _flags.render_report(rep, names=self.flag_names))
        blk = self.blocks[i] if i < len(self.blocks) else None
        if blk is None:
            self.edit_target.setText("Read only: this file can't be edited here. Open the game's SavedData_ww.dat to edit.")
            self.preview_btn.setEnabled(False)
            self.apply_btn.setEnabled(False)
        else:
            self.edit_target.setText(f"Editing: {label}. A backup (.bak) is written before any change; flags the game "
                                     "reserves are refused.")
            self.preview_btn.setEnabled(True)
            self.apply_btn.setEnabled(True)
        self._refresh_worldpos_hint()                      # greyed 'current X,Z' for the selected actor

    # ---- diff (B) ----
    def browse_b(self):
        from PySide6.QtWidgets import QFileDialog
        f, _ = QFileDialog.getOpenFileName(self, "Pick the second save (B)", _save.default_save_dir() or "",
                                           "FF9 save (*.dat);;Save JSON / Base64 (*.json *.txt);;All files (*)")
        if not f:
            return
        try:
            self.reports_b = _save.inspect(f)
        except Exception as e:                            # noqa: BLE001
            self.reports_b = []
            self.diff_txt.setPlainText(f"Could not read save B:\n{f}\n\n{e}")
            return
        self._refresh_b_slots()
        self.status.setText(f"B: {len(self.reports_b)} populated save(s) — pick a B slot, then Compare")

    def _compare(self):
        i = self.slots.currentRow()
        if not (0 <= i < len(self.reports)):
            self.diff_txt.setPlainText("Select a save on the left (A) first.")
            return
        reps_b = self.reports_b or self.reports           # no B file -> compare two slots of A
        j = self.b_slot.currentData()
        j = j if isinstance(j, int) else 0
        if not 0 <= j < len(reps_b):
            self.diff_txt.setPlainText(f"B slot {j} out of range (B has {len(reps_b)}).")
            return
        (la, ra), (lb, rb) = self.reports[i], reps_b[j]
        self.diff_txt.setPlainText(f"A: {la}\nB: {lb}\n\n"
                                   + _flags.render_diff(_flags.diff_reports(ra, rb), names=self.flag_names))

    # ---- edit (write) ----
    def _confirm(self, detail) -> bool:
        """The Apply confirm gate (a method so the smoke can stub it). True == the user said Yes."""
        return QMessageBox.question(
            self, "Apply save edit?",
            "This edits your REAL save (a timestamped .bak is written first):\n\n"
            + detail + "\n\nProceed?") == QMessageBox.StandardButton.Yes

    def _flag_name_map(self):
        """``({normalised name: bit}, {normalised name: {bits}})`` -- :attr:`flag_names` turned round, so
        Set / Clear flags take the OPEN project's own names. ``resolve`` was handed ``{}`` here, so the very
        names the Inspect view printed beside each bit were refused as unknown. An ``<ambiguous: a / b>``
        label is two names on ONE bit, so each of them resolves to it (``label_names``); a name on two bits
        goes in the second dict, so typing it is refused BY NAME rather than silently picking one bit of a
        real save."""
        names, clash = {}, {}
        for bit, label in (self.flag_names or {}).items():
            for name in _flags.label_names(label):
                key = _flags._norm(name)                    # resolve() looks the typed name up normalised
                if not key:
                    continue
                if key in clash:
                    clash[key].add(bit)
                elif key in names and names[key] != bit:
                    clash[key] = {names.pop(key), bit}
                else:
                    names[key] = bit
        return names, clash

    def _parse_bits(self, s):
        names, clash = self._flag_name_map()
        out = []
        for t in (s or "").replace(";", ",").split(","):
            t = t.strip()
            if not t:
                continue
            bits = None if t.lstrip("-").isdigit() else clash.get(_flags._norm(t))
            if bits:
                raise ValueError(f"flag name {t!r} names more than one bit in the open project "
                                 f"({', '.join(str(b) for b in sorted(bits))}) -- type the bit number instead")
            out.append(_flags.resolve(t, names))
        return out

    @staticmethod
    def _parse_worldpos(s):
        """'X,Z' -> (x, z) floats (either blank = keep that axis); '' -> (None, None). Raises on a bad shape."""
        s = (s or "").strip()
        if not s:
            return None, None
        parts = [p.strip() for p in s.split(",")]
        if len(parts) != 2:
            raise ValueError("Overworld X,Z must be two comma-separated numbers (e.g. 272,-1142)")
        return (float(parts[0]) if parts[0] else None, float(parts[1]) if parts[1] else None)

    def _edit_args(self):
        sc = self.sc_var.text().strip()
        wx, wz = self._parse_worldpos(self.worldpos_var.text())
        actor = self.world_actor_combo.currentText() if hasattr(self, "world_actor_combo") else "player"
        return (_flags.resolve_scenario(sc) if sc else None,
                self._parse_bits(self.set_var.text()), self._parse_bits(self.clear_var.text()), wx, wz, actor)

    def _block_geg(self, blk):
        """The gEventGlobal for a block as the GAME loads it (extra-preferred), or None. Used only to show the
        current overworld position as a hint -- read failures are non-fatal."""
        try:
            extra = _save.extra_file_path(self.path, blk)
            if extra and os.path.exists(extra):
                g = _save.read_extra_gEventGlobal(extra)
                if g is not None:
                    return g
            return _save.FF9Save.load(self.path).gEventGlobal(blk)
        except Exception:                                 # noqa: BLE001
            return None

    def _refresh_worldpos_hint(self):
        """Set the X,Z placeholder to the SELECTED actor's current spot (greyed hint; blank field = keep). Runs
        on slot change + actor-combo change. Only meaningful for an overworld save (silent no-op otherwise)."""
        i = self.slots.currentRow()
        blk = self.blocks[i] if (0 <= i < len(self.blocks)) else None
        actor = self.world_actor_combo.currentText() if hasattr(self, "world_actor_combo") else "player"
        g = self._block_geg(blk) if blk is not None else None
        if g is not None:
            try:
                x, z = _save.decode_world_position(g, actor)
                self.worldpos_var.setPlaceholderText(f"current {x:.0f},{z:.0f}  (overworld saves only; blank = keep)")
                return
            except (ValueError, IndexError):
                pass
        self.worldpos_var.setPlaceholderText("")

    def _target_block(self):
        i = self.slots.currentRow()
        return self.blocks[i] if (0 <= i < len(self.blocks)) else None

    def _preview(self):
        blk = self._target_block()
        if blk is None:
            return
        try:
            scenario, setb, clrb, wx, wz, wactor = self._edit_args()
            res = _save.apply_story_edit(self.path, block=blk, scenario=scenario, set_flags=setb, clear_flags=clrb,
                                         world_x=wx, world_z=wz, world_actor=wactor, dry_run=True)
        except (ValueError, IndexError) as e:
            self._show_output(f"Cannot apply:\n  {e}")
            return
        if not res["notes"]:
            self._show_output("Nothing to change — set a Scenario / Set flags / Clear flags / Overworld X,Z.")
            return
        body = "PREVIEW (nothing written yet):\n" + "\n".join(f"  - {n}" for n in res["notes"])
        if res["extra"]:
            body += "\n\n  (a Memoria extra-save is present and will be patched too)"
        self._show_output(body)

    def _apply(self):
        blk = self._target_block()
        if blk is None:
            return
        try:
            scenario, setb, clrb, wx, wz, wactor = self._edit_args()
            preview = _save.apply_story_edit(self.path, block=blk, scenario=scenario, set_flags=setb, clear_flags=clrb,
                                             world_x=wx, world_z=wz, world_actor=wactor, dry_run=True)
        except (ValueError, IndexError) as e:
            self._show_output(f"Cannot apply:\n  {e}")
            return
        if not preview["notes"]:
            self._show_output("Nothing to change.")
            return
        if not self._confirm("\n".join(preview["notes"])):
            self._show_output("Cancelled — nothing written.")
            return
        try:
            res = _save.apply_story_edit(self.path, block=blk, scenario=scenario, set_flags=setb, clear_flags=clrb,
                                         world_x=wx, world_z=wz, world_actor=wactor)
        except Exception as e:                            # noqa: BLE001
            self._show_output(f"Write failed:\n  {e}")
            return
        msg = ["APPLIED — your save was edited:"] + [f"  - {n}" for n in res["notes"]]
        msg += [f"  backed up -> {os.path.basename(b)}" for b in res["backups"]]
        if res["extra"]:
            msg.append("  [OK] Memoria extra-save patched + verified — this IS the gEventGlobal the game loads."
                       if res.get("extra_patched") else
                       "  [WARN] a Memoria extra-save is present but could NOT be verified-patched.")
        else:
            msg.append("  (no Memoria extra-save for this slot — the main save block governs)")
        msg.append("\nReload the save in-game to see it.")
        self._undo_backups = list(res["backups"])          # arm 'Undo last edit' for THIS file this session
        self._undo_path = self.path
        self._show_output("\n".join(msg))
        self.status.setText("save edited (backup written) — reload it in-game")
        self.load(self.path, select=self.slots.currentRow())   # refresh, KEEPING the edited slot selected (undo kept)
        self._update_undo_enabled()

    def _update_undo_enabled(self):
        if hasattr(self, "undo_btn"):
            self.undo_btn.setEnabled(bool(self._undo_backups))

    def _restore(self):
        """Copy the pre-edit .bak(s) back over the save (confirm-gated, reuse the Apply confirm), then reload."""
        if not self._undo_backups:
            return
        baks = list(self._undo_backups)
        try:
            preview = _save.restore_backup(baks, dry_run=True)
        except (ValueError, OSError) as e:
            self._show_output(f"Cannot restore:\n  {e}")
            self._undo_backups = []                        # the backup is gone -> the offer is stale
            self._update_undo_enabled()
            return
        if not self._confirm("Restore your save from the backup taken before your last edit:\n"
                             + "\n".join(f"  {n}" for n in preview["notes"])):
            self._show_output("Cancelled — nothing restored.")
            return
        try:
            res = _save.restore_backup(baks)
        except (ValueError, OSError) as e:
            self._show_output(f"Restore failed:\n  {e}")
            return
        msg = ["RESTORED from backup:"] + [f"  - {n}" for n in res["notes"]]
        msg.append("\nReload the save in-game to see it.")
        self._show_output("\n".join(msg))
        self.status.setText("save restored from backup — reload it in-game")
        self._undo_backups = []                            # one restore per Apply; re-Apply to re-arm
        self._update_undo_enabled()
        self.load(self.path, select=self.slots.currentRow())


class ItemEquipDoc(QWidget):
    """Inspect / EDIT a save's gil, inventory, equipment, stats, abilities and key items (``save_items``).

    A SEPARATE surface from Story State (it touches only ``save_items``, per the branch-lane rule). Each
    slot resolves to a target ``{label, report, extra, container, block}``: a Memoria slot dual-writes the
    main block + the extra mirror, a vanilla (no-extra) slot edits the encrypted main block directly.
    Every write is PREVIEWable (dry-run) and Apply is backup-guarded (a timestamped .bak first)."""

    _STATS = ["Speed", "Strength", "Magic", "Spirit"]

    def __init__(self, palette, output=None):
        super().__init__()
        self.pal = palette
        self._output = output      # an output sink callable(text); None = an in-pane console (standalone)
        self.targets = []          # [{label, report, extra, container, block}] per populated slot
        self.path = ""
        self._undo_backups = []    # the .bak(s) from an Apply THIS session on THIS file (empty == undo disabled)
        self._undo_path = ""       # the path those backups belong to (undo greys out when a different file loads)

        v = QVBoxLayout(self)
        bar = QHBoxLayout()
        self.open_btn = QPushButton("Open Save…")
        self.open_btn.clicked.connect(self.browse)
        self.path_lbl = QLabel("No save loaded.")
        self.path_lbl.setProperty("role", "muted")
        bar.addWidget(self.open_btn)
        bar.addWidget(self.path_lbl, 1)
        v.addLayout(bar)

        split = QSplitter(Qt.Horizontal)
        v.addWidget(split, 1)
        self.slots = PlaceholderListWidget("Open a save (above) to list its slots here.", palette["muted"])
        self.slots.setAccessibleName("Save slots")
        self.slots.currentRowChanged.connect(lambda _r: self._on_slot())
        split.addWidget(self.slots)
        self.tabs = QTabWidget()
        self.inspect = QPlainTextEdit()
        self.inspect.setReadOnly(True)
        self.inspect.setAccessibleName("Save slot details")
        self.inspect.setPlaceholderText("Select a save slot on the left to read its gil, inventory, "
                                        "equipment, stats, abilities and key items.")
        self.tabs.addTab(self.inspect, "Inspect")
        self.tabs.addTab(self._build_edit(), "Edit")
        split.addWidget(self.tabs)
        split.setSizes([240, 620])
        self.status = QLabel("Open a save to read/edit gil, inventory, equipment, stats, abilities, key items.")
        self.status.setProperty("role", "muted")
        v.addWidget(self.status)

    def _show_output(self, text):
        """Preview/Apply console output -> the workspace's bottom panel when docked, else the in-pane box."""
        if self._output is not None:
            self._output(text)
        elif getattr(self, "edit_txt", None) is not None:
            self.edit_txt.setPlainText(text)

    # ---- edit UI ----
    def _section(self, parent_lay, title, widgets, buttons):
        box = section(title)
        row = QHBoxLayout()
        box.content_layout.addLayout(row)
        for w in widgets:
            row.addWidget(QLabel(w[0])) if isinstance(w, tuple) else None
            row.addWidget(w[1] if isinstance(w, tuple) else w)
        row.addStretch(1)
        for label, cb in buttons:
            b = QPushButton(label)
            if label in ("Apply", "Give"):       # accent the primary COMMIT (Give = the key-items primary); Remove stays plain
                b.setObjectName("accent")
            b.clicked.connect(lambda _=False, c=cb: c())
            row.addWidget(b)
        parent_lay.addWidget(box)

    def _build_edit(self):
        from PySide6.QtWidgets import QScrollArea
        outer = QWidget()
        ov = QVBoxLayout(outer)
        self.edit_target = QLabel("(no save selected)")
        self.edit_target.setWordWrap(True)
        self.edit_target.setProperty("role", "muted")
        ov.addWidget(self.edit_target)
        urow = QHBoxLayout()
        self.undo_btn = QPushButton("Undo last edit (restore backup)")
        self.undo_btn.setEnabled(False)                    # only after an Apply this session on this file
        self.undo_btn.setToolTip("Restore this save from the .bak written before your last Apply this session.")
        self.undo_btn.clicked.connect(self._restore)
        urow.addWidget(self.undo_btn)
        urow.addStretch(1)
        ov.addLayout(urow)
        # Only the edit SECTIONS scroll; the console (edit_txt) is pinned BELOW so Preview/Apply feedback
        # is always visible even on a short window (the bug: a single scroll hid the console off-screen).
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)

        self.gil_var = QLineEdit()
        self.gil_var.setFixedWidth(120)
        self._section(lay, "Gil", [self.gil_var, QLabel(f"(0–{_si.GIL_CAP:,})")],
                      [("Preview", lambda: self._edit("gil", False)), ("Apply", lambda: self._edit("gil", True))])

        self.item_var = QLineEdit()
        self.count_var = QLineEdit("1")
        self.count_var.setFixedWidth(48)
        self._section(lay, "Item  (count 0 removes; clamps to 99)",
                      [("name/id:", self.item_var), ("count:", self.count_var)],
                      [("Preview", lambda: self._edit("item", False)), ("Apply", lambda: self._edit("item", True))])

        self.char_combo = QComboBox()
        self.slot_combo = QComboBox()
        self.slot_combo.addItems(list(_si.EQUIP_SLOTS))
        self.eqitem_var = QLineEdit()
        self._section(lay, "Equipment  (item 'empty' unequips)",
                      [("who:", self.char_combo), ("slot:", self.slot_combo), ("item:", self.eqitem_var)],
                      [("Preview", lambda: self._edit("equip", False)), ("Apply", lambda: self._edit("equip", True))])

        self.stat_char_combo = QComboBox()
        self.stat_kind_combo = QComboBox()
        self.stat_kind_combo.addItems(self._STATS)
        self.stat_kind_combo.setCurrentText("Strength")          # match the tkinter editor's default
        self.stat_val_var = QLineEdit("50")
        self.stat_val_var.setFixedWidth(48)
        self._section(lay, "Stats  (permanent: writes basis + the equipment bonus)",
                      [("who:", self.stat_char_combo), ("stat:", self.stat_kind_combo), ("value:", self.stat_val_var)],
                      [("Preview", lambda: self._edit_stat(False)), ("Apply", lambda: self._edit_stat(True))])

        self.ap_char_combo = QComboBox()
        self.ap_abil_var = QLineEdit("all")
        self.ap_abil_var.setToolTip("An ability by name or id; 'all' = every ability. Advanced: AA:N = the Nth "
                                    "action ability, SA:N = the Nth support ability.")
        self.ap_val_var = QLineEdit("master")
        self.ap_val_var.setFixedWidth(90)
        self.ap_val_var.setToolTip("AP to grant, or 'master' to fully learn the ability.")
        self._section(lay, "Abilities  (give AP, or master an ability)",
                      [("who:", self.ap_char_combo), ("ability:", self.ap_abil_var), ("AP:", self.ap_val_var)],
                      [("Preview", lambda: self._edit_ap(False)), ("Apply", lambda: self._edit_ap(True))])

        self.ki_var = QLineEdit()
        self._section(lay, "Key items  (give / remove an important item by name)", [("name/id:", self.ki_var)],
                      [("Preview give", lambda: self._edit_keyitem(False, True)),
                       ("Give", lambda: self._edit_keyitem(True, True)),
                       ("Remove", lambda: self._edit_keyitem(True, False))])

        lay.addStretch(1)
        scroll = QScrollArea()
        # NoFrame like the other 7: Qt draws its own frame here otherwise, in a colour taken from the
        # STYLE palette rather than ours -- it is in no palette, never re-tints on a theme switch, and
        # measured #eaebee/1.011 in light and ~1.24 in the darks. Quiet, but un-chosen. 7 of 10 already
        # set this; these were the stragglers.
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setWidget(page)
        ov.addWidget(scroll, 1)                            # the middle (sections) takes the stretch + scrolls
        if self._output is None:                           # docked -> output goes to the workspace bottom panel,
            self.edit_txt = QPlainTextEdit()               # so the sections reclaim the whole height; standalone
            self.edit_txt.setReadOnly(True)                # keeps an in-pane console pinned below.
            self.edit_txt.setMinimumHeight(120)
            ov.addWidget(self.edit_txt)
        return outer

    # ---- loading ----
    def browse(self):
        from PySide6.QtWidgets import QFileDialog
        f, _ = QFileDialog.getOpenFileName(self, "Pick a save (SavedData_ww.dat or a Memoria extra-save)",
                                           _save.default_save_dir() or "", "FF9 save (*.dat);;All files (*)")
        if f:
            self.load(f)

    def crumb_label(self):
        """A short 'you are editing X' label for the breadcrumb when the Item & Equip tab is active."""
        return os.path.basename(self.path) if self.path else "no save loaded"

    def load(self, path, select=0) -> bool:
        try:
            self.targets = self._resolve_targets(path)
        except Exception as e:                            # noqa: BLE001
            self.targets, self.path = [], ""
            self.slots.clear()
            self.inspect.setPlainText(f"Could not read items/equipment from:\n{path}\n\n{e}\n\n"
                                      "(A SavedData_ww.dat container needs pycryptodome; a Memoria extra-save "
                                      "opens without it.)")
            self.status.setText("no items/equipment decoded")
            # the twin of StoryStateDoc's failed load (the shell opens a save into both): nothing may still
            # look loaded -- not the old file's name, its slot, its gil, nor its undo
            self.path_lbl.setText(f"Could not read {os.path.basename(path)} — no save loaded.")
            self.edit_target.setText("(no save selected)")
            self.gil_var.setText("")
            self.undo_btn.setEnabled(False)
            for combo in (self.char_combo, self.stat_char_combo, self.ap_char_combo):
                combo.clear()                             # "who:" listed the old file's party
            return False
        self.path = path
        if os.path.abspath(path) != os.path.abspath(self._undo_path or ""):
            self._undo_backups = []                        # a DIFFERENT file loaded -> the undo no longer applies
        self._update_undo_enabled()
        self.path_lbl.setText(str(path))
        self.slots.clear()
        for t in self.targets:
            self.slots.addItem(t["label"])
        editable = sum(1 for t in self.targets if t["report"] is not None)
        self.status.setText(f"{len(self.targets)} populated save(s); {editable} editable")
        if self.targets:
            self.slots.setCurrentRow(select if 0 <= select < len(self.targets) else 0)
        return True

    @staticmethod
    def _resolve_targets(path):
        common = _si.load_extra_common(path)[0]
        if common is not None:                            # a Memoria extra-save, opened directly
            return [{"label": "Memoria extra-save", "report": _si.report_from_common(common),
                     "extra": path, "container": None, "block": None}]
        sv = _save.FF9Save.load(path)                     # the encrypted container (needs pycryptodome)
        out = []
        for s in sv.populated():
            extra = _save.extra_file_path(path, s.block)
            has_extra = bool(extra and os.path.isfile(extra))
            if has_extra:
                rep = _si.report_from_common(_si.load_extra_common(extra)[0])
                lbl = _save._slot_label(s) + " · extra"
            else:
                rep = _si.decode_main_block(path, s.block)
                lbl = _save._slot_label(s) + (" · main (vanilla)" if rep is not None else " · (unreadable)")
            out.append({"label": lbl, "report": rep, "extra": extra if has_extra else None,
                        "container": path, "block": s.block})
        if not out:
            raise ValueError("no populated save slots found in this file")
        return out

    def _target(self):
        i = self.slots.currentRow()
        return self.targets[i] if (0 <= i < len(self.targets)) else None

    def _on_slot(self):
        t = self._target()
        if t is None:
            return
        rep, extra, container = t["report"], t["extra"], t["container"]
        self.inspect.setPlainText(f"{t['label']}\n\n" + _si.render_report(rep))
        names = [pc["name"] or f"slot {pc['slot_no']}" for pc in (rep.equipment if rep else [])]
        for combo in (self.char_combo, self.stat_char_combo, self.ap_char_combo):
            keep = combo.currentText()
            combo.clear()
            combo.addItems(names)
            if keep in names:
                combo.setCurrentText(keep)
        editable = rep is not None and (container is not None or extra is not None)
        if not editable:
            self.edit_target.setText("Editing disabled — this slot could not be decoded.")
            self.edit_target.setToolTip("")
            self.gil_var.setText("")
        elif extra is None:
            self.edit_target.setText(f"Editing: {t['label']}. Backed up first. In this save some characters share one equipment record, so editing one can change another.")
            self.edit_target.setToolTip("")
            self.gil_var.setText(str(rep.gil) if rep.gil is not None else "")
        else:
            where = ("Memoria's extra save file" if container is None
                     else "the save and Memoria's extra copy of it")
            self.edit_target.setText(f"Editing: {t['label']}. A backup is made first; reload the save in-game to see the change.")
            self.edit_target.setToolTip(f"Writes {where}; a timestamped .bak is made first.")
            self.gil_var.setText(str(rep.gil) if rep.gil is not None else "")

    # ---- edit (write) ----
    def _confirm(self, detail) -> bool:
        """The Apply confirm gate (a method so the smoke can stub it). True == the user said Yes."""
        return QMessageBox.question(
            self, "Apply save edit?",
            "This edits your REAL save (a timestamped .bak is written first):\n\n"
            + detail + "\n\nProceed?") == QMessageBox.StandardButton.Yes

    def _apply_plan(self, render, preview, do, apply):
        if not apply:
            self._show_output("PREVIEW (nothing written yet):\n" + render(preview))
            return
        if not self._confirm(render(preview)):
            self._show_output("Cancelled — nothing written.")
            return
        try:
            res = do()
        except Exception as e:                            # noqa: BLE001
            self._show_output(f"Write failed:\n  {e}")
            return
        self._undo_backups = self._backups_of(res)         # arm 'Undo last edit' for THIS file this session
        self._undo_path = self.path
        self._show_output(render(res) + "\n\nReload the save in-game to see it (no relaunch needed).")
        self.status.setText("save edited (backup written) — reload it in-game")
        self.load(self.path, select=self.slots.currentRow())   # same file -> undo kept
        self._update_undo_enabled()

    @staticmethod
    def _backups_of(res):
        """The timestamped .bak path(s) a write result recorded -- a single WriteReport (``.backup_path``) or the
        dual ``{"main": rep, "extra": rep|None}`` an in-save write returns."""
        reps = res.values() if isinstance(res, dict) else [res]
        return [r.backup_path for r in reps if r is not None and getattr(r, "backup_path", None)]

    def _update_undo_enabled(self):
        if hasattr(self, "undo_btn"):
            self.undo_btn.setEnabled(bool(self._undo_backups))

    def _restore(self):
        """Copy the pre-edit .bak(s) back over the save (confirm-gated, reuse the Apply confirm), then reload."""
        if not self._undo_backups:
            return
        baks = list(self._undo_backups)
        try:
            preview = _save.restore_backup(baks, dry_run=True)
        except (ValueError, OSError) as e:
            self._show_output(f"Cannot restore:\n  {e}")
            self._undo_backups = []                        # the backup is gone -> the offer is stale
            self._update_undo_enabled()
            return
        if not self._confirm("Restore your save from the backup taken before your last edit:\n"
                             + "\n".join(f"  {n}" for n in preview["notes"])):
            self._show_output("Cancelled — nothing restored.")
            return
        try:
            res = _save.restore_backup(baks)
        except (ValueError, OSError) as e:
            self._show_output(f"Restore failed:\n  {e}")
            return
        msg = ["RESTORED from backup:"] + [f"  - {n}" for n in res["notes"]]
        msg.append("\nReload the save in-game to see it (no relaunch needed).")
        self._show_output("\n".join(msg))
        self.status.setText("save restored from backup — reload it in-game")
        self._undo_backups = []                            # one restore per Apply; re-Apply to re-arm
        self._update_undo_enabled()
        self.load(self.path, select=self.slots.currentRow())

    def _edit(self, kind, apply):
        t = self._target()
        if t is None or t["report"] is None:
            self._show_output("Select a decodable slot on the left first.")
            return
        extra, container, block = t["extra"], t["container"], t["block"]
        try:
            if kind == "gil":
                val = int(self.gil_var.text())
                trio = ((_si.render_gil_dual, _si.set_gil_in_save(container, block, val, dry_run=True),
                         lambda: _si.set_gil_in_save(container, block, val, dry_run=False)) if container is not None
                        else (_si.render_gil_write, _si.set_gil(extra, val, dry_run=True),
                              lambda: _si.set_gil(extra, val, dry_run=False)))
            elif kind == "item":
                item, cnt = self.item_var.text().strip(), int(self.count_var.text())
                trio = ((_si.render_item_dual, _si.set_item_in_save(container, block, item, cnt, dry_run=True),
                         lambda: _si.set_item_in_save(container, block, item, cnt, dry_run=False)) if container is not None
                        else (_si.render_item_write, _si.set_item(extra, item, cnt, dry_run=True),
                              lambda: _si.set_item(extra, item, cnt, dry_run=False)))
            else:
                char, slot, item = self.char_combo.currentText(), self.slot_combo.currentText(), self.eqitem_var.text().strip()
                trio = ((_si.render_equip_dual, _si.set_equip_in_save(container, block, char, slot, item, dry_run=True),
                         lambda: _si.set_equip_in_save(container, block, char, slot, item, dry_run=False)) if container is not None
                        else (_si.render_equip_write, _si.set_equip(extra, char, slot, item, dry_run=True),
                              lambda: _si.set_equip(extra, char, slot, item, dry_run=False)))
        except ValueError as e:
            self._show_output(f"Cannot apply:\n  {e}")
            return
        self._apply_plan(*trio, apply)

    def _edit_stat(self, apply):
        t = self._target()
        if t is None or t["report"] is None:
            self._show_output("Select a decodable slot on the left first.")
            return
        extra, container, block = t["extra"], t["container"], t["block"]
        char, stat = self.stat_char_combo.currentText(), self.stat_kind_combo.currentText()
        try:
            val = int(self.stat_val_var.text())
            if container is not None:
                trio = (_si.render_stat_dual, _si.set_stat_in_save(container, block, char, stat, val, dry_run=True),
                        lambda: _si.set_stat_in_save(container, block, char, stat, val, dry_run=False))
            elif extra is not None:
                trio = (_si.render_stat_write, _si.set_stat_extra(extra, char, stat, val, dry_run=True),
                        lambda: _si.set_stat_extra(extra, char, stat, val, dry_run=False))
            else:
                self._show_output("Select an editable slot first.")
                return
        except ValueError as e:
            self._show_output(f"Cannot apply:\n  {e}")
            return
        self._apply_plan(*trio, apply)

    def _edit_ap(self, apply):
        t = self._target()
        if t is None or t["report"] is None:
            self._show_output("Select a decodable slot on the left first.")
            return
        extra, container, block = t["extra"], t["container"], t["block"]
        char, ability, value = self.ap_char_combo.currentText(), self.ap_abil_var.text().strip(), self.ap_val_var.text().strip()
        try:
            if container is not None:
                trio = (_si.render_ability_dual, _si.set_ap_in_save(container, block, char, ability, value, dry_run=True),
                        lambda: _si.set_ap_in_save(container, block, char, ability, value, dry_run=False))
            elif extra is not None:
                trio = (_si.render_ability_write, _si.set_ap_extra(extra, char, ability, value, dry_run=True),
                        lambda: _si.set_ap_extra(extra, char, ability, value, dry_run=False))
            else:
                self._show_output("Select an editable slot first.")
                return
        except (ValueError, TypeError) as e:
            self._show_output(f"Cannot apply:\n  {e}")
            return
        self._apply_plan(*trio, apply)

    def _edit_keyitem(self, apply, obtained):
        t = self._target()
        if t is None or t["report"] is None:
            self._show_output("Select a decodable slot on the left first.")
            return
        extra, container, block = t["extra"], t["container"], t["block"]
        name = self.ki_var.text().strip()
        try:
            if container is not None:
                trio = (_si.render_keyitem_dual, _si.set_keyitem_in_save(container, block, name, obtained=obtained, dry_run=True),
                        lambda: _si.set_keyitem_in_save(container, block, name, obtained=obtained, dry_run=False))
            elif extra is not None:
                trio = (_si.render_keyitem_write, _si.set_keyitem_extra(extra, name, obtained=obtained, dry_run=True),
                        lambda: _si.set_keyitem_extra(extra, name, obtained=obtained, dry_run=False))
            else:
                self._show_output("Select an editable slot first.")
                return
        except ValueError as e:
            self._show_output(f"Cannot apply:\n  {e}")
            return
        self._apply_plan(*trio, apply)

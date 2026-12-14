"""A modal editor for a journey's ``[journey.tuning]`` -- the mod-GLOBAL player/ability CSV deltas (BaseStats /
abilities / leveling / status / ...). It REUSES the battle "Party & abilities" specs verbatim
(:data:`ff9mapkit.editor.battle_forms.PLAYER_TABLES`) over the shared tk-free form machinery
(:mod:`ff9mapkit.editor.forms` + :mod:`forms_qt`), so the same tables a battle.toml carries are authored here at
the journey level -- the placement the user chose (mod-global tuning = journey).

The dialog is self-contained: a left row-list (one per tuning entry, ``<table> · <selector>``), a right form host,
Add / Remove, and OK/Cancel. ``result_tuning`` holds the edited ``{block: [rows]}`` dict on accept (else None); the
caller (:meth:`ff9mapkit.workspace.shell.Workspace.on_set_journey_tuning`) writes it back with
:func:`ff9mapkit.journey.set_journey_tuning`. The nested player tables (``[[learn]]`` / ``[[ability_feature]]`` /
``[[status_set]]`` / ``[[magic_sword_set]]``) stay hand-authored -- as everywhere else -- and are left untouched.
"""
from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFrame, QHBoxLayout, QLabel, QListWidget, QPushButton, QScrollArea,
    QSplitter, QVBoxLayout, QWidget,
)

from ..editor import battle_forms as bf
from ..editor import forms
from . import widgets
from .forms_qt import build_form, read


class TuningDialog(QDialog):
    """Edit a journey's ``[journey.tuning]`` player/ability CSV blocks. ``tuning`` is the current ``{block:
    [rows]}`` (only the KNOWN player-table blocks that are actually a list-of-tables are editable; unknown/nested
    keys AND any malformed PLAYER_SPECS block -- e.g. a hand-typed bare value -- are preserved verbatim, untouched
    here, with a warning shown for the latter). On accept, :attr:`result_tuning` is the edited dict (blocks with
    no rows dropped); on cancel it's None."""

    def __init__(self, parent, palette, jid, tuning, *, is_bare=False):
        super().__init__(parent)
        self.pal = palette
        self.jid = jid
        self.setWindowTitle(f"Tuning — {jid}")
        # the nested blocks this dialog does NOT edit (learn / ability_feature / status_set / magic_sword_set, +
        # any unknown key, + any PLAYER_SPECS block whose shape isn't a plain list-of-tables) — carried through
        # verbatim so an edit never DESTROYS hand-authored (or hand-broken) tuning.
        self._untouched = {k: v for k, v in (tuning or {}).items() if k not in bf.PLAYER_SPECS}
        self._malformed = []            # PLAYER_SPECS blocks left in _untouched because they aren't list-of-dicts
        # a working COPY of just the FORM-editable blocks (the 7 PLAYER_SPECS, well-formed only)
        self.tuning = {}
        for k in bf.PLAYER_SPECS:
            rows = tuning.get(k) if tuning else None
            if not rows:
                continue
            if isinstance(rows, list) and all(isinstance(r, dict) for r in rows):
                self.tuning[k] = [dict(r) for r in rows]
            else:
                self._untouched[k] = rows
                self._malformed.append(k)
        self._rows: list = []          # [(block, idx)] parallel to the list widget
        self._ctx = None               # {block, idx, spec, getters} for the mounted form
        self._touched = False          # the mounted form was edited (only an edited form is folded)
        self.result_tuning = None
        self._build_ui(is_bare)
        self._rebuild()
        if self.rows.count():
            self.rows.setCurrentRow(0)
        widgets.fit_dialog(self, ch=110, list_rows=10, lines=24)   # rows pane + form pane side by side

    # ------------------------------------------------------------------ UI
    def _build_ui(self, is_bare):
        outer = QVBoxLayout(self)
        intro = QLabel("Mod-GLOBAL player/ability tuning for this journey — the same BaseStats / abilities / "
                       "leveling deltas a field.toml carries, injected into the entry member at deploy. One CSV "
                       "per mod (shared across a multi-journey hub). The stat, ability, status, gem, command and "
                       "leveling tables are edited here; nested blocks ([[learn]], [[ability_feature]], "
                       "[[status_set]], [[magic_sword_set]]) stay hand-authored in the TOML.")
        intro.setWordWrap(True)
        intro.setStyleSheet(f"color:{self.pal['muted']};")
        outer.addWidget(intro)
        # The two warnings are NOTICES (widgets.notice, kind "warn"): the app sheet inks them `warn_text`, the
        # warn hue's text rung. An inline `color:` in the raw `warn` hue out-ranked the sheet and measured under
        # the 4.5 text floor on the dialog's ground (bg): 3.89 in light, 3.14 in solarized-light. No '⚠' leads
        # them: natively it falls to the colour-emoji face and paints a multicoloured triangle, not the ink (the
        # house rule: no emoji glyphs); the warn ink and the words say it. Fenced by
        # tests/test_workspace_status_ink_b9.py.
        if is_bare:
            warn = widgets.notice("This is a BARE single-field journey — tuning is injected into a "
                                  "MULTI-campaign entry member, so it WON'T apply here. Put the deltas on the entry "
                                  "field's own field.toml.", kind="warn")
            outer.addWidget(warn)
        if self._malformed:
            names = ", ".join(bf.PLAYER_LABEL.get(k, k) for k in self._malformed)
            warn2 = widgets.notice(f"{names} in this journey's file isn't written as a list of entries, so it's "
                                   "left as-is and can't be edited here. Fix it in the file by hand, then reopen.",
                                   kind="warn")
            outer.addWidget(warn2)

        split = QSplitter()
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        self.rows = QListWidget()
        self.rows.currentRowChanged.connect(self._on_row)
        lv.addWidget(self.rows, 1)
        self.add_btn = QPushButton("Add tuning…")
        self.add_btn.clicked.connect(self._add)
        lv.addWidget(self.add_btn)
        self.del_btn = QPushButton("Remove selected")
        self.del_btn.clicked.connect(self._remove)
        self.del_btn.setEnabled(False)
        lv.addWidget(self.del_btn)
        split.addWidget(left)

        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        self.host_scroll = QScrollArea()
        self.host_scroll.setWidgetResizable(True)
        self.host_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.host = QWidget()
        self.host_lay = QVBoxLayout(self.host)
        self.host_scroll.setWidget(self.host)
        rv.addWidget(self.host_scroll, 1)
        split.addWidget(right)
        split.setSizes([220, 430])
        outer.addWidget(split, 1)

        # THE REFUSAL SAYS WHICH FIELD (audit C5). A blank required number has no live notice under
        # it -- the per-field check passes a blank, only the fold refuses it -- so OK used to do
        # nothing at all, and a row switch dropped the whole form without a word.
        self.err = widgets.notice("", kind="error")
        self.err.setAccessibleName("Tuning form problem")
        self.err.hide()
        outer.addWidget(self.err)

        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self._accept)
        bb.rejected.connect(self.reject)
        outer.addWidget(bb)
        self._placeholder("Add a tuning row, or pick one to edit.")

    def _clear(self):
        while self.host_lay.count():
            it = self.host_lay.takeAt(0)
            w = it.widget()
            if w is not None:
                w.deleteLater()

    def _placeholder(self, text):
        self._clear()
        lbl = QLabel(text)
        lbl.setStyleSheet(f"color:{self.pal['muted']};")
        lbl.setWordWrap(True)
        self.host_lay.addWidget(lbl)
        self.host_lay.addStretch(1)

    # ------------------------------------------------------------------ row list
    def _all_rows(self):
        return [(block, i) for block in bf.PLAYER_SPECS for i in range(len(self.tuning.get(block) or []))]

    def _label(self, block, i):
        row = self.tuning[block][i]
        return f"{bf.PLAYER_LABEL[block]}  ·  {row.get(bf.PLAYER_SELECTOR[block], i)}"

    def _rebuild(self):
        self.rows.blockSignals(True)
        self.rows.clear()
        self._rows = []
        for block, i in self._all_rows():
            self.rows.addItem(self._label(block, i))
            self._rows.append((block, i))
        self.rows.blockSignals(False)

    def _row_of(self, ctx):
        """The list row a mounted form belongs to, or None."""
        if not ctx:
            return None
        try:
            return self._rows.index((ctx["block"], ctx["idx"]))
        except ValueError:
            return None

    def _on_row(self, r):
        if not (0 <= r < len(self._rows)):
            self.del_btn.setEnabled(False)
            return
        if not self._commit():
            # AN INVALID VALUE HOLDS THE FORM (audit C5; BattleDoc's node switch is the pattern). The
            # switch used to mount the next row anyway, and every edit on this one went with it.
            self._refuse("before leaving this row")
            prev = self._row_of(self._ctx)

            def hold():
                self.rows.blockSignals(True)
                self.rows.setCurrentRow(prev if prev is not None else -1)
                self.rows.blockSignals(False)
            hold()
            QTimer.singleShot(0, self.rows, hold)   # a mouse press selects AFTER this slot: hold it again
            return
        block, idx = self._rows[r]
        self.del_btn.setEnabled(True)
        if 0 <= idx < len(self.tuning.get(block) or []):
            self._mount(block, idx)

    def _mount(self, block, idx):
        self._clear()
        spec = bf.PLAYER_SPECS[block]
        form, getters = build_form(spec, forms.entity_to_values(spec, self.tuning[block][idx]), self.pal,
                                   on_change=self._mark_touched)
        self.host_lay.addWidget(form)
        self.host_lay.addStretch(1)
        self._ctx = {"block": block, "idx": idx, "spec": spec, "getters": getters}
        self._touched = False

    def _mark_touched(self):
        self._touched = True
        if not self.err.isHidden():                        # a standing refusal follows the edit: it
            self._refuse(self._refused_for)               # clears once the field reads, or names the next

    @staticmethod
    def _problem(spec, values) -> str:
        """The first field the fold would refuse, NAMED (``"Level: a whole number is required"``), or ""."""
        for f in spec:
            if f.kind == forms.BOOL:
                continue
            label = f.label or f.key
            try:
                v = forms._parse_field(f.kind, values.get(f.key, ""), f.choices)
            except ValueError as e:
                return f"{label}: {e}"
            if v is None and f.kind == forms.INT:          # INT is the REQUIRED whole number (build_entity)
                return f"{label}: a whole number is required"
        return ""

    def _why_not(self, ctx) -> str:
        """Why the mounted form cannot fold, naming the field -- or "" when it can. The fold is the truth
        (``build_entity``); :meth:`_problem` only puts the field's name on its refusal."""
        values = read(ctx["getters"])
        try:
            forms.build_entity(ctx["spec"], values)
        except ValueError as e:
            return self._problem(ctx["spec"], values) or str(e)
        return ""

    def _fold(self, ctx) -> bool:
        try:
            entity = forms.build_entity(ctx["spec"], read(ctx["getters"]))
        except ValueError:
            return False
        lst = self.tuning.get(ctx["block"]) or []
        if not (0 <= ctx["idx"] < len(lst)):
            return True                                    # a stale ctx (its row was removed): nothing to keep
        # IN PLACE, the form's keys only (BattleDoc._fold's rule): pop what the spec owns, then lay the
        # built values over it. Replacing the whole row dropped every hand-written key the form does not
        # show (a `note`, a key a later kit reads) the moment the author edited ANY field on that row.
        row = lst[ctx["idx"]]
        for f in ctx["spec"]:
            row.pop(f.key, None)
        row.update(entity)
        r = self._row_of(ctx)                              # the label names the row by its selector, which
        if r is not None and self.rows.item(r) is not None:   # the fold may just have changed (audit C5)
            self.rows.item(r).setText(self._label(ctx["block"], ctx["idx"]))
        return True

    def _commit(self) -> bool:
        """Fold the mounted form IF it was edited. An untouched form is not folded: a fold re-derives the
        row through the spec, and a row that arrived with a value the form cannot read must not trap the
        author on it -- untouched, it rides through verbatim."""
        if not self._ctx or not self._touched:
            return True
        if not self._fold(self._ctx):
            return False
        self._touched = False
        self._say("")
        return True

    _refused_for = ""

    def _refuse(self, action):
        """Say which field holds the form, and what it is holding up."""
        self._refused_for = action
        why = self._why_not(self._ctx) if self._ctx else ""
        self._say(f"{why} — fix it {action}." if why else "")

    def _say(self, text):
        self.err.setText(text)
        self.err.setAccessibleName(text or "Tuning form problem")
        self.err.setVisible(bool(text))

    def _select(self, block, idx):
        for r, node in enumerate(self._rows):
            if node == (block, idx):
                self.rows.setCurrentRow(r)
                return

    # ------------------------------------------------------------------ add / remove
    def _add(self):
        if not self._commit():                             # Add mounts the NEW row: fold this one first,
            self._refuse("before adding a row")           # or stay and say why (audit C5)
            return
        block = self._pick_table()
        if not block:
            return
        self.tuning.setdefault(block, []).append(dict(bf.PLAYER_DEFAULT[block]))
        self._rebuild()
        self._select(block, len(self.tuning[block]) - 1)

    def _pick_table(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Add tuning")
        lay = QVBoxLayout(dlg)
        lay.addWidget(QLabel("Tune which player-side table? It's mod-global — applied to the whole journey."))
        combo = QComboBox()
        for key, label, *_ in bf.PLAYER_TABLES:
            combo.addItem(label, key)
        lay.addWidget(combo)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        lay.addWidget(bb)
        return widgets.exec_and_free(dlg, combo.currentData)

    def _remove(self):
        r = self.rows.currentRow()
        if not (0 <= r < len(self._rows)):
            return
        block, idx = self._rows[r]
        lst = self.tuning.get(block) or []
        if not (0 <= idx < len(lst)):
            return
        self._ctx = None                                   # the mounted form's row is going away — don't commit it
        self._touched = False
        self._say("")                                      # ...nor keep refusing on its behalf
        del lst[idx]
        if not lst:
            self.tuning.pop(block, None)
        self._rebuild()
        nxt = min(r, self.rows.count() - 1)
        if 0 <= nxt < self.rows.count():
            self.rows.setCurrentRow(nxt)
        else:
            self._placeholder("Add a tuning row, or pick one to edit.")
            self.del_btn.setEnabled(False)

    # ------------------------------------------------------------------ accept
    def _accept(self):
        if not self._commit():                             # an invalid field stays open, and SAYS which one:
            self._refuse("before OK, or Cancel to drop every change")   # a blank required number has
            return                                         # no live notice under it (audit C5)
        # the edited form blocks OVER the carried-through nested blocks (disjoint keys -> a clean union)
        self.result_tuning = {**self._untouched, **{b: rows for b, rows in self.tuning.items() if rows}}
        self.accept()

"""The Battle document for the Workspace -- author a battle.toml ENCOUNTER-FIRST.

Open a battle.toml and tune it as an encounter: its ``[battlemap]`` identity, its ``[scene]`` FORMATION, and
each ``[[scene.enemy]]`` slot, edited as forms (the :mod:`ff9mapkit.editor.battle_forms` specs over the shared
``forms_qt`` builder -- the same machinery the field editor uses). ``Check`` runs ``validate_battle`` into the
Problems dock; deploying is the existing **Build & Deploy** battle path (open the same battle.toml there).

Modeled on :class:`~ff9mapkit.workspace.savedoc.ItemEquipDoc`: a self-contained document with a left NODE list
(Map / Formation / one per enemy slot) + a right form, over tk-free backends. A battle.toml is read with
``tomllib`` and written back with :func:`ff9mapkit.editor.model.dumps` (round-trip-safe for the battle schema).
Creating a battle.toml is the ``ff9mapkit battle-import`` CLI's job (like forking a field is the Import tab's);
this document TUNES one.
"""
from __future__ import annotations

import copy
import os
import sys
import threading
import tomllib
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QFrame, QGridLayout,
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QMessageBox, QPushButton, QScrollArea,
    QSplitter, QVBoxLayout, QWidget,
)
from shiboken6 import isValid as _alive

from .. import fsutil
from ..editor import battle_forms as bf
from ..editor import feedback as fb
from ..editor import forms
from ..editor import model as _model
from . import widgets
from .forms_qt import build_form, read

_MAP, _SCENE, _ENEMY, _AIPHASE = "battlemap", "scene", "enemy", "ai_phase"
_AIPATCH, _SEQPATCH = "ai_patch", "seq_patch"

# MonParm attribute -> compact label, for the read-only DONOR BASELINE shown above an enemy form: the forked
# enemy's CURRENT scalar stats, so an override reads against what it's changing FROM. Scalars only (the element
# / status masks need decoding -- a later pass); the keys line up with ENEMY_SPEC so the panel sits next to the
# matching form rows.
_BASELINE_FIELDS = [
    ("hp", "HP"), ("mp", "MP"), ("strength", "Str"), ("magic", "Mag"), ("speed", "Spd"), ("spirit", "Spr"),
    ("level", "Lv"), ("phys_def", "P.def"), ("phys_evade", "P.eva"), ("mag_def", "M.def"),
    ("mag_evade", "M.eva"), ("hit_rate", "Hit"), ("category", "Cat"), ("blue_magic", "Blue"),
    ("gil", "Gil"), ("exp", "EXP"), ("win_card", "Card"),
]


def donor_baseline(raw16: bytes, enemy: dict):
    """``(type_no, [(label, value)...])`` for an enemy slot's TYPE from a forked scene's raw16, or None when the
    type can't be resolved / the bytes don't parse. PURE (no I/O) so it unit-tests without Qt; the document
    wraps it with the file read. The type is the slot's explicit ``type``, else pattern-0's put at that slot."""
    try:
        from ..battle import scene_codec as _sc
        scene = _sc.parse_scene(raw16)
    except Exception:                                       # noqa: BLE001 -- a truncated / non-scene raw16
        return None
    t = enemy.get("type")
    if t is None:
        slot = enemy.get("slot")
        if scene.patterns and isinstance(slot, int) and 0 <= slot < 4:
            t = scene.patterns[0].puts[slot].type_no
    if not isinstance(t, int) or not (0 <= t < len(scene.monsters)):
        return None
    mon = scene.monsters[t]
    return t, [(label, getattr(mon, attr)) for attr, label in _BASELINE_FIELDS]


import re as _re

_STRT_RE = _re.compile(r"^\[STRT=[^\]]*\]")


def _mes_strings(mes_bytes: bytes):
    """The battle ``.mes`` strings in order (index = the AA_DATA name id), the ``[STRT=..]`` prefix stripped."""
    out = []
    for chunk in mes_bytes.decode("utf-8", "replace").split("[ENDN]"):
        if chunk.strip():
            out.append(_STRT_RE.sub("", chunk).strip())
    return out


def donor_ai_facts(eb_bytes: bytes, raw16_bytes: bytes = None, mes_bytes: bytes = None):
    """``(attacks, ai_funcs)`` for the forked scene -- the indices/entries the AI-phase form needs, or None if the
    ``.eb`` doesn't parse. ``attacks`` = ``[(index, name)]`` (the ``then``/``else`` values; names resolved from the
    ``.mes`` when given). ``ai_funcs`` = ``[(entry, type, tag, role, n_attacks)]`` per enemy-AI function -- a function
    with EXACTLY ONE ``Attack`` is the ``ai_phase``-able target. Pure (no I/O) so it unit-tests without Qt."""
    from ..battle.battleai import _decode_func_pretty, _tag_role
    from ..eb.model import EbScript
    try:
        eb = EbScript.from_bytes(eb_bytes)
    except Exception:                                       # noqa: BLE001 -- a truncated / non-battle eb
        return None
    ai_funcs = []
    for e in eb.entries:
        if e.empty or e.index == 0:                         # entry 0 = Main_Init (spawn binding, not an enrage target)
            continue
        for f in e.funcs:
            try:
                n_atk = sum(1 for _o, mn, _ops in _decode_func_pretty(eb.data, f.abs_start, min(f.abs_end, len(eb.data)))
                            if mn == "Attack")
            except Exception:                               # noqa: BLE001 -- malformed bytecode in one func
                n_atk = -1
            ai_funcs.append((e.index, e.index - 1, f.tag, _tag_role(f.tag), n_atk))
    attacks = []
    if raw16_bytes:
        try:
            from ..battle import scene_codec as _sc
            scene = _sc.parse_scene(raw16_bytes)
            # the battle .mes lists the `typ_count` enemy-TYPE names first, then the `atk_count` ATTACK names
            # (AA_DATA.name is 0/unused for the display) -> attack i is string[typ_count + i].
            strings = _mes_strings(mes_bytes) if mes_bytes else []
            base = scene.typ_count
            for i in range(len(scene.attacks)):
                attacks.append((i, strings[base + i] if 0 <= base + i < len(strings) else "?"))
        except Exception:                                   # noqa: BLE001
            attacks = []
    return attacks, ai_funcs


def ai_patch_sites(eb_bytes: bytes):
    """``[(offset, value, where, lo, hi)]`` for every patchable AI constant in a forked scene's ``.eb`` (the
    sites an ``[[scene.ai_patch]]`` cites), or None if the bytes don't parse. ``lo``/``hi`` bound a same-length
    ``new``. Pure (no I/O) so it unit-tests without Qt; the document wraps it with the file read + the picker."""
    from ..battle import aipatch as _ap
    try:
        sites = _ap.constant_sites(eb_bytes)
    except _ap.AiPatchError:
        return None
    return [(s.offset, s.value, s.where, 0, s.vmax) for s in sites]


def seq_patch_sites(raw17_bytes: bytes):
    """``[(offset, value, where, lo, hi, seq)]`` for every patchable raw17 sequence operand (the sites a
    ``[[scene.seq_patch]]`` cites), or None if the bytes don't parse. ``seq`` = the canonical owning attack/sub.
    Pure (no I/O) so it unit-tests without Qt."""
    from ..battle import seqpatch as _sp
    try:
        sites = _sp.constant_sites(raw17_bytes)
    except _sp.SeqPatchError:
        return None
    return [(s.offset, s.value, s.where, s.vmin, s.vmax, s.sub_no) for s in sites]


def donor_scene_facts(raw16: bytes):
    """[(label, value)...] of the forked scene's CURRENT encounter rules (flags decoded to names) + its
    pattern/type/attack counts, for a read-only hint above the Formation form. None if the bytes don't parse.
    Pure (no I/O). The decoded flag names match the `[scene] flags` vocabulary so the user can edit against them."""
    try:
        from ..battle import scene_codec as _sc
        scene = _sc.parse_scene(raw16)
    except Exception:                                       # noqa: BLE001
        return None
    on = [name for name, active in (("back_attack", scene.back_attack), ("preemptive", scene.preemptive),
                                    ("no_escape", not scene.can_escape), ("no_exp", scene.no_exp)) if active]
    return [("Current flags", ", ".join(on) or "(none)"), ("Patterns", scene.pat_count),
            ("Enemy types", scene.typ_count), ("Attacks", scene.atk_count)]


def has_toml_comment(text: str) -> bool:
    """True when TOML ``text`` holds a comment: a ``#`` outside every string form (basic and literal, one-
    and multi-line). Pure. Save asks it before a rewrite, because the rewrite is emitted from parsed data
    and so carries no comments at all."""
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == "#":
            return True
        if c not in "\"'":
            i += 1
            continue
        delim = c * 3 if text.startswith(c * 3, i) else c
        i += len(delim)
        while i < n:
            if c == '"' and text[i] == "\\":               # a basic string's escape: skip the escaped char
                i += 2
                continue
            if text.startswith(delim, i):
                i += len(delim)
                if len(delim) == 3:                         # a multi-line string may close on 4 or 5 quotes
                    for _ in range(2):
                        if i < n and text[i] == c:
                            i += 1
                break
            if len(delim) == 1 and text[i] == "\n":         # a one-line string never crosses a line
                break
            i += 1
    return False


def _spawn_daemon(work):
    """Run ``work`` on a daemon thread -- the install-list reader (BattleDoc._spawn's default)."""
    threading.Thread(target=work, name="ff9-battle-install-list", daemon=True).start()


class BattleDoc(QWidget):
    """Author a battle.toml. ``output`` streams text to the bottom Output dock; ``problems`` posts the Check
    verdict + rows to the Problems dock (the same callbacks :class:`BuildDoc` takes)."""

    # (cache key, the rows or the Exception) -- emitted by the install-list reader thread; Qt queues it to
    # the GUI thread, where the list dialog opens
    _install_list_read = Signal(str, object)

    def __init__(self, palette, *, output=None, problems=None, run=None, kit_root=None, on_open=None):
        super().__init__()
        self.pal = palette
        self._output = output
        self._problems = problems
        self._run = run                  # shell.run_job: streams a CLI job (battle-import) to the Output dock
        self.kit = Path(kit_root) if kit_root else None    # `-m ff9mapkit` cwd (so the local pkg shadows)
        self._on_open = on_open          # called with the battle.toml path on open/fork -> shell pre-aims Build & Deploy
        self.path = None                 # Path of the open battle.toml
        self.data = {}                   # the loaded dict (battlemap / scene / scene.enemy[])
        self._nodes = []                 # [(kind, idx)] parallel to the node-list rows
        self._ctx = None                 # {kind, idx, spec, getters} for the mounted form's Save
        self._baseline = None            # deepcopy of `data` as last read from / written to disk (dirty = differs)
        self._touched = False            # the mounted form was edited since it was mounted / folded
        self.last_error = ""             # why the last save() failed (the shell's Save All repeats it)
        self.last_note = ""              # what the last write wants said (the comments it kept in a .bak)
        self._install_lists = {}         # cache: install-gated BBG / scene lists (read p0data once per session)
        self._lists_reading = {}         # cache key -> (title, target, button, its label) while a read runs
        self._spawn = _spawn_daemon      # runs the install read off the GUI thread (a seam: a test runs it inline)
        self._install_list_read.connect(self._on_install_list_read)
        self._build_ui()

    # ------------------------------------------------------------------ UI
    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        top = QHBoxLayout()
        self.open_btn = QPushButton("Open battle.toml…")
        self.open_btn.clicked.connect(self.browse)
        top.addWidget(self.open_btn)
        self.fork_btn = QPushButton("Fork a battle…")   # ONE label with the empty-state's card (they are
                                                        # the same action; the drift read as two features)
        self.fork_btn.setToolTip("Fork a real FF9 battle background into a new editable battle.toml, then open it")
        self.fork_btn.clicked.connect(self._fork_dialog)
        self.fork_btn.setEnabled(self._run is not None and self.kit is not None)
        top.addWidget(self.fork_btn)
        self.path_lbl = QLabel("No battle map open.")   # short status; the informative empty-state is the
        self.path_lbl.setProperty("role", "muted")   # status; the informative empty-state is the host placeholder
        top.addWidget(self.path_lbl, 1)
        outer.addLayout(top)

        split = QSplitter()
        self.left = left = QWidget()          # the action column -- hidden until a battle loads (see below)
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        self.nodes = QListWidget()
        self.nodes.currentRowChanged.connect(self._on_node)
        lv.addWidget(self.nodes, 1)
        self.del_btn = QPushButton("Remove selected")
        self.del_btn.setToolTip("Remove the selected enemy slot / AI phase / patch / party-mod row "
                                "(the [battlemap] and [scene] tables can't be removed; applied on Save)")
        self.del_btn.clicked.connect(self._delete_selected)
        self.del_btn.setEnabled(False)
        lv.addWidget(self.del_btn)
        del_sc = QShortcut(QKeySequence(Qt.Key.Key_Delete), self.nodes, activated=self._delete_selected)
        del_sc.setContext(Qt.ShortcutContext.WidgetShortcut)   # Delete only when the node list has focus
        self.add_enemy_btn = QPushButton("Add enemy slot")
        self.add_enemy_btn.clicked.connect(self._add_enemy)
        self.add_enemy_btn.setEnabled(False)
        lv.addWidget(self.add_enemy_btn)
        self.add_aiphase_btn = QPushButton("Add AI phase")
        self.add_aiphase_btn.setToolTip("Add a boss-enrage AI branch: switch the enemy's attack when a stat "
                                        "drops below a fraction (only on a from-scratch minted scene, not a reskin/fork)")
        self.add_aiphase_btn.clicked.connect(self._add_ai_phase)
        self.add_aiphase_btn.setEnabled(False)
        lv.addWidget(self.add_aiphase_btn)
        self.add_patch_btn = QPushButton("Add AI / sequence patch…")
        self.add_patch_btn.setToolTip("Add a SAME-LENGTH constant patch: rewrite one AI literal (an HP threshold "
                                      "/ attack index) or one choreography operand (a Wait/Anim/Camera value) in "
                                      "place — cite an offset with 'Browse sites…' (mint-only)")
        self.add_patch_btn.clicked.connect(self._add_patch)
        self.add_patch_btn.setEnabled(False)
        lv.addWidget(self.add_patch_btn)
        self.add_player_btn = QPushButton("Add party/ability tuning…")
        self.add_player_btn.setToolTip("Tune a PLAYER-side table (stats / abilities / status / leveling) — "
                                       "mod-global, deployed with this battle")
        self.add_player_btn.clicked.connect(self._add_player)
        self.add_player_btn.setEnabled(False)
        lv.addWidget(self.add_player_btn)
        split.addWidget(left)

        right = QWidget()
        rv = QVBoxLayout(right)
        self.host_scroll = QScrollArea()
        self.host_scroll.setWidgetResizable(True)
        self.host_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.host = QWidget()
        self.host_lay = QVBoxLayout(self.host)
        self.host_scroll.setWidget(self.host)
        rv.addWidget(self.host_scroll, 1)
        btns = QHBoxLayout()
        self.save_btn = QPushButton("Save")
        self.save_btn.clicked.connect(self._save)
        self.save_btn.setEnabled(False)
        self.check_btn = QPushButton("Check")
        self.check_btn.setToolTip("Check for problems without saving — results go to the Problems dock. "
                                  "Save writes your changes to the battle.toml.")
        self.check_btn.clicked.connect(self._check)
        self.check_btn.setEnabled(False)
        btns.addWidget(self.save_btn)
        btns.addWidget(self.check_btn)
        btns.addStretch(1)
        rv.addLayout(btns)
        hint = QLabel("→ deploy on the Build & Deploy tab (open this same battle.toml there).")
        hint.setProperty("role", "muted")
        rv.addWidget(hint)
        split.addWidget(right)
        split.setSizes([200, 520])
        outer.addWidget(split, 1)
        self._placeholder()
        self.left.setVisible(False)          # no dead column of disabled buttons on an empty tab

    def _clear(self):
        while self.host_lay.count():
            it = self.host_lay.takeAt(0)
            w = it.widget()
            if w is not None:
                w.deleteLater()

    def _placeholder(self):
        """The tab's teaching empty-state -- no battle map open. Points at the two real first actions (Fork
        a real FF9 battle / open an existing battle.toml); Fork only appears when the install is available."""
        from .widgets import empty_state
        from . import icons
        self._clear()
        can_fork = self._run is not None and self.kit is not None
        self.host_lay.addWidget(empty_state(
            "", "No battle map open", icon_pixmap=icons.pixmap("battle", self.pal["muted"], 44),
            teach=("A battle map defines an encounter — its enemies, AI, formation, and rewards. "
                   "Fork one from a real FF9 battle, or open an existing battle.toml."),
            actions=[("Fork a battle…", self._fork_dialog) if can_fork else None,
                     ("Open battle.toml…", self.browse)]))
        self.host_lay.addStretch(1)

    def open_scene_id(self):
        """The minted battle-scene id of the open battle.toml (``[battlemap] scene_id``), or None. Lets the
        shell answer 'is the field's encounter scene the one open here?' for the encounter->Battle jump."""
        return ((self.data or {}).get("battlemap") or {}).get("scene_id")

    def crumb_label(self):
        """A short 'you are editing X' label for the breadcrumb when the Battle tab is active."""
        if self.path is None:
            return "no battle map open"
        sid = self.open_scene_id()
        return Path(self.path).stem + (f" — scene {sid}" if sid is not None else "")

    def apply_guided(self, guided: bool):     # noqa: ARG002  (mode is read live from forms_qt at re-mount)
        """Re-render the mounted form when the cross-tab beginner mode flips (ASK #12). This panel is
        _GUIDED-gated by construction (Full shows the donor-site / AI-facts panels inline; Guided tucks
        them behind an Advanced drawer BELOW the form), so it satisfies the lever by REBUILDING rather
        than toggling a persistent drawer -- ``_mount`` reads ``forms_qt._GUIDED`` live. Re-mount the
        current node so the flip lands now instead of on the next node selection."""
        row = self.nodes.currentRow()
        if row >= 0:
            self._on_node(row)

    # ------------------------------------------------------------------ load
    def browse(self):
        f, _ = QFileDialog.getOpenFileName(self, "Open a battle.toml", "", "TOML (*.toml)")
        if f:
            self.load(f)

    # ------------------------------------------------------------------ unsaved state (audit H3)
    def has_unsaved(self) -> bool:
        """True when the open battle differs from disk: an edited form not yet folded, or an add / remove /
        folded edit since the last load or write. Every edit here is in memory until Save, and nothing used
        to know it -- a re-open, a close or F9 threw the work away (F9 deployed the stale file)."""
        if self.path is None or self._baseline is None:
            return False
        return self._touched or self.data != self._baseline

    def save(self) -> bool:
        """Fold the mounted form and write the whole battle.toml. False (and posted) on an invalid value or
        a failed write -- the caller must not treat that as saved."""
        if self.path is None:
            return True
        self.last_error = ""
        if self._ctx and self._touched and not self._fold(self._ctx):
            problem = self._form_problem()
            self.last_error = f"an invalid value -- {problem}"
            self._post([f"Invalid value — not saved: {problem}."], [], "Save")
            return False
        if not self._write():
            return False
        self._touched = False
        if self.last_note:                                 # the comments went to a .bak: say so on every Save path
            self._post([], [self.last_note], f"Saved {self.path.name}")   # (Save All re-posts it in its summary)
        return True

    def _ask_unsaved(self) -> str:
        """``"save"`` / ``"discard"`` / ``"cancel"`` before the open battle is replaced. Headless answers
        "discard" (the old behaviour) so no test blocks on a modal."""
        if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
            return "discard"
        box = QMessageBox(self)
        box.setWindowTitle("Unsaved changes")
        box.setText(f"{Path(self.path).name} has unsaved changes.")
        box.setInformativeText("Save them before continuing?")
        box.setStandardButtons(QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard
                               | QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(QMessageBox.StandardButton.Save)
        choice = box.exec()
        return {QMessageBox.StandardButton.Save: "save",
                QMessageBox.StandardButton.Discard: "discard"}.get(choice, "cancel")

    def resolve_unsaved(self) -> bool:
        """Ask about unsaved edits; True when it is safe to drop the open battle (saved, discarded, or clean)."""
        if not self.has_unsaved():
            return True
        ans = self._ask_unsaved()
        if ans == "cancel":
            return False
        return self.save() if ans == "save" else True

    def load(self, path) -> bool:
        if not self.resolve_unsaved():                    # a re-open / drop / fork result must not eat edits
            return False
        try:
            with open(path, "rb") as fh:
                data = tomllib.load(fh)
        except Exception as e:                             # noqa: BLE001
            QMessageBox.warning(self, "Couldn't open", f"{Path(path).name}: {e}")
            return False
        if "battlemap" not in data:
            QMessageBox.warning(self, "Not a battle map", f"{Path(path).name} has no [battlemap] table.")
            return False
        shape = self._shape_problem(data)                  # a hand-corrupted list section would crash node mounting
        if shape:
            QMessageBox.warning(self, "Can't open this battle.toml", f"{Path(path).name}: {shape}")
            return False
        self.path = Path(path)
        self.data = data
        self._baseline = copy.deepcopy(data)
        self._touched = False
        bm = data.get("battlemap", {})
        is_mint = bm.get("scene_id") is not None and bool(bm.get("scene_name"))
        mode = (f"minted scene {bm.get('scene_id')} — [scene] tuning applies" if is_mint
                else "MAP-ONLY override — [scene] tuning (stats/camera/flags) needs a Fork scene to apply")
        self.path_lbl.setText(f"{self.path}    ·    {mode}")
        self.path_lbl.setProperty("state", "" if is_mint else "warn")   # a map-only override reads cautionary
        widgets.repolish(self.path_lbl)
        self._ctx = None
        self.left.setVisible(True)                         # a battle is loaded -> reveal the action column
        self._rebuild_nodes()
        self.add_enemy_btn.setEnabled(True)
        self.add_aiphase_btn.setEnabled(True)
        self.add_patch_btn.setEnabled(True)
        self.add_player_btn.setEnabled(True)
        self.check_btn.setEnabled(True)
        if self.nodes.count():
            self.nodes.setCurrentRow(0)
        if self._on_open:
            self._on_open(self.path)                       # pre-aim Build & Deploy at this battle.toml
        return True

    @staticmethod
    def _shape_problem(data):
        """A message if a known list section isn't a list of tables (so a hand-corrupted battle.toml is rejected
        cleanly instead of crashing _rebuild_nodes / form mounting), else None. battle-import output is well-formed;
        this only catches hand edits. The accessors below then trust the shape (they return the REAL list to mutate)."""
        bm = data.get("battlemap")
        if not isinstance(bm, dict):                       # `battlemap = 5`: load's .get() would raise mid-slot
            return f"[battlemap] must be a table (got {type(bm).__name__})"
        scene = data.get("scene")
        if scene is not None and not isinstance(scene, dict):
            return f"[scene] must be a table (got {type(scene).__name__})"
        scene = scene or {}
        pairs = [(f"scene.{k}", scene.get(k)) for k in ("enemy", "ai_phase", "ai_patch", "seq_patch")]
        pairs += [(k, data.get(k)) for k in bf.PLAYER_SPECS]
        for name, v in pairs:
            if v is not None and (not isinstance(v, list) or not all(isinstance(e, dict) for e in v)):
                return f"[[{name}]] must be a list of tables (got {type(v).__name__})"
        return None

    def _enemies(self):
        return (self.data.get("scene") or {}).get("enemy", []) or []

    def _ai_phases(self):
        return (self.data.get("scene") or {}).get("ai_phase", []) or []

    def _ai_patches(self):
        return (self.data.get("scene") or {}).get("ai_patch", []) or []

    def _seq_patches(self):
        return (self.data.get("scene") or {}).get("seq_patch", []) or []

    def _add_header(self, text):
        """A non-selectable separator row in the node list (a tree-section header) -- in the text ink, not
        the muted ink the sheet gives an unpickable choice (widgets.list_heading)."""
        widgets.list_heading(self.nodes, text)
        self._nodes.append((None, None))                   # keep _nodes parallel to the list rows

    def _player_rows(self):
        """[(table_key, index, entry)] for every player/ability tuning entry the battle.toml carries."""
        return [(key, i, e) for key in bf.PLAYER_SPECS for i, e in enumerate(self.data.get(key) or [])]

    def _rebuild_nodes(self):
        self.nodes.blockSignals(True)
        self.nodes.clear()
        self._nodes = []
        self.nodes.addItem("Map  ·  [battlemap]")
        self._nodes.append((_MAP, None))
        self.nodes.addItem("Formation  ·  [scene]")
        self._nodes.append((_SCENE, None))
        for i, e in enumerate(self._enemies()):
            self.nodes.addItem(f"Enemy slot {e.get('slot', i)}")
            self._nodes.append((_ENEMY, i))
        phases = self._ai_phases()
        if phases:                                         # boss-enrage AI branches (per-scene, mint-only)
            self._add_header("— AI phases (boss enrage) —")
            for i, p in enumerate(phases):
                self.nodes.addItem(f"AI phase  ·  entry {p.get('entry', '?')} "
                                   f"{p.get('stat', 'hp')}<{p.get('below', 0.5)}")
                self._nodes.append((_AIPHASE, i))
        ai_patches = self._ai_patches()
        if ai_patches:                                     # same-length AI constant patches (cite-an-offset)
            self._add_header("— AI constant patches —")
            for i, p in enumerate(ai_patches):
                self.nodes.addItem(f"AI patch  ·  @{p.get('at', '?')}  {p.get('old', '?')}→{p.get('new', '?')}")
                self._nodes.append((_AIPATCH, i))
        seq_patches = self._seq_patches()
        if seq_patches:                                    # same-length raw17 choreography operand patches
            self._add_header("— Sequence patches (choreography) —")
            for i, p in enumerate(seq_patches):
                self.nodes.addItem(f"Seq patch  ·  @{p.get('at', '?')}  {p.get('old', '?')}→{p.get('new', '?')}")
                self._nodes.append((_SEQPATCH, i))
        player = self._player_rows()
        if player:                                         # the mod-global PLAYER side, under its own header
            self._add_header("— Party & abilities (mod-global) —")
            for key, i, e in player:
                self.nodes.addItem(f"{bf.PLAYER_LABEL[key]}  ·  {e.get(bf.PLAYER_SELECTOR[key], i)}")
                self._nodes.append((key, i))
        self.nodes.blockSignals(False)

    # ------------------------------------------------------------------ node -> form
    @staticmethod
    def _deletable(kind):
        """A list-row node (enemy / ai_phase / ai_patch / seq_patch / a player-table row) can be removed; the
        [battlemap] / [scene] singletons + section headers cannot."""
        return kind in (_ENEMY, _AIPHASE, _AIPATCH, _SEQPATCH) or kind in bf.PLAYER_SPECS

    def _on_node(self, row):
        if not (0 <= row < len(self._nodes)):
            self.del_btn.setEnabled(False)
            return
        if not self._commit_active():                      # an invalid value: stay on its form, say which
            self._post([f"Invalid value — {self._form_problem()}. Fix it before leaving this form."], [], "Edit")
            prev = self._node_row_of(self._ctx)

            def hold():
                self.nodes.blockSignals(True)
                self.nodes.setCurrentRow(prev if prev is not None else -1)
                self.nodes.blockSignals(False)
            hold()
            QTimer.singleShot(0, self.nodes, hold)   # a mouse press selects AFTER this slot: hold it again
            return
        kind, idx = self._nodes[row]
        self.del_btn.setEnabled(self._deletable(kind))     # Remove targets list rows, not Map/Formation/headers
        if kind == _MAP:
            self._mount(_MAP, None, bf.BATTLEMAP_SPEC, self.data.setdefault("battlemap", {}))
        elif kind == _SCENE:
            self._mount(_SCENE, None, bf.SCENE_SPEC, self.data.setdefault("scene", {}))
        elif kind == _ENEMY:
            if 0 <= idx < len(self._enemies()):
                self._mount(_ENEMY, idx, bf.ENEMY_SPEC, self._enemies()[idx])
        elif kind == _AIPHASE:
            if 0 <= idx < len(self._ai_phases()):
                self._mount(_AIPHASE, idx, bf.AI_PHASE_SPEC, self._ai_phases()[idx])
        elif kind == _AIPATCH:
            if 0 <= idx < len(self._ai_patches()):
                self._mount(_AIPATCH, idx, bf.AI_PATCH_SPEC, self._ai_patches()[idx])
        elif kind == _SEQPATCH:
            if 0 <= idx < len(self._seq_patches()):
                self._mount(_SEQPATCH, idx, bf.SEQ_PATCH_SPEC, self._seq_patches()[idx])
        elif kind in bf.PLAYER_SPECS:                      # a player/ability tuning row
            lst = self.data.get(kind) or []
            if 0 <= idx < len(lst):
                self._mount(kind, idx, bf.PLAYER_SPECS[kind], lst[idx])
        # kind is None -> a separator header: nothing to mount

    def _node_row_of(self, ctx):
        """The node-list row a mounted form belongs to, or None."""
        if not ctx:
            return None
        try:
            return self._nodes.index((ctx["kind"], ctx["idx"]))
        except ValueError:
            return None

    def _fold_or_say(self) -> bool:
        """The Add actions replace the mounted form: fold it first, or refuse (and say why) on a bad value."""
        if self._commit_active():
            return True
        self._post([f"Invalid value — {self._form_problem()}. Fix it first."], [], "Add")
        return False

    def _form_problem(self) -> str:
        """Name the value the mounted form cannot fold: ``"<node> -- <field>: <why>"``. Every refusal (a node
        switch, an Add, Save, Check) says WHICH field; "fix the highlighted field" sent the author down a
        long form looking for one red notice. Each field is built ALONE through the same ``build_entity``
        the fold uses, so the field named is the one the fold tripped on."""
        ctx = self._ctx
        if not ctx:
            return "the open form"
        row = self._node_row_of(ctx)
        item = self.nodes.item(row) if row is not None else None
        where = " ".join(item.text().split()) if item is not None else "the open form"
        vals = read(ctx["getters"])
        for f in ctx["spec"]:
            try:
                forms.build_entity([f], vals)
            except ValueError as e:
                label, why = f.label or f.key, str(e)
                return f"{where} -- {why if why.startswith(label + ':') else f'{label}: {why}'}"
        return f"{where} -- its row is gone, so the form could not be applied"

    def _mount(self, kind, idx, spec, entity):
        self._clear()
        advanced = []                                       # byte-level helper panels -> tucked in Guided mode
        if kind == _MAP:
            loc_panel = self._location_panel(entity)        # "where is this scene fought / by whom" (warm-only)
            if loc_panel is not None:
                self.host_lay.addWidget(loc_panel)
        if kind == _ENEMY:
            base = self._donor_baseline(entity)             # read-only "what you're tuning from" panel
            if base is not None:
                self.host_lay.addWidget(self._baseline_panel(*base))
        elif kind == _SCENE:
            facts = self._donor_scene_facts()               # the donor's current rules + counts
            if facts is not None:
                self.host_lay.addWidget(self._facts_panel("Donor scene (the fork you're tuning)", facts))
        elif kind == _AIPHASE:
            ai = self._donor_ai_facts()                     # the entry/tag + attack indices (B_MEMBER facts)
            if ai is not None:
                advanced.append(self._ai_facts_panel(*ai))
        elif kind in (_AIPATCH, _SEQPATCH):                 # the donor-site offset picker (fills offset + guard)
            advanced.append(self._sites_panel(kind))
        form, getters = build_form(spec, forms.entity_to_values(spec, entity), self.pal,
                                   on_change=self._mark_touched)
        self.host_lay.addWidget(form)
        # Phase 7: in Guided mode the byte-level donor-site / AI-facts panels tuck behind an Advanced drawer
        # BELOW the form (a newcomer tunes the form; an expert opens it, or runs Full mode for them inline).
        from . import forms_qt
        if advanced and forms_qt._GUIDED:
            drawer = widgets.disclosure("Advanced — donor sites / AI facts")
            for _p in advanced:
                drawer.content_layout.addWidget(_p)
            self.host_lay.addWidget(drawer)
        else:
            for _p in advanced:
                self.host_lay.addWidget(_p)
        self.host_lay.addStretch(1)
        self._ctx = {"kind": kind, "idx": idx, "spec": spec, "getters": getters}
        self._touched = False                               # a fresh form holds exactly what the data holds
        self.save_btn.setEnabled(True)

    # ------------------------------------------------------------------ donor baseline (read-only)
    def _donor_scene_path(self):
        """The forked scene's raw16 (the donor enemy stats), or None for an override/repoint battle.toml that
        has no forked ``scene/`` dir. Mirrors ``BattleProject.scene_dir`` = the toml's folder / ``scene``."""
        if not self.path:
            return None
        return self.path.parent / "scene" / "dbfile0000.raw16.bytes"

    def _donor_baseline(self, enemy):
        p = self._donor_scene_path()
        if not p or not p.is_file():
            return None
        try:
            return donor_baseline(p.read_bytes(), enemy)
        except OSError:
            return None

    def _donor_scene_facts(self):
        p = self._donor_scene_path()
        if not p or not p.is_file():
            return None
        try:
            return donor_scene_facts(p.read_bytes())
        except OSError:
            return None

    def _donor_ai_facts(self):
        p = self._donor_scene_path()                        # scene/dbfile0000.raw16.bytes -> the scene/ dir
        if not p or not p.is_file():
            return None
        eb = p.parent / "eb" / "us.eb.bytes"
        if not eb.is_file():
            return None
        mes = p.parent / "mes" / "us.mes"
        try:
            return donor_ai_facts(eb.read_bytes(), p.read_bytes(), mes.read_bytes() if mes.is_file() else None)
        except OSError:
            return None

    # ------------------------------------------------------------------ same-length patch sites (read-only picker)
    def _donor_patch_blob(self, kind):
        """The forked-scene source a same-length patch ADDRESSES: the AI ``.eb`` (ai_patch) / the raw17
        (seq_patch). None for a non-mint override (no forked ``scene/`` dir)."""
        sp = self._donor_scene_path()                       # scene/dbfile0000.raw16.bytes -> the scene/ dir
        if not sp:
            return None
        sd = sp.parent
        return sd / "eb" / "us.eb.bytes" if kind == _AIPATCH else sd / "btlseq.raw17.bytes"

    def _donor_patch_sites(self, kind):
        """``[(offset, value, where, lo, hi[, seq])]`` the patch form can cite, or None (no forked scene /
        unparsable bytes). Wraps the pure :func:`ai_patch_sites` / :func:`seq_patch_sites` with the file read."""
        p = self._donor_patch_blob(kind)
        if not p or not p.is_file():
            return None
        try:
            blob = p.read_bytes()
        except OSError:
            return None
        return ai_patch_sites(blob) if kind == _AIPATCH else seq_patch_sites(blob)

    def _sites_panel(self, kind):
        """A read-only header above the patch form: how many sites the fork exposes + a 'Browse sites…' button
        that fills Offset + Current value (so the user never needs `battle-ai`/`battle-seq --sites`)."""
        which = "AI constants" if kind == _AIPATCH else "sequence operands"
        box = widgets.section("Donor sites — pick an offset to patch")
        v = box.content_layout
        v.setContentsMargins(8, 4, 8, 4)
        v.setSpacing(4)
        sites = self._donor_patch_sites(kind)
        if sites is None:
            note = widgets.caption("No forked scene to read — a same-length patch only applies to a MINTED fork (re-fork "
                                   "WITH a Fork scene). You can still type an offset by hand, but it won't take effect here.")
            note.setProperty("state", "warn")
            v.addWidget(note)
            return box
        row = QHBoxLayout()
        lbl = QLabel(f"{len(sites)} patchable {which} in this fork.")
        lbl.setProperty("role", "muted")
        row.addWidget(lbl, 1)
        btn = QPushButton("Browse sites…")
        btn.setEnabled(bool(sites))
        btn.clicked.connect(lambda: self._browse_sites(kind))
        row.addWidget(btn)
        v.addLayout(row)
        return box

    def _browse_sites(self, kind):
        """Pick a donor site → fill the current patch form's Offset (``at``) + Current value (``old``) guard
        (and, for seq, the owning ``seq``). Commits the user's typed ``new`` first, then remounts the form."""
        if not self._ctx or self._ctx["kind"] != kind:
            return
        sites = self._donor_patch_sites(kind)
        if not sites:
            return
        rows, by_disp = [], {}
        for s in sites:
            offset, value, where, lo, hi = s[0], s[1], s[2], s[3], s[4]
            disp = f"@{offset}  ·  now {value}  ·  {where}  ·  {lo}–{hi}"
            rows.append(disp)
            by_disp[disp] = s
        chosen = self._choose("Patchable sites", rows)
        if not chosen:
            return
        s = by_disp[chosen]
        idx = self._ctx["idx"]
        if not self._commit_active():                       # fold the user's typed `new` first -- but if it's
            self._post([f"Invalid value — {self._form_problem()}. Fix it before browsing sites."], [],
                       "Browse sites")
            return                                          # invalid, bail (don't silently revert it to default)
        tgt = self._target(kind, idx)
        if tgt is None:
            return
        tgt["at"], tgt["old"] = int(s[0]), int(s[1])
        if kind == _SEQPATCH and len(s) > 5:                # default the owning-attack cross-check
            tgt["seq"] = int(s[5])
        self._rebuild_nodes()                               # the node label shows at / old
        self.nodes.blockSignals(True)                       # restore the highlight WITHOUT re-committing the
        self._select_node(kind, idx)                        # (now stale) old form's widgets over our new values
        self.nodes.blockSignals(False)
        spec = bf.AI_PATCH_SPEC if kind == _AIPATCH else bf.SEQ_PATCH_SPEC
        self._mount(kind, idx, spec, tgt)                   # remount fresh so the form shows the filled offset/old

    def _ai_facts_panel(self, attacks, ai_funcs):
        import html
        box = widgets.section("Donor AI (this fork) — indices for the form below")
        v = box.content_layout
        v.setContentsMargins(8, 4, 8, 4)
        v.setSpacing(3)
        enrage = [f"entry {e}, function {t}" for (e, _ty, t, _r, n) in ai_funcs if n == 1]   # exactly one Attack
        e_txt = " · ".join(enrage) if enrage else ("none — no AI function has exactly one Attack to gate the "
                                                   "enrage on (you'd need to author one in the battle AI script first)")
        e_lbl = QLabel(f"<b>Enrage-able</b> → set <b>Enemy AI entry</b> / <b>AI function</b> to: {html.escape(e_txt)}")
        e_lbl.setWordWrap(True)
        e_lbl.setProperty("role", "muted")
        v.addWidget(e_lbl)
        if attacks:
            atk = " · ".join(f"{i}={html.escape(str(nm))}" for i, nm in attacks)
            a_lbl = QLabel(f"<b>Attacks</b> (then / else): {atk}")
            a_lbl.setWordWrap(True)
            a_lbl.setProperty("role", "muted")
            v.addWidget(a_lbl)
        other = [f"entry {e} fn {t} ({n} atk)" for (e, _ty, t, _r, n) in ai_funcs if n != 1]
        if other:
            o_lbl = widgets.caption(f"other AI funcs: {html.escape(' · '.join(other))}")
            v.addWidget(o_lbl)
        return box

    def _location_panel(self, battlemap):
        """Read-only 'where is this scene fought in the real game / by whom' for the ``[battlemap]`` node --
        WARM ONLY (``locate.cached_map``), best-effort. None when there's no scene id, no warm index, or no
        install (never builds, never blocks -- the Info Hub's Build button owns the census). Purely additive
        context for a fork/override -- the same 'found in' line the ``battle-scene`` CLI prints."""
        sid = battlemap.get("scene_id")
        if not isinstance(sid, int):
            return None
        try:
            from ..battle import locate as loc
            if loc.cached_map() is None:                    # cold -> no panel (the Info Hub owns the build)
                return None
            places = loc.scene_places(sid)
            mons = [m for m in (loc.monster_names(sid) or []) if m]
        except Exception:                                   # noqa: BLE001 -- purely additive, never fatal
            return None
        if not places and not mons:
            return None
        pairs = [("Monsters", ", ".join(mons) or "(no name data)")]
        for g in places:
            loc_name = g["arc_name"] or "an unmapped field"
            pairs.append((loc_name, f"field(s) {', '.join(str(f) for f in g['fields'])} ({'/'.join(g['kinds'])})"))
        return self._facts_panel("Fought in the real game", pairs)

    def _baseline_panel(self, type_no, pairs):
        return self._facts_panel(f"Donor baseline — enemy type {type_no} (the forked stats you're tuning from)", pairs)

    def _facts_panel(self, title, pairs, per_row=6):
        """A read-only grid of (label, value) facts in a titled box (the donor enemy baseline / scene rules)."""
        box = widgets.section(title)
        grid = QGridLayout()
        box.content_layout.addLayout(grid)
        grid.setContentsMargins(8, 4, 8, 4)
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(2)
        for i, (label, val) in enumerate(pairs):
            r, c = divmod(i, per_row)
            cell = QLabel(f"{label} <b>{val}</b>")
            cell.setProperty("role", "muted")
            grid.addWidget(cell, r, c)
        return box

    def _target(self, kind, idx):
        """The dict a (kind, idx) node edits, or None if the index is out of range (a stale _ctx after its row
        was removed) -- so the shared commit primitive can no-op instead of raising."""
        if kind == _MAP:
            return self.data.setdefault("battlemap", {})
        if kind == _SCENE:
            return self.data.setdefault("scene", {})
        getter = {_ENEMY: self._enemies, _AIPHASE: self._ai_phases,
                  _AIPATCH: self._ai_patches, _SEQPATCH: self._seq_patches}.get(kind)
        lst = getter() if getter else (self.data.get(kind) if kind in bf.PLAYER_SPECS else None)
        return lst[idx] if isinstance(lst, list) and 0 <= idx < len(lst) else None

    def _fold(self, ctx) -> bool:
        """Apply the form's values to its target dict in place (pop the spec keys, keep any non-spec keys --
        e.g. the [scene] form must not drop the enemy list). Returns False on an invalid value / stale target."""
        try:
            entity = forms.build_entity(ctx["spec"], read(ctx["getters"]))
        except ValueError:
            return False
        tgt = self._target(ctx["kind"], ctx["idx"])
        if tgt is None:                                    # the row this form pointed at is gone -> nothing to commit
            return False
        for f in ctx["spec"]:
            tgt.pop(f.key, None)
        tgt.update(entity)
        return True

    def _commit_active(self) -> bool:
        """Fold the mounted form IF it was edited. An untouched form is not folded: a fold re-derives the
        entity through the spec, which can normalise keys the user never changed, and that would read as an
        unsaved edit on every node click."""
        if not self._ctx or not self._touched:
            return True
        if not self._fold(self._ctx):
            return False
        self._touched = False
        return True

    def _mark_touched(self):
        self._touched = True

    # ------------------------------------------------------------------ save / add / check
    def _save(self):
        if not self._ctx:
            return
        if not self._fold(self._ctx):
            self._post([f"Invalid value — not saved: {self._form_problem()}."], [], "Save")
            return
        if not self._write():
            return
        self._touched = False
        self._rebuild_nodes()                              # a slot's number may have changed
        if self._ctx:                                      # re-highlight the saved row + re-arm Remove (clear()
            self._select_node(self._ctx["kind"], self._ctx["idx"])   # left currentRow at -1 with del_btn stale)
        self._post([], [self.last_note] if self.last_note else [], f"Saved {self.path.name}",
                   clean=f"Saved {self.path.name}")

    def _add_enemy(self):
        if not self.data or not self._fold_or_say():
            return
        enemies = self.data.setdefault("scene", {}).setdefault("enemy", [])
        used = {e.get("slot") for e in enemies}
        enemies.append({"slot": next((s for s in range(4) if s not in used), len(enemies))})
        self._rebuild_nodes()
        # land on the new enemy's form (the last ENEMY row, before any player header/rows)
        self._select_node(_ENEMY, len(enemies) - 1)

    def _add_ai_phase(self):
        if not self.data or not self._fold_or_say():
            return
        phases = self.data.setdefault("scene", {}).setdefault("ai_phase", [])
        phases.append({"entry": 1, "tag": 5, "stat": "hp", "below": 0.5, "then": 1, "else": 0})
        self._rebuild_nodes()
        self._select_node(_AIPHASE, len(phases) - 1)

    def _add_patch(self):
        if not self.data or not self._fold_or_say():
            return
        kind = self._pick_patch_kind()
        if not kind:
            return
        lst = self.data.setdefault("scene", {}).setdefault(kind, [])
        lst.append({"at": 0, "old": 0, "new": 0})          # Browse sites… fills at/old against the donor
        self._rebuild_nodes()
        self._select_node(kind, len(lst) - 1)              # land on the new patch's form (+ its Browse panel)

    def _pick_patch_kind(self):
        """A small dialog to choose AI-constant vs sequence patch. Returns the kind key, or None."""
        dlg = QDialog(self)
        dlg.setWindowTitle("Add a same-length patch")
        lay = QVBoxLayout(dlg)
        lbl = QLabel("Which same-length patch? Both cite a byte offset (use 'Browse sites…' on the form) and "
                     "guard on the value there now — mint-only, applied to the forked scene.")
        lbl.setWordWrap(True)
        lay.addWidget(lbl)
        combo = QComboBox()
        combo.addItem("AI constant  ·  [[scene.ai_patch]]  (HP threshold / attack index / Wait)", _AIPATCH)
        combo.addItem("Choreography  ·  [[scene.seq_patch]]  (a Wait / Anim / Camera operand)", _SEQPATCH)
        lay.addWidget(combo)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        lay.addWidget(bb)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return None
        return combo.currentData()

    def _add_player(self):
        if not self.data or not self._fold_or_say():
            return
        key = self._pick_player_table()
        if not key:
            return
        self.data.setdefault(key, []).append(dict(bf.PLAYER_DEFAULT[key]))
        self._rebuild_nodes()
        self._select_node(key, len(self.data[key]) - 1)    # land on the new row's form

    def _select_node(self, kind, idx):
        for r, node in enumerate(self._nodes):
            if node == (kind, idx):
                self.nodes.setCurrentRow(r)
                return

    # ------------------------------------------------------------------ delete a list row
    def _delete_selected(self):
        """Remove the selected list row (enemy / ai_phase / ai_patch / seq_patch / a player-table row) after a
        confirm. In-memory like the Add actions — persisted on Save. Map / Formation / headers are not removable."""
        row = self.nodes.currentRow()
        if not (0 <= row < len(self._nodes)):
            return
        kind, idx = self._nodes[row]
        if not self._deletable(kind):
            return
        if not self._confirm_delete(self.nodes.item(row).text()):
            return
        if not self._delete_node(kind, idx):               # bad index (parallel lists drifted) -> keep the form
            return
        self._ctx = None                                   # success: the mounted form's row is gone -> don't commit it
        self._touched = False
        self._rebuild_nodes()
        siblings = [r for r, (k, _i) in enumerate(self._nodes) if k == kind]
        target = siblings[min(idx, len(siblings) - 1)] if siblings else 0   # a remaining sibling, else Map
        if 0 <= target < self.nodes.count():
            self.nodes.setCurrentRow(target)               # -> _on_node mounts it (or Map) + re-arms del_btn

    def _delete_node(self, kind, idx) -> bool:
        """Drop ``(kind, idx)`` from its backing list, popping an emptied container key so the saved TOML stays
        clean (no ``ai_phase = []``). Returns False on a bad kind/index."""
        if kind == _ENEMY:
            lst, scene_key = self._enemies(), "enemy"
        elif kind == _AIPHASE:
            lst, scene_key = self._ai_phases(), "ai_phase"
        elif kind == _AIPATCH:
            lst, scene_key = self._ai_patches(), "ai_patch"
        elif kind == _SEQPATCH:
            lst, scene_key = self._seq_patches(), "seq_patch"
        elif kind in bf.PLAYER_SPECS:
            lst, scene_key = (self.data.get(kind) or []), None
        else:
            return False
        if not (0 <= idx < len(lst)):
            return False
        del lst[idx]
        if scene_key is not None:                          # a [scene] sub-table: pop it from scene when emptied
            scene = self.data.get("scene") or {}
            if scene_key in scene and not scene[scene_key]:
                scene.pop(scene_key, None)
            if isinstance(scene, dict) and not scene:       # the last sub-table gone + no scalars -> drop empty [scene]
                self.data.pop("scene", None)
        elif kind in self.data and not self.data[kind]:    # a top-level player table: pop the [[<kind>]] array
            self.data.pop(kind, None)
        return True

    def _confirm_delete(self, label) -> bool:
        r = QMessageBox.question(self, "Remove", f"Remove “{label.strip()}”?\n\n(Applied when you Save.)",
                                 QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                 QMessageBox.StandardButton.No)
        return r == QMessageBox.StandardButton.Yes

    def _pick_player_table(self):
        """A small dialog to pick which player/ability table to add a row to. Returns its key, or None."""
        dlg = QDialog(self)
        dlg.setWindowTitle("Add party / ability tuning")
        lay = QVBoxLayout(dlg)
        lbl = QLabel("Tune which player-side table? It's mod-GLOBAL — deployed with this battle and applied "
                     "to the whole game.")
        lbl.setWordWrap(True)
        lay.addWidget(lbl)
        combo = QComboBox()
        for key, label, *_ in bf.PLAYER_TABLES:
            combo.addItem(label, key)
        lay.addWidget(combo)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        lay.addWidget(bb)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return None
        return combo.currentData()

    def _write(self) -> bool:
        self.last_note = ""
        kept = None
        try:                                               # a battle.toml: [scene] is a big FORMATION table, NOT
            text = _model.dumps(self.data, inline_table_keys=frozenset(),   # the field.toml inline Blender-ref --
                                root_order=("battlemap", "scene"))          # so emit real [scene]/[[scene.enemy]]
            kept = self._keep_commented_original()                          # sections (+ lead with the map id)
            # staged through a sibling .tmp + os.replace: a crash or a full disk mid-write leaves the old file
            fsutil.atomic_write_text(self.path, text, encoding="utf-8", newline="\n")
            self._baseline = copy.deepcopy(self.data)
        except Exception as e:                             # noqa: BLE001
            self._drop_unneeded_copy(kept)
            self.last_error = f"Save failed: {e}"
            self._post([f"Save failed: {e}"], [], "Save")
            return False
        if kept is not None:
            self.last_note = (f"Save does not keep comments, so {self.path.name} as it was, with its comments, "
                              f"is kept beside it as {kept.name}.")
        return True

    def _keep_commented_original(self):
        """Copy the file on disk to ``<name>.bak`` when the rewrite is about to drop its comments; the copy's
        path, or None when there were none. Save emits the TOML from parsed data, so battle-import's guidance
        (the commented-out keys, the build and deploy commands) went on the first Save. Splicing edits into
        the original text is the full fix and a large one; warning first would still lose the comments on
        Yes, and would put a question inside Save All and F9. A .bak keeps every comment and asks nothing,
        and a .bak is never overwritten (``fsutil.backup_copy``). After the rewrite the file holds no
        comments, so this copies once per commented version that is WRITTEN: a write that fails takes its
        copy back (:meth:`_drop_unneeded_copy`), so retrying a refused Save does not pile up .bak, .bak.2,
        .bak.3 of the same bytes. Raises OSError: no copy, no write."""
        try:
            old = self.path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return None                                    # gone or unreadable: no comments on disk to keep
        if not has_toml_comment(old):
            return None
        return fsutil.backup_copy(self.path, self.path.parent, self.path.name + ".bak")

    def _drop_unneeded_copy(self, kept):
        """After a FAILED write: remove the .bak :meth:`_keep_commented_original` just made -- but only while
        the file on disk still holds those very bytes, so the comments are never left with no copy at all.
        The next Save makes the copy again."""
        if kept is None:
            return
        try:
            if kept.read_bytes() == self.path.read_bytes():
                kept.unlink()
        except OSError:
            pass                                           # can't tell, or can't remove: keeping a copy is safe

    def _check(self):
        if not self.path:
            return
        # validate WHAT'S SHOWN; Check does NOT persist (Save is the only writer -- so "applied on Save" stays
        # true). A form that does not fold is not what's shown: checking the data behind it reported a stale
        # battle as clean, so say which value is wrong and check nothing.
        if not self._commit_active():
            self._post([f"Check did not run — {self._form_problem()}. Fix that value, then Check again."],
                       [], f"Check {self.path.name}")
            return
        errs = []
        try:
            from ..battle.build import BattleProject, validate_battle
            errs = list(validate_battle(BattleProject(self.data, self.path.parent)))   # the in-memory dict
        except Exception as e:                             # noqa: BLE001
            errs = [f"{type(e).__name__}: {e}"]
        self._post(errs, [], f"Check {self.path.name}", clean=f"{self.path.name} — no problems")

    def _post(self, errs, warns, subject, clean=None):
        """Route a Check/Save result to the Problems dock (verdict + rows), or the Output console if undocked."""
        errs, warns = list(errs), list(warns)
        if self._problems is not None:
            v = fb.classify(errs, warns, subject=subject, clean_headline=clean or f"{subject} — OK")
            self._problems(v, fb.problems(errs, warns))
        elif self._output is not None:
            body = "\n".join(errs + warns)
            self._output(f"{clean or subject}{(chr(10) + body) if body else ''}\n")

    # ------------------------------------------------------------------ fork a real battle background
    def _fork_argv(self, bbg, out, fork_scene=None):
        """The ``ff9mapkit battle-import`` argv that forks a real BBG's geometry into an editable battle.toml."""
        a = [sys.executable, "-m", "ff9mapkit", "battle-import", str(bbg), "--out", str(out)]
        if fork_scene:
            a += ["--fork-scene", str(fork_scene)]
        return a

    def _run_fork(self, bbg, out, fork_scene=None):
        """Shell out battle-import (streams to the Output dock) and AUTO-OPEN the result on success."""
        if not self._run or not self.kit:
            return
        Path(out).mkdir(parents=True, exist_ok=True)
        self._run(self._fork_argv(bbg, out, fork_scene), cwd=self.kit, subject=f"Fork battle {bbg}",
                  ok_headline=f"Forked {bbg} → {out}", ok_next="Opening the new battle.toml…",
                  fail_hint="Forking a battle needs UnityPy + your FF9 install (like forking a field).",
                  on_finished=lambda code: self._after_fork(code, out))

    def _after_fork(self, code, out):
        """battle-import done -> open the battle.toml it wrote (only on a clean exit)."""
        toml = Path(out) / "battle.toml"
        if code == 0 and toml.is_file():
            self.load(str(toml))

    def _pick_out(self, line_edit):
        d = QFileDialog.getExistingDirectory(self, "Folder to write the battle into")
        if d:
            line_edit.setText(d)

    @staticmethod
    def _browse_row(line_edit, on_browse):
        """A line edit + a 'Browse…' button in one row (for the install-gated BBG / scene pickers).
        ``on_browse(button)`` is handed its own button, so a slow read can show itself on it."""
        row = QWidget()
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(line_edit, 1)
        b = QPushButton("Browse…")
        b.clicked.connect(lambda _=False: on_browse(b))
        h.addWidget(b)
        return row

    def _pick_install_list(self, title, loader, target, cache_key, button=None):
        """Browse an INSTALL-gated list (BBGs / battle scenes, read from p0data via UnityPy) into ``target``.
        The first use reads the install on a worker thread -- measured on the owner's machine: ~1.0 s to
        import UnityPy plus ~0.2-0.3 s to scan the 161 MB p0data2.bin warm, more on a cold disk, all of it a
        frozen window on the GUI thread. ``button`` (the row's Browse…) says "Reading install…" meanwhile,
        and the list opens when the read lands. Cached per session; a clean warning if the install / UnityPy
        is absent (so a no-install workstation degrades gracefully instead of tracing back)."""
        rows = self._install_lists.get(cache_key)
        if rows is not None:
            return self._offer_install_list(title, rows, target)
        req = self._lists_reading.get(cache_key)
        if req is not None:                                # already reading: no second read, but the one that
            self._retarget_read(cache_key, req, title, target, button)   # runs opens into THIS Browse's dialog
            return None
        self._lists_reading[cache_key] = (title, target, button, self._mark_reading(button))
        sig = self._install_list_read

        def work():
            try:
                res = list(loader())
            except Exception as e:                         # noqa: BLE001 -- no install / no UnityPy / read error
                res = e
            try:
                sig.emit(cache_key, res)                   # queued back to the GUI thread
            except RuntimeError:
                pass                                       # the doc was torn down mid-read: nothing to tell

        self._spawn(work)
        return None

    @staticmethod
    def _mark_reading(button):
        """Show a running read on ``button`` (off, "Reading install…"); its own label, to put back after."""
        if button is None:
            return ""
        label = button.text()
        button.setEnabled(False)
        button.setText("Reading install…")
        return label

    @staticmethod
    def _unmark_reading(button, label):
        if button is not None and _alive(button):
            button.setEnabled(True)
            button.setText(label)

    def _retarget_read(self, cache_key, req, title, target, button):
        """A Browse while that list is still being read: the read already running serves it. Point the request
        at the NEWEST dialog -- the Fork dialog is rebuilt on every open, so a Browse in a reopened dialog used
        to be a dead click (no busy label, and the landed read went to the closed dialog's hidden button and
        opened nothing). The old button gets its label back; this one shows the read."""
        _t, _tg, old_button, old_label = req
        if button is not None and button is old_button:
            label = old_label                              # the same button again: it already shows the read
        else:
            self._unmark_reading(old_button, old_label)
            label = self._mark_reading(button)
        self._lists_reading[cache_key] = (title, target, button, label)

    @staticmethod
    def _request_open(target, button):
        """True while the dialog that asked for a list is still up (a request with no button: its target lives)."""
        if not _alive(target):
            return False
        return button is None or (_alive(button) and button.window().isVisible())

    def _on_install_list_read(self, cache_key, res):
        """GUI thread: the install read landed. Restore its button, then warn, or cache and open the list --
        unless the Fork dialog closed during the read: then the list stays cached for the next Browse, and
        a failure goes to the Output console rather than a box about a dialog that is gone."""
        req = self._lists_reading.pop(cache_key, None)
        if req is None:
            return None
        title, target, button, label = req
        self._unmark_reading(button, label)
        is_open = self._request_open(target, button)
        if isinstance(res, Exception):
            text = (f"Couldn't read {title.lower()} — forking a battle needs UnityPy + your FF9 install."
                    f"\n\n{type(res).__name__}: {res}")
            if is_open:
                return self._warn(title, text)
            return self._say_late(f"{title}: {' '.join(text.split())}")
        self._install_lists[cache_key] = res
        if not is_open:
            return None
        return self._offer_install_list(title, res, target)

    def _say_late(self, text):
        """A result nobody is waiting for (its dialog closed): the Output console, never a modal box."""
        if self._output is not None:
            self._output(text + "\n")
        else:
            self._post([text], [], "Fork battle")
        return None

    def _offer_install_list(self, title, rows, target):
        if not rows:
            return self._inform(title, f"No {title.lower()} found in your install.")
        name = self._choose(title, rows)
        if name:
            target.setText(name)
        return None

    def _warn(self, title, text):
        return QMessageBox.warning(self, title, text)

    def _inform(self, title, text):
        return QMessageBox.information(self, title, text)

    def _choose(self, title, rows):
        """A simple searchable single-pick list dialog over ``rows`` (names); the chosen name, or None."""
        dlg = QDialog(self)
        dlg.setWindowTitle(title)
        lay = QVBoxLayout(dlg)
        q = QLineEdit()
        q.setPlaceholderText("Filter…")
        lay.addWidget(q)
        lst = QListWidget()
        lst.addItems(rows)
        lay.addWidget(lst, 1)

        def refill(t):
            lst.clear()
            lst.addItems([r for r in rows if t.lower() in r.lower()])
            if lst.count():                    # clear() dropped the current row: without this, filter
                lst.setCurrentRow(0)           # -> Enter (or OK) picked NOTHING and the dialog returned None
        q.textChanged.connect(refill)
        lst.itemDoubleClicked.connect(lambda _i: dlg.accept())
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        lay.addWidget(bb)
        widgets.fit_dialog(dlg, ch=48, list_rows=16)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return None
        it = lst.currentItem()
        return it.text() if it else None

    def _fork_dialog(self):
        if not self._run or not self.kit:
            return
        from ..battle import extract as _ex
        dlg = QDialog(self)
        dlg.setWindowTitle("Fork a battle background")
        form = QFormLayout(dlg)
        bbg = QLineEdit()
        bbg.setPlaceholderText("BBG_B013  (Browse… to pick from your install)")
        form.addRow("Background (BBG)", self._browse_row(
            bbg, lambda b: self._pick_install_list("Battle backgrounds", _ex.list_battle_maps, bbg, "bbg", b)))
        donor = QLineEdit()
        donor.setPlaceholderText("optional — e.g. EF_R007 (mints a brand-new, separately-triggerable scene)")
        form.addRow("Fork scene", self._browse_row(
            donor, lambda b: self._pick_install_list("Battle scenes", _ex.list_battle_scenes, donor, "scene", b)))
        outrow = QWidget()
        oh = QHBoxLayout(outrow)
        oh.setContentsMargins(0, 0, 0, 0)
        out = QLineEdit(str(Path.home() / "ff9field" / "fight"))
        browse = QPushButton("Browse…")
        browse.clicked.connect(lambda: self._pick_out(out))
        oh.addWidget(out, 1)
        oh.addWidget(browse)
        form.addRow("Write to", outrow)
        hint = QLabel("Forks the real BBG's geometry into an editable battle.toml (needs UnityPy + your FF9 "
                      "install). A bare BBG OVERRIDES that real map; add a Fork scene to mint a new one. The "
                      "result opens here when it's done.")
        hint.setWordWrap(True)
        hint.setProperty("role", "muted")
        form.addRow(hint)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        form.addRow(bb)
        widgets.fit_dialog(dlg, ch=84)                 # BBG name + a Write-to PATH: give the path room
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        b, o = bbg.text().strip(), out.text().strip()
        if not b or not o:
            QMessageBox.warning(self, "Fork battle", "Enter a BBG name and an output folder.")
            return
        self._run_fork(b, o, donor.text().strip() or None)

"""The World tab's recipe bar (overworld editor rung C3): the draft as a ``world-fuse`` recipe.

Every Accept of a carry tool is one row of the draft's recipe (``world.draft.history``). The bar says how many, walks
them with Undo and Redo (byte for byte, from each step's snapshots: no verb re-runs), saves them as a TOML that
``world-fuse`` composes (``world.recipe.dumps``), and opens one: a fresh draft, then each row composed by
``world-fuse`` itself, one job per row, so every row is its own undoable step.

THE CLI STAYS THE ORACLE here too: opening a recipe never carves in the Workspace's process.

EDITING A PLACED STEP (rung C9): a click on the 3D view picks the step placed there (``world.recipe.step_at``), and
the bar's second row names it, with Edit and Delete. Edit lifts the step and the ones after it out of the draft
(``world.draft.begin_edit``) and opens the step's own card on its row; the card's Accept writes the edited shape in
its place. Delete puts nothing in its place. Then the steps after it go back on top in their order: each REPLAYED
from its record where no block it reads changed (``draft.dirty_after``), else composed again by ``world-fuse``. A
step that refuses on the new ground stops the edit, and the draft goes back exactly as it was. The lift, every
put-back step's own draft work (a replay, a whole-map step's snapshot and record, the close) and a Cancel edit's
undoing run on the bar's worker, the bar holding the draft meanwhile: on the window's thread each froze it for seconds
(GUI audit :441). A cancel asked while a step runs there waits for that step's end -- never on the window's thread --
and one asked once every step is back on top is refused: the edit is closing, and lands as it is.

ONE WORKSPACE AT A TIME: while the bar holds a draft -- or a card of the tab writes it -- the Workspace holds the
draft's OS lock (``world.draft.take_hold``), asked live at each write (the bar's Edit, Delete, Undo, Redo and Open, a
card's Accept, Promote, Revert promote and Discard: :meth:`RecipeBar.hold_for_card`). So an edit another Workspace
left open is cancelled only when no live Workspace holds it -- one that closed or died mid-edit. A live one's edit is
its own: this bar stands aside, its writes and the cards waiting, until that edit closes there (GUI audit :100).
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QMessageBox, QPushButton, QWidget

from . import widgets
from .worldforest import JobRunner, StepWorker, discard_words, kit_cwd

FOREIGN_POLL_MS = 2000                                   # how often a bar standing aside reads the draft again


def _said(err) -> str:
    """An error's text as the start of a sentence."""
    s = str(err)
    return s[:1].upper() + s[1:]


def _short(err) -> str:
    """An error in a few words, for a status line: an OSError's own text and its file's name, not the paths (a
    WinError's two full paths took the held bar's whole row: round 6, its render)."""
    if isinstance(err, OSError) and err.strerror:
        return err.strerror + (f" ({Path(err.filename).name})" if err.filename else "")
    s = str(err)
    return s if len(s) <= 120 else s[:117] + "..."


def _why(err) -> str:
    """Why a step failed, for a stop's note: a refusal's own words (a ValueError or the disk's OSError), anything else
    with its kind (a bug's words alone read as a refusal)."""
    return _short(err) if isinstance(err, (ValueError, OSError)) else f"{type(err).__name__}: {_short(err)}"


class RecipeBar(QWidget):
    """``source_fn()`` the mod folder the tab shows; ``game_fn()`` the install; ``on_changed(draft)`` re-reads the
    view and the tools after the draft moved; ``on_select(step)`` marks the picked step on the view (None: no step);
    ``on_edit(row, label)`` opens the step's card on its row; ``on_hold(held)`` says when the bar holds the draft
    (:meth:`holding`: the folder must not change under it); ``cards_writing()`` says a card's job is writing now. ``runner``, ``ask``, ``save_path_fn(default)`` /
    ``open_path_fn()`` (file dialogs) and ``drafts_root`` are the test and snap seams. ``sync``: Open...'s draft
    copy and history steps inline (default: when a runner is injected, a test's or a snap's), else on a worker.
    ``on_note(note, state)``: a card that says the bar's closing word itself -- the coast card back after the island
    edit its Accept opened (rung C38) -- returns the bar's own short line for it (the whole note in its tooltip), else
    None: beside an open card a long note wrapped the bar's narrow line to seven lines at 150% and clipped the card."""

    def __init__(self, pal, *, game_fn, source_fn, on_changed=None, runner=None, drafts_root=None, ask=None,
                 save_path_fn=None, open_path_fn=None, on_select=None, on_edit=None, on_hold=None,
                 cards_writing=None, sync=None, disc_fn=None, on_note=None, on_layout=None):
        super().__init__()
        self.pal = pal
        self._disc_fn = disc_fn or (lambda: 1)           # the world: 1, or a blank world's 9 (its own draft: C31)
        self._game_fn, self._source_fn, self._on_changed = game_fn, source_fn, on_changed
        self._on_hold = on_hold
        self._on_note = on_note
        self._cards_writing = cards_writing or (lambda: False)
        self._steps = StepWorker(sync=(runner is not None) if sync is None else bool(sync))
        self._runner = runner or JobRunner()
        self._drafts_root = drafts_root
        self._ask = ask or (lambda title, text: QMessageBox.question(self, title, text)
                            == QMessageBox.StandardButton.Yes)
        self._save_path_fn = save_path_fn or self._save_dialog
        self._open_path_fn = open_path_fn or self._open_dialog
        # A fused layout ([[placement]] tables) is no editor recipe -- RC.loads refuses it -- but it IS what world-fuse
        # deploys: Open hands it to the tab's layout deploy (path -> None) instead of a dead end (tutorial 16).
        self._on_layout = on_layout
        self._queue = None                               # an opened recipe's rows still to compose
        self._on_select, self._on_edit = on_select, on_edit
        self._sel = None                                 # the picked step's index (rung C9), or None
        self._edit = None                                # the open edit of a placed step, or None
        self._job = None                                 # "revert" / "promote" while an in-game step's job runs (C19)
        self._prep = None                                # the in-game step being taken out of the game to edit
        self._stuck = None                               # (draft, short, full) while an edit's cancel is refused
        self._closing_tried = False                      # a close tried a held edit's cancel once (R6-5)
        self._hold = None                                # the draft's OS lock while the bar holds it (world.draft.Hold)
        self._foreign = None                             # (draft, pid, edit record) while a live Workspace holds it
        self._poll = QTimer(self)                        # ...read again every few seconds until that edit closes
        self._poll.setSingleShot(True)
        self._poll.setInterval(FOREIGN_POLL_MS)
        self._poll.timeout.connect(self._poll_foreign)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(2, 0, 2, 0)
        lay.setSpacing(8)
        lay.addWidget(widgets.role_label("Recipe", "cardtitle"))
        self.status_lbl = widgets.role_label("", "caption")
        self.status_lbl.setWordWrap(True)
        self.status_lbl.setAccessibleName("Recipe")
        lay.addWidget(self.status_lbl, 1)
        # rung C9: a picked step's actions, in the same row (the status names the step): a row of their own raised the
        # window's floor to 871px at 150%, past a 1280x850 window, and squeezed an open card's verdict
        for attr, text, tip, slot in (
                ("edit_btn", "Edit", "Open this step's card on its handles: move, turn or retune it, then Accept. The "
                 "steps after it go back on top.", lambda: self.edit()),    # (clicked's bool is no step index)
                ("delete_btn", "Delete", "Take this step out of the recipe; the steps after it go back on top.",
                 self.delete),
                ("cancel_btn", "Cancel edit", "Stop putting the steps back and leave the draft exactly as it was.",
                 lambda: self.cancel_edit()),
                ("discard_btn", "Discard draft", "Delete this draft and its open edit: the way out when Cancel edit "
                 "keeps being refused. The install is not touched, but a promote that stands loses its undo (Revert "
                 "promote); it asks first.", self._discard_held)):
            b = QPushButton(text)
            b.setProperty("role", "quiet")
            b.setToolTip(tip)
            b.clicked.connect(slot)
            b.hide()
            lay.addWidget(b)
            setattr(self, attr, b)
        self.undo_btn = QPushButton("Undo")
        self.undo_btn.setProperty("role", "quiet")
        self.undo_btn.clicked.connect(self.undo)
        lay.addWidget(self.undo_btn)
        self.redo_btn = QPushButton("Redo")
        self.redo_btn.setProperty("role", "quiet")
        self.redo_btn.clicked.connect(self.redo)
        lay.addWidget(self.redo_btn)
        self.save_btn = QPushButton("Save…")              # (the row's title says what: a recipe)
        self.save_btn.setProperty("role", "quiet")
        self.save_btn.setToolTip("Save the recipe: the draft's edits as a file that Open… rebuilds, step by step, "
                                 "into a fresh draft (the kit's world-fuse command makes the same bytes).")
        self.save_btn.clicked.connect(self.save)
        lay.addWidget(self.save_btn)
        self.open_btn = QPushButton("Open…")
        self.open_btn.setProperty("role", "quiet")
        self.open_btn.setToolTip("Open a recipe: compose it into a fresh draft of this folder, one world-fuse job per "
                                 "row (each row undoable); the install is not touched. A world layout "
                                 "([[placement]] rows) goes to Deploy a world layout instead, which asks first.")
        self.open_btn.clicked.connect(self.open_recipe)
        lay.addWidget(self.open_btn)
        self.refresh()

    # -- the draft --
    def source(self) -> Path:
        return Path(self._source_fn())

    def draft(self):
        from ..world import draft as D
        p = D.draft_path(self.source(), root=self._drafts_root, disc=self.disc())
        return p if D.is_draft(p) else None

    def refresh(self):
        """Say what the recipe holds and which way it can walk."""
        from ..world import draft as D
        self._sync_hold()
        d = self.draft()
        if self._stuck is not None and not D.history(self._stuck[0])["edit"]:
            self._stuck = None                           # (its own draft's edit closed; a folder switch keeps it, R6-3)
        self._foreign = None
        if d is not None and not self.holding() and not self._cards_writing():
            h0 = D.history(d)                            # an edit (or an in-game step's chain) this bar did not open:
            owed = D.promote_owed(d)                     # cancelled only when no live Workspace holds the draft -- one
            if h0["edit"] or owed is not None:           # that closed or died mid-edit (GUI audit :100)
                try:
                    mine = self._take_hold(d)
                except OSError as err:                   # (the hold file refused: whose it is cannot be told)
                    mine, why = False, _short(err)
                else:
                    why = None
                if not mine:                             # a live Workspace's own: this bar stands aside until it closes
                    self._foreign = (Path(d), D.hold_pid(d) if why is None else None, h0["edit"], why)
                elif h0["edit"] and owed is None:        # (one the game is owed a promote for is :meth:`settle`'s)
                    try:                                 # never while a card writes: its abort took the card's step
                        D.cancel_edit(d)
                    except (ValueError, OSError) as err:     # refused, the edit left open: held until Cancel edit
                        if D.history(d)["edit"]:             # closes it, never retried behind the bar (R5-1, R6-2)
                            self._stuck = (Path(d), _short(err), str(err))
        h = D.history(d) if d is not None else {"steps": [], "cursor": 0, "promoted": 0}
        steps, cur, prom = h["steps"], h["cursor"], h["promoted"]
        busy = self._busy()
        if not steps:
            text = "No edits yet: each Accept adds a row, and Save… keeps them as a recipe that Open… rebuilds."
        else:
            text = f"{cur} step{'s' if cur != 1 else ''}"
            if cur:
                text += f", the last {steps[cur - 1]['label']}"
            if len(steps) > cur:
                text += f"; {len(steps) - cur} undone"
            if prom:
                text += f"; the first {prom} in the game (promoted)"
        if self._sel is not None and self._sel >= cur:
            self._sel = None
        if self._queue is not None and self._queue.get("failed"):
            text = f"Stopping {self._queue['name']}: taking back the writes of the row that failed…"
        elif self._queue is not None:
            left = len(self._queue["rows"])
            text = f"Composing {self._queue['name']}: {self._queue['done']} row(s) done, {left} to go…"
        elif self._job == "revert":
            text = (f"Taking the promote out of the game to {self._prep['mode']} step {self._prep['k'] + 1} "
                    f"(Revert promote)…")
        elif self._job == "promote":
            text = "Promoting the recipe into the game again…"
        elif self._stuck is not None:
            held = Path((D.read_meta(self._stuck[0]) or {}).get("source") or self._stuck[0]).name
            text = (f"The edit of {held} is still open: its cancel was refused ({self._stuck[1]}). Cancel edit "
                    "tries again; Discard draft starts over."
                    + (" The game lacks its steps until then." if D.promote_owed(self._stuck[0]) is not None
                       else ""))
        elif self._foreign is not None:
            text = self._foreign_text()
        elif self._edit is not None:
            text = self._edit_text(self._edit)
        elif self._sel is not None:
            i = self._sel
            text = f"Step {i + 1} of {cur}: {steps[i]['label']}" + (
                ". It is in the game: Edit or Delete takes its promote out of the game first, and promotes the "
                "recipe again after." if i < prom else ".")
        self.status_lbl.setText(text)
        widgets.set_state(self.status_lbl, "")
        editing = self._edit is not None
        for b in (self.undo_btn, self.redo_btn, self.save_btn, self.open_btn):
            b.setVisible(not editing and self._stuck is None)   # an open or held edit holds the history: they wait
        self.status_lbl.setToolTip("" if self._stuck is None else
                                   f"{self._stuck[2]}\n\nNothing writes the draft until the edit closes: Undo, "
                                   "Redo and the cards wait for it.")
        self.undo_btn.setEnabled(not busy and cur > prom)
        self.undo_btn.setToolTip(f"Undo: {steps[cur - 1]['label']}" if cur > prom else
                                 "The steps here are in the game: Revert promote first." if cur else "Nothing to undo.")
        self.redo_btn.setEnabled(not busy and len(steps) > cur)
        self.redo_btn.setToolTip(f"Redo: {steps[cur]['label']}" if len(steps) > cur else "Nothing to redo.")
        self.save_btn.setEnabled(not busy and cur > 0)
        self.open_btn.setEnabled(not busy)
        picked = self._sel is not None and not busy
        self.edit_btn.setVisible(picked)
        self.delete_btn.setVisible(picked)
        self.cancel_btn.setVisible(editing and "queue" in self._edit   # an open card has its own Cancel edit; a
                                   and not self._edit.get("closing")   # closing edit lands as it is, and a cancel on
                                   and self._edit.get("cancel") is None    # its way is not asked twice
                                   or self._stuck is not None)
        self.discard_btn.setVisible(self._stuck is not None)
        if picked:
            from ..world import recipe as RC
            live, table = self._sel < prom, steps[self._sel]["row"].get("table")
            self.edit_btn.setEnabled(table in RC.EDITABLE_TABLES)
            self.edit_btn.setToolTip(("Open this step's card on its handles: move, turn or retune it, then Accept. The "
                                      "steps after it go back on top." if table in RC.EDITABLE_TABLES else
                                      f"A {table} step has no card that opens on it: Delete it, then place it again.")
                                     + (" It is in the game: its promote comes out of the game while you edit, and "
                                        "the recipe is promoted again when you accept or cancel." if live else ""))
            self.delete_btn.setEnabled(True)
            later = self._later_out_of_game(self._sel)
            if later:                                    # (an in-game step with steps after the game's on top)
                for b in (self.edit_btn, self.delete_btn):
                    b.setEnabled(False)
                    b.setToolTip(self._later_text(later)[0].upper() + self._later_text(later)[1:])
                self.status_lbl.setText(f"{text} {self._later_text(later)[0].upper()}{self._later_text(later)[1:]}")
        self._sync_hold()
        if self._foreign is not None and not self._poll.isActive():
            self._poll.start()
        if self._on_hold is not None:
            self._on_hold(self.holding())

    def _busy(self) -> bool:
        """Undo, Redo, Save and Open wait: an opened recipe's rows are going in, an edit is open or held, an in-game
        step's chain runs, or another Workspace holds the draft's edit (:meth:`stands_aside`)."""
        return self._queue is not None or self._edit is not None or self._job is not None or self._stuck is not None \
            or self._foreign is not None

    # -- one Workspace at a time (GUI audit :100) --
    def stands_aside(self) -> bool:
        """Another live Workspace holds the shown draft with an edit open (or an in-game step's chain running): its
        edit is its own, so this bar writes nothing -- nor may the cards -- until it closes there. The folder may
        change meanwhile (this bar holds nothing)."""
        return self._foreign is not None

    def _take_hold(self, d) -> bool:
        """Hold draft ``d`` (its OS lock, ``world.draft.take_hold``): True once this bar holds it, False while a live
        Workspace does. An OSError is the disk refusing the hold file."""
        from ..world import draft as D
        if self._hold is not None:
            if self._hold.held() and self._hold.path == D.hold_path(d):
                return True
            if (self.holding() or self._cards_writing()) and self._hold.held():   # (never: one draft at a time)
                return False
            self._hold.release()
            self._hold = None
        self._hold = D.take_hold(d)
        return self._hold is not None

    def _sync_hold(self):
        """The draft's hold goes once neither the bar nor a card of the tab holds it (each path out of the bar's hold
        ends in a refresh; a card's write ends in ``writing_changed``, which the tab turns into :meth:`sync_hold`)."""
        if self._hold is not None and not self.holding() and not self._cards_writing():
            self._hold.release()
            self._hold = None

    def sync_hold(self):
        """A card of the tab stopped writing (or never started): the draft's hold goes, unless the bar holds it."""
        self._sync_hold()

    def _held_by(self, d) -> str:
        """Why draft ``d``'s hold is not this Workspace's to take: who holds it, in words."""
        from ..world import draft as D
        return (f"{self._who(D.hold_pid(d))} holds this draft (an edit open there, a recipe going in, or a card "
                "writing); wait for it to finish there")

    def _take(self, d, what) -> bool:
        """Hold draft ``d`` before a write of the bar's (Edit, Delete, Undo, Redo, Open...), or refuse it, said: another
        Workspace holds the draft (two writing one draft at once undo each other's steps). Asked at the write, live:
        the bar's last refresh may predate that Workspace's edit (GUI audit :100, review)."""
        try:
            if self._take_hold(d):
                return True
        except OSError as err:
            self._refuse(f"Not {what}: the draft's hold file could not be made ({_short(err)}). The draft is as it "
                         "was.")
            return False
        self._refuse(f"Not {what}: {self._held_by(d)}. The draft is as it was.")
        return False

    def hold_for_card(self):
        """A card of the tab is about to write the shown draft (its Accept, Promote, Revert promote or Discard): hold
        the draft for it -- kept while a card writes, let go by :meth:`sync_hold` -- or say why not. None once held,
        else the reason, in words. Asked at the write, never from the bar's last refresh: a card opened before another
        Workspace began its edit wrote into that edit, and the edit's Cancel then undid the step the card had said
        went in (GUI audit :100, review). Held for the whole write: an Edit begun in another Workspace while the
        Accept ran aborted the Accept's pending step under it."""
        from ..world import draft as D
        p = D.draft_path(self.source(), root=self._drafts_root, disc=self.disc())   # (made or not: the first Accept
        try:                                                                       # makes it)
            if self._take_hold(p):
                return None
        except OSError as err:
            return f"the draft's hold file could not be made ({_short(err)})"
        return self._held_by(p)

    @staticmethod
    def _who(pid) -> str:
        return f"another Workspace (process {pid})" if pid else "another Workspace"

    def _foreign_text(self) -> str:
        _d, pid, e, why = self._foreign
        if why is not None:
            return (f"This draft has an edit open that this Workspace did not open, and whether another Workspace "
                    f"holds it cannot be told ({why}): it is left as it is, and Undo, Redo, Open and the cards wait.")
        who = self._who(pid)
        if e and e.get("lifted"):
            what = f"Step {int(e.get('at', 0)) + 1}, {e['lifted'][0]['label']}, is being edited in {who}"
        else:
            what = f"{who[0].upper()}{who[1:]} is editing this draft's recipe"
        return (f"{what}: this draft waits until that edit closes there, and is read again every few seconds. Undo, "
                "Redo, Open and the cards wait too.")

    def _poll_foreign(self):
        """Read the draft again while another Workspace holds its edit; once it let go (its edit closed there, or it
        died and the refresh cancelled the edit it left), the tab draws the draft as it is now (a refresh alone redrew
        nothing). Hidden (another tab is up, or the chart), it reads nothing and asks again later: a poll that stopped
        there never ran again, and the bar stood aside for good once shown (review of GUI audit :100)."""
        if self._foreign is None:
            return
        if not self.isVisible():
            self._poll.start()                           # (re-armed: the first tick once the tab is up reads it)
            return
        self.refresh()
        if self._foreign is None:
            self._moved("The other Workspace let go of this draft: it is read again.", "ok")

    def holding(self) -> bool:
        """The bar holds the draft: an edit is open (its steps lifted out), an opened recipe's rows are going in, or an
        in-game step's chain is taking its promotes out of the game or putting them back. The folder the tab shows
        must not change meanwhile: a switch closed the card, and the cancel went to the new folder's draft (review
        of C19)."""
        return self._edit is not None or self._queue is not None or self._job is not None or self._prep is not None \
            or self._stuck is not None

    def writing_live(self) -> bool:
        """An in-game step's chain is taking its promotes out of the game or putting them back: its jobs write the live
        folder and the draft's records, so no card may write either meanwhile."""
        return self._job is not None or self._prep is not None

    @staticmethod
    def _edit_text(e) -> str:
        if e.get("cancel") is not None:                  # (the cancel runs on the worker: :meth:`cancel_edit`)
            return (f"Cancelling the {'delete' if e['mode'] == 'delete' else 'edit'} of step {e['k'] + 1}, "
                    f"{e['label']}: the draft goes back exactly as it was…")
        if e.get("closing"):                             # (the close runs on the worker: :meth:`_put_back`)
            return (f"{'Deleted' if e['mode'] == 'delete' else 'Edited'} step {e['k'] + 1}, {e['label']}: every step "
                    "after it is back on top, closing the edit…")
        if e.get("lifting"):                             # (the lift runs on the worker: :meth:`_lift`)
            return (f"{'Deleting' if e['mode'] == 'delete' else 'Opening'} step {e['k'] + 1}, {e['label']}: taking it "
                    "and the steps after it out of the draft…")
        after = e["applied"] - 1
        them = f"the {after} step{'s' if after != 1 else ''} after it"
        if "queue" in e:
            done = e["replayed"] + e["rerun"]
            return (f"{'Deleting' if e['mode'] == 'delete' else 'Edited'} step {e['k'] + 1}, {e['label']}: putting "
                    f"{them} back on top, {done} done, {len(e['queue'])} to go…")
        return (f"Editing step {e['k'] + 1}, {e['label']}, in its card below."
                + (f" {them[0].upper()}{them[1:]} come{'s' if after == 1 else ''} back on top when you accept."
                   if after else ""))

    # -- the picked step (rung C9) --
    def steps(self) -> list:
        """The applied steps (the recipe), each its history record."""
        from ..world import draft as D
        d = self.draft()
        if d is None:
            return []
        h = D.history(d)
        return h["steps"][:h["cursor"]]

    def pick(self, x, z):
        """A click on the view with no card open: pick the step placed there (or none). Returns its index."""
        from ..world import recipe as RC
        if self._edit is not None or self._queue is not None:
            return None
        i = RC.step_at(self.steps(), x, z)
        self.select(i)
        return i

    def select(self, i):
        self._sel = i
        self.refresh()
        if self._on_select is not None:
            steps = self.steps()
            self._on_select(steps[i] if i is not None and i < len(steps) else None)

    # -- edit and delete (rung C9) --
    def edit(self, k=None, *, opener=None) -> bool:
        """Open the picked step in its card: the draft goes back to before it (the step and the ones after it lifted
        out), and the card opens on its row. A step that is in the game (promoted) is taken out of it first
        (:meth:`_unpromote`, rung C19). True when the edit opened (or its chain began).

        ``k`` opens step ``k`` instead of the picked one, and ``opener(row, label)`` opens its card instead of the
        tab's ``on_edit``, this once: the coast card writes a stretch of a minted island's coast as an edit of the
        island's step (rung C38) -- the same lift, the same put-back."""
        from ..world import draft as D
        d, i = self.draft(), (self._sel if k is None else k)
        if d is None or i is None or self._edit is not None or self._job is not None:
            return False
        if self._card_writes("opened") or self._out_of_game(i, "opened"):
            return False
        if i < D.history(d)["promoted"]:
            s = self.steps()[i]
            if not self._ask("Edit a step that is in the game?", f"Step {i + 1}, {s['label']}, is in the game. To edit "
                             f"it, its promote is taken back out of the game first (Revert promote: "
                             f"{self.source().name} exactly as it was before it), the step opens in its card, and when "
                             "you accept or cancel the recipe is promoted again. The game shows it on its next world "
                             "load."):
                return False
            if not self._take(d, "opened"):              # (held from the chain's start to the promote back)
                return False
            self._unpromote(d, i, "edit", opener=opener)
            return True
        if not self._take(d, "opened"):
            return False
        return self._open_edit(d, i, opener=opener)

    def _later_out_of_game(self, i):
        """For step ``i`` in the game: how many steps after the game's are applied but not in it (0 for a step not in
        the game). The chain's promote back writes the whole draft, so it would carry them into the game; setting
        them aside by undo and redo broke where their blocks met a promote's (review of C19, twice)."""
        from ..world import draft as D
        d = self.draft()
        if d is None:
            return 0
        h = D.history(d)
        return h["cursor"] - h["promoted"] if i is not None and i < h["promoted"] else 0

    def _card_writes(self, what) -> bool:
        """Refuse any write of the bar's (Edit, Delete, Undo, Redo, Open) while a card's job writes the draft or the
        live folder: the two would write the same draft and its records at once, and opening the step's card (or the
        chain's start) closes the open card (review of the C19 fixes; the bar's own writes, its fourth round). And
        while the draft is held open by a cancel the disk refused: at the call site, not only by the buttons (R5-1)."""
        if self._stuck is not None:
            self._refuse(f"Not {what}: an edit is still open in the draft (the disk refused its cancel); Cancel edit "
                         "closes it first.")
            return True
        if self._foreign is not None:                    # (at the call site too: GUI audit :100)
            who = self._who(self._foreign[1])
            self._refuse(f"Not {what}: {who} is editing this draft's recipe; this draft waits until that edit closes "
                         "there.")
            return True
        if self._cards_writing():
            self._refuse(f"Not {what}: a card is still writing (its Accept, Promote or Revert promote); wait for it "
                         "to finish.")
            return True
        return False

    def _refuse(self, note):
        """Say a refusal. Nothing moved, so no one is told the draft did: the draft-moved pass (every card's island
        read again, the view reloaded from a draft mid-write, whose own reload the busy view then dropped) ran for
        a click that changed nothing (review of the C19 fixes, fifth round). Said whatever the refresh does
        (:meth:`_redraw`)."""
        failed = self._redraw()
        widgets.set_state(self.status_lbl, "error")
        self.status_lbl.setText(note + (f" {failed}" if failed else ""))

    def _redraw(self, tab=False):
        """Read the bar again (:meth:`refresh`) and, with ``tab``, tell the tab the draft moved (``on_changed``: it
        redraws the view and the cards), on a path that goes on to say its note: one that raises is returned in words
        -- None when both ran -- never raised past the note. A stop said through a redraw that raised went unsaid:
        the bar let go behind a neutral line, the user never told the open had stopped (GUI audit batch 9 review,
        W1). The tab still learns whether the bar holds the draft when the refresh that tells it raised."""
        failed = None
        try:
            self.refresh()
        except Exception as err:                         # noqa: BLE001 -- returned in words, said with the note
            failed = err
            if self._on_hold is not None:
                try:
                    self._on_hold(self.holding())
                except Exception:                        # noqa: BLE001 -- (the note is said below all the same)
                    pass
        if tab and self._on_changed is not None:
            try:
                self._on_changed(self.draft())
            except Exception as err:                     # noqa: BLE001 -- returned in words, said with the note
                failed = failed or err
        return None if failed is None else \
            f"The World tab could not be redrawn ({type(failed).__name__}: {_short(failed)})."

    def _say(self, note, state="error"):
        """Say ``note`` on a failure path, whatever the refresh before it does (:meth:`_redraw`)."""
        failed = self._redraw()
        widgets.set_state(self.status_lbl, state)
        self.status_lbl.setText(note + (f" {failed}" if failed else ""))

    def _out_of_game(self, i, what) -> bool:
        """Refuse a chain for in-game step ``i`` while steps after the game's are out of it (the law at the call
        site; the buttons say it too)."""
        n = self._later_out_of_game(i)
        if n:
            self._refuse(f"Not {what}: {self._later_text(n)}")
        return bool(n)

    @staticmethod
    def _later_text(n) -> str:
        return (f"the {n} step{'s' if n != 1 else ''} after the game's {'are' if n != 1 else 'is'} not in the game. "
                "Promote them (from a card) or Undo them first: an in-game step opens with nothing after the "
                "game's steps on top.")

    def _open_edit(self, d, i, *, fence=None, opener=None) -> bool:
        """``fence``: the steps that were in the game before the chain took them out (rung C19), promoted again when
        the edit closes; None for a step that was not in the game. ``opener``: who opens the step's card (:meth:`edit`),
        else the tab's ``on_edit``. True when the step was lifted and its card asked to open -- even if the edit has
        closed since (a card whose jobs run inline writes and closes it before this returns): ``self._edit`` being
        None then said "not opened" after a write that landed (review of C38's card). The lift runs on the bar's worker
        (:meth:`_lift`): True then means it began, and a refusal is said when it ends."""
        return self._lift(d, i, "edit", fence=fence, opener=opener)

    def _lift(self, d, i, mode, *, fence=None, opener=None) -> bool:
        """Lift step ``i`` and the steps after it out of draft ``d`` (``draft.begin_edit``: every step after it undone
        byte for byte, a whole-map step's whole map among them) ON THE BAR'S WORKER, the bar holding the draft
        meanwhile -- on the window's thread it froze for seconds (GUI audit :441). Then the step's card opens
        (``mode`` "edit") or the steps after it go back on top ("delete"). False once the lift was refused (said);
        True while it runs or once it ran."""
        from ..world import draft as D
        s = D.history(d)["steps"][i]                     # the step of the draft it opens in, not the folder shown
        e = {"k": i, "mode": mode, "label": s["label"], "lifted": [], "applied": 0, "fence": fence, "draft": d,
             "lifting": True}
        self._edit = e
        try:
            self.refresh()                               # (the hold begins: an idle card is put away)
            if self._on_select is not None:
                self._on_select(None)
            self._steps.start(lambda: D.begin_edit(d, i),
                              self._putting_back(e, lambda r, err: self._lifted(e, s, r, err, opener)))
        except Exception as err:                         # noqa: BLE001 -- refused, said: nothing was lifted
            # (the refresh or the tab's on_select raised before the lift began: the edit was left open with nothing
            # running, Undo, Save and Open hidden for good -- W1's class, GUI audit batch 9 review)
            if self._edit is e and e.get("lifting"):
                self._edit, e["refused"] = None, True
                what = "opened" if mode == "edit" else "deleted"
                self._closed(d, {"fence": fence}, f"Not {what}: step {i + 1}, {s['label']}: {_why(err)}. The draft "
                             "is as it was.", "error")      # (a step taken out of the game goes back into it)
            else:
                raise
        return not e.get("refused")

    def _putting_back(self, e, done):
        """``done`` (the end of a step or a job of edit ``e``'s lift or put-back) guarded: one that raises cancels the
        edit cleanly (:meth:`_put_back_failed`). Handed to sys.excepthook, the edit stayed open with nothing running
        -- the bar saying the steps were going back on top, a step begin_step had opened left pending in the draft,
        Undo, Redo, Save and Open waiting (GUI audit batch 9, W1: a lifted step's row the recipe writer refuses,
        ``dumps_one`` raising in :meth:`_put_back_stepped`)."""
        def run(*args):
            try:
                done(*args)
            except Exception as err:                     # noqa: BLE001 -- said, the edit cancelled
                self._put_back_failed(e, err)
        return run

    def _put_back_failed(self, e, err):
        """A done of edit ``e``'s lift or put-back raised: the edit is cancelled -- the draft exactly as it was before
        it, ``draft.cancel_edit`` taking back a step begin_step had opened first -- on the bar's worker, the bar
        holding the draft until it lands; then every hold goes. The bar says which step failed and why."""
        why = _why(err)
        if self._edit is not e:                          # (it had closed already: nothing is held; said)
            self._say(f"Step {e['k'] + 1}, {e['label']}: its edit closed, then failed ({why}).")
            return
        if e["mode"] == "delete":
            what = "deleted"
        else:
            what = "edited" if ("queue" in e or e.get("accepted")) else "opened"
        if e.get("queue"):
            note = (f"Not {what}: {e['queue'][0]['label']} (a step after it) could not be put back on top ({why}). "
                    "The draft is exactly as it was.")
        else:
            note = f"Not {what}: step {e['k'] + 1}, {e['label']}: {why}. The draft is exactly as it was."
        self._runner.kill()                              # (a re-run's world-fuse: its half writes are the cancel's)
        e.pop("closing", None)                           # (a close that never began: the cancel is not refused)
        e["cancel"] = (note, "error")
        if not self._steps.busy():                       # else the step running there ends first: its done runs the
            self._run_cancel(e)                          # cancel (:meth:`_cancel_due`), or it IS the cancel
        if self._edit is e:                              # (still cancelling, on the worker: "Cancelling...", as
            self._redraw()                               # cancel_edit says it -- the old line and a dead Cancel edit
                                                         # button stood while it ran; review of W1)

    def _lifted(self, e, s, r, err, opener):
        from ..world import draft as D
        if self._edit is not e:
            return
        d = e["draft"]
        if err is not None:                              # refused, or the disk (an OSError: a pending abort, H2):
            e["refused"] = True                          # begin_edit put back whatever it moved (a cancel asked
            self._edit = None                            # meanwhile has no edit to cancel: the refusal is what
            what = "opened" if e["mode"] == "edit" else "deleted"   # happened)
            self._closed(d, {"fence": e["fence"]}, f"Not {what}: {err}.", "error")
            return
        e.pop("lifting")
        e.update(lifted=r["lifted"], applied=r["applied"])
        if self._cancel_due(e):                          # Cancel edit while it lifted: the cancel runs now
            return
        if e["mode"] == "delete":
            self.refresh()
            self._start_put_back(d, D.dirty_after(set(), e["lifted"][0], None))
            return
        self._moved()
        if self._on_select is not None:
            self._on_select(None)
        if (opener or self._on_edit) is not None:
            (opener or self._on_edit)(s["row"], s["label"])

    def _edit_draft(self, e):
        """The draft edit ``e`` is open in (it never changes under the edit), else the shown folder's."""
        from ..world import draft as D
        d = (e or {}).get("draft")
        return Path(d) if d is not None and D.is_draft(Path(d)) else self.draft()

    def edit_accepted(self, note=""):
        """The card wrote the edited shape in the step's place: put the steps after it back on top. ``note``: what the
        card had to say of its Accept (disc 4's), said with the edit once it closes (round 4, R4-5)."""
        from ..world import draft as D
        e = self._edit
        d = self._edit_draft(e)
        if d is None or e is None:
            return
        e["accepted"] = True                             # (a failure from here says "Not edited")
        try:                                             # (the card's done calls this: one raising here left the edit
            new = D.history(d)["steps"][e["k"]]          # open behind a closed card, W1's class)
            e["new_label"], e["new_row"], e["note"] = new["label"], new["row"], note
            self._start_put_back(d, D.dirty_after(set(), e["lifted"][0], new))
        except Exception as err:                         # noqa: BLE001 -- said, the edit cancelled
            self._put_back_failed(e, err)

    def delete(self):
        from ..world import draft as D
        d, i = self.draft(), self._sel
        if d is None or i is None or self._edit is not None or self._job is not None:
            return
        if self._card_writes("deleted") or self._out_of_game(i, "deleted"):
            return
        steps = self.steps()
        s, after = steps[i], len(steps) - i - 1
        live = i < D.history(d)["promoted"]
        if not self._ask("Delete the step?", f"Take step {i + 1}, {s['label']}, out of the draft's recipe?"
                         + (f" The {after} step{'s' if after != 1 else ''} after it "
                            f"{'go' if after != 1 else 'goes'} back on top (any whose ground changed is composed again "
                            "by world-fuse)." if after else "")
                         + (" It is in the game: its promote is taken back out of the game first, and the recipe "
                            "without it is promoted again." if live else "")):
            return
        if not self._take(d, "deleted"):
            return
        if live:
            self._unpromote(d, i, "delete")
            return
        self._run_delete(d, i)

    def _run_delete(self, d, i, *, fence=None):
        self._lift(d, i, "delete", fence=fence)

    def _start_put_back(self, d, dirty):
        e = self._edit
        e.update(dirty=dirty, queue=list(e["lifted"][1:e["applied"]]), replayed=0, rerun=0)
        self._put_back(d)

    def _put_back(self, d):
        """The next lifted step back on top: replayed from its record where nothing it reads changed, else composed
        again by world-fuse (a job); when none is left the edit closes. The replay, the re-run's snapshot (a whole-map
        one for an island, carry or sink row), its record and the close run on the bar's worker, one at a time, the
        bar holding the draft meanwhile (GUI audit :441); each lands back here, and a cancel asked meanwhile runs once
        the one running ends (:meth:`cancel_edit`). The close is past cancelling: it writes the edit closed, so a
        cancel then found no edit open and said so while the delete or edit had landed -- and an in-game step's
        promote back was dropped (review of GUI audit :441)."""
        from ..world import draft as D
        from ..world import recipe as RC
        e = self._edit
        if not e["queue"]:
            e["closing"] = True                          # (Cancel edit goes, and a cancel asked now is refused)
            self.refresh()
            self._steps.start(lambda: D.finish_edit(d),
                              self._putting_back(e, lambda _r, err: self._put_back_closed(e, d, err)))
            return
        s, dirty = e["queue"][0], set(e["dirty"])

        def step():                                      # (on the worker)
            if not RC.replay_window(s) & dirty and D.replay(d, s):
                return True
            D.begin_step(d, RC.row_cells(s["row"]))
            return False
        self.refresh()
        stepped = self._putting_back(e, lambda replayed, err: self._put_back_stepped(e, d, s, replayed, err))
        self._steps.start(step, stepped)

    def _put_back_stepped(self, e, d, s, replayed, err):
        from ..world import recipe as RC
        if self._edit is not e or self._cancel_due(e):   # (cancelled meanwhile: the cancel takes it back, a pending
            return                                       # step with it)
        if err is not None:                              # (the disk refused a step's record: R4-6)
            self._put_back_refused(s, err)
            return
        if replayed:
            e["queue"].pop(0)
            e["replayed"] += 1
            self._put_back(d)
            return
        tmp = Path(tempfile.mkdtemp(prefix="ff9_edit_")) / "row.toml"
        tmp.write_text(RC.dumps_one(dict(s["row"])), encoding="utf-8")
        argv = self._fuse_argv(tmp, d)
        self.refresh()
        self._runner.start(argv, kit_cwd(),
                           self._putting_back(e, lambda code, text, s=s: self._put_back_done(d, s, code, text)))

    def _put_back_closed(self, e, d, err):
        from ..world import draft as D
        if self._edit is not e:
            return
        e.pop("closing", None)
        if err is not None:                              # its history write refused: the records stand, so the edit
            what = "deleted" if e["mode"] == "delete" else "edited"   # is cancelled from them (round 6, R6-1)
            self.cancel_edit(f"Not {what}: the edit could not be closed ({err}). The draft is exactly as it was.",
                             "error")
            return
        self._edit = None
        n = e["replayed"] + e["rerun"]
        back = (f" The {n} step{'s' if n != 1 else ''} after it {'are' if n != 1 else 'is'} back on top "
                f"({e['replayed']} as they were, {e['rerun']} composed again on the new ground)." if n else "")
        if e["mode"] == "delete":
            self._sel = None
            if e.get("fence") is not None:               # the deleted step was one of the game's: one fewer goes back
                e["fence"] -= 1
                D.owe_promote(d, e["fence"])
            self._closed(d, e, f"Deleted step {e['k'] + 1}, {e['label']}.{back}", "ok")
            return
        self._sel = e["k"]
        said = f" {e['note']}" if e.get("note") else ""
        self._closed(d, e, f"Edited step {e['k'] + 1}: {self._edited_words(e)}.{back}{said}", "warn" if said else "ok")
        if self._on_select is not None:
            self._on_select(self.steps()[e["k"]])

    @staticmethod
    def _edited_words(e) -> str:
        """What an accepted edit made of its step: "X is now Y"; or, when the step's words read the same -- a coast
        stretch moved or retuned ("its coast shaped in 2 places" on both sides) -- that its handles changed, or that it
        went back as it was (review of C38's card: "X is now X" read as an edit that did nothing)."""
        from ..world import recipe as RC
        was, now = e["label"], e.get("new_label", e["label"])
        if now != was:
            return f"{was} is now {now}"
        lifted = ((e.get("lifted") or [{}])[0] or {}).get("row")
        if e.get("new_row") is not None and lifted is not None and RC.canon(e["new_row"]) == RC.canon(lifted):
            return f"{was}, written again as it was"
        return f"{was}: its handles changed, though its words read the same"

    def _put_back_done(self, d, s, code, text):
        from ..world import draft as D
        e = self._edit
        if e is None or self._cancel_due(e):             # (a killed job's done never comes; a runner that ends it
            return                                       # anyway finds the cancel on its way)
        if code != 0:
            last = [ln for ln in text.splitlines() if ln.strip()][-1:] or [f"exit code {code}"]
            what = "deleted" if e["mode"] == "delete" else "edited"
            note = (f"Not {what}: on the new ground, {s['label']} (a step after it) refuses: {last[0]}. The draft is "
                    "exactly as it was.")
            # its half writes taken back on the worker (a whole-map step's abort); one the disk refused, the cancel's
            # own abort finishes (R4-6)
            self._steps.start(lambda: D.abort_step(d),
                              self._putting_back(e, lambda _r, _err: self._put_back_cancel(e, note)))
            return
        self._steps.start(lambda: D.commit_step(d, s["row"], s["label"]),
                          self._putting_back(e, lambda new, err: self._put_back_recorded(e, d, s, new, err)))

    def _put_back_cancel(self, e, note):
        if self._edit is not e:
            return
        if e.get("cancel") is not None:                  # (Cancel edit clicked while the abort ran: the refusal is
            e["cancel"] = (note, "error")                # what happened, said)
            self._cancel_due(e)
            return
        self.cancel_edit(note, "error")

    def _put_back_recorded(self, e, d, s, new, err):
        from ..world import draft as D
        if self._edit is not e or self._cancel_due(e):
            return
        if err is not None:
            self._put_back_refused(s, err)
            return
        e["dirty"] = D.dirty_after(e["dirty"], s, new)
        e["queue"].pop(0)
        e["rerun"] += 1
        self._put_back(d)

    def _put_back_refused(self, s, err):
        """A step after the edited one could not be put back on top because the disk refused its record: the edit
        is cancelled, the draft as it was (the pending step taken back by the cancel's abort). It left the job's
        done unseen, the bar saying the steps were going back while nothing ran (review of the perf fixes, round 4,
        R4-6)."""
        what = "deleted" if self._edit["mode"] == "delete" else "edited"
        self.cancel_edit(f"Not {what}: {s['label']} (a step after it) could not be put back on top ({err}). The "
                         "draft is exactly as it was.", "error")

    def cancel_edit(self, note=None, state=""):
        """Close the open edit, the draft exactly as it was before it (the card's Cancel edit, a closed card, a step
        that refused on the new ground, the bar's own Cancel edit while the steps are put back). The undoing --
        every step put back undone, the lifted ones redone, whole maps among them -- runs on the bar's worker, the
        bar holding the draft and saying "Cancelling..." meanwhile; asked while a lift or a put-back step runs there,
        it runs once that step ends (its record whole), never by waiting for it on the window's thread, which froze
        for as long as the step took (review of GUI audit :441). Refused once the edit is closing: every step is
        back on top and the close lands as it is."""
        e = self._edit
        if e is None:
            if self._stuck is not None:                  # (the bar's own Cancel edit on a held draft: again)
                self._close_stuck(self._stuck[0])
            return
        if e.get("closing"):                             # finish_edit runs: past cancelling (the button is gone too)
            what = "delete" if e["mode"] == "delete" else "edit"
            self._refuse(f"Not cancelled: every step after step {e['k'] + 1} is back on top and the {what} is "
                         "being closed, so it lands as it is.")
            return
        if e.get("cancel") is not None:                  # (on its way already)
            return
        e["cancel"] = (note, state)
        if "queue" in e:
            self._runner.kill()                          # a re-run's world-fuse: its half writes are the cancel's
        self.refresh()                                   # (abort's)
        if not self._steps.busy():                       # else the running step's done starts it (:meth:`_cancel_due`)
            self._run_cancel(e)

    def _cancel_due(self, e) -> bool:
        """A step of edit ``e`` ended on the worker: True when a cancel was asked meanwhile -- it runs now, and the
        step's done goes no further."""
        if e.get("cancel") is None:
            return False
        if not e.get("cancel_run"):
            self._run_cancel(e)
        return True

    def _run_cancel(self, e):
        from ..world import draft as D
        e["cancel_run"] = True
        d = self._edit_draft(e)                          # the edit's own draft, whatever the tab shows now
        if d is None:
            self._cancelled(e, None, None)
            return
        self._steps.start(lambda: D.cancel_edit(d), lambda _r, err: self._cancelled(e, d, err))

    def _cancelled(self, e, d, err):
        from ..world import draft as D
        if self._edit is not e:
            return
        note, state = e["cancel"]
        self._edit = None
        undone = d is not None
        if err is not None:
            if D.history(d)["edit"]:                     # still open, whatever refused it: held, the game's promote
                self._sel = e["k"]                       # kept owed (R5-1, R6-2)
                self._hold_stuck(d, err)
                return
            note, state, undone = f"{_said(err)}.", "error", False   # (closed: the rest undone, said)
            if e.get("fence") is not None:
                note += " The game does not have the recipe now; Promote it from a card."
            D.settle_promote(d)                          # (a draft not known to be as it was is never promoted)
        self._sel = e["k"]
        note = note or f"Edit cancelled: the draft is exactly as it was, {e['label']} in its place."
        # an in-game step goes back into the game only from a draft known to be as it was
        self._closed(d, e if undone else {**e, "fence": None}, note, state)
        if self._on_select is not None:
            steps = self.steps()
            self._on_select(steps[e["k"]] if e["k"] < len(steps) else None)

    # -- a step that is in the game (rung C19): out of it, the edit, back into it --
    def _unpromote(self, d, i, mode, opener=None):
        """Take the draft's promotes back out of the game, newest first, until step ``i`` is no longer promoted, then
        open the edit (or the delete); when it closes, :meth:`_closed` promotes the recipe again. Each revert is
        ``world-promote --revert`` (it refuses over later work at its blocks); one refusing after another went
        through promotes straight back, so the game is never left half reverted. The FENCE is how many steps were in
        the game when the chain began: the promote back is those steps, never a step placed after them that was not
        promoted (:meth:`_repromote`)."""
        from ..world import draft as D
        self._prep = {"k": i, "mode": mode, "reverted": 0, "fence": D.history(d)["promoted"], "opener": opener}

        def begin():
            D.owe_promote(d, self._prep["fence"])        # on disk: a Workspace that dies mid-chain owes it still
            self._revert_next(d)
        self._reverting(d, begin)()                      # (a failure here ends the chain as a failed revert, said)

    def _reverting(self, d, done):
        """``done`` (a step of an in-game step's chain while it takes its promotes out of the game, rung C19) guarded:
        one that raises ends the chain as a failed revert (:meth:`_revert_failed`), every revert that went through
        promoted back. Handed to sys.excepthook it left ``_job`` and ``_prep`` set with nothing running: the bar
        holding the draft, Undo, Redo, Save and Open waiting until the Workspace restarted (W1's class, GUI audit
        batch 9 review)."""
        p = self._prep

        def run(*args):
            try:
                done(*args)
            except Exception as err:                     # noqa: BLE001 -- said, the game put back as it was
                self._revert_failed(d, p, err)
        return run

    def _revert_failed(self, d, p, err):
        """A step of chain ``p`` raised while it took promotes out of the game: :meth:`_fail_revert` (the reverts that
        went through promoted back, the game and the draft as they were), said. One that raises too still lets the
        bar go, said."""
        why = _why(err)
        if self._prep is not p:                          # (defensive: past its reverts -- the edit, the delete or the
            if self._job == "revert":                    # promote back began, each ending itself -- nothing of the
                self._job = None                         # chain is held here)
            self._say(f"Not {'opened' if p['mode'] == 'edit' else 'deleted'}: {why}.")
            return
        try:
            self._fail_revert(d, why)
        except Exception as err2:                        # noqa: BLE001 -- the bar lets go all the same, said
            self._prep, self._job = None, None
            self._say(f"Not {'opened' if p['mode'] == 'edit' else 'deleted'}: its promote could not be taken back out "
                      f"of the game ({why}), and putting the game back failed too ({_why(err2)}): the game is owed the "
                      "recipe's steps; Promote it from a card.")

    def _revert_next(self, d):
        from ..world import draft as D
        p = self._prep
        if D.history(d)["promoted"] <= p["k"]:
            moved = self.draft() is None or Path(self.draft()) != Path(d)    # (read before the chain lets go)
            self._prep, self._job = None, None
            if moved:                                    # a scan begun before the chain moved the tab off its folder:
                what = "opened" if p["mode"] == "edit" else "deleted"   # its cards would open there
                self._repromote(d, p["fence"], f"Not {what}: the tab moved to another folder while the step's promote "
                                "came out of the game.", "error")
                return
            if p["mode"] == "edit":
                self._open_edit(d, p["k"], fence=p["fence"], opener=p.get("opener"))
            else:
                self._run_delete(d, p["k"], fence=p["fence"])
            return
        if D.last_promote(d) is None:
            self._fail_revert(d, "the step is marked in the game but the draft holds no promote to revert")
            return
        report = Path(tempfile.mkdtemp(prefix="ff9_revert_")) / "verdict.json"
        argv = [sys.executable, "-m", "ff9mapkit", "--game", str(self._game_fn()), "world-promote", str(d),
                "--revert", "--report-json", str(report)]
        self._job = "revert"
        self.refresh()
        self._runner.start(argv, kit_cwd(), self._reverting(d, lambda code, text: self._reverted(d, report, code, text)))

    def _reverted(self, d, report, code, text):
        from ..world.forestedit import read_verdict
        v = read_verdict(report) or {}
        if not v.get("ok"):
            self._fail_revert(d, v.get("error") or ([ln for ln in text.splitlines() if ln.strip()][-1:]
                                                    or [f"exit code {code}"])[0])
            return
        self._prep["reverted"] += 1
        self._moved()                                    # the tab draws the folder as it now stands
        self._revert_next(d)

    def _fail_revert(self, d, why):
        p, self._prep, self._job = self._prep, None, None
        what = "opened" if p["mode"] == "edit" else "deleted"
        note = f"Not {what}: its promote could not be taken back out of the game ({why})."
        if p["reverted"]:                                # some went: put the game back as it was
            self._repromote(d, p["fence"], note, "error")
        else:
            from ..world import draft as D
            D.settle_promote(d)
            self._moved(note + " The game and the draft are as they were.", "error")

    def _closed(self, d, e, note, state):
        """The edit (or delete) closed: promote the recipe again when the step was taken out of the game for it."""
        if e.get("fence") is not None and d is not None:
            self._repromote(d, e["fence"], note, state)
        else:
            self._moved(note, state)

    def _repromote(self, d, fence, note, state):
        """Promote the recipe's first ``fence`` steps into the game again. ``world-promote`` writes every edit the
        draft holds, and a chain opens only with nothing after the game's steps on top (:meth:`_out_of_game`), so
        that is exactly the fence's steps."""
        from ..world import draft as D
        if D.history(d)["promoted"] >= fence:            # the promotes still standing cover them (a deleted step was
            D.settle_promote(d)                          # all of the newest): the game holds them already
            folder = Path((D.read_meta(d) or {}).get("source") or self.source()).name
            self._moved(f"{note} {folder} holds the recipe's first {fence} step{'s' if fence != 1 else ''} already "
                        "(their promotes stand): nothing to promote again.", state)
            return
        if D.history(d)["cursor"] > fence:               # (never, by the refusal; a promote would carry them in)
            D.settle_promote(d)
            self._moved(f"{note} Promoting it again did not run: the draft holds steps after the game's, which the "
                        "game never had; the game does not have the recipe now. Promote it from a card.", "error")
            return
        report = Path(tempfile.mkdtemp(prefix="ff9_promote_")) / "verdict.json"
        argv = [sys.executable, "-m", "ff9mapkit", "--game", str(self._game_fn()), "world-promote", str(d),
                "--report-json", str(report)]
        self._job = "promote"
        self._runner.start(argv, kit_cwd(), lambda code, text: self._repromoted(d, note, state, report, code, text))
        if self._job == "promote":                       # running ("Promoting..."), said after its start: a refresh
            self._redraw()                               # that raised before it left _job set with nothing running
                                                         # (a runner whose done ran inline has said its note)

    def _repromoted(self, d, note, state, report, code, text):
        from ..world import draft as D
        from ..world.forestedit import read_verdict
        self._job = None
        v = read_verdict(report) or {"ok": False, "error": ([ln for ln in text.splitlines() if ln.strip()][-1:]
                                                            or [f"exit code {code}"])[0]}
        D.settle_promote(d)                              # it ran: a refusal is said now, never retried at each launch
        folder = Path((D.read_meta(d) or {}).get("source") or self.source()).name
        if v.get("ok"):
            self._moved(f"{note} Promoted into {folder} again: the game shows it on its next world load.", state)
        else:
            self._moved(f"{note} Promoting it again did not run ({v.get('error')}): the game does not have the "
                        "recipe now; Promote it from a card.", "error")

    def settle(self):
        """Put right a promote the game is owed and no chain here is paying (rung C19): a Workspace that closed or
        died with a step that is in the game taken out of it. The draft goes back to before the edit, and the steps
        that were in the game are promoted again. The tab calls it once its 3D page and this bar are up. A held draft
        is its Cancel edit's: settle closed it behind the user, saying the Workspace had closed (R6-4)."""
        from ..world import draft as D
        d = self.draft()
        if d is None or self._edit is not None or self._queue is not None or self._job is not None \
                or self._prep is not None or self._stuck is not None:
            return
        fence = D.promote_owed(d)
        if fence is None:
            return
        try:                                             # a live Workspace holding the draft is paying it itself: its
            if not self._take_hold(d):                   # chain runs, or its edit is open (GUI audit :100); the refresh
                self.refresh()                           # says so and stands aside
                return
        except OSError:
            self.refresh()
            return
        note = "The Workspace closed with a step that is in the game taken out of it"
        if D.history(d)["edit"]:
            self._close_stuck(d, f"{note}, its edit open")
            return
        self._repromote(d, fence, note + ".", "")

    def _discard_held(self):
        """The way out of a held draft whose cancel keeps being refused (a refusal no retry helps: a file written
        outside the history): delete the draft, the install untouched. A promote the game is owed for the edit goes
        with it; the game keeps its folder as it is now (review of the perf fixes, round 6, R6-2)."""
        from ..world import draft as D
        if self._stuck is None:
            return
        d = self._stuck[0]
        try:                                             # what the discard costs is read from the draft: a record the
            owed = D.promote_owed(d) is not None         # disk refuses is said, never raised out of the slot unseen
            folder = Path((D.read_meta(d) or {}).get("source") or self.source()).name
            after, force = discard_words(d, folder)      # a promote that stands: its undo goes too (GUI audit, :841)
        except (ValueError, OSError) as err:
            self._refuse(f"Not discarded: the draft could not be read ({_short(err)}). The draft is as it was.")
            return
        keeps = (f"; {folder} in the game stays as it is now, without the steps its promote took out for the edit"
                 if owed else "")
        if force:
            text = (f"Delete the draft of {folder}, its open edit and every step in it?{after}"
                    + (f" {folder} also stays without the steps its promote took out for the edit." if owed else ""))
            done = f"Draft discarded, and the undo of its promote with it: {folder} keeps what was promoted into it."
        else:
            text = f"Delete the draft of {folder}, its open edit and every step in it? The install is not touched{keeps}."
            done = f"Draft discarded: the install is not touched{keeps}."
        if not self._ask("Discard the draft?", text):
            return
        try:
            D.discard(d, root=self._drafts_root, force=force)
        except (ValueError, OSError) as err:
            self._refuse(f"Not discarded: {err}.")
            return
        self._stuck, self._sel = None, None
        self._moved(done, "")

    def _hold_stuck(self, d, err):
        """The disk refused an edit's cancel, so the draft's edit stays open: the bar holds the draft -- nothing writes
        it (Undo, Redo, a card's Accept, the refresh's own retry) until Cancel edit closes it -- and a promote the
        game is owed for the edit stays owed, run then. Dropping the edit let Undo and the cards write under it, and
        the next refresh's retry undid them (review of the perf fixes, round 5, R5-1 R5-3)."""
        self._stuck = (Path(d), _short(err), str(err))
        self.refresh()
        widgets.set_state(self.status_lbl, "error")

    def _close_stuck(self, d, why=None):
        """Close the edit a draft holds open with no one here editing it (a cancel the disk refused, a Workspace that
        closed mid-edit): back to before it, then the promote the game is owed for it (rung C19)."""
        from ..world import draft as D
        fence = D.promote_owed(d)
        try:
            D.cancel_edit(d)
        except (ValueError, OSError) as err:
            if D.history(d)["edit"]:                     # still open: held still
                self._hold_stuck(d, err)
                return
            self._stuck = None                           # closed, the rest undone: never promoted (a draft not as it
            D.settle_promote(d)                          # was), and said
            self._moved(f"{why + ': ' if why else ''}{_said(err)}."
                        + (" The game does not have the recipe now; Promote it from a card." if fence is not None
                           else ""), "error")
            return
        self._stuck = None
        note = f"{why or 'The edit is closed'}: the draft is back as it was before the edit."
        if fence is not None:
            self._repromote(d, fence, note, "")
        else:
            self._moved(note, "ok")

    def closing_runner(self):
        """The Workspace is closing (``WorldDoc.shutdown``): the runner of the bar's job, to wait for, or None. An
        opened recipe stops after the row that runs: each row is its own step and the recipe owes the game nothing,
        so composing the rest inside closeEvent froze the window for minutes (review of the C19 fixes, third
        round)."""
        if self._queue is not None:
            self._queue["closing"] = True
        if self._steps.busy():                           # an opened recipe's draft copy or a row's history step
            return self._steps
        return self._runner if self._runner.busy() else None

    def close_in_game_edit(self) -> bool:
        """The Workspace is closing and no job runs: an edit of a step that is in the game is cancelled, and its steps
        promoted back (a job, waited for in turn). True when there was one. A held in-game edit (its cancel refused)
        is tried once a close: it was never tried, the game left without its steps (round 6, R6-5)."""
        if self._stuck is not None and not self._closing_tried:
            from ..world import draft as D
            self._closing_tried = True
            if D.promote_owed(self._stuck[0]) is not None:
                self._close_stuck(self._stuck[0], "The Workspace closed with the edit open")
                return True
        e = self._edit
        if e is None or e.get("fence") is None or e.get("cancel") is not None or e.get("closing"):
            return False                                 # (a cancel or a close on its way is the worker's, waited for)
        self.cancel_edit("The Workspace closed with the edit open: it is cancelled.")
        return True

    def _moved(self, note=None, state="ok"):
        """The draft moved: the bar read again, the tab told (``on_changed``), then ``note`` said -- whatever the
        refresh or the tab's redraw does: one that raises is said with the note, never raised past it, so a stop's
        note always lands (:meth:`_redraw`)."""
        failed = self._redraw(tab=True)                  # (the tab refreshes this bar too: the note goes last)
        if failed:
            note, state = (f"{note} {failed}" if note else failed), "error"
        if note:
            try:
                short = self._on_note(note, state) if self._on_note is not None else None
            except Exception:                            # noqa: BLE001 -- the card could not say it: the bar does
                short = None
            widgets.set_state(self.status_lbl, state)
            self.status_lbl.setText(short or note)
            if short:                                    # (a card below says it whole; the next refresh clears it)
                self.status_lbl.setToolTip(note)

    # -- undo, redo --
    def key_undo(self):
        """Ctrl+Z on the World tab (the shell routes it here, never to the field stack: that reverted another tab's
        edit and jumped there, finding T26's class -- GUI audit, :781): what the Undo button does, when the bar
        offers it, else nothing. Returns why nothing was undone (for the status bar), or None."""
        return self._key(self.undo_btn, self.undo, "Undo")

    def key_redo(self):
        """Ctrl+Shift+Z on the World tab: what the Redo button does, when the bar offers it (as :meth:`key_undo`)."""
        return self._key(self.redo_btn, self.redo, "Redo")

    def _key(self, btn, act, what):
        if btn.isHidden():                               # an open or held edit holds the history: the bar's own
            return None                                  # line says what closes it
        if not btn.isEnabled():
            return f"The recipe is busy: {what} waits until it finishes." if self._busy() else btn.toolTip()
        act()
        return None

    def undo(self):
        """Undo the draft's last step. The hold is asked at the call site, live (held for the undo, let go by the
        refresh after): a bar whose last read predated another Workspace's edit undid under that open edit, and the
        edit's Cancel then reversed the undo unsaid (review of GUI audit :100)."""
        from ..world import draft as D
        d = self.draft()
        if d is None or self._card_writes("undone") or not self._take(d, "undone"):
            return
        try:
            s = D.undo(d)
        except (ValueError, OSError) as e:               # (an OSError: the disk refused a pending abort, round 3 H4)
            self._moved(f"Not undone: {e}.", "error")
            return
        self._moved(f"Undone: {s['label']}.", "")

    def redo(self):
        """Redo the draft's next step (the hold asked live, as :meth:`undo`)."""
        from ..world import draft as D
        d = self.draft()
        if d is None or self._card_writes("redone") or not self._take(d, "redone"):
            return
        try:
            s = D.redo(d)
        except (ValueError, OSError) as e:               # (an OSError: the disk refused a pending abort, round 3 H4)
            self._moved(f"Not redone: {e}.", "error")
            return
        self._moved(f"Redone: {s['label']}.", "")

    # -- save, open --
    def recipe_text(self) -> str:
        from ..world import draft as D
        from ..world import recipe as RC
        return RC.dumps(D.recipe_rows(self.draft()), base=self.source().name,
                        target_disc=self.disc() if self.disc() != 1 else None)

    def save(self):
        d = self.draft()
        if d is None:
            return
        path = self._save_path_fn(f"{self.source().name}-recipe.toml")
        if not path:
            return
        from .. import fsutil
        try:                                             # whole or not at all, and a refusal said: it raised out of
            fsutil.atomic_write_text(path, self.recipe_text())   # the slot, unseen under pythonw (GUI audit, :819)
        except (OSError, ValueError) as e:
            self._refuse(f"Not saved: {_short(e)}. Nothing was written to {Path(path).name}.")
            return
        self._moved(f"Saved the recipe to {path}.", "ok")

    def open_recipe(self):
        from ..world import draft as D
        from ..world import recipe as RC
        if self._card_writes("opened"):
            return
        path = self._open_path_fn()
        if not path:
            return
        try:
            text = Path(path).read_text(encoding="utf-8")
            if self._on_layout is not None and RC.is_layout(text):
                self._on_layout(path)                    # (the draft is not touched: world-fuse writes the folder)
                return
            rows = RC.loads(text)
            want = None if self.disc() == 1 else self.disc()
            got = RC.recipe_target(text)
            if got != want:                              # a blank world's recipe goes into a blank world (C31)
                raise ValueError("it is a blank world's recipe: pick the folder's blank world first" if got else
                                 "it is a recipe for the game's own world, and this is a blank world")
        except (OSError, ValueError) as e:               # (a row the recipe writer cannot write among them: refused
            self._refuse(f"Not opened: {e}. The draft is as it was.")    # here, before the draft is deleted: W1)
            return
        d = self.draft()
        force = False
        if d is not None:
            # What replacing the draft costs is read from it: a record the disk refuses is said, never raised out of
            # the slot unseen. A promote that stands always asks (its undo goes with the draft, GUI audit :841), even
            # on a draft with no step and no edit left -- one promoted from hand edits alone.
            try:
                after, force = discard_words(d, self.source().name)
                loses = bool(force or D.history(d)["steps"] or D.edits(d))
            except (ValueError, OSError) as err:
                self._refuse(f"Not opened: the draft could not be read ({_short(err)}). The draft is as it was.")
                return
            if force:
                text = (f"Compose {Path(path).name} into a fresh draft of {self.source().name}? The draft's current "
                        f"edits and their history are deleted.{after}")
            else:
                text = (f"Compose {Path(path).name} into a fresh draft of {self.source().name}? The draft's current "
                        "edits and their history are deleted (the install is not touched).")
            if loses and not self._ask("Replace the draft?", text):
                return
        if not self._take(D.draft_path(self.source(), root=self._drafts_root, disc=self.disc()), "opened"):
            return
        q = self._queue = {"name": Path(path).name, "rows": list(rows), "done": 0}   # held from here to the last row
        try:
            self.refresh()
            source, game, root, disc = self.source(), self._game_fn(), self._drafts_root, self.disc()

            def fresh():                                 # (2-10 s on the window's thread: PERF.md 7)
                if d is not None:                        # (force only when the prompt above named the promote's undo)
                    D.discard(d, root=root, force=force)
                return D.ensure_draft(source, game=game, root=root, disc=disc)
            self._steps.start(fresh, self._composing(self._opened))
        except Exception as err:                         # noqa: BLE001 -- refused, said: the draft was not touched
            # (the refresh raised with the queue set and nothing running: "Composing..." and every hold stood until
            # the Workspace restarted -- W1's class, GUI audit batch 9 review. A fresh draft's own failures end in
            # _opened, on the worker: nothing here raises once it began)
            if self._queue is q:
                self._queue = None
            self._refuse(f"Not opened: {_why(err)}. The draft is as it was.")

    # -- an opened recipe's rows, one step each: every step's and job's end is guarded (GUI audit batch 9, W1) --
    def _composing(self, done):
        """``done`` (the end of a step or a job of the opened recipe's chain) guarded: one that raises stops the open
        cleanly (:meth:`_compose_failed`). Handed to sys.excepthook, it left the queue set -- the bar holding the
        draft, Undo, Redo, Save and Open waiting, the tab unable to change folder, the bar saying "Composing..." --
        until the Workspace restarted, a step begin_step had opened left pending in the draft (W1: a row value the
        recipe writer refuses, ``dumps_one`` raising in :meth:`_row_snapshotted`). A done of a queue that has
        stopped (or a newer one's) does nothing: the stop owns the draft."""
        q = self._queue

        def run(*args):
            if self._queue is not q or q.get("failed"):
                return
            try:
                done(*args)
            except Exception as err:                     # noqa: BLE001 -- said, the row's writes taken back
                self._compose_failed(q, err)
        return run

    @staticmethod
    def _row_words(row) -> str:
        """A recipe row in words for a stop: its label, or -- a row the label cannot read -- its table."""
        from ..world import recipe as RC
        try:
            return RC.label(row)
        except Exception:                                # noqa: BLE001 -- a row the label cannot read is still named
            return f"a [[{row.get('table', '?')}]] row" if isinstance(row, dict) else "a row"

    def _compose_failed(self, q, err):
        """A done of opened recipe ``q``'s chain raised: stop the open there, cleanly. The row's world-fuse (if it
        began) is killed, the step begin_step opened for it is taken back on the worker -- the bar holding the draft
        until that lands, so nothing writes under the abort -- and the queue is cleared, every hold let go: Open,
        Undo, Save and a folder switch work at once. The rows composed before it stay, each its own step. The bar
        says which row failed and why."""
        if self._queue is not q or q.get("failed"):     # (defensive: _composing calls this once, for the live queue)
            if self._queue is q:
                self._queue = None
            self._say(f"Stopped {q['name']}: {_why(err)}.")
            return
        q["failed"] = True
        try:
            self._stop_open(q, err)
        except Exception as err2:                        # noqa: BLE001 -- the stop itself failed: let go all the same
            # (review of W1: a stop that raised before its abort began left the queue failed and set -- every later
            # done a no-op, the bar wedged as before. The abort is owed: the next step, Undo or Redo finishes it)
            if self._queue is q:
                self._queue = None
            self._say(f"Stopped {q['name']} after {q['done']} row{'s' if q['done'] != 1 else ''} ({_why(err)}), but "
                      f"the stop could not take the failed row's writes back ({_why(err2)}): the draft may hold an "
                      "unrecorded change, taken back when the next step, Undo or Redo begins.")

    def _stop_open(self, q, err):
        """:meth:`_compose_failed`'s stop: the note, the row's world-fuse killed, its step taken back on the worker.
        The abort starts BEFORE the bar is read again, so a refresh that raises cannot keep it from starting: the
        abort's own done (``stopped``) lets the bar go and says the stop."""
        from ..world import draft as D
        row, done = q.get("at"), q["done"]
        why = _why(err)
        held = (f"the {done} row{'s' if done != 1 else ''} before it, each its own step" if done else
                "none of the recipe's rows")
        if row is not None:
            note = (f"Stopped at row {done + 1} of {q['name']}, {self._row_words(row)}: it could not be composed "
                    f"({why}). The draft holds {held}; nothing of this row stays in it.")
        else:                                            # (between rows: the last one recorded, the next not begun)
            note = (f"Stopped {q['name']} after {done} row{'s' if done != 1 else ''} ({why}): the draft holds "
                    f"{('those' if done != 1 else 'that one') if done else 'none of its rows'}, {len(q['rows'])} not "
                    "composed.")
        self._runner.kill()                              # (a world-fuse begun for the row: its half writes are the abort's)
        d = q.get("draft")
        if d is None:                                    # (no fresh draft yet: no step to take back)
            self._queue = None
            self._moved(note, "error")
            return
        if self._steps.busy():                           # DEFENSIVE, unreachable by the chain's shape (each start is
            self._steps.wait()                           # the last act of its done): a running step ends first

        def stopped(_r, err2):
            self._queue = None                           # (first: whatever the say below does, the bar is let go)
            lost = "" if err2 is None else (f" Its writes could not be taken back ({_short(err2)}): the draft holds an "
                                            "unrecorded change, taken back when the next step begins.")
            self._moved(note + lost, "error")
        self._steps.start(lambda: D.abort_step(d), stopped)
        if self._queue is q:                             # ("Stopping...": the abort runs on the worker; inline, its
            self._redraw()                               # done has let go and said the stop)

    def _opened(self, d, err):
        if self._queue is None:
            return
        if err is not None:
            self._queue = None
            self._moved(f"Not opened: the fresh draft could not be made ({err}).", "error")
            return
        self._queue["draft"] = Path(d)                   # (a stop takes back the step it opens there)
        self._next_row(d)

    def _next_row(self, d):
        from ..world import draft as D
        from ..world import recipe as RC
        q = self._queue
        if not q["rows"]:
            self._queue = None
            self._moved(f"Composed {q['name']}: {q['done']} row{'s' if q['done'] != 1 else ''} into the draft.", "ok")
            return
        if q.get("closing"):
            self._queue = None
            self._moved(f"Stopped {q['name']} as the Workspace closed: {q['done']} row{'s' if q['done'] != 1 else ''} "
                        f"composed into the draft, {len(q['rows'])} not.", "warn")
            return
        row = q["rows"][0]
        q["at"] = row                                    # (the row a stop names, from here to its record)
        cells = RC.row_cells(row)                        # (a whole-map step for an island, carry or sink row: on a
        self._steps.start(lambda: D.begin_step(d, cells),   # worker, PERF.md 7)
                          self._composing(lambda _r, err: self._row_snapshotted(d, row, err)))

    def _row_snapshotted(self, d, row, err):
        from ..world import recipe as RC
        q = self._queue
        if q is None:
            return
        if err is not None:
            self._queue = None
            self._moved(f"Stopped at {self._row_words(row)} ({q['done']} row(s) composed): the draft's history could "
                        f"not be snapshotted ({err}).", "error")
            return
        if q.get("closing"):                             # the Workspace closed while the snapshot ran: a row not
            from ..world import draft as D               # started is not run (review of the perf commits)
            self._steps.start(lambda: D.abort_step(d), self._composing(lambda _r, _err: self._next_row(d)))
            return
        tmp = Path(tempfile.mkdtemp(prefix="ff9_recipe_")) / "row.toml"
        tmp.write_text(RC.dumps_one({k: v for k, v in row.items()}), encoding="utf-8")
        argv = self._fuse_argv(tmp, d)
        self.refresh()
        self._runner.start(argv, kit_cwd(), self._composing(lambda code, text: self._row_done(d, row, code, text)))

    def _fuse_argv(self, recipe, d):
        """The world-fuse job that composes one row into the draft ``d``. With ``--allow-overwrite``: THE MANIFEST
        DRIFT GATE refuses to compose over files its world_manifest.json recorded and that changed since, which in a
        live folder means another session wrote them; in a draft they change by design (an undo, an edit's lifted
        steps, a card's Accept), and the draft's history is its record. An edit of an opened recipe refused its own
        put-back on it. The ownership refusal at the write seam (another session's bytes) still stands."""
        argv = [sys.executable, "-m", "ff9mapkit", "--game", str(self._game_fn()), "world-fuse", str(recipe),
                "--mod-folder", str(d), "--allow-overwrite"]
        if self.disc() != 1:                             # a blank world's rows compose into its namespace (C31)
            argv += ["--target-disc", str(self.disc()), "--all-sea-target"]
        return argv

    def disc(self) -> int:
        return int(self._disc_fn())

    def _row_done(self, d, row, code, text):
        from ..world import draft as D
        from ..world import recipe as RC
        q = self._queue
        if q is None:
            return
        if code != 0:
            last = [ln for ln in text.splitlines() if ln.strip()][-1:] or [f"exit code {code}"]

            def stopped(_r, err):
                self._queue = None
                lost = "" if err is None else (f"; its writes could not be taken back ({err}): the draft holds an "
                                               "unrecorded change, taken back when the next step begins")
                self._moved(f"Stopped at {self._row_words(row)} ({q['done']} row(s) composed): {last[0]}{lost}",
                            "error")
            self._steps.start(lambda: D.abort_step(d), stopped)
            return
        self._steps.start(lambda: D.commit_step(d, row, RC.label(row)),
                          self._composing(lambda _r, err: self._row_recorded(d, row, err)))

    def _row_recorded(self, d, row, err):
        q = self._queue
        if q is None:
            return
        if err is not None:                              # its step is left whole: taken back now (round 3, H3)
            from ..world import draft as D

            def taken_back(_r, err2):
                self._queue = None
                back = ("its writes were taken back" if err2 is None else
                        f"its writes stay in the draft until they can be taken back ({err2}): the next step, Undo, "
                        "Redo or Promote takes them back first")
                self._moved(f"Stopped at {self._row_words(row)} ({q['done']} row(s) composed): its history step "
                            f"could not be recorded ({err}), so {back}.", "error")
            self._steps.start(lambda: D.abort_step(d), taken_back)
            return
        q["rows"].pop(0)
        q["done"] += 1
        q["at"] = None                                   # (recorded: a stop from here is after it, not at it)
        if self._on_changed is not None:
            self._on_changed(d)
        self._next_row(d)

    def _save_dialog(self, default):
        path, _f = QFileDialog.getSaveFileName(self, "Save recipe", default, "Recipe (*.toml)")
        return path

    def _open_dialog(self):
        path, _f = QFileDialog.getOpenFileName(self, "Open recipe", "", "Recipe (*.toml)")
        return path

    def retheme(self, pal):
        self.pal = pal

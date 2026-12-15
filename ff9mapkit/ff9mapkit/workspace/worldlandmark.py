"""The World tab's landmark tool: an enterable place where you click -- a town, a tower, a cave mouth.

The carry cards' frame (:class:`worldforest.CarryTool`) with ``world-landmark``'s parts. Click the ground; say which
field the place enters (the list holds the custom fields the game's folders register; any id can be typed), give it a
name for the approach nameplate, and pick a building if you have one. The ghost is the cell the point falls in and
the disc of trigger tiles inside it. Check runs ``world-landmark --dry-run`` and shows its plan in words.

THIS CARD DOES NOT WRITE A DRAFT (``world.landmarkedit``): a landmark is world scripts, a line of the name table and
the ground's trigger tiles, and only the last is something a draft can carry. **Place it** writes the folder itself,
after a confirmation that says so, and **Remove it** -- offered when the cell you clicked already holds a landmark --
takes back exactly what was written. Both need a relaunch: the game reads world scripts and names at launch.

A NAMED place also gets a DOT ON THE WORLD MAP (rung C39, engine patch s175), labelled with its name: the picker
beside the name says when it shows -- after the first visit (the game's own towns' rule), always, or never.

ON A BLANK WORLD (rung C32) the card is the world's WAY OUT: a place on its land where the party presses Confirm
under a "!" and enters a field of your own (``world-landmark --disc 9``), written into the blank world's own script and
its ground. No name and no building there yet (the row is hidden), and the land must be the folder's: open sea is
refused before Check.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QComboBox, QFileDialog, QHBoxLayout, QLineEdit, QPushButton

from . import widgets
from .worldforest import GATE_WORDS, CarryTool, kit_cwd

LANDMARK_GATES = {**GATE_WORDS, "landmark": "the landmark's laws", "error": "the landmark"}
#: the dot picker's choices, as ``world-landmark --map-dot`` names them
DOT_CHOICES = (("Dot after a visit", "visited"), ("Dot always", "always"), ("No dot", "off"))


class LandmarkTool(CarryTool):
    """The landmark card."""

    TITLE, NOUN, PART, VERB = "Landmark", "landmark", "folder's landmarks", "world-landmark"
    GATES = LANDMARK_GATES
    CHECK_TIME = "a few seconds"

    def __init__(self, pal, panel, *, game_fn, source_fn, outline_fn=None, pick_file=None, **kw):
        self._building = None                            # the building's OBJ path, or None
        self._pick_file = pick_file or self._file_dialog
        super().__init__(pal, panel, game_fn=game_fn, source_fn=source_fn,
                         outline_fn=outline_fn or (lambda _key: self.FE.facts(source_fn(), game_fn(),
                                                                              disc=self.disc())), **kw)
        self.accept_btn.setText("Place it")
        self.accept_btn.setToolTip("Write this landmark into the folder itself: the world's scripts, the name table "
                                   "and the ground's trigger tiles (world-landmark). It asks first; Remove it takes "
                                   "it back out.")
        self.remove_btn = QPushButton("Remove it")
        self.remove_btn.setProperty("role", "quiet")
        self.remove_btn.setToolTip("Take the landmark in this cell back out of the folder (world-landmark --remove).")
        self.remove_btn.clicked.connect(self._remove)
        self.accept_row.insertWidget(1, self.remove_btn)
        self._say("Click the ground where the place stands.", "")
        self._sync_world_rows()
        self._sync_buttons()

    def _edit_module(self):
        from ..world import landmarkedit
        return landmarkedit

    def _build_handles(self, row):
        row.addWidget(widgets.role_label("Enters", "caption"))
        self.enters_box = QComboBox()
        self.enters_box.setEditable(True)
        self.enters_box.setMinimumContentsLength(22)     # "6500  (FF9CustomMap)" whole: a shorter box scrolled
        self.enters_box.activated.connect(lambda _ix: self.enters_box.lineEdit().home(False))   # its id out of view
        self.enters_box.setAccessibleName("Field the landmark enters")
        self.enters_box.setToolTip("The field this place enters (world-landmark --enters). The list holds the custom "
                                   "fields the game's mod folders register; type any id -- 300 is the Ice Cavern, "
                                   "and a stock place keeps the game's own entrance and name.")
        self.enters_box.editTextChanged.connect(lambda _t: self._handles_changed())
        row.addWidget(self.enters_box)
        row2 = QHBoxLayout()                             # the name and the building on a row of their own: beside
        row2.setSpacing(8)                               # the field picker the name was squeezed to a few letters
        self._extra_rows = (row2,)
        self.name_lbl = widgets.role_label("Name", "caption")
        row2.addWidget(self.name_lbl)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("on its nameplate (optional)")
        self.name_edit.setMaxLength(40)
        self.name_edit.setAccessibleName("Landmark name")
        self.name_edit.setToolTip("A custom place's name on the approach nameplate, with \"Enter with [X]\" under it "
                                  "(world-landmark --name). It reads \"?\" until the first visit, as a stock town's "
                                  "does. Left empty, the place waits for Confirm under a \"!\".")
        self.name_edit.textChanged.connect(lambda _t: self._sync_dot_box())
        self.name_edit.textChanged.connect(lambda _t: self._handles_changed())
        self.name_edit.setMinimumWidth(self.name_edit.fontMetrics().horizontalAdvance("M" * 14))   # (text units)
        row2.addWidget(self.name_edit, 1)
        self.dot_box = QComboBox()                       # (on the name's row: a third handle row clipped the
        for label, mode in DOT_CHOICES:                  # verdict at 150%, the C28 law)
            self.dot_box.addItem(label, mode)
        self.dot_box.setAccessibleName("Dot on the world map")
        self.dot_box.setToolTip("A named place's dot on the world map (Select), labelled with its name "
                                "(world-landmark --map-dot). After a visit: it shows once the party has entered the "
                                "place, as the game's own towns do. Always: from the start. No dot: none. Needs the "
                                "Dream World IX engine (patch s175).")
        self.dot_box.currentIndexChanged.connect(lambda _ix: self._handles_changed())
        row2.addWidget(self.dot_box)
        self._sync_dot_box()
        self.building_btn = QPushButton("Building…")
        self.building_btn.setProperty("role", "quiet")
        self.building_btn.setToolTip("Pick an OBJ (modelled in Blender) to stand there (world-landmark --building): "
                                     "seated on the ground, its footprint blocked so the party stops at its wall.")
        self.building_btn.clicked.connect(self._choose_building)
        row2.addWidget(self.building_btn)
        self.building_lbl = widgets.role_label("No building", "caption")
        row2.addWidget(self.building_lbl)
        self.no_building_btn = QPushButton("No building")
        self.no_building_btn.setProperty("role", "quiet")
        self.no_building_btn.setToolTip("Place the entrance without a building.")
        self.no_building_btn.clicked.connect(lambda: self.set_building(None))
        self.no_building_btn.hide()
        row2.addWidget(self.no_building_btn)

    def donor(self):
        return self.FE.DONOR

    # -- the world: a blank world's way out (rung C32) --
    def blank(self) -> bool:
        return self.disc() != 1

    def world_changed(self):
        super().world_changed()
        self._sync_world_rows()

    def _sync_world_rows(self):
        """A blank world's way out has no name and no building yet: the row goes (and what it held)."""
        on = not self.blank()
        if not on:
            self.name_edit.blockSignals(True)
            self.name_edit.clear()
            self.name_edit.blockSignals(False)
            self._building = None
            self.building_lbl.setText("No building")
        for w in (self.name_lbl, self.name_edit, self.building_btn, self.building_lbl, self.dot_box):
            w.setVisible(on)
        self.no_building_btn.setVisible(on and bool(self._building))
        if hasattr(self, "draft_lbl"):
            self._refresh_draft_label()

    def _sync_dot_box(self):
        """The dot carries the place's name, so it is offered only while a name is typed."""
        named = bool(self.name_edit.text().strip())
        self.dot_box.setEnabled(named)
        self.dot_box.setToolTip(self.dot_box.toolTip().split("\n")[0] + ("" if named else
                                "\nGive the place a name first: the dot is labelled with it."))

    def map_dot(self) -> str:
        return self.dot_box.currentData() or "visited"

    # -- the handles --
    def enters(self):
        """The field id typed or picked, or None while it is not a number."""
        text = self.enters_box.currentText().strip().split()
        try:
            return int(text[0]) if text else None
        except ValueError:
            return None

    def set_building(self, path):
        self._building = str(path) if path else None
        self.building_lbl.setText(Path(self._building).name if self._building else "No building")
        self.no_building_btn.setVisible(bool(self._building))
        self._handles_changed()

    def _file_dialog(self):
        path, _f = QFileDialog.getOpenFileName(self, "The landmark's building", "", "Wavefront OBJ (*.obj)")
        return path or None

    def _choose_building(self):
        path = self._pick_file()
        if path:
            self.set_building(path)

    def open_tool(self):
        """Each open reads the folder's facts again: the fields the game's folders register move with every deploy
        (a new room, a slot reverted), and the list was filled from the first open's read for the whole session (GUI
        audit :218). The read is the card's usual one, on a worker."""
        self._outlines.pop(self.donor(), None)
        super().open_tool()

    def _outline_loaded(self, _donor, facts):
        """The folder's facts arrived: the field list follows them (a deploy or a world switch since moved what is
        registered), keeping what was typed or picked as it stands.

        Only a CHANGED list is rebuilt. Every keystroke in the box replays the cached facts through here
        (editTextChanged -> _handles_changed -> _load_outline), and a rebuild's clear() and setEditText() put the caret
        at the end and wiped the box's undo: after the first digit typed inside an id the rest landed at its end (2
        then 4 after the 6 of 6500 gave 625004, not 624500). A rebuild that is owed keeps the caret and the selection
        where they were."""
        box = self.enters_box
        items = [(f"{fid}  ({folder})", fid) for fid, folder in sorted((facts or {}).get("fields", {}).items())]
        if [(box.itemText(k), box.itemData(k)) for k in range(box.count())] == items:
            return                                       # the list already says this: the line edit is left alone
        edit = box.lineEdit()
        typed, caret = box.currentText(), edit.cursorPosition()
        start, picked = edit.selectionStart(), len(edit.selectedText())
        box.blockSignals(True)
        box.clear()
        for label, fid in items:
            box.addItem(label, fid)
        box.setEditText(typed)
        if picked and caret == start:                    # the selection as it was, its caret on the same end
            edit.setSelection(start + picked, -picked)
        elif picked:
            edit.setSelection(start, picked)
        else:
            edit.setCursorPosition(caret)
        box.blockSignals(False)

    def _facts(self) -> dict:
        return self._outlines.get(self.donor()) or {}

    def _here(self):
        return self.FE.here(self._facts().get("placed"), self.center) if self.center is not None else None

    def _folder(self) -> str:
        return self.FE.folder_arg(self.source(), self._game_fn())

    # -- the folders: no draft --
    def target(self) -> Path:
        return self.source()

    def _refresh_draft_label(self):
        if self.blank():
            self.draft_lbl.setText(f"Written into {self.source().name} itself, not a draft: the blank world's script "
                                   "and its trigger tiles.")
        else:
            self.draft_lbl.setText(f"Written into {self.source().name} itself, not a draft: world scripts, the name "
                                   "table, trigger tiles. The game reads it at its next launch.")
        self._sync_buttons()

    def _sync_buttons(self):
        super()._sync_buttons()
        for b in (self.discard_btn, self.promote_btn, self.revert_btn):
            b.setVisible(False)                          # the draft's buttons: this card has no draft
        # Show in game: only on a blank world, where the in-place world reload re-reads its script and ground (C32's
        # lab); the game's own world reads world scripts and names at launch, so there it stays hidden
        self.show_btn.setVisible(self.blank() and self._on_reload is not None and self._show_target() is not None
                                 and self._editing is None)
        if hasattr(self, "remove_btn"):
            here = self._here()
            self.remove_btn.setVisible(here is not None)
            self.remove_btn.setEnabled(self._job is None)
            if here is not None:
                self.accept_btn.setEnabled(False)        # a cell holds one landmark: remove it first

    def handles(self):
        if self.center is None or self.enters() is None:
            return None
        return tuple(self._cmd("-", dry_run=False))

    # -- the shape and the laws --
    def _cmd(self, target, *, dry_run, report=None):
        blank = self.blank()
        return self.FE.command(target, self.center, self.enters() or 0,
                               name=None if blank else self.name_edit.text(),
                               building=None if blank else self._building, dry_run=dry_run, report=report,
                               disc=self.disc(), map_dot="visited" if blank else self.map_dot())

    def _shape(self, _facts, ground_y):
        return self.FE.ghost(self.fcenter(), ground_y)

    def _preview_at(self, facts, _rim):
        here = self.FE.here((facts or {}).get("placed"), self.center)
        if here is not None:
            what = f"\"{here['name']}\"" if here.get("name") else "a landmark"
            dest = f" into field {here['enters']}" if here.get("enters") is not None else ""
            return {"ok": False, "where": [], "why": f"this cell already holds {what}{dest}. Remove it to place "
                                                     "another here, or click another cell", "held": True}
        if self.blank() and not self._world_land([self._block()]):
            return {"ok": False, "where": [], "why": "this is open sea, and a blank world's way out stands on land "
                                                     "made there (add an island first)"}
        if self.enters() is None:
            return {"ok": False, "where": [], "why": "say which field it enters (pick one, or type its id)",
                    "wait": True}
        return {"ok": True, "where": [], "why": ""}

    def _block(self):
        from ..world import entrance as EN
        from ..world import landmark as LM
        return tuple(EN.cell_to_block(*LM.cell_for(self.center)))

    # -- the jobs: against the folder itself --
    def _start(self, kind):
        self._run_live(kind)

    def _blocked_by_draft(self):
        from ..world import draft as D
        d = self.draft()
        return d is not None and bool(D.edited_blocks(d))

    def _run_live(self, kind, argv=None):
        key = self.handles() if kind != "remove" else ("remove", self.center)
        if key is None:
            self._job = None
            return
        report = self._scratch("ff9_landmark_") / "verdict.json"
        if argv is None:
            argv = self._cmd(self._folder(), dry_run=kind == "check", report=report)
        else:
            argv = argv + ["--report-json", str(report)]
        self._job = (kind, key)
        self._say({"check": f"Checking the plan ({self.CHECK_TIME})…",
                   "accept": f"Placing the landmark in {self.source().name}…",
                   "remove": f"Removing the landmark from {self.source().name}…"}[kind], "")
        self._sync_buttons()
        pre = [sys.executable, "-m", "ff9mapkit", "--game", str(self._game_fn())]
        self._runner.start(pre + [str(a) for a in argv], kit_cwd(),
                           lambda code, text: self._live_done(kind, key, report, code, text))

    def _live_done(self, kind, key, report, code, text):
        if self._job != (kind, key):
            self._drop_scratch(report.parent)
            return                                       # superseded (a handle moved, or the card closed)
        self._job = None
        v = self.FE.read_verdict(report)
        self._drop_scratch(report.parent)
        if v is None:
            last = [ln for ln in text.splitlines() if ln.strip()][-1:] or [f"exit code {code}"]
            v = {"ok": False, "dry_run": kind == "check",
                 "refused": {"gate": "error", "message": f"the job ended without a verdict: {last[0]}", "where": []}}
        if kind == "check":
            self._verdict = (key, v)
            self._redraw()
            return
        if not v.get("ok"):
            msg = (v.get("refused") or {}).get("message", "it was refused")
            self._verdict = None
            self._say(f"Not {'placed' if kind == 'accept' else 'removed'}: {msg}", "error")
            self._sync_buttons()
            return
        src = self.source().name
        pt = self.center
        self.center = self._ghost = self._verdict = None
        self._last_center = pt
        self.panel.set_overlays([])
        self.panel.set_ghost(None)
        self._outlines = {}                              # the folder's landmarks changed: read them again
        self._load_outline(self.donor())
        if kind == "accept" and v.get("world") is not None:
            self._say(f"Placed the way out of blank world {v['world']} into field {v.get('enters')}: "
                      f"{v.get('tiles', 0)} trigger tiles. In the game, {self._pick_up()}: no relaunch. Click its "
                      "cell again to remove it.", "ok")
        elif kind == "accept":
            title = f"\"{v['name']}\"" if v.get("name") else f"into field {v.get('enters')}"
            self._say(f"Placed {title} in {src}: {v.get('tiles', 0)} trigger tiles. Relaunch the game to see it "
                      "(world scripts and names are read at launch). Click its cell again to remove it.", "ok")
        else:
            if (v.get("removed") or {}).get("world") is not None:
                after = self._pick_up()
                after = after[0].upper() + after[1:] + ": no relaunch"
            else:
                after = "Relaunch the game to apply"
            self._say(f"Removed from {src}: " + "; ".join((v.get("words") or [])[1:]) + f". {after}.", "ok")
        self._sync_buttons()
        if self._on_changed is not None:
            self._on_changed(None)                       # the folder itself moved: the view reads it again

    def _pick_up(self) -> str:
        """How the running game picks up a change to a blank world's way out, in words: Show in game where the card
        offers it (a dev checkout), else entering that world again."""
        if self._on_reload is not None:
            return "Show in game picks it up (or enter the world again)"
        return "enter the world again to pick it up"

    def _accept(self):
        v = self._current_verdict()
        if v is None or not v["ok"]:
            return
        src = self.source().name
        if self._blocked_by_draft():
            self._say(f"Promote or discard the draft of {src} first: a landmark is written into {src} itself, and "
                      "promoting the draft afterwards could write its older ground over the trigger tiles.", "warn")
            return
        if self.blank():
            q = (f"This writes {src} in the game folder, not a draft: the blank world's script in every language "
                 f"and the trigger tiles on its ground. Remove it takes it back out. In the game, {self._pick_up()}.")
        else:
            q = (f"This writes {src} in the game folder, not a draft: the world's scripts in every language, the "
                 "name table, and the trigger tiles on the ground. Remove it takes it back out. The game shows it "
                 "after a relaunch.")
        if not self._ask("Place the way out?" if self.blank() else "Place the landmark?", q):
            return
        self._run_live("accept")

    def _remove(self):
        here = self._here()
        if here is None or self._job is not None:
            return
        if self.blank():                                 # a blank world's way out: its own script, no name, no relaunch
            title = "Remove the way out?"
            text = (f"Take the way out in this cell back out of {self.source().name}: its trigger out of the blank "
                    f"world's script and the event bits off its tiles. In the game, {self._pick_up()}.")
        else:
            what = f"\"{here['name']}\"" if here.get("name") else "the landmark in this cell"
            title = "Remove the landmark?"
            text = (f"Take {what} back out of {self.source().name}: its trigger out of the world's scripts, the event "
                    "bits off its tiles, its name out of the table. The game follows after a relaunch.")
        if not self._ask(title, text):
            return
        self._run_live("remove", self.FE.remove_command(self._folder(), self.center, disc=self.disc()))

    def _copy_command(self):
        if self.center is None or self.enters() is None:
            return
        import subprocess
        argv = ["ff9mapkit"] + self._cmd(self._folder(), dry_run=False)
        QGuiApplication.clipboard().setText(subprocess.list2cmdline(argv))

    # -- the words --
    def _pass_text(self, v, where):
        """The plan in one line (the verb's full words are the banner's tooltip): what it is called, what it
        enters and how, and how many tiles trigger it."""
        tiles = f"{v.get('tiles', 0)} trigger tile{'s' if v.get('tiles', 0) != 1 else ''}"
        if v.get("world") is not None:
            text = (f"Ready: the way out of blank world {v['world']} into field {v.get('enters')} under a \"!\", "
                    f"{tiles}; Confirm to leave.")
        elif v.get("route") == "stock":
            text = f"Ready: the game's own entrance into field {v.get('enters')} (its own name), {tiles}."
        elif v.get("name"):
            text = (f"Ready: \"{v['name']}\" enters field {v.get('enters')} on nameplate case {v.get('case')}, "
                    f"{tiles}; Confirm to enter.")
            dot = v.get("dot")
            if dot:
                text += (" Its dot on the world map shows " + ("from the start." if dot.get("show") == "always"
                                                                 else "after the first visit."))
        else:
            text = f"Ready: enters field {v.get('enters')} under a \"!\" (no nameplate), {tiles}; Confirm to enter."
        if self._building:
            text += " Its building is seated and its footprint blocked."
        warn = v.get("warnings") or []
        if warn:
            text += " Note: " + " ".join(str(w) for w in warn)
        self.verdict_lbl.setToolTip("\n".join(str(w).strip() for w in v.get("words") or []))
        return text, "warn" if warn else "ok"

    def _preview_text(self, pv):
        if pv.get("wait"):
            return f"Standing {self._where()}: {pv['why']}.", ""
        return f"Not here: {pv['why']}.", "warn"

    def _where(self):
        from ..world import landmark as LM
        cell = LM.cell_for(self.center)
        return f"at x {self.center[0]:g}, z {self.center[1]:g} (cell {cell[0]}, {cell[1]})"

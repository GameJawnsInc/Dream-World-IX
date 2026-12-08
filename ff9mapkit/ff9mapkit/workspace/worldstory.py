"""The World tab's story card: the world that changes when the story does (editor rungs C28, C29; engine s92, s93).

What changes, picked on the card's Change box:

* THE GROUND (rung C28). The Reshape card's stamp -- raise, lower or level the ground under a disc -- made in the
  ground the blocks switch TO: ``world-terrain --form 2 --when <condition>`` arms each block it writes (its
  ``Form.txt``) once every gate has passed, and replays the stamp, armed, on disc 4's own ground.
* THE BUILDING (rung C29). A click names a block. "Removed": its stock building is gone once the condition holds, the
  hole under it filled from the ground round it (``world-forms --building2 X Y none``). "Another building": an OBJ
  stands there then, centred on the click, render only with the ground under it blocked, on a block with a building
  or none (``--building2 X Y PATH.obj --at``, engine s93).
* THE ENTRANCE (rung C29). A click names a block with an entrance. "Closes": walking onto its tiles does nothing once
  the condition holds; "Opens only then": they enter only then (``--entrance2 X Y off|only``).

Every Accept is ONE call: the verb plans disc 4 too, arms both discs in the same call, and leaves disc 4 as it is when
disc 4 refuses (its ground can lack the building or the entrance), saying so.

THE CONDITION is an NCalc expression the engine evaluates once per world load (like an ``Environment.txt``
``[Condition=...]``). The card spells the two everyday ones: a story flag being set (8712-16143, the bits clear of
the game's own and the engine's), and the story having reached a ScenarioCounter; anything else is typed. A field
script sets a flag (``[[on_entry]]``, a cutscene's ``flag`` step); the ``~`` menu's Flags tab sets one by hand. A block
switches on ONE condition: every change on it must name the same one (the verbs refuse another).

WHO SETS THE FLAG (rung C30). A flag nothing sets never becomes true, so a change on it is authored and never happens
in play. Every check says which script the game loads sets the flag (the verbs' ``set_by``, read by
:mod:`ff9mapkit.flagwriters` from the mod folders' field, world and battle scripts), or warns that none does. The
**Flags…** button lists the flags the loaded scripts set, by script, to pick one, with the names the open field,
campaign or journey gives them (``[[flag]]``; the install keeps no names), and the flags the open project names that
nothing loaded sets yet.

WHAT THE VIEW DRAWS. The 3D view's Story switch draws the ground as it starts (Before) or with every condition held
(After); the card turns it to After when it opens. The view draws ground only: a story building or entrance shows in
the game, not in the view.

SHOW BEFORE / SHOW AFTER. For a flag condition, after a Promote, the card can clear or set that flag in the running
game before the world reloads, so both states can be walked without playing to the moment (memory only: the flag
is saved only if the game is saved). Any other condition shows the story as the game has it.

Stock's 26 story blocks (Alexandria, Cleyra, the Water Shrine ...) switch with their places and are not this card's:
the cheap law refuses them. Every other gate is the verbs'.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QComboBox, QFileDialog, QLineEdit, QMenu, QPushButton, QSpinBox

from . import widgets
from .worldterrain import TERRAIN_GATES, TerrainTool

STORY_GATES = {**TERRAIN_GATES, "error": "the story change", "story": "the story change",
               "entrance": "the entrance"}
WHEN_WORDS = (("flag", "A story flag is set"), ("scenario", "The story reaches"), ("custom", "This condition"))
CHANGE_WORDS = (("ground", "The ground"), ("building", "The building"), ("entrance", "The entrance"))
BUILDING_WORDS = (("none", "Removed"), ("obj", "Another building"))
ENTRANCE_WORDS = (("off", "Closes"), ("only", "Opens only then"))
DEFAULT_SCENARIO = 6000                          # an example the field accepts: a disc-1 ScenarioCounter


class StoryTool(TerrainTool):
    """The story card."""

    TITLE, NOUN, PART, VERB = "Change with the story", "story change", "ground", "world-terrain or world-forms"
    BLANK_ARGS = None                             # not on a blank world: its story forms are unproven there (C31)
    GATES = STORY_GATES

    def __init__(self, pal, panel, *, pick_file=None, flag_scan=None, flag_names=None, **kw):
        self._obj = None                                 # "Another building": its OBJ path, or None
        self._pick_file = pick_file or self._file_dialog
        self._flag_scan = flag_scan or self._scan_flags  # game -> flagwriters.scan rows (a seam: tests, gui_snap)
        self._flag_rows = None                           # the last scan, (game, rows); the menu is built from it
        self._flag_names = flag_names or dict            # () -> {bit: name}: the open project's [[flag]] names
        self.flag_menu = None
        self.flag_submenus = {}
        super().__init__(pal, panel, **kw)
        self.show_before_btn = QPushButton("Show before")
        self.show_after_btn = QPushButton("Show after")
        for btn, on in ((self.show_before_btn, False), (self.show_after_btn, True)):
            btn.setProperty("role", "quiet")
            btn.clicked.connect(lambda _c=False, on=on: self._show_story(on))
            self.draft_row.addWidget(btn)
        self._sync_when()
        self._sync_change()

    # -- the handles: the reshape's, a building's, an entrance's; then Change and When --
    def _build_handles(self, row):
        """Row 1: the reshape's handles, or the building's, or the entrance's (one set shows). Row 2: Change, the
        reshape's Edge, When (a third row floored the page past a 1280x850 window at 150% and clipped the verdict).
        The condition as written is the spin box's tooltip, not a label: the flag or the ScenarioCounter is what a
        person reads."""
        super()._build_handles(row)
        from ..world import forms as F
        self.building_box = QComboBox()
        self.building_box.setAccessibleName("Story building")
        for key, word in BUILDING_WORDS:
            self.building_box.addItem(word, key)
        self.building_box.setToolTip("Removed: the block's stock building is gone once the condition holds, and the "
                                     "hole under it is filled from the ground round it. Another building: an OBJ "
                                     "stands there then, where you click (render only; the ground under it is "
                                     "blocked), on a block with a building or without one.")
        row.addWidget(self.building_box)
        self.obj_btn = QPushButton("Building…")
        self.obj_btn.setProperty("role", "quiet")
        self.obj_btn.setToolTip("Pick the OBJ (modelled in Blender) that stands there once the condition holds.")
        self.obj_btn.clicked.connect(self._choose_obj)
        row.addWidget(self.obj_btn)
        self.obj_lbl = widgets.role_label("No OBJ picked", "caption")
        row.addWidget(self.obj_lbl)
        self.entrance_box = QComboBox()
        self.entrance_box.setAccessibleName("Story entrance")
        for key, word in ENTRANCE_WORDS:
            self.entrance_box.addItem(word, key)
        self.entrance_box.setToolTip("Closes: walking onto the block's entrance does nothing once the condition holds. "
                                     "Opens only then: the entrance works only once the condition holds. Its field "
                                     "and nameplate stay as they are; only the ground's entrance tiles switch.")
        row.addWidget(self.entrance_box)
        row2 = self._extra_rows[0]
        self.change_box = QComboBox()                    # no caption: the card's title says "Change with the story",
        self.change_box.setAccessibleName("Story change kind")   # and the floor needs the room (the Flags button)
        for key, word in CHANGE_WORDS:
            self.change_box.addItem(word, key)
        self.change_box.setToolTip("What changes when the story does: the ground under a disc, a block's building, or "
                                   "a block's entrance. A block switches on one condition, so every change on it "
                                   "names the same one.")
        row2.insertWidget(0, self.change_box)
        at = row2.count() - 1                            # in front of the Edge row's stretch

        def put(w, stretch=0):
            nonlocal at
            row2.insertWidget(at, w, stretch)
            at += 1
        put(widgets.role_label("When", "caption"))
        self.when_box = QComboBox()
        self.when_box.setAccessibleName("Story change condition kind")
        for key, word in WHEN_WORDS:
            self.when_box.addItem(word, key)
        self.when_box.setToolTip("When the blocks switch: a story flag your fields set, the story reaching a "
                                 "ScenarioCounter, or any condition the engine can read. The engine decides once per "
                                 "world load.")
        put(self.when_box)
        self.flag_spin = QSpinBox()
        self.flag_spin.setRange(*F.FLAG_RANGE)
        self.flag_spin.setValue(F.FLAG_RANGE[0])
        self.flag_spin.setAccessibleName("Story flag")
        put(self.flag_spin)
        self.flags_btn = QPushButton("Flags…")
        self.flags_btn.setProperty("role", "quiet")
        self.flags_btn.setAccessibleName("Pick a flag the game sets")
        self.flags_btn.setToolTip("The story flags the game's own scripts set -- the fields, world scripts and battle "
                                  "scripts it loads from your mod folders -- by script. Pick one, and the change "
                                  "happens when that script sets it.")
        self.flags_btn.clicked.connect(self._pick_flag)
        put(self.flags_btn)
        self.scenario_spin = QSpinBox()
        self.scenario_spin.setRange(0, 65535)
        self.scenario_spin.setValue(DEFAULT_SCENARIO)
        self.scenario_spin.setAccessibleName("ScenarioCounter")
        put(self.scenario_spin)
        self.cond_edit = QLineEdit()
        self.cond_edit.setAccessibleName("Story change condition")
        self.cond_edit.setPlaceholderText("(GetEventGlobalByte(1089) & 1) != 0")
        self.cond_edit.setToolTip("Any NCalc condition, as in Environment.txt: GetEventGlobalByte(n), ScenarioCounter, "
                                  "WorldDisc, &&, ||. One line, its parentheses balanced.")
        put(self.cond_edit, 1)
        self.when_box.currentIndexChanged.connect(lambda _ix: self._when_changed())
        self.flag_spin.valueChanged.connect(lambda _v: self._when_changed())
        self.scenario_spin.valueChanged.connect(lambda _v: self._when_changed())
        self.cond_edit.textEdited.connect(lambda _t: self._when_changed())
        self.change_box.currentIndexChanged.connect(lambda _ix: self._change_changed())
        self.building_box.currentIndexChanged.connect(lambda _ix: self._change_changed())
        self.entrance_box.currentIndexChanged.connect(lambda _ix: self._handles_changed())

    def change(self) -> str:
        return self.change_box.currentData() or "ground"

    def building(self) -> str:
        return self.building_box.currentData() or "none"

    def entrance(self) -> str:
        return self.entrance_box.currentData() or "off"

    def _sync_change(self):
        """One set of handles shows: the reshape's (as its operation has them), the building's, or the entrance's."""
        kind = self.change()
        ground = (self.op_box, self.radius_lbl, self.radius, self.edge_lbl, self.falloff_box)
        for w in ground:
            w.setVisible(kind == "ground")
        if kind == "ground":
            flat = self.op() == "flatten"
            for w in (self.amount_lbl, self.amount):
                w.setVisible(not flat)
            for w in (self.level_lbl, self.level):
                w.setVisible(flat)
        else:
            for w in (self.amount_lbl, self.amount, self.level_lbl, self.level):
                w.setVisible(False)
        self.building_box.setVisible(kind == "building")
        self.obj_btn.setVisible(kind == "building" and self.building() == "obj")
        self.obj_lbl.setVisible(kind == "building" and self.building() == "obj")
        self.entrance_box.setVisible(kind == "entrance")

    def _op_changed(self):
        if not hasattr(self, "change_box"):              # (the reshape's own __init__ calls it before the rest)
            return super()._op_changed()
        self._sync_change()
        self._handles_changed()

    def _change_changed(self):
        self._sync_change()
        self._verdict = None
        self._handles_changed()

    def _file_dialog(self):
        path, _f = QFileDialog.getOpenFileName(self, "The story's building", "", "Wavefront OBJ (*.obj)")
        return path or None

    def _choose_obj(self):
        path = self._pick_file()
        if path:
            self.set_obj(path)

    def set_obj(self, path):
        self._obj = str(path) if path else None
        self.obj_lbl.setText(Path(self._obj).name if self._obj else "No OBJ picked")
        self._handles_changed()

    def when_kind(self) -> str:
        return self.when_box.currentData() or "flag"

    def when(self) -> str | None:
        """The condition the blocks switch on, as the command spells it; None while a typed one cannot be read."""
        from ..world import forms as F
        kind = self.when_kind()
        if kind == "flag":
            return F.flag_condition(self.flag_spin.value())
        if kind == "scenario":
            return F.scenario_condition(self.scenario_spin.value())
        try:
            return F.check_condition(self.cond_edit.text())
        except ValueError:
            return None

    def flag(self) -> int | None:
        """The story flag the condition tests, or None (the Show before / after buttons need one)."""
        from ..world import forms as F
        cond = self.when()
        return None if cond is None else F.condition_flag(cond)

    def _sync_when(self):
        from ..world import forms as F
        kind = self.when_kind()
        self.flag_spin.setVisible(kind == "flag")
        self.flags_btn.setVisible(kind == "flag")
        self.scenario_spin.setVisible(kind == "scenario")
        self.cond_edit.setVisible(kind == "custom")
        cond = self.when()
        written = "" if cond is None else f" Written into each block's Form.txt as: {cond}"
        self.flag_spin.setToolTip(f"The story flag (gEventGlobal bit, {F.FLAG_RANGE[0]}-{F.FLAG_RANGE[1]}: clear of "
                                  "the game's own and the engine's). A field sets it ([[on_entry]], a cutscene); the "
                                  "~ menu's Flags tab sets it by hand." + (written if kind == "flag" else ""))
        self.scenario_spin.setToolTip("The ScenarioCounter the story must have reached (the main story counter; disc 4 "
                                      "starts at 11090)." + (written if kind == "scenario" else ""))

    def _when_changed(self):
        self._sync_when()
        self._handles_changed()

    # -- the flags the game sets (rung C30) --
    @staticmethod
    def _scan_flags(game):
        from .. import flagwriters as FW
        return FW.scan(game, cache=FW.default_cache(game))

    def _pick_flag(self):
        """Read which flags the loaded scripts set (on a worker), then show them as a menu under the button. Read on
        EVERY click: kept for the session, a field deployed since never showed its flags. The scan's disk cache keys
        each script on its size and mtime, so a read with nothing new is cheap (205 scripts: ~4.9 s cold, ~0.07 s
        warm, measured); only a changed script is decoded again."""
        game = self._game_fn()
        self.flags_btn.setEnabled(False)
        self.flags_btn.setText("Reading…")
        self._bg("flags", lambda: (str(game), self._flag_scan(game)))

    def _on_bg(self, what, serial, result, err):
        if what != "flags":
            return super()._on_bg(what, serial, result, err)
        self.flags_btn.setEnabled(True)
        self.flags_btn.setText("Flags…")
        if err is not None:
            self._say(f"Which flags the game's scripts set could not be read: {err}", "error")
            return
        self._flag_rows = result
        self._show_flag_menu()

    def _show_flag_menu(self):
        from .. import flagwriters as FW
        from ..world import forms as F
        rows = self._flag_rows[1]
        flags = FW.set_flags(rows, *F.FLAG_RANGE)
        try:
            names = {int(b): str(n) for b, n in (self._flag_names() or {}).items()}
        except Exception:                                # noqa: BLE001 -- names are a courtesy, never a blocker
            names = {}
        by = {}
        for bit, ws in flags.items():
            for w in ws:
                by.setdefault(w["label"], []).append((bit, len(ws) - 1, bool(w["sets"]), w["whole_byte"]))
        if self.flag_menu is not None:                   # the last click's menu, its submenus with it: a menu per
            self.flag_menu.deleteLater()                 # click lived as this card's child for the session (it is
            self.flag_menu = None                        # long closed -- the button is busy while a scan runs)
        menu = QMenu(self)
        menu.setAccessibleName("Story flags the game sets")
        n = f"{len(rows)} script{'s' if len(rows) != 1 else ''}"
        head = menu.addAction(f"Story flags, by the script that sets them ({n} read from the mod folders):" if by else
                              f"None of the {n} the game loads from its mod folders sets a story flag")
        head.setEnabled(False)
        self.flag_submenus = {}                          # label -> its submenu (kept: QAction.menu() wrappers die)
        for label in sorted(by, key=lambda k: (k.split(" ")[0], k)):
            sub = self.flag_submenus[label] = menu.addMenu(label)
            for bit, others, sets, whole in by[label]:
                text = str(bit) + (f" {names[bit]}" if bit in names else "") + ("" if sets else " (computed)")                     + (" (a whole byte)" if whole else "") + (f" (also {others} more)" if others else "")
                act = sub.addAction(text)
                act.triggered.connect(lambda _c=False, b=bit: self.flag_spin.setValue(b))
        own = sorted(b for b in names if F.FLAG_RANGE[0] <= b <= F.FLAG_RANGE[1] and b not in flags)
        if own:                                          # named in the open project, set by nothing the game loads
            menu.addSeparator()
            sub = self.flag_submenus["In your project, not set yet"] = menu.addMenu("In your project, not set yet")
            sub.setToolTip("Flags the open field, campaign or journey names that nothing the game loads sets yet: "
                           "deploy the field that sets one, and the change happens when it does.")
            for bit in own:
                act = sub.addAction(f"{bit} {names[bit]}")
                act.triggered.connect(lambda _c=False, b=bit: self.flag_spin.setValue(b))
        self.flag_menu = menu
        if not self._sync:                               # tests and gui_snap read the menu, never block on it
            menu.popup(self.flags_btn.mapToGlobal(self.flags_btn.rect().bottomLeft()))

    def _seat_when(self, when: str):
        from ..world import forms as F
        flag, scen = F.condition_flag(when), F.condition_scenario(when)
        kind = "flag" if flag is not None and F.FLAG_RANGE[0] <= flag <= F.FLAG_RANGE[1] else \
            "scenario" if scen is not None else "custom"
        for w in (self.when_box, self.flag_spin, self.scenario_spin, self.cond_edit):
            w.blockSignals(True)
        self.when_box.setCurrentIndex(self.when_box.findData(kind))
        if kind == "flag":
            self.flag_spin.setValue(flag)
        elif kind == "scenario":
            self.scenario_spin.setValue(scen)
        else:
            self.cond_edit.setText(when)
        for w in (self.when_box, self.flag_spin, self.scenario_spin, self.cond_edit):
            w.blockSignals(False)
        self._sync_when()

    def _seat(self, box, key):
        ix = box.findData(key)
        if ix < 0:
            raise ValueError(f"{key!r} is not one the card offers")
        box.blockSignals(True)
        box.setCurrentIndex(ix)
        box.blockSignals(False)

    def load_row(self, row):
        """A placed story change opened again (rung C9): its kind, its handles, its condition, seated as written."""
        from ..world import storyedit as SE
        table = row.get("table")
        self._seat_when(str(row.get("when") or ""))
        if table == "terrain":
            self._seat(self.change_box, "ground")
            self._sync_change()
            return super().load_row(row)
        cell = tuple(int(v) for v in row["cell"])
        if table == "building2":
            b = str(row.get("building", "none"))
            self._seat(self.change_box, "building")
            self._seat(self.building_box, "none" if b == "none" else "obj")
            if b != "none":
                self._obj = b
                self.obj_lbl.setText(Path(b).name)
            at = row.get("at") or SE.block_centre(cell)
        elif table == "entrance2":
            self._seat(self.change_box, "entrance")
            self._seat(self.entrance_box, str(row.get("mode", "off")))
            at = SE.block_centre(cell)
        else:
            raise ValueError(f"a [[{table}]] step is not a story change")
        self._sync_change()
        from .worldforest import CarryTool
        CarryTool.place(self, float(at[0]), float(at[1]))

    # -- the shape and the laws --
    def handles(self):
        if self.center is None or self.when() is None:
            return None
        if self.change() == "building" and self.building() == "obj" and not self._obj:
            return None
        return super().handles()

    def _cmd(self, target, *, dry_run, report=None):
        when = self.when()
        if when is None:
            raise ValueError("the condition cannot be read")
        kind = self.change()
        if kind == "ground":
            return self.FE.command(target, self.center, dry_run=dry_run, report=report, when=when, **self._kw())
        from ..world import storyedit as SE
        return SE.command(target, self.center, change=kind, when=when, building=self.building(), obj=self._obj,
                          entrance=self.entrance(), dry_run=dry_run, report=report)

    def _accept_calls(self, draft, report, report4):
        """ONE call, whatever changes: the verb plans and arms disc 4 itself (a form-2 edit is never copied across
        discs), in a draft too."""
        return [self._cmd(draft, dry_run=False, report=report)]

    def _step_cells(self, verdict):
        if self.change() == "ground":
            return super()._step_cells(verdict)
        from ..world import storyedit as SE
        return [SE.cell_of(self.center)]                 # a building's or an entrance's change is its block's

    def _shape(self, ol, ground_y):
        if self.change() == "ground":
            return super()._shape(ol, ground_y)
        from ..world import storyedit as SE
        return SE.ghost(SE.cell_of(self.center), ground_y)

    def _preview_at(self, ol, rim):
        """The map-edge law (the ground) or the block's own (a building, an entrance), then the story law the static
        table settles: none of stock's 26 story blocks (they switch with their places, on their own conditions)."""
        from ..world import forms as F
        if self.change() != "ground":
            from ..world import storyedit as SE
            pv = SE.preview(self.center)
            if not pv["ok"]:
                return pv
            if self.change() == "building" and self.building() == "obj" and not self._obj:
                return {"ok": False, "where": [], "blocks": pv["blocks"], "why": "pick the building's OBJ first"}
        else:
            pv = super()._preview_at(ol, rim)
            if not pv["ok"]:
                return pv
            stock = [b for b in pv["blocks"] if b in F.SWITCHABLE]
            if stock:
                bx, by = stock[0]
                return {"ok": False, "where": [(64.0 * bx + 32.0, -(64.0 * by + 32.0))], "blocks": pv["blocks"],
                        "why": f"the disc reaches block ({bx},{by}), which already changes with "
                               f"{F.SWITCHABLE[(bx, by)]} on the game's own condition"}
        if self.when() is None:
            return {"ok": False, "where": [], "blocks": pv["blocks"],
                    "why": "the condition cannot be read (one line, its parentheses and quotes balanced)"}
        return pv

    # -- the words --
    def _pass_text(self, v, where):
        text, state = self._pass_words(v, where)
        sb = (v.get("report") or {}).get("set_by")
        if sb:                                           # who sets the flag (rung C30): none = it never happens
            text = f"{text} {sb.get('short') or sb['text']}"     # short: the verdict has three lines at 150%
            state = "warn" if sb.get("state") == "warn" else state
        return text, state

    def _pass_words(self, v, where):
        from ..world import forms as F
        r = v.get("report") or {}
        once = F.describe_condition(r.get("when") or self.when())
        if self.change() == "ground":
            text, state = super()._pass_text(v, where)       # the blocks it names say where: the verdict has 3 lines
            text = text.replace(f"Passes every gate {where}:", "Passes every gate:", 1)
            arms = [f"({a},{b})" for a, b in r.get("arms") or []]
            cells = arms[0] if len(arms) == 1 else ", ".join(arms[:-1]) + " and " + arms[-1] if arms else ""
            tail = (f" Block{'s' if len(arms) != 1 else ''} {cells} switch{'' if len(arms) != 1 else 'es'} to it "
                    f"once {once}" if arms else f" Every block it reaches already switches once {once}")
            return text.replace(". Accept writes it to the draft.", "." + tail + ". Accept writes it, disc 4 too."), \
                state
        bx, by = (v.get("blocks") or [[0, 0]])[0]
        kind = r.get("kind")
        if kind == "remove":
            fill = r.get("fill_tris") or 0
            what = (f"the building is removed once {once}"
                    + (f", and the hole under it filled with {fill} tiles from the ground round it" if fill else ""))
        elif kind in ("add", "replace"):
            name = Path(self._obj or "").name or "the OBJ"
            what = (f"{name} stands there once {once}" + (" in place of the stock building" if kind == "replace"
                                                          else "") + " (render only; the ground under it is blocked)")
        elif kind == "off":
            what = f"its entrance closes once {once}"
        elif kind == "only":
            what = f"its entrance opens only once {once}"
        else:
            what = f"it changes once {once}"
        d4 = r.get("disc4")
        tail = ("Accept writes it, disc 4 too." if d4 else
                "Accept writes it; disc 4 keeps this block as it is (" + str(r.get("disc4_note") or "")
                .split(": ", 1)[-1] + ")." if d4 is False else "Accept writes it.")
        return f"Passes every gate on block ({bx},{by}): {what}. {tail}", "ok"

    def _accepted(self, v):
        r = v.get("report") or {}
        d4 = r.get("disc4")
        self._disc4 = None if d4 is None else bool(d4)   # disc 4's outcome, inside the one call's verdict
        super()._accepted(v)

    # -- the game --
    def _sync_buttons(self):
        super()._sync_buttons()
        if not hasattr(self, "show_after_btn"):
            return
        shown = not self.show_btn.isHidden()             # what super() just set: isVisible() reads the ancestors, so
        #                                                  a job ending on a hidden tab hid Show before / after for good
        flag = self.flag()
        both = shown and flag is not None
        self.show_before_btn.setVisible(both)
        self.show_after_btn.setVisible(both)
        self.show_btn.setVisible(shown and not both)
        if flag is not None:
            self.show_before_btn.setToolTip(f"Clear story flag {flag} in the running game, make it re-read the world "
                                            "map and put the party at the change: as it is before it. Memory "
                                            "only: the flag is saved only if you save.")
            self.show_after_btn.setToolTip(f"Set story flag {flag} in the running game, make it re-read the world "
                                           "map and put the party at the change: as it is after it. Memory only: "
                                           "the flag is saved only if you save.")

    def _show_story(self, on: bool):
        t, flag = self._show_target(), self.flag()
        if t is None or flag is None or self._on_reload is None:
            return
        from ..world.frames import wrap_world_xz
        self._on_reload(*(float(c) for c in wrap_world_xz(*t)), flag=(int(flag), bool(on)))

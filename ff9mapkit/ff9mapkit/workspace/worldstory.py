"""The World tab's story card: ground that changes when the story does (editor rung C28; engine patch s92).

The Reshape card's stamp -- raise, lower or level the ground under a disc -- made in the ground the cells switch TO.
The cells the disc reaches keep the ground they have until the story reaches the card's condition; from the next
world load after it, the engine shows them the stamped ground instead, render and walk. Under the card it is one
call: ``world-terrain --form 2 --when <condition>`` arms each cell it writes (its ``Form.txt``) once every gate has
passed, and replays the stamp, armed, on disc 4's own ground, so the change holds on both discs.

THE CONDITION is an NCalc expression the engine evaluates once per world load (like an ``Environment.txt``
``[Condition=...]``). The card spells the two everyday ones: a story flag being set (8712-16143, the bits clear of
the game's own and the engine's), and the story having reached a ScenarioCounter; anything else is typed. A field
script sets a flag (``[[on_entry]]``, a cutscene's ``flag`` step); the ``~`` menu's Flags tab sets one by hand.

WHAT THE VIEW DRAWS. The 3D view's Story switch draws the ground as it starts (Before) or with every condition held
(After); the card turns it to After when it opens, since After is the ground it edits.

SHOW BEFORE / SHOW AFTER. For a flag condition, after a Promote, the card can clear or set that flag in the running
game before the world reloads, so both grounds can be walked without playing to the moment (memory only: the flag
is saved only if the game is saved). Any other condition shows the story as the game has it.

Stock's 26 story cells (Alexandria, Cleyra, the Water Shrine ...) switch with their places and are not this card's:
the cheap law refuses a disc that reaches one. Every other gate is the verb's.
"""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QLineEdit, QPushButton, QSpinBox

from . import widgets
from .worldterrain import TERRAIN_GATES, TerrainTool

STORY_GATES = {**TERRAIN_GATES, "error": "the story change"}
WHEN_WORDS = (("flag", "A story flag is set"), ("scenario", "The story reaches"), ("custom", "This condition"))
DEFAULT_SCENARIO = 6000                          # an example the field accepts: a disc-1 ScenarioCounter


class StoryTool(TerrainTool):
    """The story card."""

    TITLE, NOUN, PART, VERB = "Change with the story", "story change", "ground", "world-terrain --form 2"
    GATES = STORY_GATES

    def __init__(self, pal, panel, **kw):
        super().__init__(pal, panel, **kw)
        self._say("Click the land the story should change. The view shows the ground after the change.", "")
        self.show_before_btn = QPushButton("Show before")
        self.show_after_btn = QPushButton("Show after")
        for btn, on in ((self.show_before_btn, False), (self.show_after_btn, True)):
            btn.setProperty("role", "quiet")
            btn.clicked.connect(lambda _c=False, on=on: self._show_story(on))
            self.draft_row.addWidget(btn)
        self._sync_when()

    # -- the handles: the reshape's, then When --
    def _build_handles(self, row):
        """The reshape's handles, then When on the Edge row (a third row floored the page past a 1280x850 window at
        150% and clipped the verdict). The condition as written is the spin box's tooltip, not a label: the
        flag or the ScenarioCounter is what a person reads."""
        super()._build_handles(row)
        from ..world import forms as F
        row2 = self._extra_rows[0]
        at = row2.count() - 1                            # in front of the Edge row's stretch

        class _Row:                                      # the widgets go in, in order, before the stretch
            def addWidget(self, w, stretch=0):
                nonlocal at
                row2.insertWidget(at, w, stretch)
                at += 1
        row3 = _Row()
        row3.addWidget(widgets.role_label("When", "caption"))
        self.when_box = QComboBox()
        self.when_box.setAccessibleName("Story change condition kind")
        for key, word in WHEN_WORDS:
            self.when_box.addItem(word, key)
        self.when_box.setToolTip("When the cells switch to this ground: a story flag your fields set, the story "
                                 "reaching a ScenarioCounter, or any condition the engine can read. The engine "
                                 "decides once per world load.")
        row3.addWidget(self.when_box)
        self.flag_spin = QSpinBox()
        self.flag_spin.setRange(*F.FLAG_RANGE)
        self.flag_spin.setValue(F.FLAG_RANGE[0])
        self.flag_spin.setAccessibleName("Story flag")
        self.flag_spin.setToolTip(f"The story flag (gEventGlobal bit, {F.FLAG_RANGE[0]}-{F.FLAG_RANGE[1]}: clear of "
                                  "the game's own and the engine's). A field sets it ([[on_entry]], a cutscene); the "
                                  "~ menu's Flags tab sets it by hand.")
        row3.addWidget(self.flag_spin)
        self.scenario_spin = QSpinBox()
        self.scenario_spin.setRange(0, 65535)
        self.scenario_spin.setValue(DEFAULT_SCENARIO)
        self.scenario_spin.setAccessibleName("ScenarioCounter")
        self.scenario_spin.setToolTip("The ScenarioCounter the story must have reached (the main story counter; disc 4 "
                                      "starts at 11090).")
        row3.addWidget(self.scenario_spin)
        self.cond_edit = QLineEdit()
        self.cond_edit.setAccessibleName("Story change condition")
        self.cond_edit.setPlaceholderText("(GetEventGlobalByte(1089) & 1) != 0")
        self.cond_edit.setToolTip("Any NCalc condition, as in Environment.txt: GetEventGlobalByte(n), ScenarioCounter, "
                                  "WorldDisc, &&, ||. One line, its parentheses balanced.")
        row3.addWidget(self.cond_edit, 1)
        self.when_box.currentIndexChanged.connect(lambda _ix: self._when_changed())
        self.flag_spin.valueChanged.connect(lambda _v: self._when_changed())
        self.scenario_spin.valueChanged.connect(lambda _v: self._when_changed())
        self.cond_edit.textEdited.connect(lambda _t: self._when_changed())

    def when_kind(self) -> str:
        return self.when_box.currentData() or "flag"

    def when(self) -> str | None:
        """The condition the cells switch on, as the command spells it; None while a typed one cannot be read."""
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

    def load_row(self, row):
        """A placed story change opened again (rung C9): the reshape's handles, then its condition, seated in the
        kind it was written in."""
        from ..world import forms as F
        when = str(row.get("when") or "")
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
        super().load_row(row)

    # -- the shape and the laws --
    def handles(self):
        if self.center is None or self.when() is None:
            return None
        return super().handles()

    def _cmd(self, target, *, dry_run, report=None):
        when = self.when()
        if when is None:
            raise ValueError("the condition cannot be read")
        return self.FE.command(target, self.center, dry_run=dry_run, report=report, when=when, **self._kw())

    def _accept_calls(self, draft, report, report4):
        """ONE call: the verb's own disc-4 replay arms disc 4's cells and stamps disc 4's own ground (a form-2 edit is
        never copied across discs), in a draft too."""
        return [self._cmd(draft, dry_run=False, report=report)]

    def _preview_at(self, ol, rim):
        """The map-edge law, then the story law the static table settles: none of stock's 26 story cells under the
        disc (they switch with their places, on their own conditions)."""
        pv = super()._preview_at(ol, rim)
        if not pv["ok"]:
            return pv
        from ..world import forms as F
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
        from ..world import forms as F
        text, state = super()._pass_text(v, where)
        r = v.get("report") or {}
        arms = [f"({a},{b})" for a, b in r.get("arms") or []]
        once = F.describe_condition(r.get("when") or self.when())
        cells = arms[0] if len(arms) == 1 else ", ".join(arms[:-1]) + " and " + arms[-1] if arms else ""
        tail = (f" Block{'s' if len(arms) != 1 else ''} {cells} switch{'' if len(arms) != 1 else 'es'} to it once "
                f"{once}" if arms else f" Every block it reaches already switches once {once}")
        return text.replace(". Accept writes it to the draft.", "." + tail + ". Accept writes it, disc 4 too."), state

    def _accepted(self, v):
        r = v.get("report") or {}
        d4 = r.get("disc4")
        self._disc4 = None if d4 is None else bool(d4)   # the replay's outcome, inside the one call's verdict
        super()._accepted(v)

    # -- the game --
    def _sync_buttons(self):
        super()._sync_buttons()
        if not hasattr(self, "show_after_btn"):
            return
        shown = self.show_btn.isVisible()
        flag = self.flag()
        both = shown and flag is not None
        self.show_before_btn.setVisible(both)
        self.show_after_btn.setVisible(both)
        self.show_btn.setVisible(shown and not both)
        if flag is not None:
            self.show_before_btn.setToolTip(f"Clear story flag {flag} in the running game, make it re-read the world "
                                            "map and put the party at the change: the ground before it. Memory "
                                            "only: the flag is saved only if you save.")
            self.show_after_btn.setToolTip(f"Set story flag {flag} in the running game, make it re-read the world "
                                           "map and put the party at the change: the ground after it. Memory only: "
                                           "the flag is saved only if you save.")

    def _show_story(self, on: bool):
        t, flag = self._show_target(), self.flag()
        if t is None or flag is None or self._on_reload is None:
            return
        from ..world.frames import wrap_world_xz
        self._on_reload(*(float(c) for c in wrap_world_xz(*t)), flag=(int(flag), bool(on)))

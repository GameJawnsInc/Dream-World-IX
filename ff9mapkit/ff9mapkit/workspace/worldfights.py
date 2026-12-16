"""The World tab's fights tool: the random battles on land you made, and how often (rung C40, engine patch s176).

The carry cards' frame (:class:`worldforest.CarryTool`) with ``world-fights``' parts. Click your land: the ghost is
the land under the click, every 32-unit cell of the folder's ground joined to it. Pick its fights -- a region's own
(the game's fights on the land's own ground: grass, desert, snow...) or one battle of your choosing -- and how often.
Check runs ``world-fights --dry-run`` and shows its plan in words.

THIS CARD DOES NOT WRITE A DRAFT (``world.fightsedit``): the fights are a line of the folder's Encounters.txt, which
the game reads from the folders it loads at every world load. **Set the fights** writes the folder itself, after a
confirmation that says so, and **Take them out** -- offered when the land already has fights -- removes that line.
No relaunch: the next world entry (or Show in game) picks it up. The land is read from the folder as the game has
it, so land still in the draft gets its fights once it is promoted.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QComboBox, QPushButton

from . import widgets
from .worldforest import GATE_WORDS, CarryTool, kit_cwd

FIGHTS_GATES = {**GATE_WORDS, "fights": "the fights' laws", "error": "the fights"}


class FightsTool(CarryTool):
    """The fights card."""

    TITLE, NOUN, PART, VERB = "Fights", "fights", "folder's land and the game's fights", "world-fights"
    GATES = FIGHTS_GATES
    CHECK_TIME = "a few seconds"

    def __init__(self, pal, panel, *, game_fn, source_fn, outline_fn=None, **kw):
        self._land = None                                # the land under the click (fights.land), or None
        self._land_why = None                            # why there is none there
        self._land_for = None                            # the cell it was found from
        super().__init__(pal, panel, game_fn=game_fn, source_fn=source_fn,
                         outline_fn=outline_fn or (lambda _key: self.FE.facts(source_fn(), game_fn(),
                                                                              disc=self.disc())), **kw)
        self.accept_btn.setText("Set the fights")
        self.accept_btn.setToolTip("Write these fights into the folder itself (its Encounters.txt, world-fights): the "
                                   "game reads them at every world load. It asks first; Take them out removes them.")
        self.remove_btn = QPushButton("Take them out")
        self.remove_btn.setProperty("role", "quiet")
        self.remove_btn.setToolTip("Take this land's fights back out of the folder (world-fights --remove): it is the "
                                   "safe road again, as minted land is.")
        self.remove_btn.clicked.connect(self._remove)
        self.accept_row.insertWidget(1, self.remove_btn)
        self._say("Click land you made: its fights are set for the whole landmass.", "")
        self._sync_buttons()

    def _edit_module(self):
        from ..world import fightsedit
        return fightsedit

    def _build_handles(self, row):
        self.fight_box = QComboBox()
        self.fight_box.setMinimumContentsLength(30)
        self.fight_box.setAccessibleName("Fights on this land")
        self.fight_box.setToolTip("Which battles start on this land (world-fights): Like a region = the game's own "
                                  "fights there on this land's kind of ground (its Friendly Monster left to its "
                                  "sidequest); Only = one battle of your choosing, wherever the game fights it. Needs "
                                  "the Dream World IX engine (patch s176).")
        self.fight_box.currentIndexChanged.connect(lambda _ix: self._handles_changed())
        row.addWidget(self.fight_box, 4)                 # (the row's own stretch is 1: the list takes most of it)
        self.rate_box = QComboBox()
        for label, rate in self.FE.RATE_CHOICES:
            self.rate_box.addItem(label, rate)
        self.rate_box.setAccessibleName("How often")
        self.rate_box.setToolTip("How often a battle starts as the party walks this land (world-fights --rate): as "
                                 "often as the game's own plains, half as often, half again or twice as often.")
        self.rate_box.currentIndexChanged.connect(lambda _ix: self._handles_changed())
        row.addWidget(self.rate_box)

    def donor(self):
        return self.FE.DONOR

    def open_tool(self):
        """Each open reads the folder's land and fights again: a promote, another card or a CLI run since may have
        moved either."""
        self._outlines.pop(self.donor(), None)
        self._land = self._land_for = None
        super().open_tool()

    def world_changed(self):
        self._outlines.pop(self.donor(), None)
        self._land = self._land_for = None
        super().world_changed()

    # -- the land under the click --
    def _facts(self) -> dict:
        return self._outlines.get(self.donor()) or {}

    def _find_land(self):
        """The land under the click, found once per cell from the read ground; the Fights list follows it."""
        facts = self._facts()
        if self.center is None or not facts:
            return
        from ..world import fights as F
        cell = F.cell_of(*self.center)
        if cell == self._land_for:
            return
        self._land_for = cell
        self._land, self._land_why = self.FE.land_at(facts, self.center)
        self._fill_fights()

    def _fill_fights(self):
        """The list for this land: each region's fights on its ground, then each battle on its own. A choice still
        offered stays picked; on land that already has fights, what it has is picked."""
        facts = self._facts()
        box = self.fight_box
        keep = box.currentData()
        held = self.FE.here(facts, self.center) if self.center is not None else None
        said = self.FE.value_for(facts, self._land, held[1] if held else None)
        items = self.FE.options(facts, self._land) if self._land else []
        box.blockSignals(True)
        box.clear()
        for label, value in items:
            box.addItem(label, value)
        want = said or keep
        ix = box.findData(want) if want else -1
        box.setCurrentIndex(ix if ix >= 0 else (0 if items else -1))
        if held:
            r = self.rate_box.findData(next((k for k, v in self._rates().items() if v == held[1]["rate"]), None))
            if r >= 0:
                self.rate_box.blockSignals(True)
                self.rate_box.setCurrentIndex(r)
                self.rate_box.blockSignals(False)
        box.blockSignals(False)
        box.setEnabled(bool(items))

    @staticmethod
    def _rates():
        from ..world.fights import RATES
        return dict(RATES)

    def _outline_loaded(self, _donor, _facts):
        self._land_for = None
        self._find_land()

    def _here(self):
        facts = self._facts()
        return self.FE.here(facts, self.center) if (self.center is not None and facts) else None

    def _folder(self) -> str:
        return self.FE.folder_arg(self.source(), self._game_fn())

    # -- the folders: no draft --
    def target(self) -> Path:
        return self.source()

    def _refresh_draft_label(self):
        self.draft_lbl.setText(f"Written into {self.source().name} itself, not a draft: one line of its "
                               "Encounters.txt. The game reads it at every world load: no relaunch.")
        self._sync_buttons()

    def _sync_buttons(self):
        super()._sync_buttons()
        for b in (self.discard_btn, self.promote_btn, self.revert_btn):
            b.setVisible(False)                          # the draft's buttons: this card has no draft
        self.show_btn.setVisible(self._on_reload is not None and self._show_target() is not None
                                 and self._editing is None)
        if hasattr(self, "remove_btn"):
            here = self._here()
            self.remove_btn.setVisible(here is not None)
            self.remove_btn.setEnabled(self._job is None)

    def handles(self):
        if self.center is None or self._land is None or not self.fight_box.currentData():
            return None
        return tuple(self._cmd("-", dry_run=False))

    # -- the shape and the laws --
    def _cmd(self, target, *, dry_run, report=None):
        return self.FE.command(target, self.center, fight=self.fight_box.currentData() or "",
                               rate=self.rate_box.currentData() or "normal", dry_run=dry_run, report=report,
                               disc=self.disc())

    def _shape(self, _facts, ground_y):
        self._find_land()
        if self._land is not None:
            return self.FE.ghost(self._land["cells"], ground_y)
        from ..world import fights as F
        return self.FE.ghost([F.cell_of(*self.center)], ground_y)

    def _preview_at(self, facts, _rim):
        if self._land is None:
            why = self._land_why or "no land here"
            if self._draft_has_edits():
                why += ". Land still in the draft gets its fights once it is promoted"
            return {"ok": False, "where": [], "why": why}
        if not self.fight_box.currentData():
            return {"ok": False, "where": [], "why": "pick its fights", "wait": True}
        return {"ok": True, "where": [], "why": ""}

    def _draft_has_edits(self) -> bool:
        from ..world import draft as D
        d = self.draft()
        try:
            return d is not None and bool(D.edited_blocks(d))
        except Exception:                                # noqa: BLE001 -- words only
            return False

    # -- the jobs: against the folder itself --
    def _start(self, kind):
        self._run_live(kind)

    def _run_live(self, kind, argv=None):
        key = self.handles() if kind != "remove" else ("remove", self.center)
        if key is None:
            self._job = None
            return
        report = self._scratch("ff9_fights_") / "verdict.json"
        if argv is None:
            argv = self._cmd(self._folder(), dry_run=kind == "check", report=report)
        else:
            argv = argv + ["--report-json", str(report)]
        self._job = (kind, key)
        self._say({"check": f"Checking the plan ({self.CHECK_TIME})…",
                   "accept": f"Setting the fights in {self.source().name}…",
                   "remove": f"Taking the fights out of {self.source().name}…"}[kind], "")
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
            self._say(f"Not {'set' if kind == 'accept' else 'taken out'}: {msg}", "error")
            self._sync_buttons()
            return
        src = self.source().name
        pt = self.center
        self.center = self._ghost = self._verdict = None
        self._last_center = pt
        self.panel.set_overlays([])
        self.panel.set_ghost(None)
        self._outlines = {}                              # the folder's sets changed: read them again
        self._land = self._land_for = None
        self._load_outline(self.donor())
        if kind == "accept":
            plan = v.get("plan") or {}
            self._say(f"Set the fights on {len((v.get('land') or {}).get('cells') or [])} cells in {src}. In the "
                      f"game, {self._pick_up()}: no relaunch. Click the land again to change them or take them out.",
                      "ok")
            self.verdict_lbl.setToolTip("\n".join(plan.get("words") or []))
        else:
            self._say(f"Took the fights out of {src}: the land is the safe road again. In the game, "
                      f"{self._pick_up()}.", "ok")
        self._sync_buttons()

    def _pick_up(self) -> str:
        if self._on_reload is not None:
            return "Show in game picks it up (or enter the world again)"
        return "enter the world map again to pick it up"

    def _accept(self):
        v = self._current_verdict()
        if v is None or not v["ok"]:
            return
        src = self.source().name
        q = (f"This writes {src} in the game folder, not a draft: one line of its "
             "StreamingAssets/Data/World/Encounters.txt, which the game reads at every world load. Take them out "
             f"removes it again. In the game, {self._pick_up()}.")
        if not self._ask("Set the fights?", q):
            return
        self._run_live("accept")

    def _remove(self):
        here = self._here()
        if here is None or self._job is not None:
            return
        if not self._ask("Take the fights out?",
                         f"Take this land's fights (set '{here[0]}') back out of {self.source().name}'s "
                         f"Encounters.txt. The land is the safe road again. In the game, {self._pick_up()}."):
            return
        self._run_live("remove", self.FE.remove_command(self._folder(), self.center, disc=self.disc()))

    def _copy_command(self):
        if self.handles() is None:
            return
        import subprocess
        argv = ["ff9mapkit"] + self._cmd(self._folder(), dry_run=False)
        QGuiApplication.clipboard().setText(subprocess.list2cmdline(argv))

    # -- the words --
    def _pass_text(self, v, where):
        """The plan in one line (the verb's full words are the banner's tooltip)."""
        plan = v.get("plan") or {}
        words = plan.get("words") or []
        self.verdict_lbl.setToolTip("\n".join(words))
        land = (v.get("land") or {})
        cells = len(land.get("cells") or [])
        fights = words[1][len("fights "):] if len(words) > 1 and words[1].startswith("fights ") else "its fights"
        fights = re.sub(r" \(area \d+, zone \d+, topograph \d+\)", "", fights)   # (the tooltip keeps them)
        often = words[-1][len("how often: "):] if words and words[-1].startswith("how often: ") else ""
        text = f"Ready: {cells} cells get fights {fights}"
        if plan.get("friendly"):
            text += " (the region's Friendly Monster left to its sidequest)"
        text += f"; {often}." if often else "."
        held = self._here()
        if held:
            text += f" It replaces the fights this land has (set '{held[0]}')."
        return text, "ok"

    def _preview_text(self, pv):
        if pv.get("wait"):
            return f"On this land: {pv['why']}.", ""
        return f"Not here: {pv['why']}.", "warn"


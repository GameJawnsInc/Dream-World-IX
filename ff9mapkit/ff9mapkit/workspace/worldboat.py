"""The World tab's boat tool: a boat of your own on the world map (rung C44's ``world-boat``, as a card).

The carry cards' frame (:class:`worldforest.CarryTool`) with ``world-boat``'s parts. Click the water where it waits;
give it a name for its nameplate and, if it should come later in the story, the story flag it waits on. Its hull is
the Narciss or a world model minted from it (rung C45: ``model-mint``, reshaped in Blender, ``model-import --id``): the
list is the folder stack's (``boat.hulls``), and a minted hull it cannot wear stands greyed with the reason. The ghost is
the boat's spot and the square the party boards it from. Check runs ``world-boat --dry-run``: the water must float a
boat and have ground within reach to put the party ashore, and the plan names the world states it sails in.

THIS CARD DOES NOT WRITE A DRAFT (``world.boatedit``): a boat is world scripts and a line of the name table, which the
game reads whole from one folder. **Place it** writes the folder itself, after a confirmation that says so, and
**Remove the boat** takes back exactly what was written. A folder holds ONE boat (the engine steers one ship), so
when it already has one the card shows it and Place MOVES it: a save's parked place belongs to the old spot, and the
boat starts from the new one. The game shows it after a relaunch (the name table is read at launch).
"""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QGuiApplication
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QLineEdit, QPushButton

from . import widgets
from .worldforest import GATE_WORDS, MARK_H, CarryTool, _rgb, kit_cwd

BOAT_GATES = {**GATE_WORDS, "boat": "the boat's laws", "error": "the boat"}
DEFAULT_NAME = "Boat"                                  # world-boat --name's own default


class BoatTool(CarryTool):
    """The boat card."""

    TITLE, NOUN, PART, VERB = "Boat", "boat", "folder's boat", "world-boat"
    GATES = BOAT_GATES
    CHECK_TIME = "a few seconds"

    def __init__(self, pal, panel, *, game_fn, source_fn, outline_fn=None, soup_fn=None, **kw):
        self._seeded = False                             # the name and flag said back from the folder's boat, once
        self._told = False                               # a Place's or a Remove's result stands in the banner
        from ..world import boatedit as _FE
        super().__init__(pal, panel, game_fn=game_fn, source_fn=source_fn,
                         outline_fn=outline_fn or (lambda _key: self.FE.facts(source_fn(), game_fn())),
                         soup_fn=soup_fn or (lambda _folder: _FE.empty_soup()), **kw)
        self.accept_btn.setText("Place it")
        self.accept_btn.setToolTip("Write this boat into the folder itself: the world's scripts and the name table "
                                   "(world-boat). It asks first; Remove the boat takes it back out.")
        self.remove_btn = QPushButton("Remove the boat")
        self.remove_btn.setProperty("role", "quiet")
        self.remove_btn.setToolTip("Take the folder's boat back out of every world script it was written into "
                                   "(world-boat --remove): each script is put back byte for byte.")
        self.remove_btn.clicked.connect(self._remove)
        self.accept_row.insertWidget(1, self.remove_btn)
        self._say("Click the water where the boat waits.", "")
        self._sync_buttons()

    def _edit_module(self):
        from ..world import boatedit
        return boatedit

    def _build_handles(self, row):
        row.addWidget(widgets.role_label("Name", "caption"))
        self.name_edit = QLineEdit(DEFAULT_NAME)
        self.name_edit.setMaxLength(40)
        self.name_edit.setAccessibleName("Boat name")
        self.name_edit.setToolTip("The boat's name on its nameplate, shown as the party walks up to it (world-boat "
                                  "--name). It reads \"?\" until the party first boards, as a stock place's does.")
        self.name_edit.setMinimumWidth(self.name_edit.fontMetrics().horizontalAdvance("M" * 12))   # (text units)
        self.name_edit.textChanged.connect(lambda _t: self._handles_changed())
        row.addWidget(self.name_edit, 2)
        row.addWidget(widgets.role_label("Only after flag", "caption"))
        self.when_edit = QLineEdit()
        self.when_edit.setPlaceholderText("always there")
        self.when_edit.setMaxLength(6)
        self.when_edit.setAccessibleName("Story flag the boat waits on")
        self.when_edit.setToolTip("A story flag (a number): the boat is there only once it is set, so it can come "
                                  "later in the story (world-boat --when). Empty: there from the start.")
        self.when_edit.setMinimumWidth(self.when_edit.fontMetrics().horizontalAdvance("0" * 9))   # (_fit_widths)
        self.when_edit.textChanged.connect(lambda _t: self._handles_changed())
        row.addWidget(self.when_edit, 1)
        row.addWidget(widgets.role_label("Hull", "caption"))
        self.hull_box = QComboBox()
        self.hull_box.setAccessibleName("Boat hull")
        self.hull_box.setToolTip("The model the boat wears (world-boat --model): the Blue Narciss, or a world model "
                                 "minted from it (model-mint GEO_SUB_W0_008, reshaped in Blender, model-import --id) "
                                 "in a folder the game loads. A new hull shows after a relaunch.")
        self.hull_box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self._fill_hulls([{"id": self._narciss(), "name": "", "folder": None, "why": None}], self._narciss())
        self.hull_box.currentIndexChanged.connect(lambda _i: self._handles_changed())
        row.addWidget(self.hull_box, 1)

    @staticmethod
    def _narciss() -> int:
        from ..world import boat as B
        return B.HULL

    def _fill_hulls(self, hulls, want):
        """The list from ``boat.hulls``: one the boat cannot wear stays listed, greyed, its reason in the tooltip."""
        from ..world.boatedit import hull_label
        box = self.hull_box
        box.blockSignals(True)
        box.clear()
        for h in hulls:
            box.addItem(hull_label(h), int(h["id"]))
            i = box.count() - 1
            if h.get("why"):
                box.model().item(i).setEnabled(False)
                box.setItemData(i, f"Cannot wear it: {h['why']}.", Qt.ItemDataRole.ToolTipRole)
            elif h.get("folder"):
                box.setItemData(i, f"Minted in {h['folder']}.", Qt.ItemDataRole.ToolTipRole)
        self._fit_widths()
        usable = [box.itemData(i) for i in range(box.count()) if box.model().item(i).isEnabled()]
        pick = want if want in usable else self._narciss()
        box.setCurrentIndex(max(0, box.findData(pick)))
        box.blockSignals(False)

    def _fit_widths(self):
        """Text-unit floors in the font the card is drawn in: the Hull list's longest entry and its arrow (the styled
        padding outgrew AdjustToContents' hint by a glyph), and the flag box's placeholder whole beside it. Measured
        again each time the folder is read: by then the card is in the window, whose sheet carries the text-size
        dial (at build the font is the default's, and at 150% the flag box read "always th...")."""
        fm = self.when_edit.fontMetrics()
        self.when_edit.setMinimumWidth(fm.horizontalAdvance(self.when_edit.placeholderText())
                                       + fm.horizontalAdvance("0000"))   # (the sheet's padding: "00" elided it)
        box = self.hull_box
        fb = box.fontMetrics()
        box.setMinimumWidth(max(fb.horizontalAdvance(box.itemText(i)) for i in range(box.count()))
                            + fb.horizontalAdvance("0" * 6))

    def model(self):
        """The hull picked: a model id (the Narciss before the folder is read)."""
        data = self.hull_box.currentData()
        return int(data) if data is not None else self._narciss()

    def donor(self):
        return self.FE.DONOR

    # -- the folder's boat --
    def open_tool(self):
        """Each open reads the folder's boat again: a CLI run, another session or a removal since may have moved it."""
        self._outlines.pop(self.donor(), None)
        self._seeded = self._told = False
        super().open_tool()

    def _handles_changed(self, *, at_once=False):
        self._told = False                               # a new spot or name: the last result is history
        super()._handles_changed(at_once=at_once)

    def _facts(self) -> dict:
        return self._outlines.get(self.donor()) or {}

    def boat(self):
        """The boat the folder holds (``boat.deployed``'s row), or None."""
        return self._facts().get("boat")

    def _outline_loaded(self, _donor, facts):
        """The folder's boat arrived: its name and flag fill the handles once per open (what was typed since stays),
        Place says Move, and with nothing clicked yet the card says where it waits."""
        b = (facts or {}).get("boat")
        if b and not self._seeded:
            for edit, text in ((self.name_edit, b.get("name") or DEFAULT_NAME),
                               (self.when_edit, "" if b.get("when") is None else str(b["when"]))):
                edit.blockSignals(True)
                edit.setText(text)
                edit.blockSignals(False)
        want = (b or {}).get("model", self._narciss()) if not self._seeded else self.model()
        self._fill_hulls((facts or {}).get("hulls") or [{"id": self._narciss(), "name": "", "folder": None,
                                                         "why": None}], want)
        self._seeded = True
        self.accept_btn.setText("Move it" if b else "Place it")
        if self.center is None and self._job is None:
            if self._told:                               # the folder read again after a write: its words stand
                self._mark_boat()
            elif b:
                self._say(f"{self.source().name}'s boat: {self._said(b)}. Click the water to move it, or Remove the "
                          "boat.", "")
                self._mark_boat()
            else:
                self._say("Click the water where the boat waits.", "")
        self._sync_buttons()

    def _said(self, b) -> str:
        gate = f", only after story flag {b['when']}" if b.get("when") is not None else ""
        hull = f", wearing model {b['model']}" if b.get("model", self._narciss()) != self._narciss() else ""
        return f"\"{b.get('name') or '?'}\" at x {b['at'][0]:g}, z {b['at'][1]:g}{gate}{hull}"

    def _boat_pin(self, y):
        from .worldview3d import pin_tris
        b = self.boat()
        if not b or self.FE.same_spot(self.center, b["at"]):
            return []
        return [(pin_tris((float(b["at"][0]), float(y), float(b["at"][1])), self.FE.BOAT_PIN_H, w_frac=0.25),
                 _rgb(self.pal["accent"]), 1.0, False)]

    def _mark_boat(self):
        """With nothing clicked, the boat the folder holds stands as a marker (the card's words say what it is)."""
        self.panel.set_overlays(self._boat_pin(self._pick_y))

    def _folder(self) -> str:
        return self.FE.folder_arg(self.source(), self._game_fn())

    # -- the folders: no draft --
    def target(self) -> Path:
        return self.source()

    def _refresh_draft_label(self):
        self.draft_lbl.setText(f"Written into {self.source().name} itself, not a draft: the world's scripts and the "
                               "name table. The game shows it after a relaunch.")
        self.draft_lbl.setToolTip("The water and the shore are judged as the game has the folder: land still in the "
                                  "draft is not land to put the party ashore on until it is promoted.")   # (a second
        # line at 150% squeezed the 3D view to a strip: gui_snap world:3d-boat)
        self._sync_buttons()

    def _sync_buttons(self):
        super()._sync_buttons()
        for b in (self.discard_btn, self.promote_btn, self.revert_btn, self.show_btn):
            b.setVisible(False)                          # no draft, and the name table waits for a relaunch
        if hasattr(self, "remove_btn"):
            self.remove_btn.setVisible(self.boat() is not None)
            self.remove_btn.setEnabled(self._job is None)

    def when(self):
        """The story flag typed, None when the box is empty, or False when it is not a number."""
        text = self.when_edit.text().strip()
        if not text:
            return None
        return int(text) if text.isdigit() else False

    def handles(self):
        if self.center is None or not self.name_edit.text().strip() or self.when() is False:
            return None
        return tuple(self._cmd("-", dry_run=False))

    # -- the shape and the laws --
    def _cmd(self, target, *, dry_run, report=None):
        when = self.when()
        hull, worn = self.model(), (self.boat() or {}).get("model", self._narciss())
        model = hull if hull != self._narciss() or worn != self._narciss() else None   # said only when it matters
        return self.FE.command(target, self.center, name=self.name_edit.text().strip() or DEFAULT_NAME,
                               when=when if when not in (None, False) else None, model=model, dry_run=dry_run,
                               report=report)

    def _shape(self, _facts, ground_y):
        return self.FE.ghost(self.fcenter(), ground_y)

    def _extra_overlays(self, ground_y):
        """The boat the folder holds, where it waits now (a click elsewhere moves it), and once a check passes, the
        ground the party is put ashore on."""
        out = self._boat_pin(ground_y)
        v = self._current_verdict()
        land = ((v or {}).get("water") or {}).get("1") if v and v.get("ok") else None
        if land and land.get("land_at"):
            from .worldview3d import pin_tris
            lx, lz = land["land_at"]
            out.append((pin_tris((float(lx), float(ground_y), float(lz)), MARK_H, w_frac=0.18),
                        _rgb(self.pal["success"]), 1.0, False))
        return out

    def _preview_at(self, _facts, _rim):
        if not self.name_edit.text().strip():
            return {"ok": False, "where": [], "why": "give it a name for its nameplate", "wait": True}
        if self.when() is False:
            return {"ok": False, "where": [], "why": "a story flag is a number (or leave it empty)", "wait": True}
        return {"ok": True, "where": [], "why": ""}

    # -- the jobs: against the folder itself --
    def _start(self, kind):
        self._run_live(kind)

    def _run_live(self, kind, argv=None):
        key = self.handles() if kind != "remove" else ("remove",)
        if key is None:
            self._job = None
            return
        report = self._scratch("ff9_boat_") / "verdict.json"
        if argv is None:
            argv = self._cmd(self._folder(), dry_run=kind == "check", report=report)
        else:
            argv = argv + ["--report-json", str(report)]
        self._job = (kind, key)
        self._say({"check": f"Checking the plan ({self.CHECK_TIME})…",
                   "accept": f"Writing the boat into {self.source().name}…",
                   "remove": f"Removing the boat from {self.source().name}…"}[kind], "")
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
            self._say(f"Not {'written' if kind == 'accept' else 'removed'}: {msg}", "error")
            self._sync_buttons()
            return
        src = self.source().name
        pt = self.center
        self.center = self._ghost = self._verdict = None
        self._last_center = pt
        self.panel.set_overlays([])
        self.panel.set_ghost(None)
        self._outlines = {}                              # the folder's boat changed: read it again
        self._seeded = self._told = True                 # (the handles already say what was written)
        if kind == "accept":
            what = "Moved" if v.get("moved") else "Rewrote" if v.get("had") else "Placed"
            self._say(f"{what} \"{v.get('name')}\" in {src}, in world states "
                      f"{', '.join(str(s) for s in v.get('states') or [])}. Relaunch the game to see it (the world's "
                      "names are read at launch).", "ok")
        else:
            self._say(f"Removed the boat from {src}: every world script it was in is put back. Relaunch the game "
                      "to apply.", "ok")
        self._load_outline(self.donor())
        self._sync_buttons()

    def _accept(self):
        v = self._current_verdict()
        if v is None or not v["ok"]:
            return
        src = self.source().name
        b = self.boat()
        move = (f" It MOVES the boat it holds ({self._said(b)}): a save's parked place belongs to the old spot, so "
                "the boat starts from the new one.") if b else ""
        q = (f"This writes {src} in the game folder, not a draft: the world's scripts in every language and the "
             f"name table.{move} Remove the boat takes it back out. The game shows it after a relaunch.")
        if not self._ask("Move the boat?" if b else "Place the boat?", q):
            return
        self._run_live("accept")

    def _remove(self):
        b = self.boat()
        if b is None or self._job is not None:
            return
        if not self._ask("Remove the boat?",
                         f"Take {self._said(b)} back out of {self.source().name}: its object out of every world "
                         "script it was written into, its name out of the table. A save that was sailing it walks "
                         "on. The game follows after a relaunch."):
            return
        self._run_live("remove", self.FE.remove_command(self._folder()))

    def _copy_command(self):
        if self.handles() is None:
            return
        import subprocess
        argv = ["ff9mapkit"] + self._cmd(self._folder(), dry_run=False)
        QGuiApplication.clipboard().setText(subprocess.list2cmdline(argv))

    # -- the words --
    def _pass_text(self, v, where):
        """The plan in one line; the per-state detail is the banner's tooltip."""
        w1 = (v.get("water") or {}).get("1") or {}
        states = v.get("states") or []
        text = (f"Ready: \"{v.get('name')}\" floats here and puts the party ashore {w1.get('land', 0):g} units away; "
                f"Confirm boards it in {len(states)} world states")
        text += f", once story flag {v['when']} is set." if v.get("when") is not None else "."
        if v.get("model") not in (None, self._narciss()):
            text += f" It wears model {v['model']}" + (", a new hull." if v.get("rehulled") else ".")
        elif v.get("rehulled"):
            text += " It wears the Narciss again."
        if v.get("moved"):                                # (the same spot with a new hull is the same boat)
            text += " It moves the folder's boat here."
        skipped = v.get("skipped") or []
        tip = [f"nameplate case {v.get('case')}" + (" (the name it already had)" if v.get("reused") else ""),
               f"world states {', '.join(str(s) for s in states)}"]
        tip += [f"not in {s.get('state')}: {s.get('why')}" for s in skipped]
        self.verdict_lbl.setToolTip("\n".join(tip))
        from ..world import boat as B                    # every plan skips the states the game rules out (cutscenes,
        lost = [s for s in skipped if int(s.get("state", 0)) - 9000 in B.DISC4_STATES]   # its own boat): only disc
        if lost:                                         # 4's free roam is this spot's to lose
            text += (f" Not on disc 4 (world state {lost[0]['state']}): {lost[0].get('why')}.")
            return text, "warn"
        return text, "ok"

    def _preview_text(self, pv):
        if pv.get("wait"):
            return f"Here {self._where()}: {pv['why']}.", ""
        return f"Not here: {pv['why']}.", "warn"

    def _where(self):
        return f"at x {self.center[0]:g}, z {self.center[1]:g}"

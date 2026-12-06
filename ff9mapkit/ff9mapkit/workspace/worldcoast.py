"""The World tab's coast tool (overworld editor rung C5): morph a real coast in place, at a lawful window, by a click.

The carry cards' frame (:class:`worldforest.CarryTool`) with a coast morph's parts. A click picks the block under it
and the lawful window nearest the click (``world.coastedit.windows``: the block's beach and cliff runs with each verb's
probed depth ceiling -- ``world-morphs``' catalog, a few seconds per block, cached); the verb picker offers only the
verbs that window can take, and the depth stops at its ceiling. The window's run is the ghost.
``world-transplant --in-place --dry-run`` judges it, and Accept runs the morph into the draft on disc 1 and then on
disc 4 (the draft's own disc-4 step). A block a folder of the stack, or the draft, already overrides offers no
window: the windows are stock's.

Edit (rung C12) opens the card on a placed morph's row: its block, the window its span names (matched exactly), the
verb and the depth; pick another window or verb, or retune the depth, and Accept.

A MINTED ISLAND'S COAST (rung C38): a click on the coast of an island THIS draft's recipe minted -- on the game's own
world or a blank one -- shapes a stretch of it instead (``world.coastedit``'s second half). The card names the island
step, draws its coast with the stretch that moves, and offers two handles: how far along the coast (Width) and how far
out or in (Move: plus pushes the coast out to sea, minus pulls it in). A click by a stretch already shaped (its marker)
picks that one, to drag along the coast, retune or take out (Remove); anywhere else on the coast starts another, so
the island's edits stack. Check runs the island's own command with the new edit list (``world-island --coast-edit``,
a dry run) and says what the mint's gates say. Accept is an EDIT OF THE ISLAND STEP, never a second writer of its
blocks: the World tab's recipe bar lifts the island step and the steps after it (``edit_island_fn``, rung C9's
machinery), the card writes the island with its new edit list in the step's place, and the later steps go back on top
-- so Undo, Redo, Edit and Delete keep working. The bar's Edit of an island step whose coast is shaped opens this card
on it. The stock coast morphs never touch minted bytes.
"""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QDoubleSpinBox, QPushButton

from . import widgets
from .worldforest import GATE_WORDS, CarryTool, _rgb
from ..world.forestedit import disc4_words

COAST_GATES = {**GATE_WORDS, "frame": "the frame gate", "stitch": "the stitch gate", "entrance": "the entrance gate",
               "bounds": "the bounds gate", "census": "the placement census"}
#: a minted island's coast is judged by its own mint (world-island)
MINTED_GATES = {**GATE_WORDS, "mint": "the mint's gates", "sketch": "the sketch's laws",
                "coast-edit": "the coast edit's laws", "error": "the mint"}
VERB_WORDS = {"cliff-bump": "push the cliff out", "cliff-headland": "a headland", "cliff-bay": "a bay",
              "beach-bump": "move the beach", "beach-reshape": "reshape the beach", "beach-slide": "slide the beach"}
#: Copy command's tooltip on a stretch of an island this draft made, before the edit opens: its Accept is no one command
#: (the bare world-island against the draft refuses on the island's own blocks, and pushing it past that refusal would
#: write the island a second time, outside the recipe's history: review of C38's card)
COPY_WAITS = ("A stretch of an island this draft made is written as an edit of the island's step: the recipe bar "
              "takes the step and the ones after it out of the draft, world-island writes the island in its place, "
              "and the rest go back on top -- no one command to run by hand. The bar's Edit of the island's step "
              "opens this card on it, and Copy command there copies the world-island command its Accept runs.")
#: the card's opening line on a blank world: it shapes only the coast of an island the draft made (rung C38)
BLANK_OPEN = "On a blank world the card shapes the coast of an island this draft made: click on its coast."
RING_H = 0.5                    # the island's coast as a low band (world units) under the stretch's ghost
MARK_PIN_H = 5.0                # a shaped stretch's marker
GHOST_LIFT = 0.3                # the stretch's band stands this far above the land (a pulled-in band lies on it)
SHOW_INLAND = 4.0               # Show in game after a stretch: at least this far inside the coast as written (u)
SHOW_STEP = 0.5                 # ...walked toward the island's centre in steps this long


class CoastTool(CarryTool):
    """The coast card (rung C5; a minted island's coast, rung C38)."""

    TITLE, NOUN, PART, VERB = "Coast", "coast morph", "coast windows (a few seconds a block)", "world-transplant"
    GATES = COAST_GATES
    CHECK_TIME = "a few seconds"

    def __init__(self, pal, panel, *, game_fn, outline_fn=None, stack_fn=None, edit_island_fn=None, land_fn=None,
                 **kw):
        from ..world import coastedit as CE
        self._cell = None
        self._window = None
        self._edited_by = []
        self._stack_fn = stack_fn
        self._isl = None                                 # a minted island the card shapes (rung C38), or None
        self._pick = None                                # which of its placed edits the handles move, or None (new)
        self._remove = False                             # ...that edit taken out
        self._edit_island_fn = edit_island_fn            # (k, row, then) -> bool: the tab's step edit of the island
        self._land_fn = land_fn
        self._memo = {}                                  # minted reads, until the draft moves (keyed by the island:
        #                                                  another island's stretch k is not this one's, review of C38)
        self._handed = None                              # an Accept handed to the island's step edit, until it closes
        self._closed_written = False                     # ...and, once it closed, whether it wrote
        super().__init__(pal, panel, game_fn=game_fn,
                         outline_fn=outline_fn or (lambda cell: [] if cell == "-" else
                                                   CE.windows(game_fn(), _cell_of(cell))), **kw)
        if self.disc() != 1:                             # (the frame's opening line names the stock morph)
            self._say(BLANK_OPEN, "")

    def _edit_module(self):
        from ..world import coastedit
        return coastedit

    def _build_handles(self, row):
        self.window_lbl = widgets.role_label("Click a coast.", "caption")
        self.window_lbl.setAccessibleName("Coast window")
        row.addWidget(self.window_lbl)
        self.verb_box = QComboBox()
        self.verb_box.setAccessibleName("Coast morph")
        self.verb_box.setToolTip("What to do at this window: only the morphs whose gates pass here at some depth are "
                                 "listed (world-morphs probes each down its depth ladder).")
        self.verb_box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)   # "(to 2.5 u)" whole
        self.verb_box.currentIndexChanged.connect(lambda _ix: self._verb_changed())
        row.addWidget(self.verb_box)
        self.depth_lbl = widgets.role_label("Depth", "caption")
        row.addWidget(self.depth_lbl)
        self.depth = QDoubleSpinBox()
        self.depth.setDecimals(1)
        self.depth.setSingleStep(self.FE.DEPTH_STEP)
        self.depth.setSuffix(" u")
        self.depth.setAccessibleName("Coast morph depth")
        self.depth.setToolTip("How far the morph moves the coast (units). It stops at the deepest depth this "
                              "window's gates pass (for a beach: negative moves it landward).")
        self.depth.valueChanged.connect(lambda _v: self._handles_changed())
        row.addWidget(self.depth)
        # a minted island's stretch (rung C38): its handles in the same row, the stock ones hidden. Its words stay short
        # (a row of their own pushed the verdict past the window at 150%: clipped; long words here floored the window
        # at 1427px at 150%, the stock card's 1191)
        from ..world import sketch as SK
        self.width_lbl = widgets.role_label("Width", "caption")
        row.addWidget(self.width_lbl)
        self.width = QDoubleSpinBox()
        self.width.setDecimals(0)                        # whole units (the 4u steps; the digit kept the edit row
        self.width.setRange(*SK.EDIT_WIDTH)              # past a 1280 window at 150%)
        self.width.setSingleStep(self.FE.WIDTH_STEP)
        self.width.setSuffix(" u")
        self.width.setValue(self.FE.NEW_WIDTH)
        self.width.setAccessibleName("Stretch width")
        self.width.setToolTip(f"How much of the coast the stretch takes, along the shore (world-island --coast-edit "
                              f"WIDTH): {SK.EDIT_WIDTH[0]:g} to {SK.EDIT_WIDTH[1]:g} u. The coast moves most at the "
                              "point and eases to nothing at the stretch's ends.")
        self.width.valueChanged.connect(lambda _v: self._handles_changed())
        row.addWidget(self.width)
        self.move_lbl = widgets.role_label("Move", "caption")
        row.addWidget(self.move_lbl)
        self.move = QDoubleSpinBox()
        self.move.setDecimals(1)
        self.move.setRange(*SK.EDIT_DEPTH)
        self.move.setSingleStep(self.FE.MOVE_STEP)
        self.move.setSuffix(" u")
        self.move.setValue(self.FE.NEW_DEPTH)
        self.move.setAccessibleName("Stretch move")
        self.move.setToolTip(f"How far the stretch's coast moves at its point (world-island --coast-edit DEPTH): plus "
                             f"pushes it out to sea, up to {SK.EDIT_DEPTH[1]:g} u; minus pulls it in, up to "
                             f"{-SK.EDIT_DEPTH[0]:g} u.")
        self.move.valueChanged.connect(lambda _v: self._handles_changed())
        row.addWidget(self.move)
        self.way_lbl = widgets.role_label("", "caption")
        self.way_lbl.setAccessibleName("Stretch way")
        row.addWidget(self.way_lbl)
        self.remove_btn = QPushButton("Remove")
        self.remove_btn.setProperty("role", "quiet")
        self.remove_btn.setCheckable(True)
        self.remove_btn.setToolTip("Take this shaped stretch out of the island's coast: Check and Accept write the "
                                   "island without it (its coast there as it was).")
        self.remove_btn.toggled.connect(self._remove_toggled)
        row.addWidget(self.remove_btn)
        self._fill_verbs()
        self._set_mode(False)

    def donor(self):
        if self._isl is not None or self.disc() != 1:
            return "-"                                   # a minted coast, or a blank world, reads no stock windows
        return "{},{}".format(*self._cell) if self._cell is not None else "-"

    # -- the two modes --
    def _set_mode(self, minted):
        """The stock morph's handles, or a minted island's stretch's (rung C38): only one set shows. A blank world
        shows neither until a click names one of its islands, and its words are the island's (it has no stock coast:
        review of C38's card)."""
        blank = self.disc() != 1
        for w in (self.verb_box, self.depth_lbl, self.depth):
            w.setVisible(not minted and not blank)
        for w in (self.width_lbl, self.width, self.move_lbl, self.move, self.way_lbl):
            w.setVisible(bool(minted))
        self.remove_btn.setVisible(bool(minted) and self._pick is not None)
        words = minted or blank
        cls = type(self)
        self.NOUN = "coast edit" if words else cls.NOUN
        self.PART = "island's coast" if words else cls.PART
        self.GATES = MINTED_GATES if words else cls.GATES
        self.VERB = "world-island" if words else cls.VERB      # (the words name the command the jobs run)
        if hasattr(self, "accept_btn"):                  # (built after the handles)
            if self._editing is None:
                self.accept_btn.setToolTip(
                    "Write the island's step again with this stretch shaped (world-island --coast-edit, against the "
                    "draft), in the step's place, then put the steps after it back on top. A step whose ground the "
                    "stretch takes refuses, and the draft goes back exactly as it was." if words else
                    f"Write this {self.NOUN} into the draft ({self.VERB} without --dry-run, against the draft "
                    "folder). The install is not touched.")
                self.close_btn.setToolTip(f"Put the {self.NOUN} tool away (the draft keeps what you accepted).")
            lifted = self._isl is not None and self._isl.get("lifted")
            self.copy_btn.setToolTip(COPY_WAITS if words and not lifted else
                                     f"Copy the {self.VERB} command Accept runs, to run it by hand.")
            self._sync_buttons()
        self._say_way()

    def world_changed(self):
        """The World tab switched worlds: the stock click (its block, its window) and an island of the other world's
        draft go, and the handles and words are the new world's. A blank world never reads a stock window, so a disc-1
        click must not come back when the card opens there (review of C38's card)."""
        self._timer.stop()
        self._drop_check()
        self._cell = self._window = None
        self._edited_by = []
        self._isl, self._pick, self._remove = None, None, False
        self.center = self._ghost = None
        self._memo = {}
        self._fill_verbs()
        self._set_mode(False)
        super().world_changed()
        self._say(BLANK_OPEN if self.disc() != 1 else
                  f"Click the map where the {self.NOUN} goes. Drag its ghost to move it.", "")
        self._say_window()

    def _drop_check(self):
        """A running Check, now moot (the click left the island, or the island left the draft), is stopped."""
        if self._job is not None and self._job[0] == "check":
            self._runner.kill()
            self._job = None

    def _say_way(self):
        v = self.move.value()
        self.way_lbl.setText("push out" if v > 0 else "pull in" if v < 0 else "")

    def _leave_minted(self):
        if self._isl is not None:
            self._isl, self._pick, self._remove = None, None, False
            self._set_mode(False)

    def minted(self) -> bool:
        """Is the card shaping a minted island's coast (rung C38)?"""
        return self._isl is not None

    # -- the block, the window, the verb --
    def place(self, x, z, y=0.0):
        hit = self._minted_hit(x, z)
        if hit is not None:
            self._pick_y = float(y)
            self._enter(hit, x, z)
            return
        self._leave_minted()
        if self.disc() != 1:                             # a blank world has no stock coast (rung C38)
            self._cell = self._window = self.center = self._ghost = None
            self._timer.stop()
            self._drop_check()                           # (a Check of the island the click left is moot)
            self.panel.set_overlays([])
            self.panel.set_ghost(None)
            self.window_lbl.setText("Click an island's coast.")
            self._say("On a blank world the card shapes the coast of an island this draft made: click on its "
                      "coast.", "warn")
            self._sync_buttons()
            return
        from ..world import frames
        cell = frames.world_to_block(*frames.wrap_world_xz(x, z))
        self.center = (round(x, 2), round(z, 2))
        self._pick_y = float(y)
        if cell != self._cell:
            self._cell, self._window = cell, None
            self._edited_by = self._edited(cell)
        self._pick_window()
        self._handles_changed()

    def drag_to(self, x, z):
        if self._isl is None or self.center is None or self._remove:
            return                                       # a window is picked, not dragged
        self.center = self.FE.snap(self.FE.edit_base(self._isl["row"], self._pick), x, z)
        self._timer.stop()
        self._redraw()

    def drop_at(self, x, z):
        if self._isl is None:
            self.place(x, z)
            return
        self.drag_to(x, z)
        self._handles_changed(at_once=True)

    def _edited(self, cell):
        from ..world import coastedit as CE
        from pathlib import Path
        stack = self._stack_fn() if self._stack_fn else self._live_stack()
        folders = [self.target()] + [f for f in stack if Path(str(f)).name != self.source().name]
        return CE.edited(cell, folders, game=self._game_fn())

    def _live_stack(self):
        from ..world import river as R
        return [str(self._game_fn() / f) for f in R.stack_folders(self._game_fn())]

    def open_tool(self):
        """Who holds the card's block is read again: the folder may have changed while it was closed (a folder pick
        or a Rescan only closes the card), and place() re-reads only for a new block (review of C12)."""
        if self._cell is not None:
            self._edited_by = self._edited(self._cell)
        super().open_tool()

    def close_tool(self):
        super().close_tool()
        self._leave_minted()
        self._memo = {}

    def island_changed(self):
        """The draft moved under the card (an undo, an edit lifting steps out, an Accept): who holds the block it is
        on is read again (it was read once per block: an undone morph's block still read as edited). A minted island
        the card holds is found again in the draft's steps (an undo moves its index; gone, the card lets it go)."""
        self._memo = {}
        if self._cell is not None:
            self._edited_by = self._edited(self._cell)
        if self._isl is not None and not self._isl.get("lifted"):
            self._refind_island()
        super().island_changed()

    def _outline_loaded(self, donor, ol):
        if donor == self.donor():
            if self._pending_row is not None:
                self._try_seat()
                return
            if self._isl is None:
                self._pick_window()
            self._redraw()

    # -- a placed morph (rung C12), or an island step whose coast is shaped (rung C38) --
    def load_row(self, row):
        if row.get("table") == "island":
            self._load_island(row)
            return
        if row.get("verb") not in self.FE.VERBS:
            raise ValueError(f"its morph {row.get('verb')} is not one the card offers")
        if row.get("allow_entrances"):
            raise ValueError("its allow_entrances is not a handle of the card")
        self._leave_minted()
        self._pending_row = row
        self._try_seat()

    def _seat_row(self, row):
        cell = tuple(int(v) for v in row["cell"])
        verb, depth = row["verb"], float(row["depth"])
        (x0, z0), (x1, z1) = row["window"]
        self.center = (round((x0 + x1) / 2.0, 2), round((z0 + z1) / 2.0, 2))
        if cell != self._cell:
            self._cell, self._window = cell, None
        self._edited_by = self._edited(cell)             # the draft before the step, read now (not the card's last)
        ws = self._outlines.get(self.donor())
        if ws is None:                                   # the block's windows: a few seconds, once (cached)
            self._say_window()
            self._load_outline(self.donor())
            ws = self._outlines.get(self.donor())        # (read inline in the synchronous lane)
            if ws is None:
                return False
        want = self.FE.row_spec(row)
        w = next((w for w in ws if verb in self.FE.lawful(w) and self.FE.spec(w, verb, depth) == want), None)
        if w is None:
            raise ValueError(f"its window is not one of block ({cell[0]}, {cell[1]})'s lawful {verb} windows")
        rng = self.FE.lawful(w)[verb]
        lo, hi = min(rng), max(rng)
        if not lo - 1e-9 <= depth <= hi + 1e-9:
            raise ValueError(f"its depth {depth:g} is outside the window's lawful {lo:g} to {hi:g}")
        self.center = tuple(round(v, 2) for v in self.FE.anchor(w, verb))
        self._window = w
        self._fill_verbs()
        self.verb_box.setCurrentIndex(self.verb_box.findData(verb))
        self.depth.setValue(depth)
        self._say_window()
        self._handles_changed()
        return True

    def edit_row(self, row, *, label, on_accepted, on_cancel):
        super().edit_row(row, label=label, on_accepted=on_accepted, on_cancel=on_cancel)
        if self._isl is not None:
            self.title_lbl.setText("Edit coast")
            self.title_lbl.setToolTip(f"Editing the placed step {label}: shape its coast, then Accept the edit.")
            self.accept_btn.setToolTip("Write the island again with its coast shaped this way, in the step's place "
                                       "(world-island against the draft), then put the steps after it back on top.")
            self._sync_buttons()

    def _pick_window(self):
        ws = self._outlines.get(self.donor())
        w = self.FE.nearest(ws, *self.center, prefer=self._window) if ws is not None and self.center is not None \
            else None
        if w != self._window:                            # by value: a fresh read's equal window is the same one
            self._window = w
            self._fill_verbs()
        self._window = w                                 # (the read's own copy)
        self._say_window()

    def _fill_verbs(self):
        rng = self.FE.lawful(self._window) if self._window else {}
        keep = self.verb_box.currentData()
        self.verb_box.blockSignals(True)
        self.verb_box.clear()
        for verb in self.FE.VERBS:
            if verb in rng:
                lo, hi = rng[verb]
                self.verb_box.addItem(f"{verb} (to {hi:g} u)" if lo > 0 else f"{verb} ({lo:g} to {hi:g} u)", verb)
        ix = self.verb_box.findData(keep)
        self.verb_box.setCurrentIndex(ix if ix >= 0 else 0)
        self.verb_box.blockSignals(False)
        self._verb_changed(redraw=False)

    def _verb_changed(self, redraw=True):
        rng = self.FE.lawful(self._window).get(self.verb()) if self._window else None
        self.depth.blockSignals(True)
        if rng:
            lo, hi = min(rng), max(rng)
            self.depth.setRange(lo, hi)                  # the window's own ceiling is the handle's stop
            self.depth.setValue(hi if hi > 0 else lo)
        self.depth.setEnabled(bool(rng))
        self.depth.blockSignals(False)
        if redraw:
            self._handles_changed()

    def verb(self):
        return self.verb_box.currentData()

    def _say_window(self):
        if self._isl is not None:
            self.window_lbl.setText(self._island_words())
            on = self.center is not None and not self._isl.get("why") and not self._remove
            for w in (self.width, self.move):            # no stretch named (or it is coming out): nothing to set
                w.setEnabled(on)
            return
        w = self._window
        if self._cell is None:
            text = "Click a coast." if self.disc() == 1 else "Click an island's coast."
        elif self._edited_by:
            text = f"Block ({self._cell[0]}, {self._cell[1]}) is already edited in {', '.join(self._edited_by)}."
        elif w is None:
            text = (f"Reading block ({self._cell[0]}, {self._cell[1]})'s coast…" if self.donor() not in self._outlines
                    else f"No lawful window near the click in block ({self._cell[0]}, {self._cell[1]}).")
        else:
            text = f"A {w['kind']} run in block ({self._cell[0]}, {self._cell[1]}), {w['L']:.0f} u long"
        self.window_lbl.setText(text)

    # -- a minted island's coast (rung C38) --
    def _applied_steps(self) -> list:
        """The draft's applied steps (the recipe), read once until the draft moves."""
        if "steps" not in self._memo:
            from ..world import draft as D
            d = self.draft()
            if d is None:
                self._memo["steps"] = []
            else:
                h = D.history(d)
                self._memo["steps"] = h["steps"][:h["cursor"]]
        return self._memo["steps"]

    def _minted_hit(self, x, z):
        """The minted island a click names, or None. An open edit keeps to its own step: a morph's never turns minted
        (its Accept would write an island in the morph's place), and an island's names only that island."""
        if self._editing is not None and self._isl is None:
            return None
        if self._isl is not None and self._isl.get("lifted"):
            ring = self.FE.ring(self._isl["row"])
            d = self.FE.coast_distance(ring, x, z)
            return {**self._isl, "ring": ring, "d": d, "on_coast": d <= self.FE.MINTED_REACH}
        return self.FE.island_at(self._applied_steps(), x, z)

    def _enter(self, hit, x, z):
        """A click on a minted island: its coast names a new stretch there, or a placed one by its marker."""
        steps = self._applied_steps()
        k = hit.get("k")
        cells = hit.get("cells")
        if cells is None:
            cells = (steps[k].get("cells") or []) if k is not None and k < len(steps) else []
        was = self._isl
        same = was is not None and was.get("k") == k and was["row"] == hit["row"]
        self._isl = {"k": k, "row": hit["row"], "cells": [tuple(c) for c in cells], "why": hit.get("why"),
                     "lifted": bool(hit.get("lifted"))}
        self._cell = self._window = None
        self._verdict = None
        if hit.get("why") or not hit.get("on_coast"):
            self._pick, self._remove, self.center = None, False, None
            self._set_mode(True)
            self._show_island_only()
            return
        row = hit["row"]
        pick = self.FE.pick_edit(row, x, z)
        self._remove = False
        if pick is not None:
            e = self.FE._edits(row)[pick]
            self._pick, self.center = pick, (e[0], e[1])
            self._set_spins(e[2], e[3])
        else:
            if not same or self._pick is not None:       # (another stretch of the same island keeps its handles)
                self._set_spins(self.FE.NEW_WIDTH, self.FE.NEW_DEPTH)
            self._pick = None
            self.center = self.FE.snap(self.FE.edit_base(row), x, z)
        self.remove_btn.blockSignals(True)
        self.remove_btn.setChecked(False)
        self.remove_btn.blockSignals(False)
        self._set_mode(True)
        self._say_window()
        self._handles_changed()

    def _set_spins(self, width, move):
        for spin, v in ((self.width, width), (self.move, move)):
            spin.blockSignals(True)
            spin.setValue(float(v))
            spin.blockSignals(False)
        self._say_way()

    def _remove_toggled(self, on):
        self._remove = bool(on) and self._pick is not None
        self._handles_changed()

    def _handles_changed(self, *, at_once=False):
        if self._isl is not None:
            self._say_way()
            self._say_window()
        super()._handles_changed(at_once=at_once)

    def _island_words(self) -> str:
        i = self._isl                                    # (short: the row floors the window; the verdict says more)
        who = "" if i.get("lifted") or i.get("k") is None else f"Step {i['k'] + 1}: "
        if i.get("why") or self.center is None:
            text = "click its coast" if not i.get("why") else "not one to shape"
        elif self._pick is None:
            n = len(self.FE._edits(i["row"]))
            text = "new stretch" + (f" ({n} shaped)" if n else "")
        else:
            text = f"stretch {self._pick + 1} of {len(self.FE._edits(i['row']))}" + (", out" if self._remove else "")
        return (who + text) if who else text[:1].upper() + text[1:]

    def _show_island_only(self):
        """The island named, no stretch yet (the click was not on its coast, or the card cannot shape it): its coast
        drawn, and the card says what to do."""
        self._timer.stop()
        if self._job is not None and self._job[0] == "check":
            self._runner.kill()
            self._job = None
        self._ghost = self._preview = None
        self.panel.set_ghost(None)
        self.panel.set_overlays(self._extra_overlays(None))     # (a prefab's land draws nothing: no coast of ours)
        self._say_window()
        why = self._isl.get("why")
        if why:
            self._say(f"Not this island: {why}.", "warn")
        else:
            self._say("Click this island's coast, by its cliff, to shape a stretch of it: anywhere for a new stretch, "
                      "or by a marker to move, retune or remove a stretch already shaped.", "")
        self._sync_buttons()

    def _refind_island(self):
        """The draft moved: the island the card holds is found again among the applied steps (by its row), or let
        go."""
        i = self._isl
        steps = self._applied_steps()
        k = i.get("k")
        if k is not None and k < len(steps) and steps[k].get("row") == i["row"]:
            i["cells"] = [tuple(c) for c in steps[k].get("cells") or []]
            return
        for k2, s in enumerate(steps):
            if s.get("row") == i["row"]:
                i["k"], i["cells"] = k2, [tuple(c) for c in s.get("cells") or []]
                return
        self._timer.stop()
        self._drop_check()
        self._leave_minted()
        self.center = self._ghost = self._verdict = None
        self.panel.set_overlays([])
        self.panel.set_ghost(None)
        self._say_window()
        step = f"Island step {k + 1}" if k is not None else "The island"      # (its pass words named it: they go)
        where = "a coast" if self.disc() == 1 else "an island's coast"
        self._say(f"{step} is no longer in the draft (undone or taken out): click {where}.", "")
        self._sync_buttons()

    def _edit_plan(self) -> tuple:
        """``(edits, carried)``: the island's edit list the handles say -- its placed edits with the new stretch, a
        placed one moved or retuned, or one taken out, every stretch after a changed one kept at its place along the
        coast (``coastedit.carry_later``) -- and which later stretches moved with the coast under them."""
        row = self._isl["row"]
        if self.center is None:
            return self.FE._edits(row), []
        key = self._ikey("plan", self._pick, self._remove, tuple(self.center), self.width.value(), self.move.value())
        if key not in self._memo:
            if self._pick is not None and self._remove:
                eds = self.FE.edits_with(row, pick=self._pick, remove=True)
            else:
                e = (round(float(self.center[0]), 1), round(float(self.center[1]), 1), round(self.width.value(), 1),
                     round(self.move.value(), 1))
                eds = self.FE.edits_with(row, pick=self._pick, edit=e)
            self._memo[key] = self.FE.carry_later(row, self._pick, eds)
        return self._memo[key]

    def _edits_now(self) -> list:
        """The island's edit list the handles say (:meth:`_edit_plan`)."""
        return list(self._edit_plan()[0])

    def _ikey(self, kind, *rest) -> tuple:
        """A memo key that names the island (its step, whether it is lifted, its row): two islands' stretch k, or
        their same edit list, are not one read (review of C38's card: B's ghost was A's band, and B's Remove judged
        A's blocks)."""
        import json
        i = self._isl
        return (kind, i.get("k"), bool(i.get("lifted")), json.dumps(i["row"], sort_keys=True, default=str)) + rest

    def _change(self):
        key = self._ikey("change", tuple(self._edits_now()))
        if key not in self._memo:
            self._memo[key] = self.FE.change(self._isl["row"], self._edits_now())
        return self._memo[key]

    def _height(self) -> float:
        return float(self._isl["row"].get("height", 3.2))

    def _land(self):
        if "land" not in self._memo:
            if self._land_fn is not None:
                self._memo["land"] = set(self._land_fn())
            elif self.disc() != 1:
                self._memo["land"] = set()                # a blank world: no stock land (rung C31)
            else:
                from ..world import islandedit as IE
                self._memo["land"] = IE.stock_land(game=self._game_fn())
        return self._memo["land"]

    def _later_lifted(self) -> list:
        """While the island's step is lifted (an edit open), the steps after it that go back on top: the lifted steps
        that were applied. The edit lifts the undone ones too (the redo stack), but the bar puts back only
        ``lifted[1:applied]`` and the edit's close drops the rest (review of C38's card: an undone step refused a
        stretch and was said to go back on top)."""
        from ..world import draft as D
        d = self.draft()
        e = (D.history(d)["edit"] if d is not None else None) or {}
        return list((e.get("lifted") or [])[1:int(e.get("applied") or 0)])

    def _lifted_later(self) -> set:
        """While the island's step is lifted, the blocks the steps after it hold (:meth:`_later_lifted`): they go back
        on top, so a stretch must keep off them too (they are not in the draft to be seen)."""
        out = set()
        for s in self._later_lifted():
            out |= {(int(c[0]) % 24, int(c[1])) for c in s.get("cells") or ()}
        return out

    def _occupied(self, blocks) -> dict:
        """``{block: [holders]}`` for the blocks an edited coast reaches that are not the island's own: the draft (its
        other steps), a folder of the stack, or (an edit open) a lifted step after it."""
        from pathlib import Path
        from ..world import mesh as M
        own = self.FE.own_blocks(self._isl["row"], self._isl.get("cells") or ())
        cache = self._memo.setdefault("held", {})
        later = self._lifted_later() if self._isl.get("lifted") else set()
        folders = None
        out = {}
        for b in map(tuple, blocks):
            if b in own:
                continue
            if b not in cache:
                if folders is None:
                    stack = self._stack_fn() if self._stack_fn else self._live_stack()
                    folders = [self.target()] + [f for f in stack if Path(str(f)).name != self.source().name]
                discs = (1, 4) if self.disc() == 1 else (self.disc(),)
                cache[b] = sorted({Path(str(fo)).name for fo in folders for dd in discs
                                   if M.existing_overrides([b], str(fo), disc=dd, game=self._game_fn())})
            names = list(cache[b]) + (["a later step of this draft"] if b in later else [])
            if names:
                out[b] = names
        return out

    def _load_island(self, row):
        """Open on an island step (the bar's Edit of an island whose coast is shaped; the card's own Accept): the step
        is lifted out of the draft, so the island is the row's, and the handles hold its last stretch."""
        why = self.FE.carried(row)                       # (a stretch the handles cannot say too: the click's own
        if why:                                          # judge, so a Check never passes what this refuses)
            raise ValueError(why)
        eds = self.FE._edits(row)
        from ..world import draft as D
        d = self.draft()
        e = D.history(d)["edit"] if d is not None else None
        lifted = (e or {}).get("lifted") or []
        cells = [tuple(c) for c in lifted[0].get("cells") or []] if lifted and lifted[0].get("row") == row else []
        self._pending_row = None
        self._cell = self._window = None
        self._isl = {"k": None, "row": row, "cells": cells, "why": None, "lifted": True}
        self._remove = False
        if eds:
            self._pick = len(eds) - 1
            self.center = (eds[-1][0], eds[-1][1])
            self._set_spins(eds[-1][2], eds[-1][3])
        else:
            self._pick, self.center = None, None
        self.remove_btn.blockSignals(True)
        self.remove_btn.setChecked(False)
        self.remove_btn.blockSignals(False)
        self._set_mode(True)
        self._memo = {}
        if self.center is None:
            self._show_island_only()
        else:
            self._say_window()
            self._handles_changed()

    def _resume_edit(self, pending):
        """The recipe bar opened the island step's edit on this card -- the card's own Accept, a moment ago: the
        handles go back as they were, and the edit is written in the step's place."""
        if self._isl is None or not self._isl.get("lifted"):
            return
        self._pick, self._remove = pending["pick"], pending["remove"]
        self.center = pending["center"]
        self._set_spins(pending["width"], pending["move"])
        self.remove_btn.blockSignals(True)
        self.remove_btn.setChecked(bool(self._remove))
        self.remove_btn.blockSignals(False)
        self._set_mode(True)
        self._say_window()
        self._timer.stop()
        self._redraw()
        self._start("accept")

    def _accept(self):
        """Accept. A minted island's stretch is written as an EDIT OF THE ISLAND STEP: the tab's recipe bar lifts the
        step and the ones after it, the card (opened again on the step) writes the island with its new edit list in
        the step's place, and the bar puts the later steps back -- never a second writer of the island's blocks."""
        if self._isl is None or self._isl.get("lifted"):
            super()._accept()
            return
        v = self._current_verdict()
        if v is None or not v["ok"]:
            return
        if self._edit_island_fn is None:
            self._say("Not written: a stretch of a minted island's coast is written as an edit of the island's step, "
                      "which the World tab's recipe bar runs. Open this card from the World tab.", "error")
            return
        pending = {"pick": self._pick, "remove": self._remove, "center": self.center, "width": self.width.value(),
                   "move": self.move.value()}
        k, row = self._isl["k"], self._isl["row"]
        self._handed = {"k": k, "row": self.row()}       # what the edit is to write (its words when it closes)
        self._say(f"Writing it as an edit of island step {k + 1}: the step and the ones after it come out of the "
                  "draft, the island goes back with its coast shaped, then the rest on top…", "")
        if not self._edit_island_fn(k, row, lambda tool: tool._resume_edit(pending)):   # (True once the step was
            self._handed = None                                                       # lifted, even if the edit has
            if not self.editing() and not self.isHidden():                            # closed since: sync jobs)
                self._say("Not written: the recipe bar did not open the island's step (its line above says why).",
                          "error")

    def island_edit_closed(self) -> bool:
        """The island step's edit this card's Accept opened has closed -- written, refused by a step going back on
        top, or cancelled -- and the card is back (``WorldDoc._on_bar_hold``). Its line says which, from the draft's
        own recipe: the write's "Writing ..." stood on an idle card, and a sync lane said "Not written" after a write
        that landed (review of C38's card). True when it said so: the bar's closing note, next, is the card's to say
        too (:meth:`island_edit_note`)."""
        h, self._handed = self._handed, None
        if h is None or self.writing() or self.editing():
            return False
        from ..world import draft as D
        from ..world import recipe as RC
        d = self.draft()
        rows = D.recipe_rows(d) if d is not None else []
        k = int(h["k"])
        self._closed_written = k < len(rows) and RC.canon(rows[k]) == RC.canon(h["row"])
        if self._closed_written:
            self._say(f"In the draft: island step {k + 1} is written again with this coast. Click a coast to shape "
                      "another stretch.", "ok")
        else:
            self._say(f"Not written: island step {k + 1}'s edit closed without this coast. Click its coast to try "
                      "again.", "warn")
        self._sync_buttons()
        return True

    def island_edit_note(self, note, state) -> bool:
        """The recipe bar's closing note for that edit ("Edited step 1: ... The 1 step after it is back on top ...",
        or why not), said here whole, where the user is looking and on the card's full width (``WorldDoc._on_bar_note``:
        the bar keeps one short line). True when said."""
        if self.writing() or self.editing() or self._isl is not None:
            return False
        more = " Click a coast to shape another stretch." if self._closed_written else " Click its coast to try again."
        self._say(str(note).rstrip() + more, state if state else ("ok" if self._closed_written else "warn"))
        return True

    # -- the shape and the laws --
    def _spec(self):
        if self._window is None or not self.verb():
            return "0,0:0,0:0"
        return self.FE.spec(self._window, self.verb(), self.depth.value())

    def _cmd(self, target, *, dry_run, report=None):
        if self._isl is not None:
            # the Check of an island still in the draft judges it over its own blocks (--allow-overwrite; the cheap
            # laws keep every other block free); lifted (an edit open), the overwrite gate is the CLI's own again
            return self.FE.island_command(self._isl["row"], self._edits_now(), target, dry_run=dry_run, report=report,
                                          allow_overwrite=dry_run and not self._isl.get("lifted"))
        return self.FE.command(target, self._cell or (0, 0), self.verb() or "cliff-bump", self._spec(),
                               dry_run=dry_run, report=report)

    def blank_args(self) -> list:
        """A blank world's writes go into its namespace: only a minted island's coast is shaped there, by the island's
        own command (``--target-disc``, ``--all-sea-target``)."""
        if self.disc() == 1 or self._isl is None:
            return []
        return ["--target-disc", str(self.disc()), "--all-sea-target"]

    def _shape(self, ol, ground_y):
        import numpy as np
        if self._isl is not None:
            return self._minted_shape()
        if self._window is None or not self.verb():
            x, z = self.center
            ring = np.array([(x - 2, 1.0, z - 2), (x + 2, 1.0, z - 2), (x + 2, 1.0, z + 2), (x - 2, 1.0, z + 2)])
            return np.array([[ring[0], ring[1], ring[2]], [ring[0], ring[2], ring[3]]]), ring
        return self.FE.ghost(self._window, self.verb())

    def _minted_shape(self):
        """The stretch the edit moves: the band between the coast now and the coast after (the land it adds or
        takes), outlined; one band per run of coast that moves (a stretch moved along the coast: where it was and
        where it goes), the run by its point the ghost's hold."""
        import numpy as np
        h = self._height()
        ch = self._change()
        if ch["after"] is not None and not ch["runs"] and self._pick is not None:
            key = self._ikey("made", self._pick)         # a placed stretch, unchanged: the land it made, outlined
            if key not in self._memo:                    # (what its Remove would take back)
                row = self._isl["row"]
                base = self.FE.carry_later(row, self._pick, self.FE.edits_with(row, pick=self._pick, remove=True))[0]
                self._memo[key] = self.FE.change(row, self.FE._edits(row), base=base)
            ch = self._memo[key]
        if ch["after"] is None or not ch["runs"]:
            x, z = self.center
            ring = np.array([(x - 2, h, z - 2), (x + 2, h, z - 2), (x + 2, h, z + 2), (x - 2, h, z + 2)])
            return np.array([[ring[0], ring[1], ring[2]], [ring[0], ring[2], ring[3]]]), ring
        cx, cz = self.center
        near = int(np.argmin(np.hypot(ch["after"][:, 0] - self.FE._wrap_to(ch["after"], cx), ch["after"][:, 1] - cz)))
        main = next((r for r in ch["runs"] if near in r), max(ch["runs"], key=len))
        tris, rim = [], None
        for run in ch["runs"]:                           # (a hair above the land: a pulled-in band lies on it)
            t, r = self.FE.band(ch["before"], ch["after"], run, h + GHOST_LIFT)
            tris.append(t)
            if run is main:
                rim = r
        return np.concatenate(tris), rim

    def _extra_overlays(self, ground_y):
        """A minted island's coast as a low band, and a marker on each stretch already shaped (the picked one in the
        warning colour)."""
        if self._isl is None or self._isl.get("row", {}).get("table") != "island":
            return []
        from .worldview3d import pin_tris, ribbon_tris
        try:
            ring = self.FE.ring(self._isl["row"])
            pts = self.FE.placed_points(self._isl["row"])
        except ValueError:
            return []
        h = self._height()
        import numpy as np
        ring3 = np.c_[ring[:, 0], np.full(len(ring), h), ring[:, 1]]
        out = [(ribbon_tris(ring3, RING_H), _rgb(self.pal["accent"]), 0.55, False)]
        for k, (x, z) in enumerate(pts):
            colour = _rgb(self.pal["warn"] if k == self._pick else self.pal["accent"])
            out.append((pin_tris((x, h, z), MARK_PIN_H, w_frac=0.16), colour, 1.0, False))
        return out

    def _unchanged(self) -> bool:
        """The handles say the island's coast as it is (a placed stretch picked, not yet moved, retuned or taken
        out)."""
        return self._isl is not None and self._edits_now() == self.FE._edits(self._isl["row"])

    def _preview_at(self, ol, rim):
        if self._isl is not None:
            key = self._ikey("preview", tuple(self._edits_now()))
            if key not in self._memo:
                if self._isl.get("why"):
                    pv = {"ok": False, "why": self._isl["why"], "where": [], "blocks": []}
                elif self._unchanged() and not self._isl.get("lifted"):
                    # nothing to write: an Accept would lift the island and write it back the same, so no Check runs
                    # (drawn as a pending ghost, not a refusal; an open edit may Accept it unchanged, as any card's)
                    pv = {"ok": True, "why": "", "where": [], "blocks": [], "same": True}
                else:
                    pv = self.FE.preview(self._isl["row"], self._edits_now(), land=self._land(),
                                         occupied=self._occupied)
                self._memo[key] = {**pv, "minted": True}
            return self._memo[key]
        return self.FE.verdict(self._window, self.verb(), self.depth.value(), edited_by=self._edited_by)

    def _accept_calls(self, draft, report, report4):
        if self._isl is not None:                        # ONE call: a mint's disc-4 step is Promote's copy
            return [self._cmd(draft, dry_run=False, report=report)]
        return self.FE.commands(draft, self._cell, self.verb(), self._spec(), report=report, report4=report4)

    def _step_cells(self, verdict):
        if self._isl is not None:
            return self.FE.step_cells(self._isl["row"], self._edits_now())
        return [tuple(self._cell)]

    def _show_point(self, v):
        if self._isl is not None:                        # (the stretch's point on the old coast: a pull or a Remove
            return show_point(self._isl["row"], self._edits_now(), self.center)   # made it sea, review of C38)
        if self._window is None:
            return None
        (x0, z0), (x1, z1) = self.FE.span(self._window, self.verb())
        return ((x0 + x1) / 2, (z0 + z1) / 2)

    def job_time(self, kind) -> str:
        """A minted island's jobs are the island's own mint, with its edits (the island card's measured times)."""
        if self._isl is None:
            return super().job_time(kind)
        from ..world import islandedit as IE
        pv = self._preview if self._preview is not None and self._preview.get("ok") else {}
        took = IE.mint_time(len(pv.get("blocks") or ()), kind, edited=True)
        return "" if kind == "accept" and took == "a few seconds" else took

    def _accepted(self, v):
        if self._handed is not None and self._isl is not None and self._isl.get("lifted"):
            self._handed["row"] = self.row()             # the row THIS Accept wrote: a refused one may come first,
            #                                              and the handles retuned since (review of C38's card)
        super()._accepted(v)                             # (a minted island's stretch is always an edit: the card
        self._window = None                              # closes, and the bar puts the later steps back)
        self._edited_by = self._edited(self._cell) if self._cell is not None else []
        self._fill_verbs()
        self._say_window()

    # -- the words --
    def _explain(self):
        if self._isl is not None and self._job is None and self._current_verdict() is None \
                and self._preview is not None and self._preview.get("ok"):
            if self._preview.get("same"):
                self._say(f"Stretch {self._pick + 1} as it is: drag it along the coast, change its width or how far "
                          "it moves, or Remove; the island's gates then judge the change.", "")
                return
            self._say(f"The coast's laws pass for this stretch. Checking the island's gates when you let go "
                      f"({self.job_time('check')})…", "")
            return
        super()._explain()

    def _check(self):
        if self._isl is not None and self._preview is not None and self._preview.get("same"):
            return                                       # nothing changes: nothing to judge (or to write)
        super()._check()

    def _pass_text(self, v, where):
        if self._isl is not None:
            return self._minted_pass(v)
        n = sum(1 for g in v.get("gates") or [] if g.get("ok"))
        return (f"Passes every gate ({n}): {self.verb()} {self.depth.value():g} u — "
                f"{VERB_WORDS.get(self.verb(), '')} along {self._window['L']:.0f} u of "
                f"{self._window['kind']}. Accept writes it to the draft, {disc4_words(v)}.", "ok")

    def _minted_pass(self, v):
        ce = v.get("coast_edit") or {}
        recs = ce.get("edits") or []
        if self._remove:
            what = (f"stretch {self._pick + 1} taken out, the coast there as the island's own"
                    + (f" ({len(recs)} more stay{'s' if len(recs) == 1 else ''})" if recs else ""))
        else:
            k = self._pick if self._pick is not None else len(recs) - 1
            rec = recs[k] if 0 <= k < len(recs) else {}
            way = "out" if self.move.value() > 0 else "in"
            what = (f"{rec.get('points', '?')} coast points move {way}, {float(rec.get('most', 0.0)):g} u at most, over "
                    f"{self.width.value():g} u of shore")
        moved = [j + 1 for j in self._edit_plan()[1]]
        if moved:                                        # (a later stretch stood on this one's coast: it keeps its
            names = " and ".join(str(n) for n in moved)  # place round the coast, its point moved with the coast)
            what += (f"; stretch{'es' if len(moved) > 1 else ''} {names} after it keep{'' if len(moved) > 1 else 's'}"
                     f" {'their' if len(moved) > 1 else 'its'} place along the coast")
        gone = "".join(f" A meadow patch at {d['at'][0]:g}, {d['at'][1]:g} goes: the stretch takes its ground."
                       for d in ce.get("stamps_dropped") or [])
        took = self.job_time("accept")
        after = self._later_steps()
        later = (f"; the {after} step{'s' if after != 1 else ''} after it go{'' if after != 1 else 'es'} back on top"
                 if after else "")
        how = ("Accept the edit writes the island with it" if self._isl.get("lifted")
               else f"Accept writes island step {self._isl['k'] + 1} again with it")
        return (f"Passes the island's gates: {what}.{gone} {how}" + (f" ({took})" if took else "") + f"{later}.",
                "warn" if gone else "ok")

    def _say(self, text, state):
        """The card's line. On a minted island the laws' words number the stretch in the edit list the job ran
        ("coast edit 1"); the card numbers them as it shows them ("stretch 2 of 2"), and after a Remove the two differ
        (review of C38's card): said in the card's numbers."""
        if self._isl is not None and "coast edit " in text:
            import re

            def card(m):
                n = int(m.group(1))
                if self._remove and self._pick is not None and n > self._pick:
                    n += 1                               # (the list the job ran lacks the stretch taken out)
                return f"stretch {n}"
            text = re.sub(r"\bcoast edit (\d+)\b", card, text)
        super()._say(text, state)

    def _sync_buttons(self):
        super()._sync_buttons()
        if self._isl is not None and not self._isl.get("lifted"):
            self.copy_btn.setEnabled(False)              # (no one command: COPY_WAITS says why)

    def _copy_command(self):
        if self._isl is not None and not self._isl.get("lifted"):
            return                                       # (the button waits; the call site refuses too)
        super()._copy_command()

    def _later_steps(self) -> int:
        if self._isl.get("lifted"):
            return len(self._later_lifted())
        return max(0, len(self._applied_steps()) - 1 - int(self._isl["k"]))

    def _preview_text(self, pv):
        if pv.get("minted"):
            marks = " The marks show where." if pv.get("where") else ""
            if self._isl.get("why"):
                return f"Not this island: {pv['why']}.", "warn"
            if pv.get("edit"):
                return f"Not this stretch: {pv['why']}.{marks}", "warn"
            return (f"Not this stretch: {pv['why']}. A coast may reach only open ocean that no other edit holds.{marks}",
                    "warn")
        if pv["why"] == "no lawful coast window here":
            return ("Not a coast window: click near a real island's cliff base or beach waterline.", "warn")
        return f"Not here: {pv['why']}.", "warn"


def show_point(row, edits, at):
    """Where Show in game puts the party after a minted island is written with ``edits``: LAND on the island as
    written. The stretch's point ``at`` (on the coast as it was) is taken to the nearest point of the new coast, then
    walked toward the island's centre until it stands at least ``SHOW_INLAND`` inside that coast; failing that (a
    small or thin island), the centre itself, which the mint keeps on land (``sketch.CENTRE_CLEAR``). A pulled-in
    stretch's old point is sea, and so is a removed headland's (review of C38's card)."""
    import numpy as np
    from ..world import coastedit as CE
    from ..world import sketch as SK
    ring = CE.ring(row, edits)
    kw = CE.island_kw(row)
    c = kw["center"] if kw["center"] is not None else SK.centre([tuple(p) for p in CE.ring(row, [])])
    cx, cz = float(c[0]), float(c[1])
    if at is None:
        return (round(cx, 2), round(cz, 2))
    i = SK.nearest_vertex([tuple(p) for p in ring], CE._wrap_to(ring, at[0]), float(at[1]))
    px, pz = float(ring[i][0]), float(ring[i][1])
    n = max(1, int(np.ceil(np.hypot(cx - px, cz - pz) / SHOW_STEP)))
    for s in range(1, n):
        x, z = px + (cx - px) * s / n, pz + (cz - pz) * s / n
        if CE._inside(ring, x, z) and CE.coast_distance(ring, x, z) >= SHOW_INLAND:
            return (round(x, 2), round(z, 2))
    return (round(cx, 2), round(cz, 2))


def _cell_of(spec):
    a, b = str(spec).split(",")
    return (int(a), int(b))

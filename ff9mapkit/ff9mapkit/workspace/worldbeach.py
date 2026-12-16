"""The World tab's beach tool (overworld editor rung C42): add a beach to a real coast, by a click.

The carry cards' frame (:class:`worldforest.CarryTool`) with a new beach's parts. A click picks the block under it and
reads its beach sites (``world.beachedit.sites``: the block's shore cut into stretches, each spelled as the command and
judged by the command's own builder and gates -- seconds a block, cached); every stretch where a beach fits is marked,
and the site nearest the click is the ghost, centred on it. Length picks among the lengths a site offers there.
``world-transplant --in-place --virgin-mint ...:landable --dry-run`` judges it, and Accept runs the beach into the draft
on disc 1 and then on disc 4 (the draft's own disc-4 step).

The water before the new sand is made landable (topograph 53, as stock's beaches): a boat sails up and the party steps
off there. A coast whose prefab has no foam or shallow-water part gets them grafted (the Dream World IX engine, patch
s178); the card says so. A block a folder of the stack, or the draft, already overrides offers no site: the sites are
stock's.

Edit opens the card on a placed beach's row: its block, the site its specs name (matched exactly), its length; pick
another site or length, and Accept.
"""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox

from . import widgets
from .worldforest import GATE_WORDS, CarryTool, _rgb
from ..world.forestedit import disc4_words

BEACH_GATES = {**GATE_WORDS, "frame": "the frame gate", "stitch": "the stitch gate", "entrance": "the entrance gate",
               "bounds": "the bounds gate", "in-place": "the in-place morph"}
SITE_RIBBON_H = 0.35            # every stretch where a beach fits: a low ribbon (the held one is the ghost)
SITE_ALPHA = 0.55


class BeachTool(CarryTool):
    """The beach card (rung C42)."""

    TITLE, NOUN, PART, VERB = "Beach", "beach", "beach sites (seconds a block)", "world-transplant"
    GATES = BEACH_GATES
    CHECK_TIME = "a few seconds"

    def __init__(self, pal, panel, *, game_fn, outline_fn=None, stack_fn=None, **kw):
        from ..world import beachedit as BE
        self._cell = None
        self._site = None
        self._edited_by = []
        self._stack_fn = stack_fn
        super().__init__(pal, panel, game_fn=game_fn,
                         outline_fn=outline_fn or (lambda cell: [] if cell == "-" else
                                                   BE.sites(game_fn(), _cell_of(cell))), **kw)

    def _edit_module(self):
        from ..world import beachedit
        return beachedit

    def _build_handles(self, row):
        self.site_lbl = widgets.role_label("Click a coast.", "caption")
        self.site_lbl.setAccessibleName("Beach site")
        row.addWidget(self.site_lbl)
        self.length_lbl = widgets.role_label("Length", "caption")
        row.addWidget(self.length_lbl)
        self.length_box = QComboBox()
        self.length_box.setAccessibleName("Beach length")
        self.length_box.setToolTip("How long a stretch of coast the beach takes: only the lengths a beach fits at the "
                                   "click are offered (each one judged by the command's own builder and gates).")
        self.length_box.currentIndexChanged.connect(lambda _ix: self._length_changed())
        row.addWidget(self.length_box)

    def donor(self):
        if self.disc() != 1:
            return "-"                                   # a blank world has no stock coast
        return "{},{}".format(*self._cell) if self._cell is not None else "-"

    def length(self):
        return self.length_box.currentData()

    # -- the block, the site --
    def place(self, x, z, y=0.0):
        from ..world import frames
        cell = frames.world_to_block(*frames.wrap_world_xz(x, z))
        self.center = (round(x, 2), round(z, 2))
        self._pick_y = float(y)
        if cell != self._cell:
            self._cell, self._site = cell, None
            self._edited_by = self._edited(cell)
        self._pick_site(fill=True)
        self._handles_changed()

    def drag_to(self, x, z):
        pass                                             # a site is picked, not dragged

    def drop_at(self, x, z):
        self.place(x, z)

    def _edited(self, cell):
        from pathlib import Path
        from ..world import beachedit as BE
        stack = self._stack_fn() if self._stack_fn else self._live_stack()
        folders = [self.target()] + [f for f in stack if Path(str(f)).name != self.source().name]
        return BE.edited(cell, folders, game=self._game_fn())

    def _live_stack(self):
        from ..world import river as R
        return [str(self._game_fn() / f) for f in R.stack_folders(self._game_fn())]

    def open_tool(self):
        """Who holds the card's block is read again: the folder may have changed while it was closed."""
        if self._cell is not None:
            self._edited_by = self._edited(self._cell)
        super().open_tool()

    def island_changed(self):
        """The draft moved under the card (an undo, an edit, an Accept): who holds its block is read again."""
        if self._cell is not None:
            self._edited_by = self._edited(self._cell)
        super().island_changed()

    def world_changed(self):
        self._cell = self._site = None
        self._edited_by = []
        self.center = self._ghost = None
        self._fill_lengths([])
        super().world_changed()
        self._say_site()

    def _outline_loaded(self, donor, ol):
        if donor == self.donor():
            if self._pending_row is not None:
                self._try_seat()
                return
            self._pick_site(fill=True)
            self._redraw()

    def _sites(self):
        return self._outlines.get(self.donor())

    def _pick_site(self, *, fill=False):
        ss = self._sites()
        if ss is None or self.center is None or self._edited_by:
            self._site = None
            if fill:
                self._fill_lengths([])
            self._say_site()
            return
        if fill:
            self._fill_lengths(self.FE.lengths_at(ss, *self.center))
        self._site = self.FE.nearest(ss, *self.center, length=self.length(), prefer=self._site)
        self._say_site()

    def _fill_lengths(self, lengths):
        keep = self.length()
        self.length_box.blockSignals(True)
        self.length_box.clear()
        for L in lengths:
            self.length_box.addItem(f"{L:g} u", float(L))
        ix = self.length_box.findData(keep) if keep is not None else -1
        self.length_box.setCurrentIndex(ix if ix >= 0 else self.length_box.count() - 1)   # the longest, by default
        self.length_box.setEnabled(bool(lengths))
        self.length_box.blockSignals(False)

    def _length_changed(self):
        self._pick_site()
        self._handles_changed()

    def _say_site(self):
        c = self._cell
        if c is None:
            text = "Click a coast." if self.disc() == 1 else "A blank world has no stock coast."
        elif self._edited_by:
            text = f"Block ({c[0]}, {c[1]}) is already edited in {', '.join(self._edited_by)}."
        elif self._sites() is None:
            text = f"Reading block ({c[0]}, {c[1]})'s coast…"
        elif not self._sites():
            text = f"No beach fits block ({c[0]}, {c[1]})'s coast."
        elif self._site is None:
            text = f"No beach fits by the click in block ({c[0]}, {c[1]}): the marks show where one does."
        else:
            w = self.FE.words(self._site)
            text = w[:1].upper() + w[1:]
        self.site_lbl.setText(text)

    # -- a placed beach --
    def load_row(self, row):
        if not row.get("virgin_mint") or not row.get("cell"):
            raise ValueError("its row names no beach")
        self._pending_row = row
        self._try_seat()

    def _seat_row(self, row):
        cell = tuple(int(v) for v in row["cell"])
        if cell != self._cell:
            self._cell, self._site = cell, None
        self._edited_by = self._edited(cell)             # the draft before the step, read now
        ss = self._sites()
        if ss is None:                                   # the block's sites: seconds, once (cached)
            from ..world.recipe import beach_mid
            self.center = beach_mid(row)
            self._say_site()
            self._load_outline(self.donor())
            ss = self._sites()                           # (read inline in the synchronous lane)
            if ss is None:
                return False
        site = self.FE.row_site(ss, row)
        if site is None:
            raise ValueError(f"its beach is not one of block ({cell[0]}, {cell[1]})'s sites (the scan's specs "
                             "say another)")
        self.center = tuple(round(v, 2) for v in self.FE.anchor(site))
        self._fill_lengths(self.FE.lengths_at(ss, *self.center))
        self.length_box.blockSignals(True)
        self.length_box.setCurrentIndex(self.length_box.findData(float(site["L"])))
        self.length_box.blockSignals(False)
        self._site = site
        self._say_site()
        self._handles_changed()
        return True

    # -- the shape and the laws --
    def _cmd(self, target, *, dry_run, report=None):
        s = self._site
        if s is None:                                    # (no site: the preview refuses, so nothing runs this)
            return self.FE.command(target, self._cell or (0, 0), "0,0:0,0", dry_run=dry_run, report=report)
        return self.FE.site_command(target, s, dry_run=dry_run, report=report)

    def _shape(self, ol, ground_y):
        import numpy as np
        if self._site is None:
            x, z = self.center
            ring = np.array([(x - 2, 1.0, z - 2), (x + 2, 1.0, z - 2), (x + 2, 1.0, z + 2), (x - 2, 1.0, z + 2)])
            return np.array([[ring[0], ring[1], ring[2]], [ring[0], ring[2], ring[3]]]), ring
        return self.FE.ghost(self._site)

    def _extra_overlays(self, ground_y):
        ss = self._sites()
        if not ss or self._edited_by:
            return []
        from .worldview3d import ribbon_tris
        colour = _rgb(self.pal["accent"])
        return [(ribbon_tris(run, SITE_RIBBON_H), colour, SITE_ALPHA, False) for run in self.FE.runs(ss)]

    def _preview_at(self, ol, rim):
        return self.FE.verdict(self._site, edited_by=self._edited_by)

    def _accept_calls(self, draft, report, report4):
        return self.FE.commands(draft, self._site, report=report, report4=report4)

    def _step_cells(self, verdict):
        return [tuple(self._cell)]

    def _show_point(self, v):
        return self.FE.anchor(self._site) if self._site is not None else None

    def _accepted(self, v):
        super()._accepted(v)
        self._site = None
        self._edited_by = self._edited(self._cell) if self._cell is not None else []
        self._fill_lengths([])
        self._say_site()

    # -- the words --
    def _pass_text(self, v, where):
        s = self._site
        n = sum(1 for g in v.get("gates") or [] if g.get("ok"))
        graft = (" Its grafted foam and shallows draw on the Dream World IX engine only."
                 if (v.get("grafted") or s.get("grafted")) else "")
        return (f"Passes every gate ({n}): {self.FE.words(s)}; a boat can put in at the water before it.{graft} "
                f"Accept writes it to the draft, {disc4_words(v)}.", "ok")

    def _preview_text(self, pv):
        if pv["why"] == "no beach fits this stretch of coast":
            if self._sites():
                return ("No beach fits by the click: click by one of the marked stretches of coast.", "warn")
            return ("No beach fits this block's coast (its stretches are cliffs, snow, or too cramped): try another "
                    "coast.", "warn")
        return f"Not here: {pv['why']}.", "warn"


def _cell_of(spec):
    a, b = str(spec).split(",")
    return (int(a), int(b))

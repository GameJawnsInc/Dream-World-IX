"""The World tab's island tool (overworld editor rung C5): mint a new island on open ocean where you click.

The carry cards' frame (:class:`worldforest.CarryTool`) with a mint's parts. The ghost is the island's own coastline
(``world.islandedit.outline``: the mint's outline call, exact for its seed) filled at its height; drag it to move it.
The handles are the mint's own: radius, lobes (one perturbed circle, or two or three lobes with waists), height,
the ground family, and the shape seed ("New shape" rolls one). The preview runs the mint's first laws (open ocean
under every block it touches, and no folder of the stack or the draft already holding one); ``world-island
--dry-run`` judges the rest, and Accept mints it into the draft.

DRAW THE COAST (the shape picker's second entry): instead of a rolled blob, each click lays a CORNER of the island
you want -- a crescent, a bar, an L -- in order round its coast, and from the third on the ghost is the coast the
mint will build through them (``world.sketch.dress``: the corners rounded, then dressed in the blob mints' own
undulation and ripple; the seed picks the wobble). The sketch's own cheap laws show while you draw (a coast that
crosses itself, a neck too thin, a tip too sharp, the shape gate), then the open-ocean laws; ``world-island --sketch``
judges it exactly as it judges a blob. Dragging the ghost moves the whole sketch.
"""
from __future__ import annotations

import math
import random

import numpy as np
from PySide6.QtWidgets import QComboBox, QDoubleSpinBox, QHBoxLayout, QPushButton, QSpinBox

from . import widgets
from .worldforest import GATE_WORDS, WORLD_W, CarryTool, _rgb

ISLAND = "island"                         # the one "donor": the stock land the open-ocean law reads
ROLL_TRIES = 40                           # New shape tries this many seeds for one that passes the coast's laws
NOMINAL_CENTRE = (768.0, -640.0)          # where an unplaced shape's coast is judged (the laws barely move with it)
CORNER_STEP = 0.5                         # a drawn corner's grid (world units): short commands, exact rows
CORNER_PIN_H = 7.0                        # a corner marker's height


class IslandTool(CarryTool):
    """The island card (rung C5)."""

    TITLE, NOUN, PART, VERB = "Island", "island", "open ocean", "world-island"
    BLANK_ARGS = ("--target-disc", "{disc}", "--all-sea-target")    # a blank world: all of it open ocean (C31)
    GATES = {**GATE_WORDS, "mint": "the mint's gates", "sketch": "the sketch's laws", "error": "the mint"}

    def __init__(self, pal, panel, *, game_fn, outline_fn=None, stack_fn=None, **kw):
        from ..world import islandedit as IE
        self._stack_fn = stack_fn
        self._sketch = []                                # the drawn corners, world (x, z) on CORNER_STEP
        self._sketch_err = None                          # why the corners cannot be dressed, when they cannot
        self._fill = (None, [])                          # (shape key, ear triangles): the ghost's fill, per shape
        super().__init__(pal, panel, game_fn=game_fn,
                         outline_fn=outline_fn or (lambda _d: set() if self.disc() != 1      # (a blank world:
                                                   else IE.stock_land(game=game_fn())), **kw)    # no stock land)
        self._mode_changed()

    def _edit_module(self):
        from ..world import islandedit
        return islandedit

    def job_time(self, kind) -> str:
        """How long the mint takes, for the blocks the preview counted (C35): a drawn coast's mint grows with its land,
        and an Accept runs the same mint and writes every file (about one and a half times the check, C36) -- so the
        card says it for both. An Accept that takes only a few seconds says nothing, as before: it is quick. (Keyed on
        the Accept's own time: since C36 a coast can check in a few seconds and still take about 20 to accept.)"""
        pv = self._preview if self._preview is not None and self._preview.get("ok") else {}
        n = len(pv.get("blocks") or ())
        took = self.FE.mint_time(n, kind)
        return "" if kind == "accept" and took == "a few seconds" else took

    def _build_handles(self, row):
        IE = self.FE
        self.shape_box = QComboBox()
        self.shape_box.setAccessibleName("Island shape")
        self.shape_box.addItem("Rolled shape", "rolled")
        self.shape_box.addItem("Draw the coast", "drawn")
        self.shape_box.setToolTip("Rolled shape: a seeded island of a radius, one click places it. Draw the coast: "
                                  "each click lays a corner of the island you want, in order round its coast, and "
                                  "the mint builds the coast through them (world-island --sketch).")
        row.addWidget(self.shape_box)
        self.radius_lbl = widgets.role_label("Radius", "caption")
        row.addWidget(self.radius_lbl)
        self.radius = QDoubleSpinBox()
        self.radius.setRange(*IE.RADIUS_RANGE)
        self.radius.setSingleStep(2.0)
        self.radius.setDecimals(0)
        self.radius.setSuffix(" u")
        self.radius.setValue(IE.DEFAULTS["radius"])
        self.radius.setAccessibleName("Island radius")
        self.radius.setToolTip("The coastline's base radius (world-island --radius): 24 is about one block.")
        self.radius.valueChanged.connect(lambda _v: self._handles_changed())
        row.addWidget(self.radius)
        self.lobes_lbl = widgets.role_label("Lobes", "caption")
        row.addWidget(self.lobes_lbl)
        self.lobes = QSpinBox()
        self.lobes.setRange(*IE.LOBES_RANGE)
        self.lobes.setAccessibleName("Island lobes")
        self.lobes.setToolTip("1: one perturbed circle. 2-3: an asymmetric landmass with waists and corners "
                              "(world-island --lobes).")
        self.lobes.valueChanged.connect(lambda _v: self._handles_changed())
        row.addWidget(self.lobes)
        self.ground_box = QComboBox()
        self.ground_box.setAccessibleName("Island ground")
        self.ground_box.setToolTip("The island's ground family: only those whose cliff stock dresses as a sea cliff.")
        for g in IE.grounds():
            self.ground_box.addItem(g, g)
        self.ground_box.currentIndexChanged.connect(lambda _ix: self._handles_changed())
        row.addWidget(self.ground_box)
        row2 = QHBoxLayout()                             # the rest on a row of their own (the window's floor)
        row2.setSpacing(8)
        self._extra_rows = (row2,)
        row2.addWidget(widgets.role_label("Height", "caption"))
        self.height_spin = QDoubleSpinBox()
        self.height_spin.setRange(*IE.HEIGHT_RANGE)
        self.height_spin.setSingleStep(0.1)
        self.height_spin.setDecimals(1)
        self.height_spin.setSuffix(" u")
        self.height_spin.setValue(IE.DEFAULTS["height"])
        self.height_spin.setAccessibleName("Island height")
        self.height_spin.setToolTip("The interior's height (world-island --height; 3.2 is the stock coastal median).")
        self.height_spin.valueChanged.connect(lambda _v: self._handles_changed())
        row2.addWidget(self.height_spin)
        row2.addWidget(widgets.role_label("Shape", "caption"))
        self.seed = QSpinBox()
        self.seed.setRange(0, IE.SEED_MAX)
        self.seed.setValue(random.randint(0, IE.SEED_MAX))
        self.seed.setAccessibleName("Island shape seed")
        self.seed.setToolTip("The coastline's seed (world-island --seed): the same seed draws the same island. On a "
                             "drawn coast it picks the wobble between your corners.")
        self.seed.valueChanged.connect(lambda _v: self._handles_changed())
        row2.addWidget(self.seed)
        self.reroll_btn = QPushButton("New shape")
        self.reroll_btn.setProperty("role", "quiet")
        self.reroll_btn.setToolTip("Roll another coastline seed.")
        self.reroll_btn.clicked.connect(self._roll)
        row2.addWidget(self.reroll_btn)
        self.undo_corner_btn = QPushButton("Undo corner")
        self.undo_corner_btn.setProperty("role", "quiet")
        self.undo_corner_btn.setToolTip("Take the last corner you laid back off the coast.")
        self.undo_corner_btn.clicked.connect(self._undo_corner)
        row2.addWidget(self.undo_corner_btn)
        self.clear_corners_btn = QPushButton("Clear corners")
        self.clear_corners_btn.setProperty("role", "quiet")
        self.clear_corners_btn.setToolTip("Take every corner off the map and start the coast again.")
        self.clear_corners_btn.clicked.connect(self._clear_corners)
        row2.addWidget(self.clear_corners_btn)
        row2.addStretch(1)
        self.shape_box.currentIndexChanged.connect(lambda _ix: self._mode_changed())   # (every part exists now)

    def donor(self):
        return ISLAND

    def _roll(self):
        """New shape: another seed -- one whose coast passes the mint's coast-only gates (``islandedit.coast_laws``:
        the shape gate, a wall that leans, a sketch's own laws), so a roll is not a wait for a refusal. After
        ``ROLL_TRIES`` it takes the last one, and the card says why it is refused."""
        IE = self.FE
        sketch = self._sketch if self.drawn() and len(self._sketch) >= 3 else None
        s = self.seed.value()
        for _ in range(ROLL_TRIES):
            s = random.randint(0, IE.SEED_MAX)
            if self.drawn() and sketch is None:
                break                                    # no coast to judge yet
            if s != self.seed.value() and IE.coast_laws(
                    self.center or NOMINAL_CENTRE, radius=self.radius.value(), seed=float(s), lobes=self.lobes.value(),
                    height=self.height_spin.value(), sketch=sketch)["ok"]:
                break
        self.seed.setValue(s)

    # -- the drawn coast --
    def drawn(self) -> bool:
        """Is the card drawing a coast from corners (not rolling a blob)?"""
        return self.shape_box.currentData() == "drawn"

    def sketch(self) -> list:
        """The corners laid so far."""
        return list(self._sketch)

    def _mode_changed(self):
        """The shape picker moved: a rolled shape has a radius and lobes, a drawn coast has corners. Either way the
        map starts clean -- a blob's centre is not a corner."""
        drawn = self.drawn()
        for w in (self.radius_lbl, self.radius, self.lobes_lbl, self.lobes):   # a drawn coast has no radius or lobes:
            w.setVisible(not drawn)                      # the handles go (a greyed spin still reads as a setting)
        for w in (self.undo_corner_btn, self.clear_corners_btn):
            w.setVisible(drawn)
        self.reroll_btn.setToolTip("Roll another wobble for the coast between your corners." if drawn
                                   else "Roll another coastline seed.")
        if self._job is not None and self._job[0] == "check":
            self._runner.kill()
            self._job = None
        self._timer.stop()
        self._sketch, self._sketch_err, self.center, self._ghost, self._verdict = [], None, None, None, None
        self.panel.set_overlays([])
        self.panel.set_ghost(None)
        self._say(self._prompt(), "")
        self._sync_buttons()

    def _prompt(self) -> str:
        if self.drawn():
            return ("Click the map to lay the corners of the island you want, in order round its coast. Three or "
                    "more draw it; drag the ghost to move it whole.")
        return f"Click the map where the {self.NOUN} goes. Drag its ghost to move it."

    def _undo_corner(self):
        if self._sketch:
            self._sketch.pop()
            self._sketch_changed()

    def _clear_corners(self):
        self._sketch = []
        self._sketch_changed()

    def _dressed(self):
        """The coast through the corners (``sketch.dress``, the verb's own call), or None with the reason in
        ``_sketch_err`` when they cannot be dressed."""
        from ..world import sketch as SK
        self._sketch_err = None
        try:
            return SK.dress(self._sketch, seed=float(self.seed.value()))
        except SK.SketchRefused as e:
            self._sketch_err = str(e)
            return None

    def _sketch_changed(self, *, at_once=False, moved=None):
        """The corners moved: fold the sketch so its centre stands in [0, 1536) (the verb's one frame), put the
        card's centre there, and judge. ``moved`` = ``(dx, dz)`` when the drawn coast only moved whole (a drag step):
        its centre moves with it, so the last one is carried instead of searched again -- a crescent's search was the
        drag's whole cost (the owner's lag); the drop searches it exactly (:meth:`drop_at`)."""
        from ..world import sketch as SK
        if len(self._sketch) < SK.MIN_POINTS:
            self.center = self._sk_centre = None
            self._handles_changed()
            return
        if moved is not None and getattr(self, "_sk_centre", None) is not None:
            cx, cz = self._sk_centre[0] + moved[0], self._sk_centre[1] + moved[1]
        else:
            ring = self._dressed()
            try:
                cx, cz = SK.centre(ring) if ring is not None else self._mean()
            except SK.SketchRefused:
                cx, cz = self._mean()
        fold = math.floor(cx / WORLD_W) * WORLD_W
        if fold:
            self._sketch = SK.moved(self._sketch, -fold, 0.0)
            cx -= fold
        self._sk_centre = (cx, cz)
        self._set_center(cx, cz)
        self._handles_changed(at_once=at_once)

    def _mean(self):
        return (sum(p[0] for p in self._sketch) / len(self._sketch),
                sum(p[1] for p in self._sketch) / len(self._sketch))

    def place(self, x, z, y=0.0):
        """A click: a rolled shape goes there; a drawn coast gains a corner there."""
        if not self.drawn():
            super().place(x, z, y)
            return
        from ..world import sketch as SK
        pt = (round(x / CORNER_STEP) * CORNER_STEP, round(z / CORNER_STEP) * CORNER_STEP)
        if self._sketch:                                 # a click on the view's seam copy: the corner beside the rest
            pt = (pt[0] + round((self._sketch[-1][0] - pt[0]) / WORLD_W) * WORLD_W, pt[1])
            if math.dist(pt, self._sketch[-1]) < 1.0:
                return                                   # a double click lays one corner
        if len(self._sketch) >= SK.MAX_POINTS:
            self._say(f"A coast has at most {SK.MAX_POINTS} corners: Undo corner takes one back.", "warn")
            return
        self._sketch.append(pt)
        self._pick_y = float(y)
        self._sketch_changed()

    def drag_to(self, x, z):
        if not self.drawn() or self.center is None:
            super().drag_to(x, z)
            return
        from ..world import sketch as SK
        fx, fz = self.fcenter()
        dx = round((x - fx) / CORNER_STEP) * CORNER_STEP
        dz = round((z - fz) / CORNER_STEP) * CORNER_STEP
        if dx or dz:
            self._sketch = SK.moved(self._sketch, dx, dz)
        self._timer.stop()
        self._sketch_changed(moved=(dx, dz))             # (the centre carried along: searched again on the drop)
        self._timer.stop()                               # (judged on the drop, as a rolled shape's drag is)

    def drop_at(self, x, z):
        if not self.drawn():
            super().drop_at(x, z)
            return
        self.drag_to(x, z)
        self._sketch_changed(at_once=True)               # the exact centre where it landed, then the check

    def close_tool(self):
        super().close_tool()
        self._sketch, self._sketch_err = [], None

    def _accepted(self, v):
        editing = self._editing is not None
        super()._accepted(v)
        if not editing:
            self._sketch, self._sketch_err = [], None    # the next click starts another coast

    def load_row(self, row):
        IE = self.FE
        if row.get("coast_edits"):                       # (a recipe row: world-island --coast-edit, rung C38; the
            n = len(row["coast_edits"])                  # World tab opens such a step in the coast card)
            raise ValueError(f"its coast is shaped in {n} place{'s' if n != 1 else ''}, which this card has no handle "
                             "for: the Shape a coast card opens it")
        ix = self.ground_box.findData(str(row.get("ground", "grass")))
        if ix < 0:
            raise ValueError(f"its ground {row.get('ground')} is not one the card offers")
        seed = float(row["seed"])
        if seed != int(seed) or not 0 <= seed <= IE.SEED_MAX:
            raise ValueError(f"its seed {row['seed']:g} is not one the card's shape spin can say")
        self.shape_box.setCurrentIndex(self.shape_box.findData("drawn" if row.get("sketch") else "rolled"))
        self._mode_changed()                             # (the same mode again clears the map too)
        self.ground_box.setCurrentIndex(ix)
        self.height_spin.setValue(float(row.get("height", IE.DEFAULTS["height"])))
        self.seed.setValue(int(seed))
        if row.get("sketch"):
            self._sketch = [(float(p[0]), float(p[1])) for p in row["sketch"]]
            self._sketch_changed()
            return
        self.radius.setValue(float(row.get("radius", IE.DEFAULTS["radius"])))
        self.lobes.setValue(int(row.get("lobes", 1)))
        self.place(*row["center"])

    def _handles_changed(self, *, at_once=False):
        if self.drawn() and len(self._sketch) < 3:       # no coast yet: only the corners show
            if self._job is not None and self._job[0] == "check":
                self._runner.kill()
                self._job = None
            self._timer.stop()
            self._redraw()
            return
        super()._handles_changed(at_once=at_once)

    def _redraw(self):
        if self.drawn() and len(self._sketch) < 3:
            self._ghost = self._preview = None
            self.panel.set_overlays(self._extra_overlays(self._pick_y))
            self.panel.set_ghost(None)
            n = len(self._sketch)
            if self._job is None:
                self._say(self._prompt() if not n else
                          f"{n} corner{'s' if n != 1 else ''} laid: {3 - n} more draw{'s' if 3 - n == 1 else ''} "
                          "the coast. Click on round the island.", "")
            self._sync_buttons()
            return
        super()._redraw()

    def _extra_overlays(self, ground_y):
        if not self.drawn() or not self._sketch:
            return []
        from .worldview3d import pin_tris
        colour = _rgb(self.pal["accent"])
        return [(pin_tris((x, ground_y, z), CORNER_PIN_H, w_frac=0.16), colour, 1.0, False)
                for x, z in self._sketch]

    # -- the shape and the laws --
    def _ring(self):
        if self.drawn():
            ring = self._dressed()
            return np.asarray(ring if ring is not None else self._sketch, dtype=np.float64)
        return self.FE.outline(self.center, radius=self.radius.value(), seed=float(self.seed.value()),
                               lobes=self.lobes.value())

    def _cmd(self, target, *, dry_run, report=None):
        return self.FE.command(target, self.center, seed=float(self.seed.value()), radius=self.radius.value(),
                               lobes=self.lobes.value(), height=self.height_spin.value(),
                               ground=self.ground_box.currentData() or "grass", dry_run=dry_run, report=report,
                               sketch=self._sketch if self.drawn() else None)

    def _shape(self, ol, ground_y):
        if not self.drawn():
            return self.FE.ghost(self._ring(), height=self.height_spin.value())
        from ..world import sketch as SK
        ring = self._ring()
        h = float(self.height_spin.value())
        rim = np.c_[ring[:, 0], np.full(len(ring), h), ring[:, 1]]
        # the fill's triangles are the SHAPE's (ear clipping, once per corners + seed): a drag only moves them
        x0, z0 = self._sketch[0]
        key = (tuple((round(x - x0, 3), round(z - z0, 3)) for x, z in self._sketch), self.seed.value(), len(ring))
        if self._fill[0] != key:
            self._fill = (key, SK.fill([tuple(p) for p in ring]))
        ears = np.asarray(self._fill[1], dtype=np.int64).reshape(-1, 3)
        return rim[ears], rim

    def _occupied(self, blocks):
        """``{block: [folders]}`` already overriding each block (the draft first, then the stack), cached per block
        until the draft moves: a drag asks for the same blocks every frame."""
        from pathlib import Path
        from ..world import mesh as M
        cache = self.__dict__.setdefault("_occ", {})
        stack = None
        for b in blocks:
            b = tuple(b)
            if b in cache:
                continue
            if stack is None:
                stack = self._stack_fn() if self._stack_fn else self._live_stack()
                folders = [self.target()] + [f for f in stack if Path(str(f)).name != self.source().name]
            discs = (1, 4) if self.disc() == 1 else (self.disc(),)     # a blank world's own namespace (C31)
            cache[b] = sorted({Path(str(fo)).name for fo in folders for d in discs
                               if M.existing_overrides([b], str(fo), disc=d, game=self._game_fn())})
        return {tuple(b): cache[tuple(b)] for b in blocks if cache[tuple(b)]}

    def island_changed(self):
        self.__dict__.pop("_occ", None)
        super().island_changed()

    def _live_stack(self):
        from ..world import river as R
        return [str(self._game_fn() / f) for f in R.stack_folders(self._game_fn())]

    def _preview_at(self, ol, rim):
        if self.drawn():
            from ..world import sketch as SK
            if self._sketch_err is not None:
                return {"ok": False, "why": self._sketch_err, "where": [], "blocks": [], "sketch": True}
            ck = SK.check([tuple(p) for p in rim[:, [0, 2]]])
            if not ck["ok"]:
                return {"ok": False, "why": ck["why"], "where": ck["where"], "blocks": [], "sketch": True}
        else:                                            # a rolled shape's coast-only gates, before the ocean's
            cl = self.FE.coast_laws(self.center, radius=self.radius.value(), seed=float(self.seed.value()),
                                    lobes=self.lobes.value(), height=self.height_spin.value())
            if not cl["ok"]:
                return {"ok": False, "why": cl["why"], "where": cl["where"], "blocks": [], "rolled": True}
        return self.FE.preview(rim[:, [0, 2]], land=ol, occupied=self._occupied)

    def _show_point(self, v):
        return tuple(float(c) for c in v["center"]) if v.get("center") else None

    # -- the words --
    def _pass_text(self, v, where):
        n = len(v.get("blocks") or [])
        what = (f"a drawn island of {len(self._sketch)} corners" if self.drawn()
                else f"an island of radius {self.radius.value():g} u")
        return (f"Passes every gate: {what} {where}, seed {self.seed.value()}, "
                f"over {n} block{'s' if n != 1 else ''} of open ocean. Accept mints it into the draft.", "ok")

    def _preview_text(self, pv):
        if pv.get("sketch"):
            marks = " The marks show where." if pv.get("where") else ""
            return f"Not an island yet: {pv['why']}.{marks}", "warn"
        if pv.get("rolled"):
            marks = " The marks show where." if pv.get("where") else ""
            return f"Not this shape: {pv['why']}.{marks} New shape rolls one that passes.", "warn"
        return f"Not here: {pv['why']}. An island needs open ocean no edit holds yet under its whole coast.", "warn"

"""The World tab's reshape tool: raise, lower or level the ground under a disc, on ANY land.

The carry cards' frame (:class:`worldforest.CarryTool`) with ``world-terrain``'s parts. Every other card places a
shape -- a forest, a mountain, an island. This one changes the ground that is already there, stock continents
included: click the land, pick Raise, Lower or Level, set the radius and how much, and the verb moves the ground's own
corners under the disc (RESHAPE, never OVERLAY: one surface, still walkable, its texture kept).

The ghost is the stamp (``world.terrainedit.ghost``): the disc's rim on the ground you clicked and the dome, dish or
level plate the falloff draws. The verb's gates need the blocks read, so the preview runs only the one law that does
not (the disc must stay on the map, clear of the world's seam) and ``world-terrain --dry-run`` judges the rest: every
weld to water, beach, river and building held, no edge turned unclimbable, no entrance tile dropped. Accept writes it
into the draft on disc 1, then on disc 4's own ground (a draft cannot mirror), as the sink and coast cards do.

One edit is one row of the recipe: it replays, it undoes, and a placed one opens again on its handles.
"""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QDoubleSpinBox, QHBoxLayout

from . import widgets
from .worldforest import GATE_WORDS, CarryTool

TERRAIN_GATES = {**GATE_WORDS, "walk": "the one-way wall gate", "stitch": "the stitch gate",
                 "ground": "the ground under it", "error": "the reshape"}
OP_WORDS = (("raise", "Raise"), ("lower", "Lower"), ("flatten", "Level"))


class TerrainTool(CarryTool):
    """The reshape card."""

    TITLE, NOUN, PART, VERB = "Reshape", "reshape", "ground", "world-terrain"
    BLANK_ARGS = ("--target-disc", "{disc}")      # a blank world (C31): reshape the land made there, never open sea
    GATES = TERRAIN_GATES
    CHECK_TIME = "a few seconds"

    def __init__(self, pal, panel, **kw):
        kw.setdefault("outline_fn", lambda _key: self.FE.DONOR)      # a reshape carries nothing: no read
        self._level_set = False                          # has the user set the level, or does it follow the click?
        super().__init__(pal, panel, **kw)
        self._op_changed()
        self._say("Click the land you want to reshape. Drag the ring to move it.", "")

    def _edit_module(self):
        from ..world import terrainedit
        return terrainedit

    def _build_handles(self, row):
        TE = self.FE
        self.op_box = QComboBox()
        self.op_box.setAccessibleName("Reshape operation")
        for key, word in OP_WORDS:
            self.op_box.addItem(word, key)
        self.op_box.setToolTip("Raise: a hill under the disc. Lower: a hollow. Level: the ground under the disc "
                               "brought toward one height, fully at the centre and not at all at the rim.")
        row.addWidget(self.op_box)
        self.amount_lbl = widgets.role_label("By", "caption")
        row.addWidget(self.amount_lbl)
        self.amount = QDoubleSpinBox()
        self.amount.setRange(*TE.AMOUNT_RANGE)
        self.amount.setSingleStep(0.5)
        self.amount.setDecimals(1)
        self.amount.setSuffix(" u")
        self.amount.setValue(TE.DEFAULTS["amount"])
        self.amount.setAccessibleName("Reshape amount")
        self.amount.setToolTip("How far the centre moves, in units (world-terrain --raise / --lower). The party "
                               "climbs about 2.3 a step: the one-way wall gate refuses an edge it could not.")
        self.amount.valueChanged.connect(lambda _v: self._handles_changed())
        row.addWidget(self.amount)
        self.level_lbl = widgets.role_label("To height", "caption")
        row.addWidget(self.level_lbl)
        self.level = QDoubleSpinBox()
        self.level.setRange(*TE.LEVEL_RANGE)
        self.level.setSingleStep(0.5)
        self.level.setDecimals(1)
        self.level.setSuffix(" u")
        self.level.setAccessibleName("Level to height")
        self.level.setToolTip("The height the ground is levelled toward (world-terrain --flatten --height). It "
                              "starts at the height of the ground you clicked.")
        self.level.valueChanged.connect(self._level_edited)
        row.addWidget(self.level)
        self.radius_lbl = widgets.role_label("Radius", "caption")
        row.addWidget(self.radius_lbl)
        self.radius = QDoubleSpinBox()
        self.radius.setRange(*TE.RADIUS_RANGE)
        self.radius.setSingleStep(1.0)
        self.radius.setDecimals(1)
        self.radius.setSuffix(" u")
        self.radius.setValue(TE.DEFAULTS["radius"])
        self.radius.setAccessibleName("Reshape radius")
        self.radius.setToolTip("The disc's radius (world-terrain --radius). Stock ground is coarse in places: a disc "
                               "that holds none of its corners moves nothing, and the check says so.")
        self.radius.valueChanged.connect(lambda _v: self._handles_changed())
        row.addWidget(self.radius)
        row2 = QHBoxLayout()                             # the falloff on a row of its own (the window's floor)
        row2.setSpacing(8)
        self._extra_rows = (row2,)
        self.edge_lbl = widgets.role_label("Edge", "caption")
        row2.addWidget(self.edge_lbl)
        self.falloff_box = QComboBox()
        self.falloff_box.setAccessibleName("Reshape edge falloff")
        for key, word in (("smooth", "Smooth"), ("gauss", "Rounded"), ("cone", "Straight")):
            self.falloff_box.addItem(word, key)
        self.falloff_box.setToolTip("How the edit fades to the rim (world-terrain --falloff). Smooth: a dome that "
                                    "meets the ground level. Rounded: a rounder top. Straight: a cone.")
        self.falloff_box.currentIndexChanged.connect(lambda _ix: self._handles_changed())
        row2.addWidget(self.falloff_box)
        row2.addStretch(1)
        self.op_box.currentIndexChanged.connect(lambda _ix: self._op_changed())   # (every part exists now)

    def donor(self):
        return self.FE.DONOR

    def op(self) -> str:
        return self.op_box.currentData() or "raise"

    def _op_changed(self):
        """Raise and Lower have an amount; Level has a height."""
        flat = self.op() == "flatten"
        for w in (self.amount_lbl, self.amount):
            w.setVisible(not flat)
        for w in (self.level_lbl, self.level):
            w.setVisible(flat)
        self._handles_changed()

    def _level_edited(self, _v):
        if not self.level.signalsBlocked():
            self._level_set = True
        self._handles_changed()

    def place(self, x, z, y=0.0):
        """A click: the disc goes there, and an untouched Level follows the ground that was clicked."""
        if not self._level_set:
            self.level.blockSignals(True)
            self.level.setValue(round(float(y) * 2.0) / 2.0)
            self.level.blockSignals(False)
        super().place(x, z, y)

    def close_tool(self):
        """Put away, the card's Level follows the click again: a height set by hand (or by an opened step) was for
        that shape, and holding it made every later Level stop following the ground."""
        self._level_set = False
        super().close_tool()

    def _accepted(self, v):
        self._level_set = False                          # the shape is in the draft: the next one follows its click
        super()._accepted(v)

    def load_row(self, row):
        ix = self.op_box.findData(str(row.get("op", "raise")))
        fx = self.falloff_box.findData(str(row.get("falloff", "smooth")))
        if ix < 0 or fx < 0:
            raise ValueError("its operation or its edge falloff is not one the card offers")
        self.op_box.setCurrentIndex(ix)
        self.falloff_box.setCurrentIndex(fx)
        self.radius.setValue(float(row["radius"]))
        if row.get("op") == "flatten":
            self._level_set = True
            self.level.blockSignals(True)
            self.level.setValue(float(row["height"]))
            self.level.blockSignals(False)
        else:
            self.amount.setValue(float(row["amount"]))
        at = row["at"]
        CarryTool.place(self, float(at[0]), float(at[1]))

    # -- the shape and the laws --
    def _kw(self):
        return dict(op=self.op(), radius=self.radius.value(), amount=self.amount.value(),
                    height=self.level.value() if self.op() == "flatten" else None,
                    falloff=self.falloff_box.currentData() or "smooth")

    def _cmd(self, target, *, dry_run, report=None):
        return self.FE.command(target, self.center, dry_run=dry_run, report=report, **self._kw())

    def _accept_calls(self, draft, report, report4):
        return self.FE.commands(draft, self.center, report=report, report4=report4, **self._kw())

    def _step_cells(self, verdict):
        from ..world import recipe as RC
        return RC.row_cells(self.row())                  # the disc's block rect: disc 4's ground may differ in it

    def _shape(self, _ol, ground_y):
        return self.FE.ghost(self.fcenter(), ground_y=ground_y, **self._kw())

    def _preview_at(self, _ol, _rim):
        pv = self.FE.preview(self.center, self.radius.value())
        if pv.get("ok") and self.disc() != 1:
            # A BLANK WORLD (rung C31): its only ground is the land made there. world-terrain reads a block without an
            # override from the stock disc, which would carry stock land into the blank world: open sea is refused
            sea = sorted(set(map(tuple, pv.get("blocks") or [])) - self._world_land(pv.get("blocks") or []))
            if sea:
                where = [(64.0 * b[0] + 32.0, -(64.0 * b[1] + 32.0)) for b in sea]
                return {**pv, "ok": False, "where": where,
                        "why": "open sea under the disc (block"
                               f"{'s' if len(sea) != 1 else ''} {', '.join(f'({b[0]},{b[1]})' for b in sea)}): "
                               "a blank world has only the land you made"}
        return pv

    # -- the words --
    def _pass_text(self, v, where):
        r = v.get("report") or {}
        n = len(v.get("blocks") or [])
        held = r.get("pinned") or 0
        bits = [f"{r.get('moved')} ground corners move over {n} block{'s' if n != 1 else ''}"]
        if held:
            bits.append(f"{held} held where the land meets water, a beach, a river or a building")
        if r.get("flank_warn"):
            bits.append(f"its steepest edge is {r.get('max_slope_deg')}° (past 28.6° the ground texture stretches)")
        if r.get("stacked_on"):
            bits.append("it adds to an edit already there")
        return (f"Passes every gate {where}: " + "; ".join(bits) + ". Accept writes it to the draft.",
                "warn" if r.get("flank_warn") else "ok")

    def _preview_text(self, pv):
        return f"Not here: {pv['why']}.", "warn"

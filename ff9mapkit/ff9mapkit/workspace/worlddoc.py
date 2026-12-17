"""The World document -- an ATLAS of the deployed custom overworld.

The overworld pillar (world-island / world-transplant / world-mountain / world-mirror) is the kit's
largest body of shipped content with zero GUI presence: every deployed island lives as loose
``Block[x][y]`` files under a mod folder, visible only to Explorer. This tab draws the engine's fixed
24x20 block grid as a chart and paints every deployed override onto it -- land, water carries, arming
stubs, donors, and the Disc4 mirror's health -- with a details card that hands you the block-centre
world coordinates for the debug menu's overworld teleport.

Laws this surface honours by construction:

- **No I/O uninvited.** Construction touches NOTHING (the startup-spend law), and no scan runs on tab
  show: every filesystem read is behind the user's own Scan / Rescan click, so a headless run, the
  smoke, and the a11y sweep never read the developer's install (the round-9 isolation law -- the
  recurring disease three review rounds running). The scan itself runs on a worker thread and
  marshals back via a Signal (the warm-only law's shape); ``refresh(sync=True)`` is the deterministic
  lane for tests and gui_snap.
- **The canvas is painted**, so CALIBRE reaches it only by hand: every text size derives from
  ``self._scale`` (the mapview rule), wired from ``shell._apply_text_scale``; ``retheme`` redraws.
- **One accent per surface**: the guide page's primary action (Scan) wears it via ``empty_state``;
  the atlas page has none -- selection's accent ring is the campaign map's established language,
  a drawn state, not a second CTA.
"""

from __future__ import annotations

import math
import threading
import time
from pathlib import Path

from PySide6.QtCore import QRectF, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (
    QBrush, QColor, QDesktopServices, QFont, QFontMetrics, QKeySequence, QPainter, QPainterPath, QPen, QShortcut,
)
from PySide6.QtWidgets import (
    QApplication, QComboBox, QGraphicsRectItem, QGraphicsScene, QGraphicsSimpleTextItem,
    QGraphicsView, QHBoxLayout, QLabel, QPushButton, QStackedLayout, QVBoxLayout, QWidget,
)

from .. import config
from . import icons, widgets, worldscan

_CELL = 30                                        # one block's edge at 100% text scale (scene px)
_MARGIN = 26                                      # room for the row/col index labels
_ZOOM_MIN, _ZOOM_MAX = 0.3, 4.0                   # a 24x20 chart never needs the map's 0.15 floor
_GRID_ALPHA = 90                                  # the graticule: present, sub-informational (70 was
#                                                   invisible on the light palette -- snap-measured)
_KIND_ALPHA = {"land": 165, "water": 120, "stub": 90}
# A block's disc-4 copy, in words (worldscan's Cell.mirror: "" is no Disc4 tree at all). The game reads discs 1-3's
# world from one tree and disc 4's from a copy of its own, so land missing there is land a disc-4 game never shows.
_MIRROR_WORDS = {"stale": "disc 4 copy out of date", "missing": "missing from the disc 4 copy",
                 "": "no disc 4 copy of the world map"}
CARD_VIEW_FLOOR = 32                              # the 3D view's floor while a carry card is open (px)
STEP_MARK_H = 14.0                                # the picked step's pin on the 3D view (world units; rung C9)
#: The keys that name the selected block's landmass on the atlas (the double-click's keyboard path; F2 is the rename
#: key everywhere in Windows, Return the "act on this" key)
NAME_KEYS = frozenset({Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_F2})
#: How long the Workspace's close waits for the World tab's jobs in all (:meth:`WorldDoc._finish_jobs`): a backstop
#: for a runner whose wait returns with its job not ended, never the bound a long put-back meets (each wait has its own)
_SHUTDOWN_BUDGET_S = 600.0


def _fmt_bytes(n: int) -> str:
    if n >= 1 << 20:
        return f"{n / (1 << 20):.1f} MB"
    if n >= 1 << 10:
        return f"{n / (1 << 10):.0f} KB"
    return f"{n} B"


#: The cards that work on a BLANK WORLD (rung C31): each has ``BLANK_ARGS`` (its verb writes the blank world's
#: namespace). The rest read the game's own ground or stock places a blank world does not have.
# Where a fused world layout lands when no world folder is shown yet: the overworld's own stacked folder (CLAUDE.md
# 3 -- a campaign deploy wholesale-replaces its folder, so the world never shares one).
LAYOUT_FOLDER = "FF9CustomMap-world"

BLANK_TOOLS = frozenset({"island", "terrain", "landmark",    # (the landmark: a blank world's way out, rung C32)
                         "forest", "mountain", "hill", "transplant",    # (the relief and the coast carry: rung C33)
                         "prefab", "save_prefab",             # (a prefab placed, and one saved: rung C34)
                         "coast",                             # (the coast of an island made there only: rung C38)
                         "fights",                            # (the fights on its land: rung C40)
                         "handling"})                         # (one vehicle table for every world: rung C43)

#: Shape a coast's menu tooltip on a blank world, where it shapes only the islands this draft made (rung C38).
BLANK_COAST_TIP = ("Shape the coast of an island this draft made here: click its coast, set how much of it and how far "
                   "out or in, and world-island judges the island with the stretch shaped. A blank world has no stock "
                   "coast to morph.")

#: Why each other card is not offered on a blank world (its menu tooltip there).
BLANK_WHY = {
    "story": "a blank world has no story forms",
    "river": "Move the river moves the river carried into the game's own world",
    "sink": "Sink an island sinks one of the game's own islands, and a blank world has none",
    "beach": "Add a beach adds one to the game's own coast, and a blank world has none (its islands' coasts are shaped "
             "by Shape a coast)",
    "boat": "a boat of your own is written into the game's own world states, and sails in those",
}

class _ChartScene(QGraphicsScene):
    """The scene owns its ground (the mapview law -- scene.render() grabs must see it too): the surface
    fill plus the 24x20 block graticule. Lines, not dots: this canvas IS a coordinate chart, and the
    lattice is the same grid the engine streams blocks on. Reads the palette through its view so a
    retheme needs no re-wiring."""

    def __init__(self, view):
        super().__init__(view)
        self._view = view

    def drawBackground(self, painter, rect):       # noqa: N802 (Qt override)
        painter.save()
        painter.fillRect(rect, QColor(self._view.pal["surface"]))
        cell = self._view.cell_px()
        line = QColor(self._view.pal["border"])
        line.setAlpha(_GRID_ALPHA)
        painter.setPen(QPen(line, 0))
        w, h = worldscan.GRID_COLS * cell, worldscan.GRID_ROWS * cell
        x0 = math.floor(max(rect.left(), 0) / cell) * cell
        x1 = min(rect.right(), w)
        y1 = min(rect.bottom(), h)
        x = x0
        while x <= x1 + 0.5:
            if rect.left() - cell <= x:
                painter.drawLine(int(x), int(max(rect.top(), 0)), int(x), int(y1))
            x += cell
        y = math.floor(max(rect.top(), 0) / cell) * cell
        while y <= y1 + 0.5:
            if rect.top() - cell <= y:
                painter.drawLine(int(max(rect.left(), 0)), int(y), int(min(rect.right(), w)), int(y))
            y += cell
        edge = QColor(self._view.pal["border"])
        painter.setPen(QPen(edge, 0))
        painter.drawRect(QRectF(0, 0, w, h))       # the map's true boundary: beyond it nothing streams
        painter.restore()


class AtlasCanvas(QGraphicsView):
    """The 24x20 overworld block grid with every deployed override painted on. Click a block to select
    it (``on_select((bx, by) | None)`` fires); arrow keys walk the deployed blocks; Ctrl+scroll zooms,
    Ctrl+0 refits, Ctrl+1 is 1:1. All the interaction grammar is the campaign map's, so the two
    canvases feel like one instrument."""

    def __init__(self, palette, *, on_select=None, on_name=None, scale=100):
        super().__init__()
        self.pal = palette                         # RAW palette, direct indexing -- the mapview rule
        self.on_select = on_select
        self.on_name = on_name                     # double-click on a deployed block -> name its landmass
        self._census = None
        self._stock = {}                           # (bx,by) -> "L"/"~": the real map's own geography
        self._selected = None
        self._cells = {}                           # (bx,by) -> the cell's ring item (selection repaint)
        self._scale = scale if scale in range(50, 301) else 100
        self._zoom = 1.0
        self._fit_pending = False
        self._scene = _ChartScene(self)
        self.setScene(self._scene)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setBackgroundBrush(QColor(palette["surface"]))
        self.setAccessibleName("World atlas")
        self.setAccessibleDescription(
            "The overworld's 24 by 20 block grid with every deployed override painted on it")
        self._hint = QLabel("Ctrl+scroll zooms · Ctrl+0 fits · click a block", self.viewport())
        self._hint.setObjectName("worldHint")      # selector-scoped sheet below (the round-9 census law)
        self._hint.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._style_hint()
        self._draw()

    # -- text + geometry (CALIBRE) --
    def cell_px(self) -> float:
        """One block's edge in scene px -- geometry follows the dial like the map's poster cards."""
        return _CELL * self._scale / 100

    def _font(self, pt, bold=False):
        weight = QFont.Weight.Bold if bold else QFont.Weight.Normal
        return QFont("Segoe UI", max(1, round(pt * self._scale / 100)), weight)

    def set_scale(self, pct):
        pct = pct if pct in range(50, 301) else 100
        if pct == self._scale:
            return
        self._scale = pct
        self._style_hint()
        self._draw()

    def _style_hint(self):
        self._hint.setFont(self._font(8))
        surf = QColor(self.pal["surface"])
        self._hint.setStyleSheet(
            "QLabel#worldHint {"
            f"color: {self.pal['muted']};"
            f"background: rgba({surf.red()},{surf.green()},{surf.blue()},0.86);"
            "border-radius: 9px; padding: 2px 9px; }")
        self._place_hint()

    def _place_hint(self):
        self._hint.adjustSize()                    # measure AFTER polish -- construction adjustSize lies
        vp = self.viewport()
        self._hint.move(vp.width() - self._hint.width() - 10,
                        vp.height() - self._hint.height() - 8)

    # -- public --
    def set_census(self, census, stock=None):
        if census is not self._census:
            self.resetTransform()
            self._zoom = 1.0
            self._fit_pending = True               # a NEW scan fits; a redraw keeps the user's view
        self._census = census
        self._stock = stock or {}
        if census is None:
            self._selected = None                  # an EMPTY selected block survives a rescan: any
        self._draw()                               # in-grid block is a real place, deployed or not

    def select(self, key):
        """Programmatic selection (tests, keyboard) -- repaints rings + fires on_select. ANY in-grid
        block is selectable: a deployed cell shows its census, an empty one its stock geography and
        (on clean ocean) its worth as a build site -- the click that used to be dead."""
        if self._census is None or (key is not None and not worldscan.block_in_grid(*key)):
            key = None
        self._selected = key
        self._draw()
        if self.on_select:
            self.on_select(key)

    def retheme(self, palette):
        self.pal = palette
        self.setBackgroundBrush(QColor(palette["surface"]))
        self._style_hint()
        self._draw()

    # -- fit --
    def _fit(self):
        r = self._scene.sceneRect()
        vw, vh = max(1, self.viewport().width()), max(1, self.viewport().height())
        z = min(1.0, vw / max(1.0, r.width()), vh / max(1.0, r.height()))
        z = max(_ZOOM_MIN, z)
        self.resetTransform()
        self.scale(z, z)
        self._zoom = z
        self.centerOn(r.center())

    def paintEvent(self, ev):                      # noqa: N802 (Qt override)
        if self._fit_pending:                      # deferred to the first REAL paint: at set_census time
            self._fit_pending = False              # the tab may be hidden and the viewport a stale guess
            self._fit()
        super().paintEvent(ev)

    def resizeEvent(self, ev):                     # noqa: N802 (Qt override)
        super().resizeEvent(ev)
        self._place_hint()

    # -- drawing --
    def _ignore_zoom(self, item):
        """Axis labels are CHART FURNITURE, not content: they render at screen size no matter the zoom
        (the legend law's scene-side sibling -- at fit zoom a scaled 7pt label is mush)."""
        item.setFlag(item.GraphicsItemFlag.ItemIgnoresTransformations)
        return item

    def _cell_tip(self, c):
        cx, cz = worldscan.block_center(c.bx, c.by)
        reals = [f"{p.name} {p.tris} tris" for p in
                 (c.parts.get(n) for n in worldscan.PART_ORDER) if p is not None and not p.blank]
        blanks = sum(1 for p in c.parts.values() if p.blank)
        bits = [f"Block[{c.bx}][{c.by}] — {c.kind}", f"centre x {cx:g}, z {cz:g}"]
        if c.donor_raw:
            bits.append(f"donor {c.donor_raw}")
        if reals:
            bits.append(" · ".join(reals) + (f" · {blanks} blanked" if blanks else ""))
        if c.mirror and c.mirror != "current":
            bits.append(f"Warning: {_MIRROR_WORDS.get(c.mirror, c.mirror)} — Re-mirror to disc 4 updates it")
        bits.append("Click for details. Double-click (or F2) to name this landmass.")
        return "\n".join(bits)

    def _kind_fill(self, kind):
        col = QColor(self.pal[{"land": "success", "water": "accent", "stub": "muted"}[kind]])
        col.setAlpha(_KIND_ALPHA[kind])
        return col

    def stock_fill(self):
        """The stock-land ground tint: the quietest fill on the canvas -- geography is CONTEXT here,
        and the deployed cells must stay the loudest thing on their own map."""
        col = QColor(self.pal["muted"])
        col.setAlpha(58)
        return col

    def _draw(self):
        sc, pal = self._scene, self.pal
        sc.clear()
        self._cells = {}
        cell = self.cell_px()
        k = self._scale / 100
        w, h = worldscan.GRID_COLS * cell, worldscan.GRID_ROWS * cell
        sc.setSceneRect(-_MARGIN * k - 6, -_MARGIN * k - 6,
                        w + _MARGIN * k * 2 + 12, h + _MARGIN * k * 2 + 12)
        font_ix = self._font(8)
        muted = QBrush(QColor(pal["muted"]))
        ix_h = QFontMetrics(font_ix).height()
        for bx in range(0, worldscan.GRID_COLS, 2):        # every-2 index labels: a graticule caption,
            t = self._ignore_zoom(sc.addSimpleText(str(bx), font_ix))   # not 44 competing numbers
            t.setBrush(muted)
            t.setPos(bx * cell + cell / 2 - 4, -ix_h - 8)
        for by in range(0, worldscan.GRID_ROWS, 2):
            t = self._ignore_zoom(sc.addSimpleText(str(by), font_ix))
            t.setBrush(muted)
            t.setPos(-QFontMetrics(font_ix).horizontalAdvance(str(by)) - 12,
                     by * cell + cell / 2 - ix_h / 2)
        deployed = set(self._census.cells) if self._census is not None else set()
        fill = self.stock_fill()
        for (bx, by), cls in self._stock.items():  # the REAL world's landmasses, under everything:
            if cls != "L" or (bx, by) in deployed:  # a deployed block owns its pixel outright -- no
                continue                            # stock tint bleeding through a translucent fill
            it = sc.addRect(QRectF(bx * cell + 0.5, by * cell + 0.5, cell - 1, cell - 1),
                            QPen(Qt.PenStyle.NoPen), QBrush(fill))
            it.setData(0, "stock")
            it.setZValue(-0.05)                    # ground: below every override plate
        for c in (self._census.cells.values() if self._census is not None else ()):
            self._block(c, cell)
        if (self._selected is not None and self._census is not None
                and self._selected not in self._census.cells):
            bx, by = self._selected                # an EMPTY block's selection ring (deployed cells
            rim = QPainterPath()                   # draw their own inside _block)
            rim.addRoundedRect(QRectF(bx * cell + 1.5, by * cell + 1.5, cell - 3, cell - 3), 3.0, 3.0)
            pen = QPen(QColor(pal["accent"]), 3)
            pen.setCosmetic(True)
            sc.addPath(rim, pen).setData(0, "sel")
        if self._census is not None:
            self._plates(cell)
        if self._census is not None and not self._census.cells:
            t = self._ignore_zoom(sc.addSimpleText("No overrides in this folder.", self._font(9)))
            t.setBrush(muted)
            t.setPos(w / 2, h / 2)

    def _plates(self, cell):
        """Landmass NAMEPLATES: one screen-sized pill per NAMED component, anchored above its top
        edge. The anchor item ignores the zoom and the pill/text are its children in SCREEN px --
        so plates stay readable at any zoom AND stay centred (the axis-label trick, plus geometry)."""
        sc, pal = self._scene, self.pal
        font = self._font(8, bold=True)
        fm = QFontMetrics(font)
        for comp in self._census.components():
            name = self._census.name_for(min(comp))
            if not name:
                continue
            top = min(by for _bx, by in comp)
            xs = [bx for bx, by in comp if by == top]          # centre over the TOP row's span
            ax = (min(xs) + max(xs) + 1) / 2 * cell
            anchor = QGraphicsRectItem(0, 0, 0, 0)
            anchor.setPen(QPen(Qt.PenStyle.NoPen))
            anchor.setFlag(QGraphicsRectItem.GraphicsItemFlag.ItemIgnoresTransformations)
            anchor.setPos(ax, top * cell)
            anchor.setZValue(0.2)
            anchor.setData(0, "plate")
            sc.addItem(anchor)
            text = fm.elidedText(name, Qt.TextElideMode.ElideRight, 170)
            tw = fm.horizontalAdvance(text)
            th = fm.height()
            plate = QColor(pal["surface"])
            plate.setAlpha(230)                               # the poster scrim's fenced ground
            pill = sc.addRect(-tw / 2 - 6, -th - 9, tw + 12, th + 5)   # scene-created THEN
            pill.setParentItem(anchor)             # parented: a constructor-parented child is
                                                   # Python-owned to shiboken and double-frees
                                                   # (THE GC-CHILD LAW, backdrop.py:_child)
            pill.setPen(QPen(Qt.PenStyle.NoPen))
            pill.setBrush(QBrush(plate))
            t = sc.addSimpleText(text)
            t.setParentItem(anchor)
            t.setFont(font)
            t.setBrush(QBrush(QColor(pal["text"])))
            t.setPos(-tw / 2, -th - 7)

    def _block(self, c, cell):
        sc, pal = self._scene, self.pal
        key = (c.bx, c.by)
        rect = QRectF(c.bx * cell + 1.5, c.by * cell + 1.5, cell - 3, cell - 3)
        rim = QPainterPath()
        rim.addRoundedRect(rect, 3.0, 3.0)
        body = sc.addPath(rim, QPen(Qt.PenStyle.NoPen), QBrush(self._kind_fill(c.kind)))
        body.setData(0, "cell")                    # tests census cells by TAG, not paint heuristics
        body.setData(1, key)                       # (the mapview ribbon-tag law)
        if key == self._selected:
            ring = QPen(QColor(pal["accent"]), 3)  # selection speaks the map's open-node language
        elif c.mirror in ("stale", "missing"):
            ring = QPen(QColor(pal["warn"]), 2)    # the one warning worth a ring: rerun world-mirror
        else:
            ring = QPen(QColor(pal["border"]), 1)
        ring.setCosmetic(True)                     # constant SCREEN width: at fit zoom a scaled 2px
        edge = sc.addPath(rim, ring)               # warn ring disappears -- the snap round's finding
        self._cells[key] = edge
        if c.has_real_object:                      # buildings marker (shape, not colour-only: legend + tip)
            d = max(3.0, cell * 0.13)
            dotc = QColor(pal["text"])
            dotc.setAlpha(200)
            sc.addEllipse(rect.right() - d - 2, rect.top() + 2, d, d,
                          QPen(Qt.PenStyle.NoPen), QBrush(dotc))
        if c.kind != "land" and c.donor is not None:      # a donor-diverted water/stub cell
            d = max(3.0, cell * 0.13)
            open_pen = QPen(QColor(pal["text"]), 1)
            open_pen.setCosmetic(True)
            sc.addEllipse(rect.left() + 2, rect.top() + 2, d, d,
                          open_pen, QBrush(Qt.BrushStyle.NoBrush))
        tip = self._cell_tip(c)
        for it in (body, edge):
            it.setToolTip(tip)

    # -- interaction --
    def _block_at(self, view_pos):
        """The grid block under the cursor -- ANY block, deployed or not; None off the 24x20 map."""
        if self._census is None:
            return None
        sp = self.mapToScene(view_pos)
        cell = self.cell_px()
        bx, by = math.floor(sp.x() / cell), math.floor(sp.y() / cell)
        return (bx, by) if worldscan.block_in_grid(bx, by) else None

    def mousePressEvent(self, event):              # noqa: N802 (Qt override)
        if event.button() == Qt.MouseButton.LeftButton:
            hit = self._block_at(event.position().toPoint())
            if hit is not None and hit != self._selected:
                self.select(hit)
        super().mousePressEvent(event)             # ScrollHandDrag panning still owns the drag

    def mouseMoveEvent(self, event):               # noqa: N802 (Qt override)
        if not event.buttons():
            over = self._block_at(event.position().toPoint())
            self.viewport().setCursor(Qt.CursorShape.PointingHandCursor if over
                                      else Qt.CursorShape.OpenHandCursor)
        super().mouseMoveEvent(event)

    def mouseDoubleClickEvent(self, event):        # noqa: N802 (Qt override) -- name a landmass
        key = self._block_at(event.position().toPoint())
        if self.nameable(key):
            self.on_name(key)
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def wheelEvent(self, event):                   # noqa: N802 (Qt override)
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            f = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
            z = max(_ZOOM_MIN, min(_ZOOM_MAX, self._zoom * f))
            if z != self._zoom:
                self.scale(z / self._zoom, z / self._zoom)
                self._zoom = z
            event.accept()
            return
        super().wheelEvent(event)

    def keyPressEvent(self, event):                # noqa: N802 (Qt override)
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            if event.key() == Qt.Key.Key_0:
                self._fit()
                event.accept()
                return
            if event.key() == Qt.Key.Key_1:
                self.resetTransform()
                self._zoom = 1.0
                event.accept()
                return
        step = {Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0),
                Qt.Key.Key_Up: (0, -1), Qt.Key.Key_Down: (0, 1)}.get(event.key())
        if step is not None and self._census is not None:
            self._step_selection(step)
            event.accept()
            return
        if event.key() in NAME_KEYS and self.nameable(self._selected):
            self.on_name(self._selected)           # the double-click's keyboard path: Return or F2 on the selected
            event.accept()                         # block names its landmass (GUI audit :217)
            return
        super().keyPressEvent(event)

    def nameable(self, key) -> bool:
        """Can ``key``'s landmass take a name: a deployed block of the scanned folder (stock land has no file to hold
        one), with a namer to ask."""
        return (key is not None and self.on_name is not None and self._census is not None
                and key in self._census.cells)

    def _step_selection(self, step):
        """Arrow keys walk the GRID one block at a time (keyboard parity with the click -- every
        block answers now, so plain chart-cursor steps are the honest semantics), clamped at the
        map edge. No selection yet -> start on the first deployed block, else the map's middle."""
        if self._selected is None:
            cells = self._census.cells
            self.select(min(cells) if cells else (worldscan.GRID_COLS // 2, worldscan.GRID_ROWS // 2))
            return
        bx = min(worldscan.GRID_COLS - 1, max(0, self._selected[0] + step[0]))
        by = min(worldscan.GRID_ROWS - 1, max(0, self._selected[1] + step[1]))
        if (bx, by) != self._selected:
            self.select((bx, by))


class WorldDoc(QWidget):
    """The World tab: folder picker + Rescan over the :class:`AtlasCanvas`, with a details card for the
    selected block. All state is a :class:`~ff9mapkit.workspace.worldscan.WorldCensus`; all filesystem
    reads happen inside :meth:`refresh` (user-invoked, worker thread) -- never at construction, never on
    tab show."""

    # (census | None, stock grid | None, error | None, the folder listing | None): WorldDoc._read on a worker
    _scan_done = Signal(object, object, object, object)
    _point_done = Signal(object, object, object)   # (the pick it answers, point_info | None, error | None)

    def __init__(self, pal, *, on_setup=None, scale=100, game_path_fn=None, on_teleport=None,
                 drafts_root=None, forest_runner=None, forest_seams=None, on_reload=None,
                 mountain_runner=None, mountain_seams=None, recipe_runner=None, recipe_seams=None,
                 sink_runner=None, sink_seams=None, coast_runner=None, coast_seams=None, beach_runner=None,
                 beach_seams=None, island_runner=None,
                 island_seams=None, transplant_runner=None, transplant_seams=None, river_runner=None,
                 river_seams=None, hill_runner=None, hill_seams=None, prefab_runner=None, prefab_seams=None,
                 prefab_save_runner=None, prefab_save_ask=None, prefab_save_tell=None, terrain_runner=None,
                 terrain_seams=None, landmark_runner=None, landmark_seams=None, fights_runner=None,
                 fights_seams=None, boat_runner=None, boat_seams=None, story_runner=None,
                 story_seams=None, blank_runner=None, blank_ask=None, layout_runner=None, layout_ask=None,
                 layout_open=None, layout_tell=None, minimap_runner=None, mirror_runner=None):
        super().__init__()
        self.pal = pal
        self.on_setup = on_setup
        self._game_path_fn = game_path_fn          # None -> config.find_game_path, resolved at CALL time
        self._scale = scale
        self._census = None
        self._stock_grid = {}                      # the real map's land/sea, once a scan derived it
        self._stock_known = False                  # False = geography unreadable: never claim "free"
        self._selected = None
        self._trees = []
        self._game = None                          # the install the last scan read (the 3D view reads it too)
        self._view3d = None                        # the 3D page: built on the user's first "3D view" click
        self._point = None                         # the 3D pick the strip shows: ((x, y, z), part) or None
        self._point_info = None                    # its facts, once read (world.pointinfo.point_info)
        self._on_teleport = on_teleport            # (x, z) -> None: the shell's dev-checkout harness job, or None
        self._forest = None                        # the forest tool (rung C1): built on the first Forest click
        self._drafts_root = drafts_root            # None -> world.draft.drafts_dir() (tests pin a tmp dir)
        self._forest_runner = forest_runner        # None -> the tool's JobRunner (tests inject one)
        self._forest_seams = forest_seams or {}    # ForestTool's outline_fn / soup_fn / sync (tests, gui_snap)
        self._mountain = None                      # the mountain tool (rung C2): built on the first Mountain click
        self._mountain_runner = mountain_runner    # ...and its seams, as the forest's
        self._mountain_seams = mountain_seams or {}
        self._sink = None                          # the sink tool (rung C5): built on the first Sink click
        self._sink_runner = sink_runner
        self._sink_seams = sink_seams or {}
        self._coast = None                         # the coast tool (rung C5): built on the first Coast click
        self._coast_reopen = False                 # its island edit is open: the card comes back when it closes (C38)
        self._coast_note = False                   # ...it came back: it says the bar's closing note (_on_bar_note)
        self._coast_runner = coast_runner
        self._coast_seams = coast_seams or {}
        self._beach = None                         # the beach tool (rung C42): built on the first Add a beach click
        self._beach_runner = beach_runner
        self._beach_seams = beach_seams or {}
        self._island = None                        # the island tool (rung C5): built on the first Island click
        self._island_runner = island_runner
        self._island_seams = island_seams or {}
        self._transplant = None                    # the transplant tool (rung C5): built on the first Carry click
        self._transplant_runner = transplant_runner
        self._transplant_seams = transplant_seams or {}
        self._river = None                         # the river tool (rung C5): built on the first Move-the-river click
        self._river_runner = river_runner
        self._river_seams = river_seams or {}
        self._hill = None                          # the hill tool (rung 6): built on the first Add-a-hill click
        self._hill_runner = hill_runner
        self._hill_seams = hill_seams or {}
        self._terrain = None                       # the reshape tool: built on the first Reshape-the-ground click
        self._terrain_runner = terrain_runner
        self._terrain_seams = terrain_seams or {}
        self._story = None                         # the story card (rung C28): built on the first Change-with-the-story
        self._story_runner = story_runner
        self._story_seams = story_seams or {}
        self._landmark = None                      # the landmark tool: built on the first Add-a-landmark click
        self._landmark_runner = landmark_runner
        self._landmark_seams = landmark_seams or {}
        self._fights = None                        # the fights tool (rung C40): built on the first Set-the-fights click
        self._handling_ask = None                  # the vehicle-handling dialog's opener (rung C43; a test's seam)
        self._fights_runner = fights_runner
        self._fights_seams = fights_seams or {}
        self._boat = None                          # the boat tool (rung C44): built on the first Add-a-boat click
        self._boat_runner = boat_runner
        self._boat_seams = boat_seams or {}
        self._prefab = None                        # the prefab tool (rung P3): built on the first Add-a-prefab click
        self._prefab_runner = prefab_runner
        self._prefab_seams = prefab_seams or {}
        self._prefab_save_runner = prefab_save_runner   # Save as prefab's job runner (rung P6; a test's seam)
        self._prefab_save_ask = prefab_save_ask         # its dialog (steps, taken) -> choice or None (a test's seam)
        self._prefab_save_tell = prefab_save_tell       # its outcome (ok, title, text); default a message box
        self._prefab_saving = None                      # the save running: its name
        self._recipe = None                        # the recipe bar (rung C3): built with the 3D page
        self._recipe_runner = recipe_runner        # ...its world-fuse runner and its seams (ask, file dialogs)
        self._recipe_seams = recipe_seams or {}
        self._on_reload = on_reload                # (x, z) -> None: the shell's dev-checkout world reload, or None
        self._disc = 1                             # the world shown: 1 (the game's own), or a blank world's 9 (C31)
        self._worlds = []                          # the folder box's worlds (worldscan.world_entries)
        # (folder, disc, BW.status | None, why it could not be read | None): the last scan's read, on its worker
        self._blank_status = None
        self._blank_runner = blank_runner          # world-blank's job runner (a test's seam)
        self._blank_ask = blank_ask                # its confirm dialog (title, text) -> bool (a test's seam)
        # Deploy a world layout (world-fuse of a [[placement]] layout) and Redraw world map (world-minimap): the two
        # folder-wide verbs tutorial 16 sent to the command line. Each a job, its runner a test's seam; the layout's
        # file dialog (-> path | None), its confirm (title, text) -> bool and its report (ok, title, text) too.
        self._layout_runner = layout_runner
        self._layout_ask = layout_ask
        self._layout_open = layout_open
        self._layout_tell = layout_tell
        self._layout_running = False
        self._scan_note = None                     # words the next landed scan puts before its summary (a deploy's)
        self._minimap_runner = minimap_runner
        self._minimap_running = False
        self._mirror_runner = mirror_runner        # Re-mirror to disc 4 (world-mirror): its runner, a test's seam
        self._mirror_running = False
        self._point_done.connect(self._finish_point)
        self._busy = False
        self._next_folder = None                   # a folder picked while a scan ran: scanned when that one lands
        self._blank_running = False                # world-blank is running: the folder box waits, no second start
        self._view3d_drawn = None                  # (what the 3D panel last loaded, the census it read): re-entry
        #                                            reloads when either moved on (a chart-mode rescan or switch)
        self._guide_state = ("scan", "")
        self._ask_name = self._ask_name_dialog     # the modal seam: tests/snaps inject, prod asks
        self._scan_done.connect(self._finish)
        self._stack = QStackedLayout(self)
        self._stack.setContentsMargins(0, 0, 0, 0)
        self._guide_page = self._build_guide(*self._guide_state)
        self._stack.addWidget(self._guide_page)
        self._atlas_page = self._build_atlas()
        self._stack.addWidget(self._atlas_page)
        self._stack.setCurrentWidget(self._guide_page)
        # Esc and Ctrl+Enter on the open card (GUI audit :207): its Close -- Cancel edit while it edits a placed step
        # -- and its Accept, from anywhere in the tab (the map the shape was placed on, the card's own handles). Live
        # only while a card is open (:meth:`_sync_card_keys`), so Esc is never taken from the rest of the tab.
        self._card_keys, self.key_said = [], ""
        for seq, slot in (("Esc", self._key_close_card), ("Ctrl+Return", self._key_accept_card),
                          ("Ctrl+Enter", self._key_accept_card)):
            sc = QShortcut(QKeySequence(seq), self)
            sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            sc.activated.connect(slot)
            sc.setEnabled(False)
            self._card_keys.append(sc)

    # -- the open card's keys (GUI audit :207) --
    def _open_card(self):
        """The carry card open under the 3D view while the author can see it, else None."""
        if not self._mode3d or self._stack.currentWidget() is not self._atlas_page:
            return None
        return next((t for t in self._carry_tools() if not t.isHidden()), None)

    def _sync_card_keys(self):
        on = self._open_card() is not None
        for sc in self._card_keys:
            sc.setEnabled(on)

    def _key_close_card(self):
        """Esc: what the open card's Close (or Cancel edit) does, when it offers it; while the card writes, it waits
        and says so."""
        card = self._open_card()
        if card is None:
            return
        if not card.close_btn.isEnabled():
            self._key_note(f"{card.close_btn.text()} waits: the {card.NOUN} card is still writing (its Accept, "
                           "Promote or Revert promote).")
            return
        card.close_btn.click()

    def _key_accept_card(self):
        """Ctrl+Enter: what the open card's Accept does, when it offers it; else why not, in the status bar."""
        card = self._open_card()
        if card is None:
            return
        btn = card.accept_btn
        if btn.isHidden():
            return
        if not btn.isEnabled():
            why = card.verdict_lbl.text().strip()
            self._key_note(f"Not accepted: the {card.NOUN} card is still writing." if card.writing() else
                           f"Not accepted yet: {why}" if why else
                           f"Not accepted yet: the {card.NOUN} has not passed its check.")
            return
        btn.click()

    def _key_note(self, text):
        """A key that did nothing says why in the window's status bar (a silent key was a dead one)."""
        bar = getattr(self.window(), "statusBar", None)
        if callable(bar):
            bar().showMessage(text, 6000)
        self.key_said = text                       # (the last such word: the fence reads it without a main window)

    # -- pages --
    def _build_guide(self, state, detail):
        """The pre-scan / problem page: one teaching empty-state per situation. Rebuilt per state (and
        per retheme -- the glyph pixmap is palette-tinted at build time)."""
        glyph = icons.Glyph("pin", self.pal["muted"], 46)
        if state == "nogame":
            # The title already carries the finding; the teach line carries only the way out (the
            # first cut prepended the ConfigError text and the snap read "not found" twice).
            teach = "Point the kit at your FF9 install in Setup & health, then scan again."
            acts = [("Open Setup && health…", self.on_setup) if self.on_setup else None,
                    ("Scan again", self.refresh)]           # && -- a lone & is eaten as a mnemonic
            return widgets.empty_state("", "FF9 install not found",
                                       teach=teach, actions=acts, icon_pixmap=glyph)
        if state == "notrees":
            # A first world starts here: a fused layout (an archipelago's [[placement]] toml, tutorial 16) deploys
            # into FF9CustomMap-world and the scan then finds it. It was "deploy one, then rescan" with no way to.
            return widgets.empty_state(
                "", "No worldmap overrides deployed yet",
                # (no install path in the sentence: an unbreakable path wrapped mid-word into five ragged lines)
                teach="A world layout (a .toml of [[placement]] tables, like the continent example) deploys into "
                      f"your game's {LAYOUT_FOLDER} folder: checked first, then written. After that, this tab "
                      "shows it.",
                actions=[("Deploy a world layout…", lambda: self.deploy_layout()), ("Rescan", self.refresh)],
                icon_pixmap=glyph)
        if state == "layout":                      # a world layout deploying from the empty state: its progress
            return widgets.empty_state("", "Deploying a world layout", teach=detail, icon_pixmap=glyph)
        if state == "error":
            return widgets.empty_state("", "The scan failed",
                                       teach=detail or "Unknown error.",
                                       actions=[("Rescan", self.refresh)], icon_pixmap=glyph)
        return widgets.empty_state(                # "scan" -- the front door
            "", "See your custom overworld at a glance",
            teach="Shows the islands and terrain your mods add to the world map. It only reads — "
                  "nothing is written.",
            actions=[("Scan install", self.refresh)], icon_pixmap=glyph)

    def _show_guide(self, state, detail=""):
        self._guide_state = (state, detail)
        old = self._guide_page
        self._guide_page = self._build_guide(state, detail)
        self._stack.addWidget(self._guide_page)
        self._stack.setCurrentWidget(self._guide_page)
        self._stack.removeWidget(old)
        old.deleteLater()

    def _build_atlas(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(10, 8, 10, 10)
        v.setSpacing(8)
        head = QHBoxLayout()
        head.setSpacing(8)
        self.folder_box = QComboBox()
        self.folder_box.setAccessibleName("World mod folder")
        self.folder_box.setToolTip("Which mod folder's worldmap tree the atlas shows.")
        self.folder_box.activated.connect(self._on_folder_pick)
        head.addWidget(self.folder_box)
        self.rescan_btn = QPushButton("Rescan")
        self.rescan_btn.setToolTip("Re-read the deployed overrides from disk (read-only).")
        self.rescan_btn.clicked.connect(self._rescan)
        head.addWidget(self.rescan_btn)
        # Re-mirror to disc 4 (world-mirror): disc 4 reads the world from a copy of its own, and land written outside
        # the tab's own flows (a command, an older kit) can be missing or out of date there. Shown only when the scan
        # says so; the summary beside it names it.
        self.mirror_btn = QPushButton("Re-mirror to disc 4")
        self.mirror_btn.setProperty("role", "quiet")
        self.mirror_btn.setToolTip("Copy this folder's world map changes into the game's disc 4 copy of the world "
                                   "map, so a disc 4 game shows them too (the kit's world-mirror). Relaunch the game "
                                   "to see it.")
        self.mirror_btn.clicked.connect(lambda: self.remirror())
        self.mirror_btn.hide()
        head.addWidget(self.mirror_btn)
        self.summary_lbl = widgets.role_label("", "caption")
        self.summary_lbl.setAccessibleName("Scan summary")
        # WRAPS, never clips or elides: the stale-mirror note at the summary's end is a warning that must
        # stay on the face (test_worlddoc), and the 3D toggle beside it cut it to "rerun wo" at 150%.
        self.summary_lbl.setWordWrap(True)
        head.addWidget(self.summary_lbl, 1)
        # The 3D view (editor rung A0) is a second PAGE over the same census, not a second tab: the
        # details strip below serves both. Quiet tier (the atlas page has no CTA), and NOT checkable: no
        # QPushButton:checked rule exists, so a checked quiet button looks unchecked (snap-caught). The
        # label names the view the click goes TO, so the words always carry the state.
        self._mode3d = False
        self.view3d_btn = QPushButton()
        self.view3d_btn.setProperty("role", "quiet")
        self.view3d_btn.clicked.connect(lambda: self._on_view3d(not self._mode3d))
        self._label_view_btn()
        # What the 3D page draws: the game's whole FolderNames stack (the default: what you will see in game), or
        # only this folder over stock (a scratch folder the game does not load yet). It lives on the 3D page's own
        # bar (handed over when the page is built): in this row it squeezed the wrapped summary into a clip at 150%.
        self.draw_box = QComboBox()
        self.draw_box.addItem("As the game loads it", "stack")
        self.draw_box.addItem("Only this folder", "folder")
        self.draw_box.setAccessibleName("3D view draws")
        self.draw_box.setToolTip("As the game loads it: every folder in Memoria.ini's FolderNames, highest priority "
                                 "first, each file from the first folder holding it. Only this folder: the picked "
                                 "folder over stock, for previewing a folder the game does not load.")
        self.draw_box.activated.connect(lambda _ix: self._load_view3d())
        self.draw_box.hide()
        # THE STORY SWITCH (rung C28): the ground as the story starts, or with every story change made (the cells the
        # story card armed drawn with the ground they switch to). On the 3D page's bar beside the draw box.
        self.story_box = QComboBox()
        self.story_box.addItem("Before the story changes", 1)
        self.story_box.addItem("After the story changes", 2)
        self.story_box.setAccessibleName("3D view story")
        self.story_box.setToolTip("Before: the ground every block shows as the story starts. After: the blocks a "
                                  "story change switches (Change with the story; the custom engine, patch s92) drawn "
                                  "with the ground they switch to, as if every condition held. Stock's own story "
                                  "blocks (Alexandria, Cleyra ...) are drawn as they start either way.")
        self.story_box.activated.connect(lambda _ix: self._load_view3d())
        self.story_box.hide()
        # THE MAP EDITOR'S TOOLS (rungs C1, C2, C5), one menu on the 3D page's bar: five buttons there set the window's
        # floor (1003px at 100%, 1336 at 150%) and crowded the caption out. Each is an action of the menu, the card's
        # own open_*; their tooltips say which verb judges it.
        from PySide6.QtWidgets import QMenu
        self.tools_btn = QPushButton("Edit the map")
        self.tools_btn.setProperty("role", "quiet")
        self.tools_btn.setToolTip("Add a whole prefab landmass, a forest, a mountain, a hill or an island, reshape "
                                  "the ground, add an enterable landmark, set the fights on your land, set how the "
                                  "vehicles handle, add a boat of your own, shape or carry a coast, add a beach, "
                                  "move the river or sink an island: each tool shows where it is lawful and its own "
                                  "world verb judges it.")
        menu = QMenu(self.tools_btn)
        self.tool_actions = {}
        for key, text, tip in (
                ("prefab", "Add a prefab", "Place a whole landmass in one step -- an island with the mountain, forest "
                 "or hill carried onto it, or a walked stock island -- from the prefab catalog: pick it, click open "
                 "ocean; world-prefab holds it to the land its catalog names, and one Undo takes it back."),
                ("forest", "Add forest", "Place a real stock canopy on a deployed island: click where it goes, drag, "
                 "turn and spread it; every world-forest gate judges it."),
                ("mountain", "Add mountain", "Place a real stock rock massif on a deployed island: drag, turn, spread "
                 "and heighten it; every world-mountain gate judges it."),
                ("hill", "Add a hill", "Raise a grass hill on a deployed island: click where it goes, drag it, set "
                 "its height and radius; the flank and peak laws show live, and world-hill judges it."),
                ("island", "Add an island", "Mint a new island on open ocean: click where it goes, drag it, set its "
                 "radius, lobes, height, ground and shape; world-island judges it."),
                ("terrain", "Reshape the ground", "Raise, lower or level the ground under a disc, on any land, stock "
                 "continents included: click the land, set the radius and how much; world-terrain holds every seam "
                 "and judges it."),
                ("story", "Change with the story", "The world changes when the story does: raise, lower or level "
                 "the ground under a disc, remove a block's building or stand another there, or close or open its "
                 "entrance, once a story flag is set (or the story reaches a point). world-terrain --form 2 --when or "
                 "world-forms --building2/--entrance2 --when judges it and arms the blocks, on disc 4 too. Needs the "
                 "custom engine (patches s92, s93)."),
                ("landmark", "Add a landmark", "An enterable place where you click -- a town, a tower, a cave mouth: "
                 "the field it enters, its name on the approach nameplate, a building if you have one. "
                 "world-landmark plans it and says each choice; it is written into the folder itself (not a draft), "
                 "and clicking its cell again offers to remove it."),
                ("fights", "Set the fights", "The random battles on land you made: click it, pick a region's own "
                 "fights on its kind of ground or one battle of your choosing, and how often. world-fights plans it; "
                 "it is written into the folder itself (not a draft) and read at every world load. Needs the Dream "
                 "World IX engine (patch s176)."),
                ("handling", "Vehicle handling…", "How each vehicle moves on the world map -- speed, turning, climb, "
                 "random battles, the ground it goes on, its music: world-handling's laws hold each value where the "
                 "game's own vehicles (and the harness) prove it. Written into the folder's vehicle table itself, not "
                 "a draft, and read at every world-map load."),
                ("boat", "Add a boat", "A boat of your own: click the water where it waits, give it a name for its "
                 "nameplate and, if it comes later in the story, the story flag it waits on. The party boards it "
                 "with Confirm and lands it the game's way, and it waits where they leave it. world-boat plans it; "
                 "it is written into the folder itself (not a draft), one boat per folder (placing it again moves "
                 "it), and shows after a relaunch."),
                ("coast", "Shape a coast", "Morph a real island's coast in place: click a cliff or a beach; only the "
                 "lawful windows and depths are offered, and world-transplant judges it. On an island this draft "
                 "made, push a stretch of its coast out or pull it in: world-island judges the island with it, and "
                 "Accept edits the island's step."),
                ("beach", "Add a beach", "Add a beach to a real coast that has none -- sand, foam and shallow "
                 "water -- where a boat can put in: click a coast; every stretch where one fits is marked, and "
                 "world-transplant judges it. A coast with no foam or shallow-water part of its own gets them "
                 "grafted (the Dream World IX engine, patch s178)."),
                ("transplant", "Carry a coast", "Carry a real coastal block, whole, onto an open-ocean cell: pick "
                 "the donor and the turn, click the cell; world-transplant judges it."),
                ("river", "Move the river", "Move the carried river, whole, to another open-ocean placement: click "
                 "where it goes; world-river --move-from judges it, the old river taken out only once it passes."),
                ("sink", "Sink an island", "Sink a real island into open water: click it; world-sink judges it."),
                ("save_prefab", "Save the draft as a prefab…", "Freeze an island (or carried coast) in the draft and "
                 "the relief on it as a prefab of your own: world-prefab --save builds it outside the install, holds "
                 "it to itself at two sites and measures its turns; Add a prefab then offers it.")):
            act = menu.addAction(text)
            act.setToolTip(tip)
            act.triggered.connect(lambda _c=False, k=key: getattr(self, f"open_{k}")())
            self.tool_actions[key] = act
        # Redraw world map (world-minimap): the big in-game map is a picture of its own, so new land shows on it only
        # once this draws the folder's land onto it. The menu's last item, after a Promote's tools: as a button of its
        # own on the bar it raised the window's floor 1225 -> 1439px at 150% (gui_snap world:3d, measured), the very
        # cost this menu exists to avoid. Not a card, so not in tool_actions (the blank-world gating reads those).
        menu.addSeparator()
        self.minimap_act = menu.addAction("Redraw world map")
        self.minimap_act.setToolTip("Draw this folder's land onto the in-game world map picture (and take off land it "
                                    "removed), so the map you open in game shows it. world-minimap; relaunch the game "
                                    "to see it. Run it again whenever land is added or removed.")
        self.minimap_act.triggered.connect(lambda _c=False: self.redraw_minimap())
        menu.setToolTipsVisible(True)
        self.tools_btn.setMenu(menu)
        self.tools_btn.hide()
        head.addWidget(self.view3d_btn)
        v.addLayout(head)
        self.canvas = AtlasCanvas(self.pal, on_select=self._on_select,
                                  on_name=self._name_landmass, scale=self._scale)
        self._views = QStackedLayout()
        self._views.setContentsMargins(0, 0, 0, 0)
        self._views.addWidget(self.canvas)
        views_host = QWidget()
        views_host.setLayout(self._views)
        v.addWidget(views_host, 1)
        self._forest_slot = QVBoxLayout()          # the carry cards' place: under the view, over the strip
        self._forest_slot.setContentsMargins(0, 0, 0, 0)
        v.addLayout(self._forest_slot)
        self._legend_host = QWidget()
        self._legend_lay = QHBoxLayout(self._legend_host)
        self._legend_lay.setContentsMargins(2, 0, 2, 0)
        self._legend_lay.setSpacing(10)
        self._fill_legend()
        v.addWidget(self._legend_host)
        # The details STRIP, not a tall kv card: the first snap round measured the six-row card
        # squeezing the canvas to ~290px and the whole atlas to 12px cells -- on this surface the
        # CHART is the document and the details are its caption.
        strip = widgets.card()
        sh = QHBoxLayout(strip)
        sh.setContentsMargins(14, 10, 14, 10)
        sh.setSpacing(12)
        left = QVBoxLayout()
        left.setSpacing(2)
        trow = QHBoxLayout()
        trow.setSpacing(8)
        self.sel_title = widgets.role_label("No block selected", "cardtitle")
        self.sel_title.setAccessibleName("Selected block")
        trow.addWidget(self.sel_title)
        self.sel_chip = widgets.status_chip("", "info")
        self.sel_chip.hide()
        trow.addWidget(self.sel_chip)
        trow.addStretch(1)
        left.addLayout(trow)
        self.sel_facts = widgets.role_label("Click a block on the atlas — or arrow-key through them.",
                                            "caption")
        self.sel_facts.setWordWrap(True)
        self.sel_facts.setAccessibleName("Selected block facts")
        self.sel_parts = widgets.role_label("", "caption")
        self.sel_parts.setWordWrap(True)
        self.sel_parts.setAccessibleName("Selected block parts")
        # A picked point's PROBLEMS ("Warning: ..." lines, pointinfo.is_warning) get a line of their own, between the
        # facts and the parts: it wears the warn state -- the alert mark and the warn ink (widgets.set_state) -- while
        # the parts line under it (other sheets, files, ledger, landmark) keeps the caption's ink. When the whole parts
        # line took the state, those plain facts were drawn in warn ink after the mark and read as the warning itself
        # (no-emoji pass, row C4 review). Put away whenever the point has no problem, and for every block selection.
        self.sel_warn = widgets.role_label("", "caption")
        self.sel_warn.setWordWrap(True)
        self.sel_warn.setAccessibleName("Selected point warnings")
        self.sel_warn.hide()
        # Naming a landmass had one door, the double-click (GUI audit :217): this button, and Return / F2 on the atlas,
        # are the others. Beside the two fact lines, which wrap: in the title row (a title that never wraps) it raised
        # the window's floor 885 -> 934px at 100% and 1073 -> 1224 at 150% (gui_snap world:atlas, measured); here it
        # raises neither the floor nor the strip's height. On the chart it is never hidden (disabled, saying why, where
        # no name can go): the strip keeps one height across every selection, so the chart's fit holds. The 3D page
        # puts it away (_on_view3d).
        self.name_btn = QPushButton("Name landmass…")
        self.name_btn.setProperty("role", "quiet")
        self.name_btn.setAccessibleName("Name landmass")
        self.name_btn.clicked.connect(lambda: self._name_landmass(self._selected))
        self._sync_name_btn()
        frow = QHBoxLayout()
        frow.setSpacing(8)
        lines = QVBoxLayout()
        lines.setSpacing(2)
        lines.addWidget(self.sel_facts)
        lines.addWidget(self.sel_warn)
        lines.addWidget(self.sel_parts)
        frow.addLayout(lines, 1)
        frow.addWidget(self.name_btn, 0, Qt.AlignmentFlag.AlignBottom)
        left.addLayout(frow)
        sh.addLayout(left, 1)
        brow = QVBoxLayout()
        brow.setSpacing(6)
        self.copy_btn = QPushButton("Copy centre coords")
        self.copy_btn.setToolTip("Copy the block-centre world x z — paste into the debug menu's "
                                 "overworld teleport (~ → Go → Teleport on the map).")
        self.copy_btn.clicked.connect(self._copy_coords)
        self.copy_btn.setEnabled(False)
        brow.addWidget(self.copy_btn)
        self.open_btn = QPushButton("Open block folder")
        self.open_btn.setProperty("role", "quiet")
        self.open_btn.setToolTip("Show this block's override files in Explorer.")
        self.open_btn.clicked.connect(self._open_folder)
        self.open_btn.setEnabled(False)
        brow.addWidget(self.open_btn)
        # The siting ENHANCEMENT: on a clean open-ocean block (stock says no geometry, this folder
        # says no overrides) the strip offers Edit the map ▸ Add an island, its shape put on exactly that
        # block (it was a paste-ready world-island command: a terminal a newcomer never opens). Quiet tier, and it REPLACES the folder button (an empty block never has a folder)
        # rather than stacking under it -- a strip that grows on selection shrinks the canvas out
        # from under its own fit (snap-caught: scrollbars + a clipped bottom row).
        self.site_btn = QPushButton("Add an island here")
        self.site_btn.setProperty("role", "quiet")
        self.site_btn.setToolTip("Open Edit the map ▸ Add an island in the 3D view, its island placed on this "
                                 "open-ocean block: shape it there, and Accept writes it to a draft.")
        self.site_btn.clicked.connect(self._add_island_here)
        self.site_btn.hide()
        brow.addWidget(self.site_btn)
        # The 3D pick's second-slot button (the same one-slot swap): move the running game's party to the
        # picked point. Dev checkout only -- the shell passes on_teleport only when tools/world_teleport.py
        # (the harness) is there, and the button never shows without it.
        self.teleport_btn = QPushButton("Teleport game here")
        self.teleport_btn.setProperty("role", "quiet")
        self.teleport_btn.setToolTip("Move the party in the running game to this point (the debug menu's overworld "
                                     "teleport, sent through the test harness; the game must be on the world map).")
        self.teleport_btn.clicked.connect(self._teleport)
        self.teleport_btn.hide()
        brow.addWidget(self.teleport_btn)
        sh.addLayout(brow)
        v.addWidget(strip)
        self._strip = strip
        return page

    def _fill_legend(self):
        """The fill encoding as a WIDGET row, not scene content: the first snap round photographed the
        in-scene legend as mush at fit zoom -- a legend that teaches the canvas must not need the
        canvas's zoom to read (the map's screen-fixed-hint law, applied to the key)."""
        from PySide6.QtGui import QPixmap
        while self._legend_lay.count():
            it = self._legend_lay.takeAt(0)
            if it.widget() is not None:
                it.widget().deleteLater()

        def dot(fill, ring, ring_w=1):
            pm = QPixmap(11, 11)
            pm.fill(Qt.GlobalColor.transparent)
            p = QPainter(pm)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(QColor(ring), ring_w))
            p.setBrush(QBrush(fill) if fill is not None else QBrush(Qt.BrushStyle.NoBrush))
            p.drawRoundedRect(QRectF(1, 1, 9, 9), 2.5, 2.5)
            p.end()
            lab = QLabel()
            lab.setPixmap(pm)
            lab.setAccessibleName("")                       # decorative; the caption beside it speaks
            return lab

        def cap(text):
            lab = widgets.role_label(text, "caption")
            return lab

        self._legend_lay.addWidget(dot(self.canvas.stock_fill(), self.pal["border"]))
        self._legend_lay.addWidget(cap("stock land"))
        for kind, label in (("land", "your land"), ("water", "water carry"), ("stub", "stub only")):
            self._legend_lay.addWidget(dot(self.canvas._kind_fill(kind), self.pal["border"]))
            self._legend_lay.addWidget(cap(label))
        self._legend_lay.addWidget(dot(None, self.pal["warn"], 2))
        self._legend_lay.addWidget(cap("disc 4 copy out of date"))
        self._legend_lay.addWidget(cap("▪ buildings · ◦ donor cell"))
        self._legend_lay.addStretch(1)

    # -- shell hooks --
    def crumb_label(self):
        if self._census is not None:
            return f"World — {self._census.root.name}"
        return "World"

    def set_scale(self, pct):
        self._scale = pct
        if hasattr(self, "canvas"):
            self.canvas.set_scale(pct)
        if self._view3d is not None:
            self._view3d.set_scale(pct)

    def retheme(self, pal):
        self.pal = pal
        if hasattr(self, "canvas"):
            self.canvas.retheme(pal)
            self._fill_legend()                    # the swatch pixmaps are palette-baked at build time
        if self._view3d is not None:
            self._view3d.retheme(pal)
        for tool in self._carry_tools():
            tool.retheme(pal)
        if self._recipe is not None:
            self._recipe.retheme(pal)
        if self._stack.currentWidget() is self._guide_page:
            self._show_guide(*self._guide_state)   # rebuild: the glyph pixmap is palette-tinted

    # -- the scan --
    def _rescan(self):
        """The Rescan button: re-read the folder AND every cell the 3D view drew (its memo trusts files' times)."""
        if self._view3d is not None:
            self._view3d.forget_cells()
        self.refresh()

    def refresh(self, *, sync=False, folder=None):
        """Scan (or rescan) the deployed worldmap tree. The game path resolves on the GUI thread; everything that
        reads the mod folders runs on a worker: which folders hold a world tree, the worlds each one offers (a blank
        world's status reads every folder's DictionaryPatch, O(folders²)), the census and the stock grid. Those reads
        ran on the window's thread, and a refused one (an ACL-denied DictionaryPatch) raised out of the slot with
        nothing said (GUI audit :163); now it lands in the error guide like any failed scan. ``sync=True`` is the
        deterministic test/snap lane. Never called by the shell -- every invocation is a user gesture."""
        if self._busy and folder is not None:      # a pick while a scan runs: the newest one runs when it lands. It
            self._next_folder = folder             # was dropped, and the scan painted the old folder under a combo
            return                                 # naming the new one, whose Accept and Copy then acted on the old
        if self._busy or self._held() or self._cards_write():
            return                                 # (a draft the recipe bar holds, a card writing: the folder waits)
        fn = self._game_path_fn or config.find_game_path
        try:
            game = fn()
        except config.ConfigError as e:
            self._show_guide("nogame", str(e))
            return
        self._game = game
        want = folder if not isinstance(folder, Path) else (folder, 1)
        if want is None and self.folder_box.currentIndex() >= 0:
            want = self.folder_box.currentData()
        ix = self.world_index(want) if want is not None else -1
        if ix >= 0:                                # the box names the world being scanned (the list itself is read
            self.folder_box.blockSignals(True)     # again by the worker, and refilled when the scan lands)
            self.folder_box.setCurrentIndex(ix)
            self.folder_box.blockSignals(False)
        self._busy = True
        self.rescan_btn.setEnabled(False)
        self.rescan_btn.setText("Scanning…")
        if sync:
            self._finish(*self._read(game, want))
            return
        threading.Thread(target=self._worker, args=(game, want), daemon=True).start()

    @staticmethod
    def _read(game, want):
        """Everything a scan reads, off the window's thread: ``(census, stock, error, listing)``. ``listing`` holds
        the folders with a world tree, the worlds the box offers, the one scanned (``want`` when the box still offers
        it, else the first) and, on a blank world, its status for the summary and Show in game (``blank``), or the
        words of why it could not be read (``blank_error``: the window never reads it again on its own thread); an
        error (any: a refused read included) comes back as words for the error guide, with no listing."""
        from ..world import blankworld as BW
        try:
            trees = worldscan.find_world_trees(game)
            if not trees:
                return None, None, None, {"game": game, "trees": []}
            worlds = worldscan.world_entries(game, trees)
            keys = [(Path(p), d) for p, d, _label in worlds if d != "new"]
            target = want if want in keys else keys[0]
            census = worldscan.scan_tree(target[0], target[1])
            # The stock geography rides the same worker: first-ever call reads a p0data bundle
            # (seconds), every later call is one cached JSON. None = underivable -> no layer.
            # A blank world has no stock land: every cell is open sea (rung C31).
            stock = worldscan.stock_context(game) if target[1] == 1 else {}
            blank = blank_error = None
            if target[1] != 1:
                try:
                    blank = BW.status(game, target[0].name)
                except Exception as e:             # noqa: BLE001 -- a summary never fails the scan
                    blank_error = str(e) or type(e).__name__
        except Exception as e:                     # noqa: BLE001 -- surfaced on the GUI thread
            return None, None, str(e), None
        return census, stock, None, {"game": game, "trees": trees, "worlds": worlds, "target": target,
                                     "blank": blank, "blank_error": blank_error}

    def _worker(self, game, want):
        out = self._read(game, want)
        try:
            self._scan_done.emit(*out)             # RuntimeError-guarded: the doc may be dead
        except RuntimeError:
            pass

    def _take_listing(self, listing) -> bool:
        """A landed scan's folder list into the box, and the world it scanned made the shown one (its cards forget
        their per-world reads when the world moved). False when no folder holds a world tree: the guide says so."""
        self._trees = listing["trees"]
        if not self._trees:
            self._show_guide("notrees", str(listing["game"]))
            return False
        self._worlds = listing["worlds"]
        target = listing["target"]
        self.folder_box.blockSignals(True)
        self.folder_box.clear()
        for p, d, label in self._worlds:
            self.folder_box.addItem(label, (Path(p), d))
        self.folder_box.setCurrentIndex(self.world_index(target))
        self.folder_box.blockSignals(False)
        world_moved = target[1] != self._disc
        self._disc = target[1]
        if world_moved:
            for tool in self._carry_tools():       # (its per-world reads: stock land, occupancy, outlines)
                tool.world_changed()
        self._blank_status = (Path(target[0]), target[1], listing.get("blank"), listing.get("blank_error"))
        return True

    def _finish(self, census, stock, err, listing=None):
        for tool in self._carry_tools():           # a card writing as the scan lands ends in the folder AND the
            tool.finish_writes()                   # world it wrote: waited in _paint, after _take_listing moved
        #                                            _disc, an Accept wrote one draft and sought its step in the new
        #                                            world's (fourth round; review of the merged batch 7)
        self._busy = False
        self.rescan_btn.setEnabled(not self._held() and not self._cards_write())
        self.rescan_btn.setText("Rescan")
        self._blank_status = None                  # (a scan's own read of its blank world, set by its listing)
        if listing is None or self._take_listing(listing):
            self._paint(census, stock, err)
        nxt, self._next_folder = self._next_folder, None
        if nxt is not None:                        # a folder picked while this scan ran: its scan now (refresh puts
            self.refresh(folder=nxt)               # the combo on it; refused -- a held draft -- it stays on the painted)

    def _show_painted(self):
        """Put the folder box on the world the atlas shows (it may name a pick still waiting for its scan)."""
        if self._census is None:
            return
        # the PAINTED world's key, from the census: the box may name a pick whose scan is still running (refresh puts
        # it there when the scan starts; the box, self._disc and the census move together only when a scan lands)
        ix = self.world_index((Path(self._census.root), self._census.disc))
        if ix >= 0:
            self.folder_box.blockSignals(True)
            self.folder_box.setCurrentIndex(ix)
            self.folder_box.blockSignals(False)

    def _paint(self, census, stock, err):
        if err is not None:
            self._show_guide("error", err)
            return
        self._census = census                      # (a card's write ended in _finish, before the world moved)
        self._show_painted()
        self._stock_grid = stock or {}
        self._stock_known = stock is not None
        self._stack.setCurrentWidget(self._atlas_page)
        self.canvas.set_census(census, stock)
        self._sync_world_tools()
        n = len(census.cells)
        self.mirror_btn.setVisible(census.disc == 1 and n > 0 and (not census.has_disc4 or bool(census.stale_cells)))
        blank_warn = "warn" if census.disc != 1 and self._blank_trouble() else ""
        if n == 0 and census.disc != 1:
            self._say_summary(f"{self._blank_words()}: open sea. Add an island in the 3D view.", blank_warn)
        elif n == 0:
            self._say_summary("No Block[x][y] overrides in this folder.")
        else:
            stale = len(census.stale_cells)
            mirror_warn = ""                       # a disc-4 game that would not see these blocks: the mark says it
            if census.disc != 1:                   # a blank world (rung C31): no mirror; its registration instead
                mirror = None                      # (rung C33: "its land under Disc9" wrapped the summary to five
                #                                    lines at 150% and clipped a relief card's verdict to one)
            elif not census.has_disc4:
                mirror, mirror_warn = "no disc 4 copy of the world map: Re-mirror to disc 4 adds it", "warn"
            elif stale:
                mirror, mirror_warn = (f"the disc 4 copy of the world map is out of date for {stale} "
                                       f"block{'s' if stale != 1 else ''}: Re-mirror to disc 4 updates it"), "warn"
            else:
                mirror = "disc 4 copy current"
            bits = [f"{n} blocks", f"{census.landmasses} landmass{'es' if census.landmasses != 1 else ''}",
                    _fmt_bytes(census.total_bytes)] + ([mirror] if mirror else [])
            if census.strays:
                bits.append(f"{len(census.strays)} stray files")
            if census.disc != 1:
                bits.insert(0, self._blank_words())
            self._say_summary(" · ".join(bits), blank_warn or mirror_warn)
        note, self._scan_note = self._scan_note, None    # a job's outcome the scan it asked for must not wipe
        if note:
            self._say_summary(f"{note} {self.summary_lbl.text()}", self.summary_lbl.property("state") or "")
        self._on_select(self._selected)            # re-derive the strip: the block may have changed
        #                                            class (deployed <-> empty) across the rescan
        for tool in self._carry_tools():
            if not tool.isHidden():
                tool.close_tool()                  # its folder may have changed under it
        for tool in self._carry_tools():           # ...and every card, open or not, forgets its per-folder reads
            tool.island_changed()                  # (block holders, where the river is: review of the C12 fixes)
        if self._recipe is not None:
            self._recipe.refresh()                 # ...and the draft the bar reads with it
        self._sync_draw_box()
        if self._mode3d:                           # a rescan (or a new folder) re-reads the 3D page too
            self._load_view3d()
            if self._recipe is not None:
                self._recipe.settle()              # the folder shown may owe its game a promote (rung C19)

    # -- the 3D page --
    def _render_site(self):
        """``(RenderSite, caption)`` for the 3D page (:meth:`_folder_site`), and THE STORY SWITCH (rung C28): After
        draws the blocks a story change switches with the ground they switch to (``RenderSite.form`` 2), and says so."""
        site, caption = self._folder_site()
        if self.story_box.currentData() == 2 and self._disc == 1:     # (a blank world has no story forms: C31)
            import dataclasses
            site = dataclasses.replace(site, form=2)
            caption += (" After the story changes: blocks a story change switches are drawn with the ground they "
                        "switch to.")              # (still plain: the switch on the bar says After while a card folds it)
        return site, caption

    def _folder_site(self):
        """``(RenderSite, caption)`` for the 3D page: the game's FolderNames stack, or this folder over stock. Sets
        ``_caption_plain`` when the caption only restates the stack the draw box names (no warning in it): only then
        may an open carry card fold it away."""
        self._caption_plain = False
        self._caption_state = ""                   # "warn": the caption names a folder the game does not load
        from ..world import mesh as M
        from ..world import render as R
        cells = tuple((bx, by) for by in range(M.GRID_ROWS) for bx in range(M.GRID_COLS))
        here = self._census.root.name
        disc = self._disc                          # a blank world draws its own Disc9 over open sea (rung C31)
        one = R.RenderSite(cells=cells, disc=disc, game=self._game, mod_root=self._census.root)
        mode = self.draw_box.currentData()
        draft = self._draft() if mode == "draft" else None
        if draft is not None:
            stack = R.game_stack(self._game)
            if stack is None:
                return (R.RenderSite(cells=cells, disc=disc, game=self._game, mod_root=draft),
                        f"Drawn: only the draft of {here} over stock (Memoria.ini could not be read). The game "
                        "does not load the draft.")
            names = [p.name for p in stack]
            roots = [draft if p.name == here else p for p in stack] if here in names else [draft] + list(stack)
            order = " › ".join((f"the draft of {here}" if p == draft else p.name) for p in roots)
            self._caption_plain = True
            return (R.RenderSite(cells=cells, disc=disc, game=self._game, stack=tuple(roots)),
                    f"Drawn with your draft in place of {here}: {order} › stock. The game does not load the draft.")
        if mode == "folder":
            return one, (f"Drawn: only {here} over stock. The game reads every folder in Memoria.ini's "
                         "FolderNames, so a block another folder overrides looks different in game; a picked "
                         "point says where.")
        stack = R.game_stack(self._game)
        if stack is None:
            return one, (f"Memoria.ini could not be read, so this draws only {here} over stock, not the "
                         "game's folder order.")
        names = [p.name for p in stack]
        cap = "Drawn as the game loads it, first folder first: " + " › ".join(names + ["stock"])
        if here not in names:                      # (the caption wears the alert mark: _caption_state)
            cap += (f". {here} is not in FolderNames, so the game does not load it and neither does this "
                    "view; choose Only this folder to see it.")
            self._caption_state = "warn"
        else:
            self._caption_plain = True
        return R.RenderSite(cells=cells, disc=disc, game=self._game, stack=stack), cap

    def _draft(self):
        """The shown world's draft (``world.draft``; a blank world's is its own), or None."""
        if self._census is None:
            return None
        from ..world import draft as D
        p = D.draft_path(self._census.root, root=self._drafts_root, disc=self._disc)
        return p if D.is_draft(p) else None

    def _sync_draw_box(self):
        """Offer "With the draft" exactly while the shown folder has one."""
        have = self._draft() is not None
        ix = self.draw_box.findData("draft")
        if have and ix < 0:
            self.draw_box.insertItem(1, "With the draft", "draft")
        elif not have and ix >= 0:
            if self.draw_box.currentIndex() == ix:
                self.draw_box.setCurrentIndex(0)
            self.draw_box.removeItem(ix)

    def _carry_tools(self):
        return [t for t in (self._forest, self._mountain, self._hill, self._sink, self._coast, self._beach,
                            self._island, self._transplant, self._river, self._prefab, self._terrain, self._story,
                            self._landmark, self._fights, self._boat)
                if t is not None]

    def _open_carry(self, which, *, sync=False, edit=False):
        """The 3D view first (the tools work on it), then that tool's card under it; one card at a time, and the
        ghost's drag goes to the open one. While the recipe bar holds the draft (an edit open, its steps going back,
        an in-game step's chain) no card opens but the edit's own (``edit``): another closed the editing card, whose
        cancel started the promote back under the new card, or wrote the draft under the open edit -- a Discard
        deleted the draft and what the game was owed (review of the C19 fixes, third round)."""
        if self._census is None or self._chain_writes() or (self._held() and not edit) or self._aside():
            return None
        if self._disc != 1 and which not in BLANK_TOOLS:
            return None                            # not on a blank world yet (rung C31): the menu says so
        if not self._mode3d:
            self._on_view3d(True, sync=sync)
        tool = getattr(self, f"_{which}")
        if tool is None:
            if which == "forest":
                from .worldforest import ForestTool as Tool
            elif which == "sink":
                from .worldsink import SinkTool as Tool
            elif which == "coast":
                from .worldcoast import CoastTool as Tool
            elif which == "beach":
                from .worldbeach import BeachTool as Tool
            elif which == "island":
                from .worldisland import IslandTool as Tool
            elif which == "transplant":
                from .worldtransplant import TransplantTool as Tool
            elif which == "river":
                from .worldriver import RiverTool as Tool
            elif which == "hill":
                from .worldhill import HillTool as Tool
            elif which == "prefab":
                from .worldprefab import PrefabTool as Tool
            elif which == "terrain":
                from .worldterrain import TerrainTool as Tool
            elif which == "story":
                from .worldstory import StoryTool as Tool
            elif which == "landmark":
                from .worldlandmark import LandmarkTool as Tool
            elif which == "fights":
                from .worldfights import FightsTool as Tool
            elif which == "boat":
                from .worldboat import BoatTool as Tool
            else:
                from .worldmountain import MountainTool as Tool
            # the coast card writes a minted island's stretch as an edit of the island's step (rung C38): the bar's
            seams = dict(getattr(self, f"_{which}_seams"))        # lift and put-back, through the tab
            if which == "coast":
                seams.setdefault("edit_island_fn", self._coast_edit_island)
            seams.setdefault("hold_fn", self._card_hold)          # a card's write holds the draft, asked live at the
            seams.setdefault("release_fn", self._card_let_go)     # write (GUI audit :100, review)
            tool = Tool(self.pal, self._view3d, game_fn=lambda: self._game, source_fn=lambda: self._census.root,
                        on_changed=self._draft_changed, runner=getattr(self, f"_{which}_runner"),
                        drafts_root=self._drafts_root,
                        on_reload=self._card_reload if self._on_reload is not None else None,
                        disc_fn=lambda: self._disc, **seams)
            setattr(self, f"_{which}", tool)
            self._forest_slot.addWidget(tool)
            tool.opened.connect(lambda _on: (self._sync_card_room(), self._sync_card_keys()))
            tool.writing_changed.connect(lambda _on: self._sync_locks())
            self._view3d.ghost_moved.connect(lambda x, z, t=tool: t.drag_to(x, z) if not t.isHidden() else None)
            self._view3d.ghost_dropped.connect(lambda x, z, t=tool: t.drop_at(x, z) if not t.isHidden() else None)
        for other in self._carry_tools():
            if other is not tool and not other.isHidden():
                other.close_tool()
        tool.open_tool()
        return tool

    def _sync_card_room(self):
        """While a carry card is open the page makes room for it: card and strip together floored the page at 931px
        tall at 150% (984 with the mountain's second row), so in a 1280x850 window the card's verdict and draft line
        were clipped. The block strip goes (a click places the shape, and the card speaks for it), the 3D view's
        floor drops to ``CARD_VIEW_FLOOR`` so the view gives way before the card's words do, and a PLAIN caption
        folds (the draw box names the stack and the card's draft line names the draft; a caption carrying a warning
        stays). The room is for the recipe bar above the cards too (rung C3). Close restores all three."""
        open_ = any(not t.isHidden() for t in self._carry_tools())
        self._strip.setVisible(not open_)
        if self._view3d is not None:
            self._view3d.set_view_floor(CARD_VIEW_FLOOR if open_ else None)
            self._view3d.fold_caption(open_ and getattr(self, "_caption_plain", False))

    def open_forest(self, *, sync=False):
        """The Forest button."""
        return self._open_carry("forest", sync=sync)

    def open_mountain(self, *, sync=False):
        """The Mountain button."""
        return self._open_carry("mountain", sync=sync)

    def open_sink(self, *, sync=False):
        """The Sink button."""
        return self._open_carry("sink", sync=sync)

    def open_coast(self, *, sync=False):
        """The Coast button."""
        return self._open_carry("coast", sync=sync)

    def open_beach(self, *, sync=False):
        """The Add-a-beach menu entry (rung C42)."""
        return self._open_carry("beach", sync=sync)

    def open_island(self, *, sync=False):
        """The Island button."""
        return self._open_carry("island", sync=sync)

    def open_transplant(self, *, sync=False):
        """The Carry-a-coast menu entry."""
        return self._open_carry("transplant", sync=sync)

    def open_hill(self, *, sync=False):
        """The Add-a-hill menu entry."""
        return self._open_carry("hill", sync=sync)

    def open_prefab(self, *, sync=False):
        """The Add-a-prefab menu entry."""
        return self._open_carry("prefab", sync=sync)

    def open_terrain(self, *, sync=False):
        """The Reshape-the-ground menu entry."""
        return self._open_carry("terrain", sync=sync)

    def open_story(self, *, sync=False):
        """The Change-with-the-story menu entry. The card edits the ground the blocks switch TO, so the view turns
        to After first (and says so in its caption)."""
        if self.story_box.currentData() != 2 and self._census is not None and not self._chain_writes():
            self.story_box.setCurrentIndex(self.story_box.findData(2))
            if self._view3d is not None:
                self._load_view3d(sync=sync)
        return self._open_carry("story", sync=sync)

    def open_landmark(self, *, sync=False):
        """The Add-a-landmark menu entry."""
        return self._open_carry("landmark", sync=sync)

    def open_fights(self, *, sync=False):
        """The Set-the-fights menu entry (rung C40)."""
        return self._open_carry("fights", sync=sync)

    def open_boat(self, *, sync=False):
        """The Add-a-boat menu entry (rung C44)."""
        return self._open_carry("boat", sync=sync)

    def open_handling(self):
        """The Vehicle-handling menu entry (rung C43): the folder's vehicle table in a dialog (not a draft: it writes
        the folder itself, through its own buttons). Returns the dialog's result, or None with nothing to edit."""
        root = getattr(self._census, "root", None) if self._census is not None else None
        if root is None or self._game is None:
            self._prefab_note("Vehicle handling needs a world folder read first.", "warn")
            return None
        from .worldhandling import ask_handling
        return (self._handling_ask or ask_handling)(self, root, self._game)

    def open_river(self, *, sync=False):
        """The Move-the-river menu entry."""
        return self._open_carry("river", sync=sync)

    # -- Save as prefab (rung P6) --
    def open_save_prefab(self):
        """The Save-the-draft-as-a-prefab menu entry: the dialog on the draft's steps, then ``world-prefab --save`` as a
        job (the draft is only read). Returns the argv started, or None."""
        from .worldprefabsave import ask_save, nothing_to_save, save_argv
        bar = self._recipe
        if bar is None or self._prefab_saving is not None:
            return None
        d, steps = bar.draft(), bar.steps()
        why = nothing_to_save(steps if d is not None else ())    # (an island the coast card shaped says so: rung C38)
        if why:
            self._prefab_note(why, "warn")
            return None
        from ..world import prefab as PF
        try:
            taken = {p["name"] for p in PF.load_catalog()}
        except ValueError as e:
            self._prefab_note(f"Your prefab catalog does not read: {e}", "error")
            return None
        val = (self._prefab_save_ask or ask_save)(self, steps, taken)
        if not val:
            return None
        import tempfile
        from pathlib import Path
        from .worldforest import JobRunner, kit_cwd
        report = Path(tempfile.mkdtemp(prefix="ff9-prefab-save-")) / "verdict.json"
        argv = save_argv(self._game, d, val["name"], val["picked"], note=val["note"], turns=val["turns"],
                         report=report)
        if self._prefab_save_runner is None:
            self._prefab_save_runner = JobRunner()
        self._prefab_saving = val["name"]
        from .worldprefabsave import SAVE_TIME
        self._prefab_note(f"Saving {val['name']} as a prefab: {SAVE_TIME}.", "")
        act = self.tool_actions.get("save_prefab")
        if act is not None:                             # (a second click is not silent: the entry says why)
            act.setText(f"Saving {val['name']} as a prefab…")
            act.setEnabled(False)
        self._prefab_save_runner.start(argv, kit_cwd(),
                                       lambda code, text: self._prefab_saved(val, report, code, text))
        return argv

    def _prefab_note(self, text, state):
        if self._recipe is not None:
            widgets.set_state(self._recipe.status_lbl, state)
            self._recipe.status_lbl.setText(text)

    def _prefab_tell(self, ok, title, text):
        if self._prefab_save_tell is not None:
            self._prefab_save_tell(ok, title, text)
            return
        from PySide6.QtWidgets import QMessageBox
        (QMessageBox.information if ok else QMessageBox.warning)(self, title, text)

    def _prefab_saved(self, val, report, code, text):
        import json
        self._prefab_saving = None
        act = self.tool_actions.get("save_prefab")
        if act is not None:
            act.setText("Save the draft as a prefab…")
            act.setEnabled(self._disc == 1 or "save_prefab" in BLANK_TOOLS)   # (a blank world too: rung C34)
        try:
            v = json.loads(report.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            v = None
        if code != 0 or not v or v.get("refused"):
            why = ((v or {}).get("refused") or {}).get("message") or (
                [ln for ln in text.splitlines() if ln.strip()][-1:] or [f"exit code {code}"])[0]
            self._prefab_note(f"Not saved as a prefab: {why}", "error")
            self._prefab_tell(False, "Not saved as a prefab", f"{val['name']} was not saved: {why}")
            return
        turns = ", ".join(str(t) for t in v.get("turns") or [0])
        said = (f"Saved {v['name']} as a prefab ({len(v.get('footprint') or ())} blocks, turns {turns}): "
                f"Add a prefab offers it, marked new until you walk it in game.")
        self._prefab_note(said, "ok")
        self._prefab_tell(True, "Saved as a prefab", said)
        if self._prefab is not None:
            self._prefab.reload_catalog()

    # -- a placed step (rung C9) --
    EDIT_CARDS = {"forest": "forest", "mountain": "mountain", "hill": "hill", "island": "island",
                  "transplant": "transplant", "sink": "sink", "morph": "coast", "beach": "beach",
                  "river": "river", "prefab": "prefab", "terrain": "terrain",
                  "building2": "story", "entrance2": "story"}   # a table -> the card on its rows

    def _mark_step(self, step):
        """Mark the picked step's place on the view (a pin at its anchor), or clear the mark; a card's own drawing
        is never overwritten."""
        if self._view3d is None or any(not t.isHidden() for t in self._carry_tools()):
            return
        from ..world import recipe as RC
        pt = None if step is None else RC.anchor(step.get("row") or {})
        if pt is None:
            self._view3d.set_overlays([])
            return
        from .worldforest import _rgb
        from .worldview3d import ground_y, pin_tris
        packed = self._view3d.view.packed if self._view3d.view is not None else None
        y = ground_y(packed, *pt) if packed is not None else None
        self._view3d.set_overlays([(pin_tris((pt[0], 0.0 if y is None else y, pt[1]), STEP_MARK_H, w_frac=0.14),
                                    _rgb(self.pal["accent"]), 1.0, False)])

    def _edit_step(self, row, label):
        """The recipe bar lifted a placed step out of the draft: open its card on the step's row."""
        which = self.EDIT_CARDS.get(row.get("table"))
        if which == "terrain" and int(row.get("form", 1)) == 2:
            which = "story"                        # a story stamp is a [[terrain]] row with form = 2 (rung C28)
        if which == "island" and row.get("coast_edits"):
            which = "coast"                        # an island whose coast is shaped: the coast card says it (C38)
        if which == "story" and self.story_box.currentData() != 2:
            self.story_box.setCurrentIndex(self.story_box.findData(2))
            self._load_view3d()
        tool = self._open_carry(which, edit=True) if which else None
        if tool is None:
            self._recipe.cancel_edit(f"Not opened: a {row.get('table')} step has no card that opens on it.", "error")
            return
        try:
            tool.edit_row(row, label=label, on_accepted=self._recipe.edit_accepted,
                          on_cancel=lambda note=None: self._recipe.cancel_edit(note, "error" if note else ""))
        except ValueError as e:
            tool.close_tool()
            self._recipe.cancel_edit(f"Not opened in its card: {e}. Delete still works.", "error")

    def _coast_edit_island(self, k, row, then) -> bool:
        """The coast card's Accept of a stretch of a minted island's coast (rung C38): an EDIT OF THE ISLAND STEP, the
        recipe bar's own (rung C9: lift step ``k`` and the steps after it, the island written again in its place, the
        later steps put back). The bar opens it with this card as its card, which says the step back (``row``, the
        island the card judged) and then writes (``then(tool)``); the card opens again once the edit closes, for the
        next stretch. True when the edit opened (or its chain began); a refusal is the bar's to say."""
        from ..world import recipe as RC
        bar = self._recipe
        if bar is None:
            return False

        def opened(srow, label):
            if RC.canon(srow) != RC.canon(row):          # (the step under the index is not the island judged)
                bar.cancel_edit(f"Not written: step {k + 1} is not the island the coast card judged.", "error")
                return
            tool = self._open_carry("coast", edit=True)
            if tool is None:
                bar.cancel_edit("Not written: the coast card could not open on the island's step.", "error")
                return
            try:
                tool.edit_row(srow, label=label, on_accepted=bar.edit_accepted,
                              on_cancel=lambda note=None: bar.cancel_edit(note, "error" if note else ""))
            except ValueError as e:
                tool.close_tool()
                bar.cancel_edit(f"Not written: {e}.", "error")
                return
            then(tool)
        self._coast_reopen = True
        if not bar.edit(k, opener=opened):
            self._coast_reopen = False
            return False
        return True

    def _held(self) -> bool:
        return self._recipe is not None and self._recipe.holding()

    def _aside(self) -> bool:
        """Another live Workspace holds the shown draft's edit (the bar's :meth:`stands_aside`): no card writes it."""
        return self._recipe is not None and self._recipe.stands_aside()

    def _card_hold(self):
        """A card is about to write the draft (its Accept, Promote, Revert promote or Discard): the Workspace's hold on
        the draft, asked now -- None once held, else why not (another Workspace holds it). A card open before that
        Workspace began its edit wrote into the edit, which its Cancel then undid (GUI audit :100, review)."""
        return self._recipe.hold_for_card() if self._recipe is not None else None

    def _card_let_go(self):
        """No card writes now: the draft's hold goes, unless the recipe bar holds it."""
        if self._recipe is not None:
            self._recipe.sync_hold()

    def _cards_write(self) -> bool:
        return any(t.writing() for t in self._carry_tools())

    def _sync_locks(self):
        """What may change under the draft and the cards now: :meth:`_on_bar_hold`'s locks, and while a card writes
        (its Accept, Promote or Revert promote) every control that would close it waits -- the menu (one card at a
        time), the view toggle, the folder box and Rescan (review of the C19 fixes, third round). A write that ended
        lets the draft's hold go (:meth:`_card_hold` took it), unless the bar holds it."""
        self._on_bar_hold(self._held())
        self._card_let_go()

    def _on_bar_hold(self, held):
        """The recipe bar holds the draft (an edit open, a recipe going in, an in-game step's chain): the folder box and
        Rescan wait for it, as Undo and Open do. A switch closed the edit's card and its cancel went to the new
        folder's draft, leaving the first folder's game reverted. The Edit the map menu waits too: no card opens
        but the edit's own (:meth:`_open_carry`). While the chain writes the live folder and the draft's records (its
        revert, its promote back), no card is open either: a card's Promote, Revert promote, Discard or Accept would
        write the same folder or draft at the same moment (review of C19)."""
        writes = self._cards_write()
        why = ("Waits for the recipe bar (in the 3D view), which holds this folder's draft (an edit open, or a recipe "
               "going in)."
               if held else "Waits for the card, which is writing (its Accept, Promote or Revert promote)."
               if writes else "")
        blank = getattr(self, "_blank_running", False)
        self.folder_box.setEnabled(not held and not writes and not blank)
        self.folder_box.setToolTip(why or ("Waits for the blank world being started." if blank else
                                           "Which mod folder's worldmap tree the atlas shows."))
        mirroring = getattr(self, "_mirror_running", False)    # Re-mirror to disc 4 writes the folder: all wait
        self.folder_box.setEnabled(self.folder_box.isEnabled() and not mirroring)
        self.rescan_btn.setEnabled(not held and not writes and not self._busy and not mirroring)
        self.rescan_btn.setToolTip(why or "Re-read the deployed overrides from disk (read-only).")
        self.view3d_btn.setEnabled(not writes and not mirroring)       # (the chart closes the cards)
        aside = self._aside()                      # another Workspace's edit holds the draft: no card writes it (an
        #                                            Accept's step began by aborting that edit's pending one) -- GUI
        #                                            audit :100; the folder stays free, this tab holds nothing
        self.tools_btn.setEnabled(not held and not writes and not aside and not mirroring)   # no card opens but the
        #                                                                                       edit's own
        self.mirror_btn.setEnabled(not held and not writes and not aside and not self._busy and not mirroring)
        self.minimap_act.setEnabled(not getattr(self, "_minimap_running", False))   # (held/writes: the whole menu waits)
        if held or aside:                          # ...and a card open when the bar began holding is put away: its
            for tool in self._carry_tools():       # Accept or Discard wrote the draft under a put-back or a recipe
                if not tool.isHidden() and not tool.editing() and not tool.writing():    # (fourth round; a card
                    tool.close_tool()              # that writes was refused the bar's start)
        elif getattr(self, "_coast_reopen", False) and not writes:
            self._coast_reopen = False             # the coast card's island edit closed (written, refused or
            if self._coast is not None and self._coast.isHidden():   # cancelled): the card is back for the next
                self._open_carry("coast")          # stretch (rung C38); a refusal before the lift never closed it
            if self._coast is not None and not self._coast.isHidden():
                self._coast_note = self._coast.island_edit_closed()   # ...and says how the edit ended, the bar's
                if self._coast_note:               # closing note too, which comes next in the same call
                    QTimer.singleShot(0, lambda: setattr(self, "_coast_note", False))   # (_on_bar_note; never a
                    #                                later note's: review of C38's card)

    def _on_bar_note(self, note, state):
        """The recipe bar's closing note, just after the coast card came back from the island edit its Accept opened:
        the card says it whole, on its full width, and the bar keeps one short line (the note in its tooltip). Beside
        the open card the note -- "Edited step 1: <island> is now <island> ... The 1 step after it is back on top
        (...)" -- wrapped the bar's narrow line to seven lines at 150% in a 1280x850 window and clipped the card's
        own words and buttons (review of C38's card). None: the bar says it, as for every other note."""
        if not getattr(self, "_coast_note", False):
            return None
        self._coast_note = False
        if self._coast is None or self._coast.isHidden() or not self._coast.island_edit_note(note, state):
            return None
        head = note.split(":", 1)[0] if ":" in note[:40] else "The edit closed"
        return f"{head}: the coast card below says {'how' if state in ('ok', '') else 'why'}."

    def _chain_writes(self) -> bool:
        return self._recipe is not None and self._recipe.writing_live()

    def _draft_changed(self, draft):
        """An Accept wrote the draft (or a discard removed it, an undo or redo moved it): draw it, or go back to the
        game's stack; the recipe bar and every tool read the draft again."""
        if self._recipe is not None:
            self._recipe.refresh()
        for tool in self._carry_tools():
            tool.island_changed()
        self._sync_draw_box()
        ix = self.draw_box.findData("draft" if draft is not None else "stack")
        self.draw_box.setCurrentIndex(max(0, ix))
        self._load_view3d()
        if self._point is not None:                # its facts were read from the site drawn before: read again
            self._on_pick(self._point, place=False)

    def _on_view3d(self, on, *, sync=False):
        """The user's toggle. First use builds the panel (importing the GL module only now: the Workspace
        never pays for OpenGL at start, and the offscreen smoke never constructs a GL widget) and loads the
        whole map on a worker; ``sync=True`` is the deterministic lane for tests and gui_snap."""
        self._mode3d = bool(on)
        self._label_view_btn()
        self.draw_box.setVisible(bool(on))
        self.story_box.setVisible(bool(on) and self._disc == 1)
        if on and self._recipe is None and self._census is not None:
            from .worldrecipe import RecipeBar
            self._recipe = RecipeBar(self.pal, game_fn=lambda: self._game, source_fn=lambda: self._census.root,
                                     disc_fn=lambda: self._disc,
                                     on_changed=self._draft_changed, runner=self._recipe_runner,
                                     drafts_root=self._drafts_root, on_select=self._mark_step,
                                     on_edit=self._edit_step, on_hold=self._on_bar_hold,
                                     on_note=self._on_bar_note,
                                     on_layout=lambda path: self.deploy_layout(path),
                                     cards_writing=lambda: any(t.writing() for t in self._carry_tools()),
                                     **self._recipe_seams)
            self._forest_slot.insertWidget(0, self._recipe)
        if self._recipe is not None:
            self._recipe.setVisible(bool(on))
            if on:
                self._recipe.refresh()
        self.tools_btn.setVisible(bool(on))
        # Name landmass... is the chart's (its nameplates are drawn there, and F2 is the chart's key); on the 3D page
        # the strip's fact lines are a picked point's, long, and the button beside them wrapped each a line deeper at
        # 150% (the view two caption lines shorter: gui_snap world:3d, measured)
        self.name_btn.setVisible(not on)
        if not on:
            for tool in self._carry_tools():
                tool.close_tool()
        if not on:
            self._views.setCurrentWidget(self.canvas)
            self._legend_host.show()
            return
        if self._view3d is None:
            from .worldview3d import WorldView3DPanel
            self._view3d = WorldView3DPanel(self.pal, scale=self._scale)
            self._view3d.picked.connect(self._on_pick)
            self._view3d.add_control(self.tools_btn)     # each control goes in front: the draws, then the tools
            self._view3d.add_control(self.story_box)   # (in front of the tools, behind the draws: draws, story, tools)
            self._view3d.add_control(self.draw_box)
            self._views.addWidget(self._view3d)
            self._load_view3d(sync=sync)
        elif self._view3d_stale():                 # a chart-mode rescan or folder switch: the panel drew the old
            self._load_view3d(sync=sync)           # site, and a pick read its facts there
        self._focus_view3d()                       # entry is where the camera frames the selection; a reload keeps it
        self._views.setCurrentWidget(self._view3d)
        self._legend_host.hide()                   # the legend teaches the chart's fills, not the terrain
        if self._recipe is not None:
            self._recipe.settle()                  # a promote the game is owed from a Workspace that died mid-edit

    def shutdown(self):
        """The Workspace is closing (the shell's closeEvent). Every job that writes the live folder or a draft runs to
        its end, never killed half way: the recipe bar's (one job's end may start the next: the chain's next revert,
        the promote back) and a card's Accept, Promote or Revert promote (whose end may hand the bar its put-back). A
        card's Check, a dry run, stops. Then an edit of a step that is in the game is cancelled and its steps promoted
        back, so the game is left as it was (rung C19; review of its fixes: shutdown once returned with the chain's
        next job running, and cancelled an edit under its card's running Accept).

        Last, the 3D view frees its GL objects while its context can still be made current: whatever way the loop
        ends (GUI audit :165 -- release_gl had no caller, and the window's teardown destroyed them with none)."""
        try:
            self._finish_jobs()
        finally:
            if self._view3d is not None:
                self._view3d.release_gl()

    def _finish_jobs(self):
        """Wait every job, one per pass, until none runs. Bounded by passes that end NO job and by time, never by a
        pass count: R1 made each put-back replay its own worker job (a step composed again, three), and a fixed 256
        passes returned with a long Delete's or Edit's put-back still writing on a thread the exit then killed
        (review of the merged batch 7). Each wait is bounded itself (a job that never ends returns False)."""
        end, idle = time.monotonic() + _SHUTDOWN_BUDGET_S, 0
        while idle < 8 and time.monotonic() < end:  # (idle: a close that started nothing to wait for)
            runners = [t.closing_runner() for t in self._carry_tools()]
            if self._recipe is not None:
                runners.append(self._recipe.closing_runner())
            busy = [r for r in runners if r is not None]
            if busy:
                if not busy[0].wait():
                    return                         # it never ended: leave it (what the game is owed is on disk)
                idle = 0
                continue
            if self._recipe is None or not self._recipe.close_in_game_edit():
                return
            idle += 1

    # -- Ctrl+Z / Ctrl+Shift+Z: the shell routes the World tab's here (its _local_undo_doc) --
    def on_undo(self):
        """The World tab's Undo is the recipe bar's (the draft's last step), never the field stack's: that reverted
        another tab's edit and jumped there (finding T26's class, GUI audit :781). Nothing while the author cannot
        see the bar (:meth:`_recipe_up`). Returns what to say when nothing was undone, else None."""
        bar = self._recipe_up()
        return bar.key_undo() if bar is not None else self._no_recipe("undo")

    def on_redo(self):
        """The World tab's Redo: the recipe bar's (as :meth:`on_undo`)."""
        bar = self._recipe_up()
        return bar.key_redo() if bar is not None else self._no_recipe("redo")

    def _recipe_up(self):
        """The recipe bar while the author can see it, else None: the 3D view, with the atlas page up. The bar sits on
        the atlas page and is never hidden itself when a failed rescan (or the no-game guide) puts the guide page
        over it, so a bare ``isHidden`` let Ctrl+Z walk a draft nobody saw, its "Undone" said on the hidden page
        (review of the batch-6 World lane). Read from the doc's own state, never the window's: an action triggered
        while the window is not shown still asks the right question."""
        bar = self._recipe
        if bar is None or bar.isHidden() or not self._mode3d or self._stack.currentWidget() is not self._atlas_page:
            return None
        return bar

    def _no_recipe(self, what):
        """Why Undo/Redo did nothing on this tab: the shell's status bar says it (a silent enabled button was a dead
        one)."""
        if self._stack.currentWidget() is not self._atlas_page:
            return f"Nothing to {what}: the World tab shows no map, so its recipe is not up."
        return f"Nothing to {what} in the chart: the recipe's Undo and Redo are in the 3D view."

    def set_view_mode(self, mode, *, sync=False):
        """``"chart"`` or ``"3d"`` -- the toggle, for tests and gui_snap."""
        want = mode == "3d"
        if self._mode3d != want:
            self._on_view3d(want, sync=sync)

    def _label_view_btn(self):
        if self._mode3d:
            self.view3d_btn.setText("Chart view")
            self.view3d_btn.setToolTip("Back to the block chart.")
        else:
            self.view3d_btn.setText("3D view")
            self.view3d_btn.setToolTip("Show the map in 3D the way the engine binds it: stock land under this "
                                       "folder's overrides (read-only; loads on first use, about five seconds). "
                                       "Drag to orbit, right-drag to pan, wheel to zoom, Home to re-frame.")

    def _load_view3d(self, *, sync=False):
        if self._view3d is None or self._census is None:
            return
        site, caption = self._render_site()
        self._view3d.set_caption(caption, getattr(self, "_caption_state", ""))
        self._sync_card_room()                     # a plain caption folds while a card is open, a warning never
        self._view3d_drawn = (self._view3d_key(), self._census)
        self._view3d.load(site, sync=sync)
        # (no focus here: every Accept, Undo or draw switch reloads, and a re-focus threw the user's orbit away --
        # and in the game camera stood the party on the block centre. Entry focuses: _on_view3d.)

    def _view3d_key(self):
        """What the 3D panel draws: the folder, the world, the draw box's choice and the story switch."""
        return (Path(self._census.root), self._disc, self.draw_box.currentData(), self.story_box.currentData())

    def _view3d_stale(self) -> bool:
        """The panel's site is not the one the tab shows now: another key, or the same one from an older scan."""
        if self._census is None:
            return False
        drawn = self._view3d_drawn
        return drawn is None or drawn[0] != self._view3d_key() or drawn[1] is not self._census

    def _focus_view3d(self):
        if self._view3d is not None and self._selected is not None:
            self._view3d.focus(*worldscan.block_center(*self._selected))

    # -- the 3D pick (rung A1) --
    def _on_pick(self, hit, *, sync=False, place=True):
        """A click on the 3D view: select its block on the chart (so the chart agrees on return), then show the
        point's facts -- read on a worker (the first read of a stock block opens its bundle, about a second);
        ``sync=True`` is the deterministic lane."""
        if hit is None:
            self._point = self._point_info = None
            self.sel_title.setText("Sky")
            self.sel_facts.setText("Nothing under the cursor: click land or sea.")
            self.sel_parts.setText("")
            widgets.set_state(self.sel_parts, "")      # (a nameplate refusal's red: this path never passes _on_select)
            self._set_point_warnings([])               # the last point's warning goes with it
            self._set_chip("", "info")
            self.copy_btn.setText("Copy centre coords")    # no point to copy: the selected block's centre, if any
            self.copy_btn.setEnabled(self._selected is not None)
            self._swap_site(False)                     # no point to teleport to: the Teleport slot goes back
            return
        (x, y, z), part = hit
        if not 0.0 <= x < 1536.0:                  # a pick on the view's seam copy: the point it copies (rung C10)
            x = x % 1536.0
            hit = ((x, y, z), part)
        for tool in self._carry_tools() if place else ():
            if not tool.isHidden():
                tool.place(x, z, y)                # a tool is open: a click puts its shape there
        if place and self._recipe is not None and all(t.isHidden() for t in self._carry_tools()):
            self._recipe.pick(x, z)                # no tool open: a click picks the step placed there (rung C9)
        from ..world import frames
        key = frames.world_to_block(*frames.wrap_world_xz(x, z))
        self.canvas.select(key)                    # -> _on_select: the block strip, and the point cleared
        self._point = hit
        self.copy_btn.setText("Copy position")
        self.copy_btn.setEnabled(True)
        self.sel_title.setText(f"Point x {x:.2f}, z {z:.2f}")
        self.sel_facts.setText("Reading the ground here…")
        self.sel_parts.setText("")
        self._set_point_warnings([])               # (the canvas may not re-select an unchanged block)
        self._set_chip("", "info")
        self._swap_site(False, point=True)
        site = self._view3d.site if self._view3d is not None else None
        if site is None:
            return
        if sync:
            self._work_point(hit, site)
        else:
            threading.Thread(target=self._work_point, args=(hit, site), daemon=True).start()

    def _work_point(self, hit, site):
        from ..world import pointinfo
        try:
            out = (hit, pointinfo.point_info(site, hit[0][0], hit[0][2]), None)
        except Exception as e:                     # noqa: BLE001 -- surfaced on the GUI thread
            out = (hit, None, f"{type(e).__name__}: {e}")
        try:
            self._point_done.emit(*out)
        except RuntimeError:
            pass

    def _finish_point(self, hit, info, err):
        if hit is not self._point:                 # a later click (or a selection) superseded this read
            return
        from ..world import pointinfo
        if err is not None:
            self.sel_facts.setText(f"The ground query failed: {err}")
            return
        self._point_info = info
        lines = pointinfo.describe(info)
        self.sel_facts.setText(" · ".join(lines[:2]))
        # A line that reports a problem says so in words ("Warning: ..."), the same line the CLI prints. Here it goes on
        # the warnings' own line, which wears the state's mark (an SVG in the words' ink, never the colour-emoji
        # U+26A0); the parts line keeps only plain facts, in the caption's ink.
        rest = lines[2:]
        self._set_point_warnings([ln for ln in rest if pointinfo.is_warning(ln)])
        self.sel_parts.setText(" · ".join(ln for ln in rest if not pointinfo.is_warning(ln)))
        g = info["ground"]
        if not g["modelled"]:
            self._set_chip("not modelled", "warn")
        elif g["part"] == "MISS":
            self._set_chip("no ground", "warn")
        elif g["walkable"]:
            self._set_chip("walkable", "good")
        else:
            self._set_chip("not walkable", "info")

    def _set_point_warnings(self, warns):
        """A picked point's problem lines on the strip's warnings line -- warn state, so the alert mark and the warn
        ink -- or, with none, that line put away and its state cleared (no mark, nothing said to a screen reader)."""
        self.sel_warn.setText(" · ".join(warns))
        widgets.set_state(self.sel_warn, "warn" if warns else "")
        self.sel_warn.setVisible(bool(warns))

    def _teleport(self):
        if self._point is None or self._on_teleport is None:
            return
        (x, _y, z), _part = self._point
        self._on_teleport(x, z)

    # -- selection / details --
    def _set_chip(self, text, kind):
        """Restyle the mirror chip: the words, the kind's tint and the spoken name move together
        (``StatusChip.set_status``)."""
        if not text:
            self.sel_chip.hide()
            return
        self.sel_chip.set_status(text, kind)
        self.sel_chip.show()

    def _sync_name_btn(self):
        """Name landmass… names the selected block's landmass, and says why not where it cannot."""
        key = self._selected
        ok = self.canvas.nameable(key)
        self.name_btn.setEnabled(ok)
        if ok:
            tip = ("Name the landmass this block belongs to: a nameplate over it on the atlas, kept in the folder's "
                   f"{worldscan.NAMES_FILE}. Leave the name empty to remove it. Double-click a block, or press F2 on "
                   "the atlas, to do the same.")
        elif key is None:
            tip = "Select one of your blocks on the atlas first: its landmass is the one named."
        else:
            tip = ("Only a block this folder deploys can be named: stock land and open sea have no file of yours to "
                   "hold a name.")
        self.name_btn.setToolTip(tip)

    def _on_select(self, key):
        self._selected = key
        self._sync_name_btn()
        self._point = self._point_info = None      # a chart selection ends the 3D pick
        widgets.set_state(self.sel_parts, "")      # (a nameplate refusal's red ends with its selection)
        self._set_point_warnings([])               # ...and a picked point's warnings with the point
        self.copy_btn.setText("Copy centre coords")
        if key is None or self._census is None:
            self.sel_title.setText("No block selected")
            self.sel_facts.setText("Click a block on the atlas — or arrow-key through them.")
            self.sel_parts.setText("")
            self._set_chip("", "info")
            self.copy_btn.setEnabled(False)
            self._swap_site(False)
            self.open_btn.setEnabled(False)
            return
        c = self._census.cells.get(key)
        if c is None:
            self._select_empty(key)
            return
        self._swap_site(False)                     # a deployed block's strip is the census, not siting
        cx, cz = worldscan.block_center(c.bx, c.by)
        nm = self._census.name_for(key)
        self.sel_title.setText(f"Block[{c.bx}][{c.by}] — {c.kind}" + (f" · “{nm}”" if nm else ""))
        facts = [f"centre x {cx:g}, z {cz:g}"]
        if c.donor_raw:
            facts.append(f"donor {c.donor_raw}")
        if c.backups:
            facts.append(f"{c.backups} .bak file{'s' if c.backups != 1 else ''}")
        self.sel_facts.setText(" · ".join(facts))
        reals = [f"{p.name} {p.tris} tris" for p in
                 (c.parts.get(nm) for nm in worldscan.PART_ORDER) if p is not None and not p.blank]
        blanks = sum(1 for p in c.parts.values() if p.blank)
        stub = c.parts.get("Terrain")
        if stub is not None and stub.blank:
            reals.insert(0, "Terrain (arming stub)")
        self.sel_parts.setText((" · ".join(reals) if reals else "no readable parts") +
                               (f" · {blanks} blanked" if blanks else ""))
        if c.mirror == "current":
            self._set_chip("disc 4 copy current", "good")
        else:                                      # (the summary's Re-mirror to disc 4 says what to do)
            self._set_chip(_MIRROR_WORDS.get(c.mirror, c.mirror), "warn")
        self.copy_btn.setEnabled(True)
        self.open_btn.setEnabled(c.dirpath is not None)

    def _swap_site(self, siting, *, point=False):
        """ONE of the quiet buttons occupies the strip's second slot -- swapping keeps the strip's
        height (and therefore the canvas's fit) constant across every selection."""
        tele = point and self._on_teleport is not None
        self.site_btn.setVisible(siting and not point)
        self.teleport_btn.setVisible(tele)
        self.open_btn.setVisible(not siting and not tele)

    def _select_empty(self, key):
        """The strip for an UNDEPLOYED block: its stock geography, its centre, and -- only when the
        verdict is certain clean ocean -- the free-site call + Add an island here."""
        bx, by = key
        cx, cz = worldscan.block_center(bx, by)
        self.sel_facts.setText(f"centre x {cx:g}, z {cz:g} · nothing deployed here")
        self.copy_btn.setEnabled(True)
        self.open_btn.setEnabled(False)
        cls = self._stock_grid.get(key)
        if not self._stock_known:
            self.sel_title.setText(f"Block[{bx}][{by}] — stock world")
            self.sel_parts.setText("Stock geography unknown (the install's assets couldn't be read), "
                                   "so this block can't be certified as a free site.")
            self._set_chip("", "info")
            self._swap_site(False)
        elif cls == "L":
            self.sel_title.setText(f"Block[{bx}][{by}] — stock land")
            self.sel_parts.setText("The real map owns this block. The atlas only charts it — "
                                   "reshaping stock land goes through the world verbs' own gates.")
            self._set_chip("stock land", "info")
            self._swap_site(False)
        elif cls == "~":
            self.sel_title.setText(f"Block[{bx}][{by}] — stock coastal water")
            self.sel_parts.setText("The real map ships sea meshes here (a coastal shelf block) — "
                                   "not a clean island site.")
            self._set_chip("stock water", "info")
            self._swap_site(False)
        else:
            self.sel_title.setText(f"Block[{bx}][{by}] — open ocean")
            self.sel_parts.setText("No stock geometry and no overrides in this folder: "
                                   "an island can go here.")
            self._set_chip("free site", "good")
            self._swap_site(True)
            self.site_btn.setEnabled(True)

    # -- nameplates --
    def _ask_name_dialog(self, current):
        """An INSTANCE QInputDialog, never the static getText: the statics exec in C++ where no
        harness/test patch can see them (the round-8 QMessageBox law). Returns (text, accepted)."""
        from PySide6.QtWidgets import QInputDialog
        dlg = QInputDialog(self)
        dlg.setWindowTitle("Name this landmass")
        dlg.setLabelText("Shown as a nameplate over the landmass on the atlas.\n"
                         "Leave empty to remove the name.")
        dlg.setTextValue(current)
        got = widgets.exec_and_free(dlg, dlg.textValue)      # None on a cancel; "" is an accepted un-name
        return ("" if got is None else got), got is not None

    def _name_landmass(self, key):
        """Double-click on a deployed block: name (or rename / un-name) its whole landmass. Writes
        atlas-names.json IN the scanned mod folder -- the name describes that folder's content and
        travels with it."""
        if self._census is None or key not in self._census.cells:
            return
        current = self._census.name_for(key) or ""
        text, ok = self._ask_name(current)
        if not ok or text.strip() == current:
            return
        try:
            worldscan.set_landmass_name(self._census, key, text)
        except (OSError, ValueError) as e:         # a file it cannot read whole, or a disk refusal: the strip says
            self.canvas.select(key)                # so (it raised out of the slot, unseen: GUI audit :313)
            if isinstance(e, OSError):
                why = f"{worldscan.NAMES_FILE} could not be written ({e.strerror or e})"
            else:
                why = str(e)
            self.sel_parts.setText(f"The name was not saved: {why}")
            widgets.set_state(self.sel_parts, "error")
            return
        self.canvas.select(key)                    # redraw (plates) + refresh the strip's title

    def _add_island_here(self, *, sync=False):
        """The free-site strip's Add an island here: Edit the map ▸ Add an island (the 3D view, then the card), its
        island put on the selected open-ocean block's centre -- what a click on that block in the 3D view does with
        the card open. The card judges it and writes only a draft, as from the menu. None when no card opened (the
        draft held, a card writing: :meth:`_open_carry` says no)."""
        if self._selected is None or self._census is None:
            return None
        key = self._selected
        tool = self.open_island(sync=sync)
        if tool is None:
            return None
        cx, cz = worldscan.block_center(*key)
        tool.place(cx, cz)
        return tool

    def _copy_coords(self):
        if self._point is not None:                # the 3D pick: the canonical pair, as the debug menu copies it
            (x, _y, z), _part = self._point
            QApplication.clipboard().setText(f"{x:.2f} {z:.2f}")
        elif self._selected is not None:
            cx, cz = worldscan.block_center(*self._selected)
            QApplication.clipboard().setText(f"{cx:g} {cz:g}")
        else:
            return
        self.copy_btn.setText("Copied ✓")          # text feedback, not motion (reduced-motion-safe)
        # the button is the timer's context (a tab closed inside 1.4 s never fires it), and the label is derived when
        # it fires: one captured here put "Copy centre coords" back over a 3D pick made in between
        QTimer.singleShot(1400, self.copy_btn, self._restore_copy_label)

    def _restore_copy_label(self):
        if self.copy_btn.text() == "Copied ✓":     # (a pick or selection since has already named it)
            self.copy_btn.setText("Copy position" if self._point is not None else "Copy centre coords")

    def _open_folder(self):
        c = self._census.cells.get(self._selected) if self._census is not None else None
        if c is not None and c.dirpath is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(c.dirpath)))

    def world_index(self, key) -> int:
        """The folder list's row of ``(folder, disc)`` (or ``(folder, "new")``), -1 if none. ``QComboBox.findData``
        never matches a tuple (it compares the wrapped Python objects by identity), so the list is walked."""
        return next((i for i in range(self.folder_box.count()) if self.folder_box.itemData(i) == key), -1)

    def _on_folder_pick(self, _ix):
        picked = self.folder_box.currentData()
        if picked is None:
            return
        if picked[1] == "new":
            self.start_blank(picked[0])
            return
        self.refresh(folder=picked)

    # -- a blank world (rung C31) --
    def _shown_blank_status(self):
        """``(status, None)`` for the blank world shown, from the read its scan made on the worker; or ``(None, why)``
        where that read failed or there is none. Never read here: the window's thread does not read DictionaryPatch
        files (a slow share stalls it, a refused one raised out of the slot: GUI audit :163)."""
        held, c = self._blank_status, self._census
        if held is None or c is None or (held[0], held[1]) != (Path(c.root), c.disc) or held[2:] == (None, None):
            return None, "the scan has not read it"
        if held[2] is None:
            return None, f"the scan could not read it: {held[3]}"
        return held[2], None

    def _blank_words(self) -> str:
        """The summary's name for the shown blank world, and what keeps the game from reaching it."""
        st, _why = self._shown_blank_status()
        if st is None:                             # (its read failed on the worker: the plain words, no second read)
            return "Blank world"
        if not st["registered"]:
            return "Blank world — not registered yet (world-blank registers it)"
        bits = f"Blank world {st['id']}"
        if not st["loaded"]:
            bits += f" — {st['folder']} is not in FolderNames"
        return bits

    def _blank_trouble(self) -> bool:
        """Whether the shown blank world's words name something that keeps the game from reaching it (not
        registered, or its folder not loaded): the summary then wears the alert mark (its warn state), never a
        glyph. False where its status could not be read (the plain words say nothing wrong)."""
        st, _why = self._shown_blank_status()
        return st is not None and (not st["registered"] or not st["loaded"])

    def _say_summary(self, text, state=""):
        """THE one writer of the scan summary: its words and its state together, so a warning's mark never
        outlives the words that earned it."""
        self.summary_lbl.setText(text)
        widgets.set_state(self.summary_lbl, state)

    def start_blank(self, folder, *, sync=False):
        """"Start a blank world in <folder>…": confirm, then ``world-blank`` registers one there (its WorldScene line
        and dispatcher: the game needs one relaunch to load it); the World tab then shows it, as open sea."""
        import sys
        import tempfile
        from .worldforest import JobRunner, kit_cwd
        folder = Path(folder)
        if self._blank_running:                    # one world-blank at a time (the folder box waits for it too)
            self._show_painted()
            return
        ask = self._blank_ask or self._ask_blank_dialog
        if not ask("Start a blank world?",
                   f"Register a blank world in {folder.name}: a third overworld of open sea for land you make "
                   "yourself (world 9013; its land goes under FF9_Data/WorldMap/Disc9). This writes a WorldScene line "
                   f"into {folder.name}'s DictionaryPatch.txt and the world's script (a copy of the game's WORLD11 "
                   "dispatcher), so the game needs one relaunch to load it. world-blank --remove takes it back."):
            if self._census is not None:           # declined: the combo goes back to the world shown, nothing else
                self._show_painted()               # (it rescanned, and jumped to the declined folder's world)
            else:
                self.refresh(folder=(folder, 1), sync=sync)
            return
        report = Path(tempfile.mkdtemp(prefix="ff9_blank_")) / "blank.json"
        argv = [sys.executable, "-m", "ff9mapkit", "--game", str(self._game), "world-blank", "--mod-folder",
                folder.name, "--report-json", str(report)]
        self._say_summary(f"Starting a blank world in {folder.name}…")
        runner = self._blank_runner or JobRunner()
        self._blank_job = runner                   # (kept: a QProcess runner must outlive this call)
        self._blank_running = True
        self.folder_box.setEnabled(False)          # (_on_bar_hold keeps it so while the job runs)

        def done(code, text):
            self._blank_running = False
            self.folder_box.setEnabled(not self._held() and not self._cards_write())
            try:
                v = __import__("json").loads(report.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                v = {"ok": False, "refused": {"message": (text.strip().splitlines() or [f"exit {code}"])[-1]}}
            from ..world import blankworld as BW
            self.refresh(folder=(folder, BW.SENTINEL_DISC) if v.get("ok") else (folder, 1), sync=sync)
            if v.get("ok"):
                st = v.get("status") or {}
                self._say_summary(f"Blank world {st.get('id')} registered in {folder.name}. RELAUNCH the "
                                  "game once so it loads it; meanwhile its open sea is here to build on.")
            else:
                self._say_summary(f"No blank world: {(v.get('refused') or {}).get('message')}", "error")
        runner.start(argv, kit_cwd(), done)

    def _ask_blank_dialog(self, title, text) -> bool:
        from PySide6.QtWidgets import QMessageBox
        return QMessageBox.question(self, title, text) == QMessageBox.StandardButton.Yes

    # -- a fused world layout (world-fuse) and the in-game map picture (world-minimap) --
    def _layout_folder(self) -> str:
        """The folder a layout deploys into: the one the tab shows, else FF9CustomMap-world (a first world)."""
        return Path(self._census.root).name if self._census is not None else LAYOUT_FOLDER

    @staticmethod
    def _tail(text, n=12) -> str:
        """A job's last ``n`` non-blank lines: its verdicts, for a dialog (the whole report is the CLI's)."""
        lines = [ln for ln in (text or "").splitlines() if ln.strip()]
        return "\n".join(lines[-n:])

    def _layout_say(self, note, state="", *, working=False, back=None):
        """A layout deploy's words: the scan summary once a world is shown; before that (the empty state) the guide
        page carries the progress (``working``), and ``back`` -- the guide state the deploy started from -- returns
        when it ends (its failures were said in a dialog, its declines need none)."""
        if self._census is not None:
            self._say_summary(note, state)
        elif working:
            self._show_guide("layout", note)
        elif back is not None:
            self._show_guide(*back)

    def deploy_layout(self, path=None, *, sync=False):
        """Deploy a world layout: a ``.toml`` of ``[[placement]]`` tables (tutorial 16's archipelago), composed by
        ``world-fuse`` into the shown folder (FF9CustomMap-world before any world exists). A dry run first -- every
        placement gate, seam weld and collision check, nothing written -- and only on its pass, asked, the deploy;
        then the tab scans the folder. Cells that already hold overrides (a redeploy of the same layout) are asked
        about and passed ``--allow-overwrite``. An editor recipe (no ``[[placement]]``) is the recipe bar's Open."""
        import sys
        import tomllib
        from .worldforest import JobRunner, kit_cwd
        if self._layout_running:
            return
        if self._held() or self._cards_write():
            self._say_summary("Not deployed: the recipe bar or a card is writing this folder's draft. Finish or close "
                              "it, then deploy the layout.", "error")
            return
        if path is None:
            path = (self._layout_open or self._open_layout_dialog)()
            if not path:
                return
        path = Path(path)
        tell = self._layout_tell or self._tell_layout
        try:
            doc = tomllib.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            tell(False, "Not deployed", f"{path.name} could not be read: {e}")
            return
        if not doc.get("placement"):
            tell(False, "Not a world layout",
                 f"{path.name} has no [[placement]] tables. An editor recipe (one the recipe bar saved) opens with the "
                 "recipe bar's Open… in the 3D view, one undoable step per row.")
            return
        try:
            game = self._game or (self._game_path_fn or config.find_game_path)()
        except config.ConfigError as e:
            tell(False, "Not deployed", str(e))
            return
        name = self._layout_folder()
        ask = self._layout_ask or self._ask_blank_dialog
        runner = self._layout_runner or JobRunner()
        self._layout_job = runner                  # (kept: a QProcess runner must outlive this call)
        base = [sys.executable, "-m", "ff9mapkit", "--game", str(game), "world-fuse", str(path), "--mod-folder", name]
        state = {"overwrite": False}
        back = self._guide_state if self._census is None else None

        def say(note, st="", working=False):
            self._layout_say(note, st, working=working, back=back)

        def flags():
            return ["--allow-overwrite"] if state["overwrite"] else []

        def finish(note, st=""):
            self._layout_running = False
            say(note, st)

        def checked(code, text):
            if code != 0:
                if "--allow-overwrite" in text and not state["overwrite"]:
                    if ask("Deploy over the existing overrides?",
                           f"Some of {path.name}'s cells already hold override files in {name}: a redeploy of the same "
                           "layout is the normal way to iterate, but an unrelated island there would be replaced.\n\n"
                           f"{self._tail(text, 8)}\n\nCheck it again, allowing it to write over them?"):
                        state["overwrite"] = True
                        say(f"Checking {path.name} again (over the existing overrides)…", working=True)
                        runner.start(base + ["--dry-run"] + flags(), kit_cwd(), checked)
                        return
                    finish(f"Not deployed: {path.name} would write over overrides already in {name}.")
                    return
                finish(f"Not deployed: {path.name} failed its check.", "error")
                tell(False, "The layout failed its check", self._tail(text) or f"world-fuse exited {code}.")
                return
            if not ask("Deploy the world layout?",
                       f"{path.name} passed its check:\n\n{self._tail(text, 8)}\n\nWrite it into {name}? world-fuse "
                       "writes the overrides and mirrors them to disc 4. There is no one-click undo for a fused layout "
                       "(the tab's Revert promote is for its own draft's promotes)."):
                finish(f"Not deployed: {path.name} passed its check; nothing was written.")
                return
            say(f"Deploying {path.name} into {name}…", working=True)
            runner.start(base + flags(), kit_cwd(), deployed)

        def deployed(code, text):
            if code != 0:
                finish(f"Not deployed: world-fuse stopped (exit {code}).", "error")
                tell(False, "The deploy stopped", self._tail(text) or f"world-fuse exited {code}.")
                return
            self._layout_running = False
            self._scan_note = (f"Deployed {path.name} into {name}: relaunch the game once if {name} is new to it, "
                               "and Edit the map ▸ Redraw world map (3D view) puts the land on the in-game map. ·")
            self.refresh(folder=(Path(game) / name, 1), sync=sync)

        self._layout_running = True
        say(f"Checking {path.name} (a dry run: nothing is written)…", working=True)
        runner.start(base + ["--dry-run"], kit_cwd(), checked)

    def _open_layout_dialog(self):
        from PySide6.QtWidgets import QFileDialog
        f, _ = QFileDialog.getOpenFileName(self, "A world layout to deploy", "", "World layout (*.toml)")
        return f or None

    def _tell_layout(self, ok, title, text):
        from PySide6.QtWidgets import QMessageBox
        (QMessageBox.information if ok else QMessageBox.warning)(self, title, text)

    def redraw_minimap(self):
        """Redraw world map: ``world-minimap`` draws the shown folder's land onto the in-game world map picture (and
        takes off land it removed). Not on a blank world: the picture is the game's own world's."""
        import sys
        from .worldforest import JobRunner, kit_cwd
        if self._minimap_running or self._census is None:
            return
        if self._disc != 1:
            self._say_summary("Not redrawn: the in-game world map picture is the game's own world's; a blank world "
                              "has none of its own.", "error")
            return
        name = Path(self._census.root).name
        runner = self._minimap_runner or JobRunner()
        self._minimap_job = runner
        self._minimap_running = True
        self.minimap_act.setEnabled(False)

        def done(code, text):
            self._minimap_running = False
            self.minimap_act.setEnabled(True)
            if code == 0:
                self._say_summary(f"Redrew the in-game world map from {name}'s land. Relaunch the game to see it "
                                  f"(and keep {name} above MoguriMain in Memoria.ini, which ships a map of its own).")
            else:
                self._say_summary(f"The world map was not redrawn: {self._tail(text, 1) or f'exit {code}'}", "error")
        self._say_summary(f"Redrawing the in-game world map from {name}…")
        runner.start([sys.executable, "-m", "ff9mapkit", "--game", str(self._game), "world-minimap", "--mod-folder",
                      name], kit_cwd(), done)

    def remirror(self, *, sync=False):
        """Re-mirror to disc 4: ``world-mirror`` copies the shown folder's world map overrides into its disc 4 tree
        (disc 4 reads the world from a copy of its own), then the tab scans again. It writes the folder, so it waits
        for anything else writing it -- the recipe bar's hold, a card's write, a scan -- and while it runs the folder
        box, Rescan, the 3D view and the Edit the map menu wait for it. An open card is put away first: its Promote
        writes the same folder. Not on a blank world (its own tree is never mirrored). ``sync=True``: the scan after
        it lands before this returns (the test/snap lane)."""
        import sys
        from .worldforest import JobRunner, kit_cwd
        if self._mirror_running or self._census is None or self._busy or self._disc != 1:
            return
        if self._held() or self._aside() or self._chain_writes() or self._cards_write():
            self._say_summary("Not re-mirrored: wait for the edit or the card that is writing this folder, then "
                              "Re-mirror to disc 4 again.", "warn")
            return
        for tool in self._carry_tools():
            if not tool.isHidden():
                tool.close_tool()
        name = Path(self._census.root).name
        runner = self._mirror_runner or JobRunner()
        self._mirror_job = runner                  # (kept: a QProcess runner must outlive this call)
        self._mirror_running = True
        self._sync_locks()

        def done(code, text):
            self._mirror_running = False
            self._sync_locks()                     # what waited for it is free again (the scan below takes Rescan)
            if code == 0:
                self._scan_note = f"Re-mirrored {name} to disc 4: relaunch the game to see it there. ·"
                if self._view3d is not None:       # (Rescan's own: the 3D view re-reads the cells it drew)
                    self._view3d.forget_cells()
                self.refresh(sync=sync)
            else:
                self._say_summary(f"Not re-mirrored: {self._tail(text, 1) or f'exit {code}'}", "error")
        self._say_summary(f"Re-mirroring {name} to disc 4…")
        runner.start([sys.executable, "-m", "ff9mapkit", "--game", str(self._game), "world-mirror", "--mod-folder",
                      name], kit_cwd(), done)

    def _card_reload(self, x, z, **kw):
        """A card's Show in game: on a blank world the game must be in that world (``tools/world_reload.py --world``
        refuses another, saying how to get in), since the reload stays on the world the game is on.

        The world's id is the one its scan read on the worker. It read DictionaryPatch on the window's thread here,
        and a refused read raised out of the click with nothing said (GUI audit :163); now, where the scan could not
        read it, the card says so and nothing is sent to the game (a reload without its world could land the party in
        another one)."""
        if self._disc != 1 and self._census is not None:
            st, why = self._shown_blank_status()
            if st is None:
                card = next((t for t in self._carry_tools() if not t.isHidden()), None)
                if card is not None:
                    card._say(f"Not shown in game: the blank world's id is needed and {why}. Rescan, then Show in "
                              "game again.", "error")
                return
            if st["id"] is not None:
                kw["world"] = int(st["id"])
        self._on_reload(x, z, **kw)

    def _sync_world_tools(self):
        """On a blank world the Edit the map menu offers the cards that work there (``BLANK_TOOLS``); the rest say
        why not, and the story switch is gone (a blank world has no story forms). Rung C31."""
        self.story_box.setVisible(self._mode3d and self._disc == 1)
        for key, act in self.tool_actions.items():
            ok = self._disc == 1 or key in BLANK_TOOLS
            act.setEnabled(ok)
            tip = act.property("tip_world")
            if tip is None:
                act.setProperty("tip_world", act.toolTip())
                tip = act.toolTip()
            if not ok:
                why = BLANK_WHY.get(key, "it reads the game's own world")
                tip = f"Not on a blank world: {why}. " + tip
            elif key == "landmark" and self._disc != 1:
                tip = ("The way out of this blank world: a place on its land where the party presses Confirm under a "
                       "\"!\" and enters a field of your own (world-landmark --disc 9). Written into its own script, "
                       "not a draft; clicking its cell again offers to remove it.")
            elif key == "coast" and self._disc != 1:
                tip = BLANK_COAST_TIP
            act.setToolTip(tip)

"""The Behavior document -- rungs A-C of the Behavior GUI: render, edit, and AUTHOR ON THE
STAGE a field's ``[behavior]`` block (charter: ``studies/behavior-trees/GUI-VISION.md``).

Three surfaces inside one doc, all fed by :mod:`.behaviorscan`'s pure projections:

- **The Cast** (left): units / groups / pools / the data layer. Selecting a unit scopes the
  ladder and lights its radii on the stage.
- **The Ladder over the Stage** (center, stacked -- the owner's call on open question #1):
  branches as guarded priority rows, TOML order == priority order, the fallback labeled; below
  it the field's behavior geometry (posts, routes, refuges, scan/wander boxes, the selected
  unit's rings) in the map/world canvas grammar -- +z is UP-screen, the layout probe's frame.
- **The Instruments** (right): the compiler's own truth. ``validate()`` problems render
  always (pure, instant, from the OPEN document); the dry-compile report (blackboard map,
  byte histogram, flag indices) runs only behind the user's Compile click, on a worker
  thread, and reads the SAVED file -- the CLI's truth, labeled as such when the doc is dirty
  (the deploy-snapshot two-truths law).

Laws honoured by construction: no I/O at construction or on tab show (the startup-spend law --
the shell feeds the doc the already-parsed open dict); the canvas is painted, so CALIBRE
reaches it via ``set_scale`` and ``retheme`` redraws (the mapview rule); no widget stylesheet
except the canvas hint's selector-scoped one (the round-9 census shape); pane splits are NOT
persisted in rung A (nothing to fossilize); the doc EDITS nothing -- rung B owns writes.
"""

from __future__ import annotations

import bisect
import math
import threading
from pathlib import Path

from PySide6.QtCore import QPointF, QRect, QRectF, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (
    QBrush, QColor, QDesktopServices, QFont, QFontMetrics, QFontMetricsF, QGuiApplication, QPainter, QPen,
)
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFrame, QGraphicsEllipseItem, QGraphicsRectItem,
    QGraphicsScene, QGraphicsSimpleTextItem, QGraphicsView, QHBoxLayout, QLabel, QListWidget,
    QPlainTextEdit, QPushButton, QScrollArea, QSlider, QSplitter, QStackedLayout, QTreeWidget,
    QTreeWidgetItem, QVBoxLayout, QWidget,
)

from .. import crowding
from ..editor.theme import derive
from . import behaviorscan, behaviorsim, icons, style, widgets

# The behavior guide on the web (the repo's docs/BEHAVIOR.md): an installed kit carries no docs/ folder.
BEHAVIOR_GUIDE_URL = "https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/docs/BEHAVIOR.md"

_WORLD = 0.12                                     # world units -> scene px at zoom 1
_ZOOM_MIN, _ZOOM_MAX = 0.05, 6.0
_POST_R = 5                                       # a post marker's screen radius (px, zoom-immune)
_LABEL_TIERS = 12                                 # how far a label may move from home, in HALF label heights
#: the corners the idle zoom hint may stand in, in the order it tries them: its home (bottom-right), along its
#: own bottom edge, then the top -- the edit compass's corner (top-left) last
_HINT_CORNERS = ("bottom-right", "bottom-left", "top-right", "top-left")
_CHIP_GAP = 8                                     # px between two stage chips (the drag chip's yield rule)
#: ms a pan must rest before the stage judges its names and its zoom hint again (scrollContentsBy). A label pass
#: costs ~23 ms natively on a sixty-patrol field, and a hand drag scrolls once per mouse move.
_PAN_SETTLE_MS = 60
#: the tick-stepper's horizon: the sim keeps one snapshot per tick (and a checkpoint per second), so an
#: unbounded Play grew its memory without end. A stage click replays from the nearest checkpoint, at most
#: behaviorsim.CHECKPOINT_EVERY steps wherever the tick sits.
SIM_HORIZON_TICKS = 300 * behaviorsim.TICKS_PER_SEC        # the floor: five minutes
SIM_HORIZON_CAP = 3600 * behaviorsim.TICKS_PER_SEC         # the ceiling: an hour (a [siege] timer's maximum)


class _Ground:
    """The occupied ground of one label pass (marker dots and the labels placed so far; the stage's chips
    are a second one): screen-px boxes ``(x0, y0, x1, y1)`` kept sorted by their top edge. :meth:`clear`
    asks QRectF.intersects' own question (a non-empty overlap; an empty box touches nothing) of only the
    boxes in the horizontal band that can reach the asked box -- two bisects, since no box is taller than
    ``_tall``. Testing every candidate against every placed rect made the doubled tiers' pass 2-3x slower
    on a dense field, on the GUI thread after every draw, fit and zoom step (fenced against that full
    test, pick for pick)."""

    def __init__(self):
        self._tops: list = []                      # sorted top edges, parallel to _boxes
        self._boxes: list = []
        self._tall = 0.0

    def add(self, x0, y0, x1, y1):
        if x1 <= x0 or y1 <= y0:                   # an empty box blocks nothing (QRectF.intersects)
            return
        i = bisect.bisect_right(self._tops, y0)
        self._tops.insert(i, y0)
        self._boxes.insert(i, (x0, y0, x1, y1))
        self._tall = max(self._tall, y1 - y0)

    def remove(self, x0, y0, x1, y1):
        """Take one box back out (a label about to move). ``_tall`` stays: a taller bound only widens a band."""
        i = bisect.bisect_left(self._tops, y0)
        while i < len(self._tops) and self._tops[i] == y0:
            if self._boxes[i] == (x0, y0, x1, y1):
                del self._tops[i], self._boxes[i]
                return
            i += 1

    def _band(self, y0, y1):
        """Every box whose top lies where it could overlap ``[y0, y1)`` (padded a px: a superset)."""
        return self._boxes[bisect.bisect_right(self._tops, y0 - self._tall - 1):
                           bisect.bisect_left(self._tops, y1 + 1)]

    def clear(self, x0, y0, x1, y1) -> bool:
        if x1 <= x0 or y1 <= y0:
            return True
        for a0, b0, a1, b1 in self._band(y0, y1):
            if a0 < x1 and x0 < a1 and b0 < y1 and y0 < b1:
                return False
        return True


class _FlagLabel(widgets.ElideLabel):
    """A compiled flag row's face, ``name → index``, that yields width by eliding the NAME only. The index
    is the number the author came for (what Copy writes into a [[choice]] row), and a plain ElideLabel
    cuts from the right: it lost the index first -- 'hire →…' in the default window at 100%. Its floor is
    an ellipsis plus the whole ``→ index``, in the label's own font, so it moves with the text-size dial."""

    _tail = ""                                     # set after the base init (which already elides once)

    def __init__(self, name, idx):
        super().__init__(f"{name} → {idx}", "caption", mono=True)
        self._tail = f" → {idx}"
        self._apply_floor()
        self._relayout_free_elide()

    def _floor(self) -> int:
        return math.ceil(QFontMetricsF(self.font()).horizontalAdvance("…" + self._tail)) + 3

    def _apply_floor(self):
        if self._tail:                             # an explicit minimum: the one floor Ignored honours
            self.setMinimumWidth(self._floor())

    def minimumSizeHint(self):
        sh = super().minimumSizeHint()
        return QSize(max(sh.width(), self._floor()), sh.height()) if self._tail else sh

    def _relayout_free_elide(self):
        if not self._tail:
            return super()._relayout_free_elide()
        w = max(0, self.width() - 2)
        if not w:
            return QLabel.setText(self, self._full)
        head = self._full[:len(self._full) - len(self._tail)]
        room = int(w - QFontMetricsF(self.font()).horizontalAdvance(self._tail))
        QLabel.setText(self, self.fontMetrics().elidedText(head, Qt.TextElideMode.ElideRight, max(0, room))
                       + self._tail)


class _FlagRow(widgets.SpillRow):
    """A compiled flag row: its face (:class:`_FlagLabel`) and its Copy button. It stays ONE line only while
    the whole face fits beside Copy; narrower, Copy spills under the face, which then has the row's whole
    width. Kept on one line, the ~125-170 px docked Inspector read 'h… → 14870 [Copy]' at 100% and pushed
    the column past 170 px at 150%. The size hints stay SpillRow's: the floor is the wider half, and the
    hint never asks for the whole name (the face's sizeHint feeds the spill threshold alone)."""

    def __init__(self, face, copy):
        super().__init__(face, copy, margins=(0, 0, 0, 0))

    def _one_line_width(self) -> int:
        m = self._box.contentsMargins()
        return (m.left() + m.right() + self._lead.sizeHint().width() + self.ROW_GAP
                + self._tail.sizeHint().width())

    def sizeHint(self):
        m = self._box.contentsMargins()
        return QSize(m.left() + m.right() + self._lead.minimumSizeHint().width() + self.ROW_GAP
                     + self._tail.sizeHint().width(), QWidget.sizeHint(self).height())


def sim_horizon(raw) -> int:
    """How far the sim may run, in ticks: five minutes, or the field's own countdown ([behavior] timer /
    [siege] timer) plus half a minute when that is longer -- capped at an hour so the timeline's memory and a
    forward scrub stay bounded. A flat five minutes hid a 10-minute siege's later waves and its timer reaching zero."""
    secs = 0
    for key in ("behavior", "siege"):
        t = (raw or {}).get(key) or {}
        if isinstance(t, dict) and isinstance(t.get("timer"), int):
            secs = max(secs, t["timer"])
    want = (secs + 30) * behaviorsim.TICKS_PER_SEC if secs else SIM_HORIZON_TICKS
    return max(SIM_HORIZON_TICKS, min(SIM_HORIZON_CAP, want))


#: two members of one unit closer than this (Chebyshev, world units) share ONE "name xN" label -- a display
#: rule for a squad standing in a knot ([siege]'s park ranks them 400u apart, and a rank chains). It was
#: written as 2.5 x the old 192u jam ring; the span is kept, and the jam guide is each row's own reach now.
KNOT_SPAN_U = 480


def post_guides(raw, handles, base=None) -> dict:
    """The drag guide for each post and the player's spawn (:meth:`StageCanvas.set_guides`), from
    ``crowding.guide`` -- the rule Check judges with, so a ring the drag turns red is a pair Check reports.
    ``base``: the field's folder, where a carried stock object's own script gives its size, as for Check."""
    first = {}
    for i, n in enumerate((raw or {}).get("npc", []) or []):
        if isinstance(n, dict) and isinstance(n.get("name"), str):
            first.setdefault(n["name"], i)
    out = {}
    for h in handles or []:
        if h["kind"] == "post" and h["id"][0] == "pos" and h["id"][1] in first:
            key = f"npc:{first[h['id'][1]]}"
        elif h["kind"] == "player":
            key = "player"
        else:
            continue
        g = crowding.guide(raw, key, base=base)
        if g is not None:
            out[h["id"]] = g
    return out


def _wrap_words(words, fm, room) -> list:
    """``words`` broken into lines no wider than ``room`` px in ``fm`` (a word wider than the room
    keeps a line of its own): the placards' one wrapper, for the pass that paints them and for the
    fit that leaves a docked one its band."""
    lines, cur = [], ""
    for w in words.split():
        nxt = f"{cur} {w}" if cur else w
        if cur and fm.horizontalAdvance(nxt) > room:
            lines.append(cur)
            nxt = w
        cur = nxt
    lines.append(cur)
    return lines


class StageCanvas(QGraphicsView):
    """The behavior geometry as a chart: +z up-screen (the layout probe's frame, so the two
    instruments agree), Ctrl+scroll zoom / Ctrl+0 fit / Ctrl+1 1:1 (the atlas grammar). Posts
    and labels are screen-fixed furniture (the nameplate trick); rings and routes are real
    world geometry and scale with the zoom.

    Rung C adds EDIT mode: draggable handles over every writable point (the pure ids from
    :func:`behaviorscan.stage_handles`), a resize grip on the selected unit's rings, the
    layout-probe guides (world compass, the dragged row's jam ring -- :meth:`set_guides` --, live
    coordinates while dragging), and painted sweep verdicts. The canvas never touches the raw dict — a drag
    ends in ONE callback (``on_move``/``on_radius``/``on_insert``/``on_delete``) and the
    host doc owns the write + the undo step.

    SUBCLASS SEAM (the Cutscene stage rides this): everything except :meth:`_draw` is
    model-agnostic — frame/zoom/fit, the anchor/child/label primitives (the GC laws live
    there, inherit them, never copy), the drag machinery keyed on ``stage_handles``-schema
    rows, and the de-collision pass. A subclass overrides ``_draw`` (call ``_reset_scene()``
    first, ``_draw_handles()`` + ``_decollide_labels()`` last) and hands its own handles' jam
    guides to :meth:`set_guides`. Any screen-fixed text it paints that is no name -- a message, a
    placard -- goes through :meth:`_add_placard`, so the pass fits it to the stage (never a fit of
    its own: tests/test_workspace_stage_text_b9.py), and a draw with nothing to place ends in
    :meth:`_draw_empty`, which keeps the empty stage at its fit."""

    def __init__(self, palette, *, scale=100, on_move=None, on_radius=None,
                 on_insert=None, on_delete=None):
        super().__init__()
        self.pal = palette
        self._model = None
        self._selected = None                     # unit whose rings are lit
        self._scale = scale if scale in range(50, 301) else 100
        self._zoom = 1.0
        self._fit_pending = False
        self._edit = False
        self._handles = []                        # behaviorscan.stage_handles rows
        self._guides = {}                         # {handle id: (reach, others)} -- set_guides
        self._hint_yielded = False                # the zoom hint hid for the drag's chip (_update_coords)
        self._hint_corner = _HINT_CORNERS[0]      # where the zoom hint stands (_decollide_labels picks it)
        self._verdicts = None                     # behaviorscan.SweepResult (persists redraws)
        self._drag = None                         # live drag state, cleared by every _draw
        self._redraw_owed = False                 # a redraw asked for MID-DRAG, paid at the drop
        self._move_items = []                     # [{anchor, handle}] rebuilt per draw
        self._grip_items = []                     # [{anchor, rid, cx, cz, r, outline}]
        self._sim_items = []                      # rung E1: the stepper's live layer (only
        self._sim_mode = False                    # these churn per tick — never the scene)
        self._labels = []                         # every _label call, for the de-collision pass
        self._markers = []                        # every _marker's (anchor, r): labels avoid them
        self._placards = []                       # every _add_placard's (item, its whole words): fitted per pass
        self._empty = False                       # the draw had nothing to place: the stage stands at its fit
        self._dpal, self._dpal_of = None, None    # derive(self.pal), and the palette it was derived from (_derived)
        self.on_sim_click = None                  # sim mode's one input: click = move player
        self.on_move = on_move
        self.on_radius = on_radius
        self.on_insert = on_insert
        self.on_delete = on_delete
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setBackgroundBrush(QColor(palette["surface"]))
        self.setAccessibleName("Behavior stage")
        self.setAccessibleDescription(
            "The field's behavior geometry: unit posts, routes, refuges, scan boxes, and the "
            "selected unit's engagement radii")
        self._hint = QLabel("Ctrl+scroll zooms · Ctrl+0 fits", self.viewport())
        self._hint.setObjectName("behaviorHint")   # selector-scoped (the round-9 census law)
        self._hint.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        # the edit-mode guides: a WORLD compass (the laying-out skill's cardinal law — the
        # room's FRONT is -z, the camera side, which this frame draws DOWN-screen) and the
        # live coordinate readout while a drag is in flight
        self._compass = QLabel("+z back ▲ · −z front (camera) ▼ · +x east ▶", self.viewport())
        self._compass.setObjectName("behaviorHint")
        self._compass.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._compass.hide()
        self._coords = QLabel("", self.viewport())
        self._coords.setObjectName("behaviorHint")
        self._coords.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._coords.hide()
        # a pan's judgement, paid once the scroll settles (scrollContentsBy): a hand drag scrolls per mouse move
        self._pan_settle = QTimer(self)
        self._pan_settle.setSingleShot(True)
        self._pan_settle.setInterval(_PAN_SETTLE_MS)
        self._pan_settle.timeout.connect(self._after_pan)
        self._style_hint()

    # -- text + geometry (CALIBRE) --
    def _font(self, pt, bold=False):
        weight = QFont.Weight.DemiBold if bold else QFont.Weight.Normal
        return QFont("Segoe UI", max(1, round(pt * self._scale / 100)), weight)

    def _k(self, v):
        """A screen-px dimension at the text-size dial (backdrop.py's V15 rule): label offsets, marker
        dots, handle squares and sim dots grow with the labels beside them. Fixed px under fonts that
        tripled at 300% put the labels across their own markers and each other."""
        return v * self._scale / 100

    def set_scale(self, pct):
        pct = pct if pct in range(50, 301) else 100
        if pct == self._scale:
            return
        self._scale = pct
        self._style_hint()
        self._redraw()

    def retheme(self, palette):
        self.pal = palette
        self.setBackgroundBrush(QColor(palette["surface"]))
        self._style_hint()                         # no draw: the host re-renders the model after a retheme

    def _derived(self, key):
        """A DERIVED palette token (editor/theme.py ``derive``: ``warn_text``, ``error_text``, ...) for the
        palette the stage holds NOW -- the stage's one road to them, re-derived whenever ``self.pal`` is another
        palette (a retheme), so a redraw after a theme switch inks from the new one.

        THE STAGE'S WORDS TAKE THE *_text RUNG, NEVER THE RAW STATUS HUE. Every name the stage paints sits on
        its ground, ``surface`` (the view's background brush), and is TEXT -- a refuge's flag, a jam's
        '✕ off-mesh', a hug's 'Nu from a wall', a pursuit's caption, the Cutscene stage's 'step N stalls here'
        and its 'N movement targets unresolved' placard. Inked in the raw hue they measured under the 4.5 text
        floor on that ground: warn 3.31 in solarized-light, 4.05 in solarized-dark, 4.30 in light; error 3.10
        in solarized-dark, 3.12 in nord. ``*_text`` is the same hue moved until it clears 4.5 on bg, surface and
        surface_2 (``_text_token``). The markers, pens and lines beside those words keep the canonical hue: a
        shape's floor is 3.0, and every raw status hue clears it on ``surface`` in all 8 palettes (the lowest,
        error in solarized-dark, 3.10). Fenced by tests/test_workspace_status_ink_b9.py."""
        if self._dpal_of is not self.pal:
            self._dpal, self._dpal_of = derive(self.pal), self.pal
        return self._dpal[key]

    def _redraw(self):
        """A full redraw the HOST did not ask for with a new model (a sweep verdict landing from its
        worker, a retheme, the text dial). Mid-drag it is OWED, not run: ``_draw`` clears the scene and
        with it the grabbed item, so a verdict arriving 0.5 s into a drag silently dropped the author's
        drag. The drop pays the debt (:meth:`_end_drag`); any full draw before then pays it too."""
        if self._drag:
            self._redraw_owed = True
            return
        self._draw()

    def _style_hint(self):
        surf = QColor(self.pal["surface"])
        # THE CHIPS' SIZE IS IN THE SHEET, because a setFont here was dead: the app sheet's QWidget rule
        # out-ranks setFont, so the chips rendered at BODY size (425 px of compass on a 629 px stage at
        # 150%) and took the tiers the stage's names needed. The caption rung at the dial -- the size of the
        # stage's own names, and the app's floor -- set in the chip's own object-name rule, which out-ranks
        # the app sheet.
        sheet = ("QLabel#behaviorHint {"
                 f"color: {self.pal['muted']};"
                 f"background: rgba({surf.red()},{surf.green()},{surf.blue()},0.86);"
                 f"font-size: {style.type_px('type_caption', self._scale)}px;"
                 "border-radius: 9px; padding: 2px 9px; }")
        for lab in (self._hint, self._compass, self._coords):
            lab.setStyleSheet(sheet)
        self._coords.setStyleSheet(sheet.replace(self.pal["muted"], self.pal["text"], 1))
        self._place_hint()

    def _hint_wanted(self) -> bool:
        """Whether the idle zoom hint belongs on the stage at its size (a subclass may say no: the Cutscene
        stage hides it on a short stage). Never consulted to show it over a drag's chip (``_hint_yielded``)."""
        return True

    def _place_hint(self):
        """Pin the chips to their corners: the zoom hint to the one it stands in (``_hint_corner``; the label
        pass picks it, :meth:`_decollide_labels`), the compass top-left, the drag's chip bottom-left."""
        self._hint.adjustSize()                    # measure AFTER polish -- construction adjustSize lies
        vp = self.viewport()
        self._hint.move(*self._hint_spot(self._hint_corner))
        self._compass.adjustSize()
        self._compass.move(10, 8)                  # top-left: clear of the zoom hint's corner
        self._coords.adjustSize()
        self._coords.move(10, vp.height() - self._coords.height() - 8)

    def _hint_spot(self, corner):
        """The zoom hint's top-left in viewport px when it stands in ``corner`` (one of ``_HINT_CORNERS``), at
        its current size: 10 px in from a side, 8 px from the top or the bottom."""
        vp = self.viewport()
        x = vp.width() - self._hint.width() - 10 if corner.endswith("right") else 10
        y = vp.height() - self._hint.height() - 8 if corner.startswith("bottom") else 8
        return x, y

    def _set_hint_corner(self, corner):
        self._hint_corner = corner
        self._place_hint()

    def _marker_boxes(self, *, exact=False):
        """Every marker dot as the viewport-px box ``(x0, y0, x1, y1)`` it takes up with its breathing room
        (``_k(2)``): the ground the names keep off, and the zoom hint's too. The label pass places on the
        whole pixel ``mapFromScene`` gives; ``exact`` maps the anchor as it PAINTS (the view's transform, no
        rounding) -- the zoom hint's ground, since a name the whole pixel called clear painted a tenth of a
        pixel into it. Raises RuntimeError when the scene was rebuilt under a stale list."""
        gap = self._k(2)
        vt = self.viewportTransform()
        out = []
        for a, r in self._markers:
            p = vt.map(a.pos()) if exact else self.mapFromScene(a.pos())
            x0, y0 = p.x() - r - gap, p.y() - r - gap
            out.append((x0, y0, x0 + 2 * (r + gap), y0 + 2 * (r + gap)))
        return out

    def _name_boxes(self):
        """Every stage name as the viewport-px box ``(x0, y0, x1, y1)`` it paints in now (mapped exactly, as
        :meth:`_marker_boxes` with ``exact``). Raises RuntimeError when the scene was rebuilt under a stale
        list."""
        vt = self.viewportTransform()
        out = []
        for lab in self._labels:
            b = vt.map(lab["anchor"].pos())
            t = lab["item"]
            br = t.boundingRect()
            x0, y0 = b.x() + t.pos().x(), b.y() + t.pos().y()
            out.append((x0, y0, x0 + br.width(), y0 + br.height()))
        return out

    def _placard_boxes(self):
        """Every text the stage paints that is NOT a name -- the Cutscene stage's 'N movement targets
        unresolved' placard (top-left of the scene), an empty stage's message (:meth:`_add_placard`) --
        as the viewport-px box ``(x0, y0, x1, y1)`` it paints in now. A placard is there to be read
        (cutscenedoc: dropped legs must be SAID), so the names keep off it as off a dot (:meth:`_place_labels`),
        and the zoom hint as off a name. Read from the scene itself, so the names keep off any top-level text
        without its registering: one ``_child`` never stamped (data slot 2) -- never found by walking
        ``parentItem()``, the ownership-flip call. But only a text added through :meth:`_add_placard` is FITTED
        to the stage (:meth:`_fit_placard`), so every one goes through it: the stage's two modules call
        ``addSimpleText`` in ``_label`` and ``_add_placard`` alone (tests/test_workspace_stage_text_b9.py)."""
        vt = self.viewportTransform()
        out = []
        for it in self._scene.items():
            if isinstance(it, QGraphicsSimpleTextItem) and it.data(2) is None and it.isVisible():
                r = it.deviceTransform(vt).mapRect(it.boundingRect())
                out.append((r.left(), r.top(), r.left() + r.width(), r.top() + r.height()))
        return out

    def _hint_corners(self):
        """The corners where the zoom hint, at its current size, covers no marker dot, no name (where the
        names stand now) and no placard (:meth:`_placard_boxes`), and meets no other chip the author can see
        (the compass; a drag's chip), in the order it tries them (``_HINT_CORNERS``). Empty on a scene
        rebuilt under a stale list: no corner is known to be clear there."""
        try:
            ground = self._marker_boxes(exact=True) + self._name_boxes() + self._placard_boxes()
        except RuntimeError:
            return []
        others = [ch.geometry().adjusted(-_CHIP_GAP, -_CHIP_GAP, _CHIP_GAP, _CHIP_GAP)
                  for ch in (self._compass, self._coords) if not ch.isHidden()]
        w, h = self._hint.width(), self._hint.height()
        out = []
        for corner in _HINT_CORNERS:
            x, y = self._hint_spot(corner)
            if any(x0 < x + w and x < x1 and y0 < y + h and y < y1 for x0, y0, x1, y1 in ground):
                continue                           # a dot, name or placard under it (QRectF.intersects' rule)
            if not any(o.intersects(QRect(x, y, w, h)) for o in others):
                out.append(corner)
        return out

    # -- public --
    def set_model(self, model, selected=None, *, refit=False, handles=None):
        """New geometry (+ the unit whose rings light). ``refit`` on a FIELD change only -- a
        same-field re-render keeps the user's zoom/pan (the map's own contract). ``handles``
        is the edit mode's draggable-point list (None outside edit mode)."""
        self._model = model
        self._selected = selected
        self._handles = handles or []
        if refit:
            self.resetTransform()
            self._zoom = 1.0
            self._fit_pending = True
        self._draw()

    def set_guides(self, guides):
        """The jam guide each draggable handle carries: ``{handle id: (reach, others)}`` -- the room the
        handle's row takes up (its collision reach, world units) and the solid things it must keep clear
        of, ``[(label, x, z, reach)]``, already filtered to what can be on the floor with it. While the
        handle is dragged, a dashed ring at its own reach rides along. Where it comes closer to another
        than their two reaches -- where the engine stops a walker (EventCollision.cs) -- both rings turn
        the warning ink and the coordinates chip names the other. A handle not named here has no ring.
        The host builds this from the rule its own check judges with (:func:`post_guides`; the Cutscene
        stage, the build's walk obstacles), so the canvas never invents a distance."""
        self._guides = dict(guides or {})

    def set_edit(self, on):
        """Edit mode: handles + guides appear; panning stays (a drag starts only ON a
        handle). The host re-feeds set_model with handles right after."""
        on = bool(on)
        if on == self._edit:
            return
        self._edit = on
        self._compass.setVisible(on)
        if not on:
            self._handles = []
        self._draw()

    def set_verdicts(self, res):
        """Paint (or clear, with None) a sweep's verdicts. They persist across redraws
        until the host replaces them — a re-render must not silently un-say a finding."""
        self._verdicts = res
        self._redraw()

    def select_unit(self, name):
        if name != self._selected:
            self._selected = name
            self._draw()

    # -- rung E1: the tick-stepper's live layer --
    def set_sim_mode(self, on):
        self._sim_mode = bool(on)
        if not on:
            self.set_sim(None)

    def set_sim(self, state):
        """Draw (or clear, with None) one sim snapshot: a filled dot per living unit at its
        SIMULATED position, an ✕ where one died, and the sim player. Only these items churn
        per tick — a full scene rebuild at 30 Hz would burn the user's pan/zoom."""
        for it in self._sim_items:
            try:
                self._scene.removeItem(it)
            except RuntimeError:                   # scene rebuilt underneath (a _draw ran)
                pass
        self._sim_items = []
        if not state:
            return
        pal = self.pal

        def dot(x, z, color, *, filled, r=5, tag="sim"):
            sx, sy = self._pt(x, z)
            r = self._k(r)                         # screen px at the dial, like every marker
            pen = QPen(QColor(color), 1.4)
            pen.setCosmetic(True)
            brush = QBrush(QColor(color)) if filled else QBrush(Qt.BrushStyle.NoBrush)
            it = self._scene.addEllipse(sx - r, sy - r, 2 * r, 2 * r, pen, brush)
            it.setFlag(it.GraphicsItemFlag.ItemIgnoresTransformations)
            it.setPos(sx, sy)
            it.setRect(-r, -r, 2 * r, 2 * r)
            it.setData(0, tag)
            self._sim_items.append(it)

        for u in state["units"].values():
            if u.get("dormant"):
                continue
            if u["alive"]:
                dot(u["x"], u["z"], pal["text"], filled=True)
            else:
                dot(u["x"], u["z"], pal["muted"], filled=False, r=4, tag="simdead")
        px, pz = state["player"]
        dot(px, pz, pal["text"], filled=False, r=8, tag="simplayer")
        dot(px, pz, pal["text"], filled=True, r=2, tag="simplayer")

    # -- frame mapping: +z is UP-screen (scene y grows down) --
    @staticmethod
    def _pt(x, z):
        return (x * _WORLD, -z * _WORLD)

    def _fit(self):
        r = self._drawn_rect or self._scene.sceneRect()
        if r.isEmpty():
            return
        vw, vh = max(1, self.viewport().width()), max(1, self.viewport().height())
        band = self._docked_band()                 # a docked placard's rows: the drawing fits below them
        z = min(vw / max(1.0, r.width()), max(1, vh - band) / max(1.0, r.height())) * 0.94
        z = max(_ZOOM_MIN, min(3.0, z))
        self.resetTransform()
        self.scale(z, z)
        self._zoom = z
        self._make_band(band)
        self.centerOn(self._scene.sceneRect().center())
        self._decollide_labels()

    _drawn_rect = None                             # the rect the last draw set, before any band (_make_band)

    def _make_band(self, band=None):
        """Give a docked placard its band: the scene's rect is the drawn one grown upward by the band, in
        scene units at the zoom the stage set (``_zoom``, never read back from the view). Centring is Qt's
        own when the whole rect fits the stage -- it ignores ``centerOn`` -- so the band is made part of
        what it centres, and the drawing comes out below it. A draw with nothing docked leaves its rect
        as drawn. Returns whether the rect changed: the stage then moved under the names and the hint."""
        if self._drawn_rect is None:
            return False
        band = self._docked_band() if band is None else band
        r = self._drawn_rect
        if band > 0:
            r = r.adjusted(0, -band / max(1e-6, self._zoom), 0, 0)
        if self._scene.sceneRect() == r:
            return False
        self._scene.setSceneRect(r)
        return True

    def _docked_band(self) -> float:
        """How tall the docked placards stand at the stage's top, wrapped to its width (screen px):
        the band the fit leaves them. On a short stage the 'not drawn' note was painted across the
        room's walls, its dots and its names (render-caught at 150%)."""
        vw = max(1, self.viewport().width())
        band = 0.0
        for t in getattr(self, "_docked", []):
            try:
                fm = QFontMetricsF(t.font())
                words = t.toolTip()
            except RuntimeError:
                continue
            n = len(_wrap_words(words, fm, max(1.0, vw - self._k(16))))
            band += self._k(6) + fm.height() + (n - 1) * fm.lineSpacing() + self._k(4)
        return band

    def _decollide_labels(self):
        """Shuffle overlapping labels to free vertical tiers. Labels live in SCREEN px
        (zoom-immune furniture), so what collides depends on the current transform —
        the pass re-runs after every draw, fit, zoom step and resize. Anchors never move;
        only each text child's dy shifts, so the leader point stays honest.

        A tier is HALF the label's own height (its font's, +1 px), not a fixed 13 px: the fonts follow
        the text-size dial, and six 13 px tiers reached 78 px -- under two label heights at 300%, so a
        knot of names overprinted. Half-height tiers shift a label only as far as it must, and
        ``_LABEL_TIERS`` of them reach six label heights at every dial setting. Measured natively over
        the demo field, an eight-post knot and a bottom-edge route at 100-300% (and the default
        window's short 150% stage): no overlap, no label on a dot, every label inside the viewport --
        the fixed step overprinted three pairs at 300% and left two labels clipped at 150%
        (tests/test_workspace_behavior_cutscene_b7.py, the native label fence). A label the pass leaves
        under one of the stage's chips moves, last, to a free tier clear of them when one is left.

        THE NAMES OUTRANK THE CHIPS. A name with no free tier left stayed under the chip -- natively 29
        names under the compass or the zoom hint over 144 split drags, 'player spawn' under the compass
        on the default window's 150% stage. So a chip some name is still under gives way (hides), and the
        names are placed again without it. Every pass first re-offers each chip the stage wants
        (:meth:`_chip_wanted`), so a guide comes back as soon as a draw, fit, zoom step or resize finds it
        room: one cramped moment never costs the author the compass for good. (A second corner for the
        compass was measured and dropped: where names crowd it, it is wider than half the stage, and the
        top-right covered a name in every one of those drags too.)

        THE ZOOM HINT YIELDS TO EVERY DOT AND NAME. It stood at its home corner whatever was under it, so
        on a short stage it painted over marker dots (natively: behavior:edit at 150%), and a name under it
        was moved off its own marker to make room. It is the stage's least chip -- an idle reminder -- so
        the names are placed without it, and it then takes the first of ``_HINT_CORNERS`` that covers no
        dot and no name and meets no other chip (:meth:`_hint_corners`); with none clear it gives way. Each
        pass starts it from home again, so it is re-judged on every draw, fit, zoom step, resize and
        text-size change, never left where an earlier stage put it -- and after a pan, once it rests
        (:meth:`scrollContentsBy`); a pass run for any other reason pays a pan's judgement still owed.

        THE PLACARDS ARE FITTED FIRST (:meth:`_fit_placard`): each wraps to the stage it stands on before the
        names and the hint are placed against the box it will paint in."""
        self._pan_settle.stop()                    # this pass is the judgement a pan's settle timer owed
        self._fit_placard()
        self._compass.setVisible(self._chip_wanted(self._compass))
        self._place_hint()                         # every chip at its size for this dial and stage
        crowded = set()
        for _ in range(2):                         # the names first: the compass is the one chip they weigh
            crowded = self._place_labels()
            if not crowded:                        # every name is clear (or the scene went stale)
                break
            for ch in crowded:
                ch.hide()
        want = self._chip_wanted(self._hint)
        spots = self._hint_corners() if want and crowded is not None else []
        self._set_hint_corner(spots[0] if spots else _HINT_CORNERS[0])
        # shown once, in its corner -- never hidden and re-shown inside a pass. A stale scene judges nothing:
        # the hint stays home, as before the corners
        self._hint.setVisible(want and (bool(spots) or crowded is None))

    def _chip_wanted(self, ch) -> bool:
        """Whether a stage chip belongs on the stage before any name is weighed against it: the compass in
        edit mode, the zoom hint while the stage wants it (``_hint_wanted``) and no drag's chip holds its
        line (``_hint_yielded``). Never the zoom hint on an empty stage: it does not zoom (:meth:`_draw_empty`),
        so 'Ctrl+scroll zooms' would name a step it refuses."""
        if ch is self._compass:
            return self._edit
        return not self._empty and self._hint_wanted() and not self._hint_yielded

    def _place_labels(self):
        """One placement of every name at the current transform and chip corners (see
        :meth:`_decollide_labels`). Returns the chips a name is still under -- no free tier left for it --
        or None when the scene was rebuilt under a stale list."""
        vw, vh = self.viewport().width(), self.viewport().height()
        ground = _Ground()
        try:                                       # every marker dot is occupied ground: a label
            for box in self._marker_boxes():       # pushed onto a dot hid it ('player spawn' on Cid)
                ground.add(*box)
        except RuntimeError:                       # scene rebuilt under a stale list
            return None
        for box in self._placard_boxes():          # ...and so is a placard: the Cutscene stage's 'N movement
            ground.add(*box)                       # targets unresolved' line had names painted across it
        chips, owners = _Ground(), []              # the stage's own chip the names weigh: the edit compass
        for ch in self._chips():
            g = ch.geometry()
            chips.add(g.x(), g.y(), g.x() + g.width(), g.y() + g.height())
            owners.append((ch, (g.x(), g.y(), g.x() + g.width(), g.y() + g.height())))
        onstage = (lambda x0, y0, x1, y1: not (y0 < 1 or x0 < 1 or (vw > 40 and x1 > vw - 2)
                                               or (vh > 40 and y1 > vh - 1)))
        under = []                                 # labels the first pass left under a chip
        for lab in self._labels:
            try:
                base = self.mapFromScene(lab["anchor"].pos())
            except RuntimeError:                   # scene rebuilt under a stale list
                return None
            t = lab["item"]
            br = t.boundingRect()
            w, h = br.width(), br.height()
            bx, by = base.x(), base.y()
            cands = self._label_tiers(lab, bx, w, h, vw)
            pick, clipped = None, []
            for dx, dy in cands:                   # prefer a tier that stays in the viewport
                x0, y0 = bx + dx, by + dy          # (all FOUR edges: a caption hung below its leg,
                x1, y1 = x0 + w, y0 + h            # dy > 0, ran off a short stage's bottom)
                if not onstage(x0, y0, x1, y1):
                    clipped.append((dx, dy))
                    continue
                if ground.clear(x0, y0, x1, y1):
                    pick = (dx, dy)
                    break
            if pick is None:                       # overlap-free beats clipped: the first clear
                pick = next(((dx, dy) for dx, dy in clipped     # off-screen tier (every on-screen
                             if ground.clear(bx + dx, by + dy, bx + dx + w, by + dy + h)),   # one hit)
                            cands[0])
            t.setPos(*pick)
            box = (bx + pick[0], by + pick[1], bx + pick[0] + w, by + pick[1] + h)
            ground.add(*box)
            if not chips.clear(*box):
                under.append((t, bx, by, w, h, cands, box))
        # A name under a chip -- the compass's 0.86 wash read 'porter · pooled' as half a word -- moves to a
        # tier on the stage clear of every chip, label and marker, if one is left. It goes LAST, once every
        # label has its ground: a first pass that treated the chips as ground pushed other names off a short
        # stage, and this one takes no tier another label holds. With none free it stays where it was, and
        # the chip over it is named to the caller, which gives the name the chip's place (_decollide_labels).
        crowded = set()
        for t, bx, by, w, h, cands, box in under:
            ground.remove(*box)
            for dx, dy in cands:
                x0, y0, x1, y1 = bx + dx, by + dy, bx + dx + w, by + dy + h
                if onstage(x0, y0, x1, y1) and chips.clear(x0, y0, x1, y1) and ground.clear(x0, y0, x1, y1):
                    t.setPos(dx, dy)
                    box = (x0, y0, x1, y1)
                    break
            else:
                x0, y0, x1, y1 = box
                crowded.update(ch for ch, (a0, b0, a1, b1) in owners
                               if a0 < x1 and x0 < a1 and b0 < y1 and y0 < b1)
            ground.add(*box)
        return crowded

    def _label_tiers(self, lab, bx, w, h, vw):
        """A label's candidate offsets ``(dx, dy)`` from its anchor, nearest first: its own side and the
        marker's other side, each up to ``_LABEL_TIERS`` half-heights up, then down. ``bx`` is the anchor's
        viewport x, ``w``/``h`` the label's size, ``vw`` the viewport width."""
        step = (h + 1) / 2                         # one tier = HALF this label's own height
        own = lab["dx"]
        other = -own - w                           # the same gap, on the marker's other side
        if vw > 40 and bx + own + w > vw - 2:
            own, other = other, own                # off the right edge: mirror to the left
        sides, down = [], []
        for k in range(0, _LABEL_TIERS + 1):       # nearest tier first, BOTH sides of the own
            sides += [(own, lab["dy"] - step * k), (other, lab["dy"] - step * k)]
            if k:                                  # marker before a climb (a climbed name sat
                down += [(own, lab["dy"] + step * k), (other, lab["dy"] + step * k)]
        # a DOWN tier must clear the anchor's own marker row (r≈5 + breathing room, at the dial):
        # the first down candidate from dy=-16 lands the text ACROSS the dots
        # (snap-caught strike-through on the ×N cluster labels)
        clear = self._k(8)
        return sides + [(dx, dy) for dx, dy in down if dy >= clear or dy + h <= -clear]

    def _chips(self):
        """The stage's chips the names weigh, as the author can see them now: the edit compass, which the
        label pass keeps names out from under. Never the zoom hint -- it yields to the names, and takes a
        corner they leave (:meth:`_decollide_labels`). Read from the widget itself."""
        return [ch for ch in (self._compass,) if not ch.isHidden()]

    def paintEvent(self, ev):                      # noqa: N802 (Qt override)
        if self._fit_pending:                      # deferred to the first REAL paint: at set_model
            self._fit_pending = False              # time the tab may be hidden, the viewport stale
            self._fit()
        super().paintEvent(ev)

    def resizeEvent(self, ev):                     # noqa: N802 (Qt override)
        """The chips are pinned to the viewport's corners and the names ride the scene, so a resize moves
        one against the other: re-pin the chips, settle the zoom hint (``_hint_wanted``), then let the names
        re-negotiate their tiers against where the chips are NOW. Only a draw, a fit or a zoom step ran the
        pass before, so dragging the split left a name under the compass or the zoom hint (natively at 150%
        and 300%) and once pushed one past the stage edge. Not mid-drag: the drop's redraw owns that.
        The pass also settles which chips show (:meth:`_decollide_labels`: the names outrank them). An empty
        stage is fitted again instead (:meth:`_draw_empty`: it stands at its fit), which runs the pass."""
        super().resizeEvent(ev)
        if self._drag:                             # the chips keep their places; the hint keeps its yield
            self._place_hint()
            self._hint.setVisible(not self._hint.isHidden() and self._hint_wanted() and not self._hint_yielded)
        elif self._empty:
            self._fit()
        else:
            self._decollide_labels()

    def scrollContentsBy(self, dx, dy):            # noqa: N802 (Qt override)
        """A pan -- a plain wheel, the hand drag, a scroll bar, ``ensureVisible`` -- scrolls the viewport's
        pixels AND its child widgets (``QWidget.scroll``), so the chips rode the content: the zoom hint left
        its corner and the compass slid off the stage. Pin them back at once, then judge the names and the
        hint again against the stage they now stand over once the pan has rested ``_PAN_SETTLE_MS`` (the
        single-shot restarts per step: a pass per mouse move would cost a big field its smooth pan, and it
        never runs inside a fit's or a draw's own scroll). Mid-drag the chips only re-pin: the drop's redraw
        owns the judgement, as on a resize."""
        super().scrollContentsBy(dx, dy)
        if getattr(self, "_pan_settle", None) is None:   # a scroll inside the constructor: no chips yet
            return
        self._place_hint()
        if not self._drag:
            self._pan_settle.start()

    def _after_pan(self):
        if not self._drag:                         # a drag begun since the pan: its drop judges
            self._decollide_labels()

    def wheelEvent(self, event):                   # noqa: N802 (Qt override)
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            if self._empty:                        # nothing to zoom to: the message stays at its fit
                event.accept()
                return
            f = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
            z = max(_ZOOM_MIN, min(_ZOOM_MAX, self._zoom * f))
            if z != self._zoom:
                self.scale(z / self._zoom, z / self._zoom)
                self._zoom = z
                self._decollide_labels()           # screen-px labels re-negotiate per zoom
            event.accept()
            return
        super().wheelEvent(event)

    def keyPressEvent(self, event):                # noqa: N802 (Qt override)
        if self._drag and event.key() == Qt.Key.Key_Escape:
            self._cancel_drag()                    # Esc mid-drag: put it back, write nothing
            event.accept()
            return
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            if event.key() == Qt.Key.Key_0 or (event.key() == Qt.Key.Key_1 and self._empty):
                self._fit()                        # an empty stage's 1:1 is its fit (_draw_empty)
                event.accept()
                return
            if event.key() == Qt.Key.Key_1:
                self.resetTransform()
                self._zoom = 1.0
                self._decollide_labels()
                event.accept()
                return
        super().keyPressEvent(event)

    # -- rung C: the drag machinery. Mouse handlers are thin wrappers over the world-frame
    # methods below (the testable seam, the suite's own convention): press resolves an item
    # to a handle/grip, move updates ONLY the grabbed items + guides, release commits ONE
    # callback and the host's re-render redraws everything.
    def _resolve_grab(self, item):
        """Resolve an itemAt() hit to ('handle', i) / ('grip', i) / None from the hit item
        ALONE. NEVER walk parentItem() here: when it returns None (any tag-miss hit — a
        route leg, a label, a ring) shiboken flips the wrapper Python-owned, and the
        wrapper's death then DELETES the C++-owned item (studies/pyside-gc-crash).
        Children carry their anchor's tag in data slots 2/3 (``_child`` stamps them)."""
        if item is None:
            return None
        try:
            for tag, payload in ((item.data(0), 1), (item.data(2), 3)):
                if tag == "handle":
                    return ("handle", int(item.data(payload)))
                if tag == "ringgrip":
                    return ("grip", int(item.data(payload)))
        except RuntimeError:                       # a stale itemAt wrapper: treat as a miss
            pass
        return None

    def _begin_drag(self, grab):
        kind, i = grab
        if kind == "handle":
            if not 0 <= i < len(self._move_items):
                return False
            row = self._move_items[i]
            h = row["handle"]
            d = {"kind": "move", "row": row, "x": h["x"], "z": h["z"], "guide": None}
            g = self._guides.get(h["id"])
            if g is not None:                      # the jam guide rides the drag
                d["guide"] = {"reach": float(g[0]), "others": list(g[1]), "hits": [], "items": []}
                self._paint_guide(d)
            self._drag = d
        else:
            if not 0 <= i < len(self._grip_items):
                return False
            g = self._grip_items[i]
            self._drag = {"kind": "ring", "g": g, "r": g["r"]}
        self._update_coords()
        return True

    def _drag_world(self, x, z):
        """One drag step, WORLD coords (the tests drive this directly)."""
        d = self._drag
        if not d:
            return
        if d["kind"] == "move":
            d["x"], d["z"] = int(round(x)), int(round(z))
            sx, sy = self._pt(d["x"], d["z"])
            d["row"]["anchor"].setPos(sx, sy)
            if d["guide"] is not None:
                self._paint_guide(d)
        else:
            g = d["g"]
            from . import behaviorscan as _bs
            # the CHEBYSHEV reach, the test the ring draws: the square's edge follows the cursor wherever
            # it is grabbed along it (a Euclidean read grew a corner drag by up to 41%)
            d["r"] = max(_bs.RADIUS_FLOOR, int(round(max(abs(x - g["cx"]), abs(z - g["cz"])))))
            rr = d["r"] * _WORLD
            sx, sy = self._pt(g["cx"], g["cz"])
            g["outline"].setRect(sx - rr, sy - rr, 2 * rr, 2 * rr)
            g["anchor"].setPos(sx + rr, sy)
        self._update_coords()

    def _end_drag(self):
        """Commit: exactly one callback; the host's re-render rebuilds the scene."""
        d, self._drag = self._drag, None
        self._coords.hide()
        if self._hint_yielded:                     # the zoom hint gave the chip its line: give it back --
            self._hint_yielded = False             # where no name needs it (the pass settles the chips)
            self._decollide_labels()
        if not d:
            return
        if d["kind"] == "move":
            for it in (d["guide"] or {}).get("items", []):
                self._scene.removeItem(it)
            h = d["row"]["handle"]
            if (d["x"], d["z"]) != (h["x"], h["z"]) and self.on_move:
                self.on_move(h["id"], d["x"], d["z"])
        else:
            g = d["g"]
            if d["r"] != g["r"] and self.on_radius:
                self.on_radius(g["rid"], d["r"])
        if self._redraw_owed:                      # a redraw deferred by the drag (the host's own
            self._draw()                           # re-render above already paid it if it ran)

    def _cancel_drag(self):
        """Esc mid-drag: no callback, so no write and no undo step. The drag moved only canvas items (the
        grabbed anchor, a ring's outline, its guide rings), so a redraw from the unchanged model puts every
        one of them back; ``_reset_scene`` drops the drag, hides its chip and returns the zoom hint."""
        if not self._drag:
            return
        self._draw()

    def guide_rings(self):
        """``[(x, z, reach, hot)]`` the live drag's guide draws, world units -- the dragged row first,
        then each row it stands too close to (always hot). Empty outside a guided drag."""
        d = self._drag
        g = (d or {}).get("guide") if d and d.get("kind") == "move" else None
        if not g:
            return []
        return ([(d["x"], d["z"], g["reach"], bool(g["hits"]))]
                + [(o[1], o[2], o[3], True) for o in g["hits"]])

    def _paint_guide(self, d):
        """Re-draw the drag's jam guide at ``d``'s point: its own ring, and the ring of every row now
        closer than the two reaches -- both in ``warn_text`` (derived: the base palette lacks it), solid
        and heavier, so a clash reads by weight as well as by hue. World geometry: the ring IS the room
        the row takes up, so it scales with the zoom."""
        g = d["guide"]
        for it in g["items"]:
            self._scene.removeItem(it)
        g["items"] = []
        near = [(math.hypot(d["x"] - o[1], d["z"] - o[2]) / (g["reach"] + o[3]), k, o)
                for k, o in enumerate(g["others"])]
        g["hits"] = [o for ratio, _k, o in sorted(near) if ratio < 1.0]   # tightest first, as Check lists them
        warn = self._derived("warn_text")
        rings = [(d["x"], d["z"], g["reach"], bool(g["hits"]))] + [(o[1], o[2], o[3], True) for o in g["hits"]]
        for x, z, r, hot in rings:
            pen = QPen(QColor(warn if hot else self.pal["muted"]), 1.6 if hot else 1.0)
            pen.setCosmetic(True)
            if not hot:
                pen.setDashPattern([2, 3])
            rr = r * _WORLD
            sx, sy = self._pt(x, z)
            g["items"].append(self._scene.addEllipse(sx - rr, sy - rr, 2 * rr, 2 * rr, pen))

    def _update_coords(self):
        d = self._drag
        if not d:
            return
        if d["kind"] == "move":
            text = f"{d['row']['handle']['label']} · x {d['x']} · z {d['z']}"
            hits = (d["guide"] or {}).get("hits") or []
            if hits:
                text += f" · too close to {hits[0][0]}" + (f" and {len(hits) - 1} more" if len(hits) > 1 else "")
        else:
            text = f"radius {d['r']}u"
        room = max(40, self.viewport().width() - 20 - 2 * 9)          # the viewport, less the chip's own padding
        self._coords.setText(QFontMetrics(self._coords.font()).elidedText(text, Qt.TextElideMode.ElideRight, room))
        self._coords.setToolTip(text)
        self._coords.show()
        self._place_hint()
        # while the live chip would run into the idle zoom hint, the hint gives way -- wherever the hint stands
        # (it may have left the chip's bottom line for a clear corner: _decollide_labels)
        g = self._coords.geometry().adjusted(-_CHIP_GAP, -_CHIP_GAP, _CHIP_GAP, _CHIP_GAP)
        if self._hint.isVisible() and g.intersects(self._hint.geometry()):
            self._hint.hide()
            self._hint_yielded = True

    def mousePressEvent(self, event):              # noqa: N802 (Qt override)
        if self._sim_mode and event.button() == Qt.MouseButton.LeftButton \
                and self.on_sim_click:
            sp = self.mapToScene(event.position().toPoint())
            self.on_sim_click(sp.x() / _WORLD, -sp.y() / _WORLD)
            event.accept()
            return
        if self._edit and event.button() == Qt.MouseButton.LeftButton:
            grab = self._resolve_grab(self.itemAt(event.position().toPoint()))
            if grab and self._begin_drag(grab):
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):               # noqa: N802 (Qt override)
        if self._drag:
            sp = self.mapToScene(event.position().toPoint())
            self._drag_world(sp.x() / _WORLD, -sp.y() / _WORLD)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):            # noqa: N802 (Qt override)
        if self._drag:
            self._end_drag()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def contextMenuEvent(self, event):             # noqa: N802 (Qt override)
        """Right-click on a route point (edit mode): the list ops. The menu is built
        through the ``_route_menu`` seam so tests drive the choices without a popup."""
        if not self._edit:
            return super().contextMenuEvent(event)
        grab = self._resolve_grab(self.itemAt(event.pos()))
        if not grab or grab[0] != "handle":
            return super().contextMenuEvent(event)
        h = self._move_items[grab[1]]["handle"]
        if not h.get("list_id"):
            return super().contextMenuEvent(event)
        self._route_menu(h, event.globalPos())
        event.accept()

    def _route_menu(self, handle, global_pos):
        from PySide6.QtWidgets import QMenu
        menu = QMenu(self)                         # parented to the long-lived stage: without the
        ins = menu.addAction("Insert a point after this one")   # deleteLater every right-click left
        rm = menu.addAction("Delete this point")   # one more dead menu under it (B2's dialog leak)
        try:
            act = menu.exec(global_pos)
        finally:
            menu.deleteLater()
        if act is ins and self.on_insert:
            self.on_insert(handle["list_id"])
        elif act is rm and self.on_delete:
            self.on_delete(handle["list_id"])

    # -- drawing --
    def _fixed(self, item):
        """Screen-fixed chart furniture (labels, post markers) -- readable at any zoom."""
        item.setFlag(item.GraphicsItemFlag.ItemIgnoresTransformations)
        return item

    def _anchor(self, x, z, tag):
        """A zero-size, zoom-immune anchor at a world point: its CHILDREN live in screen px
        (the nameplate trick -- readable furniture at any zoom)."""
        sx, sy = self._pt(x, z)
        anchor = self._scene.addRect(QRectF(0, 0, 0, 0), QPen(Qt.PenStyle.NoPen))
        anchor.setPos(sx, sy)
        anchor.setData(0, tag)
        return self._fixed(anchor)

    def _child(self, item, anchor):
        """Adopt a SCENE-CREATED item as ``anchor``'s child: constructor-parenting hands
        ownership to Python and double-frees (THE GC-CHILD LAW, backdrop.py:_child). Data
        slots 2/3 carry the anchor's own tag so press resolution reads the hit alone —
        never a parentItem() walk, the poison call (studies/pyside-gc-crash)."""
        item.setParentItem(anchor)
        item.setData(2, anchor.data(0))
        item.setData(3, anchor.data(1))
        return item

    def _label(self, text, x, z, *, dx=8, dy=-16, color=None, bold=False, pt=8, tip=None):
        """A screen-fixed label. ``dx``/``dy`` are written at 100% and placed at the dial (``_k``),
        as the font is: a fixed offset under a tripled font put the text across its own marker."""
        anchor = self._anchor(x, z, "label")
        t = self._child(self._scene.addSimpleText(text), anchor)
        t.setFont(self._font(pt, bold))
        t.setBrush(QBrush(QColor(color or self.pal["muted"])))
        dx, dy = self._k(dx), self._k(dy)
        t.setPos(dx, dy)                           # screen px, relative to the anchor
        if tip:
            anchor.setToolTip(tip)
        self._labels.append({"anchor": anchor, "item": t, "dx": dx, "dy": dy})
        return anchor

    # -- the placards: every screen-fixed text that is no name, fitted to the stage on every pass
    def _add_placard(self, words, x, y, *, color, pt=8, tag=None, dock=False):
        """A screen-fixed text that is NOT a name -- an empty stage's message, the Cutscene stage's 'N movement
        targets unresolved' line -- its top-left at scene point ``(x, y)``. A top-level item (no anchor's child),
        so the names and the zoom hint keep off it (:meth:`_placard_boxes`); its words are wrapped to the stage
        on every label pass (:meth:`_fit_placard`), the whole sentence in its tooltip. Returns the item."""
        t = self._fixed(self._scene.addSimpleText(words, self._font(pt)))
        t.setBrush(QBrush(QColor(color)))
        t.setPos(x, y)
        if tag is not None:
            t.setData(0, tag)
        t.setToolTip(words)                        # whole, however the stage's size wraps or elides it
        self._placards.append((t, words))
        if dock:                                   # pinned to the stage's top-left, with the fit leaving
            self._docked.append(t)                 # it a band of its own (_docked_band): a note ABOUT the
        return t                                   # drawing, never painted across it

    def _fit_placard(self):
        """Wrap every placard (:meth:`_add_placard`) to the room from where it paints to the stage's right edge,
        word by word (a word wider than the room on its own line is elided), in as many lines as the stage's
        height holds below it -- the last line carries the rest of the words, elided, so what a placard says
        first is what stays. Run first in every label pass (:meth:`_decollide_labels`: a draw, a fit, a zoom
        step, a resize, the dial, a pan once it rests). Each placard was one line from a fixed scene point: at
        150% on the default window's short stage the empty Behavior stage's message ran past the stage's right
        edge, the empty Cutscene stage's from 125%, and the honesty placard on a narrow stage -- the sentence
        that tells the author what to add, or what is NOT drawn, cut mid-word."""
        if not self._placards:
            return
        vt, vp = self.viewportTransform(), self.viewport()
        live = []
        docked = getattr(self, "_docked", [])
        for t, words in self._placards:
            try:
                if t in docked:                    # wherever the view is, it stands at the stage's top
                    t.setPos(self.mapToScene(int(self._k(8)), int(self._k(6))))
                at = t.deviceTransform(vt).map(QPointF(0, 0))
            except RuntimeError:                   # the scene was rebuilt under a stale item
                continue
            live.append((t, words))
            room = max(1.0, vp.width() - max(0.0, at.x()) - self._k(8))
            fm = QFontMetricsF(t.font())
            lines = _wrap_words(words, fm, room)
            tall = vp.height() - max(0.0, at.y()) - self._k(4) - fm.height()
            fits = 1 + int(tall // fm.lineSpacing()) if tall > 0 else 1
            if len(lines) > fits:
                lines = lines[:fits - 1] + [" ".join(lines[fits - 1:])]
            text = "\n".join(fm.elidedText(ln, Qt.TextElideMode.ElideRight, room) for ln in lines)
            if text != t.text():
                t.setText(text)
        self._placards = live

    def _draw_empty(self, words, rect):
        """The draw found nothing to place: the stage holds only ``words`` -- what would give it something to
        draw -- one placard (:meth:`_add_placard`, so it wraps to the stage) 10 scene units in from the left of
        the scene rect ``(x, y, w, h)``, just above its middle.

        THE EMPTY STAGE STANDS AT ITS FIT. The message sits at a fixed scene point, so where it paints is the
        view's transform's to say, and an empty stage has no zoom or pan of the author's worth keeping. It kept
        the populated stage's: removing the last placed unit is a same-field re-render (``refit`` off), and a
        single post had fit at the 3.0 cap, so the empty scene (400 units wide) painted 1200 px wide on a 615 px
        stage -- scroll bars, and the message began at x=-265, its first words ('No positions to draw') off it;
        the wrap cannot bring back a start that is already past the left edge, and neither a resize nor a dial
        step re-fitted. So every draw of an empty stage fits it (at once while it is shown, else on its first
        real paint), a resize fits it again (:meth:`resizeEvent`), and a zoom step leaves it at its fit
        (:meth:`wheelEvent`, Ctrl+1) -- which is also why it shows no zoom hint (:meth:`_chip_wanted`). At a fit
        the scene's left edge lies inside the stage, and the message 10 scene px in from it."""
        self._empty = True
        x, y, w, h = rect
        self._scene.setSceneRect(x, y, w, h)
        self._add_placard(words, x + 10, -8, color=self.pal["muted"], pt=9, tag="empty")
        if self.isVisible():
            self._fit_pending = False
            self._fit()                            # runs the label pass: the message wraps to the stage
        else:                                      # a hidden tab's viewport is stale: the first paint fits
            self._fit_pending = True
            self._decollide_labels()

    def _marker(self, x, z, color, *, hollow=False, r=_POST_R, tag="post"):
        """A screen-fixed dot; ``r`` is written at 100% and drawn at the dial (``_k``)."""
        anchor = self._anchor(x, z, tag)
        r = self._k(r)
        dot = self._child(self._scene.addEllipse(-r, -r, 2 * r, 2 * r), anchor)
        dot.setPen(QPen(QColor(color), self._k(1.6)))
        dot.setBrush(QBrush(Qt.BrushStyle.NoBrush) if hollow else QBrush(QColor(color)))
        self._markers.append((anchor, r))
        return anchor

    def _reset_scene(self):
        """Every ``_draw``'s prologue (subclass draws call it FIRST): drop the live drag
        (``scene.clear()`` deletes any grabbed item), the per-draw item registries, and the
        scene itself."""
        self._drag = None
        self._redraw_owed = False                  # this draw pays any redraw a drag deferred
        self._coords.hide()
        if self._hint_yielded:                     # a drag the redraw dropped had lent the zoom hint's
            self._hint_yielded = False             # line to its chip: give it back, as _end_drag does
            self._hint.setVisible(self._hint_wanted())
        self._move_items, self._grip_items = [], []
        self._labels = []                          # rebuilt by the draw; de-collision reads it
        self._markers = []
        self._placards = []                        # the clear takes them; the draw puts back what is owed
        self._docked = []                          # the placards pinned to the stage's top (dock=True)
        self._empty = False                        # until the draw finds nothing to place (_draw_empty)
        self._scene.clear()

    def _draw_handles(self):
        """The edit-handle layer, drawn LAST (topmost for ``itemAt``): a hollow grip square
        per writable point; the geometry underneath keeps its kind colour — the grip is an
        affordance, not a legend entry. No-op outside edit mode."""
        if not self._edit:
            return
        pal = self.pal
        half = self._k(4)                          # the grip square at the dial, as the labels are
        for i, h in enumerate(self._handles):
            anchor = self._anchor(h["x"], h["z"], "handle")
            anchor.setData(1, i)
            sq = self._child(self._scene.addRect(-half, -half, 2 * half, 2 * half), anchor)
            sq.setPen(QPen(QColor(pal["text"]), self._k(1.2)))
            sq.setBrush(QBrush(QColor(pal["surface"])))
            widgets.mark_grabbable(sq)             # the hover cue over the pan hand
            anchor.setToolTip(h["label"] + (
                "\nDrag to move · right-click for point ops" if h.get("list_id")
                else "\nDrag to move"))
            self._move_items.append({"anchor": anchor, "handle": h})

    def _draw(self):
        sc, pal = self._scene, self.pal
        self._reset_scene()
        m = self._model
        if not m or m.get("bounds") is None:      # at its fit, wrapped to the stage (_draw_empty)
            self._draw_empty("No positions to draw — behavior units bind to named [[npc]]s with pos.",
                             (-200, -60, 400, 120))
            return
        x0, z0, x1, z1 = m["bounds"]
        pad = max(120.0, 0.12 * max(x1 - x0, z1 - z0, 1))
        left, top = self._pt(x0 - pad, z1 + pad)
        right, bot = self._pt(x1 + pad, z0 - pad)
        sc.setSceneRect(QRectF(left, top, right - left, bot - top))

        def cosmetic(color, w=1.6, dash=None):
            pen = QPen(QColor(color), w)
            pen.setCosmetic(True)                  # rings/routes must survive fit zoom (the
            if dash:                               # atlas's vanishing-ring lesson)
                pen.setDashPattern(dash)
            return pen

        muted, border = pal["muted"], pal["border"]
        # wander + scan boxes (Chebyshev = squares in world frame). A wander box carries no
        # label of its own -- its unit's post sits at the centre and says whose it is
        # (snap-caught: the label pile-up at fit zoom was the canvas's dominant noise).
        for box, name in ([(w, None) for w in m["wanders"]]
                          + [(s, s["name"]) for s in m["scans"]]):
            bx0, by0 = self._pt(box["x"] - box["r"], box["z"] + box["r"])
            bx1, by1 = self._pt(box["x"] + box["r"], box["z"] - box["r"])
            it = sc.addRect(QRectF(bx0, by0, bx1 - bx0, by1 - by0),
                            cosmetic(border if name is None else muted, 1.2, [4, 4]))
            it.setData(0, "scan" if name else "wander")
            if name:
                self._label(f"scan · {name}", box["x"] - box["r"], box["z"] + box["r"],
                            dx=4, dy=4)
        # routes (patrol/march): real geometry, muted; the wrap leg only when closed
        for r in m["routes"]:
            if not r["points"]:                    # nothing to draw; one point draws as its marker
                continue                           # (the label math wraps with 1 % len)
            pts = [self._pt(x, z) for x, z in r["points"]]
            seq = pts + [pts[0]] if r["closed"] and len(pts) > 2 else pts
            for a, b in zip(seq, seq[1:]):
                ln = sc.addLine(a[0], a[1], b[0], b[1], cosmetic(muted, 2.0))
                ln.setData(0, "route")
            for x, z in r["points"]:
                self._marker(x, z, muted, r=2.5, tag="routept")
            # label the FIRST LEG's midpoint, not point 0 -- a route usually starts at (or near)
            # its walker's post, and two labels on one spot was the snap's worst collision
            (ax, az), (bx2, bz2) = r["points"][0], r["points"][1 % len(r["points"])]
            self._label(f"{r['verb']} · {r['unit']}" + (" · auto" if r["auto"] else ""),
                        (ax + bx2) / 2, (az + bz2) / 2, dy=4)
        # flee refuges: numbered flags in priority order. The flag is a SHAPE in the canonical hue; its words
        # take the hue's text rung (_derived) -- every status word on this stage does, and every shape keeps the hue.
        for ref in m["refuges"]:
            for i, (x, z) in enumerate(ref["points"], 1):
                self._marker(x, z, pal["warn"], hollow=True, r=4, tag="refuge")
                self._label(f"⚑{i} {ref['unit']}", x, z, color=self._derived("warn_text"), dy=-18)
        # the selected unit's rings: real world radii, quiet accent (selection state,
        # the one accent this canvas spends -- the map's ring language). Drawn as SQUARES: near /
        # any_near / near_point are Chebyshev boxes in the compiler (|dx| < r AND |dz| < r, its Int24
        # law), as the scan and wander boxes above are -- a circle understated the corners by 41%.
        rings = (m["rings"] or {}).get(self._selected or "", [])
        posts = {p["name"]: (p["x"], p["z"]) for p in m["posts"]}
        for ring in rings:
            cx = ring.get("x", posts.get(self._selected, (None, None))[0])
            cz = ring.get("z", posts.get(self._selected, (None, None))[1])
            if cx is None:
                continue
            rr = ring["radius"] * _WORLD
            sx, sy = self._pt(cx, cz)
            it = sc.addRect(QRectF(sx - rr, sy - rr, 2 * rr, 2 * rr),
                            cosmetic(self.pal["accent"], 1.4, [5, 4]))
            it.setData(0, "ring")
            if self._edit and ring.get("rid"):     # the resize grip sits mid-way along the east edge
                anchor = self._anchor(cx + ring["radius"], cz, "ringgrip")
                anchor.setData(1, len(self._grip_items))
                h = self._k(4)
                sq = self._child(self._scene.addRect(-h, -h, 2 * h, 2 * h), anchor)
                sq.setPen(QPen(QColor(pal["accent"]), self._k(1.4)))
                sq.setBrush(QBrush(QColor(pal["surface"])))
                widgets.mark_grabbable(sq, resize=True)   # the hover cue over the pan hand
                anchor.setToolTip(f"Drag to resize — {ring['label']}")
                self._grip_items.append({"anchor": anchor, "rid": tuple(ring["rid"]),
                                         "cx": cx, "cz": cz, "r": ring["radius"],
                                         "outline": it})
        # posts + player last (loudest). Same-unit members standing in a knot (a class
        # row's squad at a [siege] entrance) share ONE "name ×N" label at the knot's
        # centroid — five stacked spawn labels were an unreadable smear (snap-caught);
        # every member keeps its own dot, and the label's hover names them all.
        by_unit = {}
        for p in m["posts"]:
            by_unit.setdefault(p.get("unit", p["name"]), []).append(p)
        for uname, ps in by_unit.items():
            done = [False] * len(ps)
            for i, p in enumerate(ps):
                if done[i]:
                    continue
                done[i] = True
                knot = [p]
                grew = True
                while grew:                        # transitive: a RANK chains member to
                    grew = False                   # member (the [siege] park spaces them
                    for j in range(len(ps)):       # 400u apart — an anchor test misses
                        if done[j]:                # everyone past the first)
                            continue
                        if any(max(abs(ps[j]["x"] - q["x"]),
                                   abs(ps[j]["z"] - q["z"])) <= KNOT_SPAN_U
                               for q in knot):     # Chebyshev, the house metric
                            done[j] = True
                            knot.append(ps[j])
                            grew = True
                col = muted if p["pooled"] else pal["success"]
                for q in knot:
                    self._marker(q["x"], q["z"], col, hollow=q["pooled"])
                # a CLASS row's members all light when their class is selected ("unit"
                # carries the owning row's name; a plain post has name == unit)
                sel = self._selected in ([uname] + [q["name"] for q in knot])
                if len(knot) == 1:
                    text, tip = p["name"], None
                else:
                    text = f"{uname} ×{len(knot)}"
                    tip = ", ".join(q["name"] for q in knot)
                self._label(text + (" · pooled" if p["pooled"] else ""),
                            sum(q["x"] for q in knot) / len(knot),
                            sum(q["z"] for q in knot) / len(knot),
                            color=pal["text"] if sel else muted, bold=sel, pt=8.5, tip=tip)
        if m.get("player"):
            px, pz = m["player"]
            self._marker(px, pz, pal["text"], hollow=True, r=4, tag="player")
            self._label("player spawn", px, pz, color=pal["text"], dy=-18)
        # sweep verdicts, in place (rung C): the jammed SUB-SEGMENT in error over its route
        # leg, wall-hug legs re-traced in warn dashes, a pursuit family's worst pairs as
        # dotted legs. Persist until the host clears/replaces them.
        v = self._verdicts
        if v is not None and getattr(v, "ok", False):
            for j in v.jams:
                (ax, az), (bx, bz) = j["a"], j["b"]
                p0 = self._pt(ax + (bx - ax) * j["t0"], az + (bz - az) * j["t0"])
                p1 = self._pt(ax + (bx - ax) * j["t1"], az + (bz - az) * j["t1"])
                ln = sc.addLine(p0[0], p0[1], p1[0], p1[1], cosmetic(pal["error"], 3.0))
                ln.setData(0, "jam")
                self._marker(j["mid"][0], j["mid"][1], pal["error"], hollow=True, r=5,
                             tag="jam")
                self._label("✕ floor break (no seam)" if j.get("kind") == "floor"
                            else f"✕ off-mesh ~{j['span']:.0f}u",
                            j["mid"][0], j["mid"][1], color=self._derived("error_text"), dy=-20)
            for hg in v.hugs:
                (ax, az), (bx, bz) = hg["a"], hg["b"]
                p0, p1 = self._pt(ax, az), self._pt(bx, bz)
                ln = sc.addLine(p0[0], p0[1], p1[0], p1[1],
                                cosmetic(pal["warn"], 2.0, [3, 3]))
                ln.setData(0, "hug")
                mx, mz = (ax + bx) / 2, (az + bz) / 2
                self._label(f"{hg['minwall']:.0f}u from a wall", mx, mz,
                            color=self._derived("warn_text"), dy=4)
            for p in v.pursuits:
                for k, h in enumerate(p["worst"]):
                    (ax, az), (bx, bz) = h["a"], h["b"]
                    p0, p1 = self._pt(ax, az), self._pt(bx, bz)
                    ln = sc.addLine(p0[0], p0[1], p1[0], p1[1],
                                    cosmetic(pal["warn"], 1.4, [1, 3]))
                    ln.setData(0, "pursuit")
                    self._marker(h["mid"][0], h["mid"][1], pal["warn"], hollow=True,
                                 r=4, tag="pursuit")
                    if k == 0:                     # one caption per family, on its worst pair --
                        # its OWN tier (dy) because a pursuit's worst pair often crosses the
                        # exact wall a route jam already labels (snap-caught collision)
                        pct = 100.0 * p["blocked"] / max(1, p["tested"])
                        self._label(f"{p['unit']} pursuit jams ({pct:.0f}% of pairs)",
                                    h["mid"][0], h["mid"][1], color=self._derived("warn_text"), dy=-36)
        self._draw_handles()                       # the edit layer, topmost for itemAt
        self._decollide_labels()                   # labels negotiate tiers at the current zoom


class LadderView(QWidget):
    """The selected unit's branches as priority rows -- rung B makes them EDITABLE: each row
    carries move-up/down (the priority edit), Edit (opens the branch editor), and Delete; the
    header offers Add branch / Remove unit. ``actions`` is a dict of callbacks the host doc
    provides (move/edit/delete/add/remove_unit); rows stay dumb -- every mutation goes through
    the host, which owns the raw dict and the shell's undo contract."""

    def __init__(self, pal, actions=None):
        super().__init__()
        self.pal = pal
        self.actions = actions or {}
        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(10, 8, 10, 8)
        self._lay.setSpacing(6)
        self._prios = []                           # rung E1: the sim sweep's row markers
        self.setAccessibleName("Behavior ladder")

    def set_sim_sel(self, sels):
        """Mark the branch rows the tick-stepper selected this tick (a SET — a class row's
        members can select different branches). Shape, not colour: ▶ on the priority chip."""
        sels = sels or set()
        for i, lab in enumerate(self._prios):
            lab.setText(("▶ " if i in sels else "") + str(i + 1))

    def set_rows(self, unit_name, rows):
        self._prios = []
        while self._lay.count():
            w = self._lay.takeAt(0).widget()
            if w is not None:
                w.hide()                           # HIDE FIRST: reparenting a VISIBLE widget to
                w.setParent(None)                  # None makes it a top-level OS window for the
                w.deleteLater()                    # instant before deleteLater lands -- a reorder
        #                                            sprayed phantom "pythonw" windows (playtest-
        #                                            caught). The reparent itself stays: a
        #                                            deleteLater-only clear leaves zombie children
        #                                            until the loop runs (the harness's own
        #                                            DeferredDelete lesson).
        last_uncond = max((i for i, r in enumerate(rows) if r["unconditional"]), default=None)
        for i, row in enumerate(rows):
            self._lay.addWidget(self._row(row, fallback=(i == last_uncond and i == len(rows) - 1),
                                          count=len(rows)))
        if not rows:
            self._lay.addWidget(widgets.caption(
                "This unit has no branches yet. Every unit needs at least one fallback branch "
                "with no condition (patrol, hold, march, flee, wander or walk_to)."))
        self._lay.addStretch(1)

    def _chip(self, text):
        lab = widgets.role_label(text, "chip")
        lab.setProperty("mono", True)
        return lab

    @staticmethod
    def _glued(*parts):
        """Two labels that wrap as ONE flow item ("AND" + its condition, "→" + the verb), on the row's
        own ground. The box is a bare QWidget, which the app sheet's universal ``QWidget { background-color:
        $bg }`` paints: it laid the PAGE colour inside the card, a dark plate behind every '→ verb' and
        'AND cond' of the ladder. ``widgets.TRANSPARENT`` (exact-class, so the labels keep their own rules)
        is the house's one definition of a container that must not paint."""
        box = QWidget()
        box.setObjectName("gluedPair")
        box.setStyleSheet(widgets.TRANSPARENT)
        lay = QHBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(7)
        for p in parts:
            lay.addWidget(p)
        return box

    def _row(self, row, *, fallback, count=None):
        frame = widgets.card()
        # A FLOW, not an HBox (direction C): an HBox floored the row at the SUM of its parts, so in
        # the default window the verb -- what the rule DOES -- sat off the right edge behind a
        # sideways scroll. The row now wraps at the ladder's width; its floor is its widest chip.
        h = widgets.FlowLayout(frame, hspacing=7, vspacing=4)
        h.setContentsMargins(10, 6, 10, 6)
        prio = widgets.role_label(str(row["index"]), "caption")
        prio.setProperty("mono", True)
        prio.setMinimumWidth(prio.fontMetrics().horizontalAdvance("▶ 88"))   # ▶ must not reflow
        h.addWidget(prio)
        self._prios.append(prio)
        # the action buttons sit LEFT, pinned beside the priority number: they lead the first line
        # however the row wraps (a right-aligned control in a long row once lived off-screen)
        if self.actions:
            bi = row["index"] - 1
            # an END row's arrow has nowhere to go: it is DISABLED and says so (a live one swapped the row
            # with itself -- a dirty dot, an undo step and a closed branch editor for nothing)
            top, bottom = bi == 0, count is not None and bi >= count - 1
            for glyph, tip, cb, dead in (
                    ("↑", "Raise this branch's priority", lambda _=False, b=bi: self.actions["move"](b, -1),
                     "This branch is already first — nothing ranks above it" if top else None),
                    ("↓", "Lower this branch's priority", lambda _=False, b=bi: self.actions["move"](b, +1),
                     "This branch is already last — nothing ranks below it" if bottom else None),
                    ("✎", "Edit this branch (its own TOML, with insert menus)",
                     lambda _=False, b=bi: self.actions["edit"](b), None),
                    ("✕", "Delete this branch (Ctrl+Z undoes)",
                     lambda _=False, b=bi: self.actions["delete"](b), None)):
                btn = QPushButton(glyph)
                btn.setProperty("role", "rowtool")   # repeated furniture, not four buttons
                btn.setToolTip(dead or tip)          # Qt shows a disabled button's tooltip: it says why
                btn.setAccessibleName(f"{tip} — branch {row['index']}")
                btn.setEnabled(dead is None)
                btn.clicked.connect(cb)
                h.addWidget(btn)
        # A word that only makes sense beside its neighbour travels WITH it, so a wrap never strands
        # an "AND" at a line's end or an arrow without its verb: each glued pair is one flow item.
        if row["conds"]:
            for ci, c in enumerate(row["conds"]):
                if ci:
                    h.addWidget(self._glued(widgets.role_label("AND", "subtle"), self._chip(c)))
                else:
                    h.addWidget(self._chip(c))
        else:
            h.addWidget(self._chip("always"))
        verb = widgets.role_label(row["verb"], "cardtitle")
        verb.setProperty("mono", True)
        # the arrow is PAINTED (GlyphMark): as label text it was read out as "rightwards arrow" between
        # the conditions and the verb; the row's own name already says "then <verb>"
        h.addWidget(self._glued(widgets.GlyphMark("→", "subtle"), verb))
        if row["detail"]:
            det = widgets.role_label(row["detail"], "caption")
            det.setProperty("mono", True)
            h.addWidget(det)
        for d in row["decos"]:
            kind = "warn" if d.startswith(("raise ", "clear ")) else "info"
            h.addWidget(widgets.status_chip(d, kind))
        if row.get("shadow"):
            dead = widgets.status_chip(f"never selects — row {row['shadow']} wins first",
                                       "warn")
            dead.setToolTip(
                "First-match priority: whenever this row's conditions hold, row "
                f"{row['shadow']}'s already hold — and row {row['shadow']} has no "
                "once/cooldown gate, so it wins every tick. Reorder the rows, tighten "
                f"row {row['shadow']}'s conditions, or gate it (once / cooldown / flag).")
            h.addWidget(dead)
        if fallback:
            h.addWidget(widgets.status_chip("fallback · required", "good"))
        frame.setAccessibleName(
            f"branch {row['index']}: " + (" and ".join(row["conds"]) or "always")
            + f" then {row['verb']}")
        return frame


class BranchEditor(QFrame):
    """The inline branch editor: one branch as its own TOML (the ladder's chips are LITERALLY
    this text), with When/Do insert menus generated from the compiler's verb tables and a live
    parse + validate() readout. Apply hands the parsed branch to the host; nothing here touches
    the raw dict."""

    def __init__(self, pal, *, on_apply, on_close, check):
        super().__init__()
        self.setProperty("role", "card")
        self.pal = pal
        self.on_apply = on_apply
        self.on_close = on_close
        self.check = check                          # (text) -> (branch|None, note, state)
        self.unit = None
        self.bi = None
        self.origin = None                          # branch_toml of the branch it opened (or applied)
        v = QVBoxLayout(self)
        v.setContentsMargins(10, 8, 10, 8)
        v.setSpacing(6)
        head = QHBoxLayout()
        head.setSpacing(8)
        self.title = widgets.role_label("Branch", "cardtitle")
        head.addWidget(self.title)
        head.addStretch(1)
        from PySide6.QtWidgets import QMenu, QToolButton
        for label, rows in (("When ▾", behaviorscan.cond_templates()),
                            ("Do ▾", behaviorscan.action_templates())):
            btn = QToolButton()
            btn.setText(label)
            btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
            btn.setToolTip("Insert a template at the cursor. The list comes straight from the "
                           "compiler, so it is always current.")
            btn.setAccessibleName(f"Insert {label[:-2].strip().lower()} template")
            menu = QMenu(btn)
            for verb, snippet in rows:
                act = menu.addAction(verb)
                act.setToolTip(snippet)
                act.triggered.connect(lambda _=False, s=snippet: self.box.insertPlainText(s))
            btn.setMenu(menu)
            head.addWidget(btn)
        self.apply_btn = QPushButton("Apply")
        self.apply_btn.setToolTip("Write this branch into the open document (Ctrl+Z undoes).")
        self.apply_btn.clicked.connect(lambda: self.on_apply())
        head.addWidget(self.apply_btn)
        close_btn = QPushButton("Close")
        close_btn.setProperty("role", "quiet")
        close_btn.clicked.connect(lambda: self.on_close())
        head.addWidget(close_btn)
        hw = QWidget()
        hw.setStyleSheet(widgets.TRANSPARENT)      # a bare QWidget paints the page over the card (_glued's
        hw.setLayout(head)                         # rule): the header sits on the card's own ground
        v.addWidget(hw)
        self.box = QPlainTextEdit()
        self.box.setAccessibleName("Branch TOML")
        fm = QFontMetrics(self.box.font())
        self.box.setMinimumHeight(fm.lineSpacing() * 5)
        self.box.textChanged.connect(self._on_typed)
        v.addWidget(self.box, 1)
        self.note = widgets.caption("")
        self.note.setWordWrap(True)
        v.addWidget(self.note)
        from PySide6.QtCore import QTimer
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(250)
        self._debounce.timeout.connect(self._judge)

    def open_branch(self, unit, bi, text):
        self.unit, self.bi, self.origin = unit, bi, text
        self.title.setText(f"{unit} — branch {bi + 1}")
        self.box.blockSignals(True)
        self.box.setPlainText(text)
        self.box.blockSignals(False)
        self._judge()
        self.show()
        self.box.setFocus()

    def _on_typed(self):
        self._debounce.start()

    def _judge(self):
        """The live legality readout -- the compiler's words, never a paraphrase."""
        if self.unit is None:
            return
        _branch, note, state = self.check(self.box.toPlainText())
        self.note.setText(note)
        widgets.set_state(self.note, state)


class ArchetypeWizard(QDialog):
    """Rung D's stamp picker grown into ONE teaching surface (owner ask: "more of an
    interactive wizard than a set of 2 picker windows"): the proven trees on the left
    with their teach text, the actor bindings appearing exactly when the picked
    archetype needs them, and a LIVE preview of the ladder the stamp will write — the
    REAL op on a scratch copy of the open document, never a paraphrase (stamp-parity
    by construction, the Info Hub snippet law).

    Testable without ``exec()``: construct, drive ``list``/``who``/``vs``/``partner``,
    read the preview label, call ``accept()``, read ``picked()``. The doc's modal seam
    (``_ask_stamp``) is the only exec() site."""

    def __init__(self, pal, raw, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Stamp an archetype")
        self.pal = pal
        self._raw = raw
        self._picked = None
        self._free = behaviorscan.npc_candidates(raw)
        self._members = ([m for u in raw["behavior"]["unit"]
                          for m in behaviorscan.BT.row_members(u)]
                         if behaviorscan.has_behavior(raw) else [])
        outer = QVBoxLayout(self)
        outer.setSpacing(10)
        body = QHBoxLayout()
        body.setSpacing(14)
        left = QVBoxLayout()
        left.setSpacing(4)
        left.addWidget(widgets.role_label("THE PROVEN TREES", "subtle"))
        self.list = QListWidget()
        self.list.setAccessibleName("Behavior archetypes")
        for a in behaviorscan.BEHAVIOR_ARCHETYPES:
            self.list.addItem(a["name"])
        left.addWidget(self.list, 1)
        body.addLayout(left, 1)
        right = QVBoxLayout()
        right.setSpacing(6)
        self.teach = widgets.caption("")
        self.teach.setWordWrap(True)
        right.addWidget(self.teach)

        def combo_row(caption, a11y):
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(8)
            h.addWidget(widgets.role_label(caption, "caption"))
            box = QComboBox()
            box.setAccessibleName(a11y)
            h.addWidget(box, 1)
            return row, box

        self._who_row, self.who = combo_row("Stamp onto", "Stamp onto npc")
        self.who.addItems(self._free)
        right.addWidget(self._who_row)
        self._vs_row, self.vs = combo_row("Fights", "Guard target unit")
        self.vs.addItems(self._members)
        right.addWidget(self._vs_row)
        self._partner_row, self.partner = combo_row("Partner", "Shift partner npc")
        right.addWidget(self._partner_row)
        right.addWidget(widgets.role_label("THE LADDER IT WRITES", "subtle"))
        self.preview = QLabel("")
        self.preview.setProperty("mono", True)     # the QSS mono rule names QLabel
        self.preview.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.preview.setAccessibleName("Stamp preview")
        right.addWidget(self.preview, 1)
        self.note = widgets.caption("")
        self.note.setWordWrap(True)
        right.addWidget(self.note)
        body.addLayout(right, 2)
        outer.addLayout(body, 1)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                              | QDialogButtonBox.StandardButton.Cancel)
        self._ok = bb.button(QDialogButtonBox.StandardButton.Ok)
        self._ok.setText("Stamp")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        outer.addWidget(bb)
        self.list.currentRowChanged.connect(self._sync)
        self.who.currentIndexChanged.connect(self._sync)
        self.vs.currentIndexChanged.connect(self._refresh)
        self.partner.currentIndexChanged.connect(self._refresh)
        self.list.setCurrentRow(0)                 # fires _sync -> _refresh
        widgets.fit_dialog(self, ch=96, list_rows=max(
            6, len(behaviorscan.BEHAVIOR_ARCHETYPES)), lines=18)

    # -- state --
    def _archetype(self):
        i = self.list.currentRow()
        rows = behaviorscan.BEHAVIOR_ARCHETYPES
        return rows[i] if 0 <= i < len(rows) else None

    def selection(self):
        """The would-be stamp as ``(key, npc, target-or-partner)`` — pieces may be None
        while the dialog is mid-thought; :meth:`_refresh` owns legality."""
        a = self._archetype()
        if a is None:
            return None
        target = None
        if a.get("needs_target"):
            target = self.vs.currentText() or None
        if a.get("needs_partner"):
            target = self.partner.currentText() or None
        return (a["key"], self.who.currentText() or None, target)

    def _sync(self, *_):
        """Archetype/primary changed: teach text, which binding rows exist, and the
        partner list (always the free npcs MINUS the primary)."""
        a = self._archetype()
        if a is None:
            return
        self.teach.setText(a["teach"])
        self._vs_row.setVisible(bool(a.get("needs_target")))
        self._partner_row.setVisible(bool(a.get("needs_partner")))
        if a.get("needs_partner"):
            keep = self.partner.currentText()
            rest = [n for n in self._free if n != self.who.currentText()]
            self.partner.blockSignals(True)
            self.partner.clear()
            self.partner.addItems(rest)
            if keep in rest:
                self.partner.setCurrentText(keep)
            self.partner.blockSignals(False)
        self._refresh()

    def _refresh(self, *_):
        """Preview = the REAL stamp on a scratch copy; anything illegal disables Stamp
        and says why in the compiler-teaching voice."""
        a = self._archetype()
        if a is None:
            return
        key, who, target = self.selection()
        problem = ""
        if not who:
            problem = ("This field has no free named [[npc]]s — add one in the Editor "
                       "tab's NPCs group first.")
        elif a.get("needs_target") and not self._members:
            problem = (f"The {key} archetype fights an EXISTING unit — cancel and seat "
                       "its enemy first (＋ Add unit… or another archetype).")
        elif a.get("needs_partner") and not target:
            problem = (f"The {key} archetype seats a PAIR — it needs two free named "
                       "[[npc]]s (add another first).")
        elif a.get("needs_target") and not target:
            problem = "Pick the enemy unit."
        if problem:
            self.note.setText(problem)
            widgets.set_state(self.note, "warn")
            self.preview.setText("")
            self._ok.setEnabled(False)
            return
        import copy
        scratch = copy.deepcopy(self._raw)
        try:
            behaviorscan.stamp_archetype(scratch, key, who, target)
        except Exception as e:                     # noqa: BLE001 -- surface it, never crash
            self.note.setText(str(e))
            widgets.set_state(self.note, "warn")
            self.preview.setText("")
            self._ok.setEnabled(False)
            return
        lines = self._ladder_lines(scratch, who)
        if a.get("needs_partner") and target:      # a PAIR stamp writes two ladders --
            lines += [""] + self._ladder_lines(scratch, target)   # show them both
        minted = (scratch.get("marker") or [])[len(self._raw.get("marker") or []):]
        if minted:
            names = ", ".join(str(m.get("name")) for m in minted)
            lines += ["", f"+ mints the {names} route — drag its points with Stage edit"]
        self.preview.setText("\n".join(lines))
        self.note.setText("One undo step (Ctrl+Z); shape the minted geometry on the stage.")
        widgets.set_state(self.note, "")
        self._ok.setEnabled(True)

    @staticmethod
    def _ladder_lines(raw, unit):
        rows = behaviorscan.ladder_model(raw, unit)
        out = [f"{unit}:"]
        for r in rows:
            cond = " AND ".join(r["conds"]) if r["conds"] else "always"
            line = f"  {r['index']}  {cond}  →  {r['verb']}"
            if r["detail"]:
                line += f" {r['detail']}"
            if r["decos"]:
                line += "   · " + " · ".join(r["decos"])
            out.append(line)
        return out

    def accept(self):                              # noqa: N802 (Qt override)
        if not self._ok.isEnabled():
            return                                 # Enter on an illegal state stamps nothing
        self._picked = self.selection()
        super().accept()

    def picked(self):
        """(key, npc, target-or-partner) after an accepted run, else None."""
        return self._picked


class BranchWizard(QDialog):
    """＋ Branch grown into a small teaching picker: a blank row (the old behaviour)
    first, then the BRANCH archetypes — one proven guarded row each — with their teach
    text, a target picker when the row binds one, and a verbatim preview of the exact
    branch that will land (``branch_archetype_body`` through the ladder's own
    formatters). Same modal-seam contract as the big wizard."""

    def __init__(self, pal, raw, unit_name, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Add a branch — {unit_name}")
        self._raw = raw
        self._unit = unit_name
        self._picked = None
        self._members = [m for u in raw["behavior"]["unit"]
                         for m in behaviorscan.BT.row_members(u)
                         if m not in behaviorscan.BT.row_members(
                             behaviorscan._unit_row(raw, unit_name) or {})] \
            if behaviorscan.has_behavior(raw) else []
        outer = QVBoxLayout(self)
        outer.setSpacing(8)
        self.list = QListWidget()
        self.list.setAccessibleName("Branch archetypes")
        self.list.addItem("Blank branch — author it yourself")
        for a in behaviorscan.BRANCH_ARCHETYPES:
            self.list.addItem(a["name"])
        outer.addWidget(self.list, 1)
        self.teach = widgets.caption("")
        self.teach.setWordWrap(True)
        outer.addWidget(self.teach)
        trow = QWidget()
        th = QHBoxLayout(trow)
        th.setContentsMargins(0, 0, 0, 0)
        th.setSpacing(8)
        th.addWidget(widgets.role_label("Against", "caption"))
        self.vs = QComboBox()
        self.vs.setAccessibleName("Branch target")
        self.vs.addItems(["player"] + self._members)
        th.addWidget(self.vs, 1)
        self._vs_row = trow
        outer.addWidget(trow)
        self.preview = QLabel("")
        self.preview.setProperty("mono", True)
        self.preview.setAccessibleName("Branch preview")
        outer.addWidget(self.preview)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                              | QDialogButtonBox.StandardButton.Cancel)
        self._ok = bb.button(QDialogButtonBox.StandardButton.Ok)
        self._ok.setText("Add")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        outer.addWidget(bb)
        self.list.currentRowChanged.connect(self._refresh)
        self.vs.currentIndexChanged.connect(self._refresh)
        self.list.setCurrentRow(0)
        widgets.fit_dialog(self, ch=76, list_rows=len(behaviorscan.BRANCH_ARCHETYPES) + 1,
                           lines=8)

    def _archetype(self):
        i = self.list.currentRow() - 1             # row 0 = the blank branch
        rows = behaviorscan.BRANCH_ARCHETYPES
        return rows[i] if 0 <= i < len(rows) else None

    def selection(self):
        a = self._archetype()
        if a is None:
            return ("blank", None)
        target = self.vs.currentText() or None if a.get("needs_target") else None
        return (a["key"], target)

    def _refresh(self, *_):
        a = self._archetype()
        if a is None:                              # the blank row
            self.teach.setText("An inert row above the fallback: its guard flag starts "
                               "unraised, so it does nothing until you shape it in the "
                               "branch editor (which opens on Add).")
            self._vs_row.setVisible(False)
            self.preview.setText("")
            self._ok.setEnabled(True)
            return
        self.teach.setText(a["teach"])
        self._vs_row.setVisible(bool(a.get("needs_target")))
        want = ([] if a.get("unit_only") else ["player"]) + self._members
        have = [self.vs.itemText(i) for i in range(self.vs.count())]
        if want != have:                           # swing_at binds a UNIT; the player row
            keep = self.vs.currentText()           # appears only where it is legal
            self.vs.blockSignals(True)
            self.vs.clear()
            self.vs.addItems(want)
            if keep in want:
                self.vs.setCurrentText(keep)
            self.vs.blockSignals(False)
        if a.get("needs_target") and not want:
            self.teach.setText(f"{a['teach']}\n\nThis row strikes another UNIT — seat "
                               "a second behavior unit first.")
            self.preview.setText("")
            self._ok.setEnabled(False)
            return
        key, target = self.selection()
        body = behaviorscan.branch_archetype_body(self._raw, self._unit, key, target)
        conds = [behaviorscan.fmt_cond(c) for c in body.get("when") or []]
        verb, detail = behaviorscan.fmt_action(body.get("do") or {})
        line = (" AND ".join(conds) or "always") + f"  →  {verb}"
        if detail:
            line += f" {detail}"
        decos = behaviorscan._decos(body)
        if decos:
            line += "   · " + " · ".join(decos)
        self.preview.setText(line)
        self._ok.setEnabled(True)

    def accept(self):                              # noqa: N802 (Qt override)
        self._picked = self.selection()
        super().accept()

    def picked(self):
        return self._picked


class BehaviorDoc(QWidget):
    """The Behavior tab. The shell feeds it the OPEN field's parsed dict (``show_field``) on
    tab show / tree select -- never a file read; the doc's ONLY disk touches are the two
    user-invoked lanes, Compile (the saved file through the real compiler) and the first
    Sweep (the saved field's walkmesh; re-sweeps ride the warm mesh)."""

    _compile_done = Signal(object)                 # CompileResult (worker -> GUI thread)
    _sweep_done = Signal(object)                   # (gen, SweepResult, wmesh|None) -> GUI thread

    def __init__(self, pal, *, scale=100, on_edit=None, flag_names_fn=None):
        super().__init__()
        self.pal = pal
        self._scale = scale
        self.on_edit = on_edit                     # (member, label) after each committed edit --
        #                                            the shell's touch/checkpoint/re-feed hook
        self.flag_names_fn = flag_names_fn         # the OPEN campaign's [[flag]] table ({name: bit})
        #                                            for the two disk lanes (CutsceneDoc's seam): a
        #                                            member gating on a campaign-owned name loads
        #                                            standalone as "unknown flag name" without it
        self._ask_unit = self._ask_unit_dialog     # the modal seam: tests/snaps inject, prod asks
        self._ask_stamp = self._ask_stamp_dialog   # the archetype WIZARD (one surface, one seam)
        self._ask_branch = self._ask_branch_dialog  # ...and its little sibling on ＋ Branch
        self._view = None                          # what the projections RENDER: the open dict,
        self._readonly = False                     # or a [siege] field's desugared copy (read-only
        #                                            -- the [siege] block owns the behavior table)
        self._protected = False                    # the open FILE cannot be saved (a bundled example):
        #                                            every edit door is off, guide's too (_locked)
        self._open_url = lambda u: QDesktopServices.openUrl(QUrl(u))   # seam: tests never launch a browser
        self._member = None
        self._path = None
        self._dirty = False
        self._raw = None
        self._result = None                        # the last CompileResult -- STATE, not widget
        #                                            visibility (a hidden tab must not forget it)
        self._result_text = ""                     # its note, before any stale suffix
        self._result_basis = None                  # (_raw_sig, dirty) of the doc it was read at
        self._pending_basis = None                 # (path, basis) pinned at the press, landed with
        #                                            the result for THAT field (a switch-back keeps it)
        self._selected_unit = None
        self._busy = False
        self._compile_gen = 0                      # bumps on field switch/close: a compile still in
        #                                            flight for the OLD field lands stale and is dropped
        self._fed_sig = None                       # what the last feed/edit saw (repr of the raw dict):
        #                                            a refeed that changed it under us is an outside edit
        self._guide_state = "nofield"
        self._wmesh = None                         # the sweep lane's cached walkmesh (per field)
        self._sweep_busy = False
        self._sweep_armed = False                  # first EXPLICIT sweep arms auto re-sweeps --
        #                                            after it, edits re-judge on the worker with
        #                                            the warm mesh (no uninvited disk I/O before)
        self._sweep_gen = 0                        # bumps on field switch/close: a worker still
        #                                            in flight for the OLD field lands stale and
        #                                            is dropped, never painted on the new one
        self._sim = None                           # rung E1: the live behaviorsim.Sim (or None)
        self._sim_pos = 0
        self._rail_user = False                    # the cast rail auto-fits per field; a user
        self._rail_setting = False                 # DRAG (not a squeeze) holds until the next
        self._rail_pending = False                 # field switch
        self._sim_timer = QTimer(self)
        self._sim_timer.setInterval(33)            # ~30 ticks/s -- the engine's own rate
        self._sim_timer.timeout.connect(lambda: self._sim_show(self._sim_pos + 1))
        self._compile_done.connect(self._finish_compile)
        self._sweep_done.connect(self._finish_sweep)
        self._resweep_timer = QTimer(self)
        self._resweep_timer.setSingleShot(True)
        self._resweep_timer.setInterval(500)
        self._resweep_timer.timeout.connect(self._resweep)
        # The Instruments column is NOT one of this doc's panes: the shell docks it into its
        # INSPECTOR while this tab shows (owner's call -- a third in-doc column starved the
        # ladder of width). Built here, owned here; the shell only mounts/unmounts it.
        self.instruments = self._build_instruments()
        # The read-only banner sits ABOVE the page stack, so the "nobehavior" guide shows it too: its
        # Add / Stamp / Generate doors are edits like any on the content page (GUI audit).
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.ro_banner = widgets.notice("", kind="warn")
        self.ro_banner.setContentsMargins(10, 8, 10, 0)
        self.ro_banner.hide()
        root.addWidget(self.ro_banner)
        pages = QWidget()
        root.addWidget(pages, 1)
        self._stack = QStackedLayout(pages)
        self._stack.setContentsMargins(0, 0, 0, 0)
        self._guide_page = self._build_guide(self._guide_state)
        self._stack.addWidget(self._guide_page)
        self._content = self._build_content()
        self._stack.addWidget(self._content)
        self._stack.setCurrentWidget(self._guide_page)

    # -- pages --
    def _build_guide(self, state):
        glyph = icons.Glyph("script", self.pal["muted"], 46)
        if state == "nobehavior":
            page = widgets.empty_state(
                "", "This field's NPCs have no behavior yet",
                teach="Behavior gives the field's named NPCs their own AI — patrols, chases, "
                      "alarms, combat — as priority branches you add by hand or stamp from a "
                      "ready-made archetype. The other route is a siege minigame: a whole "
                      "tower-defense battle whose army is generated when the field builds. "
                      "This tab then shows that army without editing it; its settings live in "
                      "the field's field.toml. A field takes one route or the other — the "
                      "Behavior guide describes both.",
                actions=[("Add a behavior unit…", self._add_unit),
                         ("Stamp an archetype…", self._stamp_archetype),
                         ("Generate a siege minigame…", self._stamp_siege),
                         ("Behavior guide", self._open_guide)],
                icon_pixmap=glyph)
            if self._protected:                    # a file that cannot save offers no edit door
                for b in page.findChildren(QPushButton):
                    if b.text() != "Behavior guide":
                        b.setEnabled(False)
                        b.setToolTip(self.ro_banner.text())
            return page
        return widgets.empty_state(                # "nofield" -- the front door
            "", "Behavior: the AI of a field's NPCs",
            teach="Open a campaign or a loose field and select a field in the tree — its "
                  "NPCs' behavior units, their priority ladders and the stage they move on "
                  "show here, where you can add, stamp and edit them.",
            icon_pixmap=glyph)

    def _open_guide(self):
        self._open_url(BEHAVIOR_GUIDE_URL)

    def _show_guide(self, state):
        self._guide_state = state
        old = self._guide_page
        self._guide_page = self._build_guide(state)
        self._stack.addWidget(self._guide_page)
        self._stack.setCurrentWidget(self._guide_page)
        self._stack.removeWidget(old)
        old.deleteLater()

    def _build_content(self):
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(10, 8, 10, 10)
        outer.setSpacing(8)
        head = QHBoxLayout()
        head.setSpacing(10)
        self.head_title = widgets.role_label("Behavior", "head")
        head.addWidget(self.head_title)
        # ElideLabel, not a plain caption: a long summary (the [siege] read-only banner)
        # must YIELD width, never floor the whole doc's minimum (snap-caught: it put a
        # 2300px sizeHint under the siege surface and starved the cast rail)
        self.head_sum = widgets.ElideLabel("")
        head.addWidget(self.head_sum, 1)
        outer.addLayout(head)
        split = QSplitter()
        split.setChildrenCollapsible(False)
        # cast rail (+ the Add-unit door)
        cast_col = QWidget()
        cv = QVBoxLayout(cast_col)
        cv.setContentsMargins(0, 0, 0, 0)
        cv.setSpacing(4)
        self.cast = QTreeWidget()
        self.cast.setHeaderHidden(True)
        self.cast.setAccessibleName("Behavior cast")
        self.cast.setAccessibleDescription(
            "Units, groups, pools, and data (counters, tables, schedules, scans, HUD strips). "
            "Selecting a unit shows its ladder and lights its radii on the stage.")
        self.cast.itemSelectionChanged.connect(self._on_cast_select)
        cv.addWidget(self.cast, 1)
        self.add_unit_btn = QPushButton("＋ Add unit…")
        self.add_unit_btn.setProperty("role", "quiet")
        self.add_unit_btn.setToolTip("Give one of this room's named NPCs a behavior. It starts small: a "
                                     "branch for when it dies and a fallback that holds still.")
        self.add_unit_btn.clicked.connect(self._add_unit)
        cv.addWidget(self.add_unit_btn)
        self.archetype_btn = QPushButton("＋ Archetype…")
        self.archetype_btn.setProperty("role", "quiet")
        self.archetype_btn.setToolTip(
            "Give a named NPC a ready-made behavior: sentry (watches and raises the "
            "alarm), patroller (walks a route made for it) or civilian (panics and flees). "
            "One undo step; move its route and posts with Stage edit.")
        self.archetype_btn.clicked.connect(self._stamp_archetype)
        cv.addWidget(self.archetype_btn)
        split.addWidget(cast_col)
        # center: the unit bar OUTSIDE the scroll (right-aligned controls inside an h-scrolling
        # container live off-screen -- snap-caught), then ladder over stage (stacked -- the
        # ratified answer to open question #1) with the branch editor between them
        center = QWidget()
        cl = QVBoxLayout(center)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(4)
        # The unit bar is a SpillRow (the Cutscene scene bar's cure): one line when it fits, the four
        # buttons under the unit's name when it does not. As one HBox its floor was the SUM -- 666 px
        # at 125 %, measured -- and that, not the ladder, was what floored the whole Behavior tab.
        lead = QWidget()
        lh = QHBoxLayout(lead)
        lh.setContentsMargins(0, 0, 0, 0)
        lh.setSpacing(10)
        tail = QWidget()
        bh = QHBoxLayout(tail)
        bh.setContentsMargins(0, 0, 0, 0)
        bh.setSpacing(10)
        self.unit_title = widgets.role_label("—", "cardtitle")
        lh.addWidget(self.unit_title)
        self.unit_stats = widgets.ElideLabel("", min_ch=12)   # yields width, but never to
        lh.addWidget(self.unit_stats, 1)                      # NOTHING (12ch ≈ "4 hp · 6 br…")
        self.add_branch_btn = QPushButton("＋ Branch")
        self.add_branch_btn.setProperty("role", "quiet")
        self.add_branch_btn.setToolTip("Add a branch just above the fallback row. It does nothing "
                                       "until you edit it.")
        self.add_branch_btn.clicked.connect(self._add_branch)
        bh.addWidget(self.add_branch_btn)
        self.remove_unit_btn = QPushButton("− Unit")
        self.remove_unit_btn.setProperty("role", "quiet")
        self.remove_unit_btn.setToolTip("Remove this behavior (the NPC stays; "
                                        "Ctrl+Z undoes).")
        self.remove_unit_btn.clicked.connect(self._remove_unit)
        bh.addWidget(self.remove_unit_btn)
        self.edit_btn = QPushButton("✥ Stage edit")
        self.edit_btn.setProperty("role", "quiet")
        self.edit_btn.setCheckable(True)
        self.edit_btn.setToolTip(
            "Edit on the stage: drag posts, route and refuge points and centres; drag a "
            "ring's grip to resize it; right-click a route point to add or delete one. "
            "Each drop is one undo step (Ctrl+Z).")
        self.edit_btn.toggled.connect(self._toggle_stage_edit)
        bh.addWidget(self.edit_btn)
        self.sim_btn = QPushButton("▶ Simulate")
        self.sim_btn.setProperty("role", "quiet")
        self.sim_btn.setCheckable(True)
        self.sim_btn.setToolTip(
            "Play the behavior here, without the game: play or scrub a timeline, watch ▶ "
            "step through the rows and the units move on the stage; click the stage to move "
            "the player.\nAn approximation, not proof it works in-game: walks are straight "
            "lines (no walkmesh), pooled units stay idle and battles are only logged. The "
            "strip lists every caveat.")
        self.sim_btn.toggled.connect(self._toggle_sim)
        bh.addWidget(self.sim_btn)
        self.unit_bar = widgets.SpillRow(lead, tail, margins=(10, 4, 10, 0))
        cl.addWidget(self.unit_bar)
        # rung E1: the tick-stepper strip (hidden until ▶ Simulate) — controls, the scrub
        # slider, and the honesty caption ON ITS FACE (offline ≠ in-game proof)
        self.sim_bar = QWidget()
        sv = QVBoxLayout(self.sim_bar)
        sv.setContentsMargins(10, 0, 10, 0)
        sv.setSpacing(2)
        srow = QHBoxLayout()
        srow.setSpacing(8)
        # Transport controls wear SVG icons (icons.py), never the unicode media glyphs —
        # U+23F1/U+23F8 fall back to the Windows emoji face and render as colour blobs
        # (snap-caught on the timer readout; owner's rule: no emoji, SVGs exist for this).
        self.sim_play = QPushButton()
        self.sim_play.setProperty("role", "quiet")
        self.sim_play.setCheckable(True)
        self.sim_play.setIcon(icons.icon("play", self.pal["text"]))
        self.sim_play.setAccessibleName("Play or pause the simulation")
        self.sim_play.setToolTip("Play / pause (30 ticks per second — the engine's own rate)")
        self.sim_play.toggled.connect(self._sim_play_toggled)
        srow.addWidget(self.sim_play)
        for glyph, n, tip in (("+1", 1, "Step one tick"),
                              ("+1 s", behaviorsim.TICKS_PER_SEC, "Step one second (30 ticks)")):
            b = QPushButton(glyph)
            b.setProperty("role", "quiet")
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, k=n: self._sim_show(self._sim_pos + k))
            srow.addWidget(b)
        self.sim_reset = QPushButton()
        self.sim_reset.setProperty("role", "quiet")
        self.sim_reset.setIcon(icons.icon("reset", self.pal["text"]))
        self.sim_reset.setAccessibleName("Back to tick 0")
        self.sim_reset.setToolTip("Back to tick 0 (boot)")
        self.sim_reset.clicked.connect(lambda: self._sim_show(0))
        srow.addWidget(self.sim_reset)
        self.sim_slider = QSlider(Qt.Orientation.Horizontal)
        self.sim_slider.setAccessibleName("Simulated tick")     # a slider is a real Tab stop
        self.sim_slider.setToolTip("Scrub the simulated timeline")
        self.sim_slider.valueChanged.connect(self._sim_scrub)
        # the scrub bar is the strip's central affordance: floor it so the labels can
        # never starve it to a sliver (snap-caught at 100 AND 150%)
        self.sim_slider.setMinimumWidth(int(120 * self._scale / 100))
        srow.addWidget(self.sim_slider, 1)
        self.sim_time = widgets.role_label("tick 0 · 0.0 s", "caption")
        self.sim_time.setProperty("mono", True)
        srow.addWidget(self.sim_time)
        sv.addLayout(srow)
        self.sim_event = widgets.ElideLabel("", mono=True)   # the latest event, its OWN line —
        sv.addWidget(self.sim_event)                         # never the slider's competitor
        self.sim_note = widgets.ElideLabel("")               # the honesty ledger's one-line face
        sv.addWidget(self.sim_note)
        self.sim_bar.hide()
        cl.addWidget(self.sim_bar)
        self._vsplit = QSplitter(Qt.Orientation.Vertical)
        self._vsplit.setChildrenCollapsible(False)
        self._ladder_actions = {
            "move": self._move_row, "edit": self._edit_branch, "delete": self._delete_row}
        self.ladder = LadderView(self.pal, actions=self._ladder_actions)
        lscroll = QScrollArea()
        lscroll.setWidgetResizable(True)
        lscroll.setWidget(self.ladder)             # h-bar stays as-needed: a denied width must
        lscroll.setFrameShape(QFrame.Shape.NoFrame)  # scroll, never clip (the round-13 law)
        self._vsplit.addWidget(lscroll)
        self.editor = BranchEditor(self.pal, on_apply=self._apply_branch,
                                   on_close=self._close_editor, check=self._check_branch)
        self.editor.hide()
        self._vsplit.addWidget(self.editor)
        self.canvas = StageCanvas(self.pal, scale=self._scale,
                                  on_move=self._on_stage_move,
                                  on_radius=self._on_stage_radius,
                                  on_insert=self._on_stage_insert,
                                  on_delete=self._on_stage_delete)
        self._vsplit.addWidget(self.canvas)
        k = self._scale / 100
        self._vsplit.setSizes([int(340 * k), 0, int(280 * k)])
        cl.addWidget(self._vsplit, 1)
        split.addWidget(center)
        split.setStretchFactor(1, 1)
        # Ask for LESS than the realistic ~700px budget at a 1280 window (snap-measured: a
        # request over the available width let Qt starve the CENTER pane while rails kept theirs).
        split.setSizes([int(170 * k), int(530 * k)])
        self._hsplit = split
        split.splitterMoved.connect(self._on_rail_drag)
        outer.addWidget(split, 1)
        return page

    def _build_instruments(self):
        """The Problems/Compile column. A PLAIN widget, no scroll wrapper of its own -- its
        host (the shell inspector) already scrolls, and its h-bar is off, so everything in
        here must wrap or scroll internally (the report box scrolls itself)."""
        col = QWidget()
        v = QVBoxLayout(col)
        v.setContentsMargins(0, 8, 0, 0)
        v.setSpacing(7)
        v.addWidget(widgets.role_label("PROBLEMS", "subtle"))
        self.problems_lbl = widgets.caption("")
        self.problems_lbl.setWordWrap(True)
        v.addWidget(self.problems_lbl)
        v.addWidget(widgets.role_label("WALKABILITY", "subtle"))
        srow = QHBoxLayout()
        srow.setSpacing(8)
        # The two buttons ELIDE (the Cutscene column's cure): a QPushButton's floor is its whole label, and
        # the Inspector that docks this column has no sideways scroll, so a narrow one CUT them mid-glyph.
        # Their floor is set in _yield_buttons, re-derived from the text-size dial.
        self.sweep_btn = widgets.ElideButton("Sweep routes")
        self.sweep_btn.setToolTip(
            "Check every route and chase against the field's walkmesh: a spot where a "
            "unit would get stuck is painted on the stage. Uses the walkmesh in the saved "
            "file and the routes as they are now; after the first check, each edit is "
            "checked again by itself.")
        self.sweep_btn.clicked.connect(lambda: self.sweep_now())
        srow.addWidget(self.sweep_btn)
        srow.addStretch(1)
        v.addLayout(srow)
        self.sweep_note = widgets.caption("")      # the summary + jam lines (error tier)
        self.sweep_note.setWordWrap(True)
        v.addWidget(self.sweep_note)
        self.sweep_warns = widgets.caption("")     # warnings + hints on their OWN tier -- one
        self.sweep_warns.setWordWrap(True)         # label would paint every hint jam-red
        v.addWidget(self.sweep_warns)
        v.addWidget(widgets.role_label("COMPILE", "subtle"))
        row = QHBoxLayout()
        row.setSpacing(8)
        self.compile_btn = widgets.ElideButton("Compile (dry)")
        self.compile_btn.setToolTip(
            "Run the saved field.toml through the real behavior compiler and report what "
            "it would make: its variables, the flags it uses and its size. Writes nothing.")
        self.compile_btn.clicked.connect(lambda: self.compile_now())
        row.addWidget(self.compile_btn)
        row.addStretch(1)
        v.addLayout(row)
        self.compile_note = widgets.caption("")
        self.compile_note.setWordWrap(True)
        v.addWidget(self.compile_note)
        self.flags_host = QWidget()
        self.flags_lay = QVBoxLayout(self.flags_host)
        self.flags_lay.setContentsMargins(0, 0, 0, 0)
        self.flags_lay.setSpacing(3)
        v.addWidget(self.flags_host)
        self.report_box = QPlainTextEdit()         # the app sheet makes any QPlainTextEdit the
        self.report_box.setReadOnly(True)          # mono well (log_bg + Cascadia)
        self.report_box.setAccessibleName("Compile report")
        self.report_box.setVisible(False)
        fm = QFontMetrics(self.report_box.font())
        self.report_box.setMinimumHeight(fm.lineSpacing() * 12)
        v.addWidget(self.report_box, 1)
        v.addStretch(0)
        self._instr_col = col
        self._yield_buttons()
        return col

    def _yield_buttons(self):
        """The docked column's buttons may shrink (eliding) to a floor that scales with the dial, so the
        column fits whatever width the Inspector gives it (CutsceneDoc._yield_buttons' rule). The lane
        buttons floor at 72 px; a flag row's short Copy at 48 px (its label yields first)."""
        k = self._scale / 100
        for b in self._instr_col.findChildren(widgets.ElideButton):
            b.setMinimumWidth(int((72 if b in (self.sweep_btn, self.compile_btn) else 48) * k))

    # -- shell hooks --
    def crumb_label(self):
        return f"Behavior — {self._member}" if self._member else "Behavior"

    def set_scale(self, pct):
        self._scale = pct
        self._yield_buttons()                      # the docked column's floors follow the dial
        if hasattr(self, "canvas"):
            self.canvas.set_scale(pct)
            self.sim_slider.setMinimumWidth(int(120 * pct / 100))

    def retheme(self, pal):
        self.pal = pal
        if hasattr(self, "canvas"):
            self.canvas.retheme(pal)
            self.ladder.pal = pal
            self.sim_play.setIcon(icons.icon(
                "pause" if self.sim_play.isChecked() else "play", pal["text"]))
            self.sim_reset.setIcon(icons.icon("reset", pal["text"]))
        if self._stack.currentWidget() is self._guide_page:
            self._show_guide(self._guide_state)    # rebuild: the glyph pixmap is palette-tinted
        elif self._raw is not None and self._member:
            self._render()                         # chips/canvas repaint under the new palette

    # -- the feed (shell-pushed, in-memory, no file I/O) --
    def show_none(self):
        if self.sim_btn.isChecked():
            self.sim_btn.setChecked(False)
        self._member = self._path = self._raw = None
        self._fed_sig = None
        self._show_readonly(None)
        self._close_editor()                       # its (unit, branch) named a field that is gone
        self._reset_compile()                      # the docked inspector column must not keep a
        self.problems_lbl.setText("")              # dead project's report or problems
        widgets.set_state(self.problems_lbl, "")
        self._reset_sweep()
        self._show_guide("nofield")

    def show_field(self, member, raw, path=None, *, dirty=False, readonly_reason=None):
        """Render the OPEN field's parsed dict. ``path`` (the saved file) feeds the Compile
        lane; ``dirty`` labels which truth the instruments would read. "Same field" is the
        member AND its file: a same-named copy must not inherit the other file's sweep mesh.
        ``readonly_reason``: why Save will not write this file (``editor.model.protected_reason``
        -- a bundled example), said in a banner BEFORE the author edits; None = writable."""
        self._show_readonly(readonly_reason)
        same_field = member == self._member and path == self._path
        sig = self._raw_sig(raw)
        # The SAME field re-fed a different document: an undo/redo or a reload swaps the dict, an Editor
        # form edit rewrites it in place. Either way it is an edit this doc did not make, so it owes the
        # invalidation _after_edit gives its own (the doc's own edits refresh _fed_sig before the refeed).
        changed = same_field and (raw is not self._raw or sig != self._fed_sig)
        if (not same_field or changed) and self.sim_btn.isChecked():
            self.sim_btn.setChecked(False)         # another field / another tree: the timeline is void
        self._member, self._raw, self._path, self._dirty = member, raw, path, dirty
        self._fed_sig = sig
        if not same_field:                         # BEFORE the no-behavior return below: a bare
            self._selected_unit = None             # field B must not keep field A's instruments
            self._close_editor()                   # its (unit, branch) belongs to the other field
            self._reset_compile()                  # another field's report must not linger
            self._reset_sweep()                    # ...nor its walkmesh or painted verdicts
            self._rail_user = False                # a new field re-earns the rail auto-fit
        elif self.editor.unit is not None:
            self._rebind_editor(strict=changed)
        if changed and self._sweep_armed and self._wmesh is not None:
            self._resweep_timer.start()            # the painted verdicts judged the OLD geometry
        if not self._resolve_view():
            self._show_guide("nobehavior")
            return
        self._stack.setCurrentWidget(self._content)
        self._render(refit=not same_field)

    def _show_readonly(self, reason):
        self._protected = bool(reason)
        text = widgets.protected_words(reason) if reason else ""
        self.ro_banner.setText(text)
        self.ro_banner.setAccessibleName(text)
        self.ro_banner.setVisible(bool(reason))

    def _resolve_view(self):
        """What the projections render: the open dict, or a [siege] field's desugared copy
        (read-only). Sets the edit affordances to match; False = nothing renderable."""
        self._view, self._readonly = self._raw, False
        if not behaviorscan.has_behavior(self._raw):
            gen = behaviorscan.generated_view(self._raw)
            if gen is None:
                return False
            (self._view, self._owner), self._readonly = gen, True
        owner = getattr(self, "_owner", "siege") if self._readonly else "siege"
        why_off = (self.ro_banner.text() if self._protected else
                   f"This field's behavior is GENERATED from its {owner} minigame, so the tab "
                   f"shows it without editing it. Change the [{owner}] block in the field's "
                   "field.toml — or delete it (or Ctrl+Z a fresh stamp) to add behavior by hand.")
        locked = self._locked()
        for b in (self.add_unit_btn, self.archetype_btn, self.add_branch_btn,
                  self.remove_unit_btn, self.edit_btn):
            b.setEnabled(not locked)
            # a disabled button must SAY WHY (Qt shows tooltips on disabled widgets);
            # the live tooltip is stashed once and restored when editing returns
            if locked:
                if b.property("livetip") is None:
                    b.setProperty("livetip", b.toolTip())
                b.setToolTip(why_off)
            elif b.property("livetip") is not None:
                b.setToolTip(b.property("livetip"))
        if locked and self.edit_btn.isChecked():
            self.edit_btn.setChecked(False)        # stage edit writes; a view has no writes
        self.ladder.actions = {} if locked else self._ladder_actions
        return True

    def _locked(self):
        """No edit door opens: a generated [siege] view, or a file Save will not write."""
        return self._readonly or self._protected

    def _render(self, *, refit=False):
        raw = self._view if self._view is not None else self._raw
        cast = behaviorscan.cast_model(raw)
        names = [u["name"] for u in cast["units"]]
        if self._selected_unit not in names:
            self._selected_unit = names[0] if names else None
        self.head_title.setText(self._member or "Behavior")
        self.head_sum.setText(behaviorscan.summary(raw) + (
            f"  ·  generated from its {getattr(self, '_owner', 'siege')} minigame — shown, not edited "
            f"here (change the [{getattr(self, '_owner', 'siege')}] block in field.toml)" if self._readonly else ""))
        self._fill_cast(cast)
        if refit:
            self._fit_rail()                       # the rail asks for its own longest row
        self._fill_ladder(cast)
        handles = (behaviorscan.stage_handles(raw) if self.edit_btn.isChecked()
                   and not self._locked() else None)
        self.canvas.set_guides(post_guides(raw, handles, Path(self._path).parent if self._path else None))
        self.canvas.set_model(behaviorscan.stage_model(raw), self._selected_unit, refit=refit,
                              handles=handles)
        problems = behaviorscan.validate_problems(raw)
        if problems:
            self.problems_lbl.setText("\n".join(f"• {p}" for p in problems))
            widgets.set_state(self.problems_lbl, "error")
        else:
            self.problems_lbl.setText("No structural problems.")
            widgets.set_state(self.problems_lbl, "")
        note = ("Compiled from the SAVED file — unsaved edits are not included. Save first "
                "for current numbers." if self._dirty else "")
        if not self._has_result():
            self.compile_note.setText(note or "Nothing compiled yet.")
        else:
            self._refresh_compile_note()           # an edit / undo / save since -> say STALE

    def _fill_cast(self, cast):
        self.cast.blockSignals(True)
        self.cast.clear()

        def sect(title):
            it = QTreeWidgetItem([title])
            it.setFlags(Qt.ItemFlag.ItemIsEnabled)   # a heading, not a choice
            self.cast.addTopLevelItem(it)
            return it

        selected_item = None
        units_it = sect("UNITS")
        for u in cast["units"]:
            bits = []
            if u.get("members"):
                bits.append(f"class ×{len(u['members'])}")
            if u["hp"] is not None:
                bits.append(f"{u['hp']} hp")
            if u["pooled"]:
                bits.append(f"pooled{' · ' + str(u['pool']) if u['pool'] else ''}")
            row = QTreeWidgetItem([u["name"] + ("   · " + " · ".join(bits) if bits else "")])
            tip = row.text(0)
            if u.get("members"):                   # the rail shows the count; hover names them
                tip += "\nmembers: " + ", ".join(u["members"])
            row.setToolTip(0, tip)                 # the rail elides; hover carries the full row
            row.setData(0, Qt.ItemDataRole.UserRole, ("unit", u["name"]))
            units_it.addChild(row)
            if u["name"] == self._selected_unit:
                selected_item = row
        for title, rows in (("GROUPS", [(g["name"], f"{len(g['members'])} members")
                                        for g in cast["groups"]]),
                            ("POOLS", [(p["name"], p["note"]) for p in cast["pools"]]),
                            ("DATA", [(d["name"], d["note"]) for d in cast["data"]])):
            if not rows:
                continue
            s = sect(title)
            for name, note in rows:
                it = QTreeWidgetItem([f"{name}   · {note}" if note else name])
                it.setToolTip(0, it.text(0))
                it.setData(0, Qt.ItemDataRole.UserRole, ("info", name))
                s.addChild(it)
        self.cast.expandAll()
        if selected_item is not None:
            self.cast.setCurrentItem(selected_item)
        self.cast.blockSignals(False)

    def _fill_ladder(self, cast):
        u = next((x for x in cast["units"] if x["name"] == self._selected_unit), None)
        stats = []
        if u:
            if u.get("members"):                   # a class: ONE program, every member runs it
                stats.append(f"one program shared by {len(u['members'])}")
            if u["hp"] is not None:
                stats.append(f"{u['hp']} hp")
            if u["speed"] is not None:
                stats.append(f"speed {u['speed']}")
            if u.get("speeds"):                    # per-member walk presets (class rows)
                stats.append("speeds " + "/".join(str(s) for s in u["speeds"]))
            n = u["branches"]
            stats.append(f"{n} branch{'es' if n != 1 else ''}")
            if u["pooled"]:
                stats.append("pooled")
        src = self._view if self._view is not None else self._raw
        rows = behaviorscan.ladder_model(src, self._selected_unit) \
            if self._selected_unit else []
        self.unit_title.setText(self._selected_unit or "—")
        self.unit_stats.setText(" · ".join(stats))
        self.ladder.set_rows(self._selected_unit, rows)

    # -- the cast rail's TAILOR: a pane denied its content's width elides every row --
    def _on_rail_drag(self, *_):
        if not self._rail_setting:
            self._rail_user = True                 # a DRAG (unlike a squeeze) is a preference

    def _fit_rail(self):
        """Ask the rail for its own longest row, capped: the 170px ctor default elided
        EVERY cast row's info bits at both CALIBRE rungs (snap-caught — "class ×3"
        rendered "class …", defeating the class-row face). Field switch only; a user
        drag holds until the next field."""
        if self._rail_user:
            return
        sizes = self._hsplit.sizes()
        total = sum(sizes)
        if total < 320:                            # never laid out yet: first show re-runs
            self._rail_pending = True              # (the Info Hub sidebar's allocation law)
            return
        self._rail_pending = False
        k = self._scale / 100
        want = (self.cast.sizeHintForColumn(0) + self.cast.indentation()
                + 2 * self.cast.frameWidth()
                + self.cast.verticalScrollBar().sizeHint().width() + 10)
        rail = max(int(150 * k), min(want, int(280 * k), total - int(430 * k)))
        if rail > 0 and abs(rail - sizes[0]) > 6:
            self._rail_setting = True
            try:
                self._hsplit.setSizes([rail, total - rail])
            finally:
                self._rail_setting = False

    def showEvent(self, ev):                       # noqa: N802 (Qt override)
        super().showEvent(ev)
        if self._rail_pending:                     # fed while hidden: fit on the real layout
            QTimer.singleShot(0, self._fit_rail)

    def hideEvent(self, ev):                       # noqa: N802 (Qt override)
        super().hideEvent(ev)
        if self.sim_play.isChecked():              # Play on a tab nobody sees ran the stepper at
            self.sim_play.setChecked(False)        # 30 Hz on the UI thread: pause (icon follows)

    def _on_cast_select(self):
        items = self.cast.selectedItems()
        payload = items[0].data(0, Qt.ItemDataRole.UserRole) if items else None
        if payload and payload[0] == "unit" and payload[1] != self._selected_unit:
            self._selected_unit = payload[1]
            src = self._view if self._view is not None else self._raw
            self._fill_ladder(behaviorscan.cast_model(src))
            self.canvas.select_unit(payload[1])
            if self._sim is not None:              # re-mark ▶ on the fresh ladder rows
                self._sim_show(self._sim_pos)

    # -- rung B: edits (all through behaviorscan's pure ops; the shell checkpoints via on_edit) --
    def _after_edit(self, label):
        """One committed mutation of the open dict: re-render, then hand the shell its undo
        step. The doc renders FIRST so a standalone (shell-less) host still shows the edit.
        The mutation has ALREADY landed in the open dict, so the shell's step runs in a
        ``finally``: a render that raises must not leave a changed document with no dirty dot
        and no undo step (``patrol = []`` once did exactly that)."""
        try:
            if self.sim_btn.isChecked():           # an edited tree voids the sim's timeline
                self.sim_btn.setChecked(False)
            if not self._resolve_view():
                self._show_guide("nobehavior")     # the last unit was removed
            else:
                if self._stack.currentWidget() is self._guide_page:
                    self._stack.setCurrentWidget(self._content)   # a [siege] stamp on a bare field
                self._render()
        finally:
            self._fed_sig = self._raw_sig(self._raw)   # OUR edit: the shell's refeed must not re-void it
            self._refresh_editor_origin()          # ...nor read as a change made UNDER the open editor
            self._refresh_compile_note()           # a report compiled before this edit is STALE
            if self.on_edit and self._member:
                self.on_edit(self._member, label)
            if self._sweep_armed and self._wmesh is not None:
                self._resweep_timer.start()        # the armed lane: re-judge on the warm mesh

    def _move_row(self, bi, delta):
        if not self._selected_unit:
            return
        n = len(behaviorscan.ladder_model(self._raw, self._selected_unit))
        if not (0 <= bi < n and 0 <= bi + delta < n):
            return                                 # an end row has nowhere to go: no edit, no undo step,
        #                                            and the open branch editor keeps its typing
        self._close_editor()                       # indices shift under a structural edit
        behaviorscan.move_branch(self._raw, self._selected_unit, bi, delta)
        self._after_edit(f"reorder {self._selected_unit} branches")

    def _delete_row(self, bi):
        if not self._selected_unit:
            return
        self._close_editor()
        behaviorscan.delete_branch(self._raw, self._selected_unit, bi)
        self._after_edit(f"delete {self._selected_unit} branch {bi + 1}")

    def _ask_branch_dialog(self):
        """Prod's ＋ Branch mini-wizard (instance dialog, the modal-seam law); tests
        inject ``_ask_branch``. Returns ("blank"|key, target-or-None) or None."""
        dlg = BranchWizard(self.pal, self._raw, self._selected_unit, self)
        return widgets.exec_and_free(dlg, dlg.picked)    # parented to the doc: freed once it answers

    def _add_branch(self):
        if not self._selected_unit:
            return
        picked = self._ask_branch()
        if not picked:
            return
        kind, target = picked
        if kind == "blank":
            at = behaviorscan.add_branch(self._raw, self._selected_unit)
            self._after_edit(f"add {self._selected_unit} branch")
            self._edit_branch(at)                  # a fresh branch opens ready to shape
        else:
            at = behaviorscan.stamp_branch(self._raw, self._selected_unit, kind, target)
            if (self.editor.unit == self._selected_unit and self.editor.bi is not None
                    and self.editor.bi >= at):
                self.editor.bi += 1                # the stamp took this index: follow the branch it held
            self._after_edit(f"stamp {kind} branch on {self._selected_unit}")

    def _edit_branch(self, bi):
        unit = self._selected_unit
        rows = behaviorscan.ladder_model(self._raw, unit) if unit else []
        if not unit or not 0 <= bi < len(rows):
            return
        branch = behaviorscan._unit_row(self._raw, unit)["branch"][bi]
        self.editor.open_branch(unit, bi, behaviorscan.branch_toml(branch))
        s = self._vsplit.sizes()                   # opening must not crush the stage to a sliver
        if s[1] < 120:                             # (snap-caught): take from the LADDER first,
            e = max(150, min(240, self.editor.sizeHint().height()))   # keep the canvas usable
            total = sum(s)
            canvas = max(140, min(s[2], total - e - 160))
            self._vsplit.setSizes([max(120, total - e - canvas), e, canvas])

    def _close_editor(self):
        self.editor.hide()
        self.editor.unit = self.editor.bi = self.editor.origin = None

    def _refresh_editor_origin(self):
        """After the doc's OWN edit (a stage drag on the open branch, a stamp), the branch the editor
        guards is the one now at its index: a later outside refeed then compares against THAT, and only
        a change made by someone else closes the editor (a drag used to make the next unrelated form edit
        throw the typed text away)."""
        if self.editor.unit is None:
            return
        try:
            branch = behaviorscan._unit_row(self._raw, self.editor.unit)["branch"][self.editor.bi]
            self.editor.origin = behaviorscan.branch_toml(branch)
        except Exception:                          # noqa: BLE001 -- the rebind decides; this only refreshes
            pass

    def _rebind_editor(self, *, strict):
        """A same-field refeed: keep the open branch editor only while ``(unit, index)`` still names
        the branch it opened. An index off the end closes it; so does -- when the document changed
        under the doc (``strict``: an undo, a reload, a form edit) -- a branch at that index that is
        no longer the one it opened (``＋ Branch`` then Ctrl+Z left the index on the FALLBACK, and
        Apply overwrote it). A branch still there keeps the text being typed."""
        unit, bi = self.editor.unit, self.editor.bi
        try:
            branch = behaviorscan._unit_row(self._raw, unit)["branch"][bi]
            if bi < 0 or (strict and behaviorscan.branch_toml(branch) != self.editor.origin):
                branch = None
        except Exception:                          # noqa: BLE001 -- unit/branch gone, or no [behavior]
            branch = None
        if branch is None:
            self._close_editor()

    def _check_branch(self, text):
        """The editor's live readout: (branch, note, state) -- parse errors in red, doc-level
        validate() problems in the compiler's own words, else the quiet go-ahead."""
        branch, err = behaviorscan.parse_branch(text)
        if err:
            return None, err, "error"
        problems = behaviorscan.check_edit(self._raw, self.editor.unit, self.editor.bi, branch)
        if problems:
            return branch, "\n".join(f"• {p}" for p in problems), "warn"
        return branch, "Valid — Apply writes it into the open document.", ""

    def _apply_branch(self):
        unit, bi = self.editor.unit, self.editor.bi
        if unit is None:
            return
        branch, err = behaviorscan.parse_branch(self.editor.box.toPlainText())
        if err:
            self.editor.note.setText(err)
            widgets.set_state(self.editor.note, "error")
            return
        behaviorscan.set_branch(self._raw, unit, bi, branch)
        self.editor.origin = behaviorscan.branch_toml(branch)   # the editor now holds THIS branch
        self._after_edit(f"edit {unit} branch {bi + 1}")

    def _ask_unit_dialog(self, names):
        """Prod's picker (an INSTANCE QInputDialog -- the static execs in C++ past every test
        patch); tests/snaps inject ``_ask_unit`` instead."""
        from PySide6.QtWidgets import QInputDialog
        dlg = QInputDialog(self)
        dlg.setWindowTitle("Add a behavior unit")
        dlg.setLabelText("Which [[npc]] gets a behavior tree?")
        dlg.setComboBoxItems(names)
        dlg.setOption(QInputDialog.InputDialogOption.UseListViewForComboBoxItems, True)
        # parented to the doc: without the free every Add unit left one more dead dialog alive under it
        return widgets.exec_and_free(dlg, dlg.textValue)

    def _no_free_npcs_msg(self):
        """Why the npc picker is empty — playtest-caught: with ZERO npcs on the field the
        old all-taken wording ('Every named [[npc]] already has a behavior unit') described
        a cast that did not exist."""
        if any(n.get("name") for n in (self._raw.get("npc") or [])):
            return ("Every named [[npc]] already has a behavior unit — add another "
                    "[[npc]] first (the Editor tab's NPCs group).")
        return ("This field has no named [[npc]]s yet — behavior runs ON npcs. Add some "
                "in the Editor tab's NPCs group, then come back and stamp.")

    def _add_unit(self):
        if self._raw is None or self._locked():
            return
        names = behaviorscan.npc_candidates(self._raw)
        if not names:
            self.problems_lbl.setText(self._no_free_npcs_msg())
            widgets.set_state(self.problems_lbl, "warn")
            return
        name = self._ask_unit(names)
        if not name:
            return
        behaviorscan.add_unit(self._raw, name)
        self._selected_unit = name
        if self._stack.currentWidget() is self._guide_page:   # first unit on a bare field
            self._stack.setCurrentWidget(self._content)
        self._after_edit(f"add behavior unit {name}")

    def _stamp_siege(self):
        """The [siege] authoring half: write the skeleton, render its read-only view the
        same tick (its settings are edited in the field.toml from here)."""
        if self._raw is None or self._locked():
            return
        try:
            label = behaviorscan.stamp_siege(self._raw)
        except ValueError as e:
            self.problems_lbl.setText(str(e))
            widgets.set_state(self.problems_lbl, "warn")
            return
        self._after_edit(label)

    def _remove_unit(self):
        unit = self._selected_unit
        if not unit:
            return
        self._close_editor()
        behaviorscan.delete_unit(self._raw, unit)
        self._selected_unit = None
        self._after_edit(f"remove behavior unit {unit}")

    # -- rung D: archetype stamps (whole proven trees through ONE pure op + one undo step) --
    def _ask_stamp_dialog(self):
        """Prod's wizard (an INSTANCE dialog — the modal-seam law; tests/snaps inject
        ``_ask_stamp``). Returns (key, npc, target-or-partner) or None. The wizard
        owns every in-dialog legality question (guard-without-an-enemy, pair-without-
        a-partner) with the teach on its face — only the zero-free-npc case refuses
        before the door opens (there is nothing to show)."""
        dlg = ArchetypeWizard(self.pal, self._raw, self)
        return widgets.exec_and_free(dlg, dlg.picked)    # parented to the doc: freed once it answers

    def _stamp_archetype(self):
        if self._raw is None or self._locked():
            return
        if not behaviorscan.npc_candidates(self._raw):
            self.problems_lbl.setText(self._no_free_npcs_msg())
            widgets.set_state(self.problems_lbl, "warn")
            return
        picked = self._ask_stamp()
        if not picked:
            return
        key, name, target = picked
        label = behaviorscan.stamp_archetype(self._raw, key, name, target)
        self._selected_unit = name
        if self._stack.currentWidget() is self._guide_page:   # first unit on a bare field
            self._stack.setCurrentWidget(self._content)
        self._after_edit(label)

    # -- rung E1: the offline tick-stepper. The Sim READS the doc and never writes it;
    # any edit exits sim mode (the timeline would be a lie about the new tree). --
    def _toggle_sim(self, on):
        if on:
            src = self._view if self._view is not None else self._raw
            if src is None or not behaviorscan.has_behavior(src):
                self.sim_btn.setChecked(False)
                return
            if self.edit_btn.isChecked():          # sim and stage-edit are exclusive modes
                self.edit_btn.setChecked(False)
            try:
                sim = behaviorsim.Sim(src)
            except Exception as e:                 # noqa: BLE001 -- a doc that validates clean
                self.sim_btn.setChecked(False)     # can still be one the stepper cannot build:
                self.problems_lbl.setText(         # say so, never a silent dead toggle
                    f"Simulate could not start on this document — {type(e).__name__}: {e}")
                widgets.set_state(self.problems_lbl, "warn")
                return
            self._sim = sim
            self._sim_pos = 0
            # the honesty ledger ON THE FACE, one line (the short tags), the full
            # sentences on hover — the 4-line wrap pushed the doc 140px wider
            self.sim_note.setFullText("offline approximation — "
                                      + " · ".join(self._sim.short)
                                      + " — hover for the full ledger")
            self.sim_note.setToolTip("\n".join(self._sim.notes))
            self._sim_bad_said = 0
            widgets.set_state(self.sim_note, "")
            self.sim_event.setFullText("")
            self.sim_bar.show()
            self.canvas.set_sim_mode(True)
            self.canvas.on_sim_click = self._sim_move_player
            self._sim_show(0)
        else:
            self._sim_timer.stop()
            self.sim_play.setChecked(False)
            self._sim = None
            self.sim_bar.hide()
            self.canvas.set_sim_mode(False)
            self.canvas.on_sim_click = None
            self.ladder.set_sim_sel(None)

    def _sim_show(self, tick):
        if self._sim is None:
            return
        horizon = sim_horizon(self._raw)
        tick = max(0, min(int(tick), horizon))
        if tick >= horizon and self.sim_play.isChecked():
            self.sim_play.setChecked(False)        # the end of the horizon: Play stops here
        try:
            st = self._sim.at(tick)
        except Exception as e:                     # noqa: BLE001 -- Play calls this ~30x/s: a
            self._sim_timer.stop()                 # raise here was a silent traceback storm
            self.sim_play.setChecked(False)        # with the timeline frozen. Stop, and SAY it.
            self.sim_event.setFullText(f"sim stopped at tick {tick} — "
                                       f"{type(e).__name__}: {e}")
            return
        self.sim_note.setToolTip("\n".join(self._sim.notes))   # ledger notes grow as it steps
        bad = len(getattr(self._sim, "unreadable", ()) or ())
        if bad and getattr(self, "_sim_bad_said", 0) != bad:
            # ON THE FACE, not only on hover: a condition the sim reads as FALSE is one the compiler
            # will refuse, and a sim that quietly runs it is a preview that lies
            self._sim_bad_said = bad
            self.sim_note.setFullText(f"{bad} condition(s) could not be read — they read as FALSE here, "
                                      "and the compiler will refuse them; hover for which")
            widgets.set_state(self.sim_note, "warn")
        self._sim_pos = tick
        self.sim_slider.blockSignals(True)
        self.sim_slider.setMaximum(min(horizon,
                                       max(self.sim_slider.maximum(), self._sim.head,
                                           tick + behaviorsim.TICKS_PER_SEC)))
        self.sim_slider.setValue(tick)
        self.sim_slider.blockSignals(False)
        t = f"tick {tick} · {tick / behaviorsim.TICKS_PER_SEC:.1f} s"
        if st["timer"] is not None:                # the word, not U+23F1 (emoji-face blob)
            t += f" · timer {st['timer']:.0f}s" + (" (frozen)" if st["timer_frozen"] else "")
        if tick >= horizon:                        # say why the timeline stops, never just stop
            t += f" · end of the {horizon / behaviorsim.TICKS_PER_SEC / 60:g}-minute horizon"
        self.sim_time.setText(t)
        ev = self._sim.events[st["events"] - 1] if st["events"] else None
        self.sim_event.setFullText(
            f"{ev.tick / behaviorsim.TICKS_PER_SEC:.1f}s {ev.unit}: {ev.text}"
            if ev is not None else "")
        self.canvas.set_sim(st)
        sels = {u["sel"] for u in st["units"].values()
                if u["unit"] == self._selected_unit and u["sel"] >= 0}
        self.ladder.set_sim_sel(sels)

    def _sim_play_toggled(self, on):
        self.sim_play.setIcon(icons.icon("pause" if on else "play", self.pal["text"]))
        if on:
            self._sim_timer.start()
        else:
            self._sim_timer.stop()

    def _sim_scrub(self, v):
        if self._sim is not None:
            self._sim_show(v)

    def _sim_move_player(self, x, z):
        if self._sim is None:
            return
        self._sim.move_player(self._sim_pos, int(round(x)), int(round(z)))
        self._sim_show(self._sim_pos)

    # -- rung C: authoring on the stage (drops commit through behaviorscan's pure ops;
    # the canvas only reports — it never touches the raw dict) --
    def _toggle_stage_edit(self, on):
        if on and self.sim_btn.isChecked():        # the two stage modes are exclusive
            self.sim_btn.setChecked(False)
        self.canvas.set_edit(on)
        if self._raw is not None and behaviorscan.has_behavior(self._raw):
            self._render()                         # feed/clear the handle layer

    def _on_stage_move(self, hid, x, z):
        self._after_edit(behaviorscan.apply_move(self._raw, hid, x, z))

    def _on_stage_radius(self, rid, r):
        self._after_edit(behaviorscan.apply_radius(self._raw, rid, r))

    def _on_stage_insert(self, lid):
        self._after_edit(behaviorscan.insert_route_point(self._raw, lid))

    def _on_stage_delete(self, lid):
        try:
            label = behaviorscan.delete_route_point(self._raw, lid)
        except ValueError as e:                    # the 2-point floor: refuse and say why
            self.problems_lbl.setText(str(e))
            widgets.set_state(self.problems_lbl, "warn")
            return
        self._after_edit(label)

    # -- the Compile lane (the doc's only disk touch; user-invoked, worker thread) --
    def compile_now(self, *, sync=False):
        if self._busy or self._raw is None:
            return
        if not self._path:
            self.compile_note.setText("This document has no saved file yet — save it first, "
                                      "then compile.")
            return
        self._busy = True
        self.compile_btn.setEnabled(False)
        self.compile_btn.setText("Compiling…")
        gen, path = self._compile_gen, self._path
        # what THIS compile reads, pinned at the press (by field): the report goes stale the moment
        # the open document moves off it (an edit, an undo, the Editor form) or a save lands
        self._pending_basis = (path, (self._compiled_sig(path), self._dirty))
        flags = self.flag_names_fn() if self.flag_names_fn else None
        if sync:                                   # the deterministic test/snap lane
            self._finish_compile((gen, path, behaviorscan.dry_compile(path, flags)))
            return
        threading.Thread(target=self._worker, args=(gen, path, flags), daemon=True).start()

    def _worker(self, gen, path, flags=None):
        res = behaviorscan.dry_compile(path, flags)
        try:
            self._compile_done.emit((gen, path, res))   # RuntimeError-guarded: the doc may be dead
        except RuntimeError:
            pass

    def _finish_compile(self, payload):
        gen, path, res = payload
        if gen != self._compile_gen and path != self._path:
            return                                 # another field's report never lands on this one
        # (a switch away and BACK bumps the gen, but the report is still this field's: keep it)
        self._busy = False
        self.compile_btn.setEnabled(True)
        self.compile_btn.setText("Compile (dry)")
        basis = None
        if self._pending_basis is not None and self._pending_basis[0] == path:
            basis, self._pending_basis = self._pending_basis[1], None
        self._set_result(res, basis)

    def _reset_compile(self):
        """Field switch / project close: drop the report AND any compile still in flight (its
        result lands stale), and free the button -- the dropped run will never come back for it."""
        self._compile_gen += 1
        self._busy = False
        self.compile_btn.setEnabled(True)
        self.compile_btn.setText("Compile (dry)")
        self._set_result(None)

    @staticmethod
    def _raw_sig(raw):
        """The fed document's content, comparable across feeds (an in-place edit keeps the dict's
        identity, so identity alone misses an Editor form edit). A field dict is small; repr is exact."""
        return None if raw is None else repr(raw)

    # -- the sweep lane (rung C): walkability verdicts painted in place. The FIRST press
    # is the doc's other user-invoked disk touch (the SAVED field's walkmesh); once armed,
    # every committed edit re-judges the OPEN geometry on the warm mesh, debounced, on a
    # worker -- the two-truths split, stated on the button.
    def sweep_now(self, *, sync=False, warm=False):
        """Sweep the routes. An explicit press reads the SAVED walkmesh every time (its tooltip
        says so; a regenerate may have replaced it); only the automatic re-judge rides warm."""
        src = self._view if self._view is not None else self._raw
        if self._sweep_busy or src is None or not behaviorscan.has_behavior(src):
            return
        wmesh = self._wmesh if warm else None
        if wmesh is None and not self._path:
            self.sweep_note.setText("This document has no saved file yet — the walkmesh "
                                    "comes from disk, so save first, then sweep.")
            widgets.set_state(self.sweep_note, "warn")
            return
        self._sweep_busy = True
        self.sweep_btn.setEnabled(False)
        self.sweep_btn.setText("Sweeping…")
        import copy as _copy
        raw = _copy.deepcopy(src)                  # the worker must never race the GUI's dict;
        #                                            a [siege] view sweeps its GENERATED routes
        gen, path = self._sweep_gen, self._path
        flags = (self.flag_names_fn() if self.flag_names_fn and wmesh is None else None)
        if sync:                                   # the deterministic test/snap lane
            self._finish_sweep((gen, *self._sweep_work(path, raw, wmesh, flags)))
            return
        threading.Thread(target=self._sweep_worker, args=(gen, path, raw, wmesh, flags),
                         daemon=True).start()

    @staticmethod
    def _sweep_work(path, raw, wmesh, flag_names=None):
        if wmesh is None:
            wmesh, err = behaviorscan.load_walkmesh(path, flag_names)
            if wmesh is None:
                res = behaviorscan.SweepResult()
                res.error = f"no walkmesh resolved — {err}"
                return res, None
        return behaviorscan.sweep_geometry(raw, wmesh), wmesh

    def _sweep_worker(self, gen, path, raw, wmesh, flags=None):
        res, mesh = self._sweep_work(path, raw, wmesh, flags)
        try:
            self._sweep_done.emit((gen, res, mesh))    # RuntimeError-guarded: doc may be dead
        except RuntimeError:
            pass

    def _finish_sweep(self, payload):
        gen, res, wmesh = payload
        if gen != self._sweep_gen:
            return                                 # a stale field's verdicts never paint
        self._sweep_busy = False
        self.sweep_btn.setEnabled(True)
        self.sweep_btn.setText("Sweep routes")
        if wmesh is not None:
            self._wmesh = wmesh
        else:                                      # the floor did not load: nothing may be judged
            self._wmesh = None                     # on the OLD one (an edit's re-sweep would paint
            self._sweep_armed = False              # over this error)
            self._resweep_timer.stop()
        if not res.ok:
            self.sweep_note.setText(res.error or "Sweep failed.")
            widgets.set_state(self.sweep_note, "error")
            self.sweep_warns.setText("")
            self.canvas.set_verdicts(None)         # a failed sweep must not leave stale paint
            return
        self._sweep_armed = True
        self.canvas.set_verdicts(res)
        errs = [t for k, t in res.lines if k == "error"]
        rest = [t for k, t in res.lines if k != "error"]
        warns = sum(1 for k, _t in res.lines if k == "warn")
        bits = ([f"{len(errs)} jam{'s' if len(errs) != 1 else ''}"] if errs else []) \
            + ([f"{warns} warning{'s' if warns != 1 else ''}"] if warns else [])
        head = (" · ".join(bits) + " — painted on the stage.") if bits else ""
        self.sweep_note.setText("\n".join(([head] if head else [])
                                          + [f"• {t}" for t in errs]))
        widgets.set_state(self.sweep_note, "error" if errs else "")
        self.sweep_warns.setText("\n".join(f"• {t}" for t in rest))
        widgets.set_state(self.sweep_warns, "warn" if warns else "")

    def _resweep(self):
        if self._sweep_busy:
            self._resweep_timer.start()            # let the in-flight run land first
            return
        self.sweep_now(warm=True)

    def _reset_sweep(self):
        """Field switch / project close: another field's mesh or verdicts must not linger."""
        self._sweep_gen += 1
        self._resweep_timer.stop()
        self._wmesh = None
        self._sweep_armed = False
        self._sweep_busy = False
        self.sweep_btn.setEnabled(True)
        self.sweep_btn.setText("Sweep routes")
        self.sweep_note.setText("")
        widgets.set_state(self.sweep_note, "")
        self.sweep_warns.setText("")
        widgets.set_state(self.sweep_warns, "")
        self.canvas.set_verdicts(None)

    def _has_result(self):
        return self._result is not None

    def _compiled_sig(self, path):
        """The content THIS compile reads: the open document when it is saved, else the SAVED file
        (a dirty compile reads disk, not the buffer). None when the file cannot be read."""
        if not self._dirty:
            return self._raw_sig(self._raw)
        try:
            from ..editor.model import FieldDoc
            return self._raw_sig(FieldDoc.load(path).data)
        except Exception:                          # noqa: BLE001 -- unreadable: judged by the dirty flag
            return None

    def _result_is_stale(self):
        """The report no longer describes what the author has. It describes the content it compiled
        (``sig``): current while the open document IS that content (an undo back to the saved state
        included); while unsaved edits stand over a dirty compile, the SAVED note says so instead; any
        other move off it -- an edit after a clean compile, a save after a dirty one -- is STALE."""
        if self._result is None or self._result_basis is None:
            return False
        sig, was_dirty = self._result_basis
        if sig is None:
            return bool(was_dirty and not self._dirty)
        if self._raw_sig(self._raw) == sig:
            return False
        return not (was_dirty and self._dirty)

    def _refresh_compile_note(self):
        if self._result is None:
            return
        text = self._result_text
        stale = self._result_is_stale()
        if stale:
            text += ("\nSTALE — the document changed since this compile (an edit or a save). "
                     "Compile again for current numbers.")
        elif self._result.ok and self._result_basis and self._result_basis[1] and self._dirty:
            text += "\nRead from the SAVED file — unsaved edits not included."
        self.compile_note.setText(text)
        widgets.set_state(self.compile_note,
                          "error" if not self._result.ok else ("warn" if stale else ""))

    def _set_result(self, res, basis=None):
        """``basis`` is (the open document's _raw_sig, dirty) the compile was pressed at; a
        result fed without one (a direct test feed) is judged against the document as it is now."""
        self._result = res
        self._result_basis = (None if res is None
                              else basis or (self._raw_sig(self._raw), self._dirty))
        while self.flags_lay.count():
            w = self.flags_lay.takeAt(0).widget()
            if w is not None:
                w.hide()                           # hide BEFORE the reparent -- see set_rows
                w.setParent(None)
                w.deleteLater()
        if res is None:
            self.report_box.setVisible(False)
            self.report_box.setPlainText("")
            self._result_text = ""
            self.compile_note.setText("Nothing compiled yet.")
            widgets.set_state(self.compile_note, "")
            return
        if not res.ok:
            self._result_text = ("\n".join(f"• {p}" for p in res.problems)
                                 or "Compile failed.")
            self._refresh_compile_note()
            self.report_box.setVisible(False)
            return
        head = f"Compiles — {res.new_bytes:,} B of new bytecode" if res.new_bytes else "Compiles."
        if res.stable_hash:
            head += f" · hash {res.stable_hash[:8]}"
        self._result_text = head
        self._refresh_compile_note()
        for name, idx in list(res.public_flags) + list(res.pool_flags):
            # the docked column has no sideways scroll, so the row YIELDS: Copy spills under the face
            # when the whole face does not fit beside it, and the face elides the flag NAME (its whole
            # text on hover) -- never the INDEX (_FlagLabel, _FlagRow)
            btn = widgets.ElideButton("Copy")      # short: the ~200px rail clipped the long form
            btn.setProperty("role", "quiet")
            btn.setToolTip(f"Copy `set_flag = [{idx}, 1]` — paste into a [[choice]] option row.")
            btn.clicked.connect(lambda _=False, i=idx:
                                QGuiApplication.clipboard().setText(f"set_flag = [{i}, 1]"))
            self.flags_lay.addWidget(_FlagRow(_FlagLabel(name, idx), btn))
        self._yield_buttons()                      # the new Copy buttons take the dial's floor too
        text = res.report or ""
        if res.routed:
            text += "\n\nauto-routed legs:\n" + "\n".join(f"  {r}" for r in res.routed)
        if res.size_text:
            text += "\n\n" + res.size_text
        self.report_box.setPlainText(text.strip())
        self.report_box.setVisible(True)

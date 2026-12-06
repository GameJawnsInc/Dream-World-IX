"""The Inspector's room map: one field's floor and what stands on it, seen from straight above.

NORTH IS UP. This is a WORLD view (+z up, +x right) and says so with its N mark: on a camera that is
turned, "up on this map" is not "up on the art" (the cardinal law -- ``laying-out-ff9-fields``). It
answers "where is this row, next to everything else?" beside the tree; the Place tab is where things are
moved.

It draws straight on the Inspector pane's own ground in two tokens and invents no colour of its own:
``muted`` for everything, ``focus`` (the 3:1 non-text rung) for the selected row -- and the selection is
bigger and heavier too, so it never rests on hue alone. The only words it paints are the N mark; anything
longer belongs in the card under it, where text wraps.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget

from ..editor import fieldrefs
from ..editor.theme import derive
from . import style

HEIGHT = 150           # px at 100% -- scaled by the text-size dial, like every painted surface
MIN_HEIGHT = 84
ASPECT = 0.72          # ...but never much taller than the pane is wide (see fit_width)
DOT = 3.0              # an unselected point's radius, before the mark scale
DOT_SEL = 4.5
HIT = 9.0              # how near the pointer must be to a point
MIN_SPAN = 800.0       # world units: one lone row is not zoomed until it fills the pane
COLLIDE = 96.0         # an object's own collision radius, drawn true to scale around the selection
_SOLID = ("npc", "prop", "chest")          # the kinds that take up room on the floor

KIND_WORDS = {"npc": "NPC", "prop": "prop", "chest": "chest", "marker": "marker", "sps": "effect",
              "spawn": "where the player starts", "arrival": "where the player arrives from a door",
              "gateway": "gateway", "event": "event", "choice": "choice zone", "surface": "surface"}


def outline(tris) -> list:
    """The floor's OUTLINE: every triangle edge that belongs to one triangle only, as ``((x, z), (x, z))``.
    Matched by position, not by vertex index -- a real field's floors use separate vertex sets."""
    count = {}
    for tri in tris:
        pts = [(round(p[0], 1), round(p[1], 1)) for p in tri]
        for a, b in ((pts[0], pts[1]), (pts[1], pts[2]), (pts[2], pts[0])):
            if a != b:
                k = (a, b) if a <= b else (b, a)
                count[k] = count.get(k, 0) + 1
    return [k for k, n in count.items() if n == 1]


def mark_words(m) -> str:
    """One mark in a sentence, for its tooltip: what it is, where, and which way it faces."""
    head = f"{m.label} — {KIND_WORDS.get(m.kind, m.kind)}"
    if m.xz is not None:
        head += f", at {int(round(m.xz[0]))}, {int(round(m.xz[1]))}"
    if m.face is not None:
        head += f", facing {fieldrefs.facing_word(m.face)}"
    return head


class RoomSketch(QWidget):
    """A small top-down drawing of one field. :meth:`set_room` feeds it; ``picked`` says which row's mark
    was clicked (its tree key)."""

    picked = Signal(str)

    def __init__(self, pal, scale=100, parent=None):
        super().__init__(parent)
        self._pal = derive(dict(pal))               # `focus` is a derived token; a base palette lacks it
        self._scale = int(scale or 100)
        self._marks, self._floor, self._edges = [], (), []
        self._selected = frozenset()
        self._avail = None                              # the pane's width, once the shell says (fit_width)
        self.setMouseTracking(True)                     # hover names a mark without a button held
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)     # a pointer shortcut: every row is in the tree
        # never the pane's width floor -- the card law the Inspector's labels already follow
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.setAccessibleName("Room map")
        self._apply_height()

    # ---------------------------------------------------------------- feed
    def set_room(self, marks, floor=(), selected=(), note=""):
        """``marks``: :class:`fieldrefs.Mark` rows; ``floor``: world ``(x, z)`` triangles; ``selected``:
        the tree keys to pick out; ``note``: why nothing (or something else) is picked -- read out with
        the map, and printed by the card under it, never painted here."""
        self._marks = list(marks)
        self._floor = tuple(floor)
        self._edges = outline(self._floor)
        self._selected = frozenset(selected)
        picked = [m.label for m in self._marks if m.key in self._selected]
        words = f"Seen from above, north up. {len(self._marks)} placed."
        if picked:
            words += " Selected: " + ", ".join(picked[:6]) + ("…" if len(picked) > 6 else "") + "."
        if note:
            words += " " + str(note)
        self.setAccessibleDescription(words)
        self.update()

    def marks(self) -> list:
        return list(self._marks)

    def selected(self) -> frozenset:
        return self._selected

    def retheme(self, pal):
        self._pal = derive(dict(pal))
        self.update()

    def set_scale(self, pct):
        self._scale = int(pct or 100)
        self._apply_height()
        self.update()

    # ---------------------------------------------------------------- geometry
    def _height(self) -> int:
        hi = style.scale_px(HEIGHT, self._scale)
        if self._avail is None:
            return hi
        return max(style.scale_px(MIN_HEIGHT, self._scale), min(hi, int(self._avail * ASPECT)))

    def _apply_height(self):
        self.setFixedHeight(self._height())
        self.updateGeometry()

    def fit_width(self, avail):
        """Size for a pane ``avail`` px wide. The dial sets the height, but a NARROW pane at a large
        text size got a drawing far taller than it was wide, most of it empty -- so the height is held
        to the width. The caller passes the pane's OUTER width, which a scrollbar coming or going does
        not move: a height that followed the viewport would chase its own scrollbar."""
        self._avail = max(0, int(avail))
        if self.height() != self._height():
            self._apply_height()

    def sizeHint(self):                                 # noqa: N802 (Qt override)
        return QSize(220, self._height())

    def minimumSizeHint(self):                          # noqa: N802 (Qt override)
        return QSize(0, self._height())

    def _g(self) -> float:
        """The MARK scale. Marks follow the text-size dial only as far as the drawing has room: a big
        dial in a narrow pane used to grow the marks while the room stayed small, and they piled up."""
        room = max(1.0, min(self.width(), self.height()) / 120.0)
        return min(self._scale / 100.0, room)

    def _n_font(self) -> QFont:
        f = QFont(self.font())
        f.setPixelSize(style.type_px("type_caption", self._scale))
        return f

    def _gutter(self) -> float:
        """The strip on the right kept for the N mark, so it never sits on the floor."""
        return QFontMetrics(self._n_font()).horizontalAdvance("N") + 14.0 * self._g()

    def _view(self):
        """``(scale, x0, z1, ox, oy)`` fitting everything into the widget, or None with nothing to draw."""
        b = fieldrefs.bounds(self._marks, self._floor)
        if b is None:
            return None
        x0, z0, x1, z1 = b
        if x1 - x0 < MIN_SPAN:
            c = (x0 + x1) / 2.0
            x0, x1 = c - MIN_SPAN / 2.0, c + MIN_SPAN / 2.0
        if z1 - z0 < MIN_SPAN:
            c = (z0 + z1) / 2.0
            z0, z1 = c - MIN_SPAN / 2.0, c + MIN_SPAN / 2.0
        pad = 3.0 + DOT_SEL * 1.4 * self._g()           # room for a mark standing on the very edge
        w = max(1.0, self.width() - 2 * pad - self._gutter())
        h = max(1.0, self.height() - 2 * pad)
        s = min(w / (x1 - x0), h / (z1 - z0))
        return s, x0, z1, pad + (w - (x1 - x0) * s) / 2.0, pad + (h - (z1 - z0) * s) / 2.0

    @staticmethod
    def _at(view, p) -> QPointF:
        s, x0, z1, ox, oy = view
        return QPointF(ox + (p[0] - x0) * s, oy + (z1 - p[1]) * s)      # +z is UP the map

    def mark_pos(self, m):
        """Where a mark sits in the widget, in px: its point, or its zone's middle. None before a feed."""
        view = self._view()
        if view is None:
            return None
        if m.xz is not None:
            return self._at(view, m.xz)
        if m.poly:
            n = float(len(m.poly))
            return self._at(view, (sum(p[0] for p in m.poly) / n, sum(p[1] for p in m.poly) / n))
        return None

    def mark_at(self, pos):
        """The mark under a widget point: the nearest point mark within reach, else the smallest zone
        that holds it. None over empty floor."""
        view = self._view()
        if view is None:
            return None
        best, best_d = None, (HIT * max(1.0, self._g())) ** 2
        for m in self._marks:
            if m.xz is None:
                continue
            q = self._at(view, m.xz)
            d = (q.x() - pos.x()) ** 2 + (q.y() - pos.y()) ** 2
            if d <= best_d:
                best, best_d = m, d
        if best is not None:
            return best
        hit, hit_area = None, None
        for m in self._marks:
            if not m.poly:
                continue
            poly = QPolygonF([self._at(view, p) for p in m.poly])
            if poly.containsPoint(QPointF(pos), Qt.FillRule.OddEvenFill):
                r = poly.boundingRect()
                area = r.width() * r.height()
                if hit is None or area < hit_area:
                    hit, hit_area = m, area
        return hit

    # ---------------------------------------------------------------- pointer
    def mouseMoveEvent(self, ev):                       # noqa: N802 (Qt override)
        m = self.mark_at(ev.position())
        if m is None:
            self.unsetCursor()
            QToolTip.hideText()
        else:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            QToolTip.showText(ev.globalPosition().toPoint(), mark_words(m), self)
        super().mouseMoveEvent(ev)

    def leaveEvent(self, ev):                           # noqa: N802 (Qt override)
        self.unsetCursor()
        super().leaveEvent(ev)

    def mouseReleaseEvent(self, ev):                    # noqa: N802 (Qt override)
        if ev.button() == Qt.MouseButton.LeftButton:
            m = self.mark_at(ev.position())
            if m is not None:
                self.picked.emit(m.key)
        super().mouseReleaseEvent(ev)

    # ---------------------------------------------------------------- paint
    def _glyph(self, p, m, c, r, sel):
        """One point mark. The SHAPE says the kind, so two rows of different kinds never differ by
        colour alone: disc = NPC, block = prop, box = chest, cross = marker, diamond = effect, ringed
        dot = the spawn, ring = an arrival."""
        g = self._g()
        ink = QColor(self._pal["focus" if sel else "muted"])
        line = QPen(ink, (2.0 if sel else 1.4) * g)
        line.setCapStyle(Qt.PenCapStyle.RoundCap)
        if m.kind in ("npc", "prop", "spawn"):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(ink)
        else:
            p.setPen(line)
            p.setBrush(Qt.BrushStyle.NoBrush)
        if m.kind == "npc":
            p.drawEllipse(c, r, r)
        elif m.kind in ("prop", "chest"):               # filled = a prop, open = a chest (the brush above)
            p.drawRect(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r))
        elif m.kind == "marker":
            p.drawLine(QPointF(c.x() - r, c.y()), QPointF(c.x() + r, c.y()))
            p.drawLine(QPointF(c.x(), c.y() - r), QPointF(c.x(), c.y() + r))
        elif m.kind == "sps":
            p.drawPolygon(QPolygonF([QPointF(c.x(), c.y() - r), QPointF(c.x() + r, c.y()),
                                     QPointF(c.x(), c.y() + r), QPointF(c.x() - r, c.y())]))
        elif m.kind == "spawn":
            p.drawEllipse(c, r * 0.55, r * 0.55)
            p.setPen(line)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(c, r * 1.25, r * 1.25)
        else:                                           # an arrival
            p.drawEllipse(c, r, r)
        if m.face is not None:                          # which way it looks: a short tick out of the mark
            dx, dz = fieldrefs.facing_vector(m.face)
            a, b = r * 1.35, r * 1.35 + (6.0 if sel else 4.5) * g
            p.setPen(line)
            p.drawLine(QPointF(c.x() + dx * a, c.y() - dz * a), QPointF(c.x() + dx * b, c.y() - dz * b))

    def paintEvent(self, _ev):                          # noqa: N802 (Qt override)
        view = self._view()
        if view is None:
            return
        g = self._g()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        muted, focus = QColor(self._pal["muted"]), QColor(self._pal["focus"])
        p.setPen(QPen(muted, 1.0 * g))                  # the floor's outline
        for a, b in self._edges:
            p.drawLine(self._at(view, a), self._at(view, b))
        for sel in (False, True):                       # the selection last, so it is never drawn over
            for m in self._marks:
                if (m.key in self._selected) != sel:
                    continue
                if m.poly:                              # a zone: an outline, dashed until it is selected
                    pen = QPen(focus if sel else muted, (2.0 if sel else 1.0) * g)
                    if not sel:
                        pen.setStyle(Qt.PenStyle.DashLine)
                    p.setPen(pen)
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawPolygon(QPolygonF([self._at(view, q) for q in m.poly]))
                if m.xz is not None:
                    c = self._at(view, m.xz)
                    if sel and m.kind in _SOLID:        # the room it takes up, true to scale
                        ring = COLLIDE * view[0]
                        if ring > DOT_SEL * g * 1.6:
                            p.setPen(QPen(focus, 1.0 * g, Qt.PenStyle.DotLine))
                            p.setBrush(Qt.BrushStyle.NoBrush)
                            p.drawEllipse(c, ring, ring)
                    self._glyph(p, m, c, (DOT_SEL if sel else DOT) * g, sel)
        p.setFont(self._n_font())                       # the N mark, in its own strip: which way is north
        p.setPen(QPen(muted, 1.2 * g))
        fm = p.fontMetrics()
        nx = self.width() - 2.0 - fm.horizontalAdvance("N")
        base = 2.0 + fm.ascent()
        p.drawText(QPointF(nx, base), "N")
        ax, top = nx - 6.0 * g, base - fm.ascent() * 0.85
        p.drawLine(QPointF(ax, base), QPointF(ax, top))
        p.drawLine(QPointF(ax, top), QPointF(ax - 3.0 * g, top + 4.0 * g))
        p.drawLine(QPointF(ax, top), QPointF(ax + 3.0 * g, top + 4.0 * g))
        p.end()

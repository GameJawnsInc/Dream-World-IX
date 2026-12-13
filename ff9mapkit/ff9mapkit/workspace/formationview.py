"""The formation view -- a battle seen from above, its enemies dragged into place.

The Battle tab's Formation node (and each enemy slot's node) shows the forked battle as a floor plan: the
project's own map from straight above (:func:`ff9mapkit.battle.formation.build_map`), the party's spots along
the bottom, and the four enemy slots of the tuned pattern where the build will stand them
(:func:`~ff9mapkit.battle.formation.layout`). Drag an enemy to move it -- the drop lands on a 10-unit grid,
inside the shown square -- or nudge the selected one with the arrow keys (100 units; Shift: 10). The view
only REPORTS: ``moved(slot, x, z)`` on a drop or a nudge, ``picked(slot)`` on a click; the document writes
``[[scene.enemy]] pos`` and hands the new layout back.

A plain painted QWidget, not a QGraphicsView: the square it shows is the document's (``stage_box``), mapped to
the widget's own rect on every paint, so nothing the view displays is ever fed back into what it displays.
Sizes derive from the font (the text-size dial) and the widget's own size, never a px constant.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..battle import formation as F


class FormationView(QWidget):
    """Draws a :func:`~ff9mapkit.battle.formation.layout` over a floor plan; reports drags and clicks."""

    moved = Signal(int, int, int)            # slot, x, z -- a drop (or a nudge), already snapped and clamped
    picked = Signal(int)                     # slot -- a click on an enemy
    opened = Signal(int)                     # slot -- a double-click on an enemy (open its slot)

    def __init__(self, palette, parent=None):
        super().__init__(parent)
        self.pal = palette
        self._plan = None                    # QPixmap of the floor plan, or None (drawn as a plain grid)
        self._box = F.stage_box(None)        # the stage alone, squared -- until the document hands its own
        self._slots = []                     # [formation.Slot]
        self._pictures = {}                  # geo name -> QPixmap
        self._selected = None
        self._draggable = None               # None: every ACTIVE slot; else a set of slot numbers
        self._drag = None                    # (slot, x, z) while a drag is in flight
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)          # the cursor changes over a draggable enemy
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setAccessibleName("Formation")
        self.setToolTip("Drag an enemy to move it. Arrow keys nudge the selected one (Shift for fine steps).")

    # ------------------------------------------------------------------ the document's state
    def set_plan(self, png, box):
        """The floor plan PNG (None: no art yet -- a grid) and the battle-space square it covers."""
        self._box = tuple(box)
        pix = QPixmap(png) if png else None
        self._plan = pix if pix is not None and not pix.isNull() else None
        self.update()

    def set_slots(self, slots):
        self._slots = list(slots)
        self._drag = None
        self.update()

    def set_picture(self, geo, png):
        pix = QPixmap(png) if png else QPixmap()
        if not pix.isNull():
            self._pictures[geo] = pix
            self.update()

    def set_selected(self, slot):
        self._selected = slot
        self.update()

    def set_draggable(self, slots):
        """Which slots a drag may move (None: every active one) -- an enemy slot's node moves only its own."""
        self._draggable = None if slots is None else set(slots)
        self.update()

    def box(self):
        return self._box

    # ------------------------------------------------------------------ geometry
    def sizeHint(self):                      # noqa: N802 (Qt override)
        side = self.fontMetrics().averageCharWidth() * 78
        return QSize(side, side)

    def minimumSizeHint(self):               # noqa: N802 (Qt override)
        side = self.fontMetrics().averageCharWidth() * 30
        return QSize(side, side)

    def hasHeightForWidth(self):             # noqa: N802 (Qt override)
        return True

    def heightForWidth(self, w):             # noqa: N802 (Qt override)
        return min(w, self.sizeHint().height())

    def _square(self) -> QRectF:
        side = min(self.width(), self.height())
        return QRectF((self.width() - side) / 2, (self.height() - side) / 2, side, side)

    def _to_px(self, x, z) -> QPointF:
        sq = self._square()
        u, v = F.to_unit(self._box, x, z)
        return QPointF(sq.left() + u * sq.width(), sq.top() + v * sq.height())

    def _to_world(self, pt) -> tuple:
        sq = self._square()
        return F.from_unit(self._box, (pt.x() - sq.left()) / sq.width(), (pt.y() - sq.top()) / sq.height())

    def _marker_r(self) -> float:
        # big enough to carry its slot digit at the text size (the font's height), and to grab on a big plan
        return max(self.fontMetrics().height() * 0.62, self._square().width() * 0.016)

    def _picture_side(self) -> float:
        return self._square().width() * 0.13

    def _position(self, s):
        if self._drag is not None and self._drag[0] == s.slot:
            return self._drag[1], self._drag[2]
        return s.x, s.z

    def _can_drag(self, s) -> bool:
        return s.active and (self._draggable is None or s.slot in self._draggable)

    def slot_at(self, pt):
        """The slot whose marker or picture is under ``pt`` (nearest-first), or None."""
        r, side = self._marker_r(), self._picture_side()
        for s in sorted(self._slots, key=lambda s: self._position(s)[1]):   # nearest (lowest z, drawn on top) first
            if not s.active:
                continue
            c = self._to_px(*self._position(s))
            if (pt - c).manhattanLength() <= r * 2.2:
                return s.slot
            if s.geo in self._pictures and QRectF(c.x() - side / 2, c.y() - side, side, side).contains(pt):
                return s.slot
        return None

    # ------------------------------------------------------------------ paint
    def paintEvent(self, _ev):               # noqa: N802 (Qt override)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        sq = self._square()
        p.fillRect(sq, QColor(self.pal["log_bg"]))
        if self._plan is not None:
            p.drawPixmap(sq, self._plan, QRectF(self._plan.rect()))
        else:
            self._grid(p, sq)
        self._party(p)
        order = sorted(self._slots, key=lambda s: -self._position(s)[1])        # far (high z) first
        for s in order:                      # every PICTURE first, then every marker over them: a near
            self._picture(p, s)              # enemy's picture hid the marker of one standing just behind it
        for s in order:
            self._enemy(p, s)
        p.setPen(QPen(QColor(self.pal["border"]), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(sq.adjusted(0, 0, -1, -1))
        p.end()

    def _grid(self, p, sq):
        p.setPen(QPen(QColor(self.pal["border"]), 1, Qt.PenStyle.DotLine))
        x0, x1, z0, z1 = self._box
        step = 1000
        for x in range((x0 // step) * step, x1 + 1, step):
            a, b = self._to_px(x, z0), self._to_px(x, z1)
            p.drawLine(a, b)
        for z in range((z0 // step) * step, z1 + 1, step):
            a, b = self._to_px(x0, z), self._to_px(x1, z)
            p.drawLine(a, b)

    def _label(self, p, center, text, below=True):
        """A name on the floor art: ``text`` ink on a ``surface`` plate at 230/255 -- the Map tab's scrim pair
        (mapview's nameplate: text-on-scrim reads as text-on-surface, a fenced >= 4.5 pair in every palette).
        It was white on a 150-alpha black pill: a hex no theme chose (test_workspace_style's colour fence)."""
        f = QFont(self.font())
        p.setFont(f)
        fm = self.fontMetrics()
        w, h = fm.horizontalAdvance(text) + fm.averageCharWidth(), fm.height()
        y = center.y() + self._marker_r() * 1.3 if below else center.y() - self._marker_r() * 1.3 - h
        rect = QRectF(center.x() - w / 2, y, w, h)
        plate = QColor(self.pal["surface"])
        plate.setAlpha(230)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(plate)
        p.drawRoundedRect(rect, h / 4, h / 4)
        p.setPen(QColor(self.pal["text"]))
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)

    def ring_on_art(self) -> QColor:
        """The lighter of the palette's two base colours (text on a dark theme, surface on a light one): a ring drawn
        over a black under-stroke on ARBITRARY floor art, where a light line on black is the one pairing that reads
        on any of it. Was a fixed #8fd3ff; a theme hue (success) was tried and vanished on a green floor (snapped)."""
        return max((QColor(self.pal["text"]), QColor(self.pal["surface"])), key=lambda c: c.lightness())

    def ink_on(self, fill) -> QColor:
        """The palette ink that reads best on ``fill`` (an enemy disc): the most contrasting of text, surface and
        accent_fg, measured. The digit was #ffffff, which is ~2.7:1 on dark's error red and never followed a theme;
        measured over the 8 palettes the pick is >= 3.6:1 on error (bold digits) and >= 5:1 on muted."""
        from ..editor.theme import _contrast
        return QColor(max((self.pal["text"], self.pal["surface"], self.pal["accent_fg"]),
                          key=lambda c: _contrast(c, fill)))

    def _party(self, p):
        r = self._marker_r()
        w = max(1.5, r / 4)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for x in F.party_spots():
            c = self._to_px(x, F.PARTY_Z_FRONT)
            p.setPen(QPen(QColor(0, 0, 0, 200), w + 2))
            p.drawEllipse(c, r, r)
            p.setPen(QPen(self.ring_on_art(), w))    # the palette's near-white over a black ring: reads on
            p.drawEllipse(c, r, r)                     # any floor art (a hue -- success green -- vanished on grass)
        self._label(p, self._to_px(0, F.PARTY_Z_FRONT), "Party")

    def _picture(self, p, s):
        pic = self._pictures.get(s.geo) if s.active else None
        if pic is None:
            return
        c = self._to_px(*self._position(s))
        side = self._picture_side()
        p.drawPixmap(QRectF(c.x() - side / 2, c.y() - side, side, side), pic, QRectF(pic.rect()))

    def _enemy(self, p, s):
        x, z = self._position(s)
        c = self._to_px(x, z)
        r = self._marker_r()
        if not s.active:
            p.setPen(QPen(QColor(self.pal["muted"]), 1, Qt.PenStyle.DashLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(c, r * 0.8, r * 0.8)
            return
        chosen = s.slot == self._selected
        fill = self.pal["error"] if self._can_drag(s) else self.pal["muted"]
        ink = self.ink_on(fill)
        # the ring: accent when chosen, else the digit's own ink (it contrasts with the disc it rings)
        ring = QColor(self.pal["accent"]) if chosen else ink
        p.setPen(QPen(ring, max(2.0, r / 3)))
        p.setBrush(QColor(fill))
        p.drawEllipse(c, r, r)
        digit = QFont(self.font())
        digit.setBold(True)
        p.setFont(digit)
        p.setPen(ink)
        p.drawText(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), Qt.AlignmentFlag.AlignCenter, str(s.slot))
        p.setFont(self.font())
        # a NAME only on the chosen enemy (and the live position while it is dragged): every enemy labelled
        # collided wherever two stood close -- the caption's legend names every slot instead
        if self._drag is not None and self._drag[0] == s.slot:
            self._label(p, c, f"x {x}, z {z}")
        elif chosen:
            self._label(p, c, s.name or (s.geo or f"type {s.type_no}"))

    # ------------------------------------------------------------------ input
    def mousePressEvent(self, ev):           # noqa: N802 (Qt override)
        slot = self.slot_at(ev.position())
        if slot is None:
            return super().mousePressEvent(ev)
        self.setFocus(Qt.FocusReason.MouseFocusReason)
        self._selected = slot
        self.picked.emit(slot)
        s = next(x for x in self._slots if x.slot == slot)
        if self._can_drag(s):
            self._drag = (slot, s.x, s.z)
        self.update()

    def mouseMoveEvent(self, ev):            # noqa: N802 (Qt override)
        if self._drag is not None:
            x, z = self._to_world(ev.position())
            self._drag = (self._drag[0], x, z)
            self.update()
            return
        slot = self.slot_at(ev.position())
        over = slot is not None and self._can_drag(next(s for s in self._slots if s.slot == slot))
        self.setCursor(Qt.CursorShape.OpenHandCursor if over else Qt.CursorShape.ArrowCursor)

    def mouseReleaseEvent(self, ev):         # noqa: N802 (Qt override)
        if self._drag is None:
            return super().mouseReleaseEvent(ev)
        slot, x, z = self._drag
        s = next(t for t in self._slots if t.slot == slot)
        self._drag = None
        if (x, z) != (s.x, s.z):
            self._slots = [t._replace(x=x, z=z) if t.slot == slot else t for t in self._slots]
            self.moved.emit(slot, x, z)
        self.update()

    def mouseDoubleClickEvent(self, ev):     # noqa: N802 (Qt override)
        slot = self.slot_at(ev.position())
        if slot is None:
            return super().mouseDoubleClickEvent(ev)
        self._drag = None
        self.opened.emit(slot)

    def keyPressEvent(self, ev):             # noqa: N802 (Qt override)
        steps = {Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0), Qt.Key.Key_Up: (0, 1), Qt.Key.Key_Down: (0, -1)}
        s = next((t for t in self._slots if t.slot == self._selected), None)
        if ev.key() not in steps or s is None or not self._can_drag(s):
            return super().keyPressEvent(ev)
        n = F.SNAP if ev.modifiers() & Qt.KeyboardModifier.ShiftModifier else F.SNAP * 10
        dx, dz = steps[ev.key()]
        x0, x1, z0, z1 = self._box
        x = min(max(s.x + dx * n, x0), x1)
        z = min(max(s.z + dz * n, z0), z1)
        self._slots = [t._replace(x=x, z=z) if t.slot == s.slot else t for t in self._slots]
        self.moved.emit(s.slot, x, z)
        self.update()

"""The compass beside a facing box: which way a row looks, set with a click.

UP ON THE DIAL IS UP ON SCREEN. A facing byte is a WORLD direction (0 = south, 64 = west, 128 = north,
192 = east), and "south faces the viewer" is only true while the camera is not turned. So the dial does
not draw north at the top and leave the author to turn the room in their head: it turns its N/E/S/W
letters to where those directions ARE on the picture (``editor.screenframe``, measured through the
build's own projection), and the needle then points the way the row will look on screen. Clicking the
bottom of the dial faces the viewer on every camera. With no camera to read, north is up and the dial
says so in its tooltip -- never a guess.

The number box beside it stays the value: the dial reads it and writes it, and it is the keyboard's way
in (the dial is a pointer shortcut, like the Inspector's room map).

It paints in two tokens and invents no colour: ``muted`` for the rose, ``focus`` (the 3:1 non-text rung)
for the needle -- which is also the only heavy line, so it never rests on hue alone.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..editor import screenframe
from ..editor.theme import derive
from . import style

SIZE = 84                # px at 100% -- scaled by the text-size dial, like every painted surface
DEAD = 4.0               # px from the centre inside which a click names no direction
_LETTERS = (("N", 0.0), ("E", 90.0), ("S", 180.0), ("W", 270.0))


def snap_points(up) -> list:
    """The world bearings a click snaps to: the sixteen compass points (the facings 0, 16, 32 ...,
    the round numbers an author types) and the eight SCREEN directions (up, up-right ... -- so the
    bottom of the dial is exactly "toward the viewer" on a turned camera too). ``up`` is the world
    bearing that is up on screen; on a camera that is not turned the two sets are the same points."""
    pts = {round(i * 22.5, 6) for i in range(16)}
    pts |= {round((float(up or 0.0) + i * 45.0) % 360.0, 6) for i in range(8)}
    return sorted(pts)


def nearest_point(bearing, up) -> float:
    """The snap point nearest a world bearing (see :func:`snap_points`)."""
    b = float(bearing) % 360.0
    return min(snap_points(up), key=lambda p: abs((p - b + 180.0) % 360.0 - 180.0))


class FacingDial(QWidget):
    """A compass rose with a needle. :meth:`set_face` feeds it; ``picked`` carries a facing byte the
    pointer chose."""

    picked = Signal(int)

    def __init__(self, pal, scale=100, parent=None):
        super().__init__(parent)
        self._pal = derive(dict(pal))               # `focus` is a derived token; a base palette lacks it
        self._scale = int(scale or 100)
        self._face = None
        self._frame = None
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)     # the number box beside it is the keyboard's way in
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName("Facing compass")
        self._describe()

    # ---------------------------------------------------------------- feed
    def set_face(self, face):
        """The facing byte to show, or None for "not set" (no needle)."""
        ok = isinstance(face, int) and not isinstance(face, bool) and 0 <= face <= 255
        face = face if ok else None
        if face != self._face:
            self._face = face
            self._describe()
            self.update()

    def face(self):
        return self._face

    def set_frame(self, frame):
        """The field's :class:`screenframe.ScreenFrame` (one for the whole field -- see
        ``screenframe.field_frame``), or None when its camera cannot be read here (north is then up)."""
        self._frame = frame
        self._describe()
        self.update()

    def frame(self):
        return self._frame

    def up(self) -> float:
        """The world bearing at the TOP of the dial: what is up on screen, or north (0) without a
        camera -- and for a floor seen edge-on, where nothing runs up the picture."""
        b = self._frame.up_bearing() if self._frame is not None else None
        return 0.0 if b is None else b

    def screen_up(self) -> bool:
        """Is the top of this dial "up on screen" (a camera was read), rather than plain north?"""
        return self._frame is not None and self._frame.up_bearing() is not None

    def retheme(self, pal):
        self._pal = derive(dict(pal))
        self.update()

    def set_scale(self, pct):
        self._scale = int(pct or 100)
        self.updateGeometry()
        self.update()

    def _describe(self):
        top = ("Up on this compass is up on screen; the letters show where north is."
               if self.screen_up() else "North is up.")
        self.setToolTip(f"Click or drag to turn it. {top} Hold Shift for any angle.")
        self.setAccessibleDescription(
            ("Not set. " if self._face is None else f"Facing {self._face}. ") + top)

    # ---------------------------------------------------------------- geometry
    def _side(self) -> int:
        return style.scale_px(SIZE, self._scale)

    def sizeHint(self):                                 # noqa: N802 (Qt override)
        return QSize(self._side(), self._side())

    def minimumSizeHint(self):                          # noqa: N802 (Qt override)
        return self.sizeHint()

    def _font(self) -> QFont:
        f = QFont(self.font())
        f.setPixelSize(style.type_px("type_caption", self._scale))
        return f

    def _ring(self) -> tuple:
        """``(centre, radius)`` of the ring: the widget's middle, inset by the room the letters take."""
        fm = QFontMetricsF(self._font())
        side = float(min(self.width(), self.height()))
        letter = max(fm.height(), fm.horizontalAdvance("W"))
        return QPointF(self.width() / 2.0, self.height() / 2.0), max(6.0, side / 2.0 - letter - 1.0)

    def _spot(self, bearing, r) -> QPointF:
        """Where a WORLD bearing sits on the dial, ``r`` px from the centre."""
        c, _r = self._ring()
        a = math.radians(float(bearing) - self.up())
        return QPointF(c.x() + math.sin(a) * r, c.y() - math.cos(a) * r)

    def bearing_at(self, pos):
        """The world bearing under a widget point, or None inside the dead spot at the centre."""
        c, _r = self._ring()
        dx, dy = pos.x() - c.x(), pos.y() - c.y()
        if math.hypot(dx, dy) < DEAD:
            return None
        return (math.degrees(math.atan2(dx, -dy)) + self.up()) % 360.0

    def face_at(self, pos, free=False):
        """The facing byte a click at ``pos`` means: snapped to the compass points and the screen
        directions (:func:`snap_points`), or to the nearest single step with ``free``."""
        b = self.bearing_at(pos)
        if b is None:
            return None
        return screenframe.facing_from_bearing(b if free else nearest_point(b, self.up()))

    # ---------------------------------------------------------------- pointer
    def _pick(self, ev):
        free = bool(ev.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        face = self.face_at(ev.position(), free)
        if face is not None and face != self._face:
            self.set_face(face)
            self.picked.emit(face)

    def mousePressEvent(self, ev):                      # noqa: N802 (Qt override)
        if ev.button() == Qt.MouseButton.LeftButton:
            self._pick(ev)
            ev.accept()
            return
        super().mousePressEvent(ev)

    def mouseMoveEvent(self, ev):                       # noqa: N802 (Qt override)
        if ev.buttons() & Qt.MouseButton.LeftButton:
            self._pick(ev)
            ev.accept()
            return
        super().mouseMoveEvent(ev)

    # ---------------------------------------------------------------- paint
    def paintEvent(self, _ev):                          # noqa: N802 (Qt override)
        g = self._scale / 100.0
        c, r = self._ring()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        muted, focus = QColor(self._pal["muted"]), QColor(self._pal["focus"])
        p.setPen(QPen(muted, 1.2 * g))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(c, r, r)
        for i in range(8):                              # the eight SCREEN directions: up, up-right ...
            a = math.radians(i * 45.0)
            inner = r - (5.0 if i % 2 == 0 else 3.0) * g
            p.drawLine(QPointF(c.x() + math.sin(a) * inner, c.y() - math.cos(a) * inner),
                       QPointF(c.x() + math.sin(a) * r, c.y() - math.cos(a) * r))
        font = self._font()
        fm = QFontMetricsF(font)
        out = r + 1.0 + max(fm.height(), fm.horizontalAdvance("W")) / 2.0
        for word, bearing in _LETTERS:                  # the WORLD's compass, where it is on the picture
            f = QFont(font)
            f.setBold(word == "N")                      # north reads first, by weight
            p.setFont(f)
            q = self._spot(bearing, out)
            w, h = QFontMetricsF(f).horizontalAdvance(word), fm.height()
            p.drawText(QRectF(q.x() - w / 2.0 - 1.0, q.y() - h / 2.0, w + 2.0, h),
                       int(Qt.AlignmentFlag.AlignCenter), word)
        if self._face is None:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(muted)
            p.drawEllipse(c, 1.8 * g, 1.8 * g)
            p.end()
            return
        tip = self._spot(screenframe.facing_bearing(self._face), r - 7.0 * g)
        pen = QPen(focus, 2.2 * g)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.drawLine(c, tip)
        ux, uy = tip.x() - c.x(), tip.y() - c.y()
        n = math.hypot(ux, uy) or 1.0
        ux, uy = ux / n, uy / n
        head, half = 6.0 * g, 3.6 * g                   # an arrowhead: which END is the front
        for s in (-1.0, 1.0):
            p.drawLine(tip, QPointF(tip.x() - ux * head - uy * half * s, tip.y() - uy * head + ux * half * s))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(focus)
        p.drawEllipse(c, 2.4 * g, 2.4 * g)
        p.end()

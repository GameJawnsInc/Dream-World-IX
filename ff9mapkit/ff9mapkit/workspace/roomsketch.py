"""The Inspector's room map: one field's floor and what stands on it, seen from straight above.

NORTH IS UP. This is a WORLD view (+z up, +x right) and says so with its N mark: on a camera that is
turned, "up on this map" is not "up on the art" (the cardinal law -- ``laying-out-ff9-fields``). It
answers "where is this row, next to everything else?" beside the tree; the Editor's room is where things
are moved -- and until that room's art loads (or for a field it cannot edit, or when the author picks
Map over Art) a FILL map stands in for it. On a camera turned far enough to matter it also draws WHICH
WAY IS UP ON SCREEN, under the N
mark: a small screen with an arrow. The direction is measured through the build's own projection
(``editor.screenframe``); with no camera to read, the mark is simply not drawn.

It draws straight on the Inspector pane's own ground in three tokens and invents no colour of its own:
``muted`` for everything, ``focus`` (the 3:1 non-text rung) for the selected row -- and the selection is
bigger and heavier too, so it never rests on hue alone -- and ``warn_text`` for rows standing too
close (:mod:`ff9mapkit.crowding`, the rule Check reports): each of the pair wears a ring and a line ties
the two, so the pair reads by shape as well as by colour. ``warn_text``, the 4.5:1 text rung, and not
``warn``: a thin circle is anti-aliased, and on solarized-light ``warn`` (3.14:1 as a token) measured
2.62:1 as painted pixels. The only words it paints are the N mark; anything
longer belongs in the card under it, where text wraps.

A FILL map is also EDITED (direction B rung 3): its host arms a tool with :meth:`RoomSketch.set_mode`
and the map turns gestures into WORLD positions -- the inverse of its own drawing, so no camera and no
raycast are needed, and a field whose art is not here can still be laid out. It never writes: it says
what was asked (``floor_clicked``, ``mark_moved``, ``quad_drawn``) and the host's op layer writes, as
it does for a click on the art. A point that would stand off the floor's triangles is refused here, by
shape, before it is ever sent (``refused``): the engine resets an actor that stands off the walkmesh.
"""
from __future__ import annotations

from dataclasses import replace as _replace

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget

from ..editor import fieldrefs
from ..editor.theme import derive
from . import style

HEIGHT = 150           # px at 100% -- scaled by the text-size dial, like every painted surface
MIN_HEIGHT = 84
FILL_MARKS = 1.8       # a FILL map's marks may grow to this many times the dial (see RoomSketch._g)
ASPECT = 0.72          # ...but never much taller than the pane is wide (see fit_width)
DOT = 3.0              # an unselected point's radius, before the mark scale
DOT_SEL = 4.5
HIT = 9.0              # how near the pointer must be to a point
MIN_SPAN = 800.0       # world units: one lone row is not zoomed until it fills the pane
COLLIDE = 96.0         # the player's collision reach -- the fallback when a row's own is not given
CROWD_MIN = 2.6        # a too-close row's ring is never smaller than this many dot radii, true scale or not
_SOLID = ("npc", "prop", "chest")          # the kinds whose selection draws the room it takes up
CLICK_SLOP = 4.0       # px: a press that travels further is a drag, not a click
MODES = (None, "select", "place", "regions")
NO_FLOOR = ("This field's floor is not on the map — place it on the room's art (Art), where every "
            "click finds the real walkmesh.")
OFF_FLOOR = ("That is off the floor — the engine resets an actor that stands off the walkmesh. "
             "Click inside the outline.")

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


def screen_words(frame) -> str:
    """The sentence the screen mark stands for -- its tooltip, and the card's line under the map.
    ``""`` when there is nothing to say: no camera read, or one that is not turned (north IS up)."""
    if frame is None or not frame.turned():
        return ""
    up = frame.up_word()
    if up is None:
        return ""
    more = f" (camera 1 of {frame.cameras})" if frame.cameras > 1 else ""
    return f"Up on screen is {up} on this map{more}."


def mark_words(m, frame=None, crowds=()) -> str:
    """One mark in a sentence, for its tooltip: what it is, where, which way it faces, and what it
    stands too close to (``crowds``: :class:`ff9mapkit.crowding.Crowd` pairs)."""
    head = f"{m.label} — {KIND_WORDS.get(m.kind, m.kind)}"
    if getattr(m, "stock", False):
        head += " from the donor field, run by its own script"
    if m.xz is not None:
        head += f", at {int(round(m.xz[0]))}, {int(round(m.xz[1]))}"
    if m.face is not None:
        head += f", facing {fieldrefs.facing_word(m.face)}"
        on_screen = frame.facing_word(m.face) if frame is not None else None
        if on_screen:                                   # where that is on the picture, when it is known
            head += f" ({on_screen} on screen)"
    for c, other in crowd_partners(m, crowds):
        head += f". Too close to {other.label}: {c.apart:.0f} apart, they need {c.need:.0f}"
    if getattr(m, "stock", False):
        head += ". It cannot be moved here"
    return head


def on_floor(tris, x, z) -> bool:
    """True when world ``(x, z)`` lies inside (or on an edge of) any of the floor's ``(x, z)`` triangles."""
    for (ax, az), (bx, bz), (cx, cz) in ((t[0][:2], t[1][:2], t[2][:2]) for t in tris):
        if abs((bx - ax) * (cz - az) - (cx - ax) * (bz - az)) < 1e-9:
            continue                                    # a flat triangle holds nothing (it would hold all)
        d1 = (x - bx) * (az - bz) - (ax - bx) * (z - bz)
        d2 = (x - cx) * (bz - cz) - (bx - cx) * (z - cz)
        d3 = (x - ax) * (cz - az) - (cx - ax) * (z - az)
        if not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0)):
            return True
    return False


def _same_spot(m, s) -> bool:
    return (m.key == s.key and m.xz is not None
            and abs(m.xz[0] - s.xz[0]) < 0.5 and abs(m.xz[1] - s.xz[1]) < 0.5)


def crowd_partners(m, crowds) -> list:
    """``[(crowd, the other stander)]`` for every too-close pair ``m`` is one end of -- matched by its row
    AND its spot, since the spawn and every arrival share the ``player`` row."""
    out = []
    for c in crowds or ():
        if _same_spot(m, c.a):
            out.append((c, c.b))
        elif _same_spot(m, c.b):
            out.append((c, c.a))
    return out


class RoomSketch(QWidget):
    """A small top-down drawing of one field. :meth:`set_room` feeds it; ``picked`` says which row's mark
    was clicked (its tree key). Armed by :meth:`set_mode`, a FILL map is edited too: ``floor_clicked``
    (the Place tool: a world spot on the floor), ``mark_moved`` (a point mark dragged: the Mark and its
    new world spot), ``quad_drawn`` (the Regions tool: four world corners, in click order), and
    ``refused`` (why a gesture sent nothing)."""

    picked = Signal(str)
    floor_clicked = Signal(float, float)
    mark_moved = Signal(object, float, float)
    quad_drawn = Signal(object)
    refused = Signal(str)

    def __init__(self, pal, scale=100, parent=None, *, fill=False):
        """``fill``: the map FILLS the space it is given (the Editor's room column, standing in for the
        room's art until it loads -- direction B rung 1) instead of the Inspector card's fixed strip."""
        super().__init__(parent)
        self._fill = bool(fill)
        self._pal = derive(dict(pal))               # `focus` is a derived token; a base palette lacks it
        self._scale = int(scale or 100)
        self._marks, self._floor, self._edges = [], (), []
        self._crowds, self._reaches = [], {}
        self._selected = frozenset()
        self._frame = None                              # the field's ScreenFrame, when its camera reads
        self._avail = None                              # the pane's width, once the shell says (fit_width)
        self._mode = None                               # the host's tool (set_mode); None = pick only
        self._lock = None                               # mark -> why it may not be dragged | None
        self._corners = []                              # the Regions tool's corners so far (world)
        self._hover = None                              # the pointer, in world, while corners are pending
        self._press = None                              # (px, the point mark under it | None)
        self._drag = None                               # (the Mark, its world spot now) while dragged
        self.setMouseTracking(True)                     # hover names a mark without a button held
        # the card's map is a pointer shortcut (every row is in the tree) and never takes focus; the
        # room's map takes it on a click, so Esc can drop a half-drawn zone
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus if self._fill else Qt.FocusPolicy.NoFocus)
        # never the pane's width floor -- the card law the Inspector's labels already follow
        if self._fill:
            self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        else:
            self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.setAccessibleName("Room map")
        self._apply_height()

    # ---------------------------------------------------------------- feed
    def set_room(self, marks, floor=(), selected=(), note="", screen=None, crowds=(), reaches=None):
        """``marks``: :class:`fieldrefs.Mark` rows; ``floor``: world ``(x, z)`` triangles; ``selected``:
        the tree keys to pick out; ``note``: why nothing (or something else) is picked -- read out with
        the map, and printed by the card under it, never painted here; ``screen``: the field's
        ``editor.screenframe.ScreenFrame`` (one for the whole field), or None when its camera cannot
        be read (the map then draws no screen mark, and says nothing about the screen); ``crowds``:
        the :class:`ff9mapkit.crowding.Crowd` pairs standing too close (Check's own rule), drawn in the
        warning ink; ``reaches``: ``{row key: collision reach}``, so the selection's ring is drawn at
        the row's own size (:data:`COLLIDE` where it is not given)."""
        self._marks = list(marks)
        self._floor = tuple(floor)
        self._edges = outline(self._floor)
        self._selected = frozenset(selected)
        self._frame = screen
        self._crowds = list(crowds or ())
        self._reaches = dict(reaches or {})
        picked = [m.label for m in self._marks if m.key in self._selected]
        words = f"Seen from above, north up. {len(self._marks)} placed."
        if picked:
            words += " Selected: " + ", ".join(picked[:6]) + ("…" if len(picked) > 6 else "") + "."
        if self._crowds:
            n = len(self._crowds)
            words += (f" {n} pair{'' if n == 1 else 's'} stand{'s' if n == 1 else ''} too close: "
                      + "; ".join(f"{c.a.label} and {c.b.label}" for c in self._crowds[:4])
                      + ("…" if n > 4 else "") + ".")
        if note:
            words += " " + str(note)
        if screen_words(screen):
            words += " " + screen_words(screen)
        self.setAccessibleDescription(words)
        self.update()

    # ---------------------------------------------------------------- the tool (a FILL map, edited)
    def set_mode(self, mode, lock=None):
        """Arm a tool: ``"select"`` (a click picks, a drag moves a point mark), ``"place"`` (as select,
        and a click on the bare floor asks for a placement there), ``"regions"`` (four clicks draw a
        zone), or None (a click picks; nothing moves). ``lock(mark)`` says why a point mark may NOT be
        dragged, or None when it may -- a mark the host would refuse is never offered as a handle."""
        mode = mode if mode in MODES else None
        self._lock = lock
        if mode != self._mode:                          # (the same tool again -- a re-feed -- keeps a
            self._mode = mode                           # half-drawn zone and a drag in flight)
            self.cancel()

    def mode(self):
        return self._mode

    def corners(self) -> list:
        """The Regions tool's corners so far, in world ``(x, z)``."""
        return list(self._corners)

    def cancel(self):
        """Drop a half-drawn zone and any drag in flight (Esc, a right-click, the map hidden)."""
        self._corners, self._hover = [], None
        self._press = self._drag = None
        self.update()

    def world_at(self, pos):
        """The world ``(x, z)`` under widget point ``pos`` -- the inverse of the drawing -- or None
        before a feed."""
        view = self._view()
        if view is None:
            return None
        s, x0, z1, ox, oy = view
        return (x0 + (pos.x() - ox) / s, z1 - (pos.y() - oy) / s)

    def on_floor(self, x, z) -> bool:
        return on_floor(self._floor, x, z)

    def floor(self) -> tuple:
        return self._floor

    def _why_locked(self, m):
        if m is None or m.xz is None or self._mode not in ("select", "place"):
            return ""                                   # not a handle at all
        return self._lock(m) if self._lock is not None else None

    def _spot_refusal(self, x, z):
        """Why a point may not stand at world ``(x, z)``, or None."""
        if not self._floor:
            return NO_FLOOR
        if not on_floor(self._floor, x, z):
            return OFF_FLOOR
        return None

    def crowds(self) -> list:
        return list(self._crowds)

    def screen(self):
        return self._frame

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
        if self._fill:                                  # the column's height is the map's
            self.updateGeometry()
            return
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
        if self._fill:
            return QSize(220, style.scale_px(2 * HEIGHT, self._scale))
        return QSize(220, self._height())

    def minimumSizeHint(self):                          # noqa: N802 (Qt override)
        if self._fill:
            return QSize(0, style.scale_px(MIN_HEIGHT, self._scale))
        return QSize(0, self._height())

    def _g(self) -> float:
        """The MARK scale. Marks follow the text-size dial only as far as the drawing has room: a big
        dial in a narrow pane used to grow the marks while the room stayed small, and they piled up. A
        FILL map (the Editor's room column) is a picking surface, several times the card's size, so its
        marks may grow to FILL_MARKS times the dial -- at the card's size they were specks to click on."""
        room = max(1.0, min(self.width(), self.height()) / 120.0)
        return min(self._scale / 100.0 * (FILL_MARKS if self._fill else 1.0), room)

    def _n_font(self) -> QFont:
        f = QFont(self.font())
        f.setPixelSize(style.type_px("type_caption", self._scale))
        return f

    def _gutter(self) -> float:
        """The strip on the right kept for the N mark, so it never sits on the floor -- a little
        wider when the screen mark is under it: that arrow TURNS, so it needs its whole length
        sideways, where the N mark's own arrow only ever stands upright."""
        fm = QFontMetrics(self._n_font())
        strip = fm.horizontalAdvance("N") + 14.0 * self._g()
        if screen_words(self._frame):
            strip = max(strip, fm.horizontalAdvance("N") + 8.0 * self._g() + fm.ascent() * 0.85)
        return strip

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
    def _target_at(self, pos):
        """What a click at ``pos`` lands on: any mark, except that the Place tool's click goes THROUGH a
        zone to the floor -- an NPC is placed inside an event zone all the time."""
        m = self.mark_at(pos)
        if m is not None and self._mode == "place" and m.xz is None:
            return None
        return m

    def mousePressEvent(self, ev):                      # noqa: N802 (Qt override)
        if ev.button() == Qt.MouseButton.RightButton and (self._corners or self._drag):
            self.cancel()                               # a right-click drops a half-drawn zone
            ev.accept()
            return
        if ev.button() == Qt.MouseButton.LeftButton:
            m = None if self._mode == "regions" else self.mark_at(ev.position())
            self._press = (QPointF(ev.position()), m if m is not None and m.xz is not None else None)
        super().mousePressEvent(ev)

    def mouseMoveEvent(self, ev):                       # noqa: N802 (Qt override)
        if self._press is not None and ev.buttons() & Qt.MouseButton.LeftButton:
            start, held = self._press
            if (self._drag is None and held is not None
                    and (ev.position() - start).manhattanLength() > CLICK_SLOP
                    and self._why_locked(held) is None):
                self._drag = (held, held.xz)
            if self._drag is not None:
                w = self.world_at(ev.position())
                if w is not None:
                    self._drag = (self._drag[0], w)
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
                QToolTip.hideText()
                self.update()
                super().mouseMoveEvent(ev)
                return
        if self._mode == "regions" and self._corners:
            self._hover = self.world_at(ev.position())
            self.update()
        m = self.mark_at(ev.position())
        if self._mode in ("place", "regions") and (m is None or self._mode == "regions"
                                                   or m.xz is None):
            self.setCursor(Qt.CursorShape.CrossCursor)  # a click here ADDS (a spot, a corner)
        elif m is None:
            self.unsetCursor()
        elif self._why_locked(m) is None:
            self.setCursor(Qt.CursorShape.OpenHandCursor)   # it can be dragged
        else:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        if m is None:
            box = self.screen_mark_rect()
            if box is not None and box.contains(ev.position()):
                QToolTip.showText(ev.globalPosition().toPoint(), screen_words(self._frame), self)
            else:
                QToolTip.hideText()
        else:
            QToolTip.showText(ev.globalPosition().toPoint(), mark_words(m, self._frame, self._crowds), self)
        super().mouseMoveEvent(ev)

    def leaveEvent(self, ev):                           # noqa: N802 (Qt override)
        self.unsetCursor()
        if self._hover is not None:
            self._hover = None
            self.update()
        super().leaveEvent(ev)

    def hideEvent(self, ev):                            # noqa: N802 (Qt override)
        self.cancel()                                   # nothing half-done waits on a map nobody sees
        super().hideEvent(ev)

    def keyPressEvent(self, ev):                        # noqa: N802 (Qt override)
        if ev.key() == Qt.Key.Key_Escape and (self._corners or self._drag):
            self.cancel()
            ev.accept()
            return
        super().keyPressEvent(ev)

    def mouseReleaseEvent(self, ev):                    # noqa: N802 (Qt override)
        if ev.button() == Qt.MouseButton.LeftButton:
            press, self._press = self._press, None
            drag, self._drag = self._drag, None
            if drag is not None:                        # a mark was dragged: where it was let go
                m, (x, z) = drag
                self.unsetCursor()
                self.update()                           # (until the host's re-feed, it springs back)
                why = self._spot_refusal(x, z)
                if why is not None:
                    self.refused.emit(why)
                else:
                    self.mark_moved.emit(m, float(x), float(z))
            elif press is None or (ev.position() - press[0]).manhattanLength() <= CLICK_SLOP:
                self._click(ev.position())
            elif press[1] is not None:                  # a drag of a mark that may not move
                why = self._why_locked(press[1])
                if why:
                    self.refused.emit(why)
        super().mouseReleaseEvent(ev)

    def _click(self, pos):
        if self._mode == "regions":                     # four corners build one zone, in click order
            w = self.world_at(pos)
            if w is None:
                return
            self._corners.append((round(w[0], 1), round(w[1], 1)))
            if len(self._corners) >= 4:
                quad, self._corners, self._hover = list(self._corners), [], None
                self.update()
                self.quad_drawn.emit(quad)
            else:
                self.update()
            return
        m = self._target_at(pos)
        if m is not None:
            self.picked.emit(m.key)
            return
        if self._mode == "place":
            w = self.world_at(pos)
            if w is None:
                return
            why = self._spot_refusal(*w)
            if why is not None:
                self.refused.emit(why)
            else:
                self.floor_clicked.emit(float(w[0]), float(w[1]))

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
        self._paint_crowds(p, view)                     # under the marks, so every mark stays on top
        shown, held = self._shown()
        for sel in (False, True):                       # the selection last, so it is never drawn over
            for m in shown:                             # (a mark being dragged is drawn as picked up)
                if (m.key in self._selected or m is held) != sel:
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
                    if sel and m.kind in _SOLID and not crowd_partners(m, self._crowds):
                        ring = self._reaches.get(m.key, COLLIDE) * view[0]   # the room it takes up, true
                        if ring > DOT_SEL * g * 1.6:                         # to scale (a crowded row's
                                                                             # warning ring says it already)
                            p.setPen(QPen(focus, 1.0 * g, Qt.PenStyle.DotLine))
                            p.setBrush(Qt.BrushStyle.NoBrush)
                            p.drawEllipse(c, ring, ring)
                    self._glyph(p, m, c, (DOT_SEL if sel else DOT) * g, sel)
        if self._fill:
            self._paint_names(p, view)
        self._paint_corners(p, view)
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
        self._paint_screen_mark(p)
        p.end()

    def _shown(self):
        """``(marks as painted, the one being dragged | None)``: a dragged mark is drawn where the
        pointer holds it, until the host writes the drop and re-feeds."""
        if self._drag is None:
            return self._marks, None
        m, at = self._drag
        held = _replace(m, xz=at)
        return [held if x == m else x for x in self._marks], held

    def dragging(self):
        """``(the Mark, its world spot now)`` while one is dragged, else None."""
        return self._drag

    def _paint_corners(self, p, view):
        """A half-drawn zone: its corners so far, joined, and a dashed line on to the pointer -- in the
        focus ink, the selection's, since it is what the next click acts on."""
        if not self._corners:
            return
        g = self._g()
        ink = QColor(self._pal["focus"])
        pts = [self._at(view, c) for c in self._corners]
        pen = QPen(ink, 2.0 * g)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for a, b in zip(pts, pts[1:]):
            p.drawLine(a, b)
        if self._hover is not None:
            p.setPen(QPen(ink, 1.2 * g, Qt.PenStyle.DashLine))
            p.drawLine(pts[-1], self._at(view, self._hover))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(ink)
        for c in pts:
            p.drawEllipse(c, DOT * g, DOT * g)

    def _paint_names(self, p, view):
        """A FILL map names what it draws: it is clicked to pick a row, and a field of unnamed dots made
        the author hover each one. (The card's map paints only the N mark -- the card under it names
        things, where text wraps.) Each point mark's name sits to its right, a zone's in its middle; the
        selected row's in the text ink, the rest muted -- both text tokens, fenced on this ground."""
        g = self._g()
        f = QFont(self.font())
        f.setPixelSize(style.type_px("type_caption", self._scale))
        p.setFont(f)
        fm = p.fontMetrics()
        shown, held = self._shown()
        for m in shown:
            if not m.label:
                continue
            sel = m.key in self._selected or m is held
            p.setPen(QColor(self._pal["text" if sel else "muted"]))
            if m.xz is not None:
                c = self._at(view, m.xz)
                r = (DOT_SEL if sel else DOT) * g
                p.drawText(QPointF(c.x() + r * 1.6 + 3.0, c.y() + fm.ascent() * 0.4), m.label)
            elif m.poly:
                n = float(len(m.poly))
                c = self._at(view, (sum(q[0] for q in m.poly) / n, sum(q[1] for q in m.poly) / n))
                p.drawText(QPointF(c.x() - fm.horizontalAdvance(m.label) / 2.0, c.y() + fm.ascent() * 0.4),
                           m.label)

    def crowd_rings(self) -> list:
        """``[(centre px, radius px)]`` the warning rings take, one per too-close row (a row in two pairs is
        ringed once), in paint order. A row's ring is its own reach to scale, but never smaller than
        :data:`CROWD_MIN` dot radii: at a whole room's scale a reach of 56 is a few pixels, under the mark."""
        view = self._view()
        if view is None or not self._crowds:
            return []
        least = DOT * CROWD_MIN * self._g()
        out, seen = [], set()
        for c in self._crowds:
            for s in (c.a, c.b):
                k = (round(s.xz[0], 1), round(s.xz[1], 1))
                if k in seen:
                    continue
                seen.add(k)
                out.append((self._at(view, s.xz), max(s.reach * view[0], least)))
        return out

    def _paint_crowds(self, p, view):
        """Rows standing too close: a ring on each and a line tying the pair -- in ``warn_text``, and by shape."""
        if not self._crowds:
            return
        pen = QPen(QColor(self._pal["warn_text"]), 1.6 * self._g())
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for c in self._crowds:
            p.drawLine(self._at(view, c.a.xz), self._at(view, c.b.xz))
        for centre, r in self.crowd_rings():
            p.drawEllipse(centre, r, r)

    # ---------------------------------------------------------------- which way is up on screen
    def _screen_mark(self):
        """``(arrow centre, arrow half-length, unit map vector, screen glyph rect)`` for the mark under
        the N mark, or None when there is none to draw. It keeps the N row's shape -- an arrow, then
        what it is the arrow OF -- so the two read as a pair: north is up the map, the screen's up is
        this way."""
        if not screen_words(self._frame):
            return None
        up = self._frame.up_world()
        if up is None:
            return None
        g = self._g()
        fm = QFontMetrics(self._n_font())
        adv = float(fm.horizontalAdvance("N"))
        nx = self.width() - 2.0 - adv
        half = fm.ascent() * 0.85 / 2.0
        cy = 2.0 + fm.ascent() + 6.0 * g + half         # one row below the N mark
        glyph = QRectF(nx, cy - adv * 0.36, adv, adv * 0.72)       # a screen: wider than it is tall
        # the arrow turns, so it is kept its own half-length clear of the glyph: pointing away from
        # the screen its tail would otherwise run into it
        return QPointF(nx - 4.0 * g - half, cy), half, (up[0], -up[1]), glyph      # +z is UP the map

    def screen_mark_rect(self):
        """The widget rect the screen mark occupies (its tooltip's hot spot), or None."""
        mk = self._screen_mark()
        if mk is None:
            return None
        c, half, _v, glyph = mk
        return QRectF(c.x() - half - 2.0, c.y() - half - 2.0, glyph.right() - c.x() + half + 4.0,
                      2.0 * half + 4.0)

    def _paint_screen_mark(self, p):
        mk = self._screen_mark()
        if mk is None:
            return
        g = self._g()
        c, half, (vx, vy), glyph = mk
        p.setPen(QPen(QColor(self._pal["muted"]), 1.2 * g))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(glyph, 1.5 * g, 1.5 * g)
        tail = QPointF(c.x() - vx * half, c.y() - vy * half)
        tip = QPointF(c.x() + vx * half, c.y() + vy * half)
        p.drawLine(tail, tip)
        head, wing = 4.0 * g, 3.0 * g
        for s in (-1.0, 1.0):
            p.drawLine(tip, QPointF(tip.x() - vx * head - vy * wing * s, tip.y() - vy * head + vx * wing * s))

"""A QGraphicsView campaign MAP for the Workspace -- the visual twin of the project tree.

The placement is the SAME tk-free core the tkinter Campaign Editor used: ``editor.graphview.compute_layout``
lays a :class:`..campaign.CampaignGraph` out top-down in BFS levels (entry at the top, unreachable members
below) and returns absolute node/edge/seam coordinates. This module RENDERS that ``GraphLayout`` into a Qt
scene and turns a double-click into an open-member call. The rendering has grown well past the tk twin --
POSTER cards (full-bleed art + a nameplate scrim + labeled status pills), gateway ribbons (curved, two-way
pairs merged into one both-ends line, per-side distributed anchors), the per-node SEAM CHIP (a fork of a
real zone can carry twenty scripted exits per field; one "⇢ N" pill with a hover list replaces what used
to be twenty dotted label rows), a quiet dot grid, auto-fit on open, Ctrl+scroll zoom, and CALIBRE-scaled
text -- but the LAYOUT stays the shared pure core, so node placement remains unit-testable headless and
identical to what the layout tests pin.
"""

from __future__ import annotations

import math
import os

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetrics, QLinearGradient, QPainter,
                           QPainterPath, QPen, QPixmap, QPolygonF)
from PySide6.QtWidgets import QGraphicsScene, QGraphicsView, QLabel

from ..editor.graphview import compute_layout
from . import icons

_POSTER_W = 196                                 # poster card size at 100% text scale (art fills the card)
_POSTER_H = 126
_CARD_R = 10                                    # card corner rounding
_GRID = 26                                      # dot-grid pitch (px, scene units)
_ZOOM_MIN, _ZOOM_MAX = 0.15, 2.5                # Ctrl+scroll clamp (fit on a huge campaign goes low)


class _DotGridScene(QGraphicsScene):
    """The scene owns its ground: the surface fill + a whisper-quiet dot grid -- the cartography feel
    under the nodes. On the SCENE (not the view) so any renderer sees it (the view, scene.render()
    grabs, a future print/export). Decorative, sub-informational by design: border-on-surface is
    already a low pair and the alpha takes it well below any floor that applies to MEANING (it encodes
    none). Reads the palette through its view so a retheme needs no re-wiring."""

    def __init__(self, view):
        super().__init__(view)
        self._view = view

    def drawBackground(self, painter, rect):       # noqa: N802 (Qt override)
        painter.save()                             # pen/brush changes must not leak into item painting
        painter.fillRect(rect, QColor(self._view.pal["surface"]))
        dot = QColor(self._view.pal["border"])
        dot.setAlpha(110)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(dot)
        x = math.floor(rect.left() / _GRID) * _GRID
        while x <= rect.right():
            y = math.floor(rect.top() / _GRID) * _GRID
            while y <= rect.bottom():
                painter.drawRect(QRectF(x, y, 2.0, 2.0))
                y += _GRID
            x += _GRID
        painter.restore()


class CampaignMap(QGraphicsView):
    """A scrollable, pannable, Ctrl+scroll-zoomable node-link map of a campaign. ``on_open(name)`` fires
    on double-clicking a node, ``on_menu(name, global_pos)`` on right-clicking one; the open member wears the accent
    ring. Call :meth:`render` with a
    CampaignGraph. A new campaign auto-FITS the viewport (you see the whole shape first, then zoom in);
    Ctrl+0 refits, Ctrl+1 is 1:1.

    ``thumbs`` (optional) is ``thumbs(name) -> png path | None`` -- when ANY member has a ready background
    thumbnail, nodes become full-bleed POSTER cards of the actual room (the layout falls back to the
    classic compact boxes while nothing is cached, so a game-less machine still gets an honest map).
    ``scale`` is the CALIBRE text dial (an int percent) -- the map is custom-painted, so no QSS role can
    reach its text; the shell hands the dial in here the same way it does for the painted Home hero."""

    def __init__(self, palette, *, on_open=None, on_menu=None, thumbs=None, scale=100):
        super().__init__()
        # A RAW palette, deliberately. This module reads only raw tokens (see `_draw_empty`), so a derive()
        # here would have zero consumers -- the `info` mistake, which this file's sibling comments spend
        # real words warning about. And raw + DIRECT INDEXING is the property worth having: a derived key
        # read from here now raises LOUDLY, instead of a `.get` quietly serving a fallback forever.
        self.pal = palette
        self.on_open = on_open
        self.on_menu = on_menu
        self.thumbs = thumbs
        self._graph = None
        self._layout = None
        self._current = None
        self._hover = None                         # the card under the cursor (its ring brightens)
        self._rings = {}                           # name -> (ring item, rest pen); rebuilt per draw
        self._cards = {}                           # name -> the items a highlight restyles; rebuilt per draw
        self._covers = {}                          # (png, stamp, w, h, dpr) -> cover crop, this draw's set
        self._covers_prev = {}                     # ...and the last draw's, read once while a draw runs
        self._dirty = False                        # a draw is owed: it was asked for while the map was hidden
        self._use_thumbs = False
        self._scale = scale if scale in range(50, 301) else 100
        self._zoom = 1.0
        self._fit_pending = False                  # a NEW campaign fits once the viewport can be trusted
        self._fit_zoom = None                      # the zoom the last fit chose: while the view still sits
        #                                            at it, a resize re-fits (the backdrop's grammar, T24)
        self._scene = _DotGridScene(self)
        self.setScene(self._scene)
        self.setRenderHints(QPainter.RenderHint.Antialiasing
                            | QPainter.RenderHint.SmoothPixmapTransform)   # poster art at fit zooms
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)        # click-drag to pan
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)   # zoom at the cursor
        self.setBackgroundBrush(QColor(palette["surface"]))
        # The interaction hint is SCREEN-fixed (a viewport child), not scene content: the auto-fit can
        # sit at 0.2x, and a hint that teaches zooming must not itself need zooming to read.
        self._hint = QLabel("Ctrl+scroll zooms · Ctrl+0 fits", self.viewport())
        self._hint.setObjectName("mapHint")        # the sheet below MUST be selector-scoped (the census)
        self._hint.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._style_hint()
        self._hint.hide()                                              # shown once a campaign renders
        # An author's PAN leaves the fit as surely as a zoom does: a fit clamped at _ZOOM_MIN (a long chain)
        # still scrolls, and a resize that re-fitted would throw the place they scrolled to away. The bars'
        # actionTriggered is user input only (wheel, keys, the bar itself); a hand-drag is caught in
        # mouseMoveEvent.
        for bar in (self.horizontalScrollBar(), self.verticalScrollBar()):
            bar.actionTriggered.connect(self._author_scrolled)
        self._draw_empty()                                             # teaching empty-state until a campaign opens

    def _style_hint(self):
        """The overlay hint chip: palette-inked by hand (this widget lives outside the QSS tree's roles)
        and CALIBRE-sized like every other map text."""
        self._hint.setFont(self._font(8))
        surf = QColor(self.pal["surface"])
        # Selector-scoped, NEVER a bare property sheet: a bare sheet (no '{') out-ranks the app QSS and
        # on any widget kills its own state rules -- the round-9 census fences exactly this, and caught
        # this label's first cut shipping the trap.
        self._hint.setStyleSheet(
            "QLabel#mapHint {"
            f"color: {self.pal['muted']};"
            f"background: rgba({surf.red()},{surf.green()},{surf.blue()},0.86);"
            "border-radius: 9px; padding: 2px 9px; }")
        self._place_hint()

    def _place_hint(self):
        self._hint.adjustSize()                    # re-measure HERE: the stylesheet's padding/font land
        vp = self.viewport()                       # on polish, after construction-time adjustSize lied
        self._hint.move(vp.width() - self._hint.width() - 10,
                        vp.height() - self._hint.height() - 8)

    # -- text (CALIBRE) --
    def _font(self, pt, bold=False):
        """A scene font at the dial's size -- the ONLY place map text sizes come from."""
        weight = QFont.Weight.Bold if bold else QFont.Weight.Normal
        return QFont("Segoe UI", max(1, round(pt * self._scale / 100)), weight)

    def set_scale(self, pct):
        """The CALIBRE dial moved: re-derive every font + the card geometry and redraw."""
        pct = pct if pct in range(50, 301) else 100
        if pct == self._scale:
            return
        self._scale = pct
        self._style_hint()
        if self._graph is not None:
            self.render(self._graph, self._current)
        else:
            self._draw_empty()

    # -- public --
    def render(self, graph, current=None):
        if graph is not self._graph:               # a NEW campaign: reset + schedule the auto-fit; a
            self.resetTransform()                  # rerender (same graph object -- thumb arrivals,
            self._zoom = 1.0                       # highlight, retheme) must NOT yank the user's view
            self._fit_pending = True
        self._graph = graph
        self._current = current
        k = self._scale / 100
        fm_t = QFontMetrics(self._font(10, bold=True))
        fm_s = QFontMetrics(self._font(8))
        prev_mode = self._use_thumbs
        self._use_thumbs = bool(self.thumbs) and any(self.thumbs(n.name) for n in graph.nodes)
        if prev_mode != self._use_thumbs:          # compact -> poster (warm thumbs landing) rescales the
            self._fit_pending = True               # whole scene: the old fit is for the wrong map
        if self._use_thumbs:                       # any art ready -> full-bleed poster cards
            self._layout = compute_layout(graph, node_w=round(_POSTER_W * k),
                                          node_h=round(_POSTER_H * k))
        else:                                      # the classic compact boxes, dial-sized
            self._layout = compute_layout(graph, node_w=round(160 * k),
                                          node_h=8 + fm_t.height() + 2 + fm_s.height() + 9)
        self._draw()

    def rerender(self, graph=None):
        """Redraw from the stored graph (e.g. when a background thumbnail lands), or from ``graph`` when the rooms'
        doors changed. A no-op when empty."""
        if self._graph is not None:
            self.render(graph or self._graph, self._current)

    def highlight(self, name):
        """Move the open-member accent to ``name``. Every tree selection lands here, so it RESTYLES the two
        cards that change (the old and the new open member: ring, and on a compact card its fill and ink)
        instead of redrawing the map -- a full draw re-reads and re-scales every poster. A map with a draw
        owed (hidden) just records the name: that draw reads it."""
        if self._layout is None:
            return
        prev, self._current = self._current, name
        if prev == name or self._dirty:
            return
        for nm in (prev, name):
            if nm is not None:
                self._restyle(nm)

    def clear(self):
        self._graph = None
        self._layout = None
        self._current = None
        self.resetTransform()
        self._zoom = 1.0
        self._fit_pending = False
        self._fit_zoom = None
        self._dirty = False                        # nothing is owed: the empty state is drawn right here
        self._covers = {}
        self._covers_prev = {}
        self._draw_empty()                         # a teaching empty-state, not a black void

    def retheme(self, palette):
        """Re-tint on a LIVE theme switch: the map is custom-painted (QSS can't reach a QGraphicsScene), so
        the shell must hand it the new palette and redraw -- the stored graph if a campaign is open, else the
        empty-state. Without this, nodes / legend / the empty message keep the old theme's colours."""
        self.pal = palette
        self.setBackgroundBrush(QColor(palette["surface"]))
        self._style_hint()
        if self._graph is not None:
            self.rerender()
        else:
            self._draw_empty()

    def _at_fit(self):
        """The view still sits at the fit it last chose (the author has neither zoomed nor panned), so the fit
        follows the viewport: a resize re-fits. Not while a first fit is pending (the paint runs that one)."""
        return (self._layout is not None and self._fit_zoom is not None and self._zoom == self._fit_zoom
                and not self._fit_pending)

    def resizeEvent(self, ev):                     # noqa: N802 (Qt override) -- re-center the empty message
        super().resizeEvent(ev)
        if self._at_fit() and not self._dirty:     # (an owed draw re-fits once it is paid: showEvent)
            self._fit()                            # still at the fit: follow the layout (the backdrop's T24)
        self._place_hint()
        if self._layout is None:
            self._draw_empty()

    def scrollContentsBy(self, dx, dy):            # noqa: N802 (Qt override)
        """The hint chip is a viewport child and QWidget::scroll moves it with the map: re-pin it after
        every scroll (the backdrop's V2 fix)."""
        super().scrollContentsBy(dx, dy)
        self._place_hint()

    def showEvent(self, ev):                       # noqa: N802 (Qt override)
        """Pay a draw owed while the map sat behind another tab -- and then the fit. Qt delivers the resize
        a hidden tab missed BEFORE this, and resizeEvent cannot re-fit a scene that is still the old draw's
        (the owed draw may re-lay it: a dial change); so a map that was at its fit re-fits here, once the
        scene is current, or it came back at the old window's fit while believing it sat at its own."""
        super().showEvent(ev)
        if self._dirty:                            # a draw asked for while hidden lands now, once
            self._draw()
            if self._at_fit():
                self._fit()

    def event(self, ev):                           # noqa: N802 (Qt override)
        if icons.is_dpr_change(ev):                # never the type by name: Qt 6.5 has none (icons.DPR_CHANGE)
            self._draw()                           # posters + the empty-state glyph re-render at the new
        return super().event(ev)                   # ratio (both caches key on it)

    def _hidden_in_window(self):
        """True when the map sits behind another tab of a window on screen: a draw then is work nobody sees
        (it runs on show instead). A map that is its own never-shown window draws at once, as before -- its
        scene is what a grab or a test reads."""
        win = self.window()
        return win is not self and win.isVisible() and not self.isVisible()

    # -- fit --
    def _fit(self):
        """Zoom so the whole campaign fits the viewport (never above 1:1) -- the open-a-campaign view:
        the SHAPE first, Ctrl+scroll for the detail.

        Measured from ``maximumViewportSize()`` -- the viewport as if no scrollbar had range -- never from
        the live viewport, which the scrollbars of a zoomed view have shrunk: a view input computed from a
        view output (the backdrop's V4). The fit is a STATE the view stays in (``_fit_zoom``) until the
        author zooms or pans, so a resize re-fits instead of leaving a stale shape."""
        if self._layout is None:
            return
        r = self._scene.sceneRect()
        m = self.maximumViewportSize()
        vw, vh = max(1, m.width()), max(1, m.height())
        z = min(1.0, vw / max(1.0, r.width()), vh / max(1.0, r.height()))
        z = max(_ZOOM_MIN, z)
        self.resetTransform()
        self.scale(z, z)
        self._zoom = z
        self._fit_zoom = z
        self.centerOn(r.center().x(), r.top() + vh / (2 * z))   # top of the flow, horizontally centred

    def _author_scrolled(self, _action=None):
        """A scrollbar action (wheel, keys, the bar) that MOVES the view: the author is placing it
        themselves, so a resize no longer re-fits it. Qt emits actionTriggered after the slider's new
        position is set (bounded to its range) and before the value follows it, so a bar whose position
        differs from its value is about to move. An action that moves nothing -- a wheel up at the top, a
        vertical wheel on a map that only scrolls sideways -- keeps the fit, as the hand-drag path does."""
        if any(b.sliderPosition() != b.value() for b in (self.horizontalScrollBar(), self.verticalScrollBar())):
            self._fit_zoom = None

    def paintEvent(self, ev):                      # noqa: N802 (Qt override)
        if self._fit_pending:                      # deferred to the first REAL paint: at render() time the
            self._fit_pending = False              # tab may be hidden and the viewport size a stale guess
            self._fit()
        super().paintEvent(ev)

    # -- drawing --
    def _draw_empty(self):
        """A centered teaching empty-state (no campaign open) -- the visual twin of the tree's empty state,
        so the Map tab never shows a bare canvas."""
        sc, pal = self._scene, self.pal
        sc.clear()
        self._rings = {}                           # the cleared cards are dead pointers: a hover or a
        self._cards = {}                           # restyle must never reach one
        self._hover = None
        self._hint.hide()                          # the empty state carries its own teaching prose
        vw = max(self.viewport().width(), 480)
        vh = max(self.viewport().height(), 320)
        sc.setSceneRect(0, 0, vw, vh)
        cx, cy = vw / 2, vh / 2
        # `muted`, NOT `text_subtle`, AND THE PREVIOUS ROUND ALREADY DECIDED THIS. KEYLINE moved the
        # TREE's icons OFF text_subtle ONTO muted and wrote the reason into its fence: text_subtle "is
        # fenced for TEXT against the elevation ramp and was never fenced as ink for a DRAWING: 3.06
        # (light) / 3.12 (solarized-light) -- a hair over the 3.0 non-text floor... muted is the same
        # tier's honest value." This glyph is the same icons.pixmap() family on the same $surface ground.
        #
        # This line read `pal.get("text_subtle", pal["muted"])`, which fell back 100% of the time in every
        # palette -- so it SAID text_subtle and DREW muted. Round 6 "fixed" the lie by making text_subtle
        # real, which dropped this glyph 5.08-6.99 -> 3.06-4.14: a 40% contrast cut onto the exact tier,
        # at the exact numbers, the round before had just moved the tree AWAY from. The `.get` was a lie
        # that told the truth; only the lie needed removing.
        subtle = pal["muted"]

        def _centered(text, font, color, dy):
            it = sc.addSimpleText(text, font)
            it.setBrush(QBrush(QColor(color)))
            br = it.boundingRect()
            it.setPos(cx - br.width() / 2, cy + dy)
            return it

        k = self._scale / 100                            # the ◇ glyph -> the campaign (layers) SVG icon
        _pm = icons.pixmap("campaign", subtle, round(46 * k), widget=self)   # at THIS view's screen ratio
        _pit = sc.addPixmap(_pm)
        _pit.setPos(cx - (_pm.width() / _pm.devicePixelRatio()) / 2, cy - round(82 * k))
        _centered("No campaign open", self._font(13, bold=True), pal["text"], -24 * k)
        _centered("This map draws a campaign's fields and the gateways between them.",
                  self._font(9), pal["muted"], 6 * k)
        _centered("Open or create one from the Campaign menu on the toolbar, or from Home.",
                  self._font(9), pal["muted"], 24 * k)

    def _draw(self):
        sc, pal, lay = self._scene, self.pal, self._layout
        if lay is None:
            self._dirty = False
            self._draw_empty()
            return
        if self._hidden_in_window():                           # behind another tab: owe the draw, pay on show
            self._dirty = True
            return
        self._dirty = False
        self._covers_prev, self._covers = self._covers, {}     # keep only what THIS draw shows
        try:
            self._draw_campaign(sc, pal, lay)
        finally:
            self._covers_prev = {}

    def _draw_campaign(self, sc, pal, lay):
        sc.clear()
        self._rings = {}                                       # the cleared items are dead pointers
        self._cards = {}
        self._hover = None
        self._hint.show()                                      # a campaign is on screen -> teach the canvas
        self._place_hint()
        band = QFontMetrics(self._font(8)).height() + 22       # the legend strip above the map
        legend_w = self._draw_legend(-band)                    # may run wider than a small campaign
        sc.setSceneRect(-16, -band - 8, max(lay.width, 560, legend_w + 10) + 32, lay.height + band + 28)
        self._draw_edges(lay)                                  # ribbons under the cards
        seams = {}                                             # one CHIP per node, not one label per seam:
        for s in lay.seams:                                    # a real-zone fork carries up to ~20 scripted
            seams.setdefault(s.frm, []).append(s.label)        # exits per field -- as labels they were the
        for n in lay.nodes:                                    # map's loudest clutter (user-reported)
            self._node(n, seams.get(n.name, ()))
        orphans = [n for n in lay.nodes if not n.reachable]
        if orphans:                                            # NAME the band, don't make red do the talking
            top = min(n.y for n in orphans)
            t = sc.addSimpleText("· not reachable from the entry ·", self._font(8))
            t.setBrush(QBrush(QColor(pal["muted"])))
            t.setPos((min(n.x for n in orphans)
                      + max(n.x + n.w for n in orphans)) / 2 - t.boundingRect().width() / 2,
                     top - t.boundingRect().height() - 6)

    def _draw_legend(self, y):
        """A swatch legend along the top band so the pill/edge encoding is self-explanatory -- grouped
        on ONE quiet plate (the pill language the cards speak), not loose prose floating on the grid."""
        sc, pal = self._scene, self.pal
        font = self._font(8)
        fm = QFontMetrics(font)
        dot = 9
        dy = (fm.height() - dot) / 2
        x = 6
        items = []
        for col, label in ((pal["success"], "entry"), (pal["warn"], "needs export"),
                           (pal["error"], "unreachable"), (pal["accent"], "open")):
            items.append(sc.addEllipse(x, y + dy, dot, dot, QPen(QColor(col), 1), QBrush(QColor(col))))
            t = sc.addSimpleText(label, font)
            t.setBrush(QBrush(QColor(pal["muted"])))
            t.setPos(x + dot + 5, y)
            items.append(t)
            x += dot + 5 + t.boundingRect().width() + 16
        for label in ("→ gateway", "↔ both ways", "– – gated", "⇢ leads elsewhere"):
            t = sc.addSimpleText(label, font)
            t.setBrush(QBrush(QColor(pal["muted"])))
            t.setPos(x, y)
            items.append(t)
            x += t.boundingRect().width() + 16
        plate = QColor(pal["surface_btn"])
        plate.setAlpha(200)                        # the pill language the cards speak, one size up
        h = fm.height() + 10
        rr = QPainterPath()
        rr.addRoundedRect(QRectF(-4, y - 5, x - 2, h), h / 2, h / 2)
        sc.addPath(rr, QPen(Qt.PenStyle.NoPen), QBrush(plate)).setZValue(-0.1)
        for it in items:
            it.setZValue(0.1)                      # swatches + prose ride ABOVE the plate
        return x

    # -- edges --
    def _draw_edges(self, lay):
        """Gateway ribbons. Two passes:

        1. MERGE + CLASSIFY. Two-way pairs (A->B plus B->A, the overwhelmingly common case -- rooms
           connect both directions) merge into ONE ribbon with an arrowhead at each end; the old view
           drew both lines on top of each other and the four overlapping heads were the map's dominant
           noise. Each ribbon then knows which SIDE of each node it touches (bottom->top for the BFS
           flow, side-to-side within a row).
        2. DISTRIBUTE. All ribbons touching one node side get evenly spaced anchor points, ordered by
           where their other end lies -- without this every ribbon clamps to the same corner and busy
           nodes grow a braid of crossing curves at the border."""
        by = lay.by_name
        pairs = {}
        for e in lay.edges:
            key = (e.frm, e.to) if e.frm <= e.to else (e.to, e.frm)
            pairs.setdefault(key, []).append(e)
        ribbons = []
        for es in pairs.values():
            two_way = (len(es) == 2 and es[0].frm == es[1].to and es[0].to == es[1].frm
                       and es[0].gated == es[1].gated)
            if two_way:
                a, b = by[es[0].frm], by[es[0].to]
                if a.y > b.y:                      # normalize top-down; arrows land on both ends anyway
                    a, b = b, a
                ribbons.append({"a": a, "b": b, "gated": es[0].gated, "both": True})
            else:
                ribbons.extend({"a": by[e.frm], "b": by[e.to], "gated": e.gated, "both": False}
                               for e in es)
        slots = {}                                 # (node name, side) -> [(other-end key, ribbon, end)]
        for r in ribbons:
            a, b = r["a"], r["b"]
            if b.y >= a.y + a.h - 1:               # downward (the BFS-normal case)
                r["kind"] = "v"
                sides = (("bottom", a, "s", b.cx), ("top", b, "e", a.cx))
            elif a.y >= b.y + b.h - 1:             # upward (a lone back-edge)
                r["kind"] = "v"
                sides = (("top", a, "s", b.cx), ("bottom", b, "e", a.cx))
            elif a.cx <= b.cx:                     # same row: side to side
                r["kind"] = "h"
                sides = (("right", a, "s", b.cy), ("left", b, "e", a.cy))
            else:
                r["kind"] = "h"
                sides = (("left", a, "s", b.cy), ("right", b, "e", a.cy))
            for side, node, end, sortkey in sides:
                slots.setdefault((node.name, side), []).append((sortkey, r, end))
        for (name, side), lst in slots.items():
            node = by[name]
            lst.sort(key=lambda t: t[0])
            for i, (_k, r, end) in enumerate(lst):
                frac = (i + 1) / (len(lst) + 1)
                if side in ("top", "bottom"):
                    r[end] = (node.x + 12 + (node.w - 24) * frac,
                              node.y if side == "top" else node.y + node.h)
                else:
                    r[end] = (node.x if side == "left" else node.x + node.w,
                              node.y + 10 + (node.h - 20) * frac)
        for r in ribbons:
            self._ribbon(r)

    def _ribbon(self, r):
        """One gateway as a cubic ribbon: leaves/enters node borders VERTICALLY (top-down flow), so
        connections read as a flowchart instead of the old centre-to-centre diagonal slashes. A ribbon
        spanning multiple rows bows out toward the nearer map edge instead of lancing through them.
        Quietly translucent: the connections are the map's grammar, the ART is its voice."""
        ink = QColor(self.pal["muted"])
        ink.setAlpha(175)
        (sx, sy), (ex, ey) = r["s"], r["e"]
        path = QPainterPath(QPointF(sx, sy))
        if r["kind"] == "v":
            dy = ey - sy
            sgn = 1 if dy >= 0 else -1
            pull = min(90.0, max(18.0, abs(dy) * 0.35)) * sgn
            c1 = QPointF(sx, sy + pull)
            c2 = QPointF(ex, ey - pull)
            rows = abs(dy) / (r["a"].h + 72)       # ~how many BFS rows this ribbon spans
            if rows > 1.6:                         # a multi-row lance -> bow it aside, out of the flow
                side = -1 if (sx + ex) / 2 <= self._layout.width / 2 else 1
                bulge = min(170.0, 52 + abs(dy) * 0.06) * side
                c1 += QPointF(bulge, 0)
                c2 += QPointF(bulge, 0)
        else:
            dx = ex - sx
            c1 = QPointF(sx + dx * 0.4, sy)
            c2 = QPointF(ex - dx * 0.4, ey)
        path.cubicTo(c1, c2, QPointF(ex, ey))
        pen = QPen(ink, 1.6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        if r["gated"]:
            pen.setDashPattern([5, 3])
        self._scene.addPath(path, pen).setData(0, "ribbon")    # tagged: tests census ribbons by kind,
        #                                       not by brush-style heuristics (the ring is pen-only too)
        self._arrow_head(c2.x(), c2.y(), ex, ey, ink)          # tangent-aligned at the tip
        if r["both"]:
            self._arrow_head(c1.x(), c1.y(), sx, sy, ink)

    _MODE_GLOSS = {"borrow": "BG-borrow — reuses the real field's art",
                   "native": "native scene — ships its own art",
                   "editable": "editable scene — re-authorable art",
                   "verbatim": "verbatim — ships the real field's script + dialogue"}

    def _node_tooltip(self, n):
        bits = [f"{n.name} — id {n.new_id}", self._MODE_GLOSS.get(n.mode, n.mode)]
        if not n.reachable:
            bits.append("Warning: not reachable from the entry field.")   # a tooltip holds no mark: a word
        elif n.needs_export:
            bits.append("Warning: needs a Blender export.")
        elif n.is_entry:
            bits.append("Entry field (where the campaign starts).")
        bits.append("Double-click to open.")
        return "\n".join(bits)

    def _cover(self, png, iw, ih):
        """The poster art for one card, cached per (file, its mtime + size, card size, dpr): a redraw that
        changes nothing about a card re-uses its crop instead of re-decoding and re-scaling the PNG. A
        re-rendered thumbnail is a new stamp, a dial change a new size, a screen move a new ratio -- each a
        new key, never a stale hit. Only the current draw's set is kept. None when the file is unreadable."""
        try:
            st = os.stat(png)
        except OSError:
            return None
        dpr = self.devicePixelRatioF()
        key = (os.fspath(png), st.st_mtime_ns, st.st_size, iw, ih, dpr)
        pm = self._covers.get(key)
        if pm is None:
            pm = self._covers_prev.get(key)
        if pm is None:
            src = QPixmap(os.fspath(png))
            if src.isNull():
                return None
            pm = self._cover_art(src, iw, ih)
        self._covers[key] = pm
        return pm

    def _cover_art(self, src, iw, ih):
        """The thumbnail as a rounded-corner COVER crop of (iw x ih, logical px), rendered at the
        screen's device pixel ratio -- the icons.pixmap() idiom; a DPR=1 pixmap stretched over a HiDPI
        logical footprint is visibly blurrier than the vector nodes/text around it."""
        dpr = self.devicePixelRatioF()
        dev_w, dev_h = round(iw * dpr), round(ih * dpr)
        s = max(dev_w / src.width(), dev_h / src.height())
        scaled = src.scaled(math.ceil(src.width() * s), math.ceil(src.height() * s),
                            Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.SmoothTransformation)
        cx = (scaled.width() - dev_w) // 2
        cy = (scaled.height() - dev_h) // 2
        crop = scaled.copy(cx, cy, dev_w, dev_h)
        out = QPixmap(dev_w, dev_h)
        out.fill(Qt.GlobalColor.transparent)
        p = QPainter(out)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(0, 0, dev_w, dev_h), _CARD_R * dpr, _CARD_R * dpr)
        p.setClipPath(clip)
        p.drawPixmap(0, 0, crop)
        p.end()
        out.setDevicePixelRatio(dpr)
        return out

    def _pill(self, x, y, texts, tip=None, right_edge=None):
        """A small translucent plate carrying ``texts`` = [(string, color), ...] -- the poster cards'
        status / seam chips. Anchors at ``x`` (or right-aligns to ``right_edge``). Returns its width."""
        sc = self._scene
        font = self._font(8)
        fm = QFontMetrics(font)
        pad, gap = 6, 4
        widths = [fm.horizontalAdvance(s) for s, _c in texts]
        w = pad * 2 + sum(widths) + gap * (len(texts) - 1)
        h = fm.height() + 4
        if right_edge is not None:
            x = right_edge - w
        plate = QColor(self.pal["surface"])
        plate.setAlpha(230)                        # the scrim ground: text on it reads as text-on-surface
        rr = QPainterPath()
        rr.addRoundedRect(QRectF(x, y, w, h), h / 2, h / 2)
        items = [sc.addPath(rr, QPen(Qt.PenStyle.NoPen), QBrush(plate))]
        tx = x + pad
        for (s, col), wd in zip(texts, widths):
            t = sc.addSimpleText(s, font)
            t.setBrush(QBrush(QColor(col)))
            t.setPos(tx, y + 2)
            items.append(t)
            tx += wd + gap
        if tip:
            for it in items:
                it.setToolTip(tip)
        return w

    def _seam_chip(self, n, seam_labels, *, poster):
        """THE CHIP: every leads-elsewhere reference on one node collapses into a single '⇢ N' pill
        (hover lists them). The old per-seam dotted stubs drew one label ROW per scripted exit -- a
        20-seam field grew a 20-line column of clutter beside it (user-reported)."""
        shown = list(seam_labels[:16])
        more = len(seam_labels) - len(shown)
        tip = "Leads outside this campaign:\n" + "\n".join("~ " + s for s in shown)
        if more > 0:
            tip += f"\n… and {more} more"
        label = f"⇢ {len(seam_labels)}"
        if poster:                                 # on the art, top-right corner
            self._pill(0, n.y + 6, [(label, self.pal["muted"])], tip=tip,
                       right_edge=n.x + n.w - 6)
        else:                                      # beside the compact box (where the stubs used to sit)
            self._pill(n.x + n.w + 6, n.cy - (QFontMetrics(self._font(8)).height() + 4) / 2,
                       [(label, self.pal["muted"])], tip=tip)

    def _status_pill(self, n, y):
        """entry / needs export / unreachable as a WORD, not a legend lookup: a status dot (shape,
        canonical hue) + muted text on the plate (text stays on its fenced tier)."""
        if not n.reachable:
            dot, word = self.pal["error"], "unreachable"
        elif n.needs_export:
            dot, word = self.pal["warn"], "needs export"
        elif n.is_entry:
            dot, word = self.pal["success"], "entry"
        else:
            return
        self._pill(n.x + 6, y, [("●", dot), (word, self.pal["muted"])],
                   tip=self._node_tooltip(n))

    def _node_style(self, n):
        """``(ring ink, ring width, compact fill, title ink, sub ink)`` for card ``n`` -- the ONE place a
        card's state colours come from, read by the full draw and by the highlight restyle alike."""
        pal = self.pal
        current = (n.name == self._current)
        if current:
            outline, ow = pal["accent"], 3
        elif not n.reachable:
            outline, ow = pal["error"], 2
        elif n.needs_export:
            outline, ow = pal["warn"], 2
        elif n.is_entry:
            outline, ow = pal["success"], 2
        else:
            outline, ow = pal["border"], 1
        on_accent = current and not self._use_thumbs           # a compact card fills with the accent
        fill = pal["accent"] if current else pal["surface_btn"]
        tcol = pal["accent_fg"] if on_accent else pal["text"]
        sub_col = pal["accent_fg"] if on_accent else pal["muted"]
        return outline, ow, fill, tcol, sub_col

    def _restyle(self, name):
        """Re-ink one drawn card from :meth:`_node_style` (a highlight change): its ring's rest pen, and on a
        compact card its fill and both inks. A hovered card keeps its lift, on the new rest pen."""
        items = self._cards.get(name)
        n = self._layout.by_name.get(name) if self._layout is not None else None
        if items is None or n is None:
            return
        outline, ow, fill, tcol, sub_col = self._node_style(n)
        rest = QPen(QColor(outline), ow)
        items["ring"].setPen(rest)
        self._rings[name] = (items["ring"], QPen(rest))
        if items["fill"] is not None:
            items["fill"].setBrush(QBrush(QColor(fill)))
        items["title"].setBrush(QBrush(QColor(tcol)))
        items["sub"].setBrush(QBrush(QColor(sub_col)))
        if self._hover == name:                                # re-lift from the NEW rest pen
            self._hover = None
            self._set_hover(name)

    def _node(self, n, seam_labels=()):
        sc, pal = self._scene, self.pal
        fm_t = QFontMetrics(self._font(10, bold=True))
        fm_s = QFontMetrics(self._font(8))
        outline, ow, fill, tcol, sub_col = self._node_style(n)
        fill_item = None
        card = QRectF(n.x, n.y, n.w, n.h)
        rim = QPainterPath()
        rim.addRoundedRect(card, _CARD_R, _CARD_R)
        if self._use_thumbs:
            # POSTER: art fills the card; the name lives on a scrim over its foot.
            png = self.thumbs(n.name) if self.thumbs else None
            art = self._cover(png, int(n.w), int(n.h)) if png else None
            if art is not None:
                img = sc.addPixmap(art)
                img.setPos(n.x, n.y)
                img.setToolTip(self._node_tooltip(n))
            else:                                  # art not cached yet: an honest quiet card
                sc.addPath(rim, QPen(Qt.PenStyle.NoPen), QBrush(QColor(pal["surface_btn"])))
            scrim_h = fm_t.height() + fm_s.height() + 8
            fade = 14                              # a short breath of gradient above the solid plate --
            scrim = QPainterPath()                 # a hard top edge read as a bar taped over the art
            scrim.addRect(QRectF(n.x, n.y + n.h - scrim_h - fade, n.w, scrim_h + fade))
            scrim = scrim.intersected(rim)         # keep the card's rounded feet
            ink = QColor(pal["surface"])
            ink.setAlpha(230)                      # title-on-scrim ≈ title-on-surface: the fenced pair
            clear = QColor(ink)
            clear.setAlpha(0)
            grad = QLinearGradient(0, n.y + n.h - scrim_h - fade, 0, n.y + n.h - scrim_h)
            grad.setColorAt(0.0, clear)            # the fade lives ABOVE the text zone: every glyph
            grad.setColorAt(1.0, ink)              # still sits on the full-strength (fenced) ground
            sc.addPath(scrim, QPen(Qt.PenStyle.NoPen), QBrush(grad))
            ty = n.y + n.h - scrim_h + 3
            pill_y = n.y + 6
        else:
            fill_item = sc.addPath(rim, QPen(Qt.PenStyle.NoPen), QBrush(QColor(fill)))
            ty = n.y + 8
            pill_y = None                          # compact boxes keep the ring-only status language
        title_txt = fm_t.elidedText(n.name, Qt.TextElideMode.ElideMiddle, int(n.w) - 12)
        title = sc.addSimpleText(title_txt, self._font(10, bold=True))
        title.setBrush(QBrush(QColor(tcol)))
        title.setPos(n.cx - title.boundingRect().width() / 2, ty)
        sub = sc.addSimpleText(f"id {n.new_id} · {n.mode}", self._font(8))   # the mode, on every card
        sub.setBrush(QBrush(QColor(sub_col)))
        sub.setPos(n.cx - sub.boundingRect().width() / 2, ty + fm_t.height() + 1)
        ring = sc.addPath(rim, QPen(QColor(outline), ow))      # the ring rides OVER art + scrim
        self._rings[n.name] = (ring, QPen(ring.pen()))         # rest pen kept: hover lifts, leave restores
        self._cards[n.name] = {"ring": ring, "fill": fill_item, "title": title, "sub": sub}
        tip = self._node_tooltip(n)
        for item in (title, sub, ring):
            item.setToolTip(tip)
        if pill_y is not None:
            self._status_pill(n, pill_y)
        if seam_labels:
            self._seam_chip(n, seam_labels, poster=self._use_thumbs)

    def _arrow_head(self, x1, y1, x2, y2, color, size=9):
        dx, dy = x2 - x1, y2 - y1
        d = math.hypot(dx, dy)
        if d == 0:
            return
        ux, uy = dx / d, dy / d
        bx, by = x2 - ux * size, y2 - uy * size           # base of the head, back along the line
        px, py = -uy, ux                                  # perpendicular
        head = QPolygonF([QPointF(x2, y2),
                          QPointF(bx + px * size * 0.5, by + py * size * 0.5),
                          QPointF(bx - px * size * 0.5, by - py * size * 0.5)])
        self._scene.addPolygon(head, QPen(color, 0), QBrush(color))

    # -- interaction --
    def wheelEvent(self, event):                           # noqa: N802 (Qt override)
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            dy = event.angleDelta().y()            # a sideways wheel is not a zoom (it zoomed OUT), and a
            if dy:                                 # touchpad's small deltas are a fraction of one 120
                f = 1.15 ** (dy / 120)             # detent, not one whole step each (the backdrop's V5)
                z = max(_ZOOM_MIN, min(_ZOOM_MAX, self._zoom * f))
                if z != self._zoom:
                    self.scale(z / self._zoom, z / self._zoom)
                    self._zoom = z
            event.accept()
            return
        super().wheelEvent(event)

    def keyPressEvent(self, event):                        # noqa: N802 (Qt override) -- Ctrl+0 fit, Ctrl+1 1:1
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
        super().keyPressEvent(event)

    def _node_at(self, view_pos):
        if self._layout is None:
            return None
        sp = self.mapToScene(view_pos)
        for n in self._layout.nodes:
            if n.x <= sp.x() <= n.x + n.w and n.y <= sp.y() <= n.y + n.h:
                return n.name
        return None

    def _set_hover(self, name):
        """Move the hover lift from one card's ring to another's: a plain border ring brightens to
        muted, a status/accent ring thickens a hair. The canvas answers the cursor -- without this the
        map reads as a painting, not a surface."""
        if name == self._hover:
            return
        prev = self._rings.get(self._hover)
        if prev is not None:
            prev[0].setPen(prev[1])
        self._hover = name
        cur = self._rings.get(name)
        if cur is not None:
            pen = QPen(cur[1])
            if pen.widthF() <= 1:                          # a quiet border card lifts to the muted tier
                pen.setColor(QColor(self.pal["muted"]))
                pen.setWidthF(1.6)
            else:                                          # a status/current ring just firms up
                pen.setWidthF(pen.widthF() + 0.8)
            cur[0].setPen(pen)

    def mouseMoveEvent(self, event):                       # noqa: N802 (Qt override)
        if not event.buttons():                            # plain hover (not a pan-drag): hint that nodes open
            over = self._node_at(event.position().toPoint())
            self._set_hover(over)
            self.viewport().setCursor(Qt.CursorShape.PointingHandCursor if over else Qt.CursorShape.OpenHandCursor)
            super().mouseMoveEvent(event)
            return
        h, v = self.horizontalScrollBar(), self.verticalScrollBar()
        before = (h.value(), v.value())
        super().mouseMoveEvent(event)                      # the hand-drag pans HERE (it sets the bars directly)
        if (h.value(), v.value()) != before:               # the author dragged the view: it is theirs now
            self._fit_zoom = None

    def leaveEvent(self, event):                           # noqa: N802 (Qt override)
        self._set_hover(None)
        super().leaveEvent(event)

    def contextMenuEvent(self, event):                     # noqa: N802 (Qt override)
        name = self._node_at(event.pos())
        if name and self.on_menu:
            self.on_menu(name, event.globalPos())

    def mouseDoubleClickEvent(self, event):                # noqa: N802 (Qt override)
        name = self._node_at(event.position().toPoint())
        if name and self.on_open:
            self.on_open(name)
        else:
            super().mouseDoubleClickEvent(event)
